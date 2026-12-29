"""Shared field evidence and territorial wildlife on the expanded island."""

from math import atan2, cos, hypot, sin

import awareness
import marine
import navigation as nav
import wallguard as walls
from fieldguide import GRAZERS, HUNTERS, PACK, RANGES
from predator import damp, toward


def lagoon(x, z):
    return marine.pool(None, x, z) or min(
        RANGES["mosa"], key=lambda b: hypot(b[0] - x, b[1] - z)
    )


def print_trail(g):
    # Leave evidence at intervals, never give a tracker live coordinates.
    t = g.t
    if (
        not g.wilds
        or g.explore
        or t < g.grace
        or g.ride
        or g.wild_hidden
        or g.floor > nav.surface(g.x, g.z) + 0.55
    ):
        return
    blood = getattr(g, "bleed", False) or g.hp < 70
    damp_soil = g.storm > 0.45 or g.floor < 1.5 or getattr(g, "mud", 0.0) > 0.32
    if not (blood or damp_soil):
        return
    if g.spoor:
        last = g.spoor[-1]
        if t - last[0] < 0.39 or (
            not blood and hypot(g.x - last[1], g.z - last[2]) < 0.87
        ):
            return
    g.spoor.append((t, g.x, g.z, 14 if blood else 6, 16 if blood else 10))
    del g.spoor[:-32]


def trail(g, x, z, after):
    for when, px, pz, r, life in reversed(g.spoor):
        if when <= after:
            break
        if g.t - when < life and hypot(x - px, z - pz) < r:
            return when, px, pz
    return None


def sense(a, g, see, previous):
    t = g.t
    if not g.wilds or a.kind not in HUNTERS or g.explore or t <= g.grace:
        return
    if previous and not see:
        # Remember the last visible position on losing sight of a player.
        a.cover_spot = a.observation or a.last
        a.revisit = t + 3.1
    if see:
        a.trace = t
        if a.kind in PACK:
            for b in g.local_herd:
                if (
                    b.kind == a.kind
                    and b is not a
                    and b.hp
                    and not b.seen
                    and a.dist(b.x, b.z) < 20
                ):
                    b.last, b.knows = a.last, max(b.knows,t + 2.9)
        return
    match = trail(g, a.x, a.z, a.trace)
    if match:
        a.trace, x, z = match
        a.last = (x, z)
        a.knows = max(a.knows,t + 3.0)
    elif (
        a.cover_spot
        and t > a.revisit
        and t < a.watch_until
        and a.dist(*a.cover_spot) < 13
    ):
        a.last = a.cover_spot
        a.knows = max(a.knows,min(a.watch_until,t + 2.5))
        a.revisit = t + 8
    if a.dist(*a.last) < 1.25 and t < a.knows:
        angle = a.uid * 1.3 + int(t) * 2.39
        a.last = nav.bounds(a.x + 3.6 * sin(angle), a.z + 3.6 * cos(angle))


def distract(a, g, dt):
    if a.kind not in HUNTERS or a.perch is not None:
        return False
    if g.active and g.t - g.release > 0.24 and a.dist(*g.flare) < 24 and awareness.fooled(a,g):
        point = g.flare
    elif g.t < g.lure_until and a.dist(*g.lure_at) < 34:
        point = g.lure_at
    else:
        return False
    if a.dist(*point) > 2.62:
        a.change("stalk")
        a.step(g, dt, *point, 3.94)
    else:
        a.change("call")
        a.turn(*point, dt)
        a.speed = 0.0
    return True


def batter(a, g, dt):
    if not g.wilds or a.kind not in ("carno", "spino", "allo", "trike"):
        return False
    if g.t > a.knows or a.seen or a.dist(*a.last) > 13:
        return False
    if g.t >= a.test_wall:
        a.test_wall = g.t + 3.6
        x, z = a.last
        if not a.reach(g, x, nav.surface(x, z) + 1.1, z):
            a.bash = g.t + 1.31
            g.sound_at(a.kind, a.x, a.z, 0.77)
    if g.t >= a.bash:
        return False
    a.turn(*a.last, dt, 3.76)
    a.change("batter")
    if a.age > 0.31:
        a.step(g, dt, *a.last, 7.8, True)
    return True


