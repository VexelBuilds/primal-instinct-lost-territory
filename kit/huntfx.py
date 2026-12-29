"""Offline foley for Primal Instinct Hunt. Run from the game directory with Python 3,
NumPy, SciPy, and imageio-ffmpeg installed. Writes stereo Vorbis cues into ./audio.
Uses the game's original procedural voice and footfall models, with new search behavior,
quarry reflections, dry-ground contact layers and staged structural failures.
"""

import subprocess
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from scipy import signal as s
from scipy.interpolate import PchipInterpolator

S = 48000
twopi = 2 * np.pi
rng = np.random.default_rng(1314)
r = rng.uniform
T = lambda d: np.arange(round(d * S)) / S


def n(x):
    return x / np.sqrt(np.mean(x * x) + 1e-17)


def lp(x, f, d=2):
    return s.sosfilt(s.butter(d, f, fs=S, output="sos"), x)


def hp(x, f, d=2):
    return s.sosfilt(s.butter(d, f, fs=S, btype="highpass", output="sos"), x)


def b(x, f, g, d=2):
    return n(lp(hp(x, f, d), g, d))


def w(v):
    return rng.normal(size=len(v))


def wind(v, f, g, d=2):
    return b(w(v), f, g, d)


def drift(v, h):
    k = np.arange(-3, np.ceil(v[-1] * h) + 4)
    return PchipInterpolator(k / h, w(k))(v)


def osc(f):
    return np.sin(twopi * np.cumsum(f) / S)


def bump(v, a, d):
    return -np.expm1(-v / a) * np.exp(-v / d)


def e(v, p):
    return PchipInterpolator(np.linspace(0, v[-1], len(p)), p)(v)


def res(x, hz, q):
    return n(s.lfilter(*s.iirpeak(hz, q, fs=S), x))


def resmv(x, hz, q, warp):
    # variable resonances from time remapping
    k = np.cumsum(warp)
    u = np.arange(len(x) * 2)
    a = np.interp(u, k, x, left=0.0, right=0.0)
    return n(np.interp(k, u, res(a, hz, q)))


tracks = []


def add(pos, x, amp, pan=0.0, send=0.2):
    tracks.append((pos, x * amp, pan, send))


