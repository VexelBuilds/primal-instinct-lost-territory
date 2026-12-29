// Real Expedition actors on an open runway. Freeze rendering between fixed-step observations.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.addInitScript(() => {
    const frame = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (f) =>
      frame((t) => {
        if (!window.manual || f.name !== 'tick') f(t);
      });
  });
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=960');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => {
    window.manual = true;
  });
  const py = (s) => page.evaluate((code) => crossTest.runPython(code), s);
  await py(`
import browser, genesis, numpy as np, navigation as nav
import awareness, fieldrules, species, huntpack
G=browser.game
genesis.launch(G,'Expedition',2)
g=G.g
e=g.exp
def reset(rank=2):
 fieldrules.apply(e,rank)
 e.relocate(870.,110.,0.)
 g.fauna=[]
 g.local_herd=[]
 g.t=12.
 g.free_pin()
 g.pack_gate={}
 g.hp=100
 g.next_pin=0
 g.safety=g.grace=0
 g.rex_sleep=500
 g.dx,g.dz=930.,173.
 g.next("patrol")
 g.release=-100.
 g.wild_phase=0
 g.pack_evidence=(0.,0.,-100.)
def step(n):
 for i in range(n):
  g.t+=1/60
  g.ecology(1/60)
times=[]
for rank in range(1,5):
 reset(rank)
 a=huntpack.breed(g,1,g.x,g.z+2.4)
 a.yaw=0
 step(10)
 assert a.seen and a.knows>g.t and a.look_until>g.t, (a.mode,a.last,a.seen,a.think,g.t)
 times.append(round(a.react_until-12.,2))
 assert a.watch_until-g.t>=awareness.persistence(g)-.3
 assert g.hp==100
 assert np.isfinite(species.pose(a,g.t)).all()
assert all(a>b for a,b in zip(times,times[1:])),times
print("PASS peripheral reaction times by tier",times)
for n in (0,1,2,3,5,7,huntpack.VELO):
 reset()
 a=huntpack.breed(g,n,g.x,g.z+2.4)
 a.yaw=0.
 modes=set()
 for tick in range(270):
  step(1)
  modes.add(a.mode)
  if g.hp<100 or g.pinned:break
 print(a.breed, sorted(modes),tick,g.hp)
 assert a.seen and (g.hp<100 or g.pinned), (a.breed,a.last,a.dist(g.x,g.z),a.y,a.yaw)
reset(0)
a=huntpack.breed(g,1,g.x,g.z+1.5)
step(180)
assert not a.seen and g.hp==100
print("PASS Peaceful hands-off")
reset(3)
group=[huntpack.breed(g,1,g.x+u,g.z+8.) for u in (-3.,0.,3.)]
step(27)
assert sorted(a.role for a in group)==[0,1,2],[(a.mode,a.seen,a.role) for a in group]
targets=set(awareness.intercept(a,g,g.x,g.z,a.dist(g.x,g.z)) for a in group)
assert len(targets)==3
print("PASS three coordinated approaches",targets)
a=group[0]
g.release=g.t-2.6
assert awareness.fooled(a,g)
for _ in range(2):
 g.t+=8.
 g.release=g.t-2.6
 awareness.fooled(a,g)
assert not awareness.fooled(a,g)
g.t+=58.
g.release=g.t-2.6
assert awareness.fooled(a,g)
print("PASS flare conditioning and recovery")
reset()
a=huntpack.breed(g,1,g.x,g.z+3.)
step(20)
assert a.seen
obs=a.observation
tag=9876750
nav.add(g.x,g.z+1.25,23,.2,0,-2,26,False,tag)
g.x+=1.6
step(130)
assert not a.seen and a.observation==obs and a.knows>g.t and g.hp==100,(a.mode,a.seen,a.observation,obs,a.last,a.x,a.z)
assert a.search_i>0
print("PASS cover interrupts tracking, directional search",a.last)
g.gone=frozenset(g.gone)|{tag}
g.x,g.z=a.x,a.z-2
step(22)
assert a.seen,(a.last,a.mode,a.yaw,a.x,a.z,g.x,g.z)
print("PASS reacquire after obstacle removal")
reset()
a=huntpack.breed(g,1,g.x,g.z+7.)
step(10)
assert a.seen
tag+=1
nav.add(g.x,g.z+3.5,2.2,.28,0,-2,26,False,tag)
nav.available.cache_clear()
flank=0.
for i in range(500):
 step(1)
 delta=abs(a.x-g.x)
 flank=max(flank,delta)
 assert delta>2.2 or abs(a.z-g.z-3.5)>.28
 if g.hp<100:break
assert flank>2.2 and g.hp<100,(a.mode,a.last,a.x,a.z,flank)
print('PASS obstacle detour and reacquisition',round(flank,2))
g.gone=frozenset(g.gone)|{tag}
reset()
a=huntpack.breed(g,1,g.x+4,g.z-2.)
# Rex faces away on open ground. Clear line of sight behind him and
# tackle a close blind spot, then repeat under his sleep protection.
g.rex_sleep=0.
g.dx,g.dz=g.x,g.z+4.
g.head=g.yaw=0.
g.beastfloor=g.floor
g.senses()
assert g.sees and g.ground_seen
g.rex_sleep=g.t+5.
g.senses()
assert not g.sees
print("PASS Rex rear awareness and sedation")
g.storm=.72
g.birds_ready=0.
g.flight_birds=None
nav.add(g.x+1.1,g.z-2,.28,.28,0,0,24,True,9876760)
for i in range(29):
 awareness.imprint(g,g.x,g.floor,g.z-2,0.,.34)
assert g.flight_birds and len(g.predator_tracks)==26
assert all(len(row)==4 for row in g.tracks)
g.t+=.5
G.r.animate(g,1/60)
G.draw()
assert G.r.ctx.error=='GL_NO_ERROR'
print('PASS mud tracks and startled birds in WebGL')
`);
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
});
