"""Field objectives, supply caches, survival progress and local checkpoint."""

from pathlib import Path
import json, os
from math import hypot, atan2, sin
import navigation as nav
from geometry import ease, bell
from ecosystem import Ecology
from combat import Combat, resupply
from driving import Fleet
import island

# World coordinates, site label, hold action, radio message after interaction.
STOPS = (
    (
        37.0,
        -8.0,
        "Raptor pen",
        "Recover the access card",
        "Gate log recovered. Check the log at the visitor centre.",
    ),
    (
        35.0,
        19.0,
        "Visitor centre",
        "Read the evacuation log",
        "The last crew went underground. Follow the service tunnel west.",
    ),
    (
        0.0,
        33.0,
        "Service tunnel",
        "Restore emergency power",
        "Research lab online. Retrieve the field samples.",
    ),
    (
        -35.0,
        19.0,
        "Genetics lab",
        "Secure the samples",
        "Samples sealed. Call for a helicopter from the evacuation camp.",
    ),
    (
        -35.0,
        -8.0,
        "Evacuation camp",
        "Transmit the distress call",
        "Rescue inbound. Get to the helipad.",
    ),
    (-35.0, -28.0, "Helipad", "Board the helicopter", "Extraction complete."),
)
CACHES = (
    (32.0, 19.0),
    (35.0, -6.0),
    (-32.0, 19.0),
    (-32.0, -8.0),
    (-14.0, 33.0),
    (15.0, 33.0),
    (-3.0, -29.0),
    (3.0, 5.0),
    # Keep the middle of each outpost clear for vehicles, including wide trucks.
    *((a + 2.35, b + 1.5) for a, b, _, _ in island.SITES),
)
_SUPPLY_BOXES = {}


def sync_supplies(supplies):
    # Medical cases in outposts.inc disappear on pickup, unlike field stashes.
    for pos in _SUPPLY_BOXES.keys() - set(supplies):
        nav.remove_tracked(_SUPPLY_BOXES.pop(pos))
    for x, z in supplies:
        if (x, z) not in _SUPPLY_BOXES:
            y = nav.surface(x, z) + 0.046
            tracked = _SUPPLY_BOXES[x, z] = []
            nav.add(x, z, 0.48, 0.345, 0, y, y + 0.52, False, tracked=tracked)


def savepath():
    return Path(
        os.environ.get(
            "APEX_SAVE",
            Path.home()
            / "Library"
            / "Application Support"
            / "Primal Instinct Crossfire"
            / "island.json",
        )
    )


def checkpoint():
    try:
        data = json.loads(savepath().read_text())
        if (
            data.get("version") == 1
            and type(data["stage"]) is int
            and 1 <= data["stage"] < len(STOPS)
        ):
            if (
                len(data["stock"]) == len(data["rounds"]) == 6
                # Reserves can exceed one pickup limit after locker retrieval.
                and all(type(n) is int and 0 <= n <= 10000 for n in data["stock"])
                and all(
                    type(i) is int and 0 <= i <= 500
                    for i in data["rounds"]
                    + [data["med"], data["smoke"], data["hp"], data["gun"]]
                )
                and 1 <= data["gun"] <= 5
            ):
                if not isinstance(data.get("taken"), list) or not all(
                    type(i) is int and 0 <= i < len(CACHES) for i in data["taken"]
                ):
                    return None
                if (
                    not isinstance(data.get("seconds"), (int, float))
                    or not 0.0 <= data["seconds"] <= 1.0e8
                ):
                    return None
                return data
    except (ValueError, KeyError, AttributeError, TypeError, OSError):
        pass


