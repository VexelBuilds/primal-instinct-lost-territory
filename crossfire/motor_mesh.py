"""Original metre-scale 4x4 and dune buggy geometry. Forward is -Z.
Each vehicle is a single indexed draw, with a separate pivot for each wheel,
the steering column, the radio whip, and the spring-mounted body.
"""

import numpy as np
from geometry import pi, sin, cos, X, Y, Z, unit
from functools import lru_cache

black = "161c1f"
rubber = "222528"
iron = "343c43"
gray = "525c63"
alloy = "9aa5a5"
silver = "dee0d7"
ivory = "f4edd7"
brass = "b59b63"
yellow = "e9a222"
red = "c12d17"
teal = "174347"
chrome = 2
paint = 1
tire = 3
glass = 4
head = 5
tail = 6
side = 7
seat = 8
mesh = 9
sticker = 10


def normalize(q):
    return q / np.maximum(1e-8, np.linalg.norm(q, axis=-1, keepdims=True))


def grid(h, w, wrap=True):
    i, j = np.indices((h - 1, w if wrap else w - 1))
    a = i * w + j
    b = i * w + (j + 1) % w
    return np.stack((a, b, b + w, b + w, a + w, a), axis=-1).reshape(-1, 3)


@lru_cache(None)
def cube(bevel):
    """A split grid lets flat panels share a narrow polished bevel."""
    vs, fs = [], []
    for k in range(3):
        for side in [-1, 1]:
            edge = np.array([-1, -0.5, 0.5, 1] if bevel else [-1, 1])
            p, q = np.meshgrid(edge, edge)
            P = np.stack((p * 0 + side, p, q), axis=-1)
            P = np.roll(P, k, axis=2).reshape(-1, 3)
            fs.append(grid(len(edge), len(edge), False) + len(vs) * len(P))
            vs.append(P)
    return np.vstack(vs), np.vstack(fs)


