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
  await page.keyboard.press('5');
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
import browser,genesis,island,navigation as nav,arch
G=browser.game
genesis.launch(G,'Expedition',0)
g=G.g
e=g.exp
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
def step(n,gas=0.,right=0.):
 for i in range(n):g.tick(1/60,right,gas)
import math,land
from driving import Car
from huntpack import mkcar
def place(k=0,x=191,z=30):
 global c
 e.relocate(x,z,math.pi/2)
 g.vehicles.clear()
 c=Car(k,x,z,math.pi/2)
 g.vehicles.append(c)
 g.board(c)
 g.weather_override=0.
def tool(i):return genesis.command(G,['recovery',i])
place()
c.speed=14
step(40,1)
print("entry",c.x,c.immersion,c.y,c.speed)
assert c.immersion>1.0 and c.y<0 and c.speed>5
`);
  await shot('spray');
  await py(`
step(80,1)
assert c.stalled and 0<c.flooding<.7 and c.y> -1.5
`);
  await shot('swamped');
  await py(`
step(340,1)
print("submerged",c.x,c.y,c.flooding,c.stalled,c.diving,g.oxygen)
assert c.stalled and c.diving and g.oxygen<1 and g.oxygen>.81
`);
  await shot('sinking');
  await py(`
assert e.store(0).startswith("Saved")
genesis.command(G,["loadworld",0])
g=G.g;e=g.exp;c=g.ride
assert c.stalled and c.diving
step(140)
assert c.sunk and c.y>=land.ground(c.x,c.z)-.03
hp,hull,air=g.hp,c.health,g.oxygen
g.oxygen=0
g.airless=2.999
g.explore=False
g.breathe(1/60)
assert g.hp<hp and c.health==hull
g.oxygen=air
g.explore=True
assert genesis.handle(G,"KeyE")
assert g.swimming and g.submerged and not g.ride and c in g.vehicles
g.dive_axis=1
step(155)
assert g.swimming and not g.submerged
print("PASS road entry, flooding, sink, save, exit and resurface")
g.dive_axis=0
e.relocate(184,30,-math.pi/2)
print(tool(3))
truck=next(v for v in g.vehicles if v.winch_truck)
g.board(truck)
assert truck.winch
print(tool(4))
assert g.tow_line
assert not e.store(0).startswith("Saved")
step(40)
g.pan=math.pi/2-.72
g.elev=-.6
`);
  await shot('recovery');
  await py(`
step(550)
print('wreck after recovery',c.x,c.z,c.y,c.immersion)
assert not g.tow_line and c.immersion<.1 and c.stalled
e.relocate(c.x,c.z+2)
print(tool(5))
assert not c.stalled and not c.sunk and c.health==100
print("PASS winching, repair and active tow save block")
for k in range(7):
 place(k,208,22)
 step(850)
 assert c.sunk and c.diving and c.y< -3, (k,c.y)
 show()
place(8,208,22)
c.y=c.altitude=8
c.airborne=True
g.lift_control=-1
step(780)
assert c.sunk and c.diving
g.lift_control=0
for n in (1,8,13):
 e.relocate(208,22)
 g.vehicles.clear()
 c=mkcar(g,n,g.x,g.z)
 g.board(c)
 step(810)
 assert c.sunk==(n==13),(n,c.y,c.sunk)
print("PASS seven original road chassis, helicopter, tank, amphibian and seaplane")
place(0,208,22)
c.health=48
step(590)
assert c.sunk
assert genesis.handle(G,'KeyE') and g.ride
assert genesis.handle(G,'KeyE') and g.swimming and c.glass_broken
assert tool(6).startswith("Salvaged") and not tool(6).startswith("Salvaged")
print("PASS jammed exit, break glass and single-use salvage")
place()
for i in range(3):print(tool(i))
assert c.snorkel and c.winch and c.waterproof
step(4)
show()
print("PASS snorkel, electrics and winch")
place(0,196.6,30)
step(180)
assert .12<c.immersion<.85 and not c.stalled and c.y<0,(c.immersion,c.y)
step(75,-1)
assert c.x<195.6 and not c.immersion and not c.stalled
place(0,197.5,30)
c.snorkel=True
step(180)
assert c.immersion>1 and not c.stalled,(c.immersion,c.y)
print("PASS shallow fording, reversing out and raised intake depth")
`);
  assert.deepEqual(errors, []);
});
