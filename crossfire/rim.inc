"""Terraced quarry walls, the forest above the rim and the north spillways."""


def _rimLoad():
    draws = []
    shared = shader("rim_air")
    with np.load(ROOT / "rim.npz") as data:
        for name, fmt, params in (
            ("face", "3f 3f 4f", ("v", "inward", "bed")),
            ("forest", "3f 4f", ("v", "leaf")),
            ("river", "3f 4f 2f", ("v", "flow", "shape")),
            ("steam", "3f 3f/i", ("v", "particle")),
        ):
            base = "rim_" + name
            p = ctx.program(
                vertex_shader=shader(base + "_v"),
                fragment_shader=shader(base + "_f").replace("#include air", shared),
            )
            vb = ctx.buffer(data[name].tobytes())
            ib = None if name == "steam" else ctx.buffer(data[name + "Idx"].tobytes())
            va = ctx.vertex_array(p, [(vb, fmt, *params)], ib)
            draws.append((p, va))
            assign(p, rockTex=4, noiseTex=2)
        return draws, len(data["steam"]), tex2(Image.open(ROOT / "rim.png"))


_rimPieces, _rimParticles, _rimRock = _rimLoad()


def rimDraw(vp, cam, t, fl, focus, mirror):
    noise.use(2)
    _rimRock.use(4)
    for p, va in _rimPieces[:2]:
        assign(p, vp=vp.T, cam=cam, tm=t, flare=fl)
        va.render()
    # Blend translucent falling sheets and impact spray over the cliffs,
    # while leaving the depth buffer available for characters in front.
    target = mir if mirror else main
    target.depth_mask = False
    ctx.enable(gl.BLEND)
    ctx.blend_func = gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA
    p, va = _rimPieces[2]
    assign(p, vp=vp.T, cam=cam, tm=t)
    va.render()
    p, va = _rimPieces[3]
    assign(p, vp=vp.T, cam=cam, tm=t)
    va.render(gl.TRIANGLE_STRIP, vertices=4, instances=_rimParticles)
    ctx.disable(gl.BLEND)
    target.depth_mask = True
