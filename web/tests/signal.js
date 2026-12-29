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
import browser,genesis,math,random,numpy as np,chronicle
G=browser.game
random.seed(841)
np.random.seed(841)
genesis.launch(G,"Genesis II",0)
g=G.g
e=g.exp
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=="GL_NO_ERROR"
def state():
 return (e.step,round(g.x,2),round(g.z,2),round(g.floor,2),g.t,g.hp,g.result,e.goal,e.message,getattr(g.ride,'edition',None))
def go(x,z,tol=.85):
 i=e.step
 for _ in range(1650):
  d=math.hypot(x-g.x,z-g.z)
  if e.step!=i or d<=tol:return
  g.tick(1/30,(x-g.x)/d,(z-g.z)/d,True)
 raise AssertionError(("route",x,z,state()))
def wait(test,n=1600,gas=0):
 for _ in range(n):
  if test():return
  g.tick(1/30,0,gas)
 raise AssertionError(("timeout",state()))
def use(j=False):
 if not genesis.handle(G,'KeyJ' if j else 'KeyE'):g.transport()
def check(i):
 print("step",state())
 assert e.step==i and not g.result,state()
 assert chronicle.read_slot(3)["world"]["step"]==i
 show()
def route(i):
 check(i)
 if i==0:wait(lambda:not e.chute);go(*e.goal);use()
 elif i==1:go(*e.goal);use()
 elif i==2:go(*e.goal)
 elif i==3:go(*e.goal,3);use()
 elif i==4:go(846,-853,.28);go(*e.goal);use()
 elif i==5:
  go(894,-854,.28);go(*e.goal,.52);use()
  wait(lambda:e.step==6,340)
 elif i==6:
  go(870,182,1.4);use()
  assert g.ride,state()
  wait(lambda:e.step==7,800,1)
 elif i==7:wait(lambda:e.step==8,1050,1)
 elif i==8:
  g.dive_axis=-1
  wait(lambda:g.dive_depth>=11.1,350)
  g.dive_axis=0
  go(*e.goal,3)
  use()
 elif i==9:
  use()
  g.dive_axis=1
  wait(lambda:e.step==10,320)
  g.dive_axis=0
 elif i in (10,18):
  go(*e.goal)
  use()
  wait(lambda:e.step>i,840)
 elif i==11:
  go(-1740,-27)
  g.aiming=True
  for j in range(60):g.tick(1/30)
  a=e.boss
  for j in range(5):
   for _ in range(4):
    _,eye,_,_=G.r.camera(g)
    x,y,z=next(np.array(p) for b,p,r,h in g.target_volumes() if b is a)-eye
    g.pan=math.atan2(x,-z);g.elev=math.atan2(y,math.hypot(x,z))
   show()
   print("Shot",G.r.trigger(g),g.can_shoot,g.shots,g.confirm,g.variants,g.rounds[4],a.sedated,a.hp)
   for k in range(48):
    g.tick(1/30)
    if e.step==12:g.aiming=False;return
  raise AssertionError((state(),a.x,a.y,a.z,a.hp,g.confirm,g.weapon))
 elif i==12:go(-870,-850);go(-894,-850,.25);go(*e.goal);use()
 elif i==13:go(-894,-851);go(-870,-851);go(*e.goal);use()
 elif i==14:go(*e.goal)
 elif i==15:
  g.lift_control=1
  wait(lambda:e.step==16,650,1)
  g.lift_control=0
 elif i==16:go(-24,-1703,.24);go(*e.goal);use()
 elif i==17:
  # Swim around the rescue cache that floats between us and the harbour.
  go(42,1740);go(39,1744);go(25,1744);use()
 elif i==19:go(*e.goal);use()
`);
  for (let i = 0; i < 20; i++) {
    await py('route(' + i + ')');
    await shot('pass' + i);
  }
  await py(`
assert g.result=="win" and e.ending=="Extraction",state()
outcomes={e.resolution(False)}
for charges,archive in [(1,1),(0,0),(0,1)]:
 e.choices.update(charges=charges,archive=archive,spared=True)
 outcomes.add(e.resolution(True))
e.people.clear()
outcomes.add(e.resolution(True))
assert outcomes==set(range(5))
print("PASS all 20 objectives by movement and actions, five ending rules")
`);
  assert.deepEqual(errors, []);
});
