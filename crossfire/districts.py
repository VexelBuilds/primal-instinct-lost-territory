"""Eight walk-in districts. Local architectural dimensions and colliders are
built together, so wall gaps, pillars, furnishings and doorways share a plan.
x,z are ground coordinates, y is height above each district's foundation.
"""

from math import atan2, cos, hypot, pi, sin
from random import Random

from PIL import ImageFilter

from island import SITES, ground

__all__ = ["SITES", "SPECS", "ImageFilter", "ceiling", "scenes", "solids"]

# Width and depth measured to shell centreline, half-width of each entrance,
# eave height, exterior, stripe, floor, roof, finish, roof type and lamp colour.
SPECS = (
    (9.7, 6.8, 3.0, 5.1, "557580", "f6a62c", "757d78", "424f59", 6, "shed", "b4edff"),
    (9.8, 5.2, 2.1, 4.3, "d1ccaf", "1c7083", "897858", "417887", 0, "sail", "ffd698"),
    (6.5, 4.9, 1.7, 3.8, "ddd8c6", "bf3220", "838784", "98321e", 0, "pitch", "ffe099"),
    (8.4, 5.7, 1.8, 4.1, "815235", "5c754a", "976c48", "31584e", 5, "pitch", "ffac57"),
    (9.4, 6.6, 2.2, 5.2, "8f9188", "e57b2b", "69716e", "434a4c", 0, "shed", "83d9ff"),
    (9.3, 5.7, 1.9, 4.0, "d5d8cb", "117868", "7f9998", "e3e2d0", 6, "tent", "caecff"),
    (9.2, 5.6, 2.3, 4.25, "ba9567", "267469", "ba926e", "946638", 5, "tiki", "ffd37e"),
    (7.8, 6.0, 1.9, 4.1, "5a777c", "3aada6", "6a7a80", "374855", 6, "flat", "97e7ff"),
)
solids = []
scenes = []
DIR = (-1, 1)
IRON = "2d393f"
DARK = "192327"
STEEL = "667982"
GRAY = "abb9b8"
GOLD = "e5a42c"
WOOD = "805733"
PALE = "e6e1d1"
BLACK = "1b2221"
GREEN = "558948"
RED = "c43f28"
BLUE = "235b66"
GLASS = "214751"


def ceiling(x, z):
    for (a, b, y, _), (w, d, _, h, *_) in zip(SITES, SPECS):
        if abs(x - a) < w + 0.16 and abs(z - b) < d + 0.16:
            return y + h
    return 100.0


