"""Original, dependency-free (beyond pygame) arcade artwork for Blast Arena."""
import math
from functools import lru_cache

import pygame as pg

INK = (7, 12, 21)
AMBER = (255, 188, 87)
ICE = (109, 222, 251)
PORTAL_COLORS = ((66, 236, 177), (200, 125, 255))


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


@lru_cache(maxsize=32)
def portal_pad(size, pair, phase):
    """Draw a floor ring with matching color and one or two bright pips."""
    w = size * 3
    c = w // 2
    surf = pg.Surface((w, w), pg.SRCALPHA)
    color = PORTAL_COLORS[pair - 1]
    light = mix(color, (246, 255, 255), .55)
    dark = mix(color, INK, .74)
    pulse = (1 + math.sin(phase * math.tau / 12)) / 2
    # Keep it visibly set into the floor, rather than looking like a pickup.
    pg.draw.rect(surf, INK, (8, 8, w - 16, w - 16), border_radius=18)
    pg.draw.rect(surf, dark, (10, 10, w - 20, w - 20), 4, border_radius=16)
    pg.draw.circle(surf, dark, (c, c), 45)
    pg.draw.circle(surf, mix(dark, color, .30 + pulse * .16), (c, c), 38, 5)
    pg.draw.circle(surf, color, (c, c), 46, 7)
    arc = pg.Rect(c - 46, c - 46, 92, 92)
    angle = phase * math.tau / 12
    for offset in (0, math.pi):
        pg.draw.arc(surf, light, arc, angle + offset, angle + offset + .65, 8)
    for dx in ((0,) if pair == 1 else (-10, 10)):
        pg.draw.circle(surf, light, (c + dx, c), 5)
    return pg.transform.smoothscale(surf, (size, size))


def portal_flash(screen, center, pair, remaining):
    """A brief ripple at both endpoints makes a jump easy to follow."""
    pulse = pg.Surface((68, 68), pg.SRCALPHA)
    color = PORTAL_COLORS[pair - 1]
    pg.draw.circle(pulse, (*color, round(220 * remaining)), (34, 34),
                   round(20 + (1 - remaining) * 12), 3)
    screen.blit(pulse, pulse.get_rect(center=center))


@lru_cache(maxsize=128)
def pilot(color, facing, frame, scale):
    """Draw a smooth vector-style helmet; face and footwear move independently."""
    p = pg.Surface((120, 120), pg.SRCALPHA)
    dark = mix(color, INK, .63)
    edge = mix(color, INK, .25)
    shine = mix(color, (245, 253, 255), .66)
    dx, dy = facing
    pg.draw.ellipse(p, (5, 11, 23, 140), (14, 96, 92, 17))

    for x, lift in ((29, frame * 6), (64, 6 - frame * 6)):
        r = (x, 84 - lift, 28, 22)
        pg.draw.rect(p, INK, r, border_radius=10)
        pg.draw.rect(p, dark, (x + 3, 86 - lift, 22, 14), border_radius=6)
        pg.draw.line(p, edge, (x + 7, 95 - lift), (x + 19, 95 - lift), 3)
    pg.draw.rect(p, INK, (27, 52, 66, 45), border_radius=20)
    pg.draw.rect(p, dark, (32, 57, 56, 35), border_radius=17)
    pg.draw.rect(p, edge, (42, 72, 36, 16), border_radius=6)
    pg.draw.rect(p, shine, (55, 76, 11, 5), border_radius=2)

    for x in (20, 85):
        pg.draw.rect(p, INK, (x, 36, 15, 23), border_radius=7)
        pg.draw.rect(p, dark, (x + 2, 39, 11, 16), border_radius=5)
    pg.draw.rect(p, INK, (24, 11, 72, 62), border_radius=28)
    pg.draw.rect(p, edge, (28, 15, 64, 54), border_radius=26)
    pg.draw.rect(p, color, (30, 17, 60, 42), border_radius=21)
    pg.draw.arc(p, shine, (35, 20, 50, 37), .42, 2.7, 3)

    if dy < 0:
        pg.draw.rect(p, INK, (44, 37, 32, 22), border_radius=7)
        pg.draw.rect(p, dark, (47, 40, 26, 16), border_radius=5)
        for y in (45, 50):
            pg.draw.line(p, shine, (52, y), (68, y), 2)
    else:
        vx = 37 + dx * 8
        pg.draw.rect(p, INK, (vx, 36, 46, 22), border_radius=11)
        pg.draw.rect(p, (24, 45, 65), (vx + 3, 39, 40, 16), border_radius=8)
        pg.draw.aaline(p, (72, 110, 142), (vx + 9, 41), (vx + 37, 41))
        eye = vx + 20 + dx * 5
        pg.draw.rect(p, shine, (eye - 7, 46, 15, 4), border_radius=2)
    return pg.transform.smoothscale(p, (24 * scale, 24 * scale))


