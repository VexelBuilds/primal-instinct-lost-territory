"""UI composited in screen space after the lit scene, scaled to the window."""

import math, canvaspg as pg
import structures, island, marine
from sim import *
from mission import STOPS
import numpy as np

W, H = 1600, 900
FG = (248, 246, 231)
GOLD = (255, 194, 83)
GLOW = (255, 218, 136)
GREEN = (133, 242, 182)
RED = (255, 107, 67)
DARK = (13, 19, 19)
SILVER = (204, 211, 205)


def radar_threat(a):
    # Gallimimus shares the raptor rig but flees the player.
    return a.hp > 0 and a.kind in ("raptor", "carno", "dilo", "mosa") and getattr(a, "breed", None) != "Gallimimus"


def tri(x, z, r, a):
    return [
        (round(x + r * math.sin(p)), round(z - r * math.cos(p)))
        for p in (a, a + 2.39, a - 2.39)
    ]


def scratch(dst, x, y, w, h, col):
    for j in range(3):
        x0 = x + w * (0.19 * j - 0.014 * (j**2))
        y0 = y + h * 0.063 * abs(j - 1)
        pg.draw.polygon(
            dst,
            col,
            [
                (x0, y0 + h * 0.99),
                (x0 + 0.26 * w, y0 + h * 0.48),
                (x0 + 0.42 * w, y0 + 0.142 * h),
                (x0 + 0.635 * w, y0),
                (x0 + 0.373 * w, y0 + 0.445 * h),
            ],
        )


