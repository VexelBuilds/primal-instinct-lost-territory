"""Perception and tactics of the quarry predator.

Only sight, the propagation of a sound event and a close sniff can supply a
new location. Search paths are constructed from that evidence, independent
of the player's current position. All times are measured in simulation seconds.
"""

from math import atan2, cos, exp, hypot, pi, sin

import awareness
import land
import navigation as nav
import wallguard as walls
from geometry import bell, ease
from structures import FENCE, LOOKOUT, TOWER

BURN = 5.1
FLIGHT = 0.81


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def damp(x, y, k, dt):
    return x + (y - x) * (1.0 - exp(-k * dt))


def limit(a, b):
    return max(-b, min(b, a))


def toward(angle, goal, rate):
    return angle + limit((goal - angle + pi) % (2 * pi) - pi, rate)


PATROL = (
    (-6.0, -18.0),
    (6.0, -10.0),
    (17.0, -3.0),
    (29.0, 8.0),
    (24.0, 20.0),
    (8.0, 13.0),
    (1.0, 20.0),
    (-11.0, 25.0),
    (-25.0, 18.0),
    (-32.0, 2.0),
    (-24.0, -16.0),
    (-17.0, -25.0),
    (-5.0, -9.0),
    (6.0, 2.0),
    (9.0, -20.0),
)
# At walking speed. A full stride on steel transmits much farther than a
# carefully placed step on soft loam. Spray at the north falls masks weak sounds.
RADIUS = {
    "soil": 14.0,
    "walk": 21.0,
    "steel": 27.0,
    "roll": 27.0,
    "drop": 34.0,
    "lever": 25.0,
    "climb": 31.0,
    "engine": 72.0,
}


