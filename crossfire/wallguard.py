"""Continuous contacts for the island herd. Y denotes ground height for walks
and feet for jumps. The aim test instead accepts world space muzzle heights.
"""

from math import ceil, copysign, cos, floor, hypot, sin

import numpy as np

import fieldguide as guide
import navigation as nav

# Width of stance, standing height, chest and skull distances, skull radius.
SIZES = {
    "raptor": (0.34, 1.73, 0.47, 1.22, 0.25),
    "dilo": (0.41, 2.06, 0.58, 1.35, 0.39),
    "carno": (0.83, 3.39, 1.08, 2.36, 0.66),
    "trike": (1.0, 2.35, 1.27, 2.85, 0.71),
    "brach": (1.28, 7.2, 1.82, 3.9, 0.52),
    "rex": (1.0, 5.42, 2.16, 4.86, 0.93),
}


SIZES.update({k: (guide.MEASURES[k][-1], *span) for k, span in guide.SPANS.items()})


def _near(startx, startz, x, z):
    """Tiles overlap by two metres. Bound movement between samples."""
    n = ceil(hypot(x - startx, z - startz) / 1.12)
    if n <= 1:
        return nav.nearby(x, z)
    groups = {}
    for k in range(n + 1):
        t = k / n
        group = nav.nearby(startx + (x - startx) * t, startz + (z - startz) * t)
        groups[id(group)] = group
    return [box for group in groups.values() for box in group]


def _sweep(
    g, x, y, z, nx, ny, nz, r, low, high, vault=False, tree=True, rigid_only=False
):
    dx, dz, dy = nx - x, nz - z, ny - y
    stop = 1.0
    normal = (0.0, 0.0)
    for part in _near(x, z, nx, nz):
        a, b, w, d, c, s, lo, hi, tr, tag = part
        if (
            tag in g.gone
            or (tr and not tree)
            or (vault and part in nav.vaultable)
            or (rigid_only and ((tag != -1 and tag < 10000) or hi < y + 1.4))
            or hi <= min(y, ny) + low
            or lo >= max(y, ny) + high
        ):
            continue
        u = (x - a) * c + (z - b) * s
        v = (z - b) * c - (x - a) * s
        du = dx * c + dz * s
        dv = dz * c - dx * s
        p = w + r
        q = d + r
        if abs(u) > p + abs(du) or abs(v) > q + abs(dv):
            continue
        if (abs(du) < 1e-10 and abs(u) > p - 1e-7) or (
            abs(dv) < 1e-10 and abs(v) > q - 1e-7
        ):
            continue
        tx = (-p - u) / (du or 1e-12)
        ex = (p - u) / (du or 1e-12)
        tz = (-q - v) / (dv or 1e-12)
        ez = (q - v) / (dv or 1e-12)
        ty = (lo - high - y) / (dy or 1e-12)
        ey = (hi - low - y) / (dy or 1e-12)
        if du < 0:
            tx, ex = ex, tx
        if dv < 0:
            tz, ez = ez, tz
        if dy < 0:
            ty, ey = ey, ty
        enter = max(tx, tz, ty)
        leave = min(ex, ez, ey)
        if enter > leave or leave < 1e-7 or enter >= stop:
            continue
        # A spawn or change of orientation may start inside a margin.
        # Let the animal leave, but never advance through the wall.
        if enter < 0:
            if p - abs(u) < q - abs(v):
                if du * u >= -1.0e-10:
                    continue
                tx = 0.0
            else:
                if dv * v >= -1.0e-10:
                    continue
                tz = 0.0
        stop = max(0.0, enter - 1e-5)
        normal = (c, s) if tx >= max(tz, ty) else (-s, c) if tz >= ty else (0.0, 0.0)
    return stop, normal


def hits(g, species, x, y, z, nx, ny, nz, vault=False):
    r = min(0.2, SIZES[species][0] * 0.22)
    return _sweep(g, x, y, z, nx, ny, nz, r, -r, r, vault)[0] < 1.0


def flight(g, species, x, y, z, nx, ny, nz, vault=False):
    r, h, *_ = SIZES[species]
    f, _ = _sweep(g, x, y, z, nx, ny, nz, r, 0.11, 0.79 * h, vault)
    return x + f * (nx - x), y + f * (ny - y), z + f * (nz - z), f < 1.0


