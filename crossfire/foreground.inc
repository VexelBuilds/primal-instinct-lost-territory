
human = ctx.program(vertex_shader=shader("survivor"), fragment_shader=shader("person"))
bodyv = ctx.buffer(ranger.mesh.tobytes())
bodyi = ctx.buffer(ranger.triangles.tobytes())
humanVAO = ctx.vertex_array(
    human,
    [(bodyv, "3f 3f 3f 1f 4f 4f 1f", "v", "vn", "dye", "kind", "bone", "weight", "ao")],
    bodyi,
)
bodyshadow = ctx.vertex_array(
    shadowp, [(bodyv, "3f 28x 4f 4f 4x", "v", "bone", "weight")], bodyi
)
ssmap = ctx.depth_texture((1536, 1536))
ssmap.repeat_x = ssmap.repeat_y = False
sbuf = ctx.framebuffer(depth_attachment=ssmap)


hero_sun = sun_basis(1.42, 2.55)
hero_uniform = np.zeros((72, 4, 4), dtype="f4")


def heroShadow(g):
    centre=g.floor+.95
    if g.captured:
        centre+=(g.grab_point[1]-centre)*(1.-ease(g.grounded_age,.25,1.14))
    sun = hero_sun @ T(-g.x, -centre, -g.z)
    assign(post,shadowPlayer=sun.T)
    sbuf.use()
    sbuf.clear()
    uniform = hero_uniform
    uniform[:24] = g.pose.transpose(0, 2, 1)
    assign(shadowp, vp=sun.T, bones=uniform)
    bodyshadow.render()
    ssmap.use(9)
    assign(
        human,
        shadowVP=sun.T,
        bones=uniform[:24],
        tm=g.t,
        sunlight=9,
        noiseTex=6,
        flare=g.light,
    )


def drawHero(VP, C):
    ctx.enable_only(gl.DEPTH_TEST)
    ssmap.use(9)
    noise.use(6)
    assign(human, vp=VP.T, eyePt=C)
    hero_vao.render()
