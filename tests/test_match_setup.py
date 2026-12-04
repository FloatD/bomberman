import os
import unittest
from unittest.mock import patch

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame as pg

from blast_arena import Arena, Game, SETUP_BUTTON, START_BUTTON


class MatchSetupTests(unittest.TestCase):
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

    def test_keyboard_lobby_setup_round_and_rematch(self):
        g = self.game
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.assertEqual(g.state, "setup")
        self.key(pg.K_RIGHT)
        self.key(pg.K_DOWN)
        self.key(pg.K_SPACE)
        self.key(pg.K_DOWN)
        self.key(pg.K_LEFT)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.state, "players")
        self.assertEqual(g.claims, ["keyboard", None, None, None])

        self.key(pg.K_RETURN)
        self.key(pg.K_RETURN)
        self.assertEqual(g.state, "play")
        self.assertTrue(g.arena.players[0].human)
        self.assertTrue(all((x, 3) not in g.arena.walls for x in range(1, 16)))
        self.assertEqual(g.arena.enabled_specials, "")
        g.update(1 / 60)
        g.arena.finished = True
        old_arena = g.arena
        self.key(pg.K_RETURN)
        self.assertIsNot(old_arena, g.arena)
        self.assertEqual(g.arena.enabled_specials, "")

    def test_standard_controller_does_not_double_handle_raw_events(self):
        g = self.game
        g.pads.slots[2] = {"id": 31, "pad": object()}
        directions = [(0, 0)] * 4
        with patch.object(g.pads, "direction", side_effect=lambda i: directions[i]):
            self.send(pg.JOYBUTTONDOWN, instance_id=31, button=0)
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_A)
            self.assertEqual(g.claims, [2, None, None, None])
            self.send(pg.JOYBUTTONDOWN, instance_id=31, button=7)
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_START)
            self.assertEqual(g.state, "setup")
            directions[2] = (0, 1)
            g.events()
            g.events()  # holding does not keep moving focus
            self.assertEqual(g.setup_focus, 1)
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_A)
            self.assertFalse(g.weapons)
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_B)
            self.assertEqual(g.state, "players")
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_START)
            self.send(pg.CONTROLLERBUTTONDOWN, instance_id=31, button=pg.CONTROLLER_BUTTON_START)
            self.assertEqual(g.state, "play")
            self.assertEqual(g.arena.enabled_specials, "T")

    def test_mouse_rules_and_raw_controller_disconnect(self):
        g = self.game
        self.send(pg.MOUSEBUTTONDOWN, button=1, pos=SETUP_BUTTON.center)
        self.send(pg.MOUSEBUTTONDOWN, button=1, pos=g.setup_row_rect(2).center)
        self.assertFalse(g.slow_bombs)
        self.send(pg.MOUSEBUTTONDOWN, button=1, pos=START_BUTTON.center)
        with patch.object(g.arena.rng, "random", return_value=0.01), \
             patch.object(g.arena.rng, "choice", return_value="T"):
            cell = next(iter(g.arena.crates))
            g.arena.destroy_crate(cell)
            self.assertNotIn(cell, g.arena.items)
        g.go_to_lobby()
        g.pads.slots[0] = {"id": 4, "pad": None}
        with patch.object(g.pads, "direction", return_value=(0, 0)):
            self.send(pg.JOYBUTTONDOWN, instance_id=4, button=0)
            self.assertEqual(g.claims[0], 0)
            self.send(pg.JOYBUTTONDOWN, instance_id=4, button=7)
            self.assertEqual(g.state, "setup")
            self.send(pg.JOYDEVICEREMOVED, instance_id=4)
            self.assertEqual(g.state, "players")
            self.assertTrue(all(device is None for device in g.claims))
            self.assertIn("disconnected", g.notice)

    def test_rules_gate_only_the_selected_drops(self):
        for weapons in (True, False):
            for slow_bombs in (True, False):
                arena = Arena(weapons=weapons, slow_bombs=slow_bombs, seed=3)
                for kind, allowed in (("L", weapons), ("R", weapons), ("T", slow_bombs)):
                    with patch.object(arena.rng, "random", return_value=0.01), \
                         patch.object(arena.rng, "choice", return_value=kind):
                        cell = next(iter(arena.crates))
                        arena.destroy_crate(cell)
                        self.assertEqual(arena.items.get(cell), kind if allowed else None)
                for roll, kind in ((0.09, "B"), (0.35, "F"), (0.54, "S"), (0.8, None)):
                    with patch.object(arena.rng, "random", return_value=roll):
                        cell = next(iter(arena.crates))
                        arena.destroy_crate(cell)
                        self.assertEqual(arena.items.get(cell), kind)
