include("breakage")


# Quarry overhead transfer system. Render the same set of instanced components
# as the collision layout in structures.py, including the water reflection.
def _mine_works():
    import structures as mine
    from land import ground

    # Weatherproof labels use a small generated stencil sheet.
    stencil = Image.new("L", (768, 768))
    brush = ImageDraw.Draw(stencil)

    def mark(x, y, txt, pt):
        try:
            ft = ImageFont.truetype(
                "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", pt
            )
        except OSError:
            ft = ImageFont.load_default(size=max(12, int(pt * 0.65)))
        brush.text((x, y), txt, font=ft, anchor="mm", fill=255)

    for shift in (0, 192, 384):
        brush.rounded_rectangle(
            (6, shift + 6, 760, shift + 185), radius=12, width=6, outline=255
        )
    mark(125, 100, "C 07", 147)
    mark(491, 102, "NORTH   TRANSFER", 76)
    mark(116, 292, "02", 158)
    mark(485, 292, "SOUTH   LOOKOUT", 79)
    for x in (222, 226):
        for y in (0, 192):
            brush.line((x, y + 24, x, y + 172), width=4, fill=255)
    mark(390, 483, "MAX   LOAD    3 500  KG", 82)
    mark(384, 672, "QUARRY    /    07", 137)
    graphics = tex2(stencil)
    prog = ctx.program(
        vertex_shader=shader("works_v"), fragment_shader=shader("works_f")
    )
    (
        steel,
        zinc,
        paint,
        yellow,
        band,
        tread,
        grate,
        concrete,
        rubber,
        oxide,
        red,
        blue,
        green,
        wood,
        tag,
        label,
        arrow,
        beacon,
        white,
        black,
        glow,
    ) = range(21)
    ident = np.eye(3)
    rng = np.random.default_rng(4573)
    prisms, tubes, lamps = [], [], []
    owners = ([], [])
    owner = 0

    def batch(pos, dim, mat, rot=ident, pipe=False, detail=0.0):
        arr = tubes if pipe else prisms
        owners[int(pipe)].append(owner)
        arr.append(
            [
                *(origin + axes @ pos),
                *((axes @ rot) * dim).T.flat,
                mat,
                rng.uniform(0.86, 1.10),
                detail,
            ]
        )

    def box(x, y, z, w, h, d, mat, a=0.0, detail=0.0):
        batch(
            (x, y, z), (w, h, d), mat, ident if a == 0 else Y(-a)[:3, :3], detail=detail
        )

    def rod(a, b, w, mat, d=None, pipe=False):
        a, b = np.array(a), np.array(b)
        l = np.linalg.norm(b - a)
        y = (b - a) / l
        if abs(y[0]) > 0.999:
            z = np.array([0.0, 0.0, 1.0])
            x = np.cross(y, z)
        else:
            z = unit(np.cross((1.0, 0.0, 0.0), y))
            x = np.cross(y, z)
        batch(
            (a + b) * 0.5,
            (w, l, d if d is not None else w),
            mat,
            np.column_stack((x, y, z)),
            pipe,
        )

    def wire(a, b, droop, thickness, material=rubber):
        p = np.array(a)
        for t in np.linspace(0.1, 1.0, 10):
            q = (1.0 - t) * np.array(a) + t * np.array(b)
            q[1] -= 4 * t * (1 - t) * droop
            rod(p, q, thickness, material, pipe=True)
            p = q

    def pilot(x, y, z):
        lamps.append([*(origin + axes @ (x, y + 0.14, z)), 0.0, 0.59])
        box(x, y + 0.021, z, 0.195, 0.063, 0.195, steel)
        rod((x, y + 0.05, z), (x, y + 0.224, z), 0.132, beacon, pipe=True)
        rod((x, y + 0.221, z), (x, y + 0.25, z), 0.174, steel, pipe=True)
        for f in (-1.0, 1.0):
            box(x + 0.07 * f, y + 0.13, z, 0.012, 0.18, 0.015, zinc)
            box(x, y + 0.13, z + 0.07 * f, 0.013, 0.18, 0.015, zinc)

    for index, deck in enumerate(mine.PLATFORMS):
        owner = 10 if index else 0
        cx, cz, w, d, angle, H = deck
        axes = Y(-angle)[:3, :3]
        origin = np.array([cx, 0.0, cz])
        # Longitudinal H-beams with a welded zigzag web, service pipes
        # under the walking surface, alternating grate / solid tread runs.
        N = round(2 * w / 1.68)
        pitch = 2 * w / N
        for j in range(N):
            x = -w + (j + 0.5) * pitch
            box(
                x,
                H - 0.07,
                0,
                pitch - 0.009,
                0.135,
                d * 1.16,
                grate if not index else tread,
            )
            for s in (-1, 1):
                box(x, H - 0.065, s * d * 0.788, pitch - 0.009, 0.125, d * 0.413, tread)
                box(x, H + 0.003, s * d * 0.878, pitch - 0.009, 0.01, 0.105, paint)
                box(x, H - 0.023, s * d * 0.568, pitch - 0.003, 0.058, 0.058, steel)
                box(x, H - 0.37, s * d, 0.132, 0.56, 0.145, steel)
                rod(
                    (x - 0.5 * pitch, H - 0.855, s * (d - 0.10)),
                    (x, H - 0.19, s * (d - 0.10)),
                    0.088,
                    oxide,
                    0.105,
                )
                rod(
                    (x + 0.5 * pitch, H - 0.855, s * (d - 0.10)),
                    (x, H - 0.19, s * (d - 0.10)),
                    0.088,
                    oxide,
                    0.105,
                )
                box(x, H - 0.199, s * (d + 0.005), 0.205, 0.229, 0.164, oxide)
                for v in (-0.055, 0.055):
                    box(x + v, H - 0.204, s * (d + 0.097), 0.038, 0.033, 0.033, zinc)
            box(x - pitch * 0.5, H - 0.193, 0, 0.123, 0.143, 2 * d, steel)
            if j % 2 == 0:
                box(x - pitch * 0.5, H - 0.86, 0, 0.163, 0.125, 2 * d, steel)
                box(x - pitch * 0.5, H - 0.56, 0, 0.072, 0.56, 0.066, steel)
        for s in (-1, 1):
            box(0, H - 0.17, s * d, w * 2, 0.239, 0.158, oxide)
            box(0, H - 0.04, s * d, w * 2 + 0.04, 0.065, 0.217, steel)
            box(0, H - 0.86, s * (d - 0.105), w * 2, 0.147, 0.185, steel)
            box(0, H - 0.931, s * (d - 0.105), w * 2, 0.049, 0.229, oxide)
            for i in (-1, 1):
                if i == 1:
                    box(s * w, H - 0.176, 0, 0.107, 0.281, 2 * d, oxide)
                rod(
                    (-w, H - 0.477, s * (d - 0.52 + i * 0.121)),
                    (w, H - 0.477, s * (d - 0.52 + i * 0.121)),
                    0.205,
                    steel if i == -1 else oxide,
                    pipe=True,
                )
                for j in range(0, N, 3):
                    x = -w + (j + 0.25) * pitch
                    rod(
                        (x - 0.06, H - 0.477, s * (d - 0.52 + i * 0.121)),
                        (x + 0.06, H - 0.477, s * (d - 0.52 + i * 0.121)),
                        0.252,
                        zinc,
                        pipe=True,
                    )
        # Handrails and their toe plates stop at a true opening at each ladder.
        for u, v, r, a in mine.RAILS[index]:

            def along(t, y):
                return (u + t * cos(a), H + y, v + t * sin(a))

            n = max(1, int(math.ceil(2 * r / 1.87)))
            for j in range(n + 1):
                x, y, z = along(-r + j * (2 * r / n), 0.517)
                box(x, y, z, 0.063, 1.105, 0.069, paint, a)
                box(x, H + 0.108, z, 0.104, 0.235, 0.102, steel, a)
            for y in (0.527, 1.064):
                rod(
                    along(-r, y),
                    along(r, y),
                    0.053 if y < 0.6 else 0.071,
                    paint,
                    pipe=True,
                )
            box(u, H + 0.068, v, r * 2, 0.136, 0.038, oxide, a)
        # Ground bents have footings cast independently into the changing bed.
        for mid in mine.BENTS if not index else [0.0]:
            U, V = (0.907, 1.199) if not index else (2.84, 1.786)
            for su in (-1, 1):
                for sv in (-1, 1):
                    x, z = mid + su * U, sv * V
                    low = max(0.0, ground(*mine.locate(deck, x, z)))
                    box(x, (low - 0.49) / 2, z, 0.56, low + 1.09, 0.58, concrete)
                    box(x, low + 0.335, z, 0.516, 0.087, 0.534, steel)
                    # Welded lengths buckle together at the point of impact.
                    sections = 6 if index else 1
                    stride = (H - low - 1.12) / sections
                    for part in range(sections):
                        cy = low + 0.33 + stride * (part + 0.5)
                        box(x, cy, z, 0.195, stride, 0.191, oxide)
                        for offset in (-0.087, 0.087):
                            box(x + offset, cy, z, 0.035, stride, 0.253, steel)
                    for y in (low + 0.49, H - 0.89):
                        box(x, y, z, 0.275, 0.28, 0.313, oxide)
                    box(x, low + 0.985, z + 0.129 * sv, 0.19, 0.50, 0.03, band)
            for s in (-1.0, 1.0):
                box(mid + s * U, H - 0.95, 0, 0.28, 0.233, 2 * V + 0.534, steel)
                box(mid, H - 0.973, s * V, U * 2 + 0.768, 0.275, 0.23, steel)
                if not index:
                    for k in (-1.0, 1.0):
                        rod(
                            (mid + s * U, H - 2.33, k * V),
                            (mid + s * (U + 1.38), H - 0.91, k * V),
                            0.165,
                            steel,
                            0.167,
                        )
                K = 2 if index else 3
                for j in range(K):
                    h1 = 0.37 + j * (H - 1.31) / K
                    h2 = h1 + (H - 1.31) / K
                    box(mid + s * U, h2, 0, 0.114, 0.148, V * 2, oxide)
                    if not index:
                        box(mid, h2, s * V, 2 * U, 0.134, 0.115, steel)
                    for k in (-1.0, 1.0):
                        rod(
                            (mid + s * U + k * 0.05, h1, V * k),
                            (mid + s * U + k * 0.05, h2, -V * k),
                            0.092,
                            oxide,
                            0.115,
                        )
                        if not index:
                            rod(
                                (mid + k * U, h1, V * s + k * 0.051),
                                (mid - k * U, h2, V * s + k * 0.051),
                                0.113,
                                steel,
                                0.085,
                            )
                    if not index:
                        box(mid + s * U, h2, s * V, 0.31, 0.35, 0.32, oxide)
        # Painted ladder and kickout handholds, repeating at a 300 mm pitch.
        for u in mine.ENTRIES[index]:
            low = max(0.0, ground(*mine.locate(deck, u, d + 0.42)))
            for s in (-1.0, 1.0):
                x = u + s * 0.357
                box(x, (H + low + 0.04) / 2, d, 0.074, H - low + 0.49, 0.104, yellow)
                for y in np.arange(H - 0.483, low, -1.2):
                    box(x, y, d - 0.181, 0.115, 0.078, 0.32, steel)
                    box(x, y, d + 0.055, 0.041, 0.042, 0.019, zinc)
                rod(
                    (x, H + 0.19, d),
                    (x + s * 0.18, H + 0.68, d),
                    0.068,
                    yellow,
                    pipe=True,
                )
                rod(
                    (x + s * 0.18, H + 0.68, d),
                    (x + s * 0.18, H + 1.071, d),
                    0.068,
                    yellow,
                    pipe=True,
                )
                rod(
                    (x + s * 0.18, H + 1.071, d),
                    (u + s * 0.69, H + 1.071, d),
                    0.068,
                    yellow,
                    pipe=True,
                )
                box(u + s * 0.691, H + 0.93, d, 0.097, 0.24, 0.102, band)
                if s == 1.0:
                    pilot(u + s * 0.691, H + 1.102, d)
            for j, y in enumerate(np.arange(H, low - 0.105, -0.30)):
                rod(
                    (u - 0.334, y, d + 0.029),
                    (u + 0.334, y, d + 0.029),
                    0.055,
                    yellow if j % 4 == 0 else zinc,
                    pipe=True,
                )
            # Ladder shoes and galvanised tiebacks.
            box(u, low - 0.028, d, 0.956, 0.114, 0.42, concrete)
            for s in (-1.0, 1.0):
                box(u + s * 0.347, low + 0.068, d, 0.157, 0.099, 0.208, steel)
                box(u + s * 0.351, low + 0.119, d + 0.084, 0.083, 0.067, 0.065, zinc)
            box(u, H + 0.006, d - 0.16, 1.279, 0.022, 0.247, band)
            box(u, H - 0.222, d + 0.09, 1.274, 0.209, 0.036, band)
            # High-visibility upward arrows, seen from the ground.
            box(u, low + 1.524, d - 0.116, 0.585, 0.804, 0.052, arrow)
            box(u, H - 0.648, d - 0.17, 0.569, 0.617, 0.049, arrow)
        if not index:
            for x in (-17.0, 8.86):
                box(x, H - 0.456, d + 0.082, 3.192, 0.708, 0.065, steel)
                box(x, H - 0.456, d + 0.122, 3.10, 0.647, 0.035, label, detail=0.0)
            for j, (a, b) in enumerate(zip(mine.BENTS, mine.BENTS[1:])):
                for k in range(2):
                    wire(
                        (a, H - 0.865, -d + k * 0.10),
                        (b, H - 0.865, -d + k * 0.10),
                        0.76 + k * 0.52,
                        0.042,
                    )
                if j == 1:
                    continue
                wire((a, H - 0.85, d - 0.31), (b, H - 0.88, d - 0.31), 1.25, 0.036)
            # Navigation markers stand clear of the walking route.
            for x in (-w + 0.1, w - 0.1):
                box(x, H + 1.191, -d, 0.118, 2.53, 0.128, steel)
                box(x, H + 2.369, -d, 0.196, 0.165, 0.206, paint)
                pilot(x, H + 2.443, -d)
        else:
            for z in (-d, d):
                for s in (-1.0, 1.0):
                    x = s * (w - 0.043)
                    if z == d:
                        box(x, H + 1.48, z, 0.122, 3.066, 0.135, steel)
                    else:
                        box(x, H + 1.61, z, 0.122, 3.323, 0.135, steel)
                    rod((x, H + 2.176, z), (x - 0.729 * s, H + 2.865, z), 0.091, oxide)
                box(0.0, H + 2.897, z, 2 * w + 0.209, 0.206, 0.165, oxide)
            for x in np.linspace(-w, w, 7):
                rod(
                    (x, H + 2.986, d + 0.4), (x, H + 3.3, -d - 0.4), 0.116, steel, 0.101
                )
            tilt = X(0.062)[:3, :3]
            width = (2 * w + 0.476) / 7
            for j in range(-3, 4):
                batch(
                    (j * width, H + 3.236, 0),
                    (width - 0.003, 0.069, d * 2 + 0.94),
                    green,
                    tilt,
                )
            for x in np.linspace(-w - 0.22, w + 0.22, 39):
                if 1.3 < x < 1.57:
                    continue
                batch((x, H + 3.285, 0), (0.074, 0.036, d * 2 + 0.97), oxide, tilt)
            box(-1.932, H - 0.478, d + 0.116, 2.524, 0.571, 0.055, label, detail=1.0)
            x, z = -2.41, -1.45
            rod((x, H + 3.274, z), (x, H + 6.782, z), 0.087, steel, pipe=True)
            for h0 in (4.1, 5.298, 6.339):
                box(x, H + h0, z, 0.845, 0.053, 0.064, zinc)
                for i in (-1, 1):
                    box(x + i * 0.41, H + h0, z, 0.062, 0.42, 0.052, white)
            pilot(x, H + 6.782, z)
            wire((x, H + 5.68, z), (w, H + 3.356, z), 1.03, 0.017)
    # Earth-stained ISO containers, locking bars, latches and timber stores.
    for cargo, (cx, cz, w, d, a, y, h, style, base) in enumerate(mine.LOADS):
        owner = mine.cargo_id(cargo) if style >= 4 else 0
        axes = Y(-a)[:3, :3]
        origin = np.array([cx, y, cz])
        box(
            0,
            (base - y) / 2,
            0,
            w * 2 - 0.095,
            y - base + 0.089,
            d * 2 - 0.098,
            concrete,
        )
        if style < 4:
            color = [red, blue, green][style]
            box(0, h / 2, 0, 2 * w - 0.16, h - 0.083, 2 * d - 0.18, color)
            for s in (-1.0, 1.0):
                for y in (0.061, h - 0.061):
                    box(0, y, s * (d - 0.054), 2 * w, 0.136, 0.098, steel)
                    box(s * (w - 0.047), y, 0, 0.087, 0.133, 2 * d, steel)
                for x in np.linspace(-w + 0.202, w - 0.202, 23):
                    box(x, h * 0.5, s * (d - 0.068), 0.132, h - 0.23, 0.09, color)
                for j in (-1.0, 1.0):
                    box(
                        j * (w - 0.078),
                        h * 0.5,
                        s * (d - 0.077),
                        0.154,
                        h,
                        0.148,
                        steel,
                    )
                    for y in (0.152, h - 0.152):
                        box(
                            j * (w - 0.08),
                            y,
                            s * (d - 0.077),
                            0.173,
                            0.255,
                            0.162,
                            oxide,
                        )
                    z = j * d * 0.454
                    box(s * (w - 0.079), h / 2, z, 0.042, h - 0.245, d - 0.109, color)
                    for i in (-1, 1):
                        u = z + i * 0.264
                        rod(
                            (s * (w - 0.043), 0.067, u),
                            (s * (w - 0.043), h - 0.069, u),
                            0.058,
                            zinc,
                            pipe=True,
                        )
                        for y in (0.18, 0.673, 1.357, 2.228):
                            box(s * (w - 0.047), y, u, 0.10, 0.105, 0.127, steel)
                        box(
                            s * (w - 0.031),
                            0.853,
                            z + i * 0.15,
                            0.084,
                            0.069,
                            0.29,
                            steel,
                        )
                box(
                    -s * 0.17,
                    h * 0.67,
                    s * (d - 0.013),
                    2.554,
                    0.632,
                    0.029,
                    tag,
                    detail=3.0,
                )
                box(s * 2.0, h * 0.353, s * d, 0.922, 0.235, 0.028, label, detail=2.0)
                box(-s * 2.26, h * 0.5, s * d, 0.232, 1.673, 0.042, band)
        else:
            for i in (-1, 1):
                x = i * w / 2
                # Each board is a physical piece. A hollow shell opens along the
                # staples, shedding thin strips of split wood from the end grain.
                board = (h - 0.095) / 8
                for row in range(8):
                    y = 0.0475 + (row + 0.5) * board
                    for edge in (-1, 1):
                        box(
                            x,
                            y,
                            edge * (d - 0.098),
                            w - 0.106,
                            board - 0.003,
                            0.067,
                            wood,
                        )
                        box(
                            x + edge * (w / 2 - 0.087),
                            y,
                            0,
                            0.067,
                            board - 0.003,
                            2 * d - 0.257,
                            wood,
                        )
                for j in range(16):
                    box(
                        x + 0.26 * sin(j * 17.0),
                        h * (0.26 + 0.49 * (j / 16)),
                        0.35 * cos(j * 3.7),
                        0.012 + (j % 3) * 0.006,
                        0.084 + 0.119 * (j % 7) / 7.0,
                        0.011,
                        wood,
                    )
                for z in (-d + 0.038, d - 0.038):
                    for y in (0.054, h - 0.054):
                        box(x, y, z, w - 0.018, 0.114, 0.063, oxide)
                    for j in (-1.0, 1.0):
                        box(
                            x + j * (w / 2 - 0.06),
                            h / 2,
                            z,
                            0.087,
                            h - 0.036,
                            0.061,
                            wood,
                        )
                    rod(
                        (x - i * 0.518, 0.116, z),
                        (x + i * 0.518, h - 0.114, z),
                        0.091,
                        wood,
                        0.052,
                    )
                    box(
                        x,
                        h * 0.789,
                        z + 0.034 * np.sign(z),
                        0.505,
                        0.136,
                        0.027,
                        label,
                        detail=2.0,
                    )
                for j in (-1.0, 1.0):
                    u = x + j * 0.416
                    box(u, h - 0.024, 0, 0.055, 0.067, 2 * d, steel)
                    for v in (-1.0, 1.0):
                        box(u, h / 2, v * (d - 0.012), 0.054, h, 0.036, steel)
                        box(u, h * 0.764, v * d, 0.083, 0.103, 0.049, zinc)
                    box(
                        i * (w - 0.027), h / 2, j * 0.399, 0.063, h - 0.034, 0.094, wood
                    )
                    box(
                        i * (w - 0.027),
                        h / 2 + j * (h / 2 - 0.066),
                        0,
                        0.071,
                        0.096,
                        2 * d,
                        wood,
                    )
                box(x, h - 0.04, 0, w - 0.073, 0.066, 2 * d - 0.029, wood)

    # Compact indexed primitive meshes. Correct normals for nonuniform scales.
    def basic(pipe):
        v, f = [], []
        if pipe:
            n = 8
            for j in range(n):
                a = j * pi * 2 / n
                i = 4 * j
                for s in (-1.0, 1.0):
                    p = [cos(a) * 0.5, s * 0.5, sin(a) * 0.5]
                    v.append([*p, cos(a), 0, sin(a)])
                    v.append([*p, 0, s, 0])
                k = (i + 4) % (n * 4)
                f.extend([i, i + 2, k, i + 2, k + 2, k])
                if 0 < j < n - 1:
                    f.extend([1, i + 1, k + 1, 3, k + 3, i + 3])
        else:
            for j in range(3):
                for s in (-1.0, 1.0):
                    n = ident[j] * s
                    i = len(v)
                    for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                        p = n + ident[(j + 1) % 3] * a + ident[(j + 2) % 3] * b * s
                        v.append([*(p * 0.5), *n])
                    f.extend([i, i + 1, i + 2, i, i + 2, i + 3])
        return ctx.buffer(np.array(v, "f4")), ctx.buffer(np.array(f, "i4"))

    batches = []
    for pipe, items in enumerate((prisms, tubes)):
        prim, indices = basic(pipe)
        data = np.array(items, "f4")
        packed = ctx.buffer(data, dynamic=True)
        update = _wreck_batch(packed, data, np.asarray(owners[pipe]))
        vao = ctx.vertex_array(
            prog,
            [
                (prim, "3f 3f", "p", "n"),
                (packed, "3f 3f 3f 3f 3f/i", "at", "ex", "ey", "ez", "data"),
            ],
            indices,
        )
        batches.append((vao, len(items), update))
    pilotProgram = ctx.program(
        vertex_shader=shader("pilot_v"), fragment_shader=shader("pilot_f")
    )
    signs = ctx.vertex_array(
        pilotProgram, [(ctx.buffer(np.array(lamps, "f4")), "3f 2f/i", "pos", "info")]
    )

    def draw(vp, cam, t, fl, focus, mirror, g=None):
        lost = getattr(g, "destroyed", {})
        buckling = getattr(g, "rattle", {})
        dent = (0.0, 0.0, 0.0, 0.0)
        pressure = (0.0, 0.0, 0.0)
        if mine.TOWER in buckling:
            impact, fx, fz = buckling[mine.TOWER]
            age = t - impact
            a, b = _hit_location(g, mine.TOWER, fx, fz)
            strain = ease(age, 0.0, 0.096)
            if mine.TOWER in lost:
                strain *= 1.0 - ease(t - lost[mine.TOWER][0], 0.0, 0.36)
            dent = (a, max(0.0, ground(a, b)) + 1.51, b, strain)
            pressure = (fx, fz, max(0.0, age))
        noise.use(3)
        graphics.use(4)
        assign(
            prog,
            vp=vp.T,
            cam=cam,
            flare=fl,
            focusCam=cam,
            focusHero=(0.0, -1.0, 0.0) if mirror else focus,
            hero=focus,
            tm=t,
            noiseTex=3,
            decals=4,
            dent=dent,
            pressure=pressure,
        )
        ctx.enable_only(gl.DEPTH_TEST)
        for vao, count, update in batches:
            update(t, lost, buckling)
            vao.render(instances=count)
        if not mirror:
            assign(pilotProgram, vp=vp.T, cam=cam, tm=t, drive=(0.0, 0.0, 0.0))
            ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
            ctx.blend_func = gl.ONE, gl.ONE
            ctx.fbo.depth_mask = False
            signs.render(
                gl.TRIANGLE_STRIP,
                vertices=4,
                instances=len(lamps) - 2 if 10 in lost else len(lamps),
            )
            ctx.fbo.depth_mask = True
            ctx.enable_only(gl.DEPTH_TEST)

    return draw


worksDraw = _mine_works()
