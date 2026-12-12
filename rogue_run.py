"""Five procedural decks for Depth Run. Shares the classic arena's combat."""
from collections import deque
from dataclasses import dataclass

ROGUE_COLS, ROGUE_ROWS = 29, 15
MAX_LEVEL = 5
SLIDE_TIME = 0.68
DIRECTIONS = ((1, 0), (-1, 0), (0, 1), (0, -1))
SPECS = {
    # Health, tiles/second, contact damage
    "crawler": (1, 1.26, 1),
    "skimmer": (1, 1.04, 1),
    "warden": (4, 0.82, 2),
}
ENCOUNTERS = (
    "ccs",
    "ccss",
    "ccsw",
    "ccssw",
    "ccssww",
)


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


@dataclass
class Enemy:
    kind: str
    x: float
    y: float
    hp: int
    max_hp: int
    cooldown: float
    target: tuple | None = None
    facing: tuple = (0, -1)
    windup: float = 0.0
    warning: tuple = ()
    hit_flash: float = 0.0
    chill: float = 0.0
    last_flame: int = -1

    @property
    def pos(self):
        return int(self.x + .5), int(self.y + .5)


class RogueRun:
    """Mode mixin: base Arena handles player controls, weapons and chain reactions."""
    cols, rows = ROGUE_COLS, ROGUE_ROWS
    is_rogue = True

    def __init__(self, *, seats=(0,), seed=None, **options):
        self.depth = 1
        self.kills = 0
        self.transition = 0.0
        self.departing = None
        self.intro = 0.0
        self.enemies = []
        self.flame_ids = {}
        self.flame_serial = 0
        self.enemy_pulses = []
        self.hatch_open = False
        # The base initializes four player slots so controller indexes stay stable.
        self.seats = frozenset(seats)
        if not self.seats or not self.seats <= set(range(4)):
            raise ValueError("Depth Run needs one to four player seats.")
        super().__init__(humans=len(self.seats), seed=seed, map_type="depth", **options)
        for p in self.players:
            p.alive = p.human = p.number in self.seats
        self.deploy_players()
        self.spawn_enemies()

    def build_standard_layout(self, _map_type):
        cx, cy = self.cols // 2, self.rows // 2
        self.hatch = (cx, self.rows - 2)
        self.spawn_cells = ((cx - 1, cy), (cx + 1, cy), (cx - 1, cy - 1), (cx + 1, cy - 1))
        interior = [(x, y) for y in range(1, self.rows - 1) for x in range(1, self.cols - 1)]
        # Keep the central runway, two side lanes and lower catwalk open.
        safe = {(x, y) for x, y in interior if abs(x - cx) <= 1 or y in (cy, self.rows - 3)
                or x in (4, self.cols - 5)
                or (abs(x - cx) <= 3 and abs(y - cy) <= 2)}
        self.walls = {(x, y) for y in range(self.rows) for x in range(self.cols)
                      if x in (0, self.cols - 1) or y in (0, self.rows - 1)}
        self.crates = set()
        for cell in interior:
            if cell in safe:
                continue
            x, y = cell
            roll = self.rng.random()
            if (x + self.depth) % 3 == 0 and y % 2 == 0 and roll < .78:
                self.walls.add(cell)
            elif roll < .15 + min(.10, self.depth * .025):
                self.crates.add(cell)
        # Clear an isolated center tile for solo; four clustered seats for co-op.
        self.reachable_floor = self.flood_floor((cx, cy))

    def flood_floor(self, origin):
        reached = {origin}
        queue = deque([origin])
        while queue:
            x, y = queue.popleft()
            for dx, dy in DIRECTIONS:
                cell = (x + dx, y + dy)
                if cell not in self.walls and cell not in self.crates and cell not in reached:
                    reached.add(cell)
                    queue.append(cell)
        return reached

    def deploy_players(self):
        solo = self.human_count == 1
        for p in self.players:
            if p.alive:
                p.x, p.y = ((self.cols // 2, self.rows // 2) if solo
                            else self.spawn_cells[p.number])
                p.move_target = None
                p.facing = (0, 1)
                p.slow_timer = p.weapon_cooldown = p.invulnerable = 0.0

    def spawn_enemies(self):
        self.enemies.clear()
        cx, cy = self.cols // 2, self.rows // 2
        available = sorted(cell for cell in self.reachable_floor
                           if distance(cell, (cx, cy)) >= 8 and distance(cell, self.hatch) >= 3)
        lineup = ENCOUNTERS[self.depth - 1] + "c" * (self.human_count - 1)
        for index, code in enumerate(lineup):
            kind = {"c": "crawler", "s": "skimmer", "w": "warden"}[code]
            candidates = [p for p in available
                          if (p[0] < cx) == (index % 2 == 0)
                          and (kind != "warden" or p[1] > cy)]
            cell = self.rng.choice(candidates or available)
            available.remove(cell)
            hp = SPECS[kind][0]
            self.enemies.append(Enemy(kind, *cell, hp, hp, self.rng.uniform(.8, 1.8)))

    def descend(self):
        self.cue("descend", self.hatch)
        if self.depth == MAX_LEVEL:
            self.result = "DEPTH RUN CLEARED"
            self.finished = True
            return
        self.departing = (self.walls, self.crates, self.hatch)
        self.depth += 1
        self.reset_hazards()
        self.flame_ids.clear()
        self.enemy_pulses.clear()
        self.build_standard_layout(self.map_type)
        for player in self.players:
            if player.alive:
                player.hp = min(3, player.hp + 1)
        self.deploy_players()
        self.spawn_enemies()
        self.transition = SLIDE_TIME
        self.intro = 1.3
        self.hatch_open = False

    def check_round_end(self):
        # A run ends on a team wipe or by taking the last deck's exit.
        if not any(p.alive for p in self.players):
            self.finished = True
            self.result = "SIGNAL LOST"

    def damage_player(self, p, damage):
        if not p.alive or p.invulnerable:
            return
        p.hp = max(0, p.hp - damage)
        p.invulnerable = 1.0
        self.cue("hurt", p.pos)
        if not p.hp:
            p.alive = False

    def eliminate(self, player, owner):
        # Real friendly fire is off in co-op; your own bombs can still cost a heart.
        if owner is None or owner == player.number:
            self.damage_player(player, 1)

    def use_ability(self, p):
        if self.finished or self.transition:
            return False
        return super().use_ability(p)

    def collect_item(self, p):
        # An upgrade that's maxed for you can still benefit a teammate.
        item = self.items.get(p.pos)
        if self.human_count > 1 and item in ("B", "F", "S"):
            fields = {"B": ("capacity", MAX_LEVEL), "F": ("power", MAX_LEVEL),
                      "S": ("speed", MAX_LEVEL - 1)}
            field, limit = fields[item]
            if getattr(p, field) >= limit:
                return
        super().collect_item(p)

    def destroy_crate(self, cell, owner=None):
        # Deck progression comes from enemy loot. Crates are cover/obstacles.
        if cell in self.crates:
            self.crates.remove(cell)
            self.award(owner, 50)

    def loot(self, enemy):
        x, y = enemy.pos
        choices = {"crawler": "FBS", "skimmer": "FFBS", "warden": "FB"}[enemy.kind]
        item = self.rng.choice(choices)
        dropped = [item]
        if enemy.kind == "warden":
            dropped.append(self.rng.choice(self.enabled_specials or "BS"))
        elif enemy.kind == "skimmer" and self.enabled_specials and self.rng.random() < .38:
            dropped.append(self.rng.choice(self.enabled_specials))
        for item in dropped:
            candidates = [(x, y)] + [(x + dx, y + dy) for dx, dy in DIRECTIONS]
            candidates = [c for c in candidates if c not in self.items
                          and c not in self.crates and c not in self.walls and c != self.hatch]
            if candidates:
                cell = min(candidates, key=lambda p: (p in self.fire, distance(p, (x, y))))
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
            self.award(owner, 300 if enemy.kind == "warden" else 150)
            self.loot(enemy)
            self.cue("enemy_down", enemy.pos)
        else:
            self.cue("hurt", enemy.pos)

    def explode(self, pos, power, slow=False, owner=None, *, planted=True):
        cells = super().explode(pos, power, slow, owner, planted=planted)
        if slow:
            for enemy in self.enemies:
                if enemy.pos in cells:
                    enemy.chill = 2.0
        else:
            self.flame_serial += 1
            self.flame_ids.update(dict.fromkeys(cells, self.flame_serial))
            for enemy in self.enemies:
                if enemy.pos in cells:
                    self.hit_enemy(enemy, 1, owner, self.flame_serial)
        return cells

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
                if cell in self.walls or cell in self.crates:
                    break
                ray.append(cell)
            if player_cells.intersection(ray):
                enemy.facing = (dx, dy)
                return tuple(ray), .78
        return (), 0

    def enemy_walkable(self, enemy, cell):
        # Crawlers don't recognize bombs as hazards and can be lured through them.
        if enemy.kind == "crawler":
            return self.in_bounds(cell) and cell not in self.walls and cell not in self.crates
        return self.walkable(cell)

    def route(self, enemy, targets):
        # Breadth-first search through floor tiles; only plan at intersections.
        queue = deque([(enemy.pos, None)])
        seen = {enemy.pos}
        while queue:
            cell, first = queue.popleft()
            if first is not None and cell in targets:
                return first
            for dx, dy in DIRECTIONS:
                nxt = cell[0] + dx, cell[1] + dy
                if nxt not in seen and self.enemy_walkable(enemy, nxt):
                    queue.append((nxt, first or nxt))
                    seen.add(nxt)
        return None

    def move_enemy(self, enemy, dt, targets):
        if enemy.target is None:
            if enemy.pos in targets:
                return
            enemy.target = self.route(enemy, targets)
        if enemy.target is None:
            return
        x, y = enemy.target
        dx, dy = x - enemy.x, y - enemy.y
        if dx or dy:
            enemy.facing = ((1 if dx > 0 else -1, 0) if dx else
                            (0, 1 if dy > 0 else -1))
        if not self.enemy_walkable(enemy, enemy.target):
            # A freshly planted bomb may block the route. Retreat to the last center.
            if enemy.pos != enemy.target:
                enemy.target = enemy.pos
                return
            if (enemy.x, enemy.y) == enemy.target:
                enemy.target = None
                return
        _, speed, _ = SPECS[enemy.kind]
        speed *= .35 if enemy.chill else 1
        if abs(dx) + abs(dy) <= speed * dt:
            enemy.x, enemy.y = enemy.target
            enemy.target = None
        else:
            enemy.x += enemy.facing[0] * speed * dt
            enemy.y += enemy.facing[1] * speed * dt

    def update_enemies(self, dt):
        self.enemy_pulses = [(cells, t - dt) for cells, t in self.enemy_pulses if t > dt]
        for enemy in self.enemies:
            if not enemy.hp:
                continue
            x, y = enemy.pos
            enemy.hit_flash = max(0, enemy.hit_flash - dt)
            enemy.cooldown = max(0, enemy.cooldown - dt)
            enemy.chill = max(0, enemy.chill - dt)
            if (x, y) in self.slow_blast:
                enemy.chill = 2
            players = [p for p in self.players if p.alive]
            if not players:
                break
            if enemy.windup > 0:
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
        if self.transition:
            self.transition = max(0.0, self.transition - dt)
            if not self.transition:
                self.departing = None
            return
        self.intro = max(self.intro - dt, 0)
        for p in self.players:
            p.invulnerable = max(0, p.invulnerable - dt)
        super().update(dt, directions, portal_holds)
        if self.finished:
            return
        self.flame_ids = {c: uid for c, uid in self.flame_ids.items() if c in self.fire}
        self.update_enemies(dt)
        self.check_round_end()
        if self.finished:
            return
        if not self.enemies and not self.hatch_open:
            self.hatch_open = True
            self.cue("portal", self.hatch)
        if self.hatch_open and any(p.alive and p.pos == self.hatch for p in self.players):
            self.descend()
