from splashes import splash
from marine_impact import marine_particles

spr = ctx.program(vertex_shader=shader("spray"), fragment_shader=shader("drops"))
pb = ctx.buffer(reserve=12 * 4 * 153000)
pm = ctx.vertex_array(spr, [(pb, "3f 3f 2f 4f/i", "center", "speed", "size", "color")])


def cloud(rows, V, f, add=False, depth=True):
    layers = [x for x in rows if len(x)]
    if not layers:
        return
    particles = np.ascontiguousarray(layers[0] if len(layers)==1 else np.vstack(layers), dtype="f4")
    pb.write(particles)
    assign(spr, vp=V.T, fl=f, width=float(W))
    ctx.enable_only(gl.BLEND | (gl.DEPTH_TEST if depth else 0))
    ctx.blend_func = gl.SRC_ALPHA, (gl.ONE if add else gl.ONE_MINUS_SRC_ALPHA)
    main.depth_mask = False
    pm.render(gl.TRIANGLE_STRIP, vertices=4, instances=len(particles))
    main.depth_mask = True


rng = np.random.default_rng(800)


def rn(n):
    return rng.random((n, 8), dtype="f4")


weather = rn(12700)
fizz = rn(250)
mistcloud = rn(100)
debris = rn(950)


# One scratch buffer per renderer. Position, sway and alpha are recomputed
# on every pass, before the interiors and storm masks modify them in place.
_rain = np.empty((len(weather), 12), dtype="f4")
_rain[:, 4] = -9.0 - 4 * weather[:, 3]
_rain[:, 5] = 0.17
_rain[:, 6] = 0.0013 + 0.0037 * weather[:, 4]
_rain[:, 7] = 0.008 + 0.012 * weather[:, 1]
_rain[:, 8:11] = [0.86, 0.9, 0.94]
_rain_x = (weather[:, 0] - 0.5) * 40
_rain_y = weather[:, 1] * 15
_rain_z = -42.0 * weather[:, 2] + 21.0
_rain_phase = weather[:, 1] * 4
_rain_speed = 9.0 + 4 * weather[:, 3]
_rain_drift = -0.96 - 0.6 * weather[:, 3]
_rain_alpha = 0.10 + 0.14 * weather[:, 6]


def rain(t, C):
    a = _rain
    a[:, 0] = _rain_x + C[0] + np.sin(t * 0.8 + _rain_phase) * 0.29
    a[:, 1] = np.remainder(_rain_y - t * _rain_speed, 15) + max(0.0, C[1] - 9.0)
    a[:, 2] = _rain_z + C[2]
    a[:, 3] = _rain_drift + 0.46 * sin(t * 1.3)
    a[:, 11] = _rain_alpha * np.clip(
        ((C[2] - a[:, 2]) ** 2 + (C[0] - a[:, 0]) ** 2) * 0.086, 0.0, 1.0
    )
    return a


