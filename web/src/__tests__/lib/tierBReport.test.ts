// DEC-501 (DEC-476 Phase 3) — Tier-B report/export unit tests.
//
// Pins the epistemic-integrity behaviour on the shipping surface: tier labels and
// the model-conditional qualifier must survive the plain-text export (EI-2 / EI-4:
// tier inflation in any export is release-blocking), a loop Spellbook lists exports
// as Tier A, verified (DB-7), a closing loop it does not list as a computed loop that
// is not verified (Combo Lab step 1, owner decision 1 of 2026-12-10, flag wording
// "Computed loop — not verified"), and the (k, bound) classification renders correctly.

import { describe, it, expect } from 'vitest';
import { buildPlainTextExport, loopClassLabel, type ComboReport } from '../../lib/spellbookReport';
import type { TierBFinding } from '../../data/tierB';

function finding(over: Partial<TierBFinding>): TierBFinding {
  return {
    cards: ['Basalt Monolith', 'Forsaken Monument'],
    closes: true,
    template: 'untap_mana',
    loopClass: 'infinite',
    k: 0,
    resultTypes: ['infinite_mana:colorless'],
    finiteZoneBound: null,
    trace: ['tap → add 3', 'net +1 mana'],
    deficit: [],
    prerequisites: { minInitialMana: 0, ordering: [], guards: ['summoning_sick'], note: 'n' },
    provenance: {
      members: [], ontologyVersion: '1.0.1', extractorVersion: 'det-1.0.1',
      corpusVersion: 'x', gate: 'deterministic|human-reviewed only',
    },
    tierCapped: null,
    corroboration: false,
    ...over,
  };
}

const baseReport = (over: Partial<ComboReport>): ComboReport => ({
  mode: 'fleet',
  deckLabel: 'Test Deck',
  commander: ['Test Commander'],
  corpusVersion: '2026-08-15',
  included: [],
  nearMisses: [],
  nearMissesTotal: 0,
  cardsAnalyzed: 99,
  cardsTotal: 99,
  unresolved: [],
  ...over,
});

describe('loopClassLabel', () => {
  it('labels an infinite loop k=0', () => {
    expect(loopClassLabel(finding({ loopClass: 'infinite', k: 0 }))).toContain('infinite loop (k=0)');
  });
  it('labels a per-turn value engine k>0', () => {
    expect(loopClassLabel(finding({ loopClass: 'engine', k: 1 }))).toContain('value engine (k=1)');
  });
  it('reports the finite-zone bound as an attribute, not a third class', () => {
    const l = loopClassLabel(
      finding({ loopClass: 'infinite', k: 0, finiteZoneBound: { zone: 'library', bound: 49 } }),
    );
    expect(l).toContain('infinite loop (k=0)');
    expect(l).toContain('bounded by library');
  });
});

describe('buildPlainTextExport — Tier-B (EI-2 / EI-4)', () => {
  // The novel bucket is always empty since step 1 (the gate is closed), so no page
  // the e2e tests can drive shows a finding filed there: this case is reachable only
  // here. (The engines bucket is covered by the paste e2e of web/tests/combo-lab.spec.ts.)
  it.each([
    ['novel (unreachable from e2e)', { engines: [], novel: [finding({ corroboration: false })] }],
  ])('exports a closing loop Spellbook does not list, filed under %s, as computed and not verified', (_bucket, filed) => {
    const txt = buildPlainTextExport(
      baseReport({
        tierB: {
          counts: {
            verifiedCorroborated: 0, verifiedNovel: filed.novel.length, engines: filed.engines.length,
            capped: 0, candidatesConsidered: 1, curatedPresent: 0, kbGapAbstentions: 0,
          },
          corroborated: [],
          ...filed,
          capped: [],
          crowdPriorApplied: true,
        },
      }),
    );
    expect(txt).toContain('— TIER B · LOOPS (0 verified · 1 computed) —');
    expect(txt).toContain('[Tier B · Computed loop — not verified] Basalt Monolith + Forsaken Monument');
    expect(txt).not.toMatch(/verified under (the model|laço)/i);
    expect(txt).not.toContain('[Tier A');
    // EI-3: never an exhaustiveness claim.
    expect(txt).not.toMatch(/contains no combos/i);
  });

  it('exports a corroborated loop as Tier A (DB-7), never inflated to a novel claim', () => {
    const txt = buildPlainTextExport(
      baseReport({
        tierB: {
          counts: {
            verifiedCorroborated: 1, verifiedNovel: 0, engines: 0, capped: 0,
            candidatesConsidered: 1, curatedPresent: 1, kbGapAbstentions: 0,
          },
          corroborated: [finding({ corroboration: true })],
          novel: [],
          engines: [],
          capped: [],
          crowdPriorApplied: true,
        },
      }),
    );
    expect(txt).toContain('— TIER B · LOOPS (1 verified · 0 computed) —');
    expect(txt).toContain(
      '[Tier A · verified, listed by Commander Spellbook] Basalt Monolith + Forsaken Monument',
    );
    expect(txt).not.toContain('[Tier B · Computed loop — not verified] Basalt Monolith');
  });

  it('discloses provenance-gate caps without labelling them verified (plan 6b)', () => {
    const txt = buildPlainTextExport(
      baseReport({
        tierB: {
          counts: {
            verifiedCorroborated: 0, verifiedNovel: 0, engines: 0, capped: 2,
            candidatesConsidered: 2, curatedPresent: 0, kbGapAbstentions: 0,
          },
          corroborated: [], novel: [], engines: [],
          capped: [finding({ closes: false, tierCapped: 'gate' }), finding({ closes: false })],
          crowdPriorApplied: true,
        },
      }),
    );
    expect(txt).toContain('held at Tier C');
  });
});
