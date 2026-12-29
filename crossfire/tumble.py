"""Survivor motion for a jaw catch. All joints are solved in metres.

The chest is the constraint while carried, then follows the ballistic trajectory.
The ball of each hip and the shoulder sockets are carried by the torso, never by
the camera. The landing returns weight first to the pack, then an elbow and boots.
"""

from math import pi, sin, cos, sqrt, acos
import numpy as np
from geometry import T, X, Y, Z, ease, bell, curve, unit, at, turn
from grip import frame as jaws, RELEASE

PIN = np.array([0.0, 1.154, 0.0])
# Along the downstage side the near shoulder folds under, then the boots tuck
# under the hips. Times are relative to the collision, not to the throw.
_rise = curve(
    [
        (0, 0.36),
        (0.047, 0.304),
        (0.147, 0.433),
        (0.268, 0.365),
        (0.43, 0.443),
        (0.53, 0.525),
        (0.663, 0.642),
        (0.756, 0.691),
        (0.932, 0.914),
        (1.05, 1.018),
        (1.22, 1.05),
    ]
)
_sit = curve(
    [
        (0, 1.36),
        (0.06, 1.52),
        (0.175, 0.89),
        (0.27, 1.0),
        (0.46, 0.16),
        (0.665, -0.84),
        (0.775, -0.735),
        (0.97, -0.565),
        (1.12, -0.241),
        (1.22, -0.18),
    ]
)
_bank = curve(
    [
        (0, 0.30),
        (0.065, 0.46),
        (0.165, 0.24),
        (0.31, -0.27),
        (0.445, -0.385),
        (0.70, -0.21),
        (0.99, 0.061),
        (1.22, 0),
    ]
)
_sag = curve(
    [
        (0, 0.31),
        (0.19, 0.40),
        (0.36, 0.63),
        (0.575, 0.55),
        (0.842, 0.24),
        (1.048, 0.36),
        (1.225, 0.20),
        (1.42, 0.61),
        (1.61, 0.45),
        (1.765, 0.57),
        (1.98, 0.26),
        (2.02, 0.15),
    ]
)


def place(M, p):
    return M[:3, :3] @ p + M[:3, 3]


def around(R, pivot):
    return at(R, np.asarray(pivot))


def joint(R, pivot, goal):
    Q = R.copy()
    Q[:3, 3] = goal - R[:3, :3] @ pivot
    return Q


def lerp(a, b, t):
    return a + (b - a) * t


def rotation(a, b, t):
    """Geodesic rotation interpolation with a stable axis at half turns."""
    if t <= 0:
        return a
    if t >= 1:
        return b
    m = a.T @ b
    angle = acos(max(-1.0, min(1.0, (np.trace(m) - 1) * 0.5)))
    if angle < 1.0e-6:
        return a
    if angle > pi - 1.0e-5:
        axis = unit((m + np.eye(3))[np.argmax(m.diagonal())])
        x, y, z = axis
        k = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    else:
        k = (m - m.T) / (2 * sin(angle))
    return a @ (np.eye(3) + k * sin(angle * t) + (k @ k) * (1 - cos(angle * t)))


# Pivot and parent for each joint. Blend in the parent's frame so the neck
# and wrists do not detach even during a 180-degree turn into the grip.
_chain = [
    ("spine", "chest", (0, 1.206, 0)),
    ("hip", "spine", (0, 0.989, 0)),
    ("neck", "chest", (0, 1.43, 0)),
    ("head", "neck", (0, 1.531, -0.014)),
    ("pack", "chest", (0, 1.383, 0.117)),
    ("pony", "head", (0, 1.635, 0.098)),
    ("jaw", "head", (0, 1.59, -0.008)),
]
for _sign, _label in ((1, "R"), (-1, "L")):
    _chain.extend(
        [
            (_label + "thigh", "hip", (0.094 * _sign, 0.93, 0)),
            (_label + "calf", _label + "thigh", (0.094 * _sign, 0.519, 0)),
            (_label + "foot", _label + "calf", (0.094 * _sign, 0.104, 0)),
            (_label + "arm", "chest", (0.183 * _sign, 1.395, 0)),
            (_label + "fore", _label + "arm", (0.243 * _sign, 1.104, 0)),
            (_label + "hand", _label + "fore", (0.276 * _sign, 0.853, 0)),
            (_label + "finger", _label + "hand", (0.296 * _sign, 0.79, -0.002)),
        ]
    )


