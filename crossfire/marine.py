"""Waterborne wildlife. One active approach per player, with committed bites."""

from math import atan2, ceil, cos, hypot, sin
from typing import NamedTuple

import awareness
import land
import navigation as nav
from geometry import ease
from predator import clamp, damp


class Hunter(NamedTuple):
    scale: tuple
    coat: tuple
    hp: int
    cruise: float
    rush: float
    bite: int
    hull: int


SPECIES = {
    "Mosasaurus": Hunter(
        (1.0, 1.0, 1.0),
        ((0.072, 0.186, 0.273), (0.598, 0.603, 0.536), (0.267, 0.65, 0.713)),
        729,
        6.9,
        14.0,
        34,
        29,
    ),
    "Tylosaurus": Hunter(
        (0.81, 0.89, 0.93),
        ((0.073, 0.257, 0.245), (0.706, 0.647, 0.441), (0.977, 0.601, 0.167)),
        485,
        9.1,
        18.0,
        27,
        21,
    ),
    "Liopleurodon": Hunter(
        (0.96, 0.86, 0.78),
        ((0.145, 0.139, 0.208), (0.624, 0.548, 0.464), (0.726, 0.382, 0.244)),
        610,
        6.1,
        15.4,
        31,
        26,
    ),
    "Sarcosuchus": Hunter(
        (0.79, 0.63, 0.74),
        ((0.157, 0.206, 0.124), (0.516, 0.509, 0.349), (0.746, 0.638, 0.218)),
        460,
        5.7,
        12.5,
        24,
        18,
    ),
}

# Original species order determines the legacy release menu and Delta patrol.
# Additional profiles are only released by the new wildlife desk and islands.
EXPANDED = {
    "Megalodon": Hunter(
        (1.22, 1.13, 1.16),
        ((.12,.174,.202),(.769,.8,.758),(.47,.552,.587)),
        970, 8.4, 17.9, 39, 34,
    ),
    "Titanoboa": Hunter(
        (.95,.96,.94),
        ((.172,.193,.092),(.619,.507,.268),(.799,.54,.154)),
        375, 5.6, 14, 16, 11,
    ),
    "Deinosuchus": Hunter(
        (1.,.84,.99),
        ((.094,.157,.092),(.462,.412,.309),(.452,.346,.181)),
        581, 6.1, 16.4, 32, 24,
    ),
}
HUNTERS = {**SPECIES, **EXPANDED}


def target_plane(g):
    if getattr(g.ride, "diving", False):
        return g.ride.y
    return g.floor + 1.08 if g.submerged else None


ATTACK = ("windup", "breach")
CONTACT = 0.35
FOLLOW = 0.82


def equip(a, name):
    p = HUNTERS[name]
    a.marine = name
    a.scale, a.coat = p.scale, p.coat
    a.hp = a.full = p.hp
    a.y = -1.64 * p.scale[1]
    a.change("swim")
    a.bubble_at = 0.0
    a.lock_y = None
    return a


def water(g, x, z, margin=0.44):
    """Use the submerged bed and solid pier volumes, never the bridge deck."""
    if land.ground(x, z) > -0.63:
        return False
    for cx, cz, w, d, c, s, lo, hi, tree, tag in nav.nearby(x, z):
        if lo > 0.78 or hi < -0.65 or (g and tag in g.gone):
            continue
        dx, dz = x - cx, z - cz
        if abs(dx * c + dz * s) < w + margin and abs(dz * c - dx * s) < d + margin:
            return False
    return True


def channel(g, x, z, u, v):
    # Short intervals catch even the narrow pilings. Only tested when acquiring
    # a target, committing to an attack, and checking the actual jaw contact.
    span = max(1, ceil(hypot(u - x, v - z) / 1.13))
    return all(
        water(g, x + (u - x) * i / span, z + (v - z) * i / span, 0.29)
        for i in range(1, span + 1)
    )


def clear_bite(g, a, x, y, z):
    """Trace from the rib cage through the submerged jaw to the target."""
    start = a.y + 1.12 * a.scale[1]
    if nav.blocked(a.x, start, a.z, x, y, z, wide=0.16, gone=g.gone):
        return False
    steps = max(1, ceil(a.dist(x, z) / 0.32))
    for i in range(steps + 1):
        f = i / steps
        bed = land.ground(a.x + (x - a.x) * f, a.z + (z - a.z) * f)
        if bed + 0.16 > start + (y - start) * f:
            return False
    return True


