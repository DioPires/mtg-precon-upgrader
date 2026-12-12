"""DEC-491 (DEC-476 Phase 2) — Tier-C synergy engine unit tests.

Pins the engine's load-bearing behaviour: the ontology compatibility relation,
DFC face aliasing, the noise-pair exclusion + IDF weighting that keep the ranking
out of "candidate soup", candidate enumeration (pairs/triples/4-cycles with the
deep-focus bound), the coarse RK-5 bands, RK-6 tier invariance, the KB-gap
uncovered distinction, and the shared config both engines consume.
"""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import combo_synergy_lib as L  # noqa: E402


# --------------------------------------------------------------------------- #
# Synthetic ontology + KB — small, deterministic, independent of the full pool #
# --------------------------------------------------------------------------- #
ONT = {
    "version": "test-1",
    "features": [
        {"id": "sac_outlet", "kind": "provides", "economy": "sacrifice",
         "label": "Sacrifice outlet", "pairs_with": ["sac_fodder", "dies_trigger"]},
        {"id": "sac_fodder", "kind": "provides", "economy": "sacrifice",
         "label": "Sac fodder", "pairs_with": ["sac_outlet", "dies_trigger"]},
        {"id": "dies_trigger", "kind": "provides", "economy": "dies",
         "label": "Death payoff", "pairs_with": ["sac_outlet", "sac_fodder"]},
        {"id": "mana_add", "kind": "provides", "economy": "mana",
         "label": "Adds mana", "pairs_with": ["mana_sink"]},
        {"id": "mana_sink", "kind": "wants", "economy": "mana",
         "label": "Mana sink", "pairs_with": ["mana_add"]},
    ],
}


def _entry(oid, name, ci="", provides=(), wants=(), ambient=()):
    def mk(items):
        return [{"feature": f, "magnitude": m} for f, m in items]
    return {"oracle_id": oid, "name": name, "ci": list(ci),
            "provides": mk(provides), "wants": mk(wants), "ambient": mk(ambient)}


def _mini_kb():
    entries = [
        _entry("o1", "Viscera Seer", provides=[("sac_outlet", 1)]),
        _entry("o2", "Blood Artist", provides=[("dies_trigger", 1)]),
        _entry("o3", "Chatterfang Token", provides=[("sac_fodder", 1)]),
        _entry("o4", "Sol Ring", provides=[("mana_add", 2)]),
        _entry("o5", "Hydra X Spell", wants=[("mana_sink", 1)]),
        _entry("o6", "Vanilla Bear", provides=[]),  # covered, featureless
    ]
    by_oid = {e["oracle_id"]: e for e in entries}
    name_to_oid = {}
    for e in entries:
        for k in L.name_keys(e["name"]):
            name_to_oid.setdefault(k, e["oracle_id"])
    return by_oid, name_to_oid


IDF = {"sac_outlet": 3.1, "sac_fodder": 2.1, "dies_trigger": 3.4,
       "mana_add": 2.7, "mana_sink": 1.7}


# --------------------------------------------------------------------------- #
# Compatibility relation                                                       #
# --------------------------------------------------------------------------- #
def test_compat_is_symmetric_closure():
    compat = L.compat_relation(ONT)
    assert "sac_fodder" in compat["sac_outlet"]
    assert "sac_outlet" in compat["sac_fodder"]  # symmetric even if authored one way
    assert "dies_trigger" in compat["sac_outlet"]
    assert "sac_outlet" in compat["dies_trigger"]


