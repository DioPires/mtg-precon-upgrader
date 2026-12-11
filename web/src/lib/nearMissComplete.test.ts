// DEC-516 (DEC-476 Phase 4) — computed near-miss completion engine tests.
//
// Runs the real full-coverage KB feature index + synergy config + committed price
// index (the deployed artifacts), so the assertions guard the engine end to end:
// linear pool scan (NM-4) and the NM-5 filters.
// The Tier-B deficit cover was removed in Combo Lab step 1 (2026-12-10): the
// compiler refuses an `engines` option, and the e2e test "step 1: a mana leak gets
// no deficit-cover completion row" (tests/combo-lab.spec.ts) checks the page.

import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, it, expect } from 'vitest';
import {
  analyzeCompletions,
  deriveColorIdentity,
  parseOwnedCollection,
} from './nearMissComplete';
import type { FeatureIndex, SynergyConfig } from '../data/synergy';
import type { PriceIndex } from '../data/prices';

const here = dirname(fileURLToPath(import.meta.url));
const repoRoot = resolve(here, '..', '..', '..');
const rj = <T>(rel: string): T => JSON.parse(readFileSync(resolve(repoRoot, rel), 'utf-8')) as T;

const featureIndex = rj<FeatureIndex>('data/combo-kb/feature-index.json');
const config = rj<SynergyConfig>('data/combo-kb/synergy-config.json');
const prices = rj<PriceIndex>('data/spellbook/price-index.json');

const ARISTOCRATS = [
  'Blood Artist',
  'Zulaport Cutthroat',
  'Viscera Seer',
  "Ashnod's Altar",
  'Meren of Clan Nel Toth',
  'Grave Pact',
  'Dictate of Erebos',
  'Pitiless Plunderer',
  'Reassembling Skeleton',
  'Gravecrawler',
  'Carrion Feeder',
];

const baseFilters = (deckColorIdentity: string) => ({
  deckColorIdentity,
  currency: 'eur' as const,
  maxPrice: null,
  ownedOnly: false,
});

describe('deriveColorIdentity', () => {
  it('unions card identities into a WUBRG-ordered string', () => {
    expect(deriveColorIdentity(ARISTOCRATS, featureIndex)).toBe('BG');
  });
  it('returns C for an all-colorless list', () => {
    expect(deriveColorIdentity(['Sol Ring', 'Basalt Monolith'], featureIndex)).toBe('C');
  });
});

describe('analyzeCompletions — Tier C half-edge cover', () => {
  const report = analyzeCompletions(ARISTOCRATS, featureIndex, config, {
    filters: baseFilters('BG'),
    prices,
  });

  it('scans the full pool within the interactive budget (NF-4)', () => {
    expect(report.poolSize).toBeGreaterThan(30000);
    expect(report.elapsedMs).toBeLessThan(1000);
  });

  it('surfaces ranked Tier-C completions with explanatory couplings (DC-3/NM-7)', () => {
    expect(report.tierC.length).toBeGreaterThan(0);
    for (const c of report.tierC) {
      expect(c.couplings.length).toBeGreaterThan(0);
      for (const e of c.couplings) expect(e.label).toContain('↔');
    }
  });

  it('never recommends a card already in the deck', () => {
    const inDeck = new Set(ARISTOCRATS.map((n) => n.toLowerCase()));
    for (const c of report.tierC) expect(inDeck.has(c.card.name.toLowerCase())).toBe(false);
  });

  it('only recommends cards within the deck color identity (NM-5 color)', () => {
    for (const c of report.tierC) {
      for (const ch of c.card.ci) if ('WUBRG'.includes(ch)) expect('BG').toContain(ch);
    }
    expect(report.counts.droppedByColor).toBeGreaterThan(0);
  });

  it('respects the price cap and reports the drop count (NM-5 price)', () => {
    const capped = analyzeCompletions(ARISTOCRATS, featureIndex, config, {
      filters: { ...baseFilters('BG'), maxPrice: 2 },
      prices,
    });
    for (const c of capped.tierC) {
      if (c.card.price != null) expect(c.card.price).toBeLessThanOrEqual(2);
    }
    expect(capped.counts.droppedByPrice).toBeGreaterThan(0);
  });
});

describe('parseOwnedCollection (OQ-1)', () => {
  it('parses plain and quantity-prefixed lines', () => {
    expect(parseOwnedCollection('1 Sol Ring\n3x Blood Artist\nGrave Pact')).toEqual([
      'Sol Ring',
      'Blood Artist',
      'Grave Pact',
    ]);
  });

  it('parses CSV export rows (Owned.csv shape)', () => {
    // The header row yields no name.
    expect(
      parseOwnedCollection('Count,Name,Edition\n1,"Ashnod\'s Altar",FEM\n2,Sol Ring,C21'),
    ).toEqual(["Ashnod's Altar", 'Sol Ring']);
  });

  it('returns null for empty input', () => {
    expect(parseOwnedCollection('\n\n# comment\n')).toBeNull();
  });

  it('drives the ownedOnly filter', () => {
    const ownedNames = parseOwnedCollection('Blood Artist\nGrave Pact\nMidnight Reaper')!;
    const r = analyzeCompletions(ARISTOCRATS, featureIndex, config, {
      filters: { ...baseFilters('BG'), ownedOnly: true, ownedNames },
      prices,
    });
    // Everything surfaced must be owned; drops counted.
    for (const c of r.tierC) expect(c.card.owned).toBe(true);
  });
});
