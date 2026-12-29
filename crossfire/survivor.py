"""A metre-scale articulated survivor. All joints transform a shared skinned mesh."""

import numpy as np
import armory
from math import pi, sin, cos, sqrt, atan2, hypot, exp
from land import ground
from geometry import cross3
from geometry import ROOT, T, X, Y, Z, eye, at, ease, bell, curve, unit, turn
from sim import toward, clamp, damp, CAST, FLIGHT, BURN, SWIM_DEPTH, WADE_DEPTH
from drivefire import flare_position

with np.load(ROOT / "ranger.npz") as data:
    mesh = data["verts"]
    triangles = data["faces"]
    names = data["names"].tolist()

# Foot plant, trailing toe, heel recovery and the swing under the knee.
zstep = curve(
    [
        (0, -0.292),
        (0.143, 0),
        (0.30, 0.339),
        (0.416, 0.47),
        (0.55, 0.383),
        (0.685, 0.108),
        (0.784, -0.145),
        (0.90, -0.383),
        (1, -0.292),
    ]
)
ystep = curve(
    [
        (0, 0.101),
        (0.148, 0.092),
        (0.24, 0.114),
        (0.31, 0.192),
        (0.435, 0.357),
        (0.535, 0.424),
        (0.622, 0.357),
        (0.748, 0.205),
        (0.87, 0.156),
        (1, 0.101),
    ]
)
toe = curve(
    [
        (0, 0.19),
        (0.095, 0.0),
        (0.19, -0.049),
        (0.3, -0.64),
        (0.447, -1.26),
        (0.57, -1.04),
        (0.734, -0.55),
        (0.885, 0.143),
        (1, 0.19),
    ]
)


def point(M, p):
    return M[:3, :3] @ p + M[:3, 3]


def mapped(origin, target, r):
    return T(*target) @ r @ T(*(-origin))


def blend(a, b, v):
    return a * (1 - v) + b * v


def frame(direction, right):
    y = -unit(direction)
    z = unit(cross3(right, y))
    x = cross3(y, z)
    m = eye()
    m[:3, :3] = np.array([x, y, z]).T
    return m


def wrap(x):
    return (x + pi) % (2 * pi) - pi


def track(g, dt):
    """Rotate toward travel or a cast without coupling idle facing to the camera."""
    if g.dive_depth:
        # Pitch the whole body toward the direction of travel, including a
        # straight descent. While aiming, follow the sights instead.
        vertical = atan2(g.swim_vy, max(0.66, hypot(g.vx, g.vz)))
        tilt = blend(0.77 * vertical, 0.74 * g.elev, g.swim_brace)
        g.swim_tilt = damp(getattr(g, "swim_tilt", 0.0), tilt, 6.0, dt)
    else:
        g.swim_tilt = 0.0
    if g.climb:
        goal = atan2(g.climb[2], -g.climb[3])
        rate = 16.0
    elif g.dodging:
        goal = atan2(g.roll[0], -g.roll[1])
        rate = 23.0
    elif g.t - g.lastthrow < CAST + 0.22:
        goal = g.throwdir
        rate = 14.0
    elif armory.focus(g):
        goal = g.pan
        rate = 27.0
    elif hypot(g.vx, g.vz) > 0.31 and g.walk > 0.045:
        goal = atan2(g.vx, -g.vz)
        rate = 12.4
    elif g.interacting >= 0:
        from sim import BREAKERS, LIFT

        x, z = (*BREAKERS, LIFT)[g.interacting]
        goal = atan2(x - g.x, g.z - z)
        rate = 9.0
    else:
        goal = g.facing
        rate = 0.0
    g.facing = toward(g.facing, goal, rate * dt)
    g.handle = damp(g.handle, float(g.interacting >= 0), 8.0, dt)


def rung_target(g, side, hand):
    # Alternate every other rung. During stance the grip is held in the
    # ladder's own coordinate system while the hips travel past it.
    x, z, dx, dz, top, _ = g.climb
    phase = (g.floor - top + (0.30 if side > 0 else 0.0)) % 0.60
    swing = ease(phase, 0.308, 0.60)
    free = sin(pi * swing)
    height = g.floor - phase + 0.30 + 0.60 * swing
    if hand:
        height += 1.50
        rail = ease(height, top - 0.09, top + 0.49)
        width = side * (0.229 + 0.291 * rail)
        y = min(top + 1.046, height)
        # Grip the kickout posts at the lip of the platform.
        inset = 0.031 * (1.0 - rail) + 0.086 * free
        return np.array([x - dz * width - dx * inset, y, z + dx * width - dz * inset])
    return np.array(
        [
            0.159 * side,
            min(top, height) - g.floor + 0.121 + 0.046 * free,
            -0.252 + 0.154 * free,
        ]
    )


