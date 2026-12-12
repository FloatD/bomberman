"""Render the original 24-bar Undertow Circuit score (Python + FFmpeg, dev only)."""
from array import array
import math
from pathlib import Path
import random
import subprocess
import sys

RATE = 32000
BEAT = 60 / 106
BARS = 24
N = round(BARS * 4 * BEAT * RATE)
TAU = math.tau
SIN = math.sin
EXP = math.exp

# A minor tonic with a major-six / major-seven lift in the turnarounds.
CHORDS = (
    (33, (57, 60, 64, 67, 71)),  # Am9
    (29, (57, 60, 64, 65, 69)),  # Fmaj7/A
    (36, (55, 59, 62, 64, 67)),  # Cmaj9/G
    (31, (55, 57, 59, 62, 64)),  # G6/9
    (38, (57, 60, 65, 69, 72)),  # Dm7
    (28, (56, 59, 62, 64, 69)),  # E7(add11)
)
PROGRESSION = (
    0, 0, 1, 1, 2, 2, 3, 3,
    4, 4, 0, 0, 1, 1, 5, 5,
    0, 0, 1, 1, 2, 2, 3, 5,
)
# Each riff occupies two bars. Positions are beats from the phrase's start.
RIFFS = (
    ((0.75, 76), (1.5, 72), (2.5, 74), (3.25, 76), (4.75, 79), (5.5, 76), (6.25, 72)),
    ((0.75, 76), (1.5, 72), (2.75, 69), (3.5, 72), (4.5, 74), (5.75, 72), (6.5, 69)),
    ((0.75, 79), (1.5, 76), (2.5, 74), (3.25, 76), (4.75, 83), (5.5, 79), (6.5, 76)),
    ((0.75, 74), (1.5, 71), (2.75, 69), (3.75, 74), (5.0, 76), (6.0, 74), (6.75, 71)),
)
BRIDGE = (
    ((1, 77), (2.75, 74), (4.5, 72), (6.5, 69)),
    ((0.75, 76), (3.25, 79), (5, 76), (6.5, 72)),
    ((1, 77), (2.75, 76), (4.5, 72), (6.5, 69)),
    ((0.75, 76), (2.5, 74), (4.75, 71), (6.5, 68)),
)


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def render(out):
    left, right = array("f", [0.0]) * N, array("f", [0.0]) * N
    rand = random.Random(901)

    def mix(beat, duration, volume, pan, shape):
        start = round(beat * BEAT * RATE)
        lvol, rvol = volume * math.sqrt((1 - pan) / 2), volume * math.sqrt((1 + pan) / 2)
        for k in range(round(duration * RATE)):
            t = k / RATE
            i = (start + k) % N
            v = shape(t) * min(1.0, t * 450, max(0.0, (duration - t) * 120))
            left[i] += v * lvol
            right[i] += v * rvol

    def note(beat, midi, duration, volume, pan, instrument):
        w = TAU * hz(midi)
        if instrument == "pad":
            def tone(t):
                env = SIN(math.pi * t / duration) ** 1.65
                x = w * t
                return env * (0.65 * SIN(x) + 0.20 * SIN(x * 1.004) + 0.15 * SIN(2 * x + 0.4 * SIN(2.4 * t)))
        elif instrument == "bass":
            def tone(t):
                x = w * t
                return min(1.0, t * 70) * EXP(-5 * t) * (
                    0.77 * SIN(x) + 0.17 * SIN(2 * x) + 0.06 * SIN(3 * x)
                )
        else:
            def tone(t):
                x = w * t
                return EXP(-6.0 * t) * (
                    0.73 * SIN(x + 0.35 * EXP(-10 * t) * SIN(2 * x)) + 0.20 * SIN(x * 1.004) +
                    0.07 * EXP(-8 * t) * SIN(x * 3.004)
                )
        mix(beat, duration, volume, pan, tone)

    def drum(beat, kind, volume, pan=0):
        if kind == "kick":
            mix(beat, 0.26, volume, pan, lambda t: SIN(TAU * (47 * t + 3.3 * (1 - EXP(-30 * t)))) * EXP(-17 * t))
            return
        prev = 0.0

        def tone(t):
            nonlocal prev
            n = rand.uniform(-1, 1)
            prev = 0.72 * prev + 0.28 * n
            if kind == "hat":
                return (n - prev) * EXP(-54 * t)
            return (0.70 * prev + 0.30 * SIN(TAU * 175 * t) * EXP(-26 * t)) * EXP(-19 * t)
        mix(beat, 0.075 if kind == "hat" else 0.19, volume, pan, tone)

    for bar, chord_index in enumerate(PROGRESSION):
        b = bar * 4
        bass, chord = CHORDS[chord_index]
        bridge = 8 <= bar < 16
        for k, midi in enumerate(chord):
            pan = (-0.66, 0.48, -0.24, 0.64, -0.10)[k]
            note(b - 0.19 + k * 0.09, midi, BEAT * 4.65, 0.040 if bridge else 0.032, pan, "pad")
        if bar != 15:
            steps = ((0, 0, 0.205), (1.5, 0, 0.139), (2.25, 7, 0.129), (3, 12, 0.136))
            if bar % 2:
                steps = ((0, 0, 0.202), (1.25, 12, 0.105), (2, 0, 0.171), (3.25, 7, 0.125))
            for offset, pitch, amp in steps:
                note(b + offset, bass + pitch, 0.38, amp, 0, "bass")
        else:
            note(b, bass, 0.65, 0.18, 0, "bass")

        if bar != 15:
            for beat, amp in ((0, 0.37), (2, 0.24), (2.75 if bar % 2 else 3.5, 0.21)):
                drum(b + beat, "kick", amp * (0.72 if bridge else 1))
            for beat in (1, 3):
                drum(b + beat, "snare", 0.21 if not bridge else 0.15, 0.12)
            if not bridge or bar % 2:
                for j, beat in enumerate((0.5, 1.5, 2.5, 3.25, 3.5)):
                    drum(b + beat + (0.015 if j % 2 else 0), "hat", (0.09, 0.075, 0.095, 0.043, 0.067)[j], -0.31)
        if bar % 2:
            for j, phase in enumerate((0.5, 1.75, 2.75, 3.25)):
                note(b + phase, chord[(j + 1) % len(chord)], 0.29, 0.057 if bridge else 0.042, 0.47, "keys")

    for phrase in range(12):
        if 4 <= phrase < 8:
            melody = BRIDGE[phrase - 4]
        elif phrase == 11:
            melody = ((0.75, 74), (1.5, 71), (2.75, 69), (3.75, 74), (5, 76), (6.25, 71), (7.5, 68))
        else:
            melody = RIFFS[phrase % 4]
        b = phrase * 8
        for k, (offset, midi) in enumerate(melody):
            amp = 0.17 if k % 3 == 0 else 0.135
            note(b + offset, midi, 0.54, amp, -0.12, "lead")
            note(b + offset + 0.75, midi, 0.58, amp * 0.23, 0.65, "lead")
            if phrase >= 8 and k in (0, 3):
                note(b + offset, midi - 12, 0.48, amp * 0.22, -0.60, "lead")

    peak = max(max(map(abs, left)), max(map(abs, right)))
    gain = 0.88 / peak
    pcm = array("h")
    for l, r in zip(left, right):
        pcm.extend((round(math.tanh(l * gain) * 32767), round(math.tanh(r * gain) * 32767)))
    if sys.byteorder != "little":
        pcm.byteswap()

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "s16le", "-ar",
            str(RATE), "-ac", "2", "-i", "-", "-c:a", "libvorbis", "-q:a", "0",
            "-metadata", "title=Undertow Circuit", str(out),
        ],
        input=pcm.tobytes(), check=True,
    )


if __name__ == "__main__":
    render(sys.argv[1] if len(sys.argv) > 1 else "assets/undertow.ogg")
