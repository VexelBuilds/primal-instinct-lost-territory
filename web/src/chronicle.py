"""Versioned world slots, isolated from legacy campaign saves."""

import json, math
import fieldrules
import mission
import navigation as nav
import js
from pyodide.ffi import JsException
import arch
from huntpack import mkcar, MODS
from driving import Car

EXTRA = [
    "Genesis II",
    "1000 Days",
    "Kingdom",
    "Prehistoric",
    "Predator Evolution",
    "Deep Blue",
    "Outbreak",
    "Ironman",
    "Multiplayer",
]
STORAGE_PREFIX = "primal.extinction.2."
CARS = "x y z yaw speed health fuel roll pitch throttle gear altitude vspeed tyre lights heat patrol door_lost sealed diving depth cab_view flood ruptured supplies bog snorkel waterproof winch stalled immersion flooding wet_clock sunk winch_truck salvaged glass_broken crumple rail_s damage_cells cars cut alternate next_track rail_off rail_walk rail_roof rail_u rail_v rail_loot rail_breach cargo_id".split()
VITALS = "t hp hunger thirst charge stamina oxygen sky_shift bleed kits smokes capacity_pack home driven day_start sky_lock".split()
WORLD = "choices step people hires friends folk craters cache count mission_phase powerloss cycle due armour dive_kit first_person ammo upgrades".split()


def read_slot(i):
    if i not in range(4):
        return
    try:
        raw = js.localStorage.getItem(STORAGE_PREFIX + str(i))
        if not raw:
            return
        d = json.loads(str(raw))
        if (
            d["v"] != 2
            or d["mode"] not in ("Expedition", *EXTRA)
            or type(d["level"]) is not int
            or d["level"] not in range(5)
        ):
            return
        if (
            not isinstance(d["world"], dict)
            or not isinstance(d["cars"], list)
            or not isinstance(d["bases"], list)
        ):
            return
        if (
            len(d["bases"]) > 128
            or len(d["cars"]) > 2048
            or d["world"]["step"] not in range(20)
        ):
            return
        if not all(math.isfinite(v) and abs(v) < 3000 for v in d["loc"]):
            return
        if len(d["loc"]) != 4 or not isinstance(d["label"], str):
            return
        return fieldrules.migrate(d)
    except (
        JsException,
        KeyError,
        ValueError,
        TypeError,
        AttributeError,
        OverflowError,
    ):
        return


def labels():
    return [d["label"] if (d := read_slot(i)) else "" for i in range(4)]


def serial(a):
    if isinstance(a, (set, frozenset)):
        return list(a)
    if hasattr(a, "item"):
        return a.item()
    raise TypeError(type(a).__name__)


def export_car(c):
    return [
        getattr(c, "edition", -1),
        c.rig,
        {k: getattr(c, k) for k in CARS if hasattr(c, k)},
        sorted(getattr(c, "mods", ())),
    ]


def export_island(g):
    # The expansion and original island both have crates and building systems.
    # Keep medical-box IDs separate from leftover contents of expansion crates.
    return dict(
        taken=[i for i, pos in enumerate(mission.CACHES) if pos not in g.supplies],
        visited=g.visited,
        destination=g.destination,
        builds=g.builds,
        dark=g.dark,
        power=g.power,
        lockers=g.lockers,
        camps=g.camps,
        searched=g.searched_furniture,
        doors=g.doors,
        ruined=g.ruined,
        destroyed=g.destroyed,
        barriers=list(g.obstacles.values()),
    )


def restore_island(g, island):
    # Older world slots only stored the removed collision tags.
    g.broken = nav.FENCE in g.gone
    if not island:
        return
    taken = set(island["taken"])
    g.supplies = [p for i, p in enumerate(mission.CACHES) if i not in taken]
    mission.sync_supplies(g.supplies)
    g.visited = set(island["visited"])
    g.builds = {int(i): set(parts) for i, parts in island["builds"].items()}
    g.sync_fixtures()
    g.dark = set(island["dark"])
    g.power = {int(i): v for i, v in island["power"].items()}
    g.lockers = {int(i): v for i, v in island["lockers"].items()}
    g.camps = [tuple(p) for p in island["camps"]]
    g.searched_furniture = set(island["searched"])
    g.doors = {int(i): tuple(pose) for i, pose in island["doors"].items()}
    g.ruined = set(island["ruined"])
    g.destroyed = {int(i): tuple(hit) for i, hit in island["destroyed"].items()}
    # Insertion order preserves the obstacle IDs referenced by g.gone.
    for row in island["barriers"]:
        g.put_barrier(nav.province.Part(*row))


