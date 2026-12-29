"""Coupled skeletal animation and contact poses for the island wildlife."""

from math import acos, atan2, cos, pi, sin

import numpy as np

import fieldguide as guide
import wallguard
from geometry import ROOT, T, X, Y, Z, at, bell, ease, turn, unit
from land import ground
from motor_mesh import pilot

kinds = ("raptor", "dilo", "carno", "trike", "brach")
with np.load(ROOT / "fauna.npz") as archive:
    mesh = {k: tuple(archive[k + suffix] for suffix in ("v", "i", "j")) for k in kinds}
    scales = archive["scales"]
with np.load(ROOT / "residents.npz") as archive:
    mesh.update(
        {
            k: tuple(archive[k + suffix] for suffix in ("v", "i", "j"))
            for k in guide.NAMES
            if k != "mosa"
        }
    )
kinds += tuple(guide.NAMES)
# One encounter family retains its simulation, damage and collision keys
# while alternate bodies have their own joint anchors and silhouettes.
_marine_models = {
    "Mosasaurus": "mosa",
    "Tylosaurus": "Tylosaurus",
    "Liopleurodon": "Liopleurodon",
    "Sarcosuchus": "Sarcosuchus",
}
with np.load(ROOT / "marine_mesh.npz") as archive:
    for _name, _key in _marine_models.items():
        mesh[_key] = tuple(archive[_name + suffix] for suffix in ("v", "i", "j"))


with np.load(ROOT / "extinct_mesh.npz") as archive:
    mesh["Therizinosaurus"]=tuple(archive["Therizinosaurus"+suffix] for suffix in "vij")
    for _name in ("Megalodon", "Titanoboa", "Deinosuchus"):
        mesh[_name] = tuple(archive[_name + suffix] for suffix in "vij")
        _marine_models[_name] = _name


def marine_key(a):
    name = getattr(a, "marine", None) or getattr(a, "breed", None)
    return _marine_models.get(name, "mosa")


_stride = dict(zip(kinds[:5], (2.2, 2.45, 3.8, 2.5, 3.5)))
_stride.update({k: v[5] for k, v in guide.MEASURES.items()})


def transform(m, p):
    return m[:3, :3] @ p + m[:3, 3]


def angle(v):
    return atan2(v[2], -v[1])


def rot(a):
    return (a + pi) % (2 * pi) - pi


def legs(m, j, base, p, goal, quadruped, front, bend, tilt):
    """Planar two-link knee solve followed by the metatarsus and toes."""
    b = base
    if front:
        ankle = goal
        m[b + 2] = T(*goal) @ X(tilt) @ T(*-j[b + 2])
    else:
        m[b + 3] = T(*goal) @ X(tilt) @ T(*-j[b + 3])
        m[b + 2] = T(*goal) @ X(bend) @ T(*-j[b + 3])
        ankle = transform(m[b + 2], j[b + 2])
    target = ankle - p
    d = max(0.0001, (target[1] ** 2 + target[2] ** 2) ** 0.5)
    a = j[b + 1] - j[b]
    c = j[b + 2] - j[b + 1]
    l0 = a[1] ** 2 + a[2] ** 2
    l1 = c[1] ** 2 + c[2] ** 2
    q = acos(min(0.999, max(-0.999, (d * d + l0 - l1) / (2 * d * l0**0.5))))
    alpha = angle(target) + (-q if front else q)
    knee = p + np.array([a[0], -cos(alpha) * l0**0.5, sin(alpha) * l0**0.5])
    m[b] = T(*p) @ X(rot(angle(a) - alpha)) @ T(*-j[b])
    m[b + 1] = T(*knee) @ X(rot(angle(c) - angle(ankle - knee))) @ T(*-j[b + 1])


def _side(car):
    return (-1.65, 0.115, 0.825) if car.kind else (-1.76, 0.285, 0.90)


