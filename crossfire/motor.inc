"""Chassis roll, terrain-following wheel hubs, spring travel and seated body IK."""

import motor_mesh as _motor


def _motorBody(car, t):
    return species.chassis(car, t)


def _wheelAngle(car):
    return -0.30, -car.steer * 1.95


def seatDriver(g):
    """Reuse the full walking mesh, with knees bent and hands on the rim."""
    car = g.ride
    t = g.t
    seat = np.array(_motor.pilot(car.rig))
    wheel = _motor.wheel_center(car.rig) - seat
    angle, turning = _wheelAngle(car)
    transform = _motorBody(car, t) @ T(*seat)
    hip = T(0, 0, 0)
    D = {"hip": hip}
    lean = -0.111 + 0.015 * cos(t * 15.0) * min(1.0, abs(car.speed) * 0.08)
    lean -= .053*min(1.,abs(car.speed)*.07)*abs(car.steer)+.024*float(getattr(car,"brake",False))
    if car.rig in (3, 4, 9):
        lean -= 0.13
    trunk = X(lean) @ Z(-car.steer * 0.13)
    D["spine"] = D["chest"] = D["pack"] = trunk
    focus = clamp(ranger.wrap(g.pan - car.yaw), -0.91, 0.91)
    D["neck"] = D["head"] = D["jaw"] = D["eyes"] = trunk @ at(
        Y(-0.42 * focus - 0.29 * car.steer) @ X(-lean + 0.034 * sin(3.3 * t)),
        np.array([0, 0.593, 0]),
    )
    D["pony"] = D["head"] @ at(X(-0.094 * sin(t * 8.9)), np.array([0, 0.705, 0.098]))
    # Torso joints so far are in rider coordinates centred on the hips.
    D = {key: v @ T(0, -0.93, 0) for key, v in D.items()}
    for side, s in (("L", -1), ("R", 1)):
        hippt = np.array([s * 0.094, 0.93, 0.0])
        knee = np.array([s * 0.137, 0.039, -0.411])
        ankle = knee + np.array([0, -0.343, -0.217])
        D[side + "thigh"] = ranger.mapped(
            hippt, hippt - [0, 0.93, 0], X(1.67) @ Z(s * 0.102)
        )
        D[side + "calf"] = ranger.mapped(
            np.array([s * 0.094, 0.519, 0.0]), knee, X(0.562)
        )
        D[side + "foot"] = ranger.mapped(
            np.array([s * 0.094, 0.104, 0]), ankle, X(0.34)
        )
        if car.rig in (3, 4, 9):
            # Spread the knees around the fuel tank. Rest each boot on
            # the peg using the two links' original fibration lengths.
            hip = np.array([s * 0.094, 0.0, 0.0])
            foot = np.array([s * 0.229, 0.385 - seat[1], -0.11])
            axis = unit(foot - hip)
            length = np.linalg.norm(foot - hip)
            extent = (0.411**2 - 0.415**2 + length**2) / (2 * length)
            pole = np.array([s * 0.48, 0.0, -1.0])
            point = (
                hip
                + axis * extent
                + unit(pole - (pole @ axis) * axis)
                * sqrt(max(0.0, 0.411**2 - extent**2))
            )
            for name, base, a, b in (
                ("thigh", 0.93, hip, point),
                ("calf", 0.519, point, foot),
            ):
                D[side + name] = ranger.mapped(
                    np.array([s * 0.094, base, 0]), a, turn([0, -1, 0], b - a)
                )
            D[side + "foot"] = ranger.mapped(
                np.array([s * 0.094, 0.104, 0]), foot, X(0.16)
            )
        shoulder = np.array([s * 0.183, 1.395, 0.0])
        elbow = np.array([s * 0.243, 1.104, 0.0])
        wrist = np.array([s * 0.276, 0.853, 0.0])
        hand = wheel + (X(angle) @ Z(turning))[:3, :3] @ np.array(
            [s * 0.174, 0.052, 0.078]
        )
        if car.rig in (3, 4, 9):
            hand = wheel + Y(-car.steer)[:3, :3] @ np.array([s * 0.257, 0.016, 0.035])
        base = ranger.point(D["chest"], shoulder)
        direction = unit(hand - base)
        reach = min(0.55, float(np.linalg.norm(hand - base)))
        length = (0.297**2 - 0.253**2 + reach**2) / (2 * reach)
        bend = np.array([s * 0.74, -1.0, 0.04])
        joint = (
            base
            + direction * length
            + unit(bend - direction * (direction @ bend))
            * sqrt(max(0.00001, 0.297**2 - length**2))
        )
        for bone, origin, end, p0, p1 in (
            ("arm", shoulder, elbow, base, joint),
            ("fore", elbow, wrist, joint, hand),
        ):
            D[side + bone] = ranger.mapped(
                origin,
                p0,
                ranger.frame(p1 - p0, [1.0, 0.0, 0.0])
                @ ranger.frame(end - origin, [1.0, 0.0, 0.0]).T,
            )
        D[side + "finger"] = D[side + "hand"] = ranger.mapped(wrist, hand, X(1.53))
    D["flare"] = T(0, -200, 0)
    g.pose = np.stack([transform @ D[name] for name in ranger.names])


