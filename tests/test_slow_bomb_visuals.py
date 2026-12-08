import os
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

import arena_art as art
from blast_arena import Arena, Bomb, COLORS, Game, OX, OY, TILE


class SlowBombVisualTests(unittest.TestCase):
    def test_fade_starts_at_five_seconds_and_stops_at_faint_opacity(self):
        self.assertEqual(art.slow_bomb_opacity(4.99), 255)
        self.assertEqual(art.slow_bomb_opacity(5), 255)
        self.assertLess(art.slow_bomb_opacity(5.2), 255)
        self.assertGreater(art.slow_bomb_opacity(5.2), 64)
        self.assertEqual(art.slow_bomb_opacity(5.5), 64)

    def test_planted_ice_bomb_has_a_snowflake_and_no_owner_color(self):
        surface = pg.Surface((48, 48), pg.SRCALPHA)
        center = (24, 24)
        pixels = []
        for color in COLORS:
            surface.fill((0, 0, 0, 0))
            art.bomb(surface, center, color, 2.5, True)
            self.assertEqual(surface.get_at((0, 0)).a, 0)
            self.assertGreater(surface.get_at((24, 26)).g, 205)
            pixels.append(pg.image.tobytes(surface, "RGBA"))
        self.assertTrue(all(sprite == pixels[0] for sprite in pixels))

    def test_snowflake_badge_is_used_for_drops_legend_and_held_ability(self):
        game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()
        for key in (pg.K_SPACE, pg.K_RETURN, pg.K_RETURN):
            pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
            game.events()
        self.assertEqual(game.state, "play")
        arena = game.arena
        arena.crates.discard((3, 1))
        arena.items[(3, 1)] = "T"
        arena.players[0].ability, arena.players[0].charges = "slow bomb", 2
        game.draw()
        for center in ((OX + 3*TILE + TILE//2, OY + TILE + TILE//2),
                       (795, 726), (797, 209)):
            with self.subTest(center=center):
                pixel = game.canvas.get_at(center)
                self.assertGreater(pixel.g, 205)
                self.assertGreater(pixel.b, 205)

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
