// Test the real input path and gun pose once the swimmer is in the river.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await context.setOffline(true);
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  const py = (code) => page.evaluate((q) => crossTest.runPython(q), code);
  const wait = (q) =>
    page.waitForFunction((q) => crossTest.runPython('bool(' + q + ')'), q, { timeout: 15000 });
  const { mouse, keyboard } = page;
  await mouse.move(720, 450);
  await keyboard.press('5');
  await page.waitForSelector('#game[data-mode=playing]');
  await py(`import browser, marine
G=browser.game
def river():
 global g
 G.start("sandbox")
 g=G.g
 g.x,g.z,g.floor=208.,22.,0.
 g.facing=g.pan=-.073
 g.elev=-.019
 g.weather_override=0.
river()`);
  await wait('g.swimming and g.can_shoot and not g.gun_visible');
  for (const key of ['q', 'g', 'v', 'Space']) await keyboard.press(key);
  assert(await py('not g.active and not g.dodging and g.smoke_age>2 and g.knife_age>2'));
  await mouse.click(720, 450);
  await wait('g.shots==1 and g.gun_visible');
  await keyboard.press('3');
  await wait('g.weapon==3 and g.can_shoot');
  await mouse.down({ button: 'right' });
  await wait('g.aim_blend>.98 and g.gun_visible and g.muzzle[1]>.08');
  await keyboard.down('Shift');
  await keyboard.down('w');
  await mouse.down();
  await wait('g.shots>5 and g.z<21.8');
  assert(await py('bool(not g.running and g.stamina>.99 and g.muzzle[1]>.07)'));
  await mouse.up();
  await keyboard.up('w');
  await keyboard.up('Shift');
  await keyboard.press('r');
  await wait('g.load_frac>.1 and g.gun_visible');
  await wait('g.load_frac<0 and g.rounds[3]==g.capacity(3)');
  await mouse.up({ button: 'right' });
  await wait('not g.gun_visible and g.swimming');
  await keyboard.down('w');
  await keyboard.down('Shift');
  await wait('g.running and g.stamina<.94');
  await keyboard.up('Shift');
  await keyboard.up('w');
  for (const key of '124678905') {
    const code = key === '0' ? 12 : +key > 5 ? +key + 2 : +key;
    await keyboard.press(key);
    await wait(
      'g.variants.get(g.weapon,g.weapon)==' + code + ' and g.can_shoot and g.shot_age>1.35',
    );
    const shots = await py('g.shots');
    await mouse.click(720, 450);
    await wait('g.shots>' + shots);
  }
  console.log('PASS ten weapon keys, hip fire, mobile aim, reload and fast swimming');
  for (const name of ['Tylosaurus', 'Mosasaurus', 'Sarcosuchus', 'Liopleurodon']) {
    await py(`river()
g.explore=False
g.grace=g.sea_ready=g.safety=0.
for q in g.fauna:
 if q.kind=='mosa': q.sedated=999
a=marine.equip(g.add_animal("mosa",208.,11.,0.),"${name}")
g.water_since=-5.
assert len([q for q in g.target_volumes() if q[0] is a])==4`);
    await keyboard.press('3');
    await mouse.down({ button: 'right' });
    await wait('g.swimming and g.can_shoot and g.weapon==3 and g.aim_blend>.925');
    await wait('a.mode=="windup" and a.age>.66 or a.mode=="breach"');
    await mouse.down();
    await wait('a.hp<a.full or g.hp<100 or g.shots>=11');
    await mouse.up();
    await mouse.up({ button: 'right' });
    assert(await py('g.confirm==a.marine and a.hp<a.full and g.hp==100'), name);
    console.log('PASS rifle repelled', name);
  }
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
});
