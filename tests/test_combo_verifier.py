"""DEC-501 (DEC-476 Phase 3) — Tier-B loop verifier unit tests.

Pins the verifier's load-bearing, SOUNDNESS-critical behaviour: the closure model
(PRD 6.1-6.5), the (k, finite-zone bound) classification, the provenance gate
(plan 6b), the corroboration-vs-novel split (DB-7), the CLOSE_SAFE soundness
backstop (QE-4), deficit vectors (6.6 / DB-4), ordering-optimised prerequisites
(PR-3), the command-zone / guard set (IN-4), the provenance chain (DB-6), and mana
parsing. The regression guard against the Basalt+Thran false positive (two mana
rocks are NOT infinite mana) is the single most important test here — it protects
the worst failure class (QE-4.1, false Tier-B positive).
"""

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_combo_kb as build  # noqa: E402
import build_tier_b_candidates as BTC  # noqa: E402
import build_tier_b_index as BTI  # noqa: E402
import combo_synergy_lib as SYN  # noqa: E402
import combo_verifier_lib as V  # noqa: E402

_ONT = build.load_ontology()


# --------------------------------------------------------------------------- #
# Synthetic KB entries — deterministic, independent of the shipped pool.       #
# Modelled on the real deterministic-extraction output shape.                  #
# --------------------------------------------------------------------------- #
def _entry(oid, name, *, provides=(), wants=(), ambient=(), triggers=(),
           guards=(), events=(), activated=(), mana_cost=None, ci=(),
           prov="deterministic"):
    def items(seq):
        return [{"feature": f, "magnitude": m, "economy": eco,
                 "evidence": ev, "provenance": p or prov}
                for (f, m, eco, ev, p) in seq]
    return {
        "oracle_id": oid, "name": name, "color_identity": list(ci),
        "ontology_version": "1.0.1", "extractor_version": "det-1.0.1",
        "corpus_version": "2026-08-15T00:00:00+00:00",
        "provides": items(provides), "wants": items(wants), "ambient": items(ambient),
        "triggers": [{"trigger": t, "guarded": False, "provenance": prov} for t in triggers],
        "guards": [{"guard": g, "provenance": prov} for g in guards],
        "events_emitted": list(events),
        "costs": {"mana_cost": mana_cost, "mana_value": None,
                  "activated": [{"cost": c, "provenance": prov} for c in activated]},
    }


# A self-untapping mana rock: taps for 3, untaps for {3} (net 0 alone).
def basalt(prov="deterministic"):
    return _entry("basalt", "Basalt Monolith", prov=prov,
                  provides=[("mana_add", 3, "mana", "Add {C}{C}{C", prov)],
                  wants=[("mana_sink", 1, "mana", "{3}:", prov),
                         ("tap_ability", 1, "untap", "{T}:", prov)],
                  guards=["summoning_sick"], events=["untap"],
                  activated=["{T}", "{3}"], mana_cost="{3}")


# A triggered per-tap mana amplifier: +1 mana whenever you tap for {C}.
def forsaken(prov="deterministic"):
    return _entry("forsaken", "Forsaken Monument", prov=prov,
                  provides=[("mana_add", 1, "mana", "add an additional {C", prov)],
                  triggers=["Whenever you tap a permanent for {C}"],
                  guards=["control_requirement"], mana_cost="{5}")


# A plain mana rock (Thran Dynamo class): taps for 3, no untap, no trigger.
def thran():
    return _entry("thran", "Thran Dynamo",
                  provides=[("mana_add", 3, "mana", "Add {C}{C}{C", "deterministic")],
                  activated=["{T}"], mana_cost="{4}")


# --------------------------------------------------------------------------- #
# Closure + classification                                                     #
# --------------------------------------------------------------------------- #
def test_untap_mana_closes_infinite():
    v = V.verify_candidate([basalt(), forsaken()], in_curated=False)
    assert v is not None and v.closes
    assert v.loop_class == "infinite" and v.k == 0
    assert v.ledger["mana"] == 1  # net +1 per cycle (3 + 1 amp - 3 untap)
    assert v.result_types and v.result_types[0].startswith("infinite_mana")
    assert v.accumulators == ["mana"]


def test_basalt_plus_thran_is_NOT_infinite():
    # THE critical QE-4 regression guard: two independent mana rocks are not an
    # infinite loop. Thran Dynamo is not a per-tap amplifier, so it must not count.
    v = V.verify_candidate([basalt(), thran()], in_curated=False)
    assert v is not None
    assert not v.closes, "two mana rocks must never verify as infinite mana"
    assert not v.novel_eligible


def test_basalt_alone_is_near_miss_with_deficit():
    v = V.verify_candidate([basalt()], in_curated=False)
    assert v is not None and not v.closes
    assert v.deficit and v.deficit[0]["resource"] == "mana"
    assert v.deficit[0]["shortfall"] == 1  # needs +1 mana to reach strict gain


# --------------------------------------------------------------------------- #
# N1 — untap_mana self-scope + cost attribution (DEC-511, QE-4)                #
# --------------------------------------------------------------------------- #
# A mana rock whose priced untap targets ANOTHER permanent (Voltaic Key /
# Voltaic Construct / Kiora's Follower / Vizier of Tumbling Sands shape): it emits
# an `untap` event and adds mana, but the untap is NOT self-scoped.
def target_untap_rock():
    return _entry("vtr", "Voltaic Target Rock",
                  provides=[("mana_add", 3, "mana", "Add {C}{C}{C", "deterministic"),
                            ("untap_permanent", 1, "untap", "Untap target artifact", "deterministic")],
                  events=["untap"], activated=["{T}", "{2}"], mana_cost="{4}")


def test_target_untap_rock_is_not_self_untap():
    # Reviewer's synthetic N1 false positive: "adds 3 mana; {2}: untap target
    # artifact" + an amplifier verified as infinite mana under the old code because
    # untap_cost() never checked self-scope. It must now abstain (untap is directed
    # at another permanent — no intrinsic recurrence).
    m = V.MemberModel(target_untap_rock())
    assert m.untaps_other is True
    assert m.untap_cost() is None
    v = V.verify_candidate([target_untap_rock(), forsaken()], in_curated=False)
    assert not (v and v.closes), "a target-untapper must never seed infinite mana"


def test_ambiguous_untap_cost_abstains():
    # Cost-attribution gap (N1): a self-untapper with TWO distinct priced abilities
    # (untap {3} + an unrelated {1}) must not have its untap cost read as the min
    # ({1}) — that understates u and would fabricate closure (3 + amp - 1 > 0). With
    # the untap cost unattributable, the verifier abstains.
    ambiguous = _entry("asr", "Ambiguous Rock",
                       provides=[("mana_add", 3, "mana", "Add {C}{C}{C", "deterministic")],
                       events=["untap"], activated=["{T}", "{3}", "{1}"], mana_cost="{3}")
    assert V.MemberModel(ambiguous).untap_cost() is None
    v = V.verify_candidate([ambiguous, forsaken()], in_curated=False)
    assert not (v and v.closes), "unattributable untap cost must abstain, not close"


def test_single_priced_untap_still_attributes():
    # The attribution guard must not over-fire: Basalt has exactly one priced
    # (non-{T}) activated cost, {3}, so it is still read as the untap cost and the
    # real Basalt + Forsaken loop still closes.
    assert V.MemberModel(basalt()).untap_cost() == 3


# --------------------------------------------------------------------------- #
# N2 — blink_untap_mana requires a STRICT mana surplus (DEC-511, QE-4)         #
# --------------------------------------------------------------------------- #
def _blinker(cost):
    return _entry("blk", "Cheap Blinker",
                  provides=[("blink", 1, "blink", "exile then return it", "deterministic")],
                  activated=[cost], mana_cost="{3}")


def _etb_untap(n):
    return _entry("dst", "Untapper Drake",
                  provides=[("etb_trigger", 1, "etb", "when it enters", "deterministic"),
                            ("untap_permanent", n, "untap", "untap up to %d land(s)" % n, "deterministic")],
                  mana_cost="{4}")


def test_blink_break_even_is_not_infinite_mana():
    # Reviewer's synthetic N2 false positive: blink costs {1}, ETB untaps 1 land =>
    # net 0 mana per cycle. Break-even is a sustainable engine, NOT infinite mana;
    # the verifier must abstain (needs lands > blink_cost, not >=).
    v = V.verify_candidate([_blinker("{1}"), _etb_untap(1)], in_curated=False)
    assert not (v and v.closes), "break-even blink must never verify as infinite mana"


def test_blink_strict_surplus_closes_infinite_mana():
    # Boundary check: blink {1}, ETB untaps 2 lands => strict +1 mana per cycle =>
    # genuine infinite mana. Locks the > boundary from the other side.
    v = V.verify_candidate([_blinker("{1}"), _etb_untap(2)], in_curated=False)
    assert v is not None and v.closes
    assert v.template == "blink_untap_mana" and v.loop_class == "infinite"
    assert v.ledger["mana"] == 1


# --------------------------------------------------------------------------- #
# N3 — command-zone guard (IN-4, DEC-511)                                      #
# --------------------------------------------------------------------------- #
def test_command_zone_guard_emitted_for_commander_member():
    b = basalt()
    v = V.verify_candidate([b, forsaken()], in_curated=False, commander_oids={b["oracle_id"]})
    assert "command_zone" in v.prerequisites["guards"]


def test_no_command_zone_guard_without_commander():
    v = V.verify_candidate([basalt(), forsaken()], in_curated=False)
    assert "command_zone" not in v.prerequisites["guards"]


# --------------------------------------------------------------------------- #
# N4 — member ordering is deterministic (DB-5, DEC-511)                        #
# --------------------------------------------------------------------------- #
def test_member_order_is_oracle_id_sorted_regardless_of_input_order():
    a = V.verify_candidate([basalt(), forsaken()], in_curated=False).to_dict()
    b = V.verify_candidate([forsaken(), basalt()], in_curated=False).to_dict()
    assert a == b  # input order must not affect provenance.members or trace


