import os
import unittest
from unittest.mock import patch

import pygame as pg

from arena_audio import Audio, DURATIONS, SCENE_LEVEL, TRACK


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.opened_mixer = pg.mixer.get_init() is None
        with patch.dict(os.environ, {"SDL_AUDIODRIVER": "dummy"}):
            self.audio = Audio()
        self.assertTrue(self.audio.ready)

    def tearDown(self):
        pg.mixer.music.stop()
        pg.mixer.stop()
        if self.opened_mixer:
            pg.mixer.quit()

    def test_music_loops_ducks_and_can_be_muted_without_muting_sfx(self):
        self.assertTrue(TRACK.is_file())
        self.audio.set_scene("rogue")
        self.assertTrue(pg.mixer.music.get_busy())
        self.audio.set_music(True, 0.6)
        self.audio.set_scene("pause")
        self.assertAlmostEqual(pg.mixer.music.get_volume(), 0.6 * SCENE_LEVEL["pause"], delta=0.01)
        self.audio.set_music(False, 0.6)
        self.assertFalse(pg.mixer.music.get_busy())
        self.audio.play("click", pan=-0.7)
        self.assertGreater(pg.mixer.get_busy(), 0)
        self.audio.set_music(True, 0.6)
        self.assertTrue(pg.mixer.music.get_busy())

    def test_every_event_has_a_playable_sound(self):
        self.audio.set_sfx_volume(0.7)
        for name, duration in DURATIONS.items():
            with self.subTest(name=name):
                pg.mixer.stop()
                self.audio.play(name, pan=0.7)
                self.assertGreater(pg.mixer.get_busy(), 0)
                sound = self.audio._sounds[name, 0]
                self.assertAlmostEqual(sound.get_length(), duration, delta=0.01)
                self.assertAlmostEqual(sound.get_volume(), 0.7, delta=0.01)
        pg.mixer.stop()
        self.audio.set_sfx_volume(0)
        self.audio.play("plant")
        self.assertFalse(pg.mixer.get_busy())

    def test_blast_spam_does_not_consume_extra_channels(self):
        with patch("arena_audio.time.monotonic", return_value=100):
            self.audio.play("blast")
            self.audio.play("blast")
        self.assertEqual(len(self.audio._sounds), 1)
        self.assertEqual(self.audio._variant["blast"], 1)


class MissingDeviceTests(unittest.TestCase):
    def test_mixer_failure_is_silent_and_settings_still_apply(self):
        with patch("arena_audio.pg.mixer.get_init", return_value=None), patch(
            "arena_audio.pg.mixer.init", side_effect=pg.error("unavailable")
        ):
            audio = Audio()
            self.assertFalse(audio.ready)
            audio.set_scene("rogue")
            audio.set_music(False, 0.5)
            audio.set_sfx_volume(0.2)
            audio.play("blast")
            self.assertEqual(audio.scene, "rogue")
            self.assertFalse(audio.music_enabled)
            self.assertEqual(audio.sfx_volume, 0.2)


if __name__ == "__main__":
    unittest.main()
