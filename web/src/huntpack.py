"""Ecology, pursuit and field equipment for the browser campaign."""

from math import atan2, cos, hypot, sin

import awareness
import arch
import marine
from research import FieldBiology
import navigation as nav
import wallguard
from driving import Car
from predator import damp
from fieldguide import EXTRA_RESIDENTS

# Each new population shares a compatible skeleton and animation library.
BREEDS = {
    "Giganotosaurus": ("allo", 1.55, (0.305, 0.233, 0.163), 730, 19),
    "Utahraptor": ("raptor", 1.31, (0.23, 0.17, 0.134), 185, 21),
    "Therizinosaurus": ("allo", 1.13, (0.236, 0.322, 0.171), 480, 11),
    "Baryonyx": ("spino", 0.82, (0.175, 0.279, 0.234), 320, 14),
    "Pachycephalosaurus": ("deinon", 1.35, (0.4, 0.285, 0.14), 240, 17),
    "Carcharodontosaurus": ("allo", 1.39, (0.36, 0.15, 0.112), 640, 18),
    "Gallimimus": ("raptor", 1.16, (0.565, 0.348, 0.145), 93, 22),
    "Ceratosaurus": ("carno", 0.93, (0.31, 0.207, 0.186), 380, 16),
    "Quetzalcoatlus": ("ptera", 1.68, (0.191, 0.226, 0.231), 310, 29),
    "Sarcosuchus": ("mosa", 0.82, (0.157, 0.206, 0.124), 460, 18),
    "Subject 17": ("carno", 1.42, (0.175, 0.18, 0.152), 950, 20),
}
# Retain all original release-menu indices, including Sarcosuchus (9).
for name, profile in marine.SPECIES.items():
    BREEDS[name] = ("mosa", profile.scale[0], profile.coat[0], profile.hp, profile.rush)
BREEDS["Velociraptor"] = ("raptor", 1, (0.31, 0.23, 0.145), 105, 19)
BREEDS.update({
    "Spinosaurus": ("spino",1.04,(.325,.235,.144),652,14),
    "Allosaurus": ("allo",1.,(.31,.162,.104),361,18),
    "Dilophosaurus": ("dilo",1.,(.145,.331,.253),129,16),
    "Ankylosaurus": ("anky",1.,(.28,.316,.221),570,10),
    "Brachiosaurus": ("brach",1.,(.313,.309,.208),1215,11),
})
for name, profile in marine.EXPANDED.items():
    BREEDS[name] = ("mosa", profile.scale[0], profile.coat[0], profile.hp, profile.rush)
REGIONAL = (
    (7, 4, 5),
    (0, 5, 7),
    (6, 1, 4),
    (7, 1, 2),
    (8, 6, 1),
    (0, 1, 5),
    (3, 9, 1),
    (8, 9, 3),
    (2, 4, 7),
    (1, 6, 2),
    (5, 1, 7),
    (0, 4, 6),
)
NAMES = list(BREEDS)
WATER_TYPES = tuple(NAMES.index(k) for k in marine.HUNTERS)
VELO = NAMES.index("Velociraptor")
ROAD_TYPES = (VELO, 7, 1, 0, VELO, 4, 1, 5)
LOCAL_LIMIT = 25
LEVELS = ["Peaceful", "Easy", "Medium", "Hard", "Nightmare"]
MODS = [
    "Cage",
    "Armour",
    "Tyres",
    "Suspension",
    "Turbo",
    "Fuel tank",
    "Floodlights",
    "Scanner",
    "Roof gun",
]
VEHICLES = [
    "Bush plane",
    "Seaplane",
    "Cargo plane",
    "Gunship",
    "Rescue helicopter",
    "Troop carrier",
    "Armoured carrier",
    "Dirt bike",
    "Amphibian",
    "Jet ski",
    "Airboat",
    "Excavator",
    "Rail convoy",
    "Siege tank",
    "Dune buggy",
    "Research sub",
    "Fishing trawler",
    "Expedition RV",
    "Scuba + scooter",
]
MODELS = [8, 8, 8, 8, 8, 2, 6, 3, 4, 9, 10, 2, 2, 6, 1, 7, 7, 2]


