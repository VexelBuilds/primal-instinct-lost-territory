"""Collision and render layout shared by the mine's approach roads and gantries.

Local +X points along the deck, +Z points out of the ladder side. All distances
are metres. Platforms and solids are oriented half-extents in those axes.
"""

from math import atan2, sin, cos, hypot, pi
from land import ground

BRIDGE = (-0.5, -24.5, hypot(49.0, 17.0) / 2, 1.60, atan2(17.0, 49.0), 7.60)
LOOKOUT = (8.0, 18.0, 3.25, 2.25, pi + 0.17, 6.60)
PLATFORMS = [BRIDGE, LOOKOUT]
ENTRIES = [(-22.0, -8.50, 21.0), (0.0,)]
BENTS = (-23.75, -8.50, 1.25, 22.74)
GAP = 0.69
LADDERS = []
SOLIDS = []
RAILS = []
LOADS = []


def locate(deck, u, v):
    x, z, _, _, a, _ = deck
    return x + u * cos(a) - v * sin(a), z + u * sin(a) + v * cos(a)


def solid(deck, u, v, hw, hd, lo, hi, rot=0.0):
    SOLIDS.append((*locate(deck, u, v), hw, hd, deck[4] + rot, lo, hi))


for deck, gates in zip(PLATFORMS, ENTRIES):
    _, _, w, d, a, h = deck
    spans = []
    for u in gates:
        LADDERS.append((*locate(deck, u, d), sin(a), -cos(a), h))
        solid(deck, u, d - 0.055, 0.375, 0.055, -1.0, h - 0.025)
    for lo, hi in zip([-w] + [u + GAP for u in gates], [u - GAP for u in gates] + [w]):
        spans.append(((lo + hi) / 2, d, (hi - lo) / 2, 0.0))
    spans.extend([(0.0, -d, w, 0.0), (-w, 0.0, d, pi / 2), (w, 0.0, d, pi / 2)])
    RAILS.append(spans)
    for u, v, r, theta in spans:
        solid(deck, u, v, r, 0.036, h - 0.05, h + 1.08, theta)

for u in BENTS:
    solid(BRIDGE, u, 0.0, 1.04, 1.34, -1.0, BRIDGE[5] - 0.12)
for sign in (-1.0, 1.0):
    solid(LOOKOUT, 2.84 * sign, 0.0, 0.19, 2.0, -1.0, LOOKOUT[5] - 0.12)


def load(x, z, angle, style):
    if style < 4:
        w, d, h = 2.93, 1.16, 2.44
    else:
        w, d, h = 1.25, 0.69, 1.68 if style == 4 else 1.41
    corners = [
        ground(*locate((x, z, w, d, angle, h), u, v)) for u in (-w, w) for v in (-d, d)
    ]
    low = min(corners) - 0.24
    base = max(-0.15, max(corners) - 0.24)
    LOADS.append((x, z, w, d, angle, base, h, style, low))
    SOLIDS.append((x, z, w, d, angle, low, base + h))


load(-21.0, -12.0, 1.46, 0)
load(21.0, 3.0, 1.28, 1)
load(-15.0, 15.0, -0.49, 2)
load(-18.0, 3.0, 1.69, 4)
load(20.0, -7.0, 1.35, 5)
load(-11.0, -21.0, -0.30, 4)
load(7.0, 10.0, 0.06, 4)
load(-9.0, 11.0, -0.17, 5)
load(10.0, -12.0, 0.18, 4)
load(-4.0, -32.0, 1.41, 5)

# Abandoned supply drops beside the old jungle routes.
for x, z, theta in [
    (-28, -24, 0.28),
    (-33, 1, 1.29),
    (-24, 23, -0.77),
    (1, 26, 0.16),
    (26, 28, 0.67),
    (27, 11, -0.25),
    (32, -9, 1.38),
    (27, -21, 0.55),
]:
    load(x, z, theta, 4)

TOWER = 10
FENCE = 1


def cargo_id(i):
    return i if i < 10 else i + 1


TIMBER = {cargo_id(i): box for i, box in enumerate(LOADS) if box[7] >= 4}
