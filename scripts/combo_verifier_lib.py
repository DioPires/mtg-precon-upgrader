#!/usr/bin/env python3
"""Tier-B loop verifier — DEC-501 (DEC-476 Phase 3).

The deterministic (DB-5) closure checker for the Combo Lab. Given a small
candidate loop (2-3 cycle pieces + any number of ambient modifiers, DB-3), it
decides whether the members form a *closed loop* under the semantic model of PRD
6.1-6.5, classifies the verified loop by the pair (k, finite-zone bound) recorded
in the plan clarification, computes the deficit vector on failure (6.6 / DB-4),
computes Tier-B prerequisites with ordering optimization + command-zone guards
(PR-3 / IN-4), maps result types (RT-1), and records the full provenance chain
(DB-6 / TX-1) so any verdict audits back to the KB entries it consumed.

Soundness is the invariant, not recall. The worst failure class is a false
Tier-B positive (QE-4.1): the verifier must never label a loop "verified" that
does not close under the model. Two mechanisms enforce this:

  1. **Provenance gate (plan decision 6b, ENFORCED).** The verifier consumes only
     ``combo_kb_lib.tier_b_view`` items — deterministic or human-reviewed. If a
     member's loop-relevant item was produced by the LLM classifier (or a
     community tag), the candidate is *capped at Tier C* with a recorded reason;
     it never yields a Tier-B verdict until a human reviews the entry (KB-7).

  2. **Corroboration vs. novel split (DB-7 / DC-6).** A loop already in the
     curated corpus is reported at Tier A; the verifier's verdict is recorded as
     *corroboration* and can never inflate the tier — so corroboration is the
     safe path and is exactly what QE-1b measures. A loop NOT in the corpus that
     the verifier would call verified is a *novel* Tier-B finding; DC-6 says novel
     infinite discovery is rare, so the novel gate is stricter still (no
     unresolved cost anywhere in the cycle, strict resource gain, proven
     recurrence). ``verify_candidate`` returns both the raw closure result and the
     novel-eligibility flag; callers decide presentation. Since Combo Lab step 1
     (2026-12-10) the novel gate ``NOVEL_SAFE`` is empty: no loop is novel-eligible.

Everything here is pure computation over the cached KB (NF-1: no generative call
on the query path). The TS mirror ``web/src/lib/comboVerify.ts`` (DEC-516) re-
implements the same closure rules + the build_tier_b_candidates.build_deck driver
for paste mode, over the committed ``data/combo-kb/tier-b-index.json``
(scripts/build_tier_b_index.py — the loop-relevant raw KB projection the lean
feature index drops). ``web/src/lib/comboVerify.test.ts`` pins byte-parity of the
verdicts against every fleet deck's committed ``tier-b-loops.json`` output.

DEC-476 Phase 3 (DEC-501) + Phase 4 (DEC-516). See docs/combo-verifier.md for the
closure model and the per-template soundness arguments.
"""

from __future__ import annotations

import glob
import itertools
import json
import os
import re
from typing import Optional

import combo_kb_lib as KB
import combo_synergy_lib as SYN

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENTRIES_DIR = os.path.join(ROOT, "data", "combo-kb", "entries")


def load_raw_kb_index(entries_dir: str = ENTRIES_DIR) -> tuple[dict[str, dict], dict[str, str]]:
    """Load the FULL raw KB entries the verifier needs (events_emitted, costs,
    per-item provenance — none of which survive the synergy layer's lean
    projection). Returns (oracle_id → raw entry, normalized name key → oracle_id),
    keyed by ``combo_synergy_lib.build_name_to_oid``: full names first (DEC-553),
    then front faces, then each other DFC/split face only one KB card has."""
    by_oid: dict[str, dict] = {}
    ordered: list[tuple[str, str]] = []
    for shard in sorted(glob.glob(os.path.join(entries_dir, "*.json"))):
        for e in json.load(open(shard)):
            oid = e.get("oracle_id")
            if not oid:
                continue
            by_oid[oid] = e
            ordered.append((oid, e.get("name", "")))
    return by_oid, SYN.build_name_to_oid(ordered)

# ─── Closure-model constants ─────────────────────────────────────────────────────
# The verifier scope (DB-3): 2-3 cycle pieces + any number of ambient modifiers.
MAX_CYCLE_PIECES = 3

# Finite zones (PRD 6.1 / ontology). A loop that net-consumes one of these without
# replenishing is *bounded*, not infinite (6.5.4). The bound is derived from the
# zone's typical Commander size when the per-iteration consumption is known.
FINITE_ZONES = ("library", "graveyard", "exile")
# A 99-card singleton library is the canonical finite bound source; the graveyard
# and exile bounds are loop-state-dependent and reported as "derivable" only when
# the per-iteration consumption is a known constant.
DEFAULT_LIBRARY_SIZE = 99

_PIP_RE = re.compile(r"\{([^}]+)\}")
_GENERIC_RE = re.compile(r"^\d+$")
_COLOR_PIPS = set("WUBRG")


# ─── Mana / cost parsing (deterministic) ─────────────────────────────────────────
_HYBRID = frozenset(
    {"W/U", "W/B", "U/B", "U/R", "B/R", "B/G", "R/G", "R/W", "G/W", "G/U",
     "2/W", "2/U", "2/B", "2/R", "2/G"}
)


def parse_mana(cost: str) -> Optional[int]:
    """The mana value of a cost string IFF the cost is *purely mana*; otherwise
    None.

    Soundness (QE-4): a cost with ANY non-mana component — a tap ({T}), an untap
    ({Q}), a sacrifice/discard/life-payment (textual), or an unpriceable amount
    ({X}, Phyrexian) — returns None, because the verifier must never treat such a
    cost as "free mana" and thereby fabricate a closed loop. Only "{3}", "{1}{B}",
    "{C}{C}" and the like return an integer. This is deliberately strict: the two
    false positives it exists to prevent are a tap-gated blink priced as 0 and a
    target-untapper's "{G}{T}" priced as 1.
    """
    if not cost:
        return None
    pips = _PIP_RE.findall(cost)
    # Any text remaining after removing the mana pips is a non-mana cost component.
    residue = _PIP_RE.sub("", cost)
    if residue.strip(" ,.:"):
        return None
    if not pips:
        return None
    total = 0
    for p in pips:
        pu = p.upper()
        if _GENERIC_RE.match(pu):
            total += int(pu)
        elif pu in _COLOR_PIPS or pu == "C":
            total += 1
        elif pu in _HYBRID:
            total += 2 if pu.startswith("2/") else 1
        else:
            return None  # {T}, {Q}, {X}, Phyrexian, energy, snow — not pure mana
    return total


def mana_add_pips(cost: str) -> Optional[int]:
    """Colorless/colored pip count produced by an 'Add {…}' clause (magnitude
    fallback). We prefer the KB ``magnitude`` (already a deterministic pip count);
    this is only used when a raw cost string must be re-priced."""
    return parse_mana(cost)


# ─── Free sacrifice outlet: cost conditions (plan step 1, row 4) ────────────────
# Ability words that make a sacrifice cost conditional: Threshold and Delirium on the
# graveyard, Corrupted on an opponent's poison counters, Boast on this creature having
# attacked this turn (and once each turn). A closed list: a condition word not on it
# is missed until the extractor captures conditions as fields. Flavour words (Elder
# Arthur Maxson's "Blind Betrayal") are no condition and stay accepted.
FREE_OUTLET_CONDITION_PREFIXES = ("threshold", "delirium", "corrupted", "boast")

_OUTLET_PREFIX_RE = re.compile(
    r"^\s*(?:" + "|".join(FREE_OUTLET_CONDITION_PREFIXES) + r")\b", re.IGNORECASE
)
# "Sacrifice two creatures", "Sacrifice three other creatures": more than one a time.
_OUTLET_MANY_RE = re.compile(
    r"\bsacrifice (?:two|three|four|five|six|seven|eight|nine|ten|[2-9]|\d{2,})\b",
    re.IGNORECASE,
)
# A colour: "Sacrifice a white creature" (Heroism).
_OUTLET_COLOUR_RE = re.compile(
    r"\b(?:non-?)?(?:white|blue|black|red|green)\b", re.IGNORECASE
)
# A "with ..." quality: "Sacrifice a creature with defender" (Towering Titan).
_OUTLET_QUALITY_RE = re.compile(r"\b(?:creatures?|permanents?) with\b", re.IGNORECASE)
# A subtype: a capitalised word after "Sacrifice" ("Sacrifice an Atog creature").
_OUTLET_SUBTYPE_RE = re.compile(r"\b[A-Z]")
# A life payment in the cost itself: "Pay 1 life, Sacrifice another creature".
_OUTLET_LIFE_RE = re.compile(r"\bpay \S+ life\b", re.IGNORECASE)


