const path = require('node:path'),
  assert = require('node:assert/strict');
const dir = process.argv[3];
require('./base')(async (page) => {
  const url = process.argv[2];
  if (url.startsWith('file:')) await page.context().setOffline(true);
  const py = (q) => page.evaluate((q) => crossTest.runPython(q), q);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden],#retry:not([hidden])', {
    state: 'attached',
    timeout: 60000,
  });
  assert(!(await page.isVisible('#retry')));
  await page.evaluate(() => document.fonts.ready);
  await page.addStyleTag({ content: '#hud{visibility:hidden}' });
  await py(`import numpy as np,math,navigation as nav
G=browser.game
G.focused=False
R=G.r
old=R.camera
def still(name):
    global g
    R.camera=old
    G.start("sandbox")
    g=G.g
    g.travel(6)
    g.t=4.21
    g.x,g.z,g.floor=-262.,-161.,nav.surface(-262,-161)
    g.dx,g.dz,g.beastfloor=-278.,-158.,nav.surface(-278,-158)
    g.yaw=g.head=1.52
    g.pan=g.facing=0.
    g.elev=-.09
    g.storm=g.mud=0.
    if name=="rex":
        g.roar=.94
        g.x-=6
    elif name=="rain":
        g.storm=g.mud=1.
        g.dx,g.dz,g.beastfloor=-273.,-158.,nav.surface(-273,-158);g.pan=-1.56;g.elev=.13;g.roar=.7
    elif name=="face":
        g.pan=math.pi-.48
        g.elev=.04
        g.orbit=1.13
    elif name=="forest":
        G.start("jungle")
        g=G.g
        g.t=1.2
    elif name=="fort":
        g.travel(0)
    elif name=="night":
        g.night=1.
        g.lamp=True
    elif name=="raptor":
        a=g.add_animal("raptor",-261.,-166.,.85)
        a.y=nav.surface(a.x,a.z)
        g.local_herd=[a]
    elif name=="quarry":
        G.start("ambush")
        g=G.g
    if hasattr(g,'rig'):del g.rig
    for i in range(5):R.animate(g,.02)
    if name=='rex':
        def closeup(g):
            p=g.M[13,:3,3]
            eye=p+np.array([5.7,.5,4.8])
            y=math.atan2(p[0]-eye[0],eye[2]-p[2])
            V=(R.Y(-y)@R.X(-.072)).T
            f=1.12
            P=np.zeros((4,4))
            P[0,0],P[1,1],P[2,2],P[2,3],P[3,2]=2*f,2*R.asp*f,-1.0002,-.06,-1
            return P@V@R.T(*-eye),eye,f,V
        R.camera=closeup
    G.draw()`);
  for (const name of (
    process.argv[4] || 'rex,player,face,forest,fort,raptor,rain,quarry,night'
  ).split(',')) {
    await py('still("' + name + '")');
    await page.waitForTimeout(180);
    await page.screenshot({
      path: path.join(dir, name + '.png'),
      animations: 'disabled',
      clip: { x: 0, y: 45, width: 1440, height: 810 },
    });
    assert.equal(await py('R.ctx.error'), 'GL_NO_ERROR');
    assert(!(await page.isVisible('#retry')));
    console.log(name, 'OK');
  }
});
