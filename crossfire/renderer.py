import species, expansion, island, wallguard
from drivefire import flare_position
import survivor as ranger
import land, jungle, structures
import navigation as nav
from math import exp
from geometry import *
import os, moderngl as gl, pygame
from PIL import Image, ImageDraw, ImageFont
from sim import clamp, CAST, BURN, FLIGHT, LOOK_LIMIT
from rig import Rig
from splashes import splash

ctx = (
    gl.create_context(require=330)
    if pygame.display.get_surface()
    else gl.create_standalone_context(require=330)
)
W = int(os.environ.get("PRIMAL_RES", 1920))
H = W * 9 // 16
asp = 16 / 9
if getattr(ctx,"fast",False):
    species.chain_kernel=ctx.api.chains


def shader(name):
    s = (ROOT / (name + ".glsl")).read_text()
    if "#include submerged" in s:
        s = s.replace("#include submerged", (ROOT / "submerged.glsl").read_text())
    if "#include guard" in s:
        s = s.replace("#include guard", (ROOT / "guard.glsl").read_text())
    return (
        s.replace("#include sight", (ROOT / "sight.glsl").read_text())
        if "#include sight" in s
        else s
    )


def include(name):
    path = ROOT / (name + ".inc")
    exec(compile(path.read_text(), str(path), "exec"), globals())


def screen(name):
    p = ctx.program(
        vertex_shader="""#version 330
 out vec2 tc;
 void main(){tc=vec2(gl_VertexID==2?2.:0.,gl_VertexID==1?2.:0.);gl_Position=vec4(tc*2.-1.,0,1);}
 """,
        fragment_shader=shader(name),
    )
    return p, ctx.vertex_array(p, [])


def tex2(im):
    tx = ctx.texture(im.size, len(im.getbands()), im.tobytes())
    tx.build_mipmaps()
    tx.filter = gl.LINEAR_MIPMAP_LINEAR, gl.LINEAR
    return tx


def assign(p, **kw):
    for key, val in kw.items():
        if key in p:
            if isinstance(val, np.ndarray) and len(val.shape) > 1:
                p[key].write(np.asarray(val, dtype="f4").tobytes())
            elif isinstance(val, np.ndarray):
                p[key].value = tuple(val)
            else:
                p[key].value = val


def framebuffer(w, h, fp="f2"):
    tx = ctx.texture((w, h), 4, dtype=fp)
    tx.repeat_x = tx.repeat_y = False
    if w == W and fp == "f2":
        depth = ctx.depth_texture((w, h))
        depth.compare_func = ""
        depth.repeat_x = depth.repeat_y = False
        depth.filter = gl.NEAREST, gl.NEAREST
    else:
        depth = ctx.depth_renderbuffer((w, h))
    buf = ctx.framebuffer([tx], depth)
    return tx, buf