def _free_outlet_cost_rejected(cost: str) -> bool:
    """True when this sacrifice activation's cost string carries a condition prefix,
    a subtype, colour or "with ..." quality, more than one creature, or a life
    payment (plan step 1, row 4). Reads the cost string only, never effect text."""
    at = cost.lower().find("sacrifice")
    obj = cost[at + len("sacrifice"):] if at >= 0 else ""  # what the cost sacrifices
    return bool(
        _OUTLET_PREFIX_RE.search(cost)
        or _OUTLET_MANY_RE.search(cost)
        or _OUTLET_COLOUR_RE.search(obj)
        or _OUTLET_QUALITY_RE.search(obj)
        or _OUTLET_SUBTYPE_RE.search(obj)
        or _OUTLET_LIFE_RE.search(cost)
    )


def _outlet_qualifiers_pass(rec: dict) -> bool:
    """Plan step 2, row 4: the qualifier checks on top of step 1's cost checks."""
    q = rec.get("qualifiers") or {}
    return (
        q.get("activation_condition") in ("none", "timing")
        and q.get("transfers_control") is False
        and q.get("needs_untapped") in (True, False)
        and q.get("face") in ("front", "back_modal")
    )


# The graveyard-return qualifier roles and the features whose gated items carry
# each (plan step 2, row 1): what MemberModel reads, and what the fixture check
# in tests/test_combo_verifier.py compares.
QUALIFIER_ROLE_FEATURES = {
    "reanimator": ("etb_reanimate", "aura_fetch"),
    "death_return": ("death_return",),
    "exile_until_leaves": ("exile_until_leaves",),
}


# ─── Feature model over a tier_b_view'd entry ────────────────────────────────────
class MemberModel:
    """The loop-relevant projection of one KB entry, AFTER the provenance gate.

    Only deterministic / human-reviewed items survive (``tier_b_view``); the set
    of fields the gate *capped* (dropped llm/community items from) is retained so a
    caller can explain why a candidate could not reach Tier B."""

    def __init__(self, entry: dict, gate: bool = True):
        # gate=True applies the Tier-B provenance gate (deterministic/human only);
        # gate=False keeps every item — used only to detect a would-be-Tier-B loop
        # that the gate demotes to Tier C, so the cap can be reported (not to verify).
        view = KB.tier_b_view(entry) if gate else entry
        self.gated = gate
        self.oracle_id: str = entry.get("oracle_id", "")
        self.name: str = entry.get("name", "")
        self.type_line: str = entry.get("type_line", "") or ""
        self.color_identity = list(entry.get("color_identity", []) or [])
        self.tier_b_capped = set(KB.tier_b_view(entry).get("tier_b_capped", []))
        self.ontology_version = entry.get("ontology_version")
        self.extractor_version = entry.get("extractor_version")
        self.corpus_version = entry.get("corpus_version")

        self.provides = view.get("provides") or []
        self.wants = view.get("wants") or []
        self.ambient = view.get("ambient") or []
        self.triggers = view.get("triggers") or []
        self.guards = [g.get("guard") for g in (view.get("guards") or [])]
        # Guards read gate-blind (plan step 1, row 4): a guard only ever withholds a
        # loop, so an llm-sourced once_per_turn still stops a free outlet. Dropping it
        # with the gate would be the unsafe direction.
        self.raw_guards = [g.get("guard") for g in (entry.get("guards") or [])]
        self.events_emitted = list(entry.get("events_emitted") or [])  # structural
        # Self-untap scope (N1, QE-4). A card whose untap is directed at ANOTHER
        # permanent (Voltaic Key/Construct, Kiora's Follower, Vizier of Tumbling
        # Sands) is NOT a self-untapping rock and must never seed the untap_mana
        # loop. The deterministic signal is an ``untap_permanent`` feature (economy
        # ``untap``, evidence "Untap target/another …"). Read from the RAW entry —
        # like events_emitted — so an LLM-dropped untap_permanent can never make a
        # target-untapper look self-scoped (a target-untapper is the unsafe
        # direction, so the structural check must be provenance-blind here).
        raw_items = (
            (entry.get("provides") or [])
            + (entry.get("wants") or [])
            + (entry.get("ambient") or [])
        )
        self.untaps_other = any(
            it.get("feature") == "untap_permanent"
            or re.search(r"untap\b.*\b(target|another)\b", it.get("evidence") or "", re.I)
            for it in raw_items
        )
        costs = view.get("costs") or {}
        self.mana_cost = costs.get("mana_cost")
        self.mana_value = costs.get("mana_value")
        # One record per activated ability (KB det-1.1.0): two abilities with the
        # same cost prefix are two records, read separately by the outlet rule.
        self.activated_records: list[dict] = list(costs.get("activated") or [])
        # The cost strings, each distinct cost once in KB order: what every reader
        # that prices costs reads (untap_cost, blink cost, prerequisites), as before.
        self.activated: list = []
        seen_costs: set = set()
        for rec in self.activated_records:
            cost = rec.get("cost")
            key = cost.lower() if isinstance(cost, str) else cost
            if key not in seen_costs:
                seen_costs.add(key)
                self.activated.append(cost)
        # Loop qualifiers (plan step 2, row 1) of the gated graveyard-return items;
        # None when the card has no such item or the item carries none.
        self.reanimator_q = self._role_qualifiers(QUALIFIER_ROLE_FEATURES["reanimator"])
        self.death_return_q = self._role_qualifiers(QUALIFIER_ROLE_FEATURES["death_return"])
        self.exile_q = self._role_qualifiers(QUALIFIER_ROLE_FEATURES["exile_until_leaves"])

    def _role_qualifiers(self, features: tuple) -> Optional[dict]:
        for it in self.provides + self.wants + self.ambient:
            if it.get("feature") in features:
                return it.get("qualifiers")
        return None

    # -- feature helpers -----------------------------------------------------------
    def has_feature(self, fid: str) -> bool:
        return any(
            it.get("feature") == fid
            for it in (self.provides + self.wants + self.ambient)
        )

    def feature_magnitude(self, fid: str) -> int:
        best = 0
        for it in self.provides + self.wants + self.ambient:
            if it.get("feature") == fid:
                best = max(best, int(it.get("magnitude", 1) or 1))
        return best

    def feature_economy(self, fid: str) -> str:
        for it in self.provides + self.wants + self.ambient:
            if it.get("feature") == fid:
                return it.get("economy", "")
        return ""

    def mana_produced(self) -> int:
        """Best (max) single mana_add magnitude on this card — the mana it makes per
        activation of its mana ability."""
        return self.feature_magnitude("mana_add")

    def untap_cost(self) -> Optional[int]:
        """Generic-mana cost of a *self-untap* activated ability, or None if the
        card does not self-untap or the untap cost cannot be soundly attributed.

        Soundness (N1 / QE-4). Two guards keep this from fabricating a self-untap:

          1. **Self-scope.** A card that untaps another permanent (``untaps_other``)
             is excluded outright — its ``untap`` event is a target-untap, not the
             intrinsic recurrence the untap_mana template requires.
          2. **Cost attribution.** We do NOT take the min pure-mana activated cost
             blindly — an unrelated priced ability would understate ``u`` (the
             unsafe direction) and could fabricate closure. The KB does not link an
             activated cost to the untap effect, so we can only attribute the untap
             cost when the card has exactly ONE priced (non-{T}) activated cost; on
             a self-untapper that lone priced ability IS the untap. With two or more
             distinct priced costs the attribution is ambiguous → abstain (None),
             mirroring the blink_value abstain posture (see template_blink_value).
        """
        if "untap" not in self.events_emitted:
            return None
        if self.untaps_other:
            return None  # target-untap, not a self-untapping rock (N1 self-scope)
        priced = set()
        for c in self.activated:
            if c is None or c.strip() == "{T}":
                continue  # the tap-for-mana ability, not a priced untap
            m = parse_mana(c)
            if m is not None:
                priced.add(m)
        if len(priced) != 1:
            return None  # zero → no priced untap; ≥2 → unattributable (N1 abstain)
        return next(iter(priced))

    # -- graveyard-return loop helpers (DEC-526) ----------------------------------
    def is_creature(self) -> bool:
        return "creature" in self.type_line.lower()

    def is_aura(self) -> bool:
        return "aura" in self.type_line.lower()

    def has_coven_guard(self) -> bool:
        """A coven / conditional board-state gate on the reanimation trigger — the
        reanimation only fires under a board condition the goldfish model cannot
        guarantee, so the graveyard-return template abstains rather than close (QE-4)."""
        return "coven" in self.guards

    def reanimate_bound(self) -> Optional[int]:
        """The mana-value cap of this member's ETB reanimation (etb_reanimate) or aura
        fetch (aura_fetch), i.e. the largest partner mana value the graveyard-return
        loop can re-fetch each cycle. None if the member does neither. Bounded cards
        carry the cap as the feature magnitude; unbounded fetchers default to 99."""
        best: Optional[int] = None
        for fid in ("etb_reanimate", "aura_fetch"):
            if self.has_feature(fid):
                mag = self.feature_magnitude(fid)
                best = mag if best is None else max(best, mag)
        return best

    def free_creature_sac(self) -> bool:
        """Step 1's free-outlet rule (plan step 1, row 4): true when
        ``free_sac_records`` names at least one ability. The fixture guard (plan
        step 2, row 9) selects its cards with this function, before any qualifier is
        read; the loop reads ``is_loop_outlet``, which adds the qualifier checks."""
        return bool(self.free_sac_records())

    def free_sac_records(self) -> list[dict]:
        """The activated records step 1's rule accepts: each a repeatable, mana-free
        sacrifice outlet that can sacrifice a CREATURE — the loop's per-iteration kill. Soundness (QE-4): the sac cost must contain no
        ``{…}`` token at all, which excludes both a mana cost (would leak mana) AND a
        ``{T}`` tap (would cap the outlet at once per turn → k>0, not infinite). It must
        reference a creature/permanent (not an artifact-only outlet like Krark-Clan
        Ironworks, which cannot sacrifice the loop's creature).

        Self-only saccers are rejected (DEC-530 F2): a cost of ``Sacrifice this
        creature`` / ``Sacrifice this permanent`` (or ``Sacrifice <own name>``) can
        sacrifice only the outlet itself, once — it is not a repeatable outlet for the
        loop's OTHER creatures (Children of Korlis, Sakura-Tribe Elder, and ~120 more
        one-shot self-saccers corpus-wide). A generic ``Sacrifice a/another
        creature|permanent`` is required.

        Conditional or limited outlets are rejected too (plan step 1, row 4): a card
        with the ``once_per_turn`` guard, read whatever its provenance (the guard is
        per card, so a limit on another of its abilities drops the outlet too); a
        cost that starts with one of ``FREE_OUTLET_CONDITION_PREFIXES``; a cost that
        names a subtype, a colour or a "with ..." quality; a cost that asks for more
        than one creature; and a cost that pays life. Each test reads the sacrifice
        activation's own cost string, never effect text."""
        if not self.has_feature("sac_outlet"):
            return []
        if "once_per_turn" in self.raw_guards:
            return []  # at most one sacrifice a turn: k>0, not a loop outlet
        own_name = (self.name or "").lower()
        out: list[dict] = []
        for rec in self.activated_records:
            c = rec.get("cost")
            if not c:
                continue
            cl = c.lower()
            if "sacrifice" not in cl:
                continue
            if "{" in c:
                continue  # mana- or tap-gated → not free / not arbitrarily repeatable
            # Self-only sacrifice can fire once on the outlet itself — not a loop outlet.
            if re.search(r"sacrifice this (?:creature|permanent)", cl):
                continue
            if own_name and f"sacrifice {own_name}" in cl:
                continue
            if _free_outlet_cost_rejected(c):
                continue
            # Require a generic sacrifice of a/another creature or permanent.
            if re.search(
                r"sacrifice (?:a|an|another|other|two|three|x|any number of|one or more)\b"
                r"[^:]*?\b(?:creature|permanent)",
                cl,
            ):
                out.append(rec)
        return out

    def loop_outlet_records(self) -> list[dict]:
        """The records of ``free_sac_records`` whose qualifiers also pass (plan step
        2, row 4): the ability can be activated with no game-state condition
        (a timing restriction alone is accepted), it does not give this permanent to
        another player, and it is not on a transformed back face. A qualifier read
        as unknown, or missing, refuses the record. An Aura (its front type line) has
        none (review round 1, 2026-12-11): it leaves with the creature it is attached
        to, the one the loop sacrifices or exiles each cycle; nor has a card with no
        front type line, which cannot show it is not an Aura (review round 2)."""
        types, _ = _front_types(self.type_line)
        if not types or "aura" in types:
            return []  # an Aura, or no type line to show it is not one
        return [rec for rec in self.free_sac_records() if _outlet_qualifiers_pass(rec)]

    def is_loop_outlet(self) -> bool:
        return bool(self.loop_outlet_records())