def transition(a, b, w, center):
    c = {"chest": np.eye(4)}
    c["chest"][:3, :3] = rotation(a["chest"][:3, :3], b["chest"][:3, :3], w)
    c["chest"] = joint(c["chest"], PIN, center)
    for n, p, pos in _chain:
        l = a[p][:3, :3].T @ a[n][:3, :3]
        r = b[p][:3, :3].T @ b[n][:3, :3]
        c[n] = c[p] @ around(_matrix(rotation(l, r, w)), pos)
    c["eyes"] = c["head"] @ (np.linalg.inv(b["head"]) @ b["eyes"])
    c["flare"] = c["Rhand"].copy()
    return c


def _matrix(mat):
    M = np.eye(4)
    M[:3, :3] = mat
    return M


def _held(g, t):
    side = g.grab_side
    jaw = _matrix(jaws(g, t))
    # Lie across the muzzle. Shoulders straddle the teeth, boots trail below.
    flutter = 0.043 * sin(15 * t) * ease(t, 0.0, 0.3)
    return (
        jaw
        @ Y(pi)
        @ Z(side * (1.494 + flutter))
        @ X(-0.060 + 0.04 * sin(9 * t))
        @ Y(side * 0.137)
    )


def _torso(g, t, f, u, landing):
    side = g.grab_side
    if t < RELEASE:
        return _held(g, t)
    if u < 0:
        # Continue with the exact outgoing jaw pose. The shoulder drops first,
        # the knees pass over and the pack lands on its outer edge.
        roll = ease(f, 0.0, 0.96)
        angle = -pi * 0.5 - (pi + 0.211) * (roll * 0.69 + f * 0.31)
        orientation = (
            landing @ X(angle) @ Y(-side * lerp(pi * 0.5, 0.30, ease(f, 0, 0.9)))
        )
        launch = landing @ X(-pi * 0.5) @ Y(-side * pi * 0.5)
        correction = launch[:3, :3].T @ _held(g, RELEASE)[:3, :3]
        return orientation @ _matrix(rotation(correction, np.eye(3), ease(f, 0, 0.50)))
    return (
        landing
        @ X(_sit(u))
        @ Y(-side * _bank(u))
        @ Z(0.29 * sin(8 * u) * bell(u, 0.467, 0.36))
    )


