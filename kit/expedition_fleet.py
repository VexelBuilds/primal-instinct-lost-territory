"""Generate rigid groups for the expedition fleet using local-blender kit/expedition_fleet.py OUT.npz."""

from math import pi, sin, cos
from pathlib import Path
import sys

import bpy  # noqa: F401
import bmesh
from mathutils import Matrix, Vector
import numpy as np

out = {}
verts = []

# Hours of handling wear reveal the dark substrate and bare steel on panel edges.
metal, rubber, paint, orange, lamp, glass, red, olive, gold, turquoise = range(10)


def shape(p, d, c=metal, k=0, r=0, form=0):
    m = bmesh.new()
    if form == 1:
        bmesh.ops.create_uvsphere(m, u_segments=24, v_segments=14, radius=1.0)
        for f in m.faces:
            f.smooth = True
    else:
        bmesh.ops.create_cube(m, size=2)
        if not form:
            bmesh.ops.bevel(
                m, geom=list(m.edges), offset=0.075, segments=2, affect="EDGES"
            )
    x, y, z = r if isinstance(r, tuple) else (r, 0.0, 0.0)
    m.transform(
        Matrix.Translation(p)
        @ Matrix.Rotation(y, 4, "Y")
        @ Matrix.Rotation(z, 4, "Z")
        @ Matrix.Rotation(x, 4, "X")
        @ Matrix.Diagonal(Vector((*d, 1)))
    )
    bmesh.ops.triangulate(m, faces=list(m.faces))
    m.normal_update()
    for f in m.faces:
        for v in f.verts:
            verts.append((*v.co, *(v.normal if f.smooth else f.normal), c, k))
    m.free()


def tube(a, b, r, c=metal, k=0):
    q = Vector(a)
    delta = Vector(b) - q
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=True,
        segments=12,
        radius1=r,
        radius2=r,
        depth=delta.length,
    )
    bm.transform(
        Matrix.Translation(q + delta * 0.5)
        @ delta.to_track_quat("Z", "Y").to_matrix().to_4x4()
    )
    bmesh.ops.triangulate(bm, faces=list(bm.faces))
    bm.normal_update()
    for f in bm.faces:
        for v in f.verts:
            verts.append((*v.co, *f.normal, c, k))
    bm.free()