# --------------------------------------------------------------------------- #
# Corroboration vs novel (DB-7 / DC-6)                                         #
# --------------------------------------------------------------------------- #
def test_corroboration_is_not_novel():
    v = V.verify_candidate([basalt(), forsaken()], in_curated=True)
    assert v.closes and not v.novel_eligible  # curated => corroboration, not novel


def test_closing_loop_not_curated_is_not_novel():
    # Plan step 1, row 1: the novel gate is empty, so a closing loop Spellbook does
    # not list is a computed loop, never a verified novel one.
    v = V.verify_candidate([basalt(), forsaken()], in_curated=False)
    assert v.closes and not v.novel_eligible


# --------------------------------------------------------------------------- #
# Provenance gate (plan decision 6b)                                           #
# --------------------------------------------------------------------------- #
def test_provenance_gate_caps_llm_amplifier():
    # The amplifier's mana_add is LLM-sourced => the gate must demote a would-be
    # Tier-B loop to Tier C with an explicit cap reason, never verify it.
    f = forsaken()
    for it in f["provides"]:
        if it["feature"] == "mana_add":
            it["provenance"] = "llm"
    v = V.verify_candidate([basalt(), f], in_curated=False)
    assert v is not None
    assert not v.closes and v.tier_capped is not None
    assert "provenance gate" in v.tier_capped and not v.novel_eligible


def test_deterministic_amplifier_not_capped():
    v = V.verify_candidate([basalt(), forsaken()], in_curated=False)
    assert v.tier_capped is None


# --------------------------------------------------------------------------- #
# CLOSE_SAFE backstop + sac-recursion abstention (QE-4)                        #
# --------------------------------------------------------------------------- #
def test_sac_recursion_never_closes():
    outlet = _entry("altar", "Ashnod's Altar",
                    provides=[("mana_add", 2, "mana", "Add {C}{C", "deterministic"),
                              ("sac_outlet", 1, "sacrifice", "Sacrifice a creature:", "deterministic")],
                    events=["sacrifice"], activated=["Sacrifice a creature"], mana_cost="{3}")
    fodder = _entry("skel", "Reassembling Skeleton",
                    provides=[("sac_fodder", 1, "sacrifice", "return", "deterministic")],
                    activated=["{1}{B}"], mana_cost="{1}{B}")
    payoff = _entry("blood", "Blood Artist",
                    provides=[("dies_trigger", 1, "dies", "dies", "deterministic"),
                              ("drain", 1, "drain", "loses 1 life", "deterministic")],
                    triggers=["Whenever this creature or another creature dies"],
                    events=["dies"], mana_cost="{1}{B}")
    v = V.verify_candidate([outlet, fodder, payoff], in_curated=False)
    assert v is not None and v.template == "sac_recursion"
    assert not v.closes  # unsound to price the return cost => never verify
    assert v.loop_class == "engine"
    assert v.deficit and v.deficit[0]["shortfall"] is None  # KB-gap abstention


# --------------------------------------------------------------------------- #
# Prerequisites (PR-3): ordering optimisation + guard set (IN-4)               #
# --------------------------------------------------------------------------- #
def test_prerequisites_ordering_and_guards():
    v = V.verify_candidate([basalt(), forsaken()], in_curated=False)
    pr = v.prerequisites
    # Best ordering taps for mana BEFORE paying the untap, so no floating mana is
    # required to start (min initial stock 0).
    assert pr["minInitialMana"] == 0
    assert "ordering" in pr and pr["ordering"]
    # Guard set carries both members' guards (summoning-sickness + control).
    assert "summoning_sick" in pr["guards"] and "control_requirement" in pr["guards"]


def test_ordering_optimisation_minimises_stock():
    # A synthetic loop that must pay 2 before producing 3 under the WORST ordering,
    # but 0 under the best (produce first). The optimiser must find 0.
    rock = _entry("r", "Rock",
                  provides=[("mana_add", 3, "mana", "Add {C}{C}{C", "deterministic")],
                  events=["untap"], activated=["{T}", "{2}"], mana_cost="{2}")
    amp = forsaken()
    v = V.verify_candidate([rock, amp], in_curated=False)
    assert v.prerequisites["minInitialMana"] == 0


# --------------------------------------------------------------------------- #
# Provenance chain (DB-6) + result types (RT-1)                                #
# --------------------------------------------------------------------------- #
def test_provenance_chain_records_versions():
    v = V.verify_candidate([basalt(), forsaken()], in_curated=False)
    p = v.provenance
    assert p["ontologyVersion"] == "1.0.1"
    assert p["extractorVersion"] == "det-1.0.1"
    assert len(p["members"]) == 2
    assert "deterministic" in p["gate"]


# --------------------------------------------------------------------------- #
# Mana parsing                                                                 #
# --------------------------------------------------------------------------- #
def test_parse_mana():
    assert V.parse_mana("{3}") == 3
    assert V.parse_mana("{1}{B}") == 2
    assert V.parse_mana("{W}{U}{B}{R}{G}") == 5
    assert V.parse_mana("{C}{C}") == 2
    assert V.parse_mana("{X}") is None            # X is unpriceable
    assert V.parse_mana("Sacrifice a creature") is None  # non-mana component
    assert V.parse_mana("{T}") is None            # tap is not pure mana
    assert V.parse_mana("{G}, {T}") is None       # mana + tap => not pure mana
    assert V.parse_mana("") is None


# --------------------------------------------------------------------------- #
# Determinism (DB-5)                                                           #
# --------------------------------------------------------------------------- #
def test_determinism():
    a = V.verify_candidate([basalt(), forsaken()], in_curated=False).to_dict()
    b = V.verify_candidate([basalt(), forsaken()], in_curated=False).to_dict()
    assert a == b


def test_no_template_returns_none():
    plain = _entry("x", "Vanilla Bear",
                   provides=[("draw", 1, "draw", "draw a card", "deterministic")])
    assert V.verify_candidate([plain], in_curated=False) is None


# --------------------------------------------------------------------------- #
# Graveyard-return loop template (DEC-526)                                     #
# --------------------------------------------------------------------------- #
# Loop qualifiers (plan mtg-combo-lab-verifier-step-2, rows 1 and 2) as the
# extractor writes them, read off each synthetic card's text below.
_GR_QUALIFIER_ROLE = {"etb_reanimate": "reanimator", "aura_fetch": "reanimator",
                      "death_return": "death_return", "exile_until_leaves": "exile_until_leaves"}
_OUTLET_Q = {"activation_condition": "none", "transfers_control": False,
             "needs_untapped": False, "face": "front"}


def _gr(oid, name, type_line, mv, *, provides=(), activated=(), guards=(), qualifiers=None):
    e = _entry(oid, name, provides=provides, activated=activated, guards=guards)
    e["type_line"] = type_line
    e["costs"]["mana_value"] = mv
    for it in e["provides"]:
        role = _GR_QUALIFIER_ROLE.get(it["feature"])
        if role and qualifiers and role in qualifiers:
            it["qualifiers"] = copy.deepcopy(qualifiers[role])
    for rec in e["costs"]["activated"]:
        rec["line"] = rec["cost"] + ": Scry 1."
        rec["qualifiers"] = dict(_OUTLET_Q)
    return e


def _reanimator(oid="suntitan", name="Sun Titan", bound=3, coven=False):
    # "Whenever this creature enters or attacks, you may return target permanent
    # card with mana value 3 or less from your graveyard to the battlefield."
    # (Redemption Choir: "Coven — ... if you control three or more creatures with
    # different powers, return target permanent card ...")
    return _gr(oid, name, "Creature — Giant", 6, guards=(["coven"] if coven else []),
               provides=[("etb_trigger", 1, "etb", "When this creature enters", "deterministic"),
                         ("etb_reanimate", bound, "reanimate",
                          "return target permanent card with mana value %d or less" % bound,
                          "deterministic")],
               qualifiers={"reanimator": {"returns": ["permanent"],
                                          "condition": "coven" if coven else "none",
                                          "from_zones": ["graveyard"], "life_cost": "none"}})


def _aura_fetcher(oid="boon", name="Boonweaver Giant", bound=99):
    # "... search your graveyard, hand, and/or library for an Aura card and put it
    # onto the battlefield attached to this creature."
    return _gr(oid, name, "Creature — Giant Monk", 7,
               provides=[("etb_trigger", 1, "etb", "When this creature enters", "deterministic"),
                         ("aura_fetch", bound, "aura_fetch",
                          "search your library for an Aura card and put it onto the battlefield attached",
                          "deterministic")],
               qualifiers={"reanimator": {"returns": ["aura"], "condition": "none",
                                          "from_zones": ["graveyard", "hand"],
                                          "life_cost": "none"}})


def _death_aura(oid="necro", name="Necrogen Communion", mv=2, aura=True):
    # "When enchanted creature dies, return that card to the battlefield under
    # your control." (the Aura goes to the graveyard as the creature dies)
    return _gr(oid, name, "Enchantment — Aura" if aura else "Enchantment", mv,
               provides=[("death_return", 1, "death_return",
                          "When enchanted creature dies, return that card to the battlefield",
                          "deterministic")],
               qualifiers={"death_return": {"return_on": "dies", "creature_returns_to": "battlefield",
                                            "reachable_zones": ["graveyard"],
                                            "returns_tapped": False}})


def _exile_creature(oid="werefox", name="Werefox Bodyguard", mv=3):
    # "When this creature enters, exile up to one other target non-Fox creature
    # until this creature leaves the battlefield."
    return _gr(oid, name, "Creature — Elf Fox Knight", mv,
               provides=[("etb_trigger", 1, "etb", "When this creature enters", "deterministic"),
                         ("exile_until_leaves", 1, "exile_return",
                          "exile up to one other target non-Fox creature until this creature leaves",
                          "deterministic")],
               qualifiers={"exile_until_leaves": {"exile_on": "enters", "exile_subject": "restricted",
                                                  "exile_excludes": ["Fox"], "return_on": "leaves"}})


def _free_sac(oid="viscera", name="Viscera Seer"):
    # "Sacrifice a creature: Scry 1."
    return _gr(oid, name, "Creature — Vampire Wizard", 1,
               activated=["Sacrifice a creature"],
               provides=[("sac_outlet", 1, "sacrifice", "Sacrifice a creature:", "deterministic")])


