"""Smooth vector-style sprites and hazard markings for Depth Run."""
import math
from functools import lru_cache

import pygame as pg

from arena_art import INK, mix

ACCENTS = ((73, 220, 255), (99, 233, 178), (163, 131, 255), (255, 139, 128), (255, 197, 93))
ENEMY_COLORS = {"crawler": (110, 231, 153), "skimmer": (186, 138, 255), "warden": (255, 158, 82)}


@lru_cache(maxsize=24)
def enemy_sprite(kind, facing, frame):
    surface = pg.Surface((120, 120), pg.SRCALPHA)
    color = ENEMY_COLORS[kind]
    dark, light = mix(color, INK, .63), mix(color, (246, 255, 255), .55)
    pg.draw.ellipse(surface, (6, 12, 21, 172), (17, 91, 86, 13))
    bob = (0, 3, 5, 3)[frame]
    if kind == "crawler":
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
    return pg.transform.smoothscale(surface, (49, 49))


def hatch_icon(screen, center, unlocked, final, pulse):
    x, y = center
    color = (119, 239, 177) if unlocked else (226, 146, 98)
    pg.draw.rect(screen, INK, (x-18, y-18, 36, 36), border_radius=8)
    pg.draw.rect(screen, mix(color, INK, .80), (x-15, y-15, 30, 30), border_radius=6)
    outline = mix(color, (250, 255, 255), pulse * .32) if unlocked else mix(color, INK, .30)
    pg.draw.rect(screen, outline, (x-15, y-15, 30, 30), 2, border_radius=6)
    if unlocked:
        if final:
            pg.draw.polygon(screen, outline, [(x-8, y+5), (x+2, y+5), (x+2, y+9),
                                             (x+10, y), (x+2, y-9), (x+2, y-5), (x-8, y-5)])
        else:
            for offset in (-5, 2):
                pg.draw.lines(screen, outline, False,
                              [(x-6, y+offset-3), (x, y+offset+3), (x+6, y+offset-3)], 2)
    else:
        pg.draw.arc(screen, outline, (x-5, y-8, 10, 12), 0, math.pi, 2)
        pg.draw.rect(screen, outline, (x-7, y-2, 14, 10), border_radius=2)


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
    sprite = enemy_sprite(enemy.kind, enemy.facing, frame)
    screen.blit(sprite, sprite.get_rect(center=center))
    x, y = center
    if enemy.hit_flash:
        pg.draw.circle(screen, (248, 247, 235), center, 18, 2)
    if enemy.chill:
        pg.draw.circle(screen, (102, 217, 255), center, 20, 2)
    if enemy.max_hp > 1:
        for hp in range(enemy.max_hp):
            color = ENEMY_COLORS[enemy.kind] if hp < enemy.hp else (62, 52, 53)
            pg.draw.rect(screen, INK, (x-16 + 8*hp, y-21, 8, 6), border_radius=2)
            pg.draw.rect(screen, color, (x-15 + 8*hp, y-20, 6, 4), border_radius=2)
