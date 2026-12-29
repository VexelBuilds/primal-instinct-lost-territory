"""Outer island survey. Land and wheel contacts use the same triangles as the GPU."""

from math import cos, floor, pi, sin

import island
import frontiers
import railway
import navigation as nav
import numpy as np

CENTRES = ((0, -870), (870, 0), (0, 870), (-870, 0))
NAMES = (
    "Northern Mountains",
    "Volcanic Highlands",
    "Bone Valley",
    "Dead City",
    "International Airport",
    "Military Exclusion Zone",
    "Blackwater Delta",
    "Offshore Research",
    "Nesting Grounds",
    "The Redwoods",
    "Underground Complex",
    "Forgotten Park",
)
SITES = [
    (x, z + offset, NAMES[i * 3 + j])
    for i, (x, z) in enumerate(CENTRES)
    for j, offset in enumerate((-202, 0, 202))
]
EXT_SITES = frontiers.SITES
CENTRES = (*CENTRES, *((x,z) for x,z,_ in EXT_SITES))
# Existing area IDs and tags remain stable, including the return-to-fort entry.
_zones = {(round(x/870), round(z/870)): i for i,(x,z) in enumerate(CENTRES)}
ext_tick = frontiers.tick
ext_action = frontiers.action
TINT = (
    "Mist",
    "Embers",
    "Ivory",
    "Metro",
    "Runway",
    "Sector",
    "Delta",
    "Marine",
    "Nursery",
    "Canopy",
    "Transit",
    "Parade",
)
active = False
loaders = []
grids = []
towns = []
roofs = []
breakables = {}
cover = {}
old_bush = nav.in_bush


def indoors(x, y, z):
    return (
        active
        and outer(x, z)
        and any(
            y < top and abs(x - u) < w and abs(z - v) < d for u, v, w, d, top in roofs
        )
    )


def foliage(x, z):
    if not outer(x, z):
        return old_bush(x, z)
    return any(
        (x - a) ** 2 + (z - b) ** 2 < r * r
        for a, b, r in cover.get((floor(x / 5), floor(z / 5)), ())
    )


def trunk_ids(label, plants, offset=0):
    if label == "cover":
        for x, y, z, s, *_ in plants.tolist():
            r = 0.82 * s
            for i in range(floor((x - r) / 5), floor((x + r) / 5) + 1):
                for j in range(floor((z - r) / 5), floor((z + r) / 5) + 1):
                    cover.setdefault((i, j), []).append((x, z, r))
    if label not in ("palm", "fig"):
        return None
    tags = np.arange(len(plants), dtype="i4") + offset + (500000 if label == "palm" else 600000)
    for (x, y, z, s, *_), tag in zip(plants.tolist(), tags.tolist()):
        if s<=0:continue
        width = (0.24 if label == "palm" else 0.44) * s
        nav.add(x, z, width, width, 0, y, y + 6 * s, True, tag)
    return tags


old_ground, old_road, old_edge, old_reach = (
    island.ground,
    island.road,
    island.edge,
    island.reach,
)


def zone(x, z):
    return _zones.get((round(x/870), round(z/870)), -1)


def grid(i):
    # Cold islands are generated on their first physical or visual query.
    if grids[i] is None:
        grids[i] = frontiers.survey(i-4)
    return grids[i]


# These spans follow the road grid across the two Blackwater distributaries.
# Terrain, deck geometry and navigation use the same centre lines in metres.
CROSSINGS = (-294, -202, 0, 202, 294)
SPAN = 24.0
SHOULDER = 4.8


def channels(v):
    return (
        np.maximum(64, 76 + 21 * np.sin(v * 0.026)),
        np.maximum(-104, np.minimum(-64, -82 - 25 * np.cos(v * 0.019))),
    )


def delta(h, u, v):
    # Carve after road grading. Otherwise the flat road mask dams each river
    # twice per district, trapping even shallow-draft boats between roads.
    east, west = channels(v)
    for crossing in CROSSINGS:
        a, b = channels(crossing)
        distance = abs(v - crossing)
        ease = island.smooth((19 - distance) / 12)
        east += (a - east) * ease
        west += (b - west) * ease
        approach = island.smooth((15 - distance) / 9)
        apron = island.smooth((35 - np.minimum(abs(u - a), abs(u - b))) / 7)
        h += (4 - h) * approach * apron
    bank = np.minimum(abs(u - east), abs(u - west))
    # The recorder lies inside this bend. Keep the launch and recovery
    # line navigable when players head directly north from the wreck.
    cove = np.hypot((u - 91) * 0.76, np.maximum(0, abs(v + 163) - 19))
    cut = island.smooth((20 - np.minimum(bank, cove)) / 15)
    bed = -3.84 + 0.36 * np.cos(v * 0.047 + u * 0.014)
    return h + (bed - h) * cut