class Hunter:
    def init_hunt(self):
        self.destroyed = {}
        self.contacts = {}
        self.rattle = {}
        self.gone = frozenset()
        self.last_breach = self.drop_at = self.dropped = self.fall_hit = -100.0
        self.tower_until = -100.0
        self.breach = None
        self.hammered = False
        self.ram = -1.0
        self.listen = self.focus = 0.0
        self.heard_at = self.noise_at = self.next_huff = self.exposed_until = -100.0
        self.noise = self.heard_count = 0
        self.last_heard = None
        self.noise_kind = ""
        self.track_vector = (0.0, 0.0)
        self.search_index = 0
        self.checks = []
        self.clue = (0.0, 0.0)
        self.closed_at = None
        self.jungle = False
        self.wary_until = -1.0
        self.think_at = 0.0
        self.foot_count = 0
        self.patrol_origin = (0.,0.)
        self.notice_until = self.flare_stamp = -1000.
        self.wary = 0
        self.predator_tracks = []
        self.print_step = -1
        self.flight_birds = None
        self.birds_ready = 0.
        self.forest_steps = []
        self.stuck = 0.0
        self.motion_x = self.motion_z = 0.0
        self.occluded = False
        self.ground_seen = True
        self.watching_tower = False
        self.ram_point = None
        self.last_probe = -1.0
        self.search_from_sound = False

    def forest_start(self):
        self.jungle = True
        self.first = False
        self.x, self.z = 1.0, 27.25
        self.floor = nav.surface(self.x, self.z)
        self.dx, self.dz = 0.0, 12.1
        self.yaw = self.head = -2.12
        self.beastfloor = nav.surface(self.dx, self.dz)
        self.pan = self.facing = -0.10
        self.elev = -0.188
        self.orbit = self.distance_goal = 4.3
        self.low = True
        self.crouch = 1.0
        self.patrol_index = 7
        self.aware = self.sees = self.ground_seen = False
        self.last_spotted = -100.0
        self.next("patrol")

    def positional(self, name, gain=1.0, where=None):
        x, z = (self.dx, self.dz) if where is None else where
        x -= self.x
        z -= self.z
        d = max(0.01, hypot(x, z))
        pan = 0.88 * (x * cos(self.pan) + z * sin(self.pan)) / max(4.0, d)
        self.audio.play(name, pan=pan, gain=gain * clamp(16.0 / max(d, 1.0), 0.14, 1.0))

    def on_tower(self):
        return TOWER not in self.gone and (
            bool(self.climb and self.climb[4] < 7)
            or (
                abs(self.floor - LOOKOUT[5]) < 0.12
                and nav.on(LOOKOUT, self.x, self.z, 0.22)
            )
        )

    def noise_event(self, kind):
        scale = 1.0
        if kind in ("walk", "soil", "steel"):
            scale = 0.22 if self.low else (1.97 if self.running else 1.0)
        radius = RADIUS[kind] * scale * awareness.radius(self)**.68
        self.noise_at = self.t
        self.noise = min(1.0, radius / 36.0)
        if self.wilds and not (self.explore or self.wild_hidden or self.t < self.grace):
            for a in self.local_herd:
                if (
                    a.hp
                    and a.kind
                    in ("deinon", "compy", "raptor", "dilo", "allo", "carno", "spino")
                    and not a.seen
                    and a.sedated < self.t
                    and a.dist(self.x, self.z) < radius * 0.7
                ):
                    a.last = (self.x, self.z)
                    a.knows = max(a.knows,self.t+min(8.,awareness.persistence(self)*.25))
                    a.gaze = atan2(self.x-a.x,self.z-a.z)
                    a.look_until = self.t+.95
        if (
            self.explore
            or self.state == "huntflare"
            or self.wild_hidden
            or self.t < self.rex_sleep
        ):
            return
        # Coverage muffles, but doesn't erase, the impulse.
        if nav.blocked(
            self.dx,
            self.beastfloor + 2.4,
            self.dz,
            self.x,
            self.floor + 0.48,
            self.z,
            not self.broken,
            gone=self.gone,
        ):
            radius *= 0.75
        radius *= 1.0 - 0.33 * ease(-self.z, 24.0, 36.0)
        radius *= 1.0 - 0.18 * ease(abs(self.x), 17.0, 33.0)
        if self.state in ("roar", "ram", "snap"):
            radius *= 0.5
        dist = hypot(self.distance, self.floor - self.beastfloor)
        if dist > radius:
            return
        self.heard_at = self.t
        self.heard_count += 1
        self.noise_kind = kind
        # A distant transient gives a coarse direction. Do not read the
        # survivor's position between individual footfalls.
        error = min(3.35, 0.062 * dist + 0.91 * (dist / radius) ** 2)
        phi = self.heard_count * 2.13 + self.t * 0.43
        self.last_heard = nav.bounds(
            self.x + error * cos(phi), self.z + error * sin(phi)
        )
        if self.on_tower() and kind in ("climb", "steel"):
            self.tower_until = self.t + 16.0
        if (
            self.ground_seen
            or self.state in ("snap", "ram", "breach", "rushcar", "recoilcar")
            or (self.state == "charge" and self.locked)
        ):
            return
        if self.state not in ("listen", "track") and self.t > self.next_huff:
            self.next("listen")
            self.next_huff = self.t + 3.7
            self.positional("huff", 0.88)
        elif self.state in ("patrol", "search"):
            self.next("track")
        self.clue = self.last_heard
        self.search_from_sound = True

    def senses(self):
        self.cover = not self.ride and not self.climb and nav.in_bush(self.x, self.z)
        self.high = self.floor > nav.surface(self.x, self.z) + 2.85 or bool(self.climb)
        sense_radius=awareness.radius(self)
        self.occluded = self.distance > 57*sense_radius or nav.blocked(
            self.dx,
            self.beastfloor + 3.53,
            self.dz,
            self.x,
            self.floor + 1.46 - 0.67 * self.crouch,
            self.z,
            not self.broken,
            gone=self.gone,
        )
        concealed = self.cover and self.crouch > 0.55
        was_visible = self.sees
        blind = self.wild_hidden or self.t < max(self.rex_sleep, self.rex_flash)
        # Sniffing can expose someone who stayed right under the muzzle.
        if (
            concealed
            and not blind
            and self.state == "search"
            and self.sniff > 0.52
            and not self.occluded
        ):
            nose = hypot(
                self.dx + 5.03 * sin(self.head) - self.x,
                self.dz + 5.03 * cos(self.head) - self.z,
            )
            if nose < 1.22 and self.t - max(self.heard_at, self.last_spotted) < 10.5:
                if self.t >= self.exposed_until:
                    self.note("It found your hiding place", 1.45)
                    self.positional("huff")
                self.exposed_until = self.t + 2.3
        self.hidden = (
            blind or self.occluded or (concealed and self.t >= self.exposed_until)
        )
        angle = atan2(self.x - self.dx, self.z - self.dz)
        fwd = cos(angle - self.head)
        radius = (55.0 if self.ride else (41.0 if self.aware else 31.0)) * (
            1.0 - 0.36 * self.crouch
        )
        radius *= sense_radius
        if self.wilds:
            radius *= (1.-.22*self.storm) * (1. if self.lamp else 1.-.23*self.night)
        if self.cover:
            radius *= 0.8
        if self.wilds and self.running:
            radius *= 1.17
        if self.t < self.exposed_until:
            radius = 33.0
        # A close pass or heavy running can draw an investigation, but a
        # silent player behind the skull is outside the vision cone.
        peripheral = (
            -0.39 if self.aware and self.t - self.last_spotted < 0.38 else -0.13
        )
        self.sees = bool(
            not (self.hidden or self.explore)
            and self.distance < radius
            and (
                fwd > peripheral or self.distance < 5.9
                or (self.distance < 8.5 and (self.running or self.ride))
                or self.t < self.exposed_until
            )
        )
        if self.in_smoke or self.evacuating or self.t < self.grace:
            self.sees = False
            self.hidden = self.hidden or self.in_smoke
        self.ground_seen = self.sees and not self.high
        self.watching_tower = self.sees and self.on_tower()
        if self.sees:
            if not was_visible and self.t-self.last_spotted>3.6:
                self.notice_until = self.t + awareness.delay(self)
            self.last_seen = (self.x, self.z)
            self.last_spotted = self.t
            self.track_vector = (self.vx, self.vz)
            if self.watching_tower:
                self.tower_until = self.t + 12.0
            elif self.ground_seen:
                self.tower_until = -1.0
        if (
            self.wilds
            and was_visible
            and not self.sees
            and not self.explore
            and self.t - self.last_spotted < 0.52
        ):
            # Revisit places that have broken a line of sight before.
            self.rex_cover = [
                p
                for p in self.rex_cover
                if hypot(self.last_seen[0] - p[0], self.last_seen[1] - p[1]) > 2.8
            ][-4:]
            self.rex_cover.append(self.last_seen)
        if (
            self.wilds
            and not (self.sees or self.explore or self.bait)
            and self.t
            > max(self.grace, self.rex_sleep, self.rex_flash, self.lure_until)
            and self.state in ("search", "track", "patrol")
        ):
            from instinct import trail

            evidence = trail(
                self,
                self.dx,
                self.dz,
                max(self.rex_trace, self.heard_at, self.last_spotted),
            )
            if evidence:
                self.rex_trace, x, z = evidence
                self.clue = self.last_heard = (x, z)
                self.heard_at = self.t
                self.search_from_sound = True
                if self.state != "track":
                    self.next("track")
        self.aware = self.ground_seen or (
            self.aware
            and not blind
            and self.t - self.last_spotted < 0.34
            and not self.explore
            and not self.high
        )

    def search(self, origin, sound=False):
        self.next("search")
        self.clue = origin
        self.search_from_sound = sound
        self.closed_at = None
        self.search_index = 0
        self.last_probe = self.t
        x, z = origin
        vx, vz = self.track_vector
        theta = (
            atan2(vx, vz)
            if hypot(vx, vz) > 0.65 and not sound
            else atan2(x - self.dx, z - self.dz)
        )
        side = 1.0 if cos(self.t * 1.3) > 0 else -1.0
        # Investigate the last point, thick cover in the direction of travel,
        # then the opposite flank. No live tracking data enters the pattern.
        self.checks = [origin]
        for px, pz in reversed(self.rex_cover):
            if 2.75 < hypot(px - x, pz - z) < 18:
                self.checks.append((px, pz))
                break
        for turn, span in (
            (0.63 * side, 5.7),
            (-1.17 * side, 7.25),
            (2.37 * side, 5.8),
        ):
            u, v = nav.bounds(
                x + sin(theta + turn) * span, z + cos(theta + turn) * span
            )
            nearest = min(
                nav.BUSHES + list(nav.groves.BUSHES),
                key=lambda b: (b[0] - u) ** 2 + (b[1] - v) ** 2,
            )
            if hypot(nearest[0] - u, nearest[1] - v) < 4.6:
                u, v = nearest[:2]
            if all(hypot(u - a, v - b) > 2.7 for a, b in self.checks):
                self.checks.append((u, v))

    def go_patrol(self):
        self.next("patrol")
        self.first = False
        self.patrol_index = min(
            range(len(PATROL)),
            key=lambda i: hypot(PATROL[i][0] - self.dx, PATROL[i][1] - self.dz),
        )
        if (
            hypot(
                PATROL[self.patrol_index][0] - self.dx,
                PATROL[self.patrol_index][1] - self.dz,
            )
            < 4.0
        ):
            self.patrol_index = (self.patrol_index + 1) % len(PATROL)

    def investigate(self):
        if self.heard_at > self.last_spotted and self.t - self.heard_at < 4.0:
            self.clue = self.last_heard
            self.search_from_sound = True
            self.next("track")
        elif self.t - self.last_spotted < 12.0:
            self.search(self.last_seen)
        else:
            self.go_patrol()

    def strike_target(self, key):
        self.breach = key
        self.ram_point = nav.face(self, key)
        self.next("breach")
        self.first = False
        self.locked = False

    def shatter(self, key):
        x, z = self.ram_point
        self.contacts[key] = (x, z)
        d = max(0.001, hypot(x - self.dx, z - self.dz))
        event = self.t, (x - self.dx) / d, (z - self.dz) / d
        self.last_breach = self.t
        power = clamp(14.0 / max(2.0, self.distance), 0.18, 1.0)
        if key == TOWER and key not in self.rattle:
            self.rattle[key] = event
            self.shakes.append((self.t, 3.7 * power))
            self.positional("buckle", 0.93, (x, z))
            self.note("Lookout damaged  /  Lure it away", 2.4)
            return
        self.destroyed[key] = event
        self.gone = self.gone.union(self.destroyed)
        self.replan = 0.0
        self.shakes.append((self.t, (5.4 if key == TOWER else 3.7) * power))
        if key == FENCE:
            self.crash = self.t
            self.broken = True
            self.positional("crash", 1.0, (x, z))
            self.splash(x, z, 1.2)
        elif key == TOWER:
            self.tower_until = -1.0
            self.drop_at = self.t + 0.16
            self.positional("collapse", 0.88, (x, z))
            self.note("Lookout collapsing", 1.6)
            self.ladder = None
        else:
            self.positional("splinter", 0.83, (x, z))
            self.note("Cover destroyed", 1.14)
            if land.ground(x, z) < 0:
                self.splash(x, z, 1.5)
        self.wary_until = self.t + 1.5

    def decisions(self):
        # Rushes and impact animations have a short window of commitment.
        s = self.state
        if self.explore and s not in ("patrol", "huntflare"):
            self.next("patrol")
            self.first = False
            return
        if (
            self.captured
            or s in ("snap", "ram", "seized")
            or (s == "charge" and self.locked)
        ):
            return
        if (
            self.bait
            and self.active
            and awareness.fooled(self,self)
            and self.t >= self.release + 0.20
            and self.release + BURN > self.t + 0.55
        ):
            self.next("huntflare")
            return
        if self.explore or s == "huntflare":
            return
        if s == "breach":
            if self.ground_seen and self.elapsed > 0.38 and self.breach == TOWER:
                self.next("stalk")
            elif self.ground_seen and self.elapsed > 0.45 and self.breach != TOWER:
                x, z = self.ram_point
                if (
                    hypot(x - self.x, z - self.z) > 5.6
                    and nav.front_obstacle(self, self.x, self.z) != self.breach
                ):
                    self.next("stalk")
            return
        if (
            self.t < self.tower_until
            and TOWER not in self.gone
            and not self.ground_seen
        ):
            self.strike_target(TOWER)
            return
        if s == "listen" and self.elapsed < (.21 if self.ground_seen else .49):
            return
        if self.ground_seen and s in ("listen", "track", "patrol", "search"):
            self.first = False
            self.next("stalk")
            if self.t >= self.exposed_until:
                self.note("Spotted", 1.05)
            return
        if not self.aware and s not in ("listen", "track", "patrol", "search"):
            self.first = False
            if self.heard_at > self.last_spotted and self.t - self.heard_at < 1.4:
                self.next("listen")
                self.clue = self.last_heard
                self.positional("huff", 0.78)
            else:
                self.investigate()
            return
        if s not in ("search", "track", "stalk", "charge", "windup"):
            return
        if self.t < self.think_at:
            return
        self.think_at = self.t + 0.15
        if s == "search" and self.search_index:
            return
        tx, tz = self.clue if s in ("track", "search") else self.last_seen
        key = nav.front_obstacle(self, tx, tz)
        if key is None:
            return
        if key == FENCE and self.ground_seen and tz <= 1.2:
            return
        x, z = nav.face(self, key)
        if hypot(x - self.dx, z - self.dz) > 14.6:
            return
        if self.screened(x, z, key):
            return
        self.strike_target(key)

    def screened(self, x, z, key):
        return nav.blocked(
            self.dx,
            self.beastfloor + 2.45,
            self.dz,
            x,
            nav.surface(x, z) + 1.42,
            z,
            gone=self.gone | {key},
        )

    def approach_point(self, x, z, stand):
        """Find a reachable position at jaw distance without driving through trunks."""
        a = atan2(x - self.dx, z - self.dz)
        dx, dz = x - sin(a) * stand, z - cos(a) * stand
        p = nav.collide(dx, dz, nav.surface(dx, dz), 0.99, True, self.gone)
        if hypot(p[0] - dx, p[1] - dz) < 0.10:
            return p
        for offset in (0.24, -0.24, 0.52, -0.52, 0.93, -0.93, 1.4, -1.4):
            u, v = x - sin(a + offset) * stand, z - cos(a + offset) * stand
            nx, nz = nav.collide(u, v, nav.surface(u, v), 1.0, True, self.gone)
            if hypot(nx - u, nz - v) < 0.08:
                return nx, nz
        return p

    def dinosaur(self, dt):
        t = self.t
        self.beastfloor = nav.wading(self.dx, self.dz, origin=self.beastfloor)
        if self.foot_count != self.print_step and self.forest_steps:
            self.print_step = self.foot_count
            stamp, x, y, z, _, count = self.forest_steps[-1]
            if count == self.foot_count and t - stamp < .18:
                awareness.imprint(self, x, y, z, self.yaw, .41)
        if t >= self.next_sense and not self.captured:
            self.next_sense = t + 0.071
            self.senses()
        if self.airborne and t >= self.release + getattr(self, "flare_span", FLIGHT):
            self.airborne = False
            fx, fz = self.flare
            if not self.flare_y:
                self.splash(fx, fz, 0.43)
            self.positional(
                "land" if not self.flare_y else "steel" if self.flare_y > 6 else "soil",
                1.0,
                self.flare,
            )
        if self.wild_hidden:
            self.sees = self.aware = self.ground_seen = False
            self.hidden = True
        if not self.captured and t < max(self.rex_sleep, self.rex_flash):
            self.speed = damp(self.speed, 0, 12, dt)
            self.stagger = damp(self.stagger, 0.84, 5, dt)
            self.motion_x = self.motion_z = 0.0
            self.roar = self.ram = -1.0
            self.bite = 0.0
            self.sniff = damp(self.sniff, 0.91 if t < self.rex_sleep else 0.0, 5, dt)
            self.locked = False
            self.rex_prey = self.rush_lock = None
            self.sees = self.aware = self.ground_seen = False
            if self.state != "listen":
                self.clue = self.last_seen
                self.next("listen")
            return
        if (
            not self.captured
            and not self.explore
            and t < self.lure_until
            and self.state not in ("seized", "recoilcar", "ram")
            and hypot(self.lure_at[0] - self.dx, self.lure_at[1] - self.dz) < 72
        ):
            self.locked = False
            self.rex_prey = self.rush_lock = None
            self.roar = self.ram = -1.0
            self.stagger = self.bite = 0.0
            self.clue = self.lure_at
            if self.state != "track":
                self.next("track")
            x, z = self.clue
            tx, tz = self.approach_point(x, z, 4.75)
            investigating = hypot(tx - self.dx, tz - self.dz) < 0.78
            self.sniff = damp(self.sniff, 0.81 if investigating else 0, 4, dt)
            self.drive(dt, "track", 0.0 if investigating else 6.8, tx, tz, x, z, False)
            return
        # The incandescent projectile can divert an approaching charge.
        # Resolve it before car targeting so a running engine cannot override
        # the distraction. Once the vehicle is actually hit, finish the impact.
        if (
            self.ride
            and self.bait
            and self.active
            and awareness.fooled(self,self)
            and 0.12 <= t - self.release < BURN - 0.55
            and not self.overturn
            and self.state not in ("ram", "snap", "seized", "recoilcar")
        ):
            self.rush_lock = None
            self.locked = False
            self.rex_prey = None
            self.first = False
            self.ram_ready = max(self.ram_ready, self.release + BURN)
            self.next("huntflare")
        if self.rex_chase(dt):
            return
        if self.rex_wildlife(dt):
            return
        self.decisions()
        age, s = self.elapsed, self.state
        x, z = self.last_seen
        tx, tz = x, z
        speed = sniff = listen = 0.0
        self.roar = self.ram = -1.0
        self.bite = self.stagger = 0.0
        self.charge_eta = 99.0
        watch = False
        if s == "patrol":
            # A relocated Rex patrols local ground instead of walking back
            # across several islands to the quarry at the map origin.
            ox,oz=self.patrol_origin
            if self.wilds and hypot(self.dx-ox,self.dz-oz)>66:
                ox,oz=self.patrol_origin=(self.dx,self.dz)
            u,v=PATROL[self.patrol_index]
            x,z=tx,tz=nav.bounds(ox+u,oz+v)
            if self.wilds and land.ground(x,z)<-2:
                self.stuck=2.
            speed = 2.27
            if hypot(tx - self.dx, tz - self.dz) < 1.8 or age > 14 or self.stuck > 1.8:
                self.patrol_index = (self.patrol_index + 1) % len(PATROL)
                self.enter = t
                self.replan = 0.0
                self.stuck = 0.0
        elif s == "listen":
            x, z = self.clue
            listen = ease(age, 0.0, 0.22)
            if age > 0.64:
                self.next("track")
        elif s == "track":
            x, z = self.clue
            tx, tz = self.approach_point(x, z, 5.04)
            listen = 0.36
            speed = 5.46
            if (
                hypot(tx - self.dx, tz - self.dz) < 1.1
                or self.stuck > 0.95
                or age > 10.0
            ):
                self.search(self.clue, True)
        elif s == "search":
            x, z = self.checks[self.search_index]
            tx, tz = self.approach_point(x, z, 5.04)
            dist = hypot(tx - self.dx, tz - self.dz)
            speed = 4.55 if dist > 6 else 2.53
            if self.closed_at is None and (
                dist < 0.83 or self.stuck > 0.98 or t - self.last_probe > 6.7
            ):
                self.closed_at = t
                self.positional("scent", 0.86)
            if self.closed_at is not None:
                sniff_age = t - self.closed_at
                sniff = ease(sniff_age, 0.0, 0.43) * (1.0 - ease(sniff_age, 1.37, 1.86))
                speed = 0.0
                a = atan2(x - self.dx, z - self.dz) + 0.62 * sin(
                    sniff_age * 3.7
                ) * ease(sniff_age, 0.61, 1.27)
                x, z = self.dx + 5.0 * sin(a), self.dz + 5.0 * cos(a)
                if sniff_age > 1.88:
                    self.search_index += 1
                    self.closed_at = None
                    self.last_probe = t
                    self.replan = 0.0
                    self.stuck = 0.0
                    if self.search_index >= len(self.checks):
                        self.search_index=0
                        # Rotate the sweep around the last observed clue.
                        # Never resample the hidden player's coordinates.
                        x0,z0=self.clue
                        for j in range(1,len(self.checks)):
                            ang=age*.51+j*2.39
                            self.checks[j]=nav.bounds(x0+8*sin(ang),z0+8*cos(ang))
            if age > awareness.persistence(self):
                self.go_patrol()
        elif s == "breach":
            x, z = self.ram_point
            if self.breach == TOWER:
                block = nav.front_obstacle(self, x, z)
                if block is not None and not self.screened(
                    *nav.face(self, block), block
                ):
                    self.strike_target(block)
                    x, z = self.ram_point
            # Back off to reload the legs after buckling the first support.
            reload = self.breach == TOWER and self.breach in self.rattle
            pull = 1.85 * (1.0 - ease(age, 0.72, 1.39)) if reload else 0.0
            tx, tz = self.approach_point(x, z, 5.70 + pull)
            speed = 3.12 if pull > 1.1 else 5.55
            if reload and age - dt <= 0.42 < age:
                self.positional("growl", 0.67)
            dist = hypot(self.dx - x, self.dz - z)
            alignment = cos(atan2(x - self.dx, z - self.dz) - self.yaw)
            wait = 2.18 if self.breach == TOWER and self.breach in self.rattle else 0.39
            if (
                abs(dist - 5.70) < 0.33
                and alignment > 0.965
                and age > wait
                and not self.screened(x, z, self.breach)
            ):
                self.hammered = False
                self.next("ram")
                self.positional("snarl", 0.81)
            elif age > 9.0 or self.stuck > 1.56:
                self.tower_until = -1.0
                self.think_at = t + 3.0
                self.next("stalk") if self.aware else self.investigate()
        elif s == "ram":
            x, z = self.ram_point
            self.ram = age
            if age >= 0.84 and not self.hammered:
                self.hammered = True
                self.shatter(self.breach)
            if age > 1.62:
                if self.ground_seen:
                    self.next("stalk")
                elif t < self.tower_until:
                    self.strike_target(TOWER)
                else:
                    self.investigate()
        elif s == "stalk":
            if self.first:
                u = ease(t, 0, 6.9)
                tx = 8.45 - 5.13 * u + 0.54 * x * u
                tz = -20.0 + 4.61 * u + 0.58 * z * u
                speed = 1.67
                watch = True
                if age > 7.39 or self.distance < 11.5:
                    self.next("roar")
                elif self.distance > 25.0 and age > 1.9:
                    self.first = False
            else:
                speed = (
                    (11.4 if self.ride else 6.22)
                    if self.distance > 14
                    else (7.8 if self.ride else 3.14)
                )
                tx, tz = self.approach_point(x, z, 8.55)
                if t<self.notice_until:
                    speed=0.
                    sniff=.38
                elif (age > 1.38 and self.distance < (10.5 if self.ride else 16.5)) or (
                    self.distance < 9.65 and age > 0.28
                ):
                    self.next("roar" if (self.strikes + 1) % 3 == 0 else "windup")
        elif s == "roar":
            self.roar = age
            if age > 3.03:
                self.next("windup")
        elif s == "windup":
            sniff = 0.56
            if age > (1.15 if self.first else 0.96):
                self.next("charge")
        elif s == "huntflare":
            x, z = self.flare
            tx, tz = self.approach_point(x, z, 4.92)
            speed = 5.08
            sniff = ease(age, 0.26, 1.24)
            if age > 3.8 or not awareness.fooled(self,self) or (age > 1.5 and t - self.release > 4.66):
                if self.explore:
                    self.go_patrol()
                elif self.ground_seen:
                    self.next("recover")
                else:
                    self.investigate()
        elif s == "charge":
            speed = (
                3.19
                if self.first
                else 12.28
                if self.ride
                else min(7.1, 5.97 + 0.23 * self.strikes)
            )
            if not self.locked:
                if self.ground_seen and self.distance>6.7 and not self.ride and self.wilds:
                    lead=min(.5, .08*awareness.tier(self)+.10)
                    u,v=x+self.vx*lead,z+self.vz*lead
                    if not nav.blocked(x,self.floor+1,z,u,self.floor+1,v,gone=self.gone):
                        x,z=u,v
                self.target = (x, z)
                self.strike_pos = self.approach_point(x, z, 5.23)
            x, z = self.target
            tx, tz = self.strike_pos
            remaining = hypot(tx - self.dx, tz - self.dz)
            self.charge_eta = remaining / speed + 0.29
            if not self.locked and self.charge_eta < 1.1:
                self.locked = True
                self.commit = t + clamp((remaining - 0.30) / speed, 0.02, 0.77)
            if self.locked:
                self.charge_eta = max(0.0, self.commit - t) + 0.37
                if (
                    t >= self.commit
                    and hypot(x - self.dx, z - self.dz) > 6.23
                    and age < 1.67
                    and remaining > 0.51
                ):
                    # Let the feet finish the last half step on difficult
                    # terrain. The target stays fixed during this adjustment.
                    self.commit = t + min(0.145, max(0.025, (remaining - 0.55) / speed))
                if t >= self.commit:
                    self.damage_done = False
                    self.next("snap")
            elif age > 6.0:
                self.next("stalk")
        elif s == "seized":
            # Keep the feet planted until the momentum has left the skull.
            x, z = self.grab_origin[0], self.grab_origin[2]
            if age >= 2.40:
                track = ease(age, 2.40, 3.38)
                x += (self.x - x) * track
                z += (self.z - z) * track
            if (
                age >= 2.91
                and self.bait
                and self.active
                and awareness.fooled(self,self)
                and self.release + BURN > t + 0.55
            ):
                # A lure tossed just before the bite still draws the animal
                # once its jaw and neck are free of the throwing motion.
                self.next("huntflare")
            elif not self.captured:
                self.next("recover")
        elif s == "snap":
            x, z = self.target
            if not self.damage_done:
                self.line_up()
            self.bite = ease(age, 0, 0.37) * (1.0 - ease(age, 0.42, 1.25))
            self.charge_eta = 0.37 - age
            if age >= 0.37:
                self.attack()
                if self.captured:
                    self.bite = self.stagger = 0.0
                    return
            self.stagger = bell(age, 0.81, 0.29)
            if age > 1.22:
                self.next("recover")
        elif s == "recover":
            a = atan2(x - self.dx, z - self.dz)
            tx = x - 10.6 * sin(a + 0.22 * self.direct)
            tz = z - 10.6 * cos(a + 0.22 * self.direct)
            speed = 2.77
            self.stagger = 0.16 * bell(age, 0.14, 0.28)
            if age > 2.23 or (age > 0.83 and self.distance > 13.35):
                self.next("stalk")

        self.sniff = damp(self.sniff, sniff, 4.0, dt)
        self.listen = damp(self.listen, listen, 7.0, dt)
        self.focus = damp(
            self.focus, ease(hypot(x - self.dx, z - self.dz), 14.0, 5.0), 5.0, dt
        )
        if self.t < self.wary_until and s == "stalk":
            speed *= 0.7
        self.close = damp(self.close, ease(self.distance, 15.0, 6.0), 4.6, dt)
        self.drive(dt, s, speed, tx, tz, x, z, watch)

    def drive(self, dt, s, speed, tx, tz, x, z, watch):
        mx = mz = 0.0
        if speed:
            if s != "rushcar" and not (s == "charge" and self.locked):
                # Briefly lean into a screened target before attempting a detour.
                if (
                    self.wilds
                    and s in ("track", "stalk", "search")
                    and self.t % 4.2 < 1.3
                    and hypot(self.dx - x, self.dz - z) < 16
                    and walls.hits(
                        self,
                        "rex",
                        self.dx,
                        self.beastfloor + 2.22,
                        self.dz,
                        x,
                        nav.surface(x, z) + 0.88,
                        z,
                    )
                ):
                    tx, tz = x, z
                    speed = 7.83
                    self.ram = bell(self.t % 4.2, 0.88, 0.39)
                else:
                    tx, tz = nav.steer(self, *nav.bounds(tx, tz))
            vx, vz = tx - self.dx, tz - self.dz
            d = max(0.0001, hypot(vx, vz))
            align = cos(atan2(vx, vz) - self.yaw)
            if s not in ("recover", "breach") and not (s == "charge" and self.locked):
                speed *= 0.31 + 0.69 * ease(align, -0.33, 0.87)
            scale = min(speed / d, 6.2 if s == "charge" else 3.8)
            self.motion_x = damp(self.motion_x, vx * scale, 9.0, dt)
            self.motion_z = damp(self.motion_z, vz * scale, 9.0, dt)
            nx, nz = walls.walk(
                self,
                "rex",
                self.dx,
                self.dz,
                self.beastfloor,
                self.dx + self.motion_x * dt,
                self.dz + self.motion_z * dt,
                self.yaw,
            )
            if (self.hidden or self.explore) and not self.high:
                near = hypot(nx - self.x, nz - self.z)
                if near < 2.8 and near < self.distance:
                    a = atan2(nz - self.z, nx - self.x)
                    side = 1.0 if vx * sin(a) - vz * cos(a) < 0.0 else -1.0
                    nx, nz = walls.walk(
                        self,
                        "rex",
                        self.dx,
                        self.dz,
                        self.beastfloor,
                        self.dx - sin(a) * speed * dt * side,
                        self.dz + cos(a) * speed * dt * side,
                        self.yaw,
                    )
            mx, mz = nx - self.dx, nz - self.dz
            self.dx, self.dz = nx, nz
            self.stuck = (
                self.stuck + dt if hypot(mx, mz) < dt * 0.23 and d > 1.7 else 0.0
            )
        else:
            self.stuck = 0.0
            self.motion_x = self.motion_z = 0.0
        tang = atan2(x - self.dx, z - self.dz)
        goal = tang
        if watch:
            goal = (
                -0.92
                + 0.30 * ease(self.elapsed, 1.0, 6.0)
                + 0.42 * (tang + 0.22) * ease(self.elapsed, 0, 6.8)
            )
            tang = (
                goal
                + (tang - goal) * ease(self.elapsed, 1.72, 4.3)
                + 0.16 * sin(self.t * 2.33)
            )
        elif (
            s in ("patrol", "search", "track", "huntflare", "stalk", "breach")
            and hypot(mx, mz) > 0.30 * dt
        ):
            heading = atan2(mx, mz)
            if self.path or s == "patrol":
                goal = toward(heading, tang, 0.36)
            elif cos(heading - tang) > -0.35:
                goal = toward(tang, heading, 0.69)
        if s == "roar" and self.first:
            goal -= 0.24 * (1 - ease(self.elapsed, 1.3, 3.0))
        self.yaw = toward(
            self.yaw,
            goal,
            dt * (1.96 if s in ("charge", "listen", "rushcar") else 1.34),
        )
        self.head = toward(self.head, toward(self.yaw, tang, 0.65), dt * 2.68)
        sign = -1.0 if mx * sin(self.yaw) + mz * cos(self.yaw) < -0.0001 else 1.0
        self.speed = damp(self.speed, sign * hypot(mx, mz) / dt, 13.0, dt)
