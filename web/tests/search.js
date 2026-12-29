/* Recreate the hunt while the player is close enough for a furniture prompt.
 * A normal animation frame must be able to show Search, then Hide, then save.
 */
const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:8788/?qa';
require('./base')(async (page, context) => {
  if (url.startsWith('file:')) {
    // WebKit offline mode blocks even local file navigation. Block network requests
    // explicitly there, keeping the standalone file itself accessible.
    if (process.env.WEBKIT) await context.route(/^https?:/, (r) => r.abort());
    else await context.setOffline(true);
  }
  const py = (source) => page.evaluate((s) => crossTest.runPython(s), source);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 45000 });
  await page.keyboard.press('3');
  await page.waitForSelector('#game[data-mode=playing]');
  await py(`
G=browser.game
g=G.g
g.x,g.z,g.floor=269.5,-2.5,4.
g.search((g.dx,g.dz), True)
g.next_contact=0
g.near_action=None
`);
  const waitForAction = async (kind) => {
    await page.waitForFunction(
      (k) =>
        !document.getElementById('retry').hidden ||
        crossTest.runPython('bool(g.near_action and g.near_action[0]=="' + k + '")'),
      kind,
      { timeout: 4000 },
    );
    assert.equal(
      await page.locator('#retry').isVisible(),
      false,
      'A predator search while approaching furniture must not stop the game',
    );
  };
  await waitForAction('search');
  const before = await py('g.kit["Scrap"]');
  await page.keyboard.press('e');
  await waitForAction('hide');
  assert.equal(await py('g.kit["Scrap"]'), before + 3);
  await py('g.search((g.dx,g.dz));g.near_action=None;g.next_contact=0.');
  await waitForAction('hide');
  await page.keyboard.press('h');
  await page.waitForFunction(() => crossTest.runPython('g.wild_hidden'));
  await page.keyboard.press('e');
  assert.equal(await py('g.wild_hidden'), false);
  assert.equal(await py('g.kit["Scrap"]'), before + 3);
  await py(`
G.start('campaign')
g=G.g
g.stage=1
g.x,g.z,g.floor=269.5,-2.5,4.
g.interact_field()
g.search((g.dx,g.dz))
g.save()
assert g.save_ok
G.start('campaign',True)
g=G.g
g.x,g.z,g.floor=269.5,-2.5,4.
g.search((g.dx,g.dz))
g.near_action=None
g.next_contact=0.
`);
  await waitForAction('hide');
  assert.equal(await py('G.r.ctx.error'), 'GL_NO_ERROR');
  console.log('PASS hunt, search, repeat search, hide, exit and campaign reload');
});