def vocal(at, length, gain, f0, op, amp, edge, pan, shriek=0.0):
    v = T(length)
    shape = e(v, op)
    amp = e(v, amp) * np.clip(v / 0.025, 0, 1) * np.minimum(1, (v[-1] - v) / 0.05)
    f = e(v, f0)

    # bifurcations, creaky crests, irregular valves
    def fold(pitch, rg):
        speed = np.clip(
            1
            + rg
            * (
                0.23 * drift(v, 22)
                + 0.20 * drift(v, 85)
                + 0.28 * drift(v, 265)
                + 0.12 * drift(v, 450)
            ),
            0.13,
            3,
        )
        a = np.cumsum(pitch * speed / S)
        cycle = a % 1
        peak = np.exp(-(((cycle - 0.44) / 0.057) ** 2)) * 0.96 + 0.7 * np.exp(
            -(((cycle - 0.315) / 0.17) ** 2)
        )
        return n(
            hp(peak * (1 + 0.35 * np.sin(a * np.pi - 0.36) + 0.18 * drift(v, 82)), 20)
        )

    q = fold(f * 0.87, 0.74)
    rr = fold(f * 0.47, 1.11)
    glott = fold(f * 1.7, 0.85)
    pressure = np.maximum(0.15, 1 + 0.19 * drift(v, 45) + 0.13 * drift(v, 11))
    fric = (
        wind(v, 80, 4200, 1)
        * 1.8
        * np.maximum(0.16, 1 + 0.42 * q + 0.32 * rr)
        * pressure
    )
    src = np.tanh((q + 0.5 * rr + 0.39 * glott) * 0.82) + fric * 0.84
    warp = (0.56 + 0.72 * shape) * (1 + 0.037 * drift(v, 20) + 0.024 * drift(v, 45))
    chest = res(src, 83, 1.3)
    voice = (
        0.89 * resmv(src, 281, 3.65, warp)
        + 1.02 * resmv(src, 480, 6.2, warp)
        + 0.67 * resmv(src, 820, 6.5, warp)
        + 0.29 * resmv(src, 1030, 6, warp)
    )
    throat = (
        0.48 * resmv(src, 1580, 3.8, warp)
        + 0.26 * resmv(src, 2250, 4.65, warp)
        + 0.18 * res(fric, 3100, 2.2)
        + 0.16 * res(fric, 5000, 1.7)
    )
    # higher mammal cry, bends in and out of the noise and knocks against the fundamental
    trace = osc(
        (f * 1.92 + 45 + 30 * shape)
        * np.maximum(0.45, 1 + 0.031 * drift(v, 21) + 0.044 * drift(v, 128) + 0.092 * q)
    )
    horn = hp(np.tanh((trace + 0.24) * 2.3) * (0.85 + 0.15 * rr + 0.12 * glott), 120)
    hng = resmv(horn, 538, 5.1, warp) + 0.54 * resmv(horn, 958, 4, warp) + 1.45 * horn
    body = 1.04 * chest + 1.05 * resmv(src, 136, 2.0, warp) + rr * 0.25
    # Open throat horn breaks up over deep croak at peak strain.
    trumpet = shriek**0.76
    pitch = 20 + 1.83 * f + 22 * shape + 31 * shape**3
    vibration = np.cumsum(2 * np.pi * e(v, [7.7, 13.3, 5.6, 9.8, 8.1]) / S)
    pitch *= np.clip(
        1
        + 0.039 * drift(v, 13)
        + 0.031 * drift(v, 53)
        + 0.033 * drift(v, 135)
        + 0.033 * np.sin(vibration)
        + 0.021 * rr
        + 0.03 * glott,
        0.53,
        1.62,
    )
    gliss = twopi * np.cumsum(pitch) / S
    cry = n(
        hp(
            np.tanh(
                2.3 * np.sin(gliss)
                + 0.48
                + 0.19 * q
                + 0.16 * rr
                + 0.1 * wind(v, 690, 3100)
            ),
            120,
        )
    )
    pressure2 = np.clip(0.85 + 0.33 * drift(v, 11) + 0.14 * drift(v, 53), 0.3, 1.5)
    squeak = pressure2 * cry
    vowel = (
        resmv(cry, 680, 6, warp) * 0.75
        + resmv(squeak, 885, 3.7, warp) * 0.54
        + resmv(squeak, 1215, 5.3, warp) * 0.33
    )
    bellow = (0.62 * cry + 0.88 * vowel) * pressure2 * trumpet * shape**1.78
    x = (
        voice
        + 0.99 * body
        + edge * throat * (0.63 + 0.43 * shape)
        + shriek * hng * shape**1.36 * 0.65
    )
    x += 1.64 * bellow
    x = np.tanh(0.38 * x * pressure) + 0.13 * x
    cut = hp(x, 815)
    x += cut * (0.19 + 0.16 * shriek)
    x += resmv(fric, 1002, 6.4, warp) * 0.14 * shape
    x += 0.15 * resmv(fric, 1640, 5.7, warp) * shape**1.4
    squeal = osc(
        (f * 2.85 + 65 * shape + 125 * shape**2)
        * np.maximum(
            0.27,
            1 + 0.035 * drift(v, 36) + 0.077 * drift(v, 191) + 0.045 * q + 0.07 * rr,
        )
    )
    tongue = hp(np.tanh(1.27 * squeal * (1 + 0.34 * q) + 0.31), 170)
    bleat = resmv(tongue, 1170, 6.0, warp) * 0.34 + 0.73 * tongue
    x += shriek * 0.58 * bleat * shape**2
    y = hp(x, 37)
    y = n(y) * amp * (0.93 + 0.12 * drift(v, 10))
    add(at, y, gain, pan, 0.42)
    # low irregular reverberation under throat
    add(at + 0.02, n(lp(rr, 80)) * amp, gain * 0.46, pan, 0.34)


def grit(d, rate, hi, lo=56):
    v = T(d)
    h = w(v)
    impulses = (r(0, 1, len(v)) < rate / S) * h
    return b(impulses, lo, hi)


def drops(d, num, fr0, fr1, bri=0.2, rate=1):
    v = T(d)
    x = v * 0
    for i in range(num):
        pos = int(r(0, len(v) - 2))
        freq = r(fr0, fr1)
        decay = r(4, 12) / freq * rate
        u = T(min(decay * 5, 0.075))[: len(v) - pos]
        x[pos : pos + len(u)] += (
            r(0.09, 1.2) ** 2
            * bump(u, 0.00033, decay)
            * (
                osc(freq * (1 + r(0.05, 0.4) * (1 - np.exp(-u / 0.004))))
                + 0.87 * bri * w(u)
            )
        )
    return n(x)


