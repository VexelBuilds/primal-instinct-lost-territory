"""Survey of the coast, settlement terraces, and the island road network."""

import numpy as np
from math import sin, cos
from pathlib import Path

SITES = (
    (86, 23, 3.6, "Motor pool"),
    (168, -50, 2.0, "Ferry terminal"),
    (88, -118, 4.5, "Lighthouse"),
    (-87, -119, 5.4, "Ranger lodge"),
    (-165, 46, 3.5, "Hydro plant"),
    (-90, 128, 3.2, "Field hospital"),
    (88, 129, 2.7, "Coast resort"),
    (3, 128, 4.8, "Radar station"),
)
# New districts are centred on the through road, with clear lay-bys.
REGIONS = (
    (275, 8, 4.0, "Fort Sentinel"),
    (254, 150, 3.0, "Fern Valley"),
    (115, 244, 4.0, "Helix Labs"),
    (-87, 295, 2.4, "Port Sol"),
    (-198, 177, 8.0, "Granite Pass"),
    (-331, 25, 1.5, "Blackwater"),
    (-262, -158, 3.0, "West Airfield"),
    (-79, -267, 3.8, "Hatchery"),
    (112, -274, 3.0, "Grand Resort"),
    (253, -165, 4.8, "Vault Nine"),
)

# Each point is the centre line. Passing lanes shared by both road directions.
ROADS = (
    (
        (-150, 8),
        (-150, -43),
        (-141, -71),
        (-118, -94),
        (-98, -102),
        (-51, -102),
        (-18, -109),
        (24, -109),
        (62, -102),
        (98, -102),
        (118, -96),
        (140, -78),
        (151, -55),
        (151, 30),
        (142, 62),
        (110, 105),
        (97, 112),
        (50, 112),
        (28, 108),
        (-39, 112),
        (-97, 112),
        (-121, 103),
        (-143, 72),
        (-150, 49),
        (-150, 8),
    ),
    ((23, 7.8), (151, 7.8)),
    ((-23, 7.8), (-150, 7.8)),
    ((-60, -102), (-60, 56), (-54, 78), (-54, 112)),
    ((60, -102), (60, 56), (54, 78), (54, 112)),
    (
        (-144, 68),
        (-107, 68),
        (-76, 59),
        (-24, 59),
        (3, 63),
        (30, 59),
        (76, 59),
        (107, 68),
        (139, 68),
    ),
    ((-60, -54), (-42, -74), (-26, -87), (25, -87), (44, -74), (60, -54)),
)
# Outer highway and short cross-island links. Each town has two portals.
ROADS += (
    (
        (275, 8),
        (319, 8),
        (328, 14),
        (329, 30),
        (313, 91),
        (299, 137),
        (288, 150),
        (254, 150),
        (217, 150),
        (203, 163),
        (187, 211),
        (161, 240),
        (151, 244),
        (115, 244),
        (77, 244),
        (57, 253),
        (17, 281),
        (-26, 295),
        (-87, 295),
        (-124, 295),
        (-148, 274),
        (-151, 218),
        (-159, 181),
        (-168, 177),
        (-198, 177),
        (-232, 177),
        (-262, 177),
        (-275, 153),
        (-289, 111),
        (-297, 39),
        (-299, 29),
        (-304, 25),
        (-331, 25),
        (-367, 25),
        (-373, 16),
        (-367, -53),
        (-335, -110),
        (-313, -148),
        (-298, -158),
        (-262, -158),
        (-226, -158),
        (-174, -198),
        (-147, -242),
        (-121, -267),
        (-79, -267),
        (-42, -267),
        (31, -282),
        (112, -274),
        (151, -274),
        (180, -235),
        (198, -182),
        (213, -165),
        (253, -165),
        (286, -165),
        (307, -148),
        (323, -104),
        (326, -39),
        (319, 8),
    ),
    ((151, 7.8), (275, 8), (371, 8)),
    ((-150, 7.8), (-233, 7.8), (-264, 25), (-304, 25)),
    ((-93, -102), (-112, -132), (-121, -165), (-141, -210), (-147, -242)),
    ((81, -102), (63, -152), (59, -213), (67, -253), (72, -278)),
    ((-54, 112), (-54, 191), (-40, 245), (-26, 295)),
    ((54, 112), (49, 165), (57, 220), (77, 244)),
    ((-226, -158), (-201, -127), (-179, -96), (-150, -43)),
    ((299, 137), (326, 111), (346, 71), (352, 8)),
    ((-118, 295), (-118, 318), (-112, 326), (-87, 326)),
    ((142, 62), (176, 98), (217, 150)),
    ((-141, 72), (-184, 97), (-222, 121), (-232, 149), (-232, 177)),
)
# Structural spans over water. The deck geometry and its collision share a tag.
BRIDGES = (
    (208, 7.89, 14, 4.35, 3.65),
    (-208, 7.8, 14, 4.35, 3.65),
    (-54, 177, 4.35, 14, 3.65),
)
PIERS = ((384, -2, 9, 1.8), (-87, 331, 1.8, 6))


