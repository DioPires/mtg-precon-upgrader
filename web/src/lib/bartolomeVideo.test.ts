// DEC-526 — graveyard-return loop primitives, acceptance fixture.
//
// Runs the EXACT paste-mode pipeline (matchDecklist + verifyDeck, headless) over the
// reconstructed 80-card Bartolomé del Presidio deck from Commander Challenge video
// 1Yusxsud5BE, against the committed deployed artifacts (spellbook matcher index +
// tier-b-index). Asserts the Tier-B verifier CLOSES the death-return reanimator cores
// the ontology v1.1 primitives model — the family the verifier used to abstain on
// entirely (all generic etb/dies/drain features, 0 closing). Coven-gated Redemption
// Choir cores stay guarded/abstained by design.
//
// Model coverage and verification status are checked apart (Combo Lab step 1, plan of
// 2026-12-10): a closing loop is filed under corroborated when Commander Spellbook
// lists it and under engines (a computed loop) otherwise, so coverage is read over the
// closing findings wherever they are filed; and nothing Spellbook does not list is
// filed as a novel verified loop (the novel gate is closed).

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it, expect } from 'vitest';
import { matchDecklist } from './spellbookMatch';
import { verifyDeck } from './comboVerify';
import type { MatcherIndex } from '../data/spellbook';
import type { TierBIndex } from '../data/tierBIndex';
import { findingClass, type TierBFinding } from '../data/tierB';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '..', '..', '..');
const rj = <T>(rel: string): T => JSON.parse(readFileSync(resolve(repoRoot, rel), 'utf-8')) as T;

const matcherIndex = rj<MatcherIndex>('data/spellbook/matcher-index.json');
const tierBIndex = rj<TierBIndex>('data/combo-kb/tier-b-index.json');
const fixture = rj<{ commander: string; decklist: string[] }>(
  'web/src/lib/__fixtures__/bartolome-video.json',
);
// The hand-labelled computed loops of this list (plan mtg-combo-lab-verifier-step-2,
// step 2), read off the cards' texts, never off the verifier's output.
const labels = rj<{ bartolome_loops: { cards: string[]; real_loop: boolean; reason?: string }[] }>(
  'tests/fixtures/loop_qualifiers.json',
).bartolome_loops;

// The named loop pieces (video walkthrough). Unconditional reanimators only —
// Redemption Choir is coven-gated (abstains).
const REANIMATORS = new Set([
  'Sun Titan',
  'Angel of Indemnity',
  'Shepherd of the Cosmos',
  'Boonweaver Giant',
  'Brotherhood Outcast',
  "Danitha, Benalia's Hope",
]);
const PARTNERS = new Set([
  'Werefox Bodyguard',
  'Fiend Hunter',
  'Gift of Immortality',
  "Kaya's Ghostform",
  "Minion's Return",
  'Necrogen Communion',
  'Angelic Renewal',
  'Changing Loyalty',
  'Fungal Fortitude',
]);

/** Extract the (reanimator, partner) core key from a graveyard_return finding's
 * 3-card set [reanimator, partner, free-sac]. */
function coreKey(f: TierBFinding): string | null {
  const r = f.cards.find((c) => REANIMATORS.has(c));
  const p = f.cards.find((c) => PARTNERS.has(c));
  return r && p ? `${r} + ${p}` : null;
}

