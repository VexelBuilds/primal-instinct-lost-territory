"""Submerged view, streamed bed mesh, living vegetation and suspended particles."""


def swim_camera(g, yaw, elev, distance, side, surface):
    depth = g.dive_depth
    if not g.submerged:
        # Shorten the approach to the meniscus. The ray remains independent
        # of the orbit even when there is no room under the surface.
        surface[1] += (0.055 - surface[1]) * ease(depth, 0.0, 0.44)
        return surface
    shoulder = min(-0.105, -depth + 0.31 + 0.055 * g.aim_blend)
    pivot = np.array([g.x, shoulder, g.z])
    side += 0.09 * g.aim_blend
    distance = min(distance + 0.34 * g.aim_blend, 3.55 + 0.22 * g.walk)
    low = land.ground(g.x, g.z) + 0.24
    rise = clamp(-distance * sin(elev), low - pivot[1], -0.105 - pivot[1])
    back = distance * cos(elev)
    delta = np.array(
        [side * cos(yaw) - back * sin(yaw), rise, side * sin(yaw) + back * cos(yaw)]
    )
    # Pull toward the shoulder if a sloping riverbank, pylon or hull blocks
    # the ray. Be conservative without clamping the player's view pitch.
    cap = 1.0
    for i in range(1, 13):
        f = i / 12
        x, y, z = pivot + f * delta
        if y < land.ground(x, z) + 0.18:
            cap = max(0.08, (i - 1) / 12)
            break
    if nav.blocked(*pivot, *(pivot + cap * delta), wide=0.11, gone=g.gone):
        lo, hi = 0.0, cap
        for _ in range(5):
            mid = 0.5 * (lo + hi)
            if nav.blocked(*pivot, *(pivot + mid * delta), wide=0.11, gone=g.gone):
                hi = mid
            else:
                lo = mid
        cap = lo
    if depth < 1.95:
        for boat in g.vehicles:
            if boat.model != 7 or abs(boat.x - g.x) + abs(boat.z - g.z) > 12:
                continue
            for i in range(1, 11):
                x, y, z = pivot + delta * (cap * i / 10)
                if y < -0.74:
                    continue
                u, v = boat.local(x, z)
                if abs(u) < boat.width + 0.13 and abs(v) < boat.length + 0.1:
                    cap *= 0.1 * (i - 1)
                    break
    return pivot + cap * delta


def _soundings(x, z):
    # The metre grid reproduces exactly the playfield's triangle diagonal,
    # including the coarser four-metre mesh on the outer islands.
    n = island.CENTER
    h = island.BED[np.clip(z + n, 0, 2 * n), np.clip(x + n, 0, 2 * n)].copy()
    if hasattr(ctx, "api") and arch.active:
        far = (abs(x) > n) | (abs(z) > n)
        if far.any():
            h[far] = -4.0
            for k, (cx, cz) in enumerate(arch.CENTRES):
                u, v = x - cx + 416, z - cz + 416
                inside = far & (u >= 0) & (v >= 0) & (u < 832) & (v < 832)
                if not inside.any():
                    continue
                u, v = u[inside], v[inside]
                a, b = u // 4, v // 4
                u, v = (u % 4) * 0.25, (v % 4) * 0.25
                grid = arch.grid(k)[0]
                h[inside] = np.where(
                    u + v <= 1,
                    grid[b, a] * (1 - u - v) + grid[b, a + 1] * u + grid[b + 1, a] * v,
                    grid[b + 1, a + 1] * (u + v - 1)
                    + grid[b, a + 1] * (1 - v)
                    + grid[b + 1, a] * (1 - u),
                )
    return h


