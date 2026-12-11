// Tier-B verified-loop data — types + (fleet) shape. DEC-501 (DEC-476 Phase 3).
//
// The runtime consumes the committed per-deck artifact
// data/commanders/{id}/tier-b-loops.json, produced by the deterministic verifier
// (scripts/combo_verifier_lib.py + scripts/build_tier_b_candidates.py). It is a
// standalone per-deck file like metrics.json / synergy-candidates.json, wired into
// the deck bundle by loader.ts as `tierBLoops`.
//
// Everything here is computed by Laço's model (EI-2), never a comprehensive-rules
// proof. A loop is verified only where Commander Spellbook lists it: those stay
// Tier A, the computed verdict recorded as corroboration only (DB-7). Every
// label and every "verified" count the page and the exports show comes from
// findingClass below (Combo Lab step 1, 2026-12-10).

/** A per-iteration deficit condition on a loop that does not close (6.6 / DB-4). */
export interface TierBDeficit {
  resource: string;
  /** Numeric per-iteration shortfall, or null for a KB-gap abstention (QE-2). */
  shortfall: number | null;
  note: string;
}

export interface TierBPrerequisites {
  /** PR-3: minimal initial mana stock under the optimal action ordering. */
  minInitialMana: number;
  ordering: string[];
  /** Guard set: zone / timing / control / summoning-sickness / command-zone. */
  guards: string[];
  note: string;
}

export interface TierBProvenance {
  members: { name: string; oracleId: string }[];
  ontologyVersion: string | string[];
  extractorVersion: string | string[];
  corpusVersion: string | string[];
  gate: string;
}

/** A single Tier-B loop verdict rendered for the UI. */
export interface TierBFinding {
  cards: string[];
  closes: boolean;
  template: string;
  loopClass: string; // 'infinite' | 'engine' | ''
  k: number | null;
  resultTypes: string[];
  finiteZoneBound: { zone: string; perIteration?: number; bound?: number; note?: string } | null;
  trace: string[];
  deficit: TierBDeficit[];
  prerequisites: TierBPrerequisites;
  provenance: TierBProvenance;
  /** Non-null => the provenance gate demoted a would-be Tier-B loop to Tier C. */
  tierCapped: string | null;
  /** True when this loop is also in the curated corpus (Tier A corroboration). */
  corroboration: boolean;
}

/** What a finding is, for every label and count shown (plan row 2, step 1):
 * - `verified`: the loop closes and Commander Spellbook lists it;
 * - `computed`: the loop closes under the model only (Spellbook does not list it);
 * - `nearMiss`: the loop does not close under the model. */
export type TierBFindingClass = 'verified' | 'computed' | 'nearMiss';

/** The class of a finding, from its `closes` and `corroboration` fields. The
 * bucket a finding is filed under plays no part. */
export function findingClass(f: Pick<TierBFinding, 'closes' | 'corroboration'>): TierBFindingClass {
  if (!f.closes) return 'nearMiss';
  return f.corroboration ? 'verified' : 'computed';
}

/** Each finding of a Tier B report, in page order, with its class. */
export function classifyFindings(
  buckets: { corroborated: TierBFinding[]; novel: TierBFinding[]; engines: TierBFinding[] },
): { f: TierBFinding; cls: TierBFindingClass }[] {
  return [...buckets.corroborated, ...buckets.novel, ...buckets.engines].map((f) => ({
    f,
    cls: findingClass(f),
  }));
}

export interface TierBCounts {
  verifiedCorroborated: number;
  verifiedNovel: number;
  engines: number;
  capped: number;
  candidatesConsidered: number;
  curatedPresent: number;
  kbGapAbstentions: number;
}

export interface DeckTierBLoops {
  meta: {
    deckId: string;
    source: string;
    corpusVersion: string;
    ontologyVersion?: string;
    extractorVersion?: string;
    generatedAt: string;
    matchingModel: string;
    closureModel: string;
    provenanceGate: string;
    crowdPriorApplied: boolean;
    enumBudgetHit: boolean;
    note: string;
  };
  commander: string[];
  counts: TierBCounts;
  /** Curated loops the verifier also closes — presented at Tier A, corroborated. */
  verifiedCorroborated: TierBFinding[];
  /** Kept in the file shape, always empty since step 1 (the novel gate is closed). */
  verifiedNovel: TierBFinding[];
  /** Computed loops (close, not listed) and near-misses with a concrete deficit vector. */
  engines: TierBFinding[];
  /** Would-be Tier-B loops demoted to Tier C by the provenance gate (plan 6b). */
  capped: TierBFinding[];
}
