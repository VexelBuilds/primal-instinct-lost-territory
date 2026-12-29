"""Transient animal actors, persistent identified populations and a companion."""

from math import sin, cos, hypot, pi
import arch
import land
import marine
import navigation as nav
from fieldguide import NAMES as WILD_NAMES

SERVICES = [
    "Tranquilize nearby",
    "Extract DNA",
    "Fit tracker",
    "Recover egg",
    "Incubate",
    "Feed and train",
    "Guard / follow",
    "Ride / dismount",
    "Release companion",
]
MODES = (
    "Genesis II",
    "1000 Days",
    "Kingdom",
    "Prehistoric",
    "Predator Evolution",
    "Deep Blue",
    "Outbreak",
    "Ironman",
    "Multiplayer",
)
REGIONS = (
    ("Allosaurus", "Velociraptor", "Dilophosaurus", "Gallimimus"),
    ("Quetzalcoatlus", "Therizinosaurus", "Ceratosaurus", "Ankylosaurus"),
    ("Megalodon", "Liopleurodon", "Deinosuchus", "Titanoboa"),
    ("Utahraptor", "Allosaurus", "Ankylosaurus", "Gallimimus"),
    ("Subject 17", "Therizinosaurus", "Dilophosaurus", "Velociraptor"),
    ("Brachiosaurus", "Allosaurus", "Gallimimus", "Therizinosaurus"),
    ("Deinosuchus", "Quetzalcoatlus", "Megalodon", "Titanoboa"),
    ("Spinosaurus", "Brachiosaurus", "Ankylosaurus", "Velociraptor"),
)
APEX = {1: "Cinder", 2: "Palejaw", 4: "Nocturne", 7: "Blackfin"}
GRAZE = ("Brachiosaurus", "Ankylosaurus", "Gallimimus", "Pachycephalosaurus")
SADDLE = {
    "Utahraptor": 1.64,
    "Pachycephalosaurus": 1.85,
    "Gallimimus": 1.38,
    "Velociraptor": 1.26,
    "Ankylosaurus": 1.74,
    "Allosaurus": 2.74,
    "Dilophosaurus": 1.39,
}
NAMES = {
    **WILD_NAMES,
    "raptor": "Velociraptor",
    "brach": "Brachiosaurus",
    "dilo": "Dilophosaurus",
    "carno": "Carnotaurus",
    "trike": "Triceratops",
}


def species(a):
    return getattr(a, "marine", None) or getattr(a, "breed", NAMES.get(a.kind, a.kind))


def open_line(g, a, x, y, z):
    return not nav.blocked(a.x, a.y + 1.0, a.z, x, y + 1.0, z, gone=g.gone)


def hatch(g, name, x, z):
    from huntpack import breed, NAMES as species_list

    return breed(g, species_list.index(name), x, z)


