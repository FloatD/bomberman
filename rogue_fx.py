"""Small, camera-relative sparkle, shockwave and warning effects for Depth Run."""
from collections import deque
from dataclasses import dataclass
import math
import random

import pygame as pg

MAX_PARTICLES = 156
MAX_PULSES = 22

# Tint, duration, spark count, maximum spark velocity (tiles per second).
_STYLES = {
    "blast": ((255, 139, 86), .44, 16, 5.3),
    "pickup": ((121, 253, 210), .44, 11, 3.2),
    "fizzle": ((175, 198, 221), .41, 7, 1.8),
    "charge": ((255, 177, 108), .61, 8, 2.4),
    "super": ((255, 113, 165), .67, 25, 6.9),
    "hit": ((255, 220, 163), .22, 6, 3.0),
    "sentry": ((255, 218, 136), .20, 5, 3.9),
}


@dataclass(slots=True)
class _Pulse:
    kind: str
    x: float
    y: float
    color: tuple
    life: float
    power: float
    age: float = 0


@dataclass(slots=True)
class _Spark:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    color: tuple
    style: str
    size: float
    age: float = 0


def _mix(a, b, weight):
    return tuple(round(left * (1 - weight) + right * weight) for left, right in zip(a, b))


class RogueFX:
    """Pure presentation. Positions and directions use world tile units.

    Use a separate seed or the default generator; particles never change gameplay
    RNG. Set a custom duration when a charge should match a specific telegraph.
    """
    def __init__(self, seed=None):
        self.pulses = deque(maxlen=MAX_PULSES)
        self.particles = deque(maxlen=MAX_PARTICLES)
        self._random = random.Random(seed)
        self._layer = None

    def clear(self):
        self.pulses.clear()
        self.particles.clear()

    def emit(self, kind, cell, color=None, direction=(0, 0), power=1, *, duration=None):
        style = _STYLES.get(kind)
        if style is None:
            return
        tint, life, count, speed = style
        if color is not None:
            tint = tuple(color)[:3]
        if duration is not None:
            life = max(.08, min(2.4, duration))
        x, y = cell
        power = min(7, max(1, power))
        self.pulses.append(_Pulse(kind, x, y, tint, life, power))
        rng = self._random
        dx, dy = direction or (0, 0)
        aimed = dx != 0 or dy != 0
        heading = math.atan2(dy, dx)
        n = count + min(6, round(power)) if kind == "blast" else count
        span = 1.05 if kind in ("hit", "sentry") else 1.55
        for i in range(n):
            angle = heading + rng.uniform(-span, span) if aimed else math.tau * (i + rng.random()) / n
            ux, uy = math.cos(angle), math.sin(angle)
            v = speed * rng.uniform(.43, 1)
            px, py = x, y
            if kind == "charge":
                # Inward motes end near the warning center instead of dispersing.
                radius = rng.uniform(.50, 1.2) + power * .045
                px, py = x + radius * ux, y + radius * uy
                hx, hy = -ux * radius / life, -uy * radius / life
                lifetime = life
            elif kind in ("pickup", "fizzle"):
                hx, hy = ux * v * .56, -v * (.36 + .17 * rng.random())
                lifetime = life * rng.uniform(.62, 1)
            else:
                hx, hy = ux * v, uy * v
                lifetime = life * rng.uniform(.34, 1)
            base = _mix(tint, (255, 250, 229), rng.uniform(.12, .68))
            self.particles.append(_Spark(px, py, hx, hy, lifetime, base, kind, rng.uniform(.030, .082)))

    def update(self, dt):
        dt = max(0, dt)
        for group in (self.particles, self.pulses):
            for effect in group:
                effect.age += dt
            if any(effect.age >= effect.life for effect in group):
                alive = [effect for effect in group if effect.age < effect.life]
                group.clear()
                group.extend(alive)

    def draw(self, surface, ox, oy, tile):
        """Draw within the destination surface's current clip without changing it."""
        if not (self.particles or self.pulses):
            return
        # A reusable alpha layer leaves the actual pixels/viewport state untouched.
        if self._layer is None or self._layer.get_size() != surface.get_size():
            self._layer = pg.Surface(surface.get_size(), pg.SRCALPHA)
        layer = self._layer
        clip = surface.get_clip()
        layer.set_clip(clip)
        layer.fill((0, 0, 0, 0), clip)

        for pulse in self.pulses:
            x = round(ox + (pulse.x + .5) * tile)
            y = round(oy + (pulse.y + .5) * tile)
            if clip.inflate(tile * 5, tile * 5).collidepoint(x, y):
                self._draw_pulse(layer, (x, y), pulse, tile)

        for spark in self.particles:
            k = 1 - spark.age / spark.life
            t = spark.age
            if spark.style != "charge":
                t = t * (1 - .39 * t / spark.life)  # quick start, gentle drift
            x = ox + (spark.x + spark.vx * t + .5) * tile
            y = oy + (spark.y + spark.vy * t + .5) * tile
            if spark.style in ("blast", "super", "hit"):
                y += .72 * t * t * tile
            if not clip.inflate(12, 12).collidepoint(x, y):
                continue
            size = max(1, round(tile * spark.size * (.42 + .58 * k)))
            ink = (*spark.color, round(229 * k))
            center = round(x), round(y)
            if spark.style in ("blast", "super", "sentry", "hit"):
                trail = .034 + .027 * k
                tail = round(x - spark.vx * tile * trail), round(y - spark.vy * tile * trail)
                pg.draw.line(layer, (*spark.color, round(125 * k)), tail, center, size)
            pg.draw.circle(layer, ink, center, size)

        surface.blit(layer, clip.topleft, clip)

    @staticmethod
    def _draw_pulse(layer, center, pulse, tile):
        t = pulse.age / pulse.life
        remaining = 1 - t
        ease = 1 - remaining * remaining
        color = pulse.color
        x, y = center
        kind = pulse.kind

        def ring(r, alpha, width=2, tint=color):
            pg.draw.circle(layer, (*tint, max(0, min(255, round(alpha)))), center,
                           max(1, round(r * tile)), width=width)

        if kind == "charge":
            size = (.61 + pulse.power * .08) * (1.55 - ease)
            spin = t * math.tau * .95
            radius = max(2, round(size * tile))
            box = pg.Rect(x - radius, y - radius, 2 * radius, 2 * radius)
            opacity = round(96 + 117 * math.sin(t * math.pi) ** .42)
            for a in range(3):
                start = spin + a * math.tau / 3
                pg.draw.arc(layer, (*color, opacity), box, start, start + 1.24, 2)
            ring(.30 + .16 * (1 - t), 99 * remaining, width=1)
            return

        if kind in ("blast", "super"):
            super_ = kind == "super"
            radius = (.17 + ease * (.77 + pulse.power * .067)) * (1.38 if super_ else 1)
            floor = (1 - min(1.0, t * 1.8)) ** 2
            # Layered translucent rounds form a local bloom, not a screen flash.
            for scale, alpha in ((1.24, 16), (.99, 28), (.76, 51), (.51, 82)):
                ring(radius * scale, alpha * floor, width=0)
            ring(radius, (192 if super_ else 174) * remaining ** 1.5, width=3 if super_ else 2)
            ring(radius * .77, 146 * remaining ** 2, width=1, tint=(255, 241, 223))
            if super_:
                ring(radius * 1.20, 112 * remaining, width=1)
            return

        if kind == "pickup":
            ring(.18 + .44 * ease, 179 * remaining)
            arm = max(1, round(tile * .25 * math.sin(min(1.0, t * 2.1) * math.pi)))
            pg.draw.polygon(layer, (252, 255, 241, round(224 * remaining)),
                            [(x + dx, y + dy) for dx, dy in
                             ((0, -arm), (2, -2), (arm, 0), (2, 2), (0, arm),
                              (-2, 2), (-arm, 0), (-2, -2))])
        elif kind == "fizzle":
            ring(.12 + .25 * ease, 131 * remaining, width=1)
        else:
            ring(.12 + .36 * ease, 144 * remaining, width=1)