class Chronicle:
    def store(self, slot, chapter=False):
        g = self.g
        if self.mode not in ("Expedition", *EXTRA):
            return "Original mode uses its own checkpoint"
        if self.mode in ("Ironman", "Multiplayer") or self.permadeath:
            return "This run has no world saves"
        if not chapter and (
            getattr(g, "tow_line", None)
            or getattr(g, "elevator", None)
            or g.pinned
            or g.recovery
            or g.overturn
            or g.captured
            or self.chute
            or g.result
        ):
            return "Find safe ground before saving"
        if slot not in range(4):
            return "Invalid slot"
        try:
            if self.mode == "Genesis II" and not chapter and self.checkpoint:
                js.localStorage.setItem(STORAGE_PREFIX + str(slot), self.checkpoint)
                return "Saved   /   Start of chapter " + str(self.step + 1)
            label = self.mode + (
                "   /   Ch. " + str(self.step + 1)
                if self.mode == "Genesis II"
                else "   /   " + str(int(g.t // 60)) + " min"
            )
            if self.mode == "1000 Days":
                label = "Day " + str(int(g.t // 45) + 1) + " of 1000"
            data = dict(
                v=2,
                mode=self.mode,
                level=self.level,
                tuning=self.tuning,
                label=label,
                loc=[g.x, g.z, g.floor, g.pan],
                world={k: getattr(self, k) for k in WORLD if hasattr(self, k)},
                vitals={k: getattr(g, k) for k in VITALS if hasattr(g, k)},
                people=self.people,
                bases=self.bases,
                kit=dict(g.kit),
                unlocked=g.unlocked,
                rounds=g.rounds,
                stock=g.stock,
                armory=g.armory,
                variants=g.variants,
                weapon=g.pending,
                fitted=g.fitted,
                gear=g.gear,
                animals=self.field_save(),
                island=export_island(g),
                gone=list(g.gone),
                opened=list(g.cache_open),
                enlisted=self.enlisted,
                cars=[export_car(c) for c in g.vehicles],
                rider=g.vehicles.index(g.ride) if g.ride else -1,
                supplies=[self.leftovers.get(id(r)) for r in self.cache],
                goal=self.goal,
                shared=self.shared,
            )
            encoded = json.dumps(
                data, allow_nan=False, default=serial, separators=(",", ":")
            )
            if chapter:
                self.checkpoint = encoded
            js.localStorage.setItem(STORAGE_PREFIX + str(slot), encoded)
            return "Saved   /   " + label
        except (
            JsException,
            TypeError,
            ValueError,
            AttributeError,
            OverflowError,
        ) as err:
            return self.tell("World save failed   /   " + str(err)[:48])

    def recover(self, d):
        g = self.g
        self.loading = True
        for k in WORLD:
            if k in d["world"]:
                setattr(self, k, d["world"][k])
        for k in VITALS:
            if k in d["vitals"]:
                setattr(g, k, d["vitals"][k])
        g.kit.update({k: int(v) - g.kit[k] for k, v in d["kit"].items() if k in g.kit})
        g.unlocked = set(d["unlocked"])
        g.armory = {int(k): v for k, v in d["armory"].items()}
        g.variants = {int(k): v for k, v in d["variants"].items()}
        g.pending = g.weapon = d["weapon"]
        self.posts = bool(self.folk)
        g.rounds = d["rounds"]
        g.stock = d["stock"]
        g.gear = set(d["gear"])
        g.fitted = set(d["fitted"])
        g.cache_open = {i: -10 for i in d["opened"]}
        self.shared = set(d["shared"])
        self.enlisted = set(d["enlisted"])
        self.leftovers = {
            id(r): sup for r, sup in zip(self.cache, d["supplies"]) if sup
        }
        self.clear()
        self.solids = []
        self.bases = []
        self.spans = []
        g.gone = frozenset(d["gone"])
        restore_island(g, d.get("island"))
        nav.province.sync(g)
        for i, x, z, h, _, t in d["bases"]:
            self.deploy_part(i, x, z, h, t)
        for tag in g.gone:
            if tag in arch.breakables:
                k, indices = arch.breakables[tag]
                if k not in self.facades:
                    self.facades[k] = arch.towns[k].copy()
                for row in indices:
                    self.facades[k][row, 1] = -210
        x, z, y, p = d["loc"]
        saved = self.people
        self.people = []
        self.relocate(x, z, p)
        g.destination = d.get("island", {}).get("destination")
        g.floor = y
        self.people = saved
        g.vehicles.clear()
        self.convoy = None
        for idx, rig, attrs, mods in d["cars"]:
            if idx < 0:
                c = Car(rig, attrs["x"], attrs["z"], attrs["yaw"])
                g.vehicles.append(c)
            else:
                c = mkcar(g, idx, attrs["x"], attrs["z"], attrs["yaw"])
            if mods:
                money = g.kit["Scrap"]
                g.kit["Scrap"] = max(money, 100)
                g.ride = c
                for m in mods:
                    if m in MODS:
                        self.mod(MODS.index(m))
                g.ride = None
                g.kit["Scrap"] = money
            for k in CARS:
                if k in attrs:
                    setattr(c, k, attrs[k])
            if getattr(c, "patrol", False):
                self.convoy = c
        if 0 <= d["rider"] < len(g.vehicles):
            c = g.vehicles[d["rider"]]
            cab = getattr(c, "cab_view", False)
            g.floor = 0
            g.board(c)
            c.cab_view = cab
            g.pan = p
        self.goal = d["goal"]
        self.field_restore(d["animals"])
        if self.mode in ("1000 Days", "Prehistoric"):
            g.needs = True
        if self.mode == "Predator Evolution":
            self.start_predator()
        if self.mode == "Genesis II":
            self.checkpoint = json.dumps(d, allow_nan=False, separators=(",", ":"))
            self.chapter(self.step)
        self.loading = False
        self.last_hp = g.hp
        self.event_at = g.t + 34
        self.repay = g.t + 20
        self.tell("Restored   /   " + d["label"])
