"""Small, optional SDL_mixer soundscape for Blast Arena.

The original Undertow Circuit score streams from an Ogg file; short original
synth effects stay in memory. Rendering and game input work with no device.
"""
from array import array
from io import BytesIO
from math import exp, sin, tau
from pathlib import Path
import random
import sys
import time
import wave

import pygame as pg

TRACK = Path(__file__).resolve().parent / "assets" / "undertow.ogg"
SCENE_LEVEL = {"menu": 0.62, "versus": 0.90, "rogue": 1.0, "pause": 0.30}
RATE = 22050
DURATIONS = {
    "plant": 0.19, "blast": 0.52, "pickup": 0.33, "hurt": 0.27,
    "enemy_down": 0.32, "descend": 0.64, "portal": 0.38, "shoot": 0.21,
    "click": 0.085, "charge": 0.34, "victory": 0.85, "defeat": 0.60,
    "kick": 0.24, "freeze": 0.44,
}
PRIORITY = {"hurt", "pickup", "descend", "victory", "defeat"}
MIN_INTERVAL = {"blast": 0.075, "shoot": 0.085, "hurt": 0.070, "enemy_down": 0.060}


def _unit(value):
    return min(1.0, max(0.0, float(value)))


def _effect(name, variant=0):
    """Make a mono 16-bit WAV in memory; SDL converts to the output format."""
    duration = DURATIONS[name]
    rng = random.Random(37 + list(DURATIONS).index(name) * 11 + variant)
    pcm = array("h")
    phase = low = rumble = 0.0
    scale = (0.984, 1.0, 1.018)[variant]
    for i in range(round(RATE * duration)):
        t = i / RATE
        noise = rng.uniform(-1.0, 1.0)
        low += (noise - low) * 0.068
        rumble += (noise - rumble) * 0.016
        if name == "blast":
            f = 41 + 116 * exp(-28 * t)
            amp = (0.50 * sin(phase) + 1.30 * rumble + 0.52 * low) * exp(-8.5 * t)
            amp += 0.21 * (noise - low) * exp(-41 * t)
        elif name == "plant":
            f = 113 + 132 * exp(-36 * t)
            amp = (0.51 * sin(phase) + 0.36 * low) * exp(-24 * t)
            if t > 0.066:
                amp += 0.25 * sin(tau * (t - 0.066) * 472) * exp(-49 * (t - 0.066))
        elif name == "pickup":
            f = 659.25 if t < 0.09 else (783.99 if t < 0.16 else 1046.50)
            age = t - (0.16 if t >= 0.16 else (0.09 if t >= 0.09 else 0))
            amp = (0.44 * sin(phase) + 0.10 * sin(2 * phase)) * exp(-16 * age)
        elif name == "hurt":
            f = 78 + 122 * exp(-14 * t)
            amp = (0.49 * sin(phase + 0.81 * sin(phase * 2)) + 0.30 * low) * exp(-10 * t)
        elif name == "enemy_down":
            f = 74 + 69 * exp(-20 * t)
            amp = (0.36 * sin(phase) + 0.45 * low) * exp(-12 * t)
            amp += 0.28 * sin(tau * (404 * t - 420 * t * t)) * exp(-15 * t)
        elif name == "descend":
            f = 65 + 183 * exp(-13 * t)
            swish = sin(tau * (306 * t - 93 * t * t))
            amp = (0.42 * sin(phase) + 0.71 * rumble + 0.09 * swish) * exp(-5.4 * t)
            amp += 0.11 * sin(tau * 528 * t) * (1 - exp(-27 * t)) * exp(-6.3 * t)
        elif name == "portal":
            f = 154 + 895 * (t / duration) ** 1.38
            amp = (0.34 * sin(phase) + 0.18 * sin(phase * 0.505) + 0.19 * low)
            amp *= sin(3.141592653589793 * t / duration) ** 1.35
        elif name == "shoot":
            f = 98 + 559 * exp(-32 * t)
            amp = (0.33 * sin(phase + sin(phase * 1.41)) + 0.20 * low) * exp(-22 * t)
        elif name == "kick":
            f = 75 + 119 * exp(-24 * t)
            amp = (0.50 * sin(phase) + 0.36 * low) * exp(-18 * t)
            amp += 0.20 * (noise - low) * exp(-32 * t)
        elif name == "freeze":
            f = 630 - 240 * t
            shimmer = sin(phase * 1.793) + 0.42 * sin(phase * 2.715)
            amp = (0.26 * shimmer + 0.28 * sin(phase) + 0.16 * low) * exp(-9 * t)
        elif name == "charge":
            f = 285 + 132 * (t / duration)
            amp = (0.23 * sin(phase) + 0.13 * sin(phase * 1.505)) * sin(3.141592653589793 * t / duration) ** 2
        elif name in ("victory", "defeat"):
            notes = (440, 523.25, 659.25, 880) if name == "victory" else (329.63, 261.63, 220)
            f = notes[min(len(notes) - 1, int(t / 0.13))]
            age = t % 0.13 if t < (len(notes) - 1) * 0.13 else t - (len(notes) - 1) * 0.13
            amp = (0.36 * sin(phase) + 0.10 * sin(2 * phase)) * exp(-8.5 * age)
        else:  # click
            f = 203 + 431 * exp(-52 * t)
            amp = (0.26 * sin(phase) + 0.17 * low) * exp(-35 * t)
        phase += tau * f * scale / RATE
        # Short attack and taper keep samples and their endpoints click-free.
        envelope = min(1.0, t * 360, (duration - t) * 185)
        pcm.append(round(amp * envelope * 15900))
    if sys.byteorder != "little":
        pcm.byteswap()

    payload = BytesIO()
    with wave.open(payload, "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        stream.writeframes(pcm.tobytes())
    payload.seek(0)
    return payload


class Audio:
    """Audio settings are owned by the caller so the game can persist them."""

    def __init__(self):
        self.music_enabled = True
        self.music_volume = 0.35
        self.sfx_volume = 0.65
        self.scene = "menu"
        self.ready = False
        self._music_loaded = False
        self._music_playing = False
        self._sounds = {}
        self._last = {}
        self._variant = {}
        try:
            if pg.mixer.get_init() is None:
                pg.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)
            self.ready = True
        except pg.error:
            return

    def _sync_music(self):
        if not self.ready or pg.mixer.get_init() is None:
            return
        try:
            if not self.music_enabled or self.music_volume <= 0:
                if self._music_playing:
                    pg.mixer.music.pause()
                    self._music_playing = False
                return
            if not self._music_loaded:
                pg.mixer.music.load(str(TRACK))
            pg.mixer.music.set_volume(self.music_volume * SCENE_LEVEL.get(self.scene, 1.0))
            if not self._music_loaded:
                pg.mixer.music.play(loops=-1, fade_ms=650)
                self._music_loaded = True
            elif not self._music_playing:
                pg.mixer.music.unpause()
            self._music_playing = True
        except (OSError, pg.error):
            # Missing/unsupported music must not silence sound effects.
            return

    def set_scene(self, scene):
        self.scene = scene
        self._sync_music()

    def set_music(self, enabled, volume):
        self.music_enabled = bool(enabled)
        self.music_volume = _unit(volume)
        self._sync_music()

    def set_sfx_volume(self, volume):
        self.sfx_volume = _unit(volume)
        if pg.mixer.get_init() is not None:
            for sound in self._sounds.values():
                sound.set_volume(self.sfx_volume)

    def play(self, name, pan=0.0):
        if not self.ready or pg.mixer.get_init() is None or name not in DURATIONS or self.sfx_volume <= 0:
            return
        now = time.monotonic()
        if now - self._last.get(name, -100.0) < MIN_INTERVAL.get(name, 0):
            return
        try:
            channel = pg.mixer.find_channel(force=name in PRIORITY)
            if channel is None:
                return
            variant = self._variant.get(name, 0) if name in MIN_INTERVAL else 0
            key = name, variant
            if key not in self._sounds:
                sound = pg.mixer.Sound(file=_effect(*key))
                sound.set_volume(self.sfx_volume)
                self._sounds[key] = sound
            channel.play(self._sounds[key])
            pan = min(1.0, max(-1.0, float(pan)))
            channel.set_volume(1 - 0.70 * max(0, pan), 1 - 0.70 * max(0, -pan))
            self._last[name] = now
            self._variant[name] = (variant + 1) % 3
        except (OSError, pg.error):
            return
