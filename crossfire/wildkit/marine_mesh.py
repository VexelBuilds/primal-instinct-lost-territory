"""Bake river predators with a common 32-joint layout. Run with the forge dependencies."""

from math import cos, pi, sin
from pathlib import Path

import numpy as np
from forge import Body, occlusion, row

# Head length, cheek width, snout section, skull thickness, torso width and depth.
PROFILES = {
    "Mosasaurus": (2.04, 0.595, 0.355, 0.565, 0.94, 0.91),
    "Tylosaurus": (2.23, 0.491, 0.228, 0.446, 0.77, 0.78),
    "Liopleurodon": (1.97, 0.736, 0.457, 0.632, 1.17, 0.94),
    "Sarcosuchus": (2.20, 0.524, 0.166, 0.303, 0.82, 0.64),
}


class Marine(Body):
    def __init__(self, species):
        super().__init__(species)
        self.length, self.cheek, self.width, self.height, self.girth, self.depth = (
            PROFILES[species]
        )
        self.croc = species == "Sarcosuchus"
        self.pliosaur = species == "Liopleurodon"
        self.tylo = species == "Tylosaurus"
        self.rng = np.random.default_rng(1703 + list(PROFILES).index(species))

    def trunk(self):
        self.j[0] = (0, 1.12, 0)
        z = [-1.3, -0.94, -0.36, 0.18, 0.82, 1.45, 1.91, 2.31, 2.67, 2.93]
        sections = [0.06, 0.58, 0.81, 0.951, 1.0, 0.949, 0.808, 0.628, 0.474, 0.225]
        bones = [0, 0, 0, 1, 1.83, 2.78, 3.63, 4.21, 4.69, 5]
        if self.pliosaur:
            sections[6:9] = [0.724, 0.498, 0.429]

        def line(i):
            return 1.104 - i * 0.018 + 0.037 * sin(i * 0.84)

        self.tube(
            [
                row((0, line(i), v), (self.girth * u, self.depth * u), b)
                for i, (u, v, b) in enumerate(zip(sections, z, bones))
            ],
            mat=8,
            n=28,
            steps=4,
        )
        for idx in range(1, 6):
            self.j[idx] = (0, line(idx + 2), np.interp(idx - 0.5, bones, z))
        if self.croc:
            # Paired rows of keeled osteoderms. Share the spine weights beneath.
            for v in np.linspace(-0.71, 2.52, 14):
                u, b, y = (
                    np.interp(v, z, k)
                    for k in (sections, bones, list(map(line, range(len(z)))))
                )
                for a in (-0.57, -0.19, 0.19, 0.57):
                    x = self.girth * u * sin(a)
                    h = y + self.depth * u * cos(a)
                    self.oval(
                        (x, h - 0.017, v),
                        (0.157 * u, 0.089, 0.163),
                        b,
                        (0.778, 0.79, 0.66),
                        8,
                        8,
                    )
                    self.spike(
                        (x, h, v + 0.021),
                        (x, h + 0.139, v - 0.092),
                        0.059,
                        b,
                        (0.798, 0.77, 0.7),
                        8,
                    )
        else:
            # Shallow broken ridge running down the midline behind the skull.
            for v in np.linspace(-0.61, 1.97, 15):
                h = np.interp(
                    v, z, list(map(line, range(len(z))))
                ) + self.depth * np.interp(v, z, sections)
                b = np.interp(v, z, bones)
                self.oval(
                    (0, h - 0.063, v), (0.126, 0.093, 0.19), b, (0.8, 0.81, 0.85), 8, 8
                )

    def tail(self):
        length = 3.01 if self.pliosaur else 5.53 if self.tylo else 5.18
        shaft = []
        for i, u in enumerate(np.linspace(0, 1, 8)):
            p = np.array(
                (
                    0.0,
                    1.083
                    - 0.182 * u
                    - (0.07 if self.croc or self.pliosaur else 0.43) * u**4,
                    -0.27 - length * u,
                )
            )
            width = self.girth * (1 - u) ** 1.16 * 0.811 + 0.017
            depth = self.depth * (1 - u) ** 0.87 * 0.83 + 0.014 + 0.034 * sin(pi * u)
            if i < 7:
                self.j[10 + i] = p
            shaft.append(row(p, (width, depth), min(16, 10 + i)))
            if self.croc and i < 7:
                for t in (0, 0.35, 0.7):
                    b = min(16, 10 + i + t)
                    h = depth * (1 - 0.19 * t)
                    for s in (-1, 1):
                        x = s * width * 0.34
                        foot = p + [x, h - 0.114, -t * length / 7]
                        self.spike(
                            foot,
                            foot + [0, 0.27, -0.123],
                            0.097,
                            b,
                            (0.75, 0.74, 0.71),
                            8,
                            7,
                        )
        self.tube(shaft, mat=8, n=22, steps=5)
        if not (self.croc or self.pliosaur):
            p = self.j[16]
            self.tube(
                [
                    row(p + [0, y, z], (w, d), 16)
                    for y, z, w, d in [
                        (-1.03, -1.283, 0.006, 0.012),
                        (-0.611, -0.683, 0.061, 0.224),
                        (-0.158, -0.202, 0.112, 0.349),
                        (0.223, -0.082, 0.106, 0.308),
                        (0.616, -0.311, 0.069, 0.211),
                        (1.112, -0.724, 0.004, 0.011),
                    ]
                ],
                mat=8,
                n=15,
                steps=4,
            )

    def limbs(self):
        for n, s in enumerate((-1, 1)):
            for front in (0, 1):
                k = 25 + 3 * n if front else 17 + 4 * n
                z = 1.57 if front else -0.424
                origin = np.array(
                    [s * self.girth * 0.63, 0.942 if self.croc else 0.847, z]
                )
                self.j[k] = origin
                if self.croc:
                    ankle = origin + [s * 0.673, -0.323, -0.576]
                    self.tube(
                        [
                            row(origin, 0.196, k),
                            row(origin + [s * 0.413, -0.041, -0.069], 0.178, k),
                            row(ankle, 0.117, k),
                            row(ankle + [s * 0.072, -0.089, -0.216], 0.068, k),
                        ],
                        mat=8,
                        n=14,
                        steps=4,
                    )
                    for m in range(-2, 3):
                        end = ankle + [
                            s * (0.164 + 0.117 * m),
                            -0.119,
                            -0.548 + 0.046 * abs(m),
                        ]
                        self.spike(ankle, end, 0.053, k, (0.91, 0.85, 0.72), 8)
                        self.spike(
                            end + [0, 0.021, 0.049], end + [0, -0.038, -0.073], 0.022, k
                        )
                else:
                    span = (
                        (1.33 if front else 1.48)
                        if self.pliosaur
                        else (1.09 if front else 0.82)
                    )
                    self.tube(
                        [
                            row(
                                origin + np.array([s * x, -y, -d]) * span,
                                (w, l * span),
                                k,
                            )
                            for x, y, d, w, l in [
                                (0, 0, 0, 0.201, 0.328),
                                (0.443, 0.151, 0.079, 0.146, 0.307),
                                (0.861, 0.268, 0.238, 0.116, 0.352),
                                (1.41, 0.376, 0.585, 0.082, 0.245),
                                (1.84, 0.402, 1.02, 0.037, 0.105),
                                (1.96, 0.363, 1.231, 0.002, 0.004),
                            ]
                        ],
                        mat=8,
                        n=16,
                        steps=4,
                        axis=(0, 1, 0),
                    )

    def skull(self):
        # The maxilla and dentary hinge separately. Both gum lines follow the
        # same snout outline, so the two rows of teeth interlock at closure.
        o = np.array([0.0, 0.915, 2.78])
        self.j[5] = o
        self.j[6] = o + [0, -0.044, 0.058]
        arc = [-0.31, -0.13, 0, 0.109, 0.247, 0.411, 0.593, 0.786, 0.894, 0.955, 1.0]
        widths = [
            0.011,
            0.69 * self.cheek,
            0.929 * self.cheek,
            self.cheek,
            0.885 * self.cheek,
            self.width * 1.04,
            self.width,
            self.width * 0.883,
            self.width * 0.768,
            self.width * 0.618,
            0.011,
        ]
        if self.croc:
            widths[4:10] = [0.325, 0.177, 0.152, 0.168, 0.241, 0.196]
        thick = [
            0.052,
            0.898,
            1.06,
            1.012,
            0.85,
            0.584,
            0.476,
            0.464,
            0.451,
            0.367,
            0.028,
        ]

        def width(t):
            return np.interp(t, arc, widths)

        def seam(t):
            return 0.023 * sin(t * 10.0) + 0.039 * t * t

        def point(s, t, d=0):
            return o + [s * width(t), seam(t) + d, self.length * t]

        for lower in (0, 1):
            level = 6 if lower else 5
            sign = -1 if lower else 1
            contour = []
            for t, w, ratio in zip(arc, widths, thick):
                h = self.height * ratio * (0.29 if lower else 0.592)
                at = point(0, t, sign * (h + 0.02))
                if lower:
                    at[2] = max(2.516, at[2] - 0.067)
                contour.append(row(at, (w * (0.891 if lower else 1), h), level))
            if lower:
                contour = contour[1:]
            self.tube(contour, mat=8, n=26, steps=4, hard=0.74)
            self.tube(
                [
                    row(
                        point(0, t, sign * 0.019),
                        (width(t) * (0.716 if lower else 0.81), 0.048),
                        level,
                    )
                    for t in arc[2:]
                ],
                (0.216, 0.036, 0.039),
                2,
                18,
                3,
            )
            for s in (-1, 1):
                side = s * (0.693 if lower else 0.786)
                self.tube(
                    [
                        row(point(side, t, sign * 0.045), 0.043, level)
                        for t in arc[2:-1]
                    ],
                    (0.38, 0.094, 0.078),
                    2,
                    9,
                    3,
                )
                count = 20 if self.croc else 16 if not self.pliosaur else 13
                for i, t in enumerate(
                    np.linspace(0.154, 0.889 if self.tylo else 0.948, count)
                ):
                    t += 0.017 * lower
                    root = point(side, t, sign * 0.063)
                    length = 0.231 if self.croc else 0.352 if self.pliosaur else 0.263
                    length *= self.rng.uniform(0.787, 1.153) * (1 - 0.16 * lower)
                    if i in (2, count - 3):
                        length *= 1.26
                    # The interlocking teeth must stay inside the opposite
                    # jaw when the mouth closes, especially at the narrow tip.
                    depth = self.height * np.interp(t, arc, thick)
                    length = min(
                        length, 0.105 + depth * (1.0 if lower else 0.47) + 0.025 * t
                    )
                    self.spike(
                        root,
                        root + [-side * 0.033, -sign * length, -0.057],
                        length * 0.165,
                        level,
                        (0.969, 0.872, 0.681),
                        2,
                        9,
                        (0.023 * side, 0, 0.041),
                    )
        self.oval(
            o + [0, -0.021, 0.996],
            (min(0.146, self.width * 0.6), 0.052, 0.804),
            6,
            (0.51, 0.155, 0.126),
            2,
            16,
        )
        self.oval(
            o + [0, -0.064, 0.275],
            (0.32, 0.146, 0.364),
            6,
            (0.123, 0.029, 0.022),
            2,
            16,
        )
        eyey = 1.219 if self.croc else 1.259
        self.j[7] = (0, eyey, 3.017)
        for s in (-1, 1):
            eye = np.array(
                [s * self.cheek * (0.79 if self.croc else 0.985), eyey, 3.017]
            )
            self.oval(
                eye - [s * 0.078, 0, 0],
                (0.196, 0.183, 0.226),
                5,
                (0.76, 0.79, 0.83),
                8,
                16,
            )
            self.oval(
                eye + [s * 0.013, 0, 0],
                (0.113, 0.107, 0.141),
                5,
                (0.09, 0.071, 0.044),
                1,
                16,
            )
            self.oval(
                eye + [s * 0.059, 0.003, 0.01],
                (0.095, 0.087, 0.095),
                7,
                (0.066, 0.049, 0.036),
                3,
                18,
            )
            self.oval(
                eye + [s * 0.121, 0.005, 0.034],
                (0.049, 0.063, 0.062),
                7,
                (0.95, 0.517, 0.078),
                4,
                16,
            )
            self.oval(
                eye + [s * 0.161, 0.006, 0.049],
                (0.017, 0.047, 0.022),
                7,
                (0.032, 0.015, 0.009),
                3,
                12,
            )
            self.oval(
                eye + [s * 0.177, 0.036, 0.055],
                (0.007, 0.012, 0.01),
                7,
                (1.0, 0.92, 0.81),
                4,
                9,
            )
            self.tube(
                [
                    row(eye + [s * x, y, z], r, 5)
                    for x, y, z, r in [
                        (-0.211, 0.114, -0.424, 0.041),
                        (-0.031, 0.161, -0.113, 0.087),
                        (0.034, 0.128, 0.043, 0.069),
                        (-0.029, 0.056, 0.208, 0.031),
                        (-0.128, 0.015, 0.293, 0.022),
                    ]
                ],
                (0.737, 0.686, 0.563),
                8,
                11,
                3,
            )
            t = 0.901 if self.croc else 0.675
            nose = point(0.429 * s, t, self.height * np.interp(t, arc, thick) * 1.142)
            self.oval(nose, (0.054, 0.037, 0.107), 5, (0.468, 0.512, 0.517), 8, 12)
            self.oval(
                nose + [s * 0.007, 0.024, 0.01],
                (0.036, 0.018, 0.071),
                5,
                (0.084, 0.056, 0.045),
                1,
                10,
            )

    def build(self):
        self.trunk()
        self.tail()
        self.limbs()
        self.skull()
        v = np.vstack(self.v).astype("f4")
        i = np.concatenate(self.i).astype("i4")
        assert np.isfinite(v).all() and i.max() < len(v) and (v[:, 10] < 31).all()
        occlusion(v, i, 1.12)
        return v, i, self.j.astype("f4")


if __name__ == "__main__":
    data = {}
    for name in PROFILES:
        v, i, j = Marine(name).build()
        print(name, len(v), len(i) // 3)
        data.update({name + s: a for s, a in zip("vij", (v, i, j))})
    np.savez_compressed(Path(__file__).resolve().parents[1] / "marine_mesh.npz", **data)
