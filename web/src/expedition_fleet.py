"""Expedition vehicle systems, pressure, mounted weapons and cockpit instruments."""

from math import sin, cos, pi, hypot
import numpy as np

import island
import navigation as nav
from driving import Hull
from predator import clamp, damp


def configure(c, n):
    if not hasattr(c, "mods"):
        c.mods = set()
    if n == 13:
        c.top, c.thrust, c.turn, c.damage = 14.5, 7.6, 1.24, 0.24
        c.width, c.length = 1.58, 2.75
        c.custom_body = c.sealed = True
        c.mods.update(("Cage", "Tyres"))
    elif n == 14:
        c.top, c.thrust, c.turn, c.damage = 29.0, 14.0, 1.98, 0.84
    elif n == 15:
        c.top, c.thrust, c.turn, c.damage = 11.0, 6.0, 1.19, 0.62
        c.width, c.length = 1.14, 2.79
        c.custom_body = c.sealed = True
        c.hull = Hull(((-2.0, 0.85), (0.0, 1.13), (1.95, 0.91)), 1.39, 1.5, 0.085, 0.07)
        c.diving = False
        c.depth = 0.0
        c.flood = 0.0
    elif n == 16:
        c.top, c.thrust, c.turn, c.damage = 11.5, 5.0, 0.86, 0.52
        c.width, c.length = 1.53, 3.94
        c.custom_body = c.sealed = True
        c.hull = Hull(
            ((-2.75, 1.53), (0.0, 1.62), (3.25, 0.83)), 1.03, 4.21, 0.073, 0.24
        )
    elif n == 17:
        c.top, c.thrust, c.turn, c.damage = 17.0, 6.2, 1.12, 0.73
        c.width, c.length = 1.21, 3.11
        c.supplies = 3


