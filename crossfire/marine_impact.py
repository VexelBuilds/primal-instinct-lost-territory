"""Watercraft impacts, overboard motion and spray in simulation time."""

from math import atan2, cos, exp, pi, sin
from types import SimpleNamespace

import land
import navigation as nav
import numpy as np
from geometry import X, Y, Z, ease
from predator import clamp

RESURFACE = 0.52


def _landing(g, car, side, speed):
    """Find a swimmable arc with room to clear the seat and return to the ski."""
    c, s = cos(car.yaw), sin(car.yaw)
    carry = clamp(speed * 0.105, -1.4, 2.15)
    shallows = None
    # Try the impact normal first. Banks and piers can force the rider to
    # tumble off the other side or over the stern instead.
    for reach, lead in ((2.18, carry), (1.66, 0), (1.25, 0), (0.55, -2.4), (0.55, 2.4)):
        for sign in (side, -side):
            dx, dz = sign * reach * c + lead * s, sign * reach * s - lead * c
            x, z = car.x + dx, car.z + dz
            bed = land.ground(x, z)
            if (
                bed > -0.60
                or (shallows and bed > -1.05)
                or nav.blocked(x, 0.34, z, car.x, car.y + 1, car.z, gone=g.gone)
            ):
                continue
            for i in range(1, 8):
                px, pz = car.x + dx * i / 7, car.z + dz * i / 7
                deck = nav.province.bridge_at(px, pz, g.gone)
                if (
                    (deck is not None and deck < 3)
                    or nav.dock(px, pz, g.gone) is not None
                    or land.ground(px, pz) > -0.14
                    or nav.collide(px, pz, 0, 0.46, gone=g.gone, afloat=True)
                    != (px, pz)
                    or any(
                        other is not car
                        and abs(other.y) < 2.45
                        and other.outside(px, pz, 0.46) != (px, pz)
                        for other in g.vehicles
                    )
                ):
                    break
            else:
                if bed <= -1.05:
                    return x, z, sign
                # If only a bank is in reach, let the rider stand up in
                # waist-deep water instead of forcing a swim through land.
                shallows = x, z, sign
    return shallows


