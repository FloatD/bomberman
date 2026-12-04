import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Game, RESET_WEIGHTS
from crate_drop_rules import CONFIG_PATH


class DebugSetupTests(unittest.TestCase):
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

    def test_edit_weights_and_apply_to_the_next_round_only_in_debug(self):
        g = self.game
        original = CONFIG_PATH.read_bytes()
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.assertEqual(g.state, "setup")
        self.assertFalse(g.debug)
        self.key(pg.K_F1)
        for _ in g.setup_rows():
            self.key(pg.K_DOWN)
        self.key(pg.K_RIGHT)
        self.assertEqual(g.debug_weights["B"], 11)
        self.key(pg.K_F1)
        self.assertLess(g.setup_focus, len(g.setup_rows()))
        self.key(pg.K_RETURN)
        self.assertEqual(dict(g.arena.drop_rules.weights)["B"], 10)

        self.key(pg.K_p)
        self.key(pg.K_m)
        self.key(pg.K_RETURN)
        self.key(pg.K_F1)
        self.key(pg.K_RETURN)
        self.assertEqual(dict(g.arena.drop_rules.weights)["B"], 11)
        self.assertEqual(g.arena.drop_rules.chance_percent, 90)
        self.assertEqual(CONFIG_PATH.read_bytes(), original)

    def test_mouse_decrement_clamps_at_zero_and_reset_restores_json_defaults(self):
        g = self.game
        self.key(pg.K_F1)  # Can turn debug on in the lobby, too.
        self.key(pg.K_RETURN)
        rect = g.debug_weight_rect(3)
        for _ in range(5):
            self.send(pg.MOUSEBUTTONDOWN, button=1, pos=(rect.right - 102, rect.centery))
        self.assertEqual(g.debug_weights["L"], 0)
        self.send(pg.MOUSEBUTTONDOWN, button=1, pos=(rect.right - 18, rect.centery))
        self.assertEqual(g.debug_weights["L"], 1)
        self.send(pg.MOUSEBUTTONDOWN, button=1, pos=RESET_WEIGHTS.center)
        self.assertEqual(g.debug_weights, dict(g.drop_rules.weights))

    def test_controller_opens_and_edits_weights_and_respects_disabled_items(self):
        g = self.game
        g.pads.slots[0] = {"id": 31, "pad": object()}
        direction = [(0, 0)] * 4
        with patch.object(g.pads, "direction", side_effect=lambda i: direction[i]):
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_START)
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_X)
            self.assertTrue(g.debug)
            for _ in range(len(g.setup_rows()) + 3):
                direction[0] = (0, 1)
                g.events()
                direction[0] = (0, 0)
                g.events()
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_A)
            self.assertEqual(g.debug_weights["L"], 5)
            g.weapons = False
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_START)
            self.assertEqual(g.state, "play")
            self.assertNotIn("L", dict(g.arena.drop_rules.weights))
