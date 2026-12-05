/* Retakes the report's UI screenshots (report/figures/*.png) from the built
   bundle against the running API, so they show the live product, not an
   empty store. Not a test.
     npm run build && npx vite preview --port 4173 &   # proxies /api to :8000
     node e2e/screenshots.mjs                                            */
import { chromium } from '@playwright/test';

const BASE = process.env.SHOT_URL ?? 'http://127.0.0.1:4173';
const OUT = 'report/figures';
const browser = await chromium.launch();
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 });
const page = await ctx.newPage();

const ONLY = process.env.ONLY ? process.env.ONLY.split(',') : null;
async function shot(name, path, ready) {
  if (ONLY && !ONLY.includes(name)) return;
  await page.goto(BASE + path);
  await page.waitForLoadState('networkidle', { timeout: 20_000 }).catch(() => {});
  if (ready) await ready().catch(() => {});
  await page.waitForTimeout(1500);
  await page.screenshot({ path: `${OUT}/${name}.png` });
  console.log('saved', name);
}

await shot('landing', '/');
await shot('new', '/app/new');
await shot('profile', '/app/project/nockchain');
await shot('launches', '/app/launches', () => page.getByText(/PR-AUC/).first().waitFor({ timeout: 15_000 }));
// a tracked launch's token page: TOKEN=0x... picks one, else the first scored row
if (process.env.TOKEN) {
  await shot('token', '/app/token/' + process.env.TOKEN);
} else {
  await page.goto(BASE + '/app/launches');
  await page.waitForLoadState('networkidle', { timeout: 20_000 }).catch(() => {});
  if (await page.locator('tr.bl-tr').count()) {
    await page.locator('tr.bl-tr').first().click();
    await page.waitForURL((u) => u.pathname.startsWith('/app/token/'), { timeout: 15_000 }).catch(() => {});
    await page.waitForLoadState('networkidle', { timeout: 20_000 }).catch(() => {});
    await page.waitForTimeout(2500);
    await page.screenshot({ path: `${OUT}/token.png` });
    console.log('saved token', page.url());
  }
}
await shot('trending', '/app/trending');
await shot('screener', '/app/wallets');
await shot('model', '/app/model');
await shot('portfolio', '/app/portfolio');
await shot('watchlist', '/app/watchlist');
await shot('history', '/app/history');
await browser.close();
