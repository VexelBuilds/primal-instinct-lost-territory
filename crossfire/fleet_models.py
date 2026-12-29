"""Additional expedition vehicles. All axes are shared with the driver IK.
The hull and moving parts are baked as a single rigged mesh per vehicle.
"""

from motor_mesh import (
    np,
    pi,
    sin,
    cos,
    Y,
    Mesh,
    cockpit,
    running_gear,
    wheel_center,
    spec,
    paint,
    head,
    tail,
    seat,
    black,
    rubber,
    iron,
    gray,
    alloy,
    silver,
    ivory,
    chrome,
    side,
    mesh,
    glass,
    normalize,
    grid,
)


def shell(m, rows, tint, surface=paint, n=14):
    """Loft elliptical transverse frames into a tapered closed shell."""
    angle = np.arange(n) * 2 * pi / n
    p = np.array(
        [
            np.column_stack(
                (width * np.cos(angle), height + radius * np.sin(angle), np.full(n, z))
            )
            for z, height, width, radius in rows
        ]
    )
    normals = normalize(
        np.cross(np.roll(p, -1, axis=1) - np.roll(p, 1, axis=1), np.gradient(p, axis=0))
    )
    m.push(p, normals, grid(len(rows), n), tint, surface)
    cap = np.array([[0, i, i + 1] for i in range(1, n - 1)])
    for ring, d in ((p[0], -1), (p[-1], 1)):
        m.push(ring, np.tile([0, 0, d], (n, 1)), cap, tint, surface)


def wheel(m, rim, i, x, y, z, scale, s, skinny=False):
    v, f = rim
    data = v.copy()
    R = Y(pi * 0.5 * s)[:3, :3].T
    data[:, :3] = (v[:, :3] @ R) * [scale * (0.56 if skinny else 1), scale, scale] + [
        x,
        y,
        z,
    ]
    data[:, 3:6] = v[:, 3:6] @ R
    data[:, 10] = i
    m.data.append(data)
    m.indices.append(f + m.count)
    m.count += len(data)


