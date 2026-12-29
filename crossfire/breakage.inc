"""Deterministic, event-driven structural fracture. Render and reflection use
the same ballistic sample. Keep inactive and settled instances GPU-resident."""

import structures as _sites
from land import BED as _soil, ground as _ground


def _impact_site(key):
    if key == 10:
        x, z = _sites.LOOKOUT[:2]
        return np.array([x, _ground(x, z), z])
    x, z, _, _, _, base, *_ = _sites.TIMBER[key]
    return np.array([x, max(0.0, base), z])


def _hit_location(g, key, fx, fz):
    contact = getattr(g, "contacts", {}).get(key)
    if contact is not None:
        return contact
    if key == _sites.TOWER:
        corners = [
            _sites.locate(_sites.LOOKOUT, u, v)
            for u in (-2.84, 2.84)
            for v in (-1.786, 1.786)
        ]
        return min(corners, key=lambda p: p[0] * fx + p[1] * fz)
    if key == _sites.FENCE:
        return 0.0, -2.29
    return _sites.TIMBER[key][:2]


def _motion(key, pieces, event):
    # Each piece owns a centre, three scaled local axes and a surface finish.
    # Integrate in world space and orient the narrowest axis along the slope
    # as the last bounce loses energy, so steel beams come to rest on a side.
    start, fx, fz = event
    pivot = _impact_site(key)
    tower = key == 10
    rng = np.random.default_rng(907 + key * 43 + len(pieces))
    n = len(pieces)
    x, y, z = pieces[:, :3].T
    basis = pieces[:, 3:12].reshape(n, 3, 3)
    size = np.linalg.norm(basis, axis=2)
    tiny = size.max(axis=1) < 0.40
    heavy = size.prod(axis=1) > 0.02
    steel = pieces[:, 12] != 13.0
    dx, dz = x - pivot[0], z - pivot[2]
    along = fx * dx + fz * dz
    lift = y - pivot[1]
    if tower:
        # Punch out the struck leg first, followed by the deck, roof and mast.
        delay = np.clip(
            0.024 * lift + 0.018 * along + rng.uniform(-0.034, 0.036, n), 0.0, 0.30
        )
        speed = rng.uniform(0.65, 1.53, n) + 0.06 * lift
        scatter = rng.uniform(0.3, 1.06, n) + tiny * 1.32
        vy = rng.uniform(-0.61, 0.47, n) + tiny * rng.uniform(0.44, 2.28, n)
        spin = rng.uniform(-0.7, 0.7, n) * (1.65 - 0.65 * heavy)
        rebound = rng.uniform(0.085, 0.225, n)
        spread = 0.16
    else:
        delay = np.maximum(0.0, 0.02 + 0.018 * along + rng.uniform(-0.012, 0.023, n))
        speed = rng.uniform(0.62, 3.41, n)
        scatter = rng.uniform(0.25, 2.96, n) + tiny * 1.82
        vy = rng.uniform(0.21, 3.88, n) + tiny * rng.uniform(0.68, 2.4, n)
        spin = rng.uniform(-4.0, 4.0, n)
        rebound = rng.uniform(0.17, 0.34, n)
        spread = 0.86

    def heights(x, z):
        i = np.clip(np.rint(224 + x * 4).astype(int), 0, 448)
        j = np.clip(np.rint(224 + z * 4).astype(int), 0, 448)
        # Timber floats on the surface in the shallows.
        return np.maximum(np.where(steel, -0.085, -0.018), _soil[j, i])

    angle = rng.uniform(-pi, pi, n)
    vx = fx * speed + np.cos(angle) * scatter + dx * spread
    vz = fz * speed + np.sin(angle) * scatter + dz * spread
    # Predict ground contact using a short fixed-point solve over the physical
    # height grid. Later bounces cover a small distance under sliding friction.
    ground = heights(x, z)
    thickness = size.min(axis=1) * 0.5
    bed = thickness + rng.uniform(-0.014, 0.098 if tower else 0.033, n)
    for _ in range(4):
        flight = (
            vy + np.sqrt(vy * vy + 19.62 * np.maximum(0.022, y - ground - bed))
        ) / 9.81
        impact = (9.81 * flight - vy) * rebound
        extent = flight + impact * 0.084
        endx, endz = x + vx * extent, z + vz * extent
        ground = heights(endx, endz)

    limit = np.clip(size.max(axis=1) * 0.42, 0.31, 2.1)
    target = np.column_stack(
        (
            heights(endx - limit, endz) - heights(endx + limit, endz),
            2 * limit,
            heights(endx, endz - limit) - heights(endx, endz + limit),
        )
    )
    target /= np.linalg.norm(target, axis=1)[:, None]
    thin = basis[np.arange(n), size.argmin(axis=1)] / size.min(axis=1)[:, None]
    normal = np.einsum("ij,ij->i", thin, target)
    thin = thin * np.where(normal < 0.0, -1.0, 1.0)[:, None]
    axes = np.cross(thin, target)
    axes /= np.maximum(0.00001, np.linalg.norm(axes, axis=1)[:, None])
    arc = np.arccos(np.clip(np.abs(normal), 0, 1))
    # Short fragments rotate faster. Do not spin long beams end over end.
    tumble = np.where(
        tiny | (size.max(axis=1) < 1.25 if not tower else False),
        rng.choice([-1.0, 0.0, 1.0], n) * 2 * pi,
        0.0,
    )
    arc += np.where(np.linalg.norm(axes, axis=1) > 0.99, tumble, 0.0)
    peak = impact * 2 / 9.81
    spin2 = rng.uniform(-0.44, 0.44, n)
    final_y = ground + bed
    # Cross-grain spin, strongest on the cut edge of a plank. Large roof sheets
    # pitch away from the blow and dip at the front as the opposite struts give.
    if tower:
        roll_axis = np.tile([fz, 0.0, -fx], (n, 1))
        bias = np.where(lift > 5.0, 0.18, -0.06)
        roll = bias + rng.uniform(-0.58, 0.58, n)
        roll = np.where(heavy, 0.66 * roll, roll)
    else:
        roll_axis = rng.uniform(-1.0, 1.0, (n, 3))
        roll_axis /= np.linalg.norm(roll_axis, axis=1)[:, None]
        roll = rng.uniform(-1.54, 1.54, n)
    axes = np.where((np.linalg.norm(axes, axis=1) < 0.999)[:, None], roll_axis, axes)
    # Support the leading corner of an airborne beam above the landing plane.
    height0 = heights(x, z)

    def rotate(a, axis, angle):
        s = np.sin(angle)[:, None, None]
        c = np.cos(angle)[:, None, None]
        normal = axis[:, None, :]
        return (
            a * c
            + np.cross(normal, a) * s
            + normal * np.sum(normal * a, axis=2, keepdims=True) * (1.0 - c)
        )

    def at_time(now):
        age = np.maximum(0.0, now - start - delay)
        fall = np.minimum(flight, age)
        after = np.maximum(0.0, age - flight)
        t = fall + impact * 0.084 * (1.0 - np.exp(-after * 6.5))
        # Two dissipative rebounds. Rotation settles over the second contact.
        bounce = np.minimum(peak, after)
        bounce2 = np.clip(after - peak, 0.0, peak * 0.35)
        h = bounce * (impact - 4.905 * bounce) + bounce2 * (
            impact * 0.35 - 4.905 * bounce2
        )
        alpha = np.clip(after / np.maximum(0.01, peak), 0.0, 1.0)
        phase = fall / flight
        tilt = phase * (1.14 - 0.14 * phase)
        turn = spin * (0.75 * phase + 0.25 * alpha)
        a = rotate(basis, axes, arc * tilt + np.sin(pi * alpha) * spin2)
        a = rotate(a, roll_axis, roll * np.sin(phase * pi))
        a = rotate(a, target, turn)
        out = pieces.copy()
        out[:, 3:12] = a.reshape(n, 9)
        out[:, 0] = x + vx * t
        out[:, 2] = z + vz * t
        plane = height0 + (ground - height0) * phase
        rim = 0.5 * np.sum(np.abs(a[:, :, 1]), axis=1)
        settle = 1.0 - phase**4
        airborne = y + fall * (vy - 4.905 * fall)
        clearance = plane + rim * settle + bed * (1.0 - settle)
        out[:, 1] = np.where(
            after > 0,
            final_y + h,
            airborne
            + np.maximum(0.0, clearance - airborne) * np.minimum(1.0, phase * 4),
        )
        if tower:
            # Opening steel seam bends the high side of the falling deck.
            out[:, 1] += (
                np.sin(phase * pi)
                * 0.14
                * along
                * np.minimum(1.0, np.maximum(0.0, lift * 0.25))
            )
        # Flatten the fractured foundations into the soil.
        foot = pieces[:, 12] == 7.0
        if np.any(foot):
            out[foot, :12] = pieces[foot, :12]
            out[foot, 1] -= np.minimum(1.0, age[foot] * 3.6) ** 2 * size[foot, 1]
        out[pieces[:, 12] == 17, 12] = 8.0
        return out

    return at_time


