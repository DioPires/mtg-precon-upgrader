// Mirror of scripts/combo_verifier_lib.py + scripts/build_tier_b_candidates.build_deck
// — keep in sync; guarded by comboVerify.test.ts (unit + fleet parity vs the
// committed per-deck tier-b-loops.json outputs + graveyard-return parity vs
// __fixtures__/tier-b-parity.json, built by scripts/build_tier_b_parity_fixture.py).
//
// Paste-mode Tier-B loop verifier (DEC-516, DEC-476 Phase 4). Reproduces the Python
// deterministic closure verifier for a pasted decklist, client-side, over the
// committed tier-b-index.json (the loop-relevant raw KB projection the lean
// feature index drops). Everything here is Tier B — computed by Laço's model (EI-2),
// never a comprehensive-rules proof. Corroborated loops remain Tier A
// (Commander Spellbook); the computed verdict is recorded as corroboration only
// (DB-7). Since Combo Lab step 1 (2026-12-10) the novel gate NOVEL_SAFE is empty:
// a loop Spellbook does not list is a computed loop, never a verified one. Since
// step 2 (2026-12-11) the graveyard-return loop reads the KB's loop qualifiers (the
// index's `q`): grCompatible decides each reanimator-partner pair, and the outlet of
// a core is the first loop outlet that fits it.
//
// SOUNDNESS is the invariant, not recall (QE-4). Two mechanisms, both ported:
//   1. Provenance gate (plan 6b): a Tier-B verdict consumes only deterministic /
//      human-reviewed KB items; an llm/community item caps the finding at Tier C.
//   2. Corroboration vs novel split (DB-7 / DC-6): only a NOT-in-corpus loop whose
//      template is in NOVEL_SAFE may be a novel Tier-B finding; NOVEL_SAFE is empty,
//      so every other closing loop either corroborates a curated combo or is an
//      engine (a computed loop).
//
// Paste mode = NO EDHREC crowd prior (decision 4); ranking is display-order only
// (never tier, never in the output), so the default weights are used. The parity
// test compares closure fields, which are crowd-prior-independent.

import { nameKeys } from './synergyMatch';
import type {
  TBDeathReturnQ,
  TBExileQ,
  TBItemQ,
  TBOutletQ,
  TBReanimatorQ,
  TBRecord,
  TierBIndex,
} from '../data/tierBIndex';
import type { TierBDeficit, TierBFinding, TierBCounts, TierBPrerequisites } from '../data/tierB';

// ─── Provenance gate (mirror combo_kb_lib.TIER_B_PROVENANCES) ─────────────────────

const TIER_B_PROVENANCES = new Set(['deterministic', 'human-reviewed']);

function tierBEligible(prov: string): boolean {
  return TIER_B_PROVENANCES.has(prov);
}

// ─── Closure-model constants (mirror combo_verifier_lib) ──────────────────────────

const MAX_CYCLE_PIECES = 3;
const DEFAULT_LIBRARY_SIZE = 99;

// ─── Mana / cost parsing ──────────────────────────────────────────────────────────

const PIP_RE = /\{([^}]+)\}/g;
const GENERIC_RE = /^\d+$/;
const COLOR_PIPS = new Set(['W', 'U', 'B', 'R', 'G']);
const HYBRID = new Set([
  'W/U', 'W/B', 'U/B', 'U/R', 'B/R', 'B/G', 'R/G', 'R/W', 'G/W', 'G/U',
  '2/W', '2/U', '2/B', '2/R', '2/G',
]);

/** Mana value of a cost string IFF the cost is purely mana; otherwise null. A cost
 * with ANY non-mana component ({T}, {Q}, sacrifice text, {X}, Phyrexian, …) returns
 * null — the verifier must never treat such a cost as "free mana" (QE-4). Mirror of
 * combo_verifier_lib.parse_mana. */
export function parseMana(cost: string | null | undefined): number | null {
  if (!cost) return null;
  const pips = [...cost.matchAll(PIP_RE)].map((m) => m[1]);
  // Any text remaining after removing the mana pips is a non-mana cost component.
  const residue = cost.replace(PIP_RE, '');
  if (residue.replace(/[ ,.:]/g, '').length > 0) return null;
  if (pips.length === 0) return null;
  let total = 0;
  for (const p of pips) {
    const pu = p.toUpperCase();
    if (GENERIC_RE.test(pu)) total += parseInt(pu, 10);
    else if (COLOR_PIPS.has(pu) || pu === 'C') total += 1;
    else if (HYBRID.has(pu)) total += pu.startsWith('2/') ? 2 : 1;
    else return null; // {T}, {Q}, {X}, Phyrexian, energy, snow — not pure mana
  }
  return total;
}

// ─── Free sacrifice outlet: cost conditions (mirror combo_verifier_lib, plan step 1,
//     row 4) ──────────────────────────────────────────────────────────────────────

/** Ability words that make a sacrifice cost conditional: Threshold and Delirium on
 * the graveyard, Corrupted on an opponent's poison counters, Boast on this creature
 * having attacked this turn (and once each turn). A closed list: a condition word not
 * on it is missed until the extractor captures conditions as fields. Flavour words
 * (Elder Arthur Maxson's "Blind Betrayal") are no condition and stay accepted. Mirror
 * of combo_verifier_lib.FREE_OUTLET_CONDITION_PREFIXES. */
const FREE_OUTLET_CONDITION_PREFIXES = ['threshold', 'delirium', 'corrupted', 'boast'] as const;

const OUTLET_PREFIX_RE = new RegExp(`^\\s*(?:${FREE_OUTLET_CONDITION_PREFIXES.join('|')})\\b`, 'i');
/** "Sacrifice two creatures", "Sacrifice three other creatures": more than one a time. */
const OUTLET_MANY_RE = /\bsacrifice (?:two|three|four|five|six|seven|eight|nine|ten|[2-9]|\d{2,})\b/i;
/** A colour: "Sacrifice a white creature" (Heroism). */
const OUTLET_COLOUR_RE = /\b(?:non-?)?(?:white|blue|black|red|green)\b/i;
/** A "with ..." quality: "Sacrifice a creature with defender" (Towering Titan). */
const OUTLET_QUALITY_RE = /\b(?:creatures?|permanents?) with\b/i;
/** A subtype: a capitalised word after "Sacrifice" ("Sacrifice an Atog creature"). */
const OUTLET_SUBTYPE_RE = /\b[A-Z]/;
/** A life payment in the cost itself: "Pay 1 life, Sacrifice another creature". */
const OUTLET_LIFE_RE = /\bpay \S+ life\b/i;

/** True when this sacrifice activation's cost string carries a condition prefix, a
 * subtype, colour or "with ..." quality, more than one creature, or a life payment
 * (plan step 1, row 4). Reads the cost string only, never effect text. Mirror of
 * combo_verifier_lib._free_outlet_cost_rejected. */
function freeOutletCostRejected(cost: string): boolean {
  const at = cost.toLowerCase().indexOf('sacrifice');
  const obj = at >= 0 ? cost.slice(at + 'sacrifice'.length) : ''; // what the cost sacrifices
  return (
    OUTLET_PREFIX_RE.test(cost) ||
    OUTLET_MANY_RE.test(cost) ||
    OUTLET_COLOUR_RE.test(obj) ||
    OUTLET_QUALITY_RE.test(obj) ||
    OUTLET_SUBTYPE_RE.test(obj) ||
    OUTLET_LIFE_RE.test(cost)
  );
}