def paddle(chest, root, side, phase, t, effort, dive):
    """Scull in place, then alternate a submerged pull and bent-elbow recovery."""
    a = phase + (pi if side < 0 else 0)
    pull, reach = sin(a), cos(a)
    recovery = max(0.0, -pull)
    scull = sin(3.6 * t + side * 0.53)
    upper = blend(
        np.array([side * (0.72 + 0.12 * scull), -0.27, -0.28 + 0.28 * scull]),
        np.array([side * (0.29 + 0.45 * recovery), -0.73 * pull, -reach]),
        effort,
    )
    lower = blend(
        np.array([side * (0.39 - 0.36 * scull), -0.23 + 0.18 * scull, -0.83]),
        np.array([side * (0.13 + 0.48 * recovery), -0.34 - 0.54 * pull, -cos(a + 0.58)]),
        effort,
    )
    if dive:
        # Underwater both arms sweep outward together, then fold under the
        # shoulders and extend forward. No over-water recovery stroke.
        sweep, extend = sin(phase), cos(phase)
        wide = 0.5 + 0.5 * sweep
        push = np.array(
            [side * (0.31 + 0.64 * wide), 0.09 + 0.82 * extend, -0.35 + 0.19 * sweep]
        )
        glide = np.array(
            [side * (-0.08 + 0.65 * sweep), 0.52 + 0.46 * extend, -0.29 + 0.38 * sweep]
        )
        sculling = np.array([side * (0.71 + 0.13 * scull), 0.24, -0.28])
        relaxed = np.array([side * 0.14 * scull, 0.8, -0.34 - 0.2 * scull])
        upper = blend(upper, blend(sculling, push, effort), dive)
        lower = blend(lower, blend(relaxed, glide, effort), dive)
    # Hold the direction in the swimmer's heading as the chest rolls.
    local = chest[:3, :3].T @ root[:3, :3]
    return unit(local @ upper), unit(local @ lower)


