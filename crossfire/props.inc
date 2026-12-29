boards = ctx.program(vertex_shader=shader("wood"), fragment_shader=shader("plank"))


def barriers():
    r = np.random.default_rng(57)
    rnd = r.uniform
    data = []

    def cube(pos, dim, spin, when, vel, omega, seed):
        for face in range(3):
            for s in [-1, 1]:
                nm = np.eye(3)[face] * s
                for a, b in [(-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)]:
                    point = nm.copy()
                    point[(face + 1) % 3] = a
                    point[(face + 2) % 3] = b
                    point = point * np.array(dim) * 0.5
                    data.append(
                        [
                            *(spin[:3, :3] @ point),
                            *(spin[:3, :3] @ nm),
                            *pos,
                            *vel,
                            *omega,
                            when,
                            seed,
                        ]
                    )

    for i, x in enumerate([-2.7, -1.35, -0.69, 0.69, 1.39, 2.9]):
        h = [1.71, 1.43, 1.13, 1.04, 1.5, 1.63][i]
        b = -1 if x < 0 else 1
        cube(
            [x, h * 0.5, -2.20],
            [0.137, h, 0.141],
            Z(rnd(-0.085, 0.085)) @ Y(rnd(-0.11, 0.11)),
            15.175 + 0.05 * abs(x) if abs(x) < 1.6 else 32,
            [2.51 * b, rnd(1, 4), rnd(2, 4)],
            [4.0, 2.9 * b, 7.1 * b],
            1.0 + rnd(0.02, 0.97),
        )
    for k, x1 in enumerate([-3.55, -1.39, -0.67, 0.066, 0.69, 1.38]):
        x2 = [-1.39, -0.67, 0.066, 0.69, 1.38, 3.45][k]
        mid = (x1 + x2) / 2
        for h in [0.38, 0.77]:
            cube(
                [mid, h + mid * 0.037, -2.294],
                [x2 - x1, 0.18, 0.075],
                Z(0.037),
                15.14 + abs(mid) * 0.045,
                [rnd(1.4, 3.7) * np.sign(mid), rnd(1.5, 6.4), rnd(3, 7)],
                r.normal(0, 7, 3),
                rnd(0.08, 0.92),
            )
    for i in range(10):
        x = -0.72 + i * 0.149
        y = 0.937 + x * 0.037
        cube(
            [x, y, -2.297],
            [0.154, 0.123, 0.083],
            Z(0.037),
            15.127 + abs(x) * 0.036,
            [rnd(1, 4.2) * np.sign(x), rnd(3.9, 7.2), rnd(2, 6.3)],
            r.normal(0, 11, 3),
            rnd(0.12, 0.98),
        )
    for x in [-2.16, -1.84, -1.668, -1.12, 1.57, 1.76, 2.12]:
        h = rnd(0.85, 1.45)
        cube(
            [x, h / 2, -2.39],
            [0.135, h, 0.084],
            Z(rnd(-0.26, 0.26)),
            15.23 + abs(x) * 0.044,
            [3.0 * np.sign(x), rnd(0.2, 3.0), rnd(0.6, 4.1)],
            r.normal(0, 6, 3),
            rnd(1.08, 1.95),
        )
    # splinter cloud
    for k in range(295):
        x = rnd(-1, 1)
        y = rnd(0.51, 1.03)
        cube(
            [x, y, -2.295],
            [rnd(0.003, 0.019), rnd(0.017, 0.23), rnd(0.004, 0.023)],
            Z(rnd(-1, 1)) @ Y(rnd(-1, 1)),
            15.13 + rnd(0.0, 0.14),
            [x * rnd(1.0, 8.0) + rnd(-0.9, 0.9), rnd(0.7, 8.2), rnd(-1.7, 6.0)],
            r.normal(0, 12, 3),
            rnd(2.03, 2.96),
        )
    return np.array(data, "f4")


barrier = ctx.vertex_array(
    boards,
    [
        (
            ctx.buffer(barriers().tobytes()),
            "3f 3f 3f 3f 3f 1f 1f",
            "p",
            "n",
            "center",
            "vel",
            "om",
            "start",
            "variation",
        )
    ],
)


def smash(t, VP, fl):
    noise.use(3)
    assign(boards, vp=VP.T, tm=t, fl=fl, noiseTex=3)
    barrier.render()
