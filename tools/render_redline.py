"""Render Redline Below, the original Depth Run loop (Python + FFmpeg, dev only)."""
from array import array
import math
from pathlib import Path
import random
import subprocess
import sys

RATE = 32000
BEAT = 60 / 122
N = round(24 * 4 * BEAT * RATE)
TAU, SIN, EXP = math.tau, math.sin, math.exp

# Dark D minor roots, with Eb and C# used as tension notes before the tonic.
CHORDS = {
    "Dm": (38, (50, 57, 60, 65, 69)),
    "Bb": (34, (46, 53, 57, 62, 65)),
    "Gm": (43, (55, 62, 65, 69, 70)),
    "A7": (33, (45, 55, 61, 64, 70)),
    "Eb": (39, (51, 58, 62, 67, 70)),
}
PROGRESSION = (
    "Dm", "Dm", "Bb", "Gm", "Dm", "Dm", "Eb", "A7",
    "Gm", "Gm", "Bb", "A7", "Dm", "Dm", "Eb", "A7",
    "Dm", "Dm", "Bb", "Gm", "Dm", "Dm", "Eb", "A7",
)
# Two-bar call and response: short stabs leave room for cues and bass.
HOOKS = (
    ((0.5, 74), (1.25, 77), (2, 75), (2.75, 74), (4.25, 69), (5, 72), (6.25, 74), (7.5, 69)),
    ((0.5, 70), (1.25, 74), (2.75, 77), (4.5, 74), (5.25, 70), (6, 69), (6.75, 67)),
    ((0.5, 74), (1.25, 77), (2.0, 75), (2.75, 74), (4.25, 69), (5, 72), (6.25, 74), (7.5, 77)),
    ((0.5, 75), (1.25, 79), (2.25, 77), (3.25, 75), (4.5, 73), (5.5, 70), (6.5, 69), (7.5, 73)),
)
MID = (
    ((1, 67), (2.5, 70), (3.5, 74), (5.75, 72), (7, 70)),
    ((0.75, 70), (2, 72), (2.75, 74), (4.5, 73), (6.25, 69), (7.5, 73)),
    ((1, 69), (2.5, 74), (4.75, 77), (6, 75), (7.0, 74)),
    HOOKS[3],
)


