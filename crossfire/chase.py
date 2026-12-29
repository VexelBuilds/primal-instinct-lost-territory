"""Predator attacks on moving targets. All clocks here run on simulation time."""

from math import atan2, cos, sin, hypot, pi, exp, copysign
from types import SimpleNamespace
from predator import clamp, damp, toward
from geometry import ease
from overturn import Impact
from marine_impact import MarineImpacts
from species import hold_point
import navigation as nav, wallguard as walls


def local_to_road(car, lateral, forward):
    c, s = cos(car.yaw), sin(car.yaw)
    return car.x + lateral * c + forward * s, car.z + lateral * s - forward * c


class Chases(MarineImpacts):
    def init_chase(self):
        self.marine_foam = []
        self.swell = None
        self.overturn = self.recovery = self.raider = None
        self.chase_fx = []
        self.ram_ready = self.claw_ready = 0.0
        self.road_ready = self.next_pack = 0.0
        self.roll_cam = self.claw_cam = self.leap_cam = 0.0
        self.rush_lock = None
        self.toss = None
        self.ram_side = 1
        self.flips = self.glances = self.shaken = self.pulled = 0
        self.missed_rams = self.missed_leaps = 0

    @property
    def road_trip(self):
        # The two staged chase scenarios and the air/sea encounters have
        # their own timings. Only ordinary land travel shares this clock.
        return (
            self.ride is not None
            and self.ride.model < 7
            and not self.explore
            and getattr(self, "road_hunt", False)
        )

    @property
    def road_busy(self):
        return self.road_trip and (
            self.t < self.road_ready
            or self.raider is not None
            or self.state == "rushcar"
            or self.overturn is not None
        )

    def road_break(self, seconds):
        if self.road_trip:
            rank = getattr(self, "challenge_rank", self.exp.level)
            delay = max(3.5, seconds - (rank - 1))
            self.road_ready = max(self.road_ready, self.t + delay)
            self.next_pack = max(self.next_pack, self.road_ready + 4)

    def start_chase(self, mode):
        # The same road, AI and vehicle as Island Run, with a rolling start.
        car = self.vehicles[0]
        car.x = 41.0 if mode == "ramrun" else 49.0
        car.pose(0, 0, 0)
        self.x, self.z, self.floor = car.x, car.z, car.y
        if mode == "ramrun":
            self.dx, self.dz = 28.2, 8.43
            self.yaw = self.head = atan2(car.x - self.dx, car.z - self.dz)
            self.motion_x = self.speed = 10.0
        else:
            self.dx, self.dz = 3.0, -16.0
            a = self.add_animal("raptor", 58, 4, 0)
            a.x, a.z = 58.0, 3.86
            a.y = nav.surface(a.x, a.z)
            a.home = a.goal = (a.x, a.z)
            a.yaw = atan2(-5, 4)
            a.seen = True
            a.knows = 5
        self.transport()
        car.speed = 13.0 if mode == "ramrun" else 12.0
        if mode == "ramrun":
            self.roll_cam = 1.0
        self.pan = car.yaw + (2.27 if mode == "ramrun" else 0.48)
        self.elev = -0.14
        self.looked = -0.21

    @property
    def clutched(self):
        return self.raider is not None and self.raider.mode == "clutch"

    @property
    def wrecked(self):
        return self.overturn is not None and self.overturn.strong and self.overturn.done

    def debris(self, x, y, z, power, metal=True):
        self.chase_fx.append((self.t, x, y, z, power, metal))
        if y < 0.1:
            self.splash(x, z, power)

    def ram_vehicle(self, side, strong, point):
        car = self.ride
        if getattr(car,"edition",-1)==12:
            import railway
            return railway.ram(self,car,side,strong)
        if self.raider:
            self.release_raider(False)
        self.stow_driver()
        if car.model >= 7:
            # Rigid aircraft skids and hulls absorb a side swipe without entering
            # the wheeled tumble simulation, which queries land below the vehicle.
            self.ram_ready = self.t + 4.4
            self.claw_ready = self.t + 2.4
            car.drift = side * 4.8
            car.roll = -side * 0.32
            self.debris(point[0], car.y + 0.84, point[1], 1.0)
            self.audio.play("ramcrunch", gain=0.91, pan=-side * 0.18)
            self.car_damage(43 if strong else 25)
            self.next("recoilcar")
            return
        if car.model == 6 and car.health > 34:
            strong = False
        car.crumple = max(car.crumple, 0.52 if strong else 0.19)
        self.road_break(12)
        self.overturn = Impact(self, car, side, strong)
        self.ram_side = side
        car.airborne = True
        self.ram_ready = self.t + 4.9
        self.claw_ready = self.t + 3.35
        self.hit_car = self.t
        self.audio.play("ramcrunch", gain=0.98, pan=-side * 0.18)
        self.shakes.append((self.t, 4.4 if strong else 2.45))
        self.debris(point[0], car.y + 1.0, point[1], 1.0)
        self.exit_queued = False
        self.roll_at = self.t
        self.rear = False
        if strong:
            self.flips += 1
            self.hp = max(1, self.hp - 12 * getattr(self,"dino_damage",1))
            self.lasthit = self.t
            car.health = 0.0
        else:
            self.glances += 1
            car.health = max(
                1.0,
                car.health
                - getattr(self,"vehicle_damage",1) * (32 if car.kind else 24) * (0.47 if car.model == 6 else 1.0),
            )
            car.tyre = car.health < 56
        self.next("recoilcar")

    def rex_chase(self, dt):
        car = self.ride
        if self.state == "recoilcar":
            self.ram = 0.84 + self.elapsed
            self.drive(dt, "recoilcar", 0, self.x, self.z, self.x, self.z, False)
            if self.elapsed > 1.16 and not self.overturn:
                self.next("recover")
            return True
        if self.state != "rushcar":
            if (
                not car
                or self.deep_watercraft
                or self.explore
                or self.overturn
                or self.raider
                or (self.road_trip and self.t < self.road_ready)
                or self.t < self.rex_daze
                or self.t < max(self.grace, self.ram_ready)
                or not self.ground_seen
                or self.state in ("snap", "seized", "ram", "huntflare")
                or self.distance > (42 if self.road_trip else 23)
                or abs(self.beastfloor - car.y) > 2.15
                or cos(atan2(car.x - self.dx, car.z - self.dz) - self.yaw) < 0.59
            ):
                return False
            self.first = False
            self.rush_lock = None
            self.next("rushcar")
            self.strikes += 1
            self.positional("rushcall", 1.0)
        self.roar = -1.0
        self.bite = self.stagger = self.sniff = self.listen = 0.0
        self.charge_eta = 99.0
        self.focus = damp(self.focus, 1.0, 4.5, dt)
        self.close = damp(self.close, 1.0, 4.0, dt)
        age = self.elapsed
        if (
            not car
            or self.deep_watercraft
            or self.in_smoke
            or car.altitude > 2.0
            or self.distance > (56 if self.road_trip else 30)
            or age > (5.6 if self.road_trip else 3.85)
            or (self.hidden and not self.rush_lock)
        ):
            self.ram = -1
            self.next("recover")
            self.ram_ready = self.t + 2.4
            self.road_break(9)
            if car:
                self.evades += 1
                self.missed_rams += 1
                self.note("Outran the charge", 1.3)
            return True
        # Lead along the tangent. Once his feet commit, even a sudden brake
        # or steering correction cannot bend the charge towards the driver.
        dx, dz = car.x - self.dx, car.z - self.dz
        vx, vz = sin(car.yaw) * car.speed, -cos(car.yaw) * car.speed
        closing = max(1.0, 16.0 - (vx * dx + vz * dz) / max(1.0, self.distance))
        eta = clamp((self.distance - 6.65) / closing, 0, 1.05)
        aim = atan2(dx + vx * eta, dz + vz * eta)
        if not self.rush_lock and eta < 0.91 and age > 0.24:
            self.rush_lock = (self.t, aim, max(0.42, eta))
        speed = 9.0 + (10.2 if self.road_trip else 7.25) * ease(age, 0, 0.65)
        if self.rush_lock:
            when, aim, duration = self.rush_lock
            phase = (self.t - when) / duration
            self.ram = 0.48 + 0.36 * min(1.0, phase)
            if self.distance < 8.6 and phase < 0.88:
                speed = min(
                    speed,
                    max(
                        0.0,
                        (self.distance - 6.96) / max(0.03, duration * (1.0 - phase))
                        + (vx * dx + vz * dz) / max(1.0, self.distance),
                    ),
                )
        else:
            self.ram = min(0.46, age * 0.95)
        u, v = sin(aim), cos(aim)
        tx, tz = self.dx + 13 * u, self.dz + 13 * v
        self.drive(dt, "rushcar", speed, tx, tz, tx, tz, False)
        if not self.rush_lock:
            return True
        # Check an oriented bumper/door against the leading edge of the
        # snout, with a second test across the skull for a very close pass.
        if 0.79 <= phase and self.t - when < duration + 0.23:
            hx, hz = sin(self.yaw), cos(self.yaw)
            nx, nz = self.dx + 5.32 * hx, self.dz + 5.32 * hz
            i, j = car.local(nx, nz)
            gap = hypot(max(0.0, abs(i) - car.width), max(0.0, abs(j) - car.length))
            if (
                gap < 0.73
                and not walls.hits(
                    self,
                    "rex",
                    self.dx,
                    self.beastfloor + 2.25,
                    self.dz,
                    car.x,
                    car.y + 1.04,
                    car.z,
                )
                and abs(car.y - self.beastfloor) < 1.8
                and not nav.blocked(
                    self.dx,
                    self.beastfloor + 2.25,
                    self.dz,
                    car.x,
                    car.y + 1.04,
                    car.z,
                    not self.broken,
                    gone=self.gone,
                )
            ):
                line = abs((car.x - self.dx) * hz - (car.z - self.dz) * hx)
                incidence = abs(hx * cos(car.yaw) + hz * sin(car.yaw))
                cross = car.width * (1 - incidence) + car.length * incidence
                # A hit across the outer panels should dent the car and deflect it.
                # Keep the rollover zone proportional even on narrow trail bikes.
                strong = (
                    line < cross * 0.55
                    and gap < 0.45
                    and self.distance > 4.4
                    and 16.25 - vx * hx - vz * hz > (3.2 if car.kind else 4.45)
                )
                side = -1 if car.local(self.dx, self.dz)[0] > 0 else 1
                self.ram = 0.84
                self.ram_vehicle(side, strong, (nx, nz))
                return True
        if self.t - when >= duration + 0.23:
            self.missed_rams += 1
            self.evades += 1
            self.ram_ready = self.t + 3.2
            self.road_break(9)
            self.next("recoilcar")
            self.positional("chomp", 0.79)
            self.note("Dodged the ram", 1.25)
        return True

    def fight_claws(self):
        a = self.raider
        if not self.clutched or a.pull >= 1.0 or a.shoves + a.queued >= 3:
            return
        if self.drive_combat and not self.drive_flare:
            self.cancel_actions()
            self.raise_until = -100.0
            self.draw_blend = 0.0
        a.queued += 1

    def strike_claws(self, a):
        a.queued -= 1
        a.strike = 0.0
        a.shoves += 1
        self.audio.play("fight", gain=0.9, pan=-0.24)
        self.shakes.append((self.t, 1.34))

    def release_raider(self, thrown):
        a = self.raider
        car = self.ride
        self.raider = None
        self.claw_ready = self.t + 4.0
        if a:
            self.road_break(11 if a.mode == "clutch" else 7)
        if not a or not a.hp:
            return
        if a.mode == "clutch":
            side, back = (-3.7, -1.4) if thrown else (-2.85, -2.6)
            x, z = local_to_road(car, side, back + car.speed * 0.195)
            a.y += 0.22
            if thrown:
                self.shaken += 1
                self.evades += 1
                self.audio.play("raptor", gain=0.79, pan=-0.36)
                self.note("Raptor thrown clear", 1.37)
        elif a.mode == "pounce":
            x, z = a.x + 0.8 * sin(a.yaw), a.z + 0.8 * cos(a.yaw)
            self.missed_leaps += 1
        else:
            a.change("hurt")
            return
        x, z = nav.collide(x, z, a.y, 0.45, False, self.gone)
        self.toss = (a, self.t, a.x, a.y, a.z, x, nav.surface(x, z), z)
        a.change("pounce")
        a.mount = None
        a.perch = None
        a.route = []
        a.cool = self.t + 5.4
        a.scared = self.t + 1.82

    def claw_tick(self, dt):
        car = self.ride
        if self.toss:
            a, start, x, y, z, X, Y, Z = self.toss
            f = min(1.0, (self.t - start) / 0.51)
            a.age += dt
            a.x, a.y, a.z, blocked = walls.flight(
                self,
                "raptor",
                a.x,
                a.y,
                a.z,
                x + (X - x) * f,
                y + (Y - y) * f + 2.35 * f * (1 - f),
                z + (Z - z) * f,
            )
            if blocked:
                # Stop horizontal travel on contact and slide to ground.
                X, Z = a.x, a.z
                Y = nav.surface(X, Z)
                self.toss = (a, start, X, y, Z, X, Y, Z)
            if f >= 1:
                a.y = nav.surface(a.x, a.z)
            a.yaw += dt * 3.5
            if f >= 1.0:
                self.toss = None
                a.change("hurt" if a.hp else "dead")
                a.hit = 0.0
                self.debris(X, Y, Z, 0.53, False)
                self.sound_at("soil", X, Z, 0.56)
        if not car or self.explore or self.overturn:
            return
        if (
            "Cage" in getattr(car, "mods", ())
            or car.altitude > 0.5
            or self.deep_watercraft
            or (car.model == 7 and nav.bounds(car.x, car.z) != (car.x, car.z))
        ):
            if self.raider:
                self.release_raider(False)
            return
        a = self.raider
        if not a:
            if (
                self.state == "rushcar"
                or self.road_busy
                or self.t < max(self.claw_ready, self.safety, self.grace)
                or self.in_smoke
                or (
                    self.ground_seen
                    and self.distance < 19.0
                    and self.t >= self.ram_ready
                )
            ):
                return
            # Only live raptors on the driver's flank with a clear launch
            # corridor and enough range to intercept the seat may spring.
            best = 99.0
            for b in self.fauna:
                if (
                    b.kind != "raptor"
                    or not b.hp
                    or b.dist(car.x, car.z) > 10.3
                    or self.t < max(b.scared, b.cool, b.sedated, b.dazzled)
                    or getattr(b, "breed", "") == "Gallimimus"
                    or abs(b.y - car.y) > 1.42
                    or b.mode in ("hurt", "pounce", "pin", "dead")
                    or b is self.rex_prey
                ):
                    continue
                i, j = car.local(b.x, b.z)
                ahead = j - 0.62 * car.speed
                span = hypot(i + 1.67, ahead + 0.85)
                if (
                    i > -0.65
                    or span > 6.45
                    or span > best
                    or j < -5.8
                    or nav.blocked(
                        b.x,
                        b.y + 1.0,
                        b.z,
                        car.x,
                        car.y + 1.0,
                        car.z,
                        not self.broken,
                        gone=self.gone,
                    )
                ):
                    continue
                a, best = b, span
            if a:
                self.raider = a
                a.target = None
                a.change("windup")
                a.age = a.speed = 0.0
                self.sound_at("raptor", a.x, a.z, 0.86)
            return
        if not a.hp or a.mode not in ("windup", "pounce", "clutch"):
            self.raider = None
            return
        a.age += dt
        x, y, z, yaw = hold_point(car)
        if a.mode == "windup":
            a.turn(x, z, dt, 9.0)
            if a.age > 0.275:
                a.span = 0.46
                a.launch_yaw = car.yaw
                X = x + sin(car.yaw) * car.speed * a.span
                Z = z - cos(car.yaw) * car.speed * a.span
                if (
                    a.dist(X, Z) > 7.45
                    or car.local(a.x, a.z)[0] > 0.5
                    or nav.blocked(
                        a.x,
                        a.y + 1.0,
                        a.z,
                        X,
                        y + 1.0,
                        Z,
                        not self.broken,
                        gone=self.gone,
                    )
                ):
                    self.release_raider(False)
                    self.missed_leaps += 1
                    return
                a.lunge = (a.x, a.y, a.z)
                a.lunge_to = (X, y, Z)
                a.yaw = atan2(X - a.x, Z - a.z)
                a.change("pounce")
        elif a.mode == "pounce":
            prev = a.x, a.y, a.z
            f = min(1.0, a.age / a.span)
            X, Y, Z = a.lunge_to
            a.x, a.y, a.z = (p + (q - p) * f for p, q in zip(a.lunge, a.lunge_to))
            a.y += 3.62 * f * (1.0 - f)
            a.yaw = toward(a.yaw, yaw, dt * 5.0)
            # At full extension, the claws can reach forward for the cage.
            # Turning the vehicle out from under them breaks this contact.
            if a.dist(x, z) < 2.67 and cos(car.yaw - a.launch_yaw) > 0.909 and f > 0.68:
                ahead = car.speed * a.span * (1 - f)
                blend = 0.84 * ease(f, 0.68, 1.0)
                a.x += clamp(x + sin(car.yaw) * ahead - X, -1.0, 1.0) * blend
                a.z += clamp(z - cos(car.yaw) * ahead - Z, -1.0, 1.0) * blend
            a.x, a.y, a.z, blocked = walls.flight(self, "raptor", *prev, a.x, a.y, a.z)
            if blocked:
                self.release_raider(False)
                return
            if f >= 1.0:
                if (
                    walls.flight(self, "raptor", a.x, a.y, a.z, x, y, z)[3]
                    or cos(car.yaw - a.launch_yaw) < 0.909
                    or hypot(X - x, Z - z) > 1.32
                    or abs(a.y - y) > 0.94
                    or nav.blocked(
                        a.x,
                        a.y + 0.89,
                        a.z,
                        x,
                        y + 0.89,
                        z,
                        not self.broken,
                        gone=self.gone,
                    )
                ):
                    self.release_raider(False)
                    self.note("Evaded the leap", 1.12)
                    return
                a.change("clutch")
                a.x, a.y, a.z, a.yaw = x, y, z, yaw
                a.mount = car
                a.pull = a.yank = a.shoves = a.braking = a.queued = 0
                a.strike = 100.0
                a.torn = 0.0
                self.shakes.append((self.t, 2.2))
                self.audio.play("talons", gain=0.96, pan=-0.19)
                self.audio.play("grapplecry", gain=0.8, pan=-0.23)
        else:
            if walls.flight(self, "raptor", a.x, a.y, a.z, x, y, z)[3]:
                self.release_raider(True)
                return
            a.x, a.y, a.z, a.yaw = x, y, z, yaw
            a.strike += dt
            if a.pull < 1.0:
                # A close scrape on the occupied side can break its grip.
                sx, sz = nav.collide(x, z, y, 0.27, False, self.gone)
                if abs(car.speed) > 4 and hypot(sx - x, sz - z) > 0.13:
                    self.audio.play("metalhit", gain=0.74, pan=-0.4)
                    self.debris(x, y + 0.65, z, 0.55)
                    self.release_raider(True)
                    return
                if a.queued and a.strike > 0.31:
                    self.strike_claws(a)
                a.braking = max(
                    0.0,
                    a.braking
                    + dt
                    * (21.0 if self.handbrake and abs(car.speed) > 1.35 else -11.0),
                )
                if (a.shoves == 3 and a.strike > 0.19) or a.braking >= 4.1:
                    self.release_raider(True)
                    return
                if a.age >= 2.24 > a.age - dt:
                    self.audio.play("grapplecry", gain=0.71, pan=-0.31)
                a.pull = min(1.0, a.age / 4.1)
                if a.pull >= 1.0:
                    self.audio.play("tornfree", gain=0.96)
                    self.shakes.append((self.t, 2.22))
            else:
                a.torn += dt
                a.yank = ease(a.torn, 0.0, 0.57)
                if a.torn >= 0.57:
                    self.release_raider(False)
                    self.pulled += 1
                    self.eject(True)

    def eject(self, dragged):
        """Find an open side of the cage, then return the driver to the terrain."""
        car = self.ride
        # The left seat moves to the other side as the cage inverts.
        side = -1 if dragged else 1
        for i, j in (
            (side, 0),
            (side, -0.65),
            (side, 0.65),
            (-side, 0),
            (0, -1),
            (0, 1),
        ):
            x, z = local_to_road(car, i * (car.width + 0.89), j * (car.length + 0.78))
            y = nav.surface(x, z)
            a, b = nav.collide(x, z, y, 0.39, False, self.gone)
            if (
                hypot(a - x, b - z) < 0.05
                and not any(o.outside(a, b, 0.34) != (a, b) for o in self.vehicles)
                and not nav.blocked(
                    car.x,
                    nav.surface(car.x, car.z) + 0.91,
                    car.z,
                    a,
                    y + 0.63,
                    b,
                    not self.broken,
                    gone=self.gone,
                )
            ):
                break
        angle = atan2(a - car.x, b - car.z)
        self.stow_driver()
        self.ride = self.overturn = None
        self.x, self.z = a, b
        self.floor = nav.surface(a, b)
        self.facing = pi - angle
        self.rear = self.handbrake = False
        self.interact_held = True
        self.stamina = 1.0
        self.safety = self.t + 3.92
        self.grace = self.t + 2.9
        self.next_pin = self.claw_ready = self.t + 4.3
        self.recovery = SimpleNamespace(
            car=car,
            x=a,
            z=b,
            floor=self.floor,
            throw_angle=angle,
            dragged=dragged,
            age=0.0,
            slide=0.49 if dragged else 0.69,
            vx=sin(car.yaw) * car.speed * 0.61 + sin(angle) * 2.35,
            vz=-cos(car.yaw) * car.speed * 0.61 + cos(angle) * 2.35,
            start=getattr(self, "pose", None),
            angle=angle,
            grab_side=side,
            grab_point=(a, self.floor + 0.36, b),
            air_span=0.5,
            hp=self.hp,
            grounded_age=0.0,
            grab_age=3.0,
        )
        if not dragged:
            self.audio.play("releasebelt", gain=0.94)
        self.lastaction = self.t

    def crash_step(self, dt):
        if self.overturn:
            imp = self.overturn
            car = imp.car
            self.safety = self.grace = self.t + 0.6
            self.rear = False
            landed = imp.landed
            imp.tick(self, dt)
            self.x, self.z = imp.cx, imp.cz
            self.floor = nav.surface(self.x, self.z)
            if landed is None and imp.landed is not None:
                if imp.strong:
                    self.audio.play("roofslam", gain=0.95)
                    self.audio.play("railskid", gain=0.77)
                else:
                    self.audio.play("tyres", gain=0.74)
            for x, y, z, power in imp.hits:
                self.shakes.append((self.t, 3.65 * power))
                self.debris(x, y, z, power)
            imp.hits.clear()
            if imp.strong and imp.landed and not imp.done and self.t > self.spray_at:
                self.spray_at = self.t + 0.072
                self.debris(imp.cx, self.floor + 0.16, imp.cz, 0.39)
            if self.t - self.looked > 0.55:
                swing = 3.02 * ease(imp.age, 0.63, 2.55) if imp.strong else 0.0
                self.pan = toward(self.pan, car.yaw + 1.55 - swing, 2.32 * dt)
                self.elev = damp(self.elev, -0.22, 3.0, dt)
            if imp.done:
                if not imp.strong:
                    car.airborne = False
                    self.overturn = None
                    self.note("Glancing hit   /   Keep moving", 1.3)
                elif self.exit_queued or self.t - self.roll_at > 5.3:
                    self.eject(False)
            return
        r = self.recovery
        if getattr(r, "marine", False):
            return self._marine_fall(dt)
        r.age += dt
        c = r.car
        if r.dragged and c.speed:
            # An unoccupied jeep keeps its momentum for a short distance.
            c.brake = True
            c.speed *= exp(-1.86 * dt)
            x, z = local_to_road(c, 0, c.speed * dt)
            if c.fits(self, x, z, c.yaw):
                c.x, c.z = x, z
                c.spin += c.speed * dt / c.radius
                c.pose(dt, 0.0, 0.0)
            else:
                c.speed = 0.0
        if r.age >= r.slide > r.age - dt:
            self.shakes.append((self.t, 2.25 if r.dragged else 0.74))
            self.debris(self.x, self.floor, self.z, 0.77, False)
            self.audio.play("hit" if r.dragged else "soil", gain=0.69)
            if r.dragged:
                self.lasthit = self.t
                self.hp = max(1, self.hp - 24 * getattr(self,"dino_damage",1))
        # Dampen the road slide only after first contact.
        friction = exp(-dt * (0.85 if r.age < r.slide else 7.0))
        r.vx *= friction
        r.vz *= friction
        x, z = nav.collide(
            self.x + r.vx * dt, self.z + r.vz * dt, self.floor, 0.36, False, self.gone
        )
        if not self.broken and abs(x) < 3.69 and abs(z + 2.29) < 0.45:
            if abs(self.x) >= 3.69:
                x = copysign(3.69, self.x)
            else:
                z = -2.29 + copysign(0.45, self.z + 2.29)
        for other in self.vehicles:
            x, z = other.outside(x, z, 0.36)
        self.x, self.z = x, z
        self.floor = nav.surface(x, z)
        r.x, r.floor, r.z = x, self.floor, z
        r.grounded_age = max(0.0, r.age - r.slide)
        r.throw_angle = r.angle
        if r.grounded_age >= 1.22:
            c.speed = c.steer = 0.0
            c.brake = False
            self.recovery = None
            self.note("Back on foot   /   Find cover", 1.45)

    def chase_view(self, dt):
        self._marine_motion(dt)
        self.chase_fx = [p for p in self.chase_fx if self.t - p[0] < 1.19]
        high_speed = 0.0 if not self.ride else ease(self.ride.speed, 13.0, 18.0)
        intro = self.scenario == "ramrun" and self.t < 0.58
        swing = (
            1.0
            if self.overturn or intro
            else float(self.state == "rushcar") * (1.0 - high_speed)
        )
        self.roll_cam = damp(self.roll_cam, swing, 4.7, dt)
        self.leap_cam = damp(
            self.leap_cam, float(self.raider is not None and not self.clutched), 6.0, dt
        )
        self.claw_cam = damp(self.claw_cam, float(self.clutched), 5.0, dt)
        if self.drive_combat and not self.clutched:
            self.looked = self.t
        if getattr(self.ride,"edition",-1)==12:return
        if not self.ride or self.overturn or self.t - self.looked < 0.81:
            return
        car = self.ride
        if (
            abs(car.speed) > 1.0
            or self.t - self.looked > 3.6
            or self.raider
            or self.state == "rushcar"
        ):
            # Ease around the driver's side. Direct mouse input always wins.
            rush = self.roll_cam * ease(self.distance, 26.0, 17.0)
            # Show the attacker briefly at high speed, then reveal the road.
            glance = (
                1.0 - 0.78 * high_speed * ease(self.raider.age, 0.68, 1.38)
                if self.clutched
                else 1.0
            )
            shoulder = (
                1.77 * self.claw_cam * glance
                + 0.44 * self.leap_cam
                + (1.44 + 0.88 * ease(self.distance, 8.0, 15.0)) * rush
            )
            self.pan += ((car.yaw + shoulder - self.pan + pi) % (2 * pi) - pi) * (
                1 - exp(-dt * 5.4)
            )
            self.elev = damp(
                self.elev,
                self.exp.plane_pitch(car)
                if hasattr(car, "wing")
                else -0.214
                + car.pitch * 0.39
                + 0.085 * rush
                + 0.061 * self.claw_cam
                - 0.196 * ease(car.altitude, 0.0, 14.0),
                4.1,
                dt,
            )
