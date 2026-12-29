// Exercise the production controls and renderer offline. Set only the starting
// location and encounter, then use the actual input path for travel and firing.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await context.setOffline(true);
  const out = process.argv[3];
  if (out) require('node:fs').mkdirSync(out, { recursive: true });
  const shot = async (name) => {
    if (out) await page.screenshot({ path: require('node:path').join(out, name + '.png') });
  };
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  const py = (code) => page.evaluate((q) => crossTest.runPython(q), code);
  const wait = async (q) => {
    try {
      await page.waitForFunction((q) => crossTest.runPython('bool(' + q + ')'), q, {
        timeout: 14000,
      });
    } catch (err) {
      console.error(
        q,
        await py(
          'str((G.mode,g.t,g.x,g.z,g.floor,g.elev,g.oxygen,g.hp,g.weapon,g.shots,g.result))',
        ),
      );
      await shot('failed');
      throw err;
    }
  };
  const { mouse, keyboard } = page;
  await mouse.move(720, 450);
  await keyboard.press('5');
  await page.waitForSelector('#game[data-mode=playing]');
  await py(`
import browser, marine, land, numpy as np
from driving import Car
G=browser.game
G.start("sandbox")
g=G.g
g.weather_override=0.
g.t=8.
g.explore=True
g.fauna.clear()
c=Car(7,208.,63.,0.)
g.vehicles.append(c)
g.board(c)
g.elev=-.06
assert c.fits(g,c.x,c.z,0.)
`);
  await wait('g.ride is c and g.t>8.25');
  await keyboard.press('e');
  await wait('g.swimming and g.enterable() is c');
  await keyboard.down('z');
  await wait('g.submerged and g.dive_depth>2.5 and g.oxygen<.999');
  await keyboard.up('z');
  await wait('abs(g.swim_vy)<.02');
  await keyboard.press('e');
  await py('depth0=g.dive_depth; t0=g.t');
  await wait('g.t>t0+.35');
  assert(await py('bool(abs(g.dive_depth-depth0)<.025 and not g.ride and g.enterable() is None)'));
  await keyboard.press('Escape');
  await wait('G.mode=="pause"');
  await py('paused=(g.oxygen,g.t,g.floor)');
  await page.evaluate(
    () =>
      new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve()))),
  );
  assert(await py('paused==(g.oxygen,g.t,g.floor) and g.dive_axis==0'));
  await keyboard.press('Enter');
  await wait('G.mode=="playing" and g.submerged');
  console.log('PASS pause underwater freezes time, air and depth');
  await keyboard.down('Space');
  await wait('not g.dive_depth and g.enterable() is c');
  await keyboard.up('Space');
  await keyboard.press('e');
  await wait('g.ride is c and g.oxygen==1');
  console.log('PASS speedboat exit, dive, hold depth, restricted boarding, Space and reboard');
  await keyboard.press('e');
  await wait('g.swimming');
  await keyboard.down('z');
  await wait('g.dive_depth>1.4');
  await keyboard.up('z');
  await wait('abs(g.swim_vy)<.02');
  await py('g.elev=-.58; depth0=g.dive_depth; x0,z0=g.x,g.z');
  await keyboard.down('w');
  await wait('g.z<z0-2 and g.dive_depth>depth0+.7');
  await keyboard.up('w');
  await keyboard.down('a');
  await wait('g.x<x0-1.15');
  await keyboard.up('a');
  await keyboard.down('d');
  await wait('g.x>x0-.3');
  await keyboard.up('d');
  await py('depth0=g.dive_depth; z0=g.z');
  await keyboard.down('s');
  await wait('g.z>z0+1.1 and g.dive_depth<depth0-.35');
  await keyboard.up('s');
  await keyboard.press('l');
  await wait('g.lamp and g.submerged');
  await shot('lamp');
  await keyboard.press('l');
  await wait('not g.lamp');
  console.log('PASS pitched forward and back, strafe both ways and underwater lamp');
  await keyboard.press('3');
  await mouse.down({ button: 'right' });
  await wait('g.weapon==3 and g.aim_blend>.98 and g.can_shoot and g.muzzle[1]<0');
  await py(`
g.pan=g.facing=-.083
g.elev=-.06
g.explore=False
g.grace=g.sea_ready=g.safety=0.
g.water_since=-5.
a=marine.equip(g.add_animal("mosa",g.x,g.z-12.,0.),"Tylosaurus")
`);
  await wait('a.mode=="windup" and a.age>.29');
  await mouse.down();
  await wait('a.hp<a.full or g.hp<100 or g.shots>=10');
  await mouse.up();
  await mouse.up({ button: 'right' });
  await shot('fight');
  assert(
    await py('bool(g.confirm.startswith(a.marine) and a.hp<a.full and g.hp==100 and g.submerged)'),
    await py('str((g.confirm,g.hp,a.hp,a.mode,g.shots))'),
  );
  await keyboard.press('r');
  await wait('g.load_frac>.1');
  await wait('g.load_frac<0 and g.rounds[3]==g.capacity(3)');
  console.log('PASS aim, shoot and reload at depth against a live Tylosaurus');
  await py(`
g.fauna.clear()
g.marine_focus=None
g.explore=True
g.oxygen=1.
g.running=True
for i in range(60): g.breathe(1/60)
assert abs(g.oxygen-(1-1.25/60))<1e-8
g.oxygen=1.
g.running=False
for i in range(3599): g.breathe(1/60)
assert 0<g.oxygen<.001
g.breathe(1/60)
assert g.oxygen==0.
for i in range(300): g.breathe(1/60)
assert g.hp==100 and not g.airless
g.explore=False
g.oxygen=.101
g.breathe(.12)
assert g.oxygen<.1
`);
  await shot('warning');
  await py(`
g.oxygen=0.
g.breathe(2.99)
assert g.hp==100
g.breathe(.02)
assert g.hp==95
`);
  await keyboard.down('x');
  await wait('not g.dive_depth and not g.airless and g.oxygen>0');
  await keyboard.up('x');
  await py(`
for i in range(480): g.breathe(1/60)
assert g.oxygen==1. and np.isfinite(g.pose).all()
assert G.r.ctx.error=="GL_NO_ERROR"
`);
  console.log('PASS one minute of air, Explorer protection, suffocation delay, X and refill');
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
});
