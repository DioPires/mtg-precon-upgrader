// Tier-B verifier index — types + loader. DEC-516 (DEC-476 Phase 4).
//
// Paste mode runs the Phase-3 deterministic Tier-B verifier client-side
// (web/src/lib/comboVerify.ts) so a pasted decklist gets the same computed loop
// results the fleet precompute (tier-b-loops.json) ships. That
// verifier needs the loop-relevant RAW KB fields the lean feature index drops
// (per-item provenance, events_emitted, activated costs, triggers, guards). This
// module loads the committed derivative produced by scripts/build_tier_b_index.py:
//   - /data/combo-kb/tier-b-index.json  (one record per loop-seed card or KB card matcher-index.json names)
//
// Like the matcher / feature / price indexes it BYPASSES the deckLoader localStorage
// envelope (a multi-MB write risks evicting deck bundles) and is held in a
// module-level in-memory cache, fetched once with a ?v= buster made of the corpus,
// ontology and extractor versions. They are shared with the feature index (same KB
// build, rebuilt with it), so we reuse its meta for the buster rather than shipping a
// second meta file; the ontology and extractor versions are in it because a KB change
// can leave the corpus version as it was (plan mtg-combo-lab-verifier-step-2, row 5).

import { loadFeatureIndexMeta } from './synergy';

/** A loop-relevant KB item, ungated (provenance retained so the mirror gates). */
export interface TBItem {
  /** feature id */
  f: string;
  /** provenance: deterministic | human-reviewed | llm | community-tag */
  p: string;
  /** magnitude (default 1 when absent) */
  m?: number;
  /** economy (e.g. "mana", "sacrifice"); absent when empty */
  e?: string;
  /** evidence fragment — present only on mana_add items (color/amplifier tests) */
  v?: string;
  /** loop qualifiers — present only on the graveyard-return items that carry them
   * (etb_reanimate, aura_fetch: TBReanimatorQ; death_return: TBDeathReturnQ;
   * exile_until_leaves: TBExileQ). */
  q?: TBItemQ;
}

// ─── Loop qualifiers (ontology 1.2.0 `qualifiers`; plan mtg-combo-lab-verifier-step-2,
// rows 1 and 2). Closed value sets, each with `unknown` (the text does not decide the
// value; a field read as unknown never closes a loop). The value definitions are in
// tests/fixtures/loop_qualifiers.json `_about`; build_tier_b_index.py refuses a value
// outside its set, so these types mirror data/combo-kb/ontology.json.

type QUnknown = 'unknown';
/** A bool field: true, false or "unknown". */
type QBool = boolean | QUnknown;

/** A reanimator (etb_reanimate, aura_fetch). */
export interface TBReanimatorQ {
  returns: (
    | 'artifact'
    | 'battle'
    | 'creature'
    | 'enchantment'
    | 'land'
    | 'planeswalker'
    | 'permanent'
    | 'nonland_permanent'
    | 'aura'
    | 'equipment'
    | QUnknown
  )[];
  condition: 'none' | 'revolt' | 'coven' | 'kicked' | 'mana_spent' | 'raid' | 'other' | QUnknown;
  from_zones: ('graveyard' | 'hand' | QUnknown)[];
  life_cost: 'none' | 'payment' | 'loss' | QUnknown;
}

/** A death-return partner (death_return). */
export interface TBDeathReturnQ {
  return_on: 'dies' | 'other' | QUnknown;
  creature_returns_to: 'battlefield' | 'hand' | 'other' | QUnknown;
  reachable_zones: ('battlefield' | 'exile' | 'graveyard' | 'hand' | 'library' | QUnknown)[];
  returns_tapped: QBool;
}

/** An entry-exile partner (exile_until_leaves). `exile_excludes`: creature subtypes as
 * printed, or ["unknown"]. */
export interface TBExileQ {
  exile_on: 'enters' | 'other' | QUnknown;
  exile_subject: 'any_creature' | 'own_creature' | 'opponent_creature' | 'restricted' | 'other' | QUnknown;
  exile_excludes: string[];
  return_on: 'leaves' | 'other' | QUnknown;
}

export type TBItemQ = TBReanimatorQ | TBDeathReturnQ | TBExileQ;