def timecode(v):
    n = int(max(0, v))
    return "%02d:%02d" % (n // 60, n % 60)


from reserve_ui import ReserveUI

SITES = island.SITES + island.REGIONS


class Interface(ReserveUI):
    def __init__(self, ctx):
        self.page = "Supplies"
        self.page_buttons = []
        pg.init()
        self.frame = pg.Surface()
        self.atlas = pg.Surface("map")
        # Blank slot 7 on the WebGL composite. HUD is drawn last in CSS.
        self.tex = ctx.texture((1, 1), 4, bytes(4))
        self.last_title = None
        self.opening = 0.0
        self.guide_until = 0.0
        self.first_run = False
        self.mute = False
        self.hover = False
        self.fullscreen = False
        self.keyhint = 0.0
        self.showmap = True
        self.resume = None
        self.focus = True
        self.err = ""
        self.make_map()

    def txt(self, t, x, y, size=22, col=FG, style="r", align="l", shadow=True):
        self.frame.text(t, x, y, size, col, style, align, shadow)
        return pg.width(t, size, style)

    def box(self, x, y, w, h, col, r=0, b=0):
        if w >= 1:
            pg.draw.rect(
                self.frame,
                col,
                (int(x), int(y), round(w), round(h)),
                b,
                border_radius=r,
            )

    def line(self, x, y, u, v, c, w=1):
        pg.draw.line(self.frame, c, (int(x), int(y)), (int(u), int(v)), w)

    def diamond(self, x, y, r, col, fill=False):
        pts = [(x - r, y), (x, y - r), (x + r, y), (x, y + r)]
        pg.draw.polygon(self.frame, (12, 18, 17, 207), pts, 0 if fill else 5)
        pg.draw.polygon(self.frame, col, pts, 0 if fill else 2)

    def key(self, k, x, y, w=42, h=31, sz=17, col=GLOW):
        self.box(x, y - h / 2, w, h, (9, 16, 17, 190), 4)
        self.box(x, y - h / 2, w, h, col, 4, 1)
        self.txt(k, x + w / 2, y, sz, col, "b", "c", False)

    def menus(self, g, mode):
        t = g.t
        x = 97
        title = mode == "menu"
        pause = mode == "pause"
        win = mode == "win"
        accent = GREEN if win else (RED if mode == "lost" else GOLD)
        # The loading screen and main menu share a single vector wordmark.
        if not title:
            scratch(self.frame, x, 97, 49, 44, accent)
            self.txt("L O S T   T E R R I T O R Y", x + 66, 119, 18, accent, "b")
            self.txt(
                {
                    "lost": "OVERRUN",
                    "win": "SURVIVED"
                    if g.scenario in ("night", "defend")
                    or getattr(getattr(g, "exp", None), "mode", "") == "100 Days"
                    else "EXTRACTED",
                    "pause": "PAUSED",
                }[mode],
                x - 5,
                263,
                135,
                FG,
                "d",
            )
            if pause:
                self.txt("Primal Instinct", x, 382, 33, accent, "n")
            else:
                self.txt(
                    timecode(t)
                    + "    /    "
                    + str(g.evades)
                    + " evaded    /    "
                    + str(g.lured)
                    + " distracted",
                    x,
                    385,
                    22,
                    accent,
                    "b",
                )
        text1 = "Raid the outposts. Survive the island."
        text2 = "For the Genesis story, open Extinction with F3."
        if pause and g.story:
            text1 = STOPS[g.stage][3] + "   /   " + STOPS[g.stage][2]
            text2 = (
                "L   Load last checkpoint"
                if self.resume or g.save_ok
                else "Progress saves at every completed objective."
            )
        if pause and not g.story:
            text1 = "Power both breakers and escape on the lift."
            text2 = "Move sideways as the jaws close."
        if pause and g.wilds:
            text1 = f"Outposts visited    {len(g.visited)} / 18      •      {round(g.driven)} m driven"
            text2 = "Select an outpost on the map to set a waypoint."
        if pause and g.explore:
            text1 = "Free roam   /   The predator is on patrol."
            text2 = "Drive the island roads and explore all eighteen districts."
        if pause and getattr(getattr(g, "exp", None), "live", False):
            text1, text2 = g.exp.objective()
        if win:
            text1 = (
                "Samples recovered. You made the last flight out."
                if g.story
                else "Lift online. You made it out of the quarry."
            )
            text2 = "Try a faster escape on the next run."
        if win and g.scenario in ("night", "defend", "extract"):
            text1 = {
                "night": "You made it to sunrise.",
                "defend": "Fort Sentinel held through five waves.",
                "extract": "You evacuated with three supply cases.",
            }[g.scenario]
            text2 = "Backspace   Main menu"
        if mode == "lost":
            text1 = "Your expedition ended on the island."
            text2 = (
                "Enter to retry from the last checkpoint"
                if g.story and g.save_ok
                else "Use a smoke grenade to lose the pack."
            )
        if win and g.wilds:
            text1 = "Expedition complete."
            if getattr(getattr(g,'exp',None),'live',False):
                text1=g.exp.ending or (g.exp.mode+' complete')
                text2="F3   Field desk      /      Backspace   Menu"
        self.txt(text1, x, 432 if title or pause else 487, 25, FG, "r")
        self.txt(text2, x, 466 if title or pause else 522, 23, SILVER, "r")
        self.box(x, 588, 323, 65, GLOW if self.hover else accent, 3)
        self.box(x + 17, 605, 81, 31, DARK, 3, 2)
        self.txt("ENTER", x + 57, 621, 17, DARK, "b", "c", False)
        self.txt(
            "RESUME" if pause else "ISLAND RUN" if title else "TRY AGAIN",
            x + 119,
            620,
            22,
            DARK,
            "b",
            "l",
            False,
        )
        pg.draw.lines(
            self.frame, DARK, False, [(x + 289, 612), (x + 298, 620), (x + 289, 628)], 3
        )
        if title:
            for xx, key, tx in (
                (445, "C", "CAMPAIGN"),
                (719, "X", "FREE ROAM"),
                (993, "J", "AMBUSH"),
                *(([(1267, "L", "CONTINUE")]) if self.resume else []),
            ):
                self.box(xx, 588, 250, 65, (10, 20, 22, 185), 3)
                self.box(xx, 588, 250, 65, (238, 240, 219, 155), 3, 1)
                self.key(key, xx + 22, 621, 37, 32, 17, FG)
                self.txt(tx, xx + 78, 620, 21, FG, "b")
            for left, w, k, name in (
                (97, 323, "1", "T. REX CHARGE"),
                (445, 250, "2", "RAPTOR LEAP"),
                (719, 250, "3", "FORT SENTINEL"),
                (993, 250, "4", "MORE MODES"),
                (1267, 250, "5", "SANDBOX"),
            ):
                self.box(
                    left,
                    670,
                    w,
                    51,
                    (89, 63, 24, 245) if k == "3" else (8, 17, 19, 214),
                    3,
                )
                self.box(left, 670, w, 51, (*GOLD[:3], 152), 3, 1)
                self.key(k, left + 22, 696, 37, 30, 17, GOLD)
                self.txt(name, left + 78, 696, 19, GOLD, "b")
        if pause:
            self.key("R", x + 370, 620, 38, 34, 18, FG)
            self.txt("Restart", x + 422, 620, 21)
        controls = [
            ("WASD", "Drive" if g.ride else "Move", 79),
            ("1–5", "Weapons", 56),
            ("R", "Reload", 38),
            ("V", "Knife", 38),
            ("SPACE", "Brake" if g.ride else "Dodge", 85),
            ("E", "Use / drive", 38),
        ]
        self.line(x, 738, 1501, 738, (209, 218, 209, 105))
        xi = x
        for k, tx, kw in controls:
            self.key(k, xi, 794, kw, 34, 17, FG)
            xi += kw + 14
            xi += self.txt(tx, xi, 794, 21, FG, "r") + 30
        self.txt(
            "Right click   Aim     /     Left click   Fire",
            1500,
            794,
            19,
            GLOW,
            "b",
            "r",
        )
        self.txt(
            "F    Fullscreen       M    "
            + ("Unmute" if self.mute else "Mute")
            + "       Esc    "
            + ("Skip intro" if title and self.opening else "Pause" if title else "Resume" if pause else "Menu"),
            1500,
            101,
            17,
            FG,
            "r",
            "r",
        )
        if pause:
            self.txt(
                "Backspace    Menu       E    Exit       Space    Brake       G    Throw flare       Q    Rear view       Tab    Map and kit"
                if g.ride
                else "Backspace    Menu         E    Enter / exit         Space    Dodge / brake         Q    Flare / rear view         Tab    Map and kit",
                x,
                693,
                18,
                GLOW,
                "r",
            )
        if title:
            self.txt(
                "Shift   Sprint / boost       C   Crouch       Q   Flare / rear view       G   Smoke / vehicle flare       B   Medkit       Tab   Map       I   Pack & base       H   Jungle start       F1   On-foot tips",
                x,
                854,
                17,
                SILVER,
                "r",
            )
        if self.err:
            self.txt(self.err, 1000, 858, 17, GLOW, "r")

    def make_map(self, gone=frozenset()):
        self.map_state = gone

        def point(x, z):
            return round(x + 560), round(z + 560)

        for x, z, w, d, r, h in structures.PLATFORMS:
            if h < 7 and structures.TOWER in gone:
                continue
            pg.draw.polygon(
                self.atlas,
                (146, 137, 103),
                [
                    point(*structures.locate((x, z, w, d, r, h), i * w, j * d))
                    for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))
                ],
            )
        for i, (x, z, w, d, a, *_) in enumerate(structures.LOADS):
            if structures.cargo_id(i) in gone and i >= 3:
                continue
            pg.draw.polygon(
                self.atlas,
                (91, 83, 68),
                [
                    point(*structures.locate((x, z, w, d, a, 0), i * w, j * d))
                    for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))
                ],
            )
        self.atlas.flush()

    def radar(self, g):
        if self.map_state != g.gone:
            self.make_map(g.gone)
        x, y = 1470, 117
        half = 54 if g.ride else 25
        scale = 87.0 / half
        region = (
            round(560 + g.x) - half,
            round(560 + g.z) - half,
            2 * half,
            2 * half,
        )
        self.frame.map(region, x - 87, y - 87, True)
        pg.draw.circle(self.frame, (217, 231, 218, 170), (x, y), 85, 1)
        for j in range(16):
            a = j * pi / 8
            self.line(
                x + 81 * sin(a),
                y + 81 * cos(a),
                x + 85 * sin(a),
                y + 85 * cos(a),
                FG if j % 4 == 0 else SILVER,
            )
        self.txt("N", x, y - 72, 14, FG, "b", "c")

        def point(a, b, limit=False):
            u, v = scale * (a - g.x), scale * (b - g.z)
            d = hypot(u, v)
            if d > 78 and not limit:
                return None
            f = min(1.0, 78 / max(d, 0.001))
            return round(x + f * u), round(y + f * v)

        if not g.broken and point(0, -2.3):
            pg.draw.line(
                self.frame,
                (192, 159, 116),
                point(-3.55, -2.3, True),
                point(3.55, -2.3, True),
                2,
            )
        for a, b, _, _, elevation in structures.LADDERS:
            if elevation < 7.0 and structures.TOWER in g.gone:
                continue
            pos = point(a, b)
            if not pos and hypot(g.x - a, g.z - b) < 35.0:
                px, pz = point(a, b, True)
                pg.draw.circle(self.frame, (111, 197, 215), (px, pz), 3)
            if pos:
                i, j = pos
                self.box(i - 5, j - 7, 11, 15, (8, 19, 23, 216), 2)
                for sign in (-1, 1):
                    self.line(
                        i + 3 * sign, j - 6, i + 3 * sign, j + 6, (138, 225, 235), 2
                    )
                for v in (-4, 0, 4):
                    self.line(i - 3, j + v, i + 3, j + v, (138, 225, 235), 1)
        for a in g.fauna:
            pos = point(a.x, a.z)
            if a.hp and pos:
                pg.draw.circle(self.frame, DARK, pos, 5)
                pg.draw.circle(
                    self.frame,
                    RED if radar_threat(a) else (176, 225, 189),
                    pos,
                    3,
                )
        for u, v in g.supplies:
            pos = point(u, v)
            if pos:
                self.box(pos[0] - 3, pos[1] - 3, 6, 6, (108, 247, 212))
        for car in g.vehicles:
            pos = point(car.x, car.z)
            if pos and car is not g.ride and car.health > 0:
                self.vehicle_icon(*pos, car.model)
        if g.destination is not None:
            self.diamond(*point(*SITES[g.destination][:2], True), 7, GOLD, True)
        elif g.story:
            self.diamond(*point(*g.waypoint[:2], True), 7, GOLD, True)
        elif not g.wilds:
            for i, (a, b) in enumerate(BREAKERS):
                if point(a, b):
                    self.diamond(
                        *point(a, b),
                        6,
                        GOLD if g.level[i] < 1 else GREEN,
                        g.level[i] >= 1,
                    )
            if point(*LIFT):
                ax, ay = point(*LIFT)
                self.box(ax - 6, ay - 4, 12, 9, FG if g.car < 1 else GREEN, 0, 2)
        cx, cy = point(g.dx, g.dz, True)
        if g.distance < 55:
            pg.draw.polygon(self.frame, RED, tri(cx, cy, 8, pi - g.yaw))
        if g.active:
            pos = point(*g.flare, True)
            pg.draw.circle(self.frame, (255, 103, 27), pos, 7, 2)
            pg.draw.circle(self.frame, GOLD, pos, 3)
        pg.draw.polygon(self.frame, (6, 12, 12), tri(x, y, 11, g.pan))
        pg.draw.polygon(self.frame, FG, tri(x, y, 8, g.pan))

    def vehicle_icon(self, x, y, model):
        if model == 7:
            self.box(x - 10, y - 8, 21, 17, DARK, 4)
            pg.draw.polygon(
                self.frame, (98, 237, 241),
                [(x - 8, y - 1), (x + 8, y - 1), (x + 4, y + 3), (x - 5, y + 3)],
            )
            self.box(x - 3, y - 5, 6, 4, FG, 1)
            self.line(x - 6, y + 5, x + 6, y + 5, (98, 237, 241), 1)
            return
        self.box(x - 8, y - 6, 17, 12, DARK, 3)
        self.box(x - 6, y - 2, 13, 5, (116, 216, 255), 1)
        self.box(x - 4, y - 4, 8, 4, (116, 216, 255), 1)
        for j in (-4, 4):
            pg.draw.circle(self.frame, FG, (int(x + j), int(y + 3)), 2)

    def waypoint(self, g, VP, x, z, height, col, name):
        p = VP @ np.array([x, height, z, 1.0])
        dist = hypot(g.x - x, g.z - z)
        xx = int(800 + 800 * p[0] / max(0.2, p[3]))
        yy = int(450 - 450 * p[1] / max(0.2, p[3]))
        if xx < 68 or xx > 1520 or p[3] < 0.3:
            side = 1 if p[0] > 0 else -1
            xx = 798 + side * 743
            yy = 420 + int(
                limit(((z - g.z) * cos(g.pan) - (x - g.x) * sin(g.pan)) * 8.0, 112.0)
            )
            if p[3] < g.orbit:
                yy += 94
            pg.draw.lines(
                self.frame,
                col,
                False,
                [
                    (xx + side * 14, yy - 8),
                    (xx + side * 22, yy),
                    (xx + side * 14, yy + 8),
                ],
                3,
            )
        else:
            yy = clamp(yy, 165 if xx < 522 else 108, 675)
            if xx > 1320:
                yy = max(yy, 241)
        if any(abs(a - xx) < 66 and abs(b - yy) < 60 for a, b in self.markers):
            return
        self.markers.append((xx, yy))
        self.diamond(xx, yy, 12, col)
        self.txt("%d m" % max(1, round(dist)), xx, yy + 30, 18, FG, "b", "c")

    def air_meter(self, g):
        # The reserve sits immediately above the noise and health gauges.
        air = g.oxygen
        danger = air <= 0.25 and not g.explore
        color = RED if danger else (125, 226, 242)
        if danger and air < 0.11:
            color = (255, round(119 + 50 * sin(6 * g.t)), 67)
        self.box(36, 690, 284, 69, (4, 17, 21, 217), 5)
        self.box(36, 690, 4, 69, color)
        self.txt("O₂", 52, 713, 21, color, "b")
        self.txt(f"{math.ceil(air * 100)}%", 91, 714, 19, FG, "b")
        if g.submerged:
            self.txt(f"{g.dive_depth:.1f} m", 303, 714, 18, FG, "b", "r")
        else:
            self.txt("REFILLING" if air < 1 else "SURFACE", 303, 714, 14, color, "b", "r")
        self.box(53, 734, 249, 8, (52, 73, 77))
        self.box(53, 734, 249 * air, 8, color)
        for i in range(1, 4):
            self.box(53 + 249 * i / 4, 734, 2, 8, DARK)
        if g.explore and g.submerged and air <= 0.25:
            self.box(36, 649, 284, 35, (4, 17, 21, 217), 4)
            self.txt("EXPLORER    /    NO AIR DAMAGE", 178, 667, 15, color, "b", "c")
        if danger and g.submerged:
            self.box(36, 649, 284, 35, (48, 15, 11, 222), 4)
            self.txt("LOW OXYGEN" if air else "OUT OF AIR", 51, 667, 16, RED, "b")
            self.txt("X   Surface", 304, 667, 16, FG, "b", "r")

    def hint(self, k, tx, c=GLOW, frac=-1):
        kw = 47 if len(k) < 2 else 99
        tw = pg.width(tx, 24, "b") + kw + 17
        x = 800 - tw * 0.5
        y = 757
        self.box(x - 22, y - 33, tw + 44, 67, (5, 12, 12, 168), 6)
        self.key(k, x, y, kw, 38, 19, c)
        self.txt(tx, x + kw + 17, y, 24, FG, "b")
        if frac >= 0:
            self.box(x - 22, y + 32, tw + 44, 4, (32, 39, 33))
            self.box(x - 22, y + 32, (tw + 44) * clamp(frac, 0.0, 1.0), 4, c)

    def driver_panel(self, g, vp):
        k = g.weapon
        reload = g.load_frac >= 0
        self.box(1214, 655, 340, 83, (6, 14, 14, 209), 5)
        self.box(1214, 655, 4, 83, GOLD)
        self.txt(g.weapon_name(k).upper(), 1235, 680, 17, FG, "b")
        self.txt(
            f"{g.rounds[k]:02}", 1477, 681, 35, FG if g.rounds[k] else RED, "d", "r"
        )
        self.txt(f"/ {g.stock[k]}", 1490, 682, 16, SILVER, "b")
        if reload:
            self.txt("RELOADING", 1235, 713, 15, GLOW, "b")
            self.box(1354, 710, 173, 6, (69, 82, 78))
            self.box(1354, 710, 173 * g.load_frac, 6, GOLD)
        elif g.active or g.drive_flare or not g.ready:
            left = max(0.0, g.release + BURN - g.t)
            self.txt("G   FLARE", 1235, 713, 15, SILVER, "b")
            self.txt(
                "THROWING" if g.t < g.release else f"{left:.1f} s",
                1527,
                713,
                16,
                GOLD,
                "b",
                "r",
            )
            self.box(1330, 710, 98 * min(1.0, left / BURN), 6, RED)
        else:
            self.txt("G   FLARE READY", 1235, 713, 15, GREEN, "b")
            self.txt(
                "R   RELOAD" if g.rounds[k] == 0 else "1–0   SWAP",
                1527,
                713,
                15,
                SILVER,
                "b",
                "r",
            )
        locked = g.quick_target()
        contact = g.t - g.hitmark < 0.21
        if not g.drive_flare and (
            locked is not None or g.aiming or g.firing or g.shot_age < 0.53
        ):
            x, y = 800, 450
            if locked is not None:
                clip = vp @ np.array([*locked, 1.0])
                if clip[3] <= 0:
                    return
                x = round(800 * (1 + clip[0] / clip[3]))
                y = round(450 * (1 - clip[1] / clip[3]))
            gap = round(
                (20 if locked is not None else 10 - 3 * g.aim_blend)
                + g.recoil * 135
                + (6 if k == 2 else 0)
            )
            for j in range(4):
                a = j * pi / 2 + (pi / 4 if contact or locked is not None else 0.0)
                for col, w in (
                    (DARK, 5),
                    (RED if locked is not None else GLOW if contact else FG, 2),
                ):
                    self.line(
                        x + gap * cos(a),
                        y + gap * sin(a),
                        x + (gap + 10) * cos(a),
                        y + (gap + 10) * sin(a),
                        col,
                        w,
                    )
            if locked is None:
                pg.draw.circle(self.frame, FG, (x, y), 2)
        if g.t - g.hitmark < 0.67:
            self.txt(g.confirm, 800, 521, 17, GLOW, "b", "c")

    def chase_prompt(self, g):
        a = g.raider
        color = GOLD
        frac = None
        if g.overturn:
            if not g.overturn.strong:
                text = "Glancing hit   /   Regaining traction"
            elif g.wrecked or g.overturn.landed:
                text = "Unbuckling" if g.exit_queued else "E    Unbuckle and climb out"
                frac = 1.0 - min(1.0, (g.t - g.roll_at) / 5.3)
            else:
                text = "Brace for impact"
        elif g.clutched:
            color = RED
            if a.pull >= 1.0:
                text = "Losing grip"
            else:
                text = (
                    (
                        "Left click   Shoot"
                        if g.weapon != 5 and g.rounds[g.weapon]
                        else "1–4   Switch gun"
                    )
                    + "      V   Fight   "
                    + str(int(a.shoves))
                    + "/3"
                )
                if abs(g.ride.speed) + a.braking > 6.2:
                    text += "      Space   Brake"
            frac = 1.0 - a.pull
        elif a:
            text = "Raptor leaping    /    Left click   Fire       D   Swerve"
        else:
            text = "G   Throw flare       A / D   Swerve       W + Shift   Boost"
            if g.rush_lock:
                color = RED
        self.box(454, 790, 692, 67, (6, 14, 14, 214), 4)
        self.box(454, 790, 4, 67, color)
        self.txt(text, 800, 820, 22, FG, "b", "c")
        if frac is not None:
            self.box(481, 843, 640, 5, (75, 81, 79))
            self.box(481, 843, 640 * frac, 5, color)

    def field_guide(self, g):
        """Leave the centre of the screen free for combat and interaction cues."""
        if g.pinned or g.recovery or g.overturn or g.climb or g.ride:
            return
        if g.swimming:
            hint = "Z   Dive     X   Surface"
        elif g.walk < 0.1 and g.t < self.guide_until - 12:
            hint = "WASD   Move     Mouse   Look"
        elif g.t < self.guide_until - 8:
            hint = "Shift   Sprint     Space   Dodge"
        elif g.t < self.guide_until - 4:
            hint = "Q   Lure a predator with a flare"
        else:
            hint = "Tab   Map     I   Pack     F3   Field desk"
        self.box(43, 170, 365, 72, (5, 14, 14, 205), 3)
        self.box(43, 170, 3, 72, GOLD)
        self.txt("FIELD GUIDE", 59, 190, 15, GOLD, "b")
        self.txt("F1   Hide", 392, 190, 15, SILVER, "b", "r")
        self.txt(hint, 59, 218, 18, FG, "b")

    def play(self, g, VP, aim):
        t = g.t
        if g.captured:
            # Leave the grip, flight and landing unobstructed.
            self.box(41, 832, 26, 8, FG)
            self.box(50, 823, 8, 26, FG)
            self.box(80, 828, 231, 14, (6, 14, 12, 205), 2)
            self.box(81, 829, 229 * g.hp / 100.0, 12, RED if g.hp < 35 else FG)
            if g.grounded_age >= 0.18 and g.hp > 0:
                self.txt("RECOVERING", 81, 802, 16, FG, "b")
                self.box(81, 847, 229 * min(1.0, g.grounded_age / 1.22), 4, GOLD)
            return
        if g.evacuating:
            self.txt("E X T R A C T I O N", 800, 761, 27, FG, "b", "c")
            self.box(629, 791, 342 * g.evac, 3, GOLD)
            return
        self.markers = []
        if g.story:
            objective = STOPS[g.stage][3]
            detail = "%02d / 06     %s" % (g.stage + 1, g.waypoint[2].upper())
        elif g.wilds:
            objective = "Free roam" if g.explore else "Explore the island"
            detail = f"{len(g.visited)} / 18     OUTPOSTS VISITED     •     TAB   MAP"
            if g.destination is not None:
                a, b, y, name = SITES[g.destination]
                objective = "Reach " + name.title()
                detail = f"{round(hypot(a - g.x, b - g.z))} M     /     {len(g.visited)} OF 18 VISITED"
            elif len(g.visited) == 18:
                objective = "All outposts visited"
        elif g.powered < 0:
            objective = "Restore power to the lift"
            detail = "BREAKERS    %d / 2" % sum(l >= 1 for l in g.level)
        elif g.car < 1.0:
            objective = "Survive until the lift arrives"
            detail = "DESCENDING     " + timecode(math.ceil(g.countdown))
        else:
            objective = "Escape on the lift"
            detail = "LIFT ONLINE"
        objective, detail = self.new_objective(g, objective, detail)
        expedition=getattr(getattr(g,'exp',None),'live',False)
        if expedition:objective,detail=g.exp.objective()
        elif g.ride and not g.overturn and g.scenario in ("ramrun", "packrun"):
            # The nearest outpost can be behind us during the opening pursuit.
            if g.raider or (g.scenario == "packrun" and t < 2.0):
                objective = "Fight off the raptor"
                detail = "V   STRIKE" if g.clutched else "LEFT CLICK   FIRE"
            elif g.state == "rushcar" or (g.scenario == "ramrun" and t < 1.0):
                objective = "Outrun the T. rex"
                detail = "HOLD W   ACCELERATE     •     A / D   STEER"
        width = max(pg.width(objective, 27, "b"), pg.width(detail, 17, "b"))
        self.box(32, 26, width + 66, 82, (6, 15, 15, 165), 3)
        self.diamond(53, 53, 12, GOLD)
        self.txt(objective, 80, 53, 27, FG, "b")
        self.txt(detail, 81, 89, 17, GOLD if g.car < 1 else GREEN, "b")
        if self.guide_until > g.t and not getattr(g, "mask_body", False):
            self.field_guide(g)
        if not g.explore:
            status, col = "", GLOW
            if g.ride:
                hunters = [
                    a
                    for a in g.fauna
                    if a.hp
                    and a.kind in ("carno", "raptor", "dilo")
                    and a.dist(g.x, g.z) < 23.0
                    and (a.seen or a.knows > t or a.mode in ("charge", "windup", "run"))
                ]
                if g.wrecked:
                    status, col = "OVERTURNED", RED
                elif g.overturn:
                    status, col = "IMPACT", RED
                elif g.clutched:
                    status, col = "RAPTOR ON BOARD", RED
                elif g.raider:
                    status, col = "LEFT FLANK", GOLD
                elif g.state == "rushcar":
                    status, col = "T. REX CHARGING", RED
                elif g.state == "huntflare":
                    status, col = "T. REX DISTRACTED", GREEN
                elif g.t < g.rex_daze:
                    status, col = "T. REX STAGGERED", GOLD
                elif g.distance < 26 and g.aware:
                    status, col = "T. REX IN PURSUIT", RED
                elif hunters:
                    status, col = "PREDATORS NEARBY", RED
                elif g.driven > 15 and t > g.grace and g.distance > 55:
                    status, col = "OUT OF SIGHT", GREEN
            elif g.in_smoke:
                status, col = "IN SMOKE", GREEN
            elif g.pinned:
                status, col = "PINNED", RED
            elif g.t < g.rex_daze:
                status, col = "T. REX STAGGERED", GOLD
            elif g.state == "huntflare":
                status, col = "DISTRACTED", GREEN
            elif g.t - g.dropped < 1.54 or g.drop_at > 0:
                status, col = "LOOKOUT COLLAPSE", RED
            elif g.state in ("breach", "ram") and (
                g.t - g.last_breach > 0.68 or g.state == "breach"
            ):
                if g.breach == structures.TOWER:
                    status = (
                        "LOOKOUT DAMAGED"
                        if g.breach in g.rattle
                        else "LOOKOUT UNDER ATTACK"
                    )
                else:
                    status = "BREAKING COVER"
                col = RED
            elif g.state == "ram" and t - g.last_breach <= 0.68:
                status, col = (
                    (
                        "SUPPORT HIT"
                        if g.breach == structures.TOWER
                        else "COVER DESTROYED"
                    ),
                    RED,
                )
            elif g.state == "listen":
                status = "IT HEARD YOU"
            elif g.state == "track":
                status = (
                    "TRACKING YOUR STEPS"
                    if g.noise_kind in ("soil", "steel", "walk", "climb")
                    else "INVESTIGATING NOISE"
                )
            elif g.state == "search":
                status = ("HIDDEN   /   " if g.hidden else "") + (
                    "SNIFFING" if g.sniff > 0.33 else "SEARCHING"
                )
                if g.sniff > 0.33 and g.distance < 8.3:
                    col = RED
            elif g.state == "charge":
                status, col = "CHARGING", RED
            elif g.high:
                status, col = (
                    ("ON THE LOOKOUT" if g.on_tower() else "ABOVE REACH"),
                    GLOW,
                )
            elif g.t < g.grace and g.story:
                status, col = "PACK NEARBY", GLOW
            elif g.hidden:
                status, col = "HIDDEN", GREEN
            elif not g.aware:
                status, col = "UNSEEN", GREEN
            elif g.t < g.exposed_until:
                status, col = "FOUND", RED
            elif g.t < g.alert_until and g.alert == "Spotted":
                status, col = "SPOTTED", RED
            elif g.ground_seen and g.distance < 24.0 and t > 3.0:
                status, col = "IN SIGHT", GLOW
            if getattr(g.recovery, "marine", False):
                status = ""
            elif g.marine_focus and g.marine_focus.hp:
                status, col = "HUNTED IN WATER", RED
            if status:
                tw = pg.width(status, 17, "b")
                self.box(43, 121, tw + 30, 34, (5, 12, 12, 179), 4)
                self.txt(status, 58, 138, 17, col, "b")
            # Peak held for a single step, then fading even if the key stays down.
            sound = g.noise * (1.0 - ease(t - g.noise_at, 0.19, 0.78))
            self.box(36, 771, 182, 34, (6, 13, 14, 149), 4)
            self.txt("NOISE", 47, 788, 15, SILVER, "b")
            for j, h in enumerate((5, 8, 11, 14, 17, 20, 23)):
                tint = (
                    (GREEN if j < 2 else GOLD if j < 5 else RED)
                    if sound > j / 7.0
                    else (113, 132, 126, 174)
                )
                self.box(116 + j * 13, 788 - h / 2, 8, h, tint, 1)
        if self.showmap:
            self.radar(g)
        if expedition:g.exp.overlay(self,VP,GREEN,GOLD,RED)
        direction = atan2(g.dx - g.x, g.z - g.dz)
        bearing = (direction - g.pan + pi) % (2 * pi) - pi
        if (
            abs(bearing) > 0.72
            and self.showmap
            and not g.ride
            and not g.recovery
            and g.distance < 50
        ):
            self.txt("T    Face T. rex", 1546, 231, 17, GLOW, "b", "r")
        if g.destination is not None:
            a, b, y, label = SITES[g.destination]
            if not g.pinned and not g.rear and hypot(a - g.x, b - g.z) > 5.0:
                self.waypoint(g, VP, a, b, y + 3.54, GOLD, label)
        elif g.story:
            x, z, _ = g.waypoint
            if not g.site_near and not g.pinned:
                self.waypoint(g, VP, x, z, nav.surface(x, z) + 1.54, GOLD, "")
        elif g.wilds:
            pass
        elif g.powered < 0.0:
            for i, (x, z) in sorted(
                enumerate(BREAKERS), key=lambda v: hypot(g.x - v[1][0], g.z - v[1][1])
            ):
                if g.level[i] < 1 and g.near != i:
                    self.waypoint(g, VP, x, z, 2.54, GOLD, str(i + 1))
        elif not g.near_lift:
            self.waypoint(g, VP, *LIFT, 1.65, GREEN if g.car >= 1 else GOLD, "Lift")
        if not (g.pinned or g.dodging or g.climb or g.ride or g.recovery):
            radius = round(
                11
                - 5 * g.aim_blend
                + g.recoil * 133.0
                + 6 * g.walk
                + (8 if g.weapon == 2 else 0)
            )
            if g.weapon == 4 and g.aim_blend > 0.84:
                pg.draw.circle(self.frame, (6, 12, 12, 194), (800, 450), 1060, 677)
                pg.draw.circle(self.frame, (18, 22, 20), (800, 450), 381, 6)
                self.line(422, 450, 1178, 450, DARK, 2)
                self.line(800, 72, 800, 828, DARK, 2)
                for n in range(-5, 6):
                    if n:
                        self.line(788, 450 + 41 * n, 812, 450 + 41 * n, FG)
            for k in range(4):
                a = k * pi / 2
                dx, dy = cos(a), sin(a)
                if g.t - g.hitmark < 0.18:
                    dx, dy = cos(a + 0.785), sin(a + 0.785)
                for c, w in [(DARK, 4), (GOLD if g.t - g.hitmark < 0.18 else FG, 2)]:
                    self.line(
                        800 + radius * dx,
                        450 + radius * dy,
                        800 + (radius + 9) * dx,
                        450 + (radius + 9) * dy,
                        c,
                        w,
                    )
            pg.draw.circle(self.frame, FG, (800, 450), 2)
            if g.t - g.hitmark < 0.74:
                self.txt(g.confirm, 800, 503, 16, GLOW, "b", "c")
        # Health, recovery and a separate fuse timer.
        self.box(41, 832, 26, 8, FG)
        self.box(50, 823, 8, 26, FG)
        for j, amt in enumerate((g.hp / 100.0, g.stamina)):
            self.box(80, 824 + j * 16, 231, 10, (6, 14, 12, 205), 1)
            self.box(
                81,
                825 + j * 16,
                229 * amt,
                8,
                (RED if g.hp <= 35 else FG) if j == 0 else GOLD,
                1,
            )
        if g.swimming or (g.oxygen < 1 and not g.ride):
            self.air_meter(g)
        hunter = g.marine_focus
        if hunter and hunter.mode in marine.ATTACK and hunter.hp and not (g.recovery or hunter.done):
            dx, dz = hunter.x - g.x, hunter.z - g.z
            side = dx * cos(g.pan) + dz * sin(g.pan)
            front = dx * sin(g.pan) - dz * cos(g.pan)
            bearing = ("AHEAD" if front > 0 else "BEHIND") if abs(front) > abs(side) else (
                "LEFT" if side < 0 else "RIGHT"
            )
            if g.submerged:
                vertical = hunter.y + 0.91 * hunter.scale[1] + g.dive_depth
                if abs(vertical) > max(1.6, 0.7 * math.hypot(dx, dz)):
                    bearing = "ABOVE" if vertical > 0 else "BELOW"
            left = hunter.warning - hunter.age if hunter.mode == "windup" else -hunter.age
            ratio = max(0, (left + marine.CONTACT) / (hunter.warning + marine.CONTACT))
            y = 143 if g.submerged else 543
            self.box(599, y, 402, 67, (5, 12, 12, 220), 4)
            self.box(599, y, 4, 67, RED)
            self.txt(hunter.marine.upper() + "   /   " + bearing, 800, y + 20, 19, GLOW, "b", "c")
            cue = "Turn hard or fire" if g.ride else "Swim sideways or fire"
            if g.submerged:
                cue = "Change depth or fire"
            self.txt(cue, 800, y + 44, 17, FG, "b", "c")
            self.box(604, y + 63, 397 * ratio, 4, RED)
        if g.ride:
            car = g.ride
            if car.immersion > .06 or g.tow_line:
                self.box(1214, 580, 340, 65, (6, 14, 14, 202), 5)
                if g.tow_line:
                    wreck=g.tow_line[1]
                    self.txt("RECOVERY    /    %.1f m" % hypot(car.x-wreck.x,car.z-wreck.z),
                             1235, 600, 17, GLOW, "b")
                    self.txt("Stay on shore to reel in the cable", 1235, 626, 15, FG, "b")
                else:
                    self.txt("WATER    %.1f m      /      CABIN    %d%%" %
                             (car.immersion, round(car.flooding*100)), 1235, 600, 16, GLOW, "b")
                    if car.stalled:
                        cue = "E  Break glass" if getattr(car,"window_jam",False) else "E  Escape"
                        cue += "    /    AIR    %d%%" % round(g.oxygen*100)
                    else:
                        cue = "Snorkel active" if car.snorkel else "Fording    /    Watch depth"
                    self.txt(cue, 1235, 625, 16, GOLD if car.stalled else FG, "b")
                    self.box(1235, 638, 295*car.flooding, 3, RED)
            self.box(1214, 748, 340, 114, (6, 14, 14, 202), 5)
            self.box(1214, 748, 4, 114, GOLD)
            self.txt(car.name.upper(), 1235, 776, 17, GLOW, "b")
            self.txt(
                "STALLED" if car.stalled else "DISABLED"
                if not car.health
                else "NO FUEL"
                if car.model == 8 and not car.fuel
                else f"ALT  {car.altitude:.1f} m"
                if car.model == 8
                else "REVERSE"
                if car.speed < -0.1
                else "BRAKE"
                if car.brake
                else "DRIVE",
                1235,
                804,
                14,
                SILVER,
                "b",
            )
            self.txt(str(round(abs(car.speed) * 3.6)), 1465, 791, 54, FG, "d", "r")
            self.txt("KM/H", 1480, 800, 15, SILVER, "b")
            self.txt("HULL", 1236, 837, 14, FG, "b")
            self.box(1292, 832, 235, 7, (79, 90, 92))
            self.box(
                1292, 832, 235 * car.health * 0.01, 7, GREEN if car.health > 43 else RED
            )
            if not g.overturn and not car.stalled and not getattr(car,"sealed",False):
                self.driver_panel(g, VP)
            if g.raider or g.overturn or g.state == "rushcar":
                self.chase_prompt(g)
                return
            self.box(362, 786, 832, 76, (5, 12, 12, 189), 5)
            self.txt(
                "WASD   Walk      Mouse   Look      Left click   Shoot      X   Roof      U   Return"
                if getattr(car,"rail_walk",False) else
                "Mouse   Orbit       P   Cab       Y   Horn       U   Walk       J   Next junction"
                if getattr(car,"edition",-1)==12 else
                "ENGINE FLOODED      /      Press E again to break the glass"
                if car.stalled and getattr(car,"window_jam", False) else
                "ENGINE FLOODED      /      E   Exit and swim clear"
                if car.stalled else
                "Z   Dive      X   Rise      Y   Sonar      P   Cockpit      E   Escape"
                if getattr(car,"edition",-1)==15 else
                "Y   Fire cannon      Mouse   Turret      P   Gunner view"
                if getattr(car,"edition",-1)==13 else
                "Y   Cast net      P   Wheelhouse view"
                if getattr(car,"edition",-1)==16 else
                "Right click   Aim      Left click   Shoot      1–0   Weapons      R   Reload      G   Flare",
                778,
                809,
                18,
                GLOW,
                "b",
                "c",
            )
            self.txt(
                "E   Use carriage service      R   Reload      G   Flare      Space   Brake"
                if getattr(car,"rail_walk",False) else
                "W / S   Power / reverse      Space   Brake      K   Repair      N   Release car      E   Exit"
                if getattr(car,"edition",-1)==12 else
                "X or Space   Surface after exiting     •     F3 Garage   Winch from shore"
                if car.stalled else
                "W / S   Throttle    X / Z   Climb / dive    A / D   Bank    P   Nose view    Y   Gear"
                if hasattr(car, "wing")
                else "W / S   Throttle      A / D   Rudder      Shift   Boost      Space   Brake"
                if getattr(car,"edition",-1)==15
                else "Hold X   Lift off / climb     Z   Descend     W / S   Fly     A / D   Turn     Space   Brake"
                if car.model == 8
                else "W / S   Throttle     A / D   Steer     Shift   Boost     Space   Brake     E   Swim / go ashore"
                if car.model == 7
                else "W / S   Drive     A / D   Steer     Shift   Boost     Space   Brake     Q   Rear view     E   Exit",
                778,
                839,
                17,
                FG,
                "b",
                "c",
            )
            if t < g.alert_until and g.alert not in (
                "Spotted",
                "It heard you",
                "Evaded",
            ):
                self.txt(g.alert, 800, 749, 23, GLOW, "b", "c")
            return
        if g.recovery:
            self.txt(
                "THROWN FROM JET SKI" if getattr(g.recovery, "marine", False)
                else "PULLED FROM VEHICLE" if g.recovery.dragged else "ESCAPING THE WRECK",
                800,
                825,
                21,
                GLOW,
                "b",
                "c",
            )
            return
        if expedition and g.exp.pet:
            self.txt("E   Bite      Shift   Sprint",1540,824,21,GOLD,"b","r")
            return
        k = g.weapon
        self.box(1250, 777, 304, 85, (6, 14, 14, 184), 5)
        self.box(1250, 777, 3, 85, GOLD)
        self.txt(g.weapon_name(k).upper(), 1270, 803, 16, GLOW, "b")
        self.txt(
            f"{g.rounds[k]:02}", 1491, 814, 49, FG if g.rounds[k] else RED, "d", "r"
        )
        self.txt(f"/ {g.stock[k]}", 1539, 818, 15, SILVER, "b", "r")
        self.txt(
            "RELOADING"
            if g.load_frac >= 0
            else "R   RELOAD"
            if not g.rounds[k]
            else "1–0   CHANGE",
            1272,
            837,
            15,
            FG,
            "b",
        )
        self.box(1268, 851, 265, 3, (60, 73, 68))
        self.box(
            1268,
            851,
            265 * (g.load_frac if g.load_frac >= 0 else g.rounds[k] / g.capacity(k)),
            3,
            GOLD,
        )
        if g.swimming and not g.pinned:
            car = g.enterable()
            if g.submerged:
                if g.rise_blocked:
                    self.hint("WASD", "Blocked above    Swim clear before rising")
                elif not (g.swim_gun or hunter) and t - (g.water_since or 0.0) < 12:
                    self.hint("Z / X", "Dive / rise    Shift   Fast swim    Right click   Aim    Left click   Fire")
            elif car and car.health > 0:
                self.hint("E", "Board " + car.name + "     Z   Dive")
            else:
                self.hint("WASD", "Swim    Z   Dive    Shift   Fast swim    Right click   Aim    Left click   Fire")
            if t < g.alert_until:
                self.txt(g.alert, 800, 691, 20, GLOW, "b", "c")
            return
        self.txt(
            f"B   {g.kits} MED     G   {g.smokes} SMOKE     Q   "
            + ("FLARE" if g.ready and not g.active else "FUSE"),
            1550,
            752,
            16,
            FG,
            "b",
            "r",
        )
        if g.story and t - g.chapter_at < 4.0:
            self.box(425, 31, 750, 74, (6, 14, 13, 183), 5)
            self.txt(
                "CHECKPOINT SAVED" if g.save_ok else "OBJECTIVE COMPLETE",
                800,
                52,
                15,
                GOLD,
                "b",
                "c",
            )
            self.txt(g.message, 800, 81, 20, FG, "r", "c")
        if g.near_action and not g.pinned and not g.ride:
            self.hint("E", g.near_action[-1])
            return
        if g.pinned:
            self.hint(
                "V",
                "Strike again" if g.pin_hits else "Strike twice to break free",
                RED,
                1 - g.pin_age / 3.1,
            )
            return
        if self.mute:
            self.txt("MUTED", 1539, 235, 15, GLOW, "b", "r")
        urgent = g.state in ("charge", "snap") and 0.0 < g.charge_eta <= 1.19
        car = g.enterable()
        if car and not urgent and car.health > 0:
            self.hint(
                "E",
                ("Board " if car.model == 7 else "Drive ")
                + car.name
                + (
                    "    /    P  Search"
                    if 1000 + g.vehicles.index(car) not in g.cache_open
                    else ""
                ),
                GLOW,
            )
        elif g.drop_at > 0 or 0.0 < t - g.dropped < 1.3:
            self.txt("Lookout collapsing", 800, 750, 23, RED, "b", "c")
        elif (
            g.on_tower()
            and structures.TOWER in g.rattle
            and not g.climb
            and g.ready
            and g.state != "huntflare"
        ):
            self.hint("Q", "Lure it away before the next hit", RED)
        elif (
            g.state in ("breach", "ram")
            and not g.high
            and g.distance < 11
            and g.ready
            and g.t - g.last_breach > 0.85
        ):
            self.hint("Q", "Draw it away from cover", GLOW)
        elif g.climb:
            self.txt(
                "Descending" if g.climb[-1] else "Climbing",
                800,
                751,
                22,
                GLOW,
                "b",
                "c",
            )
        elif g.ladder and not urgent:
            self.hint("E", "Climb down" if g.ladder[-1] else "Climb ladder")
        elif urgent and g.stamina < 0.32 and not g.dodging:
            self.txt("Keep moving", 800, 750, 24, RED, "b", "c")
        elif urgent:
            self.hint(
                "SPACE",
                "Dodge the bite" if g.charge_eta < 0.65 else "Dodge sideways",
                RED if g.charge_eta < 0.64 else GOLD,
                1.0 - g.charge_eta / 1.19,
            )
        elif (
            any(
                a.hp
                and a.mode in ("windup", "pounce", "charge", "spit")
                and a.dist(g.x, g.z) < 13
                and abs(a.y - g.floor) < 3.0
                for a in g.fauna
            )
            and not g.dodging
        ):
            self.hint("SPACE", "Dodge sideways", RED)
        elif g.story and g.site_near:
            self.hint("E", "Hold to " + STOPS[g.stage][3].lower(), GOLD, g.progress)
        elif g.supply_near is not None:
            self.hint("E", "Take supplies", GREEN)
        elif g.near >= 0:
            i = g.near
            self.hint(
                "E",
                "Hold to "
                + ("board lift" if i == 2 else "power breaker 0%d" % (i + 1)),
                GOLD,
                g.lift_time / 0.65 if i == 2 else g.level[i],
            )
        elif t < g.alert_until and g.alert not in ("Spotted", "It heard you"):
            self.txt(g.alert, 800, 750, 23, GLOW, "b", "c")
        elif g.hp < 45 and g.kits:
            self.hint("B", "Use medkit", GREEN)
        elif g.cover and not g.low:
            self.hint("C", "Hide in foliage", GREEN)
        elif g.state == "search" and g.distance < 10.0 and g.sniff > 0.25 and g.ready:
            self.hint("Q", "Throw a distraction", GLOW)
        elif g.jungle and t < 4 and g.low:
            self.hint("WASD", "Sneak past the predator")
        elif g.low and (g.cover or g.hidden) and t >= g.exposed_until:
            self.hint("C", "Stand up", GREEN)
        elif (
            g.state in ("windup", "charge", "roar")
            and g.ready
            and not (g.state == "roar" and g.roar < 1.28)
        ):
            self.hint("Q", "Throw flare")
        elif g.wall:
            self.txt("Move around the barricade", 800, 752, 23, GLOW, "b", "c")
        elif g.onedge:
            self.txt("Shoreline", 800, 752, 21, GLOW, "b", "c")
        elif t < 4.2 and not g.jungle:
            if not g.aiming and not g.shots:
                self.hint("RMB", "Aim   /   Left click to fire")
        elif g.explore and t < 8.2:
            self.txt(
                "Open the map with Tab to choose a destination",
                800,
                752,
                22,
                GLOW,
                "b",
                "c",
            )
        elif t < g.alert_until:
            self.txt(g.alert, 800, 750, 23, GLOW, "b", "c")

    def draw(self, g, mode, VP, aim):
        self.tex.use(7)
        # The 3D menu scene keeps animating below this static overlay.
        title = (
            (self.mute, self.hover, bool(self.resume), self.err, bool(self.opening))
            if mode == "menu"
            else None
        )
        if title is not None and title == self.last_title:
            return
        self.last_title = title
        if mode in ("modes", "pack"):
            self.field_screen(g, mode)
        elif mode == "inventory":
            self.inventory(g)
        elif mode == "playing":
            self.play(g, VP, aim)
            self.field_display(g)
        else:
            self.menus(g, mode)
        self.frame.flush()

    def inventory(self, g):
        self.box(88, 66, 1424, 768, (6, 17, 18, 239), 8)
        self.box(88, 66, 1424, 4, GOLD)
        scratch(self.frame, 135, 115, 57, 48, GOLD)
        self.txt("FIELD KIT", 212, 145, 61, FG, "d")
        self.txt("01    /    LOADOUT", 135, 217, 18, GOLD, "b")
        self.txt("02    /    ISLAND MAP", 817, 145, 18, GOLD, "b")
        self.line(759, 114, 759, 777, (77, 97, 88))
        for k in range(1, 6):
            y = 288 + 72 * (k - 1)
            active = k == g.weapon
            self.box(134, y - 31, 572, 62, (54, 64, 51) if active else (21, 34, 34), 3)
            if active:
                self.box(134, y - 31, 4, 62, GOLD)
            self.key(str(k), 151, y, 42, 32, 18, GLOW if active else SILVER)
            self.txt(g.weapon_name(k), 217, y, 23, FG, "b")
            self.txt(
                f"{g.rounds[k]}  /  {g.stock[k]}",
                674,
                y,
                21,
                GLOW if active else SILVER,
                "b",
                "r",
            )
        self.txt(
            "B    Medkits   "
            + str(g.kits)
            + "         G    Smoke   "
            + str(g.smokes)
            + "        V    Knife",
            135,
            655,
            21,
            FG,
            "b",
        )
        self.txt(
            f"Health   {g.hp} / 100       •       "
            + ("G" if g.ride else "Q")
            + "   Throw a hand flare",
            135,
            699,
            19,
            SILVER,
        )
        self.txt(
            "Switch guns here or use 1–0 as you drive."
            if g.ride
            else "Select a row to equip.   I   Open field pack.",
            135,
            769,
            20,
            GLOW,
        )
        if self.map_state != g.gone:
            self.make_map(g.gone)
        self.frame.map((100, 160, 920, 800), 808, 187, False)

        def point(x, z):
            return round(1130 + 0.7 * x), round(467 + 0.7 * z)

        self.txt("N", 1130, 203, 15, FG, "b", "c")
        for j, (x, z, _, name) in enumerate(SITES):
            a, b = point(x, z)
            col = GOLD if g.destination == j else GREEN if j in g.visited else FG
            self.diamond(a, b, 8, col, True)
            self.map_label(j, a, b, name, col)

        if g.story:
            self.diamond(*point(*STOPS[g.stage][:2]), 9, GOLD, True)
            self.txt(g.waypoint[2], 1130, 548, 17, GLOW, "b", "c")
        for c in g.vehicles:
            if c is not g.ride and c.health > 0:
                self.vehicle_icon(*point(c.x, c.z), c.model)
        for a in g.fauna:
            if a.hp and radar_threat(a) and a.dist(g.x, g.z) < 45:
                pg.draw.circle(self.frame, RED, point(a.x, a.z), 3)
        self.diamond(*point(g.dx, g.dz), 7, RED, True)
        a, b = point(g.x, g.z)
        pg.draw.polygon(self.frame, DARK, tri(a, b, 13, g.pan))
        pg.draw.polygon(self.frame, FG, tri(a, b, 10, g.pan))
        self.txt("TAB    Back", 1433, 145, 18, FG, "b", "r")
        self.txt(
            "Click an outpost to set or clear your waypoint.",
            1130,
            770,
            18,
            GLOW,
            "b",
            "c",
        )
        self.txt(
            "Blue   Vehicles       •       Green   Visited       •       Red   Predators",
            1130,
            801,
            16,
            SILVER,
            "r",
            "c",
        )

    def choose(self, g, x, y):
        if not (808 < x < 1452 and 187 < y < 747):
            return False
        i = min(
            range(18),
            key=lambda k: hypot(
                1130 + 0.7 * SITES[k][0] - x, 467 + 0.7 * SITES[k][1] - y
            ),
        )
        a, b, _, _ = SITES[i]
        if hypot(1130 + 0.7 * a - x, 467 + 0.7 * b - y) > 32:
            return False
        g.destination = i if g.destination != i else None
        return True
