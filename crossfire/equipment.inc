# Breakers, lift and loading piers. One batched draw each for steelwork and piping.
def _make_equipment():
    from PIL import Image, ImageFont, ImageDraw

    stencil = Image.new("L", (768, 768))
    painter = ImageDraw.Draw(stencil)

    def label(x, y, name, size, compact=False):
        try:
            fname = "DIN Condensed Bold" if compact else "Arial Bold"
            font = ImageFont.truetype(
                "/System/Library/Fonts/Supplemental/" + fname + ".ttf", size
            )
        except OSError:
            font = ImageFont.load_default(size=size)
        painter.text((x, y), name, font=font, fill=255, anchor="mm")

    for j in range(2):
        y = 256 * j
        painter.polygon([(30, y + 217), (120, y + 28), (211, y + 217)], fill=255)
        painter.polygon([(56, y + 201), (120, y + 65), (185, y + 201)], fill=0)
        painter.polygon(
            [
                (139, y + 96),
                (114, y + 96),
                (93, y + 153),
                (117, y + 146),
                (103, y + 186),
                (149, y + 131),
                (121, y + 135),
            ],
            fill=255,
        )
        painter.rectangle((242, y + 28, 250, y + 218), fill=255)
        label(413, y + 131, "0" + str(j + 1), 222, True)
        label(643, y + 88, "HV", 74)
        label(643, y + 163, "480 V", 55)
    for x in (100, 668):
        painter.polygon(
            [
                (x, 550),
                (x - 77, 630),
                (x - 77, 673),
                (x, 600),
                (x + 77, 673),
                (x + 77, 630),
            ],
            fill=255,
        )
        painter.polygon(
            [
                (x, 624),
                (x - 77, 704),
                (x - 77, 747),
                (x, 674),
                (x + 77, 747),
                (x + 77, 704),
            ],
            fill=255,
        )
    label(384, 637, "LIFT", 177)
    marks = tex2(stencil)
    global fixtures
    prog = fixtures = ctx.program(
        vertex_shader=shader("equipment_v"), fragment_shader=shader("equipment_f")
    )
    # Codes for materials and groups are unpacked in the vertex pass.
    (
        RAW,
        BLACK,
        PAINT,
        IRON,
        BAND,
        ZINC,
        MESH,
        LIT,
        SWITCH,
        PLATE,
        CONCRETE,
        BULB,
        CHECK,
        RUBBER,
    ) = range(14)
    prisms = []
    pipes = []
    lights = []
    rng = np.random.default_rng(901)
    I = np.eye(3)

    def part(dest, pos, d, mat, rotation=I, lever=0):
        dest.append(
            [
                *(np.array(pos) + origin),
                *(rotation[:3, :3] * np.array(d)).T.flat,
                mat,
                group,
                lever,
                rng.uniform(0.83, 1.12),
            ]
        )

    def box(x, y, z, w, h, d, mat, rot=I, lever=0):
        part(prisms, (x, y, z), (w, h, d), mat, rot, lever)

    def tube(x, y, z, r, h, mat, rot=I, lever=0):
        part(pipes, (x, y, z), (r * 2, h, r * 2), mat, rot, lever)

    def strut(a, b, w, mat=RAW, d=None, round=False, lever=0):
        a = np.array(a)
        b = np.array(b)
        v = b - a
        h = np.linalg.norm(v)
        y = v / h
        x = unit(np.cross(y, [1, 0, 0] if abs(y[2]) > 0.9 else [0, 0, 1]))
        z = np.cross(x, y)
        part(
            pipes if round else prisms,
            0.5 * (a + b),
            (w, h, w if d is None else d),
            mat,
            np.stack((x, y, z), axis=1),
            lever,
        )

    def cord(a, b, sag, r):
        last = np.array(a)
        for u in np.linspace(0.067, 1, 15):
            p = (1.0 - u) * np.array(a) + u * np.array(b)
            p[1] -= 4 * u * (1.0 - u) * sag
            strut(last, p, r, RUBBER, round=True)
            last = p

    def lamp(x, y, z, radius):
        lights.append([*(np.array([x, y, z]) + origin), group, radius])

    def bolt(x, y, z, r=0.017):
        tube(x, y, z, r, 0.017, ZINC, X(pi / 2))

    for group in (1, 2):
        side = group * 2 - 3
        origin = np.array([side * 8.4, 0.0, -5.8])
        # Lugged concrete footing and protective steel bollards.
        box(0, 0.036, 0, 1.17, 0.37, 0.79, CONCRETE)
        box(0, 0.238, 0, 1.14, 0.065, 0.71, IRON)
        for s in (-1, 1):
            tube(0.46 * s, 0.55, 0.278, 0.055, 1.2, PAINT)
            for h in (0.33, 1.03):
                tube(0.46 * s, h, 0.278, 0.0565, 0.099, BLACK)
            tube(0.46 * s, 0.295, 0.278, 0.09, 0.11, RAW)
            tube(0.46 * s, 1.148, 0.278, 0.059, 0.022, ZINC)
            box(0.317 * s, 0.523, -0.114, 0.105, 0.64, 0.184, RAW)
            box(0.317 * s, 0.301, -0.114, 0.176, 0.047, 0.29, ZINC)
            tube(0.414 * s, 1.012, -0.167, 0.038, 1.43, IRON)
            for h in (0.39, 0.74, 1.6):
                tube(0.414 * s, h, -0.167, 0.047, 0.067, ZINC)
        for j in range(4):
            x = (j - 1.5) * 0.109
            tube(x, 0.77 - 0.314, 0, 0.032, 0.59, BLACK)
            tube(x, 0.643, 0, 0.051, 0.09, ZINC)
        # Dark weathersealed electrical box and orange service door.
        box(0, 1.27, 0, 0.786, 1.2, 0.45, RAW)
        box(0, 0.695, 0, 0.817, 0.094, 0.49, IRON)
        box(0, 1.295, 0.228, 0.711, 1.108, 0.041, RUBBER)
        box(0, 1.295, 0.25, 0.678, 1.076, 0.044, PAINT)
        box(0, 1.295, -0.239, 0.693, 1.066, 0.033, IRON)
        box(0, 1.637, 0.276, 0.564, 0.188, 0.016, PLATE)
        box(0, 1.632, -0.258, 0.57, 0.19, 0.016, PLATE, Y(pi))
        for s in (-1, 1):
            for y in (0.8, 1.771):
                bolt(s * 0.298, y, 0.275, 0.019)
            box(0.383 * s, 1.396, 0, 0.04, 0.6, 0.31, PAINT)
            for k in range(7):
                box(
                    0.408 * s,
                    1.22 + 0.052 * k,
                    0,
                    0.032,
                    0.032,
                    0.276,
                    RAW,
                    Z(-0.32 * s),
                )
        for y in (1.01, 1.556):
            tube(-0.349, y, 0.255, 0.026, 0.156, IRON)
            box(0.344, y, 0.249, 0.054, 0.101, 0.061, ZINC)
        # Raised, shielded power switch. Throw rotates upward while charging.
        box(0, 1.273, 0.295, 0.427, 0.448, 0.064, BLACK)
        box(0, 1.273, 0.339, 0.32, 0.39, 0.041, RAW)
        box(0, 1.285, 0.362, 0.064, 0.29, 0.02, RUBBER)
        for s in (-1, 1):
            box(s * 0.026, 1.412, 0.377, 0.012, 0.054, 0.012, ZINC)
            box(0.213 * s, 1.284, 0.34, 0.028, 0.49, 0.131, IRON)
            tube(0.103 * s, 1.286, 0.385, 0.046, 0.058, ZINC, Z(0.5 * pi))
            strut(
                (0.076 * s, 1.286, 0.385), (0.076 * s, 1.145, 0.5), 0.042, ZINC, lever=1
            )
        tube(0, 1.145, 0.5, 0.041, 0.285, SWITCH, Z(0.5 * pi), 1)
        for s in (-1, 1):
            tube(0.145 * s, 1.145, 0.5, 0.046, 0.02, BLACK, Z(0.5 * pi), 1)
        for y in (0.832, 0.871, 0.91, 0.949):
            box(0, y, 0.283, 0.448, 0.021, 0.032, RAW, X(0.38))
        box(0, 1.873, 0, 0.868, 0.065, 0.56, IRON)
        box(0, 1.926, 0, 0.908, 0.057, 0.6, PAINT)
        box(0, 1.887, 0.288, 0.872, 0.089, 0.03, BAND)
        for h, r, mat, l in [
            (1.986, 0.125, BLACK, 0.078),
            (2.038, 0.114, ZINC, 0.025),
            (2.119, 0.098, LIT, 0.169),
            (2.211, 0.106, BLACK, 0.026),
        ]:
            tube(0, h, 0, r, l, mat)
        for i in range(6):
            a = i * pi / 3
            tube(0.101 * cos(a), 2.124, 0.101 * sin(a), 0.007, 0.18, IRON)
        lamp(0, 2.123, 0, 0.52)
        for i in (-1, 1):
            cord(
                (0.2 * side, 0.688, -0.077 + i * 0.067),
                (1.1 * side, -0.076, i * 0.25),
                0.10,
                0.048,
            )
    # Four guided runners, battered outriggers and a stationary sheave housing.
    origin = np.array([-11.38, 0.0, -15.20])
    group = 4
    for s in (-1, 1):
        for zz in (-1.286, 1.286):
            x = 1.69 * s
            box(x, 0.102, zz, 0.56, 0.55, 0.58, CONCRETE)
            box(x, 0.417, zz, 0.47, 0.147, 0.47, IRON)
            box(x, 5.22, zz, 0.185, 9.69, 0.207, RAW)
            for k in (-1, 1):
                box(x + 0.105 * k, 5.22, zz, 0.036, 9.69, 0.286, IRON)
            for h in (0.74, 2.6, 4.4, 6.2, 8.0, 9.8):
                box(x, h, zz, 0.28, 0.246, 0.318, RAW)
                if zz > 0:
                    for j in (-1, 1):
                        bolt(x + 0.076 * j, h, zz + 0.16, 0.028)
            box(x, 1.091, zz + 0.114, 0.18, 1.083, 0.052, BAND)
        for j in range(5):
            y = 0.78 + 1.8 * j
            box(1.69 * s, y, 0, 0.134, 0.124, 2.57, IRON)
            for d in (-1, 1):
                strut(
                    (1.69 * s, y, -1.28 * d),
                    (1.69 * s, y + 1.8, 1.28 * d),
                    0.102,
                    IRON,
                    0.073,
                )
                if s == 1:
                    strut(
                        (-1.69 * d, y, -1.48),
                        (1.69 * d, y + 1.8, -1.48),
                        0.074,
                        RAW,
                        0.072,
                    )
        box(1.69 * s, 9.938, 0, 0.343, 0.38, 3.137, RAW)
        for k in (-1, 1):
            tube(1.411 * s, 4.999, k * 1.142, 0.037, 9.96, ZINC)
            group = 5
            tube(0.824 * s, 6.45, 0.127 * k, 0.03, 7.22, RUBBER)
            group = 4
    for z in (-1.294, 1.294):
        box(0, 9.93, z, 3.881, 0.348, 0.296, IRON)
        box(0, 10.14, z, 3.94, 0.066, 0.354, RAW)
    box(0, 10.367, 0, 2.48, 0.553, 1.28, RAW)
    # Boarding lip and emergency rails.
    box(0, 0.047, 1.678, 3.012, 0.245, 0.73, RAW)
    box(0, 0.187, 1.678, 3.12, 0.052, 0.805, CHECK)
    box(0, 0.097, 2.084, 3.06, 0.152, 0.024, BAND)
    for s in (-1, 1):
        box(1.427 * s, 0.616, 1.981, 0.064, 0.899, 0.064, PAINT)
        for y in (0.718, 1.063):
            box(1.427 * s, y, 1.746, 0.062, 0.054, 0.635, PAINT)
    # Moving cage, open to the water on its front face.
    group = 3
    box(0, 0.163, 0, 2.805, 0.252, 2.608, RAW)
    box(0, 0.149, 1.321, 2.815, 0.177, 0.07, BAND)
    box(0, 0.309, 0, 2.787, 0.06, 2.61, CHECK)
    box(0, 1.552, -1.271, 2.74, 2.48, 0.036, MESH)
    for y in (0.445, 1.366, 2.744):
        box(0, y, -1.264, 2.766, 0.147, 0.105, PAINT)
    for s in (-1, 1):
        box(1.336 * s, 1.552, 0, 0.035, 2.48, 2.461, MESH)
        for z in (-1.25, 1.25):
            box(1.337 * s, 1.619, z, 0.126, 2.7, 0.129, PAINT)
        for y in (0.45, 1.357, 2.699):
            box(1.336 * s, y, 0, 0.102, 0.162, 2.59, PAINT)
        for z in (-1.146, 1.146):
            for y in (0.633, 2.52):
                box(1.401 * s, y, z, 0.19, 0.248, 0.249, IRON)
        tube(1.21 * s, 1.617, 1.299, 0.028, 1.438, ZINC)
        for y in (0.925, 2.301):
            box(1.255 * s, y, 1.283, 0.126, 0.069, 0.066, RAW)
        box(1.08 * s, 2.656, 1.357, 0.292, 0.106, 0.079, LIT)
        lamp(1.08 * s, 2.656, 1.393, 0.5)
        box(0.722 * s, 2.77, 0.094, 0.566, 0.072, 0.122, BULB)
    box(0, 2.882, 0, 2.787, 0.176, 2.673, RAW)
    box(0, 2.963, 0, 2.864, 0.061, 2.721, PAINT)
    box(0, 2.656, 1.263, 2.764, 0.33, 0.133, IRON)
    box(0, 2.663, 1.35, 0.946, 0.316, 0.043, PLATE)
    for s in (-1, 1):
        box(0.892 * s, 2.886, 1.362, 0.899, 0.122, 0.033, BAND)
    # Flooded industrial quay. Kept below the horizon wherever possible.
    group = 0
    for s in (-1, 1):
        origin = np.array([s * 12.849, 0.0, 0.0])
        for j in (0,1,4,5,6):
            z = 5.8 - 3.55 * j
            h = rng.uniform(0.78, 1.11)
            tube(0, h * 0.46, z, 0.174, h * 1.13, IRON)
            tube(0, h, z, 0.194, 0.113, RAW)
            tube(0, h - 0.196, z, 0.18, 0.118, PAINT)
            box(1.14 * s, 0.294, z, 2.23, 0.166, 0.2, RAW)
            if j in (1,6):
                continue
            box(1.154 * s, 0.408, z - 1.775, 1.87, 0.121, 3.55, CHECK)
            box(0.295 * s, 0.297, z - 1.775, 0.094, 0.327, 3.55, IRON)
            # Edge kick plates and cable channels, with low guard rails.
            box(0.36 * s, 0.491, z - 1.775, 0.085, 0.157, 3.55, RAW)
            box(1.971 * s, 0.946, z, 0.077, 1.066, 0.077, PAINT)
            for y in (0.98, 1.473):
                box(1.971 * s, y, z - 1.775, 0.056, 0.065, 3.576, PAINT)
            if j % 2:
                box(1.205 * s, 0.704, z - 1.776, 0.834, 0.465, 1.796, RAW)
                for d in (-1, 1):
                    box(
                        1.205 * s,
                        0.712,
                        z - 1.776 + d * 0.646,
                        0.858,
                        0.51,
                        0.075,
                        IRON,
                    )

    # Pipe rail, pilings and fallen timber along the flooded rear berm.
    origin = np.array([0.0, 0.0, 8.01])
    for k in (0,1,2,6,7,8):
        x = -12.4 + 3.1 * k
        tube(x, 0.41, 0.0, 0.173, 1.05, IRON)
        tube(x, 0.925, 0.0, 0.19, 0.105, RAW)
        tube(x, 0.774, 0.0, 0.175, 0.085, PAINT)
        if k in (2,8):
            continue
        box(x + 1.55, 0.323, 0.0, 3.1, 0.306, 0.28, RAW)
        if k not in (2, 5):
            box(x + 1.55, 0.677, 0.04, 3.2, 0.088, 0.101, IRON)
    for x in (-9.3, 9.3):
        box(x, 0.19, 0.66, 6.3, 0.44, 1.35, CONCRETE)
    for x in (-7.4, -6.7, 6.71, 7.81):
        box(x, 0.771, 0.77, 0.817, 0.767, 0.877, RAW)
        for v in (-0.324, 0.324):
            box(x + v, 0.769, 0.77, 0.069, 0.797, 0.913, IRON)

    # Build reusable primitive meshes once.
    def surface(round):
        vertices = []

        def tri(p, n):
            vertices.append([*p, *n])

        if not round:
            for i in range(3):
                for sign in (-1.0, 1.0):
                    n = I[i] * sign
                    for x, y in ((-1, -1), (1, -1), (1, 1), (1, 1), (-1, 1), (-1, -1)):
                        p = n.copy()
                        p[(i + 1) % 3] = x
                        p[(i + 2) % 3] = y
                        tri(p * 0.5, n)
        else:
            for j in range(12):
                a = j * pi / 6
                b = (j + 1) * pi / 6
                p = np.array([cos(a), 0, sin(a)])
                q = np.array([cos(b), 0, sin(b)])
                for h in (-1.0, 1.0):
                    n = I[1] * h
                    tri(n * 0.5, n)
                    tri((n + p) * 0.5, n)
                    tri((n + q) * 0.5, n)
                for v, h in ((p, 1), (p, -1), (q, -1), (q, -1), (q, 1), (p, 1)):
                    tri((v + I[1] * h) * 0.5, v)
        return ctx.buffer(np.array(vertices, "f4").tobytes())

    batches = []
    for round, items in enumerate((prisms, pipes)):
        instances = ctx.buffer(np.array(items, "f4").tobytes())
        vao = ctx.vertex_array(
            prog,
            [
                (surface(round), "3f 3f", "p", "n"),
                (instances, "3f 3f 3f 3f 4f/i", "center", "ex", "ey", "ez", "code"),
            ],
        )
        batches.append((vao, len(items)))
    lamp_prog = ctx.program(
        vertex_shader=shader("pilot_v"), fragment_shader=shader("pilot_f")
    )
    lamp_instances = ctx.buffer(np.array(lights, "f4").tobytes())
    lamp_batch = ctx.vertex_array(
        lamp_prog, [(lamp_instances, "3f 2f/i", "pos", "info")]
    )

    def draw(VP, C, t, fl, states, car, reflection=False):
        ctx.enable_only(gl.DEPTH_TEST)
        noise.use(3)
        marks.use(4)
        drive = (float(states[0]), float(states[1]), float(car))
        assign(
            prog,
            vp=VP.T,
            cam=C,
            flare=fl,
            noiseTex=3,
            decals=4,
            tm=t,
            drive=drive,
        )
        for vao, count in batches:
            vao.render(instances=count)
        if reflection:
            return
        assign(lamp_prog, vp=VP.T, cam=C, tm=t, drive=drive)
        ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
        ctx.blend_func = gl.ONE, gl.ONE
        ctx.fbo.depth_mask = False
        lamp_batch.render(gl.TRIANGLE_STRIP, vertices=4, instances=len(lights))
        ctx.fbo.depth_mask = True
        ctx.enable_only(gl.DEPTH_TEST)

    return draw


equipment = _make_equipment()
