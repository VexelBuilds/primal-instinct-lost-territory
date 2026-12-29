"""Lost Territory field kit, shelter economy, time, encounters and expeditions."""

from math import hypot, cos, sin, pi
from collections import Counter
import navigation as nav, island
import marine
from geometry import ease
from combat import CAP, WEAPON, resupply
from ruins import Ruins
from fieldguide import EXTRA_RESIDENTS

MODES = {
    "frontier": ("Fort Sentinel", "Explore the armory and the outer island."),
    "survival": ("Island survival", "Find shelter, food, water and equipment."),
    "night": ("Night hunt", "Stay alive until sunrise at 06:00."),
    "extract": ("Extraction", "Retrieve three cases, then reach the airfield."),
    "defend": ("Last stand", "Defend the fort against five waves."),
    "hard": ("Hardcore", "One life. Scarce ammunition. No checkpoints."),
    "sandbox": ("Sandbox", "Build, spawn animals and summon any vehicle."),
    "roam": ("Free roam", "Travel the entire island without being hunted."),
}
EXTRA = {
    8: ("Revolver", 1, 6, "Heavy impact"),
    9: ("Submachine gun", 3, 40, "Rapid fire"),
    10: ("Sniper rifle", 4, 4, "Long range"),
    11: ("Dart rifle", 4, 4, "Sedative"),
    12: ("Crossbow", 2, 1, "Silent bolt"),
}
TOOLS = ("Scope", "Suppressor", "Magazine", "Machete")
ITEMS = (
    "Scrap",
    "Food",
    "Water",
    "Bandage",
    "Battery",
    "Fuel",
    "Repair kit",
    "Flashbang",
    "Decoy",
)
COSTS = {
    "Bandage": 1,
    "Repair kit": 3,
    "Decoy": 2,
    "Flashbang": 2,
    "Backpack": 5,
    "Shelter": 4,
}
BASE = {
    "Generator": 2,
    "Brace door": 2,
    "Barricade": 2,
    "Electric fence": 4,
    "Detector": 2,
    "Camera": 3,
    "Floodlights": 3,
    "Trap": 2,
    "Gun locker": 2,
}
KINDS = (
    "Military crate",
    "Police locker",
    "Medical case",
    "Survival cache",
    "Vault chest",
    "Vehicle supply",
)
VEHICLES = (
    "Ranger",
    "Buggy",
    "Troop truck",
    "Motorcycle",
    "Quad",
    "Pickup",
    "Armored car",
    "Speedboat",
    "Helicopter",
    "Jet ski",
    "Airboat",
)
SPECIES = (
    "rex",
    "raptor",
    "dilo",
    "carno",
    "trike",
    "brach",
    "spino",
    "allo",
    "deinon",
    "compy",
    "ptera",
    "anky",
    "stego",
    "para",
    "mosa",
)


FAUNA_MENU = SPECIES + tuple(k for k in marine.SPECIES if k != "Mosasaurus")


