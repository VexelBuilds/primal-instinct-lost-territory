// Exercise Fleet actions with the live collision map in an isolated offline profile.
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
import browser,genesis,math,navigation as nav,random
G=browser.game
random.seed(32)
def expedition():
 global g,e
 genesis.launch(G,'Expedition',0)
 g=G.g;e=g.exp

def summon(n):
 return genesis.command(G,['vehicle',n])
def step(n,gas=0):
 for _ in range(n):g.tick(1/30,0,gas)
def show():
 G.r.animate(g,1/30)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
expedition()
for i in (5,6,7,8,11):
 e.relocate(275,-.4)
 assert g.context()[:2]==('door',10000)
 assert 'ready' in summon(i)
 c=g.ride
 x,z=c.x,c.z
 assert c.edition==i and c.fits(g,x,z,c.yaw),(i,x,z)
 assert z>0 and not nav.blocked(275,4.9,-.4,x,4.9,z,gone=g.gone)
 step(21,1)
 assert math.hypot(c.x-x,c.z-z)>.2,(i,c.x,c.z)
 assert c.z>0
 step(18)
 assert g.transport() and g.ride is None
show()
print('PASS five Fleet drops near a closed Fort Sentinel door with throttle and exit')
expedition()
e.relocate(212,-45)
g.enter_water()
g.dive_axis=-1
step(75)
assert g.submerged
old=(g.x,g.floor,g.z,list(g.vehicles))
for i in (5,6,7,8,11):
 assert 'Surface' in summon(i)
 assert old==(g.x,g.floor,g.z,g.vehicles) and not g.ride
assert 'ready' in summon(15) and g.ride.edition==15
print('PASS submerged land drops leave the fleet and diver unchanged, sub remains available')
def launch(x,z):
 expedition()
 e.relocate(x,z,math.pi)
 assert 'ready' in summon(8)
 assert g.ride.edition==8
 return g.ride
c=launch(208,-5)
step(48,1)
assert 4<c.z<10 and c.y==0,(c.x,c.y,c.z)
g.handbrake=True
step(22)
assert g.transport() and not g.ride and g.swimming
step(5)
assert g.floor<0 and g.enterable() is c and g.transport() and g.ride is c
step(55,1)
assert c.z>13 and c.y==0,(c.z,c.y)
show()
print('PASS amphibian under the East bridge, braking, swim exit and reboarding')
for x,z,limit in ((214.94,-5,3.5),(207,-62,-50)):
 c=launch(x,z)
 step(102,1)
 assert z+3<c.z<limit and c.y==0 and c.speed==0,(c.x,c.y,c.z,c.speed)
 stop=c.z
 step(24,-1)
 assert c.z<stop-1
print('PASS amphibian stops at a bridge support and a low pier and reverses free')
`),
  );
  assert.deepEqual(errors, []);
});
