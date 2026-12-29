"""A coupled bite and throw, in metres and seconds.

The animated skull and survivor both reference grip.anchor.  At the instant
the mouth opens, use the tangent of the grip for the release velocity.
The subsequent motion is independent of the camera and the skeleton rate.
"""

from math import atan2, cos, sin, pi, hypot
import numpy as np
import land
import navigation as nav
import grip
from geometry import ease
from predator import clamp

RELEASE = grip.RELEASE
RECOVERY = 1.22
STEP = 1.0 / 120.0
HEIGHT = 0.36
GRAVITY = 9.81


def sweep(g, point, velocity):
    # Sample a swept sphere along a ballistic arc in short substeps. A
    # collision removes normal velocity and deflects the body off the solid.
    # Carry timing is selected once, so both rigs share the landing instant.
    x, y, z = map(float, point)
    vx, vy, vz = map(float, velocity)
    frames = [(x, y, z)]
    floor = nav.surface(x, z)
    bump = -1.0
    for k in range(245):
        px, pz = x + vx * STEP, z + vz * STEP
        py = y + vy * STEP - 0.5 * GRAVITY * STEP**2
        vy -= GRAVITY * STEP
        # Stay below elevated decks when the throw happens under one.
        for deck in nav.PLATFORMS:
            if deck == nav.LOOKOUT and nav.TOWER in g.gone:
                continue
            if nav.on(deck, px, pz, 0.15) and y <= deck[5] - 0.62 < py:
                vy *= -0.28
                py = deck[5] - 0.62
                if bump < 0:
                    bump = (k + 1) * STEP
        nx, nz = nav.collide(px, pz, py - 0.57, 0.49, gone=g.gone)
        for _ in range(2):
            nx, nz = nav.collide(nx, nz, py - 0.57, 0.49, gone=g.gone)
        ax, az = nx - px, nz - pz
        diff = hypot(ax, az)
        if diff > 1.0e-6:
            if bump < 0:
                bump = (k + 1) * STEP
            nxv, nzv = ax / diff, az / diff
            vn = min(0.0, nxv * vx + nzv * vz)
            vx = 0.70 * vx - 1.0 * vn * nxv
            vz = 0.70 * vz - 1.0 * vn * nzv
            # A low object under a falling body can be wider than a
            # single substep. Redirect early, rather than crossing its centre.
            if diff > 0.09:
                nx, nz = px + nxv * 0.09, pz + nzv * 0.09
        floor = nav.surface(nx, nz)
        x, y, z = nx, py, nz
        if py <= floor + HEIGHT:
            x, z = nav.collide(x, z, floor, 0.42, gone=g.gone)
            y = nav.surface(x, z) + HEIGHT
            frames.append((x, y, z))
            break
        frames.append((x, y, z))
    count = len(frames) - 1
    # Friction on the wet quarry floor or loose forest litter.
    slide = 0.53 if land.ground(x, z) < 0 else 0.43
    for k in range(1, 71):
        amount = 0.84 * max(0.0, 1.0 - k * STEP / slide) ** 1.42
        px, pz = x + vx * STEP * amount, z + vz * STEP * amount
        x, z = nav.collide(px, pz, nav.surface(px, pz), 0.40, gone=g.gone)
        frames.append((x, nav.surface(x, z) + HEIGHT, z))
    return np.array(frames), count * STEP, bump


