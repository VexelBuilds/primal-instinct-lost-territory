"""Real-time skeletal motion for the quarry tyrannosaur.

The world-space targets belong to the feet, not to the root. A stance foot
never moves. During a swing the next contact is predicted from measured
velocity and turn rate, with the final location locked before touchdown.
Only actual contacts raise water and sound events.
"""

from geometry import *
import grip
import wallguard
from navigation import wading

# The same envelope as the preview, starting 7.45 seconds into the shot.
_chin = curve(
    [
        (0.0, 0.315),
        (0.25, 0.20),
        (0.80, -0.11),
        (1.55, -0.045),
        (2.35, 0.09),
        (3.0, 0.215),
    ]
)
_voice = curve(
    [
        (0.0, 7.0),
        (0.15, 13.0),
        (0.47, 40.0),
        (0.91, 45.0),
        (1.75, 39.0),
        (2.11, 43.0),
        (2.55, 30.0),
        (3.0, 6.0),
    ]
)

# A ram uses the original animal's metre scale. It plants both feet, coils,
# thrusts, closes the eye at contact and shakes the load off. Time in seconds
# matches the impact on the collision volume and the corresponding audio cue.
_ram_pitch = curve(
    [
        (0.0, 0.40),
        (0.19, 0.235),
        (0.47, 0.43),
        (0.65, 0.534),
        (0.84, 0.611),
        (0.897, 0.695),
        (1.055, 0.48),
        (1.245, 0.32),
        (1.53, 0.38),
    ]
)
_ram_jaw = curve(
    [
        (0.0, 11.0),
        (0.26, 24.0),
        (0.56, 16.0),
        (0.78, 1.7),
        (0.905, 1.1),
        (1.065, 24.0),
        (1.28, 13.0),
        (1.58, 8.0),
    ]
)
_ram_stride = curve(
    [
        (0.0, 0.0),
        (0.19, -0.192),
        (0.535, -0.574),
        (0.683, -0.46),
        (0.842, 0.132),
        (0.869, 0.142),
        (0.999, -0.06),
        (1.185, -0.157),
        (1.62, 0.0),
    ]
)
_ram_height = curve(
    [
        (0.0, 3.48),
        (0.12, 3.55),
        (0.54, 3.077),
        (0.707, 3.14),
        (0.84, 3.226),
        (0.952, 3.14),
        (1.24, 3.472),
        (1.62, 3.48),
    ]
)


def _wrap(a):
    return (a + pi) % (2 * pi) - pi


def _clamp(a, limit):
    return min(limit, max(-limit, a))


def _rate(dt, frequency):
    return 1.0 - math.exp(-dt * frequency)


def _stance(x, z, yaw, side, run):
    offset = side * (0.92 + 0.08 * run)
    return np.array(
        [x + offset * cos(yaw), 0.045, z - offset * sin(yaw), yaw + 0.096 * side],
        dtype=float,
    )


def _rotation_mix(a, b, u):
    m = a * (1.0 - u) + b * u
    x = unit(m[:, 0])
    z = unit(np.cross(x, m[:, 1]))
    return np.array([x, np.cross(z, x), z]).T


