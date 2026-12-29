"""Add close-range understory to the original plant draws, retaining instance ownership."""

import sys
from math import cos, sin, tau
from pathlib import Path

import bpy
import numpy as np

bpy.context.preferences.filepaths.use_scripts_auto_execute = False
root = Path(__file__).resolve().parents[1]
dst = Path(sys.argv[1])
dst.mkdir(exist_ok=True, parents=True)
with np.load(root / "crossfire/botany.npz", allow_pickle=False) as f:
    data = dict(f)
rng = np.random.default_rng(1642)
up = np.array([0.0, 1.0, 0.0])


def radial(a):
    return np.array([cos(a), 0.0, sin(a)])


def strip(line, wide, layer, tint, sway):
    i = len(mesh)
    for j, (p, w) in enumerate(zip(line, wide)):
        u = j / (len(line) - 1)
        tang = w / np.linalg.norm(w)
        n = np.cross(tang, line[min(len(line) - 1, j + 1)] - line[max(j - 1, 0)])
        n = n / np.linalg.norm(n)
        if n[1] < 0:
            n = -n
        for k in (0, 1):
            mesh.append(
                [
                    *(p + (2 * k - 1) * w),
                    *n,
                    *tang,
                    k,
                    u,
                    layer,
                    *tint,
                    0.65 + 0.32 * u,
                    sway * u,
                ]
            )
        if j:
            v = i + 2 * j
            indices.extend([v - 2, v - 1, v, v - 1, v + 1, v])


def stem(line, width, col, sway=0):
    i = len(mesh)
    sides = 5
    for j, p in enumerate(line):
        u = j / (len(line) - 1)
        a = line[min(len(line) - 1, j + 1)] - line[max(0, j - 1)]
        a = a / np.linalg.norm(a)
        b = np.cross(a, np.eye(3)[np.argmin(abs(a))])
        b /= np.linalg.norm(b)
        c = np.cross(a, b)
        for k in range(sides):
            t = k * tau / sides
            n = cos(t) * b + sin(t) * c
            mesh.append(
                [
                    *(p + n * width[j]),
                    *n,
                    *np.cross(a, n),
                    k / sides,
                    u,
                    0.0,
                    *col,
                    0.74 + 0.18 * u,
                    sway * u,
                ]
            )
            if j:
                m = i + j * sides + k
                h = i + j * sides + (k + 1) % sides
                indices.extend([m - sides, h - sides, m, m, h - sides, h])


def frond(pos, az, length, reach, layer, tint, bend):
    axis = radial(az)
    side = radial(az + tau * 0.25)
    u = np.linspace(0.0, 1.0, 4)
    line = [pos + axis * length * t + up * (reach * t + bend * t * (1 - t)) for t in u]
    strip(
        line,
        [side * length * (0.21 + 0.04 * sin(t * tau)) for t in u],
        layer,
        tint,
        0.028 if reach > 0.1 else 0.003,
    )


for name in ("fig", "palm", "fern", "cover", "plantain", "grass"):
    key = name + "1"
    mesh = data[key + "_v"].tolist()
    indices = data[key + "_i"].ravel().tolist()
    tree = name in ("fig", "palm")
    if tree:
        # Buttresses and a loose mesh of aerial roots that follow the trunk.
        for i in range(8 if name == "fig" else 5):
            axis = radial(0.89 * i)
            perp = np.cross(axis, up)
            k = 1.0 if name == "fig" else 0.47
            dist = k * rng.uniform(1.15, 2.15)
            end = dist * axis
            t = np.linspace(0, 1, 6)
            stem(
                [
                    (0.14 + 0.86 * u) * end
                    + up * k * (1.61 * (1 - u) ** 3 - 0.08 * u)
                    + perp * 0.13 * sin(u * 6.0)
                    for u in t
                ],
                k * np.linspace(0.23, 0.052, 6),
                [0.185, 0.154, 0.093],
            )
            frond(
                end * 0.8 + up * 0.054,
                i * 2.14,
                0.82,
                0.41,
                4,
                [0.17, 0.32, 0.092],
                0.64,
            )
        # Anchor each trailing vine to a real point in a bough.
        v = data[key + "_v"]
        select = v[
            (v[:, 1] > 6.4)
            & (v[:, 1] < 11.8)
            & (v[:, 11] < 2)
            & (np.linalg.norm(v[:, [0, 2]], axis=1) > 0.91)
        ]
        for anchor in rng.permutation(select)[: 7 if name == "fig" else 3]:
            h = rng.uniform(2.8, 5.9)
            t = np.linspace(0, 1, 10)
            line = [anchor[:3] + 0.19 * radial(7 * u) * u - up * h * u for u in t]
            stem(line, np.linspace(0.031, 0.009, len(t)), [0.119, 0.167, 0.058], 0.083)
            for j in range(2, 10, 2):
                frond(line[j], j * 1.7, 0.31, -0.28, 2, [0.183, 0.312, 0.108], 0.11)
    for i in range(10 if tree or name == "cover" else 2 if name != "grass" else 1):
        az = rng.uniform(0, tau)
        p = radial(az) * rng.uniform(0.33, 1.32) + up * 0.037
        frond(
            p,
            az + 1.2,
            rng.uniform(0.17, 0.55),
            0.021,
            2,
            [0.42, 0.286, 0.104] if i % 2 else [0.279, 0.219, 0.097],
            0.085,
        )
        if i % 3 == 0 and name != "grass":
            stem(
                [p - up * 0.098, p + up * 0.021, p + up * 0.064],
                [0.13, 0.105, 0.051],
                [0.271, 0.261, 0.214],
            )
    if name in ("cover", "plantain", "fern"):
        for j in range(4):
            frond(
                radial(1.44 * j) * 0.31,
                1.44 * j,
                0.63,
                0.32,
                4,
                [0.221, 0.327, 0.113],
                0.43,
            )
    verts = np.array(mesh, dtype="f4")
    faces = np.array(indices, dtype="u4")
    assert np.isfinite(verts).all() and faces.max() < len(mesh)
    obj = bpy.data.meshes.new(name)
    obj.from_pydata(verts[:, :3].tolist(), [], faces.reshape(-1, 3).tolist())
    print(key, len(obj.polygons))
    data[key + "_v"], data[key + "_i"] = verts, faces
np.savez_compressed(dst / "botany.npz", **data)
