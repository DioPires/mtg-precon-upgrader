// DEC-534 — Combo Lab redesign smoke (control rail + report column).
// Covers: fleet report render, paste-mode full pipeline, unresolved-lines
// warning, copy text/markdown exports, completions, Tier-B region in paste
// mode, deck-URL loader message, and the shared-face rule (a face several cards
// share names none of them, in a pasted list and in the owned collection).

import { expect, test, type Page } from './support/test';

test('Combos nav link reaches the route with the lab shell', async ({ page }) => {
  await page.goto('/codex');
  await page.getByRole('link', { name: /combos/i }).first().click();
  await expect(page).toHaveURL(/\/combos/);
  await expect(page.getByRole('heading', { name: /combo lab/i })).toBeVisible();
  // Control rail with the mode toggle + tier legend.
  await expect(page.getByRole('complementary', { name: /combo lab controls/i })).toBeVisible();
  await expect(page.getByRole('button', { name: /fleet deck/i })).toHaveAttribute(
    'aria-pressed',
    'true',
  );
});

test('fleet mode renders the disclosure band first with the five stats', async ({ page }) => {
  await page.goto('/combos');
  // The Disclosure opens the report: five stat cells + goldfish caveat + corpus stamp.
  const summary = page.getByRole('region', { name: /bracket and rule-0 disclosure/i });
  await expect(summary).toBeVisible();
  await expect(summary.locator('.gv1-lab-stat')).toHaveCount(5);
  await expect(summary.locator('.gv1-lab-summary-foot')).toContainText(/goldfish/i);
  await expect(summary.locator('.gv1-lab-summary-foot')).toContainText(/corpus/i);
  // Tier-A framing box keeps the epistemic copy.
  await expect(page.locator('.gv1-lab-framing').first()).toContainText(/human-verified/i);
  await expect(page.locator('.gv1-lab-tier-a').first()).toBeVisible();
  // Attribution footer.
  await expect(page.locator('.gv1-lab-attrib')).toContainText(/commander spellbook/i);
  await expect(page.locator('.gv1-lab-attrib')).toContainText(/wizards of the coast/i);
});

test('fleet mode surfaces curated combos and the deck picker writes ?deck=', async ({ page }) => {
  await page.goto('/combos?mode=fleet&deck=eternal-agony');
  // Included section lists Tier-A finding cards with a Spellbook permalink.
  const combo = page.locator('.gv1-lab-combo').first();
  await expect(combo).toBeVisible();
  await expect(combo.locator('.gv1-lab-tier-a')).toBeVisible();
  await expect(combo.locator('.gv1-lab-link')).toHaveAttribute(
    'href',
    /commanderspellbook\.com\/combo\//,
  );
  // Deck picker is a listbox; picking a row writes that deck's id to the URL
  // (id read from the DOM — no hardcoded catalog order).
  const picker = page.getByRole('listbox', { name: /fleet decks/i });
  await expect(picker).toBeVisible();
  const firstOption = picker.getByRole('option').first();
  const deckId = await firstOption.getAttribute('data-deck-id');
  expect(deckId).toBeTruthy();
  await firstOption.click();
  await expect(page).toHaveURL(new RegExp(`deck=${deckId}`));
  await expect(firstOption).toHaveAttribute('aria-selected', 'true');
});

test('paste mode runs the full pipeline and warns about unresolved lines', async ({ page }) => {
  await page.goto('/combos?mode=paste');
  await page
    .locator('.gv1-lab-textarea')
    .fill('1 Sheoldred, the Apocalypse\n1 Peer into the Abyss\n12345');
  await page.getByRole('button', { name: /analyze/i }).click();
  // Disclosure band renders with the paste-specific "cards analyzed" stat.
  const summary = page.getByRole('region', { name: /bracket and rule-0 disclosure/i });
  await expect(summary).toBeVisible();
  await expect(summary.locator('.gv1-lab-stats')).toContainText(/cards analyzed/i);
  // The known 2-card combo matches as a Tier-A finding card.
  await expect(page.locator('.gv1-lab-combo').first()).toBeVisible();
  // IN-6 — the unresolvable line is disclosed, not silently dropped.
  const warn = page.locator('.gv1-lab-warn').first();
  await expect(warn).toContainText(/could not be read/i);
  await expect(warn).toContainText('12345');
  // NF-3 timing note in the rail.
  await expect(page.locator('.gv1-lab-note', { hasText: /parse\+match/i })).toBeVisible();
});

test('paste mode runs the Tier-B verifier and surfaces a known loop (DEC-516)', async ({
  page,
}) => {
  await page.goto('/combos?mode=paste');
  // A known 2-card infinite-mana loop: the client-side verifier should surface it
  // in the section of loops and near-misses (step 1: the section is named for what
  // it holds, since a computed loop or a near-miss is not verified).
  await page.locator('.gv1-lab-textarea').fill('1 Basalt Monolith\n1 Forsaken Monument');
  await page.getByRole('button', { name: /analyze/i }).click();
  const tierB = page.getByRole('region', { name: 'Loops and near-misses' });
  await expect(tierB).toBeVisible();
  await expect(tierB).toContainText(/Basalt Monolith/);
  await expect(tierB).toContainText(/Forsaken Monument/);
  // Completions also run for paste mode inside the new layout.
  const panel = page.getByRole('region', { name: 'Add a synergy' });
  await expect(panel).toBeVisible();
  await expect(panel.locator('.gv1-lab-note', { hasText: /pool cards/i })).toBeVisible({
    timeout: 30000,
  });
});

test('export copies a tier-labeled plain-text report to the clipboard', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto('/combos?mode=fleet&deck=eternal-agony');
  await expect(page.locator('.gv1-lab-combo').first()).toBeVisible();
  await page.getByRole('button', { name: /copy text/i }).click();
  await expect(page.getByRole('button', { name: /copied/i })).toBeVisible();
  const clip = await page.evaluate(() => navigator.clipboard.readText());
  expect(clip).toContain('TIER A — CURATED');
  expect(clip).toContain('Commander Spellbook');
});

test('Markdown export preserves tier labels + attribution (RT-4)', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.goto('/combos?mode=fleet&deck=eternal-agony');
  await expect(page.locator('.gv1-lab-combo').first()).toBeVisible();
  await page.getByRole('button', { name: /copy markdown/i }).click();
  const clip = await page.evaluate(() => navigator.clipboard.readText());
  expect(clip).toContain('# Combo Lab');
  expect(clip).toContain('Tier A · Combos present');
  expect(clip).toContain('Wizards of the Coast');
});

test('completions auto-run with price + owned filters (NM-1/NM-5)', async ({ page }) => {
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  const panel = page.getByRole('region', { name: 'Add a synergy' });
  await expect(panel).toBeVisible();
  // The pool scan runs on its own and reports its latency + filter accounting (NF-4).
  await expect(
    panel.locator('.gv1-lab-note', { hasText: /searched .* pool cards in/i }),
  ).toBeVisible({ timeout: 30000 });
  await expect(panel.locator('.gv1-lab-note', { hasText: /color identity/i })).toBeVisible();
  // Filters: max price input, currency select, owned-only chip (disabled — no
  // collection imported in this fresh browser context).
  await expect(panel.getByPlaceholder('any')).toBeVisible();
  await expect(panel.getByRole('combobox')).toBeVisible();
  const ownedChip = panel.getByRole('button', { name: /owned only/i });
  await expect(ownedChip).toBeDisabled();
  await expect(panel).toContainText(/import in § IX Shopping/i);
  // At least one completion row renders with the 58px thumb anatomy.
  await expect(panel.locator('.gv1-lab-comp').first()).toBeVisible();
});

test('deck-URL input degrades with an actionable message when blocked (IN-2)', async ({ page }) => {
  // Moxfield's deck API refuses a headless browser. Give that refusal here, so
  // the case sends nothing to the host (DEC-1071). The stub stops and names a
  // Moxfield request that no route of the spec answers.
  await page.route('https://api2.moxfield.com/**', (route) => route.fulfill({ status: 403, body: '' }));
  await page.goto('/combos?mode=paste');
  await page.getByPlaceholder(/moxfield\.com\/decks/i).fill('https://www.moxfield.com/decks/xxxxx');
  await page.getByRole('button', { name: /^load$/i }).click();
  // The route above answers 403, the refusal that the live host gives a
  // headless browser. The page shows that status and the paste fallback.
  await expect(page.locator('.gv1-lab-url-msg')).toBeVisible({ timeout: 15000 });
  await expect(page.locator('.gv1-lab-url-msg')).toContainText('moxfield returned HTTP 403');
});