def truck(m, k):
    """Long wheelbase undercarriage, custom grille, light units and bed."""
    army, armored = k == 2, k == 6
    paintwork = {2: "697052", 5: "32678a", 6: "706b5e"}[k]
    contrast = {2: "474f38", 5: "f4b434", 6: "363c38"}[k]
    box, tube, disc = m.box, m.tube, m.disc
    hub, y, z, scale, px, hy, pz = spec(k)
    length, width = {2: (2.72, 1.07), 5: (2.45, 0.91), 6: (2.55, 1.08)}[k]
    hood = hy + (0.41 if armored else 0.276)
    face = length - 0.20
    rear = length - 0.125
    side_mark = {2: 5, 5: 6, 6: 7}[k]
    cockpit(m, k)
    running_gear(m, k)
    box(0, y + 0.17, 0, width * 1.72, 0.23, length * 1.81, iron, bevel=0.047)
    # Sloped bonnet, separate grille surround, vents and bull bar.
    box(
        0,
        hood - 0.33,
        -(face + 0.67) * 0.5,
        width * 1.65,
        0.68,
        face - 0.66,
        paintwork,
        paint,
        bevel=0.087,
    )
    box(
        0,
        hood - 0.026,
        -(face + 0.66) * 0.5,
        width * 1.62,
        0.14,
        face - 0.67,
        paintwork,
        paint,
        rx=-0.07,
        bevel=0.053,
    )
    box(0, hood - 0.27, -face, 0.959, 0.485, 0.083, iron, mesh, bevel=0.034)
    for i in range(-3, 4):
        box(
            0,
            hood - 0.27 + i * 0.061,
            -face - 0.05,
            0.92,
            0.021,
            0.041,
            alloy if k == 5 else gray,
            chrome,
            rx=0.2,
        )
    for s in (-1, 1):
        for i in range(7):
            box(
                0.51 * s,
                hood + 0.062 - i * 0.004,
                -1.04 - i * 0.064,
                0.237,
                0.02,
                0.04,
                black,
                mesh,
                rx=-0.12,
            )
        box(s * 0.69, hood - 0.256, -face, 0.368, 0.256, 0.109, black, bevel=0.036)
        for j in [-1, 1]:
            disc(
                s * (0.671 + j * 0.079),
                hood - 0.24,
                -face - 0.069,
                0.071,
                0.041,
                ivory,
                head,
            )
        disc(s * 0.795, hood - 0.435, -face - 0.017, 0.049, 0.052, "fabc41", side)
        tube(
            [
                (s * 0.939, 0.66, -face - 0.102),
                (s * 0.616, 0.84, -face - 0.127),
                (s * 0.52, hood - 0.057, -face - 0.14),
                (0, hood - 0.057, -face - 0.14),
            ],
            0.044,
            iron,
            chrome,
        )
        tube(
            [
                (s * 0.76, 0.526, -face - 0.141),
                (s * 0.755, 0.4, -face - 0.182),
                (s * 0.612, 0.4, -face - 0.177),
                (s * 0.611, 0.56, -face - 0.121),
            ],
            0.028,
            "c36524",
            paint,
        )
        # Larger radius tyre flares with separate caps.
        for j in (-1, 1):
            box(
                s * hub,
                y * 2 + 0.134,
                j * z,
                0.409,
                0.151,
                0.95,
                paintwork,
                paint,
                bevel=0.06,
            )
            for a in (-1, 1):
                box(
                    s * hub,
                    y * 2 + 0.019,
                    j * z + a * 0.55,
                    0.409,
                    0.118,
                    0.395,
                    iron,
                    rx=a * 0.91,
                    bevel=0.038,
                )
            box(s * hub, y * 0.991, j * z + 0.65, 0.38, 0.546, 0.042, rubber, rx=0.085)
        box(
            s * (width - 0.207),
            hy - 0.137,
            pz - 0.08,
            0.163,
            0.489,
            1.532,
            paintwork,
            paint,
            bevel=0.033,
        )
        box(
            s * (width - 0.118),
            hy - 0.22,
            pz - 0.08,
            0.021,
            0.09,
            1.461,
            contrast,
            paint,
        )
        box(
            s * (width - 0.198),
            hy + 0.109,
            pz - 0.08,
            0.171,
            0.05,
            1.53,
            iron,
            bevel=0.015,
        )
        m.label(
            side_mark,
            s * (width - 0.12),
            hy - 0.053,
            pz - 0.08,
            0.737,
            0.21,
            ivory,
            ry=s * pi * 0.5,
        )
        # Driver side mirror and grab rails.
        tube(
            [(s * 0.719, hy + 0.344, pz - 0.863), (s * 1.032, hy + 0.441, pz - 0.741)],
            0.025,
            iron,
        )
        box(
            s * 1.03,
            hy + 0.461,
            pz - 0.705,
            0.168,
            0.269,
            0.074,
            black,
            ry=-s * 0.444,
            bevel=0.023,
        )
        box(
            s * 1.015,
            hy + 0.461,
            pz - 0.654,
            0.131,
            0.224,
            0.014,
            alloy,
            glass,
            ry=-s * 0.444,
        )
        tube(
            [
                (s * 0.78, hy - 0.15, pz - 0.86),
                (s * 0.764, hy + 0.827, pz - 0.654),
                (s * 0.762, hy + 0.971, pz - 0.529),
                (s * 0.777, hy + 0.971, pz + 0.539),
                (s * 0.783, hy + 0.04, pz + 0.546),
            ],
            0.055,
            iron,
            chrome,
        )
        for h in [0, 0.274]:
            box(
                s * 0.863,
                hy + 0.498 + h,
                pz + 0.61,
                0.144,
                0.179,
                0.127,
                paintwork,
                paint,
                bevel=0.03,
            )
    box(0, 0.6, -face - 0.09, 2 * width, 0.214, 0.226, iron, bevel=0.054)
    box(0, 0.596, -face - 0.205, 0.609, 0.159, 0.03, black)
    m.label(1, 0, 0.594, -face - 0.223, 0.51, 0.113, ivory, ry=pi)
    # Open canopy leaves unobstructed weapon arcs at both shoulders.
    for dz in (-0.537, 0.555):
        tube([(-0.747, hy + 0.963, pz + dz), (0.747, hy + 0.963, pz + dz)], 0.05, iron)
    box(0, hy + 1.018, pz - 0.447, 1.21, 0.127, 0.131, iron, bevel=0.045)
    for j in range(-6, 7):
        box(j * 0.088, hy + 1.016, pz - 0.515, 0.073, 0.082, 0.016, ivory, head)
    # Rear unit. Pickup has an empty ribbed bed and tied-down toolbox,
    # troop carrier has a tubular hoop frame, scout has angled side plating.
    deck = hy - 0.114
    box(
        0,
        deck,
        (rear + 0.67) * 0.5,
        width * 1.68,
        0.227,
        rear - 0.66,
        paintwork,
        paint,
        bevel=0.05,
    )
    for j in range(-6, 7):
        box(
            j * 0.105,
            deck + 0.11,
            (rear + 0.67) * 0.5,
            0.059,
            0.036,
            rear - 0.686,
            gray,
            chrome,
        )
    for s in (-1, 1):
        sx = width - 0.11
        box(
            s * sx,
            deck + 0.27,
            (rear + 0.68) * 0.5,
            0.162,
            0.53,
            rear - 0.68,
            paintwork,
            paint,
            bevel=0.04,
        )
        box(
            s * sx,
            deck + 0.532,
            (rear + 0.68) * 0.5,
            0.17,
            0.044,
            rear - 0.68,
            contrast,
            paint,
            bevel=0.018,
        )
        box(s * sx, deck + 0.275, rear, 0.179, 0.43, 0.071, black, bevel=0.026)
        for j, c in enumerate([tail, side, tail]):
            box(
                s * sx,
                deck + 0.144 + j * 0.133,
                rear + 0.05,
                0.14,
                0.114,
                0.052,
                "fd301b" if j != 1 else "f99323",
                c,
                bevel=0.023,
            )
        for dz in np.linspace(0.812, rear - 0.146, 4):
            tube(
                [
                    (s * (sx + 0.08), deck + 0.37, dz),
                    (s * (sx + 0.137), deck + 0.36, dz),
                    (s * (sx + 0.125), deck + 0.297, dz),
                ],
                0.012,
                silver,
                chrome,
                n=5,
            )
        if army:
            for j in range(3):
                box(
                    s * (sx + 0.078),
                    deck + 0.257 + j * 0.116,
                    (rear + 0.694) * 0.5,
                    0.029,
                    0.099,
                    rear - 0.71,
                    contrast,
                    paint,
                )
            tube(
                [
                    (s * 0.827, deck + 0.15, 0.79),
                    (s * 0.84, deck + 1.306, 0.79),
                    (s * 0.845, deck + 1.41, 0.86),
                ],
                0.065,
                iron,
                chrome,
            )
        if armored:
            for dz in np.linspace(-0.425, 2.0, 6):
                box(
                    s * 1.008,
                    1.135,
                    dz,
                    0.216,
                    0.496,
                    0.442,
                    paintwork,
                    paint,
                    rz=s * 0.292,
                    bevel=0.03,
                )
                box(
                    s * 1.112,
                    1.079,
                    dz,
                    0.028,
                    0.156,
                    0.391,
                    contrast,
                    mesh,
                    rz=s * 0.292,
                )
                for j in [-1, 1]:
                    disc(
                        s * 1.152,
                        1.118,
                        dz + j * 0.144,
                        0.026,
                        0.02,
                        alloy,
                        chrome,
                        ry=s * pi / 2,
                        n=6,
                    )
            for j in range(6):
                box(
                    s * 0.511,
                    deck + 0.618,
                    1.12 + 0.162 * j,
                    0.585,
                    0.07,
                    0.117,
                    iron,
                    mesh,
                    rx=0.25,
                )
    box(
        0,
        deck + 0.256,
        rear - 0.052,
        2 * width - 0.295,
        0.51,
        0.152,
        paintwork,
        paint,
        bevel=0.044,
    )
    box(0, deck + 0.233, rear + 0.036, 1.2, 0.245, 0.035, contrast, paint)
    m.label(side_mark, 0, deck + 0.237, rear + 0.058, 0.795, 0.223, ivory)
    box(0, 0.652, rear + 0.046, width * 1.93, 0.199, 0.172, iron, bevel=0.042)
    m.label(1, 0, 0.651, rear + 0.135, 0.48, 0.128, ivory)
    if army:
        for dz in (0.97, 1.696, 2.395):
            tube(
                [
                    (-0.813, deck + 0.481, dz),
                    (-0.81, deck + 1.004, dz),
                    (-0.67, deck + 1.145, dz),
                    (0.67, deck + 1.145, dz),
                    (0.81, deck + 1.004, dz),
                    (0.813, deck + 0.481, dz),
                ],
                0.034,
                iron,
                chrome,
            )
        for s in [-1, 1]:
            tube(
                [(s * 0.597, deck + 0.683, 1.26), (s * 0.594, deck + 0.691, 2.18)],
                0.188,
                "565838",
                seat,
            )
            box(s * 0.59, deck + 0.553, 1.669, 0.439, 0.132, 1.09, iron, bevel=0.026)
            for dz in [1.416, 1.996]:
                box(
                    s * 0.59,
                    deck + 0.694,
                    dz,
                    0.42,
                    0.404,
                    0.057,
                    "42352a",
                    seat,
                    bevel=0.028,
                )
    elif armored:
        box(0, deck + 0.467, 1.589, 1.521, 0.212, 1.699, contrast, paint, bevel=0.076)
        disc(0, deck + 0.64, 0.964, 0.373, 0.137, iron, chrome, rx=pi * 0.5, n=18)
        box(0, deck + 0.784, 0.964, 0.431, 0.192, 0.516, paintwork, paint, bevel=0.054)
        disc(0, deck + 0.8, 0.687, 0.097, 0.088, black)
        disc(0, deck + 0.8, 0.637, 0.071, 0.019, alloy, glass)
    else:
        box(0, deck + 0.32, 0.933, 1.398, 0.35, 0.408, gray, mesh, bevel=0.031)
        box(0, deck + 0.502, 0.933, 1.422, 0.072, 0.45, alloy, chrome, bevel=0.03)
        for s in [-1, 1]:
            box(s * 0.542, deck + 0.401, 1.155, 0.073, 0.174, 0.024, iron)
    m.joint = 6
    tube([(-0.763, 1.22, 1.827), (-0.763, 2.928, 1.827)], [0.023, 0.003], iron, chrome)
    m.joint = 0


