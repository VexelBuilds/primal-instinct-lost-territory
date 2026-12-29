"""The same continuous quarry bed drives the visible terrain and collisions."""

import numpy as np
import expansion, island


def smooth(x):
    a = np.clip(x, 0.0, 1.0)
    return a * a * (3 - 2 * a)


def height(x, z, original=False):
    x, z = np.asarray(x), np.asarray(z)
    # Scalloped banks. The basin widens below the waterfall apron.
    width = (
        14.5
        + 3.4 * smooth((-z - 25) / 10)
        + 0.83 * np.sin(0.41 * z + 0.08 * x)
        + 0.46 * np.cos(0.78 * z - 0.34 * x)
    )
    front = 8.9 + 1.1 * np.sin(0.5 * x) + 0.55 * np.sin(0.91 * x - 0.31 * z)
    a = np.abs(x) - width
    b = z - front
    d = np.maximum(a, b) + 1.95 * smooth((a + 4) / 6) * smooth((b + 4) / 6)
    w = (
        np.cos(0.245 * x - 0.16 * z)
        + 0.55 * np.sin(0.49 * z + 0.25 * x)
        + 0.25 * np.sin(0.79 * x + 0.69 * z)
    )
    und = (
        0.048 * np.cos(1.35 * x - 0.87 * z)
        + 0.029 * np.sin(2.36 * z + 0.97 * x)
        + 0.018 * np.sin(3.88 * x - 1.62 * z)
    )
    ridge = (
        1.1 + 0.57 * np.sin(x * 0.165 + z * 0.142) + 0.43 * np.cos(z * 0.34 - x * 0.087)
    )
    bed = (
        -0.19
        + 0.021 * w
        + 0.5 * und
        + smooth((d + 1.24) / 4.5) * (0.73 + 0.085 * w)
        + smooth((d - 1) / 18) * (1.20 + ridge + 0.43 * w)
        + smooth((d - 12) / 21) * 1.46
        + smooth(d / 3.6) * und
    )

    return bed if original else island.blend(x, z, expansion.level(x, z, bed))


def north(x):
    v = min(1.0, max(0.0, (abs(x - 1) - 29.0) / 9.0))
    return -36.0 - 10.0 * v * v * (3 - 2 * v)


# Quarter-metre grid, diagonal interpolation as in the indexed triangle mesh.
N = 449
AXIS = np.arange(N, dtype="f4") * 0.25 - 56
BED = height(AXIS[None, :], AXIS[:, None]).astype("f4")
_GRID = BED.ravel().tolist()


def ground(x, z):
    if abs(x) >= 56 or abs(z) >= 56:
        return island.ground(x, z)
    a = max(0.0, min(N - 1.00001, 4 * x + 224))
    b = max(0.0, min(N - 1.00001, 4 * z + 224))
    i, j = int(a), int(b)
    k = i + j * N
    u, v = a - i, b - j
    if u + v <= 1:
        return _GRID[k] * (1 - u - v) + _GRID[k + 1] * u + _GRID[k + N] * v
    return (
        _GRID[k + N + 1] * (u + v - 1) + _GRID[k + 1] * (1 - v) + _GRID[k + N] * (1 - u)
    )
