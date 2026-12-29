"""Contact damage, structural failure, salvage and camp defences."""

from math import sin, cos, pi, hypot
from collections import Counter
from geometry import ease
import navigation as nav, districts2 as world, island

STRENGTH = {
    "tree": 60,
    "wood": 74,
    "door": 42,
    "concrete": 214,
    "metal": 163,
    "roof": 170,
    "furniture": 28,
    "glass": 7,
    "fence": 34,
    "pole": 98,
    "bridge": 255,
}
MASS = {
    "rex": (4.85, 1.27, 107),
    "brach": (4.36, 1.48, 129),
    "spino": (4.0, 1.34, 93),
    "allo": (3.24, 0.92, 69),
    "carno": (2.22, 0.9, 64),
    "raptor": (1.17, 0.38, 8),
    "deinon": (1.29, 0.48, 10),
    "trike": (2.82, 1.01, 83),
    "anky": (2.55, 0.98, 72),
    "stego": (2.64, 1.0, 69),
    "para": (2.1, 0.74, 37),
    "dilo": (1.35, 0.46, 7),
}
CRASH = {
    "tree": "splinter",
    "wood": "splinter",
    "glass": "glass",
    "furniture": "splinter",
    "fence": "buckle",
    "metal": "buckle",
    "concrete": "stone",
    "pole": "buckle",
    "door": "splinter",
    "bridge": "collapse",
    "roof": "collapse",
}
_DYNAMIC = []
_FIXTURES = []
_CASE_TAG = -1000


def clearance(p, x, z):
    return hypot(max(0, abs(p.x - x) - p.w), max(0, abs(p.z - z) - p.d))


