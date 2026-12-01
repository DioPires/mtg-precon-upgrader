import { expect, test } from './support/test';

// DEC-185 — The Manifest sorts each subsection by mana value ascending,
// alphabetical tiebreak. The cmc map comes from cardCache, which holds every
// deck card from data/card-metadata.json at first paint (DEC-1102).
test('Manifest subsections render in cmc-ascending order', async ({ page }) => {
  await page.goto('/deck/titan-convergence');
  // Wait for the Manifest section to render.
  await expect(page.locator('.gv1-decklist')).toBeVisible();

  const groups = page.locator('.gv1-dl-group');
  const groupCount = await groups.count();
  expect(groupCount).toBeGreaterThan(2);

  // For each non-Commander group, read card names in render order.
  const groupData = await page.evaluate(() => {
    const groups = Array.from(document.querySelectorAll('.gv1-dl-group'));
    return groups.map((g) => ({
      header: g.querySelector('.gv1-dl-group-head .gv1-serif-sm')?.textContent || '',
      cards: Array.from(g.querySelectorAll('.gv1-dl-row')).map(
        (row) => row.getAttribute('data-card-name') || '',
      ),
    }));
  });

  // The cmc of each card, from the file that the app's card cache holds.
  const cmcByName = await page.evaluate(async () => {
    const file = (await (await fetch('/data/card-metadata.json')).json()) as Record<string, { cmc?: number }>;
    const map: Record<string, number | undefined> = {};
    for (const [name, entry] of Object.entries(file)) map[name] = entry.cmc;
    return map;
  });

  // For each non-Commander group with ≥ 2 cards that have known cmc, assert
  // cmc-then-name ordering across consecutive pairs.
  let pairs = 0;
  for (const grp of groupData) {
    if (grp.header.toLowerCase().startsWith('commander')) continue;
    if (grp.cards.length < 2) continue;
    for (let i = 0; i < grp.cards.length - 1; i++) {
      const a = grp.cards[i];
      const b = grp.cards[i + 1];
      const ca = cmcByName[a];
      const cb = cmcByName[b];
      // Skip pairs where either side is not in the file.
      if (ca == null || cb == null) continue;
      pairs += 1;
      if (ca !== cb) {
        expect(ca, `[${grp.header}] ${a} (${ca}) before ${b} (${cb})`).toBeLessThanOrEqual(cb);
      } else {
        expect(
          a.localeCompare(b),
          `[${grp.header}] ${a} before ${b} (alpha tiebreak at cmc=${ca})`,
        ).toBeLessThanOrEqual(0);
      }
    }
  }
  // Every card of the deck is in the file, so the check is not empty.
  expect(pairs).toBeGreaterThan(50);

  // 2026-12-01: deck records hold no hand-typed price, and a row has two cells, the name and the
  // mana cost, and no price. Mana Vault has a price in card-metadata.json (so in the card cache),
  // Wastes a quantity, and Zhulodok is the commander.
  const rows: Array<[string, string, { label: string } | { text: string }]> = [
    ['Zhulodok, Void Gorger', 'Zhulodok, Void Gorger', { label: 'Mana cost: 5 generic, colorless' }],
    ['Mana Vault', '★Mana Vault (Game Changer)', { label: 'Mana cost: 1 generic' }],
    ['Wastes', 'Wastes ×12', { text: 'LAND' }],
  ];
  for (const [name, nameText, mana] of rows) {
    const cells = page.locator(`.gv1-dl-row[data-card-name="${name}"]`).first().locator(':scope > *');
    await expect(cells, name).toHaveCount(2);
    await expect(cells.nth(0), name).toHaveClass('gv1-dl-name');
    await expect(cells.nth(0), name).toHaveText(nameText);
    await expect(cells.nth(1), name).toHaveClass('gv1-dl-mv');
    if ('label' in mana) await expect(cells.nth(1).locator('[role="img"]'), name).toHaveAttribute('aria-label', mana.label);
    else await expect(cells.nth(1), name).toHaveText(mana.text);
  }

  // Every row, in both groupings (by role, the default, and by type): the name cell and the mana-cost
  // cell, nothing else, and no price cell anywhere in the Manifest.
  const rowShapes = () =>
    page.evaluate(() => {
      const rows = [...document.querySelectorAll('.gv1-decklist .gv1-dl-row')];
      return {
        rows: rows.length,
        other: rows
          .filter((row) => [...row.children].map((cell) => cell.className).join('|') !== 'gv1-dl-name|gv1-dl-mv')
          .map((row) => row.getAttribute('data-card-name')),
        priceCells: document.querySelectorAll('.gv1-dl-price').length,
      };
    });
  for (const grouping of ['role', 'type']) {
    if (grouping === 'type') {
      await page.getByRole('switch', { name: 'Group by type' }).click();
      await expect(page.getByText(/sorted by type/)).toBeVisible();
    }
    const shape = await rowShapes();
    expect(shape.rows, grouping).toBeGreaterThan(50);
    expect(shape.other, grouping).toEqual([]);
    expect(shape.priceCells, grouping).toBe(0);
  }
});
