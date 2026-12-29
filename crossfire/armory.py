"""Gripping, handling, switching and stowing equipment on the survivor rig."""

from math import sin, cos, exp, sqrt, pi
import numpy as np
from geometry import T, Y, X, Z, bell, ease, unit, turn, at
from tumble import joint, place, transition, rotation, PIN

GRIP = (0.266, 0.775, 0.0)
THERMAL = (0, -200.0, 0)
# muzzle stations in local grip coordinates
BARREL = (
    None,
    (0.0, 0.081, -0.182),
    (0.0, 0.075, -0.568),
    (0.0, 0.071, -0.574),
    (0.0, 0.071, -0.711),
    (0.0, 0.078, -0.195),
)
RISE = (0.0, 0.16, 0.236, 0.062, 0.160, 0.13)


def active(g):
    return getattr(g, "weapon", 0) in range(1, 6)


def focus(g):
    return active(g) and (
        g.aiming
        or g.firing
        or g.shot_age < 0.31
        or g.swim_gun
        or g.load_frac >= 0
        or g.knife_age < 0.54
        or g.smoke_age < 0.6
    )


def carry(g, dt):
    if active(g):
        # Free both hands for the weapon while the legs keep kicking.
        brace = float(g.swim_gun)
        g.swim_brace = brace + (g.swim_brace - brace) * exp(-dt * (18 if brace else 10))
        goal = float(g.aiming or g.firing or g.shot_age < 0.24 or brace)
        g.raise_weapon = goal + (getattr(g, "raise_weapon", goal) - goal) * exp(
            -dt * (21.0 if goal else 8.0)
        )
        if 0 <= g.shot_age < 0.05:
            g.raise_weapon = 1.0
            if brace:
                g.swim_brace = 1.0


def pose_arm(d, s, hand, rot, pole):
    label = "R" if s == 1 else "L"
    sh = np.array([s * 0.183, 1.395, 0])
    elbow = np.array([s * 0.243, 1.104, 0])
    wrist = np.array([s * 0.276, 0.853, 0])
    origin = place(d["chest"], sh)
    off = np.array([s * 0.266, 0.775, 0]) - wrist
    delta = hand - rot[:3, :3] @ off - origin
    length = min(0.549, max(0.093, np.linalg.norm(delta)))
    line = unit(delta)
    mid = (0.297**2 - 0.253**2 + length * length) / (2 * length)
    bend = unit(pole - line * (line @ pole))
    tip = origin + line * length
    pivot = origin + mid * line + sqrt(max(1.0e-6, 0.297**2 - mid**2)) * bend
    for start, end, a, b, name in (
        (origin, pivot, sh, elbow, "arm"),
        (pivot, tip, elbow, wrist, "fore"),
    ):
        r = d["chest"]
        d[label + name] = joint(turn(r[:3, :3] @ (b - a), end - start) @ r, a, start)
    d[label + "hand"] = joint(rot, wrist, tip)
    d[label + "finger"] = d[label + "hand"]
    return tip + rot[:3, :3] @ off


def stow(g, d, kind):
    # Tucked on right belt or slung across the canvas daypack.
    if kind in (1, 5):
        frame = d["hip"] @ T(0.192, 0.915, 0.017) @ X(-1.31) @ Y(0.09)
    else:
        frame = d["pack"] @ T(0.049, 1.110, 0.347) @ Z(0.608) @ X(1.575) @ Z(1.57)
    g.gear_meshes.append((kind, frame))


