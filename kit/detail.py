"""Bake high-detail skinned surfaces from the original bind poses. Run via local-blender."""

import sys
from pathlib import Path

import bpy
import numpy as np

bpy.context.preferences.filepaths.use_scripts_auto_execute = False
src = Path(__file__).resolve().parents[1] / "crossfire"
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(28374)
packet = {}


def unit(x):
    return x / np.maximum(1e-9, np.linalg.norm(x, axis=-1, keepdims=True))


def refine(v, f, bones, mask=None):
    # Split curved faces along shared edges. Interpolate joint influence by
    # joint number, since adjacent vertices do not use the same slot order.
    f = f.reshape(-1, 3)
    solid = f[:0]
    if mask is not None:
        solid = f[~mask]
        f = f[mask]
    edges = np.stack([f, np.roll(f, -1, axis=1)], axis=2).reshape(-1, 2)
    e, idx = np.unique(np.sort(edges, axis=1), axis=0, return_inverse=True)
    a, b = v[e[:, 0]], v[e[:, 1]]
    m = (a + b) * 0.5
    d = b[:, :3] - a[:, :3]
    na, nb = a[:, 3:6], b[:, 3:6]

    def proj(n):
        return (d * n).sum(1, keepdims=True) * n

    offset = (proj(nb) - proj(na)) * 0.125
    m[:, :3] += offset * np.clip(((na * nb).sum(1, keepdims=True) - 0.32) * 2.2, 0, 1)
    m[:, 3:6] = unit(na + nb + na * 1e-7)
    ids = np.arange(len(e))
    if bones:
        table = np.zeros((len(e), 72 if bones == 12 else 24), "f")
        for row in [a, b]:
            for j in range(4):
                table[ids, row[:, bones + j].astype(int)] += 0.5 * row[:, bones + 4 + j]
        keys = np.argpartition(-table, 3, axis=1)[:, :4]
        weights = table[ids[:, None], keys]
        m[:, bones : bones + 4] = keys
        m[:, bones + 4 : bones + 8] = weights / np.maximum(
            0.0001, weights.sum(axis=1, keepdims=True)
        )
        if bones == 12:
            m[:, 6:9] = unit(m[:, 6:9] + 1e-6 * a[:, 6:9])
            m[:, 9] = a[:, 9]
        else:
            m[:, 9] = a[:, 9]
    else:
        m[:, 9] = a[:, 9]
        # Preserve the fractional two-joint skinning convention.
        m[:, 10] = np.where(abs(a[:, 10] - b[:, 10]) > 1, a[:, 10], m[:, 10])
    ab, bc, ca = (idx.reshape(-1, 3) + len(v)).T
    i, j, k = f.T
    faces = np.concatenate(
        [
            solid,
            np.stack([i, ab, ca], 1),
            np.stack([ab, j, bc], 1),
            np.stack([ca, bc, k], 1),
            np.stack([ab, bc, ca], 1),
        ]
    )
    return np.vstack((v, m)), faces


def save(key, v, f):
    faces = f.reshape(-1, 3)
    assert np.isfinite(v).all() and faces.min() >= 0 and faces.max() < len(v)
    ob = bpy.data.meshes.new(key)
    ob.from_pydata(v[:, :3].tolist(), [], faces.tolist())
    ob.update()
    assert len(ob.polygons) == len(faces)
    print(key, len(v), len(faces), flush=True)
    bpy.data.meshes.remove(ob)
    packet[key + "v"] = v.astype("f4")
    packet[key + "i"] = faces.astype("u4")


with np.load(src / "tyrant.npz") as a:
    v, f = refine(a["verts"], a["inds"], 12)
    # Sculpt the dorsal scutes in the bind pose, leaving the jaw seam and feet alone.
    p = v[:, :3] * 0.0104
    x, y, z = p.T
    ridge = (
        np.clip((v[:, 4] - 0.31) * 1.7, 0, 1)
        * np.exp(-np.square(x / 0.33))
        * np.clip((3.9 - z) * 2, 0, 1)
        * np.clip((y - 2.8) * 1.6, 0, 1)
    )
    v[:, :3] += v[:, 3:6] * (ridge * (0.82 + 0.45 * np.cos(26 * z)) * 3.1)[:, None]
    save("rex", v, f)
