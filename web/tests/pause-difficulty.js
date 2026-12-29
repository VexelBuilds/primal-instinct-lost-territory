// Change a live run using real menu input. Compare state before and after every choice.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const py = (src) => page.evaluate((s) => crossTest.runPython(s), src);
  const key = (k) => page.keyboard.press(k);
  const wait = (m) => page.waitForSelector('#game[data-mode=' + m + ']', { timeout: 30000 });
  const button = page.locator('#difficulty-button');
  const options = page.locator('#difficulty-options button');
  const label = button.locator('strong');
  const status = () => py('snapshot()');
  const names = ['Peaceful', 'Easy', 'Medium', 'Hard', 'Nightmare'];
  const pick = async (rank) => {
    const before = await status();
    await button.click();
    await options.nth(rank - 1).click();
    assert.equal(await label.textContent(), names[rank]);
    assert.equal(await status(), before);
    assert(await py('changed(' + rank + ')'));
  };
  const pause = async () => {
    // Allow the game's 150 ms Escape debounce to expire between quick restarts.
    await page.waitForTimeout(220);
    await key('Escape');
    await wait('pause');
    await button.waitFor({ state: 'visible' });
  };
  const home = async () => {
    await key('Backspace');
    await wait('menu');
  };
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await py(`
import browser,genesis,chronicle,fieldrules,awareness,json,math
G=browser.game
def snapshot():
 g=G.g
 e=getattr(g,"exp",None)
 return str((G.mode,id(g),id(e),id(g.ride),g.t,g.x,g.z,g.hp,g.stamina,g.weapon,g.rounds,g.stock,dict(g.kit),g.shots,getattr(e,"step",None),getattr(e,"goal",None),getattr(e,"choices",None),getattr(g.ride,"health",None),getattr(g.ride,"fuel",None),getattr(g.ride,"speed",None)))
def changed(rank):
 g=G.g
 e=getattr(g,"exp",None)
 assert G.mode=="pause" and g.difficulty==rank
 assert awareness.tier(g)==rank+1
 assert math.isclose(g.dino_damage,(1/.65)**(rank-1))
 if e:
  assert e.level==rank and e.threat==2**rank
 return True
`);
  await key('Enter');
  await wait('playing');
  await key('w');
  await pause();
  assert.equal(await label.textContent(), 'Medium');
  const original = await status();
  await key('d');
  assert.equal(await options.nth(1).getAttribute('aria-pressed'), 'true');
  await key('ArrowDown');
  await key('Enter');
  assert(await py('changed(3)'));
  assert.equal(await status(), original);
  await button.click();
  await key('Escape');
  assert.equal(await status(), original);
  for (const i of [1, 4, 2, 3, 1]) await pick(i);
  await key('Enter');
  await wait('playing');
  assert(await py('G.g.exp.level==1'));
  await pause();
  await home();
  console.log('PASS keyboard, cancellation, all four levels, resume and repeated switching');
  await key('j');
  await wait('playing');
  await pause();
  await pick(4);
  await home();
  console.log('PASS Ambush without a field desk');
  await page.click('#field-open');
  await page
    .locator('#field button')
    .filter({ hasText: /^Expedition/ })
    .first()
    .click();
  await wait('playing');
  await py('G.g.exp.summon(12)');
  await page.keyboard.down('w');
  await page.waitForFunction(() => crossTest.runPython('G.g.ride.speed>3'));
  await page.keyboard.up('w');
  await pause();
  assert(await py('G.g.ride.edition==12 and G.g.ride.speed>0'));
  await pick(2);
  assert(await py("G.g.exp.store(1).startswith('Saved') and chronicle.read_slot(1)['level']==2"));
  await pick(1);
  assert(await py("chronicle.read_slot(1)['level']==2"));
  await home();
  await py("genesis.command(G,['loadworld',1])");
  await wait('playing');
  await pause();
  assert.equal(await label.textContent(), 'Medium');
  await pick(3);
  await home();
  console.log('PASS vehicle state and manual slot isolation');
  for (const name of ['Genesis', 'Genesis II', 'Ironman', 'Prehistoric', '100 Days', '1000 Days']) {
    await py("genesis.launch(G,'" + name + "',2,tuning={'friendly':True,'animals':150})");
    await wait('playing');
    await pause();
    assert.equal(await label.textContent(), 'Medium');
    await pick(4);
    assert(await py('G.g.friendly_fire and G.g.wild_count==1.5'));
    if (name === 'Genesis') assert(await py('genesis.restore()["level"]==4'));
    if (name === 'Genesis II')
      assert(
        await py(
          'json.loads(G.g.exp.checkpoint)["level"]==4 and chronicle.read_slot(3)["level"]==4',
        ),
      );
    if (name === 'Ironman')
      assert(
        await py(
          "G.g.exp.permadeath and not G.g.free_ammo and not G.g.exp.store(2).startswith('Saved')",
        ),
      );
    await pick(1);
    if (name.startsWith('Genesis')) {
      await py(
        name === 'Genesis' ? "genesis.command(G,['checkpoint'])" : "genesis.command(G,['retry2'])",
      );
      await wait('playing');
      assert(await py('G.g.exp.level==1 and G.g.exp.step==0'));
      await pause();
      assert.equal(await label.textContent(), 'Easy');
    }
    await home();
    console.log('PASS paused change in', name);
  }
  await py("genesis.launch(G,'Expedition',0)");
  await wait('playing');
  await pause();
  assert.equal(await label.textContent(), 'Peaceful');
  await pick(3);
  assert(await py('not G.g.explore and not G.g.exp.tuning["peaceful"]'));
  assert.deepEqual(errors, []);
  console.log('PASS peaceful to active');
});
