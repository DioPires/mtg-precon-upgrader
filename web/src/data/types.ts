// Type contracts for the DEC-149 data layer.
//
// Two layers:
//   1. RAW   — exact shape of files under data/commanders/{id}/{deck,simulation,metrics,candidates}.json.
//   2. DECK_FULL — UI-friendly shape produced by normalize.ts; the only shape components consume.
//
// Missing / sparse fields in raw deck JSON are filled with sentinels at normalization time
// (e.g. mv: "—") so components never branch on absence.

import type { SpellbookDeckCombos } from './spellbook';
import type { DeckSynergyCandidates } from './synergy';
import type { DeckTierBLoops } from './tierB';

// ─── 1. RAW JSON ────────────────────────────────────────────────────

export type SourceType =
  | 'edhrec'
  | 'youtube'
  | 'draftsim'
  | 'article'
  | 'scryfall'
  | 'commanderspellbook'
  | 'ai-inferred'
  | 'reddit'
  | 'other';

export interface DeckSource {
  type: SourceType;
  name: string;
  url?: string;
  detail?: string;
}

export interface RawDecklistCard {
  name: string;
  type: string;
  primary_role?: string;
  secondary_role?: string;
  wincon_style?: string;
  is_mdfc_land?: boolean;
  quantity?: number;
}

export interface RawHighlight {
  name: string;
  reason?: string;
  /** Kept by hand in deck.json; the app does not read it. A card's Game Changer mark comes from data/gameChangers.ts. */
  isGameChanger?: boolean;
  sources?: DeckSource[];
}

export interface RawSynergy {
  title: string;
  description: string;
  cards: string[];
  sources?: DeckSource[];
}

export interface RawWinCondition {
  title: string;
  description: string;
  cards: string[];
  sources?: DeckSource[];
}

export interface RawCategory {
  name: string;
  description?: string;
  isHighlighted?: boolean;
  cards: string[];
}

export type DeckStatus = 'physical' | 'brewing';

/**
 * A deck's bracket label: one of the official numbers of the Commander
 * brackets of 2026-12-14 (scripts/bracket_lib.py LABELS; the validator
 * refuses any other value in deck.json).
 */
export type BracketLabel = '3' | '4' | '5';

/** What the site shows for a deck's label: the label, or '?' for a value that is not one. */
export type BracketDisplay = BracketLabel | '?';

export interface RawDeckIndexEntry {
  id: string;
  name: string;
  commander: string;
  partner?: string;
  colors: string[];
  theme: string;
  lastUpdatedSet?: string;
  /** Build status. Omitted = "physical" for backwards compat. */
  status?: DeckStatus;
}

export interface RawDeckIndex {
  commanders: RawDeckIndexEntry[];
}

/**
 * Token populated by `scripts/compute_tokens.py` from Scryfall `all_parts`.
 * Producers (`produced_by`) are real card names from the decklist; the rest
 * mirrors the Scryfall token-card shape.
 */
export interface DeckToken {
  name: string;
  type_line?: string;
  oracle_text?: string;
  power?: string;
  toughness?: string;
  colors?: string[];
  scryfall_id?: string;
  image_uri?: string;
  produced_by: string[];
}

export interface RawDeck {
  id: string;
  type: string;
  name: string;
  subtitle?: string;
  commander: string;
  partner?: string;
  /** The label as stored; read once by `parseBracketLabel` (normalize.ts), never displayed raw. */
  bracket?: unknown;
  /** Build status. Omitted = "physical" for backwards compat. */
  status?: DeckStatus;
  gameChangers?: number;
  lastUpdatedSet?: string;
  archetypes?: string[];
  commanderRoles?: { primary: string; secondary?: string };
  wincon_style?: string;
  asymmetric_only?: boolean;
  guideContent?: { strategyOverview?: string; deckCategories?: RawCategory[] };
  sources?: DeckSource[];
  categories?: RawCategory[];
  highlights?: RawHighlight[];
  synergies?: RawSynergy[];
  winConditions?: RawWinCondition[];
  decklist: RawDecklistCard[];
  tokens?: DeckToken[];
  /** DEC-992 — board picks the pool generator seats below the cut, in file order. */
  candidate_pins?: { name: string; reason: string }[];
}