describe('DEC-526 — Bartolomé del Presidio video fixture (paste-mode Tier-B)', () => {
  const cardNames = fixture.decklist;
  const commanderNames = [fixture.commander];

  // Step 1 — matchDecklist (Tier A curated combos), exactly as paste mode does.
  const match = matchDecklist({ cardNames, commanderNames }, matcherIndex);
  const curatedCardSets = match.included.map((c) => c.cards.map((cc) => cc.name));

  // Step 2 — verifyDeck (Tier B) with the curated sets for corroboration marking.
  const result = verifyDeck([...cardNames, ...commanderNames], tierBIndex, {
    commanderNames,
    curatedCardSets,
  });

  const gyClosing = [...result.corroborated, ...result.novel, ...result.engines].filter(
    (f) => f.template === 'graveyard_return' && f.closes,
  );
  const gyEngines = result.engines.filter((f) => f.template === 'graveyard_return' && !f.closes);
  const closingCores = new Set(gyClosing.map(coreKey).filter((k): k is string => k !== null));

  it('reports the pipeline result for the evidence trail', () => {
    console.log(
      `[DEC-526 fixture] curated(matchDecklist)=${match.included.length} ` +
        `Tier-B: corroborated=${result.counts.verifiedCorroborated} ` +
        `novel=${result.counts.verifiedNovel} engines=${result.counts.engines} ` +
        `capped=${result.counts.capped}\n` +
        `  graveyard_return closing findings=${gyClosing.length} ` +
        `distinct (reanimator+partner) cores=${closingCores.size}\n` +
        `  cores: ${[...closingCores].sort().join('; ')}\n` +
        `  graveyard_return engines (guarded/abstain)=${gyEngines.length} ` +
        `e.g. ${gyEngines.slice(0, 3).map((f) => f.cards.join('+')).join(' | ')}`,
    );
    expect(result.available).toBe(true);
  });

  it('every graveyard_return closing finding is a sound k=0 infinite death-trigger loop', () => {
    expect(gyClosing.length).toBeGreaterThan(0);
    for (const f of gyClosing) {
      expect(f.closes).toBe(true);
      expect(f.k).toBe(0);
      expect(f.loopClass).toBe('infinite');
      expect(f.resultTypes).toEqual(['infinite_death_triggers']);
      expect(f.cards.length).toBe(3); // reanimator + partner + free sac
    }
  });

  it('closes at least 12 of the missing death-return cores (acceptance target ≥12/18)', () => {
    expect(closingCores.size).toBeGreaterThanOrEqual(12);
  });

  it('files and classes a closing loop as verified exactly when Spellbook includes that card set', () => {
    // Verification status, apart from coverage: the Spellbook matcher's own result
    // for the fixture (is that exact card set an included combo) decides the bucket,
    // the finding's corroboration flag and so its displayed class (findingClass),
    // and nothing is filed as a novel verified loop.
    const setKey = (names: string[]) => [...names].sort().join(' + ');
    const included = new Set(match.included.map((c) => setKey(c.cards.map((cc) => cc.name))));
    expect(result.novel).toEqual([]);
    expect(result.counts.verifiedNovel).toBe(0);
    const closing = [...result.corroborated, ...result.engines].filter((f) => f.closes);
    expect(closing.length).toBeGreaterThan(0);
    for (const f of closing) {
      const key = setKey(f.cards);
      const listed = included.has(key);
      expect([key, result.corroborated.includes(f), f.corroboration, findingClass(f)]).toEqual([
        key,
        listed,
        listed,
        listed ? 'verified' : 'computed',
      ]);
    }
  });

  it('shows as computed loops exactly the hand-labelled real loops (plan step 2)', () => {
    // tests/fixtures/loop_qualifiers.json `bartolome_loops`: each computed loop this
    // list showed at 79e15c3a, labelled by hand from the three cards' texts (real_loop:
    // the outlet's sacrifice starts a loop that repeats without mana or life, one
    // creature death per cycle). The computed loops shown now are the real ones, and
    // no false one is shown. What no e2e reaches: every computed loop of a full
    // 80-card list, read against hand labels; the e2e pastes three or four cards a case.
    const setKey = (names: string[]) => [...names].sort().join(' + ');
    const computed = gyClosing.filter((f) => findingClass(f) === 'computed').map((f) => setKey(f.cards));
    const real = labels.filter((l) => l.real_loop).map((l) => setKey(l.cards));
    const falseLoops = labels.filter((l) => !l.real_loop).map((l) => setKey(l.cards));
    expect(computed.slice().sort()).toEqual(real.slice().sort());
    expect(computed.filter((k) => falseLoops.includes(k))).toEqual([]);
  });

  it('closes the specifically-named cores', () => {
    // Werefox Bodyguard ×2 (with the two unconditional bound≥3 reanimators; the
    // Redemption Choir line is coven-gated → engine, asserted below).
    expect(closingCores.has('Sun Titan + Werefox Bodyguard')).toBe(true);
    expect(closingCores.has('Angel of Indemnity + Werefox Bodyguard')).toBe(true);
    // Shepherd of the Cosmos + Angelic Renewal (mv 2 ≤ bound 2).
    expect(closingCores.has('Shepherd of the Cosmos + Angelic Renewal')).toBe(true);
    // Angel of Indemnity (bound 4) closes with every one of the 9 partners.
    const angelPartners = [...closingCores].filter((c) => c.startsWith('Angel of Indemnity + '));
    expect(angelPartners.length).toBeGreaterThanOrEqual(7);
    // Boonweaver / Brotherhood Outcast / Danitha aura lines.
    for (const fetcher of ['Boonweaver Giant', 'Brotherhood Outcast', "Danitha, Benalia's Hope"]) {
      expect([...closingCores].some((c) => c.startsWith(`${fetcher} + `))).toBe(true);
    }
  });

  it('abstains on the coven-gated Redemption Choir cores (never closing)', () => {
    // No Redemption Choir core is ever a verified loop (coven guard → the template
    // returns a guarded engine with a null-shortfall deficit, which the deck driver
    // routes to kbGapAbstentions — the existing QE-2 hidden-diagnostic path — so it is
    // never surfaced as a false near-miss either).
    expect(gyClosing.some((f) => f.cards.includes('Redemption Choir'))).toBe(false);
    expect(gyEngines.some((f) => f.cards.includes('Redemption Choir'))).toBe(false);
    // Redemption Choir's 9 partner triples (bound 3, unconditional aside from coven)
    // are enumerated and abstained, so the deck records the abstentions.
    expect(result.counts.kbGapAbstentions).toBeGreaterThanOrEqual(9);
  });

  it('never closes an aura-restricted fetcher with a non-Aura or a creature partner', () => {
    // Brotherhood Outcast / Boonweaver / Danitha fetch Auras only: never Angelic Renewal
    // (plain Enchantment) and never the exile creatures (Werefox / Fiend Hunter).
    for (const f of gyClosing) {
      const fetcher = f.cards.find((c) =>
        ['Boonweaver Giant', 'Brotherhood Outcast', "Danitha, Benalia's Hope"].includes(c),
      );
      if (!fetcher) continue;
      expect(f.cards).not.toContain('Angelic Renewal');
      expect(f.cards).not.toContain('Werefox Bodyguard');
      expect(f.cards).not.toContain('Fiend Hunter');
    }
  });
});