def _wreck_batch(packed, parts, ids):
    keys = np.unique(ids[ids > 0])
    buckets = {int(k): np.flatnonzero(ids == k) for k in keys}
    pristine = parts.copy()
    printed = {}
    trajectories = {}

    def update(now, collapsed, shaken):
        changed = False
        for k in set(printed) | set(collapsed) | set(shaken):
            if k not in buckets:
                continue
            event = collapsed.get(k)
            impulse = shaken.get(k)
            idx = buckets[k]
            if event is not None:
                mark = (event, min(4.0, now - event[0]))
                if printed.get(k) == mark:
                    continue
                if k not in trajectories or trajectories[k][0] != event:
                    trajectories[k] = (event, _motion(k, pristine[idx], event))
                parts[idx] = trajectories[k][1](now)
                printed[k] = mark
            elif impulse is not None and 0 <= now - impulse[0] < 1.12:
                age = now - impulse[0]
                if printed.get(k) == (now,):
                    continue
                printed[k] = (now,)
                origin = _impact_site(k)
                at = pristine[idx, :3] - origin
                damping = exp(-3.86 * age)
                bend = sin(age * 24.0) * damping
                jitter = sin(age * 67.0) * damping
                impulse_dir = np.asarray([impulse[1], 0.0, impulse[2]])
                flex = (0.024 if k == 10 else 0.073) * bend * at[:, 1] + 0.027 * jitter
                parts[idx, :3] = pristine[idx, :3] + flex[:, None] * impulse_dir
                parts[idx, 1] += np.abs(jitter) * 0.039
            elif k in printed:
                parts[idx] = pristine[idx]
                printed.pop(k, None)
                trajectories.pop(k, None)
            else:
                continue
            changed = True
        if changed:
            packed.write(parts)

    return update