class Systems:
    from waterdrive import recover_vehicle

    dive_kit = False
    scooter = False
    pinger = 0.0
    pressure_at = 0.0
    sinking = None
    shells = ()

    def scuttle(self, depth=4):
        """Rupture the ballast system in the campaign's escape chapter."""
        g = self.g
        c = g.ride
        if getattr(c, "edition", -1) != 15:
            return False
        c.y = g.floor = min(-0.91, max(island.ground(c.x, c.z) + 1.54, -depth))
        c.diving = True
        c.depth = -c.y
        c.health = 28.0
        c.flood = 0.34
        c.ruptured = True
        self.sound("alarm")
        self.tell("Hull breach    /    E  Escape the submarine", 5.0)
        return True

    def escape_sub(self):
        g = self.g
        c = g.ride
        if getattr(c, "edition", -1) != 15:
            return False
        # Test lateral exits first. A blocked side hatch falls back to the
        # conning tower, so a disabled sub can never trap the player.
        x, z = c.x, c.z
        y = c.y
        for side in (-1, 1):
            px, pz = c.x + side * 2.12 * cos(c.yaw), c.z + side * 2.12 * sin(c.yaw)
            if island.ground(px, pz) > y - 1.4 or nav.blocked(
                c.x, y, c.z, px, y, pz, gone=g.gone
            ):
                continue
            x, z = px, pz
            break
        else:
            y += 1.69
        c.speed = c.climb_rate = 0.0
        c.cab_view = False
        if c.health <= 0 or getattr(c, "ruptured", False):
            self.sinking = c
        else:
            # A sound remotely controlled sub returns to the surface.
            c.diving = False
            c.depth = c.y = 0.0
        g.stow_driver()
        g.ride = None
        g.x, g.z = x, z
        g.vertical = g.vx = g.vz = g.swim_vy = 0.0
        g.floor = max(island.ground(x, z), min(-1.17, y - 1.17))
        g.elev = -0.07
        g.safety = g.t + 2.8
        g.interact_held = True
        self.sound("bubbles")
        self.tell("Clear of the hull    /    X  Surface")
        return True

    def sub_drive(self, c, dt, right, gas, boost):
        g = self.g
        breached = getattr(c, "ruptured", False)
        c.steer = damp(c.steer, 0.51 * right, 6.7, dt)
        yaw = c.yaw + c.turn * right * dt
        c.brake = g.handbrake
        throttle = 0 if c.brake or breached else gas
        target = throttle * (c.top if c.fuel else 2.4) * (1.25 if boost else 1.0)
        c.speed += clamp(target - c.speed, -dt * (11 if c.brake else 6), dt * c.thrust)
        x, z = nav.bounds(c.x + dt * c.speed * sin(yaw), c.z - dt * c.speed * cos(yaw))
        lift = -1.1 if breached else g.lift_control * (4.26 if c.fuel else 2.0)
        if not c.fuel and not breached:
            lift = 2.3
        c.climb_rate = damp(c.climb_rate, lift, 4.4, dt)
        y = min(0.0, c.y + c.climb_rate * dt)
        if c.y >= 0.0 and y == 0.0:
            c.climb_rate = min(0.0, c.climb_rate)

        def bed(u, v, angle):
            return 1.5 + max(
                island.ground(u + r * sin(angle), v - r * cos(angle))
                for r in (-2.1, 0, 2.1)
            )

        floor = bed(x, z, yaw)
        # A cavity under a platform or a second craft has a hard ceiling.
        # Reject vertical movement before horizontal resolution to prevent
        # clipping straight through the upper slab during an ascent.
        if abs(y - c.y) > 0.0001 and not c.clearance(g, c.x, c.z, c.yaw, y):
            y = c.y
            c.climb_rate = 0.0
        if floor > c.y + 0.22 or not c.clearance(g, x, z, yaw, max(floor, y)):
            c.speed *= -0.23
            x, z, yaw = c.x, c.z, c.yaw
            floor = bed(x, z, yaw)
        if y < floor:
            y = min(0.0, floor)
            c.climb_rate = 0.0
        c.yaw = yaw
        c.x, c.z, c.y = x, z, y
        c.pitch = damp(c.pitch, 0.042 * c.climb_rate, 4.8, dt)
        c.roll = damp(c.roll, -0.072 * right, 5.2, dt)
        c.rotor_angle = (c.rotor_angle + (1.3 + 2.88 * c.speed) * dt) % (2 * pi)
        if c.diving != (c.y < -0.8):
            self.sound("plunge" if c.y < -0.8 else "foamsplash")
        c.diving = c.y < -0.8
        c.depth = -c.y

    def fleet_view(self, pos, yaw, elev, roll):
        g = self.g
        c = g.ride
        n = getattr(c, "edition", -1)
        if getattr(c, "cab_view", False):
            h = {15: 0.17, 16: 2.09, 13: 2.0, 17: 1.64, 3: 1.81}.get(
                n, 1.42 if c.model < 7 else 1.72
            )
            eye_y = c.y + h
            if n == 15:
                eye_y = min(-0.16, eye_y) if c.diving else max(0.26, eye_y)
            return (
                np.array([c.x + 0.34 * sin(c.yaw), eye_y, c.z - 0.34 * cos(c.yaw)]),
                yaw,
                g.elev,
                c.roll * 0.68,
            )
        if c and g.tow_line and not g.aiming:
            # A higher orbit keeps the boom and the cable visible over the cab.
            pitch = clamp(g.elev, -1.45, -0.27)
            arm = 10.4 * cos(pitch)
            px, pz = c.x - arm * sin(yaw), c.z + arm * cos(yaw)
            py = max(c.y + 2.4 - 10.4 * sin(pitch), nav.surface(px, pz) + 1.0)
            if not nav.blocked(c.x, c.y + 2.4, c.z, px, py, pz, wide=0.14, gone=g.gone):
                return np.array([px, py, pz]), yaw, pitch, 0.0
            return np.array([c.x, c.y + 6.4, c.z]), yaw, min(-0.75, pitch), 0.0
        if n in (13, 15, 16, 17) or (c and c.immersion and c.diving):
            dive = getattr(c, "diving", False)
            pitch = g.elev
            radius = {13: 8.6, 15: 8.7, 16: 11.6, 17: 9.6}.get(n, 8.2)
            h = (
                1.18
                if c.immersion
                else {13: 2.7, 15: 0.06 if dive else 0.86, 16: 1.82, 17: 1.93}[n]
            )
            base = c.y + h
            if not dive:
                base = max(0.6, base)
            top = -0.14 if dive else 250
            x, z = c.x, c.z
            y = base
            for i in range(1, 11):
                back = i * 0.1 * radius * cos(pitch)
                px, pz = c.x - back * sin(yaw), c.z + back * cos(yaw)
                lo = (
                    island.ground(px, pz) + 0.34 if dive else nav.surface(px, pz) + 0.37
                )
                if lo >= top:
                    break
                py = clamp(base - i * 0.1 * radius * sin(pitch), lo, top)
                if nav.blocked(x, y, z, px, py, pz, wide=0.092, gone=g.gone):
                    break
                x, y, z = px, py, pz
            return np.array([x, y, z]), yaw, pitch, c.roll * 0.17
        return pos, yaw, elev, roll

    def fleet_key(self, code):
        g = self.g
        c = g.ride
        n = getattr(c, "edition", -1)
        if code == "KeyE" and c and c.immersion and (c.stalled or c.y < -0.4):
            return g.transport()
        # At a recorder, E belongs to the scan and U remains a hatch exit.
        if (
            code == "KeyE"
            and n == 15
            and self.mode == "Deep Blue"
            and self.goal
            and hypot(g.x - self.goal[0], g.z - self.goal[1]) < 5
        ):
            return False
        if (
            code in ("KeyE", "KeyU")
            and n == 15
            and (c.y < -0.1 or getattr(c, "ruptured", False))
        ):
            return self.escape_sub()
        if code == "KeyP" and c and not hasattr(c, "wing") and not g.overturn:
            c.cab_view = not getattr(c, "cab_view", False)
            g.elev = -0.065 if c.cab_view else -0.234
            self.sound("equip")
            return True
        if code != "KeyY":
            return False
        if g.swimming and self.dive_kit:
            if g.charge <= 0:
                self.tell("No charge    /    Replace battery in pack")
                return True
            self.scooter = not self.scooter
            self.tell("Dive scooter    /    " + ("Powered" if self.scooter else "Idle"))
            self.sound("equip")
            return True
        if not c or g.overturn:
            return False
        if n in (3, 6, 13):
            self.fire_cannon(c, n)
        elif n == 15:
            if self.pinger > g.t:
                return True
            self.pinger = g.t + 4.5
            self.sound("equip")
            self.tell("Sonar    /    Relative bearing and depth")
        elif n == 16:
            if abs(c.speed) > 1:
                self.tell("Stop to deploy the net")
            elif g.t < getattr(c, "catch_at", 0.0):
                self.tell("Net soaking    /    Wait for the next catch")
            elif g.give("Food", 2):
                self.tell("Fish secured in your pack")
                self.sound("foamsplash")
                c.catch_at = g.t + 50.0
            else:
                self.tell("Pack full")
        elif n == 17:
            if abs(c.speed) > 1:
                self.tell("Park to use the kitchen")
            elif not getattr(c, "supplies", 0):
                self.tell("Kitchen empty")
            else:
                c.supplies -= 1
                g.hp = min(100, g.hp + 24)
                g.hunger = min(100, g.hunger + 42)
                g.thirst = min(100, g.thirst + 38)
                self.sound("heal")
                self.tell(f"Field kitchen    /    {c.supplies} meals remain")
        else:
            return False
        return True

    def fire_cannon(self, c, n):
        g = self.g
        if g.t < getattr(c, "reload_at", 0):
            return
        if c.health < 9:
            self.tell("Weapon offline    /    Repair vehicle")
            return
        self.shells = list(self.shells)
        import renderer

        _, eye, _, view = renderer.camera(g)
        aim = -view[2, :3]
        position = np.array([c.x, c.y + {3: 1.17, 6: 2.41, 13: 1.86}[n], c.z])
        # Select the first intercepted volume under the crosshair. This
        # converges the side-mounted pods onto the same aim point.
        dist = 127.0
        for victim, center, r, _ in g.target_volumes():
            delta = np.array(center) - eye
            d = float(delta @ aim)
            if 0.0 < d < dist and np.linalg.norm(delta - d * aim) < r + 0.28:
                dist = d
        delta = eye + aim * dist - position
        direction = delta / max(0.001, np.linalg.norm(delta))
        if n == 3:
            side = 1 if getattr(c, "pod", False) else -1
            c.pod = side < 0
            position += side * 1.78 * np.array([cos(c.yaw), 0.0, sin(c.yaw)])
            direction = (eye + aim * dist - position) / max(
                0.01, np.linalg.norm(eye + aim * dist - position)
            )
        speed = 83.0 if n == 3 else 107.0
        self.shells.append(
            [*position, *(direction * speed), g.t + 2.1, 8 if n != 6 else 5]
        )
        c.kickback = 0.21
        c.reload_at = g.t + {3: 0.81, 6: 0.66, 13: 1.64}[n]
        self.sound("bang")
        self.noise_until = g.t + 5.0
        g.shakes.append((g.t, 1.33))
        self.tell("Weapon cycling", 0.4)

    def projectiles(self, dt):
        g = self.g
        pending = []
        for shot in self.shells:
            x, y, z, vx, vy, vz, until, size = shot
            if until < g.t:
                continue
            v = np.array([vx, vy, vz])
            travel = float(np.linalg.norm(v)) * dt
            p = np.array((x, y, z))
            q = p + v * dt
            impact = nav.blocked(*p, *q, gone=g.gone) or q[1] <= 0
            ray = v / max(0.001, np.linalg.norm(v))
            for _, pt, r, _ in g.target_volumes():
                if (
                    abs(pt[0] - x) > travel + r + 0.1
                    or abs(pt[2] - z) > travel + r + 0.1
                ):
                    continue
                delta = np.array(pt) - p
                along = clamp(float(delta @ ray), 0, travel)
                if float(np.linalg.norm(delta - ray * along)) < r + 0.1:
                    q = p + ray * along
                    impact = True
                    break
            if impact:
                if q[1] <= 0:
                    g.splash(q[0], q[2], 1.6)
                self.blast(q[0], q[2], size, q[1])
            else:
                pending.append([*q, vx, vy - dt * 6.5, vz, until, size])
        self.shells = pending

    def fleet_tick(self, dt):
        g = self.g
        c = g.ride
        if self.shells:
            self.projectiles(dt)
        if not g.swimming or g.charge <= 0:
            self.scooter = False
        if g.submerged:
            limit = 42.0 if self.dive_kit else 20.0
            if g.dive_depth > limit and g.t >= self.pressure_at:
                self.pressure_at = g.t + 1.0
                if not g.explore:
                    g.wound(4)
        if self.sinking:
            hull = self.sinking
            hull.y -= dt * 1.3
            hull.pitch = damp(hull.pitch, 0.62, 0.35, dt)
            hull.roll = damp(hull.roll, 1.19, 0.45, dt)
            if hull.y < island.ground(hull.x, hull.z) + 0.66:
                self.sinking = None
        if not c:
            return
        n = getattr(c, "edition", -1)
        if c.model in (0, 2, 5, 6) and n != 13:
            if c.health > 68:
                c.door_lost = False
            if c.health < 34 and not getattr(c, "door_lost", False):
                c.door_lost = True
                self.sound("glass")
                self.lost_door = (g.t, c.x, c.y + 1.18, c.z, c.yaw, c.speed, c.width)
                self.tell("Door sheared off    /    Repair at a stop")
        if c.stalled:
            c.heat = 0.0
            return
        if n in (3, 6, 13):
            c.turret = g.pan - c.yaw
            c.gun_pitch = clamp(g.elev - c.pitch, -0.47, 0.68)
            c.kickback = max(0.0, getattr(c, "kickback", 0.0) - dt * 0.58)
        if c.model == 7:
            if c.health < 33 and not g.explore or getattr(c, "ruptured", False):
                c.flood = min(
                    1.0, getattr(c, "flood", 0.0) + dt * (0.059 if n == 15 else 0.035)
                )
                if n != 15:
                    c.y = -0.66 * c.flood
                    c.roll += 0.019 * c.flood
                if c.flood >= 1.0:
                    c.health = 0.0
                    c.speed = 0.0
                    if n == 15:
                        self.escape_sub()
                    else:
                        self.sinking = c
                        g.transport()
                    self.tell("Vessel lost    /    Swim clear")
                    return
            if n == 15 and c.y < -50 and g.t >= self.pressure_at:
                self.pressure_at = g.t + 1.0
                g.car_damage(4)
            return
        if c.model < 7:
            if c.tyre and "Tyres" in getattr(c, "mods", ()):
                c.flats = set()
            # Slow, worn-out vehicles may bog on saturated shoulders.
            if (
                g.mud > 0.56
                and c.health < 70
                and abs(c.speed) < 6
                and island.road(c.x, c.z) > 5
                and n not in (8, 13, 14)
            ):
                c.bog = clamp(
                    getattr(c, "bog", 0.0)
                    + dt
                    * (0.63 if c.speed > 0.46 else -1.3 if c.speed < -0.12 else -0.01),
                    0,
                    2,
                )
            else:
                c.bog = 0.0
        if not g.explore and c.heat > 0.94 and c.health < 53:
            c.health = max(0.0, c.health - dt * 2.5)
            if c.model == 8 and c.health < 19:
                c.fuel = 0.0
            if g.t >= getattr(c, "fire_at", 0):
                c.fire_at = g.t + 0.24
                self.fires.append((g.x, g.z, g.t + 0.44))

    def fleet_hud(self, ui, vp, green, amber, red):
        g = self.g
        c = g.ride
        n = getattr(c, "edition", -1)
        dark = (5, 16, 20, 207)
        blue = (132, 230, 237)
        if self.dive_kit and g.swimming:
            ui.box(36, 601, 284, 40, dark, 5)
            ui.txt(
                "SCUBA   /   Y   Scooter " + ("ON" if self.scooter else "OFF"),
                55,
                621,
                16,
                blue,
                "b",
            )
        if g.submerged and g.dive_depth > (42 if self.dive_kit else 20):
            ui.txt("PRESSURE LIMIT    /    X  Rise", 800, 240, 19, red, "b", "c")
        if not c:
            return
        if getattr(c, "cab_view", False):
            # A dark rubber seal frames the laminated windscreen. Damage
            # fractures grow from the side, well clear of the reticle.
            for s in (-1, 1):
                x = 800 + s * 736
                ui.line(x, 61, x + s * 72, 721, (8, 17, 19), 33)
                ui.line(x - s * 15, 61, x + s * 57, 721, (66, 76, 69), 4)
                ui.line(x, 62, x - s * 311, 0, (9, 21, 24), 22)
                for i in range(2 if c.health < 50 else 1 if c.health < 75 else 0):
                    px, py = x, 316 + i * 166
                    for j in range(8):
                        qx, qy = (
                            px - s * (26 + 8 * cos(j * 7)),
                            py + 39 * sin(j * 5.6 + i),
                        )
                        ui.line(px, py, qx, qy, (228, 243, 245, 143), 2)
                        ui.line(
                            qx,
                            qy,
                            qx - s * 23,
                            qy + 24 * cos(j * 7),
                            (205, 222, 229, 123),
                            1,
                        )
                        px, py = qx, qy
            ui.box(590, 655, 420, 42, dark, 7)
            ui.txt(
                f"HDG  {int(g.pan * 180 / pi) % 360:03}°    •    {abs(c.speed):.1f} m/s    •    {abs(c.y):.1f} m",
                800,
                677,
                17,
                blue,
                "b",
                "c",
            )
        prompt = ""
        if n == 15:
            prompt = f"SUB   /   {max(0.0, -c.y):.1f} m     Y  Sonar     U  Exit"
            if self.pinger > g.t:
                ui.box(44, 282, 202, 204, dark, 9)
                cx, cy = 145, 384
                for j in range(24):
                    a = j * pi / 12
                    ui.line(
                        cx + 85 * cos(a),
                        cy + 85 * sin(a),
                        cx + 85 * cos(a + pi / 12),
                        cy + 85 * sin(a + pi / 12),
                        blue,
                    )
                ui.line(cx - 85, cy, cx + 85, cy, blue)
                ui.line(cx, cy - 85, cx, cy + 85, blue)
                r = min(85, (4.5 - self.pinger + g.t) * 67)
                for a in g.local_herd:
                    if not a.hp or a.kind != "mosa":
                        continue
                    dx, dz = c.local(a.x, a.z)
                    if hypot(dx, dz) < r:
                        ui.diamond(cx + dx, cy - dz, 6, red, True)
                        ui.txt(
                            f"{abs(a.y):.0f} m",
                            cx + dx,
                            cy - dz + 14,
                            13,
                            blue,
                            "b",
                            "c",
                        )
                ui.txt("SONAR    /    85 m", 145, 503, 16, blue, "b", "c")
        elif n in (3, 6, 13):
            remain = max(0.0, getattr(c, "reload_at", 0) - g.t)
            prompt = (
                f"RELOADING    {remain:.1f} s"
                if remain
                else "Y   Fire rocket"
                if n == 3
                else "Y   Fire cannon"
            )
            for a in (-1, 1):
                ui.line(800 + a * 12, 450, 800 + a * 22, 450, amber, 2)
                ui.line(800, 450 + a * 12, 800, 450 + a * 22, amber, 2)
        elif n == 16:
            prompt = "Y   Fish when stopped"
        elif n == 17:
            prompt = f"Y   Field kitchen    /    {c.supplies} meals"
        if getattr(c, "flood", 0) > 0:
            prompt = f"FLOODING   {100 * c.flood:.0f}%    /    E  Escape"
        if getattr(c, "bog", 0) > 1:
            prompt = "BOGGED    /    S   Reverse free"
        if getattr(c, "heat", 0) > 0.94 and c.health < 53:
            prompt = "ENGINE FIRE    /    Stop and repair"
        if prompt:
            ui.box(40, 233, 352, 38, dark, 4)
            ui.txt(
                prompt, 54, 253, 16, red if getattr(c, "flood", 0) > 0 else amber, "b"
            )
