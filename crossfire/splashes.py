"""World-space shallow-water impacts. All distances in meters and times in seconds.

splash(t, events) takes a list of (impact time, X, Z, strength). Y=0 is water.
Output rows: xyz, instantaneous velocity xyz, half-width, shutter time, RGBA.
Negative shutter denotes soft mist or foam. The simulation has no frame state.
"""

from functools import lru_cache
import numpy as np

_G = 9.81
_EMPTY = np.empty((0, 12), dtype=np.float32)
_TAU = 2 * np.pi


def _travel(age, drag):
    # Linear resistance in XZ with ballistic vertical motion.
    return -np.expm1(-drag * age) / drag


def _smooth(x):
    v = np.clip(x, 0.0, 1.0)
    return (3.0 - 2.0 * v) * v * v


@lru_cache(maxsize=32)
def _strike(when, amplitude):
    seed = int(round(when * 1000003.0)) & 0xFFFFFFFF
    rng = np.random.default_rng(0x51EC7A + seed)
    u, gauss = rng.uniform, rng.normal
    a = np.clip(amplitude, 0.04, 1.65)
    scale = a**1.27
    speed = scale**0.5
    density = min(1.09, a**1.40)
    samples = lambda n: max(1, round(n * density))
    parts = []

    def emit(
        delay,
        x,
        y,
        z,
        vx,
        vy,
        vz,
        drag,
        gravity,
        lifetime,
        radius,
        shutter,
        rgb,
        alpha,
        growth,
        fade,
    ):
        # Static data layout internal to the simulation only.
        parts.append(
            np.stack(
                np.broadcast_arrays(
                    delay,
                    x,
                    y,
                    z,
                    vx,
                    vy,
                    vz,
                    drag,
                    gravity,
                    lifetime,
                    radius,
                    shutter,
                    *rgb,
                    alpha,
                    growth,
                    fade,
                ),
                axis=1,
            ).astype("f")
        )

    # Broken crowns of water kicked up around the toes. The first fan goes
    # forward, a second narrower one comes from the heel behind the foot.
    m = 32
    angle = np.arange(m) * _TAU / m + u(-0.08, 0.08, m)
    side = np.abs(np.sin(angle))
    front = np.cos(angle)
    offset = u(-0.4, 0.4)
    profile = (
        0.70
        + 0.22 * side
        + 0.18 * np.sin(3 * angle + offset * 5)
        + 0.11 * np.cos(5 * angle + offset * 8)
        + u(-0.18, 0.18, m)
    )
    profile = np.clip(profile, 0.40, 1.19)
    vxbase = u(2.1, 4.1, m) * (0.85 + 0.35 * side)
    sweep = (0.35 + 0.07 * np.sin(when * 2.3)) * np.sin(when * 18.7 + offset)
    vybase = u(3.4, 4.9, m) * profile
    # A few clearly defined high crests, neighboring spray falls away.
    for i in [rng.integers(3, 10), rng.integers(21, 28)]:
        vybase[i : i + 2] = u(4.0, 5.2, 2)
    delay0 = (0.020 * (1 - front) + u(0, 0.038, m)) * speed
    width = u(0.018, 0.13, m)
    weight = (0.15 + side**1.4) * profile * u(0.6, 1.4, m)
    weight /= weight.sum()

    def seeds(n):
        j = rng.choice(m, n, p=weight)
        theta = angle[j] + gauss(0, width[j], n)
        return j, theta

    # A line of very soft aerated water runs up the densest sheets; the
    # fine spray that springs from it is simulated as individual drops.
    for kind, count in [
        ("wash", 410),
        ("mist", 145),
        ("foam", 1460),
        ("sheet", 1800),
        ("jet", 3550),
        ("spray", 1320),
    ]:
        n = samples(count)
        j, phi = seeds(n)
        f = u(0, 1, n)
        burst = np.maximum(0.001, delay0[j] + gauss(0, 0.012, n) * speed)
        x = (0.216 * np.sin(phi) + gauss(0, 0.047, n)) * scale
        z = (0.311 * np.cos(phi) + gauss(0, 0.058, n)) * scale
        y = np.zeros(n)
        g = _G
        life = None
        drag = u(0.48, 1.15, n)
        fade = 0.23
        growth = 0
        shutter = u(0.004, 0.013, n)
        light = u(0.38, 0.90, n)
        h = vxbase[j] * (0.46 + 0.66 * f) * (1 + 0.5 * sweep * np.sin(phi))
        v = vybase[j] * (0.43 + 0.64 * f)
        recirc = gauss(0, 0.12, n)
        bias = 0.15
        if kind == "wash":
            # Dense white root thins as the jet rises.
            burst += speed * u(0, 0.125, n)
            h *= u(0.53, 1.0, n)
            v *= u(0.25, 0.69, n)
            radius = u(0.034, 0.108, n)
            alpha = u(0.10, 0.32, n)
            light = u(0.52, 0.91, n)
            shutter = -1.0
            growth = 0.7
            fade = 0.75
        elif kind == "mist":
            burst += speed * u(0.025, 0.23, n)
            phi += gauss(0, 0.21, n)
            h = u(0.18, 0.87, n) * vxbase[j]
            v = vybase[j] * u(0.23, 0.53, n)
            g = u(1.1, 3.8, n)
            life = u(0.29, 0.76, n) * speed
            drag = u(1.4, 2.9, n)
            radius = u(0.055, 0.158, n)
            alpha = u(0.021, 0.084, n)
            light = u(0.58, 0.93, n)
            shutter = -1.0
            growth = 1.18
            fade = 0.88
        elif kind == "foam":
            # Broken flecks at the waterline convect outward and decay
            # after the last droplets have fallen.
            burst += speed * u(0, 0.162, n)
            phi += gauss(0, 0.25, n)
            h = vxbase[j] * u(0.36, 1.46, n)
            v = 0.0
            g = 0.0
            y = u(0.005, 0.023, n) * speed
            life = u(0.44, 1.55, n) * speed
            drag = u(2.4, 4.7, n)
            radius = u(0.003, 0.022, n)
            alpha = u(0.18, 0.64, n)
            light = u(0.35, 1.03, n)
            growth = -0.35
            shutter = u(0.001, 0.006, n)
            fade = 0.71
        elif kind == "sheet":
            burst += speed * u(0.005, 0.087, n)
            h *= u(0.65, 1.08, n)
            v *= u(0.23, 0.78, n)
            phi += gauss(0, 0.057, n)
            radius = u(0.008, 0.036, n)
            alpha = u(0.14, 0.59, n)
            light = u(0.31, 0.96, n)
            growth = -0.46
            fade = 0.6
        elif kind == "jet":
            # Correlated velocities form ribbons with broken edges rather
            # than a uniformly scattered cloud of confetti.
            burst += speed * u(0, 0.049, n)
            h *= gauss(1, 0.078, n)
            v *= gauss(1, 0.079, n)
            radius = np.clip(rng.lognormal(-4.70, 0.50, n), 0.003, 0.026)
            light = u(0.42, 1.21, n)
            alpha = u(0.33, 0.97, n)
            growth = -0.31
        else:
            burst += speed * u(0, 0.09, n)
            h = vxbase[j] * u(0.53, 1.61, n)
            v = vybase[j] * u(0.61, 1.24, n)
            phi += gauss(0, 0.22, n)
            recirc = gauss(0, 0.32, n)
            drag = u(0.91, 1.78, n)
            radius = u(0.003, 0.009, n)
            light = u(0.65, 1.38, n)
            alpha = u(0.44, 1, n)
            shutter = u(0.003, 0.010, n)
            growth = -0.13
        vx = (np.sin(phi) * h - 0.37 + recirc + sweep) * speed
        vz = (np.cos(phi) * h + 0.56 + gauss(0, bias, n)) * speed
        vy = v * (speed * 0.91)
        if life is None:
            life = 2 * vy / g
        elif kind == "mist":
            life = np.minimum(life, 2 * vy / g)
        radius *= 0.79 * scale**0.72
        # Warm sun sparkle on right-facing tips mixed with cooler skylight.
        warmth = np.clip(0.47 + 0.17 * np.sin(phi) + gauss(0, 0.34, n), 0, 1)
        rgb = (
            light * (0.90 + 0.15 * warmth),
            light * 0.995,
            light * (1.068 - 0.20 * warmth),
        )
        emit(
            burst,
            x,
            y,
            z,
            vx,
            vy,
            vz,
            drag,
            g,
            life,
            radius,
            shutter,
            rgb,
            alpha,
            growth,
            fade,
        )
        if kind == "jet":
            # Secondary crowns start exactly where the larger drops land.
            p = np.flatnonzero(radius > 0.011 * scale**0.72)
            i = np.repeat(rng.choice(p if p.size else n, samples(335)), 6)
            delay = burst[i] + life[i]
            travel = _travel(life[i], drag[i])
            x2, z2 = x[i] + vx[i] * travel, z[i] + vz[i] * travel
            v2 = np.minimum(1.59 * speed, vy[i] * u(0.09, 0.41, len(i)))
            h2 = u(0.11, 1.0, len(i)) * speed
            phi2 = u(0, _TAU, len(i))
            lum = u(0.57, 1.21, len(i))
            emit(
                delay,
                x2,
                0,
                z2,
                0.14 * vx[i] + h2 * np.sin(phi2),
                v2,
                0.14 * vz[i] + h2 * np.cos(phi2),
                1.3,
                _G,
                2 * v2 / _G,
                u(0.002, 0.010, len(i)) * scale**0.73,
                u(0.001, 0.005, len(i)),
                (lum, lum, 0.948 * lum),
                u(0.22, 0.77, len(i)),
                -0.37,
                0.5,
            )
    data = np.ascontiguousarray(np.concatenate(parts, axis=0))
    return data, float(np.max(data[:, 0] + data[:, 9]))


