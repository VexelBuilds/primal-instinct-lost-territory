"""Shared world-space jaw socket and motion for catch, shake and release.

The simulation, survivor and skull evaluate these keys at the same time.
STOP is the end of the animal's recovery. At RELEASE the survivor's own
ballistic motion takes over from the socket with a continuous velocity.
"""

from math import sin, cos, atan2, asin
from bisect import bisect_right
import numpy as np
from geometry import ease, X, Y, Z

RELEASE = 2.02
STOP = 2.90

# Time, lateral excursion, height, reach in a frame based on the direction
# of the original attack, followed by their derivatives in metres/second.
# The animal first compresses both legs and then swings the neck in an arc.
_KEYS = (
    (-0.37, 0.00, 2.71, 4.46, 0.0, -2.1, 0.32),
    (-0.14, -0.04, 1.75, 4.71, 0.06, -5.8, 1.13),
    (0.0, 0.0, 1.18, 4.85, 0.10, -0.54, 0.45),
    (0.14, 0.01, 1.09, 4.86, -0.12, 0.0, -0.02),
    (0.31, -0.07, 1.54, 4.94, -0.91, 5.71, 0.99),
    (0.62, -0.37, 3.77, 5.08, -0.26, 6.04, -0.57),
    (0.88, 0.12, 4.81, 4.87, 4.42, 0.0, -0.31),
    (1.10, 1.23, 4.31, 4.78, 0.0, -0.76, 0.26),
    (1.25, 0.14, 4.70, 4.99, -10.6, 1.43, 0.0),
    (1.40, -1.05, 4.32, 4.84, 0.0, -2.0, 0.0),
    (1.53, -0.83, 4.18, 4.91, 0.0, -1.6, 0.0),
    (1.72, -1.68, 3.75, 4.67, 0.0, 0.0, 0.0),
    (1.865, -0.77, 4.17, 4.98, 11.30, 4.35, 1.22),
    (RELEASE, 0.91, 4.81, 4.90, 8.0, 3.0, 0.42),
    (2.185, 1.75, 5.05, 4.64, 0.0, 0.0, 0.0),
    (2.44, 1.11, 4.11, 4.88, -4.85, -4.5, 0.64),
    (2.67, 0.103, 3.06, 5.04, -1.84, -1.7, 0.0),
    (STOP, 0.0, 3.14, 5.03, 0.0, 0.0, 0.0),
)
_TIMES = tuple(row[0] for row in _KEYS)
_DATA = np.array(_KEYS)


def _path(g, age):
    i = max(0, min(len(_KEYS) - 2, bisect_right(_TIMES, age) - 1))
    a, b = _DATA[i], _DATA[i + 1]
    h = b[0] - a[0]
    u = max(0.0, min(1.0, (age - a[0]) / h))
    delta = b[1:4] - a[1:4]
    p = (
        a[1:4]
        + u * u * (3.0 - 2.0 * u) * delta
        + h * u * (1.0 - u) * ((1.0 - u) * a[4:] - u * b[4:])
    )
    v = (
        (6.0 * u * (1.0 - u) / h) * delta
        + (1.0 - u) * (1.0 - 3.0 * u) * a[4:]
        + u * (3.0 * u - 2.0) * b[4:]
    )
    p[0] *= g.grab_side
    v[0] *= g.grab_side
    # Accept the actual chest position, including slope and attack distance.
    # Preserve it at contact and smoothly take up the offset during the lift.
    x, y, z = g.grab_root
    a, b, d = g.grab_origin
    s, c = sin(g.grab_angle), cos(g.grab_angle)
    if age < 0.69:
        offset = np.array(
            [(a - x) * c - (d - z) * s, b - y - 1.18, (a - x) * s + (d - z) * c - 4.85]
        )
        w = min(1.0, max(0.0, age / 0.69))
        p += offset * (1.0 - w * w * (3.0 - 2.0 * w))
        v -= offset * (6.0 * w * (1.0 - w) / 0.69)
    return p, v


def _world(g, vec):
    s, c = sin(g.grab_angle), cos(g.grab_angle)
    a, b, d = vec
    return np.array([a * c + d * s, b, d * c - a * s])


def anchor(g, age):
    """World centre of the held survivor's upper torso."""
    return _world(g, _path(g, age)[0]) + g.grab_root


def velocity(g, age):
    """World-space derivative of the socket position, in metres per second."""
    return _world(g, _path(g, age)[1])


def _angles(g, p, v):
    lateral, height, reach = p
    heading = g.grab_angle + 0.313 * lateral + 0.010 * v[0]
    pitch = 0.183 - 0.155 * (height - 3.12) - 0.016 * v[1]
    roll = -0.106 * lateral - 0.007 * v[0]
    return heading, pitch, roll


def frame(g, age):
    """Jaw axes, in right / up / forward column order."""
    a, b, c = _angles(g, *_path(g, age))
    return (Y(a) @ Z(c) @ X(b))[:3, :3]


# Distances measured on the skinned teeth, relative to cranial joint 13.
# At this depth the opposing rows are ~0.28m apart with the jaw at 20.5°.
SOCKET = np.array([0.0, -0.439, 1.34])


def pose(g, age):
    """Socket, visible jaw basis, thorax basis and amount of jaw opening."""
    p, v = _path(g, age)
    a, b, c = _angles(g, p, v)
    skull = (Y(a) @ Z(c) @ X(b))[:3, :3]
    socket = _world(g, p) + g.grab_root
    neck = socket - skull @ SOCKET - g.grab_root
    # Orient the shoulder girdle into the swing. The neck continues that
    # rotation toward the skull, preserving the length of every vertebra.

    yaw = atan2(neck[0], neck[2])
    hip = 3.10 + 0.54 * ease(p[1], 1.13, 4.8)
    hip -= 0.122 * ease(-v[1], 0.0, 4.0) + 0.057 * ease(abs(v[0]), 4.0, 10.0)
    lean = 0.276 - asin(max(-0.69, min(0.69, (neck[1] - hip) / 3.77)))
    lean -= 0.019 * (p[1] - 2.48)
    bank = 0.40 * c
    thorax = (Y(yaw) @ Z(bank) @ X(lean))[:3, :3]
    # Separate the lower jaw for the catch. Hold a steady gap through the
    # shake, and unload the jaws just as the neck begins the follow-through.
    gap = 20.5 + 19.6 * (1.0 - ease(age, -0.115, 0.082))
    gap += 0.40 * sin(21.0 * age) * ease(age, 0.16, 0.65)
    gap += 20.7 * ease(age, 1.984, 2.132) - 30.5 * ease(age, 2.22, 2.65)
    return socket, skull, thorax, gap