def pose(g):
    t = g.t
    elapsed = t - g.lastroll
    r = ease(elapsed, 0.01, 0.12) * (1.0 - ease(elapsed, 0.485, 0.68))
    roll = ease(elapsed, 0.07, 0.59)
    tuck = ease(elapsed, 0.063, 0.248) * (1 - ease(elapsed, 0.419, 0.632))
    walk = min(1.0, g.walk * 1.2) * (1 - r)
    sprint = g.run * walk
    a = t - g.lastthrow
    if armory.active(g):
        a = min(a, g.smoke_age * CAST / 0.40)
    wind = ease(a, 0, 0.235) * (1.0 - ease(a, 0.27, CAST + 0.006))
    cast = ease(a, 0.205, CAST) * (1.0 - ease(a, CAST + 0.055, CAST + 0.407))
    follow = ease(a, CAST - 0.025, CAST + 0.141) * (
        1.0 - ease(a, CAST + 0.16, CAST + 0.432)
    )
    rearm = (
        0.0
        if armory.active(g)
        else bell(t - g.release, BURN - 0.06, 0.226)
        if g.release > 0
        else 0.0
    )
    hurt = bell(t - g.lasthit, 0.164, 0.172)
    phase = g.pace
    swim = ease(-g.floor, WADE_DEPTH, SWIM_DEPTH) if not (
        g.ride or g.pinned or g.captured or g.climb
        or (g.recovery and not getattr(g.recovery, "marine", False))
    ) else 0.0
    brace = g.swim_brace
    effort = min(1.0, g.walk * 2.45) * (1.0 - 0.76 * brace)
    dive = ease(g.dive_depth, 0.0, 0.53)
    if dive:
        effort = max(effort, dive * min(1.0, abs(g.swim_vy) / 1.8))
    fatigue = max(0.,1.-g.stamina)
    breathe = sin(t * 3.04) + fatigue * .73 * sin(t*5.38-.53)
    recoil = min(.18, abs(g.recoil))
    gait = sin(phase + 0.37)
    stride = cos(phase - 0.94)
    compression = -0.044 * cos(2 * phase - 1.604)
    idle = 0.872 - 0.30 * g.crouch + 0.008 * breathe + 0.007 * sin(1.81 * t)
    hipheight = blend(idle, 0.853 + compression + 0.044 * sprint, walk)
    pain = ease(g.hp, 36.0, 12.0) * walk * (1.0 - r)
    limp = pain * (0.5 + 0.5 * sin(phase))
    hipheight -= 0.078 * limp
    hipheight += 0.049 * wind - 0.047 * follow - 0.088 * hurt
    # Fold into a shoulder roll and lift the hips as the pack skims the water.
    hipheight = blend(hipheight, 0.404 + 0.298 * bell(elapsed, 0.301, 0.093), r)
    airborne = ease(-g.vertical, 0.9, 4.0)
    landing = bell(t - g.fall_hit, 0.12, 0.135)
    hipheight -= 0.29 * landing
    grip = g.grip
    rung = g.climb_phase
    hipheight -= 0.231 * g.crouch * walk
    hipheight = blend(hipheight, 0.79 + 0.036 * sin(2 * rung), grip)
    trim = 0.0
    if swim:
        bob = 0.023 * blend(sin(t * 3.6), cos(2.0 * phase), effort)
        depth = blend(0.48 - 0.14 * effort, 0.18, brace)
        if dive:
            depth = blend(depth, 0.14, dive) + g.dive_depth
            clearance = -ground(g.x, g.z) - depth
            tilt = getattr(g, "swim_tilt", 0.0) * ease(clearance, 0.36, 1.15)
            tilt *= ease(depth, 0.40, 1.05)
            trim = dive * (-1.34 - 0.11 * effort + tilt + 0.035 * cos(phase))
        hipheight = blend(hipheight, -g.floor - depth + bob, swim)
    saddle=getattr(g,"saddle",0.)
    if saddle:
        hipheight = .86 + saddle
    tumble = -2 * pi * roll
    root = (
        T(g.x, hipheight + g.floor, g.z)
        @ Y(-g.facing)
        @ Z(-0.245 * r)
        @ X(tumble + trim)
        @ T(0, -0.93, 0)
    )
    sway = 0.024 * walk * gait + 0.011 * sin(t * 2.1) * (1 - walk)
    hip = (
        root
        @ T(sway, 0.0, 0.0)
        @ at(
            Y(-0.143 * stride * walk * (1 - swim)) @ Z(0.058 * walk * gait + 0.026 * sin(t)),
            np.array([0, 0.93, 0]),
        )
    )
    D = {"hip": hip}
    lean = (
        -0.236
        - 0.121 * g.crouch
        - 0.095 * sprint
        + 0.028 * breathe
        + 0.26 * hurt
        - 0.32 * tuck
        + 0.105 * wind
        - 0.23 * follow
    )
    twist = (
        0.226 * stride * walk
        - 0.075 * sin(t * 1.35)
        - 0.67 * wind
        + 0.59 * cast
        + 0.18 * follow
    )
    lean = blend(lean, -0.112 + 0.047 * cos(2 * rung), grip)
    twist = blend(twist, 0.139 * sin(rung), grip)
    twist = blend(twist, -0.37, r)
    bend = 0.043 * sin(t * 1.484) + 0.048 * gait * walk + 0.22 * r - 0.083 * cast
    lean -= limp * 0.098
    bend += limp * 0.135
    sight = getattr(g, "raise_weapon", 0.0) * (1.0 - r) * (1.0 - grip)
    twist = blend(twist, 0.23, sight)
    lean += (1.-grip)*(1.-r)*(.33*recoil-.038*fatigue-.021*sprint*sin(phase*2.-.36))
    bend += .028*grip*sin(rung-.51)+.038*sprint*sin(phase-.63)+.026*limp
    if swim:
        pitch = blend(-0.29 - 0.66 * effort, -0.08 + 0.33 * recoil, brace)
        pitch = blend(pitch, -0.053 + 0.037 * sin(phase) + 0.22 * recoil, dive)
        lean = blend(lean, pitch, swim)
        twist = blend(twist, blend(-0.26 * sin(phase) * effort, 0.23, brace), swim)
        bend = blend(bend, -0.13 * sin(phase) * effort, swim)
    D["spine"] = hip @ at(
        X(lean * 0.61) @ Y(twist * 0.46) @ Z(bend * 0.56), np.array([0, 0.989, 0])
    )
    D["chest"] = D["spine"] @ at(
        X(lean * 0.39) @ Y(twist * 0.54) @ Z(bend * 0.44), np.array([0, 1.206, 0])
    )
    chest = D["chest"]
    D["pack"] = (
        chest
        @ T(0, 0.009 * cos(phase * 2 - 0.8) * walk - 0.126 * swim, 0.004 - 0.04 * swim)
        @ at(
            X(0.024 * walk * cos(phase * 2 + 0.4) - 0.043 * r)
            @ Z(-0.045 * walk * gait),
            np.array([0, 1.383, 0.117]),
        )
    )
    target = atan2(g.dx - g.x, g.z - g.dz)
    glance = clamp(wrap(target - g.facing), -0.6, 0.6) * (1.0 - walk) * 0.71
    glance = (glance + 0.062 * sin(1.84 * t) - 0.86 * twist) * (1.0 - r)
    glance *= 1.0 - grip
    glance = blend(glance, -twist, sight)
    if swim:
        glance = blend(glance, -twist + 0.16 * cos(phase) * effort, swim)
    # Lift the chin out of the prone posture without double-counting aim pitch.
    look = sight * g.elev * (1.0 - 0.7 * dive) + dive * (0.93 + 0.17 * brace)
    D["neck"] = chest @ at(
        X(0.45 * look - lean * 0.44 - 0.26 * r) @ Y(glance * 0.35),
        np.array([0, 1.43, 0]),
    )
    D["head"] = D["neck"] @ at(
        Y(glance * 0.65)
        @ X(
            0.48 * look - lean * 0.54 + 0.07 - 0.52 * r + 0.045 * sin(t * 2.3)
        )
        @ Z(-bend * 0.43),
        np.array([0, 1.531, -0.014]),
    )
    D["pony"] = D["head"] @ at(
        Y(0.141 * walk * sin(phase - 0.25) + 0.05 * sin(2.66 * t))
        @ X(
            0.073 * walk * sin(2.0 * phase - 0.52)
            - 0.083 * r
            - 0.042 * wind
            + 0.022 * sin(3.7 * t)
        ),
        np.array([0.0, 1.635, 0.098]),
    )
    blink = max(bell(t % 6.35, 2.027, 0.047), bell(t % 6.35, 5.31, 0.053), 0.87 * r)
    D["eyes"] = D["head"] @ at(
        np.diag([1.0, 1.0 - blink * 0.957, 1.0, 1.0]), np.array([0, 1.62, 0])
    )
    D["jaw"] = D["head"] @ at(
        X(-.036*(hurt+fatigue*.68)*(.63+.37*sin(t*5.38))), np.array([0.,1.592,-.024])
    )
    # The floor already includes piers, bridge spans and upper storeys. Only
    # sample terrain under each boot when the character stands on that terrain.
    planted = not (g.climb or g.dodging or swim or saddle or airborne or g.ride)
    on_soil = planted and abs(ground(g.x, g.z) - g.floor) < 0.025
    forward, lateral = 1.0, 0.0
    if planted and walk and armory.focus(g):
        # While aiming, the chest tracks the sights independently of travel.
        speed = hypot(g.vx, g.vz)
        if speed > 0.15:
            sn, cs = sin(g.facing), cos(g.facing)
            forward = (g.vx * sn - g.vz * cs) / speed
            lateral = (g.vx * cs + g.vz * sn) / speed
    for s, side in ((1, "R"), (-1, "L")):
        thigh, calf, foot = side + "thigh", side + "calf", side + "foot"
        hh = np.array([s * 0.094, 0.93, 0.0])
        kn = hh.copy()
        kn[1] = 0.519
        ank = hh.copy()
        ank[1] = 0.104
        h = point(hip, hh)
        u = (phase / (2 * pi) + (0.5 if s < 0 else 0)) % 1.0
        target_ankle = np.array(
            [
                s * blend(0.198, 0.103, walk),
                blend(0.134, ystep(u) + 0.049 * sprint * sin(pi * u) ** 2, walk),
                blend(
                    (0.136 - 0.392 * g.crouch) * s, zstep(u) * (1 + 0.14 * sprint), walk
                ),
            ]
        )
        if lateral or forward < 0:
            step = zstep(u) * walk
            # Widen the sidestep stance before bringing in the trailing foot.
            # The two soles need at least 13 cm of clearance at mid-stride.
            sideways = -step * lateral
            target_ankle[0] += s * 0.062 * abs(lateral) * walk
            target_ankle[0] += sideways * (0.23 if s * sideways < 0 else 0.75)
            target_ankle[2] += (forward - 1) * step * (1 + 0.14 * sprint)
            target_ankle[1] -= (
                min(0.12, max(0.0, ystep(u) - 0.115) * 0.4) * walk * abs(lateral)
            )
        if s > 0:
            target_ankle[1] = blend(target_ankle[1], 0.109, pain * 0.57)
            target_ankle[2] *= 1.0 - pain * 0.26
        target_ankle[1] += 0.018 * wind * s
        target_ankle[2] *= 1.0 - 0.31 * g.crouch
        target_ankle = blend(
            target_ankle,
            np.array([s * 0.185, 0.234 - 0.102 * s, 0.07 + 0.15 * s]),
            airborne,
        )
        if grip:
            target_ankle = blend(target_ankle, rung_target(g, s, False), grip)
        # In the roll the leading knee tucks to the chest and the other trails.
        q = ease(elapsed, 0.085, 0.24) * (1.0 - ease(elapsed, 0.431, 0.605))
        tucktarget = np.array(
            [
                s * 0.164,
                hipheight - 0.454 + 0.295 * q + 0.093 * s * sin(roll * 2 * pi),
                0.031 + 0.107 * s + 0.184 * q,
            ]
        )
        target_ankle = blend(target_ankle, tucktarget, r)
        if saddle:
            target_ankle=np.array([s*.58,hipheight-.51,-.021])
        if swim:
            kick = s * blend(sin(3.6 * t), sin(3.0 * phase), effort)
            fins = np.array([
                s * (0.18 - 0.061 * effort),
                hipheight - 0.61 + 0.36 * effort + 0.13 * kick,
                0.21 + 0.5 * effort + 0.08 * kick,
            ])
            if dive:
                # Flutter from the hip, with a slightly delayed bend at the knee.
                kick = s * blend(sin(3.6 * t), sin(2 * phase), effort)
                trail = np.array(
                    [
                        0.132 * s,
                        hipheight - 0.776 + 0.023 * s * cos(2 * phase - 0.45),
                        0.093 + (0.09 + 0.15 * effort) * kick,
                    ]
                )
                fins = blend(fins, trail, dive)
            target_ankle = blend(target_ankle, fins, swim)
        toe_pitch = walk * toe(u) * (0.25 + 0.75 * max(0.0, forward))
        if planted:
            # The boot sole is 13.45 cm below the ankle in the bind pose.
            # Roll over the ball of the foot on push-off and heel on contact.
            sole = 0.134 * cos(toe_pitch) + (0.08 if toe_pitch > 0 else -0.17) * sin(
                toe_pitch
            )
            target_ankle[1] = max(target_ankle[1], sole)
        to = point(root, target_ankle + np.array([0.0, 0.93 - hipheight, 0.0]))
        if on_soil:
            to[1] += clamp(ground(to[0], to[2]) - g.floor, -0.14, 0.19)
        dirn = unit(to - h)
        distance = clamp(np.linalg.norm(to - h), 0.186, 0.82594)
        to = h + distance * dirn
        mid = (0.411**2 - 0.415**2 + distance**2) / (2 * distance)
        pole = root[:3, :3] @ np.array(
            [s * (0.11 + 0.28 * r + 0.16 * (1.0 - walk)), 0.16 * tuck, -1.0]
        )
        knee = (
            h
            + dirn * mid
            + sqrt(max(0.00001, 0.411**2 - mid * mid))
            * unit(pole - dirn * (dirn @ pole))
        )
        for nm, bindpt, src, dst in ((thigh, hh, h, knee), (calf, kn, knee, to)):
            down = root[:3, :3] @ np.array([0.0, -1.0, 0.0])
            rot = turn(down, dst - src) @ root
            rot[:3, 3] = 0.0
            D[nm] = mapped(bindpt, src, rot)
        foot_yaw = -s * 0.167 * (1 - walk) - 0.32 * lateral * walk
        rot = root @ Y(foot_yaw) @ X(blend(toe_pitch, -1.08, r))
        if swim:
            point_toes = blend(0.74 + 1.59 * effort, 1.12 - 0.22 * kick, dive)
            rot = rot @ X(-swim * point_toes - dive * walk * toe(u))
        rot[:3, 3] = 0
        D[foot] = mapped(ank, to, rot)
        # Reversible shoulder swing with a flexing elbow and a separately animated wrist.
        shoulder = np.array([s * 0.183, 1.395, 0.0])
        elbow = np.array([s * 0.243, 1.104, 0.0])
        wrist = np.array([s * 0.276, 0.853, 0.0])
        swing = -s * stride
        upper = np.array(
            [
                s * 0.337,
                -0.903,
                (0.24 - 0.43 * g.crouch) if s > 0 else (-0.124 - 0.48 * g.crouch),
            ]
        )
        lower = (
            np.array(
                [
                    s * 0.297 + 0.39 * g.crouch,
                    0.142 + 0.09 * breathe + 0.222 * g.crouch,
                    -0.958,
                ]
            )
            if s > 0
            else np.array([-0.154, -0.643, -0.735])
        )
        aa = -0.214 + 0.809 * swing
        uf = aa + 1.29 + 0.175 * sprint
        upper = blend(upper, np.array([s * 0.26, -cos(aa), -sin(aa)]), walk)
        lower = blend(lower, np.array([s * 0.044, -cos(uf), -sin(uf)]), walk)
        wristflex = 0.134 - 0.296 * walk * swing
        if s > 0:
            upper = blend(upper, np.array([0.83, -0.14, 0.59]), wind)
            lower = blend(lower, np.array([0.31, 0.891, 0.39]), wind)
            upper = blend(upper, np.array([0.50, 0.31, -0.82]), cast)
            lower = blend(lower, np.array([-0.033, 0.276, -0.962]), cast)
            upper = blend(upper, np.array([0.205, -0.44, -0.868]), follow)
            lower = blend(lower, np.array([-0.455, -0.19, -0.838]), follow)
            upper = blend(upper, np.array([0.366, -0.928, 0.304]), rearm)
            lower = blend(lower, np.array([-0.201, -0.89, 0.409]), rearm)
            wristflex += 0.19 * wind - 0.44 * cast - 0.139 * follow - 0.315 * g.crouch
        else:
            upper = blend(upper, np.array([-0.46, -0.46, -0.778]), wind)
            lower = blend(lower, np.array([-0.029, 0.035, -0.97]), wind)
            upper = blend(upper, np.array([-0.573, -0.61, 0.64]), cast)
            upper = blend(upper, np.array([-0.29, -0.438, -0.847]), g.handle)
            lower = blend(
                lower, np.array([0.405, 0.166 + 0.115 * sin(t * 7.0), -0.895]), g.handle
            )
        upper = blend(upper, np.array([s * 0.9, 0.29, -0.25]), airborne)
        lower = blend(lower, np.array([s * 0.36, 0.76, -0.58]), airborne)
        upper = unit(blend(upper, np.array([s * 0.738, -0.571, -0.43]), r))
        lower = unit(blend(lower, np.array([s * 0.315, 0.119, -0.976]), r))
        if g.crouch > 0.001:
            upper = unit(
                blend(
                    upper,
                    np.array([0.34 * s, -0.89, -0.31 - 0.25 * s * gait * walk]),
                    g.crouch,
                )
            )
            lower = unit(blend(lower, np.array([0.27 * s, -0.46, -0.77]), g.crouch))
            wristflex = blend(wristflex, 0.03, g.crouch)
        shp = point(chest, shoulder)
        if swim:
            pull, reach = paddle(chest, root, s, phase, t, effort, dive)
            upper = unit(blend(upper, pull, swim))
            lower = unit(blend(lower, reach, swim))
            wristflex = blend(wristflex, -0.11, swim)
        if grip:
            goal = rung_target(g, -s, True)
            # Match the hand on this side to the opposite foot's phase.
            axis = np.array([-g.climb[3], 0.0, g.climb[2]])
            origin = np.array([g.climb[0], 0.0, g.climb[1]])
            goal -= 2.0 * axis * float((goal - origin) @ axis)
            delta = chest[:3, :3].T @ (goal - shp)
            distance = clamp(np.linalg.norm(delta), 0.139, 0.618)
            line = unit(delta)
            pole = np.array([s * 0.61, -0.84, 0.34])
            along = (0.297**2 - 0.331**2 + distance**2) / (2 * distance)
            joint = line * along + sqrt(max(0.0001, 0.297**2 - along**2)) * unit(
                pole - line * float(line @ pole)
            )
            upper = unit(blend(upper, unit(joint), grip))
            lower = unit(blend(lower, unit(line * distance - joint), grip))
            wristflex = blend(wristflex, -0.14, grip)
        el = shp + chest[:3, :3] @ upper * np.linalg.norm(elbow - shoulder)
        wr = el + chest[:3, :3] @ lower * np.linalg.norm(wrist - elbow)
        for nm, bindpt, end, src, vec in (
            (side + "arm", shoulder, elbow, shp, upper),
            (side + "fore", elbow, wrist, el, lower),
        ):
            bb = frame(end - bindpt, [1.0, 0.0, 0.0])
            pp = frame(vec, [1.0, 0.0, 0.0])
            rot = chest @ pp @ bb.T
            rot[:3, 3] = 0.0
            D[nm] = mapped(bindpt, src, rot)
        rot = chest @ frame(lower, [1.0, 0.0, 0.0]) @ X(wristflex)
        rot[:3, 3] = 0.0
        D[side + "hand"] = mapped(wrist, wr, rot)
        openhand = (
            ease(a, CAST - 0.05, CAST + 0.035)
            * (1.0 - ease(a, CAST + 0.18, CAST + 1.1))
            if s > 0
            else g.handle
        )
        D[side + "finger"] = D[side + "hand"] @ at(
            Z(0.95 * s * openhand), np.array([0.296 * s, 0.79, -0.002])
        )
    D["flare"] = D["Rhand"].copy()
    return D