def breed(g, n, x, z):
    name = NAMES[n]
    kind, f, c, hp, pace = BREEDS[name]
    a = g.add_animal(kind, x, z, atan2(g.x - x, g.z - z))
    a.breed = name
    a.scale = (f, f, f)
    a.hp = a.full = hp
    a.pace = pace
    a.coat = (
        c,
        tuple(min(0.82, 0.2 + v * 1.5) for v in c),
        (0.93, 0.44, 0.081) if n != 10 else (0.97, 0.098, 0.027),
    )
    a.recover = 0
    a.next_hit = g.t + 1.2
    a.alerted = 0.0
    if kind == "mosa":
        marine.equip(a, name)
    return a


def mkcar(g, n, x, z, heading=0):
    car = Car(MODELS[n], x, z, heading)
    car.name = VEHICLES[n]
    car.edition = n
    car.mods = set()
    car.kitparts = []
    if n <= 2:
        car.wing = n
        car.y = nav.surface(x, z) + 0.08
        car.gear = True
        car.throttle = 0.0
        car.vspeed = 0.0
        car.top = [51, 46, 66][n]
        car.health = 100
        car.width = 1.32
        car.length = 3.2
    elif n == 11:
        car.kitparts = [
            (0, 2.86, -2, 0.19, 0.22, 2.4, 3),
            (0, 1.89, -4.15, 0.18, 1.11, 0.31, 3),
            (0, 0.61, -4.14, 1, 0.42, 0.6, 1),
        ]
        car.top = 10
    elif n == 12:
        import railway
        railway.configure(car)
    elif n == 3:
        car.mods.add("Roof gun")
    elif n in (5, 6):
        car.damage *= 0.56
    elif n == 7:
        car.thrust *= 1.6
        car.top *= 1.24
    if n == 8:
        car.kitparts = [(j * 1.04, 0.23, 0, 0.21, 0.25, 2.14, 8) for j in (-1, 1)]
    if n == 4:
        car.kitparts = [
            (0, 1.25, -2.07, 0.21, 0.21, 0.068, 7),
            (0, 1.25, -2.1, 0.06, 0.18, 0.061, 4),
        ]
    if n>=13:
        from expedition_fleet import configure
        configure(car,n)
    g.vehicles.append(car)
    return car


