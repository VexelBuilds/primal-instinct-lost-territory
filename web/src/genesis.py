"""Genesis browser expansion. Original scenarios and their checkpoints stay separate."""

import json
import math
from math import atan2, cos, hypot, pi, sin

import arch
import railway
import field
import island
import js
import navigation as nav
from aviation import Flight
from extinction import Extinction, ARMOURY
import chronicle, research, outposts, fieldrules
from geometry import T
from huntpack import LEVELS, MODS, NAMES, VEHICLES, Hunt, breed, mkcar
from pyodide.ffi import JsException

GUNS = [
    ("LMG", 3, 78, "Belt feed"),
    ("Grenade launcher", 4, 4, "Blast radius"),
    ("Flamethrower", 3, 68, "Ignites ground"),
    ("Rocket launcher", 4, 1, "High explosive"),
    ("Minigun", 3, 125, "Rapid fire"),
    ("Harpoon", 4, 3, "Immobilises"),
    ("Heavy tranquiliser", 4, 3, "Long sedation"),
    ("Remote charge", 4, 3, "K to detonate"),
    ("Battle rifle", 3, 16, "Heavy rounds"),
]
field.EXTRA.update(dict(enumerate(GUNS, 13)))
CREW = ["Medic", "Mechanic", "Ranger", "Pilot", "Scientist", "Engineer", "Scout"]
BUILD = [
    "Steel wall",
    "Electric fence",
    "Generator",
    "Watchtower",
    "Sentry gun",
    "Infirmary",
    "Workshop",
    "Supply locker",
    "Floodlight",
    "Spike pit",
    "Radio beacon",
]
BUILD += outposts.BUILDINGS
MODES = [
    "Genesis",
    "Expedition",
    "Convoy",
    "Last Flight",
    "Blackout",
    "Safari",
    "Predator",
    "100 Days",
    "Escape",
    "Co-op",
]
MODES += chronicle.EXTRA
GEAR = [
    "Night vision",
    "Thermal scan",
    "Scout drone",
    "Decoy beacon",
    "Motion sensor",
    "Body armour",
    "Grapple",
    "Field repair",
    "Adrenaline",
]
EVENTS = [
    "Supply drop",
    "Earthquake",
    "Stampede",
    "Wildfire",
    "Distress call",
    "Flash flood",
    "Lightning storm",
    "Convoy wreck",
    "Nest raid",
]
SAVE = "primal.genesis.1"
# Chapter, district, local x/z, interaction, second choice.
CHAPTERS = [
    ("Dead air", 3, -32, 18, "Find the radio operator inside the west clinic", ""),
    (
        "The last convoy",
        5,
        0,
        -55,
        "Drive a ground vehicle to the north checkpoint",
        "",
    ),
    ("Two signals", 5, 32, 17, "Rescue the pilot", "Take the armoury codes"),
    ("Red tide", 6, 96, 23, "Recover the river recorder by boat", ""),
    ("The archive", 7, -32, -17, "Transmit the lab files", "Destroy the files"),
    ("Lights out", 10, 0, 0, "Restart the relay and hold for 20 seconds", ""),
    ("The nest", 8, -17, 15, "Tag the nest without firing", "Burn the nest"),
    ("Cold storage", 0, 0, 9, "Free the trapped engineer", "Take the serum"),
    ("Firebreak", 1, 28, 28, "Defend the cooling pumps for 25 seconds", ""),
    ("Subject 17", 2, 0, 16, "Stop Subject 17 or sedate it", ""),
    (
        "Final boarding",
        4,
        21,
        -17,
        "Open the shelters for evacuation",
        "Seal the shelters",
    ),
    ("Into the storm", 4, 0, -138, "Fly through the north gate above 15 m", ""),
]
RADIO = [
    "Mara, do you copy? I’m in the clinic with the red cross. Something’s on the roof.",
    "The pack knows the sound of our truck. Keep moving. Throw a flare if they get too close.",
    "The pilot and the armoury are on separate circuits. There’s power for one door.",
    "A boat went down with the recorder. Follow the river north. Stay off the banks.",
    "The manifest proves they flew animals out. Send it and the company will know we’re alive.",
    "The eastern pumps have gone silent. The relay needs twenty seconds to restart.",
    "Those eggs belong to the last wild colony. A single gunshot will bring the adults back.",
    "The engineer can repair our shelters. The serum could save your life. Choose.",
    "Pressure is rising. Hold the pumps until the coolant reaches the mountain.",
    "Subject 17 followed us out of the lab. I left a heavy tranquiliser in the armoury.",
    "People are pounding on the shelter doors. If we open them, we could bring infection aboard.",
    "Runway clear. Hold W and X. Cross the north marker at least fifteen metres up.",
]
ENDINGS = ["Lone survivor", "The rescue", "Whistleblower", "Containment", "Second dawn"]


def restore():
    try:
        d = json.loads(str(js.localStorage.getItem(SAVE)))
        if (
            d["v"] == 1
            and d["step"] in range(12)
            and type(d["step"]) is int
            and type(d["level"]) is int and d["level"] in range(5)
            and isinstance(d["choices"], dict)
            and all(type(i) is int and i in range(7) for i in d["crew"])
            and isinstance(d.get("kit", {}), dict)
            and all(
                type(n) is int and 0 <= n <= 1000000 for n in d.get("kit", {}).values()
            )
            and isinstance(d.get("guns", []), list)
            and all(type(n) is int for n in d.get("guns", []))
        ):
            return fieldrules.migrate(d)
    except (JsException, KeyError, ValueError, TypeError, AttributeError):
        return None
    return None


def install(game):
    old = game.start
    title = game.title
    game.launch_level = 2

    def reset():
        e = getattr(game.g, "exp", None)
        if e:
            e.clear()
        arch.active = False

    def menu():
        reset()
        title()

    def start(mode=None, resume=False):
        e = getattr(game.g, "exp", None)
        if mode is None and game.mode in ("pause", "inventory"):
            return old(mode, resume)
        if (
            e
            and e.live
            and game.mode in ("lost", "win", "reset")
            and mode in (None, "frontier", "sandbox")
        ):
            if game.mode!="win" and e.mode=="Genesis II" and e.checkpoint and not e.permadeath:
                return launch(game,e.mode,e.level,saved=json.loads(e.checkpoint))
            return launch(
                game,
                e.mode,
                e.level,
                game.mode != "win" and e.mode == "Genesis" and not e.permadeath,
                tuning=e.tuning,
            )
        reset()
        old(mode, resume)
        if game.g.scenario in (
            "campaign",
            "frontier",
            "sandbox",
            "hard",
            "survival",
            "extract",
            "island",
            "defend",
            "night",
        ):
            game.g.exp = Run(game.g, "", game.launch_level)
        else:
            fieldrules.scale(game.g, game.launch_level)

    game.start = start
    game.title = menu


