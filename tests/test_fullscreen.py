import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import FULLSCREEN_BUTTON, HEIGHT, WIDTH, Game


class FullscreenTests(unittest.TestCase):
    def setUp(self):
        self.game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

    def send(self, event_type, **kwargs):
        pg.event.post(pg.event.Event(event_type, **kwargs))
        self.game.events()
        self.game.draw()

    def key(self, key):
        self.send(pg.KEYDOWN, key=key)

    def click(self, point):
        rect = self.game.viewport()
        x, y = point
        screen_pos = (round(rect.x + x * rect.width / WIDTH),
                      round(rect.y + y * rect.height / HEIGHT))
        self.send(pg.MOUSEBUTTONDOWN, button=1, pos=screen_pos)

    def test_lobby_toggle_and_window_size_restore(self):
        g = self.game
        g.screen = pg.display.set_mode((810, 620), pg.RESIZABLE)
        self.click(FULLSCREEN_BUTTON.center)
        self.assertTrue(g.fullscreen)
        self.assertTrue(g.screen.get_flags() & pg.FULLSCREEN)
        self.assertEqual(g.state, "players")
        self.click(FULLSCREEN_BUTTON.center)
        self.assertFalse(g.fullscreen)
        self.assertFalse(g.screen.get_flags() & pg.FULLSCREEN)
        self.assertTrue(g.screen.get_flags() & pg.RESIZABLE)
        self.assertEqual(g.screen.get_size(), (810, 620))

    def test_f11_does_not_restart_or_resume_a_round(self):
        g = self.game
        for key in (pg.K_SPACE, pg.K_RETURN, pg.K_RETURN):
            self.key(key)
        original = g.arena
        original.time = 123
        self.key(pg.K_F11)
        self.assertEqual(g.state, "play")
        self.assertTrue(g.fullscreen)
        self.assertIs(g.arena, original)
        self.key(pg.K_p)
        self.click(FULLSCREEN_BUTTON.center)
        self.assertEqual(g.state, "pause")
        self.assertFalse(g.fullscreen)
        self.assertIs(g.arena, original)
        self.assertEqual(g.arena.time, 123)

    def test_view_toggles_once_with_a_standard_controller(self):
        g = self.game
        g.pads.slots[2] = {"id": 31, "pad": object()}
        self.send(pg.JOYBUTTONDOWN, instance_id=31, button=6)
        self.assertFalse(g.fullscreen)
        self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_BACK)
        self.assertTrue(g.fullscreen)
        self.assertEqual(g.claims, [None] * 4)

    def test_wide_viewport_mouse_hit_test_matches_rendering(self):
        g = self.game
        g.screen = pg.Surface((1920, 1000))
        rect = g.viewport()
        self.assertEqual(rect.height, 1000)
        self.assertGreater(rect.left, 0)
        border_click = pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(10, 10))
        self.assertEqual(g.menu_click(border_click), (-1, -1))
        with patch.object(g, "toggle_fullscreen") as toggle:
            # Use events directly because the display surface is mocked here.
            pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(
                rect.x + FULLSCREEN_BUTTON.centerx * rect.width // WIDTH,
                FULLSCREEN_BUTTON.centery * rect.height // HEIGHT,
            )))
            g.events()
        toggle.assert_called_once_with()

    def test_rejected_display_mode_leaves_current_mode_intact(self):
        g = self.game
        with patch.object(pg.display, "set_mode", side_effect=pg.error("unavailable")):
            self.key(pg.K_F11)
        self.assertFalse(g.fullscreen)
        self.assertEqual(g.screen.get_size(), (WIDTH, HEIGHT))
        self.assertIn("Could not switch", g.notice)


if __name__ == "__main__":
    unittest.main()