def smooth(a):
    a = np.clip(a, 0, 1)
    return a * a * (3 - 2 * a)


def lanes(x, z, survey=False):
    x, z = np.broadcast_arrays(np.asarray(x, dtype="f4"), np.asarray(z, dtype="f4"))
    dist = np.full(x.shape, 1600.0, "f4")
    for road in ROADS:
        if survey and road[0] == (-54, 112):
            road = (road[0], (-54, 179), *road[2:])
        for (a, b), (c, d) in zip(road, road[1:]):
            dx, dz = c - a, d - b
            u = np.clip(((x - a) * dx + (z - b) * dz) / (dx * dx + dz * dz), 0.0, 1.0)
            dist = np.minimum(dist, (x - a - dx * u) ** 2 + (z - b - dz * u) ** 2)
    return np.sqrt(dist)


def clearance(x, z, survey=False):
    x, z = np.asarray(x), np.asarray(z)
    e = lanes(x, z, survey) - 4.25
    for a, b, h, _ in SITES:
        e = np.minimum(e, np.maximum(np.abs(x - a) - 15, np.abs(z - b) - 14))
    for a, b, _, _ in REGIONS:
        e = np.minimum(e, np.maximum(np.abs(x - a) - 32, np.abs(z - b) - 24))
    for a, b, w, d in (
        (-262, -194, 58, 13),
        (384, -2, 20, 4),
        (-87, 331, 8, 9),
        (-248, 176, 16, 10),
        (-351, 63, 5, 19),
        (254, -201, 13, 17),
    ):
        e = np.minimum(e, np.maximum(np.abs(x - a) - w, np.abs(z - b) - d))
    return np.minimum(e, np.maximum(np.abs(x) - 32, np.abs(z + 55) - 21))


def reach(x, z):
    u = x / 426.0
    v = z / 368.0
    return (
        (u * u + v * v) ** 0.5
        + 0.019 * sin(0.033 * x + 0.0115 * z)
        + 0.012 * sin(0.053 * z - 0.016 * x)
        + 0.014 * cos(0.0285 * z - 0.037 * x)
    )


def radius(x, z):
    return (
        np.hypot(x / 426.0, z / 368.0)
        + 0.019 * np.sin(0.033 * x + 0.0115 * z)
        + 0.012 * np.sin(0.053 * z - 0.016 * x)
        + 0.014 * np.cos(0.0285 * z - 0.037 * x)
    )


def edge(x, z, limit=1.004):
    if (375.0 < x <= 393.1 and abs(z + 2) < 1.85) or (
        325 < z <= 337.1 and abs(x + 87) < 1.85
    ):
        return x, z
    if abs(x) < 120 and abs(z) < 135 or reach(x, z) <= limit:
        return x, z
    # Project the excess onto the same gently scalloped waterline as the beach.
    lo, hi = 0.0, 1.0
    for _ in range(17):
        f = (lo + hi) * 0.5
        if reach(x * f, z * f) > limit:
            hi = f
        else:
            lo = f
    return x * lo, z * lo


def clumps(x, z):
    return (
        np.sin(0.34 * x + 0.11 * z)
        + np.sin(0.18 * z - 0.29 * x)
        + np.cos(0.75 * z + 0.24 * x)
    )


