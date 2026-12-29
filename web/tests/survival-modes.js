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
  // Exercise the same "E" dispatcher used during play. Relocations put the
  // player near a challenge. No success flags, counters or depth are granted.
  await py(`
import browser, genesis, random, math, numpy as np
G=browser.game
def launch(name,level=0):
 global g,e
 random.seed(319)
 np.random.seed(319)
 genesis.launch(G,name,level)
 g=G.g
 e=g.exp
 assert e.mode==name and not g.result,(e.mode,g.result)
 print('Testing',name)
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
def advance(n=1,x=0,z=0):
 for _ in range(n):
  if g.result:break
  g.tick(1/60,x,z)
def use():
 assert genesis.handle(G,'KeyE'),(e.mode,e.goal,g.x,g.z,g.floor,g.result)
def place(x,z):
 e.relocate(x,z)
 g.pan=g.elev=0
 g.dive_axis=0
 g.lift_control=0
def scan(marker,depth):
 # Approach from open water on the southern side of the habitat.
 x,z=e.goal
 place(x,z+21.)
 g.enter_water()
 assert g.swimming
 g.dive_axis=-1
 for _ in range(600):
  if g.dive_depth>=depth:break
  advance()
 g.dive_axis=0
 assert g.dive_depth>=depth,(g.dive_depth,depth,g.floor,g.result)
 for frame in range(780):
  if math.hypot(g.x-x,g.z-z)<3.8:break
  advance(1,max(-.42,min(.42,(x-g.x)*.53)),-1.)
 show()
 print('swam to',marker,g.x,g.z,g.dive_depth)
 assert g.dive_depth>=depth-.4 and math.hypot(g.x-x,g.z-z)<4,(marker,g.x,g.z,g.dive_depth,g.result)
 use()
 assert e.count==marker,(e.count,g.result)
def blue():
 launch("Deep Blue")
 assert g.ride.edition==15 and e.dive_kit
 scan(1,12.4)
 scan(2,8.9)
 e.summon(15)
 assert g.ride.edition==15 and g.ride.depth<.5
 use()
 assert e.count==2 and not g.result and g.ride.edition==15
 g.lift_control=-1
 advance(165)
 g.lift_control=0
 assert g.ride.depth>=8,(g.floor,g.ride.depth)
 show()
 use()
 assert g.result=="win" and e.count==3
 print("PASS Deep Blue dive, both flooded doorways, shallow rejection and sub scan")
def outbreak():
 launch("Outbreak")
 for i in range(3):
  place(*e.goal)
  advance(3)
  use()
  assert e.count==i+1,(e.count,e.goal,g.x,g.z)
  if i==1:assert e.people
 assert g.result=="win"
 launch("Outbreak")
 g.t=239.96
 advance(2)
 assert not g.result
 advance(2)
 assert g.result=="lost",g.result
 print("PASS Outbreak power, hospital rescue, extraction and deadline")
def kingdom():
 launch("Kingdom")
 place(-1740.,0.)
 for i,key in enumerate((2,0,4,16,17)):
  g.pan=i*math.tau/5
  report=e.build(key)
  assert len(e.bases)==i+1,report
 assert e.infrastructure()==5
 advance(3)
 assert not e.hold and not e.hires[1]
 report=e.diplomacy(2)
 assert e.hires[1]==1 and e.people,report
 advance(3)
 assert g.t+59<e.hold<=g.t+60
 show()
 # Step through the actual minute of defence and each of the four waves.
 advance(3570)
 assert not g.result and e.waves==4 and e.hold>g.t,(g.result,g.t,e.waves,e.hold)
 advance(40)
 assert g.result=="win",(g.result,g.t,e.waves,e.hold,e.infrastructure())
 print("PASS Kingdom five facilities, diplomacy, four waves and full defence timer")
def prehistoric():
 launch("Prehistoric")
 place(*e.goal)
 advance(48)
 use()
 assert e.mission_phase==1 and e.count==0 and g.variants[2]==12
 # Present a wounded prey animal in the path of a moving projectile.
 a=g.add_animal("raptor",g.x,g.z-3.,0)
 a.hp=1
 a.sedated=g.t+60
 advance(3)
 e.arrow(np.array([g.x,g.floor+1.,g.z]),np.array([0.,0.,-1.]))
 advance(8)
 assert not a.hp and e.count==1,(a.hp,e.count,a.y,g.floor)
 g.t=134.96
 advance(2)
 assert e.mission_phase==1 and not g.result
 advance(2)
 assert e.mission_phase==2
 use()
 assert g.result=="win"
 print("PASS Prehistoric nest, projectile hunt and day three return")
def iron():
 launch("Ironman",1)
 assert not g.explore
 assert not genesis.handle(G,'KeyE')
 place(*e.goal)
 use()
 assert g.result=="win"
 print("PASS Ironman frozen relay")
def days():
 launch("1000 Days",1)
 assert g.needs
 g.t=4499.96
 advance(2)
 assert e.level==1
 advance(2)
 assert e.level==2
 g.t=44999.96
 advance(2)
 assert not g.result and "1000" in e.objective()[0]
 advance(2)
 assert g.result=="win",g.result
 print("PASS 1000 Days timing boundaries at 100 and 1000 days")
failures=[]
for scenario in (blue,outbreak,prehistoric,iron,days,kingdom):
 try:scenario()
 except Exception as ex:
  import traceback
  print(traceback.format_exc())
  failures.append((scenario.__name__,repr(ex)))
assert not failures,failures
`);
  assert.deepEqual(errors, []);
});
