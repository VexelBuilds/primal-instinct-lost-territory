"""Bake expansion predators for the existing 32-joint animation palette."""

from pathlib import Path
import numpy as np
from forge import row, Body
from marine_mesh import Marine, PROFILES

PROFILES.update(
    {
        "Megalodon": (1.9, 0.97, 0.76, 0.757, 1.18, 1.08),
        "Titanoboa": (1.67, 0.453, 0.27, 0.305, 0.327, 0.29),
        "Deinosuchus": (2.14, 0.65, 0.31, 0.346, 1.02, 0.78),
    }
)


class Shark(Marine):
    def trunk(self):
        super().trunk()
        self.tube(
            [
                row((0, y, z), (r, d), 1)
                for y, z, r, d in (
                    (1.76, 0.18, 0.22, 1.05),
                    (2.26, -0.07, 0.136, 0.865),
                    (2.95, -0.34, 0.08, 0.438),
                    (3.55, -0.84, 0.011, 0.031),
                    (3.57, -0.869, 0.003, 0.008),
                )
            ],
            n=15,
            mat=8,
            steps=5,
        )
        for s in (-1, 1):
            for i in range(5):
                x = s * (1.118 - 0.041 * i)
                z = 1.12 + 0.136 * i
                self.tube(
                    [
                        row((x - 0.135 * s, y, z + dz), r, 2 + i * 0.21)
                        for y, dz, r in (
                            (0.51, 0.04, 0.002),
                            (0.692, -0.06, 0.018),
                            (0.961, -0.087, 0.03),
                            (1.23, 0.017, 0.028),
                            (1.535, 0.117, 0.002),
                        )
                    ],
                    (0.086, 0.036, 0.04),
                    1,
                )

    def limbs(self):
        for s in (-1, 1):
            for front, ix in (
                (True, 25 if s < 0 else 28),
                (False, 17 if s < 0 else 21),
            ):
                pos = np.array(
                    [0.77 * s, 0.64, 1.046] if front else [0.4 * s, 0.53, -1.58]
                )
                self.j[ix] = pos
                scale = 1 if front else 0.43
                self.tube(
                    [
                        row(
                            pos + scale * np.array((x * s, y, z)),
                            (w * scale, d * scale),
                            ix,
                        )
                        for x, y, z, w, d in (
                            (0, 0, 0, 0.184, 0.785),
                            (0.624, -0.14, -0.17, 0.103, 0.551),
                            (1.271, -0.208, -0.655, 0.061, 0.35),
                            (2.17, -0.33, -1.532, 0.009, 0.07),
                            (2.27, -0.325, -1.612, 0.002, 0.004),
                        )
                    ],
                    mat=8,
                    n=16,
                    axis=(0, 1.0, 0),
                    steps=4,
                )

    def tail(self):
        # Heavy peduncle and extended upper lobe of a shark's caudal fin.
        knots = [
            (0, 1.07, -0.28),
            (0, 1.09, -1),
            (0, 1.08, -1.74),
            (0, 1.08, -2.55),
            (0, 1.02, -3.33),
            (0, 1.07, -4.17),
            (0, 1.1, -4.7),
        ]
        self.j[10:17] = knots
        self.tube(
            [
                row(p, r, k + 10)
                for k, (p, r) in enumerate(
                    zip(
                        knots,
                        [
                            (0.83, 0.82),
                            (0.95, 0.82),
                            (0.72, 0.69),
                            (0.52, 0.51),
                            (0.33, 0.372),
                            (0.23, 0.26),
                            (0.19, 0.23),
                        ],
                    )
                )
            ],
            mat=8,
            n=26,
            steps=5,
        )
        self.tube(
            [
                row((0, y, z), (r, d), 16)
                for y, z, r, d in (
                    (-0.21, -5.84, 0.006, 0.013),
                    (0.36, -5.27, 0.079, 0.27),
                    (0.975, -4.89, 0.163, 0.446),
                    (1.28, -4.796, 0.21, 0.523),
                    (1.936, -5.113, 0.098, 0.488),
                    (2.79, -5.71, 0.046, 0.287),
                    (3.258, -6.145, 0.004, 0.02),
                )
            ],
            n=16,
            mat=8,
            steps=4,
        )


class Serpent(Marine):
    def trunk(self):
        self.j[0:5] = [
            (0, 1.12, 0),
            (0, 1.13, 0.638),
            (0, 1.18, 1.223),
            (0, 1.129, 1.8),
            (0, 0.99, 2.23),
        ]
        self.tube(
            [
                row(p, r, i)
                for i, (p, r) in enumerate(
                    zip(
                        list(self.j[:5]) + [(0, 0.943, 2.886)],
                        [0.32, 0.338, 0.306, 0.265, 0.234, 0.28],
                    )
                )
            ],
            mat=8,
            n=22,
            steps=6,
        )

    def limbs(self):
        pass

    def tail(self):
        shaft = []
        for i in range(7):
            self.j[i + 10] = (0, 1.12, -1.27 * i)
            shaft.append(
                row(self.j[i + 10], max(0.004, 0.323 * (1 - (i / 6) ** 2.66)), 10 + i)
            )
        self.tube(shaft, mat=8, n=20, steps=9)


def mantis():
    """Sickle-shaped keratin extensions weighted to the three hand joints."""
    with np.load(Path(__file__).resolve().parents[1] / "residents.npz") as source:
        v, i, j = (source["allo" + suffix] for suffix in "vij")
    model = Body("Therizinosaurus")
    for sign, bone in ((-1, 27), (1, 30)):
        for digit in (-1, 0, 1):
            blade = []
            for t in np.linspace(0, 1, 13):
                x = sign * (0.055 * digit + 0.12 * t * digit + 0.104 * t)
                y = -0.141 - 0.12 * t - 0.736 * t**2
                z = 0.103 + t * (1.428 - 0.27 * abs(digit)) - 0.521 * t * t
                r = 0.053 * (1.0 - t**1.79) + 0.001
                blade.append(row(j[bone] + [x, y, z], (r * 0.67, r * 1.24), bone))
            model.tube(blade, (0.452, 0.399, 0.31), 2, n=8, steps=1)
    return (
        np.vstack((v, *model.v)).astype("f4"),
        np.concatenate((i, np.concatenate(model.i) + len(v))).astype("i4"),
        j,
    )


def write(file):
    data = {}
    for name, cls in (
        ("Megalodon", Shark),
        ("Titanoboa", Serpent),
        ("Deinosuchus", Marine),
    ):
        model = cls(name)
        model.croc = name == "Deinosuchus"
        v, i, j = model.build()
        print(name, len(v), len(i) // 3)
        data.update({name + suffix: values for suffix, values in zip("vij", (v, i, j))})
    for suffix, a in zip("vij", mantis()):
        data["Therizinosaurus" + suffix] = a
    assert not file.exists()
    np.savez_compressed(file, **data)


if __name__ == "__main__":
    import sys

    write(Path(sys.argv[1]))