# Owner decision 2026-12-11: damage → ping_outlet, drain → dies_trigger and
# drain → etb_trigger left the pairing table. Every directed pairs_with edge of
# data/combo-kb/ontology.json as it stood before that change, minus those three,
# copied from the file at commit 8c5ded50.
LIVE_PAIRS_WITH = [
    ("mana_add", "mana_sink"),
    ("mana_add", "untap_permanent"),
    ("mana_sink", "mana_add"),
    ("etb_trigger", "blink"),
    ("etb_trigger", "token_create"),
    ("etb_trigger", "recursion"),
    ("blink", "etb_trigger"),
    ("dies_trigger", "sac_outlet"),
    ("dies_trigger", "sac_fodder"),
    ("ltb_trigger", "blink"),
    ("ltb_trigger", "sac_outlet"),
    ("cast_trigger", "spell_source"),
    ("spell_source", "cast_trigger"),
    ("sac_outlet", "sac_fodder"),
    ("sac_outlet", "dies_trigger"),
    ("sac_fodder", "sac_outlet"),
    ("untap_permanent", "tap_ability"),
    ("untap_permanent", "mana_add"),
    ("tap_ability", "untap_permanent"),
    ("token_create", "sac_outlet"),
    ("token_create", "anthem"),
    ("token_create", "token_doubler"),
    ("token_doubler", "token_create"),
    ("mill", "recursion"),
    ("mill", "graveyard_payoff"),
    ("lifegain", "lifegain_payoff"),
    ("lifegain_payoff", "lifegain"),
    ("recursion", "mill"),
    ("recursion", "sac_fodder"),
    ("recursion", "self_mill"),
    ("graveyard_payoff", "mill"),
    ("graveyard_payoff", "recursion"),
    ("trigger_doubler", "etb_trigger"),
    ("trigger_doubler", "dies_trigger"),
    ("trigger_doubler", "cast_trigger"),
    ("counter_add", "counter_payoff"),
    ("counter_payoff", "counter_add"),
    ("ping_outlet", "untap_permanent"),
    ("anthem", "token_create"),
    ("self_mill", "recursion"),
    ("self_mill", "graveyard_payoff"),
    ("etb_reanimate", "death_return"),
    ("etb_reanimate", "exile_until_leaves"),
    ("aura_fetch", "death_return"),
    ("death_return", "etb_reanimate"),
    ("death_return", "aura_fetch"),
    ("exile_until_leaves", "etb_reanimate"),
]


def test_live_ontology_pairs_with_is_the_authored_table():
    """The ontology's directed pairs_with entries, as authored (no symmetric
    closure), are exactly the 47 listed above.

    No e2e test reaches this case: the Combo Lab page shows synergy rows only for
    cards in a list, so an authored edge lost or added anywhere else in the
    table, or one direction of an edge written both ways (mana_add → mana_sink
    and mana_sink → mana_add), changes no row the browser tests look at."""
    authored = [
        (f["id"], partner)
        for f in L.load_ontology()["features"]
        for partner in f.get("pairs_with", [])
    ]
    assert sorted(authored) == sorted(LIVE_PAIRS_WITH)


def test_name_keys_alias_every_face():
    keys = L.name_keys("Tony Stark // The Invincible Iron Man")
    assert L.normalize_name("Tony Stark") in keys
    assert L.normalize_name("The Invincible Iron Man") in keys  # back face aliased


# --------------------------------------------------------------------------- #
# Name → oracle_id precedence (DEC-553)                                        #
# --------------------------------------------------------------------------- #
def test_full_name_beats_face_alias_regardless_of_load_order():
    """An MDFC back face must never hijack a standalone card's exact name.

    `Grave Researcher // Reanimate` aliases the key "reanimate", which is also
    the full name of the standalone sorcery. Whichever KB shard loaded first
    used to win the key, so gathering-shadow's Reanimate resolved to the MDFC
    and was scored on the wrong card's features."""
    mdfc = ("o_mdfc", "Grave Researcher // Reanimate")
    standalone = ("o_sorcery", "Reanimate")
    for order in ((mdfc, standalone), (standalone, mdfc)):
        n2o = L.build_name_to_oid(order)
        assert n2o["reanimate"] == "o_sorcery", f"face alias won for order {order}"
        # The MDFC keeps its own full name and its front-face alias.
        assert n2o["grave researcher reanimate"] == "o_mdfc"
        assert n2o["grave researcher"] == "o_mdfc"


def test_colliding_names_resolve_to_distinct_oids():
    """A deck holding BOTH the MDFC and the standalone must see two cards, not
    one — the pre-fix map collapsed them onto a single oracle_id."""
    n2o = L.build_name_to_oid(
        [("o_mdfc", "Grave Researcher // Reanimate"), ("o_sorcery", "Reanimate")]
    )

    def resolve(name):
        return next((n2o[k] for k in L.name_keys(name) if k in n2o), None)

    assert resolve("Reanimate") == "o_sorcery"
    assert resolve("Grave Researcher // Reanimate") == "o_mdfc"


def test_first_wins_still_holds_for_a_shared_full_name():
    """A genuine same-full-name collision keeps first-wins."""
    assert L.build_name_to_oid([("a", "Reanimate"), ("b", "Reanimate")])["reanimate"] == "a"


