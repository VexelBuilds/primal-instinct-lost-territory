"""Four-player local team session. State is merged on the simulation thread."""

import json
from math import isfinite
from chronicle import serial


def vec(v, n):
    return (
        isinstance(v, list)
        and len(v) == n
        and all(type(x) in (int, float) and isfinite(x) and abs(x) < 10000 for x in v)
    )


def sync(e, peers):
    if not e or e.mode != "Multiplayer":
        return ""
    g = e.g
    e.peers = []
    if not hasattr(e, "team_shots"):
        e.team_shots = {}
    for other in peers[:3]:
        if not isinstance(other, dict) or not vec(other.get("pos"), 4):
            continue
        pos = other["pos"]
        e.peers.append(pos)
        e.shared.update(
            i for i in other.get("flags", []) if type(i) == int and i in range(3)
        )
        shot = other.get("shot")
        key = other.get("player")
        if vec(shot, 3) and isinstance(key, str) and e.team_shots.get(key) != shot[2]:
            e.team_shots[key] = shot[2]
            g.sound_at("automatic", pos[0], pos[2], 0.41)
            e.tracers.append(
                (pos[0], pos[1] + 1.3, pos[2], shot[0], pos[1] + 1, shot[1], g.t)
            )
            for a in g.local_herd:
                if a.hp and a.dist(*shot[:2]) < 1.8 and not getattr(a, "bonded", False):
                    a.hurt(g, 30)
        # Round-trip coordinates, never local collision IDs, identify constructions.
        for row in other.get("built", [])[:64]:
            if not vec(row, 4) or type(row[0]) != int or row[0] not in range(25):
                continue
            i, x, z, h = row
            if abs(x) > 2200 or abs(z) > 2200 or h < 0 or h > 150:
                continue
            b = next((b for b in e.bases if b[:3] == row[:3]), None)
            if not b and len(e.bases) < 64:
                b = e.deploy_part(i, x, z, h)
            if b:
                b[3] = min(h, b[3])
                if not b[3]:
                    g.gone = g.gone.union((b[4],))
        # Region keys are deterministic. The lowest numbered connected
        # player in the same sector steers the shared animals.
        for record in other.get("wild", [])[:21]:
            if (
                not isinstance(record, list)
                or len(record) != 2
                or not isinstance(record[0], str)
                or not vec(record[1], 5)
            ):
                continue
            a = e.wild_actors.get(record[0])
            if not a or not a.hp:
                continue
            x, y, z, angle, hp = record[1]
            if 0 <= hp < a.hp:
                a.hurt(g, a.hp - hp)
            if other.get("lead") and a.dist(x, z) < 62:
                a.x, a.y, a.z, a.yaw = x, y, z, angle
        for index, h in enumerate(other.get("guards", [])[:16]):
            if index < len(e.folk) and type(h) in (float, int) and 0 <= h <= 100:
                e.folk[index][3] = min(h, e.folk[index][3])
    e.set_beacon()
    return json.dumps(
        dict(
            pos=[g.x, g.floor, g.z, g.facing],
            flags=sorted(e.shared),
            shot=e.shot_packet,
            built=[b[:4] for b in e.bases],
            guards=[m[3] for m in e.folk[:16]],
            wild=[[k, [a.x, a.y, a.z, a.yaw, a.hp]] for k, a in e.wild_actors.items()],
        ),
        default=serial,
    )