/** A sacrifice outlet's activated ability (costs.activated[]). */
export interface TBOutletQ {
  activation_condition: 'none' | 'timing' | 'condition' | QUnknown;
  transfers_control: QBool;
  needs_untapped: QBool;
  face: 'front' | 'back_transformed' | 'back_modal' | QUnknown;
}

export interface TBTrigger {
  t: string;
  p: string;
}

export interface TBGuard {
  g: string;
  p: string;
}

/** One activated ability (KB det-1.1.0: one record per ability, so two abilities
 * with the same cost are two records). */
export interface TBCost {
  c: string;
  p: string;
  /** outlet qualifiers — present only on the records step 1's free-outlet rule
   * accepts (combo_verifier_lib.MemberModel.free_sac_records). */
  q?: TBOutletQ;
}

/** Compact per-card record. All fields optional beyond name + the three item lists;
 * defaults reconstruct the full MemberModel projection in comboVerify.ts. */
export interface TBRecord {
  n: string;
  pr: TBItem[];
  wa: TBItem[];
  am: TBItem[];
  ci?: string[];
  tr?: TBTrigger[];
  gu?: TBGuard[];
  ev?: string[];
  co?: { mc?: string; ac?: TBCost[] };
  /** untaps_other — the N1 self-scope guard, precomputed gate-blind. */
  uo?: boolean;
  /** tier_b_capped — exact provenance-gate cap over the FULL entry. */
  cap?: string[];
  /** type_line — graveyard-return template (DEC-526): is_creature / is_aura tests; on a
   * card with an ability step 1's free-outlet rule accepts, the Aura-outlet test. */
  tl?: string;
  /** mana_value (cmc) — graveyard-return partner mv vs the reanimator bound. */
  mv?: number;
}

export interface TierBIndexMeta {
  schema: string;
  ontologyVersion: string;
  extractorVersion: string;
  corpusVersion: string;
  generatedAt: string;
  recordCount: number;
  memberCount: number;
  bystanderCount: number;
  provenanceGate: string;
  note?: string;
}

export interface TierBIndex {
  meta: TierBIndexMeta;
  /** oracle_id → full loop-relevant record. Includes candidate-member seeds AND
   * non-seed combo-universe bystanders (so a curated combo resolves with every
   * piece — a bystander's activated costs + guards feed the prerequisite math). The
   * enumerator gates seeds by feature, so bystanders only ever join a curated group. */
  cards: Record<string, TBRecord>;
  /** name key (normalizeName-folded) → oracle_id, keyed over the whole KB by
   * combo_synergy_lib.build_name_to_oid (full names, front faces, and each other
   * face only one KB card has), then kept for the cards in this index. */
  names: Record<string, string>;
}

async function fetchJson<T>(url: string, fetchImpl: typeof fetch): Promise<T | null> {
  const r = await fetchImpl(url);
  if (r.status === 404) return null;
  if (!r.ok) throw new Error(`${url}: HTTP ${r.status}`);
  return (await r.json()) as T;
}

let indexCache: TierBIndex | null = null;
let indexInflight: Promise<TierBIndex | null> | null = null;

/** Full Tier-B verifier index — in-memory only, cache-buster of the corpus, ontology
 * and extractor versions (shared with the feature index), never localStorage. */
export function loadTierBIndex(fetchImpl: typeof fetch = fetch): Promise<TierBIndex | null> {
  if (indexCache) return Promise.resolve(indexCache);
  if (indexInflight) return indexInflight;
  indexInflight = (async () => {
    const meta = await loadFeatureIndexMeta(fetchImpl);
    // All three stamps, not corpus alone, as loadFeatureIndex does (DEC-552): an
    // ontology or extractor change rebuilds this index over an unchanged corpus.
    const v = encodeURIComponent(
      [meta?.corpusVersion, meta?.ontologyVersion, meta?.extractorVersion]
        .map((s) => s ?? 'unknown')
        .join('|'),
    );
    const index = await fetchJson<TierBIndex>(
      `/data/combo-kb/tier-b-index.json?v=${v}`,
      fetchImpl,
    );
    if (index) indexCache = index;
    return index;
  })().finally(() => {
    indexInflight = null;
  });
  return indexInflight;
}
