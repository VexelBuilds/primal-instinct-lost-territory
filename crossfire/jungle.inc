"""Instanced rain forest. Cull by plant volume before drawing either pass."""

import jungle


def plant_index(data, points, radius, detail, limit, tags, upload, meshes, blocks=None):
    spheres=np.column_stack((points,radius,detail,limit)).astype("f4",copy=False)
    near,far=meshes
    return ctx.api.registerPlants(
        spheres,blocks,data,tags,upload.id,near.id,near.count,far.id,far.count
    )


def build_jungle():
    program = ctx.program(
        vertex_shader=shader("jungle_v"), fragment_shader=shader("jungle_f")
    )
    with np.load(ROOT / "botany.npz") as packet:
        atlas = packet["atlas"]
        size = (atlas.shape[2], atlas.shape[1], atlas.shape[0])
        tx = ctx.texture_array(size, 4, atlas.tobytes())
        tx.build_mipmaps()
        tx.filter = gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR

        def lod_pair(name, count):
            dynamic = ctx.buffer(reserve=count * 10 * 4, dynamic=True)
            objs = []
            for suffix in ("0", "1"):
                prefix = name + suffix
                vertices = ctx.buffer(packet[prefix + "_v"].tobytes())
                indices = ctx.buffer(packet[prefix + "_i"].tobytes())
                objs.append(
                    ctx.vertex_array(
                        program,
                        [
                            (
                                vertices,
                                "3f 3f 3f 3f 3f 2f",
                                "v",
                                "vn",
                                "vt",
                                "st",
                                "dye",
                                "motion",
                            ),
                            (dynamic, "4f 4f 2f/i", "rootScale", "spin", "slope"),
                        ],
                        indices,
                    )
                )
            return dynamic, objs

        groups = []
        # Local center height, bound, nominal detail radius and visible radius.
        bounds = {
            "palm": (6.1, 8.55, 38.0, 142.0),
            "fig": (8.8, 11.95, 31.0, 142.0),
            "cover": (0.85, 2.46, 25.0, 91.0),
            "plantain": (0.72, 1.71, 20.0, 69.0),
            "fern": (0.47, 1.53, 14.0, 51.0),
            "grass": (0.4, 0.91, 9.0, 32.0),
        }
        for name, data in jungle.planting().items():
            h, r, detail, limit = bounds[name]
            points = data[:, :3].copy()
            points[:, 1] += h * data[:, 3]
            radius = data[:, 3] * r
            vary = data[:, 7] * 0.059 + 0.83
            tags=None
            if name in ("fig","palm"):
                tags=np.asarray([nav.province.TREE_START+k for k,(p,s) in enumerate(jungle.SPECIES) if p==(name=="fig")],dtype='i4')
            if getattr(ctx, "fast", False):
                upload,meshes=lod_pair(name,len(data))
                groups.append(plant_index(data,points,radius,vary*detail,vary*limit,tags,upload,meshes[::-1]))
                continue
            groups.append(
                (
                    points,
                    radius,
                    data,
                    vary * detail,
                    vary * limit,
                    tags, *lod_pair(name, len(data)),
                )
            )

    def draw(vp, cam, t, fl, focus, mirror, bones,g):
        creatures=np.zeros((6,4),'f4')
        for j,a in enumerate(sorted([a for a in g.fauna if a.hp],key=lambda a:a.dist(g.x,g.z))[:6]):
            creatures[j]=(a.x,a.y,a.z,.88 if a.kind in ('dilo','raptor') else 1.81)
        tx.use(5)
        noise.use(6)
        assign(
            program,
            vp=vp.T,
            cam=cam,
            tm=t,creatures=creatures,storm=g.storm,
            flare=fl,
            focusCam=cam,
            actor=focus,hip=bones[7,:3,3],skull=bones[13,:3,3],tail=bones[75,:3,3],
            focusHero=(0.0, -2.0, 0.0) if mirror else focus,
            atlas=5,
            grain=6,
        )
        # Test four infinite side planes. Enforce the far limit per species.
        planes = np.stack([vp[3] - vp[0], vp[3] + vp[0], vp[3] - vp[1], vp[3] + vp[1]])
        planes = (planes / np.linalg.norm(planes[:, :3], axis=1)[:, None]).astype("f4")
        clip = planes[:, :3].T.copy()
        eye = np.asarray(cam, dtype="f4")
        if getattr(ctx,"fast",False):
            gone=np.fromiter(g.gone,"i4") if g.gone else None
            visible=ctx.api.renderPlants
            limit=.78 if mirror else (.74,.88,1.,1.08)[quality]
            detail=.33 if mirror else (.43,.77,1.07,1.23)[quality]
            for index in groups:
                visible(index,eye,planes,0.,limit,detail,gone)
            return
        for points, radius, data, detail, limit, tags, upload, objs in groups:
            edge = points @ clip + planes[:, 3]
            passed = (
                np.minimum(
                    np.minimum(edge[:, 0], edge[:, 1]),
                    np.minimum(edge[:, 2], edge[:, 3]),
                )
                >= -radius
            )
            if tags is not None and g.gone:
                passed &= ~np.isin(tags,tuple(g.gone))
            ids = np.flatnonzero(passed)
            if not len(ids):
                continue
            delta = points[ids] - eye
            distance = np.sqrt(np.einsum("ij,ij->i", delta, delta))
            visible = distance < limit[ids] * (0.78 if mirror else (.74,.88,1.,1.08)[quality])
            close = distance < detail[ids] * (0.33 if mirror else (.43,.77,1.07,1.23)[quality])
            order = np.argsort(distance)
            near = ids[order[close[order]]]
            far = ids[order[(~close & visible)[order]]]
            if len(near) or len(far):
                # Share a dynamic instance stream. The near draw is submitted
                # before uploading the cheaper distant mesh's instances.
                if len(near):
                    upload.write(data[near])
                    objs[1].render(instances=len(near))
                if len(far):
                    upload.write(data[far])
                    objs[0].render(instances=len(far))

    return draw


jungleDraw = build_jungle()
