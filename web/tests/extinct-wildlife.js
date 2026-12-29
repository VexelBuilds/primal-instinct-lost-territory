const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const out = process.argv[3];
  if (out) require('node:fs').mkdirSync(out, { recursive: true });
  await page.setViewportSize({ width: 1280, height: 720 });
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.addInitScript(() => {
    const frame = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (f) =>
      frame((t) => {
        if (!window.manual || f.name !== 'tick') f(t);
      });
  });
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => {
    window.manual = true;
  });
  const py = (s) => page.evaluate((code) => crossTest.runPython(code), s);
  const shot = async (name) => {
    await py('show()');
    if (out) await page.screenshot({ path: require('node:path').join(out, name + '.png') });
  };
  await py(`
import browser, genesis, arch, marine, species, research, json
import numpy as np
G=browser.game
def start(name='Expedition'):
 global g,e
 genesis.launch(G,name,0)
 g=G.g
 e=g.exp
 g.weather_override=0.
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
 assert np.isfinite(g.pose).all()
def step(n):
 for _ in range(n):g.tick(1/30)
start()
for site in range(8):
 e.drop(13+site)
 step(65)
 assert e.wild_actors and len(e.wild_actors)<=21
 assert all(np.isfinite(species.pose(a,g.t)).all() for a in e.wild_actors.values())
 show()
 print('PASS',arch.EXT_SITES[site][2],len(e.wild_actors))
start()
g.x,g.z,g.floor=870.,30.,4.
g.pan=g.facing=0.
a=research.hatch(g,"Utahraptor",870.,27.)
for i in range(5):e.research(i)
assert a.sedated>g.t and e.tracked==a and e.brood>0 and 'Utahraptor' in e.sampled
g.t+=21
step(1)
assert e.companion and e.companion.bonded
for i in range(3):
 g.t+=23
 step(1)
 e.research(5)
assert e.bond==3 and e._growth()==1
e.research(7)
step(2)
assert e.mounted and g.saddle>0
`);
  await shot('utahraptor-saddle');
  await py(`
e.research(7)
assert not e.mounted and not g.saddle
e.research(6)
assert e.guard
e.field_restore(json.loads(json.dumps(e.field_save())))
assert e.companion and e.guard and e.bond==3
e.research(8)
assert not e.companion
print('PASS sedate, sample, tag, egg, hatch, train, ride, guard, restore, release')
for name in marine.EXPANDED:
 start()
 g.fauna.clear()
 g.x,g.z,g.floor=208.,63.,0.
 g.enter_water()
 g.pan=g.facing=0.
 g.elev=-.04
 g.floor-=1.4
 a=research.hatch(g,name,208.,48.)
 g.explore=False
 g.sea_ready=g.grace=g.safety=0
 g.water_since=-5.
 for _ in range(170):
  step(1)
  if a.mode=='windup':break
 assert a.mode=='windup',(name,a.mode,g.hp)
 step(19)
 show()
 step(35)
 assert g.hp==100-marine.HUNTERS[name].bite,(name,g.hp)
 print('PASS underwater',name)
start("Predator Evolution")
step(1)
initial=e.pet.scale[0]
for k in range(10):
 g.t+=.61
 a=research.hatch(g,'Gallimimus',g.x,g.z-1.31)
 a.x,a.y,a.z=g.x,g.floor,g.z-1.31
 a.hp=22
 e.evolve_bite()
 e.field_tick(1/30)
assert e.count==10 and e.pet.scale[0]>initial and g.result
print('PASS growth from hatchling to apex')
`);
  assert.deepEqual(errors, []);
});