# River centre lines run beneath the stone spans, not across road approaches.
# The ferry, power plant and Blackwater jetty all have unobstructed launch water.
CHANNELS = (
    (
        (119, -158),
        (155, -141),
        (183, -115),
        (202, -83),
        (217, -52),
        (214, -32),
        (208, -12),
        (208, 30),
        (212, 45),
        (202, 71),
        (188, 91),
    ),
    (
        (-177, -63),
        (-199, -42),
        (-208, -19),
        (-208, 31),
        (-210, 46),
        (-205, 65),
        (-192, 84),
    ),
    (
        (36, 190),
        (6, 194),
        (-19, 188),
        (-39, 177),
        (-69, 177),
        (-98, 168),
        (-127, 154),
        (-158, 133),
        (-178, 112),
    ),
    ((-357, 59), (-360, 79), (-345, 96), (-348, 114), (-372, 134), (-400, 136)),
)


def dredge(x, z, bed, road):
    # Work on small windows of the one-metre grid. Blend the channel into
    # existing inlets, varying shoulder width and depth along the banks.
    limit = np.full_like(bed, 20.0)
    for course in CHANNELS:
        for (a, b), (c, d) in zip(course, course[1:]):
            cols = (x[0] >= min(a, c) - 20) & (x[0] <= max(a, c) + 20)
            rows = (z[:, 0] >= min(b, d) - 20) & (z[:, 0] <= max(b, d) + 20)
            window = np.ix_(rows, cols)
            dx, dz = c - a, d - b
            u, v = x[window] - a, z[window] - b
            f = np.clip((u * dx + v * dz) / (dx * dx + dz * dz), 0.0, 1.0)
            dist = np.hypot(u - f * dx, v - f * dz)
            limit[window] = np.minimum(limit[window], dist)
    waviness = 0.58 * np.sin(0.31 * x + 0.19 * z) + 0.35 * np.cos(0.47 * z - 0.12 * x)
    margin = limit + waviness
    amount = smooth((17 - margin) / 14)
    # Leave roads on dry land, except where a full-height deck carries traffic.
    spans = np.zeros_like(bed)
    for a, b, w, d, _ in BRIDGES:
        along, across = (abs(x - a), abs(z - b)) if w > d else (abs(z - b), abs(x - a))
        span = smooth((14 - along) / 4) * smooth((16 - across) / 9)
        spans = np.maximum(spans, span)
    amount *= np.maximum(spans, smooth((road - 4.4) / 9))
    # The foot of the ferry ramp and the River Hut stay dry.
    amount *= 1 - ((x > 155) * smooth((208 - x) / 4) * smooth((8 - abs(z + 50)) / 4))
    amount *= 1 - smooth((z - 40 + 11) / 4) * smooth((53 - z) / 4) * smooth(
        (15 - abs(x + 344)) / 5
    )
    floor = -3.55 + 0.33 * np.cos(0.14 * x + 0.091 * z) + 0.1 * waviness
    return bed + np.minimum(floor - bed, 0.0) * amount