# ─── Verdict container ───────────────────────────────────────────────────────────
class Verdict:
    """A closure result for one candidate. ``closes`` is the model-level decision;
    ``tier`` is what the caller may legally present (capped by the provenance gate
    and the corroboration/novel split)."""

    def __init__(self):
        self.closes: bool = False
        self.template: str = ""
        self.k: Optional[int] = None            # per-iteration turn-phase budget cost
        self.loop_class: str = ""               # 'infinite' | 'engine' | ''
        self.finite_zone_bound: Optional[dict] = None  # {'zone','bound'} attribute
        self.result_types: list[str] = []      # RT-1 tags
        self.accumulators: list[str] = []       # resources with net > 0
        self.ledger: dict = {}                  # per-resource net delta (known ones)
        self.deficit: list[dict] = []           # 6.6 deficit vector on failure
        self.trace: list[str] = []              # human-legible loop trace (TX-1)
        self.prerequisites: dict = {}           # PR-3
        self.provenance: dict = {}              # DB-6 chain
        self.tier_capped: Optional[str] = None  # non-None => forced to Tier C
        self.novel_eligible: bool = False       # strict-gate pass for novel Tier B

    def to_dict(self) -> dict:
        return {
            "closes": self.closes,
            "template": self.template,
            "k": self.k,
            "loopClass": self.loop_class,
            "finiteZoneBound": self.finite_zone_bound,
            "resultTypes": self.result_types,
            "accumulators": self.accumulators,
            "ledger": {k: v for k, v in sorted(self.ledger.items())},
            "deficit": self.deficit,
            "trace": self.trace,
            "prerequisites": self.prerequisites,
            "provenance": self.provenance,
            "tierCapped": self.tier_capped,
            "novelEligible": self.novel_eligible,
        }


# ─── Closure templates ───────────────────────────────────────────────────────────
# Each template inspects the member models and, if the structural pattern is
# present, fills a Verdict — closing it iff the resource conditions of PRD 6.5 hold,
# and otherwise recording the deficit vector so the same structure surfaces as a
# Tier-B near-miss (NM-1 Tier B) and a UC3 failure explanation (TX-3). The
# per-template soundness argument lives in docs/combo-verifier.md.


# ─── Mana amplifier rule (plan step 1, row 3), in two named parts ───────────────
# Part 1, candidate (selection; both enumerators and the index builder): a trigger
# "Whenever you tap a permanent for ..." with no further qualifier. A typed subject
# ("a Swamp", "a creature", "a land", "an Island is tapped") limits the trigger to
# permanents the loop's rock is not, and mana_add evidence without such a trigger
# (the Mana Batteries' "then add an additional {B} for each charge counter removed")
# is no per-tap trigger: neither ever counts.
# Part 2, applies-to-rock (pair forming and the template): if the trigger names a
# mana symbol ("for {C}"), the rock's own mana text must show it.
_AMPLIFIER_CANDIDATE_TRIGGER_RE = re.compile(
    r"^\s*whenever you tap a permanent for (?P<what>mana|(?:\{[^{}]+\})+)\s*$",
    re.IGNORECASE,
)
# A mana symbol in KB evidence, whose closing brace the extractor may cut
# ("Add {C}{C}{C").
_EVIDENCE_SYMBOL_RE = re.compile(r"\{([^{}]+)")


def _amplifier_triggers(m: MemberModel) -> list[str]:
    """The ``what`` part ("mana" or the mana symbols) of each candidate trigger."""
    out = []
    for t in m.triggers:
        hit = _AMPLIFIER_CANDIDATE_TRIGGER_RE.match(t.get("trigger", "") or "")
        if hit:
            out.append(hit.group("what"))
    return out


def is_mana_amplifier_candidate(m: MemberModel) -> bool:
    """Amplifier rule, part 1 (candidate): a member that adds mana on EVERY tap of a
    permanent for mana (Forsaken Monument), read from a mana_add feature plus an
    untyped per-tap trigger. A plain mana rock (no such trigger) taps once and is not
    an amplifier — the sound distinction that keeps untap_mana honest."""
    return m.mana_produced() > 0 and bool(_amplifier_triggers(m))


