"""Blast Arena — local multiplayer Pygame arcade game."""
import math
import random
from collections import deque
from dataclasses import dataclass, field

import pygame as pg

import arena_art as art
import rogue_art
from arena_audio import Audio
from arena_settings import AudioOptions
from rogue_class_abilities import CLASS_INFO, SUPER_HOLD
from rogue_run import (
    CLASS_COLORS, MAX_LEVEL, ROGUE_CLASSES, ROGUE_COLS, ROGUE_DIFFICULTIES,
    SUPER_ITEM, RogueRun, aim_cardinal,
)
from crate_drop_rules import BASE_PICKUPS, DropConfigError, DropRules, load_drop_rules

COLS, ROWS, TILE = 17, 15, 40
WIDTH, HEIGHT = 1280, 720
CX = WIDTH // 2
OX, OY = 148, 88
ROGUE_OX = (WIDTH - ROGUE_COLS * TILE) // 2
DIRS = [(0, -1), (0, 1), (-1, 0), (1, 0)]
STARTER_POWER = 1
MOVE_SPEED = 2
ROCKET_STEP = 0.11
PUSH_STEP = 0.105
WEAPON_CHARGES = 2
WEAPON_ITEMS = "LRT"
NPC_PROFILES = {
    "easy": "Uses pickups on crates and doesn't hunt players.",
    "medium": "Clears crates, uses pickups and attacks when it has a shot.",
    "hard": "Looks for attack angles, but takes a moment to react.",
}
NPC_DIFFICULTIES = tuple(NPC_PROFILES)
HARD_REACTION_TIME = 0.24
PAD_ACTIONS = ("bomb", "pause", "laser", "rocket", "portal", "fullscreen", "audio", "sentry")
PAD_BUTTONS = (0, 7, 1, 2, 5, 6, 3, 4)
STANDARD_PAD_BUTTONS = {
    pg.CONTROLLER_BUTTON_A: "bomb",
    pg.CONTROLLER_BUTTON_START: "pause",
    pg.CONTROLLER_BUTTON_B: "laser",
    pg.CONTROLLER_BUTTON_X: "rocket",
    pg.CONTROLLER_BUTTON_RIGHTSHOULDER: "portal",
    pg.CONTROLLER_BUTTON_BACK: "fullscreen",
    pg.CONTROLLER_BUTTON_Y: "audio",
    pg.CONTROLLER_BUTTON_LEFTSHOULDER: "sentry",
}
SETUP_BUTTON = pg.Rect(CX - 160, 505, 320, 56)
START_BUTTON = pg.Rect(CX - 160, 580, 320, 56)
BACK_BUTTON = pg.Rect(CX - 300, 580, 128, 56)
FULLSCREEN_BUTTON = pg.Rect(WIDTH - 212, 24, 188, 38)
AUDIO_BUTTON = pg.Rect(WIDTH - 412, 24, 188, 38)
DISPLAY_MENU_STATES = ("players", "controls", "setup", "class_select", "pause", "audio")
AUDIO_FIELDS = (("music_enabled", "Soundtrack"), ("music_volume", "Music volume"),
                ("sfx_volume", "Effects volume"))
AUDIO_BACK = pg.Rect(CX - 87, 543, 174, 50)
MENU_KEYS = {
    pg.K_LEFT: (-1, 0), pg.K_a: (-1, 0), pg.K_RIGHT: (1, 0), pg.K_d: (1, 0),
    pg.K_UP: (0, -1), pg.K_w: (0, -1), pg.K_DOWN: (0, 1), pg.K_s: (0, 1),
}
WEAPON_ABILITIES = {"L": "laser", "R": "rocket", "T": "slow bomb"}
ROGUE_WEAPON_KEYS = {pg.K_q: "L", pg.K_r: "R", pg.K_e: "T", pg.K_f: "U"}
ROGUE_PAD_ACTIONS = {"laser": "L", "audio": "R", "portal": "T", "sentry": "U"}
CLASS_CHOICES = ("random", "classic", *ROGUE_CLASSES)
PICKUP_LABELS = {
    "B": "Extra bomb", "F": "Longer blast", "S": "Speed boost",
    "L": "Laser pistol", "R": "Rocket launcher", "T": "Slow bomb", "P": "Push",
}
DEBUG_WEIGHT_PANEL = pg.Rect(713, 221, 406, 350)
RESET_WEIGHTS = pg.Rect(729, 522, 374, 32)
COLORS = [
    (73, 220, 255),
    (255, 107, 173),
    (255, 199, 82),
    (163, 131, 255),
]
SPAWNS = [(1, 1), (COLS - 2, ROWS - 2), (COLS - 2, 1), (1, ROWS - 2)]
MAPS = {
    "normal": ("Normal", "Classic arena with fixed pillars."),
    "random": ("Random Maze", "A fresh maze each match."),
    "portal": ("Portal Works", "Two pairs of pads link opposite corners."),
    "maze_portals": ("Maze + Portals", "A fresh maze with two pairs of linked pads."),
}
PORTAL_HOLD = 0.30
PORTAL_STAND = 0.45
PORTAL_FLASH = 0.36
# Matching numbers connect. Each spawn has a pad two steps away and
# the fixed crate pattern makes the first moves fair from every corner.
PORTAL_WORKS = (
    "#################",
    "#..1.++.+.++.2..#",
    "#.#.#.#.+.#.#.#.#",
    "#..++.+.+.+.++..#",
    "#+#.#+#...#+#.#+#",
    "#.+.++..+..++.+.#",
    "#.#.#.##.##.#.#.#",
    "#.++..+...+..++.#",
    "#.#.#.##.##.#.#.#",
    "#.+.++..+..++.+.#",
    "#+#.#+#...#+#.#+#",
    "#..++.+.+.+.++..#",
    "#.#.#.#.+.#.#.#.#",
    "#..2.++.+.++.1..#",
    "#################",
)


@dataclass
class Player:
    x: float
    y: float
    number: int
    human: bool
    alive: bool = True
    capacity: int = 1
    power: int = STARTER_POWER
    speed: int = 0
    move_target: tuple = None
    think: float = 0
    facing: tuple = (1, 0)
    weapon_cooldown: float = 0
    ability: str = "bomb"
    charges: int = 0
    slow_timer: float = 0
    score: int = 0
    attack_opportunity: tuple | None = None
    attack_ready_at: float = 0
    hazard_seen: bool = False
    hazard_ready_at: float = 0
    portal_charge: float = 0
    portal_charging: tuple | None = None
    portal_arrival: tuple | None = None
    portal_latched: bool = False
    portal_blocked: bool = False
    can_push: bool = False
    hp: int = 3
    invulnerable: float = 0.0
    moving: bool = False
    max_hp: int = 3
    rogue_class: str = "classic"
    shield_wait: float = 0.0
    class_wait: float = 0.0
    super_wait: float = 0.0
    super_ready: bool = False
    action_hold: float | None = None
    specials: dict = field(default_factory=dict)

    @property
    def pos(self):
        return math.floor(self.x + 0.5), math.floor(self.y + 0.5)

    @property
    def move_speed(self):
        return (MOVE_SPEED + 0.34 * self.speed) * (0.25 if self.slow_timer > 0 else 1)


@dataclass
class Bomb:
    pos: tuple
    owner: int
    power: int
    fuse: float = 2.5
    slow: bool = False
    noticed_by: frozenset = frozenset()
    age: float = 0.0
    slide_direction: tuple | None = None
    slide_wait: float = 0.0
    rogue_motion: str | None = None
    rogue_direction: tuple = (0, 0)
    rogue_wait: float = 0.0
    rogue_steps: int = 0
    rogue_radius: float = 0.0
    rogue_damage: int = 1
    rogue_super: bool = False
    rogue_bonus: bool = False


@dataclass
class Rocket:
    pos: tuple
    direction: tuple
    step_timer: float = ROCKET_STEP
    owner: int = -1
    origin: tuple = None


def special_drop_codes(weapons, slow_bombs):
    return ("LR" if weapons else "") + ("T" if slow_bombs else "")


