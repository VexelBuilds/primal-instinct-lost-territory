// Real rendered instance data, bridge geometry and player movement in a clean profile.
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
import browser,genesis,numpy as np,navigation as nav
G=browser.game
G.start("island")
g=G.g
g.t=3
sal=G.r.drawSalvage.__globals__
class Observe:
 def write(self,data):
  self.rows=np.frombuffer(data,dtype="f4").reshape(-1,18)
  original.write(data)
original=sal["_salBuf"]
observer=sal["_salBuf"]=Observe()
def show():
 observer.rows=[]
 G.r.animate(g,1/60);G.draw()
 assert G.r.ctx.error=="GL_NO_ERROR"
def check_mark(tag):
 p=nav.province.TAGS[tag]
 g.x,g.z,g.floor,g.pan,g.elev=p.x,p.z+1,p.hi,0,-.19
 g.scars.clear()
 show()
 count=len(observer.rows)
 g.strike_panel((p.x,p.hi,p.z),1)
 assert g.scars.get(tag)==10,(tag,g.scars)
 show()
 assert len(observer.rows)==count+5
 marks=observer.rows[-5:]
 # Each box has three oriented basis vectors. Check both vertical extremes.
 extents=np.abs(marks[:,[4,7,10]]).sum(axis=1)*.5
 delta=np.max(abs(marks[:,1]-p.hi)+extents)
 assert delta<.021,(tag,delta)
 assert max(marks[:,3:12].flatten())<.35
 print("PASS",tag,"max vertical displacement",round(float(delta),4))
try:
 for tag in (24010,24011,24003,24000,24001,24002):
  check_mark(tag)
finally:
 sal["_salBuf"]=original
for tag in (24000,24001,24002):
 p=nav.province.TAGS[tag]
 x,z,h=p.x,p.z,p.hi
 g.x,g.z,g.floor=x,z,h
 u,v=(0,1) if p.w>p.d else (1,0)
 for side in (-1,1):
  a,b=u*side,v*side
  def across():
   xx,zz=g.walk_to(x,z,5.5*a,5.5*b)
   return (xx-x)*a+(zz-z)*b
  assert 3.80 < across() < 3.95,(tag,side,across())
  assert nav.blocked(x,h+1.055,z,x+5*a,h+1.055,z+5*b)
  assert not nav.blocked(x,h+1.52,z,x+5*a,h+1.52,z+5*b)
  assert not nav.blocked(x,.4,z,x+5*a,.4,z+5*b)
  assert all(abs(q-r)<.01 for q,r in zip(g.walk_to(x,z,8*b,8*a),(x+8*b,z+8*a)))
 previous=g.gone
 g.gone=previous.union([tag])
 assert across()>5.4
 g.gone=previous
print("PASS guardrails, walking both ways, gaps, water passage and collapsed spans")
genesis.launch(G,"Expedition",0)
g=G.g
b=nav.province.BUILDINGS[0]
g.exp.relocate(b.x,b.z)
g.base_action("Claim")
for name,x,z,w,d,h in (("Generator",b.x+2.18,b.z+b.d-1,.605,.44,1.035),("Gun locker",b.x,b.z-b.d+.62,.975,.425,2.22)):
 g.exp.relocate(x,z)
 cost=g.kit["Scrap"]
 g.base_action(name)
 assert name not in g.builds[0] and g.kit["Scrap"]==cost
 g.exp.relocate(b.x,b.z)
 g.base_action(name)
 assert name in g.builds[0]
 g.sync_fixtures()
 assert sum(1 for item in nav.nearby(x,z) if item[:4]==(x,z,w,d))==1
 sign=-1 if name=="Generator" else 1
 _,stop=g.walk_to(x,z+sign*1.5,0,-sign*1.5)
 assert abs((stop-z)*sign-d-.30)<.005,(name,z,stop)
assert g.exp.store(1).startswith("Saved")
genesis.command(G,["loadworld",1])
assert nav.collide(x,z,b.y)!=(x,z)
genesis.launch(G,"Expedition",0)
assert nav.collide(x,z,b.y)==(x,z)
print("PASS installation clearance, collision, fixture reload and reset")
`),
  );
  assert.deepEqual(errors, []);
});
