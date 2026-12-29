/* Freeze the same game scene for front and quarter views of the trail vehicles. */
const assert = require('node:assert/strict');
const path = require('node:path');
const directory = process.argv[3] || 'tests';
require('./base')(async (page) => {
  const py = (q) => page.evaluate((q) => crossTest.runPython(q), q);
  const url = process.argv[2] || 'http://127.0.0.1:8788/?qa&width=1440';
  if (url.startsWith('file:')) await page.context().setOffline(true);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: '#hud {visibility:hidden}' });
  await py(`import numpy as np, math, driving
G=browser.game
G.start('sandbox')
G.focused=False
g=G.g
g.travel(6)
g.t=1.36
R=G.r
def camera(g):
    pos=np.array([car.x-5.25*math.sin(ang),car.y+1.55,car.z+5.25*math.cos(ang)])
    V=(R.Y(-ang)@R.X(-.164 if not g.ride else -.12)).T
    f=1.12
    P=np.zeros((4,4))
    P[0,0]=2*f
    P[1,1]=2*R.asp*f
    P[2,2],P[2,3],P[3,2]=-1.0002,-.06,-1
    return P@V@R.T(*-pos),pos,f,V
def shot(k,angle,steer,riding):
    global ang,car
    g.ride=None
    car=driving.Car(k,-262.,-159.,0.)
    g.vehicles=[car]
    ang=angle
    R.camera=camera
    car.steer=steer
    g.x,g.z=-252.,-172.
    if riding:g.board(car)
    R.animate(g,0.)
    G.draw()`);
  for (const [n, k, a, s, r] of [
    ['quad', 4, 3.6, 0, 0],
    ['quadside', 4, 4.29, 0.58, 0],
    ['bike', 3, 4.32, -0.55, 0],
    ['mount', 4, 4.09, 0.51, 1],
    ['rider', 3, 1.23, 0, 1],
  ]) {
    await py('shot(' + [k, a, s, r].join(',') + ')');
    await page.waitForTimeout(220);
    await page.screenshot({
      path: path.join(directory, n + '.png'),
      animations: 'disabled',
      clip: { x: 0, y: 45, width: 1440, height: 810 },
    });
    assert.equal(await py('R.ctx.error'), 'GL_NO_ERROR');
    assert(!(await page.isVisible('#retry')));
    console.log(n, 'OK');
  }
});
