"""Mounted weapon and throwing poses, solved in the sprung frame of the car."""

# Times relative to CAST. Move from belt to a compact windup beside the
# shoulder, extend through release, then take the weight out of the wrist.
_castAcross = curve(
    [
        (-0.44, -0.18),
        (-0.32, -0.07),
        (-0.19, -0.21),
        (-0.105, -0.086),
        (0.012, 0.476),
        (0.077, 0.531),
        (0.22, 0.32),
        (0.4, 0.13),
    ]
)
_castHigh = curve(
    [
        (-0.44, -0.23),
        (-0.29, -0.096),
        (-0.18, 0.118),
        (-0.058, 0.216),
        (0.04, 0.124),
        (0.17, -0.101),
        (0.4, -0.074),
    ]
)
_castWide = curve(
    [
        (-0.44, 0.03),
        (-0.29, 0.165),
        (-0.13, 0.329),
        (-0.05, 0.251),
        (0.04, 0.114),
        (0.4, 0.04),
    ]
)


def _seatRotation(a, b, w):
    m = eye()
    m[:3, :3] = ranger.armory.rotation(a[:3, :3], b[:3, :3], w)
    return m


def _seatLegs(d, pelvis):
    """Shift both hip sockets with the twist but keep boots on the pedals."""
    for label, s in (("L", -1), ("R", 1)):
        h = np.array([s * 0.094, 0.93, 0])
        k = np.array([s * 0.094, 0.519, 0])
        ankle = np.array([s * 0.094, 0.104, 0])
        foot = ranger.point(d[label + "foot"], ankle)
        hip = ranger.point(pelvis, h)
        line = unit(foot - hip)
        length = min(0.8259, np.linalg.norm(foot - hip))
        mid = (0.411**2 - 0.415**2 + length**2) / (2 * length)
        bend = np.array([s * 0.15, 1.0, -1.0])
        knee = (
            hip
            + mid * line
            + unit(bend - line * (line @ bend)) * sqrt(max(0.0, 0.411**2 - mid**2))
        )
        for name, start, end, p, q in (
            ("thigh", h, k, hip, knee),
            ("calf", k, ankle, knee, hip + line * length),
        ):
            prev = d[label + name]
            orient = turn(prev[:3, :3] @ (end - start), q - p) @ prev
            d[label + name] = ranger.armory.joint(orient, start, p)
    d["hip"] = pelvis


def _seatTurn(g, d, seat, az, pitch, weight, kick, cast):
    """Pelvis, rib cage and eyes lead each other into the turn."""
    c = g.ride
    age = g.t - g.lastthrow - CAST
    rear = ease(az, 1.57, 2.95)
    lean = ease(az, 0.16, 1.71)
    right = ease(-az, 0.32, 1.62)
    motion = min(1.0, abs(c.speed) / 13.0)
    heave = motion * (0.017 * sin(13.7 * g.t) + 0.023 * c.steer)
    wind = bell(age, -0.172, 0.11) if cast else 0.0
    follow = bell(age, 0.04, 0.112) if cast else 0.0
    lead = 1 if az > 0 else -1
    swivel = clamp(az * 0.765, -1.48, 2.36)
    swivel += lead * (0.32 * follow - 0.31 * wind)
    # The torso clears the upright at the back of the door for a rear shot.
    bank = (
        0.30 * lean
        + 0.27 * rear
        - 0.154 * right
        - 0.048 * c.steer
        + 0.03 * sin(3.6 * g.t)
    )
    tuck = -0.19 - 0.116 * right + 0.116 * kick + 0.11 * wind - 0.135 * follow + heave
    hip = seat + weight * np.array(
        [
            -(0.06 * lean + 0.128 * rear) + 0.058 * right,
            0.04 * rear,
            -0.119 * rear - 0.039 * right,
        ]
    )
    frame = T(*hip)
    pelvis = frame @ Y(0.232 * weight * swivel) @ T(0, -0.93, 0)
    _seatLegs(d, pelvis)
    # Twist mostly above the waist, keeping the base of the spine at the hips.
    sp = (
        frame
        @ Z(bank * weight)
        @ X(tuck * weight - 0.11 * (1.0 - weight))
        @ Y(0.61 * weight * swivel)
        @ T(0, -0.93, 0)
    )
    d["spine"] = sp
    chest = sp @ at(Y(0.39 * weight * swivel), np.array([0.0, 1.201, 0.0]))
    d["pack"] = d["chest"] = chest
    turnhead = clamp(az - swivel, -0.69, 0.89)
    tilt = clamp(pitch * 0.8, -0.64, 0.51) - 0.065 - 0.105 * kick
    look = chest @ at(
        Y(turnhead * weight)
        @ X(tilt * weight + 0.105 * (1 - weight))
        @ Z(-0.18 * bank * weight),
        np.array([0.0, 1.47, 0.0]),
    )
    d["neck"] = d["head"] = d["jaw"] = look
    d["eyes"] = look @ at(
        np.diag([1.0, 1.0 - 0.55 * kick, 1.0, 1.0]), np.array([0.0, 1.62, 0.0])
    )
    d["pony"] = look @ at(
        X(0.115 * sin(9.2 * g.t) + 0.27 * kick - 0.18 * follow)
        @ Y(0.116 * motion * sin(7.5 * g.t)),
        np.array([0.0, 1.635, 0.098]),
    )


