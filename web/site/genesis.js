// The desk pauses simulation without replacing the original game menus.
function setupGenesis(module, mode, graphics, focus, fail) {
  const get = (id) => document.getElementById(id),
    dialog = get('field'),
    body = dialog.querySelector('.body'),
    tabs = dialog.querySelector('nav'),
    result = dialog.querySelector('output'),
    canvas = get('game');
  const labels = [
    'Launch',
    'Atlas',
    'Fleet',
    'Garage',
    'Wildlife',
    'Armoury',
    'Tools',
    'Squad',
    'Camp',
    'Events',
    'Research',
    'Factions',
    'Workshop',
    'Saves',
  ];
  const hints = [
    '12 chapters, five endings. Rescue a crew and uncover the island’s secret.',
    'Explore 21 destinations. Unlimited equipment and vehicle drops.',
    'Get a troop carrier through the city under pursuit.',
    'Take off and fly north through a storm.',
    'Restore both relays before time runs out.',
    'Record five different species using E.',
    'Hunt as a Utahraptor. Get close and bite with E.',
    'Survive a hundred 45-second days. Watch hunger and thirst.',
    'Cross the volcanic highlands in three minutes.',
    'Local beta. Find three beacons together in tabs of this browser.',
    'The Last Signal. Survive a plane crash, save your crew and choose between five endings.',
    'A thousand 45-second days. Build a farm, secure water and save between sessions.',
    'Build a powered settlement in Redwood Valley and keep the raiders out.',
    'Hunt with a bow and blade for three days in the Lost World.',
    'Grow from a juvenile to an apex hunter. Take ten prey to mature.',
    'Take a submarine into the trenches and recover three lost recordings.',
    'Get out of Eclipse City with the hospital survivors in four minutes.',
    'One life. Cross the frozen highlands on foot. No saves or equipment drops.',
    'Team up across tabs. Share beacons, camp structures and the hunt.',
  ];
  const tag = (parent, name, txt, cls) => {
    const t = document.createElement(name);
    if (txt) t.textContent = txt;
    if (cls) t.className = cls;
    parent.append(t);
    return t;
  };
  const invoke = (...a) => module.command(JSON.stringify(a));
  let tab = 0,
    state = {},
    level = 2,
    tuning = {
      peaceful: false,
      permadeath: false,
      ammo: false,
      hardcore: false,
      friendly: false,
      animals: 100,
      supplies: 100,
    },
    channel,
    lastSync = 0,
    peers = new Map(),
    lastMode = '',
    lastRead = 0;
  const read = () => (state = JSON.parse(module.panel()));
  function action(key, i) {
    try {
      const msg = key === 'launch' ? invoke(key, i, level, tuning) : invoke(key, i, level);
      read();
      result.textContent = msg;
      if (key === 'loadworld' && !msg.startsWith('Find')) {
        tab = 0;
        close();
        return;
      }
      if (key === 'retry2' && msg === 'Chapter restarted') {
        close();
        return;
      }
      if (/^(Unavailable|Use the campaign|Surface first|Requires |No radio)/.test(msg)) return;
      if (
        /^(Need |Find |Build on|Unavailable in|Use the campaign|Surface first|Break free|Board |Use grapple|Start a human|Extinction has|64 structures)/.test(
          msg,
        )
      )
        return;
      if (
        [
          'launch',
          'resume',
          'vehicle',
          'drop',
          'checkpoint',
          'gear',
          'event',
          'spawn',
          'gun',
          'build',
          'incident',
        ].includes(key)
      ) {
        tab = key === 'launch' || key === 'resume' ? 0 : tab;
        close();
      } else if (key === 'outfit' && i === 8) close();
      else show();
    } catch (e) {
      dialog.close();
      fail(e);
    }
  }
  function button(box, name, fn, sub, cls) {
    const b = tag(box, 'button', name, cls);
    b.type = 'button';
    if (sub) tag(b, 'span', sub);
    b.onclick = fn;
    return b;
  }
  const difficulty = get('difficulty-button');
  const picker = get('difficulty-panel');
  const ranks = read().levels.slice(1);
  const preference = 'primal-territory-difficulty-v1';
  let preferred = 2;
  try {
    const saved = Number(localStorage.getItem(preference));
    if (Number.isInteger(saved) && saved >= 1 && saved <= ranks.length) preferred = saved;
  } catch {}
  function syncDifficulty() {
    const current = mode() === 'pause' ? invoke('pauseDifficulty') : preferred;
    difficulty.querySelector('strong').textContent = current ? ranks[current - 1] : 'Peaceful';
    return current;
  }
  function chooseDifficulty(rank, remember = true) {
    preferred = level = rank;
    tuning.peaceful = false;
    invoke('launchDifficulty', rank);
    syncDifficulty();
    if (remember) {
      try {
        localStorage.setItem(preference, String(rank));
      } catch {}
    }
  }
  chooseDifficulty(preferred, false);
  const descriptions = [
    'Balanced hunts and standard supplies',
    'Faster reactions and fewer supplies',
    'Relentless packs and scarce supplies',
    'Near-instant reactions and the longest hunts',
  ];
  const choices = ranks.map((name, i) => {
    const option = button(get('difficulty-options'), name, () => {
      if (mode() === 'pause') invoke('pauseDifficulty', i + 1);
      chooseDifficulty(i + 1);
      picker.close();
      canvas.focus({ preventScroll: true });
    });
    tag(option, 'small', 2 ** (i + 1) + '× threat  ·  ' + descriptions[i]);
    return option;
  });
  function openDifficulty() {
    if (!['menu', 'pause'].includes(mode()) || graphics() || dialog.open || picker.open) return;
    const current = syncDifficulty();
    get('difficulty-title').textContent = mode() === 'pause' ? 'Change difficulty' : 'Difficulty';
    choices.forEach((option, i) => option.setAttribute('aria-pressed', String(current === i + 1)));
    picker.showModal();
    choices[(current || preferred) - 1].focus();
  }
  difficulty.onclick = openDifficulty;
  get('difficulty-close').onclick = () => picker.close();

  function show() {
    const s = state;
    tabs.replaceChildren();
    body.replaceChildren();
    get('field-title').textContent = s.mode
      ? s.mode.toUpperCase() + '   /   ' + labels[tab].toUpperCase()
      : 'EXTINCTION';
    labels.forEach((v, i) => {
      let b = button(tabs, v, () => {
        tab = i;
        dialog.scrollTop = body.scrollTop = 0;
        result.textContent = '';
        show();
        tabs.children[i].focus();
      });
      b.setAttribute('aria-pressed', String(tab === i));
      b.disabled = !s.mode && i !== 0 && i !== 13;
    });
    const bar = tag(body, 'div', '', 'bar');
    const note = (txt) => tag(bar, 'p', txt);
    const grid = (parent = body, extra = '') => tag(parent, 'div', '', 'grid ' + extra);
    dialog.querySelector('footer p').textContent = s.mode
      ? s.levels[s.level] +
        '    /    ' +
        s.scrap +
        ' scrap    •    ' +
        s.objective.join('    /    ')
      : 'Starting a mode replaces the current run. Genesis has its own chapter save.';
    if (tab === 0) {
      note(
        s.mode
          ? 'Continue your run with Esc or choose a new start.'
          : 'Choose your difficulty and start a run. Open F3 again in the field for equipment, transport and the atlas.',
      );
      const label = tag(bar, 'label', 'Difficulty   '),
        sel = tag(label, 'select');
      s.levels.slice(1).forEach((x) => tag(sel, 'option', x));
      sel.selectedIndex = level - 1;
      const tweaks = tag(body, 'details', '', 'custom');
      const line = tag(tweaks, 'summary');
      const refresh = () => {
        const choices = [
          'Balanced hunt',
          'Persistent pursuit',
          'Relentless packs',
          'Maximum pressure',
        ];
        const info = tuning.peaceful
          ? 'Peaceful wildlife'
          : choices[level - 1] + '   /   ' + 2 ** level + '× threat';
        line.textContent =
          'Customize next run     •     ' + info + (tuning.permadeath ? '   /   One life' : '');
      };
      const opts = tag(tweaks, 'div', '', 'custom-options');
      const checks = [
        ['peaceful', 'Peaceful wildlife'],
        ['permadeath', 'Permadeath'],
        ['ammo', 'Unlimited ammo'],
        ['friendly', 'Squad friendly fire'],
        ['hardcore', 'Hardcore survival'],
      ];
      for (const [k, title] of checks) {
        const label = tag(opts, 'label');
        const input = tag(label, 'input');
        input.type = 'checkbox';
        input.id = 'option-' + k;
        input.checked = tuning[k];
        tag(label, 'span', title);
        input.onchange = () => {
          tuning[k] = input.checked;
          refresh();
        };
      }
      for (const [k, title] of [
        ['animals', 'Animal population'],
        ['supplies', 'Supplies'],
      ]) {
        const row = tag(tweaks, 'label', '', 'slider');
        tag(row, 'span', title);
        const range = tag(row, 'input');
        range.type = 'range';
        range.min = 50;
        range.max = 150;
        range.step = 10;
        range.value = tuning[k];
        range.id = 'option-' + k;
        const val = tag(row, 'span', tuning[k] + '%');
        range.oninput = () => {
          tuning[k] = +range.value;
          val.textContent = tuning[k] + '%';
        };
      }
      tag(
        tweaks,
        'p',
        'Permadeath disables saving. Hardcore increases hunger, thirst and fuel use. Ironman always uses one life, hostile wildlife and limited ammo.',
      );
      refresh();
      sel.onchange = () => {
        chooseDifficulty(sel.selectedIndex + 1);
        get('option-peaceful').checked = false;
        refresh();
      };
      const cards = grid(body, 'launch');
      const newModes = grid(body, 'launch secondary');
      tag(newModes, 'h3', 'Extinction    /    Field operations');
      const classic = grid(body, 'launch secondary');
      tag(classic, 'h3', 'Original expeditions');
      for (const i of [0, 10, 1, 11, 12, 13, 14, 15, 16, 17, 18, 2, 3, 4, 5, 6, 7, 8, 9]) {
        const box = [0, 10, 1].includes(i) ? cards : i > 10 ? newModes : classic;
        button(
          box,
          s.modes[i],
          () => action('launch', i),
          hints[i],
          i === 0 ? 'primary' : i === 10 ? 'signal' : '',
        );
      }
      if (s.slots[3])
        button(
          cards,
          'Continue The Last Signal',
          () => action('loadworld', 3),
          s.slots[3],
          'selected',
        );
      if (s.mode === 'Genesis II' && !s.tuning.permadeath)
        button(
          cards,
          'Restart chapter',
          () => action('retry2', 0),
          'Restore supplies and crew from the chapter start.',
        );
      if (s.save)
        button(
          cards,
          'Resume Genesis',
          () => action('resume', 0),
          'Continue at chapter ' + s.save,
          'selected',
        );
      if (s.mode === 'Genesis' && !s.tuning.permadeath)
        button(
          cards,
          'Restart chapter',
          () => action('checkpoint', 0),
          'Return to the mission start.',
        );
      return;
    }
    if (tab === 13) {
      note(
        'Three local world slots. Genesis II restarts the saved chapter. Legacy Genesis keeps its own checkpoint.',
      );
      const slots = grid(body, 'slots');
      s.slots.forEach((label, i) => {
        const tile = tag(slots, 'section', '', 'slot');
        tag(tile, 'small', i === 3 ? 'AUTO   /   GENESIS II' : 'WORLD   /   0' + (i + 1));
        tag(tile, 'h3', label || 'Empty');
        const load = button(tile, 'Load', () => action('loadworld', i));
        load.disabled = !label;
        if (
          i !== 3 &&
          ['Expedition', ...s.modes.slice(10, 17)].includes(s.mode) &&
          !s.tuning.permadeath
        ) {
          let armed = false;
          const save = button(
            tile,
            label ? 'Replace' : 'Save here',
            () => {
              if (label && !armed) {
                armed = true;
                save.textContent = 'Confirm overwrite';
                return;
              }
              action('saveworld', i);
            },
            '',
            'selected',
          );
        }
      });
      return;
    }
    tag(bar, 'small', s.scrap + ' scrap');
    if (tab === 1) {
      note('Select a landing zone. You are the white dot. Gold marks your objective.');
      const wrap = tag(body, 'div', '', 'atlas');
      const ns = 'http://www.w3.org/2000/svg',
        svg = document.createElementNS(ns, 'svg');
      svg.setAttribute('viewBox', '-2220 -2220 4440 4440');
      wrap.append(svg);
      function shape(kind, attrs) {
        const n = document.createElementNS(ns, kind);
        for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
        svg.append(n);
        return n;
      }
      const dot = (cx, cy, r, fill) => shape('circle', { cx, cy, r, fill });
      for (const [x, z] of [
        [0, 0],
        [0, -870],
        [870, 0],
        [0, 870],
        [-870, 0],
        ...s.regions.slice(13).map((v) => v.slice(0, 2)),
      ]) {
        dot(x, z, 395, '#375748');
        dot(x, z, 326, '#2c463b');
        dot(x, z, 235, '#263e35');
      }
      const box = grid(wrap);
      s.regions.forEach(([x, z, name], i) => {
        dot(x, z, 94, '#101d16');
        shape('text', {
          x,
          y: z + 29,
          'text-anchor': 'middle',
          'font-size': 118,
          'font-weight': 'bold',
          fill: '#ffcf71',
        }).textContent = i + 1;
        button(
          box,
          i + 1 + '  ' + name,
          () => action('drop', i),
          Math.round(Math.hypot(s.loc[0] - x, s.loc[1] - z)) + ' m',
        );
      });
      if (s.goal) dot(...s.goal, 38, '#ffbc39');
      dot(...s.loc, 28, 'white');
      return;
    }
    const [key, data, info, desc] = {
      2: [
        'vehicle',
        s.vehicles,
        'Planes deploy on the runway. W / S throttle, X / Z climb or dive, A / D bank, Y gear, P nose view, U bail out.',
        [
          'Short takeoff',
          'Water landings',
          'Heavy lift',
          'Automatic fire',
          'Heals occupants',
          'Reinforced',
          'Reinforced',
          'Off-road',
          'Land and water',
          'River launch',
          'River launch',
          'Impact bucket',
          'Airport railway • U walk • Y horn',
          'Y  Cannon',
          'Rough terrain',
          'Z / X  Dive or rise • Y  Sonar',
          'Y  Cast net',
          'Y  Cook',
          '3 scrap • Y  Scooter',
        ],
      ],
      3: [
        'mod',
        s.mods,
        'Stop your vehicle to fit parts. Each upgrade costs 3 scrap.',
        [
          'Block raptor grabs',
          'Less damage, lower speed',
          'Resist punctures',
          'Sharper turns',
          'More speed',
          'Longer range',
          'Extra lights',
          'Track targets',
          'Automatic fire',
        ],
      ],
      4: [
        'spawn',
        s.wildlife,
        'Release animals ahead of you. Choose Peaceful to disable predator attacks.',
        [
          'Heavy ram',
          'Pack ambush',
          'Territorial',
          'River hunter',
          'Headbutt',
          'Tracks wounds',
          'Fleeing herd',
          'Pursuit',
          'Aerial attack',
          'Water ambush',
          'Resists flares',
          'Fast pursuit in water',
          'Crushing bite',
          'Heavy hull strike',
          'Road interception',
        ],
      ],
      5: [
        'gun',
        s.guns,
        'Find marked crates or spend 4 scrap per weapon. Use I for the original arsenal.',
        [
          '78 rounds',
          'Area damage',
          'Ground fire',
          'Blast radius',
          '125 rounds',
          'Pins targets',
          'Long sedation',
          'K to detonate',
          'Heavy rounds',
        ],
      ],
      6: [
        'gear',
        s.gear,
        'Visors toggle on and off. Other tools cost 1 scrap.',
        [
          'Green filter',
          'Heat markers',
          '16 s overhead view',
          'Throw a lure',
          'Track nearby animals',
          'Absorb damage',
          'Pull forward',
          'Restore vehicle',
          'Restore stamina',
        ],
      ],
      7: [
        'crew',
        s.crew,
        'Recruit for 4 scrap. Stay near your squad. Use E near a wounded companion with a bandage to stabilise them.',
        [
          'Healing',
          'Vehicle repair',
          'Cover fire',
          'Flight efficiency',
          'Track wildlife',
          'Repair structures',
          'Threat detection',
        ],
      ],
      8: [
        'build',
        s.build,
        'Place a structure four metres ahead on foot for 3 scrap. A generator powers equipment within 27 m.',
        [
          'Blocks predators',
          'Needs power',
          'Power supply',
          'Powered scan',
          'Powered defence',
          'Powered healing',
          'Powered repairs',
          'Food and ammo',
          'Powered light',
          'Damages attackers',
          'Calls supply drops',
          'Modular foundation',
          'Shelter',
          'E  Open with power',
          'E  Cross span',
          'Powers equipment',
          'Produces food',
          'Powered water supply',
          'Powered repair bay',
          'E  Cross span',
          'E  Call helicopter',
          'E  Shelter from storms',
          'Contain animals',
          'Low cover',
          'Single-use trap',
        ],
      ],
      9: [
        'event',
        s.events,
        'Trigger a nearby encounter or let the island choose one as you play.',
        [],
      ],
      10: [
        'biology',
        s.services,
        s.biology,
        [
          '2 scrap • 25 m',
          'Approach within 6 m',
          'Monitor animal',
          'Sedate a compatible animal',
          '3 scrap • 20 s',
          'Feed every 8 s',
          'Toggle sentry duty',
          'Adult • Bond 3',
          'Return to the wild',
        ],
      ],
      11: [
        'faction',
        s.factions,
        s.faction + '    /    ' + s.citizens[0] + ' workers    •    ' + s.citizens[1] + ' guards',
        [
          'Food, water, ammo • 2',
          'Make peace • 5',
          'Defence • 4',
          'Hostile checkpoint',
          'Earn scrap • 4',
          'Call a patrol • 2',
          'Hold or follow',
          'Within 25 m • 3',
        ],
      ],
      12: [
        'outfit',
        s.outfit,
        'P switches camera. Fit parts for 2 scrap, switch ammunition for 1, or inspect your weapon.',
        [
          'Long sights',
          'Quieter shots',
          'Larger capacity',
          'V  Melee',
          'Factory rounds',
          'Damage +32% • more kick',
          'Quiet • less power',
          'Marks animals',
          'Four seconds',
          'Arcing arrows',
          'Stops one attacker',
          'Lure hunters',
        ],
      ],
    }[tab];
    note(s.mode === 'Expedition' ? info + ' Free in Expedition.' : info);
    const box = grid();
    data.forEach((name, i) => {
      let sub = desc[i],
        own = false;
      if (key === 'mod' && s.parts.includes(name)) {
        own = true;
        sub = 'Installed';
      }
      if (key === 'gun' && s.gun.includes(i)) {
        own = true;
        sub = 'Equip';
      }
      if (key === 'gear' && i < 2 && s.vision === i + 1) {
        own = true;
        sub = 'Turn off';
      }
      if (key === 'crew') {
        const p = s.team.find((v) => v[0] === i);
        if (p) {
          own = true;
          sub = p[1] + ' HP';
        }
      }
      button(box, name, () => action(key, i), sub, own ? 'selected' : '');
    });
    if (tab === 3) {
      tag(body, 'h3', 'Water crossings   /   Recovery');
      const row = grid();
      const actions = [
        ['Intake snorkel', 'Deeper fording • 3 scrap'],
        ['Seal electrics', 'Delay flooding • 3 scrap'],
        ['Fit winch', 'Tow a vehicle • 3 scrap'],
        ['Call recovery truck', '5 scrap'],
        ['Tow vehicle', 'Nearest vehicle'],
        ['Drain & repair', '2 scrap'],
        ['Salvage wreck', 'Recover 4 scrap'],
      ];
      actions.forEach(([name, desc], i) => {
        const fitted = i < 3 && s.recovery[i];
        const actionButton = button(
          row,
          name,
          () => action('recovery', i),
          fitted ? 'Fitted' : desc,
          fitted ? 'selected' : '',
        );
        actionButton.disabled = fitted;
      });
    }
    if (tab === 9) {
      tag(body, 'h3', 'Regional emergencies');
      const row = grid();
      s.incidents.forEach((v, i) =>
        button(
          row,
          v,
          () => action('incident', i),
          [
            'Winds and poor visibility',
            'Fire and falling rock',
            'Surge and wreckage',
            'Blocks routes',
            'Power cut',
            'Moving herd',
            'Reach the beacon',
          ][i],
        ),
      );
    }
    if (tab === 11) {
      tag(body, 'h3', 'Standing');
      tag(
        body,
        'p',
        ['Containment', 'Scientists', 'Civilians', 'Mercenaries', 'Poachers', 'Rogue lab']
          .map((v, i) => v + ' / ' + ['Hostile', 'Neutral', 'Friendly'][s.teams[i] + 1])
          .join('    •    '),
      );
    }
    if (tab === 10)
      tag(
        body,
        'p',
        'Sedate, approach, then collect an egg. Feed your hatchling three times. Ride at full size after 66 seconds.',
      );
    if (tab === 7)
      button(box, 'Hold / follow', () => action('guard', 0), 'Toggle squad orders', 'primary');
    if (tab === 4 && !['Genesis', 'Genesis II', 'Ironman', 'Prehistoric'].includes(s.mode))
      s.levels.forEach((v, j) =>
        button(
          box,
          v,
          () => action('difficulty', j),
          j ? 'Set difficulty' : 'Disable attacks',
          s.level === j ? 'selected' : '',
        ),
      );
  }
  function open() {
    if (graphics() || dialog.open || mode() === 'loading' || mode() === 'error') return;
    try {
      focus(true);
      invoke('freeze');
      read();
      if (!state.mode) {
        tab = 0;
        level = preferred;
      } else {
        level = state.level || 2;
        tuning = { ...state.tuning };
      }
      result.textContent = '';
      show();
      dialog.showModal();
      get('field-close').focus();
    } catch (e) {
      fail(e);
    }
  }
  function close() {
    if (dialog.open) {
      dialog.close();
      focus(false);
      if (mode() === 'pause' || mode() === 'menu') syncDifficulty();
      effects();
    }
  }
  get('field-open').onclick = open;
  get('field-close').onclick = close;
  dialog.addEventListener('cancel', (ev) => {
    ev.preventDefault();
    close();
  });
  for (const type of ['keydown', 'keyup'])
    window.addEventListener(
      type,
      (ev) => {
        if (picker.open) {
          ev.stopImmediatePropagation();
          if (type === 'keydown' && ['ArrowUp', 'ArrowDown'].includes(ev.code)) {
            ev.preventDefault();
            const i = choices.indexOf(document.activeElement);
            const next = i + (ev.code === 'ArrowUp' ? -1 : 1);
            choices[(next + choices.length) % choices.length].focus();
          }
          return;
        }
        if ((mode() === 'menu' || mode() === 'pause') && !graphics() && !dialog.open) {
          if (ev.code === 'KeyD' && !ev.ctrlKey && !ev.altKey && !ev.metaKey) {
            ev.stopImmediatePropagation();
            if (type === 'keydown' && !ev.repeat) openDifficulty();
            return;
          }
          if (
            ev.code === 'Tab' ||
            (ev.target instanceof HTMLButtonElement && ['Enter', 'Space'].includes(ev.code))
          ) {
            ev.stopImmediatePropagation();
            return;
          }
        }
        if (ev.code === 'F3' || ev.code === 'Backquote' || (ev.code === 'Escape' && dialog.open)) {
          ev.stopImmediatePropagation();
          ev.preventDefault();
          if (type === 'keydown' && !ev.repeat) (dialog.open ? close : open)();
        } else if (dialog.open) ev.stopImmediatePropagation();
      },
      true,
    );
  let team;
  const squad = new Map();
  function exchange(send) {
    if (!team) return;
    const now = performance.now();
    const packets = [];
    for (const [key, p] of squad) {
      if (now - p.at > 5000) {
        squad.delete(key);
        continue;
      }
      packets.push({ ...p.frame, player: String(key), lead: key < id });
    }
    const data = invoke('team', packets);
    if (data && send) team.postMessage([id, JSON.parse(data), document.hasFocus()]);
  }
  function effects() {
    if (state.mode === 'Multiplayer' && !team && typeof BroadcastChannel === 'function') {
      team = new BroadcastChannel('lost-extinction-squad-2');
      team.onmessage = ({ data }) => {
        if (!Array.isArray(data) || !Number.isFinite(data[0]) || !team) return;
        const [key, frame, active] = data;
        if (
          !frame ||
          !['flags', 'wild', 'built', 'guards', 'pos'].every((n) => Array.isArray(frame[n]))
        )
          return;
        if (!squad.has(key) && squad.size >= 3) return;
        squad.set(key, { frame, at: performance.now() });
        if (!document.hasFocus() && active) exchange(true);
      };
    } else if (team && state.mode !== 'Multiplayer') {
      exchange(true);
      team.close();
      team = null;
      squad.clear();
    }
    canvas.dataset.optic = state.vision || 0;
    if (state.mode !== 'Co-op' && channel) {
      // The last beacon ends the round before the next periodic sync.
      if (state.completedSquad) channel.postMessage([id, state.completedSquad, 3, null]);
      channel.close();
      channel = null;
      peers.clear();
    }
    if (state.mode === 'Co-op' && !channel && typeof BroadcastChannel === 'function') {
      try {
        channel = new BroadcastChannel('primal-expedition-v1');
      } catch {
        return;
      }
      channel.onmessage = ({ data }) => {
        if (!Array.isArray(data) || data.length !== 4) return;
        const [id, pos, n, shot] = data;
        const valid = (v, length) =>
          Array.isArray(v) &&
          v.length === length &&
          v.every((x) => Number.isFinite(x) && Math.abs(x) < 1e6);
        if (
          !Number.isFinite(id) ||
          !valid(pos, 4) ||
          !Number.isInteger(n) ||
          n < 0 ||
          n > 3 ||
          (!peers.has(id) && peers.size >= 3)
        )
          return;
        const prior = peers.get(id);
        const hit = valid(shot, 3) && shot[2] !== prior?.serial;
        peers.set(id, {
          pos,
          n,
          shot: hit ? shot.slice(0, 2) : prior?.shot,
          serial: hit ? shot[2] : prior?.serial,
          time: performance.now(),
        });
      };
    }
  }
  const id = Math.random();
  return {
    syncDifficulty,
    get opened() {
      return dialog.open || picker.open;
    },
    update(now) {
      if (lastMode !== mode() || (state.vision && now - lastRead > 1000)) {
        lastMode = mode();
        lastRead = now;
        read();
        effects();
      }
      if (team && now - lastSync > 125) {
        lastSync = now;
        exchange(true);
      }
      if (channel && now - lastSync > 120) {
        lastSync = now;
        const other = [];
        for (const [id, p] of peers) {
          if (now - p.time > 4000) {
            peers.delete(id);
            continue;
          }
          other.push([p.pos, p.n, p.shot || null]);
          p.shot = null;
        }
        const data = invoke('sync', other);
        if (data) channel.postMessage([id, ...JSON.parse(data)]);
      }
    },
  };
}