def chassis(car, t=None):
    """Sprung mass transform shared by the cage, driver and latched predator."""
    bounce = 0.0
    if t is not None:
        bump = min(1.0, abs(car.speed) * 0.12)
        bounce = 0.009 * bump * (sin(t * 14.2) + 0.58 * cos(t * 31.0))
    return T(car.x, car.y + bounce, car.z) @ Y(-car.yaw) @ X(car.pitch) @ Z(car.roll)


def hold_point(car):
    """Nominal root for the pounce and release, on the driver's side."""
    x, y, z = transform(chassis(car), _side(car))
    return x, y, z, 2.11 - car.yaw


def struggle(a):
    """Driver and animal share a moving shoulder target, in sprung chassis space."""
    small = a.mount.kind
    jolt = sin(8.3 * a.age + 0.6 * sin(5.4 * a.age))
    pull = a.pull * 0.81 + 0.19 * (0.5 + 0.5 * jolt)
    yank = a.yank
    push = bell(a.strike, 0.186, 0.092)
    brace = ease(a.age, 0, 0.2)
    seat = np.array(pilot(getattr(a.mount, "rig", small)))
    lean = brace * (0.12 + 0.43 * pull - 0.17 * push)
    hips = seat + np.array([-0.142 * pull, 0.068 * pull, 0.012 * jolt]) * brace
    hips += (
        np.array([-1.45 if small else -1.55, 1.29 if small else 1.45, 0.02]) - hips
    ) * yank
    hips[1] += 0.052 * sin(pi * yank)
    # Keep the head under the top of the tubular cage as the pelvis crosses the sill.
    spine = (
        T(*hips)
        @ Z(lean + (1.21 - lean) * ease(yank, 0.0, 0.72))
        @ X(-0.11 + 0.055 * jolt * brace)
        @ Y((0.3 + 0.44 * push) * brace - 0.52 * yank)
        @ T(0, -0.93, 0)
    )
    grip = transform(spine, [-0.185, 1.39, 0.016])
    return hips, spine, grip, jolt, push


def _reach(m, j, start, base, target, pole, frame):
    """Solve a joint pair with the bend constrained to its pole plane."""
    u, v, w = j[start : start + 3]
    delta = target - base
    line = unit(delta)
    d1, d2 = np.linalg.norm(v - u), np.linalg.norm(w - v)
    length = min(d1 + d2 - 0.001, max(abs(d1 - d2) + 0.001, np.linalg.norm(delta)))
    mid = (d1 * d1 - d2 * d2 + length * length) / (2 * length)
    knee = (
        base
        + line * mid
        + unit(pole - line * (line @ pole)) * (d1 * d1 - mid * mid) ** 0.5
    )
    tip = base + line * length
    for index, bind, axis, p, q in (
        (start, u, v - u, base, knee),
        (start + 1, v, w - v, knee, tip),
    ):
        orientation = turn(frame[:3, :3] @ axis, q - p) @ frame
        m[index] = T(*p) @ orientation @ T(*-bind)
    return tip


