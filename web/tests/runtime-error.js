// A failed simulation step must never be reported as a WebGL requirement.
const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:8788/?qa';
require('./base')(async (page, context) => {
  if (url.startsWith('file:')) await context.setOffline(true);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 45000 });
  await page.keyboard.press('3');
  await page.waitForSelector('#game[data-mode=playing]');
  await page.evaluate(() =>
    crossTest.runPython(`
def simulate_failure(dt):
    raise ValueError('Test simulation fault')
browser.game.update = simulate_failure
`),
  );
  await page.waitForSelector('#retry', { timeout: 5000 });
  const message = await page.locator('#label').innerText();
  console.log(message);
  assert.doesNotMatch(message, /webgl|stopped loading/i);
  assert.match(message, /ValueError/);
  assert.equal(await page.locator('#loading').getAttribute('aria-hidden'), null);
  await page.locator('#retry').click();
  await page.waitForSelector('#game[data-mode=menu]', { timeout: 45000 });
  assert.equal(await page.locator('#retry').isVisible(), false);
  console.log('PASS error classification and reload');
});
