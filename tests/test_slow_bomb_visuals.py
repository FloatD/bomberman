import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

import arena_art as art
from blast_arena import Arena, Bomb, COLORS


class SlowBombVisualTests(unittest.TestCase):
    def test_fade_starts_at_five_seconds_and_stops_at_faint_opacity(self):
        self.assertEqual(art.slow_bomb_opacity(4.99), 255)
        self.assertEqual(art.slow_bomb_opacity(5), 255)
        self.assertLess(art.slow_bomb_opacity(5.2), 255)
        self.assertGreater(art.slow_bomb_opacity(5.2), 64)
        self.assertEqual(art.slow_bomb_opacity(5.5), 64)

    def test_planted_slow_bombs_use_the_transparent_ice_texture(self):
        texture = art.ice_bomb_texture()
        self.assertEqual(texture.get_size(), (42, 42))
        self.assertEqual(texture.get_at((0, 0)).a, 0)
        self.assertEqual(art.slow_bomb_sprite(COLORS[0]).get_at((21, 21)),
                         texture.get_at((21, 21)))
        self.assertEqual(tuple(art.slow_bomb_sprite(COLORS[1]).get_at((30, 33)))[:3],
                         COLORS[1])

    def test_slow_marker_draws_faintly_and_leaves_the_cached_sprite_opaque(self):
        surface = pg.Surface((48, 48))
        center = (24, 24)
        pixels = []
        for age in (0, 6, 0):
            surface.fill((0, 0, 0))
            art.bomb(surface, center, COLORS[0], 2.5, True, slow_age=age)
            pixels.append(surface.get_at(center).g)
        bright, faint, bright_again = pixels
        self.assertGreater(faint, 0)
        self.assertLess(faint, bright)
        self.assertEqual(bright_again, bright)

    def test_slow_bomb_stays_armed_and_applies_slowdown_after_fading(self):
        arena = Arena(humans=4, seed=1)
        p = arena.players[0]
        cell = (int(p.x) + 1, int(p.y))
        arena.walls.discard(cell)
        arena.crates.discard(cell)
        bomb = Bomb(cell, p.number, 1, slow=True)
        arena.bombs.append(bomb)
        for _ in range(360):
            arena.update(1 / 60)
        self.assertIn(bomb, arena.bombs)
        self.assertEqual(art.slow_bomb_opacity(bomb.age), 64)
        for _ in range(30):
            arena.update(1 / 60, {p.number: (1, 0)})
        self.assertNotIn(bomb, arena.bombs)
        self.assertGreater(p.slow_timer, 0)
        self.assertTrue(p.alive)
