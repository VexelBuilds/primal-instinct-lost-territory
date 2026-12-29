"""Real-time stereo cue mixer for the flooded quarry.

All sounds are procedural foley made for this project. No network or audio
synthesis is needed at run time. 'pan' ranges from -1 (left) to +1 (right).
"""

from math import exp, sqrt
from pathlib import Path

try:
    from pygame import mixer
except (ImportError, OSError):
    mixer = None

ASSETS = Path(__file__).resolve().parent / "audio"
VARIATIONS = {
    "case": 3,
    "stomp": 3,
    "trample": 3,
    "branch": 2,
    "scent": 2,
    "soil": 3,
    "steel": 3,
    "step": 3,
    "run": 3,
    "walk": 4,
    "breath": 2,
    "deepgrowl": 2,
    "bowrush": 2,
    "breach": 2,
    "jawsnap": 2,
    "hullstrike": 2,
    "skiimpact": 2,
    "foamsplash": 2,
}
MOTORS = (
    "jeep0",
    "jeep1",
    "jeep2",
    "buggy0",
    "buggy1",
    "buggy2",
    "whirlybird",
    "wake",
    "railmotor",
    "railrattle",
    "railtunnel",
)
BEDS = ("ambient", "flare", "pulse", *MOTORS, "current")


def engine_levels(car):
    goals = [0.0] * len(MOTORS)
    if car is None:
        return goals
    model = getattr(car, "model", car.kind)
    speed = abs(car.speed)
    power = getattr(car, "fuel", 100.0) > 0 and getattr(car, "health", 100.0) > 0
    if getattr(car,"edition",-1)==12:
        travel=min(1.,speed/21.)
        if power:
            goals[8]=.44+.39*travel
        goals[9]=min(.72,speed*.062)
        if getattr(car,"in_tunnel",False):
            goals[10]=.08+.67*travel
        return goals
    if model == 8:
        goals[6] = (
            (0.69 + 0.14 * min(1.0, speed / 26.0 + abs(car.climb_rate) / 9.0))
            if power
            else 0.38
        )
        if power:
            goals[0] = 0.20
        return goals
    if model == 7:
        goals[7] = min(0.82, speed * 0.046)
    if not power:
        return goals
    # Blend overlapping idle, pull and full-load layers in the power domain.
    base = 3 if car.kind or model == 7 else 0
    scale = (17.6, 21.0, 19.0, 21.0, 18.0, 19.0, 18.0, 24.0)[model]
    rpm = min(2.0, 2.0 * speed / scale)
    if model == 3:
        rpm = min(2.0, rpm + 0.33)
    if model == 6 or model == 2:
        goals[0] = 0.26
    lower = min(1, int(rpm))
    goals[base + lower] = min(
        0.88, goals[base + lower] + 0.715 * sqrt(1.0 - (rpm - lower))
    )
    goals[base + lower + 1] = 0.715 * sqrt(rpm - lower)
    return goals


# Leave room for simultaneous impact, splash and voice peaks.
MASTER = 0.84


def _unit(value):
    return min(1.0, max(0.0, float(value)))


