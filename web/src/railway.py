"""The airport railway. The locomotive and bogies use a shared distance coordinate."""

from math import pi, sin, cos, atan2, hypot
import numpy as np
import navigation as nav
from bisect import bisect_left

NAMES = (
    "Diesel 047",
    "Passenger",
    "Infirmary",
    "Freight",
    "Armoured",
    "Flatbed",
    "Tanker",
    "Observation",
)
SERVICES = (
    "Return to controls",
    "Rest",
    "Medical supplies",
    "Take ammunition",
    "Repair plating",
    "Load / unload",
    "Refuel locomotive",
    "Scout threats",
)
L = 470.0
R = 50.0
HALF = L + pi * R
LAP = 2 * HALF
SPACING = 9.6
ORIGIN = 223.0


def clamp(x, a, b):
    return min(b, max(x, a))


def east(z, branch):
    # C1-continuous turnout with a level centre section.
    if not branch or abs(z) >= 170:
        return 1106.0, 0.0
    if abs(z) < 60:
        return 1152.0, 0.0
    a = (170 - abs(z)) * pi / 110
    return 1106 + 23 * (1 - cos(a)), (1 if z < 0 else -1) * 23 * pi / 110 * sin(a)


def route(s, branch=False):
    s %= LAP
    if s < L:
        return 1006.0, 235 - s, 0.0
    if s < HALF:
        a = (s - L) / R
        return 1056 - R * cos(a), -235 - R * sin(a), a
    if s < HALF + L:
        z = s - HALF - 235
        x, d = east(z, branch)
        return x, z, pi - atan2(d, 1)
    a = (s - HALF - L) / R
    return 1056 + R * cos(a), 235 + R * sin(a), pi + a


def corridor(u, v):
    x = 870 + u
    w = abs(v)
    main = abs(np.hypot(x - 1056, np.maximum(0, w - 235)) - R)
    aux = 1106 + 23 * (1 - np.cos(np.clip((170 - w) * pi / 110, 0, pi)))
    return np.minimum(main, np.hypot(abs(x - aux), np.maximum(0, w - 170)))


def grading(h, u, v):
    cut = corridor(u, v)
    terrain = 4 + (h - 4) * np.clip((cut - 7) / 9, 0, 1)
    # Carve the ravine below the eastern trestle while retaining its roadbed.
    valley = np.maximum(abs(870 + u - 1106) - 9, abs(v - 97) - 21)
    return terrain - 7.5 * np.clip(1 - valley / 8, 0, 1)


def configure(c):
    c.top = 31
    c.speed = 0.0
    c.width = 1.51
    c.length = 4.57
    c.custom_body = True
    c.damage = 0.23
    c.rail_s = 235 - min(c.z, 235.0)
    c.y = 4.19
    c.z = 235 - c.rail_s
    c.damage_cells = [100.0] * 8
    c.cars = 8
    c.cut = []
    c.alternate = False
    c.next_track = False
    c.rail_off = False
    c.rail_walk = False
    c.rail_roof = False
    c.rail_u = 0.0
    c.rail_v = -1.95
    c.rail_loot = [0, 2, 3, 3, 2, 0, 3, 0]
    c.rail_breach = True
    c.cargo_id = -1
    c.horn_at = c.clack_at = c.screech = c.detach_at = c.threat_at = -1.0
    c.rolling = 0.0
    c.brake = False
    c.rail_bob = 0
    c.in_tunnel = False
    c.lights = True
    c.sealed = True
    c.rail_eye = (c.x, 7.28, c.z - 2.06)
    c.rail_cruising = False


# True distance along the diverging track keeps the couplers together in turns.
_arcs = [0.0]
for _j in range(470):
    _arcs.append(_arcs[-1] + hypot(1.0, east(_j - 234.5, True)[1]))


def trail(c, i):
    s = c.rail_s
    if not c.alternate or not i or s < HALF:
        return s - i * SPACING
    a = s - HALF
    arc = (
        _arcs[-1] + a - L
        if a >= L
        else _arcs[int(a)] + (a % 1) * (_arcs[int(a) + 1] - _arcs[int(a)])
    )
    arc -= i * SPACING
    if arc <= 0:
        return HALF + arc
    if arc >= _arcs[-1]:
        return HALF + L + arc - _arcs[-1]
    j = bisect_left(_arcs, arc) - 1
    return HALF + j + (arc - _arcs[j]) / (_arcs[j + 1] - _arcs[j])