def amplifier_applies_to_rock(amp: MemberModel, rock: MemberModel) -> bool:
    """Amplifier rule, part 2 (applies-to-rock): a candidate amplifier adds mana when
    this rock is tapped. A trigger that names mana symbols ("for {C}") applies only
    when the rock's own mana text shows each of them (Staff of Compleation's "Add one
    mana of any color" shows no {C}); a trigger "for mana" applies to any rock."""
    rock_symbols = {
        s.upper()
        for it in rock.provides + rock.ambient
        if it.get("feature") == "mana_add"
        for s in _EVIDENCE_SYMBOL_RE.findall(it.get("evidence") or "")
    }
    for what in _amplifier_triggers(amp):
        named = {s.upper() for s in _PIP_RE.findall(what)}
        if named <= rock_symbols:
            return True
    return False


def _color_tag(members: list[MemberModel]) -> str:
    """Colorless when every modelled mana source's evidence names {C}; otherwise
    the generic 'mana' (we never over-claim a specific color from the coarse
    features)."""
    mana_items = [
        it for m in members for it in m.provides if it.get("feature") == "mana_add"
    ]
    if mana_items and all("{C}" in (it.get("evidence") or "") for it in mana_items):
        return "colorless"
    return "mana"


def template_untap_mana(members: list[MemberModel]) -> Optional[Verdict]:
    """T1 — self-untapping mana rock + a mana amplifier => infinite mana (k=0).

    Pattern: one member M is a mana rock that (a) taps for ``p`` mana and (b) has a
    pure-mana self-untap costing ``u`` (emitted ``untap`` event + priced activated
    cost). Base net per untap cycle is ``p - u`` (Basalt Monolith: 3 - 3 = 0). The
    loop closes iff a *second* mana contribution from another member raises the net
    strictly above zero — an ambient/triggered "add an additional {C}" amplifier
    (Forsaken Monument: +1 per tap-for-C). Recurrence is intrinsic (the rock
    untaps itself). No finite zone is consumed, so k=0 => infinite.
    """
    rocks = [m for m in members if m.mana_produced() > 0 and m.untap_cost() is not None]
    if not rocks:
        return None
    v = Verdict()
    v.template = "untap_mana"
    rock = max(rocks, key=lambda m: m.mana_produced())
    p = rock.mana_produced()
    u = rock.untap_cost() or 0
    # Amplifier mana per cycle — SOUNDNESS-CRITICAL (QE-4). Only a *triggered
    # per-tap mana amplifier* (Forsaken Monument: "Whenever you tap a permanent for
    # {C}, add an additional {C}") adds mana on every rock cycle. A standalone mana
    # rock (Thran Dynamo, Mana Vault) taps ONCE and is then tapped — it is NOT an
    # amplifier and must never be summed here, or every deck with two rocks would
    # falsely verify infinite mana.
    # Plan step 1, row 3: only a candidate amplifier that applies to this rock is
    # counted, and the trace lists only the amplifiers counted.
    counted = [
        m for m in members
        if m is not rock and is_mana_amplifier_candidate(m) and amplifier_applies_to_rock(m, rock)
    ]
    amp = sum(m.mana_produced() for m in counted)
    net = p + amp - u
    v.ledger = {"mana": net}
    v.trace = [f"{rock.name}: {{T}} → add {p} mana"]
    for m in counted:
        v.trace.append(f"{m.name}: +{m.mana_produced()} mana amplifier")
    v.trace.append(f"{rock.name}: pay {u} → untap {rock.name}")
    v.trace.append(f"net {net:+d} mana per cycle")
    if net > 0:
        v.closes = True
        v.k = 0
        v.loop_class = "infinite"
        v.accumulators = ["mana"]
        v.result_types = [f"infinite_mana:{_color_tag(members)}"]
    else:
        v.closes = False
        # Deficit: the per-iteration mana shortfall to reach strict gain (net>0).
        v.deficit = [{
            "resource": "mana",
            "shortfall": 1 - net,
            "note": f"loop nets {net:+d} mana per iteration; needs a mana amplifier "
                    f"or cheaper untap to reach strict gain",
        }]
    return v


def template_blink_value(members: list[MemberModel]) -> Optional[Verdict]:
    """T2/T3 — blink a creature with an ETB payoff (k=0 infinite ETB / mana).

    Pattern: one member B provides ``blink`` (exile-and-return, re-triggering ETBs)
    and another member E provides ``etb_trigger``. The blink returns E, re-firing
    its ETB each cycle (recurrence). Two closing cases:

      • E's ETB untaps mana lands (``untap_permanent``) for at least the blink's
        mana cost => infinite mana (Deadeye Navigator + Peregrine Drake).
      • E's ETB is a value payoff (token/draw/drain/counter) and the blink is free
        or mana-neutral => infinite ETB triggers of that payoff.

    If the blink costs mana that the ETB does not refund, the loop does NOT close;
    the deficit is the per-cycle mana leak (a value engine, not infinite).
    """
    blinkers = [m for m in members if m.has_feature("blink")]
    etbs = [m for m in members if m.has_feature("etb_trigger")]
    if not blinkers or not etbs:
        return None
    v = Verdict()
    v.template = "blink_value"
    blink = blinkers[0]
    # Blink activation cost: cheapest priced activated ability, else the mana_cost
    # is a one-time setup, not a per-cycle cost. A blink with only an unpriceable
    # cost is treated as unknown (conservative: does not close).
    blink_cost = None
    for c in blink.activated:
        m = parse_mana(c)
        if m is not None:
            blink_cost = m if blink_cost is None else min(blink_cost, m)
    # ETB that untaps lands for mana (infinite-mana case).
    for e in etbs:
        if e.has_feature("untap_permanent"):
            # Untap magnitude is a land count; each land makes >=1 mana. We can only
            # bound it below by the count, so require count >= blink_cost to close.
            lands = e.feature_magnitude("untap_permanent")
            # magnitude here is often 1 (the KB does not always capture the N);
            # be conservative — only close on a STRICT mana surplus (N2). Break-even
            # (lands == blink_cost) nets 0 mana per cycle: a sustainable engine, not
            # infinite mana. An infinite-mana claim needs lands > blink_cost.
            if blink_cost is not None and lands > blink_cost:
                v.closes = True
                v.template = "blink_untap_mana"
                v.k = 0
                v.loop_class = "infinite"
                v.accumulators = ["mana"]
                v.result_types = [f"infinite_mana:{_color_tag(members)}"]
                v.ledger = {"mana": lands - blink_cost}
                v.trace = [
                    f"{blink.name}: pay {blink_cost} → blink {e.name}",
                    f"{e.name}: ETB → untap {lands} land(s)",
                    f"net {lands - blink_cost:+d} mana per cycle",
                ]
                return v
    # Value-payoff case: ETB emits a value economy; blink must be free/neutral.
    payoff = None
    for e in etbs:
        for fid in ("drain", "token_create", "draw", "counter_add", "damage"):
            if e.has_feature(fid):
                payoff = (e, fid)
                break
        if payoff:
            break
    if payoff is None:
        return None
    e, fid = payoff
    eco = e.feature_economy(fid)
    v.trace = [
        f"{blink.name}: {'pay ' + str(blink_cost) + ' → ' if blink_cost else ''}blink {e.name}",
        f"{e.name}: ETB → {eco or fid}",
    ]
    if blink_cost == 0:
        # Genuinely free activated blink (priced to 0 mana) => infinite ETB triggers.
        v.closes = True
        v.k = 0
        v.loop_class = "infinite"
        v.accumulators = [eco or fid]
        v.result_types = [_etb_result_type(fid)]
        v.ledger = {}
        v.trace.append("blink is free → infinite ETB triggers")
    elif blink_cost is None:
        # UNKNOWN blink cost. Never treat unknown as free (QE-4 false-positive
        # channel): abstain from closure and record the modelling gap as a deficit.
        v.closes = False
        v.loop_class = "engine"
        v.k = 1
        v.result_types = [_etb_result_type(fid)]
        v.deficit = [{
            "resource": "mana",
            "shortfall": None,
            "note": "blink activation cost is not modelled in the KB; cannot prove "
                    "closure — surfaced as a Tier-C candidate, not verified",
        }]
    else:
        # Positive priced blink cost. Whether that priced ability is actually the
        # blink (vs. an unrelated activated ability on the same card) is not encoded
        # in the KB, so we abstain rather than surface a possibly-misattributed
        # numeric deficit (QE-4). Recorded as a KB-gap diagnostic (QE-2).
        v.closes = False
        v.loop_class = "engine"
        v.k = 1
        v.result_types = [_etb_result_type(fid)]
        v.deficit = [{
            "resource": "mana",
            "shortfall": None,
            "note": "blink activation cost cannot be soundly attributed from the KB; "
                    "structure surfaced as a value engine, not a verified loop",
        }]
    return v


