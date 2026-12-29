"""Weapons in an open car. The camera finds a target, the barrel resolves the hit."""

from math import sin, cos, pi, atan2
import numpy as np
from geometry import unit, Y
from predator import FLIGHT, clamp, damp
from species import chassis, transform
from motor_mesh import pilot
import navigation as nav

CAST_TIME = 0.437
STEP = 1 / 120


def flare_position(g, age):
    """The same swept trajectory drives the light, model and trailing sparks."""
    step = np.clip(np.asarray(age) / STEP, 0, len(g.flare_path) - 1)
    i = step.astype(int)
    w = (step - i)[..., None]
    return (
        g.flare_path[i] * (1.0 - w)
        + g.flare_path[np.minimum(i + 1, len(g.flare_path) - 1)] * w
    )


def launch(g, origin, ray, launcher):
    car = g.ride
    # Inherit vehicle velocity at the instant the source leaves the driver.
    vel = unit(ray) * (32.5 if launcher else 11.65)
    vel[1] += 3.12 if launcher else 4.65
    vel += np.array([sin(car.yaw), 0.0, -cos(car.yaw)]) * car.speed
    vel[1] += car.climb_rate
    g.throwdir = atan2(ray[0], -ray[2])
    g.originTime = g.release
    g.origin = np.array(origin, dtype=float)
    g.fire_rot = (
        Y(-g.throwdir)
        if launcher or g.hand_rotation is None
        else g.hand_rotation.copy()
    )
    samples = [g.origin]
    gravity = 9.81
    for _ in range(680 if car.model == 8 else 362):
        point = samples[-1]
        vel[1] -= gravity * STEP
        q = point + vel * STEP
        if car.model < 7:
            q[0], q[2] = nav.bounds(q[0], q[2])
        ground = nav.landing(q[0], q[2], point[1], g.gone) + 0.094
        if q[1] <= ground:
            q[1] = ground
            samples.append(q)
            break
        if nav.blocked(*point, *q, not g.broken, wide=0.032, gone=g.gone):
            # A ricochet loses most of the horizontal energy. Drop against
            # the near face of a wall instead of placing the lure behind it.
            vel[0] *= -0.14
            vel[2] *= -0.14
            vel[1] = min(-0.75, vel[1])
            if not g.flare_ping:
                g.flare_ping = (g.release + len(samples) * STEP, tuple(point))
            q = point + vel * STEP
            if nav.blocked(*point, *q, not g.broken, gone=g.gone):
                q = point.copy()
                q[1] -= 0.01
                if nav.blocked(*point, *q, not g.broken, gone=g.gone):
                    break
        samples.append(q)
    g.flare_path = np.array(samples)
    x, y, z = g.flare_path[-1]
    g.flare_span = max(STEP, (len(samples) - 1) * STEP)
    g.flare = (x, z)
    g.flare_y = max(0.0, y - 0.094)
    g.airborne = g.bait = True