def _clutch_pose(a, t):
    car = a.mount
    j = mesh["raptor"][2]
    _, _, grip, jolt, _ = struggle(a)
    yank = a.yank
    recoil = bell(a.strike, 0.274, 0.107)
    pitch = -0.17 * recoil + 0.047 * jolt
    # The raptor loads its haunches against the bodywork, then springs backwards.
    pelvis = np.array(_side(car)) + [
        -0.086 * a.pull - 0.054 * jolt - 0.092 * recoil - 0.66 * yank,
        1.03 + 0.036 * cos(12 * a.age) + 0.21 * yank,
        0.031 * jolt + 0.28 * yank,
    ]
    frame = Y(2.11 + 0.12 * yank) @ X(pitch) @ Z(0.09 * cos(6.5 * a.age))
    m = np.empty((32, 4, 4))
    m[:] = T(*pelvis) @ frame @ T(*-j[0])

    # Place the bite, then fit the arched neck between the torso and the skull.
    snap = (0.5 + 0.5 * cos(8.3 * a.age)) ** 4 * (1.0 - yank)
    jaw = 0.23 + 0.38 * snap + 0.18 * recoil
    grip += [-0.225 * recoil, 0.053 + 0.15 * recoil + 0.068 * snap, 0.07 * recoil]
    neck = transform(m[1], j[2])
    aim = atan2(grip[0] - neck[0], grip[2] - neck[2])
    skull = (
        Y(aim)
        @ X(0.138 - 0.22 * yank - 0.315 * recoil)
        @ Z(0.18 * jolt + 0.41 * recoil)
    )
    goal = grip - 0.308 * skull[:3, 2]
    # First cervical bone extends forward. Flex the remaining two to close the gap.
    m[2] = T(*neck) @ Y(aim) @ X(0.37 - 0.42 * recoil) @ T(*-j[2])
    base = transform(m[2], j[3])
    head = _reach(m, j, 3, base, goal, np.array([0.0, 1.0, 0.0]), Y(aim))
    m[5] = T(*head) @ skull @ T(*-j[5])
    m[6] = m[5] @ at(X(jaw), j[6])
    m[7:10] = m[5]
    m[7] = m[5] @ at(np.diag([1.0, 1.0 - 0.94 * recoil, 1.0, 1.0]), j[7])
    prev = m[0]
    for i in range(10, 17):
        k = i - 10
        prev = m[i] = prev @ at(
            Y(0.138 + 0.048 * sin(5.1 * a.age - 0.69 * k) - 0.047 * car.steer)
            @ X(0.037 * cos(7.5 * a.age - 0.52 * k) - 0.17 * pitch),
            j[i],
        )
    # Rear foot grips the wheel arch, forward foot braces against the step.
    steps = (
        ((-0.83, 0.742, 0.978), (-0.785, 0.524, 0.188))
        if car.kind
        else ((-1.04, 1.113, 1.225), (-1.01, 0.61, 0.265))
    )
    for i, side in enumerate((-1, 1)):
        b = 17 + 4 * i
        toe = np.array(steps[i]) + [-0.71 * yank, 0.19 * yank, 0.15 * side * yank]
        foot = Y(1.55 + 0.64 * i)
        heel = toe + (foot @ X(-0.215))[:3, :3] @ (j[b + 2] - j[b + 3])
        tip = _reach(
            m,
            j,
            b,
            transform(m[0], j[b]),
            heel,
            np.array([0.9, 0.3, -side * 1.0]),
            frame,
        )
        m[b + 2] = T(*tip) @ foot @ X(-0.215) @ T(*-j[b + 2])
        m[b + 3] = (
            T(*transform(m[b + 2], j[b + 3]))
            @ foot
            @ X(0.08 + 0.48 * i)
            @ T(*-j[b + 3])
        )
        # Alternate claw scrapes on the rim. Release the sill on the last heave.
        b = 25 + i * 3
        rake = max(0.0, side * sin(11.3 * a.age)) ** 3
        wrist = np.array(
            [
                -0.96 + 0.129 * car.kind - 0.11 * rake - 0.71 * yank,
                1.12 - 0.138 * car.kind + 0.2 * rake + 0.14 * yank,
                0.32 - 0.301 * side + 0.077 * rake + 0.24 * yank,
            ]
        )
        tip = _reach(
            m,
            j,
            b,
            transform(m[1], j[b]),
            wrist,
            np.array([-0.69, -1.0, -0.35 * side]),
            frame,
        )
        m[b + 2] = T(*tip) @ Y(1.735) @ X(0.01 - 0.62 * rake) @ T(*-j[b + 2])
    return (chassis(car, t) @ m).transpose(0, 2, 1).astype("f")