def hold(g, d):
    """Pick a pose, build a shared weapon frame and solve both arms to it."""
    if not active(g):
        return
    kind = g.weapon
    t = g.t
    k = g.knife_age
    smoke = g.smoke_age
    throw = t - g.lastthrow
    if g.captured or g.pinned:
        stow(g, d, kind)
        return
    if kind in (1, 5):
        stow(g, d, 2)
    else:
        stow(g, d, 1)
    if (
        g.climb
        or (g.swimming and not g.swim_gun and g.swim_brace < 0.08)
        or g.grip > 0.07
        or g.handle > 0.23
        or g.dodging
        or (0 <= throw < 0.87)
        or 0 <= smoke < 0.85
        or (g.vertical < -0.75 and not g.swimming)
    ):
        stow(g, d, kind)
        if 0 <= smoke < 0.4:
            grip = place(d["Rhand"], GRIP)
            g.smoke_origin = grip
            g.gear_meshes.append((7, joint(d["Rhand"] @ X(-pi * 0.5), [0, 0, 0], grip)))
        return
    if 0 <= k < 0.65:
        stow(g, d, kind)
        slash(g, d)
        return
    two = kind in (2, 3, 4)
    load = g.load_frac
    cycle = (
        ease(load, 0, 0.22) * (1.0 - ease(load, 0.73, 0.99)) if 0 <= load <= 1 else 0.0
    )
    switch = g.swap_age
    change = 1.0 - ease(abs(switch - 0.22), 0.00, 0.22) if 0 <= switch <= 0.44 else 0.0
    aim = g.raise_weapon * (1.0 - cycle) * (1.0 - change)
    step = cos(g.pace - 0.88) * g.walk
    breath = sin(3.07 * t)
    age = g.shot_age
    fire = (
        0.0
        if age < 0
        else (0.66 * bell(age, 0.041, 0.04) + 0.34 * bell(age, 0.069, 0.096))
    )
    pump = bell(age, 0.328, 0.087) if kind == 2 else 0.0
    bolt = bell(age, 0.356, 0.119) if kind == 4 else 0.0
    direction = Y(-g.facing)
    if aim:
        error = (g.pan - g.facing + pi) % (2 * pi) - pi
        direction = direction @ Y(-aim * max(-0.81, min(0.81, error)))
    # Let the hands settle after recoil. Keep footfall motion at low ready
    # while the shoulder absorbs most of the movement when sighted.
    settle = bell(age, 0.158, 0.052) if 0 <= age < 0.36 else 0.0
    sway = (1.0 - aim) * (0.09 * step + 0.032 * breath)
    pitch = (-0.53 + 0.14 * float(two) + 0.15 * step) * (1.0 - aim) + aim * g.elev
    pitch += (fire - 0.13 * settle) * RISE[kind] + 0.84 * cycle - change
    pitch += (0.008 * breath + 0.024 * g.walk * sin(2 * g.pace - 0.76)) * (
        1.0 - 0.84 * aim
    )
    immersed = ease(g.dive_depth, 0.0, 0.44)
    if g.chest_deep:
        pitch += max(0.0, -0.20 - pitch) * (1.0 - immersed)
    yaw = (
        (1.0 - aim) * (0.75 if two else 0.36)
        + sway
        - 0.049 * aim
        + 0.56 * cycle
        - 0.68 * change
    )
    twist = (
        -0.078 * (1.0 - aim)
        + 0.047 * step * (1.0 - 0.77 * aim)
        - 0.51 * cycle
        - 0.13 * fire
    )
    rot = direction @ Y(yaw) @ X(pitch) @ Z(twist)
    shoulder = place(d["chest"], [0, 1.395, 0.0])
    local = np.array(
        [
            0.161 - 0.056 * aim + 0.139 * change,
            -0.227 + 0.282 * aim - 0.12 * change + 0.030 * step - 0.068 * cycle,
            -0.298
            - 0.174 * aim * (not two)
            + 0.174 * change
            + 0.106 * fire
            + 0.048 * cycle,
        ]
    )
    if g.chest_deep:
        local[1] += max(0.0, -0.07 - local[1]) * (1.0 - immersed)
    if two:
        # Stock sits just forward of the shoulder, with sight at eye height.
        anchor = (
            shoulder
            + direction[:3, :3] @ np.array([0.129, 0.018, 0.0])
            + rot[:3, :3] @ np.array([0, -0.008, -0.292 + 0.05 * fire])
        )
        pos = shoulder + direction[:3, :3] @ local
        grip = pos + (anchor - pos) * aim
    else:
        grip = shoulder + direction[:3, :3] @ local
        reach = max(immersed, ease(abs(g.elev), 0.15, 0.85))
        if reach and aim:
            # Rotate the entire grip around the shoulder on steep shots.
            # Leave space between the forearms and chest when looking down.
            anchor = (
                shoulder
                + direction[:3, :3]
                @ np.array([0.13, 0.048 - 0.118 * immersed, -0.113 * (1.0 - immersed)])
                + rot[:3, :3]
                @ np.array([0.0, 0.0, -0.36 - 0.10 * immersed + 0.09 * fire])
            )
            grip += (anchor - grip) * aim * reach
    grip = pose_arm(
        d,
        1,
        grip,
        rot @ X(pi * 0.5 - 0.16),
        direction[:3, :3] @ np.array([0.69, -1.0, 0.19]),
    )
    weapon = joint(rot, [0.0, 0.0, 0.0], grip)
    if two:
        leftrot = rot @ Z(-1.24) @ X(0.31)
        q = np.array([-0.003, 0.026, -0.224 + 0.081 * pump])
    else:
        leftrot = rot @ X(1.21) @ Z(0.28)
        q = np.array([-0.051, -0.018, -0.020])
    pocket = place(d["hip"], [-0.176, 0.880, -0.182])
    left = place(weapon, q)
    travel = (
        ease(load, 0.13, 0.40) * (1.0 - ease(load, 0.42, 0.66)) if load >= 0 else 0.0
    )
    rack = bell(load, 0.808, 0.065) if load >= 0 else 0.0
    if cycle > 0:
        align = place(weapon, [0, -0.085, -0.125 if two else 0.012])
        left += cycle * (align - left)
        leftrot = rot @ X(0.78)
        left += travel * (pocket - left)
        left = left + (place(weapon, [-0.051, 0.082, 0.005]) - left) * rack
    left += bolt * (place(weapon, [-0.06, 0.084, 0.014]) - left)
    palm = pose_arm(
        d, -1, left, leftrot, direction[:3, :3] @ np.array([-0.21, -1.0, 0.09])
    )
    slide = weapon @ T(0, 0, 0.084 * pump if kind == 2 else 0.027 * fire + 0.032 * rack)
    mag = weapon
    if travel > 0.001:
        pin = (0.0, -0.049, -0.11 if two else 0.005)
        mag = joint(rot, pin, palm * 0.94 + place(weapon, pin) * 0.06)
    g.gear_meshes.append((kind, np.array([weapon, slide, mag])))
    g.muzzle = place(weapon, BARREL[kind])
    g.ejector = place(weapon, [0.032, 0.077, -0.059])
    g.gun_visible = True


