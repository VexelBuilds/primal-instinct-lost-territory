"""Depth-dependent tyre contact, intake flooding and recovery, in metres and seconds."""

from math import atan2, cos, sin, hypot, pi
import land
import navigation as nav
from predator import damp, clamp
from geometry import ease

# Air intake, immersed hull height, time to flood the cabin, terminal sink speed.
CHASSIS = (
    (0.91, 1.12, 5.6, 1.42),  # Ranger
    (0.56, 0.81, 2.1, 1.24),
    (1.23, 1.51, 6.6, 1.53),
    (0.38, 0.49, 0.67, 1.95),
    (0.67, 0.82, 1.72, 1.31),
    (0.87, 1.03, 4.84, 1.53),
    (1.02, 1.30, 2.84, 2.11),
    None,
    (0.28, 0.78, 4.8, 1.22),
)


def eligible(c):
    return c.model != 7 and getattr(c, "edition", -1) not in (1, 8, 12)


def profile(c):
    intake, keel, fill, speed = (
        (1.37, 1.51, 2.43, 2.8) if getattr(c, "edition", -1) == 13 else CHASSIS[c.model]
    )
    if c.snorkel:
        intake += 0.55
        keel = max(keel, intake + 0.16)
    if c.waterproof:
        intake += 0.22
        fill *= 1.77
    breach = (100 - c.health) / 320 + 0.19 * int(getattr(c, "door_lost", False))
    return intake * (1 - breach * 0.51), keel, fill / (1 + breach), speed


def restore(c):
    c.stalled = c.sunk = c.diving = c.glass_broken = False
    c.wet_clock = c.flooding = c.immersion = 0.0
    c.door_lost = c.window_jam = False
    c.crumple = c.bog = c.heat = 0.0
    c.tyre = False
    c.flats = set()
    c.lights = True
    c.health = 100.0


def resistance(c):
    if c.stalled:
        return 0.0
    intake, keel, _, _ = profile(c)
    return (
        1
        - 0.49 * ease(c.immersion, 0.16, intake)
        - 0.44 * ease(c.immersion, intake, keel + 0.28)
    )


def flooded_exit(g, c):
    if (
        c.health < 40
        and c.model not in (1, 3, 4)
        and not getattr(c, "door_lost", False)
        and not c.glass_broken
    ):
        if not getattr(c, "window_jam", False):
            c.window_jam = True
            g.audio.play("metalhit", gain=0.42)
            g.note("Door jammed    /    Press E again to break the window", 4)
            return True
        c.glass_broken = True
        g.audio.play("glass", gain=0.91)
    # Keep swimmers on their side of a wall, outside the hull and above the bed.
    s, a = sin(c.yaw), cos(c.yaw)
    for u, v in ((-1, 0), (1, 0), (-1, -0.65), (1, -0.65), (0, -1), (0, 1)):
        for margin in (0.69, 1.18):
            x = c.x + u * a * (c.width + margin) + v * s * (c.length + margin)
            z = c.z + u * s * (c.width + margin) - v * a * (c.length + margin)
            bed = land.ground(x, z)
            y = max(bed, min(-1.17, c.y - 0.13))
            if abs(y - c.y) > 1.89 or nav.blocked(
                c.x, c.y + 1.0, c.z, x, y + 1.0, z, wide=0.22, gone=g.gone
            ):
                continue
            px, pz = nav.collide(x, z, y, 0.37, gone=g.gone, afloat=bed < 0)
            if hypot(px - x, pz - z) > 0.03 or any(
                abs(o.y - y) < 2.4 and o.outside(x, z, 0.37) != (x, z)
                for o in g.vehicles
            ):
                continue
            if g.raider:
                g.release_raider(False)
            g.stow_driver()
            g.ride = None
            g.rear = g.handbrake = False
            g.x, g.z, g.floor = x, z, 0.0
            g.enter_water(bed)
            g.floor = min(g.floor, y)
            if g.floor < -0.72:
                g.elev = 0.14
                g.splash(x, z, 1.5)
                g.audio.play("bubbles", gain=0.73)
                g.note("Swim clear    /    X or Space to surface", 2.8)
            g.stamina = 1.0
            g.interact_held = True
            g.safety = g.t + 1.25
            g.lastaction = g.t
            c.speed = c.steer = 0.0
            return True
    g.note("Exit obstructed    /    Try the opposite side")
    return True