class Audio:
    """Single mixer instance. Reuse across restarts, then stop on game exit."""

    def __init__(self):
        self.enabled = False
        self.error = ""
        self.paused = self.muted = False
        self.sounds = {}
        self.turns = {}
        self.voices = []
        self.levels = [0.0] * len(BEDS)
        self.motor = engine_levels(None)
        self.depth = self.current = self.exhale = 0.0
        self.air = 1.0
        self.next = len(BEDS)
        if mixer is None:
            self.error = "Audio backend unavailable"
            return
        try:
            if not mixer.get_init():
                mixer.init(frequency=48000, size=-16, channels=2, buffer=512)
            count = max(42, mixer.get_num_channels())
            mixer.set_num_channels(count)
            self.voices = [mixer.Channel(i) for i in range(count)]
            self.sounds = {
                path.stem: mixer.Sound(str(path))
                for path in sorted(ASSETS.glob("*.ogg"))
            }
            for i, name in enumerate(BEDS):
                chan = self.voices[i]
                chan.set_volume(0)
                chan.play(self.sounds[name], loops=-1, fade_ms=150)
                chan.set_volume(0)
            self.enabled = True
        except Exception as exc:
            # An absent output device or unsupported driver must not block play.
            self.error = str(exc)
            self.stop()

    def play(self, name, pan=0.0, gain=1.0):
        """Trigger a cue now. Distance is controlled by gain."""
        if not self.enabled or self.paused or self.muted or gain <= 0:
            return
        if name in VARIATIONS:
            index = self.turns.get(name, 0)
            self.turns[name] = (index + 1) % VARIATIONS[name]
            name += str(index + 1)
        sound = self.sounds.get(name)
        if sound is None:
            return
        try:
            # Round-robin idle channels let each splash and echo decay fully.
            for _ in range(len(self.voices) - len(BEDS)):
                chan = self.voices[self.next]
                self.next += 1
                if self.next == len(self.voices):
                    self.next = len(BEDS)
                if not chan.get_busy():
                    break
            else:
                return
            p = max(-1.0, min(1.0, float(pan))) * 0.89
            vol = _unit(MASTER * gain)
            chan.play(sound)
            chan.set_volume(
                vol * sqrt(min(1.0, 1.0 - p)), vol * sqrt(min(1.0, 1.0 + p))
            )
        except Exception as exc:
            self.error = str(exc)
            self.stop()

    def engine(self, car):
        self.motor = engine_levels(car)

    def _depth(self, metres):
        if self.depth != metres:
            self.depth = metres
            if hasattr(mixer, "immersion"):
                mixer.immersion(metres)

    def immersion(self, underwater, depth, oxygen, effort, dt):
        """Cross the surface once, then release shorter bursts as air runs low."""
        if not self.enabled or self.paused:
            return
        if not underwater:
            if self.depth:
                self._depth(0)
                self.current = 0.0
                self.play("foamsplash", gain=0.33)
                self.play("gasp" if self.air <= 0.25 else "breath", gain=0.77)
            self.air = oxygen
            return
        entering = not self.depth
        self._depth(max(1, round(depth)))
        self.current = 0.68 + 0.24 * _unit(effort)
        self.exhale -= dt
        if entering:
            self.play("plunge", gain=0.47)
        if self.air > 0.25 >= oxygen or self.air > 0.10 >= oxygen:
            self.play("huff", gain=0.79)
            self.exhale = 0.0
        if entering or self.exhale <= 0:
            self.play("bubbles", gain=0.55 if entering else 0.36)
            self.exhale = 2.15 + 3.6 * oxygen - 0.53 * _unit(effort)
        self.air = oxygen

    def update(self, dt, flare_volume, danger):
        """Call once per frame. Crossfade fire and pulse without restarting."""
        if not self.enabled or self.paused or self.muted:
            return
        threat = _unit(danger)
        pulse = 0.96 * max(0.0, (threat - 0.25) / 0.75) ** 1.7
        if self.depth and self.air <= 0.25:
            pulse = max(pulse, 0.95 - 2.3 * self.air)
        targets = (
            0.04 if self.depth else 1.0 - 0.26 * threat,
            0.0 if self.depth else _unit(flare_volume),
            pulse,
            *self.motor,
            self.current,
        )
        try:
            for i, goal in enumerate(targets):
                rate = 14 if i == 1 else 6
                self.levels[i] += (goal - self.levels[i]) * (
                    1 - exp(-max(dt, 0.0) * rate)
                )
                self.voices[i].set_volume(self.levels[i] * MASTER)
        except Exception as exc:
            self.error = str(exc)
            self.stop()

    def _sync(self):
        if not self.enabled:
            return
        try:
            for chan in self.voices:
                if self.paused or self.muted:
                    chan.pause()
                else:
                    chan.unpause()
        except Exception as exc:
            self.error = str(exc)
            self.stop()

    def pause(self, paused):
        """Freeze time for both ongoing effects and loops."""
        self.paused = bool(paused)
        self._sync()

    def mute(self, muted):
        """Silence old one-shots so they won't resume out of time."""
        self.muted = bool(muted)
        if self.muted and self.enabled:
            try:
                for chan in self.voices[len(BEDS) :]:
                    chan.stop()
            except Exception as exc:
                self.error = str(exc)
                self.stop()
        self._sync()

    def clear_effects(self):
        self.engine(None)
        self._depth(0)
        self.current = self.exhale = 0.0
        self.air = 1.0
        # A restart during the lift should not carry the roar to the next run.
        for channel in self.voices[len(BEDS) :]:
            channel.stop()

    def stop(self):
        self.enabled = False
        try:
            for chan in self.voices:
                chan.stop()
        except Exception:
            pass
        self.voices.clear()
        self.sounds.clear()