def test_graveyard_return_closes_infinite_death_triggers():
    v = V.verify_candidate([_reanimator(), _death_aura(), _free_sac()], in_curated=False)
    assert v is not None and v.closes
    assert v.template == "graveyard_return"
    assert v.loop_class == "infinite" and v.k == 0
    assert v.result_types == ["infinite_death_triggers"]
    assert v.accumulators == ["death_triggers"]
    assert not v.novel_eligible  # not curated, but the novel gate is closed (plan step 1, row 1)


def test_graveyard_return_respects_mv_bound():
    # Shepherd-class bound 2 cannot re-fetch a mana-value-3 partner ⇒ no close.
    v = V.verify_candidate(
        [_reanimator("shep", "Shepherd of the Cosmos", bound=2),
         _death_aura("gift", "Gift of Immortality", mv=3), _free_sac()],
        in_curated=False)
    assert not (v and v.closes)


def test_graveyard_return_needs_free_sac_outlet():
    # No free creature-sac outlet ⇒ the loop cannot iterate ⇒ no verdict.
    v = V.verify_candidate([_reanimator(), _death_aura()], in_curated=False)
    assert v is None


def test_graveyard_return_exile_creature_loop_closes():
    v = V.verify_candidate([_reanimator(), _exile_creature(), _free_sac()], in_curated=False)
    assert v is not None and v.closes and v.template == "graveyard_return"


def test_aura_fetcher_requires_aura_partner():
    # An aura-fetch reanimator closes with a death-return AURA …
    v = V.verify_candidate([_aura_fetcher(), _death_aura(aura=True), _free_sac()], in_curated=False)
    assert v is not None and v.closes
    # … but NOT with a plain (non-Aura) enchantment death-return (Angelic Renewal class) …
    v2 = V.verify_candidate(
        [_aura_fetcher(), _death_aura("ang", "Angelic Renewal", mv=2, aura=False), _free_sac()],
        in_curated=False)
    assert not (v2 and v2.closes)
    # … and NOT with an exile-until-leaves creature (it can only re-fetch an Aura).
    v3 = V.verify_candidate([_aura_fetcher(), _exile_creature(), _free_sac()], in_curated=False)
    assert not (v3 and v3.closes)


def test_coven_reanimator_abstains():
    v = V.verify_candidate(
        [_reanimator("redemption", "Redemption Choir", bound=3, coven=True),
         _death_aura(), _free_sac()],
        in_curated=False)
    assert v is not None and v.template == "graveyard_return"
    assert not v.closes and v.loop_class == "engine"
    assert v.deficit and v.deficit[0]["shortfall"] is None  # guarded abstain (QE-4)
    assert not v.novel_eligible


def test_free_creature_sac_excludes_mana_tap_and_non_creature():
    # Mana-gated, tap-gated, or artifact-only sac outlets are NOT free creature sacs.
    mana_sac = _gr("ms", "Costly Sac", "Creature — Zombie", 2,
                   activated=["{1}, Sacrifice a creature"],
                   provides=[("sac_outlet", 1, "sacrifice", "Sacrifice a creature:", "deterministic")])
    tap_sac = _gr("ts", "Tap Sac", "Creature — Zombie", 2,
                  activated=["{T}, Sacrifice a creature"],
                  provides=[("sac_outlet", 1, "sacrifice", "Sacrifice a creature:", "deterministic")])
    artifact_sac = _gr("as", "Ironworks", "Artifact", 2,
                       activated=["Sacrifice an artifact"],
                       provides=[("sac_outlet", 1, "sacrifice", "Sacrifice an artifact:", "deterministic")])
    assert not V.MemberModel(mana_sac).free_creature_sac()
    assert not V.MemberModel(tap_sac).free_creature_sac()
    assert not V.MemberModel(artifact_sac).free_creature_sac()
    assert V.MemberModel(_free_sac()).free_creature_sac()
    # None of these complete a graveyard-return loop for the reanimator + aura pair.
    for bad in (mana_sac, tap_sac, artifact_sac):
        v = V.verify_candidate([_reanimator(), _death_aura(), bad], in_curated=False)
        assert v is None or not v.closes


def _extract(name, type_line, oracle, mana_cost, cmc):
    """Real deterministic extraction (build_combo_kb) → a full KB entry, so the
    extraction-level fixes (DEC-530 F1) are exercised end-to-end through
    verify_candidate, not hand-waved with a pre-shaped synthetic entry."""
    card = {"name": name, "type_line": type_line, "oracle_text": oracle,
            "mana_cost": mana_cost, "cmc": cmc, "oracle_id": name,
            "color_identity": []}
    return build.build_entry(card, _ONT, "v")


def test_graveyard_return_opponent_restricted_exiler_never_closes():  # DEC-530 F1
    # Fairgrounds Warden exiles only a creature AN OPPONENT controls — it can never
    # exile the loop's own reanimator, so the extractor must not tag it and the loop
    # must not close. (Repro: Sun Titan + Fairgrounds Warden + Viscera Seer.)
    warden = _extract(
        "Fairgrounds Warden", "Creature — Human Soldier",
        "When this creature enters, exile target creature an opponent controls "
        "until this creature leaves the battlefield.", "{2}{W}", 3.0)
    assert not any(i["feature"] == "exile_until_leaves" for i in warden["provides"])
    v = V.verify_candidate([_reanimator(), warden, _free_sac()], in_curated=False)
    assert v is None or not v.closes
    # An any-target exiler (Fiend Hunter) with the SAME structure still closes.
    hunter = _extract(
        "Fiend Hunter", "Creature — Human Cleric",
        "When this creature enters, you may exile another target creature.\n"
        "When this creature leaves the battlefield, return the exiled card to the "
        "battlefield under its owner's control.", "{1}{W}{W}", 3.0)
    v2 = V.verify_candidate([_reanimator(), hunter, _free_sac()], in_curated=False)
    assert v2 is not None and v2.closes and v2.template == "graveyard_return"


def test_free_creature_sac_excludes_self_only_saccers():  # DEC-530 F2
    # 'Sacrifice this creature' can fire once on the outlet itself — it cannot be the
    # loop's repeatable free outlet for the OTHER creatures. (Repro: Sun Titan +
    # Fiend Hunter + Children of Korlis.)
    korlis = _gr("korlis", "Children of Korlis", "Creature — Human Rebel", 3,
                 activated=["Sacrifice this creature"],
                 provides=[("sac_outlet", 1, "sacrifice",
                            "Sacrifice this creature:", "deterministic")])
    elder = _gr("elder", "Sakura-Tribe Elder", "Creature — Snake Shaman", 2,
                activated=["Sacrifice this creature"],
                provides=[("sac_outlet", 1, "sacrifice",
                           "Sacrifice this creature:", "deterministic")])
    assert not V.MemberModel(korlis).free_creature_sac()
    assert not V.MemberModel(elder).free_creature_sac()
    # A generic 'Sacrifice a creature' outlet is still accepted.
    assert V.MemberModel(_free_sac()).free_creature_sac()
    # Neither self-saccer completes a graveyard-return loop.
    for bad in (korlis, elder):
        v = V.verify_candidate([_reanimator(), _exile_creature(), bad], in_curated=False)
        assert v is None or not v.closes


def test_graveyard_return_corroboration_not_novel():
    v = V.verify_candidate([_reanimator(), _death_aura(), _free_sac()], in_curated=True)
    assert v.closes and not v.novel_eligible


# =========================================================================== #
# Combo Lab step 1 (plan of 2026-12-10, owner-approved): no false "verified"  #
# and no false "loop closed". These cases run on the committed KB entries     #
# (data/combo-kb/entries), the input both builders read, through the          #
# functions the builders call: enumerate_verification_candidates and          #
# verify_candidate (build_tier_b_candidates.build_deck), is_candidate_member  #
# (build_tier_b_index), and build_deck itself. The card text quoted with each #
# case gives the mechanics; the owner's decisions give the labels and the     #
# buckets.                                                                    #
# =========================================================================== #
_KB_CACHE: dict = {}


def _kb():
    if not _KB_CACHE:
        by_oid, name_to_oid = V.load_raw_kb_index()
        _KB_CACHE.update(by_oid=by_oid, name_to_oid=name_to_oid)
    return _KB_CACHE


def kb_card(name):
    """The committed KB entry of a card, by its full name (a copy)."""
    kb = _kb()
    for key in SYN.name_keys(name):
        if key in kb["name_to_oid"]:
            return copy.deepcopy(kb["by_oid"][kb["name_to_oid"][key]])
    raise AssertionError(f"{name} has no KB entry")


def _group_names(groups):
    return sorted(sorted(e["name"] for e in g) for g in groups)


# Basalt Monolith: "{T}: Add {C}{C}{C}." / "{3}: Untap this artifact."
# Taps for 3 and untaps for 3: net 0, one mana short of a gain.

# Amplifier candidates: a trigger "Whenever you tap a permanent for ..." with no
# further qualifier. A typed subject never counts, nor mana evidence alone.
TYPED_OR_TRIGGERLESS_AMPLIFIERS = [
    # "Whenever you tap a Swamp for mana, add an additional {B}."
    "Crypt Ghast",
    # "Whenever you tap a land creature for mana, add an additional {G}."
    "Autumn Willow, Harmony",
    # "{T}, Remove any number of charge counters from this artifact: Add {B},
    # then add an additional {B} for each charge counter removed this way."
    "Black Mana Battery",
]


@pytest.mark.parametrize("amp", TYPED_OR_TRIGGERLESS_AMPLIFIERS)
def test_typed_or_triggerless_amplifier_is_no_candidate(amp):
    groups = V.enumerate_verification_candidates([kb_card("Basalt Monolith"), kb_card(amp)])
    assert _group_names(groups) == [["Basalt Monolith"]]


