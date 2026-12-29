const path = require('node:path'),
  fs = require('node:fs'),
  assert = require('node:assert/strict');
const test = require('./base');
const label = process.argv[2];
const output = path.resolve(process.argv[4]);
const file = path.resolve(process.argv[3]);
const url = require('node:url').pathToFileURL(file).href + '?qa&width=1600';
test(async (page) => {
  await page.context().setOffline(true);
  await page.addInitScript(() =>
    localStorage.setItem(
      'primal-territory-display-v1',
      JSON.stringify({ quality: 'High', focus: true, blur: false }),
    ),
  );
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  const load = await page.evaluate(() => performance.now());
  await page.keyboard.press('j');
  await page.waitForSelector('#game[data-mode=playing]');
  await page.waitForTimeout(650);
  const data = await page.evaluate(
    () =>
      new Promise((resolve) => {
        let times = [],
          prev;
        requestAnimationFrame((start) => {
          prev = start;
          function step(now) {
            times.push(now - prev);
            prev = now;
            if (now - start < 6500) requestAnimationFrame(step);
            else
              resolve({
                fps: (times.length * 1000) / (now - start),
                p95: times.sort((a, b) => a - b)[Math.floor(times.length * 0.95)],
                sim: crossTest.runPython(
                  'str((browser.game.g.scenario,getattr(browser.game.r,"profile_width",browser.game.r.W),browser.game.r.ctx.error))',
                ),
              });
          }
          requestAnimationFrame(step);
        });
      }),
  );
  assert(
    data.sim.includes('ambush') && data.sim.includes('1600') && data.sim.includes('GL_NO_ERROR'),
  );
  assert(!(await page.isVisible('#retry')));
  fs.appendFileSync(
    output,
    JSON.stringify({ label, load, size: fs.statSync(file).size, ...data }) + '\n',
  );
});