def walk(g, species, x, z, y, nx, nz, yaw):
    r, h, chest, head, skull = SIZES[species]
    dx, dz = nx - x, nz - z
    # Sweep before and after the historical trunk/floor resolver. Sliding
    # out of a tree beside an entrance must not push the hips through it.
    f, (u, v) = _sweep(g, x, y, z, nx, y, nz, r, 0.09, h, tree=False)
    # Keep the chest and nose in front of tall walls even when charging.
    # Breakable objects retain a smaller collision radius for the ram rig.
    sx, sz = sin(yaw), cos(yaw)
    if dx * sx + dz * sz > 0.0:
        for dist, radius, low in ((head, skull, h * 0.31), (chest, r * 0.87, h * 0.21)):
            i, j = dist * sx, dist * sz
            m, n = _sweep(
                g,
                x + i,
                y,
                z + j,
                nx + i,
                y,
                nz + j,
                radius,
                low,
                h,
                tree=False,
                rigid_only=True,
            )
            if m < f:
                f, (u, v) = m, n
    if f < 1.0:
        # Slide along the contacting face, then stop against the next one.
        mx, mz = x + f * (nx - x), z + f * (nz - z)
        inward = (nx - mx) * u + (nz - mz) * v
        nx -= inward * u
        nz -= inward * v
        f, _ = _sweep(g, mx, y, mz, nx, y, nz, r, 0.09, h, tree=False)
        nx, nz = mx + f * (nx - mx), mz + f * (nz - mz)
    a, b = nav.collide(nx, nz, y, r, h > 2.3, g.gone)
    if abs(a - nx) + abs(b - nz) > 1e-6:
        f, _ = _sweep(g, nx, y, nz, a, y, b, r, 0.09, h, tree=False)
        a, b = nx + f * (a - nx), nz + f * (b - nz)
    return a, b


# Maximum horizontal reach from the hips, and height to the neutral spine.
_REACH = {
    "rex": (7.45, 3.42),
    "brach": (7.1, 2.64),
    "trike": (3.88, 1.32),
    "carno": (4.27, 2.13),
    "dilo": (2.89, 1.21),
    "raptor": (2.89, 1.03),
}


_REACH.update(
    {
        k: (
            4 if k == "ptera" else max(profile[0], profile[1]) + 0.38,
            guide.MEASURES[k][0],
        )
        for k, profile in guide.PROFILES.items()
    }
)


def _faces(kind, x, y, z, gone):
    """Nearest separating face of each nearby solid in world space."""
    reach, lift = _REACH[kind]
    hip = y + lift
    panels = []
    for a, b, w, d, c, s, lo, hi, tr, tag in nav.around(
        floor(x / 5), floor(z / 5), 2 if reach > 7.0 else 1
    ):
        if tag in gone or hi < y - 0.12 or lo > y + SIZES[kind][1] + 0.68:
            continue
        u = (x - a) * c + (z - b) * s
        v = (z - b) * c - (x - a) * s
        ex = abs(u) - w
        ez = abs(v) - d
        dist = hypot(max(0.0, ex), max(0.0, ez))
        if dist > reach:
            continue
        sy = (lo + hi) * 0.5
        hh = (hi - lo) * 0.5
        ey = abs(hip - sy) - hh
        if max(ex, ez, ey) < 0.0:
            continue
        # Restrict the selected plane to its real width and height.
        if ey >= max(ex, ez):
            side = copysign(1.0, hip - sy)
            plane = (0.0, side, 0.0, -side * sy - hh)
            first = (c, 0.0, s, -a * c - b * s, w)
            second = (-s, 0.0, c, a * s - b * c, d)
        elif ex > ez:
            side = copysign(1.0, u)
            plane = (side * c, 0.0, side * s, -side * (a * c + b * s) - w)
            first = (-s, 0.0, c, a * s - b * c, d)
            second = (0.0, 1.0, 0.0, -sy, hh)
        else:
            side = copysign(1.0, v)
            plane = (-side * s, 0.0, side * c, side * (a * s - b * c) - d)
            first = (c, 0.0, s, -a * c - b * s, w)
            second = (0.0, 1.0, 0.0, -sy, hh)
        panels.append((dist, plane, first, second, tag))
    panels.sort(key=lambda p: p[0])
    return panels[:12]