def _etb_result_type(fid: str) -> str:
    return {
        "drain": "infinite_etb_drain",
        "token_create": "infinite_tokens",
        "draw": "infinite_draw",
        "counter_add": "infinite_counters",
        "damage": "infinite_damage",
    }.get(fid, "infinite_etb_triggers")


def template_sac_recursion(members: list[MemberModel]) -> Optional[Verdict]:
    """T4 — aristocrats: sac outlet + recurring fodder + death payoff.

    Pattern: member O provides a ``sac_outlet``; member F provides ``sac_fodder``;
    optional payoff P provides ``dies_trigger``/``drain``. This is the classic
    value-engine structure (event trace: sacrifice → dies → payoff).

    SOUNDNESS (QE-4): whether the loop is infinite, bounded, or leaks mana depends
    on the *return cost of the fodder* and *which activated ability is the sac
    outlet* — neither of which the deterministic extractor captures reliably
    (Nim Deathmantle's "you may pay {4}" is a trigger, not an activated cost; a
    fodder's mana ability is not its return ability). Pricing this from the coarse
    features gives fabricated numbers. So this template only DETECTS the structure
    and abstains from any numeric claim: it records a k>0 value-engine reading with
    a KB-gap deficit (shortfall=None), a QE-2 ontology/extraction diagnostic. It
    never asserts closure (CLOSE_SAFE excludes it) and never surfaces a numeric
    deficit. A genuinely infinite aristocrats loop that IS in the curated corpus
    still shows at Tier A from Spellbook data.
    """
    outlets = [m for m in members if m.has_feature("sac_outlet")]
    fodder = [m for m in members if m.has_feature("sac_fodder")]
    if not outlets or not fodder:
        return None
    v = Verdict()
    v.template = "sac_recursion"
    v.closes = False
    v.loop_class = "engine"
    v.k = 1
    v.result_types = ["death_trigger_engine"]
    payoff = [m for m in members if m.has_feature("dies_trigger") or m.has_feature("drain")]
    v.trace = [
        f"{outlets[0].name}: sacrifice {fodder[0].name}",
        f"{fodder[0].name}: recurs (return cost not modelled in the KB)",
    ]
    if payoff:
        eco = "drain" if any(m.has_feature("drain") for m in payoff) else "dies"
        v.trace.append(f"{payoff[0].name}: death trigger → {eco}")
    v.deficit = [{
        "resource": "recurrence",
        "shortfall": None,
        "note": "aristocrats value-engine structure; the fodder's return cost and the "
                "sac outlet's cost are not soundly priceable from the KB, so closure "
                "is not verified (QE-2 diagnostic)",
    }]
    return v


_UNKNOWN = KB.UNKNOWN


def _has_unknown(q: Optional[dict]) -> bool:
    """True when the qualifiers are missing or any field holds unknown."""
    if not isinstance(q, dict):
        return True
    for v in q.values():
        if v == _UNKNOWN or (isinstance(v, list) and _UNKNOWN in v):
            return True
    return False


def _front_types(type_line: str) -> tuple[set, list]:
    """(lower-case card types and subtypes, subtypes as printed) of the front face."""
    front = (type_line or "").split("//")[0]
    main, _, sub = front.partition("—")
    subtypes = sub.split()
    return {w.lower() for w in main.split()} | {w.lower() for w in subtypes}, subtypes


def _fits_returns(returns: list, type_line: str) -> bool:
    """P fits R's ``returns``: one of P's front-face card types or subtypes is
    listed, or the list has permanent, or nonland_permanent and P is no land."""
    types, _ = _front_types(type_line)
    if "permanent" in returns:
        return True
    if "nonland_permanent" in returns and "land" not in types:
        return True
    return any(r in types for r in returns if r not in ("permanent", "nonland_permanent"))


def gr_zone(R: MemberModel, P: MemberModel) -> Optional[str]:
    """The zone R's enters trigger takes P from: for a death-return partner, the
    first of R's ``from_zones`` that P can be in when the trigger resolves; for an
    entry-exile partner, the graveyard (P was sacrificed). None when none fits."""
    from_zones = (R.reanimator_q or {}).get("from_zones") or []
    if P.has_feature("death_return"):
        reachable = (P.death_return_q or {}).get("reachable_zones") or []
        return next((z for z in from_zones if z in reachable and z != _UNKNOWN), None)
    return "graveyard" if "graveyard" in from_zones else None


def gr_compatible(R: MemberModel, P: MemberModel) -> str:
    """Pair compatibility of a reanimator R and a partner P (plan step 2, row 3):
    ``closes``, ``guarded`` or ``no``.

    Today's checks: P's mana value is within R's bound; an aura_fetch reanimator
    takes only a death-return Aura; P is a death-return card or an entry-exile
    creature; a coven guard makes the pair ``guarded``. On top, from the loop
    qualifiers: R costs no life; P fits R's ``returns``; no field read is unknown;
    a death-return P returns the creature to the battlefield when it dies and is in
    a zone R takes from; an entry-exile P exiles on entering, returns on leaving and
    may exile R (any creature, a creature you control, or one not of an excluded
    subtype). Such a pair is ``closes`` when R's condition is none or revolt (the
    loop's own sacrifice meets revolt), ``guarded`` when it is coven, and ``no``
    for any other condition."""
    if P is R:
        return "no"
    bound = R.reanimate_bound()
    rq = R.reanimator_q
    if bound is None or not R.is_creature() or int(P.mana_value or 0) > bound:
        return "no"
    p_attach = P.has_feature("death_return")
    p_exile = P.has_feature("exile_until_leaves") and P.is_creature()
    if R.has_feature("aura_fetch"):
        # Brotherhood Outcast (both features) is aura-restricted too (DEC-526).
        if not (p_attach and P.is_aura()):
            return "no"
    elif not (p_attach or p_exile):
        return "no"
    if _has_unknown(rq) or rq["life_cost"] != "none" or not _fits_returns(rq["returns"], P.type_line):
        return "no"
    if p_attach:
        dq = P.death_return_q
        if _has_unknown(dq) or dq["return_on"] != "dies" or dq["creature_returns_to"] != "battlefield":
            return "no"
    else:
        xq = P.exile_q
        if _has_unknown(xq) or xq["exile_on"] != "enters" or xq["return_on"] != "leaves":
            return "no"
        subject = xq["exile_subject"]
        if subject == "restricted":
            _, r_subtypes = _front_types(R.type_line)
            if any(s in r_subtypes for s in xq["exile_excludes"]):
                return "no"
        elif subject not in ("any_creature", "own_creature"):
            return "no"
    if gr_zone(R, P) is None:
        return "no"
    condition = rq["condition"]
    if condition == "coven" or (condition in ("none", "revolt") and R.has_coven_guard()):
        return "guarded"
    return "closes" if condition in ("none", "revolt") else "no"


def outlet_fits(S: MemberModel, R: MemberModel, P: MemberModel) -> bool:
    """S has a loop outlet (``loop_outlet_records``) that can sacrifice the creature
    this core sacrifices each cycle (plan step 2, row 4): an outlet that asks for an
    untapped creature does not fit a death-return partner that returns it tapped."""
    tapped = P.has_feature("death_return") and (P.death_return_q or {}).get("returns_tapped") is True
    return any(
        not (tapped and (rec.get("qualifiers") or {}).get("needs_untapped") is True)
        for rec in S.loop_outlet_records()
    )


def _gr_pick_pair(members: list[MemberModel]):
    """Find a closing graveyard-return core (reanimator R, partner P) among the
    members with its outlet S, preferring a ``closes`` pair over a ``guarded``
    (coven) one. Returns ``(R, P, guarded, S)`` or None. Deterministic: members
    arrive sorted by oracle_id, so the first qualifying pair is stable, and S is
    the first member other than R and P whose loop outlet fits that core (plan step
    2, row 4; as in the enumerators), not the first outlet of the group.

    Closure families (docs/combo-verifier.md §2), decided by ``gr_compatible``:
      • generic reanimator (etb_reanimate, NOT aura-restricted) + death_return
        attachment OR exile_until_leaves creature, partner mv ≤ bound;
      • aura-fetch reanimator (aura_fetch) + death_return **Aura**, partner mv ≤ bound.
    A card carrying BOTH etb_reanimate and aura_fetch (Brotherhood Outcast: "return
    target Aura or Equipment card …") is aura-restricted — it can only re-fetch an
    Aura, never a creature — so it is treated as aura-fetch, never generic (that keeps
    it off the exile-creature loop, matching the card).
    """
    reanimators = [
        m for m in members
        if m.is_creature() and (m.has_feature("etb_reanimate") or m.has_feature("aura_fetch"))
    ]
    death_attach = [m for m in members if m.has_feature("death_return")]
    exile_creatures = [
        m for m in members if m.is_creature() and m.has_feature("exile_until_leaves")
    ]
    partners = death_attach + exile_creatures
    outlets = [m for m in members if m.is_loop_outlet()]
    if not reanimators or not partners or not outlets:
        return None
    fallback = None  # a guarded (coven) core, used only if no closing core exists
    for R in reanimators:
        for P in partners:
            verdict = gr_compatible(R, P)
            if verdict == "no":
                continue
            S = next((s for s in outlets if s is not R and s is not P and outlet_fits(s, R, P)), None)
            if S is None:
                continue
            if verdict == "closes":
                return (R, P, False, S)
            if fallback is None:
                fallback = (R, P, True, S)
    return fallback


