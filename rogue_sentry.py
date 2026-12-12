"""Small, temporary ally sentries for Depth Run."""
from dataclasses import dataclass
import math

SENTRY_LIFE = 12.0
SENTRY_RANGE = 8.0
BULLET_SPEED = 11.0
SENTRY_INTERVAL = 1.0


@dataclass
class Sentry:
    pos: tuple
    owner: int
    life: float = SENTRY_LIFE
    cooldown: float = 0.0
    facing: tuple = (0, -1)


@dataclass
class SentryShot:
    x: float
    y: float
    vx: float
    vy: float
    owner: int
    range_left: float = SENTRY_RANGE


def blocked(arena, x, y):
    cell = math.floor(x + .5), math.floor(y + .5)
    return not arena.in_bounds(cell) or cell in arena.walls or cell in arena.crates


def sight(arena, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    length = max(1, math.ceil(math.hypot(dx, dy) * 9))
    return not any(blocked(arena, a[0] + dx * i/length, a[1] + dy * i/length)
                   for i in range(1, length + 1))


def deploy(arena, player):
    if any(s.pos == player.pos for s in arena.sentries):
        return False
    if sum(s.owner == player.number for s in arena.sentries) >= 2:
        return False
    arena.sentries.append(Sentry(player.pos, player.number, facing=player.facing))
    arena.cue("plant", player.pos)
    return True


def update_sentries(arena, dt):
    """Aim at visible enemies and fire at most once per second per sentry."""
    arena.sentries = [s for s in arena.sentries
                      if s.life > 0 and s.pos[1] + .5 < arena.bottom and arena.in_bounds(s.pos)]
    arena.sentry_shots = [b for b in arena.sentry_shots if b.y + .5 < arena.bottom]
    shots = []
    for shot in arena.sentry_shots:
        travel = min(shot.range_left, BULLET_SPEED * dt)
        steps = max(1, math.ceil(travel / .12))
        stride = travel / steps
        for _ in range(steps):
            shot.x += stride * shot.vx
            shot.y += stride * shot.vy
            if blocked(arena, shot.x, shot.y):
                break
            enemy = next((e for e in arena.enemies if e.hp and
                          math.hypot(e.x - shot.x, e.y - shot.y) <=
                          (.53 if e.kind == "broodkeeper" else .42)), None)
            if enemy:
                arena.hit_enemy(enemy, 1, shot.owner)
                break
        else:
            shot.range_left -= travel
            if shot.range_left > 0:
                shots.append(shot)
    arena.sentry_shots = shots

    for sentry in arena.sentries:
        age = min(dt, sentry.life)
        sentry.life -= age
        sentry.cooldown -= age
        if sentry.cooldown > 1e-8 or sentry.life <= 0:
            continue
        sx, sy = sentry.pos
        targets = sorted((math.hypot(e.x - sx, e.y - sy), i, e)
                         for i, e in enumerate(arena.enemies)
                         if e.hp and e.y + .5 < arena.bottom)
        for length, _, enemy in targets:
            if length > SENTRY_RANGE:
                break
            if not sight(arena, sentry.pos, (enemy.x, enemy.y)):
                continue
            if length <= .42:
                arena.hit_enemy(enemy, 1, sentry.owner)
            else:
                vx, vy = (enemy.x - sx) / length, (enemy.y - sy) / length
                sentry.facing = (vx, vy)
                arena.sentry_shots.append(SentryShot(sx, sy, vx, vy, sentry.owner))
            sentry.cooldown = SENTRY_INTERVAL
            arena.cue("sentry", sentry.pos)
            break
        else:
            sentry.cooldown = max(0, sentry.cooldown)