class Arena:
    cols, rows = COLS, ROWS
    is_rogue = False
    burn_pickups = True
    upgrade_cap = MAX_LEVEL

    def __init__(self, humans=1, seed=None, map_type="normal", *,
                 weapons=True, slow_bombs=True, npc_difficulty="medium", drop_rules=None, sound=None):
        if npc_difficulty not in NPC_DIFFICULTIES:
            raise ValueError(f"Unknown NPC difficulty: {npc_difficulty}")
        self.npc_difficulty = npc_difficulty
        self.enabled_specials = special_drop_codes(weapons, slow_bombs)
        rules = drop_rules if drop_rules is not None else load_drop_rules()
        self.drop_rules = rules.for_match(self.enabled_specials)
        self.drop_rules_after_push = DropRules(self.drop_rules.chance_percent, tuple(
            (item, weight) for item, weight in self.drop_rules.weights if item != "P"
        ))
        self.rng = random.Random(seed)
        self.map_type = map_type
        self.sound = sound
        self.portals = {}
        self.portal_marks = {}
        self.portal_flashes = {}
        if map_type == "portal":
            self.build_portal_works()
        else:
            self.build_standard_layout("random" if map_type == "maze_portals" else map_type)
            if map_type == "maze_portals":
                self.build_maze_portals()

        self.players = [
            Player(x, y, i, i < humans, facing=(1 if x == 1 else -1, 0))
            for i, (x, y) in enumerate(SPAWNS)
        ]
        self.human_count = humans
        self.time = 180.0
        self.finished = False
        self.result = ""
        self.reset_hazards()

    def reset_hazards(self):
        self.bombs = []
        self.rockets = []
        self.beams = []
        self.fire = {}
        self.blast_visuals = []
        self.fire_owner = {}
        self.fire_planted = {}
        self.slow_blast = {}
        self.slow_owner = {}
        self.slow_scored = {}
        self.items = {}

    def cue(self, name, cell):
        if self.sound is not None:
            self.sound(name, 2 * cell[0] / (self.cols - 1) - 1)

    def build_portal_works(self):
        layout = {(x, y): mark for y, row in enumerate(PORTAL_WORKS)
                  for x, mark in enumerate(row)}
        self.walls = {cell for cell, mark in layout.items() if mark == "#"}
        self.crates = {cell for cell, mark in layout.items() if mark == "+"}
        for mark in ("1", "2"):
            left, right = (cell for cell, m in layout.items() if m == mark)
            self.link_portals(left, right, int(mark))

    def link_portals(self, left, right, mark):
        self.portals.update({left: right, right: left})
        self.portal_marks.update({left: mark, right: mark})

    def build_maze_portals(self):
        pads = []
        for spawn in SPAWNS:
            paths = {spawn: ()}
            queue = deque([spawn])
            while queue:
                current = queue.popleft()
                route = paths[current]
                if len(route) == 5:
                    continue
                x, y = current
                for dx, dy in DIRS:
                    nxt = (x + dx, y + dy)
                    if nxt not in paths and nxt not in self.walls:
                        paths[nxt] = (*route, nxt)
                        queue.append(nxt)
            # Favor unblocked approaches; clear just this route if crates obstruct it.
            choices = [cell for cell, route in paths.items() if 3 <= len(route) <= 5]
            fewest_crates = min(sum(cell in self.crates for cell in paths[c]) for c in choices)
            pad = self.rng.choice([c for c in choices
                                   if sum(cell in self.crates for cell in paths[c]) == fewest_crates])
            self.crates.difference_update(paths[pad])
            pads.append(pad)
        self.link_portals(*pads[:2], 1)
        self.link_portals(*pads[2:], 2)

    def build_standard_layout(self, map_type):
        if map_type == "random":
            # Carve a connected maze before placing destructible boxes.
            self.walls = {(x, y) for y in range(ROWS) for x in range(COLS)}
            stack = [(1, 1)]
            self.walls.remove((1, 1))
            while stack:
                x, y = stack[-1]
                options = [(x + 2 * dx, y + 2 * dy, dx, dy) for dx, dy in DIRS
                           if 0 < x + 2 * dx < COLS - 1
                           and 0 < y + 2 * dy < ROWS - 1
                           and (x + 2 * dx, y + 2 * dy) in self.walls]
                if not options:
                    stack.pop()
                    continue
                nx, ny, dx, dy = self.rng.choice(options)
                self.walls.remove((x + dx, y + dy))
                self.walls.remove((nx, ny))
                stack.append((nx, ny))
        else:
            self.walls = {
                (x, y) for y in range(ROWS) for x in range(COLS)
                if x in (0, COLS - 1) or y in (0, ROWS - 1)
                or (x % 2 == 0 and y % 2 == 0)
            }

        clear = set()
        for x, y in SPAWNS:
            clear.update([
                (x, y),
                (x + (1 if x == 1 else -1), y),
                (x, y + (1 if y == 1 else -1)),
            ])

        self.walls.difference_update(clear)

        if map_type == "random":
            # Carve a loop through the four corner regions. Each spawn can
            # reach the others without passing through a third spawn tile.
            for x in range(1, COLS - 1):
                self.walls.discard((x, 3))
                self.walls.discard((x, ROWS - 4))
            for y in range(1, ROWS - 1):
                self.walls.discard((3, y))
                self.walls.discard((COLS - 4, y))
            for x, y in SPAWNS:
                dx = 1 if x == 1 else -1
                self.walls.discard((x + dx, y))
                self.walls.discard((x + 2 * dx, y))

        self.crates = {
            (x, y)
            for y in range(1, ROWS - 1)
            for x in range(1, COLS - 1)
            if (x, y) not in self.walls | clear
            and self.rng.random() < (0.35 if map_type == "random" else 0.66)
        }

    def rays(self, pos, power):
        cells = {pos}
        for dx, dy in DIRS:
            for step in range(1, power + 1):
                cell = pos[0] + dx * step, pos[1] + dy * step
                if not self.in_bounds(cell) or cell in self.walls:
                    break
                cells.add(cell)
                if cell in self.crates:
                    break
        return cells

    def danger(self, extra=None, observer=None):
        cells = set(self.fire)
        for b in self.bombs + ([extra] if extra else []):
            if b.slow:
                if observer is not None and (observer.number == b.owner or
                                             observer.number in b.noticed_by):
                    cells.add(b.pos)
            else:
                cells.update(self.rays(b.pos, b.power))
                if b.slide_direction:
                    # Bots can't know who will intercept a slide, so respect
                    # the potential blast from every tile along its path.
                    dx, dy = b.slide_direction
                    steps = max(0, 1 + math.floor((b.fuse - b.slide_wait) / PUSH_STEP))
                    cell = b.pos
                    for _ in range(steps):
                        if cell in self.fire:
                            break
                        cell = cell[0] + dx, cell[1] + dy
                        if not self.bomb_slide_clear(cell):
                            break
                        cells.update(self.rays(cell, b.power))
        for rocket in self.rockets:
            cells.update(self.rocket_danger(rocket.pos, rocket.direction))
        return cells

    def rocket_danger(self, origin, direction, ignore_player=None, *, ignore_players=False):
        """Cells a rocket could hit, including blasts if something crosses its path."""
        danger = set()
        x, y = origin
        dx, dy = direction
        previous = origin
        first = True
        while True:
            cell = x + dx, y + dy
            if cell in self.walls or cell in self.crates:
                danger.update(self.rays(previous, STARTER_POWER))
                break
            occupied = (any(b.pos == cell and not b.slow for b in self.bombs) or
                        (not ignore_players and any(
                            p.alive and p is not ignore_player and p.pos == cell
                            for p in self.players
                        )))
            if not first or occupied:
                danger.update(self.rays(cell, STARTER_POWER))
            if occupied:
                break
            previous = cell
            x, y = cell
            first = False
        # Account for bombs that the rocket or its explosion could set off.
        remaining = list(self.bombs)
        while True:
            triggered = [b for b in remaining if b.pos in danger]
            if not triggered:
                break
            for bomb in triggered:
                if not bomb.slow:
                    danger.update(self.rays(bomb.pos, bomb.power))
                remaining.remove(bomb)
        return danger

    def in_bounds(self, cell):
        return 0 <= cell[0] < self.cols and 0 <= cell[1] < self.rows

    def walkable(self, cell):
        return (
            self.in_bounds(cell)
            and cell not in self.walls
            and cell not in self.crates
            and all(b.pos != cell or b.slow for b in self.bombs)
        )

    def move(self, p, direction, dt):
        if direction == (0, 0):
            return

        dx, dy = direction
        if p.move_target is not None:
            target_x, target_y = p.move_target
            # A reversal stays on the same centerline. A turn waits for the intersection.
            if dx * (target_x - p.x) < 0:
                p.move_target = target_x + dx, target_y
            elif dy * (target_y - p.y) < 0:
                p.move_target = target_x, target_y + dy

        distance = p.move_speed * dt
        while distance > 0 and p.alive:
            if p.move_target is None:
                x, y = p.pos
                target = x + dx, y + dy
                if not self.walkable(target) and not self.push_bomb(p, target, direction):
                    p.facing = direction
                    return
                p.move_target = target

            target_x, target_y = p.move_target
            p.facing = (
                (1 if target_x > p.x else -1, 0) if target_x != p.x
                else (0, 1 if target_y > p.y else -1)
            )
            distance = self.advance_move(p, distance)

    def bomb_slide_clear(self, cell):
        return (self.walkable(cell)
                and not any(bomb.pos == cell for bomb in self.bombs)
                and not any(p.alive and p.pos == cell for p in self.players))

    def push_bomb(self, p, cell, direction):
        if not p.can_push:
            return False
        bomb = next((b for b in self.bombs if b.pos == cell and not b.slow), None)
        next_cell = cell[0] + direction[0], cell[1] + direction[1]
        if (bomb is None or bomb.fuse <= 0 or cell in self.fire
                or not self.bomb_slide_clear(next_cell)):
            return False
        # Reserve the first open square immediately so the kicker can follow.
        bomb.pos = next_cell
        bomb.slide_direction = direction
        bomb.slide_wait = PUSH_STEP
        self.cue("kick", cell)
        return True

    def slide_bomb(self, bomb, dt):
        if not bomb.slide_direction:
            return
        dx, dy = bomb.slide_direction
        # A bomb whose fuse expires midway through the frame cannot travel
        # farther than the fuse allows, or skip across a live explosion.
        move_time = min(dt, max(0, bomb.fuse))
        while bomb.slide_wait <= move_time and bomb.pos not in self.fire:
            cell = bomb.pos[0] + dx, bomb.pos[1] + dy
            if not self.bomb_slide_clear(cell):
                # An already-moving bomb detonates on impact. The normal
                # blast/chain-reaction loop handles scoring and nearby bombs.
                bomb.slide_direction = None
                bomb.fuse = 0
                return
            bomb.pos = cell
            move_time -= bomb.slide_wait
            bomb.slide_wait = PUSH_STEP
        bomb.slide_wait -= move_time

    def advance_move(self, p, distance):
        cell = p.pos
        blocked = p.move_target != cell and not self.walkable(p.move_target)
        if blocked:
            p.move_target = cell

        target_x, target_y = p.move_target
        dx, dy = target_x - p.x, target_y - p.y
        remaining = abs(dx) + abs(dy)
        if distance >= remaining:
            p.x, p.y = float(target_x), float(target_y)
            p.move_target = None
        elif dx:
            p.x += math.copysign(distance, dx)
        else:
            p.y += math.copysign(distance, dy)

        if p.pos != cell:
            self.enter_tile(p)

        return 0 if blocked else max(0, distance - remaining)

    def enter_tile(self, p):
        self.collect_item(p)
        for bomb in self.bombs:
            if bomb.slow and bomb.pos == p.pos:
                bomb.fuse = 0
        if p.pos in self.fire:
            self.touch_fire(p)
        if p.pos in self.slow_blast:
            self.apply_slow(p, p.pos)

    def portal_destination(self, p):
        exit_cell = self.portals.get(p.pos)
        if (p.alive and exit_cell is not None and exit_cell not in self.fire
                and self.walkable(exit_cell)):
            return exit_cell
        return None

    def charge_portal(self, p, held, dt, *, standing=False):
        cell = p.pos
        if p.portal_arrival != cell:
            p.portal_arrival = None
        if not held:
            p.portal_latched = False
        manual = held and not p.portal_latched
        passive = standing and not held and p.portal_arrival != cell
        charging = (cell, manual) if cell in self.portals and (manual or passive) else None
        destination = self.portal_destination(p) if charging else None
        p.portal_blocked = charging is not None and destination is None
        if charging != p.portal_charging or destination is None:
            p.portal_charge = 0
        p.portal_charging = charging
        if destination is None:
            return False
        p.portal_charge += dt / (PORTAL_HOLD if manual else PORTAL_STAND)
        if p.portal_charge + 1e-9 < 1:
            return False

        self.portal_flashes[cell] = self.portal_flashes[destination] = PORTAL_FLASH
        p.x, p.y = map(float, destination)
        p.move_target = None
        p.portal_charge = 0
        p.portal_charging = None
        p.portal_arrival = destination
        p.portal_latched = held
        self.enter_tile(p)
        self.cue("portal", destination)
        return True

    def bot_wants_portal(self, p):
        if p.move_target is not None or p.portal_latched or not self.crates:
            return False
        destination = self.portal_destination(p)
        if destination is None:
            return False
        danger = self.danger()
        if p.pos in danger or destination in danger or destination in self.slow_tiles():
            return False

        def distance_to_crate(cell):
            return min(abs(x - cell[0]) + abs(y - cell[1]) for x, y in self.crates)

        # Opportunistic only: don't change the NPCs' normal routes or target priorities.
        return distance_to_crate(destination) + 2 < distance_to_crate(p.pos)

    def collect_item(self, p):
        if self.items.get(p.pos) == "P" and (not p.human or p.can_push):
            return  # Leave it for a player who doesn't have the unlock yet.
        item = self.items.pop(p.pos, None)
        if item == "P":
            p.can_push = True
        elif item == "B":
            p.capacity = min(self.upgrade_cap, p.capacity + 1)
        elif item == "F":
            p.power = min(self.upgrade_cap, p.power + 1)
        elif item == "S":
            p.speed = min(self.upgrade_cap - 1, p.speed + 1)
        elif item in WEAPON_ABILITIES and item in self.enabled_specials:
            p.ability = WEAPON_ABILITIES[item]
            p.charges = WEAPON_CHARGES
        if item is not None:
            self.cue("pickup", p.pos)

    def place(self, p):
        if (
            not p.alive or p.ability not in ("bomb", "slow bomb")
            or any(b.pos == p.pos for b in self.bombs)
            or (p.ability == "bomb" and
                sum(b.owner == p.number and not b.slow and not b.rogue_bonus for b in self.bombs) >= p.capacity)
        ):
            return False

        slow = p.ability == "slow bomb"
        noticed = frozenset(q.number for q in self.players
                            if not q.human and self.rng.random() < 0.5) if slow else frozenset()
        self.bombs.append(Bomb(p.pos, p.number, min(p.power, self.upgrade_cap), slow=slow, noticed_by=noticed))
        self.cue("plant", p.pos)
        if slow:
            p.charges -= 1
            if p.charges <= 0:
                p.ability = "bomb"
        return True

    def award(self, owner, points):
        if owner is not None and 0 <= owner < len(self.players):
            self.players[owner].score += points

    def touch_fire(self, player):
        self.eliminate(player, self.fire_owner.get(player.pos))

    def eliminate(self, player, owner):
        if player.alive:
            player.alive = False
            self.cue("hurt", player.pos)
            if owner != player.number:
                self.award(owner, 1000)

    def apply_slow(self, player, cell):
        player.slow_timer = 5.0
        scored = self.slow_scored[cell]
        if player.number not in scored:
            scored.add(player.number)
            owner = self.slow_owner.get(cell)
            if owner != player.number:
                self.award(owner, 100)

    def destroy_crate(self, cell, owner=None):
        if cell in self.crates:
            self.crates.remove(cell)
            self.award(owner, 50)
            earned = (owner is not None and 0 <= owner < len(self.players)
                      and self.players[owner].can_push)
            needed = any(p.human and p.alive and not p.can_push for p in self.players)
            rules = self.drop_rules if needed and not earned else self.drop_rules_after_push
            item = rules.roll(self.rng)
            if item is not None:
                self.items[cell] = item

    def shoot(self, p, weapon):
        if self.finished or not p.alive or p.weapon_cooldown > 0:
            return

        if weapon != p.ability or p.charges <= 0:
            return
        if weapon == "rocket":
            self.cue("shoot", p.pos)
            p.charges -= 1
            self.rockets.append(Rocket(p.pos, p.facing, owner=p.number, origin=p.pos))
            p.weapon_cooldown = 0.8
        elif weapon == "laser":
            self.cue("shoot", p.pos)
            p.charges -= 1
            dx, dy = p.facing
            x, y = p.pos
            while True:
                x, y = x + dx, y + dy
                cell = x, y
                if not self.in_bounds(cell) or cell in self.walls:
                    break
                if cell in self.crates:
                    self.destroy_crate(cell, p.number)
                    break
                for bomb in self.bombs:
                    if bomb.pos == cell:
                        bomb.fuse = 0
                self.laser_hit(cell, p.number)
            self.beams.append((p.pos, cell, 0.14))
            p.weapon_cooldown = 0.45
        if p.charges == 0:
            p.ability = "bomb"

    def laser_hit(self, cell, owner):
        for opponent in self.players:
            if opponent.alive and opponent.pos == cell:
                self.eliminate(opponent, owner)

    def use_ability(self, p):
        if p.ability in ("bomb", "slow bomb"):
            return self.place(p)
        self.shoot(p, p.ability)

    def explode(self, pos, power, slow=False, owner=None, *, planted=True, cells=None, visual=True, sound=None):
        if cells is None:
            cells = {pos} if slow else self.rays(pos, min(power, self.upgrade_cap))
        self.cue(sound or ("freeze" if slow else "blast"), pos)
        if not slow and visual:
            self.blast_visuals.append((pos, frozenset(cells), 0.65, planted))
        for cell in cells:
            if slow:
                self.slow_blast[cell] = 0.65
                self.slow_owner[cell] = owner
                self.slow_scored[cell] = set()
            else:
                if self.burn_pickups:
                    self.items.pop(cell, None)
                self.destroy_crate(cell, owner)
                self.fire[cell] = 0.65
                self.fire_owner[cell] = owner
                self.fire_planted[cell] = planted
        if slow:
            for player in self.players:
                if player.alive and player.pos in cells:
                    self.apply_slow(player, player.pos)
        else:
            for player in self.players:
                if player.alive and player.pos in cells:
                    self.touch_fire(player)
        return cells

    def rocket_target_at(self, cell):
        return False

    def rocket_can_hit_player(self, player, rocket):
        return player.alive

    def update_rockets(self, dt, previous_positions=None):
        active = []
        for rocket in self.rockets:
            dx, dy = rocket.direction
            progress = 1 - rocket.step_timer / ROCKET_STEP
            start = (rocket.pos[0] + dx * progress, rocket.pos[1] + dy * progress)
            rocket.step_timer -= dt
            while rocket.step_timer <= 0:
                cell = rocket.pos[0] + dx, rocket.pos[1] + dy
                if not self.in_bounds(cell) or cell in self.walls or cell in self.crates:
                    self.explode(rocket.pos, STARTER_POWER, owner=rocket.owner, planted=False)
                    break
                rocket.pos = cell
                if any(b.pos == cell and not b.slow for b in self.bombs):
                    self.explode(cell, STARTER_POWER, owner=rocket.owner, planted=False)
                    break
                if (self.rocket_target_at(cell) or any(p.pos == cell and self.rocket_can_hit_player(p, rocket)
                                                       for p in self.players)):
                    self.explode(cell, STARTER_POWER, owner=rocket.owner, planted=False)
                    break
                rocket.step_timer += ROCKET_STEP
            else:
                progress = 1 - rocket.step_timer / ROCKET_STEP
                end = (rocket.pos[0] + dx * progress, rocket.pos[1] + dy * progress)
                hit = None
                for player in self.players:
                    if not self.rocket_can_hit_player(player, rocket):
                        continue
                    if player.number == rocket.owner and rocket.pos == rocket.origin:
                        continue
                    old = (previous_positions or {}).get(player.number, (player.x, player.y))
                    # Check the closest approach of the moving rocket and player.
                    rx, ry = start[0] - old[0], start[1] - old[1]
                    vx = (end[0] - start[0]) - (player.x - old[0])
                    vy = (end[1] - start[1]) - (player.y - old[1])
                    speed_sq = vx * vx + vy * vy
                    t = max(0, min(1, -(rx * vx + ry * vy) / speed_sq)) if speed_sq else 0
                    if (rx + t * vx) ** 2 + (ry + t * vy) ** 2 <= 0.45 ** 2:
                        hit = player
                        break
                if hit:
                    self.explode(hit.pos, STARTER_POWER, owner=rocket.owner, planted=False)
                else:
                    active.append(rocket)
        self.rockets = active

    def escape(self, start, danger, *, avoid=()):
        queue = deque([(start, [])])
        seen = {start}

        while queue:
            cell, route = queue.popleft()
            if cell not in danger:
                return route

            for d in DIRS:
                nxt = cell[0] + d[0], cell[1] + d[1]
                if (
                    nxt not in seen
                    and self.walkable(nxt)
                    and nxt not in self.fire
                    and nxt not in avoid
                ):
                    seen.add(nxt)
                    queue.append((nxt, route + [d]))

        return None

    def rocket_targets(self, p, origin):
        targets = []
        for direction in DIRS:
            x, y = origin
            dx, dy = direction
            distance = 0
            while True:
                x, y = x + dx, y + dy
                distance += 1
                cell = x, y
                if cell in self.walls or any(b.pos == cell and not b.slow for b in self.bombs):
                    break
                enemy = any(q.alive and q.number != p.number and q.pos == cell
                            for q in self.players)
                crate = cell in self.crates
                if enemy or crate:
                    if origin not in self.rocket_danger(origin, direction, p):
                        # Prefer a nearby opponent, then a crate, then a distant opponent.
                        priority = 0 if enemy and distance <= 5 else 1 if crate else 2
                        targets.append((priority, distance, direction))
                    break
        return sorted(targets)

    def rocket_crate_route(self, p, danger):
        queue = deque([(p.pos, None)])
        seen = {p.pos}
        while queue:
            cell, first = queue.popleft()
            if first is not None and any(t[0] == 1 for t in self.rocket_targets(p, cell)):
                return first
            for dx, dy in DIRS:
                nxt = cell[0] + dx, cell[1] + dy
                if nxt not in seen and nxt not in danger and self.walkable(nxt):
                    seen.add(nxt)
                    queue.append((nxt, first or (dx, dy)))
        return None

    def hunt_target(self, p, danger):
        """Find a nearby target, preferring humans on medium only."""
        opponents = {
            q.pos: q for q in self.players if q.alive and q is not p
            and (q.human or self.npc_difficulty == "hard")
        }
        queue = deque([(p.pos, [])])
        seen = {p.pos}
        while queue:
            cell, route = queue.popleft()
            if route and cell in opponents:
                return opponents[cell], route
            if len(route) >= (7 if self.npc_difficulty == "hard" else 4):
                continue
            for dx, dy in DIRS:
                nxt = cell[0] + dx, cell[1] + dy
                if nxt not in seen and nxt not in danger and self.walkable(nxt):
                    seen.add(nxt)
                    queue.append((nxt, route + [(dx, dy)]))
        return None, None

    def clear_shot(self, origin, target, *, allow_target_crate=False):
        dx = target[0] - origin[0]
        dy = target[1] - origin[1]
        if (dx and dy) or not (dx or dy):
            return None
        direction = ((1 if dx > 0 else -1), 0) if dx else (0, (1 if dy > 0 else -1))
        cell = origin
        while cell != target:
            cell = cell[0] + direction[0], cell[1] + direction[1]
            if (cell in self.walls
                    or (cell in self.crates and not (cell == target and allow_target_crate))
                    or any(b.pos == cell for b in self.bombs)):
                return None
        return direction

    def bot_route(self, p, danger, goal, max_steps):
        """First safe step toward a reachable tactical position."""
        queue = deque([(p.pos, None, 0)])
        seen = {p.pos}
        while queue:
            cell, first, steps = queue.popleft()
            if first is not None and goal(cell):
                return first
            if steps >= max_steps:
                continue
            for dx, dy in DIRS:
                nxt = cell[0] + dx, cell[1] + dy
                if nxt not in seen and nxt not in danger and self.walkable(nxt):
                    seen.add(nxt)
                    queue.append((nxt, first or (dx, dy), steps + 1))
        return None

    def slow_tiles(self):
        return {bomb.pos for bomb in self.bombs if bomb.slow} | self.slow_blast.keys()

    def bot_can_bomb(self, p, cell, *, approach=False):
        imagined = Bomb(cell, p.number, p.power)
        easy = self.npc_difficulty == "easy"
        # Traps along the approach will already have been triggered by arrival.
        # Before planting, check the bot's actual speed and a trap-free escape.
        plan_ahead = easy and approach
        avoid = self.slow_tiles() if easy and not plan_ahead else ()
        observer = None if plan_ahead else p
        route = self.escape(cell, self.danger(imagined, observer=observer), avoid=avoid)
        speed = MOVE_SPEED + 0.34 * p.speed if plan_ahead else p.move_speed
        # Include the next decision and hard's possible dodge delay in the fuse budget.
        return bool(route) and len(route) / speed + 0.4 < imagined.fuse

    def bot_attack_ready(self, p, opportunity):
        """Hard must see the same opportunity for a human-scale wind-up."""
        if self.npc_difficulty != "hard":
            return True
        if p.attack_opportunity != opportunity:
            p.attack_opportunity = opportunity
            p.attack_ready_at = self.time - HARD_REACTION_TIME
        return self.time <= p.attack_ready_at

    def bot_dodge(self, p, danger, blast_danger):
        p.attack_opportunity = None
        if self.npc_difficulty == "hard" and not p.hazard_seen:
            p.hazard_seen = True
            planned_blast = any(b.owner == p.number and b.pos == p.pos for b in self.bombs)
            p.hazard_ready_at = self.time - (0 if planned_blast else HARD_REACTION_TIME)
        if self.npc_difficulty == "hard" and self.time > p.hazard_ready_at:
            return None
        # A slowdown is preferable to staying in an explosion's path.
        hazard = blast_danger if p.pos in blast_danger else danger
        if self.npc_difficulty == "easy":
            route = self.escape(p.pos, hazard, avoid=self.slow_tiles())
            if route:
                return route[0]
        route = self.escape(p.pos, hazard)
        return route[0] if route else None

    def easy_rocket_safe(self, p, origin, direction):
        dx, dy = direction
        # The first two tiles must be open: impact one tile away can hit the shooter.
        if not all(self.walkable((origin[0] + dx * step, origin[1] + dy * step))
                   for step in (1, 2)):
            return False

        # Allow incidental hits downrange, but not a collision near the muzzle.
        # Include motion until the rocket has cleared the first tile, plus one frame.
        for other in self.players:
            if other is p or not other.alive:
                continue
            rx, ry = other.x - origin[0], other.y - origin[1]
            along = rx * dx + ry * dy
            across = rx * dy - ry * dx
            reach = 0.5 + (MOVE_SPEED + 0.34 * other.speed) * (2 * ROCKET_STEP + 0.05)
            if (max(-along, 0, along - 1) + abs(across)) <= reach:
                return False

        # People downrange might move away before the rocket reaches them.
        splash = self.rocket_danger(origin, direction, ignore_players=True)
        # A crate removed by the impact could open a path for a secondary blast.
        return origin not in splash and not any(
            not bomb.slow and bomb.pos in splash for bomb in self.bombs
        )

    def easy_crate_shot(self, p, origin):
        """Find a crate aim point without scoring or choosing any player target."""
        shots = []
        bombs = {bomb.pos for bomb in self.bombs}
        for dx, dy in DIRS:
            x, y = origin
            distance = 0
            while True:
                x, y = x + dx, y + dy
                distance += 1
                cell = (x, y)
                if (not (0 <= x < COLS and 0 <= y < ROWS)
                        or cell in self.walls or cell in bombs):
                    break
                if cell in self.crates:
                    if p.ability == "laser" or self.easy_rocket_safe(p, origin, (dx, dy)):
                        shots.append((distance, (dx, dy)))
                    break
        return min(shots, key=lambda shot: shot[0])[1] if shots else None

    def bot_direction(self, p):
        x, y = p.pos
        difficulty = self.npc_difficulty
        blast_danger = self.danger()
        # Easy accepts the slowdown when taking a route to crates or pickups.
        danger = blast_danger if difficulty == "easy" else self.danger(observer=p)

        if p.pos in danger:
            return self.bot_dodge(p, danger, blast_danger)
        p.hazard_seen = False

        if difficulty == "easy" and p.ability in ("laser", "rocket"):
            direction = self.easy_crate_shot(p, p.pos)
            if direction:
                if p.weapon_cooldown <= 0:
                    p.facing = direction
                    self.use_ability(p)
                return None
            if self.crates:
                return self.bot_route(
                    p, danger, lambda cell: self.easy_crate_shot(p, cell), COLS * ROWS,
                )
            return None

        if difficulty == "easy" and p.ability == "bomb" and self.items:
            specials = set(self.enabled_specials)
            route = self.bot_route(
                p, danger, lambda cell: self.items.get(cell) in specials,
                4,
            )
            if route:
                return route

        if difficulty != "easy" and p.ability in ("laser", "rocket"):
            opponent, route = self.hunt_target(p, danger)
            if opponent:
                direction = self.clear_shot(p.pos, opponent.pos)
                safe = (p.ability == "laser" or not direction or
                        p.pos not in self.rocket_danger(p.pos, direction, p))
                if direction and safe:
                    p.facing = direction
                    if (p.weapon_cooldown <= 0 and
                            self.bot_attack_ready(p, (p.pos, p.ability, direction, opponent.number))):
                        self.use_ability(p)
                        p.attack_opportunity = None
                    return
                p.attack_opportunity = None
                if p.ability == "rocket" and direction and not safe:
                    retreat = (-direction[0], -direction[1])
                    cell = (x + retreat[0], y + retreat[1])
                    if self.walkable(cell) and cell not in danger:
                        return retreat
                    return
                return route[0]

        if difficulty != "easy" and p.ability == "rocket" and p.weapon_cooldown <= 0:
            targets = self.rocket_targets(p, p.pos)
            if targets and targets[0][0] < 2:
                p.facing = targets[0][2]
                if self.bot_attack_ready(p, (p.pos, "rocket", p.facing)):
                    self.use_ability(p)
                    p.attack_opportunity = None
                return
            route = self.rocket_crate_route(p, danger)
            if route:
                p.attack_opportunity = None
                return route
            if targets:
                p.facing = targets[0][2]
                if self.bot_attack_ready(p, (p.pos, "rocket", p.facing)):
                    self.use_ability(p)
                    p.attack_opportunity = None
                return

        blast = self.rays(p.pos, p.power)
        opponents = {q.pos for q in self.players if q.alive and q is not p}
        if difficulty == "hard":
            # Use visible movement targets as a small lead, not future input.
            opponents.update(q.move_target for q in self.players
                             if q.alive and q is not p and q.move_target is not None)
        attack = difficulty != "easy" and bool(blast & opponents)
        nearby_crates = blast & self.crates
        if p.ability in ("bomb", "slow bomb") and (nearby_crates or attack):
            if self.bot_can_bomb(p, p.pos):
                if difficulty == "hard":
                    if not self.bot_attack_ready(p, (p.pos, p.ability, "blast")):
                        return
                    if self.place(p):
                        p.attack_opportunity = None
                        return
                elif self.rng.random() < 0.65 and self.place(p):
                    return

        if difficulty != "easy" and p.ability == "laser" and p.weapon_cooldown <= 0:
            for crate in sorted(nearby_crates):
                direction = self.clear_shot(p.pos, crate, allow_target_crate=True)
                if direction:
                    p.facing = direction
                    if self.bot_attack_ready(p, (p.pos, "laser", p.facing, crate)):
                        self.use_ability(p)
                        p.attack_opportunity = None
                    return

        p.attack_opportunity = None
        # Hard takes safe attack angles against any opponent once areas open.
        if difficulty == "hard" and opponents and p.ability == "bomb":
            route = self.bot_route(
                p, danger,
                lambda cell: bool(self.rays(cell, p.power) & opponents)
                and self.bot_can_bomb(p, cell), 7,
            )
            if route:
                return route

        if self.crates:
            route = self.bot_route(
                p, danger, lambda cell: bool(self.rays(cell, p.power) & self.crates)
                and (p.ability == "laser" or self.bot_can_bomb(p, cell, approach=True)),
                COLS * ROWS if difficulty == "easy" else 8,
            )
            if route:
                return route

        if difficulty == "easy":
            return None  # No crate work reachable: wait rather than hunt a player.

        options = [
            d for d in DIRS
            if self.walkable((x + d[0], y + d[1]))
            and (x + d[0], y + d[1]) not in danger
        ]
        if options:
            def score(d):
                cell = x + d[0], y + d[1]
                return (3 if self.items.get(cell) not in (None, "P") else 0) + self.rng.random()

            return max(options, key=score)

    def bot(self, p, dt):
        p.think -= dt
        if p.move_target is None and p.think <= 0:
            p.think = 0.16 if self.npc_difficulty == "easy" else 0.09
            direction = self.bot_direction(p)
            if direction:
                p.facing = direction
                x, y = p.pos
                p.move_target = x + direction[0], y + direction[1]

        if p.move_target is not None:
            self.advance_move(p, p.move_speed * dt)

    def update(self, dt, directions=None, portal_holds=()):
        if self.finished:
            return

        self.time = max(0, self.time - dt)
        self.fire = {
            c: t - dt for c, t in self.fire.items() if t > dt
        }
        self.blast_visuals = [
            (pos, cells, t - dt, planted)
            for pos, cells, t, planted in self.blast_visuals if t > dt
        ]
        self.slow_blast = {c: t - dt for c, t in self.slow_blast.items() if t > dt}
        self.fire_owner = {c: owner for c, owner in self.fire_owner.items() if c in self.fire}
        self.fire_planted = {c: planted for c, planted in self.fire_planted.items() if c in self.fire}
        self.slow_owner = {c: owner for c, owner in self.slow_owner.items() if c in self.slow_blast}
        self.slow_scored = {c: scored for c, scored in self.slow_scored.items() if c in self.slow_blast}
        self.beams = [(start, end, t - dt) for start, end, t in self.beams if t > dt]

        directions = directions or {}
        portal_still = set()
        if self.portals:
            self.portal_flashes = {c: t - dt for c, t in self.portal_flashes.items() if t > dt}
            # Teleport before the motion snapshot so rocket collisions don't
            # treat a discontinuous jump as a sweep across the whole board.
            for p in self.players:
                if not p.alive:
                    continue
                if p.human:
                    standing = directions.get(p.number, (0, 0)) == (0, 0)
                    if self.charge_portal(p, p.number in portal_holds, dt, standing=standing):
                        portal_still.add(p.number)
                else:
                    held = self.bot_wants_portal(p)
                    if held:
                        portal_still.add(p.number)
                    self.charge_portal(p, held, dt)

        previous_positions = {p.number: (p.x, p.y) for p in self.players}
        for p in self.players:
            p.slow_timer = max(0, p.slow_timer - dt)
            p.weapon_cooldown = max(0, p.weapon_cooldown - dt)
            if p.alive and p.number not in portal_still:
                if p.human:
                    self.move(p, directions.get(p.number, (0, 0)), dt)
                else:
                    self.bot(p, dt)

        self.move_bombs(dt)

        self.update_rockets(dt, previous_positions)

        for b in self.bombs:
            if b.slow:
                b.age += dt
            else:
                b.fuse -= dt

        self.resolve_bombs()

        for p in self.players:
            if p.alive and p.pos in self.fire:
                self.touch_fire(p)

        self.check_round_end()

    def resolve_bombs(self):
        queue = [
            b for b in self.bombs
            if b.fuse <= 0 or b.pos in self.fire
        ]

        while queue:
            b = queue.pop()
            if b not in self.bombs:
                continue

            self.bombs.remove(b)
            cells = self.explode(b.pos, b.power, b.slow, b.owner)

            if not b.slow:
                queue.extend(
                    other for other in self.bombs if other.pos in cells
                )

    def move_bombs(self, dt):
        for bomb in self.bombs:
            self.slide_bomb(bomb, dt)

    def check_round_end(self):
        alive = [p for p in self.players if p.alive]
        humans_eliminated = self.human_count > 0 and not any(p.human for p in alive)
        if humans_eliminated:
            self.finished = True
            self.result = "GAME OVER"
        elif len(alive) <= 1 or self.time <= 0:
            self.finished = True
            self.result = (
                f"PLAYER {alive[0].number + 1} WINS"
                if len(alive) == 1 else "DRAW"
            )


