// Verify interrupted asset delivery and retry on a local copy of the public site.
const assert = require('node:assert/strict');
const url = new URL(process.argv[2] || 'http://127.0.0.1:8788/?width=960');
if (!['localhost', '127.0.0.1'].includes(url.hostname)) throw Error('Loopback only');
require('./base')(async (page) => {
  const outside = [],
    errors = [];
  let count = 0;
  page.on('pageerror', (e) => errors.push(e.message));
  await page.route('**/*', (route) => {
    const request = new URL(route.request().url());
    if (request.origin !== url.origin) {
      outside.push(request.origin);
      return route.abort();
    }
    if (request.pathname.endsWith('/island.zip') && ++count === 1)
      return route.fulfill({ status: 503, body: 'Test interruption' });
    return route.continue();
  });
  await page.setViewportSize({ width: 1280, height: 720 });
  await page.goto(url.href);
  await page.waitForSelector('#retry', { timeout: 30000 });
  assert.match(await page.locator('#label').textContent(), /download was interrupted/);
  await page.click('#retry');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 80000 });
  await page.click('#chase');
  await page.waitForSelector('#game[data-mode=playing]');
  await page.keyboard.down('w');
  await page.waitForTimeout(1300);
  await page.keyboard.up('w');
  await page.keyboard.press('Escape');
  await page.waitForSelector('#game[data-mode=pause]', { timeout: 6500 });
  assert.equal(count, 2);
  assert.deepEqual(outside, []);
  assert.deepEqual(errors, []);
  if (url.searchParams.has('qa')) {
    const state = await page.evaluate(() =>
      crossTest.runPython('str((browser.game.g.scenario, browser.game.r.ctx.error))'),
    );
    assert.match(state, /ramrun.*GL_NO_ERROR/);
  } else assert.equal(await page.evaluate(() => typeof window.crossTest), 'undefined');
  console.log('PASS interrupted download, retry, chase, pause, same-origin resources');
});
