"""UI composited in screen space after the lit scene, scaled to the window."""

import math, pygame as pg
import structures, land, jungle, island
from functools import lru_cache
from pathlib import Path
from sim import *
from mission import STOPS
from combat import WEAPON, CAP
from ecosystem import LABEL
import moderngl as gl
import numpy as np

W, H = 1600, 900
FG = (248, 246, 231)
GOLD = (255, 194, 83)
GLOW = (255, 218, 136)
GREEN = (133, 242, 182)
RED = (255, 107, 67)
DARK = (13, 19, 19)
SILVER = (204, 211, 205)
TYPE = "/System/Library/Fonts/Supplemental/"


@lru_cache(65)
def font(size, style):
    name = {
        "b": "Arial Bold",
        "r": "Arial",
        "d": "DIN Condensed Bold",
        "n": "DIN Alternate Bold",
        "s": "Arial Black",
    }[style]
    try:
        return pg.font.Font(TYPE + name + ".ttf", size)
    except Exception:
        return pg.font.Font(None, size)


@lru_cache(500)
def label(t, size, color, style):
    return font(size, style).render(t, True, color)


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


class Interface:
    def __init__(self, ctx):
        pg.font.init()
        self.frame = pg.Surface(
            (W, H), pg.SRCALPHA, 32, (0x0000FF, 0x00FF00, 0xFF0000, 0xFF000000)
        )
        self.tex = ctx.texture((W, H), 4)
        self.tex.filter = gl.LINEAR, gl.LINEAR
        self.tex.repeat_x = self.tex.repeat_y = False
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
        im = label(t, size, tuple(col), style)
        x = int(x - ({"l": 0, "r": 1, "c": 0.5}[align]) * im.get_width())
        y = int(y - im.get_height() * 0.5)
        if shadow:
            self.frame.blit(label(t, size, (10, 14, 12), style), (x + 1, y + 2))
        self.frame.blit(im, (x, y))
        return im.get_width()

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
        scratch(self.frame, x, 97, 49, 44, accent)
        self.txt(
            "C R O S S F I R E      /      I S L A N D   R U N",
            x + 66,
            119,
            18,
            accent,
            "b",
        )
        if title:
            self.txt("PRIMAL", x - 4, 252, 154, FG, "d")
            self.txt("INSTINCT", x - 4, 377, 154, FG, "d")
        else:
            self.txt(
                {"lost": "OVERRUN", "win": "EXTRACTED", "pause": "PAUSED"}[mode],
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
        text1 = "Fight off raptors from behind the wheel."
        text2 = "Throw a flare to draw the T. rex off your trail."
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
            text1 = f"Outposts visited    {len(g.visited)} / 8      •      {round(g.driven)} m driven"
            text2 = "Select an outpost on the map to set a waypoint."
        if pause and g.explore:
            text1 = "Free roam   /   The predator is on patrol."
            text2 = "Drive the island roads and explore all eight outposts."
        if win:
            text1 = (
                "Samples recovered. You made the last flight out."
                if g.story
                else "Lift online. You made it out of the quarry."
            )
            text2 = "Try a faster escape on the next run."
        if mode == "lost":
            text1 = "Your expedition ended on the island."
            text2 = (
                "Enter to retry from the last checkpoint"
                if g.story and g.save_ok
                else "Use a smoke grenade to lose the pack."
            )
        self.txt(text1, x, 487, 25, FG, "r")
        self.txt(text2, x, 522, 23, SILVER, "r")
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
            ):
                self.box(left, 670, w, 51, (8, 17, 19, 214), 3)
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
            + ("Quit" if title else "Resume" if pause else "Menu"),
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
                "Shift    Sprint / boost         C    Crouch         Q    Flare / look back         G    Smoke / vehicle flare         B    Medkit         Tab    Map and kit         H    Jungle start",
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
        if not hasattr(self, "relief"):
            axis = np.arange(1120, dtype="f4") * 1.0 - 560
            x, z = axis[:, None], axis[None, :]
            y = island.sample(x, z, island.BED)
            y[504:617, 504:617] = land.BED[::4, ::4].T
            dx, dz = np.gradient(y)
            hill = np.clip((dx - dz) * 47 + y * 1.61, -19, 50)
            color = np.clip(np.array([33, 58, 46]) + hill[:, :, None], 0, 120)
            color[(y > 0) & (y < 0.52)] = [117, 121, 89]
            color[(abs(x) > 464) | (abs(z) > 464) | (y < 0)] = [22, 45, 55]
            color[(abs(x) < 30) & (z < -36.4) & (z > -73)] = [73, 84, 78]
            self.relief = pg.surfarray.make_surface(color.astype("u1"))
        self.atlas = self.relief.copy()

        def point(x, z):
            return round(x + 560), round(z + 560)

        for a, b, r in jungle.BUSHES:
            pg.draw.circle(self.atlas, (75, 135, 89), point(a, b), max(2, int(2 * r)))
        for road in island.ROADS:
            pts = [point(a, b) for a, b in road]
            pg.draw.lines(self.atlas, (26, 38, 37), False, pts, 9)
            pg.draw.lines(self.atlas, (120, 125, 107), False, pts, 6)
            pg.draw.lines(self.atlas, (179, 164, 110), False, pts, 1)
        for a, b, y, _ in island.SITES + island.REGIONS:
            x, z = point(a, b)
            pg.draw.rect(self.atlas, (154, 157, 142), (x - 9, z - 5, 18, 11))
            pg.draw.rect(self.atlas, (46, 56, 51), (x - 7, z - 4, 14, 8))
        for a, b, w, d, _, lo, hi in expansion.solids:
            if abs(a) < 50 and abs(b) < 43 and lo < 4.4:
                x, z = point(a, b)
                pg.draw.rect(
                    self.atlas,
                    (137, 133, 116),
                    (
                        x - round(w),
                        z - round(d),
                        max(2, round(w * 2)),
                        max(2, round(d * 2)),
                    ),
                )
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
        self.mask = pg.Surface((174, 174), pg.SRCALPHA)
        self.lens = self.mask.copy()
        pg.draw.circle(self.mask, (255, 255, 255, 196), (87, 87), 85)

    def radar(self, g):
        if self.map_state != g.gone:
            self.make_map(g.gone)
        x, y = 1470, 117
        half = 102 if g.ride else 46
        scale = 174.0 / half
        region = (
            round(560 + g.x * 2) - half,
            round(560 + g.z * 2) - half,
            2 * half,
            2 * half,
        )
        self.lens.blit(
            pg.transform.scale(self.atlas.subsurface(region), (174, 174)), (0, 0)
        )
        self.lens.blit(self.mask, (0, 0), special_flags=pg.BLEND_RGBA_MULT)
        self.frame.blit(self.lens, (x - 87, y - 87))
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
                    RED if a.kind in ("raptor", "carno", "dilo") else (176, 225, 189),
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
                self.vehicle_icon(*pos)
        if g.destination is not None:
            self.diamond(*point(*island.SITES[g.destination][:2], True), 7, GOLD, True)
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

    def vehicle_icon(self, x, y):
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

    def hint(self, k, tx, c=GLOW, frac=-1):
        kw = 47 if len(k) < 2 else 99
        tw = font(24, "b").size(tx)[0] + kw + 17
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
        self.txt(WEAPON[k].upper(), 1235, 680, 17, FG, "b")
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
                "R   RELOAD" if g.rounds[k] == 0 else "1–5   SWAP",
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
        self.diamond(53, 53, 12, GOLD)
        self.markers = []
        if g.story:
            objective = STOPS[g.stage][3]
            detail = "%02d / 06     %s" % (g.stage + 1, g.waypoint[2].upper())
        elif g.wilds:
            objective = "Free roam" if g.explore else "Explore the island"
            detail = f"{len(g.visited)} / 8     OUTPOSTS VISITED     •     TAB   MAP"
            if g.destination is not None:
                a, b, y, name = island.SITES[g.destination]
                objective = name
                detail = f"{round(hypot(a - g.x, b - g.z))} M     /     {len(g.visited)} OF 8 VISITED"
            elif len(g.visited) == 8:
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
        self.txt(objective, 80, 53, 27, FG, "r")
        self.txt(detail, 81, 89, 17, GOLD if g.car < 1 else GREEN, "b")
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
            if status:
                tw = font(17, "b").size(status)[0]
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
            a, b, y, label = island.SITES[g.destination]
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
        if g.ride:
            car = g.ride
            self.box(1214, 748, 340, 114, (6, 14, 14, 202), 5)
            self.box(1214, 748, 4, 114, GOLD)
            self.txt(car.name.upper(), 1235, 776, 17, GLOW, "b")
            self.txt(
                "DISABLED"
                if not car.health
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
            if not g.overturn:
                self.driver_panel(g, VP)
            if g.raider or g.overturn or g.state == "rushcar":
                self.chase_prompt(g)
                return
            self.box(362, 786, 832, 76, (5, 12, 12, 189), 5)
            self.txt(
                "Right click   Aim      Left click   Shoot      1–5   Weapons      R   Reload      G   Flare",
                778,
                809,
                18,
                GLOW,
                "b",
                "c",
            )
            self.txt(
                "W / S   Drive     A / D   Steer     Shift   Boost     Space   Brake     Q   Rear view     E   Exit",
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
                "PULLED FROM VEHICLE" if g.recovery.dragged else "ESCAPING THE WRECK",
                800,
                825,
                21,
                GLOW,
                "b",
                "c",
            )
            return
        k = g.weapon
        self.box(1250, 777, 304, 85, (6, 14, 14, 184), 5)
        self.box(1250, 777, 3, 85, GOLD)
        self.txt(WEAPON[k].upper(), 1270, 803, 16, GLOW, "b")
        self.txt(
            f"{g.rounds[k]:02}", 1491, 814, 49, FG if g.rounds[k] else RED, "d", "r"
        )
        self.txt(f"/ {g.stock[k]}", 1539, 818, 15, SILVER, "b", "r")
        self.txt(
            "R   RELOAD"
            if not g.rounds[k]
            else "RELOADING"
            if g.load_frac >= 0
            else "1–5   CHANGE",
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
            265 * (g.load_frac if g.load_frac >= 0 else g.rounds[k] / CAP[k]),
            3,
            GOLD,
        )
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
            self.hint("E", "Drive " + car.name, GLOW)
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
        self.frame.fill((0, 0, 0, 0))
        if mode == "inventory":
            self.inventory(g)
        elif mode == "playing":
            self.play(g, VP, aim)
        else:
            self.menus(g, mode)
        self.tex.write(self.frame.get_view("1"))
        self.tex.use(7)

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
            self.txt(WEAPON[k], 217, y, 23, FG, "b")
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
            "Switch guns here or use 1–5 as you drive."
            if g.ride
            else "Select a weapon with 1–5 or click its row.",
            135,
            769,
            20,
            GLOW,
        )
        if self.map_state != g.gone:
            self.make_map(g.gone)
        atlas = pg.transform.smoothscale(
            self.atlas.subsurface((100, 160, 920, 800)), (644, 560)
        )
        self.frame.blit(atlas, (808, 187))

        def point(x, z):
            return round(1130 + 1.4 * x), round(467 + 1.4 * z)

        self.txt("N", 1130, 203, 15, FG, "b", "c")
        for j, (x, z, _, name) in enumerate(island.SITES):
            a, b = point(x, z)
            col = GOLD if g.destination == j else GREEN if j in g.visited else FG
            self.diamond(a, b, 8, col, True)
            self.txt(name, a, b + (-23 if z < 0 else 24), 16, col, "b", "c")
        self.txt("Quarry", 1130, 462, 16, SILVER, "b", "c")
        if g.story:
            self.diamond(*point(*STOPS[g.stage][:2]), 9, GOLD, True)
            self.txt(g.waypoint[2], 1130, 548, 17, GLOW, "b", "c")
        for c in g.vehicles:
            if c is not g.ride and c.health > 0:
                self.vehicle_icon(*point(c.x, c.z))
        for a in g.fauna:
            if a.hp and a.kind in ("raptor", "carno", "dilo") and a.dist(g.x, g.z) < 45:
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
            range(8),
            key=lambda k: hypot(
                1130 + 1.4 * island.SITES[k][0] - x, 467 + 1.4 * island.SITES[k][1] - y
            ),
        )
        a, b, _, _ = island.SITES[i]
        if hypot(1130 + 1.4 * a - x, 467 + 1.4 * b - y) > 60:
            return False
        g.destination = i if g.destination != i else None
        return True