# A stable set of burst parameters gives each crack the same trajectory in a
# recording, whether running at 30, 60 or 120 fps. A second wave accompanies the
# heavy tower's deck and roof reaching the forest floor.
_fragSeeds = np.random.default_rng(3761).random((700, 12), dtype="f4")


def worksDust(vp, cam, t, fl, g):
    haze = []
    sparks = []
    lost = getattr(g, "destroyed", {})
    shaken = getattr(g, "rattle", {})

    def burst(pos, dx, dz, age, scale, mass, wood, damp, spray, wide):
        # A short radial flash of splinters, spray or steel sparks.
        q = _fragSeeds[: int(mass * 300)]
        if age < 1.56:
            u = age - q[:, 0] * (0.115 + 0.19 * wide)
            spin = q[:, 1] * (2 * pi)
            power = (2.0 + q[:, 2] * 6.0) * scale
            v = np.column_stack(
                [
                    power * (np.cos(spin) + 0.36 * dx),
                    power * (q[:, 3] * 1.17 - 0.23),
                    power * (np.sin(spin) + 0.36 * dz),
                ]
            )
            bits = np.zeros((len(q), 12), "f4")
            bits[:, :3] = pos + v * (1.0 - np.exp(-u[:, None] * 0.85)) / 0.85
            bits[:, 0] += (q[:, 4] - 0.5) * wide * 3.7
            bits[:, 2] += (q[:, 5] - 0.5) * wide * 3.14
            bits[:, 1] -= u * u * 4.905
            bits[:, 3:6] = v * np.exp(-u[:, None] * 0.85)
            bits[:, 4] -= u * 9.81
            bits[:, 6] = (0.004 + 0.013 * q[:, 6]) * scale
            bits[:, 7] = 0.013 + 0.016 * q[:, 7]
            if wood:
                bits[:, 8:11] = [0.71, 0.48, 0.236]
                bits[:, 8:11] *= 0.28 + 1.14 * q[:, 8:9]
                if damp:
                    white = q[:, 10] > 0.43
                    bits[white, 8:11] = np.array([0.72, 0.81, 0.86]) * (
                        0.67 + 0.62 * q[white, 8:9]
                    )
            else:
                bits[:, 8] = 1.17 + q[:, 9] * 1.32
                bits[:, 9] = 0.38 + q[:, 8] * 0.88
                bits[:, 10] = 0.045 + q[:, 9] * 0.22
            bits[:, 11] = np.where(
                (u > 0) & (bits[:, 1] > 0.01),
                np.clip(1.0 - u / (0.16 + 0.81 * q[:, 9]), 0.0, 1.0),
                0.0,
            )
            # Fade streaks before a viewpoint can cross the trailing endpoint.
            distance = bits[:, :3] @ vp[3, :3] + vp[3, 3]
            bits[:, 11] *= np.clip((distance - 0.82) / 1.72, 0.0, 1.0)
            (haze if wood else sparks).append(bits)
        # Slow, expanding dust with a low damp cloud toward the waterline.
        q = _fragSeeds[380 : 380 + int(136 * mass)]
        u = age - q[:, 0] * (0.18 + 0.27 * wide)
        puffs = np.zeros((len(q), 12), "f4")
        speed = 1.0 - np.exp(-1.56 * u)
        theta = q[:, 1] * 2 * pi
        r = (0.12 + speed * (0.46 + q[:, 4] * 1.96)) * scale
        puffs[:, 0] = (
            pos[0]
            + r * (np.cos(theta) + dx * 0.59)
            + u * 0.17
            + (q[:, 9] - 0.5) * 3.94 * wide
        )
        puffs[:, 2] = (
            pos[2] + r * (np.sin(theta) + dz * 0.59) + (q[:, 5] - 0.5) * 3.63 * wide
        )
        puffs[:, 1] = (
            pos[1] + speed * (q[:, 2] - 0.39) * 1.52 + u * (0.14 + 0.38 * q[:, 4])
        )
        puffs[:, 6] = scale * (0.08 + (0.66 + 0.64 * speed) * q[:, 8] + 0.46 * u)
        puffs[:, 7] = -1.0
        tone = (
            [0.67, 0.73, 0.77]
            if spray
            else [0.56, 0.48, 0.356]
            if wood
            else [0.455, 0.432, 0.401]
        )
        puffs[:, 8:11] = np.array(tone) * (0.55 + q[:, 6:7] * 0.76)
        heat = np.sum((puffs[:, :3] - fl) ** 2, axis=1, keepdims=True)
        puffs[:, 8:11] += np.array([0.65, 0.177, 0.043]) / (1.0 + heat)
        puffs[:, 11] = (
            (0.194 if not wide else 0.319)
            * np.clip(u * 8.0, 0.0, 1.0)
            * np.clip(1.0 - u / (0.91 + q[:, 7] * 1.27), 0.0, 1.0) ** 1.38
        )
        # Protect the close third-person camera during a collapse.
        depth = puffs[:, :3] @ vp[3, :3] + vp[3, 3]
        puffs[:, 11] *= np.clip((depth - 1.21) / 3.4, 0.0, 1.0)
        haze.append(puffs)

    def emit(key, age, fx, fz, fail):
        if age < 0.0 or age > 4.4:
            return
        if key == _sites.TOWER:
            x, y, z = _impact_site(key)
            a, b = _hit_location(g, key, fx, fz)
            if age < 2.51:
                burst(
                    [a, max(0.0, _ground(a, b)) + 1.51, b],
                    fx,
                    fz,
                    age,
                    1.0,
                    0.82 if fail else 0.43,
                    False,
                    False,
                    False,
                    0,
                )
            if fail:
                for start, h, k in (
                    (0.164, 5.86, 0.81),
                    (0.98, y + 0.45, 1.66),
                    (1.41, y + 0.57, 0.99),
                ):
                    if 0.0 < age - start < 2.92:
                        burst(
                            [x + 1.22 * fx, h, z + 1.22 * fz],
                            fx,
                            fz,
                            age - start,
                            1.23,
                            k,
                            False,
                            False,
                            False,
                            1,
                        )
        elif key in _sites.TIMBER or key == _sites.FENCE:
            x, y, z = _impact_site(key) if key != _sites.FENCE else (0.0, 0.0, -2.29)
            if age < 2.6:
                m = 1.0 if fail else 0.31
                a, b = _hit_location(g, key, fx, fz)
                burst([a, y + 0.83, b], fx, fz, age, 0.95, m, True, y < 0.03, False, 0)
                if fail and y < 0.03 and age > 0.26:
                    burst(
                        [x + 0.89 * fx, 0.084, z + 0.89 * fz],
                        fx,
                        fz,
                        age - 0.26,
                        0.72,
                        0.86,
                        True,
                        True,
                        True,
                        0,
                    )

    for key, (start, fx, fz) in lost.items():
        emit(key, t - start, fx, fz, True)
    for key, (start, fx, fz) in shaken.items():
        if key not in lost:
            emit(key, t - start, fx, fz, False)
    if g.broken and _sites.FENCE not in lost:
        emit(_sites.FENCE, t - g.crash, 0.0, 1.0, True)
    if not (haze or sparks):
        return
    f = np.linalg.norm(vp[0, :3]) * 0.5
    if haze:
        cloud(haze, vp, f)
    if sparks:
        cloud(sparks, vp, f, True)
    ctx.enable_only(gl.DEPTH_TEST)
