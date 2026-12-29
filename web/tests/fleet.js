/* Exercise live keyboard and pointer inputs from identical open-road starts. */
const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:8788/?qa&width=960';
require('./base')(async (page, context) => {
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  if (url.startsWith('file:')) {
    if (process.env.WEBKIT) await context.route(/^https?:/, (r) => r.abort());
    else await context.setOffline(true);
  }
  const py = (source) => page.evaluate((s) => crossTest.runPython(s), source);
  const k = page.keyboard,
    m = page.mouse;
  const until = async (q) => {
    try {
      await page.waitForFunction(
        (src) =>
          !document.getElementById('retry').hidden || crossTest.runPython('bool(' + src + ')'),
        q,
        { timeout: 12000 },
      );
      assert(!(await page.isVisible('#retry')));
    } catch (e) {
      console.error(
        'waiting for',
        q,
        await py(
          'str((G.mode,g.t,g.alert,g.x,g.z,g.shots,g.ride,g.near_action,g.weapon,g.swap_age))',
        ),
      );
      throw e;
    }
  };
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 50000 });
  await m.move(718, 455);
  await k.press('5');
  await page.waitForSelector('#game[data-mode=playing]');
  await py('import navigation as nav; G=browser.game;g=G.g');
  for (const i of [3, 4, 2, 0, 1, 5, 6, 8, 7, 9, 10]) {
    await py("G.start('sandbox');g=G.g;g.x,g.z=47.5,9.15;g.floor=nav.surface(g.x,g.z);g.pan=0.");
    await k.press('o');
    await until('G.mode=="pack"');
    await k.press('ArrowRight');
    await until('G.ui.cursor_page=="Fleet"');
    for (let n = 0; n <= i; n++) await k.press('ArrowDown');
    await k.press('Space');
    await until('G.mode=="playing"');
    if (![7, 9, 10].includes(i)) {
      await until('g.enterable() is g.vehicles[-1]');
      await k.press('e');
    }
    await until('g.ride and g.ride.rig==' + i);
    await py('v=g.ride; initialLights=v.lights');
    await k.press('l');
    await until('v.lights!=initialLights');
    await k.press('3');
    if (i === 8) {
      await k.down('x');
      await until('v.altitude>6');
      await k.up('x');
    }
    await k.down('w');
    await until('v.speed>5 and g.weapon==3 and g.armed');
    await m.down({ button: 'right' });
    await m.down();
    await until('g.shots>=3');
    await m.up();
    await m.up({ button: 'right' });
    await k.down('q');
    await k.press('g');
    await until('g.active and g.flare_path is not None');
    assert(await py('v.speed>3 and g.rear and g.ride is v'));
    console.log('moving', await py('str((v.name,round(v.speed,1),g.shots,len(g.flare_path)))'));
    await k.up('q');
    await k.up('w');
    await k.down('Space');
    await until('abs(v.speed)<0.5 and not g.drive_flare');
    await k.up('Space');
    await k.press('r');
    await until('g.rounds[3]==g.capacity(3)');
    if (i === 8) {
      await k.press('e');
      await until('g.ride and "Land" in g.alert');
      await k.down('z');
      await until('v.altitude<.05');
      await k.up('z');
    }
    if ([7, 9, 10].includes(i)) {
      // Use a fixed deep section so the spray, swim exit and reboarding
      // don't depend on how far the craft coasted during the reload.
      await py('v.x,v.z,v.yaw,v.speed=211.,-65.,0.,0.;g.x,g.z=v.x,v.z');
      await k.press('e');
      await until('g.ride is None and g.swimming and g.enterable() is v');
      await k.press('e');
      await until('g.ride is v and not g.swimming');
      if (i === 7) {
        // The nearby pier takes priority over swimming at the ferry berth.
        await py('v.x,v.z,v.yaw=211.,-50.,0.;g.x,g.z=v.x,v.z');
      }
    }
    await k.press('e');
    await until('g.ride is None');
    if (i === 7) assert(await py('g.floor>.1 and not g.swimming'));
    assert(await py('G.r.ctx.error=="GL_NO_ERROR" and not G.sound.error'));
  }
  await py(`
import math
from driving import Car
G.start("sandbox")
g = G.g
for v in g.vehicles:
    if v.model != 7:
        continue
    assert v.fits(g, v.x, v.z, v.yaw)
    assert g.board(v) and g.transport() and g.ride is None
    assert g.enterable() is v, (v.name, v.x, v.z, g.floor)
for rig in (7, 9, 10):
    for x, z, yaw in ((208, 8, 0), (-208, 8, 0), (-54, 177, math.pi/2)):
        v = Car(rig, x, z, yaw)
        for j in range(-14, 15):
            assert v.fits(g, x + j*math.sin(yaw), z - j*math.cos(yaw), yaw)
        g.vehicles.append(v)
        assert g.board(v) and g.transport() and g.swimming
        assert g.floor < -1 and g.enterable() is v
        g.vehicles.remove(v)
    # The middle bay is navigable. Both supporting columns and docks remain solid.
    assert not v.fits(g, 214.94, 11.79, 0)
    assert not v.fits(g, 207, -50, 0)
    assert not v.fits(g, -351, 65, 0)
    assert not v.fits(g, 47, 9, 0)
import genesis
genesis.launch(G, "Expedition", 0)
g = G.g
for x, z, _, _ in nav.province.DELTA_SPANS:
    for rig in (7, 9, 10):
        v = Car(rig, x, z, 0)
        assert v.fits(g, x, z, 0)
        assert not v.fits(g, x + 14, z + 4.66, 0)
for rig in (9, 10):
    g.exp.summon(rig)
    v = g.ride
    assert v.rig == rig and v.fits(g, v.x, v.z, v.yaw)
    # Both Delta launches have an open reach along the winding channel.
    for j in range(60):
        assert v.fits(g, v.x + j*math.sin(v.yaw), v.z - j*math.cos(v.yaw), v.yaw)
`);
  console.log(
    'PASS moorings, central and Delta bridges, deep exits, piers, banks and Delta launches',
  );
  assert.deepEqual(errors, []);
  console.log(
    'PASS all eleven vehicles, lights, shooting, flares, braking, reload, exit and swim reboarding',
  );
});