def _swimmer(a, t):
    """Pitch through a lunge, close at impact and recover under the surface."""
    name = marine_key(a)
    j = mesh[name][2]
    pliosaur = name == "Liopleurodon"
    croc = name in ("Sarcosuchus", "Deinosuchus")
    fold = ease(a.age, 0, 0.62) if a.mode in ("dead", "sleep") else 0.0
    alive = 1.0 - fold
    attack = a.mode == "breach"
    age = a.age
    # Through the first half of the breach, the skull opens up before
    # the mandible closes. Keep the bite itself short at low frame rates.
    if a.mode == "windup":
        gape = 0.47 * ease(age, 0.17, 0.79)
    elif attack:
        gape = (0.47 + 0.53 * ease(age, 0, 0.166)) * (1.0 - ease(age, 0.245, 0.362))
    else:
        gape = 0.029 + 0.017 * sin(t * 2.4 + a.uid)
    recoil = bell(age, 0.389, 0.091) if attack else 0.0
    thrust = bell(age, 0.27, 0.245) if attack else 0.0
    dive = bell(age, 0.47, 0.38) if a.mode == "dive" else 0.0
    phase = a.phase
    effort = ease(a.speed, 0.26, 8.7)
    bend = (0.11 if croc else 0.085) * (0.51 + 0.49 * effort) * alive
    serpent = name == "Titanoboa"
    if serpent:
        bend = (.25 + .16 * effort) * alive
    bank = 0.47 * a.bank * alive + fold * 1.37
    pitch = a.pitch * alive + 0.091 * dive - 0.04 * recoil
    roll = 0.039 * sin(phase) * alive
    root = at(Z(bank + roll) @ X(pitch) @ Y(bend * sin(phase)), j[0])
    m = np.repeat(root[None], 32, axis=0)
    # The head counter-steers while the pelvis and tail drive the animal.
    parent = root
    for i in range(1, 6):
        sweep = -bend * sin(phase + 0.14 * i) * 0.2
        lift = (-0.123 * gape + 0.099 * recoil + 0.082 * dive - 0.26 * pitch) * 0.2
        if serpent:
            sweep = bend * sin(phase + .61 * i) * .7
        parent = m[i] = parent @ at(Y(sweep) @ X(lift), j[i])
    m[6] = m[5] @ at(X(0.016 + (0.794 if croc else 0.713) * gape + 0.14 * fold), j[6])
    blink = max(fold, bell((t + a.uid * 0.27) % 5.71, 0.16, 0.061), 0.55 * recoil)
    m[7] = m[5] @ at(np.diag([1.0, 1.0 - 0.94 * blink, 1.0, 1.0]), j[7])

    # Underwater flight in the pliosaur, lateral trunk propulsion in the
    # mosasaurs and croc. A loaded stroke sweeps farther than its return.
    for side in (-1, 1):
        for front, k in enumerate((17 if side < 0 else 21, 25 if side < 0 else 28)):
            p = phase + front * (1.12 if pliosaur else 0.83)
            power = (0.48 if pliosaur else 0.17) * (0.56 + effort * 0.44) * alive
            sweep = (
                0.093
                + power * (sin(p) + 0.11 * sin(2 * p))
                + 0.193 * thrust
                + 0.23 * fold
            )
            flap = power * cos(p) - 0.131 * dive
            feather = 0.072 - power * 0.69 * sin(p - 0.65)
            m[k] = root @ at(
                Y(side * sweep) @ X(feather) @ Z(side * flap - bank * 0.27), j[k]
            )

    parent = root
    gain = (0.057 if pliosaur else 0.22 if croc else 0.169) * alive
    for i in range(7):
        drag = (0.54 + 0.46 * effort) * (0.49 + 0.11 * i)
        sweep = gain * drag * sin(phase - 0.61 * i - 0.33) - bank * 0.062 * alive
        if serpent:
            sweep = (.34 + .134 * effort) * sin(phase - .81 * i) * alive
            if attack: sweep += .27 * thrust
        vertical = (0.119 * dive - 0.088 * thrust) * sin((i + 0.5) * pi / 7)
        parent = m[i + 10] = parent @ at(Y(sweep) @ X(vertical), j[10 + i])
    # Scale in body space so a broad skull retains its reach through turns.
    if hasattr(a, "scale"):
        m[:, :3] *= np.asarray(a.scale)[:, None]
    return (T(a.x, a.y, a.z) @ Y(a.yaw) @ m).transpose(0, 2, 1).astype("f")


