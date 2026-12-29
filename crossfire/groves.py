"""Outer-island habitat and the instances shared by rendering and collision.

Closed-canopy fig stands occupy ridges, while palms and young trees cluster
on low ground. All locations are deterministic, including those out of view.
"""

from functools import lru_cache
from math import floor
from pathlib import Path

import numpy as np

import island
import land


def _samples(rng, spacing, jitter):
    # Vary the local spacing without forming conspicuous rows of trunks.
    x, z = np.meshgrid(np.arange(-441.0, 442, spacing), np.arange(-388.0, 389, spacing))
    x = x.ravel() + rng.uniform(-jitter, jitter, x.size)
    z = z.ravel() + rng.uniform(-jitter, jitter, z.size)
    mask = (
        ((np.abs(x) >= 51) | (np.abs(z) >= 45)) & (np.abs(x) < 441) & (np.abs(z) < 388) & (np.hypot(x/443,z/389)<1.01)
    )
    x, z = x[mask], z[mask]
    return x, z


def _growth(x, z):
    # Distinct swaths of open ground between the wooded ridges.
    return (
        0.57 * np.sin(x * 0.073 + z * 0.137)
        + 0.48 * np.cos(x * 0.118 - z * 0.069)
        + 0.31 * np.cos(z * 0.178 + x * 0.264)
        + 0.22 * np.sin(x * 0.58 + np.cos(0.9 * z))
    )


@lru_cache(maxsize=1)
def _survey():
    # Bake-only pre-channel planting survey. Preserve seed counts and wind
    # phases in distant stands when a river removes trees upstream.
    x, z = island.X, island.Z
    return island.plateau(x, z, island.lanes(x, z, survey=True), survey=True).astype("f4")


def _heights(x, z, survey=True):
    heights = island.sample(x, z, _survey() if survey else island.BED)
    quarry = (np.abs(x) < 56) & (np.abs(z) < 56)
    heights[quarry] = [
        land.ground(a, b) for a, b in zip(x[quarry].tolist(), z[quarry].tolist())
    ]
    return heights.astype("f4")


def _clearance(x, z):
    free = island.clearance(x, z, survey=True)
    # Beach approaches from the hydro plant and ferry terminal.
    return np.minimum(
        free,
        np.minimum(
            np.maximum(np.abs(z + 50) - 3, 167 - x),
            np.maximum(np.abs(z - 46) - 3, x + 165),
        ),
    )


def _stands():
    rng = np.random.default_rng(374178)
    x, z = _samples(rng, 4.44, 1.98)
    y, free = _heights(x, z), _clearance(x, z)
    growth = _growth(x, z)
    coast = np.clip((3.2 - y) * 0.7, 0.0, 1.0)
    palms = rng.random(len(x)) < (
        0.20 + 0.78 * coast + 0.18 * np.sin(0.16 * x - 0.07 * z)
    )
    scale = rng.uniform(0.61, 1.22, len(x)) + growth * 0.085
    young = (rng.random(len(x)) < 0.22) & palms & (free > 2.0)
    scale[young] *= 0.63
    density = 0.66 + 0.48 * growth - 0.19 * coast
    chosen = (y > 0.52) & (free > 1.08 + 0.28 * scale) & (rng.random(len(x)) < density)
    trees, species, occupied = [], [], {}
    for a, b, p, s in zip(
        x[chosen].tolist(),
        z[chosen].tolist(),
        palms[chosen].tolist(),
        scale[chosen].tolist(),
    ):
        i, j = floor(a / 4), floor(b / 4)
        if any(
            (a - u) ** 2 + (b - v) ** 2 < 6.75
            for r in (i - 1, i, i + 1)
            for t in (j - 1, j, j + 1)
            for u, v in occupied.get((r, t), ())
        ):
            continue
        occupied.setdefault((i, j), []).append((a, b))
        trees.append((a, b, s * (0.245 if p else 0.474)))
        species.append((p, s))
    x, z = _samples(rng, 5.45, 2.43)
    y, free = _heights(x, z), _clearance(x, z)
    viable = (
        (y > 0.67)
        & (free > 1.57)
        & (rng.random(len(x)) < 0.40 + _growth(x, z) * 0.23 + 0.21 * (free < 4.0))
    )
    cover, cells = [], {}
    for a, b, radius in zip(
        x[viable].tolist(),
        z[viable].tolist(),
        rng.uniform(1.13, 1.38, viable.sum()).tolist(),
    ):
        i, j = floor(a / 4), floor(b / 4)
        if any(
            (a - u) ** 2 + (b - v) ** 2 < 3.64
            for r in (i - 1, i, i + 1)
            for t in (j - 1, j, j + 1)
            for u, v in occupied.get((r, t), ())
        ):
            continue
        cover.append((a, b, radius))
        for i in range(floor((a - radius) / 4), floor((a + radius) / 4) + 1):
            for j in range(floor((b - radius) / 4), floor((b + radius) / 4) + 1):
                cells.setdefault((i, j), []).append((a, b, radius * radius))
    return trees, species, cover, cells


_path=Path(__file__).with_name('woods.npz')
if __name__=='__main__' or not _path.exists():
    TREES,SPECIES,BUSHES,_cover=_stands()
    np.savez_compressed(_path,trees=np.asarray(TREES),species=np.asarray(SPECIES),cover=np.asarray(BUSHES))
else:
    with np.load(_path) as _cache:
        TREES=[tuple(v) for v in _cache["trees"].tolist()]
        SPECIES=[(bool(a),s) for a,s in _cache["species"].tolist()]
        BUSHES=[tuple(v) for v in _cache["cover"].tolist()]