export interface RawDeckHealthScore {
  score: number;
  grade: string;
  components?: Record<string, number>;
  methodology?: string;
}

export interface RawDeckComposition {
  totalCards: number;
  lands: number;
  rocks?: number;
  spells?: number;
  avgCmc: number;
}

/**
 * The share of mana-simulation games, rounded to one decimal, that decided
 * `manaAdequacy`: the games with `manaTarget` or more mana on `turn`. Turn 5's
 * for strong and near strong, turn 4's otherwise (`derive_assessment` in
 * `scripts/export_simulation_results.py`).
 */
export interface RawManaAdequacyShare {
  turn: number;
  manaTarget: number;
  share: number;
}

export interface RawAssessment {
  /** strong, near strong, adequate, near adequate or light. */
  manaAdequacy?: string;
  manaAdequacyShare?: RawManaAdequacyShare;
  mulliganVerdict?: string;
  commanderTiming?: string;
}

export interface RawSimMetadata {
  numGames?: number;
  numTurns?: number;
  generatedAt?: string;
}

export interface RawSimManaTurn {
  median: number;
  p25: number;
  p75: number;
  mean?: number;
}

export interface RawSimMulliganStats {
  keptFirst?: number;
  freeMulligan?: number;
  paidMulligan?: number;
}

export interface RawSimOpeningHand {
  landDistribution?: Record<string, number>;
}

export interface RawSimCommanderTiming {
  name?: string;
  cmc?: number;
  byTurn?: Record<string, number>;
  medianTurn?: number;
  /** What the figures read otherwise than a card says: an estimated cost, a land's entry. */
  method?: string;
}

export interface RawSimCurveEfficiency {
  castableByTurn?: Record<string, number>;
  byTurn?: Record<string, number>;
  curveOutRate?: number;
}

/** The goldfish section; the app reads only its game count. */
export interface RawSimGoldfish {
  numGames?: number;
}

export interface RawSimulation {
  deckHealthScore?: RawDeckHealthScore;
  deckComposition?: RawDeckComposition;
  assessment?: RawAssessment;
  goldfish?: RawSimGoldfish;
  manaByTurn?: Record<string, RawSimManaTurn>;
  metadata?: RawSimMetadata;
  mulliganStats?: RawSimMulliganStats;
  openingHand?: RawSimOpeningHand;
  reliabilityMetrics?: unknown;
  specialMetrics?: unknown;
  colorBalance?: unknown;
  commanderTiming?: RawSimCommanderTiming;
  curveEfficiency?: RawSimCurveEfficiency;
}

export interface RawRoleGap {
  role: string;
  actual: number;
  target: number;
  score: number;
  wincon_style?: string | null;
}

/**
 * DEC-308 — a resilience component under 70% of its max (`resilience_health`
 * in `scripts/compute_deck_metrics.py`). `resilience_component` is one of
 * `recursion`, `redundancy`, `protection`, `gy_second_hand`. Redundancy
 * carries `lines`, `floor` and `target` (the line count for the full score);
 * a `metrics.json` from before PR #21 has no `target` there. The other three
 * carry `actual`/`target`.
 */
export interface RawResilienceGap {
  resilience_component: string;
  score_pct: number;
  max: number;
  actual?: number;
  target?: number;
  lines?: number;
  floor?: number;
  wincon_style?: string | null;
}

/** `metrics.json` `gaps[]` holds both shapes; tell them apart by `'role' in gap`. */
export type RawMetricsGap = RawRoleGap | RawResilienceGap;

export interface RawMetricsComponent {
  score: number;
  [key: string]: unknown;
}

/**
 * DEC-311 — Best/Typical/Contested win-turn triple derived from goldfish
 * `byTurn` lethality curves. Any number field may be null when the threshold
 * is not reached inside the simulated window; the whole object is null/absent
 * when `simulation.json` is missing or the chosen payoff curve is flat at zero.
 */
export interface RawMetricsWinTurn {
  best: number | null;
  typical: number | null;
  contested: number | null;
  source: 'comboLethal' | 'lethalProxy' | 'max';
  bracket_drag: number;
  thresholds: { best: number; typical: number };
  window_last_turn: number;
}

