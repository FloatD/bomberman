"""Smooth vector-style sprites and hazard markings for Depth Run."""
import math
from functools import lru_cache

import pygame as pg

from arena_art import INK, mix

ACCENTS = ((73, 220, 255), (99, 233, 178), (163, 131, 255), (255, 139, 128), (255, 197, 93))
ENEMY_COLORS = {"crawler": (110, 231, 153), "skimmer": (186, 138, 255), "warden": (255, 158, 82),
                "broodkeeper": (255, 109, 146), "runner": (255, 218, 112)}


@lru_cache(maxsize=24)
def enemy_sprite(kind, facing, frame):
    surface = pg.Surface((120, 120), pg.SRCALPHA)
    color = ENEMY_COLORS[kind]
    dark, light = mix(color, INK, .63), mix(color, (246, 255, 255), .55)
    pg.draw.ellipse(surface, (6, 12, 21, 172), (17, 91, 86, 13))
    bob = (0, 3, 5, 3)[frame]
    if kind in ("crawler", "runner"):
        for x, lift in ((23, bob), (70, 5-bob)):
            pg.draw.rect(surface, INK, (x, 65-lift, 27, 24), border_radius=8)
            pg.draw.rect(surface, dark, (x+3, 67-lift, 21, 17), border_radius=6)
        pg.draw.rect(surface, INK, (22, 27-bob, 76, 52), border_radius=22)
        pg.draw.rect(surface, color, (27, 31-bob, 66, 41), border_radius=18)
        pg.draw.rect(surface, dark, (36, 44-bob, 48, 23), border_radius=9)
    elif kind == "skimmer":
        pg.draw.polygon(surface, INK, [(17, 62-bob), (40, 35-bob), (60, 25-bob),
                                      (80, 35-bob), (103, 62-bob), (60, 83-bob)])
        pg.draw.polygon(surface, color, [(24, 60-bob), (60, 32-bob), (96, 60-bob), (60, 75-bob)])
        pg.draw.circle(surface, dark, (60, 55-bob), 15)
        pg.draw.line(surface, light, (26, 67-bob), (40, 68-bob), 4)
        pg.draw.line(surface, light, (93, 67-bob), (79, 68-bob), 4)
    elif kind == "broodkeeper":
        # Hex-armored shell, three eyes and amber brood chambers.
        shell = [(10, 48-bob), (33, 22-bob), (87, 22-bob), (110, 48-bob),
                 (101, 82-bob), (60, 94-bob), (19, 82-bob)]
        pg.draw.polygon(surface, INK, shell)
        pg.draw.polygon(surface, dark, [(15, 50-bob), (36, 27-bob), (84, 27-bob), (105, 50-bob),
                                       (96, 78-bob), (60, 89-bob), (24, 78-bob)])
        pg.draw.polygon(surface, color, [(36, 31-bob), (84, 31-bob), (95, 51-bob), (60, 74-bob),
                                        (25, 51-bob)])
        for x in (27, 93):
            pg.draw.circle(surface, INK, (x, 70-bob), 12)
            pg.draw.circle(surface, (255, 203, 100), (x, 70-bob), 6)
        pg.draw.rect(surface, INK, (34, 41-bob, 52, 24), border_radius=8)
        for x in (44, 76):
            pg.draw.circle(surface, light, (x, 53-bob), 4)
    else:
        for x in (11, 86):
            pg.draw.rect(surface, INK, (x, 44, 23, 45), border_radius=8)
            pg.draw.rect(surface, dark, (x+4, 48, 15, 34), border_radius=5)
        pg.draw.rect(surface, INK, (22, 18-bob, 76, 72), border_radius=17)
        pg.draw.rect(surface, color, (27, 23-bob, 66, 60), border_radius=12)
        pg.draw.line(surface, light, (37, 29-bob), (82, 29-bob), 4)
        pg.draw.rect(surface, dark, (37, 40-bob, 46, 26), border_radius=8)
        pg.draw.rect(surface, INK, (52, 69-bob, 16, 8), border_radius=3)
    dx, dy = facing
    gx, gy = 60 + dx*8, 54-bob + dy*4
    pg.draw.circle(surface, INK, (gx, gy), 9)
    pg.draw.circle(surface, light, (gx, gy), 5 if kind != "warden" else 6)
    size = 68 if kind == "broodkeeper" else 39 if kind == "runner" else 49
    return pg.transform.smoothscale(surface, (size, size))


@lru_cache(maxsize=3)
def edge_hazard(width):
    overlay = pg.Surface((width, 67), pg.SRCALPHA)
    for y in range(67):
        opacity = round(150 * (y / 66) ** 2.1)
        pg.draw.line(overlay, (203, 35, 75, opacity), (0, y), (width, y))
    for x in range(-15, width, 16):
        pg.draw.line(overlay, (255, 139, 120, 139), (x, 66), (x + 6, 60), 2)
    return overlay


