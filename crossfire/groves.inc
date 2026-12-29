"""Cull habitats in two stages, then stream only visible plants to the GPU."""

import groves


def _grove_cells(data, height, radius, detail, reach,tags=None,stream=None,meshes=None):
    # Sort each species into contiguous 12 m stands. Vectorized page tests
    # spare the driver from visiting the full island twice per frame.
    key = (np.floor(data[:, 0] / 12) + 256 * np.floor(data[:, 2] / 12)).astype("i4")
    order = np.argsort(key)
    _, start, count = np.unique(key[order], return_index=True, return_counts=True)
    data = data[order]
    if tags is not None:tags=tags[order]
    centres = data[:, :3].copy()
    centres[:, 1] += height * data[:, 3]
    extent = data[:, 3] * radius
    lo = np.minimum.reduceat(centres, start, axis=0)
    hi = np.maximum.reduceat(centres, start, axis=0)
    page = (lo + hi) * 0.5
    pageR = np.linalg.norm(hi - lo, axis=1) * 0.5 + np.maximum.reduceat(extent, start)
    vary = 0.84 + data[:, 7] * 0.051
    far2 = (vary * reach) ** 2
    near2 = (vary * detail) ** 2

    if getattr(ctx,"fast",False):
        blocks=np.empty((len(start),6),"f4")
        blocks[:,:3]=page
        blocks[:,3]=pageR
        blocks.view("u4")[:,4]=start
        blocks.view("u4")[:,5]=count
        return plant_index(data,centres,extent,near2,far2,tags,stream,meshes,blocks),reach

    def visible(eye, clip, bias, mirror, gone):
        cutoff = (0.36,0.48,0.58,0.62)[quality] if mirror else (.68,.86,1.,1.07)[quality]
        delta = page - eye
        test = (
            np.einsum("ij,ij->i", delta, delta) < (pageR + 1.162 * reach * cutoff) ** 2
        )
        blocks = np.flatnonzero(test)
        side = page[blocks] @ clip + bias
        blocks = blocks[
            np.minimum(
                np.minimum(side[:, 0], side[:, 1]), np.minimum(side[:, 2], side[:, 3])
            )
            >= -pageR[blocks]
        ]
        if not len(blocks):
            return None
        # Expand the selected ranges into one compact array of instance ids.
        lengths = count[blocks]
        runs = np.cumsum(lengths)
        ids = np.arange(runs[-1]) + np.repeat(start[blocks] + lengths - runs, lengths)
        points = centres[ids]
        edge = points @ clip + bias
        passed = (
            np.minimum(
                np.minimum(edge[:, 0], edge[:, 1]), np.minimum(edge[:, 2], edge[:, 3])
            )
            >= -extent[ids]
        )
        delta = points - eye
        dd = np.einsum("ij,ij->i", delta, delta)
        pick = np.flatnonzero(passed & (dd < far2[ids] * cutoff * cutoff))
        if not len(pick):
            return None
        ordered = pick[np.argsort(dd[pick])]
        idx = ids[ordered]
        if tags is not None and gone:
            keep=~np.isin(tags[idx],tuple(gone))
            idx,ordered=idx[keep],ordered[keep]
        close = dd[ordered] < near2[idx] * (0.08 if mirror else (.18,.62,1.12,1.46)[quality])
        return data[idx[close]], data[idx[~close]]

    return visible


