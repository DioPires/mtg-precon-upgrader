// Combo Lab report helpers — pure, testable logic shared by the route UI and
// the export paths. DEC-487 (DEC-476 Phase 0).
//
// Epistemic-tier vocabulary (PRD 6.7 / EI-1..EI-5): Tier A — Curated (Commander
// Spellbook, human-verified); Tier B — computed by Laço's model, never verified;
// Tier C — speculative. A loop is called verified only when its findingClass
// (data/tierB.ts) is `verified`, i.e. Commander Spellbook lists it (step 1).

import { cardNoun } from './cardNoun';
import { BRACKET_TAG_LABELS, type SpellbookCombo } from '../data/spellbook';
import type { SynergyCandidate, SynergyCounts } from '../data/synergy';
import {
  classifyFindings,
  type TierBFinding,
  type TierBFindingClass,
  type TierBCounts,
} from '../data/tierB';
import type { CompletionReport } from './nearMissComplete';
import type { Currency } from '../data/prices';

/**
 * DEC-491 — Tier-C heuristic synergy layer attached to a combo report. Never
 * verified-combo language (EI-4); coarse bands only (RK-5). Fleet mode ships
 * triples/cycles in the precompute; paste mode fills them on a deep scan.
 */
export interface SynergyReport {
  crowdPriorApplied: boolean;
  deepFocused: boolean;
  counts: SynergyCounts;
  /** KB-gap names skipped for synergy analysis (DC-6) — distinct from IN-6. */
  uncovered: string[];
  pairs: SynergyCandidate[];
  triples: SynergyCandidate[];
  cycles: SynergyCandidate[];
  /** True once triples/cycles are loaded (fleet: from the start; paste: after a deep scan). */
  deepAvailable: boolean;
}

/**
 * DEC-501 — Tier-B loop layer attached to a combo report. Computed by Laço's
 * model (EI-2), never a comprehensive-rules proof; a loop is verified only when
 * Commander Spellbook lists it, and those stay Tier A (DB-7). Fleet mode ships the precompute; paste
 * mode fills it after an on-demand verify. Absent when no Tier-B data is available.
 */
export interface TierBReport {
  counts: TierBCounts;
  /** Curated loops the verifier also closes — corroboration, presented at Tier A. */
  corroborated: TierBFinding[];
  /** Always empty since step 1 (the novel gate is closed); kept in the shape. */
  novel: TierBFinding[];
  /** Computed loops (close, not listed) and near-misses with a concrete deficit. */
  engines: TierBFinding[];
  /** Would-be Tier-B loops demoted to Tier C by the provenance gate (plan 6b). */
  capped: TierBFinding[];
  /** True in fleet mode (crowd prior folded into ranking order only). */
  crowdPriorApplied: boolean;
}

export interface ComboReport {
  mode: 'fleet' | 'paste';
  deckLabel: string;
  commander: string[];
  corpusVersion: string;
  included: SpellbookCombo[];
  nearMisses: SpellbookCombo[];
  nearMissesTotal: number;
  /** RT-5 partial-analysis accounting. For paste mode only; fleet = full deck. */
  cardsAnalyzed: number;
  cardsTotal: number;
  /** IN-6 unresolvable lines (paste mode). */
  unresolved: string[];
  /** DEC-491 Tier-C synergy layer. Absent when no synergy data is available. */
  synergy?: SynergyReport;
  /** DEC-501 Tier-B loop layer. Absent when no Tier-B data is available. */
  tierB?: TierBReport;
}

/** A combo's element count: cycle-piece cards + required templates (BR-1). */
export function pieceCount(c: SpellbookCombo): number {
  return c.cards.length + c.templates.length;
}

const WIN_MARKERS = [/wins? the game/i, /loses? the game/i, /win the game/i];

/** Does this combo end the game outright (vs. generate value)? RT-1. */
export function isWinCombo(c: SpellbookCombo): boolean {
  return c.produces.some((p) => WIN_MARKERS.some((re) => re.test(p)));
}