# A back face that several cards share: "Omit Variables" is the back face of three
# KB cards. A non-front face name alone identifies a card only when exactly one KB
# card has that face; a card's full name and front-face name always identify it.
_SHARED_FACE_CARDS = [
    ("o_ps", "Paradox Shaper // Omit Variables"),
    ("o_tm", "Theorix Metamage // Omit Variables"),
    ("o_ve", "Void Extrapolator // Omit Variables"),
    ("o_tony", "Tony Stark // The Invincible Iron Man"),
]


def test_shared_back_face_identifies_no_card():
    """Case the e2e suite cannot reach: the Python engine, which builds fleet mode's
    committed synergy files and paste mode's Tier-B index offline and which the
    browser e2e never runs, in both load orders."""
    for order in (_SHARED_FACE_CARDS, list(reversed(_SHARED_FACE_CARDS))):
        n2o = L.build_name_to_oid(order)
        assert "omit variables" not in n2o
        assert n2o["paradox shaper omit variables"] == "o_ps"
        assert n2o["theorix metamage"] == "o_tm"
        assert n2o["void extrapolator"] == "o_ve"
        # A back face only one card has still identifies that card.
        assert n2o["the invincible iron man"] == "o_tony"


def test_front_face_beats_another_cards_back_face():
    """"Beta" is the front face of one card and the back face of another: it names
    the card whose front face it is, whichever card comes first. Case the e2e suite
    cannot reach: a synthetic collision, as no real card's front face is another
    card's back face, in the Python engine, which the browser e2e never runs."""
    a, b = ("o_a", "Alpha // Beta"), ("o_b", "Beta // Gamma")
    for order in ((a, b), (b, a)):
        assert L.build_name_to_oid(order)["beta"] == "o_b"


def test_shared_back_face_line_is_uncovered():
    """A decklist line naming only a shared back face resolves to no card and is
    disclosed as uncovered; the full, front-face and unique back-face lines resolve.
    Case the e2e suite cannot reach: the Python engine's disclosure, which builds
    fleet mode's committed files and which the browser e2e never runs (no fleet deck
    names a shared face)."""
    by_oid = {oid: _entry(oid, name) for oid, name in _SHARED_FACE_CARDS}
    n2o = L.build_name_to_oid(_SHARED_FACE_CARDS)
    cards, uncovered = L.resolve_deck(
        ["Omit Variables", "Paradox Shaper // Omit Variables", "Void Extrapolator",
         "The Invincible Iron Man"],
        by_oid, n2o,
    )
    assert uncovered == ["Omit Variables"]
    assert sorted(c["name"] for c in cards) == [
        "Paradox Shaper // Omit Variables",
        "Tony Stark // The Invincible Iron Man",
        "Void Extrapolator // Omit Variables",
    ]


def test_tier_b_index_names_follow_the_kb_wide_face_rule():
    """Case the e2e suite cannot reach: a wrong name-map entry shows on the page only
    through a loop a pasted list happens to form; this test checks every colliding
    key of the committed index at once. The committed index holds only loop-relevant
    cards, so its name map must apply the face rule over the whole KB, not over the
    cards it holds."""
    idx = json.load(open(ROOT / "data" / "combo-kb" / "tier-b-index.json"))
    names, cards = idx["names"], idx["cards"]
    # Back faces of three KB cards each (only Paradox Shaper of the "Omit Variables"
    # three is in the index): no card.
    for face in ("omit variables", "peer review", "seed suture", "soul tether", "vicious verse"):
        assert face not in names, face
    # A back face that is also a standalone card's full name ("Rampant Growth", the
    # back of "Studious First-Year // Rampant Growth") names only the standalone card:
    # the key maps to that card's oracle id, read here from the KB entries by exact
    # full name, when the index holds a record for it, and is absent otherwise.
    oid_by_full, back_faces = {}, set()
    for shard in sorted((ROOT / "data" / "combo-kb" / "entries").glob("*.json")):
        for e in json.load(open(shard)):
            oid_by_full[L.normalize_name(e["name"])] = e["oracle_id"]
            for face in e["name"].split("//")[1:]:
                back_faces.add(L.normalize_name(face))
    standalone = sorted(back_faces & oid_by_full.keys())
    assert "rampant growth" in standalone
    for key in standalone:
        expected = oid_by_full[key] if oid_by_full[key] in cards else None
        assert names.get(key) == expected, key
    assert cards[names["paradox shaper"]]["n"] == "Paradox Shaper // Omit Variables"
    assert cards[names["jace telepath unbound"]]["n"] == (
        "Jace, Vryn's Prodigy // Jace, Telepath Unbound"
    )