def _leg(d, landing, h, k, a, s, label, kick, t, f, u, side, dead):
    hip = d["hip"]
    angle = t * 12.1 + side * s * 1.53 + 0.65 * sin(t * 6.5)
    lag = sin(angle - 0.91)
    knee = 0.89 + 0.50 * lag + 0.295 * kick
    thigh = 0.63 + 0.465 * sin(angle) + 0.20 * kick
    fold = bell(f, 0.527, 0.242)
    thigh = lerp(thigh, 0.45 + 0.29 * s + 0.75 * fold, ease(f, 0, 0.29))
    knee = lerp(knee, 0.56 + 0.27 * s + 1.0 * fold, ease(f, 0.0, 0.30))
    # Airborne leg swing is explicit flexion at the thigh, knee and ankle.
    U = hip @ Z(s * (0.165 + 0.10 * sin(angle * 0.62))) @ Y(-s * 0.17) @ X(thigh)
    L = U @ X(-knee)
    F = L @ X(-0.42 + 0.18 * lag)
    origin = place(hip, h)
    b = origin + U[:3, :3] @ (k - h)
    foot = b + L[:3, :3] @ (a - k)
    if u >= 0:
        # Put both boots down in sequence, then pull the near heel back.
        down = ease(u, 0.018, 0.305 + 0.055 * s)
        plant = ease(u, 0.304, 0.76 + 0.065 * s)
        end = ease(u, 0.717, 1.158)
        reach = lerp(-0.433 - 0.074 * s, 0.147 + s * 0.177, plant)
        reach = lerp(reach, s * 0.136, end)
        boot = np.array(
            [
                s * (0.254 + 0.045 * sin(pi * plant) - 0.056 * end),
                0.119 + 0.093 * (1.0 - down) + 0.077 * sin(plant * pi),
                reach,
            ]
        )
        if dead:
            boot = np.array([0.224 * s, 0.132, -0.517 - 0.098 * s])
        toe = lerp(0.57 + 0.15 * s, -0.19 * plant, plant)
        toe = lerp(toe, 0.0, end)
        rotation_goal = landing @ Y(-s * 0.24) @ X(toe)
        goal = place(landing, boot)
        foot = lerp(foot, goal, down)
        F = _matrix(rotation(F[:3, :3], rotation_goal[:3, :3], down))
        clearance = 0.109 * abs(F[1, 1]) + max(-0.055 * F[1, 2], 0.141 * F[1, 2])
        foot[1] = max(landing[1, 3] + clearance, foot[1])
        # Analytic two-segment solution. The knee pole changes from pointing
        # skyward in the slide to forward, with a slight outward splay.
        delta = foot - origin
        length = min(0.82597, max(0.165, np.linalg.norm(delta)))
        line = unit(delta)
        foot = origin + length * line
        pole = landing[:3, :3] @ np.array(
            [s * (0.58 - 0.34 * end), 0.96 * (1 - end), -0.46 - 0.54 * end]
        )
        mid = (0.411**2 - 0.415**2 + length**2) / (2 * length)
        pole = unit(pole - line * (pole @ line))
        height = sqrt(max(0.000001, 0.411**2 - mid**2))
        b = (
            origin
            + mid * line
            + height
            * unit(lerp(unit(b - origin - line * ((b - origin) @ line)), pole, down))
        )
        U = turn(U[:3, :3] @ (k - h), b - origin) @ U
        L = turn(L[:3, :3] @ (a - k), foot - b) @ L
    d[label + "thigh"] = joint(U, h, origin)
    d[label + "calf"] = joint(L, k, b)
    d[label + "foot"] = joint(F, a, foot)


