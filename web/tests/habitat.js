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
import browser, genesis, arch, districts, districts2, island, land, math, random
import numpy as np, navigation as nav
from driving import Car
from fieldguide import CLEARINGS
G=browser.game
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
def start():
 global g
 np.random.seed(311)
 random.seed(311)
 G.start('sandbox')
 g=G.g
 g.weather_override=0.
def place(x,z,yaw=0):
 g.x,g.z,g.floor=x,z,nav.surface(x,z)
 g.pan=g.facing=yaw
 g.vx=g.vz=g.vertical=0.
 g.elev=-.14
def step(n, gas=1, fast=False):
 for j in range(n):
  if g.ride:g.tick(1/60,0,gas,fast)
  else:g.tick(1/60,gas*math.sin(g.pan),-gas*math.cos(g.pan),fast)
start()
assert len(g.fauna)==238
assert all(land.ground(x,z)>0 for sites in CLEARINGS.values() for x,z in sites)
place(-83.14,-118.8)
g.orbit=g.distance_goal=1.96
g.elev=-.088
g.t=1.
room=districts.scenes[3]
assert len(room.hearths)==2
for volume in room.hearths:
 for kind in (13,16):
  assert sum(room.part_owners.get(p)==volume and p[7]==kind for p in room.parts[0])==1
`);
  await shot('lodge');
  await py('g.t=1.45');
  await shot('flames');
  await py('g.gone=frozenset([districts2.LEGACY[room.hearths[1]]])');
  await shot('demolished');
  await py(`
start()
place(192,25,math.pi/2)
assert not g.swimming and g.floor>0
for j in range(240):
 step(1)
 if g.swimming:break
assert g.swimming and g.floor<-1,(g.x,g.z,g.floor)
step(55)
`);
  await shot('swim');
  await py(`
g.action(1,0,dodge=True)
g.action(0,1,throw=True)
step(50,1,True)
assert g.swimming and not g.dodging and not g.active and not g.firing and not g.aiming
assert g.stamina<.95 and g.shots==0,(g.stamina,g.shots)
rest=g.stamina
step(92,0)
assert g.stamina>rest
for j in range(900):
 step(1)
 if g.x>230 and g.floor>0:break
assert g.x>230 and not g.swimming,(g.x,g.z,g.floor)
print('PASS walk, swim, sprint, rest and walk ashore')
start()
place(208,32)
a=g.add_animal("raptor",206,24,0.6)
g.dx,g.dz=206.,16.
if hasattr(g,'rig'):del g.rig
step(12,0)
assert -.99<a.y<-.62 and g.beastfloor<-1.5 and g.swimming
assert nav.wading(208,7.89,origin=-1)<-1 and nav.wading(208,7.89,origin=3)>3
show()
print("PASS submerged dinosaur legs and distinct bridge heights")
start()
place(208,19)
step(192,1,True)
assert g.swimming and g.z<9 and g.z>5 and nav.surface(g.x,g.z)>3,(g.x,g.z,g.floor)
`);
  await shot('underpass');
  await py(`
step(270)
assert g.swimming and g.z<0,(g.x,g.z,g.floor)
for rig in (7,9,10):
 start()
 c=Car(rig,208,29,0)
 g.vehicles.append(c)
 g.board(c)
 assert g.ride is c
 for i in range(248):
  step(1)
  if c.z<0:break
 assert c.z<0 and c.health==100,(c.name,c.z,c.health)
 print('PASS',c.name,'under East bridge')
 g.handbrake=True
 step(120,0)
 assert g.transport() and not g.ride and g.swimming,(c.speed,g.x,g.z,g.floor)
 assert g.enterable() is c
 assert g.transport() and g.ride is c and not g.swimming
 show()
# The same span must continue to carry road traffic above the river.
start()
c=Car(0,184,7.89,math.pi/2)
g.vehicles.append(c)
g.board(c)
for j in range(300):
 step(1)
 if c.x>228:break
assert c.x>228 and c.health==100 and c.y>3,(c.x,c.z,c.y,c.health)
print("PASS east road deck")
genesis.launch(G,"Expedition",0)
g=G.g
e=g.exp
assert len(e.herds)==384
for i,(x,z,_) in enumerate(arch.SITES):
 e.relocate(x,z)
 for _ in range(14):e.migrate()
 count=sum(a.hp>0 and a.dist(g.x,g.z)<116 and hasattr(a,"breed") for a in g.fauna)
 assert count==25,(i,count)
print("PASS 238 residents, 384 migrants, 25 active near each regional centre")
assert len(nav.province.DELTA_SPANS)==10
for x,z,w,d in nav.province.DELTA_SPANS:
 assert nav.surface(x,z)>3.9 and land.ground(x,z)<-3,(x,z)
 for rig in (7,9,10):
  c=Car(rig,x,z,0.)
  assert c.fits(g,x,z,0.),(rig,x,z)
for model in (9,10):
 e.summon(model)
 c=g.ride
 assert c.rig==model
 x,z=c.x,c.z
 step(188)
 assert math.hypot(c.x-x,c.z-z)>36 and c.health==100,(model,c.x,c.z,c.health)
 show()
print("PASS ten Delta spans and two moving launches")
# Start the Red tide chapter at its checkpoint and reach the recorder by water.
genesis.launch(G,"Genesis",0)
g=G.g
e=g.exp
e.step=3
e.begin()
assert g.ride.rig==10
for i in range(348):
 step(1)
 if g.z<=e.goal[1]:break
assert math.dist((g.x,g.z),e.goal)<19 and g.ride.health==100,(g.x,g.z,e.goal)
show()
assert genesis.handle(G,"KeyE") and e.step==4
print("PASS Red tide recorder pickup by airboat")
# The timer used to put solid cargo directly in the airboat's path.
for event in (0,4,7):
 genesis.launch(G,"Genesis",0)
 g=G.g;e=g.exp
 e.step=3;e.begin()
 g.t=38.48;e.pulse=g.t+.095;e.event_id=event
 for _ in range(348):
  step(1)
  if g.z<=e.goal[1]:break
 x,z,kind=e.cache[-1]
 assert kind==event and abs(x-g.x)>3
 assert math.dist((g.x,g.z),e.goal)<19 and g.ride.health==100,(event,g.z,g.ride.health)
 assert genesis.handle(G,"KeyE") and e.step==4
 print("PASS Red tide supply clearance",event)
`);
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
});