def template_graveyard_return(members: list[MemberModel]) -> Optional[Verdict]:
    """T5 — death-return reanimator loop ⇒ infinite death triggers (k=0, DEC-526).

    The budget death-return combo family (video 1Yusxsud5BE: Bartolomé del Presidio).
    Three cycle pieces:

      • **R** — a creature whose ETB reanimates a permanent from the graveyard to the
        battlefield with a mana-value bound ``b_R`` (``etb_reanimate``), OR fetches an
        Aura and attaches it (``aura_fetch``);
      • **P** — a compatible partner: a ``death_return`` attachment (an Aura/Enchantment
        that returns the dead creature and self-buries) OR an ``exile_until_leaves``
        creature, with ``P.mv ≤ b_R``;
      • **S** — a free creature sacrifice outlet (``free_creature_sac``: no mana, no tap;
        and ``is_loop_outlet``: no activation condition, not given away, not on a
        transformed back face, not an Aura), the first one other than R and P that
        fits the core (``outlet_fits``).

    Loop (aura case): S sacrifices R → R dies → P returns R and P falls to the graveyard
    → R's ETB re-fetches P (``mv ≤ b_R``) and re-attaches → repeat. Exile case: P exiles
    R; S sacrifices P → P dies → P's LTB returns R → R's ETB re-fetches P → P re-exiles R.
    Every return is a triggered ability (0 mana) and the free outlet is arbitrarily
    repeatable, so the loop is k=0 infinite; no finite zone is net-consumed (R and P
    bounce battlefield↔graveyard, net 0). Strict gain: one creature death per iteration
    ⇒ **infinite death triggers** (a drain payoff such as Zulaport Cutthroat / Bastion of
    Remembrance converts it to a win — surfaced separately as the finisher).

    Soundness (QE-4): every closure input is deterministic — the reanimation bound
    (feature magnitude), the partner mana value, the aura type, the free-outlet cost
    (no ``{…}`` token) and the loop qualifiers (``gr_compatible``, plan step 2). A
    coven-gated reanimator (Redemption Choir) cannot be guaranteed under the goldfish
    model, so it ABSTAINS (k>0 engine + guard note) rather than close; a pair the
    qualifiers refuse yields no verdict from this template. The trace names the zone R
    takes P from (``gr_zone``).
    """
    picked = _gr_pick_pair(members)
    if picked is None:
        return None
    R, P, guarded, S = picked
    zone = gr_zone(R, P)
    v = Verdict()
    v.template = "graveyard_return"
    aura_restricted = R.has_feature("aura_fetch")
    p_exile = P.has_feature("exile_until_leaves") and not P.has_feature("death_return")
    if aura_restricted:
        r_line = f"{R.name}: ETB → fetch + attach {P.name} (Aura) from {zone}"
    else:
        r_line = f"{R.name}: ETB → return {P.name} (mv ≤ {R.reanimate_bound()}) from {zone}"
    if p_exile:
        v.trace = [
            f"{P.name}: ETB → exile {R.name} until {P.name} leaves",
            f"{S.name}: sacrifice {P.name} (free)",
            f"{P.name}: dies → leaves-the-battlefield → return {R.name}",
            r_line,
            f"{P.name}: ETB → re-exile {R.name}",
        ]
    else:
        v.trace = [
            f"{S.name}: sacrifice {R.name} (free)",
            f"{R.name}: dies → {P.name} returns {R.name}; {P.name} → graveyard",
            r_line,
        ]
    if guarded:
        # coven / conditional reanimation — cannot be guaranteed by the goldfish model.
        v.closes = False
        v.loop_class = "engine"
        v.k = 1
        v.result_types = ["death_trigger_engine"]
        v.trace.append(f"{R.name}: reanimation is coven/condition-gated → not guaranteed (abstain)")
        v.deficit = [{
            "resource": "recurrence",
            "shortfall": None,
            "note": f"{R.name}'s reanimation is gated by a coven/board-state condition the "
                    "goldfish model cannot guarantee; structure surfaced as a value engine, "
                    "not a verified loop (QE-4 abstain)",
        }]
        return v
    v.closes = True
    v.k = 0
    v.loop_class = "infinite"
    v.accumulators = ["death_triggers"]
    v.result_types = ["infinite_death_triggers"]
    v.trace.append(f"{S.name}: repeatable free sac ⇒ k=0 infinite death triggers")
    return v


# Template registry — order is deterministic; first template that matches the
# structure wins (they are mutually exclusive by their gating features). The
# graveyard-return loop (DEC-526) runs FIRST: its members can also present as a
# generic aristocrats structure (a death_return partner carries sac_fodder), so it
# must claim them before template_sac_recursion abstains on the coarser reading.
TEMPLATES = (
    template_graveyard_return,
    template_untap_mana,
    template_blink_value,
    template_sac_recursion,
)


# ─── Prerequisites (PR-3) ────────────────────────────────────────────────────────
def compute_prerequisites(
    members: list[MemberModel],
    verdict: Verdict,
    commander_oids: Optional[set] = None,
) -> dict:
    """PR-3 Tier-B prerequisites: (a) minimal initial mana stock via ordering
    optimization, (b) the guard set (zone / timing / control / summoning-sickness /
    command-zone).

    ``commander_oids`` (IN-4): the oracle_ids of the deck's commander(s). When a
    loop member is the deck commander we emit a ``command_zone`` guard — a
    commander is reliably castable from the command zone in a way a library card is
    not, but a Darksteel-Mutation-class lock leaves it on the battlefield inert and
    the command-zone return never fires (CR 903.3d: "controlling a commander" is the
    battlefield only). Passed through by build_tier_b_candidates.py in fleet mode;
    None (the default) elsewhere emits no command-zone guard.

    Ordering optimization: the same loop can need 3 floating mana under one action
    order and 0 under another (PR-3). We model each priced action as (produce,
    cost) and, over every ordering of the loop's actions, compute the worst-case
    running mana deficit (the most negative running balance); the minimal initial
    stock is the smallest such worst-case across orderings. Cycle sizes are tiny
    (<= a few actions), so exhaustive permutation is cheap and deterministic.
    """
    # Build the priced action list from the members' mana production/consumption.
    actions: list[tuple[int, str]] = []  # (net_mana_delta, label)
    for m in members:
        p = m.mana_produced()
        if p:
            actions.append((p, f"{m.name}: add {p}"))
        uc = m.untap_cost()
        if uc:
            actions.append((-uc, f"{m.name}: untap (pay {uc})"))
        for c in m.activated:
            mc = parse_mana(c)
            if mc and mc > 0 and c.strip() != "{T}":
                # avoid double-counting the untap we already added
                if uc is not None and mc == uc:
                    continue
                actions.append((-mc, f"{m.name}: activate (pay {mc})"))

    min_stock = 0
    best_order: list[str] = []
    if actions:
        best = None
        # cap permutations for safety (cycle actions are few; 6! = 720)
        universe = actions[:6]
        for perm in itertools.permutations(universe):
            bal = 0
            worst = 0
            for delta, _ in perm:
                bal += delta
                worst = min(worst, bal)
            need = -worst
            if best is None or need < best:
                best = need
                best_order = [lbl for _, lbl in perm]
        min_stock = best or 0

    # Guard set. IN-4 command-zone: if a member is the deck commander, note that its
    # command-zone accessibility is a distinct guard (a commander is reliably
    # castable in a way a library card is not — CR 903.3d: control is battlefield).
    guards: list[str] = []
    seen: set[str] = set()
    for m in members:
        for g in m.guards:
            if g and g not in seen:
                seen.add(g)
                guards.append(g)
    # IN-4 command-zone guard: emitted when a loop member is the deck commander.
    commander_oids = commander_oids or set()
    if any(m.oracle_id in commander_oids for m in members) and "command_zone" not in seen:
        seen.add("command_zone")
        guards.append("command_zone")
    return {
        "minInitialMana": min_stock,
        "ordering": best_order,
        "guards": sorted(guards),
        "note": "Correct under Laço's model; may be incomplete in comprehensive-"
                "rules edge cases (PR-5).",
    }


