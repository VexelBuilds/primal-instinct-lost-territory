"""Short, staggered observations feed a shared hunting plan.

Only actual observations and audible cues update last-known positions. Pack
roles are tactical targets, never shortcuts around collision or bite checks.
"""

from math import atan2, cos, hypot, sin

import land
import navigation as nav
from fieldguide import HUNTERS, PACK


def tier(g):
    # Native encounters without field rules retain their original baseline.
    return max(1, getattr(g, "challenge_rank", 2))


def radius(g):
    return (4.0 / 3.0) ** (tier(g) - 2)


def persistence(g):
    return 10 * 2 ** (tier(g) - 1)


def delay(g):
    return 1.2 / 2 ** (tier(g) - 1)


def visible(a, g, d):
    """Peripheral sight, movement and silhouettes. Close range is omnidirectional."""
    if (
        g.explore
        or g.wild_hidden
        or g.in_smoke
        or g.evacuating
        or g.t <= g.grace
        or (g.scenario == "ambush" and g.t < 10)
    ):
        return False
    if d < 3.8:
        return True
    if g.cover and g.low:
        return False
    hunting = a.knows > g.t or a.angry > g.t
    sight = 23.0 if a.kind != "dilo" else 18.0
    if hunting:
        sight *= 1.28
    if g.ride:
        sight *= 1.6
    elif g.running or g.t - g.last_gun < 1.6:
        sight *= 1.36
    elif g.low:
        sight *= 0.68
    if not getattr(g, "lamp", False):
        sight *= 1 - (0.08 if a.kind in PACK else 0.28) * g.night
    sight *= (1.0 - 0.18 * g.storm) * radius(g)
    if d > sight:
        return False
    forward = ((g.x - a.x) * sin(a.yaw) + (g.z - a.z) * cos(a.yaw)) / d
    return forward > (-0.62 if hunting else -0.21) or (d < 7 and (g.ride or g.running))


def react(a, g, d, previous):
    """Face a disturbance immediately, then take time to commit to attacking."""
    t = g.t
    if a.seen:
        if not previous and t > a.watch_until:
            a.react_until = t + delay(g)
            a.plan = 0
            a.observation = None
            if a.kind in PACK and g.t > getattr(g, "rally_at", -1):
                g.rally_at = t + 4.8
                g.sound_at("clicks" if a.kind == "raptor" else a.kind, a.x, a.z, 0.65)
        v = g.ride
        a.course = (v.speed * sin(v.yaw), -v.speed * cos(v.yaw)) if v else (g.vx, g.vz)
        a.watch_until = t + persistence(g)
        a.observation = a.last
        a.search_i = 0
        a.probe = t + 1.4
        a.knows = a.watch_until
        if d < 5.5:
            a.target = None
            a.fed = -1
    elif a.observation and t < a.watch_until:
        # Start with the direction of travel. Then alternate both flanks and
        # revisit the last sighting. Pack members cover different quadrants.
        if t >= a.probe or a.dist(*a.last) < 1.1:
            a.probe = t + 3.5
            vx, vz = a.course
            x, z = a.observation
            theta = atan2(vx, vz) if hypot(vx, vz) > 0.38 else atan2(x - a.x, z - a.z)
            i = a.search_i
            side = 1 if a.uid % 2 else -1
            theta += side * (0.0, 0.92, -1.29, 2.33, 0)[i % 5]
            r = (min(7, 2.9 + hypot(vx, vz) * 1.4), 6.0, 7.5, 4.0, 0.0)[i % 5]
            point = nav.bounds(x + r * sin(theta), z + r * cos(theta))
            if a.kind == "spino" or land.ground(*point) > -1.15:
                a.last = point
            a.search_i += 1
        a.knows = max(a.watch_until, a.knows)
    if a.seen or a.knows > t:
        a.gaze = atan2(a.last[0] - a.x, a.last[1] - a.z)
        a.look_until = t + 0.65


def hesitate(a, g, dt):
    if a.seen and g.t < a.react_until and a.kind in HUNTERS:
        a.change("stalk")
        a.turn(*a.last, dt, 6.0)
        a.speed = max(0.0, a.speed - 24 * dt)
        return True
    return False


def fooled(a, g):
    """First throw works at full strength. Memory fades with time."""
    if not g.active:
        return False
    if getattr(a, "flare_stamp", -1e4) != g.release:
        old = getattr(a, "flare_stamp", -1e4)
        a.wary = min(3, getattr(a, "wary", 0) + 1) if 0 < g.release - old < 46 else 0
        a.flare_stamp = g.release
    return g.t - g.release < (12.0, 3.6, 2.3, 1.45)[a.wary]


