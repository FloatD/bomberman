"""Original, dependency-free (beyond pygame) arcade artwork for Blast Arena."""
import math
from functools import lru_cache

import pygame as pg

INK = (7, 12, 21)
AMBER = (255, 188, 87)
ICE = (109, 222, 251)


def mix(a, b, weight):
    return tuple(round(x + (y - x) * weight) for x, y in zip(a, b))


@lru_cache(maxsize=32)
def backdrop(size):
    w, h = size
    surf = pg.Surface(size)
    for y in range(h):
        pg.draw.line(surf, mix((20, 34, 52), (8, 12, 23), y / h), (0, y), (w, y))
    for x in range(0, w, 24):
        for y in range(0, h, 24):
            surf.set_at((x, y), (42, 59, 78))
    pg.draw.line(surf, (36, 57, 78), (24, 91), (w - 24, 91))
    return surf


@lru_cache(maxsize=16)
def tile(size, kind, alternate):
    s = pg.Surface((size, size))
    s.fill((10, 16, 25))
    r = pg.Rect(1, 1, size - 2, size - 2)
    floor = (26, 42, 56) if alternate else (29, 48, 62)
    pg.draw.rect(s, floor, r, border_radius=4)
    pg.draw.line(s, mix(floor, (93, 133, 149), .19), (5, 2), (size - 6, 2))
    if kind == "wall":
        pg.draw.rect(s, (20, 30, 45), r, border_radius=5)
        pg.draw.rect(s, (73, 97, 122), (2, 2, size - 4, size - 8), border_radius=5)
        pg.draw.rect(s, (47, 64, 86), (5, 5, size - 10, size - 14), border_radius=3)
        pg.draw.line(s, (106, 138, 161), (7, 4), (size - 8, 4))
        for dy in (0, 4, 8):
            pg.draw.line(s, (28, 42, 61), (13, 12 + dy), (size - 14, 12 + dy), 2)
        for x in (8, size - 9):
            pg.draw.circle(s, (141, 171, 190), (x, size - 13), 1)
    elif kind == "crate":
        pg.draw.rect(s, (10, 16, 25), (4, 7, size - 7, size - 8), border_radius=5)
        pg.draw.rect(s, (179, 110, 53), (4, 4, size - 8, size - 8), border_radius=5)
        pg.draw.rect(s, (96, 56, 35), (7, 7, size - 14, size - 14), border_radius=3)
        for y in (11, 18, 25):
            pg.draw.line(s, (132, 76, 43), (8, y), (size - 9, y))
        pg.draw.line(s, (220, 152, 73), (10, size - 11), (size - 11, 10), 4)
        for x in (7, size - 8):
            for y in (7, size - 8):
                pg.draw.circle(s, (250, 198, 111), (x, y), 1)
    else:
        pg.draw.line(s, (44, 66, 78), (5, size - 7), (10, size - 7))
        pg.draw.line(s, (44, 66, 78), (5, size - 7), (5, size - 11))
    return s


@lru_cache(maxsize=128)
def pilot(color, facing, frame, scale):
    s = pg.Surface((24, 24), pg.SRCALPHA)
    dark = mix(color, INK, .63)
    light = mix(color, (255, 255, 245), .47)
    dx, dy = facing
    pg.draw.ellipse(s, (4, 9, 15, 145), (2, 19, 20, 4))
    pg.draw.rect(s, INK, (5, 10, 14, 11), border_radius=3)
    pg.draw.rect(s, dark, (7, 11, 10, 8), border_radius=2)
    pg.draw.rect(s, color, (9, 13, 6, 4), border_radius=1)
    for x, y in ((5, 18 - frame), (14, 17 + frame)):
        pg.draw.rect(s, INK, (x, y, 5, 4), border_radius=1)
        pg.draw.line(s, light, (x + 1, y + 1), (x + 3, y + 1))
    pg.draw.polygon(s, INK, [(3, 5), (7, 1), (17, 1), (21, 5), (21, 12), (17, 15), (7, 15), (3, 12)])
    pg.draw.polygon(s, dark, [(4, 6), (8, 2), (16, 2), (20, 6), (20, 11), (16, 14), (8, 14), (4, 11)])
    pg.draw.lines(s, color, False, [(4, 6), (8, 2), (16, 2), (20, 6)], 2)
    pg.draw.line(s, light, (8, 3), (15, 3))
    if dy < 0:
        pg.draw.rect(s, color, (9, 6, 6, 5), border_radius=1)
        pg.draw.line(s, light, (10, 7), (13, 7))
    else:
        vx = 7 + dx * 2
        pg.draw.rect(s, (6, 16, 29), (vx, 6, 10, 5), border_radius=2)
        pg.draw.line(s, light, (vx + 2, 7), (vx + 7, 7))
        pg.draw.line(s, color, (vx + 3, 9), (vx + 7, 9))
    return pg.transform.scale(s, (24 * scale, 24 * scale))


def bomb(screen, center, color, fuse, slow):
    x, y = center
    radius = 11 if slow else 13 + round(2 * math.sin(fuse * 18))
    pg.draw.ellipse(screen, INK, (x - 16, y + 9, 32, 9))
    pg.draw.circle(screen, INK, center, radius + 3)
    pg.draw.circle(screen, color, center, radius + 1)
    pg.draw.circle(screen, (37, 100, 133) if slow else (35, 44, 62), center, radius - 1)
    pg.draw.line(screen, (143, 180, 203), (x - 6, y - 5), (x - 2, y - 7), 2)
    if slow:
        pg.draw.circle(screen, ICE, center, 5, 2)
    else:
        pg.draw.lines(screen, AMBER, False, [(x + 4, y - 10), (x + 6, y - 16), (x + 10, y - 18)], 2)
        pg.draw.circle(screen, AMBER, (x + 10, y - 18), 3 + int(fuse * 14) % 2)
        pg.draw.circle(screen, (255, 247, 207), (x + 10, y - 18), 1)


def blast(screen, cells, x, y, t, offset, size):
    cx = offset[0] + x * size + size // 2
    cy = offset[1] + y * size + size // 2
    strength = max(0.0, min(1.0, t * 5))
    outer = mix((140, 50, 39), (255, 111, 48), strength)
    core = mix(AMBER, (255, 248, 208), strength)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if (x + dx, y + dy) in cells:
            target = (cx + dx * (size // 2 + 1), cy + dy * (size // 2 + 1))
            pg.draw.line(screen, outer, (cx, cy), target, 19)
            pg.draw.line(screen, core, (cx, cy), target, 7)
    pg.draw.circle(screen, outer, (cx, cy), 14)
    pg.draw.polygon(screen, core, [(cx, cy - 13), (cx + 11, cy), (cx, cy + 13), (cx - 11, cy)])
    pg.draw.circle(screen, (255, 246, 216), (cx, cy), 4)
    for i in range(3):
        angle = (x * 7 + y * 5 + i * 2.094)
        d = 13 + round((1 - strength) * 5)
        pg.draw.circle(screen, AMBER, (round(cx + d * math.cos(angle)), round(cy + d * math.sin(angle))), 1)