class MarineImpacts:
    @property
    def deep_watercraft(self):
        """Beyond the bank, marine strikes take over from land predators."""
        car = self.ride
        return car is not None and car.model == 7 and land.ground(car.x, car.z) < -0.6

    def marine_spray(self, x, z, yaw, strength=1.0):
        self.splash(x, z, min(1.4, strength))
        self.marine_foam.append((self.t, x, z, yaw, strength))
        del self.marine_foam[:-5]

    def marine_strike(self, a, damage):
        car = self.ride
        if (
            not car
            or car.model != 7
            or self.explore
            or self.overturn
            or self.recovery
            or self.t - self.hit_car < 0.84
        ):
            return False
        across, along = car.local(a.x, a.z)
        side = 1 if across >= 0 else -1
        bow = clamp(along / car.length, -1, 1)
        speed = car.speed
        ski = car.rig == 9
        # Kick the bow off line, but never pivot the stern through a pylon.
        yaw = car.yaw - side * (0.19 + bow * 0.09)
        if car.fits(self, car.x, car.z, yaw):
            car.yaw = yaw
        landing = _landing(self, car, -side, speed) if ski else None
        if self.raider:
            self.release_raider(False)
        self.car_damage(damage, marine=True, ejecting=bool(landing))
        self.swell = (car, self.t, side * (0.57 if ski else 0.35), 0.15 * bow)
        s, c = sin(car.yaw), cos(car.yaw)
        self.marine_spray(
            car.x + side * c * car.width + bow * s * car.length * 0.55,
            car.z + side * s * car.width - bow * c * car.length * 0.55,
            atan2(-side * c, -side * s),
            0.92 if ski else 1.15,
        )
        if not landing:
            if car.health > 0 and self.ride:
                self.note("Hull struck   /   Steer clear", 1.8)
            return True

        x, z, sign = landing
        self.stow_driver()
        self.ride = None
        self.rear = self.handbrake = self.low = self.running = False
        self.interact_held = True
        self.step_pending = None
        self.facing = car.yaw
        self.x, self.z = car.x, car.z
        self.floor = self.vx = self.vz = self.vertical = 0.0
        self.lastaction = self.t
        self.safety = max(self.safety, self.t + 4.5)
        self.grace = max(self.grace, self.t + 3.0)
        self.next_pin = self.claw_ready = self.t + 4.3
        self.recovery = SimpleNamespace(
            marine=True,
            dragged=False,
            car=car,
            side=sign,
            age=0.0,
            slide=0.74,
            start=getattr(self, "pose", None),
            origin=(car.x, car.z),
            target=(x, z),
            angle=atan2(x - car.x, z - car.z),
        )
        # The kill switch cuts the engine. Retain a little forward glide.
        car.speed = clamp(0.38 * car.speed, -3.8, 5.3)
        car.drift = car.steer = 0.0
        self.note("Overboard", 1.26)
        return True

    def _marine_fall(self, dt):
        r = self.recovery
        car = r.car
        old_age = r.age
        r.age += dt
        t = min(1.0, r.age / r.slide)
        ox, oz = r.origin
        x, z = r.target
        self.x, self.z = ox + (x - ox) * t, oz + (z - oz) * t
        if car.speed:
            car.speed *= exp(-4.3 * dt)
            px = car.x + sin(car.yaw) * car.speed * dt
            pz = car.z - cos(car.yaw) * car.speed * dt
            # A drifting hull must not overrun the rider's landing point.
            u, v = car.local(x, z)
            clear = (
                abs(u) > car.width + 0.5 or abs(v - car.speed * dt) > car.length + 0.5
            )
            if clear and car.fits(self, px, pz, car.yaw):
                car.x, car.z = px, pz
            else:
                car.speed = 0.0
        if old_age < r.slide <= r.age:
            self.enter_water()
            self.marine_spray(x, z, r.angle, 0.88)
            self.shakes.append((self.t, 0.61))
            self.audio.play("foamsplash", gain=0.77)
            self.noise_event("walk")
        if r.age >= r.slide + RESURFACE:
            self.recovery = None
            car.speed = 0.0
            car.brake = False
            if car.health > 0:
                self.return_ski = car
            else:
                self.note("Jet ski disabled   /   Swim to safety", 2.0)

    def _marine_motion(self, dt):
        if self.return_ski and self.t >= self.safety:
            self.return_ski = None
        if self.marine_foam:
            self.marine_foam = [p for p in self.marine_foam if self.t - p[0] < 1.65]
        if not self.swell:
            return
        car, start, bank, pitch = self.swell
        age = self.t - start
        if car is not self.ride:
            car.pose(dt, 0.0, 0.0)
        if age > 1.8:
            self.swell = None
            return
        # The normal boat pose already damps roll and pitch. Feed in the
        # short lifting impulse and then two diminishing counter-swings.
        car.roll = clamp(
            car.roll + dt * bank * 15 * exp(-3.3 * age) * cos(10 * age), -0.58, 0.58
        )
        car.pitch = clamp(
            car.pitch + dt * pitch * 11 * exp(-3 * age) * cos(8 * age), -0.24, 0.24
        )


