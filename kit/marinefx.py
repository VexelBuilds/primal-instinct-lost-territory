"""Offline stereo foley for the river encounters.

Run with Python 3, NumPy, SciPy and imageio-ffmpeg from the project environment.
Pass an alternate crossfire directory to audition new takes in isolation.
"""

import argparse
import os
from pathlib import Path

import huntfx as fx
import numpy as np

# Each file has its own seeded performance. Existing species, ambience and
# vehicle cues keep their seeds and the same impulse responses.
CUES = (
    ("deepgrowl", 1.90, -22.3, -8.8),
    ("bowrush", 1.15, -21.6, -9.3),
    ("breach", 1.25, -20.7, -8.8),
    ("jawsnap", 0.52, -22.7, -8.0),
    ("hullstrike", 1.34, -21.9, -7.8),
    ("skiimpact", 0.78, -22.0, -8.1),
    ("foamsplash", 1.65, -22.5, -8.9),
)


def bubbles(at, duration, level, low, high, count=180):
    """Entrained air. Large pockets roll off into smaller, faster bubbles."""
    for side in (-1, 1):
        t = fx.T(duration)
        mix = np.zeros_like(t)
        for _ in range(count):
            # Minnaert resonance in water, radius in millimetres.
            age = fx.r(0, 0.998) ** 1.45
            radius = fx.r(low, high) * (1 - 0.65 * age)
            f = 3260 / radius
            start = round(age * len(t))
            decay = min(0.043, fx.r(5, 12) / f)
            u = t[: min(round(4 * decay * fx.S), len(t) - start)]
            chirp = f * (1 + fx.r(0.12, 0.48) * -np.expm1(-u / 0.008))
            bubble = fx.osc(chirp) * fx.bump(u, 0.00055, decay)
            mix[start : start + len(u)] += fx.r(0.22, 1) * bubble
        fx.add(at, fx.n(mix) * np.exp(-2.2 * t / duration), level, 0.47 * side, 0.08)


def spray(at, duration, level):
    """Broad falling spray, then individual droplets hitting the surface."""
    t = fx.T(duration)
    for side in (-1, 1):
        drops = fx.drops(duration, round(380 * duration), 780, 5140, 0.33)
        foam = fx.wind(t, 1350, 11600) * np.maximum(
            0.05, 1 + 0.44 * fx.drift(t, 26) + 0.22 * fx.drift(t, 140)
        )
        spray = foam * fx.bump(t, 0.016, duration * 0.22)
        rain = drops * fx.bump(t, 0.23 * duration, duration * 0.42)
        fx.add(at + fx.r(0, 0.015), spray + rain, level, side * 0.64, 0.16)


def pressure(at, level, scale=1):
    """A low moving mass followed by a short, broad sheet of water."""
    t = fx.T(0.9)
    pulse = fx.osc((51 + 112 * np.exp(-t * 27)) * scale)
    slap = fx.wind(t, 190, 1250) * fx.bump(t, 0.002, 0.052)
    weight = (pulse + fx.wind(t, 49, 210)) * fx.bump(t, 0.006, 0.148)
    fx.add(at, weight + 0.68 * slap, level, 0.0, 0.24)


def throat(at, duration, level, heavy, underwater):
    """Match the island's vocal tract, with a muffled submerged exhalation."""
    first = len(fx.tracks)
    base = 31 if heavy else 43
    curve = (0.78, 1.37, 1.25, 0.98, 0.69) if heavy else (0.84, 1.08, 1.63, 1.25, 0.78)
    fx.vocal(
        at,
        duration,
        level,
        np.array(curve) * base,
        [0.1, 0.72, 0.96, 0.57, 0.15],
        [0, 0.7, 0.98, 0.81, 0.54, 0.31, 0],
        0.55 if underwater else 0.92,
        0,
        0.21 if underwater else 0.49,
    )
    if underwater:
        for i in range(first, len(fx.tracks)):
            pos, wave, pan, _ = fx.tracks[i]
            fx.tracks[i] = (pos, fx.lp(wave, 595, 3), pan, 0.09)


