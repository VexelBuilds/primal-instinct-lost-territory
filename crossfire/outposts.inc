"""Instanced construction kit for the four stations, tunnel, river and airlift."""

import expansion


def _build_apex_stations():
    rng = np.random.default_rng(7476)
    labels = Image.new("L", (1024, 2048))
    brush = ImageDraw.Draw(labels)
    for i, s in enumerate(
        (
            "02    /    VISITOR CENTRE",
            "01    /    RAPTOR PEN",
            "04    /    GENETICS LAB",
            "05    /    EVAC CAMP",
            "06    /    HELIPORT",
            "MAINTENANCE     T-03",
            "DANGER    HIGH VOLTAGE",
            "RESEARCH     /     07",
            "ISLAND   FIELD   GUIDE",
            "WEST     /     LAB",
            "EAST    /    LODGE",
            "NORTH   CROSSING",
            "EMERGENCY   POWER",
            "QUARRY    AIR    3",
            "FIELD   HOSPITAL",
            "COLD   STORAGE",
        )
    ):
        try:
            f = ImageFont.truetype(
                "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", 92
            )
        except OSError:
            f = ImageFont.load_default(size=60)
        if brush.textlength(s, font=f) > 950:
            f = f.font_variant(size=int(f.size * 950 / brush.textlength(s, font=f)))
        brush.rounded_rectangle(
            (8, 128 * i + 8, 1014, 128 * i + 119), radius=7, outline=255, width=4
        )
        brush.text((512, 128 * i + 71), s, font=f, anchor="mm", fill=255)
    decal = tex2(labels)
    prog = ctx.program(
        vertex_shader=shader("outpost_v"), fragment_shader=shader("outpost_f")
    )
    groups = [[], [], []]
    motion = 0
    off = np.zeros(3)
    ident = np.eye(3)

    def batch(x, y, z, w, h, d, c, m=0, axis=ident, shape=0):
        rgb = tuple(k / 255 for k in bytes.fromhex(c))
        groups[shape].append(
            [
                *(off + [x, y, z]),
                *(axis * [w, h, d]).T.flat,
                *rgb,
                m,
                rng.uniform(0.92, 1.07),
                motion,
            ]
        )

    def box(x, y, z, w, h, d, c, m=0, ax=0, ay=0, az=0):
        a = (Y(ay) @ X(ax) @ Z(az))[:3, :3] if ax or ay or az else ident
        batch(x, y, z, w, h, d, c, m, a)

    def egg(x, y, z, w, h, d, c, m=0, az=0):
        batch(x, y, z, w, h, d, c, m, Z(az)[:3, :3], 2)

    def rod(a, b, r, c, m=0):
        a, b = np.array(a), np.array(b)
        j = unit(b - a)
        k = unit(np.cross(j, [0, 0, 1] if abs(j[2]) < 0.92 else [1, 0, 0]))
        i = np.cross(j, k)
        batch(
            *((a + b) / 2),
            r,
            np.linalg.norm(b - a),
            r,
            c,
            m,
            np.column_stack((i, j, k)),
            1,
        )

    charcoal = "273034"
    steel = "536167"
    gray = "a2acab"
    wall = "b5b2a3"
    gold = "eba02b"
    green = "697754"
    white = "efe9d6"
    glass = "243b47"
    red = "b23924"
    teal = "0c6373"
    brown = "805938"
    dirt = "574637"

    def sign(i, x, y, z, w, turn=0, c="113843"):
        box(x, y, z, w, w / 7.7, 0.084, c, 20 + i, ay=turn)

    def boxload(x, y, z, w=1.3, h=0.89, d=1.0, c="61513c"):
        box(x, y + h * 0.5, z, w, h, d, c, 6)
        for side in (-1, 1):
            box(
                x + w * 0.28 * side, y + h * 0.5, z, 0.075, h + 0.04, d + 0.05, charcoal
            )
            box(
                x,
                y + h * 0.48 + side * (h - 0.1) * 0.51,
                z,
                w + 0.06,
                0.083,
                d + 0.04,
                steel,
            )
        box(x, y + h * 0.5, z, 0.39, 0.126, d + 0.057, white)

    def console(x, z, c):
        box(x, 0.48, z, 1.92, 0.93, 0.68, steel, 6)
        box(x, 0.93, z, 2.06, 0.097, 0.79, c)
        box(x, 1.22, z, 0.08, 0.55, 0.1, charcoal)
        box(x, 1.45, z, 0.96, 0.54, 0.12, charcoal, ax=-0.17)
        box(x, 1.45, z + 0.07, 0.89, 0.46, 0.011, "113038", 0, ax=-0.17)
        for i in range(6):
            box(
                x - 0.288 + rng.uniform(-0.04, 0.05),
                1.32 + i * 0.052,
                z + 0.061 + i * 0.009,
                rng.uniform(0.1, 0.26),
                0.015,
                0.013,
                "77fcbe",
                7,
            )
        for j in range(7):
            high = 0.062 + 0.171 * (0.51 + 0.49 * sin(j * 1.36))
            box(
                x + 0.074 + j * 0.044,
                1.332 + high * 0.5,
                z + 0.058 + high * 0.085,
                0.026,
                high,
                0.019,
                "4eb890",
                7,
                ax=-0.17,
            )
        for j in range(4):
            box(
                x + 0.588, 0.293 + j * 0.097, z + 0.37, 0.096, 0.032, 0.021, "d9792d", 8
            )
        for j in (-1, 1):
            rod(
                (x + 0.68 * j, 1.04, z + 0.16),
                (x + 0.68 * j, 1.38, z + 0.16),
                0.102,
                gray,
            )
            rod(
                (x + 0.68 * j, 1.38, z + 0.16),
                (x + 0.68 * j, 1.431, z + 0.16),
                0.114,
                c,
            )
        box(x, 0.995, z + 0.25, 0.72, 0.034, 0.21, charcoal, 9)
        for k in (-1, 1):
            box(x + 0.791 * k, 0.51, z, 0.28, 0.4, 0.705, charcoal, 6)

    def ivy(x, y, z, length):
        tip = np.array([x, y, z])
        for j in range(length):
            b = tip + [rng.uniform(-0.08, 0.08), -0.129, rng.uniform(-0.04, 0.04)]
            rod(tip, b, 0.021, "344325")
            leaf = rng.choice(["476331", "617638", "3a622f", "335121"])
            egg(
                *(b + [(1 if j % 2 else -1) * 0.065, 0, 0.04]),
                0.13,
                0.21,
                0.038,
                leaf,
                az=0.83 * (-1) ** j,
            )
            tip = b

    for i, (xx, zz, w, h, base) in enumerate(expansion.PADS):
        off = np.array([xx, base, zz])
        if i in (0, 2):
            lab = i == 2
            trim = teal if lab else "9a4429"
            panel = "a8b4ae" if lab else "735037"
            box(0, -0.106, 0, 14.8, 0.28, 10.79, "696b64", 9 if lab else 5)
            for k in (-1, 1):
                # Three-metre wide open doorways on all four sides.
                for a in (-1, 1):
                    for y, height, c, m in (
                        (0.61, 1.22, panel, 6 if lab else 5),
                        (2.12, 1.8, glass, 3),
                        (3.49, 0.94, panel, 6 if lab else 5),
                        (0.91, 0.3, trim, 0),
                        (3.8, 0.2, trim, 0),
                    ):
                        box(
                            k * 4.06,
                            y,
                            a * 4.86,
                            5.16,
                            height,
                            0.32 if c == trim else 0.21,
                            c,
                            m,
                        )
                        box(
                            k * 6.60,
                            y,
                            a * 3.29,
                            0.32 if c == trim else 0.21,
                            height,
                            3.32,
                            c,
                            m,
                        )
                    for e in (1.45, 2.72, 4.0, 5.25, 6.56):
                        box(k * e, 2.0, a * 4.86, 0.118, 4.0, 0.38, steel)
                    for e in (1.61, 3.25):
                        box(k * 6.6, 2.0, a * e, 0.36, 4.0, 0.13, steel)
                    box(k * 5.96, 4.57, a * 4.93, 0.18, 0.972, 0.18, gray)
                    rod(
                        (6.63 * k, 2.91, 4.86 * a),
                        (7.52 * k, 4.06, 4.86 * a),
                        0.123,
                        steel,
                    )
                box(0, 3.81, k * 4.84, 13.46, 0.57, 0.45, trim)
                box(k * 6.61, 3.81, 0, 0.49, 0.57, 10.04, trim)
                sign(i, 0, 3.5, k * 5.16, 5.04, 0, trim)
                sign(i, k * 6.94, 3.48, 0, 4.21, pi / 2, trim)
                box(0, 3.07, k * 4.86, 2.75, 0.061, 0.221, "a9ecec", 7)
                rod((k * 5.66, 0.1, 3.85), (k * 5.66, 4.18, 3.85), 0.21, steel)
                box(k * 4.68, 0.49, 2.85, 1.09, 1.0, 2.47, panel, 6 if lab else 5)
                box(k * 4.68, 1.0, 2.85, 1.21, 0.083, 2.62, white)
                for j in range(6):
                    vial = (k * 4.68 + rng.uniform(-0.3, 0.3), 1.07, 2.0 + 0.285 * j)
                    if lab:
                        rod(vial, (vial[0], 1.38, vial[2]), 0.11, glass, 3)
                        rod(
                            (vial[0], 1.38, vial[2]),
                            (vial[0], 1.46, vial[2]),
                            0.113,
                            teal,
                        )
                    else:
                        box(*vial, 0.41, 0.053, 0.29, white, ay=rng.random())
                sign(15 if lab else 8, k * 4.62, 3.39, 4.64, 3.50)
                for e in (-3.0, 0.0, 3.0):
                    box(k * 3.17, 3.94, e, 2.02, 0.11, 0.52, steel)
                    box(k * 3.17, 3.86, e, 1.94, 0.03, 0.397, "9fcacb", 7)
                for e in range(10):
                    ivy(rng.uniform(-6.84, 6.84), 4.22, k * 5.68, rng.integers(3, 15))
            box(0, 4.16, 0, 15.46, 0.24, 11.43, charcoal)
            box(0, 4.31, 0, 15.66, 0.09, 11.66, trim)
            console(0, -2.0, trim)
            # Ventilation ducts and suspended service trays run the length
            # of each building. Window bars catch the glow of the work lamps.
            for k in (-1, 1):
                for j in (-1, 1):
                    x = 4.16 * k
                    for y in (1.235, 2.94):
                        box(x, y, 4.87 * j, 5.2, 0.078, 0.293, charcoal)
                    for y in (0.11, 1.15):
                        box(6.585 * k, y, 3.16 * j, 0.244, 0.075, 3.36, charcoal)
                if lab:
                    box(5.32 * k, 3.72, 0, 0.82, 0.58, 9.2, steel)
                    for j in range(-4, 5):
                        box(5.32 * k, 3.71, j, 0.864, 0.652, 0.095, gray)
                        box(5.32 * k, 3.383, j - 0.322, 0.55, 0.04, 0.34, charcoal, 6)
                    for j in range(2):
                        x = (2.31 + j * 2.216) * k
                        box(x, 1.91, -4.69, 1.53, 2.88, 0.19, wall, 6)
                        box(x, 1.91, -4.561, 1.36, 2.62, 0.104, charcoal)
                        for l in range(5):
                            y = 0.93 + l * 0.42
                            box(x, y, -4.476, 1.22, 0.366, 0.08, steel, 6)
                            box(x - 0.31, y, -4.421, 0.518, 0.09, 0.026, "273c44")
                            box(x + 0.412, y, -4.424, 0.194, 0.055, 0.021, "768b8e", 7)
                            box(x + 0.218, y, -4.424, 0.088, 0.057, 0.021, "cb9f4c", 8)
                    sign(15, k * 3.52, 3.42, -4.44, 2.72, 0, teal)
                else:
                    for j in range(3):
                        x = k * (2.42 + j * 1.54)
                        box(x, 1.93, -4.673, 1.24, 1.81, 0.126, brown)
                        box(x, 1.93, -4.586, 1.11, 1.68, 0.072, "c8b58d")
                        egg(x, 2.09, -4.542, 0.87, 0.9, 0.042, "54644f")
                        for n in range(4):
                            box(
                                x - 0.023 * n,
                                1.224 + n * 0.089,
                                -4.534,
                                0.79 - n * 0.051,
                                0.038,
                                0.018,
                                "696753",
                            )
                        for l in range(3):
                            egg(
                                x + 0.21 * (l - 1),
                                2.23 - abs(l - 1) * 0.11,
                                -4.5,
                                0.119,
                                0.413,
                                0.028,
                                "dfcfb2",
                                az=0.57 * (1 - l),
                            )
                        egg(x, 1.973, -4.5, 0.33, 0.29, 0.043, "dbcfae")
                        rod((x, 3.53, -4.7), (x, 2.77, -4.617), 0.054, steel)
            if lab:
                for x in (-4.0, -1.0, 4.0):
                    box(x, 4.88, -1.0, 2.0, 1.1, 2.4, panel, 6)
                    for a in range(7):
                        box(x, 4.55 + a * 0.115, -1.0, 1.85, 0.075, 2.44, charcoal)
                rod((4.0, 4.29, 2.0), (4.0, 9.0, 2.0), 0.075, gray)
                egg(4.0, 9.0, 2.0, 0.22, 0.22, 0.22, red, 8)
                for k in (-1, 1):
                    rod((4.0, 8.22, 2.0), (4.0 + 2 * k, 4.3, 2.0), 0.026, steel)
            else:
                for k in (-1, 1):
                    box(0, 5.24, k * 2.92, 15.89, 0.144, 6.31, "4f7564", 6, ax=k * 0.30)
                    box(0, 5.13, k * 2.92, 15.89, 0.092, 6.31, brown, ax=k * 0.30)
                    for x in (-7.87, 7.87):
                        rod((x, 6.29, 0), (x, 4.39, k * 5.99), 0.126, brown)
                rod((-7.91, 6.21, 0), (7.91, 6.21, 0), 0.17, gray)
                for i in (-2.0, 0.0, 2.0):
                    rod(
                        (i, 2.48 + 0.41 * cos(0.9 * i), -3.22),
                        (i, 4.07, -3.22),
                        0.014,
                        steel,
                    )
                for j in range(-9, 9):
                    x = j * 0.29
                    rod(
                        (x, 2.48 + 0.41 * cos(0.9 * x), -3.22),
                        (x + 0.29, 2.48 + 0.41 * cos(0.9 * (x + 0.29)), -3.22),
                        0.12,
                        "cbbea1",
                    )
                for j in range(-8, -2):
                    x = j * 0.43 - 0.24
                    y = 2.43 + 0.41 * cos(0.9 * x)
                    rod(
                        (x, y, -3.22),
                        (x + 0.45, 2.45 + 0.41 * cos(0.9 * (x + 0.45)), -3.22),
                        0.054,
                        "c5b697",
                    )
                # Reconstructed vertebrae and ribs on the interpretation gallery.
                for j in range(-9, 10):
                    x = j * 0.29
                    y = 2.48 + 0.41 * cos(0.9 * x)
                    egg(x, y, -3.22, 0.31, 0.216, 0.224, "c7bba1")
                    if abs(j) < 7:
                        for k in (-1, 1):
                            a = (x, y, -3.22)
                            b = (x, y - 0.31, -3.22 + k * 0.61)
                            rod(a, b, 0.069, "d8ceae")
                            rod(
                                b,
                                (x + 0.11, y - 0.85, -3.22 + k * 0.37),
                                0.062,
                                "d8ceae",
                            )
                egg(3.0, 2.06, -3.22, 0.87, 0.49, 0.49, "c6b89e")
                for k in (-1, 1):
                    egg(3.02, 2.14, -3.22 + k * 0.22, 0.19, 0.16, 0.06, charcoal)
        if i == 1:
            # Electrified mesh containment, with blast gaps and warning strobes.
            for k in (-1, 1):
                for a in (-1, 1):
                    box(k * 7.60, 2.5, a * 5.4, 0.025, 4.82, 6.45, steel, 4)
                    box(k * 4.93, 2.5, a * 8.55, 5.8, 4.82, 0.025, steel, 4)
                    for y in (0.25, 1.51, 4.86):
                        box(k * 7.6, y, a * 5.4, 0.28, 0.22, 6.45, steel)
                        box(k * 4.93, y, a * 8.55, 5.8, 0.22, 0.28, steel)
                    for r in (2.13, 5.13, 7.59):
                        for x, z, nx, nz in [
                            (k * r, a * 8.55, 0.0, a),
                            (k * 7.6, a * r, k, 0.0),
                        ]:
                            box(x, 2.53, z, 0.31, 5.1, 0.3, charcoal)
                            box(x, 0.46, z, 0.49, 1.0, 0.49, gray)
                            box(x, 1.22, z, 0.37, 0.67, 0.37, gold, 2)
                            rod(
                                (x, 4.81, z),
                                (x + nx * 0.68, 5.68, z + nz * 0.68),
                                0.095,
                                steel,
                            )
                            if r < 3:
                                egg(x, 5.21, z, 0.27, 0.33, 0.27, red, 8)
                    for j in range(4):
                        q = (j + 1) / 4
                        y = 4.81 + 0.87 * q
                        box(k * (7.6 + 0.68 * q), y, a * 5.4, 0.039, 0.037, 6.45, gray)
                        box(k * 4.93, y, a * (8.55 + 0.68 * q), 5.8, 0.036, 0.043, gray)
                    sign(6, k * 5.86, 1.87, a * 8.73, 2.78, 0, red)
                    sign(6, k * 7.78, 1.87, a * 6.02, 2.8, pi / 2, red)
                    rod(
                        (k * 2.13, 0.66, a * 8.55),
                        (k * 5.13, 4.83, a * 8.55),
                        0.074,
                        steel,
                    )
                sign(1, 0, 4.57, k * 8.57, 4.64, 0, red)
                sign(1, k * 7.6, 4.57, 0, 4.75, pi / 2, red)
            console(0, -2.0, red)
            for j in range(32):
                x = rng.uniform(-4.0, 4.0)
                z = rng.uniform(-5.0, 5.0)
                box(
                    x,
                    0.011,
                    z,
                    rng.uniform(0.08, 0.48),
                    0.022,
                    0.062,
                    gray,
                    ay=rng.uniform(0, pi),
                )
        if i == 3:
            for k in (-1, 1):
                x = 3.57 * k
                box(x, 1.43, -6.81, 6.38, 2.94, 0.15, green, 11)
                box(x, 0.034, -4.38, 6.52, 0.14, 5.22, "5b6651", 11)
                for a in (-1, 1):
                    box(x + 3.16 * a, 1.42, -4.38, 0.155, 2.94, 4.86, green, 11)
                    box(x + 2.13 * a, 1.42, -1.95, 2.14, 2.91, 0.16, green, 11)
                    box(
                        x + 1.61 * a,
                        3.28,
                        -4.38,
                        3.45,
                        0.17,
                        5.53,
                        "88916a",
                        11,
                        az=-a * 0.29,
                    )
                    box(x + 2.41 * a, 0.45, -4.51, 0.99, 0.24, 2.3, "76785b", 11)
                    box(x + 2.41 * a, 0.64, -5.32, 0.72, 0.16, 0.43, wall)
                    for j in (-1, 1):
                        rod(
                            (x + 2.41 * a - 0.39, 0.05, -4.51 + j),
                            (x + 2.41 * a + 0.39, 0.5, -4.51 + j),
                            0.06,
                            gray,
                        )
                        rod(
                            (x + 2.41 * a + 0.39, 0.05, -4.51 + j),
                            (x + 2.41 * a - 0.39, 0.5, -4.51 + j),
                            0.06,
                            gray,
                        )
                    for z in (-1.73, -4.4, -7.0):
                        rod(
                            (x + a * 3.31, 0, z),
                            (x + a * 3.31, 2.92, z),
                            0.092,
                            charcoal,
                        )
                        rod((x + a * 3.31, 2.92, z), (x, 3.83, z), 0.097, gray)
                    if k > 0:
                        box(x + a * 2.13, 1.87, -1.833, 0.93, 0.24, 0.024, white)
                        box(x + a * 2.13, 1.87, -1.831, 0.24, 0.93, 0.025, white)
                sign(
                    14 if k > 0 else 3,
                    x,
                    3.05,
                    -1.70,
                    4.35,
                    0,
                    "923327" if k > 0 else "354a32",
                )
                for side in (-1, 1):
                    for j in range(7):
                        box(
                            x,
                            2.99 + j * 0.122,
                            -4.38 + side * 2.43,
                            5.96 - j * 0.822,
                            0.14,
                            0.108,
                            green,
                            11,
                        )
                rod((x, 3.3, -2.1), (x, 3.3, -6.81), 0.08, gray)
                box(x, 3.21, -4.34, 0.24, 0.17, 1.18, "efc56b", 7)
            console(0, 1.58, green)
            sign(7, 0, 2.11, 1.62, 2.10, 0, green)
            box(0.91, 1.54, 1.59, 0.056, 1.1, 0.054, charcoal)
            rod((-0.91, 1.02, 1.59), (-0.91, 5.71, 1.59), 0.06, charcoal)
            for j in range(4):
                y = 5.6 - j * 0.27
                rod((-1.21, y, 1.59), (-0.63, y, 1.59), 0.04, gray)
        if i == 4:
            # Sunken pad, white rings and beacon lamps.
            box(0, -0.14, 0, 14.6, 0.33, 13.13, "485150", 10)
            for k in (-1, 1):
                for j in (-2, -1, 0, 1, 2):
                    rod(
                        (j * 3.55, 0, k * 6.82),
                        (j * 3.55, 0.31, k * 6.82),
                        0.18,
                        charcoal,
                    )
                    egg(j * 3.55, 0.34, k * 6.82, 0.19, 0.12, 0.19, "b1ffdb", 7)
                sign(4, k * 4.95, 0.44, 6.64, 2.81, 0, "333e3e")
                for h in (-1, 1):
                    box(k * 4.95 + h, 0.222, 6.58, 0.046, 0.444, 0.052, charcoal)
                box(7.5 * k, 0.17, 4.37, 0.44, 0.42, 2.39, gold, 2)
            motion = 1
            army = "505a46"
            g2 = "343d34"
            # Evacuation helicopter with curved nose, skid assembly and tail boom.
            egg(0.71, 1.53, 0, 5.23, 2.28, 2.37, army)
            egg(1.92, 1.59, 0, 2.85, 1.93, 2.21, "162a35", 3)
            box(-0.11, 1.47, 0, 2.91, 1.84, 2.08, army)
            # Cockpit glazing frames and lower fuselage.
            egg(1.79, 1.11, 0, 2.862, 1.128, 2.19, army)
            egg(2.11, 0.684, 0, 1.31, 0.54, 0.98, g2)
            egg(2.48, 0.59, 0, 0.44, 0.46, 0.46, charcoal)
            egg(2.64, 0.54, 0, 0.20, 0.22, 0.22, "648498", 3)
            for side in (-1, 1):
                # Wrapped windscreen hoop follows the ellipsoid.
                def glass_edge(a, b):
                    return (
                        1.92 + 1.435 * cos(a) * cos(b),
                        1.59 + 0.984 * sin(a),
                        side * 1.128 * cos(a) * sin(b),
                    )

                for j in range(9):
                    rod(
                        glass_edge(-0.40 + j * 0.186, 1.31),
                        glass_edge(-0.40 + (j + 1) * 0.186, 1.31),
                        0.067,
                        g2,
                    )
                    rod(
                        glass_edge(-0.34, j * 0.151),
                        glass_edge(-0.34, (j + 1) * 0.151),
                        0.107,
                        army,
                    )
                    rod(
                        glass_edge(0.87, j * 0.151),
                        glass_edge(0.87, (j + 1) * 0.151),
                        0.065,
                        army,
                    )
                for j in range(6):
                    egg(
                        -1.039 + j * 0.29,
                        0.804,
                        side * 1.087,
                        0.046,
                        0.046,
                        0.046,
                        gray,
                    )
                rod((1.84, 0.78, side * 0.95), (2.96, 1.08, side * 0.68), 0.106, army)
                rod((0.7, 2.48, side * 0.88), (-0.94, 2.48, side * 0.88), 0.073, gray)
                box(0.68, 2.49, side * 0.864, 0.41, 0.23, 0.058, charcoal, 6)
                box(-1.87, 1.59, side * 0.792, 0.63, 0.46, 0.065, army, 6)
            egg(-0.48, 2.56, 0, 3.37, 0.83, 1.65, g2)
            box(-0.56, 2.81, 0, 1.7, 0.35, 1.46, army, 6)
            rod((3.31, 1.15, 0), (3.30, 1.93, 0), 0.084, g2)
            rod((3.3, 1.93, 0), (2.76, 2.33, 0), 0.08, g2)
            rod((2.76, 2.33, 0), (1.34, 2.64, 0), 0.084, g2)
            rod((-1.48, 1.77, 0), (-6.12, 2.19, 0), 0.41, army)
            rod((-1.48, 1.62, 0), (-4.82, 2.0, 0), 0.55, army)
            box(-5.99, 2.41, 0, 0.69, 2.39, 0.19, army, az=0.305)
            box(-6.29, 3.44, 0, 0.72, 0.32, 0.24, gold, 2, az=0.305)
            box(-4.86, 1.98, 0, 0.68, 0.12, 2.58, army)
            for k in (-1, 1):
                for x in (-1.18, 1.37):
                    rod((x, 0.18, k * 1.19), (x, 0.97, k * 0.81), 0.125, steel)
                    rod((x + 0.32, 0.17, k * 1.19), (x, 0.87, k * 0.96), 0.084, army)
                rod((-2.31, 0.17, k * 1.19), (2.56, 0.17, k * 1.19), 0.121, charcoal)
                rod((2.56, 0.17, k * 1.19), (2.95, 0.39, k * 1.16), 0.11, charcoal)
                box(-0.28, 1.54, k * 1.118, 1.99, 1.76, 0.164, g2)
                box(-0.28, 1.93, k * 1.211, 1.75, 0.69, 0.052, glass, 3)
                box(-0.28, 1.91, k * 1.249, 0.053, 0.78, 0.062, army)
                box(-0.28, 1.28, k * 1.21, 1.82, 0.12, 0.063, gold)
                box(0.34, 1.42, k * 1.245, 0.28, 0.045, 0.11, charcoal)
                box(1.23, 1.81, k * 1.065, 0.88, 0.99, 0.137, g2)
                box(1.22, 1.85, k * 1.149, 0.75, 0.79, 0.058, glass, 3)
                rod((1.7, 1.16, k * 1.09), (1.7, 2.41, k * 0.79), 0.075, army)
                rod((3.28, 1.14, 0), (2.61, 1.14, k * 0.93), 0.081, g2)
                rod((2.61, 1.14, k * 0.93), (1.61, 1.14, k * 1.07), 0.079, g2)
                egg(2.93, 0.98, k * 0.41, 0.19, 0.19, 0.19, "ffedc7", 7)
                rod((-0.8, 2.69, k * 0.55), (-2.27, 2.67, k * 0.69), 0.29, steel)
                rod((-2.21, 2.67, k * 0.69), (-2.31, 2.67, k * 0.69), 0.188, charcoal)
                egg(
                    -4.85,
                    2.0,
                    k * 1.32,
                    0.166,
                    0.16,
                    0.18,
                    red if k == 1 else "23e587",
                    8,
                )
                sign(13, -0.28, 1.01, k * 1.211, 1.38, 0, g2)
            rod((0.33, 2.78, 0), (0.33, 3.61, 0), 0.181, gray)
            egg(0.33, 3.61, 0, 0.57, 0.32, 0.57, charcoal)
            motion = 2
            for j in range(4):
                a = j * pi * 0.5
                box(
                    0.33 + 3.02 * cos(a),
                    3.57,
                    -3.02 * sin(a),
                    5.57,
                    0.063,
                    0.267,
                    charcoal,
                    ay=a,
                )
                box(
                    0.33 + 5.71 * cos(a),
                    3.57,
                    -5.71 * sin(a),
                    0.25,
                    0.071,
                    0.274,
                    gold,
                    ay=a,
                )
            motion = 3
            for j in range(3):
                a = j * 2 * pi / 3
                box(
                    -6.0 + 0.46 * cos(a),
                    2.55 + 0.46 * sin(a),
                    0.22,
                    0.89,
                    0.133,
                    0.042,
                    charcoal,
                    az=a,
                )
            motion = 4
            # Windblown leaves and dry grass disturbed by the lifting rotor.
            for j in range(92):
                box(
                    rng.uniform(-6.0, 6.0),
                    0.018,
                    rng.uniform(-6.0, 6.0),
                    rng.uniform(0.039, 0.088),
                    0.013,
                    rng.uniform(0.071, 0.184),
                    rng.choice(["6b8143", "a5a055", "687242", "998047"]),
                    ay=rng.random() * 6.0,
                    az=rng.uniform(-0.7, 0.7),
                )
            motion = 0
    off = np.array((0, 0.65, 33.0))
    # Reinforced maintenance tunnel buried under a planted cut-and-cover berm.
    box(0, -0.086, 0, 43.12, 0.207, 4.84, steel, 9)
    box(0, 4.22, 0, 42.5, 0.4, 5.78, "797a73")
    box(0, 5.06, 0, 41.85, 1.38, 5.81, "485326")
    for k in (-1, 1):
        box(0, 2.0, k * 2.52, 42.0, 4.1, 0.43, "757a74", 6)
        box(0, 1.24, k * 2.29, 42.0, 0.247, 0.022, teal)
        box(0, 0.024, k * 1.64, 42.0, 0.017, 0.132, gold)
        for y in (2.32, 2.68, 3.06):
            rod(
                (-21.0, y, k * 2.06),
                (21.0, y, k * 2.06),
                0.246,
                "984228" if y > 2.5 else steel,
            )
            rod((21.0, y, k * 2.06), (21.0, y, k * 2.06 + 0.094), 0.299, steel)
        for j in range(-6, 7):
            x = j * 3.33
            box(x, 2.0, k * 2.216, 0.28, 4.12, 0.22, charcoal)
            box(x, 3.84, 0, 0.31, 0.224, 4.6, steel)
            box(x, 1.07, k * 2.07, 0.37, 0.82, 0.083, gold, 2)
            rod((x, 3.85, k * 1.39), (x, 2.91, k * 2.28), 0.16, gray)
            for y in (2.32, 2.68, 3.06):
                rod((x - 0.095, y, k * 2.06), (x + 0.095, y, k * 2.06), 0.31, steel)
            if j % 3 == 0:
                sign(9 if k == 1 else 10, x, 1.83, k * 2.04, 2.32)
        box(k * 21.0, 4.55, 0, 0.66, 1.43, 6.15, "9c9b8d")
        sign(5, k * 21.37, 4.51, 0, 5.31, pi / 2)
        for j in (-1, 1):
            box(k * 21.0, 1.83, j * 2.62, 0.72, 4.15, 0.63, "837f71")
            box(k * 21.37, 1.96, j * 2.62, 0.06, 3.72, 0.542, gold, 2)
            egg(k * 21.441, 3.36, j * 2.62, 0.154, 0.263, 0.157, red, 8)
        for j in range(54):
            x = rng.uniform(-20.4, 20.4)
            egg(
                x,
                4.18,
                k * 2.75,
                rng.uniform(1.15, 3.05),
                rng.uniform(2.18, 4.75),
                1.47,
                rng.choice(["43512b", "585146", "384f29", "646043"]),
            )
        for j in range(18):
            x = rng.uniform(-20.0, 20.0)
            ivy(x, 5.58, k * 3.52, rng.integers(9, 18))
    for j in range(-4, 5):
        box(j * 5.0, 3.82, 0, 0.72, 0.29, 1.54, charcoal)
        box(j * 5.0, 3.64, 0, 0.55, 0.074, 1.29, "fac379" if j % 2 else "abebf4", 7)
        for k in (-1, 1):
            box(j * 5.0, 0.23, k * 2.22, 0.51, 0.088, 0.22, "d1eda5", 7)
    # Wall-mounted generator breaker at the underground objective.
    box(0, 1.25, -1.924, 1.096, 1.59, 0.36, steel, 6)
    box(0, 1.25, -1.732, 0.981, 1.47, 0.076, charcoal)
    sign(12, 0.0, 1.89, -1.616, 1.62, 0, red)
    box(0.178, 1.45, -1.657, 0.396, 0.41, 0.106, green)
    for j in range(3):
        box(-0.34, 0.88 + j * 0.284, -1.661, 0.106, 0.106, 0.142, "dba542", 8)
    for j in (-1, 1):
        rod(
            (0.172 + j * 0.14, 1.38, -1.63),
            (0.172 + j * 0.14, 1.06, -1.42),
            0.074,
            gray,
        )
    rod((-0.041, 1.06, -1.42), (0.411, 1.06, -1.42), 0.134, red)
    # Weathered service plank crossing below the transfer bridge.
    off = np.array([0, 0.24, -29.0])
    for j in range(-56, 57):
        box(
            j * 0.30,
            -0.032,
            0,
            0.284,
            0.106,
            2.23,
            brown,
            5,
            ay=rng.uniform(-0.012, 0.012),
        )
    for k in (-1, 1):
        box(0, -0.123, k * 0.81, 33.74, 0.17, 0.22, steel)
        for j in range(-5, 6):
            x = j * 3.3
            rod((x, -0.49, k * 1.092), (x, 0.82, k * 1.092), 0.139, "6f573d")
            rod((x, 0.69, k * 1.092), (x, 0.87, k * 1.092), 0.146, gold)
            if j % 4 == 2:
                sign(11, x, 0.61, k * 1.121, 2.22)

    # The first three streams contain the station geometry. The medical
    # cache instances are regenerated only when a player takes a case.
    cacheTemplate = []
    off = np.zeros(3)
    static = groups
    groups = [cacheTemplate, [], []]
    box(0, 0.222, 0, 0.884, 0.38, 0.588, "117f7b", 6)
    box(0, 0.42, 0, 0.915, 0.111, 0.622, "184b50")
    box(0, 0.341, 0, 0.922, 0.062, 0.627, "ffad20")
    box(0, 0.491, 0, 0.511, 0.025, 0.437, "126361")
    for s in (-1, 1):
        box(s * 0.338, 0.219, 0, 0.068, 0.45, 0.633, charcoal)
        box(0, 0.179, s * 0.302, 0.218, 0.073, 0.022, white)
        box(0, 0.179, s * 0.303, 0.074, 0.214, 0.023, white)
        box(s * 0.463, 0.198, 0, 0.034, 0.062, 0.217, white)
        box(s * 0.463, 0.198, 0, 0.034, 0.202, 0.068, white)
        for k in (-1, 1):
            box(s * 0.338, 0.298, k * 0.336, 0.083, 0.112, 0.024, gray)
            box(s * 0.391, 0.021, k * 0.225, 0.103, 0.042, 0.127, charcoal)
    box(0, 0.51, 0, 0.34, 0.02, 0.101, white)
    box(0, 0.511, 0, 0.108, 0.021, 0.321, white)
    box(0, 0.424, 0, 0.128, 0.06, 0.642, "4cd8c1", 7)
    groups = static
    parts = np.array(cacheTemplate, "f4")

    def primitive(kind):
        verts = []

        def tri(a, b, c):
            verts.extend((a, b, c))

        def quad(a, b, c, d):
            tri(a, b, c)
            tri(a, c, d)

        if kind == 0:
            for k in range(3):
                for side in (-1.0, 1.0):
                    n = np.eye(3)[k] * side
                    a = np.eye(3)[(k + 1) % 3]
                    b = np.eye(3)[(k + 2) % 3] * side
                    corners = [
                        (*(n + a * i + b * j) * 0.5, *n)
                        for i, j in ((1, 1), (-1, 1), (-1, -1), (1, -1))
                    ]
                    quad(*corners)
        elif kind == 1:

            def pt(t, y):
                a = 2 * pi * t / 9
                return (0.5 * cos(a), y, 0.5 * sin(a), cos(a), 0, sin(a))

            for j in range(9):
                quad(pt(j, -0.5), pt(j, 0.5), pt(j + 1, 0.5), pt(j + 1, -0.5))
                for k in (-0.5, 0.5):
                    n = (0.0, 2 * k, 0.0)
                    tri((0.0, k, 0.0, *n), (*pt(j, k)[:3], *n), (*pt(j + 1, k)[:3], *n))
        else:

            def pt(j, k):
                a = j * pi / 6
                b = k * pi / 7 - pi / 2
                n = np.array((cos(a) * cos(b), sin(b), sin(a) * cos(b)))
                return (*(0.5 * n), *n)

            for j in range(12):
                for k in range(7):
                    quad(pt(j, k), pt(j, k + 1), pt(j + 1, k + 1), pt(j + 1, k))
        return np.array(verts, "f4")

    draws = []
    for i, data in enumerate(groups):
        vao = ctx.vertex_array(
            prog,
            [
                (ctx.buffer(primitive(i)), "3f 3f", "p", "n"),
                (
                    ctx.buffer(np.array(data, "f4")),
                    "3f 3f 3f 3f 3f 3f/i",
                    "at",
                    "ex",
                    "ey",
                    "ez",
                    "paint",
                    "data",
                ),
            ],
        )
        draws.append((vao, len(data)))

    crates = ctx.buffer(reserve=64 * parts.nbytes, dynamic=True)
    medical = ctx.vertex_array(
        prog,
        [
            (ctx.buffer(primitive(0)), "3f 3f", "p", "n"),
            (crates, "3f 3f 3f 3f 3f 3f/i", "at", "ex", "ey", "ez", "paint", "data"),
        ],
    )
    active = ()

    def draw(g, vp, cam, t, fl, focus, mirror):
        nonlocal active
        decal.use(5)
        noise.use(2)
        assign(
            prog,
            tm=t,
            evac=float(getattr(g, "evac", 0)),
            power=float(getattr(g, "stage", 0) > 2),
            cam=cam,
            vp=vp.T,
            flare=fl,
            noiseTex=2,
            stencil=5,
            focusCam=cam,
            focusHero=(0.0, -1.0, 0.0) if mirror else focus,
        )
        for vao, count in draws:
            vao.render(instances=count)
        sites = tuple(getattr(g, "supplies", ()))[:64] if not g.preview else ()
        if active != sites:
            active = sites
            if sites:
                output = np.tile(parts, (len(sites), 1, 1))
                for batch, (x, z) in zip(output, sites):
                    batch[:, :3] += [x, nav.surface(x, z) + 0.046, z]
                crates.write(output.tobytes())
        if sites:
            medical.render(instances=len(sites) * len(parts))

    return draw


drawOutposts = _build_apex_stations()