/** One activated ability of a record (KB det-1.1.0: one record per ability). */
interface ActivatedRecord {
  cost: string | null;
  provenance: string;
  /** outlet qualifiers; the index ships them only on the records step 1's rule accepts */
  qualifiers?: TBOutletQ;
}

/** Plan step 2, row 4: the qualifier checks on top of step 1's cost checks. A
 * missing or unknown qualifier refuses the record. Mirror of
 * combo_verifier_lib._outlet_qualifiers_pass. */
function outletQualifiersPass(rec: ActivatedRecord): boolean {
  const q = rec.qualifiers;
  return (
    q !== undefined &&
    (q.activation_condition === 'none' || q.activation_condition === 'timing') &&
    q.transfers_control === false &&
    (q.needs_untapped === true || q.needs_untapped === false) &&
    (q.face === 'front' || q.face === 'back_modal')
  );
}

// ─── Feature model over a record (post provenance gate when gated) ────────────────

interface Item {
  feature: string;
  magnitude: number;
  economy: string;
  evidence: string;
  provenance: string;
  /** loop qualifiers of a graveyard-return item (the index's `q`) */
  qualifiers?: TBItemQ;
}

function expandItems(raw: TBRecord['pr']): Item[] {
  return (raw ?? []).map((it) => ({
    feature: it.f,
    magnitude: it.m ?? 1,
    economy: it.e ?? '',
    evidence: it.v ?? '',
    provenance: it.p,
    qualifiers: it.q,
  }));
}

/** The loop-relevant projection of one KB record, AFTER the provenance gate
 * (gate=true) or ungated (gate=false, for the cap re-run). Mirror of MemberModel. */
export class MemberModel {
  oracleId: string;
  name: string;
  typeLine: string;
  manaValue: number;
  colorIdentity: string[];
  tierBCapped: Set<string>;
  provides: Item[];
  wants: Item[];
  ambient: Item[];
  triggers: { trigger: string; provenance: string }[];
  guards: string[];
  /** Every guard, read gate-blind (plan step 1, row 4): a guard only ever withholds
   * a loop, so a once_per_turn guard of any provenance still stops a free outlet. */
  rawGuards: string[];
  eventsEmitted: string[];
  untapsOther: boolean;
  /** One record per activated ability (KB det-1.1.0): two abilities with the same
   * cost are two records, read separately by the outlet rule. */
  activatedRecords: ActivatedRecord[];
  /** The cost strings, each distinct cost (compared lower-cased) once in KB order:
   * what every reader that prices costs reads (untapCost, the blink cost,
   * prerequisites). Mirror of MemberModel.activated. */
  activated: (string | null)[];
  /** Loop qualifiers (plan step 2, row 1) of the gated graveyard-return items; null
   * when the card has no such item or the item carries none. */
  reanimatorQ: TBReanimatorQ | null;
  deathReturnQ: TBDeathReturnQ | null;
  exileQ: TBExileQ | null;

  constructor(oracleId: string, rec: TBRecord, gate: boolean) {
    this.oracleId = oracleId;
    this.name = rec.n;
    this.typeLine = rec.tl ?? '';
    this.manaValue = rec.mv ?? 0;
    this.colorIdentity = rec.ci ?? [];
    this.tierBCapped = new Set(rec.cap ?? []);

    const gateItems = (items: Item[]) =>
      gate ? items.filter((it) => tierBEligible(it.provenance)) : items;
    this.provides = gateItems(expandItems(rec.pr));
    this.wants = gateItems(expandItems(rec.wa));
    this.ambient = gateItems(expandItems(rec.am));

    const rawTriggers = (rec.tr ?? []).map((t) => ({ trigger: t.t, provenance: t.p }));
    this.triggers = gate ? rawTriggers.filter((t) => tierBEligible(t.provenance)) : rawTriggers;

    const rawGuards = rec.gu ?? [];
    this.guards = (gate ? rawGuards.filter((g) => tierBEligible(g.p)) : rawGuards).map(
      (g) => g.g,
    );
    this.rawGuards = rawGuards.map((g) => g.g);

    // events_emitted + untaps_other are read gate-blind from the raw entry.
    this.eventsEmitted = rec.ev ?? [];
    this.untapsOther = rec.uo === true;

    const rawActivated: ActivatedRecord[] = (rec.co?.ac ?? []).map((c) => ({
      cost: c.c,
      provenance: c.p,
      qualifiers: c.q,
    }));
    this.activatedRecords = gate
      ? rawActivated.filter((c) => tierBEligible(c.provenance))
      : rawActivated;
    this.activated = [];
    const seenCosts = new Set<string | null>();
    for (const r of this.activatedRecords) {
      const key = typeof r.cost === 'string' ? r.cost.toLowerCase() : r.cost;
      if (!seenCosts.has(key)) {
        seenCosts.add(key);
        this.activated.push(r.cost);
      }
    }
    const roleQ = (features: string[]): TBItemQ | null => {
      const it = this.allItems().find((x) => features.includes(x.feature));
      return it?.qualifiers ?? null;
    };
    const rq = roleQ(['etb_reanimate', 'aura_fetch']);
    this.reanimatorQ = rq !== null && 'from_zones' in rq ? rq : null;
    const dq = roleQ(['death_return']);
    this.deathReturnQ = dq !== null && 'reachable_zones' in dq ? dq : null;
    const xq = roleQ(['exile_until_leaves']);
    this.exileQ = xq !== null && 'exile_subject' in xq ? xq : null;
  }

  private allItems(): Item[] {
    return [...this.provides, ...this.wants, ...this.ambient];
  }

  hasFeature(fid: string): boolean {
    return this.allItems().some((it) => it.feature === fid);
  }

  featureMagnitude(fid: string): number {
    let best = 0;
    for (const it of this.allItems()) {
      if (it.feature === fid) best = Math.max(best, it.magnitude || 1);
    }
    return best;
  }

  featureEconomy(fid: string): string {
    for (const it of this.allItems()) if (it.feature === fid) return it.economy;
    return '';
  }

  manaProduced(): number {
    return this.featureMagnitude('mana_add');
  }

  /** Generic-mana cost of a self-untap activated ability, or null (N1 / QE-4). */
  untapCost(): number | null {
    if (!this.eventsEmitted.includes('untap')) return null;
    if (this.untapsOther) return null; // target-untap, not a self-untapping rock
    const priced = new Set<number>();
    for (const c of this.activated) {
      if (c === null || c.trim() === '{T}') continue;
      const m = parseMana(c);
      if (m !== null) priced.add(m);
    }
    if (priced.size !== 1) return null; // 0 → none; ≥2 → unattributable (N1 abstain)
    return [...priced][0];
  }

  // -- graveyard-return loop helpers (DEC-526) — mirror combo_verifier_lib ----------
  isCreature(): boolean {
    return this.typeLine.toLowerCase().includes('creature');
  }

  isAura(): boolean {
    return this.typeLine.toLowerCase().includes('aura');
  }

  hasCovenGuard(): boolean {
    return this.guards.includes('coven');
  }

  /** MV cap of this member's ETB reanimation (etb_reanimate) or aura fetch
   * (aura_fetch); null if neither. Bounded cards carry the cap as the feature
   * magnitude, unbounded fetchers default to 99. */
  reanimateBound(): number | null {
    let best: number | null = null;
    for (const fid of ['etb_reanimate', 'aura_fetch']) {
      if (this.hasFeature(fid)) {
        const mag = this.featureMagnitude(fid);
        best = best === null ? mag : Math.max(best, mag);
      }
    }
    return best;
  }