class Field(Ruins):
    def field_init(self):
        self.variants = {}
        self.armory = {}
        self.unlocked = set()
        self.gear = set()
        self.fitted = set()
        self.kit = Counter(dict(zip(ITEMS, (4, 2, 2, 2, 2, 1, 1, 2, 2))))
        self.lockers = {}
        self.cache_open = {}
        self.searched_furniture = set()
        self.lift_control = 0
        self.noise_lures = []
        self.nests = []
        self.flash_white = -10
        self.wild_hidden = False
        self.rex_sleep = self.rex_flash = -1.0
        self.hide = None
        self.vault = None
        self.watching = None
        self.night = 0.0
        self.sunset = 0.0
        self.clock = 10.25
        self.lamp = False
        self.charge = 100.0
        self.mud = 0.0
        self.sky_shift = 0.0
        self.sky_lock = None
        self.camps = []
        self.capacity_pack = 30
        self.hunger = self.thirst = 100.0
        self.bleed = False
        self.hp_last = 100
        self.vital_at = 0
        self.needs = False
        self.day_start = 10.25
        self.life = 0.0
        self.home = None
        self.builds = {}
        self.power = {}
        self.dark = set(range(50))
        self.battery_at = 0
        self.ambience_at = self.rain_at = self.bird_at = self.base_alarm = (
            self.next_burst
        ) = 0.0
        self.next_wave = 9.0
        self.wave = 0
        self.wave_pack = []
        self.defense = 100
        self.spawn_at = 0.0
        self.fort_t0 = -50.0
        self.start_areas()

    @property
    def packsize(self):
        return sum(self.kit.values())

    def give(self, name, n):
        count = max(0, min(n, self.capacity_pack - self.packsize)) if self.needs else n
        self.kit[name] += count
        return count

    def save_field(self):
        return dict(
            items=dict(self.kit),
            guns=list(self.unlocked),
            arsenal=self.armory,
            mods=self.variants,
            gear=list(self.gear),
            fitted=list(self.fitted),
            opened=list(self.cache_open),
            pack=self.capacity_pack,
            charge=self.charge,
            clock=self.clock,
            home=self.home,
            builds={i: sorted(v) for i, v in self.builds.items()},
            dark=sorted(self.dark),
            power=self.power,
            camps=self.camps,
            lockers=self.lockers,
            # Keep the checkpoint key used by earlier browser builds.
            searched=list(self.searched_furniture),
            ruined=list(self.ruined),
            obstacles=[tuple(p) for p in self.obstacles.values()],
            moved=[
                k
                for k in self.gone
                if k in nav.province.TAGS
                and nav.province.TAGS[k].material == "furniture"
            ],
        )

    def start_field(self, mode, saved):
        self.needs = mode in ("hard", "survival")
        if saved and "field" in saved:
            d = saved["field"]
            self.kit = Counter(d["items"])
            self.unlocked = set(d["guns"])
            self.armory = {int(k): v for k, v in d["arsenal"].items()}
            self.variants = {int(k): v for k, v in d["mods"].items()}
            self.gear = set(d["gear"])
            self.fitted = set(d["fitted"])
            self.cache_open = {i: -10 for i in d["opened"]}
            self.capacity_pack = d["pack"]
            self.charge = d["charge"]
            self.day_start = d["clock"]
            self.builds = {int(i): set(kit) for i, kit in d.get("builds", {}).items()}
            self.home = d.get("home")
            self.dark = set(d.get("dark", range(50)))
            self.power = {int(k): p for k, p in d.get("power", {}).items()}
            self.lockers = {int(k): v for k, v in d.get("lockers", {}).items()}
            self.camps = d.get("camps", [])
            self.searched_furniture = set(d.get("searched", []))
            self.ruined = set(d.get("ruined", []))
            self.gone = self.gone.union(self.ruined, d.get("moved", []))
            for row in d.get("obstacles", []):
                self.put_barrier(nav.province.Part(*row))
            nav.province.sync(self)
        if self.wilds or self.story:
            for a in self.fauna:
                if a.kind in ("deinon", "stego", "anky", "trike") and all(
                    hypot(a.x - x, a.z - z) > 38 for x, z, _, _ in self.nests
                ):
                    self.nests.append((a.x, a.z, nav.surface(a.x, a.z), a.kind))
        if mode in MODES and mode != "roam":
            self.travel(0)
            self.day_start = (
                2 if mode == "night" else 16.6 if mode in ("defend", "hard") else 9.25
            )
            self.grace = 18 if mode in ("frontier", "extract") else 7
            if mode == "hard":
                self.rounds = [0, 6, 2, 8, 1, 1]
                self.stock = [0, 6, 1, 6, 1, 0]
                self.smokes = self.kits = 0
                self.kit = Counter({"Bandage": 1, "Water": 1, "Scrap": 1})
                self.capacity_pack = 18
            if mode == "sandbox":
                self.explore = True
                self.gear.update(TOOLS)
                self.unlocked.update(EXTRA)
                self.kit = Counter({x: 99 for x in ITEMS})
                self.stock = [0] + [299] * 5
            if mode == "defend":
                self.kit["Scrap"] = 20
                self.home = 0
                self.builds[0] = {"Generator"}
                self.power[0] = 100
                self.dark.discard(0)
            if mode == "extract":
                self.destination = 8
            self.note(MODES[mode][1], 3.4)
        self.sync_fixtures()
        self.clock = self.day_start

    def travel(self, i):
        if self.ride or self.captured or self.pinned or self.overturn or self.recovery:
            return self.note("Leave the vehicle or break free first")
        x, z, h, label = island.REGIONS[i]
        self.x, self.z = x, z - 2.0
        self.floor = nav.surface(self.x, self.z)
        self.facing = self.pan = 0.0
        self.elev = -0.137
        self.vx = self.vz = self.vertical = 0
        self.dx, self.dz = x - 25, z
        self.beastfloor = nav.surface(self.dx, self.dz)
        self.yaw = self.head = pi / 2
        self.first = False
        self.grace = self.t + 9
        self.plan_mode = ""
        self.path = []
        self.next("patrol")
        if hasattr(self, "rig"):
            del self.rig
        self.hide = self.watching = self.climb = None
        self.wild_hidden = False
        self.vault = None
        self.low = False
        self.destination = None
        self.note(label)

    def capacity(self, k):
        return self.weapon_capacity(self.variants.get(k, k))

    def weapon_capacity(self, code):
        k, n = EXTRA[code][1:3] if code in EXTRA else (code, CAP[code])
        return n + n // 2 if "Magazine" in self.fitted and k in (1, 3) else n

    def take_weapon(self, code):
        """Materialize a new gun once, and refit stored guns to current gear."""
        capacity = self.weapon_capacity(code)
        loaded, stock = self.armory.pop(code, [capacity, capacity * 3])
        excess = max(0, loaded - capacity)
        return [loaded - excess, stock + excess]

    def weapon_name(self, k):
        return EXTRA[self.variants[k]][0] if k in self.variants else WEAPON[k]

    def equip(self, code):
        if (
            self.pinned
            or self.captured
            or self.climb
            or self.overturn
            or self.drive_flare
            or self.recovery
        ):
            return
        if code > 5 and code not in self.unlocked:
            return self.note("Find " + EXTRA[code][0] + " in a stash")
        k = EXTRA[code][1] if code > 5 else code
        current = self.variants.get(k, k)
        if current != code:
            self.load_frac = -1.0
            self.armory[current] = [self.rounds[k], self.stock[k]]
            if code > 5:
                self.variants[k] = code
            else:
                self.variants.pop(k, None)
            self.rounds[k], self.stock[k] = self.take_weapon(code)
            if k == self.weapon:
                self.swap_age = 0
            self.audio.play("equip", gain=0.55)
        self.change_gun(k)
        self.note(self.weapon_name(k), 0.82)

    def switch_tool(self, name):
        if name not in self.gear:
            return self.note("Search a locker for this attachment")
        if name == "Machete":
            return self.note("Machete fitted   /   V to cut")
        self.fitted.symmetric_difference_update([name])
        if name == "Magazine":
            for k in (1, 3):
                extra = max(0, self.rounds[k] - self.capacity(k))
                self.rounds[k] -= extra
                self.stock[k] += extra
        self.audio.play("equip")
        self.note(name + (" fitted" if name in self.fitted else " removed"))

    def scavenge(self, i, kind):
        if i in self.cache_open:
            return
        self.cache_open[i] = self.t
        gifts = [("Scrap", 5), ("Food", 1), ("Water", 1), ("Battery", 1)]
        gifts += (
            [("Flashbang", 2), ("Decoy", 1)],
            [("Decoy", 2)],
            [("Bandage", 3)],
            [("Water", 3), ("Food", 3)],
            [("Flashbang", 2), ("Battery", 3)],
            [("Fuel", 2), ("Repair kit", 1)],
        )[kind]
        if kind == 2:
            self.kits += 2
        if kind == 3:
            self.smokes += 1
        for k in range(1, 6):
            self.stock[k] = resupply(
                self.stock[k],
                max(1, round(self.capacity(k)*getattr(self,"supply_factor",1) / (2 if self.scenario == "hard" else 1))),
            )
        for key in self.armory:
            self.armory[key][1] = resupply(self.armory[key][1], 4)
        gun = (8, 9, 11, 12, 10, 9)[kind] if i != 0 else 10
        if i in (0, 1, 2, 3, 4):
            gun = (10, 9, 8, 12, 11)[i]
        # A second find is a fresh weapon. Avoid overwriting it with an older copy from the locker.
        if gun not in self.unlocked and any(
            gun in guns or str(gun) in guns for guns, _ in self.lockers.values()
        ):
            for guns, _ in self.lockers.values():
                if gun in guns or str(gun) in guns:
                    self.armory[gun] = guns.pop(gun, None) or guns.pop(str(gun))
                    break
        self.unlocked.add(gun)
        tool = TOOLS[i % 4]
        self.gear.add(tool)
        if tool != "Machete":
            self.fitted.add(tool)
        full = False
        for j, n in gifts:
            n = max(1,round(n*getattr(self,"supply_factor",1)))
            if self.give(j, n) < n:
                full = True
        self.audio.play("locker")
        self.note(
            f"{EXTRA[gun][0]}  [{(gun - 2) % 10}]   /   {tool}   /   "
            + ("Pack full" if full else "Ammo + supplies"),
            3.3,
        )

    def use_item(self, name):
        if self.captured or self.pinned or self.overturn or self.recovery:
            return
        if name == "Lights":
            if self.ride:
                self.vehicle_service("lights")
            elif self.charge > 0:
                self.lamp = not self.lamp
            else:
                self.note("Replace battery in field pack")
            self.audio.play("equip", gain=0.47)
            return
        if name == "Rest":
            if (
                self.ride
                or self.scenario in ("defend", "night")
                or self.distance < 18
                or any(
                    a.hp
                    and a.kind in ("raptor", "carno", "deinon")
                    and a.dist(self.x, self.z) < 11
                    for a in self.fauna
                )
            ):
                return self.note("Unsafe to sleep here")
            if self.room() not in self.builds and not any(
                hypot(self.x - x, self.z - z) < 3.5 for x, y, z in self.camps
            ):
                return self.note("Rest at a claimed base or shelter")
            self.sky_shift += 6
            self.hunger = max(0, self.hunger - 11)
            self.thirst = max(0, self.thirst - 16)
            self.hp = min(100, self.hp + 28)
            self.stamina = 1
            self.audio.play("heal")
            return self.note("Rested six hours")
        if not self.kit[name]:
            return self.note("Out of " + name.lower())
        if name == "Food":
            self.hunger = min(100, self.hunger + 48)
        elif name == "Water":
            self.thirst = min(100, self.thirst + 55)
        elif name == "Bandage":
            self.bleed = False
            self.hp = min(100, self.hp + 16)
        elif name == "Battery":
            self.charge = 100
        elif name in ("Repair kit", "Fuel"):
            if not self.vehicle_service("repair" if name == "Repair kit" else "fuel"):
                return self.note("Stand by a damaged or low-fuel vehicle")
        elif name in ("Decoy", "Flashbang"):
            if not self.armed or self.ride:
                return self.note("Use on foot when ready")
            self.smoke_to = None
            self.smoke_age = 0.0
            self.load_frac = -1.0
            x, z = self.x, self.z
            for j in range(1, 14):
                a, b = nav.bounds(
                    self.x + sin(self.pan) * j, self.z - cos(self.pan) * j
                )
                if nav.blocked(
                    self.x,
                    self.floor + 1.3,
                    self.z,
                    a,
                    nav.surface(a, b) + 0.54,
                    b,
                    gone=self.gone,
                ):
                    break
                x, z = a, b
            self.noise_lures.append(
                (
                    self.t,
                    self.x,
                    self.floor + 1.37,
                    self.z,
                    x,
                    nav.surface(x, z) + 0.1,
                    z,
                    name,
                )
            )
            self.audio.play("throw")
        else:
            return
        self.kit[name] -= 1
        if name not in ("Decoy", "Flashbang"):
            self.audio.play(
                "wrench" if name in ("Repair kit", "Fuel") else "heal", gain=0.65
            )
        self.note(name + " used")

    def craft(self, name):
        if self.kit["Scrap"] < COSTS[name]:
            return self.note("Need more scrap")
        if name == "Backpack":
            self.capacity_pack += 12
        elif name == "Shelter":
            if self.ride:
                return self.note("Build on foot")
            x, z = self.x + 2 * sin(self.pan), self.z - 2 * cos(self.pan)
            self.camps.append((x, nav.surface(x, z), z))
        else:
            self.kit[name] += 1
        self.kit["Scrap"] -= COSTS[name]
        self.audio.play("wrench")
        self.note(name + " built")

    def sandbox(self, topic, i):
        if self.scenario != "sandbox":
            return
        if topic == "Fauna":
            a = FAUNA_MENU[i]
            x, z = nav.bounds(
                self.x + sin(self.pan) * (8 if i else 14),
                self.z - cos(self.pan) * (8 if i else 14),
            )
            x, z = nav.collide(x, z, nav.surface(x, z), 0.76, True, self.gone)
            if i:
                if len(self.fauna) > 200 + EXTRA_RESIDENTS:
                    return self.note("Wildlife limit reached")
                if a == "mosa" or a in marine.SPECIES:
                    name = "Mosasaurus" if a == "mosa" else a
                    location = marine.pool(self, x, z)
                    if not location:
                        return self.note("Move closer to a river or the coast")
                    animal = self.add_animal("mosa", *location)
                    marine.equip(animal, name)
                    self.note(name + " released in nearby water")
                else:
                    self.add_animal(a, x, z, -self.pan)
            else:
                self.dx, self.dz = x, z
                self.yaw = self.head = -self.pan
                self.next("patrol")
                if hasattr(self, "rig"):
                    del self.rig
        if topic == "Fleet":
            self.spawn_vehicle(i)
        if topic == "Places":
            self.travel(i)
        if topic == "World":
            if i < 4:
                self.sky_lock = (7.0, 12.0, 18.0, 0.0)[i]
            if i == 4:
                self.sky_lock = None
            if i == 5:
                self.explore = not self.explore
                if self.road_trip:
                    self.road_break(8)
                    self.exp.travelled = 0
                self.grace = self.t + (5 if self.explore else 1.0)
                self.note("Predators " + ("passive" if self.explore else "hunting"))
            if i == 6:
                self.kit = Counter({x: 99 for x in ITEMS})
                self.stock = [0] + [299] * 5
            if i == 7:
                self.weather_override = {None: 1.0, 1.0: 0.0, 0.0: None}[
                    getattr(self, "weather_override", None)
                ]

    def field_events(self, dt):
        t = self.t
        self.clock = (
            (self.day_start + self.sky_shift + t / 36.0) % 24
            if self.sky_lock is None
            else self.sky_lock
        )
        self.night = 1 - ease(self.clock, 4.95, 7.3) * (
            1 - ease(self.clock, 17.18, 19.62)
        )
        self.sunset = 4 * self.night * (1 - self.night)
        if getattr(self, "weather_override", None) != None:
            self.storm = self.weather_override
        self.mud += (self.storm - self.mud) * min(1, dt * 0.074)
        if self.lamp:
            self.charge = max(0, self.charge - dt * 0.41)
            if not self.charge:
                self.lamp = False
        if self.needs:
            self.thirst = max(0, self.thirst - dt * getattr(self,"consumption",1) * (0.32 + 0.18 * self.run))
            self.hunger = max(0, self.hunger - dt * getattr(self,"consumption",1) * (0.205 + 0.105 * self.run))
            if self.hp <= self.hp_last - 10:
                self.bleed = True
            if t >= self.vital_at:
                self.vital_at = t + 3.3
                self.hp = max(
                    0,
                    self.hp
                    - (2 if self.bleed else 0)
                    - (3 if min(self.thirst, self.hunger) == 0 else 0),
                )
                if self.hp <= 0:
                    self.result = "lost"
            self.hp_last = self.hp
        for j, x, y, z, a, b, c, key in self.noise_lures:
            age = t - j
            if age - dt < 1.13 <= age:
                if key == "Decoy":
                    self.sound_at("decoy", a, c)
                    self.wild_noise(a, c, 1.0, "decoy")
                else:
                    self.sound_at("bang", a, c, 1.0)
                    if hypot(a - self.x, c - self.z) < 9:
                        self.flash_white = t
                    if hypot(a - self.dx, c - self.dz) < 18:
                        self.rex_flash = t + 4.8
                    for animal in self.fauna:
                        if animal.dist(a, c) < 14:
                            animal.dazzled = t + 6.3
            if key == "Decoy" and age > 2 and int(age) != int(age - dt):
                self.sound_at("decoy", a, c, 0.67)
        if self.noise_lures:
            self.noise_lures = [
                s
                for s in self.noise_lures
                if t - s[0] < (7 if s[-1] == "Decoy" else 1.39)
            ]
        if self.scenario == "night" and t >= 144:
            self.victory()
        if self.scenario == "extract":
            n = len(self.cache_open)
            if n >= 3:
                self.destination = 14
                if hypot(self.x + 262, self.z + 158) < 14:
                    self.audio.play("rotor")
                    self.victory()
        if self.scenario == "defend":
            self.wave_pack = [a for a in self.wave_pack if a.hp]
            if not self.wave_pack and t >= self.next_wave:
                if self.wave >= 5:
                    self.victory()
                else:
                    self.wave += 1
                    self.next_wave = t + 12
                    self.audio.play("alarm")
                    for j in range(1 + self.wave):
                        self.wave_pack.append(
                            self.add_animal(
                                "carno" if j >= 4 else "raptor",
                                243 + j * 2,
                                7 + j * 0.63,
                                pi / 2,
                            )
                        )
            for a in self.wave_pack:
                a.last = self.x, self.z
                a.knows = t + 3.0
                if hypot(a.x - 275, a.z - 4) < 7:
                    self.defense = max(0, self.defense - dt * 1.4)
            if self.defense <= 0 or hypot(self.x - 275, self.z - 4) > 62:
                self.result = "lost"
        if self.scenario in ("night", "survival", "hard") and t > self.spawn_at:
            self.spawn_at = t + max(15.0, 41.0 - t * 0.08)
            if len(self.fauna) < 180 + EXTRA_RESIDENTS:
                i = int(t / 35)
                x, z = nav.bounds(self.x + 29 * cos(i + 1), self.z + 29 * sin(i + 1))
                self.add_animal(("deinon", "raptor", "allo", "dilo")[i % 4], x, z)
        self.ruin_step(dt)

    def victory(self):
        if self.result:
            return
        self.audio.play("win")
        self.result = "win"

    def search_vehicle(self):
        car = self.enterable()
        if not car:
            return self.note("Search beside a vehicle or push nearby furniture")
        index = 1000 + self.vehicles.index(car)
        if index in self.cache_open:
            return self.note("Vehicle already searched")
        self.scavenge(index, 5)
