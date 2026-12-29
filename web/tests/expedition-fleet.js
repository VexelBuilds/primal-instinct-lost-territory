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
import browser,genesis,island,navigation as nav,arch
G=browser.game
genesis.launch(G,'Expedition',0)
g=G.g
e=g.exp
def show():
 G.r.animate(g,1/60)
 G.draw()
 assert G.r.ctx.error=='GL_NO_ERROR'
def step(n,gas=0.,right=0.):
 for i in range(n):g.tick(1/60,right,gas)
def ride(n):
 global c
 print(e.summon(n))
 c=g.ride
 print("position",c.x,c.y,c.z,island.ground(c.x,c.z),c.fits(g,c.x,c.z,c.yaw))
 step(35,1.)
 assert c.edition==n and (n==3 or c.speed>0), (n,c.speed)
`);
  for (const n of [15, 16, 13, 14, 17, 1, 3, 6, 7, 8]) {
    await py('ride(' + n + ')');
    await shot('ride' + n);
    if (n == 17) {
      await py('c.health=26;step(11);assert c.door_lost;g.pan=1.65');
      await shot('missingDoor');
      await py(
        'c.speed=0;assert g.vehicle_service("repair");step(2);assert not c.door_lost;g.pan=0.',
      );
    }
    if (n == 15) {
      await py(
        'g.lift_control=-1;step(132,1.);g.lift_control=0;step(32);print("depth",g.floor,c.y);assert c.y<-6;assert genesis.handle(G,"KeyY")',
      );
      await shot('sub');
      await py('assert genesis.handle(G,"KeyP")');
      await shot('cockpit');
      await py(
        'assert e.scuttle();assert genesis.handle(G,"KeyE");step(30);assert g.submerged and not g.ride',
      );
      await shot('escape');
      await py(
        'g.dive_axis=1;step(260);assert not g.submerged;print(e.summon(18));g.dive_axis=-1;step(53);g.dive_axis=0;step(20);assert genesis.handle(G,"KeyY");step(32,1.)',
      );
      await shot('tank');
      await py('g.dive_axis=1;step(196);assert not g.submerged;g.dive_axis=0;e.relocate(870,130)');
    } else if ([13, 6, 3].includes(n)) {
      await py('assert genesis.handle(G,"KeyY");step(2);assert e.shells');
      await shot('fire' + n);
      await py('step(142)');
    } else if (n == 16 || n == 17) {
      await py(
        "g.handbrake=True;step(70);g.handbrake=False;assert genesis.handle(G,'KeyY');print(e.message);e.relocate(870,130)",
      );
    }
  }
  await py(`
e.summon(16)
c=g.ride
g.explore=False
c.health=23
c.flood=.995
step(30)
assert g.swimming and g.ride is None and c.health==0
genesis.launch(G,'Deep Blue',0)
g=G.g
e=g.exp
c=g.ride
g.lift_control=-1
step(158)
assert c.diving and c.depth>8
e.count=2;e.goal=(996.,894.)
assert genesis.handle(G,"KeyE") and e.count==3 and g.ride is c
print("PASS submerged recorder scan takes priority over hatch")
print("PASS submarine exit, scuba, scooter, sonar, gunnery, kitchen, fishing, hull breach, door loss and repairs")
`);
  assert.deepEqual(errors, []);
});