class Capture:
    def init_capture(self):
        self.grabbed_at = -100.0
        self.captured = self.ambush = False
        self.grab_side = 1
        self.grab_angle = self.throw_angle = 0.0
        self.grab_point = np.zeros(3)
        self.grab_root = self.grab_origin = (0.0, 0.0, 0.0)
        self.air_span = 1.23
        self.grounded_age = -100.0
        self.grabs = 0
        self.land_at = self.cast_at = -100.0
        self.catch_pan = self.catch_elev = 0.0
        self.grab_floor = 0.0
        self.jaw_aim = False

    def ambush_start(self):
        self.ambush = True
        self.first = False
        self.x, self.z = 0.0, 2.3
        self.dx, self.dz = -2.6, -9.25
        self.floor = nav.surface(self.x, self.z)
        self.beastfloor = nav.surface(self.dx, self.dz)
        self.head = self.yaw = atan2(self.x - self.dx, self.z - self.dz)
        self.elev, self.pan = -0.026, -0.175
        self.last_seen = (self.x, self.z)
        self.next("windup")

    @property
    def grab_age(self):
        if self.captured:
            return self.t - self.grabbed_at
        if self.state == "snap" and self.jaw_aim and not self.damage_done:
            return min(-0.00001, self.elapsed - 0.37)
        return -100.0

    def line_up(self):
        # Once a charge locks, the dinosaur cannot turn to follow a roll.
        # A little head tracking is possible within the width of the snout.
        x, z = self.target
        distance = hypot(self.dx - x, self.dz - z)
        self.jaw_aim = 3.88 <= distance <= 6.55
        if not self.jaw_aim:
            return
        delta = hypot(self.x - x, self.z - z)
        adjust = ease(self.elapsed, 0.04, 0.33) * (1.0 - ease(delta, 1.04, 1.64))
        if (
            self.dodging
            or self.high
            or self.hidden
            or not 3.96 <= self.distance <= 6.37
        ):
            adjust = 0.0
        x, z = x + (self.x - x) * adjust, z + (self.z - z) * adjust
        self.grab_root = (self.dx, self.beastfloor, self.dz)
        self.grab_angle = atan2(x - self.dx, z - self.dz)
        self.grab_origin = (x, nav.surface(x, z) + 1.18, z)
        self.grab_side = 1 if self.grabs % 2 == 0 else -1

    def plan_throw(self):
        # Choose between left and right and prefer a clear swing and
        # landing. A cramped corner can still cause a real wall impact.
        best = None
        preferred = self.grab_side
        for side in (preferred, -preferred):
            self.grab_side = side
            at = grip.anchor(self, RELEASE)
            velocity = grip.velocity(self, RELEASE)
            path, span, bump = sweep(self, at, velocity)
            score = -0.16 * (side != preferred)
            if bump >= 0:
                score -= 8.0 + 3.0 * (span - bump)
            for a in (0.22, 0.48, 0.72, 1.1, 1.4, 1.7, 1.9, 2.02):
                x, y, z = grip.anchor(self, a)
                u, v = nav.collide(x, z, y - 0.66, 0.50, gone=self.gone)
                score -= min(4.0, hypot(u - x, v - z) * 5.0)
            for x, y, z in path[1::5]:
                u, v = nav.collide(x, z, nav.surface(x, z), 0.52, gone=self.gone)
                score -= min(0.50, hypot(u - x, v - z))
            if best is None or score > best[0]:
                best = (score, side, path, span, bump, velocity)
            if score >= -0.001:
                break
        _, self.grab_side, self.arc, self.air_span, self.bump_at, self.velocity = best
        self.throw_angle = atan2(self.velocity[0], self.velocity[2])

    def catch(self, through_fence):
        self.grab_root = (self.dx, self.beastfloor, self.dz)
        self.grab_origin = (self.x, self.floor + 1.18, self.z)
        self.grab_angle = atan2(self.x - self.dx, self.z - self.dz)
        self.grab_floor = self.floor
        self.grabbed_at = self.t
        self.grabs += 1
        self.grab_point = np.array(self.grab_origin)
        self.grounded_age = -100.0
        self.captured = True
        self.next("seized")
        self.plan_throw()
        self.cast_at = self.t + RELEASE
        self.land_at = self.cast_at + self.air_span
        self.bounced = self.flung = self.landed = self.gasped = False
        self.lasthit = self.t
        self.shakes.append((self.t, 3.24))
        self.audio.play("grapple", gain=0.91)
        # Split the existing attack cost across the clamp and impact.
        scale = getattr(self,"dino_damage",1)
        total = (21 if through_fence else 36) * scale
        pinch = min(max(0, self.hp - 1), (10 if through_fence else 16) * scale)
        self.hp -= pinch
        self.fall_damage = total - pinch
        self.catch_pan = self.pan
        self.catch_elev = self.elev
        self.catch_orbit = self.orbit
        self.cam_turn = 0.0
        self.cam_lift = 0.0
        self.cine_focus = self.grab_point.copy()
        self.cine_scale = 0.0

        # The near flank gives a clear profile of the grip. Turn back
        # toward the animal on landing, preserving any manual mouse input.
        def delta(a):
            return (a + pi) % (2 * pi) - pi

        angle = -self.grab_angle - self.grab_side * 0.43
        if abs(delta(angle - self.pan)) > 2.13:
            angle = -self.grab_angle + self.grab_side * 0.65
        self.hold_turn = delta(angle - self.pan)
        self.exit_turn = self.hold_turn + delta(
            atan2(self.dx - self.arc[-1, 0], self.arc[-1, 2] - self.dz) - angle - 0.093
        )
        self.cine_roll = 0.0
        self.alert_until = self.t
        self.ladder = None
        self.charge_eta = 99.0
        self.low = self.running = self.wall = self.onedge = False
        self.vx = self.vz = self.vertical = 0.0
        self.lastroll = -100.0
        self.noise = 0.0
        self.motion_x = self.motion_z = 0.0
        self.first = False
        # Cut off a throw still in the wind-up. An already airborne flare
        # keeps burning and may divert the animal as soon as it lets go.
        if self.release > self.t:
            self.airborne = self.bait = False
            self.lastthrow = self.release = -100.0
            self.flare = None
            self.used -= 1

    def carried(self, dt):
        age = self.grab_age
        self.walk *= max(0.0, 1.0 - dt * 14)
        self.crouch *= max(0.0, 1.0 - dt * 12)
        self.run *= max(0.0, 1.0 - dt * 12)
        self.interact_held = False
        self.stamina = min(1.0, self.stamina + 0.16 * dt)
        if age < RELEASE:
            self.grab_point = grip.anchor(self, age)
            for when, power in ((0.14, 1.12), (1.10, 1.31), (1.42, 1.62), (1.97, 1.81)):
                if age - dt < when <= age:
                    self.shakes.append((self.t, power))
        else:
            if not self.flung:
                self.flung = True
                self.audio.play("fling", pan=self.grab_side * 0.23, gain=0.94)
            air = age - RELEASE
            i = min(len(self.arc) - 1, air / STEP)
            j = int(i)
            self.grab_point = self.arc[j] + (
                self.arc[min(j + 1, len(self.arc) - 1)] - self.arc[j]
            ) * (i - j)
            if self.bump_at >= 0 and air >= self.bump_at and not self.bounced:
                self.bounced = True
                self.shakes.append((self.t, 1.46))
                self.audio.play("hit", gain=0.41)
        self.x, _, self.z = map(float, self.grab_point)
        self.floor = nav.surface(self.x, self.z)
        self.direct_camera(dt)
        if self.t >= self.land_at:
            self.grounded_age = b = self.t - self.land_at
            if not self.landed:
                self.landed = True
                self.lasthit = self.t
                self.hp = max(0, self.hp - self.fall_damage)
                wet = land.ground(self.x, self.z) < -0.003
                self.audio.play("plunge" if wet else "tumble", gain=0.92)
                self.splash(self.x, self.z, 1.29, 3.77)
                if not wet:
                    self.forest_steps.append(
                        (self.t, self.x, self.floor, self.z, 0.94, self.grabs * 3)
                    )
            if b >= 0.22 and b - dt < 0.22:
                self.splash(self.x, self.z, 0.62, 0.86)
            if self.hp <= 0:
                if b > 0.78:
                    self.result = "lost"
                    self.audio.play("lose")
                return
            if b > 0.38 and not self.gasped:
                self.gasped = True
                self.audio.play("gasp", gain=0.83)
            if b >= RECOVERY:
                self.captured = False
                self.facing = pi - self.throw_angle
                self.next_sense = 0.0
                self.lastaction = self.t
                self.note("Back on your feet", 0.86)

    def direct_camera(self, dt):
        age = self.grab_age
        air = age - RELEASE
        ground = self.t - self.land_at
        u = ease(age, 0.0, 0.62)
        width = ease(age, 1.46, 2.71) * (1.0 - ease(ground, -0.21, 1.04))
        rest = ease(ground, 0.20, RECOVERY)
        high = ease(age, 0.18, 0.92) * (1.0 - ease(air, -0.27, 0.64))
        towards = ease(air, 0.24, 1.42)
        side = self.grab_side
        free = (-self.grab_angle - self.catch_pan - self.hold_turn + pi) % (2 * pi) - pi
        turn = (
            self.hold_turn * u
            + free * ease(air, -0.62, 0.19) * (1.0 - towards)
            + (self.exit_turn - self.hold_turn) * towards
        )
        rise = u * (
            -0.065
            + 0.238 * high
            - 0.092 * width
            - 0.071 * ease(ground, 0.08, 0.69)
            - self.catch_elev
        )
        self.pan = (self.pan + turn - self.cam_turn + pi) % (2 * pi) - pi
        self.elev = clamp(self.elev + rise - self.cam_lift, -1.065, 0.515)
        self.cam_turn, self.cam_lift = turn, rise
        self.cine_scale = ease(age, 0.0, 0.38) * (1.0 - rest)
        self.cine_roll = side * (
            0.034 * ease(age, 0.11, 0.61) * (1.0 - towards)
            - 0.061 * ease(age, 1.58, 2.0) * (1.0 - ease(air, 0.0, 0.58))
            + 0.019 * ease(ground, -0.24, 0.0) * (1.0 - rest)
        )
        # A steady horizon through the shake. Transfer to a tracking shot
        # over the flight, decelerating as the survivor meets the ground.
        a = self.grab_angle
        d = np.array((sin(a), 0.0, cos(a)))
        across = np.array((cos(a), 0.0, -sin(a)))
        base = np.array(self.grab_root) + d * 4.53
        base[1] = (
            self.grab_root[1]
            + 1.28
            + 3.02 * ease(age, 0.18, 0.875)
            - 0.45 * ease(age, 0.90, 1.57)
        )
        lift = base * 0.59 + self.grab_point * 0.41
        lift += across * side * 0.40 * ease(age, 1.60, 2.0)
        track = self.grab_point.copy()
        track -= d * 0.44
        track -= (
            across
            * side
            * (0.91 * ease(air, 0.05, 0.41) + 0.57 * ease(air, 0.34, 0.83))
        )
        track[1] += 0.67 * ease(ground, -0.61, -0.07)
        track[1] = max(track[1], self.floor + 0.88)
        w = ease(air, -0.28, 0.41)
        self.cine_focus = lift * (1.0 - w) + track * w
        self.cine_distance = (
            4.94 + 1.72 * width + 0.69 * ease(ground, -0.12, 0.34)
        ) * clamp(1.0 + 0.105 * (self.orbit - self.catch_orbit), 0.77, 1.37)