class Mesh:
    def __init__(self):
        self.data, self.indices = [], []
        self.joint = 0
        self.count = 0

    def push(self, v, n, f, c, m, uv=None):
        v = np.asarray(v).reshape(-1, 3)
        n = np.asarray(n).reshape(-1, 3)
        a = np.empty((len(v), 13), "f")
        a[:, :3] = v
        a[:, 3:6] = n
        a[:, 6:9] = np.array(list(bytes.fromhex(c))) / 255.0
        a[:, 9] = m
        a[:, 10] = self.joint
        a[:, 11:] = 0 if uv is None else uv
        self.data.append(a)
        self.indices.append(f + self.count)
        self.count += len(v)

    def box(self, x, y, z, w, h, d, c, m=0, rx=0, ry=0, rz=0, bevel=0, rot=None):
        half = np.array([w, h, d]) * 0.5
        b = min(0.93 * half.min(), bevel)
        V, F = cube(b > 0)
        if b:
            p = np.sign(V) * (half - b * (np.abs(V) < 1))
            q = np.clip(p, -half + b, half - b)
            n = normalize(p - q)
            p = q + b * n
        else:
            p = V * half
            n = V * 0
            for k in range(3):
                n[8 * k : 8 * k + 8, k] = V[8 * k : 8 * k + 8, k]
        if rot is not None or rx or ry or rz:
            a = (Y(ry) @ X(rx) @ Z(rz) if rot is None else rot)[:3, :3].T
            p, n = p @ a, n @ a
        self.push(p + [x, y, z], n, F, c, m)

    def tube(self, points, r, c, m=0, n=9, loop=False):
        p = np.array(points, float)
        d = normalize(np.diff(np.vstack([p, p[0]]) if loop else p, axis=0))
        t = (
            normalize(d + np.roll(d, 1, axis=0))
            if loop
            else normalize(np.vstack((d[:1], d[1:] + d[:-1], d[-1:])))
        )
        a = np.eye(3)[np.argmin(abs(t[0]))]
        axes = []
        for j in t:
            a = a - j * (a @ j)
            if a @ a < 1e-6:
                a = np.cross(j, np.eye(3)[np.argmin(abs(j))])
            a = unit(a)
            axes.append(a)
        u = np.array(axes)
        angle = np.arange(n) * 2 * pi / n
        N = (
            u[:, None, :] * np.cos(angle)[None, :, None]
            + np.cross(t, u)[:, None, :] * np.sin(angle)[None, :, None]
        )
        P = p[:, None, :] + N * np.broadcast_to(r, (len(p),))[:, None, None]
        F = grid(len(p) + int(loop), n) % (n * len(p))
        if not loop:
            cap = np.array([[0, i + 1, i] for i in range(1, n - 1)])
            F = np.vstack((F, cap, cap + (len(p) - 1) * n))
        self.push(P, N, F, c, m)

    def disc(self, x, y, z, r, h, c, m=0, rx=0, ry=0, n=16):
        """Round badge, hub or lens, normal along local +Z."""
        angle = np.arange(n) * 2 * pi / n
        R = (Y(ry) @ X(rx))[:3, :3].T
        vec = np.column_stack((np.cos(angle), np.sin(angle), np.zeros(n)))
        N = np.vstack(
            (
                np.broadcast_to([0, 0, -1], (n, 3)),
                vec,
                vec,
                np.broadcast_to([0, 0, 1], (n, 3)),
            )
        )
        P = np.tile(vec * r, (4, 1))
        P[: 2 * n, 2] -= h * 0.5
        P[2 * n :, 2] += h * 0.5
        cap = np.array([[0, i + 1, i] for i in range(1, n - 1)])
        F = np.vstack((grid(2, n) + n, cap, cap + 3 * n))
        self.push(P @ R + [x, y, z], N @ R, F, c, m)

    def label(self, i, x, y, z, w, h, c, rx=0, ry=0):
        uv = np.array([[0, 0], [1, 0], [1, 1], [0, 1]])
        v = np.column_stack(((uv - 0.5) * [w, -h], np.zeros(4)))
        R = (Y(ry) @ X(rx))[:3, :3].T
        self.push(
            v @ R + [x, y, z],
            np.tile(R[2], (4, 1)),
            np.array([[0, 1, 2], [2, 3, 0]]),
            c,
            sticker + i,
            uv,
        )

    def packet(self):
        return np.vstack(self.data).astype("f4"), np.vstack(self.indices).astype("i4")


def wheel():
    """Outward hub face lies in XY plane. Nominal radius .43 m."""
    obj = Mesh()
    box, tube, disc = obj.box, obj.tube, obj.disc
    angle = np.arange(36) * 2 * pi / 36
    profile = np.array(
        [
            (0.199, -0.127),
            (0.246, -0.148),
            (0.337, -0.164),
            (0.381, -0.158),
            (0.411, -0.128),
            (0.412, 0.124),
            (0.381, 0.158),
            (0.337, 0.164),
            (0.246, 0.148),
            (0.199, 0.127),
            (0.199, -0.127),
        ]
    )
    a, w = np.meshgrid(angle, profile[:, 0])
    v = np.dstack((w * np.cos(a), w * np.sin(a), a * 0 + profile[:, 1, None]))
    normals = normalize(
        np.cross(np.gradient(v, axis=0), np.roll(v, 1, axis=1) - np.roll(v, -1, axis=1))
    )
    obj.push(v, normals, grid(len(profile), 36), rubber, tire)
    for j in range(28):
        for s in (-1, 1):
            ang = j * pi / 14 + s * 0.026
            ax = Z(ang)
            box(
                -0.412 * sin(ang),
                0.412 * cos(ang),
                0.089 * s,
                0.066,
                0.038,
                0.167,
                "26292b",
                tire,
                rot=ax @ Y(0.24 * s),
            )
            box(
                -0.381 * sin(ang),
                0.381 * cos(ang),
                0.148 * s,
                0.064,
                0.082,
                0.048,
                "242629",
                tire,
                rot=ax @ X(-0.33 * s) @ Y(0.18 * s),
            )
    for r, z, c in (
        (0.333, 0.163, "363a3a"),
        (0.27, 0.157, "393d3e"),
        (0.217, 0.141, alloy),
    ):
        tube(
            np.column_stack((r * np.cos(angle), r * np.sin(angle), angle * 0 + z)),
            0.005 if r > 0.24 else 0.012,
            c,
            tire if r > 0.24 else chrome,
            n=5,
            loop=True,
        )
    disc(0, 0, 0, 0.218, 0.254, black, n=32)
    disc(0, 0, 0.127, 0.19, 0.016, "242525", chrome, n=24)
    for j in range(8):
        a = j * 0.25 * pi
        box(
            -0.135 * sin(a),
            0.135 * cos(a),
            0.156,
            0.048,
            0.148,
            0.05,
            gray,
            chrome,
            rz=a,
        )
        disc(-0.196 * sin(a), 0.196 * cos(a), 0.159, 0.009, 0.022, silver, chrome, n=6)
        disc(-0.064 * sin(a), 0.064 * cos(a), 0.188, 0.012, 0.021, silver, chrome, n=6)
    disc(0, 0, 0.162, 0.085, 0.04, iron, chrome)
    disc(0, 0, 0.192, 0.046, 0.029, "626763", chrome, n=10)
    return obj.packet()


