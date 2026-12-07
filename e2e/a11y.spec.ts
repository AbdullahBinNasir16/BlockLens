import AxeBuilder from '@axe-core/playwright';
import { expect, test, type Page } from '@playwright/test';

/* Accessibility gate (docs/ACCESSIBILITY.md). axe-core checks every screen
   against WCAG 2.1 A and AA; a violation of serious or critical impact
   fails the build. The first block uses whatever the API holds (an empty
   store in CI); the second cuts the API off, so the dated samples, the
   "why" drawer and the wallet drawer are checked on fixed data that does
   not depend on any chain. */

const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'];

/* A populated store puts hundreds of rows on Fresh Launches, and axe's
   contrast pass over them outlasts the default 30 s. */
test.describe.configure({ timeout: 120_000 });
const BLOCKING = new Set(['serious', 'critical']);
const NOCKCHAIN = '0x9b5e262cf9bb04869ab40b19af91d2dc85761722';

const ROUTES: { name: string; path: string; ready?: string }[] = [
  { name: 'landing', path: '/' },
  { name: 'new investigation', path: '/app/new' },
  { name: 'investigating', path: `/app/investigating?ca=${NOCKCHAIN}&chain=base`, ready: '.bl-inv' },
  { name: 'case study', path: '/app/project/nockchain' },
  { name: 'token page', path: '/app/token/0x' + '4'.repeat(40) },
  { name: 'fresh launches', path: '/app/launches' },
  { name: 'trending', path: '/app/trending' },
  { name: 'screener', path: '/app/wallets' },
  { name: 'model health', path: '/app/model' },
  { name: 'paper agent', path: '/app/portfolio' },
  { name: 'watchlist', path: '/app/watchlist' },
  { name: 'history', path: '/app/history' },
];

async function open(page: Page, path: string, ready = 'h1') {
  await page.goto(path);
  await expect(page.locator(ready).first()).toBeVisible({ timeout: 20_000 });
  /* let the first API answer (or its failure) land before scanning */
  await page.waitForTimeout(1_500);
}

async function expectNoBlocking(page: Page, what: string) {
  const { violations } = await new AxeBuilder({ page }).withTags(TAGS).analyze();
  await test.info().attach(`axe-${what}.json`, {
    body: JSON.stringify(violations, null, 2),
    contentType: 'application/json',
  });
  const blocking = violations
    .filter((v) => BLOCKING.has(v.impact ?? ''))
    .map((v) => `${v.id} (${v.impact}, ${v.nodes.length}): ${v.nodes.slice(0, 3).map((n) => n.target.join(' ')).join(' | ')}`);
  expect(blocking, `${what}: serious or critical WCAG violations`).toEqual([]);
}

const blockApi = async (page: Page) => {
  await page.route(/\/api\//, (r) => r.abort());
};

test.describe('accessibility · with the API', () => {
  for (const r of ROUTES) {
    test(`${r.name} has no serious WCAG violations`, async ({ page }) => {
      await open(page, r.path, r.ready);
      await expectNoBlocking(page, r.name);
    });
  }

  test('narrow-screen navigation has no serious WCAG violations', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await open(page, '/app/new');
    await page.getByRole('button', { name: /open navigation/i }).click();
    await expect(page.getByRole('dialog', { name: 'Navigation' })).toBeVisible();
    await expectNoBlocking(page, 'navigation drawer');
    await page.keyboard.press('Escape');
    await expect(page.getByRole('dialog', { name: 'Navigation' })).toBeHidden();
    await expect(page.getByRole('button', { name: /open navigation/i })).toBeFocused();
  });
});

test.describe('accessibility · API unreachable, sample data', () => {
  test.beforeEach(async ({ page }) => blockApi(page));

  for (const path of ['/app/launches', '/app/trending', '/app/wallets', '/app/model', '/app/portfolio']) {
    test(`${path} sample state has no serious WCAG violations`, async ({ page }) => {
      await open(page, path);
      await expect(page.locator('.bl-prov', { hasText: /sample data/i }).first()).toBeVisible({ timeout: 20_000 });
      await expectNoBlocking(page, `${path} (sample)`);
    });
  }

  test('the "why" drawer is named, keyboard-operable and passes', async ({ page }) => {
    await open(page, '/app/launches');
    const why = page.locator('.bl-whybtn').first();
    await why.focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: /why this score/i });
    await expect(dialog).toBeVisible();
    await expectNoBlocking(page, 'why drawer');
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
    await expect(why).toBeFocused();
  });

  test('a screener result opens its wallet drawer from the keyboard, and passes', async ({ page }) => {
    await open(page, '/app/wallets');
    await page.locator('.bl-cas__sug').first().click();
    await page.getByRole('button', { name: /search wallets/i }).click();
    const first = page.getByRole('button', { name: /^open wallet/i }).first();
    await expect(first).toBeVisible({ timeout: 20_000 });
    await first.focus();
    await page.keyboard.press('Enter');
    const dialog = page.getByRole('dialog', { name: /^wallet 0x/i });
    await expect(dialog).toBeVisible();
    await expectNoBlocking(page, 'wallet drawer');
    await page.keyboard.press('Escape');
    await expect(dialog).toBeHidden();
  });

  test('a launch row is reachable by keyboard through its own link', async ({ page }) => {
    await open(page, '/app/launches');
    const link = page.locator('tbody .bl-rowact').first();
    await link.focus();
    await expect(link).toBeFocused();
    await page.keyboard.press('Enter');
    await expect(page).toHaveURL(/\/app\/token\/0x[0-9a-f]{40}/);
  });
});
