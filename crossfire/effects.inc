# Volumetric-looking eddies are sorted in camera depth. Muzzle flare, ejecta,
# vapour and splinters otherwise reuse the game's rain and splash buffers.
_fxRng = np.random.default_rng(3015)
_fxSeeds = _fxRng.random((17, 198, 10), dtype="f4")


def _buildCartridge():
    # A single instanced lathe mesh with a recessed, open mouth.
    profile = (
        (0.0, -0.5, -1.0),
        (0.89, -0.5, -1.0),
        (1.0, -0.484, -0.2),
        (1.0, -0.431, 0.0),
        (0.85, -0.42, 0.0),
        (0.85, -0.39, 0.0),
        (0.961, -0.37, 0.0),
        (0.962, -0.279, 0.0),
        (0.95, 0.373, 0.0),
        (0.93, 0.48, 0.0),
        (0.9, 0.496, 0.2),
        (0.76, 0.495, 1.0),
        (0.72, 0.437, 0.0),
        (0.7, 0.18, 0.0),
        (0.0, 0.16, 0.0),
    )
    points = []
    for ir, (r, z, d) in enumerate(profile):
        for i in range(16):
            x, y = cos(i * pi / 8.0), sin(i * pi / 8.0)
            points.append(
                [r * x, r * y, z, x * (1 - abs(d)), y * (1 - abs(d)), d, ir / 14.0]
            )
    idx = np.arange(16 * (len(profile) - 1)).reshape((-1, 16))
    b = np.roll(idx, -1, axis=1)
    triangles = np.stack((idx, b, b + 16, b + 16, idx + 16, idx), -1).astype("i")
    shader = ctx.program(
        vertex_shader="""#version 330
    in vec3 pt,normal,centre,axis1,axis2,axis3;
    in float profile,material;
    out vec3 N,P;
    out float ring,variant,h;
    uniform mat4 vp;
    void main(){
        P=centre+pt.x*axis1+pt.y*axis2+pt.z*axis3;
        N=normal.x*normalize(axis1)+normal.y*normalize(axis2)+normal.z*normalize(axis3);
        ring=profile;
        h=pt.z;
        variant=material;
        gl_Position=vp*vec4(P,1.);
    }
    """,
        fragment_shader="""#version 330
    in vec3 N,P;
    in float ring,variant,h;
    uniform vec3 eye;
    out vec4 o;
    void main(){
        vec3 n=normalize(N), v=normalize(eye-P);
        vec3 sun=normalize(vec3(.49,.56,-.86));
        if (dot(v,n)<0.)n=-n;
        vec3 color=vec3(.92,.57,.22);
        float shine=1.;
        if(variant==2. && h>-.294){
            color=vec3(.59,.057,.029);shine=.24;
        }
        if(variant>5.){
            color=vec3(.168,.21,.163);
            if(h<-.377||h>.346)color=vec3(.075,.081,.073);
            if(abs(h-.20)<.061 || abs(h+.307)<.018)color=vec3(.921,.731,.325);
            if(abs(h+.06)<.08)color=vec3(.64,.67,.64);
            shine=.29;
        }
        if(ring>.811)color*=.163;
        float glint=pow(max(0.,dot(n,normalize(v+sun))),26.);
        color*=.49+.35*n.y+1.26*max(0.,dot(sun,n));
        color+=vec3(1.,.89,.57)*glint*shine*2.5+pow(1.-max(0.,dot(n,v)),4.)*.19;
        o=vec4(color,1.);
    }
    """,
    )
    slots = ctx.buffer(reserve=13 * 4 * 64)
    vao = ctx.vertex_array(
        shader,
        [
            (
                ctx.buffer(np.asarray(points, "f4")),
                "3f 3f 1f",
                "pt",
                "normal",
                "profile",
            ),
            (
                slots,
                "3f 3f 3f 3f 1f/i",
                "centre",
                "axis1",
                "axis2",
                "axis3",
                "material",
            ),
        ],
        ctx.buffer(triangles),
    )

    def draw(rows, vp, C):
        if not rows:
            return
        slots.write(np.asarray(rows[:64], "f4"))
        ctx.enable_only(gl.DEPTH_TEST)
        assign(shader, vp=vp.T, eye=C)
        vao.render(instances=min(64, len(rows)))

    return draw


