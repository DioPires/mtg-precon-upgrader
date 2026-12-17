// The official Commander brackets of 2026-12-14 (owner-approved plan "Adopt
// the official Commander brackets of 2026-12-14", step 2). Each deck's label is
// one of '3', '4' and '5', as the owner accepted it on 2026-12-16; the site
// parses it once (normalize.ts parseBracketLabel) and shows '?' for a stored
// value that is none of them. The cases read the committed fleet, and one
// serves a malformed label for one deck through the loader.

import { expect, test, type Page } from './support/test';

// The accepted labels (owner, 2026-12-16), the same literal as
// tests/test_brackets.py RealFleetTests.LABELS.
const LABELS: Record<string, '3' | '4' | '5'> = {
  'anvil-chorus': '4', 'broodfire-hatchery': '5', 'chain-ignition': '5', 'creeping-corruption': '4',
  'eternal-agony': '5', 'eternal-harvest': '5', 'exponential-growth': '5', 'gathering-shadow': '5',
  'hidden-legion': '3', 'hoard-and-bleed': '5', 'perpetual-bloom': '5', 'scorched-orbit': '5',
  'stampede-acres': '5', 'the-white-forge': '4', 'tidal-legion': '5', 'titan-convergence': '4',
  'verdant-tide': '3', 'witherbloom-the-balancer': '4', 'zada-hedron-grinder': '4',
};
const MALFORMED = 'hidden-legion';

async function deckNames(page: Page): Promise<Record<string, string>> {
  const index = (await (await page.request.get('/data/index.json')).json()) as {
    commanders: Array<{ id: string; name: string }>;
  };
  return Object.fromEntries(index.commanders.map((c) => [c.id, c.name]));
}

/** Serve MALFORMED's deck.json with the old sub-label "4-". */
async function serveMalformedLabel(page: Page): Promise<void> {
  await page.route(`**/data/commanders/${MALFORMED}/deck.json`, async (route) => {
    const response = await route.fetch();
    const deck = (await response.json()) as Record<string, unknown>;
    await route.fulfill({ response, json: { ...deck, bracket: '4-' } });
  });
}

async function stripRows(page: Page): Promise<string[][]> {
  await expect(page.locator('.gv1-codex-grid .gv1-codex-card')).toHaveCount(Object.keys(LABELS).length);
  return page.locator('.gv1-codex-bracket-row').evaluateAll((rows) =>
    rows.map((row) => Array.from(row.children).map((cell) => (cell.textContent ?? '').trim())),
  );
}

async function filteredTitles(page: Page): Promise<string[]> {
  await page.getByRole('button', { name: /bracket 4/i, pressed: false }).click();
  await expect(page.getByRole('button', { name: /bracket 4/i, pressed: true })).toBeVisible();
  return (await page.locator('.gv1-codex-grid .gv1-codex-card-title').allTextContents()).map((t) => t.trim()).sort();
}

test("each deck page's eyebrow shows the deck's accepted label", async ({ page }) => {
  const shown: Record<string, string | null> = {};
  for (const id of Object.keys(LABELS)) {
    await page.goto(`/deck/${id}`);
    // The eyebrow's BRACKET span alone: a brewing deck's "· BREWING" pill follows it.
    const label = page.locator('.gv1-cmd-eyebrow span', { hasText: /^BRACKET / });
    await expect(label).toHaveCount(1);
    shown[id] = ((await label.textContent()) ?? '').match(/^BRACKET (.+)$/)?.[1] ?? null;
  }
  expect(shown).toEqual(LABELS);
});

test('Codex: the strip counts each label, and the bracket 4 filter lists exactly the label-4 decks', async ({ page }) => {
  const names = await deckNames(page);
  await page.goto('/codex');
  expect(await stripRows(page)).toEqual([['3', '2'], ['4', '6'], ['5', '11']]);
  const labelFour = Object.keys(LABELS).filter((id) => LABELS[id] === '4').map((id) => names[id]).sort();
  expect(labelFour).toHaveLength(6);
  expect(await filteredTitles(page)).toEqual(labelFour);
});

test.describe('a stored label that is not 3, 4 or 5', () => {
  test.beforeEach(async ({ page }) => serveMalformedLabel(page));

  test("shows '?' on the deck page and in the Codex strip, and stays out of the bracket 4 filter", async ({ page }) => {
    const names = await deckNames(page);
    await page.goto(`/deck/${MALFORMED}`);
    await expect(page.locator('.gv1-cmd-eyebrow span', { hasText: /^BRACKET / })).toHaveText('BRACKET ?');
    await page.goto('/codex');
    expect(await stripRows(page)).toEqual([['3', '1'], ['4', '6'], ['5', '11'], ['?', '1']]);
    const labelFour = Object.keys(LABELS).filter((id) => LABELS[id] === '4').map((id) => names[id]).sort();
    expect(await filteredTitles(page)).toEqual(labelFour);
  });

  test('sorts last in Compare, ascending and descending', async ({ page }) => {
    const names = await deckNames(page);
    await page.goto('/compare');
    await expect(page.locator('.gv1-cmp-table')).toBeVisible();
    const bracketCol = await page
      .locator('.gv1-cmp-table thead th')
      .evaluateAll((ths) => ths.findIndex((th) => /^bracket/i.test((th.textContent ?? '').trim())));
    expect(bracketCol).toBeGreaterThanOrEqual(0);
    const read = async () =>
      page.locator('.gv1-cmp-table tbody tr').evaluateAll(
        (rows, col) =>
          rows.map((row) => [
            (row.querySelector('.gv1-cmp-td--deck .gv1-serif-md')?.textContent ?? '').trim(),
            (row.querySelectorAll('td')[col]?.textContent ?? '').trim(),
          ]),
        bracketCol,
      );
    const header = page.getByRole('button', { name: /^sort by bracket/i });

    await header.click();
    await expect(page.getByRole('button', { name: /sort by bracket, currently ascending/i })).toBeVisible();
    const ascending = await read();
    await header.click();
    await expect(page.getByRole('button', { name: /sort by bracket, currently descending/i })).toBeVisible();
    const descending = await read();

    // Each deck shows its accepted label ('?' for MALFORMED), and the labels run
    // in order with '?' last: label 3 holds one deck here, since MALFORMED is
    // the label-3 hidden-legion.
    const ids = Object.fromEntries(Object.entries(names).map(([id, name]) => [name, id]));
    const runs = (rows: string[][]) =>
      rows.reduce<Array<[string, number]>>((acc, [, label]) => {
        const last = acc.at(-1);
        if (last && last[0] === label) last[1] += 1;
        else acc.push([label, 1]);
        return acc;
      }, []);
    for (const [order, rows, expected] of [
      ['ascending', ascending, [['3', 1], ['4', 6], ['5', 11], ['?', 1]]],
      ['descending', descending, [['5', 11], ['4', 6], ['3', 1], ['?', 1]]],
    ] as const) {
      expect(rows.map(([name, label]) => [ids[name], label]), order).toEqual(
        rows.map(([name]) => [ids[name], ids[name] === MALFORMED ? '?' : LABELS[ids[name]]]),
      );
      expect(runs(rows), order).toEqual(expected);
    }
  });
});
