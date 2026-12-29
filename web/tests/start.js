const url = process.argv[2] || 'http://127.0.0.1:8788/?qa';
require('./base')(async (page) => {
  const t = Date.now();
  await page.goto(url);
  await page.waitForSelector('#loading[hidden], #retry:not([hidden])', {
    state: 'attached',
    timeout: 60000,
  });
  console.log('Loaded', Date.now() - t);
  if (!(await page.locator('#loading').isHidden()) && (await page.locator('#retry').isVisible()))
    throw Error('Loading failed');
  await page.waitForTimeout(800);
  await page.screenshot({ path: 'tests/menu.jpg', quality: 91 });
  await page.keyboard.press('Enter');
  await page.waitForTimeout(1800);
  await page.screenshot({ path: 'tests/play.jpg', quality: 93 });
  console.log(
    await page.evaluate(() => [
      crossAudio.count,
      crossAudio.state,
      crossTest.runPython(
        'str((browser.game.g.t, browser.game.mode, browser.game.r.ctx.error,browser.game.sound.error,browser.game.sound.enabled))',
      ),
    ]),
  );
});