def coordinate(g):
    """Assign roles from the latest shared evidence, not the player's camera."""
    allies = []
    for a in g.local_herd:
        if a.kind not in ("raptor", "deinon"):
            continue
        a.role = -1
        if (
            a.hp
            and a.sedated < g.t
            and a.dazzled < g.t
            and a.scared < g.t
            and getattr(a, "breed", "") != "Gallimimus"
            and not getattr(a, "bonded", False)
            and a is not getattr(getattr(g, "exp", None), "pet", None)
        ):
            allies.append(a)
    if not allies:
        return
    scouts = [a for a in allies if a.seen or a.knows > g.t]
    if not scouts:
        return
    scout = max(scouts, key=lambda b: (b.seen, b.knows))
    x, z = scout.last
    local = [a for a in allies if a.dist(scout.x, scout.z) < 34]
    local.sort(
        key=lambda b: (
            b.dist(x, z)
            + 11 * (b.cool > g.t)
            + 3 * (not b.seen)
            - 2 * (b.uid == g.leader)
        )
    )
    route = getattr(scout, "course", (0, 0))
    if hypot(*route) < 0.42:
        route = (x - scout.x, z - scout.z)
    bearing = atan2(*route)
    if not g.ride:
        for a in local:
            if a.kind == "raptor":
                g.leader = a.uid
                break
    for i, a in enumerate(local):
        a.role = i
        a.hunt_bearing = bearing
        if not a.seen and scout.seen and a.knows < g.t + 2:
            a.last = (x, z)
            a.knows = g.t + 3.5
            a.look_until = g.t + 0.8
            a.gaze = atan2(x - a.x, z - a.z)


def intercept(a, g, x, z, dist):
    """One presses, one cuts ahead and the others flank or wait in cover."""
    if a.role < 0 or dist < 3.8 or not (a.seen or a.knows > g.t):
        return x, z
    rank = tier(g)
    side = 1 if a.role % 2 else -1
    if a.role == 0:
        return x, z
    if a.role == 2 and rank >= 2:
        reach = min(dist * 0.65, 6.5)
        lateral = 1.7
    elif a.role == 4 and rank >= 3:
        reach = min(dist * 0.94, 9.5)
        lateral = 2.4
    else:
        reach = min(dist * 0.28, 3.8)
        lateral = min(dist * 0.56, 3.1 + rank * 0.8)
    dx, dz = sin(a.hunt_bearing), cos(a.hunt_bearing)
    return nav.bounds(
        x + dx * reach + side * lateral * dz, z + dz * reach - side * lateral * dx
    )


def escape_route(a, g, x, z):
    # Project a shoulder-width detour when a head, trunk or doorway prevents
    # an otherwise legal grid route. Commit to one side before trying again.
    toward = atan2(x - a.x, z - a.z)
    best = None
    width = 0.41 if a.kind in PACK else 0.94
    for offset in (1.36, -1.36, 1.88, -1.88, 2.74, -2.74):
        angle = toward + a.detour_side * offset
        u, v = nav.bounds(a.x + 2.9 * sin(angle), a.z + 2.9 * cos(angle))
        h = nav.surface(u, v)
        if abs(h - a.y) > 1.35 or (a.kind != "spino" and land.ground(u, v) < -1.12):
            continue
        if nav.blocked(a.x, a.y + 0.8, a.z, u, h + 0.8, v, wide=width, gone=g.gone):
            continue
        cost = hypot(x - u, z - v) + (0.9 if offset < 0 else 0)
        if best is None or best[0] > cost:
            best = (cost, u, v)
    if best is not None:
        a.route = [best[1:]]
    else:
        a.route = []
    a.detour_side *= -1
    a.plan = g.t + 0.86
    a.stalled = 0.0


def imprint(g, x, y, z, yaw, width):
    """Leave staggered prints on damp soil. A large footfall can flush nearby birds."""
    if y < 0.015 or g.preview:
        return
    h = land.ground(x, z)
    if h < 0.01 or abs(h - y) > 0.24:
        return
    if g.storm > 0.14 or g.mud > 0.27 or h < 0.38:
        g.predator_tracks.append(
            (g.t, x, h, z, cos(yaw), sin(yaw), width, 1.31 * width)
        )
        if len(g.predator_tracks) > 26:
            del g.predator_tracks[:-26]
    if width > 0.27 and g.t > g.birds_ready:
        # Never launch birds from the water, airfield or the centre of a
        # building. Use the closest actual tree canopy as the launch point.
        g.birds_ready = g.t + 1.3
        for u, v, _, _, _, _, _, _, tree, key in nav.nearby(x, z):
            if tree and key not in g.gone and hypot(x - u, z - v) < 8:
                g.flight_birds = (
                    g.t,
                    u,
                    land.ground(u, v) + 4.9,
                    v,
                    atan2(u - x, v - z),
                )
                g.birds_ready = g.t + 15
                g.sound_at("chirp", u, v, 0.57)
                break
