"""Optional campaign systems. All new time-based mechanics advance on simulation time."""

from math import hypot
import arch
import navigation as nav
import fieldrules
from huntpack import breed
from chronicle import Chronicle, EXTRA
from outposts import Outposts, GROUPS, STORMS
from lastsignal import Signal, STORY

ARMOURY = [
    "Scope",
    "Suppressor",
    "Magazine",
    "Machete",
    "Standard load",
    "Heavy rounds",
    "Subsonic rounds",
    "Tracer rounds",
    "Inspect weapon",
    "Recurve bow",
    "Bear trap",
    "Noise trap",
]
WRECKS = [(966, 870), (82, 1740), (996, 894)]
BEACONS = [(870, -886), (-870, -850), (-1740, -25)]
ESCAPE = [(870, -867), (846, -870), (870, -966)]


class Extinction(Signal, Chronicle, Outposts):
    def prepare_world(self):
        self.setup_posts()
        self.first_person = False
        self.ammo = 0
        self.upgrades = []
        self.loading = False
        self.checkpoint = None
        self.inspect_until = 0
        self.frontier = self.mode in EXTRA
        self.dive_kit = False
        self.progress_at = 0
        self.scars = []
        self.arrows = []
        self.echoes = []
        self.mission_phase = 0
        self.radio_t = 0
        self.waves = 0
        self.shot_packet = None
        self.last_dive = 0

    def start_predator(self):
        g = self.g
        self.pet = breed(g, 1, g.x, g.z)
        g.mask_body = True
        self.ambush(6)

    def start_world(self):
        g = self.g
        m = self.mode
        self.populate_posts()
        if m == "Genesis II":
            self.chapter(0)
        if m == "1000 Days":
            self.drop(18)
            g.needs = True
            g.kit.update({"Food": 24, "Water": 24})
        if m == "Kingdom":
            self.drop(18)
            g.kit["Scrap"] = 60
            self.goal = (-1740, 0)
        if m in ("Prehistoric", "Predator Evolution"):
            self.drop(20)
            if m == "Predator Evolution":
                self.start_predator()
            else:
                g.needs = True
                g.unlocked = {12}
                g.equip(12)
                g.gear = {"Machete"}
                g.kit["Food"] = g.kit["Water"] = 8
                g.stock[2] = 60
                self.goal = (-890, 870)
                self.cache = []
        if m == "Deep Blue":
            self.summon(15)
            self.dive_kit = True
            self.goal = WRECKS[0]
        if m == "Outbreak":
            self.relocate(870, -792)
            self.goal = ESCAPE[0]
            self.ambush(1)
            self.trigger(1)
        if m == "Ironman":
            self.drop(16)
            self.goal = (0, -1890)
            g.needs = True
            g.explore = False
        if m == "Multiplayer":
            self.drop(13)
            self.goal = BEACONS[0]
            g.kit["Scrap"] = 45

    def expedition_task(self):
        g = self.g
        m = self.mode
        if m == "Genesis II":
            return self.signal_obj()
        if m == "Predator Evolution":
            return (
                f"Growth   /   {self.count} of 10 hunts",
                "Left click to bite   •   " + self.field_status(),
            )
        if m == "Kingdom":
            if self.hold:
                return (
                    "Kingdom",
                    f"Hold the settlement    /    {max(0, int(self.hold - g.t))} s",
                )
            return (
                "Kingdom",
                f"F3   Camp   /   {self.infrastructure()} of 5 facilities    •    Recruit a guard",
            )
        if m == "1000 Days":
            return (
                f"Day {min(1000, 1 + int(g.t // 45))} / 1000",
                f"Food {int(g.hunger)}%    Water {int(g.thirst)}%    •    F3   Saves",
            )
        if m == "Prehistoric":
            return "Prehistoric", [
                "E   Find the nest",
                "Hunt and survive three days   •   Bow and blade",
                "E   Return to the nest",
            ][self.mission_phase]
        if m == "Deep Blue":
            return "Deep Blue   /   " + str(min(3, self.count + 1)) + " of 3", [
                "Dive to the wreck at 11 m   /   E  Scan",
                "Atlas   •   Dead Fleet   /   Dive to 7 m and scan",
                "Fleet   •   Sub   /   Scan trench below 8 m",
            ][min(self.count, 2)]
        if m == "Outbreak":
            return "Outbreak   /   " + str(max(0, int(240 - g.t))) + " s", [
                "E   Restore power",
                "E   Enter the hospital and rescue Mara",
                "E   Extract at north barricade",
            ][min(2, self.count)]
        if m == "Ironman":
            return (
                "Ironman   /   One life",
                "E   Reach the frozen relay without air support",
            )
        if m == "Multiplayer":
            return (
                f"Recovery   /   {len(self.peers) + 1} players",
                f"Team beacons   {len(self.shared)}/3    •    E   Recover    /    F3   Atlas",
            )

    def infrastructure(self):
        built = {b[0] for b in self.bases if b[3] and hypot(b[1] + 1740, b[2]) < 50}
        return sum(
            bool(built & group)
            for group in ({2, 15}, {0, 1, 13, 23}, {3, 4}, {16}, {17})
        )

    def mission_action(self, other):
        g = self.g
        m = self.mode
        if m == "Predator Evolution":
            return self.evolve_bite()
        if m == "Genesis II" and self.signal_use(other):
            return True
        if self.goal and hypot(g.x - self.goal[0], g.z - self.goal[1]) < 5:
            if m == "Deep Blue":
                d = getattr(g.ride, "depth", 0) if g.ride else g.dive_depth
                if d < (11, 7, 8)[self.count]:
                    self.tell("Go deeper   /   Hold Z")
                    return True
                self.count += 1
                if self.count == 3:
                    g.victory()
                else:
                    self.goal = WRECKS[self.count]
                    self.tell("Recording recovered   /   Atlas unlocked")
                    g.kit["Scrap"] += 8
                return True
            if m == "Prehistoric":
                if self.mission_phase == 0:
                    self.mission_phase = 1
                    self.ambush(6)
                elif self.mission_phase == 2:
                    g.victory()
                return True
            if m == "Ironman" and not g.ride:
                g.victory()
                return True
            if m == "Outbreak" and not g.ride:
                self.count += 1
                if self.count == 3:
                    g.victory()
                else:
                    self.goal = ESCAPE[self.count]
                    self.ambush(1)
                    if self.count == 2:
                        self.recruit(0)
                return True
            if m == "Multiplayer":
                if not self.peers:
                    self.tell("A second player must join Multiplayer")
                    return True
                self.shared.add(BEACONS.index(tuple(self.goal)))
                self.set_beacon()
                return True
        return False

    def set_beacon(self):
        self.count = len(self.shared)
        self.goal = next(
            (p for i, p in enumerate(BEACONS) if i not in self.shared), None
        )
        if self.goal is None:
            self.g.victory()

    def world_tick(self, dt):
        g = self.g
        m = self.mode
        arch.ext_tick(g, dt)
        if m == "Genesis II":
            self.signal_tick()
        elif m == "1000 Days":
            g.sky_shift = g.t * (24 / 45 - 1 / 36)
            if g.t >= 45000:
                g.victory()
            if int(g.t / 45) > int((g.t - dt) / 45):
                self.event_at = g.t
                if 0 < self.level < 4 and int(g.t / 45) % 100 == 0:
                    fieldrules.apply(self,self.level+1)
        elif m == "Outbreak" and g.t > 240:
            g.result = "lost"
        elif m == "Prehistoric":
            g.sky_shift = g.t * (24 / 45 - 1 / 36)
            if self.mission_phase == 1 and g.t >= 135 and self.count:
                self.mission_phase = 2
            if g.weapon != 2 or g.variants.get(2) != 12:
                g.equip(12)
        elif m == "Kingdom":
            if (
                self.infrastructure() < 5
                or not self.hires[1]
                or hypot(g.x + 1740, g.z) > 54
            ):
                self.hold = 0
            elif not self.hold:
                self.hold = g.t + 60
                self.waves = 0
            elif g.t >= self.hold:
                g.victory()
            elif self.hold - g.t < 60 - 18 * self.waves:
                self.ambush((1, 7, 0, 8)[min(3, self.waves)])
                self.waves += 1
        if self.arrows:
            self.advance_arrows(dt)
        if not self.posts and g.t >= self.progress_at:
            self.progress_at = g.t + 1.5
            if min(abs(g.x - x) + abs(g.z - z) for x, z, _ in arch.EXT_SITES) < 340:
                self.populate_posts()

    def outfit(self, i):
        g = self.g
        label = ARMOURY[i]
        if i < 4:
            if label not in g.gear and not self.spend(2):
                return "Need 2 scrap"
            g.gear.add(label)
            g.switch_tool(label)
            return label + (" equipped" if label in g.fitted or i == 3 else " removed")
        if i <= 7:
            if i != 4 and not self.spend(1):
                return "Need 1 scrap"
            self.ammo = i - 4
            return label + " selected"
        if i == 8:
            self.inspect_until = g.t + 4
            g.aiming = False
            return self.tell("Inspecting   /   " + g.weapon_name(g.weapon), 4)
        if i == 9:
            if 12 not in g.unlocked and not self.spend(3):
                return "Need 3 scrap"
            g.unlocked.add(12)
            g.equip(12)
            g.stock[2] += 6
            return "Bow equipped   /   Aim above distant targets"
        if i == 10:
            return self.build(24)
        if not self.spend(1):
            return "Need 1 scrap"
        self.echoes.append([g.x, g.z, g.t + 22])
        return "Acoustic trap set"

    def arrow(self, origin, direction):
        self.arrows.append([list(origin), [float(d) * 52 for d in direction], self.g.t])
        return origin + direction * 6

    def advance_arrows(self, dt):
        g = self.g
        for item in self.arrows[:]:
            p, v, start = item
            v[1] -= 9.81 * dt
            n = max(1, int(dt * 180))
            for _ in range(n):
                q = [a + b * dt / n for a, b in zip(p, v)]
                if g.t > start + 3 or q[1] < 0 or nav.blocked(*p, *q, gone=g.gone):
                    break
                p[:] = q
                if any(
                    self.arrow_hit(a, q)
                    for a in g.local_herd
                    if a.hp and a is not self.pet and a.dist(q[0], q[2]) < 1.3
                ):
                    break
            else:
                continue
            self.arrows.remove(item)

    def arrow_hit(self, a, q):
        if not -0.2 <= q[1] - a.y < 3:
            return False
        g = self.g
        a.hurt(g, 152)
        g.confirm = getattr(a, "breed", a.kind)
        g.hitmark = g.t
        if not a.hp:
            self.count += int(self.mode == "Prehistoric")
            if self.mode == "Prehistoric":
                g.kit["Food"] += 3
        return True

    def world_parts(self):
        if self.mode == "Genesis II":
            self.signal_parts()
        if self.posts or self.incident or self.craters:
            self.post_parts()
        for x, z, _ in self.echoes:
            self.parts.append((x, nav.surface(x, z) + 0.33, z, 0.14, 0.32, 0.14, 5))
        for (x, y, z), v, t in self.arrows:
            self.parts.append((x, y, z, 0.04, 0.04, 0.13, 4))
        if self.mode == "Deep Blue" and self.goal:
            x, z = self.goal
            self.parts.append(
                (x, -(11, 7, 8)[min(2, self.count)], z, 0.28, 0.31, 0.3, 10)
            )
        if self.inside_city():
            # A running emergency beacon on the side facing the oncoming player.
            for j in range(4):
                self.parts.append((866 + j * 3, 5, -969, 0.88, 1, 0.35, 3))
                self.parts.append(
                    (
                        866 + j * 3,
                        6,
                        -969,
                        0.12,
                        0.15,
                        0.12,
                        11 if int(self.g.t * 4) % 2 else 1,
                    )
                )

    def inside_city(self):
        return self.mode == "Outbreak" and abs(self.g.z + 966) < 130

    def world_overlay(self, ui, vp, green, amber, red):
        g = self.g
        if self.mode == "Genesis II" and g.t < self.radio_t:
            ui.box(292, 600, 1016, 44, (7, 15, 15, 205), 3)
            ui.txt(STORY[self.step][1], 800, 622, 18, green, "b", "c")
        if self.incident:
            i, x, z, end = self.incident
            ui.txt(
                STORMS[i].upper() + f"    /    {max(0, int(end - g.t))} s",
                800,
                174,
                18,
                amber,
                "b",
                "c",
            )
            if i == 6:
                ui.waypoint(g, vp, x, z, nav.surface(x, z) + 2, amber, "")
        if self.contact and self.contact[3]:
            n = self.contact[0]
            ui.txt(
                GROUPS[n] + "   /   F3   Factions",
                1545,
                354,
                16,
                red if self.friends[n] < 0 else green,
                "b",
                "r",
            )
        if self.inspect_until > g.t:
            ui.box(520, 506, 560, 62, (5, 12, 12, 213), 4)
            ui.txt(
                g.weapon_name(g.weapon) + "   /   " + ARMOURY[4 + self.ammo],
                800,
                524,
                19,
                amber,
                "b",
                "c",
            )
            ui.txt(
                "   •   ".join(sorted(g.fitted)) or "Factory fittings",
                800,
                550,
                17,
                green,
                "b",
                "c",
            )
        if self.ammo:
            ui.txt(ARMOURY[self.ammo + 4].upper(), 1265, 735, 14, amber, "b")