def _dry(x, z):
    # No collision, concealment or standing vegetation below the waterline
    # or on the new road approach. Preserve survey order for tree damage IDs.
    approach = (abs(x + 47) < 17) & (abs(z - 212) < 36)
    return (island.sample(x, z, island.BED) > 0.45) & (
        ~approach | (island.sample(x, z, island.LANE) > 4.8)
    )


_all_trees, _all_species, _all_cover = TREES, SPECIES, BUSHES
_tree_mask = _dry(*np.asarray(TREES).T[:2])
_cover_mask = _dry(*np.asarray(BUSHES).T[:2])
TREES = [tree for tree, keep in zip(TREES, _tree_mask) if keep]
SPECIES = [kind for kind, keep in zip(SPECIES, _tree_mask) if keep]
BUSHES = [plant for plant, keep in zip(BUSHES, _cover_mask) if keep]
_cover = {}
for a, b, radius in BUSHES:
    for i in range(floor((a - radius) / 4), floor((a + radius) / 4) + 1):
        for j in range(floor((b - radius) / 4), floor((b + radius) / 4) + 1):
            _cover.setdefault((i, j), []).append((a, b, radius * radius))


def in_bush(x, z):
    return any(
        (x - a) ** 2 + (z - b) ** 2 < r2
        for a, b, r2 in _cover.get((floor(x / 4), floor(z / 4)), ())
    )


def planting():
    rng = np.random.default_rng(51839)
    # Sample clearance and slope once at one-metre intervals for the small
    # understory plants. Trunks and concealment use the exact tests above.
    gx, gz = np.meshgrid(
        np.arange(-444, 445, dtype="f4"), np.arange(-390, 391, dtype="f4")
    )
    gy = _heights(gx.ravel(), gz.ravel()).reshape(gx.shape)
    dz, dx = np.gradient(gy)
    clear = _clearance(gx.ravel(), gz.ravel()).reshape(gx.shape)

    def mix(x, z, s):
        x, z = np.array(x), np.array(z)
        i, j = np.rint(x + 444).astype("i4"), np.rint(z + 390).astype("i4")
        a = rng.uniform(0.0, 6.283, len(x))
        return np.column_stack(
            (
                x,
                _heights(x, z),
                z,
                s,
                np.cos(a),
                np.sin(a),
                rng.uniform(0.78, 1.21, len(x)),
                rng.uniform(0.0, 6.28, len(x)),
                dx[j, i],
                dz[j, i],
            )
        ).astype("f4")

    output = {}
    for name, palm in (("fig", False), ("palm", True)):
        output[name] = mix(
            *zip(*[(x, z, s) for (x, z, r), (p, s) in zip(_all_trees, _all_species) if p == palm])
        )
    x, z, r = np.asarray(_all_cover).T
    output["cover"] = mix(x, z, r / 1.25)
    for name, spacing, lo, hi, pref in (
        ("plantain", 2.00, 0.49, 1.25, 0.72),
        ("fern", 1.51, 0.45, 1.19, 0.46),
        ("grass", 0.71, 0.32, 0.93, 0.29),
    ):
        x, z = _samples(rng, spacing, spacing * 0.65)
        i, j = np.rint(x + 444).astype("i4"), np.rint(z + 390).astype("i4")
        dx0, dz0 = x - gx[j, i], z - gz[j, i]
        y = gy[j, i] + dx0 * dx[j, i] + dz0 * dz[j, i]
        margin = clear[j, i]
        patch = (
            np.sin(0.42 * x + 0.76 * z)
            + np.cos(0.83 * x - 0.45 * z)
            + 0.62 * np.cos(1.0 * z + 1.49 * x)
        )
        verge = np.clip((3.7 - margin) / 3.3, 0.0, 1.0)
        growth = _growth(x, z)
        if name == "grass":
            mask = patch + 0.77 * verge - 0.72 * growth > -1.08
        else:
            mask = patch + 0.59 * verge + 1.05 * growth > (
                -0.23 if name == "plantain" else -0.61
            )
        take = mask & (margin > pref) & (y > 0.48)
        # Preserve density in the inner reserve and beside the highway.
        # Outside, the north and east forests are thicker than the low scrub.
        sparse=np.maximum(abs(x)/224,abs(z)/193)>1.
        deep=(margin > 4.) & ((x-254)**2+(z-150)**2>85**2)
        irregular=((np.arange(len(x))*17117)%37277)/37277.
        take &= ~(sparse & deep & (irregular>(.30 if name=="grass" else .6)))
        size = rng.uniform(lo, hi, take.sum()) * (
            1 + np.clip(patch[take], -0.75, 1.0) * 0.18
        )
        rows = mix(x[take], z[take], size)
        output[name] = rows[rows[:, 1] > 0.45]
    # Reproject after *all* random draws. A negative height marks a seed
    # reserved for the outer forests but omitted from the central island.
    live = _heights(gx.ravel(), gz.ravel(), False).reshape(gx.shape)
    dz, dx = np.gradient(live)
    difference = island.BED - _survey()
    for name, rows in output.items():
        x, z = rows[:, 0], rows[:, 2]
        i, j = np.rint(x + 444).astype("i4"), np.rint(z + 390).astype("i4")
        moving = island.sample(x, z, difference) != 0
        rows[moving, 1] = _heights(x[moving], z[moving], False)
        rows[:, 8], rows[:, 9] = dx[j, i], dz[j, i]
        if name in ("palm", "fig"):
            mask = _tree_mask[np.asarray(_all_species)[:, 0] == (name == "palm")]
        elif name == "cover":
            mask = _cover_mask
        else:
            mask = _dry(x, z)
        rows[~mask, 1] = -1
    return output
