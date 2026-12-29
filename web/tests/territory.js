const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:8788/?qa';
require('./base')(async (page) => {
  if (url.startsWith('file:')) await page.context().setOffline(true);
  const shot = async (name) => {
    await page.waitForTimeout(145);
    await page.screenshot({ path: 'tests/' + name + '.jpg', quality: 90 });
  };
  const py = async (expr) => page.evaluate((q) => crossTest.runPython(q), expr);
  const read = async (expr) => py('str(' + expr + ')');
  const key = async (k) => {
    await page.keyboard.press(k);
    await page.waitForTimeout(136);
  };
  const at = async (x, y) => {
    await page.mouse.click(x * 0.9, y * 0.9 + 45);
    await page.waitForTimeout(215);
  };
  const wait = async (expr) =>
    page.waitForFunction((q) => crossTest.runPython('bool(' + q + ')'), expr, { timeout: 4500 });
  const mode = async (s) => wait('G.mode=="' + s + '"');
  const report = async (s) =>
    console.log(
      s,
      await read(
        '(G.mode,g.scenario,round(g.x,1),round(g.z,1),g.near_action,g.alert,G.r.ctx.error)',
      ),
    );
  const go = async (mode) => {
    await py("G.start('" + mode + "');g=G.g");
    await page.waitForTimeout(150);
  };
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 45000 });
  await py('G=browser.game;g=G.g');
  try {
    await key('4');
    await mode('modes');
    await shot('modes');
    await at(335, 284);
    await mode('playing');
    await py('g=G.g');
    await report('fort');
    await shot('frontier');
    await page.keyboard.down('w');
    await wait('g.z<2.66');
    await page.keyboard.up('w');
    await page.waitForTimeout(180);
    await report('cache');
    await key('e');
    await key('6');
    await shot('loot');
    assert(await py('8 in g.unlocked and g.variants.get(1)==8'));
    await page.keyboard.down('w');
    await wait('g.z<.38');
    await page.keyboard.up('w');
    await page.waitForTimeout(200);
    await report('door');
    await key('e');
    await page.waitForTimeout(450);
    await shot('opened');
    assert(await py('10000 in g.gone'));
    await page.keyboard.down('w');
    await wait('g.z< -3.35');
    await page.keyboard.up('w');
    await page.waitForTimeout(200);
    await report('room');
    await shot('inside');
    await key('k');
    await mode('pack');
    await at(210, 390);
    await at(210, 505);
    await shot('base');
    assert(await py('0 in g.builds and "Generator" in g.builds[0]'));
    await key('Tab');
    await mode('inventory');
    await shot('map');
    await at(1130 - 0.7 * 262, 467 - 0.7 * 158);
    await mode('playing');
    assert(await py('g.destination==14'));
    await key('i');
    await mode('pack');
    await shot('pack');
    await key('ArrowRight');
    await shot('arsenal');
    await key('i');
    await key('l');
    await key('y');
    await page.waitForTimeout(1320);
    await report('flash');
    await go('sandbox');
    await key('o');
    await shot('fauna');
    await key('ArrowRight');
    await shot('fleet');
    await key('ArrowRight');
    await key('ArrowRight');
    await at(1245, 407);
    await shot('world');
    await key('i');
    await shot('midnight');
    assert(await py('g.clock==0 and g.night>.8'));
    await key('l');
    await shot('light');
    for (const m of [
      'roam',
      'survival',
      'night',
      'extract',
      'defend',
      'hard',
      'campaign',
      'jungle',
      'ambush',
      'ramrun',
      'packrun',
      'island',
    ]) {
      await go(m);
      await report(m);
      assert(await py('G.r.ctx.error=="GL_NO_ERROR"'));
    }
    await go('sandbox');
    await py("g.travel(6);g.sandbox('Fleet',8);g.board(g.vehicles[-1])");
    await key('l');
    await page.keyboard.down('x');
    await page.waitForTimeout(1000);
    await page.keyboard.up('x');
    await shot('flight');
    console.log(await read('(g.ride.model,g.ride.altitude,g.ride.fuel)'));
    assert(await py('g.ride.model==8 and g.ride.altitude>0'));
    await go('sandbox');
    await py('g.dx=275;g.dz=4.9;g.beastfloor=4;g.yaw=3.14159;g.next_contact=0.;g.ruin_step(.018)');
    assert(await py('10000 in g.ruined'));
    await shot('breach');
    await go('sandbox');
    await py(
      'g.damage(10006,100,1.,0.);g.damage(10003,250,1.,0.);g.damage(10005,250,1.,0.);g.damage(10002,250,1.,0.)',
    );
    await shot('ruins');
    await report('wreckage');
    assert(await py('10001 in g.gone and G.r.ctx.error=="GL_NO_ERROR"'));
    console.log('PASS', await page.evaluate(() => [crossAudio.count, crossAudio.state]));
  } catch (e) {
    await report('failure');
    await shot('failure');
    throw e;
  }
});