def flarefx(g, fl, VP, C, f, landing):
    t = g.t
    release = g.release
    special = not g.active
    origin = getattr(g, "origin", fl)
    life = (
        (0.3 + 0.7 * ease(t, 0, 0.28))
        if special
        else 1.0 - ease(t - release, BURN - 0.46, BURN)
    )
    if special and t - g.lastthrow > BURN:
        life *= (
            ease(t - g.lastthrow, BURN + CAST, BURN + CAST + 0.24)
            if g.lastthrow > 0
            else 1.0
        )
    if life < 0.004:
        return

    def trail(q, d):
        if special:
            return np.repeat(fl[None, :], len(q), 0)
        if g.flare_path is not None:
            return flare_position(g, t - d - release)
        u = np.clip((t - d - release) / FLIGHT, 0, 1)
        p = origin[None, :] * (1.0 - u[:, None]) + landing[None, :] * u[:, None]
        p[:, 1] += 3.32 * u * (1 - u)
        return p + np.clip(t - release - FLIGHT, 0, 1) * (fl - landing)

    def fire(q):
        a = np.zeros((len(q), 12), "f4")
        u = (q[:, 0] + t * (2.0 + q[:, 1] * 2.0)) % 1.0
        age = u * 0.268
        a[:, :3] = trail(q, age)
        a[:, 3:6] = np.stack(((q[:, 2] - 0.4) * 1.62, q[:, 3] * 2.0, q[:, 4] - 0.5), 1)
        a[:, :3] += a[:, 3:6] * age[:, None]
        a[:, 1] -= age**2 * 2.59
        a[:, 4] -= age * 5.0
        a[:, 6] = 0.0028 * (1.0 - u) * (0.4 + q[:, 5])
        a[:, 7] = 0.007
        a[:, 8:11] = [2.55, 0.67, 0.118]
        a[:, 11] = life * (1 - u) ** 2
        return a

    def mist(q):
        a = np.zeros((len(q), 12), "f4")
        u = (q[:, 0] + t * (0.63 + q[:, 1] * 0.33)) % 1.0
        age = u * 1.3
        a[:, :3] = trail(q, age)
        a[:, 0] += (q[:, 2] - 0.18 + 0.12 * sin(4 * t)) * age * 0.44
        a[:, 1] += (0.31 + q[:, 3] * 0.66) * age
        a[:, 2] += (q[:, 5] - 0.5) * age * 0.36
        a[:, 6] = 0.05 + age * 0.183
        a[:, 7] = -1.0
        a[:, 8:11] = np.stack((1.0 - 0.43 * u, 0.30 + 0.34 * u, 0.17 + 0.48 * u), 1)
        a[:, 11] = life * (0.109 * (1 - u) ** 1.6)
        return a

    glow = []
    for r, col, al in [
        (0.48, (0.94, 0.12, 0.032), 0.17),
        (0.183, (1.1, 0.19, 0.039), 0.38),
        (0.094, (1.61, 0.33, 0.05), 0.69),
        (0.043, (1.46, 0.71, 0.23), 1),
        (0.021, (2.0, 1.8, 1.4), 1),
    ]:
        glow.append(
            [*fl, 0.0, 0.0, 0.0, r * (1.0 + 0.078 * cos(t * 74)), -1.0, *col, al * life]
        )
    cloud([mist(mistcloud)], VP, f, False, True)
    cloud(
        [fire(fizz), np.array(glow, "f4")],
        VP,
        f,
        True,
        True,
    )


def ground_fire(g, VP, C, f):
    # Reuse the flare particle shader. Each nearby patch adds one column
    # of smoke and a tapered flame to the same two batched draws.
    patches = [(x, nav.surface(x, z), z, end) for x, z, end in g.exp.fires
               if abs(x - C[0]) < 100 and abs(z - C[2]) < 100 and end > g.t]
    if not patches:
        return
    n = len(patches) * 42
    q = weather[:n]
    anchors = np.repeat(np.asarray(patches, dtype="f4"), 42, axis=0)
    a = np.zeros((n, 12), dtype="f4")
    a[:, 7] = -1
    fade = np.minimum(1, anchors[:, 3] - g.t)
    for flame in (False, True):
        u = (q[:, 0] + g.t * (0.75 + q[:, 1]) * (1.6 if flame else 0.31)) % 1
        spread = (1.9 - u) if flame else 1.9 + u
        a[:, 0] = anchors[:, 0] + (q[:, 2] - 0.5) * spread + u * (0.27 if flame else 1.3)
        a[:, 1] = anchors[:, 1] + 0.09 + u * (1.3 if flame else 3.8) * (0.6 + q[:, 3])
        a[:, 2] = anchors[:, 2] + (q[:, 4] - 0.5) * spread
        if flame:
            a[:, 6] = (0.25 + q[:, 5] * 0.28) * (1 - 0.72 * u)
            a[:, 8] = 2.1
            a[:, 9] = 0.14 + 0.63 * (1 - u)**3
            a[:, 10] = 0.036
            a[:, 11] = 0.58 * fade * (1 - u)
        else:
            a[:, 6] = 0.36 + u * 0.82
            a[:, 8:11] = [0.13, 0.12, 0.105]
            a[:, 11] = 0.19 * fade * (1 - u)
        cloud([a], VP, f, flame)