def slash(g, d):
    a = g.knife_age
    sl = ease(a, 0.076, 0.321)
    withdraw = ease(a, 0.33, 0.62)
    weight = ease(a, 0, 0.094) * (1.0 - withdraw)
    root = Y(-g.facing)
    base = place(d["chest"], [0.0, 1.328, 0.0])
    hand = base + root[:3, :3] @ np.array(
        [
            0.54 - 0.68 * sl,
            0.105 + 0.20 * sin(pi * sl),
            -0.20 - 0.30 * sin(pi * sl) - 0.117 * sl,
        ]
    )
    rot = root @ Y(-1.0 + 1.6 * sl) @ X(0.246 - 0.4 * sl) @ Z(0.19 - 0.69 * sl)
    hand = hand * weight + place(d["Rhand"], GRIP) * (1.0 - weight)
    grip = pose_arm(d, 1, hand, rot, root[:3, :3] @ np.array([1.0, -0.4, 0.06]))
    g.gear_meshes.append((6, joint(rot, [0, 0, 0], grip)))


def pin(g, d):
    """Pinned on the pack, legs kicking against a pouncing raptor."""
    a = g.pin_age
    strike = bell(g.knife_age, 0.21, 0.12)
    root = T(g.x, g.floor, g.z) @ Y(g.pin_yaw)
    q = sin(14.0 * a)
    chest = (
        root
        @ T(0, 0.37 + 0.046 * q + 0.14 * strike, 0)
        @ X(1.40 - 0.117 * strike + 0.082 * q)
        @ Z(0.094 * cos(11 * a))
        @ Y(0.156 * q)
        @ T(*-PIN)
    )
    p = {"chest": chest}
    p["spine"] = chest @ at(X(-0.19), np.array([0, 1.206, 0]))
    p["hip"] = p["spine"] @ at(X(0.245) @ Z(0.118 * q), np.array([0, 0.989, 0]))
    p["pack"] = chest
    p["neck"] = chest @ at(X(-0.262), np.array([0, 1.43, 0]))
    p["head"] = p["neck"] @ at(
        X(-0.187 + 0.035 * strike) @ Y(-0.19 * q), np.array([0, 1.531, -0.014])
    )
    p["jaw"] = p["head"] @ at(X(-0.16), np.array([0, 1.59, 0]))
    p["eyes"] = p["head"]
    p["pony"] = p["head"] @ at(X(0.32), np.array([0, 1.635, 0.098]))
    for s, label in ((1, "R"), (-1, "L")):
        leg = sin(11.0 * a + 0.8) * s
        hip = np.array([s * 0.094, 0.93, 0])
        knee = np.array([s * 0.094, 0.519, 0])
        ankle = np.array([s * 0.094, 0.104, 0])
        start = place(p["hip"], hip)
        end = place(
            root,
            [
                s * (0.247 + 0.032 * q),
                0.107 + 0.133 * max(0.0, leg),
                -0.811 + 0.155 * leg,
            ],
        )
        direction = unit(end - start)
        length = min(0.82, np.linalg.norm(end - start))
        end = start + direction * length
        pole = root[:3, :3] @ np.array([0.42 * s, 1.0, 0.1])
        jointk = (
            start
            + direction * length * 0.5
            + unit(pole - direction * (direction @ pole))
            * sqrt(0.413**2 - (length * 0.5) ** 2)
        )
        for bone, bind, u, v in (
            ("thigh", hip, start, jointk),
            ("calf", knee, jointk, end),
        ):
            p[label + bone] = joint(
                turn(-root[:3, 2], v - u) @ root @ X(pi * 0.5), bind, u
            )
        p[label + "foot"] = joint(root @ X(1.0 + 0.31 * leg) @ Y(-s * 0.34), ankle, end)
        palm = place(
            root,
            [
                s * (0.237 + 0.055 * q - 0.14 * strike),
                0.747 + 0.059 * q + 0.201 * strike,
                0.212 + 0.044 * leg,
            ],
        )
        wrist = root @ X(1.28 + 0.065 * q) @ Y(s * 0.16) @ Z(s * 0.18)
        grip = pose_arm(p, s, palm, wrist, root[:3, :3] @ np.array([s, -0.54, 0.16]))
    p["flare"] = p["Rhand"]
    w = ease(a, 0, 0.245)
    if w < 1:
        p = transition(
            d, p, w, place(d["chest"], PIN) * (1.0 - w) + place(chest, PIN) * w
        )
    g.gear_meshes.append((6, p["Rhand"] @ T(*GRIP)))
    g.rise_from = p
    g.rise_start = g.t
    return p


def animate(g, d):
    g.gear_meshes = []
    g.gun_visible = False
    g.muzzle = np.array([g.x, g.floor + 1.3, g.z])
    g.ejector = g.muzzle.copy()
    if active(g):
        if g.pinned and not g.captured:
            return pin(g, d)
        elapsed = g.t - getattr(g, "rise_start", -100.0)
        if elapsed < 0.435 and not g.captured and not g.dodging:
            w = ease(elapsed, 0.0, 0.435)
            p = g.rise_from
            d = transition(
                p, d, w, place(p["chest"], PIN) * (1.0 - w) + place(d["chest"], PIN) * w
            )
            if not focus(g):
                stow(g, d, g.weapon)
                return d
        hold(g, d)
    return d
