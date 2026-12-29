// Exercise the original island systems inside an expansion world save.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=960');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() =>
    crossTest.runPython(`
import browser, genesis, chronicle, json, navigation as nav
from js import localStorage
G=browser.game
def launch(slot=None):
 global g,e
 if slot is None:
  genesis.launch(G,"Expedition",1)
 else:
  assert genesis.command(G,["loadworld",slot])=="Expedition"
 g=G.g;e=g.exp
def save(slot):
 msg=e.store(slot)
 assert msg.startswith("Saved"),msg
def test_pickup(present):
 assert ((32,19) in g.supplies)==present
 assert sum(b[:4]==(32,19,.48,.345) for b in nav.nearby(32,19))==int(present)
launch()
test_pickup(True)
e.relocate(32,20)
kits=g.kits
g.field_tick(.02,True)
assert g.kits==kits+1
test_pickup(False)
g.craft("Backpack")
g.craft("Shelter")
camps=list(g.camps)
assert g.capacity_pack==112 and len(camps)==1
e.relocate(86,23)
g.visit()
assert 0 in g.visited
e.relocate(275,.4)
door=nav.province.BUILDINGS[0].door
assert g.context()[:2]==("door",door)
g.interact_field()
assert door in g.doors
e.relocate(275,-7)
guns=set(g.unlocked); stock=list(g.stock)
assert guns and sum(stock)
for action in ("Claim","Generator","Gun locker","Barricade","Store"):
 g.base_action(action)
assert not g.unlocked and not sum(g.stock)
g.ram_point=(0,-2.29)
g.shatter(nav.FENCE)
assert g.broken
g.destination=1
save(0)
for i in range(2):
 launch(0)
 test_pickup(False)
 assert g.home==0 and g.capacity_pack==112 and g.camps==camps
 assert 0 in g.visited and g.destination==1
 assert g.builds[0]=={"Generator","Gun locker","Barricade"}
 assert g.power[0]==100 and 0 not in g.dark
 assert door in g.doors and door in g.gone and g.broken and nav.FENCE in g.gone
 assert len(g.obstacles)==1
 barrier=g.obstacles[900000]
 assert sum(b[9]==900000 for b in nav.nearby(barrier.x,barrier.z))==1
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=="GL_NO_ERROR"
 save(0)
g.base_action("Store")
assert g.unlocked==guns and g.stock==stock and not g.lockers
e.relocate(32,20)
g.field_tick(.02,True)
assert g.kits==kits+1
print("PASS world reload: pickup, locker, pack, shelter, visit, power, door, barricade and fence")
save(1)
old=chronicle.read_slot(1)
old.pop("island")
for k in ("capacity_pack","home","driven","day_start","sky_lock"):
 old["vitals"].pop(k)
localStorage.setItem(chronicle.STORAGE_PREFIX+"1",json.dumps(old))
launch(1)
assert g.kits==kits+1 and g.capacity_pack==100 and not g.obstacles and g.broken
launch()
test_pickup(True)
assert not g.broken and not g.obstacles and not g.lockers
print("PASS older slot fallback and new game reset")
`),
  );
  assert.deepEqual(errors, []);
});