_casings = _buildCartridge()


def _buildSmoke():
    # Soft turbulent sprite edges sampled in a frame tied to each eddy. Only
    # sprite centres move; the cloud does not swim as the camera turns.
    p = ctx.program(
        vertex_shader="""#version 330
    in vec3 position;
    in vec4 data;
    in vec4 color;
    uniform mat4 vp;
    uniform float f;
    out vec2 uv;
    out vec2 seed;
    out vec4 tint;
    void main(){
        vec4 clip=vp*vec4(position,1.);
        vec2 xy=vec2(gl_VertexID%2,gl_VertexID/2)*2.-1.;
        gl_Position=clip+vec4(xy*vec2(2.,3.5556)*f*data.x,0.,0.);
        if(clip.w<.13)gl_Position=vec4(3.,3.,3.,1.);
        float c=cos(data.y),s=sin(data.y);
        uv=mat2(c,s,-s,c)*xy;
        seed=data.zw;
        tint=vec4(color.rgb,color.a*smoothstep(.10,.79,clip.w));
    }
    """,
        fragment_shader="""#version 330
    uniform sampler2D grain;
    in vec2 uv;
    in vec2 seed;
    in vec4 tint;
    out vec4 o;
    void main(){
        float r=dot(uv,uv);
        if(r>1.0)discard;
        vec2 p=seed+uv*.0059;
        float lump=texture(grain,p).r*.59+texture(grain,p*2.68).r*.244+texture(grain,p*5.72).r*.107+texture(grain,p*11.6).r*.059;
        float opacity=smoothstep(0.,.71,.70+.54*(lump-.5)-r);
        float scattering=.638+.51*lump+.186*uv.y;
        o=vec4(tint.rgb*scattering,opacity*tint.a);
    }
    """,
    )
    buf = ctx.buffer(reserve=4096 * 11 * 4)
    vao = ctx.vertex_array(p, [(buf, "3f 4f 4f/i", "position", "data", "color")])

    def draw(rows, vp, C, f):
        if not rows:
            return
        particles = np.vstack(rows)
        front = (particles[:, :3] - C) @ vp[3, :3]
        particles = particles[np.argsort(-front)]
        particles = particles[particles[:, 10] > 0.001][:4096]
        if not len(particles):
            return
        buf.write(np.ascontiguousarray(particles, "f4"))
        noise.use(6)
        assign(p, vp=vp.T, f=f, grain=6)
        ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
        ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
        main.depth_mask = False
        vao.render(gl.TRIANGLE_STRIP, vertices=4, instances=len(particles))
        main.depth_mask = True

    return draw


_vapour = _buildSmoke()


def _mist(seed, origin, dir, age, power, air, impact=False):
    if age < 0.0 or age >= 1.01:
        return
    q = seed[:15]
    row = np.zeros((len(q), 11), "f4")
    shift = age * 0.82
    row[:, :3] = (
        origin
        + (q[:, :3] - 0.5) * (0.083 + 0.51 * shift) * power
        + dir * (0.088 + (0.14 + 0.55 * shift) * q[:, 5:6]) * power
    )
    row[:, 1] += (0.32 + 0.54 * q[:, 3]) * shift
    row[:, 0] -= 0.13 * shift
    row[:, 3] = (0.047 + 0.071 * q[:, 6] + 0.28 * shift) * power
    row[:, 4] = q[:, 5] * 6.0 + shift * (q[:, 4] - 0.5) * 3.0
    row[:, 5:7] = q[:, 7:9] + 0.0028 * shift
    row[:, 7:10] = np.array(
        [0.52, 0.465, 0.368] if impact else [0.614, 0.666, 0.703]
    ) * (0.82 + 0.355 * q[:, 4:5])
    row[:, 10] = (0.057 + 0.104 * q[:, 6]) * (1.0 - age / 1.01) ** 2 * power
    air.append(row)