def trail(m, k):
    """Narrow single-rider frame with a common handlebar pivot."""
    quad = k == 4
    box, tube, disc = m.box, m.tube, m.disc
    dye = "c4581a" if quad else "2b8267"
    x, y, z, scale, _, hy, _ = spec(k)
    box(0, 0.494, 0, 0.326, 0.309, 0.636, iron, mesh, bevel=0.074)
    for s in [-1, 1]:
        # Finned casing, foot rests, rear swingarm and triangulated frame.
        disc(s * 0.168, 0.467, 0.043, 0.129, 0.053, alloy, chrome, ry=pi / 2)
        disc(s * 0.202, 0.467, 0.043, 0.082, 0.046, gray, chrome, ry=pi / 2, n=12)
        for j in range(6):
            box(
                s * 0.143,
                0.51 + j * 0.025,
                -0.192,
                0.083,
                0.013,
                0.236,
                alloy,
                chrome,
                rx=0.17,
            )
        tube(
            [
                (s * 0.098, 0.71, 0.51),
                (s * 0.112, 0.31, 0.146),
                (s * 0.102, 0.293, -0.242),
                (s * 0.083, 0.82, -0.367),
                (s * 0.108, 0.691, 0.29),
            ],
            0.024,
            dye,
            paint,
        )
        tube([(s * 0.127, 0.427, 0.111), (s * 0.123, y, z)], 0.029, alloy, chrome)
        box(0.236 * s, 0.279, -0.046, 0.164, 0.035, 0.233, rubber, bevel=0.016)
        box(0.242 * s, 0.304, 0.04, 0.177, 0.011, 0.025, silver, chrome)
        tube(
            [
                (s * 0.127, 0.421, -0.204),
                (s * 0.174, 0.329, -0.309),
                (s * 0.19, 0.322, 0.178),
                (s * 0.165, 0.616, 0.623),
            ],
            0.026,
            gray,
            chrome,
        )
        disc(s * 0.17, 0.661, 0.673, 0.067, 0.34, alloy, chrome, rx=-0.229)
        disc(s * 0.17, 0.701, 0.849, 0.047, 0.023, black, rx=-0.229)
        if quad:
            for j in [-1, 1]:
                for b in [-1, 1]:
                    tube(
                        [(s * x, y, j * z), (s * 0.134, 0.464 + b * 0.07, j * 0.601)],
                        0.021,
                        iron,
                        chrome,
                    )
                box(s * 0.449, 0.733, z * j, 0.413, 0.09, 0.572, iron, bevel=0.043)
                box(
                    s * 0.444,
                    0.786,
                    z * j,
                    0.434,
                    0.063,
                    0.544,
                    dye,
                    paint,
                    bevel=0.028,
                )
                for a in [-1, 1]:
                    box(
                        s * 0.44,
                        0.645,
                        z * j + a * 0.348,
                        0.432,
                        0.081,
                        0.318,
                        iron,
                        rx=a * 0.99,
                        bevel=0.034,
                    )
                # Recess each lamp in a bezel on the outside of the sloped guard.
                disc(s * 0.414, 0.676, j * 1.074, 0.092, 0.112, black)
                disc(s * 0.414, 0.676, j * 1.13, 0.076, 0.013, alloy, chrome)
                disc(
                    s * 0.414,
                    0.676,
                    j * 1.141,
                    0.065,
                    0.02,
                    "fbf5c9" if j == -1 else "ff2e16",
                    head if j == -1 else tail,
                )
            box(s * 0.431, 0.27, 0, 0.434, 0.065, 0.562, black, mesh, bevel=0.032)
        else:
            tube(
                [
                    (s * 0.128, y, -z),
                    (s * 0.133, 0.651, -0.601),
                    (s * 0.135, 1.11, -0.415),
                ],
                [0.036, 0.026, 0.032],
                alloy,
                chrome,
            )
            tube(
                [(s * 0.127, 0.401, -0.704), (s * 0.132, 0.782, -0.55)],
                0.043,
                dye,
                paint,
            )
    if quad:
        box(0, 0.568, -0.656, 0.774, 0.449, 0.708, dye, paint, bevel=0.12)
        box(0, 0.552, -1.007, 0.329, 0.215, 0.08, iron, mesh, bevel=0.032)
        tube(
            [
                (-0.495, 0.45, -0.834),
                (-0.366, 0.36, -1.06),
                (0.366, 0.36, -1.06),
                (0.495, 0.45, -0.834),
            ],
            0.026,
            iron,
            chrome,
        )
        box(0, 0.719, 0.659, 0.78, 0.199, 0.618, dye, paint, bevel=0.067)
        for j in range(4):
            tube(
                [(-0.54, 0.841, 0.485 + 0.129 * j), (0.54, 0.841, 0.485 + 0.129 * j)],
                0.018,
                gray,
                chrome,
            )
        for s in [-1, 1]:
            tube([(s * 0.54, 0.841, 0.421), (s * 0.54, 0.841, 0.939)], 0.024, iron)
    else:
        box(0, 0.773, -0.795, 0.18, 0.078, 0.486, dye, paint, rx=-0.087, bevel=0.034)
        box(0, 0.771, 0.772, 0.226, 0.077, 0.39, dye, paint, rx=0.23, bevel=0.04)
        disc(0, 0.938, -0.528, 0.122, 0.101, black)
        disc(0, 0.938, -0.593, 0.098, 0.04, ivory, head)
        box(0, 0.781, 0.956, 0.142, 0.083, 0.038, "ff3012", tail, bevel=0.013)
        box(0, 0.687, 0.891, 0.186, 0.103, 0.025, gray, rx=0.22)
    shell(
        m,
        [
            (-0.469, 0.792, 0.119, 0.07),
            (-0.318, 0.765, 0.152, 0.148),
            (-0.179, 0.771, 0.134, 0.094),
            (-0.106, 0.756, 0.094, 0.045),
        ],
        dye,
    )
    box(0, hy - 0.091, 0.264, 0.206, 0.148, 0.771, rubber, seat, bevel=0.069)
    wheel = wheel_center(k)
    # Fixed steering head, with a fork bridge on the bike and a cowling on the ATV.
    if quad:
        box(0, 0.855, -0.432, 0.32, 0.204, 0.312, dye, paint, bevel=0.081)
        box(0, 0.925, -0.439, 0.254, 0.094, 0.236, iron, bevel=0.04)
    else:
        box(0, 1.042, -0.441, 0.312, 0.064, 0.113, iron, bevel=0.021)
        box(0, 0.926, -0.497, 0.312, 0.05, 0.094, gray, bevel=0.016)
    disc(0, 0.95, wheel[2], 0.059, 0.219, iron, rx=pi / 2)
    disc(0, 1.033, wheel[2], 0.068, 0.044, gray, chrome, rx=pi / 2)
    m.joint = 5
    # The post turns inside the collar, on the same axis as the grips and hands.
    disc(0, 1.067, wheel[2], 0.038, 0.115, alloy, chrome, rx=pi / 2)
    box(*(wheel + [0, -0.055, 0]), 0.162, 0.069, 0.079, iron, bevel=0.018)
    for s in (-1, 1):
        disc(*(wheel + [s * 0.057, -0.052, -0.042]), 0.011, 0.012, silver, chrome, n=6)
    tube(
        [
            wheel + [-0.346, 0.025, 0.047],
            wheel + [-0.176, 0, 0],
            wheel + [0, -0.072, 0],
            wheel + [0.176, 0, 0],
            wheel + [0.346, 0.025, 0.047],
        ],
        0.018,
        alloy,
        chrome,
    )
    for s in [-1, 1]:
        tube(
            [wheel + [s * 0.189, 0.005, 0.008], wheel + [s * 0.348, 0.025, 0.049]],
            0.025,
            black,
        )
        tube(
            [wheel + [s * 0.185, 0, 0], wheel + [s * 0.258, 0.071, -0.051]],
            0.008,
            silver,
            chrome,
        )
        tube(
            [wheel + [s * 0.204, 0.022, 0.008], wheel + [s * 0.284, 0.184, -0.048]],
            0.009,
            gray,
            chrome,
        )
        box(
            *(wheel + [s * 0.287, 0.185, -0.04]),
            0.097,
            0.073,
            0.023,
            alloy,
            glass,
            ry=-s * 0.3,
            bevel=0.011,
        )
    disc(*(wheel + [0, 0.003, 0]), 0.083, 0.072, iron, rx=1)
    disc(*(wheel + [0, 0.04, 0.024]), 0.064, 0.025, "30443c", side, rx=1)
    for i in range(-4,5):
        t = i*.55
        a = .047*np.sin(t)
        b = .047*np.cos(t)
        disc(*(wheel+[a,.057+.54*b,.035-.84*b]),.004,.007,"f4cb74",side,rx=1,n=6)
    tube([wheel+[.0,.057,.035],wheel+[.032,.071,.014]],.004,"e16535",side,n=6)
    m.joint = 0