# Offsets along the body are shared by the mesh, skeletal pose and ground shadows.
# Hub offsets, wheel scale, then driver's hip. Shaft coordinates are shared
# by the mesh generator, pilot, camera, muzzle and suspension.
EXTRA_SPECS = {
    2: (0.975, 0.489, 1.63, 1.17, -0.40, 1.116, 0.00),
    3: (0, 0.327, 0.731, 0.78, 0, 0.863, 0.095),
    4: (0.484, 0.30, 0.734, 0.706, 0, 0.875, 0.094),
    5: (0.882, 0.413, 1.48, 0.984, -0.396, 0.983, 0.128),
    6: (1.00, 0.484, 1.53, 1.15, -0.396, 1.121, 0.137),
    7: (0.97, 0.06, 1.6, 1.19, -0.39, 0.93, 0.212),
    8: (0.915, 0.093, 1.25, 1.47, -0.392, 0.926, -0.305),
    9: (0.529, 0.05, 1.02, 0.706, 0, 0.873, 0.117),
    10: (0.97, 0.06, 1.6, 1.19, -0.39, 1.085, -0.214),
}


def spec(kind):
    if kind >= 2:
        return EXTRA_SPECS[kind]
    return (
        (0.701, 0.343, 0.997, 0.813, -0.30, 0.813, 0.134)
        if kind
        else (0.879, 0.417, 1.269, 1.0, -0.396, 0.988, 0.224)
    )


def pilot(kind):
    return spec(kind)[4:]


def wheel_center(kind):
    x, y, z = pilot(kind)
    if kind in (3, 4, 9):
        return np.array([x, y + 0.289, z - 0.50])
    return np.array([x, y + 0.38, z - 0.507])