def plateau(x, z, road, survey=False):
    r = radius(x, z)
    ridges = (
        np.sin(0.059 * x + 0.042 * z)
        + 0.68 * np.sin(0.13 * z - 0.034 * x)
        + 0.63 * np.cos(0.091 * x - 0.15 * z)
    )
    lumps = (
        0.23 * np.cos(0.38 * x + 0.11 * z)
        + 0.14 * np.sin(0.52 * z - 0.34 * x)
        + 0.09 * np.cos(0.77 * x + 0.8 * z)
    )
    bed = 4.65 + ridges * 1.16 + lumps
    for a, b, w, d, h in (
        (-103, -46, 23, 33, 13),
        (102, -36, 23, 29, 10),
        (-24, 89, 21, 12, 7),
        (98, 39, 23, 14, 6),
        (-5, -56, 25, 15, 18),
        (5, -145, 35, 14, 11),
        (-111, 37, 17, 17, -5.3),
        (36, 88, 21, 15, -5.1),
    ):
        bed += h * np.exp(-(((x - a) / w) ** 2) - ((z - b) / d) ** 2)
    # Preserve the shallows around the old island and add a second coastline.
    inner = (
        np.hypot(x / 213.0, z / 184.0)
        + 0.019 * np.sin(0.066 * x + 0.023 * z)
        + 0.012 * np.sin(0.106 * z - 0.032 * x)
        + 0.014 * np.cos(0.057 * z - 0.074 * x)
    )
    old_coast = (1.0 - inner) * 37 - 0.10
    beach = np.maximum(old_coast, (inner - 1.105) * 51.0)
    bed += (
        (beach - bed)
        * smooth((inner - 0.855) / 0.129)
        * (1.0 - smooth((inner - 1.107) / 0.12))
    )
    # Western massif, low swamp and quarter-circle caldera.
    for a, b, w, d, h in (
        (-207, 232, 49, 29, 29),
        (-236, 186, 26, 34, 22),
        (-257, 139, 18, 22, 14),
        (-144, 174, 25, 36, 14),
        (225, -207, 25, 21, 19),
        (238, 100, 34, 50, 12),
        (260, 203, 14, 29, 10),
        (-15, -228, 29, 28, 21),
        (120, -217, 31, 27, 12),
    ):
        bed += h * np.exp(-(((x - a) / w) ** 2) - ((z - b) / d) ** 2)
    bed += (0.24 * clumps(x, z) - bed - 0.1) * smooth(
        (58.0 - np.hypot(x + 349, z - 77)) / 24.0
    )
    # Sloping beaches give way to deep water. The last two metres are wadeable.
    coast = (1.0 - r) * 37 - 0.10
    bed = bed + (coast - bed) * smooth((r - 0.855) / 0.129)
    base = (
        3.71
        + 0.43 * np.sin(0.036 * x + 0.017 * z)
        + 0.36 * np.cos(0.053 * z - 0.015 * x)
    )
    bed += (base - bed) * smooth((13.0 - road) / 9.0)
    for a, b, h, _ in SITES:
        w = np.maximum(np.abs(x - a) - 13.9, np.abs(z - b) - 11.6)
        bed += (h - bed) * smooth(1.0 - w / 9.0)
    bed += (
        (np.clip(2.0 - (x - 182.0) * 0.10, 0.09, 2.0) - bed)
        * smooth((x - 178.0) / 4.0)
        * smooth((205.0 - x) / 3.0)
        * smooth((7.0 - np.abs(z + 50.0)) / 4.0)
    )
    for a, b, y, _ in REGIONS:
        width = np.maximum(np.abs(x - a) - 31, np.abs(z - b) - 24)
        bed += (y - bed) * smooth(1.0 - width / 12.0)
    # Service tunnel, airstrip, two beaches, granite cavern, low bog walkway.
    for a, b, y, w, d, blend in (
        (-262, -194, 3.0, 58, 13, 9),
        (254, -199, 4.8, 14, 17, 8),
        (-248, 177, 8.0, 17, 9, 8),
        (-351, 65, -0.12, 6, 17, 5),
        (383, -2, 0.27, 10, 4, 11),
        (-87, 331, 0.27, 7, 6, 7),
    ):
        bed += (y - bed) * smooth(
            1.0 - np.maximum(np.abs(x - a) - w, np.abs(z - b) - d) / blend
        )
    # The bog channel used to cut through the floor of Blackwater's
    # river hut. Keep the sill level and taper the approach to the jetty.
    pad = smooth((12 - np.abs(x + 344)) / 3) * smooth((9 - np.abs(z - 40)) / 2)
    path = smooth((6 - np.abs(x + 344)) / 3) * smooth((11 - np.abs(z - 40)) / 4)
    if not survey:
        bed += np.maximum(0, 1.5 - bed) * np.maximum(pad, path)
    for a, b, w, d, y in BRIDGES:
        g = np.maximum(np.abs(x - a) - w, np.abs(z - b) - d)
        bed += (y - bed) * smooth(1.0 - g / 5.0)
        # The deck is geometry. Underneath it is real water.
        mask = (np.abs(x - a) < w - 0.05) & (np.abs(z - b) < d - 0.05)
        bed = np.where(mask, -0.4, bed)
    bed += (
        (np.minimum(-0.85, bed) - bed)
        * smooth((x - 205) / 3.0)
        * smooth((232.0 - x) / 4.0)
        * smooth((25.0 - np.abs(z + 50.0)) / 7.0)
    )
    bed += (
        (np.minimum(-1.0, bed) - bed)
        * smooth((x - 393.0) / 2.0)
        * smooth((20.0 - np.abs(z + 2)) / 9.0)
    )
    bed += (
        (np.minimum(-1.0, bed) - bed)
        * smooth((z - 337.0) / 2.0)
        * smooth((26.0 - np.abs(x + 87)) / 12.0)
    )
    spine = (
        smooth((30.0 - np.abs(x)) / 9.0)
        * smooth((-z - 47.0) / 13.0)
        * smooth((z + 76.0) / 10.0)
    )
    bed += spine * (np.maximum(bed, 23.0 + 2.0 * np.sin(0.3 * x) - 0.22 * x) - bed)
    if survey:
        return bed
    # Deepen tidal pools without moving the waterline away from the docks.
    bed -= smooth((-bed - 0.12) / 1.5) * 1.5 * smooth((3.5 + bed) / 1.5)
    return dredge(x, z, bed, road)