def call(a, g, gain=0.73):
    if g.t >= a.next_call:
        a.next_call = g.t + 6.2 + a.uid % 4
        g.sound_at(a.kind, a.x, a.z, gain)


def roam(a, g, dt):
    if g.t >= a.loiter:
        a.loiter = g.t + 6 + a.uid % 4
        a.path_pos += 1
        theta = a.uid * 2.31 + a.path_pos * 1.92
        span = 9 if a.kind in GRAZERS else 7
        a.goal = nav.bounds(
            a.home[0] + span * sin(theta), a.home[1] + span * cos(theta)
        )
    if a.dist(*a.goal) > 1:
        a.change("walk")
        a.step(g, dt, *a.goal, 1.43)
    else:
        a.speed = 0.0
        a.change("drink" if a.kind in GRAZERS or a.y < 0.1 else "idle")


def threats(a, g):
    # A herd alarm propagates a direction even to animals behind cover.
    t = g.t
    k = a.kind
    near = [
        b
        for b in g.local_herd
        if b.hp
        and b.kind in ("carno", "spino", "allo", "deinon", "raptor")
        and b.sedated < t
        and a.dist(b.x, b.z) < 16
    ]
    b = min(near, key=lambda b: a.dist(b.x, b.z), default=None)
    if b and not a.reach(g, b.x, b.y + 0.9, b.z):
        b = None
    rex = (
        a.dist(g.dx, g.dz) < 15
        and t > g.rex_sleep
        and a.reach(g, g.dx, g.beastfloor + 1.9, g.dz)
    )
    if k == "para":
        if b or rex or a.angry > t or (a.seen and a.dist(g.x, g.z) < 8):
            danger = (g.dx, g.dz) if rex else (b.x, b.z) if b else a.last
            if a.scared < t:
                g.sound_at(k, a.x, a.z, 0.88)
                g.wild_noise(a.x, a.z, 0.62, "alarm")
            for mate in g.local_herd:
                if mate.kind == k and a.dist(mate.x, mate.z) < 23:
                    mate.scared = t + 3.6
                    mate.danger = danger
    else:
        a.target = b if b and a.dist(b.x, b.z) < 8 else None
        a.repel = rex


def herbivore(a, g, dt, d):
    t = g.t
    k = a.kind
    if k == "para":
        if a.scared > t:
            u, v = a.danger
            theta = atan2(a.x - u, a.z - v) + 0.3 * sin(a.uid)
            a.change("flee")
            a.step(g, dt, *nav.bounds(a.x + 9 * sin(theta), a.z + 9 * cos(theta)), 7.6)
            if (
                d < 1.6
                and a.speed > 4
                and g.can_hit()
                and abs(a.y - g.floor) < 1.64
                and a.reach(g, g.x, g.floor + 1, g.z)
            ):
                g.wound(11, a, 1.53)
        else:
            roam(a, g, dt)
        return
    b = a.target
    if a.repel:
        x, z = g.dx, g.dz
    elif b and b.hp:
        x, z = b.x, b.z
    elif a.seen and (
        d < 6.1 or t < a.angry or hypot(g.x - a.home[0], g.z - a.home[1]) < 7.5
    ):
        x, z = a.last
    else:
        roam(a, g, dt)
        return
    # Show the flank first, then present the armoured tail to the aggressor.
    dist = a.dist(x, z)
    theta = atan2(a.x - x, a.z - z)
    if dist > 5.26 and a.angry > t:
        a.change("run")
        a.step(g, dt, x, z, 3.21)
    else:
        a.change("alarm")
        a.speed = 0
        a.yaw = toward(a.yaw, theta, 2.88 * dt)
        call(a, g)
        if t > a.cool and cos(theta - a.yaw) > 0.84 and dist < 5.2:
            a.swing_side = -1 if sin(theta - a.yaw) < 0 else 1
            a.change("swat")
            g.sound_at("rush", a.x, a.z, 0.57)