def pool(g, x, z):
    """Find a navigable place for a new predator, including across a river bend."""
    for j in range(125):
        t, r = j * 2.399963, 0.48 * j
        u, v = nav.bounds(x + r * sin(t), z + r * cos(t), True)
        if (
            land.ground(u, v) < -1.45
            and water(g, u, v, 1.05)
            and all(
                land.ground(u + dx, v + dz) < -0.42
                for dx, dz in ((2, 0), (-2, 0), (0, -2), (0, 2))
            )
        ):
            return u, v
    return None


def available(a, t):
    return a.hp > 0 and t > max(a.cool, a.sedated, a.dazzled)


def exposed(g):
    return (g.swimming or (g.ride and g.ride.model == 7 and g.ride.health > 0)) and (
        not g.explore
        and not g.recovery
        and not g.captured
        and not g.result
        and not g.evacuating
        and not getattr(getattr(g, "exp", None), "pet", None)
    )


def prepare(g):
    """Arbitrate predators before advancing the herd, independent of spawn order."""
    t = g.t
    active = g.marine_focus
    if not exposed(g):
        g.water_since = None
        g.marine_focus = None
        return
    if g.water_since is None:
        g.water_since = t
    if active and (
        active not in g.local_herd
        or not available(active, t)
        or active.dist(g.x, g.z) > 80
    ):
        g.marine_focus = active = None
    if active and active.mode in ATTACK:
        return
    if (
        t < max(g.sea_ready, g.sea_scan, g.grace, g.water_since + 1.6)
        or not g.can_hit()
    ):
        return
    g.sea_scan = t + 0.24
    # A motor carries farther than a swimmer. Choose an animal ahead of the
    # bow when travelling fast so the boat can outrun a pursuit from behind.
    c = g.ride
    radius = (
        min(79.0, 48.0 + abs(c.speed) * 1.7) if c else 26.0 + g.walk * 14 + g.run * 9
    )
    radius=min(79.,radius*awareness.radius(g))
    if g.in_smoke:
        radius *= 0.44
    if c:
        vx, vz = sin(c.yaw) * c.speed, -cos(c.yaw) * c.speed
    else:
        vx, vz = g.vx, g.vz
    best = None
    distance = 200
    for a in g.local_herd:
        if a.kind != "mosa" or not available(a, t) or a.mode == "dive":
            continue
        d = a.dist(g.x, g.z)
        lead = a.dist(g.x + vx * 1.18, g.z + vz * 1.18)
        plane = target_plane(g)
        if plane is not None:
            dy = a.y + 1.12 * a.scale[1] - plane
            d, lead = hypot(d, dy), hypot(lead, dy)
        if d > radius or (c and lead > d + 10 and d > 11):
            continue
        score = lead + d * 0.25 - (7 if active is a else 0)
        if score < distance and channel(g, a.x, a.z, g.x, g.z):
            best, distance = a, score
    g.marine_focus = best
    if best and best is not active and t >= g.sea_voice:
        g.sound_at("deepgrowl", best.x, best.z, 0.78)
        g.sea_voice = t + 5.5


def aim(g, delay):
    if g.ride:
        c = g.ride
        return g.x + sin(c.yaw) * c.speed * delay, g.z - cos(c.yaw) * c.speed * delay
    return g.x + g.vx * 0.45, g.z + g.vz * 0.45


def bite_reach(a, vessel, x, z):
    """Stop the muzzle at the near edge of the predicted hull."""
    reach = 3.89 * a.scale[2]
    if not vessel:
        return reach
    angle = atan2(x - a.x, a.z - z) - vessel.yaw
    edge = min(
        vessel.width / max(0.01, abs(sin(angle))),
        vessel.length / max(0.01, abs(cos(angle))),
    )
    return reach + edge


def swim(a, g, dt, x, z, speed, turn):
    old = a.yaw
    a.turn(x, z, dt, turn)
    angular = atan2(sin(a.yaw - old), cos(a.yaw - old))
    a.bank = damp(
        a.bank, clamp(-angular / max(0.005, dt) * 0.095, -0.43, 0.43), 6.0, dt
    )
    vx, vz = sin(a.yaw), cos(a.yaw)
    nx, nz = nav.bounds(a.x + vx * speed * dt, a.z + vz * speed * dt, True)
    nose = 3.45 * a.scale[2]
    if water(g, nx, nz, 0.81 * a.scale[0]) and water(g, nx + vx * nose, nz + vz * nose):
        a.x, a.z = nx, nz
    else:
        speed = 0
        if a.mode not in ATTACK:
            # Probe both shoulders at a bend. Persist in the viable channel,
            # so a blocked shoreline doesn't trap a swimmer in a turn loop.
            if g.t>=getattr(a,"bank_scan",-1):
                a.bank_scan=g.t+.37
                options=[]
                for j in (.76,-.76,1.48,-1.48,2.44,-2.44):
                    phi=a.yaw+j
                    u,w=a.x+(nose+1.4)*sin(phi),a.z+(nose+1.4)*cos(phi)
                    if water(g,u,w,.76) and channel(g,a.x,a.z,u,w):
                        options.append((hypot(x-u,z-w)+abs(j),u,w))
                a.bank_goal=min(options)[1:] if options else a.home
            a.turn(*a.bank_goal,dt,turn*2.76)
    a.speed = speed
    a.phase += dt * (1.55 + 0.39 * speed)