CENTER = 448
AXIS = np.arange(-CENTER, CENTER + 1, dtype="f4")
N = len(AXIS)
X, Z = np.meshgrid(AXIS, AXIS)
_cache = Path(__file__).with_name("island.npz")
if __name__ == "__main__" or not _cache.exists():
    LANE = lanes(X, Z)
    BED = plateau(X, Z, LANE).astype("f4")
    np.savez_compressed(_cache, bed=BED, road=np.minimum(LANE, 26).astype("f2"))
else:
    with np.load(_cache) as data:
        LANE = data["road"].astype("f4")
        BED = data["bed"]


def scour(bed, x, z, spans):
    """Deepen existing pools without changing the dry mask or pier foundations."""
    depth = -bed
    cut = smooth((depth - 1.6) / 1.65) * smooth((9.4 - depth) / 5.7)
    for a, b, w, d, *_ in spans:
        gap = np.maximum(abs(x - a) - w, abs(z - b) - d)
        cut *= smooth((gap - 0.8) / 5)
    return (bed - cut * (2.39 + 0.31 * np.cos(x * 0.31 + z * 0.21))).astype("f4")


# The stored elevation survey is unchanged. Collision and rendering share
# this derived riverbed even when the survey is rebuilt from scratch.
BED = scour(BED, X, Z, BRIDGES + PIERS)


def sample(x, z, grid):
    i = np.clip(np.asarray(x) + CENTER, 0, N - 1.001)
    j = np.clip(np.asarray(z) + CENTER, 0, N - 1.001)
    a, b = i.astype("i4"), j.astype("i4")
    u, v = i - a, j - b
    return np.where(
        u + v <= 1,
        grid[b, a] * (1 - u - v) + u * grid[b, a + 1] + v * grid[b + 1, a],
        grid[b + 1, a + 1] * (u + v - 1)
        + grid[b, a + 1] * (1 - v)
        + grid[b + 1, a] * (1 - u),
    )


def blend(x, z, h):
    fac = smooth((np.maximum(np.abs(x), np.abs(z)) - 42.0) / 13)
    out = sample(x, z, BED)
    # Grade the route up from the river, with smooth shoulders.
    shoulder = smooth((np.abs(x) - 21.25) / 12.5) * smooth(
        (6.1 - np.abs(z - 7.8)) / 2.4
    )
    return h + (out - h) * (fac + (1 - fac) * shoulder)


def outer(x, z, grid):
    a, b = max(0.0, min(N - 1.001, x + CENTER)), max(0.0, min(N - 1.001, z + CENTER))
    i, j = int(a), int(b)
    k = i + j * N
    u, v = a - i, b - j
    if u + v <= 1:
        return grid[k] * (1 - u - v) + grid[k + 1] * u + grid[k + N] * v
    return grid[k + N + 1] * (u + v - 1) + grid[k + 1] * (1 - v) + grid[k + N] * (1 - u)


_H = memoryview(BED.ravel())
_L = memoryview(LANE.ravel())


def ground(x, z):
    return outer(x, z, _H)


def road(x, z):
    return outer(x, z, _L)