def _arm(d, landing, s, label, t, f, u, side, kick, dead):
    sh = np.array([s * 0.183, 1.395, 0])
    elbow = np.array([s * 0.243, 1.104, 0])
    wrist = np.array([s * 0.276, 0.853, 0])
    chest = d["chest"]
    q = s * side
    swing = sin(14.2 * t + 0.81 * q + 0.38 * cos(9.1 * t))
    lag = sin(14.2 * t + 0.81 * q - 1.124 + 0.38 * cos(9.1 * t))
    upper = np.array(
        [
            s * (0.36 + 0.184 * swing),
            1.15 + 0.194 * swing + 0.11 * q,
            -0.47 - 0.224 * kick,
        ]
    )
    # Reach out along the jaw's lateral axis past the outer row of teeth.
    fore = np.array([s * (0.52 + 0.33 * lag), 0.755 + 0.09 * q, -0.625 + 0.242 * lag])
    if s > 0:
        # Keep the torch-bearing wrist high and outboard. The arm reaches
        # behind the near corner of the jaw, clear of the upper teeth.
        upper = np.array([0.037 + 0.061 * swing, 1.00, 0.20 - 0.09 * kick])
        fore = np.array([0.24 + 0.183 * lag, 0.91, 0.426 + 0.145 * lag])
    # Arms spread reflexively during release, then fold and reach for ground.
    spread = bell(f, 0.381, 0.269)
    air = ease(f, 0.0, 0.295)
    upper = lerp(
        upper,
        np.array(
            [s * (0.73 + 0.28 * spread), -0.662 + 0.391 * spread, -0.254 - 0.204 * s]
        ),
        air,
    )
    fore = lerp(
        fore,
        np.array(
            [s * (0.626 + 0.126 * s), -0.554 + 0.326 * spread, -0.433 - 0.27 * spread]
        ),
        air,
    )
    if u >= 0:
        brace = ease(u, 0.012, 0.209)
        rise = ease(u, 0.284, 0.724)
        catch = ease(u, 0.62, 0.977)
        if dead:
            rise = catch = 0.0
        # Free hand props up the near shoulder; keep the burning end clear.
        upper = lerp(
            upper,
            np.array([s * (0.71 - 0.29 * rise), -0.714, 0.015 + 0.564 * rise]),
            brace,
        )
        fore = lerp(fore, np.array([s * 0.261, -0.924, 0.12 - 0.28 * rise]), brace)
        upper = lerp(upper, np.array([s * 0.296, -0.809, -0.236 + s * 0.24]), catch)
        fore = lerp(fore, np.array([s * 0.276, -0.364, -0.846]), catch)
    a = place(chest, sh)
    b = a + chest[:3, :3] @ unit(upper) * np.linalg.norm(elbow - sh)
    c = b + chest[:3, :3] @ unit(fore) * np.linalg.norm(wrist - elbow)
    if u >= 0:
        # Keep the bracing palm above the terrain even as the body rolls.
        y = landing[1, 3]
        b[1] = max(y + 0.081, b[1])
        c[1] = max(y + (0.23 if s > 0 else 0.089), c[1])
        b = a + unit(b - a) * np.linalg.norm(elbow - sh)
        c = b + unit(c - b) * np.linalg.norm(wrist - elbow)

    # Build an upper-arm and forearm frame from the shoulder's plane.
    # A shortest arc against the rest pose flips during overhead reaches.
    def segment(start, direction, twist=0.0):
        def basis(delta):
            y = -unit(delta)
            x = unit(np.cross(y, [0.0, 0.0, 1.0]))
            return np.array([x, y, np.cross(x, y)]).T

        return chest @ _matrix(
            basis(chest[:3, :3].T @ direction) @ Y(twist)[:3, :3] @ basis(start).T
        )

    U = segment(elbow - sh, b - a)
    # Pronate the forearm to keep the burning tip above the grip, then
    # unwind continuously as the fingers open and the shoulders tuck.
    brace = (1.0 - ease(f, 0.0, 0.5)) if s > 0 else 0.0
    L = segment(wrist - elbow, c - b, 1.324 * brace)
    d[label + "arm"] = joint(U, sh, a)
    d[label + "fore"] = joint(L, elbow, b)
    wrist_rotation = L @ Y(0.446 * brace) @ X(0.14 + 0.18 * lag - 0.28 * air)
    d[label + "hand"] = joint(wrist_rotation, wrist, c)
    fingers = 0.23 + 0.22 * lag if s < 0 else 0.048
    d[label + "finger"] = d[label + "hand"] @ around(
        Z(s * fingers), (0.296 * s, 0.79, -0.002)
    )


