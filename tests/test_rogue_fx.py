import random
import unittest

import pygame as pg

from rogue_fx import MAX_PARTICLES, MAX_PULSES, RogueFX


class RogueFXTests(unittest.TestCase):
    def test_saturated_effects_stay_bounded_and_expire(self):
        fx = RogueFX(seed=19)
        before = random.getstate()
        for i in range(1000):
            fx.emit("super", (10 + i % 3, 5), power=7)
        self.assertEqual(random.getstate(), before)
        self.assertEqual(len(fx.particles), MAX_PARTICLES)
        self.assertEqual(len(fx.pulses), MAX_PULSES)
        fx.update(.17)
        self.assertTrue(fx.particles)
        fx.update(.52)
        self.assertFalse(fx.pulses)
        self.assertFalse(fx.particles)

    def test_drawing_honors_clip_and_moves_with_world_camera(self):
        fx = RogueFX(seed=18)
        fx.emit("charge", (2.4, 3.2), (165, 121, 255), duration=.82)
        fx.update(.21)
        background = (11, 20, 33)
        canvas = pg.Surface((224, 180))
        canvas.fill(background)
        board = pg.Rect(16, 23, 180, 122)
        canvas.set_clip(board)
        fx.draw(canvas, 14, -29, 32)
        self.assertEqual(canvas.get_clip(), board)
        self.assertEqual(canvas.get_at((125, 22))[:3], background)
        self.assertEqual(canvas.get_at((196, 82))[:3], background)
        before = pg.image.tobytes(canvas, "RGB")
        self.assertNotEqual(before, bytes(background) * (canvas.get_width() * canvas.get_height()))
        canvas.fill(background)
        fx.draw(canvas, 14, -20, 32)
        self.assertNotEqual(pg.image.tobytes(canvas, "RGB"), before)
        fx.update(.65)
        canvas.fill(background)
        fx.draw(canvas, 14, -20, 32)
        self.assertEqual(pg.image.tobytes(canvas, "RGB"), bytes(background) * (224 * 180))

    def test_clear_and_optional_color_do_not_leave_pixels(self):
        fx = RogueFX(seed=17)
        for kind in ("blast", "pickup", "fizzle", "charge", "super", "hit", "sentry"):
            fx.emit(kind, (1, 1), pg.Color(255, 195, 91, 80), direction=(1, 0), power=3)
        fx.update(.08)
        screen = pg.Surface((96, 96), pg.SRCALPHA)
        fx.draw(screen, 0, 0, 32)
        self.assertGreater(screen.get_bounding_rect().width, 0)
        fx.clear()
        screen.fill((0, 0, 0, 0))
        fx.draw(screen, 0, 0, 32)
        self.assertEqual(screen.get_bounding_rect().width, 0)


if __name__ == "__main__":
    unittest.main()