def spans(box, x, z):
    for offset in CROSSINGS:
        dz = CENTRES[2][1] + offset - z
        if abs(dz) > 100:
            continue
        for centre in channels(offset):
            dx = float(centre) - x
            nav.province.DELTA_SPANS.append((dx + x, dz + z, SPAN, SHOULDER))
            box(dx, 3.78, dz, SPAN, 0.22, SHOULDER, 1)
            for d in range(-21, 24, 6):
                box(dx + d, 4.012, dz, 1.45, 0.012, 0.068, 3)
            for side in (-1, 1):
                lip = dz + side * (SHOULDER - 0.14)
                box(dx, 3.4, lip, SPAN, 0.21, 0.14, 8)
                box(dx, 4.01, lip - side * 0.68, SPAN, 0.01, 0.061, 4)
                box(dx, 4.44, lip, SPAN, 0.12, 0.08, 0)
                for dist in range(-21, 22, 7):
                    box(dx + dist, 4.39, lip, 0.1, 0.46, 0.1, 1)
                    box(dx + dist, 4.89, lip, 0.086, 0.052, 0.089, 5)
                    if abs(dist) == 14:
                        box(dx + dist, -0.46, lip, 0.45, 3.81, 0.57, 0)
                        nav.add(
                            dx + dist + x, lip + z, 0.45, 0.57, 0, -4.27, 3.35, False
                        )


def generate(i, survey=False):
    t = np.arange(-416, 417, 4, dtype="f4")
    u, v = np.meshgrid(t, t)
    r = np.hypot(u, v)
    a = np.arctan2(v, u)
    rim = 398 + 8 * np.sin(a * 7 + i) + 6 * np.sin(a * 13 + 1.3 * i)
    lane = np.minimum(
        abs(u), np.minimum(abs(abs(u) - 136), np.minimum(abs(v), abs(abs(v) - 202)))
    )
    ring = abs(r - 306)
    if i == 2 and not survey:
        # Straight approaches where the ring road crosses both channels.
        straight = island.smooth((abs(u) - 8) / 30) * island.smooth((174 - abs(u)) / 44)
        level = np.sqrt(np.maximum(0, 306**2 - u * u))
        ring = np.where(
            abs(u) <= 174, abs(abs(v) - level - (294 - level) * straight), ring
        )
    lane = np.minimum(lane, ring)
    noise = (
        np.sin(u * 0.053 + i) * np.cos(v * 0.027)
        + 0.41 * np.sin(u * 0.13 + v * 0.017)
        + 0.16 * np.cos(v * 0.27 + u * 0.12)
    )
    hills = (0.5 + 0.5 * np.sin(v * 0.029 + i) * np.cos(u * 0.033)) ** 2
    h = 4 + np.maximum(-3.2, noise * 2 + hills * (15, 5, 2, 9)[i])
    if i == 0:
        for x, z, peak, w in [
            (78, -258, 75, 66),
            (-68, -235, 55, 52),
            (79, -32, 64, 51),
            (-83, 56, 53, 59),
        ]:
            d = np.hypot(u - x, v - z) / w
            h += peak * np.maximum(0, 1.0 - d**1.45) * (0.92 + 0.09 * noise)
            if z > -100:
                h -= np.maximum(0, 1.0 - d * 2.8) * 42
    if i == 2 and survey:
        # Preserve the distribution of seeded plants on later islands.
        bank = np.minimum(
            abs(u - 76 - 21 * np.sin(v * 0.026)), abs(u + 82 + 25 * np.cos(v * 0.019))
        )
        h -= np.maximum(0.0, 1.0 - bank / 26) * 19
    flat = np.minimum(
        lane - 5.5, np.maximum(abs(u) - 56, np.minimum(abs(v), abs(abs(v) - 202)) - 42)
    )
    if i == 1:
        flat = np.minimum(flat, np.maximum(abs(u) - 15, abs(v) - 165))
    h = 4 + (h - 4) * np.clip(flat / 12, 0, 1)
    h = np.maximum(h, -4)
    h = h * np.clip((rim - r) / 28, 0, 1) - np.clip((r - rim + 3) / 3, 0, 1) * 3
    if i == 1 and not survey:
        h = railway.grading(h, u, v)
    if i == 2 and not survey:
        h = np.maximum(delta(h, u, v), -4)
        h = island.scour(h, u, v, [(0, crossing, 130, 6) for crossing in CROSSINGS])
    return np.ascontiguousarray(h, "f4"), np.ascontiguousarray(lane, "f4"), u, v


