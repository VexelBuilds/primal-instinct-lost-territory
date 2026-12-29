// Offline regression for pivots during a change of gait and rapid pose changes.
// node web/tests/creature-poses.js /absolute/path/to/game.html
const { pathToFileURL } = require('node:url');
require('./base')(async (page, context) => {
  await context.setOffline(true);
  await page.goto(pathToFileURL(process.argv[2]).href + '?qa&width=1280');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => {
    crossTest.runPython(`
import math, browser, species, navigation as nav
import numpy as np
from rig import Rig

G = browser.game
G.start('sandbox')
G.focused = False
g = G.g
g.travel(6)
a = g.add_animal('raptor', -261., -166., .85)
a.y = nav.surface(a.x, a.z)
a.mode, a.age = 'idle', 2.
species.update(a, 10., 4.)
a.mode, a.age = 'walk', 0.
a.yaw += math.pi

# The determinant measures the change in volume. Interpolating two
# opposing world transforms directly collapses the torso at mid-turn.
volumes = []
for frame in range(15):
    a.age = frame * .016
    species.update(a, 10.02 + a.age, 4.)
    volumes.append(float(np.linalg.det(a._bones[0, :3, :3])))
assert min(volumes) > .98 and max(volumes) < 1.02, volumes
print('PASS half-turn, minimum torso determinant', min(volumes))

for i, mode in enumerate(('walk', 'hide', 'stalk', 'pounce', 'pin', 'hurt',
                          'attack', 'idle', 'drink', 'call', 'dead')):
    a.mode = mode
    for frame in range(20):
        a.age = .05 * frame
        a.phase += .2
        species.update(a, 12. + i + a.age, 4.)
        assert np.isfinite(a._bones).all() and a._bones.dtype == np.float32, (mode, frame)
print('PASS 220 raptor poses')

rig = Rig(g.dx, g.dz, g.yaw)
for frame in range(240):
    t = frame / 60.
    pose, _ = rig.update(1. / 60., t, g.dx, g.dz, g.yaw,
                         g.yaw + .8 * math.sin(t), 5., t, 0., 0., 0., g=g)
    assert np.isfinite(pose).all(), frame
print('PASS 240 tyrannosaur poses')
G.r.animate(g, 1. / 60.)
G.draw()
assert G.r.ctx.error == 'GL_NO_ERROR'
`);
  });
});