def launch(game, name, level, resume=False, saved=None, tuning=None):
    data = restore() if resume else None
    game.switch("menu")
    game.start(
        "sandbox" if name in ("Expedition", "Predator", "Safari") else "frontier"
    )
    arch.prepare()
    arch.active = True
    g = game.g
    e = g.exp = Run(g, name, data["level"] if data else level)
    prior = saved or data
    fieldrules.apply(e,e.level,prior.get("tuning") if prior else tuning)
    g.capacity_pack = 100
    g.kit["Scrap"] = 60 if name == "Expedition" else 18
    g.kit["Repair kit"] += 3
    g.kit["Fuel"] += 3
    if data:
        e.step = int(data["step"])
        e.choices = data["choices"]
        for i in data["crew"]:
            e.recruit(i)
        g.kit.update(
            {
                k: int(v) - g.kit[k]
                for k, v in data.get("kit", {}).items()
                if k in field.ITEMS
            }
        )
        g.unlocked.update(k for k in data.get("guns", []) if k in field.EXTRA)
    if name in chronicle.EXTRA or name=="Expedition" and saved:
        if name=="Predator Evolution":g.explore=True
        if name=="Ironman":e.level=max(1,e.level)
        if saved:
            e.recover(saved)
        else:
            e.start_world()
    elif name == "Genesis":
        e.begin()
        if not resume:
            e.save()
    elif name == "Convoy":
        e.relocate(870, 265)
        g.board(mkcar(g, 5, g.x, g.z))
        e.goal = (870, -265)
    elif name == "Last Flight":
        e.summon(0)
        e.goal = (870, -230)
    elif name == "Predator":
        e.drop(9)
        e.pet = breed(g, 1, g.x, g.z)
        g.mask_body = True
        e.ambush(6)
    elif name == "Blackout":
        e.drop(10)
        g.sky_lock = 1
        g.weather_override = 1
        e.goal = (-870, -202)
    elif name == "Escape":
        e.drop(0)
        e.goal = (0, -668)
        g.pan = pi
        g.facing = pi
    elif name == "Co-op":
        e.drop(3)
        e.goal = (870, 202)
        mkcar(g, 5, g.x + 3, g.z, pi)
    elif name == "100 Days":
        e.drop(9)
        g.needs = True
        g.kit.update({"Food": 22, "Water": 22})
    elif name == "Safari":
        e.drop(8)
    else:
        e.drop(4)
    g.alert_until = 0
    # Register only the caches retained by this mode or restored from the slot.
    for row in e.cache:
        e.register_crate(row)
    e.update_parts()
    return name