def _flyer(a, t, j):
    """A hinged three-section wing and stabilizing tail."""
    yaw = a.yaw
    p = a.phase
    sleeping = a.mode in ("dead", "sleep")
    fold = ease(a.age, 0, 0.54) if sleeping else 0.0
    lunge = bell(a.age, 0.35, 0.271) if a.mode == "swoop" else 0.0
    pitch = getattr(a, "pitch", 0.0) * (1 - fold)
    bank = getattr(a, "bank", 0.0) * (1 - fold)
    root = at(Z(bank + fold * 0.946) @ X(pitch), j[0])
    m = np.repeat(root[None], 32, axis=0)
    prev = root
    for i in range(2, 6):
        prev = m[i] = prev @ at(
            Y(0.031 * sin(2 * t - i * 0.71) * (1.0 - fold))
            @ X((0.186 * lunge - 0.82 * pitch) * 0.25),
            j[i],
        )
    m[6] = m[5] @ at(X(0.083 + 0.52 * lunge + 0.05 * sin(t * 4.24)), j[6])
    m[7] = m[5] @ at(
        np.diag([1, 1 - 0.93 * max(fold, bell(p % 4.11, 0.33, 0.093)), 1, 1]), j[7]
    )
    for side in range(2):
        k = 25 + side * 3
        sign = side * 2 - 1
        # A glide alternates with powered downstrokes. Tips lag the wrist.
        work = (
            1 - ease(a.age, 0, 0.3)
            if a.mode == "swoop"
            else 0.31 + 0.69 * ease(sin(t * 1.49 + a.uid), -0.85, 0.26)
        ) * (1.0 - fold)
        prev = root
        for index, amp in enumerate((0.531, 0.174, 0.125)):
            turnang = amp * sin(p - 0.86 * index) * work + 0.083 * (
                1.0 - 2 * index * 0.61
            )
            prev = m[k + index] = prev @ at(
                Z(turnang * sign) @ Y(sign * (lunge * 0.23 + fold * 0.38)),
                j[k + index],
            )
    prev = root
    for i in range(10, 17):
        prev = m[i] = prev @ at(
            Y(0.012 * sin(p - 0.55 * (i - 10)) * (1 - fold)),
            j[i],
        )
    return (T(a.x, a.y, a.z) @ Y(yaw) @ m).transpose(0, 2, 1).astype("f")


# Installed by the browser renderer. The scalar path is also the native reference.
chain_kernel = None


