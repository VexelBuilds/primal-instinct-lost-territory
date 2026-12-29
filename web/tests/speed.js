/* Offline deterministic replay. Use the same browser, viewport, presets and inputs for both files. */
const fs = require('node:fs'),
  path = require('node:path'),
  assert = require('node:assert/strict');
const url =
  require('node:url').pathToFileURL(path.resolve(process.argv[2])).href + '?qa&width=1600';
const output = process.argv[3];
fs.mkdirSync(output, { recursive: true });
require('./base')(async (page) => {
  await page.context().setOffline(true);
  await page.addInitScript(() => {
    localStorage.setItem(
      'primal-territory-display-v1',
      JSON.stringify({ quality: 'High', focus: true, blur: false }),
    );
    const original = window.requestAnimationFrame.bind(window);
    window.requestAnimationFrame = (f) =>
      original((t) => {
        if (!window.replaying || f.name !== 'tick') f(t);
      });
  });
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]', { state: 'attached', timeout: 60000 });
  await page.evaluate(async () => {
    window.replaying = true;
    await document.fonts.ready;
    crossTest.runPython(`import json, numpy as np, math, random, time
G=browser.game
R=G.r
def prep(scene):
    global g
    np.random.seed(42)
    random.seed(42)
    G.start(scene)
    g=G.g
    G.focused=True
    if scene=='sandbox':
        g.travel(6)
        g.weather_override=0.
    if scene=='jungle':g.weather_override=1.
    G.draw()
def step(i):
    if i in (39,116) and g.scenario!='packrun':browser.dispatch('[["kd","KeyQ"],["ku","KeyQ"]]')
    if i==78:browser.dispatch('[["kd","Space"],["ku","Space"]]')
    before=time.perf_counter()
    G.update(1/60)
    update=time.perf_counter()
    G.draw()
    end=time.perf_counter()
    return json.dumps([(update-before)*1000,(end-update)*1000])
def state():
    return json.dumps([G.mode,g.scenario,g.t,g.x,g.z,g.dx,g.dz,g.hp,g.storm,g.active,g.shots,len(g.gone),g.captured, R.profile_width, R.quality,R.ctx.error])`);
  });
  const accelerated = await page.evaluate(() => crossTest.runPython('getattr(R.ctx,"fast",False)'));
  console.log('WebAssembly kernels', accelerated);
  if (process.env.REQUIRE_FAST) assert.equal(accelerated, true);
  for (const scene of (process.argv[4] || 'ambush,jungle,sandbox,packrun').split(',')) {
    const result = await page.evaluate(async (scene) => {
      const py = window.crossTest,
        gl = document.querySelector('#game').getContext('webgl2');
      const ext = gl.getExtension('EXT_disjoint_timer_query_webgl2'),
        queries = [],
        gpu = [];
      const frame = () => new Promise((resolve) => requestAnimationFrame(resolve));
      const invoke = py.globals.get('step');
      py.runPython('prep(' + JSON.stringify(scene) + ')');
      let i = 0,
        values = [],
        pictures = [],
        states = [],
        timestamps = [];
      for (; i < 157; i++) {
        const stamp = await frame();
        const test = i > 24 && ![42, 83, 133].includes(i);
        let q;
        if (ext && test) {
          q = gl.createQuery();
          gl.beginQuery(ext.TIME_ELAPSED_EXT, q);
        }
        const pair = JSON.parse(invoke(i));
        if (q) {
          gl.endQuery(ext.TIME_ELAPSED_EXT);
          queries.push(q);
        }
        if (test) {
          values.push(pair);
          timestamps.push(stamp);
        }
        if ([41, 82, 132].includes(i)) {
          states.push(py.runPython('state()'));
          pictures.push(gl.canvas.toDataURL());
        }
        while (queries.length > 3 && gl.getQueryParameter(queries[0], gl.QUERY_RESULT_AVAILABLE)) {
          const head = queries.shift();
          if (!gl.getParameter(ext.GPU_DISJOINT_EXT))
            gpu.push(gl.getQueryParameter(head, gl.QUERY_RESULT) / 1e6);
          gl.deleteQuery(head);
        }
      }
      for (const q of queries) gl.deleteQuery(q);
      invoke.destroy();
      return { scene, values, states, pictures, gpu, timestamps };
    }, scene);
    const { pictures, values, states, gpu } = result;
    for (const s of states) {
      const a = JSON.parse(s);
      assert(a.at(-1) === 'GL_NO_ERROR' && a.at(-2) === 2 && a.at(-3) === 1600, s);
    }
    pictures.forEach((img, i) =>
      fs.writeFileSync(
        path.join(output, scene + i + '.png'),
        Buffer.from(img.split(',')[1], 'base64'),
      ),
    );
    delete result.pictures;
    fs.appendFileSync(path.join(output, 'stats.jsonl'), JSON.stringify(result) + '\n');
    function med(a) {
      return a.length ? a.sort((x, y) => x - y)[Math.floor(a.length / 2)].toFixed(2) : '-';
    }
    console.log(
      scene,
      'CPU update/draw/total, GPU ms',
      med(values.map((v) => v[0])),
      med(values.map((v) => v[1])),
      med(values.map((v) => v[0] + v[1])),
      med(gpu),
      states[2].slice(0, 85),
    );
  }
});
