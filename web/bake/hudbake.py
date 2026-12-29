"""Use original layout code to bake static HUD art and the island relief.

Run with the desktop environment. All destructible objects, moving markers,
gameplay text, health bars, menus and prompts remain live in the browser.
"""

import json
from pathlib import Path
import sys
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent / "crossfire"))

import pygame as pg
import hud
import structures


def bake():
    pg.font.init()
    ui = hud.Interface.__new__(hud.Interface)
    # The native UI draws these last. Browser HUD redraws them whenever
    # the player demolishes an outpost structure or cargo.
    with (
        patch.object(structures, "PLATFORMS", []),
        patch.object(structures, "LOADS", []),
    ):
        ui.make_map()
    images = {"map": ui.atlas}
    # Keep the exact headline lettering on systems without DIN Condensed.
    for text, size, style, color in (
        ("PRIMAL", 154, "d", hud.FG),
        ("INSTINCT", 154, "d", hud.FG),
        ("OVERRUN", 135, "d", hud.FG),
        ("EXTRACTED", 135, "d", hud.FG),
        ("PAUSED", 135, "d", hud.FG),
        ("SURVIVED", 135, "d", hud.FG),
        ("FIELD KIT", 61, "d", hud.FG),
        ("Primal Instinct", 33, "n", hud.GOLD),
    ):
        width, height = hud.font(size, style).size(text)
        ui.frame = pg.Surface((width + 2, height + 2), pg.SRCALPHA)
        ui.txt(text, 0, height * 0.5, size, color, style)
        images[text] = ui.frame

    header = {key: surface.get_size() for key, surface in images.items()}
    data = (
        json.dumps(header).encode()
        + b"\n"
        + b"".join(pg.image.tobytes(surface, "RGBA") for surface in images.values())
    )
    output = ROOT / "src/hudmap.z"
    output.write_bytes(zlib.compress(data, 9))
    print(f"Wrote {output.name}, {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    bake()
