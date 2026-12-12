"""Endless Depth Run: world rows scroll down as the pilots climb north."""
from collections import deque
from dataclasses import dataclass
import math
import random

import rogue_sentry
from rogue_class_abilities import (
    CLASS_WAIT, KNIGHT_SUPER_RADIUS, NECRO_RADIUS, SUPER_HOLD, SUPER_WAIT,
    advance_class_bombs, arm_class_bomb, offset, shove_line,
)
from rogue_fx import RogueFX

ROGUE_COLS, ROGUE_ROWS = 29, 15
MAX_LEVEL = 5
ROGUE_DIFFICULTIES = {
    "easy": ("Easy", "Slowest scroll; planted bomb blasts don't hurt."),
    "normal": ("Normal", "Moderate scroll; planted bomb blasts don't hurt."),
    "hard": ("Hard", "Original scroll speed and self-damage."),
}
SCROLL_MULTIPLIERS = {"easy": .62, "normal": .80, "hard": 1.0}
SHIELD_RECHARGE = {"easy": 4.0, "normal": 6.0, "hard": 9.0}
ROGUE_CLASSES = ("knight", "ranged", "necromancer", "pusher", "melee")
SUPER_ITEM = "Z"
CLASS_COLORS = {"classic": (217, 239, 255), "knight": (115, 245, 220),
                "ranged": (255, 170, 99), "necromancer": (191, 131, 255),
                "pusher": (138, 225, 135), "melee": (255, 122, 160)}