def gate_mark(screen, top_left):
    x, y = top_left
    # Amber rivets mark the rows you must break through to keep climbing.
    for off in (10, 15, 20, 25, 30):
        pg.draw.line(screen, (246, 165, 84), (x+off, y+33), (x+off+2, y+30), 1)


def incoming(screen, x, y, kind):
    color = ENEMY_COLORS[kind]
    points = [(x-5, y-3), (x+5, y-3), (x, y+3)]
    pg.draw.polygon(screen, color, points)


def warning_tile(screen, left, top, size, bright, *, impact=False):
    color = (255, 183, 97) if impact else (242, 113, 120)
    inner = pg.Rect(left+2, top+2, size-4, size-4)
    if impact:
        pg.draw.rect(screen, mix(color, INK, .42), inner, border_radius=6)
    else:
        pg.draw.rect(screen, mix(color, INK, .66 - .12*bright), inner, border_radius=6)
        pg.draw.line(screen, mix(color, INK, .35), (left+7, top+size-7), (left+size-7, top+7), 2)
    pg.draw.rect(screen, color, inner, 2 if not impact else 3, border_radius=6)


def draw_enemy(screen, enemy, center, frame):
    icon = "runner" if enemy.summoned else enemy.kind
    sprite = enemy_sprite(icon, enemy.facing, frame)
    screen.blit(sprite, sprite.get_rect(center=center))
    x, y = center
    if enemy.summoning:
        progress = 1 - enemy.summoning / .90
        pg.draw.circle(screen, (255, 203, 100), center, round(28 + progress*17), 3)
    if enemy.entry:
        pg.draw.circle(screen, mix(ENEMY_COLORS[icon], INK, .28), center, round(17 + 20*enemy.entry), 1)
    if enemy.hit_flash:
        pg.draw.circle(screen, (248, 247, 235), center, 18, 2)
    if enemy.chill:
        pg.draw.circle(screen, (102, 217, 255), center, 20, 2)
    if enemy.max_hp > 1:
        width = 54 if icon == "broodkeeper" else 32
        top = y - (30 if icon == "broodkeeper" else 21)
        bar = pg.Rect(x - width//2, top, width, 6)
        pg.draw.rect(screen, INK, bar, border_radius=3)
        bar.inflate_ip(-2, -2)
        bar.width = round(bar.width * enemy.hp / enemy.max_hp)
        if bar.width:
            pg.draw.rect(screen, ENEMY_COLORS[icon], bar, border_radius=2)


def health_pips(screen, center, hp, maximum, width):
    """High-contrast segmented health, readable both on the map and in cards."""
    x, y = center
    maximum = max(1, maximum)
    gap = 2 if width < 40 else 3
    box = pg.Rect(x - width//2, y - 4, width, 8)
    pg.draw.rect(screen, (9, 14, 25), box.inflate(3, 3), border_radius=4)
    for i in range(maximum):
        left = round(i * (width + gap) / maximum)
        right = round((i+1) * (width + gap) / maximum) - gap
        if right > left:
            color = (255, 116, 151) if i < hp else (85, 65, 87)
            pg.draw.rect(screen, color, (box.x + left, box.y, right - left, box.height), border_radius=2)


def shield_mark(screen, center):
    x, y = center
    rect = pg.Rect(x - 20, y - 20, 40, 40)
    for start in (.28, math.pi + .28):
        pg.draw.arc(screen, (127, 245, 214), rect, start, start + 1.62, 2)


def shield_icon(screen, center, color):
    x, y = center
    guard = [(x - 6, y - 5), (x, y - 7), (x + 6, y - 5), (x + 5, y + 3),
             (x, y + 7), (x - 5, y + 3)]
    pg.draw.polygon(screen, mix(color, INK, .74), guard)
    pg.draw.polygon(screen, color, guard, 1)


def class_bomb_mark(screen, center, motion, direction, phase):
    x, y = center
    dx, dy = direction or (0, 0)
    color = (255, 188, 119) if motion == "throw" else (196, 146, 255)
    if dx or dy:
        for i in (-5, 5):
            offset = x - i*dy, y + i*dx
            pg.draw.line(screen, mix(color, INK, .28),
                         (offset[0] - 25*dx, offset[1] - 25*dy),
                         (offset[0] - 12*dx, offset[1] - 12*dy), 2)
    if motion == "seek":
        point = phase * .50
        pg.draw.arc(screen, color, (x - 17, y - 17, 34, 34), point, point + 2.2, 2)
    else:
        pg.draw.arc(screen, color, (x - 17, y - 17, 34, 34), .18, 2.96, 2)


def draw_sentry(screen, center, life, phase, *, facing, owner_color):
    x, y = center
    amber = (255, 192, 106)
    dark = mix(amber, INK, .73)
    live = mix(amber, INK, .28) if life < 1.5 and phase % 4 < 2 else amber
    pg.draw.circle(screen, INK, center, 15)
    pg.draw.circle(screen, dark, center, 13)
    pg.draw.circle(screen, owner_color, center, 13, 1)
    dx, dy = facing
    mag = math.hypot(dx, dy) or 1
    nx, ny = dx / mag, dy / mag
    if dx or dy:
        nose = round(x + nx * 13), round(y + ny * 13)
        pg.draw.line(screen, (33, 38, 53), center, nose, 7)
        pg.draw.line(screen, live, center, nose, 4)
    for guard in ((x - 11, y + 9), (x, y + 13), (x + 11, y + 9)):
        pg.draw.line(screen, live, (x, y + 3), guard, 2)
    pg.draw.rect(screen, live, (x - 9, y - 9, 18, 16), border_radius=4)
    pg.draw.rect(screen, (33, 38, 53), (x - 6, y - 6, 12, 9), border_radius=3)
    pg.draw.circle(screen, (255, 242, 191), (x, y - 1), 3)
    pg.draw.arc(screen, live, (x - 17, y - 17, 34, 34), .30, 2.8, 2)


def sentry_pulse(screen, center, vx, vy):
    x, y = center
    scale = math.hypot(vx, vy) or 1
    tail = round(x - 14*vx/scale), round(y - 14*vy/scale)
    pg.draw.line(screen, (255, 184, 96), tail, center, 3)
    pg.draw.circle(screen, (255, 242, 191), center, 3)


@lru_cache(maxsize=1)
def core_icon():
    """Faceted upgrade core, distinct from all circular weapon pickups."""
    surface = pg.Surface((52, 52), pg.SRCALPHA)
    for r, a in ((25, 16), (22, 23), (20, 42)):
        pg.draw.circle(surface, (205, 132, 255, a), (26, 26), r, 2)
    gem = [(26, 6), (43, 18), (38, 37), (26, 46), (14, 37), (9, 18)]
    pg.draw.polygon(surface, (33, 18, 60), gem)
    pg.draw.polygon(surface, (255, 215, 136), gem, 2)
    pg.draw.polygon(surface, (178, 100, 245), [(26, 11), (39, 20), (35, 34), (26, 41), (17, 34), (13, 20)])
    pg.draw.polygon(surface, (246, 219, 255), [(26, 12), (34, 24), (26, 37), (18, 24)])
    pg.draw.polygon(surface, (255, 255, 240), [(26, 13), (29, 23), (26, 33), (22, 23)])
    return surface


def ghost_bomb(screen, center, phase, armed, boosted=False):
    x, y = center
    y -= 3 + round(2 * math.sin(phase * .65))
    tint = (250, 203, 255) if boosted else (196, 146, 255)
    pg.draw.ellipse(screen, (9, 13, 23), (x-10, y+10, 20, 6))
    pg.draw.circle(screen, (35, 19, 62), (x, y), 11)
    pg.draw.circle(screen, tint, (x, y), 9, 2)
    pg.draw.arc(screen, (243, 224, 255), (x-7, y-7, 14, 14), .65, 2.45, 1)
    for dx in (-3, 3):
        pg.draw.circle(screen, tint, (x+dx, y+1), 2)
    if armed:
        pg.draw.circle(screen, (224, 178, 255), (x+6, y-9), 2 + phase % 2)
    if boosted:
        pg.draw.circle(screen, (252, 216, 248), (x, y), 14, 1)


def arc_blast(screen, origin, cells, radius, tint, life, tile):
    """Visualize the actual blast disk and light the reachable floor tiles."""
    local_r = math.ceil(radius * tile)
    width = max(tile + 2, local_r * 2 + tile + 2)
    mid = width // 2
    layer = pg.Surface((width, width), pg.SRCALPHA)
    strength = max(0., min(1., life / .65))
    tint = tint or (255, 162, 120)
    for dx, dy in cells:
        px, py = mid + dx * tile, mid + dy * tile
        pg.draw.rect(layer, (*tint, round(27 * strength)),
                     (px-tile//2+2, py-tile//2+2, tile-4, tile-4), border_radius=8)
    # Thin perimeter rather than a solid flash keeps the surrounding arena readable.
    pg.draw.circle(layer, (*tint, round(137 * strength)), (mid, mid), local_r, 2)
    pg.draw.circle(layer, (*mix(tint, (255, 255, 255), .55), round(189 * strength)),
                   (mid, mid), max(1, round(local_r * (1. - strength * .64))), 2)
    screen.blit(layer, (origin[0] - mid, origin[1] - mid))


def super_aim(screen, center, amount, color):
    x, y = center
    pg.draw.circle(screen, (18, 25, 36), center, 22, 3)
    pg.draw.arc(screen, color, (x-22, y-22, 44, 44), math.pi/2,
                math.pi/2 + math.tau * min(1, amount), 3)
    if amount >= 1:
        for dx, dy in ((0, -26), (-26, 0), (26, 0), (0, 26)):
            pg.draw.circle(screen, (238, 255, 255), (x + dx, y + dy), 2)