class Ruins:
    def start_areas(self):
        # Dynamic collision volumes live for one play session.
        nav.remove_tracked(_DYNAMIC)
        nav.remove_tracked(_FIXTURES)
        self.rubble = []
        self.scars = {}
        self.ruined = set()
        self.doors = {}
        self.contacts_at = {}
        self.last_block = 0.0
        self.failures = Counter()
        self.obstacles = {}
        self.sightcam = 0
        self.near_action = None
        self.rest_until = -1.0
        self.place_near = None
        self.next_contact = 0.0
        self.crates = [
            (
                *b.loot,
                b.y,
                [
                    0,
                    1,
                    4,
                    3,
                    5,
                    3,
                    4,
                    3,
                    1,
                    3,
                    4,
                    2,
                    2,
                    1,
                    4,
                    1,
                    3,
                    2,
                    5,
                    5,
                    2,
                    4,
                    3,
                    3,
                    1,
                    3,
                    5,
                    0,
                    3,
                    2,
                    0,
                    0,
                    1,
                    5,
                    4,
                    4,
                    2,
                    0,
                    1,
                    2,
                    2,
                    1,
                    3,
                    3,
                    5,
                    1,
                    0,
                    4,
                    4,
                    3,
                ][b.id],
            )
            for b in world.BUILDINGS
        ]
        for x, z, y, k in [
            # Keep the doorway, tunnel and bunker approaches clear.
            (277.45, 1.0, 4.0, 0),
            (34.5, 4.6, None, 1),
            (-248, 179.9, 8.0, 4),
            (256.35, -203, 4.8, 4),
        ]:
            self.crates.append((x, z, nav.surface(x, z) if y == None else y, k))
        for j, (x, z, y, name) in enumerate(island.SITES):
            self.crates.append((x - 2.35, z - 1.3, y, j % 6))
        # Match salvage.inc. The lid opens, but the case stays in the world.
        for i, (x, z, y, kind) in enumerate(self.crates):
            top = y + (1.51 if kind == 1 else 0.75)
            nav.add(
                x, z, 0.685, 0.40, 0, y, top, False, _CASE_TAG - i, tracked=_DYNAMIC
            )
        world.sync(self)

    def door_pose(self, tag):
        p = world.TAGS[tag]
        when, side = self.doors[tag]
        angle = side * ease(self.t - when, 0, 0.34) * 1.53
        return p.x - p.w + p.w * cos(angle), p.z - p.w * sin(angle), angle

    def door_panels(self, x, z):
        for tag in self.doors:
            p = world.TAGS[tag]
            if tag in self.ruined or abs(x - p.x) > 5 or abs(z - p.z) > 5:
                continue
            a, b, angle = self.door_pose(tag)
            # The renderer rotates clockwise in the ground plane.
            yield a, b, p.w, 0.055, cos(angle), -sin(angle), p.lo, p.hi, False, -1

    def room(self):
        b = world.house_at(self.x, self.z)
        return b.id if b and b.roof not in self.gone else None

    def near_crate(self):
        return min(
            (
                (hypot(x - self.x, z - self.z), i)
                for i, (x, z, h, k) in enumerate(self.crates)
                if i not in self.cache_open
                and abs(x - self.x) < 2.18
                and abs(z - self.z) < 2.18
                and abs(h - self.floor) < 1.6
                and hypot(x - self.x, z - self.z) < 2.18
                # The interaction ray ends inside its target. Other solids still block it.
                and not nav.blocked(
                    self.x,
                    self.floor + 1.0,
                    self.z,
                    x,
                    h + 0.65,
                    z,
                    gone=self.gone | {_CASE_TAG - i},
                )
            ),
            default=(0, None),
        )[1]

    def reachable_furniture(self, tag):
        p = world.TAGS[tag]
        return not nav.blocked(
            self.x,
            self.floor + 1.0,
            self.z,
            p.x,
            p.lo + 0.9,
            p.z,
            gone=self.gone | {tag},
        )

    def context(self):
        if (
            self.ride
            or self.vault
            or self.captured
            or self.pinned
            or self.climb
            or self.overturn
            or self.recovery
            or self.evacuating
        ):
            return None
        if self.watching is not None:
            return ("camera", 0, "Exit security feed")
        if self.hide is not None:
            return ("hide", self.hide, "Leave cover")
        i = self.near_crate()
        if i is not None:
            from field import KINDS

            return ("loot", i, "Open " + KINDS[self.crates[i][-1]].lower())
        nearest = 2.0
        result = None
        for tag in world.near(self.x, self.z, 2):
            p = world.TAGS[tag]
            if (
                tag in self.ruined
                or p.hi < self.floor + 0.34
                or p.lo > self.floor + 1.27
            ):
                continue
            d = clearance(p, self.x, self.z)
            if d >= nearest:
                continue
            if p.material == "door":
                result = (
                    "door",
                    tag,
                    "Close door" if tag in self.gone else "Open door",
                )
            elif p.material == "glass":
                result = ("window", tag, "Break glass and vault")
            elif (
                p.material == "furniture"
                and tag not in self.gone
                and self.reachable_furniture(tag)
            ):
                result = (
                    ("search", tag, "Search   /   H  Hide    P  Push")
                    if tag not in self.searched_furniture
                    else ("hide", tag, "Hide   /   P  Push")
                )
            else:
                continue
            nearest = d
        return result

    def interact_field(self, mode="use"):
        if self.watching is not None:
            self.watching = None
            return True
        info = self.context()
        if not info:
            return False
        what, i, _ = info
        if self.hide is not None and mode == "push":
            self.note("Leave cover before moving furniture")
            return True
        if mode in ("hide", "push"):
            if what not in ("hide", "search"):
                furniture = [
                    (clearance(world.TAGS[k], self.x, self.z), k)
                    for k in world.near(self.x, self.z, 1.8)
                    if k not in self.gone
                    and world.TAGS[k].material == "furniture"
                    and abs(world.TAGS[k].lo - self.floor) < 1.0
                    and self.reachable_furniture(k)
                ]
                if not furniture or min(furniture)[0] > 1.8:
                    return False
                i = min(furniture)[1]
            what = mode
        if what == "loot":
            self.scavenge(i, self.crates[i][-1])
            return True
        p = world.TAGS[i]
        if what == "door":
            if i in self.gone:
                if clearance(p, self.x, self.z) < 0.42 or any(
                    a.hp and clearance(p, a.x, a.z) < 0.6 for a in self.fauna
                ):
                    self.note("Step clear of the door")
                    return True
                self.gone = self.gone - {i}
                self.doors.pop(i, None)
            else:
                self.gone = self.gone | {i}
                # Swing away from the person opening it, even from inside.
                self.doors[i] = self.t, 1 if self.z >= p.z else -1
            world.sync(self)
            self.audio.play("door")
            self.wild_noise(p.x, p.z, 0.56, "door")
        if what == "search":
            self.searched_furniture.add(i)
            self.give("Scrap", 3)
            self.give("Bandage", 1)
            self.audio.play("locker")
            self.note("Scrap and bandage   /   H to hide")
        if what == "hide":
            if self.hide is not None:
                self.wild_hidden = False
                self.hide = None
                self.low = False
            else:
                self.low = True
                self.hide = i
                self.wild_hidden = True
                self.vx = self.vz = self.walk = 0.0
                self.home_pose = (self.x, self.z)
                self.note("In wardrobe" if p.hi - p.lo > 1.8 else "Under cover")
            self.audio.play("swish", gain=0.35)
        if what == "push":
            x, z = p.x + 1.9 * sin(self.pan), p.z - 1.9 * cos(self.pan)
            if abs(x - self.x) < p.w + 0.39 and abs(z - self.z) < p.d + 0.39:
                return True
            if nav.blocked(
                p.x,
                p.lo + 0.46,
                p.z,
                x,
                p.lo + 0.46,
                z,
                wide=0.38,
                gone=self.gone | {i},
            ):
                return True
            self.gone = self.gone | {i}
            self.put_barrier(p._replace(x=x, z=z))
            self.audio.play("rattle")
        if what == "window":
            self.damage(i, 200, 1, 0)
            x = p.x + (1 if self.x < p.x else -1) * 1.04
            self.vault = (self.t, self.x, self.z, x, p.z)
            self.lastroll = self.t
            self.roll = ((x - self.x) / max(1, abs(x - self.x)), 0.0)
        return True

    def put_barrier(self, p):
        key = 900000 + len(self.obstacles)
        self.obstacles[key] = p
        nav.add(p.x, p.z, p.w, p.d, 0, p.lo, p.hi, False, key, tracked=_DYNAMIC)
        return key

    def clear_brush(self):
        for i in world.near(self.x, self.z, 3):
            p = world.TAGS[i]
            if (
                i not in self.gone
                and p.material
                in ("door", "tree", "wood", "glass", "furniture", "fence")
                and (p.x - self.x) * sin(self.pan) - (p.z - self.z) * cos(self.pan) > 0
            ):
                self.damage(i, 28, sin(self.pan), -cos(self.pan))
                break

    def strike_panel(self, pt, k):
        if k == 5:
            return
        x, y, z = pt
        for i in world.near(x, z, 0.35):
            p = world.TAGS[i]
            if i not in self.gone and p.lo - 0.16 < y < p.hi + 0.17:
                self.damage(i, [0, 10, 36, 9, 46][k], sin(self.pan), -cos(self.pan))
                return

    def damage(self, i, force, dx, dz, part=None):
        if i in self.gone:
            return
        p = part or self.obstacles.get(i) or world.TAGS[i]
        mat = p.material
        b = p.building
        hard = STRENGTH.get(mat, 120)
        if mat == "tree" and p.w > 0.44:
            hard *= 2.35
        if mat == "door" and "Brace door" in self.builds.get(b, ()):
            hard *= 4
        self.scars[i] = self.scars.get(i, 0) + force
        near = hypot(self.x - p.x, self.z - p.z) < 53
        if self.scars[i] < hard:
            if near:
                self.sound_at(
                    "rattle"
                    if mat in ("glass", "metal", "door")
                    else "branch"
                    if mat == "tree"
                    else "stone",
                    p.x,
                    p.z,
                    0.58,
                )
                self.shakes.append((self.t, 1.05))
            return
        self.ruined.add(i)
        self.gone = self.gone | {i}
        self.replan = 0
        self.scars.pop(i, None)
        self.rubble.append((self.t, i, p, dx, dz))
        self.rubble = self.rubble[-150:]
        if near:
            self.sound_at(CRASH.get(mat, "stone"), p.x, p.z, 0.92)
            self.shakes.append(
                (self.t, min(4.0, 20 / max(3, hypot(self.x - p.x, self.z - p.z))))
            )
            if mat not in ("tree", "glass", "furniture"):
                self.wild_noise(p.x, p.z, 0.9, "debris")
        if mat == "pole":
            nearest = min(world.BUILDINGS, key=lambda v: hypot(p.x - v.x, p.z - v.z))
            self.dark.add(nearest.id)
            self.power[nearest.id] = 0
        if b >= 0 and mat in ("concrete", "wood", "metal"):
            self.failures[b] += 1
            if self.failures[b] >= 3:
                house = world.BUILDINGS[b]
                self.damage(house.roof, 500, dx, dz)
        if b >= 0 and mat == "roof":
            self.dark.add(b)
            self.builds.pop(b, None)
            if self.watching == b:
                self.watching = None
            if near:
                self.note(world.BUILDINGS[b].name + " collapsed")
        world.sync(self)

    def rex_charging(self):
        return (self.state == "charge" and self.locked) or (
            self.state == "rushcar" and self.rush_lock is not None
        )

    def bridge_impact(self, kind, speed, charging, height):
        return (
            charging
            and not self.explore
            and speed > 6.5
            and abs(height) <= 0.35
            and kind in MASS
            and MASS[kind][2] >= 70
        )

    def contacts_for(self, x, z, y, ang, kind, speed, *, charging=False):
        length, r, force = MASS[kind]
        vx, vz = sin(ang), cos(ang)
        # Sample chest and skull, reject contact through an intact nearer panel.
        reach = length + r + 0.3
        choices = list(world.near(x, z, reach))
        choices.extend(
            k for k, p in self.obstacles.items() if clearance(p, x, z) < reach
        )
        hit = []
        for i in choices:
            if i in self.gone:
                continue
            p = self.obstacles.get(i) or world.TAGS[i]
            if p.material == "bridge":
                # A bridge supports ordinary traffic. Only a heavy committed
                # charge on the deck is an impact, never a passing hull below.
                if clearance(p, x, z) > 0 or not self.bridge_impact(
                    kind, speed, charging, y - p.hi
                ):
                    continue
            elif (
                p.hi < y + 0.1 or p.lo > y + max(1.42, r * 2.3) or p.material == "roof"
            ):
                continue
            if force < 30 and p.material not in ("furniture", "glass"):
                continue
            if speed < 0.22 and (p.material == "tree" or force < 30):
                continue
            if (
                min(
                    clearance(p, x + vx * length * f, z + vz * length * f)
                    for f in (0.0, 0.54, 1.0)
                )
                > r + 0.19
            ):
                continue
            if (p.x - x) * vx + (p.z - z) * vz < -0.35 and p.material != "bridge":
                continue
            # Measure from the lower chest in three dimensions. The narrow
            # lintel projects beyond the door, yet it sits above this impact.
            vertical = max(0.0, p.lo - (y + r * 1.2), y + r * 0.48 - p.hi)
            hit.append((hypot(clearance(p, x, z), vertical), i))
        if not hit:
            return
        d, i = min(hit)
        if self.contacts_at.get(i, -1) > self.t:
            return
        # One charge should not land a fresh impact on each footfall.
        deck = i in world.TAGS and world.TAGS[i].material == "bridge"
        self.contacts_at[i] = self.t + (1.8 if deck else 0.64)
        self.damage(i, force * (1.26 if speed > 6.5 else 0.82), vx, vz)

    @staticmethod
    def fixture_bounds(b, name):
        # Same centres and half extents as drawSalvage.
        if name == "Generator":
            return b.x + 2.18, b.z + b.d - 1, 0.605, 0.44, 1.035
        if name == "Gun locker":
            return b.x, b.z - b.d + 0.62, 0.975, 0.425, 2.22

    def sync_fixtures(self):
        nav.remove_tracked(_FIXTURES)
        for i, kit in self.builds.items():
            b = world.BUILDINGS[i]
            for name in ("Generator", "Gun locker"):
                if name in kit:
                    x, z, w, d, h = self.fixture_bounds(b, name)
                    nav.add(x, z, w, d, 0, b.y, b.y + h, False, tracked=_FIXTURES)

    def base_action(self, name):
        from field import BASE

        i = self.room()
        if i is None or self.ride:
            return self.note("Stand inside a new district building")
        b = world.BUILDINGS[i]
        if name == "Claim":
            self.home = i
            self.builds.setdefault(i, set())
            self.note(b.name + " claimed")
            self.audio.play("power")
            return
        if i not in self.builds:
            return self.note("Claim this room first")
        current = self.builds[i]
        if name == "Lights":
            if self.power.get(i, 0) <= 0:
                return self.note("Install or refuel the generator")
            self.dark.symmetric_difference_update([i])
            self.audio.play("equip")
            return
        if name == "Refuel":
            if "Generator" not in current or self.kit["Fuel"] <= 0:
                return self.note("Need generator and fuel")
            self.kit["Fuel"] -= 1
            self.power[i] = 100
            self.dark.discard(i)
            return self.note("Generator refueled")
        if name == "Watch":
            if "Camera" not in current or i in self.dark:
                return self.note("Need power and a camera")
            self.watching = i
            self.note("Security camera   /   E to leave")
            return
        if name == "Store":
            if "Gun locker" not in current:
                return self.note("Install a gun locker")
            if i in self.lockers:
                guns, reserves = self.lockers.pop(i)
                for code, counts in guns.items():
                    code = int(code)
                    self.unlocked.add(code)
                    self.armory[code] = counts
                for key, n in reserves.items():
                    k = int(key)
                    if k in self.variants:
                        self.armory[k][1] += n
                    else:
                        self.stock[k] += n
                self.note("Retrieved weapons and ammunition")
            else:
                if not self.armed:
                    return self.note("Wait until the weapon is ready")
                for k, code in list(self.variants.items()):
                    self.armory[code] = [self.rounds[k], self.stock[k]]
                    self.rounds[k], self.stock[k] = self.take_weapon(k)
                self.variants.clear()
                guns = {k: self.take_weapon(k) for k in sorted(self.unlocked)}
                self.lockers[i] = [guns, dict(enumerate(self.stock))]
                self.stock = [0] * 6
                self.unlocked -= set(guns)
                self.note("Weapons and reserve ammunition stored")
            self.audio.play("locker")
            return
        if name in current:
            return self.note("Already installed")
        if self.kit["Scrap"] < BASE[name]:
            return self.note("Need more scrap")
        if name == "Brace door" and b.door in self.ruined:
            return self.note("This door is destroyed")
        fixture = self.fixture_bounds(b, name)
        if fixture:
            x, z, w, d, h = fixture
            if (
                self.floor < b.y + h
                and abs(self.x - x) < w + 0.3
                and abs(self.z - z) < d + 0.3
            ):
                return self.note("Step clear of the installation spot")
        if name == "Generator":
            self.power[i] = 100
            self.dark.discard(i)
        if name in ("Barricade", "Electric fence"):
            x = b.x + (-2.75 if name == "Barricade" else 2.75)
            self.put_barrier(
                world.Part(
                    x,
                    b.z + b.d + 1.26,
                    2.4,
                    0.16,
                    b.y,
                    b.y + 1.62,
                    "fence" if name != "Barricade" else "wood",
                    i,
                )
            )
        self.kit["Scrap"] -= BASE[name]
        current.add(name)
        if fixture:
            self.sync_fixtures()
        self.audio.play("wrench")
        self.note(name + " installed")

    def base_tick(self, i, kit):
        b = world.BUILDINGS[i]
        power = i not in self.dark
        if not (power or "Trap" in kit):
            return
        animals = [
            a
            for a in self.fauna
            if a.hp and abs(a.x - b.x) < 24 and abs(a.z - b.z) < 24
        ]
        if (
            power
            and "Detector" in kit
            and self.t >= self.base_alarm
            and (animals or hypot(self.dx - b.x, self.dz - b.z) < 24)
        ):
            self.base_alarm = self.t + 4
            self.sound_at("alarm", b.x, b.z)
            self.note("Motion detected   /   " + b.name)
        for a in animals:
            if "Trap" in kit and a.dist(b.x, b.z + b.d + 1.25) < 1.56:
                a.hurt(self, 146)
                kit.discard("Trap")
                self.sound_at("steel", b.x, b.z)
            if (
                power
                and "Electric fence" in kit
                and any(
                    p.material == "fence"
                    and p.building == i
                    and k not in self.gone
                    and clearance(p, a.x, a.z) < 1.42
                    for k, p in self.obstacles.items()
                )
            ):
                a.dazzled = self.t + 2
                a.hurt(self, 12)
                self.sound_at("steel", a.x, a.z, 0.3)

    def ruin_step(self, dt):
        t = self.t
        if self.hide is not None:
            if (
                self.hide in self.gone
                or self.walk > 0.15
                or self.ride
                or self.firing
                or self.aiming
                or self.dodging
                or not self.low
                or self.t - self.lastthrow < 0.6
            ):
                self.hide = None
                self.wild_hidden = False
        if self.vault:
            then, x, z, u, v = self.vault
            alpha = min(1, (t - then) / 0.61)
            self.x = x + (u - x) * alpha
            self.z = z + (v - z) * alpha
            self.floor = nav.surface(self.x, self.z) + 0.91 * sin(pi * alpha)
            if alpha >= 1:
                self.vault = None
        if t < self.next_contact:
            return
        self.next_contact = t + 0.12
        self.place_near = self.room()
        if not self.explore and t > self.grace:
            for x, z, y, kind in self.nests:
                if abs(self.x - x) + abs(self.z - z) > 8:
                    continue
                for a in self.local_herd:
                    if a.hp and a.kind == kind and a.dist(x, z) < 19 and a.sedated < t:
                        if not self.wild_hidden:
                            a.last = (self.x, self.z)
                            a.knows = t + 4.7
                        a.angry = t + 8.0
                        if t > self.bird_at:
                            self.note("Nest nearby   /   Territorial animal")
                            self.sound_at("chirp", x, z, 0.55)
                            self.bird_at = t + 9
        self.near_action = self.context()
        if (
            self.rex_sleep < t
            and self.distance < 90
            and self.state not in ("seized", "snap")
        ):
            self.contacts_for(
                self.dx,
                self.dz,
                self.beastfloor,
                self.yaw,
                "rex",
                self.speed,
                charging=self.rex_charging(),
            )
        for a in self.fauna:
            if (
                not a.hp
                or a.kind not in MASS
                or a.mode in ("clutch", "pounce", "pin")
                or a.dist(self.x, self.z) > 65
                or getattr(a, "sedated", 0) > t
            ):
                continue
            self.contacts_for(
                a.x, a.z, a.y, a.yaw, a.kind, a.speed, charging=a.mode == "charge"
            )
        for i in list(self.builds):
            if i not in self.dark:
                self.power[i] = max(0, self.power.get(i, 0) - 0.029)
                if self.power[i] <= 0:
                    self.dark.add(i)
                    if self.watching == i:
                        self.watching = None
            self.base_tick(i, self.builds[i])
        if t > self.rain_at and self.place_near != None:
            self.rain_at = t + 1.65
            self.audio.play(
                "rainroof" if self.storm > 0.4 else "drip", gain=0.68, pan=0.41 * sin(t)
            )
            if self.place_near not in self.dark:
                self.audio.play("genny", gain=0.18)
            if self.distance < 12:
                self.audio.play("rattle", gain=0.64)
        if t > self.ambience_at:
            self.ambience_at = t + 9.5
            if 28 < self.distance < 115:
                self.sound_at("snarl", self.dx, self.dz, 1.0)
            if self.distance < 20 and t > self.bird_at:
                self.bird_at = t + 28
                self.audio.play("chirp", pan=-0.72, gain=0.39)
