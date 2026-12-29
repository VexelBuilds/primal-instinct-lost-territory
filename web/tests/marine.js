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
import browser, genesis, huntpack, marine, random, math
from field import FAUNA_MENU
import numpy as np
from driving import Car
G=browser.game
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
 assert np.isfinite(g.pose).all()
def start(name="Tylosaurus",rig=None,passive=False,dist=15,river=34.):
 global g,a,c,events
 random.seed(311)
 np.random.seed(311)
 G.start("sandbox")
 g=G.g
 g.weather_override=0.
 g.t=8.
 g.explore=passive
 g.safety=g.grace=0.
 g.x,g.z,g.floor=208.,river,0.
 g.pan=g.facing=0.
 g.elev=-.08
 g.dx,g.dz=0.,0.
 g.fauna.clear()
 events=[]
 sound=g.sound_at
 def record(name,*args,**kw):
  events.append(name)
  sound(name,*args,**kw)
 g.sound_at=record
 c=None
 if rig is not None:
  c=Car(rig,g.x,g.z,0.)
  g.vehicles.append(c)
  g.board(c)
  g.elev=-.09
  assert c.fits(g,c.x,c.z,0.)
 else:
  g.enter_water()
  assert g.swimming and g.can_shoot
 a=huntpack.breed(g,huntpack.NAMES.index(name),208.,g.z-dist)
 assert a.marine==name
def step(n,side=0,gas=0):
 for _ in range(n):g.tick(1/60,side,gas)
def wait(mode):
 for j in range(400):
  if a.mode==mode:return
  step(1)
 raise AssertionError((a.marine,mode,a.mode,a.x,a.z,g.x,g.z,g.hp,g.can_hit(),g.grace,g.t,events))
G.start("sandbox")
g=G.g
assert len([q for q in g.fauna if q.kind=="mosa"])==16
g.sandbox("Fleet",9)
assert g.ride and g.ride.rig==9 and g.explore
g.sandbox("World",5)
assert not g.explore
for i in range(14,len(FAUNA_MENU)):
 g.sandbox("Fauna",i)
 animal=g.fauna[-1]
 assert animal.marine==("Mosasaurus" if i==14 else FAUNA_MENU[i])
 assert marine.water(g,animal.x,animal.z)
show()
step(300)
assert g.recovery or g.swimming or g.marine_focus or g.sea_ready>g.t
print("PASS Sandbox jet ski, hunting toggle and releases")
start(passive=True)
step(260)
assert not g.marine_focus and g.hp==100
for name,profile in marine.SPECIES.items():
 start(name)
 step(72)
 assert not g.marine_focus
 wait("windup")
 assert g.hp==100
 wait("breach")
 step(13)
 show()
 assert g.hp==100 and g.marine_focus is a
 step(11)
 assert g.hp==100-profile.bite*g.dino_damage,(name,a.mode,a.age,g.hp,events)
 wait("dive")
 assert all(s in events for s in ("deepgrowl","bowrush","breach","jawsnap","foamsplash")),events
 step(240)
 assert g.hp==100-profile.bite*g.dino_damage and not g.marine_focus
 print("PASS",name,"swimmer strike, cues and recovery")
for name,profile in marine.SPECIES.items():
 for rise in (False, True):
  start(name,river=390.)
  g.floor-=4.8
  wait("windup")
  assert g.submerged and abs(a.lock_y+g.dive_depth)<.25
  lock=a.lock_y
  g.dive_axis=int(rise)
  wait("breach")
  step(24)
  assert a.lock_y==lock and abs(a.y+.91*a.scale[1]-lock)<.25
  assert g.submerged and "jawsnap" in events
  assert g.hp==(100 if rise else 100-profile.bite*g.dino_damage),(name,rise,g.hp,g.floor,a.y)
  wait("dive")
  assert "bubbles" in events and "foamsplash" not in events and "breach" not in events
 print("PASS",name,"submerged strike and vertical evasion")
 start(name,river=63.)
 g.equip(3)
 g.dive_axis=-1
 step(84)
 g.dive_axis=0
 g.aiming=True
 wait("windup")
 step(29)
 # Centre the reticle on the chest at the current attack angle and depth.
 for _ in range(4):
  _,eye,_,_=G.r.camera(g)
  x,y,z=np.array([a.x,a.y+1.1*a.scale[1],a.z])-eye
  g.pan=math.atan2(x,-z)
  g.elev=math.atan2(y,math.hypot(x,z))
 show()
 assert g.submerged and g.muzzle[1]<0 and G.r.trigger(g)
 assert a.hp<a.full and g.confirm.startswith(name),(name,g.confirm,a.hp,g.dive_depth,eye,g.pan,g.elev,a.x,a.y,a.z,g.x,g.z,g.muzzle_event)
 step(2)
 show()
 assert g.hp==100 and g.traces and g.traces[-1][1][1]<0
 print("PASS",name,"submerged rifle hit")