def _seatHands(d, seated, side, goal, rot, pole, w):
    label = "L" if side < 0 else "R"
    rim = seated[label + "hand"]
    p = ranger.point(rim, [side * 0.266, 0.775, 0.0])
    return ranger.armory.pose_arm(
        d, side, p + (goal - p) * w, _seatRotation(rim, rot, w), pole
    )


def _seatCast(g, d, seated, body, az):
    rel = g.t - g.lastthrow - CAST
    wind = bell(rel, -0.148, 0.103)
    follow = bell(rel, 0.048, 0.111)
    # Left hand outside the driver's door, right hand through the open
    # windscreen or across the passenger side. The other hand keeps steering.
    if getattr(g, "_castStarted", None) != g.lastthrow:
        g._castStarted = g.lastthrow
        g._castSide = -1 if az > 0.33 else 1
    side = g._castSide
    aim = Y(az)
    shoulder = ranger.point(d["chest"], [side * 0.183, 1.395, 0.0])
    palm = shoulder + aim[:3, :3] @ np.array(
        [side * _castWide(rel), _castHigh(rel), -_castAcross(rel)]
    )
    if side < 0:
        # Out around the B-pillar before straightening the elbow.
        outside = ease(az, 0.37, 1.33) * ease(rel, -0.352, -0.164)
        rear = ease(az, 1.94, 2.86)
        clearance = -0.987 + 0.115 * g.ride.kind
        palm[0] += outside * min(0.0, clearance - 0.085 * rear - palm[0])
        palm[1] -= 0.108 * rear
        palm[2] -= outside * (0.142 - 0.12 * rear)
        palm[2] += outside * rear * min(0.0, 0.414 - 0.084 * g.ride.kind - palm[2])
    rot = (
        aim @ X(0.67 + 0.64 * wind - 0.86 * follow) @ Z(side * (-0.48 + 0.73 * follow))
    )
    reach = ease(rel, -CAST, -0.315) * (1.0 - ease(rel, 0.147, 0.39))
    for s in (-1, 1):
        if s == side:
            grip = _seatHands(
                d, seated, s, palm, rot, np.array([s * 0.85, -1.0, 0.03]), reach
            )
        else:
            _seatHands(d, seated, s, palm, rot, np.array([s * 0.87, -1.0, 0.18]), 0.0)
    hand = d[("L" if side < 0 else "R") + "hand"]
    spread = ease(rel, -0.044, 0.018) * (1.0 - ease(rel, 0.188, 0.34))
    d[("L" if side < 0 else "R") + "finger"] = hand @ at(
        Z(0.96 * side * spread), np.array([side * 0.296, 0.79, -0.002])
    )
    # Use exactly the skinned flare tip as both emitter and ballistic origin.
    flare = (
        T(*grip) @ _seatRotation(eye(), hand, 1.0) @ T(*-np.array(ranger.armory.GRIP))
    )
    g.hand_point = ranger.point(body @ flare, ranger.TIP)
    g.hand_rotation = body @ flare
    g.hand_rotation[:3, 3] = 0.0
    if rel < 0.0 and not g.active:
        d["flare"] = flare
        g.light = g.hand_point.copy()
        g.lit_flare = True