dino = ctx.program(vertex_shader=shader("animal"), fragment_shader=shader("skin"))
mv = ctx.buffer(verts.tobytes())
mi = ctx.buffer(inds.tobytes())
ma = ctx.vertex_array(
    dino, [(mv, "3f 3f 4f 2f 4f 4f", "v", "vn", "vt", "uv", "bone", "weight")], mi
)
dtex = [tex2(Image.open(ROOT / f"skin{i}.tex").convert("RGB")) for i in [0, 2, 3]]
assign(dino, albedo=0, bumps=1, ao=2)
mtex, main = framebuffer(W, H)
rtex, mir = framebuffer(W // 2, H // 2)
otex, out = framebuffer(W, H, "f1")
env, quad = screen("world")
sky, skyQuad = screen("sky")
noise = tex2(
    Image.fromarray(
        np.random.default_rng(23).integers(0, 256, (512, 512, 4), dtype="u1")
    )
)
post, pquad = screen("post")
include("shadow")


def drawAnimal(V, eyept, t, fl):
    dmap.use(5)
    noise.use(6)
    for i, tx in enumerate(dtex):
        tx.use(i)
    assign(
        dino,
        vp=V.T,
        cam=eyept,
        t=t,
        flare=fl,
    )
    rex_vao.render()


def project(m, pt):
    clip = m @ np.array([*pt, 1.0])
    return clip[:2] / clip[3] * 0.5 + 0.5


for name in ("foreground", "weather", "props", "plants"):
    include(name)
include("equipment")
include("terrain")
include("rim")
include("works")
include("jungle")
include("gun")
include("outposts")
include("districts")
include("fauna")
include("effects")
include("groves")
include("motor")
include("province")
include("salvage")
include("clutch")
include("gunner")
include("details")
include("depths")
if hasattr(ctx,"api"):
    import arch
    arch.loaders.append(lambda: include("forward"))


def sheltered(g):
    return expansion.sheltered(g.x, g.z) or (
        hasattr(ctx, "api") and arch.indoors(g.x, g.floor + 1.5, g.z)
    )


def first_view(g):
    e = getattr(g, "exp", None)
    return (e and (e.first_person or e.inspect_until>g.t) and not
            (g.ride or g.pinned or g.recovery or g.captured or g.hide is not None or
             g.watching is not None or g.exp.drone>g.t or g.exp.chute))

def camera(g):
    t = g.t
    shake = sum(
        0.0074 * power * sin(47 * (t - a)) * math.exp(-7.5 * (t - a))
        for a, power in g.shakes
        if a <= t  # Earthquakes queue multiple pulses. Only decay active ones.
    )
    shake += 0.0011 * (sin(47 * t) + 0.55 * sin(101 * t) + 0.25 * cos(29 * t))
    d = bell(t - g.lastroll, 0.31, 0.163)
    h = bell(t - g.lasthit, 0.14, 0.15)
    if g.preview:
        pos = np.array([0.30, 1.465 + 0.04 * cos(2.82 * t), 1.51])
        yaw, elev, roll = g.pan, g.elev, -0.008 * cos(t * 2.12)
    else:
        yaw = g.pan + shake * 0.23
        elev = g.elev + shake * 0.48
        if g.roar >= 0 and g.first:
            # Only open the establishing shot if the player left the mouse idle.
            w = (
                ease(t - g.looked, 0.21, 1.0)
                * ease(g.roar, 0.0, 0.63)
                * (1 - ease(g.roar, 1.69, 3.0))
            )
            elev += (
                0.089
                * w
                * ease(cos(yaw - math.atan2(g.dx - g.x, g.z - g.dz)), 0.72, 0.97)
                * bell(g.elev + 0.105, 0.0, 0.135)
            )
        turn = g.roll[0] * cos(yaw) + g.roll[1] * sin(yaw)
        roll = shake * 0.5 + 0.039 * d * turn - 0.051 * h + 0.006 * g.walk * sin(g.pace)
        if not g.ride and not g.captured:
            stride=g.run*g.walk*(1.-g.aim_blend)
            elev+=.005*stride*sin(g.pace*2.-.36)
            roll+=.006*stride*sin(g.pace-.77)
            elev-=.007*bell(t-g.fall_hit,.084,.12)
        distance = g.orbit + 0.335 * g.run + 0.32 * d + 0.24 * g.walk
        side = min(0.91, 0.288 * g.orbit) * (0.97 - 0.26 * d)
        y = (
            0.998
            + 0.282 * (1.0 - ease(distance, 1.53, 3.75))
            + 0.057 * g.walk
            + 0.012 * g.walk * cos(g.pace * 2.0)
            - 0.20 * d
            - 0.053 * h
            + shake * 1.11
            - 0.24 * g.crouch
        )
        y += g.floor
        if g.swimming:
            # Keep the pivot above ripples even when the feet are submerged.
            y = 0.31 + 0.023 * cos(2.0 * g.pace) * g.walk
            side *= 0.66
        elif g.floor < 0 and not (g.captured or g.ride):
            y = max(y, 0.31)
        aim = g.aim_blend
        side += (0.685 - side) * aim
        sight = 0.45 if g.swimming else g.floor + 1.435 - 0.31 * g.crouch
        y += (sight - y) * aim + getattr(g, 'saddle', 0.)
        distance += (2.35 - distance) * aim
        yaw += g.drift
        elev += g.recoil
        fx, fz = g.x, g.z
        if getattr(getattr(g, "exp", None), "chute", False) and not g.captured:
            # Fit the canopy in the orbit. Blend back to the normal shoulder
            # view as the player aims or reaches the landing surface.
            spread = ease(g.floor - nav.surface(fx, fz), 0.0, 5.0) * (1.0 - aim)
            side *= 1.0 - spread
            y += 1.67 * spread
            distance += 5.6 * spread
        if g.captured:
            q = g.cine_scale
            fx += (g.cine_focus[0] - fx) * q
            fz += (g.cine_focus[2] - fz) * q
            y += q * (g.cine_focus[1] - y)
            side *= 1.0 - q
            roll += g.cine_roll
            distance += (getattr(g, "cine_distance", distance) - distance) * q
        if g.ride:
            if g.rear and not g.overturn:
                yaw = g.ride.yaw + pi
                elev = -0.183 + 0.219 * g.aim_blend + g.recoil
                yaw += g.drift
            side = 0.0
            distance = g.orbit + 3.83 + (4.5 if getattr(g.ride,"model",0)==8 else 0.) + 0.035 * abs(g.ride.speed)
            y = g.ride.y + 1.08 + (1.35 if getattr(g.ride,"model",0)==8 else 0.) + shake
            if g.ride.rig == 10 and not g.rear:
                # Sight the channel over the airboat's stern fan.
                y += 0.78
                distance += 1.10
            if not g.rear or g.overturn:
                # Give the charging head room behind the rear quarter.
                car = g.ride
                chase = g.roll_cam * ease(g.distance, 28.0, 17.0)
                grab = g.claw_cam
                if g.clutched:
                    grab *= 1.0 - 0.79 * ease(car.speed, 13.0, 18.0) * ease(
                        g.raider.age, 0.68, 1.38
                    )
                lead = chase * (
                    1.0 - ease(g.t - getattr(g, "roll_at", g.t), 0.06, 0.72)
                    if g.overturn
                    else 1.0
                )
                distance += (
                    (1.65 + 2.65 * ease(g.distance, 9.0, 15.0)) * chase
                    - 2.25 * grab
                    + 0.91 * g.leap_cam
                )
                fx -= 1.24 * g.leap_cam * cos(car.yaw)
                fz -= 1.24 * g.leap_cam * sin(car.yaw)
                fx -= (car.x - g.dx) * 0.235 * lead + 0.61 * grab * cos(car.yaw)
                fz -= (car.z - g.dz) * 0.235 * lead + 0.61 * grab * sin(car.yaw)
                y += 0.77 * lead + 0.08 * grab
                if g.overturn:
                    imp = g.overturn
                    settle = ease(imp.age, 1.0, 2.35)
                    y = imp.cy + 0.47 + 0.42 * lead - 0.48 * settle + shake
                    distance -= 3.42 * settle
                    roll += 0.097 * sin(imp.age * 5.2) * imp.side * (1.0 - settle)
                else:
                    roll += car.roll * 0.19
            if not g.overturn and not g.clutched:
                # Shoulder framing leaves the line of fire clear of the cage.
                a = g.aim_blend
                m = g.driver_pivot()
                fx += (m[0] - fx) * a
                fz += (m[2] - fz) * a
                y += (m[1] + 0.25 - y) * a
                shoulder = 1.32 if g.ride.rig == 10 else 1.11 * a
                side = -shoulder * cos(yaw - g.ride.yaw)
                distance += (4.48 - distance) * a
        elif getattr(g.recovery, "marine", False):
            from marine_impact import RESURFACE
            fall = g.recovery
            fade = 1.0 - ease(fall.age, 0.0, fall.slide + RESURFACE)
            side *= 0.66 * (1 - fade)
            distance += 3.83 * fade
            y = 0.31 + 0.77 * fade + shake
            roll += fall.side * 0.075 * sin(fall.age * 10) * fade
        elif g.recovery:
            fall = g.recovery
            fade = 1 - ease(fall.age, 0.0, fall.slide + 1.22)
            side *= 1 - fade
            distance += 2.0 * fade
            y -= 0.34 * fade
            if fall.start is not None:
                origin = ranger.point(
                    fall.start[ranger.names.index("chest")], np.array([0.0, 1.15, 0.0])
                )
                lock = 1.0 - ease(fall.age, 0.0, fall.slide + 0.16)
                fx += lock * (origin[0] - fx)
                fz += lock * (origin[2] - fz)
        # Limit the orbit below the shoulder independently from the sight
        # line. At ground level the camera can still tilt all the way up.
        elev = clamp(elev, -LOOK_LIMIT, LOOK_LIMIT)
        orbit_pitch = elev
        if elev > 0 and not g.captured:
            room = max(0.0, y - nav.surface(fx, fz) - 0.37)
            if room < distance:
                orbit_pitch = min(elev, math.asin(room / distance))
        back = cos(orbit_pitch) * distance
        vx = -sin(yaw) * back + side * cos(yaw)
        vz = cos(yaw) * back + side * sin(yaw)
        scale = 1.0
        for k in range(1, 17):
            a = k / 16
            px, pz = fx + vx * a, fz + vz * a
            if abs(px) < 30.3 and -73.4 < pz < -36.3:
                scale = max(0.14, (k - 0.8) / 16)
                break
        px, pz = fx + vx * scale, fz + vz * scale
        miny = max(0.384, land.ground(px, pz) + 0.37)
        for k in range(1, 5):
            a = k * 0.2
            ground = land.ground(fx + vx * scale * a, fz + vz * scale * a)
            miny = max(miny, y + (ground + 0.19 - y) / a)
        cy = y - sin(orbit_pitch) * distance * scale
        if cy < miny:
            cy = miny
            if g.captured or g.overturn or g.recovery:
                elev = math.atan2(y - cy, back * scale)
        pos = np.array([px, cy, pz])
        if g.swimming and g.dive_depth > 0.0:
            pos = swim_camera(g, yaw, elev, distance, side, pos)
        if g.pinned:
            angle = g.pin_yaw + 0.92
            pos = np.array(
                (g.x + 3.15 * sin(angle), g.floor + 2.53, g.z + 3.15 * cos(angle))
            )
            yaw = -angle
            elev = -0.56
        if g.evacuating:
            angle = 0.32 + g.evac * 0.97
            pos = np.array(
                (-35 + 12 * sin(angle), 5.4 + g.evac * 5.0, -31.8 + 12 * cos(angle))
            )
            yaw = -angle
            elev = math.atan2(5.2 + g.evac * 10.0 - pos[1], 12.0)
        elif not g.submerged:
            pos = expansion.camera(g, pos)
    if g.hide is not None and not g.captured:
        box=nav.province.TAGS[g.hide]
        pos=np.array([g.x,g.floor+(.97 if box.hi-box.lo>1.8 else .56),g.z])
        yaw,elev,roll=g.pan,g.elev,0.
    if g.watching is not None and not g.captured:
        b=nav.province.BUILDINGS[g.watching]
        pos=np.array([b.x,b.y+3.1,b.z+b.d+.48])
        yaw,elev,roll=pi+.61*sin(g.t*.61),-.32,0.
    if getattr(g,"exp",None):
        pos,yaw,elev,roll=g.exp.view(pos,yaw,elev,roll)
    if first_view(g):
        height = -g.dive_depth if g.submerged else .39 if g.swimming else g.floor+1.57-.4*g.crouch
        pos = np.array((g.x,height+.025*sin(g.pace)*g.walk,g.z))
    V = (Y(-yaw) @ X(elev) @ Z(roll)).T
    f = g.zoom - (0.059 * g.cine_scale if g.captured else 0.0)
    if not g.ride and not g.captured:f-=.025*g.walk*g.run*(1.-g.aim_blend)
    if g.ride:
        f -= 0.055 * ease(abs(g.ride.speed), 3.0, 19.0)
    f += g.aim_blend * (
        0.0 if g.clutched else (1.12 if g.ride else 2.16) if g.weapon == 4 else 0.27
    )
    if "Scope" in g.fitted and g.weapon in (1,2,3):f+=g.aim_blend*.75
    if g.variants.get(g.weapon)==10:f+=g.aim_blend*1.41
    proj = np.zeros((4, 4))
    proj[0, 0] = 2 * f
    proj[1, 1] = 2 * asp * f
    proj[2, 2] = -1.0002
    proj[2, 3] = -0.06
    proj[3, 2] = -1
    return proj @ V @ T(*-pos), pos, f, V


def mouse_aim(g, mouse=(0.5, 0.5)):
    # March the centre ray to ground, water or the current deck, capped at throwing range.
    vp, cam, f, view = camera(g)
    ray = view[:3, :3].T @ np.array(
        [(mouse[0] - 0.5) / f, (0.5 - mouse[1]) / (asp * f), -1.0]
    )
    reach = max(0.05, math.hypot(ray[0], ray[2]))
    for k in range(50):
        dist = (g.orbit * cos(g.elev) + 2.2 + 10.4 * k / 49.0) / reach
        x, z = nav.bounds(cam[0] + ray[0] * dist, cam[2] + ray[2] * dist)
        if cam[1] + ray[1] * dist <= nav.landing(x, z, g.floor, g.gone) + 0.10:
            break
    return x, z


def trigger(g):
    """Buffer a quick click while the driver brings the muzzle up to the target."""
    if g.ride and (not g.driving_ready or g.drive_flare):
        g.pending_shot = False
        return False
    if g.ride and (g.draw_blend < 0.86 or g.swap_age < 0.43):
        return False
    _, eye, _, view = camera(g)
    fired = g.fire(eye, -view[2, :3])
    if fired or not g.ride or g.load_frac >= 0:
        g.pending_shot = False
    return fired


def animate(g, dt, present=True):
    if not hasattr(g, "rig"):
        g.rig = Rig(g.dx, g.dz, g.yaw)
    # A shot uses actual muzzle and skull positions between ticks. A grab
    # needs its incoming pose, and a driver aiming has a stateful torso spring.
    needs_pose = (
        present or g.preview or g.firing or g.pending_shot
        or g.muzzle_event is not None or g.captured or g.pinned
        or g.state == "snap" or g.hp < 40 or not hasattr(g, "M")
        or (g.ride and (g.show_driver_weapon or g.drive_flare))
    )
    matrices, touches = g.rig.update(
        dt,
        g.t,
        g.dx,
        g.dz,
        g.yaw,
        g.head,
        g.speed,
        g.roar,
        g.bite,
        g.stagger,
        g.sniff,
        g.listen,
        g.ram,
        g.focus,
        g=g,
        matrices=needs_pose,
    )
    if matrices is not None:
        g.M = matrices
    player_pose = (
        needs_pose or getattr(g, "step_pending", None) or g.recovery
        # Ejection blends from the previous tick's exact seated pose.
        or (g.overturn and g.overturn.strong)
        or (g.clutched and g.raider.pull >= 1.0)
        or (g.active and getattr(g, "originTime", -1) != g.release)
        or 0 <= g.smoke_age < .68 or g.knife_age < .61
        or g.t - g.lastthrow < CAST + .31
    )
    if not g.preview and not player_pose:
        ranger.armory.carry(g, dt)
        ranger.track(g, dt)
    if not g.preview and player_pose:
        ranger.animate_survivor(g, dt)
        if g.ride or g.recovery:
            index = ranger.names.index("flare")
            if g.active:
                lit = g.pose[index].copy()
            if g.ride:
                seatDriver(g)
                if g.show_driver_weapon:
                    _, eye, _, view = camera(g)
                    g.driver_aim(eye, -view[2, :3])
                    gunnerDriver(g)
                elif g.clutched:
                    clutchDriver(g)
            else:
                roadsideDriver(g)
            if g.active:
                g.pose[index] = lit
        if g.muzzle_event is not None:
            when, end, k, hit = g.muzzle_event
            g.traces.append(
                (
                    when,
                    g.muzzle.copy(),
                    end,
                    k,
                    hit,
                    g.ejector.copy(),
                    math.atan2(end[0] - g.muzzle[0], g.muzzle[2] - end[2])
                    if g.ride
                    else g.pan,
                    np.array(
                        [
                            sin(g.ride.yaw) * g.ride.speed,
                            0.0,
                            -cos(g.ride.yaw) * g.ride.speed,
                        ]
                    )
                    if g.ride
                    else np.zeros(3),
                )
            )
            g.muzzle_event = None
        if g.traces and g.t - g.traces[-1][0] < 0.047 and not g.active:
            g.light = g.muzzle.copy()
    if not g.preview and not g.result:
        for x, z, force in touches:
            g.foot(x, z, force)
            g.rex_imprints = (getattr(g, "rex_imprints", []) + [(x,z,g.yaw,g.t)])[-8:]


def render(g, screen_mode="playing", aim=None, ui=None, read=False, region=None):
    t = g.t
    VP, C, f, V = camera(g)
    M = g.M
    fl = np.array([-3.3, 1.1, -2.0]) if g.preview else g.light
    landing = np.array([g.flare[0], g.flare_y + 0.094, g.flare[1]]) if g.active else fl
    ctx.enable_only(gl.DEPTH_TEST)
    immersed = (g.submerged or getattr(g.ride, "diving", False)) and C[1] < 0
    material_state(g,C)
    for actor in (human, _crit, dino):
        assign(actor, immersed=float(immersed))
    shpass(M)
    if not g.preview:
        heroShadow(g)
    hero = (g.x, g.floor, g.z) if not g.preview else (900.0, 0.0, 0.0)
    # Negative focus heights disable camera cutaways in reflection passes.
    # While swimming, cut foliage around the visible head above the water.
    focus = (
        (g.x, max(0.19, g.floor + 0.90 - 0.23 * g.crouch), g.z)
        if not g.preview
        else (0.0, -1.0, 0.0)
    )
    if g.captured:
        weight = 1.0 - ease(g.grounded_age, 0.29, 1.14)
        focus = np.asarray(focus) * (1.0 - weight) + g.grab_point * weight
        hero = (g.x, max(g.floor, focus[1] - 1.03), g.z)
    arr = np.zeros((10, 4), "f4")
    if g.impact:
        arr[: min(10, len(g.impact))] = g.impact[-10:]

    def layer(vp, cam, mirror):
        target = mir if mirror else main
        target.use()
        target.clear(0, 0, 0, 0)
        ctx.enable_only(0)
        noise.use(2)
        assign(
            sky, iv=V @ np.diag([1, -1, 1, 1]) if mirror else V, noiseTex=2, t=t, f=f,storm=g.storm
        )
        skyQuad.render(vertices=3)
        if (
            mirror
            and 0.32 < island.reach(cam[0], cam[2]) < 0.73
            and math.hypot(cam[0] - 37, cam[2] - 89) > 37
            and abs(math.hypot(cam[0] / 217, cam[2] / 189) - 1) > 0.22
        ):
            return
        ctx.enable_only(gl.DEPTH_TEST)
        for obj in (dino, fixtures, boards):
            assign(obj, focusCam=cam, focusHero=(0.0, -1.0, 0.0) if mirror else focus)
        if g.captured and not mirror:
            # Preserve the predator's lips and teeth at the contact point.
            assign(dino, focusHero=(0.0, -1.0, 0.0))
        if immersed:
            draw_bed(g, vp, cam)
        elif not mirror:
            rtex.use(1)
            earthTex.use(4)
            assign(
                env,
                refl=1,
                soil=4,shower=g.storm,
                bathymetry=3, depthGrid=bind_depth(cam),
                noiseTex=2,
                t=t,
                iv=V,
                vp=vp.T,
                cam=cam,
                f=f,
                feet1=M[51, :3, 3],
                feet2=M[62, :3, 3],
                pelvis=M[7, :3, 3],
                hero=hero,
                flare=fl,
                hit=arr,
            )
            quad.render(vertices=3)
        drawGround(vp, cam, t, fl, hero, M[7, :3, 3], mirror, g)
        if (
            not g.preview and g.hide is None and not getattr(g,"mask_body",False)
            and not (g.ride and (getattr(g.ride,"sealed",False) or getattr(g.ride,"cab_view",False)))
            and not g.evacuating
            and not (not g.ride and g.weapon == 4 and g.aim_blend > 0.84)
        ):
            if not first_view(g):drawHero(vp, cam)
            if g.show_driver_weapon or g.clutched or (not g.ride and not g.recovery):
                drawGun(g, vp, cam, t, fl, mirror)
        assign(dino, **wallguard.uniforms(g, "rex", g.dx, g.beastfloor, g.dz, g.yaw))
        drawAnimal(vp, cam, t, fl)
        central = abs(cam[0]) + abs(cam[2]) < (123 if mirror else 193)
        if central:
            equipment(vp, cam, t, fl, g.level, g.car, mirror)
        if central and not g.preview and (not g.broken or t - g.crash < 1.91):
            smash(15.14 + t - g.crash if g.broken else 0.0, vp, fl)
        if central:
            worksDraw(vp, cam, t, fl, focus, mirror, g)
            foliage(vp, cam, t, fl)
            jungleDraw(vp, cam, t, fl, focus, mirror, M, g)
        if abs(cam[0]) + abs(cam[2] + 48.0) < 218:
            rimDraw(vp, cam, t, fl, focus, mirror)
        drawOutposts(g, vp, cam, t, fl, focus, mirror)
        drawDistricts(g, vp, cam, t, fl, focus, mirror)
        drawProvince(g,vp,cam,t,fl,focus,mirror)
        drawSalvage(g,vp,cam,t,fl,mirror)
        drawGroves(g, vp, cam, t, fl, focus, mirror, M)
        drawFauna(g, vp, cam, t, fl, mirror)
        drawMotors(g, vp, cam, t, fl, focus, mirror)
        if getattr(g,"exp",None) and g.exp.live: drawForward(g,vp,cam,fl,mirror)

    # Inland, the jungle occludes distant reflections. Leave only the reflected sky in the buffer.
    if not immersed:
        layer(VP @ np.diag([1, -1, 1, 1]), C * np.array([1, -1, 1]), True)
    layer(VP, C, False)
    if immersed:
        water_particles(g, VP, C)
    else:
        worksDust(VP, C, t, fl, g)
        weatherfx(g, VP, C, f)
        atmosphere(g, VP, C, f)
        salvageDust(g,VP,C,f)
        drawTracks(g, VP, C, f)
        drawEffects(g, VP, C, f)
        if not g.preview:
            if g.lit_flare and not g.evacuating:
                flarefx(g, fl, VP, C, f, landing)

    ctx.enable_only(0)
    if ui:
        ui.draw(g, screen_mode, VP, aim)
    else:
        noise.use(7)
    if read:
        out.use()
    else:
        ctx.screen.use()
        ctx.screen.clear()
        if region:
            ctx.viewport = region
    mtex.use(0)
    main.depth_attachment.use(8)
    noise.use(2)
    dmap.use(5)
    ssmap.use(9)
    mid = bell(t - g.lastroll, 0.32, 0.17)
    kick = (
        0.44 * exp(-abs(t - g.last_breach - 0.08) * 8.0)
        + 0.35 * bell(t - g.fall_hit, 0.045, 0.14)
        + 0.59 * mid
        + 0.65 * exp(-abs(t - g.crash - 0.13) * 6.0)
        + 0.63 * exp(-abs(t - g.lasthit - 0.13) * 6.0)
    )
    red = max(
        0.16 * exp(-abs(t - g.crash - 0.14) * 5.0),
        0.51 * exp(-abs(t - g.lasthit - 0.16) * 3.7),
    )
    if g.captured:
        kick += 0.13 * bell(g.grab_age, 1.21, 0.12) + 0.25 * bell(
            g.grab_age, 1.96, 0.15
        )
        red *= 0.75
    if g.hp < 35.0:
        red += 0.111 * (1.0 + 0.51 * sin(t * 5.56))
    prev_t,pan,pitch=getattr(g,"last_view",(t,g.pan,g.elev))
    sweep=(sin(g.pan-pan),g.elev-pitch) if 0 < t-prev_t < .16 else (0.,0.)
    g.last_view=(t,g.pan,g.elev)
    speed=abs(g.ride.speed)/21 if g.ride else g.run*.42
    shoot=bool(g.traces and t-g.traces[-1][0]<.064 and not g.preview)
    lamp=g.muzzle if shoot else fl
    assign(
        post,
        immersed=float(immersed), airLeft=1.0 if g.explore else g.oxygen,
        cinema=(quality, float(motion_blur)*min(1.,speed+abs(sweep[0])*7+abs(sweep[1])*7), g.aim_blend*float(lens_focus),float(not g.preview)),
        driftFX=sweep,
        pointLamp=(float(lamp[0]),float(lamp[1]),float(lamp[2]),2. if shoot else float(g.active)),
        rexDepth=5, playerDepth=9,
        color=0,
        depthTex=8,
        iv=V,
        cam=C,
        f=f,
        noiseTex=2,
        tm=t,
        kick=kick,
        red=red,
        overlay=7,
        show=float(bool(ui)),
        venom=max(0.0, 1.0 - ease(g.t - g.poison_at, 0.85, 4.75)),
        rainPower=g.storm * (0.27 if sheltered(g) else 1.0),
        **fieldLight(g,C),
        flash=g.flash * (0.18 if sheltered(g) else 1.0),
        shade=0.0 if screen_mode == "playing" else (1.0 if g.preview else 0.86),
    )
    pquad.render(vertices=3)
    if read:
        return Image.frombytes(
            "RGB", (W, H), out.read(components=3, alignment=1)
        ).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
