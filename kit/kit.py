"""Geometry authoring functions used for the survivor's game mesh."""

import numpy as np
from math import pi, sin, cos

MATERIALS = [
    "cloth",
    "leather",
    "metal",
    "plastic",
    "rope",
    "rubber",
    "glass",
    "skin",
    "hair",
    "eyes",
    "pants",
    "seam",
    "ignite",
]
BONES = "hip spine chest neck head pack pony eyes jaw Lthigh Lcalf Lfoot Rthigh Rcalf Rfoot Larm Lfore Lhand Rarm Rfore Rhand flare Lfinger Rfinger".split()


def rgb(c):
    if isinstance(c, str):
        return np.array(list(bytes.fromhex(c.lstrip("#"))), float) / 255.0
    return np.asarray(c, float)


def normalize(x):
    return x / np.maximum(1.0e-12, np.linalg.norm(x, axis=-1, keepdims=True))


def grid(rows, cols, wrap=True, flip=False):
    a, b = np.meshgrid(
        np.arange(rows - 1), np.arange(cols if wrap else cols - 1), indexing="ij"
    )
    j = (a * cols + b).flatten()
    k = (a * cols + ((b + 1) % cols)).flatten()
    f = np.column_stack([j, k, k + cols, k + cols, j + cols, j]).reshape(-1, 3)
    return f[:, ::-1] if flip else f


def weights(b):
    if isinstance(b, str):
        return [BONES.index(b)] * 4 + [1, 0, 0, 0]
    items = sorted(b.items(), key=lambda r: -r[1])[:4]
    return (
        [BONES.index(k) for k, v in items]
        + [0] * (4 - len(items))
        + [v / sum(n for _, n in items) for k, v in items]
        + [0] * (4 - len(items))
    )


class Mesh:
    def __init__(self):
        self.data = []
        self.indices = []
        self.count = 0

    def mesh(self, points, triangles, color, mat, bone="pack", normals=None):
        p = np.asarray(points, float).reshape(-1, 3)
        f = np.array(triangles, dtype=np.int32).reshape(-1, 3)
        if normals is None:
            a, b, c = p[f].transpose(1, 0, 2)
            q = normalize(np.cross(b - a, c - a))
            norm = np.zeros_like(p)
            for j in range(3):
                np.add.at(norm, f[:, j], q)
            normals = normalize(norm)
        if isinstance(bone, (str, dict)):
            wt = np.broadcast_to(weights(bone), (len(p), 8))
        else:
            wt = np.asarray([weights(b) for b in bone])
        cc = np.broadcast_to(rgb(color), p.shape)
        self.data.append(
            np.column_stack(
                [p, normals, cc, np.full(len(p), MATERIALS.index(mat)), wt]
            ).astype("f4")
        )
        self.indices.append(f + self.count)
        self.count += len(p)

    def arrays(self):
        return np.vstack(self.data), np.vstack(self.indices).astype("u4")

    def ell(self, center, radii, color, mat, bone="pack", n=14, k=9, rot=None):
        a, t = np.meshgrid(
            np.arange(n) * 2 * pi / n, np.linspace(-pi / 2, pi / 2, k + 1)
        )
        s = np.stack(
            [np.cos(a) * np.cos(t), np.sin(t), np.sin(a) * np.cos(t)], 2
        ).reshape(-1, 3)
        p = s * radii
        ns = normalize(s / np.maximum(radii, 0.000001))
        if rot is not None:
            r = np.array(rot)[:3, :3].T
            p = p @ r
            ns = ns @ r
        self.mesh(p + center, grid(k + 1, n, True, True), color, mat, bone, ns)

    def box(self, center, size, color, mat, bone="pack", rot=None, bevel=0.0):
        half = np.broadcast_to(np.asarray(size) * 0.5, (3,))
        R = np.eye(3) if rot is None else np.array(rot)[:3, :3]
        b = min(float(bevel), 0.98 * min(half))
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            z = np.array([-1.0, 1.0])
            x = z * half[j]
            y = z * half[k]
            if b > 0:
                x = np.sort(np.r_[x, x - z * b])
                y = np.sort(np.r_[y, y - z * b])
            u, v = np.meshgrid(x, y)
            for sign in (-1, 1):
                p = np.zeros((u.size, 3))
                p[:, i] = half[i] * sign
                p[:, j] = u.ravel()
                p[:, k] = v.ravel()
                if b:
                    q = np.clip(p, -half + b, half - b)
                    ns = normalize(p - q)
                    p = q + ns * b
                else:
                    ns = p * 0.0
                    ns[:, i] = sign
                self.mesh(
                    p @ R.T + center,
                    grid(len(x), len(x), False, sign < 0),
                    color,
                    mat,
                    bone,
                    ns @ R.T,
                )

    def tube(self, points, radius, color, mat, bone="pack", n=8, closed=False):
        p = np.asarray(points, float)
        if len(p) < 2:
            return
        d = normalize(np.diff(np.vstack([p, p[0]]) if closed else p, axis=0))
        tang = (
            normalize(np.roll(d, 1, 0) + d)
            if closed
            else normalize(np.vstack([d[:1], d[1:] + d[:-1], d[-1:]]))
        )
        q = np.eye(3)[np.argmin(np.abs(tang[0]))]
        ax = []
        for t in tang:
            q = q - t * np.dot(q, t)
            if np.linalg.norm(q) < 1.0e-6:
                q = np.cross(t, np.eye(3)[np.argmin(abs(t))])
            q = normalize(q)
            ax.append(q)
        ax = np.array(ax)
        if closed:
            bp = np.cross(tang[0], ax[0])
            theta = np.arctan2(np.dot(ax[-1], bp), np.dot(ax[-1], ax[0]))
            u = np.arange(len(p))[:, None] * (-theta / len(p))
            ax = ax * np.cos(u) + np.cross(tang, ax) * np.sin(u)
        theta = np.arange(n) * 2 * pi / n
        ns = (
            ax[:, None, :] * np.cos(theta)[None, :, None]
            + np.cross(tang, ax)[:, None, :] * np.sin(theta)[None, :, None]
        )
        r = np.broadcast_to(radius, (len(p),))
        pts = p[:, None, :] + ns * r[:, None, None]
        f = grid(len(p) + int(closed), n) % (len(p) * n)
        if not closed:
            cap = np.array([[0, i + 1, i] for i in range(1, n - 1)])
            f = np.vstack([f, cap, cap[:, ::-1] + (len(p) - 1) * n])
        if isinstance(bone, (list, tuple)):
            bone = [b for b in bone for _ in range(n)]
        if rgb(color).ndim == 2:
            color = np.repeat(color, n, axis=0)
        self.mesh(pts.reshape(-1, 3), f, color, mat, bone, ns.reshape(-1, 3))
