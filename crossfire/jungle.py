"""Procedural rainforest shared by the renderer and the encounter.

Trees have a solid basal trunk. The radius of each cover clump describes its
dense interior; longer outer leaves overlap the lower undergrowth.
"""

import numpy as np
import land
import expansion, island

machine = np.array(
    [
        (8, 18, 4.9),
        (-21.81, -30.2, 2.7),
        (-9.05, -25.77, 2.7),
        (18.82, -16.11, 2.7),
        (-21, -12, 3.65),
        (21, 3, 3.65),
        (-15, 15, 3.65),
        (4, -33, 3.65),
        (-18, 3, 2.5),
        (20, -7, 2.5),
        (-9, -21, 2.5),
        (7, 10, 2.5),
        (-9, 11, 2.5),
        (10, -12, 2.5),
        (-4, -32, 2.5),
    ]
)


def clearance(x, z):
    x, z = np.asarray(x), np.asarray(z)
    u = np.clip(((x + 25) * 49 + (z + 33) * 17) / (49 * 49 + 17 * 17), 0.0, 1.0)
    free = np.hypot(x + 25 - 49 * u, z + 33 - 17 * u) - 3.5
    for a, b, r in machine:
        free = np.minimum(free, np.hypot(x - a, z - b) - r)
    return free


def below_rim(x, z):
    v = np.clip((np.abs(x - 1) - 29.0) / 9.0, 0.0, 1.0)
    return z >= -35.0 - 10.0 * v * v * (3 - 2 * v)


def distribution():
    rng = np.random.default_rng(564)
    x = rng.uniform(-54.0, 54.0, 6200)
    z = rng.uniform(-51.0, 45.0, len(x))
    h = land.height(x, z, original=True)
    clearance_map = clearance(x, z)
    eligible = (
        below_rim(x, z)
        & (h > 0.22)
        & (clearance_map > 0.25)
        & ((np.abs(x) > 19) | (z > 14) | (z < -35.8))
    )
    woods = eligible & ((np.abs(x) > 7) | (z > -36))
    # Thin the skyline in front of the falls.
    woods &= (np.abs(x) > 15) | (z > -35) | (rng.uniform(size=len(x)) > 0.92)
    trees = []
    species = []
    for a, b in zip(x[woods], z[woods]):
        if any((a - c) ** 2 + (b - d) ** 2 < 4.55**2 for c, d, _ in trees):
            continue
        kind = int(rng.uniform() > 0.34)
        s = rng.uniform(0.7, 1.24)
        trees.append((float(a), float(b), s * (0.245 if kind == 0 else 0.474)))
        species.append((kind, s))
    dense = [
        (-16.75, -4.9),
        (16.45, -5.2),
        (-16.5, 5.9),
        (16.95, 4.1),
        (-3.1, 11.85),
        (3.1, 11.85),
        (-18.65, -17.9),
        (18, -21),
        (-13.5, -28.0),
        (11.0, -29.2),
        (-12.2, 8.8),
    ]
    cover = []
    candidates = (
        below_rim(x, z)
        & (h > 0.075)
        & (clearance_map > 0)
        & (np.abs(x) < 47.5)
        & (z > -44.0)
        & (z < 38.5)
    )
    for a, b in dense + list(zip(x[candidates], z[candidates])):
        if len(cover) >= 100:
            break
        if land.ground(a, b) < 0.01:
            continue
        if any((a - c) ** 2 + (b - d) ** 2 < (1.5 + r) ** 2 for c, d, r in trees):
            continue
        if any((a - c) ** 2 + (b - d) ** 2 < 5.65**2 for c, d, r in cover):
            continue
        cover.append((float(a), float(b), rng.uniform(1.12, 1.39)))
    return trees, species, cover


TREES, SPECIES, BUSHES = distribution()


def clip_outposts(rows):
    points = np.array(rows)
    return (expansion.clearing(points[:, 0], points[:, 1]) > 0.41) & (
        island.sample(points[:, 0], points[:, 1], island.LANE) > 4.8
    )


_keep = clip_outposts(TREES)
# Keep the helicopter's lift corridor and orbiting extraction camera clear.
for _i, (_x, _z, _r) in enumerate(TREES):
    if (
        -35 < _x < -17
        and -39 < _z < -18
        and (_x + 27) ** 2 + (_z + 29.9) ** 2 < 8.56**2
    ):
        _keep[_i] = False
TREES, SPECIES = (
    [r for r, k in zip(TREES, _keep) if k],
    [r for r, k in zip(SPECIES, _keep) if k],
)
BUSHES = [r for r, k in zip(BUSHES, clip_outposts(BUSHES)) if k]


def planting():
    rng = np.random.default_rng(12675)

    def mixed(x, z, s):
        a = rng.uniform(0.0, 6.283, len(x))
        x, z, s = np.asarray(x), np.asarray(z), np.asarray(s)
        # Terrain gradient per instance so buttresses follow uneven slopes.
        dx = land.height(x + 0.5, z) - land.height(x - 0.5, z)
        dz = land.height(x, z + 0.5) - land.height(x, z - 0.5)
        return np.column_stack(
            [
                x,
                land.height(x, z),
                z,
                s,
                np.cos(a),
                np.sin(a),
                rng.uniform(0.79, 1.2, len(x)),
                rng.uniform(0.0, 6.28, len(x)),
                dx,
                dz,
            ]
        ).astype("f4")

    result = {}
    for idx, name in enumerate(["palm", "fig"]):
        samples = [
            (x, z, s) for (x, z, r), (kind, s) in zip(TREES, SPECIES) if idx == kind
        ]
        result[name] = mixed(*zip(*samples))
    x, z, r = np.array(BUSHES).T
    result["cover"] = mixed(x, z, r / 1.25)
    for name, n, lo, hi in [
        ("plantain", 2620, 0.43, 1.22),
        ("fern", 5100, 0.4, 1.02),
        ("grass", 27600, 0.24, 0.79),
    ]:
        x = rng.uniform(-51.0, 51.0, n)
        z = rng.uniform(-48.0, 42.0, n)
        y = land.height(x, z)
        clr = clearance(x, z)
        # Leave some open lanes and meanders between patches of vegetation.
        patch = (
            np.cos(0.55 * z + 0.18 * x)
            + np.sin(0.57 * x - 0.32 * z)
            + np.sin(1.4 * z + 1.7 * x) * 0.42
        )
        if name == "plantain":
            choose = (
                (clr > -0.2)
                & (y > 0.05)
                & (patch > -0.32)
                & ((np.abs(x) > 17) | (z > 11) | (z < -31))
            )
        elif name == "fern":
            choose = (clr > -1.0) & (y > 0.01) & (patch > -0.58)
        else:
            choose = (y > -0.056) & ((patch > -0.74) | (y < 0.55))
        choose &= below_rim(x, z) & (
            expansion.clearing(x, z) > (-0.41 if name == "grass" else 0.0)
        )
        choose &= island.sample(x, z, island.LANE) > 4.05
        result[name] = mixed(x[choose], z[choose], rng.uniform(lo, hi, choose.sum()))
    return result
