"""Four selectable tiers. Zero remains an internal state for peaceful expeditions."""

DEFAULTS = {
    "peaceful": False,
    "permadeath": False,
    "ammo": False,
    "friendly": False,
    "hardcore": False,
    "animals": 100,
    "supplies": 100,
}


def sanitize(data):
    data = data if isinstance(data, dict) else {}
    result = DEFAULTS.copy()
    for k, default in DEFAULTS.items():
        value = data.get(k)
        if isinstance(default, bool):
            if type(value) is bool:
                result[k] = value
        elif type(value) is int and 50 <= value <= 150:
            result[k] = value
    return result


def migrate(data):
    # The previous difficulty IDs meant Explorer, Survivor, Hunter, Nightmare,
    # Extinction. Keep the historical no-checkpoint condition in old saves.
    if "tuning" not in data:
        old = data["level"]
        data["level"] = (0, 2, 3, 4, 4)[old]
        data["tuning"] = dict(peaceful=old == 0, permadeath=old == 4)
    data["tuning"] = sanitize(data["tuning"])
    return data


def scale(g, level):
    """Share launch difficulty with the original scenarios that have no field desk."""
    g.difficulty = level
    # Keep the four menu/save IDs. Active ranks use the old Medium through
    # Nightmare curves plus one further step, while Peaceful stays at zero.
    g.challenge_rank = level + 1 if level else 0
    shift = g.challenge_rank - 2 if level else 0
    g.dino_damage = g.vehicle_damage = (1 / 0.65) ** shift
    g.supply_factor = (2 / 3) ** shift
    g.consumption = (1 / 0.7) ** shift


def apply(e, level, options=None):
    g = e.g
    e.tuning = sanitize(options if options is not None else getattr(e, "tuning", None))
    o = e.tuning
    if e.mode == "Ironman":
        level = max(1, level)
        o.update(peaceful=False, permadeath=True, ammo=False)
    level = max(0, min(4, level))
    o["peaceful"] = not level
    e.level = level
    e.permadeath = o["permadeath"]
    scale(g, level)
    e.threat = 2 ** (g.challenge_rank - 1) if level else 0
    g.wild_count = o["animals"] / 100
    g.supply_factor *= o["supplies"] / 100
    if o["hardcore"]:
        g.consumption *= 1.55
    g.free_ammo = o["ammo"]
    g.friendly_fire = o["friendly"]
    if e.live:
        g.explore = not level or e.mode in ("Predator", "Predator Evolution")
        g.road_hunt = not g.explore
        if o["hardcore"] and not e.mode.startswith("Predator"):
            g.needs = True
