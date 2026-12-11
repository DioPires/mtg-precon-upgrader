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
import { MemberModel, parseMana, verifyDeck } from './comboVerify';
import { nameKeys } from './synergyMatch';
import type { TierBIndex } from '../data/tierBIndex';
import type { MatcherIndex } from '../data/spellbook';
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

  it('fits an outlet that needs an untapped creature only to a partner that returns it untapped', () => {
    // No shipped free outlet that asks for an untapped creature is a loop outlet (the
    // one such card, Betrothed of Fire, is an Aura), so the clause runs on Goblin
    // Bombardment ("Sacrifice a creature: This enchantment deals 1 damage to any
    // target.") edited to need an untapped creature. Angel of Indemnity returns
    // "target permanent card with mana value 4 or less"; Ferocity of the Hunt returns
    // the creature "to the battlefield tapped", Minion's Return "to the battlefield
    // under your control".
    const idx = withRecord('Goblin Bombardment', (r) => {
      for (const c of r.co?.ac ?? []) if (c.q) c.q.needs_untapped = true;
    });
    const closes = (partner: string) => {
      const r = verifyDeck(['Angel of Indemnity', partner, 'Goblin Bombardment'], idx, {});
      return [...r.corroborated, ...r.novel, ...r.engines].some((f) => f.closes);
    };
    expect([closes('Ferocity of the Hunt'), closes("Minion's Return")]).toEqual([false, true]);
  });

  it('refuses an outlet whose record has no type line (Betrothed of Fire without tl)', () => {
    // The Aura rule reads the type line; with none, nothing shows the card is not an
    // Aura, and an unknown never closes. Control: Viscera Seer closes.
    const idx = withRecord('Betrothed of Fire', (r) => {
      delete r.tl;
    });
    expect([closesWith(idx, 'Betrothed of Fire'), closesWith(idx, 'Viscera Seer')]).toEqual([false, true]);
  });

  it('never takes the core\'s partner as its outlet', () => {
    // No shipped partner is a loop outlet, so Fiend Hunter (oracle id before Viscera
    // Seer's) is given Viscera Seer's "Sacrifice a creature: Scry 1."
    const seer = index.cards[oidOf('Viscera Seer')];
    const idx = withRecord('Fiend Hunter', (r) => {
      r.pr = [...r.pr, ...seer.pr];
      r.co = { ...r.co, ac: [...(r.co?.ac ?? []), ...(seer.co?.ac ?? [])] };
    });
    const r = verifyDeck(['Sun Titan', 'Fiend Hunter', 'Viscera Seer'], idx, {});
    const steps = [...r.corroborated, ...r.novel, ...r.engines]
      .filter((f) => f.closes)
      .flatMap((f) => f.trace.filter((line) => line.includes(': sacrifice')));
    expect(steps).toEqual([expect.stringMatching(/^Viscera Seer: sacrifice/)]);
  });

  it('takes the first outlet that fits the core, not the first listed', () => {
    // A synthetic outlet that asks for an untapped creature, sorted before every
    // shipped card; Ferocity of the Hunt returns the creature "to the battlefield
    // tapped", so only Goblin Bombardment ("Sacrifice a creature: This enchantment
    // deals 1 damage to any target.") fits the Angel of Indemnity core.
    const bomb = index.cards[oidOf('Goblin Bombardment')];
    const altarOid = '00000000-0000-0000-0000-000000000000';
    const altar: TierBIndex['cards'][string] = {
      ...structuredClone(bomb),
      n: 'Untapped Altar',
      tl: 'Artifact',
      co: {
        ac: (bomb.co?.ac ?? []).map((c) => ({
          ...c,
          c: 'Sacrifice an untapped creature',
          q: c.q ? { ...c.q, needs_untapped: true } : c.q,
        })),
      },
    };
    const names = { ...index.names };
    for (const k of nameKeys('Untapped Altar')) names[k] = altarOid;
    const idx: TierBIndex = { ...index, cards: { ...index.cards, [altarOid]: altar }, names };
    const r = verifyDeck(['Angel of Indemnity', 'Ferocity of the Hunt', 'Untapped Altar', 'Goblin Bombardment'], idx, {});
    const loops = [...r.corroborated, ...r.novel, ...r.engines].filter(
      (f) => f.closes && f.template === 'graveyard_return',
    );
    expect(loops.map((f) => [...f.cards].sort())).toEqual([
      ['Angel of Indemnity', 'Ferocity of the Hunt', 'Goblin Bombardment'],
    ]);
  });

  it('takes the first outlet in a curated group that fits the core (the template pick)', () => {
    // The curated group Angel of Indemnity + Ferocity of the Hunt + Untapped Altar +
    // Goblin Bombardment goes through the template's pick, not the enumerator's.
    // Untapped Altar ("Sacrifice an untapped creature", sorted first) does not fit:
    // Ferocity of the Hunt returns the creature "to the battlefield tapped". Second
    // Altar, a copy of Goblin Bombardment sorted before it and outside the group,
    // gives the enumerator its own smaller loop, so the curated one is not a
    // superset of a closing loop and is shown.
    const bomb = index.cards[oidOf('Goblin Bombardment')];
    const synthetic = (name: string, untapped: boolean): TierBIndex['cards'][string] => ({
      ...structuredClone(bomb),
      n: name,
      tl: 'Artifact',
      co: {
        ac: (bomb.co?.ac ?? []).map((c) => ({
          ...c,
          c: untapped ? 'Sacrifice an untapped creature' : c.c,
          q: c.q ? { ...c.q, needs_untapped: untapped } : c.q,
        })),
      },
    });
    const altarOid = '00000000-0000-0000-0000-000000000000';
    const secondOid = '00000000-0000-0000-0000-000000000001';
    const names = { ...index.names };
    for (const k of nameKeys('Untapped Altar')) names[k] = altarOid;
    for (const k of nameKeys('Second Altar')) names[k] = secondOid;
    const idx: TierBIndex = {
      ...index,
      cards: { ...index.cards, [altarOid]: synthetic('Untapped Altar', true), [secondOid]: synthetic('Second Altar', false) },
      names,
    };
    const group = ['Angel of Indemnity', 'Ferocity of the Hunt', 'Untapped Altar', 'Goblin Bombardment'];
    const r = verifyDeck([...group, 'Second Altar'], idx, { curatedCardSets: [group] });
    expect(r.corroborated.map((f) => [[...f.cards].sort(), f.trace.filter((l) => l.includes(': sacrifice'))])).toEqual([
      [[...group].sort(), [expect.stringMatching(/^Goblin Bombardment: sacrifice/)]],
    ]);
  });

  it('reads a reanimator item outside provides (Sun Titan with etb_reanimate in wants)', () => {
    // No shipped card has its graveyard-return item outside provides; the index
    // builder ships tl and mv for such a card (test_combo_verifier.py).
    const idx = withRecord('Sun Titan', (r) => {
      const item = r.pr.find((x) => x.f === 'etb_reanimate');
      if (item === undefined) throw new Error('Sun Titan has no etb_reanimate item');
      r.pr = r.pr.filter((x) => x !== item);
      r.wa = [...r.wa, item];
    });
    expect(closesWith(idx, 'Viscera Seer')).toBe(true);
  });

  it('never takes the core\'s reanimator or partner as its outlet', () => {
    // No shipped card is both a reanimator and a loop outlet, so Sun Titan is given
    // Viscera Seer's "Sacrifice a creature: Scry 1." Its own outlet is not the core's
    // outlet, as in the enumerator; Viscera Seer's is. Fiend Hunter: "When this
    // creature enters, you may exile another target creature."
    const seer = index.cards[oidOf('Viscera Seer')];
    const idx = withRecord('Sun Titan', (r) => {
      r.pr = [...r.pr, ...seer.pr];
      r.co = { ...r.co, ac: seer.co?.ac };
    });
    const grSteps = (names: string[]) => {
      const r = verifyDeck(names, idx, {});
      return [...r.corroborated, ...r.novel, ...r.engines]
        .filter((f) => f.closes)
        .flatMap((f) => f.trace.filter((line) => line.includes(': sacrifice')));
    };
    expect(grSteps(['Sun Titan', 'Fiend Hunter'])).toEqual([]);
    expect(grSteps(['Sun Titan', 'Fiend Hunter', 'Viscera Seer'])).toEqual([
      expect.stringMatching(/^Viscera Seer: sacrifice/),
    ]);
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

describe('activated costs: a cost two abilities share is read once (a case no paste e2e reaches)', () => {
  // KB det-1.1.0 keeps one activated record per ability, so the index repeats a cost
  // two abilities share; the readers that price costs read each distinct cost once,
  // as combo_verifier_lib.MemberModel.activated does. No loop a paste can show prices
  // such a card. Masticore: "{2}: Masticore deals 1 damage to target creature." and
  // "{2}: Regenerate Masticore."
  it('lists Masticore\'s {2} once', () => {
    const hit = Object.entries(index.cards).find(([, r]) => r.n === 'Masticore');
    expect(hit).toBeDefined();
    const [oid, rec] = hit ?? ['', { n: '', pr: [], wa: [], am: [] }];
    expect((rec.co?.ac ?? []).map((c) => c.c)).toEqual(['{2}', '{2}']);
    expect(new MemberModel(oid, rec, true).activated).toEqual(['{2}']);
  });
});

interface ParityFixture {
  reanimators: string[];
  partners: string[];
  outlets: string[];
  digits: string;
  sameCard: string;
  signatures: { counts: TierBCounts; findings: Record<string, unknown>[] }[];
  pairs: [string, string][];
  results: string[];
}

describe('graveyard-return parity with Python for every reanimator, partner and outlet (a case no e2e reaches)', () => {
  // Plan mtg-combo-lab-verifier-step-2, step 3. The fixture (built by
  // scripts/build_tier_b_parity_fixture.py, checked against a fresh Python run by
  // tests/test_combo_verifier.py) holds what the Python verifier finds for every
  // three-card paste [reanimator, partner, outlet] of the KB's graveyard-return
  // population (every reanimator x partner pair, every outlet; sizes in the fixture).
  // The e2e drives a handful of these pastes;
  // the fleet parity above holds no graveyard-return loop.
  const fx = rj<ParityFixture>('web/src/lib/__fixtures__/tier-b-parity.json');
  const BUCKETS = ['verifiedCorroborated', 'verifiedNovel', 'engines', 'capped'] as const;
  const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  /** The result with the three names replaced by R, P and S (longest name first),
   * as the fixture builder writes it. */
  const signature = (names: Record<'R' | 'P' | 'S', string>) => {
    const order = (Object.entries(names) as [string, string][]).sort((a, b) => b[1].length - a[1].length);
    const re = new RegExp(order.map(([, n]) => escape(n)).join('|'), 'g');
    const roleOf = new Map(order.map(([r, n]) => [n, r]));
    const code = (v: unknown): unknown => {
      if (typeof v === 'string') return v.replace(re, (m) => roleOf.get(m) ?? m);
      if (Array.isArray(v)) return v.map(code);
      if (v !== null && typeof v === 'object') {
        return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, code(x)]));
      }
      return v;
    };
    const res = verifyDeck([names.R, names.P, names.S], index, {});
    const byBucket = {
      verifiedCorroborated: res.corroborated,
      verifiedNovel: res.novel,
      engines: res.engines,
      capped: res.capped,
    };
    const findings = BUCKETS.flatMap((bucket) =>
      byBucket[bucket].map((f) => {
        const provenance = Object.fromEntries(Object.entries(f.provenance).filter(([k]) => k !== 'members'));
        const cards = (code(f.cards) as string[]).slice().sort();
        return { ...(code({ ...f, provenance }) as Record<string, unknown>), bucket, cards };
      }),
    );
    findings.sort((a, b) => (a.bucket < b.bucket ? -1 : a.bucket > b.bucket ? 1 : cmpList(a.cards, b.cards)));
    return { counts: res.counts, findings };
  };
  const cmpList = (a: string[], b: string[]) => {
    for (let i = 0; i < Math.min(a.length, b.length); i += 1) if (a[i] !== b[i]) return a[i] < b[i] ? -1 : 1;
    return a.length - b.length;
  };

  it('covers the population: every pair once, with one result per outlet', () => {
    expect(fx.pairs.length).toBe(fx.results.length);
    expect(fx.results.every((r) => r.length === 2 * fx.outlets.length)).toBe(true);
    expect(new Set(fx.outlets).size).toBe(fx.outlets.length);
    // Every pair of distinct cards once: the builder skips a card paired with itself.
    const pairKeys = fx.pairs.map(([R, P]) => `${R} + ${P}`);
    const want = fx.reanimators.flatMap((R) => fx.partners.filter((P) => P !== R).map((P) => `${R} + ${P}`));
    expect(pairKeys.slice().sort()).toEqual(want.slice().sort());
  });

  it('gives the Python result for every paste', () => {
    const mismatches: string[] = [];
    fx.pairs.forEach(([R, P], i) => {
      fx.outlets.forEach((S, j) => {
        const cell = fx.results[i].slice(2 * j, 2 * j + 2);
        if (cell === fx.sameCard) return;
        const want = fx.signatures[fx.digits.indexOf(cell[0]) * fx.digits.length + fx.digits.indexOf(cell[1])];
        const got = signature({ R, P, S });
        if (JSON.stringify(sortKeys(got)) !== JSON.stringify(sortKeys(want))) mismatches.push(`${R} + ${P} + ${S}`);
      });
    });
    expect(mismatches.slice(0, 20)).toEqual([]);
    expect(mismatches.length).toBe(0);
  });
});