def sample(x, z, n):
    i = zone(x, z)
    if i < 0:
        return -4.0 if n == 0 else 30.0
    u = (x - CENTRES[i][0] + 416) * 0.25
    v = (z - CENTRES[i][1] + 416) * 0.25
    if u < 0 or v < 0 or u >= 208 or v >= 208:
        return -4.0 if n == 0 else 30.0
    h = grid(i)[n]
    a, b = int(u), int(v)
    u -= a
    v -= b
    if u + v <= 1:
        return (
            float(h[b, a]) * (1.0 - u - v)
            + float(h[b, a + 1]) * u
            + float(h[b + 1, a]) * v
        )
    return (
        float(h[b + 1, a + 1]) * (u + v - 1)
        + float(h[b, a + 1]) * (1.0 - v)
        + float(h[b + 1, a]) * (1.0 - u)
    )


def outer(x, z):
    return active and (abs(x) > 448 or abs(z) > 448)


def ground(x, z):
    return sample(x, z, 0) if outer(x, z) else old_ground(x, z)


def road(x, z):
    return sample(x, z, 1) if outer(x, z) else old_road(x, z)


def edge(x, z, limit=1.004):
    if not active:
        return old_edge(x, z, limit)
    return max(-2235, min(2235, x)), max(-2235, min(2235, z))


def reach(x, z):
    if active and max(abs(x), abs(z)) > 350:
        return max(abs(x), abs(z)) / 2000
    return old_reach(x, z)


def trees(name, source):
    # Reuse the rigged canopy, slope detail and wind phases from the central island.
    rng = np.random.default_rng(709 + len(name) * 7 + ord(name[0]))
    chunks = []
    for i, (x, z) in enumerate(CENTRES[:4]):
        h, l, u, v = grids[i]
        n = {
            "palm": 3800,
            "fig": 4200,
            "plantain": 6900,
            "grass": 10200,
            "fern": 7200,
            "cover": 6100,
        }[name]
        if i == 3 and name == "fig":
            n = 9700
        a, b = rng.integers(2, 206, (2, n))
        dry = (h[b, a] > 0.65) & (l[b, a] > 7)
        keep = (delta_sites[b,a] if i==2 else rail_sites[b,a] if i==1 else dry) & (
            (abs(u[b, a]) > 61)
            | (np.minimum(abs(v[b, a]), abs(abs(v[b, a]) - 202)) > 44)
        )
        if i == 1:
            keep &= abs(u[b, a]) > 19
        if i == 0:
            keep &= h[b, a] < 22
        a, b = a[keep], b[keep]
        rows = source[rng.integers(len(source), size=len(a))].copy()
        if i == 2:
            live = dry[keep]
            a, b, rows = a[live], b[live], rows[live]
        rows[:, 0] = u[b, a] + x
        rows[:, 2] = v[b, a] + z
        rows[:, 1] = h[b, a] - 0.09
        if i==1:
            # Keep the random sequence and original breakable-tree IDs stable.
            skip=(railway.corridor(u[b,a],v[b,a])<14) | (h[b,a]<.65)
            rows[skip,1]=-240
            rows[skip,3]=0.
        if i == 3 and name == "fig":
            rows[:, 3] *= 1.6
        chunks.append(rows)
    return np.concatenate(chunks)