// A face name that several cards share (the five Strixhaven back faces such as
// "Peer Review" and "Omit Variables", each on three cards) names none of them:
// a pasted line naming only that face is disclosed as skipped, and an owned
// collection line identifies only the card it names. A full name, a front-face
// name and a back-face name only one card has still name their card.
test('paste mode skips a face name that several cards share (shared-face rule)', async ({ page }) => {
  await page.goto('/combos?mode=paste');
  await page
    .locator('.gv1-lab-textarea')
    .fill(
      [
        '1 Peer Review',
        '1 Jace, Telepath Unbound',
        '1 Paradox Shaper // Omit Variables',
        '1 Semester Foreseer',
        '1 Qwxz Unprinted Card',
      ].join('\n'),
    );
  await page.getByRole('button', { name: /analyze/i }).click();
  // The KB-gap caveat (DC-6) names the shared face and the unknown name, and
  // none of the names that identify one card.
  const gap = page.locator('.gv1-lab-warn', { hasText: /no\s+knowledge-base entry/i });
  await expect(gap).toBeVisible();
  await expect(gap).toContainText('2 cards have no');
  await expect(gap).toContainText('Peer Review');
  await expect(gap).toContainText('Qwxz Unprinted Card');
  await expect(gap).not.toContainText('Jace');
  await expect(gap).not.toContainText('Paradox Shaper');
  await expect(gap).not.toContainText('Semester Foreseer');
});

async function ownedOnlyRows(page: Page, owned: string[]): Promise<string[]> {
  await page.addInitScript((entries) => {
    localStorage.setItem('grimoire-owned-cards', JSON.stringify(entries));
  }, owned.map((n) => [n, 1]));
  await page.goto('/combos?mode=fleet&deck=creeping-corruption');
  const panel = page.getByRole('region', { name: 'Add a synergy' });
  await expect(
    panel.locator('.gv1-lab-note', { hasText: /searched .* pool cards in/i }),
  ).toBeVisible({ timeout: 30000 });
  await panel.getByRole('button', { name: /owned only/i }).click();
  await expect(panel.locator('.gv1-lab-note', { hasText: /unowned/i })).toBeVisible();
  const names = await panel.locator('.gv1-lab-comp-name > span[data-card-name]').allTextContents();
  return names.sort();
}

test('owned only: owning one card with a shared back face owns no other (shared-face rule)', async ({
  page,
}) => {
  expect(await ownedOnlyRows(page, ['Paradox Shaper // Omit Variables'])).toEqual([
    'Paradox Shaper // Omit Variables',
  ]);
});

test('owned only: a shared face name alone owns nothing; front and unique back faces own their card', async ({
  page,
}) => {
  expect(
    await ownedOnlyRows(page, ['Omit Variables', 'Void Extrapolator', 'Jace, Telepath Unbound']),
  ).toEqual(["Jace, Vryn's Prodigy // Jace, Telepath Unbound", 'Void Extrapolator // Omit Variables']);
});

test('owned only: a collection of only a shared face name owns none of its cards (shared-face rule)', async ({
  page,
}) => {
  // "Omit Variables" is the back face of Paradox Shaper, Theorix Metamage and Void
  // Extrapolator: owning that name alone owns none of them, so no row is left.
  expect(await ownedOnlyRows(page, ['Omit Variables'])).toEqual([]);
  const panel = page.getByRole('region', { name: 'Add a synergy' });
  // Step 1 (2026-12-10): the panel holds Tier C synergy matches only; no
  // deficit-cover (Tier B) part is left to report an empty list.
  await expect(panel.getByText('No half-edge completions under the current filters.')).toBeVisible();
  await expect(panel).not.toContainText(/computed loop deficits|computed completions/i);
});

// Combo Lab step 1 (plan of 2026-12-10, owner-approved): the lab calls a loop
// verified only when Commander Spellbook lists it, and never says a card
// closes a loop. Paste cases wait for Analyze and the completion search. A
// closing finding is a loop card with no shortfall line; a near-miss shows
// how much mana each iteration is short of a net gain. The Contents row
// "Verified Loops" counts only loops that close and that Spellbook lists.

const loopSection = (page: Page) => page.locator('section:has(#gv1-lab-sec-b)');
const comboSection = (page: Page) => page.locator('section:has(#gv1-lab-sec-a)');
const completionSection = (page: Page) => page.locator('section:has(#gv1-lab-sec-e)');
const loopCards = (page: Page) => loopSection(page).locator('article.gv1-lab-combo');
const closingLoops = (page: Page) => loopCards(page).filter({ hasNot: page.locator('.gv1-lab-leak') });
const tocCount = (page: Page, label: RegExp) =>
  page
    .getByRole('navigation', { name: /report contents/i })
    .getByRole('button', { name: label })
    .locator('.gv1-lab-toc-n');

const TOC_COUNT_ROWS = [
  'Combos Present',
  'Verified Loops',
  'One–Two Cards Away',
  'Synergy Candidates',
  'Add a Synergy',
] as const;
type TocCountRow = (typeof TOC_COUNT_ROWS)[number];

/** A Contents count: a number, or a dash that a screen reader hears as "no count". */
type TocCountExpectation = 'a number' | 'no count';

const escapeRegExp = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

const tocRow = (page: Page, label: TocCountRow) =>
  page
    .getByRole('navigation', { name: /report contents/i })
    .getByRole('button', { name: new RegExp(`^${escapeRegExp(label)}\\s`) });

/** Each Contents count row reads its label, then its number or "no count"; a
 * dash still shows as "—". */
async function expectTocCounts(
  page: Page,
  counts: Record<TocCountRow, TocCountExpectation>,
  options: { timeout?: number } = {},
): Promise<void> {
  for (const label of TOC_COUNT_ROWS) {
    const want = counts[label];
    const row = tocRow(page, label);
    if (want === 'a number') {
      await expect(row).toHaveAccessibleName(new RegExp(`^${escapeRegExp(label)}\\s+\\d+$`), options);
      await expect(row.locator('.gv1-lab-toc-n')).toHaveText(/^\d+$/);
    } else {
      await expect(row).toHaveAccessibleName(new RegExp(`^${escapeRegExp(label)}\\s+no count$`), options);
      const count = row.locator('.gv1-lab-toc-n');
      const dash = count.locator('[aria-hidden="true"]');
      await expect(dash).toHaveText('—');
      await expect(dash).toBeVisible();
      // The words sit in the screen-reader-only box GlyphWords renders, and the
      // dash is the only count text left on screen.
      await expect(count.getByText('no count', { exact: true })).toHaveClass(/(^|\s)gv1-sr-only(\s|$)/);
      const shownText = await count.evaluate((el) => {
        const shown: string[] = [];
        const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        for (let t = walker.nextNode(); t; t = walker.nextNode()) {
          if (!t.parentElement?.closest('.gv1-sr-only')) shown.push(t.textContent ?? '');
        }
        return shown.join('').trim();
      });
      expect(shownText).toBe('—');
    }
  }
}

/** Card names of each loop card in the Tier B section, in page order. */
async function loopNames(page: Page): Promise<string[][]> {
  return loopCards(page).evaluateAll((cards) =>
    cards.map((card) =>
      [...card.querySelectorAll('.gv1-lab-chain [data-card-name]')].map((s) => s.textContent ?? ''),
    ),
  );
}

async function analyzePaste(page: Page, cards: string[]): Promise<void> {
  await page.goto('/combos?mode=paste');
  await page.locator('.gv1-lab-textarea').fill(cards.map((c) => `1 ${c}`).join('\n'));
  await page.getByRole('button', { name: /analyze/i }).click();
  await expect(page.getByRole('region', { name: /bracket and rule-0 disclosure/i })).toBeVisible();
  await expect(
    completionSection(page).locator('.gv1-lab-note', { hasText: /searched .* pool cards in/i }),
  ).toBeVisible({ timeout: 30000 });
}

/** The lines of a copied report under the heading line equal to `heading`, up to
 * the next heading; empty when no line equals it. */