def _seatAim(v):
    # A rear shot uses the open driver's side, including a range of yaw
    # beyond directly aft so small steering corrections cannot flip the pose.
    yaw = math.atan2(-v[0], -v[2])
    if yaw < -2.29:
        yaw += 2 * pi
    return yaw, clamp(math.atan2(v[1], math.hypot(v[0], v[2])), -1.13, 0.99)


def gunnerDriver(g):
    car = g.ride
    body = _motorBody(car, g.t)
    local = body[:3, :3].T
    seat = np.asarray(_motor.pilot(car.rig))
    d = dict(zip(ranger.names, np.linalg.inv(body) @ g.pose))
    seated = d.copy()
    arm = ranger.armory
    origin = seat + [0.0, 0.47, 0.0]
    if getattr(g, "drive_target", None) is not None:
        target = local @ (np.asarray(g.drive_target) - body[:3, 3])
    else:
        target = origin - 40.0 * (local @ (Y(-g.pan) @ X(g.elev))[:3, 2])
    az, pitch = _seatAim(target - origin)
    age = g.shot_age
    cast = g.drive_flare
    # A mouse crossing the rear-passenger shoulder can change which side of
    # the seat offers a clear shot. Keep the sight line on target and rotate
    # the upper body through the change over several simulation frames.
    gap = g.t - getattr(g, "_seatTime", -10.0)
    if 0 < gap < 0.09 and not cast:
        az = g._seatAngle + clamp(az - g._seatAngle, -17.0 * gap, 17.0 * gap)
    g._seatTime, g._seatAngle = g.t, az
    grip = bool(g.clutched and not cast)
    k = g.weapon
    two = k in (2, 3, 4)
    kick = (
        0.0 if cast else 0.72 * bell(age, 0.038, 0.038) + 0.28 * bell(age, 0.085, 0.076)
    )
    weight = clamp(g.draw_blend, 0.0, 1.0)
    if not cast and g.t - getattr(g, "car_throw", -100.0) < 1.45 and g.shot_age > 0.59:
        # Let the casting hand settle before raising the next weapon.
        weight *= (
            ease(g.t - g.lastthrow, 0.84, 0.987)
            if getattr(g, "drive_combat", False)
            else 0.0
        )
    if cast:
        weight = ease(g.t - g.lastthrow, 0.0, 0.172) * (
            1.0 - ease(g.t - g.lastthrow, CAST + 0.091, 0.83)
        )
    g.gear_meshes = []
    g.gun_visible = False
    if grip:
        # Share the struggle rig's exact shoulder target with the raptor.
        hips, chest, shoulder_grip, jolt, _ = species.struggle(g.raider)
        _seatLegs(d, T(*hips) @ T(0, -0.93, 0))
        d["pack"] = d["chest"] = d["spine"] = chest
        neck = chest @ at(
            Y(0.783) @ X(-0.13 - 0.18 * kick) @ Z(-0.242 + 0.086 * jolt),
            np.array([0.0, 1.495, 0.0]),
        )
        d["neck"] = d["head"] = d["eyes"] = d["jaw"] = neck
        d["pony"] = neck @ at(
            X(0.22 * sin(13.0 * g.raider.age)), np.array([0.0, 1.635, 0.098])
        )
    else:
        _seatTurn(g, d, seat, az, pitch, weight, kick, cast)
    if cast:
        _seatCast(g, d, seated, body, az)
    else:
        load = g.load_frac
        cycle = (
            (ease(load, 0.0, 0.23) * (1.0 - ease(load, 0.81, 1.0)))
            if load >= 0
            else 0.0
        )
        swap = 1.0 - ease(abs(g.swap_age - 0.22), 0.0, 0.22)
        aim = Y(az)
        shoulder = ranger.point(d["chest"], [0.0, 1.395, 0.0])
        rear = ease(az, 1.66, 2.96)
        # A short weapon stays in one hand while the left hand holds the wheel.
        # A long weapon pivots about the shoulder and rests on the support hand.
        stock = shoulder + aim[:3, :3] @ np.array(
            [0.122 + 0.077 * rear, 0.023 + 0.032 * sin(g.t * 3.31), -0.022]
        )
        if grip:
            stock = ranger.point(d["chest"], [0.163, 1.4, -0.118])
        yaw, el = _seatAim(target - (stock + [0.0, 0.075, 0.0]))
        swivel = yaw + 0.50 * cycle - 0.44 * swap
        elevation = el + arm.RISE[k] * kick + 0.49 * cycle - 0.79 * swap
        rot = Y(swivel) @ X(elevation) @ Z(-0.066 - 0.16 * kick - 0.62 * cycle)
        reach = (
            (0.301 if two else 0.505)
            - (0.065 if two else 0.104) * kick
            - 0.13 * cycle
            - 0.15 * swap
        )
        if grip:
            reach = min(reach, 0.148 if two else 0.284)
        goal = stock - rot[:3, 2] * reach
        goal[1] -= 0.079 * cycle + 0.275 * swap
        # Clear the steering rim and bring the elbow back under the wrist.
        goal[1] += max(0.0, seat[1] + 0.59 - goal[1]) * (1.0 - ease(abs(az), 0.24, 1.1))
        pole = aim[:3, :3] @ np.array([0.68, -1.0, 0.19])
        right = _seatHands(d, seated, 1, goal, rot @ X(1.39), pole, weight)
        # Fold the weapon in, clear of the dash, as it leaves the holster.
        rot = rot @ X(-0.78 * (1.0 - weight))
        gun = T(*right) @ rot
        pump = bell(age, 0.317, 0.093) if k == 2 else 0.0
        bolt = bell(age, 0.35, 0.104) if k == 4 else 0.0
        rack = bell(load, 0.817, 0.055) if load >= 0 else 0.0
        travel = (
            ease(load, 0.126, 0.376) * (1.0 - ease(load, 0.416, 0.63))
            if load >= 0
            else 0.0
        )
        fore = ranger.point(gun, [-0.016, 0.028, -0.192 + 0.089 * pump])
        palm = rot @ Z(-1.24) @ X(0.33)
        hold = float(two)
        if grip:
            # Brace below the jaw so the shot clears the support hand.
            fore = shoulder_grip + [-0.29, -0.064 + 0.038 * jolt, -0.153]
            palm = Y(1.41) @ X(1.684)
            hold = 1.0
        if cycle:
            fore += cycle * (
                ranger.point(gun, [0.0, -0.083, -0.119 if two else 0.012]) - fore
            )
            fore += travel * (ranger.point(d["hip"], [-0.174, 0.98, -0.171]) - fore)
            palm = rot @ X(0.79)
            hold = max(hold, cycle)
        fore += max(rack, bolt) * (ranger.point(gun, [-0.044, 0.085, 0.018]) - fore)
        support = max(weight, ease(g.raider.age, 0.0, 0.17)) if grip else weight
        left = _seatHands(
            d, seated, -1, fore, palm, np.array([-0.75, -1.0, 0.07]), support * hold
        )
        slide = gun @ T(
            0.0, 0.0, 0.086 * pump if k == 2 else 0.032 * kick + 0.033 * rack
        )
        mag = gun
        if travel > 0.001:
            pin = np.array([0.0, -0.055, -0.108 if two else 0.005])
            mag = arm.joint(
                rot, pin, ranger.point(gun, pin) * (1.0 - travel) + left * travel
            )
        world = body @ gun
        if weight > 0.13:
            g.gear_meshes.append((k, np.stack([world, body @ slide, body @ mag])))
            g.gun_visible = True
        g.muzzle = ranger.point(world, arm.BARREL[k])
        g.ejector = ranger.point(world, [0.032, 0.077, -0.059])
    g.pose = np.stack([body @ d[name] for name in ranger.names])
