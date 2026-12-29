"""Extinction sites. A metre equals one world unit. The surface of the sea is Y zero."""

from math import hypot, sin, cos, pi
import numpy as np

import island
import navigation as nav

SITES = [
    (870, -870, "Eclipse City"),
    (1740, 0, "Volcanic Island"),
    (870, 870, "The Abyss"),
    (0, -1740, "Frozen Highlands"),
    (-870, -870, "Sector Zero"),
    (-1740, 0, "Redwood Valley"),
    (0, 1740, "The Dead Fleet"),
    (-870, 870, "Lost World"),
]

# Lift hubs and the two-level emergency ward all have real second storeys.
LIFTS = (
    (894, -870, 34.0, "Helipad"),
    (-1716, 0, 18.0, "Canopy"),
    (-894, -870, 10.0, "Isolation"),
    (-24, -1740, 12.0, "Observatory"),
    (18, 1712, 15.0, "Bridge"),
)
PLATFORMS = []
LANDING = nav.landing
_CAMERA = nav.expansion.camera
HATCHES = []
_STEPS = []


def survey(k):
    """Sample individual landforms only when they are within streaming distance."""
    t = np.arange(-416, 417, 4, dtype="f4")
    u, v = np.meshgrid(t, t)
    r = np.hypot(u, v)
    a = np.arctan2(v, u)
    rim = 383 + 13 * np.sin(7 * a + k) + 9 * np.cos(11 * a - k)
    lane = np.minimum(abs(r - 311), np.minimum(abs(u), abs(v)))
    ridges = (
        np.sin(u * 0.039 + k) * np.cos(v * 0.023)
        + 0.37 * np.sin(v * 0.09 - u * 0.06)
        + 0.17 * np.sin(u * 0.17 + v * 0.13)
    )
    h = (
        6
        + ridges * 2.4
        + (0.56 + 0.44 * np.cos(u * 0.043 + k) * np.sin(v * 0.052)) ** 2
        * (12 + 6 * (k % 3))
    )
    flat = np.maximum(abs(u) - 64, abs(v) - 58)
    if k == 0:
        flat = np.maximum(abs(u) - 144, abs(v) - 136)
        lane = np.minimum(lane, np.minimum(abs(abs(u) - 48), abs(abs(v) - 48)))
        lane = np.minimum(lane, np.minimum(abs(abs(u) - 96), abs(abs(v) - 96)))
        # Depressed access ramp into the underground garage.
        basement = np.maximum(abs(u + 72) - 12, abs(v + 72) - 10)
    if k == 1:
        flat = np.minimum(flat, np.maximum(abs(u) - 19, abs(v) - 201))
        summit = np.hypot(u - 128, v + 108)
        h += (
            np.maximum(0, 125 - 1.24 * summit)
            + np.minimum(0, 3.2 * (summit - 25))
            + ridges * 2.0
        )
        lane = np.minimum(lane, abs(summit - 128))
    if k == 3:
        lake = np.hypot(u - 106, v + 72)
        flat = np.minimum(flat, lake - 58)
        h += (
            np.maximum(0, 87 - 0.64 * np.hypot(u + 129, v + 165))
            + np.maximum(0, 72 - 0.61 * np.hypot(u - 151, v - 137))
            + 6 * ridges
        )
    if k == 4:
        flat = np.minimum(flat, np.maximum(abs(u) - 25, abs(v) - 118))
    if k == 5:
        h += np.maximum(0, (abs(u) - 105) * 0.17 + 8 * ridges)
        flat = np.minimum(flat, np.maximum(abs(u) - 38, abs(v) - 112))
    if k == 7:
        lane = np.minimum(lane, abs(np.hypot(u, v) - 122))
        h += np.maximum(0, 50 - abs(r - 245)) * 0.69
        h -= np.maximum(0, 1.0 - np.hypot(u + 146, v + 144) / 64) * 44
    flat = np.minimum(flat, lane - 6)
    h = 4 + (np.maximum(0.28, h) - 4) * island.smooth(flat / 14.0)
    if k == 0:
        ramp = np.maximum(abs(u + 72) - 7, abs(v + 50) - 12)
        ramp_t = island.smooth((-v - 38) / 22)
        h -= 3.2 * np.maximum(
            island.smooth(1 - basement / 6), island.smooth(1 - ramp / 5) * ramp_t
        )
    h = (
        h * island.smooth((rim - r) / 26.0)
        - (1 - island.smooth((rim - r + 7.0) / 7.0)) * 4
    )
    if k in (2, 6):
        # Abyssal escarpment, a narrow spit for the dock, and a separate
        # submersible approach on the east side of each wreck.
        shoal = np.maximum(abs(u) - 39, abs(v) - 38)
        ocean = -11 + 4 * ridges - 36 * island.smooth((u - 91.0) / 36.0)
        if k == 6:
            # Carrier flight deck. The port stern slopes down to the launch.
            shoal = np.maximum(
                abs(u) - 22 + np.maximum(0.0, -v - 61) * 0.39, abs(v) - 82
            )
            ocean = np.minimum(ocean, -14.0)
            h = ocean + (4.0 - ocean) * island.smooth((4 - shoal) / 6.0)
            ramp = np.maximum(abs(u) - 8, abs(v - 96) - 16)
            h = np.maximum(
                h, 4.0 - np.maximum(v - 80, 0) * 0.29 - np.maximum(ramp, 0) * 2.2
            )
        else:
            h = ocean + (4 - ocean) * island.smooth((21 - shoal) / 21.0)
            h = np.maximum(
                h,
                4.0
                - np.maximum(u - 40, 0) * 0.25
                - np.maximum(0, u - 58) * 1.23
                - np.maximum(0, abs(v - 16) - 5) * 1.7
                - np.maximum(0, -u - 38),
            )
            # Offshore islets with steep margins.
            for x, z in ((-186, 90), (-103, -141), (257, 146), (-28, 232)):
                h = np.maximum(h, 17 + ridges * 4.0 - 0.38 * np.hypot(u - x, v - z))
        wreck = np.maximum(abs(u - (96 if k == 2 else 82)) - 14.0, abs(v) - 24.0)
        height = -16.0 if k == 2 else -12.0
        h = height + (h - height) * island.smooth(wreck / 10.0)
        h = -4 + (h + 4) * island.smooth((415 - np.maximum(abs(u), abs(v))) / 33.0)
        lane = np.full_like(h, 30)
    return np.ascontiguousarray(h, "f4"), np.ascontiguousarray(lane, "f4"), u, v


