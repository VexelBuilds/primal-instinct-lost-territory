"""Player loadout and world-space shot resolution for Apex."""

import numpy as np
from math import sin, cos, hypot, exp, sqrt
from predator import damp
from geometry import unit
from ecosystem import BODY, LABEL
import navigation as nav

WEAPON = (
    "",
    "Sidearm",
    "Pump shotgun",
    "Automatic rifle",
    "Hunting rifle",
    "Flare gun",
)
CAP = (0, 12, 6, 30, 5, 1)
INTERVAL = (0, 0.23, 0.86, 0.108, 1.09, 0.82)
RELOAD = (0, 1.28, 1.82, 1.66, 1.93, 1.23)
POWER = (0, 37, 22, 25, 136, 0)
SHOT = ("", "pistol", "shotgun", "automatic", "rifle", "launch")


def resupply(stock, amount):
    """Loose pickups top up reserves without discarding ammo from a locker."""
    return max(stock, min(299, stock + amount))


def ray_test(source, direction, center, r):
    u = center - source
    along = float(u @ direction)
    off = float(u @ u) - along * along
    if off > r * r or along < 0:
        return 1e4
    return along - sqrt(max(0.0, r * r - off))


from drivefire import RoadCombat, launch
from species import chassis, marine_key, mesh, pose as animal_pose, transform
from predator import FLIGHT


# Metres of useful travel in water, measured from the swimmer, not the camera.
WATER_REACH = (0, 17, 13, 24, 30, 11)
WATER_SPECIAL = {9: 16, 10: 35, 11: 20, 12: 27, 15: 6, 18: 38, 19: 20, 20: 10}
SPECIAL_POWER = {
    8: 92,
    9: 19,
    10: 246,
    11: 1,
    12: 122,
    13: 38,
    14: 125,
    15: 21,
    16: 218,
    17: 17,
    18: 93,
    19: 1,
    20: 61,
    21: 124,
}


def marine_volumes(a, t):
    """Follow the same pitched spine, jaw and flexible tail as the visible mesh."""
    bones = a._bones if getattr(a, "_bones_stamp", None) == t else animal_pose(a, t)
    width = a.scale[0]
    joints = mesh[marine_key(a)][2]
    for bone, y, z, radius in (
        (0, 1.1, 0.0, 0.91),
        (3, 1.04, 1.18, 0.92),
        (4, 1.02, 2.14, 0.69),
        (5, 1.1, 2.99, 0.69),
        (5, 1.1, 3.79, 0.46),
        (5, 1.02, 4.4, 0.29),
        (6, 0.82, 3.76, 0.34),
        (6, 0.82, 4.32, 0.24),
    ):
        p = transform(bones[bone].T, (0, y, z))
        yield a, p, radius * width, bone >= 5
    for i, radius in enumerate((0.68, 0.61, 0.54, 0.43, 0.34, 0.24), 11):
        yield a, transform(bones[i].T, joints[i]), radius * width, False


