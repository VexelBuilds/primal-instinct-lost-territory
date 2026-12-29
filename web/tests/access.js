const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:8788/?qa';
if (!['localhost', '127.0.0.1'].includes(new URL(url).hostname)) throw Error('Loopback only');
require('./base')(async (page) => {
  await page.route('**/*', (r) =>
    new URL(r.request().url()).origin === new URL(url).origin ? r.continue() : r.abort(),
  );
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 45000 });
  await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') });
  for (const [key, name] of [
    ['', 'menu'],
    ['d', 'menu'],
    ['Escape', 'menu'],
    ['F2', 'menu'],
    ['F2', 'menu'],
    ['4', 'modes'],
    ['7', 'playing'],
    ['o', 'pack'],
    ['Tab', 'inventory'],
    ['Tab', 'playing'],
    ['Escape', 'pause'],
    ['d', 'pause'],
    ['Escape', 'pause'],
  ]) {
    if (key) await page.keyboard.press(key);
    await page.waitForSelector('#game[data-mode="' + name + '"]', { timeout: 4000 });
    if (key === 'd') assert(await page.isVisible('#difficulty-panel'));
    if (name === 'pack') {
      await page.keyboard.press('ArrowDown');
      await page.waitForTimeout(330);
      assert.match(await page.locator('#notice').textContent(), /Tyrannosaurus/);
    }
    if (key === 'F2') await page.waitForTimeout(230);
    const failures = await page.evaluate(async () =>
      (await window.axe.run()).violations.map((v) => [v.id, v.nodes.map((n) => n.target)]),
    );
    console.log(name, JSON.stringify(failures));
    assert.equal(failures.length, 0);
  }
});