def _build_groves():
    program = ctx.program(
        vertex_shader=shader("jungle_v"), fragment_shader=shader("grove_f")
    )
    # Height offset, bounds, distance for high detail, distance limit.
    volume = {
        "fig": (9.1, 12.0, 30.0, 145.0),
        "palm": (6.0, 8.2, 33.0, 151.0),
        "cover": (0.84, 2.45, 21.0, 69.0),
        "plantain": (0.60, 1.69, 15.0, 52.0),
        "fern": (0.39, 1.52, 12.0, 39.0),
        "grass": (0.32, 0.94, 8.0, 27.0),
    }
    stream = ctx.buffer(reserve=8192 * 10 * 4, dynamic=True)
    draws = []
    outer=[]
    seeds=[]
    with np.load(ROOT / "botany.npz") as packet:
        atlas = packet["atlas"]
        tex = ctx.texture_array(atlas.shape[:3][::-1], 4, atlas.tobytes())
        tex.build_mipmaps()
        tex.filter = gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR
        for name, data in groves.planting().items():
            vaos = []
            for lod in ("1", "0"):
                mesh = name + lod
                verts = packet[mesh + "_v"]
                if mesh == "fig1":
                    # Shorten the dangling aerial roots so high canopy beside
                    # a cutting does not send a stem through the road surface.
                    vine = (verts[:, 11] == 0) & (verts[:, 14] == np.float32(0.101))
                    verts[vine, 1] += np.maximum(0.0, 6.4 - verts[vine, 1]) * 0.69
                vaos.append(
                    ctx.vertex_array(
                        program,
                        [
                            (
                                ctx.buffer(verts),
                                "3f 3f 3f 3f 3f 2f",
                                "v",
                                "vn",
                                "vt",
                                "st",
                                "dye",
                                "motion",
                            ),
                            (stream, "4f 4f 2f/i", "rootScale", "spin", "slope"),
                        ],
                        ctx.buffer(packet[mesh + "_i"]),
                    )
                )
            tags=None
            if name in ("fig","palm"):
                tags=np.asarray([nav.province.TREE_START+len(jungle.TREES)+k for k,(p,s) in enumerate(groves.SPECIES) if p==(name=="palm")],dtype='i4')
            if hasattr(ctx,"api"):
                import arch
                seeds.append((name,data,vaos))
            data = data[data[:, 1] >= 0]
            draws.append((_grove_cells(data, *volume[name],tags,stream,vaos), vaos))

    if seeds:
        def outer_plants():
            for label,source,meshes in seeds:
                plants=arch.trees(label,source)
                outer.append((_grove_cells(plants,*volume[label],arch.trunk_ids(label,plants),stream,meshes),meshes))
        distant = {}
        def stream_trees(i):
            if i not in distant:
                groups = []
                for label,source,meshes in seeds:
                    plants = arch.frontiers.trees(i-4, label, source, arch.grid(i))
                    if not len(plants):
                        continue
                    tags=arch.trunk_ids(label, plants, 30000+(i-4)*8000)
                    groups.append((_grove_cells(plants,*volume[label],tags,stream,meshes),meshes))
                distant[i]=groups
            return distant[i]
        arch.loaders.append(outer_plants)
    def draw(g, vp, cam, t, fl, focus, mirror, bones):
        planes = np.array(
            [vp[3] - vp[0], vp[3] + vp[0], vp[3] - vp[1], vp[3] + vp[1]], "f4"
        )
        planes /= np.linalg.norm(planes[:, :3], axis=1, keepdims=True)
        clip = planes[:, :3].T.copy()
        eye = np.asarray(cam, dtype="f4")
        tex.use(5)
        noise.use(6)
        nearby = np.zeros((6, 4), "f4")
        for j, a in enumerate(
            sorted(
                (a for a in g.fauna if a.hp and a.dist(g.x, g.z) < 25.0),
                key=lambda a: a.dist(g.x, g.z),
            )[:6]
        ):
            nearby[j] = (a.x, a.y, a.z, 0.88 if a.kind in ("dilo", "raptor") else 1.81)
        riding = getattr(g, "ride", None) is not None
        if riding:
            nearby[-1] = (g.x, g.floor + 0.44, g.z, 2.0)
        assign(
            program,
            vp=vp.T,
            cam=cam,
            tm=t,
            creatures=nearby,
            storm=g.storm,
            flare=fl,
            actor=focus,
            hip=bones[7, :3, 3],
            skull=bones[13, :3, 3],
            tail=bones[75, :3, 3],
            focusHero=(0.0, -2.0, 0.0) if mirror else focus,
            driver=float(riding),
            atlas=5,
            grain=6,
        )
        selected=outer if outer and arch.active and max(abs(cam[0]),abs(cam[2]))>460 else draws
        if selected is outer and outer:
            index=arch.zone(cam[0],cam[2])
            if index>=4:
                selected=stream_trees(index)
        if getattr(ctx,"fast",False):
            gone=np.fromiter(g.gone,"i4") if g.gone else None
            visible=ctx.api.renderPlants
            limit=(.36,.48,.58,.62)[quality] if mirror else (.68,.86,1.,1.07)[quality]
            detail=.08 if mirror else (.18,.62,1.12,1.46)[quality]
            for (index,reach),_ in selected:
                visible(index,eye,planes,1.162*reach*limit,limit,detail,gone)
            return
        for visible, vaos in selected:
            groups = visible(eye, clip, planes[:, 3], mirror,g.gone)
            if groups is None:
                continue
            for rows, vao in zip(groups, vaos):
                if not len(rows):
                    continue
                stream.write(rows)
                vao.render(instances=len(rows))

    return draw


drawGroves = _build_groves()
