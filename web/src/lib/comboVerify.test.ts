// DEC-516 (DEC-476 Phase 4) — paste-mode Tier-B verifier mirror.
//
// Fleet parity: for every fleet deck, run the TS mirror over the deck's decklist +
// commander + curated combos and assert the resulting Tier-B findings match the
// committed per-deck tier-b-loops.json the Python verifier produced (the deployed
// artifacts). This pins byte-parity of the closure verdicts — the CEO's Phase-4
// requirement. Plus targeted unit tests over real KB cards for every template path.

import { readFileSync, existsSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it, expect } from 'vitest';
import { parseMana, verifyDeck } from './comboVerify';
import type { TierBIndex } from '../data/tierBIndex';
import type { TierBCounts, TierBFinding } from '../data/tierB';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '..', '..', '..');
const rj = <T>(rel: string): T => JSON.parse(readFileSync(resolve(repoRoot, rel), 'utf-8')) as T;

const index = rj<TierBIndex>('data/combo-kb/tier-b-index.json');

interface FleetDeck {
  decklist?: { name: string }[];
  commander?: string;
}
interface Included {
  included?: { cards?: ({ name?: string } | string)[] }[];
}
interface DeckTierB {
  counts: TierBCounts;
  verifiedCorroborated: TierBFinding[];
  verifiedNovel: TierBFinding[];
  engines: TierBFinding[];
  capped: TierBFinding[];
}

const fleetIds: string[] = rj<{ commanders: { id: string }[] }>('data/index.json').commanders.map(
  (c) => c.id,
);

/** A finding keyed by its sorted card list (parity is compared as a set, since the
 * committed order carries the fleet crowd-prior ranking the paste path omits). */
function byKey(findings: TierBFinding[]): Map<string, TierBFinding> {
  const m = new Map<string, TierBFinding>();
  for (const f of findings) m.set(f.cards.join(' | '), f);
  return m;
}

/** Closure-relevant fields — everything except crowd-prior-dependent ordering. */
function closureFields(f: TierBFinding) {
  return {
    cards: f.cards,
    closes: f.closes,
    template: f.template,
    loopClass: f.loopClass,
    k: f.k,
    resultTypes: f.resultTypes,
    finiteZoneBound: f.finiteZoneBound,
    trace: f.trace,
    deficit: f.deficit,
    prerequisites: f.prerequisites,
    provenance: f.provenance,
    tierCapped: f.tierCapped,
    corroboration: f.corroboration,
  };
}

describe('parseMana', () => {
  it('prices pure-mana costs', () => {
    expect(parseMana('{3}')).toBe(3);
    expect(parseMana('{1}{B}')).toBe(2);
    expect(parseMana('{C}{C}')).toBe(2);
    expect(parseMana('{2/W}{W}')).toBe(3);
  });
  it('abstains (null) on any non-mana component', () => {
    expect(parseMana('{T}')).toBeNull();
    expect(parseMana('{G}{T}')).toBeNull();
    expect(parseMana('{X}')).toBeNull();
    expect(parseMana('{2}, Sacrifice a creature')).toBeNull();
    expect(parseMana('')).toBeNull();
    expect(parseMana(null)).toBeNull();
  });
});