@pytest.mark.parametrize("amp", TYPED_OR_TRIGGERLESS_AMPLIFIERS)
def test_typed_or_triggerless_amplifier_closes_no_loop(amp):
    v = V.verify_candidate([kb_card("Basalt Monolith"), kb_card(amp)], in_curated=False)
    # (closes, shortfalls, amplifier named in the trace): the trace lists only
    # amplifiers counted.
    assert (v.closes, [d["shortfall"] for d in v.deficit], any(amp in line for line in v.trace)) == (
        False,
        [1],
        False,
    )


# The index builder's seeds: these cards were seeds only as amplifiers. The
# first seven are in no Spellbook combo, so their records leave the index;
# the other six stay as curated-combo bystanders.
AMPLIFIER_ONLY_SEEDS = [
    "Black Mana Battery",  # "Add {B}, then add an additional {B} for each charge counter ..."
    "Blue Mana Battery",  # "Add {U}, then add an additional {U} ..."
    "Green Mana Battery",  # "Add {G}, then add an additional {G} ..."
    "Red Mana Battery",  # "Add {R}, then add an additional {R} ..."
    "White Mana Battery",  # "Add {W}, then add an additional {W} ..."
    "Snowfall",  # "Whenever an Island is tapped for mana, its controller may add an additional {U}."
    "Ultima, Origin of Oblivion",  # "Whenever you tap a land for {C}, add an additional {C}."
    "Crypt Ghast",  # "Whenever you tap a Swamp for mana, add an additional {B}."
    "Leyline of Abundance",  # "Whenever you tap a creature for mana, add an additional {G}."
    "Nirkana Revenant",  # "Whenever you tap a Swamp for mana, add an additional {B}."
    "Nissa, Who Shakes the World",  # "Whenever you tap a Forest for mana, add an additional {G}."
    "Pyre Rhymer // Molten Tide",  # "whenever you tap a Mountain for mana, add an additional {R}."
    "Rikala, Homarid King",  # "Whenever you tap an Island for mana, if there are three or more ..."
]


@pytest.mark.parametrize("name", AMPLIFIER_ONLY_SEEDS)
def test_index_builder_drops_typed_and_triggerless_amplifier_seeds(name):
    assert not BTI.is_candidate_member(V.MemberModel(kb_card(name), gate=True))


def test_forsaken_monument_stays_an_amplifier_for_basalt():
    # Control. Forsaken Monument: "Whenever you tap a permanent for {C}, add an
    # additional {C}." Basalt Monolith taps for {C}{C}{C}: 3 + 1 - 3 = +1 a cycle.
    monument = kb_card("Forsaken Monument")
    groups = V.enumerate_verification_candidates([kb_card("Basalt Monolith"), monument])
    v = V.verify_candidate([kb_card("Basalt Monolith"), monument], in_curated=True)
    assert (
        BTI.is_candidate_member(V.MemberModel(monument, gate=True)),
        _group_names(groups),
        v.closes,
        v.ledger,
        any("Forsaken Monument" in line for line in v.trace),
    ) == (True, [["Basalt Monolith", "Forsaken Monument"]], True, {"mana": 1}, True)


def test_amplifier_naming_c_does_not_apply_to_a_rock_without_c():
    # Staff of Compleation: "{T}, Pay 2 life: Add one mana of any color." /
    # "{5}: Untap this artifact." Its mana text shows no {C}, so Forsaken
    # Monument ("Whenever you tap a permanent for {C}, ...") adds nothing:
    # 1 - 5 = -4 a cycle, 5 short of a gain.
    staff, monument = kb_card("Staff of Compleation"), kb_card("Forsaken Monument")
    groups = V.enumerate_verification_candidates([staff, monument])
    v = V.verify_candidate([staff, monument], in_curated=False)
    assert (
        _group_names(groups),
        v.closes,
        [d["shortfall"] for d in v.deficit],
        any("Forsaken Monument" in line for line in v.trace),
    ) == ([["Staff of Compleation"]], False, [5], False)


# Free outlets. Sun Titan ("Whenever this creature enters or attacks, you may
# return target permanent card with mana value 3 or less from your graveyard to
# the battlefield.") and Necrogen Communion (mana value 2; "When enchanted
# creature dies, return that card to the battlefield under your control.")
# close a loop with a repeatable free creature sacrifice outlet.
def _closes_with_titan_and_communion(outlet):
    v = V.verify_candidate(
        [kb_card("Sun Titan"), kb_card("Necrogen Communion"), outlet], in_curated=False
    )
    return v is not None and v.closes


def _without_guard(entry, guard):
    entry["guards"] = [g for g in entry["guards"] if g.get("guard") != guard]
    return entry


def _with_guard(entry, guard, provenance="deterministic"):
    entry["guards"] = list(entry["guards"]) + [{"guard": guard, "provenance": provenance}]
    return entry


def _guard_provenance(entry, guard, provenance):
    for g in entry["guards"]:
        if g.get("guard") == guard:
            g["provenance"] = provenance
    return entry


NOT_FREE_OUTLETS = {
    # once per turn
    "Rakdos, the Muscle": lambda: kb_card("Rakdos, the Muscle"),
    # "Sacrifice another creature: Rakdos gains indestructible until end of
    # turn. Tap it. Activate only once each turn."
    # the four condition prefixes
    "Loot, the Anomaly": lambda: kb_card("Loot, the Anomaly"),
    # "Threshold — Sacrifice another creature or planeswalker: ..."
    "Reaper of Flight Moonsilver": lambda: kb_card("Reaper of Flight Moonsilver"),
    # "Delirium — Sacrifice another creature: ..."
    "Chittering Skitterling without its once-per-turn guard": lambda: _without_guard(
        kb_card("Chittering Skitterling"), "once_per_turn"
    ),
    # "Corrupted — Sacrifice an artifact or creature: ..." (the guard is removed
    # so that the prefix alone decides)
    "Broadside Bombardiers": lambda: kb_card("Broadside Bombardiers"),
    # "Boast — Sacrifice another creature or artifact: ..."
    # a typed cost: subtype, colour, "with ..." quality
    "Atogatog": lambda: kb_card("Atogatog"),  # "Sacrifice an Atog creature: ..."
    "Heroism": lambda: kb_card("Heroism"),  # "Sacrifice a white creature: ..."
    "Towering Titan": lambda: kb_card("Towering Titan"),  # "Sacrifice a creature with defender: ..."
    # more than one creature
    "Tooth and Claw": lambda: kb_card("Tooth and Claw"),  # "Sacrifice two creatures: ..."
    "Voldaren Pariah // Abolisher of Bloodlines": lambda: kb_card(
        "Voldaren Pariah // Abolisher of Bloodlines"
    ),  # "Sacrifice three other creatures: Transform this creature."
    # a life payment
    "Yawgmoth, Thran Physician": lambda: kb_card("Yawgmoth, Thran Physician"),
    # "Pay 1 life, Sacrifice another creature: ..."
    "Razaketh, the Foulblooded": lambda: kb_card("Razaketh, the Foulblooded"),
    # "Pay 2 life, Sacrifice another creature: ..."
    "Warren Soultrader": lambda: kb_card("Warren Soultrader"),
    # "Pay 1 life, Sacrifice another creature: ..."
    "Ellie, Vengeful Hunter": lambda: kb_card("Ellie, Vengeful Hunter"),
    # "Pay 2 life, Sacrifice another creature: ..."
    # the guard is per card: a once-per-turn limit on another ability drops the
    # outlet. No KB card has that shape, so Viscera Seer gets such a guard.
    "Viscera Seer with a once-per-turn guard from another ability": lambda: _with_guard(
        kb_card("Viscera Seer"), "once_per_turn"
    ),
    # the guard is read whatever its provenance
    "Rakdos, the Muscle with an llm-sourced guard": lambda: _guard_provenance(
        kb_card("Rakdos, the Muscle"), "once_per_turn", "llm"
    ),
}


@pytest.mark.parametrize("case", sorted(NOT_FREE_OUTLETS))
def test_outlet_that_is_not_free_closes_no_loop(case):
    assert not _closes_with_titan_and_communion(NOT_FREE_OUTLETS[case]())


@pytest.mark.parametrize(
    "outlet",
    [
        "Viscera Seer",  # "Sacrifice a creature: Scry 1."
        "Elder Arthur Maxson",  # "Blind Betrayal — Sacrifice another creature: ..."
        "Bartolomé del Presidio",  # "Sacrifice another creature or artifact: ..."
    ],
)
def test_free_outlet_still_closes_the_loop(outlet):
    # Control: every form accepted before this step, other than those above,
    # stays accepted; a flavour word is no condition.
    assert _closes_with_titan_and_communion(kb_card(outlet))


# The novel gate is empty: a loop Spellbook does not list is never verified.
@pytest.mark.parametrize(
    "cards",
    [
        ["Basalt Monolith", "Forsaken Monument"],
        ["Sun Titan", "Necrogen Communion", "Viscera Seer"],
    ],
)
def test_closing_loop_spellbook_does_not_list_is_never_novel(cards):
    v = V.verify_candidate([kb_card(n) for n in cards], in_curated=False)
    assert (v.closes, v.novel_eligible) == (True, False)


def test_closing_blink_loop_spellbook_does_not_list_is_never_novel():
    # The third CLOSE_SAFE template, blink_untap_mana. No pair of KB cards closes
    # it today (134 blink cards x 67 ETB-untap cards, counted with the provenance
    # gate applied as the verifier reads them; 0 closing), so the synthetic pair
    # of the N2 tests stands in: a {1} blink of a creature whose ETB untaps 2
    # lands nets +1 mana a cycle.
    v = V.verify_candidate([_blinker("{1}"), _etb_untap(2)], in_curated=False)
    assert (v.closes, v.template, v.novel_eligible) == (True, "blink_untap_mana", False)


