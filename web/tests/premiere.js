// Exercise the actual menu, capture and HUD in an offline, fresh browser profile.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  // WebKit's offline emulation also rejects the initial file:// navigation.
  if (process.env.WEBKIT) await context.route(/^https?:/, (route) => route.abort());
  else await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const wait = (name) =>
    page.waitForSelector('#game[data-mode=' + name + ']', { timeout: 45000 });
  const key = (code) => page.keyboard.press(code);
  const check = (expr) =>
    page.waitForFunction(
      (s) => crossTest.runPython('g=browser.game.g;ui=browser.game.ui;bool(' + s + ')'),
      expr,
      { timeout: 5000 },
    );
  const shot = async (name) => {
    if (process.argv[3]) await page.screenshot({ path: process.argv[3] + '/' + name + '.png' });
  };
  const ready = async () => {
    await wait('menu');
    await page.waitForSelector('#loading[hidden]', { state: 'attached' });
    assert(await page.locator('#chase').isVisible());
  };
  const menu = async () => {
    // Escape also releases pointer lock. Let its 150 ms debounce clear.
    await page.waitForTimeout(230);
    await key('Escape');
    await wait('pause');
    await key('Backspace');
    await wait('menu');
  };
  await page.emulateMedia({ reducedMotion: 'no-preference' });
  const start = Date.now();
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await ready();
  await check('ui.opening > 0 and g.zoom > 1.5');
  await shot('opening');
  await key('Escape');
  await check('not ui.opening and g.zoom < 1.3');
  await wait('menu');
  await shot('title');
  await page.getByRole('button', { name: /play t\. rex chase/i }).click();
  await wait('playing');
  await check("g.scenario=='ramrun' and g.ride and g.ride.speed > 0 and not ui.guide_until");
  console.log('Offline navigation to driving (including two screenshots), ms', Date.now() - start);
  assert(!(await page.locator('#chase').isVisible()));
  await page.keyboard.down('w');
  await check("g.driven > 2 and g.state == 'rushcar'");
  await shot('chase');
  await page.keyboard.up('w');
  await menu();
  // Original mouse targets for Raptor Leap and Free Roam.
  await page.mouse.click(520, 674);
  await wait('playing');
  await check("g.scenario=='packrun' and g.ride");
  await menu();
  await page.mouse.click(816, 603);
  await wait('playing');
  await check("g.scenario=='roam' and ui.first_run and ui.guide_until>g.t");
  await shot('guide');
  await key('F1');
  await check('not ui.first_run and not ui.guide_until');
  await menu();
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.reload();
  await ready();
  await check('not ui.opening and not ui.first_run');
  await page.setViewportSize({ width: 900, height: 620 });
  await shot('reduced');
  await key('Enter');
  await wait('playing');
  await check("g.scenario=='island' and not ui.guide_until");
  await key('F1');
  await check('ui.guide_until>g.t');
  await key('F1');
  await check('not ui.guide_until');
  await menu();
  await page.locator('#chase').focus();
  await key('Enter');
  await wait('playing');
  await check("g.scenario=='ramrun' and g.ride");
  assert.deepEqual(errors, []);
  console.log('PASS opening, skip, chase, mouse targets, guide, reload, reduced motion, keyboard');
});