def perform(name, take):
    heavy = take == 1
    scale = fx.r(0.86, 0.99) if heavy else fx.r(1.05, 1.22)
    if name == "deepgrowl":
        throat(0.048, 1.67, 0.67, heavy, True)
        t = fx.T(1.79)
        pulse = np.maximum(0, 1 + 0.38 * fx.drift(t, 8) + 0.17 * fx.drift(t, 31))
        rumble = fx.wind(t, 43, 99) * pulse * fx.e(t, [0, 0.5, 1, 0.74, 0.24, 0])
        fx.add(0, rumble, 0.23, 0, 0.12)
        bubbles(0.23, 1.41, 0.073, 3.7, 16.0)
    elif name == "bowrush":
        t = fx.T(1.11)
        # Warning crest just before the jaws clear the surface.
        strength = fx.e(t, [0, 0.26, 0.41, 0.57, 0.92, 1, 0.37, 0])
        chop = np.maximum(0, 1 + 0.29 * fx.drift(t, 16) + 0.17 * fx.drift(t, 73))
        swell = fx.wind(t, 70, 339) + fx.wind(t, 350, 2180) * strength * 0.64
        fx.add(0, chop * strength * swell, 0.43, 0, 0.22)
        throat(0.025, 0.78, 0.56, heavy, True)
        bubbles(0.37, 0.74, 0.19, 1.37, 6.1)
        spray(0.66, 0.49, 0.13)
    elif name == "breach":
        pressure(0, 0.57, scale)
        throat(0.039, 0.72, 0.47, heavy, False)
        bubbles(0.038, 0.68, 0.17, 1.7, 11.2)
        spray(0.024, 1.21, 0.33)
    elif name == "jawsnap":
        # Near-simultaneous jaw stops, tooth chatter and expelled water.
        t = fx.T(0.43)
        close = fx.e(t, [0, 1, 0.3, 0.1, 0])
        fx.add(0, fx.wind(t, 80, 460) * close, 0.39)
        fx.crack(0.008, 0, 0.68, 181 * scale, 0.041)
        for delay in (0.013, 0.019, 0.033, 0.061):
            fx.crack(delay, fx.r(-0.2, 0.2), 0.136, fx.r(494, 1865), 0.012)
        bubbles(0.018, 0.29, 0.19, 1.1, 3.5, 68)
        spray(0.014, 0.43, 0.17)
    elif name == "hullstrike":
        fx.hit(0, 0, 0.66, 0.19, scale)
        fx.girder(0.006, 94 * scale, 0.18, 0.25, 0)
        fx.stress(0.045, 0.68, 0.26, -0.11, 0.8 * scale)
        fx.bolts(0.066, 0.52, 0.124, 8, 0.25)
        pressure(0.113, 0.31, scale)
        spray(0.13, 1.16, 0.17)
    elif name == "skiimpact":
        fx.hit(0, 0, 0.62, 0.12, 1.41 * scale)
        fx.crack(0.022, -0.08, 0.37, 264 * scale, 0.05)
        fx.girder(0.046, 421 * scale, 0.073, 0.19, 0.1)
        fx.bolts(0.024, 0.15, 0.091, 4, -0.18)
        t = fx.T(0.43)
        whoosh = fx.wind(t, 130, 2300) * fx.e(t, [0, 0.47, 1, 0.57, 0])
        fx.add(0.016, whoosh, 0.18, 0.2)
        spray(0.063, 0.68, 0.24)
    elif name == "foamsplash":
        pressure(0, 0.78, scale)
        pressure(fx.r(0.082, 0.145), 0.38, 1.38 * scale)
        bubbles(0.023, 1.55, 0.32, 1.43, 12.2, 478)
        spray(0.049, 1.59, 0.38)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "directory",
        type=Path,
        nargs="?",
        default=Path(__file__).resolve().parents[1] / "crossfire",
    )
    args = cli.parse_args()
    os.chdir(args.directory)
    Path("audio").mkdir(exist_ok=True)
    for i, (name, seconds, rms, peak) in enumerate(CUES):
        for take in (1, 2):
            fx.rng.bit_generator.state = np.random.default_rng(
                62040 + 10 * i + take
            ).bit_generator.state
            perform(name, take)
            fx.render(name + str(take), seconds, rms, peak)


if __name__ == "__main__":
    main()