def cockpit(obj, kind):
    box, tube, disc = obj.box, obj.tube, obj.disc
    x, y, z = pilot(kind)
    for s in (-1, 1):
        a = abs(x) * s
        box(a, y - 0.149, z - 0.085, 0.53, 0.136, 0.513, "252829", seat, bevel=0.046)
        box(
            a,
            y + 0.122,
            z + 0.257,
            0.519,
            0.625,
            0.122,
            "242b2e",
            seat,
            rx=0.12,
            bevel=0.048,
        )
        box(
            a,
            y + 0.444,
            z + 0.295,
            0.321,
            0.15,
            0.115,
            "24282a",
            seat,
            rx=0.12,
            bevel=0.044,
        )
        for sign in (-1, 1):
            box(
                a + 0.223 * sign,
                y + 0.105,
                z + 0.193,
                0.075,
                0.506,
                0.107,
                "393b39",
                seat,
                rx=0.133,
                bevel=0.031,
            )
        for i in range(4):
            box(
                a,
                y - 0.012 + i * 0.082,
                z + 0.184 + i * 0.011,
                0.36,
                0.019,
                0.032,
                "52473b",
                seat,
            )
    x, y, z = wheel_center(kind)
    box(0, y - 0.052, z - 0.194, 1.18 if kind else 1.53, 0.245, 0.22, iron, bevel=0.044)
    for j in range(3):
        for r, depth, c in (
            (0.056, 0, alloy),
            (0.05, 0.008, black),
            (0.006, 0.015, "fcaf37"),
        ):
            disc(
                x + (j - 1) * 0.127,
                y + 0.019,
                z - 0.086 + depth,
                r,
                0.019,
                c,
                head if r < 0.01 else chrome,
            )
    # Recessed, backlit instrument faces and ribbed passenger vents.
    for j in range(3):
        for step in range(9):
            theta = (step - 4) * 0.56
            box(x + (j - 1)*.127 + .041*sin(theta), y+.019+.041*cos(theta), z-.063,
                .004, .011, .004, "fc6136" if step==8 else "dddac2", side, rz=-theta)
    for j in range(7):
        box(.337+.034*j, y-.042, z-.079, .017,.105,.023, black, bevel=.004)
    tube([(.176,y-.042,z-.061),(.217,y-.146,z+.046),(.092,y-.242,z+.068),(.075,y-.402,z+.079)],.008,rubber,n=5)
    for j in range(5):
        box(
            -0.128 + j * 0.062,
            y - 0.045,
            z - 0.081,
            0.045,
            0.052,
            0.034,
            red if j == 0 else gray,
            bevel=0.007,
        )
    tube([(x, y - 0.067, z - 0.156), (x, y, z)], 0.037, iron)
    tube([(0, y - 0.58, z + 0.21), (0, y - 0.246, z + 0.176)], 0.018, alloy, chrome)
    box(0, y - 0.248, z + 0.174, 0.071, 0.088, 0.072, black, bevel=0.029)
    obj.joint = 5
    a = np.arange(24) * pi / 12
    tube(
        np.column_stack((0.187 * np.cos(a), 0.179 * np.sin(a), -0.054 * np.sin(a)))
        + [x, y, z],
        0.018,
        "1c1b1a",
        seat,
        loop=True,
    )
    for j in (0, pi, -pi / 2):
        tube(
            [(x, y, z), (x + 0.18 * cos(j), y + 0.173 * sin(j), z - 0.054 * sin(j))],
            0.022,
            iron,
            chrome,
        )
    disc(x, y, z, 0.047, 0.059, gray, chrome, rx=-0.30)
    obj.joint = 0


def running_gear(obj, kind):
    box, tube = obj.box, obj.tube
    x, y, z, k = spec(kind)[:4]
    box(0, y + 0.08, 0, 1.27 * k, 0.229 * k, 3.28 * k, black, bevel=0.041)
    for i in (-1, 1):
        tube([(-x, y, z * i), (x, y, z * i)], 0.066 * k, iron, chrome)
        for s in (-1, 1):
            p = np.array([s * x, y, i * z])
            tube(
                [p, p + [-s * 0.42 * k, 0.32 * k, -i * 0.08 * k]],
                0.053 * k,
                red if kind else yellow,
                paint,
            )
            for j in (-1, 1):
                tube(
                    [p, p + [-s * 0.48 * k, 0.123 * k, j * 0.379 * k]],
                    0.042 * k,
                    iron,
                    chrome,
                )
            axis = np.linspace(0, pi * 12, 52)
            coil = np.stack(
                (
                    x * 0.727 * s + 0.072 * k * np.cos(axis),
                    y + k * (0.008 + 0.009 * axis),
                    i * z + 0.072 * k * np.sin(axis),
                ),
                axis=1,
            )
            tube(coil, 0.012 * k, brass, chrome, n=5)
    for s in (-1, 1):
        tube(
            [
                (s * 0.84 * k, 0.513 * k, -0.815 * k),
                (s * 1.008 * k, 0.462 * k, -0.681 * k),
                (s * 1.008 * k, 0.462 * k, 0.632 * k),
                (s * 0.722 * k, 0.51 * k, 0.84 * k),
            ],
            0.044 * k,
            iron,
            chrome,
        )
        box(s * 0.84 * k, 0.482 * k, 0, 0.295 * k, 0.045 * k, 1.31 * k, gray, mesh)
        for i in (-1, 1):
            box(
                s * 0.93 * k,
                0.36 * k,
                i * 0.506 * k,
                0.069 * k,
                0.22 * k,
                0.084 * k,
                iron,
                chrome,
                rz=-s * 0.28,
            )