# ─── Provenance chain (DB-6 / TX-1) ──────────────────────────────────────────────
def provenance_chain(members: list[MemberModel]) -> dict:
    """DB-6: verdict → entry versions → extraction path. Records every member's
    oracle_id + the ontology/extractor/corpus versions the entry was built under, so
    any Tier-B claim is auditable back to its inputs. All items consumed are, by the
    provenance gate, ``deterministic`` or ``human-reviewed`` only."""
    ont = sorted({m.ontology_version for m in members if m.ontology_version})
    ext = sorted({m.extractor_version for m in members if m.extractor_version})
    corp = sorted({m.corpus_version for m in members if m.corpus_version})
    return {
        "members": [{"name": m.name, "oracleId": m.oracle_id} for m in members],
        "ontologyVersion": ont[0] if len(ont) == 1 else ont,
        "extractorVersion": ext[0] if len(ext) == 1 else ext,
        "corpusVersion": corp[0] if len(corp) == 1 else corp,
        "gate": "deterministic|human-reviewed only (combo_kb_lib.TIER_B_PROVENANCES)",
    }


# ─── Top-level verification ──────────────────────────────────────────────────────
def verify_candidate(
    entries: list[dict],
    in_curated: bool = False,
    commander_oids: Optional[set] = None,
) -> Optional[Verdict]:
    """Verify one candidate loop. ``entries`` = the RAW KB entries for the members
    (verify_candidate applies the provenance gate). ``in_curated`` marks a loop
    already present in the curated corpus (DB-7) — its verdict is corroboration and
    can never inflate the tier. ``commander_oids`` (IN-4) = the deck commander's
    oracle_ids, so a command-zone guard is emitted when a loop member is the
    commander (None elsewhere).

    Returns None when no closure template matches the structure at all (not a loop
    candidate under the model). Otherwise returns a Verdict; ``closes`` says whether
    it closes, ``tier_capped`` (non-None) forces Tier C, and ``novel_eligible`` says
    whether a NOT-in-corpus verified loop clears the strict novel gate.
    """
    if not entries or len(entries) > MAX_CYCLE_PIECES + 8:  # + ambient headroom
        return None
    # Sort members by oracle_id (N4 / DB-5). Group construction iterates a frozenset
    # of oracle_ids, so the incoming entry order varies with PYTHONHASHSEED; sorting
    # here makes provenance.members and every member-order-dependent trace
    # byte-identical across reruns in a default shell. Verdict content is
    # order-invariant, so this only stabilises presentation.
    entries = sorted(entries, key=lambda e: e.get("oracle_id", ""))
    members = [MemberModel(e, gate=True) for e in entries]

    verdict = _run_templates(members)

    # Provenance-gate capping (plan decision 6b). If the GATED analysis does not
    # close but the same structure WOULD close using LLM/community items the gate
    # dropped, surface it as a Tier-C candidate with an explicit cap reason — the
    # gate can only withhold "verified", never inflate it (QE-4).
    capped_fields = sorted({f for m in members for f in m.tier_b_capped})
    if capped_fields and (verdict is None or not verdict.closes):
        ungated = [MemberModel(e, gate=False) for e in entries]
        uv = _run_templates(ungated)
        if uv is not None and uv.closes:
            uv.closes = False  # the GATED (sound) view does not close
            uv.tier_capped = (
                "capped at Tier C: loop-relevant field(s) "
                + ", ".join(capped_fields)
                + " came from LLM/community classification, not deterministic or "
                "human-reviewed extraction (plan decision 6b provenance gate); "
                "would close under the model once a human reviews the entry (KB-7)"
            )
            verdict = uv

    if verdict is None:
        return None

    # SOUNDNESS BACKSTOP (QE-4, single auditable gate). Only templates whose closure
    # argument is fully derivable from the coarse KB features — mana magnitudes +
    # priced activated costs — may assert a closed loop. sac_recursion and the
    # value-payoff blink case depend on return-cost / activation-cost attribution the
    # deterministic extractor does not capture, so a "closes" there would be an
    # unverified guess. Downgrade those to a k>0 value-engine near-miss rather than
    # claim an unsound infinite loop. (Corroboration of curated aristocrats loops is
    # a measured QE-1b limitation, not a correctness risk — the curated combo still
    # shows at Tier A from Spellbook data.)
    if verdict.closes and verdict.template not in CLOSE_SAFE:
        verdict.closes = False
        verdict.loop_class = "engine"
        if verdict.k in (None, 0):
            verdict.k = 1
        if not verdict.deficit:
            verdict.deficit = [{
                "resource": "recurrence",
                "shortfall": None,
                "note": "structure present but closure is not soundly derivable from "
                        "the coarse KB features; surfaced as a value engine, not a "
                        "verified loop",
            }]

    verdict.prerequisites = compute_prerequisites(members, verdict, commander_oids)
    verdict.provenance = provenance_chain(members)

    # (k, finite-zone bound) attribute — reported on both infinite and engine
    # classes, never a third exclusive class (plan clarification, PRD 6.5.4).
    if verdict.loop_class in ("infinite", "engine") and verdict.finite_zone_bound is None:
        verdict.finite_zone_bound = _derive_finite_bound(members, verdict)

    # Novel-eligibility (strict gate). Only a NOT-in-corpus, cleanly-closing loop
    # with strict resource gain, no capped provenance, AND produced by a template
    # whose closure is provable from the coarse features (NOVEL_SAFE) qualifies as a
    # novel Tier-B finding (DC-6 rarity + QE-4 false-positive avoidance). Templates
    # whose closure depends on KB data the extractor cannot price soundly
    # (sac-recursion return costs, blink activation costs) may still CORROBORATE a
    # curated combo — corroboration cannot inflate tier — but never claim a novel
    # verified loop on their own.
    verdict.novel_eligible = (
        verdict.closes
        and not in_curated
        and verdict.tier_capped is None
        and verdict.loop_class == "infinite"
        and bool(verdict.accumulators)
        and not verdict.deficit
        and verdict.template in NOVEL_SAFE
    )
    return verdict


# Templates whose closure argument is fully derivable from the coarse KB features, so
# a verified verdict is sound. Any other template may classify a value engine /
# near-miss but never assert closure. ``graveyard_return`` (DEC-526) qualifies: its
# closure inputs — reanimation bound (feature magnitude), partner mana value, aura
# type, and free-outlet cost (no mana/tap token) — are all deterministic, and the
# coven guard forces an abstain where the reanimation is conditional.
CLOSE_SAFE = frozenset({"untap_mana", "blink_untap_mana", "graveyard_return"})
# Novel gate (plan step 1, row 1): the templates that may assert a loop Commander
# Spellbook does not list. Empty: a closing loop Spellbook does not list is a computed
# loop, never a verified one. Reopened only after the extractor pass (step 2) and a
# hand-labelled check that shows no false result.
NOVEL_SAFE: frozenset[str] = frozenset()


def _run_templates(members: list[MemberModel]) -> Optional[Verdict]:
    """First closure template (deterministic order) whose structural pattern
    matches the members, or None if none apply."""
    for tmpl in TEMPLATES:
        v = tmpl(members)
        if v is not None:
            return v
    return None


def _derive_finite_bound(members: list[MemberModel], verdict: Verdict) -> Optional[dict]:
    """Finite-zone bound attribute (6.5.4). A loop that self-mills or exiles its own
    library each iteration is bounded by the library size. The KB does not yet model
    per-iteration library consumption as a scalar, so we report a bound only when a
    member self-mills a known constant; otherwise None (no finite zone consumed)."""
    for m in members:
        if m.has_feature("self_mill"):
            per = m.feature_magnitude("self_mill") or 1
            return {"zone": "library", "perIteration": per,
                    "bound": DEFAULT_LIBRARY_SIZE // per,
                    "note": f"self-mills ~{per}/iteration; bounded by a ~{DEFAULT_LIBRARY_SIZE}-card library"}
    return None


# ─── Ranking (RK-2 completion, RK-3 calibratable, RK-5 bands, RK-6 invariance) ───
# Phase 2 shipped a reduced-signal Tier-C ranking (magnitude + deck-fit + crowd
# prior). Phase 3 completes RK-2 for verified/engine findings by ADDING the two
# signals that only exist once a loop is modelled: mechanistic rate (accumulator
# delta per turn) and startup cost (from PR-3). Weights are CALIBRATED by
# scripts/qe1_regression.py (RK-3) against the curated corpus and a hand-labelled
# engine set (RK-4 bias control), never hand-vibed — the fitted weights are written
# to data/combo-kb/verifier-ranking.json and loaded here. Ranking never alters tier
# (RK-6); for Tier B it only sets the order, and no ranking scalar is shown (RK-5).
DEFAULT_RANK_WEIGHTS = {
    "mechanistic_rate": 1.0,
    "startup_cost": 1.0,   # inverted signal (cheaper startup ranks higher)
    "magnitude": 1.0,
    "deck_fit": 1.0,
    "crowd_prior": 1.0,
}


