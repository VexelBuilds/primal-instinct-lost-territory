"""Regression for pack attacks interrupted by a smoke grenade."""

import random
import sys
from pathlib import Path
from unittest.mock import Mock

root = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(root / "crossfire"), str(root / "web/src")]
from sim import Encounter
from huntpack import Hunt, breed

# Use the real herd and attack routing with silent audio. The browser
# hunter and the classic hunter must never both score the same hit.
for n in (0, 2, 3, 4, 5):
    random.seed(42)
    g = Encounter(Mock())
    g.deploy("frontier")
    g.exp = Hunt()
    e = g.exp
    e.live = True
    e.g = g
    e.mode = "Expedition"
    e.field_init()
    e.serial = len(g.fauna)
    e.pet = None
    e.level = 1
    g.t = 35
    g.x, g.z, g.floor = 0, 0, 0
    a = breed(g, n, 1.65, 0)
    a.next_hit = 30
    g.grace = g.safety = 0
    # Hunters now telegraph a strike. Only defensive herd contact is immediate.
    for frame in range(150):
        g.t += 0.02
        a.tick(g, 0.02)
        if g.hp < 100:
            break
    print(a.breed, a.mode, g.hp)
    assert g.hp < 100
    if a.breed != "Pachycephalosaurus":
        assert frame > 0, "predator bypassed its wind-up"
    original_hp = g.hp
    g.in_smoke = True
    for _ in range(50):
        g.t += 0.02
        a.tick(g, 0.02)
    assert g.hp == original_hp
    assert not a.seen and a.mode != "attack"
