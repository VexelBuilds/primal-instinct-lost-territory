"""Surface and airborne transport. The drive train works in the car's frame, independent of the orbit camera."""

from dataclasses import dataclass
from math import atan2, cos, hypot, pi, sin

import island
import land
import waterdrive
import navigation as nav
import wallguard as walls
from chase import Chases
from geometry import ease
from predator import clamp, damp, limit

PARKS = (
    (0, 36.0, 9.15, pi / 2),
    (1, 41.7, 5.35, pi / 2),
    (0, -40.0, 8.9, -pi / 2),
    (1, 94, 12.85, pi / 2),
    (0, 154.3, -54, pi),
    (1, 82.0, -106.9, -pi / 2),
    (0, -95.0, -106.9, pi / 2),
    (1, -154.0, 37.0, 0.0),
    (0, -96.0, 116.1, -pi / 2),
    (1, 94.0, 116.9, -pi / 2),
    (0, 9.0, 115.0, pi / 2),
    (1, -60.0, -19, 0.0),
)


# Parking bays, seaports and the airfield pad use the same anchors as the world mesh.
BERTHS = ((7, 211.0, -50.0, pi + 0.04), (7, 395.5, -2.0, pi * 0.68), (7, -87.0, 339.5, 2 * pi / 3))
# Keep through traffic clear of both approaches to the road bridges.
MOORINGS = (
    (9, 214.0, -32.0, pi + 0.107),
    (10, 204.0, 30.0, 0.0),
    (9, -205.0, 37.0, 0.0),
    (10, -205.0, 46.0, pi),
    (9, -355.0, 65.0, pi),
)
# Longitudinal stations and half beams, bow facing negative Z. The full
# passenger and fan heights clear the high spans but never the low piers.
@dataclass(frozen=True)
class Hull:
    stations: tuple
    draft: float
    height: float
    lean: float
    slip: float


WATERCRAFT = {
    7: Hull(((-1.6, 1.12), (0.0, 1.24), (1.78, 0.87)), 0.15, 1.93, 0.11, 0.195),
    9: Hull(((-0.95, 0.5), (0.0, 0.59), (1.1, 0.46)), 0.13, 1.93, 0.215, 0.105),
    10: Hull(((-1.02, 1.18), (0.0, 1.17), (1.41, 1.06)), 0.075, 2.7, 0.062, 0.26),
}
PARKS += (
    tuple(
        (model, x + 10, z - 5, pi / 2)
        for (x, z, _, _), model in zip(island.REGIONS, (6, 4, 5, 2, 3, 4, 2, 6, 5, 3))
    )
    + BERTHS
    + ((8, -262.0, -194.0, pi / 2),)
    + MOORINGS
)
# Half width/length, maximum m/s, acceleration, yaw rate, damage scale, wheel radius, lights
VEHICLES = (
    (
        "Ranger 4×4",
        1.04,
        2.14,
        18.4,
        8.4,
        1.47,
        0.83,
        0.421,
        (0.69, 1.0, -2.13),
        (0.81, 0.94, 2.13),
    ),
    (
        "Rally buggy",
        0.83,
        1.63,
        22.6,
        10.9,
        1.75,
        1.22,
        0.36,
        (0.44, 0.78, -1.57),
        (0.68, 0.82, 1.52),
    ),
    (
        "Troop truck",
        1.21,
        2.74,
        16.5,
        6.7,
        1.14,
        0.65,
        0.489,
        (0.67, 1.15, -2.62),
        (0.96, 1.27, 2.67),
    ),
    (
        "Motorcycle",
        0.39,
        1.1,
        28.0,
        13.0,
        2.12,
        1.44,
        0.327,
        (0, 0.938, -0.62),
        (0, 0.781, 0.99),
    ),
    (
        "Quad",
        0.67,
        1.19,
        20.6,
        12.4,
        2.23,
        1.12,
        0.30,
        (0.414, 0.676, -1.16),
        (0.414, 0.676, 1.16),
    ),
    (
        "Pickup",
        1.07,
        2.47,
        21.0,
        8.6,
        1.34,
        0.91,
        0.413,
        (0.67, 1.0, -2.35),
        (0.8, 1.14, 2.42),
    ),
    (
        "Armored car",
        1.21,
        2.57,
        15.4,
        6.6,
        1.24,
        0.38,
        0.484,
        (0.67, 1.29, -2.45),
        (0.97, 1.27, 2.52),
    ),
    (
        "Speedboat",
        1.25,
        2.8,
        26.0,
        9.6,
        1.47,
        0.93,
        1.0,
        (0.627, 0.713, -2.42),
        (0.676, 0.617, 2.02),
    ),
    (
        "Helicopter",
        1.05,
        2.08,
        32.0,
        10.7,
        1.23,
        0.92,
        1.0,
        (0.421, 0.864, -2.083),
        (0.769, 1.78, 4.59),
    ),
    ("Jet ski", 0.59, 1.61, 32.2, 15.4, 2.24, 1.15, 1.0,
     (0.197, 0.568, -1.34), (0.319, 0.366, 1.372)),
    ("Airboat", 1.18, 2.52, 23.0, 9.2, 1.57, 0.77, 1.0,
     (0.671, 0.717, -2.281), (0.963, 0.49, 2.213)),
)
SITES = island.SITES + island.REGIONS
LARGE = frozenset(
    ("brach", "trike", "carno", "spino", "para", "allo", "stego", "anky", "mosa")
)


