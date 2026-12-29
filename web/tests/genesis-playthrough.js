// Run with node web/tests/genesis-playthrough.js /path/to/game.html /new/evidence/directory [route]
// A fresh, offline profile. No injected inputs inside the game, time scaling,
// checkpoint jumps, fast travel or state edits. Read-only telemetry steers the
// keyboard/mouse and records evidence. Wildlife and frame pacing can vary.
const { chromium } = require('playwright-core'),
  fs = require('fs'),
  path = require('path'),
  { pathToFileURL } = require('url');
// Only J choices differ. All other interactions use E, including the boat
// and the two perimeter defences. Ending names come from the in-game result.
const routes = new Map([
  ['dawn', ['Second dawn', []]],
  ['lone', ['Lone survivor', [11]]],
  ['rescue', ['The rescue', [3, 5]]],
  ['whistle', ['Whistleblower', [8]]],
  ['containment', ['Containment', [3, 5, 7, 8, 11]]],
]);
const route = process.argv[4] || 'dawn';
if (!routes.has(route)) throw Error('Unknown route ' + route);
const [expected, alternatives] = routes.get(route);
const dir = path.resolve(process.argv[3] || 'genesis-run');
fs.mkdirSync(dir, { recursive: true });
const log = (...args) => {
  const s = args.join(' ');
  fs.appendFileSync(dir + '/story.log', s + '\n');
  console.log(s);
};
const time = () => Date.now(),
  start = time(),
  wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const b = await chromium.launch({
    channel: 'chrome',
    headless: true,
    args: [
      '--enable-webgl',
      '--ignore-gpu-blocklist',
      '--disable-background-timer-throttling',
      '--disable-renderer-backgrounding',
      '--disable-backgrounding-occluded-windows',
    ],
  });
  try {
    const ctx = await b.newContext({ viewport: { width: 1280, height: 720 }, offline: true });
    const p = await ctx.newPage(),
      k = p.keyboard,
      m = p.mouse;
    p.setDefaultTimeout(5500);
    p.on('pageerror', (e) => log('ERROR', e.stack));
    p.on('console', (v) => {
      if (['error', 'warning'].includes(v.type())) log(v.type(), v.text().slice(0, 2500));
    });
    p.on('crash', () => log('CRASH'));
    await p.goto(pathToFileURL(path.resolve(process.argv[2])).href + '?qa');
    await p.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 80000 });
    const snapshot = async (name) => {
      await p.screenshot({ path: dir + '/' + name + '.jpg', quality: 88, timeout: 15000 });
    };
    const observe = async () =>
      JSON.parse(
        await p.evaluate(() =>
          crossTest.runPython(
            `(lambda G: (lambda g,e,c: browser.json.dumps(dict(mode=G.mode,result=g.result,t=round(g.t,2),i=e.step+1 if e else 0,run=e.mode if e else '',ending=e.ending if e else '',level=e.level if e else -1,x=round(float(g.x),2),y=round(float(g.floor),2),z=round(float(g.z),2),yaw=round(float(g.pan),3),pitch=round(float(g.elev),3),hp=round(g.hp,1),st=round(g.stamina,2),ride=c.name if c else '',hull=round(c.health,1) if c else 0,speed=round(c.speed,2) if c else 0,alt=round(c.altitude,2) if c else 0,driver=round(c.yaw,3) if c else 0,raider=g.raider.mode if g.raider else '',captured=bool(g.captured),pin=bool(g.pinned),overturn=bool(g.overturn),aim=round(g.aim_blend,2),weapon=g.weapon_name(g.weapon),shots=g.shots,ammo=g.rounds[g.weapon],flaring=bool(g.active),scrap=g.kit['Scrap'],hold=round(max(0,e.hold-g.t),1) if e else 0,goal=e.goal if e else None,msg=e.message if e and e.until>g.t else '',alert=g.alert if g.alert_until>g.t else '',crew=[[m[0],m[3]] for m in e.people] if e else [],choices=e.choices if e else {},boss=[round(e.boss.x,2),round(e.boss.y,2),round(e.boss.z,2),e.boss.hp] if e and e.step==9 and e.boss else None,mods=list(getattr(c,'mods',[])),armour=e.armour if e else 0,gl=G.r.ctx.error)))(G.g,getattr(G.g,'exp',None),G.g.ride))(browser.game)`,
          ),
        ),
      );
    let prevT = -1,
      tickAt = time();
    let held = new Set(),
      last = 0,
      ss = 0,
      count = 0,
      mx = 640,
      my = 360;
    const record = (key, data) =>
      fs.appendFileSync(dir + '/inputs.jsonl', JSON.stringify([time() - start, key, data]) + '\n');
    const key = async (v) => {
      record('press', v);
      await k.press(v);
    };
    const keys = async (...ns) => {
      for (const v of held)
        if (!ns.includes(v)) {
          record('release', v);
          await k.up(v);
        }
      for (const v of ns)
        if (!held.has(v)) {
          record('down', v);
          await k.down(v);
        }
      held = new Set(ns);
    };
    const pick = async (v) => {
      record('choose', v);
      await p.locator('#field button').filter({ hasText: v }).first().click();
    };
    const inDesk = () => p.locator('#field').evaluate((d) => d.open);
    const desk = async (...names) => {
      await keys();
      if (!(await inDesk())) await key('F3');
      for (const v of names) await pick(v);
      await wait(120);
    };
    const close = async () => {
      if (await inDesk()) await key('Escape');
      await wait(130);
    };
    const note = (q) =>
      [
        q.i,
        q.t,
        q.mode,
        '@',
        q.x,
        q.z,
        q.hp + 'hp',
        q.ride,
        q.ride ? q.hull + '%' : '',
        q.raider,
        q.msg,
        q.alert,
      ].join(' ');
    const read = async () => {
      const q = await observe();
      if (prevT !== q.t) {
        prevT = q.t;
        tickAt = time();
      } else if (!(await inDesk()) && q.mode === 'playing' && time() - tickAt > 12000) {
        tickAt = time();
        throw Error('Frozen clock');
      }
      record('telemetry', q);
      if (q.gl !== 'GL_NO_ERROR' || q.mode == 'error') throw Error(q.gl);
      if (q.run !== 'Genesis' || q.level !== 2) throw Error('Unexpected campaign or difficulty');
      if (q.i !== last) {
        if (q.i !== last + 1 || q.level !== 2)
          throw Error('Chapter sequence ' + last + ' -> ' + q.i);
        last = q.i;
        log('Chapter', note(q));
        ss = 0;
      }
      if (q.t - ss >= 3.1 && q.mode == 'playing' && process.env.FAST !== '1') {
        ss = q.t;
        await snapshot('play-' + String(++count).padStart(3, '0') + '-ch' + q.i);
      }
      return q;
    };

    const wrap = (v) => Math.atan2(Math.sin(v), Math.cos(v));
    const move = async (dx, dy) => {
      mx += Math.round(dx);
      my += Math.round(dy);
      record('mouse', [mx, my]);
      await m.move(mx, my);
    };
    const walk = async (x, z, r = 0.92, slow = false) => {
      const q = await read();
      let since = q.t,
        prog = q.t,
        best = 1e5;
      while (1) {
        let a = await read();
        if (a.i !== q.i || a.result || a.ride || a.mode !== 'playing')
          throw Error('state change ' + note(a));
        const d = Math.hypot(x - a.x, z - a.z);
        if (d < r) break;
        if (d < best - 0.11) {
          best = d;
          prog = a.t;
        }
        if (a.t - prog > 5 || a.t - since > 63)
          throw Error('walk stuck ' + note(a) + ' toward ' + x + ' ' + z);
        const ang = wrap(Math.atan2(x - a.x, a.z - z) - a.yaw);
        let v = [];
        if (Math.cos(ang) > 0.39) v.push('w');
        if (Math.cos(ang) < -0.39) v.push('s');
        if (Math.sin(ang) > 0.39) v.push('d');
        if (Math.sin(ang) < -0.39) v.push('a');
        if (d > 2.1 && !slow) v.push('Shift');
        await keys(...v);
        if (a.pin) await key('v');
        if (a.hp < 56 && !a.captured) await key('b');
        await wait(d > 4 ? 118 : 48);
      }
      await keys();
      await wait(100);
    };
    const go = async (i) => {
      const choice = alternatives.includes(i) ? 'j' : 'e';
      let q = await read();
      if (q.i !== i) throw Error('unexpected ' + note(q));
      log('Objective', note(q));
      await snapshot('objective-' + i);
      await key(choice);
      await wait(150);
      let a = await read();
      if (a.i !== i + 1 && !a.hold) throw Error('interact failed ' + note(a));
    };
    const defend = async (i) => {
      let q = await read(),
        starting = q.t,
        nextFlare = q.t + 1,
        burst = q.t + 2,
        smoke = q.t + 7;
      while (q.i === i && q.mode === 'playing' && !q.result && q.t < starting + 31) {
        if (q.pin) {
          await key('v');
          await key('v');
        }
        if (q.hp < 62) await key('b');
        if (q.t > nextFlare && !q.flaring) {
          await key('q');
          nextFlare = q.t + 6;
        }
        if (q.t > smoke) {
          await key('g');
          smoke = q.t + 12;
        }
        if (q.t > burst && q.t < starting + 16) {
          await m.down();
          record('click', 'burst');
          await wait(560);
          await m.up();
          burst = q.t + 4.3;
        }
        await wait(163);
        q = await read();
      }
      log('Defence', note(q), q.shots);
      if (q.i !== i + 1) throw Error('Failed defence');
    };
    await m.move(mx, my);
    await snapshot('menu');
    {
      await desk();
      await snapshot('launch');
      await pick('Genesis');
      await wait(520);
      await snapshot('opening');
      log(JSON.stringify(await read()));
      await walk(843, -174, 1);
      await walk(838, -176, 0.68);
      await walk(838, -183.1, 0.88);
      await go(1);
    }
    {
      await desk('Garage', 'Cage', 'Less damage', 'Tyres', 'Turbo', 'Roof gun');
      await snapshot('garage');
      await close();
      await keys('w', 'Shift');
      let f = -100;
      let start = (await read()).t;
      while (true) {
        let q = await read();
        if (q.i !== 2 || !q.ride || q.result || q.t > start + 42) throw Error(note(q));
        if (q.z > 127) await keys('w');
        if (Math.abs(q.z - 147) < 5.7) {
          log('convoy finish', note(q));
          await key('e');
          await keys();
          await wait(200);
          break;
        }
        if (q.z > 155) {
          await keys('s');
        }
        if (q.raider === 'clutch') await key('v');
        if (q.t - f >= 6 && q.z < 113) {
          await key('g');
          f = q.t;
        }
        if (q.hull < 38) {
          await desk('Tools', 'Field repair');
          await keys('w', 'Shift');
        }
        await wait(60);
      }
    }
    {
      await desk('Tools', 'Body armour');
      await walk(872, 244, 0.77);
      await walk(898, 244);
      await walk(901, 232);
      await walk(902, 228, 0.68);
      await walk(902, 219, 0.93);
      await go(3);
      await keys('w');
      let ts = (await read()).t;
      while (true) {
        let q = await read();
        if (!q.ride || q.t - ts > 10) throw Error(note(q));
        if (q.z < 702) {
          await key('e');
          await keys();
          break;
        }
        await wait(70);
      }
      await wait(205);
      log(note(await read()));
    }
    {
      await desk('Squad', 'Medic');
      await desk('Tools', 'Body armour');
      await walk(-2, 881);
      await walk(-14, 868);
      await walk(-28, 864);
      await walk(-32, 862, 0.6);
      await walk(-32, 853);
      await go(5);
    }
    {
      await desk('Armoury', 'LMG');
      await desk('Tools', 'Night vision');
      await walk(-870, 14);
      await desk('Camp', 'Generator');
      await walk(-867.4, 9);
      await walk(-869.7, 1);
      await desk('Camp', 'Sentry gun');
      await go(6);
      await defend(6);
    }
    {
      await desk('Tools', 'Night vision');
      await walk(-14, 1104);
      // Approach the nest within tagging range. Avoid circling the stones
      // to reach an exact point when the camera turns during a long frame.
      await walk(-17, 1088, 2.35);
      await go(7);
      await walk(0, -1062);
      await go(8);
    }
    {
      await desk('Tools', 'Body armour');
      await walk(16, -844);
      await desk('Camp', 'Generator');
      await walk(28, -841);
      await desk('Camp', 'Sentry gun');
      await go(9);
      await defend(9);
    }
    {
      await desk('Armoury', 'Heavy tranquiliser');
      await move(0, 0);
      await wait(180);
      let q = await read(),
        next = 0,
        start = q.t;
      while (q.i === 10 && !q.result && q.t < start + 34) {
        let [x, y, z, h] = q.boss,
          d = Math.hypot(x - q.x, z - q.z);
        let targetYaw = Math.atan2(x - q.x, q.z - z) - Math.atan2(0.85, d);
        let targetPitch = Math.atan2(y + 3.15 - q.y - 1.05, d);
        if (d > 72 && q.t > start + 9) await keys('w', 'Shift');
        else await keys();
        await move(wrap(targetYaw - q.yaw) / 0.0044, (q.pitch - targetPitch) / 0.0039);
        if (!q.ammo) await key('r');
        if (q.t > next && q.ammo && d < 44 && Math.abs(q.pitch - targetPitch) < 0.045) {
          await snapshot('subject-' + q.shots);
          log('dart', q.t, q.yaw, q.pitch, d, h);
          await m.down();
          record('click', 'dart');
          await wait(160);
          await m.up();
          next = q.t + 1.65;
        }
        if (q.hp < 65) await key('b');
        await wait(113);
        q = await read();
      }
      await keys();
      if (q.i !== 11) throw Error('Boss ' + note(q));
    }
    {
      await desk('Tools', 'Body armour');
      await walk(870, 109, 1.6);
      await key('q');
      await walk(870, 48, 1.2);
      await key('g');
      await walk(870, -4, 1.8);
      await walk(882, -9);
      await walk(890, -16);
      await go(11);
    }
    {
      await close();
      await keys('w', 'x', 'Shift');
      let q = await read(),
        since = q.t,
        gear = false;
      while (!q.result && q.mode === 'playing' && q.t - since < 35) {
        if (q.i !== 12 || !q.ride) throw Error(note(q));
        if (!gear && q.alt > 19) {
          await key('y');
          gear = true;
        }
        if (q.alt > 40) await keys('w', 'Shift');
        await wait(100);
        q = await read();
      }
      await keys();
      await wait(1350);
      log('Final', JSON.stringify(await read()));
      await snapshot('ending');
    }

    const outcome = await read();
    if (
      last !== 12 ||
      outcome.result !== 'win' ||
      outcome.ending !== expected ||
      ![3, 5, 7, 8, 11].every(
        (i) => outcome.choices[i - 1] === (alternatives.includes(i) ? '1' : '0'),
      ) ||
      Object.keys(outcome.choices).length !== 11
    )
      throw Error('Final check: ' + note(outcome));
    log('Completed', outcome.ending);
  } finally {
    await b.close();
  }
})().catch((e) => {
  console.error(e);
  process.exit(1);
});