TIP = np.array([0.266, 0.775, -0.204])


def animate_survivor(g, dt):
    armory.carry(g, dt)
    if getattr(g, "captured", False):
        from tumble import captured

        # Use the incoming pose for the initial recoil and the actual standing
        # pose in the direction of the slide for the recovery.
        incoming = g.facing
        if g.grounded_age >= 0:
            g.facing = pi - g.throw_angle
        base = pose(g)
        g.facing = incoming
        if g.grab_age < 0.245 and not hasattr(g, "_held_from") and hasattr(g, "pose"):
            g._held_from = dict(zip(names, g.pose))
        D = captured(g, base)
    else:
        track(g, dt)
        D = pose(g)
    D = armory.animate(g, D)
    hh = point(D["flare"], TIP)
    if g.active:
        if getattr(g, "originTime", -1) != g.release:
            g.originTime = g.release
            g.origin = (
                g.muzzle.copy()
                if getattr(g, "fire_launch", -100) == g.release
                else hh.copy()
            )
            g.fire_rot = D["flare"].copy()
            g.fire_rot[:3, 3] = 0.0
        u = min(1.0, (g.t - g.release) / g.flare_span)
        land = np.array([g.flare[0], g.flare_y + 0.094, g.flare[1]])
        fl = blend(g.origin, land, u)
        fl[1] += 3.32 * u * (1.0 - u)
        if g.flare_path is not None:
            fl = flare_position(g, g.t - g.release)
        age = max(g.t - g.release - g.flare_span, 0.0)
        fl[1] += 0.086 * abs(sin(age * 18.0)) * exp(-age * 5.0)
        spin = Y(-g.throwdir) @ X(-2 * pi * u) @ Y(g.throwdir) @ g.fire_rot
        rest = Y(-g.throwdir) @ X(-0.226)
        mat = blend(spin, rest, ease(u, 0.812, 1.0))
        D["flare"] = mapped(TIP, fl, mat)
    else:
        fl = hh
    g.lit_flare = (
        g.active
        or (not armory.active(g) and not (g.climb or g.low or g.swimming))
        or (0.0 <= g.t - g.lastthrow < CAST and not g.captured)
    )
    if not g.lit_flare:
        D["flare"] = T(0, -200, 0)
        fl = np.array([g.x, -200.0, g.z])
    g.light = fl
    g.pose = np.stack([D[n] for n in names])
    if getattr(g, "step_pending", None):
        foot = g.step_pending
        g.step_pending = None
        p = point(
            D[foot + "foot"], np.array([0.094 if foot == "R" else -0.094, 0.01, -0.074])
        )
        g.splash(p[0], p[2], 0.269 + 0.078 * g.run)