def trees(k, label, source, data):
    if k in (3, 6) or (k == 1 and label not in ("grass", "fig")):
        return ()
    h, l, u, v = data
    rng = np.random.default_rng(251 * k + ord(label[0]) + 17 * len(label))
    n = {
        "fig": 3600,
        "palm": 2300,
        "cover": 4300,
        "grass": 8200,
        "plantain": 4600,
        "fern": 6000,
    }[label]
    if k == 5 and label == "fig":
        n = 7300
    a, b = rng.integers(2, 206, (2, n))
    margin = (145, 58, 26, 52, 57, 33, 50, 20)[k]
    keep = (
        (h[b, a] > 0.76)
        & (l[b, a] > 7)
        & ((abs(u[b, a]) > margin) | (abs(v[b, a]) > margin))
    )
    if k == 4:
        keep &= (abs(u[b, a]) > 46) | (abs(v[b, a]) > 126)
    if k == 5:
        keep &= (abs(u[b, a]) > 34) | (abs(v[b, a]) > 52)
    if k == 2:
        keep &= (abs(u[b, a]) > 30) | (abs(v[b, a]) > 26)
    if k == 1:
        keep &= (h[b, a] < 20) & (abs(u[b, a]) > 22)
    if k == 2:
        keep &= u[b, a] < 90
    if k == 7:
        keep &= h[b, a] < 29
    a, b = a[keep], b[keep]
    if k in (5, 7):
        # Shaded understory with a quiet central path to each objective.
        canopy = label in ("palm", "fig")
        a2, b2 = rng.integers(86, 123, (2, 68 if canopy else 680))
        m, n = abs(u[b2, a2]), abs(v[b2, a2])
        open_ground = (m > 7) & (abs(m - 24) > 6) & (n > 5) & (abs(n - 42) > 6)
        if k == 7:
            open_ground = (m > 26) | (n > 14)
        if not canopy:
            open_ground = m > 4 if k == 5 else (n > 8) | (m > 26)
        open_ground &= h[b2, a2] > 0.71
        a, b = (
            np.concatenate([a, a2[open_ground]]),
            np.concatenate([b, b2[open_ground]]),
        )
    rows = source[rng.integers(len(source), size=len(a))].copy()
    x, z, _ = SITES[k]
    rows[:, 0] = x + u[b, a]
    rows[:, 2] = z + v[b, a]
    rows[:, 1] = h[b, a] - 0.1
    if label == "fig" and k in (5, 7):
        rows[:, 3] *= 1.85 if k == 5 else 1.37
    if k == 5 and label == "fig":
        # Plant at the actual corners of the suspended decks. Trunks extend
        # through the slats, leaving the gangways and the lift entrance clear.
        trunks = source[rng.integers(len(source), size=24)].copy()
        for row, (a, b) in zip(
            trunks,
            (
                (a + u, b + v)
                for a in (-24, 24)
                for b in (-42, 0, 42)
                for u in (-5, 5)
                for v in (-5, 5)
            ),
        ):
            row[:4] = x + a, 3.9, z + b, rng.uniform(1.66, 2.27)
            row[8:] = 0
        rows = np.vstack([rows, trunks])
    return rows


def camera(g, pos):
    pos = _CAMERA(g, pos)
    if g.ride or g.captured or max(abs(g.x), abs(g.z)) < 450:
        return pos
    eye = np.array([g.x, g.floor + 1.22, g.z])
    if nav.blocked(*eye, *pos, wide=0.075, gone=g.gone):
        lo, hi = 0.0, 1.0
        for _ in range(5):
            mid = (lo + hi) * 0.5
            if nav.blocked(*eye, *(eye + (pos - eye) * mid), wide=0.075, gone=g.gone):
                hi = mid
            else:
                lo = mid
        return eye + (pos - eye) * max(0.14, lo)
    return pos


def wrecks(x, z, origin, bed, ceiling):
    for a, b, w, d, top, under in HATCHES:
        if abs(x - a) < w and abs(z - b) < d:
            if origin < under:
                return bed, min(ceiling, under - 1.78)
            return max(bed, top), ceiling
    return bed, ceiling


