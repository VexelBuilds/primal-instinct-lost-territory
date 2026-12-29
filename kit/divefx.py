"""Render stereo dive effects using the existing local river foley tools."""

import os
import sys
from pathlib import Path

import huntfx as fx
import numpy as np
from marinefx import bubbles


def current():
    duration = 12.0
    t = fx.T(duration)
    # Passing crests modulate low-frequency turbulence in both ears. The
    # shallower hiss on either side moves independently of this pressure.
    swell = fx.e(t, [0.58, 1, 0.67, 0.92, 0.58, 1.05, 0.81, 0.58])
    fx.add(0, fx.wind(t, 49, 143) * swell, 0.61, 0, 0)
    for side in (-1, 1):
        surge = np.clip(swell + 0.22 * fx.drift(t, 1.8), 0.25, 1.35)
        fx.add(0, fx.wind(t, 95, 321) * surge, 0.36, side * 0.83, 0)
        fx.add(0, fx.wind(t, 337, 1260) * surge**2, 0.11, side * 0.77, 0)
    for at in (0.45, 2.9, 4.7, 8.6, 10.3):
        bubbles(at, fx.r(0.65, 1.6), fx.r(0.014, 0.062), 1.9, 8, 55)
    fx.render("current", duration, -28.0, -12.2)


def exhale():
    t = fx.T(1.12)
    air = fx.wind(t, 89, 495) + 0.26 * fx.wind(t, 470, 1520)
    fx.add(0, air * fx.bump(t, 0.036, 0.28), 0.6, 0, 0.03)
    bubbles(0.015, 0.54, 0.35, 5, 16, 59)
    bubbles(0.095, 0.95, 0.36, 2.2, 8.2, 160)
    bubbles(0.33, 0.77, 0.21, 1.2, 5.5, 156)
    fx.render("bubbles", 1.12, -23.5, -8.9)


if __name__ == "__main__":
    os.chdir(
        sys.argv[1]
        if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1] / "crossfire"
    )
    Path("audio").mkdir(exist_ok=True)
    current()
    exhale()