def _sink(g, c, dt, active):
    bed = land.ground(c.x, c.z)
    depth = max(0.0, -bed)
    intake, keel, fill, speed = profile(c)
    if not c.immersion and active:
        g.splash(c.x, c.z, 1.6)
        if abs(c.speed) > 3.0:
            g.audio.play("foamsplash", gain=0.76)
            g.noise_event("engine")
    c.immersion = depth
    c.wet_until = g.t + 5
    if depth > intake:
        c.wet_clock += dt
        if not c.stalled and c.wet_clock > (
            0.05 if c.model == 8 else 0.42 if not c.waterproof else 1.12
        ):
            c.stalled = True
            c.health = max(1.0, c.health - 11.0) if c.health else 0.0
            if active:
                g.audio.play("plunge", gain=0.83)
                g.shakes.append((g.t, 0.75))
                g.alert_until = max(g.alert_until, g.t + 4.0)
                g.note("Water in the engine    /    E to escape", 3.0)
                if g.raider:
                    g.release_raider(False)
    else:
        c.wet_clock = max(0.0, c.wet_clock - 2 * dt)
    if c.stalled:
        c.flooding = min(
            1.0, c.flooding + dt / fill * (1.65 if c.glass_broken else 1.0)
        )
        c.speed = damp(c.speed, 0.0, 1.55, dt)
        c.brake = False
        if abs(c.speed) < 0.15:
            c.speed = 0.0
    # Both axles and the lateral bank affect pitch and roll. A plunging axle
    # cannot pull a buoyant hull straight to the bottom of a drop-off.
    sn, cs = sin(c.yaw), cos(c.yaw)
    reach = c.length * 0.64
    width = c.width * 0.83
    y0 = land.ground(c.x + sn * reach, c.z - cs * reach)
    y1 = land.ground(c.x - sn * reach, c.z + cs * reach)
    yl = land.ground(c.x - cs * width, c.z - sn * width)
    yr = land.ground(c.x + cs * width, c.z + sn * width)
    deck = max(bed, (y0 + y1) * 0.5, (yl + yr) * 0.5)
    freeboard = -keel * (0.66 + 0.26 * c.flooding) + 0.05 * sin(g.t * 3.8)
    if c.flooding > 0.54:
        freeboard -= speed * (c.flooding - 0.54) ** 2 * 4.2
    target = max(deck, freeboard) if c.flooding < 1 else deck
    # A moving chassis follows a steep bank faster than a stationary wreck
    # sinks. Lose the extra entry velocity once the motor dies.
    plunge = speed if c.stalled else speed + 0.35 * abs(c.speed)
    c.y = max(deck, c.y + clamp(target - c.y, -dt * plunge, dt * 2.5))
    afloat = ease(c.y - deck, 0.0, 0.31)
    bank = clamp(atan2(yr - yl, 2 * width), -0.51, 0.51)
    pitch = clamp(atan2(y0 - y1, 2 * reach), -0.61, 0.61)
    pitch += (-0.09 - 0.37 * c.flooding - pitch + 0.03 * sin(g.t * 3.0)) * afloat
    lean = 1.38 if c.model == 3 else 0.68 if c.model == 4 else 0.35
    bank += (lean * c.flooding + 0.071 * sin(g.t * 2.33) - bank) * afloat
    c.pitch = damp(c.pitch, pitch, 4.6, dt)
    c.roll = damp(c.roll, bank, 4.6, dt)
    c.diving = c.y < -1.67
    c.altitude = 0.0
    if active:
        g.floor = c.y
        if c.diving and g.t > getattr(c, "hiss", 0):
            c.hiss = g.t + 1.3
            g.audio.play("bubbles", gain=0.41)
    if c.flooding >= 1 and c.y <= deck + 0.01 and not c.sunk:
        c.sunk = True
        c.land_time = g.t
        c.speed = 0.0
        if active:
            g.audio.play("metalhit", gain=0.44)
            g.shakes.append((g.t, 0.89))


def water_tick(g, dt):
    c = g.ride
    if g.tow_line:
        _tow(g, dt)
    if c and not g.overturn and eligible(c):
        if (
            (c.y <= (0.08 if c.model == 8 else 0.75) or c.immersion and c.model < 7)
            and nav.surface(c.x, c.z) <= 0.01
            and land.ground(c.x, c.z) < -0.02
        ):
            _sink(g, c, dt, True)
            if c.immersion > 0.18:
                g.wet_vehicles.add(c)
        elif c.immersion:
            c.immersion = c.wet_clock = 0.0
            c.diving = False
            g.wet_vehicles.discard(c)
    if g.t >= g.wreck_scan:
        g.wreck_scan = g.t + 2.0
        # Reattach persistent wrecks after loading a save.
        g.wet_vehicles.update(v for v in g.vehicles if v.immersion and not v.sunk)
    for wreck in tuple(g.wet_vehicles):
        if wreck is c:
            continue
        if wreck not in g.vehicles or wreck.sunk or not wreck.immersion:
            g.wet_vehicles.discard(wreck)
        elif not g.tow_line or wreck is not g.tow_line[1]:
            _sink(g, wreck, dt, False)


