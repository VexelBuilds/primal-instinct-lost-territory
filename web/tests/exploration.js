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
launch(1)
e.drop(18)
g.pan=0
x,z=g.x,g.z
e.deploy_part(2,x+7,z)
bridge=e.deploy_part(14,x,z-5)
step(45,0,-1)
assert abs(g.floor-4.18)<.04 and 1<z-g.z<8,(g.floor,g.z,z)
assert e.interact() and bridge[4] in g.gone
step(15)
assert abs(g.floor-4)<.05
assert e.interact() and bridge[4] not in g.gone
step(15)
assert abs(g.floor-4.18)<.04
print('PASS walking on drawbridge, raising and lowering')
e.relocate(1008,878)
e.dive_kit=True
g.lamp=True
g.charge=100
g.pan=g.elev=0
g.enter_water()
g.dive_axis=-1
for j in range(1200):
 g.tick(1/60,0,0)
 if g.dive_depth>=28.9:break
assert g.dive_depth>=28.9,g.dive_depth
g.dive_axis=0
for k in range(320):g.tick(1/60,max(-.55,min(.55,(1008-g.x)*.6)),-1)
show()
print('Abyss passage',g.x,g.floor,g.z)
assert 854<g.z<869,g.z
`);
  await shot('passage');
  await py(`
g.dive_axis=1
step(255)
assert g.dive_depth>18 and g.rise_blocked,(g.z,g.floor,g.dive_depth,g.rise_blocked)
g.dive_axis=-1
step(155)
g.dive_axis=0
for k in range(1100):g.tick(1/60,max(-.55,min(.55,(1008-g.x)*.6)),-1)
show()
assert g.z<834,g.z
g.dive_axis=1
step(830)
assert not g.submerged,(g.z,g.floor)
print("PASS dive, roof, traverse and surface")
launch(1)
e.drop(13);e.catastrophe(2)
step(709)
`);
  await shot('surge');
  assert.deepEqual(errors, []);
});
