// Examiner walk (2026-12-05): visit every screen with the API up, then block
// every /api request mid-session (the API process itself is left running)
// and visit them again. Writes each screen's visible text and a screenshot to
// OUT, plus a summary of status badges, sample markers and blank screens.
//
//   npx vite preview --port 4173 &   then   node e2e/examiner_walk.mjs
import { chromium } from 'playwright';
import { mkdirSync, writeFileSync } from 'node:fs';

const BASE = process.env.WALK_URL ?? 'http://127.0.0.1:4173';
const OUT = process.env.WALK_OUT ?? 'test-results/examiner_walk';
const UNKNOWN = '0x9e1a3b55c0d4f7e2a8b6c3d1e0f9a7b5c4d3e2f1';
const ROUTES = [
  '/', '/app/new', '/app/launches', '/app/trending', '/app/wallets', '/app/model', '/app/portfolio',
  '/app/watchlist', '/app/history', '/app/project/sibyl', `/app/token/${UNKNOWN}`,
  '/app/token/0x175abcf568c0ed13acc8139e9e16af0de0133ba4', '/app/token/not-an-address',
];
const MARK = /(sample|illustrat|demo|unreachable|offline|not live|live\b|connecting|loading|stale|retrying)/i;

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch();
const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
const errors = [];
page.on('pageerror', (e) => errors.push(String(e)));
const results = [];

async function visit(phase, route) {
  await page.goto(BASE + route, { waitUntil: 'domcontentloaded' });
  await page.waitForTimeout(phase === 'api_down' ? 9500 : 4000); // past the client's 8 s timeout
  const text = await page.evaluate(() => document.body.innerText);
  const marks = [...new Set((text.match(new RegExp(MARK.source, 'gi')) ?? []).map((m) => m.toLowerCase()))];
  const slug = `${phase}_${route.replace(/[^a-z0-9]+/gi, '_').slice(0, 60) || 'root'}`;
  writeFileSync(`${OUT}/${slug}.txt`, text);
  await page.screenshot({ path: `${OUT}/${slug}.png`, fullPage: false });
  results.push({ phase, route, chars: text.trim().length, marks, head: text.trim().slice(0, 240).replace(/\s+/g, ' ') });
}

for (const r of ROUTES) await visit('api_up', r);

// Typing an unseen address into New Investigation
await page.goto(BASE + '/app/new');
await page.waitForTimeout(1500);
const input = page.locator('input').first();
if (await input.count()) {
  await input.fill(UNKNOWN);
  await input.press('Enter');
  await page.waitForTimeout(5000);
  writeFileSync(`${OUT}/typed_unknown.txt`, `${page.url()}\n\n${await page.evaluate(() => document.body.innerText)}`);
  await page.screenshot({ path: `${OUT}/typed_unknown.png` });
}

// API off mid-session: every /api request fails
await page.route('**/api/**', (route) => route.abort('connectionrefused'));
for (const r of ROUTES) await visit('api_down', r);

writeFileSync(`${OUT}/summary.json`, JSON.stringify({ results, errors }, null, 1));
console.log(JSON.stringify({ results: results.map(({ head, ...r }) => r), errors }, null, 1));
await browser.close();