def captured(g, base):
    """Return the articulated pose constrained to the same point as the teeth."""
    age = g.grab_age
    side = g.grab_side
    u = g.grounded_age
    dead = g.hp <= 0
    if dead:
        u = min(u, 0.265)
    f = min(1.0, max(0.0, (age - RELEASE) / max(0.1, g.air_span))) if u < 0 else 1.0
    landing = T(g.x, g.floor, g.z) @ Y(pi + g.throw_angle)
    pin = np.asarray(g.grab_point)
    if u >= 0:
        pin = place(landing, np.array([0.0, _rise(u), 0.0]))
    # Let the trunk and shoulders straighten to the clamping jaw in sequence.
    t = lerp(0.198, age, ease(age, 0.202, 0.323))
    if dead and u >= 0:
        t = RELEASE + g.air_span + u
    d = {}
    bump = getattr(g, "bump_at", -1.0)
    shock = 0.0
    if bump >= 0:
        delay = t - RELEASE - bump
        shock = ease(delay, 0, 0.075) * (1.0 - ease(delay, 0.075, 0.32))
    chest = joint(_torso(g, t, f, u, landing) @ Z(side * 0.216 * shock), PIN, pin)
    d["chest"] = chest
    kick = (
        bell(t, 1.165, 0.129)
        - 0.85 * bell(t, 1.486, 0.17)
        + 0.99 * bell(t, 1.828, 0.14)
    )
    settle = ease(f, 0.0, 0.64)
    sp = lerp(_sag(t) * side, 0.0, settle)
    pull = (
        0.25 * shock + 0.202 * sin(t * 10.7) * (1 - settle) + 0.33 * bell(f, 0.62, 0.26)
    )
    d["spine"] = chest @ around(X(pull * 0.48) @ Z(-sp * 0.535), (0, 1.206, 0))
    d["hip"] = d["spine"] @ around(
        X(pull * 0.52) @ Z(-sp * 0.465) @ Y(0.103 * sin(9 * t)), (0, 0.989, 0)
    )
    compress = ease(f, 0.913, 1.0) * (1.0 - ease(u, 0.36, 0.51))
    d["pack"] = (
        chest
        @ T(0, 0, -0.064 * compress)
        @ around(
            X(0.044 * sin(11.4 * t) + 0.058 * kick) @ Z(-0.035 * kick),
            (0, 1.383, 0.117),
        )
    )
    # Head, ponytail and wrists lag the reversals of the neck.
    recoil = -0.44 * shock + kick * 0.49 + 0.14 * sin(t * 17.9)
    # Anticipate the landing before the physics step changes to grounded.
    impact_age = t - RELEASE - g.air_span
    tuck = bell(f, 0.64, 0.27) + 0.93 * bell(impact_age, 0.16, 0.24)
    d["neck"] = chest @ around(
        X(-0.174 - 0.22 * tuck) @ Y(0.158 * sin(t * 8.2)), (0, 1.43, 0)
    )
    d["head"] = d["neck"] @ around(
        X(-0.034 + 0.512 * recoil - 0.236 * tuck) @ Z(side * (0.22 * recoil - 0.14)),
        (0, 1.531, -0.014),
    )
    d["pony"] = d["head"] @ around(
        X(0.27 * cos(10 * t) + 0.22 * kick) @ Y(-side * 0.32 * cos(15.4 * t)),
        (0, 1.635, 0.098),
    )
    blink = max(
        bell(t, 0.12, 0.16),
        bell(t, 1.141, 0.08),
        bell(t, 1.45, 0.077),
        bell(impact_age, 0.042, 0.203),
        float(dead),
    )
    d["eyes"] = d["head"] @ around(
        np.diag([1.0, 1.0 - blink * 0.91, 1.0, 1.0]), (0, 1.62, 0)
    )
    d["jaw"] = d["head"] @ around(X(-0.129 - 0.05 * sin(11 * t)), (0, 1.593, 0.012))
    for s, label in ((1, "R"), (-1, "L")):
        h = np.array([0.094 * s, 0.93, 0.0])
        k = np.array([0.094 * s, 0.519, 0.0])
        a = np.array([0.094 * s, 0.104, 0.0])
        _leg(d, landing, h, k, a, s, label, kick, t, f, u, side, dead)
        _arm(d, landing, s, label, t, f, u, side, kick, dead)
    d["flare"] = d["Rhand"].copy()
    if age < 0.245:
        if not hasattr(g, "_held_from") or age < getattr(g, "_held_age", -1):
            g._held_from = base
        g._held_age = age
        start = g._held_from
        center = lerp(place(start["chest"], PIN), pin, ease(age, 0, 0.086))
        d = transition(start, d, ease(age, 0, 0.245), center)
    elif hasattr(g, "_held_from"):
        del g._held_from
    if u > 0.835 and not dead:
        w = ease(u, 0.835, 1.213)
        d = transition(d, base, w, lerp(pin, place(base["chest"], PIN), w))
    return d