def jeep(obj):
    box, tube, disc, label = obj.box, obj.tube, obj.disc, obj.label
    # Separate side sills, rear tub and hood leave an open footwell.
    box(0, 0.58, 0, 1.66, 0.18, 3.56, iron, bevel=0.039)
    box(0, 0.881, -1.23, 1.483, 0.605, 1.237, yellow, paint, bevel=0.076)
    box(0, 1.194, -1.23, 1.534, 0.135, 1.24, "f5ab25", paint, rx=-0.038, bevel=0.047)
    box(0, 1.261, -1.27, 0.972, 0.056, 0.915, yellow, paint, rx=-0.038, bevel=0.027)
    for s in (-1, 1):
        box(0.409 * s, 1.299, -0.984, 0.122, 0.024, 0.342, iron, rx=-0.038)
        for j in range(6):
            box(
                0.409 * s,
                1.312 - 0.0019 * j,
                -0.857 - 0.049 * j,
                0.115,
                0.012,
                0.018,
                gray,
                chrome,
                rx=0.09,
            )
    label(2, 0, 1.284, -1.438, 0.58, 0.198, "283538", rx=-pi / 2 - 0.038, ry=pi)
    # Tall vertical intake and twin recessed round lamps.
    box(0, 0.916, -1.842, 1.466, 0.423, 0.073, "cc8923", paint, bevel=0.029)
    for j in range(-3, 4):
        box(j * 0.106, 0.936, -1.882, 0.065, 0.335, 0.035, "101b1c", mesh, bevel=0.017)
    box(0, 0.544, -1.924, 1.964, 0.214, 0.234, "303638", bevel=0.037)
    box(0, 0.585, -2.033, 0.65, 0.201, 0.115, "1b2123", bevel=0.022)
    box(0, 0.634, -2.102, 0.538, 0.099, 0.071, alloy, chrome, bevel=0.016)
    box(0, 0.637, -2.141, 0.406, 0.044, 0.015, black)
    for s in (-1, 1):
        for r, z, c, m in (
            (0.144, -1.887, black, 0),
            (0.124, -1.913, silver, chrome),
            (0.105, -1.933, "fff9d6", head),
        ):
            disc(0.562 * s, 0.956, z, r, 0.041, c, m, n=24)
        tube(
            [
                (0.902 * s, 0.63, -1.934),
                (0.584 * s, 0.642, -1.981),
                (0.452 * s, 0.69, -1.98),
                (0.358 * s, 0.897, -1.98),
                (0, 0.897, -1.98),
            ],
            0.034,
            iron,
            chrome,
        )
        tube(
            [
                (0.539 * s, 0.484, -2.007),
                (0.527 * s, 0.439, -2.104),
                (0.475 * s, 0.42, -2.13),
                (0.424 * s, 0.456, -2.113),
                (0.415 * s, 0.503, -2.014),
            ],
            0.021,
            red,
            paint,
        )
        disc(0.889 * s, 0.572, -2.042, 0.046, 0.039, "ef8624", side)
        # Stub doors and pressed steel steps.
        box(0.768 * s, 0.795, 0.004, 0.13, 0.391, 1.47, yellow, paint, bevel=0.041)
        box(0.768 * s, 0.995, 0.004, 0.14, 0.06, 1.442, "1d2e31", bevel=0.019)
        box(0.834 * s, 0.685, 0.012, 0.016, 0.106, 1.361, teal, paint)
        box(0.84 * s, 0.636, 0.012, 0.017, 0.012, 1.329, ivory)
        box(0.841 * s, 0.924, 0.502, 0.044, 0.048, 0.196, black, bevel=0.014)
        label(0, 0.838 * s, 0.851, -0.013, 0.612, 0.184, "1d302f", ry=s * pi / 2)
        for j in (-1, 1):
            box(
                0.837 * s,
                0.805 + 0.111 * j,
                -0.57,
                0.052,
                0.069,
                0.133,
                iron,
                chrome,
                bevel=0.017,
            )
        for j in (-1, 1):
            # Curved segmented fenders over the knobby tread.
            z = 1.269 * j
            box(0.861 * s, 0.967, z, 0.398, 0.114, 0.838, black, bevel=0.041)
            box(0.853 * s, 1.027, z, 0.386, 0.036, 0.774, yellow, paint, bevel=0.015)
            for k in (-1, 1):
                box(
                    0.863 * s,
                    0.841,
                    z + 0.49 * k,
                    0.392,
                    0.112,
                    0.341,
                    "202a2a",
                    rx=0.959 * k,
                    bevel=0.035,
                )
            box(
                0.824 * s,
                0.536,
                z + 0.519,
                0.351,
                0.415,
                0.035,
                "262424",
                tire,
                rx=0.099,
            )
        box(0.951 * s, 1.032, -1.635, 0.129, 0.059, 0.072, "ff9424", side, bevel=0.018)
        # A bent steel cage with a visible bare windscreen opening.
        tube(
            [
                (0.763 * s, 1.078, -0.673),
                (0.738 * s, 1.865, -0.34),
                (0.725 * s, 1.933, -0.245),
                (0.725 * s, 1.933, 0.72),
                (0.725 * s, 1.872, 0.831),
                (0.753 * s, 1.125, 1.542),
            ],
            0.043,
            iron,
            chrome,
        )
        tube([(0.754 * s, 0.894, 0.69), (0.725 * s, 1.931, 0.69)], 0.046, black)
        tube([(0.742 * s, 1.355, -0.559), (0.941 * s, 1.409, -0.476)], 0.019, iron)
        box(
            0.942 * s,
            1.419,
            -0.448,
            0.191,
            0.158,
            0.081,
            black,
            ry=-s * 0.47,
            bevel=0.029,
        )
        box(
            0.922 * s,
            1.419,
            -0.401,
            0.155,
            0.119,
            0.016,
            "54717b",
            glass,
            ry=-s * 0.47,
            bevel=0.007,
        )
    for z in (-0.298, 0.693):
        tube([(-0.729, 1.931, z), (0.729, 1.931, z)], 0.044, "2c3336", chrome)
    box(0, 1.366, -0.587, 1.446, 0.046, 0.075, black, rx=0.34)
    for s in (-1, 1):
        tube(
            [(0.734 * s, 1.177, 0.968), (-0.733 * s, 1.88, 0.703)], 0.022, iron, chrome
        )
        box(0.512 * s, 1.953, -0.309, 0.075, 0.152, 0.102, alloy, chrome)
    box(0, 2.012, -0.309, 1.191, 0.125, 0.14, iron, bevel=0.036)
    for j in range(13):
        box(
            (j - 6) * 0.085,
            2.019,
            -0.382,
            0.071,
            0.06,
            0.026,
            "eff6fa",
            head,
            bevel=0.007,
        )
    # Removable fuel cans, straps, rescue tools, tailgate and number plate.
    box(0, 0.894, 1.297, 1.511, 0.621, 1.189, yellow, paint, bevel=0.046)
    box(0, 1.194, 1.27, 1.423, 0.064, 0.942, black, bevel=0.023)
    box(0, 0.544, 1.928, 1.96, 0.201, 0.248, "303638", bevel=0.035)
    box(0, 0.575, 2.059, 0.58, 0.139, 0.025, "17262a", bevel=0.01)
    label(1, 0, 0.575, 2.074, 0.527, 0.126, ivory)
    for s in (-1, 1):
        box(0.668 * s, 0.921, 1.911, 0.191, 0.327, 0.092, "1d2424", bevel=0.028)
        box(0.669 * s, 0.981, 1.965, 0.139, 0.161, 0.04, "ff2919", tail, bevel=0.019)
        box(0.669 * s, 0.861, 1.965, 0.139, 0.062, 0.041, "ef9124", side, bevel=0.016)
        box(0.649 * s, 0.557, 2.054, 0.148, 0.046, 0.014, "a72112", tail)
        box(0.684 * s, 1.196, 1.317, 0.18, 0.089, 1.167, "222a2a", bevel=0.028)
        box(0.434 * s, 1.268, 1.127, 0.279, 0.35, 0.582, "57543c", seat, bevel=0.048)
        for j in (-1, 1):
            box(0.434 * s, 1.279, 1.127 + 0.16 * j, 0.285, 0.366, 0.043, black)
    box(-0.363, 1.178, 1.912, 0.355, 0.516, 0.199, "b94019", paint, bevel=0.035)
    box(-0.363, 1.468, 1.931, 0.233, 0.061, 0.104, black, bevel=0.022)
    for j in (-1, 1):
        box(-0.363, 1.179, 2.009, 0.035, 0.379, 0.033, "792e18", rz=j * 0.629)
        box(-0.363, 1.18 + 0.174 * j, 1.929, 0.37, 0.052, 0.217, iron)
    obj.joint = 6
    tube(
        [(-0.756, 1.218, 1.829), (-0.756, 1.412, 1.829), (-0.756, 2.51, 1.829)],
        [0.022, 0.011, 0.005],
        iron,
        chrome,
    )
    box(-0.756, 2.488, 1.829, 0.029, 0.049, 0.032, "e86d14", side)
    obj.joint = 0


