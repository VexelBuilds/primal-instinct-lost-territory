// Test the actual embedded Python and navigation grid in a clean offline profile.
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
import arch,browser,genesis,navigation as nav
from driving import Car
G=browser.game
def new(mode="Expedition"):
 global g,e
 genesis.launch(G,mode,0)
 g=G.g;e=g.exp
def load():
 global g,e
 genesis.command(G,["loadworld",1])
 g=G.g;e=g.exp
def save():
 msg=e.store(1)
 assert msg.startswith("Saved"),msg
def count(x,z,size=(.91,.56)):
 return sum(1 for b in nav.nearby(x,z) if abs(b[0]-x)+abs(b[1]-z)<1e-6 and b[2:4]==size)
def blocked(x,z,dx,dz,stop):
 e.relocate(x+dx*2.2,z+dz*2.2)
 u,v=g.walk_to(g.x,g.z,-dx*4.4,-dz*4.4)
 assert abs((u-x)*dx+(v-z)*dz-stop)<.005,(x,z,u,v,stop)
new()
assert len(g.crates)==62 and len(g.supplies)==16
for x,z,*_ in g.crates:
 assert count(x,z,(.685,.40))==1,(x,z)
med=(.48,.345)
for x,z in g.supplies:
 assert count(x,z,med)==1,(x,z)
for i,x,z in ((50,275,1),(52,-248,177),(53,254,-203)):
 assert nav.collide(x,z,nav.surface(x,z))==(x,z)
 cx,cz,_,_=g.crates[i]
 approach=-1 if i==52 else 1
 blocked(cx,cz,0,approach,.70)
 e.relocate(cx,cz+approach)
 assert g.near_crate()==i,(i,g.near_crate())
 g.cache_open[i]=g.t
 blocked(cx,cz,0,approach,.70)
blocked(32,19,0,1,.645)
e.relocate(32,20)
g.field_tick(.02,True)
assert (32,19) not in g.supplies and not count(32,19,med)
print("PASS original supplies: persistent and removable")
x,z,_=arch.SITES[0]
assert count(x-32+5.8,z-17-1.7,(.72,.54))==1
assert len(e.cache)>0 and all(count(x,z)==1 for x,z,_ in e.cache)
x,z=870.,87.
e.relocate(x,z+23)
assert nav.available(x,z)
e.trigger(0)
assert count(x,z)==1 and not nav.available(x,z)
for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
 blocked(x,z,dx,dz,1.21 if dx else .86)
car=Car(0,x,z+3,0)
car.y=nav.surface(x,z)
assert not car.fits(g,x,z,0)
g.floor+=3
assert not e.crate_in_reach(x,z)
g.floor-=3
barrier=[]
nav.add(x,z-.9,1,.12,0,g.floor,g.floor+2,False,tracked=barrier)
assert not e.crate_in_reach(x,z)
nav.remove_tracked(barrier)
assert e.crate_in_reach(x,z)
g.needs=True
g.capacity_pack=g.packsize+1
assert e.interact() and e.leftovers and count(x,z)==1
save()
load()
assert count(x,z)==1 and e.leftovers
blocked(x,z,0,1,.86)
g.capacity_pack=g.packsize+50
assert e.interact() and not count(x,z)
assert nav.available(x,z) and car.fits(g,x,z,0)
assert g.walk_to(x,z+2,0,-4)[1]<z-1.99
for k in (4,7):
 e.relocate(x,z+23)
 e.trigger(k)
assert count(x,z)==1 and e.cache[-2][:2]!=e.cache[-1][:2]
# A legacy save can still contain overlapping drops. Remove one by identity.
e.cache.append([x,z,7])
e.register_crate(e.cache[-1])
assert count(x,z)==2
e.relocate(x,z+1.5)
assert e.interact() and count(x,z)==1
new("Prehistoric")
assert not count(x,z) and not e.cache and count(32,19,med)==1
print("PASS new supplies: four sides, vehicles, partial loot, restore, duplicate drops, reset")
new()
g.explore=False
e.relocate(870,93)
g.dx,g.dz,g.beastfloor=870,87,4
g.rex_sleep=-1
g.t=1
g.speed=0
g.state="idle"
g.local_herd=[]
camp=e.deploy_part(14,g.dx,g.dz)
for _ in range(18):e.support()
assert camp[3]==150
g.state="charge";g.locked=True;g.speed=8
e.support();e.support()
assert camp[3]==140,camp
g.t+=2
g.gone=g.gone.union([camp[4]])
e.support()
assert camp[3]==140
print("PASS built drawbridge: idle, impact cooldown, raised deck")
new()
g.explore=False
spans={k:p for k,p in nav.province.TAGS.items() if p.material=="bridge"}
assert len(spans)==6
for tag,p in spans.items():
 for speed in (0,8):
  for _ in range(4):
   g.t+=2
   g.contacts_for(p.x,p.z,p.hi,0,"rex",speed)
 assert tag not in g.scars and tag not in g.gone,tag
tag=24000
p=spans[tag]
deck=lambda: nav.surface(p.x,p.z)
assert deck()==p.hi
e.relocate(p.x,p.z+23)
e.trigger(0)
assert count(p.x,p.z)==1
assert e.cache_solids[id(e.cache[-1])][0]==deck()
for _ in range(2):
 g.t+=2
 g.contacts_for(p.x,p.z,p.hi,0,"rex",8,charging=True)
assert tag in g.gone and deck()<p.hi
e.update_parts()
assert e.cache_solids[id(e.cache[-1])][0]==deck() and count(p.x,p.z)==1
e.relocate(870,110)
save()
new()
assert deck()==p.hi and tag not in g.gone
load()
assert tag in g.gone and deck()<p.hi
print("PASS 6 bridges and piers: idle, crossing, charge, collapse, new game, save/restore")
`),
  );
  assert.deepEqual(errors, []);
});