def launch(m):
    """Twin-inflatable rescue launch with gunwale lines and trim motor."""
    box, tube, disc = m.box, m.tube, m.disc
    cockpit(m, 7)
    orange = "de651f"
    shell(
        m,
        [
            (-2.752, 0.691, 0.031, 0.022),
            (-2.524, 0.532, 0.58, 0.181),
            (-2, 0.365, 0.839, 0.372),
            (-1.316, 0.196, 0.948, 0.391),
            (1.884, 0.107, 0.974, 0.409),
            (2.116, 0.091, 0.797, 0.367),
        ],
        "a6b2b7",
    )
    box(0, 0.38, 0.263, 1.593, 0.149, 3.634, gray, mesh, bevel=0.052)
    # Bow plate, stepped console and windshield with grab handle.
    box(0, 0.641, -1.276, 1.517, 0.309, 1.064, orange, paint, rx=-0.081, bevel=0.101)
    box(0, 0.89, -0.599, 1.459, 0.86, 0.346, ivory, paint, rx=0.179, bevel=0.042)
    box(0, 1.34, -0.59, 1.394, 0.072, 0.311, iron, bevel=0.027)
    tube(
        [
            (-0.68, 1.262, -0.724),
            (-0.68, 1.484, -0.645),
            (-0.584, 1.517, -0.611),
            (0.583, 1.517, -0.611),
            (0.683, 1.483, -0.645),
            (0.683, 1.26, -0.724),
        ],
        0.021,
        alloy,
        chrome,
    )
    box(0, 0.824, -1.381, 0.838, 0.051, 0.558, iron, mesh, rx=-0.08, bevel=0.022)
    m.label(2, 0, 0.855, -1.391, 0.65, 0.183, ivory, rx=-pi / 2 - 0.08, ry=pi)
    for s in [-1, 1]:
        tube(
            [
                (s * 0.966, 0.424, 2.441),
                (s * 0.966, 0.424, 2.236),
                (s * 0.966, 0.424, -1.261),
                (s * 0.915, 0.491, -1.78),
                (s * 0.711, 0.563, -2.211),
                (s * 0.481, 0.654, -2.451),
                (0, 0.711, -2.583),
            ],
            [0.146, 0.262, 0.262, 0.265, 0.245, 0.217, 0.193],
            orange,
            paint,
            n=18,
        )
        tube(
            [
                (s * 1.212, 0.431, 2.222),
                (s * 1.212, 0.431, -1.26),
                (s * 1.15, 0.496, -1.783),
                (s * 0.936, 0.575, -2.28),
                (s * 0.57, 0.66, -2.619),
                (0, 0.718, -2.766),
            ],
            0.038,
            rubber,
        )
        for j in range(5):
            dz = 2.069 - j * 0.808
            disc(0.968 * s, 0.422, dz, 0.266, 0.078, iron, ry=0, n=18)
            box(s * 0.958, 0.692, dz, 0.081, 0.046, 0.104, alloy, chrome)
            if j < 4:
                tube(
                    [
                        (s * 0.963, 0.738, dz),
                        (s * 1.093, 0.671, dz - 0.402),
                        (s * 0.963, 0.738, dz - 0.814),
                    ],
                    0.013,
                    ivory,
                    n=6,
                )
        m.label(10, 1.232 * s, 0.539, -0.433, 0.744, 0.164, black, ry=s * pi / 2)
        disc(s * 0.627, 0.713, -2.336, 0.085, 0.088, ivory, head, ry=-s * 0.493)
        box(s * 0.676, 0.617, 1.976, 0.211, 0.11, 0.061, "fa3222", tail)
        tube(
            [
                (s * 0.801, 0.583, 1.809),
                (s * 0.745, 1.674, 1.618),
                (s * 0.613, 1.775, 1.601),
                (0, 1.775, 1.601),
            ],
            0.046,
            iron,
            chrome,
        )
        tube(
            [(s * 0.782, 0.517, 1.245), (s * 0.741, 1.537, 1.622)], 0.026, alloy, chrome
        )
        disc(
            s * 0.561,
            1.846,
            1.612,
            0.072,
            0.088,
            "f72414" if s < 0 else "16bb83",
            side,
            rx=pi * 0.5,
        )
    box(0, 1.803, 1.608, 0.72, 0.142, 0.112, black, bevel=0.041)
    m.label(2, 0, 1.811, 1.675, 0.617, 0.142, ivory)
    box(0, 0.615, 1.439, 1.231, 0.312, 0.585, "596166", seat, bevel=0.102)
    box(0, 0.864, 1.674, 1.247, 0.398, 0.139, iron, seat, bevel=0.05)
    box(0, 0.586, 2.016, 1.628, 0.354, 0.098, ivory, paint, bevel=0.035)
    # Power unit pivots about the outboard bracket as wheel turns.
    m.joint = 6
    box(0, 0.445, 2.293, 0.21, 1.136, 0.252, iron, chrome, rx=0.139, bevel=0.066)
    box(0, 0.972, 2.302, 0.562, 0.614, 0.692, black, paint, rx=-0.08, bevel=0.119)
    box(0, 1.155, 2.269, 0.579, 0.061, 0.697, orange, paint, rx=-0.08, bevel=0.022)
    m.label(4, 0, 1, 2.652, 0.427, 0.098, ivory, rx=-0.079)
    m.joint = 0


