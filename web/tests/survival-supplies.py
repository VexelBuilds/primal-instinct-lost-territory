"""Offline boundary checks for camp services and partially collected supplies."""

import sys
from pathlib import Path
from types import ModuleType
from unittest.mock import Mock, patch

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / "crossfire"), str(root / "web/src")]
import navigation as nav
from sim import Encounter

# These tests use no storage or browser APIs. Only stub Pyodide's imports.
ffi = ModuleType("pyodide.ffi")
ffi.JsException = RuntimeError
with patch.dict(sys.modules, {"js": ModuleType("js"), "pyodide.ffi": ffi}):
    from genesis import Run
    from huntpack import MODS, breed, mkcar


def player():
    g = Encounter(Mock())
    g.deploy("frontier")
    g.needs = True
    g.capacity_pack = 100
    g.exp = e = Run(g, "", 1)
    e.mode = "100 Days"
    e.live = True
    return g, e


def test_locker():
    g, e = player()
    g.ride = c = mkcar(g, 3, g.x, g.z)
    g.floor = nav.surface(g.x, g.z)
    e.bases.append([7, g.x, g.z, 150, 300000, -30])
    supplies = dict(g.kit)
    c.airborne = True
    g.floor += 31
    e.support()
    assert g.kit == supplies, "locker reached a high flying vehicle"
    g.floor -= 31
    e.support()
    assert g.kit == supplies, "locker reached a hovering vehicle"
    c.airborne = False
    e.support()
    for name in ("Food", "Water", "Scrap"):
        assert g.kit[name] == supplies[name] + 1
    e.support()
    assert g.kit["Food"] == supplies["Food"] + 1, "refilled before cooldown"


def test_capacity():
    g, e = player()
    g.capacity_pack = g.packsize + 1
    before = g.kit.copy()
    row = [g.x + 1.6, g.z, 0]
    e.cache.append(row)
    e.register_crate(row)  # Match the registration performed by genesis.launch.
    assert e.interact() and g.packsize == g.capacity_pack
    assert e.cache and g.kit["Water"] == before["Water"] + 1
    assert e.interact() and g.packsize == g.capacity_pack and e.cache
    g.capacity_pack += 20
    assert e.interact() and not e.cache and not e.leftovers
    assert id(row) not in e.cache_solids
    assert g.kit - before == {"Food": 2, "Water": 2, "Repair kit": 1, "Scrap": 8}
    assert not e.interact()


def test_service():
    g, e = player()
    g.ride = c = mkcar(g, 3, g.x, g.z)
    assert c.fuel_capacity == 100
    g.kit["Scrap"] = 6
    e.mod(MODS.index("Fuel tank"))
    assert c.fuel == c.fuel_capacity == 185
    e.recruit(3)
    c.fuel = 151
    e.support()
    assert 151 < c.fuel < 152
    assert g.vehicle_service("fuel") and c.fuel == 185
    assert not g.vehicle_service("fuel")
    c.fuel = 3
    e.kit(7)
    assert c.fuel == 185
    e.support()
    assert c.fuel == 185


def flight():
    g, e = player()
    g.t = 10
    g.grace = 0
    g.ride = c = mkcar(g, 3, g.x, g.z)
    c.airborne = True
    c.altitude = 45
    g.floor = c.y = nav.surface(g.x, g.z) + c.altitude
    g.local_herd = []
    return g, e, c


def test_ground():
    g, e, c = flight()
    e.fires = [(g.x, g.z, 20)]
    e.event = (4, g.x, g.z, 20)
    e.support()
    assert not e.people and c.health == 100, "ground effects reached a high aircraft"
    c.y = g.floor = nav.surface(g.x, g.z)
    c.airborne = False
    c.altitude = 0
    e.support()
    assert e.people and c.health < 100, "ground effects failed after landing"


def test_blast():
    g, e, c = flight()
    e.blast(g.x, g.z, 11)
    assert c.health == 100
    e.blast(g.x, g.z, 11, g.floor)
    assert c.health < 100


def test_rotor():
    g, e, c = flight()
    g.car_damage(250)
    assert c.health == 0 and g.ride is c, "fatal hit restored hull or ejected pilot"
    g.lift_control = 1
    g.lift(c, 0.1)
    assert c.altitude < 45, "failed engine still produced lift"
    g.kit["Scrap"] = 1
    e.kit(7)
    assert c.health == 100 and not c.crumple
    g.lift(c, 0.1)
    assert c.climb_rate > 0, "repair failed to restore lift"


def test_target():
    g, e, _ = flight()
    below = breed(g, 0, g.x, g.z)
    above = breed(g, 8, g.x + 7, g.z)
    above.y = g.floor + 3
    g.local_herd = [below, above]
    e.fires = [(above.x, above.z, 20)]
    e.support()
    assert below.hp == below.full, "roof gun shot 45 m down through its floor"
    assert above.hp == above.full - 33, "expected only the roof gun to hit"


def test_beacon():
    g, e = player()
    g.t = 26
    g.local_herd = []
    g.floor = nav.surface(g.x, g.z)
    e.bases = [[10, g.x + 2, g.z, 150, 300000, 0]]
    n = len(e.cache)
    e.support()
    assert len(e.cache) == n, "unpowered beacon"
    e.bases.append([2, g.x - 2, g.z, 150, 300001, 0])
    e.support()
    assert len(e.cache) == n + 1, "powered beacon did not call a supply drop"
    e.support()
    assert len(e.cache) == n + 1, "duplicate drop during cooldown"


def test_attack():
    for hz in (30, 60):
        g, e, c = flight()
        a = breed(g, 8, g.x, g.z - 27)
        a.y = g.floor + 9
        dt = 1 / hz
        hit = None
        for _ in range(7 * hz):
            g.t += dt
            assert e.pursue(a, dt)
            assert a.dist(g.x, g.z) >= 4, "predator entered the cabin"
            if c.health < 100 and hit is None:
                hit = g.t
            if hit is not None and g.t > hit + 1:
                assert a.dist(g.x, g.z) > 10, "predator stuck on the rotor"
                break
        assert hit is not None, "no strike"
        a.hp = 1
        g.t += dt
        assert e.pursue(a, dt) and a.y > g.floor, "injured flier fell to ground"


if __name__ == "__main__":
    test_locker()
    test_capacity()
    test_service()
    test_beacon()
    test_ground()
    test_target()
    test_blast()
    test_rotor()
    test_attack()
    print(
        "Camp altitude, landing, cooldown, pack capacity, partial pickup, tank upgrades, beacons, altitude and flight contacts passed."
    )
