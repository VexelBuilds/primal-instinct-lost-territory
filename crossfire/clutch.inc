"""Struggle at the driver's door, applied over the seated animation."""


def clutchDriver(g):
    car, a = g.ride, g.raider
    world = _motorBody(car, g.t)
    seat = np.array(_motor.pilot(car.rig))
    hips, chest, shoulder, jolt, push = species.struggle(a)
    yank = a.yank
    brace = ease(a.age, 0.0, 0.165)
    seated = np.linalg.inv(world) @ g.pose
    d = dict(zip(ranger.names, seated))
    # Legs stay in the footwell until pulled out, then trail the hips.
    turn_body = Y(-1.31 * yank) @ X(0.35 * yank + 0.36 * sin(pi * yank))
    d["hip"] = T(*hips) @ turn_body @ T(0, -0.93, 0)
    for label, side in (("L", -1), ("R", 1)):
        kick = X(0.24 * side * yank * cos(18 * a.age))
        leg = T(*hips) @ turn_body @ kick @ T(*-seat)
        for bone in ("thigh", "calf", "foot"):
            d[label + bone] = leg @ d[label + bone]
    d["spine"] = d["chest"] = d["pack"] = chest
    neck = chest @ at(
        Y(0.69 - 0.25 * push) @ Z(-0.24 + 0.075 * jolt) @ X(-0.26),
        np.array([0.0, 1.52, 0.0]),
    )
    d["neck"] = d["head"] = d["eyes"] = neck
    d["jaw"] = neck @ at(X(-0.134 - 0.11 * jolt), np.array([0.0, 1.59, 0.0]))
    d["pony"] = neck @ at(
        X(0.22 * sin(13.0 * a.age) + 0.36 * yank), np.array([0.0, 1.635, 0.098])
    )
    # Brace the left palm against the muzzle as the jaws bear down on the shoulder.
    palm = shoulder + [-0.32 - 0.07 * push, 0.044 + 0.078 * jolt, -0.112]
    ranger.armory.pose_arm(
        d, -1, palm, Y(1.33) @ X(1.73), np.array([-0.31, -1.0, -0.6])
    )
    # Right hand leaves the wheel for the quick knife counter and during ejection.
    reach = ease(a.strike, 0.0, 0.165) * (1.0 - ease(a.strike, 0.285, 0.49))
    weight = max(yank, reach)
    g.gear_meshes = []
    rim = ranger.point(d["Rhand"], ranger.armory.GRIP)
    target = shoulder + [-0.05 - 0.112 * push, 0.075 + 0.122 * push, -0.239]
    target += np.array([0.45, 0.28 * jolt, -0.09]) * yank
    rot = Y(1.64 * weight) @ X(1.53 - 1.29 * weight) @ Z(-0.66 * push)
    grip = ranger.armory.pose_arm(
        d, 1, rim + (target - rim) * weight, rot, np.array([0.1, -0.81, 0.5])
    )
    if reach > 0.06:
        g.gear_meshes.append((6, world @ T(*grip) @ rot))
    new_pose = np.stack([world @ d[key] for key in ranger.names])
    g.pose = g.pose * (1.0 - brace) + new_pose * brace if brace < 1.0 else new_pose
