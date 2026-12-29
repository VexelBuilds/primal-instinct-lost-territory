import math
from pathlib import Path
import numpy as np
from math import sin, cos, pi, sqrt

ROOT = Path(__file__).resolve().parent
with np.load(ROOT / "tyrant.npz") as packet:
    rest, base, bind, joints, verts, inds = [
        packet[k] for k in ("rest", "base", "bind", "joints", "verts", "inds")
    ]
S = 3.64


_identity = np.eye(4)


def eye():
    return _identity.copy()


def T(x=0, y=0, z=0):
    m = eye()
    m[:3, 3] = [x, y, z]
    return m


def R(i, theta):
    m = eye()
    j, k = (i + 1) % 3, (i + 2) % 3
    m[j, j] = m[k, k] = cos(theta)
    m[j, k] = -sin(theta)
    m[k, j] = sin(theta)
    return m


def X(a):
    return R(0, a)


def Y(a):
    return R(1, a)


def Z(a):
    return R(2, a)


def scale(s):
    return np.diag([s, s, s, 1])


def unit(v):
    return v / np.maximum(1e-8, np.linalg.norm(v))


def at(m, p):
    return T(*p) @ m @ T(*(-p))


def ease(t, a, b):
    x = min(1, max(0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def curve(points):
    x, y = np.array(points, dtype=float).T
    d = np.diff(x)
    m = np.diff(y) / d
    k = np.zeros(len(x))
    k[0] = m[0]
    k[-1] = m[-1]
    for i in range(1, len(x) - 1):
        if m[i - 1] * m[i] > 0:
            a = 2 * d[i] + d[i - 1]
            b = 2 * d[i - 1] + d[i]
            k[i] = (a + b) / (a / m[i - 1] + b / m[i])

    def sample(t):
        i = min(len(x) - 2, max(0, int(np.searchsorted(x, t)) - 1))
        u = min(1.0, max(0.0, (t - x[i]) / d[i]))
        v = 1.0 - u
        return float(
            y[i]
            + (y[i + 1] - y[i]) * u * u * (1.0 + 2.0 * v)
            + d[i] * u * v * (v * k[i] - u * k[i + 1])
        )

    return sample


def bell(t, a, w):
    return math.exp(-(((t - a) / w) ** 2))


def cross3(a, b):
    x, y, z = a
    u, v, w = b
    return np.array((y*w-z*v, z*u-x*w, x*v-y*u))


def turn(u, v):
    a = unit(u)
    b = unit(v)
    x, y, z = cross3(a, b)
    d = float(a @ b)
    if d < -0.999999:
        q = unit(np.cross(a, [0, 1, 0] if abs(a[1]) < 0.9 else [1, 0, 0]))
        m = eye()
        m[:3, :3] = 2 * np.outer(q, q) - np.eye(3)
        return m
    k = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    m = eye()
    m[:3, :3] += k + k @ k / (1 + d)
    return m


def leg(m, n, goal, footrot):
    p = rest[n : n + 4, :3, 3] * S
    root = m[n, :3, 3].copy()
    end = goal[:3]
    a = float(goal[3])
    # Hock position and two-segment knee solver
    toe = Y(a) @ X(footrot)
    toank = (end - root) @ Y(a)[:3, 2]
    ha = 0.31 + np.clip(-toank * 0.32, -0.25, 0.56) + footrot * 0.57
    hock = Y(a) @ X(ha)
    ankle = end + hock[:3, :3] @ (p[2] - p[3])
    d = ankle - root
    dist = np.linalg.norm(d)
    dr = unit(d)
    l1, l2 = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[1] - p[2])
    w = (l1 * l1 + dist**2 - l2 * l2) / (2 * dist)
    r = sqrt(max(0.005, l1 * l1 - w * w))
    forward = (Y(a) @ np.array([0.1 if n == 48 else -0.1, 0, 1, 0]))[:3]
    knee = root + w * dr + r * unit(forward - dr * np.dot(forward, dr))
    for j, bone, tar in (
        (0, root, knee),
        (1, knee, ankle),
        (2, ankle, end),
        (3, end, None),
    ):
        rot = Y(a)
        if j < 2:
            rot = turn(rot[:3, :3] @ (p[j + 1] - p[j]), tar - bone) @ rot
        else:
            rot = hock if j == 2 else toe
        tra = T(*bone) @ rot @ scale(S) @ T(*(-rest[n + j, :3, 3]))
        if j == 0:
            m[n + 10] = tra @ rest[n + 10]
        if j == 3:
            m[n + 3 : n + 10] = tra @ rest[n + 3 : n + 10]
        else:
            m[n + j] = tra @ rest[n + j]