function sectionLines(report: string, heading: string): string[] {
  const lines = report.split('\n');
  const start = lines.indexOf(heading);
  if (start < 0) return [];
  const out: string[] = [];
  for (const line of lines.slice(start + 1)) {
    if (/^(— |## )/.test(line)) break;
    out.push(line);
  }
  return out;
}

test('step 1: Basalt Monolith + Crypt Ghast closes no loop (Swamp-only amplifier)', async ({ page }) => {
  // Crypt Ghast: "Whenever you tap a Swamp for mana, add an additional {B}."
  // Basalt Monolith is an artifact: "{T}: Add {C}{C}{C}." / "{3}: Untap this artifact."
  await analyzePaste(page, ['Basalt Monolith', 'Crypt Ghast']);
  await expect.poll(() => loopNames(page)).toEqual([['Basalt Monolith']]);
  await expect(closingLoops(page)).toHaveCount(0);
  const near = loopCards(page).first();
  await expect(near.locator('.gv1-lab-leak')).toHaveText('1 mana short of a net gain');
  await expect(near).not.toContainText(/verified|computed loop/i);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
});

test('step 1: Loot, the Anomaly is no free outlet (Threshold)', async ({ page }) => {
  // Loot: "Threshold — Sacrifice another creature or planeswalker: ... Activate
  // only if there are seven or more cards in your graveyard."
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Loot, the Anomaly']);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(closingLoops(page)).toHaveCount(0);
});

test('step 1: with Viscera Seer added, Spellbook 2292-3175-4775 stays Tier A and its trace names Seer', async ({
  page,
}) => {
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Loot, the Anomaly', 'Viscera Seer']);
  await expect(comboSection(page).locator('.gv1-lab-link[href*="/2292-3175-4775"]')).toHaveCount(1);
  await expect.poll(() => loopNames(page)).toEqual([['Necrogen Communion', 'Sun Titan', 'Viscera Seer']]);
  await expect(closingLoops(page)).toHaveCount(1);
  const loop = closingLoops(page).first();
  await expect(loop.locator('.gv1-lab-tier-a')).toHaveCount(1);
  await expect(loop.locator('.gv1-lab-step', { hasText: 'Viscera Seer' }).first()).toBeAttached();
  await expect(tocCount(page, /verified loops/i)).toHaveText('1');
});

test('step 1: a listed loop is verified, a computed one is flagged not verified (page and exports)', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await analyzePaste(page, [
    'Basalt Monolith',
    'Forsaken Monument',
    'Angel of Indemnity',
    'Ferocity of the Hunt',
    'Viscera Seer',
  ]);
  // Basalt Monolith + Forsaken Monument is Spellbook combo 4131-4547; Angel of
  // Indemnity + Ferocity of the Hunt + Viscera Seer closes under the model only.
  // (Before step 2 this list had Karmic Guide, which returns only creature cards
  // and so closes no loop with the Aura.)
  await expect(closingLoops(page)).toHaveCount(2);
  const listed = closingLoops(page).filter({ hasText: 'Forsaken Monument' });
  const computed = closingLoops(page).filter({ hasText: 'Angel of Indemnity' });
  await expect(listed.locator('.gv1-lab-tier-a')).toHaveCount(1);
  await expect(listed).not.toContainText(/not verified/i);
  await expect(computed.locator('.gv1-lab-tier-a')).toHaveCount(0);
  await expect(computed).toContainText('Computed loop — not verified');
  await expect(computed).not.toContainText(/verified by the model/i);
  await expect(tocCount(page, /verified loops/i)).toHaveText('1');

  // Each copied format: its Tier B heading, both loop rows (with their labels and
  // their full card lists) inside the Tier B loops section (the Tier A section
  // names Basalt Monolith + Forsaken Monument too), and one real Tier C row: the
  // synergy search offers Acrobatic Leap in the strong band, with a price (its
  // amount moves with data refreshes, so only its form is checked).
  const copies: [RegExp, RegExp, string, string, string, string, RegExp][] = [
    [
      /copy text/i,
      /^COMBO LAB/,
      '— TIER B · LOOPS (1 verified · 1 computed) —',
      '• [Tier A · verified, listed by Commander Spellbook] Basalt Monolith + Forsaken Monument',
      '• [Tier B · Computed loop — not verified] Angel of Indemnity + Ferocity of the Hunt + Viscera Seer',
      '— TIER C · SPECULATIVE COMPLETIONS',
      /^• \[Tier C · strong\] Acrobatic Leap \([$€]\d+\.\d{2}\)$/,
    ],
    [
      /copy markdown/i,
      /^# Combo Lab/,
      '## Tier B · Loops (1 verified · 1 computed)',
      '- **[Tier A · verified, listed by Commander Spellbook]** Basalt Monolith + Forsaken Monument',
      '- **[Tier B · Computed loop — not verified]** Angel of Indemnity + Ferocity of the Hunt + Viscera Seer',
      '## Tier C · Speculative completions',
      /^- \*\*\[Tier C · strong\]\*\* Acrobatic Leap \([$€]\d+\.\d{2}\) — adds /,
    ],
  ];
  for (const [button, head, tierBHeading, listedRow, computedRow, tierCPrefix, tierCRow] of copies) {
    await page.getByRole('button', { name: button }).click();
    const clip = () => page.evaluate(() => navigator.clipboard.readText());
    await expect.poll(clip).toMatch(head);
    const report = await clip();
    expect(report).not.toContain('All findings below are TIER A');
    expect(report).not.toMatch(/verified under (the model|Laço)/i);
    expect(report).not.toMatch(/closes the mana leak|loop closed/i);
    const lines = report.split('\n');
    expect(lines).toContain(tierBHeading);
    // Each loop row whole: Markdown adds " — " and the loop class after the card
    // list, which is cut off here (the label's own " — " sits inside its brackets).
    const rows = sectionLines(report, tierBHeading)
      .filter((l) => l.startsWith(listedRow.slice(0, 2)))
      .map((l) => l.replace(/^(- \*\*\[[^\]]+\]\*\* .*?) — .*$/, '$1'));
    expect(rows).toEqual([listedRow, computedRow]);
    const tierCHeading = lines.find((l) => l.startsWith(tierCPrefix));
    expect(tierCHeading).toBeDefined();
    const tierC = sectionLines(report, tierCHeading ?? '');
    expect(tierC.filter((l) => tierCRow.test(l))).toHaveLength(1);
  }
});