  /** A repeatable, mana-free sacrifice outlet that can sacrifice a CREATURE — the
   * loop's per-iteration kill. The sac cost must contain no `{…}` token (excludes
   * mana AND `{T}`, keeping the outlet arbitrarily repeatable → k=0) and reference a
   * creature/permanent (not an artifact-only outlet).
   *
   * Self-only saccers are rejected (DEC-530 F2): a cost of `Sacrifice this creature`
   * / `Sacrifice this permanent` (or `Sacrifice <own name>`) can sacrifice only the
   * outlet itself, once — not a repeatable outlet for the loop's OTHER creatures
   * (Children of Korlis, Sakura-Tribe Elder, …). A generic `Sacrifice a/another
   * creature|permanent` is required.
   *
   * Conditional or limited outlets are rejected too (plan step 1, row 4): a card with
   * the `once_per_turn` guard, read whatever its provenance (the guard is per card,
   * so a limit on another of its abilities drops the outlet too); a cost that starts
   * with one of FREE_OUTLET_CONDITION_PREFIXES; a cost that names a subtype, a colour
   * or a "with ..." quality; a cost that asks for more than one creature; and a cost
   * that pays life. Each test reads the sacrifice activation's own cost string.
   *
   * Step 1's free-outlet rule: true when freeSacRecords names at least one ability.
   * The loop reads isLoopOutlet, which adds the qualifier checks (plan step 2). */
  freeCreatureSac(): boolean {
    return this.freeSacRecords().length > 0;
  }

  /** The activated records step 1's rule accepts (mirror of free_sac_records). */
  freeSacRecords(): ActivatedRecord[] {
    if (!this.hasFeature('sac_outlet')) return [];
    if (this.rawGuards.includes('once_per_turn')) return []; // at most one sacrifice a turn
    const ownName = (this.name || '').toLowerCase();
    const out: ActivatedRecord[] = [];
    for (const rec of this.activatedRecords) {
      const c = rec.cost;
      if (!c) continue;
      const cl = c.toLowerCase();
      if (!cl.includes('sacrifice')) continue;
      if (c.includes('{')) continue;
      // Self-only sacrifice can fire once on the outlet itself — not a loop outlet.
      if (/sacrifice this (?:creature|permanent)/.test(cl)) continue;
      if (ownName && cl.includes(`sacrifice ${ownName}`)) continue;
      if (freeOutletCostRejected(c)) continue;
      // Require a generic sacrifice of a/another creature or permanent.
      if (
        /sacrifice (?:a|an|another|other|two|three|x|any number of|one or more)\b[^:]*?\b(?:creature|permanent)/.test(
          cl,
        )
      )
        out.push(rec);
    }
    return out;
  }

  /** The records of freeSacRecords whose qualifiers also pass (plan step 2, row 4):
   * the ability can be activated with no game-state condition (a timing restriction
   * alone is accepted), it does not give this permanent to another player, and it is
   * not on a transformed back face. An Aura (its front type line) has none: it leaves
   * with the creature it is attached to, the one the loop sacrifices or exiles each
   * cycle; nor has a card with no front type line, which cannot show it is not an
   * Aura. Mirror of loop_outlet_records. */
  loopOutletRecords(): ActivatedRecord[] {
    const [types] = frontTypes(this.typeLine);
    if (types.size === 0 || types.has('aura')) return []; // an Aura, or no type line to show it is not one
    return this.freeSacRecords().filter(outletQualifiersPass);
  }

  isLoopOutlet(): boolean {
    return this.loopOutletRecords().length > 0;
  }
}

// ─── Verdict container ────────────────────────────────────────────────────────────

class Verdict {
  closes = false;
  template = '';
  k: number | null = null;
  loopClass = '';
  finiteZoneBound: TierBFinding['finiteZoneBound'] = null;
  resultTypes: string[] = [];
  accumulators: string[] = [];
  deficit: TierBDeficit[] = [];
  trace: string[] = [];
  prerequisites: TierBPrerequisites = { minInitialMana: 0, ordering: [], guards: [], note: '' };
  provenance: TierBFinding['provenance'] = {
    members: [],
    ontologyVersion: '',
    extractorVersion: '',
    corpusVersion: '',
    gate: '',
  };
  tierCapped: string | null = null;
  novelEligible = false;
}

// ─── Closure templates ────────────────────────────────────────────────────────────

// ─── Mana amplifier rule (mirror combo_verifier_lib, plan step 1, row 3) ─────────
// Part 1, candidate (selection; the enumerator here, and the Python index builder): a trigger
// "Whenever you tap a permanent for ..." with no further qualifier. A typed subject
// ("a Swamp", "a creature", "a land", "an Island is tapped") limits the trigger to
// permanents the loop's rock is not, and mana_add evidence without such a trigger
// (the Mana Batteries' "then add an additional {B} for each charge counter removed")
// is no per-tap trigger: neither ever counts.
// Part 2, applies-to-rock (pair forming and the template): if the trigger names a
// mana symbol ("for {C}"), the rock's own mana text must show it.

const AMPLIFIER_CANDIDATE_TRIGGER_RE =
  /^\s*whenever you tap a permanent for (?<what>mana|(?:\{[^{}]+\})+)\s*$/i;
/** A mana symbol in KB evidence, whose closing brace the extractor may cut
 * ("Add {C}{C}{C"). */
