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
  await page.click('#field-open');
  await page
    .locator('#field button')
    .filter({ hasText: /^Genesis II/ })
    .first()
    .click();
  await page.waitForSelector('#game[data-mode=playing]');
  await page.evaluate(() => {
    window.manual = true;
  });
  const py = (s) => page.evaluate((code) => crossTest.runPython(code), s);
  const shot = async (name) => {
    await py('show()');
    if (out) await page.screenshot({ path: require('node:path').join(out, name + '.png') });
  };
  await py(`
import browser,genesis,arch,navigation as nav,json,math,random,numpy as np
G=browser.game
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
def launch(i,l=0):
 global g,e
 random.seed(318)
 np.random.seed(318)
 genesis.launch(G,genesis.MODES[i],l)
 g=G.g
 e=g.exp
 assert e.mode==genesis.MODES[i]
 print("launch",e.mode)
def step(n=3,x=0,z=0):
 for j in range(n):g.tick(1/60,x,z)
 show()
import railway
launch(1)
def key(k):assert genesis.handle(G,'Key'+k),k
e.summon(12)
c=g.ride
step()
print("start",g.x,g.z,g.floor,c.cars)
`);
  await shot('depot');
  await py(`
g.pan=c.yaw+math.pi+.66;g.elev=-.18
step()
`);
  await shot('nose');
  await py(`
key("P")
step(5)
`);
  await shot('cab');
  await py(`
key("Y");key("J");key("U")
step(176,0,1)
assert c.rail_walk and c.rail_v>7,c.rail_v
print("PASS walk",c.rail_v)
key("E")
`);
  await shot('coach');
  await py('key("X");step(3)');
  await shot('roof');
  await py(`
g.aiming=True
step(70)
assert G.r.trigger(g)
print("PASS rooftop shooting")
g.aiming=False
step(7)
`);
  await shot('aim');
  await py(`
key("X");step(170,0,1)
assert 15<c.rail_v<23
key("E")
key("U")
step(315,0,1)
print("speed",c.speed)
assert c.speed>18
key("U");step(204,0,1)
assert c.speed>16 and c.rail_v>8
key("U")
print("PASS medical, walks in motion")
for j in range(3000):
 if c.in_tunnel:break
 g.tick(1/60,0,1)
assert c.in_tunnel,(c.rail_s,c.speed,c.x,c.z)
print("PASS switch and tunnel",c.rail_s)
show()
`);
  await shot('tunnel');
  await py(`
for j in range(1650):
 if c.rail_s<110:break
 g.tick(1/60,0,1)
assert c.rail_s<110
key("J")
for j in range(3000):
 if c.rail_off:break
 g.tick(1/60,0,1)
assert c.rail_off and c.speed==0,(c.x,c.z,c.rail_s)
print("PASS complete lap and derailment")
g.pan=c.yaw+.73;g.elev=-.27
show()
`);
  await shot('trestle');
  await py(`
key("K")
assert not c.rail_off
key("N");key("N")
assert c.cars==7
assert e.store(2).startswith("Saved")
print(genesis.command(G,["loadworld",2]))
g=G.g;e=g.exp;c=g.ride;step()
assert c.cars==7 and not c.rail_breach
step(305,0,1)
assert c.speed>10
g.handbrake=True
step(191)
assert abs(c.speed)<.3
g.handbrake=False
key("E")
assert not g.ride
print("PASS repairs, detachment, save, brakes and exit")
launch(1)
e.summon(12)
c=g.ride
key("U")
def car_action(i):
 c.rail_v=i*railway.SPACING
 step(1)
 key("E")
g.stamina=.35
g.hp=50
car_action(1)
assert g.stamina==1
car_action(2)
assert 89<=g.hp<91
ammo=g.stock[g.weapon]
car_action(3)
assert g.stock[g.weapon]==ammo+18
c.health=58
car_action(4)
assert c.health==85
c.fuel=20
car_action(6)
assert c.fuel==c.fuel_capacity
car_action(7)
assert e.sensor>=g.t+39
from driving import Car
x,z,a=railway.position(c,5)
bike=Car(3,x+4,z,a)
g.vehicles.append(bike)
car_action(5)
assert c.cargo_id==g.vehicles.index(bike),(c.cargo_id, bike.model,bike.length)
step(2)
assert abs(bike.x-x)<.1 and bike.y>5
# Replacing other vehicles should never move the cargo link.
e.summon(3)
assert g.ride is not c and g.vehicles[c.cargo_id] is bike
e.summon(12)
assert g.ride is c and g.vehicles[c.cargo_id] is bike
key("U")
c.rail_v=5*railway.SPACING
step(2)
assert e.store(2).startswith("Saved")
genesis.command(G,["loadworld",2])
g=G.g;e=g.exp;c=g.ride
assert c.rail_walk and c.cargo_id>=0,c.cargo_id
step(3)
bike=g.vehicles[c.cargo_id]
car_action(5)
assert c.cargo_id==-1 and math.hypot(bike.x-x,bike.z-z)>4.9,(c.cargo_id,bike.x,x)
print("PASS all carriage services and flatbed save, reload and unload")
import huntpack
g.explore=False
g.grace=-1
def hit(i):
 x,z,_=railway.position(c,i)
 d=huntpack.breed(g,huntpack.VELO,x,z)
 d.y=c.y
 g.local_herd=[d]
 railway.impacts(e,c)
 return d
hit(4)
assert c.damage_cells[4]<100
c.damage_cells[6]=10
hit(6)
assert c.cars==6 and c.damage_cells[6]==0
c.speed=21.
d=hit(0)
assert d.hp<=0
print('PASS carriage damage, tanker explosion and collision')
`);
  assert.deepEqual(errors, []);
});