def _build(tmp_path, monkeypatch, cards, listed):
    """build_deck over a deck folder holding these cards, with these card sets
    as the Spellbook combos it includes."""
    deck_dir = tmp_path / "commanders" / "test-deck"
    deck_dir.mkdir(parents=True)
    (deck_dir / "deck.json").write_text(json.dumps({"decklist": [{"name": n} for n in cards]}))
    (deck_dir / "spellbook-combos.json").write_text(
        json.dumps({"included": [{"cards": [{"name": n} for n in combo]} for combo in listed]})
    )
    monkeypatch.setattr(BTC, "COMMANDERS", str(tmp_path / "commanders"))
    monkeypatch.setattr(BTC, "EDHREC_DIR", str(tmp_path / "no-edhrec"))
    kb = _kb()
    ctx = {
        "by_oid": kb["by_oid"],
        "name_to_oid": kb["name_to_oid"],
        "weights": V.load_rank_weights(),
        "corpus_version": "c",
        "ontology_version": "o",
        "extractor_version": "x",
        "generated_at": "c",
    }
    return BTC.build_deck("test-deck", ctx)


def test_builder_files_an_unlisted_closing_loop_as_computed_never_novel(tmp_path, monkeypatch):
    out = _build(tmp_path, monkeypatch, ["Basalt Monolith", "Forsaken Monument"], listed=[])
    assert (
        out["verifiedNovel"],
        out["counts"]["verifiedNovel"],
        [(r["cards"], r["closes"]) for r in out["engines"]],
    ) == ([], 0, [(["Basalt Monolith", "Forsaken Monument"], True)])


def test_listed_combo_the_model_leaves_short_is_an_abstention(tmp_path, monkeypatch):
    # Owner decision 2: Basalt Monolith + Mesmeric Orb is Spellbook combo
    # 4131-4684 (infinite self-mill); the model reads a 1-mana leak. The listed
    # combo is the better authority, so its deficit is not shown. Basalt alone
    # (not listed) stays a near-miss, 1 mana short.
    out = _build(
        tmp_path,
        monkeypatch,
        ["Basalt Monolith", "Mesmeric Orb"],
        listed=[["Basalt Monolith", "Mesmeric Orb"]],
    )
    assert (
        out["verifiedCorroborated"],
        [(r["cards"], [d["shortfall"] for d in r["deficit"]]) for r in out["engines"]],
        out["counts"]["kbGapAbstentions"],
    ) == ([], [(["Basalt Monolith"], [1])], 1)


def test_listed_combo_the_model_closes_stays_corroborated(tmp_path, monkeypatch):
    # Control: only listed loops that do not close are rerouted.
    out = _build(
        tmp_path,
        monkeypatch,
        ["Basalt Monolith", "Forsaken Monument"],
        listed=[["Basalt Monolith", "Forsaken Monument"]],
    )
    assert (
        [r["cards"] for r in out["verifiedCorroborated"]],
        out["engines"],
        out["counts"]["kbGapAbstentions"],
    ) == ([["Basalt Monolith", "Forsaken Monument"]], [], 0)


def test_builder_pairs_an_amplifier_only_with_a_rock_it_applies_to(tmp_path, monkeypatch):
    # Plan row 3 through the builder. Basalt Monolith: "{T}: Add {C}{C}{C}." /
    # "{3}: Untap this artifact." Staff of Compleation: "{T}, Pay 2 life: Add one
    # mana of any color." / "{5}: Untap this artifact." Forsaken Monument:
    # "Whenever you tap a permanent for {C}, add an additional {C}." Basalt +
    # Monument nets 3 + 1 - 3 = +1 a cycle and closes. No combo is listed here, so
    # only the enumerator can form that pair, and the closing loop is filed under
    # engines (a computed loop, plan rows 1 and 5). Monument adds nothing to
    # Staff (no {C} in its mana text): Staff alone nets 1 - 5 = -4, 5 short of a
    # gain, a near-miss Spellbook does not list, filed under engines with no
    # Monument in its trace.
    out = _build(
        tmp_path,
        monkeypatch,
        ["Basalt Monolith", "Staff of Compleation", "Forsaken Monument"],
        listed=[],
    )
    assert (
        [(r["cards"], r["closes"]) for r in out["verifiedCorroborated"]],
        [
            (
                r["cards"],
                r["closes"],
                [d["shortfall"] for d in r["deficit"]],
                any("Forsaken Monument" in line for line in r["trace"]),
            )
            for r in out["engines"]
        ],
    ) == (
        [],
        [
            (["Basalt Monolith", "Forsaken Monument"], True, [], True),
            (["Staff of Compleation"], False, [5], False),
        ],
    )


def test_every_fleet_deck_ships_the_model_note():
    # Row 7: every deck of data/index.json has a committed tier-b-loops.json,
    # and its meta.note is MODEL_NOTE.
    notes = {}
    for deck_id in BTC.fleet_ids():
        path = Path(BTC.COMMANDERS) / deck_id / "tier-b-loops.json"
        notes[deck_id] = json.loads(path.read_text())["meta"]["note"] if path.exists() else None
    # The owner's wording (plan row 7), independent of the constant.
    for note in {n for n in notes.values() if n is not None}:
        assert "verified only where Commander Spellbook lists it" in note
        assert "computed by Laço's game model" in note
        assert "machine-verified" not in note
    assert notes == {deck_id: BTC.MODEL_NOTE for deck_id in BTC.fleet_ids()}



# =========================================================================== #
# Combo Lab step 2 (plan mtg-combo-lab-verifier-step-2, owner-approved        #
# 2026-12-11): loop qualifiers. Expected values come from the hand-read       #
# fixture tests/fixtures/loop_qualifiers.json (read off each card's oracle    #
# text, never from the extractor) and from the card text quoted with each     #
# worked example. The e2e (web/tests/combo-lab.spec.ts) drives the browser    #
# copy on a few pastes, and the parity fixture holds the Python result for    #
# every three-card paste of the population; each test below names what       #
# neither reaches. A Python test that only repeated an e2e paste was dropped  #
# (Karmic Guide + Ferocity of the Hunt + Viscera Seer: the e2e checks it in   #
# the browser copy, and the parity fixture ties the Python result to it).     #
# =========================================================================== #
import qe1_regression as Q  # noqa: E402

_FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "loop_qualifiers.json").read_text())
_ROLE_FEATURES = V.QUALIFIER_ROLE_FEATURES


_ROLES = (*_ROLE_FEATURES, "outlet")


def _kb_roles(entry):
    """The fixture roles a KB card has, read off the KB side (the Tier-B gate, as
    the verifier reads it): one per graveyard-return feature group it carries, and
    outlet when step 1's free-outlet rule accepts one of its abilities."""
    m = V.MemberModel(entry, gate=True)
    roles = [r for r, feats in _ROLE_FEATURES.items() if any(m.has_feature(f) for f in feats)]
    return roles + ["outlet"] if m.free_creature_sac() else roles


def _kb_qualifiers(entry, role):
    """What the KB records for this role: the qualifiers of the card's gated items
    of the role, read as the verifier reads them (one block, the same on each), or, for an
    outlet, the line and qualifiers of EVERY activated record step 1's free-outlet
    rule accepts, as a list."""
    if role == "outlet":
        recs = V.MemberModel(entry).free_sac_records()
        return [{"line": r.get("line"), **(r.get("qualifiers") or {})} for r in recs] or None
    m = V.MemberModel(entry, gate=True)  # the items the verifier reads
    blocks = [it.get("qualifiers") for it in m.provides + m.wants + m.ambient
              if it.get("feature") in _ROLE_FEATURES[role]]
    if not blocks:
        return None
    return blocks[0] if all(b == blocks[0] for b in blocks) else {"differs": blocks}


def _fixture_block(card, role):
    """The fixture's hand-read block for a role, without the quoted words. An entry
    holds one outlet block: no card in the KB has two abilities step 1's rule
    accepts, so the list has one item, and a card that gains a second accepted
    ability fails the check below until its fixture form is decided."""
    if role not in card:
        return None
    block = {k: v for k, v in card[role].items() if k != "text"}
    return [block] if role == "outlet" else block


_FIXTURE_CASES = sorted((c["name"], oid) for oid, c in _FIXTURE["cards"].items())


def test_the_fixture_check_reads_a_human_reviewed_item_as_the_verifier_does():
    """An edited card (no KB graveyard-return item is human-reviewed today), which no
    paste can reach: the check reads the items the verifier reads."""
    titan = kb_card("Sun Titan")
    for it in titan["provides"]:
        if it["feature"] == "etb_reanimate":
            it["provenance"] = "human-reviewed"
    want = {"returns": ["permanent"], "condition": "none", "from_zones": ["graveyard"], "life_cost": "none"}
    assert (_kb_roles(titan), _kb_qualifiers(titan, "reanimator"), V.MemberModel(titan).reanimator_q) == (
        ["reanimator"], want, want)


@pytest.mark.parametrize("name,oid", _FIXTURE_CASES)
def test_kb_qualifiers_equal_the_hand_read_fixture(name, oid):
    """The extractor's qualifiers against values read by hand (plan step 2, row 6):
    every role the KB card has, and every role the entry has, compared block by
    block. The extractor and the KB are Python build steps no e2e runs."""
    entry = _kb()["by_oid"].get(oid)
    assert entry is not None, f"{name}: the KB no longer holds this card"
    card = _FIXTURE["cards"][oid]
    roles = [r for r in _ROLES if r in _kb_roles(entry) or r in card]
    assert {r: _kb_qualifiers(entry, r) for r in roles} == {r: _fixture_block(card, r) for r in roles}


def _m(name):
    return V.MemberModel(kb_card(name))