def position(c, i):
    s = trail(c, i)
    if i >= c.cars:
        s, branch = c.cut[7 - i]
    else:
        branch = c.alternate
    x, z, a = route(s, branch)
    if not i and c.rail_off:
        x += 1.25 * cos(a)
        z += 1.25 * sin(a)
        a += 0.18
    return x, z, a


def eye(c):
    i = clamp(int(c.rail_v / SPACING + 0.5), 0, c.cars - 1)
    x, z, a = position(c, i)
    v = c.rail_v - i * SPACING
    u = c.rail_u
    if c.rail_roof:
        u = clamp(u, -1.17, 1.17)
        h = 5.73 if i <= 4 else 5.28
    else:
        if i == 0 and v > -1.68:
            # Pass the long hood on the left-hand walkway.
            t = clamp((v + 1.68) / 0.64, 0, 1) * clamp((4.76 - v) / 0.81, 0, 1)
            u = u * (1 - t) - 1.13 * t
        elif i in (1, 2, 3, 4):
            u = clamp(u, -0.33, 0.33)
        elif i == 6 or (i == 5 and c.cargo_id >= 0):
            t = clamp((4.76 - abs(v)) / 0.75, 0, 1)
            u = u * (1 - t) - 1.24 * t
        h = 2.87 if c.rail_walk else 3.04
    return (
        x + u * cos(a) - v * sin(a),
        c.y + h + c.rail_bob,
        z + v * cos(a) + u * sin(a),
    ), a


def view(g, c):
    a = g.pan + pi * int(g.rear)
    if c.cab_view or c.rail_walk or c.in_tunnel or g.show_driver_weapon:
        return np.array(c.rail_eye), a, g.elev, c.roll * 0.27
    p = clamp(g.elev, -1.37, 0.58)
    # Off-axis travelling shot with enough clearance above trailing stock.
    back = 14.9 * cos(p)
    px = c.x - sin(a) * back
    pz = c.z + cos(a) * back
    py = max(c.y + 2.8, c.y + 2.15 - 14.9 * sin(p))
    if py < 9 and (
        abs(px - 1012) < 5
        and abs(pz - 224) < 18
        or abs(px - 1000) < 5
        and abs(pz + 159) < 18
        or abs(px - 1100) < 5
        and abs(pz + 122) < 18
        or abs(px - 1112) < 5
        and abs(pz - 175) < 18
    ):
        py = 10.5
    if abs(sin(a - c.yaw)) < 0.18 and cos(a - c.yaw) > 0:
        py = max(py, c.y + 5.1)
    return np.array([px, py, pz]), a, p, c.roll * 0.24


def wagon_use(e, c, i):
    g = e.g
    if not i:
        return controls(e, c)
    if i == 5:
        if abs(c.speed) > 1:
            return e.tell("Stop to transfer cargo")
        if c.cargo_id >= len(g.vehicles):
            c.cargo_id = -1
        if c.cargo_id >= 0:
            v = g.vehicles[c.cargo_id]
            x, z, a = position(c, i)
            xx, zz = x + 5 * cos(a), z + 5 * sin(a)
            if not v.fits(g, xx, zz, a):
                return e.tell("Unload on clear ground")
            v.x, v.z, v.y = xx, zz, nav.surface(xx, zz)
            c.cargo_id = -1
            return e.tell("Vehicle unloaded")
        x, z, a = position(c, i)
        for j, v in enumerate(g.vehicles):
            if (
                v.model in (1, 3, 4)
                and v.length < 3.4
                and not v.salvaged
                and not v.stalled
                and v.health > 0
                and hypot(x - v.x, z - v.z) < 10
            ):
                c.cargo_id = j
                return e.tell("Vehicle secured")
        return e.tell("Park a small vehicle beside the flatbed")
    if i == 7:
        e.sensor = g.t + 40
        return e.tell("Observation deck   /   Tracking movement")
    if c.rail_loot[i] <= 0:
        return e.tell("Carriage depleted")
    c.rail_loot[i] -= 1
    if i == 1:
        g.stamina = 1
        g.kit["Water"] += 1
    if i == 2:
        g.hp = min(100, g.hp + 40)
        g.kits += 1
    if i == 3:
        g.stock[g.weapon] += 18
        g.kit["Scrap"] += 4
    if i == 4:
        c.health = min(100, c.health + 27)
    if i == 6:
        c.fuel = c.fuel_capacity
    g.audio.play("equip")
    return e.tell(SERVICES[i] + "   /   " + str(c.rail_loot[i]) + " left")


