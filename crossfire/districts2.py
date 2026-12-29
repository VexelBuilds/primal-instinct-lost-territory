"""Lost Territory. A single list of physical parts controls the mesh and the walkable room."""

from collections import namedtuple, defaultdict
from math import floor
import island, districts, groves, jungle, land

Building = namedtuple("Building", "id region name x z y w d door loot roof upper")
Part = namedtuple("Part", "x z w d lo hi material building")
BUILDINGS = []
TAGS = {}
INDEX = defaultdict(list)
LEGACY = {}
Cells = defaultdict(list)
BRIDGES = {}
DELTA_SPANS = []
ACTIVE = frozenset()
TREE_START = 100000

NAMES = (
    ("Armoury", "Barracks", "Command", "Rations", "Checkpoint"),
    ("Forestry", "Cabin 7", "Treehouse", "Hideout", "Ranger post"),
    ("Biolab", "Recovery", "Control room", "Isolation", "Specimens"),
    ("Port police", "Fish market", "Harbour inn", "Boathouse", "Workshop"),
    ("Mountain rescue", "Depot", "Observatory", "Shelter", "Mine office"),
    ("Water lab", "Marsh cabin", "Watch post", "River hut", "First aid"),
    ("Flight ops", "Hangar 03", "Control tower", "Fuel stop", "Freight"),
    ("Nursery", "Cold room", "Observation", "Feed store", "Quarantine"),
    ("Hotel reception", "Bungalow 1", "Royal suite", "Beach bar", "Bungalow 2"),
    ("Security", "Power house", "Archives", "Vault access", "Supplies"),
)
PALETTE = (
    ("546244", "e4b442", "313e34", "concrete"),
    ("795233", "83bd84", "2e5a47", "wood"),
    ("d3d8cd", "2bb9b5", "485a65", "concrete"),
    ("ebd598", "bb4530", "276983", "wood"),
    ("817c77", "db5932", "413b3b", "concrete"),
    ("6f6350", "ded777", "3e5857", "wood"),
    ("89979c", "ef9939", "374657", "metal"),
    ("d1c2a1", "c74724", "5c6244", "metal"),
    ("e6d9af", "2bb29e", "92472e", "wood"),
    ("575c60", "efbe35", "2f363d", "concrete"),
)


def add(tag, x, z, w, d, lo, hi, material, building=-1):
    assert tag not in TAGS, tag
    TAGS[tag] = Part(x, z, w, d, lo, hi, material, building)
    for i in range(floor((x - w) / 8), floor((x + w) / 8) + 1):
        for j in range(floor((z - d) / 8), floor((z + d) / 8) + 1):
            INDEX[i, j].append(tag)
    return tag


def near(x, z, r):
    seen = set()
    for i in range(floor((x - r) / 8), floor((x + r) / 8) + 1):
        for j in range(floor((z - r) / 8), floor((z + r) / 8) + 1):
            for tag in INDEX.get((i, j), ()):
                if tag in seen:
                    continue
                seen.add(tag)
                p = TAGS[tag]
                if max(abs(p.x - x) - p.w, abs(p.z - z) - p.d) <= r:
                    yield tag


def sync(g):
    global ACTIVE
    ACTIVE = g.gone


def house_at(x, z):
    for b in Cells.get((floor(x / 16), floor(z / 16)), ()):
        if abs(x - b.x) <= b.w + 0.22 and abs(z - b.z) <= b.d + 0.22:
            return b


def upstairs(b, x, z, origin, gone):
    if not b.upper or b.roof in gone:
        return b.y
    if x > b.x + b.w - 2.44 and z > b.z - b.d + 1.62:
        alpha = (b.z + b.d - 1.38 - z) / (2 * b.d - 3.0)
        h = b.y + max(0.0, min(1.0, alpha)) * 3.26
        if origin < h - 0.51:
            return b.y
        return h
    return b.upper if origin > b.upper - 0.25 else b.y


