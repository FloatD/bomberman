"""Small, optional SDL_mixer soundscape for Blast Arena.

The original Undertow Circuit and Redline Below scores stream from Ogg files.
Short original synth effects stay in memory; no device is required to play.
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
ROGUE_TRACK = TRACK.with_name("redline_below.ogg")
ROGUE_SCENES = {"rogue", "rogue_pause"}
SCENE_LEVEL = {"menu": 0.62, "versus": 0.90, "pause": 0.30, "rogue": 1.0, "rogue_pause": 0.31}
RATE = 22050
DURATIONS = {
    "plant": 0.19, "blast": 0.52, "pickup": 0.33, "hurt": 0.27,
    "enemy_down": 0.32, "descend": 0.64, "portal": 0.38, "shoot": 0.21,
    "click": 0.085, "charge": 0.34, "victory": 0.85, "defeat": 0.60,
    "kick": 0.24, "freeze": 0.44, "fuse": 0.11, "enemy_spawn": 0.29,
    "boss_spawn": 0.74, "summon": 0.51, "fizzle": 0.29, "sentry": 0.22,
    "super_charge": 0.79, "super": 0.81, "super_pickup": 0.46,
}
PRIORITY = {"hurt", "pickup", "descend", "victory", "defeat", "boss_spawn",
            "super_charge", "super", "super_pickup"}
MIN_INTERVAL = {
    "blast": 0.075, "shoot": 0.085, "hurt": 0.070, "enemy_down": 0.060,
    "plant": 0.058, "pickup": 0.059, "fuse": 0.089, "charge": 0.055,
    "enemy_spawn": 0.105, "summon": 0.125, "fizzle": 0.07, "sentry": 0.08,
    "super_charge": 0.22, "super": 0.22, "super_pickup": 0.10,
}
ROGUE_EFFECTS = {"blast", "plant", "pickup", "charge", "enemy_down"}
ROGUE_DURATIONS = {"blast": 0.58, "plant": 0.21, "pickup": 0.36, "charge": 0.39, "enemy_down": 0.32}


def _unit(value):
    return min(1.0, max(0.0, float(value)))


def _effect(name, variant=0, rogue=False):
    """Make a mono 16-bit WAV in memory; SDL converts to the output format."""
    duration = ROGUE_DURATIONS.get(name, DURATIONS[name]) if rogue else DURATIONS[name]
    rng = random.Random(37 + list(DURATIONS).index(name) * 11 + variant)
    pcm = array("h")
    phase = low = rumble = 0.0
    scale = (0.984, 1.0, 1.018)[variant]
    for i in range(round(RATE * duration)):
        t = i / RATE
        noise = rng.uniform(-1.0, 1.0)
        low += (noise - low) * 0.068
        rumble += (noise - rumble) * 0.016
        if name == "blast" and rogue:
            f = 46 + 124 * exp(-29 * t)
            amp = (0.70 * sin(phase) + 0.18 * sin(phase * 2.01) + 1.22 * rumble) * exp(-8.1 * t)
            amp += (0.28 * (noise - low) + 0.43 * low) * exp(-38 * t)
            amp += 0.22 * sin(tau * (166 * t - 91 * t * t)) * exp(-14 * t)
            if t > 0.024:
                # A midrange pop survives on small speakers; the airy tail stays below the music.
                age = t - 0.024
                amp += (0.25 * sin(tau * (330 * age - 240 * age * age)) + 0.32 * low) * exp(-30 * age)
                amp += 0.13 * (noise - low) * exp(-15 * age)
        elif name == "plant" and rogue:
            f = 122 + 166 * exp(-40 * t)
            amp = (0.57 * sin(phase) + 0.24 * low) * exp(-27 * t)
            if t > 0.064:
                age = t - 0.064
                amp += (0.26 * sin(tau * 530 * age) + 0.10 * sin(tau * 930 * age)) * exp(-33 * age)
        elif name == "pickup" and rogue:
            f = 587.33 if t < 0.075 else (880 if t < 0.15 else 1174.66)
            age = t - (0.15 if t >= 0.15 else (0.075 if t >= 0.075 else 0))
            amp = (0.48 * sin(phase) + 0.12 * sin(phase * 2.005)) * exp(-15 * age)
            amp += 0.12 * sin(tau * 587.33 * t) * (1 - exp(-27 * t)) * exp(-9 * t)
            if t > 0.136:
                age = t - 0.136
                amp += (0.16 * sin(tau * 1468 * age) + 0.07 * sin(tau * 1975 * age)) * exp(-21 * age)
        elif name == "charge" and rogue:
            f = 235 + 198 * (t / duration) ** 1.5
            rev = 0.78 + 0.22 * sin(tau * (12 * t + 21 * t * t))
            amp = 0.31 * sin(phase + 0.24 * sin(phase * 2)) + 0.16 * sin(phase * 1.501)
            amp *= rev * sin(3.141592653589793 * t / duration) ** 1.1
        elif name == "enemy_down" and rogue:
            f = 77 + 107 * exp(-21 * t)
            amp = (0.45 * sin(phase) + 0.17 * sin(phase * 2) + 0.32 * low) * exp(-13 * t)
            amp += 0.33 * sin(tau * (436 * t - 509 * t * t)) * exp(-13 * t)
        elif name == "fizzle":
            f = 230 + 177 * exp(-14 * t)
            amp = (0.27 * sin(phase + .34 * sin(2 * phase)) + .61 * low) * exp(-13 * t)
            amp += .16 * (noise - low) * exp(-22 * t)
        elif name == "sentry":
            f = 297 + 696 * exp(-37 * t)
            amp = (0.31 * sin(phase + .40 * sin(phase * 2)) + .18 * sin(phase * 1.497)) * exp(-21 * t)
            amp += .16 * (noise - low) * exp(-38 * t)
        elif name == "super_pickup":
            offset, f = ((0, 293.66) if t < .068 else (.068, 739.99) if t < .140
                         else (.140, 880) if t < .211 else (.211, 1174.66))
            age = t - offset
            amp = (.47 * sin(phase) + .13 * sin(phase * 2.013)) * exp(-16 * age)
            if t > .202:
                tail = t - .202
                amp += (.17 * sin(tau * (587.33 * tail)) + .11 * sin(tau * (880 * tail))) * exp(-12 * tail)
        elif name == "super_charge":
            progress = t / duration
            f = 116 + 230 * progress ** 1.47
            motor = .68 + .32 * sin(tau * (6 * t + 15 * t * t))
            amp = (0.36 * sin(phase) + 0.20 * sin(phase * 1.498)
                   + .088 * sin(phase * 2.003) + .27 * low) * motor
            amp *= min(1.0, t * 7) * (0.45 + .55 * progress)
        elif name == "super":
            f = 47 + 199 * exp(-14 * t)
            amp = (.66 * sin(phase) + .26 * sin(phase * 2.04) + .94 * rumble) * exp(-6 * t)
            amp += (.37 * (noise - low) + .54 * low) * exp(-27 * t)
            if t > .092:
                age = t - .092
                impact = .32 * sin(tau * (145 * age - 57 * age * age))
                resonance = .20 * sin(tau * 218 * age) + .11 * sin(tau * 293 * age)
                amp += (impact + resonance) * min(1.0, age * 45) * exp(-6.3 * age)
        elif name == "fuse":
            f = 710 + 295 * exp(-65 * t)
            amp = (0.30 * sin(phase) + 0.11 * sin(phase * 1.52) + 0.15 * low) * exp(-45 * t)
        elif name == "enemy_spawn":
            f = 132 + 298 * (t / duration) ** 1.22
            amp = (0.36 * sin(phase * 0.995) + 0.16 * sin(phase * 1.503) + 0.15 * low)
            amp *= sin(3.141592653589793 * t / duration) ** 1.35
        elif name == "boss_spawn":
            f = 68 + 115 * exp(-14 * t)
            pulse = 0.65 * exp(-7 * t)
            if t > 0.25:
                pulse += 0.53 * exp(-6 * (t - 0.25)) * min(1.0, 28 * (t - 0.25))
            amp = (0.51 * sin(phase) + 0.26 * sin(phase * 2.01) + 0.22 * sin(phase * 3)
                   + 0.72 * rumble) * pulse
            amp += 0.15 * sin(tau * (145 * t - 31 * t * t)) * sin(3.141592653589793 * t / duration) ** 2
        elif name == "summon":
            f = 166 + 155 * t / duration
            pulse = 0.31 + 0.69 * max(0.0, sin(tau * (7.2 * t - 2 * t * t))) ** 2
            amp = (0.39 * sin(phase + 0.38 * sin(phase * 1.508)) + 0.29 * low) * pulse
            amp *= sin(3.141592653589793 * t / duration) ** 1.35
        elif name == "blast":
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
        self._loaded_track = None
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
            track = ROGUE_TRACK if self.scene in ROGUE_SCENES else TRACK
            switch = self._loaded_track != track
            if switch:
                pg.mixer.music.load(str(track))
            pg.mixer.music.set_volume(self.music_volume * SCENE_LEVEL.get(self.scene, 1.0))
            if switch:
                pg.mixer.music.play(loops=-1, fade_ms=480)
                self._loaded_track = track
            elif not self._music_playing:
                pg.mixer.music.unpause()
            self._music_playing = True
        except (OSError, pg.error):
            # Missing/unsupported music must not silence sound effects.
            return

    @property
    def track_title(self):
        return "Redline Below" if self.scene in ROGUE_SCENES else "Undertow Circuit"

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
            rogue = self.scene in ROGUE_SCENES and name in ROGUE_EFFECTS
            key = name, variant, rogue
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
