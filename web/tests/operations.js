const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  const out = process.argv[3];
  if (out) require('node:fs').mkdirSync(out, { recursive: true });
  const url = pathToFileURL(process.argv[2]).href + '?qa&width=1280';
  const errors = [];
  const load = async (p) => {
    p.on('pageerror', (e) => errors.push(e.message));
    await p.goto(url);
    await p.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
    await p.click('#field-open');
  };
  const shot = async (name) => {
    if (out) await page.screenshot({ path: out + '/' + name + '.png' });
  };
  const select = (txt, p = page) =>
    p
      .locator('#field button')
      .filter({ hasText: new RegExp('^' + txt) })
      .first()
      .click({ timeout: 5000 });
  const desk = async () => {
    await page.keyboard.press('F3');
    await page.waitForSelector('#field[open]');
  };
  const py = (q, p = page) =>
    p.evaluate((s) => crossTest.runPython('import browser;g=browser.game.g;e=g.exp;' + s), q);
  await context.setOffline(true);
  await load(page);
  await shot('desk');
  await select('Expedition');
  await page.waitForSelector('#game[data-mode=playing]');
  await desk();
  for (const tab of [
    'Atlas',
    'Research',
    'Factions',
    'Workshop',
    'Camp',
    'Events',
    'Fleet',
    'Squad',
    'Armoury',
    'Garage',
    'Wildlife',
    'Tools',
    'Saves',
  ]) {
    await select(tab);
    if (['Atlas', 'Saves', 'Research'].includes(tab)) await shot(tab);
  }
  await select('Save here');
  await shot('slots');
  await select('Load');
  await page.waitForSelector('#game[data-mode=playing]');
  await page.keyboard.press('p');
  assert(await py('e.first_person'));
  console.log('PASS world save, restore, view switch and desk navigation');
  await desk();
  await select('Launch');
  await select('Multiplayer');
  const p2 = await context.newPage();
  await load(p2);
  await select('Multiplayer', p2);
  const sync = async (p, test) =>
    p.waitForFunction((q) => crossTest.runPython('bool(' + q + ')'), test, { timeout: 11000 });
  await py('e.deploy_part(2,863.,-853.) is not None', p2);
  await py('e.mode');
  await sync(p2, 'e.peers');
  await sync(page, 'e.peers and len(e.bases)==1');
  await py('e.relocate(*e.goal);e.interact()', p2);
  await sync(page, '0 in e.shared');
  console.log('PASS two-player join, remote base and shared beacon');
  await py('e.relocate(*e.goal);e.interact()');
  await sync(p2, '1 in e.shared');
  await py('e.relocate(*e.goal);e.interact()', p2);
  await sync(page, 'g.result=="win"');
  assert.equal(await py('g.result', p2), 'win');
  console.log('PASS team extraction');
  assert.deepEqual(errors, []);
});