class Run(Hunt, Flight, Extinction):
    def drop(self, i):
        if i<13:return super().drop(i)
        x,z,name=arch.EXT_SITES[i-13]
        self.relocate(x,z+15)
        self.populate_posts()
        return name+"   /   Deployed"

    def __init__(self, g, mode, level):
        self.g = g
        self.live = bool(mode)
        self.mode = mode
        fieldrules.apply(self,level)
        self.prepare_world()
        self.serial = len(g.fauna)
        self.pet = self.goal = self.boss = None
        self.facades = {}
        self.wear = {}
        self.parts = []
        self.actors = []
        self.people = []
        self.bases = []
        self.solids = []
        self.peers = []
        self.chute = self.cockpit = self.guarding = False
        self.vision = self.drone = self.sensor = self.stim = self.armour = 0
        self.noise_until = self.travelled = self.attacks = self.engine_off = (
            self.step
        ) = 0
        self.pulse = self.render_at = self.npc_at = self.event_id = self.count = (
            self.action_at
        ) = 0
        self.event_at = 39
        self.event = None
        self.cache = []
        self.cache_solids = {}
        self.leftovers = {}
        self.fires = []
        self.charges = []
        self.message = ""
        self.until = 0
        self.hold = 0
        self.choices = {}
        self.photos = set()
        self.ending = ""
        self.herds = []
        self.next_water = 0
        self.nextraid = 6
        self.last_hp = 100
        g.road_hunt = bool(level)
        if not self.live:
            return
        self.stand = T(-g.x, -g.floor, -g.z) @ g.pose
        self.population()
        for i, (x, z, _) in enumerate(arch.SITES):
            self.cache.append([x - 17, z - 7, i])
            mkcar(g, 7 if i % 2 else 5, x - 8, z + 28, 0)
        if mode not in ("Genesis", "Genesis II", "Last Flight", "Convoy"):
            mkcar(g, 0, 870, 121)
        mkcar(g, 4, 888, 80)
        mkcar(g, 12, 1006, railway.ORIGIN)
        mkcar(g, 10, 76 + 21 * sin(1.3), 935, 0)
        mkcar(g, 9, 76 + 21 * sin(-4.5), 697, pi)

    def register_crate(self, row):
        x, z, _ = row
        y = nav.surface(x, z)
        old_y, tracked = self.cache_solids.get(id(row), (None, None))
        if old_y != y:
            # A crate on a destroyed span drops to the water with its collider.
            if tracked:
                nav.remove_tracked(tracked)
            tracked = []
            nav.add(x, z, 0.91, 0.56, 0, y, y + 1.03, False, tracked=tracked)
            self.cache_solids[id(row)] = y, tracked
        return y

    def crate_in_reach(self, x, z):
        g = self.g
        y = nav.surface(x, z)
        return abs(g.floor - y) < 1.65 and not nav.blocked(
            g.x, max(g.floor, y) + 1.2, g.z, x, y + 1.08, z, gone=g.gone
        )

    def clear(self):
        if self.cache_solids:
            nav.remove_tracked([pair for _, group in self.cache_solids.values() for pair in group])
            self.cache_solids.clear()
        nav.remove_tracked(self.solids)

    def tell(self, s, seconds=3):
        self.message = s
        self.until = self.g.t + seconds
        if not self.live:
            self.g.note(s, seconds)
        return s

    def spend(self, n):
        if self.mode == "Expedition":
            return True
        if self.g.kit["Scrap"] < n:
            return False
        self.g.kit["Scrap"] -= n
        return True

    def save(self):
        g = self.g
        if self.mode != "Genesis" or self.permadeath:
            return
        try:
            js.localStorage.setItem(
                SAVE,
                json.dumps(
                    {
                        "v": 1,
                        "step": self.step,
                        "level": self.level,
                        "tuning": self.tuning,
                        "choices": self.choices,
                        "crew": [p[0] for p in self.people if p[3] > 0],
                        "kit": dict(g.kit),
                        "guns": list(g.unlocked),
                    }
                ),
            )
        except (JsException, AttributeError):
            self.tell("Storage unavailable   /   Keep this tab open")

    def begin(self):
        g = self.g
        i = self.step
        _, area, u, v, _, _ = CHAPTERS[i]
        x, z, _ = arch.SITES[area]
        self.goal = (x + u, z + v)
        self.hold = 0
        self.last_shot = g.shots
        self.end_event()
        g.alert_until = 0
        self.drop(area)
        if i == 1:
            self.relocate(870, -163, pi)
            g.board(mkcar(g, 5, g.x, g.z, pi))
        if i == 3:
            self.relocate(76 + 21 * sin(-3.62), 731, 0)
            g.board(mkcar(g, 10, g.x, g.z, 0))
        if i in (5, 8):
            g.sky_lock = 1.8 if i == 5 else 17.9
        else:
            g.sky_lock = None
        g.weather_override = 1 if i in (7, 11) else None
        if i in (1, 3):
            # Boarding normally attracts the pack immediately. Give the
            # driver time to see the next route at a chapter transition.
            g.grace = g.t + 2.8
        if i == 2:
            # Start outside the tunnel mouth with a clear path to both choices.
            self.relocate(x, z + 43)
        if i == 9:
            self.relocate(0, -573)
            self.boss = breed(g, 10, 0, -665)
            self.boss.alerted = g.t + 1000
            g.unlocked.add(19)
        if i == 11:
            self.summon(2 if "0" == self.choices.get("2") else 0)
        self.broadcast = g.t + 8
        if i in (0, 2, 4, 6, 7, 10):
            g.pan = g.facing = atan2(self.goal[0] - g.x, g.z - self.goal[1])
        if i == 8 and self.choices.get("6") == "1":
            self.ambush(1)
        if i == 10 and self.choices.get("4") == "0":
            self.ambush(7)
        if i == 11 and self.choices.get("10") == "0":
            self.ambush(8)
        self.tell(f"Chapter {i + 1:02d}   /   {CHAPTERS[i][0]}", 3)

    def finish(self):
        g = self.g
        d = self.choices
        n = 0
        if d.get("10") == "0":
            n = 1
            if d.get("4") == "0":
                n = 2
            if (
                d.get("6") == "0"
                and d.get("7") == "0"
                and d.get("2") == "0"
                and len([m for m in self.people if m[3] > 0]) >= 3
            ):
                n = 4
        elif d.get("4") == "1" and d.get("6") == "1":
            n = 3
        self.ending = ENDINGS[n]
        g.victory()

    def advance(self, other=False):
        i = self.step
        g = self.g
        if i == 11:
            self.finish()
            return
        self.choices[str(i)] = str(int(other))
        if i == 0:
            self.recruit(2)
        if i == 2:
            if other:
                g.unlocked.update((13, 14, 16))
            else:
                self.recruit(3)
        if i == 4 and not other:
            self.recruit(4)
        if i == 7:
            if other:
                g.hp = 100
            else:
                self.recruit(5)
        if i == 10 and not other:
            self.recruit(0)
        self.step += 1
        g.kit["Scrap"] += 5
        g.hp = min(100, g.hp + 22)
        self.begin()
        self.save()
        self.sound("ui")

    def interact(self, other=False):
        g = self.g
        c = g.ride
        t = g.t
        if g.captured or g.overturn or g.pinned or self.chute:
            return False
        if self.mission_action(other):return True
        if not other and (arch.ext_action(g) or self.utility(other)):return True
        if self.mode == "Predator":
            if t < self.action_at:
                return True
            self.action_at = t + 0.6
            self.pet.change("attack")
            self.sound("raptor")
            targets = [
                a
                for a in g.local_herd
                if a is not self.pet
                and a.hp
                and a.dist(g.x, g.z) < 4.6
                and not nav.blocked(
                    g.x, g.floor + 1, g.z, a.x, a.y + 1, a.z, gone=g.gone
                )
            ]
            if targets:
                target = min(targets, key=lambda a: a.dist(g.x, g.z))
                target.hurt(g, 130, self.pet)
                if not target.hp:
                    self.count += 1
                if self.count >= 5:
                    g.victory()
            return True
        if self.mode == "Safari" and not c:
            near = [
                a
                for a in g.local_herd
                if a.hp
                and a.dist(g.x, g.z) < 60
                and cos(atan2(a.x - g.x, g.z - a.z) - g.pan) > 0.955
                and not nav.blocked(
                    g.x, g.floor + 1.6, g.z, a.x, a.y + 1, a.z, gone=g.gone
                )
            ]
            if near:
                a = min(near, key=lambda a: a.dist(g.x, g.z))
                self.photos.add(getattr(a, "marine", getattr(a, "breed", a.kind)))
                self.sound("ui")
                self.tell("Recorded   /   " + getattr(a, "marine", getattr(a, "breed", a.kind)))
                if len(self.photos) >= 5:
                    g.victory()
                return True
        if self.goal and hypot(g.x - self.goal[0], g.z - self.goal[1]) < (
            19 if self.step == 3 else 6
        ):
            if self.mode == "Genesis":
                i = self.step
                if other and not CHAPTERS[i][5]:
                    return False
                if i == 1 and (not c or c.model > 6):
                    return False
                if i == 3 and (not c or c.model != 7):
                    return False
                if i in (5, 8):
                    if not self.hold:
                        self.hold = t + (20 if i == 5 else 25)
                        self.ambush(1)
                    return True
                if i == 6 and not other and g.shots > self.last_shot:
                    self.tell("Nest alerted   /   J to burn")
                    return True
                if i in (9, 11):
                    return False
                self.advance(other)
            elif self.mode in ("Escape", "Blackout", "Co-op"):
                self.count += 1
                if self.mode == "Blackout" and self.count == 1:
                    self.goal = (-870, 202)
                    g.sky_lock = 6.5
                    self.ambush(1)
                elif self.mode == "Co-op" and self.count < 3:
                    self.goal = (870, (-202, 0)[self.count - 1])
                    self.ambush(7)
                else:
                    g.victory()
            else:
                return False
            return True
        if not other and not c:
            for row in list(self.cache):
                x, z, i = row
                if hypot(g.x - x, g.z - z) < 3 and self.crate_in_reach(x, z):
                    supplies = self.leftovers.get(
                        id(row), {k:max(1,round(v*g.supply_factor)) for k,v in (("Scrap",8),("Food",2),("Water",2),("Repair kit",1))}
                    )
                    new_gun = 13 + i % 9 not in g.unlocked
                    g.unlocked.add(13 + i % 9)
                    taken = self.collect(supplies)
                    if any(supplies.values()):
                        self.leftovers[id(row)] = supplies
                        suffix = "Pack full   /   Supplies left in crate"
                    else:
                        _, tracked = self.cache_solids.pop(id(row))
                        nav.remove_tracked(tracked)
                        self.cache.remove(row)
                        self.leftovers.pop(id(row), None)
                        suffix = "Supplies recovered"
                    if new_gun:
                        suffix = GUNS[i % 9][0] + "   /   " + suffix
                    self.tell(suffix)
                    if not taken and not new_gun:
                        return True
                    self.sound("equip")
                    return True
            for p in self.people:
                if (
                    0 < p[3] <= 15
                    and hypot(p[1] - g.x, p[2] - g.z) < 4
                    and g.kit["Bandage"] > 0
                ):
                    p[3] = 72
                    g.kit["Bandage"] -= 1
                    self.tell("Stabilised   /   " + CREW[p[0]])
                    return True
        return False

    def recruit(self, n):
        if any(p[0] == n for p in self.people):
            return "Already in squad"
        self.people.append([n, self.g.x + 2, self.g.z + 2, 100])
        return CREW[n] + " joined"

    def tick(self, dt):
        g = self.g
        t = g.t
        c = g.ride
        if not self.live and g.explore:
            return
        self.maintain(dt)
        if self.live:self.fleet_tick(dt)
        if t >= self.pulse:
            self.pulse = t + 0.26
            self.migrate()
            self.pressure()
        if not self.live:
            return
        self.world_tick(dt)
        if self.vision:
            g.charge = max(0, g.charge - dt * 0.37)
            if not g.charge:
                self.vision = 0
        if self.pet:
            if g.t - self.action_at > 5 and not any(
                a is not self.pet and a.hp and a.dist(g.x, g.z) < 50
                for a in g.local_herd
            ):
                self.ambush(6)
                self.action_at = g.t
            a = self.pet
            a.x, a.z, a.y, a.yaw = g.x, g.z, g.floor, pi - g.pan
            a.speed = 9 * g.walk
            a.age += dt
            a.phase += dt * (2 + a.speed * 1.7)
            if t > self.action_at:
                a.change("run" if g.walk > 0.1 else "idle")
        if self.mode == "Genesis":
            if self.hold:
                if hypot(g.x - self.goal[0], g.z - self.goal[1]) > 31:
                    self.hold = 0
                    self.tell("Left perimeter  /  Return to restart")
                elif t >= self.hold:
                    self.advance()
            elif self.step == 9 and (not self.boss.hp or self.boss.sedated > t):
                self.advance()
            elif (
                self.step == 11
                and c
                and hasattr(c, "wing")
                and c.altitude >= 15
                and g.z < -138
                and abs(g.x - 870) < 62
            ):
                self.finish()
        elif (
            self.mode == "Convoy"
            and c
            and c.model < 7
            and g.z <= -265
            and abs(g.x - 870) < 35
        ) or (
            self.mode == "Last Flight"
            and c
            and hasattr(c, "wing")
            and c.altitude >= 15
            and g.z < -230
            and abs(g.x - 870) < 60
        ):
            g.victory()
        elif self.mode in ("Blackout", "Escape") and t > 180:
            g.result = "lost"
        elif self.mode == "100 Days":
            g.sky_shift = t * (24 / 45 - 1 / 36)
            if t >= 4500:
                g.victory()
        if g.hp < self.last_hp and self.armour > 0:
            saved = min(self.armour, (self.last_hp - g.hp) * 0.52)
            self.armour -= saved
            g.hp += saved
        self.last_hp = g.hp
        if t < self.stim:
            g.stamina = 1.0
        if self.mode == "100 Days" and int((t - dt) / 45) < int(t / 45):
            self.event_at = t
            self.nextraid = t - 22
            if int(t / 45) % 10 == 0 and self.level:
                fieldrules.apply(self,self.level+1)
        if t >= self.npc_at:
            self.npc_at = t + 0.62
            self.support()
            if self.posts or self.frontier or self.incident or self.bases:self.post_tick()
            for row in self.echoes[:]:
                if row[2]<t:self.echoes.remove(row)
                else:
                    for a in g.local_herd:
                        if a.hp and a.dist(*row[:2])<23:
                            a.last=tuple(row[:2]);a.knows=t+2
                    g.sound_at("chirp",*row[:2],.55)
        if t > self.render_at:
            self.render_at = t + 0.12
            self.update_parts()

    def build(self, n):
        g = self.g
        if g.ride or self.chute:
            return "Build on foot"
        x, z = g.x + 4 * sin(g.pan), g.z - 4 * cos(g.pan)
        if len(self.bases) >= 64:
            return "64 structures deployed"
        if (n not in (14,19) and island.ground(x, z) < 0) or any(
            hypot(x - b[1], z - b[2]) < 2.2 for b in self.bases if b[3] > 0
        ):
            return "Find clear ground"
        if not self.spend(3):
            return "Need 3 scrap"
        self.deploy_part(n,x,z)
        self.sound("metalhit")
        return BUILD[n] + " placed"

    def kit(self, i):
        g = self.g
        t = g.t
        if i <= 1:
            self.vision = 0 if self.vision == i + 1 else i + 1
            return GEAR[i] + (" on" if self.vision else " off")
        if i == 7 and not g.ride:
            return "Board a vehicle first"
        if i == 6 and g.ride:
            return "Use grapple on foot"
        if not self.spend(1):
            return "Need 1 scrap"
        if i == 2:
            self.drone = t + 16
        if i == 3:
            g.noise_lures.append(
                (
                    t,
                    g.x,
                    g.floor + 1,
                    g.z,
                    g.x + 24 * sin(g.pan),
                    g.floor + 0.3,
                    g.z - 24 * cos(g.pan),
                    "Decoy",
                )
            )
        if i == 4:
            self.sensor = t + 45
        if i == 5:
            self.armour = 75
        if i == 6:
            for j in range(1, 20):
                x, z = nav.bounds(g.x + sin(g.pan) * 0.72, g.z - cos(g.pan) * 0.72)
                if nav.blocked(
                    g.x,
                    g.floor + 1,
                    g.z,
                    x,
                    nav.surface(x, z) + 1,
                    z,
                    wide=0.35,
                    gone=g.gone,
                ):
                    break
                g.x, g.z, g.floor = x, z, nav.surface(x, z)
        if i == 7:
            g.ride.health = 100
            g.ride.crumple = g.ride.drift = 0.0
            g.ride.lights = True
            g.ride.tyre = False
            g.ride.fuel = g.ride.fuel_capacity
        if i == 8:
            self.stim = t + 26
            g.hp = min(100, g.hp + 30)
        return GEAR[i] + " active"

    def blast(self, x, z, r, y=None):
        g = self.g
        self.sound("bang")
        g.shakes.append((g.t, 3.3))
        ground = nav.surface(x, z)
        y = ground if y is None else max(ground, y)
        g.debris(x, y + 0.3, z, 1.3, False)
        if y - ground < r:
            self.fires.append((x, z, g.t + 1.2))
            self.break_contact(x, z, r, 130)
            if hypot(g.dx - x, g.dz - z) < r:
                g.rex_daze = g.t + 3
        for a in list(g.local_herd):
            d = hypot(a.dist(x, z), a.y - y)
            if d < r:
                a.hurt(g, 300 * (1 - d / r))
        if hypot(hypot(g.x - x, g.z - z), g.floor - y) < r * 0.59 and not g.explore:
            g.wound(20)

    def shot(self, s, p, hits):
        g = self.g
        self.noise_until = g.t + (1 if "Suppressor" in g.fitted else 6)
        if not self.live:
            return
        x, z = float(p[0]), float(p[2])
        if s in (14, 16):
            self.blast(x, z, 7 if s == 14 else 12, float(p[1]))
        if s == 15:
            self.fires.append((x, z, g.t + 4))
            self.fires = self.fires[-18:]
        if s == 18:
            for a in hits:
                if a:
                    a.dazzled = g.t + 7
        if s == 20:
            self.charges.append((x, z))
            self.charges = self.charges[-8:]
        self.shot_packet = [x, z, g.shots]

    def end_event(self):
        if self.event and self.event[0] in (5, 6):
            self.g.weather_override = self.previous_weather
            self.engine_off = 0
        self.event = None

    def supply_site(self):
        g = self.g
        # A free-look camera may be pointed behind the vehicle. Keep the lane
        # clear using the actual heading, including for the Red tide airboat.
        heading = g.ride.yaw if g.ride else g.pan
        s, c = sin(heading), cos(heading)
        moving = g.ride or g.swimming or hypot(g.vx, g.vz) > 0.5
        offsets = (4.4, -4.4, 7, -7) if moving else (0, 4.4, -4.4, 7, -7)
        for distance in (23, 17, 11, -12):
            for offset in offsets:
                x = g.x + distance * s + offset * c
                z = g.z - distance * c + offset * s
                y = nav.surface(x, z)
                if nav.collide(x, z, y, 1.08, gone=g.gone) != (x, z):
                    continue
                if any(v.outside(x, z, 1.1) != (x, z) for v in g.vehicles):
                    continue
                if any(abs(nav.surface(x + dx, z + dz) - y) > 0.45
                       for dx in (-.91, .91) for dz in (-.56, .56)):
                    continue
                return x, z

    def trigger(self, i):
        self.end_event()
        g = self.g
        t = g.t
        x, z = g.x + sin(g.pan) * 23, g.z - cos(g.pan) * 23
        if i in (0, 4, 7):
            site = self.supply_site()
            if site is None:
                return self.tell("No clear landing spot for supplies")
            x, z = site
        self.event = (i, x, z, t + 24)
        if i in (0, 4, 7):
            self.cache.append([x, z, i])
            self.register_crate(self.cache[-1])
            if i != 4:
                self.sound("ui")
        if i == 1:
            g.shakes.extend((t + j * 0.29, 4.0) for j in range(4))
            self.sound("thunder")
            for b in self.bases:
                b[3] = max(1, b[3] - 35) if b[3] else 0
        if i == 2:
            self.ambush(6)
        if i == 3:
            for j in range(8):
                self.fires.append((x + 2 * j - 7, z + sin(j) * 3, t + 22))
        if i in (5, 6):
            self.previous_weather = getattr(g, "weather_override", None)
            g.weather_override = 1
            self.sound("thunder")
        if i == 8 and self.level:
            self.ambush(1)
        return self.tell(EVENTS[i] + "   /   Nearby", 5)

    def break_contact(self, x, z, r, force):
        g = self.g
        for a, b, w, d, _, _, lo, hi, tree, tag in nav.nearby(x, z):
            if (
                tag < 400000
                or tag in g.gone
                or abs(x - a) > r + w
                or abs(z - b) > r + d
            ):
                continue
            if lo > nav.surface(x, z) + 3.3:
                continue
            self.wear[tag] = self.wear.get(tag, 0) + force
            if self.wear[tag] < (28 if tree else 62):
                continue
            g.gone = g.gone.union([tag])
            if tag in arch.breakables:
                k, idx = arch.breakables[tag]
                parts = self.facades.setdefault(k, arch.towns[k].copy())
                for row in idx:
                    parts[row, 1] = -210
            g.debris(a, max(lo, nav.surface(a, b)) + 0.61, b, 0.86, True)
            g.sound_at("metalhit", a, b, 0.82)
            if hypot(g.x - x, g.z - z) < 14:
                g.shakes.append((g.t, 2.8))

    def wreckage(self):
        g = self.g
        if g.explore:
            return
        self.break_contact(g.dx, g.dz, 2.7, 45)
        for a in g.local_herd:
            if (
                a.hp
                and a.kind in ("carno", "allo", "spino", "trike")
                and a.sedated < g.t
                and a.dist(g.x, g.z) < 45
            ):
                self.break_contact(a.x, a.z, 1.83, 21)

    def collect(self, supplies):
        # Apply the same weight limit as the original field pack. If space
        # is tight, keep the scarcer of the two survival resources first.
        g = self.g
        priority = "Water" if g.kit["Water"] <= g.kit["Food"] else "Food"
        items = sorted(
            supplies, key=lambda k: (k not in ("Water", "Food"), k != priority)
        )
        taken = 0
        for name in items:
            count = g.give(name, supplies[name])
            supplies[name] -= count
            taken += count
        return taken

    def at_ground(self, x, z):
        g = self.g
        return not (g.ride and g.ride.airborne) and abs(g.floor - nav.surface(x, z)) < 3

    def span_hit(self, row, animals):
        g = self.g
        i, x, z, _, tag, _ = row
        if tag in g.gone or g.contacts_at.get(tag, -1) > g.t:
            return False
        depth = 2.4 if i == 11 else 4.45
        deck = nav.surface(x, z) + 0.18
        rex = (
            g.rex_sleep < g.t and abs(g.dx - x) <= 2.42 and abs(g.dz - z) <= depth
            and g.bridge_impact("rex", g.speed, g.rex_charging(), g.beastfloor - deck)
        )
        if rex or any(
            abs(a.x - x) <= 2.42 and abs(a.z - z) <= depth
            and g.bridge_impact(a.kind, a.speed, a.mode == "charge", a.y - deck)
            for a in animals
        ):
            g.contacts_at[tag] = g.t + 1.8
            return True
        return False

    def support(self):
        self.wreckage()
        g = self.g
        t = g.t
        c = g.ride
        if t > self.event_at:
            self.event_at = t + 51
            self.trigger(self.event_id % len(EVENTS))
            self.event_id += 1
        if self.event:
            i, x, z, end = self.event
            if t > end:
                self.end_event()
            elif i == 5 and c and c.model < 7:
                c.speed *= 0.89
            elif i == 6 and sin(t * 1.28) > 0.88:
                g.flash = 1
                self.engine_off = t + 0.6
            elif i == 4 and hypot(g.x - x, g.z - z) < 5 and self.at_ground(x, z):
                self.tell(
                    self.recruit(
                        next(
                            (
                                k
                                for k in range(7)
                                if not any(m[0] == k for m in self.people)
                            ),
                            0,
                        )
                    )
                )
                self.event = None
        self.fires = [f for f in self.fires if f[2] > t]
        near = [
            a
            for a in g.local_herd
            if a.hp and a is not self.pet and not getattr(a,"bonded",False) and a.mode != "dead" and a.sedated < t
        ]
        for x, z, end in self.fires:
            for a in near:
                if a.dist(x, z) < 3 and abs(a.y - nav.surface(x, z)) < 3:
                    a.hurt(g, 39)
            if (
                hypot(g.x - x, g.z - z) < 2
                and abs(g.floor - nav.surface(x, z)) < 3
                and not g.explore
            ):
                g.wound(7)

        def shoot(x, y, z, r, power):
            def distance(a):
                return hypot(a.dist(x, z), a.y + 1 - y)

            a = min((a for a in near if a.hp), key=distance, default=None)
            if (
                a
                and distance(a) < r
                and not nav.blocked(x, y, z, a.x, a.y + 1, a.z, gone=g.gone)
            ):
                a.hurt(g, power)
                g.sound_at("automatic", x, z, 0.38)

        if c:
            if "Roof gun" in c.mods:
                shoot(c.x, g.floor + 1.8, c.z, 32, 33)
            if "Scanner" in c.mods:
                self.sensor = t + 3
            if getattr(c, "edition", -1) == 4:
                g.hp = min(100, g.hp + 1)
            if getattr(c, "edition", -1) == 11 and c.speed > 2:
                for a in near:
                    if a.dist(c.x + 4 * sin(c.yaw), c.z - 4 * cos(c.yaw)) < 2:
                        a.hurt(g, 155)
        for m in self.people:
            i, x, z, h = m
            if h <= 0:
                continue
            if not g.explore and not c and any(a.dist(x, z) < 2.7 for a in near):
                m[3] = max(0, h - 5)
            if h <= 15:
                continue
            if not self.guarding and c:
                m[1], m[2] = g.x, g.z
            if hypot(x - g.x, z - g.z) > 32:
                continue
            if i == 0:
                g.hp = min(100, g.hp + 1.4)
                g.bleed = False
            if i == 1 and c:
                c.health = min(100, c.health + 2)
            if i == 2:
                y = g.floor if c and not self.guarding else nav.surface(x, z)
                shoot(x, y + 1.8, z, 24, 42)
            if i == 3 and c and c.model == 8:
                c.fuel = min(c.fuel_capacity, c.fuel + 0.19)
            if i in (4, 6):
                self.sensor = t + 3
            if i == 5:
                for b in self.bases:
                    if b[3] > 0:
                        b[3] = min(150, b[3] + 5)
        generators = [(b[1], b[2]) for b in self.bases if b[0] in (2,15) and b[3] > 0 and t>=self.powerloss]
        for b in self.bases:
            i, x, z, h, tag, last = b
            if not h or hypot(g.x - x, g.z - z) > 96:
                continue
            power = any(hypot(a - x, d - z) < 27 for a, d in generators)
            contacts = [
                a
                for a in near
                if a.dist(x, z) < (4 if i < 2 else 2.6)
                and abs(a.y - nav.surface(x, z)) < 3
            ]
            if i in (11, 14, 19):
                hit = self.span_hit(b, near)
            else:
                hit = contacts or hypot(g.dx - x, g.dz - z) < 4
            if not g.explore and hit and i != 9:
                b[3] = max(0, h - 10)
                if not b[3]:
                    g.gone = g.gone.union([tag])
                    self.sound("metalhit")
                    self.tell(BUILD[i] + " destroyed")
            if i == 9 or (i == 1 and power):
                for a in contacts:
                    a.hurt(g, 55)
                    a.dazzled = t + 2
            if i == 3 and power:
                self.sensor = t + 3
            if i == 4 and power:
                shoot(x, nav.surface(x, z) + 1.8, z, 36, 63)
            if (
                i in (5, 6, 7, 8, 10)
                and hypot(g.x - x, g.z - z) < 12
                and self.at_ground(x, z)
            ):
                if i == 5 and power:
                    g.hp = min(100, g.hp + 3)
                if i == 6 and c and power:
                    c.health = min(100, c.health + 4)
                if i == 7 and t > last + 21:
                    b[5] = t
                    self.collect({"Food": 1, "Water": 1, "Scrap": 1})
                    g.stock[g.weapon] += 3
                if i == 8 and power:
                    g.lamp = True
                    g.charge = 100
                if i == 10 and power and t > last + 24 and not self.event:
                    b[5] = t
                    self.trigger(0)

    def update_parts(self):
        g = self.g
        self.parts = []
        self.actors = []
        put = self.parts.append
        self.world_parts()
        if self.goal:
            x, z = self.goal
            put((x, nav.surface(x, z) + 2.4, z, 0.091, 2.4, 0.091, 10))
        for m in self.people:
            i, x, z, h = m
            if not h:
                continue
            if g.ride and not self.guarding:
                continue
            if not self.guarding and h > 15:
                a = g.pan + (0.67 if i % 2 else -0.67)
                dx = g.x - x - sin(a) * (2.1 + i * 0.47)
                dz = g.z - z + cos(a) * (2.1 + i * 0.47)
                q = min(1, 1.12 / max(0.01, hypot(dx, dz)))
                m[1], m[2] = nav.collide(
                    x + dx * q, z + dz * q, nav.surface(x, z), 0.31, False, g.gone
                )
            y = nav.surface(x, z)
            self.actors.append((x, y, z, 0))
            put((x, y + 2.02, z, 0.09, 0.09, 0.09, 7 if h <= 15 else 10))
        for x, y, z, yaw in self.peers:
            self.actors.append((x, y, z, g.pan - yaw))
        for row in self.cache:
            x, z, k = row
            if hypot(x - g.x, z - g.z) > 130:
                continue
            y = self.register_crate(row)
            put((x, y + 0.47, z, 0.86, 0.47, 0.54, 9))
            put((x, y + 0.94, z, 0.91, 0.09, 0.56, 3))
            put((x, y + 0.49, z + 0.55, 0.22, 0.075, 0.04, 5))
        for x, z in self.charges:
            put((x, nav.surface(x, z) + 0.15, z, 0.15, 0.15, 0.15, 7))
        for i, x, z, h, tag, last in self.bases:
            if not h or hypot(x - g.x, z - g.z) > 165:
                continue
            y = nav.surface(x, z)
            if i>=11:
                self.architecture(i,x,y,z,tag)
                continue
            color = [1, 10, 3, 2, 1, 4, 0, 9, 5, 8, 6][i]
            if i <= 1:
                for j in (-1, 1):
                    put((x + 2.5 * j, y + 1, z, 0.16, 1.2, 0.26, 1))
                for j in range(6):
                    put(
                        (
                            x,
                            y + 0.19 + 0.33 * j,
                            z,
                            2.43,
                            0.16 if not i else 0.035,
                            0.21,
                            color,
                        )
                    )
            elif i == 9:
                for j in range(9):
                    put(
                        (
                            x + j % 3 - 0.9,
                            y + 0.23,
                            z + j // 3 - 0.9,
                            0.09,
                            0.32,
                            0.09,
                            1,
                        )
                    )
            else:
                put((x, y + 0.64, z, 1, 0.64, 1, color))
                put((x, y + 1.33, z, 1.05, 0.07, 1.05, 1))
                if i in (3, 8, 10):
                    put((x, y + 3, z, 0.11, 2, 0.11, 1))
                    put((x, y + 5, z, 1.34 if i == 3 else 0.51, 0.35, 0.68, color))
                if i == 4:
                    put((x, y + 1.61, z - 0.63, 0.21, 0.19, 1.17, 8))
                if i == 5:
                    put((x, y + 0.61, z + 1, 0.09, 0.44, 0.06, 7))
                    put((x, y + 0.61, z + 1, 0.44, 0.09, 0.06, 7))

    def objective(self):
        if self.mode in chronicle.EXTRA:return self.expedition_task()
        g = self.g
        t = g.t
        i = self.step
        if self.mode == "Genesis":
            title, _, _, _, task, choice = CHAPTERS[i]
            top = f"{i + 1:02d}   /   " + title
            lower = ("E   " + task if i != 11 and i != 9 else task) + (
                "    •    J   " + choice if choice else ""
            )
            if self.hold:
                lower = (
                    "Hold the perimeter     /     "
                    + str(math.ceil(self.hold - t))
                    + " s"
                )
            if i == 9 and self.boss:
                lower = f"Subject 17   /   {int(self.boss.hp)} HP    •    F3   Heavy tranquiliser"
            return top, lower
        if self.mode == "100 Days":
            day = min(100, 1 + int(t / 45))
            vital = f"Food {int(g.hunger)}%   •   Water {int(g.thirst)}%"
            warning = "   •   BLEEDING" if g.bleed else ""
            return f"100 Days   /   Day {day}", f"{vital}{warning}   /   I   Pack"
        details = {
            "Expedition": "Explore freely    /    F3   Wildlife, fleet and atlas",
            "Blackout": f"E   Restore both relays    {self.count} / 2    •    {int(180 - t)} s",
            "Safari": f"E   Record a species in view   /   {len(self.photos)} of 5",
            "Convoy": "Drive north through the city and clear the final gate",
            "Last Flight": "Reach the north gate above 15 m   /   Hold W + X",
            "Predator": f"Hunt five animals    /    E   Bite    •    {self.count} of 5",
            "Escape": f"E   Reach the valley    /    {int(180 - t)} s",
            "Co-op": f"E   Recover three beacons    {self.count} / 3    •    Squad {1 + len(self.peers)}",
        }
        return self.mode, details.get(self.mode, "")

    def overlay(self, ui, vp, green, amber, red):
        g = self.g
        t = g.t
        if self.goal:
            x, z = self.goal
            if self.step == 9 and self.boss:
                x, z = self.boss.x, self.boss.z
            ui.waypoint(
                g,
                vp,
                x,
                z,
                nav.surface(x, z)
                + (18 if self.step == 11 or self.mode == "Last Flight" else 2),
                green,
                "",
            )
        near = min(
            self.cache, key=lambda a: hypot(g.x - a[0], g.z - a[1]), default=None
        )
        extra = ""
        if self.event:
            i, x, z, _ = self.event
            extra = EVENTS[i]
            if i in (0, 4, 7):
                ui.waypoint(g, vp, x, z, nav.surface(x, z) + 1.8, amber, "")
        if near:
            x, z, _ = near
            d = hypot(g.x - x, g.z - z)
            if d < 25 and not g.ride:
                ui.waypoint(g, vp, x, z, nav.surface(x, z) + 1.4, amber, "")
                if d < 3 and self.crate_in_reach(x, z):
                    extra = "E   Open supply crate"
        if self.sensor > t or self.vision == 2 or self.drone > t:
            for a in g.local_herd[:18]:
                if a.hp and a.dist(g.x, g.z) < 66:
                    ui.waypoint(g, vp, a.x, a.z, a.y + 1.7, red, "")
        if self.until > t:
            extra = self.message
        if self.mode == "Genesis" and not extra:
            extra = arch.NAMES[CHAPTERS[self.step][1]]
        if self.mode == "Genesis" and t < self.broadcast:
            ui.box(337, 601, 926, 44, (7, 15, 15, 197), 3)
            ui.txt(RADIO[self.step], 800, 623, 18, green, "r", "c")
        if extra:
            ui.txt(extra, 800, 128, 18, green, "b", "c")
        if g.ride:
            c = g.ride
            if hasattr(c, "wing"):
                ui.txt(
                    ("GEAR DOWN" if c.gear else "GEAR UP")
                    + f"     /     THR {int(c.throttle * 100)}%    •    U   Bail out",
                    46,
                    212,
                    16,
                    amber,
                    "b",
                )
            elif getattr(c, "heat", 0) > 0.72:
                ui.txt("ENGINE HOT", 46, 209, 17, red, "b")
        if getattr(g.ride,"edition",-1)==12:railway.hud(self,g.ride,ui,green,amber)
        else:self.fleet_hud(ui,vp,green,amber,red)
        self.field_overlay(ui,vp,green,amber)
        self.world_overlay(ui,vp,green,amber,red)
        ui.txt("F3    FIELD DESK", 1545, 276, 16, amber, "b", "r")