export interface RawMetrics {
  deck_id: string;
  commander: string;
  bracket: string;
  color_identity?: string[];
  global_health: number;
  /**
   * DEC-389 — same formula as `global_health` but scored against fixed Bracket-3
   * reference targets instead of the deck's declared bracket bar. Cross-deck
   * apples-to-apples. Absent until compute_deck_metrics.py emits it.
   */
  global_health_normalized?: number | null;
  /** DEC-310 — ±N data-completeness band around `global_health`. Clamped [2, 15]. */
  confidence_margin?: number;
  /** DEC-311 — derived win-turn triple. Null when sim missing or curve flat. */
  win_turn?: RawMetricsWinTurn | null;
  metrics: Record<string, RawMetricsComponent>;
  gaps: RawMetricsGap[];
  methodology?: string;
  generated_at?: string;
  scryfall_mirror_updated_at?: string;
  version?: string;
}

export interface RawCandidate {
  name: string;
  cmc: number;
  mana_cost: string;
  type_line: string;
  oracle_text?: string;
  score: number;
  matched_archetypes?: string[];
  game_changer?: boolean;
  deck_role?: string;
  strategy_line?: string;
  mitigates_gap?: string | null;
  score_breakdown?: Record<string, unknown>;
  /** DEC-992 — true on the pool entry seated by a deck.json `candidate_pins` line. */
  pinned?: boolean;
}

export interface RawCandidates {
  deck_id: string;
  candidates: RawCandidate[];
  scryfall_mirror_updated_at?: string;
  generated_at?: string;
  version?: string;
}

export interface RawCardMetadataEntry {
  type_line?: string;
  cmc?: number;
  mana_cost?: string;
  colors?: string[];
  oracle_text?: string;
  layout?: string;
  /** Scryfall's path for the front face's picture, the same for each size (DEC-1075). */
  image?: string;
  usd?: number | null;
  eur?: number | null;
}

/** data/card-metadata.meta.json. */
export interface RawCardMetadataMeta {
  count?: number;
  /** When the pipeline read the prices (ISO 8601). */
  prices_as_of?: string;
  source?: string;
}

export type RawCardMetadata = Record<string, RawCardMetadataEntry>;

/** Raw record passed into normalize() — one per deck. */
export interface RawDeckBundle {
  id: string;
  index: RawDeckIndexEntry;
  deck: RawDeck;
  sim?: RawSimulation | null;
  metrics?: RawMetrics | null;
  candidates?: RawCandidates | null;
  cardMetadata?: RawCardMetadata;
  /**
   * DEC-487 — precomputed Commander Spellbook combos for this deck (standalone
   * file like metrics.json). Named `spellbookCombos`, NOT `combos`: the DeckFull
   * UI shape already carries a `combos` field derived from synergies
   * (normalize.ts:390). Null when the deck has no spellbook-combos.json yet.
   */
  spellbookCombos?: SpellbookDeckCombos | null;
  /**
   * DEC-491 — precomputed Tier-C synergy candidates for this deck (standalone
   * file like metrics.json, produced by the fleet synergy build). Null when the
   * deck has no synergy-candidates.json yet.
   */
  synergyCandidates?: DeckSynergyCandidates | null;
  /**
   * DEC-501 — precomputed Tier-B verified-loop verdicts for this deck (standalone
   * file like metrics.json, produced by the fleet Tier-B verifier build). Null
   * when the deck has no tier-b-loops.json yet.
   */
  tierBLoops?: DeckTierBLoops | null;
}

// ─── 2. DECK_FULL (UI shape) ────────────────────────────────────────

/** Card tile payload consumed by `<CardTile>` (web/src/components/molecules/CardTile.tsx). */
export interface DeckCardTile {
  /** Card name. */
  n: string;
  /** Mana value display string ("{2}{R}", "—", "LAND"). */
  mv: string;
  /** Type line; '—' if unknown. */
  type: string;
  /** Game-changer flag; renders gold star + border. */
  gc: boolean;
  /** Editor's note shown below type line. */
  note?: string;
  /** Number of physical copies (basics with quantity > 1). Defaults to 1 when omitted. */
  qty?: number;
  /** Front-face mana value (Scryfall `cmc`). Populated lazily from `cardCache` at render time. */
  cmc?: number;
}