class RogueArena(RogueRun, Arena):
    burn_pickups = False


class Controllers:
    """Four controller slots with hot plugging and button remapping."""

    def __init__(self):
        pg.joystick.init()
        self.slots = [None] * 4
        self.maps = {}

        try:
            from pygame._sdl2 import controller
            controller.init()
            self.sdl = controller
        except (ImportError, pg.error):
            self.sdl = None

        for index in range(pg.joystick.get_count()):
            self.add(index)

    def add(self, index):
        joy = pg.joystick.Joystick(index)

        if any(
            s and s["id"] == joy.get_instance_id()
            for s in self.slots
        ):
            return

        if None not in self.slots:
            return

        standard = None
        if self.sdl and self.sdl.is_controller(index):
            try:
                standard = self.sdl.Controller(index)
            except pg.error:
                pass

        self.slots[self.slots.index(None)] = {
            "joy": joy,
            "pad": standard,
            "id": joy.get_instance_id(),
        }

    def remove(self, instance):
        for i, slot in enumerate(self.slots):
            if slot and slot["id"] == instance:
                self.slots[i] = None

    def axes(self, slot):
        s = self.slots[slot]
        if not s:
            return 0, 0

        j, pad = s["joy"], s["pad"]

        if pad:
            x = pad.get_axis(pg.CONTROLLER_AXIS_LEFTX) / 32768
            y = pad.get_axis(pg.CONTROLLER_AXIS_LEFTY) / 32768

            hx = (
                int(pad.get_button(pg.CONTROLLER_BUTTON_DPAD_RIGHT))
                - int(pad.get_button(pg.CONTROLLER_BUTTON_DPAD_LEFT))
            )
            hy = (
                int(pad.get_button(pg.CONTROLLER_BUTTON_DPAD_DOWN))
                - int(pad.get_button(pg.CONTROLLER_BUTTON_DPAD_UP))
            )
        else:
            x = j.get_axis(0) if j.get_numaxes() else 0
            y = j.get_axis(1) if j.get_numaxes() > 1 else 0
            hx, hy = j.get_hat(0) if j.get_numhats() else (0, 0)
            hy = -hy

        return (hx, hy) if hx or hy else (x, y)

    def motion(self, slot):
        x, y = self.axes(slot)
        magnitude = math.hypot(x, y)
        if magnitude <= .23:
            return 0, 0
        scale = (min(1.0, magnitude) - .23) / (.77 * magnitude)
        return x * scale, y * scale

    def direction(self, slot):
        x, y = self.axes(slot)
        if max(abs(x), abs(y)) < 0.35:
            return 0, 0

        if abs(x) > abs(y):
            return (1 if x > 0 else -1), 0
        return 0, (1 if y > 0 else -1)

    def action(self, event, *, released=False):
        joy_event, controller_event = ((pg.JOYBUTTONUP, pg.CONTROLLERBUTTONUP) if released
                                       else (pg.JOYBUTTONDOWN, pg.CONTROLLERBUTTONDOWN))
        if event.type not in (joy_event, controller_event):
            return None, None

        for i, slot in enumerate(self.slots):
            if not slot or slot["id"] != event.instance_id:
                continue
            if slot["pad"] and i not in self.maps:
                # A mapped pad emits both events. Only handle the SDL mapping.
                if event.type == controller_event:
                    return i, STANDARD_PAD_BUTTONS.get(event.button, "other")
                return None, None
            if event.type == joy_event:
                mapping = self.maps.get(i, PAD_BUTTONS)
                if event.button in mapping:
                    return i, PAD_ACTIONS[mapping.index(event.button)]
                return i, "other"

        return None, None

    def portal_held(self, slot):
        s = self.slots[slot]
        if not s:
            return False
        if s["pad"] and slot not in self.maps:
            return bool(s["pad"].get_button(pg.CONTROLLER_BUTTON_RIGHTSHOULDER))
        mapping = self.maps.get(slot, PAD_BUTTONS)
        button = mapping[PAD_ACTIONS.index("portal")]
        return button < s["joy"].get_numbuttons() and bool(s["joy"].get_button(button))