def jetski(m):
    """Narrow planing hull with a steered water jet and a two-tone saddle."""
    box, tube, disc = m.box, m.tube, m.disc
    blue = "148493"
    accent = "f2b923"
    shell(m, [
        (-1.625, 0.392, 0.023, 0.041), (-1.361, 0.291, 0.391, 0.168),
        (-0.87, 0.157, 0.551, 0.249), (-0.218, 0.086, 0.592, 0.28),
        (0.956, 0.069, 0.558, 0.263), (1.336, 0.088, 0.424, 0.202),
    ], ivory, n=20)
    shell(m, [
        (-1.616, 0.405, 0.049, 0.058), (-1.311, 0.463, 0.381, 0.153),
        (-0.866, 0.463, 0.476, 0.328), (-0.596, 0.476, 0.333, 0.384),
        (-0.431, 0.541, 0.227, 0.278), (-0.213, 0.422, 0.172, 0.245),
    ], blue, n=18)
    shell(m, [
        (-0.467, 0.412, 0.142, 0.146), (-0.32, 0.53, 0.17, 0.249),
        (0.432, 0.493, 0.211, 0.315), (0.786, 0.427, 0.273, 0.268),
        (1.152, 0.25, 0.312, 0.156),
    ], blue)
    box(0, 0.783, -0.717, 0.342, 0.123, 0.537, black, rx=-0.34, bevel=0.047)
    disc(0, 0.879, -0.532, 0.082, 0.036, silver, chrome, rx=-0.49)
    disc(0, 0.882, -0.51, 0.073, 0.014, black, glass, rx=-0.49)
    box(0, 0.734, 0.221, 0.313, 0.143, 1.086, rubber, seat, bevel=0.089)
    box(0, 0.781, 0.669, 0.394, 0.138, 0.529, black, seat, rx=0.073, bevel=0.065)
    box(0, 0.327, 1.181, 0.795, 0.117, 0.408, rubber, mesh, bevel=0.053)
    for s in (-1, 1):
        tube([(0, 0.416, -1.613), (0.384*s, 0.339, -1.378),
              (0.565*s, 0.229, -0.89), (0.59*s, 0.185, -0.25),
              (0.568*s, 0.138, 0.934), (0.406*s, 0.175, 1.328),
              (0, 0.175, 1.329)], 0.033, rubber)
        tube([(0.132*s, 0.52, -1.414), (0.364*s, 0.527, -1.272),
              (0.476*s, 0.537, -0.882), (0.328*s, 0.527, -0.575)], 0.031, accent, paint)
        box(0.357*s, 0.269, 0.209, 0.309, 0.072, 1.577, rubber, mesh, bevel=0.026)
        box(0.515*s, 0.288, 0.217, 0.077, 0.113, 1.569, blue, paint, bevel=0.038)
        box(0.319*s, 0.366, 1.372, 0.132, 0.052, 0.046, "ed3327", tail)
        box(0.197*s, 0.568, -1.34, 0.181, 0.046, 0.048, ivory, head, ry=-s*0.51)
        tube([(0.253*s, 0.561, 0.619), (0.286*s, 0.681, 0.789),
              (0.24*s, 0.698, 0.972), (0, 0.694, 0.989)], 0.024, silver, chrome)
        m.label(10, 0.181*s, 0.638, 0.154, 0.437, 0.101, ivory, ry=s*pi/2)
    x, y, z = wheel_center(9)
    m.joint = 5
    tube([(0, 0.741, -0.477), (0, y, z)], 0.039, iron, chrome)
    for s in (-1, 1):
        tube([(0, y, z), (0.217*s, y+0.02, z+0.019),
              (0.326*s, y+0.023, z+0.053)], 0.019, silver, chrome)
        tube([(0.202*s, y+0.02, z+0.014), (0.333*s, y+0.02, z+0.052)], 0.028, black)
    box(0, y, z, 0.176, 0.089, 0.104, accent, paint, bevel=0.034)
    m.joint = 6
    disc(0, 0.036, 1.397, 0.146, 0.232, gray, chrome)
    disc(0, 0.036, 1.511, 0.104, 0.017, black)
    m.joint = 0


