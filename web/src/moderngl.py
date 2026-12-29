"""Crossfire's ModernGL calls routed to the same shaders in WebGL 2 via gl.js."""

import json
from pathlib import Path
from js import document, PrimalGL
import numpy as np

DEPTH_TEST, BLEND = 1, 2
TRIANGLES, TRIANGLE_STRIP = 4, 5
NEAREST, LINEAR, LINEAR_MIPMAP_LINEAR = 9728, 9729, 9987
ONE, SRC_ALPHA, ONE_MINUS_SRC_ALPHA = 1, 770, 771


class Uniform:
    __slots__ = ("slot", "send", "array")

    def __init__(self, ctx, slot):
        self.slot, self.send, self.array = slot, ctx.api.uniform, ctx.api.uniformArray

    def write(self, buf):
        self.array(self.slot, buf)

    def set(self, value):
        if isinstance(value, np.ndarray):
            if value.ndim > 1:
                self.array(self.slot, np.ascontiguousarray(value, dtype="f4"))
            else:
                self.send(self.slot, *value.tolist())
        elif isinstance(value, (tuple, list)):
            self.send(self.slot, *map(float, value))
        else:
            self.send(self.slot, float(value))

    value = property(fset=set)


class Program(dict):
    def __init__(self, ctx, vertex_shader, fragment_shader):
        rec = json.loads(ctx.api.program(vertex_shader, fragment_shader))
        self.id = rec["id"]
        super().__init__((name, Uniform(ctx, slot)) for name, slot in rec["uniforms"])

    def assign(self, params):
        for name, value in params.items():
            if (u := self.get(name)) is not None:
                u.set(value)


class Buffer:
    def __init__(self, ctx, data=None, reserve=0, dynamic=False):
        self.api = ctx.api
        if isinstance(data, np.ndarray) and not data.flags.c_contiguous:
            data = np.ascontiguousarray(data)
        self.data = data
        self.size = int(reserve if data is None else memoryview(data).nbytes)
        self.dynamic = bool(dynamic or data is None)
        self.id = None

    def upload(self, index=False):
        if self.id is None:
            self.id = self.api.buffer(self.data, self.size, self.dynamic, index)
            self.data = None
        return self.id

    def write(self, data, offset=0):
        self.api.writeBuffer(self.upload(), data, offset)


class VertexArray:
    def __init__(self, ctx, program, content, index_buffer=None):
        streams = []
        self.draw = ctx.api.draw
        self.count = 0
        for buf, fmt, *names in content:
            fields, _, rate = fmt.partition("/")
            offset = 0
            attrs = []
            names = iter(names)
            for field in fields.split():
                n = int(field[:-1])
                if field.endswith("x"):
                    offset += n
                elif field.endswith("f"):
                    attrs.append((next(names), n, offset))
                    offset += n * 4
                else:
                    raise ValueError("Unsupported WebGL vertex format " + field)
            streams.append((buf.upload(), offset, rate == "i", attrs))
            if rate != "i":
                self.count = buf.size // offset
        index = -1
        if index_buffer is not None:
            self.count = index_buffer.size // 4
            index = index_buffer.upload(index=True)
        self.id = ctx.api.vertexArray(program.id, json.dumps(streams), index)

    def render(self, mode=TRIANGLES, vertices=-1, instances=1):
        self.draw(
            self.id,
            mode,
            self.count if vertices == -1 else int(vertices),
            int(instances),
        )


class Texture:
    def __init__(self, ctx, size, components, data=None, dtype="f1"):
        self.size = tuple(map(int, size))
        w, h = self.size[:2]
        layers = self.size[2] if len(size) == 3 else 0
        self.api = ctx.api
        self.id = self.api.texture(w, h, layers, components, data, dtype)

    def build_mipmaps(self):
        self.api.parameter(self.id, "mip")

    def use(self, location=0):
        self.api.bindTexture(self.id, location)

    def write(self, data):
        self.api.writeTexture(self.id, data)

    filter = property(fset=lambda t, v: t.api.parameter(t.id, "filter", *v))
    repeat_x = property(fset=lambda t, v: t.api.parameter(t.id, "x", bool(v)))
    repeat_y = property(fset=lambda t, v: t.api.parameter(t.id, "y", bool(v)))
    compare_func = property(fset=lambda t, v: t.api.parameter(t.id, "compare", bool(v)))
    anisotropy = property(
        fset=lambda t, v: t.api.parameter(t.id, "anisotropy", float(v))
    )


class Framebuffer:
    def __init__(self, ctx, color_attachments=(), depth_attachment=None):
        self.ctx = ctx
        self.depth_attachment = depth_attachment
        self._depth_mask = True
        if color_attachments or depth_attachment:
            self.id = ctx.api.framebuffer(
                color_attachments[0].id if color_attachments else -1,
                depth_attachment.id if depth_attachment else -1,
            )
            self.size = (depth_attachment or color_attachments[0]).size
        else:
            self.id = 0
            self.size = (ctx.canvas.width, ctx.canvas.height)

    def use(self):
        self.ctx.fbo = self
        self.ctx.api.bindFramebuffer(self.id, *self.size, self._depth_mask)

    def clear(self, r=0, g=0, b=0, a=0):
        self.ctx.api.clear(r, g, b, a)

    @property
    def depth_mask(self):
        return self._depth_mask

    @depth_mask.setter
    def depth_mask(self, value):
        self._depth_mask = bool(value)
        if self.ctx.fbo is self:
            self.ctx.api.depthMask(self._depth_mask)


class Context:
    def __init__(self):
        self.canvas = document.getElementById("game")
        self.api = PrimalGL.start(self.canvas)
        binary=Path(__file__).with_name("speed.wasm")
        self.fast=binary.exists() and self.api.initKernels(binary.read_bytes())
        self.screen = self.fbo = Framebuffer(self)
        self.flags = 0

    @property
    def error(self):
        code = self.api.error()
        return "GL_NO_ERROR" if not code else hex(code)

    def enable_only(self, flags):
        if flags != self.flags:
            self.api.enable(flags)
            self.flags = flags

    def enable(self, flags):
        self.enable_only(self.flags | flags)

    def disable(self, flags):
        self.enable_only(self.flags & ~flags)

    viewport = property(fset=lambda c, v: c.api.viewport(*v))
    blend_func = property(fset=lambda c, v: c.api.blend(*v))

    def program(self, vertex_shader, fragment_shader):
        return Program(self, vertex_shader, fragment_shader)

    def buffer(self, *args, **kw):
        return Buffer(self, *args, **kw)

    def vertex_array(self, *args, **kw):
        return VertexArray(self, *args, **kw)

    def texture(self, *args, **kw):
        return Texture(self, *args, **kw)

    texture_array = texture

    def depth_texture(self, size):
        return Texture(self, size, 1, dtype="depth")

    def depth_renderbuffer(self, size):
        return Texture(self, size, 1, dtype="renderbuffer")

    def framebuffer(self, *args, **kw):
        return Framebuffer(self, *args, **kw)


def create_context(require=330):
    return Context()


create_standalone_context = create_context
