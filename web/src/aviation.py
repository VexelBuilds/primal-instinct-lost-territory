"""Flight, amphibious transport, rail and field deployment."""

import math
from math import cos, hypot, pi, sin

import arch
import railway
import island
import navigation as nav
import numpy as np
from driving import Car
from expedition_fleet import Systems
from huntpack import MODELS, VEHICLES, mkcar


def clamp(x, a, b):
    return max(a, min(b, x))


class Flight(Systems):
    def relocate(self, x, z, yaw=0):
        g = self.g
        if hypot(g.x - x, g.z - z) > 120:
            self.end_event()
            self.engine_off = self.drone = self.noise_until = 0
            g.alert_until = 0
            g.release = g.lastthrow = -100.0
            g.bait = g.airborne = g.in_smoke = False
            g.flare = g.flare_path = g.flare_ping = None
            g.smoke.clear()
            g.smoke_age = 100.0
            g.shakes.clear()
        if g.raider:
            g.release_raider(False)
        if g.ride:
            if getattr(g.ride, "edition", -1)==12:
                g.ride.rail_walk=g.ride.rail_roof=g.ride.cab_view=False
                g.ride.rail_v=-1.95
                g.ride.rail_u=0.
                g.ride.sealed=True
            g.ride.speed = 0
            g.stow_driver()
        g.ride = None
        self.chute = self.cockpit = False
        g.hide = g.watching = g.climb = g.vault = g.ladder = None
        g.low = g.wild_hidden = False
        g.x, g.z = x, z
        g.floor = nav.surface(x, z)
        g.pan = g.facing = yaw
        g.elev = -0.14
        g.vx = g.vz = g.vertical = 0
        g.dx, g.dz = x - 47, z + 49
        g.beastfloor = nav.surface(g.dx, g.dz)
        g.grace = g.t + 8
        g.plan_mode = ""
        g.path = []
        g.next("patrol")
        if hasattr(g, "rig"):
            del g.rig
        g.destination = None
        self.nextraid = g.t + 6
        self.travelled = 0
        for m in self.people:
            m[1:3] = [x + 1, z + 3]

    def drop(self, i):
        x, z, name = arch.SITES[i] if i < 12 else (275, 6, "Fort Sentinel")
        if i == 12:
            self.relocate(x, z)
            return name + "   /   Deployed"
        self.relocate(x, z + (34 if i != 4 else 133))
        return name + "   /   Deployed"

    def helicopter_pad(self):
        g = self.g
        # Test the full ascent while still on foot. A clear floor can be
        # inside a garage, under a walkway or directly below another aircraft.
        for radius in (0, 3, 6, 9, 12, 16, 21, 27):
            for j in range(16 if radius else 1):
                angle = g.pan + j * pi / 8
                x, z = g.x + radius * sin(angle), g.z - radius * cos(angle)
                if Car(8, x, z, g.pan).takeoff_clear(g):
                    return x, z
        return None

    def vehicle_pad(self, n):
        # A summon boards immediately. Probe the complete hull before changing
        # the fleet, and don't use an empty spot on the far side of a wall.
        g = self.g
        # Fleet can exchange an aircraft in flight for a ground vehicle.
        # Compare the terrain on either side of the pad, not flight altitude.
        origin = nav.surface(g.x, g.z) if getattr(g.ride, "airborne", False) else max(0, g.floor)
        for r in (0, 3, 5, 8, 12, 16):
            for j in range(8 if r else 1):
                a = g.pan + j * pi / 4
                x, z = g.x + r * sin(a), g.z - r * cos(a)
                y = nav.surface(x, z)
                if y <= 0.05 and n != 8:
                    continue
                if abs(y - origin) > 1.75 or nav.blocked(
                    g.x, origin + 0.85, g.z, x, y + 0.85, z, gone=g.gone
                ):
                    continue
                car = Car(MODELS[n], x, z, g.pan)
                if car.fits(g, x, z, g.pan):
                    return x, z
        return None

    def summon(self, n):
        g = self.g
        if n == 18:
            if self.dive_kit:
                return "Scuba equipped    /    Y   Dive scooter"
            if not self.spend(3):
                return "Need 3 scrap for scuba equipment"
            self.dive_kit = True
            self.sound("equip")
            return "Scuba on    /    3 minutes air    /    Y   Dive scooter"
        if g.submerged and n in (5, 6, 7, 8, 11):
            return "Surface first   /   Hold X or Space"
        pad = None
        previous_flight = g.ride if getattr(g.ride, "airborne", False) else None
        # Fleet removal shifts the saved flatbed index. Protect both objects
        # while pruning and reindex by identity before appending a vehicle.
        train = next((v for v in g.vehicles if 0 <= getattr(v, "cargo_id", -1) < len(g.vehicles)), None)
        cargo = g.vehicles[train.cargo_id] if train else None
        if n == 12 and train:
            self.relocate(train.x, train.z, train.yaw)
            g.board(train)
            g.pan = train.yaw + pi - 0.72
            g.looked = g.t
            return "Rejoined loaded rail convoy"
        if n == 15:
            self.relocate(996.0, 894.0)
        elif n == 16:
            self.relocate(126.0, 1764.0)
        elif n in (13, 14, 17):
            # Search nearby driveable ground before using the runway fallback.
            for j in range(33):
                a = g.pan + pi * (j % 8) * 0.25
                r = 0 if not j else 6 + 4 * ((j - 1) // 8)
                x, z = g.x + sin(a) * r, g.z - cos(a) * r
                if nav.surface(x, z) <= 0.05:
                    continue
                probe = Car({13: 6, 14: 1, 17: 2}[n], x, z, g.pan)
                from expedition_fleet import configure

                configure(probe, n)
                if probe.fits(g, x, z, g.pan):
                    break
            else:
                x, z = 870.0, 242.0
            self.relocate(x, z, g.pan)
        elif n in (3, 4):
            pad = self.helicopter_pad()
            if pad is None:
                return "Need open ground for a helicopter"
            self.relocate(*pad, g.pan)
        elif n <= 2:
            self.relocate(870, 126)
        elif n == 12:
            self.relocate(1006, railway.ORIGIN)
        elif n in (9, 10):
            # Launch facing down the navigable reach, clear of the east bank.
            self.relocate(float(arch.channels(65)[0]), 935, pi + 0.411)
        elif n in (5, 6, 7, 8, 11):
            pad = self.vehicle_pad(n)
            if pad is None:
                return "Find open ground for this vehicle"
            if g.ride:
                self.relocate(*pad, g.pan)
        x, z = pad or (g.x, g.z)
        for prev in list(g.vehicles):
            if prev is train or prev is cargo:
                continue
            if hasattr(prev, "edition") and (
                prev is previous_flight or hypot(prev.x - x, prev.z - z) < 6 or n == prev.edition == 12
            ):
                g.vehicles.remove(prev)
        if len(g.vehicles) > 112:
            unused = next(
                (v for v in g.vehicles if hasattr(v, "edition") and v is not g.ride and v is not train and v is not cargo),
                None,
            )
            if unused:
                g.vehicles.remove(unused)
        if train:
            train.cargo_id = next(i for i, v in enumerate(g.vehicles) if v is cargo)
        c = mkcar(g, n, x, z, g.pan)
        g.board(c)
        if n <= 2:
            g.grace = g.t + 3.3
        self.maintain(0)
        if n == 12:
            g.pan = c.yaw+pi-.72
            g.elev = -.21
            g.looked=g.t
        return VEHICLES[n] + " ready"

    def eject(self):
        g = self.g
        c = g.ride
        if c and c.model == 8 and c.altitude > 5:
            g.stow_driver()
            g.ride = None
            g.floor = c.y
            self.chute = True
            self.cockpit = False
            c.health = c.speed = c.altitude = 0
            c.y = nav.surface(c.x, c.z)
            c.pitch = 0.19
            c.roll = 1.24
            self.tell("Parachute deployed  /  WASD steer")
            self.sound("metalhit")
            return True
        return False

    def descend(self, dt, dx, dz):
        g = self.g
        x, z = nav.bounds(g.x + dx * dt * 7, g.z + dz * dt * 7)
        g.x, g.z = nav.collide(x, z, g.floor, 0.4, False, g.gone)
        g.floor = max(nav.surface(g.x, g.z), g.floor - 4.8 * dt)
        if g.floor <= nav.surface(g.x, g.z) + 0.02:
            self.chute = False
            g.vertical = 0
            g.land_at = g.t

    def drive(self, dt, right, gas, boost):
        g = self.g
        c = g.ride
        n = getattr(c, "edition", -1)
        if n not in (0, 1, 2, 8, 12, 15):
            return False
        if n == 8 and (
            c.y > 1.4
            or min(
                island.ground(c.x, c.z),
                island.ground(c.x + 2 * sin(c.yaw), c.z - 2 * cos(c.yaw)),
            ) > 0.2
        ):
            return False
        if n == 15:
            self.sub_drive(c, dt, right, gas, boost)
        elif n == 12:
            return railway.drive(self,c,dt,right,gas,boost)
        elif n == 8:
            target = gas * 10 if c.fuel and c.health and not g.handbrake else 0
            c.speed += dt * (6 if g.handbrake else 2) * (target - c.speed)
            yaw = c.yaw + dt * right
            x, z = nav.bounds(
                c.x + sin(yaw) * dt * c.speed, c.z - cos(yaw) * dt * c.speed, afloat=True
            )
            if c.fits(g, x, z, yaw, afloat=True):
                c.x, c.z, c.yaw = x, z, yaw
                c.y = max(0, island.ground(x, z))
            else:
                c.speed = 0
                if right and c.fits(g, c.x, c.z, yaw, afloat=True):
                    c.yaw = yaw
        else:
            floor = nav.surface(c.x, c.z)
            lift = g.lift_control
            c.throttle = (
                clamp(c.throttle + gas * dt * 0.73, 0, 1)
                if c.fuel and c.health > 0 and not g.handbrake
                else 0.0
            )
            c.speed += clamp(
                c.top * c.throttle - c.speed,
                -dt * (26 if g.handbrake and c.altitude < 0.5 else 8),
                dt * (12 if boost else 8.4),
            )
            c.rotor_angle = (c.rotor_angle + dt * (6 + c.throttle * 37)) % (2 * pi)
            c.roll += dt * 3.5 * (-right * (0.69 if c.airborne else 0) - c.roll)
            c.yaw += dt * right * (0.63 if c.airborne else min(1.0, c.speed * 0.14))
            takeoff = 17 + 3 * n
            rate = (
                lift * 16
                if c.speed > takeoff
                else min(-3.0, (c.speed - takeoff) * 0.78)
            )
            if c.health < 20:
                rate = min(rate, -6)
            c.vspeed += dt * 2.9 * (rate - c.vspeed)
            c.pitch += dt * 3.4 * (clamp(c.vspeed * 0.019, -0.38, 0.37) - c.pitch)
            x, z = nav.bounds(
                c.x + sin(c.yaw) * dt * c.speed, c.z - cos(c.yaw) * dt * c.speed
            )
            surface = nav.surface(x, z)
            water = island.ground(x, z) < -0.08
            y = min(155, c.y + dt * c.vspeed)
            obstacle = nav.blocked(
                c.x,
                c.y + 1,
                c.z,
                x + sin(c.yaw) * 2,
                y + 1,
                z - cos(c.yaw) * 2,
                wide=0.91,
                gone=g.gone,
            )
            if obstacle:
                if c.speed > 4:
                    g.car_damage(26)
                c.speed = c.throttle = 0
                x, z = c.x, c.z
                surface = floor
                self.tell("Obstruction   /   Turn clear or redeploy")
            if y <= surface + 0.00001:
                hard = c.airborne and (
                    c.vspeed < -8 or abs(c.roll) > 0.39 or (not c.gear and not water)
                )
                if hard or (water and n != 1 and c.speed > 6):
                    g.car_damage(38 if hard else 58)
                    c.speed *= 0.32
                    c.throttle = 0
                    self.tell("Hard landing   /   Check the airframe")
                c.vspeed = 0
                y = surface
                c.pitch *= 1 - dt * 7
            c.x, c.z, c.y = x, z, y
            c.altitude = max(0, y - surface)
            c.airborne = c.altitude > 0.12
            c.climb_rate = c.vspeed
        if g.ride is None:
            return True
        c.fuel = max(0, c.fuel - dt * getattr(g,"consumption",1) * (0.025 + 0.011 * abs(c.speed)))
        g.driven += hypot(c.x - g.x, c.z - g.z)
        g.x, g.z, g.floor = c.x, c.z, c.y
        g.facing = c.yaw
        if g.t - g.looked > 1.65 and not g.aiming:
            g.pan += math.atan2(sin(c.yaw - g.pan), cos(c.yaw - g.pan)) * dt * 4
        return True

    def plane_pitch(self, c):
        return c.pitch - 0.065 if self.cockpit else -0.32 + 0.08 * c.pitch

    def view(self, pos, yaw, elev, roll):
        g = self.g
        c = g.ride
        if getattr(c,"edition",-1)==12:return railway.view(g,c)
        if self.drone > g.t:
            return (
                np.array([g.x - 9 * sin(g.pan), g.floor + 25, g.z + 9 * cos(g.pan)]),
                g.pan,
                -1.22,
                0,
            )
        if c and c.stalled and c.immersion:
            return self.fleet_view(pos,yaw,elev,roll)
        if c and hasattr(c, "wing"):
            yaw = g.pan + (pi if g.rear else 0)
            rest = self.plane_pitch(c)
            pitch = rest if g.rear else g.elev
            if self.cockpit:
                return (
                    np.array(
                        [
                            c.x + sin(c.yaw) * 3.75,
                            c.y + 2.16 + c.pitch * 3,
                            c.z - cos(c.yaw) * 3.75,
                        ]
                    ),
                    yaw,
                    pitch,
                    c.roll * 0.68,
                )
            # Orbit around the point the original chase camera looks at.
            radius = 18 / cos(rest)
            pivot = c.y + 7.7 + 18 * math.tan(rest)
            room = (pivot - nav.surface(c.x, c.z) - 0.37) / radius
            orbit = min(pitch, math.asin(clamp(room, 0, 1)))
            back = radius * cos(orbit)
            x, z = c.x - sin(yaw) * back, c.z + cos(yaw) * back
            y = max(nav.surface(x, z) + 0.37, pivot - radius * sin(orbit))
            return np.array([x, y, z]), yaw, pitch, c.roll * 0.22
        if self.pet:
            return (
                np.array([g.x - sin(yaw) * 5, g.floor + 2.4, g.z + cos(yaw) * 5]),
                yaw,
                g.elev,
                roll,
            )
        return self.fleet_view(pos, yaw, elev, roll)