/** Two-card infinite combos carry outsized bracket weight (BR-1) — flag them. */
export function isTwoCardInfinite(c: SpellbookCombo): boolean {
  return pieceCount(c) === 2 && c.produces.some((p) => /infinite/i.test(p));
}

export function bracketLabel(tag: string): string {
  return BRACKET_TAG_LABELS[tag] ?? tag ?? '—';
}

/** Human label for a Tier-B loop's (k, bound) classification. Infinite (k=0) vs
 * per-turn value engine (k>0); the finite-zone bound is an attribute on either
 * class (never a third class — the plan's (k, bound) clarification). */
export function loopClassLabel(f: TierBFinding): string {
  const base =
    f.loopClass === 'infinite' ? 'infinite loop (k=0)'
    : f.loopClass === 'engine' ? `per-turn value engine (k=${f.k ?? '?'})`
    : 'candidate loop';
  if (f.finiteZoneBound) {
    return `${base}, bounded by ${f.finiteZoneBound.zone}${f.finiteZoneBound.bound ? ` (~${f.finiteZoneBound.bound}×)` : ''}`;
  }
  return base;
}

/** The export label of each finding class: verified loops are Tier A (Spellbook
 * lists them), computed loops are not verified. Near-misses are not exported. */
const LOOP_EXPORT_LABEL: Record<Exclude<TierBFindingClass, 'nearMiss'>, string> = {
  verified: 'Tier A · verified, listed by Commander Spellbook',
  computed: 'Tier B · Computed loop — not verified',
};

/** The closing loops of a Tier B report, verified first, with their classes. */
function closingLoops(tb: TierBReport): { f: TierBFinding; cls: 'verified' | 'computed' }[] {
  const all = classifyFindings(tb);
  const pick = (cls: 'verified' | 'computed') =>
    all.filter((x) => x.cls === cls).map((x) => ({ f: x.f, cls }));
  return [...pick('verified'), ...pick('computed')];
}

export interface BracketDisclosure {
  totalCombos: number;
  twoCardInfinites: number;
  winCombos: number;
  byBracketTag: { tag: string; label: string; count: number }[];
  resultTypes: { label: string; count: number }[];
}

/** BR-1 disclosure summary of the deck's combo profile (Tier-A included only). */
export function buildBracketDisclosure(included: SpellbookCombo[]): BracketDisclosure {
  const tagCounts = new Map<string, number>();
  const resultCounts = new Map<string, number>();
  for (const c of included) {
    tagCounts.set(c.bracketTag, (tagCounts.get(c.bracketTag) ?? 0) + 1);
    for (const p of c.produces) resultCounts.set(p, (resultCounts.get(p) ?? 0) + 1);
  }
  return {
    totalCombos: included.length,
    twoCardInfinites: included.filter(isTwoCardInfinite).length,
    winCombos: included.filter(isWinCombo).length,
    byBracketTag: [...tagCounts.entries()]
      .map(([tag, count]) => ({ tag, label: bracketLabel(tag), count }))
      .sort((a, b) => b.count - a.count),
    resultTypes: [...resultCounts.entries()]
      .map(([label, count]) => ({ label, count }))
      .sort((a, b) => b.count - a.count),
  };
}

function comboCardLine(c: SpellbookCombo): string {
  const cards = c.cards.map((x) => (x.mustBeCommander ? `${x.name} (commander)` : x.name));
  const tmpl = c.templates.map((t) => `[${t.name}]`);
  return [...cards, ...tmpl].join(' + ');
}

/**
 * RT-4 / BR-4 minimal export. Plain text preserving tier labels + attribution +
 * corpus version + the goldfish/coverage caveats. Tier labels must survive every
 * export path (EI-4), so they are written inline, not just in a header.
 */