def overboard_pose(g, base, names):
    """Carry the seat pose into free flight, then catch the water shoulder first."""
    import tumble

    r = g.recovery
    u = min(1.0, r.age / r.slide)
    side = r.side
    turn = ease(u, 0.0, 0.97)
    spine = Y(-r.car.yaw) @ Z(-side * 1.32 * turn) @ X(-0.34 * turn)
    head = spine @ X(-0.27) @ Y(-side * 0.24)
    pose = dict.fromkeys(base, spine)
    pose["neck"] = pose["head"] = pose["eyes"] = pose["jaw"] = head
    pose["pony"] = head @ X(-0.44 * sin(u * pi))
    pose["hip"] = spine @ Y(0.26 * side)
    for sign, limb in ((-1, "L"), (1, "R")):
        leading = sign == side
        reach = (1.67 - 0.33 * turn) if leading else (0.83 + 1.1 * turn)
        pose[limb + "arm"] = spine @ Z(sign * reach) @ X(0.85 - 0.55 * turn)
        fore = pose[limb + "arm"] @ X(0.46 if leading else 0.98)
        pose[limb + "fore"] = pose[limb + "hand"] = pose[limb + "finger"] = fore
        kick = 0.4 * sin(pi * u) + (0.14 if leading else 0.64)
        leg = pose["hip"] @ Z(sign * 0.24) @ X(kick)
        pose[limb + "thigh"] = leg
        pose[limb + "calf"] = leg @ X(-kick - 0.39)
        pose[limb + "foot"] = pose[limb + "calf"] @ X(-0.19)

    if u < 1:
        initial = dict(zip(names, r.start)) if r.start is not None else base
        chest = tumble.place(initial["chest"], tumble.PIN)
        center = tumble.lerp(chest, np.array([r.target[0], 0.09, r.target[1]]), u)
        center[1] += 4.905 * r.slide**2 * u * (1 - u)
        return tumble.transition(initial, pose, ease(r.age, 0.0, 0.33), center)

    # The downward velocity is arrested by the water before buoyancy wins.
    time = r.age - r.slide
    weight = ease(time, 0.0, RESURFACE)
    chest = tumble.place(base["chest"], tumble.PIN)
    center = tumble.lerp(np.array([g.x, 0.09, g.z]), chest, weight)
    center[1] -= 0.29 * sin(pi * time / RESURFACE) * (1 - weight)
    return tumble.transition(pose, base, weight, center)


# One repeatable spray fan, independent of the simulation random stream.
_drops = np.random.default_rng(314).random((7, 192), dtype="f4")


def marine_particles(g):
    """Ballistic fan and an expanding broken ring of froth after the breach."""
    groups = []
    for start, x, z, yaw, power in g.marine_foam:
        age = g.t - start
        if not 0 <= age < 1.65:
            continue
        arc, velocity, delay, height, scale, light, life = _drops
        fan = (arc - 0.5) * 2 * pi + yaw
        dx, dz = np.sin(fan), np.cos(fan)
        a = np.maximum(0, age - 0.09 * delay)
        speed = power * (1.18 + 2.7 * velocity)
        # Forward bias carries the whole sheet along the breach direction.
        vx = speed * dx + sin(yaw) * power * 1.72
        vz = speed * dz + cos(yaw) * power * 1.72
        vy = (1.85 + 3.72 * height) * min(1.26, power)
        droplets = np.empty((len(arc), 12), dtype="f4")
        droplets[:, 0] = x + dx * 0.28 + vx * a
        droplets[:, 1] = 0.07 + (vy - 4.905 * a) * a
        droplets[:, 2] = z + dz * 0.28 + vz * a
        droplets[:, 3] = vx
        droplets[:, 4] = vy - 9.81 * a
        droplets[:, 5] = vz
        droplets[:, 6] = (0.006 + 0.016 * scale) * power
        droplets[:, 7] = 0.019
        droplets[:, 8:11] = (0.71, 0.91, 0.97)
        droplets[:, 11] = (0.47 + light * 0.48) * np.minimum(1, a * 32)
        groups.append(droplets[(a > 0) & (droplets[:, 1] > 0.03)])

        ring = np.zeros_like(droplets)
        radius = power * (0.21 + (1.62 + 1.1 * velocity) * (1 - exp(-2.1 * age)))
        ring[:, 0] = x + dx * radius + sin(yaw) * a * 0.48
        ring[:, 1] = 0.041 + 0.047 * height
        ring[:, 2] = z + dz * radius + cos(yaw) * a * 0.48
        # Each foam fleck follows the tangent to the wave front.
        ring[:, 3] = dz
        ring[:, 5] = -dx
        ring[:, 6] = (0.019 + 0.045 * scale) * power
        ring[:, 7] = (0.08 + 0.18 * height) * power
        ring[:, 8:11] = (0.78, 0.87, 0.9)
        ring[:, 11] = (0.18 + 0.36 * light) * np.maximum(0, 1 - age / (0.54 + life))
        groups.append(ring[ring[:, 11] > 0])
    return groups