def swat(a, g):
    if a.age > 0.44 and not a.done:
        a.done = True

        def behind(x, y, z, extra=0):
            return (
                abs(y - a.y) < 2.8
                and a.dist(x, z) < 4.73 + extra
                and cos(atan2(a.x - x, a.z - z) - a.yaw) > 0.34
                and a.reach(g, x, y, z)
            )

        if g.can_hit() and behind(g.x, g.floor + 1, g.z):
            g.wound(33, a, 2.41)
        if behind(g.dx, g.beastfloor + 1.69, g.dz, 1.75):
            g.rex_daze = g.t + 1.4
            g.sound_at("hit", a.x, a.z, 0.8)
        for b in g.local_herd:
            if b.hp and b.kind in HUNTERS and behind(b.x, b.y + 1, b.z, 0.75):
                b.hurt(g, 116, a)
                b.scared = g.t + 2.7
    if a.age > 1:
        a.cool = g.t + 1.94
        a.change("idle")


def aerial(a, g, dt):
    t = g.t
    d = a.dist(g.x, g.z)
    attacking = a.mode == "swoop"
    if not attacking:
        if a.seen and t > a.cool and not g.wild_hidden:
            x, z = a.last
            dz = a.dist(x, z)
            if dz < 13.6:
                a.lock = (x, g.floor, z)
                a.change("swoop")
                g.sound_at(a.kind, a.x, a.z, 0.89)
                attacking = True
            else:
                a.change("stalk")
        else:
            a.change("glide")
            theta = a.uid + t * 0.263
            span = 16.8
            x, z = nav.bounds(
                a.home[0] + span * sin(theta), a.home[1] + span * cos(theta)
            )
    if attacking:
        x, y, z = a.lock
        if a.age > 0.69:
            x, z = a.x + sin(a.yaw) * 4, a.z + cos(a.yaw) * 4
    speed = 13.9 if attacking else 7.8
    if attacking and a.age < 0.89:
        # Plan the dive so the beak reaches shoulder height just before
        # passing the marked point, even on a steep near-vertical attack.
        approach = max(0.0, a.dist(x, z) - 0.35)
        descent = max(0.03, (a.y - y - 1.05) / 11.2)
        speed = min(speed, max(3.1, approach / descent))
    old = a.yaw
    a.turn(x, z, dt, 4.23 if attacking else 1.87)
    a.bank = damp(
        a.bank, max(-0.66, min(0.66, (old - a.yaw) * 0.233 / max(dt, 0.001))), 5, dt
    )
    nx, nz = nav.bounds(a.x + dt * speed * sin(a.yaw), a.z + dt * speed * cos(a.yaw))
    alt = nav.surface(nx, nz) + 7.91 + 1.24 * sin(t * 0.82 + a.uid)
    if attacking and a.age < 1.0:
        alt = max(
            nav.surface(nx, nz) + 0.39,
            y + 0.41 + 0.396 * max(0, a.dist(x, z) - 4.1),
        )
    vy = max(-12.34, min(8, (alt - a.y) * 8.7))
    a.pitch = damp(a.pitch, -0.66 * atan2(vy, speed), 6, dt)
    a.x, a.y, a.z, hit = walls.flight(g, a.kind, a.x, a.y, a.z, nx, a.y + dt * vy, nz)
    if hit:
        a.y += dt * 5
    a.speed = speed
    a.phase += dt * 8.94
    if not attacking:
        if d < 26:
            call(a, g, 0.48)
        return
    reach = 2.15
    if (
        not a.done
        and a.dist(g.x, g.z) < reach
        and a.age > 0.19
        and abs(g.floor - a.y) < 1.89
        and a.age < 1.12
        and cos(atan2(g.x - a.x, g.z - a.z) - a.yaw) > 0.23
    ):
        if g.can_hit() and a.reach(g, g.x, g.floor + 0.97, g.z):
            a.done = True
            g.wound(14, a, 1.31)
    if a.age > 1.38:
        a.cool = t + 6.36
        a.change("idle")