def controls(e, c):
    g = e.g
    c.rail_walk = not c.rail_walk
    c.rail_u = 0.0
    c.rail_v = -1.98
    c.rail_roof = False
    c.cab_view = c.rail_walk
    c.sealed = not c.rail_walk
    g.pan = c.yaw + (pi if c.rail_walk else 0.65)
    g.elev = -0.09 if c.rail_walk else -0.31
    if not c.rail_walk:
        g.stow_driver()
    g.audio.play("railcouple", gain=0.38)
    e.tell(
        "Walk   /   U  Back to controls"
        if c.rail_walk
        else "Driving   /   P  Cab camera"
    )


def key(e, code):
    g = e.g
    c = g.ride
    if getattr(c, "edition", -1) != 12:
        return False
    if code == "KeyY":
        if g.t > c.horn_at:
            g.audio.play("railhorn")
            g.noise_event("engine")
            c.horn_at = g.t + 2.3
            if not g.explore:
                for a in g.local_herd:
                    if a.hp and a.dist(c.x, c.z) < 49:
                        a.last = (c.x, c.z)
                        a.knows = g.t + 6
    elif code == "KeyJ":
        c.next_track = not c.next_track
        e.tell("Next switch   /   " + ("Mountain" if c.next_track else "Trestle"))
        g.audio.play("railcouple", gain=0.5)
    elif code == "KeyU":
        controls(e, c)
    elif code == "KeyP":
        if c.rail_walk:
            return True
        c.cab_view = not c.cab_view
        g.pan = c.yaw + (0 if c.cab_view else 0.62)
        g.elev = -0.115 if c.cab_view else -0.31
    elif code == "KeyX" and c.rail_walk:
        if c.in_tunnel and not c.rail_roof:
            e.tell("Low clearance")
        elif c.rail_v < 5 or c.rail_v > 42:
            e.tell("Use roof access in cars 1 to 4")
        else:
            c.rail_roof = not c.rail_roof
            g.audio.play("steel")
    elif code == "KeyE":
        if c.rail_walk:
            wagon_use(e, c, clamp(int(c.rail_v / SPACING + 0.5), 0, c.cars - 1))
        elif abs(c.speed) > 1:
            e.tell("Brake to a stop first")
        elif c.in_tunnel or (abs(c.x - 1106) < 4 and 69 < c.z < 124):
            e.tell("Clear the bridge or tunnel first")
        else:
            g.transport()
    elif code == "KeyK":
        if abs(c.speed) > 1:
            e.tell("Stop before repairs")
        elif not g.explore and not g.kit["Repair kit"]:
            e.tell("Need a repair kit")
        else:
            if not g.explore:
                g.kit["Repair kit"] -= 1
            c.rail_off = False
            c.health = min(100, c.health + 50)
            c.damage_cells = [min(100, h + 38) for h in c.damage_cells]
            c.rail_breach = False
            c.tyre = False
            g.audio.play("wrench")
            e.tell("Running gear and rail line restored")
    elif code == "KeyN":
        if c.cars <= 1:
            e.tell("No trailing carriages")
        elif c.cars == 6 and c.cargo_id >= 0:
            e.tell("Unload the flatbed before uncoupling")
        elif c.rail_walk and c.rail_v > (c.cars - 1.5) * SPACING:
            e.tell("Leave the rear carriage first")
        elif c.detach_at < g.t:
            e.tell("Press N again to release " + NAMES[c.cars - 1])
            c.detach_at = g.t + 3
        else:
            c.cars -= 1
            c.cut.append([trail(c, c.cars), c.alternate])
            c.detach_at = -1
            g.audio.play("railcouple")
            e.tell(NAMES[c.cars] + " released")
    else:
        return False
    return True