describe('verifyDeck — titan-convergence known loops', () => {
  const deck = rj<FleetDeck>('data/commanders/titan-convergence/deck.json');
  const combos = rj<Included>('data/commanders/titan-convergence/spellbook-combos.json');
  const names = [...(deck.decklist ?? []).map((c) => c.name), deck.commander ?? ''];
  const curatedCardSets = (combos.included ?? []).map((c) =>
    (c.cards ?? []).map((x) => (typeof x === 'string' ? x : x.name ?? '')),
  );
  const res = verifyDeck(names, index, {
    curatedCardSets,
    commanderNames: deck.commander ? [deck.commander] : [],
  });

  it('corroborates the Basalt Monolith + Forsaken Monument infinite-mana loop', () => {
    const f = res.corroborated.find((x) => x.cards.includes('Forsaken Monument'));
    expect(f).toBeTruthy();
    expect(f!.closes).toBe(true);
    expect(f!.template).toBe('untap_mana');
    expect(f!.k).toBe(0);
    expect(f!.resultTypes).toEqual(['infinite_mana:mana']);
    expect(f!.corroboration).toBe(true);
    expect(f!.prerequisites.guards).toEqual(['control_requirement', 'summoning_sick']);
  });

  it('files Basalt Monolith + Rings of Brighthearth, a listed combo the model leaves short, as an abstention', () => {
    // Commander Spellbook lists Basalt Monolith + Rings of Brighthearth (combo
    // 4131-4235); the model reads a 1-mana leak. Owner decision 2 (plan step 1,
    // 2026-12-10): the listed combo is the better authority, so the model's deficit
    // is not shown — the group is in no bucket and counts as a KB-gap abstention.
    const pair = ['Basalt Monolith', 'Rings of Brighthearth'];
    const isPair = (cards: string[]) => cards.length === 2 && pair.every((c) => cards.includes(c));
    expect(curatedCardSets.some(isPair)).toBe(true);
    for (const bucket of [res.corroborated, res.novel, res.engines, res.capped]) {
      expect(bucket.some((x) => isPair(x.cards))).toBe(false);
    }
    // Plan step 8: titan-convergence goes from 2 engines to 0 and from 36 to 38
    // abstentions, keeping its 1 corroborated loop.
    expect([res.counts.engines, res.counts.kbGapAbstentions, res.counts.verifiedCorroborated]).toEqual([
      0, 38, 1,
    ]);
  });

  it('never reports a novel Tier-B loop for titan (all closing loops are curated)', () => {
    expect(res.novel).toHaveLength(0);
  });
});

describe('DEC-530 — graveyard-return soundness holes stay closed', () => {
  // Every card here is a real KB card in the committed tier-b-index, so these run
  // the exact paste-mode closure path over the shipped artifact.
  // A closing loop is filed under corroborated when Spellbook lists it and under
  // engines (a computed loop) otherwise (plan step 1, rows 1 and 5), so the search
  // covers every bucket a closing finding can sit in.
  const closingGr = (names: string[]) => {
    const r = verifyDeck(names, index, {});
    return [...r.corroborated, ...r.novel, ...r.engines].filter(
      (f) => f.template === 'graveyard_return' && f.closes,
    );
  };

  it('F1 — an opponent-restricted exiler (Fairgrounds Warden) never closes the loop', () => {
    // Fairgrounds Warden can only exile a creature an opponent controls, so it can
    // never exile the loop's own reanimator. It must not form a verified loop.
    expect(closingGr(['Sun Titan', 'Fairgrounds Warden', 'Viscera Seer'])).toHaveLength(0);
    // Positive control: swap in an any-target exiler (Fiend Hunter) — closes.
    const ok = closingGr(['Sun Titan', 'Fiend Hunter', 'Viscera Seer']);
    expect(ok.length).toBeGreaterThan(0);
    expect(ok.every((f) => f.k === 0 && f.loopClass === 'infinite')).toBe(true);
  });

  it('F2 — a self-only saccer (Children of Korlis) is not the loop free outlet', () => {
    // "Sacrifice this creature" fires once on the outlet itself — not a repeatable
    // outlet for the loop's other creatures.
    expect(closingGr(['Sun Titan', 'Fiend Hunter', 'Children of Korlis'])).toHaveLength(0);
    // Positive control: a generic "Sacrifice a creature" outlet (Viscera Seer) closes.
    expect(closingGr(['Sun Titan', 'Fiend Hunter', 'Viscera Seer']).length).toBeGreaterThan(0);
  });
});

