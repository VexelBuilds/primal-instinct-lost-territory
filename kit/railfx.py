"""Generate the eight original train foley cues with the local project environment."""

from pathlib import Path
import subprocess
import numpy as np
from scipy import signal
import imageio_ffmpeg

SR = 48000
TAU = 2 * np.pi
ROOT = Path(__file__).resolve().parents[1] / "crossfire" / "audio"
rng = np.random.default_rng(281204)


def norm(y):
    return y / np.sqrt(1e-10 + np.mean(y * y))


def air(t, a, b):
    return norm(
        signal.sosfilt(
            signal.butter(3, [a, b], btype="bandpass", fs=SR, output="sos"),
            rng.normal(size=len(t)),
        )
    )


def clock(seconds):
    return np.arange(round(seconds * SR)) / SR


def strike(t, at, ring):
    d = np.maximum(0, t - at)
    y = air(t, 91, 3000) * np.exp(-58 * d)
    for f, q, amp in ring:
        y += np.sin(TAU * f * d) * np.exp(-q * d) * amp
    return y * (t >= at) * (1 - np.exp(-1650 * d))


def save(name, y, loop=False, gain=0.19):
    wet = signal.sosfilt(signal.butter(2, 1700, fs=SR, output="sos"), y)
    channels = []
    for side in [-1, 1]:
        x = y.copy()
        for n, delay in enumerate([0.014, 0.039, 0.077, 0.106, 0.193, 0.242]):
            start = int((delay + side * 0.0025) * SR)
            x[start:] += (0.21 * 0.78**n) * wet[:-start]
        if loop:
            w = len(x) - SR * 2
            m = np.linspace(0, 1, w)
            x[:w] = x[:w] * m + x[-w:] * (1 - m)
            x = x[:-w]
        else:
            x[-4800:] *= np.linspace(1, 0, 4800)
        channels.append(x)
    y = np.tanh(gain * norm(np.column_stack(channels)))
    assert np.isfinite(y).all()
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-loglevel",
        "error",
        "-y",
        "-f",
        "f32le",
        "-ar",
        str(SR),
        "-ac",
        "2",
        "-i",
        "-",
        "-c:a",
        "libvorbis",
        "-q:a",
        "6",
        str(ROOT / (name + ".ogg")),
    ]
    subprocess.run(cmd, input=y.astype("<f4").tobytes(), check=True)
    print(name, len(y) / SR, round(np.sqrt(np.mean(y * y)), 3))


def render():
    t = clock(2.23)
    y = air(t, 270, 4200) * 0.22
    for j, f in enumerate([221.6, 276.3, 329.8, 369.2]):
        d = np.maximum(0, t - 0.015 * j)
        wobble = 0.048 * np.sin(19 * t + j) + 0.032 * air(t, 4, 23)
        p = (
            TAU
            * f
            * (d + 0.003 * np.exp(-61 * d) - 0.066 * np.maximum(t - 1.25, 0) ** 2)
            + wobble
        )
        y += np.tanh(1.8 * sum(np.sin(h * p) / h**0.82 for h in range(1, 10))) * (
            1 - np.exp(-32 * d)
        )
    save(
        "railhorn",
        y * (1 - np.exp(-55 * t)) * np.exp(-11 * np.maximum(0, t - 1.24)),
        gain=0.204,
    )
    ring = [
        (63, 22, 1.7),
        (147, 27, 1.3),
        (469, 23, 0.55),
        (1088, 14, 0.51),
        (1978, 14, 0.38),
        (3533, 29, 0.18),
    ]
    t = clock(0.47)
    save("railclack", strike(t, 0, ring) + 0.58 * strike(t, 0.081, ring), gain=0.153)
    t = clock(1.12)
    save(
        "railcouple",
        strike(t, 0, ring)
        + 1.36 * strike(t, 0.16, ring)
        + 0.53 * strike(t, 0.236, ring)
        + air(t, 1810, 7400) * 0.19 * np.exp(-4 * t),
    )
    t = clock(1.49)
    p = (
        TAU * (1186 * t + 42 * t * t - 88 * t**3)
        + 0.58 * np.sin(TAU * 6 * t)
        + 0.32 * air(t, 5, 44)
    )
    y = (np.sin(p) + 0.34 * np.sin(2.04 * p) + 0.15 * np.sin(3.07 * p)) * (
        0.38 + 0.25 * np.sin(28 * t) + 0.24 * air(t, 15, 80)
    )
    save(
        "railsqueal",
        (y + 0.32 * air(t, 490, 4800) + 0.34 * air(t, 47, 210))
        * np.sin(np.pi * t / 1.49) ** 0.86,
        gain=0.125,
    )
    t = clock(2.64)
    wreck = air(t, 22, 188) * np.exp(-1.5 * t) * 3
    for n in range(45):
        wreck += strike(
            t,
            rng.uniform(0.03, 1.84),
            [(f * rng.uniform(0.5, 1.43), q, a) for f, q, a in ring],
        ) * rng.uniform(0.18, 0.68)
    save("railwreck", wreck + air(t, 1400, 8100) * 0.64 * np.exp(-1.7 * t), gain=0.22)
    t = clock(2.12)
    p = TAU * 36 * t + 0.039 * np.sin(17 * t)
    motor = (
        air(t, 20, 86) * 0.6
        + air(t, 148, 530) * 0.29
        + air(t, 96, 820) * np.maximum(0, np.sin(p)) ** 5
    )
    motor += (
        np.sin(p)
        + 0.72 * np.sin(2 * p)
        + 0.35 * np.sin(4 * p)
        + 0.21 * np.sin(6 * p)
        + 0.12 * np.sin(13 * p)
    )
    save("railmotor", motor, True, gain=0.161)
    y = air(t, 96, 480) * 0.24
    for n in range(54):
        y += strike(t, rng.uniform(0.01, 2.08), ring) * rng.uniform(0.03, 0.27)
    save("railrattle", y, True, gain=0.131)
    y = air(t, 32, 91) + air(t, 150, 620) * 0.48 + air(t, 550, 4700) * 0.11
    save("railtunnel", y * (1 + 0.24 * np.sin(19 * t)), True, gain=0.146)


if __name__ == "__main__":
    render()