# --------------------------------------------------------------------------- #
# Graph: noise-pair exclusion + edge pruning                                   #
# --------------------------------------------------------------------------- #
def test_mana_add_mana_sink_is_excluded_noise():
    compat = L.compat_relation(ONT)
    fmeta = L.feature_meta(ONT)
    by_oid, _ = _mini_kb()
    cards = [by_oid["o4"], by_oid["o5"]]  # Sol Ring (mana_add) + X spell (mana_sink)
    g = L.build_graph(cards, compat, fmeta, IDF)
    assert g["edges"] == []  # the one ubiquitous non-synergy never forms an edge


def test_real_synergy_forms_an_edge_with_labels():
    compat = L.compat_relation(ONT)
    fmeta = L.feature_meta(ONT)
    by_oid, _ = _mini_kb()
    cards = [by_oid["o1"], by_oid["o2"]]  # sac_outlet + dies_trigger
    g = L.build_graph(cards, compat, fmeta, IDF)
    assert len(g["edges"]) == 1
    m = g["edges"][0]["matches"][0]
    assert "↔" in m["label"] and m["signal"] > 0  # explainable (DC-3 / TX-1)


# --------------------------------------------------------------------------- #
# Enumeration                                                                  #
# --------------------------------------------------------------------------- #
def test_enumerate_pairs_triples_cycles():
    compat = L.compat_relation(ONT)
    fmeta = L.feature_meta(ONT)
    by_oid, _ = _mini_kb()
    # Triangle: sac_outlet — sac_fodder — dies_trigger — sac_outlet
    cards = [by_oid["o1"], by_oid["o2"], by_oid["o3"]]
    g = L.build_graph(cards, compat, fmeta, IDF)
    cands = L.enumerate_candidates(g, deep=True)
    assert len(cands["pairs"]) == 3
    assert len(cands["triples"]) == 1  # the closed triangle
    assert cands["truncated"]["deepFocused"] is False


def test_deep_false_returns_pairs_only():
    compat = L.compat_relation(ONT)
    fmeta = L.feature_meta(ONT)
    by_oid, _ = _mini_kb()
    cards = [by_oid["o1"], by_oid["o2"], by_oid["o3"]]
    g = L.build_graph(cards, compat, fmeta, IDF)
    cands = L.enumerate_candidates(g, deep=False)
    assert cands["triples"] == [] and cands["cycles"] == []


# --------------------------------------------------------------------------- #
# Ranking / bands (RK-5, RK-6)                                                  #
# --------------------------------------------------------------------------- #
def test_band_is_coarse_and_within_tier():
    assert L.band_for(0.9) == "strong"
    assert L.band_for(0.1) == "speculative"
    # RK-6: band is not the tier — a "speculative" band is still Tier C, and a
    # "strong" band never promotes out of Tier C. The engine never emits a tier;
    # every finding is Tier C by construction (see the report consumer).
    assert L.band_for(0.9) != "A"


def test_crowd_prior_only_when_rates_present():
    by_oid, name_to_oid = _mini_kb()
    compat = L.compat_relation(ONT)
    fmeta = L.feature_meta(ONT)
    names = ["Viscera Seer", "Blood Artist"]
    paste = L.analyze(names, by_oid, name_to_oid, compat, fmeta, edhrec_rates=None, idf=IDF)
    fleet = L.analyze(names, by_oid, name_to_oid, compat, fmeta,
                      edhrec_rates={"Viscera Seer": 40.0, "Blood Artist": 55.0}, idf=IDF)
    assert paste["crowdPriorApplied"] is False
    assert fleet["crowdPriorApplied"] is True
    assert paste["pairs"][0]["signals"]["crowd_prior"] is None
    assert fleet["pairs"][0]["signals"]["crowd_prior"] is not None


