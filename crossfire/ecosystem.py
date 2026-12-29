"""Island wildlife. Senses and route plans are staggered over the herd."""

from math import atan2, cos, hypot, pi, sin

import awareness
import instinct
import marine
import land
import navigation as nav
import wallguard as walls
from fieldguide import CLEARINGS, WOODLAND, POOLS, GRAZERS, HUNTERS, MEASURES, NAMES, PACK, RANGES, SMALL
from geometry import bell, ease
from predator import damp, toward

try:
    import expansion
except ImportError:
    expansion = None

# torso Y, radius, head Y, muzzle reach, head radius, stride, health, body width
BODY = {
    "raptor": (1.03, 0.41, 1.48, 1.04, 0.25, 2.2, 74, 0.34),
    "dilo": (1.21, 0.48, 1.61, 1.25, 0.32, 2.45, 95, 0.41),
    "carno": (2.15, 0.92, 2.60, 2.05, 0.62, 3.8, 360, 0.83),
    "trike": (1.3, 1.0, 1.34, 2.12, 0.75, 2.5, 460, 1.0),
    "brach": (2.63, 1.4, 6.92, 3.71, 0.52, 3.5, 1200, 1.28),
}
LABEL = {
    "raptor": "Velociraptor",
    "dilo": "Dilophosaurus",
    "carno": "Carnotaurus",
    "trike": "Triceratops",
    "brach": "Brachiosaurus",
}


BODY.update(MEASURES)
LABEL.update(NAMES)


def rng_point(x, z, k):
    if k == "mosa":
        return instinct.lagoon(x, z)
    w = BODY[k][-1]
    for j in range(50):
        a = j * 2.399
        r = 0.59 * j**0.67
        u, v = x + r * sin(a), z + r * cos(a)
        if hypot(u - x, v - z) > 8:
            break
        # Use walking clearance here too. Treating every spawn as a tall
        # dinosaur used to relocate small hunters outside covered rooms.
        if abs(u) < 3.45 + w and abs(v + 2.29) < 0.12 + w:
            continue
        p, q = nav.collide(u, v, nav.surface(u, v), w, k not in SMALL)
        if abs(p - u) + abs(q - v) < 0.05:
            return p, q
    return nav.bounds(x, z)