def _tow(g, dt):
    truck, wreck = g.tow_line
    if (
        truck not in g.vehicles
        or wreck not in g.vehicles
        or truck is not g.ride
        or truck.immersion > 0.15
    ):
        g.tow_line = None
        return
    dx, dz = truck.x - wreck.x, truck.z - wreck.z
    distance = hypot(dx, dz)
    if distance > 62.0:
        g.tow_line = None
        g.note("Winch cable released    /    Out of range")
        return
    if distance < truck.length + wreck.length + 1.1:
        g.tow_line = None
        g.note("Cable released    /    Drain the engine on land", 2.8)
        return
    t = min(1.0, dt * 3.6 / distance)
    x, z = wreck.x + dx * t, wreck.z + dz * t
    deck = nav.surface(x, z)
    bed = deck if deck > 0.0 else land.ground(x, z)
    y = max(bed, wreck.y + clamp(bed - wreck.y, -dt * 3.2, dt * 3.2))
    px, pz = nav.collide(x, z, y, wreck.width, gone=g.gone, afloat=bed < 0)
    if hypot(px - x, pz - z) > 0.1 or any(
        o is not wreck and abs(o.y - y) < 2.4 and o.outside(x, z, wreck.width) != (x, z)
        for o in g.vehicles
    ):
        g.tow_line = None
        g.note("Cable released    /    Clear the path")
        return
    wreck.spin += 3.6 * dt / wreck.radius
    wreck.x, wreck.y, wreck.z = x, y, z
    wreck.pitch = damp(wreck.pitch, 0.13 if bed < 0.0 else 0.0, 4.0, dt)
    wreck.roll = damp(wreck.roll, 0.0, 3.0, dt)
    wreck.immersion = max(0.0, -bed)
    wreck.diving = y < -1.67
    wreck.sunk = False
    if bed > 0.03:
        wreck.pose(0.0, 0.0, 0.0)
        g.tow_line = None
        g.note("Vehicle recovered    /    Drain and repair in Garage", 3.0)


def recover_vehicle(e, i):
    from driving import Car

    g = e.g
    c = g.ride

    def nearby(condition, r):
        return min(
            (
                v
                for v in g.vehicles
                if v is not c
                and eligible(v)
                and not v.salvaged
                and condition(v)
                and hypot(v.x - g.x, v.z - g.z) < r
            ),
            key=lambda v: hypot(v.x - g.x, v.z - g.z),
            default=None,
        )

    if i < 3:
        if not c or not eligible(c) or c.model == 8:
            return "Board a road vehicle"
        if abs(c.speed) > 0.65 or c.immersion > 0.15:
            return "Stop on dry ground"
        flag = ("snorkel", "waterproof", "winch")[i]
        if getattr(c, flag):
            return "Already fitted"
        if not e.spend(3):
            return "Need 3 scrap"
        setattr(c, flag, True)
        e.sound("metalhit")
        return ("Raised intake", "Sealed electrics", "Recovery winch")[i] + " fitted"
    if i == 3:
        if c or g.swimming:
            return "Stand on shore first"
        if len(g.vehicles) > 120:
            return "Vehicle limit reached"
        existing = nearby(lambda v: v.winch_truck, 45)
        if existing:
            return "Recovery truck already nearby"
        for r in (6.0, 10.0, 16.0, 24.0):
            for j in range(16):
                a = g.pan + j * pi * 0.125
                x, z = g.x + sin(a) * r, g.z - cos(a) * r
                if nav.surface(x, z) < 0.16:
                    continue
                truck = Car(2, x, z, a)
                if not truck.fits(g, x, z, a):
                    continue
                if not e.spend(5):
                    return "Need 5 scrap"
                truck.name = "Recovery truck"
                truck.winch_truck = truck.winch = True
                g.vehicles.append(truck)
                g.audio.play("ignition", gain=0.65)
                return "Recovery truck parked   /   %.0f m" % r
        return "Find open ground"
    if i == 4:
        if g.tow_line:
            g.tow_line = None
            return "Cable released"
        if not c or not c.winch:
            return "Board a vehicle with a winch"
        if c.immersion > 0.15 or abs(c.speed) > 0.65:
            return "Stop on dry ground"
        wreck = nearby(lambda v: v.stalled or v.health <= 0, 60.0)
        if not wreck:
            return "Find a wreck within 60 m"
        g.tow_line = (c, wreck)
        e.sound("metalhit")
        return "Pulling " + wreck.name
    if i == 5:
        target = (
            c if c and c.stalled else nearby(lambda v: v.stalled or v.health <= 0, 11.0)
        )
        if not target:
            return "Find a wreck within 11 m"
        if target.immersion > 0.19 or g.tow_line:
            return "Tow onto dry ground first"
        if not e.spend(2):
            return "Need 2 scrap"
        restore(target)
        e.sound("ignition")
        return "Engine drained and repaired"
    if i == 6:
        target = nearby(lambda v: v.sunk or v.health <= 0, 6.0)
        if not target or abs(target.y - g.floor) > 4:
            return "Approach a wreck within 6 m"
        if g.tow_line:
            return "Release the cable first"
        target.salvaged = True
        target.health = 0.0
        g.kit["Scrap"] += 4
        e.sound("metalhit")
        return "Salvaged   /   +4 scrap"