def store(n):
    out[f"v{n}"] = np.array(verts, "f4")
    out[f"i{n}"] = np.arange(len(verts), dtype="i4")
    print(n, len(verts) // 3)
    verts.clear()


def tank():
    shape((0, 0.78, 0), (1.18, 0.51, 2.46), olive)
    shape((0, 1.3, -0.14), (1.24, 0.23, 2.08), olive)
    shape((0, 1.11, -2.38), (1.15, 0.23, 0.47), olive, 0, -0.54)
    tube((0, 1.47, 0), (0, 1.67, 0), 0.83, rubber, 1)
    shape((0, 1.76, 0.13), (1.04, 0.30, 1.29), olive, 1)
    shape((0, 2.04, 0.18), (0.92, 0.09, 1.01), olive, 1)
    tube((-0.46, 2.12, 0.29), (-0.46, 2.31, 0.29), 0.348, metal, 1)
    tube((-0.46, 2.26, 0.29), (-0.46, 2.37, 0.29), 0.319, olive, 1)
    shape((0.44, 2.23, -0.54), (0.24, 0.17, 0.21), rubber, 1)
    shape((0.44, 2.26, -0.72), (0.2, 0.1, 0.05), glass, 1)
    shape((0, 1.86, -1.08), (0.33, 0.26, 0.3), metal, 2)
    tube((0, 1.86, -1), (0, 1.86, -4.24), 0.139, olive, 2)
    for z in (-1.33, -1.79, -2.54, -3.28, -4.2):
        tube((0, 1.86, z), (0, 1.86, z - 0.19), 0.158, metal, 2)
    tube((0, 1.86, -4.39), (0, 1.86, -4.4), 0.113, rubber, 2)
    for side in (-1, 1):
        x = 1.19 * side
        shape((x, 0.48, 0), (0.37, 0.447, 2.32), rubber)
        shape((x, 1.04, 0), (0.41, 0.14, 2.49), olive)
        for j in range(7):
            z = (j - 3) * 0.654
            tube((x, 0.466, z), (side * 1.58, 0.466, z), 0.29, metal)
            tube((x, 0.466, z), (side * 1.6, 0.466, z), 0.215, olive)
            tube((x, 0.466, z), (side * 1.63, 0.466, z), 0.095, rubber)
        for j in range(15):
            z = (j - 7) * 0.32
            shape((x, 0.067, z), (0.39, 0.062, 0.098), metal, 0, 0, 2)
        for level in (0, 1):
            for j in range(5):
                z = -0.79 + 0.35 * j
                tube(
                    (side, 0.0 + 1.68 + level * 0.19, z),
                    (side * 1.27, 1.78 + level * 0.19, z - 0.09),
                    0.072,
                    rubber,
                    1,
                )
        tube((side * 0.81, 2.0, 0.77), (side * 0.91, 3.12, 1.01), 0.016, rubber, 1)
        shape((side * 1.2, 1.14, -2.5), (0.154, 0.082, 0.038), lamp)
        shape((side * 1.2, 1.08, 2.5), (0.154, 0.082, 0.038), red)
    for j in range(7):
        shape((0, 1.31, 1.53 + 0.117 * j), (0.872, 0.055, 0.039), rubber, 0, -0.17, 2)
    store(13)


def sub():
    shape((0, -0.39, 0.1), (1.03, 0.98, 2.67), orange, 0, 0, 1)
    shape((0, -0.35, -1.52), (0.933, 0.93, 1.15), glass, 0, 0, 1)
    for z in (-1.48, 0.92, 1.18):
        h = 0.938 if z < 0 else 0.978 if z < 1 else 0.91
        for j in range(24):

            def pt(n, z=z, h=h):
                a = n * pi / 12
                return (h * cos(a), -0.36 + 0.98 * h * sin(a), z)

            tube(pt(j), pt(j + 1), 0.048, metal)
    shape((0, 0.33, -0.16), (0.5, 0.44, 0.59), paint)
    tube((0, 0.71, -0.16), (0, 0.86, -0.16), 0.435, metal)
    tube((0, 0.86, -0.16), (0, 0.91, -0.16), 0.38, orange)
    tube((0, 0.42, 0.51), (0, 1.31, 0.51), 0.058, metal)
    shape((0, 1.34, 0.48), (0.18, 0.085, 0.105), lamp)
    for side in (-1, 1):
        x = side * 0.83
        tube((x, -1.32, -1.99), (x, -1.32, 2.08), 0.097, rubber)
        for z in (-1.29, 1.33):
            tube((x, -1.32, z), (x * 0.56, -0.66, z), 0.068, metal)
        shape((x, -0.45, -0.11), (0.29, 0.31, 1.93), gold, 0, 0, 1)
        tube((x, -0.44, -1.52), (x, -0.44, -2.03), 0.181, rubber)
        tube((x, -0.44, -2.03), (x, -0.44, -2.08), 0.159, lamp)
        shape((x, -0.35, 1.89), (0.64, 0.069, 0.51), orange)
        tube((x, -0.35, 2.03), (x, -0.35, 2.39), 0.088, metal)
        for blade in range(4):
            a = blade * pi / 2
            shape(
                (x + 0.17 * cos(a), -0.35 + 0.17 * sin(a), 2.33),
                (0.14, 0.071, 0.035),
                gold,
                1 if side < 0 else 2,
                (0.57, 0, a),
            )
    shape((0, 0.02, 2.14), (0.07, 0.68, 0.35), orange, 0, 0.49)
    shape((0, 0.51, 2.41), (0.072, 0.11, 0.28), paint, 0, 0.49)
    store(15)


def trawler():
    shape((0, -0.25, 0), (1.68, 0.84, 4.11), turquoise, 0, 0, 1)
    shape((0, 0.24, 0.41), (1.53, 0.32, 3.01), turquoise)
    shape((0, 0.49, -0.59), (1.55, 0.11, 3.49), paint, 0, 0, 1)
    shape((0, 0.53, 0.53), (1.54, 0.086, 2.95), paint)
    shape((0, 1.11, -0.42), (1.13, 0.54, 1.29), paint)
    shape((0, 2.0, -0.56), (1.08, 0.47, 1.01), glass)
    shape((0, 2.48, -0.55), (1.27, 0.116, 1.21), orange)
    tube((0, 2.48, 0), (0, 4.13, 0), 0.056, metal)
    shape((0, 3.73, 0), (0.71, 0.063, 0.092), paint, 1)
    tube((0, 4.02, 0), (0, 4.27, 0), 0.086, lamp)
    shape((0, 1.03, 2.01), (0.67, 0.419, 0.736), orange)
    for s in (-1, 1):
        x = 1.45 * s
        for z in (-1.63, -0.67, 0.44):
            shape((1.06 * s, 2, z), (0.05, 0.442, 0.052), paint)
        tube((x, 1.14, 3.42), (x, 1.14, -2.41), 0.043, metal)
        tube((x, 1.14, -2.41), (0, 1.14, -3.9), 0.043, metal)
        for j in range(6):
            z = 3.42 - 1.167 * j
            tube((x, 0.56, z), (x, 1.14, z), 0.038, metal)
            if j % 2 == 1:
                tube((x, 0.98, z), (x * 1.12, 0.13, z), 0.177, rubber)
        tube((x, 0.6, 1.43), (x, 3.2, 3.41), 0.088, metal)
        tube((0, 4.13, 0), (x, 3.2, 3.41), 0.012, rubber)
        tube((x, 3.2, 3.41), (x * 0.33, 1.53, 2.39), 0.022, rubber)
        tube((x * 0.71, 2.52, -1.22), (x * 0.71, 2.52, -1.98), 0.139, metal)
        tube((x * 0.71, 2.52, -1.98), (x * 0.71, 2.52, -2), 0.124, lamp)
    tube((-1.45, 3.2, 3.41), (1.45, 3.2, 3.41), 0.095, orange)
    store(16)


def accessory():
    # Seaplane floats.
    for s in (-1, 1):
        x = s * 1.34
        shape((x, 0.049, -0.41), (0.374, 0.36, 2.81), paint, 0, 0, 1)
        for z in (-1.47, 0.94):
            tube((s * 0.52, 1.44, z), (x, 0.11, z), 0.055, metal)
    store(1)
    for s in (-1, 1):
        x = s * 1.78
        shape((s * 1.28, 1.31, 0.11), (0.82, 0.097, 0.46), olive)
        tube((x, 1.08, -0.79), (x, 1.08, 0.94), 0.292, rubber)
        for i in range(7):
            a = i * pi / 3
            r = 0 if i == 6 else 0.177
            u, v = x + r * cos(a), 1.08 + r * sin(a)
            tube((u, v, -0.82), (u, v, -0.86), 0.063, olive)
        tube((s * 1.1, 1.15, 0.16), (x, 1.29, 0.48), 0.083, metal)
    store(3)
    for s in (-1, 1):
        x = 1.21 * s
        shape((x, 1.44, 0), (0.092, 0.295, 2.03), olive)
        for j in range(4):
            shape((x, 1.45, -1.42 + 0.97 * j), (0.116, 0.254, 0.418), metal)
    shape((0, 2.34, 0), (0.59, 0.21, 0.51), olive, 1)
    tube((0, 2.41, -0.4), (0, 2.41, -1.97), 0.084, rubber, 1)
    store(6)
    for s in (-1, 1):
        x = 0.91 * s
        tube((x, 0.96, -0.7), (x, 2.2, 0.14), 0.049, orange)
        tube((x, 2.2, 0.14), (x, 2.2, 0.95), 0.049, orange)
        tube((x, 2.2, 0.95), (x, 0.92, 2.04), 0.049, orange)
        tube((x, 2.2, 0.14), (-x, 0.95, -0.61), 0.035, metal)
        shape((x, 0.86, 0), (0.19, 0.173, 1.92), orange)
    tube((-0.91, 2.2, 0.14), (0.91, 2.2, 0.14), 0.091, metal)
    for j in range(-2, 3):
        shape((j * 0.32, 2.26, 0.03), (0.128, 0.079, 0.064), lamp)
    store(14)
    shape((0, 1.86, 1.16), (1.18, 1.18, 1.97), paint)
    shape((0, 2.54, -1.81), (1.17, 0.516, 1.32), paint)
    shape((0, 2.52, -3.11), (0.93, 0.323, 0.052), glass)
    for s in (-1, 1):
        shape((s * 1.181, 1.35, 1.18), (0.026, 0.12, 1.93), turquoise)
        shape((s * 1.181, 2.26, 1.11), (0.043, 0.36, 1.39), glass)
        for z in (0.33, 1.16, 1.91):
            shape((s * 1.23, 2.26, z), (0.01, 0.36, 0.027), paint)
        shape((s * 0.88, 0.99, 3.19), (0.14, 0.09, 0.072), red)
        for y in np.arange(1.12, 3.23, 0.26):
            tube((s * 0.79, y, 3.22), (s * 1.12, y, 3.22), 0.022, metal)
        for x in (0.79, 1.12):
            tube((s * x, 1.0, 3.22), (s * x, 3.32, 3.22), 0.03, metal)
        shape((s * 0.52, 3.14, 0.18), (0.48, 0.085, 1.16), glass)
    shape((0, 1.86, 3.14), (0.57, 0.972, 0.053), metal)
    shape((0, 2.19, 3.21), (0.363, 0.32, 0.035), glass)
    store(17)
    for x in (-0.133, 0.133):
        tube((x, 1.05, 0.265), (x, 1.59, 0.265), 0.111, orange)
        shape((x, 1.58, 0.265), (0.111, 0.085, 0.111), metal, 0, 0, 1)
        tube((x, 1.59, 0.265), (x, 1.68, 0.265), 0.036, turquoise)
        for y in (1.14, 1.43):
            tube((x, y, 0.265), (x, y + 0.04, 0.265), 0.117, rubber)
    store(18)
    for x in (-0.31, 0.31):
        shape((x, 0.92, 0.23), (0.116, 0.347, 0.116), gold, 0, 0, 1)
        tube((x, 0.69, 0.23), (x, 0.55, 0.23), 0.122, rubber)
        tube((x, 0.55, 0.23), (x, 0.53, 0.23), 0.063, turquoise)
    store(19)


tank()
sub()
trawler()
accessory()
path = Path(sys.argv[1])
with path.open("xb") as file:
    np.savez_compressed(file, **out)