def airboat(m):
    """Flat-bottomed skiff with an exposed engine and a guarded pusher fan."""
    box, tube, disc = m.box, m.tube, m.disc
    olive = "69704b"
    ochre = "d99532"
    cockpit(m, 10)
    shell(m, [
        (-2.52, 0.373, 0.807, 0.096), (-2.21, 0.238, 1.062, 0.178),
        (-1.614, 0.102, 1.148, 0.245), (1.884, 0.087, 1.179, 0.252),
        (2.151, 0.092, 1.142, 0.212),
    ], olive, n=18)
    box(0, 0.346, -0.076, 2.104, 0.183, 4.325, gray, mesh, bevel=0.074)
    box(0, 0.598, -1.922, 1.841, 0.197, 0.793, olive, paint, rx=0.095, bevel=0.073)
    box(0, 0.758, -1.137, 1.498, 0.74, 0.374, olive, paint, rx=0.135, bevel=0.067)
    box(0, 0.703, 0.564, 1.424, 0.565, 0.61, iron, mesh, bevel=0.038)
    box(0, 0.719, 1.399, 0.916, 0.592, 0.798, black, mesh, bevel=0.043)
    box(0, 1.016, 1.407, 0.69, 0.122, 0.739, ochre, paint, bevel=0.032)
    for s in (-1, 1):
        box(1.084*s, 0.354, -0.049, 0.158, 0.437, 4.49, olive, paint, bevel=0.067)
        box(1.152*s, 0.448, -0.059, 0.048, 0.069, 4.441, ochre, paint)
        m.label(10, 1.17*s, 0.313, -0.57, 0.946, 0.183, ivory, ry=s*pi/2)
        tube([(0.973*s, 0.547, -1.564), (0.995*s, 0.895, -1.268),
              (0.983*s, 0.895, 0.441), (0.969*s, 0.553, 0.726)], 0.028, iron, chrome)
        tube([(0.768*s, 0.463, 0.751), (0.508*s, 1.516, 1.303),
              (0.24*s, 1.632, 1.47), (0, 1.632, 1.47)], 0.055, iron, chrome)
        for j in range(4):
            tube([(0.427*s, 0.796, 1.123+j*0.181), (0.554*s, 0.836, 1.123+j*0.181),
                  (0.614*s, 1.186, 1.226+j*0.168)], 0.045, alloy, chrome)
        box(0.963*s, 0.49, 2.213, 0.212, 0.081, 0.043, "ef2013", tail)
        disc(0.671*s, 0.717, -2.281, 0.091, 0.111, ivory, head)
    # A welded double hoop with radial bars gives the propeller actual depth.
    for z in (1.43, 1.934):
        for r in (0.48, 0.771, 1.027):
            tube([(r*cos(a), 1.632+r*sin(a), z) for a in np.arange(40)*pi/20],
                  0.024 if r > 1 else 0.012, iron, chrome, n=6, loop=True)
    for j in range(16):
        a = j*pi/8
        x, y = 1.027*cos(a), 1.632+1.027*sin(a)
        tube([(0, 1.632, 1.43), (x, y, 1.43), (x, y, 1.934),
              (0, 1.632, 1.934)], 0.012, alloy, chrome, n=6)
    disc(0, 1.632, 1.683, 0.161, 0.62, iron, chrome)
    disc(0, 1.632, 2.003, 0.114, 0.041, ochre, paint)
    m.joint = 6
    for j in range(3):
        a = j*2*pi/3
        box(-0.492*sin(a), 1.632+0.492*cos(a), 1.69, 0.17, 0.888, 0.061,
            black, paint, rz=a, bevel=0.023)
        box(-0.858*sin(a), 1.632+0.858*cos(a), 1.69, 0.17, 0.067, 0.066,
            ochre, paint, rz=a)
    m.joint = 0


