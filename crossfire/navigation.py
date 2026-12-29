"""Shared oriented collision volumes, walkable surfaces and sight lines."""

from math import sin, cos, hypot, copysign, floor
import heapq
from functools import lru_cache
from itertools import chain
import land, island, groves
import expansion
import districts
from structures import (
    LADDERS as LADDERS,
    PLATFORMS,
    SOLIDS,
    TIMBER,
    LOOKOUT,
    TOWER,
    FENCE,
)
from jungle import TREES, BUSHES
import districts2 as province


def bounds(x, z, afloat=False):
    # Leave enough room to dismount and reboard a craft at its offshore limit.
    return island.edge(x, z, 1.13) if afloat else island.edge(x, z)


def surface(x, z):
    if abs(x)>155 or abs(z)>155:
        bridge=province.bridge_at(x,z)
        if bridge is not None:return bridge
    return max(0.0, land.ground(x, z))


def wading(x, z, draft=2.32, origin=None):
    """Foot height for wildlife, limited by buoyancy in deep channels."""
    if abs(x) > 155 or abs(z) > 155:
        deck = province.bridge_at(x, z)
        if deck is not None and not (deck > 1.8 and origin is not None and origin < 0):
            return deck
    bed = land.ground(x, z)
    if bed >= 0:
        return bed
    # Preserve the shallow quarry film. Immerse the legs as the bank falls away.
    return max(-draft, min(0.0, bed + 0.27))


def on(deck, x, z, margin=0.0):
    a, b, w, d, r, h = deck
    u, v = x - a, z - b
    return (
        abs(u * cos(r) + v * sin(r)) <= w + margin
        and abs(v * cos(r) - u * sin(r)) <= d + margin
    )


def dock(x, z, gone=()):
    """Low walkable platforms above the tidal shelf and ferry channel."""
    if 178.56 <= x <= 209.27 and abs(z + 50) <= 2.13:
        return max(0.078, land.ground(x, -50)) + 0.0555
    if x > 374 or z > 324:
        for i, (a, b, w, d) in enumerate(island.PIERS):
            if abs(x - a) <= w and abs(z - b) <= d and 24010 + i not in gone:
                return 0.33
    return None


def deck_bottom(x, z, gone):
    """Underside of a low timber span, measured from the waterline."""
    bridge = province.bridge_at(x, z, gone)
    if bridge is not None and bridge < 1.8:
        return bridge - 0.415
    stage = dock(x, z, gone)
    if stage is not None:
        return stage - (0.133 if x < 210 and z < 0 else 0.415)


def landing(x, z, origin, gone=()):
    if abs(x)>155 or abs(z)>155:
        bridge=province.bridge_at(x,z,gone)
        if bridge is not None:return bridge
        stage = dock(x, z, gone)
        if stage is not None:
            return stage
        b=province.house_at(x,z)
        if b and b.upper and abs(x-b.x)<=b.w and abs(z-b.z)<=b.d:
            return province.upstairs(b,x,z,origin,gone)
        return max(0.,land.ground(x,z))
    for p in PLATFORMS:
        if p == LOOKOUT and TOWER in gone:
            continue
        if origin >= p[5] - 0.15 and on(p, x, z):
            return p[5]
    return surface(x, z)


boxes = list(SOLIDS) + [(-11.38, -15.2, 1.91, 1.49, 0, -1.0, 9.7)]
for s in (-1, 1):
    boxes.extend(
        [
            (s * 13.95, -11.95, 1.23, 3.72, 0, -1.0, 1.5),
            (s * 13.95, 4.025, 1.23, 1.92, 0, -1.0, 1.5),
            (s * 9.3, 8.44, 3.26, 0.83, 0, -1.0, 1.04),
            (s * 8.4, -5.8, 0.60, 0.54, 0, -1.0, 1.9),
        ]
    )
# Broad phase. Several queries occur on each substep and during path finding.
tiles = {}


def add(x, z, w, d, a, lo, hi, tree, tag=-1, tracked=None):
    c, s = cos(a), sin(a)
    item = (x, z, w, d, c, s, lo, hi, tree, tag)
    for i in range(
        floor((x - w * abs(c) - d * abs(s) - 2) / 5),
        floor((x + w * abs(c) + d * abs(s) + 2) / 5) + 1,
    ):
        for j in range(
            floor((z - w * abs(s) - d * abs(c) - 2) / 5),
            floor((z + w * abs(s) + d * abs(c) + 2) / 5) + 1,
        ):
            key = (i, j)
            tiles.setdefault(key, []).append(item)
            if tracked is not None:
                tracked.append((key, item))
                if not tree:
                    shells[key] = shells.get(key, ()) + (item,)
    if tracked is not None:
        available.cache_clear()
        around.cache_clear()
    return item