@dataclass(eq=False)
class Car:
    kind: int
    x: float
    z: float
    yaw: float
    y: float = 0.0
    pitch: float = 0.0
    roll: float = 0.0
    spin: float = 0.0
    steer: float = 0.0
    speed: float = 0.0
    health: float = 100.0
    brake: bool = False
    airborne: bool = False

    fuel: float = 100.0
    lights: bool = True
    tyre: bool = False
    altitude: float = 0.0
    climb_rate: float = 0.0
    rotor_angle: float = 0.0
    crumple: float = 0.0
    crushed_at: float = -10.0
    drift: float = 0.0
    # Recovery equipment and underwater state are persisted separately from marine hulls.
    snorkel: bool = False
    waterproof: bool = False
    winch: bool = False
    winch_truck: bool = False
    salvaged: bool = False
    stalled: bool = False
    sunk: bool = False
    glass_broken: bool = False
    immersion: float = 0.0
    flooding: float = 0.0
    wet_clock: float = 0.0

    @property
    def fuel_capacity(self):
        return 185.0 if "Fuel tank" in getattr(self, "mods", ()) else 100.0

    def __post_init__(self):
        # Small and large frame families share existing raptor grips and rollover rigs.
        # Separate the mesh/seat rig from the physics and encounter family.
        self.rig = self.kind
        self.hull = WATERCRAFT.get(self.rig)
        self.model = 7 if self.hull else self.rig
        self.kind = int(self.model in (1, 3, 4))
        (
            self.name,
            self.width,
            self.length,
            self.top,
            self.thrust,
            self.turn,
            self.damage,
            self.radius,
            self.head,
            self.tail,
        ) = VEHICLES[self.rig]
        self.pose(0, 0, 0)

    def pose(self, dt, ax, tilt):
        if self.model == 7:
            self.y = 0.0
            self.pitch = damp(self.pitch, 0.003 * abs(self.speed) + 0.003 * ax, 5, dt)
            self.roll = damp(self.roll, -self.hull.lean * tilt * min(1.0, abs(self.speed) / 6), 7, dt)
            if self.rig == 10 and self.health > 0 and self.fuel:
                self.rotor_angle = (self.rotor_angle + (6 + 1.45 * abs(self.speed)) * dt) % (2 * pi)
            return
        if self.model == 8:
            if not dt:
                self.y = nav.surface(self.x, self.z)
            self.pitch = damp(self.pitch, -0.006 * self.speed, 4, dt)
            self.roll = damp(
                self.roll, -0.24 * tilt * min(1, abs(self.speed) * 0.10), 6, dt
            )
            return
        # Four tyre contact patches establish the sprung body's pitch and bank.
        s, c = sin(self.yaw), cos(self.yaw)
        u, v = self.width * 0.82, self.length * 0.64
        a, b, d, e = (
            nav.surface(self.x + i * u * c + j * v * s, self.z + i * u * s - j * v * c)
            for i, j in ((-1, 1), (1, 1), (-1, -1), (1, -1))
        )
        self.y = max((a + b + d + e) * 0.25, nav.surface(self.x, self.z) - 0.092)
        pitch = atan2((a + b - d - e), 4 * v) + ax * 0.0024
        roll = atan2((b + e - a - d), 4 * u) + tilt * (
            -0.29 if self.model == 3 else 0.057
        )
        if self.tyre:
            roll += 0.062
        self.pitch = damp(self.pitch, pitch, 16.0, dt) if dt else pitch
        self.roll = damp(self.roll, roll, 15.0, dt) if dt else roll

    def local(self, x, z):
        s, c = sin(self.yaw), cos(self.yaw)
        return (x - self.x) * c + (z - self.z) * s, (x - self.x) * s - (z - self.z) * c

    def outside(self, x, z, r):
        if getattr(self,"edition",-1)==12 and 989<x<1169 and abs(z)<305:
            import railway
            return railway.clearance(self,x,z,r)
        if (
            abs(x - self.x) > self.length + r + 1
            or abs(z - self.z) > self.length + r + 1
        ):
            return x, z
        i, j = self.local(x, z)
        u = self.width + r - abs(i)
        v = self.length + r - abs(j)
        if u <= 0 or v <= 0:
            return x, z
        s, c = sin(self.yaw), cos(self.yaw)
        if u < v:
            a = u if i > 0 else -u
            return x + c * a, z + s * a
        a = v if j > 0 else -v
        return x + s * a, z - c * a

    def landing_floor(self):
        if self.y >= 33.9 and abs(self.x - 894) < 9.9 and abs(self.z + 870) < 9.9:
            return 34.
        return nav.surface(self.x,self.z)

    def clearance(self, g, x, z, yaw, y, above=0.0):
        """Aircraft and boat contacts use vertical hull intervals independent of land bounds."""
        sea = self.model == 7
        if sea:
            if island.reach(x, z) > 1.12 or max(abs(x), abs(z)) > 2230:
                return False
        elif nav.bounds(x, z) != (x, z):
            return False
        s, c = sin(yaw), cos(yaw)
        hull = (
            self.hull.stations
            if sea
            else (
                (-4.72, 0.41),
                (-2.94, 0.29),
                (-1.22, 0.81),
                (0.12, 1.0),
                (1.31, 0.75),
            )
        )
        for d, r in hull:
            px, pz = x + d * s, z - d * c
            lo = y if sea or d > -2 else y + 1.43
            if sea:
                # A bridge is an overhead surface. Test the bed, both
                # gunwales and the low docks independently of the road.
                for u in (0.0, -0.8 * r, 0.8 * r):
                    a, b = px + u * c, pz + u * s
                    if land.ground(a, b) > -self.hull.draft:
                        return False
                    deck = nav.province.bridge_at(a, b, g.gone)
                    if deck is not None and deck < 3:
                        return False
                    if nav.dock(a, b, g.gone) is not None:
                        return False
            elif nav.surface(px, pz) > lo + 0.36:
                return False
            for a, b, w, l, ca, sa, bottom, top, tree, tag in nav.nearby(px, pz):
                if (
                    tag in g.gone
                    or top <= lo + 0.08
                    or bottom >= y + (self.hull.height if sea else 2.75) + above
                ):
                    continue
                u, v = px - a, pz - b
                if abs(u * ca + v * sa) < w + r and abs(v * ca - u * sa) < l + r:
                    return False
            for o in g.vehicles:
                if (
                    o is not self
                    and y - 2.4 < o.y < y + above + 2.4
                    and o.outside(px, pz, r) != (px, pz)
                ):
                    return False
        return True

    def takeoff_clear(self, g):
        return (
            self.y > 0.03
            and self.clearance(g, self.x, self.z, self.yaw, self.y, above=16)
        )

    def fits(self, g, x, z, yaw, contacts=None, *, afloat=False):
        if self.model >= 7:
            return self.clearance(g, x, z, yaw, self.y)
        # Three overlapping hull circles prevent the front wings cutting through walls.
        s, c = sin(yaw), cos(yaw)
        for u in (-1, 1, 0):
            v = u * (self.length - self.width + 0.1)
            px, pz = x + v * s, z - v * c
            if afloat:
                # The amphibian can drive on a span or float in the channel below.
                deck = nav.province.bridge_at(px, pz, g.gone)
                if deck is not None and deck < 3:
                    return False
                y = max(0, land.ground(px, pz))
            else:
                y = nav.surface(px, pz)
            # Water offers drag, never a solid boundary. Preserve cliff, bridge
            # and structure contacts relative to the shoreline reference.
            if abs(y - max(self.y, 0.0)) > 1.4 and (y > 0.0 or land.ground(px,pz) >= 0.0):
                return False
            if not g.broken and abs(px) < 4.55 and abs(pz + 2.29) < 1.13:
                if contacts is None:
                    return False
                contacts[nav.FENCE] = (0, -2.29, 3.45, 0, 1.34, False)
            panels = g.door_panels(px, pz) if g.doors else None
            a, b = nav.collide(px, pz, self.y if self.immersion else y, self.width,
                               False, g.gone, contacts, panels, afloat=afloat or bool(self.immersion))
            if abs(a - px) + abs(b - pz) > 0.0001:
                return False
            for o in g.vehicles:
                if o is self or abs(px - o.x) > 4 or abs(pz - o.z) > 4:
                    continue
                if (afloat or o.model == 7 or o.immersion) and abs(y - o.y) > 3:
                    continue
                if o.outside(px, pz, self.width) != (px, pz):
                    return False
        return True