class Animal:
    def __init__(a, k, x, z, i, yaw):
        a.uid = i
        a.kind = k
        a.x, a.z = rng_point(x, z, k)
        a.home = (a.x, a.z)
        a.draft = 0.88 * min(BODY[k][0], BODY[k][2])
        a.y = (
            nav.wading(a.x, a.z, a.draft)
            if k not in ("ptera", "mosa")
            else nav.surface(a.x, a.z)
        )
        a.phase = i * 1.38
        a.speed = 0.0
        a.yaw = yaw
        a.hp = BODY[k][-2]
        a.age = 0.0
        a.hit = 30.0
        a.mode = "idle"
        a.geo = False
        a.angry = a.scared = a.knows = a.cool = a.fed = -1.0
        a.seen = False
        a.last = a.home
        a.think = .014 * (i % 9)
        a.react_until = a.watch_until = a.look_until = -1.
        a.observation = None
        a.gaze = a.hunt_bearing = a.bank_turn = a.stalled = 0.
        a.alert_radius = 0
        a.role = -1
        a.detour_side = 1 if i%2 else -1
        a.normal_hp = a.hp
        a.plan = 0.0
        a.route = []
        a.next_call = 0.8 + i % 9 * 0.61
        a.target = None
        a.loiter = 2.61 + i % 3
        a.path_pos = 0
        a.goal = a.home
        a.lunge = (a.x, a.y, a.z)
        a.lunge_to = a.lunge
        a.done = False
        a.perch = None
        a.jump_at = -1
        a.sedated = a.dazzled = a.test_wall = a.bash = a.trace = -1.0
        a.bank = a.pitch = 0.0
        a.cover_spot = None
        a.revisit = -1.0
        a.repel = False
        a.danger = a.home
        if k == "ptera":
            a.y += 7.4
        elif k == "mosa":
            marine.equip(a, "Mosasaurus")
        if k in NAMES:
            a.think = 0.016 * (i % 13)
            a.next_call = 0.6 + i % 5 * 0.65

    def ground_at(a, x, z):
        return nav.wading(x, z, a.draft, a.y)

    def change(a, state):
        if a.mode != state:
            a.mode = state
            a.age = 0.0
            a.done = False

    def turn(a, x, z, dt, pace=4.9):
        a.yaw = toward(a.yaw, atan2(x - a.x, z - a.z), dt * pace)

    def dist(a, x, z):
        return hypot(x - a.x, z - a.z)

    def step(a, g, dt, x, z, speed, commit=False):
        k = a.kind
        big = k not in SMALL
        r = BODY[k][-1]
        if not commit and a.perch is None:
            if g.t >= a.plan:
                a.plan = g.t + 0.82 + 0.056 * (a.uid % 5)
                a.route = []
                # Use the same body width and elevation for the straight
                # line test as for airborne contact. This catches raised
                # foundations as well as narrow walls at close quarters.
                if (
                    a.dist(x, z) > 1.0
                    and walls.flight(g, k, a.x, a.y, a.z, x, nav.surface(x, z), z)[3]
                ):
                    a.route = nav.route(a.x, a.z, x, z, g.gone, small=not big)
            while a.route and a.dist(*a.route[0]) < 0.82:
                a.route.pop(0)
            if a.route:
                x, z = a.route[0]
            elif a.seen and g.t < getattr(a, "gun_risk", -1) and k in PACK:
                # Weave between shots. A committed jump is not steerable.
                if a.dist(x,z)>5.75 and hypot(x-g.x,z-g.z)<7:
                    lateral=(1.45+.35*awareness.tier(g))*sin(3.6*g.t+a.uid)
                    x+=lateral*cos(a.yaw)
                    z-=lateral*sin(a.yaw)
        if a.perch is not None:
            x, z = nav.bounds(x, z)
            if not nav.on(a.perch, x, z, -0.28):
                x, z = a.perch[:2]
        vx, vz = x - a.x, z - a.z
        if not commit:
            for o in g.local_herd:
                if o is a or not o.hp or abs(o.y - a.y) > 2.0:
                    continue
                d = a.dist(o.x, o.z)
                sep = r + BODY[o.kind][-1] + 0.51
                if d < sep:
                    repel = (sep - d) * max(1.2, hypot(vx, vz)) * 1.6 / max(0.18, d)
                    vx += (a.x - o.x) * repel
                    vz += (a.z - o.z) * repel
            before = a.yaw
            a.turn(a.x + vx, a.z + vz, dt, 2.7 if big else 5.2)
            a.bank_turn = damp(a.bank_turn, (a.yaw-before)/max(.005,dt), 6.3, dt)
            speed *= 0.21 + 0.79 * ease(cos(atan2(vx, vz) - a.yaw), -0.14, 0.86)
        if a.hp < getattr(a, "full", a.normal_hp) * .4:
            speed *= .86 + .11 * sin(a.phase) * a.detour_side
        a.speed = damp(a.speed, speed, 8.0, dt)
        dx, dz = sin(a.yaw) * a.speed * dt, cos(a.yaw) * a.speed * dt
        px, pz = a.x + dx, a.z + dz
        if a.perch is not None:
            if not nav.on(a.perch, px, pz, -0.25):
                return
        elif big and expansion and expansion.sheltered(px, pz):
            a.plan = 0 if a.plan < g.t else a.plan
            a.yaw += dt * 2.6
            return
        else:
            px, pz = walls.walk(g, k, a.x, a.z, a.y, px, pz, a.yaw)
        d = a.dist(px, pz)
        if not commit and a.perch is None:
            if speed > 1. and d < .17*dt*a.speed:
                a.stalled += dt
                if a.stalled>.53:
                    awareness.escape_route(a,g,x,z)
            elif a.stalled:
                a.stalled=max(0,a.stalled-2*dt)
        if d > 0.44:
            return
        a.x, a.z = px, pz
        if a.perch is None:
            a.y = a.ground_at(px, pz)
        phase = a.phase
        a.phase += min(d, 0.22) * 2 * pi / BODY[k][5]
        if int(phase / pi) != int(a.phase / pi) and a.dist(g.x, g.z) < 20 and d > 0.001:
            if a.y < 0.01 and land.ground(px, pz) < 0:
                g.splash(px, pz, 0.51 if big else 0.18)
            elif a.perch is None and k in HUNTERS:
                side = (.43 if big else .15) * (1 if cos(a.phase)>0 else -1)
                awareness.imprint(g, px+side*cos(a.yaw), a.y, pz-side*sin(a.yaw),
                                  a.yaw, .31 if big else .1)
            if a.dist(g.x, g.z) < 13 and not g.preview:
                g.sound_at(
                    "soil" if a.y > 0 else "walk", a.x, a.z, 0.33 if not big else 0.52
                )
            if big and a.dist(g.x, g.z) < 10:
                g.shakes.append((g.t, 0.41 if k != "brach" else 0.91))

    def hurt(a, g, amount, source=None):
        if a.hp <= 0:
            return
        a.hp = max(0, a.hp - int(amount))
        a.hit = 0.0
        if not a.hp:
            a.change("dead")
            a.fallen = g.t
            if a.perch is None and a.kind != "mosa":
                a.y = a.ground_at(a.x, a.z)
            a.speed = 0.0
            if source is None:
                g.kills += 1
            else:
                g.hunts += 1
            g.sound_at("fall", a.x, a.z, 0.73)
            if g.pin_actor is a:
                g.free_pin()
            return
        if source is None:
            a.angry = g.t + 13
            a.react_until = g.t
            a.watch_until = g.t + awareness.persistence(g)
            a.observation = g.x,g.z
            a.probe = g.t+1.8
            a.course = (g.vx,g.vz)
            a.search_i = 0
            a.gun_risk = g.t + 7
            a.wounded_side = -1 if sin(atan2(g.x-a.x,g.z-a.z)-a.yaw)<0 else 1
            a.last = g.x, g.z
            a.knows = g.t + 10
        if a.kind == "mosa" and amount >= 24:
            # A solid hit turns a committed attacker away before the bite.
            a.cool = g.t + 5
            a.change("dive")
            if g.marine_focus is a:
                g.marine_focus = None
                g.sea_ready = max(g.sea_ready, g.t + 3)
                g.note(a.marine + " driven off")
            return
        if a.kind == "brach" or (a.kind == "raptor" and a.hp < 32):
            a.scared = g.t + 3.2
        if (
            amount >= 24
            and a.mode not in ("pin", "pounce", "clutch")
            and (a.kind != "carno" or amount >= 62)
        ):
            if a.mode == "spring":
                a.y = a.ground_at(a.x, a.z)
            a.change("hurt")
            a.cool = max(a.cool, g.t + 0.68)

    def sense(a, g):
        t = g.t
        d = a.dist(g.x, g.z)
        k = a.kind
        agro = k in HUNTERS or k in NAMES or (k == "trike" and (t < a.angry or d < 3.2))
        see = agro and awareness.visible(a,g,d)
        if see:
            see = not nav.blocked(
                a.x,
                a.y + BODY[k][2],
                a.z,
                g.x,
                g.floor + 1.0,
                g.z,
                not g.broken,
                gone=g.gone,
            )
        if see and g.scenario == "ambush" and t < 10:
            see = False
        if (
            g.ride
            and not g.explore
            and t > g.grace
            and abs(g.ride.speed) > 2
            and d < 37.0
            and k in HUNTERS
            and not g.wild_hidden
        ):
            a.last = (g.x, g.z)
            a.knows = t + 2.85
        previous = a.seen
        a.seen = see
        if see:
            a.last = (g.x, g.z)
            a.knows = t + 3.7
            if k == "raptor":
                g.pack_evidence = (g.x, g.z, t)
        elif k == "raptor" and t - g.pack_evidence[2] < 1.35 and d < 22 and t > g.grace:
            a.last = g.pack_evidence[:2]
            a.knows = t + 2.35
        if agro and not g.explore and t>g.grace:
            awareness.react(a,g,d,previous)
        instinct.sense(a, g, see, previous)
        if a.target and not a.target.hp:
            a.target = None
        if k in PACK and a.dist(g.dx, g.dz) < 8.8 and not g.pinned:
            a.scared = t + 2.35
        if g.roar > 0 and g.roar < 0.8 and a.dist(g.dx, g.dz) < 29:
            a.scared = t + 3.2
        if k == "brach":
            if a.dist(g.dx, g.dz) < 13 or any(
                b.kind == "carno" and b.hp and a.dist(b.x, b.z) < 10
                for b in g.local_herd
            ):
                a.scared = t + 3.7
        if k == "trike" and a.dist(g.dx, g.dz) < 9.4 and g.t > g.herd_time:
            g.herd_time = g.t + 3.7
            g.sound_at("trike", a.x, a.z, 0.85)
            if (
                a.dist(g.dx, g.dz) < 6.8
                and not g.captured
                and a.reach(g, g.dx, g.beastfloor + 2.25, g.dz)
            ):
                g.rex_daze = t + 0.83
            a.scared = t + 2.5
        if (
            t >= a.fed
            and not a.target
            and k in ("carno", "trike", "raptor")
            and not (see and d < 12)
        ):
            for b in g.local_herd:
                if b is a or not b.hp or b.perch is not None:
                    continue
                if (
                    (k == "raptor" and b.kind == "trike")
                    or (k == "carno" and b.kind in ("trike", "dilo", "raptor"))
                    or (k == "trike" and b.kind == "carno")
                    or (
                        g.wilds
                        and k in ("carno", "raptor")
                        and b.kind in GRAZERS
                        and b.kind != "brach"
                    )
                ):
                    if a.dist(b.x, b.z) < (8.5 if k != "carno" else 18.5) and a.reach(
                        g, b.x, b.y + 1, b.z
                    ):
                        a.target = b
                        break

    def reach(a, g, x, y, z):
        # Re-check at impact. Sight and melee reach differ at door frames
        # and the player may have moved behind cover during the wind-up.
        height = a.y + min(1.65, BODY[a.kind][0])
        return not walls.hits(g, a.kind, a.x, height, a.z, x, y, z)

    def leap(a, g, x, z, y, dur, reason):
        a.lunge = (a.x, a.y, a.z)
        a.lunge_to = (x, y, z)
        a.jump = reason
        a.jump_length = dur
        a.change("pounce")
        a.speed = 0

    def jump_step(a, g, dt):
        u = min(1, a.age / a.jump_length)
        x, y, z = a.lunge
        vx, vy, vz = a.lunge_to
        # Pull up at the rail before arcing over the deck. Reverse the
        # timing to clear the edge before dropping to the quarry floor.
        forward, lift = u, u
        if a.jump == "up":
            forward, lift = ease(u, 0.33, 0.95), ease(u, 0.0, 0.59)
        elif a.jump == "down":
            forward, lift = (
                1.0 - ease(1.0 - u, 0.33, 0.95),
                1.0 - ease(1.0 - u, 0.0, 0.59),
            )
        px = x + (vx - x) * forward
        pz = z + (vz - z) * forward
        if a.jump == "fall":
            # A failed leap sheds horizontal velocity at the wall.
            a.y = y + (vy - y) * u * u
        else:
            py = (
                y
                + (vy - y) * lift
                + 4 * u * (1 - u) * (0.94 if a.jump == "bite" else 1.68)
            )
            a.x, a.y, a.z, blocked = walls.flight(
                g, a.kind, a.x, a.y, a.z, px, py, pz, vault=a.jump in ("up", "down")
            )
            if blocked:
                if a.perch and (
                    not nav.on(a.perch, a.x, a.z)
                    or (a.perch == nav.LOOKOUT and nav.TOWER in g.gone)
                ):
                    a.perch = None
                ground = a.perch[5] if a.perch else a.ground_at(a.x, a.z)
                a.lunge = (a.x, a.y, a.z)
                a.lunge_to = (a.x, ground, a.z)
                a.age = 0.0
                a.jump = "fall"
                a.jump_length = max(0.12, (max(0.0, a.y - ground) / 6.0) ** 0.5)
                return
        if u < 1:
            return
        if a.jump == "up":
            a.perch = a.jumpdeck
            a.cool = g.t + 0.78
            a.change("call")
        elif a.jump == "fall":
            a.change("hurt")
            a.cool = g.t + 1.2
        elif a.jump == "down":
            a.perch = None
            a.change("idle")
        else:
            if (
                a.dist(g.x, g.z) < 1.55
                and abs(a.y - g.floor) < 1.42
                and g.can_hit()
                and not g.dodging
                and a.reach(g, g.x, g.floor + 1.0, g.z)
            ):
                if g.ride:
                    g.wildlife_damage(14)
                    a.change("hurt")
                    a.cool = g.t + 3.5
                    return
                g.pin(a)
                return
            if g.dodging and a.dist(g.x, g.z) < 5:
                g.evades += 1
            a.change("hurt")
            a.cool = g.t + 2.8
        if not a.perch:
            a.y = a.ground_at(a.x, a.z)
            a.x, a.z = walls.walk(g, a.kind, a.x, a.z, a.y, a.x, a.z, a.yaw)

    def tick(a, g, dt):
        if hasattr(a,"breed") and getattr(g,"exp",None) and g.exp.pursue(a,dt):return
        a.age += dt
        a.hit += dt
        t = g.t
        k = a.kind
        m = a.mode
        d = a.dist(g.x, g.z)
        if not a.hp:
            if k == "mosa":
                # Let a submerged carcass float up as it rolls onto its side.
                a.y += max(-dt, min(0.53 * dt, -1.01 * a.scale[1] - a.y))
            return
        if g.preview:
            a.phase += dt * 2
            return
        if t < a.sedated or t < a.dazzled:
            if g.pin_actor is a:
                g.free_pin()
            a.change("sleep" if t < a.sedated else "hurt")
            a.seen = False
            a.knows = -1
            a.speed = 0
            if k != "mosa" and not a.perch:
                a.y = max(a.ground_at(a.x, a.z), a.y - dt * 6.3)
            return
        if k == "mosa":
            marine.tick(a, g, dt)
            return
        if m == "sleep":
            a.change("idle")
            m = a.mode
            a.cool = t + 1.11
        if g.wild_hidden or g.in_smoke or g.explore:
            a.seen = False
        if d<5 and t<g.grace and not g.explore and not g.wild_hidden and k in HUNTERS and m in ("idle","walk","stalk","hide","feed"):
            # Activation grace protects the player but the animal still
            # orients and makes a threat display instead of standing inert.
            if t>=a.think:
                a.think=t+.13
                if a.reach(g,g.x,g.floor+1,g.z):
                    a.gaze=atan2(g.x-a.x,g.z-a.z)
                    a.look_until=t+.23
                    a.change("stalk")
            if t<a.look_until:
                a.turn(g.x,g.z,dt,5)
                a.speed=0
                return
        if d<4 and not a.seen and t>g.grace and t>a.look_until and t>getattr(a,"check_near",0):
            a.think=t
            a.check_near=t+.11
        if k in NAMES:
            if m != "hurt" or a.age > 0.38:
                instinct.tick(a, g, dt, d)
            return
        if m == "pounce":
            a.jump_step(g, dt)
            return
        if m == "pin":
            if g.pin_actor is not a:
                a.change("hurt")
                return
            px = g.x - 0.65 * sin(g.pin_yaw)
            pz = g.z - 0.65 * cos(g.pin_yaw)
            a.x, a.z = walls.walk(g, k, a.x, a.z, g.floor, px, pz, g.pin_yaw)
            a.y = g.floor
            a.yaw = g.pin_yaw
            return
        if a.perch and (
            (a.perch == nav.LOOKOUT and nav.TOWER in g.gone)
            or (g.floor < 5 and not g.climb)
        ):
            x, z, _, width, angle, _ = a.perch
            side = (a.z - z) * cos(angle) - (a.x - x) * sin(angle)
            dist = (width + 1.23) * (1 if side >= 0 else -1) - side
            px, pz = nav.bounds(a.x - dist * sin(angle), a.z + dist * cos(angle))
            a.yaw = atan2(px - a.x, pz - a.z)
            a.leap(g, px, pz, a.ground_at(px, pz), 0.81, "down")
            return
        if m == "hurt" and a.age < 0.38:
            return
        if t >= a.think:
            a.think = t + (.085 if d<7 else .165 if d<27 else .35) + .011*(a.uid%4)
            a.sense(g)
        if m == "windup":
            if a.age < 0.55:
                return
            if k == "raptor":
                x, z = a.lock
                if not a.reach(g, x, a.y + 1.1, z):
                    a.change("hurt")
                    a.cool = t + 1
                    return
                a.leap(g, x, z, a.y if a.perch else a.ground_at(x, z), 0.49, "bite")
                return
            a.change("spit" if k == "dilo" else "charge")
            a.speed = 0.0
            return
        if m == "spit":
            if a.age > 0.34 and not a.done:
                a.done = True
                origin = (a.x + 1.05 * sin(a.yaw), a.y + 1.56, a.z + 1.05 * cos(a.yaw))
                # Match the parabola in effects.inc. Check the muzzle as
                # well as the arc to prevent firing across a thin wall.
                p = origin
                if a.reach(g, *p):
                    for n in range(1, 9):
                        u = n / 8
                        q = [s + (e - s) * u for s, e in zip(origin, a.lock_y)]
                        q[1] += 2.95 * u * (1 - u)
                        if walls.hits(g, k, *p, *q):
                            break
                        p = q
                    else:
                        g.venom.append((t, origin, a.lock_y))
                        g.sound_at("venom", a.x, a.z, 0.89)
            if a.age > 0.84:
                a.change("idle")
                a.cool = t + 5.6
            return
        if m == "charge":
            a.step(g, dt, *a.lock, 9.3 if k == "carno" else 7.6, True)
            if (
                d < 2.53
                and g.can_hit()
                and abs(a.y - g.floor) < 1.7
                and not g.dodging
                and not g.explore
                and a.reach(g, g.x, g.floor + 0.83, g.z)
            ):
                g.wound(27 if k == "carno" else 21, a, 2.6)
                a.done = True
            if a.age > 1.38 or a.dist(*a.lock) < 0.64 or a.done:
                a.change("hurt")
                a.cool = t + 3.8
            return
        if m == "attack":
            b = a.target
            if a.age >= 0.28 and not a.done:
                a.done = True
                if (
                    b
                    and b.hp
                    and a.dist(b.x, b.z) < 3.76
                    and a.reach(g, b.x, b.y + 1.0, b.z)
                ):
                    b.hurt(g, 46 if k == "raptor" else 97, a)
                    g.sound_at("hit", b.x, b.z, 0.62)
                    if not b.hp:
                        a.change("feed")
                        a.fed = t + 6.2
                        return
                    if b.kind == "trike":
                        b.target = a
            if a.age > 0.81:
                a.change("idle")
                a.cool = t + 1.62
            return
        if m == "feed" and a.age < 3.1 and not (a.seen and d<6):
            return
        if (
            t > a.next_call
            and d < 26
            and (k != "raptor" or a.uid == g.leader or t - a.next_call > 1.0)
        ):
            a.next_call = t + 5.1 + (a.uid % 3) * 1.33
            g.sound_at(
                k if k != "raptor" else ("clicks" if a.uid != g.leader else "raptor"),
                a.x,
                a.z,
                0.59,
            )
        if (
            k == "brach"
            and d < 1.69
            and a.speed > 2.1
            and not g.explore
            and abs(g.floor - a.y) < 1.4
            and g.can_hit()
            and a.reach(g, g.x, g.floor + 0.86, g.z)
        ):
            g.wound(12, a, 1.8)
        if t < a.scared:
            ux, uz = (g.dx, g.dz) if a.dist(g.dx, g.dz) < 14 else (g.x, g.z)
            if k == "brach":
                threats = [(g.dx, g.dz)] + [
                    (b.x, b.z) for b in g.local_herd if b.kind == "carno" and b.hp
                ]
                if t < a.angry or t - g.last_gun < 6.0:
                    threats.append((g.x, g.z))
                ux, uz = min(threats, key=lambda p: a.dist(*p))
            ax = atan2(a.x - ux, a.z - uz) + 0.41 * sin(a.uid * 3.1)
            a.change("flee")
            a.step(g, dt, *nav.bounds(a.x + 6 * sin(ax), a.z + 6 * cos(ax)), 5.6)
            return
        if instinct.distract(a, g, dt) or instinct.batter(a, g, dt):
            return
        if awareness.hesitate(a,g,dt):
            return
        if a.target and a.target.hp and not (a.seen and d < 10.8):
            b = a.target
            if a.dist(b.x, b.z) > 21.0:
                a.target = None
            elif a.dist(b.x, b.z) > (1.6 if k == "raptor" else 2.86) or not a.reach(
                g, b.x, b.y + 1.0, b.z
            ):
                a.change("run")
                a.step(g, dt, b.x, b.z, 4.48)
                return
            else:
                a.turn(b.x, b.z, dt)
                a.speed = 0.0
                if t > a.cool:
                    a.change("attack")
                else:
                    a.change("call")
                return
        if (
            a.knows > t
            and not g.explore
            and not g.evacuating
            and k != "brach"
            and t > g.grace
            and not g.captured
        ):
            x, z = a.last
            if (
                k == "raptor"
                and a.seen
                and not g.wild_hidden
                and g.floor > 5.65
                and not g.climb
                and not a.perch
                and t > a.cool
            ):
                for deck in nav.PLATFORMS:
                    if nav.on(deck, g.x, g.z):
                        if d < 5.3:
                            # Spring from the railing supports to the deck.
                            target = (
                                g.x * 0.9 + deck[0] * 0.1,
                                g.z * 0.9 + deck[1] * 0.1,
                            )
                            a.jumpdeck = deck
                            a.leap(g, *target, deck[5], 0.86, "up")
                            return
            high = abs(a.y - g.floor) > 2.45
            if (
                a.seen
                and not high
                and t > a.cool
                and not g.pinned
                and t > g.safety
                and not g.in_smoke
            ):
                can = (
                    (
                        k == "raptor"
                        and not g.ride
                        and a.uid == g.leader
                        and d < 4.95
                        and t >= g.next_pin
                    )
                    or (k == "dilo" and d < 14)
                    or (k in ("carno", "trike") and d < 10.8)
                )
                if can and a.reach(g, x, g.floor + 1.14, z):
                    # Aim where the runner will be, then commit so a dodge
                    # still works. Never project an attack through a wall.
                    if not g.ride and d>2.4:
                        lead=min(.63,d*.12)*(.39+.15*awareness.tier(g))
                        px,pz=x+g.vx*lead,z+g.vz*lead
                        if a.reach(g,px,g.floor+1.14,pz):
                            x,z=px,pz
                    a.lock = x, z
                    a.lock_y = (x, g.floor + 1.14, z)
                    a.yaw = atan2(x - a.x, z - a.z)
                    a.change("windup")
                    a.speed = 0.0
                    g.sound_at(k, a.x, a.z, 0.92)
                    if k == "raptor":
                        g.next_pin = t + 4.8 * .84**(awareness.tier(g)-2)
                    return
            angle = atan2(a.x - x, a.z - z)
            if k == "raptor" and a.uid != g.leader and a.seen:
                x,z=awareness.intercept(a,g,x,z,d)
                if d<4.2:
                    # Make room for the lunging leader.
                    x+=sin(angle+.68)*4.7
                    z+=cos(angle+.68)*4.7
            elif k == "dilo" and d < 7 or t < a.cool or g.pinned:
                x += sin(angle) * 6.0
                z += cos(angle) * 6.0
            elif a.seen and not high:
                x += sin(angle) * 2.7
                z += cos(angle) * 2.7
            if a.dist(x, z) > 0.90:
                a.change("run" if d > 6.0 else "stalk")
                a.step(
                    g,
                    dt,
                    *nav.bounds(x, z),
                    (10.6 if g.ride else 5.93) if d > 6.0 else 3.17,
                )
            else:
                a.turn(*a.last, dt)
                a.speed = 0.0
                a.change("hide" if k in ("raptor", "dilo") else "idle")
        else:
            if t >= a.loiter:
                a.loiter = t + 4.2 + (a.uid % 3)
                a.path_pos += 1
                ang = a.path_pos * 1.82 + a.uid * 2.7
                a.goal = nav.bounds(
                    a.home[0] + sin(ang) * 6.5, a.home[1] + cos(ang) * 5.5
                )
            if a.dist(*a.goal) > 0.92:
                a.change("walk")
                a.step(g, dt, *a.goal, 1.36)
            else:
                a.speed = 0.0
                a.change(
                    "drink"
                    if a.y < 0.2 and k in ("trike", "brach")
                    else "hide"
                    if k == "dilo"
                    else "idle"
                )