def update_chapter_difficulty(e, previous):
    """Keep chapter retries at the selected level without moving the checkpoint."""
    if e.permadeath or e.mode not in ("Genesis", "Genesis II"):
        return
    try:
        if e.mode == "Genesis II":
            if not e.checkpoint:
                return
            key = chronicle.STORAGE_PREFIX + "3"
            prior = e.checkpoint
            data = json.loads(prior)
            data.update(level=e.level, tuning=e.tuning)
            e.checkpoint = json.dumps(data, separators=(",", ":"))
            if js.localStorage.getItem(key) == prior:
                js.localStorage.setItem(key, e.checkpoint)
        else:
            data = restore()
            if data and data["step"] == e.step and data["level"] == previous:
                data.update(level=e.level, tuning=e.tuning)
                js.localStorage.setItem(SAVE, json.dumps(data))
    except (JsException, AttributeError, ValueError, TypeError):
        e.tell("Difficulty changed for this session only")


def command(game, cmd):
    key = cmd[0]
    if key=="team":
        import teamplay
        return teamplay.sync(getattr(game.g,"exp",None),cmd[1])
    idx = int(cmd[1]) if len(cmd) > 1 and key != "sync" else 0
    if key == "launchDifficulty":
        if 1 <= idx <= 4:
            game.launch_level = idx
        return ""
    if key=="loadworld":
        data=chronicle.read_slot(idx)
        if not data:return "Find a valid save"
        try:return launch(game,data["mode"],data["level"],saved=data)
        except (ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
            game.title()
            return "Find a valid save   /   Cannot restore"
    if key == "launch":
        options=fieldrules.sanitize(cmd[3] if len(cmd)>3 else {})
        level=0 if options["peaceful"] else int(cmd[2])
        return launch(game, MODES[idx], level, tuning=options)
    if key == "resume":
        return launch(game, "Genesis", 1, True)
    g = game.g
    e = getattr(g, "exp", None)
    if key == "pauseDifficulty" and game.mode == "pause":
        if 1 <= idx <= 4:
            if e is None:
                fieldrules.scale(g, idx)
            else:
                previous = e.level
                fieldrules.apply(e, idx)
                if previous != e.level:
                    update_chapter_difficulty(e, previous)
        return getattr(g, "difficulty", game.launch_level)
    if key == "freeze":
        game.held.clear()
        g.firing = g.pending_shot = g.aiming = False
        return ""
    if not e or not e.live or g.result:
        return "" if key == "sync" else "Start an expedition first"
    if key == "sync":
        if e.mode != "Co-op":
            return ""
        e.peers = []
        for pos, progress, shot in cmd[1][:3]:
            e.peers.append(pos)
            if e.count < progress <= 3:
                e.count = progress
                if progress == 3:
                    g.victory()
                else:
                    e.goal = (870, (-202, 0)[progress - 1])
            if shot:
                for a in g.local_herd:
                    if a.hp and a.dist(*shot) < 3:
                        a.hurt(g, 42)
        return json.dumps(
            [[g.x, g.floor, g.z, g.pan], e.count, getattr(e, "shot_packet", None)]
        )
    if g.captured or g.pinned or g.overturn or g.recovery:
        return "Break free first"
    if e.pet and key in ("gun", "vehicle", "crew", "gear", "mod", "build","outfit","biology","faction","drop"):
        return "Start a human mode to use equipment"
    if key=="saveworld":return e.store(idx)
    if key=="recovery":
        if e.mode in ("Ironman","Prehistoric") or e.pet:return "Unavailable in "+e.mode
        return e.recover_vehicle(idx) if 0<=idx<=6 else "Invalid operation"
    if e.mode in ("Ironman","Prehistoric") and key in ("difficulty","vehicle","gun","drop","crew","gear","outfit","faction","event","spawn","incident","biology","build","mod"):
        return "Unavailable in "+e.mode
    if e.mode=="Genesis II" and key in ("drop","difficulty"):
        return "Use the campaign route"
    if key=="retry2" and e.mode=="Genesis II" and not e.permadeath:
        if not e.checkpoint:return "Find a valid save"
        launch(game,e.mode,e.level,saved=json.loads(e.checkpoint))
        return "Chapter restarted"
    if key=="biology":return e.research(idx)
    if key=="faction":return e.diplomacy(idx)
    if key=="outfit":return e.outfit(idx)
    if key=="incident":return e.catastrophe(idx)
    if key == "guard":
        e.guarding = not e.guarding
        return "Holding position" if e.guarding else "Following"
    if key == "checkpoint" and e.mode == "Genesis":
        if e.permadeath:
            return "Permadeath has no checkpoints"
        launch(game, "Genesis", e.level, True)
        return "Chapter restarted"
    if key == "gun":
        code = idx + 13
        if code not in g.unlocked and not e.spend(4):
            return "Need 4 scrap"
        g.unlocked.add(code)
        g.equip(code)
        return field.EXTRA[code][0] + " issued"
    if key == "crew":
        if not any(m[0] == idx for m in e.people) and not e.spend(4):
            return "Need 4 scrap"
        return e.recruit(idx)
    if key == "gear":
        return e.kit(idx)
    if key == "build":
        return e.build(idx)
    if key == "mod":
        return e.mod(idx)
    if key == "spawn":
        e.ambush(idx)
        return e.message
    if key == "event":
        return e.trigger(idx)
    if key == "drop":
        return e.drop(idx)
    if key == "vehicle":
        return e.summon(idx)
    if key == "difficulty":
        if e.mode == "Genesis":
            return "Pause and choose Difficulty"
        if idx not in range(5):return "Invalid difficulty"
        fieldrules.apply(e,idx)
        return LEVELS[idx]
    return ""


def handle(game, code):
    e = getattr(game.g, "exp", None)
    if not e or not e.live or game.mode != "playing":
        return False
    g = game.g
    c = g.ride
    if getattr(c,"edition",-1)==12 and railway.key(e,code):return True
    if e.fleet_key(code):return True
    if code=="KeyP" and not c and not e.pet:
        if not g.swimming:
            if g.interact_field("push"):return True
            if g.enterable():
                g.search_vehicle()
                return True
        e.first_person=not e.first_person
        e.tell("First person" if e.first_person else "Shoulder camera",1)
        return True
    if e.mode=="Prehistoric" and (code.startswith("Digit") or code in ("KeyG","KeyQ")):return True
    if code in ("KeyE", "KeyJ"):
        return e.interact(code == "KeyJ")
    if code == "KeyK" and e.charges:
        for x, z in e.charges:
            e.blast(x, z, 11)
        e.charges.clear()
        return True
    if code == "KeyU" and c and c.model == 8:
        return e.eject()
    if c and hasattr(c, "wing"):
        if code == "KeyP":
            e.cockpit = not e.cockpit
            g.elev = e.plane_pitch(c)
            return True
        if code == "KeyY":
            if c.altitude > 1:
                c.gear = not c.gear
            return True
    return False


def status(game):
    g = game.g
    e = getattr(g, "exp", None)
    d = restore()
    data = {
        "modes": MODES,
        "slots":chronicle.labels(),
        "services":research.SERVICES,
        "outfit":ARMOURY,
        "incidents":outposts.STORMS,
        "factions":outposts.CONTACTS,
        "levels": LEVELS,
        "vehicles": VEHICLES,
        "wildlife": NAMES,
        "mods": MODS,
        "build": BUILD,
        "gear": GEAR,
        "crew": CREW,
        "guns": [v[0] for v in GUNS],
        "events": EVENTS,
        "regions": arch.SITES + [(275, 6, "Fort Sentinel")]+list(arch.EXT_SITES),
        "save": (d["step"] + 1 if d else 0),
    }
    if e and e.mode == "Co-op" and e.count == 3:
        data["completedSquad"] = [g.x, g.floor, g.z, g.pan]
    if e and e.live and not g.result:
        data.update(
            mode=e.mode,
            biology=e.field_status(),
            faction=e.contact and outposts.GROUPS[e.contact[0]] or "No contact within 14 m",
            citizens=e.hires,
            teams=e.friends,
            level=e.level,
            tuning=e.tuning,
            recovery=[bool(getattr(g.ride,k,False)) for k in ("snorkel","waterproof","winch")],
            objective=e.objective(),
            scrap=g.kit["Scrap"],
            loc=[g.x, g.z],
            goal=e.goal,
            vision=e.vision,
            team=[[m[0], m[3]] for m in e.people],
            gun=[i - 13 for i in g.unlocked if i >= 13],
            parts=list(getattr(g.ride, "mods", [])),
            radio=len(e.peers),
        )
    return json.dumps(data)