def _river_scene():
    terrain = ctx.program(
        vertex_shader=shader("silt_v"), fragment_shader=shader("silt_f")
    )
    living = ctx.program(
        vertex_shader=shader("shoal_v"), fragment_shader=shader("shoal_f")
    )
    # A single, lazily updated patch follows the player. Per-frame animation
    # runs in the vertex shader. No thousands of individual Python objects.
    n = 81
    axis = np.arange(n) - n // 2
    xx, zz = np.meshgrid(axis, axis)
    m = np.arange(n * n, dtype="i4").reshape(n, n)[:-1, :-1].ravel()
    faces = m[:, None] + np.array([[0, n, 1, 1, n, n + 1]], "i4")
    floor = ctx.buffer(reserve=n * n * 28, dynamic=True)
    bed = ctx.vertex_array(
        terrain, [(floor, "3f 3f 1f", "point0", "slope", "occlusion")], ctx.buffer(faces)
    )
    layers = []
    with np.load(ROOT / "benthos.npz") as meshes:
        for name in ("stone", "plant", "fish"):
            stream = ctx.buffer(reserve=n * n * 32, dynamic=True)
            vao = ctx.vertex_array(
                living,
                [
                    (ctx.buffer(meshes[name]), "3f 3f 3f", "point0", "normal0", "dye"),
                    (stream, "4f 4f/i", "seed", "style"),
                ],
                ctx.buffer(meshes[name + "Ix"]),
            )
            layers.append((stream, vao))
    counts = []
    tile = None

    def seed_patch(x, z):
        h = _soundings(x, z)
        dz, dx = np.gradient(h)

        # Coordinate hashing keeps clumps fixed as the player crosses tiles.
        def rand(scale):
            return np.mod(np.sin(x * 27.134 + z * 17.612 + scale) * 31891.231, 1.0)

        s, t, w, v, r, u = [rand(q) for q in (0, 4, 14, 32, 91, 141)]
        band = (
            0.5
            + 0.24 * np.sin(x * 0.73 + z * 0.31)
            + 0.25 * np.sin(z * 0.78 - x * 0.252)
        )
        near = (xx * xx + zz * zz) < 34**2
        slope = dx * dx + dz * dz
        stone = near & (h < -0.72) & (slope < 0.79) & (s < 0.043 + 0.37 * band**3)
        plant = (
            near
            & (h < -0.7)
            & (h > -14)
            & (slope < 1.55)
            & (t < 0.021 + 0.46 * (1.0 - band) ** 2)
            & ~stone
        )
        # A shoal needs a clear turning circle. Discard sites where
        # schooling would cause the trailing fish to enter the bank.
        school = near & (h < -3.6) & (v < 0.0054)
        j, i = np.nonzero(school)
        if i.size:
            room = np.maximum.reduce(
                [h[j + dz0, i + dx0] for dx0 in (-4, 0, 4) for dz0 in (-4, 0, 4)]
            )
            school[j, i] = room < np.maximum(h[j, i] * 0.52, -7.4) - 0.68

        # Contact shade follows the actual stone groups and grass roots,
        # fading away at the same distance as the instanced geometry.
        occ = (stone * (0.23 + 0.57 * w) + plant * (0.14 + 0.31 * w))
        occ += 0.17 * np.roll(occ, 1, axis=0) + 0.13 * np.roll(occ, -1, axis=1)
        floor.write(np.dstack((x, h, z, -dx, np.ones_like(h), -dz, occ)).astype("f4"))
        counts.clear()
        for i, mask in enumerate((stone, plant, school)):
            y = h[mask]
            a, b, c, k = w[mask], v[mask], r[mask], u[mask]
            if i == 2:
                y = np.maximum(y * 0.52, -7.4)
                size = 0.39 + 0.54 * a
            else:
                size = (
                    (0.24 + 1.42 * a * a)
                    if i == 0
                    else np.minimum(-y * 0.62, 0.27 + 1.25 * a)
                )
            rows = np.column_stack((x[mask], y, z[mask], size, b * 6.283, c, k, a))
            if i == 2 and len(rows):
                # Shoals turn together, with a small delay between neighbours.
                rows = np.repeat(rows, 7, axis=0)
                j = np.arange(len(rows)) % 7
                rows[:, 3] *= 0.82 + 0.25 * np.sin(4 * j)
                rows[:, 5] = j
            if len(rows):
                layers[i][0].write(rows.astype("f4"))
            counts.append(len(rows))

    def draw(g, vp, cam):
        nonlocal tile
        key = (
            int(round(cam[0] / 8)) * 8,
            int(round(cam[2] / 8)) * 8,
            bool(getattr(g, "exp", None) and g.exp.live),
        )
        if tile != key:
            seed_patch(xx + key[0], zz + key[1])
            tile = key
        noise.use(2)
        earthTex.use(4)
        assign(
            terrain,
            vp=vp.T,
            cam=cam,
            grain=2,
            sand=4,
            swimmer=(g.x, -g.dive_depth, g.z),
        )
        bed.render()
        assign(
            living, vp=vp.T, cam=cam, grain=2, tm=g.t, swimmer=(g.x, -g.dive_depth, g.z)
        )
        for kind, ((buf, vao), count) in enumerate(zip(layers, counts)):
            if count:
                assign(living, group=float(kind))
                vao.render(instances=count)

    return draw


_depth_scene = None


def draw_bed(g, vp, cam):
    global _depth_scene
    if _depth_scene is None:
        _depth_scene = _river_scene()
    _depth_scene(g, vp, cam)


def _bubbles():
    p = ctx.program(
        vertex_shader=shader("plankton_v"), fragment_shader=shader("plankton_f")
    )
    corners = np.asarray([(-1,-1),(1,-1),(-1,1),(-1,1),(1,-1),(1,1)], "f4")
    dots = ctx.vertex_array(p, [(ctx.buffer(corners), "2f", "corner")])

    def draw(g, vp, cam):
        ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
        ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
        main.depth_mask = False
        try:
            assign(
                p,
                vp=vp.T,
                cam=cam,
                tm=g.t,
                origin=(g.x, -g.dive_depth, g.z),
                swim=(g.vx, g.swim_vy, g.vz),
                yaw=g.facing,
                kind=0.0,
                age=0.0,
                target=(0.0, 0.0, 0.0),
            )
            dots.render(instances=860 if quality else 460)
            assign(p, kind=1.0)
            dots.render(instances=26)
            # Trapped air escapes from the two upper door seals.
            for c in getattr(g,"vehicles",()):
                if not c.immersion or c.y>-.75 or abs(c.x-cam[0])+abs(c.z-cam[2])>28:continue
                s,a=sin(c.yaw),cos(c.yaw)
                if not c.sunk or g.t<getattr(c,"land_time",-20.)+11:
                    assign(p,kind=3.,origin=(c.x,c.y+1.,c.z),yaw=c.yaw,target=(c.width,1.,0.))
                    dots.render(instances=72 if not c.sunk else 21)
                if c.lights and c.health>40:
                    assign(p,kind=5.,origin=(c.x+s*c.length,c.y+1.,c.z-a*c.length),yaw=c.yaw,target=(c.head[0],c.pitch,0.))
                    dots.render(instances=132)
                age=g.t-getattr(c,"land_time",-12.)
                if age<5:
                    assign(p,kind=4.,age=age,origin=(c.x,c.y+.26,c.z))
                    dots.render(instances=49)
            for t, start, end, *_ in g.traces[-7:]:
                if g.t - t < 0.74 and start[1] < 0:
                    assign(p, kind=2.0, age=g.t - t, origin=start, target=end)
                    dots.render(instances=78)
        finally:
            main.depth_mask = True
            ctx.enable_only(gl.DEPTH_TEST)

    return draw


water_particles = _bubbles()
