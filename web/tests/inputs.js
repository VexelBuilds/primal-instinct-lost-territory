/* Exercise the real keyboard, mouse, sound and rendering loop with a clean profile. */
const assert = require('node:assert/strict'),
  path = require('node:path');
const url =
  process.argv[2] || require('url').pathToFileURL(path.resolve('Lost-Territory.html')).href + '?qa';
require('./base')(async (page, context) => {
  let remote = 0;
  page.on('request', (req) => {
    if (req.url().startsWith('http') && !req.url().startsWith('http://127.0.0.1:')) remote++;
  });
  if (url.startsWith('file:')) await context.setOffline(true);
  await page.addInitScript(() => {
    window.sounds = [];
    const create = AudioContext.prototype.createBufferSource;
    AudioContext.prototype.createBufferSource = function (...args) {
      if (!window.monitor) window.monitor = this.createAnalyser();
      const src = create.apply(this, args);
      const start = src.start;
      src.start = function (...args) {
        window.sounds.push(this.buffer.duration);
        this.connect(window.monitor);
        return start.apply(this, args);
      };
      return src;
    };
  });
  const k = page.keyboard,
    mouse = page.mouse;
  const wait = (ms) => page.waitForTimeout(ms);
  const mode = (name) => page.waitForSelector('#game[data-mode="' + name + '"]', { timeout: 4000 });
  const state = () =>
    page.evaluate(() =>
      JSON.parse(
        crossTest.runPython(`
import json
a=browser.game
g=a.g
json.dumps(dict(mode=a.mode,scenario=g.scenario,t=g.t,alive=g.hp,weapon=g.weapon,shots=g.shots,
   reload=g.load_frac,clip=g.rounds[g.weapon],ride=g.ride is not None,clutch=bool(g.clutched),shaken=g.shaken,
   speed=g.ride.speed if g.ride else 0,active=bool(g.active),lured=g.lured,heading=g.pan,
   dest=g.destination,state=g.state,full=a.full,mute=a.ui.mute,sound=a.sound.error,gl=a.r.ctx.error),default=float)
`),
      ),
    );
  async function check(label, validate) {
    const x = await state();
    console.log(label, JSON.stringify(x));
    assert(x.gl === 'GL_NO_ERROR' && !x.sound && validate(x), label);
  }
  async function menu() {
    await wait(210);
    await k.press('Escape');
    await mode('pause');
    await k.press('Backspace');
    await mode('menu');
    await wait(180);
  }
  async function shot(label) {
    await page.screenshot({ path: 'tests/' + label + '.jpg', quality: 92 });
  }
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 40000 });
  await wait(420);
  await mode('menu');
  await check('Menu', (s) => s.mode === 'menu');
  await mouse.click(520, 674); // second chase
  await mode('playing');
  await k.down('w');
  await wait(1580);
  await check('Hands on jeep', (s) => s.clutch && s.ride && s.speed > 4);
  await mouse.down();
  await wait(90);
  await mouse.up();
  await wait(180);
  await check('Shot', (s) => s.shaken && s.shots === 1 && s.ride);
  await k.press('r');
  await wait(330);
  await check('Reload', (s) => s.reload > 0);
  await k.up('w');
  await wait(1100);
  await check('Reloaded', (s) => s.clip === 12);
  console.log(
    'Audio',
    await page.evaluate(() => {
      let signal = new Float32Array(monitor.fftSize);
      monitor.getFloatTimeDomainData(signal);
      return [crossAudio.count, crossAudio.state, sounds.length, Math.max(...signal)];
    }),
  );
  assert(
    await page.evaluate(
      () => crossAudio.count === 155 && crossAudio.state === 'running' && sounds.length > 12,
    ),
  );
  await menu();
  await k.press('1');
  await mode('playing');
  await wait(690);
  await k.down('q');
  await k.press('g');
  await wait(100);
  await k.down('w');
  await wait(720);
  await check('Flare diversion', (s) => s.active && s.lured === 1 && s.state === 'huntflare');
  await shot('web-throw');
  await k.up('q');
  await k.up('w');
  await menu();
  await k.press('x');
  await mode('playing');
  await k.press('e');
  await k.down('w');
  await wait(800);
  await k.press('3');
  await k.down('q');
  await mouse.down({ button: 'right' });
  await wait(500);
  await mouse.down();
  await wait(450);
  await mouse.up();
  await mouse.up({ button: 'right' });
  await k.up('q');
  await k.up('w');
  await check('Rifle burst', (s) => s.weapon === 3 && s.shots >= 3 && s.ride);
  await k.press('Tab');
  await mode('inventory');
  await wait(260);
  await shot('web-map');
  await mouse.click(1123, 434);
  await mode('playing');
  await wait(130);
  await check('Waypoint', (s) => s.dest === 1);
  await k.press('m');
  await wait(200);
  await check('Mute', (s) => s.mute);
  await k.press('m');
  await wait(160);
  await check('Unmute', (s) => !s.mute);
  await menu();
  await k.press('c');
  await mode('playing');
  await wait(350);
  const lock = await page.evaluate(() => !!document.pointerLockElement);
  console.log('Pointer grabbed', lock);
  const old = await state();
  await mouse.move(900, 442, { steps: 3 });
  await wait(270);
  await check('Camera', (s) => s.heading !== old.heading);
  await k.press('q');
  await wait(850);
  await check('Throw on foot', (s) => s.active);
  for (const [key, name] of [
    ['j', 'ambush'],
    ['h', 'jungle'],
    ['Enter', 'island'],
  ]) {
    await menu();
    await k.press(key);
    await mode('playing');
    await wait(150);
    await check('Scenario ' + name, (s) => s.scenario === name);
  }
  assert.equal(remote, 0);
  console.log('Input and offline checks PASSED.');
});
