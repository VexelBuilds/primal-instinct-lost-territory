// Use a fresh offline profile. Intentionally move to scripted mission positions to isolate
// objective transitions from navigation. Flight and road tests integrate real vehicle motion.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');
const file = process.argv[2];
const url = pathToFileURL(file).href + '?qa&width=960';
require('./base')(async (page, context) => {
  await context.setOffline(true);
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  const py = (q) => page.evaluate((s) => crossTest.runPython(s), q);
  const press = (k) => page.keyboard.press(k);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.click('#field-open');
  await page.click('#field summary');
  await page.check('#option-peaceful');
  await page.locator('#field button.primary').click();
  await page.waitForSelector('#game[data-mode=playing]');
  await press('F3');
  await page.locator('#field nav button', { hasText: 'Atlas' }).click();
  assert.equal(await page.locator('#field .atlas button').count(), 21);
  await press('Escape');
  await py(`
import browser,genesis,arch,navigation as nav,json,math
G=browser.game
def launch(i,l=0):
 global e,g
 browser.command(json.dumps(['launch',i,l]))
 g=G.g
 e=g.exp
 assert e.mode==genesis.MODES[i]
def frame(n=2,gas=0):
 for j in range(n):g.tick(.015,0,gas)
 G.r.animate(g,.015)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
g=G.g
e=g.exp
assert e.mode=='Genesis'
for i in range(11):
 assert i==e.step,(i,e.step)
 frame()
 if i==9:
  e.boss.hurt(g,1400)
  frame()
 else:
  x,z=e.goal
  e.relocate(x,z)
  if i in (1,3):g.board(genesis.mkcar(g,10 if i==3 else 6,x,z))
  assert e.interact()
  if i in (5,8):
   assert e.hold>g.t
   e.hold=g.t+.1
   frame(15)
assert e.step==11 and genesis.restore()['step']==11
g.lift_control=1
frame(950,1)
assert g.result=='win' and e.ending=='Second dawn'
for choices,ending in [({},0),({'10':'0'},1),({'10':'0','4':'0'},2),({'4':'1','6':'1'},3)]:
 e.choices=choices;e.finish()
 assert e.ending==genesis.ENDINGS[ending]
browser.command('["resume",0]')
assert G.g.exp.step==11
for i in range(10):
 launch(i);frame(7)
launch(1)
for i in range(13):
 e.drop(i);frame(6)
for i in range(9):
 browser.command(json.dumps(['gun',i]));frame(110)
 assert g.variants[g.weapon]==13+i
 g.elev=-.2
 old=g.shots;G.r.trigger(g);frame()
 assert g.shots==old+1
assert e.charges
genesis.handle(G,'KeyK')
assert not e.charges
for i in range(13):
 e.summon(i);frame(4)
 assert g.ride.edition==i
for j in range(9):e.mod(j)
assert len(g.ride.mods)==9
for i in range(7):e.recruit(i)
e.drop(9)
for k in range(11):
 g.pan=k*math.tau/11
 e.build(k);e.ambush(k)
 frame()
assert len(e.bases)==11 and len(e.people)==7
for i in range(9):
 e.trigger(i);e.kit(i);frame(3)
e.drop(3)
tag=next(t for t,(k,m) in arch.breakables.items() if k==3)
k,m=arch.breakables[tag]
x,y,z=arch.towns[k][m[0],:3]
e.break_contact(float(x),float(z),1,130)
assert tag in g.gone and e.facades[k][m[0],1]<0
frame()
launch(0)
e.step=3;e.begin()
frame(205,1)
assert math.dist((g.x,g.z),e.goal)<19 and e.interact() and e.step==4
launch(3,1)
g.lift_control=1
frame(426,1)
assert g.ride.altitude>15
assert genesis.handle(G,'KeyY') and not g.ride.gear
assert genesis.handle(G,'KeyP')
assert genesis.handle(G,'KeyU')
assert e.chute
frame(15)
launch(2,1)
for j in range(8):
 frame(100,1)
 if g.raider or not g.ride or g.ride.health<100:break
assert g.raider or not g.ride or g.ride.health<100
G.title()
assert not arch.active
G.start('campaign')
g=G.g
frame()
assert g.scenario=='campaign' and not g.exp.live
`);
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
  console.log(
    'PASS Genesis objectives, ending rules, resume, mode starts, regions, weapon fire, vehicle variants, upgrades, wildlife, crew, camps, tools, events, breakage, river approach, flight, road threat and legacy return.',
  );
});
