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
  await page.click('#field-open');
  await page
    .locator('#field button')
    .filter({ hasText: /^Genesis II/ })
    .first()
    .click();
  await page.waitForSelector('#game[data-mode=playing]');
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
for i in range(10,19):
 launch(i)
 step(15)
 print("PASS",e.objective(),g.x,g.floor,g.z)
launch(10)
`);
  for (let i = 0; i < 20; i++) {
    await py(`e.chapter(${i});step(6);print("chapter",e.step,g.x,g.z,g.floor,e.message)`);
    await shot('ch' + i);
  }
  await py(`launch(1)`);
  for (let i = 13; i < 21; i++) {
    await py(`e.drop(${i});step(12);print("zone",arch.EXT_SITES[${i}-13],g.floor)`);
    await shot('map' + i);
  }
  await py(`
e.drop(13)
for i in range(13,19):
 print(e.summon(i))
 step(5)
for i in range(7):
 e.catastrophe(i)
 step(12)
e.drop(18)
for n in range(11,25):
 e.deploy_part(n,g.x+(n%4)*8,g.z-8-(n//4)*7)
 step()
step(55)
assert e.store(1).startswith("Saved"),e.message
pos=(g.x,g.z)
print("saved",genesis.status(G)[-120:])
print(genesis.command(G,["loadworld",1]))
g=G.g;e=g.exp
step(12)
assert len(e.bases)==14 and math.hypot(g.x-pos[0],g.z-pos[1])<2
print("PASS save round trip")
e.first_person=True
g.equip(3)
g.aiming=True
step(60)
G.r.trigger(g)
step(2)
`);
  await shot('scope');
  assert.deepEqual(errors, []);
});
