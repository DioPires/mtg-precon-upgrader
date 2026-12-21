"""The official Commander brackets of 2026-12-14 (owner-approved plan "Adopt the
official Commander brackets of 2026-12-14", step 2).

scripts/bracket_lib.py declares the labels ("3", "4", "5"), each bracket's
printed limits, the floor and the land-denial rulings. The command-line cases
run scripts/check_game_changers.py, scripts/validate_deck_json.py,
scripts/compute_deck_metrics.py and scripts/generate_candidate_pool.py from
copies of themselves in a temporary fleet, as in
tests/test_validate_deck_card_names.py. The real-fleet cases run the offline
check on the committed data (no Scryfall mirror needed, so they run in CI) and
pin the accepted labels and rulings.

The limits the expected lines are read off (WotC, "Commander Brackets Beta
Update, December 14, 2026"): Bracket 3 allows up to 3 Game Changers, no
fast-mana Game Changer, no two-card combo, no mass land denial; Bracket 4 up
to 6 Game Changers, of which up to 3 fast mana, any two-card combo, no mass
land denial; Bracket 5 has no limit.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sync_spellbook_combos  # noqa: E402

NOTE = "printed limits only; intent reviewed by the owner"

# The temporary fleets' Game Changers list: real names, four of them fast mana.
GC_CATEGORIES = {
    "fastMana": ["Ancient Tomb", "Chrome Mox", "Mana Vault", "Mox Diamond"],
    "disruption": ["Cyclonic Rift", "Force of Will", "Orcish Bowmasters"],
    "tutors": ["Demonic Tutor", "Vampiric Tutor"],
    "resourceAdvantage": ["Rhystic Study", "Smothering Tithe"],
    "comboPieces": ["Thassa's Oracle"],
}
GC_NAMES = {name for names in GC_CATEGORIES.values() for name in names}
NON_FAST = ["Cyclonic Rift", "Demonic Tutor", "Force of Will", "Orcish Bowmasters", "Rhystic Study",
            "Smothering Tithe", "Thassa's Oracle", "Vampiric Tutor"]
COMMANDER = "Test Commander"

# The temporary fleets' matcher index, in the committed index's shape
# (sync_spellbook_combos.build_matcher_variant): u card ids, c the ids a row
# requires as commander, r template ids, p feature ids.
INDEX_CARDS = {
    "1": COMMANDER, "2": "Pair Left", "3": "Pair Right", "4": "Lock Left", "5": "Lock Right",
    "6": "Trio A", "7": "Trio B", "8": "Trio C", "9": "Template Card", "10": "Template Mate",
    "11": "Mass Lattice", "12": "Mass Blast", "13": "Absent Card", "14": "Other Commander",
    "15": "Commander Mate", "16": "Lonely Card", "17": "Lonely Mate", "18": "Mass Third",
}
INDEX_FEATURES = {"1": "Infinite mana", "2": "Lock opponents out of their untap step", "3": "Mass Land Denial"}
INDEX_ROWS = [
    {"id": "2-3", "u": [2, 3], "c": [], "r": [], "p": [1]},           # a pair
    {"id": "1-15", "u": [1, 15], "c": [1], "r": [], "p": [1]},        # a pair with the commander
    {"id": "4-5", "u": [4, 5], "c": [], "r": [], "p": [2]},           # a lock pair that wins nothing
    {"id": "6-7-8", "u": [6, 7, 8], "c": [], "r": [], "p": [1]},      # three cards
    {"id": "9-10", "u": [9, 10], "c": [], "r": [1], "p": [1]},        # two cards and a template
    {"id": "14-17", "u": [14, 17], "c": [14], "r": [], "p": [1]},     # a card required as commander
    {"id": "13-16", "u": [13, 16], "c": [], "r": [], "p": [1]},       # one card the decks never hold
    {"id": "11-12-18", "u": [11, 12, 18], "c": [], "r": [], "p": [3]},  # the same with a third card
    {"id": "11-12", "u": [11, 12], "c": [], "r": [], "p": [3]},       # produces Mass Land Denial
]


def _index(**changes) -> dict:
    """The temporary fleets' matcher index, with ``changes`` applied to its top level."""
    return {"meta": {"variantCount": len(INDEX_ROWS)},
            "cards": {i: {"n": n, "o": ""} for i, n in INDEX_CARDS.items()},
            "features": INDEX_FEATURES, "templates": {"1": {"n": "A sacrifice outlet", "q": ""}},
            "variants": INDEX_ROWS} | changes


def _copy_scripts(root: Path, *names: str) -> None:
    (root / "scripts").mkdir()
    for name in names:
        (root / "scripts" / name).write_text((SCRIPTS / name).read_text(encoding="utf-8"), encoding="utf-8")


def _deck(label, cards=(), rulings=(), **extra) -> dict:
    """A deck.json for the check's fleets: the commander, ``cards`` as the decklist,
    a gameChangers field that matches the recount (the fixture's own count, an
    input the recount test covers elsewhere) and ``rulings``; ``commander``
    replaces the commander."""
    commander = extra.pop("commander", COMMANDER)
    names = [commander, *cards]
    deck = {"commander": commander, "bracket": label,
            "gameChangers": sum(name in GC_NAMES for name in names),
            "landDenialRulings": list(rulings), "decklist": [{"name": name} for name in cards]}
    deck.update(extra)
    return deck