def _smokeColumn(seed, origin, age, t, air):
    # Replenish the lowest layer while the canister vents. Older parcels
    # form long rolling banks downwind. Near-camera attenuation keeps
    # the character, sights and route legible inside the smoke screen.
    if age < 0:
        return
    q = seed[:118]
    life = (q[:, 0] + age * (0.076 + 0.093 * q[:, 5])) % 1.0
    r = np.zeros((len(q), 11), "f4")
    phase = q[:, 1] * 2 * pi + 0.82 * life
    spread = 4.4 * ease(age, 0.0, 1.57)
    dist = q[:, 2] ** 0.52 * spread * (0.78 + 0.33 * life)
    r[:, 0] = origin[0] + np.cos(phase) * dist - life * 0.84
    r[:, 2] = origin[2] + np.sin(phase) * dist + life * 0.34
    r[:, 1] = origin[1] + 0.11 + life * (1.2 + 2.02 * q[:, 7]) * ease(age, 0.0, 1.1)
    r[:, 3] = (0.85 + 1.33 * q[:, 3] + life * 0.73) * ease(age + 0.094, 0.0, 0.783)
    r[:, 4] = q[:, 4] * 2 * pi + (q[:, 9] - 0.5) * life * 3.18
    r[:, 5:7] = q[:, 7:9] + 0.0127 * life[:, None]
    r[:, 7:10] = np.array([0.595, 0.648, 0.635]) * (
        0.725 + 0.40 * life[:, None] + 0.24 * q[:, 4:5]
    )
    r[:, 10] = (
        (0.08 + 0.191 * q[:, 8] ** 2)
        * np.sin(life * pi) ** 0.75
        * ease(age + 0.06, 0.0, 0.64)
        * (1.0 - ease(age, 6.83, 8.32))
    )
    air.append(r)


def _shell(origin, k, pan, age, t, cases, road_speed):
    if k == 5 or age < 0:
        return
    dt = age - (0.31 if k == 2 else 0.267 if k == 4 else 0.017)
    if dt < 0:
        return
    shot = k == 2
    heading = pan + 0.051 * sin(t * 72.0)
    direction = np.array([cos(heading), 0.0, sin(heading)])
    along = np.array([sin(heading), 0.0, -cos(heading)])
    drift = direction * (1.37 + 0.53 * cos(t * 71.0)) - 0.52 * along
    speed = 1.54 + 0.25 * sin(t * 382.0)
    h = max(0.0, origin[1] - nav.surface(origin[0], origin[2]))
    flight = (speed + math.sqrt(speed**2 + 19.62 * h)) / 9.81
    pos = origin + drift * (min(flight, dt) + max(0.0, dt - flight) * 0.24)
    # The case stays in the moving action through cycling. After
    # ejection it falls with the velocity it had inside the cabin.
    pos += road_speed * (min(age, flight + (age - dt)) + 0.11 * max(0.0, dt - flight))
    floor = nav.surface(pos[0], pos[2]) + 0.011
    if dt < flight:
        pos[1] = max(floor, origin[1] + speed * dt - 4.905 * dt * dt)
    else:
        bounce = min(0.33, dt - flight)
        pos[1] = floor + 1.62 * bounce - 4.905 * bounce * bounce
    spin = min(dt, flight + 0.33)
    rot = Y(-pan + 36 * spin) @ Z(1.31 + 12.0 * spin) @ X(0.52 + 17.6 * spin)
    radius = 0.0141 if shot else 0.0083
    length = 0.073 if shot else 0.033 if k == 1 else 0.056
    cases.append(
        [
            *pos,
            *(rot[:3, 0] * radius),
            *(rot[:3, 1] * radius),
            *(rot[:3, 2] * length),
            k,
        ]
    )


