"""Check the evidence from a full Medium or legacy Survivor playthrough, offline.

Pass one or more inputs.jsonl filenames. This reader never opens the game.
The checks establish consistency of the captured samples, not authenticity.
"""

import json
import sys
from itertools import groupby, pairwise
from pathlib import Path

ROUTES = {
    "Lone survivor": {11},
    "The rescue": {3, 5},
    "Whistleblower": {8},
    "Second dawn": set(),
    "Containment": {3, 5, 7, 8, 11},
}
ACTIONS = {"telemetry", "down", "release", "mouse", "press", "choose", "click"}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check(rows):
    require(all(action in ACTIONS for _, action, _ in rows), "unknown input")
    require(all(a[0] <= b[0] for a, b in pairwise(rows)), "wall clock reversed")
    picks = [v for _, action, v in rows if action == "choose"]
    samples = [(w, v) for w, action, v in rows if action == "telemetry"]
    require(len(samples) >= 2, "missing samples")
    states = [v for _, v in samples]
    first, last = states[0], states[-1]
    mode = first["run"]
    require(mode in ("100 Days", "Genesis"), "unexpected mode")
    require(picks.count(mode) == 1, "expected one fresh launch")
    require(not set(picks) & {"Atlas", "Resume", "Checkpoint"}, "travel or reload")
    start = first["level"]
    require(first["t"] < 5 and start in (1, 2), "missing normal start")
    require(last["result"] == "win" and last["mode"] == "win", "missing victory")
    require(all(q["run"] == mode for q in states), "mode changed")
    require(all(q["gl"] == "GL_NO_ERROR" for q in states), "WebGL error")
    require(all(q["mode"] in {"playing", "win"} for q in states), "unexpected state")
    gaps = [b["t"] - a["t"] for a, b in pairwise(states)]
    require(min(gaps) >= 0 and max(gaps) < 5, "clock reversal or sample gap >= 5 s")
    elapsed = (samples[-1][0] - samples[0][0]) / 1000
    require(elapsed + 1 >= last["t"] - first["t"], "clock ahead of elapsed time")
    if mode == "100 Days":
        days = [k for k, _ in groupby(min(100, 1 + int(q["t"] // 45)) for q in states)]
        require(days == list(range(1, 101)), "days out of sequence")
        require(last["t"] >= 4500, "incomplete final day")
        for q in states:
            # The telemetry rounds to hundredths. A transition may fall on
            # either side of a sample that rounds exactly to the boundary.
            expected = {min(4, start + int((q["t"] + d) // 450)) for d in (-0.01, 0.01)}
            require(q["level"] in expected, "unexpected difficulty")
            require(q["pack"] <= q["limit"], "pack over capacity")
        result = "100 Days"
    else:
        chapters = [k for k, _ in groupby(q["i"] for q in states)]
        require(chapters == list(range(1, 13)), "chapters out of sequence")
        require(all(q["level"] == start for q in states), "difficulty changed")
        result = last["ending"]
        require(result in ROUTES, "unknown ending")
        choices = last["choices"]
        require(set(choices) == {str(i) for i in range(11)}, "missing choices")
        for chapter in (3, 5, 7, 8, 11):
            expected = "1" if chapter in ROUTES[result] else "0"
            require(choices[str(chapter - 1)] == expected, "unexpected route choice")
        require(
            last["alt"] >= 15 and abs(last["x"] - 870) < 62 and last["z"] < -138, "gate"
        )
    return {
        "result": result,
        "game_seconds": last["t"],
        "elapsed_seconds": round(elapsed, 2),
        "samples": len(samples),
        "max_gap_seconds": round(max(gaps), 2),
        "inputs": len(rows) - len(samples),
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("Pass one or more inputs.jsonl files.")
    for name in sys.argv[1:]:
        with Path(name).open(encoding="utf8") as stream:
            print(json.dumps(check(list(map(json.loads, stream)))))
