"""Settlements, field personnel and region-scale incidents."""

from math import sin, cos, hypot, atan2, pi
import navigation as nav
from huntpack import mkcar, breed

BUILDINGS = [
    "Timber floor",
    "Steel roof",
    "Powered gate",
    "Drawbridge",
    "Solar array",
    "Crop beds",
    "Water purifier",
    "Garage",
    "Dock",
    "Helipad",
    "Storm bunker",
    "Animal pen",
    "Sandbag wall",
    "Wire snare",
]
STORMS = [
    "Hurricane",
    "Eruption",
    "Tsunami",
    "Mudslide",
    "Grid failure",
    "Mass migration",
    "Emergency evacuation",
]
GROUPS = [
    "Containment",
    "Scientists",
    "Civilians",
    "Mercenaries",
    "Poachers",
    "Rogue lab",
]
CONTACTS = [
    "Trade provisions",
    "Negotiate truce",
    "Recruit guard",
    "Rescue captive",
    "Hire worker",
    "Call patrol",
    "Assign sentries",
    "Repair settlement",
]
# Faction, location of its field checkpoint
POSTS = [
    (0, 870, -823),
    (1, 879, 866),
    (2, -1730, 5),
    (3, 1749, 19),
    (4, -877, 886),
    (5, -870, -840),
    (2, 8, -1719),
    (0, 5, 1724),
]