def buggy(obj):
    box, tube, disc, label = obj.box, obj.tube, obj.disc, obj.label
    # Narrow two-place tube chassis with exposed long-travel control arms.
    box(0, 0.474, 0.04, 1.143, 0.123, 2.55, iron, bevel=0.043)
    box(0, 0.69, -0.939, 1.033, 0.366, 0.922, "9b2613", paint, rx=-0.27, bevel=0.057)
    box(0, 0.919, -0.947, 1.123, 0.155, 1.004, red, paint, rx=-0.334, bevel=0.047)
    box(0, 1.016, -0.95, 0.472, 0.071, 0.797, "bf3413", paint, rx=-0.334, bevel=0.034)
    for s in (-1, 1):
        box(0.343 * s, 0.974, -0.95, 0.157, 0.034, 0.992, black, rx=-0.334, bevel=0.014)
        box(0.339 * s, 0.792, -1.433, 0.284, 0.126, 0.067, iron, rx=-0.334, bevel=0.032)
        for j in (-1, 1):
            disc(
                (0.338 + j * 0.057) * s,
                0.791,
                -1.472,
                0.044,
                0.025,
                "fcf4d8",
                head,
                rx=0.12,
            )
        tube(
            [
                (0.663 * s, 0.366, -0.706),
                (0.458 * s, 0.428, -1.511),
                (0.287 * s, 0.682, -1.581),
                (0, 0.694, -1.581),
            ],
            0.038,
            red,
            paint,
        )
        tube(
            [
                (0.565 * s, 0.587, -0.653),
                (0.607 * s, 1.137, -0.495),
                (0.608 * s, 1.665, -0.124),
                (0.608 * s, 1.727, -0.041),
                (0.608 * s, 1.727, 0.531),
                (0.621 * s, 1.681, 0.601),
                (0.641 * s, 0.768, 1.319),
            ],
            0.044,
            red,
            paint,
        )
        tube([(0.692 * s, 0.419, 0.778), (0.608 * s, 1.727, 0.521)], 0.047, black)
        tube(
            [
                (0.636 * s, 0.733, -0.591),
                (0.713 * s, 0.929, 0.606),
                (0.632 * s, 1.354, 0.922),
            ],
            0.033,
            red,
            paint,
        )
        tube([(0.618 * s, 1.245, -0.407), (0.741 * s, 1.314, -0.345)], 0.016, black)
        box(
            0.776 * s,
            1.317,
            -0.329,
            0.155,
            0.108,
            0.065,
            iron,
            ry=-s * 0.34,
            bevel=0.025,
        )
        box(
            0.762 * s, 1.317, -0.294, 0.128, 0.085, 0.017, "3e6573", glass, ry=-s * 0.34
        )
        box(
            0.644 * s,
            0.645,
            0.038,
            0.088,
            0.297,
            1.236,
            "c53218",
            paint,
            rx=-0.128,
            bevel=0.043,
        )
        box(0.69 * s, 0.666, 0.034, 0.016, 0.222, 0.775, "1d2329", paint, bevel=0.006)
        label(3, 0.7 * s, 0.666, 0.034, 0.726, 0.21, ivory, ry=s * pi / 2)
        for j in (-1, 1):
            box(
                0.705 * s,
                0.832,
                j * 1.024,
                0.339,
                0.075,
                0.577,
                "2a3031",
                rx=0.19 * j,
                bevel=0.03,
            )
        tube(
            [(0.646 * s, 0.679, 1.367), (0.629 * s, 0.452, 1.559), (0, 0.393, 1.589)],
            0.042,
            iron,
            chrome,
        )
        tube([(0.608 * s, 0.862, 1.259), (-0.608 * s, 1.707, 0.523)], 0.026, "262b2e")
        box(0.561 * s, 1.126, 1.304, 0.084, 0.306, 0.07, iron, rx=-0.51)
        box(0.497 * s, 0.897, 1.413, 0.189, 0.092, 0.139, "ff3018", tail, bevel=0.024)
        tube(
            [(0.231 * s, 0.652, 1.114), (0.329 * s, 0.591, 1.482)], 0.071, alloy, chrome
        )
        disc(0.33 * s, 0.589, 1.486, 0.058, 0.014, black, rx=0.17)
        disc(0.476 * s, 1.745, -0.082, 0.094, 0.123, black)
        disc(0.476 * s, 1.745, -0.146, 0.077, 0.012, "fff3ce", head)
    box(0, 0.721, 1.005, 1.119, 0.338, 0.789, iron, mesh, bevel=0.029)
    box(0, 1.333, 1.247, 1.397, 0.087, 0.317, red, paint, rx=-0.183, bevel=0.026)
    for s in (-1, 1):
        box(0.69 * s, 1.337, 1.25, 0.047, 0.164, 0.379, black, rx=-0.15, bevel=0.016)
    box(0, 0.909, 1.037, 0.787, 0.309, 0.417, "343536", mesh, rx=-0.25, bevel=0.019)
    box(0, 0.754, 1.426, 0.824, 0.179, 0.052, "192227", bevel=0.015)
    label(4, 0, 0.753, 1.454, 0.693, 0.149, ivory)
    for z in (-0.053, 0.518):
        tube([(-0.608, 1.729, z), (0.608, 1.729, z)], 0.037, red, paint)
    tube([(-0.519, 1.744, 0.215), (0.519, 1.744, 0.215)], 0.027, iron)
    obj.joint = 6
    tube([(-0.545, 1.017, 1.28), (-0.545, 2.214, 1.28)], [0.012, 0.005], iron)
    box(-0.545, 2.177, 1.355, 0.022, 0.103, 0.139, "f5b636", side, ry=0.27)
    obj.joint = 0


def build(kind, rim):
    if kind >= 2:
        from fleet_models import create

        return create(kind, rim)
    m = Mesh()
    running_gear(m, kind)
    cockpit(m, kind)
    (buggy if kind else jeep)(m)
    x, y, z, k = spec(kind)[:4]
    # Static contact positions. Each wheel animates around its own origin.
    mounts = [(s * x, y, j * z, s * pi * 0.5, k) for j in (-1, 1) for s in (-1, 1)]
    if not kind:
        mounts.append((0.174, 1.184, 1.979, 0.0, 0.913))
    for i, (px, py, pz, angle, factor) in enumerate(mounts):
        data, indices = rim
        a = data.copy()
        r = Y(angle)[:3, :3].T
        a[:, :3] = (a[:, :3] @ r) * factor + [px, py, pz]
        a[:, 3:6] = a[:, 3:6] @ r
        a[:, 10] = 1 + i if i < 4 else 0
        m.data.append(a)
        m.indices.append(indices + m.count)
        m.count += len(a)
    return m.packet()