def remove_tracked(tracked):
    """Remove only the live objects in this batch, even if two boxes coincide."""
    if not tracked:
        return
    removed = {id(item) for _, item in tracked}
    for key in {key for key, _ in tracked}:
        group = tiles[key]
        group[:] = [item for item in group if id(item) not in removed]
        shells[key] = tuple(item for item in group if not item[8])
    tracked.clear()
    available.cache_clear()
    around.cache_clear()


# Match bake_province.bridge. Under each road span the deck is overhead,
# but its paired piers still stop a swimmer or a hull. The central bay is open.
for j, (bx, bz, bw, bd, deck) in enumerate(island.BRIDGES):
    # Match bake_province.bridge. Allow shots between the rails and boats below.
    for side in (-1, 1):
        offset = side * (min(bw, bd) - 0.074)
        for height in (0.094, 1.055, 1.91):
            y = deck + height
            if bw > bd:
                add(bx, bz + offset, bw, 0.07, 0, y - 0.054, y + 0.054, False, 24000 + j)
            else:
                add(bx + offset, bz, 0.07, bd, 0, y - 0.054, y + 0.054, False, 24000 + j)
    for station in (-13.88, -6.94, 6.94, 13.88):
        for edge in (-3.9, 3.9):
            u, v, w, d = (station, edge, 0.425, 0.395) if bw > bd else (edge, station, 0.395, 0.425)
            add(bx + u, bz + v, w, d, 0, deck - 7.5, deck - 0.22, False, 24000 + j)

# The short timber posts end above the riverbed. A diver can pass beneath
# them, while a surface swimmer can still approach between pairs of posts.
for key, span in province.TAGS.items():
    if span.material != "bridge" or span.hi > 1.8:
        continue
    length, half_beam = max(span.w, span.d), min(span.w, span.d)
    for station in (-1, -1 / 3, 1 / 3, 1):
        for side in (-1, 1):
            u, v = station * (length - 0.12), side * (half_beam - 0.07)
            if span.w < span.d:
                u, v = v, u
            add(
                span.x + u,
                span.z + v,
                0.123,
                0.123,
                0,
                span.hi - 1.442,
                span.hi + 0.66,
                False,
                key,
            )