def hunt(a, g):
    t = g.t
    if a.target and (not a.target.hp or a.dist(a.target.x, a.target.z) > 26):
        a.target = None
    if a.seen and a.dist(g.x, g.z) < 12:
        a.target = None
    elif a.target is None and t > a.fed and a.kind != "compy":
        prey = [
            b
            for b in g.local_herd
            if b.hp
            and b.kind in GRAZERS
            and b.kind != "brach"
            and b.perch is None
            and a.dist(b.x, b.z) < 19
        ]
        for b in sorted(prey, key=lambda b: a.dist(b.x, b.z)):
            if a.reach(g, b.x, b.y + 1, b.z):
                a.target = b
                break


def strike(a, g, dt):
    b = a.victim
    k = a.kind
    t = g.t
    jumping = k in PACK
    little = k == "compy"
    if jumping:
        # A committed leap follows the forecast point. Avoid chasing a dodge.
        x, y, z = a.lunge
        u, v, w = a.lunge_to
        f = min(1, a.age / 0.51)
        px, py, pz = (
            x + (u - x) * f,
            y + (v - y) * f + (0.53 if little else 1.24) * 4 * f * (1 - f),
            z + (w - z) * f,
        )
        a.x, a.y, a.z, stop = walls.flight(g, k, a.x, a.y, a.z, px, py, pz)
        if stop or f == 1:
            a.y = a.ground_at(a.x, a.z)
            if stop:
                a.change("hurt")
                a.cool = t + 1.2
                return
    if not a.done and a.age > (0.25 if jumping else 0.32):
        x, z, y = (b.x, b.z, b.y) if b else (g.x, g.z, g.floor)
        reach = {"deinon": 1.83, "compy": 1.01, "allo": 3.77, "spino": 5.01}[k]
        if (
            a.dist(x, z) < reach
            and abs(y - a.y) < (1.52 if little else 2.38)
            and cos(atan2(x - a.x, z - a.z) - a.yaw) > (-1 if jumping else 0.31)
            and a.reach(g, x, y + 0.86, z)
        ):
            a.done = True
            if b and b.hp:
                b.hurt(g, {"deinon": 51, "allo": 118, "spino": 151}.get(k, 9), a)
                if not b.hp:
                    a.change("feed")
                    a.fed = t + 6.33
                    a.y = a.ground_at(a.x, a.z)
                    a.target = None
            elif b is None and g.can_hit():
                g.wound(
                    {"deinon": 18, "compy": 6, "allo": 29, "spino": 38}[k],
                    a,
                    0.47 if jumping else 1.86,
                )
            g.sound_at("hit", a.x, a.z, 0.65)
    if a.age > (0.57 if jumping else 0.83):
        a.cool = t + (1.1 if little else 2.16)
        a.change("idle")