with np.load(src / "ranger.npz") as a:
    v, f = a["verts"], a["faces"]
    mask = np.all((v[f, 9] == 7) & (v[f, 1] > 1.485), axis=1)
    v, f = refine(v, f, 10, mask)
    # Facial planes, cheek pad and jaw taper.
    x, y, z = v[:, :3].copy().T
    skin = (v[:, 9] == 7) & (y > 1.49)
    nose = np.exp(-(((y - 1.593) / 0.028) ** 2) - (x / 0.019) ** 2) * np.clip(
        (-z - 0.076) * 35, 0, 1
    )
    v[skin, 2] += 0.009 * nose[skin]
    v[skin, 0] *= 1 - 0.102 * np.exp(-(((y[skin] - 1.54) / 0.04) ** 2))
    v[skin, 2] -= 0.0028 * np.exp(
        -(((abs(x[skin]) - 0.041) / 0.023) ** 2) - ((y[skin] - 1.60) / 0.018) ** 2
    )
    # Joined circular cross-sections for leather piping, loose hair and stitches.
    lines = []
    tris = []
    count = len(v)

    def cord(points, radius, bone, dye, kind, sides=5):
        global count
        p = np.array(points)
        t = unit(np.gradient(p, axis=0))
        axis = np.eye(3)[np.argmin(abs(t[0]))]
        u = unit(np.cross(t, axis))
        w = np.cross(t, u)
        angle = 2 * np.pi * np.arange(sides) / sides
        normal = (
            u[:, None] * np.cos(angle)[None, :, None]
            + w[:, None] * np.sin(angle)[None, :, None]
        )
        n = len(p)
        pts = p[:, None, :] + normal * np.broadcast_to(radius, (n,))[:, None, None]
        row = np.zeros((n * sides, 19), "f")
        row[:, :3] = pts.reshape(-1, 3)
        row[:, 3:6] = normal.reshape(-1, 3)
        row[:, 6:9] = dye
        row[:, 9] = kind
        row[:, 10] = bone
        row[:, 14] = 1
        row[:, 18] = 0.91
        ix = np.arange((n - 1) * sides)
        j = ix // sides * sides + (ix + 1) % sides
        tris.append(
            np.stack([ix, j, j + sides, ix, j + sides, ix + sides], 1).reshape(-1, 3)
            + count
        )
        count += len(row)
        lines.append(row)

    for s in (-1, 1):
        for j in range(14):
            u = np.linspace(0, 1, 13)
            b = rng.uniform(-0.01, 0.01)
            a = rng.uniform(0.69, 1.16)
            cord(
                np.stack(
                    [
                        s * (0.062 + 0.022 * np.sin(u * 2.44) + b),
                        1.692 - u * 0.177 * a,
                        -0.051 + 0.067 * u + 0.018 * np.sin(6 * u + j * 0.3),
                    ],
                    1,
                ),
                0.0013 * (1 - u * 0.93),
                4,
                [0.103, 0.066, 0.043],
                8,
            )
        # stitch the outer trouser seams along the actual skinned surface
        for y0 in np.arange(0.21, 0.91, 0.013):
            region = v[
                (v[:, 9] == 10) & (abs(v[:, 1] - y0) < 0.025) & (s * v[:, 0] > 0.095)
            ]
            if not len(region):
                continue
            p = region[np.argmax(s * region[:, 0]), :3].copy()
            p[0] += 0.0005 * s
            cord(
                [p, p + [0, 0.007, 0]],
                0.0013,
                9 + (s > 0) * 3 + (y0 < 0.52),
                [0.48, 0.4, 0.27],
                1,
                4,
            )
    for j in range(44):
        t = np.linspace(0, 1, 14)
        offset = rng.uniform(-0.024, 0.024)
        cord(
            np.stack(
                [
                    offset - 0.029 * t + 0.008 * np.sin(t * 5 + j),
                    1.64 + 0.027 * np.sin(t * 4.2) - 0.109 * t**2 + 0.60 * offset,
                    0.103 + 0.219 * t,
                ],
                1,
            ),
            0.0017 * (1 - 0.93 * t),
            6,
            [0.125, 0.075, 0.038],
            8,
        )
    save("hero", np.vstack([v, *lines]), np.vstack([f, *tris]))
for filename in ("fauna", "residents"):
    with np.load(src / (filename + ".npz")) as data:
        for key in data.files:
            if not key.endswith("v"):
                continue
            kind = key[:-1]
            v = data[key]
            f = data[kind + "i"].reshape(-1, 3)
            if kind in ("raptor", "deinon", "carno", "spino", "allo"):
                # Split continuous surfaces only. Hard-edged claws retain their bevels.
                v, f = refine(v, f, 0, np.all(v[f, 9] == 0, axis=1))
                save(kind, v, f)
np.savez_compressed(out / "detail.npz", **packet)
# A seamless 2K scale relief field. Baked once, sampled in material coordinates.
N = 2048


def voronoi(cells):
    grid = rng.random((cells, cells, 3), dtype="f") * 0.76 + 0.12
    out = np.empty((N, N, 2), "f")
    x = np.arange(N)[None, :] * cells / N
    for y0 in range(0, N, 128):
        y = np.arange(y0, y0 + 128)[:, None] * cells / N
        d1 = np.full((128, N), 10.0)
        d2 = d1.copy()
        keep = 0.0
        for i in (-1, 0, 1):
            for j in (-1, 0, 1):
                ix = x.astype(int) + i
                iy = y.astype(int) + j
                a, b, c = np.moveaxis(grid[iy % cells, ix % cells], 2, 0)
                d = (a + ix - x) ** 2 + (b + iy - y) ** 2
                keep = np.where(d < d1, c, keep)
                d2 = np.minimum(d2, np.maximum(d, d1))
                d1 = np.minimum(d1, d)
        gap = np.sqrt(d2) - np.sqrt(d1)
        out[y0 : y0 + 128, :, 0] = (
            (1 - np.exp(-gap * 8))
            * (0.72 + 0.28 * keep)
            * np.clip(1.06 - d1 * 0.52, 0.18, 1)
        )
        out[y0 : y0 + 128, :, 1] = keep
    return out


a = voronoi(74)
b = voronoi(156)
h = a[:, :, 0] * 0.85 + 0.15 * b[:, :, 0]
rgba = np.stack([h, np.round((a[:, :, 1] * 0.8 + b[:, :, 1] * 0.2) * 31) / 31], axis=-1)
np.savez_compressed(out / "relief.npz", rgba=np.uint8(np.clip(rgba, 0, 1) * 255))