class Hall:
    def __init__(self, i):
        self.i = i
        self.x, self.z, self.y, self.label = SITES[i]
        self.parts = [[], [], []]
        self.rng = Random(8724 + i)
        self.solid_start = len(solids)
        (
            self.w,
            self.d,
            self.door,
            self.h,
            self.panel,
            self.trim,
            self.floor,
            self.roof,
            self.finish,
            self.style,
            self.lamp,
        ) = SPECS[i]
        self.hearths = []
        self.part_owners = {}
        self.build()
        self.contents()
        self.landmark()
        self.volumes = solids[self.solid_start :]

    def block(self, x, z, w, d, hi, lo=-0.35):
        solids.append(
            (self.x + x, self.z + z, w * 0.5, d * 0.5, 0.0, self.y + lo, self.y + hi)
        )

    def box(self, x, y, z, w, h, d, c, m=0, rx=0, ry=0, rz=0, shape=0, animate=0):
        self.parts[shape].append(
            (
                x,
                y,
                z,
                w,
                h,
                d,
                c,
                m,
                rx,
                ry,
                rz,
                animate,
                self.rng.uniform(0.962, 1.035),
            )
        )

    def cyl(self, x, y, z, w, h, c, m=0, rx=0, rz=0, animate=0):
        self.box(x, y, z, w, h, w, c, m, rx=rx, rz=rz, shape=1, animate=animate)

    def oval(self, x, y, z, w, h, d, c, m=0, rx=0, ry=0, rz=0):
        self.box(x, y, z, w, h, d, c, m, rx, ry, rz, shape=2)

    def bar(self, a, b, w, c, m=0, animate=0):
        x, y, z = a
        u, v, r = b
        run = hypot(u - x, r - z)
        self.box(
            (x + u) * 0.5,
            (y + v) * 0.5,
            (z + r) * 0.5,
            w,
            hypot(run, v - y),
            w,
            c,
            m,
            atan2(run, v - y),
            atan2(u - x, r - z),
            shape=1,
            animate=animate,
        )

    def sign(self, id, x, y, z, width, col, side=False):
        self.box(
            x,
            y,
            z,
            width,
            width * 0.135,
            0.088,
            col,
            20 + id,
            ry=pi * 0.5 if side else 0,
        )

    def potted(self, x, z):
        self.block(x, z, 0.66, 0.66, 0.86)
        self.cyl(x, 0.48, z, 0.7, 0.88, "926444", 5)
        self.cyl(x, 0.84, z, 0.774, 0.164, "d2b396")
        self.cyl(x, 0.925, z, 0.642, 0.035, "422e21")
        for j in range(16):
            a = j * 2.4
            r = self.rng.uniform(0.23, 0.62)
            high = self.rng.uniform(0.32, 1.04)
            self.oval(
                x + r * sin(a),
                0.9 + high * 0.5,
                z + r * cos(a),
                0.235,
                1.4 * high,
                0.068,
                self.rng.choice(["2d6323", "527532", "596b27", "739335"]),
                rx=atan2(r, high * 0.48),
                ry=a,
            )

    def build(self):
        i = self.i
        w, d, h = self.w, self.d, self.h
        a = self.door
        wood = i in (1, 3, 6)
        beam = "603e29" if wood else IRON
        b = self.box
        b(0, -0.114, 0, w * 2 + 2.28, 0.293, d * 2 + 2.3, self.floor, 5 if wood else 12)
        b(
            0,
            h + 0.102,
            0,
            2 * w + 1.4,
            0.204,
            2 * d + 1.32,
            "70533c" if wood else "708082",
            5 if wood else 6,
        )
        self.block(0, 0, 2 * w + 0.5, 2 * d + 0.5, h + 0.26, h)
        for s in DIR:
            # Solid lower panels and glazed or open windows, with steel uprights.
            for q in DIR:
                for side in (True, False):
                    outer, inner = (w, d) if side else (d, w)
                    gap = (1.62 if i != 0 else 2.23) if side else a
                    u = (gap + inner) * 0.5
                    n = inner - gap

                    def point(pos, k, s=s, outer=outer, q=q, side=side):
                        return (
                            (s * (outer + k), q * pos)
                            if side
                            else (q * pos, s * (outer + k))
                        )

                    def wall(
                        y,
                        height,
                        width,
                        t,
                        c,
                        mat=0,
                        off=0,
                        pos=u,
                        point=point,
                        side=side,
                    ):
                        x, z = point(pos, off)
                        b(x, y, z, width, height, t, c, mat, ry=pi * 0.5 if side else 0)

                    self.block(
                        *point(u, 0), 0.29 if side else n, n if side else 0.29, h
                    )
                    low = 0.98 if i != 5 else 1.55
                    high = h - 1.07
                    wall(low * 0.5, low, n, 0.19, self.panel, self.finish)
                    wall(
                        high + (h - high) * 0.5,
                        h - high,
                        n,
                        0.22,
                        self.panel,
                        self.finish,
                    )
                    wall(0.15, 0.22, n, 0.26, beam)
                    wall(low - 0.22, 0.25, n, 0.251, self.trim)
                    if i not in (3, 6):
                        wall(
                            (low + high) * 0.5,
                            high - low,
                            n,
                            0.10,
                            GLASS,
                            3 if i not in (0, 4) else 4,
                        )
                    else:
                        # Low timber railing in the lodge and resort.
                        wall(1.31, 0.086, n, 0.17, beam)
                        for j in range(10):
                            wall(
                                1.142,
                                0.33,
                                0.051,
                                0.056,
                                beam,
                                pos=gap + (j + 0.5) * n / 10,
                            )
                    for j in range(1 + round(n / 1.48)):
                        wall(
                            h * 0.5,
                            h,
                            0.13,
                            0.3,
                            beam,
                            pos=gap + j * n / round(n / 1.48),
                        )
                    for top in (low, high):
                        wall(top, 0.114, n, 0.34, beam)
                    wall(h - 0.145, 0.13, n, 0.29, self.trim)
                    if i in (0, 4):
                        wall(0.87, 1.55, 0.3, 0.411, GOLD, 2, pos=gap)
                    wall(h * 0.5, h, 0.22, 0.35, beam, pos=gap)
                    # Rigid lintel high enough for the orbit camera.
                    wall(h - 0.36, 0.72, gap + 0.02, 0.235, beam, pos=gap * 0.5)
            b(0, h - 0.43, s * (d + 0.207), 6.76, 0.944, 0.18, beam)
            self.sign(
                i, 0, h - 0.43, s * (d + 0.308), 6.67, self.trim if i != 0 else BLUE
            )
            b(0, h - 0.904, s * (d + 0.186), a * 1.85, 0.057, 0.356, self.lamp, 7)
            b(s * w, h - 0.784, 0, 0.23, 0.062, 2.85, self.lamp, 7)
            b(s * (w + 0.13), h - 0.35, 0, 0.071, 0.37, 1.75, "17804d")
            self.sign(8, s * (w + 0.202), h - 0.36, 0, 2.48, "246548", True)
            # Weathered canopies. Porches frame the front and back approaches.
            ext = 1.9 if wood else 1.34
            b(
                0,
                h + 0.01,
                s * (d + ext / 2),
                2 * w + 1.7,
                0.142,
                ext,
                self.roof,
                6,
                rx=s * 0.102,
            )
            b(0, h - 0.115, s * (d + ext), 2 * w + 1.73, 0.179, 0.122, beam)
            for q in DIR:
                x = q * (w - 0.18)
                self.block(x, s * (d + ext - 0.13), 0.265, 0.265, h)
                b(x, h * 0.5, s * (d + ext - 0.13), 0.22, h, 0.22, beam)
                self.bar(
                    (x, h - 0.92, s * (d + ext - 0.13)),
                    (x - q * 0.92, h - 0.17, s * (d + ext - 0.13)),
                    0.148,
                    beam,
                )
                b(
                    x,
                    0.28,
                    s * (d + ext - 0.13),
                    0.34,
                    0.52,
                    0.34,
                    GRAY if wood else self.trim,
                )
                if i in (2, 3, 6):
                    self.potted(q * (a + 1.01), s * (d + 0.69))
            for z in (-d * 0.57, 0, d * 0.57):
                x = s * w * 0.47
                b(x, h - 0.15, z, 2.43, 0.24, 0.5, beam)
                b(x, h - 0.295, z, 2.23, 0.077, 0.46, self.lamp, 7)
            b(s * (w - 0.41), h - 0.275, 0, 0.18, 0.436, 2 * d, beam)
        for z in (-d * 0.88, -d * 0.29, d * 0.29, d * 0.88):
            b(0, h - 0.14, z, w * 2, 0.27, 0.18, beam)
            for q in DIR:
                self.bar(
                    (q * (w - 0.24), h - 1.01, z),
                    (q * (w - 1.37), h - 0.16, z),
                    0.146,
                    beam,
                )
        # Pitched timber, shallow pitched steel, segmented canvas, or flat deck.
        if self.style not in ("flat", "sail"):
            rise = {"pitch": 0.465, "tent": 0.323, "shed": 0.169, "tiki": 0.50}[
                self.style
            ]
            span = d + 1.07
            for s in DIR:
                top = h + 0.26 + span * rise * 0.5
                b(
                    0,
                    top,
                    s * span * 0.5,
                    2 * w + 2,
                    0.21,
                    span * hypot(1, rise),
                    self.roof,
                    5 if self.style == "tiki" else 6,
                    rx=s * atan2(rise, 1),
                )
                for q in DIR:
                    x = q * (w + 0.02)
                    for j in range(9):
                        length = span * (1.0 - (j + 0.4) / 9.0)
                        b(
                            x,
                            h + 0.224 + rise * span * (j + 0.5) / 9.0,
                            s * 0.5 * length,
                            0.114,
                            rise * span / 9 + 0.014,
                            length,
                            self.panel,
                            5,
                        )
                    self.bar(
                        (x + q, h + 0.29 + span * rise, 0),
                        (x + q, h + 0.26, s * span),
                        0.237,
                        beam,
                    )
                for j in range(-5, 6):
                    x = j * w / 5
                    self.bar(
                        (x, h + 0.39 + span * rise, 0),
                        (x, h + 0.37, s * span),
                        0.076,
                        beam if self.style != "tent" else GRAY,
                    )
            self.bar(
                (-w - 1.16, h + 0.36 + span * rise, 0),
                (w + 1.16, h + 0.36 + span * rise, 0),
                0.26,
                beam,
            )
        else:
            b(0, h + 0.26, 0, 2 * w + 1.74, 0.16, 2 * d + 1.75, self.roof, 6)
        # Vegetation creeping down from the fascia and loose leaves.
        for k in range(15):
            x = self.rng.choice(DIR) * self.rng.uniform(a + 0.7, w + 0.5)
            z = self.rng.choice(DIR) * (d + ext + 0.115)
            y = h
            for j in range(self.rng.randint(4, 14)):
                x += self.rng.uniform(-0.08, 0.08)
                y -= 0.105
                self.oval(
                    x,
                    y,
                    z,
                    0.129,
                    0.258,
                    0.049,
                    self.rng.choice(["395525", "345228", "53662d", "606a2e"]),
                    rz=0.66 * (-1) ** j,
                )
        for j in range(42):
            b(
                self.rng.uniform(-w, w),
                0.038,
                self.rng.choice(DIR) * (d + self.rng.uniform(-0.99, 1.0)),
                0.067,
                0.006,
                0.136,
                self.rng.choice(["8d7133", "766c32", "4c5b30"]),
                ry=self.rng.uniform(0, 6),
            )

    def hearth(self, x, z):
        """A recessed firebox, rough-cut masonry and a bed of burning oak."""
        self.block(x, z, 2.83, 1.32, self.h)
        self.hearths.append(solids[-1])
        start = list(map(len, self.parts))
        # Keep the original 16 tint/height draws for the rest of the lodge.
        room_rng = self.rng
        for _ in range(16):
            room_rng.random()
        rng = self.rng = Random(3201 + int(x * 10))
        b = self.box
        stones = ("776959", "998c79", "6b675e", "807565", "a2927b", "8c8174")
        # Dark recessed joints behind the stone faces.
        b(x, 0.78, z - 0.42, 2.68, 1.56, 0.34, "211912")
        b(x, 0.083, z, 2.81, 0.166, 1.32, "61594f", 15)
        b(x, 1.49, z, 2.76, 0.223, 1.26, "958472", 15)
        for side in DIR:
            u = x + side * 1.13
            b(u, 0.77, z, 0.43, 1.24, 1.12, "372c25")
            for j in range(5):
                b(
                    u,
                    0.287 + 0.244 * j,
                    z,
                    rng.uniform(0.47, 0.52),
                    0.232,
                    rng.uniform(1.18, 1.27),
                    rng.choice(stones),
                    15,
                    rz=rng.uniform(-0.021, 0.021),
                )
            b(u, 1.345, z + 0.59, 0.25, 0.43, 0.23, "51321e", 5, rx=0.36)
            b(u, 1.643, z + 0.696, 0.128, 0.265, 0.057, IRON)
            self.cyl(u, 1.65, z + 0.732, 0.064, 0.04, "887459", rx=pi / 2)
        b(x, 1.66, z, 3.0, 0.217, 1.398, "73432a", 5)
        b(x, 1.79, z, 3.05, 0.067, 1.45, "935432")
        b(x, 2.95, z - 0.1, 2.48, 2.3, 0.982, "372f2c")
        for j in range(8):
            edge = -1.275
            count = 4 + j % 2
            for i in range(count):
                end = (
                    1.275
                    if i == count - 1
                    else -1.275 + (i + 1) * 2.55 / count + rng.uniform(-0.16, 0.16)
                )
                b(
                    x + (edge + end) / 2,
                    1.959 + 0.286 * j,
                    z,
                    end - edge - 0.012,
                    0.274,
                    rng.uniform(1.064, 1.164),
                    rng.choice(stones),
                    15,
                )
                edge = end
        self.sign(12, x, 2.31, z + 0.607, 2.54, "5a3929")
        for side in DIR:
            u = x + side * 0.5
            b(u, 0.24, z + 0.14, 0.061, 0.15, 0.735, DARK)
            self.bar((u, 0.17, z + 0.49), (u, 0.57, z + 0.56), 0.06, IRON)
            self.oval(u, 0.586, z + 0.56, 0.098, 0.098, 0.098, IRON)
        for j in range(29):
            self.oval(
                x + rng.uniform(-0.77, 0.77),
                rng.uniform(0.185, 0.231),
                z + rng.uniform(0, 0.49),
                rng.uniform(0.083, 0.21),
                0.091,
                rng.uniform(0.09, 0.22),
                "451f11",
                14,
            )
        self.bar(
            (x - 0.69, 0.325, z + 0.39), (x + 0.58, 0.349, z + 0.375), 0.168, DARK, 14
        )
        self.bar(
            (x - 0.48, 0.492, z + 0.43), (x + 0.71, 0.36, z + 0.134), 0.175, DARK, 14
        )
        self.bar(
            (x + 0.36, 0.526, z + 0.406), (x - 0.61, 0.315, z + 0.031), 0.143, DARK, 14
        )
        # The rear flame bed and smaller foreground tongues move independently.
        b(x, 0.788, z + 0.072, 1.776, 1.18, 0.008, "ffffff", 13)
        b(x, 0.551, z + 0.469, 1.53, 0.652, 0.008, "ffffff", 16)
        self.rng = room_rng
        # The top course meets the roof. Remove it along with its own chimney.
        for batch, offset in zip(self.parts, start):
            for part in batch[offset:]:
                self.part_owners[part] = self.hearths[-1]

    def contents(self):
        b = self.box
        i = self.i
        w, d, h = self.w, self.d, self.h
        # Entrance inlays and trim on the loading and assembly halls.
        for k in DIR:
            if i in (0, 4, 5, 7):
                b(
                    k * (self.door - 0.36),
                    0.037,
                    0,
                    0.121,
                    0.006,
                    d * 2 + 0.42,
                    GOLD if i in (0, 4) else self.trim,
                )
                b(
                    0,
                    0.037,
                    k * (d - 0.18),
                    2 * self.door,
                    0.008,
                    0.28,
                    GOLD if i in (0, 4) else GRAY,
                    2 if i in (0, 4) else 0,
                )
            if i in (3, 6):
                # Woven mats and trim below the centre of each timber roof.
                b(
                    0,
                    0.039,
                    k * 2.89,
                    3.41,
                    0.01,
                    2.46,
                    "954527" if i == 3 else "26675f",
                    5,
                )
                for s in DIR:
                    b(0, 0.046, k * 2.89 + s * 1.08, 3.32, 0.009, 0.071, "d2b77b")
                    b(s * 1.51, 0.046, k * 2.89, 0.057, 0.009, 2.19, "d2b77b")
            if i in (1, 2, 3, 6):
                # Warm pendant lantern over the covered approaches.
                self.cyl(0, h - 0.21, k * d * 0.45, 0.025, 0.43, IRON)
                self.cyl(0, h - 0.48, k * d * 0.45, 0.411, 0.276, "ffca66", 7)
                self.cyl(0, h - 0.35, k * d * 0.45, 0.496, 0.097, IRON)
                self.cyl(0, h - 0.64, k * d * 0.45, 0.444, 0.049, IRON)
            if i == 5:
                for q in DIR:
                    for dw, dh in ((1.41, 0.45), (0.45, 1.41)):
                        b(5.86 * k, 2.11, q * (d + 0.22), dw, dh, 0.11, self.trim)
                    b(5.86 * k, 2.11, q * (d + 0.174), 1.78, 1.78, 0.058, PALE)
            if i == 0:
                # Wall-mount impact wrenches, red rolling tool cabinets and steel wheels.
                for s in DIR:
                    x, z = 6.58 * k, s * 4.84
                    self.block(x, z, 3.62, 1.14, 1.28)
                    b(x, 0.65, z, 3.62, 1.17, 1.06, "b82e1d")
                    b(x, 1.27, z, 3.77, 0.101, 1.15, STEEL, 12)
                    for m in range(2):
                        cx = x + (m - 0.5) * 1.76
                        for n in range(5):
                            b(
                                cx,
                                0.229 + n * 0.21,
                                z - 0.53 * s,
                                1.69,
                                0.044,
                                0.072,
                                IRON,
                            )
                            b(
                                cx,
                                0.261 + n * 0.21,
                                z - 0.57 * s,
                                1.42,
                                0.028,
                                0.037,
                                GRAY,
                            )
                        self.cyl(cx, 1.47, z, 0.16, 0.29, RED if m == 0 else GOLD)
                        self.cyl(cx, 1.621, z, 0.104, 0.045, STEEL)
                    self.block(4.4 * k, 2.88 * s, 1.0, 1.0, 1.4)
                    for j in range(4):
                        self.cyl(
                            4.4 * k,
                            0.192 + j * 0.326,
                            2.88 * s,
                            0.98,
                            0.299,
                            "1b2427",
                            6,
                        )
                    self.cyl(4.4 * k, 1.331, 2.88 * s, 0.66, 0.047, STEEL)
                    self.cyl(4.4 * k, 1.363, 2.88 * s, 0.42, 0.052, IRON)
                    b(3.39 * k, h * 0.48, 4.55 * s, 0.32, h * 0.97, 0.46, STEEL)
                    b(3.39 * k, 1.46, 4.55 * s, 0.379, 0.74, 0.53, GOLD, 2)
                    self.block(3.39 * k, 4.55 * s, 0.38, 0.52, h)
                    b(0, h - 0.25, 4.55 * s, 6.76, 0.28, 0.29, GOLD, 2)
                    self.sign(9, x, 3.31, s * (d - 0.231), 3.42, BLUE)
                # Canopied fuel island.
                x = 11.69 * k
                b(x, 3.72, 0, 2.45, 0.246, 5.61, "16665e")
                b(x, 3.57, 0, 2.44, 0.083, 5.58, GOLD)
                for s in DIR:
                    z = s * 2.24
                    self.block(x, z, 0.99, 0.92, 3.75)
                    b(x, 1.78, z, 0.19, 3.52, 0.22, IRON)
                    b(x, 0.53, z, 0.94, 1.06, 0.74, RED)
                    b(x, 1.44, z, 0.93, 0.79, 0.734, PALE)
                    b(x, 1.511, z, 0.944, 0.299, 0.538, BLACK)
                    for m in range(4):
                        b(
                            x,
                            1.52,
                            z + 0.088 * m - 0.132,
                            0.955,
                            0.143,
                            0.052,
                            "7aca9b",
                            7,
                        )
                    self.bar((x, 1.68, z - 0.41), (x, 0.42, z - 0.62), 0.044, BLACK)
            elif i == 1:
                # Rows of seats, mounted departure boards and cargo pallets.
                for s in DIR:
                    z = s * 3.17
                    self.block(5.36 * k, z, 4.58, 1.0, 1.09)
                    b(5.36 * k, 0.337, z, 4.61, 0.112, 0.344, STEEL)
                    for m in range(5):
                        x = 5.36 * k + (m - 2) * 0.91
                        b(x, 0.526, z, 0.82, 0.185, 0.76, BLUE)
                        b(
                            x,
                            0.841,
                            z + s * 0.373,
                            0.82,
                            0.743,
                            0.134,
                            BLUE,
                            rx=s * 0.15,
                        )
                        b(x - 0.427, 0.555, z, 0.046, 0.44, 0.66, STEEL)
                        b(x, 0.24, z, 0.15, 0.423, 0.561, IRON)
                    self.sign(10, 5 * k, h - 0.784, s * (d - 0.23), 3.73, BLUE)
                    self.block(k * 8.64, s * 3.18, 1.18, 1.23, 1.55)
                    for m in range(2):
                        b(
                            k * 8.64,
                            0.402 + 0.74 * m,
                            s * 3.18,
                            1.16,
                            0.71,
                            1.18,
                            WOOD,
                            5,
                        )
                        for j in DIR:
                            b(
                                k * 8.64 + 0.31 * j,
                                0.402 + 0.74 * m,
                                s * 3.18,
                                0.068,
                                0.75,
                                1.211,
                                IRON,
                            )
            elif i in (3, 6):
                # The lodge has a stone fireplace and framed timber mantle.
                z = -3.66
                if i == 3:
                    self.hearth(4.92 * k, z)
                else:
                    x = 5.18 * k
                    self.block(x, z, 4.04, 1.34, 1.16)
                    b(x, 0.63, z, 4.04, 1.2, 1.31, "8d5d34", 6)
                    b(x, 1.22, z, 4.23, 0.134, 1.42, "c2b099")
                    for j in range(5):
                        self.cyl(x - 0.72 + j * 0.32, 1.394, z, 0.15, 0.23, PALE)
                    self.sign(15, x, 2.69, z, 3.42, "1c6d63")
                    for s in DIR:
                        self.cyl(x + 1.42 * s, 3.42, z, 0.026, 1.49, IRON)
                x = 5 * k
                z = 3.24
                self.block(x, z, 3.9, 1.52, 1.04)
                b(x, 0.368, z, 3.82, 0.606, 1.33, WOOD, 5)
                for j in range(3):
                    b(x + (j - 1) * 1.16, 0.661, z, 1.12, 0.313, 1.046, "d0c2a0")
                    b(
                        x + (j - 1) * 1.16,
                        0.991,
                        z + 0.49,
                        1.12,
                        0.86,
                        0.314,
                        "bb9461",
                        rx=0.136,
                    )
                for s in DIR:
                    b(x + s * 1.75, 0.66, z, 0.31, 0.65, 1.46, WOOD)
                    b(
                        x + s * 1.36,
                        0.94,
                        z - 0.14,
                        0.393,
                        0.573,
                        0.531,
                        self.trim,
                        rz=s * 0.34,
                    )
                self.potted(k * (w - 0.89), -d + 0.97)
                self.potted(k * (w - 0.92), d - 0.95)
            elif i == 4:
                for s in DIR:
                    x, z = 5.94 * k, 3.84 * s
                    self.block(x, z, 3.31, 3.31, 2.52)
                    self.cyl(x, 0.384, z, 3.29, 0.69, STEEL, 6)
                    self.cyl(x, 1.21, z, 2.9, 1.11, "236a75", 6)
                    self.cyl(x, 1.85, z, 2.99, 0.25, GOLD, 2)
                    self.cyl(x, 2.17, z, 2.61, 0.41, IRON)
                    self.cyl(x, 2.43, z, 2.13, 0.176, GRAY)
                    self.cyl(x, 3.93, z, 0.85, 2.994, STEEL)
                    for n in range(14):
                        self.cyl(
                            x + 1.43 * sin(n * pi / 7),
                            2.024,
                            z + 1.43 * cos(n * pi / 7),
                            0.105,
                            0.159,
                            GRAY,
                        )
                    self.bar((x, 1.32, z), (w * k, 1.32, z), 0.72, "ad4422")
                    self.block(7.86 * k, z, 3.12, 0.74, 1.68)
                    self.sign(13, x, 3.63, s * (d - 0.231), 4.38, RED)
            elif i == 5:
                for s in DIR:
                    for j in range(3):
                        x, z = k * (3.02 + j * 2.19), 3.57 * s
                        self.block(x, z, 1.25, 2.71, 1.0)
                        b(x, 0.623, z, 1.21, 0.183, 2.7, STEEL)
                        b(x, 0.729, z, 1.18, 0.152, 2.63, PALE)
                        b(x, 0.848, z - s * 0.282, 1.18, 0.136, 1.87, "6ca3a2")
                        b(x, 0.947, z + s * 0.978, 1.05, 0.232, 0.53, PALE, rx=0.28 * s)
                        for q in DIR:
                            for p in DIR:
                                self.cyl(
                                    x + q * 0.527,
                                    0.517,
                                    z + p * 1.219,
                                    0.074,
                                    0.938,
                                    STEEL,
                                )
                                self.cyl(
                                    x + q * 0.527,
                                    0.171,
                                    z + p * 1.219,
                                    0.21,
                                    0.084,
                                    BLACK,
                                    rz=pi / 2,
                                )
                            self.bar(
                                (x - 0.54, 0.97, z + q * 1.22),
                                (x + 0.54, 0.97, z + q * 1.22),
                                0.078,
                                GRAY,
                            )
                        self.cyl(x + 0.54, 1.4, z + s * 1.19, 0.048, 2.64, STEEL)
                        b(
                            x + 0.433,
                            2.148,
                            z + s * 1.19,
                            0.204,
                            0.381,
                            0.117,
                            "a2dec5",
                            3,
                        )
                self.sign(14, 0, 3.39, k * (d - 0.229), 4.19, self.trim)
            else:
                # Coast guard charts and climate instruments in meteorology.
                for s in DIR:
                    x, z = 4.12 * k, s * (d - 1.32)
                    self.block(x, z, 3.61, 1.204, 1.25)
                    b(x, 0.563, z, 3.53, 1.062, 1.18, BLUE if i == 7 else WOOD, 6)
                    b(x, 1.11, z, 3.64, 0.129, 1.23, STEEL)
                    for j in DIR:
                        xx = x + 0.74 * j
                        b(xx, 1.39, z, 0.216, 0.64, 0.14, IRON)
                        b(xx, 1.91, z, 1.4, 1.12, 0.15, BLACK)
                        b(xx, 1.91, z - 0.085 * s, 1.304, 1.019, 0.046, "44dfab", 9)
                        b(xx, 1.21, z - 0.37 * s, 1.04, 0.056, 0.28, IRON, 6)
                        for l in range(4):
                            b(
                                xx + 0.33,
                                1.42 + l * 0.13,
                                z - 0.131 * s,
                                0.28,
                                0.026,
                                0.03,
                                "ffd17a",
                                7,
                            )
                    if i == 7:
                        self.block(6.991 * k, z, 1.048, 1.36, 3.18)
                        b(6.99 * k, 1.559, z, 0.96, 3.11, 1.19, IRON, 6)
                        for j in range(12):
                            b(6.99 * k, 0.51 + j * 0.181, z, 0.91, 0.14, 1.21, STEEL)
                            b(
                                6.866 * k,
                                0.51 + j * 0.181,
                                z,
                                0.257,
                                0.045,
                                1.25,
                                "5affab",
                                7 if j % 4 else 8,
                            )
                    else:
                        self.sign(11, x, h - 0.62, s * (d - 0.244), 3.81, BLUE)

    def landmark(self):
        i = self.i
        b = self.box
        h = self.h
        if i == 1:
            for s in DIR:
                b(0, h + 1.34, s * 3.57, 21.54, 0.19, 7.39, PALE, rx=-s * 0.258)
                self.bar(
                    (-10.8, h + 2.33, s * 7.12), (10.8, h + 2.33, s * 7.12), 0.187, BLUE
                )
                for j in range(-3, 4):
                    self.bar(
                        (j * 3.42, h + 0.27, s * 4.97),
                        (j * 3.42, h + 2.04, s * 5.18),
                        0.129,
                        STEEL,
                    )

            # A landing stage follows the graded coastline, then levels out.
            def deck(x):
                return max(0.078, ground(self.x + x, self.z)) - self.y

            for j in range(96):
                x = 10.713 + j * 0.32
                b(
                    x,
                    deck(x) - 0.011,
                    0,
                    0.315,
                    0.133,
                    4.26,
                    "8e6843",
                    5,
                    rz=atan2(deck(x + 0.16) - deck(x - 0.16), 0.32),
                )
            for s in DIR:
                z = s * 1.97
                for j in range(13):
                    x = 11 + j * 2.48
                    y = deck(x)
                    self.cyl(x, y - 0.42, z, 0.236, 3.31, "5a442e", 6)
                    self.cyl(x, y + 1.18, z, 0.257, 0.16, GOLD)
                    self.block(x, z, 0.24, 0.24, 3.6, -5.0)
                    if j < 12:
                        end = deck(x + 2.48)
                        for level in (-0.09, 0.68):
                            self.bar(
                                (x, y + level, z),
                                (x + 2.48, end + level, z),
                                0.124 if level < 0 else 0.046,
                                STEEL,
                            )
                    if j in (4, 8, 12):
                        self.cyl(
                            x, y + 1.39, z, 0.167, 0.326, RED if s > 0 else "3adf98", 8
                        )
                        self.cyl(x, y + 1.57, z, 0.217, 0.071, BLACK)
                x = 26.0
                self.cyl(x, deck(x) + 1.97, z, 0.19, 3.98, STEEL)
            self.sign(10, 26, deck(26) + 3.611, 0, 4.21, BLUE, True)
        elif i == 2:
            # Alternating bands lead to the rotating Fresnel lens and gallery.
            for j in range(7):
                self.cyl(
                    0,
                    h + 1.12 + 2.18 * j,
                    0,
                    5.46 - 0.298 * j,
                    2.27,
                    PALE if j % 2 == 0 else "c63522",
                    6,
                )
                for s in DIR:
                    b(
                        0,
                        h + 1.18 + j * 2.18,
                        s * (2.68 - 0.149 * j),
                        0.647,
                        1.009,
                        0.18,
                        IRON,
                    )
                    b(
                        0,
                        h + 1.18 + j * 2.18,
                        s * (2.78 - 0.149 * j),
                        0.479,
                        0.839,
                        0.069,
                        "eeb85c",
                        7,
                    )
            y = h + 15.37
            self.cyl(0, y, 0, 5.26, 0.368, IRON)
            for j in range(16):
                a = j * pi / 8
                self.cyl(2.47 * sin(a), y + 0.66, 2.47 * cos(a), 0.067, 1.21, IRON)
                self.bar(
                    (2.47 * sin(a), y + 1.234, 2.47 * cos(a)),
                    (2.47 * sin(a + pi / 8), y + 1.234, 2.47 * cos(a + pi / 8)),
                    0.076,
                    IRON,
                )
                if j % 2 == 0:
                    self.cyl(1.47 * sin(a), y + 1.47, 1.47 * cos(a), 0.119, 2.85, IRON)
            self.cyl(0, y + 1.41, 0, 1.92, 2.39, "ffb43a", 7)
            self.cyl(0, y + 1.57, 1.1, 1.11, 0.488, "ffffa4", 7, rx=pi * 0.5, animate=2)
            self.cyl(0, y + 1.57, -0.88, 2.12, 0.38, IRON, rx=pi * 0.5, animate=2)
            self.cyl(0, y + 2.79, 0, 3.95, 0.24, IRON)
            for j in range(8):
                self.cyl(0, y + 2.97 + j * 0.145, 0, 3.91 - 0.42 * j, 0.17, RED)
            self.cyl(0, y + 4.41, 0, 0.106, 2.19, IRON)
            self.cyl(0, y + 5.56, 0, 0.193, 0.326, RED, 8)
        elif i == 7:
            # Rotating parabolic receiver. Ring struts, support truss, feed horn.
            self.cyl(0, h + 1.84, 0, 1.31, 3.29, IRON)
            for s in DIR:
                for q in DIR:
                    self.bar(
                        (4.0 * s, h + 0.33, 4.0 * q), (0, h + 3.43, 0), 0.292, STEEL
                    )
            y = h + 3.7

            def bowl(r, a):
                u, v = sin(a) * r, cos(a) * r
                depth = 0.081 * r * r
                return u, y + 0.707 * (depth - v), 0.707 * (depth + v)

            for j in range(20):
                a = j * pi / 10
                for m in range(1, 6):
                    p = bowl(m, a)
                    self.bar(bowl(m - 1, a), p, 0.113, GRAY, animate=1)
                    self.bar(
                        p,
                        bowl(m, a + pi / 10),
                        0.124 if m == 5 else 0.071,
                        PALE,
                        animate=1,
                    )
                    b(
                        *bowl(m - 0.49, a + pi / 20),
                        0.312 * (m - 0.51),
                        0.044,
                        hypot(1.0, 0.162 * (m - 0.5)),
                        GRAY,
                        4,
                        animate=3,
                    )
                if j % 5 == 0:
                    self.bar(bowl(5, a), (0, y + 3.75, 3.75), 0.106, STEEL, animate=1)
            self.cyl(0, y + 3.81, 3.81, 0.924, 0.72, RED, rx=0.785, animate=1)
            self.cyl(0, y + 4.08, 4.08, 0.381, 0.31, "ff4231", 8, rx=0.785, animate=1)
        elif i == 4:
            for s in DIR:
                x = 6.97 * s
                for z in (-3.38, 3.38):
                    self.cyl(x, h + 4.16, z, 1.69, 8.3, STEEL, 6)
                    for j in range(3):
                        self.cyl(x, h + 7.84 - 1.35 * j, z, 1.741, 0.68, "ae3826")
                    self.cyl(x, h + 8.31, z, 1.76, 0.228, IRON)
                    self.cyl(x, h + 8.43, z, 1.53, 0.022, BLACK)
                    self.cyl(x + 0.75, h + 8.57, z, 0.158, 0.296, RED, 8)
        elif i == 5:
            for s in DIR:
                x = 6.45 * s
                self.cyl(x, h + 2.67, 0, 0.141, 5.2, IRON)
                b(x, h + 4.1, 0, 3.99, 3.39, 0.21, self.trim)
                b(x, h + 4.1, 0, 0.773, 2.79, 0.26, PALE)
                b(x, h + 4.1, 0, 2.79, 0.773, 0.26, PALE)
        elif i in (3, 6):
            self.cyl(0, h + 4.36, 0, 0.231, 4.9, WOOD)
            b(1.06, h + 5.99, 0, 2.07, 0.92, 0.036, self.trim, 5)
            b(1.06, h + 5.989, 0, 2.1, 0.147, 0.04, "e6c379")
            for s in DIR:
                self.bar((0, h + 6.52, 0), (s * 2.85, h + 3.25, 0), 0.138, WOOD)
            self.cyl(0, h + 6.81, 0, 0.25, 0.34, "f3a322", 8)
        elif i == 0:
            for s in DIR:
                for x in (-6.0, -2.0, 2.0, 6.0):
                    b(
                        x,
                        h + 1.36,
                        s * 3.51,
                        3.76,
                        0.12,
                        4.52,
                        "193a51",
                        3,
                        rx=s * 0.169,
                    )
                    for j in range(-2, 3):
                        b(
                            x + 0.914 * j,
                            h + 1.445,
                            s * 3.51,
                            0.054,
                            0.059,
                            4.49,
                            GRAY,
                            rx=s * 0.169,
                        )


scenes = [Hall(j) for j in range(len(SITES))]