def weatherfx(g, VP, C, f):
    expedition = getattr(g, "exp", None)
    if expedition and expedition.fires:
        ground_fire(g, VP, C, f)
    a = splash(g.t, g.impact)
    if expedition and expedition.live and (abs(C[0])>1300 or abs(C[2])>1300):
        arch.frontiers.weather(g,C,VP,f,cloud)
    if g.storm == 0. or (expedition and expedition.live and C[2]<-1300 and abs(C[0])<430):
        visible = [group for group in (a, *marine_particles(g), *spoor(g)) if len(group)]
        if visible:
            cloud(visible, VP, f)
        return
    rows = rain(g.t, C)
    x, y, z = rows[:, :3].T
    inside = (
        ((np.abs(x) < 21.4) & (np.abs(z - 33.0) < 2.6) & (y < 5.1))
        | ((np.abs(np.abs(x) - 35) < 7.0) & (np.abs(z - 19.0) < 5.3) & (y < 8.0))
        | ((np.abs(x + 35) < 6.92) & (np.abs(z + 12.4) < 2.62) & (y < 7.1))
    )
    for (u, v, h, _), spec in zip(expansion.districts.SITES, expansion.districts.SPECS):
        if abs(u - C[0]) < 32 and abs(v - C[2]) < 32:
            inside |= (
                (np.abs(x - u) < spec[0] + 0.51)
                & (np.abs(z - v) < spec[1] + 0.51)
                & (y < h + spec[3] + 0.17)
            )
    for b in districts2.BUILDINGS:
        if abs(C[0]-b.x)<38 and abs(C[2]-b.z)<38 and b.roof not in g.gone:
            inside |= (np.abs(x-b.x)<b.w+.38)&(np.abs(z-b.z)<b.d+.38)&(y<districts2.TAGS[b.roof].hi)
    for i in (24110,24111):
        p=districts2.TAGS[i]
        if i not in g.gone and abs(C[0]-p.x)<48 and abs(C[2]-p.z)<48:
            inside |= (np.abs(x-p.x)<p.w)&(np.abs(z-p.z)<p.d)&(y<p.hi)
    if expedition and expedition.live:
        for u, v, w, d, top in arch.roofs:
            if abs(u - C[0]) < 21 + w and abs(v - C[2]) < 21 + d:
                inside |= (np.abs(x - u) < w) & (np.abs(z - v) < d) & (y < top)
    rows[inside, 11] = 0
    rows[:, 3] -= g.storm * 3.6
    rows[:, 11] *= min(1.9, 2.47*g.storm)
    cloud([rows, a, *marine_particles(g), *spoor(g)], VP, f)


# Disturb wet leaf litter and topsoil at actual foot plant events. The seed is
# stable for a step so camera motion never resamples the debris trajectories.
trackBits = np.random.default_rng(752).random((9, 46, 9), dtype="f4")


