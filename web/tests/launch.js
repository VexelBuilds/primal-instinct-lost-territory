// Exercise the title button, keyboard navigation, and both start paths offline.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const key = (code) => page.keyboard.press(code);
  const read = (code) =>
    page.evaluate(
      (s) => crossTest.runPython('import browser,awareness;g=browser.game.g;' + s),
      code,
    );
  const wait = (mode) => page.waitForSelector('#game[data-mode=' + mode + ']', { timeout: 45000 });
  const label = page.locator('#difficulty-button strong');
  const button = page.locator('#difficulty-button');
  const picker = page.locator('#difficulty-panel');
  const choose = (name) => picker.getByRole('button', { name: new RegExp('^' + name) }).click();
  const screenshot = async (name) => {
    if (process.argv[3]) await page.screenshot({ path: process.argv[3] + '/' + name + '.png' });
  };
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await wait('menu');
  await page.waitForSelector('#loading[hidden]', { state: 'attached' });
  assert.equal(await label.innerText().then((t) => t.toLowerCase()), 'medium');
  await button.click();
  assert.deepEqual(
    await picker
      .locator('#difficulty-options button')
      .evaluateAll((els) => els.map((b) => b.firstChild.textContent)),
    ['Easy', 'Medium', 'Hard', 'Nightmare'],
  );
  await screenshot('picker');
  await choose('Easy');
  await key('d');
  await key('ArrowDown');
  await key('Enter');
  assert.equal(await label.textContent(), 'Medium');
  await key('d');
  await key('Escape');
  assert(!(await picker.isVisible()));
  await page.setViewportSize({ width: 900, height: 620 });
  await button.click();
  await choose('Nightmare');
  await screenshot('small');
  assert(await button.evaluate((b) => b.scrollWidth <= b.clientWidth));
  await key('Enter');
  await wait('playing');
  assert(!(await button.isVisible()));
  assert(await read("g.scenario=='island' and g.exp.level==4 and g.dino_damage>3.6"));
  await key('Escape');
  await wait('pause');
  await key('Backspace');
  await wait('menu');
  await page.reload();
  await wait('menu');
  await page.waitForSelector('#loading[hidden]', { state: 'attached' });
  assert.equal(await label.textContent(), 'Nightmare');
  await key('F3');
  const select = page.locator('#field select');
  assert.equal(await select.inputValue(), 'Nightmare');
  await select.selectOption('Hard');
  await key('Escape');
  assert.equal(await label.textContent(), 'Hard');
  await key('j');
  await wait('playing');
  assert(await read("g.scenario=='ambush' and awareness.tier(g)==4 and g.dino_damage>2.36"));
  await key('Escape');
  await wait('pause');
  await key('Backspace');
  await wait('menu');
  await button.click();
  await choose('Easy');
  await page.click('#field-open');
  assert.equal(await select.inputValue(), 'Easy');
  await page
    .locator('#field button')
    .filter({ hasText: /^Expedition/ })
    .first()
    .click();
  await wait('playing');
  assert(await read("g.exp.mode=='Expedition' and g.exp.level==1 and g.exp.threat==2"));
  assert.deepEqual(errors, []);
  console.log('PASS four levels, keyboard, reload, Island Run, Ambush, F3 sync and Expedition');
});
