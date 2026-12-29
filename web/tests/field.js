/* Browser regressions for field actions, live weapon changes and persisted inventory. */
const assert = require('node:assert/strict');
const url = process.argv[2] || 'http://127.0.0.1:8788/?qa&width=960';
require('./base')(async (page, context) => {
  if (url.startsWith('file:')) {
    if (process.env.WEBKIT) await context.route(/^https?:/, (r) => r.abort());
    else await context.setOffline(true);
  }
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  const k = page.keyboard;
  const py = (q) => page.evaluate((q) => crossTest.runPython(q), q);
  const wait = async (q) => {
    try {
      await page.waitForFunction(
        (q) => !document.getElementById('retry').hidden || crossTest.runPython('bool(' + q + ')'),
        q,
        { timeout: 10000 },
      );
      assert(!(await page.isVisible('#retry')));
    } catch (e) {
      console.error(
        'Waiting for',
        q,
        await py('str((G.mode,g.t,g.alert,g.weapon,g.shots,g.variants,g.near_action))'),
      );
      throw e;
    }
  };
  const ready = () =>
    page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 55000 });
  await page.goto(url);
  await ready();
  await page.mouse.move(730, 445);
  await k.press('5');
  await page.waitForSelector('#game[data-mode=playing]');
  await py('G=browser.game;g=G.g;g.x,g.z,g.floor=269.5,-.48,4.');
  for (const key of ['h', 'p', 'e']) await k.press(key);
  assert(
    await py('not g.context() and g.hide is None and not g.searched_furniture and not g.obstacles'),
  );
  await py('g.damage(10003,350,1,0)');
  await wait('g.near_action and g.near_action[:2]==("search",10030)');
  await k.press('e');
  await wait('10030 in g.searched_furniture');
  await k.press('h');
  await wait('g.wild_hidden');
  await k.press('e');
  await wait('not g.wild_hidden');
  console.log('PASS cover and searches check intact and broken walls');
  await py("G.start('sandbox');g=G.g");
  for (const key of '1234678905') {
    const code = key === '0' ? 12 : +key > 5 ? +key + 2 : +key;
    await k.press(key);
    await wait('g.variants.get(g.weapon,g.weapon)==' + code + ' and g.armed and g.shot_age>1.35');
    const shots = await py('g.shots');
    await page.mouse.click(730, 445);
    await wait('g.shots>' + shots);
    console.log('Fired', await py('g.weapon_name(g.weapon)'));
  }
  await py(`from field import SPECIES, COSTS, BASE
G.start("sandbox")
g=G.g
for name in COSTS:
    g.craft(name)
assert len(g.camps)==1 and g.capacity_pack==42
for index in range(len(SPECIES)):
    g.sandbox("Fauna",index)
for index in range(4):
    g.sandbox("World",index)
    G.update(.04)
    G.draw()
    assert g.clock in (7,12,18,0)
for index in range(3):
    g.sandbox("World",7)
    G.update(.05)
    G.draw()
for index in range(10):
    g.travel(index)
    for j in range(4): G.update(.06)
    G.draw()
    assert index+8 in g.visited
assert not G.sound.error and G.r.ctx.error=="GL_NO_ERROR"
`);
  console.log('PASS crafting, fauna, weather, lighting and all ten new regions');
  await py(`G.start("campaign")
g=G.g
g.stage=1
g.x,g.z,g.floor=275.,-5.,4.
g.kit["Scrap"]=80
g.base_action("Claim")
for name in BASE: g.base_action(name)
g.base_action("Watch")
assert g.watching==0`);
  await k.press('e');
  await wait('g.watching is None');
  // On Medium each batch yields 270 rounds after the extended magazine is fitted.
  await py(`for i in range(7): g.scavenge(i,0)
assert g.stock[3]==270,g.stock[3]
g.base_action("Store")
assert not g.unlocked
for i in range(7,16): g.scavenge(i,0)
assert g.stock[3]==270,g.stock[3]
g.base_action("Store")
assert g.stock[3]==540,g.stock[3]
g.save()
assert g.save_ok`);
  await page.reload();
  await ready();
  await k.press('l');
  await py('G=browser.game;g=G.g');
  await wait('G.mode=="playing" and g.stage==1 and g.stock[3]==540');
  assert(
    await py(
      'len(g.cache_open)==16 and len(g.unlocked)==5 and len(g.builds[0])==9 and G.r.ctx.error=="GL_NO_ERROR"',
    ),
  );
  assert.deepEqual(errors, []);
  console.log('PASS security camera, gun locker and saved reserves after page reload');
});
