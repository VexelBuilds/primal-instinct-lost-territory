"""Generate the nine additional species and their rigs from the original fauna lofting tools."""

import numpy as np
from math import sin, cos, pi
from scipy.interpolate import PchipInterpolator
from embreex import rtcore_scene
from embreex.mesh_construction import TriangleMesh

A = np.array
rng = np.random.default_rng(273)


def norm(v):
    return v / np.maximum(1e-11, np.linalg.norm(v, axis=-1, keepdims=True))


def row(p, r, b):
    return [*p, *((r, r) if np.isscalar(r) else r), b]


skin = (1.0, 1.0, 1.0)
tooth = (0.88, 0.765, 0.573)
claw = (0.108, 0.089, 0.078)
lid = (0.12, 0.081, 0.055)
lip = (0.255, 0.068, 0.057)
red = (0.49, 0.20, 0.12)


class Body:
    def __init__(self, kind):
        self.kind = kind
        self.v = []
        self.i = []
        self.n = 0
        self.j = np.zeros((32, 3))
        self.hi = 1

    def tube(self, p, col=skin, mat=0, n=12, steps=2, axis=(1.0, 0.0, 0.0), hard=1.0):
        p = A(p)
        if steps > 1:
            x = np.arange(len(p))
            p = PchipInterpolator(x, p)(
                np.linspace(0, len(p) - 1, 1 + (len(p) - 1) * steps)
            )
        tangent = norm(np.gradient(p[:, :3], axis=0))
        if np.abs(tangent @ axis).max() > 0.985:
            axis = (
                [0.0, 0.0, 1.0] if abs(tangent[:, 2]).max() < 0.95 else [0.0, 1.0, 0.0]
            )
        v = norm(np.cross(tangent, axis))
        u = norm(np.cross(v, tangent))
        a = np.linspace(0.0, pi * 2, n, endpoint=False)

        def bend(x):
            return np.sign(x) * abs(x) ** hard

        X = (
            p[:, :3][:, None, :]
            + (u * p[:, 3, None])[:, None, :] * bend(np.cos(a))[None, :, None]
            + (v * p[:, 4, None])[:, None, :] * bend(np.sin(a))[None, :, None]
        )
        N = norm(
            np.cross(
                np.roll(X, -1, axis=1) - np.roll(X, 1, axis=1), np.gradient(X, axis=0)
            )
        )
        vert = np.empty((len(p), n, 13))
        vert[:, :, :3] = X
        vert[:, :, 3:6] = N
        vert[:, :, 6:9] = col
        vert[:, :, 9] = mat
        vert[:, :, 10] = p[:, 5, None]
        vert[:, :, 11] = np.linspace(0, 1, len(p))[:, None]
        vert[:, :, 12] = np.cos(a)
        z = np.arange(len(p) * n).reshape(len(p), n)[:-1] + self.n
        b = np.roll(z, -1, axis=1)
        self.i.append(np.stack((z, b, b + n, b + n, z + n, z), -1).reshape(-1))
        self.v.append(vert.reshape(-1, 13))
        self.n += len(p) * n

    def oval(self, p, r, b, col=skin, mat=0, n=10):
        x, y, z = p
        u, v, w = r
        self.tube(
            [
                row([x, y, z + sin(a) * w], (cos(a) * u, cos(a) * v), b)
                for a in np.linspace(-1.56, 1.56, max(6, n // 2 + 1))
            ],
            col,
            mat,
            n,
            1,
        )

    def spike(self, x, y, w, b, col=claw, mat=2, n=7, bend=(0, 0, 0)):
        x = A(x)
        y = A(y)
        self.tube(
            [row(x, w, b), row(0.5 * (x + y) + bend, w * 0.67, b), row(y, 0.0003, b)],
            col,
            mat,
            n,
            1,
        )

    def fin(self, p, d, w, b, c=skin, k=6):
        p = A(p)
        d = A(d)
        self.tube(
            [
                row(p, (w * 0.34, w * 0.21), b),
                row(p + d * 0.41, (w, w * 0.2), b),
                row(p + d * 0.76, (w * 0.75, w * 0.12), b),
                row(p + d, (0.0003, 0.0003), b),
            ],
            c,
            k,
            6,
            1,
        )

    def head(self, o, scale=1.0):
        # Profiles are hand drawn in a local frame at the jaw hinge.
        r = self.kind == "deinon"
        dilo = False
        car = False
        tr = False
        bra = self.kind in ("anky", "stego", "para", "ptera")
        q = A(
            {
                "spino": (2.59, 2.06, 3.86),
                "allo": (2.17, 2.67, 2.32),
                "deinon": (1.03, 1.08, 1.14),
                "compy": (0.41, 0.46, 0.52),
                "para": (1.62, 1.8, 2.05),
                "stego": (1.13, 1.22, 1.45),
                "anky": (2.02, 1.60, 1.60),
                "ptera": (0.82, 1.0, 2.12),
                "mosa": (3.20, 2.96, 4.09),
            }[self.kind]
        )
        b = 5
        self.j[6] = o + q * [0, -0.027, 0.015]
        self.j[7] = o + q * [0, 0.096, 0.064]
        self.j[8] = self.j[9] = o + q * [0, 0.072, -0.055]

        def p(x, y, z):
            return o + q * [x, y, z]

        def oval(x, y, z, w, h, l, c=skin, m=0, n=12, b=5):
            self.oval(p(x, y, z), q * [w, h, l], b, c, m, n)

        def profile(pts, b, col=skin, mat=0, edges=20):
            self.tube(
                [row(p(0, y, z), [q[0] * w, q[1] * h], b) for z, y, w, h in pts],
                col,
                mat,
                edges,
                3,
                hard=0.74,
            )

        profile(
            [
                (-0.181, 0.046, 0.008, 0.007),
                (-0.127, 0.071, 0.106, 0.102),
                (-0.032, 0.077, 0.139, 0.127),
                (0.047, 0.082, 0.145, 0.132),
                (0.128, 0.069, 0.132, 0.126),
                (0.211, 0.052, 0.103, 0.095),
                (0.309, 0.047, 0.084, 0.077),
                (0.410, 0.053, 0.073, 0.085),
                (0.458, 0.049, 0.065, 0.072),
                (0.493, 0.032, 0.033, 0.035),
                (0.499, 0.029, 0.006, 0.007),
            ],
            b,
        )
        profile(
            [
                (-0.088, -0.013, 0.036, 0.015),
                (-0.02, -0.038, 0.128, 0.066),
                (0.068, -0.075, 0.132, 0.054),
                (0.19, -0.079, 0.103, 0.040),
                (0.31, -0.067, 0.077, 0.037),
                (0.445, -0.058, 0.055, 0.027),
                (0.48, -0.046, 0.01, 0.01),
            ],
            6,
            [0.98, 1.07, 1.16],
        )
        oval(0, -0.037, 0.215, 0.074, 0.031, 0.217, lip, 2, 12, 6)
        oval(0, -0.028, 0.200, 0.082, 0.021, 0.246, (0.181, 0.035, 0.03), 2, 16)
        for s in (-1, 1):
            # Lacrimal arches, suborbital recess, slit nostril, orbital rim and lids.
            oval(0.114 * s, 0.058, 0.144, 0.031, 0.045, 0.055, (0.31, 0.27, 0.205), 1)
            oval(0.107 * s, 0.026, 0.146, 0.031, 0.024, 0.062, (0.68, 0.58, 0.43), 1)
            oval(0.072 * s, 0.083, 0.414, 0.009, 0.015, 0.032, (0.068, 0.038, 0.024), 1)
            oval(0.075 * s, 0.102, 0.402, 0.01, 0.007, 0.045, (0.78, 0.48, 0.21), 1)
            oval(0.128 * s, 0.098, 0.061, 0.036, 0.058, 0.068, lid, 1, 14)
            oval(
                0.138 * s,
                0.096,
                0.061,
                0.033,
                0.039,
                0.046,
                (0.041, 0.030, 0.016),
                3,
                18,
                7,
            )
            oval(
                0.16 * s,
                0.096,
                0.072,
                0.015,
                0.026,
                0.028,
                (0.99, 0.502, 0.081),
                4,
                18,
                7,
            )
            oval(
                0.172 * s,
                0.096,
                0.079,
                0.006,
                0.021,
                0.009,
                (0.018, 0.012, 0.008),
                3,
                14,
                7,
            )
            oval(
                0.177 * s, 0.109, 0.083, 0.004, 0.004, 0.004, (1.0, 1.0, 0.88), 4, 8, 7
            )
            self.tube(
                [
                    row(p(s * x, y, z), (q[0] * w, q[1] * w * 0.76), 5)
                    for x, y, z, w in [
                        (0.087, 0.154, -0.104, 0.019),
                        (0.133, 0.156, -0.018, 0.039),
                        (0.146, 0.141, 0.062, 0.032),
                        (0.142, 0.126, 0.109, 0.027),
                        (0.102, 0.124, 0.197, 0.015),
                    ]
                ],
                (0.815, 0.427, 0.177) if r or car else (0.54, 0.42, 0.30),
                1,
                10,
                2,
            )
            for i in range(6):
                oval(
                    s * (0.132 - i * 0.009),
                    0.015,
                    0.105 + 0.06 * i,
                    0.005,
                    0.005,
                    0.005,
                    lid,
                    1,
                    6,
                )
            if not (tr or bra):
                for i in range(13):
                    z = 0.115 + i * 0.028
                    w = 0.111 - (z - 0.115) * 0.167
                    h = (0.063 + rng.uniform(-0.014, 0.013)) * (1 - 0.32 * i / 13)
                    self.spike(
                        p(s * w, -0.020, z),
                        p(s * w * 0.99, -0.020 - h, z - 0.013),
                        0.010 * scale,
                        5,
                        tooth,
                        2,
                        6,
                        (0, 0, 0.004 * scale),
                    )
                    self.spike(
                        p(s * w * 0.91, -0.065, z + 0.012),
                        p(s * w * 0.915, -0.024, z + 0.008),
                        0.007 * scale,
                        6,
                        tooth,
                        2,
                        6,
                    )
                self.tube(
                    [
                        row(p(s * x, y, z), 0.011 * scale, 5)
                        for x, y, z in [
                            (0.128, -0.024, 0.04),
                            (0.123, -0.042, 0.142),
                            (0.105, -0.028, 0.224),
                            (0.077, -0.016, 0.399),
                            (0.050, -0.012, 0.48),
                        ]
                    ],
                    lip,
                    2,
                    8,
                )

        if self.kind in ("stego", "anky", "para"):
            # Upper and lower beak halves, independently attached.
            oval(0, -0.01, 0.457, 0.081, 0.054, 0.065, (0.256, 0.178, 0.098), 2)
            oval(0, -0.058, 0.441, 0.073, 0.034, 0.052, (0.334, 0.239, 0.138), 2, 10, 6)

    def body(self):
        name = self.kind
        h, w, k, eye, reach, L = {
            "spino": (2.62, 0.792, 2.46, 2.89, 3.14, 5.37),
            "allo": (2.14, 0.598, 2.11, 2.87, 2.41, 4.03),
            "deinon": (1.20, 0.245, 1.03, 1.77, 1.22, 2.45),
            "compy": (0.431, 0.077, 0.43, 0.602, 0.471, 0.539),
            "anky": (1.17, 1.02, 1.84, 1.03, 2.10, 3.18),
            "stego": (1.84, 0.874, 1.27, 0.897, 2.65, 3.26),
            "para": (1.98, 0.674, 1.73, 2.71, 2.85, 3.71),
            "ptera": (0.56, 0.251, 0.87, 0.886, 0.745, 0.19),
            "mosa": (1.12, 0.872, 3.32, 1.24, 2.98, 5.19),
        }[name]
        j = self.j
        o = A([0, eye - 0.098 * k, reach - 0.061 * k])
        j[0] = [0, h, 0]
        j[5] = o
        quad = name in ("anky", "stego", "para")
        profiles = {
            "stego": [
                (-0.64, 1.76, 0.42, 0.42),
                (-0.22, 1.77, 0.75, 0.81),
                (0.21, 1.63, 0.87, 0.94),
                (0.61, 1.48, 0.831, 0.88),
                (1.09, 1.282, 0.688, 0.707),
                (1.44, 1.215, 0.411, 0.514),
                (1.79, 1.12, 0.318, 0.34),
                (2.19, 0.94, 0.215, 0.241),
                (2.56, 0.818, 0.142, 0.187),
            ],
            "anky": [
                (-0.82, 1.21, 0.59, 0.32),
                (-0.3, 1.23, 0.93, 0.61),
                (0.09, 1.17, 1.04, 0.722),
                (0.55, 1.18, 1.032, 0.69),
                (1.01, 1.12, 0.864, 0.62),
                (1.4, 1.093, 0.617, 0.49),
                (1.69, 0.978, 0.491, 0.39),
                (2, 0.916, 0.273, 0.264),
            ],
            "para": [
                (-0.75, 2, 0.37, 0.343),
                (-0.4, 2, 0.607, 0.643),
                (0.14, 1.908, 0.697, 0.84),
                (0.55, 1.87, 0.669, 0.834),
                (1.14, 1.835, 0.591, 0.729),
                (1.50, 1.935, 0.449, 0.545),
                (1.9, 2.05, 0.356, 0.434),
                (2.24, 2.33, 0.254, 0.316),
                (2.55, 2.43, 0.241, 0.314),
                (2.80, 2.56, 0.185, 0.195),
            ],
            "mosa": [
                (-1.26, 1.12, 0.54, 0.64),
                (-0.843, 1.09, 0.71, 0.774),
                (-0.31, 1.10, 0.784, 0.843),
                (0.38, 1.06, 0.91, 0.898),
                (1.14, 1.04, 0.941, 0.947),
                (1.57, 1.04, 0.866, 0.875),
                (2.01, 1, 0.735, 0.712),
                (2.5, 0.992, 0.611, 0.538),
                (2.89, 1.04, 0.383, 0.367),
            ],
        }
        profile = profiles.get(
            name,
            [
                (-0.45 * h, h, 0.49 * w, 0.65 * w),
                (-0.24 * h, h, 0.84 * w, 1.21 * w),
                (0.02 * h, h, w, 1.32 * w),
                (0.251 * h, 0.975 * h, 0.987 * w, 1.29 * w),
                (0.47 * h, h, 0.912 * w, 1.26 * w),
                (0.581 * h, 1.051 * h, 0.722 * w, 1.025 * w),
                (0.668 * h, 1.11 * h, 0.609 * w, 0.872 * w),
                (0.771 * h, o[1] * 0.92, 0.58 * w, 0.754 * w),
                (o[2] - 0.083 * k, o[1], 0.472 * w, 0.639 * w),
                (o[2] + 0.055 * k, o[1], 0.402 * w, 0.52 * w),
            ],
        )
        bones = np.interp(
            np.arange(len(profile)), np.linspace(2, len(profile) - 1, 6), np.arange(6)
        )
        for idx in range(1, 5):
            j[idx, 1:] = [
                np.interp(idx - 0.5, bones, [p[i] for p in profile]) for i in (1, 0)
            ]
        self.tube(
            [row([0, y, z], (u, v), b) for (z, y, u, v), b in zip(profile, bones)],
            n=24,
            steps=5,
        )

        def pt(z, theta=0):
            y, rx, rv, bb = [
                np.interp(z, A(profile)[:, 0], p) for p in (*A(profile).T[1:], bones)
            ]
            return A([rx * sin(theta), y + rv * cos(theta), z]), bb

        tail = []
        for i in range(8):
            a = i / 7
            y = h * (
                1.0
                - (0.43 if name == "stego" else 0.25 if quad else 0.175) * a
                + 0.045 * sin(2 * pi * a)
            )
            radius = w * ((1 - a) ** 1.75 * 0.71 + 0.18 * (1.0 - a) + 0.02)
            if name == "mosa":
                radius = 0.72 * (1.0 - a) ** 1.05 + 0.083
                y = h - 0.31 * a - 0.631 * a**5
            if name == "anky":
                radius = max(0.129, radius)
            if name == "stego":
                radius = max(0.091, radius)
            p = A([0, y, -0.18 * h - L * a])
            tail.append(
                row(
                    p,
                    (radius, 0.987 * radius if quad else radius * 1.29),
                    min(10 + i, 16),
                )
            )
            if i < 7:
                j[10 + i] = p
        self.tube(tail, n=18, steps=4)
        self.head(o, k)

        def tailpt(f):
            return A(
                [np.interp(f * 7, np.arange(8), A(tail)[:, i]) for i in range(3)]
            ), min(16, 10 + 7 * f)

        if name == "spino":
            # Cambered sail following the spine, a raised double peak and
            # nuchal ridge, with embedded neural spines and dark lining.
            ribs = []
            for n in range(30):
                f = n / 29
                p, b = pt(-1.12 + 2.68 * f)
                if f < 0.24:
                    p[1] = 3.19 + f * 0.71
                height = np.interp(
                    f,
                    [0, 0.13, 0.39, 0.62, 0.76, 0.91, 1],
                    [0.14, 0.75, 1.49, 1.21, 1.27, 0.62, 0.065],
                )
                ribs.append(
                    row(
                        p + [0, 0.5 * height - 0.23, 0],
                        (0.041, 0.51 * height + 0.25),
                        b,
                    )
                )
                self.tube(
                    [
                        row(p - [0, 0.23, 0], 0.073, b),
                        row(p + [0, height * 0.64, 0.012], 0.052, b),
                        row(p + [0, height + 0.035, 0.053], 0.024, b),
                    ],
                    (0.328, 0.201, 0.092),
                    2,
                    9,
                    2,
                )
            self.tube(ribs, (0.613, 0.254, 0.123), 7, 12, 3, hard=0.68)
            for f in np.linspace(0.065, 0.961, 46):
                p, b = tailpt(f)
                span = 0.80 * (1 - f) ** 0.55
                self.fin(
                    p + [0, 0.653 * (1 - f), 0],
                    [0, span, -0.286],
                    0.148,
                    b,
                    (0.35, 0.233, 0.123),
                )
            for s in (-1, 1):
                self.tube(
                    [
                        row(o + [s * 0.09, y, z], (0.043, v), 5)
                        for z, y, v in [
                            (-0.15, 0.27, 0.081),
                            (0.11, 0.432, 0.161),
                            (0.264, 0.473, 0.112),
                            (0.857, 0.311, 0.022),
                        ]
                    ],
                    (0.692, 0.238, 0.091),
                    2,
                    9,
                    3,
                )
        elif name == "allo":
            for s in (-1, 1):
                self.tube(
                    [
                        row(o + [s * x, y, z], (0.094, v), 5)
                        for x, y, z, v in [
                            (0.247, 0.314, -0.09, 0.123),
                            (0.328, 0.463, 0.06, 0.186),
                            (0.352, 0.492, 0.239, 0.232),
                            (0.219, 0.351, 0.511, 0.099),
                        ]
                    ],
                    (0.801, 0.259, 0.088),
                    2,
                    13,
                    3,
                )
                for z in np.linspace(-0.39, 1.61, 26):
                    p, b = pt(z, s * 0.241)
                    self.spike(
                        p - [0, 0.021, 0],
                        p + [s * 0.054, 0.147, -0.093],
                        0.051,
                        b,
                        (0.316, 0.228, 0.178),
                    )
        elif name == "deinon":
            for s in (-1, 1):
                for n in range(40):
                    p, b = tailpt(0.42 + 0.57 * n / 40)
                    self.fin(
                        p, [s * 0.217, 0.036, -0.385], 0.058, b, (0.128, 0.136, 0.159)
                    )
                for z in np.linspace(0.237, 1.102, 42):
                    p, b = pt(z, 0.34 * s)
                    self.fin(
                        p,
                        [s * 0.092, rng.uniform(0.166, 0.26), -0.244],
                        0.053,
                        b,
                        (0.22, 0.271, 0.289),
                    )
                for i in range(24):
                    self.fin(
                        o
                        + [
                            s * rng.uniform(0.01, 0.133),
                            0.176,
                            rng.uniform(-0.12, 0.08),
                        ],
                        [s * 0.081, 0.184, -0.19],
                        0.037,
                        5,
                        (0.685, 0.358, 0.109),
                    )
        elif name == "compy":
            for z in np.linspace(-0.09, 0.34, 19):
                p, b = pt(z)
                self.fin(p, [0, 0.066, -0.081], 0.021, b, (0.526, 0.411, 0.169))
        elif name == "anky":
            for i, z in enumerate(np.linspace(-0.57, 1.68, 10)):
                for theta in np.linspace(-1.52, 1.52, 11):
                    p, b = pt(z, theta)
                    self.oval(
                        p,
                        [0.154, 0.132, 0.175],
                        b,
                        (0.281, 0.223, 0.173) if i % 2 else (0.334, 0.287, 0.184),
                        1,
                        10,
                    )
                    if abs(theta) > 1.12:
                        self.spike(
                            p,
                            p + [0.364 * sin(theta), 0.19, -0.21],
                            0.122,
                            b,
                            tooth,
                            2,
                            12,
                        )
            tip, _ = tailpt(0.91)
            for s in (-1, 1):
                self.oval(
                    tip + [0.19 * s, 0, 0],
                    [0.276, 0.264, 0.415],
                    16,
                    (0.384, 0.33, 0.237),
                    1,
                    16,
                )
                self.spike(
                    o + [s * 0.195, 0.149, -0.063],
                    o + [s * 0.637, 0.315, -0.347],
                    0.133,
                    5,
                    tooth,
                    2,
                    12,
                )
                self.spike(
                    o + [s * 0.198, -0.105, 0.071],
                    o + [s * 0.511, -0.189, -0.07],
                    0.124,
                    5,
                    tooth,
                    2,
                    12,
                )
        elif name == "stego":
            for n, z in enumerate(np.linspace(-2.6, 2.19, 19)):
                f = n / 18
                side = 1 - 2 * (n % 2)
                height = 0.287 + 0.827 * (sin(pi * f) ** 2)
                if z < -0.31:
                    u = (-z - 0.18 * h) / L
                    p, b = tailpt(u)
                    p[1] += w * ((1 - u) ** 1.75 * 0.71 + 0.183 * (1.0 - u) + 0.018)
                else:
                    p, b = pt(z)
                self.tube(
                    [
                        row(
                            p + [side * l, -0.086 + height * y, 0.19 * y],
                            (r, wid * height),
                            b,
                        )
                        for l, y, r, wid in [
                            (0, 0, 0.124, 0.283),
                            (0.12, 0.384, 0.082, 0.398),
                            (0.216, 0.744, 0.049, 0.339),
                            (0.23, 1.026, 0.005, 0.016),
                        ]
                    ],
                    (0.605, 0.264, 0.113),
                    7,
                    16,
                    3,
                    axis=(1.0, 0, 0),
                )
            for s in (-1, 1):
                for u in (0.84, 0.968):
                    p, b = tailpt(u)
                    self.spike(p, p + [s * 0.68, 0.431, -0.362], 0.122, b, tooth, 2, 13)
        elif name == "para":
            # A backward-swept resonating crest with a dark distal tip.
            self.tube(
                [
                    row(o + [0, y, z], (w, v), 5)
                    for z, y, w, v in [
                        (0.136, 0.236, 0.172, 0.19),
                        (-0.081, 0.42, 0.153, 0.201),
                        (-0.311, 0.55, 0.121, 0.151),
                        (-0.926, 0.82, 0.09, 0.109),
                        (-1.13, 0.873, 0.084, 0.108),
                        (-1.225, 0.856, 0.012, 0.017),
                    ]
                ],
                (0.683, 0.349, 0.126),
                7,
                20,
                4,
            )
            for z in np.linspace(-0.62, 1.72, 30):
                p, b = pt(z)
                self.fin(p, [0, 0.163, -0.119], 0.076, b, (0.4, 0.278, 0.139))
        if name == "ptera":
            self.flyer(o, h, w)
        elif name == "mosa":
            self.swimmer(tailpt)
        else:
            r = name == "deinon"
            c = name in ("spino", "allo")
            t = quad
            b = False
            for s in (-1, 1):
                side = int(s > 0)
                # Plantigrade quadrupeds, or three-segment digitigrade hind limbs.
                for front in range(2 if t or b else 1):
                    bone = 25 + 3 * side if front else 17 + 4 * side
                    z = (
                        (1.23 if name in ("para", "stego") else 1.016)
                        if front
                        else -0.066 * h
                    )
                    H = (0.738 if front and name == "stego" else 0.94 if t else 1.0) * h
                    width = (0.301 if b else 0.249 if t else 0.177 if c else 0.143) * h
                    x = w * (0.673 if b or t else 0.78) * s
                    if t or b:
                        width = 0.195 if name == "para" and front else 0.238
                        p = A(
                            [
                                [x, H, z],
                                [
                                    x * 1.13,
                                    H * 0.592,
                                    z + (-0.16 if front else 0.175) * H,
                                ],
                                [x * 1.21, H * 0.219, z - 0.043 * H],
                                [x * 1.22, 0.133 * H, z],
                            ]
                        )
                    else:
                        p = A(
                            [
                                [x, H, z],
                                [x * 1.17, H * 0.589, z + 0.315 * H],
                                [x * 1.24, H * 0.305, z - 0.136 * H],
                                [x * 1.24, 0.063 * H, z + 0.012 * H],
                            ]
                        )
                    j[bone : bone + (3 if front else 4)] = p[: 3 if front else 4]
                    leg = []
                    for f, radius in [
                        (0, 1.16),
                        (0.31, 1.084),
                        (0.62, 0.91),
                        (0.94, 0.69),
                        (1.13, 0.586),
                        (1.43, 0.576),
                        (1.71, 0.394),
                        (1.96, 0.305),
                        (2.12, 0.275),
                        (2.58, 0.257),
                        (2.93, 0.292),
                        (3.0, 0.213),
                    ]:
                        a = int(min(2, f))
                        q = p[a] + (p[a + 1] - p[a]) * (f - a)
                        if t or b:
                            radius = max(0.730, radius)
                        if f == 0:
                            leg += [
                                row(p[0] + [0, width * 1.14, 0], width * 0.02, bone),
                                row(p[0] + [0, width * 0.822, 0], width * 0.81, bone),
                            ]
                        leg.append(
                            row(
                                q,
                                [
                                    width * radius,
                                    width * radius * (1.27 if f < 1 else 1.0),
                                ],
                                bone
                                + min(
                                    2 if front else 3,
                                    a + max(0, min(1, (f - a - 0.56) / 0.44)),
                                ),
                            )
                        )
                    self.tube(leg, n=15, steps=2)
                    bb = bone + 2 if front else bone + 3
                    if b or t:
                        f = p[-1].copy()
                        f[1] = width * 0.69
                        self.oval(
                            f,
                            [width * 0.901, width * 0.72, width * 1.045],
                            bb,
                            skin,
                            0,
                            13,
                        )
                        for i in range(-2, 3):
                            self.oval(
                                f
                                + width * A([i * 0.292, -0.27, 0.862 - i * i * 0.049]),
                                width * A([0.183, 0.302, 0.205]),
                                bb,
                                (0.361, 0.34, 0.276),
                                2,
                                8,
                            )
                    else:
                        for i in (-1, 0, 1):
                            foot = p[-1]
                            cutter = i == -s and r
                            end = foot + h * A(
                                [
                                    i * 0.114,
                                    0.006 if cutter else -0.037,
                                    0.238 - 0.049 * abs(i),
                                ]
                            )
                            self.tube(
                                [
                                    row(foot, 0.046 * h, bb),
                                    row(0.5 * (foot + end), 0.03 * h, bb),
                                    row(end, 0.027 * h, bb),
                                ],
                                (0.49, 0.415, 0.332),
                                1,
                                8,
                            )
                            tip = end + [0, -0.013 * h, (0.12 if cutter else 0.067) * h]
                            mid = (end + tip) * 0.5 + [
                                0,
                                (0.121 if cutter else 0.014) * h,
                                0,
                            ]
                            self.tube(
                                [
                                    row(end, 0.029 * h, bb),
                                    row(mid, (0.019 * h, 0.036 * h), bb),
                                    row(tip, 0.001, bb),
                                ],
                                claw,
                                2,
                                8,
                                3,
                            )
                if not (t or b):
                    bone = 25 + 3 * side
                    p = A([s * w * 0.72, 1.07 * h, 0.505 * h])
                    q = p + A([0.106 * s, -0.256, -0.105]) * h * (
                        1.056 if name == "spino" else 0.824 if c else 1.0
                    )
                    l = q + A([s * 0.104, -0.131, 0.264]) * h * (
                        1.056 if name == "spino" else 0.824 if c else 1.0
                    )
                    j[bone : bone + 3] = [p, q, l]
                    self.tube(
                        [
                            row(p + [0, 0.074 * h, 0], 0.013 * h, bone),
                            row(p, 0.096 * h, bone),
                            row(0.5 * (p + q), 0.061 * h, bone),
                            row(q, 0.046 * h, bone + 1),
                            row(0.5 * (q + l), 0.054 * h, bone + 1),
                            row(l, 0.028 * h, bone + 2),
                        ],
                        n=10,
                    )
                    if r:
                        for i in range(15):
                            a = i / 15.0
                            self.fin(
                                q + a * (l - q),
                                [s * (0.139 + 0.104 * a), -0.167, -0.332],
                                0.036,
                                bone + 1,
                                (0.251, 0.231, 0.215)
                                if i % 3
                                else (0.407, 0.262, 0.176),
                            )
                    for i in (-1, 0, 1):
                        tip = (
                            l
                            + A([s * 0.031 + i * 0.029, -0.117, 0.093 - 0.041 * abs(i)])
                            * h
                        )
                        self.tube(
                            [
                                row(l, 0.024 * h, bone + 2),
                                row(0.5 * (l + tip), 0.012 * h, bone + 2),
                                row(tip, 0.011 * h, bone + 2),
                            ]
                        )
                        self.spike(
                            tip,
                            tip + [-0.044 * h * s, -0.052 * h, -0.004 * h],
                            0.013 * h,
                            bone + 2,
                        )
        return (
            np.vstack(self.v).astype("f"),
            np.concatenate(self.i).astype("i"),
            self.j.astype("f"),
        )

    def flyer(self, o, h, w):
        # Wing surface is lofted through five elliptical sections of the
        # upper arm, wrist and elongated fourth digit on each side.
        self.tube(
            [
                row(o + [0, y, z], (u, v), 5)
                for z, y, u, v in [
                    (0.12, 0.112, 0.106, 0.122),
                    (-0.194, 0.193, 0.091, 0.169),
                    (-0.69, 0.284, 0.052, 0.119),
                    (-1.023, 0.426, 0.001, 0.002),
                ]
            ],
            (0.743, 0.324, 0.119),
            7,
            14,
            3,
        )
        for n, side in enumerate((-1, 1)):
            arm = 25 + n * 3
            x = side
            points = [
                (0.141, 0.536, 0.161),
                (0.687, 0.66, 0.178),
                (1.51, 0.586, 0.419),
                (3.191, 0.47, -0.25),
            ]
            self.j[arm : arm + 3] = A(points[:3]) * [x, 1.0, 1.0]
            self.tube(
                [
                    row([x * u, v, z], (0.037, w), arm + b)
                    for u, v, z, w, b in [
                        (0.11, 0.471, -0.098, 0.318, 0),
                        (0.685, 0.621, -0.25, 0.437, 0.85),
                        (1.01, 0.58, -0.163, 0.407, 1),
                        (1.51, 0.561, 0.027, 0.401, 2),
                        (2.11, 0.546, 0.036, 0.236, 2),
                        (2.64, 0.513, -0.093, 0.145, 2),
                        (3.196, 0.467, -0.25, 0.004, 2),
                    ]
                ],
                (0.544, 0.266, 0.167),
                7,
                18,
                5,
                axis=(0, 1, 0),
            )
            self.tube(
                [
                    row([x * u, v, z], r, arm + min(i, 2))
                    for i, ((u, v, z), r) in enumerate(
                        zip(points, [0.114, 0.072, 0.053, 0.004])
                    )
                ],
                n=12,
                steps=4,
            )
            for e in range(3):
                p = self.j[arm + 2] + [x * 0.048 * e, 0, 0]
                self.spike(
                    p, p + [x * 0.092, 0.031, 0.135 - 0.021 * e], 0.021, arm + 2, tooth
                )
            self.tube(
                [
                    row([x * u, v, z], r, 0)
                    for u, v, z, r in [
                        (0.081, 0.511, -0.047, 0.086),
                        (0.234, 0.341, -0.271, 0.053),
                        (0.346, 0.335, -0.746, 0.018),
                    ]
                ],
                n=10,
                steps=3,
            )
            for e in range(3):
                self.spike(
                    [x * 0.347, 0.335, -0.74],
                    [x * (0.347 + 0.032 * e), 0.253, -0.844 + 0.026 * e],
                    0.018,
                    0,
                )

    def swimmer(self, tailpt):
        tip, _ = tailpt(0.862)
        self.tube(
            [
                row(tip + [0, y, z], (w, d), b)
                for z, y, w, d, b in [
                    (-1.08, -0.88, 0.003, 0.012, 16),
                    (-0.616, -0.472, 0.079, 0.289, 16),
                    (-0.094, -0.097, 0.132, 0.32, 16),
                    (-0.379, 0.579, 0.09, 0.217, 16),
                    (-0.605, 0.983, 0.002, 0.008, 16),
                ]
            ],
            n=13,
            steps=4,
        )
        for n, s in enumerate((-1, 1)):
            for i, (z, r) in enumerate([(-0.4, 0.701), (1.48, 1.0)]):
                k = 25 + 3 * n if i else 17 + 4 * n
                self.j[k] = [0.59 * s, 0.881, z]
                self.tube(
                    [
                        row(
                            [(0.566 + x * r) * s, 0.817 - y * r, z - d * r],
                            (w * r, l * r),
                            k,
                        )
                        for x, y, d, w, l in [
                            (0, 0, 0, 0.169, 0.322),
                            (0.56, 0.241, 0.112, 0.133, 0.336),
                            (1.109, 0.296, 0.711, 0.091, 0.217),
                            (1.481, 0.277, 1.24, 0.006, 0.013),
                        ]
                    ],
                    n=16,
                    steps=5,
                    axis=(0, 1, 0),
                )


def occlusion(v, i, scale):
    pos = np.ascontiguousarray(v[:, :3] / scale)
    normal = np.ascontiguousarray(v[:, 3:6])
    scene = rtcore_scene.EmbreeScene()
    _geometry = TriangleMesh(scene, pos, i.reshape(-1, 3))
    count = 48
    acc = np.zeros(len(v))
    total = np.zeros(len(v))
    for a in range(count):
        z = 2 * (a + 0.5) / count - 1.0
        x = np.sqrt(1 - z * z)
        di = A([x * cos(a * 2.39996), z, x * sin(a * 2.39996)], "f")
        w = (normal * di).sum(-1)
        dr = di[None, :] * np.where(w > 0, 1.0, -1.0).astype("f")[:, None]
        dist = scene.run(pos + 0.00068 * dr + 0.00091 * normal, dr, query="DISTANCE")
        acc += abs(w) * np.exp(-18.0 * np.minimum(1.0, dist))
        total += abs(w)
    ao = np.clip(1.0 - 0.778 * acc / np.maximum(1, total), 0.42, 1.0)
    ao[(v[:, 9] == 3) | (v[:, 9] == 4)] = 1.0
    ao[v[:, 9] == 2] = 0.55 + 0.45 * ao[v[:, 9] == 2]
    ao[v[:, 9] == 6] = 0.65 + 0.35 * ao[v[:, 9] == 6]
    v[:, :3] += normal * (rng.random(len(v))[:, None] - 0.5) * 0.00081 * scale
    v[:, 6:9] *= ao[:, None]


if __name__ == "__main__":
    from pathlib import Path

    target = Path(__file__).resolve().parent.parent / "residents.npz"
    data = {}
    for name in (
        "spino",
        "allo",
        "deinon",
        "compy",
        "ptera",
        "anky",
        "stego",
        "para",
        "mosa",
    ):
        v, i, j = Body(name).body()
        print(name, len(v), i.size // 3, flush=True)
        assert np.isfinite(v).all() and v[:, 10].max() <= 30 and v[:, 10].min() >= 0
        occlusion(v, i, j[0, 1])
        for f, x in zip("vij", (v, i, j)):
            data[name + f] = x
    np.savez_compressed(target, **data)
