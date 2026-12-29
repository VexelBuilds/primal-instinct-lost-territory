"""The Last Signal. Mission data in world coordinates; routes remain walkable."""

from math import hypot, pi, sin
import navigation as nav
from huntpack import breed, mkcar

# Title, radio transmission, approach, objective, objective prompt
STORY = [
    (
        "Broken wing",
        "Mara  /  Pull the cord. Get clear of the burning wing.",
        (870, -748),
        (870, -786),
        "Reach the orange flight recorder",
    ),
    (
        "The passenger list",
        "Mara  /  The engineer is pinned. We have one flare left.",
        (870, -786),
        (879, -805),
        "E  Free Jo    J  Salvage the flight case",
    ),
    (
        "Lights out",
        "Jo  /  Don't stop for the calls. Those aren't birds.",
        (870, -805),
        (870, -851),
        "Escape the pack along the centre road",
    ),
    (
        "Emergency circuit",
        "Dispatch  /  There is only enough current for one district.",
        (870, -851),
        (860, -861),
        "E  Power the hospital    J  Power the armoury",
    ),
    (
        "Ward seven",
        "Mara  /  Use the south doors. Don't leave anyone in the dark.",
        (854, -853),
        (846, -870),
        "E  Evacuate ward    J  Secure the archive",
    ),
    (
        "Thirty metres up",
        "Dispatch  /  East tower. Ride the lift to the roof before it falls.",
        (888, -854),
        (894, -870),
        "E  Use east lift    •    Reach the roof",
    ),
    (
        "Borrowed armour",
        "Jo  /  Their carrier is idling. Get it through the checkpoint.",
        (870, 184),
        (870, 87),
        "E  Board the carrier and drive north",
    ),
    (
        "The crossing",
        "Scout  /  The whole herd is heading for the runway.",
        (870, 87),
        (870, -138),
        "Keep driving north past the stampede",
    ),
    (
        "A cold signal",
        "Mara  /  Swim north. The black box is twelve metres below us.",
        (966, 900),
        (966, 870),
        "Z  Dive to 11 m    •    E  Recover the recording",
    ),
    (
        "Pressure loss",
        "Alarm  /  Hull breached. Leave the sub and swim up.",
        (996, 894),
        (996, 894),
        "E  Escape the sub    •    X  Surface",
    ),
    (
        "The last fence",
        "Dispatch  /  Protect our generator until the relay comes online.",
        (-1740, 35),
        (-1740, 0),
        "E  Start generator    •    Hold for 25 s",
    ),
    (
        "Red trail",
        "Scout  /  Follow the broken branches. We need the animal's tag.",
        (-1740, 20),
        (-1740, -44),
        "Track the wounded apex    •    Sedate or kill",
    ),
    (
        "Sector Zero",
        "Jo  /  That camera is live. The lab has a door on the south wall.",
        (-870, -821),
        (-894, -870),
        "E  Take the access key    J  Cut perimeter power",
    ),
    (
        "Patient zero",
        "Mara  /  The signal called them here. The logs can prove it.",
        (-894, -870),
        (-870, -891),
        "E  Broadcast evidence    J  Prime demolition",
    ),
    (
        "The lock opens",
        "Dispatch  /  The specimen is out. Break contact or put it down.",
        (-870, -891),
        (-870, -788),
        "Reach the southern extraction point",
    ),
    (
        "Ash cloud",
        "Pilot  /  Full throttle north. Climb above the falling rock.",
        (1740, 136),
        (1740, -112),
        "W + X  Fly north above 22 m",
    ),
    (
        "No friends left",
        "Mara  /  The people at the shelter used to hunt us.",
        (0, -1703),
        (-24, -1740),
        "E  Rescue survivors    J  Leave them",
    ),
    (
        "Black harbour",
        "Pilot  /  Swim west to the carrier. Look for the boarding cable.",
        (82, 1740),
        (0, 1740),
        "Reach the carrier    •    E  Board at cable",
    ),
    (
        "All hands",
        "Dispatch  /  We have one launch window. Keep the deck clear.",
        (0, 1740),
        (0, 1706),
        "E  Signal evacuation    •    Defend for 20 s",
    ),
    (
        "The last signal",
        "Mara  /  Whatever you transmit now cannot be recalled.",
        (0, 1720),
        (0, 1740),
        "E  Launch rescue    J  Stay and shape the island",
    ),
]
FINALS = ["Extraction", "Sanctuary", "Extinction", "Genesis", "The Last Survivor"]