export function buildPlainTextExport(report: ComboReport, completions?: CompletionReport | null): string {
  const lines: string[] = [];
  lines.push('COMBO LAB — combo report');
  lines.push(`Deck: ${report.deckLabel}`);
  if (report.commander.length) lines.push(`Commander: ${report.commander.join(' + ')}`);
  if (report.mode === 'paste' && report.cardsAnalyzed < report.cardsTotal) {
    lines.push(`Analyzed ${report.cardsAnalyzed} of ${report.cardsTotal} ${cardNoun(report.cardsTotal)}.`);
  }
  lines.push('');
  lines.push('Each finding carries its tier. TIER A — CURATED: listed by Commander');
  lines.push('Spellbook (human-verified). TIER B — COMPUTED: found by Laço\'s game model');
  lines.push('only; not verified and not a rules proof. TIER C — SPECULATIVE: synergy');
  lines.push('signals, not combos. Analysis assumes a goldfish (no interaction). This is');
  lines.push('not an exhaustiveness claim — Tier A lists only combos in the curated corpus.');
  lines.push(`Corpus version: ${report.corpusVersion}`);
  lines.push('');

  const disc = buildBracketDisclosure(report.included);
  lines.push('— BRACKET / RULE-0 DISCLOSURE —');
  lines.push(
    `${disc.totalCombos} curated combo(s) present · ${disc.twoCardInfinites} two-card infinite(s) · ${disc.winCombos} win-the-game`,
  );
  if (disc.byBracketTag.length) {
    lines.push(
      `Spellbook bracket tags: ${disc.byBracketTag.map((b) => `${b.label} ×${b.count}`).join(', ')}`,
    );
  }
  lines.push('');

  lines.push(`— TIER A · COMBOS PRESENT (${report.included.length}) —`);
  if (!report.included.length) {
    lines.push('No curated combos found (at any tier), within corpus coverage.');
  }
  for (const c of report.included) {
    const flags = [
      isTwoCardInfinite(c) ? '2-card infinite' : '',
      isWinCombo(c) ? 'WIN' : '',
    ].filter(Boolean);
    lines.push(`• [Tier A] ${comboCardLine(c)}${flags.length ? ` (${flags.join(', ')})` : ''}`);
    if (c.produces.length) lines.push(`    Result: ${c.produces.join('; ')}`);
    lines.push(`    Bracket tag (Commander Spellbook): ${bracketLabel(c.bracketTag)}`);
    lines.push(`    ${c.permalink}`);
  }
  lines.push('');

  // Tier-B loops (RT-2 order: after Tier-A combos). Each closing loop carries the
  // label of its class (data/tierB.ts findingClass); tier labels must survive the
  // export (EI-4). Near-misses (loops that do not close) are shown on the page only.
  // With no Tier B data (the verifier index or the deck's file not loaded) the
  // section says so.
  if (report.tierB) {
    const tb = report.tierB;
    const loops = closingLoops(tb);
    const nVerified = loops.filter((x) => x.cls === 'verified').length;
    lines.push(
      `— TIER B · LOOPS (${nVerified} verified · ${loops.length - nVerified} computed) —`,
    );
    lines.push('  A loop is verified only when Commander Spellbook lists it. A computed loop');
    lines.push('  closes under Laço\'s game model only: not verified, not a rules proof.');
    lines.push('  Goldfish assumed.');
    if (!loops.length) {
      lines.push('  No closing loops found (this is not an exhaustiveness claim).');
    }
    for (const { f, cls } of loops) {
      lines.push(`• [${LOOP_EXPORT_LABEL[cls]}] ${f.cards.join(' + ')}`);
      lines.push(`    ${loopClassLabel(f)} · result: ${f.resultTypes.join(', ') || '—'}`);
      if (cls === 'computed' && f.prerequisites?.minInitialMana)
        lines.push(`    Prerequisite: ${f.prerequisites.minInitialMana} starting mana`);
    }
    if (tb.capped.length) {
      lines.push(
        `  ${tb.capped.length} loop(s) held at Tier C — a loop-relevant KB entry is not yet human-reviewed (provenance gate).`,
      );
    }
    lines.push('');
  } else {
    lines.push('— TIER B · LOOPS —');
    lines.push('  Unavailable — the Tier B verifier data could not be loaded.');
    lines.push('');
  }

  lines.push(
    `— TIER A · NEAR-MISSES / ONE-TO-TWO CARDS AWAY (${report.nearMisses.length}${report.nearMissesTotal > report.nearMisses.length ? ` of ${report.nearMissesTotal}` : ''}) —`,
  );
  for (const c of report.nearMisses) {
    const need = [
      ...(c.missing?.cards ?? []),
      ...(c.missing?.templates ?? []).map((t) => `a ${t.name}`),
    ];
    lines.push(`• [Tier A near-miss] ${comboCardLine(c)}`);
    lines.push(`    Needs: ${need.join(', ')}`);
    if (c.produces.length) lines.push(`    Would produce: ${c.produces.join('; ')}`);
    lines.push(`    ${c.permalink}`);
  }
  lines.push('');

  // Tier-C completions (Phase 4 / NM-1): synergy matches, not checked for closing a
  // loop. Tier labels
  // survive the export (EI-4).
  if (completions) pushCompletionText(lines, completions);

  lines.push('Combo data © Commander Spellbook (CC-BY-SA). Card data © Scryfall.');
  lines.push('Price data © Scryfall (Cardmarket EUR / TCGplayer USD).');
  lines.push('Not affiliated with or endorsed by Wizards of the Coast.');
  return lines.join('\n');
}