def pose(a, t, detail=True):
    if a.mode == "clutch":
        return _clutch_pose(a, t)
    j = mesh[a.kind][2]
    if a.kind == "mosa":
        return _swimmer(a, t)
    if a.kind == "ptera":
        return _flyer(a, t, j)
    p = t + 1.891 * a.uid
    mode, age = a.mode, a.age
    step = float(a.phase)
    stride = ease(a.speed, 0.02, 0.94)
    run = ease(a.speed, 2.0, 5.0)
    h = j[0, 1].item()
    quad = a.kind in guide.GRAZERS
    long = a.kind == "brach"
    dilo = a.kind == "dilo"
    dead = (
        ease(age, 0.0, 0.56 if h < 1.4 else 0.88) if mode in ("dead", "sleep") else 0.0
    )
    strike = (
        bell(age, 0.28, 0.128) * (0.69 if quad else 1.0) if mode in ("attack", "contact") else 0.0
    )
    # The rear of the torso remains on its feet when the neck bends.
    drink_bends = {
        "raptor": 1.725,
        "dilo": 1.53,
        "carno": 1.26,
        "trike": 0.438,
        "brach": 2.19,
    }
    low = (0.34 if mode == "hide" else 0.12 if mode == "stalk" else 0.0) * ease(
        age, 0.0, 0.31
    )
    jump = mode in ("pounce", "spring")
    swat = (
        (bell(age, 0.54, 0.221) - 0.49 * bell(age, 0.211, 0.14))
        if mode == "swat"
        else 0.0
    )
    if mode == "slumber":
        low = 0.31 * ease(age, 0, 0.79)
    pin = mode == "pin"
    curl = 0.25 * ease(age, 0.0, 0.46) if mode == "windup" else 0.0
    hurt = max(
        bell(a.hit, 0.064, 0.102), bell(age, 0.09, 0.167) if mode == "hurt" else 0.0
    )
    drink = (
        (0.979 + 0.021 * sin(4 * p)) * ease(age, 0.0, 0.69)
        if mode in ("drink", "feed")
        else 0.0
    )
    call = bell(age, 0.42, 0.334) if mode == "call" else 0.0
    spit = bell(age, 0.342, 0.126) if mode == "spit" else 0.0
    charge = 1.0 if mode in ("charge", "batter") else 0.0
    if mode == "batter":
        strike = bell(age, 0.433, 0.119)
    if mode == "alarm":
        call = bell(age, 0.391, 0.277)
    still = 1.0 - dead
    breath = sin(p * (2.19 if quad else 3.81)) * still
    sway = 0.023 * stride * sin(step) * (1.0 - dead)
    pinch = 0.68 + 0.165 * sin(10.1 * age) if pin else 0.0
    bow = (
        low
        + curl
        + 0.107 * strike
        + 0.38 * float(pin)
        + (0.09 if quad else 0.157) * drink
        + 0.079 * hurt
    )
    roll = 0.028 * sin(step) * stride + 0.137 * hurt + 0.089 * pinch * sin(8.0 * age)
    banking = max(-.19,min(.19,getattr(a,"bank_turn",0.)*.046))*stride*(1.-dead)
    roll -= banking
    weak = getattr(a,"wounded_side",1 if a.uid%2 else -1)
    limp = 0.
    if 0<a.hp<.46*getattr(a,"full",getattr(a,"normal_hp",0)):
        limp=max(0.,sin(step+(pi if weak>0 else 0)))*stride
        roll += .12 * weak * limp
        bow += .053 * limp
    pitch = (
        0.023 * breath
        + 0.08 * run
        + 0.105 * charge
        + 0.22 * pinch
        + 0.17 * strike
        + (0.12 if quad else 0.27) * drink
        - 0.082 * call
        - 0.15 * hurt
    )
    offset = h * (0.018 * breath + 0.044 * stride * sin(2 * step - 0.39) - bow)
    death = 0.254 if not quad else 0.48 if long else 0.648
    offset = offset * (1.0 - dead) + (death - 1.0) * dead * h
    pelvis = T(
        sway * h, offset, h * (0.096 * strike + 0.034 * spit - 0.295 * pinch)
    ) @ at(
        Z(dead * 1.44 + roll * still)
        @ X(pitch * still)
        @ Y(0.064 * stride * cos(step)),
        j[0],
    )
    m = np.empty((32, 4, 4))
    m[:] = pelvis
    m[1] = pelvis @ at(
        np.diag([1 + 0.025 * breath, 1 + 0.019 * breath, 1.0, 1.0]), j[1]
    )
    reach = drink_bends.get(a.kind, 0.49 if quad else 1.26)
    tilt = (
        0.047 * breath
        + 0.033 * sin(step * 2.0) * stride
        + 0.29 * low
        - 0.54 * curl
        + reach * drink
        + 0.39 * strike
        + 0.85 * pinch
        - 0.18 * jump
        - 0.235 * call
        - 0.23 * hurt
        + 0.177 * spit
        + charge * (0.19 if quad else -0.015)
    ) * still
    scan = (
        still
        * (0.18 * sin(p * 1.36) + 0.067 * sin(p * 2.51))
        * (1.0 - 0.82 * stride)
        * (1.0 - pinch)
        * (1.0 - call)
    )
    neck_turn, tail_turn = wallguard.bend(
        a, a.kind, t, a.x, a.y, a.z, a.yaw, getattr(a, "_gone", ())
    )
    if not pin:
        if t<getattr(a,"look_until",-1) and mode not in ("attack","spring","charge","spit","windup","pounce","swat"):
            gaze = (a.gaze-a.yaw+pi)%(2*pi)-pi
            scan = scan*.27 + max(-.69,min(.69,gaze)) * still * ease(a.look_until-t,0,.25)
        scan += neck_turn * still
    ops = []
    def joint(index, parent, kind, first, second=0.):
        if chain_kernel is not None:
            ops.append((index,parent,kind,cos(first),sin(first),
                        second if kind==2 else cos(second),sin(second)))
            return
        if kind==0:
            rotation=Y(first) @ X(second)
        elif kind==1:
            rotation=X(first) @ Z(second)
        else:
            rotation=Y(first) @ np.diag([1.,second,1.,1.])
        m[index]=m[parent] @ at(rotation,j[index])

    fractions=(.56,.27,.13,.04) if long and drink else (.18,.27,.32,.23)
    for i,fraction in enumerate(fractions,2):
        joint(i,0 if i==2 else i-1,0,fraction*scan,tilt*fraction)
    joint(5,5,1,
          -(0.49 + 0.31 * drink * long) * tilt
          + 0.051 * sin(p * 2.137) * still
          - 0.069 * stride + 0.087 * pinch,
          0.086 * sin(p * 2.21) * still + 0.31 * hurt)
    yawn = (
        0.029
        + 0.024 * breath
        + 0.54 * call
        + 0.54 * spit
        + 0.29 * run
        + 0.47 * strike
        + 0.38 * jump
        + 0.38 * pinch
        + 0.11 * drink
        + curl
    ) * still + 0.18 * dead
    joint(6,5,1,min(.85,yawn))
    shut = max(bell(p % 3.72, 0.29, 0.049), dead, hurt)
    joint(7,5,2,0.,1.-.917*shut)
    expand = 0.0
    if dilo:
        expand = (
            1.0
            - max(
                call,
                spit,
                ease(age, 0.0, 0.33)
                if mode in ("windup", "attack", "charge", "spit")
                else 0.14 + 0.09 * breath,
            )
        ) * 1.163
    for i, side in enumerate((-1, 1), 8):
        joint(i,5,2,expand*side,1.-.67*expand)
    for idx in range(10,17):
        k=idx-10
        joint(idx,0 if idx==10 else idx-1,0,
              (0.049 * sin(2*p-k*.75) + .091*stride*sin(step-k*.43))*still
              + (tail_turn*still+banking*1.63)*(.28,.24,.18,.13,.09,.05,.03)[k]
              + swat*getattr(a,"swing_side",1)*.249 - dead*.012,
              -pitch*.20+.037*sin(1.85*p-k*.37)*still-.063*low-.048*pinch)
    for i, side in enumerate((-1.0, 1.0)):
        for front in range(1 + int(quad)):
            b = 25 + 3 * i if front else 17 + 4 * i
            idx = b + (2 if front else 3)
            q = step + i * pi + front * pi * 0.63
            start = transform(pelvis, j[b])
            goal = j[idx].astype(float)
            # Sawtooth stance motion, eased swing over each planted foot.
            cycle = (q / (2 * pi)) % 1.0
            back = 0.452 - 0.09 * run
            u = max(0.0, (cycle - back) / (1.0 - back))
            stride_len = min(0.47 * h, _stride[a.kind] * back * 0.50)
            goal[2] += (
                (1.0 - 2.0 * cycle / back if cycle < back else -cos(pi * u))
                * stride_len
                * stride
            )
            goal[1] += h * (0.127 + 0.12 * run - 0.065 * quad) * sin(pi * u) * stride
            if limp and side==weak and not front:
                goal[1]+=limp*.078*h
                goal[2]-=limp*.086*h
            if jump:
                goal += h * np.array(
                    [side * 0.09, 0.255 + 0.077 * side, 0.401 + 0.096 * side]
                )
            elif pin:
                goal += h * np.array([side * 0.158, 0.0, 0.143 + 0.168 * side])
            elif detail and a.y > 0.0 and a.perch is None:
                x = a.x + goal[0] * cos(a.yaw) + goal[2] * sin(a.yaw)
                z = a.z + goal[2] * cos(a.yaw) - goal[0] * sin(a.yaw)
                goal[1] += min(0.22, max(-0.22, max(0, ground(x, z)) - a.y))
            goal = goal * (1.0 - dead) + transform(pelvis, j[idx]) * dead
            bnd = 0.0 if quad else 0.36 * stride * sin(q) - 0.23 * low + 0.39 * jump
            legs(
                m,
                j,
                b,
                start,
                goal,
                quad,
                front,
                bnd,
                0.46 * stride * sin(2 * pi * u) + 0.14 * jump,
            )
            if dead:
                m[b:idx+1] = (1. - dead)*m[b:idx+1] + dead*pelvis
        if not quad:
            b = 25 + i * 3
            extend = 0.55 * strike + 0.73 * float(jump) + 0.24 * pinch + 0.21 * curl
            joint(b,0,1,-.18*stride*sin(q)-extend,
                  side*(.021*breath+.21*extend+.085*stride))
            joint(b+1,b,1,.082*breath+.15*stride*cos(q)-extend*.44)
            joint(b+2,b+1,1,-.07*sin(p*4.76)-.19*extend)
    if chain_kernel is not None:
        chain_kernel(m, j, np.asarray(ops,dtype="f8"))
    if dead > 0.0:
        # Keep the neck, tail tip and feet resting on the terrain as the hip rolls.
        for i0 in (
            2,
            3,
            4,
            5,
            10,
            11,
            12,
            13,
            14,
            15,
            16,
            17,
            18,
            19,
            20,
            21,
            22,
            23,
            24,
            25,
            26,
            27,
            28,
            29,
            30,
        ):
            pt = transform(m[i0], j[i0])
            floor = (
                0.14 * h
                if i0 == 5
                else max(0.025, 0.13 - 0.016 * (i0 - 10)) * h
                if 10 <= i0 <= 16
                else 0.06 * h
            )
            amount = max(0.0, floor - pt[1])
            if i0 == 5:
                m[5:10, 1, 3] += amount
            else:
                m[i0, 1, 3] += amount
    return (T(a.x, a.y, a.z) @ Y(a.yaw) @ m).transpose(0, 2, 1).astype("f")