start(rig=7,passive=True,river=63.)
assert g.transport() and g.swimming
g.dive_axis=-1
step(78)
g.dive_axis=0
step(30,1.)
g.dive_axis=1
step(100)
assert g.submerged and g.rise_blocked and g.enterable() is None
show()
step(125,-1.)
assert g.swimming and g.dive_depth==0 and not g.rise_blocked
print("PASS move beneath hull, blocked ascent and clear to surface")
start("Mosasaurus")
wait("windup")
g.dive_axis=-1
wait("dive")
assert g.submerged and g.hp==100 and "jawsnap" in events
print("PASS diving beneath a surface attack")
start("Mosasaurus")
wait("windup")
step(36)
`);
  await shot('warning');
  await py('wait("breach");step(14)');
  await shot('lunge');
  await py(`
start("Tylosaurus")
wait("windup")
step(110,1)
assert g.hp==100 and g.x>210,(g.x,g.hp)
start("Liopleurodon")
b=huntpack.breed(g,9,209.,18.)
wait("windup")
step(48)
assert b.mode=="swim"
a.hurt(g,32)
step(96)
assert g.hp==100 and not g.marine_focus
assert not marine.channel(g,208.,34.,188.,34.)
print("PASS lateral evasion, single active hunter, interrupt, blocked channel")
for rig in (7,10):
 start("Mosasaurus",rig)
 wait("breach")
 step(26)
 assert g.ride is c and 0<c.health<100 and abs(c.roll)>.09,(rig,c.health,c.roll)
 assert "hullstrike" in events
 show()
print("PASS speedboat and airboat strikes")
start("Tylosaurus",9)
wait("breach")
step(13)
`);
  await shot('jet');
  await py(`
step(20)
assert g.ride is None and g.recovery.marine and "skiimpact" in events
`);
  await shot('ejection');
  await py('step(25)');
  await shot('landing');
  await py(`
step(52)
assert g.swimming and g.enterable() is c
assert g.transport() and g.ride is c and not g.swimming
h=c.health
step(270)
assert c.health==h and not g.marine_focus
print("PASS ejection, splash, reboard and recovery interval")
for rig in (7,9,10):
 for turn in (False,True):
  start("Tylosaurus",rig,dist=48,river=64.)
  g.water_since=1
  c.speed=c.top
  for _ in range(160):
   step(1,.58 if turn and a.mode in marine.ATTACK else 0,1)
   if a.done:break
  assert a.done,(rig,turn,c.speed,a.mode)
  hit=("skiimpact" if rig==9 else "hullstrike") in events
  assert hit!=turn,(rig,turn,events)
  if hit:
   assert (g.ride is None)==(rig==9)
   assert c.health<100
print("PASS straight runs and evasive steering at speed on all three craft")
start("Sarcosuchus",9)
c.health=18
wait("breach")
step(120)
assert not c.health and g.swimming and not g.ride
show()
print("PASS disabled jet ski leaves rider swimming")
genesis.launch(G,"Expedition",1)
g=G.g
e=g.exp
e.summon(9)
for idx in huntpack.WATER_TYPES:
 e.ambush(idx)
 a=g.fauna[-1]
 assert a.marine==huntpack.NAMES[idx] and marine.water(g,a.x,a.z)
show()
print("PASS Genesis Delta releases")
`);
  assert.deepEqual(errors, []);
});