# Keep the north falls inside a freestanding outcrop. Open all four approaches.
add(0, -54.8, 30.0, 18.4, 0.0, -5.0, 40.0, False)
for b in expansion.solids:
    owner = province.LEGACY.get(b, -1)
    add(*b, False, owner)
    if owner >= 0:
        # The steel door jambs protrude beyond the wall panels. Keep each
        # post attached to its own destructible wall, including the garage.
        hall = districts.scenes[(owner - 30000) // 1000]
        x, z, w, d, _, lo, hi = b
        if hi == hall.y + hall.h and min(w, d) < 0.16 and max(w, d) > 1:
            inset = 0.15 if hall.i in (0, 4) else 0.11
            depth = 0.206 if hall.i in (0, 4) else 0.175
            if w > d:
                add(x - copysign(w, x - hall.x), z, inset, depth, 0, lo, hi, False, owner)
            else:
                add(x, z - copysign(d, z - hall.z), depth, inset, 0, lo, hi, False, owner)

# Door headers and posts are part of the visible meshes. Their openings
# remain clear for the survivor, a vehicle and small ground hunters.
for (x, z, y, _), (w, d, door, h, *_) in zip(districts.SITES, districts.SPECS):
    gap = 2.23 if door == 3.0 else 1.62
    for side in (-1, 1):
        add(x, z + side * d, door, 0.245, 0.0, y + h - 0.94, y + h, False)
        add(x + side * w, z, 0.164, gap, 0.0, y + h - 0.815, y + h, False)
for cx, y in ((35.0, 3.72), (-35.0, 3.51)):
    for side in (-1, 1):
        add(cx, 19.0 + 4.86 * side, 1.48, 0.225, 0.0, y + 3.03, y + 4.03, False)
        add(cx + 6.60 * side, 19.0, 0.245, 1.63, 0.0, y + 3.4, y + 4.03, False)
        for end in (-1, 1):
            add(
                cx + 5.66 * side,
                19.0 + 3.85 * end,
                0.105,
                0.105,
                0.0,
                y,
                y + 4.18,
                False,
            )

wood = {(v[0], v[1]): key for key, v in TIMBER.items()}
add(0.0, -2.29, 3.45, 0.12, 0.0, -0.1, 1.34, False, FENCE)
vaultable = set()
for b in boxes:
    tag = wood.get(b[:2], -1)
    if b in SOLIDS and on(LOOKOUT, *b[:2], 0.22):
        tag = TOWER
    part = add(*b, False, tag)
    if b in SOLIDS and b[6] >= LOOKOUT[5] - 0.2 and min(b[2:4]) < 0.08:
        vaultable.add(part)
for tag,v in province.TAGS.items():
    if 30000<=tag<province.TREE_START or v.material=='bridge': continue
    add(v.x,v.z,v.w,v.d,0.,v.lo,v.hi,v.material=='tree',tag)
for b in province.BUILDINGS:
    if b.upper:
        # Collision for ceiling except above the stairwell. Keep the stairs free.
        add(b.x-1.22,b.z,b.w-1.22,b.d,0,b.upper-.18,b.upper,False,b.roof)



# A second broad phase holds rigid surfaces only. Unlike the 2 m walk
# margin, it covers every animated part out to a rex tail tip.
shells = {
    key: tuple(box for box in group if not box[8]) for key, group in tiles.items()
}


@lru_cache(maxsize=4096)
def around(i, j, steps):
    result = {}
    for u in range(i - steps, i + steps + 1):
        for v in range(j - steps, j + steps + 1):
            for box in shells.get((u, v), ()):
                result[id(box)] = box
    return tuple(result.values())


def nearby(x, z):
    return tiles.get((floor(x / 5), floor(z / 5)), ())


def collide(x, z, y, r=0.30, beast=False, gone=(), contacts=None, doors=None, afloat=False):
    items = nearby(x, z)
    if doors:
        items = chain(items, doors)
    for a, b, w, d, c, s, lo, hi, tree, tag in items:
        if tag in gone or (tag == FENCE and not beast):
            continue
        if hi <= y + 0.09 or lo >= y + (5.2 if beast else 1.68):
            continue
        u, v = x - a, z - b
        if tree:
            if abs(u) < r + w and abs(v) < r + w:
                dist = hypot(u, v)
                if dist < r + w:
                    if contacts is not None:
                        contacts[tag] = (a, b, w, lo, hi, tree)
                        continue
                    scale = (r + w) / max(0.0001, dist)
                    x, z = a + u * scale, b + v * scale
            continue
        i, j = u * c + v * s, v * c - u * s
        e, k = w + r - abs(i), d + r - abs(j)
        if e > 0 and k > 0:
            if contacts is not None:
                contacts[tag] = (a, b, w, lo, hi, tree)
                continue
            if e < k:
                x += c * copysign(e, i)
                z += s * copysign(e, i)
            else:
                x -= s * copysign(k, j)
                z += c * copysign(k, j)
    return bounds(x, z, afloat)


def in_bush(x, z):
    if abs(x) > 49 or abs(z) > 43:
        if groves.in_bush(x, z):
            return True
        if abs(x) > 49 or abs(z) > 45:
            return False
    return any(
        abs(x - a) < r and (x - a) ** 2 + (z - b) ** 2 < r * r for a, b, r in BUSHES
    )


def blocked(ax, ay, az, bx, by, bz, wall=False, wide=0.0, gone=()):
    dx, dz = bx - ax, bz - az
    l = hypot(dx, dz)
    n = max(1, int(l * 0.64) + 1)
    seen = set()
    for i in range(n + 1):
        f = i / n
        x, z = ax + dx * f, az + dz * f
        if not wide and land.ground(x, z) > ay + (by - ay) * f:
            return True
        items = nearby(x, z)
        if id(items) in seen:
            continue
        seen.add(id(items))
        for a, b, w, d, c, s, lo, hi, tree, tag in items:
            if tag in gone or (tag == FENCE and not wide):
                continue
            if wide < 0.2 and (hi < min(ay, by) - wide or lo > max(ay, by) + wide):
                continue
            if tree and not wide and w < 0.32:
                continue
            i0 = (a - ax) * c + (b - az) * s
            j0 = (b - az) * c - (a - ax) * s
            di = dx * c + dz * s or 1.0e-8
            dj = dz * c - dx * s or 1.0e-8
            il, ih = (i0 - w - wide) / di, (i0 + w + wide) / di
            jl, jh = (j0 - d - wide) / dj, (j0 + d + wide) / dj
            near = max(0.0, min(il, ih), min(jl, jh))
            far = min(1.0, max(il, ih), max(jl, jh))
            if near > far:
                continue
            # A projectile has a radius in every axis. A path query
            # instead follows a standing body on the actual local slope.
            down, up = (
                (wide, wide) if wide < 0.2 else (0.91, 1.25 if wide < 0.55 else 4.4)
            )
            bottom = ay + (by - ay) * near
            top = ay + (by - ay) * far
            if min(bottom, top) - down < hi and max(bottom, top) + up > lo:
                return True
    if wall and dz:
        f = (-2.29 - az) / dz
        if 0 < f < 1 and abs(ax + f * dx) < 3.5 and ay + (by - ay) * f < 1.42:
            return True
    return False


# The swept segment identifies the first weak object in the creature's way.
def intersection(ax, az, bx, bz, box, margin=0.0):
    x, z, w, d, a = box[:5]
    c, s = cos(a), sin(a)
    u = (x - ax) * c + (z - az) * s
    v = (z - az) * c - (x - ax) * s
    du = (bx - ax) * c + (bz - az) * s or 1e-9
    dv = (bz - az) * c - (bx - ax) * s or 1e-9
    u0, u1 = (u - w - margin) / du, (u + w + margin) / du
    v0, v1 = (v - d - margin) / dv, (v + d + margin) / dv
    t = max(0.0, min(u0, u1), min(v0, v1))
    if t <= min(1.0, max(u0, u1), max(v0, v1)):
        return t
    return 2.0


def nearest_face(x, z, box):
    a, b, w, d, r = box[:5]
    c, s = cos(r), sin(r)
    u = min(w, max(-w, (x - a) * c + (z - b) * s))
    v = min(d, max(-d, (z - b) * c - (x - a) * s))
    return a + c * u - s * v, b + s * u + c * v


def front_obstacle(g, x, z):
    first, key = 1.01, None
    for i, box in TIMBER.items():
        if i in g.destroyed:
            continue
        f = intersection(g.dx, g.dz, x, z, box, 0.31)
        if f < first:
            first, key = f, i
    if not g.broken:
        f = intersection(g.dx, g.dz, x, z, (0, -2.29, 3.54, 0.13, 0), 0.22)
        if f < first:
            return FENCE
    return key


def face(g, key):
    if key == FENCE:
        return min(3.0, max(-3.0, g.dx)), -2.29
    if key == TOWER:
        # Strike the closest post, not the unoccupied centre of the platform.
        candidates = [b for b in SOLIDS if b[5] < 0 and on(LOOKOUT, *b[:2], 0.22)]
        return min(
            (nearest_face(g.dx, g.dz, b) for b in candidates),
            key=lambda p: hypot(g.dx - p[0], g.dz - p[1]),
        )
    return nearest_face(g.dx, g.dz, TIMBER[key])


# Each run has its own set of destroyed obstacles. Key all cached checks on it.
@lru_cache(maxsize=48000)
def available(x, z, gone=frozenset(), small=False):
    # Give pack hunters their own clearance through doorways and under roofs.
    if small and FENCE not in gone and abs(x) < 3.92 and abs(z + 2.29) < 0.58:
        return False
    u, v = collide(x, z, surface(x, z), 0.455 if small else 1.11, not small, gone)
    return abs(u - x) + abs(v - z) < 0.01


def route(ax, az, bx, bz, gone=frozenset(), small=False):
    start = round(ax), round(az)
    q = [(0.0, 0.0, start)]
    parent = {start: None}
    cost = {start: 0.0}
    best = start
    bestD = hypot(start[0] - bx, start[1] - bz)
    while q and len(parent) < 2700:
        _, saved, p = heapq.heappop(q)
        if saved > cost[p]:
            continue
        x, z = p
        d = hypot(x - bx, z - bz)
        if d < bestD:
            best, bestD = p, d
            if d < 0.91:
                break
        for u, v in (
            (1, 0),
            (0, 1),
            (-1, 0),
            (0, -1),
            (1, 1),
            (-1, 1),
            (1, -1),
            (-1, -1),
        ):
            k = x + u, z + v
            c = saved + (1.414 if u * v else 1.0)
            if c >= cost.get(k, 1e9) or not available(*k, gone, small):
                continue
            if (
                u * v
                and not available(x + u, z, gone, small)
                and not available(x, z + v, gone, small)
            ):
                continue
            parent[k] = p
            cost[k] = c
            heapq.heappush(q, (c + 1.14 * hypot(k[0] - bx, k[1] - bz), c, k))
    path = []
    while best != start:
        path.append(best)
        best = parent[best]
    return path[::-1]


def steer(g, x, z):
    if g.t >= g.replan or g.plan_mode != g.state:
        g.plan_mode = g.state
        g.replan = g.t + 0.43
        g.path = (
            route(g.dx, g.dz, x, z, g.gone)
            if blocked(
                g.dx,
                surface(g.dx, g.dz) + 1.0,
                g.dz,
                x,
                surface(x, z) + 1.0,
                z,
                wide=1.07,
                gone=g.gone,
            )
            else []
        )
    while g.path and hypot(g.path[0][0] - g.dx, g.path[0][1] - g.dz) < 0.77:
        g.path.pop(0)
    if g.path:
        if len(g.path) > 1 and not blocked(
            g.dx,
            surface(g.dx, g.dz) + 1.0,
            g.dz,
            g.path[1][0],
            surface(*g.path[1]) + 1.0,
            g.path[1][1],
            wide=0.98,
            gone=g.gone,
        ):
            return g.path[1]
        return g.path[0]
    return x, z