# Worked pairs (plan row 3), each from the cards' text; R is the reanimator, P
# the partner. One or more per clause.
GR_PAIRS = [
    # common, returns: Karmic Guide "return target creature card"; Ferocity of
    # the Hunt is an "Enchantment — Aura", not a creature card.
    ("Karmic Guide", "Ferocity of the Hunt", "no"),
    # common, returns: Kami of Industry "return target artifact card"; Fiend
    # Hunter is a "Creature — Human Cleric".
    ("Kami of Industry", "Fiend Hunter", "no"),
    # common, returns: Hero of the Dunes "return target artifact or creature card
    # with mana value 3 or less"; Fiend Hunter is a creature, mana value 3.
    ("Hero of the Dunes", "Fiend Hunter", "closes"),
    # common, returns: Brotherhood Outcast "Return target Aura or Equipment card";
    # Fiend Hunter is no Aura; Necrogen Communion is.
    ("Brotherhood Outcast", "Fiend Hunter", "no"),
    ("Brotherhood Outcast", "Necrogen Communion", "closes"),
    # common, life: Phyrexian Delver "You lose life equal to that card's mana value."
    ("Phyrexian Delver", "Fiend Hunter", "no"),
    # condition: Nullpriest of Oblivion "if it was kicked" (kicker is not met by the loop)
    ("Nullpriest of Oblivion", "Fiend Hunter", "no"),
    # condition: Emptiness "if {W}{W} was spent to cast it"
    ("Emptiness", "Fiend Hunter", "no"),
    # condition: Redemption Choir "Coven — ... if you control three or more
    # creatures with different powers" -> guarded
    ("Redemption Choir", "Necrogen Communion", "guarded"),
    # condition: Renegade Rallier "Revolt — ... if a permanent left the battlefield
    # under your control this turn": the loop's own sacrifice meets it.
    ("Renegade Rallier", "Necrogen Communion", "closes"),
    # today's check, the mana-value bound: Shepherd of the Cosmos "mana value 2 or
    # less"; Gift of Immortality has mana value 3.
    ("Shepherd of the Cosmos", "Gift of Immortality", "no"),
    # death-return, zones: Journey to Eternity "return it to the battlefield ...,
    # then return this card to the battlefield transformed": never in the graveyard
    # when Sun Titan's trigger resolves.
    ("Sun Titan", "Journey to Eternity // Atzal, Cave of Eternity", "no"),
    # death-return, zones: Danitha "from your hand or graveyard"; Fool's Demise
    # "When this Aura is put into a graveyard from the battlefield, return it to
    # its owner's hand."
    ("Danitha, Benalia's Hope", "Fool's Demise", "closes"),
    # death-return, return_on: Angelic Renewal "Whenever a creature is put into
    # your graveyard from the battlefield, you may sacrifice this enchantment. If
    # you do, return that card to the battlefield."
    ("Sun Titan", "Angelic Renewal", "closes"),
    # entry-exile, subject any_creature: Fiend Hunter "exile another target creature"
    ("Karmic Guide", "Fiend Hunter", "closes"),
    # entry-exile, any_creature by a wider target: Hostage Taker "another target
    # creature or artifact"
    ("Karmic Guide", "Hostage Taker", "closes"),
    # entry-exile, own_creature: Phantom Steed "another target creature you control"
    ("Karmic Guide", "Phantom Steed", "closes"),
    # entry-exile, own_creature by a choice: Wormfang Drake "sacrifice it unless
    # you exile a creature you control other than this creature"
    ("Angel of Indemnity", "Wormfang Drake", "closes"),
    # entry-exile, restricted: Werefox Bodyguard "non-Fox creature"; Sun Titan is a Giant.
    ("Sun Titan", "Werefox Bodyguard", "closes"),
    # entry-exile, opponent_creature: Turncoat Kunoichi "choose target creature an
    # opponent controls. Exile that creature until this creature leaves"
    ("Sun Titan", "Turncoat Kunoichi", "no"),
    # entry-exile, other: Faceless Devourer "exile another target creature with shadow"
    ("Sun Titan", "Faceless Devourer", "no"),
    # entry-exile, exile_on: Grasping Giant "Whenever this creature becomes blocked
    # by a creature, exile that creature"; Lunarch Inquisitors "When this creature
    # transforms into Lunarch Inquisitors, ... exile"
    ("Karmic Guide", "Grasping Giant", "no"),
    ("Karmic Guide", "Avacynian Missionaries // Lunarch Inquisitors", "no"),
    # entry-exile, the partner is a creature: Journey to Nowhere is an Enchantment.
    ("Sun Titan", "Journey to Nowhere", "no"),
]


@pytest.mark.parametrize("r,p,want", GR_PAIRS)
def test_gr_compatible_worked_pairs(r, p, want):
    """The pair verdict itself, without an outlet, and the clause that decides it,
    which no paste shows (a paste shows a loop or nothing); the parity fixture only
    checks that the browser copy agrees with Python."""
    assert V.gr_compatible(_m(r), _m(p)) == want


def _set_q(entry, feature, **values):
    for it in entry["provides"]:
        if it["feature"] == feature:
            it["qualifiers"] = {**it["qualifiers"], **values}
    return entry


def test_restricted_subject_refuses_a_reanimator_of_an_excluded_subtype():
    """An edited card (no KB reanimator has a subtype a restricted partner excludes),
    which no paste can reach."""
    # Werefox Bodyguard "non-Fox creature": a Sun Titan that were a Fox cannot be exiled.
    titan = kb_card("Sun Titan")
    titan["type_line"] = "Creature — Giant Fox"
    assert V.gr_compatible(V.MemberModel(titan), _m("Werefox Bodyguard")) == "no"


def test_a_partner_reachable_only_from_the_hand_needs_a_reanimator_that_takes_the_hand():
    """An edited card (no KB partner is reachable from the hand only), which no paste
    can reach."""
    # Fool's Demise as it were if its trigger always resolved first: reachable
    # from the hand only. Danitha takes "from your hand or graveyard" and closes
    # through the hand; Brotherhood Outcast takes "from your graveyard" only.
    demise = _set_q(kb_card("Fool's Demise"), "death_return", reachable_zones=["hand"])
    assert V.gr_compatible(_m("Danitha, Benalia's Hope"), V.MemberModel(demise)) == "closes"
    assert V.gr_zone(_m("Danitha, Benalia's Hope"), V.MemberModel(demise)) == "hand"
    assert V.gr_compatible(_m("Brotherhood Outcast"), V.MemberModel(demise)) == "no"
    v = V.verify_candidate(
        [kb_card("Danitha, Benalia's Hope"), demise, kb_card("Viscera Seer")], in_curated=False)
    assert v.closes and any("from hand" in line for line in v.trace)


@pytest.mark.parametrize(
    "feature,values",
    [
        ("death_return", {"creature_returns_to": "hand"}),
        ("death_return", {"return_on": "other"}),
        ("death_return", {"returns_tapped": "unknown"}),
        ("death_return", {"reachable_zones": ["unknown"]}),
    ],
)
def test_a_death_return_partner_closes_only_with_known_battlefield_returns_on_death(feature, values):
    """Edited cards (no KB partner has these values), which no paste can reach."""
    communion = _set_q(kb_card("Necrogen Communion"), feature, **values)
    assert V.gr_compatible(_m("Sun Titan"), V.MemberModel(communion)) == "no"


def test_an_unknown_or_missing_qualifier_never_closes():
    """Edited cards (no KB card reads unknown or lacks its block), which no paste can
    reach."""
    titan = _set_q(kb_card("Sun Titan"), "etb_reanimate", condition="unknown")
    assert V.gr_compatible(V.MemberModel(titan), _m("Necrogen Communion")) == "no"
    bare = kb_card("Necrogen Communion")
    for it in bare["provides"]:
        it.pop("qualifiers", None)
    assert V.gr_compatible(_m("Sun Titan"), V.MemberModel(bare)) == "no"


# Outlets (plan row 4). Step 1's rule (free_creature_sac) still accepts each of
# these; the qualifier check on top of it refuses them.
REFUSED_OUTLETS = [
    # "Activate only if this card is suspended." (condition)
    "Greater Gargadon",
    # "Sacrifice a creature: Target opponent gains control of this artifact."
    "Jinxed Idol",
    "Jinxed Ring",
    # Ormendahl, the Corrupter "Sacrifice another creature: Draw a card." is the
    # back face; Jerren transforms into it.
    "Jerren, Corrupted Bishop // Ormendahl, the Corrupter",
    # Auras (front type line "Enchantment — Aura"): each leaves with the creature
    # it is attached to, the one the loop sacrifices or exiles each cycle.
    # "Sacrifice an untapped creature: Enchanted creature gets +2/+0 until end of turn."
    "Betrothed of Fire",
    # "Sacrifice a creature: Regenerate enchanted creature."
    "Dark Privilege",
    # 'Enchanted creature has flying and "Sacrifice a creature: This creature gets
    # +2/+1 until end of turn."'
    "Fallen Ideal",
]


@pytest.mark.parametrize("outlet", REFUSED_OUTLETS)
def test_outlet_refused_by_its_qualifiers(outlet):
    """Step 1's rule still accepts each outlet (the fixture guard selects with it)
    while the loop refuses it: function-level reads no paste shows, and the
    refusal for outlets the e2e does not paste (Jinxed Idol, Jinxed Ring, Jerren,
    Dark Privilege, Fallen Ideal)."""
    assert (_m(outlet).free_creature_sac(), _m(outlet).is_loop_outlet(),
            _closes_with_titan_and_communion(kb_card(outlet))) == (True, False, False)


def test_an_outlet_whose_card_has_no_type_line_is_no_loop_outlet():
    """An edited card (every KB outlet card has a type line), which no paste can
    reach: with no type line nothing shows the card is not an Aura, and an unknown
    never closes."""
    betrothed = kb_card("Betrothed of Fire")
    betrothed["type_line"] = ""
    m = V.MemberModel(betrothed)
    assert (m.free_creature_sac(), m.is_loop_outlet(), _closes_with_titan_and_communion(betrothed)) == (
        True, False, False)


@pytest.mark.parametrize(
    "outlet",
    [
        # "... Activate only as a sorcery." (timing)
        "Evereth, Viceroy of Plunder",
        # "... Activate only during your upkeep." (timing)
        "Life Chisel",
    ],
)
def test_timing_only_outlet_stays_accepted(outlet):
    """Outlets the e2e does not paste."""
    assert _m(outlet).is_loop_outlet() and _closes_with_titan_and_communion(kb_card(outlet))


