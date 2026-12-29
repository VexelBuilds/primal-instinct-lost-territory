const url=process.argv[2];
const label=process.argv[3];
require('./base')(async page=>{
  await page.context().setOffline(true);
  await page.goto(url);
  await page.waitForSelector('#loading[hidden]',{state:"attached",timeout:45000});
  await page.evaluate(()=>document.fonts.ready);
  await page.evaluate(()=>crossTest.runPython(`
G=browser.game
G.start('sandbox')
G.focused=False
g=G.g
g.x,g.z=280.,10.
g.pan,g.facing,g.elev=-.53,-.53,.008
g.dx,g.dz,g.yaw,g.head=275.,4.9,3.14159,3.14159
g.beastfloor=4
g.t=1.
g.speed=4.
g.next_contact=0.
if hasattr(g,'rig'):del g.rig
g.ruin_step(.018)
g.t=1.36
G.r.animate(g,0.)
G.draw()
`));
  await page.waitForTimeout(330);
  console.log(await page.evaluate(()=>crossTest.runPython('str((g.scars,g.ruined,G.r.ctx.error))')));
  await page.screenshot({path:'tests/'+label+'.png',animations:'disabled'});
});
