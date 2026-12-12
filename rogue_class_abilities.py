"""Depth Run class bomb behavior, layered over the shared bomb/explosion engine."""
from collections import deque
import math

THROW_RANGE = 7
THROW_STEP = .078
SEEK_RANGE = 7
SEEK_STEP = .18
_DIRECTIONS = ((0, -1), (-1, 0), (1, 0), (0, 1))


def _add(cell, direction):
    return cell[0] + direction[0], cell[1] + direction[1]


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
        if steps == SEEK_RANGE:
            continue
        for direction in _DIRECTIONS:
            next_cell = _add(cell, direction)
            if next_cell in seen or not _open(arena, bomb, next_cell):
                continue
            next_step = first or direction
            if next_cell in targets:
                return next_step
            seen.add(next_cell)
            queue.append((next_cell, next_step, steps + 1))
    return None


def arm_class_bomb(arena, player, bomb):
    """Arm a newly planted regular bomb according to its owner's class.

    Slow traps are deliberately unaffected. A point-blank blocked throw or a
    seeker without a target acts as a regular timed bomb, so gates can be opened.
    """
    if bomb.slow:
        return
    skill = getattr(player, "rogue_class", "classic")
    if skill == "ranged":
        direction = player.facing
        if direction not in _DIRECTIONS or not _open(arena, bomb, _add(bomb.pos, direction)):
            return
        bomb.rogue_motion = "throw"
        bomb.rogue_direction = direction
        bomb.rogue_wait = THROW_STEP
        bomb.rogue_steps = THROW_RANGE
    elif skill == "seeker":
        # Point at a nearby crate to plant a regular bomb for opening the route.
        if _add(bomb.pos, player.facing) in arena.crates:
            return
        targets = _enemy_tiles(arena)
        if bomb.pos in targets:
            bomb.fuse = 0
            return
        direction = _seek_next(arena, bomb, targets)
        if direction:
            bomb.rogue_motion = "seek"
            bomb.rogue_direction = direction
            bomb.rogue_wait = SEEK_STEP


def advance_class_bombs(arena, dt):
    """Move class bombs before standard fuse, collision and explosion updates."""
    if not any(getattr(b, "rogue_motion", None) for b in arena.bombs):
        return
    targets = _enemy_tiles(arena)
    for bomb in arena.bombs:
        motion = getattr(bomb, "rogue_motion", None)
        if not motion or bomb.fuse <= 0 or bomb.pos in arena.fire or bomb.slide_direction:
            continue
        if bomb.pos in targets:
            bomb.fuse = 0
            continue
        remaining = min(dt, bomb.fuse)
        while bomb.rogue_wait <= remaining + 1e-9:
            remaining = max(0.0, remaining - bomb.rogue_wait)
            if motion == "throw":
                next_cell = _add(bomb.pos, bomb.rogue_direction)
                if not _open(arena, bomb, next_cell):
                    bomb.fuse = 0  # Blast reaches the adjacent crate, but not through it.
                    break
                bomb.pos = next_cell
                bomb.rogue_steps -= 1
                bomb.rogue_wait = THROW_STEP
                if bomb.rogue_steps == 0:
                    bomb.fuse = 0
            else:
                direction = _seek_next(arena, bomb, targets)
                bomb.rogue_direction = direction or (0, 0)
                if direction:
                    bomb.pos = _add(bomb.pos, direction)
                bomb.rogue_wait = SEEK_STEP
            if bomb.fuse <= 0 or bomb.pos in targets or bomb.pos in arena.fire:
                bomb.fuse = 0
                break
        if bomb.fuse > 0:
            bomb.rogue_wait -= remaining


def try_shove(arena, player, direction, candidate_x, candidate_y):
    """Give the Pusher one shove when an attempted movement axis is blocked.

    A planted bomb reuses the established bomb-kick rules and an interior metal
    block moves exactly one tile. Rails and walls used to bound the world stay put.
    """
    # Import the exact pilot/body collision geometry only after RogueRun has loaded.
    from rogue_run import circle_overlaps_tile

    if getattr(player, "rogue_class", None) != "pusher" or direction not in _DIRECTIONS:
        return False

    x, y = math.floor(candidate_x + .5), math.floor(candidate_y + .5)
    dx, dy = direction

    def overlaps(cell):
        return circle_overlaps_tile(candidate_x, candidate_y, cell)

    blockers = [((tx, ty), None) for tx in range(x - 1, x + 2)
                for ty in range(y - 1, y + 2)
                if overlaps((tx, ty)) and (not arena.in_bounds((tx, ty))
                    or (tx, ty) in arena.walls or (tx, ty) in arena.crates)]
    blockers += [(bomb.pos, bomb) for bomb in arena.bombs if not bomb.slow
                 and overlaps(bomb.pos)
                 and not circle_overlaps_tile(player.x, player.y, bomb.pos)]
    if len(blockers) != 1:
        return False
    cell, bomb = blockers[0]
    if (cell[0] - player.x) * dx + (cell[1] - player.y) * dy <= 0:
        return False
    if bomb is not None:
        if not arena.push_bomb(player, cell, direction):
            return False
        bomb.rogue_motion = None  # The kick now owns this bomb's direction.
        return True
    if cell not in arena.walls or not 0 < cell[0] < arena.cols - 1:
        return False
    destination = _add(cell, direction)
    if (not arena.bomb_slide_clear(destination) or destination in arena.items
            or destination in _enemy_tiles(arena) or destination in arena.fire
            or any(p.alive and circle_overlaps_tile(p.x, p.y, destination)
                   for p in arena.players)):
        return False
    arena.walls.remove(cell)
    arena.walls.add(destination)
    return True
