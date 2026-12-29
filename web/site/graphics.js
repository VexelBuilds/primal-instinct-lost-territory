function setupGraphics(limit, apply, pause) {
  const dialog = document.getElementById('display-panel');
  const button = document.getElementById('display-button');
  const quality = document.getElementById('quality');
  const blur = document.getElementById('streak');
  const focus = document.getElementById('focus');
  const readout = document.getElementById('resolution');
  const presets = ['Low', 'Medium', 'High', 'Ultra'];
  const key = 'primal-territory-display-v1';
  const sizes = [960, 1280, 1600, 1920];
  let level,
    width,
    elapsed = 0,
    frames = 0,
    headroom = 0;
  try {
    const state = JSON.parse(localStorage.getItem(key));
    if (state && ['Auto', ...presets].includes(state.quality)) {
      quality.value = state.quality;
      blur.checked = !!state.blur;
      focus.checked = !!state.focus;
    }
  } catch {
    /* Private file origins can disable local storage. */
  }
  function select(next, res) {
    level = next;
    width = Math.min(limit, res);
    apply(level, width, blur.checked, focus.checked);
    readout.textContent = presets[level] + '   /   ' + width + ' × ' + (width * 9) / 16;
    frames = elapsed = headroom = 0;
  }
  function configure() {
    const next = quality.value === 'Auto' ? 2 : presets.indexOf(quality.value);
    select(next, sizes[next]);
  }
  configure();
  dialog.addEventListener('change', (e) => {
    if (e.target === quality) configure();
    else select(level, width);
    try {
      localStorage.setItem(
        key,
        JSON.stringify({ quality: quality.value, blur: blur.checked, focus: focus.checked }),
      );
    } catch {}
  });
  function open() {
    if (!pause()) return;
    dialog.showModal();
    quality.focus();
  }
  button.addEventListener('click', open);
  addEventListener('keydown', (e) => {
    if (e.code === 'F2') {
      e.preventDefault();
      if (!e.repeat) {
        if (dialog.open) dialog.close();
        else open();
      }
    }
  });
  dialog.addEventListener('close', () =>
    document.getElementById('game').focus({ preventScroll: true }),
  );
  return {
    get opened() {
      return dialog.open;
    },
    step(dt) {
      if (quality.value !== 'Auto' || dt > 0.21 || dt <= 0) return;
      elapsed += dt;
      frames++;
      if (elapsed < 3 || frames < 32) return;
      const fps = frames / elapsed;
      elapsed = frames = 0;
      if (fps < 30) {
        headroom = 0;
        if (width > 960) select(level, Math.max(width - 320, 960));
        else if (level > 0) select(level - 1, width);
      } else if (fps > 49 && ++headroom >= 3) {
        if (level < 2) select(level + 1, width);
        else if (width < Math.min(limit, 1600)) select(level, width + 320);
      } else if (fps <= 49) headroom = 0;
    },
  };
}
