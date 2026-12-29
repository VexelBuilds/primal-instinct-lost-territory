const assert = require('node:assert/strict');
require('./base')(async (page) => {
  const url = process.argv[2];
  if (url.startsWith('file:')) await page.context().setOffline(true);
  const py = (q) => page.evaluate((q) => crossTest.runPython(q), q);
  const wait = (mode) => page.waitForSelector('#game[data-mode="' + mode + '"]', { timeout: 5000 });
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.click('#display-button');
  if (process.argv[3]) await page.screenshot({ path: process.argv[3] + '/settings.png' });
  for (const [index, level] of ['Ultra', 'Medium', 'Low', 'High'].entries()) {
    await page.selectOption('#quality', level);
    await page.waitForTimeout(240);
    assert.equal(await py('browser.game.r.quality'), [3, 1, 0, 2][index]);
    assert.equal(await py('browser.game.r.ctx.error'), 'GL_NO_ERROR');
  }
  await page.check('#streak');
  await page.uncheck('#focus');
  await page.click('#display-panel button');
  await page.keyboard.press('5');
  await wait('playing');
  await py('G=browser.game;R=G.r;g=G.g;g.storm=g.mud=1.;g.night=.62;g.lamp=True');
  for (const preset of ['High', 'Ultra', 'Low', 'Auto']) {
    await page.keyboard.press('F2');
    await wait('pause');
    await page.selectOption('#quality', preset);
    await page.click('#display-panel button');
    await page.keyboard.press('Escape');
    await wait('playing');
    await page.waitForTimeout(460);
    await page.keyboard.down('w');
    await page.waitForTimeout(410);
    await page.keyboard.up('w');
    const fps = await page.evaluate(
      (ms) =>
        new Promise((resolve) => {
          let ticks = 0;
          requestAnimationFrame((begin) => {
            function step(now) {
              ticks++;
              if (now - begin < ms) requestAnimationFrame(step);
              else resolve(((ticks * 1000) / (now - begin)).toFixed(1));
            }
            requestAnimationFrame(step);
          });
        }),
      preset === 'Auto' ? 11200 : 3200,
    );
    console.log(
      'sandbox',
      preset,
      fps,
      'fps',
      await py('str((R.quality,R.profile_width,R.main.size,g.t))'),
    );
    assert(await py('g is G.g and R.motion_blur and not R.lens_focus'));
    assert.equal(await py('R.ctx.error'), 'GL_NO_ERROR');
    await wait('playing');
  }
  await page.reload();
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  assert(await py('browser.game.r.motion_blur and not browser.game.r.lens_focus'));
  console.log('PASS');
});