class FieldBiology:
    def field_init(self):
        self.frontier = self.mode in MODES
        self.sampled = set()
        self.egg = ""
        self.brood = -1
        self.companion = None
        self.bond = 0
        self.guard = None
        self.mounted = False
        self.hatch_at = 0
        self.g.saddle = 0.0
        self.tracked = None
        self.wild_actors = {}
        self.records = {}
        self.wild_at = 0
        self.census_at = 0
        self.action_wild = 0
        self.growth = -1

    def field_save(self):
        if not hasattr(self, "wild_actors"):
            return {}
        a = self.companion
        pet = None
        if a and a.hp:
            pet = [
                species(a),
                a.x,
                a.z,
                a.hp,
                self.bond,
                self.g.t - self.hatch_at,
                self.guard,
            ]
        self._record()
        return dict(
            samples=sorted(self.sampled),
            egg=self.egg,
            incubation=max(0, self.brood - self.g.t) if self.brood >= 0 else -1,
            pet=pet,
            records=self.records,
            tag=getattr(self.tracked, "region_key", None),
        )

    def _record(self):
        for key, a in self.wild_actors.items():
            self.records[key] = [a.x, a.z, a.hp]

    def field_restore(self, data):
        if not data:
            return
        if not hasattr(self, "wild_actors"):
            self.field_init()
        g = self.g
        for a in (*self.wild_actors.values(), self.companion):
            if a in g.fauna:
                g.fauna.remove(a)
        self.wild_actors.clear()
        self.census_at = 0
        self.companion = self.guard = self.tracked = None
        self.mounted = False
        g.saddle = 0.0
        self.tag_key = data.get("tag")
        self.sampled = set(data.get("samples", []))
        self.records = data.get("records", {})
        self.egg = data.get("egg", "")
        delay = data.get("incubation", -1)
        self.brood = g.t + delay if delay >= 0 else -1
        if data.get("pet"):
            name, x, z, hp, bond, age, guard = data["pet"]
            a = hatch(g, name, x, z)
            self._friend(a)
            a.hp = hp
            self.bond = bond
            self.hatch_at = g.t - age
            self.guard = guard

    def _friend(self, a):
        self.companion = a
        self.guard = None
        self.bond = 0
        self.hatch_at = self.g.t
        a.bonded = True
        a.adult_scale = a.scale
        a.scale = tuple(v * 0.43 for v in a.scale)
        a.change("idle")
        self.egg = ""
        self.brood = -1

    def _growth(self):
        return min(1.0, 0.43 + 0.0039 * (self.g.t - self.hatch_at) + 0.105 * self.bond)

    def field_status(self):
        if self.mode == "Predator Evolution":
            stage = (
                "Hatchling"
                if self.count < 2
                else "Juvenile"
                if self.count < 5
                else "Adult"
                if self.count < 9
                else "Apex"
            )
            return f"{stage}   /   E   Bite   /   {self.count} of 10 kills"
        if not hasattr(self, "wild_actors"):
            return "Launch an expedition for research"
        label = f"{len(self.sampled)} DNA"
        if self.egg:
            label += (
                "   /   "
                + self.egg
                + (
                    " egg"
                    if self.brood < 0
                    else f" {max(0, int(self.brood - self.g.t))}s"
                )
            )
        if self.companion and self.companion.hp:
            a = self.companion
            state = "Saddled" if self.mounted else "Guard" if self.guard else "Follow"
            label += f"   /   {a.breed} {round(100 * self._growth())}%   Bond {self.bond}/3   {state}"
        if self.tracked:
            a = self.tracked
            label += (
                f"   /   {species(a)}  {int(a.dist(self.g.x, self.g.z))}m"
                if a.hp
                else "   /   Signal lost"
            )
        return label

    def research(self, i):
        g = self.g
        if not self.live or self.pet:
            return self.tell("Start an expedition as a survivor")
        if g.captured or g.pinned or g.overturn or g.recovery:
            return self.tell("Wait until clear")
        if i < 4:
            radius = (25, 6, 34, 9)[i]

            def valid(a):
                if not a.hp or a is self.companion or a is g.raider or a is self.boss:
                    return False
                if i in (1, 3) and a.sedated <= g.t:
                    return False
                if i == 3 and species(a) not in SADDLE:
                    return False
                return hypot(a.dist(g.x, g.z), a.y - g.floor) < radius and open_line(
                    g, a, g.x, g.floor, g.z
                )

            a = min(
                (a for a in g.local_herd if valid(a)),
                key=lambda a: a.dist(g.x, g.z),
                default=None,
            )
            if a is None:
                return self.tell(
                    (
                        "No clear target within 25 m",
                        "Stand within 6 m of a sleeping animal",
                        "No clear target within 34 m",
                        "Sedate a raptor, dilo, pachy, galli, anky or allo within 9 m",
                    )[i]
                )
            name = species(a)
            if i == 0:
                if not self.spend(2):
                    return self.tell("Need 2 scrap for a dart")
                self.sound("equip")
                a.sedated = g.t + 33
                a.change("sleep")
                if g.marine_focus is a:
                    g.marine_focus = None
                return self.tell(name + " asleep for 33 seconds")
            if i == 1:
                self.sampled.add(name)
                return self.tell(name + " DNA catalogued")
            if i == 2:
                self.tracked = a
                self.tag_key = getattr(a, "region_key", None)
                self.sensor = g.t + 15
                return self.tell(name + " tracked")
            if self.egg or self.companion:
                return self.tell("Free the nursery first")
            if name not in self.sampled:
                return self.tell("Extract DNA from this species first")
            self.egg = name
            return self.tell(name + " egg secured   /   Select Incubate")
        if i == 4:
            if self.brood >= 0:
                return self.tell(self.field_status())
            if not self.egg:
                return self.tell("Recover an egg first")
            if not self.spend(3):
                return self.tell("Need 3 scrap to power incubator")
            self.brood = g.t + 20.0
            return self.tell("Portable incubator running   /   20 seconds")
        a = self.companion
        if not a or not a.hp:
            return self.tell("Hatch a companion first")
        if i == 5:
            if a.dist(g.x, g.z) > 9:
                return self.tell("Move closer to train")
            if g.t < self.action_wild:
                return self.tell("Training cooldown   /   8 seconds")
            if g.kit.get("Food", 0) > 0:
                g.kit["Food"] -= 1
            elif not self.spend(1):
                return self.tell("Need food or 1 scrap")
            self.action_wild = g.t + 8
            a.hp = min(a.full, a.hp + 65)
            self.bond = min(3, self.bond + 1)
            return self.tell(self.field_status())
        if i == 6:
            self.mounted = False
            g.saddle = 0.0
            self.guard = None if self.guard else (g.x, g.z)
            return self.tell("Guard this site" if self.guard else "Following you")
        if i == 7:
            if self.mounted:
                self.mounted = False
                g.saddle = 0
                return self.tell("Dismounted")
            if (
                a.dist(g.x, g.z) > 7
                or g.ride
                or g.swimming
                or g.climb
                or not open_line(g, a, g.x, g.floor, g.z)
            ):
                return self.tell("Stand beside your companion on land")
            if self.bond < 3 or self._growth() < 1:
                return self.tell("Requires full growth and bond 3")
            self.mounted = True
            self.guard = None
            return self.tell("Mounted   /   WASD to ride")
        if i == 8:
            self.mounted = False
            g.saddle = 0.0
            a.bonded = False
            a.cool = g.t + 14
            self.companion = None
            self.guard = None
            return self.tell("Companion released")

    def evolve_bite(self):
        g = self.g
        if not self.pet or self.mode != "Predator Evolution":
            return False
        if g.t < self.action_at:
            return True
        self.action_at = g.t + 0.49
        self.pet.change("attack")
        self.sound("raptor")
        reach = 2.5 + min(2.2, 0.39 * self.count)
        choices = [
            a
            for a in g.local_herd
            if a.hp
            and a is not self.pet
            and a.dist(g.x, g.z) < reach
            and abs(a.y - g.floor) < 3
            and open_line(g, a, g.x, g.floor, g.z)
        ]
        if choices:
            a = min(choices, key=lambda b: b.dist(g.x, g.z))
            a.hurt(g, 55 + self.count * 23, self.pet)
            if not a.hp:
                self.count += 1
                g.hp = min(g.hp + 25, 100)
                self.tell(self.field_status())
                if self.count >= 10:
                    g.victory()
        return True

    def field_overlay(self, ui, vp, green, amber):
        if not hasattr(self, "wild_actors"):
            return
        g = self.g
        for a in (self.tracked, self.companion):
            if a and a.hp and (a is not self.companion or not self.mounted):
                height = a.y + (3.5 if a.kind in ("brach", "allo", "spino") else 1.8)
                ui.waypoint(
                    g, vp, a.x, a.z, height, green if a is self.companion else amber, ""
                )
        for a in self.wild_actors.values():
            if getattr(a, "legend", None) and a.hp and a.dist(g.x, g.z) < 36:
                ui.txt(
                    f"{a.legend}   /   {a.breed}   {int(a.hp * 100 / a.full)}%",
                    1550,
                    313,
                    16,
                    amber,
                    "b",
                    "r",
                )
                break

    def field_tick(self, dt):
        g = self.g
        t = g.t
        if self.mode == "Predator Evolution" and self.pet:
            a = self.pet
            if self.growth != self.count:
                self.growth = self.count
                size = 0.54 + 0.14 * min(self.count, 9)
                a.scale = (size,) * 3
                a.coat = (
                    (0.18 + 0.02 * self.count, 0.235, 0.133),
                    (0.64, 0.61, 0.39),
                    (0.98, 0.53, 0.052),
                )
            if self.count < 10 and t > self.action_wild:
                self.action_wild = t + 6
                if not any(
                    b.hp and b is not a and b.dist(g.x, g.z) < 22 for b in g.local_herd
                ):
                    food = hatch(
                        g, "Gallimimus", g.x + 13 * sin(g.pan), g.z - 13 * cos(g.pan)
                    )
                    food.young = True
                    food.scale = (0.71,) * 3
        if (
            self.brood >= 0
            and t >= self.brood
            and not (g.ride or g.swimming or g.climb or g.captured)
        ):
            a = hatch(g, self.egg, g.x + 2.4 * cos(g.pan), g.z + 2.4 * sin(g.pan))
            self._friend(a)
            self.tell(a.breed + " hatched   /   Feed to build trust")
        a = self.companion
        if a:
            if not a.hp or a not in g.fauna:
                self.companion = None
                self.mounted = False
                g.saddle = 0.0
                self.tell("Companion lost")
            else:
                if (
                    g.ride
                    or g.climb
                    or g.dodging
                    or g.swimming
                    or g.captured
                    or g.pinned
                    or g.recovery
                    or g.floor < -0.1
                    or g.low
                    or a.sedated > t
                    or g.hide is not None
                ):
                    self.mounted = False
                g.saddle = 0.0
                if self.mounted:
                    a.x, a.z, a.y, a.yaw = g.x, g.z, g.floor, pi - g.facing
                    a.speed = hypot(g.vx, g.vz)
                    a.phase += a.speed * dt * 1.54
                    a.change("run" if a.speed > 3 else "idle")
                    g.saddle = SADDLE[a.breed] - 0.77 + 0.034 * sin(a.phase * 2)
                elif (
                    not self.guard
                    and a.dist(g.x, g.z) > 79
                    and not g.ride
                    and not g.swimming
                ):
                    a.x, a.z = nav.collide(
                        g.x - 3.8 * sin(g.pan),
                        g.z + 3.8 * cos(g.pan),
                        g.floor,
                        0.72,
                        gone=g.gone,
                    )
                    a.y = a.ground_at(a.x, a.z)
                    a.home = a.x, a.z
                if t >= self.wild_at:
                    a.scale = tuple(v * self._growth() for v in a.adult_scale)
        if t >= self.census_at:
            self.census_at = t + 0.62
            self._region_census()
        if (self.wild_actors or self.companion or self.frontier) and t >= self.wild_at:
            self.wild_at = t + 0.52
            self._encounters()

    def _region_census(self):
        # Actor budgets are spatial. Stream a few at a time, recording survivors,
        # wounded individuals and deaths under stable region and nest identities.
        g = self.g
        region = next(
            (
                i
                for i, (x, z, _) in enumerate(arch.EXT_SITES)
                if abs(x - g.x) < 425 and abs(z - g.z) < 425
            ),
            None,
        )
        for key, a in list(self.wild_actors.items()):
            if a.dist(g.x, g.z) < 133 or a in (g.raider, g.pin_actor, g.rex_prey):
                continue
            self.records[key] = [a.x, a.z, a.hp]
            if a in g.fauna:
                g.fauna.remove(a)
            del self.wild_actors[key]
        if region is None:
            return
        ox, oz, _ = arch.EXT_SITES[region]
        names = REGIONS[region]
        created = 0
        # Groups are arranged as a family of four and two hunting pairs,
        # moving through the central valley and the outlying coasts.
        for j in range(80):
            if (
                len(self.wild_actors) >= round((12 if region in (2,6) else 21) * getattr(g,"wild_count",1.))
                or created >= 4
            ):
                break
            key = f"{region}-{j}"
            if key in self.wild_actors:
                continue
            saved = self.records.get(key)
            if saved and not saved[2]:
                continue
            n = (j // 2) % 4
            name = names[n]
            pair = j % 2
            angle = (j // 2) * 2.39 + 0.008 * g.t
            radius = (53 + 7.2 * (j // 8)) if j < 24 else (123 + 9.7 * (j // 2 - 12))
            x = ox + radius * cos(angle) + pair * 4.9
            z = oz + radius * sin(angle) + pair * 4.9
            if region in (2, 6) and j < 8:
                x = ox + 68 + pair * 55
                z = oz + 47 * sin(angle) + 13
            if saved:
                x, z = saved[:2]
            d = hypot(x - g.x, z - g.z)
            if d > 113 or d < 23 and not saved:
                continue
            if name in marine.HUNTERS:
                if not marine.water(g, x, z, 1):
                    continue
            elif name != "Quetzalcoatlus" and land.ground(x, z) < -0.74:
                continue
            a = hatch(g, name, x, z)
            a.region_key = key
            a.family = j // 2
            a.young = n in (2, 3) and pair and name in GRAZE
            if a.young:
                a.scale = tuple(v * 0.57 for v in a.scale)
                a.hp = a.full = int(a.full * 0.47)
            if j == 0 and region in APEX:
                a.legend = APEX[region]
                a.coat = (
                    (0.084, 0.068, 0.053),
                    (0.756, 0.669, 0.578),
                    (0.92, 0.39, 0.171),
                )
                a.hp = a.full = int(a.full * 1.5)
                a.pace *= 1.12
            if saved:
                a.hp = saved[2]
            if key == getattr(self, "tag_key", None):
                self.tracked = a
            self.wild_actors[key] = a
            created += 1

    def _encounters(self):
        g = self.g
        active = [
            a
            for a in self.wild_actors.values()
            if a.hp and a.sedated < g.t and a.dist(g.x, g.z) < 64
        ]
        if not active:
            return
        dead = [
            a
            for a in self.wild_actors.values()
            if not a.hp and g.t < getattr(a, "fallen", g.t) + 30
        ]
        for a in active:
            if getattr(a, "bonded", False):
                continue
            if a.breed in GRAZE:
                enemies = [
                    b for b in active if b.breed not in GRAZE and b.dist(a.x, a.z) < 16
                ]
                if enemies:
                    b = min(enemies, key=lambda b: b.dist(a.x, a.z))
                    a.flee = (b.x, b.z, g.t + 3.1)
                    for q in active:
                        if q.breed == a.breed and q.dist(a.x, a.z) < 24:
                            q.flee = a.flee
                if not a.young:
                    a.calf = next(
                        (q for q in active if q.family == a.family and q.young), None
                    )
                continue
            if a.kind == "ptera" or a is g.marine_focus:
                continue
            aquatic = a.kind == "mosa"
            a.quarry = None
            a.rival = None
            a.human=None
            if (
                a.fed > g.t
                or a.alerted > g.t
                or a.dist(g.x, g.z) < 13
                and not g.explore
            ):
                continue
            nearby = [q for q in active if q is not a and q.dist(a.x, a.z) < 27]
            food = [
                q for q in nearby if q.breed in GRAZE and (not aquatic or q.y < 0.05)
            ]
            meal = [q for q in dead if q.dist(a.x, a.z) < 14 and q.kind != "mosa"]
            if meal and not aquatic:
                corpse = min(meal, key=lambda q: q.dist(a.x, a.z))
                challengers = [
                    q
                    for q in nearby
                    if q.breed not in GRAZE
                    and q.breed != a.breed
                    and q.kind != "mosa"
                    and q.dist(corpse.x, corpse.z) < 6
                ]
                if challengers:
                    a.rival = challengers[0]
                a.quarry = corpse
            elif food:
                a.quarry = min(food, key=lambda q: q.dist(a.x, a.z) - 5 * int(q.young))
            if aquatic:
                continue
            a.human = next(
                (
                    q
                    for q in getattr(self, "folk", ())
                    if q[3] > 0
                    and a.dist(q[1], q[2]) < 18
                    and open_line(g, a, q[1], nav.surface(q[1], q[2]), q[2])
                ),
                None,
            )
            if a.breed == "Allosaurus" and a.quarry:
                for mate in nearby:
                    if mate.breed == a.breed:
                        mate.quarry = a.quarry

    def _pet_move(self, a, dt):
        g = self.g
        if self.mounted:
            return
        x, z = self.guard or (g.x, g.z)
        targets = [
            b
            for b in g.local_herd
            if b is not a
            and b is not self.pet
            and b.hp
            and b.sedated < g.t
            and b.kind
            not in ("mosa", "ptera", "anky", "trike", "brach", "stego", "para")
            and getattr(b, "breed", None) not in GRAZE
            and b.dist(x, z) < 10
        ]
        if targets and self.bond:
            b = min(targets, key=lambda b: b.dist(x, z))
            self._hunt(a, b, dt, 15 + 15 * self.bond)
            return
        d = a.dist(x, z)
        a.change("run" if d > 4 else "idle")
        a.step(g, dt, x, z, min(11, d * 1.2) if d > 3 else 0.0)

    def _hunt(self, a, b, dt, strength):
        g = self.g
        d = a.dist(b.x, b.z)
        if not b.hp and d < 3:
            a.change("feed")
            a.speed = 0
            if a.age > 3.8:
                a.fed = g.t + 20
                a.hp = min(a.full, a.hp + 25)
                a.quarry = None
            return
        if d < 3.5 and abs(a.y - b.y) < 3 and open_line(g, a, b.x, b.y, b.z):
            a.speed = 0
            a.turn(b.x, b.z, dt)
            if g.t > a.next_hit:
                a.change("contact")
                a.next_hit = g.t + 1.54
                b.hurt(g, strength, a)
                if not b.hp:
                    b.fallen = g.t
        else:
            a.change("run")
            side = (3.5 if a.uid % 2 else -3.5) if d > 8 else 0
            a.step(
                g,
                dt,
                b.x + side * cos(b.yaw),
                b.z - side * sin(b.yaw),
                min(11, a.pace * 0.66),
            )

    def wild_move(self, a, dt):
        g = self.g
        t = g.t
        if (
            not a.hp
            or a.sedated > t
            or a.dazzled > t
            or a in (g.raider, g.pin_actor, g.rex_prey)
            or a.mode in ("pounce", "pin", "clutch")
        ):
            return False
        if a is self.companion:
            a.age += dt
            a.hit += dt
            self._pet_move(a, dt)
            return True
        name = a.breed
        d = a.dist(g.x, g.z)
        b = getattr(a, "rival", None) or getattr(a, "quarry", None)
        if a.kind == "mosa":
            if (
                b
                and b.hp
                and not g.marine_focus
                and a.mode not in ("breach", "dive", "windup")
                and marine.water(g, b.x, b.z)
            ):
                a.age += dt
                a.hit += dt
                marine.swim(a, g, dt, b.x, b.z, 6.0, 2.7)
                if (
                    t > a.next_hit
                    and a.dist(b.x, b.z) < 4.0
                    and marine.channel(g, a.x, a.z, b.x, b.z)
                ):
                    b.hurt(g, 115, a)
                    a.next_hit = t + 1.8
                return True
            return False
        if a.kind == "ptera":
            # Swoop only when a surface swimmer is visible.
            if (
                name == "Quetzalcoatlus"
                and g.swimming
                and not g.submerged
                and g.can_hit()
                and d < 32
                and t > a.next_hit
            ):
                a.alerted = t + 4
            return False
        if a.mode in ("spit","charge","windup","attack","spring","hurt") and (a.mode!="hurt" or a.age<.4):
            return False
        if name == "Spinosaurus" and self._river_hunt(a, dt, d):
            return True
        if (
            name == "Dilophosaurus"
            and not g.ride
            and not g.explore
            and 6 < d < 17
            and t>g.grace and a.seen
            and g.can_hit()
            and not (g.in_smoke or g.wild_hidden)
        ):
            if a.mode == "spit":
                return False
            if t > a.next_hit and open_line(g, a, g.x, g.floor, g.z):
                a.turn(g.x, g.z, dt, 5)
                a.change("hide")
                a.speed = 0
                a.age += dt
                a.hit += dt
                if a.age > 0.65:
                    a.lock_y = (g.x, g.floor + 1.1, g.z)
                    a.change("spit")
                    a.next_hit = t + 6.8
                return True
        a.age += dt
        a.hit += dt
        if a.hp < a.full * 0.28 and t > a.angry - 8 and t < a.angry and not g.ride:
            a.change("run")
            a.step(g, dt, 2 * a.x - g.x, 2 * a.z - g.z, 5.0)
            return True
        if name in GRAZE:
            calf = getattr(a, "calf", None)
            threatened = calf and calf.hp and calf.dist(g.x, g.z) < 7
            close = d < (4.4 if not g.ride else 7.6)
            if (
                (name in ("Ankylosaurus","Pachycephalosaurus") or threatened
                    or (name=="Brachiosaurus" and a.speed>1.8 and d<2.2))
                and d < 5.2 and t>g.grace
                and g.can_hit()
                and not g.explore
                and open_line(g, a, g.x, g.floor, g.z)
            ):
                if t > a.next_hit:
                    a.change("swat" if name=="Ankylosaurus" else "contact")
                    a.next_hit = t + 4
                    if g.ride:
                        if g.wildlife_damage(21) and g.ride:
                            g.ride.speed *= 0.71
                            g.ride.roll += 0.26
                    else:
                        g.wound(18, a, 2.0)
                if name=="Ankylosaurus":
                    a.turn(2 * a.x - g.x, 2 * a.z - g.z, dt)
                else:
                    a.turn(g.x,g.z,dt)
                return True
            if close and not g.wild_hidden and t>getattr(a,"check_graze",0):
                a.check_graze=t+.43
                if open_line(g,a,g.x,g.floor,g.z):
                    a.flee=(g.x,g.z,t+2.4)
                    if t>a.next_call:
                        a.next_call=t+8
                        g.sound_at("trike" if name=="Pachycephalosaurus" else a.kind,a.x,a.z,.4)
            flee = getattr(a, "flee", None)
            if flee and t < flee[2] or d < 7 and name == "Gallimimus":
                x, z = flee[:2] if flee and t < flee[2] else (g.x, g.z)
                a.change("run")
                a.step(g, dt, 2 * a.x - x, 2 * a.z - z, min(9.0, a.pace * 0.62))
                if name == "Brachiosaurus" and t > a.bash:
                    a.bash = t + 1.2
                    self.break_contact(a.x, a.z, 2.3, 5.0)
                return True
            season = (t + a.uid * 11) % 61
            if season < 9 and d > 12 and name != "Gallimimus":
                a.change("slumber")
                a.speed = 0
            elif season < 19:
                a.change("drink" if land.ground(a.x, a.z) < 0.1 else "feed")
                a.speed = 0
            else:
                u = t * 0.085 + 0.94 * getattr(a, "family", a.uid)
                a.change("idle")
                a.step(g, dt, a.home[0] + 17 * sin(u), a.home[1] + 12 * cos(u), 1.78)
            return True
        if b and b in g.fauna and d > 10 and not g.active and not (a.seen or a.angry>t):
            self._hunt(a, b, dt, 56 if a.kind != "raptor" else 23)
            return True
        human = getattr(a, "human", None)
        if human and human[3] > 0 and d > 9 and not g.active and not (a.seen or a.angry>t):
            a.change("run")
            a.step(g, dt, human[1], human[2], 7)
            return True
        a.age -= dt
        a.hit -= dt
        return False

    def _river_hunt(self, a, dt, d):
        g = self.g
        c = g.ride
        t = g.t
        if (
            not (g.swimming or (c and c.model == 7))
            or g.explore
            or d > 32
            or t < g.grace
        ):
            return False
        if a.y > 0 and d > 16:
            return False
        # Stay on the same floor grid on land. Underwater, swim down at
        # finite speed and keep the snout at the height of the prey.
        a.hit += dt
        a.age += dt
        at = a.y
        if d > 3.35:
            a.change("run")
            a.step(g, dt, g.x, g.z, 6.1)
        else:
            a.speed = 0
            a.turn(g.x, g.z, dt)
        bed = land.ground(a.x, a.z)
        target = marine.target_plane(g)
        if bed < -1:
            plane = target if target is not None else 0.22
            a.y = max(bed, at + max(-dt * 2.45, min(dt * 2.45, plane - 2.68 - at)))
        if (
            d < 4.9
            and t > a.next_hit
            and t > g.sea_ready
            and not g.marine_focus
            and g.can_hit()
            and abs(a.y + 2.9 - (target if target is not None else 0.1)) < 1.6
            and not nav.blocked(
                a.x,
                a.y + 2.9,
                a.z,
                g.x,
                g.floor + (0.0 if c else 1.1),
                g.z,
                gone=g.gone,
            )
        ):
            a.next_hit = t + 7
            a.change("contact")
            if c:
                g.marine_strike(a, 20)
            else:
                g.wound(17, a, 1.0)
            g.sea_ready = t + 6.0
            g.sound_at("jawsnap", a.x, a.z, 0.84)
        return True