const CURRENCY_SYMBOL: Record<Currency, string> = { eur: '€', usd: '$' };

/** Format a price in the report's currency, or a dash when unpriced. */
function fmtPrice(price: number | null, currency: Currency): string {
  if (price == null) return '—';
  return `${CURRENCY_SYMBOL[currency]}${price.toFixed(2)}`;
}

function filterSummary(c: CompletionReport): string {
  const parts = [`color identity ${c.deckColorIdentity}`, `prices in ${c.currency.toUpperCase()}`];
  return parts.join(' · ');
}

/** Shared plain-text completion section (also used by the copy path). */
function pushCompletionText(lines: string[], c: CompletionReport): void {
  const ofNote = c.counts.tierCTotal > c.tierC.length ? ` of ${c.counts.tierCTotal}` : '';
  lines.push(`— TIER C · SPECULATIVE COMPLETIONS (${c.tierC.length}${ofNote}) —`);
  lines.push(`Filters: ${filterSummary(c)}. Synergy search over the full-coverage KB.`);
  lines.push('Each card has a feature no card in this deck has, which pairs with a feature a card');
  lines.push('in the deck has; no match is checked for closing a loop.');
  if (!c.tierC.length) lines.push('  No speculative half-edge completions surfaced.');
  for (const t of c.tierC) {
    lines.push(
      `• [Tier C · ${t.band}] ${t.card.name} (${fmtPrice(t.card.price, c.currency)})`,
    );
    lines.push(`    Adds: ${t.couplings.map((e) => e.label).join('; ')}`);
  }
  lines.push('  Tier C is a speculative compatibility signal, NOT a verified combo.');
  lines.push('');
}

/**
 * RT-4 shareable rendering — a Markdown export. Renders cleanly on Reddit / Discord
 * / GitHub while preserving every tier label + attribution (a shared report stripped
 * of epistemic labels violates Section 10). Complements the plain-text path.
 */