class Island(Combat, Ecology, Fleet):
    def island_init(self):
        self.init_cars()
        self.arm()
        self.populate()
        self.scenario = "quarry"
        self.deployed = False
        self.evac = 0.0
        self.evacuating = False
        self.storm = self.flash = 0.0
        self.thunder_at = 18.0
        self.stage = 0
        self.progress = 0.0
        self.site_near = False
        self.supply_near = None
        self.supplies = list(CACHES)
        sync_supplies(self.supplies)
        self.chapter_at = -99.0
        self.message = ""
        self.save_ok = False
        self.seconds = 0.0
        self.story = False
        self.actors_ready = False
        self.tracks = []
        self.track_clock = 0.0
        self.fire_launch = -100.0

    def deploy(self, mode="campaign", saved=None):
        self.scenario = mode
        from field import MODES

        self.wilds = mode in ("island", "roam", "ramrun", "packrun") or mode in MODES
        self.place_cars()
        self.story = mode == "campaign"
        self.deployed = True
        self.explore = mode == "roam"
        if mode == "jungle":
            self.forest_start()
        elif mode == "ambush":
            self.ambush_start()
        elif self.story or self.wilds:
            self.x, self.z = -1.8, 2.05
            self.facing = self.pan = 1.25
            self.elev = -0.01
            self.first = False
            self.dx, self.dz = -11.8, -16.0
            self.yaw = self.head = 0.2
            self.aware = self.sees = self.ground_seen = False
            self.last_spotted = -100
            self.next("patrol")
            if saved and self.story:
                self.save_ok = True
                self.stage = saved["stage"]
                self.x, self.z = STOPS[self.stage - 1][:2]
                d = STOPS[self.stage]
                self.pan = self.facing = atan2(d[0] - self.x, self.z - d[1])
                self.rounds = saved["rounds"].copy()
                self.stock = saved["stock"].copy()
                self.kits = saved["med"]
                self.smokes = saved["smoke"]
                self.hp = max(65, min(100, saved["hp"]))
                self.seconds = float(saved.get("seconds", 0.0))
                self.weapon = self.pending = saved["gun"]
                self.supplies = [
                    p for j, p in enumerate(CACHES) if j not in saved.get("taken", [])
                ]
                sync_supplies(self.supplies)
                self.note("Checkpoint restored", 2.3)
            self.floor = nav.surface(self.x, self.z)
            self.grace = 5.85
        if self.wilds:
            self.x, self.z = 33.53, 7.19
            self.floor = nav.surface(self.x, self.z)
            self.pan = self.facing = 1.764
            self.elev = -0.162
            self.dx, self.dz = 22.56, 8.66
            self.yaw = self.head = 1.65
            self.patrol_index = 3
            self.grace = 6.5
            self.destination = 0
        self.release_herd()
        if self.wilds or self.story:
            self.outer_animals()
        if mode in ("ramrun", "packrun"):
            self.start_chase(mode)
        self.start_field(mode, saved)
        if self.story and self.stage >= 2:
            self.reinforce()

    def reinforce(self):
        for x, z in ((-21.0, 20.0), (-29.0, 2.0), (-15.0, 22.0)):
            self.add_animal("raptor", x, z)

    def save(self):
        save = savepath()
        try:
            data = {
                "version": 1,
                "field": self.save_field(),
                "stage": self.stage,
                "seconds": self.t + self.seconds,
                "hp": self.hp,
                "gun": self.weapon,
                "stock": self.stock,
                "rounds": self.rounds,
                "smoke": self.smokes,
                "med": self.kits,
                "taken": [i for i, p in enumerate(CACHES) if p not in self.supplies],
            }
            save.parent.mkdir(parents=True, exist_ok=True)
            tmp = save.with_suffix(".tmp")
            tmp.write_text(json.dumps(data))
            tmp.replace(save)
            self.save_ok = True
        except OSError:
            self.save_ok = False

    @property
    def waypoint(self):
        # Keep the marker on the correct portal until the player is inside.
        x, z, site, verb, _ = STOPS[self.stage]
        if (
            self.stage == 2
            and self.x > 20
            and (self.x > 27.0 or abs(self.z - 33) > 2.5)
        ):
            return 25.0, 33.0, "East tunnel entrance"
        if self.stage == 3 and self.z > 30.0 and self.x > -22.0:
            return -25.0, 33.0, "West tunnel exit"
        return x, z, site

    def field_tick(self, dt, interact):
        self.storm = 0.28 + 0.72 * ease(self.t % 58.0, 4.0, 18.0) * (
            1 - ease(self.t % 58.0, 35.0, 53.0)
        )
        self.flash = 0.0
        if getattr(self, "weather_override", None) is not None:
            self.storm = self.weather_override
        for mark in (16.0, 29.7, 39.5) if self.storm > 0.25 else ():
            age = self.t % 58.0 - mark
            self.flash += 0.87 * bell(age, 0.014, 0.079) + 0.44 * bell(
                age, 0.225, 0.134
            )
            if 0 <= age - 1.28 < dt:
                self.audio.play("thunder", pan=0.5 * sin(mark), gain=0.78)
        if self.explore:
            self.grace = self.t + 6
        self.visit()
        available = not (
            self.ride
            or self.recovery
            or self.captured
            or self.pinned
            or self.dodging
            or self.climb
            or self.vertical < -0.14
            or self.evacuating
        )
        self.supply_near = None
        for i, (x, z) in enumerate(self.supplies):
            if (
                hypot(self.x - x, self.z - z) < 1.85
                and abs(self.floor - nav.surface(x, z)) < 2.0
                and available
            ):
                self.supply_near = i
                break
        if self.supply_near is not None and interact and not self.ladder:
            self.supplies.pop(self.supply_near)
            sync_supplies(self.supplies)
            self.supply_near = None
            self.kits += 1
            self.smokes += 1
            for k, n in enumerate((0, 16, 7, 30, 5, 2)):
                self.stock[k] = resupply(self.stock[k], n)
            self.note("Ammunition  •  Medkit  •  Smoke", 2.0)
            self.audio.play("equip", gain=0.85)
        if self.story:
            if self.evacuating:
                self.evac = min(1.0, self.evac + dt / 4.24)
                if self.evac >= 1.0:
                    self.audio.play("win")
                    self.result = "win"
                return
            x, z, _, _, log = STOPS[self.stage]
            self.site_near = (
                hypot(self.x - x, self.z - z) < 2.47
                and abs(self.floor - nav.surface(x, z)) < 1.85
            )
            self.interacting = -1
            if (
                self.site_near
                and interact
                and available
                and self.t - self.lasthit > 0.39
            ):
                self.progress += dt / (1.52 if self.stage != 4 else 2.42)
                if self.progress >= 1.0:
                    self.progress = 0.0
                    self.audio.play("power")
                    self.site_near = False
                    if self.stage == 5:
                        self.evacuating = True
                        self.audio.play("rotor", gain=0.91)
                        self.cancel_actions()
                        self.safety = self.t + 10.0
                        return
                    self.stage += 1
                    self.message = log
                    self.chapter_at = self.t
                    if self.stage == 2:
                        self.reinforce()
                    self.save()
            elif not self.site_near:
                self.progress = 0.0
        if (
            not self.ride
            and self.walk > 0.33
            and self.floor > 0.05
            and self.floor < 5
            and self.t >= self.track_clock
            and not self.captured
        ):
            self.track_clock = self.t + 0.32
            self.tracks.append((self.t, self.x, self.z, self.facing))
            self.tracks = self.tracks[-16:]