def spoor(g):
    rows = jaw_drops(g) if g.captured else []
    for t, x, y, z, weight, index in g.forest_steps:
        a = g.t - t
        if not 0.0 <= a < 1.14:
            continue
        q = trackBits[index % len(trackBits)]
        col = np.zeros((len(q), 12), dtype="f4")
        phase = 6.283 * q[:, 0]
        force = weight * (0.52 + 0.86 * q[:, 1])
        dist = 0.27 + 0.46 * q[:, 6] + a * force * 1.38
        col[:, 0] = x + np.sin(phase) * dist
        col[:, 2] = z + np.cos(phase) * dist
        col[:, 1] = y + 0.044 + a * (1.68 + q[:, 3] * 2.5) * weight - 5.0 * a * a
        col[:, 3] = np.sin(phase + 5.0 * a) * 0.54
        col[:, 4] = np.cos(phase + 12.0 * a) * 0.74
        col[:, 5] = np.cos(phase + 5.0 * a) * 0.54
        col[:, 6] = 0.005 + 0.023 * q[:, 2]
        col[:, 7] = 0.06 + 0.041 * q[:, 1]
        col[:, 8:11] = (0.125 + 0.29 * q[:, 7:8]) * np.array([0.97, 1.06, 0.53])
        col[:, 11] = np.clip((col[:, 1] - y + 0.09) * 4.0, 0, 1) * max(0.0, 1.0 - a)
        dust = col[:14]
        dust[:, 1] = y + 0.069 + a * (0.33 + q[:14, 7] * 0.63)
        dust[:, 6] = 0.23 + 0.4 * a + 0.08 * q[:14, 4]
        dust[:, 7] = -1.0
        dust[:, 8:11] = np.array([0.49, 0.427, 0.343])
        dust[:, 11] = 0.098 * (1.0 - a / 1.14) ** 1.25
        rows.append(col)
    if g.roar >= 0.0 and g.roar < 2.28 or g.ram > 0.81 and g.ram < 1.22:
        age = g.roar if g.roar >= 0.0 else g.ram - 0.81
        q = trackBits[0]
        a = np.minimum(age, (q[:, 3] + age * 2.2) % 1.0 * 0.436)
        air = np.zeros((len(q), 12), "f4")
        forward = np.array([sin(g.head), 0.0, cos(g.head)])
        muzzle = 0.62 * g.M[13, :3, 3] + 0.38 * g.M[14, :3, 3] + forward * 1.05
        air[:, 3:6] = (q[:, :3] - 0.5) * 2.2 + forward * 4.33
        air[:, :3] = muzzle + air[:, 3:6] * a[:, None]
        air[:, 1] -= a * a * 3.3 + 0.23
        air[:, 6] = 0.007 + 0.005 * q[:, 4]
        air[:, 7] = 0.011
        air[:, 8:11] = np.array([0.91, 0.943, 0.95])
        air[:, 11] = (
            0.66
            * ease(age, 0.0, 0.13)
            * (1.0 - ease(age, 1.78, 2.25))
            * np.maximum(0.0, 1.0 - a / 0.44)
        )
        air[:9, 6] = 0.19 + a[:9] * 0.66
        air[:9, 7] = -1.0
        air[:9, 11] *= 0.135
        rows.append(air)
    return rows


# Beads of rain shaken from the snout and jacket. Each little sheet of
# spray inherits the velocity of the mouth just before a change of direction.
def jaw_drops(g):
    import grip

    t = g.grab_age
    cols = []
    for k, (mark, power) in enumerate(
        ((0.012, 0.31), (0.43, 0.34), (1.06, 0.47), (1.365, 0.40), (1.97, 0.66))
    ):
        a = t - mark
        if not (0.0 < a < 0.84):
            continue
        origin = grip.anchor(g, mark)
        q = trackBits[k + 1]
        local = grip.frame(g, mark)
        col = np.zeros((len(q), 12), dtype="f4")
        vel = grip.velocity(g, mark - 0.062) * power
        col[:, 3:6] = (q[:, :3] - 0.5) * [4.6, 4.2, 4.6] + vel
        col[:, :3] = (
            origin
            + np.array([0.0, 0.026, 0.0])
            + ((q[:, 3:6] - 0.5) * [0.88, 0.41, 0.76]) @ local.T
            + col[:, 3:6] * a
        )
        col[:, 1] -= 4.905 * a * a
        col[:, 4] -= 9.81 * a
        col[:, 6] = 0.0025 + 0.007 * q[:, 7]
        col[:, 7] = 0.010 + 0.014 * q[:, 8]
        col[:, 8:11] = np.array([0.88, 0.94, 1.0])
        col[:, 11] = (
            (0.43 + 0.46 * q[:, 6]) * max(0.0, 1.0 - a / 0.84) * ease(a, 0.0, 0.042)
        )
        cols.append(col)
    return cols