class RoadCombat:
    def equip_driver(self):
        self.draw_blend = 0.0
        self.drive_target = None
        self.hand_point = self.hand_rotation = None
        self.car_throw = -100.0
        self.flare_span = FLIGHT
        self.flare_path = self.flare_ping = None
        self.raise_until = -100.0
        self.press_until = -100.0
        self.car_sounds = []
        self.snapshot = None
        self.snap_until = -100.0

    @property
    def drive_flare(self):
        return bool(self.ride and self.t - self.car_throw < 0.84 and not self.overturn)

    @property
    def driving_ready(self):
        return bool(
            self.ride
            and (not getattr(self.ride, "sealed", False) or getattr(self.ride,"edition",-1)==12)
            and not getattr(self.ride, "diving", False)
            and not self.overturn
            and not self.recovery
            and not (self.clutched and self.raider.pull >= 1.0)
        )

    @property
    def drive_combat(self):
        return bool(
            self.driving_ready
            and (
                self.drive_flare
                or self.aiming
                or self.firing
                or self.pending_shot
                or self.load_frac >= 0
                or self.t < self.raise_until
                or self.shot_age < 0.63
            )
        )

    @property
    def show_driver_weapon(self):
        return self.driving_ready and (self.draw_blend > 0.001 or self.drive_flare)

    def stow_driver(self):
        if (
            self.car_throw >= 0
            and self.t < self.release
            and self.car_throw == self.lastthrow
            and self.t - self.car_throw < CAST_TIME
        ):
            self.release = self.lastthrow = -100.0
            self.airborne = self.bait = False
            self.flare = None
            self.used = max(0, self.used - 1)
        self.cancel_actions()
        self.draw_blend = self.aim_blend = 0.0
        self.car_throw = self.raise_until = self.press_until = -100.0
        self.drive_target = self.snapshot = None

    def driver_pivot(self):
        if getattr(self.ride,"edition",-1)==12:
            return np.array(self.ride.rail_eye)
        seat = np.array(pilot(self.ride.rig))
        return transform(chassis(self.ride), seat + [0, 0.52, 0])

    def close_target(self):
        """A close contact counter aims into the animal's near shoulder."""
        return transform(
            chassis(self.ride, self.t),
            (
                -1.46 if self.ride.kind else -1.61,
                1.26 if self.ride.kind else 1.43,
                0.61,
            ),
        )

    def quick_target(self):
        if not self.driving_ready or self.drive_flare or self.weapon == 5:
            return
        if self.clutched:
            return self.close_target()
        if self.raider and self.raider.mode == "pounce" and not self.aiming:
            a = self.raider
            return np.array([a.x, a.y + 1.0, a.z])

    def driver_throw(self):
        if not self.driving_ready:
            return
        if not self.ready or self.active or self.t < self.release:
            self.note("Flare still burning", 0.95)
            return
        self.cancel_actions()
        self.lastthrow = self.car_throw = self.t
        self.hand_point = self.hand_rotation = None
        self.release = self.t + CAST_TIME
        self.flare_path = self.flare_ping = None
        self.flare_span = FLIGHT
        self.throwdir = self.ride.yaw + pi if self.rear else self.pan
        self.throw_pitch = clamp(self.elev, -0.4, 0.46) if not self.rear else 0.015
        self.drive_target = self.driver_pivot() + self.throw_ray() * 12
        self.flare = nav.bounds(self.drive_target[0], self.drive_target[2])
        self.flare_y = nav.surface(*self.flare)
        self.airborne = self.bait = True
        self.used += 1
        self.audio.play("throw", gain=0.69)
        self.audio.play("striker", gain=0.87, pan=-0.22)

    def throw_ray(self):
        c = cos(self.throw_pitch)
        return np.array(
            [sin(self.throwdir) * c, sin(self.throw_pitch), -cos(self.throwdir) * c]
        )

    def driver_tick(self, dt):
        if self.flare_ping and self.t >= self.flare_ping[0]:
            x, _, z = self.flare_ping[1]
            self.sound_at("steel", x, z, 0.55)
            self.flare_ping = None
        while self.car_sounds and self.car_sounds[0][0] <= self.t:
            _, cue, pan, gain = self.car_sounds.pop(0)
            self.audio.play(cue, pan=pan, gain=gain)
        if not self.driving_ready:
            if self.ride and (self.draw_blend or self.pending_shot or self.drive_flare):
                self.stow_driver()
            return
        if self.pending_shot and self.t > self.press_until:
            self.pending_shot = False
        self.draw_blend = damp(
            self.draw_blend,
            1.0 if self.drive_combat else 0.0,
            18.0 if self.drive_combat else 10.0,
            dt,
        )
        if self.draw_blend < 0.001:
            self.draw_blend = 0.0
        if self.drive_flare:
            self.drive_target = self.driver_pivot() + self.throw_ray() * 12
            if self.release <= self.t and self.flare_path is None:
                hand = self.hand_point
                if hand is None or np.linalg.norm(hand - self.driver_pivot()) > 1.7:
                    hand = self.driver_pivot() + self.throw_ray() * 0.49
                else:
                    # Last pose was drawn one simulation step before release.
                    hand = (
                        hand
                        + np.array([sin(self.ride.yaw), 0.0, -cos(self.ride.yaw)])
                        * self.ride.speed
                        * dt
                    )
                launch(self, hand, self.throw_ray(), False)
                self.audio.play(
                    "flyby", gain=0.62, pan=sin(self.throwdir - self.pan) * 0.65
                )
        if self.snapshot is not None and self.t > self.snap_until:
            self.snapshot = None

    def driver_aim(self, cam, ray):
        # Clutch and leap counters have their own very close aim point.
        if self.drive_flare:
            return self.drive_target
        target = self.quick_target()
        if target is None and self.snapshot is not None and self.t < self.snap_until:
            target = transform(chassis(self.ride), self.snapshot)
        if target is None:
            ray = unit(np.asarray(ray))
            source = np.asarray(cam)
            min_dist = max(0.25, float((self.driver_pivot() - source) @ ray) - 0.86)
            dist = 65.0
            for _, p, r, _ in self.target_volumes():
                delta = np.asarray(p) - source
                t = float(delta @ ray)
                if min_dist < t < dist and float(delta @ delta) - t * t < r * r:
                    dist = t
            if nav.blocked(
                *(source + ray * min_dist),
                *(source + ray * dist),
                not self.broken,
                gone=self.gone,
            ):
                lo, hi = min_dist, dist
                for _ in range(9):
                    mid = (lo + hi) * 0.5
                    if nav.blocked(
                        *(source + ray * min_dist),
                        *(source + ray * mid),
                        not self.broken,
                        gone=self.gone,
                    ):
                        hi = mid
                    else:
                        lo = mid
                dist = max(min_dist + 0.95, hi)
            target = source + ray * dist
        self.drive_target = target
        return target

    def drive_shot(self, cam, ray, k):
        target = self.driver_aim(cam, ray)
        pivot = self.driver_pivot()
        position = self.muzzle.copy()
        if (
            not 0.09 < np.linalg.norm(position - pivot) < 1.6
            or not self.show_driver_weapon
        ):
            position = pivot
        if nav.blocked(*pivot, *position, not self.broken, gone=self.gone):
            position = pivot
        return position, unit(target - position)

    def shot_foley(self, k):
        self.audio.play("cagering", gain=(0.42 if k in (1, 3, 5) else 0.65), pan=-0.16)
        if k == 5:
            return
        when = self.t + (0.54 if k == 2 else 0.45 if k == 4 else 0.22)
        self.car_sounds.append((when, "case", 0.31, 0.49 if k == 2 else 0.36))
        self.car_sounds.sort()