def test_a_card_that_is_not_a_loop_outlet_does_not_hide_one_that_is():
    """A four-card paste through the Python verifier (the parity fixture holds
    three-card pastes only), and the untapped clause on a synthetic card, which no
    paste can reach."""
    # Betrothed of Fire is an Aura ("Enchantment — Aura"), so no loop outlet; Goblin
    # Bombardment "Sacrifice a creature" is, and it must not be hidden.
    cards = ["Angel of Indemnity", "Ferocity of the Hunt", "Betrothed of Fire", "Goblin Bombardment"]
    v = V.verify_candidate([kb_card(n) for n in cards], in_curated=False)
    assert v.closes
    assert [line.split(":")[0] for line in v.trace if "sacrifice" in line and "(free)" in line] == [
        "Goblin Bombardment"]
    # Betrothed alone fits no core with Ferocity: no graveyard-return verdict (the
    # coarser aristocrats template may still read a value engine, never a loop),
    # and the enumerator files the core with Bombardment.
    v3 = V.verify_candidate([kb_card(n) for n in cards[:3]], in_curated=False)
    assert v3 is None or v3.template != "graveyard_return"
    groups = V.enumerate_verification_candidates([kb_card(n) for n in cards])
    assert ["Angel of Indemnity", "Ferocity of the Hunt", "Goblin Bombardment"] in _group_names(groups)
    assert not any("Betrothed of Fire" in g for g in _group_names(groups)
                   if "Ferocity of the Hunt" in g and "Angel of Indemnity" in g)
    # The untapped clause alone, on a synthetic non-Aura outlet (no real card in the
    # KB has a free outlet that asks for an untapped creature and is not an Aura):
    # it does not fit Ferocity of the Hunt, which returns the creature tapped, and it
    # fits Minion's Return ("return that card to the battlefield under your control").
    altar = _extract("Untapped Altar", "Artifact", "Sacrifice an untapped creature: Scry 1.", "{2}", 2.0)
    assert [(r.get("qualifiers") or {}).get("needs_untapped") for r in V.MemberModel(altar).loop_outlet_records()] == [True]
    tapped = V.verify_candidate([kb_card("Angel of Indemnity"), kb_card("Ferocity of the Hunt"), altar],
                                in_curated=False)
    assert tapped is None or tapped.template != "graveyard_return"
    v2 = V.verify_candidate([kb_card("Angel of Indemnity"), kb_card("Minion's Return"), altar], in_curated=False)
    assert v2.closes and any(line.startswith("Untapped Altar: sacrifice") for line in v2.trace)


def _untapped_altar_first():
    """A synthetic loop outlet that asks for an untapped creature, with an oracle id
    that sorts before every real card's."""
    altar = _extract("Untapped Altar", "Artifact", "Sacrifice an untapped creature: Scry 1.", "{2}", 2.0)
    altar["oracle_id"] = "00000000-0000-0000-0000-000000000000"
    return altar


def test_the_outlet_for_a_core_is_the_first_that_fits_not_the_first_listed():
    """Two loop outlets in one paste, the first listed of which does not fit the core:
    a synthetic card, which no paste can reach. Ferocity of the Hunt returns the
    creature "to the battlefield tapped"; Untapped Altar ("Sacrifice an untapped
    creature") sorts first and cannot sacrifice it again; Goblin Bombardment
    ("Sacrifice a creature") can."""
    cards = [kb_card("Angel of Indemnity"), kb_card("Ferocity of the Hunt"), _untapped_altar_first(),
             kb_card("Goblin Bombardment")]
    assert [m.name for m in sorted((V.MemberModel(e) for e in cards), key=lambda m: m.oracle_id)
            if m.is_loop_outlet()] == ["Untapped Altar", "Goblin Bombardment"]
    v = V.verify_candidate(cards, in_curated=False)
    assert v.closes
    assert [line.split(":")[0] for line in v.trace if "sacrifice" in line and "(free)" in line] == [
        "Goblin Bombardment"]
    groups = _group_names(V.enumerate_verification_candidates(cards))
    assert ["Angel of Indemnity", "Ferocity of the Hunt", "Goblin Bombardment"] in groups
    assert ["Angel of Indemnity", "Ferocity of the Hunt", "Untapped Altar"] not in groups


def test_an_outlet_is_never_the_core_s_reanimator_or_partner():
    """A synthetic card, which no paste can reach."""
    # A synthetic two-role card (no KB card is both a reanimator and a loop outlet):
    # its own outlet is not the core's outlet, as in the enumerators; a third card's is.
    both = _extract(
        "Hungry Reanimator", "Creature — Zombie",
        "When this creature enters, return target creature card with mana value 3 or less "
        "from your graveyard to the battlefield.\nSacrifice a creature: Scry 1.", "{3}{B}", 4.0)
    m = V.MemberModel(both)
    assert (m.has_feature("etb_reanimate"), m.is_loop_outlet()) == (True, True)
    alone = V.verify_candidate([both, kb_card("Fiend Hunter")], in_curated=False)
    assert alone is None or alone.template != "graveyard_return"
    v = V.verify_candidate([both, kb_card("Fiend Hunter"), kb_card("Viscera Seer")], in_curated=False)
    assert v.closes and any(line.startswith("Viscera Seer: sacrifice") for line in v.trace)


def test_an_outlet_is_never_the_core_s_partner():
    """An edited card (no KB partner is a loop outlet), which no paste can reach:
    Fiend Hunter given Viscera Seer's "Sacrifice a creature: Scry 1." Its own outlet
    is not the core's outlet; Viscera Seer's is."""
    hunter, seer = kb_card("Fiend Hunter"), kb_card("Viscera Seer")
    hunter["provides"] += [it for it in seer["provides"] if it["feature"] == "sac_outlet"]
    hunter["costs"]["activated"] = hunter["costs"]["activated"] + seer["costs"]["activated"]
    assert V.MemberModel(hunter).is_loop_outlet()
    alone = V.verify_candidate([kb_card("Sun Titan"), hunter], in_curated=False)
    assert alone is None or alone.template != "graveyard_return"
    v = V.verify_candidate([kb_card("Sun Titan"), hunter, seer], in_curated=False)
    assert v.closes and [line.split(":")[0] for line in v.trace if "sacrifice" in line and "(free)" in line] == [
        "Viscera Seer"]


def test_readers_count_each_distinct_cost_once():
    """A synthetic card: no loop a paste shows prices a cost two abilities share."""
    # Two abilities with one cost prefix are two records (row 2); the cost
    # readers keep one cost: {2} is priced once by the prerequisite math.
    e = _extract("Twin Engine", "Artifact",
                 "{2}: Scry 1.\n{2}: You gain 1 life.\nSacrifice a creature: Draw a card.",
                 "{1}", 1.0)
    m = V.MemberModel(e)
    assert [r["cost"] for r in e["costs"]["activated"]] == ["{2}", "{2}", "Sacrifice a creature"]
    assert m.activated == ["{2}", "Sacrifice a creature"]
    pre = V.compute_prerequisites([m], V.Verdict())
    assert pre["ordering"] == ["Twin Engine: activate (pay 2)"]


def test_every_baseline_closing_variant_still_closes_and_none_is_gained():
    """Every Spellbook variant the KB covers, through the Python verifier that writes
    the committed files: thousands of combos no e2e pastes."""
    # Expected value: the Spellbook variant ids the verifier closed at 79e15c3a
    # (tests/fixtures/combo_closing_variants.json, measured before any qualifier
    # existed), through qe1_regression's own enumeration: 1,226 then, 1,207 since
    # the corpus of 2026-12-30 delisted 19.
    want = json.loads((ROOT / "tests" / "fixtures" / "combo_closing_variants.json").read_text())
    kb = _kb()
    matcher = json.loads((ROOT / "data" / "spellbook" / "matcher-index.json").read_text())
    got = {}
    for combo in Q.curated_combos(matcher):
        entries = []
        for n in combo["names"]:
            oid = next((kb["name_to_oid"][k] for k in SYN.name_keys(n) if k in kb["name_to_oid"]), None)
            if oid is None:
                break
            entries.append(kb["by_oid"][oid])
        else:
            v = V.verify_candidate(entries, in_curated=True)
            if v is not None and v.closes:
                got[combo["id"]] = v.template
    lost = sorted(set(want["variants"]) - set(got))
    gained = sorted(set(got) - set(want["variants"]))
    assert (lost, gained, got) == ([], [], want["variants"])


def test_tier_b_parity_fixture_matches_verifier():
    """A freshness check, not a behaviour test: the committed TS-parity input
    (web/src/lib/__fixtures__/tier-b-parity.json, the Python result for every
    three-card graveyard-return paste) equals a fresh Python run, so
    web/src/lib/comboVerify.test.ts checks the browser copy against today's Python.
    On a failure, first explain each changed verdict against the worked pairs
    (GR_PAIRS) and tests/fixtures/loop_qualifiers.json; only then regenerate it
    (uv run python scripts/build_tier_b_parity_fixture.py)."""
    import build_tier_b_parity_fixture as TBP

    fx = ROOT / "web" / "src" / "lib" / "__fixtures__" / "tier-b-parity.json"
    assert json.loads(fx.read_text()) == TBP.build()


def test_index_ships_qualifiers_the_verifier_reads():
    """The index build, a Python step no e2e runs."""
    titan = BTI.build_record(kb_card("Sun Titan"))
    assert [it.get("q") for it in titan["pr"] if it["f"] == "etb_reanimate"] == [
        {"returns": ["permanent"], "condition": "none", "from_zones": ["graveyard"], "life_cost": "none"}]
    seer = BTI.build_record(kb_card("Viscera Seer"))
    # The loop refuses an Aura outlet by its type line, so an outlet ships it.
    assert seer["tl"] == "Creature — Vampire Wizard"
    assert seer["co"]["ac"] == [{"c": "Sacrifice a creature", "p": "deterministic",
                                 "q": {"activation_condition": "none", "transfers_control": False,
                                       "needs_untapped": False, "face": "front"}}]


def test_index_builder_refuses_a_value_outside_its_set():
    """The index build, a Python step no e2e runs."""
    bad = _set_q(kb_card("Sun Titan"), "etb_reanimate", condition="sometimes")
    with pytest.raises(SystemExit):
        BTI.build_record(bad)


def test_index_builder_refuses_a_deterministic_graveyard_return_item_without_qualifiers():
    """The index build, a Python step no e2e runs: an item that lost its block would
    ship with no q, and the browser copy would read it as unknown with no error."""
    bare = kb_card("Sun Titan")
    for it in bare["provides"]:
        if it["feature"] == "etb_reanimate":
            it.pop("qualifiers")
    with pytest.raises(SystemExit, match="Sun Titan"):
        BTI.build_record(bare)