class Combat(RoadCombat):
    def arm(self):
        self.equip_driver()
        self.weapon = self.pending = 1
        self.rounds = list(CAP)
        self.stock = [0, 48, 24, 90, 15, 5]
        self.smokes = 3
        self.kits = 3
        self.smoke = []
        self.smoke_origin = np.zeros(3)
        self.knife_age = self.shot_age = self.swap_age = self.smoke_age = 100.0
        self.load_frac = -1.0
        self.aiming = self.firing = self.pending_shot = False
        self.aim_blend = self.swim_brace = 0.0
        self.last_gun = self.last_knife = self.hitmark = self.last_click = (
            self.last_med
        ) = -100.0
        self.recoil = self.drift = 0.0
        self.traces = []
        self.shots = 0
        self.confirm = ""
        self.muzzle = np.zeros(3)
        self.ejector = self.muzzle
        self.gun_visible = self.lit_flare = False
        self.smoke_to = None
        self.in_smoke = False
        self.muzzle_event = None
        self.skip_knife = False

    def cancel_actions(self):
        self.load_frac = -1
        self.firing = self.aiming = self.pending_shot = False
        self.cancel_hand_actions()

    def cancel_hand_actions(self):
        if self.smoke_age < 0.4:
            self.smokes += 1
        self.knife_age = self.smoke_age = 100.0

    def sound_at(self, key, x, z, gain=0.8):
        dx, dz = x - self.x, z - self.z
        dis = hypot(dx, dz)
        self.audio.play(
            key,
            pan=0.86 * (dx * cos(self.pan) + dz * sin(self.pan)) / max(dis, 3.0),
            gain=gain * min(1.0, 8.0 / max(1.0, dis)) ** 1.33,
        )

    def change_gun(self, k):
        if self.recovery or (
            self.ride and (not self.driving_ready or self.drive_flare)
        ):
            return
        if (
            self.captured
            or self.pinned
            or self.climb
            or self.evacuating
            or k == self.weapon
            and self.pending == k
        ):
            return
        self.load_frac = -1
        self.swap_age = 0.0
        self.pending = k
        if self.ride:
            self.raise_until = self.t + 1.15
            self.pending_shot = False
        self.firing = False
        self.audio.play("equip", gain=0.63)

    @property
    def armed(self):
        # Ground equipment (medical kits, grenades, lockers) needs free hands.
        return not self.swimming and self.can_shoot

    @property
    def swim_gun(self):
        # Raise the barrel as the swimmer transitions off a sloping bank.
        return self.chest_deep and (
            self.aiming
            or self.firing
            or self.pending_shot
            or self.shot_age < 0.43
            or self.load_frac >= 0
            or self.swap_age < 0.44
        )

    @property
    def can_shoot(self):
        return not (
            self.result
            or self.recovery
            or (self.ride and not self.driving_ready)
            or self.captured
            or self.pinned
            or self.evacuating
            or self.climb
            or self.dodging
            or self.interacting >= 0
            or (self.vertical < -0.75 and not self.swimming)
            or self.t - self.lastthrow < 0.85
            or self.smoke_age < 0.83
            or self.knife_age < 0.55
            or self.swap_age < 0.43
        )

    def reload(self):
        k = self.weapon
        if self.can_shoot and self.load_frac < 0 and self.rounds[k] < self.capacity(k):
            if self.stock[k] <= 0:
                self.note("Find an ammo case", 1.3)
                return
            self.load_frac = 0
            self.audio.play("reload", gain=0.7)

    def use_med(self):
        if self.ride:
            return
        if self.hp >= 100:
            self.note("Full health", 1.0)
            return
        if self.kits < 1:
            self.note("No medical supplies", 1.0)
            return
        if self.armed and self.t - self.last_med > 1.7:
            self.hp = min(100, self.hp + 45)
            self.kits -= 1
            self.last_med = self.t
            self.audio.play("heal", gain=0.68)
            self.note("Wounds treated", 1.12)

    def knife(self):
        if self.recovery or self.ride:
            return
        if self.captured or self.climb or self.dodging or self.evacuating or self.swimming:
            return
        if self.knife_age < (0.33 if self.pinned else 0.61):
            return
        self.knife_age = 0.0
        self.load_frac = -1.0
        self.skip_knife = False
        self.audio.play("knife", gain=0.82)

    def slash(self):
        if self.pinned:
            self.pin_hits += 1
            self.shakes.append((self.t, 1.4))
            a = self.pin_actor
            a.hurt(self, 41)
            if self.pin_hits >= 2 or a.hp <= 0:
                self.free_pin()
            return
        best = 3.15 if "Machete" in self.gear else 2.62
        if best > 3:
            self.clear_brush()
        victim = None
        for a in self.fauna:
            d = a.dist(self.x, self.z)
            if (
                a.hp
                and d < best
                and abs(a.y - self.floor) < 1.51
                and (
                    (a.x - self.x) * sin(self.pan) - (a.z - self.z) * cos(self.pan)
                    > 0.18 * d
                    or d < 1.28
                )
                and not nav.blocked(
                    self.x, self.floor + 1, self.z, a.x, a.y + 1, a.z, gone=self.gone
                )
            ):
                best = d
                victim = a
        if victim:
            victim.hurt(self, 81 if best >= 0 and "Machete" in self.gear else 48)
            self.hitmark = self.t
            self.confirm = getattr(victim, "marine", LABEL[victim.kind])
            self.audio.play("hit", gain=0.46)

    def smoke_throw(self, target):
        if self.ride:
            return
        if self.smokes < 1:
            self.note("Out of smoke grenades")
            return
        if self.armed:
            self.smoke_age = 0.0
            self.smokes -= 1
            self.load_frac = -1.0
            self.audio.play("throw", gain=0.6)
            dx, dz = target[0] - self.x, target[1] - self.z
            length = max(0.001, hypot(dx, dz))
            dest = (self.x, self.z)
            for i in range(1, 18):
                s = min(5.3, length) * i / (17 * length)
                x, z = nav.bounds(self.x + dx * s, self.z + dz * s)
                if nav.blocked(
                    self.x,
                    self.floor + 1.25,
                    self.z,
                    x,
                    nav.surface(x, z) + 0.54,
                    z,
                    gone=self.gone,
                ):
                    break
                dest = x, z
            self.smoke_to = dest

    def combat_tick(self, dt):
        self.knife_age += dt
        self.shot_age += dt
        self.swap_age += dt
        self.smoke_age += dt
        if self.swap_age >= 0.22 and self.weapon != self.pending:
            self.weapon = self.pending
        if self.captured or self.climb or self.dodging:
            if self.smoke_age < 0.4:
                self.smokes += 1
            self.smoke_age = self.knife_age = 100.0
            self.load_frac = -1
        if self.load_frac >= 0:
            k = self.weapon
            self.load_frac += dt / RELOAD[k]
            if self.load_frac >= 1:
                n = min(self.stock[k], self.capacity(k) - self.rounds[k])
                self.stock[k] -= n
                self.rounds[k] += n
                self.load_frac = -1.0
                self.audio.play("equip", gain=0.54)
        if self.knife_age >= 0.158 and self.knife_age - dt < 0.158:
            self.slash()
        if self.smoke_age >= 0.4 and self.smoke_age - dt < 0.4 and self.smoke_to:
            x, z = self.smoke_to
            self.smoke.append(
                (
                    self.t,
                    np.array(self.smoke_origin),
                    np.array([x, nav.landing(x, z, self.floor, self.gone) + 0.08, z]),
                )
            )
        self.smoke = [q for q in self.smoke if self.t - q[0] < 9.0]
        self.in_smoke = False
        for start, _, end in self.smoke:
            age = self.t - start
            if age - dt < 0.64 <= age:
                self.sound_at("smoke", end[0], end[2], 0.79)
            if (
                age > 0.68
                and hypot(self.x - end[0], self.z - end[2]) < 6.48
                and abs(self.floor - end[1]) < 2.8
            ):
                self.in_smoke = True
        self.aim_blend = damp(
            self.aim_blend,
            float(self.aiming and self.can_shoot and self.load_frac < 0),
            13,
            dt,
        )
        self.recoil *= exp(-dt * 14.0)
        self.drift *= exp(-dt * 10.0)
        self.traces = [row for row in self.traces if self.t - row[0] < 1.33]

    def made_noise(self):
        self.last_gun = self.noise_at = self.t
        self.noise = 1.0
        if self.explore:
            return
        self.grace = 0.0
        for a in self.fauna:
            if a.hp and a.dist(self.x, self.z) < (57 if self.weapon != 1 else 41):
                if a.kind in ("raptor", "carno", "dilo"):
                    a.knows = self.t + 9.0
                    a.last = self.x, self.z
                elif (
                    a.kind == "brach"
                    or a.kind == "trike"
                    and a.dist(self.x, self.z) < 12
                ):
                    a.scared = self.t + 5.4
        if self.distance > 62:
            return
        self.heard_at = self.t
        self.heard_count += 1
        self.noise_kind = "gun"
        self.last_heard = (self.x, self.z)
        if (
            self.state
            not in (
                "rushcar",
                "recoilcar",
                "seized",
                "snap",
                "ram",
                "charge",
                "windup",
                "roar",
                "huntflare",
            )
            and not self.ground_seen
        ):
            self.clue = self.last_heard
            self.search_from_sound = True
            self.next("track")

    def target_volumes(self, water_range=0):
        targets = []
        for a in self.fauna:
            if not a.hp or (self.ride and a.dist(self.x, self.z) > 105.0):
                continue
            if water_range:
                if a.dist(self.x, self.z) > water_range + 7:
                    continue
                if hasattr(a, "marine"):
                    targets.extend(marine_volumes(a, self.t))
                    continue
            h, b, j, o, r, *_ = BODY[a.kind]
            marine = hasattr(a, "marine")
            if marine or hasattr(a, "breed"):
                width, height, length = a.scale
                h, j, o = h * height, j * height, o * length
                b, r = b * width, r * width
            s, c = sin(a.yaw), cos(a.yaw)
            if marine:
                # The snout clears the surface ahead of the head during a breach.
                reach = 4.08 * length
                tip = (
                    a.x + s * reach,
                    a.y + (1.11 - 3.7 * a.pitch) * height,
                    a.z + c * reach,
                )
                targets.append((a, tip, 0.42 * width, True))
            f = 0.66 if a.mode == "hide" else 0.88 if a.mode == "stalk" else 1.0
            targets.extend(
                [
                    (a, (a.x, a.y + h * f, a.z), b + 0.115, False),
                    (
                        a,
                        (
                            a.x + s * o * 0.54,
                            a.y + (h + j) * 0.5 * f,
                            a.z + c * o * 0.54,
                        ),
                        b * 0.84 + 0.07,
                        False,
                    ),
                    (a, (a.x + s * o, a.y + j * f, a.z + c * o), r + 0.109, True),
                ]
            )
        if hasattr(self, "M"):
            for i in (7, 9, 11, 13, 14):
                p = self.M[i, :3, 3].copy()
                targets.append((None, p, 1.55 if i in (7, 9) else 1.0, i >= 13))
        else:
            targets.append(
                (None, (self.dx, self.beastfloor + 3.2, self.dz), 1.75, False)
            )
        return targets

    def fire(self, cam, dir):
        if not self.can_shoot or self.load_frac >= 0:
            return False
        k = self.weapon
        special = self.variants.get(k, 0)
        underwater = self.submerged
        expedition = getattr(self, "exp", None)
        ammo = getattr(expedition,"ammo",0)
        delay = {8: 0.41, 9: 0.072, 10: 1.29, 11: 0.93, 12: 0.92,13:.065,14:1.2,15:.12,16:1.35,17:.095,18:1.18,19:1.4,20:.7,21:.35}.get(
            special, INTERVAL[k]
        )
        if self.shot_age < delay - 0.000001:
            return False
        if getattr(self,"free_ammo",False):self.rounds[k]=self.capacity(k)
        if self.rounds[k] <= 0:
            if self.t - self.last_click > 0.45:
                self.last_click = self.t
                self.audio.play("empty", gain=0.74)
                self.reload()
            return False
        if k == 5 and not underwater and (self.active or self.t < self.release):
            self.note("Flare already burning", 0.7)
            return False
        close_counter = self.ride and self.clutched and k != 5
        if self.ride:
            cam, dir = self.drive_shot(cam, dir, k)
            self.shot_foley(k)
        self.shots += 1
        if not getattr(self,"free_ammo",False):self.rounds[k] -= 1
        self.shot_age = 0.0
        cue = {8: "magnum", 9: "smg", 10: "marksman", 11: "dart", 12: "bow"}.get(
            special, SHOT[k]
        )
        quiet = ammo==2 or special in (11, 12) or ("Suppressor" in self.fitted and k != 5)
        self.audio.play(
            "damped" if quiet and special not in (11, 12) else cue,
            gain=0.59 if quiet else 0.84,
        )
        if not quiet:
            self.made_noise()
        elif special != 12:
            self.noise = 0.2
            self.noise_at = self.t
        self.shakes.append((self.t, (0, 0.45, 1.42, 0.46, 1.22, 0.38)[k]))
        self.recoil = (0, 0.038, 0.101, 0.025, 0.078, 0.022)[k]
        self.drift = 0.24 * self.recoil * sin(self.shots * 18.2)
        source = np.asarray(cam, dtype=float)
        ray = unit(np.asarray(dir, dtype=float))
        self.muzzle_event = None
        if k == 5 and not underwater:
            self.flare_path = self.flare_ping = None
            self.flare_span = FLIGHT
            if self.ride:
                self.release = self.fire_launch = max(0.000001, self.t)
                self.used += 1
                launch(self, source, ray, True)
                self.muzzle_event = (self.t, source + ray * 3, k, False)
                return True
            distance = min(32.0, max(6.0, (self.floor + 1.6) / max(0.02, -ray[1])))
            x, z = self.x, self.z
            for d in range(1, round(distance) + 1):
                px, pz = nav.bounds(self.x + ray[0] * d, self.z + ray[2] * d)
                if nav.blocked(
                    self.x,
                    self.floor + 1.0,
                    self.z,
                    px,
                    nav.surface(px, pz) + 0.62,
                    pz,
                    gone=self.gone,
                ):
                    break
                x, z = px, pz
            self.flare = (x, z)
            self.flare_y = nav.landing(x, z, self.floor, self.gone)
            self.release = self.t
            self.bait = self.airborne = True
            self.used += 1
            self.fire_launch = self.t
            self.muzzle_event = (self.t, np.array([x, self.flare_y, z]), k, False)
            return True
        if special==12 and not underwater and getattr(expedition,"frontier",False):
            start = np.array([self.x,self.floor+1.36,self.z])
            arrow = unit(source+ray*22-start)
            end = expedition.arrow(start,arrow)
            self.muzzle_event = (self.t,end,k,False)
            return True
        water_range = WATER_SPECIAL.get(special, WATER_REACH[k]) if underwater else 0
        # An underwater flare strikes as an unlit round.
        power = 42 if k == 5 else SPECIAL_POWER.get(special, POWER[k])
        if ammo==1:power*=1.32;self.recoil*=1.38
        if ammo==2:power*=.84
        targets = self.target_volumes(water_range)
        if expedition and getattr(self,"friendly_fire",False) and not self.ride and not underwater:
            for index,m in enumerate(expedition.people):
                if m[3] and hypot(m[1]-self.x,m[2]-self.z)<100:
                    for height,r in ((1.05,.45),(1.63,.27)):
                        targets.append((-index-1,np.array([m[1],nav.surface(m[1],m[2])+height,m[2]]),r,height>1.5))
        if getattr(expedition,"folk",None) and not underwater:
            for index,m in enumerate(expedition.folk):
                if m[3] and hypot(m[1]-self.x,m[2]-self.z)<100:
                    for height,r in ((1.05,.45),(1.63,.27)):
                        targets.append((index+1,np.array([m[1],nav.surface(m[1],m[2])+height,m[2]]),r,height>1.5))
        hand = (
            self.driver_pivot()
            if self.ride
            else (self.x, self.floor + 1.24 - 0.26 * self.crouch, self.z)
        )
        if underwater:
            hand = np.array((self.x, -self.dive_depth, self.z))
            # Keep the reticle's ray, clipping away the third-person camera boom.
            source = source + ray * max(0.0, float((hand - source) @ ray))
        elif self.swimming:
            hand = (self.x, 0.32, self.z)
        if self.ride and not close_counter:
            hand = source
        hits = {}
        best_pt = None
        best_dist = 220
        for num in range(9 if k == 2 and special != 12 else 1):
            q = ray
            if num:
                angle = num * 2.399 + self.shots
                q = unit(
                    ray
                    + np.array(
                        (
                            cos(self.pan) * sin(angle),
                            cos(angle),
                            sin(self.pan) * sin(angle),
                        )
                    )
                    * sqrt(num)
                    * 0.027
                )
            dist = water_range or (209.0 if special == 10 else 96.0)
            victim = False
            head = False
            for a, p, r, critical in targets:
                along = ray_test(source, q, p, r)
                if underwater and along <= 0.25:
                    # At the snap the swimmer may already be inside the jaws.
                    along = 0.251
                if (
                    self.ride
                    and a is self.raider
                    and a
                    and a.mode == "pounce"
                    and -0.65 < along <= 0.25
                ):
                    along = 0.251
                if 0.25 < along < dist:
                    if (self.ride or underwater) and nav.blocked(
                        *(source + q * along), *p, not self.broken, gone=self.gone
                    ):
                        continue
                    dist = along
                    victim = a
                    head = critical
            end = source + q * dist
            if close_counter:
                # The rifle can extend inside the shoulder hit volume. Test
                # from the seat instead of missing at a negative ray depth.
                victim = self.raider
                end = self.close_target()
                dist = 0.58
                head = False
            at_surface = underwater and end[1] > 0
            if at_surface:
                end = hand + (end - hand) * (-hand[1] / (end[1] - hand[1]))
                dist = float(np.linalg.norm(end - hand))
                victim = False
            if nav.blocked(*hand, *end, not self.broken, gone=self.gone):
                # Bisect the physical path up to the obstruction. The camera
                # can see around a pier even when the shooter's arm cannot.
                start = hand if underwater else source
                line = (end - hand) / dist if underwater else q
                lo, hi = 0.0, dist
                for _ in range(9):
                    mid = (lo + hi) * 0.5
                    if nav.blocked(
                        *hand, *(start + line * mid), not self.broken, gone=self.gone
                    ):
                        hi = mid
                    else:
                        lo = mid
                dist = lo
                end = start + line * dist
                victim = False
            elif at_surface and num == 0:
                self.splash(end[0], end[2], 0.22)
            if not underwater and end[1] < 0 and q[1] < -0.001:
                dist = -source[1] / q[1]
                end = source + q * dist
                if num == 0:
                    self.splash(end[0], end[2], 0.26)
                victim = False
            if victim is not False:
                dmg = (
                    power
                    * (1.9 if head else 1.0)
                    * min(1.0, 11 / max(1.0, dist) if k == 2 and special != 12 else 1.0)
                )
                hits[victim] = hits.get(victim, 0.0) + dmg
            if dist < best_dist:
                best_dist = dist
                best_pt = end
        people_hits=[(index,hits.pop(index)) for index in list(hits) if isinstance(index,int)]
        for index,damage in people_hits:
            if index<0:
                m=expedition.people[-index-1]
                m[3]=max(0,m[3]-damage)
                self.confirm="Squad member down" if not m[3] else "Friendly fire"
                self.hitmark=self.t
                continue
            m=expedition.folk[index-1]
            m[3]=max(0,m[3]-damage)
            expedition.friends[m[0]]=-1
            self.confirm="Hostile down" if not m[3] else "Hostile hit"
            self.hitmark=self.t
        if ammo==3:expedition.sensor=self.t+1.1
        if getattr(self, "exp", None) and best_pt is not None:
            # Keep direct hits and the harpoon's restraint, but never spawn
            # ground fires, surface blasts or remote charges from depth.
            dry_effect = underwater and special in (14, 15, 16, 20)
            self.exp.shot(0 if dry_effect else special, best_pt, hits)
        if not hits and best_pt is not None:
            self.strike_panel(best_pt, k)
        for victim, damage in hits.items():
            if special in (11,19) and (victim is None or victim is not self.raider):
                if victim is None:
                    self.rex_sleep = self.t + 6.5
                else:
                    victim.sedated = self.t + (61 if special==19 else 22)
                self.hitmark = self.t
                self.confirm = "Sedated"
                continue
            self.hitmark = self.t
            if victim is None:
                self.rex_strain += damage
                self.rex_hit = self.t
                self.confirm = "Armoured   /   T. rex"
                if self.rex_strain >= 110 and self.state not in (
                    "seized",
                    "snap",
                    "ram",
                ):
                    self.rex_strain = 0
                    self.rex_daze = self.t + 1.84
                    self.next("recover")
                    self.positional("snarl", 0.79)
                    self.note("T. rex staggered", 1.22)
            else:
                if self.raider is victim:
                    self.release_raider(True)
                    self.snapshot = transform(
                        np.linalg.inv(chassis(self.ride)), best_pt
                    )
                    self.snap_until = self.t + 0.193
                    # Keep the attacker on its outward arc through landing.
                    victim.hurt(self, damage)
                    if self.toss:
                        if victim.hp:
                            victim.change("pounce")
                        else:
                            victim.y = self.toss[3]
                else:
                    victim.hurt(self, damage)
                self.confirm = getattr(victim, "marine", LABEL[victim.kind]) + (
                    "   /   Down" if not victim.hp else ""
                )
        self.muzzle_event = (self.t, best_pt, k, bool(hits or people_hits))
        return True