def impact(a, g):
    """Only the jaws hit. Check the actual hull or swimmer at the snap."""
    length = a.scale[2]
    dx, dz = sin(a.yaw), cos(a.yaw)
    x, z = a.x + dx * 3.89 * length, a.z + dz * 3.89 * length
    g.sound_at("jawsnap", x, z, 0.85)
    if (
        g.marine_focus is not a
        or not g.can_hit()
        or not exposed(g)
        or g.ride is not a.vessel
        or not channel(g, a.x, a.z, g.x, g.z)
    ):
        return False
    c = g.ride
    p = HUNTERS[a.marine]
    if c:
        if getattr(c, "diving", False) or a.lock_y is not None:
            jaw = a.y + (0.91 - 3.2 * sin(a.pitch)) * a.scale[1]
            if abs(c.y - jaw) > 1.57 or not clear_bite(g, a, c.x, c.y, c.z):
                return False
        i, j = c.local(x, z)
        if hypot(max(0, abs(i) - c.width), max(0, abs(j) - c.length)) > 1.03 * length:
            return False
        if not g.marine_strike(a, p.hull):
            return False
        g.sound_at("skiimpact" if c.rig == 9 else "hullstrike", x, z, 0.86)
    else:
        longitudinal = (g.x - a.x) * dx + (g.z - a.z) * dz
        transverse = (g.x - a.x) * dz - (g.z - a.z) * dx
        if abs(transverse) > 1.10 or abs(longitudinal - 3.89 * length) > 1.48:
            return False
        if a.lock_y is not None or g.dive_depth > 0:
            # A surface breach passes overhead when the swimmer ducks.
            # At the snap the muzzle lies just below the skeleton's pivot.
            jaw = a.y + (0.91 - 3.2 * sin(a.pitch)) * a.scale[1]
            chest = g.floor + 1.08
            if abs(chest - jaw) > 0.74 or not clear_bite(g, a, g.x, chest, g.z):
                return False
        g.wound(p.bite, a, 1.42)
        if a.marine == "Titanoboa":
            g.coiled_until = g.t + 2.8
            g.stamina = max(0, g.stamina - .42)
            g.note("Constricted    /    Fire to break free", 2.6)
        if a.lock_y is None:
            g.marine_spray(x, z, a.yaw, 1.31)
        else:
            g.sound_at("bubbles", x, z, 0.63)
    return True