def slow_bomb_opacity(age):
    """Keep traps bright for five seconds, then fade to a faint marker."""
    fade = max(0.0, min(1.0, (age - 5.0) / 0.35))
    return round(255 + (64 - 255) * fade)


def draw_snowflake(canvas, center, radius):
    """The same bold glyph for the planted trap, drop badge, and HUD."""
    x, y = center
    frost = (222, 251, 255)
    width = max(4, round(radius * 0.2))
    for arm in range(6):
        angle = arm * math.tau / 6 - math.pi / 2
        dx, dy = math.cos(angle), math.sin(angle)
        tip = (round(x + radius * dx), round(y + radius * dy))
        pg.draw.line(canvas, frost, center, tip, width)
        fork_x, fork_y = x + radius * 0.64 * dx, y + radius * 0.64 * dy
        for sign in (-1, 1):
            turn = angle + sign * math.pi / 3
            end = (round(fork_x + radius * 0.3 * math.cos(turn)),
                   round(fork_y + radius * 0.3 * math.sin(turn)))
            pg.draw.line(canvas, frost, (round(fork_x), round(fork_y)), end, width)


@lru_cache(maxsize=1)
def slow_bomb_sprite():
    sprite = pg.Surface((96, 96), pg.SRCALPHA)
    center = (48, 53)
    # A short icy fuse distinguishes the planted bomb from the round pickup badge.
    pg.draw.lines(sprite, ICE, False, [(54, 25), (59, 16), (66, 12)], 5)
    pg.draw.circle(sprite, INK, center, 34)
    pg.draw.circle(sprite, ICE, center, 30)
    pg.draw.circle(sprite, (30, 96, 126), center, 26)
    draw_snowflake(sprite, center, 20)
    return pg.transform.smoothscale(sprite, (42, 42))


def bomb(screen, center, color, fuse, slow, *, slow_age=0.0):
    if slow:
        sprite = slow_bomb_sprite()
        alpha = slow_bomb_opacity(slow_age)
        if alpha < 255:
            sprite = sprite.copy()
            sprite.set_alpha(alpha)
        screen.blit(sprite, sprite.get_rect(center=center))
        return

    x, y = center
    radius = 13 + round(2 * math.sin(fuse * 18))
    pg.draw.ellipse(screen, INK, (x - 16, y + 9, 32, 9))
    pg.draw.circle(screen, INK, center, radius + 3)
    pg.draw.circle(screen, color, center, radius + 1)
    pg.draw.circle(screen, (35, 44, 62), center, radius - 1)
    pg.draw.line(screen, (143, 180, 203), (x - 6, y - 5), (x - 2, y - 7), 2)
    pg.draw.lines(screen, AMBER, False, [(x + 4, y - 10), (x + 6, y - 16), (x + 10, y - 18)], 2)
    pg.draw.circle(screen, AMBER, (x + 10, y - 18), 3 + int(fuse * 14) % 2)
    pg.draw.circle(screen, (255, 247, 207), (x + 10, y - 18), 1)


@lru_cache(maxsize=24)
def blast_core(strength):
    """Antialiased disc, used only at an actual planted bomb's origin."""
    layer = pg.Surface((156, 156), pg.SRCALPHA)
    pg.draw.circle(layer, mix((188, 60, 25), (255, 119, 49), strength), (78, 78), 69)
    pg.draw.circle(layer, mix((244, 115, 48), AMBER, strength), (78, 78), 52)
    pg.draw.circle(layer, mix(AMBER, (255, 247, 215), strength), (78, 78), 34)
    return pg.transform.smoothscale(layer, (39, 39))


