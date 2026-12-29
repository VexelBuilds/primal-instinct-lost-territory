"""Flooded Quarry encounter. Coordinates in metres, forward is negative Z."""

from math import sin, cos, pi, hypot, atan2, copysign, ceil
from geometry import ease, bell
import navigation as nav, wallguard as walls
import land, expansion, island
import waterdrive

BREAKERS = ((-8.4, -5.8), (8.4, -5.8))
LIFT = (-11.38, -13.34)
from predator import Hunter, clamp, limit, toward, damp, BURN, FLIGHT

WAIT = 18.0
CAST = 0.437
# Leave a tiny horizontal component so yaw stays well-defined at the poles.
LOOK_LIMIT = pi / 2 - 0.001
WADE_DEPTH = 0.81
SWIM_DEPTH = 1.04
FLOAT_DEPTH = 1.17
HEAD_DEPTH = 0.44
SWIM_HEIGHT = 1.78
AIR_SECONDS = 60.0


from capture import Capture


from mission import Island


from field import Field

class Encounter(Hunter, Capture, Island, Field):
    def __init__(self, audio):
        self.audio = audio
        self.t = 0.0
        self.x = self.z = self.vx = self.vz = 0.0
        self.walk = self.cadence = self.pace = self.run = 0.0
        self.hp = 100
        self.stamina = 1.0
        self.oxygen = 1.0
        self.rise_blocked = False
        self.airless = self.dive_axis = self.swim_vy = 0.0
        self.lastroll = self.lasthit = self.lastthrow = self.crash = -100.0
        self.lastmiss = self.lastaction = self.jolt = -100.0
        self.roll = (0.0, 0.0)
        self.broken = False
        self.aim = None
        self.impact = []
        self.shakes = []
        self.flare = None
        self.release = -100.0
        self.airborne = False
        self.bait = False
        self.used = 0
        self.dx, self.dz = 8.45, -20.0
        self.speed = 0.0
        self.yaw = -0.92
        self.head = -0.89
        self.roar = -1.0
        self.bite = self.stagger = self.sniff = 0.0
        self.state = "stalk"
        self.enter = 0.0
        self.strikes = 0
        self.evades = 0
        self.lured = 0
        self.direct = 0.0
        self.damage_done = False
        self.first = True
        self.locked = False
        self.charge_eta = 99.0
        self.target = (0.0, 0.0)
        self.beat = 0.0
        self.pan = 0.087
        self.looked = -100.0
        self.facing = 0.0
        self.handle = 0.0
        self.low = False
        self.crouch = 0.0
        self.step_pending = None
        self.throwdir = 0.0
        self.orbit = 3.66
        self.distance_goal = 3.66
        self.elev = -0.105
        self.zoom = 0.745
        self.close = 0.0
        self.level = [0.0, 0.0]
        self.powered = -1.0
        self.interacting = -1
        self.near = -1
        self.alert = ""
        self.alert_until = -1.0
        self.result = ""
        self.car = 0.0
        self.outro = 0.0
        self.lift_time = 0.0
        self.running = False
        self.laststep = 0.0
        self.onedge = False
        self.wall = False
        self.preview = False
        self.floor = self.beastfloor = self.flare_y = 0.0
        self.ladder = self.climb = None
        self.grip = self.vertical = self.climb_phase = 0.0
        self.interact_held = False
        self.explore = False
        self.hidden = self.cover = self.high = False
        self.last_seen = (0.0, 0.0)
        self.aware = True
        self.replan = self.next_sense = 0.0
        self.path = []
        self.plan_mode = ""
        self.patrol_index = 0
        self.last_spotted = 0.0
        self.sees = True
        self.init_hunt()
        self.init_capture()
        self.island_init()
        self.field_init()

    @property
    def distance(self):
        return hypot(self.dx - self.x, self.dz - self.z)

    @property
    def active(self):
        return (
            self.release > 0.0
            and self.t >= self.release
            and self.t - self.release < BURN
        )

    @property
    def elapsed(self):
        return self.t - self.enter

    @property
    def dodging(self):
        return self.t - self.lastroll < 0.66

    @property
    def chest_deep(self):
        # The floor is the virtual foot plane. Vehicle, capture and fast
        # travel code can move the player without leaving a stale swim flag.
        return self.floor <= -WADE_DEPTH and not (
            self.ride or self.captured or self.pinned or self.climb or self.recovery
        )

    @property
    def swimming(self):
        return self.floor <= -SWIM_DEPTH and self.chest_deep

    @property
    def dive_depth(self):
        return max(0.0, -self.floor - FLOAT_DEPTH) if self.swimming else 0.0

    @property
    def submerged(self):
        return self.dive_depth >= HEAD_DEPTH

    def breathe(self, dt):
        if not self.submerged and not (self.ride and self.ride.stalled and self.ride.y < -1.67):
            self.airless = 0.0
            self.oxygen = min(1.0, self.oxygen + dt / 8.0)
            if not self.swimming:
                self.swim_vy = self.dive_axis = 0.0
            return
        previous = self.oxygen
        air = AIR_SECONDS * (3 if getattr(getattr(self, "exp", None), "dive_kit", False) else 1)
        rate = (1.25 if self.running else 1.0) / air
        self.oxygen = max(0.0, previous - rate * dt)
        if self.oxygen < 1e-10:
            self.oxygen = 0.0
        if self.explore:
            self.airless = 0.0
            return
        air_cue = "E to escape" if self.ride else "Hold X or Space to rise"
        if previous > 0.25 >= self.oxygen:
            self.note("Low oxygen   /   " + air_cue, 2.8)
        if previous > 0.10 >= self.oxygen:
            self.note("Surface now   /   " + air_cue, 3.0)
        if self.oxygen == 0:
            if previous > 0:
                self.note("Out of oxygen   /   " + air_cue, 3.0)
            elapsed = self.airless
            self.airless += max(0.0, dt - previous / rate)
            # A short rescue window, then progressively more harm each second.
            if self.airless >= 3 and int(self.airless) > int(elapsed):
                damage = min(9, 2 + int(self.airless))
                if self.ride:
                    # Wound normally routes hits to the chassis. Loss of air hurts the driver.
                    self.hp=max(0, self.hp-damage)
                    self.lasthit=self.t
                    self.audio.play("hit", gain=.68)
                    if self.hp<=0:
                        self.result="lost"
                        self.audio.play("lose")
                else:
                    self.wound(damage)

    def swim_direction(self, dx, dz):
        # Input is already in world axes. Only pitch the longitudinal part,
        # leaving strafing level. An explicit depth command takes precedence.
        if not self.dive_depth:
            return dx, dz, min(0, self.dive_axis)
        if self.dive_axis:
            return dx, dz, self.dive_axis
        x, z = sin(self.pan), -cos(self.pan)
        ahead = dx * x + dz * z
        shift = ahead * (cos(self.elev) - 1)
        return dx + x * shift, dz + z * shift, ahead * sin(self.elev)

    def swim_ceiling(self, x, z):
        bottom = nav.deck_bottom(x, z, self.gone)
        if bottom is not None:
            return min(-FLOAT_DEPTH - HEAD_DEPTH - 0.08, bottom - SWIM_HEIGHT)

    def enter_water(self, bed=None):
        """Settle under buoyancy after walking in, falling or leaving a boat."""
        if bed is None:
            bed = land.ground(self.x, self.z)
        afloat = self.swimming
        # Preserve the ankle-deep quarry and ease into the surface stroke.
        self.swim_vy = 0.0
        self.floor = (
            max(-FLOAT_DEPTH, bed + 0.27 * ease(-bed, SWIM_DEPTH, 0.27))
            if bed < -0.27
            else max(0.0, bed)
        )
        if self.swimming and not afloat:
            self.low = self.running = False
            self.lastroll = -100.0
            self.step_pending = None
            self.cancel_hand_actions()
            # A hard landing has already generated its larger impact.
            if self.vertical >= -4:
                self.splash(self.x, self.z, 0.74, 0.08)
                self.audio.play("land", gain=0.44)
                self.noise_event("walk")
        self.vertical = 0.0

    @property
    def ready(self):
        return self.t - self.lastthrow >= BURN + CAST

    @property
    def countdown(self):
        return max(0, WAIT - (self.t - self.powered))

    @property
    def near_lift(self):
        return hypot(self.x - LIFT[0], self.z - LIFT[1]) <= 2.8

    def note(self, txt, duration=1.65):
        self.alert = txt
        self.alert_until = self.t + duration

    def splash(self, x, z, force, shake=0.0):
        if land.ground(x, z) < -0.003 and not (force < 0.9 and self.floor > 0.16):
            self.impact.append((self.t, float(x), float(z), force))
        if shake:
            self.shakes.append((self.t, shake))

    def foot(self, x, z, strength):
        dist = hypot(self.x - x, self.z - z)
        if dist > 52:
            return
        power = clamp(15 / max(6.0, dist), 0.17, 1.23)
        self.splash(x, z, strength, power * strength)
        self.foot_count += 1
        dry = land.ground(x, z) > 0.01
        if dry:
            self.forest_steps = [f for f in self.forest_steps if f[0] > self.t - 1.42][
                -5:
            ]
            self.forest_steps.append(
                (self.t, x, nav.surface(x, z), z, strength, self.foot_count)
            )
        name = (
            ("trample" if strength > 1.12 else "stomp")
            if dry
            else ("run" if strength > 1.12 else "step")
        )
        self.positional(name, 0.85, (x, z))
        if dry and (
            self.foot_count % 3 == 1 or (strength > 1.12 and self.foot_count % 2)
        ):
            self.positional("branch", 0.60, (x, z))

    def action(self, dx, dz, throw=False, dodge=False, target=None):
        if throw and self.ride:
            self.driver_throw()
            return
        if (
            self.evacuating
            or self.recovery
            or self.ride
            or self.pinned
            or self.captured
            or self.result
            or self.climb
            or self.swimming
            or self.vertical < -0.2
        ):
            return
        if dodge and not self.dodging and self.t - self.lastroll > 0.84:
            if self.stamina < 0.32:
                self.note("Catch your breath", 0.82)
            else:
                if hypot(dx, dz) < 0.001:
                    # Without a direction, spring across the line of attack.
                    side = (
                        1.0
                        if (self.dx - self.x) * cos(self.pan)
                        + (self.dz - self.z) * sin(self.pan)
                        < 0
                        else -1.0
                    )
                    dx, dz = side * cos(self.pan), side * sin(self.pan)
                    if nav.bounds(self.x + 3.6 * dx, self.z + 3.6 * dz) != (
                        self.x + 3.6 * dx,
                        self.z + 3.6 * dz,
                    ):
                        dx, dz = -dx, -dz
                l = hypot(dx, dz)
                self.roll = (dx / l, dz / l)
                self.lastroll = self.lastaction = self.t
                self.stamina -= 0.32
                self.audio.play("dodge")
                self.noise_event("roll")
                self.splash(self.x, self.z, 0.48, 0.39)
                self.vx = self.vz = 0.0
        if throw and (self.active or self.knife_age < 0.55 or self.smoke_age < 0.74):
            return
        if throw:
            self.load_frac = -1.0
            if not self.ready:
                self.note(
                    "New flare in %.1f s"
                    % max(0.1, BURN + CAST + self.lastthrow - self.t),
                    0.72,
                )
            elif not self.dodging:
                self.flare_path = self.flare_ping = None
                self.flare_span = FLIGHT
                self.lastthrow = self.t
                self.audio.play("throw")
                self.release = self.t + CAST
                if target is None:
                    # Quick-throw across the rex's line of sight, away from the player.
                    side = (
                        1.0
                        if self.x < -3.0 or (self.x <= 3.0 and self.dx >= self.x)
                        else -1.0
                    )
                    target = (
                        self.x + side * 6.6,
                        self.z - min(9.0, max(4.0, self.distance * 0.48)),
                    )
                self.flare = nav.bounds(*target)
                self.flare_y = nav.landing(*self.flare, self.floor, self.gone)
                self.low = False
                self.throwdir = atan2(self.flare[0] - self.x, self.z - self.flare[1])
                self.airborne = True
                self.bait = True
                self.used += 1

    def next(self, state):
        self.state = state
        self.enter = self.t
        self.replan = 0.0
        self.stuck = 0.0
        if state == "roar":
            self.positional("roar", gain=0.91)
        elif state == "charge":
            self.strikes += 1
            self.locked = False
            self.charge_eta = 99.0
            self.positional("rush", gain=0.88)
        elif state == "huntflare":
            self.bait = False
            self.lured += 1
            self.damage_done = False
            self.positional("growl", gain=0.65)
            self.note("Distracted", 1.48)
        elif state == "snap":
            self.line_up()
            self.positional("snarl", gain=0.86)
        elif state == "recover":
            self.first = False
            self.direct = 1.0 if self.dx < self.x else -1.0
        elif state == "windup":
            self.positional("growl", gain=0.86)

    def find_ladder(self):
        self.ladder = None
        if self.dodging or self.vertical < -0.3 or self.t - self.lastthrow < 0.76:
            return
        for x, z, dx, dz, top in nav.LADDERS:
            if top < 7.0 and nav.TOWER in self.gone:
                continue
            u, v = self.x - x, self.z - z
            above = abs(self.floor - top) < 0.12
            if (
                abs(u * dz - v * dx) < 1.28
                and -0.18 < (u * dx + v * dz) * (1 if above else -1) < 1.95
            ):
                self.ladder = (x, z, dx, dz, top, above)
                return

    def climb_step(self, dt):
        x, z, dx, dz, h, down = self.climb
        ax, az = x - 0.43 * dx, z - 0.43 * dz
        base = nav.surface(ax, az)
        length = h - base
        duration = length / 1.61 + 0.80
        age = min(duration, self.t - self.climb_start)
        v = duration - age if down else age
        w = ease(v, duration - 0.51, duration)
        y = clamp((v - 0.29) * 1.61, 0.0, length)
        self.grip = ease(v, 0.0, 0.28) * (1 - w)
        self.climb_phase = (y - length) * pi / 0.30
        mount = ease(age, 0.0, 0.28)
        u = -0.43 + 1.32 * w
        self.x = self.start_x * (1 - mount) + (x + dx * u) * mount
        self.z = self.start_z * (1 - mount) + (z + dz * u) * mount
        self.floor = base + y + 0.09 * sin(w * pi)
        self.walk = self.run = self.crouch = self.vertical = 0.0
        self.low = self.running = False
        self.vx = self.vz = 0.0
        step = int(y / 0.30)
        if step != self.rung:
            self.rung = step
            self.noise_event("climb")
            self.audio.play("steel", pan=(-1) ** step * 0.16, gain=0.48)
        if age >= duration:
            self.climb = None
            self.grip = 0.0
            self.floor = base if down else h
            self.audio.play(
                "steel" if not down else "walk" if not base else "soil", gain=0.65
            )
            self.note(
                "Back on the ground"
                if down
                else "Lookout"
                if h < 7
                else "Conveyor bridge",
                1.5,
            )

    def walk_to(self, x, z, dx, dz):
        # Test the path as well as its endpoint. An impulse or a nearby
        # vehicle can push a player farther than a thin panel in one tick.
        steps = max(1, ceil(max(abs(dx), abs(dz)) / 0.2))
        dx, dz = dx / steps, dz / steps
        for _ in range(steps):
            doors = self.door_panels(x, z) if self.doors else None
            px, pz = nav.collide(
                x + dx,
                z + dz,
                self.floor,
                gone=self.gone,
                doors=doors,
                afloat=self.floor < 0,
            )
            if self.floor <= 0:
                # Stop under the span where the bank meets its abutment.
                deck = nav.province.bridge_at(px, pz, self.gone)
                if deck and deck > 1.8 and land.ground(px, pz) >= 0:
                    break
            if self.submerged:
                # Don't climb onto a jetty from below or squeeze between
                # its underside and a rising bank with no head clearance.
                ceiling = self.swim_ceiling(px, pz)
                if ceiling is not None:
                    if max(self.floor, land.ground(px, pz)) > ceiling + 1e-5:
                        break
            x, z = px, pz
        return x, z

    def move(self, dt, right, forward, sprint, interact):
        # The deck hangs for an instant after the final support fails.
        if self.t >= self.drop_at > 0.0:
            self.drop_at = -1.0
            if (self.climb and self.climb[4] < 7.0) or (
                self.floor > 1.9 and nav.on(nav.LOOKOUT, self.x, self.z, 0.8)
            ):
                self.climb = self.ladder = None
                self.grip = 0.0
                self.dropped = self.t
                self.vertical = -0.45
                self.lastroll = -100.0
                self.low = False
            if self.flare and self.flare_y == 6.6:
                self.flare_y = nav.surface(*self.flare)
        pressed = interact and not self.interact_held
        self.interact_held = interact
        if not self.climb:
            self.find_ladder()
            if self.ladder and pressed:
                self.climb = self.ladder
                self.climb_start = self.t
                self.start_x, self.start_z = self.x, self.z
                self.rung = -1
        if self.climb:
            self.climb_step(dt)
            return
        swimming = self.swimming
        bracing = self.swim_gun
        if bracing:
            sprint = False
        if sprint or self.dodging or self.t - self.lastthrow < 0.73 or self.floor < -0.55:
            self.low = False
        self.crouch = damp(self.crouch, float(self.low), 9.0, dt)
        a = self.t - self.lastroll
        up = 0.0
        if swimming:
            right, forward, up = self.swim_direction(right, forward)
        mag = max(1.0, hypot(right, forward, up))
        self.running = bool(
            sprint
            and (right or forward or up)
            and self.stamina > 0.024
            and not self.dodging
        )
        sp = 5.55 if self.running else 1.64 if self.low else 3.45
        if swimming:
            sp = 1.45 if bracing else 3.65 if self.running else 2.15
            if not bracing and getattr(getattr(self,"exp",None),"scooter",False) and self.charge>0:
                if right or forward or up:
                    self.charge=max(0.,self.charge-dt*.46)
                    sp=7.5 if self.running else 5.5
        elif self.floor < 0:
            sp *= 1.0 - 0.36 * ease(-self.floor, 0, SWIM_DEPTH)
        if getattr(self,"saddle",0.): sp *= 1.78
        if self.t < getattr(self,"coiled_until",-1):
            if self.shot_age < .15: self.coiled_until = -1
            else: sp *= .27
        if getattr(self,"mask_body",False):sp*=3.45 if self.running else 2.21
        if self.needs: sp*=.77 if (self.bleed or min(self.hunger,self.thirst)<18) else 1
        sp *= (1.0 - 0.43 * self.aim_blend) * (0.79 if self.hp < 31 else 1.0)
        if self.running:
            self.stamina = max(0.0, self.stamina - dt * 0.147)
            self.lastaction = self.t
        elif self.t - self.lastaction > 0.82:
            self.stamina = min(1.0, self.stamina + dt * 0.224)
        if self.dodging:
            # Difference of eased positions makes dodge distance independent of frame cadence.
            h = 3.75 * (ease(a, 0.018, 0.645) - ease(a - dt, 0.018, 0.645))
            dx, dz = h * self.roll[0], h * self.roll[1]
            if a >= 0.288 and a - dt < 0.288:
                self.splash(self.x, self.z, 0.67, 0.38)
            if a >= 0.46 and a - dt < 0.46:
                self.splash(self.x, self.z, 0.52, 0.52)
        else:
            response = 5.25 if swimming else 12.0
            self.vx = damp(self.vx, right * sp / mag, response, dt)
            self.vz = damp(self.vz, forward * sp / mag, response, dt)
            if swimming:
                self.swim_vy = damp(
                    self.swim_vy, up * sp / mag, 9.0 if up else 18.0, dt
                )
            dx, dz = self.vx * dt, self.vz * dt
        if swimming and self.dive_depth>6 and 532<self.x<1280 and 535<self.z<1280:
            # The outer trench carries a slow oscillating lateral current.
            dx+=dt*.41*sin(.22*self.t+self.z*.016)
            dz+=dt*.29*cos(.18*self.t+self.x*.021)
        sx, sz = self.shove
        dx += sx * dt
        dz += sz * dt
        self.shove = (damp(sx, 0, 6.3, dt), damp(sz, 0, 6.3, dt))
        oldx, oldz = self.x, self.z
        x, z = oldx + dx, oldz + dz
        self.onedge = (x, z) != nav.bounds(x, z, self.floor < 0)
        x, z = self.walk_to(oldx, oldz, dx, dz)
        self.wall = False
        if not self.broken and abs(x) < 3.69 and abs(z + 2.29) < 0.45:
            if abs(oldx) >= 3.69:
                x = copysign(3.69, oldx)
            else:
                z = -2.29 + copysign(0.45, oldz + 2.29)
                self.wall = bool(forward)
        if self.beastfloor - SWIM_HEIGHT < self.floor < self.beastfloor + 4.0:
            d = hypot(x - self.dx, z - self.dz)
            if 0.0001 < d < 2.37:
                push = 2.37 / d - 1
                x, z = self.walk_to(x, z, (x - self.dx) * push, (z - self.dz) * push)
        self.rise_blocked = False
        ceiling = -FLOAT_DEPTH
        for car in self.vehicles:
            if swimming and car.hull:
                keel = car.y - car.hull.draft - SWIM_HEIGHT
                if self.floor <= keel:
                    if car.outside(x, z, 0.305) != (x, z):
                        ceiling = min(ceiling, keel)
                    continue
            if abs(car.y - self.floor) < 2.3:
                px, pz = car.outside(x, z, 0.305)
                if px != x or pz != z:
                    x, z = self.walk_to(x, z, px - x, pz - z)
        self.x, self.z = x, z
        oldfloor = self.floor
        y = nav.landing(x, z, self.floor, self.gone if self.drop_at <= 0 else ())
        if getattr(getattr(self, 'exp', None), 'spans', None):
            y, ceiling = self.exp.deck(x, z, y, ceiling)
        if self.submerged and y > 0:
            cover = self.swim_ceiling(x, z)
            if cover is not None:
                ceiling = min(ceiling, cover)
                y = 0.0
        # A swimmer can pass below a high bridge without snapping to the
        # road. A walker on the same span still lands on the deck.
        if (
            y > 1.8
            and self.floor < y - 0.95
            and nav.province.bridge_at(x, z, self.gone)
            and land.ground(x, z) < 0
        ):
            y = 0.0
        if self.drop_at > 0 and nav.on(nav.LOOKOUT, x, z) and self.floor > 5.85:
            y = 6.6
        if self.floor - y > 0.08:
            self.vertical -= dt * 17.0
            self.floor += self.vertical * dt
        if self.floor - y <= 0.08:
            if self.vertical < -4:
                self.audio.play("soil" if y else "land", gain=0.92)
                self.noise_event("drop")
                self.fall_hit = self.t
                if self.t - self.dropped < 1.3:
                    self.hp = max(1, self.hp - 14)
                    self.shakes.append((self.t, 2.1))
                    self.audio.play("hit", gain=0.58)
                    self.note("Get clear of the wreckage", 1.5)
                self.splash(x, z, 0.85, 0.82)
            bed = land.ground(x, z) if y == 0.0 else y
            if swimming and bed <= -FLOAT_DEPTH:
                if getattr(island,"wrecks", None) and (z > 1600 or (x > 900 and z > 800)):
                    bed, ceiling = island.wrecks(x, z, self.floor, bed, ceiling)
                # The virtual feet are the lower bound. Keep the underwater
                # pose neutral on release, including under bridges and boats.
                target = self.floor + self.swim_vy * dt
                self.floor = max(bed, min(ceiling, target))
                self.rise_blocked = target > ceiling and ceiling < -FLOAT_DEPTH
                if self.floor != target:
                    self.swim_vy = 0.0
                self.vertical = 0.0
            elif bed < -0.27 and not getattr(self, "mask_body", False):
                self.enter_water(bed)
            else:
                self.floor = y
                self.vertical = 0.0
        dy = self.floor - oldfloor if swimming and self.swimming else 0.0
        actual = min(5.45, hypot(x - oldx, self.z - oldz, dy) / dt)
        self.walk = damp(self.walk, 0.0 if self.dodging else actual / 4.1, 11, dt)
        self.run = damp(self.run, 1.0 if self.running else 0.0, 7, dt)
        if not self.dodging:
            cadence = 4.13 + 1.86 * self.run if self.swimming else 9.68 + 2.41 * self.run
            self.pace += min(1.0, actual / 1.45) * dt * cadence
        if self.pace >= self.laststep + pi:
            self.laststep += pi
            side = -1 if int(self.laststep / pi) % 2 else 1
            if self.vertical < -0.1 or self.submerged:
                return
            if self.swimming:
                # The recovering hand enters the water every half stroke.
                dx, dz = sin(self.facing), -cos(self.facing)
                self.splash(
                    x + 0.77 * dx - side * 0.31 * dz,
                    z + 0.77 * dz + side * 0.31 * dx,
                    0.29 + 0.15 * self.run,
                )
                self.audio.play("walk", pan=side * 0.19, gain=0.46 + 0.26 * self.run)
                self.noise_event("walk")
                return
            cue = "steel" if self.high else "soil" if self.floor > 0.0 else "walk"
            self.audio.play(
                cue, pan=side * 0.16, gain=0.26 if self.low else 0.58 + 0.24 * self.run
            )
            self.noise_event(cue)
            self.step_pending = "R" if side > 0 else "L"

    def task(self, dt, interact):
        self.near = -1
        self.interacting = -1
        if self.captured or self.climb or self.floor > 5.0:
            interact = False
        if self.powered < 0:
            for i, (x, z) in enumerate(BREAKERS):
                if self.level[i] >= 1.0:
                    continue
                if hypot(x - self.x, z - self.z) < 2.68:
                    self.near = i
                    if interact and not self.dodging and self.t - self.lasthit > 0.42:
                        self.interacting = i
                        self.level[i] = min(1.0, self.level[i] + dt / 2.15)
                        if self.level[i] >= 1.0:
                            self.audio.play("power")
                            self.noise_event("lever")
                            self.near = self.interacting = -1
                            if min(self.level) >= 1.0:
                                self.powered = self.t
                                self.note("Power restored  /  Lift descending", 2.35)
                            else:
                                self.note("Breaker online", 1.45)
        else:
            self.car = ease(self.t - self.powered, 0.0, WAIT)
            if self.countdown == 0 and self.t - self.powered < WAIT + dt:
                self.audio.play("power")
                self.note("Lift ready", 1.5)
            if self.countdown == 0 and self.near_lift:
                self.near = 2
                if interact and not self.dodging:
                    self.interacting = 2
                    self.lift_time += dt
                    if self.lift_time >= 0.65:
                        self.audio.play("win")
                        self.result = "win"

    def attack(self):
        if self.damage_done:
            return
        self.damage_done = True
        x, z = self.target
        reach = hypot(self.x - x, self.z - z)
        blocked = (
            not self.broken and abs(x) < 3.55 and -2.67 <= z <= 1.2 and self.dz < -3.0
        )
        if blocked:
            self.destroyed[nav.FENCE] = (self.t, sin(self.head), cos(self.head))
            self.gone = self.gone.union(self.destroyed)
            self.broken = True
            self.crash = self.t
            self.audio.play("crash", gain=0.65)
            self.splash(clamp(x, -2.0, 2.0), -2.24, 1.12, 4.8)
        contact = hypot(
            self.dx + 5.25 * sin(self.head) - self.x,
            self.dz + 5.25 * cos(self.head) - self.z,
        )
        if (
            reach < 1.44
            and contact < 1.82
            and 3.96 <= self.distance <= 6.37
            and self.vertical >= -0.2
            and self.jaw_aim
            and not self.submerged
            and not self.explore
            and not self.pinned
            and not self.evacuating
            and self.t > self.safety
            and not self.in_smoke
            and not (
                expansion.sheltered(self.x, self.z)
                and not expansion.sheltered(self.dx, self.dz)
            )
            and not self.dodging
            and not self.hidden
            and not self.climb
            and not self.high
            and not walls.hits(
                self,
                "rex",
                self.dx,
                self.beastfloor + 2.6,
                self.dz,
                self.x,
                self.floor + 0.9,
                self.z,
            )
            and not nav.blocked(
                self.dx,
                self.beastfloor + 2.6,
                self.dz,
                self.x,
                self.floor + 0.9,
                self.z,
                gone=self.gone,
            )
        ):
            if self.ride:
                self.wildlife_damage(41)
                self.positional("chomp", 1.0, (x, z))
            else:
                self.catch(blocked)
        else:
            self.lastmiss = self.t
            self.positional("chomp", 0.83, (x, z))
            # Teeth skim the shallows, or scatter the wet soil on a miss.
            if contact < 6.8 and not self.high:
                if land.ground(x, z) < -0.003:
                    self.splash(x, z, 0.74)
                else:
                    self.forest_steps.append(
                        (self.t, x, nav.surface(x, z), z, 0.64, self.strikes)
                    )
            self.evades += 1
            self.shakes.append((self.t, 1.42))
            self.note("Narrow escape" if self.dodging else "Evaded", 1.0)

    def look(self, dx, dy):
        if dx or dy:
            self.looked = self.t
        if self.weapon == 4:
            dx *= 1.0 - 0.69 * self.aim_blend
            dy *= 1.0 - 0.69 * self.aim_blend
        self.pan = (self.pan + 0.0044 * dx + pi) % (2 * pi) - pi
        self.elev = clamp(self.elev - 0.0039 * dy, -LOOK_LIMIT, LOOK_LIMIT)

    def focus_rex(self):
        self.pan = (
            atan2(
                self.dx + sin(self.head) * 2.85 - self.x,
                self.z - self.dz - cos(self.head) * 2.85,
            )
            - 0.082
        )
        self.elev = clamp(
            (1.17 + self.beastfloor - self.floor) / (self.distance + 3.0) - 0.052,
            -0.83,
            0.36,
        )

    def view(self, dt):
        self.orbit = damp(
            self.orbit,
            min(self.distance_goal, 3.05) if self.low else self.distance_goal,
            8.0,
            dt,
        )
        self.zoom = damp(
            self.zoom, 0.775 - 0.062 * self.run - 0.056 * float(self.dodging), 5.0, dt
        )

    def tick(self, dt, right=0.0, forward=0.0, sprint=False, interact=False):
        if self.result:
            self.outro += dt
            return
        self.t += dt
        self.impact = [v for v in self.impact if v[0] > self.t - 3.65][-10:]
        self.shakes = [v for v in self.shakes if v[0] > self.t - 0.82]
        self.combat_tick(dt)
        if self.watching is not None and not (self.captured or self.pinned or self.ride):
            self.walk=0.
        elif self.overturn or self.recovery:
            self.crash_step(dt)
        elif self.ride:
            self.wheel_tick(dt, right, forward, sprint)
        elif getattr(self,"exp",None) and self.exp.chute:
            self.exp.descend(dt,right,forward)
        elif self.captured:
            self.carried(dt)
        elif not self.pinned and not self.evacuating:
            self.move(dt, right, forward, sprint and not self.aiming, interact)
        waterdrive.water_tick(self, dt)
        self.breathe(dt)
        if self.result:
            return
        self.driver_tick(dt)
        self.field_tick(dt, interact)
        self.field_events(dt)
        self.claw_tick(dt)
        self.ecology(dt)
        if self.ride and not self.overturn:
            self.wildlife_contact(dt)
        if self.result:
            return
        if (
            not self.captured
            and 1.28 < self.t - self.land_at < 1.98
            and not self.dodging
            and not self.walk > 0.045
            and self.t - self.lastthrow > 0.76
        ):
            self.facing = toward(
                self.facing, atan2(self.dx - self.x, self.z - self.dz), dt * 5.1
            )
        self.dinosaur(dt)
        if self.wild_hidden:self.hidden=True
        if not self.result and not self.wilds and not self.story:
            self.task(dt, interact and not self.pinned)
        self.chase_view(dt)
        self.view(dt)
        danger = max(
            1.0 if self.raider or self.overturn or self.captured else 0.0,
            self.close,
            0.88
            if self.state in ("ram", "charge")
            else 0.54
            if self.state in ("track", "breach", "search")
            else 0.0,
        )
        volume = (
            (0.69 if self.ready else 0.41)
            if not self.active
            else clamp(
                3.5 / (1.0 + hypot(self.x - self.flare[0], self.z - self.flare[1])),
                0.05,
                0.82,
            )
        )
        if hasattr(self.audio, "engine"):
            self.audio.engine(
                None if (self.overturn and self.overturn.strong) or (self.ride and self.ride.stalled) else self.ride
            )
        if hasattr(self.audio, "immersion"):
            self.audio.immersion(
                self.submerged or getattr(self.ride,"diving",False),
                -self.floor if getattr(self.ride,"diving",False) else self.dive_depth,
                self.oxygen, self.walk, dt
            )
        self.audio.update(
            dt,
            volume if self.lit_flare or self.active else 0.0,
            danger * 0.27 if self.explore else danger,
        )
        if getattr(self,"exp",None):self.exp.tick(dt)