class Outposts:
    def setup_posts(self):
        self.incident = None
        self.craters = []
        self.due = 80
        self.cycle = 0
        self.spans = []
        self.friends = [0, 1, 1, -1, -1, -1]
        self.hires = [0, 0]
        self.folk = []
        self.contact = None
        self.powerloss = 0
        self.fire_time = 0
        self.tracers = []
        self.posts = False
        self.convoy = None
        self.repay = 0
        self.bunker = None
        self.last_attack = 0
        self.safegear = 0
        self.shared = set()
        self.enlisted = set()

    def populate_posts(self):
        if self.posts or self.mode in ("Prehistoric", "Predator Evolution"):
            return
        self.posts = True
        for n, x, z in POSTS:
            for d in (-1, 1):
                self.folk.append([n, x + d * 3, z, 100, x + d * 3, z, 0, 0])
        self.convoy = mkcar(self.g, 5, 875, -924, pi)
        self.convoy.patrol = True

    def diplomacy(self, i):
        g = self.g
        if i == 5:
            if self.mode == "Prehistoric":
                return "No radio available"
            if not self.spend(2):
                return "Need 2 scrap"
            self.folk.append([0, g.x + 5, g.z - 4, 100, g.x + 5, g.z - 4, 0, 0])
            return "Containment patrol dispatched"
        if i == 6:
            self.guarding = not self.guarding
            return "Guarding the settlement" if self.guarding else "Follow the squad"
        if i == 7:
            damaged = [
                b
                for b in self.bases
                if 0 < b[3] < 150 and hypot(g.x - b[1], g.z - b[2]) < 25
            ]
            if not damaged:
                return "Find damaged structures"
            if not self.spend(3):
                return "Need 3 scrap"
            for b in damaged:
                b[3] = 150
            return "Repaired %d structures" % len(damaged)
        m = self.nearest(13)
        if m is None:
            return "Find a faction within 13 m"
        n = m[0]
        if i == 1:
            if not self.spend(5):
                return "Need 5 scrap"
            self.friends[n] = 1
            return GROUPS[n] + " truce secured"
        if self.friends[n] < 0 and i != 3:
            return "Negotiate a truce first"
        if i == 0:
            if not self.spend(2):
                return "Need 2 scrap"
            g.kit["Food"] += 2
            g.kit["Water"] += 2
            g.stock[3] += 25
            return "Food, water and a rifle magazine"
        if i == 3:
            if self.friends[n] >= 0 or n in self.enlisted:
                return "Find a hostile checkpoint"
            self.enlisted.add(n)
            self.friends[2] = 1
            self.hires[0] += 1
            g.kit["Scrap"] += 6
            self.ambush(1)
            return "Captive rescued   /   A worker joins"
        if not self.spend(4):
            return "Need 4 scrap"
        m[3] = 0
        self.hires[int(i == 2)] += 1
        if i == 2:
            self.recruit(2)
        return "Guard posted" if i == 2 else "Worker produces scrap near base"

    def nearest(self, r):
        g = self.g
        return min(
            (
                m
                for m in self.folk
                if m[3] and abs(m[1] - g.x) < r and hypot(m[1] - g.x, m[2] - g.z) < r
            ),
            key=lambda m: hypot(m[1] - g.x, m[2] - g.z),
            default=None,
        )

    def deploy_part(self, i, x, z, health=150, last=None):
        g = self.g
        tag = 300000 + len(self.bases)
        row = [i, x, z, health, tag, g.t if last is None else last]
        self.bases.append(row)
        if i in (11, 14, 19):
            self.spans.append(row)
        y = nav.surface(x, z)
        pieces = []
        if i in (0, 1, 13, 23):
            pieces = [(0, 0, 2.5, 0.27, 1.25 if i == 23 else 2.3)]
        elif i in (18, 22):
            pieces = [(-3, 0, 0.18, 3, 2.6), (3, 0, 0.18, 3, 2.6), (0, -3, 3, 0.2, 2.6)]
            if i == 22:
                pieces.extend([(-2, 3, 1, 0.2, 2.4), (2, 3, 1, 0.2, 2.4)])
        elif i in (21,):
            pieces = [
                (-2.6, 0, 0.24, 2.6, 2.7),
                (2.6, 0, 0.24, 2.6, 2.7),
                (0, -2.5, 2.6, 0.22, 2.7),
            ]
        elif i not in (9, 11, 12, 14, 16, 19, 20, 24):
            pieces = [(0, 0, 1, 1, 5 if i == 3 else 1.35)]
        for a, b, w, d, h in pieces:
            nav.add(x + a, z + b, w, d, 0, y, y + h, False, tag, tracked=self.solids)
        return row

    def deck(self, x, z, y, ceiling):
        # Use the same extents as the rendered walkway. Swimmers can pass under it.
        g = self.g
        for i, u, v, h, tag, _ in self.spans:
            if not h or abs(x - u) > 2.42 or abs(z - v) > (2.4 if i == 11 else 4.45):
                continue
            if i == 14 and tag in g.gone:
                continue
            level = nav.surface(u, v)
            if g.submerged and g.floor + 1.78 <= level + 0.1:
                if y == 0:
                    ceiling = min(ceiling, level - 1.78)
            elif g.floor >= level - 1.29:
                y = max(y, level + 0.18)
        return y, ceiling

    def utility(self, other):
        g = self.g
        for b in self.bases:
            i, x, z, h, tag, last = b
            if not h:
                continue
            d = hypot(g.x - x, g.z - z)
            if d > 4.8:
                continue
            if i == 13:
                if not self.powered(x, z):
                    self.tell("Gate offline   /   Build a generator or solar array")
                elif tag in g.gone:
                    g.gone = g.gone.difference([tag])
                    self.tell("Gate closed")
                else:
                    g.gone = g.gone.union([tag])
                    self.tell("Gate open")
                return True
            if i == 14 and d < 4.65 and not g.ride:
                if not self.powered(x, z):
                    self.tell("Connect a generator to raise the drawbridge")
                elif tag in g.gone:
                    g.gone = g.gone.difference([tag])
                    self.tell("Drawbridge lowered")
                else:
                    g.gone = g.gone.union([tag])
                    self.tell("Drawbridge raised")
                self.render_at = 0
                return True
            if i == 21 and not g.ride:
                self.bunker = None if self.bunker else b
                self.tell(
                    "Shelter secured   /   E to leave"
                    if self.bunker
                    else "Shelter open"
                )
                return True
            if i == 20 and not g.ride:
                self.summon(4)
                return True
        return False

    def powered(self, x, z):
        return self.powerloss <= self.g.t and any(
            b[3] and b[0] in (2, 15) and hypot(x - b[1], z - b[2]) < 27
            for b in self.bases
        )

    def catastrophe(self, i):
        g = self.g
        x = g.x + sin(g.pan) * 16
        z = g.z - cos(g.pan) * 16
        self.incident = [i, x, z, g.t + 28]
        self.sound("thunder")
        if i == 4:
            self.powerloss = g.t + 28
            g.lamp = False
        if i == 6:
            self.goal_evac = (x, z)
        if i == 5:
            for j in range(8):
                breed(g, 6, x + j * 1.6 - 6, z + sin(j) * 4)
        if i in (1, 2, 3):
            self.craters.append([x, z, i])
            self.craters = self.craters[-48:]
            self.break_contact(x, z, 8, 95)
            for b in self.bases:
                if hypot(b[1] - x, b[2] - z) < 13:
                    b[3] = max(0, b[3] - 86)
                    if not b[3]:
                        g.gone = g.gone.union([b[4]])
        if i == 1:
            self.fires.extend(
                (x + sin(j * 4) * 6, z + j - 6, g.t + 23) for j in range(12)
            )
        return self.tell(
            STORMS[i] + "   /   " + ("Get to the signal" if i == 6 else "Seek cover"), 4
        )

    def post_tick(self):
        g = self.g
        t = g.t
        if self.bunker and (
            not self.bunker[3] or hypot(self.bunker[1] - g.x, self.bunker[2] - g.z) > 4
        ):
            self.bunker = None
        if self.frontier and t > self.due and self.mode != "Genesis II":
            self.due = t + 100
            self.catastrophe(self.cycle % 7)
            self.cycle += 1
        if self.incident:
            i, x, z, end = self.incident
            d = hypot(g.x - x, g.z - z)
            if t > end:
                self.incident = None
            elif d < 80:
                if i == 6 and d < 5:
                    self.recruit(0)
                    self.incident = None
                    g.kit["Scrap"] += 10
                    self.tell("Evacuation successful")
                if i in (0, 1, 2, 3):
                    g.flash = 1 if i == 0 else 0.24
                    g.shakes.append((t, 1 if i == 0 else 2))
                    if not self.bunker and not g.explore:
                        if i == 0:
                            g.shove = (3 * sin(t), 2 * cos(t))
                        if i == 2 and abs(g.z - z - ((end - t) - 14) * 2) < 5:
                            g.shove = (0, -7)
                            g.wound(8)
                        if i in (1, 3) and d < 6:
                            g.wound(5)
        if g.ride and self.craters and not g.ride.altitude:
            if any(hypot(g.x - x, g.z - z) < 6 for x, z, _ in self.craters):
                g.ride.speed *= 0.55
        if self.convoy and self.convoy in g.vehicles and self.convoy.health:
            car = self.convoy
            if car is g.ride:
                self.convoy = None
            elif abs(g.x - 875) < 120 and abs(g.z + 870) < 150:
                car.z = -870 + 54 * sin(t * 0.15)
                car.yaw = pi if cos(t * 0.15) > 0 else 0
                car.y = nav.surface(car.x, car.z)
        self.contact = self.nearest(14)
        if (
            t > self.repay
            and self.hires[0]
            and any(b[3] and hypot(g.x - b[1], g.z - b[2]) < 28 for b in self.bases)
        ):
            g.kit["Scrap"] += self.hires[0]
            self.repay = t + 18
        for b in self.bases:
            i, x, z, h, tag, last = b
            if i < 11 or not h:
                continue
            d = hypot(g.x - x, g.z - z)
            if d > 52:
                continue
            if (
                i in (16, 17)
                and d < 9
                and t > last + 13
                and (i == 16 or self.powered(x, z))
            ):
                g.kit["Food" if i == 16 else "Water"] += 2
                b[5] = t
            if i == 18 and d < 6 and g.ride and self.powered(x, z):
                g.ride.health = min(100, g.ride.health + 3)
            if i in (22, 24):
                for a in g.local_herd:
                    if a.hp and a.dist(x, z) < (3 if i == 22 else 1.65):
                        a.dazzled = t + 3
                        if i == 24 and not getattr(a, "bonded", False):
                            a.hurt(g, 48)
                            b[3] = 0
                            break
            if self.hires[1] and t > self.last_attack:
                for a in g.local_herd:
                    if a.hp and not getattr(a, "bonded", False) and a.dist(x, z) < 14:
                        a.hurt(g, 28 * self.hires[1])
                        self.last_attack = t + 1.3
                        break
        for m in self.folk:
            n, x, z, h, u, v, cool, panic = m
            if not h or abs(x - g.x) + abs(z - g.z) > 122:
                continue
            y = nav.surface(x, z)
            d = hypot(g.x - x, g.z - z)
            hostile = self.friends[n] < 0
            animal = min(
                (
                    a
                    for a in g.local_herd
                    if a.hp
                    and not getattr(a, "bonded", False)
                    and a is not self.pet
                    and a.dist(x, z) < 17
                ),
                key=lambda a: a.dist(x, z),
                default=None,
            )
            if animal and animal.dist(x, z) < 3 and animal.sedated < t:
                m[3] = max(0, h - 17)
                m[7] = t + 3
            if not g.explore and not self.bunker and t > cool:
                if animal and not nav.blocked(
                    x, y + 1, z, animal.x, animal.y + 1, animal.z, gone=g.gone
                ):
                    animal.hurt(g, 24)
                    m[6] = t + 1.8
                    self.tracers.append(
                        (x, y + 1.35, z, animal.x, animal.y + 1, animal.z, t)
                    )
                    g.sound_at("automatic", x, z, 0.4)
                elif (
                    hostile
                    and 0.1 < d < 32
                    and not g.submerged
                    and t > g.grace
                    and not nav.blocked(
                        x, y + 1.45, z, g.x, g.floor + 1.2, g.z, gone=g.gone
                    )
                ):
                    m[6] = t + 2.2
                    g.sound_at("automatic", x, z, 0.46)
                    self.tracers.append((x, y + 1.35, z, g.x, g.floor + 1.2, g.z, t))
                    if not g.ride:
                        g.wound(4 if g.challenge_rank < 3 else 7)
                    else:
                        g.ride.health = max(0, g.ride.health - 2)
            dx, dz = u + 4 * sin(0.45 * t + n) - x, v + 6 * cos(0.42 * t + u) - z
            if hostile and 6 < d < 25:
                dx, dz = g.x - x, g.z - z
            if m[7] > t and animal:
                dx, dz = x - animal.x, z - animal.z
            size = max(1, hypot(dx, dz))
            a, b = nav.collide(x + dx / size, z + dz / size, y, 0.36, False, g.gone)
            if nav.surface(a, b) > 0:
                m[1:3] = [a, b]

    def post_parts(self):
        g = self.g
        put = self.parts.append
        for m in self.folk:
            n, x, z, h = m[:4]
            if not h or hypot(x - g.x, z - g.z) > 70:
                continue
            y = nav.surface(x, z)
            self.actors.append((x, y, z, atan2(x - g.x, g.z - z), n + 1))
            put((x, y + 2.05, z, 0.09, 0.08, 0.09, 7 if self.friends[n] < 0 else 10))
        self.tracers = [r for r in self.tracers if g.t - r[-1] < 0.22]
        for x, y, z, a, b, c, t in self.tracers:
            for j in range(22):
                k = j / 22
                put(
                    (
                        x + (a - x) * k,
                        y + (b - y) * k,
                        z + (c - z) * k,
                        0.033,
                        0.024,
                        0.033,
                        5,
                    )
                )
        for x, z, i in self.craters:
            if hypot(g.x - x, g.z - z) > 90:
                continue
            for j in range(23):
                a = x + sin(j * 7) * 5
                b = z + cos(j * 13) * 4
                put(
                    (
                        a,
                        nav.surface(a, b),
                        b,
                        0.45,
                        0.23 + sin(j) * 0.16,
                        0.54,
                        2 if i == 3 else 8,
                    )
                )
        if self.incident:
            i, x, z, end = self.incident
            if i == 2:
                y = nav.surface(x, z)
                front = z + (end - g.t - 14) * 2
                for j in range(-52, 53):
                    a = x + j * 0.64
                    wave = 0.49 * sin(j * 0.4 + g.t * 2.5) + 0.35 * sin(j * 0.7 + g.t)
                    crest = 2.46 + 0.53 * wave
                    b = front + wave
                    put((a, y + 0.43, b + 0.49, 0.33, crest - 0.4, 1.23, 21))
                    put(
                        (
                            a,
                            y + crest - 0.06,
                            b - 0.63,
                            0.35,
                            0.18 + 0.07 * wave,
                            0.35,
                            22,
                        )
                    )
                    put((a, y + 0.18, b + 1.9, 0.33, 0.44, 1.61, 21))
                    t = (j * 0.36 + g.t * 1.58) % 1
                    put(
                        (
                            a,
                            y + crest + 2.93 * t * (1.0 - t),
                            b - 0.77 - 1.7 * t,
                            0.05,
                            0.13,
                            0.076,
                            22,
                        )
                    )
            if i == 6:
                put((x, nav.surface(x, z) + 3, z, 0.2, 3, 0.2, 10))
            if i in (0, 1):
                for j in range(78):
                    t = (g.t * 0.56 + j * 0.618) % 1
                    a = j * 2.4 + g.t * 4
                    r = 3 + 14 * t
                    put(
                        (
                            x + r * cos(a),
                            nav.surface(x, z) + t * 17,
                            z + r * sin(a),
                            0.14,
                            0.27,
                            0.14,
                            11 if i == 1 else 1,
                        )
                    )

    def architecture(self, i, x, y, z, tag):
        put = self.parts.append

        def box(u, v, w, a, b, c, k=2):
            put((x + u, y + v, z + w, a, b, c, k))

        if i == 14 and tag in self.g.gone:
            for side in (-1, 1):
                for j in range(-5, 6):
                    box(j * 0.44, 2.23, 4.35 * side, 0.21, 2.23, 0.096)
                box(0, 4.35, 4.35 * side, 2.42, 0.11, 0.12, 14)
            return
        if i in (11, 12, 14, 19, 20):
            h = 3 if i == 12 else 0.09
            for j in range(-5, 6):
                box(
                    j * 0.44,
                    h,
                    0,
                    0.21,
                    0.09,
                    4.45 if i in (14, 19) else 2.4,
                    1 if i in (12, 20) else 2,
                )
            if i == 20:
                for j in (-1, 1):
                    box(j, 0.21, 0, 0.16, 0.02, 1.45, 4)
                box(0, 0.21, 0, 0.86, 0.02, 0.16, 4)
            if i in (14, 19):
                for side in (-2.3, 2.3):
                    for a in (-4, 0, 4):
                        box(side, 0.05, a, 0.12, 1.13, 0.12, 1)
                    box(side, 0.95, 0, 0.05, 0.04, 4, 4)
        elif i in (13, 23):
            h = 1.18 if i == 23 else 2.2
            if tag in self.g.gone:
                h += 2.62
            for j in range(9):
                box(0, h - 0.125 - j * 0.245, 0, 2.53, 0.115, 0.22, 1 if i == 13 else 9)
            for j in (-2.6, 2.6):
                box(j, 1.45, 0, 0.17, 1.51, 0.28, 1)
            if i == 13:
                box(0, h - 0.36, 0.235, 2.4, 0.086, 0.05, 5)
        elif i in (18, 21, 22):
            for d in (-2.9, 2.9):
                for j in range(-3, 4):
                    box(d, 1.28, j, 0.14, 1.3, 0.1, 1)
                for j in range(6):
                    box(d, 0.22 + j * 0.45, 0, 0.11, 0.062 if i == 22 else 0.225, 3, 1)
            for j in range(6):
                box(0, 0.22 + j * 0.45, -3, 3, 0.065 if i == 22 else 0.226, 0.12, 1)
            if i != 22:
                box(0, 2.64, 0, 3.16, 0.14, 3.2, 0)
            box(0, 2.44, 2.84, 1.54, 0.07, 0.16, 5)
        elif i == 15:
            box(0, 0.9, 0, 0.08, 0.9, 0.08, 1)
            for a in (-1, 1):
                for b in (-1, 0, 1):
                    box(a * 0.53, 1.65, b * 0.73, 0.51, 0.05, 0.35, 6)
        elif i == 16:
            box(0, 0.14, 0, 1.5, 0.14, 1.4)
            for j in range(16):
                box(j % 4 * 0.63 - 1, 0.4, j // 4 * 0.63 - 1, 0.14, 0.29, 0.12, 9)
        elif i == 17:
            box(0, 0.7, 0, 0.81, 0.7, 0.85, 6)
            for j in (-1, 1):
                box(0, 0.7, j * 0.76, 0.85, 0.088, 0.1, 1)
            box(0.83, 0.92, 0, 0.12, 0.12, 0.16, 10)
        elif i == 24:
            for d in (-1, 1):
                box(d, 0.24, 0, 0.08, 0.28, 0.08)
            box(0, 0.31, 0, 1, 0.024, 0.025, 8)
