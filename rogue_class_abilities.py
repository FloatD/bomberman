"""Depth Run class weapons, bomb movement and bounded shoves."""
from collections import deque
import math

THROW_RANGE = 6
THROW_STEP = .078
SEEK_RANGE = 7
SEEK_STEP = .18
NECRO_RADIUS = 1.35
KNIGHT_SUPER_RADIUS = 3.5
MAX_SHOVE = 3
CLASS_INFO = {
    "classic": ("Off", "Classic bomb; X fires stocked weapons.", ""),
    "knight": ("Knight", "Five hearts. X spends shield on a burst.", "Nova"),
    "ranged": ("Ranged", "X lobs a bomb down the lane.", "Mortar"),
    "necromancer": ("Necromancer", "X sends out a small homing ghost bomb.", "Wraith"),
    "pusher": ("Pusher", "X shoves up to three boxes, walls or bombs.", "Ram"),
    "melee": ("Melee", "X pops a bomb one tile ahead.", "Ground slam"),
}
# Shared class cooldown; supers trade a longer commitment for a stronger shot.
CLASS_WAIT = {"knight": 1.8, "ranged": 2.5, "necromancer": 2.35,
              "pusher": .85, "melee": 1.6}
SUPER_WAIT = {"knight": 11., "ranged": 7.5,
              "necromancer": 7., "pusher": 6., "melee": 7.5}
SUPER_HOLD = .62
_DIRECTIONS = ((0, -1), (-1, 0), (1, 0), (0, 1))


def offset(cell, direction, steps=1):
    return cell[0] + steps * direction[0], cell[1] + steps * direction[1]


def _open(arena, bomb, cell):
    return (arena.in_bounds(cell) and cell not in arena.walls and cell not in arena.crates
            and not any(other is not bomb and other.pos == cell for other in arena.bombs))


def _enemy_tiles(arena):
    return {enemy.pos for enemy in arena.enemies if enemy.hp > 0}


def _seek_next(arena, bomb, targets):
    """Shortest legal step to a living enemy, with a bounded search."""
    if not targets or bomb.pos in targets:
        return None
    queue = deque([(bomb.pos, None, 0)])
    seen = {bomb.pos}
    while queue:
        cell, first, steps = queue.popleft()
        if steps == (10 if bomb.rogue_super else SEEK_RANGE):
            continue
        for direction in _DIRECTIONS:
            next_cell = offset(cell, direction)
            if next_cell in seen or not _open(arena, bomb, next_cell):
                continue
            next_step = first or direction
            if next_cell in targets:
                return next_step
            seen.add(next_cell)
            queue.append((next_cell, next_step, steps + 1))
    return None


def arm_class_bomb(arena, player, bomb, *, supercharged=False):
    """Arm the separate class weapon; A/Space can always plant a timed bomb."""
    if bomb.slow:
        return False
    skill = player.rogue_class
    bomb.rogue_super = supercharged
    if skill in ("ranged", "melee"):
        bomb.rogue_motion = "throw" if skill == "ranged" else "uppercut"
        bomb.rogue_direction = player.facing
        bomb.rogue_wait = THROW_STEP if skill == "ranged" else .19
        bomb.rogue_steps = (8 if supercharged else THROW_RANGE) if skill == "ranged" else 1
        if supercharged:
            bomb.rogue_radius = 2.45 if skill == "ranged" else 2.20
            bomb.rogue_damage = 2
        else:
            bomb.power = min(bomb.power, 2 if skill == "ranged" else 1)
        if not _open(arena, bomb, offset(bomb.pos, bomb.rogue_direction)):
            # Give Hard pilots a chance to move away after a point-blank throw.
            bomb.fuse = min(bomb.fuse, .7)
            bomb.rogue_motion = None
    elif skill == "necromancer":
        bomb.rogue_radius = NECRO_RADIUS
        bomb.rogue_damage = 3 if supercharged else 1
        targets = _enemy_tiles(arena)
        if bomb.pos in targets:
            bomb.fuse = 0.
        else:
            direction = _seek_next(arena, bomb, targets)
            if direction:
                bomb.rogue_motion = "seek"
                bomb.rogue_direction = direction
                bomb.rogue_wait = .115 if supercharged else SEEK_STEP
    else:
        return False
    return True