class Rig:
    def __init__(self, x, z, yaw):
        self.x, self.z, self.yaw = x, z, yaw
        self.vx, self.vz, self.omega = 0.0, 0.0, 0.0
        self.feet = [_stance(x, z, yaw, s, 0.0) for s in (1, -1)]
        self.next = 0
        self.swing = -1
        self.phase = 0.0
        self.gait = -pi
        self.touch_age = 10.0
        self.weight = 1.0
        self.walk = self.run = 0.0
        self.head = 0.0
        self.neck_lag = 0.0
        self.recoil = self.sniff = self.bite = 0.0
        self.roar_amount = 0.0
        self.grip_pose = None
        self.grip_blend = 0.0
        self.chin, self.jaw, self.lift = 0.24, 6.0, 0.0
        self.tail = [0.0] * 8
        self.listen = self.focus = self.scent_age = 0.0
        self.alert_side = 1.0
        self.terrain_pitch = 0.0
        self.acceleration = self.last_speed = self.compression = 0.0

    def _advance_feet(self, dt, x, z, yaw, speed):
        contacts = []
        feet = self.feet.copy()
        toes = [0.0, 0.0]
        self.touch_age += dt
        side = self.next
        # Estimate pitch-independent velocity from the root, allowing the
        # controller to backpedal and pivot without mirroring the gait.
        measured = math.hypot(self.vx, self.vz)
        linear = max(measured, speed)
        rotation = abs(self.omega)
        moving = linear > 0.14 or rotation > 0.21
        interval = min(
            1.83, (1.95 + 0.16 * self.run) / max(0.1, linear), 0.73 / max(0.1, rotation)
        )
        interval = max(0.153, interval)
        if self.swing < 0:
            # The first step from rest is shorter. Let both feet settle into
            # a stable pose if motion suddenly stops on an extended stride.
            if self.touch_age > 0.35 and not moving:
                errs = [
                    math.hypot(p[0] - g[0], p[2] - g[2])
                    + 0.32 * abs(_wrap(p[3] - g[3]))
                    for p, g in zip(
                        self.feet,
                        (_stance(x, z, yaw, 1, 0.0), _stance(x, z, yaw, -1, 0.0)),
                    )
                ]
                if max(errs) > 0.79:
                    side = self.next = int(errs[1] > errs[0])
                    moving = True
            if moving and dt > 0.0:
                self.swing = side
                self.phase = 0.0
                self.short = self.touch_age > 0.40
                self.duration = self._duration(interval, linear, rotation)
                self.height = (0.46 + 0.32 * self.run) * (
                    0.55 + 0.45 * ease(linear, 0.1, 1.25)
                )
                self.target = None

        self.walk += (float(self.swing >= 0) - self.walk) * _rate(dt, 6.0)
        if self.swing < 0:
            return feet, toes, contacts

        side = self.swing
        sign = 1 - 2 * side
        # Keep contact cadence in step with a switch from stalk to charge.
        goal_duration = self._duration(interval, linear, rotation)
        self.duration += (goal_duration - self.duration) * _rate(dt, 14.0)
        # Shorten the swing if a sudden reverse or acceleration is
        # stretching the planted leg. Never drag its toes across the water.
        support = self.feet[1 - side]
        stretch = abs((x - support[0]) * sin(yaw) + (z - support[2]) * cos(yaw))
        hurry = 1.0 + 2.65 * ease(stretch, 1.04, 1.85)
        self.phase = min(1.0, self.phase + dt * hurry / self.duration)
        u = self.phase
        self.gait = pi * (side + u - 1.0)
        start = self.feet[side]
        look = self.duration * (1.0 - u) / hurry + 0.50 * interval
        # Predicted future hip and stance for an arc, not just a straight
        # line. Angular prediction is limited on tight in-place turns.
        arc = _clamp(self.omega * look, 0.85)
        c, s = cos(0.5 * arc), sin(0.5 * arc)
        projected_x = x + look * (self.vx * c + self.vz * s)
        projected_z = z + look * (self.vz * c - self.vx * s)
        goal = _stance(projected_x, projected_z, yaw + arc, sign, self.run)
        goal[3] = start[3] + _wrap(goal[3] - start[3])
        if self.target is None:
            self.target = goal
        else:
            lock = 1.0 - ease(u, 0.64, 0.90)
            self.target += (goal - self.target) * _rate(dt, 23.0) * lock
        alpha = ease(u, 0.0, 1.0)
        p = (1.0 - alpha) * start + alpha * self.target
        arch = sin(u * pi)
        p[1] += arch**1.45 * self.height
        p[0] += sign * 0.13 * cos(yaw) * arch
        p[2] -= sign * 0.13 * sin(yaw) * arch
        toes[side] = 0.43 * sin(u * pi * 1.52) * arch
        feet[side] = p
        if u >= 1.0:
            self.touch_age = 0.0
            self.feet[side] = feet[side] = self.target
            self.weight = 0.62 + 0.38 * ease(linear, 0.14, 1.07) + 0.35 * self.run
            contacts.append((float(p[0]), float(p[2]), self.weight))
            self.swing = -1
            self.next = 1 - side
        return feet, toes, contacts

    def _advance_tail(self, dt, counter, coil, rebound):
        prev = counter - 0.077 * self.omega - 0.083 * coil + 0.126 * rebound
        rate = _rate(dt, 12.0)
        for u in range(8):
            self.tail[u] += (prev - self.tail[u]) * rate
            prev = self.tail[u]

    def _duration(self, interval, linear, rotation):
        if linear < 0.18 and rotation < 0.25:
            return 0.54
        return max(0.141, interval * (0.61 if self.short else 1.0))

    def update(
        self,
        dt,
        t,
        x,
        z,
        yaw,
        head_yaw,
        speed,
        roar,
        bite,
        stagger,
        sniff,
        listen=0.0,
        ram=-1.0,
        focus=0.0,
        g=None,
        matrices=True,
    ):
        if dt > 0.0:
            k = _rate(dt, 19.0)
            self.vx += (_clamp((x - self.x) / dt, 16.0) - self.vx) * k
            self.vz += (_clamp((z - self.z) / dt, 16.0) - self.vz) * k
            self.omega += (_clamp(_wrap(yaw - self.yaw) / dt, 2.0) - self.omega) * k
            accel = _clamp((speed - self.last_speed) / dt, 14.0) / 14.0
            self.acceleration += (accel - self.acceleration) * _rate(dt, 5.2)
        self.last_speed = speed
        self.x, self.z, self.yaw = x, z, yaw
        self.run += (ease(abs(speed), 1.5, 3.4) - self.run) * _rate(dt, 8.0)
        feet, toes, contacts = self._advance_feet(dt, x, z, yaw, abs(speed))
        self.recoil += (stagger - self.recoil) * _rate(dt, 15.0)
        self.sniff += (sniff - self.sniff) * _rate(dt, 7.0)
        aim = _clamp(_wrap(head_yaw - yaw), 1.06)
        if self.listen < 0.08 and listen > 0.10:
            self.alert_side = math.copysign(
                1.0, aim if abs(aim) > 0.045 else cos(2.33 * t)
            )
        self.listen += (listen - self.listen) * _rate(
            dt, 16.0 if listen > self.listen else 6.5
        )
        self.focus += (focus - self.focus) * _rate(dt, 5.1)
        self.head += (aim - self.head) * _rate(dt, 9.0 + 4.0 * self.listen)
        # The skull leads a change of focus. Let the base of the neck
        # catch up without delaying the snout's arrival at its target.
        self.neck_lag += (self.head - self.neck_lag) * _rate(dt, 8.6)
        self.bite += (bite - self.bite) * _rate(dt, 33.0)
        bite, sniff, recoil = self.bite, self.sniff, self.recoil
        age = getattr(g, "grab_age", -100.0)
        if -0.37 <= age < grip.STOP:
            self.grip_pose = grip.pose(g, age)
            self.grip_blend = ease(age, -0.305, -0.003) * (
                1.0 - ease(age, 2.37, grip.STOP)
            )
        else:
            # A late evasive roll can cancel a catch. Absorb the last few
            # centimetres of the miss with the neck instead of popping back.
            self.grip_blend = max(0.0, self.grip_blend - dt * 7.8)
        held = self.grip_blend
        if 0.0 <= roar <= 3.0:
            self.roar_amount = ease(roar, 0.0, 0.14)
            self.chin, self.jaw = _chin(roar), _voice(roar)
            self.lift = bell(roar, 1.03, 1.02)
        else:
            self.roar_amount *= math.exp(-9.0 * dt)
        voice = self.roar_amount
        lift = voice * self.lift
        walk, run, gait = self.walk, self.run, self.gait
        listening = self.listen * (1.0 - voice) * (1.0 - bite)
        lookdown = self.focus * (1.0 - listening)
        self.scent_age = self.scent_age + dt if sniff > 0.09 else 0.0
        breath = self.scent_age % 1.93
        # Two close inhalations, then a measured outward sweep of the muzzle.
        pull = sniff * (bell(breath, 0.44, 0.10) + 0.77 * bell(breath, 0.72, 0.11))
        attacking = ease(ram, 0.0, 0.16) * (1.0 - ease(ram, 1.265, 1.62))
        coil = bell(ram, 0.48, 0.23)
        strike = bell(ram, 0.84, 0.077)
        rebound = bell(ram, 1.006, 0.128)
        quiet = (1.0 - 0.80 * listening) * (1.0 - attacking)
        # Load the supporting leg and let the torso compress just after
        # water contact. Keep even an idle animal visibly breathing.
        compression = (
            (0.14 + 0.058 * run)
            * self.weight
            * bell(self.touch_age, 0.10, 0.29 - 0.14 * run)
        )
        # The foot lands in one frame, but the spine should take the load
        # over several. This also keeps the recoil continuous across frames.
        self.compression += (compression - self.compression) * _rate(
            dt, 20.0 + 10.0 * run
        )
        sway = (0.146 * walk * sin(gait - 0.29) + 0.029 * sin(1.32 * t + 0.6)) * quiet
        body_lag = bell(self.touch_age,.173,.109)*self.weight*quiet
        sway += .038*body_lag*sin(gait-.42)
        sway += 0.133 * coil - 0.075 * rebound
        height = (
            3.51
            - self.compression
            + 0.037 * sin(3.5 * t)
            - 0.11 * run
            + 0.18 * lift
            - 0.34 * bite
            - 0.29 * sniff
            - 0.16 * recoil
            + 0.057 * listening
            - 0.041 * lookdown
        )
        altitude = wading(x, z, origin=getattr(g, "beastfloor", None))
        neck_turn, tail_turn = wallguard.bend(
            self, "rex", t, x, altitude, z, yaw, getattr(g, "gone", ())
        )
        neck_turn *= (1.0 - held) * (1.0 - attacking)
        height += attacking * (_ram_height(ram) - height) + altitude
        surge = _ram_stride(ram) + 0.021 * strike - 0.082 * self.acceleration * quiet
        # Reaching down costs horizontal range. Recover it with the planted
        # legs rather than letting the muzzle miss the wall on a slope.
        surge += (
            bell(ram, 0.84, 0.213)
            * self.terrain_pitch
            * (-1.33 + 1.52 * self.terrain_pitch)
        )
        pitch = 0.209 + 0.098 * sin(1.44 * t - 0.48) + 0.051 * sin(2.25 * t + 0.42)
        pitch += run * (0.24 - pitch)
        pitch += lookdown * (0.508 - pitch)
        pitch += listening * (0.051 - pitch)
        pitch += voice * (self.chin - pitch)
        pitch += sniff * (0.818 - pitch) - 0.044 * pull + 0.026 * sniff * sin(4.6 * t)
        pitch += bite * (0.658 - pitch) - 0.205 * recoil
        pitch += quiet * (0.026 * sin(t * 4.4) + walk * 0.044 * cos(gait * 2.0 - 0.6))
        pitch += attacking * (_ram_pitch(ram) - pitch)
        scan = 0.089 * sniff * sin(3.4 * t + 0.4) + quiet * 0.032 * sin(t * 3.7)
        theta = yaw + (self.head + scan + 0.018 * sin(t * 14.0) * lift) * (
            1.0 - attacking
        )
        theta += attacking * (
            0.215 * coil - 0.115 * rebound + 0.063 * bell(ram, 1.21, 0.15)
        )
        if g is not None and g.state == "recoilcar" and g.overturn:
            # Heave the snout beneath the cage, then carry through to the side.
            lift_car = bell(ram, 1.063, 0.166) * (1.0 if g.overturn.strong else 0.45)
            pitch -= 0.35 * lift_car
            theta += 0.2 * g.ram_side * lift_car
        # A low nose must clear the rising bank ahead of the planted feet.
        rise = (
            wading(x + 5.1 * sin(theta), z + 5.1 * cos(theta), origin=altitude)
            - altitude
        )
        slope = _clamp(rise / 4.7, 0.37)
        self.terrain_pitch += (slope - self.terrain_pitch) * _rate(dt, 10.0)
        # On intermediate ticks the springs, foot contacts, wall response,
        # breath and tail must still advance. Defer only the visual transforms.
        if not matrices and not held:
            self._advance_tail(dt, 0., coil, rebound)
            return None, contacts
        hip = np.array(
            [
                x + sway * cos(yaw) + surge * sin(yaw),
                height,
                z - sway * sin(yaw) + surge * cos(yaw),
            ]
        )
        pelvis = yaw + 0.037 * cos(gait) * walk * quiet + 0.083 * coil - 0.074 * rebound
        m = T(*hip) @ Y(pelvis) @ scale(S) @ T(*-rest[7, :3, 3]) @ rest

        def twist(i, end, r):
            m[i : end + 1] = at(r, m[i, :3, 3]) @ m[i : end + 1]

        pitch -= self.terrain_pitch * min(1.0, sniff + bite + lookdown + attacking)
        gape = 6.5 + 3.0 * sin(2.67 * t) + 9.0 * max(0.0, sin(t * 1.85 - 2.77)) ** 8
        gape += run * (18.0 + 5.0 * sin(gait * 2.0) - gape)
        pitch += quiet*(.017*body_lag+.024*pull-.016*sin(t*2.26)) + .027*voice*sin(t*13.8)
        gape += voice * (self.jaw - gape + 1.21*sin(t*22.7))
        gape += listening * (2.1 - gape)
        gape += sniff * (4.2 - gape) + 3.5 * pull
        # A low lunge opens the jaw and then snaps it shut at the target.
        gape += ease(bite, 0.0, 0.57) * (42.0 - gape)
        gape += ease(bite, 0.71, 0.985) * (3.0 - gape)
        gape += (
            recoil * (33.0 - gape) + 0.83 * sin(15.0 * t) + 0.92 * sin(t * 21.0) * lift
        )
        gape += attacking * (_ram_jaw(ram) - gape)
        if held:
            socket, skull_goal, thorax, gap = self.grip_pose
            gape += (gap - gape) * held
        lean = 0.19 + pitch * 0.48 - 0.067 * lift + 0.030 * self.acceleration * quiet
        bank = (
            (0.035 * walk * sin(gait) - 0.048 * self.omega) * quiet
            - 0.071 * coil
            + 0.053 * rebound
        )
        twist(7, 47, Y(pelvis) @ Z(bank) @ X(lean) @ Y(-pelvis))
        # Rib motion stays local to the chest rather than stretching the neck.
        expansion = 0.012 * sin(3.25 * t - 0.34) * quiet + 0.012 * pull + 0.021 * coil
        twist(
            8,
            9,
            Y(pelvis)
            @ np.diag([1.0 + expansion, 1.0 + 0.53 * expansion, 1.0, 1.0])
            @ Y(-pelvis),
        )
        # Distribute the avoidance turn over the ribs and four cervical
        # joints. Keep the jaw animation rigid and do not alter a grab.
        if abs(neck_turn) > 0.001:
            twist(8, 47, Y(neck_turn * 0.39))
            theta += neck_turn * 0.61
        end = pelvis
        drag = _clamp(self.head - self.neck_lag, 0.27) * quiet * (1.0 - held)
        for i, w in ((10, 0.22), (11, 0.18), (12, 0.24), (13, 0.36)):
            start = end
            end = (
                start + (theta - pelvis) * w + drag * (-0.23, -0.12, 0.11, 0.24)[i - 10]
            )
            twist(i, 29, Y(end) @ X((pitch - lean) * w) @ Y(-start))
        cant = (
            0.064 * sin(t * 2.18) * quiet
            + 0.082 * sniff * cos(t * 2.96)
            + 0.17 * recoil
            + 0.033 * lift * sin(12.0 * t)
            + 0.152 * listening * self.alert_side
            + 0.125 * coil
            - 0.19 * rebound
        )
        # Counter the stride and banking in the skull while tracking prey.
        track = quiet * (1.0 - held) * (1.0 - bite) * (1.0 - voice) * (1.0 - sniff)
        cant -= track * (0.68 * bank + 0.14 * drag)
        stabilize = track * (0.034 * walk * cos(2.0 * gait - 0.6) + 0.012 * body_lag)
        twist(
            13, 29, Y(theta) @ Z(cant) @ X(-0.08 - gape * 0.003 - stabilize) @ Y(-theta)
        )
        if held:
            # Stabilize the socket through sweeps without detaching the head
            # from the cervical chain. Distribute the turn along bones 10–13.
            def current(j):
                w = m[j, :3, :3] @ rest[j, :3, :3].T
                return w / np.linalg.norm(w[:, 0])

            def align(j, last, basis):
                old = current(j)
                if held < 1.0:
                    basis = _rotation_mix(old, basis, held)
                diff = eye()
                diff[:3, :3] = basis @ old.T
                twist(j, last, diff)
                return basis

            # Blend only the socket and the rotations during entry/exit.
            # Matrix interpolation would briefly squash the head and teeth.
            if held < 1.0:
                origin = m[13, :3, 3] + current(13) @ grip.SOCKET
                socket = origin + held * (socket - origin)
            align(7, 47, thorax)
            for joint, u in ((10, 0.17), (11, 0.35), (12, 0.61)):
                align(joint, 29, _rotation_mix(thorax, skull_goal, u))
            skull_now = align(13, 29, skull_goal)
            # The feet remain planted in world space. The pelvis takes up
            # changes in attack distance before leg IK runs below.
            m[7:, :3, 3] += socket - m[13, :3, 3] - skull_now @ grip.SOCKET
        m[14] = m[13] @ base[14] @ Z((gape - 33.0) * pi / 180.0)
        for i in (15, 16, 17):
            m[i] = (
                m[i - 1] @ base[i] @ Z((gape - 26.0) * 0.004 + 0.037 * sin(11 * t + i))
            )
        blink = max(
            bell(t % 17.8, u, 0.056)
            for u in (1.04, 3.23, 6.58, 10.67, 11.9, 15.3, 17.08)
        )
        blink = max(blink * (1.0 - 0.73 * listening), bell(ram, 0.838, 0.075))
        # The eye turns toward a new sound slightly before the skull follows.
        gaze = _clamp((aim - self.head) * 0.61, 0.244) * (1.0 - attacking)
        gaze += 0.048 * quiet * math.tanh(5.1 * sin(t * 3.21 + 0.28 * sin(6.0 * t)))
        skull = eye()
        axis = m[13, :3, :3] @ rest[13, :3, :3].T
        skull[:3, :3] = axis / np.linalg.norm(axis[0])
        close = 1.66 * blink + 0.116 * lookdown - 0.107 * listening
        for i, side in ((18, 1.0), (22, -1.0)):
            hinge = skull @ Y(0.77 * side)
            twist(i, i, hinge @ X(0.58 * close) @ hinge.T)
            twist(i + 3, i + 3, hinge @ X(-0.30 * close) @ hinge.T)
            twist(i + 1, i + 2, Y(gaze) @ Y(theta) @ X(0.065 * lookdown) @ Y(-theta))
        for i in (30, 38):
            arm = (1 if i == 30 else -1) * 0.145 * sin(gait + 0.2) * walk + 0.06 * sin(
                t * 3.7
            )
            arm = arm * quiet + 0.32 * coil - 0.20 * strike + 0.13 * rebound
            twist(i, i + 7, Y(pelvis) @ X(arm) @ Y(-pelvis))
        # Spread turn inertia along the tail, with a slower trailing tip.
        counter = 0.0
        if held:
            counter = (
                -held * 0.075 * float(skull_goal[:3, 2] @ [cos(yaw), 0.0, -sin(yaw)])
            )
        self._advance_tail(dt, counter, coil, rebound)
        for u in range(8):
            prev = self.tail[u]
            flick = (0.082 * sin(1.51 * t - 0.56 * u) + 0.023 * sin(gait - 0.6 * u)) * (
                1.0 - 0.63 * listening
            ) + prev
            droop = 0.056 * sin(1.85 * t - 0.62 * u) - 0.014
            droop += .019*walk*sin(2*gait-.79*u)+.026*voice*sin(t*6.32-.7*u)
            droop += 0.053 * bell(ram, 0.82 + 0.07 * u, 0.21) - 0.034 * bell(
                ram, 1.12 + 0.07 * u, 0.19
            )
            flick += (
                tail_turn * (0.268, 0.232, 0.174, 0.13, 0.089, 0.052, 0.034, 0.021)[u]
            )
            twist(70 + u, 77, Y(pelvis + flick) @ X(droop) @ Y(-pelvis))
        for i, n in enumerate((48, 59)):
            p = feet[i].copy()
            p[1] += wading(p[0], p[2], origin=altitude)
            leg(m, n, p, toes[i])
        return m, contacts