def derail(e, c):
    c.rail_off = True
    c.speed = 0.0
    c.roll = -0.29
    c.health = max(10, c.health - 22)
    e.g.shakes.append((e.g.t, 3.1))
    e.g.audio.play("railwreck")
    e.tell("Derailed   /   K   Repair locomotive", 6)


def impacts(e, c):
    g = e.g
    c.threat_at = g.t + 0.25
    if g.explore or g.t < g.grace:
        return
    for i in range(c.cars):
        x, z, _ = position(c, i)
        if c.damage_cells[i] <= 0:
            continue
        for a in g.local_herd:
            if not a.hp or getattr(a, "bonded", False) or a.sedated > g.t:
                continue
            flying = a.kind == "ptera"
            if a.dist(x, z) > (5 if flying else 3.6) or abs(a.y - c.y) > 6:
                continue
            if not i and abs(c.speed) > 12 and not flying:
                a.hurt(g, 195)
                c.speed *= 0.89
                g.audio.play("ramcrunch")
                if c.speed > 19 and c.health < 32:
                    derail(e, c)
                return
            if a.kind not in (
                "ptera",
                "raptor",
                "deinon",
                "rex",
                "carno",
                "spino",
                "allo",
            ):
                continue
            c.threat_at = g.t + 3
            c.damage_cells[i] = max(0, c.damage_cells[i] - (8 if i == 4 else 27))
            g.audio.play("glass" if c.damage_cells[i] < 78 else "metalhit")
            if not i or (c.rail_walk and abs(c.rail_v - i * SPACING) < 5):
                if not i:
                    c.health = max(1, c.health - 6)
                elif c.rail_roof or i >= 5:
                    g.wound(9)
            e.tell(NAMES[i] + " under attack")
            if i == 6 and not c.damage_cells[i]:
                e.blast(x, z, 8)
                c.cars = 6
                c.cut = [[c.rail_s - j * SPACING, c.alternate] for j in range(7, 5, -1)]
                e.tell("Tanker rupture   /   Rear cars lost")
            return