def draw_blasts(screen, visuals, offset, size):
    """Draw straight rays with rounded tips and no per-tile nodes."""
    arms = []
    cores = []
    for (x, y), cells, t, planted in visuals:
        cx = offset[0] + x * size + size // 2
        cy = offset[1] + y * size + size // 2
        strength = max(0.0, min(1.0, t * 5))
        outer = mix((140, 50, 39), (255, 111, 48), strength)
        inner = mix(AMBER, (255, 248, 208), strength)
        endpoints = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = 0
            while (x + dx * (n + 1), y + dy * (n + 1)) in cells:
                n += 1
            if n:
                distance = n * size + size // 2 - 3
                endpoints.append((cx + dx * distance, cy + dy * distance))
        if not endpoints and not planted:
            endpoints = [(cx - 9, cy), (cx + 9, cy)]
        half_width = 6 + round(3 * strength)
        for ex, ey in endpoints:
            if cx == ex:
                rect = pg.Rect(cx - half_width, min(cy, ey), 2 * half_width + 1, abs(ey - cy) + 1)
                core = rect.inflate(-2 * (half_width - 2), 0)
            else:
                rect = pg.Rect(min(cx, ex), cy - half_width, abs(ex - cx) + 1, 2 * half_width + 1)
                core = rect.inflate(0, -2 * (half_width - 2))
            # Round only the far end so the arm doesn't bulge at tile boundaries.
            if cx == ex:
                corners = ("top_left", "top_right") if ey < cy else ("bottom_left", "bottom_right")
                core.height -= 3
                if ey < cy:
                    core.y += 3
            else:
                corners = ("top_left", "bottom_left") if ex < cx else ("top_right", "bottom_right")
                core.width -= 3
                if ex < cx:
                    core.x += 3
            outer_cap = {f"border_{corner}_radius": half_width for corner in corners}
            inner_cap = {f"border_{corner}_radius": 2 for corner in corners}
            arms.append((outer, inner, rect, core, outer_cap, inner_cap))
        if planted:
            cores.append(((cx, cy), round(strength * 16) / 16))
    for outer, _, rect, _, cap, _ in arms:
        pg.draw.rect(screen, outer, rect, **cap)
    for _, inner, _, core, _, cap in arms:
        pg.draw.rect(screen, inner, core, **cap)
    for center, strength in cores:
        sprite = blast_core(strength)
        screen.blit(sprite, sprite.get_rect(center=center))



PICKUP_COLORS = {
    "B": (107, 222, 251),
    "F": (255, 139, 102),
    "S": (255, 210, 110),
    "L": (211, 160, 255),
    "R": (159, 231, 122),
    "T": ICE,
    "P": (106, 236, 177),
    "U": (255, 192, 106),
}