def splash(t, events):
    """Return a contiguous float32 particle buffer for the requested instant."""
    # Evaluate simultaneous strikes in one batch, maintaining their original
    # event order for alpha blending and per-strike precision for the origins.
    chunks, ages, xs, zs = [], [], [], []
    for when, x, z, strength in events:
        age = t - when
        if not (0.0 < age < 3.1) or strength <= 0:
            continue
        data, end = _strike(float(when), float(strength))
        if age >= end:
            continue
        elapsed = age - data[:, 0]
        ok = (elapsed > 0) & (elapsed < data[:, 9])
        if not ok.any():
            continue
        live = data[ok]
        chunks.append(live)
        ages.append(elapsed[ok])
        xs.append(x + live[:, 1])
        zs.append(z + live[:, 3])
    if not chunks:
        return _EMPTY
    if len(chunks) == 1:
        data, a, x, z = chunks[0], ages[0], xs[0], zs[0]
    else:
        data, a, x, z = map(np.concatenate, (chunks, ages, xs, zs))
    (
        delay,
        x0,
        y0,
        z0,
        vx,
        vy,
        vz,
        drag,
        g,
        life,
        r,
        shutter,
        R,
        G,
        B,
        alpha,
        growth,
        fade,
    ) = data.T
    travel = _travel(a, drag)
    fraction = a / life
    air = 1.0 - travel * drag
    result = np.empty((len(a), 12), dtype=np.float32)
    result[:, 0] = x + vx * travel
    result[:, 1] = np.maximum(0.0, y0 + a * (vy - 0.5 * g * a))
    result[:, 2] = z + vz * travel
    result[:, 3] = vx * air
    result[:, 4] = vy - g * a
    result[:, 5] = vz * air
    result[:, 6] = r * (1.0 + fraction * growth)
    result[:, 7] = shutter
    # The high points of the spray catch the light in quick glints.
    shimmer = (
        0.91
        + 0.07 * np.sin(x0 * 57.0 + a * 22.0 + z0 * 31.0)
        + 0.09 * np.sin(z0 * 44.0 - a * 39.0)
    )
    result[:, 8] = np.minimum(1.4, R * shimmer)
    result[:, 9] = np.minimum(1.4, G * shimmer)
    result[:, 10] = np.minimum(1.4, B * shimmer)
    result[:, 11] = (
        alpha
        * _smooth(a / np.where(shutter < 0, 0.063, 0.018))
        * _smooth((1.0 - fraction) / fade)
    )
    return result