class Ecology:
    def populate(self):
        self.marine_focus = self.water_since = None
        self.sea_ready = self.sea_scan = self.sea_voice = 0.
        self.fauna = []
        self.local_herd = self.fauna
        self.spoor = []
        self.lure_at = (0.0, 0.0)
        self.wild_hidden = False
        self.lure_until = self.rex_sleep = self.rex_flash = self.rex_trace = -1.0
        self.rex_cover = []
        self.pack_gate = {}
        self.pin_actor = None
        self.pin_yaw = 0.0
        self.pin_age = 100.0
        self.pin_hits = 0
        self.herd_time = 0.0
        self.next_pin = 0.0
        self.leader = 0
        self.pack_evidence = (0.0, 0.0, -100.0)
        self.rex_prey = None
        self.rex_daze = -1.0
        self.rex_hit = -100.0
        self.rex_strain = 0.0
        self.rex_bite = -100.0
        self.wild_next = 0.0
        self.rex_meal = -100.0
        self.hunts = self.kills = 0
        self.safety = -1.0
        self.grace = 0.0
        self.shove = (0.0, 0.0)
        self.venom = []
        self.poison_at = -100.0
        self.wild_phase = 0.0

    def wild_noise(self, x, z, strength=1.0, kind="debris"):
        """Clues from doors, alarms, collapses and thrown decoys."""
        if not self.wilds or self.explore:
            return
        t = self.t
        decoy = kind == "decoy"
        radius = (72 if decoy else 31) * max(0.25, strength)
        if decoy:
            self.lure_until = t + 6.5
            self.lure_at = x, z
        if (
            hypot(self.dx - x, self.dz - z) < radius
            and (decoy or not self.sees)
            and not self.captured
            and self.rex_sleep < t
        ):
            self.last_heard = self.clue = (x, z)
            self.heard_at = t
            self.search_from_sound = True
            if self.state in ("search", "patrol", "listen", "track"):
                self.next("track")
        for a in self.fauna:
            if a.hp and a.sedated < t and a.dist(x, z) < radius * 0.86:
                if a.kind in HUNTERS and (decoy or not a.seen):
                    a.last = x, z
                    a.knows = t + (6.5 if decoy else 3.9)
                    a.plan = 0
                elif a.kind in GRAZERS and kind != "alarm":
                    a.danger = x, z
                    a.scared = t + 2.61

    def add_animal(self, k, x, z, angle=None):
        b = Animal(
            k,
            x,
            z,
            len(self.fauna),
            angle if angle is not None else atan2(self.x - x, self.z - z),
        )
        if getattr(self,"exp",None):
            self.exp.serial+=1
            b.uid=self.exp.serial
        self.fauna.append(b)
        if self.local_herd is not self.fauna:
            self.local_herd.append(b)
        return b

    def outer_animals(self):
        # Distinct local packs, herbivore clearings and shoreline sentries.
        for kind, sites in (
            (
                "raptor",
                [
                    (61, -9),
                    (71, -14),
                    (78, -4),
                    (140, -48),
                    (145, -62),
                    (67, -86),
                    (69, -95),
                    (-109, -94),
                    (-83, -96),
                    (-65, -103),
                    (-145, 56),
                    (-139, 39),
                    (-97, 85),
                    (-90, 91),
                    (-84, 86),
                    (26, 101),
                    (37, 94),
                    (122, 85),
                    (144, 4),
                    (-62, 14),
                    (22, 109),
                    (54, -115),
                ],
            ),
            (
                "dilo",
                [(106, 22), (139, -28), (-47, -102), (-119, 70), (-21, 103), (61, 79)],
            ),
            ("carno", [(123, 3), (21, -102), (-79, -20), (-44, 80), (93, 97)]),
            (
                "trike",
                [
                    (102, 63),
                    (111, 66),
                    (-81, 53),
                    (-74, 69),
                    (-154, -20),
                    (23, 81),
                    (105, -89),
                ],
            ),
            (
                "brach",
                [
                    (69, 22),
                    (114, -53),
                    (-44, -86),
                    (-116, 50),
                    (-82, 132),
                    (42, 120),
                    (52, 119),
                    (160, 1),
                ],
            ),
        ):
            for a, b in sites:
                self.add_animal(kind, a, b)
        for kind, sites in RANGES.items():
            for x, z in sites:
                self.add_animal(kind, x, z)
        if self.scenario not in ("packrun", "ramrun"):
            for zone in (CLEARINGS, WOODLAND):
                for kind, sites in zone.items():
                    for x, z in sites:
                        self.add_animal(kind, x, z)
            for name, sites in POOLS.items():
                for x, z in sites:
                    marine.equip(self.add_animal("mosa", x, z), name)
        if self.wilds:
            for a, (x, z) in zip(
                self.fauna[:3], ((26.0, 5.0), (25.0, -1.0), (34.0, -4.0))
            ):
                a.x, a.z = rng_point(x, z, a.kind)
                a.home = a.goal = (a.x, a.z)
                a.y = a.ground_at(a.x, a.z)

    def release_herd(self):
        for x, z in ((7.0, -1.0), (9.2, 3.7), (6.1, -6.6)):
            self.add_animal("raptor", x, z)
        for k, x, z in [
            ("dilo", 27.0, 11.0),
            ("dilo", -26.0, 14.0),
            ("carno", -13.0, -4.7),
            ("trike", -9.0, 3.0),
            ("trike", -22.0, 19.0),
            ("brach", 10.0, -15.4),
            ("brach", -6.0, -27.0),
        ]:
            self.add_animal(k, x, z)
        if self.scenario == "jungle":
            for a, (x, z) in zip(self.fauna, [(6.1, 20.0), (-4.0, 18.0), (8.0, 25.0)]):
                a.x, a.z = rng_point(x, z, a.kind)
                a.home = a.goal = (a.x, a.z)
                a.y = a.ground_at(a.x, a.z)
        if self.scenario == "ambush":
            for a in self.fauna[:3]:
                a.x, a.z = rng_point(a.x + 23, a.z - 6, a.kind)
                a.home = a.goal = (a.x, a.z)
                a.y = a.ground_at(a.x, a.z)

    @property
    def pinned(self):
        return self.pin_actor is not None

    def can_hit(self):
        return not (
            self.wild_hidden
            or self.recovery
            or self.overturn
            or self.explore
            or self.pinned
            or self.captured
            or self.dodging
            or self.climb
            or self.evacuating
            or self.t < self.safety
            or self.result
        )

    def pin(self, a):
        a.change("pin")
        a.speed = 0.0
        self.pin_actor = a
        self.pin_yaw = a.yaw
        self.pin_age = 0.0
        self.pin_hits = 0
        self.hp = max(1, self.hp - 9 * getattr(self,"dino_damage",1))
        self.lasthit = self.t
        self.vx = self.vz = self.run = self.walk = 0.0
        self.low = False
        self.shakes.append((self.t, 2.44))
        self.audio.play("grapple", gain=0.52)
        self.audio.play("raptor", gain=0.74)
        self.cancel_actions()

    def free_pin(self):
        if not self.pinned:
            return
        a = self.pin_actor
        if a.hp:
            a.change("hurt")
            a.cool = self.t + 4.4
            a.scared = self.t + 1.58
        self.pin_actor = None
        self.safety = self.t + 1.8
        self.next_pin = self.t + 4.4
        self.leader = (a.uid + 1) % 3
        self.note("Broke free", 1.14)

    def wound(self, amount, a=None, push=0.0):
        if (
            self.wild_hidden
            or self.overturn
            or self.recovery
            or self.explore
            or self.evacuating
            or self.captured
            or self.result
        ):
            return
        if self.ride:
            self.wildlife_damage(amount)
            return
        if a is not None:amount *= getattr(self,"dino_damage",1)
        self.hp = max(0, self.hp - amount)
        self.lasthit = self.t
        self.audio.play("hit", gain=0.74)
        self.shakes.append((self.t, 1.88))
        self.safety = self.t + 1.12
        if push and a:
            b = atan2(self.x - a.x, self.z - a.z)
            self.shove = (push * 5.7 * sin(b), push * 5.7 * cos(b))
        if self.hp <= 0:
            self.result = "lost"
            self.audio.play("lose")

    def ecology(self, dt):
        if self.pinned:
            self.pin_age += dt
            if self.pin_age > 3.1:
                self.wound(26 * getattr(self,"dino_damage",1))
                self.free_pin()
                self.note("Press V twice to break a pin", 1.8)
        self.rex_strain = max(0.0, self.rex_strain - dt * 15.0)
        if not self.fauna:
            return
        instinct.print_trail(self)
        # The marked boss starts beyond the ordinary wildlife sleep radius.
        expedition = getattr(self, "exp", None)
        boss = expedition.boss if expedition and expedition.step == 9 else None
        if boss and boss.dist(self.x, self.z) > 155:
            boss = None
        self.local_herd = [
            a
            for a in self.fauna
            if (abs(a.x - self.x) < 84 and abs(a.z - self.z) < 84)
            or a is self.rex_prey
            or a is self.pin_actor
            or a is boss
        ]
        marine.prepare(self)
        if self.t >= self.wild_phase:
            self.wild_phase = self.t + 0.35
            raptors = [
                a
                for a in self.local_herd
                if a.kind == "raptor" and a.hp and a.sedated < self.t
                    and getattr(a,"breed","")!="Gallimimus"
                    and not getattr(a,"bonded",False)
            ]
            if raptors:

                def score(a):
                    return (
                        a.dist(self.x, self.z)
                        + 12 * (self.t < a.cool or a.scared > self.t)
                        + 4 * (not a.seen)
                        - 2 * (a.uid == self.leader)
                    )

                self.leader = min(raptors, key=score).uid
            if not self.explore:
                awareness.coordinate(self)
        for a in self.local_herd:
            if (
                (a.x - self.x) ** 2 + (a.z - self.z) ** 2
                < (82.0**2 if a.kind in ("mosa", "ptera") else 58.0**2)
                or a is self.rex_prey
                or a is self.pin_actor
                or a is boss
            ):
                if a is not self.raider and not (self.toss and a is self.toss[0]):
                    a.tick(self, dt)
        while self.venom and self.t - self.venom[0][0] > 0.63:
            _, _, (x, y, z) = self.venom.pop(0)
            if (
                not self.in_smoke
                and self.can_hit()
                and hypot(x - self.x, z - self.z) < 1.74
                and abs(y - self.floor) < 2.3
                and not walls.hits(
                    self, "dilo", x, y, z, self.x, self.floor + 1.0, self.z
                )
            ):
                self.poison_at = self.t
                self.wound(8 * getattr(self,"dino_damage",1))
                self.note("Venom   /   Break line of sight", 2.4)

    def rex_wildlife(self, dt):
        if not self.fauna or self.captured:
            return False
        t = self.t
        if self.rex_daze > t and self.state not in ("ram", "snap", "seized"):
            self.roar = self.ram = -1.0
            self.bite = 0.0
            self.sniff = 0.0
            self.stagger = 0.72 * ease(self.rex_daze - t, 0, 0.26)
            self.speed = damp(self.speed, 0.0, 14, dt)
            return True
        if (self.ride and self.distance < 54 and not self.explore) or (
            self.scenario == "island" and self.t < 6.5
        ):
            if self.state == "prey":
                self.rex_prey = None
                self.go_patrol()
            return False
        if self.scenario == "ambush" and self.t < 10.0:
            return False
        if (
            self.state in ("huntflare", "snap", "ram", "seized", "breach")
            or self.bait
            or self.state == "charge"
            and self.locked
        ):
            self.rex_prey = None
            return False
        if self.rex_prey and (
            not self.rex_prey.hp
            or t > self.hunt_to
            or (self.aware and self.distance < 12.2 and t > self.grace)
            or t - self.last_gun < 4
        ):
            self.rex_prey = None
            if self.state == "prey":
                self.go_patrol()
        if (
            self.rex_prey is None
            and t >= self.wild_next
            and t - self.last_gun > 4.0
            and (not self.aware or self.distance > 15.5 or t < self.grace)
        ):
            self.wild_next = t + 2.1
            prey = [
                a
                for a in self.fauna
                if a.hp
                and a.kind not in ("brach", "ptera", "mosa")
                and a.dist(self.dx, self.dz) < 18
                and a.perch is None
                and a.mode != "pin"
            ]
            if prey:
                self.rex_prey = min(prey, key=lambda a: a.dist(self.dx, self.dz))
                self.hunt_to = t + 6.1
                self.next("prey")
        b = self.rex_prey
        if not b:
            if self.state == "prey":
                self.go_patrol()
            return False
        self.ram = self.roar = -1.0
        self.sniff = self.stagger = 0.0
        distance = b.dist(self.dx, self.dz)
        self.bite = bell(t - self.rex_bite, 0.36, 0.197)
        if (
            distance < 6.62
            and t - self.rex_bite > 1.62
            and not walls.hits(
                self, "rex", self.dx, self.beastfloor + 2.4, self.dz, b.x, b.y + 1, b.z
            )
        ):
            self.rex_bite = t
            self.positional("snarl", 0.74)
        if (
            t - dt < self.rex_bite + 0.36 <= t
            and distance < 8.3
            and not walls.hits(
                self, "rex", self.dx, self.beastfloor + 2.4, self.dz, b.x, b.y + 1, b.z
            )
        ):
            b.hurt(self, 167, self)
            self.positional("chomp", 0.62)
            if not b.hp:
                self.wild_next = t + 5.0
        target = self.approach_point(b.x, b.z, 5.12)
        self.drive(
            dt,
            "prey",
            5.86 if t - self.rex_bite > 0.84 else 0.0,
            *target,
            b.x,
            b.z,
            False,
        )
        return True
