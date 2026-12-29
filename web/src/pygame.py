"""Browser input constants and channels for the original game loop."""

import js
from types import SimpleNamespace
from pathlib import Path
import string

keymap = {f"Key{ch.upper()}": ord(ch) for ch in string.ascii_lowercase}
keymap.update({f"Digit{i}": 48 + i for i in range(10)})
for code, k in keymap.items():
    globals()["K_" + chr(k)] = k
for k, (code, label) in enumerate(
    {
        "Space": "SPACE",
        "Escape": "ESCAPE",
        "ArrowUp": "UP",
        "ArrowDown": "DOWN",
        "ArrowLeft": "LEFT",
        "ArrowRight": "RIGHT",
        "ShiftLeft": "LSHIFT",
        "ShiftRight": "RSHIFT",
        "Enter": "RETURN",
        "NumpadEnter": "KP_ENTER",
        "Backspace": "BACKSPACE",
        "Tab": "TAB",
        "Delete": "DELETE",
    }.items(),
    256,
):
    globals()["K_" + label] = keymap[code] = k

(
    QUIT,
    WINDOWFOCUSLOST,
    WINDOWMINIMIZED,
    WINDOWFOCUSGAINED,
    WINDOWRESTORED,
    WINDOWSHOWN,
) = range(6)
KEYUP, KEYDOWN, MOUSEBUTTONDOWN, MOUSEBUTTONUP, MOUSEMOTION, MOUSEWHEEL = range(6, 12)
mouse = SimpleNamespace(
    get_pos=lambda: mouse.pos,
    pos=(0, 0),
    set_visible=lambda v: None,
    get_rel=lambda: (0, 0),
)
event = SimpleNamespace(
    set_grab=lambda v: None,
    Event=lambda kind, **kw: SimpleNamespace(type=kind, **kw),
    pump=lambda: None,
)
display = SimpleNamespace(get_surface=lambda: True, flip=lambda: None)


class Mixer:
    def get_init(self):
        return js.crossAudio.available

    def init(self, **kw):
        if not self.get_init():
            raise RuntimeError("Web Audio not available")

    def get_num_channels(self):
        return 42

    def set_num_channels(self, count):
        pass

    def immersion(self, metres):
        js.crossAudio.immersion(metres)

    def Channel(self, i):
        ch = js.crossAudio.channel(i)
        # pygame uses keywords for loops and fade-in, JS uses positional args.
        return SimpleNamespace(
            play=lambda name, loops=0, fade_ms=0: ch.play(name, loops),
            set_volume=ch.set_volume,
            get_busy=ch.get_busy,
            pause=ch.pause,
            unpause=ch.unpause,
            stop=ch.stop,
        )

    def Sound(self, path):
        return Path(path).stem


mixer = Mixer()