def _buildMotors():
    program = ctx.program(
        vertex_shader=shader("motor_v"), fragment_shader=shader("motor_f")
    )
    panes={}
    # Optical glass is separate from the collision hull and the painted rear-view mirrors.
    for k in (0,1,2,5,6,7,8):
        _,hy,pz=_motor.pilot(k)
        lower,upper={
            0:((.742,1.364,-.563),(.729,1.926,-.295)),
            1:((.612,1.129,-.489),(.61,1.691,-.109)),
            7:((.67,1.347,-.703),(.595,1.511,-.619)),
            8:((.579,1.171,-1.765),(.698,1.991,-.757)),
        }.get(k,((.779,hy+.418,pz-.74),(.76,hy+.955,pz-.556)))
        rows=[]
        normal=unit(np.array([0.,upper[2]-lower[2],lower[1]-upper[1]]))
        for j,(x,y,z) in enumerate((lower,upper)):
            for s in (-1,1):
                rows.append((s*x,y,z,*normal,.12,.21,.26,30,0,.5+s*.5,j))
        panes[k]=ctx.vertex_array(program,[(ctx.buffer(np.array(rows,"f4")),"3f 3f 3f 2f 2f","point0","normal0","dyes","parts","uv")],ctx.buffer(np.array([0,1,2,2,1,3],"u4")))
    models = []
    rim = _motor.wheel()
    for model in range(11):
        v, i = _motor.build(model, rim)
        models.append(
            ctx.vertex_array(
                program,
                [
                    (
                        ctx.buffer(v),
                        "3f 3f 3f 2f 2f",
                        "point0",
                        "normal0",
                        "dyes",
                        "parts",
                        "uv",
                    )
                ],
                ctx.buffer(i),
            )
        )
    im = Image.new("L", (512, 2048))
    d = ImageDraw.Draw(im)
    for i, label in enumerate(
        (
            "RANGER    07",
            "PI   •   407",
            "RESCUE",
            "TRAIL    12",
            "PI   •   512",
            "ARMY  41",
            "FIELD  08",
            "SENTINEL",
            "TRAIL",
            "QUAD",
            "MARINE",
            "AIR  02",
        )
    ):
        try:
            font = ImageFont.truetype(
                "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", 109
            )
        except OSError:
            font = ImageFont.load_default(size=66)
        d.text((256, i * 128 + 69), label, 255, font, anchor="mm")
        if i in (1, 4):
            d.rounded_rectangle(
                (7, i * 128 + 8, 505, i * 128 + 121), radius=9, outline=255, width=6
            )
    badges = tex2(im)

    def drawMotors(g, vp, cam, t, fl, focus, mirror):
        cars = getattr(g, "vehicles", ())
        if not cars or g.preview:
            return
        shade = []
        glow = []
        noise.use(2)
        badges.use(3)
        assign(program, cam=cam, vp=vp.T, flare=fl, noiseTex=2, badges=3, focusCam=cam,
               immersed=float(not mirror and cam[1]<0 and (g.submerged or getattr(g.ride,'diving',False))))
        for car in cars:
            if getattr(car,"custom_body",False) or (
                car is g.ride and getattr(car,"cab_view",False) and not mirror
            ):
                continue
            if hasattr(car,"wing"):continue
            clip = vp @ np.array((car.x, car.y + 1.0, car.z, 1.0))
            if (
                clip[3] < -5.0
                or clip[3] > 109.0
                or abs(clip[0]) > clip[3] + 6.0
                or abs(clip[1]) > clip[3] + 9.0
            ):
                continue
            active = getattr(g, "ride", None) is car
            transform = _motorBody(car, t)
            x, y, z, k = _motor.spec(car.rig)[:4]
            bones = [transform]
            c, s = cos(car.yaw), sin(car.yaw)
            if not mirror and clip[3] < 48.0:
                shade.append(
                    (
                        car.x,
                        car.y if car.model == 7 or car.immersion else nav.surface(car.x, car.z),
                        car.z,
                        c,
                        -s,
                        car.width * 2.06,
                        car.length * 1.78,
                        1.12 / (1 + car.altitude * 0.19),
                    )
                )
            for j in (-1, 1):
                for side in (-1, 1):
                    if car.model >= 7 or car.model == 3 and side == 1:
                        bones.append(transform)
                        continue
                    p = np.array([x * side, y, z * j])
                    hub = ranger.point(transform, p)
                    bed = land.ground(hub[0],hub[2]) if car.immersion else nav.surface(hub[0], hub[2])
                    dy = 0.0 if car.airborne else clamp(bed + y - hub[1], -0.114, 0.132)
                    rot = Y(-car.steer if j < 0 else 0) @ X(-car.spin)
                    if car.tyre and getattr(car,'flats',None) and (j,side) in car.flats:
                        dy -= 0.25 * y
                        rot = np.diag([1.0, 0.75, 1.0, 1.0]) @ rot
                    bones.append(T(0, dy, 0) @ transform @ at(rot, p))
                    if not car.airborne and not mirror and clip[3] < 48.0:
                        shade.append(
                            (hub[0], bed, hub[2], c, -s, 0.467 * k, 0.812 * k, 1.41)
                        )
            tilt, turning = _wheelAngle(car)
            wheel = _motor.wheel_center(car.rig)
            whip = (
                np.array([-0.545, 1.017, 1.28])
                if car.kind
                else np.array([-0.756, 1.218, 1.829])
            )
            bones.append(transform @ at(X(tilt) @ Z(turning) @ X(-tilt), wheel))
            bones.append(
                transform
                @ at(
                    X(0.0038 * car.speed + 0.02 * sin(t * 7.0)) @ Z(0.04 * car.steer),
                    whip,
                )
            )
            if car.model == 8:
                bones[1] = transform @ at(
                    Y(car.rotor_angle), np.array([0, 2.65, 0.184])
                )
                bones[2] = transform @ at(
                    X(-car.rotor_angle * 3.3), np.array([-0.29, 1.924, 4.829])
                )
            elif car.rig == 10:
                bones[6] = transform @ at(Z(car.rotor_angle), np.array([0, 1.632, 1.69]))
            elif car.rig == 9:
                bones[5] = transform @ at(Y(-car.steer), wheel)
                bones[6] = transform @ at(Y(car.steer), np.array([0, 0.036, 1.311]))
            elif car.model == 7:
                bones[6] = transform @ at(Y(car.steer), np.array([0, 0.581, 2.036]))
            elif car.model in (3, 4):
                bones[5] = transform @ at(Y(-car.steer), wheel)
            brake = bool(getattr(car, "brake", False))
            assign(
                program,
                joints=np.stack(bones).transpose(0, 2, 1),
                activeCar=float(active or (car.immersion and car.lights)),
                missingDoor=float(getattr(car,'door_lost',False)),
                braking=float(brake), dash=(g.t,max(g.storm,clamp((getattr(car,"wet_until",0.)-g.t)*.2,0.,1.)),min(1.,abs(car.speed)*.033),g.mud),
                lights=float(car.lights and car.health > 40),
                crumple=car.crumple,
                damage=1.0 - getattr(car, "health", 100.0) * 0.01,
                focusHero=(0.0, -1.0, 0.0) if mirror or active else focus,
            )
            models[car.rig].render()
            if not mirror and car.rig in panes and clip[3]<40. and car.crumple<.84 and not car.glass_broken:
                ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
                ctx.blend_func=gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
                main.depth_mask=False
                panes[car.rig].render()
                main.depth_mask=True
                ctx.enable_only(gl.DEPTH_TEST)
            if active and car.health > 0 and not mirror:
                front = transform[:3, 2] @ unit(cam - transform[:3, 3])
                for side in (-1, 1):
                    if front > 0.12:
                        p = (
                            (0.497 * side, 0.897, 1.49)
                            if car.kind
                            else (0.669 * side, 0.981, 2.015)
                        )
                        if car.model >= 2:
                            tailx, taily, tailz = car.tail
                            if side == 1 and tailx == 0:
                                continue
                            p = tailx * side, taily, tailz
                        glow.append(
                            (
                                *ranger.point(transform, p),
                                0,
                                0,
                                0,
                                0.51 if brake else 0.326,
                                -1.0,
                                1.0,
                                0.039,
                                0.003,
                                (1.22 if brake else 0.56) * front,
                            )
                        )
                    elif front < -0.12 and car.lights and car.health > 40:
                        p = (
                            (0.339 * side, 0.791, -1.51)
                            if car.kind
                            else (0.562 * side, 0.956, -1.98)
                        )
                        if car.model >= 2:
                            hx, hy, hz = car.head
                            if side == 1 and hx == 0:
                                continue
                            p = hx * side, hy, hz
                        glow.append(
                            (
                                *ranger.point(transform, p),
                                0,
                                0,
                                0,
                                0.527,
                                -1.0,
                                1.0,
                                0.815,
                                0.574,
                                -0.71 * front,
                            )
                        )
        if shade:
            _faunaContacts(shade, vp)
        if glow:
            cloud([np.array(glow)], vp, g.zoom, add=True)
            ctx.enable_only(gl.DEPTH_TEST)

    return drawMotors