@lru_cache(maxsize=32)
def pickup_icon(kind, size):
    """Render a round pickup badge with a scale-independent illustrated symbol."""
    art = pg.Surface((96, 96), pg.SRCALPHA)
    accent = PICKUP_COLORS[kind]
    white = (245, 249, 253)
    glass = mix(accent, INK, .79)
    pg.draw.circle(art, (3, 10, 19, 170), (48, 50), 43)
    pg.draw.circle(art, glass, (48, 47), 41)
    pg.draw.circle(art, mix(accent, INK, .43), (48, 47), 41, 5)
    pg.draw.arc(art, accent, (8, 7, 81, 81), .18, 3.05, 2)

    if kind == "T":
        draw_snowflake(art, (48, 47), 27)
    elif kind == "B":
        pg.draw.rect(art, accent, (42, 27, 16, 10), border_radius=3)
        pg.draw.aalines(art, AMBER, False, [(49, 30), (52, 22), (62, 18)])
        pg.draw.circle(art, AMBER, (63, 18), 4)
        pg.draw.circle(art, accent, (46, 52), 22)
        pg.draw.circle(art, mix(accent, INK, .81), (46, 52), 18)
        pg.draw.arc(art, accent, (32, 38, 22, 21), 1.65, 3.06, 3)
        pg.draw.circle(art, (12, 31, 45), (67, 65), 12)
        pg.draw.line(art, white, (61, 65), (73, 65), 3)
        pg.draw.line(art, white, (67, 59), (67, 71), 3)
    elif kind == "F":
        sticks = pg.Surface((50, 56), pg.SRCALPHA)
        for x in (4, 17, 30):
            pg.draw.rect(sticks, (169, 50, 62), (x, 7, 15, 44), border_radius=6)
            pg.draw.rect(sticks, accent, (x + 2, 8, 8, 40), border_radius=4)
        pg.draw.rect(sticks, (59, 31, 47), (3, 24, 44, 13), border_radius=3)
        pg.draw.line(sticks, (251, 168, 130), (6, 27), (42, 27), 2)
        sticks = pg.transform.rotate(sticks, -28)
        art.blit(sticks, sticks.get_rect(center=(46, 52)))
        pg.draw.lines(art, AMBER, False, [(57, 34), (57, 26), (67, 19)], 3)
        pg.draw.circle(art, white, (68, 18), 3)
    elif kind == "S":
        shoe = [(25, 55), (27, 35), (40, 35), (49, 50), (63, 50), (72, 57),
                (73, 65), (22, 65), (22, 60)]
        pg.draw.polygon(art, accent, shoe)
        pg.draw.line(art, (130, 77, 42), (28, 59), (65, 59), 4)
        pg.draw.rect(art, white, (22, 63, 52, 7), border_radius=3)
        for x, y in ((43, 46), (48, 50), (54, 53)):
            pg.draw.line(art, white, (x - 4, y + 1), (x + 2, y - 2), 3)
        pg.draw.line(art, white, (18, 46), (26, 46), 3)
        pg.draw.line(art, accent, (15, 53), (23, 53), 3)
    elif kind == "P":
        # A small bomb and bold arrow make the kick distinct from speed boots.
        pg.draw.line(art, accent, (22, 43), (16, 43), 3)
        pg.draw.line(art, accent, (20, 54), (12, 54), 3)
        pg.draw.circle(art, accent, (37, 51), 16)
        pg.draw.circle(art, glass, (37, 51), 12)
        pg.draw.line(art, white, (32, 45), (37, 42), 3)
        pg.draw.lines(art, AMBER, False, [(37, 35), (43, 26), (50, 25)], 3)
        pg.draw.polygon(art, white, [(55, 45), (65, 45), (65, 38), (80, 51),
                                    (65, 64), (65, 57), (55, 57)])
    elif kind == "U":
        # A compact sentry with a central lens and three little pedestals.
        for toe in ((27, 71), (48, 74), (69, 71)):
            pg.draw.line(art, accent, (48, 55), toe, 7)
        pg.draw.rect(art, accent, (29, 29, 38, 34), border_radius=10)
        pg.draw.rect(art, glass, (34, 34, 28, 24), border_radius=8)
        pg.draw.circle(art, white, (48, 45), 7)
        pg.draw.line(art, white, (22, 45), (29, 45), 5)
        pg.draw.line(art, white, (67, 45), (74, 45), 5)
    elif kind == "L":
        pg.draw.polygon(art, (111, 69, 167), [(34, 45), (48, 45), (43, 68), (30, 68)])
        pg.draw.rect(art, accent, (24, 33, 45, 17), border_radius=5)
        pg.draw.rect(art, (142, 78, 195), (28, 40, 39, 9), border_radius=3)
        pg.draw.rect(art, white, (36, 36, 19, 4), border_radius=2)
        pg.draw.rect(art, (229, 198, 255), (66, 35, 7, 13), border_radius=3)
        pg.draw.line(art, accent, (74, 41), (79, 41), 3)
    elif kind == "R":
        launcher = pg.Surface((68, 48), pg.SRCALPHA)
        pg.draw.polygon(launcher, (74, 125, 67), [(19, 23), (38, 23), (34, 35), (20, 35)])
        pg.draw.rect(launcher, accent, (7, 12, 52, 18), border_radius=6)
        pg.draw.rect(launcher, (82, 147, 78), (11, 23, 44, 7), border_radius=3)
        pg.draw.rect(launcher, (203, 249, 156), (20, 15, 22, 4), border_radius=2)
        pg.draw.rect(launcher, (37, 61, 47), (49, 11, 9, 20), border_radius=4)
        pg.draw.rect(launcher, accent, (56, 13, 5, 16), border_radius=2)
        pg.draw.line(launcher, white, (17, 13), (17, 27), 2)
        launcher = pg.transform.rotate(launcher, 22)
        art.blit(launcher, launcher.get_rect(center=(48, 51)))
    return pg.transform.smoothscale(art, (size, size))
