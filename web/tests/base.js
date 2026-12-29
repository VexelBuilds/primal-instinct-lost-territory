const { chromium } = require('playwright-core');
module.exports = async function test(main) {
  const browser = process.env.WEBKIT
    ? await require('playwright-core').webkit.launch({
        executablePath: process.env.WEBKIT,
        headless: true,
      })
    : await chromium.launch({
        channel: 'chrome',
        headless: !process.env.SHOW,
        args: [
          '--enable-webgl',
          '--ignore-gpu-blocklist',
          '--disable-background-timer-throttling',
          '--disable-backgrounding-occluded-windows',
          '--disable-renderer-backgrounding',
        ],
      });
  const context = await browser.newContext({
    viewport: process.env.REAL ? null : { width: 1440, height: 900 },
  });
  const page = await context.newPage();
  page.on('pageerror', (e) => console.error('PAGE EXCEPTION', e));
  page.on('console', (msg) => console.log(msg.type(), msg.text().slice(0, 1800)));
  page.on('requestfailed', (req) => console.error(req.url(), req.failure()));
  try {
    await main(page, context);
  } catch (e) {
    console.error(e);
    process.exitCode = 1;
  } finally {
    await browser.close();
  }
};
