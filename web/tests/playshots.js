/* Capture real Ambush gameplay using keyboard input and a fixed viewport. */
const path = require('node:path');
const assert = require('node:assert/strict');
require('./base')(async (page) => {
  const url = process.argv[2],
    dir = process.argv[3];
  if (url.startsWith('file:')) await page.context().setOffline(true);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  async function shot(name) {
    await page.screenshot({
      path: path.join(dir, name + '.png'),
      clip: { x: 0, y: 45, width: 1440, height: 810 },
    });
    assert(!(await page.isVisible('#retry')));
  }
  await shot('landing');
  await page.keyboard.press('F2');
  await page.selectOption('#quality', 'Ultra');
  await page.click('#display-panel button');
  await page.keyboard.press('j');
  await page.waitForSelector('#game[data-mode=playing]');
  await page.waitForTimeout(560);
  await shot('opening');
  await page.waitForTimeout(440);
  await shot('roar');
  await page.keyboard.press('q');
  await page.waitForTimeout(380);
  await shot('signal');
  await page.waitForTimeout(420);
  await shot('throw');
  await page.waitForTimeout(720);
  await shot('fire');
  await page.keyboard.press('Space');
  await page.waitForTimeout(250);
  await shot('roll');
});