def _titan_with_seer_s_outlet():
    titan, seer = kb_card("Sun Titan"), kb_card("Viscera Seer")
    titan["provides"] += [it for it in seer["provides"] if it["feature"] == "sac_outlet"]
    titan["costs"]["activated"] = titan["costs"]["activated"] + seer["costs"]["activated"]
    return titan


@pytest.mark.parametrize("card,type_line", [
    ("Viscera Seer", ""),
    ("Viscera Seer", " // Creature — Vampire Wizard"),
    # a graveyard-return card that is also a free outlet (an edited Sun Titan)
    ("Sun Titan + outlet", ""),
])
def test_index_builder_refuses_an_outlet_card_with_no_front_type_line(card, type_line):
    """The index build, a Python step no e2e runs: the browser copy reads the Aura
    rule off the front face of the shipped type line."""
    entry = _titan_with_seer_s_outlet() if card == "Sun Titan + outlet" else kb_card(card)
    assert V.MemberModel(entry).free_sac_records()
    entry["type_line"] = type_line
    with pytest.raises(SystemExit, match="front-face type line"):
        BTI.build_record(entry)


@pytest.mark.parametrize("to", ["wants", "ambient"])
def test_index_ships_type_line_and_mana_value_for_a_graveyard_return_item_in_any_list(to):
    """The index build, a Python step no e2e runs (no KB card has its
    graveyard-return item outside provides today): Sun Titan with its etb_reanimate
    item moved; the browser half is in comboVerify.test.ts."""
    titan = kb_card("Sun Titan")
    item = next(it for it in titan["provides"] if it["feature"] == "etb_reanimate")
    titan["provides"].remove(item)
    titan[to] = (titan.get(to) or []) + [item]
    rec = BTI.build_record(titan)
    assert (rec.get("tl"), rec.get("mv")) == ("Creature — Giant", 6.0)
    assert V.MemberModel(titan).reanimator_q == item["qualifiers"]


def test_index_builder_refuses_a_graveyard_return_card_with_no_mana_value():
    """The index build, a Python step no e2e runs: the loop compares a partner's
    mana value with the reanimator's bound, so a graveyard-return card must ship
    one."""
    hunter = kb_card("Fiend Hunter")
    del hunter["cmc"]
    with pytest.raises(SystemExit, match="no mana value"):
        BTI.build_record(hunter)


@pytest.mark.parametrize("cmc", ["", "3", True, float("nan"), float("inf"), -1.0])
def test_index_builder_refuses_a_graveyard_return_card_whose_mana_value_is_no_finite_non_negative_number(cmc):
    """The index build, a Python step no e2e runs: the loop compares a partner's
    mana value with the reanimator's bound, so the value shipped must be a finite,
    non-negative number."""
    hunter = kb_card("Fiend Hunter")
    hunter["cmc"] = cmc
    with pytest.raises(SystemExit, match="not a finite, non-negative number"):
        BTI.build_record(hunter)


@pytest.mark.parametrize("oid", [None, "", "   "])
def test_index_build_refuses_a_kb_entry_with_no_oracle_id(tmp_path, monkeypatch, oid):
    """The index build, a Python step no e2e runs: an entry with no oracle_id, or a
    blank one, stops the build instead of being left out of the stamp and
    qualifier checks."""
    plain = _extract("Plain Relic", "Artifact", "{1}: You gain 1 life.", "{1}", 1.0)
    if oid is None:
        del plain["oracle_id"]
    else:
        plain["oracle_id"] = oid
    shard = tmp_path / "entries"
    shard.mkdir()
    (shard / "00.json").write_text(json.dumps([kb_card("Viscera Seer"), plain]))
    out = tmp_path / "tier-b-index.json"
    monkeypatch.setattr(BTI, "ENTRIES_DIR", str(shard))
    monkeypatch.setattr(BTI, "OUT_PATH", str(out))
    with pytest.raises(SystemExit, match="no oracle_id"):
        BTI.main([])
    assert not out.exists()


def test_index_build_stops_on_a_stale_version_of_a_card_it_does_not_ship(tmp_path, monkeypatch, capsys):
    """The index build, a Python step no e2e runs: the version stamps are checked
    over every KB entry, not only the cards the index ships."""
    seer = kb_card("Viscera Seer")
    plain = _extract("Plain Relic", "Artifact", "{1}: You gain 1 life.", "{1}", 1.0)
    plain.update(corpus_version=seer["corpus_version"], extractor_version=seer["extractor_version"],
                 ontology_version="1.1.0")
    assert not BTI.is_candidate_member(V.MemberModel(plain, gate=True))
    shard = tmp_path / "entries"
    shard.mkdir()
    (shard / "00.json").write_text(json.dumps([seer, plain]))
    out = tmp_path / "tier-b-index.json"
    monkeypatch.setattr(BTI, "ENTRIES_DIR", str(shard))
    monkeypatch.setattr(BTI, "OUT_PATH", str(out))
    assert BTI.main([]) == 1
    assert "ontology_version" in capsys.readouterr().err
    assert not out.exists()


def test_index_build_checks_every_entry_before_it_keeps_the_indexed_cards(tmp_path, monkeypatch):
    """The index build, a Python step no e2e runs: a KB entry the index does not
    ship (no loop feature, in no Spellbook combo) with a value outside its set still
    stops the build, and nothing is written."""
    plain = _extract("Plain Relic", "Artifact", "{1}: You gain 1 life.", "{1}", 1.0)
    plain["costs"]["activated"][0]["qualifiers"]["face"] = "sideways"
    assert not BTI.is_candidate_member(V.MemberModel(plain, gate=True))
    shard = tmp_path / "entries"
    shard.mkdir()
    (shard / "00.json").write_text(json.dumps([plain]))
    out = tmp_path / "tier-b-index.json"
    monkeypatch.setattr(BTI, "ENTRIES_DIR", str(shard))
    monkeypatch.setattr(BTI, "OUT_PATH", str(out))
    with pytest.raises(SystemExit, match="Plain Relic"):
        BTI.main([])
    assert not out.exists()


# Fixture guard (plan row 9): every KB card the graveyard-return rule or the
# free-outlet rule reads has a hand-read fixture entry, with a block for each role
# the card has (_kb_roles). The selection uses step 1's free-outlet function,
# before any qualifier, so an unknown cannot hide a card.
def loop_fixture_guard(entries, fixture_cards):
    errors = []
    for oid, e in sorted(entries.items()):
        roles = _kb_roles(e)
        if not roles:
            continue
        if oid not in fixture_cards:
            errors.append(f"{e.get('name')} ({oid}): no entry in tests/fixtures/loop_qualifiers.json; "
                          "read the card's text and write one by hand")
            continue
        for role in roles:
            if role not in fixture_cards[oid]:
                errors.append(f"{e.get('name')} ({oid}): its entry in tests/fixtures/loop_qualifiers.json "
                              f"has no {role} block; read the card's text and write it by hand")
    for oid, c in sorted(fixture_cards.items()):
        if oid not in entries:
            errors.append(f"{c.get('name')} ({oid}): fixture entry for a card the KB no longer holds")
    return errors


class TestLoopFixtureGuard:
    """The guard over the KB and the hand-read fixture, a check on the repository's
    data that no paste reaches."""

    @staticmethod
    def _table():
        plain = _gr("t-plain", "Test Plain", "Creature — Bear", 2)
        entries = {
            "t-reanimator": _reanimator("t-reanimator", "Test Reanimator"),
            "t-outlet": _free_sac("t-outlet", "Test Outlet"),
            "t-plain": plain,
        }
        # The guard checks that each role block is there; the values are compared by
        # test_kb_qualifiers_equal_the_hand_read_fixture.
        fixture = {"t-reanimator": {"name": "Test Reanimator", "reanimator": {}},
                   "t-outlet": {"name": "Test Outlet", "outlet": {}}}
        return entries, fixture

    def test_passes_on_the_committed_kb(self):
        assert loop_fixture_guard(_kb()["by_oid"], _FIXTURE["cards"]) == []

    def test_passes_on_the_fixed_table(self):
        assert loop_fixture_guard(*self._table()) == []

    def test_fails_naming_a_card_whose_fixture_entry_was_removed(self):
        entries, fixture = self._table()
        del fixture["t-reanimator"]
        assert [e.split(" (")[0] for e in loop_fixture_guard(entries, fixture)] == ["Test Reanimator"]

    def test_fails_naming_an_unread_reanimator(self):
        entries, fixture = self._table()
        entries["t-new"] = _reanimator("t-new", "Unread Reanimator")
        assert [e.split(" (")[0] for e in loop_fixture_guard(entries, fixture)] == ["Unread Reanimator"]

    def test_fails_naming_an_unread_outlet_whose_qualifier_is_unknown(self):
        entries, fixture = self._table()
        outlet = _free_sac("t-new", "Unread Outlet")
        outlet["costs"]["activated"][0]["qualifiers"]["activation_condition"] = "unknown"
        entries["t-new"] = outlet
        m = V.MemberModel(outlet)
        assert (m.free_creature_sac(), m.is_loop_outlet()) == (True, False)
        assert [e.split(" (")[0] for e in loop_fixture_guard(entries, fixture)] == ["Unread Outlet"]

    def test_fails_naming_a_fixture_card_the_kb_no_longer_holds(self):
        entries, fixture = self._table()
        fixture["t-gone"] = {"name": "Gone Card"}
        assert [e.split(" (")[0] for e in loop_fixture_guard(entries, fixture)] == ["Gone Card"]

    def test_fails_naming_an_entry_that_lacks_a_role_block_the_card_has(self):
        entries, fixture = self._table()
        fixture["t-reanimator"] = {"name": "Test Reanimator"}
        assert loop_fixture_guard(entries, fixture) == [
            "Test Reanimator (t-reanimator): its entry in tests/fixtures/loop_qualifiers.json has no "
            "reanimator block; read the card's text and write it by hand"]
