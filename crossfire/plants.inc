"""Low ginger leaves and reeds rooted in the shallow edges of the quarry."""


def plant_mesh():
    rng = np.random.default_rng(578)
    angle, section = np.meshgrid(
        np.linspace(0, 1, 10), [-1.0, -0.14, 0.0, 0.14, 1.0], indexing="ij"
    )
    uv = np.column_stack([angle.ravel(), section.ravel()]).astype("f4")
    a = np.arange(9)[:, None] * 5 + np.arange(4)[None, :]
    ix = (a.ravel()[:, None] + [0, 5, 6, 0, 6, 1]).astype("u4")
    plants = []
    for center, spread, count, scale in [
        ((0.0, 7.23), (11.95, 0.71), 148, 1.21),
        ((-11.99, -2.8), (0.27, 8.62), 44, 0.93),
        ((12.09, -2.91), (0.29, 8.44), 46, 0.95),
        ((-2.12, -2.1), (1.04, 0.14), 12, 0.52),
        ((2.36, -2.49), (0.74, 0.14), 11, 0.43),
        ((-11.32, -11.9), (0.86, 0.18), 7, 0.42),
        ((8.02, -6.21), (0.58, 0.23), 9, 0.34),
        ((-8.28, -6.15), (0.47, 0.23), 9, 0.33),
    ]:
        for j in range(count):
            x, z = rng.uniform(-1, 1, 2) * spread + center
            h = scale * rng.uniform(0.52, 0.94)
            for k in range(11):
                phi = rng.uniform(0, 2 * pi)
                u = rng.uniform(0.13, 0.99)
                l = h * rng.uniform(0.42, 1.1)
                wide = rng.random() > 0.48
                plants.append(
                    [
                        x,
                        z,
                        phi,
                        l,
                        u,
                        rng.uniform(0.04, 0.143) if wide else 0.019,
                        rng.uniform(0.05, 1.0),
                        rng.uniform(0.6, 1.27),
                    ]
                )
    plant_shader = ctx.program(
        vertex_shader=shader("leaf"), fragment_shader=shader("blade")
    )
    data = np.array(plants, dtype="f4")
    obj = ctx.vertex_array(
        plant_shader,
        [
            (ctx.buffer(uv.tobytes()), "2f", "uv"),
            (ctx.buffer(data.tobytes()), "4f 4f/i", "plant", "blade"),
        ],
        ctx.buffer(ix.tobytes()),
    )

    def draw(VP, C, t, fl):
        ctx.enable_only(gl.DEPTH_TEST)
        noise.use(6)
        assign(plant_shader, vp=VP.T, cam=C, tm=t, flare=fl, grain=6)
        obj.render(instances=len(data))

    return draw


foliage = plant_mesh()