def foot(tm, g, p, distance):
    v = T(1.86)
    a = r(0.87, 1.075)
    lo = wind(v, 34, 91)
    bnd = wind(v, 80, 168)
    layer = osc(
        a
        * (38 + 52 * np.exp(-v / 0.071) + 87 * np.exp(-v / 0.022) + 2.7 * drift(v, 14))
    )
    bass = (1.4 * layer + 0.6 * lo) * bump(v, 0.009, 0.183) + (
        0.45 * lo + 0.11 * bnd
    ) * bump(v, 0.081, 0.29)
    boom = 1.28 * wind(v, 59, 171) * bump(v, 0.004, 0.089) + 1.41 * wind(
        v, 134, 412
    ) * bump(v, 0.0015, 0.041)
    toe = wind(v, 730, 2380) * bump(v, 0.0015, 0.03) + wind(v, 305, 1210) * bump(
        v, 0.013, 0.057
    )
    add(
        tm,
        bass * 0.98 + 0.56 * boom + (0.41 - distance * 0.28) * toe,
        g * 0.75,
        p * 0.34,
        0.33,
    )
    v = T(0.38)
    add(
        tm + 0.041,
        (wind(v, 72, 288) + wind(v, 421, 2021) * 0.68) * bump(v, 0.012, 0.048),
        g * 0.29,
        p,
        0.19,
    )
    # follow-through scuff from the weight transfer
    add(
        tm + 0.111,
        (wind(v, 135, 655) + wind(v, 708, 1770) * 0.42)
        * e(v, [0, 0.21, 0.54, 0.87, 0.31, 0.12, 0]),
        g * 0.123,
        -p,
        0.28,
    )


def crack(at, p, g, freq, dec):
    v = T(0.375)
    # irregular wood failure
    transient = hp(w(v), 300) * bump(v, 0.0006, 0.011) + 0.96 * wind(
        v, 730, 3900
    ) * bump(v, 0.0016, 0.021)
    wood = wind(v, 197, 746) * bump(v, 0.00045, 0.034)
    body = 0
    for ratio, amp in [(1, 0.9), (1.62, 0.49), (2.78, 0.46), (4.93, 0.31), (7.4, 0.19)]:
        body += (
            amp
            * osc(freq * ratio * (1 + 0.022 * drift(v, 150)))
            * bump(v, 0.0012, dec * r(0.45, 1.17))
        )
    add(at, transient * 0.61 + 0.72 * wood + body, g, p, 0.37)


def quarry_ir():
    """Stereo reflections returned from the two irregular quarry faces."""
    ir = []
    for j in range(2):
        v = T(2.66)
        decay = (
            0.86 * wind(v, 165, 3700)
            + 0.48 * wind(v, 50, 485)
            + 0.30 * wind(v, 400, 7000)
        )
        decay *= np.exp(-v * 3.12) * np.clip((v - 0.053) * 12, 0, 1)
        decay *= 0.83 / np.linalg.norm(decay)
        for at, boost in [
            (0.031, 0.26),
            (0.076, 0.23),
            (0.118, 0.32),
            (0.214, 0.20),
            (0.297, 0.21),
            (0.422, 0.19),
            (0.534, 0.14),
            (0.683, 0.12),
            (0.778, 0.07),
        ]:
            decay[round((at + r(-0.011, 0.011)) * S)] += boost
        ir.append(decay)
    return ir


IR = quarry_ir()


