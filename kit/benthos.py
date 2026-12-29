"""Generate reusable submerged scenery. Run with local-blender kit/benthos.py NEW_FILE.npz."""

from math import sin, cos, pi, exp
from pathlib import Path
import random
import sys

import bpy
import numpy as np

rng = random.Random(84)
data = {}
points = []
colors = []
faces = []


def vertex(p, c):
    points.append(tuple(p))
    colors.append(c)
    return len(points) - 1


def connect(a, b):
    for i in range(len(a) - 1):
        faces.extend([(a[i], a[i + 1], b[i]), (b[i], a[i + 1], b[i + 1])])


def export(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    assert not mesh.validate()
    mesh.update()
    normals = np.array([v.normal[:] for v in mesh.vertices])
    values = np.column_stack((points, normals, colors)).astype("f4")
    assert np.isfinite(values).all()
    data[name] = values
    data[name + "Ix"] = np.array(faces, "i4")
    print(name, len(values), len(faces))
    bpy.data.meshes.remove(mesh)
    points.clear()
    colors.clear()
    faces.clear()


def spindle(rings, count, axis):
    last = []
    for section in rings:
        ring = [vertex(*axis(section, i * 2 * pi / count)) for i in range(count)]
        ring.append(ring[0])
        if last:
            connect(last, ring)
        last = ring


def stones():
    for cx, cz, r, shade in [
        (0, 0, 1, 0.83),
        (-0.61, 0.34, 0.46, 0.53),
        (0.66, -0.28, 0.38, 1.03),
        (0.21, 0.39, 0.23, 0.64),
    ]:

        def boulder(section, a):
            y, w = section
            x, z = w * cos(a), w * sin(a)
            h = (
                0.88
                + 0.10 * sin(a * 3 + cx * 8)
                + 0.08 * cos(a * 4 + y * 2)
                + 0.036 * sin(13 * a + 6 * y)
            )
            p = (
                cx + r * (x * h * 0.72 - y * 0.21),
                r * (y + 0.076 * x - 0.031 * z),
                cz + z * r * 0.52 * h,
            )
            k = shade * (0.69 + 0.19 * y + 0.10 * sin(6 * a + 3 * y))
            return p, (k * 0.48, k * 0.451, k * 0.39)

        spindle(
            [
                (-0.37, 0.25),
                (-0.11, 1.0),
                (0.09, 0.93),
                (0.36, 0.64),
                (0.43, 0.072),
                (0.435, 0.002),
            ],
            10,
            boulder,
        )
    export("stone")


def weeds():
    for j in range(13):
        base = j * 2.399963
        h = rng.uniform(0.67, 1.5)
        width = rng.uniform(0.021, 0.071)
        spread = rng.uniform(0.26, 0.78)
        green = rng.uniform(0.71, 1.36)
        last = []
        for k in range(9):
            t = k / 8
            a = base + 0.56 * t + 0.2 * sin(t * 6 + base)
            r = 0.055 + spread * t**1.72
            b = a + 1.42 * t
            w = width * (0.04 + 0.96 * sin(pi * (0.95 * t + 0.05)) ** 0.72)
            ring = []
            for sign in (-1, 0, 1):
                y = t * h - 0.16 - spread * t**3 * 0.43
                rib = 1 - abs(sign)
                ring.append(
                    vertex(
                        (
                            r * sin(a) + w * sign * cos(b) + rib * 0.008,
                            y,
                            r * cos(a) - w * sign * sin(b),
                        ),
                        tuple(
                            c * green * (0.26 + 0.74 * t) * (0.82 + 0.31 * rib)
                            for c in (
                                0.33 + 0.16 * t,
                                0.49 + 0.15 * t,
                                0.134 + 0.044 * t,
                            )
                        ),
                    )
                )
            if last:
                connect(last, ring)
            last = ring
    export("plant")


def fish():
    def body(section, a):
        z, w = section
        x, y = w * cos(a), w * sin(a)
        glint = exp(-((0.3 + sin(a)) ** 2) * 30)
        k = 1 - 0.42 * sin(a) + glint * 0.46
        return (x * 0.079, y * 0.139 + z * 0.045, z), (k * 0.49, k * 0.616, k * 0.634)

    spindle(
        [
            (-0.32, 0.17),
            (-0.219, 0.42),
            (-0.085, 0.87),
            (0.079, 1.0),
            (0.185, 0.8),
            (0.264, 0.39),
            (0.31, 0.045),
        ],
        10,
        body,
    )

    def fin(pts, col):
        a = [vertex(p, col) for p in pts]
        for i in range(1, len(a) - 1):
            faces.append((a[0], a[i], a[i + 1]))

    gold = (0.75, 0.516, 0.122)
    fin(
        [
            (0, 0.018, -0.27),
            (0, 0.11, -0.47),
            (0, -0.011, -0.383),
            (0, -0.13, -0.47),
            (0, -0.043, -0.27),
        ],
        gold,
    )
    fin(
        [(0, 0.11, 0.1), (0, 0.18, -0.004), (0, 0.143, -0.14), (0, 0.071, -0.19)],
        (0.182, 0.327, 0.29),
    )
    for side in (-1, 1):
        fin(
            [
                (0.065 * side, 0.018, 0.112),
                (0.14 * side, -0.064, -0.045),
                (0.059 * side, -0.078, 0.048),
            ],
            gold,
        )
        fin(
            [
                (0.026 * side, -0.09, -0.08),
                (0.05 * side, -0.145, -0.157),
                (0.04 * side, -0.06, -0.146),
            ],
            gold,
        )
        for d, r, c in [(0.054, 0.024, gold), (0.06, 0.016, (0.019, 0.028, 0.018))]:

            def pupil(section, a):
                p = (
                    side * (d + r * cos(section)),
                    0.042 + r * sin(section) * sin(a),
                    0.197 + r * sin(section) * cos(a),
                )
                return p, c

            spindle([0.03, 1.03, 1.58, 2.52], 7, pupil)
    export("fish")


if __name__ == "__main__":
    dest = Path(sys.argv[1])
    assert dest.suffix == ".npz" and not dest.exists()
    stones()
    weeds()
    fish()
    np.savez_compressed(dest, **data)