def support(x, z, origin, gone=()):
    if origin > 1.7 and max(abs(x), abs(z)) > 450:
        for a, b, base, count, step in _STEPS:
            if abs(x - a) < 1.4 and b - count * step <= z <= b:
                stair = base + 0.2 * min(count, 1 + int((b - z) / step))
                if origin >= stair - 0.32:
                    return stair
        for a, b, w, d, y in PLATFORMS:
            if origin >= y - 0.26 and abs(x - a) <= w and abs(z - b) <= d:
                return y
    return LANDING(x, z, origin, gone)


def near_lift(g):
    if g.swimming or g.ride or g.captured or g.pinned or g.recovery or g.climb:
        return
    for x, z, y, name in LIFTS:
        if (
            abs(g.x - x) < 1.36
            and abs(g.z - z) < 1.36
            and min(abs(g.floor - 4), abs(g.floor - y)) < 0.41
        ):
            return x, z, y, name


def action(g):
    if getattr(g, "elevator", None):
        return True
    if (
        21.5 < g.x < 27
        and abs(g.z - 1740) < 1.75
        and not g.ride
        and not g.submerged
        and not g.captured
    ):
        g.x, g.z, g.floor = 19.0, 1740.0, 4.0
        g.vx = g.vz = g.vertical = 0.0
        g.audio.play("equip", gain=0.53)
        return True
    stop = near_lift(g)
    if stop is None:
        return False
    x, z, y, name = stop
    target = 4.0 if g.floor > 5 else y
    g.elevator = (g.t, x, z, g.floor, target)
    g.audio.play("equip", gain=0.59)
    g.note("Lift   /   " + ("Lobby" if target == 4 else name), 1.7)
    return True


def tick(g, dt):
    lift = getattr(g, "elevator", None)
    if lift:
        start, x, z, bottom, top = lift
        if g.ride or g.captured or g.pinned or abs(g.x - x) + abs(g.z - z) > 4.0:
            g.elevator = None
            return
        t = min(1.0, (g.t - start) / (0.5 + abs(top - bottom) / 9.0))
        g.x, g.z = x, z
        g.vx = g.vz = g.vertical = 0.0
        g.floor = bottom + (top - bottom) * t * t * (3 - 2 * t)
        if t >= 1.0:
            g.floor = top
            g.elevator = None
            g.audio.play("equip", gain=0.62)
        return
    if max(abs(g.x), abs(g.z)) < 450:
        return
    stop = near_lift(g)
    if stop and g.t >= g.alert_until:
        g.note("E   Lift to " + ("lobby" if g.floor > 5 else stop[3]), 1.0)
    if (
        21.5 < g.x < 27
        and abs(g.z - 1740) < 1.75
        and g.swimming
        and not g.submerged
        and g.t >= g.alert_until
    ):
        g.note("E   Board carrier", 1.0)
    if g.explore or g.ride or g.result:
        return
    if abs(g.x) < 404 and abs(g.z + 1740) < 404:
        exposed = abs(g.x + 24) > 10 or abs(g.z + 1740) > 10 or g.floor >= 11.9
        cold = getattr(g, "cold", 0.0)
        g.cold = min(65.0, max(0.0, cold + dt * (1.0 if exposed else -5)))
        if cold < 37 <= g.cold:
            g.note("Freezing   /   Find the observatory", 3.0)
        if g.cold >= 60 and g.t > getattr(g, "chill_at", 0):
            g.wound(4)
            g.chill_at = g.t + 4
    elif hasattr(g, "cold"):
        g.cold = 0.0
    if abs(g.x - 1740) < 400 and abs(g.z) < 400 and g.t > getattr(g, "burn_at", 0):
        u = g.x - 1740
        if hypot(u - 128, g.z + 108) < 26 or (
            u > 40 and abs(g.z + 108 - 15 * sin(u * 0.046)) < 4
        ):
            g.note("Lava   /   Get clear", 1.5)
            g.wound(9)
            g.burn_at = g.t + 1.0


def build(towns, roofs, breakables):
    nav.landing = support
    island.wrecks = wrecks
    nav.expansion.camera = camera
    for k, (x, z, _) in enumerate(SITES):
        rows = []

        def box(a, y, b, w, h, d, c=0, solid=False, breakable=False):
            idx = len(rows)
            rows.append((x + a, y, z + b, w, h, d, c))
            if solid:
                tag = -1
                if breakable:
                    tag = 400000 + len(breakables)
                    breakables[tag] = (12 + k, [idx])
                nav.add(x + a, z + b, w, d, 0.0, y - h, y + h, False, tag)

        def platform(a, y, b, w, d, c=1):
            PLATFORMS.append((x + a, z + b, w, d, y))
            roofs.append((x + a, z + b, w, d, y))
            for sx, sz, high, _ in LIFTS:
                u, v = sx - x, sz - z
                if y > high or abs(u - a) > w - 1.49 or abs(v - b) > d - 1.49:
                    continue
                for side in (-1, 1):
                    width = (w + side * (a - u) - 1.44) * 0.5
                    depth = (d + side * (b - v) - 1.44) * 0.5
                    box(u + side * (1.44 + width), y - 0.11, b, width, 0.11, d, c, True)
                    box(
                        u,
                        y - 0.11,
                        v + side * (1.44 + depth),
                        1.44,
                        0.11,
                        depth,
                        c,
                        True,
                    )
                return
            box(a, y - 0.11, b, w, 0.11, d, c, True)

        village(k, x, z, box, platform)
        towns.append(np.asarray(rows, "f4").reshape(-1, 7))
    PLATFORMS.sort(key=lambda p: -p[4])


