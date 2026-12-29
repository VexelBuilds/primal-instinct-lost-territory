"""Sweep the close-up meshes against actual wall shaders. Run from crossfire with PYTHONPATH=."""

import sys
from math import pi
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import wallguard as walls


def shader_check():
    import geometry as gm
    import moderngl as gl
    import species
    from ecosystem import Animal
    from rig import Rig

    ctx = gl.create_standalone_context(require=330)
    frame = ctx.simple_framebuffer((4, 4))
    frame.use()
    guard = (gm.ROOT / "guard.glsl").read_text()
    g = SimpleNamespace(t=0.0, gone=frozenset())
    angles = (
        np.linspace(0.0, 2 * pi, 128)
        if "--full" in sys.argv
        else (0.0, 0.27, -0.28, pi, pi - 0.35, pi + 0.28)
    )
    with np.load(
        Path(__file__).resolve().parents[1] / "web/baked/detail.npz", allow_pickle=False
    ) as src:
        high = dict(src)
    for name in ("rex", "hero"):
        v = high[name + "v"]
        weights = v[:, 16:20] if name == "rex" else v[:, 14:18]
        assert np.max(np.abs(weights.sum(1) - 1.0)) < 1.0e-3
        assert high[name + "i"].max() < len(v)
    tested = 0
    for name in walls.SIZES:
        rex = name == "rex"
        shader = "animal.glsl" if rex else "fauna_v.glsl"
        code = (gm.ROOT / shader).read_text().replace("#include guard", guard)
        program = ctx.program(vertex_shader=code, varyings=["P"])
        v = gm.verts if rex else species.mesh[name][0]
        v = high.get(name + "v", v)
        if rex:
            program["conditions"].value = (1.0, 2.9, 1.0, 0.7)
        else:
            program["climate"].value = (2.9, 1.0, 3.0)
            program["vitality"].value = (1.0, 1.0, 10.0)
            program["size"].value = float(species.mesh[name][2][0, 1])
        inputs = (
            ("3f 36x 4f 4f", "v", "bone", "weight")
            if rex
            else ("3f 24x 4f", "point0", "key")
        )
        vao = ctx.vertex_array(program, [(ctx.buffer(v.tobytes()), *inputs)])
        output = ctx.buffer(reserve=len(v) * 12)
        program["vp"].write(np.eye(4, dtype="f").tobytes())
        # Push the front and rear chains towards the visitor centre wall.
        # Keep the body outside while the spine turns into the panel.
        x, y = 39.0, 3.72
        z = 14.015 - walls.SIZES[name][0] - 0.02
        for angle in angles:
            if rex:
                rig = Rig(x, z, angle)
                m, _ = rig.update(0.02, 1.0, x, z, angle, angle, 0, -1.0, 0.5, 0, 0)
                program["bones"].write(
                    (m[gm.joints] @ gm.bind).transpose(0, 2, 1).astype("f").tobytes()
                )
            else:
                a = Animal(name, x, z, 2, angle)
                a.x, a.y, a.z = x, y, z
                program["joints"].write(species.pose(a, 1.0).tobytes())
            for k, value in walls.uniforms(g, name, x, y, z, angle).items():
                if isinstance(value, np.ndarray):
                    program[k].write(value.tobytes())
                else:
                    program[k].value = value
            vao.transform(output, mode=gl.POINTS, vertices=len(v))
            p = np.frombuffer(output.read(), dtype="f").reshape(-1, 3)
            assert ctx.error == "GL_NO_ERROR" and np.isfinite(p).all()
            assert abs(p[:, 0].mean() - x) < 3
            crossing = (
                (p[:, 0] > 36.49)
                & (p[:, 0] < 41.63)
                & (p[:, 1] > 0)
                & (p[:, 1] < 7.72)
                & (p[:, 2] > 14.016)
            )
            assert not crossing.any(), (name, angle, p[crossing].shape, p[crossing][:4])
            tested += len(p)
    print(
        tested,
        "skinned GPU vertices cleared wall panels in",
        len(angles) * len(walls.SIZES),
        "head and tail poses",
    )


if __name__ == "__main__":
    shader_check()