def drive(e, c, dt, right, gas, boost):
    g = e.g
    # Prevent the ordinary car camera from taking control during a walk.
    if (
        not c.rail_cruising
        and not c.rail_walk
        and abs(c.speed) > 1.5
        and not c.cab_view
        and not g.aiming
    ):
        delta = atan2(sin(c.yaw + 0.59 - g.pan), cos(c.yaw + 0.59 - g.pan))
        if abs(delta) < 0.045 or g.t - g.looked < 0.45:
            c.rail_cruising = True
        else:
            g.pan += delta * min(1.0, dt * 2.42)
            g.elev += (-0.254 - g.elev) * min(1.0, dt * 2.42)
    old = c.yaw
    prev_heading = eye(c)[1] if c.rail_walk else 0.0
    t = g.t
    if c.rail_off:
        c.roll = -0.29
        c.speed = 0.0
        if c.health > 85:
            c.rail_off = False
    else:
        c.brake = g.handbrake or (not c.rail_walk and gas * c.speed < 0)
        speed = c.speed
        mass = 0.73 + c.cars * 0.088
        if c.brake:
            acc = 12.5
        elif gas and not c.rail_walk:
            acc = 5.6
        else:
            acc = 0.11 if c.rail_walk else 0.59
        target = (
            0
            if c.brake or not c.fuel or c.rail_walk
            else gas * (c.top if boost else 25)
            if gas > 0
            else gas * 14
        )
        c.speed += clamp(target - speed, -acc * dt / mass, acc * dt / mass)
        step = c.speed * dt
        if c.x > 1105:
            step /= hypot(1, east(c.z, c.alternate)[1])
        c.rail_s = (c.rail_s + step) % LAP
        if c.rail_s < HALF - 20 or c.rail_s > HALF + L + 26:
            c.alternate = c.next_track
        if (
            c.rail_breach
            and abs(c.speed) > 0.1
            and abs(c.x - 1106) < 3
            and abs(c.z - 70) < 1.18
        ):
            if abs(c.speed) > 18:
                derail(e, c)
            else:
                c.rail_breach = False
                e.tell("Slow pass   /   Damaged rail cleared")
        c.rolling += abs(step)
        if not c.rail_off:
            c.roll = sin(c.rail_s * 0.77) * min(0.012, 0.0005 * abs(c.speed))
        c.pitch = 0.003 * sin(c.rolling * 1.75)
        c.spin -= step / 0.423
    c.x, c.z, c.yaw = position(c, 0)
    c.y = 4.19
    c.in_tunnel = 1129 < c.x and abs(c.z) < 46
    if c.cargo_id >= 0:
        if c.cargo_id >= len(g.vehicles) or g.vehicles[c.cargo_id].model not in (
            1,
            3,
            4,
        ):
            c.cargo_id = -1
        else:
            v = g.vehicles[c.cargo_id]
            v.x, v.z, v.yaw = position(c, 5)
            v.y = 5.37
    c.rail_bob = sin(t * 8) * min(0.032, 0.0012 * abs(c.speed))
    if c.rail_walk:
        _, heading = eye(c)
        d = g.pan - heading
        walk = (6.1 if boost else 3.7) * dt
        c.rail_v = clamp(
            c.rail_v + walk * (right * sin(d) - gas * cos(d)),
            4.96 if c.rail_roof else -2.35,
            min(42.0, c.cars * SPACING - 1.0)
            if c.rail_roof
            else c.cars * SPACING - 1.0,
        )
        c.rail_u = clamp(c.rail_u + walk * (right * cos(d) + gas * sin(d)), -0.96, 0.96)
        if c.rail_roof and (c.cars <= 1 or (abs(c.z) < 51 and c.x > 1130)):
            c.rail_roof = False
        if gas or right:
            c.rail_bob += sin(11 * t) * 0.041
        c.rail_eye, new_heading = eye(c)
        g.pan += atan2(sin(new_heading - prev_heading), cos(new_heading - prev_heading))
        g.x, y, g.z = c.rail_eye
        g.floor = y - 1.64
    else:
        c.rail_eye, _ = eye(c)
        g.x, g.floor, g.z = c.x, c.y, c.z
        g.pan += atan2(sin(c.yaw - old), cos(c.yaw - old))
        if (
            c.in_tunnel
            and abs(atan2(sin(g.pan - c.yaw), cos(g.pan - c.yaw))) > 0.61
            and not c.cab_view
        ):
            g.pan = c.yaw
            g.elev = clamp(g.elev, -0.16, 0.25)
    g.facing = c.yaw
    g.driven += abs(c.speed) * dt
    c.fuel = max(
        0, c.fuel - dt * (0.023 + 0.005 * abs(c.speed)) * getattr(g, "consumption", 1)
    )
    if t > c.threat_at:
        impacts(e, c)
    if t >= c.clack_at and abs(c.speed) > 1.5:
        g.audio.play("railclack", gain=0.29 + 0.009 * abs(c.speed))
        c.clack_at = t + 5.6 / abs(c.speed)
        g.noise_event("engine")
    if t >= c.screech and c.brake and abs(c.speed) > 5:
        c.screech = t + 1.4
        g.audio.play("railsqueal")
    return True


def ram(g, c, side, strong):
    c.health = max(5, c.health - (25 if strong else 14))
    c.damage_cells[0] = c.health
    c.speed *= 0.64
    g.ram_ready = g.t + 5
    g.next("recoilcar")
    if strong and c.health < 65:
        derail(g.exp, c)
    else:
        g.audio.play("ramcrunch")
        g.shakes.append((g.t, 1.7))


