import species as _sp
import wallguard
import fieldguide as _fish

_crit = ctx.program(vertex_shader=shader("fauna_v"), fragment_shader=shader("fauna_f"))
_kits = {}
for _name, (_v, _i, _j) in _sp.mesh.items():
    _kits[_name] = ctx.vertex_array(
        _crit,
        [
            (
                ctx.buffer(_v.tobytes()),
                "3f 3f 3f 4f",
                "point0",
                "normal0",
                "pigment",
                "key",
            )
        ],
        ctx.buffer(_i.tobytes()),
    )
_hide = tex2(Image.fromarray(_sp.scales))
_pelts = {
    "raptor": [
        ((0.341, 0.219, 0.105), (0.678, 0.527, 0.33), (0.96, 0.595, 0.172)),
        ((0.134, 0.238, 0.252), (0.55, 0.524, 0.366), (0.207, 0.694, 0.73)),
        ((0.377, 0.103, 0.054), (0.648, 0.463, 0.237), (0.871, 0.396, 0.163)),
    ],
    "dilo": [((0.117, 0.323, 0.244), (0.606, 0.572, 0.382), (0.937, 0.672, 0.149))],
    "carno": [((0.386, 0.137, 0.083), (0.578, 0.397, 0.26), (0.677, 0.298, 0.148))],
    "trike": [((0.272, 0.305, 0.231), (0.617, 0.529, 0.41), (0.77, 0.468, 0.217))],
    "brach": [((0.364, 0.274, 0.169), (0.702, 0.579, 0.396), (0.679, 0.56, 0.358))],
}


_pelts.update(_fish.HIDES)


# Soft contact footprints laid over the land heightfield and the water surface.
def _makeContacts():
    _bed = ctx.texture((land.N, land.N), 1, land.BED.astype("f4").tobytes(), dtype="f4")
    _far = ctx.texture(
        (island.N, island.N), 1, island.BED.astype("f4").tobytes(), dtype="f4"
    )
    _far.filter = (gl.LINEAR, gl.LINEAR)
    _bed.filter = (gl.LINEAR, gl.LINEAR)
    _bed.repeat_x = _bed.repeat_y = False
    _shader = ctx.program(
        vertex_shader=shader("fauna_shadow_v"), fragment_shader=shader("fauna_shadow_f")
    )
    n = 14
    x, z = np.meshgrid(np.linspace(-1, 1, n), np.linspace(-1, 1, n))
    uv = np.dstack((x, z)).astype("f")
    j = np.arange(n * n).reshape(n, n)[:-1, :-1].ravel()
    idx = (j[:, None] + np.array([[0, 1, n, 1, n, n + 1]])).astype("i")
    _poses = ctx.buffer(reserve=32 * 120)
    _draw = ctx.vertex_array(
        _shader,
        [(ctx.buffer(uv), "2f", "q"), (_poses, "4f 4f/i", "pos", "span")],
        ctx.buffer(idx),
    )

    def contacts(rows, vp):
        if not rows:
            return
        values = np.array(rows[:120], dtype="f")
        _poses.write(values.tobytes())
        _bed.use(1)
        _far.use(3)
        assign(
            _shader,
            vp=vp.T,
            landBed=1,
            coastBed=3,
            grid=(float(-land.AXIS[0]), float(land.N)),
        )
        ctx.enable_only(gl.DEPTH_TEST | gl.BLEND)
        ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
        main.depth_mask = False
        _draw.render(instances=len(values))
        main.depth_mask = True
        ctx.enable_only(gl.DEPTH_TEST)

    return contacts


_faunaContacts = _makeContacts()


def _startle_flock():
    # One batch of small silhouettes. The shoulders are fixed to the body,
    # the trailing edge and wing tips follow different beats during takeoff.
    program = ctx.program(
        vertex_shader="""#version 330
in vec4 vertex;
uniform mat4 vp;
uniform vec4 launch;
uniform float age;
out float light;
void main(){
    float i=vertex.w;
    float t=max(0.,age-.085*i);
    float angle=launch.w+.22*(i-2.5)+.19*sin(2.*t+i);
    vec2 f=vec2(sin(angle),cos(angle));
    vec2 r=vec2(f.y,-f.x);
    vec3 p=vertex.xyz;
    float beat=sin(t*(19.+i)+i*2.37-2.1*p.z);
    float pitch=beat*1.09*(1.-.76*smoothstep(2.,4.3,t));
    float flap=max(0.,abs(p.x)-.053);
    p.y+=flap*sin(pitch);
    p.x-=sign(p.x)*flap*(1.-cos(pitch));
    p*=smoothstep(0.,.26,t)*(1.-smoothstep(4.,5.3,t));
    vec3 center=launch.xyz;
    center.xz+=f*(.29+t*(4.+.44*i))+r*(.85*sin(3.21*i));
    center.y+=.24*i+2.7*t+.69*sin(t*2.3+i)-.063*beat;
    center.xz+=p.x*r+p.z*f;
    center.y+=p.y;
    gl_Position=vp*vec4(center,1.);
    light=.068+.04*beat+.025*i;
}""",
        fragment_shader="""#version 330
in float light;
out vec4 o;
void main(){o=vec4(vec3(.78,.92,.98)*light,1.);}
""")
    rows = []
    for bird in range(6):
        for side in (-1, 1):
            tail, head = (0,.04,-.26), (0,.045,.235)
            root, shoulder = (side*.06,-.027,-.04), (side*.058,.02,.105)
            tip, wrist = (side*.58,.03,-.09), (side*.31,.07,.116)
            elbow = (side*.29,.022,-.114)
            for tri in ((tail, root, head), (head,root,shoulder),
                        (root,shoulder,wrist),(root,wrist,elbow),(wrist,tip,elbow)):
                rows.extend((*pt,bird) for pt in tri)
    flock = ctx.vertex_array(program,[(ctx.buffer(np.asarray(rows, "f4")), "4f", "vertex")])

    def draw(g,vp):
        launch = getattr(g,"flight_birds",None)
        if launch and 0 <= g.t-launch[0] <= 5.82:
            assign(program, vp=vp.T, age=g.t-launch[0], launch=launch[1:])
            flock.render()
    return draw