def _makeFlash(muzzle, d, age, k, q, power, shine):
    if age > 0.139:
        return
    front = muzzle + d * 0.077
    jet = (1.0 - ease(age, 0.023, 0.088)) * power
    tone = [2.1, 0.335, 0.042] if k == 5 else [1.86, 0.78, 0.144]
    a = np.zeros((34, 12), "f4")
    a[:, :3] = front + d * np.array(q[:34, 1:2]) * 0.153 * power
    a[:, 3:6] = d + (q[:34, 3:6] - 0.5) * 1.62
    a[:, 6] = (0.004 + q[:34, 6] * 0.021) * power
    a[:, 7] = (0.044 + 0.214 * q[:34, 7] ** 3) * power
    a[:, 8:11] = tone
    a[:, 11] = jet * 0.77
    a[0, :3] = front + d * 0.091 * power
    a[0, 3:6] = d
    a[0, 6:8] = (0.044 * power, 0.336 * power)
    a[0, 8:11] = [3.0, 2.18, 1.27]
    glow = 1.0 - ease(age, 0.017, 0.123)
    for i, (radius, tint, alpha) in enumerate(
        (
            (0.78, [1.0, 0.31, 0.048], 0.22),
            (0.367, tone, 0.59),
            (0.139, [2.1, 1.24, 0.63], 0.83),
            (0.077, [3.0, 2.27, 1.48], 1.0),
        ),
        1,
    ):
        a[i, :3] = front
        a[i, 6:8] = (radius * power, -1.0)
        a[i, 8:11] = tint
        a[i, 11] = alpha * glow
    shine.append(a)


def _flecks(loc, dir, q, age, power, hit, shine, bits):
    if age < 0.0 or age > 0.65:
        return
    wet = loc[1] < 0.023 and land.ground(loc[0], loc[2]) < 0.0
    n = 25 if hit else 47
    a = np.zeros((n, 12), "f4")
    a[:, 3:6] = (q[:n, :3] - 0.5) * 4.4 - dir * (0.43 + 1.81 * q[:n, 5:6])
    a[:, 4] += 0.32 + (3.29 if wet else 1.66) * q[:n, 3]
    a[:, :3] = loc + a[:, 3:6] * age
    a[:, 1] -= 4.905 * age * age
    a[:, 4] -= age * 9.81
    a[:, 6] = (0.0031 + q[:n, 4] * 0.011) * power
    a[:, 7] = 0.006 + 0.011 * q[:n, 1]
    col = (
        (0.822, 0.897, 0.901)
        if wet
        else (0.563, 0.41, 0.232)
        if not hit
        else (0.795, 0.533, 0.206)
    )
    a[:, 8:11] = np.array(col) * (0.61 + 0.65 * q[:n, 6:7])
    a[:, 11] = (
        (0.39 + q[:n, 8] * 0.54) * (1.0 - ease(age, 0.093, 0.557)) * (a[:, 1] >= 0.002)
    )
    bits.append(a)
    if not wet and age < 0.231:
        sparks = a[:10].copy()
        sparks[:, 7] = 0.023
        sparks[:, 8:11] = [2.17, 1.066, 0.341]
        sparks[:, 11] *= 1.0 - ease(age, 0.017, 0.232)
        shine.append(sparks)
        fl = np.array(
            [
                [
                    *loc,
                    0.0,
                    0.0,
                    0.0,
                    0.306 * power,
                    -1.0,
                    1.16,
                    0.581,
                    0.121,
                    0.67 * (1.0 - ease(age, 0.0, 0.107)),
                ]
            ],
            "f4",
        )
        shine.append(fl)