def _rank_config_path() -> str:
    return os.path.join(ROOT, "data", "combo-kb", "verifier-ranking.json")


def load_rank_weights() -> dict:
    try:
        cfg = json.load(open(_rank_config_path()))
        return {**DEFAULT_RANK_WEIGHTS, **(cfg.get("weights") or {})}
    except FileNotFoundError:
        return dict(DEFAULT_RANK_WEIGHTS)


def rank_signals(verdict: Verdict) -> dict:
    """Per-finding ranking signals in [0,1]. Mechanistic rate: an infinite loop
    (k=0) accumulates without bound → saturates high; a k>0 engine's rate falls
    with k. Startup cost: cheaper minimal-stock + fewer pieces ranks higher
    (inverted, saturating)."""
    k = verdict.k
    acc = 0
    for r, d in verdict.ledger.items():
        if isinstance(d, (int, float)) and d > 0:
            acc = max(acc, d)
    if verdict.closes and k == 0:
        mech = 1.0
    elif k and k > 0:
        mech = 1.0 / (1.0 + k)
    else:
        mech = 0.3 if verdict.deficit else 0.0
    startup = verdict.prerequisites.get("minInitialMana", 0) or 0
    pieces = len(verdict.provenance.get("members", [])) or 1
    startup_sig = 1.0 / (1.0 + 0.25 * startup + 0.25 * (pieces - 2))
    mag = min(1.0, acc / 3.0) if acc else (0.5 if verdict.closes else 0.2)
    return {
        "mechanistic_rate": round(mech, 4),
        "startup_cost": round(startup_sig, 4),
        "magnitude": round(mag, 4),
    }


def rank_composite(verdict: Verdict, deck_fit: float, crowd_prior: Optional[float],
                   weights: Optional[dict] = None) -> float:
    """Weighted composite for ordering only (RK-5: never shown as a scalar)."""
    w = weights or load_rank_weights()
    s = rank_signals(verdict)
    s["deck_fit"] = round(max(0.0, min(1.0, deck_fit)), 4)
    crowd_applied = crowd_prior is not None
    s["crowd_prior"] = round(max(0.0, min(1.0, crowd_prior)), 4) if crowd_applied else 0.0
    num = sum(w[k] * s[k] for k in ("mechanistic_rate", "startup_cost", "magnitude", "deck_fit"))
    den = w["mechanistic_rate"] + w["startup_cost"] + w["magnitude"] + w["deck_fit"]
    if crowd_applied:
        num += w["crowd_prior"] * s["crowd_prior"]
        den += w["crowd_prior"]
    return round(num / den, 6) if den else 0.0


# ─── Candidate enumeration for verification (DC-5 promotion) ─────────────────────
# The Tier-C synergy graph deliberately excludes the mana_add↔mana_sink pairing as
# noise (combo_synergy_lib.NOISE_PAIRS) — but that pairing is exactly the untap-mana
# loop *seed*. So Tier-B cannot reuse the Tier-C graph as its sole candidate source
# (it would never see infinite-mana rocks). Instead we enumerate small groups gated
# by each template's seed features. Enumeration is bounded (feature-gated subsets +
# a per-deck budget) and deterministic (sorted).
ENUM_BUDGET = 4000


def enumerate_verification_candidates(
    deck_entries: list[dict], budget: int = ENUM_BUDGET
) -> list[list[dict]]:
    """Member-entry groups (2-3 pieces) to feed the verifier, gated by the closure
    templates' seed features. Deterministic; capped at ``budget`` groups. The cap,
    if hit, is disclosed by the caller (never silent)."""
    ent = sorted(deck_entries, key=lambda e: e.get("oracle_id", ""))
    models = [(e, MemberModel(e, gate=True)) for e in ent]

    def gated(pred):
        return [e for e, m in models if pred(m)]

    untappers = gated(lambda m: m.mana_produced() > 0 and m.untap_cost() is not None)
    amplifiers = gated(is_mana_amplifier_candidate)
    blinkers = gated(lambda m: m.has_feature("blink"))
    etbs = gated(lambda m: m.has_feature("etb_trigger"))
    outlets = gated(lambda m: m.has_feature("sac_outlet"))
    fodders = gated(lambda m: m.has_feature("sac_fodder"))
    payoffs = gated(lambda m: m.has_feature("dies_trigger") or m.has_feature("drain"))
    # graveyard-return loop seeds (DEC-526)
    gr_reanimators = gated(
        lambda m: m.is_creature()
        and (m.has_feature("etb_reanimate") or m.has_feature("aura_fetch"))
    )
    gr_partners = gated(
        lambda m: m.has_feature("death_return")
        or (m.is_creature() and m.has_feature("exile_until_leaves"))
    )
    gr_free_sacs = gated(lambda m: m.is_loop_outlet())

    seen: set[frozenset] = set()
    out: list[list[dict]] = []

    def add(group: list[dict]) -> bool:
        key = frozenset(g.get("oracle_id", "") for g in group)
        if len(key) < 1 or key in seen:
            return True
        seen.add(key)
        out.append(group)
        return len(out) < budget

    # untap-mana: a self-untap rock only ever closes with a *triggered mana
    # amplifier* (Forsaken Monument), so enumerate rock × amplifier pairs only — not
    # rock × every mana source (which produced only supersets + noise). A rock with
    # no amplifier in the deck is a near-miss the deficit vector already explains, so
    # emit it as a singleton candidate too.
    model_of = {id(e): m for e, m in models}
    for r in untappers:
        amps = [
            a for a in amplifiers
            if a is not r and amplifier_applies_to_rock(model_of[id(a)], model_of[id(r)])
        ]
        if not amps:
            add([r])  # near-miss: nets p-u, deficit names the missing amplifier
        for a in amps:
            if not add([r, a]):
                return out
    # blink + ETB (+ payoff / untapper as third)
    for b in blinkers:
        for e in etbs:
            if e is b:
                continue
            if not add([b, e]):
                return out
            for p in payoffs + untappers:
                if p is b or p is e:
                    continue
                if not add([b, e, p]):
                    return out
    # sac outlet + fodder (+ death payoff)
    for o in outlets:
        for f in fodders:
            if f is o:
                continue
            if not add([o, f]):
                return out
            for p in payoffs:
                if p is o or p is f:
                    continue
                if not add([o, f, p]):
                    return out
    # graveyard-return triples [R, P, S] (DEC-526). One triple per (reanimator,
    # partner) pair gr_compatible does not refuse, with the first free loop outlet
    # (smallest oracle_id, neither R nor P) that fits that core (plan step 2, row 4):
    # one finding per core. template_graveyard_return re-derives the same S.
    if gr_reanimators and gr_partners and gr_free_sacs:
        for re_e in gr_reanimators:
            R = model_of[id(re_e)]
            for p_e in gr_partners:
                if p_e is re_e:
                    continue
                P = model_of[id(p_e)]
                if gr_compatible(R, P) == "no":
                    continue
                s_e = next(
                    (s for s in gr_free_sacs
                     if s is not re_e and s is not p_e and outlet_fits(model_of[id(s)], R, P)),
                    None,
                )
                if s_e is None:
                    continue
                if not add([re_e, p_e, s_e]):
                    return out
    return out


def verify_deck_candidates(
    candidate_member_lists: list[list[dict]],
    curated_member_keys: Optional[set] = None,
) -> list[dict]:
    """Verify a batch of candidate loops for one deck. ``candidate_member_lists`` is
    a list of member-entry lists (from the Tier-C candidate generator, promoted per
    DC-5). ``curated_member_keys`` is a set of frozensets of oracle_ids that the
    curated corpus already reports (DB-7) so we mark corroboration. Returns a list of
    verdict dicts (only for candidates that matched a template)."""
    curated_member_keys = curated_member_keys or set()
    out: list[dict] = []
    for entries in candidate_member_lists:
        key = frozenset(e.get("oracle_id", "") for e in entries)
        in_curated = key in curated_member_keys
        v = verify_candidate(entries, in_curated=in_curated)
        if v is None:
            continue
        d = v.to_dict()
        d["inCurated"] = in_curated
        d["memberIds"] = sorted(key)
        out.append(d)
    return out