# --------------------------------------------------------------------------- #
# KB-gap: uncovered vs covered-featureless                                      #
# --------------------------------------------------------------------------- #
def test_uncovered_is_distinct_from_covered_featureless():
    by_oid, name_to_oid = _mini_kb()
    compat = L.compat_relation(ONT)
    fmeta = L.feature_meta(ONT)
    names = ["Viscera Seer", "Vanilla Bear", "Totally Not A Real Card 99"]
    rep = L.analyze(names, by_oid, name_to_oid, compat, fmeta, idf=IDF)
    # Vanilla Bear is covered (in KB) but featureless → NOT uncovered, just no edges.
    assert rep["uncovered"] == ["Totally Not A Real Card 99"]
    assert rep["counts"]["uncovered"] == 1


# --------------------------------------------------------------------------- #
# Shared config export                                                          #
# --------------------------------------------------------------------------- #
def test_export_config_has_compat_idf_and_constants():
    cfg = L.export_synergy_config(ONT, IDF)
    assert cfg["compat"]["sac_outlet"] == sorted(["sac_fodder", "dies_trigger"])
    assert cfg["noisePairs"] == [["mana_add", "mana_sink"]]
    assert cfg["constants"]["STRONG_BAND_CUT"] == L.STRONG_BAND_CUT
    assert cfg["constants"]["EDGE_MIN_SIGNAL"] == L.EDGE_MIN_SIGNAL


def test_exported_idf_is_the_engines_idf():
    """The TS engine scores with the config's idf, the Python engine with
    load_feature_idf(): both, the export and the committed config, must be the
    engine's numbers exactly, or near-equal candidates can rank differently in
    the two engines (2026-12-01: rounded to 4 decimals, two 4-cycles of the
    parity fixture swapped places once the KB gained one card)."""
    idf = L.load_feature_idf()
    committed = json.loads((ROOT / "data" / "combo-kb" / "synergy-config.json").read_text())["idf"]
    # The export is compared exactly with the dict it was given. The committed
    # file is compared with a tolerance: load_feature_idf() recomputes
    # math.log on the machine running the test, which may differ in the last
    # bit from the machine that wrote the file.
    exported_exactly = L.export_synergy_config(L.load_ontology(), idf)["idf"] == idf
    committed_close = set(committed) == set(idf) and all(
        math.isclose(committed[k], idf[k], rel_tol=1e-12) for k in idf)
    assert (exported_exactly, committed_close) == (True, True)


# --------------------------------------------------------------------------- #
# Integration smoke against the committed artifacts                            #
# --------------------------------------------------------------------------- #
def test_feature_index_round_trips():
    fi = ROOT / "data" / "combo-kb" / "feature-index.json"
    by_oid, name_to_oid = L.load_index_from_feature_index(str(fi))
    assert len(by_oid) > 1000
    # A known aristocrats pairing resolves and produces at least one edge.
    ont = L.load_ontology()
    rep = L.analyze(["Blood Artist", "Viscera Seer"], by_oid, name_to_oid,
                    L.compat_relation(ont), L.feature_meta(ont), idf=L.load_feature_idf())
    assert rep["nodeCount"] == 2


def test_parity_fixture_matches_engine():
    """The committed parity fixture must equal a fresh engine run — guards against
    the fixture drifting from the Python source of truth (the TS test asserts the
    other half)."""
    fx = ROOT / "web" / "src" / "lib" / "__fixtures__" / "synergy-parity.json"
    fi = ROOT / "data" / "combo-kb" / "feature-index.json"
    fixture = json.loads(fx.read_text())
    by_oid, name_to_oid = L.load_index_from_feature_index(str(fi))
    ont = L.load_ontology()
    rep = L.analyze(fixture["names"], by_oid, name_to_oid, L.compat_relation(ont),
                    L.feature_meta(ont), edhrec_rates=None, deep=True, idf=L.load_feature_idf())

    def slim(c):
        return {"cards": c["cards"], "band": c["band"], "economies": c["economies"],
                "edges": sorted([{k: e[k] for k in
                                  ("from", "to", "fromFeature", "toFeature", "magnitude", "label")}
                                 for e in c["edges"]],
                                key=lambda e: (e["from"], e["to"], e["fromFeature"], e["toFeature"]))}
    assert [slim(c) for c in rep["pairs"]] == fixture["pairs"]
    assert [slim(c) for c in rep["triples"]] == fixture["triples"]
    assert rep["counts"] == fixture["counts"]