/** Two-half title: [head, emphasized tail] used by wincon/combo headings. */
export type SplitTitle = readonly [string, string];

export interface DeckWincon {
  title: SplitTitle;
  prob: string;
  desc: string;
  cards: DeckCardTile[];
}

export interface DeckEngineSection {
  title: string;
  count: number;
  cards: DeckCardTile[];
  isGameChangers: boolean;
}

export interface DeckCombo {
  title: SplitTitle;
  desc: string;
  cards: DeckCardTile[];
  src: string;
  tag: string;
}

/** DEC-1000 — a board pick joined to its pool entry. */
export interface DeckPin {
  name: string;
  reason: string;
  card: RawCandidate;
  /** 1-based index of `card` in the pool. */
  rank: number;
  poolSize: number;
}

export interface DeckApothecary {
  diagnosis: {
    score: number;
    /** DEC-389 — bracket-normalized global health (vs fixed B3 targets). Null until emitted. */
    scoreNormalized?: number | null;
    confidenceMargin?: number;
    methodology: string;
    generatedAt?: string;
    mirrorUpdatedAt?: string;
    components: Record<string, RawMetricsComponent>;
    /** DEC-311 — Best/Typical/Contested triple, null when suppressed. */
    winTurn?: RawMetricsWinTurn | null;
  };
  maladies: RawMetricsGap[];
  remedies: RawCandidate[];
  /** DEC-1000 — board picks in `candidate_pins` order; empty for most decks. */
  pins: DeckPin[];
}

export interface DeckCurveEntry {
  cmc: string;
  n: number;
  peak: boolean;
}

export interface DeckFuncEntry {
  l: string;
  n: number;
  pct: number;
}

export interface DeckListGroup {
  name: string;
  cards: DeckCardTile[];
}

/** One row of the deck's source list (Performance, "Scried from"). */
export interface DeckSourceRow {
  /** Display label of the source type ("EDHREC", "Analysis"). */
  label: string;
  /** The source's name, else its detail, else ''. */
  name: string;
  /** The source's url as parsed (`URL.href`) when it is an absolute http or https address; absent otherwise. */
  url?: string;
}

export interface DeckFull {
  /** 1-based display index. */
  idx: number;
  slug: string;
  deckName: string;
  commander: string;
  /** Optional partner commander (e.g. partner mechanic, background). */
  partner?: string;
  commanderMv: string;
  /** "Commander · {theme}" caption. */
  type: string;
  /** Color identity glyph string (e.g. "🔴⚫"). */
  colors: string;
  /** The deck's label, parsed once from deck.json: '3', '4', '5', or '?' when the stored value is none of them. */
  bracket: BracketDisplay;
  /** Build status. Always present after normalization (defaults "physical"). */
  status: DeckStatus;
  pt: string;
  winTurn: string;
  winRate: number | null;
  flavor: string;
  oracle: string[];
  strategy: string;

  wincons: DeckWincon[];
  engine: DeckEngineSection[];
  combos: DeckCombo[];
  apothecary: DeckApothecary | null;
  curve: DeckCurveEntry[];
  func: DeckFuncEntry[];
  sources: DeckSourceRow[];
  list: DeckListGroup[];

  health: RawDeckHealthScore | null;
  assessment: RawAssessment | null;
  composition: RawDeckComposition | null;

  /** Raw payloads kept for downstream surfaces (Scrying / Compare). */
  sim: RawSimulation | null;
  /** Decklist as authored — one entry per unique card; basics carry `quantity`. */
  rawDecklist: RawDecklistCard[];
  /** Decklist flattened to physical copies (one entry per card). 99 entries for production decks. */
  physicalDecklist: RawDecklistCard[];
  synergies: Array<{ title: string; cards: string[]; description: string }>;
  gameChangers: number;
  tokens: DeckToken[];
}

/** Lightweight selector entry used by DeckSelector / nav menus. */
export interface DeckStub {
  idx: number;
  slug: string;
  name: string;
  cmd: string;
  /** Optional partner commander; rendered alongside `cmd` when present. */
  partner?: string;
  colors: string;
  bracket: BracketDisplay;
  hasDetail: boolean;
  /** Build status (defaults "physical" when omitted in source). */
  status: DeckStatus;
}