def advance_class_bombs(arena, dt):
    """Move class bombs before standard fuse, collision and explosion updates."""
    if not any(b.rogue_motion for b in arena.bombs):
        return
    targets = _enemy_tiles(arena)
    for bomb in arena.bombs:
        motion = bomb.rogue_motion
        if not motion or bomb.fuse <= 0 or bomb.pos in arena.fire or bomb.slide_direction:
            continue
        if bomb.pos in targets and motion != "uppercut":
            bomb.fuse = 0.
            continue
        remaining = min(dt, bomb.fuse)
        while bomb.rogue_wait <= remaining + 1e-9:
            remaining = max(0., remaining - bomb.rogue_wait)
            if motion in ("throw", "uppercut"):
                next_cell = offset(bomb.pos, bomb.rogue_direction)
                if not _open(arena, bomb, next_cell):
                    bomb.fuse = 0.
                    break
                bomb.pos = next_cell
                bomb.rogue_steps -= 1
                bomb.rogue_wait = THROW_STEP
                if bomb.rogue_steps == 0:
                    if motion == "uppercut":
                        bomb.rogue_motion = None
                        bomb.fuse = min(bomb.fuse, .48 + dt)
                    else:
                        bomb.fuse = 0.
                    break
            else:
                direction = _seek_next(arena, bomb, targets)
                bomb.rogue_direction = direction or (0, 0)
                if direction:
                    bomb.pos = offset(bomb.pos, direction)
                bomb.rogue_wait = .115 if bomb.rogue_super else SEEK_STEP
            if bomb.fuse <= 0 or bomb.pos in targets or bomb.pos in arena.fire:
                bomb.fuse = 0.
                break
        if bomb.fuse > 0:
            bomb.rogue_wait -= remaining


def shove_line(arena, player, *, boosted=False):
    """Shift a contiguous line, atomically, until the first impassable tile."""
    from blast_arena import PUSH_STEP
    from rogue_run import circle_overlaps_tile

    if player.rogue_class != "pusher" or player.facing not in _DIRECTIONS:
        return False
    direction = player.facing
    start = offset(player.pos, direction)
    bombs = {b.pos: b for b in arena.bombs}
    enemies = _enemy_tiles(arena)

    def fixed(cell):
        return (not arena.in_bounds(cell) or cell[0] in (0, arena.cols - 1)
                or cell in arena.fire or cell in arena.items or cell in enemies
                or any(p.alive and circle_overlaps_tile(p.x, p.y, cell) for p in arena.players))

    contents = []
    end = start
    while not fixed(end):
        bomb = bombs.get(end)
        if bomb is not None and (bomb.slow or bomb.fuse <= 0):
            return False
        tile = arena.walls if end in arena.walls else arena.crates if end in arena.crates else None
        if bomb is None and tile is None:
            break
        if len(contents) == MAX_SHOVE:
            return False
        contents.append((end, bomb, tile))
        end = offset(end, direction)
    if not contents or fixed(end):
        return False
    moves = 1
    if boosted:
        for steps in (2, 3):
            beyond = offset(end, direction, steps - 1)
            if fixed(beyond) or beyond in bombs or beyond in arena.walls or beyond in arena.crates:
                break
            moves = steps
    # Remove first, then replace: boosted shifts can put one object in a
    # different object's previous cell.
    for cell, _, tiles in contents:
        if tiles is not None:
            tiles.remove(cell)
    for idx, (cell, bomb, tiles) in enumerate(contents):
        dest = offset(cell, direction, moves)
        if tiles is not None:
            tiles.add(dest)
        else:
            bomb.pos = dest
            bomb.rogue_motion = None
            # Only the object at the front can slide further. A trailing bomb
            # would otherwise detonate against the very stack we just moved.
            bomb.slide_direction = direction if idx == len(contents) - 1 else None
            bomb.slide_wait = PUSH_STEP
    arena.cue("kick", start)
    return True
