from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pygame as pg

from arena_settings import AudioOptions
from blast_arena import AUDIO_BUTTON, COLS, Game


class AudioSettingsFlowTests(unittest.TestCase):
    def setUp(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.settings = Path(directory) / "audio.json"
        self.enterContext(patch.dict("os.environ", {"BLAST_ARENA_SETTINGS": str(self.settings),
                                                   "SDL_VIDEODRIVER": "dummy",
                                                   "SDL_AUDIODRIVER": "dummy"}))
        self.game = Game()
        self.addCleanup(pg.quit)
        pg.event.clear()

    def frame(self):
        self.game.events()
        self.game.update(1 / 60)
        self.game.draw()

    def key(self, key):
        pg.event.post(pg.event.Event(pg.KEYDOWN, key=key))
        self.frame()

    def click(self, point):
        viewport = self.game.viewport()
        canvas = self.game.canvas
        x = round(viewport.x + point[0] * viewport.width / canvas.get_width())
        y = round(viewport.y + point[1] * viewport.height / canvas.get_height())
        pg.event.post(pg.event.Event(pg.MOUSEBUTTONDOWN, button=1, pos=(x, y)))
        self.frame()

    def test_keyboard_settings_open_save_and_return_to_match_setup(self):
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.assertEqual(self.game.state, "setup")
        self.key(pg.K_F2)
        self.assertEqual(self.game.state, "audio")
        self.key(pg.K_RETURN)
        self.key(pg.K_DOWN)
        self.key(pg.K_LEFT)
        self.key(pg.K_DOWN)
        self.key(pg.K_RIGHT)
        self.assertEqual(AudioOptions.load(), AudioOptions(False, 30, 70))
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.game.state, "setup")
        self.assertEqual(self.game.claims[0], "keyboard")
        self.assertFalse(pg.mixer.music.get_busy())

    def test_mouse_settings_in_paused_game_keep_match_intact(self):
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.game.map_type = "portal"
        self.key(pg.K_RETURN)
        arena = self.game.arena
        self.key(pg.K_p)
        self.assertEqual(self.game.state, "pause")
        self.assertEqual(self.game.audio_scene, "pause")
        self.click(AUDIO_BUTTON.center)
        self.assertEqual(self.game.state, "audio")
        self.click(self.game.audio_adjust_rect(2, -1).center)
        self.assertEqual(AudioOptions.load().sfx_volume, 60)
        self.assertIs(self.game.arena, arena)
        self.assertEqual(self.game.audio_scene, "pause")
        self.key(pg.K_F2)
        self.assertEqual(self.game.state, "pause")
        self.key(pg.K_p)
        self.assertEqual(self.game.state, "play")
        self.assertEqual(self.game.audio_scene, "versus")
        self.assertIs(self.game.arena, arena)

    def test_standard_controller_y_opens_settings_once_and_b_returns(self):
        game = self.game
        game.pads.slots[2] = {"id": 31, "pad": object()}
        with patch.object(game.pads, "direction", return_value=(0, 0)):
            pg.event.post(pg.event.Event(pg.JOYBUTTONDOWN, instance_id=31, button=3))
            pg.event.post(pg.event.Event(pg.CONTROLLERBUTTONDOWN, instance_id=31,
                                         button=pg.CONTROLLER_BUTTON_Y))
            self.frame()
            self.assertEqual(game.state, "audio")
            pg.event.post(pg.event.Event(pg.CONTROLLERBUTTONDOWN, instance_id=31,
                                         button=pg.CONTROLLER_BUTTON_B))
            self.frame()
            self.assertEqual(game.state, "players")
        self.assertEqual(game.claims, [None] * 4)

    def test_portal_dispatches_sound_at_destination_and_bombs_sound(self):
        self.key(pg.K_SPACE)
        self.key(pg.K_RETURN)
        self.game.map_type = "portal"
        self.key(pg.K_RETURN)
        arena = self.game.arena
        hearing = []
        arena.sound = lambda name, pan: hearing.append((name, pan))
        player = arena.players[0]
        cell = (3, 1)
        destination = arena.portals[cell]
        player.x, player.y = map(float, cell)
        player.move_target = None
        for _ in range(32):
            self.game.update(1 / 60)
        self.assertEqual(player.pos, destination)
        self.assertIn(("portal", 2 * destination[0] / (COLS - 1) - 1), hearing)
        self.key(pg.K_SPACE)
        bomb = next(b for b in arena.bombs if b.owner == player.number)
        bomb.fuse = 0
        self.frame()
        self.assertIn("plant", [name for name, _ in hearing])
        self.assertIn("blast", [name for name, _ in hearing])


if __name__ == "__main__":
    unittest.main()