def _venom(seed, origin, end, age, shine, bits):
    if not 0 <= age <= 0.636:
        return
    q = seed[:61]
    a = np.zeros((len(q), 12), "f4")
    delta = np.minimum(age, q[:, 0] ** 2 * 0.235)
    lin = (age - delta[:, None]) / 0.63
    a[:, :3] = origin + (end - origin) * lin + delta[:, None] * (q[:, 1:4] - 0.5) * 1.94
    a[:, 1] += 2.95 * lin[:, 0] * (1.0 - lin[:, 0]) - 4.905 * delta**2
    a[:, 3:6] = (end - origin) / 0.63
    a[:, 6] = 0.004 + 0.029 * q[:, 2] ** 2
    a[:, 7] = 0.0021
    a[:, 8:11] = np.array([0.311, 0.823, 0.068]) * (0.74 + 0.57 * q[:, 7:8])
    a[:, 11] = 0.88 * (1.0 - delta / 0.24)
    a[:3, 6] = 0.052
    bits.append(a)
    glow = a[:11].copy()
    glow[:, 6:8] = (0.16, -1.0)
    glow[:, 11] *= 0.22
    glow[0, 6] = 0.339
    shine.append(glow)


def drawEffects(g, VP, C, f):
    if g.preview:
        return
    shine = []
    dust = []
    bits = []
    cases = []
    for t, muzzle, end, k, hit, eject, pan, road_speed in getattr(g, "traces", ()):
        age = g.t - t
        q = _fxSeeds[int(t * 114.0) % len(_fxSeeds)]
        power = (0.0, 0.85, 1.44, 0.87, 1.28, 1.05)[k]
        d = unit(end - muzzle)
        _shell(eject, k, pan, age, t, cases, road_speed)
        _makeFlash(muzzle + road_speed * min(age, 0.073), d, age, k, q, power, shine)
        _mist(q, muzzle, d, age, power, dust)
        if k == 5:
            continue
        dist = np.linalg.norm(end - muzzle)
        if age < 0.064 and dist > 0.34:
            start = muzzle + d * 0.091
            run = min(dist - 0.102, 1.9 + age * 613.0)
            length = min(run, 3.56)
            shine.append(
                np.array(
                    [
                        [
                            *(start + d * (run - length * 0.5)),
                            *d,
                            0.0057,
                            length,
                            1.45,
                            0.812,
                            0.286,
                            0.72 * (1.0 - age / 0.064),
                        ]
                    ],
                    "f4",
                )
            )
        if dist < 78.0:
            delay = max(0.0, age - 0.012)
            _flecks(end, d, q, delay, power, hit, shine, bits)
            if end[1] > 0.024:
                _mist(q, end, -d, delay, power * 0.84, dust, True)
    for t, origin, dest in getattr(g, "smoke", ()):
        age = g.t - t
        q = _fxSeeds[int(t * 114.0) % len(_fxSeeds)]
        u = min(1.0, age / 0.64)
        loc = origin + (dest - origin) * u
        loc[1] += 4.0 * u * (1.0 - u) * 1.27
        rot = Y(u * 17.0) @ X((1.0 - u) * 10.57)
        cases.append(
            [
                *loc,
                *(rot[:3, 0] * 0.054),
                *(rot[:3, 1] * 0.054),
                *(rot[:3, 2] * 0.164),
                7,
            ]
        )
        _smokeColumn(q, dest, age - 0.64, g.t, dust)
    for t, origin, dest in getattr(g, "venom", ()):
        q = _fxSeeds[int(t * 114.0) % len(_fxSeeds)]
        _venom(q, np.asarray(origin), np.asarray(dest), g.t - t, shine, bits)
    _casings(cases, VP, C)
    if bits:
        cloud(bits, VP, f, False, True)
    _vapour(dust, VP, C, f)
    if shine:
        cloud(shine, VP, f, True, True)