def render(name, d, db, peak=-4.0):
    """Pan into a compact direct image so the game can locate the animal.
    Wider independent early reflections, then a diffuse tail."""
    samples = round(S * d)
    out = np.zeros((samples, 2))
    send = np.zeros(samples)
    for pos, signal, pan, room in tracks:
        start = round(S * pos)
        n = min(len(signal), samples - start)
        if n < 1:
            continue
        j = slice(start, start + n)
        out[j, 0] += signal[:n] * np.sqrt(1 - pan)
        out[j, 1] += signal[:n] * np.sqrt(1 + pan)
        send[j] += room * signal[:n]
    tracks.clear()
    wet = lp(hp(send, 58), 3800)
    for ch in range(2):
        out[:, ch] += s.fftconvolve(wet, IR[ch])[:samples]
        out[:, ch] = hp(lp(out[:, ch], 16300), 28)
    out[:38] *= np.linspace(0.0, 1.0, 38)[:, None]
    tail = int(min(0.14, d * 0.143) * S)
    out[-tail:] *= np.linspace(1.0, 0.0, tail)[:, None]
    # Hold true peaks below the cue budget before encoding. Keep enough headroom for ambience.
    limit = 10 ** (peak / 20)
    gain = 10 ** (db / 20) / np.std(out)
    for i in range(4):
        y = limit * np.tanh(gain * out / limit)
        gain *= 10 ** (db / 20) / np.std(y)
    ramp = np.minimum(1, np.maximum(0, (d - T(d)) * 35))
    y *= ramp[:, None]
    print(
        f"{name:<9} {d:4.2f}s peak {20 * np.log10(np.max(abs(y))):5.2f} dB  RMS {20 * np.log10(np.std(y)):5.2f}"
    )
    cmd = [
        imageio_ffmpeg.get_ffmpeg_exe(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "f32le",
        "-ar",
        str(S),
        "-ac",
        "2",
        "-i",
        "-",
        "-c:a",
        "libvorbis",
        "-q:a",
        "6",
        str(Path("audio") / (name + ".ogg")),
    ]
    subprocess.run(cmd, input=y.astype("<f4").tobytes(), check=True)


def nose(at, d, g, inhale=True):
    """The nostril opening accelerates the air, fluttering over damp folds."""
    v = T(d)
    if inhale:
        env = e(v, [0, 0.21, 0.74, 0.88, 0.79, 0.99, 0.87, 0.22, 0.018, 0])
        tract = e(v, [0.68, 0.82, 0.84, 1.07, 1.18, 0.73])
    else:
        env = e(v, [0, 0.93, 1, 0.74, 0.63, 0.37, 0.24, 0.18, 0.07, 0])
        tract = e(v, [1.22, 1.0, 0.98, 0.74, 0.62, 0.69])
    flex = tract * (1 + 0.038 * drift(v, 13) + 0.015 * drift(v, 44))
    pressure = np.clip(1 + 0.15 * drift(v, 36) + 0.23 * drift(v, 10), 0.28, 1.9)
    fold = osc(e(v, [30, 43, 53, 26, 22]) * (1 + 0.22 * drift(v, 81)))
    air = wind(v, 160, 7200, 1) * pressure * (1 + 0.31 * fold)
    breath = (
        0.51 * wind(v, 95, 870) + 0.3 * wind(v, 1130, 3800) + 0.14 * wind(v, 2680, 8190)
    )
    hiss = (
        0.40 * resmv(air, 566, 3.82, flex)
        + 0.53 * resmv(air, 1190, 5.36, flex)
        + 0.22 * resmv(air, 2390, 3.0, flex)
    )
    flutter = grit(d, 830, 5900, 210) * np.maximum(0, 0.23 + 0.53 * fold) * pressure
    add(at, (breath + hiss + 0.36 * flutter) * env, g, 0.014, 0.31)
    for i in range(2):
        beads = drops(d, round(d * r(27, 56)), 670, 2710, 0.64, 1.32)
        add(at + 0.002 * i, beads * env**2, g * 0.112, -0.13 + i * 0.26, 0.15)


def voices():
    # A longer intake when the snout lowers. Irregular throat pressure follows inhalation.
    nose(0.052, 0.69, 0.053)
    vocal(
        0.08,
        0.938,
        0.037,
        [19, 28, 27, 36, 32, 27, 23, 16],
        [0.11, 0.19, 0.21, 0.10, 0.13, 0.06],
        [0, 0.38, 0.49, 0.68, 0.57, 0.81, 0.63, 0.21, 0],
        0.58,
        -0.04,
        0.09,
    )
    nose(0.663, 0.292, 0.014, False)
    render("scent1", 1.36, -27.4, -9.0)
    # Short double intake, then a chest rattle.
    nose(0.017, 0.31, 0.047)
    nose(0.321, 0.44, 0.05)
    vocal(
        0.19,
        0.93,
        0.032,
        [26, 23, 35, 27, 29, 23, 17, 24],
        [0.06, 0.21, 0.11, 0.16, 0.21, 0.06],
        [0, 0.27, 0.61, 0.57, 0.32, 0.8, 0.96, 0.42, 0.15, 0],
        0.63,
        0.03,
        0.11,
    )
    nose(0.75, 0.28, 0.018, False)
    render("scent2", 1.39, -27.9, -9.0)
    # Sharper, expelling alert pulse followed by a dying valve flutter.
    vocal(
        0.005,
        0.55,
        0.065,
        [24, 46, 53, 38, 31, 29, 26, 21],
        [0.11, 0.42, 0.31, 0.22, 0.15, 0.08],
        [0, 0.81, 0.93, 0.79, 0.71, 0.53, 0.18, 0.07, 0],
        0.89,
        0.0,
        0.23,
    )
    nose(0.009, 0.48, 0.055, False)
    v = T(0.56)
    add(0.031, wind(v, 49, 109) * bump(v, 0.015, 0.115), 0.062, 0, 0.27)
    render("huff", 0.925, -24.0, -7.0)


def duff(at, level, pan):
    # Low granular compression of mud and a softer trailing shoe of grit.
    v = T(0.45)
    air = (
        0.51 * wind(v, 115, 522)
        + 0.31 * wind(v, 732, 2340)
        + 0.14 * wind(v, 2120, 9600)
    )
    x = air * np.maximum(0, 1 + 0.4 * drift(v, 81) + 0.17 * drift(v, 17)) + 0.12 * grit(
        0.45, 985, 7280, 393
    )
    add(at, x * bump(v, 0.004, 0.073), level, pan, 0.18)
    add(
        at + 0.05,
        grit(0.45, 733, 3801, 230) * bump(v, 0.021, 0.089),
        level * 0.22,
        -pan,
        0.14,
    )


def footsteps():
    for name, amp, db, secs in [
        ("stomp", 0.197, -22.95, 1.5),
        ("trample", 0.222, -21.24, 1.3),
    ]:
        for i in range(3):
            foot(0.0, amp, 0.0, 0.13)
            duff(0.017, 0.088, 0.14)
            duff(0.086 + 0.018 * i, 0.077, -0.17)
            render(name + str(i + 1), secs, db, -5.25)


def leaves(at, d, g, pan):
    v = T(d)
    windup = e(v, [0, 0.39, 0.86, 1, 0.53, 0.71, 0.34, 0.25, 0.16, 0.04, 0])
    texture = (
        0.41 * wind(v, 391, 2040)
        + 0.43 * wind(v, 1980, 7216)
        + 0.24 * grit(d, 2400, 8970, 1487)
    )
    x = (
        texture
        * windup
        * np.maximum(0, 1.0 + 0.42 * drift(v, 106) + 0.29 * drift(v, 25))
    )
    add(at, x, g, pan, 0.2)


def twigs(at, d, g, pan, number):
    for i in range(number):
        local = d * r(0, 1) ** 1.8
        hz = r(431, 1820)
        v = T(0.084)
        grain = (
            wind(v, 653, 10121) * 0.72
            + wind(v, 275, 2000) * 0.48
            + res(w(v), hz, 6) * 0.6
        )
        cracks = grain * bump(v, 0.00021, r(0.002, 0.008))
        add(
            at + local,
            cracks,
            r(0.33, 1.2) * g * np.exp(-2.1 * local / d),
            pan + r(-0.18, 0.18),
            0.25,
        )


def branches():
    for i in range(2):
        leaves(0, 0.42, 0.028, -0.37)
        leaves(0.076 + 0.08 * i, 0.51, 0.025, 0.41)
        crack(0.012, 0.08, 0.047, r(450, 680), 0.031)
        crack(0.048 + 0.072 * i, -0.27, 0.054, r(263, 457), 0.038)
        crack(r(0.063, 0.121) + 0.11 * i, 0.22, 0.042, r(674, 802), 0.027)
        twigs(0.026 + 0.041 * i, 0.38, 0.035, -0.25, 16)
        twigs(0.118, 0.38, 0.032, 0.21, 11)
        render("branch" + str(i + 1), 0.81, -29.3, -9.6)


def hit(at, p, g, length, speed=1.0):
    # The main impact is felt through the soil, distinct from the upper material.
    v = T(length * 4)
    hz = (35 + 154 * np.exp(-v / 0.021) + 37 * np.exp(-v / 0.094)) * speed + 2 * drift(
        v, 19
    )
    mass = 0.88 * osc(hz) + 0.47 * wind(v, 36, 109) + 0.31 * wind(v, 95, 228)
    add(at, mass * bump(v, 0.004, length), g, p, 0.4)
    slap = wind(v, 111, 561) + 0.55 * wind(v, 422, 2217) + 0.32 * wind(v, 1505, 7820)
    add(at, slap * bump(v, 0.0014, 0.044), g * 0.66, p, 0.35)
    add(at, wind(v, 32, 87) * bump(v, 0.038, length * 1.35), g * 0.41, p, 0.42)


def lumber():
    hit(0.003, 0, 0.20, 0.21, 1.16)
    crack(0.001, -0.06, 0.2, 164, 0.088)
    crack(0.026, 0.08, 0.128, 242, 0.097)
    crack(0.094, -0.19, 0.071, 325, 0.086)
    crack(0.146, 0.26, 0.058, 287, 0.070)
    for i in range(32):
        at = 0.027 + r(0, 1) ** 1.65 * 1.22
        g = r(0.038, 0.087) * np.exp(-at * 1.32)
        crack(at, r(-0.73, 0.73), g, r(148, 822), r(0.031, 0.087))
    twigs(0.019, 0.47, 0.066, 0.35, 51)
    twigs(0.173, 0.59, 0.053, -0.42, 48)
    # Long planks land after the sharper impact. Patchy sawdust and grit scatter.
    for at, pan in [
        (0.41, -0.61),
        (0.58, 0.26),
        (0.67, -0.41),
        (0.81, 0.55),
        (0.99, 0.2),
        (1.29, 0.55),
    ]:
        crack(at, pan, 0.090 * np.exp(-at * 0.77), r(141, 304), 0.087)
        duff(at, 0.07 * np.exp(-at * 1.08), pan)
    for sign in [-1, 1]:
        v = T(1.4)
        add(
            0.017,
            grit(1.4, 826, 9120, 387) * bump(v, 0.015, 0.28),
            0.052,
            sign * 0.54,
            0.29,
        )
    render("splinter", 1.86, -19.65, -3.65)


def girder(at, hz, d, amp, p, stress=0.18):
    """Thin corrugations flex quickly. Large beams have slower, coupled modes."""
    v = T(min(1.18, d * 4))
    detune = np.maximum(
        0.65,
        1.0
        + stress
        * (
            0.031 * drift(v, 32)
            + 0.103 * np.exp(-v / 0.141)
            - 0.055 * np.minimum(v / 0.51, 1)
        ),
    )
    modes = [
        (1.0, 1.17),
        (1.63, 0.64),
        (2.11, 0.51),
        (3.71, 0.5),
        (4.67, 0.33),
        (6.72, 0.42),
        (9.86, 0.29),
        (13.54, 0.19),
    ]
    z = 0.0
    for i, (ratio, amount) in enumerate(modes):
        f = ratio * hz * r(0.966, 1.059)
        if f > 15200:
            break
        z += (
            amount
            * osc(f * detune)
            * bump(v, 0.00064, d * r(0.66, 1.21) / (1.0 + ratio * 0.055))
        )
    scrape = (wind(v, 270, 2680) + 0.41 * wind(v, 1590, 10510)) * bump(
        v, 0.00057, d * 0.24
    )
    add(at, 0.77 * z + 0.82 * scrape, amp, p, 0.39)


def stress(at, d, g, pan, shrill=1.0):
    # Yielding metal scrapes through several contracting, rough resonant modes.
    v = T(d)
    wander = e(v, [0.81, 1.06, 0.96, 1.17, 0.85, 0.71]) + 0.033 * drift(v, 36)
    amp = e(v, [0, 0.25, 0.68, 0.57, 0.81, 1.0, 0.56, 0.93, 0.33, 0.17, 0])
    rub = wind(v, 324, 2850) + 0.55 * grit(d, 1974, 7110, 240)
    rough = np.maximum(0.0, 1 + 0.39 * drift(v, 87) + 0.32 * drift(v, 28))
    motion = 0
    for f, q, gain in [
        (167, 5.7, 0.64),
        (364, 7.4, 0.54),
        (602, 8.8, 0.4),
        (897, 14, 0.34),
        (1371, 17, 0.35),
        (1985, 23, 0.24),
        (2781, 24, 0.16),
    ]:
        motion += resmv(rub, f * shrill, q, wander) * gain
    add(at, amp * np.tanh(rough * (motion + 0.17 * rub) * 0.96), g, pan, 0.41)


def bolts(at, d, g, count, pan):
    # Fasteners and sheet fragments chatter in decreasing rebounds.
    for i in range(count):
        pos = r(0.0, d)
        hz = r(322, 1641)
        level = g * r(0.18, 1.0) * np.exp(-pos / d)
        direction = pan + r(-0.2, 0.2)
        for k in range(2):
            girder(
                at + pos + k * r(0.031, 0.097),
                hz,
                r(0.014, 0.062),
                level * (1 - k * 0.5),
                direction,
            )


def steel():
    # First ram, front post groans but holds. A loose fastener hits the deck.
    hit(0.002, 0.0, 0.235, 0.28)
    girder(0.002, 97, 0.31, 0.093, -0.04)
    girder(0.016, 264, 0.251, 0.074, 0.08)
    girder(0.055, 554, 0.136, 0.049, -0.23)
    girder(0.121, 164, 0.22, 0.061, 0.17, 0.81)
    stress(0.028, 0.593, 0.14, 0.11)
    stress(0.204, 0.491, 0.062, -0.16, 0.81)
    bolts(0.046, 0.45, 0.041, 9, -0.29)
    bolts(0.11, 0.68, 0.036, 8, 0.29)
    girder(0.76, 473, 0.09, 0.033, -0.37)
    girder(0.93, 557, 0.073, 0.021, -0.33)
    render("buckle", 1.49, -20.75, -4.0)

    # Second ram, base ruptures and deck rolls off its supports. The stage
    # timings match the deck falling at 0.99–1.15 s and the roof at 1.5 s.
    hit(0.003, 0.0, 0.245, 0.29, 0.91)
    girder(0.005, 105, 0.329, 0.12, -0.08, 0.63)
    girder(0.021, 221, 0.235, 0.064, 0.27)
    girder(0.084, 479, 0.204, 0.052, -0.31)
    crack(0.05, 0.11, 0.069, 265, 0.068)
    stress(0.019, 0.435, 0.135, -0.26, 0.83)
    stress(0.253, 0.734, 0.14, 0.24, 0.71)
    stress(0.425, 0.556, 0.075, 0.06, 1.12)
    bolts(0.014, 0.71, 0.044, 14, -0.43)
    bolts(0.107, 0.91, 0.05, 10, 0.49)
    v = T(0.77)
    add(
        0.324,
        (wind(v, 83, 381) + 0.46 * wind(v, 540, 2120))
        * e(v, [0, 0.14, 0.27, 0.33, 0.55, 0.74, 0.94, 1.0, 0]),
        0.051,
        0.18,
        0.28,
    )
    # First deck strike.
    hit(0.998, -0.13, 0.26, 0.29, 0.87)
    hit(1.116, 0.24, 0.19, 0.161, 1.42)
    for tm, f, pan, g in [
        (0.983, 91, -0.38, 0.12),
        (1.044, 189, 0.25, 0.091),
        (1.105, 591, -0.06, 0.061),
        (1.168, 312, 0.49, 0.055),
        (1.25, 76, -0.12, 0.074),
    ]:
        girder(tm, f, 0.22, g, pan, 0.68)
    stress(0.974, 0.314, 0.082, 0.35, 0.93)
    for i in [-1, 1]:
        bolts(1.011, 0.801, 0.046, 15, 0.52 * i)
        v = T(1.0)
        add(
            1.004,
            grit(1.0, 1496, 9250, 356) * bump(v, 0.029, 0.29),
            0.045,
            i * 0.58,
            0.33,
        )
    # Lighter canopy and mast strike above the rolling frame.
    hit(1.478, 0.16, 0.111, 0.131, 1.53)
    girder(1.45, 317, 0.205, 0.082, -0.33)
    girder(1.519, 584, 0.116, 0.067, 0.23)
    girder(1.61, 221, 0.166, 0.058, 0.21)
    girder(1.811, 763, 0.118, 0.024, -0.46)
    girder(2.001, 445, 0.093, 0.016, -0.26)
    for i in [-1, 1]:
        duff(1.524, 0.111, i * 0.48)
        bolts(1.543, 0.56, 0.022, 8, 0.46 * i)
    render("collapse", 2.42, -17.75, -3.73)


if __name__ == "__main__":
    Path("audio").mkdir(exist_ok=True)
    voices()
    footsteps()
    branches()
    lumber()
    steel()