test('step 1: with the Tier B index unavailable, each copy says so in its Tier B section', async ({
  page,
  context,
}) => {
  // A 404 makes loadTierBIndex resolve null (web/src/data/tierBIndex.ts), so the
  // Tier B analysis does not run. Before step 1 both copies said so (in the
  // completions section that step 1 removed); they must still say so.
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await page.route(/\/data\/combo-kb\/tier-b-index\.json/, (route) =>
    route.fulfill({ status: 404, body: '' }),
  );
  await analyzePaste(page, ['Basalt Monolith', 'Forsaken Monument']);
  const copies: [RegExp, RegExp, string, string][] = [
    [/copy text/i, /^COMBO LAB/, '— TIER B · LOOPS —', '  Unavailable — the Tier B verifier data could not be loaded.'],
    [/copy markdown/i, /^# Combo Lab/, '## Tier B · Loops', '_Unavailable — the Tier B verifier data could not be loaded._'],
  ];
  for (const [button, head, heading, line] of copies) {
    await page.getByRole('button', { name: button }).click();
    const clip = () => page.evaluate(() => navigator.clipboard.readText());
    await expect.poll(clip).toMatch(head);
    const report = await clip();
    expect(report.split('\n')).toContain(heading);
    expect(sectionLines(report, heading).filter((l) => l.trim())).toEqual([line]);
  }
});

test('step 1: a life-paying outlet is no free outlet (Yawgmoth, Thran Physician)', async ({ page }) => {
  // Yawgmoth: "Pay 1 life, Sacrifice another creature: Put a -1/-1 counter on up
  // to one target creature and draw a card." Spellbook lists no combo of these three.
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Yawgmoth, Thran Physician']);
  await expect(tocCount(page, /combos present/i)).toHaveText('0');
  await expect(closingLoops(page)).toHaveCount(0);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
});

test('step 1: Forsaken Monument does not amplify Staff of Compleation', async ({ page }) => {
  // Staff: "{T}, Pay 2 life: Add one mana of any color." / "{5}: Untap this
  // artifact." Monument: "Whenever you tap a permanent for {C}, add an additional {C}."
  // Staff taps for 1 and untaps for 5: net -4, 5 short of a gain.
  await analyzePaste(page, ['Staff of Compleation', 'Forsaken Monument']);
  await expect.poll(() => loopNames(page)).toEqual([['Staff of Compleation']]);
  const near = loopCards(page).first();
  await expect(near.locator('.gv1-lab-leak')).toHaveText('5 mana short of a net gain');
  await expect(near.locator('.gv1-lab-step', { hasText: 'Forsaken Monument' })).toHaveCount(0);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
});

test('step 1: a mana leak gets no deficit-cover completion row', async ({ page }) => {
  await analyzePaste(page, ['Basalt Monolith', 'Island']);
  const panel = completionSection(page);
  await expect(panel.locator('.gv1-lab-comp', { hasText: /leak|loops? closed/i })).toHaveCount(0);
  await expect(panel).not.toContainText(/computed completions/i);
});

test('step 1: Basalt Monolith + Leyline of Abundance + Karn, Silver Golem stays in the Tier A list', async ({
  page,
}) => {
  await analyzePaste(page, ['Basalt Monolith', 'Leyline of Abundance', 'Karn, Silver Golem']);
  await expect(tocCount(page, /combos present/i)).toHaveText('1');
  const combo = comboSection(page).locator('.gv1-lab-combo');
  await expect(combo).toHaveCount(1);
  await expect(combo.locator('.gv1-lab-chain [data-card-name]')).toHaveText([
    'Karn, Silver Golem',
    'Leyline of Abundance',
    'Basalt Monolith',
  ]);
});

test('step 1: titan-convergence keeps two listed Basalt combos in Tier A and shows neither as a deficit', async ({
  page,
}) => {
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  await expect(tocCount(page, /verified loops/i)).toHaveText('1');
  const tierA = comboSection(page);
  await expect(tierA.locator('.gv1-lab-link[href*="/4131-4235"]')).toHaveCount(1);
  await expect(tierA.locator('.gv1-lab-link[href*="/1978-4131-5089"]')).toHaveCount(1);
  await expect(
    page.locator('.gv1-lab-stat', { hasText: /verified loops/i }).locator('.gv1-lab-stat-n'),
  ).toHaveText('1');
  const deficits = loopCards(page).filter({ has: page.locator('.gv1-lab-leak') });
  const deficitNames = await deficits.evaluateAll((cards) =>
    cards.map((card) =>
      [...card.querySelectorAll('.gv1-lab-chain [data-card-name]')].map((s) => s.textContent ?? '').sort().join(' + '),
    ),
  );
  expect(deficitNames).not.toContain('Basalt Monolith + Rings of Brighthearth');
  expect(deficitNames).not.toContain('Basalt Monolith + Karn, the Great Creator + Voltaic Construct');
});

test('step 1: the browser verifier keeps the Python outlet and amplifier rules', async ({ page }) => {
  // Plan step 1, rows 3 and 4, in the browser copy (web/src/lib/comboVerify.ts).
  // Sun Titan ("Whenever this creature enters or attacks, you may return target
  // permanent card with mana value 3 or less from your graveyard to the
  // battlefield.") and Necrogen Communion (mana value 2; "When enchanted creature
  // dies, return that card to the battlefield under your control.") close a loop
  // with a repeatable free creature sacrifice outlet. Each paste below closed a
  // loop before this step.
  test.setTimeout(600_000);
  const notFree: [string, string][] = [
    // once per turn
    ['Rakdos, the Muscle', 'Sacrifice another creature: ... Activate only once each turn.'],
    // a condition prefix
    ['Reaper of Flight Moonsilver', 'Delirium — Sacrifice another creature: ...'],
    ['Broadside Bombardiers', 'Boast — Sacrifice another creature or artifact: ...'],
    // a subtype, a colour, a "with ..." quality
    ['Atogatog', 'Sacrifice an Atog creature: ...'],
    ['Heroism', 'Sacrifice a white creature: ...'],
    ['Towering Titan', 'Sacrifice a creature with defender: ...'],
    // more than one creature
    ['Tooth and Claw', 'Sacrifice two creatures: ...'],
  ];
  for (const [outlet] of notFree) {
    await test.step(`${outlet} is no free outlet`, async () => {
      await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', outlet]);
      await expect(closingLoops(page)).toHaveCount(0);
    });
  }
  // Controls: forms accepted before this step stay accepted; a flavour word is no
  // condition.
  const free: [string, string][] = [
    ['Elder Arthur Maxson', 'Blind Betrayal — Sacrifice another creature: ...'],
    ['Bartolomé del Presidio', 'Sacrifice another creature or artifact: ...'],
  ];
  for (const [outlet] of free) {
    await test.step(`${outlet} stays a free outlet`, async () => {
      await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', outlet]);
      await expect(closingLoops(page)).toHaveCount(1);
      await expect(closingLoops(page).filter({ hasText: outlet })).toHaveCount(1);
    });
  }
  // Amplifiers. Basalt Monolith: "{T}: Add {C}{C}{C}." / "{3}: Untap this
  // artifact." (net 0). Neither card below adds mana each time Basalt Monolith is
  // tapped, so only the Basalt-only near-miss remains.
  const notAmplifiers: [string, string][] = [
    // mana text without a per-tap trigger
    ['Black Mana Battery', '{T}, Remove any number of charge counters from this artifact: Add {B}, then add an additional {B} for each charge counter removed this way.'],
    // a typed per-tap trigger
    ['Autumn Willow, Harmony', 'Whenever you tap a land creature for mana, add an additional {G}.'],
  ];
  for (const [card] of notAmplifiers) {
    await test.step(`${card} does not amplify Basalt Monolith`, async () => {
      await analyzePaste(page, ['Basalt Monolith', card]);
      await expect.poll(() => loopNames(page)).toEqual([['Basalt Monolith']]);
      await expect(closingLoops(page)).toHaveCount(0);
    });
  }
});

// Combo Lab step 2 (plan mtg-combo-lab-verifier-step-2, step 3): the loop
// qualifiers in the browser copy (web/src/lib/comboVerify.ts). The card texts quoted
// are the oracle texts; the values read off them are in
// tests/fixtures/loop_qualifiers.json. Each paste below closed a loop before step 2,
// except the listed loops, which must stay verified.
test('step 2: Karmic Guide returns only creature cards, so it does not loop with an Aura', async ({ page }) => {
  // Karmic Guide: "When this creature enters, return target creature card from your
  // graveyard to the battlefield." Ferocity of the Hunt is an Aura: "When enchanted
  // creature dies, return that card to the battlefield tapped under its owner's
  // control." Viscera Seer: "Sacrifice a creature: Scry 1."
  await analyzePaste(page, ['Karmic Guide', 'Ferocity of the Hunt', 'Viscera Seer']);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(loopCards(page)).toHaveCount(0);
});

test('step 2: Greater Gargadon is no free outlet (activate only if suspended); Viscera Seer is', async ({
  page,
}) => {
  // Greater Gargadon: "Sacrifice an artifact, creature, or land: Remove a time
  // counter from this card. Activate only if this card is suspended." Sun Titan
  // returns "target permanent card with mana value 3 or less"; Necrogen Communion
  // (mana value 2): "When enchanted creature dies, return that card to the
  // battlefield under your control."
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Greater Gargadon']);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(closingLoops(page)).toHaveCount(0);
  // Control: the same core with a free outlet is Spellbook combo 2292-3175-4775.
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Viscera Seer']);
  await expect.poll(() => loopNames(page)).toEqual([['Necrogen Communion', 'Sun Titan', 'Viscera Seer']]);
  await expect(closingLoops(page).locator('.gv1-lab-tier-a')).toHaveCount(1);
  await expect(tocCount(page, /verified loops/i)).toHaveText('1');
});

test('step 2: a card that is not a loop outlet does not hide one that is', async ({
  page,
}) => {
  // Betrothed of Fire is an "Enchantment — Aura" ("Sacrifice an untapped creature:
  // Enchanted creature gets +2/+0 until end of turn."), so it is no loop outlet: it
  // leaves with the creature it enchants, the one the loop sacrifices. Goblin
  // Bombardment ("Sacrifice a creature: This enchantment deals 1 damage to any
  // target.") is one, and the core shows with it. Angel of Indemnity: "When
  // this creature enters, return target permanent card with mana value 4 or less from
  // your graveyard to the battlefield." Spellbook lists no combo of these cards.
  await analyzePaste(page, ['Angel of Indemnity', 'Ferocity of the Hunt', 'Betrothed of Fire', 'Goblin Bombardment']);
  await expect.poll(() => loopNames(page)).toEqual([['Angel of Indemnity', 'Ferocity of the Hunt', 'Goblin Bombardment']]);
  const loop = closingLoops(page);
  await expect(loop).toHaveCount(1);
  await expect(loop).toContainText('Computed loop — not verified');
  await expect(loop.locator('.gv1-lab-step', { hasText: 'Goblin Bombardment: sacrifice Angel of Indemnity' })).toHaveCount(1);
  await expect(loop).not.toContainText('Betrothed of Fire');
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
});

test('step 2: an Aura is no loop outlet: it leaves with the creature the loop sacrifices', async ({ page }) => {
  // Betrothed of Fire, "Enchantment — Aura": "Enchant creature / Sacrifice an untapped
  // creature: Enchanted creature gets +2/+0 until end of turn." Sun Titan returns
  // "target permanent card with mana value 3 or less"; Necrogen Communion (mana value
  // 2): "When enchanted creature dies, return that card to the battlefield under your
  // control." Sacrificing the creature Betrothed enchants puts Betrothed into the
  // graveyard with it.
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Betrothed of Fire']);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(loopCards(page)).toHaveCount(0);
});

test('step 2: the loop index is fetched under a key of the corpus, ontology and extractor versions', async ({
  page,
}) => {
  // The index is derived from the KB entries, the ontology and the extractor, so a
  // rebuild that moves only the ontology or the extractor (as the loop qualifiers
  // did) must change the URL the browser fetches it from.
  const indexRequest = page.waitForRequest(/\/data\/combo-kb\/tier-b-index\.json/);
  await analyzePaste(page, ['Sun Titan', 'Necrogen Communion', 'Viscera Seer']);
  const meta = (await (await page.request.get('/data/combo-kb/feature-index.meta.json')).json()) as Record<
    string,
    string
  >;
  const key = [meta.corpusVersion, meta.ontologyVersion, meta.extractorVersion].join('|');
  expect([meta.ontologyVersion, meta.extractorVersion]).toEqual(['1.2.1', 'det-1.1.0']);
  expect(new URL((await indexRequest).url()).searchParams.get('v')).toBe(key);
});

test('step 2: listed loops stay verified: Fiend Hunter exiles on entering, Fool\'s Demise returns to the hand', async ({
  page,
}) => {
  // Fiend Hunter: "When this creature enters, you may exile another target creature.
  // When this creature leaves the battlefield, return the exiled card to the
  // battlefield under its owner's control." Spellbook combo 1734-2292-3175.
  await analyzePaste(page, ['Sun Titan', 'Fiend Hunter', 'Viscera Seer']);
  await expect.poll(() => loopNames(page)).toEqual([['Fiend Hunter', 'Sun Titan', 'Viscera Seer']]);
  await expect(closingLoops(page).locator('.gv1-lab-tier-a')).toHaveCount(1);
  await expect(closingLoops(page)).not.toContainText(/not verified/i);
  await expect(tocCount(page, /verified loops/i)).toHaveText('1');
  // Danitha, Benalia's Hope: "... you may put an Aura or Equipment card from your hand
  // or graveyard onto the battlefield attached to Danitha." Fool's Demise: "When
  // enchanted creature dies, return that card to the battlefield under your control.
  // When this Aura is put into a graveyard from the battlefield, return it to its
  // owner's hand." Spellbook combo 710-1703-2292.
  await analyzePaste(page, ["Danitha, Benalia's Hope", "Fool's Demise", 'Viscera Seer']);
  await expect.poll(() => loopNames(page)).toEqual([["Danitha, Benalia's Hope", "Fool's Demise", 'Viscera Seer']]);
  await expect(closingLoops(page).locator('.gv1-lab-tier-a')).toHaveCount(1);
  await expect(closingLoops(page)).not.toContainText(/not verified/i);
  await expect(tocCount(page, /verified loops/i)).toHaveText('1');
});

test('step 2: Turncoat Kunoichi exiles only an opponent\'s creature, so it closes no loop', async ({ page }) => {
  // Turncoat Kunoichi: "When this creature enters, choose target creature an opponent
  // controls. Exile that creature until this creature leaves the battlefield."
  await analyzePaste(page, ['Angel of Indemnity', 'Turncoat Kunoichi', 'Viscera Seer']);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(loopCards(page)).toHaveCount(0);
});

test('step 2: Phyrexian Delver costs life each time it returns a creature, so it shows nothing', async ({ page }) => {
  // Phyrexian Delver: "When this creature enters, return target creature card from
  // your graveyard to the battlefield. You lose life equal to that card's mana value."
  await analyzePaste(page, ['Phyrexian Delver', 'Fiend Hunter', 'Viscera Seer']);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(loopCards(page)).toHaveCount(0);
});

// Reported 2026-12-11: after the "Deep couplings" scan in paste mode, both
// copies dropped the Tier C completion rows that the page still showed, and the
// Contents row "Add a Synergy" lost its count. The expected rows are read off the
// page: the copies list every row the page shows, in the page's order (a copy
// may list more: the page shows the first ten).
test('the deep couplings scan keeps the Tier C rows the page shows in both copies', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await analyzePaste(page, [
    'Basalt Monolith',
    'Forsaken Monument',
    'Ferocity of the Hunt',
    'Karmic Guide',
    'Viscera Seer',
  ]);
  const rowNames = () =>
    completionSection(page).locator('.gv1-lab-comp-name > span[data-card-name]').allTextContents();
  const shown = await rowNames();
  expect(shown).toContain('Acrobatic Leap');
  // The Contents row "Add a Synergy" counts the completion rows: a positive
  // integer before the scan, and the same after it.
  const addCount = tocCount(page, /add a synergy/i);
  await expect(addCount).toHaveText(/^[1-9]\d*$/);
  const countBefore = await addCount.innerText();
  await page.getByRole('button', { name: 'Deep couplings — scan triples & 4-cycles' }).click();
  await expect(page.getByRole('button', { name: 'Hide triples & 4-cycles' })).toBeVisible();
  // The page still shows the same rows after the scan.
  expect(await rowNames()).toEqual(shown);
  await expect(addCount).toHaveText(countBefore);

  const copies: [RegExp, RegExp, string, RegExp][] = [
    [/copy text/i, /^COMBO LAB/, '— TIER C · SPECULATIVE COMPLETIONS', /^• \[Tier C · \w+\] (.+) \((?:[$€]\d+\.\d{2}|—)\)$/],
    [/copy markdown/i, /^# Combo Lab/, '## Tier C · Speculative completions', /^- \*\*\[Tier C · \w+\]\*\* (.+) \((?:[$€]\d+\.\d{2}|—)\) — adds /],
  ];
  for (const [button, head, tierCPrefix, row] of copies) {
    await page.getByRole('button', { name: button }).click();
    const clip = () => page.evaluate(() => navigator.clipboard.readText());
    await expect.poll(clip).toMatch(head);
    const report = await clip();
    const heading = report.split('\n').find((l) => l.startsWith(tierCPrefix));
    expect(heading, `${tierCPrefix} heading`).toBeDefined();
    const names = sectionLines(report, heading ?? '')
      .map((l) => row.exec(l)?.[1])
      .filter((n): n is string => n !== undefined);
    expect(names.slice(0, shown.length)).toEqual(shown);
  }
});

// A fresh paste analysis must not carry the previous analysis's completions.
// The second list here has no card name to search from, so no completion search
// runs for it: the copies and the Contents row must not show the first list's rows.
test('a fresh paste analysis drops the previous completions from both copies', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await analyzePaste(page, [
    'Basalt Monolith',
    'Forsaken Monument',
    'Ferocity of the Hunt',
    'Karmic Guide',
    'Viscera Seer',
  ]);
  // [button, report head, Tier A heading of the second (empty) list, Tier C heading prefix]
  const copies: [RegExp, RegExp, string, string][] = [
    [/copy text/i, /^COMBO LAB/, '— TIER A · COMBOS PRESENT (0) —', '— TIER C · SPECULATIVE COMPLETIONS'],
    [/copy markdown/i, /^# Combo Lab/, '## Tier A · Combos present (0)', '## Tier C · Speculative completions'],
  ];
  const copy = async (button: RegExp, head: RegExp): Promise<string> => {
    await page.evaluate(() => navigator.clipboard.writeText(''));
    await page.getByRole('button', { name: button }).click();
    const clip = () => page.evaluate(() => navigator.clipboard.readText());
    await expect.poll(clip).toMatch(head);
    return clip();
  };
  // The first analysis's copies carry its Tier C section.
  for (const [button, head, , tierCPrefix] of copies) {
    expect(await copy(button, head)).toContain(tierCPrefix);
  }

  await page.locator('.gv1-lab-textarea').fill('12345');
  await page.getByRole('button', { name: /analyze/i }).click();
  await expect(
    completionSection(page).getByText('No deck names available for the completion search.'),
  ).toBeVisible();
  // Control for the unavailable state: the Tier B data loaded and the analysis
  // found nothing, so the section says so and shows no unavailable notice.
  await expect(loopSection(page)).toContainText(/no loops or near-misses found/i);
  await expect(loopSection(page).getByText(/unavailable/i)).toHaveCount(0);
  await expect(tocCount(page, /verified loops/i)).toHaveText('0');
  await expect(tocRow(page, 'Add a Synergy')).toHaveAccessibleName(/^Add a Synergy\s+no count$/);
  await expect(tocCount(page, /add a synergy/i).locator('[aria-hidden="true"]')).toHaveText('—');
  await expect(tocCount(page, /add a synergy/i).locator('[aria-hidden="true"]')).toBeVisible();
  for (const [button, head, emptyTierA, tierCPrefix] of copies) {
    const report = await copy(button, head);
    expect(report.split('\n')).toContain(emptyTierA);
    expect(report).not.toContain(tierCPrefix);
  }
});

// Pressing Analyze again on the same list runs a fresh analysis of the same
// names: both copies carry the Tier C rows the page shows.
test('a second Analyze of the same list keeps the Tier C rows the page shows in both copies', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  await analyzePaste(page, ['Basalt Monolith', 'Forsaken Monument']);
  await expect(tocCount(page, /add a synergy/i)).toHaveText(/^[1-9]\d*$/);
  const seen = await watchAddSynergyCount(page);
  await page.getByRole('button', { name: /analyze/i }).click();
  // The second analysis has landed: since the click the count went to a dash,
  // and it is a number again.
  await expect
    .poll(async () => {
      const values = await seen();
      return values.slice(1, -1).includes('—') && /^[1-9]\d*$/.test(values[values.length - 1]);
    })
    .toBe(true);
  const shown = await completionSection(page)
    .locator('.gv1-lab-comp-name > span[data-card-name]')
    .allTextContents();
  expect(shown.length).toBeGreaterThan(0);
  await expect(tocCount(page, /add a synergy/i)).toHaveText(/^[1-9]\d*$/);
  const copies: [RegExp, RegExp, string, RegExp][] = [
    [/copy text/i, /^COMBO LAB/, '— TIER C · SPECULATIVE COMPLETIONS', /^• \[Tier C · \w+\] (.+) \((?:[$€]\d+\.\d{2}|—)\)$/],
    [/copy markdown/i, /^# Combo Lab/, '## Tier C · Speculative completions', /^- \*\*\[Tier C · \w+\]\*\* (.+) \((?:[$€]\d+\.\d{2}|—)\) — adds /],
  ];
  for (const [button, head, tierCPrefix, row] of copies) {
    await page.evaluate(() => navigator.clipboard.writeText(''));
    await page.getByRole('button', { name: button }).click();
    const clip = () => page.evaluate(() => navigator.clipboard.readText());
    await expect.poll(clip).toMatch(head);
    const report = await clip();
    const heading = report.split('\n').find((l) => l.startsWith(tierCPrefix));
    expect(heading, `${tierCPrefix} heading`).toBeDefined();
    const names = sectionLines(report, heading ?? '')
      .map((l) => row.exec(l)?.[1])
      .filter((n): n is string => n !== undefined);
    expect(names.slice(0, shown.length)).toEqual(shown);
  }
});

/** Every text the Contents row "Add a Synergy" count shows from now on, in
 * order: the value each DOM mutation of the count replaced, then the current one. */
async function watchAddSynergyCount(page: Page): Promise<() => Promise<string[]>> {
  await tocCount(page, /add a synergy/i).evaluate((el) => {
    const replaced: string[] = [];
    new MutationObserver((records) => {
      for (const r of records) {
        if (r.type === 'characterData') replaced.push(r.oldValue ?? '');
        for (const n of r.removedNodes) replaced.push(n.textContent ?? '');
      }
    }).observe(el, { characterData: true, characterDataOldValue: true, childList: true, subtree: true });
    Object.assign(window, { __addSynergyReplaced: replaced });
  });
  return () =>
    tocCount(page, /add a synergy/i).evaluate((el) => {
      const w: Window & { __addSynergyReplaced?: string[] } = window;
      return [...(w.__addSynergyReplaced ?? []), el.textContent ?? ''];
    });
}

// Reported in review 2026-12-11: after a round trip through paste mode (nothing
// analysed there), fleet mode took back the filtered completions of the section
// that went away, while the section came back with default filters.
test('a fleet → paste → fleet round trip never shows the filtered completions of the section that went away', async ({
  page,
}) => {
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  const addCount = tocCount(page, /add a synergy/i);
  await expect(addCount).toHaveText(/^[1-9]\d*$/);
  const unfiltered = await addCount.innerText();
  await completionSection(page).getByLabel('Max price').fill('0.05');
  await expect(addCount).not.toHaveText(unfiltered);
  const filtered = await addCount.innerText();
  expect(filtered).toMatch(/^\d+$/);

  await page.getByRole('button', { name: /paste decklist/i }).click();
  await expect(tocRow(page, 'Add a Synergy')).toHaveAccessibleName(/^Add a Synergy\s+no count$/);
  await expect(addCount.locator('[aria-hidden="true"]')).toHaveText('—');
  const seen = await watchAddSynergyCount(page);
  await page.getByRole('button', { name: /fleet deck/i }).click();
  await expect(completionSection(page).getByLabel('Max price')).toHaveValue('');
  await expect(addCount).toHaveText(unfiltered);
  expect(await seen()).not.toContain(filtered);
});

// Reported in review 2026-12-11: on a fleet deck switch, a completion count was
// published while the previous deck's report was still mounted, and the
// Contents row kept it while the new deck loaded (for good when it failed to load).
test('switching fleet decks shows no completion count while the new deck loads or after it fails', async ({
  page,
}) => {
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  const count = tocCount(page, /add a synergy/i);
  await expect(count).toHaveText(/^[1-9]\d*$/);
  const other = page
    .getByRole('listbox', { name: /fleet decks/i })
    .locator('[role="option"]:not([data-deck-id="titan-convergence"])')
    .first();
  const otherId = await other.getAttribute('data-deck-id');
  expect(otherId).toBeTruthy();
  // Deck B's files are held until the test releases them, then fail.
  let release = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(new RegExp(`/data/commanders/${otherId}/`), async (route) => {
    await released;
    await route.fulfill({ status: 500, body: '' });
  });
  try {
    const seen = await watchAddSynergyCount(page);
    await other.click();
    await expect(page.getByText('consulting the curated corpus …')).toBeVisible();
    await expect(tocRow(page, 'Add a Synergy')).toHaveAccessibleName(/^Add a Synergy\s+no count$/);
    release();
    await expect(page.getByText('Could not load combos')).toBeVisible();
    await expect(tocRow(page, 'Add a Synergy')).toHaveAccessibleName(/^Add a Synergy\s+no count$/);
    await expect(count.locator('[aria-hidden="true"]')).toHaveText('—');
    await expect(count.locator('[aria-hidden="true"]')).toBeVisible();
    // Every value since the click, adjacent repeats collapsed, is one dash (its
    // text is the dash and its screen-reader words): no count held through the
    // loading window, and none published while deck A's report was still mounted
    // during the switch.
    const sinceClick = (await seen()).slice(1).filter((v, i, all) => i === 0 || v !== all[i - 1]);
    expect(sinceClick).toEqual(['—no count']);
  } finally {
    release();
    await page.unrouteAll({ behavior: 'wait' });
  }
});

// Reported in review 2026-12-11: a returning visitor's deck bundle is persisted
// (localStorage), so the deck loads even when data/index.json does not; the
// completion search must still run on the deck's names and colours. Eternal
// Agony is B/R in data/index.json, so a search that lost the colours would
// show another identity and other rows.
test('a persisted fleet deck runs the completion search when the deck index fails to load', async ({
  page,
}) => {
  await page.goto('/combos?mode=fleet&deck=eternal-agony');
  const panel = completionSection(page);
  const rows = panel.locator('.gv1-lab-comp-name > span[data-card-name]');
  const identity = panel.locator('.gv1-lab-note', { hasText: /pool cards/i }).locator('.gv1-rune');
  await expect(identity).toHaveText('BR', { timeout: 15000 });
  await expect(rows.first()).toBeVisible();
  const rowsWithIndex = await rows.allTextContents();
  // Keep the persisted deck bundle, drop the persisted index, fail the index fetch.
  const keys = await page.evaluate(() => {
    for (const k of Object.keys(localStorage)) {
      if (/^gv1-deck-data-v\d+:index$/.test(k)) localStorage.removeItem(k);
    }
    return Object.keys(localStorage);
  });
  expect(keys.some((k) => /^gv1-deck-data-v\d+:deck:eternal-agony$/.test(k))).toBe(true);
  let indexRequests = 0;
  await page.route(/\/data\/index\.json/, async (route) => {
    indexRequests += 1;
    await route.fulfill({ status: 500, body: '' });
  });
  await page.reload();
  await expect(comboSection(page).locator('.gv1-lab-combo').first()).toBeVisible();
  await expect(rows.first()).toBeVisible({ timeout: 15000 });
  await expect(panel.getByText('No deck names available for the completion search.')).toHaveCount(0);
  await expect(identity).toHaveText('BR');
  expect(await rows.allTextContents()).toEqual(rowsWithIndex);
  await expect(tocCount(page, /add a synergy/i)).toHaveText(/^[1-9]\d*$/);
  expect(indexRequests).toBeGreaterThan(0);
});

// Review 2026-12-11: while a second list's completion search cannot finish (its
// price index request is held), the first list's result is still in the page's
// state; neither copy nor the Contents row may show it.
test("a second list whose completion search has not finished shows none of the first list's completions", async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  // The first answer is a 404, which the price loader does not cache
  // (web/src/data/prices.ts), so the second list's section asks again; that
  // request is held until the test ends, then answered 404.
  let priceRequests = 0;
  let release = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(/\/data\/spellbook\/price-index\.json/, async (route) => {
    priceRequests += 1;
    if (priceRequests > 1) await released;
    await route.fulfill({ status: 404, body: '' });
  });
  try {
    await analyzePaste(page, ['Basalt Monolith', 'Forsaken Monument']);
    await expect(tocCount(page, /add a synergy/i)).toHaveText(/^[1-9]\d*$/);
    await page.locator('.gv1-lab-textarea').fill('1 Island');
    await page.getByRole('button', { name: /analyze/i }).click();
    await expect(completionSection(page).getByText(/loading the knowledge base/)).toBeVisible();
    await expect.poll(() => priceRequests).toBe(2);
    await expect(tocRow(page, 'Add a Synergy')).toHaveAccessibleName(/^Add a Synergy\s+no count$/);
    await expect(tocCount(page, /add a synergy/i).locator('[aria-hidden="true"]')).toHaveText('—');
    await expect(tocCount(page, /add a synergy/i).locator('[aria-hidden="true"]')).toBeVisible();
    const copies: [RegExp, RegExp, string, string][] = [
      [/copy text/i, /^COMBO LAB/, '— TIER A · COMBOS PRESENT (0) —', '— TIER C · SPECULATIVE COMPLETIONS'],
      [/copy markdown/i, /^# Combo Lab/, '## Tier A · Combos present (0)', '## Tier C · Speculative completions'],
    ];
    for (const [button, head, secondListTierA, tierCPrefix] of copies) {
      await page.evaluate(() => navigator.clipboard.writeText(''));
      await page.getByRole('button', { name: button }).click();
      const clip = () => page.evaluate(() => navigator.clipboard.readText());
      await expect.poll(clip).toMatch(head);
      const report = await clip();
      expect(report.split('\n')).toContain(secondListTierA);
      expect(report).not.toContain(tierCPrefix);
    }
  } finally {
    release();
    await page.unrouteAll({ behavior: 'wait' });
  }
});

// Owner decision 2026-12-11: three feature pairings left the Tier C pairing
// table (data/combo-kb/ontology.json pairs_with): damage ↔ ping_outlet,
// drain ↔ etb_trigger and dies_trigger ↔ drain. A blind hand read found the
// rows made only of them false almost every time. The rows below were in each
// deck's first six before the change and were made only of those pairings; the
// controls are default rows the same read called true. Each removed row is
// checked in the collapsed view and in the whole list after "Show all".
const synergySection = (page: Page) => page.getByRole('region', { name: 'Tier-C synergies' });

/** The card names of each pair row the Synergy Candidates section shows, each
 * row's names sorted and joined with " + ". */
async function synergyPairRows(page: Page): Promise<string[]> {
  const rows = synergySection(page).locator('.gv1-lab-syn-list').first().locator('.gv1-lab-syn');
  await expect(rows.first()).toBeVisible({ timeout: 15000 });
  return rows.evaluateAll((els) =>
    els.map((el) =>
      [...el.querySelectorAll('.gv1-lab-syn-cards [data-card-name]')]
        .map((s) => s.textContent ?? '')
        .sort()
        .join(' + '),
    ),
  );
}

const REMOVED_PAIRING_ROWS: [deck: string, removed: string, control: [deck: string, row: string]][] = [
  ['eternal-agony', 'Blasphemous Act + Shivan Gorge', ['perpetual-bloom', 'Bloombrute + Vigorbloom Charm']],
  [
    'witherbloom-the-balancer',
    'Enduring Vitality + Torment of Hailfire',
    ['perpetual-bloom', 'Bloombrute + Vigorbloom Charm'],
  ],
  ['eternal-harvest', 'Bojuka Bog + Kokusho, the Evening Star', ['eternal-harvest', 'Buried Alive + Eternal Witness']],
];

for (const [deck, removed, [controlDeck, control]] of REMOVED_PAIRING_ROWS) {
  test(`fleet: ${deck} no longer shows ${removed} in its Synergy Candidates; ${controlDeck} still shows ${control}`, async ({
    page,
  }) => {
    await page.goto(`/combos?mode=fleet&deck=${deck}`);
    const collapsed = await synergyPairRows(page);
    expect(collapsed).toHaveLength(6); // the view before expanding
    expect(collapsed).not.toContain(removed);
    const section = synergySection(page);
    const showAll = section.getByRole('button', { name: /^Show all \d+ pairs$/ });
    const total = Number(/\d+/.exec((await showAll.textContent()) ?? '')?.[0]);
    expect(total).toBeGreaterThan(6);
    await showAll.click();
    await expect(section.getByRole('button', { name: 'Show fewer' })).toBeVisible();
    const all = await synergyPairRows(page);
    expect(all).toHaveLength(total);
    expect(all).not.toContain(removed);
    if (controlDeck === deck) {
      expect(collapsed).toContain(control);
    } else {
      await page.goto(`/combos?mode=fleet&deck=${controlDeck}`);
      await expect.poll(() => synergyPairRows(page)).toContain(control);
    }
  });
}

test('paste: a list holding the removed pairings shows no synergy row for them', async ({ page }) => {
  await analyzePaste(page, [
    'Blasphemous Act',
    'Shivan Gorge',
    'Viscera Seer',
    'Blood Artist',
    'Zulaport Cutthroat',
    'Bojuka Bog',
    'Gray Merchant of Asphodel',
  ]);
  const showAll = synergySection(page).getByRole('button', { name: /^Show all \d+ pairs$/ });
  if (await showAll.count()) {
    await showAll.click();
    await expect(synergySection(page).getByRole('button', { name: 'Show fewer' })).toBeVisible();
  }
  // Before the change these seven rows were shown, each made only of the removed
  // pairings; Blood Artist + Viscera Seer (sacrifice outlet ↔ death payoff) stays.
  const rows = await synergyPairRows(page);
  expect(rows).toContain('Blood Artist + Viscera Seer');
  for (const removed of [
    'Blasphemous Act + Shivan Gorge',
    'Blood Artist + Gray Merchant of Asphodel',
    'Gray Merchant of Asphodel + Zulaport Cutthroat',
    'Bojuka Bog + Gray Merchant of Asphodel',
    'Bojuka Bog + Zulaport Cutthroat',
    'Blood Artist + Zulaport Cutthroat',
    'Blood Artist + Bojuka Bog',
  ]) {
    expect(rows).not.toContain(removed);
  }
});

// Reported 2026-12-11: with the Tier B data not loaded, the page showed the
// loops section as an analysis that ran and found nothing. It must say the
// analysis is unavailable, in text, in the section and the disclosure cell.
async function expectLoopsUnavailable(page: Page): Promise<void> {
  const section = page.getByRole('region', { name: 'Loops and near-misses' });
  await expect(section).toBeVisible();
  await expect(section.getByRole('status')).toHaveText(
    'Unavailable — the Tier B verifier data could not be loaded.',
  );
  await expect(section).not.toContainText(/no loops or near-misses found/i);
  await expect(section.locator('.gv1-lab-sec-note')).toHaveText('unavailable');
  // The Contents row shows a dash and reads "no count", like every Contents
  // count that is absent.
  await expectTocCounts(
    page,
    {
      'Combos Present': 'a number',
      'Verified Loops': 'no count',
      'One–Two Cards Away': 'a number',
      'Synergy Candidates': 'a number',
      'Add a Synergy': 'a number',
    },
    { timeout: 15000 },
  );
}

test('with the Tier B index unavailable, paste mode shows the loops section as unavailable', async ({
  page,
}) => {
  // A 404 makes loadTierBIndex resolve null (web/src/data/tierBIndex.ts).
  await page.route(/\/data\/combo-kb\/tier-b-index\.json/, (route) =>
    route.fulfill({ status: 404, body: '' }),
  );
  await analyzePaste(page, ['Basalt Monolith', 'Forsaken Monument']);
  await expectLoopsUnavailable(page);
});

test("with a deck's tier-b-loops.json unavailable, fleet mode shows the loops section as unavailable and its Contents count as no count", async ({
  page,
}) => {
  // A 404 makes the deck loader keep tierBLoops null (web/src/data/loader.ts).
  await page.route(/\/data\/commanders\/titan-convergence\/tier-b-loops\.json/, (route) =>
    route.fulfill({ status: 404, body: '' }),
  );
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  await expect(comboSection(page).locator('.gv1-lab-combo').first()).toBeVisible();
  await expectLoopsUnavailable(page);
  // The disclosure band's "verified loops" cell (fleet mode only) shows a dash
  // and reads "unavailable" to a screen reader.
  const cell = page.locator('.gv1-lab-stat', { hasText: /verified loops/i });
  await expect(cell.locator('.gv1-lab-stat-n [aria-hidden="true"]')).toHaveText('—');
  const cellTree = await cell.ariaSnapshot();
  expect(cellTree).toMatch(/unavailable/);
  expect(cellTree).not.toContain('—');
});

// Owner decision 2026-12-11: every dash in the Contents keeps its look and reads
// "no count" to a screen reader, whatever the reason the count is absent. One
// test per way a dash appears; the Tier B case is in expectLoopsUnavailable.

const NO_COUNTS = {
  'Combos Present': 'no count',
  'Verified Loops': 'no count',
  'One–Two Cards Away': 'no count',
  'Synergy Candidates': 'no count',
  'Add a Synergy': 'no count',
} as const;

const NUMBERS = {
  'Combos Present': 'a number',
  'Verified Loops': 'a number',
  'One–Two Cards Away': 'a number',
  'Synergy Candidates': 'a number',
  'Add a Synergy': 'a number',
} as const;

test('Contents: before any analysis, paste mode reads every count as no count', async ({ page }) => {
  await page.goto('/combos?mode=paste');
  await expect(page.getByText('Paste a decklist to consult the corpus')).toBeVisible();
  await expectTocCounts(page, NO_COUNTS);
});

test('Contents: fleet mode reads no count while the deck index is held, then numbers', async ({ page }) => {
  let release = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  let indexRequests = 0;
  await page.route(/\/data\/index\.json/, async (route) => {
    indexRequests += 1;
    await released;
    await route.continue();
  });
  try {
    await page.goto('/combos?mode=fleet');
    await expect.poll(() => indexRequests).toBeGreaterThan(0);
    await expectTocCounts(page, NO_COUNTS);
    release();
    await expectTocCounts(page, NUMBERS, { timeout: 15000 });
  } finally {
    release();
    await page.unrouteAll({ behavior: 'wait' });
  }
});

test('Contents: a fleet deck whose files fail to load reads every count as no count', async ({ page }) => {
  await page.route(/\/data\/commanders\/titan-convergence\//, (route) =>
    route.fulfill({ status: 500, body: '' }),
  );
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  await expect(page.getByText('Could not load combos')).toBeVisible();
  await expectTocCounts(page, NO_COUNTS);
});

test('Contents: Add a Synergy reads no count until its search has published, then a number', async ({
  page,
}) => {
  // The price index request is held, so the completion search cannot finish.
  let release = () => {};
  const released = new Promise<void>((resolve) => {
    release = resolve;
  });
  let priceRequests = 0;
  await page.route(/\/data\/spellbook\/price-index\.json/, async (route) => {
    priceRequests += 1;
    await released;
    await route.continue();
  });
  try {
    await page.goto('/combos?mode=paste');
    await page.locator('.gv1-lab-textarea').fill('1 Basalt Monolith\n1 Forsaken Monument');
    await page.getByRole('button', { name: /analyze/i }).click();
    await expect(completionSection(page).getByText(/loading the knowledge base/)).toBeVisible();
    // The section shows its loading line before it asks for the price index (it
    // reads the index's meta file first); wait until the request is held.
    await expect.poll(() => priceRequests).toBe(1);
    await expectTocCounts(page, { ...NUMBERS, 'Add a Synergy': 'no count' });
    release();
    await expectTocCounts(page, NUMBERS, { timeout: 15000 });
  } finally {
    release();
    await page.unrouteAll({ behavior: 'wait' });
  }
});

test("Contents: a fleet deck loaded without its synergy-candidates.json reads Synergy Candidates as no count", async ({
  page,
}) => {
  // A 404 makes the deck loader keep synergyCandidates null (web/src/data/loader.ts).
  await page.route(/\/data\/commanders\/titan-convergence\/synergy-candidates\.json/, (route) =>
    route.fulfill({ status: 404, body: '' }),
  );
  await page.goto('/combos?mode=fleet&deck=titan-convergence');
  await expect(comboSection(page).locator('.gv1-lab-combo').first()).toBeVisible();
  await expectTocCounts(page, { ...NUMBERS, 'Synergy Candidates': 'no count' }, { timeout: 15000 });
});

test('Contents: a paste analysis whose completion search failed reads Add a Synergy as no count', async ({
  page,
}) => {
  // Only the completion search loads the price index (CompletionSec); a 500
  // makes loadPriceIndex throw (web/src/data/prices.ts), so the search fails and
  // the analysis does not.
  await page.route(/\/data\/spellbook\/price-index\.json/, (route) =>
    route.fulfill({ status: 500, body: '' }),
  );
  await page.goto('/combos?mode=paste');
  await page.locator('.gv1-lab-textarea').fill('1 Basalt Monolith\n1 Forsaken Monument');
  await page.getByRole('button', { name: /analyze/i }).click();
  await expect(completionSection(page).getByText(/Could not run completion search/)).toBeVisible();
  await expectTocCounts(page, { ...NUMBERS, 'Add a Synergy': 'no count' });
});

// Owner decision 2026-12-11: an empty deck parameter (?deck=) selects like an
// absent one: the default deck.
test('Contents: an empty deck parameter loads the default deck', async ({ page }) => {
  await page.goto('/combos?mode=fleet&deck=');
  await expect(
    page.getByRole('listbox', { name: /fleet decks/i }).getByRole('option').first(),
  ).toHaveAttribute('aria-selected', 'true');
  await expect(comboSection(page).locator('.gv1-lab-combo').first()).toBeVisible();
  await expectTocCounts(page, NUMBERS, { timeout: 15000 });
});