class Signal:
    def chapter(self, number):
        g = self.g
        self.step = number
        title, radio, spawn, goal, _ = STORY[number]
        self.boss = None
        self.hold = 0
        self.mission_phase = 0
        self.goal = goal
        self.signal_at = g.t
        self.end_event()
        g.sky_lock = None
        g.weather_override = None
        if not (number == 7 and g.ride and getattr(g.ride, "edition", -1) in (5, 6)):
            self.relocate(*spawn)
        if number == 0:
            self.chute = True
            g.floor += 33
            g.elev = -0.38
            g.shakes.append((g.t, 2.1))
            self.sound("thunder")
        elif number == 2:
            g.sky_lock = 0
            g.grace = g.t + 2
            for x in (-7, 7):
                breed(g, 1, g.x + x, g.z + 14)
        elif number == 3:
            g.sky_lock = 0
        elif number == 4:
            g.sky_lock = 6 if self.choices.get("grid") else 0
            if not self.choices.get("grid"):
                self.ambush(1)
        elif number == 5:
            self.trigger(1)
        elif number == 6:
            if not self.loading:
                mkcar(g, 6, g.x, g.z - 3.8, 0)
        elif number == 7:
            if not g.ride:
                self.summon(6)
            for j in range(7):
                breed(g, 6, 854 + 4 * j, 39 - 4 * j)
            self.trigger(2)
        elif number == 8:
            self.dive_kit = True
            g.enter_water()
            g.lamp = True
            g.charge = 100
        elif number == 9:
            self.summon(15)
            self.scuttle(depth=4)
        elif number == 11:
            self.boss = breed(g, 0, *goal)
            self.boss.hp = min(320, self.boss.hp)
            g.unlocked.add(19)
            g.equip(19)
            if not self.loading:
                g.stock[4] += 6
        elif number == 12:
            g.sky_lock = 0
        elif number == 13:
            if not self.choices.get("key"):
                self.ambush(1)
        elif number == 14:
            self.boss = breed(g, 10, -870, -861)
            if not self.choices.get("key"):
                self.ambush(1)
        elif number == 15:
            c = next(
                (
                    v
                    for v in g.vehicles
                    if getattr(v, "edition", -1) == 0
                    and hypot(v.x - spawn[0], v.z - spawn[1]) < 2
                ),
                None,
            )
            if not c:
                c = mkcar(g, 0, *spawn, 0.0)
            g.board(c)
            g.weather_override = 1
            self.catastrophe(1)
        elif number == 16:
            g.weather_override = 0.86
        elif number == 17:
            g.enter_water()
            g.pan = g.facing = -pi / 2
            self.dive_kit = True
        elif number == 18:
            g.weather_override = 1
            self.ambush(8)
        self.radio_t = g.t + 7.5
        self.tell(title + "   /   " + str(number + 1) + " of 20", 2.2)
        if not self.permadeath and not self.loading:
            self.store(3, chapter=True)

    def resolution(self, other):
        c = self.choices
        alive = any(m[3] > 0 for m in self.people)
        if not alive:
            return 4
        if not other:
            return 0
        if c.get("charges"):
            return 2
        if c.get("archive") and c.get("spared"):
            return 3
        return 1

    def signal_use(self, other):
        g = self.g
        i = self.step
        near = hypot(g.x - self.goal[0], g.z - self.goal[1])
        if i == 17 and near < 29 and not g.ride:
            self.relocate(0, 1740)
            self.chapter(18)
            return True
        if near > 4.5 or g.ride or i not in (0, 1, 3, 4, 8, 10, 12, 13, 16, 18, 19):
            return False
        if i == 0:
            g.kit["Scrap"] += 8
        if i == 1:
            self.choices["jo"] = not other
            if other:
                g.kit["Scrap"] += 20
            else:
                self.recruit(5)
        if i == 3:
            self.choices["grid"] = not other
            if other:
                g.unlocked.add(21)
                g.equip(21)
        if i == 4:
            self.choices["archive"] = other
            if other:
                g.kit["Scrap"] += 12
            else:
                self.recruit(0)
                if self.choices.get("grid"):
                    self.recruit(4)
        if i == 8 and g.dive_depth < 10.5:
            self.tell("Recording below you   /   Hold Z to descend")
            return True
        if i in (10, 18):
            if not self.hold:
                if i == 10:
                    self.core = self.deploy_part(2, g.x + 3, g.z)
                self.hold = g.t + (25 if i == 10 else 20)
                self.ambush(1)
                self.mission_phase = 1
            return True
        if i == 12:
            self.choices["key"] = not other
        if i == 13:
            self.choices["charges"] = other
        if i == 16:
            self.choices["rescued"] = not other
            if not other:
                self.recruit(2)
                self.recruit(3)
            else:
                g.kit["Repair kit"] += 3
        if i == 19:
            self.ending = FINALS[self.resolution(other)]
            self.message = self.ending
            g.victory()
            return True
        self.chapter(i + 1)
        return True

    def signal_tick(self):
        g = self.g
        i = self.step
        if g.result or self.chute:
            return
        near = hypot(g.x - self.goal[0], g.z - self.goal[1])
        c = g.ride
        done = False
        if i == 2:
            done = near < 7
        if (
            i == 5
            and not self.mission_phase
            and not getattr(g, "elevator", None)
            and g.floor > 28
            and near < 17
        ):
            self.trigger(1)
            self.relocate(882, -870, -pi / 2)
            g.floor = 34
            self.chute = True
            self.mission_phase = 1
            self.goal = (881, -870)
            self.tell("Parachute open   /   Land by the west exit", 5)
        elif i == 5 and self.mission_phase:
            done = g.floor < 10 and near < 7
        if i in (6, 7):
            done = (
                c
                and c.model < 7
                and (i == 7 or getattr(c, "edition", -1) in (5, 6))
                and g.z <= self.goal[1] + 6
                and abs(g.x - 870) < 25
            )
        if i == 9:
            done = not c and g.swimming and not g.dive_depth
        if i in (10, 18) and self.hold:
            if i == 10 and not self.core[3]:
                self.hold = 0
                self.tell("Generator lost   /   E to rebuild")
            elif near > 32:
                self.hold = 0
                self.tell("Return to restart the defence")
            elif g.t >= self.hold:
                done = True
            elif self.mission_phase == 1 and self.hold - g.t < 10:
                self.ambush(7)
                self.mission_phase = 2
        if i == 11:
            self.goal = (self.boss.x, self.boss.z)
            done = not self.boss.hp or self.boss.sedated > g.t
            if done:
                self.choices["spared"] = bool(self.boss.hp)
        if i == 14:
            done = near < 8 or not self.boss.hp
        if i == 15:
            done = (
                c
                and hasattr(c, "wing")
                and c.altitude > 22
                and g.z <= -107
                and abs(g.x - 1740) < 110
            )
        if done:
            self.chapter(i + 1)

    def signal_obj(self):
        title, _, _, _, text = STORY[self.step]
        if self.hold:
            text = "Defend the perimeter   /   %d s" % max(
                0, int(self.hold - self.g.t + 1)
            )
        if self.step == 5 and self.mission_phase:
            text = "Descend west to the road"
        if self.step == 19:
            text = (
                "E  "
                + FINALS[self.resolution(False)]
                + "    •    J  "
                + FINALS[self.resolution(True)]
            )
        return f"{self.step + 1:02d} / 20    {title}", text

    def signal_parts(self):
        if self.step <= 2:
            y = nav.surface(870, -786)
            for j in range(19):
                x = 871 + j * 0.36
                z = -784 - j * 1.9
                r = 1.8 if j < 15 else max(0.61, 1.8 - (j - 15) * 0.38)
                self.parts.append((x, y + r * 0.68, z, r, r, 0.96, 4 if j % 6 else 1))
                for d in (-1, 1):
                    self.parts.append((x + d * r, y + 1.5, z, 0.065, 0.35, 0.52, 6))
                if j in (4, 5, 6):
                    self.parts.append((x, y + 1, z, 14, 0.17, 0.96, 1))
                if j in (1, 6, 13):
                    self.parts.append(
                        (
                            x - 1,
                            y + 2,
                            z,
                            0.54,
                            1 + 0.41 * sin(10 * self.g.t + j),
                            0.46,
                            11,
                        )
                    )
        if self.step == 11:
            for j in range(4, 45, 4):
                self.parts.append(
                    (
                        -1740 + sin(j),
                        nav.surface(-1740, -j) + 0.03,
                        -j,
                        0.22,
                        0.04,
                        0.37,
                        7,
                    )
                )