def render(out):
    left, right = array("f", [0.0]) * N, array("f", [0.0]) * N
    rand = random.Random(12231)

    def mix(beat, duration, volume, pan, shape):
        start = round(beat * BEAT * RATE)
        lv, rv = volume * math.sqrt((1 - pan) / 2), volume * math.sqrt((1 + pan) / 2)
        for k in range(round(duration * RATE)):
            t = k / RATE
            a = shape(t) * min(1.0, t * 280, (duration - t) * 90)
            i = (start + k) % N
            left[i] += a * lv
            right[i] += a * rv

    def note(beat, midi, duration, volume, pan, instrument):
        w = TAU * 440 * 2 ** ((midi - 69) / 12)
        if instrument == "bass":
            def tone(t):
                x = w * t
                return min(1.0, t * 105) * EXP(-4.2 * t) * math.tanh(
                    1.25 * SIN(x) + 0.39 * SIN(x * 2) + 0.19 * SIN(x * 3)
                )
        elif instrument == "pad":
            def tone(t):
                x = w * t
                a = SIN(math.pi * t / duration) ** 1.45
                return a * (0.63 * SIN(x) + 0.29 * SIN(x * 1.004) + 0.08 * SIN(x * 2 + SIN(t * 3.1)))
        elif instrument == "stab":
            def tone(t):
                x = w * t
                return EXP(-8.1 * t) * (0.65 * SIN(x) + 0.24 * SIN(x * 2) + 0.11 * SIN(x * 3) * EXP(-13 * t))
        else:
            def tone(t):
                x = w * t + 0.045 * SIN(TAU * 5.2 * t)
                a = min(1.0, t * 145) * EXP(-5 * t)
                return a * (0.60 * SIN(x + 0.30 * SIN(x * 2) * EXP(-6 * t))
                            + 0.20 * SIN(x * 0.996) + 0.14 * SIN(x * 2.003)
                            + 0.06 * SIN(x * 3) * EXP(-14 * t))
        mix(beat, duration, volume, pan, tone)

    def drum(beat, voice, volume, pan=0.0):
        if voice == "kick":
            mix(beat, 0.23, volume, pan, lambda t: SIN(TAU * (49 * t + 2.7 * (1 - EXP(-35 * t)))) * EXP(-19 * t))
            return
        prev = slow = 0.0

        def tone(t):
            nonlocal prev, slow
            noise = rand.uniform(-1, 1)
            prev += (noise - prev) * 0.33
            slow += (noise - slow) * 0.085
            if voice == "hat":
                return (noise - prev * 0.8) * EXP(-60 * t)
            if voice == "tom":
                return (0.65 * SIN(TAU * (104 * t + 0.7 * (1 - EXP(-22 * t)))) + 0.35 * slow) * EXP(-17 * t)
            return (0.65 * (prev - 0.38 * slow)
                    + 0.35 * SIN(TAU * 148 * t) * EXP(-28 * t)) * EXP(-18 * t)
        mix(beat, 0.065 if voice == "hat" else 0.17, volume, pan, tone)

    for bar, name in enumerate(PROGRESSION):
        b = bar * 4
        root, chord = CHORDS[name]
        bridge = 8 <= bar < 16
        pattern = ((0, 0, 0.28), (0.75, 0, 0.168), (1.5, 0, 0.214),
                   (2.25, 12, 0.135), (2.75, 7, 0.158), (3.5, 0, 0.193))
        if bar % 2:
            turnaround = 11 if name == "Dm" else (10 if name == "A7" else 7)
            pattern = ((0, 0, 0.285), (0.75, 7, 0.156), (1.75, 0, 0.208),
                       (2.5, 0, 0.20), (3.25, 12, 0.132), (3.75, turnaround, 0.155))
        if bar in (7, 15, 23):
            pattern = ((0, 0, 0.27), (1.5, 0, 0.19), (2.5, 7, 0.17), (3.5, 4, 0.194))
        for t, offset, volume in pattern:
            note(b + t, root + offset, 0.18 if t > 3.6 else 0.29, volume * (0.88 if bridge else 1.0), 0.0, "bass")

        for idx, midi in enumerate(chord[1:]):
            pan = (-0.62, 0.58, -0.22, 0.43)[idx]
            note(b - 0.18 + idx * 0.04, midi, BEAT * 4.65, 0.039 if bridge else 0.025, pan, "pad")
            if bar not in (7, 15, 23):
                note(b + (1.75 if bar % 2 else 1.25), midi, 0.25, 0.047, pan, "stab")
                if not bridge or bar % 2:
                    note(b + 3.25, midi, 0.22, 0.035, -pan, "stab")

        kick = (0, 1.5, 2.5, 3.25) if bar % 2 else (0, 0.75, 2, 3.5)
        if bar in (7, 15, 23):
            kick = (0, 2)
        for idx, t in enumerate(kick):
            drum(b + t, "kick", (0.36 if idx == 0 else 0.29) * (0.84 if bridge else 1))
        if bar not in (8, 15):
            drum(b + 1, "snare", 0.20, 0.13)
        drum(b + 3, "snare", 0.24 if not bridge else 0.18, 0.07)
        for idx, t in enumerate((0.5, 1.25, 1.75, 2.5, 3.5, 3.75)):
            if not bridge or idx % 2 == 0:
                drum(b + t + (0.017 if idx % 2 else 0), "hat", (0.093, 0.055, 0.072, 0.087, 0.073, 0.056)[idx], -0.27)
        if bar in (7, 15, 23):
            drum(b + 3.25, "tom", 0.23, -0.27)
            drum(b + 3.75, "tom", 0.25, 0.24)

    for phrase in range(12):
        riff = MID[phrase - 4] if 4 <= phrase < 8 else HOOKS[phrase % 4]
        for j, (beat, midi) in enumerate(riff):
            b = phrase * 8 + beat
            amp = 0.155 if j % 3 == 0 else 0.131
            note(b, midi, 0.39 if j % 3 == 1 else 0.48, amp, -0.13, "lead")
            note(b + 0.75, midi, 0.32, amp * 0.26, 0.55, "lead")
            if phrase >= 8 and j in (0, 3, 5):
                note(b, midi - 12, 0.34, amp * 0.35, -0.38, "stab")

    peak = max(max(map(abs, left)), max(map(abs, right)))
    gain = 0.94 / peak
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
            "-metadata", "title=Redline Below", str(out),
        ],
        input=pcm.tobytes(), check=True,
    )


if __name__ == "__main__":
    render(sys.argv[1] if len(sys.argv) > 1 else "assets/redline_below.ogg")