describe('free outlet: cases no shipped index record has, so the paste e2e cannot reach them', () => {
  // Plan step 1, row 4. Sun Titan ("Whenever this creature enters or attacks, you may
  // return target permanent card with mana value 3 or less from your graveyard to the
  // battlefield.") and Necrogen Communion (mana value 2; "When enchanted creature
  // dies, return that card to the battlefield under your control.") close a loop with
  // a repeatable free creature sacrifice outlet. Every once_per_turn guard in the
  // shipped index is deterministic, and the one card with the Corrupted prefix also
  // carries that guard, so these cases run on edited copies of shipped records.
  const oidOf = (name: string): string => {
    const hit = Object.entries(index.cards).find(([, r]) => r.n === name);
    if (!hit) throw new Error(`${name} is not in the tier-b-index`);
    return hit[0];
  };
  const withRecord = (name: string, change: (r: TierBIndex['cards'][string]) => void): TierBIndex => {
    const oid = oidOf(name);
    const rec = structuredClone(index.cards[oid]);
    change(rec);
    return { ...index, cards: { ...index.cards, [oid]: rec } };
  };
  const closesWith = (idx: TierBIndex, outlet: string): boolean => {
    const r = verifyDeck(['Sun Titan', 'Necrogen Communion', outlet], idx, {});
    return [...r.corroborated, ...r.novel, ...r.engines].some((f) => f.closes);
  };

  it('reads the once_per_turn guard whatever its provenance (Rakdos, the Muscle, llm-sourced guard)', () => {
    // "Sacrifice another creature: Rakdos gains indestructible until end of turn. Tap
    // it. Activate only once each turn."
    const idx = withRecord('Rakdos, the Muscle', (r) => {
      for (const g of r.gu ?? []) if (g.g === 'once_per_turn') g.p = 'llm';
    });
    expect(closesWith(idx, 'Rakdos, the Muscle')).toBe(false);
  });

  it('drops an outlet whose card has a once_per_turn guard from another ability (Viscera Seer)', () => {
    // "Sacrifice a creature: Scry 1." The guard is per card (plan assumption), so a
    // limit on another ability drops the outlet too. Control: unedited, it closes.
    expect(closesWith(index, 'Viscera Seer')).toBe(true);
    const idx = withRecord('Viscera Seer', (r) => {
      r.gu = [...(r.gu ?? []), { g: 'once_per_turn', p: 'deterministic' }];
    });
    expect(closesWith(idx, 'Viscera Seer')).toBe(false);
  });

  it('rejects the Corrupted prefix on its own (Chittering Skitterling without its guard)', () => {
    // "Corrupted — Sacrifice an artifact or creature: Draw a card. Activate only if an
    // opponent has three or more poison counters and only once each turn."
    const idx = withRecord('Chittering Skitterling', (r) => {
      r.gu = (r.gu ?? []).filter((g) => g.g !== 'once_per_turn');
    });
    expect(closesWith(idx, 'Chittering Skitterling')).toBe(false);
  });
});

describe('verifyDeck — fleet parity vs committed tier-b-loops.json', () => {
  it('covers every catalog deck', () => {
    // Plan step 1, row 5: every deck of data/index.json has a committed file, so no
    // deck drops out of the parity check below.
    const missing = fleetIds.filter(
      (id) => !existsSync(resolve(repoRoot, `data/commanders/${id}/tier-b-loops.json`)),
    );
    expect(missing).toEqual([]);
  });
  for (const id of fleetIds) {
    const tblPath = `data/commanders/${id}/tier-b-loops.json`;
    it(`${id} matches the Python verifier's findings and counts`, () => {
      const deck = rj<FleetDeck>(`data/commanders/${id}/deck.json`);
      const combosPath = `data/commanders/${id}/spellbook-combos.json`;
      const combos = existsSync(resolve(repoRoot, combosPath))
        ? rj<Included>(combosPath)
        : { included: [] };
      const expected = rj<DeckTierB>(tblPath);
      const names = [...(deck.decklist ?? []).map((c) => c.name), deck.commander ?? ''];
      const curatedCardSets = (combos.included ?? []).map((c) =>
        (c.cards ?? []).map((x) => (typeof x === 'string' ? x : x.name ?? '')),
      );
      const res = verifyDeck(names, index, {
        curatedCardSets,
        commanderNames: deck.commander ? [deck.commander] : [],
      });

      for (const bucket of ['verifiedCorroborated', 'verifiedNovel', 'engines', 'capped'] as const) {
        const got =
          bucket === 'verifiedCorroborated'
            ? res.corroborated
            : bucket === 'verifiedNovel'
              ? res.novel
              : bucket === 'engines'
                ? res.engines
                : res.capped;
        const exp = expected[bucket];
        const gotKeys = byKey(got);
        const expKeys = byKey(exp);
        // Same finding set (keyed by cards) …
        expect([...gotKeys.keys()].sort()).toEqual([...expKeys.keys()].sort());
        // … and every finding's closure fields match byte-for-byte.
        for (const [key, ef] of expKeys) {
          expect(closureFields(gotKeys.get(key)!)).toEqual(closureFields(ef));
        }
      }
      // … and the counts, abstentions and candidates considered included.
      expect(res.counts).toEqual(expected.counts);
    });
  }
});
