"""Primal Instinct • Flooded Quarry, Apple silicon desktop edition."""

import os, sys, math, time

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
import pygame as pg
from sim import Encounter, clamp
from sound import Audio
from mission import checkpoint
from hud import Interface


def open_window(test=False):
    pg.display.init()
    dw, dh = pg.display.get_desktop_sizes()[0]
    w = max(640, 16 * int(min(0.91 * dw, (dh - 130) * 16 / 9, 1664) / 16))
    if test:
        w = 960
    for k, v in [
        (pg.GL_CONTEXT_MAJOR_VERSION, 4),
        (pg.GL_CONTEXT_MINOR_VERSION, 1),
        (pg.GL_CONTEXT_PROFILE_MASK, pg.GL_CONTEXT_PROFILE_CORE),
        (pg.GL_DOUBLEBUFFER, 1),
        (pg.GL_DEPTH_SIZE, 24),
    ]:
        pg.display.gl_set_attribute(k, v)
    pg.display.set_caption("Primal Instinct  —  Crossfire")
    flags = pg.OPENGL | pg.DOUBLEBUF | pg.RESIZABLE
    pg.display.set_mode((w, w * 9 // 16), flags, vsync=0 if test else 1)
    # Retain SDL's display-owned desktop context over resize and full-screen changes.
    import warnings

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        window = pg.Window.from_display_module()
    window.minimum_size = (640, 360)
    return window


def viewport(w, h):
    if w / h > 16 / 9:
        width, height = int(h * 16 / 9), h
    else:
        width, height = w, int(w * 9 / 16)
    return (w - width) // 2, (h - height) // 2, width, height


class Game:
    def __init__(self, test=False):
        self.window = open_window(test)
        import renderer

        self.r = renderer
        self.sound = Audio()
        self.ui = Interface(renderer.ctx)
        self.full = False
        self.held = set()
        self.done = False
        self.pointer = None
        self.aimtime = 0.0
        self.aim = None
        self.hidden = False
        self.focused = True
        self.title()

    def inputs(self):
        def k(*codes):
            return int(any(c in self.held for c in codes))

        a = k(pg.K_d, pg.K_RIGHT) - k(pg.K_a, pg.K_LEFT)
        b = k(pg.K_s, pg.K_DOWN) - k(pg.K_w, pg.K_UP)
        self.g.dive_axis = k(pg.K_x, pg.K_SPACE) - k(pg.K_z) if self.g.swimming else 0
        if self.g.ride:
            self.g.lift_control=k(pg.K_x)-k(pg.K_z)
            self.g.handbrake = k(pg.K_SPACE)
            self.g.rear = k(pg.K_q)
            return a, -b, k(pg.K_LSHIFT, pg.K_RSHIFT), False
        c, s = math.cos(self.g.pan), math.sin(self.g.pan)
        return (
            a * c - b * s,
            a * s + b * c,
            k(pg.K_LSHIFT, pg.K_RSHIFT),
            k(pg.K_e),
        )

    def position(self, pos):
        x, y, w, h = viewport(*self.window.size)
        return ((pos[0] - x) / max(w, 1), (pos[1] - y) / max(h, 1))

    def menu_button(self, pos):
        x, y = self.position(pos)
        return 96 <= x * 1600 <= 422 and 587 <= y * 900 <= 654

    def switch(self, mode):
        self.mode = mode
        self.held.clear()
        if hasattr(self, "g"):
            self.g.aiming = self.g.firing = self.g.pending_shot = False
            self.g.dive_axis = 0
        self.pointer = None
        self.aim = None
        self.sound.pause(mode in ("pause", "inventory","pack","modes"))
        self.ui.hover = self.menu_button(pg.mouse.get_pos())
        pg.mouse.set_visible(mode != "playing")
        pg.event.set_grab(mode == "playing")
        pg.mouse.get_rel()

    def title(self):
        self.sound.clear_effects()
        self.switch("menu")
        self.g = g = Encounter(self.sound)
        g.preview = True
        self.ui.resume = checkpoint()
        # The pack crosses the near bank under the tyrannosaur.
        g.add_animal("raptor", 1.91, -3.8, -0.72)
        g.add_animal("raptor", 3.66, -5.8, -1.12)
        g.dx, g.dz, g.yaw, g.head = 3.55, -13.1, -0.56, -0.37
        g.pan, g.elev, g.zoom = -0.13, 0.12, 1.15
        g.t = 3.5
        self.r.animate(g, 0.0)
        if not self.sound.enabled:
            self.ui.err = "Sound unavailable on this output device"

    def start(self, mode=None, resume=False):
        if self.mode not in ("pause", "inventory") or mode:
            if mode is None:
                mode = "island" if self.mode == "menu" else self.g.scenario
            saved = (
                checkpoint()
                if resume
                or (self.mode == "lost" and mode == "campaign" and self.g.stage > 0)
                else None
            )
            self.sound.clear_effects()
            self.g = Encounter(self.sound)
            self.g.deploy(mode, saved)
            self.ui.resume = checkpoint()
            self.r.animate(self.g, 0.0)
        self.switch("playing")
        self.sound.play("ui", gain=0.58)

    def toggle_full(self):
        if self.full:
            self.window.set_windowed()
        else:
            self.window.set_fullscreen(desktop=True)
        self.full = not self.full
        self.ui.fullscreen = self.full

    def event(self, e):
        if self.ui.special_event(self,e,pg): return
        if e.type == pg.QUIT:
            self.done = True
        elif e.type == pg.WINDOWFOCUSLOST or e.type == pg.WINDOWMINIMIZED:
            if self.mode in ("playing", "inventory") and not self.g.result:
                self.switch("pause")
            self.held.clear()
            self.sound.pause(True)
            self.focused = False
            self.hidden = e.type == pg.WINDOWMINIMIZED
        elif e.type in (pg.WINDOWFOCUSGAINED, pg.WINDOWRESTORED, pg.WINDOWSHOWN):
            self.hidden = False
            self.focused = True
            self.sound.pause(self.mode in ("pause", "inventory","pack","modes"))
        elif e.type == pg.KEYUP:
            self.held.discard(e.key)
        elif e.type == pg.KEYDOWN:
            if e.key in self.held:
                return
            self.held.add(e.key)
            k = e.key
            g = self.g
            if k == pg.K_ESCAPE:
                if self.mode == "menu":
                    self.done = True
                elif self.mode in ("win", "lost"):
                    self.title()
                elif self.mode in ("pause", "inventory"):
                    self.start()
                elif not g.result:
                    self.switch("pause")
            elif k == pg.K_f:
                self.toggle_full()
            elif k == pg.K_m:
                self.ui.mute = not self.ui.mute
                self.sound.mute(self.ui.mute)
            elif (
                k == pg.K_l and self.mode in ("menu", "pause", "lost") and checkpoint()
            ):
                self.start("campaign", True)
            elif self.mode == "menu" and k in (pg.K_1, pg.K_2):
                self.start("ramrun" if k == pg.K_1 else "packrun")
            elif self.mode == "menu" and k == pg.K_c:
                self.start("campaign")
            elif self.mode == "menu" and k in (pg.K_h, pg.K_x, pg.K_j):
                self.start({pg.K_h: "jungle", pg.K_x: "roam", pg.K_j: "ambush"}[k])
            elif self.mode == "pause" and k in (pg.K_BACKSPACE, pg.K_DELETE):
                self.title()
            elif k in (pg.K_RETURN, pg.K_KP_ENTER) and self.mode != "playing":
                self.start()
            elif k == pg.K_r and self.mode in ("lost", "win", "pause"):
                original = g.scenario
                self.mode = "reset"
                self.start(original)
            elif k == pg.K_TAB and self.mode in ("playing", "inventory"):
                self.switch("inventory" if self.mode == "playing" else "playing")
            elif self.mode in ("playing", "inventory") and pg.K_1 <= k <= pg.K_5:
                if self.mode == "inventory":
                    self.switch("playing")
                g.equip(1 + k - pg.K_1)
            elif self.mode in ("playing", "inventory") and k == pg.K_b:
                if self.mode == "inventory":
                    self.switch("playing")
                g.use_med()
            elif self.mode == "playing" and not g.result:
                if k == pg.K_e and g.interact_field():return
                if k == pg.K_e and g.transport():
                    self.held.discard(pg.K_e)
                    return
                if g.recovery:
                    return
                if g.ride:
                    if k == pg.K_g:
                        g.rear = pg.K_q in self.held
                        g.driver_throw()
                    elif k == pg.K_t and g.driving_ready:
                        g.focus_rex()
                        g.looked = g.t
                    elif k == pg.K_r:
                        g.reload()
                    elif k == pg.K_v:
                        g.fight_claws()
                    if k == pg.K_n:
                        self.ui.showmap = not self.ui.showmap
                    return
                if k == pg.K_c and not (g.captured or g.pinned or g.evacuating):
                    g.low = not g.low
                elif k == pg.K_t:
                    g.focus_rex()
                elif k == pg.K_r:
                    g.reload()
                elif k == pg.K_v:
                    g.knife()
                elif k == pg.K_g:
                    g.smoke_throw(self.r.mouse_aim(g))
                elif k == pg.K_n:
                    self.ui.showmap = not self.ui.showmap
                elif k in (pg.K_SPACE, pg.K_q) and not g.swimming:
                    g.action(
                        *self.inputs()[:2],
                        throw=k == pg.K_q,
                        dodge=k == pg.K_SPACE,
                        target=self.r.mouse_aim(g),
                    )
        elif e.type == pg.MOUSEBUTTONUP:
            if e.button == 1:
                self.g.firing = False
            elif e.button == 3:
                self.g.aiming = False
        elif e.type == pg.MOUSEWHEEL and self.mode == "playing":
            self.g.distance_goal = clamp(self.g.distance_goal - 0.36 * e.y, 1.16, 6.88)
        elif e.type == pg.MOUSEMOTION:
            if self.mode == "playing":
                self.g.look(*e.rel)
                self.aimtime = self.g.t + 1.36
            else:
                self.ui.hover = self.menu_button(e.pos)
        elif e.type == pg.MOUSEBUTTONDOWN:
            x, y = self.position(e.pos)
            x *= 1600
            y *= 900
            if self.mode == "playing":
                if self.g.recovery or self.g.overturn or self.g.watching is not None:
                    return
                if self.g.ride and e.button == 2:
                    self.g.driver_throw()
                if e.button == 1:
                    if self.g.ride:
                        self.g.press_until = self.g.t + 0.35
                    self.g.firing = self.g.pending_shot = True
                elif e.button == 3:
                    self.g.aiming = True
            elif e.button == 1:
                if self.mode == "inventory":
                    if self.ui.choose(self.g, x, y):
                        self.switch("playing")
                    elif 134 <= x <= 706 and 252 <= y < 612:
                        self.switch("playing")
                        self.g.change_gun(1 + int((y - 252) / 72))
                elif self.menu_button(e.pos):
                    self.start()
                elif self.mode == "menu" and 670 <= y <= 721:
                    if 97 <= x <= 420:
                        self.start("ramrun")
                    if 445 <= x <= 695:
                        self.start("packrun")
                elif self.mode == "menu" and 587 <= y <= 654:
                    for x0, kind in (
                        (445, "campaign"),
                        (719, "roam"),
                        (993, "ambush"),
                        (1267, "save"),
                    ):
                        if x0 <= x < x0 + 250:
                            if kind == "save":
                                if checkpoint():
                                    self.start("campaign", True)
                            else:
                                self.start(kind)
                            break

    def update(self, dt):
        g = self.g
        if self.mode == "menu":
            g.t += dt
            g.pan = -0.13 + 0.029 * math.sin(g.t * 0.49)
            g.zoom = 1.116 + 0.057 * math.sin(g.t * 0.462)
            g.head = -0.44 + 0.17 * math.sin(g.t * 0.767)
            g.elev = 0.127 + 0.022 * math.cos(g.t * 0.85)
            for a in g.fauna:
                a.tick(g, dt)
            self.r.animate(g, dt)
            self.sound.update(dt, 0.14, 0.06)
        elif self.mode == "playing":
            n = max(1, math.ceil(dt * 65.0))
            controls = self.inputs()
            for j in range(n):
                if (g.firing or g.pending_shot) and not g.result:
                    self.r.trigger(g)
                g.tick(dt / n, *controls)
                if not g.result:
                    # Keep simulation cadence and event order even when several
                    # physics updates feed the same displayed frame.
                    self.r.animate(g, dt / n, present=(j + 1 == n))
            if g.result and g.outro > 0.72:
                self.switch(g.result)
            self.aim = None

    def draw(self):
        w, h = self.window.size
        reg = viewport(max(1, w), max(1, h))
        self.r.render(self.g, self.mode, self.aim, self.ui, region=reg)

    def run(self):
        clock = pg.time.Clock()
        last = time.perf_counter()
        while not self.done:
            for e in pg.event.get():
                self.event(e)
            now = time.perf_counter()
            dt = clamp(now - last, 1.0 / 500.0, 0.073)
            last = now
            if self.hidden or not self.focused:
                clock.tick(12)
                continue
            self.update(dt)
            self.draw()
            pg.display.flip()
            clock.tick(
                75 if self.mode == "playing" else (30 if self.mode == "menu" else 15)
            )

    def shutdown(self):
        pg.event.set_grab(False)
        self.sound.stop()
        pg.mouse.set_visible(True)
        pg.quit()


def check(game):
    # Smoke check in a native GL window, including SDL's event path and live sound mixer.
    timer = time.perf_counter()

    def key(code, down=True):
        game.event(pg.event.Event(pg.KEYDOWN if down else pg.KEYUP, key=code))

    def step():
        game.update(1 / 60.0)
        game.draw()
        pg.display.flip()
        pg.event.pump()

    def report(txt):
        print(txt, game.mode, game.window.size, game.r.ctx.error, flush=True)

    report("Initialised")
    print(
        game.r.ctx.info.get("GL_RENDERER"),
        game.sound.enabled,
        game.sound.error,
        flush=True,
    )
    step()
    if "--capture-test" in sys.argv:
        for i in range(18):
            step()
            time.sleep(0.016)
    key(pg.K_c)
    key(pg.K_c, False)
    if "--capture-test" in sys.argv:
        for i in range(8):
            step()
            time.sleep(0.016)
        print(
            "SDL focus",
            game.window.focused,
            "Mouse grab",
            pg.event.get_grab(),
            "Mouse visibility",
            pg.mouse.get_visible(),
            flush=True,
        )

    def tap(code):
        key(code)
        key(code, False)

    def click(button, down=True):
        game.event(
            pg.event.Event(
                pg.MOUSEBUTTONDOWN if down else pg.MOUSEBUTTONUP,
                button=button,
                pos=(450, 270),
            )
        )

    def advance(n):
        for i in range(n):
            if i % 12 == 0:
                step()
            else:
                game.update(1 / 60)
            assert game.r.ctx.error == "GL_NO_ERROR"

    def title():
        tap(pg.K_ESCAPE)
        tap(pg.K_BACKSPACE)
        assert game.mode == "menu"

    g = game.g
    assert g.story and len(g.fauna) >= 50
    advance(3)
    tap(pg.K_TAB)
    assert game.mode == "inventory"
    elapsed = g.t
    step()
    assert elapsed == g.t
    tap(pg.K_TAB)
    click(3)
    advance(16)
    import numpy as np

    def aim(a):
        for j in range(4):
            _, c, _, _ = game.r.camera(game.g)
            x, y, z = np.array([a.x, a.y + 1.05, a.z]) - c
            game.g.pan = math.atan2(x, -z)
            game.g.elev = math.atan2(y, math.hypot(x, z))

    aim(g.fauna[0])
    click(1)
    advance(18)
    click(1, False)
    click(3, False)
    assert g.kills >= 1 and g.heard_count and g.rounds[1] < 12
    tap(pg.K_r)
    advance(92)
    assert g.rounds[1] == 12 and g.stock[1] < 48
    report("Campaign, aiming, sidearm, hit, gunfire detection, reload and inventory")
    title()
    tap(pg.K_x)
    g = game.g
    assert g.explore
    for i in (2, 3, 4, 5):
        tap(pg.K_1 + i - 1)
        advance(32)
        assert g.weapon == i
        click(3)
        advance(13)
        aim(g.fauna[0])
        step()
        click(1)
        advance(17)
        click(1, False)
        click(3, False)
        assert g.rounds[i] < (0, 12, 6, 30, 5, 1)[i]
        advance(25)
    assert g.active and g.hp == 100
    tap(pg.K_g)
    advance(88)
    assert g.smoke and g.smokes == 2 and g.in_smoke
    tap(pg.K_c)
    advance(29)
    assert g.crouch > 0.95
    tap(pg.K_c)
    tap(pg.K_SPACE)
    advance(23)
    assert g.dodging
    report("All five guns, scope, smoke, crouch and roll")
    title()
    tap(pg.K_c)
    g = game.g
    # Approach the pack before the other predators can cross the quarry.
    key(pg.K_w)
    advance(43)
    key(pg.K_w, False)
    advance(448)
    assert g.pinned
    tap(pg.K_v)
    advance(31)
    tap(pg.K_v)
    advance(40)
    assert g.hp == 91 and not g.pinned
    tap(pg.K_b)
    assert g.hp == 100 and g.kits == 2
    report("Raptor pounce, pin, knife escape and medkit")
    title()
    tap(pg.K_j)
    g = game.g
    advance(333)
    assert g.ambush and g.captured and g.grab_point[1] > 4.0
    tap(pg.K_ESCAPE)
    a = g.t
    advance(4)
    assert g.t == a
    tap(pg.K_ESCAPE)
    advance(239)
    assert g.flung and g.landed and not g.captured
    report("Rex grab, pause, throw and recovery")
    tap(pg.K_ESCAPE)
    tap(pg.K_r)
    advance(262)
    tap(pg.K_SPACE)
    advance(54)
    assert game.g.evades >= 1 and game.g.hp == 100
    title()
    tap(pg.K_h)
    assert game.g.low and game.g.jungle
    tap(pg.K_q)
    advance(43)
    assert game.g.active
    report("Rex dodge, jungle start and thrown flare")
    title()
    tap(pg.K_RETURN)
    g = game.g
    assert g.scenario == "island" and g.enterable() is g.vehicles[0]
    advance(4)
    tap(pg.K_e)
    assert g.ride is g.vehicles[0]
    key(pg.K_w)
    advance(70)
    key(pg.K_q)
    advance(26)
    assert g.rear and g.ride.speed > 9 and g.ride.spin > 8 and g.dx > 23
    key(pg.K_q, False)
    tap(pg.K_e)
    assert g.ride
    key(pg.K_d)
    advance(8)
    key(pg.K_d, False)
    assert g.ride.steer > 0.1
    key(pg.K_w, False)
    key(pg.K_SPACE)
    # Bail as soon as the brakes bite, before the pursuing head connects.
    advance(45)
    key(pg.K_SPACE, False)
    assert g.ride.speed == 0 and g.driven > 14
    tap(pg.K_e)
    assert g.ride is None and not g.rear
    advance(4)
    tap(pg.K_TAB)
    # Click the lighthouse on the island map.
    vw, vh = game.window.size
    game.event(
        pg.event.Event(
            pg.MOUSEBUTTONDOWN,
            button=1,
            pos=(round(vw * 1253 / 1600), round(vh * 302 / 900)),
        )
    )
    assert g.destination == 2 and game.mode == "playing"
    step()
    report(
        "Island Run, ignition, acceleration, pursuit, steer, rear view, speed lock, brake, exit and map waypoint"
    )
    title()
    tap(pg.K_1)
    g = game.g
    assert g.scenario == "ramrun" and g.ride
    advance(137)
    assert g.overturn and g.flips and not g.wrecked
    tap(pg.K_ESCAPE)
    age = g.overturn.age
    advance(9)
    assert g.overturn.age == age
    tap(pg.K_ESCAPE)
    advance(125)
    assert g.wrecked and g.ride.health == 0
    tap(pg.K_e)
    advance(122)
    assert not (g.ride or g.recovery)
    report("Ram, rollover, pause, unbuckle and recover")
    title()
    tap(pg.K_2)
    g = game.g
    key(pg.K_w)
    advance(75)
    assert g.clutched
    for _ in range(3):
        tap(pg.K_v)
        advance(21)
    key(pg.K_w, False)
    assert g.shaken and not g.raider and g.ride
    report("Leap onto moving jeep and three counters")
    title()
    tap(pg.K_2)
    g = game.g
    advance(369)
    assert g.pulled and g.recovery
    advance(94)
    assert not (g.recovery or g.ride) and g.hp <= 76
    report("Raptor extraction and roadside recovery")
    title()
    tap(pg.K_2)
    g = game.g
    key(pg.K_w)
    advance(89)
    assert g.clutched
    click(1)
    click(1, False)
    advance(17)
    assert g.shots == 1 and g.shaken and not g.raider and g.ride.speed > 9
    key(pg.K_w, False)
    tap(pg.K_r)
    advance(12)
    assert 0 < g.load_frac < 1
    advance(72)
    assert g.rounds[1] == 12 and g.stock[1] == 47
    report("Moving shot, point-blank counter and reload")
    title()
    tap(pg.K_1)
    g = game.g
    advance(47)
    assert g.state == "rushcar"
    tap(pg.K_g)
    advance(12)
    assert g.drive_flare and g.hand_point is not None
    key(pg.K_w)
    advance(32)
    assert g.active and g.airborne and g.state == "huntflare"
    advance(90)
    assert g.ride and not g.flips and g.lured == 1 and g.ride.speed > 12
    key(pg.K_w, False)
    report("Moving hand throw, pursuit diverted")
    title()
    tap(pg.K_1)
    g = game.g
    tap(pg.K_3)
    click(3)
    key(pg.K_q)
    advance(39)
    click(1)
    advance(27)
    click(1, False)
    key(pg.K_q, False)
    click(3, False)
    assert g.shots >= 4 and g.rex_daze > g.t and g.ride
    report("Rifle burst in rear view, T. rex stagger")
    title()
    tap(pg.K_x)
    tap(pg.K_e)
    g = game.g
    tap(pg.K_5)
    key(pg.K_w)
    advance(30)
    click(1)
    advance(12)
    click(1, False)
    key(pg.K_w, False)
    assert g.active and g.rounds[5] == 0 and g.flare_path is not None
    report("Fired flare from moving 4x4")
    if game.sound.enabled:
        assert len(game.sound.sounds) >= 101
        for cue in (
            "case1",
            "case2",
            "case3",
            "striker",
            "flyby",
            "cagering",
            "rushcall",
            "ramcrunch",
            "roofslam",
            "railskid",
            "talons",
            "grapplecry",
            "fight",
            "tornfree",
            "releasebelt",
            "door",
            "ignition",
            "metalhit",
            "tyres",
            "jeep2",
            "buggy1",
            "pistol",
            "automatic",
            "rifle",
            "shotgun",
            "launch",
            "heal",
            "smoke",
            "rotor",
            "raptor",
            "clicks",
            "dilo",
            "carno",
            "trike",
            "brach",
        ):
            assert cue in game.sound.sounds
    assert not game.sound.error
    print("Passed in %.2f s" % (time.perf_counter() - timer), flush=True)


if __name__ == "__main__":
    test = "--check" in sys.argv
    game = Game(test)
    try:
        if test:
            check(game)
        else:
            game.run()
    finally:
        game.shutdown()
