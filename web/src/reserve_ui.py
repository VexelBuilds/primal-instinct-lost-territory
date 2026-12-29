"""Lost Territory • expedition selector and field notebook."""

import island, districts2
from field import MODES, EXTRA, ITEMS, COSTS, BASE, TOOLS, VEHICLES, FAUNA_MENU
from combat import WEAPON
from ecosystem import LABEL

FG = (248, 246, 231)
GOLD = (255, 194, 83)
GLOW = (255, 218, 136)
GREEN = (133, 242, 182)
SUB = (170, 193, 186)
DARK = (10, 21, 21)
TILE = (26, 44, 43)
RED = (255, 107, 67)
PAGES = (
    "Supplies",
    "Arsenal",
    "Craft",
    "Safehouse",
    "Fauna",
    "Fleet",
    "Places",
    "World",
)
WORLD = (
    "Dawn",
    "Noon",
    "Sunset",
    "Midnight",
    "Live time",
    "Predator behavior",
    "Refill supplies",
    "Change weather",
)


class ReserveUI:
    cursor_index = -1
    cursor_page = None

    def special_event(self, game, e, pg):
        m = game.mode
        g = game.g
        if e.type == pg.MOUSEBUTTONDOWN and e.button == 1:
            a, b = game.position(e.pos)
            x, y = 1600 * a, 900 * b
            if m == "menu" and 665 <= y <= 726:
                if 719 <= x <= 969:
                    game.start("frontier")
                elif 993 <= x <= 1243:
                    game.switch("modes")
                elif 1267 <= x <= 1517:
                    game.start("sandbox")
                else:
                    return False
                return True
            if m in ("pack", "modes"):
                for u, v, w, h, op, val in self.page_buttons:
                    if u <= x <= u + w and v <= y <= v + h:
                        self.press(game, op, val)
                        break
                return True
        if e.type != pg.KEYDOWN:
            return False
        k = e.key
        if m in ("win", "lost") and k == pg.K_BACKSPACE:
            game.title()
            return True
        if m == "menu":
            if k == pg.K_3:
                game.start("frontier")
            elif k == pg.K_4:
                game.switch("modes")
            elif k == pg.K_5:
                game.start("sandbox")
            else:
                return False
            return True
        if m == "modes":
            if pg.K_1 <= k <= pg.K_8:
                game.start(tuple(MODES)[k - pg.K_1])
            elif k in (pg.K_ESCAPE, pg.K_BACKSPACE):
                game.switch("menu")
            return True
        if m == "pack":
            if k in (pg.K_i, pg.K_ESCAPE, pg.K_RETURN, pg.K_o, pg.K_k):
                game.switch("playing")
            elif k == pg.K_TAB:
                game.switch("inventory")
            elif k in (pg.K_LEFT, pg.K_RIGHT):
                self.page = PAGES[
                    (PAGES.index(self.page) + (1 if k == pg.K_RIGHT else -1))
                    % (8 if g.scenario == "sandbox" else 4)
                ]
                self.cursor_index = -1
            elif k in (pg.K_UP, pg.K_DOWN, pg.K_SPACE):
                if self.page != self.cursor_page:
                    # Generate the new page before accepting rapid keyboard input.
                    self.field_screen(g, "pack")
                    self.frame.ops.clear()
                cards = [
                    btn for btn in self.page_buttons if btn[4] not in ("page", "switch")
                ]
                if cards and self.page == self.cursor_page:
                    if k == pg.K_SPACE:
                        if self.cursor_index >= 0:
                            self.press(game, *cards[self.cursor_index][4:])
                    elif self.cursor_index < 0:
                        self.cursor_index = 0 if k == pg.K_DOWN else len(cards) - 1
                    else:
                        self.cursor_index = (
                            self.cursor_index + (1 if k == pg.K_DOWN else -1)
                        ) % len(cards)
            return True
        if m in ("playing", "inventory") and not g.result:
            if k in (pg.K_i, pg.K_k) or k == pg.K_o and g.scenario == "sandbox":
                self.page = {pg.K_k: "Safehouse", pg.K_i: "Supplies", pg.K_o: "Fauna"}[
                    k
                ]
                self.cursor_index = -1
                game.switch("pack")
                return True
            if k in (pg.K_6, pg.K_7, pg.K_8, pg.K_9, pg.K_0):
                if m == "inventory":
                    game.switch("playing")
                g.equip((k - pg.K_6) % 10 + 8)
                return True
        if m == "playing" and not g.result:
            if k == pg.K_h:
                if not g.interact_field("hide"):
                    g.note("Stand next to furniture to hide")
            elif k == pg.K_p:
                if not g.interact_field("push"):
                    g.search_vehicle()
            elif k in (pg.K_l, pg.K_u, pg.K_y):
                g.use_item({pg.K_l: "Lights", pg.K_y: "Flashbang", pg.K_u: "Decoy"}[k])
            else:
                return False
            return True
        return False

    def press(self, game, op, val):
        g = game.g
        if op == "switch":
            game.switch(val)
        elif op == "start":
            game.start(val)
        elif op == "page":
            self.page = val
            self.cursor_index = -1
        elif op == "equip":
            g.equip(val)
            if val <= 5 or val in g.unlocked:
                game.switch("playing")
        elif op == "gear":
            g.switch_tool(val)
        elif op == "craft":
            g.craft(val)
        elif op == "base":
            g.base_action(val)
            if g.watching != None:
                game.switch("playing")
        elif op == "use":
            if val in ("Decoy", "Flashbang", "Lights"):
                game.switch("playing")
            g.use_item(val)
        else:
            g.sandbox(op, val)
            if op != "World":
                game.switch("playing")

    def field_screen(self, g, mode):
        self.page_buttons = []

        def hit(x, y, w, h, op, val):
            self.page_buttons.append((x, y, w, h, op, val))

        self.box(0, 0, 1600, 900, (4, 12, 13, 135))
        self.box(98, 69, 1404, 762, (8, 22, 22, 247), 7)
        self.box(98, 69, 1404, 4, GOLD)
        sel = mode == "modes"
        self.txt(
            "LOST TERRITORY    /    " + ("EXPEDITIONS" if sel else "FIELD PACK"),
            148,
            118,
            18,
            GOLD,
            "b",
        )
        self.txt("CHOOSE A MODE" if sel else self.page.upper(), 144, 172, 53, FG, "d")
        self.key("ESC", 1357, 123, 67)
        self.txt("Back", 1434, 123, 18, FG, "b")
        hit(1346, 98, 146, 55, "switch", "menu" if sel else "playing")
        if sel:
            for i, (val, (label, note)) in enumerate(MODES.items()):
                x = 145 + i % 2 * 668
                y = 240 + i // 2 * 128
                self.box(x, y, 639, 111, TILE, 4)
                self.box(x, y, 4, 111, GOLD if i in (0, 6) else (84, 117, 105))
                self.key(str(i + 1), x + 24, y + 54, 45, 44, 22)
                self.txt(label, x + 92, y + 36, 29, FG, "b")
                self.txt(note, x + 92, y + 77, 20, SUB)
                hit(x, y, 639, 111, "start", val)
            self.txt(
                "Choose a card or press its number.     •     ESC    Main menu",
                145,
                784,
                19,
                GLOW,
                "b",
            )
            return
        s = g.scenario == "sandbox"
        self.txt(
            f"SCRAP   {g.kit['Scrap']}      /      PACK   {g.packsize}"
            + (f" of {g.capacity_pack}" if g.needs else "")
            + f"      /      BATTERY   {int(g.charge)}%",
            1450,
            180,
            18,
            GLOW,
            "b",
            "r",
        )
        for i, p in enumerate(PAGES if s else PAGES[:4]):
            w = 164 if s else 328
            x = 145 + i * w
            self.box(x, 222, w - 7, 54, GOLD if p == self.page else TILE, 4)
            self.txt(
                p.upper(),
                x + (w - 7) / 2,
                249,
                18,
                DARK if p == self.page else FG,
                "b",
                "c",
                False,
            )
            hit(x, 222, w - 7, 54, "page", p)
        page = self.page
        self.cursor_page = page
        entries = []

        def item(name, info, op, v=None, tone=GLOW):
            entries.append((name, info, op, name if v is None else v, tone))

        if page == "Supplies":
            tip = "Select an item to use it. Repair and refuel a stationary vehicle from inside or beside it."
            for name, desc in zip(
                ITEMS[1:],
                (
                    "Eat",
                    "Drink",
                    "Stop bleeding",
                    "Recharge lamp",
                    "Refuel vehicle",
                    "Fix vehicle",
                    "Y   Throw",
                    "U   Throw",
                ),
            ):
                item(
                    name,
                    f"{desc}     ×{g.kit[name]}",
                    "use",
                    tone=GLOW if g.kit[name] else SUB,
                )
            item("Lights", "L   Headlights / lamp", "use")
            item("Rest", "Sleep six hours", "use")
        elif page == "Arsenal":
            tip = "Select a weapon to equip it. Search stashes to unlock weapons and attachments."
            for k in range(1, 6):
                item(WEAPON[k], str(k) + "    Standard", "equip", k)
            for i, (k, (name, _, _, text)) in enumerate(list(EXTRA.items())[:5]):
                item(
                    name,
                    str((i + 6) % 10)
                    + "    "
                    + (text if k in g.unlocked else "Locked"),
                    "equip",
                    k,
                    GLOW if k in g.unlocked else SUB,
                )
            for p in TOOLS:
                on = p in g.fitted or p == "Machete" and p in g.gear
                item(
                    p,
                    "V   Cut"
                    if p == "Machete" and on
                    else "Fitted"
                    if on
                    else "Click to fit"
                    if p in g.gear
                    else "Locked",
                    "gear",
                    tone=GREEN if on else SUB,
                )
        elif page == "Craft":
            tip = "Craft with scrap from stashes and furniture. Place a shelter on foot and rest beside it."
            for p, n in COSTS.items():
                item(
                    p,
                    f"{n} scrap   /   "
                    + (
                        "12 slots"
                        if p == "Backpack"
                        else "Camp"
                        if p == "Shelter"
                        else "Craft one"
                    ),
                    "craft",
                )
        elif page == "Safehouse":
            b = g.room()
            installed = g.builds.get(b, set())
            tip = "Enter a building in an outer district, then claim it. Install a generator to power electric defenses."
            if b != None:
                tip = (
                    districts2.BUILDINGS[b].name
                    + "    /    "
                    + ("Claimed" if b in g.builds else "Unclaimed")
                    + f"    /    Power   {int(g.power.get(b, 0))}%    /    "
                    + ("Offline" if b in g.dark else "Online")
                )
            for p in ("Claim", "Lights", "Refuel", "Watch", "Store"):
                item(
                    p,
                    {
                        "Claim": "Set up base",
                        "Lights": "Switch power",
                        "Refuel": "Use fuel",
                        "Watch": "Security feed",
                        "Store": "Retrieve gear" if b in g.lockers else "Stow gear",
                    }[p],
                    "base",
                )
            for p, n in BASE.items():
                item(
                    p,
                    "Installed" if p in installed else f"{n} scrap",
                    "base",
                    tone=GREEN if p in installed else GLOW,
                )
        elif page == "Fauna":
            tip = "Release an animal ahead of you. The T. rex moves to your position. Marine wildlife needs water."
            for i, k in enumerate(FAUNA_MENU):
                item(
                    "Tyrannosaurus" if k == "rex" else LABEL.get(k,k),
                    "Release" if i else "Call nearby",
                    page,
                    i,
                )
        elif page == "Fleet":
            tip = "Summon a vehicle nearby. Choose a speedboat, jet ski or airboat to start on the water."
            for i, p in enumerate(VEHICLES):
                item(p, "Summon", page, i)
        elif page == "Places":
            tip = "Travel instantly to one of the ten outer regions. Leave your vehicle first."
            for i, (_, _, _, p) in enumerate(island.REGIONS):
                item(p, "Travel", page, i)
        else:
            tip = (
                "Current conditions    /    "
                + ("Passive" if g.explore else "Hunting")
                + "    /    "
                + {None: "Dynamic weather", 1.0: "Storm", 0.0: "Clear"}[
                    getattr(g, "weather_override", None)
                ]
                + (
                    "    /    Live clock"
                    if g.sky_lock == None
                    else f"    /    {int(g.sky_lock):02d}:00"
                )
            )
            for i, p in enumerate(WORLD):
                item(
                    p,
                    "Set time"
                    if i < 5
                    else "Toggle"
                    if i == 5
                    else "Restock"
                    if i == 6
                    else "Cycle",
                    page,
                    i,
                )
        if self.cursor_index >= 0 and self.cursor_index < len(entries):
            import js

            el = js.document.getElementById("notice")
            label = (
                page
                + " / "
                + entries[self.cursor_index][0]
                + " / "
                + entries[self.cursor_index][1]
            )
            if el.textContent != label:
                el.textContent = label
        self.txt(tip, 148, 317, 20, SUB)
        cols = 6 if len(entries) > 15 else 5 if len(entries) > 8 else 4
        w = 1312 / cols
        for i, (p, d, op, v, tone) in enumerate(entries):
            x = 145 + i % cols * w
            y = 359 + i // cols * 118
            self.box(x, y, w - 11, 103, TILE, 5)
            self.box(x + 1, y + 1, w - 13, 2, (53, 79, 74))
            if self.cursor_index == i:
                self.box(x, y, w - 11, 103, GOLD, 5, 2)
            self.txt(p, x + 18, y + 34, 17 if cols == 6 and len(p) > 13 else 22 if len(p) < 17 else 20, FG, "b")
            self.txt(d, x + 18, y + 73, 17, tone, "b")
            hit(x, y, w - 11, 103, op, v)
        self.txt(
            "Left / right    Page         Up / down    Select         Space    Use",
            147,
            714,
            15,
            SUB,
            "b",
        )
        self.line(145, 730, 1451, 730, (48, 72, 70))
        self.txt(
            g.alert
            if g.alert_until > g.t
            else "Click a card    /    Arrow keys change pages",
            147,
            775,
            21,
            GLOW,
            "b",
        )
        self.txt("TAB    Island map        I    Resume", 1448, 775, 18, SUB, "b", "r")

    def new_objective(self, g, obj, detail):
        s = g.scenario
        if s == "defend":
            return (
                "Hold Fort Sentinel",
                f"WAVE   {g.wave} / 5     •     FORT   {int(g.defense)}%",
            )
        if s == "extract":
            return (
                ("Reach West Airfield", "BOARD AT THE RUNWAY")
                if len(g.cache_open) >= 3
                else (
                    "Recover three caches",
                    f"CASES    {len(g.cache_open)} / 3     •     TAB   MAP",
                )
            )
        if s == "night":
            return "Survive until 06:00", "NIGHT HUNT     /     L   LAMP"
        if s == "sandbox" and g.destination == None:
            return "Sandbox", "O   SPAWN     •     I   PACK     •     TAB   MAP"
        if s in ("hard", "survival"):
            return (
                MODES[s][0] if g.destination == None else obj
            ), f"FOOD   {int(g.hunger)}%     •     WATER   {int(g.thirst)}%" + (
                "    •    BLEEDING" if g.bleed else ""
            )
        return obj, detail

    def field_display(self, g):
        if g.captured or g.evacuating or g.result:
            return
        h = int(g.clock * 60)
        desc = "STORM" if g.storm > 0.4 else "NIGHT" if g.night > 0.6 else "CLEAR"
        if g.watching != None:
            desc = "CAMERA   /   E   EXIT"
        elif g.hide != None:
            desc = "HIDDEN"
        elif g.place_near != None:
            desc = districts2.BUILDINGS[g.place_near].name.upper()
        elif g.lamp:
            desc = "LIGHT   " + str(round(g.charge)) + "%"
        self.txt(
            f"{h // 60:02d}:{h % 60:02d}     /     {desc}     •     I   PACK",
            800,
            34,
            16,
            FG,
            "b",
            "c",
        )
        if g.ride:
            v = g.ride
            desc = f"FUEL   {int(100 * v.fuel / v.fuel_capacity)}%" + (
                "    /    TYRE DAMAGE" if getattr(v, "tyre", False) else ""
            )
            if v.model == 8:
                desc += f"    /    X   UP    Z   DOWN     {int(v.altitude)} M"
            self.txt(desc, 46, 179, 17, GLOW, "b")
        if (
            g.near_action
            and not g.swimming
            and g.alert_until > g.t
            and g.alert not in ("Spotted", "It heard you")
        ):
            self.txt(g.alert, 800, 747, 21, GLOW, "b", "c")

    def map_label(self, j, x, y, name, col):
        dx, dy = (
            (0, 20),
            (8, -18),
            (0, -22),
            (0, -22),
            (0, -22),
            (-22, 22),
            (20, 22),
            (0, -22),
            (0, 19),
            (0, 20),
            (0, 20),
            (0, 20),
            (-14, 20),
            (0, 20),
            (0, -21),
            (0, -20),
            (0, -20),
            (0, -20),
        )[j]
        self.txt(name, x + dx, y + dy, 15, col, "b", "c")
