"""Impulse, skid and cage contacts for the wheeled vehicles."""

from math import atan2, ceil, cos, exp, pi, sin

import navigation as nav

# One side of each hull. Coordinates are in the same frame as motor_mesh,
# measured from the tyre contact plane. The radio whip bends on contact.
_HULLS = (
    (
        (0.98, 0, -1.27),
        (0.98, 0, 1.27),
        (1.04, 0.42, 0),
        (0.76, 1.26, -1.80),
        (0.43, 1.58, 1.98),
        (0.75, 1.97, -0.30),
        (0.59, 2.07, -0.31),
        (0.73, 1.98, 0.69),
    ),
    (
        (0.78, 0, -1.00),
        (0.78, 0, 1.00),
        (0.83, 0.34, 0),
        (0.57, 0.90, -1.36),
        (0.67, 1.40, 1.25),
        (0.61, 1.77, -0.04),
        (0.48, 1.84, -0.08),
        (0.61, 1.77, 0.53),
    ),
)


class Impact:
    """Integrate translation about the mass center, then recover the mesh origin."""

    def __init__(self, g, car, side, strong):
        self.car, self.side, self.strong = car, side, strong
        self.age, self.done, self.hits = 0.0, False, []
        self.landed = None
        self.last_hit = -1.0
        self.clear = car.x, car.z, car.yaw
        self.height = 0.73 if car.kind else 0.86
        self.hull = _HULLS[car.kind]
        if car.model >= 2:
            w, h, d = (0.83, 1.84, 1.63) if car.kind else (1.04, 2.07, 2.14)
            k = (0.0, 0.0, 2.43, 1.3, 1.16, 2.14, 2.37)[car.model] / h
            self.hull = tuple(
                (u * car.width / w, v * k, t * car.length / d) for u, v, t in self.hull
            )
            self.height *= k
        x, y, z = self._offset()
        self.cx, self.cy, self.cz = car.x + x, car.y + y, car.z + z

        # Keep the original road momentum in world space as the chassis yaws.
        forward = car.speed * (0.72 if strong else 0.84)
        lateral = side * (4.5 if strong else 3.8) * (1.12 if car.kind else 1)
        s, c = sin(car.yaw), cos(car.yaw)
        self.vx = forward * s + lateral * c
        self.vz = -forward * c + lateral * s
        self.vy = 5.55 if strong else 0.0
        self.yaw_rate = side * (0.58 if strong else 0.89)
        self.roll_rate = -side * (2.77 if strong else 7.05)
        self.pitch_rate = -0.16 if strong else -1.18
        self.wheel_speed = car.speed

    def _offset(self):
        car = self.car
        u = -self.height * sin(car.roll)
        v = self.height * cos(car.roll)
        w = v * sin(car.pitch)
        s, c = sin(car.yaw), cos(car.yaw)
        return u * c - w * s, v * cos(car.pitch), u * s + w * c

    def _contact(self):
        """Height of the mass center at which the lowest hull point just touches."""
        car = self.car
        s, c = sin(car.yaw), cos(car.yaw)
        sp, cp = sin(car.pitch), cos(car.pitch)
        sr, cr = sin(car.roll), cos(car.roll)
        highest = -1e6
        for width, y, z in self.hull:
            y -= self.height
            for x in (-width, width):
                u, v = x * cr - y * sr, x * sr + y * cr
                w = sp * v + cp * z
                px, pz = self.cx + c * u - s * w, self.cz + s * u + c * w
                ground = nav.surface(px, pz)
                level = ground - cp * v + sp * z
                if level > highest:
                    highest = level
                    point = px, ground, pz
        return highest, point

    def _hit(self, point, power, landing=False):
        if power > 0.10 and (landing or self.age - self.last_hit > 0.09):
            self.hits.append((*point, min(1.0, power)))
            self.last_hit = self.age

    def _try_pose(self, g, x, z, yaw):
        # The ledge test must reference the road under the hull, not the
        # airborne mesh origin. Remember a clear resting spot on steep banks.
        car = self.car
        car.y = nav.surface(x, z)
        if not car.fits(g, x, z, yaw):
            return False
        self.cx, self.cz, car.yaw = self.clear = x, z, yaw
        return True

    def _slide(self, g, dt):
        car = self.car
        dx, dz = self.vx * dt, self.vz * dt
        yaw = car.yaw + self.yaw_rate * dt
        x, z = self.cx + dx, self.cz + dz
        if self._try_pose(g, x, z, yaw):
            return
        if self._try_pose(g, x, z, car.yaw):
            self.yaw_rate *= -0.21
            return
        # Resolve the blocked component and slide along the obstacle.
        impact = 0.0
        if not self._try_pose(g, x, self.cz, car.yaw):
            impact = abs(self.vx)
            self.vx *= -0.23
        if not self._try_pose(g, self.cx, z, car.yaw):
            impact = max(impact, abs(self.vz))
            self.vz *= -0.23
        self.yaw_rate *= -0.26
        self._hit((self.cx, self.cy, self.cz), impact / 14.0)

    def _attitude(self, dt):
        car = self.car
        if self.strong and self.landed is None:
            # Free rotation until impact. Limit over-rotation on a downslope.
            if -self.side * car.roll > pi:
                self.roll_rate *= exp(-8 * dt)
        else:
            # Match the local grade, including the taller forward light bar.
            s, c = sin(car.yaw), cos(car.yaw)
            if self.strong:
                (_, front, f), (u, rear, b) = self.hull[-2:]
            else:
                front = rear = 0
                u, b = car.width * 0.82, car.length * 0.64
                f = -b
            fl, fr, bl, br = (
                nav.surface(self.cx + i * c - j * s, self.cz + i * s + j * c)
                for j in (f, b)
                for i in (-u, u)
            )
            pitch = atan2(0.5 * (fl + fr - bl - br) + front - rear, b - f)
            roll = atan2(fr + br - fl - bl, 4 * u) - (
                self.side * pi if self.strong else 0
            )
            self.roll_rate += ((roll - car.roll) * 133 - self.roll_rate * 10.5) * dt
            self.pitch_rate += ((pitch - car.pitch) * 94 - self.pitch_rate * 9.4) * dt
            self.bank = roll
        car.pitch += self.pitch_rate * dt
        car.roll += self.roll_rate * dt

    def _step(self, g, dt):
        car = self.car
        self.age += dt
        self._slide(g, dt)
        self._attitude(dt)
        floor, point = self._contact()
        s, c = sin(car.yaw), cos(car.yaw)
        if self.strong:
            self.cy += (self.vy - 4.905 * dt) * dt
            self.vy -= 9.81 * dt
            if self.cy <= floor:
                self.cy = floor
                # A steep uphill bank can intercept the hull at the apex.
                # Latch this first contact even below the rebound threshold.
                if self.landed is None and self.vy <= 0:
                    self._hit(point, max(0.52, -self.vy / 4.55), landing=True)
                    self.landed = self.age
                    self.roll_rate *= 0.78
                    self.pitch_rate = 0.96
                    self.vx *= 0.63
                    self.vz *= 0.63
                    self.vy *= -0.23
                elif self.vy < -0.75:
                    self._hit(point, -self.vy / 4.55)
                    self.vy *= -0.23
                else:
                    self.vy = max(0.0, self.vy)
            if self.landed is not None:
                # Grind to a stop on the roof, with a short rebound.
                drag = exp(-3.9 * dt)
                self.vx *= drag
                self.vz *= drag
                self.yaw_rate *= drag
                self.done = self.age - self.landed >= 1.08
            self.wheel_speed *= exp(-1.27 * dt)
        else:
            # One set of wheels remains planted. Report the opposite wheels
            # slapping down at the first return through level.
            self.cy = floor
            if (
                self.landed is None
                and self.age > 0.15
                and ((car.roll - self.bank) * self.side >= 0 or self.age > 0.5)
            ):
                self.landed = self.age
                self._hit(point, 0.38, landing=True)
            slip = (self.vx * c + self.vz * s) * (1 - exp(-4.6 * dt))
            self.vx -= slip * c
            self.vz -= slip * s
            self.yaw_rate *= exp(-3.7 * dt)
            self.wheel_speed = self.vx * s - self.vz * c
            self.done = self.age >= 0.94

        car.speed = self.vx * s - self.vz * c
        car.spin += self.wheel_speed * dt / car.radius
        car.steer *= exp(-5 * dt)
        x, y, z = self._offset()
        car.x, car.y, car.z = self.cx - x, self.cy - y, self.cz - z
        if self.done:
            # On a bank, the mesh origin is horizontally offset from the mass
            # center. Keep its parked obstacle volume clear of neighboring cars.
            car.y = nav.surface(car.x, car.z)
            if not car.fits(g, car.x, car.z, car.yaw):
                car.x, car.z, car.yaw = self.clear
            if self.strong:
                car.speed = 0.0
                x, y, z = self._offset()
                self.cx, self.cz = car.x + x, car.z + z
                self.cy, _ = self._contact()
                car.y = self.cy - y
            else:
                car.pose(0, 0, 0)
                x, y, z = self._offset()
                self.cx, self.cy, self.cz = car.x + x, car.y + y, car.z + z

    def tick(self, g, dt):
        # Bound displacement even when rendering stalls.
        if dt <= 0:
            return
        steps = max(1, ceil(dt * 120))
        for _ in range(steps):
            if self.done:
                break
            self._step(g, dt / steps)
