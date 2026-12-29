/* Verify the actual sight line, including the ground collision limit, using player controls. */
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const url = pathToFileURL(process.argv[2]).href + '?qa&width=1280';
require('./base')(async (page, context) => {
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await context.setOffline(true);
  await page.setViewportSize({ width: 1280, height: 820 });
  await page.addInitScript(() =>
    Object.defineProperty(HTMLCanvasElement.prototype, 'requestPointerLock', {
      value: undefined,
      configurable: true,
    }),
  );
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 65000 });
  const k = page.keyboard,
    m = page.mouse;
  const pick = (s) => page.locator('#field button').filter({ hasText: s }).first().click();
  const playing = () => page.waitForSelector('#game[data-mode=playing]');
  const read = () =>
    page.evaluate(() =>
      JSON.parse(
        crossTest.runPython(`
import math
a = browser.game
g = a.g
vp, eye, zoom, view = a.r.camera(g)
browser.json.dumps(dict(mode=a.mode, pitch=math.degrees(math.asin(max(-1,min(1,float(-view[2,1]))))),
    yaw=g.pan, height=float(eye[1])-g.floor, aim=g.aim_blend, shots=g.shots, weapon=g.weapon,
    ride=getattr(g.ride,"edition",None), nose=g.exp.cockpit, altitude=g.ride.altitude if g.ride else 0,
    finite=bool(__import__('numpy').isfinite(vp).all()),gl=a.r.ctx.error),default=float)
`),
      ),
    );
  async function check(label, valid, timeout = 4000) {
    const end = Date.now() + timeout;
    let s;
    do {
      await page.waitForTimeout(90);
      s = await read();
      assert.equal(s.mode, 'playing');
      assert(s.finite && s.gl === 'GL_NO_ERROR', JSON.stringify(s));
      if (valid(s)) {
        console.log(label, s.pitch.toFixed(2), 'degrees');
        return s;
      }
    } while (Date.now() < end);
    assert.fail(label + ' ' + JSON.stringify(s));
  }
  const up = (s) => s.pitch > 89 && s.height > 0.35;
  const down = (s) => s.pitch < -89;
  await k.press('F3');
  await pick('Launch');
  await page.click('#field summary');
  await page.check('#option-peaceful');
  await pick('Expedition');
  await playing();
  await m.move(640, 410);
  await m.move(640, 52, { steps: 5 });
  await check('Look up', up);
  await m.move(640, 10);
  await page.waitForTimeout(160);
  await m.move(640, 35);
  await page.waitForTimeout(350);
  await check('Reverse inside border', (s) => s.pitch > 82 && s.pitch < 86);
  await m.move(640, 120);
  await m.down({ button: 'right' });
  await m.move(640, 51);
  await check('Aim up', (s) => up(s) && s.aim > 0.95);
  await m.click(640, 51);
  await check('Fire overhead', (s) => s.shots > 0);
  await m.up({ button: 'right' });
  await m.move(640, 793, { steps: 8 });
  await check('Look down', down);
  await m.move(640, 701);
  await check('Reverse from below', (s) => s.pitch > -75 && s.pitch < -60);
  await m.move(640, 410);
  await k.press('4');
  await m.down({ button: 'right' });
  await check('Hunting rifle', (s) => s.weapon === 4 && s.aim > 0.95);
  await m.move(640, 52);
  await check('Scoped look up', up, 7000);
  await m.up({ button: 'right' });
  await k.press('1');
  await m.move(1278, 410);
  const edge = await check('Turn right', (s) => Math.abs(s.yaw) > 2.5);
  await check('Keep turning', (s) => Math.abs(s.yaw - edge.yaw) > 0.25);
  async function board(vehicle, edition) {
    await k.press('F3');
    await pick('Fleet');
    await pick(vehicle);
    await playing();
    await m.move(640, 410);
    await check(vehicle, (s) => s.ride === edition && Math.abs(s.yaw) < 0.02 && s.pitch < 0);
  }
  await board('Bush plane', 0);
  await m.move(640, 52);
  await check('Chase view up', up);
  await m.move(640, 769);
  await check('Chase view down', down);
  await m.move(640, 410);
  await k.press('p');
  await check('Nose view forward', (s) => s.nose && Math.abs(s.pitch + 3.72) < 1);
  await m.move(640, 30);
  await check('Nose view up', up);
  await m.move(640, 790);
  await check('Nose view down', down);
  await m.move(640, 410);
  await k.down('w');
  await k.down('x');
  await check('Takeoff and recenter', (s) => s.altitude > 8 && s.pitch > 3 && s.pitch < 16, 9000);
  await k.up('x');
  await k.up('w');
  await k.press('p');
  await check('Return to chase view', (s) => !s.nose && s.pitch < -15);
  await board('Troop carrier', 5);
  await m.move(640, 52);
  await check('Driver up', up);
  await m.move(640, 769);
  await check('Driver down', down);
  // Exercise relative motion at fixed client coordinates. Headless Chrome can
  // deny native pointer lock, so explicitly simulate the captured event path.
  await page.evaluate(() => {
    const canvas = document.getElementById('game');
    Object.defineProperty(document, 'pointerLockElement', { configurable: true, value: canvas });
    document.dispatchEvent(new Event('pointerlockchange'));
  });
  const relative = (dy) =>
    page.evaluate((movementY) => {
      document.pointerLockElement.dispatchEvent(
        new MouseEvent('mousemove', { bubbles: true, clientX: 640, clientY: 410, movementY }),
      );
    }, dy);
  await relative(-1000);
  await check('Relative up', up);
  await relative(40);
  await check('Relative reverse', (s) => s.pitch > 79 && s.pitch < 83);
  await relative(1000);
  await check('Relative down', down);
  assert.deepEqual(errors, []);
  console.log('Mouse look checks passed.');
});
