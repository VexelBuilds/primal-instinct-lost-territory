// One Web Audio voice for every original mixer channel. Stereo samples stay
// stereo, attenuated independently by the original spatial mixer in sound.py.
(() => {
  const decoded = new Map(),
    voices = [];
  let ac,
    userStarted = false,
    paused = false,
    ready = false;
  let bus,
    echo,
    depth = 0,
    roomState = false;
  const shots = new Set([
    'pistol', 'shotgun', 'automatic', 'rifle', 'launch', 'damped',
    'magnum', 'smg', 'marksman', 'dart', 'bow',
  ]);
  function acoustics() {
    const cutoff = depth ? 640 + 930 / (1 + 0.24 * depth) : roomState ? 7900 : 22000;
    bus.frequency.setTargetAtTime(cutoff, ac.currentTime, 0.04);
    echo.gain.setTargetAtTime(depth ? 0.09 : roomState ? 0.21 : 0, ac.currentTime, 0.08);
  }
  function immersion(metres) {
    if (!bus || depth === metres) return;
    depth = metres;
    acoustics();
  }
  function room(inside) {
    if (!bus || !!inside === roomState) return;
    roomState = !!inside;
    acoustics();
  }
  function unlock() {
    userStarted = true;
    if (ac && !paused && ac.state !== 'running') ac.resume().catch(() => {});
  }
  function setPaused(toPause) {
    if (paused === toPause || !ac) return;
    paused = toPause;
    if (paused) ac.suspend().catch(() => {});
    else if (userStarted) ac.resume().catch(() => {});
  }
  function channel(i) {
    if (voices[i]) return voices[i];
    let src,
      l = 0,
      r = 0;
    const left = ac.createGain(),
      right = ac.createGain();
    const split = ac.createChannelSplitter(2),
      join = ac.createChannelMerger(2);
    split.connect(left, 0);
    split.connect(right, 1);
    left.connect(join, 0, 0);
    right.connect(join, 0, 1);
    join.connect(bus);
    const stop = () => {
      if (src) {
        src.stop();
        src.disconnect();
        src = null;
      }
    };
    const state = {
      pause() {
        setPaused(true);
      },
      unpause() {
        setPaused(false);
      },
      set_volume(a, b = a) {
        if (a === l && b === r) return;
        l = a;
        r = b;
        left.gain.setTargetAtTime(a, ac.currentTime, 0.004);
        right.gain.setTargetAtTime(b, ac.currentTime, 0.004);
      },
      stop,
      get_busy() {
        return !!src;
      },
      play(name, loop = 0) {
        stop();
        const clip = decoded.get(name);
        if (!clip) return;
        const voice = (src = ac.createBufferSource());
        left.gain.cancelScheduledValues(ac.currentTime);
        right.gain.cancelScheduledValues(ac.currentTime);
        left.gain.setValueAtTime(0, ac.currentTime);
        right.gain.setValueAtTime(0, ac.currentTime);
        l = r = 0;
        voice.buffer = clip;
        voice.loop = loop === -1;
        if (depth && shots.has(name)) voice.playbackRate.value = 0.74;
        voice.connect(split);
        voice.onended = () => {
          if (src === voice) {
            src = null;
            voice.disconnect();
          }
        };
        voice.start();
      },
    };
    return (voices[i] = state);
  }
  async function init() {
    try {
      ac = new AudioContext({ latencyHint: 'interactive', sampleRate: 48000 });
      bus = ac.createBiquadFilter();
      bus.type = 'lowpass';
      bus.frequency.value = 22000;
      bus.Q.value = -3;
      bus.connect(ac.destination);
      const delay = ac.createDelay(0.15);
      delay.delayTime.value = 0.051;
      echo = ac.createGain();
      echo.gain.value = 0;
      bus.connect(delay);
      delay.connect(echo);
      echo.connect(ac.destination);
      if (userStarted) unlock();
      const [index, bank] = await Promise.all([
        fetch('audio.json').then((x) => x.json()),
        fetch('audio.pack').then((x) => x.arrayBuffer()),
      ]);
      const jobs = Object.entries(index);
      await Promise.all(
        Array.from({ length: 5 }, async () => {
          while (jobs.length) {
            const [name, [pos, len]] = jobs.pop();
            decoded.set(name, await ac.decodeAudioData(bank.slice(pos, pos + len)));
          }
        }),
      );
      ready = decoded.size === Object.keys(index).length;
    } catch (err) {
      console.error('Could not start stereo audio', err);
    }
  }
  window.crossAudio = {
    init,
    channel,
    immersion,
    room,
    unlock,
    get available() {
      return ready;
    },
    get count() {
      return decoded.size;
    },
    get state() {
      return ac?.state;
    },
  };
})();