describe('every Spellbook variant the Python verifier closes closes in the browser copy, and no other (a case no e2e reaches)', () => {
  // tests/fixtures/combo_closing_variants.json: the variants of up to three cards
  // (qe1_regression.curated_combos: no template requirement, two or three cards, every
  // card in the matcher index) the verifier closed at 79e15c3a, before any loop
  // qualifier, with the closing template. tests/test_combo_verifier.py checks the
  // Python verifier against it; this checks the browser copy, each variant pasted
  // alone with itself as the curated set. The e2e pastes a handful of combos.
  const want = rj<{ variants: Record<string, string> }>('tests/fixtures/combo_closing_variants.json').variants;
  const matcher = rj<MatcherIndex>('data/spellbook/matcher-index.json');

  it('closes the same variants with the same template', () => {
    const got: Record<string, string> = {};
    for (const v of matcher.variants) {
      if (v.r.length > 0 || v.u.length < 2 || v.u.length > 3) continue;
      const names = v.u.map((cid) => matcher.cards[String(cid)]?.n);
      if (names.some((n) => n === undefined)) continue;
      const cards = names.filter((n): n is string => n !== undefined);
      const key = [...cards].sort().join('|');
      const r = verifyDeck(cards, index, { curatedCardSets: [cards] });
      const hit = [...r.corroborated, ...r.novel, ...r.engines].find(
        (f) => f.closes && [...f.cards].sort().join('|') === key,
      );
      if (hit) got[v.id] = hit.template;
    }
    const lost = Object.keys(want).filter((id) => !(id in got));
    const gained = Object.keys(got).filter((id) => !(id in want));
    expect({ lost, gained }).toEqual({ lost: [], gained: [] });
    expect(sortKeys(got)).toEqual(sortKeys(want));
  });
});

/** A copy of a JSON value with every object's keys in sorted order. */
function sortKeys(v: unknown): unknown {
  if (Array.isArray(v)) return v.map(sortKeys);
  if (v !== null && typeof v === 'object') {
    return Object.fromEntries(Object.entries(v).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0)).map(([k, x]) => [k, sortKeys(x)]));
  }
  return v;
}