class Fleet(Chases):
    def push_through(self, car, x, z, yaw):
        # Only a failed move can break things. Parking, spawning and AI
        # clearance probes use the same hull without changing the world.
        speed = abs(car.speed)
        if car.model >= 7 or speed < 4:
            return False
        contacts = {}
        if not car.fits(self, x, z, yaw, contacts) or not contacts:
            return False
        mass = (1, 0.82, 1.32, 0.49, 0.65, 1.08, 1.42)[car.model]
        momentum = speed * mass
        parts = {}
        loss = 0
        for tag, (a, b, w, lo, hi, tree) in contacts.items():
            part = self.obstacles.get(tag) or nav.province.TAGS.get(tag)
            if tree:
                if w > 0.34 or momentum < 6.5 + 14 * w:
                    return False
                if part is None:
                    # Outer-island trees are streamed directly into navigation.
                    part = nav.province.Part(a, b, w, w, lo, hi, "tree", -1)
                loss += 0.18
            elif tag == nav.FENCE or (part and part.material == "fence"):
                if momentum < 5.5:
                    return False
                loss += 0.07
            elif tag in nav.TIMBER or (part and part.material == "furniture"):
                if momentum < 7:
                    return False
                loss += 0.1
            else:
                return False
            parts[tag] = part
        # All contacts must yield. A wall behind a fence still stops the car.
        direction = 1 if car.speed > 0 else -1
        dx, dz = direction * sin(yaw), -direction * cos(yaw)
        for tag, part in parts.items():
            if part is None:
                a, b = contacts[tag][:2]
                self.destroyed[tag] = (self.t, dx, dz)
                self.contacts[tag] = (a, b)
                self.gone = self.gone.union([tag])
                self.replan = 0
                if tag == nav.FENCE:
                    self.broken = True
                    self.crash = self.t
                self.sound_at("crash" if tag == nav.FENCE else "splinter", a, b, 0.88)
                self.debris(a, car.y + 0.55, b, 0.77, False)
                self.shakes.append((self.t, 1.65))
            else:
                self.damage(tag, 100, dx, dz, part)
        car.speed *= 1 - min(0.45, loss / mass)
        return True

    def init_cars(self):
        self.init_chase()
        self.wet_vehicles = set()
        self.tow_line = None
        self.wreck_scan = 0.
        self.vehicles = []
        self.ride = None
        self.drive_alert = self.motor_heard = self.skid_at = self.bump_at = (
            self.hit_car
        ) = self.honk = -100.0
        self.roadside = None
        self.return_ski = None
        self.visited = set()
        self.destination = None
        self.driven = 0.0
        self.spray_at = 0
        self.motor_dust = []
        self.handbrake = False
        self.rear = False
        self.wilds = False
        self.crush_check = self.rotor_at = 0.0
        self.lift_control = 0

    def place_cars(self):
        self.vehicles = [Car(*args) for args in PARKS]
        if not self.wilds:
            self.vehicles[0] = Car(0, 47.5, 9.15, pi / 2)

    def spawn_vehicle(self, model):
        if self.submerged:
            self.note("Surface first   /   Hold X or Space")
            return False
        if (
            self.ride
            or self.vault
            or self.hide is not None
            or self.watching is not None
            or self.captured
            or self.pinned
            or self.climb
            or self.recovery
            or self.dodging
        ):
            self.note("Stand on clear ground on foot first")
            return False
        if len(self.vehicles) >= 80:
            self.note("Vehicle limit reached")
            return False
        if model in WATERCRAFT:
            _, a, b, yaw = min(
                (q for q in BERTHS + MOORINGS if q[0] == model),
                key=lambda q: hypot(q[1] - self.x, q[2] - self.z),
            )
            boat = next(
                (
                    c
                    for c in self.vehicles
                    if c.rig == model and hypot(c.x - a, c.z - b) < 3.0
                ),
                None,
            )
            if not boat:
                boat = Car(model, a, b, yaw)
                if not boat.fits(self, a, b, yaw):
                    self.note("Blocked slipway")
                    return False
                self.vehicles.append(boat)
            boat.fuel = boat.health = 100.0
            boat.crumple = 0.0
            self.board(boat)
            self.note(boat.name + "  /  Brake, then E to swim or step ashore")
            return True
        # Prefer the near side of a vehicle, oriented with the camera.
        near = min(2.15, VEHICLES[model][1] + 1.45)
        for radius in (near, 3.6, 5.9, 8.5, 12.0):
            for d in (0, -1, 1, -2, 2, -3, 3, 4):
                angle = self.pan + d * pi / 4
                x, z = self.x + sin(angle) * radius, self.z - cos(angle) * radius
                yaw = angle + pi / 2
                car = Car(model, x, z, yaw)
                if (
                    car.y < 0.04
                    or abs(car.y - self.floor) > 1.75
                    or not car.fits(self, x, z, yaw)
                    or (model == 8 and not car.takeoff_clear(self))
                ):
                    continue
                if nav.blocked(
                    self.x,
                    self.floor + 0.85,
                    self.z,
                    x,
                    car.y + 0.85,
                    z,
                    gone=self.gone,
                ):
                    continue
                if car.outside(self.x, self.z, 0.46) != (self.x, self.z):
                    continue
                self.vehicles.append(car)
                self.pan = angle
                prompt = (
                    "E to enter"
                    if self.enterable() is car and self.context() is None
                    else "Move closer to enter"
                )
                self.note(car.name + " ready  /  " + prompt)
                return True
        self.note("Find open ground for this vehicle")
        return False

    def vehicle_service(self, job):
        car = self.ride or self.enterable()
        if not car:
            return False
        if job == "lights":
            if car.health <= 40:
                self.note("Lights broken  /  Use a repair kit")
                return False
            car.lights = not car.lights
            self.note("Lights on" if car.lights else "Lights off", 1.0)
            return True
        if abs(car.speed) > 1.5 or car.altitude > 0.15 or self.overturn:
            return False
        if job == "fuel" and car.fuel < car.fuel_capacity - 0.1:
            car.fuel = min(car.fuel_capacity, car.fuel + 65.0)
            return True
        if job == "repair" and car.stalled:
            if car.immersion > .19 or car.salvaged:
                self.note("Winch onto dry ground first")
                return False
            waterdrive.restore(car)
            return True
        if job == "repair" and (car.health < 100 or car.tyre or car.crumple > 0):
            # A flipped chassis must have room to roll back onto its wheels.
            if abs(car.roll) > 1.0:
                car.y = nav.surface(car.x, car.z)
                if not car.fits(self, car.x, car.z, car.yaw):
                    return False
                car.airborne = False
                car.roll = car.pitch = 0.0
                car.pose(0, 0, 0)
            car.health = 100.0
            car.crumple = car.drift = 0.0
            car.tyre = False
            car.flats = set()
            car.flood = car.heat = car.bog = 0.
            car.lights = True
            return True
        return False

    def parked_crush(self):
        """A heavy animal can crumple or shove a parked vehicle within earshot."""
        if self.explore or self.t < self.crush_check:
            return
        self.crush_check = self.t + 0.17
        active = [
            (a.x, a.y, a.z, a.speed, a.yaw)
            for a in self.fauna
            if a.kind in LARGE
            and a.hp
            and a.speed > 0.52
            and a.dist(self.x, self.z) < 90.0
        ]
        if self.speed > 0.55 and self.distance < 90 and getattr(self, "rex_hp", 1) > 0:
            active.append((self.dx, self.beastfloor, self.dz, self.speed, self.yaw))
        if not active:
            return
        for car in self.vehicles:
            if car is self.ride or self.t - car.crushed_at < 1.45:
                continue
            if car.health<=0:
                # An overturned wreck can snag on the passing animal and drag.
                if car.model<7 and abs(car.roll)>1. and hypot(car.x-self.x,car.z-self.z)<60:
                    for x,y,z,speed,yaw in active:
                        if abs(car.y-y)>1.8 or hypot(x-car.x,z-car.z)>3.7:continue
                        dx,dz=.32*sin(yaw),.32*cos(yaw)
                        for _ in range(5):
                            if not car.fits(self,car.x+dx,car.z+dz,car.yaw):break
                            car.x+=dx
                            car.z+=dz
                            car.y=nav.surface(car.x,car.z)+.71
                        car.crushed_at=self.t
                        self.sound_at("metalhit",car.x,car.z,.53)
                        break
                continue
            if abs(car.x - self.x) > 84 or abs(car.z - self.z) > 84:
                continue
            for x, y, z, speed, yaw in active:
                if abs(x - car.x) > 4.6 or abs(z - car.z) > 4.6 or abs(y - car.y) > 2.0:
                    continue
                if car.outside(x, z, 1.11) == (x, z):
                    continue
                if nav.blocked(
                    x, y + 1.0, z, car.x, car.y + 0.8, car.z, gone=self.gone
                ):
                    continue
                car.crushed_at = self.t
                car.health = max(
                    0.0, car.health - (18 + min(48.0, 5.6 * speed)) * car.damage * getattr(self,"vehicle_damage",1)
                )
                car.crumple = min(1.0, (100 - car.health) * 0.01)
                if car.model < 7 and car.health < 56 and getattr(car,"edition",-1)!=13:
                    car.tyre = True
                    car.flats={(1,-1)}
                self.debris(car.x, car.y + 1.0, car.z, 0.78)
                self.sound_at("metalhit", car.x, car.z, 0.91)
                if car.model >= 7:
                    break
                dx, dz = sin(yaw), cos(yaw)
                turn = 0.064 if (car.x - x) * dz > (car.z - z) * dx else -0.064
                for _ in range(2):
                    px, pz = car.x + 0.24 * dx, car.z + 0.24 * dz
                    if not car.fits(self, px, pz, car.yaw + turn):
                        break
                    car.x, car.z, car.yaw = px, pz, car.yaw + turn
                    car.pose(0, 0, 0)
                break

    def enterable(self):
        if (
            self.recovery
            or self.submerged
            or self.vault
            or self.captured
            or self.pinned
            or self.climb
            or self.dodging
            or self.evacuating
            or self.vertical < -0.35
            or self.ride
            or self.result
        ):
            return
        # For the first few seconds after a hit, offer the rider's ski
        # before any other boat whose boarding radius overlaps the splash.
        cars = self.vehicles
        if self.return_ski and self.t < self.safety and self.return_ski in cars:
            cars = (self.return_ski, *cars)
        for car in cars:
            if car.salvaged:continue
            if (
                abs(self.x - car.x) > 4.6
                or abs(self.z - car.z) > 4.6
                or abs(self.floor - car.y)
                > (3.0 if abs(car.roll) > 1.0 and car.health <= 0.0 else 1.35)
            ):
                continue
            u, v = car.local(self.x, self.z)
            if hypot(max(0, abs(u) - car.width), max(0, abs(v) - car.length)) < (
                2.24 if car.model == 7 else 1.68
            ) and not nav.blocked(
                self.x,
                0.34 if self.swimming else self.floor + 0.94,
                self.z,
                car.x,
                car.y + 1.0,
                car.z,
                gone=self.gone,
            ):
                return car

    def transport(self):
        if self.result:
            return False
        if self.overturn:
            self.exit_queued = True
            return True
        if self.recovery:
            return True
        if self.ride and self.ride.immersion and (self.ride.stalled or self.ride.y<-.4):
            return waterdrive.flooded_exit(self,self.ride)
        if self.clutched:
            self.note("Fight off the raptor first")
            return True
        car = self.ride
        if car:
            if car.altitude > 0.15:
                self.note("Land on open ground first")
                return True
            if abs(car.speed) > 3.15:
                self.note("Brake before getting out", 1.22)
                return True
            sides = ((-1, 0), (1, 0), (-1, -0.65), (1, -0.65), (0, -1), (0, 1))
            water_exit = car.model == 7 or (getattr(car, "edition", -1) == 8 and car.y <= 0)
            margins = (0.69, 1.34, 1.76, 2.11) if water_exit else (0.69,)
            # Prefer a nearby dock or beach. In open water step off the
            # side of the hull and let the normal buoyancy code take over.
            exits = []
            for u, v, margin in ((u, v, m) for m in margins for u, v in sides):
                s, c = sin(car.yaw), cos(car.yaw)
                px = (
                    car.x + u * c * (car.width + margin) + v * s * (car.length + margin)
                )
                pz = (
                    car.z + u * s * (car.width + margin) - v * c * (car.length + margin)
                )
                y = nav.landing(px, pz, car.y, self.gone) if water_exit else nav.surface(px, pz)
                if water_exit and y > 3 and nav.province.bridge_at(px, pz, self.gone):
                    y = 0.0
                wet = water_exit and y <= 0 and land.ground(px, pz) < -0.27
                if wet and margin > 0.7:
                    continue
                exits.append((wet, px, pz, y))
            for wet, px, pz, y in sorted(exits, key=lambda site: site[0]):
                a, b = nav.collide(px, pz, y, 0.37, gone=self.gone, afloat=wet)
                if hypot(a - px, b - pz) > 0.03 or abs(car.y - y) > 1.3:
                    continue
                if nav.blocked(
                    self.x, car.y + 1.0, self.z, px, y + 1.0, pz, gone=self.gone
                ):
                    continue
                if any(abs(o.y - y) < 2.4 and o.outside(px, pz, 0.36) != (px, pz) for o in self.vehicles):
                    continue
                if hypot(px - self.dx, pz - self.dz) < 2.35:
                    continue
                if self.raider:
                    self.release_raider(False)
                self.stow_driver()
                self.ride = None
                self.rear = self.handbrake = False
                self.x, self.z, self.floor = px, pz, y
                self.elev = -0.13
                self.stamina = 1
                self.safety = self.t + 1.25
                if wet:
                    self.enter_water()
                if not self.swimming:
                    self.audio.play("door", gain=0.68)
                car.speed = car.steer = 0.0
                car.brake = False
                self.lastaction = self.t
                self.interact_held = True
                return True
            self.note(
                "Move into open water before exiting"
                if car.model == 7
                else "Move to clear ground before exiting"
            )
            return True
        car = self.enterable()
        if car is None:
            return False
        if car.stalled:
            self.note("Flooded engine   /   Recover and drain on land")
            return True
        if car.health <= 0:
            self.note("Engine disabled   /   Use a repair kit")
            return True
        return self.board(car)

    def board(self, car):
        if self.submerged:
            return False
        self.return_ski = None
        self.cancel_actions()
        self.low = self.running = self.rear = False
        self.vx = self.vz = self.vertical = self.crouch = self.aim_blend = self.walk = (
            self.run
        ) = 0.0
        self.shove = (0.0, 0.0)
        self.ride = car
        car.cab_view=False
        # A Fleet summon can switch straight from a dirt track to a river.
        # Do not join the two particle histories across the map.
        self.motor_dust.clear()
        if self.road_trip:
            self.road_break(8)
            self.exp.travelled = 0
            if self.exp.mode != "Convoy":
                self.next_pack = max(self.next_pack, self.t + 13)
        self.x, self.z, self.floor = car.x, car.z, car.y
        self.pan = self.facing = car.yaw
        self.elev = self.exp.plane_pitch(car) if hasattr(car, "wing") else -0.211
        self.looked = self.t - 10.0
        self.ladder = None
        self.drive_alert = self.t
        self.interacting = -1
        self.audio.play("ignition", gain=0.86)
        self.noise_event("engine")
        if not self.explore:
            self.grace = min(self.grace, self.t + 0.24)
            if self.distance < 30.0:
                self.positional("snarl", 0.91)
                self.next_sense = self.t
        return True

    def wildlife_damage(self, amount):
        if self.road_busy or self.deep_watercraft:
            return False
        if self.road_trip:
            if self.t - self.hit_car < 0.84:
                return False
            self.road_break(7)
        self.car_damage(amount)
        return True

    def car_damage(self, amount, *, marine=False, ejecting=False):
        if self.overturn or not self.ride or self.t - self.hit_car < 0.84:
            return
        self.hit_car = self.t
        car = self.ride
        flat = False
        if not self.explore:
            car.health = max(0.0, car.health - amount * car.damage * getattr(self,"vehicle_damage",1))
            car.crumple = min(1.0, (100 - car.health) * 0.0085)
            if car.model < 7 and car.health < 56 and getattr(car, "edition", -1) != 13:
                if not hasattr(car,"flats") or not car.tyre:
                    car.flats=set()
                side = -1 if car.steer <= 0 else 1
                axles = ((1,side),(-1,-side),(1,-side),(-1,side))
                wheel = next((w for w in axles if w not in car.flats),None)
                if wheel:
                    flat = car.tyre = True
                    car.flats.add(wheel)
        self.shakes.append((self.t, 2.05))
        if not marine:
            self.audio.play("metalhit", gain=0.9)
        if ejecting:
            # The overboard arc owns the exit, including a destroyed ski.
            return
        if car.health <= 0:
            if getattr(car,"diving",False) and getattr(self,"exp",None):
                self.exp.escape_sub()
                return
            if self.raider:
                self.release_raider(False)
            car.speed = 0.0
            if car.model == 8 and car.altitude > 0.15:
                # Keep control for the descent. The blocked door fallback
                # below would otherwise revive a destroyed engine in flight.
                self.note("Engine out   /   Repair or land", 2.7)
                return
            self.transport()
            if self.ride:
                car.health = 5.0
            self.note("Engine hit   /   Leave the area", 2.7)
        else:
            car.speed *= 0.69
            self.note(
                "Tyre blown  /  Use a repair kit" if flat else "Vehicle hit", 1.48
            )

    def wildlife_contact(self, dt):
        car = self.ride
        if not car or car.altitude > 2.4 or self.deep_watercraft:
            return
        speed = abs(car.speed)
        for a in self.fauna:
            if (
                a is self.raider
                or (a.kind == "mosa" and car.model == 7)
                or not a.hp
                or a.dist(car.x, car.z) > 4.65
                or abs(a.y - car.y) > 2.45
                or a.mode == "pounce"
            ):
                continue
            big = a.kind in LARGE
            r = 1.1 if big else 0.41
            if hasattr(a, "breed"):
                # Reserve space for the scaled shoulders and forward neck.
                r = min(2.2, (r + (0.52 if big else 0.38)) * a.scale[0])
            x, z = car.outside(a.x, a.z, r)
            if (x, z) == (a.x, a.z):
                continue
            if (
                speed > 3.6
                and self.t - getattr(a, "struck", -10.0) > 1.1
                and not (big and self.road_busy)
            ):
                a.struck = self.t
                if not self.explore:
                    if not big:
                        a.hurt(self, int(speed * 5.6))
                    else:
                        self.wildlife_damage(18)
                self.audio.play("metalhit", gain=0.59)
                if self.road_trip:
                    car.speed *= 0.86 if big else 0.96
                else:
                    car.speed *= 0.44 if big else 0.86
                self.shakes.append((self.t, 1.22))
            if a.hp and a.kind not in ("mosa", "ptera"):
                # Resolve a moving bumper sideways as well as forward. Otherwise
                # a passive animal can be pushed along and hit every 1.1 seconds.
                if car.model < 7 and speed > 1:
                    side, fore = car.local(x, z)
                    if fore * car.speed > 0 and abs(side) < car.width + r:
                        drift = min(car.width + r + 0.04 - abs(side), speed * dt * 0.73)
                        if side < 0:
                            drift = -drift
                        x += cos(car.yaw) * drift
                        z += sin(car.yaw) * drift
                a.x, a.z = walls.walk(self, a.kind, a.x, a.z, a.y, x, z, a.yaw)
                a.y = nav.surface(a.x, a.z)
        if (
            self.ride
            and self.state not in ("rushcar", "recoilcar")
            and self.distance < 3.76
            and abs(self.beastfloor - car.y) < 2.4
            and not walls.hits(
                self,
                "rex",
                self.dx,
                self.beastfloor + 2.2,
                self.dz,
                car.x,
                car.y + 1,
                car.z,
            )
            and self.t - self.hit_car > 0.97
            and not self.explore
        ):
            self.wildlife_damage(27)

    def lift(self, car, dt):
        """Independently arrest vertical motion when the lift switch is released."""
        lift = clamp(self.lift_control, -1.0, 1.0)
        if self.raider and lift > 0:
            lift = 0.0
        on = car.fuel > 0.0 and car.health > 0.0
        if not on:
            lift = -0.46
        car.rotor_angle = (car.rotor_angle + (32.0 if on else 17.0) * dt) % (2 * pi)
        car.climb_rate = damp(car.climb_rate, lift * 8.3, 5.7, dt)
        floor = car.landing_floor()
        # Keep a safe hover unless the pilot explicitly descends or loses power.
        over_water = floor == 0 and land.ground(car.x, car.z)<-.1
        safe = floor+.95 if over_water and lift>=0 and car.y>.12 else floor
        ceiling = 56.0
        y = clamp(car.y + car.climb_rate * dt, safe, ceiling)
        if car.clearance(self, car.x, car.z, car.yaw, y):
            car.y = y
            if y == floor or y == ceiling:
                car.climb_rate = 0.0
        else:
            car.climb_rate = 0.0
            if lift and self.t > self.bump_at + 0.9:
                self.bump_at = self.t
                self.note(
                    "Overhead blocked  /  Find open sky"
                    if lift > 0 else "Find clear ground to land", 1.1
                )
        car.altitude = max(0.0, car.y - floor)
        car.airborne = car.altitude > 0.10
        if car.altitude < 0.15:
            car.speed = 0.0
        return car.altitude > 0.32

    def wheel_tick(self, dt, steer, accelerate, boost):
        if self.ride.stalled and self.ride.model==8:
            return
        if getattr(self,"exp",None) and self.exp.drive(dt,steer,accelerate,boost):return
        car = self.ride
        air, sea = car.model == 8, car.model == 7
        can_move = not air or self.lift(car, dt)
        old = car.speed
        burn = 0.021 + (0.022 if boost else 0.016) * abs(old)
        if air:
            burn += 0.222 + 0.045 * abs(car.climb_rate)
        if sea:
            burn *= 1.34
        before = car.fuel
        car.fuel = max(0.0, before - dt * burn * getattr(self,"consumption",1)) if not car.stalled else before
        if before > 0.0 and not car.fuel:
            self.note("Empty tank  /  Add fuel from your pack", 2.4)
        elif before > 0.15 * car.fuel_capacity >= car.fuel:
            self.note("Low fuel  /  Add fuel from your pack", 2.4)
        top = car.top
        road = island.road(car.x, car.z) if not (air or sea) else 0.0
        rough = ease(road, 3.28, 5.12)
        rain = getattr(self, "mud", 0.0)
        traction = (
            1.0
            - (0.26, 0.37, 0.19, 0.47, 0.06, 0.32, 0.14, 0.0, 0.0)[car.model] * rough
        )
        if not (air or sea):
            traction *= 1.0 - (0.03 + rough * 0.11) * rain
            if car.immersion:
                traction *= waterdrive.resistance(car)
            if car.tyre:
                traction *= max(.22, .47 - .085 * (len(getattr(car,'flats',())) - 1))
        if getattr(car,"bog",0.)>1.:
            traction*=.51 if accelerate<0 else .098
        if car.health < 30:
            traction *= 0.72
        accel = car.thrust
        reverse = 7.1 if not air else 12.0
        if not car.fuel:
            # Paddle to shore or autorotate onto a clear patch if fuel runs out.
            boost = False
            if not (sea or air):
                accelerate = 0
            else:
                top = reverse = 2.35 if sea else 4.5
        if not can_move or car.stalled:
            accelerate = 0
        if car.immersion:
            reverse *= waterdrive.resistance(car)
            if car.immersion>.65:boost=False
        target = (
            top * (1.16 if boost else 1.0) * traction * accelerate
            if accelerate >= 0
            else -reverse
        )
        if boost:
            accel *= 1.24
        car.brake = bool(self.handbrake or old * accelerate < 0)
        if car.brake:
            accel = (21.0 if self.handbrake else 15.0) * (0.68 if sea else 1.0)
            target = 0.0
        elif not accelerate:
            accel = (7.0 if air else 3.9) + 0.11 * abs(old)
        elif abs(old) > abs(target):
            accel = 6.5
        car.speed += limit(target - car.speed, accel * dt)
        grip = 1.0 if air or sea else min(1.0, abs(car.speed) / 4.9)
        car.steer = damp(car.steer, steer * 0.52, 7.95, dt)
        turn = (
            (car.steer / 0.52)
            * grip
            * car.turn
            * (1.0 - 0.36 * ease(abs(old), 8.0, 20.0))
        )
        if self.handbrake and car.model < 7:
            turn *= 1.65
        if car.tyre:
            turn -= grip * (0.09 + 0.09 * cos(car.spin))
        yaw = car.yaw + dt * turn * (1 if car.speed >= 0 or air or sea else -1)
        # Delayed lateral grip exposes a rear-wheel skid on wet roads, harder on a blown tyre.
        slip = (
            (0.083 + rain * 0.12 + 0.24 * int(car.tyre) + 0.26 * int(car.brake))
            if car.model < 7
            else (car.hull.slip if sea else 0.16)
        )
        car.drift = damp(car.drift, -slip * turn * car.speed, 5.7, dt)
        if abs(car.speed) < 0.25:
            car.drift = 0.0
        x = car.x + (sin(yaw) * car.speed + cos(yaw) * car.drift) * dt
        z = car.z - (cos(yaw) * car.speed - sin(yaw) * car.drift) * dt
        if car.fits(self, x, z, yaw):
            car.x, car.z, car.yaw = x, z, yaw
        elif car.fits(self, x, z, car.yaw):
            car.x, car.z = x, z
        elif self.push_through(car, x, z, yaw):
            car.x, car.z, car.yaw = x, z, yaw
        else:
            if (air or sea) and car.fits(self, car.x, car.z, yaw):
                car.yaw = yaw
            if abs(old) > 2.0 and self.t - self.bump_at > 0.42:
                self.bump_at = self.t
                self.audio.play("metalhit", gain=min(0.92, 0.23 + 0.04 * abs(old)))
                self.shakes.append((self.t, min(3.0, 0.17 * abs(old))))
                if abs(old) > 11.0:
                    self.debris(car.x, car.y + 0.42, car.z, 0.68)
                    self.car_damage(10)
            car.speed = car.drift = 0.0
            if self.ride is None:
                return
        if air:
            car.altitude = max(0.0, car.y - car.landing_floor())
        # While immersed the buoyancy solver handles height, pitch and roll.
        if not car.immersion or nav.surface(car.x,car.z)>.01:
            car.pose(dt, clamp((car.speed - old) / dt, -16.0, 15.0), turn)
        if sea:
            swell = 0.25 + getattr(self, "storm", 0.0)
            car.y = 0.036 * swell * sin(self.t * 3.14)
            car.roll += dt * 0.08 * swell * sin(self.t * 2.62 + 0.83)
            car.pitch += dt * 0.054 * swell * sin(self.t * 3.14)
        car.spin += car.speed * dt / car.radius
        self.driven += hypot(car.x - self.x, car.z - self.z)
        self.x, self.z, self.floor = car.x, car.z, car.y
        self.facing = car.yaw
        self.stamina = min(1.0, self.stamina + dt * 0.32)
        if not car.stalled and self.t - self.motor_heard > 0.57 and (abs(car.speed) > 1.0 or air):
            self.motor_heard = self.t
            self.noise_event("engine")
        if (
            car.model < 7
            and not car.immersion
            and abs(old) > 7.0
            and (car.brake or abs(turn) > 1.14)
            and self.t - self.skid_at > 1.12
        ):
            self.skid_at = self.t
            self.audio.play("tyres", gain=0.48)
        if not air and self.t > self.spray_at and abs(car.speed) > 2.0:
            self.spray_at = self.t + 0.041
            self.motor_dust.append(
                (self.t, car.x, max(0.,car.y), car.z, car.yaw, car.speed, road > 4.0, car.brake)
            )
            self.motor_dust = self.motor_dust[-25:]
            if car.y < 0.08:
                self.splash(car.x, car.z, 1.22)

    def visit(self):
        self.parked_crush()
        for i, (a, b, h, name) in enumerate(SITES):
            old = i < len(island.SITES)
            if abs(self.x - a) < (4.5 if old else 29.0) and abs(self.z - b) < (
                4.5 if old else 22.0
            ):
                if self.destination == i:
                    self.destination = None
                if i not in self.visited:
                    self.visited.add(i)
                    self.audio.play("power", gain=0.64)
                    self.note(
                        f"{name}   /   {len(self.visited)} of {len(SITES)} visited",
                        2.56,
                    )
                break
