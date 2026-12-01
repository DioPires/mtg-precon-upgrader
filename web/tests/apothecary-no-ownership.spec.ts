// candidate-pool-v8 (owner decision 2026-12-01): the published candidate pool
// carries no ownership, and the Apothecary shows none. The case serves the real
// pool of one deck through the loader and normalisation, with one synthetic
// remedy on top in the format of a pool written before v8 (an `owned` flag on
// the entry and an `owned` term in its score breakdown), and checks what renders.

import { expect, test } from './support/test';

const DECK = 'anvil-chorus';
const NAME = 'Synthetic Remedy';
const LABEL = 'top 30 by archetype fit and EDHREC play rate · not a quality order';

test.use({ viewport: { width: 390, height: 844 } });

test('a remedy from a pool with the old ownership flag shows no ownership', async ({ page }) => {
  await page.route(`**/data/commanders/${DECK}/candidates.json`, async (route) => {
    const response = await route.fetch();
    const body = (await response.json()) as { candidates: object[] };
    body.candidates.unshift({
      name: NAME,
      cmc: 2,
      mana_cost: '{2}',
      type_line: 'Artifact',
      score: 99,
      score_breakdown: { density: 40, cmc_fit: 20, owned: 15, bracket_fit: 15, decklist_demoted: false },
      matched_archetypes: [],
      owned: true,
      game_changer: true,
      deck_role: null,
      strategy_line: null,
      mitigates_gap: null,
      edhrec_rate: null,
    });
    await route.fulfill({ response, json: body });
  });
  await page.goto(`/deck/${DECK}`);

  const apothecary = page.locator('.gv1-apothecary');
  await expect(apothecary.locator('.gv1-apo-subhead').filter({ hasText: LABEL })).toHaveCount(1);
  await expect(apothecary).not.toContainText(/we own/i);

  const row = apothecary.locator(`.gv1-apo-remedies article.gv1-apo-remedy[data-card-name="${NAME}"]`);
  await expect(row).toHaveCount(1);
  await expect(row.locator('.gv1-apo-remedy-name')).toHaveText(NAME);
  // The row's other tags still render: the flag is the only thing left out.
  await expect(row.locator('.gv1-apo-tag', { hasText: 'game changer' })).toHaveCount(1);
  await expect(row).not.toHaveClass(/\bis-owned\b/);
  await expect(row.locator('.gv1-apo-tag', { hasText: /owned/i })).toHaveCount(0);
  await expect(apothecary.locator('.gv1-apo-tag-owned, .is-owned')).toHaveCount(0);
});