def bridge_at(x, z, gone=None):
    if 1103.94<x<1108.06 and 68.0<z<126.0:return 4.03
    if 560 < z < 1170 and 38 < abs(x) < 130:
        for a, b, w, d in DELTA_SPANS:
            if abs(x - a) <= w and abs(z - b) <= d:
                return 4.0
        return None
    if 155 < max(abs(x), abs(z)) < 244 or x < -341:
        for key, p in BRIDGES.items():
            if (
                abs(x - p.x) <= p.w
                and abs(z - p.z) <= p.d
                and key not in (ACTIVE if gone is None else gone)
            ):
                return p.hi


def _plan():
    for ri, (cx, cz, y, name) in enumerate(island.REGIONS):
        for variant, (ux, uz) in enumerate(
            ((0, -15), (-21, -15), (21, -15), (-13, 15), (13, 15))
        ):
            i = len(BUILDINGS)
            x, z = cx + ux, cz + uz
            w, d = ((8, 6), (7, 5), (7, 6), (8, 6), (8, 5.5))[variant]
            if ri == 6 and variant == 1:
                w, d = 8.6, 7.5
            if ri == 9 and variant == 3:
                x, z = cx + 1, cz - 38
            upper = y + 3.26 if variant == 2 or (variant == 0 and ri in (2, 8)) else 0
            h = 6.52 if upper else (5.4 if ri == 6 and variant == 1 else 3.36)
            wall = PALETTE[ri][3]
            if variant == 3 and ri != 9:
                wall = "wood"
            if variant == 4 and ri == 0:
                wall = "metal"
            base = 10000 + i * 100

            def part(n, a, b, ww, dd, lo, hi, kind):
                return add(
                    base + n, x + a, z + b, ww * 0.5, dd * 0.5, y + lo, y + hi, kind, i
                )

            # The front leaf, lintel and opposing wall sections are separate.
            door = part(0, 0, d, 2.30, 0.16, 0, 2.45, "door")
            roof = part(1, 0, 0, 2 * w + 1.18, 2 * d + 1.18, h, h + 0.25, "roof")
            part(2, 0, d, 2.32, 0.23, 2.45, h, wall)
            for s in (-1, 1):
                part(4 + s, s * (w + 1.15) * 0.5, d, w - 1.15, 0.24, -0.13, h, wall)
                part(
                    7 + s,
                    s * w,
                    0,
                    0.16,
                    3.0,
                    0,
                    2.5,
                    "glass" if s < 0 or not upper else wall,
                )
                part(10 + s, s * w, 0, 0.24, 3.0, 2.5, h, wall)
                for t in (-1, 1):
                    part(
                        16 + 3 * s + t,
                        s * w,
                        t * (d + 1.5) * 0.5,
                        0.24,
                        d - 1.5,
                        -0.13,
                        h,
                        wall,
                    )
                part(22 + s, s * w * 0.5, -d, w, 0.24, -0.13, h, wall)
            # Furniture is individually tagged and never occupies the central aisle.
            for n, (a, b, ww, dd, hh) in enumerate(
                (
                    (-w + 1.18, d - 1.3, 1.32, 1.24, 2.35),
                    (-w + 2.13, -d + 1.56, 2.84, 1.22, 1.1),
                    (w - 3.64, -d + 1.41, 1.72, 1.19, 1.5),
                    (w - 3.42, d - 1.53, 1.4, 1.21, 1.22),
                )
            ):
                part(30 + n, a, b, ww, dd, 0, hh, "furniture")
            if upper:
                part(34, -w + 2.12, 0, 2.45, 1.45, 3.26, 4.19, "furniture")
                part(35, -w + 1.43, d - 1.26, 1.15, 1.05, 3.26, 5.52, "furniture")
                part(36, w - 2.46, 0.3, 0.12, 2 * d - 3.42, 0, 4.14, "metal")
            if variant in (1, 2, 4):
                part(37, -w + 1.56, 2.15, 2.84, 0.12, 0, 3.26, wall)
                part(38, -w + 2.98, d - 0.64, 0.12, 1.08, 0, 3.26, wall)
            b = Building(
                i,
                ri,
                NAMES[ri][variant],
                x,
                z,
                y,
                w,
                d,
                door,
                (x - 2.3, z - 0.5),
                roof,
                upper,
            )
            BUILDINGS.append(b)
            for j in range(floor((x - w - 1) / 16), floor((x + w + 1) / 16) + 1):
                for k in range(floor((z - d - 1) / 16), floor((z + d + 1) / 16) + 1):
                    Cells[j, k].append(b)
        for u in (-28, 28):
            for v in (-1, 1):
                add(
                    20001 + ri * 100 + (28 + u) + v,
                    cx + u,
                    cz + v * 7,
                    0.16,
                    0.16,
                    y,
                    y + 8.5,
                    "pole",
                )
            for k in range(5):
                for v in (-1, 1):
                    add(
                        20010 + ri * 100 + (28 + u) + 2 * k + (1 if v > 0 else 0),
                        cx + (29 if u > 0 else -29),
                        cz + v * (9.8 + 2.85 * k),
                        0.082,
                        1.44,
                        y,
                        y + 1.67,
                        "fence",
                    )
    for j, (x, z, w, d, y) in enumerate((*island.BRIDGES, (-351, 65, 1.88, 16, 0.68))):
        a = add(24000 + j, x, z, w, d, y - 0.4, y, "bridge")
        BRIDGES[a] = TAGS[a]
    # The new outer sea is reachable from two low timber jetties.
    for j, (x, z, w, d) in enumerate(island.PIERS):
        add(24010 + j, x, z, w, d, 0.12, 0.33, "bridge")
    # Arched walls block movement through the cavern shoulders and vault.
    for j, s in enumerate((-1, 1)):
        add(24100 + j, -248, 177 + s * 4.7, 12, 0.6, 7.0, 14.0, "concrete")
        add(24102 + j, 254 + s * 10.5, -197, 0.62, 11.0, 4.0, 11.0, "concrete")
    add(24110, -248, 177, 12, 5.4, 13.4, 15.5, "roof")
    add(24111, 254, -197, 11.1, 11.0, 9.5, 10.5, "roof")
    add(24112, 254, -208, 11.1, 0.65, 4.0, 9.5, "concrete")

    for j, room in enumerate(districts.scenes):
        for k, box in enumerate(room.volumes):
            x, z, w, d, _, lo, hi = box
            material = (
                "furniture"
                if hi < room.y + 2.65
                else (
                    "roof"
                    if lo > room.y + 2.8 and w > 4 and d > 3
                    else ("wood" if j in (3, 6) else "concrete")
                )
            )
            LEGACY[box] = add(30000 + j * 1000 + k, x, z, w, d, lo, hi, material)
    for j, (x, z, r) in enumerate([*jungle.TREES, *groves.TREES]):
        y = land.ground(x, z)
        add(TREE_START + j, x, z, r, r, max(-0.4, y - 0.8), y + 14, "tree")


_plan()


def owners(room, parts):
    """Assign the existing facade, furniture and trim to physical volumes."""
    rows = []
    for part in parts:
        if part in room.part_owners:
            rows.append(LEGACY[room.part_owners[part]])
            continue
        x, y, z, w, h, d, *_ = part
        if y < 0.015:
            rows.append(-1)
            continue
        x += room.x
        z += room.z
        y += room.y
        best, owner = 1.24, -1
        for key in room.volumes:
            a, b, r, s, _, lo, hi = key
            dist = max(0.0, abs(x - a) - r) ** 2 + max(0.0, abs(z - b) - s) ** 2
            if lo > room.y + 3 and s > 3 and r > 3:
                if y < lo - 0.18:
                    continue
            else:
                dist += 0.43 * max(0.0, lo - y, y - hi) ** 2
            if dist < best:
                best = dist
                owner = LEGACY[key]
        rows.append(owner)
    return rows