def village(k, x, z, box, platform):
    def crate(a, b, y=4.0, c=9):
        box(a, y + 0.48, b, 0.67, 0.48, 0.47, c, True, True)
        box(a, y + 0.97, b, 0.69, 0.04, 0.49, 1)
        for s in (-1, 1):
            box(a + s * 0.44, y + 0.5, b, 0.042, 0.51, 0.49, 8)

    def bench(a, b, y=4.0, style=0):
        box(a, y + 0.43, b, 1.2, 0.42, 0.49, 1, True)
        box(a, y + 0.89, b, 1.26, 0.06, 0.53, 4)
        if style == 1:
            box(a, y + 0.99, b, 0.95, 0.095, 0.463, 12)
            box(a + 0.84, y + 1.14, b, 0.26, 0.11, 0.38, 4)
            box(a - 1.17, y + 1.36, b, 0.032, 0.84, 0.032, 6)
            box(a - 1.14, y + 1.96, b, 0.098, 0.16, 0.091, 10)
        else:
            box(a, y + 1.2, b, 0.05, 0.29, 0.05, 8)
            box(a, y + 1.46, b, 0.51, 0.35, 0.065, 8)
            box(a, y + 1.46, b + 0.067, 0.46, 0.30, 0.004, 13)
            box(a, y + 0.97, b + 0.32, 0.4, 0.018, 0.12, 1)

    def landing_pad(a, b, y, r):
        for sign in (-1, 1):
            box(a + sign * r * 0.29, y + 0.022, b, 0.30, 0.015, r * 0.48, 4)
            for j in range(-4, 5):
                box(
                    a + r * 0.97 * sign,
                    y + 0.066,
                    b + r * j * 0.25,
                    0.083,
                    0.055,
                    0.082,
                    5,
                )
        box(a, y + 0.022, b, r * 0.29, 0.015, 0.27, 4)
        for i in range(64):
            t = i * pi / 32
            box(
                a + r * 0.86 * cos(t),
                y + 0.022,
                b + r * 0.86 * sin(t),
                0.3,
                0.015,
                0.3,
                3,
            )

    def lift(a, b, y):
        for side in (-1, 1):
            box(
                a + 1.42 * side,
                (4 + y) * 0.5,
                b - 1.35,
                0.085,
                (y - 4) * 0.5,
                0.18,
                1,
                True,
            )
            box(
                a + 1.42 * side,
                (4 + y) * 0.5,
                b - 1.15,
                0.043,
                (y - 4) * 0.5,
                0.022,
                10,
            )
        for h in (4, y):
            box(a, h + 0.019, b, 1.41, 0.016, 1.41, 14)
            box(a, h + 0.67, b - 1.31, 0.96, 0.66, 0.16, 8, True)
            box(a, h + 0.86, b - 1.144, 0.42, 0.28, 0.01, 13)

    def room(a, b, w, d, h, style=0, y=4.0, gate=2.15, terrace=True):
        # A framed entrance and two side windows run through the same
        # solver as the island obstacles. Every ground-floor door is clear.
        for side in (-1, 1):
            wall = side * (w + gate) * 0.5
            box(
                a + wall,
                y + h * 0.5,
                b + d,
                (w - gate) * 0.5,
                h * 0.5,
                0.205,
                style,
                True,
                True,
            )
            box(a + side * w, y + h * 0.5, b, 0.19, h * 0.5, d, style, True, True)
            box(a + side * gate, y + 1.68, b + d + 0.23, 0.12, 1.68, 0.15, 1)
            box(
                a + side * gate,
                y + 2.48,
                b + d + 0.394,
                0.063,
                0.44,
                0.02,
                10 if style != 7 else 11,
            )
            for j in (-1, 1):
                box(
                    a + side * (w + 0.2),
                    y + 2.21,
                    b + d * 0.52 * j,
                    0.024,
                    0.9,
                    d * 0.32,
                    15,
                )
                box(
                    a + side * (w + 0.25),
                    y + 1.25,
                    b + d * 0.52 * j,
                    0.11,
                    0.066,
                    d * 0.33,
                    4,
                )
            box(a + wall, y + 2.07, b + d + 0.22, (w - gate) * 0.34, 0.83, 0.036, 15)
            box(a + wall, y + 1.13, b + d + 0.24, (w - gate) * 0.36, 0.057, 0.15, 1)
            box(a + side * w * 0.58, y + h - 0.3, b, 0.12, 0.05, d * 0.57, 5)
        lintel = h if y < 0 else 3.38
        box(a, y + lintel, b + d, 0.14 + gate, 0.157, 0.41, 1, True)
        if h > lintel + 0.2:
            box(
                a,
                y + (h + lintel + 0.17) * 0.5,
                b + d,
                gate,
                (h - lintel - 0.17) * 0.5,
                0.215,
                style,
                True,
            )
        if y == 4:
            box(a, 4.008, b, w - 0.17, 0.007, d - 0.2, 18)

        box(a, y + h * 0.5, b - d, w, h * 0.5, 0.2, style, True, True)
        if terrace is None:
            return
        if terrace:
            platform(a, y + h, b, w + 0.33, d + 0.35, 1)
        else:
            box(a, y + h - 0.11, b, w + 0.29, 0.11, d + 0.31, 1, True)

    if k == 0:
        # City blocks. The glazed buildings have traversable lobbies and
        # recessed service cores, with independently breachable shopfronts.
        for a in range(-120, 121, 48):
            for b in range(-120, 121, 48):
                if (a, b) == (-72, -72) or (abs(a) == 24 and abs(b) == 24):
                    continue
                if (a // 48 + 2 * (b // 48)) % 5 == 0:
                    for i in range(6):
                        crate(a - 10 + i * 4, b - 4)
                        box(a - 10 + i * 4, 5.8, b + 6, 0.4, 1.8, 0.4, 0, True)
                    continue
                h = 17 + (29 * a + 53 * b) % 44
                w = 11 + (a // 48) % 4
                d = 12
                room(a, b, w, d, 5.0, 2 if (a + b) % 5 == 1 else 0, gate=3.2)
                bench(a - 6, b - 7)
                crate(a + 6, b - 7)
                box(a, 9 + h * 0.5, b, w - 0.84, h * 0.5, d - 0.84, 15, True)
                for j in (-1, 1):
                    box(
                        a + j * (w - 0.89),
                        9 + h * 0.5,
                        b + d - 1,
                        0.56,
                        h * 0.5,
                        0.66,
                        1,
                    )
                    box(
                        a + j * (w - 0.89),
                        9 + h * 0.5,
                        b - d + 1,
                        0.49,
                        h * 0.5,
                        0.56,
                        0,
                    )
                box(a, 9 + h, b, w + 0.16, 0.33, d + 0.14, 1)
                box(a - 1, 10 + h, b + 5, 3.22, 1.0, 2.48, 0)
                box(a + 4, 13 + h, b, 0.07, 4.0, 0.07, 1)
                box(a + 4, 17 + h, b, 0.14, 0.14, 0.14, 11)
        for a in range(-96, 97, 48):
            for b in range(-96, 97, 48):
                for side in (-1, 1):
                    for i in range(-3, 4):
                        box(a + i, 4.025, b + side * 6, 0.247, 0.013, 0.97, 4)
                for i in range(3):
                    box(a + 6, 4.48, b + 12 + i * 8, 0.09, 0.49, 0.09, 3, True, True)
        # Open ward on two floors and stairs occupying a real stairwell.
        room(-24, 0, 10, 10, 4, 4, terrace=None)
        room(-24, 0, 10, 10, 4, 4, y=8)
        # Replace the first storey ceiling with two strips beside the stairs.
        for sign in (-1, 1):
            platform(-24 + sign * 5.65, 8.0, 0, 4.25, 10)
        platform(-24, 8.0, -8, 1.4, 2)
        _STEPS.append((x - 24, z + 2, 4, 20, 0.4))
        for i in range(20):
            box(-24, 4.1 + 0.2 * i, 1.8 - 0.4 * i, 1.36, 0.10, 0.20, 0)
            box(-24, 4.20 + 0.2 * i, 1.97 - 0.4 * i, 1.36, 0.009, 0.031, 3)
        for floor in (4.0, 8.0):
            for side in (-1, 1):
                for i in (-5, 0, 5):
                    bench(-24 + side * 6, i, floor, 1)
            bench(-24, -9, floor)
        for center in (24, -24):
            for side in (-1, 1):
                box(center + side * 3.3, 5.67, 11.9, 0.17, 1.67, 0.17, 1, True)
                box(center + side * 3.3, 5.45, 11.9, 0.19, 0.54, 0.19, 14)
                box(center + side * 2.6, 7.37, 11, 0.091, 0.036, 1.21, 5)
            box(center, 7.59, 11, 4.09, 0.147, 1.44, 7 if center < 0 else 1)
            box(center, 7.49, 12.45, 4.1, 0.048, 0.03, 5)
            box(center, 4.04, 14, 2.52, 0.04, 4.06, 18)
        for a, b in ((0.38, 1.56), (1.56, 0.38)):
            box(-24, 9.51, 10.42, a, b, 0.1, 7)
            box(-24, 9.51, 10.533, a * 0.73, b * 0.9, 0.021, 11)
        # East tower with an express rooftop lift.
        room(24, 0, 10, 10, 5, 1, terrace=None)
        for j in (-1, 1):
            box(24 + j * 6.2, 21.4, 0, 3.8, 12.4, 10, 15, True)
            box(24, 21.4, j * 6.2, 2.4, 12.4, 3.8, 15, True)
        platform(24, 34.0, 0, 10.15, 10.15)
        lift(24, 0, 34)
        landing_pad(24, 0, 34, 8.4)
        for j in (-1, 1):
            bench(24 + 6 * j, -5)
            for i in range(-2, 3):
                box(24 + 9.88 * j, 21.4, i * 4.7, 0.31, 12.4, 0.43, 0)
            box(24 + j * 7, 5, 10.49, 0.083, 1.1, 0.083, 3)
        # Basement parking with a sloping driveway cut through the terrain.
        platform(-72, 4.0, -72, 13, 10.4)
        for i in (-1, 1):
            box(-72 + 12 * i, 2.4, -72, 0.18, 1.6, 10, 0, True)
            for j in (-1, 1):
                box(-72 + 7 * i, 2.4, -72 + j * 6, 0.41, 1.6, 0.41, 1, True)
                box(-72 + 7 * i, 1.68, -72 + j * 6, 0.43, 0.37, 0.43, 14)
                box(-72 + 7 * i, 3.61, -72 + j * 6, 1.46, 0.04, 0.12, 5)
        box(-72, 2.4, -82, 12, 1.6, 0.17, 0, True)
        for i in range(-132, 133, 24):
            for s in (-1, 1):
                box(6 * s, 7.1, i, 0.108, 3.1, 0.108, 1, True, True)
                box(5 * s, 10.2, i, 1.17, 0.092, 0.12, 1)
                box(4.15 * s, 10.09, i, 0.48, 0.056, 0.15, 5)
                box(6 * s, 4.95, i, 0.14, 0.44, 0.14, 14)
    elif k == 1:
        for s in (-1, 1):
            room(s * 41, -30, 13, 17, 9, 1, gate=6)
            for i in range(4):
                crate(s * 48, -21 - i * 4)
            for i in range(-18, 19):
                box(11.74 * s, 4.1, i * 10, 0.112, 0.074, 0.14, 5)
            for j in (-1, 1):
                box(7.6 * s, 4.024, j * 183, 2.9, 0.014, 1.33, 4)
        room(-30, 21, 9, 9, 6, 0)
        bench(-34, 18)
        for i in range(12):
            box(-23, 10.6 + i, 18, 0.14, 0.55, 0.14, 4 if i % 2 else 7)
        box(-23, 22.62, 18, 0.19, 0.13, 0.19, 11)
    elif k in (2, 6):
        drydock = k == 2
        if drydock:
            room(-16, 0, 9, 11, 5, 1)
            for i in range(3):
                bench(-21, 7 * i - 7)
            for i in range(6):
                crate(-24 + i * 3, 18)
            for i in range(3):
                box(-11 + i * 6, 12, -5, 0.11, 3, 0.11, 0)
                box(-11 + i * 6, 15, -5, 0.19, 0.11, 0.19, 11)
            for j in (-1, 1):
                for i in range(6):
                    box(
                        31 + i * 4,
                        4.26 - max(0, i - 2) * 0.92,
                        16 + 5 * j,
                        0.14,
                        0.64,
                        0.14,
                        1,
                    )
        else:
            # The carrier's deck follows the walkable survey. The superstructure
            # sits on the starboard side, leaving the central landing lane open.
            room(16, -28, 5, 10, 5, 1)
            for j in (-1, 1):
                box(16 + j * 4.84, 11.9, -28, 0.15, 2.9, 10, 15, True)
                box(16, 11.9, -28 + j * 9.84, 5, 2.9, 0.15, 15, True)
            platform(16, 15, -28, 5.4, 10.5)
            lift(18, -28, 15)
            box(15, 20, -32, 0.23, 5, 0.23, 1, True)
            for h in (17.0, 20.0, 22.0):
                box(15, h, -32, 3.32, 0.14, 0.15, 4)
            box(15, 25.4, -32, 0.2, 0.2, 0.2, 11)
            landing_pad(0, 37, 4.0, 10.0)
            for s in (-1, 1):
                for i in range(-8, 9):
                    if abs(i) > 0:
                        box(s * 19.7, 4.093, i * 9, 0.15, 0.074, 0.13, 5)
                for i in range(5):
                    crate(s * 15, 14 + i * 4, 4.0, 3 if i % 2 else 1)
            for s in (-1, 1):
                box(22.62, 1.93, 0.84 * s, 0.12, 2.81, 0.11, 3)
            for i in range(11):
                box(22.62, i * 0.425, 0, 0.11, 0.074, 0.84, 3)
            # A stranded freight ship with a low accessible gangway.
            for i in range(5):
                box(
                    -63,
                    1.83 - i * 0.39,
                    20,
                    9 + i * 0.72,
                    0.21,
                    25 + i * 1.6,
                    1 if i < 3 else 7,
                )
            platform(-63, 2.11, 20, 9, 25, 0)
            for s in (-1, 1):
                for i in range(7):
                    box(
                        -63 + s * 6,
                        3.56,
                        -0.5 + i * 6,
                        1.26,
                        1.45,
                        2.71,
                        (3, 9, 1, 7)[i % 4],
                        True,
                        True,
                    )
            for i in range(39):
                t = i / 38.0
                h = 4.0 - 1.89 * t
                box(-19.5 - i, h - 0.11, 15, 0.525, 0.11, 1.75, 2, True)
                PLATFORMS.append((-19.5 - i, 1755.0, 0.525, 1.75, h))
            room(-63, 34, 3.75, 4, 4, 1, y=2.11)
        if drydock:
            # A flooded basalt passage northeast of the lab. The sloping trench
            # leaves a clear return route, with open water at both ends.
            for j in range(10):
                b = -3.6 * j
                roof = -20 + 1.25 * np.sin(j * 0.56)
                for side in (-1, 1):
                    a = 138 + side * (7.7 + 1.17 * np.sin(j * 1.8))
                    box(a, -34, b, 2.26, 17.4, 1.88, 20, True)
                    box(a - side * 1.75, roof - 1.8, b, 1.18, 3.15, 1.86, 20, True)
                    for r in range(6):
                        u = a - side * (2.38 + 0.47 * np.cos(11 * r + 3.7 * j))
                        h = -30 + np.sin(j + r * 0.83) * 4.7
                        box(
                            u,
                            h,
                            b + 1.37 * np.sin(2.66 * r),
                            0.047,
                            0.36 + 0.28 * np.sin(r),
                            0.055,
                            23,
                        )
                        box(
                            u - side * 0.106,
                            h + 0.13,
                            b + 1.37 * np.sin(2.66 * r),
                            0.16,
                            0.035,
                            0.084,
                            23,
                        )
                box(138, roof, b, 6.82, 1.8, 1.87, 20, True)
                HATCHES.append((1008.0, 870 + b, 6.92, 1.94, roof + 1.86, roof - 1.9))
            room(96, 0, 10, 12, 7, 1, y=-16, gate=3, terrace=False)
            HATCHES.append((966.0, 870.0, 10.29, 12.31, -9.0, -9.22))
            for i in range(-2, 3):
                for s in (-1, 1):
                    box(96 + s * 7.2, -13.04, i * 4, 0.23, 2.96, 0.23, 6, True)
                    box(96 + s * 7.2, -13.04, i * 4, 0.26, 2.08, 0.26, 10)
            bench(96, -8, -16)
            for j in range(5):
                crate(101, 4 * j - 7, -16.0, 7)
            for j in range(1, 9):
                for side in (-1, 1):
                    box(96 + side * 3, -10.94, 13 + j * 2, 0.12, 0.11, 0.12, 10)
            # A deep passage from the research habitat to the abyss.
            for j in range(18):
                b = -20 - j * 4
                roof = -6.5 - 1.3 * cos(j * 1.23)
                for sign in (-1, 1):
                    for h in range(4):
                        a = 96 + sign * (10.4 - h * 0.86 + sin(h * 1.9 + j * 0.65))
                        box(
                            a,
                            roof - 11 + 3 * h,
                            b,
                            2.8,
                            0.74 + abs(sin(h + j)) * 1.1,
                            2.9,
                            19,
                            True,
                        )
                    box(
                        96 + sign * (5.1 + sin(j)),
                        roof - 2,
                        b,
                        0.24,
                        0.9 + 0.8 * cos(j * 0.45),
                        0.25,
                        17,
                    )
                    for seed in (0.0, 0.42, 0.93):
                        box(
                            96 + sign * (5.1 + sin(j) + seed),
                            roof - 2.3,
                            b + seed,
                            0.12,
                            0.36,
                            0.11,
                            17,
                        )
                box(96, roof, b, 10.2, 1.39, 2.05, 19, True)
                HATCHES.append((966.0, 870 + b, 10.2, 2.05, roof + 1.39, roof - 1.39))

        else:
            room(82, 0, 4, 14, 5, 1, y=-12, gate=2.5, terrace=False)
            HATCHES.append((82.0, 1740.0, 4.29, 14.31, -7.0, -7.22))
            bench(82, -10, -12)
            for i in range(6):
                box(
                    82,
                    -8 - i * 0.26,
                    -15 - i * 0.9,
                    4.0 - i * 0.49,
                    1.9 - 0.24 * i,
                    0.49,
                    1,
                    True,
                )
            box(82, -5.4, -4, 1.9, 1.6, 3.2, 8, True)
            box(82, -3.3, -4, 0.074, 1, 0.074, 1)
            box(82, -2.3, -4, 0.15, 0.13, 0.12, 11)
    elif k in (3, 4):
        top = 12 if k == 3 else 10
        room(-24, 0, 10, 10, top - 4, 4 if k == 3 else 1)
        lift(-24, 0, top)
        for s in (-1, 1):
            bench(-24 + s * 5, -6)
            for i in range(3):
                crate(-24 + s * 8, 5 * i - 5)
            room(27, s * 23, 11, 15, 5, 0)
            bench(19, s * 23)
        if k == 3:
            box(-30, 15, -4, 0.22, 3, 0.22, 1, True)
            for j in range(-7, 8):
                box(-30 + j * 0.54, 17 - j * j * 0.026, -4, 0.28, 0.157, 2.6, 4)
            box(-30, 18.3, -4, 0.08, 1.3, 0.08, 1)
            box(-30, 19.6, -4, 0.12, 0.12, 0.12, 7)
            # Packed snow and icicles collect under the eaves.
            for a, b, w, d in [(-24, 0, 10, 10), (27, 23, 11, 15), (27, -23, 11, 15)]:
                if a > 0:
                    box(a, 9.01, b, w + 0.3, 0.083, d + 0.3, 16)
                for j in range(-int(w), int(w)):
                    h = 0.13 + 0.37 * abs(cos(j * 1.61))
                    box(
                        a + j,
                        (top if a < 0 else 9) - h,
                        b + d + 0.35,
                        0.041,
                        h,
                        0.04,
                        16,
                    )
        else:
            # Containment cells with breaches in the fronts.
            for i in range(4):
                a = -37 + i * 24
                room(a, -46, 10, 10, 5, 0)
                for j in range(-9, 10):
                    if abs(j) > 2:
                        box(a + j, 6.35, -35.7, 0.08, 2.35, 0.08, 1)
                box(a, 8.3, -35.53, 1.95, 0.12, 0.22, 11)
                bench(a, -52)
            for s in (-1, 1):
                for i in range(-2, 3):
                    box(52 * s, 6.84, i * 19, 0.33, 2.84, 0.33, 1, True)
                    for j in range(4):
                        box(52 * s, 5.4 + j * 1.1, i * 19, 0.06, 0.053, 9.5, 10)
    elif k == 5:
        # Walkable canopy loop with raised huts on the corner platforms.
        for a in (-24, 24):
            for b in (-42, 0, 42):
                for s in (-1, 1):
                    for h in (-1, 1):
                        box(a + s * 5, 10.85, b + h * 5, 0.42, 6.85, 0.42, 2, True)
                        box(a + s * 5, 17.36, b + h * 5, 0.92, 0.26, 0.92, 1)
                        for side in (-1, 1):
                            box(
                                a + s * 5.34,
                                17.04,
                                b + h * 5 + side * 0.69,
                                0.13,
                                0.34,
                                0.074,
                                3,
                            )
                    box(a + s * 5, 17.55, b, 0.29, 0.34, 7.21, 2)
                    box(a, 17.55, b + s * 5, 7.21, 0.34, 0.29, 2)

                platform(a, 18.0, b, 7.2, 7.2, 2)
                if b != 0:
                    room(a, b, 3.1, 3.1, 4, 2, y=18)
            for b in (-21, 21):
                platform(a, 18, b, 1.4, 14.0, 2)
                for j in (-1, 1):
                    box(a + j * 1.35, 18.7, b, 0.099, 0.059, 14, 2)
                    for i in range(-6, 7):
                        box(a + j * 1.35, 18.38, b + i * 2, 0.052, 0.38, 0.052, 1)
        for b in (-42, 0, 42):
            platform(0, 18, b, 17, 1.4, 2)
            for j in (-1, 1):
                box(0, 18.7, b + j * 1.35, 17, 0.059, 0.099, 2)
        lift(24, 0, 18)
    else:
        for i in range(7):
            a, b = -20 + i * 3.7, 8.0 * sin(i * 3.41)
            for j in range(23):
                r = j * pi * 2 / 23
                box(a + 2.05 * cos(r), 4.19, b + 1.7 * sin(r), 0.33, 0.19, 0.3, 2)
            for j in range(4):
                for t in range(3):
                    box(
                        a + 0.83 * cos(j * 1.9),
                        4.16 + t * 0.28,
                        b + 0.83 * sin(j * 1.9),
                        0.27 - 0.054 * t,
                        0.15,
                        0.26 - 0.05 * t,
                        4,
                    )


_drift = np.random.default_rng(7421).random((1470, 6), dtype="f4")


def weather(g, cam, vp, f, cloud):
    """Reuse the game's particle stream. Falling snow becomes a whiteout in storms."""
    snow = cam[2] < -1300 and abs(cam[0]) < 430
    volcano = cam[0] > 1300 and abs(cam[2]) < 430
    if not (snow or volcano):
        return
    t = g.t
    seed = _drift[: int(645 + 800 * g.storm) if snow else 325]
    rows = np.zeros((len(seed), 12), "f4")
    drift = t * (1.42 + 2.4 * g.storm)
    rows[:, 0] = (
        cam[0]
        + (seed[:, 0] * 32 - cam[0] + drift + 0.34 * np.sin(t + 18 * seed[:, 3])) % 32
        - 16
    )
    rows[:, 1] = (
        cam[1] + (seed[:, 1] * 21 - cam[1] - t * (0.84 + 0.73 * seed[:, 4])) % 21 - 10.5
    )
    rows[:, 2] = cam[2] + (seed[:, 2] * 32 - cam[2] + drift * 0.29) % 32 - 16
    rows[:, 6] = 0.011 + 0.027 * seed[:, 5]
    rows[:, 8:11] = (0.88, 0.93, 1.0) if snow else (0.18, 0.13, 0.105)
    rows[:, 11] = 0.47 + 0.35 * seed[:, 3]
    if snow:
        for x, z, y in ((-24, -1740, 12), (27, -1717, 9), (27, -1763, 9)):
            inside = (
                (abs(rows[:, 0] - x) < 11)
                & (abs(rows[:, 2] - z) < 15)
                & (rows[:, 1] < y)
            )
            rows[inside, 11] = 0.0
    cloud([rows], vp, f)
    if volcano:
        u, v = cam[0] - 1868, cam[2] + 108
        if u * u + v * v > 300**2:
            return
        age = (seed[:, 0] + t * 0.081) % 1
        rows[:, 0] = (
            1868
            - 48.0 * age
            + np.cos(seed[:, 2] * 31.0) * (6.0 + 23 * age) * seed[:, 3]
        )
        rows[:, 2] = -108 + np.sin(seed[:, 2] * 31.0) * (6.0 + 25 * age) * seed[:, 3]
        rows[:, 1] = 72.0 + 144 * age
        rows[:, 6] = 3 + 14 * age
        rows[:, 7] = -1.0
        rows[:, 8:11] = (0.19, 0.167, 0.147)
        rows[:, 11] = 0.49 * (1.0 - age)
        cloud([rows], vp, f)
        age = (seed[:, 3] + t * 0.29) % 1
        rows[:, 0] = 1868 + np.cos(seed[:, 2] * 31.0) * (12 + 39 * age) * seed[:, 5]
        rows[:, 2] = -108 + np.sin(seed[:, 2] * 31.0) * (14 + 39 * age) * seed[:, 5]
        rows[:, 1] = 84.0 + (131.0 + 135 * seed[:, 4]) * age - 229.0 * age**2
        rows[:, 6] = 0.15 + 0.59 * seed[:, 4]
        rows[:, 8:11] = (2.35, 0.58, 0.052)
        rows[:, 11] = 0.96 * (1.0 - age)
        cloud([rows], vp, f, True)
