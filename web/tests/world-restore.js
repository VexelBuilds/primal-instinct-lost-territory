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
import chronicle,js
launch(10)
for n in range(20):
 launch(10)
 if n==7:e.chapter(6);g.board(next(v for v in g.vehicles if getattr(v,'edition',None)==6 and abs(v.z-180)<2))
 e.chapter(n)
 before=len(g.vehicles)
 e.choices["cheat"]=True
 for j in range(2):
  if not j:
   assert genesis.command(G,["retry2",0])=="Chapter restarted"
  else:
   G.switch("lost")
   G.start()
  g=G.g;e=g.exp
  assert e.step==n and e.mode=="Genesis II" and "cheat" not in e.choices,(n,e.mode,e.step)
  assert len(g.vehicles)==before,(n,len(g.vehicles),before)
  if n in (7,9,15):assert g.ride
  step(3)
 print("PASS restart & death recovery",n+1)
launch(1)
e.drop(13)
e.outfit(9)
step(30)
e.summon(15)
c=g.ride
c.y=g.floor=-6
c.depth=6
c.diving=True
c.cab_view=True
c.flood=.125
c.health=71
e.deploy_part(15,876,-847)
expected=(len(e.folk),len(g.vehicles),len(e.bases),g.weapon,g.kit.copy())
assert e.store(1).startswith("Saved")
genesis.command(G,["loadworld",1])
g=G.g;e=g.exp
assert g.ride and g.ride.cab_view and g.ride.depth==6 and g.ride.health==71 and g.ride.flood==.125
assert e.posts and g.weapon==g.pending==2
assert expected==(len(e.folk),len(g.vehicles),len(e.bases),g.weapon,g.kit.copy())
step(14)
print("PASS sub, equipment, cabin, NPC and settlement recovery")
launch(11,1)
for days in [100,200,300,900]:
 g.t=days*45-.01
 step(4)
 assert e.store(1).startswith("Saved")
 assert chronicle.read_slot(1)["level"] == min(4,1+days//100)
js.localStorage.setItem(chronicle.STORAGE_PREFIX+"2","invalid")
assert genesis.command(G,["loadworld",2]).startswith("Find")
print("PASS late game saves and malformed data")
`);
  assert.deepEqual(errors, []);
});