def tick(a, g, dt):
    p = HUNTERS[a.marine]
    t = g.t
    height = a.scale[1]
    focus = g.marine_focus is a
    y = -1.7 * height + 0.1 * sin(a.phase * 0.66)
    pitch = 0.0
    if a.mode == "breach":
        # Strike on the committed line. Never bend the jaws after a dodge.
        x, z = a.lock
        speed = a.burst_speed * (1 - 0.75 * ease(a.age, CONTACT, FOLLOW))
        if a.vessel:
            # At the snap, recoil from the hull and roll beneath the wake.
            speed = (
                -1.7
                if a.done
                else min(speed, max(0, (CONTACT - a.age + dt) / dt) * speed)
            )
        swim(a, g, dt, x, z, speed, 0)
        if a.lock_y is not None:
            # Keep the original bite plane through the entire pass.
            y = a.lock_y - 0.91 * height
        else:
            fall = ease(a.age, CONTACT, 0.58) if a.vessel else ease(a.age, 0.4, FOLLOW)
            lift = ease(a.age, 0, 0.31) * (1 - fall)
            y = height * (-1.34 + lift * (1.13 if a.vessel else 0.68))
            pitch = -0.19 * sin(min(1, a.age / 0.65) * 4.9)
        if a.age >= CONTACT and not a.done:
            a.done = True
            connected = impact(a, g)
            recovery = (
                (13 if a.vessel and a.vessel.rig == 9 else 9) if connected else 5.5
            )
            g.sea_ready = max(g.sea_ready, t + recovery)
        if a.age >= FOLLOW:
            a.cool = t + 10
            if focus:
                g.marine_focus = None
            a.change("dive")
            if a.lock_y is None:
                g.marine_spray(a.x, a.z, a.yaw, 1.28)
                g.sound_at("foamsplash", a.x, a.z, 0.53)
    elif a.mode == "dive":
        if a.lock_y is not None or g.submerged:
            y = a.y - 0.34 * (1 - ease(a.age, 0.38, 1.28))
        else:
            y = height * (-1.41 - 0.83 * ease(a.age, 0, 0.68))
        pitch = 0.21 * (1 - ease(a.age, 0.34, 1.44))
        swim(a, g, dt, *a.home, 4.7, 1.53)
        if a.age > 1.64:
            a.change("swim")
            a.lock_y = None
    elif a.mode == "windup" and focus:
        x, z = a.lock
        left = max(0.01, a.warning - a.age)
        run = max(0.0, a.dist(x, z) - a.reach_at_snap)
        # Save the last few metres of the approach for the breach.
        speed = clamp((run - 3.75) / left, 0.0, p.rush * 0.81)
        swim(a, g, dt, x, z, speed, 4.85)
        if a.lock_y is not None:
            y = a.lock_y - 0.91 * height - 0.24
            pitch = -0.07
        else:
            y = height * (-1.65 + 0.33 * ease(a.age, 0, a.warning))
        if a.age >= a.warning:
            a.burst_speed = min(
                p.rush, max(0.0, (a.dist(x, z) - a.reach_at_snap) / CONTACT)
            )
            a.change("breach")
            if a.lock_y is None:
                g.marine_spray(a.x, a.z, a.yaw, 1.35)
                g.sound_at("breach", a.x, a.z, 0.8)
            else:
                g.sound_at("bubbles", a.x, a.z, 0.79)
    elif focus:
        a.change("stalk")
        warning = (0.85 if g.ride else 1.04) * (.88**(awareness.tier(g)-2))
        x, z = aim(g, warning + CONTACT)
        gap = a.dist(x, z)
        reach = bite_reach(a, g.ride, x, z)
        target = target_plane(g)
        if target is not None:
            y = target - 1.12 * height
            pitch = clamp(atan2(a.y - y, max(4, gap)), -0.48, 0.48)
        aligned = abs(a.y - y) < 1.05
        if (
            reach - 1.22 < gap < reach + 8
            and aligned
            and channel(g, a.x, a.z, x, z)
            and (target is None or clear_bite(g, a, x, target, z))
        ):
            a.change("windup")
            a.reach_at_snap = reach
            a.vessel = g.ride
            a.warning = warning
            a.lock = x, z
            a.lock_y = target
            g.sound_at("bowrush", a.x, a.z, 0.88)
        elif gap < reach - 1.22:
            # Circle out instead of inflicting a hit from directly underneath.
            swim(a, g, dt, 2 * a.x - x, 2 * a.z - z, 4.1, 3.6)
        else:
            # Keep turning room while closing a large difference in depth.
            speed = p.cruise if aligned else clamp(gap - reach - 2.6, 0, p.cruise)
            swim(a, g, dt, x, z, speed, 3.2)
    else:
        a.change("swim")
        a.lock_y = None
        theta = 0.31 * t + 1.68 * a.uid
        x, z = a.home
        swim(a, g, dt, x + 5.7 * sin(theta), z + 5.7 * cos(theta), 2.42, 1.38)
        if target_plane(g) is not None:
            # Free-swimming animals cruise at different levels in deep water.
            y += min(0, land.ground(a.x, a.z) - y) * (0.42 + 0.23 * sin(theta))
            pitch = clamp((a.y - y) * 0.24, -0.32, 0.32)
    a.pitch = damp(a.pitch, pitch, 14, dt)
    goal = damp(a.y, y, 20 if a.mode == "breach" else 5.4, dt)
    step = dt * (1.55 if a.mode == "swim" else p.cruise * 0.68)
    if a.lock_y is None and a.mode in ATTACK:
        a.y = goal
    else:
        a.y = max(land.ground(a.x, a.z), a.y + clamp(goal - a.y, -step, step))
    if (
        a.mode in ("windup", "stalk", "breach")
        and t >= a.bubble_at
        and a.lock_y is None
        and not g.submerged
    ):
        a.bubble_at = t + (0.23 if a.mode == "stalk" else 0.13)
        g.splash(a.x, a.z, 0.62 if a.mode == "windup" else 0.39)