export function buildMarkdownExport(report: ComboReport, completions?: CompletionReport | null): string {
  const out: string[] = [];
  const disc = buildBracketDisclosure(report.included);
  out.push(`# Combo Lab — ${report.deckLabel}`);
  if (report.commander.length) out.push(`**Commander:** ${report.commander.join(' + ')}`);
  if (report.mode === 'paste' && report.cardsAnalyzed < report.cardsTotal) {
    out.push(`_Analyzed ${report.cardsAnalyzed} of ${report.cardsTotal} ${cardNoun(report.cardsTotal)}._`);
  }
  out.push('');
  out.push(
    '> Findings carry an **epistemic tier**. Tier A = curated (listed by Commander Spellbook, ' +
      'human-verified). Tier B = computed by Laço\'s game model only (not verified, not a rules ' +
      'proof). Tier C = speculative. Analysis assumes a goldfish. Not exhaustive.',
  );
  out.push('');
  out.push(`_Corpus version: ${report.corpusVersion}_`);
  out.push('');

  out.push('## Bracket / Rule-0 disclosure');
  out.push(
    `- **${disc.totalCombos}** curated combos · **${disc.twoCardInfinites}** two-card infinites · ` +
      `**${disc.winCombos}** win-the-game`,
  );
  if (disc.byBracketTag.length) {
    out.push(
      `- Spellbook bracket tags: ${disc.byBracketTag.map((b) => `${b.label} ×${b.count}`).join(', ')}`,
    );
  }
  out.push('');

  out.push(`## Tier A · Combos present (${report.included.length})`);
  if (!report.included.length) out.push('_None within corpus coverage._');
  for (const c of report.included) {
    const flags = [isTwoCardInfinite(c) ? '2-card infinite' : '', isWinCombo(c) ? 'WIN' : '']
      .filter(Boolean)
      .join(', ');
    out.push(`- **[Tier A]** ${comboCardLine(c)}${flags ? ` _(${flags})_` : ''} — [combo](${c.permalink})`);
    if (c.produces.length) out.push(`  - Produces: ${c.produces.join('; ')}`);
  }
  out.push('');

  if (report.tierB) {
    const loops = closingLoops(report.tierB);
    const nVerified = loops.filter((x) => x.cls === 'verified').length;
    out.push(`## Tier B · Loops (${nVerified} verified · ${loops.length - nVerified} computed)`);
    out.push(
      '_A loop is verified only when Commander Spellbook lists it. A computed loop closes under ' +
        'Laço\'s game model only: not verified, not a rules proof._',
    );
    if (!loops.length) out.push('_No closing loops found._');
    for (const { f, cls } of loops) {
      out.push(`- **[${LOOP_EXPORT_LABEL[cls]}]** ${f.cards.join(' + ')} — ${loopClassLabel(f)}`);
    }
    out.push('');
  } else {
    out.push('## Tier B · Loops');
    out.push('_Unavailable — the Tier B verifier data could not be loaded._');
    out.push('');
  }

  out.push(
    `## Tier A · Near-misses (${report.nearMisses.length}` +
      `${report.nearMissesTotal > report.nearMisses.length ? ` of ${report.nearMissesTotal}` : ''})`,
  );
  for (const c of report.nearMisses) {
    const need = [
      ...(c.missing?.cards ?? []),
      ...(c.missing?.templates ?? []).map((t) => `a ${t.name}`),
    ];
    out.push(`- **[Tier A near-miss]** ${comboCardLine(c)} — needs ${need.join(', ')}`);
  }
  out.push('');

  if (completions) {
    out.push(`## Tier C · Speculative completions (${completions.tierC.length})`);
    out.push(`_Filters: ${filterSummary(completions)}._`);
    out.push(
      '_Each card has a feature no card in this deck has, which pairs with a feature a card in ' +
        'the deck has; no match is checked for closing a loop._',
    );
    for (const t of completions.tierC) {
      out.push(
        `- **[Tier C · ${t.band}]** ${t.card.name} (${fmtPrice(t.card.price, completions.currency)}) — ` +
          `adds ${t.couplings.map((e) => e.label).join('; ')}`,
      );
    }
    out.push('_Tier C is a speculative compatibility signal, not a verified combo._');
    out.push('');
  }

  out.push('---');
  out.push(
    'Combo data © Commander Spellbook (CC-BY-SA). Card + price data © Scryfall ' +
      '(Cardmarket EUR / TCGplayer USD). Not affiliated with or endorsed by Wizards of the Coast.',
  );
  return out.join('\n');
}
