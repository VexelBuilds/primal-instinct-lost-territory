// Exercise the real launch panel and deterministic damage/resource stimuli.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await context.setOffline(true);
  const out = process.argv[3];
  if (out) require('node:fs').mkdirSync(out, { recursive: true });
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  const py = (source) => page.evaluate((s) => crossTest.runPython(s), source);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.click('#field-open');
  const sel = page.locator('#field select');
  assert.equal(await sel.inputValue(), 'Medium');
  assert.deepEqual(await sel.locator('option').allTextContents(), [
    'Easy',
    'Medium',
    'Hard',
    'Nightmare',
  ]);
  await sel.selectOption('Hard');
  await page.click('#field summary');
  for (const k of ['ammo', 'hardcore', 'friendly']) await page.check('#option-' + k);
  await page.locator('#option-animals').press('End');
  await page.locator('#option-supplies').press('Home');
  if (out) await page.screenshot({ path: out + '/options.png' });
  await page
    .locator('#field button')
    .filter({ hasText: /^Expedition/ })
    .first()
    .click();
  await page.waitForSelector('#game[data-mode=playing]');
  await page.keyboard.press('F3');
  await page.locator('#field nav button', { hasText: 'Garage' }).click();
  if (out) await page.screenshot({ path: out + '/garage.png' });
  await py(`
import browser,genesis,fieldrules,chronicle,json,js,math,sound
G=browser.game;g=G.g;e=g.exp
assert e.level==3 and e.threat==8 and g.friendly_fire and g.free_ammo and g.needs and not g.explore
assert g.wild_count==1.5 and math.isclose(g.supply_factor,2/9)
assert e.store(0).startswith("Saved")
before=e.tuning.copy()
genesis.command(G,["loadworld",0])
g=G.g;e=g.exp
assert before==e.tuning and e.level==3
print("PASS custom options and persistence")
for old,new in enumerate([0,2,3,4,4]):
 d=chronicle.read_slot(0)
 del d['tuning']
 d['level']=old
 js.localStorage.setItem(chronicle.STORAGE_PREFIX+'1',json.dumps(d))
 restored=chronicle.read_slot(1)
 assert restored["level"]==new and restored["tuning"]["permadeath"]==(old==4)
print("PASS migration of old tiers")
values=[]
for l in (1,2,3,4):
 genesis.launch(G,"Expedition",l)
 g=G.g;e=g.exp
 assert not g.explore and e.threat==2**l
 g.wound(10,g.fauna[0])
 assert math.isclose(100-g.hp,10*(1/.65)**(l-1))
 e.summon(5)
 c=g.ride
 assert c
 g.hit_car=-10
 g.car_damage(10)
 assert math.isclose((100-c.health)/c.damage,10*(1/.65)**(l-1))
 values.append([e.threat,100-g.hp,100-c.health,g.supply_factor,g.consumption])
 assert e.store(1).startswith("Saved")
for a,b in zip(values,values[1:]):
 for x,y,r in zip(a,b,(2,1/.65,1/.65,2/3,1/.7)):
  assert math.isclose(y/x,r)
print("PASS growth ratios",values)
genesis.launch(G,"Genesis II",4,tuning={'permadeath':True})
assert not G.g.exp.checkpoint and 'no world saves' in G.g.exp.store(1)
genesis.launch(G,"Genesis II",4)
assert G.g.exp.checkpoint
genesis.launch(G,"Ironman",0,tuning={'ammo':True})
assert not G.g.explore and not G.g.free_ammo and G.g.exp.permadeath
genesis.launch(G,'Expedition',0)
assert G.g.explore
print("PASS peaceful, permadeath, Ironman and Nightmare saving")
e=G.g.exp
e.summon(12)
c=G.g.ride
c.in_tunnel=True;c.speed=15
levels=sound.engine_levels(c)
assert all(levels[8:11]) and not any(levels[:8]) and G.sound.enabled
assert all(k in G.sound.sounds for k in ["railhorn","railclack","railsqueal","railwreck","railcouple","railmotor","railtunnel","railrattle"])
print("PASS locomotive audio",levels)
import numpy as np
for enabled in [False,True]:
 genesis.launch(G,'Expedition',2,tuning=dict(friendly=enabled,ammo=enabled))
 g=G.g;e=g.exp
 e.relocate(870.,110.,0.)
 e.people=[[0,870.,104.,100]]
 g.weapon=1
 g.rounds[1]=0 if enabled else 6
 g.t=8.
 g.shot_age=g.swap_age=g.smoke_age=3.
 assert g.fire(np.array([870.,g.floor+1.1,110.]),np.array([0.,0.,-1.]))
 assert (e.people[0][3]<100)==enabled,e.people
 assert g.rounds[1]==(g.capacity(1) if enabled else 5)
print("PASS live friendly fire and unlimited ammunition on and off")
`);
  assert.deepEqual(errors, []);
});