drawMotors = _buildMotors()

# Deterministic contact bursts keep the dirt anchored to the path even
# when the driver turns the wheels or stops after a skid.
_roadRandom = np.random.default_rng(17279).random((256, 18, 8), dtype="f")


def drawTracks(g, VP, C, f):
    history = getattr(g, "motor_dust", ())
    clouds = []
    sparks = []
    car = getattr(g, "ride", None)
    if history and g.t - history[-1][0] < 1.14:
        h = np.array(history, dtype="f")
        h = h[(g.t - h[:, 0]) < 1.14]
        t, x, y, z, yaw, v, off, brake = h.T
        water = y < 0.12
        k = _motor.spec(getattr(car, "rig", 0))[3]
        force = np.clip(abs(v) / 14.0, 0.21, 1.2)
        c, s = np.cos(yaw), np.sin(yaw)
        a = g.t - t
        sign = np.sign(v)
        # Short, dark parallel lines left in soft soil and under braking.
        if len(h) > 1:
            streaks = np.empty((len(h) - 1, 12), "f")
            ink = (
                (0.075 + 0.13 * off + 0.48 * brake)
                * (~water)
                * np.clip(1.0 - a, 0.0, 1.0)
            )
            # A moving hull parts the water. Carry each sample outward
            # on its original heading, so the wake trails through turns.
            at_sea = car and (car.model == 7 or car.immersion>.14)
            width = 0.87 * k
            back = 1.27 * k * sign
            if at_sea:
                width = car.width * 0.91 + a * (0.4 + 0.20 * abs(v))
                back = car.length * 0.35 * sign
                ink = force * np.clip(0.59 - 0.57 * a, 0.0, 1.0) * water
            for side in [-1, 1]:
                p = np.stack(
                    (
                        x + width * c * side - s * back,
                        y + 0.061,
                        z + width * s * side + c * back,
                    ),
                    axis=1,
                )
                streaks[:, :3] = p[:-1]
                streaks[:, 3:6] = np.diff(p, axis=0)
                streaks[:, 6:11] = (0.146 * k, 1.0, 0.037, 0.028, 0.014)
                if at_sea:
                    streaks[:, 6] = 0.134 + a[:-1] * 0.88
                    streaks[:, 8:11] = (0.63, 0.765, 0.778)
                streaks[:, 11] = ink[:-1]
                clouds.append(streaks.copy())
        # Nine droplets per wheel, with gravity, wind and lateral spray.
        R = _roadRandom[(t * 100).astype("i") % 256]

        def row(u):
            return u[:, None]

        p = np.empty((len(h), 18, 12), "f")
        life = 0.28 + 0.39 * R[:, :, 2] + row(np.where(water, 0.01, 0.19))
        age = row(a) / life
        side = np.tile([-1.0, 1.0], 9)
        plume = np.arange(18) < 4
        fade = np.clip(1.0 - age, 0.0, 1.0)
        strength = row(force)
        opacity = (
            row(0.18 + 0.091 * off + 0.21 * brake + 0.16 * water) * strength * fade
        )
        out = side * (
            0.881 * k + row(a) * (0.43 + 2.3 * R[:, :, 1]) * strength
        ) + 0.25 * (R[:, :, 4] - 0.5)
        back = row(sign) * (1.24 * k + row(a) * strength * (1.9 + 2.84 * R[:, :, 0]))
        air = row(a) * (
            1.25 + R[:, :, 3] * (3.62 + 1.2 * row(water))
        ) * strength - 6.5 * row(a * a)
        base = row(y) + 0.104
        p[:, :, 0] = row(x) + row(c) * out - row(s) * back + 0.299 * row(a)
        p[:, :, 2] = row(z) + row(s) * out + row(c) * back
        p[:, :, 1] = base + np.where(plume, (0.6 + R[:, :, 4]) * row(a), air)
        p[:, :, 3:6] = 0.0
        p[:, :, 6] = np.where(plume, 0.183 + age * 0.63, 0.009 + 0.03 * R[:, :, 5])
        p[:, :, 7] = -1.0
        dirt = np.array([0.414, 0.301, 0.188])
        foam = np.array([0.719, 0.809, 0.867])
        mist = np.array([0.441, 0.476, 0.525])
        tint = np.where(row(water), foam, np.where(row(off), dirt, mist))
        p[:, :, 8:11] = tint[:, None, :] * (0.65 + 0.91 * R[:, :, 6, None])
        p[:, :, 11] = np.where(plume, opacity * 0.87, opacity * 1.91 * (air > -0.05))
        clouds.append(p.reshape(-1, 12))
    if car and car.immersion>.17 and car.y>-.93 and abs(car.speed)>1.4:
        r = _roadRandom[:96, 5]
        burst=np.zeros((len(r),12),"f")
        a=(g.t*1.69+r[:,0])%1.
        f=min(1.,abs(car.speed)*.081)
        out=np.sign(r[:,1]-.5)*(car.width*.94+a*f*(2.2+r[:,2]))
        front=(car.length-.26-a*(1.7+r[:,3]*2.))*np.sign(car.speed)
        c,s=cos(car.yaw),sin(car.yaw)
        burst[:,0]=car.x+c*out+s*front
        burst[:,1]=.054+f*(2.8+3.3*r[:,4])*a*(1.-a)
        burst[:,2]=car.z+s*out-c*front
        burst[:,6]=.014+.063*r[:,5]
        burst[:,7]=-1.
        burst[:,8:11]=(.69,.83,.84)
        burst[:,11]=(1.-a)*f
        clouds.append(burst)
    # Engine damage is visible after exiting the vehicle, too.
    for vehicle in getattr(g, "vehicles", ()):
        health = getattr(vehicle, "health", 100.0)
        if vehicle.immersion > .55 or health > 44.0 or abs(vehicle.x - C[0]) + abs(vehicle.z - C[2]) > 49.0:
            continue
        body = _motorBody(vehicle, g.t)
        pt = ranger.point(
            body,
            np.array([-0.204, 1.076, -0.993])
            if vehicle.kind
            else np.array([-0.274, 1.288, -1.09]),
        )
        smoke = np.zeros((36, 12), "f")
        r = _roadRandom[:36, 0]
        w = np.remainder(g.t * 0.566 + r[:, 0], 1.0)
        smoke[:, 0] = pt[0] + w * (0.64 + 0.74 * r[:, 2])
        smoke[:, 1] = pt[1] + w * (2.08 + 0.72 * r[:, 1])
        smoke[:, 2] = pt[2] + w * (0.65 - r[:, 4]) + 0.12 * sin(g.t * 5.0)
        smoke[:, 6] = 0.121 + (0.33 + 0.53 * r[:, 5]) * w
        smoke[:, 7] = -1.0
        smoke[:, 8:11] = (0.12, 0.127, 0.146)
        smoke[:, 11] = (0.18 + 0.21 * (1.0 - health / 44.0)) * (1.0 - w)
        clouds.append(smoke)
    # Sparks trail actual contact points, never the rising chassis.
    for start, x, y, z, power, metal in getattr(g, "chase_fx", ()):
        q = g.t - start
        r = _roadRandom[: max(9, round(78 * power)), int(start * 125) % 18]
        v = (r[:, :3] - 0.5) * np.array([16.0, 11.0, 16.0]) * power
        v[:, 1] = abs(v[:, 1]) + 1.5 * power
        a = np.zeros((len(r), 12), "f")
        a[:, :3] = (x, y + 0.06, z) + v * q
        a[:, 1] -= 6.3 * q * q
        a[:, 3:6] = v
        a[:, 4] -= 12.6 * q
        a[:, 6] = 0.009 + 0.02 * r[:, 4]
        a[:, 7] = 0.023
        a[:, 8:11] = (1.74, 0.64, 0.098) if metal else (0.43, 0.29, 0.16)
        a[:, 11] = np.clip(1.0 - q * (1.46 + 2.72 * r[:, 3]), 0.0, 1.0)
        (sparks if metal else clouds).append(a)
        d = np.zeros((len(r), 12), "f")
        d[:, :3] = (x, y + 0.075, z) + (0.061 + 0.35 * q) * v
        d[:, 6] = 0.15 + (0.1 + q) * r[:, 4]
        d[:, 7] = -1.0
        d[:, 8:11] = (0.34, 0.28, 0.22) if y > 0.09 else (0.68, 0.74, 0.77)
        d[:, 11] = np.maximum(0.0, 1.0 - q * (0.85 + 0.86 * r[:, 5])) * 0.22 * power
        clouds.append(d)
    if car and car.model != 7 and not g.overturn and g.t - getattr(g, "hit_car", -999) < 0.42:
        q = g.t - g.hit_car
        r = _roadRandom[:56, 1]
        a = np.zeros((56, 12), "f")
        a[:, 3:6] = (r[:, :3] - 0.5) * np.array([14.0, 13.0, 14.0])
        a[:, 3] += np.sign(a[:, 3]) * 2.0
        a[:, 4] += 3.0
        a[:, :3] = (car.x, car.y + 0.79, car.z) + a[:, 3:6] * q
        a[:, 1] -= 9.8 * q * q
        a[:, 6] = 0.008 + 0.011 * r[:, 5]
        a[:, 7] = 0.029
        a[:, 8:11] = (1.36, 0.52, 0.092)
        a[:, 11] = np.clip(1.0 - q * (2.42 + 3.64 * r[:, 4]), 0.0, 1.0)
        sparks.append(a)
    if clouds:
        cloud(clouds, VP, f)
    if sparks:
        cloud(sparks, VP, f, add=True)
    if clouds or sparks:
        ctx.enable_only(gl.DEPTH_TEST)


def roadsideDriver(g):
    """Carry the last constrained seat pose into the landing and get-up rig."""
    import tumble

    r = g.recovery
    base = dict(zip(ranger.names, g.pose))
    if getattr(r, "marine", False):
        from marine_impact import overboard_pose
        landing = overboard_pose(g, base, ranger.names)
    else:
        landing = tumble.captured(r, base)
    if not getattr(r, "marine", False) and r.start is not None and r.age < r.slide:
        initial = dict(zip(ranger.names, r.start))
        w = r.age / r.slide
        weight = ease(w, 0.0, 1.0)
        p = tumble.place(initial["chest"], tumble.PIN)
        q = tumble.place(landing["chest"], tumble.PIN)
        center = tumble.lerp(p, q, weight)
        if r.dragged:
            center[1] = p[1] + (q[1] - p[1]) * w * w + 0.13 * sin(pi * w)
        else:
            center[1] += 0.18 * sin(pi * w)
        landing = tumble.transition(initial, landing, weight, center)
    landing["flare"] = T(0, -200, 0)
    g.pose = np.stack([landing[n] for n in ranger.names])