class CheckFloorCommandLineTests(unittest.TestCase):
    """check_game_changers.py --offline on a temporary fleet."""

    EXTRA_TURN_CARDS = ("Karn's Temporal Sundering", "Rise of the Eldrazi", "Emrakul, the Promised End")

    def _run(self, decks: dict[str, dict], index_text: str | None = None) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            _copy_scripts(root, "check_game_changers.py", "bracket_lib.py", "scryfall_api.py", "scryfall_limit.py",
                          "sync_spellbook_combos.py")
            data = root / "data"
            (data / "spellbook").mkdir(parents=True)
            (data / "game-changers.json").write_text(json.dumps({"categories": GC_CATEGORIES}))
            ts = root / "web" / "src" / "data" / "gameChangers.ts"
            ts.parent.mkdir(parents=True)
            ts.write_text("export const GAME_CHANGERS: readonly string[] = [\n"
                          + "".join(f"  {json.dumps(name)},\n" for name in sorted(GC_NAMES)) + "];\n")
            (data / "index.json").write_text(json.dumps({"commanders": [{"id": d} for d in decks]}))
            for deck_id, deck in decks.items():
                (data / "commanders" / deck_id).mkdir(parents=True)
                (data / "commanders" / deck_id / "deck.json").write_text(json.dumps(deck))
            (data / "spellbook" / "matcher-index.json").write_text(
                json.dumps(_index()) if index_text is None else index_text)
            # Every fixture card has text; the three extra-turn cards carry their real
            # text, read from the committed card data.
            real = json.loads((PROJECT_ROOT / "data" / "card-metadata.json").read_text(encoding="utf-8"))
            names = {COMMANDER, *GC_NAMES, *INDEX_CARDS.values(), "Plain Card"}
            metadata = {name: {"oracle_text": "Vigilance"} for name in names}
            metadata.update({name: real[name] for name in self.EXTRA_TURN_CARDS})
            (data / "card-metadata.json").write_text(json.dumps(metadata))
            return subprocess.run([sys.executable, str(root / "scripts" / "check_game_changers.py"), "--offline"],
                                  cwd=root, capture_output=True, text=True)

    def _floor(self, label, floor, *reasons) -> str:
        detail = f": {'; '.join(reasons)}" if reasons else ""
        return f"label {label}, floor {floor} ({NOTE}){detail}"

    def assertOutcome(self, decks, expected_exit, floor_lines, fails=(), advisories=None):
        """Run the check; the exit code, each deck's floor line and the FAIL
        lines must be exactly these; advisory lines too when given."""
        proc = self._run(decks)
        out = proc.stdout
        self.assertEqual(proc.returncode, expected_exit, out + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        self.assertEqual([line[len("  floor: "):] for line in out.splitlines() if line.startswith("  floor: ")],
                         [f"{deck_id}: {line}" for deck_id, line in floor_lines.items()])
        self.assertEqual([line[len("  FAIL: "):] for line in out.splitlines() if line.startswith("  FAIL: ")],
                         list(fails))
        if advisories is not None:
            self.assertEqual([line[len("  advisory: "):] for line in out.splitlines()
                              if line.startswith("  advisory: ")], list(advisories))
        return out

    # ── Game Changers ──

    def test_game_changers_at_each_label_s_limit_and_one_over(self):
        four = "4 Game Changers exceed Bracket 3's 3 (Cyclonic Rift, Demonic Tutor, Force of Will, Orcish Bowmasters)"
        six = ("6 Game Changers exceed Bracket 3's 3 (Cyclonic Rift, Demonic Tutor, Force of Will, "
               "Orcish Bowmasters, Rhystic Study, Smothering Tithe)")
        seven = ("7 Game Changers exceed Bracket 4's 6 (Cyclonic Rift, Demonic Tutor, Force of Will, "
                 "Orcish Bowmasters, Rhystic Study, Smothering Tithe, Thassa's Oracle)")
        cases = [
            ("label 3, 3", "3", 3, 0, self._floor(3, 3), []),
            ("label 3, 4", "3", 4, 1, self._floor(3, 4, four),
             [f"d: label 3 is under its floor 4 ({NOTE}): {four}"]),
            ("label 4, 6", "4", 6, 0, self._floor(4, 4, six), []),
            ("label 4, 7", "4", 7, 1, self._floor(4, 5, seven),
             [f"d: label 4 is under its floor 5 ({NOTE}): {seven}"]),
        ]
        for label, deck_label, count, exit_code, line, fails in cases:
            with self.subTest(label):
                self.assertOutcome({"d": _deck(deck_label, NON_FAST[:count])}, exit_code, {"d": line}, fails)

    def test_a_label_under_its_floor_fails_with_its_reasons(self):
        self.assertOutcome(
            {"d": _deck("3", NON_FAST[:4])}, 1,
            {"d": self._floor(3, 4, "4 Game Changers exceed Bracket 3's 3 (Cyclonic Rift, Demonic Tutor, "
                                    "Force of Will, Orcish Bowmasters)")},
            fails=[f"d: label 3 is under its floor 4 ({NOTE}): 4 Game Changers exceed Bracket 3's 3 "
                   "(Cyclonic Rift, Demonic Tutor, Force of Will, Orcish Bowmasters)"])

    def test_a_game_changer_commander_counts_toward_the_floor(self):
        # The commander is one of the deck's 100 cards: three Game Changers in
        # the decklist and one as commander are four, over Bracket 3's 3.
        four = "4 Game Changers exceed Bracket 3's 3 (Cyclonic Rift, Demonic Tutor, Force of Will, Thassa's Oracle)"
        self.assertOutcome({"d": _deck("3", NON_FAST[:3], commander="Thassa's Oracle")}, 1,
                           {"d": self._floor(3, 4, four)}, fails=[f"d: label 3 is under its floor 4 ({NOTE}): {four}"])

    # ── fast mana ──

    def test_fast_mana_game_changers(self):
        cases = [
            ("label 3, 1", "3", ["Mana Vault"], 1, self._floor(
                3, 4, "1 fast-mana Game Changer exceeds Bracket 3's 0 (Mana Vault)")),
            ("label 4, 3", "4", ["Ancient Tomb", "Chrome Mox", "Mana Vault"], 0, self._floor(
                4, 4, "3 fast-mana Game Changers exceed Bracket 3's 0 (Ancient Tomb, Chrome Mox, Mana Vault)")),
            ("label 4, 4", "4", ["Ancient Tomb", "Chrome Mox", "Mana Vault", "Mox Diamond"], 1, self._floor(
                4, 5, "4 fast-mana Game Changers exceed Bracket 4's 3 (Ancient Tomb, Chrome Mox, Mana Vault, "
                      "Mox Diamond)",
                "4 Game Changers exceed Bracket 3's 3 (Ancient Tomb, Chrome Mox, Mana Vault, Mox Diamond)")),
        ]
        for label, deck_label, cards, exit_code, line in cases:
            with self.subTest(label):
                proc = self._run({"d": _deck(deck_label, cards)})
                self.assertEqual(proc.returncode, exit_code, proc.stdout)
                self.assertIn(f"  floor: d: {line}\n", proc.stdout)

    # ── two-card combos ──

    def test_two_card_combos_at_label_3(self):
        cases = [
            ("no pair: a card is missing", ["Lonely Card"], 0, self._floor(3, 3)),
            ("a pair", ["Pair Left", "Pair Right"], 1,
             self._floor(3, 4, "1 two-card combo exceeds Bracket 3's 0 (Pair Left + Pair Right)")),
            ("a commander pair", ["Commander Mate"], 1,
             self._floor(3, 4, "1 two-card combo exceeds Bracket 3's 0 (Commander Mate + Test Commander)")),
            ("a lock pair", ["Lock Left", "Lock Right"], 1,
             self._floor(3, 4, "1 two-card combo exceeds Bracket 3's 0 (Lock Left + Lock Right)")),
        ]
        for label, cards, exit_code, line in cases:
            with self.subTest(label):
                proc = self._run({"d": _deck("3", cards)})
                self.assertEqual(proc.returncode, exit_code, proc.stdout)
                self.assertIn(f"  floor: d: {line}\n", proc.stdout)

    def test_a_commander_pair_at_label_4_passes(self):
        self.assertOutcome({"d": _deck("4", ["Commander Mate"])}, 0, {
            "d": self._floor(4, 4, "1 two-card combo exceeds Bracket 3's 0 (Commander Mate + Test Commander)")})

    def test_rows_that_are_not_two_card_combos_are_not_counted(self):
        # Three cards; two cards and a template; a card the row requires as
        # commander that sits in the 99 (the deck's commander is another).
        self.assertOutcome(
            {"d": _deck("3", ["Trio A", "Trio B", "Trio C", "Template Card", "Template Mate",
                              "Other Commander", "Lonely Mate"])},
            0, {"d": self._floor(3, 3)})

    def test_the_card_required_as_commander_counts_as_the_commander(self):
        # The control of the case above: the same row, with that card as the commander.
        deck = _deck("3", ["Lonely Mate"], commander="Other Commander")
        deck["gameChangers"] = 0
        self.assertOutcome({"d": deck}, 1, {
            "d": self._floor(3, 4, "1 two-card combo exceeds Bracket 3's 0 (Lonely Mate + Other Commander)")},
            fails=[f"d: label 3 is under its floor 4 ({NOTE}): 1 two-card combo exceeds Bracket 3's 0 "
                   "(Lonely Mate + Other Commander)"])

    # ── land denial ──

    def test_land_denial_rulings_at_label_4(self):
        present = _deck("4", ["Plain Card"], [{"cards": ["Plain Card"], "ruling": "present"}])
        none = _deck("4", ["Plain Card"], [{"cards": ["Plain Card"], "ruling": "none"}])
        self.assertOutcome({"present": present, "none": none}, 1, {
            "present": self._floor(4, 5, "1 land-denial ruling present exceeds Bracket 4's none (Plain Card)"),
            "none": self._floor(4, 3),
        }, fails=[f"present: label 4 is under its floor 5 ({NOTE}): 1 land-denial ruling present exceeds "
                  "Bracket 4's none (Plain Card)"])

    def test_a_mass_land_denial_combo_no_ruling_covers_is_an_advisory(self):
        # A "none" ruling covers only the combo of exactly its cards; a "present"
        # ruling covers any combo that holds all its cards.
        cards = ["Mass Lattice", "Mass Blast"]
        trio = [*cards, "Mass Third"]
        none = [{"cards": ["Mass Blast", "Mass Lattice"], "ruling": "none"}]
        present = [{"cards": ["Mass Blast", "Mass Lattice"], "ruling": "present"}]
        pair = "1 two-card combo exceeds Bracket 3's 0 (Mass Blast + Mass Lattice)"
        self.assertOutcome({
            "uncovered": _deck("4", cards),
            "covered": _deck("4", cards, none),
            "trio-none": _deck("4", trio, none),
            "trio-present": _deck("5", trio, present),
        }, 0, {
            "uncovered": self._floor(4, 4, pair),
            "covered": self._floor(4, 4, pair),
            "trio-none": self._floor(4, 4, pair),
            "trio-present": self._floor(5, 5, "1 land-denial ruling present exceeds Bracket 4's none "
                                              "(Mass Blast + Mass Lattice)", pair),
        }, advisories=[
            'uncovered: "Mass Land Denial" combo 11-12 (Mass Blast + Mass Lattice) is covered by no land-denial ruling',
            'trio-none: "Mass Land Denial" combo 11-12-18 (Mass Blast + Mass Lattice + Mass Third) '
            "is covered by no land-denial ruling",
        ])

    def test_malformed_rulings_and_labels_are_problems(self):
        self.assertOutcome({
            "old-label": _deck("4-"),
            "old-plus": _deck("3+"),
            "integer": _deck(4),
            "no-rulings": {k: v for k, v in _deck("4").items() if k != "landDenialRulings"},
            "off-deck": _deck("4", rulings=[{"cards": ["Plain Card"], "ruling": "present"}]),
        }, 1, {}, fails=[
            "old-label: bracket '4-' is not one of the strings '3', '4', '5'",
            "old-plus: bracket '3+' is not one of the strings '3', '4', '5'",
            "integer: bracket 4 is not one of the strings '3', '4', '5'",
            "no-rulings: landDenialRulings is missing; write [] when nothing is ruled",
            "off-deck: landDenialRulings[0]: ['Plain Card'] not in the deck (commander, partner or decklist, "
            "as written)",
        ])

    def test_a_name_that_is_not_a_card_name_is_reported_and_the_other_decks_are_checked(self):
        # One FAIL line per defect, naming the deck and the entry; the deck is
        # neither recounted nor floor-checked, and the good deck still is.
        def entries(*bad):
            return _deck("4", decklist=[{"name": "Plain Card"}, *bad])

        self.assertOutcome({
            "bad": _deck("4", partner=[]),
            "null-name": entries({"name": None}),
            "no-name": entries({"primary_role": "utility"}),
            "number-name": entries({"name": 5}),
            "not-object": entries("Plain Card"),
            "no-commander": {k: v for k, v in _deck("4").items() if k != "commander"},
            "object-decklist": _deck("4", decklist={"name": "Plain Card"}),
            "good": _deck("4"),
        }, 1, {"good": self._floor(4, 3)}, fails=[
            "bad: partner [] is not a card name",
            "null-name: decklist[1] name None is not a card name",
            "no-name: decklist[1] name is missing",
            "number-name: decklist[1] name 5 is not a card name",
            "not-object: decklist[1] 'Plain Card' is not an object",
            "no-commander: commander is missing",
            "object-decklist: decklist is dict, not a list",
        ])

    # ── order of the reasons ──

    def test_mixed_reasons_are_ordered_by_the_bracket_they_force(self):
        # Land denial and Game Changers force 5, fast mana and the pair 4; ties go
        # land denial, Game Changers, fast mana, two-card combos.
        cards = ["Mana Vault", *NON_FAST[:6], "Pair Left", "Pair Right", "Plain Card"]
        reasons = (
            "1 land-denial ruling present exceeds Bracket 4's none (Plain Card)",
            "7 Game Changers exceed Bracket 4's 6 (Cyclonic Rift, Demonic Tutor, Force of Will, Mana Vault, "
            "Orcish Bowmasters, Rhystic Study, Smothering Tithe)",
            "1 fast-mana Game Changer exceeds Bracket 3's 0 (Mana Vault)",
            "1 two-card combo exceeds Bracket 3's 0 (Pair Left + Pair Right)",
        )
        self.assertOutcome({"d": _deck("3", cards, [{"cards": ["Plain Card"], "ruling": "present"}])}, 1,
                           {"d": self._floor(3, 5, *reasons)},
                           fails=[f"d: label 3 is under its floor 5 ({NOTE}): {'; '.join(reasons)}"])

    # ── integrity ──

    def test_an_unreadable_or_malformed_matcher_index_exits_1_before_the_floor_lines(self):
        unknown_feature = [*INDEX_ROWS[:-1], {**INDEX_ROWS[-1], "p": [3, 99]}]
        for label, text, defect in [
            ("not JSON", "{", "JSONDecodeError"),
            ("no variants", json.dumps({k: v for k, v in _index().items() if k != "variants"}),
             "MatcherIndexError: 'variants' is None, not a non-empty list"),
            ("variants an empty object", json.dumps(_index(variants={})),
             "MatcherIndexError: 'variants' is {}, not a non-empty list"),
            ("fewer rows than meta.variantCount", json.dumps(_index(variants=INDEX_ROWS[:-1])),
             f"MatcherIndexError: 'variants' holds {len(INDEX_ROWS) - 1} rows, meta.variantCount says "
             f"{len(INDEX_ROWS)}"),
            ("a row naming an unknown feature id", json.dumps(_index(variants=unknown_feature)),
             f"MatcherIndexError: variants[{len(INDEX_ROWS) - 1}] (11-12): 'p' ids [99] resolve to nothing"),
            ("a row naming no card", json.dumps(_index(variants=[{**INDEX_ROWS[0], "u": []}, *INDEX_ROWS[1:]])),
             "MatcherIndexError: variants[0] (2-3): 'u' names no card"),
            ("a feature with no name", json.dumps(_index(features={**INDEX_FEATURES, "3": None})),
             "MatcherIndexError: feature 3 is None, not a name"),
        ]:
            with self.subTest(label):
                proc = self._run({"d": _deck("4")}, index_text=text)
                self.assertEqual(proc.returncode, 1, proc.stdout)
                self.assertIn("cannot be read (" + defect, proc.stdout)
                self.assertNotIn("  floor: ", proc.stdout)
                self.assertNotIn("Traceback", proc.stderr)

    # ── extra turns ──

    def test_extra_turn_cards_are_listed_and_flagged_in_a_label_3_deck(self):
        karn, rise, emrakul = self.EXTRA_TURN_CARDS
        self.assertOutcome({
            "three": _deck("3", [karn, rise]),
            "four": _deck("4", [emrakul]),
            "four-two": _deck("4", [karn, rise]),
        }, 0, {"three": self._floor(3, 3), "four": self._floor(4, 3), "four-two": self._floor(4, 3)},
            advisories=[
                f"three: 2 extra-turn cards in a Bracket 3 deck, read by hand: {karn}, {rise}",
                f"four: extra-turn text, read by hand: {emrakul}",
                f"four-two: extra-turn text, read by hand: {karn}, {rise}",
            ])

    # ── a label above its floor ──

    def test_a_label_5_deck_with_floor_3_passes(self):
        self.assertOutcome({"d": _deck("5", ["Plain Card"])}, 0, {"d": self._floor(5, 3)})


class ValidatorBracketCommandLineTests(unittest.TestCase):
    """validate_deck_json.py with --mirror-file on a temporary fleet: the label and the rulings."""

    def test_each_malformed_label_and_ruling_is_refused_and_a_valid_deck_passes(self):
        base = {"commander": "Known Commander", "lastUpdatedSet": "Star Trek",
                "decklist": [{"name": "Known Spell", "primary_role": "utility"},
                             {"name": "Other Spell", "primary_role": "utility"}]}
        ruled = [{"cards": ["Known Spell"], "ruling": "none"}]
        decks = {
            "a-old-label": {**base, "bracket": "4-", "landDenialRulings": []},
            "b-six": {**base, "bracket": "6", "landDenialRulings": []},
            "c-integer": {**base, "bracket": 4, "landDenialRulings": []},
            "d-no-label": {**base, "landDenialRulings": []},
            "e-no-rulings": {**base, "bracket": "4"},
            "f-bad-ruling": {**base, "bracket": "4", "landDenialRulings": [{"cards": ["Known Spell"],
                                                                           "ruling": "maybe"}]},
            "g-empty-set": {**base, "bracket": "4", "landDenialRulings": [{"cards": [], "ruling": "none"}]},
            "h-same-set": {**base, "bracket": "4", "landDenialRulings": [
                {"cards": ["Known Spell", "Other Spell"], "ruling": "none"},
                {"cards": ["Other Spell", "Known Spell"], "ruling": "present"}]},
            "i-off-deck": {**base, "bracket": "4", "landDenialRulings": [{"cards": ["Absent Spell"],
                                                                         "ruling": "present"}]},
            "j-partner-list": {**base, "bracket": "4", "landDenialRulings": [], "partner": []},
            "k-name-number": {**base, "bracket": "4", "landDenialRulings": ruled,
                              "decklist": [*base["decklist"], {"name": 5, "primary_role": "utility"}]},
            "l-null-commander": {**base, "bracket": "4", "landDenialRulings": [], "commander": None},
            "m-null-name": {**base, "bracket": "4", "landDenialRulings": [],
                            "decklist": [*base["decklist"], {"name": None, "primary_role": "utility"}]},
            "n-no-name": {**base, "bracket": "4", "landDenialRulings": [],
                          "decklist": [*base["decklist"], {"primary_role": "utility"}]},
            "o-null-partner": {**base, "bracket": "4", "landDenialRulings": [], "partner": None},
            "p-no-commander": {**{k: v for k, v in base.items() if k != "commander"}, "bracket": "4",
                               "landDenialRulings": []},
            "q-not-object": {**base, "bracket": "4", "landDenialRulings": [],
                             "decklist": [*base["decklist"], "Known Spell"]},
            # A name defect is reported even when the rulings are missing too.
            "r-no-rulings-no-commander": {"decklist": base["decklist"], "bracket": "4",
                                          "lastUpdatedSet": "Star Trek"},
            "s-object-decklist": {**base, "bracket": "4", "landDenialRulings": [],
                                  "decklist": {"name": "Known Spell", "primary_role": "utility"}},
            "valid":{**base, "bracket": "5", "landDenialRulings": ruled},
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            _copy_scripts(root, "validate_deck_json.py", "gate_tags_lib.py", "bracket_lib.py")
            for deck_id, deck in decks.items():
                (root / "data" / "commanders" / deck_id).mkdir(parents=True)
                (root / "data" / "commanders" / deck_id / "deck.json").write_text(json.dumps({"id": deck_id, **deck}))
            (root / "data" / "index.json").write_text(json.dumps(
                {"commanders": [{"id": deck_id, "lastUpdatedSet": "Star Trek"} for deck_id in decks]}))
            mirror = root / "mirror.json"
            mirror.write_text(json.dumps([
                {"name": name, "mana_cost": "{1}", "type_line": "Artifact"}
                for name in ("Known Commander", "Known Spell", "Other Spell", "Absent Spell")
            ]))
            script = str(root / "scripts" / "validate_deck_json.py")
            proc = subprocess.run([sys.executable, script, "--mirror-file", str(mirror), "--json"],
                                  cwd=root, capture_output=True, text=True)
            valid = subprocess.run([sys.executable, script, "--mirror-file", str(mirror), "--deck", "valid"],
                                   cwd=root, capture_output=True, text=True)

        self.assertEqual(proc.returncode, 1, proc.stderr)
        got = [(i["reference"]["deck_id"], i["issue_type"], i["detail"]) for i in json.loads(proc.stdout)]
        expected = [
            ("a-old-label", "invalid_bracket", "bracket '4-' is not one of the strings '3', '4', '5'"),
            ("b-six", "invalid_bracket", "bracket '6' is not one of the strings '3', '4', '5'"),
            ("c-integer", "invalid_bracket", "bracket 4 is not one of the strings '3', '4', '5'"),
            ("d-no-label", "invalid_bracket", "bracket is missing or null"),
            ("e-no-rulings", "invalid_land_denial_ruling", "landDenialRulings is missing"),
            ("f-bad-ruling", "invalid_land_denial_ruling", "ruling 'maybe' is not 'present' or 'none'"),
            ("g-empty-set", "invalid_land_denial_ruling", "cards [] is not a non-empty list of card names"),
            ("h-same-set", "invalid_land_denial_ruling", "landDenialRulings[1]: rules the same card set as "
                                                         "landDenialRulings[0]"),
            ("i-off-deck", "invalid_land_denial_ruling", "['Absent Spell'] not in the deck"),
            ("j-partner-list", "invalid_land_denial_ruling", "partner [] is not a card name"),
            ("k-name-number", "invalid_land_denial_ruling", "decklist[2] name 5 is not a card name"),
            ("l-null-commander", "invalid_land_denial_ruling", "commander None is not a card name"),
            ("m-null-name", "invalid_land_denial_ruling", "decklist[2] name None is not a card name"),
            ("n-no-name", "invalid_land_denial_ruling", "decklist[2] name is missing"),
            ("p-no-commander", "invalid_land_denial_ruling", "commander is missing"),
            ("q-not-object", "invalid_land_denial_ruling", "decklist[2] 'Known Spell' is not an object"),
            ("r-no-rulings-no-commander", "invalid_land_denial_ruling", "commander is missing"),
            ("r-no-rulings-no-commander", "invalid_land_denial_ruling", "landDenialRulings is missing"),
            ("s-object-decklist", "invalid_land_denial_ruling", "decklist is dict, not a list"),
        ]
        self.assertEqual([(deck_id, kind) for deck_id, kind, _ in got], [(d, k) for d, k, _ in expected])
        for (deck_id, _kind, detail), (_d, _k, fragment) in zip(got, expected):
            with self.subTest(deck_id):
                self.assertIn(f"Deck {deck_id}: ", detail)
                self.assertIn(fragment, detail)
        self.assertEqual(valid.returncode, 0, valid.stderr)


class MetricsBracketCommandLineTests(unittest.TestCase):
    """compute_deck_metrics.py --deck on a temporary fleet with a temporary mirror.

    The deck has two combo win conditions (two decklist cards with the wincon
    role and wincon_style combo), the case the removed cohesion penalties hit
    (-15 at 3, -10 at 4). Its simulation reaches 50% at turn 7 (typical 7).
    Label 3 reads target row 3 (drag 0), labels 4 and 5 row 4 (drag 1).
    """

    def _run(self, label) -> tuple[subprocess.CompletedProcess, dict | None]:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            _copy_scripts(root, "compute_deck_metrics.py", "bracket_lib.py", "gate_tags_lib.py")
            deck_dir = root / "data" / "commanders" / "d"
            deck_dir.mkdir(parents=True)
            decklist = [
                {"name": "Combo Piece A", "type": "Creature", "primary_role": "wincon", "wincon_style": "combo"},
                {"name": "Combo Piece B", "type": "Artifact", "primary_role": "wincon", "wincon_style": "combo"},
                {"name": "Draw Spell", "type": "Sorcery", "primary_role": "card-draw"},
                {"name": "Swamp", "type": "Basic Land — Swamp", "primary_role": "land", "quantity": 30},
            ]
            (deck_dir / "deck.json").write_text(json.dumps({
                "commander": COMMANDER, "bracket": label, "wincon_style": "combo", "archetypes": [],
                "landDenialRulings": [], "decklist": decklist}))
            by_turn = {str(t): {"comboLethal": v, "lethalProxy": 0}
                       for t, v in [(1, 0), (2, 0), (3, 0), (4, 5), (5, 16), (6, 30), (7, 55), (8, 75)]}
            (deck_dir / "simulation.json").write_text(json.dumps({"goldfish": {"byTurn": by_turn}}))
            (root / "priv_data").mkdir()
            (root / "priv_data" / "scryfall-oracle.json").write_text(json.dumps([
                {"name": COMMANDER, "type_line": "Legendary Creature — Human", "color_identity": ["B"], "cmc": 3},
                {"name": "Combo Piece A", "type_line": "Creature — Horror", "cmc": 2, "color_identity": ["B"]},
                {"name": "Combo Piece B", "type_line": "Artifact", "cmc": 2, "color_identity": []},
                {"name": "Draw Spell", "type_line": "Sorcery", "cmc": 2, "color_identity": ["B"]},
                {"name": "Swamp", "type_line": "Basic Land — Swamp", "cmc": 0, "color_identity": ["B"]},
            ]))
            proc = subprocess.run([sys.executable, str(root / "scripts" / "compute_deck_metrics.py"), "--deck", "d"],
                                  cwd=root, capture_output=True, text=True)
            out = deck_dir / "metrics.json"
            return proc, (json.loads(out.read_text()) if out.exists() else None)

    def test_labels_read_their_target_row_and_carry_no_cohesion_penalty(self):
        # Cohesion is the share of nonland spells whose primary role is in the
        # cohesion set (payoff, engine, wincon, threat; tutor joins it with a
        # combo win condition, and the deck has no tutor): the two combo pieces
        # of the three spells, 2/3, 67 at every label in both blocks.
        for label, row, contested, drag in [("3", 3, 7, 0), ("4", 4, 8, 1), ("5", 4, 8, 1)]:
            with self.subTest(label=label):
                proc, metrics = self._run(label)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual((metrics["bracket"], metrics["bracket_effective"]), (label, row))
                self.assertEqual(metrics["metrics"]["resilience_health"]["inputs"]["bracket_effective"], row)
                block = metrics["metrics"]["gameplan_cohesion"]
                self.assertEqual(block["combo_wincons"], 2)
                self.assertNotIn("penalty", block)
                self.assertEqual(block["score"], 67)
                self.assertEqual(metrics["normalized"]["components"]["cohesion"], 67)
                win = metrics["win_turn"]
                self.assertEqual((win["typical"], win["contested"], win["bracket_drag"]), (7, contested, drag))

    def test_a_label_other_than_3_4_or_5_stops_the_run_and_writes_nothing(self):
        for label in ("4-", "3+", 4):
            with self.subTest(label=label):
                proc, metrics = self._run(label)
                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertIn(f"[d] bracket {label!r} is not one of the strings '3', '4', '5'; no metrics written",
                              proc.stderr)
                self.assertIsNone(metrics)
                self.assertNotIn("Traceback", proc.stderr)


class CandidatePoolLabelCommandLineTests(unittest.TestCase):
    """generate_candidate_pool.py --all refuses a label other than "3", "4" or "5"
    before writing any pool (the scoring by label is tested in
    tests/test_game_changers_categories.py)."""

    def test_a_malformed_label_stops_the_run_before_any_pool_is_written(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            _copy_scripts(root, "generate_candidate_pool.py", "bracket_lib.py", "auto_tag_roles.py")
            data = root / "data"
            data.mkdir()
            (data / "game-changers.json").write_text(json.dumps({"categories": GC_CATEGORIES}))
            (data / "discovery-playbook.json").write_text(json.dumps({"archetypes": {"etb-flicker": {
                "name": "ETB", "oracle_patterns": ["when [^.]*enters"], "type_constraints": [], "staples": [],
                "anti_patterns": []}}}))
            for deck_id, label in (("a-good", "4"), ("b-old", "4-")):
                (data / "commanders" / deck_id).mkdir(parents=True)
                (data / "commanders" / deck_id / "deck.json").write_text(json.dumps({
                    "commander": COMMANDER, "bracket": label, "archetypes": ["etb-flicker"], "decklist": []}))
            (root / "priv_data").mkdir()
            (root / "priv_data" / "scryfall-oracle.json").write_text(json.dumps([
                {"name": COMMANDER, "cmc": 3, "type_line": "Legendary Creature", "oracle_text": "Vigilance",
                 "color_identity": ["B"]}]))
            proc = subprocess.run([sys.executable, str(root / "scripts" / "generate_candidate_pool.py"), "--all"],
                                  cwd=root, capture_output=True, text=True)
            written = sorted(p.name for p in root.rglob("candidates*"))
        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertIn("[b-old] bracket '4-' is not one of the strings '3', '4', '5'; no pool written", proc.stderr)
        self.assertEqual(written, [])


class RealFleetTests(unittest.TestCase):
    """The committed fleet: the offline check, the accepted labels and rulings
    (owner, 2026-12-16), and the matcher index against each committed combo file."""

    LABELS = {
        "anvil-chorus": "4", "broodfire-hatchery": "5", "chain-ignition": "5", "creeping-corruption": "4",
        "eternal-agony": "5", "eternal-harvest": "5", "exponential-growth": "5", "gathering-shadow": "5",
        "hidden-legion": "3", "hoard-and-bleed": "5", "perpetual-bloom": "5", "scorched-orbit": "5",
        "stampede-acres": "5", "the-white-forge": "4", "tidal-legion": "5", "titan-convergence": "4",
        "verdant-tide": "3", "witherbloom-the-balancer": "4", "zada-hedron-grinder": "4",
    }
    RULINGS = {deck_id: [] for deck_id in LABELS} | {
        "tidal-legion": [(("Harbinger of the Seas",), "present")],
        "hoard-and-bleed": [(("Mycosynth Lattice", "Vandalblast"), "present"),
                            (("Hellkite Tyrant", "Mycosynth Lattice"), "none")],
        "scorched-orbit": [(("Aftermath Analyst", "Crucible of Worlds", "Icetill Explorer",
                             "Mole Man, Moloid Master", "Shifting Woodland", "Strip Mine"), "present")],
        "eternal-harvest": [(("Liliana, Dreadhorde General",), "none")],
        "titan-convergence": [(("Artisan of Kozilek", "Kozilek, Butcher of Truth", "Ulamog, the Defiler"), "none"),
                              (("Strip Mine",), "none")],
    }

    @staticmethod
    def _decks() -> dict[str, dict]:
        return {p.parent.name: json.loads(p.read_text(encoding="utf-8"))
                for p in sorted((PROJECT_ROOT / "data" / "commanders").glob("*/deck.json"))}

    def test_the_offline_check_passes_with_one_floor_line_per_deck_each_label_at_or_above_its_floor(self):
        proc = subprocess.run([sys.executable, str(SCRIPTS / "check_game_changers.py"), "--offline"],
                              cwd=PROJECT_ROOT, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        floors = re.findall(rf"^  floor: ([a-z-]+): label ([345]), floor ([345]) \({re.escape(NOTE)}\)",
                            proc.stdout, re.MULTILINE)
        self.assertEqual(sorted(deck_id for deck_id, _l, _f in floors), sorted(self._decks()))
        for deck_id, label, floor in floors:
            with self.subTest(deck_id):
                self.assertEqual(label, self.LABELS[deck_id])
                self.assertGreaterEqual(int(label), int(floor))

    def test_each_deck_holds_its_accepted_label(self):
        """Not a command-line case: no tool knows which label the owner accepted
        (the check reads only that a label is at or above its floor); this pins
        the committed data to the owner's literal."""
        self.assertEqual({deck_id: deck.get("bracket") for deck_id, deck in self._decks().items()}, self.LABELS)

    def test_each_deck_holds_its_accepted_land_denial_rulings(self):
        """Not a command-line case: no tool knows which rulings the owner gave
        (the validator and the check read only that they are well formed); this
        pins the committed data to the owner's literal."""
        got = {deck_id: [(tuple(sorted(r["cards"])), r["ruling"]) for r in deck.get("landDenialRulings", [None])
                         if isinstance(r, dict)] if "landDenialRulings" in deck else None
               for deck_id, deck in self._decks().items()}
        self.assertEqual(got, self.RULINGS)

    def test_index_pairs_equal_each_committed_combo_file_s_two_card_entries(self):
        """Invariant: each deck's committed spellbook-combos.json is on the
        committed matcher index's corpus, and sync_spellbook_combos.index_included
        over that index gives the deck exactly the two-card combos the file holds
        (every card at quantity 1): the same ids, each once, each with the same
        two card names. A failure names the deck. Not a command-line case: no
        tool compares the two files (the floor check reads only the index)."""
        index = json.loads((PROJECT_ROOT / "data" / "spellbook" / "matcher-index.json").read_text(encoding="utf-8"))
        for deck_id, deck in self._decks().items():
            with self.subTest(deck_id):
                stored = json.loads((PROJECT_ROOT / "data" / "commanders" / deck_id / "spellbook-combos.json")
                                    .read_text(encoding="utf-8"))
                self.assertEqual(stored["meta"]["corpusVersion"], index["meta"]["corpusVersion"],
                                 f"{deck_id}: spellbook-combos.json is on another corpus than the index")
                computed = sorted((row["id"], sorted(index["cards"][str(c)]["n"] for c in row["u"]))
                                  for row in sync_spellbook_combos.index_included(index, deck) if len(row["u"]) == 2)
                committed = sorted((combo["id"], sorted(c["name"] for c in combo["cards"]))
                                   for combo in stored["included"]
                                   if len(combo["cards"]) == 2 and all(c["quantity"] == 1 for c in combo["cards"]))
                self.assertEqual(computed, committed, f"{deck_id}: computed pairs differ from spellbook-combos.json")

if __name__ == "__main__":
    unittest.main()
