// Focused objective, timer, recovery and transport checks in a clean local profile.
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=960');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() =>
    crossTest.runPython(`
import browser,genesis,navigation as nav,json
G=browser.game
from math import sin,cos,pi,hypot
from js import localStorage
def start(i,l=0):
 global g,e
 browser.command(json.dumps(['launch',i,l]))
 g=G.g;e=g.exp
def step(n=3,gas=0):
 for i in range(n):g.tick(.015,0,gas)
 G.r.animate(g,.015)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
localStorage.setItem(genesis.SAVE,'{')
assert genesis.restore() is None
start(0)
assert genesis.restore()['step']==0
# Move to the clinic, enter through the gap and check the first objective with E.
e.relocate(838,-173)
step(180,-1)
print('clinic',g.x,g.z,e.goal)
assert abs(g.z-e.goal[1])<6 and genesis.handle(G,'KeyE') and e.step==1
step(100,1)
print('convoy entered',g.z,g.ride.speed)
start(4)
for i in range(2):
 e.relocate(*e.goal);genesis.handle(G,'KeyE');step()
assert g.result=='win'
start(8)
g.t=179.99;step()
assert g.result=='lost'
start(8)
e.relocate(*e.goal);genesis.handle(G,'KeyE');step()
assert g.result=='win'
start(7,1)
g.t=4499.98;step()
assert g.result=='win'
start(6)
for i in range(5):
 e.action_at=-1
 a=genesis.breed(g,6,g.x+1,g.z);a.hp=15
 e.interact();step()
assert g.result=='win',(e.count,g.result)
start(5)
for i in range(5):
 g.pan=i*1.24
 a=genesis.breed(g,i,g.x+5*sin(g.pan),g.z-5*cos(g.pan));a.y=g.floor
 e.interact();step()
assert g.result=='win',(e.photos,g.result)
start(9)
for i in range(3):
 e.relocate(*e.goal)
 assert e.interact();step()
assert g.result=='win'
start(2)
step(2450,1)
assert g.result=='win',(g.z,g.ride)
start(1)
e.summon(0);g.lift_control=1;step(275,1)
assert g.ride.altitude>15
genesis.handle(G,'KeyU')
step(1230)
assert not e.chute and abs(g.floor-nav.surface(g.x,g.z))<.05
print('Parachute landing confirmed',g.floor)
start(1)
g.kit['Scrap']=0
e.drop(0)
x,z,i=e.cache[0];e.relocate(x+1.5,z)
assert e.interact()
assert g.kit['Scrap']>=8
assert e.kit(7)=='Board a vehicle first'
e.summon(0)
g.ride.health=41
assert 'active' in e.kit(7) and g.ride.health==100
step()
print('PASS boundary checks')
`),
  );
});
