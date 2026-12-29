// Test the actual boot geometry and joint transforms in the offline game.
const assert = require('node:assert/strict');
const { pathToFileURL } = require('node:url');

require('./base')(async (page, context) => {
  const errors = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await context.setOffline(true);
  await page.addInitScript(() => {
    const frame = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (fn) =>
      frame((t) => {
        if (!window.manual || fn.name !== 'tick') fn(t);
      });
  });
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => {
    window.manual = true;
  });
  await page.evaluate(() =>
    crossTest.runPython(`
import browser, math, random, navigation as nav, survivor as sv, numpy as np
random.seed(42)
np.random.seed(42)
G=browser.game
G.start('island')
g=G.g
g.t=4.
g.grace=20.
g.pan=g.facing=0.

def sole(side):
    k=sv.names.index(side+'foot')
    matrix=g.pose[k]
    vertices=sv.mesh[sv.mesh[:,11]==k,:3]
    return np.min(vertices@matrix[1,:3]+matrix[1,3])-g.floor

def animate():
    sv.animate_survivor(g,1/60)
    assert np.isfinite(g.pose).all()

for x,z in ((-87.7,332),(208,7.8),(33.53,7.19)):
    g.x,g.z,g.floor=x,z,nav.landing(x,z,.33,g.gone)
    animate()
    for side in 'LR':
        assert abs(sole(side))<.01,(x,z,side,sole(side))
print('PASS boots within 1 cm of pier, bridge and road')

g.aiming=True
g.raise_weapon=1.
for kind in range(1,6):
    for elevation in (-1.47,-.9,-.4,0.,.4,.9,1.47):
        g.weapon=kind
        g.elev=elevation
        animate()
        assert g.gun_visible and np.isfinite(g.muzzle).all()
        # The weapon frame should follow the reticle even near the pitch limits.
        held,frames=g.gear_meshes[-1]
        direction=np.array([0.,math.sin(elevation),-math.cos(elevation)])
        alignment=float(-frames[0,:3,2]@direction)
        assert held==kind and alignment>.995,(kind,elevation,alignment)
        reach=np.linalg.norm(g.muzzle-np.array([g.x,g.floor+1.39,g.z]))
        assert .07<reach<1.42,(kind,elevation,reach)
        if kind in (1,5) and abs(elevation)>1:
            assert (g.muzzle[1]-g.floor-1.39)*math.copysign(1,elevation)>.3,(kind,elevation,g.muzzle)
print('PASS 35 aiming poses across five weapons')

g.walk=1.
g.weapon=1
g.elev=0.
minimum=math.inf
for vx,vz in ((0,-3),(0,3),(3,0),(-3,0),(2,2),(-2,-2),(2,-2),(-2,2)):
    g.vx,g.vz=vx,vz
    stride=[]
    for step in range(30):
        g.pace=math.tau*step/30.
        animate()
        feet=[sv.point(g.pose[sv.names.index(s+'foot')],np.array([u*.094,.104,0.]))
              for s,u in [('R',1),('L',-1)]]
        minimum=min(minimum,np.linalg.norm(feet[0]-feet[1]))
        stride.append(feet[0])
    # The planted foot travels back relative to the advancing body.
    move=stride[6]-stride[0]
    assert move[0]*vx+move[2]*vz<-.12,(vx,vz,move)
assert minimum>.132,minimum
print('PASS 240 sampled strides in eight directions, minimum ankle clearance',round(float(minimum),3))
G.draw()
assert G.r.ctx.error=='GL_NO_ERROR'
`),
  );
  assert.deepEqual(errors, []);
  assert(!(await page.isVisible('#retry')));
});
