"""Drive Crossfire from requestAnimationFrame. The Game, Encounter, UI, and
renderer are single persistent instances, just as on the desktop."""

import json
import os
from types import SimpleNamespace

import js
import mission
import primal
import pygame as pg

os.environ["APEX_SAVE"] = "/tmp/territory-save.json"
data = js.crossStorage.load()
if data:
    mission.savepath().write_text(data)
_original_save = mission.Island.save


def save(self):
    _original_save(self)
    if self.save_ok:
        self.save_ok = bool(js.crossStorage.write(mission.savepath().read_text()))


mission.Island.save = save

size = (int(os.environ["PRIMAL_RES"]), int(os.environ["PRIMAL_RES"]) * 9 // 16)
primal.open_window = lambda test: SimpleNamespace(
    size=size, focused=True, set_fullscreen=lambda **kw: None, set_windowed=lambda: None
)
import arch
import genesis

game = primal.Game()
genesis.install(game)
if not js.matchMedia("(prefers-reduced-motion: reduce)").matches:
    game.ui.opening = 3.2
game.ui.first_run = js.crossStorage.needsGuide()


def finish_guide():
    game.ui.guide_until = 0.0
    if game.ui.first_run:
        game.ui.first_run = False
        js.crossStorage.finishGuide()


def command(data):
    cmd = json.loads(data)
    if cmd[0] == "vehicle" and game.g.submerged:
        return "Surface first   /   Hold X or Space"
    return genesis.command(game, cmd)


def panel():
    return genesis.status(game)


def handle(kind, code="", x=0, y=0, dx=0, dy=0):
    if kind in ("kd", "md"):
        game.ui.opening = 0.0
    if kind == "kd" and code == "F1" and game.mode == "playing":
        if game.g.ride or getattr(game.g, "mask_body", False):
            return
        # F1 may arrive after Enter but before the new run's first frame.
        if not getattr(game.g, "guide_started", False):
            game.g.guide_started = True
            game.ui.guide_until = 0.0
        if game.ui.guide_until > game.g.t or game.ui.first_run:
            finish_guide()
        else:
            game.ui.guide_until = game.g.t + 18.0
        return
    if (
        kind == "md"
        and code == 1
        and game.mode == "playing"
        and getattr(game.g, "mask_body", False)
    ):
        game.g.exp.interact()
        return
    if kind == "kd" or kind == "ku":
        if kind == "kd" and genesis.handle(game, code):
            return
        if code not in pg.keymap:
            return
        if code == "Escape" and game.mode == "menu":
            return
        game.event(
            pg.event.Event(
                pg.KEYDOWN if kind == "kd" else pg.KEYUP, key=pg.keymap[code]
            )
        )
    elif kind == "focus" or kind == "blur":
        game.event(
            pg.event.Event(
                pg.WINDOWFOCUSGAINED if kind == "focus" else pg.WINDOWFOCUSLOST
            )
        )
    elif kind == "unlock":
        if game.mode == "playing" and not game.g.result:
            game.switch("pause")
    elif kind == "full":
        game.full = game.ui.fullscreen = bool(code)
    elif kind == "wheel":
        game.event(pg.event.Event(pg.MOUSEWHEEL, y=code))
    else:
        pg.mouse.pos = (x * size[0], y * size[1])
        game.event(
            pg.event.Event(
                {
                    "md": pg.MOUSEBUTTONDOWN,
                    "mu": pg.MOUSEBUTTONUP,
                    "move": pg.MOUSEMOTION,
                }[kind],
                button=code,
                pos=pg.mouse.pos,
                rel=(dx, dy),
            )
        )


def dispatch(events):
    if events:
        for e in json.loads(events):
            handle(*e)
    return game.mode


def frame(dt, events):
    dispatch(events)
    if game.focused:
        game.update(max(0.002, min(0.073, dt)))
    g = game.g
    ui = game.ui
    if game.mode == "menu" and ui.opening and game.focused:
        # Ease the lens out from a close-up without altering the encounter.
        ui.opening = max(0.0, ui.opening - min(dt, 0.073))
        u = ui.opening / 3.2
        weight = u * u * (3.0 - 2.0 * u)
        g.zoom += 1.45 * weight
        g.pan += 0.165 * weight
        # The first head bob rises above the normal title framing.
        lift = min(1.0, max(0.0, ui.opening - 2.2))
        g.elev += 0.021 * weight + 0.071 * lift * lift * (3.0 - 2.0 * lift)
    elif game.mode == "playing":
        ui.opening = 0.0
        if not getattr(g, "guide_started", False):
            g.guide_started = True
            ui.guide_until = 0.0
        if (
            ui.first_run
            and not ui.guide_until
            and not (g.ride or getattr(g, "mask_body", False))
        ):
            ui.guide_until = g.t + 18.0
        if ui.guide_until and g.t >= ui.guide_until:
            finish_guide()
    js.crossAudio.room(
        g.place_near is not None or arch.indoors(g.x, g.floor + 1.5, g.z)
    )
    game.draw()
    return game.mode


def graphics(level, width, blur, focus):
    game.r.profile(level, width, blur, focus)