def hud(e, c, ui, green, amber):
    i = clamp(int(c.rail_v / SPACING + 0.5), 0, c.cars - 1)
    if c.rail_walk:
        title = NAMES[i] + "   /   " + str(int(c.damage_cells[i])) + "%"
        text = "E   " + SERVICES[i] + "     •     X   Roof     •     U   Drive"
    else:
        title = (
            "047    /    "
            + ("MOUNTAIN" if c.next_track else "TRESTLE")
            + "     •     "
            + str(c.cars - 1)
            + " cars"
        )
        text = "P   Cab     U   Walk     Y   Horn     J   Switch     N   Uncouple"
        if c.rail_off:
            text = "Derailed     /     K   Repair"
        elif c.rail_breach and 1103 < c.x < 1110 and -65 < c.z < 69 and not c.alternate:
            text = (
                "Damaged track in %.0f m     /     Slow below 65 km/h or stop and press K"
                % (70 - c.z)
            )
    ui.box(38, 251, 532, 70, (5, 15, 17, 199), 4)
    ui.txt(title, 54, 271, 18, amber, "b")
    ui.txt(text, 54, 298, 15, green, "b")


def infrastructure():
    groups = []

    def group(x, z):
        items = []
        groups.append((x, z, items))

        def place(a, y, b, w, h, d, k=1):
            items.append((x + a, y, z + b, w, h, d, k))

        return place

    # Mountain tunnel. Lined service ducts, recess lamps and staggered outcrops.
    p = group(1152, 0)
    for s in (-1, 1):
        p(3.72 * s, 7.49, 0, 0.44, 3.5, 46, 0)
        for h in (4.72, 4.95, 8.91):
            p(3.21 * s, h, 0, 0.084, 0.063, 46, 1)
        for j in range(-5, 6):
            p(3.26 * s, 8.87, j * 8, 0.085, 0.145, 1.23, 5)
            p(3.246 * s, 7.2, j * 8 + 1.7, 0.138, 3.31, 0.17, 14)
            ridge = 3 + 2 * sin(7 * j) + 6 * cos(0.26 * j)
            for k in range(4):
                h = max(0.41, 5 + ridge * 0.57 - k * 2 + 0.77 * sin(j * 16 + k * 7))
                p(s * (7.24 + 5.44 * k), 4.55 + h, j * 8, 3.2, h, 4.48, 20)
            p(0, 13 + ridge * 0.34, j * 8, 6, 2 + ridge * 0.34, 4.1, 20)
        p(0, 10.79, s * 46, 4.75, 0.52, 0.61, 14)
        for a in (-4, 4):
            p(a, 7, s * 46, 0.76, 3.6, 0.61, 0)
    p(0, 11, 0, 4, 0.56, 46, 1)
    for j in range(-5, 6):
        p(0, 10.27, j * 8, 3.72, 0.25, 0.32, 0)
    # Trestle bridge across the gorge.
    p = group(1106, 97)
    p(0, 3.74, 0, 2.06, 0.29, 29)
    for side in (-1, 1):
        p(side * 2.07, 3.21, 0, 0.157, 0.28, 29)
        p(side * 2.07, 5.12, 0, 0.091, 0.061, 29, 3)
        p(side * 2.07, 4.61, 0, 0.062, 0.048, 29, 3)
        for j in range(-7, 8):
            p(side * 2.07, 4.57, j * 4, 0.076, 0.59, 0.085)
            if j % 2 == 0:
                p(side * 1.67, 0.021, j * 4, 0.319, 3.31, 0.43, 1)
                p(side * 1.67, 3, j * 4, 0.4, 0.19, 1.19, 3)
    # Covered platforms, freight yards, station lights and turnouts.
    for x, z, side in [
        (1006, 224, 1),
        (1006, -159, -1),
        (1106, -122, -1),
        (1106, 175, 1),
    ]:
        p = group(x, z)
        p(side * 5.9, 4.16, 0, 3.47, 0.23, 19, 0)
        p(side * 2.62, 4.407, 0, 0.163, 0.016, 19, 14)
        p(side * 6, 8.25, 0, 3.8, 0.19, 17, 8)
        for j in range(-2, 3):
            p(6 * side, 6, j * 8, 0.16, 2.34, 0.164, 1)
            p(side * 5.8, 7.94, j * 8, 3.25, 0.127, 0.14, 1)
            p(side * 4.11, 7.76, j * 8, 0.78, 0.042, 0.11, 5)
            if j < 2:
                p(side * 6, 4.86, j * 8 + 4, 0.36, 0.112, 2.44, 2)
                for n in (-1, 1):
                    p(side * 6, 4.62, j * 8 + 4 + 2 * n, 0.28, 0.19, 0.078)
        for j in range(4):
            p(12 * side, 5.49, j * 6 - 9, 1.25, 1.41, 2.76, (3, 1, 9, 7)[j])
            for k in range(20):
                p(10.74 * side, 5.47, j * 6 - 11.65 + k * 0.27, 0.032, 1.28, 0.03)
        p(-2 * side, 5.864, -20, 0.108, 1.846, 0.108)
        p(-2 * side, 7.29, -20, 0.266, 0.662, 0.2, 8)
        p(-2 * side, 7.6, -19.79, 0.13, 0.13, 0.034, 10)
    for x in (1006, 1106):
        for z in (-202, 0, 202):
            if x == 1106 and z == 0:
                continue
            p = group(x, z)
            for s in (-1, 1):
                p(s * 3, 5.448, s * 4.8, 0.098, 1.48, 0.09, 14)
                p(s * 3, 6.58, s * 4.8, 0.1, 0.47, 0.26, 8)
                p(s * 3, 6.69, s * 4.8, 0.117, 0.106, 0.18, 11)
            for j in range(-4, 5):
                p(0, 4.029, j, 0.59, 0.102, 0.47, 2)
    return [(x, z, np.asarray(rows, "f4")) for x, z, rows in groups]