class Hunt(FieldBiology):
    def sound(self, name):
        self.g.audio.play(name, gain=0.68)

    def population(self):
        # Virtual herds migrate in the background, becoming fully rigged actors locally.
        self.herds.clear()
        self.field_init()
        # Append new groups in passes to keep existing migration phases stable.
        for indices in (range(21), range(21, 26), range(26, 32)):
            for i, (x, z, _) in enumerate(arch.SITES[:len(REGIONAL)]):
                for j in indices:
                    species = REGIONAL[i][j % 3]
                    if j in (23, 24, 25, 30):
                        species = 6
                    elif j == 29:
                        species = 2
                    if i in (6, 7, 8) and 26 <= j < 30:
                        species = WATER_TYPES[j - 26]
                    self.herds.append(
                        [
                            i,
                            j,
                            species,
                            x + 51 * sin(j * 5.6),
                            z + 53 * cos(j * 4.8),
                            None,
                        ]
                    )
        self.phase = 0

    def migrate(self):
        g = self.g
        if not self.live:
            return
        for group in self.herds[self.phase :: 7]:
            region, idx, n, x, z, a = group
            if a is not None:
                if (
                    not a.hp
                    or a.dist(g.x, g.z) < 165
                    or a is g.raider
                    or a is g.pin_actor
                    or a is g.rex_prey
                ):
                    continue
                if a in g.fauna:
                    g.fauna.remove(a)
                group[3:] = [a.x, a.z, None]
                continue
            ox, oz, _ = arch.SITES[region]
            # Keep new groups within the original migration belt. Expanding the
            # radius for every new index would put them outside most players' view.
            lane = idx if idx < 21 else (2 + 4 * (idx - 21)) % 20
            x = ox + (63 + lane * 3) * cos(idx * 5.4 + g.t * 0.021)
            z = oz + (42 + lane * 2) * sin(idx * 3.73 + g.t * 0.013)
            if n in WATER_TYPES:
                if abs(ox - g.x) > 225 or abs(oz - g.z) > 165:
                    continue
                # Use the actual channel curves, on both sides of the Delta.
                side = idx % 2
                z = oz + 44 * sin(idx * 2.19 + g.t * 0.022)
                x = ox + float(arch.channels(z - 870)[side])
                if not marine.water(g, x, z, 1):
                    continue
            group[3:5] = [x, z]
            d = hypot(x - g.x, z - g.z)
            if (
                38 < d < 113
                and len(
                    [
                        b
                        for b in g.fauna
                        if getattr(b, "breed", None) and b.hp and b.dist(g.x, g.z) < 116
                    ]
                )
                < round(LOCAL_LIMIT*getattr(g,"wild_count",1.0))
            ):
                group[5] = breed(g, n, x, z)
        self.phase = (self.phase + 1) % 7

    def ambush(self, n=None):
        g = self.g
        c = g.ride
        yaw = c.yaw if c else g.pan
        road_pack = n is None and g.road_trip
        if n is None:
            n = (
                8
                if c and c.model == 8
                else WATER_TYPES[self.attacks % len(WATER_TYPES)]
                if g.swimming or (c and c.model == 7)
                else ROAD_TYPES[self.attacks % len(ROAD_TYPES)]
                if road_pack
                else (1, 7, 0, 1, 4, 5)[self.attacks % 6]
            )
        self.attacks += 1
        rank = g.challenge_rank
        if n in (1, VELO):
            # Road encounters and alternate waves use a smaller pack.
            if road_pack and c.health < 40:
                count = 1
            elif road_pack or self.attacks % 2 == 0:
                count = (2, 2, 2, 3, 5, 8)[rank]
            else:
                count = (2, 2, 3, 5, 8, 13)[rank]
        else:
            count = 3 + rank if n == 6 else 1
        v = abs(c.speed) if c else 0
        for j in range(count):
            lead = min(52.0, 27 + v * 0.8) + 3 * j
            if road_pack:
                lead += 12
            elif n in WATER_TYPES and g.swimming:
                lead = 21
            side = (1 if j % 2 else -1) * (5 + 2 * j)
            x, z = nav.bounds(
                g.x + lead * sin(yaw) + side * cos(yaw),
                g.z - lead * cos(yaw) + side * sin(yaw),
            )
            if n in WATER_TYPES:
                spot = marine.pool(g, x, z)
                if not spot:
                    self.tell("Move closer to deep water", 3)
                    return
                x, z = spot
            a = breed(g, n, x, z)
            a.alerted = g.t + 20
            if not g.explore and n not in WATER_TYPES:
                a.last=(g.x,g.z)
                a.knows=g.t+min(18, awareness.persistence(g))
            if n == 8:
                a.y = g.floor + 9.0
        if n in WATER_TYPES:
            self.tell(f"{NAMES[n]}   /   In the water", 3)
        else:
            self.tell(f"{NAMES[n]}   /   {count} ahead", 3)
            self.sound("raptor" if n in (1, VELO) else "rushcall")
        # Retain the old headroom for random encounters beyond the larger
        # resident herd and nearby migrants.
        if len(g.fauna) > 225 + EXTRA_RESIDENTS + (LOCAL_LIMIT - 16):
            protected = [v[5] for v in self.herds if v[5]]
            for a in list(g.fauna):
                if (
                    hasattr(a, "breed")
                    and a is not self.boss
                    and a is not self.pet
                    and not getattr(a, 'bonded', False)
                    and not hasattr(a,'region_key')
                    and a not in protected
                    and a.dist(g.x, g.z) > 145
                    and a not in (g.raider, g.pin_actor, g.rex_prey)
                ):
                    g.fauna.remove(a)

    def pressure(self):
        g = self.g
        c = g.ride
        t = g.t
        if not self.level or g.explore or g.result:
            return
        budget = self.threat
        if g.swimming or (c and c.model == 7):
            if (
                g.water_since is not None
                and t > max(g.water_since + 9, self.next_water, g.grace)
                and not g.marine_focus
                and not g.active
                and not g.in_smoke
            ):
                self.next_water = t + 4
                if not any(
                    a.kind == "mosa" and a.hp and a.dist(g.x, g.z) < 48
                    for a in g.local_herd
                ):
                    self.next_water = t + 14 + 16 / budget**.4
                    self.ambush()
            return
        if c and not g.overturn:
            self.travelled += abs(c.speed) * 0.26
            if (
                not g.road_busy
                and g.distance < (55 if g.road_trip else 86)
                and c.altitude < 2
                and not g.in_smoke
                and not g.active
                and g.state in ("listen", "patrol", "search", "track")
            ):
                lead = min(30, c.speed * 1.38)
                g.last_heard = g.clue = nav.bounds(
                    g.x + sin(c.yaw) * lead, g.z - cos(c.yaw) * lead
                )
                g.heard_at = t
                g.next("track")
            if g.road_trip:
                # Distance alone used to trigger packs on fast roads. Allow
                # a full escape between attacks, including after a miss.
                if (
                    t > g.next_pack
                    and not g.road_busy
                    and abs(c.speed) > 3
                    and self.travelled > 145
                    and not (g.active or g.in_smoke)
                    and not any(
                        a.hp
                        and a.kind in ("raptor", "carno", "allo", "deinon", "spino")
                        and getattr(a, "breed", None) != "Gallimimus"
                        and a.dist(g.x, g.z) < 24
                        for a in g.local_herd
                    )
                ):
                    self.travelled = 0
                    delay = 12 + 16 / budget**.40
                    g.next_pack = t + delay + (8 if c.health < 40 else 0)
                    self.nextraid = t + 15
                    self.ambush()
            elif (
                (self.travelled > 115 or (t > self.nextraid + 9 and abs(c.speed) > 3))
                and t > self.nextraid
                and not g.raider
                and not g.active
            ):
                self.travelled = 0
                self.nextraid = t + max(
                    8, 24 - g.challenge_rank * 4 - g.night * 3
                )
                self.ambush()
        elif not c and self.live and t > self.nextraid + 23 and not g.captured:
            # Count nearby hostiles rather than spawning waves on top of a
            # natural encounter. A bad injury buys time to break contact.
            active=sum(1 for a in g.local_herd if a.hp and a.kind in
                ("raptor","deinon","allo","spino","dilo","carno")
                and a.dist(g.x,g.z)<22 and a.sedated<t and not getattr(a,"bonded",False)
                and getattr(a,"breed","")!="Gallimimus")
            self.nextraid=t+3+31/budget**.54+(12 if g.hp<34 else 0)
            if (g.hide is None and not self.pet and not (g.active or g.in_smoke)
                    and t>g.grace and active < budget and not g.pinned):
                self.ambush((1, 7, 4, 5)[self.attacks % 4])
        if t < self.noise_until:
            for a in g.local_herd:
                if getattr(a, "breed", None):
                    a.alerted = t + 12

    def air_pass(self, a, dt, x, z, retreat=False):
        """Dive to striking distance, then turn away from the rotor or wing."""
        g = self.g
        d = a.dist(g.x, g.z)
        retreat = retreat or g.t < getattr(a, "peel_until", 0)
        if retreat:
            # Diverge to the side before climbing out for the next attack.
            x, z = a.x + sin(a.exit_yaw), a.z + cos(a.exit_yaw)
        a.change("glide")
        old = a.yaw
        a.turn(x, z, dt, 4.5 if retreat else 3.0)
        a.bank = damp(a.bank, max(-0.66, min(0.66, (old - a.yaw) * 6)), 6, dt)
        a.speed = a.pace
        a.phase += dt * 6
        nx = a.x + dt * a.speed * sin(a.yaw)
        nz = a.z + dt * a.speed * cos(a.yaw)
        # Hold the body outside the fuselage while the beak makes contact.
        gap = hypot(nx - g.x, nz - g.z)
        if gap < 4.1:
            bearing = atan2(nx - g.x, nz - g.z)
            nx = g.x + 4.1 * sin(bearing)
            nz = g.z + 4.1 * cos(bearing)
        nx, nz = nav.bounds(nx, nz)
        target = max(
            nav.surface(nx, nz) + 1.2,
            g.floor + (10 if retreat else 1.52 + min(12, d * 0.22)),
        )
        vy = max(-10, min(10, (target - a.y) * 9))
        a.pitch = damp(a.pitch, -0.66 * atan2(vy, a.speed), 6, dt)
        a.x, a.y, a.z, hit = wallguard.flight(
            g, a.kind, a.x, a.y, a.z, nx, a.y + dt * vy, nz
        )
        if hit:
            a.y += dt * 5

    def pursue(self, a, dt):
        g = self.g
        c = g.ride
        t = g.t
        if a is self.pet:
            return True
        if self.live and (getattr(a, "bonded", False) or hasattr(a,"region_key")
                          or self.frontier or getattr(a,"breed",None) in
                          ("Pachycephalosaurus","Brachiosaurus","Ankylosaurus","Gallimimus")):
            if self.wild_move(a,dt):
                return True
        if a.kind == "mosa" or a is g.raider or a is g.pin_actor:
            return False
        if (
            not hasattr(a, "breed")
            or a.mode in ("dead", "pin", "pounce", "clutch")
            or a is g.rex_prey
            or not a.hp
            or a.sedated > t
            or a.dazzled > t
        ):
            return False
        name = a.breed
        d = a.dist(g.x, g.z)
        if name == "Gallimimus":
            a.age += dt
            if d < 25:
                a.step(g, dt, a.x + (a.x - g.x), a.z + (a.z - g.z), 17)
            else:
                a.step(g, dt, *a.home, 3)
            return True
        if g.explore or not self.level or t < g.grace:
            return False
        if d > 53 and not c and name != "Subject 17":
            return False
        if a.mode in ("spring","spit","charge","attack","windup"):
            return False
        if not c and a.kind!="ptera":
            # Native states already have measured wind-ups, pathfinding, pin,
            # dodge and jaw clearance. Never replace them by a radius hit.
            if name=="Subject 17" and not g.wild_hidden and not g.in_smoke and t>a.knows:
                a.last=g.x,g.z
                a.knows=t+4
            return False
        if g.active and name != "Subject 17" and awareness.fooled(a,g):
            if a.kind != "ptera":
                a.age+=dt
                a.hit+=dt
                a.change("stalk")
                a.step(g, dt, *g.flare, 7.8 if a.dist(*g.flare)>2.5 else 0)
                return True
            return False
        # Let nearby animals peel off instead of every migrated herd
        # intercepting the same vehicle from across the district.
        if (
            g.road_trip
            and a.kind != "ptera"
            and name != "Subject 17"
            and a.recover <= t
            and (g.road_busy or d > (75 if a.alerted > t else 33))
        ):
            a.age += dt
            if d < 16:
                a.change("run")
                a.step(g, dt, 2 * a.x - g.x, 2 * a.z - g.z, 6)
            else:
                a.change("walk")
                a.step(g, dt, *a.home, 2.2 if a.dist(*a.home) > 2 else 0)
            return True
        if a.hp < 0.23 * a.full and a.recover <= 0:
            a.recover = t + 6
        if a.recover > t:
            if a.kind == "ptera":
                a.age += dt
                a.exit_yaw = atan2(a.x - g.x, a.z - g.z)
                self.air_pass(a, dt, g.x, g.z, retreat=True)
            else:
                a.step(g, dt, 2 * a.x - g.x, 2 * a.z - g.z, 8)
            a.hp = min(a.full, a.hp + dt * 0.036 * a.full)
            return True
        if a.recover and t > a.recover:
            a.recover = 0
        if c and a.kind!="ptera" and t>=a.think:
            a.think=t+(.12 if d<20 else .25)
            a.sense(g)
        if name == "Therizinosaurus" and a.dist(*a.home) < 23 and d > 19:
            return False
        if name == "Carcharodontosaurus" and g.hp < 96:
            a.alerted = t + 17
        if self.mode == "Predator" or (
            not c and d > 17 and t > a.alerted and name != "Subject 17"
        ):
            return False
        if not c and not self.live:
            return False
        if g.in_smoke or (g.hide is not None and name != "Subject 17"):
            return False
        if c and c.altitude > 3 and name != "Quetzalcoatlus":
            return False
        a.age += dt
        a.hit += dt
        lead = min(1.71, d / max(10, a.pace)) if c else 0
        x, z = g.x, g.z
        if c and a.kind!="ptera" and not a.seen:
            if a.knows<t:
                a.age-=dt
                a.hit-=dt
                return False
            x,z=a.last
        elif c:
            side=0.
            if d > 5 and a.kind=="raptor":
                rank=awareness.tier(g)
                if a.role in (-1,0):
                    side=-1.56
                elif a.role==1:
                    side=2.36
                    lead*=.68
                elif a.role==2:
                    lead*=1.+.09*rank
                    side=-.97
                else:
                    side=(-3.65 if a.role%2 else 3.65)
                    lead*=1.32
            x += sin(c.yaw) * c.speed * lead + cos(c.yaw) * side
            z += -cos(c.yaw) * c.speed * lead + sin(c.yaw) * side
        if c and a.kind!="ptera" and awareness.hesitate(a,g,dt):
            return True
        aircraft = a.kind == "ptera" and c and c.model == 8
        if aircraft:
            self.air_pass(a, dt, x, z)
            d = a.dist(g.x, g.z)
        elif a.kind == "ptera":
            a.turn(x, z, dt, 3.0)
            a.phase += dt * 6
            a.speed = a.pace
            step = min(a.pace * dt, hypot(x - a.x, z - a.z))
            u, w = a.x + step * sin(a.yaw), a.z + step * cos(a.yaw)
            a.y += max(-10 * dt, min(10 * dt, g.floor + 1.52 + min(12, d * 0.22) - a.y))
            a.y = max(a.y, nav.surface(u, w) + 1.2)
            a.x, a.z = u, w
        else:
            if d > 3.3:
                a.change("run")
            a.step(
                g,
                dt,
                x,
                z,
                (
                    a.pace * (0.86 if g.road_trip and name != "Subject 17" else 1)
                    if c
                    else min(9.75, a.pace * 0.51)
                )
                * (0.94 + 0.045 * g.challenge_rank)
                if d > 1.9
                else 0,
            )
        if (
            d < (4.6 if c else 2.75)
            and abs(a.y - g.floor) < 3
            and t > a.next_hit
            and not g.road_busy
            and not g.overturn
            and (a.kind=="ptera" or a.seen)
        ):
            if nav.blocked(a.x, a.y + 1, a.z, g.x, g.floor + 1, g.z, gone=g.gone):
                return True
            a.next_hit = t + 2.6
            # Damage is applied below. Keep this animation out of the normal
            # hunter strike state, which requires a locked victim and leap.
            a.change("contact")
            if aircraft:
                a.peel_until = t + 1.13
                side = 1.12 if a.uid % 2 else -1.12
                a.exit_yaw = atan2(a.x - g.x, a.z - g.z) + side
            if c:
                if c.model == 8 and t < getattr(self, "air_hit", 0):
                    return True
                if c.model == 8:
                    self.air_hit = t + 3.2
                if not g.wildlife_damage(
                    17 if a.kind == "raptor" else 35
                ):
                    return True
                if name in ("Giganotosaurus", "Pachycephalosaurus", "Subject 17"):
                    c.speed *= 0.79 if g.road_trip else 0.31
                    c.roll += 0.32
                    g.shakes.append((t, 3.4))
                if (
                    name in ("Utahraptor", "Velociraptor")
                    and g.ride is c
                    and c.health > 0
                    and c.model < 7
                    and t >= g.claw_ready
                    and c.local(a.x, a.z)[0] < -0.65
                    and not g.raider
                    and "Cage" not in getattr(c, "mods", ())
                ):
                    a.pull = a.strike = a.speed = 0
                    a.target = None
                    g.raider = a
                    a.change("windup")
                    a.launch_yaw = c.yaw
            elif t >= g.safety and not g.dodging and not g.captured:
                g.wound(19, a, 1)
        return True

    def maintain(self, dt):
        g = self.g
        if self.live:
            self.field_tick(dt)
        c = g.ride
        if not c:
            return
        if not hasattr(c, "mods"):
            c.mods = set()
            c.kitparts = []
        if "Cage" in c.mods and g.clutched:
            g.release_raider(True)
        if "Tyres" in c.mods:
            c.tyre = False
        if c.health < 67:
            c.fuel = max(0, c.fuel - dt * (0.25 if c.health > 34 else 1.65))
        if c.health < 44:
            c.lights = False
            c.steer += 0.015 * sin(g.t * 9)
        if c.health < 18 and not g.explore:
            c.health = max(0, c.health - dt * 2)
        if c.health <= 0 and not hasattr(c, "wing"):
            c.speed *= max(0, 1 - dt * 3)
        if g.t < self.engine_off:
            c.speed *= max(0, 1 - dt * 3.2)
        heat = getattr(c, "heat", 0.0)
        c.heat = max(
            0,
            min(
                1.1,
                heat
                + dt
                * (0.09 if abs(c.speed) > 0.88 * c.top and c.health < 76 else -0.08),
            ),
        )
        if c.heat >= 1:
            c.speed *= 0.97

    def mod(self, i):
        g = self.g
        c = g.ride
        name = MODS[i]
        if not c or abs(c.speed) > 1 or c.altitude > 0.1:
            return "Stop a vehicle to install parts"
        if not hasattr(c, "mods"):
            c.mods = set()
            c.kitparts = []
        if name in c.mods:
            return "Already fitted"
        if not self.spend(3):
            return "Need 3 scrap"
        c.mods.add(name)
        if i == 0:
            for s in (-1, 1):
                c.kitparts.extend(
                    [
                        (s * 0.94, 1.36, z, 0.041, 0.57, 0.044, 1)
                        for z in (-0.67, 0.04, 0.69)
                    ]
                )
        if i == 1:
            c.damage *= 0.59
            c.top *= 0.88
            c.kitparts.extend([(j, 1, 0, 0.09, 0.22, 1.65, 9) for j in (-1, 1)])
        if i == 2:
            c.tyre = False
        if i == 3:
            c.turn *= 1.22
        if i == 4:
            c.top *= 1.29
            c.thrust *= 1.4
        if i == 5:
            c.fuel = c.fuel_capacity
        if i == 6:
            c.lights = True
            c.kitparts.extend(
                [(j * 0.36, 2.26, 0, 0.15, 0.105, 0.12, 5) for j in (-1, 0, 1)]
            )
        if i == 8:
            c.kitparts.extend(
                [
                    (0, 2.24, 0.3, 0.21, 0.31, 0.24, 1),
                    (0, 2.53, -0.44, 0.058, 0.051, 0.76, 8),
                ]
            )
        return name + " installed"
