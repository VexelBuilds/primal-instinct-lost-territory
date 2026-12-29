"""Crossfire's small pygame.draw subset, batched for one Canvas call per frame."""

from functools import lru_cache
import json
from pathlib import Path
import zlib

from js import crossfireHUD
from pyodide.ffi import to_js


@lru_cache(1)
def init():
    header, data = zlib.decompress(
        Path(__file__).with_name("hudmap.z").read_bytes()
    ).split(b"\n", 1)
    crossfireHUD.init(header.decode(), to_js(memoryview(data)))


@lru_cache(512)
def width(text, size, style):
    return crossfireHUD.width(text, size, style)


class Surface:
    def __init__(self, target="hud"):
        self.target = target
        self.ops = []

    def text(self, text, x, y, size, color, style, align, shadow):
        self.ops.append(("t", color, text, x, y, size, style, align, shadow))

    def map(self, region, x, y, radar):
        self.ops.append(("m", None, *region, x, y, radar))

    def flush(self):
        crossfireHUD.draw(
            self.target, json.dumps(self.ops, default=float, separators=(",", ":"))
        )
        self.ops.clear()


class draw:
    @staticmethod
    def polygon(dst, color, points, w=0):
        dst.ops.append(("p", color, points, w, True))

    @staticmethod
    def lines(dst, color, closed, points, w=1):
        dst.ops.append(("p", color, points, w, closed))

    @staticmethod
    def rect(dst, color, bounds, w=0, border_radius=0):
        dst.ops.append(("r", color, *bounds, w, border_radius))

    @staticmethod
    def line(dst, color, start, end, w=1):
        dst.ops.append(("l", color, *start, *end, w))

    @staticmethod
    def circle(dst, color, center, radius, w=0):
        dst.ops.append(("c", color, *center, radius, w))
