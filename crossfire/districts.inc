"""Draw the outlying districts as instanced batches. Cull by site per view."""

import districts, districts2


def _make_island_settlements():
    labels = Image.new("L", (1024, 2048))
    brush = ImageDraw.Draw(labels)
    txt = [s[-1].upper() for s in districts.SITES] + [
        "EXIT",
        "GARAGE     /     01",
        "FERRY    •    GATE   2",
        "COASTAL    RESCUE",
        "ISLAND    RESERVE",
        "TURBINE   /   DANGER",
        "EMERGENCY",
        "RECEPTION",
    ]
    for i, s in enumerate(txt):
        try:
            font = ImageFont.truetype(
                "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", 90
            )
        except OSError:
            font = ImageFont.load_default(size=61)
        if brush.textlength(s, font=font) > 950:
            font = font.font_variant(
                size=int(font.size * 950 / brush.textlength(s, font=font))
            )
        brush.rounded_rectangle(
            (9, 128 * i + 8, 1014, 128 * i + 119), radius=8, outline=255, width=4
        )
        brush.text((512, 128 * i + 70), s, font=font, anchor="mm", fill=255)
    decal = tex2(labels)
    prog = ctx.program(
        vertex_shader=shader("district_v"), fragment_shader=shader("district_f")
    )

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
                a = 2 * pi * t / 14
                return (0.5 * cos(a), y, 0.5 * sin(a), cos(a), 0, sin(a))

            for j in range(14):
                quad(pt(j, -0.5), pt(j, 0.5), pt(j + 1, 0.5), pt(j + 1, -0.5))
                for k in (-0.5, 0.5):
                    n = (0.0, 2 * k, 0.0)
                    tri((0.0, k, 0.0, *n), (*pt(j, k)[:3], *n), (*pt(j + 1, k)[:3], *n))
        else:

            def pt(j, k):
                a = j * pi / 4
                b = k * pi / 5 - pi / 2
                n = np.array((cos(a) * cos(b), sin(b), sin(a) * cos(b)))
                return (*(0.5 * n), *n)

            for j in range(8):
                for k in range(5):
                    quad(pt(j, k), pt(j, k + 1), pt(j + 1, k + 1), pt(j + 1, k))
        return np.array(verts, "f4")

    global islandPrimitives
    meshes = [ctx.buffer(primitive(i)) for i in range(3)]
    islandPrimitives=meshes
    packets = []

    def color(c):
        return tuple(k / 255.0 for k in bytes.fromhex(c))

    for room in districts.scenes:
        draws = []
        for i, parts in enumerate(room.parts):
            if not parts:
                continue
            rows = []
            ident = np.eye(3)
            for x, y, z, w, h, d, c, m, rx, ry, rz, motion, tint in parts:
                basis = (Y(ry) @ X(rx) @ Z(rz))[:3, :3] if rx or ry or rz else ident
                rows.append(
                    [x, y, z, *(basis * [w, h, d]).T.flat, *color(c), m, tint, motion]
                )
            owners=districts2.owners(room,parts)
            src=np.array(rows,'f4')
            stream=ctx.buffer(src, dynamic=True)
            vao = ctx.vertex_array(
                prog,
                [
                    (meshes[i], "3f 3f", "p", "n"),
                    (
                        stream,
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
            draws.append([vao,len(rows),stream,src,np.array(owners,"i4"),frozenset()])
        center = np.array(
            [
                room.x + (14.5 if room.i == 1 else 0),
                room.y + (10 if room.i == 2 else 5),
                room.z,
                1.0,
            ]
        )
        radius = 31 if room.i == 1 else 19
        # Stable contact shadows baked from the same furniture and wall bounds
        # as navigation. Separate masks retain soft falloff and defined feet.

        plate = Image.new("L", (384, 384))
        pen = ImageDraw.Draw(plate)
        for wx, wz, dx, dz, _, lo, hi in room.volumes:
            if lo > room.y + 0.3:
                continue
            x, z = wx - room.x, wz - room.z
            pen.rectangle(
                (
                    192 + (x - dx) * 12,
                    192 + (z - dz) * 12,
                    192 + (x + dx) * 12,
                    192 + (z + dz) * 12,
                ),
                fill=255,
            )
        shade = tex2(
            Image.blend(
                plate.filter(districts.ImageFilter.GaussianBlur(1.45)),
                plate.filter(districts.ImageFilter.GaussianBlur(6.32)),
                0.52,
            )
        )
        packets.append((center, radius, draws, room, color(room.lamp), shade))

    def draw(g, vp, cam, t, fl, focus, mirror):
        decal.use(5)
        noise.use(2)
        assign(
            prog,
            tm=t,
            cam=cam,
            vp=vp.T,
            flare=fl,
            noiseTex=2,
            stencil=5,
            focusCam=cam,
            focusHero=(0.0, -1.0, 0.0) if mirror else focus,
        )
        for center, radius, draws, room, lamps, shade in packets:
            ds = (center[0] - cam[0]) ** 2 + (center[2] - cam[2]) ** 2
            if ds > (167 + radius) ** 2:
                continue
            x, y, _, w = vp @ center
            if (
                w < -radius
                or abs(x) > w + radius * (1.0 + abs(vp[0, :3]).sum())
                or abs(y) > w + radius * (1.0 + abs(vp[1, :3]).sum())
            ):
                continue
            shade.use(6)
            assign(
                prog,
                contact=6,
                base=(room.x, room.y, room.z),
                dims=(room.w, room.h, room.d),
                lamps=lamps,
                hearths=tuple(float(districts2.LEGACY[key] not in g.gone)
                              for key in room.hearths) or (0., 0.),
            )
            for drawset in draws:
                vao,count,stream,src,owners,state=drawset
                if state!=g.gone:
                    damaged=tuple(k for k in g.gone if 30000<=k<38000)
                    rows=src[~np.isin(owners,damaged)] if damaged else src
                    count=drawset[1]=len(rows)
                    if count:stream.write(rows)
                    drawset[-1]=g.gone
                if count:vao.render(instances=count)

    return draw


drawDistricts = _make_island_settlements()
