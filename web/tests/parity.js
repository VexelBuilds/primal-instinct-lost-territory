// Exercise fast kernels against the reference and save repeatable snapshots
// for comparisons with an earlier build. Offline. No user profile is used.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');
const out = process.argv[3];
fs.mkdirSync(out, { recursive: true });
require('./base')(async (page) => {
  await page.context().setOffline(true);
  await page.addInitScript(() => {
    const request = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (f) =>
      request((t) => {
        if (!window.manual || f.name !== 'tick') f(t);
      });
  });
  await page.goto(pathToFileURL(path.resolve(process.argv[2])).href + '?qa&width=960');
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(async () => {
    window.manual = true;
    await document.fonts.ready;
    crossTest.runPython(`import json, numpy as np, math, random, species, island
G=browser.game
R=G.r
def reset(s):
    global g
    np.random.seed(4626)
    random.seed(4626)
    G.start(s)
    G.focused=True
    g=G.g
def region(i,j):
    browser.graphics((i+j)%4,960,False,True)
    reset("sandbox")
    g.travel(i)
    g.pan=.618+i*1.71+j*math.pi
    g.elev=-.08
    g.storm=float(j)
    g.t=4.21
    for k in range(3):R.animate(g,.02)
    G.draw()
def skeletons():
    reset('sandbox')
    count=0
    fast=getattr(species,'chain_kernel',None)
    if not fast:return 0
    try:
        for k in species.kinds:
            a=g.add_animal(k,g.x-4,g.z-2,.331)
            a._gone=g.gone
            for t in (0.,.151,1.7,3.13,5.76):
                for mode in ('walk','attack','dead'):
                    a.mode,a.age,a.speed=mode,t,3.3
                    species.chain_kernel=None
                    expected=species.pose(a,t,True)
                    species.chain_kernel=fast
                    actual=species.pose(a,t,True)
                    if not np.array_equal(expected,actual):
                        raise AssertionError((k,t,mode,np.max(abs(expected-actual))))
                    count+=1
    finally:species.chain_kernel=fast
    return count
def replay(s):
    browser.graphics(2,960,False,True)
    reset(s)
    rows=[]
    for i in range(245):
        if G.mode!='playing':break
        if s=='jungle' and i in (2,70,113,119):
            button='KeyW' if i<100 else 'KeyQ'
            browser.dispatch(json.dumps([['kd' if i in (2,113) else 'ku',button]]))
        G.update((1/75,1/31,.057,1/45,1/30)[i%5])
        if i%7==0 or i==244:
            rows.append([i,g.t,g.x,g.z,g.hp,g.state,g.dx,g.dz,g.captured,g.active,
                         float(g.M.sum()),float(g.pose.sum()),len(g.gone)])
    return json.dumps(rows)`);
  });
  for (let i = 0; i < 10; i++) {
    for (let j = 0; j < 2; j++) {
      const image = await page.evaluate(
        ([i, j]) => {
          crossTest.runPython('region(' + i + ',' + j + ')');
          if (crossTest.runPython('R.ctx.error') !== 'GL_NO_ERROR') throw Error('GL failure');
          return document.querySelector('#game').toDataURL();
        },
        [i, j],
      );
      fs.writeFileSync(
        path.join(out, 'region' + i + '-' + j + '.png'),
        Buffer.from(image.split(',')[1], 'base64'),
      );
    }
  }
  console.log('20 views OK');
  for (const s of ['ambush', 'jungle', 'ramrun', 'packrun']) {
    const data = await page.evaluate(
      (s) => crossTest.runPython('replay(' + JSON.stringify(s) + ')'),
      s,
    );
    const frames = JSON.parse(data);
    assert(frames.length > 8);
    console.log(s, frames.length, frames.at(-1).slice(0, 6));
    fs.writeFileSync(path.join(out, s + '.json'), data);
  }
  const count = await page.evaluate(() => crossTest.runPython('skeletons()'));
  console.log('Matching reference poses', count);
  if (process.env.REQUIRE_FAST) assert(count > 0);
  assert(!(await page.isVisible('#retry')));
});