const EVIDENCE_SYMBOL_RE = /\{([^{}]+)/g;

/** The `what` part ("mana" or the mana symbols) of each candidate trigger. */
function amplifierTriggers(m: MemberModel): string[] {
  const out: string[] = [];
  for (const t of m.triggers) {
    const hit = AMPLIFIER_CANDIDATE_TRIGGER_RE.exec(t.trigger || '');
    if (hit?.groups) out.push(hit.groups.what);
  }
  return out;
}

/** Amplifier rule, part 1 (candidate): a member that adds mana on EVERY tap of a
 * permanent for mana (Forsaken Monument), read from a mana_add feature plus an untyped
 * per-tap trigger. A plain mana rock (no such trigger) taps once and is not an
 * amplifier. Mirror of combo_verifier_lib.is_mana_amplifier_candidate. */
function isManaAmplifierCandidate(m: MemberModel): boolean {
  return m.manaProduced() > 0 && amplifierTriggers(m).length > 0;
}

/** Amplifier rule, part 2 (applies-to-rock): a candidate amplifier adds mana when this
 * rock is tapped. A trigger that names mana symbols ("for {C}") applies only when the
 * rock's own mana text shows each of them (Staff of Compleation's "Add one mana of any
 * color" shows no {C}); a trigger "for mana" applies to any rock. Mirror of
 * combo_verifier_lib.amplifier_applies_to_rock. */
function amplifierAppliesToRock(amp: MemberModel, rock: MemberModel): boolean {
  const rockSymbols = new Set<string>();
  for (const it of [...rock.provides, ...rock.ambient]) {
    if (it.feature !== 'mana_add') continue;
    for (const s of (it.evidence || '').matchAll(EVIDENCE_SYMBOL_RE)) rockSymbols.add(s[1].toUpperCase());
  }
  for (const what of amplifierTriggers(amp)) {
    const named = [...what.matchAll(PIP_RE)].map((s) => s[1].toUpperCase());
    if (named.every((s) => rockSymbols.has(s))) return true;
  }
  return false;
}

/** Colorless when every modelled mana source's evidence names {C}; else 'mana'. */
function colorTag(members: MemberModel[]): string {
  const manaItems: Item[] = [];
  for (const m of members) for (const it of m.provides) if (it.feature === 'mana_add') manaItems.push(it);
  if (manaItems.length > 0 && manaItems.every((it) => (it.evidence || '').includes('{C}'))) {
    return 'colorless';
  }
  return 'mana';
}

function etbResultType(fid: string): string {
  return (
    {
      drain: 'infinite_etb_drain',
      token_create: 'infinite_tokens',
      draw: 'infinite_draw',
      counter_add: 'infinite_counters',
      damage: 'infinite_damage',
    } as Record<string, string>
  )[fid] ?? 'infinite_etb_triggers';
}

/** T1 — self-untapping mana rock + a mana amplifier => infinite mana (k=0). */
function templateUntapMana(members: MemberModel[]): Verdict | null {
  const rocks = members.filter((m) => m.manaProduced() > 0 && m.untapCost() !== null);
  if (rocks.length === 0) return null;
  const v = new Verdict();
  v.template = 'untap_mana';
  const rock = rocks.reduce((a, b) => (b.manaProduced() > a.manaProduced() ? b : a));
  const p = rock.manaProduced();
  const u = rock.untapCost() ?? 0;
  // Plan step 1, row 3: only a candidate amplifier that applies to this rock is
  // counted, and the trace lists only the amplifiers counted.
  const counted = members.filter(
    (m) => m !== rock && isManaAmplifierCandidate(m) && amplifierAppliesToRock(m, rock),
  );
  const amp = counted.reduce((sum, m) => sum + m.manaProduced(), 0);
  const net = p + amp - u;
  v.trace = [`${rock.name}: {T} → add ${p} mana`];
  for (const m of counted) v.trace.push(`${m.name}: +${m.manaProduced()} mana amplifier`);
  v.trace.push(`${rock.name}: pay ${u} → untap ${rock.name}`);
  v.trace.push(`net ${signed(net)} mana per cycle`);
  if (net > 0) {
    v.closes = true;
    v.k = 0;
    v.loopClass = 'infinite';
    v.accumulators = ['mana'];
    v.resultTypes = [`infinite_mana:${colorTag(members)}`];
  } else {
    v.closes = false;
    v.deficit = [
      {
        resource: 'mana',
        shortfall: 1 - net,
        note:
          `loop nets ${signed(net)} mana per iteration; needs a mana amplifier ` +
          `or cheaper untap to reach strict gain`,
      },
    ];
  }
  return v;
}

/** T2/T3 — blink a creature with an ETB payoff (k=0 infinite ETB / mana). */
function templateBlinkValue(members: MemberModel[]): Verdict | null {
  const blinkers = members.filter((m) => m.hasFeature('blink'));
  const etbs = members.filter((m) => m.hasFeature('etb_trigger'));
  if (blinkers.length === 0 || etbs.length === 0) return null;
  const v = new Verdict();
  v.template = 'blink_value';
  const blink = blinkers[0];
  let blinkCost: number | null = null;
  for (const c of blink.activated) {
    const m = parseMana(c);
    if (m !== null) blinkCost = blinkCost === null ? m : Math.min(blinkCost, m);
  }
  // ETB that untaps lands for mana (infinite-mana case).
  for (const e of etbs) {
    if (e.hasFeature('untap_permanent')) {
      const lands = e.featureMagnitude('untap_permanent');
      if (blinkCost !== null && lands > blinkCost) {
        v.closes = true;
        v.template = 'blink_untap_mana';
        v.k = 0;
        v.loopClass = 'infinite';
        v.accumulators = ['mana'];
        v.resultTypes = [`infinite_mana:${colorTag(members)}`];
        v.trace = [
          `${blink.name}: pay ${blinkCost} → blink ${e.name}`,
          `${e.name}: ETB → untap ${lands} land(s)`,
          `net ${signed(lands - blinkCost)} mana per cycle`,
        ];
        return v;
      }
    }
  }
  // Value-payoff case: ETB emits a value economy; blink must be free/neutral.
  let payoff: [MemberModel, string] | null = null;
  for (const e of etbs) {
    for (const fid of ['drain', 'token_create', 'draw', 'counter_add', 'damage']) {
      if (e.hasFeature(fid)) {
        payoff = [e, fid];
        break;
      }
    }
    if (payoff) break;
  }
  if (payoff === null) return null;
  const [e, fid] = payoff;
  const eco = e.featureEconomy(fid);
  v.trace = [
    `${blink.name}: ${blinkCost ? `pay ${blinkCost} → ` : ''}blink ${e.name}`,
    `${e.name}: ETB → ${eco || fid}`,
  ];
  if (blinkCost === 0) {
    v.closes = true;
    v.k = 0;
    v.loopClass = 'infinite';
    v.accumulators = [eco || fid];
    v.resultTypes = [etbResultType(fid)];
    v.trace.push('blink is free → infinite ETB triggers');
  } else if (blinkCost === null) {
    v.closes = false;
    v.loopClass = 'engine';
    v.k = 1;
    v.resultTypes = [etbResultType(fid)];
    v.deficit = [
      {
        resource: 'mana',
        shortfall: null,
        note:
          'blink activation cost is not modelled in the KB; cannot prove ' +
          'closure — surfaced as a Tier-C candidate, not verified',
      },
    ];
  } else {
    v.closes = false;
    v.loopClass = 'engine';
    v.k = 1;
    v.resultTypes = [etbResultType(fid)];
    v.deficit = [
      {
        resource: 'mana',
        shortfall: null,
        note:
          'blink activation cost cannot be soundly attributed from the KB; ' +
          'structure surfaced as a value engine, not a verified loop',
      },
    ];
  }
  return v;
}

/** T4 — aristocrats: sac outlet + recurring fodder + death payoff (never closes). */
function templateSacRecursion(members: MemberModel[]): Verdict | null {
  const outlets = members.filter((m) => m.hasFeature('sac_outlet'));
  const fodder = members.filter((m) => m.hasFeature('sac_fodder'));
  if (outlets.length === 0 || fodder.length === 0) return null;
  const v = new Verdict();
  v.template = 'sac_recursion';
  v.closes = false;
  v.loopClass = 'engine';
  v.k = 1;
  v.resultTypes = ['death_trigger_engine'];
  const payoff = members.filter((m) => m.hasFeature('dies_trigger') || m.hasFeature('drain'));
  v.trace = [
    `${outlets[0].name}: sacrifice ${fodder[0].name}`,
    `${fodder[0].name}: recurs (return cost not modelled in the KB)`,
  ];
  if (payoff.length > 0) {
    const eco = payoff.some((m) => m.hasFeature('drain')) ? 'drain' : 'dies';
    v.trace.push(`${payoff[0].name}: death trigger → ${eco}`);
  }
  v.deficit = [
    {
      resource: 'recurrence',
      shortfall: null,
      note:
        'aristocrats value-engine structure; the fodder\'s return cost and the ' +
        'sac outlet\'s cost are not soundly priceable from the KB, so closure ' +
        'is not verified (QE-2 diagnostic)',
    },
  ];
  return v;
}

// ─── Graveyard-return pair compatibility (plan step 2, row 3) — mirror combo_verifier_lib

const Q_UNKNOWN = 'unknown';

/** True when the qualifiers are missing or any field holds unknown. */
function hasUnknown(q: TBItemQ | null): boolean {
  if (q === null) return true;
  return Object.values(q).some(
    (v) => v === Q_UNKNOWN || (Array.isArray(v) && v.some((x) => x === Q_UNKNOWN)),
  );
}

/** [lower-case card types and subtypes, subtypes as printed] of the front face. */
function frontTypes(typeLine: string): [Set<string>, string[]] {
  const front = (typeLine || '').split('//')[0];
  const dash = front.indexOf('—');
  const main = dash >= 0 ? front.slice(0, dash) : front;
  const subtypes = (dash >= 0 ? front.slice(dash + 1) : '').split(/\s+/).filter(Boolean);
  const words = main.split(/\s+/).filter(Boolean);
  return [new Set([...words, ...subtypes].map((w) => w.toLowerCase())), subtypes];
}

/** P fits R's `returns`: one of P's front-face card types or subtypes is listed, or
 * the list has permanent, or nonland_permanent and P is no land. */
function fitsReturns(returns: TBReanimatorQ['returns'], typeLine: string): boolean {
  const [types] = frontTypes(typeLine);
  if (returns.includes('permanent')) return true;
  if (returns.includes('nonland_permanent') && !types.has('land')) return true;
  return returns.some((r) => r !== 'permanent' && r !== 'nonland_permanent' && types.has(r));
}

/** The zone R's enters trigger takes P from: for a death-return partner, the first of
 * R's from_zones that P can be in when the trigger resolves; for an entry-exile
 * partner, the graveyard (P was sacrificed). null when none fits. Mirror of gr_zone. */
function grZone(R: MemberModel, P: MemberModel): string | null {
  const fromZones: string[] = R.reanimatorQ?.from_zones ?? [];
  if (P.hasFeature('death_return')) {
    const reachable: string[] = P.deathReturnQ?.reachable_zones ?? [];
    return fromZones.find((z) => reachable.includes(z) && z !== Q_UNKNOWN) ?? null;
  }
  return fromZones.includes('graveyard') ? 'graveyard' : null;
}

/** Pair compatibility of a reanimator R and a partner P: closes, guarded or no.
 * Mirror of combo_verifier_lib.gr_compatible (its docstring states each clause). */
function grCompatible(R: MemberModel, P: MemberModel): 'closes' | 'guarded' | 'no' {
  if (P === R) return 'no';
  const bound = R.reanimateBound();
  const rq = R.reanimatorQ;
  if (bound === null || !R.isCreature() || Math.trunc(P.manaValue || 0) > bound) return 'no';
  const pAttach = P.hasFeature('death_return');
  const pExile = P.hasFeature('exile_until_leaves') && P.isCreature();
  if (R.hasFeature('aura_fetch')) {
    // Brotherhood Outcast (both features) is aura-restricted too (DEC-526).
    if (!(pAttach && P.isAura())) return 'no';
  } else if (!(pAttach || pExile)) {
    return 'no';
  }
  if (rq === null || hasUnknown(rq) || rq.life_cost !== 'none' || !fitsReturns(rq.returns, P.typeLine)) {
    return 'no';
  }
  if (pAttach) {
    const dq = P.deathReturnQ;
    if (dq === null || hasUnknown(dq) || dq.return_on !== 'dies' || dq.creature_returns_to !== 'battlefield') {
      return 'no';
    }
  } else {
    const xq = P.exileQ;
    if (xq === null || hasUnknown(xq) || xq.exile_on !== 'enters' || xq.return_on !== 'leaves') return 'no';
    if (xq.exile_subject === 'restricted') {
      const [, rSubtypes] = frontTypes(R.typeLine);
      if (xq.exile_excludes.some((s) => rSubtypes.includes(s))) return 'no';
    } else if (xq.exile_subject !== 'any_creature' && xq.exile_subject !== 'own_creature') {
      return 'no';
    }
  }
  if (grZone(R, P) === null) return 'no';
  const condition = rq.condition;
  const unconditional = condition === 'none' || condition === 'revolt';
  if (condition === 'coven' || (unconditional && R.hasCovenGuard())) return 'guarded';
  return unconditional ? 'closes' : 'no';
}

/** S has a loop outlet that can sacrifice the creature this core sacrifices each
 * cycle: an outlet that asks for an untapped creature does not fit a death-return
 * partner P that returns it tapped. Mirror of outlet_fits(S, R, P), whose clauses
 * read only S and P. */
function outletFits(S: MemberModel, P: MemberModel): boolean {
  const tapped = P.hasFeature('death_return') && P.deathReturnQ?.returns_tapped === true;
  return S.loopOutletRecords().some((rec) => !(tapped && rec.qualifiers?.needs_untapped === true));
}

/** Find a closing graveyard-return core (reanimator R, partner P) among the members
 * with its outlet S, preferring a `closes` pair over a `guarded` (coven) one; S is the
 * first member other than R and P (as in the enumerator) whose loop outlet fits that
 * core. Mirror of
 * combo_verifier_lib._gr_pick_pair. */
function grPickPair(members: MemberModel[]): [MemberModel, MemberModel, boolean, MemberModel] | null {
  const reanimators = members.filter(
    (m) => m.isCreature() && (m.hasFeature('etb_reanimate') || m.hasFeature('aura_fetch')),
  );
  const deathAttach = members.filter((m) => m.hasFeature('death_return'));
  const exileCreatures = members.filter(
    (m) => m.isCreature() && m.hasFeature('exile_until_leaves'),
  );
  const partners = [...deathAttach, ...exileCreatures];
  const outlets = members.filter((m) => m.isLoopOutlet());
  if (reanimators.length === 0 || partners.length === 0 || outlets.length === 0) return null;
  let fallback: [MemberModel, MemberModel, boolean, MemberModel] | null = null;
  for (const R of reanimators) {
    for (const P of partners) {
      const verdict = grCompatible(R, P);
      if (verdict === 'no') continue;
      const S = outlets.find((s) => s !== R && s !== P && outletFits(s, P));
      if (S === undefined) continue;
      if (verdict === 'closes') return [R, P, false, S];
      if (fallback === null) fallback = [R, P, true, S];
    }
  }
  return fallback;
}

/** T5 — death-return reanimator loop ⇒ infinite death triggers (k=0, DEC-526). The
 * core and its outlet come from grPickPair (loop qualifiers, plan step 2); the trace
 * names the zone R takes P from (grZone). Mirror of
 * combo_verifier_lib.template_graveyard_return. */
function templateGraveyardReturn(members: MemberModel[]): Verdict | null {
  const picked = grPickPair(members);
  if (picked === null) return null;
  const [R, P, guarded, S] = picked;
  const zone = grZone(R, P);
  const v = new Verdict();
  v.template = 'graveyard_return';
  const auraRestricted = R.hasFeature('aura_fetch');
  const pExile = P.hasFeature('exile_until_leaves') && !P.hasFeature('death_return');
  const rLine = auraRestricted
    ? `${R.name}: ETB → fetch + attach ${P.name} (Aura) from ${zone}`
    : `${R.name}: ETB → return ${P.name} (mv ≤ ${R.reanimateBound()}) from ${zone}`;
  if (pExile) {
    v.trace = [
      `${P.name}: ETB → exile ${R.name} until ${P.name} leaves`,
      `${S.name}: sacrifice ${P.name} (free)`,
      `${P.name}: dies → leaves-the-battlefield → return ${R.name}`,
      rLine,
      `${P.name}: ETB → re-exile ${R.name}`,
    ];
  } else {
    v.trace = [
      `${S.name}: sacrifice ${R.name} (free)`,
      `${R.name}: dies → ${P.name} returns ${R.name}; ${P.name} → graveyard`,
      rLine,
    ];
  }
  if (guarded) {
    v.closes = false;
    v.loopClass = 'engine';
    v.k = 1;
    v.resultTypes = ['death_trigger_engine'];
    v.trace.push(`${R.name}: reanimation is coven/condition-gated → not guaranteed (abstain)`);
    v.deficit = [
      {
        resource: 'recurrence',
        shortfall: null,
        note:
          `${R.name}'s reanimation is gated by a coven/board-state condition the ` +
          'goldfish model cannot guarantee; structure surfaced as a value engine, ' +
          'not a verified loop (QE-4 abstain)',
      },
    ];
    return v;
  }
  v.closes = true;
  v.k = 0;
  v.loopClass = 'infinite';
  v.accumulators = ['death_triggers'];
  v.resultTypes = ['infinite_death_triggers'];
  v.trace.push(`${S.name}: repeatable free sac ⇒ k=0 infinite death triggers`);
  return v;
}

const TEMPLATES = [
  templateGraveyardReturn,
  templateUntapMana,
  templateBlinkValue,
  templateSacRecursion,
];
const CLOSE_SAFE = new Set(['untap_mana', 'blink_untap_mana', 'graveyard_return']);
/** Novel gate (plan step 1, row 1; mirror combo_verifier_lib.NOVEL_SAFE): the
 * templates that may assert a loop Commander Spellbook does not list. Empty: a closing
 * loop Spellbook does not list is a computed loop, never a verified one. Reopened only
 * after the extractor pass (step 2) and a hand-labelled check that shows no false
 * result. */
const NOVEL_SAFE: ReadonlySet<string> = new Set<string>();

function runTemplates(members: MemberModel[]): Verdict | null {
  for (const tmpl of TEMPLATES) {
    const v = tmpl(members);
    if (v !== null) return v;
  }
  return null;
}

/** +d / -d / +0 (Python f"{net:+d}"). */
function signed(n: number): string {
  return n >= 0 ? `+${n}` : `${n}`;
}

// ─── Prerequisites (PR-3) ─────────────────────────────────────────────────────────

/** Lexicographic-by-input-index permutations, matching Python itertools.permutations
 * so best_order (the first ordering achieving the minimal need) is byte-identical. */
function* permutations<T>(arr: T[]): Generator<T[]> {
  if (arr.length <= 1) {
    yield arr.slice();
    return;
  }
  for (let i = 0; i < arr.length; i += 1) {
    const rest = arr.slice(0, i).concat(arr.slice(i + 1));
    for (const p of permutations(rest)) yield [arr[i], ...p];
  }
}

function computePrerequisites(
  members: MemberModel[],
  commanderOids: Set<string>,
): TierBPrerequisites {
  const actions: [number, string][] = [];
  for (const m of members) {
    const p = m.manaProduced();
    if (p) actions.push([p, `${m.name}: add ${p}`]);
    const uc = m.untapCost();
    if (uc) actions.push([-uc, `${m.name}: untap (pay ${uc})`]);
    for (const c of m.activated) {
      const mc = parseMana(c);
      if (mc && mc > 0 && (c ?? '').trim() !== '{T}') {
        if (uc !== null && mc === uc) continue; // avoid double-counting the untap
        actions.push([-mc, `${m.name}: activate (pay ${mc})`]);
      }
    }
  }

  let minStock = 0;
  let bestOrder: string[] = [];
  if (actions.length > 0) {
    let best: number | null = null;
    const universe = actions.slice(0, 6);
    for (const perm of permutations(universe)) {
      let bal = 0;
      let worst = 0;
      for (const [delta] of perm) {
        bal += delta;
        worst = Math.min(worst, bal);
      }
      const need = -worst;
      if (best === null || need < best) {
        best = need;
        bestOrder = perm.map(([, lbl]) => lbl);
      }
    }
    // `|| 0` collapses JS negative zero (‑worst when worst===0) to +0, so the
    // serialized minInitialMana matches Python's int 0 byte-for-byte.
    minStock = (best ?? 0) || 0;
  }

  const guards: string[] = [];
  const seen = new Set<string>();
  for (const m of members) {
    for (const g of m.guards) {
      if (g && !seen.has(g)) {
        seen.add(g);
        guards.push(g);
      }
    }
  }
  if (members.some((m) => commanderOids.has(m.oracleId)) && !seen.has('command_zone')) {
    seen.add('command_zone');
    guards.push('command_zone');
  }
  return {
    minInitialMana: minStock,
    ordering: bestOrder,
    guards: guards.slice().sort(),
    note:
      "Correct under Laço's model; may be incomplete in comprehensive-rules edge cases (PR-5).",
  };
}

// ─── Provenance chain (DB-6) ──────────────────────────────────────────────────────

interface Versions {
  ontologyVersion: string;
  extractorVersion: string;
  corpusVersion: string;
}

function provenanceChain(members: MemberModel[], versions: Versions): TierBFinding['provenance'] {
  // KB versions are uniform across the corpus (asserted at index build), so the
  // dedupe Python performs collapses to the single meta version.
  return {
    members: members.map((m) => ({ name: m.name, oracleId: m.oracleId })),
    ontologyVersion: versions.ontologyVersion,
    extractorVersion: versions.extractorVersion,
    corpusVersion: versions.corpusVersion,
    gate: 'deterministic|human-reviewed only (combo_kb_lib.TIER_B_PROVENANCES)',
  };
}

function deriveFiniteBound(members: MemberModel[]): TierBFinding['finiteZoneBound'] {
  for (const m of members) {
    if (m.hasFeature('self_mill')) {
      const per = m.featureMagnitude('self_mill') || 1;
      return {
        zone: 'library',
        perIteration: per,
        bound: Math.floor(DEFAULT_LIBRARY_SIZE / per),
        note: `self-mills ~${per}/iteration; bounded by a ~${DEFAULT_LIBRARY_SIZE}-card library`,
      };
    }
  }
  return null;
}

// ─── Top-level verification (mirror verify_candidate) ─────────────────────────────

interface Member {
  oracleId: string;
  rec: TBRecord;
}

function verifyCandidate(
  entries: Member[],
  inCurated: boolean,
  commanderOids: Set<string>,
  versions: Versions,
): Verdict | null {
  if (entries.length === 0 || entries.length > MAX_CYCLE_PIECES + 8) return null;
  // Sort members by oracle_id (N4 / DB-5) so presentation is order-stable.
  const sorted = [...entries].sort((a, b) => (a.oracleId < b.oracleId ? -1 : a.oracleId > b.oracleId ? 1 : 0));
  const members = sorted.map((e) => new MemberModel(e.oracleId, e.rec, true));

  let verdict = runTemplates(members);

  // Provenance-gate capping (plan 6b). If the gated analysis does not close but the
  // same structure WOULD close using dropped llm/community items, cap at Tier C.
  const cappedFields = [...new Set(members.flatMap((m) => [...m.tierBCapped]))].sort();
  if (cappedFields.length > 0 && (verdict === null || !verdict.closes)) {
    const ungated = sorted.map((e) => new MemberModel(e.oracleId, e.rec, false));
    const uv = runTemplates(ungated);
    if (uv !== null && uv.closes) {
      uv.closes = false;
      uv.tierCapped =
        'capped at Tier C: loop-relevant field(s) ' +
        cappedFields.join(', ') +
        ' came from LLM/community classification, not deterministic or ' +
        'human-reviewed extraction (plan decision 6b provenance gate); ' +
        'would close under the model once a human reviews the entry (KB-7)';
      verdict = uv;
    }
  }

  if (verdict === null) return null;

  // SOUNDNESS BACKSTOP (QE-4). Only CLOSE_SAFE templates may assert a closed loop;
  // downgrade any other "closes" to a k>0 value engine.
  if (verdict.closes && !CLOSE_SAFE.has(verdict.template)) {
    verdict.closes = false;
    verdict.loopClass = 'engine';
    if (verdict.k === null || verdict.k === 0) verdict.k = 1;
    if (verdict.deficit.length === 0) {
      verdict.deficit = [
        {
          resource: 'recurrence',
          shortfall: null,
          note:
            'structure present but closure is not soundly derivable from ' +
            'the coarse KB features; surfaced as a value engine, not a ' +
            'verified loop',
        },
      ];
    }
  }

  verdict.prerequisites = computePrerequisites(members, commanderOids);
  verdict.provenance = provenanceChain(members, versions);

  if ((verdict.loopClass === 'infinite' || verdict.loopClass === 'engine') && verdict.finiteZoneBound === null) {
    verdict.finiteZoneBound = deriveFiniteBound(members);
  }

  verdict.novelEligible =
    verdict.closes &&
    !inCurated &&
    verdict.tierCapped === null &&
    verdict.loopClass === 'infinite' &&
    verdict.accumulators.length > 0 &&
    verdict.deficit.length === 0 &&
    NOVEL_SAFE.has(verdict.template);
  return verdict;
}

// ─── Candidate enumeration (mirror enumerate_verification_candidates) ─────────────

const ENUM_BUDGET = 4000;

function enumerateVerificationCandidates(deck: Member[], budget = ENUM_BUDGET): Member[][] {
  const ent = [...deck].sort((a, b) => (a.oracleId < b.oracleId ? -1 : a.oracleId > b.oracleId ? 1 : 0));
  const models = ent.map((e) => ({ e, m: new MemberModel(e.oracleId, e.rec, true) }));
  const gated = (pred: (m: MemberModel) => boolean) => models.filter(({ m }) => pred(m)).map(({ e }) => e);

  const untapperModels = models.filter(({ m }) => m.manaProduced() > 0 && m.untapCost() !== null);
  const untappers = untapperModels.map(({ e }) => e);
  const amplifierModels = models.filter(({ m }) => isManaAmplifierCandidate(m));
  const blinkers = gated((m) => m.hasFeature('blink'));
  const etbs = gated((m) => m.hasFeature('etb_trigger'));
  const outlets = gated((m) => m.hasFeature('sac_outlet'));
  const fodders = gated((m) => m.hasFeature('sac_fodder'));
  const payoffs = gated((m) => m.hasFeature('dies_trigger') || m.hasFeature('drain'));
  const modelOf = new Map<Member, MemberModel>(models.map(({ e, m }) => [e, m]));
  // graveyard-return loop seeds (DEC-526)
  const grReanimators = gated(
    (m) => m.isCreature() && (m.hasFeature('etb_reanimate') || m.hasFeature('aura_fetch')),
  );
  const grPartners = gated(
    (m) => m.hasFeature('death_return') || (m.isCreature() && m.hasFeature('exile_until_leaves')),
  );
  const grFreeSacs = gated((m) => m.isLoopOutlet());

  const seen = new Set<string>();
  const out: Member[][] = [];
  const key = (group: Member[]) =>
    [...new Set(group.map((g) => g.oracleId))].sort().join('|');
  const add = (group: Member[]): boolean => {
    const k = key(group);
    if (k.length < 1 || seen.has(k)) return true;
    seen.add(k);
    out.push(group);
    return out.length < budget;
  };

  // untap-mana: rock × amplifier pairs; rock singleton when no amplifier applies to it.
  for (const { e: r, m: rm } of untapperModels) {
    const amps = amplifierModels
      .filter(({ e: a, m: am }) => a !== r && amplifierAppliesToRock(am, rm))
      .map(({ e }) => e);
    if (amps.length === 0) add([r]);
    for (const a of amps) if (!add([r, a])) return out;
  }
  // blink + ETB (+ payoff / untapper as third)
  for (const b of blinkers) {
    for (const e of etbs) {
      if (e === b) continue;
      if (!add([b, e])) return out;
      for (const p of [...payoffs, ...untappers]) {
        if (p === b || p === e) continue;
        if (!add([b, e, p])) return out;
      }
    }
  }
  // sac outlet + fodder (+ death payoff)
  for (const o of outlets) {
    for (const f of fodders) {
      if (f === o) continue;
      if (!add([o, f])) return out;
      for (const p of payoffs) {
        if (p === o || p === f) continue;
        if (!add([o, f, p])) return out;
      }
    }
  }
  // graveyard-return triples [R, P, S] (DEC-526). One triple per (reanimator,
  // partner) pair grCompatible does not refuse, with the first free loop outlet
  // (smallest oracleId, neither R nor P) that fits that core (plan step 2, row 4): one
  // finding per core. templateGraveyardReturn re-derives the same S.
  if (grReanimators.length > 0 && grPartners.length > 0 && grFreeSacs.length > 0) {
    for (const reE of grReanimators) {
      const R = modelOf.get(reE);
      if (R === undefined) continue;
      for (const pE of grPartners) {
        if (pE === reE) continue;
        const P = modelOf.get(pE);
        if (P === undefined || grCompatible(R, P) === 'no') continue;
        const sE = grFreeSacs.find((s) => {
          const Sm = modelOf.get(s);
          return s !== reE && s !== pE && Sm !== undefined && outletFits(Sm, P);
        });
        if (sE === undefined) continue;
        if (!add([reE, pE, sE])) return out;
      }
    }
  }
  return out;
}

// ─── Bucketing (mirror build_tier_b_candidates.bucket_disposition) ───────────────

/** The disposition of one verdict (plan step 1, row 5): a closed set. `suppressed` is
 * a closing loop that strictly contains a smaller closing loop (the same loop plus
 * bystanders), which is not shown and not counted. Mirror of
 * build_tier_b_candidates.Disposition. */
export type Disposition = 'corroborated' | 'novel' | 'engine' | 'capped' | 'abstention' | 'suppressed';

/** Where one verdict goes. `listed`: Commander Spellbook lists the group as a combo;
 * `minimal`: no smaller closing loop lies inside it; `concreteDeficit`: the deficit
 * vector has a numeric shortfall (null is a KB-gap: cost unmodelled);
 * `novelEligible`: the verdict clears the novel gate (NOVEL_SAFE), the one place that
 * decides whether an unlisted closing loop may be filed as novel.
 *
 * A listed group the model does not close is an abstention, never an engine, once the
 * verdict is uncapped (a capped verdict is filed as capped first) (owner decision 2,
 * 2026-12-10): the listed combo is the better authority, so the model's
 * deficit is not shown. A closing loop Spellbook does not list is novel when it clears
 * the novel gate, else an engine (a computed loop); the gate is closed, so it is always
 * an engine. Mirror of build_tier_b_candidates.bucket_disposition. */
export function bucketDisposition(v: {
  closes: boolean;
  listed: boolean;
  minimal: boolean;
  capped: boolean;
  concreteDeficit: boolean;
  novelEligible: boolean;
}): Disposition {
  if (v.capped) return 'capped';
  if (v.closes) {
    if (!v.minimal) return 'suppressed';
    if (v.listed) return 'corroborated';
    return v.novelEligible ? 'novel' : 'engine';
  }
  if (v.listed) return 'abstention';
  return v.concreteDeficit ? 'engine' : 'abstention';
}

// ─── Deck driver (mirror build_tier_b_candidates.build_deck, paste mode) ──────────

export interface TierBVerifyResult {
  counts: TierBCounts;
  corroborated: TierBFinding[];
  novel: TierBFinding[];
  engines: TierBFinding[];
  capped: TierBFinding[];
  /** DC-5 enumeration budget hit (disclosed, never silent). */
  enumBudgetHit: boolean;
  /** True once the verifier ran (index loaded); false ⇒ index unavailable. */
  available: boolean;
}

const EMPTY_RESULT: TierBVerifyResult = {
  counts: {
    verifiedCorroborated: 0,
    verifiedNovel: 0,
    engines: 0,
    capped: 0,
    candidatesConsidered: 0,
    curatedPresent: 0,
    kbGapAbstentions: 0,
  },
  corroborated: [],
  novel: [],
  engines: [],
  capped: [],
  enumBudgetHit: false,
  available: false,
};

function render(v: Verdict, inCurated: boolean): TierBFinding {
  return {
    cards: v.provenance.members.map((m) => m.name).slice().sort(),
    closes: v.closes,
    template: v.template,
    loopClass: v.loopClass,
    k: v.k,
    resultTypes: v.resultTypes,
    finiteZoneBound: v.finiteZoneBound,
    trace: v.trace,
    deficit: v.deficit,
    prerequisites: v.prerequisites,
    provenance: v.provenance,
    tierCapped: v.tierCapped,
    corroboration: inCurated,
  };
}

function cmpCards(a: string[], b: string[]): number {
  const n = Math.min(a.length, b.length);
  for (let i = 0; i < n; i += 1) {
    if (a[i] < b[i]) return -1;
    if (a[i] > b[i]) return 1;
  }
  return a.length - b.length;
}

export interface VerifyDeckOptions {
  /** Card-name sets of curated combos present in the deck (Tier-A included[]),
   * used to mark corroboration (DB-7). */
  curatedCardSets?: string[][];
  /** Commander name(s) for the IN-4 command-zone guard. */
  commanderNames?: string[];
}

/** Verify a pasted decklist for Tier-B loops. Mirror of build_deck (paste mode: no
 * EDHREC crowd prior, no ranking scalar shipped). Resolves names against the
 * committed tier-b-index; enumerates + curated groups; verifies; suppresses
 * non-minimal supersets; buckets each verdict by bucketDisposition. */
export function verifyDeck(
  names: string[],
  index: TierBIndex | null,
  opts: VerifyDeckOptions = {},
): TierBVerifyResult {
  if (!index) return { ...EMPTY_RESULT };
  const versions: Versions = {
    ontologyVersion: index.meta.ontologyVersion,
    extractorVersion: index.meta.extractorVersion,
    corpusVersion: index.meta.corpusVersion,
  };
  const resolveOid = (raw: string): string | undefined => {
    for (const k of nameKeys(raw)) {
      const hit = index.names[k];
      if (hit !== undefined) return hit;
    }
    return undefined;
  };
  // Resolve decklist → records (deduped by oracle_id). Every index record is a full
  // loop-relevant projection (seeds + bystanders); the enumerator gates seeds by
  // feature, so a bystander never forms a fresh group but does resolve inside a
  // curated group — matching build_deck's KB-wide by_oid.
  const byOid = new Map<string, Member>();
  for (const raw of names) {
    const oid = resolveOid(raw);
    if (oid === undefined || byOid.has(oid) || !index.cards[oid]) continue;
    byOid.set(oid, { oracleId: oid, rec: index.cards[oid] });
  }
  const deckEntries = [...byOid.values()];

  // Commander oids (IN-4 command-zone guard).
  const commanderOids = new Set<string>();
  for (const cname of opts.commanderNames ?? []) {
    for (const face of String(cname).split('//')) {
      const oid = resolveOid(face.trim());
      if (oid !== undefined) commanderOids.add(oid);
    }
  }

  // Curated keys: a curated combo present in the deck whose members ALL resolve to
  // member records (an unresolved member can't be verified — skip, conservative).
  const curated = new Set<string>();
  for (const cardSet of opts.curatedCardSets ?? []) {
    const oids: string[] = [];
    let ok = true;
    for (const card of cardSet) {
      const oid = resolveOid(card);
      if (oid === undefined || !byOid.has(oid)) {
        ok = false;
        break;
      }
      oids.push(oid);
    }
    if (ok && oids.length >= 2 && oids.length <= MAX_CYCLE_PIECES + 8) {
      curated.add([...new Set(oids)].sort().join('|'));
    }
  }

  // Candidate groups: curated member sets first, then feature-gated enumeration.
  const groups: Member[][] = [];
  const seen = new Set<string>();
  for (const ck of curated) {
    const grp = ck.split('|').map((o) => byOid.get(o)).filter((x): x is Member => x !== undefined);
    if (grp.length === ck.split('|').length) {
      groups.push(grp);
      seen.add(ck);
    }
  }
  const enumGroups = enumerateVerificationCandidates(deckEntries);
  const enumBudgetHit = enumGroups.length >= ENUM_BUDGET;
  for (const grp of enumGroups) {
    const k = [...new Set(grp.map((g) => g.oracleId))].sort().join('|');
    if (!seen.has(k)) {
      seen.add(k);
      groups.push(grp);
    }
  }

  interface Rec {
    v: Verdict;
    finding: TierBFinding;
    key: string;
    keySet: Set<string>;
  }
  const verdicts: Rec[] = [];
  let kbGapAbstentions = 0;
  for (const grp of groups) {
    const keySet = new Set(grp.map((g) => g.oracleId));
    const key = [...keySet].sort().join('|');
    const v = verifyCandidate(grp, curated.has(key), commanderOids, versions);
    if (v === null) continue;
    verdicts.push({ v, finding: render(v, curated.has(key)), key, keySet });
  }

  // Superset suppression: drop a closing loop that strictly contains a smaller one.
  const closingKeys = verdicts
    .filter((r) => r.v.closes)
    .map((r) => r.keySet)
    .sort((a, b) => a.size - b.size);
  const minimal: Set<string>[] = [];
  const isStrictSubset = (a: Set<string>, b: Set<string>) =>
    a.size < b.size && [...a].every((x) => b.has(x));
  for (const k of closingKeys) {
    if (!minimal.some((m) => isStrictSubset(m, k))) minimal.push(k);
  }
  const minimalSet = new Set(minimal.map((s) => [...s].sort().join('|')));

  const buckets: Record<'verifiedCorroborated' | 'verifiedNovel' | 'engines' | 'capped', TierBFinding[]> = {
    verifiedCorroborated: [],
    verifiedNovel: [],
    engines: [],
    capped: [],
  };
  const bucketOf: Record<Exclude<Disposition, 'abstention' | 'suppressed'>, keyof typeof buckets> = {
    corroborated: 'verifiedCorroborated',
    novel: 'verifiedNovel',
    engine: 'engines',
    capped: 'capped',
  };
  for (const r of verdicts) {
    const disposition = bucketDisposition({
      closes: r.v.closes,
      listed: curated.has(r.key),
      minimal: minimalSet.has(r.key),
      capped: !!r.v.tierCapped,
      concreteDeficit: r.v.deficit.some((d) => d.shortfall !== null),
      novelEligible: r.v.novelEligible,
    });
    if (disposition === 'abstention') kbGapAbstentions += 1;
    else if (disposition !== 'suppressed') buckets[bucketOf[disposition]].push(r.finding);
  }

  // Order by cards only (paste mode ships no rank scalar; ordering is display-only).
  for (const b of Object.values(buckets)) b.sort((a, c) => cmpCards(a.cards, c.cards));

  return {
    counts: {
      verifiedCorroborated: buckets.verifiedCorroborated.length,
      verifiedNovel: buckets.verifiedNovel.length,
      engines: buckets.engines.length,
      capped: buckets.capped.length,
      candidatesConsidered: groups.length,
      curatedPresent: curated.size,
      kbGapAbstentions,
    },
    corroborated: buckets.verifiedCorroborated,
    novel: buckets.verifiedNovel,
    engines: buckets.engines,
    capped: buckets.capped,
    enumBudgetHit,
    available: true,
  };
}
