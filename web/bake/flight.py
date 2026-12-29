"""Build a skinned aircraft, separate landing gear and rotating propellers."""

import sys
from math import cos, pi, sin
from pathlib import Path

import bmesh
import bpy  # noqa: F401
import numpy as np
from mathutils import Matrix, Vector

out = {}
for mode in range(3):
    verts = []
    indices = []

    def part(bm, p, d, color=0, bone=0, r=0, *, verts=verts, indices=indices):
        bm.transform(
            Matrix.Translation(p)
            @ Matrix.Rotation(r, 4, "X")
            @ Matrix.Diagonal(Vector((*d, 1)))
        )
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        bm.normal_update()
        for f in bm.faces:
            i = len(verts)
            indices.extend([i, i + 1, i + 2])
            for v in f.verts:
                verts.append(
                    (*v.co, *(v.normal if f.smooth else f.normal), color, bone)
                )
        bm.free()

    def block(p, d, c=0, k=0, r=0):
        m = bmesh.new()
        bmesh.ops.create_cube(m, size=2)
        bmesh.ops.bevel(m, geom=list(m.edges), offset=0.052, segments=2, affect="EDGES")
        part(m, p, d, c, k, r)

    def pod(p, d, c=0, k=0, r=0):
        m = bmesh.new()
        bmesh.ops.create_uvsphere(m, u_segments=20, v_segments=12, radius=1)
        for f in m.faces:
            f.smooth = True
        part(m, p, d, c, k, r)

    # Variable-section aluminium monocoque, rising tail.
    m = bmesh.new()
    rings = []
    for z, y, w, h in [
        (-3.34, 1.47, 0.36, 0.41),
        (-3, 1.49, 0.62, 0.61),
        (-2.1, 1.56, 0.77, 0.7),
        (-1.4, 1.8, 0.84, 0.99),
        (0.28, 1.78, 0.86, 0.98),
        (1.23, 1.71, 0.79, 0.82),
        (4.9, 1.96, 0.29, 0.34),
        (6, 2.04, 0.14, 0.19),
        (6.22, 2.06, 0.015, 0.02),
    ]:
        ring = [
            m.verts.new((w * cos(i * pi / 12), y + h * sin(i * pi / 12), z))
            for i in range(24)
        ]
        if rings:
            for i in range(24):
                m.faces.new(
                    (rings[-1][i - 1], rings[-1][i], ring[i], ring[i - 1])
                ).smooth = True
        rings.append(ring)
    m.faces.new(rings[0][::-1])
    part(m, (0, 0, 0), (1, 1, 1), 4)
    pod((0, 2.08, -1.15), (0.85, 0.665, 1.08), 6)
    block((0, 2.15, -1.94), (0.039, 0.55, 0.047), 1, 0, 0.63)
    block((0, 2.7, 5.55), (0.093, 0.95, 0.55), 3, 0, 0.48)
    block((0, 2.15, 5.37), (2.23, 0.076, 0.48), 4)
    block((0, 3.31, 5.9), (0.105, 0.12, 0.51), 1)
    for s in [-1, 1]:
        block((s * 3.03, 2.72, -0.24), (3.14, 0.104, 1.08), 4)
        pod((s * 3.03, 2.72, -1.26), (3.18, 0.109, 0.193), 3)
        block((s * 5.9, 2.72, -0.23), (0.36, 0.118, 1.08), 3)
        block((s * 3.97, 2.69, 0.845), (1.8, 0.038, 0.19), 1)
        pod((s * 6.25, 2.73, -0.97), (0.075, 0.08, 0.115), 5 if s > 0 else 7)
        for j in range(4 if mode == 2 else 2):
            block(
                (s * (0.834 - j * 0.046), 2.055, -0.37 + j * 0.5), (0.026, 0.27, 0.2), 6
            )
        block((s * 0.824, 1.48, -0.34), (0.025, 0.07, 1.18), 3)
        block((s * 1.17, 0.62, -0.72), (0.064, 0.65, 0.078), 1, 1)
        block((s * 0.88, 0.98, -0.72), (0.34, 0.05, 0.07), 1, 1)
        if mode == 1:
            pod((s * 1.15, 0.19, 0), (0.36, 0.362, 3.41), 4)
            block((s * 1.16, 0.58, 1.16), (0.046, 0.5, 0.048), 1)
        else:
            for z, x in [(-0.72, 1.18), (4.77, 0.112)]:
                rr = 0.37 if z < 0 else 0.195
                pod((s * x, rr, z), (0.154, rr, rr), 8, 1)
                pod((s * (x + 0.12), rr, z), (0.078, rr * 0.46, rr * 0.46), 0, 1)
        if mode == 2:
            pod((s * 2.61, 2.48, -0.95), (0.39, 0.42, 1.67), 3)
            for a in (-1, 1):
                block(
                    (s * 2.61, 2.48 + a * 0.56, -2.69),
                    (0.099, 0.57, 0.036),
                    8,
                    3 if s < 0 else 4,
                )
    block((0, 1, 4.8), (0.076, 0.852, 0.076), 1, 1)
    if mode != 2:
        pod((0, 1.47, -3.35), (0.231, 0.231, 0.35), 3)
        for f in [-1, 1]:
            block((0, 1.47 + f * 0.6, -3.43), (0.094, 0.61, 0.044), 8, 2)
            block((0, 1.47 + f * 1.166, -3.43), (0.096, 0.05, 0.045), 3, 2)
    out[f"v{mode}"] = np.asarray(verts, "f4")
    out[f"i{mode}"] = np.asarray(indices, "i4")
np.savez_compressed(Path(sys.argv[1]) / "flight.npz", **out)
print([a.shape for a in out.values()])