class Game:
    def __init__(self):
        self.drop_rules = load_drop_rules()
        self.reset_debug_weights()
        pg.mixer.pre_init(44100, -16, 2, 512)
        pg.init()
        self.audio = Audio()
        self.audio_options = AudioOptions.load()
        self.apply_audio_options()
        self.audio_scene = "menu"
        self.audio_focus = 0
        self.audio_return = "players"
        self.announced_result = False
        self.screen = pg.display.set_mode(
            (WIDTH, HEIGHT), pg.RESIZABLE
        )
        self.fullscreen = False
        self.windowed_size = self.screen.get_size()
        pg.display.set_caption("Blast Arena | Controller Party")

        self.canvas = pg.Surface((WIDTH, HEIGHT))
        self.fonts = {
            n: pg.font.Font(None, n)
            for n in (20, 24, 28, 36, 52, 78)
        }

        self.pads = Controllers()
        self.claims = [None] * 4
        self.map_type = "normal"
        self.mode = "versus"
        self.rogue_difficulty = "normal"
        self.rogue_classes = True
        self.class_choices = {}
        self.class_focus = 0
        self.rogue_upgrade_cap = MAX_LEVEL
        self.weapons = True
        self.slow_bombs = True
        self.npc_difficulty = "medium"
        self.setup_focus = 0
        self.pad_menu_directions = [(0, 0)] * 4
        self.debug = False
        self.state = "players"
        self.audio = Audio()
        self.audio_options = AudioOptions.load()
        self.audio_scene = "menu"
        self.audio_return = "players"
        self.audio_focus = 0
        self.apply_audio_options()
        self.announced_result = False
        self.arena = Arena(drop_rules=self.drop_rules, sound=self.audio.play)
        self.running = True
        self.notice = ""
        self.binding = None

    def text(
        self, value, x, y, size=24,
        color=(219, 230, 246), center=False
    ):
        surf = self.fonts[size].render(str(value), True, color)
        position = (
            surf.get_rect(center=(x, y)) if center else (x, y)
        )
        self.canvas.blit(surf, position)

    def apply_audio_options(self):
        opts = self.audio_options
        self.audio.set_music(opts.music_enabled, opts.music_volume / 100)
        self.audio.set_sfx_volume(opts.sfx_volume / 100)

    def toggle_audio(self):
        if self.state == "audio":
            self.state = self.audio_return
        else:
            self.audio_return, self.state = self.state, "audio"
            self.audio_focus = 0
            self.pad_menu_directions = [self.pads.direction(i) for i in range(4)]
            self.notice = ""
        self.audio.play("click")

    def audio_rect(self, row):
        return pg.Rect(CX - 300, 235 + row * 80, 600, 65)
    def audio_adjust_rect(self, row, step):
        rect = self.audio_rect(row)
        return pg.Rect(rect.right - (165 if step < 0 else 54), rect.y + 15, 36, 38)

    def adjust_audio(self, step):
        field, _ = AUDIO_FIELDS[self.audio_focus]
        current = getattr(self.audio_options, field)
        value = not current if isinstance(current, bool) else max(0, min(100, current + 5 * step))
        if current == value:
            return
        setattr(self.audio_options, field, value)
        self.apply_audio_options()
        self.audio.play("click")
        if not self.audio_options.save():
            self.notice = "Volume changed for this session; preferences could not be saved."

    def move_audio_focus(self, direction):
        dx, dy = direction
        if dy:
            self.audio_focus = (self.audio_focus + dy) % len(AUDIO_FIELDS)
        elif dx:
            self.adjust_audio(dx)

    def handle_audio_click(self, click):
        if AUDIO_BACK.collidepoint(click):
            self.toggle_audio()
            return
        for row in range(len(AUDIO_FIELDS)):
            if self.audio_rect(row).collidepoint(click):
                self.audio_focus = row
                for step in (-1, 1):
                    if self.audio_adjust_rect(row, step).collidepoint(click):
                        self.adjust_audio(step)
                        return
                if row == 0:
                    self.adjust_audio(1)
                return

    def start(self):
        if any(isinstance(device, int) and not self.pads.slots[device]
               for device in self.claims):
            self.notice = "A controller is disconnected. Reconnect it before starting."
            return
        options = dict(weapons=self.weapons, slow_bombs=self.slow_bombs,
                       npc_difficulty=self.npc_difficulty, drop_rules=self.match_drop_rules(),
                       sound=self.audio.play)
        seats = [i for i, device in enumerate(self.claims) if device is not None]
        if self.mode == "rogue":
            if not seats:
                self.claims[0] = "keyboard"  # Start solo without a separate join step.
                seats = [0]
            self.arena = RogueArena(seats=seats, difficulty=self.rogue_difficulty,
                                    classes_enabled=self.rogue_classes is True,
                                    class_choices={i: self.class_choices.get(i, "random") for i in seats}
                                    if self.rogue_classes == "pick" else None,
                                    upgrade_cap=self.rogue_upgrade_cap, **options)
        else:
            self.arena = Arena(len(seats), map_type=self.map_type, **options)
            for player, device in zip(self.arena.players, self.claims):
                player.human = device is not None
        self.state = "play"
        self.announced_result = False
        self.audio.play("click")
        self.notice = ""

    def open_setup(self):
        self.audio.play("click")
        self.state = "setup"
        self.setup_focus = 0
        self.pad_menu_directions = [self.pads.direction(i) for i in range(4)]
        self.notice = ""
        self.audio.play("click")

    def setup_rows(self):
        mode = ("mode", "Game mode", (("versus", "Versus"), ("rogue", "Depth Run")),
                "Outlast the other players." if self.mode == "versus"
                else "Solo or co-op. Climb an endless scrolling arena.")
        drops = [
            ("weapons", "Weapons", ((True, "On"), (False, "Off")),
             "Enables laser, rocket and Sentry pickups." if self.mode == "rogue"
             else "Enables laser and rocket pickups."),
            ("slow_bombs", "Slow bombs", ((True, "On"), (False, "Off")),
             "Enables ice trap pickups."),
        ]
        if self.mode == "rogue":
            difficulty = ("rogue_difficulty", "Difficulty",
                          tuple((key, name) for key, (name, _) in ROGUE_DIFFICULTIES.items()),
                          ROGUE_DIFFICULTIES[self.rogue_difficulty][1])
            classes = ("rogue_classes", "Classes", ((True, "Random"), (False, "Off"), ("pick", "Pick class")),
                       {True: "Each pilot rolls independently; duplicates are allowed.",
                        False: "Everyone uses the classic bomb.",
                        "pick": "Choose a class, Random or Off for each pilot."}[self.rogue_classes])
            cap = ("rogue_upgrade_cap", "Upgrade cap", tuple((n, str(n)) for n in range(2, 11)),
                   "Max bomb stock, blast, speed and special uses.")
            return [mode, difficulty, classes, cap, *drops]
        return [
            ("map_type", "Map", tuple((key, name) for key, (name, _) in MAPS.items()),
             MAPS[self.map_type][1]),
            *drops,
            ("npc_difficulty", "NPC difficulty",
             tuple((level, level.title()) for level in NPC_DIFFICULTIES),
             NPC_PROFILES[self.npc_difficulty]),
            mode,
        ]

    @property
    def weight_editor_open(self):
        return self.debug and self.mode == "versus"

    def switch_mode(self):
        self.mode = "rogue" if self.mode == "versus" else "versus"
        self.setup_focus = next(i for i, row in enumerate(self.setup_rows()) if row[0] == "mode")
        self.audio.play("click")

    def reset_debug_weights(self):
        defaults = dict(self.drop_rules.weights)
        self.debug_weights = {item: defaults.get(item, 0) for item in PICKUP_LABELS}

    def match_drop_rules(self):
        if not self.debug:
            return self.drop_rules
        return DropRules(self.drop_rules.chance_percent, tuple(self.debug_weights.items()))

    def toggle_setup_debug(self):
        self.debug = not self.debug
        if not self.debug and self.setup_focus >= len(self.setup_rows()):
            self.setup_focus = 0

    def setup_row_rect(self, row):
        if self.mode == "rogue":
            return pg.Rect(CX - 330, 208 + row * 56, 660, 51)
        return pg.Rect(CX - (485 if self.weight_editor_open else 300),
                       221 + row * 69, 540 if self.weight_editor_open else 600, 62)

    def debug_weight_rect(self, index):
        return pg.Rect(729, 283 + index * 34, 374, 31)

    def change_setup_value(self, step, *, confirm=False):
        rows = self.setup_rows()
        if self.setup_focus < len(rows):
            field, _, choices, _ = rows[self.setup_focus]
            if field == "mode":
                self.switch_mode()
                return
            values = [value for value, _ in choices]
            self.audio.play("click")
            setattr(self, field, values[(values.index(getattr(self, field)) + step) % len(values)])
        elif self.weight_editor_open:
            index = self.setup_focus - len(rows)
            if index < len(PICKUP_LABELS):
                item = tuple(PICKUP_LABELS)[index]
                self.debug_weights[item] = max(0, self.debug_weights[item] + step)
            elif confirm:
                self.reset_debug_weights()

    def move_setup_focus(self, direction):
        dx, dy = direction
        if dy:
            count = len(self.setup_rows()) + (len(PICKUP_LABELS) + 1 if self.weight_editor_open else 0)
            self.setup_focus = (self.setup_focus + dy) % count
        elif dx:
            self.change_setup_value(dx)

    def handle_setup_click(self, click):
        rows = self.setup_rows()
        for row in range(len(rows)):
            rect = self.setup_row_rect(row)
            if rect.collidepoint(click):
                self.setup_focus = row
                minus_x = rect.right - (170 if self.weight_editor_open else 195)
                self.change_setup_value(-1 if abs(click[0] - minus_x) <= 20 else 1)
                return
        if not self.weight_editor_open:
            return
        for index in range(len(PICKUP_LABELS)):
            rect = self.debug_weight_rect(index)
            if rect.collidepoint(click):
                self.setup_focus = len(rows) + index
                if abs(click[0] - (rect.right - 102)) <= 16:
                    self.change_setup_value(-1)
                elif abs(click[0] - (rect.right - 18)) <= 16:
                    self.change_setup_value(1)
                return
        if RESET_WEIGHTS.collidepoint(click):
            self.setup_focus = len(rows) + len(PICKUP_LABELS)
            self.change_setup_value(1, confirm=True)

    def start_from_setup(self):
        if self.mode != "rogue" or self.rogue_classes != "pick":
            self.start()
            return
        if not any(device is not None for device in self.claims):
            self.claims[0] = "keyboard"
        self.class_focus = 0
        self.state = "class_select"
        self.pad_menu_directions = [self.pads.direction(i) for i in range(4)]
        self.audio.play("click")

    def class_seats(self):
        return [i for i, device in enumerate(self.claims) if device is not None]

    def change_class(self, seat, step):
        old = self.class_choices.get(seat, "random")
        self.class_choices[seat] = CLASS_CHOICES[(CLASS_CHOICES.index(old) + step) % len(CLASS_CHOICES)]
        self.audio.play("click")

    def move_class_focus(self, direction, slot=None):
        dx, dy = direction
        seats = self.class_seats()
        if not seats:
            return
        if slot is not None and slot in self.claims and dx:
            seat = self.claims.index(slot)
            self.class_focus = seats.index(seat)
            self.change_class(seat, dx)
        elif dy:
            self.class_focus = (self.class_focus + dy) % len(seats)
        elif dx:
            self.change_class(seats[self.class_focus], dx)

    def class_row_rect(self, row):
        return pg.Rect(CX - 346, 218 + row * 79, 692, 66)

    def class_event(self, seat, *, released=False):
        player = self.arena.players[seat]
        direction = self.directions().get(seat, (0, 0))
        if direction != (0, 0):
            player.facing = aim_cardinal(direction)
        if released:
            self.arena.stop_class_action(player)
        else:
            self.arena.start_class_action(player)

    def cancel_class_actions(self):
        if self.arena.is_rogue:
            for player in self.arena.players:
                player.action_hold = None

    def poll_setup_pads(self):
        for slot in range(4):
            direction = self.pads.direction(slot)
            if direction != self.pad_menu_directions[slot]:
                self.pad_menu_directions[slot] = direction
                if self.state == "class_select":
                    self.move_class_focus(direction, slot)
                else:
                    navigate = self.move_audio_focus if self.state == "audio" else self.move_setup_focus
                    navigate(direction)

    def go_to_lobby(self):
        self.audio.play("click")
        self.state = "players"
        self.notice = ""

    def claim(self, device):
        if device in self.claims:
            self.notice = "This device has already joined."
        elif None in self.claims:
            self.claims[self.claims.index(None)] = device
            self.audio.play("click")
            self.notice = ""
        else:
            self.notice = "All four characters are claimed."

    def toggle_fullscreen(self):
        if self.fullscreen:
            size, flags = self.windowed_size, pg.RESIZABLE
        else:
            self.windowed_size = self.screen.get_size()
            size, flags = (0, 0), pg.FULLSCREEN
        try:
            screen = pg.display.set_mode(size, flags)
        except pg.error:
            self.notice = "Could not switch display mode."
            return
        self.screen = screen
        self.fullscreen = not self.fullscreen

    def viewport(self):
        """The scaled canvas bounds, shared by drawing and mouse hit testing."""
        width, height = self.screen.get_size()
        scale = min(width / WIDTH, height / HEIGHT)
        w, h = max(1, int(WIDTH * scale)), max(1, int(HEIGHT * scale))
        return pg.Rect((width - w) // 2, (height - h) // 2, w, h)

    def menu_click(self, event):
        if event.type != pg.MOUSEBUTTONDOWN or event.button != 1:
            return -1, -1
        rect = self.viewport()
        if not rect.collidepoint(event.pos):
            return -1, -1
        x, y = event.pos
        return (x - rect.left) * WIDTH / rect.width, (y - rect.top) * HEIGHT / rect.height

    def events(self):
        if self.state in ("setup", "audio", "class_select"):
            self.poll_setup_pads()

        for e in pg.event.get():
            if e.type == pg.QUIT:
                self.running = False

            elif e.type == pg.JOYDEVICEADDED:
                self.pads.add(e.device_index)

            elif e.type == pg.JOYDEVICEREMOVED:
                lost = [
                    i for i, s in enumerate(self.pads.slots)
                    if s and s["id"] == e.instance_id
                ]
                self.pads.remove(e.instance_id)

                menu_state = self.audio_return if self.state == "audio" else self.state
                if menu_state in ("players", "setup", "class_select"):
                    if any(device in lost for device in self.claims):
                        self.go_to_lobby()
                        self.notice = "Controller disconnected. Reconnect and join again."
                        for i, device in enumerate(self.claims):
                            if device in lost:
                                self.claims[i] = None
                elif self.state == "play" and any(device in lost for device in self.claims):
                    self.cancel_class_actions()
                    self.state = "pause"
                    self.notice = "Controller disconnected. Reconnect it, then resume."

            if self.binding and e.type == pg.JOYBUTTONDOWN:
                slot, stage = self.binding
                if (
                    self.pads.slots[slot]
                    and e.instance_id == self.pads.slots[slot]["id"]
                ):
                    buttons = list(self.pads.maps.get(slot, PAD_BUTTONS))
                    if e.button not in buttons[:stage]:
                        if e.button in buttons:
                            buttons[buttons.index(e.button)] = buttons[stage]
                        buttons[stage] = e.button
                        self.pads.maps[slot] = tuple(buttons)
                        self.binding = (
                            (slot, stage + 1) if stage + 1 < len(PAD_ACTIONS) else None
                        )
                continue

            if e.type == pg.WINDOWFOCUSLOST:
                self.cancel_class_actions()
            if self.state == "play" and self.arena.is_rogue and not self.arena.finished:
                if e.type == pg.KEYUP and e.key == pg.K_c and "keyboard" in self.claims:
                    self.class_event(self.claims.index("keyboard"), released=True)
                release_slot, release_action = self.pads.action(e, released=True)
                if release_action == "rocket" and release_slot in self.claims:
                    self.class_event(self.claims.index(release_slot), released=True)

            slot, action = self.pads.action(e)
            key = e.key if e.type == pg.KEYDOWN else None
            if key == pg.K_KP_ENTER:
                key = pg.K_RETURN

            if (key == pg.K_F11 or action == "fullscreen"
                    or (self.state in DISPLAY_MENU_STATES
                        and FULLSCREEN_BUTTON.collidepoint(self.menu_click(e)))):
                self.toggle_fullscreen()
                continue

            if (self.state in DISPLAY_MENU_STATES
                    and (key == pg.K_F2 or action == "audio"
                         or AUDIO_BUTTON.collidepoint(self.menu_click(e)))):
                self.toggle_audio()
                continue

            if key == pg.K_ESCAPE:
                if self.binding:
                    self.binding = None
                elif self.state == "audio":
                    self.toggle_audio()
                elif self.state == "class_select":
                    self.open_setup()
                elif self.state in ("controls", "setup"):
                    self.go_to_lobby()
                elif self.state == "players":
                    self.running = False
                elif self.state == "pause" and any(
                    isinstance(device, int) and not self.pads.slots[device]
                    for device in self.claims
                ):
                    self.notice = "Reconnect the controller before resuming."
                else:
                    self.cancel_class_actions()
                    self.state = ("play" if self.state == "pause" else "pause")
                continue

            if self.state == "players":
                click = self.menu_click(e)
                if key == pg.K_F1:
                    self.toggle_setup_debug()
                    self.notice = "Debug mode " + ("enabled." if self.debug else "disabled.")
                elif key == pg.K_SPACE:
                    self.claim("keyboard")
                elif action == "bomb" and slot is not None:
                    self.claim(slot)
                elif key == pg.K_BACKSPACE:
                    self.claims = [None] * 4
                    self.notice = "Selections cleared."
                elif key == pg.K_RETURN or action == "pause" or SETUP_BUTTON.collidepoint(click):
                    self.open_setup()

            elif self.state == "setup":
                click = self.menu_click(e)
                if key == pg.K_BACKSPACE or action == "laser" or BACK_BUTTON.collidepoint(click):
                    self.go_to_lobby()
                elif key == pg.K_RETURN or action == "pause" or START_BUTTON.collidepoint(click):
                    self.start_from_setup()
                elif key == pg.K_TAB:
                    self.switch_mode()
                elif (key == pg.K_F1 or action == "rocket") and self.mode == "versus":
                    self.toggle_setup_debug()
                elif key in MENU_KEYS:
                    self.move_setup_focus(MENU_KEYS[key])
                elif key == pg.K_SPACE or action == "bomb":
                    self.change_setup_value(1, confirm=True)
                elif click != (-1, -1):
                    self.handle_setup_click(click)

            elif self.state == "class_select":
                click = self.menu_click(e)
                if key == pg.K_BACKSPACE or action == "laser" or BACK_BUTTON.collidepoint(click):
                    self.open_setup()
                elif key == pg.K_RETURN or action == "pause" or START_BUTTON.collidepoint(click):
                    self.start()
                elif key in MENU_KEYS:
                    self.move_class_focus(MENU_KEYS[key])
                elif key == pg.K_SPACE or action == "bomb":
                    self.move_class_focus((1, 0), slot)
                elif click != (-1, -1):
                    for row, seat in enumerate(self.class_seats()):
                        rect = self.class_row_rect(row)
                        if rect.collidepoint(click):
                            self.class_focus = row
                            self.change_class(seat, -1 if click[0] < rect.right - 190 else 1)
                            break

            elif self.state == "audio":
                if action == "laser" or key == pg.K_BACKSPACE:
                    self.toggle_audio()
                elif key in MENU_KEYS:
                    self.move_audio_focus(MENU_KEYS[key])
                elif key in (pg.K_SPACE, pg.K_RETURN) or action == "bomb":
                    self.adjust_audio(1)
                else:
                    self.handle_audio_click(self.menu_click(e))

            elif self.state == "pause":
                if key == pg.K_m or action == "laser":
                    self.state = "players"
                    self.notice = ""
                elif (
                    key in (pg.K_RETURN, pg.K_p)
                    or action == "pause"
                ):
                    if any(isinstance(device, int) and not self.pads.slots[device]
                           for device in self.claims):
                        self.notice = "Reconnect the controller before resuming."
                    else:
                        self.state = "play"
                        self.notice = ""

            elif self.state == "play":
                if key == pg.K_F1:
                    self.debug = not self.debug
                elif self.debug and not self.arena.finished and key in (pg.K_1, pg.K_2, pg.K_3, pg.K_4):
                    player = next((p for p in self.arena.players if p.human), None)
                    if player:
                        self.debug_weapon(player, (pg.K_1, pg.K_2, pg.K_3, pg.K_4).index(key))
                elif (self.debug and not self.arena.is_rogue and not self.arena.finished
                      and action == "rocket" and slot in self.claims):
                    player = self.arena.players[self.claims.index(slot)]
                    abilities = ("bomb", *WEAPON_ABILITIES.values())
                    for step in range(1, len(abilities)):
                        if self.debug_weapon(player, (abilities.index(player.ability) + step) % len(abilities)):
                            break
                elif self.arena.finished:
                    if (
                        key in (pg.K_RETURN, pg.K_SPACE)
                        or action == "bomb"
                    ):
                        self.start()
                    elif key == pg.K_m or action == "pause":
                        self.state = "players"
                        self.notice = ""

                elif key == pg.K_p or action == "pause":
                    self.cancel_class_actions()
                    self.state = "pause"

                elif self.arena.is_rogue and key == pg.K_c and "keyboard" in self.claims:
                    if not getattr(e, "repeat", False):
                        self.class_event(self.claims.index("keyboard"))
                elif self.arena.is_rogue and action == "rocket" and slot in self.claims:
                    self.class_event(self.claims.index(slot))
                elif self.arena.is_rogue and key in ROGUE_WEAPON_KEYS and "keyboard" in self.claims:
                    self.shoot(self.claims.index("keyboard"), ROGUE_WEAPON_KEYS[key])
                elif (self.arena.is_rogue and action in ROGUE_PAD_ACTIONS and slot is not None
                      and slot in self.claims):
                    self.shoot(self.claims.index(slot), ROGUE_PAD_ACTIONS[action])
                elif key == pg.K_SPACE and "keyboard" in self.claims:
                    self.shoot(self.claims.index("keyboard"))
                elif action == "bomb" and slot is not None and slot in self.claims:
                    self.shoot(self.claims.index(slot))

    def directions(self):
        input_direction = self.pads.motion if self.arena.is_rogue else self.pads.direction
        directions = {
            i: input_direction(device)
            for i, device in enumerate(self.claims) if isinstance(device, int)
        }

        keys = pg.key.get_pressed()
        x = (
            int(keys[pg.K_d] or keys[pg.K_RIGHT])
            - int(keys[pg.K_a] or keys[pg.K_LEFT])
        )
        y = (
            int(keys[pg.K_s] or keys[pg.K_DOWN])
            - int(keys[pg.K_w] or keys[pg.K_UP])
        )

        if "keyboard" in self.claims and (x or y):
            directions[self.claims.index("keyboard")] = ((x, y) if self.arena.is_rogue
                                                        else (x, 0) if x else (0, y))

        return directions

    def debug_weapon(self, player, index):
        if self.arena.is_rogue:
            if index:
                return self.arena.add_special(player, WEAPON_ITEMS[index-1], WEAPON_CHARGES)
            player.specials.clear()
            return True
        if index and WEAPON_ITEMS[index - 1] not in self.arena.enabled_specials:
            return False
        player.ability = ("bomb", *WEAPON_ABILITIES.values())[index]
        player.charges = 0 if index == 0 else WEAPON_CHARGES
        player.weapon_cooldown = 0
        return True

    def shoot(self, player, special=None):
        p = self.arena.players[player]
        direction = self.directions().get(player, (0, 0))
        if direction != (0, 0):
            p.facing = aim_cardinal(direction)
        if special is not None:
            self.arena.use_special(p, special)
        else:
            self.arena.use_ability(p)

    def update(self, dt):
        paused = self.state == "pause" or (self.state == "audio" and self.audio_return == "pause")
        if paused:
            scene = "rogue_pause" if self.arena.is_rogue else "pause"
        elif self.state == "play":
            scene = "rogue" if self.arena.is_rogue else "versus"
        else:
            scene = "menu"
        if scene != self.audio_scene:
            self.audio_scene = scene
            self.audio.set_scene(scene)
        if self.state == "play":
            held = set()
            if self.arena.portals:
                keys = pg.key.get_pressed()
                for i, device in enumerate(self.claims):
                    if ((device == "keyboard" and keys[pg.K_e])
                            or (isinstance(device, int) and self.pads.portal_held(device))):
                        held.add(i)
            self.arena.update(dt, self.directions(), portal_holds=held)
            if self.arena.finished and not self.announced_result:
                self.announced_result = True
                win = not self.arena.is_rogue and any(p.alive and p.human for p in self.arena.players)
                self.audio.play("victory" if win else "defeat")

    def panel(
        self, rect, color=(24, 34, 54), border=(46, 63, 87)
    ):
        pg.draw.rect(
            self.canvas, color, rect, border_radius=14
        )
        pg.draw.rect(
            self.canvas, border, rect, 1, border_radius=14
        )

    def draw(self):
        self.canvas.blit(art.backdrop((WIDTH, HEIGHT)), (0, 0))

        if self.state in ("players", "controls"):
            self.draw_menu()
        elif self.state == "setup":
            self.draw_setup()
        elif self.state == "class_select":
            self.draw_class_picker()
        elif self.state == "audio":
            self.draw_audio()
        else:
            if self.arena.is_rogue:
                self.draw_rogue()
            else:
                self.draw_arena()

            if self.state == "pause" or self.arena.finished:
                shade = pg.Surface(
                    (WIDTH, HEIGHT), pg.SRCALPHA
                )
                shade.fill((5, 10, 20, 205))
                self.canvas.blit(shade, (0, 0))

                self.text(
                    "PAUSED" if self.state == "pause"
                    else self.arena.result,
                    CX, 308, 52, center=True
                )
                self.text(
                    "Start / Enter: resume"
                    if self.state == "pause"
                    else "A / Enter: play again",
                    CX, 370, 28, center=True
                )
                self.text(
                    "B / M: title screen"
                    if self.state == "pause"
                    else "Start / M: title screen",
                    CX, 410, 24, center=True
                )
                self.text(
                    self.notice, CX, 475, 24,
                    (255, 199, 82), True
                )

                if self.arena.is_rogue:
                    self.text(f"HEIGHT {int(self.arena.height)} m  /  {self.arena.kills} enemies cleared",
                              CX, 260, 24, COLORS[0], True)

        if self.state in DISPLAY_MENU_STATES:
            self.draw_fullscreen_button()
            rect = AUDIO_BUTTON
            self.panel(rect, border=COLORS[0] if self.state == "audio" else (143, 161, 187))
            self.text("Audio settings", rect.x + 12, rect.y + 11, 20)
            y_badge = pg.Rect(rect.right - 58, rect.y + 8, 24, 22)
            pg.draw.rect(self.canvas, (28, 44, 62), y_badge, border_radius=11)
            self.text("Y", *y_badge.center, 20, COLORS[2], True)
            self.text("F2", rect.right - 19, rect.centery, 20, COLORS[0], True)

        viewport = self.viewport()
        scaled = pg.transform.smoothscale(self.canvas, viewport.size)
        self.screen.fill((6, 10, 18))
        self.screen.blit(scaled, viewport.topleft)
        pg.display.flip()

    def draw_fullscreen_button(self):
        rect = FULLSCREEN_BUTTON
        accent = COLORS[0] if self.fullscreen else (143, 161, 187)
        self.panel(rect, border=accent)
        self.text("Fullscreen: " + ("On" if self.fullscreen else "Off"),
                  rect.x + 13, rect.y + 11, 20)
        keycap = pg.Rect(rect.right - 49, rect.y + 8, 37, 22)
        pg.draw.rect(self.canvas, (28, 44, 62), keycap, border_radius=5)
        self.text("F11", *keycap.center, 20, accent, True)

    def draw_audio(self):
        self.text("03   /   PREFERENCES", CX, 106, 20, COLORS[0], True)
        self.text("AUDIO SETTINGS", CX, 155, 78, (228, 245, 255), True)
        self.text(f"{self.audio.track_title}  /  Original synth soundtrack", CX, 198, 24, (169, 188, 208), True)
        for row, (field, label) in enumerate(AUDIO_FIELDS):
            rect = self.audio_rect(row)
            active = self.audio_focus == row
            self.panel(rect, (30, 56, 76) if active else (24, 34, 54),
                       COLORS[0] if active else (46, 63, 87))
            self.text(label, rect.x + 20, rect.centery - 10, 28,
                      COLORS[0] if active else (219, 230, 246))
            value = getattr(self.audio_options, field)
            if isinstance(value, bool):
                display = "On" if value else "Off"
            else:
                track = pg.Rect(rect.x + 205, rect.centery - 4, 195, 8)
                pg.draw.rect(self.canvas, (49, 69, 92), track, border_radius=4)
                fill = track.copy()
                fill.width = round(track.width * value / 100)
                if fill.width:
                    pg.draw.rect(self.canvas, COLORS[0], fill, border_radius=4)
                display = f"{value}%"
            self.text(display, rect.right - 91, rect.centery, 24, center=True)
            for step, glyph in ((-1, "−"), (1, "+")):
                button = self.audio_adjust_rect(row, step)
                self.panel(button)
                self.text(glyph, *button.center, 24, COLORS[0], True)
        self.panel(AUDIO_BACK, border=COLORS[0])
        self.draw_hints(AUDIO_BACK.centery, ("B", "Esc", "Back"))
        self.draw_hints(635, ("D-pad", "Arrows", "Navigate / adjust"), ("A", "Enter", "Change"))
        if not self.audio.ready:
            self.text("No audio device available. You can still change your preferences.",
                      CX, 677, 24, COLORS[2], True)
        if self.notice:
            self.text(self.notice, CX, 704, 20, COLORS[2], True)

    def draw_menu(self):
        self.text("BLAST ARENA", CX + 2, 118, 78, (3, 8, 15), True)
        self.text("BLAST ARENA", CX, 115, 78, (228, 245, 255), True)
        pg.draw.rect(self.canvas, COLORS[0], (CX - 164, 155, 328, 3), border_radius=2)
        self.text("JOIN THE GAME", CX, 183, 36, center=True)
        self.draw_hints(225, ("A", "Space", "Join as the next player"))
        for i, device in enumerate(self.claims):
            rect = pg.Rect(CX - 458 + i * 232, 270, 220, 146)
            self.panel(rect, (24, 34, 54), COLORS[i])
            self.text(f"PLAYER {i + 1}", rect.centerx, 300, 28, COLORS[i], True)
            icon = art.pilot(COLORS[i], (0, 1), 0, 3)
            self.canvas.blit(icon, icon.get_rect(center=(rect.centerx, 363)))
            label = "NPC" if device is None else "KEYBOARD" if device == "keyboard" else f"CONTROLLER {device + 1}"
            box = pg.Rect(rect.x, 426, rect.width, 48)
            self.panel(box, (30, 56, 76) if device is not None else (24, 34, 54),
                       COLORS[i] if device is not None else (46, 63, 87))
            self.text(label, *box.center, 24, center=True)
        self.draw_menu_button(SETUP_BUTTON, "MATCH SETUP")
        self.draw_hints(610, ("Backspace", "Clear seats"), ("Esc", "Quit"))
        self.text("Versus fills empty seats with bots. Depth Run is solo or co-op.", CX, 645, 24, (143, 161, 187), True)
        self.text("F1: debug mode " + ("ON" if self.debug else "OFF"), CX, 670, 20, (143, 161, 187), True)
        self.text(self.notice, CX, 704, 24, COLORS[2], True)

    def draw_hints(self, y, *groups, center=CX):
        """Draw centered groups of controller badges, keycaps and explanatory labels."""
        gap, between = 7, 24
        rendered = []
        for *badges, label in groups:
            caption = self.fonts[24].render(label, True, (219, 230, 246))
            keys = []
            for badge in badges:
                color = {"A": (123, 236, 155), "B": (255, 131, 146), "X": (130, 179, 255), "Y": (255, 215, 104), "Menu": COLORS[0],
                         "D-pad": COLORS[0]}.get(badge)
                glyph = "+" if badge == "D-pad" else badge
                ink = color or (219, 230, 246)
                surface = self.fonts[20].render(glyph, True, ink)
                keys.append((badge, surface, 25 if color else surface.get_width() + 16, ink, bool(color)))
            width = caption.get_width() + sum(k[2] + gap for k in keys)
            rendered.append((keys, caption, width))
        x = center - (sum(group[2] for group in rendered) + between * (len(groups) - 1)) // 2
        for keys, caption, _ in rendered:
            for badge, surface, width, ink, pad in keys:
                rect = pg.Rect(x, y - 12, width, 24)
                radius = 12 if pad else 5
                pg.draw.rect(self.canvas, (28, 44, 62), rect, border_radius=radius)
                pg.draw.rect(self.canvas, ink, rect, 1, border_radius=radius)
                if badge == "Menu":
                    for dy in (-4, 0, 4):
                        pg.draw.line(self.canvas, ink, (rect.centerx - 5, y + dy),
                                     (rect.centerx + 5, y + dy), 2)
                else:
                    self.canvas.blit(surface, surface.get_rect(center=rect.center))
                x += width + gap
            self.canvas.blit(caption, caption.get_rect(midleft=(x, y)))
            x += caption.get_width() + between

    def draw_menu_button(self, rect, label):
        self.panel(rect, (30, 56, 76), COLORS[0])
        self.draw_hints(rect.centery, ("Menu", "Enter", label), center=rect.centerx)

    def draw_setup(self):
        self.text("02   /   MATCH RULES", CX, 84, 20, COLORS[0], True)
        heading = "DEPTH RUN" if self.mode == "rogue" else "MATCH SETUP"
        self.text(heading, CX + 2, 136, 78, (3, 8, 15), True)
        self.text(heading, CX, 133, 78, (228, 245, 255), True)
        self.text("Choose your rules. Tab switches game mode.", CX, 180, 28, center=True)

        for row, (field, title, choices, detail) in enumerate(self.setup_rows()):
            rect = self.setup_row_rect(row)
            active = row == self.setup_focus
            self.panel(rect, (30, 56, 76) if active else (24, 34, 54),
                       COLORS[0] if active else (46, 63, 87))
            compact = self.mode == "rogue"
            self.text(title, rect.x + 22, rect.y + (7 if compact else 13), 28,
                      COLORS[0] if active else (219, 230, 246))
            self.text(detail, rect.x + 22, rect.y + (30 if compact else 39), 20, (169, 188, 208))
            value = dict(choices)[getattr(self, field)]
            self.text(value, rect.right - (98 if self.weight_editor_open else 116), rect.y + 26, 28, center=True)
            self.text("<", rect.right - (170 if self.weight_editor_open else 195), rect.y + 26, 24, COLORS[0], True)
            self.text(">", rect.right - (24 if self.weight_editor_open else 35), rect.y + 26, 24, COLORS[0], True)

        if self.weight_editor_open:
            self.draw_weight_editor()
        if self.mode == "rogue":
            self.text("Blast the crate gates. Watch above for enemies and stay ahead of the bottom edge.",
                      CX, 559, 20, (169, 188, 208), True)

        self.panel(BACK_BUTTON)
        self.draw_hints(BACK_BUTTON.centery, ("B", "Back"), center=BACK_BUTTON.centerx)
        self.draw_menu_button(START_BUTTON, "START GAME")
        self.draw_hints(660, ("D-pad", "Arrows", "Navigate"), ("A", "Space", "Change"))
        shortcuts = [("B", "Esc", "Lobby"), ("Y", "F2", "Audio")]
        if self.mode == "versus":
            shortcuts.append(("X", "F1", "Weights " + ("on" if self.debug else "off")))
        self.draw_hints(692, *shortcuts)
        self.text(self.notice, CX + 415, 610, 20, COLORS[2], True)

    def draw_weight_editor(self):
        self.panel(DEBUG_WEIGHT_PANEL, (24, 34, 54), COLORS[2])
        self.text("CRATE WEIGHTS", 730, 235, 24, COLORS[2])
        self.text("% of drops", 942, 243, 20, (169, 188, 208), True)
        self.text("Weight", 1043, 243, 20, (169, 188, 208), True)
        rules = self.match_drop_rules().for_match(special_drop_codes(self.weapons, self.slow_bombs))
        allowed = BASE_PICKUPS + special_drop_codes(self.weapons, self.slow_bombs)
        total = sum(weight for _, weight in rules.weights)
        pct = rules.chance_percent
        odds = f"{pct:g}% drop chance" if total and pct else "No eligible drops" if pct else "0% drop chance"
        self.text(f"{odds}  /  Session only", 730, 260, 20, (169, 188, 208))
        first = len(self.setup_rows())
        for index, (item, label) in enumerate(PICKUP_LABELS.items()):
            rect = self.debug_weight_rect(index)
            active = self.setup_focus == first + index
            self.panel(rect, (30, 56, 76) if active else (18, 28, 46),
                       COLORS[0] if active else (46, 63, 87))
            icon = art.pickup_icon(item, 23)
            self.canvas.blit(icon, icon.get_rect(center=(rect.x + 19, rect.centery)))
            color = (219, 230, 246) if item in allowed else (143, 161, 187)
            txt = self.fonts[20].render(label, True, color)
            self.canvas.blit(txt, txt.get_rect(midleft=(rect.x + 37, rect.centery)))
            weight = self.debug_weights[item]
            share = f"{weight / total:.1%}" if item in allowed and total and pct else "0%"
            self.text(share if item in allowed else "OFF", rect.right - 161, rect.centery, 20, color, True)
            self.text("-", rect.right - 102, rect.centery, 24, COLORS[0], True)
            self.text(weight, rect.right - 60, rect.centery, 24, color, True)
            self.text("+", rect.right - 18, rect.centery, 24, COLORS[0], True)
        reset_focused = self.setup_focus == first + len(PICKUP_LABELS)
        self.panel(RESET_WEIGHTS, (30, 56, 76) if reset_focused else (18, 28, 46),
                   COLORS[0] if reset_focused else (46, 63, 87))
        self.draw_hints(RESET_WEIGHTS.centery, ("A", "Space", "Reset weights"), center=RESET_WEIGHTS.centerx)

    def draw_arena(self):
        a = self.arena
        self.text("BLAST ARENA", OX, 20, 36)
        self.text(
            (f"{MAPS[a.map_type][0].upper()}   /   STAND ON A PAD OR HOLD E / RB"
             if a.portals else "LAST PLAYER STANDING"),
            OX, 58, 20, (143, 161, 187)
        )
        self.text(
            f"{int(a.time) // 60:02d}:{int(a.time) % 60:02d}",
            OX + 660, 41, 36, COLORS[2], True
        )

        self.draw_terrain(a.cols, a.rows, OX, OY, a.walls, a.crates)
        self.draw_board(a, OX, OY)

        self.text(
            "THE LINEUP", 891, 88, 24, (143, 161, 187)
        )

        for p in a.players:
            top = 119 + p.number * 105
            self.panel((884, top, 232, 93))

            kind = "HUMAN" if p.human else "BOT"
            self.text(
                f"P{p.number + 1}  {kind}",
                900, top + 12, 28, COLORS[p.number]
            )
            self.text(str(p.score), 1090, top + 25, 20, COLORS[p.number], True)
            ability_x = 900
            if p.alive and p.ability == "slow bomb":
                icon = art.pickup_icon("T", 20)
                self.canvas.blit(icon, icon.get_rect(center=(909, top + 55)))
                ability_x += 24
            self.text(
                "OUT" if not p.alive
                else (f"Bombs {p.capacity}  Fire {p.power}" if p.ability == "bomb"
                      else f"{p.ability.title()}  {p.charges}/2"),
                ability_x, top + 46, 24
            )

            if p.alive:
                status = (f"Slowed {p.slow_timer:.1f}s" if p.slow_timer > 0 else f"Speed {p.speed + 1}")
                blocked = p.human and p.portal_blocked
                self.text(
                    "Portal exit blocked" if blocked else status,
                    900, top + 72, 20, COLORS[2] if blocked else (143, 161, 187)
                )
                if p.can_push:
                    icon = art.pickup_icon("P", 21)
                    self.canvas.blit(icon, icon.get_rect(center=(1092, top + 78)))

        self.draw_crate_drops()
        self.text(
            ("DEBUG: 1 bomb  2 laser  3 rocket  4 slow  |  X cycles" if self.debug
             else "Space / A: ability     P / Start: pause     F11: fullscreen     F1: debug"),
            OX, 699, 20, (143, 161, 187)
        )

    def draw_terrain(self, cols, rows, ox, oy, walls, crates, *, start_row=0, frame=True):
        if frame:
            pg.draw.rect(self.canvas, (48, 72, 93), (ox-3, oy-3, cols*TILE+6, rows*TILE+6),
                         2, border_radius=5)
        top, bottom = self.canvas.get_clip().top, self.canvas.get_clip().bottom
        for y in range(start_row, start_row + rows):
            left_y = oy + y * TILE
            if left_y + TILE <= top or left_y >= bottom:
                continue
            for x in range(cols):
                cell = (x, y)
                kind = "wall" if cell in walls else "crate" if cell in crates else "floor"
                self.canvas.blit(art.tile(TILE, kind, (x + y) % 2), (ox + x*TILE, left_y))

    def draw_board(self, a, ox, oy):
        phase = (pg.time.get_ticks() // 80) % 12
        for (x, y), mark in a.portal_marks.items():
            self.canvas.blit(art.portal_pad(TILE, mark, phase), (ox + x*TILE, oy + y*TILE))
        for (x, y), item in a.items.items():
            if (x, y) not in a.fire:
                center = (ox + x*TILE + TILE//2, oy + y*TILE + TILE//2)
                icon = rogue_art.core_icon() if item == SUPER_ITEM else art.pickup_icon(item, TILE - 4)
                self.canvas.blit(icon, icon.get_rect(center=center))

        for b in a.bombs:
            center = (ox + b.pos[0] * TILE + TILE // 2, oy + b.pos[1] * TILE + TILE // 2)
            if b.slide_direction:
                dx, dy = b.slide_direction
                trail = art.PICKUP_COLORS["P"]
                for cross, length in ((-6, 24), (0, 33), (6, 24)):
                    x, y = center[0] - cross * dy, center[1] + cross * dx
                    pg.draw.line(self.canvas, trail, (x - 16 * dx, y - 16 * dy),
                                 (x - length * dx, y - length * dy), 2)
            motion = getattr(b, "rogue_motion", None) if a.is_rogue else None
            if motion in ("throw", "seek"):
                rogue_art.class_bomb_mark(self.canvas, center, motion,
                                          getattr(b, "rogue_direction", (0, 0)), phase)
            if a.is_rogue and b.rogue_radius and a.players[b.owner].rogue_class == "necromancer":
                rogue_art.ghost_bomb(self.canvas, center, phase, b.fuse <= .57, b.rogue_super)
            else:
                if motion == "uppercut":
                    t = 1 - max(0., b.rogue_wait) / .19
                    dx, dy = b.rogue_direction
                    rogue_art.class_bomb_mark(self.canvas, center, "throw", b.rogue_direction, phase)
                    center = (round(center[0] + dx*TILE*t),
                              round(center[1] + dy*TILE*t - 18*math.sin(math.pi*t)))
                art.bomb(self.canvas, center, COLORS[b.owner], b.fuse, b.slow, slow_age=b.age)

        for (x, y), t in a.slow_blast.items():
            center = (ox + x * TILE + TILE // 2, oy + y * TILE + TILE // 2)
            pg.draw.circle(self.canvas, (102, 217, 255), center, 12, 2)

        art.draw_blasts(self.canvas, a.blast_visuals, (ox, oy), TILE)
        if a.is_rogue:
            for (x, y), cells, radius, color, life in a.ring_blasts:
                rogue_art.arc_blast(self.canvas, (ox + x*TILE + TILE//2, oy + y*TILE + TILE//2),
                                    [(cx-x, cy-y) for cx, cy in cells], radius, color, life, TILE)
        for (x, y), remaining in a.portal_flashes.items():
            center = (ox + x * TILE + TILE // 2, oy + y * TILE + TILE // 2)
            art.portal_flash(self.canvas, center, a.portal_marks[x, y], remaining / PORTAL_FLASH)

        for start, end, _ in a.beams:
            origin = ox + start[0] * TILE + TILE // 2, oy + start[1] * TILE + TILE // 2
            target = ox + end[0] * TILE + TILE // 2, oy + end[1] * TILE + TILE // 2
            pg.draw.line(self.canvas, (255, 76, 147), origin, target, 7)
            pg.draw.line(self.canvas, (255, 224, 240), origin, target, 2)

        for rocket in a.rockets:
            x, y = rocket.pos
            dx, dy = rocket.direction
            progress = 1 - rocket.step_timer / ROCKET_STEP
            cx = round(ox + (x + dx * progress) * TILE + TILE // 2)
            cy = round(oy + (y + dy * progress) * TILE + TILE // 2)
            pg.draw.line(
                self.canvas, (255, 123, 61),
                (cx - 15 * dx, cy - 15 * dy), (cx, cy), 5
            )
            pg.draw.circle(self.canvas, (255, 226, 168), (cx, cy), 6)

        if a.is_rogue:
            for sentry in a.sentries:
                x, y = sentry.pos
                center = round(ox + (x + .5)*TILE), round(oy + (y + .5)*TILE)
                rogue_art.draw_sentry(self.canvas, center, sentry.life, phase, facing=sentry.facing,
                                      owner_color=COLORS[sentry.owner])
            for shot in a.sentry_shots:
                center = round(ox + (shot.x + .5)*TILE), round(oy + (shot.y + .5)*TILE)
                rogue_art.sentry_pulse(self.canvas, center, shot.vx, shot.vy)

        for p in a.players:
            if not p.alive or (a.is_rogue and p.invulnerable > 0 and pg.time.get_ticks() // 90 % 2):
                continue

            cx = round(ox + p.x * TILE + TILE // 2)
            cy = round(oy + p.y * TILE + TILE // 2)

            if p.slow_timer > 0:
                pg.draw.circle(self.canvas, (102, 217, 255), (cx, cy), 20, 3)

            moving = p.moving if a.is_rogue else (p.x % 1 or p.y % 1)
            frame = (pg.time.get_ticks() // 130) % 2 if moving else 0
            sprite = art.pilot(COLORS[p.number], p.facing, frame, 2)
            self.canvas.blit(sprite, sprite.get_rect(center=(cx, cy)))
            if a.is_rogue and p.rogue_class == "knight" and p.shield_wait <= 0:
                rogue_art.shield_mark(self.canvas, (cx, cy))
            if p.portal_charge and p.portal_charging[0] == p.pos:
                meter = pg.Rect(cx - 16, cy - 22, 32, 5)
                pg.draw.rect(self.canvas, (10, 16, 25), meter, border_radius=2)
                meter.width = round(32 * min(1, p.portal_charge))
                pg.draw.rect(self.canvas, art.PORTAL_COLORS[a.portal_marks[p.pos] - 1],
                             meter, border_radius=2)

            dx, dy = p.facing
            if p.ability in ("laser", "rocket"):
                weapon = pg.Surface((32, 24), pg.SRCALPHA)
                if p.ability == "laser":
                    # A black pistol with a bright purple barrel and grip detail.
                    pg.draw.rect(weapon, (7, 9, 15), (5, 6, 23, 9), border_radius=3)
                    pg.draw.polygon(weapon, (7, 9, 15), [(9, 13), (17, 13), (15, 22), (10, 22)])
                    pg.draw.rect(weapon, (192, 95, 255), (11, 8, 13, 3), border_radius=1)
                    pg.draw.line(weapon, (192, 95, 255), (12, 17), (15, 17), 2)
                else:
                    # A chunky green launcher with a dark muzzle and bands.
                    pg.draw.rect(weapon, (30, 67, 35), (2, 5, 28, 14), border_radius=5)
                    pg.draw.rect(weapon, (91, 190, 76), (5, 7, 20, 10), border_radius=3)
                    pg.draw.rect(weapon, (24, 42, 28), (25, 5, 5, 14), border_radius=2)
                    pg.draw.line(weapon, (161, 229, 112), (10, 9), (20, 9), 2)
                weapon = pg.transform.rotate(weapon, -math.degrees(math.atan2(dy, dx)))
                self.canvas.blit(weapon, weapon.get_rect(center=(cx + 17 * dx, cy + 17 * dy)))
            else:
                pg.draw.circle(
                    self.canvas, COLORS[p.number], (cx + 20 * dx, cy + 20 * dy), 3
                )

    def draw_rogue(self):
        a = self.arena
        ox = ROGUE_OX
        accent = rogue_art.ACCENTS[min(len(rogue_art.ACCENTS) - 1, a.threat - 1)]
        ticks = pg.time.get_ticks()
        pulse = (1 + math.sin(ticks / 160)) / 2

        def center(cell, oy):
            return (round(ox + (cell[0] + .5)*TILE), round(oy + (cell[1] + .5)*TILE))

        self.text("DEPTH RUN", ox, 16, 36, (228, 245, 255))
        self.text(f"{int(a.height):04d} m", ox + 196, 24, 28, accent)
        difficulty = ROGUE_DIFFICULTIES[a.difficulty][0].upper()
        self.text(difficulty, ox + 285, 28, 20,
                  (119, 239, 177) if a.difficulty == "easy" else (169, 188, 208))
        near_edge = any(a.bottom - p.y < 2 for p in a.players if p.alive)
        goal = "TRAILING EDGE! MOVE UP" if near_edge else "BLAST THE GATES. CLIMB."
        self.text(f"THREAT {a.threat}    /    {goal}",
                  ox, 52, 20, (255, 139, 128) if near_edge else (169, 188, 208))

        for p in a.players:
            if not p.human:
                continue
            x = ox + 360 + 202 * p.number
            suit = "NECRO" if p.rogue_class == "necromancer" else p.rogue_class.upper()
            self.panel((x, 8, 193, 72), border=COLORS[p.number] if p.alive else (63, 71, 83))
            self.text(f"P{p.number + 1}  {suit}", x + 10, 15, 20, COLORS[p.number])
            rogue_art.health_pips(self.canvas, (x + 151, 22), p.hp if p.alive else 0,
                                  p.max_hp, 59)
            if not p.alive:
                self.text("OUT", x + 10, 36, 24, (169, 188, 208))
                continue

            for i, (item, value) in enumerate((("F", p.power), ("B", p.capacity), ("S", p.speed + 1))):
                offset = x + 19 + i*34
                icon = art.pickup_icon(item, 16)
                self.canvas.blit(icon, icon.get_rect(center=(offset, 40)))
                self.text("–" if item == "F" and p.rogue_class == "necromancer" else value,
                          offset + 13, 40, 20, (169, 188, 208), True)
            action_wait = max(p.class_wait, p.shield_wait)
            action_key = "C" if self.claims[p.number] == "keyboard" else "X"
            ink = CLASS_COLORS[p.rogue_class] if action_wait <= 0 else (169, 188, 208)
            if p.super_ready:
                ink = (255, 219, 137) if p.super_wait <= 0 else (169, 188, 208)
                label = f"HOLD {action_key}" if p.super_wait <= 0 else f"SUPER {p.super_wait:.1f}s"
            else:
                label = f"{action_key} READY" if action_wait <= 0 else f"{action_key} {action_wait:.1f}s"
            if p.rogue_class != "classic" or p.super_ready:
                self.text(label, x + 150, 40, 20, ink, True)

            for i, item in enumerate(("L", "R", "T", "U")):
                icon = art.pickup_icon(item, 19)
                n = p.specials.get(item, 0)
                if n == 0:
                    icon = icon.copy()
                    icon.set_alpha(91)
                offset = x + 20 + i*45
                self.canvas.blit(icon, icon.get_rect(center=(offset, 64)))
                self.text(n, offset + 18, 64, 20,
                          art.PICKUP_COLORS[item] if n else (115, 131, 151), True)

        clip = pg.Rect(ox, OY, a.cols * TILE, a.rows * TILE)
        self.canvas.set_clip(clip)
        oy = OY - round(a.camera_top * TILE)
        start_row = math.floor(a.camera_top)
        self.draw_terrain(a.cols, a.rows + 1, ox, oy, a.walls, a.crates,
                          start_row=start_row, frame=False)
        for y in a.gates:
            cy = oy + y*TILE
            if cy + TILE <= clip.top or cy >= clip.bottom:
                continue
            for x in range(1, a.cols - 1):
                if (x, y) in a.crates:
                    rogue_art.gate_mark(self.canvas, (ox + x*TILE, cy))
        for enemy in a.enemies:
            for x, y in enemy.warning:
                rogue_art.warning_tile(self.canvas, ox+x*TILE, oy+y*TILE, TILE, pulse)
        for cells, _ in a.enemy_pulses:
            for x, y in cells:
                rogue_art.warning_tile(self.canvas, ox+x*TILE, oy+y*TILE, TILE, pulse, impact=True)
        self.draw_board(a, ox, oy)
        for enemy in a.enemies:
            position = center((enemy.x, enemy.y), oy)
            if position[1] < clip.top + 6:
                rogue_art.incoming(self.canvas, position[0], OY + 9, enemy.kind)
                continue
            frame = (ticks // 120) % 4
            rogue_art.draw_enemy(self.canvas, enemy, position, frame)
        a.fx.draw(self.canvas, ox, oy, TILE)
        for p in a.players:
            if p.alive:
                x, y = center((p.x, p.y), oy)
                if p.action_hold is not None and p.super_wait <= 0:
                    rogue_art.super_aim(self.canvas, (x, y), p.action_hold / SUPER_HOLD,
                                        CLASS_COLORS[p.rogue_class])
                rogue_art.health_pips(self.canvas, (x, y - 23), p.hp, p.max_hp, 31)

        if a.age < 2.8 or a.boss_banner:
            label = "BROODMOTHER APPROACHING" if a.boss_banner else "KEEP CLIMBING"
            tag = pg.Rect(CX-140, OY+10, 280, 35)
            color = rogue_art.ENEMY_COLORS["broodkeeper"] if a.boss_banner else accent
            self.panel(tag, border=color)
            self.text(label, *tag.center, 20, color, True)

        self.canvas.blit(rogue_art.edge_hazard(clip.width), (clip.x, clip.bottom - 67))
        self.canvas.set_clip(None)
        pg.draw.rect(self.canvas, accent, clip.inflate(4, 4), 2, border_radius=5)
        pg.draw.line(self.canvas, (240, 105, 121), (clip.x, clip.bottom), (clip.right, clip.bottom), 2)
        self.draw_hints(704, ("A", "Space", "Bomb"), ("X", "C", "Class weapon"), ("B", "Q", "Laser"),
                        ("Y", "R", "Rocket"), ("RB", "E", "Ice"), ("LB", "F", "Sentry"),
                        ("Menu", "P", "Pause"), ("F11", "Fullscreen"))

    def draw_class_picker(self):
        self.text("03   /   LOADOUTS", CX, 83, 20, COLORS[0], True)
        self.text("PICK YOUR CLASS", CX, 135, 78, (228, 245, 255), True)
        self.text("Every pilot can choose independently. Broodmother drops a Super Core.",
                  CX, 181, 24, (169, 188, 208), True)
        for row, seat in enumerate(self.class_seats()):
            rect = self.class_row_rect(row)
            active = self.class_focus == row
            choice = self.class_choices.get(seat, "random")
            title, detail, super_name = CLASS_INFO.get(
                choice, ("Random", "A fresh roll each run. Duplicate classes allowed.", ""))
            color = CLASS_COLORS.get(choice, COLORS[seat])
            self.panel(rect, (30, 56, 76) if active else (24, 34, 54),
                       COLORS[seat] if active else (46, 63, 87))
            self.text(f"P{seat + 1}", rect.x + 20, rect.y + 13, 28, COLORS[seat])
            self.text(detail, rect.x + 75, rect.y + 12, 24)
            if super_name:
                self.text(f"SUPER: {super_name.upper()}", rect.x + 75, rect.y + 39, 20, color)
            self.text("<", rect.right - 202, rect.centery, 24, COLORS[seat], True)
            self.text(title, rect.right - 111, rect.centery, 28, color, True)
            self.text(">", rect.right - 22, rect.centery, 24, COLORS[seat], True)
        self.panel(BACK_BUTTON)
        self.draw_hints(BACK_BUTTON.centery, ("B", "Back"), center=BACK_BUTTON.centerx)
        self.draw_menu_button(START_BUTTON, "START GAME")
        self.draw_hints(662, ("D-pad", "Arrows", "Choose"), ("A", "Space", "Next class"),
                        ("X", "C", "Class weapon in game"))

    def draw_crate_drops(self):
        self.panel((884, 538, 232, 150))
        self.text("CRATE DROPS", 898, 546, 24, COLORS[0])
        rules = self.arena.drop_rules
        if not rules.chance_percent or not rules.weights:
            self.text("No drops this match", 898, 574, 20, (143, 161, 187))
            return
        enabled = {kind for kind, _ in rules.weights}
        visible_entries = [(kind, label) for kind, label in PICKUP_LABELS.items() if kind in enabled]
        for row, (kind, label) in enumerate(visible_entries):
            cy = 574 + row * 16
            icon = art.pickup_icon(kind, 18)
            self.canvas.blit(icon, icon.get_rect(center=(907, cy)))
            txt = self.fonts[20].render(label, True, (219, 230, 246))
            self.canvas.blit(txt, txt.get_rect(midleft=(924, cy)))

    def run(self):
        clock = pg.time.Clock()

        while self.running:
            dt = min(clock.tick(60) / 1000, 0.05)
            self.events()
            self.update(dt)
            self.draw()

        pg.quit()


if __name__ == "__main__":
    try:
        Game().run()
    except DropConfigError as error:
        raise SystemExit(str(error)) from None