def helicopter(m):
    """Light two-seater turbine with articulated main and tail rotors."""
    box, tube, disc = m.box, m.tube, m.disc
    cockpit(m, 8)
    orange = "df6322"
    # Nose shell leaves broad side openings for the existing weapon rig.
    shell(
        m,
        [
            (-2.027, 1.002, 0.155, 0.102),
            (-1.854, 0.919, 0.651, 0.295),
            (-1.377, 0.794, 0.889, 0.394),
            (-0.889, 0.645, 0.889, 0.371),
            (0.719, 0.685, 0.906, 0.417),
            (1.288, 0.912, 0.695, 0.471),
            (1.928, 1.209, 0.289, 0.238),
        ],
        ivory,
    )
    shell(
        m,
        [
            (0.447, 1.369, 0.752, 0.617),
            (0.758, 1.397, 0.826, 0.757),
            (1.253, 1.438, 0.721, 0.672),
            (1.987, 1.443, 0.336, 0.336),
            (2.119, 1.44, 0.191, 0.196),
        ],
        orange,
    )
    shell(
        m,
        [
            (1.687, 1.396, 0.292, 0.263),
            (2.437, 1.51, 0.194, 0.188),
            (4.365, 1.681, 0.123, 0.131),
            (5.217, 1.786, 0.115, 0.111),
        ],
        ivory,
        n=10,
    )
    box(0, 2.055, -0.137, 1.553, 0.13, 1.329, ivory, paint, bevel=0.087)
    box(0, 2.103, 0.354, 1.034, 0.262, 1.693, orange, paint, bevel=0.097)
    box(0, 2.148, 4.885, 0.086, 1.301, 0.515, orange, paint, rx=0.371, bevel=0.037)
    box(0, 2.691, 5.114, 0.095, 0.187, 0.518, ivory, paint, rx=0.371, bevel=0.036)
    box(0, 1.774, 4.402, 1.616, 0.078, 0.335, orange, paint, rx=-0.131, bevel=0.034)
    disc(0, 2.831, 5.146, 0.064, 0.072, "f81117", tail, rx=pi * 0.5)
    for s in [-1, 1]:
        box(s * 0.765, 0.711, -0.149, 0.251, 0.314, 1.927, orange, paint, bevel=0.09)
        m.label(11, s * 0.897, 0.721, -0.288, 0.8, 0.213, ivory, ry=s * pi * 0.5)
        tube(
            [
                (s * 0.551, 1.108, -1.796),
                (s * 0.682, 1.689, -1.232),
                (s * 0.701, 2.014, -0.723),
                (s * 0.758, 2.018, 0.355),
                (s * 0.836, 0.711, 0.393),
            ],
            0.052,
            iron,
            chrome,
        )
        tube(
            [
                (s * 0.556, 1.138, -1.780),
                (s * 0.898, 1.063, -1.097),
                (s * 0.785, 0.751, -0.991),
            ],
            0.033,
            iron,
            chrome,
        )
        tube([(s * 0.632, 1.135, -1.653), (0, 1.219, -1.822)], 0.026, iron, chrome)
        tube([(s * 0.711, 1.971, -0.788), (0, 1.992, -0.789)], 0.03, black)
        disc(s * 0.421, 0.864, -1.973, 0.107, 0.092, iron, chrome)
        disc(s * 0.421, 0.864, -2.033, 0.078, 0.061, ivory, head)
        disc(s * 0.769, 1.782, 4.577, 0.052, 0.048, "fc281a", tail)
        # Flexible tubular landing skids and tread plates.
        tube(
            [
                (s * 0.855, 0.27, -1.647),
                (s * 0.892, 0.145, -1.516),
                (s * 0.892, 0.072, -1.305),
                (s * 0.892, 0.072, 1.299),
                (s * 0.892, 0.114, 1.392),
            ],
            0.057,
            iron,
            chrome,
            n=12,
        )
        for dz in [-0.848, 0.933]:
            tube(
                [(s * 0.892, 0.071, dz), (s * 0.617, 0.46, dz), (s * 0.261, 0.514, dz)],
                0.046,
                alloy,
                chrome,
            )
        box(s * 0.891, 0.142, -0.067, 0.161, 0.052, 1.483, iron, mesh, bevel=0.024)
        tube(
            [
                (s * 0.429, 1.892, 0.759),
                (s * 0.411, 1.896, 1.497),
                (s * 0.403, 1.967, 1.689),
            ],
            [0.179, 0.128, 0.128],
            gray,
            chrome,
        )
        disc(s * 0.405, 1.979, 1.682, 0.115, 0.037, black, rx=-0.323)
        for j in range(7):
            box(
                s * 0.795,
                1.436,
                0.693 + j * 0.065,
                0.041,
                0.319,
                0.035,
                iron,
                mesh,
                rx=-0.236,
            )
        for dz in [3.115, 3.423, 3.72]:
            disc(
                0,
                1.51 + 0.086 * (dz - 2.437),
                dz,
                0.165 - (dz - 3.1) * 0.033,
                0.085,
                orange,
                paint,
                rx=-0.086,
                n=12,
            )
    tube(
        [(0, 1.145, -1.889), (0, 1.688, -1.311), (0, 2.061, -0.736)],
        0.037,
        iron,
        chrome,
    )
    disc(0, 2.281, 0.184, 0.292, 0.199, iron, chrome, rx=pi * 0.5)
    disc(0, 2.453, 0.184, 0.073, 0.326, alloy, chrome, rx=pi * 0.5)
    m.joint = 1
    disc(0, 2.641, 0.184, 0.188, 0.115, gray, chrome, rx=pi * 0.5)
    for i in range(4):
        a = i * pi * 0.5
        tube(
            [(0, 2.65, 0.184), (0.691 * cos(a), 2.665, 0.184 - 0.691 * sin(a))],
            0.045,
            alloy,
            chrome,
            n=8,
        )
        for r, length, c in [
            (2.23, 3.36, "262b2b"),
            (4.006, 0.192, "f1a726"),
            (4.19, 0.172, black),
        ]:
            box(
                r * cos(a),
                2.656,
                0.184 - r * sin(a),
                length,
                0.031,
                0.199,
                c,
                ry=a,
                rx=0.07,
                bevel=0.012,
            )
    m.joint = 2
    disc(-0.179, 1.924, 4.829, 0.109, 0.281, gray, chrome, ry=pi / 2)
    for j in range(3):
        a = j * 2 * pi / 3
        for r, length, c in [(0.312, 0.578, iron), (0.647, 0.091, ivory)]:
            box(
                -0.292,
                1.924 + r * cos(a),
                4.829 + r * sin(a),
                0.033,
                length,
                0.112,
                c,
                rx=a,
            )
    m.joint = 0


def create(model, rim):
    m = Mesh()
    if model == 7:
        launch(m)
    elif model == 8:
        helicopter(m)
    elif model == 9:
        jetski(m)
    elif model == 10:
        airboat(m)
    else:
        if model in (3, 4):
            trail(m, model)
        else:
            truck(m, model)
        x, y, z, k = spec(model)[:4]
        for i, j in enumerate((-1, 1)):
            if model == 3:
                wheel(m, rim, 1 + i * 2, 0, y, z * j, k, j, True)
            else:
                for a, s in enumerate((-1, 1)):
                    wheel(m, rim, 1 + i * 2 + a, s * x, y, z * j, k, s)
    return m.packet()