def build():
    if grids:
        return
    global delta_sites, rail_sites
    survey, roads, _, _ = generate(1, survey=True)
    rail_sites = (survey > .65) & (roads > 7)
    nav.in_bush = foliage
    survey, roads, _, _ = generate(2, survey=True)
    delta_sites = (survey > 0.65) & (roads > 7)
    grids.extend(generate(i) for i in range(4))
    grids.extend([None] * len(EXT_SITES))
    island.ground, island.road, island.reach, island.edge = ground, road, reach, edge
    # Horizontal and vertical scale below are half extents, in metres.
    for k, (x, z, _) in enumerate(SITES):
        items = []

        def box(a, y, b, w, h, d, color=0, solid=False, *, fixed=False, items=items, x=x, z=z, k=k):
            items.append((x + a, y, z + b, w, h, d, color))
            if solid:
                if h <= 0.65 and y - h > 6.5 and min(w, d) >= 2:
                    roofs.append((x + a, z + b, w, d, y + h))
                tag = -1
                # Fixed props must not renumber breakable walls in existing saves.
                if not fixed and h > 1 and y - h < 4.2:
                    tag = 400000 + len(breakables)
                    breakables[tag] = k, [len(items) - 1]
                nav.add(x + a, z + b, w, d, 0, y - h, y + h, False, tag)

        def hall(a, b, w, d, h, style):
            y = 4 + h * 0.5
            for j in (-1, 1):
                box(a + j * w, y, b, 0.19, h * 0.5, d, style, True)
                box(
                    a + j * (w + 1.75) / 2,
                    y,
                    b + d,
                    (w - 1.75) / 2,
                    h * 0.5,
                    0.2,
                    style,
                    True,
                )
                box(a + j * w, 4.5, b + d, 0.26, 0.5, 0.32, 3)
            box(a, y, b - d, w, h * 0.5, 0.2, style, True)
            box(
                a,
                6.8 + (h - 2.8) * 0.5,
                b + d,
                1.76,
                (h - 2.8) * 0.5,
                0.18,
                style,
                True,
            )
            box(a, 4 + h, b, w + 0.54, 0.17, d + 0.54, 1, True)
            box(a, 6.57, b + d + 0.42, 1.94, 0.088, 0.65, 3)
            box(a, 6.39, b + d + 0.28, 0.96, 0.052, 0.052, 5)
            for j in (-1, 1):
                for f in range(int(h // 3)):
                    box(
                        a + j * w * 0.63,
                        5.7 + 3 * f,
                        b + d + 0.21,
                        w * 0.29,
                        0.59,
                        0.06,
                        6,
                    )
                    box(a + j * (w + 0.2), 5.7 + 3 * f, b, 0.05, 0.61, d * 0.72, 6)
            for j in range(3):
                box(
                    a + (-1 if j % 2 else 1) * (w - 1.2),
                    4.48,
                    b - 1.7 + j * 0.92,
                    0.72,
                    0.48,
                    0.54,
                    2,
                    True,
                )
            box(a, 4 + h + 0.45, b - 1, 1.21, 0.39, 0.85, 0)

        for j in (-1, 1):
            for f in (-1, 1):
                if k in (6, 9, 11) and j == 1:
                    continue
                hall(
                    j * 32,
                    17 * f,
                    7 + (k % 3),
                    6.4,
                    4.1 + ((k + f + j) % 3) * 3 if k in (3, 7, 5) else 4.1,
                    k % 3,
                )
        if k == 3:
            for j in (-1, 1):
                for b in range(-30, 31, 15):
                    hall(j * 49, b, 5, 5, 12 + (b % 13), 1)
        if k == 4:
            for j in (-1, 1):
                for b in range(-152, 153, 8):
                    box(11 * j, 4.12, b, 0.15, 0.12, 0.17, 5)
                    box(9 * j, 4.025, b, 0.09, 0.02, 4, 4)
            for b in range(-155, 156, 10):
                box(0, 4.035, b, 0.2, 0.025, 2, 4)
            box(21, 12, -27, 1.55, 8, 1.55, 1, True)
            box(21, 21, -27, 3, 1.4, 3, 6, True)
            box(21, 22.54, -27, 3.3, 0.23, 3.3, 3)
        if k in (10, 0, 5):
            for i in (-1, 1):
                box(i * 5, 7, 0, 0.52, 3, 39, 0, True)
                for b in range(-36, 39, 6):
                    box(i * 4.4, 7, b, 0.12, 0.12, 1.1, 5)
            box(0, 10, 0, 5.8, 0.6, 39, 0, True)
            if k == 10:
                box(0, 14.6, 0, 12, 4, 37, 1)
        if k in (2, 8, 11):
            for j in (-1, 1):
                for i in range(7):
                    box(
                        j * (7 + i * 0.42),
                        5.8 + i * 0.2,
                        i * 3 - 9,
                        0.36,
                        2 + i * 0.2,
                        0.39,
                        4,
                        True,
                        fixed=True,
                    )
            if k == 11:
                box(0, 10, 0, 9, 0.65, 2, 3)
                for i in range(-14, 15):
                    box(-14, 10, i * 6, 1.55, 0.45, 3, 1)
        # Landmarks on the town squares. Leave the centre line and doorways clear.
        if k == 3:
            box(-32, 8, 24, 0.29, 1.27, 0.2, 7)
            box(-32, 8, 24, 1.17, 0.29, 0.2, 7)
            for i in range(6):
                box(15, 4.63, -15 + 2 * i, 1.1, 0.63, 0.64, 1, True)
                box(15, 5.29, -15 + 2 * i, 1.1, 0.08, 0.64, 3)
        if k in (0, 9):
            for a in (-17, 17):
                for b in range(-17, 17, 4):
                    box(a, 6.38, b, 0.12, 2.38, 0.12, 2)
                for y in (5, 7):
                    box(a, y, 0, 0.15, 0.08, 19, 2)
        if k == 1:
            for a in (-23, 23):
                for j in range(6):
                    box(
                        a,
                        4.3 + j * 2,
                        0,
                        1.54 - 0.1 * j,
                        1,
                        1.54 - 0.1 * j,
                        8 if j % 2 else 7,
                        True,
                    )
                box(a, 15.53, 0, 1.2, 0.12, 1.2, 11)
            for j in range(4):
                box(16 + j * 1.45, 4.5, -17, 0.6, 0.49, 18, 1, True)
                for b in (-32, -16, 0):
                    box(16 + j * 1.45, 4.5, b, 0.63, 0.56, 0.39, 3)
        if k == 4:
            for j in (-1, 1):
                for b in (-84, 84):
                    a = 44 * j
                    for side in (-1, 1):
                        box(a + side * 17, 8, b, 0.34, 4, 12, 1, True)
                    box(a, 8, b - 12, 17, 4, 0.43, 1, True)
                    box(a, 12, b, 18, 0.23, 13, 0, True)
                    box(a, 11.92, b + 13.1, 18, 0.32, 0.14, 3)
                    for m in range(-12, 13, 6):
                        box(a + m, 11.32, b + 12, 0.67, 0.1, 0.1, 5)
        if k == 5:
            for j in (-1, 1):
                for b in range(6):
                    a = j * (11 + b * 2.28)
                    box(a, 4.73, 33, 1.11, 0.73, 0.98, 9, True)
                    box(a, 5.49, 33, 1.14, 0.072, 1, 3)
        if k in (6, 7):
            for j in range(4):
                a = -16 + j * 3
                box(a, 4.61, 17, 1.31, 0.61, 2.4, 6, True)
                for b in (-1, 1):
                    box(a, 5.33, 17 + 2.31 * b, 1.32, 0.15, 0.11, 5)
            if k == 7:
                for a in (-21, 21):
                    box(a, 12, 0, 0.23, 8, 0.23, 1, True)
                    for y in (15, 18, 20):
                        box(a, y, 0, 2.42, 0.085, 0.13, 4)
                    box(a, 20.28, 0, 0.23, 0.21, 0.23, 7)
        if k == 8:
            for j in range(13):
                a, b = (
                    cos(j * 2.4) * (1 + j * 0.17) - 17,
                    15 + sin(j * 2.4) * (1 + j * 0.17),
                )
                box(a, 4.26, b, 0.24, 0.25, 0.23, 4)
                box(a, 4.55, b, 0.15, 0.11, 0.15, 4)
        if k == 11:
            for i in range(20):
                r = pi * i / 10
                box(22 + 9 * cos(r), 14 + 9 * sin(r), 1, 1.45, 0.43, 0.55, 3)
                if i % 2 == 0:
                    box(22 + 9 * cos(r), 13 + 9 * sin(r), 1, 0.87, 0.67, 0.8, 6)
            box(22, 9, 1, 0.72, 5, 0.72, 1, True)
            for i in range(-8, 9):
                box(22 + i, 14, 1, 0.57, 0.18, 0.2, 2)
                box(22, 14 + i, 1, 0.18, 0.57, 0.2, 2)
        # Attach trim and glazing to the nearest structural panel.
        for zone, indexes in list(breakables.values()):
            if zone != k:
                continue
            a, y, b, w, h, d, _ = items[indexes[0]]
            for row, (u, v, q, r, s, t, m) in enumerate(items):
                if (
                    m in (3, 5, 6)
                    and abs(a - u) <= w + r + 0.27
                    and abs(y - v) <= h + s
                    and abs(b - q) <= d + t + 0.27
                ):
                    indexes.append(row)
        # Catenary cables, pylons and street lamps.
        for j in (-1, 1):
            for b in [-35, 35]:
                a = j * (17 if k == 4 else 9)
                box(a, 7.25, b, 0.1, 3.25, 0.1, 1)
                box(a - j * 0.7, 10.4, b, 0.78, 0.068, 0.1, 1)
                box(a - j * 1.4, 10.25, b, 0.45, 0.08, 0.19, 5)
        if 6 <= k <= 8:
            spans(box, x, z)
        towns.append(np.asarray(items, "f4"))
    railway.register(roofs)
    frontiers.build(towns, roofs, breakables)
    nav.shells.update(
        {
            key: tuple(b for b in group if not b[8])
            for key, group in nav.tiles.items()
            if max(map(abs, key)) > 88
        }
    )
    nav.around.cache_clear()


def prepare():
    if not grids:
        build()
    while loaders:
        loaders.pop()()