def update(a, t, distance):
    # Interpolate mode changes in local space. Foot and neck placement are
    # independent of camera motion and remain identical in the reflection.
    previous = getattr(a, "_bones_stamp", -100.0)
    if previous == t:
        return
    settled = a.mode == "dead" and a.age > 1.04
    if settled and getattr(a, "_settled", False):
        return
    if (
        distance > 23.0
        and previous < t
        and t - previous < (0.08 if distance > 46 else 0.036)
        and not settled
    ):
        return
    a._settled = settled
    pose_now = pose(a, t, distance < 18.0)
    if getattr(a, "_lastmode", None) != a.mode:
        a._from = None
        if 0.0 < t - previous < 0.094:
            a._from = a._bones.copy()
            a._from[:, 3, :3] -= a._xyz
            a._from_yaw = a._draw_yaw
            a._turn_blend = 0.0
        a._lastmode = a.mode
    a._xyz = (a.x, a.y, a.z)
    a._draw_yaw = a.yaw
    if a._from is not None:
        time = (
            0.088
            if a.mode in ("pounce", "pin", "hurt", "clutch")
            else 0.214
            if a.mode in ("walk", "idle", "hide", "stalk")
            else 0.151
        )
        if a.age < time:
            u = ease(a.age, 0.0, time)
            # Blending opposite world headings would flatten a turning
            # animal mid-stride. Rotate both poses to a common heading
            # about the moving root, then interpolate the articulation.
            # Keep the turn direction continuous across the +/- pi seam.
            a._turn_blend += rot(a.yaw - a._from_yaw - a._turn_blend)
            delta = a._turn_blend
            origin = np.asarray(a._xyz, dtype="f")
            prev = a._from
            pose_now[:, 3, :3] -= origin
            if abs(delta) > 0.04:
                prev = prev @ Y(u * delta).T.astype("f")
                pose_now = pose_now @ Y((u - 1.0) * delta).T.astype("f")
            pose_now = prev * (1.0 - u) + pose_now * u
            pose_now[:, 3, :3] += origin
            a._draw_yaw = a._from_yaw + u * delta
        else:
            a._from = None
    a._bones = pose_now
    a._bones_stamp = t