ROGUE_SPECIALS = {"L": "laser", "R": "rocket", "T": "slow bomb", "U": "sentry"}
SPECIAL_CHARGES = {"L": 2, "R": 2, "T": 2, "U": 1}
SEGMENT_ROWS = 7
FIRST_GATE = 4
BROODMOTHER_HOVER = 2.2
FIRST_BOSS = 32
BOSS_SPACING = 39
START_SCROLL = -float(ROGUE_ROWS // 2)
PILOT_RADIUS = .29
BOMB_FUSE = 1.78
DIRECTIONS = ((0, 1), (-1, 0), (1, 0), (0, -1))
SPECS = {
    # Health, tiles/second, contact damage
    "crawler": (1, 1.52, 1),
    "skimmer": (1, 1.25, 1),
    "warden": (4, 1.02, 2),
    "broodkeeper": (8, .91, 2),
}


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def aim_cardinal(direction):
    """Free movement, but ranged abilities still point down a grid lane."""
    dx, dy = direction
    if abs(dx) > abs(dy):
        return (1 if dx > 0 else -1, 0)
    return (0, 1 if dy > 0 else -1) if dy else (0, 0)


def circle_overlaps_tile(x, y, tile, radius=PILOT_RADIUS):
    dx = max(0.0, abs(x - tile[0]) - .5)
    dy = max(0.0, abs(y - tile[1]) - .5)
    return dx * dx + dy * dy < radius * radius - 1e-8


@dataclass
class Enemy:
    kind: str
    x: float
    y: float
    hp: int
    max_hp: int
    cooldown: float
    target: tuple | None = None
    facing: tuple = (0, 1)
    windup: float = 0.0
    warning: tuple = ()
    hit_flash: float = 0.0
    chill: float = 0.0
    last_flame: int = -1
    entry: float = .55
    speed_boost: float = 1.0
    summoned: bool = False
    route_retry: float = 0.0
    summoning: float = 0.0
    camera_anchor: float | None = None

    @property
    def pos(self):
        return math.floor(self.x + .5), math.floor(self.y + .5)


class RogueRun:
    """Continuous player physics on an endless stream of destructible tile rows."""
    cols, rows = ROGUE_COLS, ROGUE_ROWS
    is_rogue = True

    def __init__(self, *, seats=(0,), seed=None, difficulty="normal",
                 classes_enabled=False, class_choices=None, upgrade_cap=MAX_LEVEL, **options):
        if difficulty not in ROGUE_DIFFICULTIES:
            raise ValueError(f"Unknown Depth Run difficulty: {difficulty}")
        if type(upgrade_cap) is not int or not 2 <= upgrade_cap <= 10:
            raise ValueError("Depth Run upgrade cap must be between 2 and 10.")
        self.difficulty = difficulty
        self.classes_enabled = classes_enabled or bool(class_choices)
        self.upgrade_cap = upgrade_cap
        self.shield_recharge = SHIELD_RECHARGE[difficulty]
        self.sentry_enabled = options.get("weapons", True)
        self.fx = RogueFX()
        self.ring_blasts = []
        self.nonlethal_fire = set()
        self.sentries = []
        self.sentry_shots = []
        self.map_seed = random.Random(seed).getrandbits(64)
        self.camera_top = START_SCROLL
        self.height = 0.0
        self.age = 0.0
        self.kills = 0
        self.enemies = []
        self.flame_ids = {}
        self.flame_serial = 0
        self.enemy_pulses = []
        self.spawn_clock = .9
        self.next_boss_at = FIRST_BOSS
        self.spawn_count = 0
        self.boss_banner = 0.0
        # The base initializes four player slots so controller indexes stay stable.
        self.seats = frozenset(seats)
        if not self.seats or not self.seats <= set(range(4)):
            raise ValueError("Depth Run needs one to four player seats.")
        super().__init__(humans=len(self.seats), seed=seed, map_type="depth", **options)
        center = self.cols // 2
        for p in self.players:
            p.alive = p.human = p.number in self.seats
            p.x = float(center if self.human_count == 1 else center + p.number - 1.5)
            p.y = 0.0
            p.facing = (0, -1)
            choice = (class_choices or {}).get(p.number, "random" if classes_enabled else "classic")
            if choice not in ("random", "classic", *ROGUE_CLASSES):
                raise ValueError(f"Unknown Depth Run class: {choice}")
            if p.alive:
                p.rogue_class = self.rng.choice(ROGUE_CLASSES) if choice == "random" else choice
            if p.rogue_class == "necromancer":
                p.power = 1
            if p.rogue_class == "knight":
                p.max_hp = p.hp = 5
            p.can_push = p.rogue_class == "pusher"

    @property
    def escalation(self):
        return max(self.height, START_SCROLL - self.camera_top) / 30

    @property
    def threat(self):
        return 1 + math.floor(self.escalation)

    @property
    def scroll_speed(self):
        d = self.escalation
        return (.56 + 1.13 * d / (d + 2.45)) * SCROLL_MULTIPLIERS[self.difficulty]

    @property
    def spawn_interval(self):
        d = self.escalation
        return (3.3 - 2.42 * d / (d + 2.25)) / (1 + .21 * (self.human_count - 1))

    @property
    def enemy_budget(self):
        return 7 + self.human_count * 2 + min(9, self.threat)

    @property
    def bottom(self):
        return self.camera_top + self.rows

    def build_standard_layout(self, _map_type):
        self.walls, self.crates, self.gates = set(), set(), set()
        self.min_y = 0
        self.max_y = self.rows // 2 + 5
        for y in range(self.max_y, 0, -1):
            self.build_row(y)
        self.build_row(0)
        self.extend_map()

    def gate_lanes(self, segment):
        rng = random.Random(self.map_seed + 7919 * segment)
        return (rng.randint(3, 8),
                self.cols // 2 if not segment else rng.randint(10, 18),
                rng.randint(self.cols - 9, self.cols - 4))

    def build_row(self, y):
        self.walls.update(((0, y), (self.cols - 1, y)))
        h = -y
        rng = random.Random(self.map_seed ^ (y * 0x9E3779B97F4A7C15 & ((1 << 64) - 1)))
        center = self.cols // 2
        if h < FIRST_GATE:
            # Give all four seats a central clearing and access to both flanks.
            if y == 0 or h == FIRST_GATE - 1:
                return
            doors = self.gate_lanes(0)
            for x in range(1, self.cols - 1):
                if (abs(x - center) > 3
                        and not any(abs(x - lane) <= 1 for lane in doors)
                        and rng.random() < .36):
                    self.crates.add((x, y))
            return

        segment, row = divmod(h - FIRST_GATE, SEGMENT_ROWS)
        doors = self.gate_lanes(segment)
        if row == 0:
            # Every entrance starts sealed, with a blastable door in each lane.
            for x in range(1, self.cols - 1):
                cell = (x, y)
                if any(abs(x - door) <= 1 for door in doors) or rng.random() < .68:
                    self.crates.add(cell)
                else:
                    self.walls.add(cell)
            self.gates.add(y)
            return
        crossover = random.Random(self.map_seed ^ (segment + 3527)).choice((3, 4))
        if row in (1, crossover, SEGMENT_ROWS - 1):
            # Full-width landings and one variable crossover connect the routes.
            return

        next_doors = self.gate_lanes(segment + 1)
        bend = random.Random(self.map_seed ^ (segment + 8329))
        turns = tuple(lane + bend.choice((-1, 0, 1)) for lane in next_doors)
        clear = set()
        for start, turn, end in zip(doors, turns, next_doors):
            def lane(step):
                if step <= crossover:
                    return round(start + (turn - start) * (step - 1) / (crossover - 1))
                return round(turn + (end - turn) * (step - crossover) / (SEGMENT_ROWS - 1 - crossover))

            previous, current = lane(row - 1), lane(row)
            clear.update(range(min(previous, current) - 1, max(previous, current) + 2))
        for x in range(1, self.cols - 1):
            if x in clear:
                continue
            roll = rng.random()
            if roll < .15:
                self.walls.add((x, y))
            elif roll < .64:
                self.crates.add((x, y))

    def extend_map(self):
        required = math.floor(self.camera_top) - 7
        while self.min_y > required:
            self.min_y -= 1
            self.build_row(self.min_y)

    def cull_behind(self):
        cut = math.ceil(self.bottom) + 2
        if cut >= self.max_y:
            return
        self.max_y = cut
        self.walls = {c for c in self.walls if c[1] <= cut}
        self.crates = {c for c in self.crates if c[1] <= cut}
        self.gates = {y for y in self.gates if y <= cut}
        self.items = {c: k for c, k in self.items.items() if c[1] <= cut}
        self.bombs = [b for b in self.bombs if b.pos[1] <= cut]
        self.rockets = [r for r in self.rockets if r.pos[1] <= cut]
        self.enemies = [e for e in self.enemies if e.y <= cut]

    def in_bounds(self, cell):
        return 0 <= cell[0] < self.cols and self.min_y <= cell[1] <= self.max_y

    def body_clear(self, player, x, y):
        # Axis-separated circle/tile collision lets you graze a corner and slide.
        for ty in range(math.floor(y - PILOT_RADIUS + .5), math.floor(y + PILOT_RADIUS + .5) + 1):
            for tx in range(math.floor(x - PILOT_RADIUS + .5), math.floor(x + PILOT_RADIUS + .5) + 1):
                cell = (tx, ty)
                if not self.in_bounds(cell) or cell in self.walls or cell in self.crates:
                    if circle_overlaps_tile(x, y, cell):
                        return False
        return not any(not bomb.slow and circle_overlaps_tile(x, y, bomb.pos)
                       and not circle_overlaps_tile(player.x, player.y, bomb.pos)
                       for bomb in self.bombs)

    def contact_shove(self, player, direction, x, y):
        # Preserve the Pusher's movement interaction; tapping X can shove
        # deliberately without walking into the line. Both share the cooldown.
        if (player.rogue_class != "pusher" or player.class_wait > 0
                or direction != player.facing):
            return False
        target = offset(player.pos, direction)
        if not circle_overlaps_tile(x, y, target) or not shove_line(self, player):
            return False
        player.class_wait = CLASS_WAIT["pusher"]
        return self.body_clear(player, x, y)

    def move(self, player, direction, dt):
        start = (player.x, player.y)
        player.moving = False
        dx, dy = direction
        length = math.hypot(dx, dy)
        if not length:
            return
        player.facing = aim_cardinal(direction)
        speed = (3.1 + .35 * player.speed) * (.38 if player.slow_timer else 1)
        scale = speed * dt / max(length, 1)
        dx, dy = dx * scale, dy * scale
        substeps = max(1, math.ceil(max(abs(dx), abs(dy)) / .12))
        for _ in range(substeps):
            old = player.pos
            x, y = player.x + dx / substeps, max(self.camera_top + .38, player.y + dy / substeps)
            if self.body_clear(player, x, player.y) or (
                    dx and self.contact_shove(player, (1 if dx > 0 else -1, 0), x, player.y)):
                player.x = x
            if self.body_clear(player, player.x, y) or (
                    dy and self.contact_shove(player, (0, 1 if dy > 0 else -1), player.x, y)):
                player.y = y
            if player.pos != old:
                self.enter_tile(player)
                if not player.alive:
                    break
        player.moving = (player.x, player.y) != start

    def place(self, player):
        if super().place(player):
            bomb = self.bombs[-1]
            bomb.fuse = BOMB_FUSE
            if not bomb.slow:
                if player.rogue_class == "necromancer":
                    bomb.rogue_radius = NECRO_RADIUS
            return True
        return False

    def bomb_slide_clear(self, cell):
        return super().bomb_slide_clear(cell) and not any(e.hp and e.pos == cell for e in self.enemies)

    def move_bombs(self, dt):
        super().move_bombs(dt)
        advance_class_bombs(self, dt)

    def spawn_enemy(self, kind, cell, *, summoned=False):
        hp = SPECS[kind][0]
        if kind == "broodkeeper":
            hp += math.floor(math.log1p(self.escalation) * 2.7)
        if kind == "warden":
            hp += math.floor(math.log1p(self.escalation) * 1.05)
        speed_boost = 1 + .68 * self.escalation / (self.escalation + 2.15)
        if summoned:
            speed_boost *= 1.6
        enemy = Enemy(kind, *cell, hp, hp, 2.4 if kind == "broodkeeper" else 1.0,
                      speed_boost=speed_boost, summoned=summoned,
                      camera_anchor=self.camera_top if kind == "broodkeeper" else None)
        self.enemies.append(enemy)
        return enemy

    def spawn_from_top(self, kind):
        # The opening is chosen just beyond the upper edge, never at the player's feet.
        start = math.ceil(self.camera_top) - 2
        candidates = [(x, y) for y in range(start, start - 4, -1)
                      for x in range(1, self.cols - 1) if self.walkable((x, y))
                      and all(distance((x, y), e.pos) >= 2 for e in self.enemies if e.hp)]
        if not candidates:
            return False
        players = [p for p in self.players if p.alive]
        target = min(players, key=lambda p: p.y)
        # Prefer the same general lane as a pilot; vary left and right.
        near = sorted(candidates, key=lambda cell: abs(cell[0] - target.x) + 1.3*(start - cell[1]))
        spawned = self.spawn_enemy(kind, self.rng.choice(near[:min(12, len(near))]))
        self.cue("boss_spawn" if kind == "broodkeeper" else "enemy_spawn", spawned.pos)
        return True

    def spawn_wave(self, dt):
        self.spawn_clock -= dt
        if (self.height >= self.next_boss_at
                and not any(e.kind == "broodkeeper" for e in self.enemies)
                and self.spawn_from_top("broodkeeper")):
            self.next_boss_at = self.height + BOSS_SPACING
            self.boss_banner = 3.2
        if self.spawn_clock > 0 or len(self.enemies) >= self.enemy_budget:
            return
        d = self.escalation
        options = ("crawler", "skimmer", "warden")
        kind = (options[self.spawn_count] if self.spawn_count < 2 else
                self.rng.choices(options, (5, 1.6 + min(3, d), min(4.2, max(0, d - .22) * 1.4)))[0])
        if self.spawn_from_top(kind):
            self.spawn_count += 1
            self.spawn_clock = self.spawn_interval

    def spawn_brood(self, boss):
        count = min(3, 2 + int(self.escalation / 5))
        x, y = boss.pos
        cells = []
        occupied = {enemy.pos for enemy in self.enemies if enemy.hp}
        for dx in (-2, -1, 0, 1, 2):
            for dy in (0, -1, -2, 1, 2):
                cell = (x + dx, y + dy)
                if (cell in occupied or cell == boss.pos or not self.walkable(cell)
                        or not self.camera_top <= cell[1] < self.bottom
                        or any(distance(cell, p.pos) < 2 for p in self.players if p.alive)):
                    continue
                if any(self.walkable((cell[0] + mx, cell[1] + my)) for mx, my in DIRECTIONS):
                    cells.append(cell)
        self.rng.shuffle(cells)
        room = self.enemy_budget + 2 - len(self.enemies)
        for cell in cells[:max(0, min(count, room))]:
            self.spawn_enemy("crawler", cell, summoned=True)
        if cells and room > 0:
            self.cue("summon", boss.pos)
        boss.cooldown = max(2.4, 5.2 / (1 + self.escalation * .12))

    def check_round_end(self):
        # There is no final level; only losing the last pilot ends a run.
        if not any(p.alive for p in self.players):
            self.finished = True
            self.result = "SIGNAL LOST"

    def damage_player(self, p, damage):
        if not p.alive or p.invulnerable:
            return
        if p.rogue_class == "knight" and p.shield_wait <= 0:
            p.shield_wait = self.shield_recharge
            p.invulnerable = 1.0
            self.cue("charge", p.pos)
            return
        p.hp = max(0, p.hp - damage)
        p.invulnerable = 1.0
        self.cue("hurt", p.pos)
        if not p.hp:
            p.alive = False

    def touch_fire(self, player):
        # Both the initial blast and its lingering fire use this entry point.
        # Rockets aren't planted bombs, and enemies damage players separately.
        if player.pos in self.nonlethal_fire:
            return
        if self.difficulty != "hard" and self.fire_planted.get(player.pos, True):
            return
        super().touch_fire(player)

    def eliminate(self, player, owner):
        # Real friendly fire is off in co-op; your own bombs can still cost a heart.
        if owner is None or owner == player.number:
            self.damage_player(player, 1)

    def use_ability(self, p):
        return not self.finished and super().use_ability(p)

    def cue(self, name, cell):
        super().cue(name, cell)
        kind = {"blast": "blast", "pickup": "pickup", "fizzle": "fizzle", "hurt": "hit",
                "enemy_down": "hit", "kick": "hit", "sentry": "sentry"}.get(name)
        if kind:
            self.fx.emit(kind, cell)

    def start_class_action(self, player):
        if self.finished or not player.alive or player.action_hold is not None:
            return False
        if not player.super_ready:
            return self.class_action(player)
        player.action_hold = 0.
        return True

    def stop_class_action(self, player):
        hold, player.action_hold = player.action_hold, None
        if hold is None or self.finished or not player.alive:
            return False
        return self.class_action(player, boosted=hold >= SUPER_HOLD)

    def class_action(self, player, *, boosted=False):
        if self.finished or not player.alive or (boosted and (
                not player.super_ready or player.super_wait > 0)):
            return False
        skill = player.rogue_class
        if not boosted and player.class_wait > 0:
            return False
        if skill == "knight":
            if player.shield_wait > 0:
                return False
            player.shield_wait = self.shield_recharge
            radius = KNIGHT_SUPER_RADIUS if boosted else 1.8
            cells = self.explode(player.pos, 0, owner=player.number, radius=radius,
                                 damage=3 if boosted else 1, nonlethal=True,
                                 color=CLASS_COLORS[skill], boosted=boosted)
            for e in self.enemies:
                if e.hp and e.pos in cells and e.kind != "broodkeeper":
                    dx, dy = aim_cardinal((e.x - player.x, e.y - player.y))
                    dest = offset(e.pos, (dx, dy))
                    if dest != e.pos and self.walkable(dest) and not any(
                            q.alive and q.pos == dest for q in self.players):
                        e.x, e.y = map(float, dest)
        elif skill == "pusher":
            if not shove_line(self, player, boosted=boosted):
                return False
            self.fx.emit("super" if boosted else "hit", offset(player.pos, player.facing),
                         color=CLASS_COLORS[skill], direction=player.facing)
            if boosted:
                self.cue("super", offset(player.pos, player.facing))
        elif skill == "classic":
            return not boosted and (self.use_special(player, "L") or self.use_special(player, "R"))
        else:
            from blast_arena import Bomb
            if any(b.pos == player.pos or (b.owner == player.number and b.rogue_bonus)
                   for b in self.bombs):
                return False
            bomb = Bomb(player.pos, player.number, player.power, fuse=BOMB_FUSE,
                        rogue_bonus=True)
            if not arm_class_bomb(self, player, bomb, supercharged=boosted):
                return False
            self.bombs.append(bomb)
            self.cue("plant", bomb.pos)
            if boosted:
                self.fx.emit("charge", bomb.pos, color=CLASS_COLORS[skill])
        player.class_wait = CLASS_WAIT.get(skill, 1.5)
        if boosted:
            player.super_wait = SUPER_WAIT[skill]
        return True

    def special_enabled(self, item):
        return self.sentry_enabled if item == "U" else item in self.enabled_specials

    def add_special(self, player, item, amount):
        if item not in ROGUE_SPECIALS or not self.special_enabled(item):
            return False
        previous = player.specials.get(item, 0)
        if previous >= self.upgrade_cap:
            return False
        player.specials[item] = min(self.upgrade_cap, previous + amount)
        return True

    def use_special(self, player, item):
        available = player.specials.get(item, 0)
        if self.finished or not player.alive or not available or not self.special_enabled(item):
            return False
        if item == "U":
            if not rogue_sentry.deploy(self, player):
                return False
            remaining = available - 1
        else:
            # Reuse the classic firing rules, then write the remaining charges
            # back to this weapon's own stack. In this mode A/Space is always a bomb.
            original = player.ability, player.charges
            player.ability, player.charges = ROGUE_SPECIALS[item], available
            try:
                super().use_ability(player)
                remaining = player.charges
            finally:
                player.ability, player.charges = original
        if remaining == available:
            return False
        if remaining:
            player.specials[item] = remaining
        else:
            player.specials.pop(item, None)
        return True

    def collect_item(self, p):
        item = self.items.get(p.pos)
        if item == SUPER_ITEM:
            if p.rogue_class != "classic" and not p.super_ready:
                p.super_ready = True
                del self.items[p.pos]
                self.cue("super_pickup", p.pos)
                self.fx.emit("super", p.pos, color=CLASS_COLORS[p.rogue_class])
            return
        if item == "F" and p.rogue_class == "necromancer":
            return
        if item in ROGUE_SPECIALS:
            if self.add_special(p, item, SPECIAL_CHARGES[item]):
                del self.items[p.pos]
                self.cue("pickup", p.pos)
            return
        # A capped perk stays available to teammates who can still benefit.
        if self.human_count > 1 and item in ("B", "F", "S"):
            fields = {"B": ("capacity", self.upgrade_cap), "F": ("power", self.upgrade_cap),
                      "S": ("speed", self.upgrade_cap - 1)}
            field, limit = fields[item]
            if getattr(p, field) >= limit:
                return
        super().collect_item(p)

    def destroy_crate(self, cell, owner=None):
        # Crates open the route but enemy loot drives the upgrade loop.
        if cell in self.crates:
            self.crates.remove(cell)
            self.award(owner, 50)

    def loot(self, enemy):
        x, y = enemy.pos
        choices = {"crawler": "FFBS", "skimmer": "FFBS", "warden": "FB", "broodkeeper": "F"}[enemy.kind]
        item = self.rng.choice(choices)
        dropped = [item]
        weapon_drops = self.enabled_specials + ("U" if self.sentry_enabled else "")
        if enemy.kind == "broodkeeper":
            # Claim one core per boss; later bosses give other pilots a turn.
            if (any(p.alive and p.rogue_class != "classic" and not p.super_ready for p in self.players)
                    and SUPER_ITEM not in self.items.values()):
                dropped.insert(0, SUPER_ITEM)
            dropped.extend(["B", "S", "U" if self.sentry_enabled else self.rng.choice(weapon_drops or "F")])
        elif enemy.kind == "warden":
            dropped.append(self.rng.choice(weapon_drops or "BS"))
        elif enemy.kind == "skimmer" and weapon_drops and self.rng.random() < .38:
            dropped.append(self.rng.choice(weapon_drops))
        accepts_fire = any(p.alive and p.rogue_class != "necromancer" for p in self.players)
        for item in dropped:
            if item == "F" and not accepts_fire:
                item = self.rng.choice("BS")
            reach = 6 if item == SUPER_ITEM else 2
            candidates = [(x + dx, y + dy) for dx in range(-reach, reach + 1)
                          for dy in range(-reach, reach + 1)
                          if abs(dx) + abs(dy) <= reach and self.walkable((x + dx, y + dy))
                          and (x + dx, y + dy) not in self.items]
            if candidates:
                cell = min(candidates, key=lambda p: (p in self.fire, p[1] < y, distance(p, (x, y))))
                self.items[cell] = item

    def hit_enemy(self, enemy, damage, owner, flame=None):
        if enemy.hp <= 0 or (flame is not None and enemy.last_flame == flame):
            return
        if flame is not None:
            enemy.last_flame = flame
        enemy.hp = max(0, enemy.hp - damage)
        enemy.hit_flash = .20
        if not enemy.hp:
            self.kills += 1
            self.award(owner, {"broodkeeper": 1000, "warden": 300}.get(enemy.kind, 150))
            self.loot(enemy)
            self.cue("enemy_down", enemy.pos)
        else:
            self.cue("hurt", enemy.pos)

    def radial_cells(self, pos, radius):
        """A Euclidean disk; crates catch the blast, solid walls cast shadows."""
        blocked = self.walls | self.crates

        def clear(cell):
            dx, dy = cell[0] - pos[0], cell[1] - pos[1]
            steps = max(abs(dx), abs(dy))
            prev = pos
            for step in range(1, steps + 1):
                tile = (pos[0] + round(dx * step / steps), pos[1] + round(dy * step / steps))
                tx, ty = tile
                if tx != prev[0] and ty != prev[1]:
                    if (tx, prev[1]) in blocked and (prev[0], ty) in blocked:
                        return False
                if tile != cell and (tile in self.walls or tile in self.crates):
                    return False
                prev = tile
            return True

        reach = math.ceil(radius)
        return {(pos[0] + dx, pos[1] + dy)
                for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1)
                if dx * dx + dy * dy <= radius * radius
                and self.in_bounds((pos[0]+dx, pos[1]+dy))
                and (pos[0]+dx, pos[1]+dy) not in self.walls
                and clear((pos[0]+dx, pos[1]+dy))}

    def explode(self, pos, power, slow=False, owner=None, *, planted=True,
                radius=0., damage=1, nonlethal=False, color=None, boosted=False):
        cells = self.radial_cells(pos, radius) if radius else (
            {pos} if slow else self.rays(pos, min(power, self.upgrade_cap)))
        if not slow:
            self.nonlethal_fire.difference_update(cells)
            if nonlethal:
                self.nonlethal_fire.update(cells)
        if radius:
            self.ring_blasts.append((pos, frozenset(cells), radius, color, .65))
            if boosted:
                self.fx.emit("super", pos, color=color, power=radius)
        cells = super().explode(pos, power, slow, owner, planted=planted, cells=cells,
                                visual=not radius, sound="super" if boosted else None)
        if slow:
            for enemy in self.enemies:
                if enemy.pos in cells:
                    enemy.chill = 2.
        else:
            self.fizzle_bombs(cells)
            self.flame_serial += 1
            self.flame_ids.update(dict.fromkeys(cells, self.flame_serial))
            for enemy in self.enemies:
                if enemy.pos in cells:
                    self.hit_enemy(enemy, damage, owner, self.flame_serial)
        return cells

    def fizzle_bombs(self, cells):
        still_armed = []
        for bomb in self.bombs:
            if bomb.pos in cells:
                self.cue("fizzle", bomb.pos)
            else:
                still_armed.append(bomb)
        self.bombs[:] = still_armed

    def resolve_bombs(self):
        self.fizzle_bombs(self.fire)
        for bomb in self.bombs[:]:
            if bomb.fuse > 0 or not any(b is bomb for b in self.bombs):
                continue
            self.bombs.remove(bomb)
            color = CLASS_COLORS[self.players[bomb.owner].rogue_class]
            self.explode(bomb.pos, bomb.power, bomb.slow, bomb.owner,
                         radius=bomb.rogue_radius, damage=bomb.rogue_damage,
                         color=color, boosted=bomb.rogue_super)

    def rocket_target_at(self, cell):
        return any(enemy.hp and enemy.pos == cell for enemy in self.enemies)

    def rocket_can_hit_player(self, player, rocket):
        return False

    def laser_hit(self, cell, owner):
        for enemy in self.enemies:
            if enemy.pos == cell:
                self.hit_enemy(enemy, 1, owner)

    def aim(self, enemy, players):
        x, y = enemy.pos
        if enemy.kind == "warden" and any(distance(enemy.pos, p.pos) <= 3 for p in players):
            warned = tuple(c for c in self.rays(enemy.pos, 3) if c not in self.crates)
            return warned, 1.05
        if enemy.kind != "skimmer":
            return (), 0
        player_cells = {p.pos for p in players}
        for dx, dy in DIRECTIONS:
            ray = []
            for steps in range(1, 7):
                cell = x + dx * steps, y + dy * steps
                if not self.in_bounds(cell) or cell in self.walls or cell in self.crates:
                    break
                ray.append(cell)
            if player_cells.intersection(ray):
                enemy.facing = (dx, dy)
                return tuple(ray), .78
        return (), 0

    def enemy_walkable(self, enemy, cell):
        # Skimmers can fly over boxes; neither crawlers nor their faster brood can.
        return (self.in_bounds(cell) and cell not in self.walls
                and (cell not in self.crates or enemy.kind == "skimmer"))

    def route(self, enemy, targets):
        # Breadth-first search through floor tiles; only plan at intersections.
        queue = deque([(enemy.pos, None)])
        seen = {enemy.pos}
        nearest = None
        best = min(distance(enemy.pos, cell) for cell in targets)
        while queue:
            cell, first = queue.popleft()
            if first is not None:
                gap = min(distance(cell, target) for target in targets)
                if gap == 0:
                    return first
                if gap < best:
                    best, nearest = gap, first
            for dx, dy in DIRECTIONS:
                nxt = cell[0] + dx, cell[1] + dy
                if nxt not in seen and self.enemy_walkable(enemy, nxt):
                    queue.append((nxt, first or nxt))
                    seen.add(nxt)
        return nearest

    def move_enemy(self, enemy, dt, targets):
        if enemy.target is None:
            if enemy.pos in targets or enemy.route_retry:
                return
            enemy.target = self.route(enemy, targets)
            if enemy.target is None:
                enemy.route_retry = .23
        if enemy.target is None:
            return
        x, y = enemy.target
        dx, dy = x - enemy.x, y - enemy.y
        if dx or dy:
            enemy.facing = ((1 if dx > 0 else -1, 0) if dx else
                            (0, 1 if dy > 0 else -1))
        if not self.enemy_walkable(enemy, enemy.target):
            # The trailing edge can unload a target tile mid-step.
            enemy.target = None
            return
        _, speed, _ = SPECS[enemy.kind]
        speed *= enemy.speed_boost * (.35 if enemy.chill else 1)
        if abs(dx) + abs(dy) <= speed * dt:
            enemy.x, enemy.y = enemy.target
            enemy.target = None
        else:
            enemy.x += enemy.facing[0] * speed * dt
            enemy.y += enemy.facing[1] * speed * dt

    def hover_broodmother(self, enemy, dt):
        # The boss is airborne: follow the upper camera edge, never chase a pilot
        # through the map. Slide into view before hovering at a fixed screen depth.
        anchor = enemy.camera_anchor if enemy.camera_anchor is not None else self.camera_top
        enemy.y += self.camera_top - anchor
        enemy.camera_anchor = self.camera_top
        target_y = self.camera_top + BROODMOTHER_HOVER
        enemy.y = min(target_y, enemy.y + 2.4 * dt)
        enemy.target = None
        enemy.facing = (0, 1)

    def update_enemies(self, dt):
        self.enemy_pulses = [(cells, t - dt) for cells, t in self.enemy_pulses if t > dt]
        for enemy in self.enemies[:]:
            if not enemy.hp:
                continue
            enemy.entry = max(0, enemy.entry - dt)
            enemy.route_retry = max(0, enemy.route_retry - dt)
            x, y = enemy.pos
            enemy.hit_flash = max(0, enemy.hit_flash - dt)
            enemy.cooldown = max(0, enemy.cooldown - dt)
            enemy.chill = max(0, enemy.chill - dt)
            if (x, y) in self.slow_blast:
                enemy.chill = 2
            players = [p for p in self.players if p.alive]
            if not players:
                break
            if enemy.kind == "broodkeeper":
                self.hover_broodmother(enemy, dt)
                if enemy.summoning > 0:
                    enemy.summoning = max(0, enemy.summoning - dt)
                    if not enemy.summoning:
                        self.spawn_brood(enemy)
                elif not enemy.cooldown and enemy.y > self.camera_top + .8:
                    enemy.summoning = .90
                    self.cue("charge", enemy.pos)
            elif enemy.windup > 0:
                enemy.windup -= dt
                if enemy.windup <= 0:
                    damage = 2 if enemy.kind == "warden" else 1
                    for p in players:
                        if p.pos in enemy.warning:
                            self.damage_player(p, damage)
                    self.enemy_pulses.append((enemy.warning, .18))
                    self.cue("blast" if damage == 2 else "shoot", enemy.pos)
                    enemy.warning = ()
                    enemy.cooldown = 2.9 if damage == 2 else 2.3
            else:
                if not enemy.cooldown and enemy.target is None:
                    enemy.warning, enemy.windup = self.aim(enemy, players)
                    if enemy.warning:
                        self.cue("charge", enemy.pos)
                if not enemy.windup:
                    self.move_enemy(enemy, dt, {p.pos for p in players})
            flame = self.flame_ids.get(enemy.pos)
            if flame is not None:
                self.hit_enemy(enemy, 1, self.fire_owner.get(enemy.pos), flame)
            if not enemy.hp:
                continue
            for bomb in self.bombs:
                if bomb.slow and bomb.pos == enemy.pos:
                    bomb.fuse = 0
            for p in players:
                if abs(p.x - enemy.x) + abs(p.y - enemy.y) <= .49:
                    self.damage_player(p, SPECS[enemy.kind][2])
        self.enemies = [e for e in self.enemies if e.hp]

    def update(self, dt, directions=None, portal_holds=()):
        if self.finished:
            return
        self.age += dt
        self.fx.update(dt)
        self.ring_blasts = [(pos, cells, radius, color, t-dt)
                           for pos, cells, radius, color, t in self.ring_blasts if t > dt]
        self.boss_banner = max(0, self.boss_banner - dt)
        self.camera_top -= self.scroll_speed * dt
        alive = [p for p in self.players if p.alive]
        if alive:
            # Follow at the top without making a sudden sprint kill co-op partners.
            gap = self.camera_top + 3.0 - max(p.y for p in alive)
            if gap > 0:
                self.camera_top -= min(gap, 2.25 * dt)
        self.extend_map()
        for p in alive:
            p.invulnerable = max(0, p.invulnerable - dt)
            p.shield_wait = max(0, p.shield_wait - dt)
            p.class_wait = max(0, p.class_wait - dt)
            p.super_wait = max(0, p.super_wait - dt)
            if p.action_hold is not None:
                previous = p.action_hold
                p.action_hold = min(SUPER_HOLD, previous + dt)
                if previous < SUPER_HOLD <= p.action_hold and p.super_wait <= 0:
                    self.cue("super_charge", p.pos)
                    self.fx.emit("charge", p.pos, color=CLASS_COLORS[p.rogue_class])
            if p.y + .60 >= self.bottom:
                p.alive = False
                p.hp = 0
                self.cue("hurt", p.pos)
        for bomb in self.bombs:
            if not bomb.slow and not bomb.age and 0 < bomb.fuse <= .57:
                bomb.age = 1
                self.cue("fuse", bomb.pos)
        self.cull_behind()
        super().update(dt, directions, portal_holds)
        if self.finished:
            return
        self.nonlethal_fire.intersection_update(self.fire)
        self.flame_ids = {c: uid for c, uid in self.flame_ids.items() if c in self.fire}
        self.height = max(self.height, max((-p.y for p in self.players if p.alive), default=0))
        self.spawn_wave(dt)
        self.update_enemies(dt)
        rogue_sentry.update_sentries(self, dt)
        for p in alive:
            if p.alive and self.items.get(p.pos) == SUPER_ITEM:
                self.collect_item(p)
        self.check_round_end()