def exhaust(c, t):
    rows = []
    for s in (-1, 1):
        for i in range(9):
            age = (0.994 * t + i / 9) % 1
            w = 0.041 + 0.194 * age
            rows.append(
                (
                    0.521 * s + 0.22 * age * sin(i),
                    4.34 + age * 1.84,
                    3.49 + age * abs(c.speed) * 0.41,
                    w,
                    0.103 + age * 0.16,
                    w,
                    24,
                )
            )
        if c.brake and abs(c.speed) > 5:
            for j in range(10):
                age = (3.5 * t + j * 0.1) % 1
                rows.append(
                    (
                        s * (0.82 + 0.46 * age),
                        0.08 + 0.91 * age * (1 - age),
                        2.88 + age * 1.27,
                        0.019,
                        0.016,
                        0.093,
                        11,
                    )
                )
    return rows


def register(roofs):
    import frontiers

    for s in [-1, 1]:
        nav.add(1152 + 3.72 * s, 0, 0.44, 46, 0, 3.4, 10.6, False)
        nav.add(1106 + 2.07 * s, 97, 0.09, 29, 0, 3.9, 5.12, False)
    roofs.append((1152, 0, 3.5, 46, 10.43))
    nav.add(1152, 0, 4, 46, 0, 10.44, 11.56, False)
    for x, z, side in [
        (1006, 224, 1),
        (1006, -159, -1),
        (1106, -122, -1),
        (1106, 175, 1),
    ]:
        frontiers.PLATFORMS.append((x + side * 5.9, z, 3.47, 19, 4.39))
        roofs.append((x + side * 6, z, 3.8, 17, 8.44))
        nav.add(x + side * 6, z, 3.8, 17, 0, 8.06, 8.44, False)
        for j in range(-2, 3):
            nav.add(x + side * 6, z + j * 8, 0.16, 0.16, 0, 4, 8.25, False)
        for j in range(4):
            nav.add(x + side * 12, z + j * 6 - 9, 1.25, 2.76, 0, 4, 6.9, False)


def clearance(c, x, z, r):
    # Near the line, resolve parked/detached carriage contacts in each local frame.
    for i in range(8):
        px, pz, a = position(c, i)
        if abs(x - px) + abs(z - pz) > 9 + 2 * r:
            continue
        cs = cos(a)
        sn = sin(a)
        u = (x - px) * cs + (z - pz) * sn
        v = (x - px) * sn - (z - pz) * cs
        w = 1.51 + r - abs(u)
        d = 4.56 + r - abs(v)
        if min(w, d) <= 0:
            continue
        if w <= d or (0 < i < c.cars - 1):
            side = w if u > 0 else -w
            x += side * cs
            z += side * sn
        else:
            side = d if v > 0 else -d
            x += side * sn
            z -= side * cs
    return x, z