_drawFlock = _startle_flock()


def drawFauna(g, vp, cam, t, fl, mirror):
    if not getattr(g, "fauna", None):
        return
    _hide.use(0)
    relief.use(11)
    assign(_crit, vp=vp.T, cam=cam, flare=fl, scales=0)
    shade = []
    for a in g.fauna:
        if abs(a.x - cam[0]) > 96 or abs(a.z - cam[2]) > 96 or a.kind not in _kits:
            continue
        h = _sp.mesh[a.kind][2][0, 1].item()
        clip = vp @ np.array([a.x, a.y + h, a.z, 1.0])
        margin = 5.8 if a.kind == "ptera" else h * 3.9 + 1.2
        if (
            clip[3] < -margin
            or abs(clip[0]) > clip[3] + margin * 2.0
            or abs(clip[1]) > clip[3] + margin * 2.8
        ):
            continue
        a._gone = g.gone
        _sp.update(a, t, clip[3])
        if (
            not mirror
            and clip[3] < 34.0
            and a.mode not in ("clutch", "pounce")
            and a.kind != "mosa"
        ):
            wide = 1.0 if a.kind in _fish.GRAZERS else 0.74
            width = max(0.63, h * wide)
            length = h * 1.57
            opacity = 0.22 if a.mode == "pounce" else 0.88
            if a.mode == "dead":
                width *= 1.5
            c, s = cos(a.yaw), sin(a.yaw)
            if a.kind == "ptera":
                surface = nav.surface(a.x, a.z)
                opacity = 0.61 * (1 - ease(a.y - surface, 2.0, 14.0))
                shade.append((a.x, surface, a.z, c, s, 3.1, 1.05, opacity))
            else:
                shade.append((a.x, a.y, a.z, c, s, width, length, opacity))
            if (
                a.kind != "ptera"
                and a.mode not in ("pounce", "dead")
                and clip[3] < 15.0
            ):
                for k in (20, 24, 27, 30) if wide > 0.97 else (20, 24):
                    p = _sp.transform(a._bones[k].T, _sp.mesh[a.kind][2][k])
                    q = 0.3 * h
                    strength = 1.0 - ease(p[1] - a.y, 0.07 * h, 0.35 * h)
                    shade.append(
                        (
                            p[0] + s * 0.085 * h,
                            a.y,
                            p[2] + c * 0.085 * h,
                            c,
                            s,
                            q,
                            q * 1.62,
                            strength,
                        )
                    )
        ds, bs, ac = _pelts[a.kind][a.uid % len(_pelts[a.kind])]
        palette=a._bones
        marine = a.kind == "mosa"
        key = _sp.marine_key(a) if marine else a.kind
        if marine:
            ds, bs, ac = getattr(a, "coat", (ds, bs, ac))
        elif getattr(a, "breed", None):
            ds,bs,ac=a.coat
            if a.breed=="Therizinosaurus":
                key=a.breed
            palette=palette.copy()
            scale=np.asarray(a.scale,dtype="f4")
            palette[:,:,:3]*=scale
            palette[:,3,:3]+=(1-scale)*np.array([a.x,a.y,a.z])
        assign(
            _crit,
            joints=palette,
            **wallguard.uniforms(g, a.kind, a.x, a.y, a.z, a.yaw),
            marks=(1.-a.hp/a.full if hasattr(a,"full") else 0.,float(hasattr(a,"legend")),float(a.kind=="raptor")),
            dorsal=ds,
            belly=bs,
            accent=ac,
            size=h,
            vitality=(float(a.hp>0),min(1.,a.speed/7.),a.uid%131),
            seed=(a.uid % 17) * 0.127,
            shock=bell(a.hit, 0.019, 0.063),
        )
        detailed = not mirror and quality and clip[3] < (0,7,13,21)[quality]
        (close_kits.get(key,_kits[key]) if detailed else _kits[key]).render()

    if not mirror:
        for row in getattr(g,"predator_tracks",()):
            age = g.t - row[0]
            if 0 <= age < 18 and abs(row[1]-cam[0])<31 and abs(row[3]-cam[2])<31:
                shade.append((*row[1:], -.78 * min(1.,(18.-age)/8.)))
        _faunaContacts(shade, vp)
        _drawFlock(g,vp)
