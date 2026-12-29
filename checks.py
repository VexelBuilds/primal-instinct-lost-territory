"""Offline integration checks. Run from the project root with the game Python dependencies installed."""

from pathlib import Path
import sys, tempfile, os
from math import hypot, pi

root = Path(__file__).resolve().parent / "crossfire"
sys.path.insert(0, str(root))
from sim import Encounter
from field import EXTRA, BASE, SPECIES
import mission, districts2 as world, navigation as nav


class Silent:
    def play(self, k, *args, **kw):
        if not (root / "audio" / (k + ".ogg")).exists() and not list(
            (root / "audio").glob(k + "*.ogg")
        ):
            print("unknown sound", k)

    def __getattr__(self, k):
        return lambda *a, **kw: None


def game(mode="sandbox", data=None):
    g = Encounter(Silent())
    g.deploy(mode, data)
    return g


def step(g, seconds, *args):
    for _ in range(round(seconds * 60)):
        g.tick(1 / 60, *args)


def place(g, x, z, h=None):
    g.x = x
    g.z = z
    g.floor = nav.surface(x, z) if h is None else h
    g.vx = g.vz = g.vertical = 0


def check():
    g = game()
    print(
        "populated",
        len(g.crates),
        len(g.fauna),
        len(g.vehicles),
        len(g.nests),
        len(world.BUILDINGS),
        len(world.TAGS),
    )
    assert set(a.kind for a in g.fauna) == set(SPECIES[1:])
    assert set(v.model for v in g.vehicles) == set(range(9))
    assert set(v.rig for v in g.vehicles) == set(range(11))
    assert len(g.fauna) == 238
    g.scavenge(50, 0)
    for b in world.BUILDINGS:
        place(g, b.x, b.z + b.d + 1.4, b.y)
        assert g.context()[:2] == ("door", b.door), (b.id, g.context())
        assert g.interact_field()
        assert b.door in g.gone
        assert not nav.blocked(g.x, b.y + 0.5, g.z, b.x, b.y + 0.5, b.z, gone=g.gone), (
            b.id
        )
        place(g, *b.loot, b.y)
        assert g.near_crate() == b.id, (b.id, g.context())
        g.interact_field()
        assert b.id in g.cache_open
        assert g.room() == b.id
    print("50 doors, interiors, caches OK")
    for k in range(1, 6):
        g.equip(k)
        step(g, 0.61)
        assert g.weapon == k
    for k in EXTRA:
        g.equip(k)
        step(g, 0.61)
        assert g.variants.get(g.weapon) == k
        n = g.rounds[g.weapon]
        g.fire((g.x, g.floor + 1.55, g.z), (0.0, 0.1, -1.0))
        assert n - 1 == g.rounds[g.weapon], k
        step(g, 1.4)
    print("All guns OK")
    g = game()
    for i in range(10):
        g.travel(i)
        step(g, 1.1)
        assert i + 8 in g.visited
    print("All territories")
    for k in range(11):
        g = game()
        g.travel(6)
        assert g.spawn_vehicle(k), k
        if g.ride is None:
            assert g.enterable() is g.vehicles[-1], (k, "out of boarding range")
            assert g.transport()
        v = g.ride
        assert v.rig == k and v.model == (7 if k in (9, 10) else k)
        if k == 8:
            g.lift_control = 1
            step(g, 2)
        step(g, 1.7, 0.03, 1, False, False)
        assert v.fuel < 100 and g.ride is v, (k, v.fuel)
        if k == 8:
            assert v.altitude > 3
            assert not g.vehicle_service("repair")
            v.altitude = 0
            v.y = nav.surface(v.x, v.z)
        v.health = 38
        v.tyre = True
        v.speed = 0
        assert g.vehicle_service("repair") and v.health == 100 and not v.tyre, (
            k,
            v.altitude,
            v.roll,
        )
        v.fuel = 52
        assert g.vehicle_service("fuel") and v.fuel > 52
    print("All vehicles OK")
    for rate in (30, 60, 120):
        for swerve in (True, False):
            g = game("ramrun")
            for j in range(3 * rate):
                g.tick(1 / rate, float(swerve and 1.12 < j / rate < 1.59), 0)
            if swerve:
                assert g.glances and not g.flips and g.ride and not g.overturn, rate
            else:
                assert g.flips and not g.glances, rate
    g = game("roam")
    assert g.transport()
    measured = 0
    for j in range(150):
        x, z = g.x, g.z
        g.tick(1 / 60, 0.55 if j > 100 else 0, 1)
        measured += hypot(g.x - x, g.z - z)
    assert abs(g.driven - measured) < 0.001
    print("Direct versus glancing rams and distance with wheel slip OK")
    g = game()
    for i in range(1, len(SPECIES)):
        g.sandbox("Fauna", i)
        step(g, 0.3)
    print("Sandbox OK")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["APEX_SAVE"] = tmp + "/test.json"
        g = game("campaign")
        g.stage = 1
        g.explore = True
        g.kit["Scrap"] = 500
        g.unlocked.update(EXTRA)
        place(g, 275, -5)
        g.base_action("Claim")
        for key in BASE:
            g.base_action(key)
        assert g.builds[0] == set(BASE)
        g.base_action("Watch")
        assert g.watching == 0
        g.interact_field()
        assert g.watching is None
        g.equip(10)
        step(g, 0.9)
        g.base_action("Store")
        assert 10 not in g.unlocked
        g.save()
        saved = mission.checkpoint()
        assert saved
        g = game("campaign", saved)
        place(g, 275, -5)
        assert g.builds[0] == set(BASE)
        g.base_action("Store")
        assert 10 in g.unlocked
        assert len(g.obstacles) == 2
    print("Checkpoint, defenses and locker OK")
    with tempfile.TemporaryDirectory() as tmp:
        os.environ["APEX_SAVE"] = tmp + "/locker.json"
        g = game("campaign")
        g.stage = 1
        place(g, 275, -5)
        g.base_action("Claim")
        g.base_action("Gun locker")
        for i in range(7):
            g.scavenge(i, 0)
        g.base_action("Store")
        assert not g.unlocked, "Unequipped special guns must go in the locker too"
        for i in range(7, 16):
            g.scavenge(i, 0)
        g.base_action("Store")
        assert g.stock[3] == 598
        g.save()
        saved = mission.checkpoint()
        assert saved, "Combined locker reserves must load"
        g = game("campaign", saved)
        g.scavenge(16, 0)
        assert g.stock[3] == 598, "Picking up a crate discarded reserve ammunition"
    g = game()
    g.switch_tool("Magazine")
    g.reload()
    step(g, 2)
    assert g.rounds[1] == 18
    total = g.stock[1] + g.rounds[1]
    g.equip(8)
    g.switch_tool("Magazine")
    g.equip(1)
    assert g.rounds[1] == g.capacity(1) == 12 and g.stock[1] + g.rounds[1] == total
    print("Stored weapons, combined reserves and magazine swap OK")
    g = game()
    # Neither the interaction prompt nor the dedicated hide/push keys should
    # access the armory wardrobe from outside.
    for x, z in ((266.54, -2.5), (269.5, -0.48)):
        place(g, x, z)
        assert g.context() is None
        for action in ("use", "hide", "push"):
            assert not g.interact_field(action)
    assert not g.searched_furniture and not g.obstacles and g.hide is None
    g.damage(10003, 350, 1, 0)
    assert g.context()[:2] == ("search", 10030)
    assert g.interact_field() and 10030 in g.searched_furniture
    place(g, 269.5, -2.5)
    assert g.interact_field("hide")
    step(g, 1)
    assert g.wild_hidden and g.hide is not None
    g.interact_field()
    assert not g.wild_hidden
    place(g, 266.2, -7.0)
    assert g.interact_field()
    step(g, 0.82)
    assert g.x > 267.0 and 10006 in g.gone
    print("Hide, vault OK")
    g = game()
    for i in range(6):
        g.contacts_for(275, 4.9, 4.0, pi, "rex", 6)
        g.t += 0.73
    assert 10000 in g.ruined, g.ruined
    for k in [10002, 10003, 10005]:
        g.damage(k, 350, 1, 0)
    assert 10001 in g.ruined
    for m in ["tree", "pole", "fence", "bridge", "wood", "glass", "metal", "furniture"]:
        i, p = next((i, p) for i, p in world.TAGS.items() if p.material == m)
        g.damage(i, 450, 0, 1)
        assert i in g.gone
    print("Rex breach and material failure OK")
    g = game("night")
    g.t = 143.99
    step(g, 0.1)
    assert g.result == "win"
    g = game("extract")
    for i in range(3):
        g.scavenge(i, 0)
    g.travel(6)
    step(g, 0.1)
    assert g.result == "win"
    g = game("defend")
    for k in range(6):
        g.t = g.next_wave + 0.01
        step(g, 0.1)
        for a in g.wave_pack:
            a.hp = 0
    assert g.result == "win"
    print("Night, extraction, defense goals OK")
    for mode in (
        "frontier",
        "defend",
        "hard",
        "survival",
        "extract",
        "night",
        "roam",
        "island",
        "campaign",
        "jungle",
        "packrun",
        "ramrun",
    ):
        g = game(mode)
        step(g, 40.0, 0.0, 0.0, False, False)
        print(
            mode,
            "40s idle or until defeat",
            round(g.t, 1),
            g.hp,
            g.state,
            len(g.ruined),
        )
    print("Integration checks passed")


if __name__ == "__main__":
    check()
