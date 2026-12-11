// DEC-1110 reviewer's e2e kill case. It passes on 58ca0b3 and fails on the mutant in its title.
// The spec's own route cancels the small pictures with route.abort('aborted'), which the stub's
// check does not name (web/README.md). The stub answers every lookup.
import { expect, test } from './support/test';

test('A1: on /combos, a small picture from the file that fails sends one lookup for that card', async ({ page, context }) => {
  test.setTimeout(90_000);
  const lookups: string[] = [];
  // DEC-1131: the lookup after a failed picture goes in a batch (POST /cards/collection).
  context.on('request', (req) => {
    const u = new URL(req.url());
    if (u.hostname !== 'api.scryfall.com' || u.pathname !== '/cards/collection') return;
    const body = JSON.parse(req.postData() ?? '{}') as { identifiers?: Array<{ name: string }> };
    lookups.push(...(body.identifiers ?? []).map((id) => id.name));
  });
  await context.route('https://cards.scryfall.io/small/**', (route) => route.abort('aborted'));
  await page.goto('/combos');
  await page.locator('.gv1-lab-art').first().waitFor();
  // The pictures load lazily: scroll through the page so that each one starts.
  const height = await page.evaluate(() => document.documentElement.scrollHeight);
  for (let y = 0; y <= height; y += 400) {
    await page.evaluate((top) => window.scrollTo(0, top), y);
    await page.waitForTimeout(150);
  }
  const arts = await page.locator('.gv1-lab-art').evaluateAll((els) =>
    els.map((el) => `${el.getAttribute('data-card-name')}:${el.querySelector('img') ? 'img' : 'none'}`),
  );
  console.log(`A1 arts: ${arts.join(', ')}`);
  // One card of the first deck's completion rows is in card-metadata.json. The four
  // named before Combo Lab step 1 (2026-12-10), Academy Manufactor, Panharmonicon,
  // Roaming Throne and Ancient Stone Idol, sat in the deficit-cover rows the step removed.
  const seeded = ['Well of Lost Dreams'];
  await expect
    .poll(() => seeded.filter((name) => lookups.includes(name)), { timeout: 60_000 })
    .toEqual(seeded);
  await page.waitForTimeout(2_000);
  for (const name of seeded) expect(lookups.filter((n) => n === name)).toHaveLength(1);
});
