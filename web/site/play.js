(() => {
  'use strict';
  const byId = (id) => document.getElementById(id);
  const canvas = byId('game'),
    loading = byId('loading');
  const checkpointSlot = 'primal-instinct-lost-territory-v1';
  const guideSlot = 'primal-territory-guide-v1';
  const options = new URLSearchParams(location.search);
  const width = [960, 1280, 1600, 1920].includes(+options.get('width'))
    ? +options.get('width')
    : 1920;
  canvas.width = width;
  canvas.height = (width * 9) / 16;
  window.crossStorage = {
    needsGuide() {
      try {
        return !localStorage.getItem(guideSlot);
      } catch {
        return true;
      }
    },
    finishGuide() {
      try {
        localStorage.setItem(guideSlot, 'seen');
      } catch {
        // Storage may be unavailable when running from a local file.
      }
    },
    load() {
      try {
        return localStorage.getItem(checkpointSlot);
      } catch {
        return null;
      }
    },
    write(data) {
      try {
        localStorage.setItem(checkpointSlot, data);
        return true;
      } catch {
        return false;
      }
    },
  };
  function progress(amount, message) {
    byId('fill').style.transform = 'scaleX(' + amount + ')';
    byId('label').textContent = message;
  }
  let failed = false;
  function failure(err) {
    if (failed) return;
    failed = true;
    console.error(err);
    document.exitPointerLock?.();
    const message = err?.message || String(err);
    // Report just the exception class and game source location, not the full stack.
    const kind = message.match(/^([\w.]+(?:Error|Exception)):/m)?.[1] || err?.name || 'Error';
    const frame = [...message.matchAll(/File "\/home\/pyodide\/([\w.-]+)", line (\d+)/g)].pop();
    const detail = frame ? `${kind} in ${frame[1]} at line ${frame[2]}` : kind;
    loading.hidden = false;
    loading.removeAttribute('aria-hidden');
    canvas.dataset.mode = 'error';
    byId('label').textContent = message.includes('Lost graphics context')
      ? 'The browser lost its graphics context. Reload to restart the game.'
      : message.includes('needs WebGL 2')
        ? 'This game needs WebGL 2. Enable hardware acceleration in your desktop browser, then reload.'
        : location.protocol === 'file:' && !window.embeddedGame
          ? 'Open the standalone Lost Territory HTML file or start the local launcher.'
          : message === 'Island download failed'
            ? 'The island download was interrupted. Check your connection and reload.'
            : (mode === 'loading' ? 'Startup failed' : 'The game stopped') +
              ' (' +
              detail +
              '). Reload to restart.';
    byId('track').hidden = true;
    byId('retry').hidden = false;
    byId('retry').onclick = () => location.reload();
    byId('retry').focus();
  }
  const paint = () => new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(r)));
  let cursor = null,
    edgeTurn = 0,
    edgeTilt = 0;
  function resetPointer() {
    cursor = null;
    edgeTurn = edgeTilt = 0;
  }
  // Without pointer lock, a small band at each edge keeps the camera
  // rotating even on short windows and when using a scope.
  function edgeAxis(v, delta, previous) {
    const direction = v <= 0.012 ? -1 : v >= 0.988 ? 1 : 0;
    // Stop on reversal, even inside a wide letterbox. Moving along an
    // edge should preserve whether the player has stopped turning.
    if (!direction || delta * direction < 0) return 0;
    return delta || !cursor ? direction : previous;
  }
  let graphics, fieldDesk;
  let mode = 'loading',
    events = [],
    frame,
    dispatch,
    prev = 0,
    lastEscape = -Infinity;
  let requestingMouse = false,
    mouseCaptured = false;
  function mouseUnavailable() {
    requestingMouse = false;
  }
  const requestMouse = () => {
    if (requestingMouse || document.pointerLockElement === canvas || !canvas.requestPointerLock)
      return;
    // Aim and fire may arrive before the first capture request settles.
    requestingMouse = true;
    try {
      canvas.requestPointerLock()?.catch(mouseUnavailable);
    } catch {
      mouseUnavailable();
    }
  };
  const keyAllowed =
    /^(Key[A-Z]|Digit[0-9]|Arrow(Up|Left|Down|Right)|Shift(Left|Right)|Space|Escape|Enter|NumpadEnter|Tab|Backspace|Delete|F1)$/;
  function listen(module) {
    byId('chase').onclick = () => {
      if (mode !== 'menu' || failed) return;
      canvas.focus({ preventScroll: true });
      crossAudio.unlock();
      events.push(['kd', 'Digit1'], ['ku', 'Digit1']);
      activate(true);
    };
    fieldDesk = setupGenesis(
      module,
      () => mode,
      () => graphics.opened,
      (open) => {
        resetPointer();
        prev = 0;
        events = [];
        if (open) {
          mouseCaptured = false;
          if (document.pointerLockElement) document.exitPointerLock();
        } else {
          crossAudio.unlock();
          setMode(dispatch(JSON.stringify([['focus']])));
          canvas.focus({ preventScroll: true });
          if (mode === 'playing') requestMouse();
        }
      },
      failure,
    );
    addEventListener('keydown', (e) => {
      if (failed) return;
      if (graphics.opened) return;
      if (e.altKey || e.metaKey || e.ctrlKey || !keyAllowed.test(e.code)) return;
      e.preventDefault();
      if (e.repeat) return;
      crossAudio.unlock();
      if (e.code === 'KeyF') {
        const op = document.fullscreenElement
          ? document.exitFullscreen?.()
          : document.documentElement.requestFullscreen?.();
        op?.catch(() => {});
        return;
      }
      if (e.code === 'Escape') {
        if (performance.now() - lastEscape < 150) return;
        lastEscape = performance.now();
      }
      events.push(['kd', e.code]);
      activate(false);
    });
    addEventListener('keyup', (e) => {
      if (!graphics.opened && keyAllowed.test(e.code)) events.push(['ku', e.code]);
    });
    document.addEventListener('fullscreenchange', () =>
      events.push(['full', !!document.fullscreenElement]),
    );
    document.addEventListener('pointerlockerror', mouseUnavailable);
    document.addEventListener('pointerlockchange', () => {
      const wasCaptured = mouseCaptured;
      requestingMouse = false;
      mouseCaptured = document.pointerLockElement === canvas;
      resetPointer();
      if (mouseCaptured && mode !== 'playing') {
        mouseCaptured = false;
        document.exitPointerLock();
      }
      if (
        wasCaptured &&
        !document.pointerLockElement &&
        mode === 'playing' &&
        performance.now() - lastEscape > 150
      ) {
        events.push(['unlock']);
        lastEscape = performance.now();
      }
    });
    function pointer(e, kind) {
      if (graphics.opened || fieldDesk?.opened) return;
      const r = canvas.getBoundingClientRect(),
        x = (e.clientX - r.left) / r.width,
        y = (e.clientY - r.top) / r.height;
      if (kind === 'md') {
        canvas.focus({ preventScroll: true });
        crossAudio.unlock();
      }
      let dx = e.movementX || 0,
        dy = e.movementY || 0;
      if (!document.pointerLockElement) {
        // WebKit may report zero movement on an unlocked mouse. Retain
        // free orbit when capture is unavailable, including at screen edges.
        if (kind === 'move') {
          dx = cursor ? e.clientX - cursor[0] : 0;
          dy = cursor ? e.clientY - cursor[1] : 0;
          if (mode === 'playing') {
            edgeTurn = edgeAxis(x, dx, edgeTurn);
            edgeTilt = edgeAxis(y, dy, edgeTilt);
          }
        }
        cursor = [e.clientX, e.clientY];
      }
      const last = events[events.length - 1];
      if (kind === 'move' && last?.[0] === 'move') {
        last[2] = x;
        last[3] = y;
        last[4] += dx;
        last[5] += dy;
      } else events.push([kind, e.button + 1, x, y, dx, dy]);
    }
    canvas.addEventListener('mousedown', (e) => {
      e.preventDefault();
      pointer(e, 'md');
      activate(true);
    });
    addEventListener('mouseup', (e) => pointer(e, 'mu'));
    // Keep the black bars around the canvas usable for uncaptured look.
    addEventListener('mousemove', (e) => {
      if (e.target === canvas || (mode === 'playing' && !document.pointerLockElement))
        pointer(e, 'move');
    });
    document.documentElement.addEventListener('mouseleave', resetPointer);
    canvas.addEventListener('contextmenu', (e) => e.preventDefault());
    canvas.addEventListener('auxclick', (e) => e.preventDefault());
    canvas.addEventListener(
      'wheel',
      (e) => {
        e.preventDefault();
        if (e.deltaY)
          events.push([
            'wheel',
            -Math.sign(e.deltaY) * Math.min(1, Math.abs(e.deltaY) / (e.deltaMode ? 1 : 50)),
          ]);
      },
      { passive: false },
    );
    addEventListener('blur', () => {
      resetPointer();
      events.push(['blur']);
      if (document.hidden) flush();
    });
    addEventListener('focus', () => {
      prev = 0;
      events.push(['focus']);
    });
    document.addEventListener('visibilitychange', () => {
      resetPointer();
      events.push([document.hidden ? 'blur' : 'focus']);
      prev = 0;
      if (document.hidden) flush();
    });
  }
  function flush(dt = 0) {
    if (failed || fieldDesk?.opened) return;
    if (
      (edgeTurn || edgeTilt) &&
      mode === 'playing' &&
      !graphics.opened &&
      !document.pointerLockElement &&
      document.hasFocus()
    ) {
      const travel = Math.min(dt, 0.06) * 410;
      events.push(['move', 1, 0.5, 0.5, travel * edgeTurn, travel * edgeTilt]);
    }
    const input = events.length ? JSON.stringify(events) : '';
    events = [];
    setMode(frame(dt, input));
  }
  // Resolve menu choices in the original event handler while the browser
  // still recognizes a trusted click or key press for mouse capture.
  function activate(mouse) {
    if (failed) return;
    const from = mode;
    try {
      setMode(dispatch(JSON.stringify(events)));
    } catch (err) {
      failure(err);
      return;
    }
    events = [];
    if (mode === 'playing' && (mouse || mode !== from)) requestMouse();
  }
  function setMode(next) {
    if (next !== mode) {
      mode = next;
      prev = 0;
      resetPointer();
      canvas.dataset.mode = mode;
      if (mode === 'menu' || mode === 'pause') fieldDesk?.syncDifficulty();
      byId('notice').textContent =
        {
          menu: 'Primal Instinct. Enter for Island Run, 1 for T. rex chase, 2 for Raptor Leap, 3 for Fort Sentinel, 4 for modes, 5 for sandbox, F3 for Genesis.',
          modes:
            '1 Fort Sentinel, 2 Survival, 3 Night Hunt, 4 Extraction, 5 Last Stand, 6 Hardcore, 7 Sandbox, 8 Free Roam.',
          pack: 'Pack. Left and right change page, up and down select a card, Space activates, I resumes.',
          inventory: 'Map and weapons. Numbers 1 through 5 equip weapons. Tab resumes.',
          pause: 'Paused. D to change difficulty. Enter to resume. Backspace for menu.',
          playing: 'Playing. Escape to pause. F1 toggles on-foot tips.',
          win: 'Expedition complete.',
          lost: 'Expedition ended. Press R to retry.',
        }[mode] || '';
      if (mode !== 'playing' && document.pointerLockElement) {
        mouseCaptured = false;
        document.exitPointerLock();
      }
      canvas.style.cursor = mode === 'playing' ? 'none' : 'default';
    }
  }
  function tick(now) {
    if (failed) return;
    if (fieldDesk?.opened) {
      requestAnimationFrame(tick);
      return;
    }
    try {
      const dt = prev ? (now - prev) / 1000 : 1 / 60;
      if (
        (!prev || mode === 'playing' || events.length || dt >= (mode === 'menu' ? 0.032 : 0.16)) &&
        (document.hasFocus() || events.length || !prev)
      ) {
        if (mode === 'playing' && !graphics.opened) graphics.step(dt);
        prev = now;
        flush(dt);
        fieldDesk?.update(now);
      }
      requestAnimationFrame(tick);
    } catch (err) {
      failure(err);
    }
  }
  async function loadIsland() {
    try {
      const response = await fetch('island.zip');
      if (!response.ok) throw Error('Island request failed');
      const total = Number(response.headers.get('content-length'));
      if (
        window.embeddedGame ||
        !response.body ||
        !Number.isSafeInteger(total) ||
        total <= 0 ||
        total > 128 * 1024 * 1024 ||
        response.headers.has('content-encoding')
      ) {
        return await response.arrayBuffer();
      }
      const data = new Uint8Array(total);
      const reader = response.body.getReader();
      let received = 0,
        previous = -1;
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        data.set(value, received);
        received += value.length;
        const percent = Math.floor((received * 100) / total);
        if (!failed && previous !== percent) {
          progress(0.08 + percent * 0.0046, 'Downloading the island… ' + percent + '%');
          previous = percent;
        }
      }
      if (received !== total) throw Error('Incomplete island');
      if (!failed) progress(0.54, 'Starting the engine…');
      return data.buffer;
    } catch (cause) {
      throw Error('Island download failed', { cause });
    }
  }

  async function load() {
    canvas.addEventListener('webglcontextlost', (e) => {
      e.preventDefault();
      failure(Error('Lost graphics context'));
    });
    progress(0.08, 'Loading the island…');
    await paint();
    const [archive, py] = await Promise.all([
      loadIsland(),
      loadPyodide({ indexURL: new URL('lib/', location.href).href }).then(async (runtime) => {
        await runtime.loadPackage(['numpy', 'Pillow']);
        return runtime;
      }),
      crossAudio.init(),
    ]);
    progress(0.58, 'Preparing the quarry and jungle…');
    await paint();
    py.unpackArchive(archive, 'zip');
    py.runPython(
      "import os; os.environ['PRIMAL_RES']='" + width + "'; import sim, survivor, species",
    );
    progress(0.72, 'Preparing lighting and shadows…');
    await paint();
    py.runPython('import renderer');
    progress(0.91, 'Starting the hunt…');
    await paint();
    py.runPython('import browser');
    const module = py.globals.get('browser');
    frame = module.frame;
    dispatch = module.dispatch;
    if (options.has('qa')) window.crossTest = py;
    graphics = setupGraphics(width, module.graphics, () => {
      if (failed) return false;
      if (mode === 'playing') {
        events.push(['unlock']);
        activate(false);
      }
      return mode === 'pause' || mode === 'menu';
    });
    flush(1 / 60);
    progress(1, 'Ready');
    await paint();
    listen(module);
    loading.hidden = true;
    loading.setAttribute('aria-hidden', 'true');
    canvas.focus({ preventScroll: true });
    requestAnimationFrame(tick);
  }
  load().catch(failure);
})();