def hunter(a, g, dt, d):
    t = g.t
    k = a.kind
    small = k in PACK
    if a.mode == "feed" and a.age < 3.33 and not (a.seen and d<6):
        return
    if a.mode in ("spring", "attack"):
        strike(a, g, dt)
        return
    if a.mode == "windup":
        if a.age < (0.22 if small else 0.47):
            return
        if small:
            x, z = a.lock
            a.lunge = (a.x, a.y, a.z)
            a.lunge_to = (x, nav.surface(x, z), z)
            a.change("spring")
        else:
            a.change("attack")
        return
    if distract(a, g, dt) or batter(a, g, dt):
        return
    if a.scared > t and k != "spino":
        x, z = (g.dx, g.dz) if a.dist(g.dx, g.dz) < 16 else (g.x, g.z)
        theta = atan2(a.x - x, a.z - z)
        a.change("flee")
        a.step(g, dt, *nav.bounds(a.x + 7 * sin(theta), a.z + 7 * cos(theta)), 5.63)
        return
    if awareness.hesitate(a,g,dt):
        return
    if t < a.fed:
        roam(a, g, dt)
        return
    b = a.target if a.target and a.target.hp else None
    if b:
        x, z, y = b.x, b.z, b.y
    elif a.knows > t and not (g.explore or g.evacuating or g.captured):
        x, z = a.last
        y = g.floor
    elif k == "compy":
        body = next(
            (c for c in g.local_herd if not c.hp and a.dist(c.x, c.z) < 15), None
        )
        if body:
            if a.dist(body.x, body.z) < 1.3:
                a.change("feed")
            else:
                a.step(g, dt, body.x, body.z, 2.57)
        else:
            roam(a, g, dt)
        return
    else:
        roam(a, g, dt)
        return
    dist = a.dist(x, z)
    visible = b is not None or (a.seen and not g.wild_hidden and not g.in_smoke)
    if (
        k == "compy"
        and not b
        and not (g.hp < 70 or getattr(g, "bleed", False) or a.angry > t or d < 1.5)
    ):
        angle = a.uid * 2.399 + t * 0.51
        a.change("stalk")
        a.step(g, dt, *nav.bounds(x + 3.5 * sin(angle), z + 3.5 * cos(angle)), 2.25)
        return
    reach = {"deinon": 4.51, "compy": 2.14, "allo": 3.27, "spino": 4.31}[k]
    if (
        visible
        and t > a.cool
        and t > g.pack_gate.get(k, 0)
        and dist < reach
        and abs(y - a.y) < 2.2
        and a.reach(g, x, y + 0.79, z)
    ):
        if small and not b and d>2:
            lead=.16+.067*awareness.tier(g)
            px,pz=x+lead*g.vx,z+lead*g.vz
            if a.reach(g,px,y+1,pz):x,z=px,pz
        a.lock = x, z
        a.victim = b
        a.yaw = atan2(x - a.x, z - a.z)
        a.speed = 0
        a.change("windup")
        if small:
            g.pack_gate[k] = t + (0.67 if k == "compy" else 1.13)
        g.sound_at(k, a.x, a.z, 0.54 if small else 0.91)
        return
    if small and visible and dist > reach and k == "deinon":
        if b is None:x,z=awareness.intercept(a,g,x,z,dist)
    if visible and (t < a.cool or t < g.pack_gate.get(k, 0)):
        theta = atan2(a.x - x, a.z - z) + 0.83
        x += reach * 1.21 * sin(theta)
        z += reach * 1.21 * cos(theta)
    if a.dist(x, z) < 0.76:
        a.speed = 0
        a.turn(*a.last, dt)
        a.change("hide" if small else "idle")
    else:
        speed = {
            "deinon": 7.43,
            "compy": 4.85,
            "allo": 8.58,
            "spino": 8.9 if a.y < 0.23 else 6.83,
        }[k]
        fast = visible and dist < 15.9
        a.change("run" if fast else "stalk")
        a.step(g, dt, *nav.bounds(x, z), speed if fast else 3.47)


def tick(a, g, dt, d):
    if a.mode == "swat":
        swat(a, g)
        return
    if g.t >= a.think:
        a.think = g.t + (.08 if d<7 else .19 if d<28 else .35) + .01*(a.uid%4)
        a.sense(g)
        if a.kind in GRAZERS:
            threats(a, g)
        elif a.kind in HUNTERS:
            hunt(a, g)
    if a.kind == "ptera":
        aerial(a, g, dt)
    elif a.kind in GRAZERS:
        herbivore(a, g, dt, d)
    else:
        if d < 22 and (a.kind != "compy" or a.uid % 4 == 0):
            call(a, g, 0.49)
        hunter(a, g, dt, d)