def uniforms(g, species, x, y, z, yaw):
    # The mirror and main pass use the same shape, even on a paused frame.
    key = (species, x, y, z, frozenset(g.gone))
    if getattr(g, "_guard_time", None) != g.t:
        g._guard_time = g.t
        g._guard_cache = {}
    cache = g._guard_cache
    if key in cache:
        return cache[key]
    panels = _faces(species, x, y, z, g.gone)
    values = {"guardCount": len(panels)}
    if panels:
        data = np.zeros((36, 4), dtype="f")
        for j, (_, plane, a, b, _) in enumerate(panels):
            data[3 * j] = plane
            for i, edge in enumerate((a, b), 1):
                scale = 1.0 / (edge[4] + 0.025)
                data[3 * j + i] = (
                    edge[0] * scale,
                    edge[1] * scale,
                    edge[2] * scale,
                    edge[3] * scale,
                )
        values.update(guardFaces=data, guardHip=(x, y + _REACH[species][1], z))
    cache[key] = values
    return values


# A long animal turns its neck and curls its tail before the skin reaches a
# wall. Turn towards the nearest tangent. Hysteresis keeps the same turn side
# when an idle animal sways across the normal to a wall.
_CHAIN = {
    # nose reach, approximate nose Y, tail reach and tip Y
    "raptor": (1.42, 1.36, 2.55, 0.87),
    "dilo": (1.71, 1.57, 2.59, 0.99),
    "carno": (3.01, 2.28, 3.84, 1.05),
    "trike": (3.47, 1.26, 2.86, 0.62),
    "brach": (4.38, 6.42, 6.08, 1.12),
    "rex": (5.94, 3.23, 6.94, 2.77),
}


_CHAIN.update(
    {
        k: (span[0], guide.MEASURES[k][2], span[1], span[2])
        for k, span in guide.PROFILES.items()
    }
)


def bend(owner, kind, t, x, y, z, yaw, gone):
    from math import acos, exp

    stamp, last_head, last_tail = getattr(owner, "_wall_turn", (t - 0.4, 0.0, 0.0))
    if t == stamp:
        return last_head, last_tail
    dt = t - stamp if t > stamp else 0.4
    forward, side = sin(yaw), cos(yaw)
    reach, neck, length, tip = _CHAIN[kind]
    targets = [0.0, 0.0]
    for distance, plane, u, v, tag in _faces(kind, x, y, z, gone):
        nx, ny, nz, offset = plane
        if ny or (tag != -1 and tag < 10000) or v[4] < 0.39:
            continue
        dot = nx * forward + nz * side
        head = dot < 0.0
        span, height, previous = (
            (reach, neck, last_head) if head else (length, tip, last_tail)
        )
        if distance > span + 0.23 or abs(y + height + v[3]) > v[4] + 0.18:
            continue
        gap = max(0.0, x * nx + z * nz + offset - 0.13)
        if gap > abs(dot) * span:
            continue
        # Intersect the spine ray with the bounded panel, not a whole
        # infinite plane. Leave room through an open door or a broken wall.
        a = x * u[0] + z * u[2] + u[3]
        b = (side * u[2] + forward * u[0]) * (1.0 if head else -1.0)
        overlap = u[4] + 0.19 - abs(a + b * gap / max(0.01, abs(dot)))
        if overlap <= 0:
            continue
        derivative = (side * nx - forward * nz) * (1.0 if head else -1.0)
        sign = copysign(
            1.0,
            previous if abs(derivative) < 0.25 and abs(previous) > 0.3 else derivative,
        )
        clearance = min(0.999, gap / span)
        amount = acos(clearance) - acos(min(1.0, abs(dot)))
        amount *= min(1.0, overlap / 0.36)
        amount = min(1.49, amount * 1.37) if head else min(2.46, amount * 1.83)
        index = 0 if head else 1
        if amount > abs(targets[index]):
            targets[index] = amount * sign
    weight = 1.0 - exp(-15.0 * dt)
    neck = last_head + weight * (targets[0] - last_head)
    tail = last_tail + weight * (targets[1] - last_tail)
    owner._wall_turn = t, neck, tail
    return neck, tail
