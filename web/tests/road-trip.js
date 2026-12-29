// Offline, repeatable contact tests. Set the starting pose, then step the
// actual collision, steering, predator and flight code at fixed intervals.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.addInitScript(() => {
    const frame = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (f) =>
      frame((t) => {
        if (!window.manual || f.name !== 'tick') f(t);
      });
  });
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=960');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => {
    window.manual = true;
  });
  const py = (s) => page.evaluate((code) => crossTest.runPython(code), s);
  await py(`
import browser, genesis, math, random, numpy as np, navigation as nav
from driving import Car
G=browser.game
def show():
 G.r.animate(G.g,1/65)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
def sandbox():
 global g
 G.start('sandbox')
 g=G.g
def place(x,z):
 g.x,g.z,g.floor=x,z,nav.surface(x,z)
 g.vx=g.vz=0
def walk(dx,dz,n):
 for j in range(n):
  g.t+=1/65
  g.move(1/65,dx,dz,True,False)
sandbox()
g.cache_open[50]=1
for b in nav.province.BUILDINGS:
 p=nav.province.TAGS[b.door]
 place(p.x,p.z+0.59)
 assert g.walk_to(g.x,g.z,0,-2.1)[1]>p.z
 assert g.context() and g.context()[:2]==('door',b.door),b.name
 g.interact_field()
 assert g.walk_to(g.x,g.z,0,-2.1)[1]>p.z
 g.t+=0.4
 assert g.walk_to(g.x,g.z,0,-2.1)[1]<p.z-1
 assert g.walk_to(p.x,p.z-1.2,-1.7,0)[0]>p.x-0.9
 place(p.x,p.z-0.8)
 g.interact_field()
 assert b.door not in g.gone
 assert g.walk_to(g.x,g.z,0,2.1)[1]<p.z
 g.interact_field()
 g.t+=.4
 assert g.walk_to(g.x,g.z,0,2.1)[1]>p.z+1
 assert g.walk_to(p.x,p.z+1.2,-1.7,0)[0]>p.x-0.9
show()
sandbox()
place(83.33,31)
walk(0,-1,28)
assert g.z>30.28,(g.x,g.z)
place(86,31)
walk(0,-1,50)
assert g.z<28
place(275,-.59)
g.shove=(0,-76)
walk(0,0,1)
assert g.z>-.63
g.damage(10000,101,0,-1)
assert g.walk_to(275,-.59,0,-2.1)[1]<-2
print('PASS 50 doors in both directions, moving panels, Motor Pool, impulse and destroyed door')
def impact(x,z,heading,speed,steps,model=0):
 sandbox()
 c=Car(model,x,z,heading)
 g.vehicles=[c]
 g.board(c)
 c.speed=speed
 for j in range(steps):
  g.t+=1/65
  g.wheel_tick(1/65,0,int(speed>2),False)
 return c
for i in range(7):
 x=304+.53+Car(i,0,0,0).length
 assert impact(x,23.5,-math.pi/2,2,65,i).x>304 and not g.gone
 assert impact(x,23.5,-math.pi/2,15,20,i).x<304 and 20071 in g.gone
 assert len(g.rubble)==1
show()
for tag,heading in ((100151,0),(100187,math.pi)):
 p=nav.province.TAGS[tag]
 c=impact(p.x,p.z+8*math.cos(heading),heading,15,45)
 assert (tag in g.gone)==(p.w<=.34)
 assert (c.speed>4)==(tag in g.gone)
 show()
assert impact(-18,9,0,14,40).z<3 and 3 in g.destroyed
show()
assert impact(0,5,0,15,42).z<-2.29 and g.broken
show()
assert impact(81,35.5,0,14,45).z>31 and not g.gone
assert impact(86,35.5,0,14,65).z<25
print('PASS seven vehicle classes, slow and fast fence contacts, thin and thick trees, timber, quarry and garage')
genesis.launch(G,'Expedition',0)
g=G.g
e=g.exp
for x,z,variant in ((275,-7,4),(86,23,3)):
 e.relocate(x,z)
 e.summon(variant)
 c=g.ride
 assert c and c.takeoff_clear(g)
 for key in ('KeyX','KeyZ'):
  browser.dispatch('[["kd","'+key+'"]]')
  for j in range(100 if key=='KeyX' else 160):
   g.tick(1/65,*G.inputs())
  browser.dispatch('[["ku","'+key+'"]]')
  assert c.altitude>9 if key=='KeyX' else c.altitude<.05
  show()
print('PASS gunship and rescue helicopter, obstructed summons, takeoff and landing')
# A streamed palm has no entry in the original island part table. Find
# a straight, otherwise clear approach to a real one in the outer regions.
def palm_trial():
 for group in nav.tiles.values():
  for x,z,r,_,_,_,lo,hi,tree,tag in group:
   if not tree or tag<500000 or r>.30 or nav.surface(x,z)<2:
    continue
   c=Car(0,x,z+7,0)
   if not all(c.fits(g,x,z+j,0) for j in (7,6,5,4,3)):
    continue
   touched={}
   if not c.fits(g,x,z+2,0,touched) or set(touched)!={tag}:
    continue
   g.vehicles.append(c)
   g.board(c)
   c.speed=15
   for _ in range(37):
    g.t+=1/65
    g.wheel_tick(1/65,0,1,False)
   assert tag in g.gone and g.rubble[-1][1]==tag
   show()
   print('PASS outer palm',tag)
   return
 raise AssertionError('No clear approach to streamed palm')
palm_trial()
`);
  await py(`
random.seed(311)
np.random.seed(311)
genesis.launch(G,'Expedition',1)
g=G.g
e=g.exp
e.relocate(870,110,0)
c=Car(0,g.x,g.z,0)
g.vehicles.append(c)
g.board(c)
hits=[]
for i in range(1440):
 hp,impact=c.health,g.hit_car
 g.tick(1/60,0,1)
 if g.hit_car>impact:
  hits.append(round(g.t,2))
 elif c.health<hp:
  # A critical engine loses 2 hull/s even without any further hits.
  assert hp<18 and hp-c.health<=2/60+1e-6,(g.t,hp,c.health,g.hit_car)
 assert g.ride is c
assert g.driven>250 and hits and hits[0]>=6.9, (g.driven,hits)
assert all(b-a>=5.9 for a,b in zip(hits,hits[1:])),hits
show()
print('PASS Easy airport drive',round(g.driven),'m, hull',round(c.health),'hits at',hits)
# Isolate the road scheduler on an empty road at 15 m/s, then add a nearby
# hunter, a damaged vehicle and a fresh hit to exercise the suppression rules.
G.start("frontier")
g=G.g
e=g.exp
import fieldrules
fieldrules.apply(e,1)  # Exercise Easy road intervals regardless of the Quick Play default.
e.relocate(48.,7.8,math.pi/2)
c=Car(0,g.x,g.z,math.pi/2)
g.vehicles.append(c)
g.board(c)
c.speed=15
g.fauna=[]
g.local_herd=[]
packs=[]
for i in range(577):
 g.t=i*.26
 e.pressure()
 if g.fauna:
  packs.append((round(g.t,1),g.fauna[0].breed,len(g.fauna)))
  g.fauna.clear()
  g.local_herd.clear()
assert len(packs)==6 and [n for t,k,n in packs if "raptor" in k]==[2,2,2],packs
assert all(round(b[0]-a[0],1)>=24.1 for a,b in zip(packs,packs[1:]))
e.attacks=0
g.t=g.next_pack+1
e.travelled=200
c.health=34
a=g.add_animal("raptor",g.x+8,g.z)
e.pressure()
assert not e.attacks
g.fauna.clear()
g.local_herd.clear()
g.road_break(7)
e.pressure()
assert not e.attacks
g.t=g.next_pack+.1
e.pressure()
assert len(g.fauna)==1 and g.fauna[0].breed=="Velociraptor"
print("PASS road cooldown, crowding and low-hull protection",packs)
`);
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
});
