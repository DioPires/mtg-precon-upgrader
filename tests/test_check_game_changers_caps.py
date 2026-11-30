"""DEC-687 — fleet recount caps in scripts/check_game_changers.py.

No deck has its own Game Changer cap (the user, DEC-687, superseding DEC-369's
verdant-tide <= 1). Only the bracket cap remains: brackets 1-3 and 3+ allow at
most 3 GCs, 4-/4/4+/5 are uncapped. The recount itself still has to match, and
it counts the commander and a partner as well as the decklist.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

import check_game_changers as gc  # noqa: E402

GC_NAMES = {"Alpha", "Bravo", "Charlie", "Delta"}
ABSENT = object()  # a `commander` spec value that leaves the key out of deck.json


class FleetCapTests(unittest.TestCase):
    def _fleet(self, decks: dict[str, dict]) -> list[str]:
        """Run check_fleet over `decks` ({id: {bracket, gameChangers, cards}},
        with optional `commander` (default "Zulu", not a Game Changer) and
        `partner` values)."""
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        commanders = root / "commanders"
        for deck_id, spec in decks.items():
            (commanders / deck_id).mkdir(parents=True)
            deck = {
                "bracket": spec["bracket"],
                "gameChangers": spec["gameChangers"],
                "decklist": [{"name": name} for name in spec["cards"]],
            }
            roots = {"commander": "Zulu", **{key: spec[key] for key in ("commander", "partner") if key in spec}}
            deck.update({key: value for key, value in roots.items() if value is not ABSENT})
            (commanders / deck_id / "deck.json").write_text(json.dumps(deck), encoding="utf-8")
        index = root / "index.json"
        index.write_text(json.dumps({"commanders": [{"id": d} for d in decks]}), encoding="utf-8")
        with mock.patch.object(gc, "INDEX_JSON", index), mock.patch.object(gc, "COMMANDERS_DIR", commanders):
            return gc.check_fleet(GC_NAMES)

    def test_verdant_tide_has_no_cap_of_its_own(self):
        problems = self._fleet({"verdant-tide": {"bracket": "3", "gameChangers": 2, "cards": ["Alpha", "Bravo"]}})
        self.assertEqual(problems, [])

    def test_bracket_three_over_three_gcs_is_reported(self):
        problems = self._fleet({"b3-deck": {"bracket": "3+", "gameChangers": 4, "cards": ["Alpha", "Bravo", "Charlie", "Delta"]}})
        self.assertEqual(problems, ["b3-deck: 4 GCs exceeds bracket cap 3 (bracket 3+): ['Alpha', 'Bravo', 'Charlie', 'Delta']"])

    def test_bracket_four_minus_is_uncapped(self):
        problems = self._fleet({"b4-deck": {"bracket": "4-", "gameChangers": 4, "cards": ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]}})
        self.assertEqual(problems, [])

    def test_stale_gamechangers_field_is_reported(self):
        problems = self._fleet({"stale": {"bracket": "4", "gameChangers": 1, "cards": ["Alpha", "Bravo"]}})
        self.assertEqual(problems, ["stale: gameChangers field 1 != recount 2 (['Alpha', 'Bravo'])"])

    # The commander and a partner are part of the 100-card deck: one on the
    # Game Changers list counts toward the recount and the bracket cap.

    def test_game_changer_commander_counts_toward_the_recount(self):
        problems = self._fleet({"gc-cmd": {"bracket": "4", "gameChangers": 2, "commander": "Delta", "cards": ["Alpha", "Bravo", "Echo"]}})
        self.assertEqual(problems, ["gc-cmd: gameChangers field 2 != recount 3 (['Alpha', 'Bravo', 'Delta'])"])

    def test_field_that_counts_the_commander_is_clean(self):
        problems = self._fleet({"gc-cmd": {"bracket": "4", "gameChangers": 3, "commander": "Delta", "cards": ["Alpha", "Bravo", "Echo"]}})
        self.assertEqual(problems, [])

    def test_two_faced_commander_matches_by_front_face(self):
        problems = self._fleet({"dfc": {"bracket": "4", "gameChangers": 1, "commander": "Delta // Delta Reborn", "cards": ["Alpha", "Echo"]}})
        self.assertEqual(problems, ["dfc: gameChangers field 1 != recount 2 (['Alpha', 'Delta // Delta Reborn'])"])

    def test_game_changer_partner_counts_toward_the_recount(self):
        problems = self._fleet({"pair": {"bracket": "4", "gameChangers": 1, "commander": "Echo", "partner": "Charlie", "cards": ["Alpha", "Foxtrot"]}})
        self.assertEqual(problems, ["pair: gameChangers field 1 != recount 2 (['Alpha', 'Charlie'])"])

    def test_commander_off_the_list_leaves_the_count(self):
        problems = self._fleet({"plain": {"bracket": "4", "gameChangers": 2, "commander": "Echo", "partner": "Foxtrot", "cards": ["Alpha", "Bravo", "Golf"]}})
        self.assertEqual(problems, [])

    def test_two_faced_commander_also_in_the_decklist_counts_once(self):
        problems = self._fleet({"dup": {"bracket": "3", "gameChangers": 3, "commander": "Delta // Delta Reborn", "cards": ["Alpha", "Bravo", "Delta"]}})
        self.assertEqual(problems, [])

    def test_partner_also_in_the_decklist_as_two_faced_counts_once(self):
        problems = self._fleet({"dup": {"bracket": "3", "gameChangers": 3, "commander": "Echo", "partner": "Delta", "cards": ["Alpha", "Bravo", "Delta // Delta Reborn"]}})
        self.assertEqual(problems, [])

    # A commander or partner that is not a card name is reported, and the
    # other decks are still checked. A deck needs a commander; a partner may be
    # absent or null.

    def test_falsy_non_string_commander_is_reported(self):
        problems = self._fleet({
            "bad": {"bracket": "4", "gameChangers": 1, "commander": False, "cards": ["Alpha"]},
            "stale": {"bracket": "4", "gameChangers": 1, "cards": ["Alpha", "Bravo"]},
        })
        self.assertEqual(problems, [
            "bad: commander False is not a card name",
            "stale: gameChangers field 1 != recount 2 (['Alpha', 'Bravo'])",
        ])

    def test_falsy_non_string_partner_is_reported(self):
        problems = self._fleet({"bad": {"bracket": "4", "gameChangers": 1, "partner": [], "cards": ["Alpha"]}})
        self.assertEqual(problems, ["bad: partner [] is not a card name"])

    def test_truthy_non_string_commander_is_reported(self):
        problems = self._fleet({
            "bad": {"bracket": "4", "gameChangers": 1, "commander": ["Delta"], "cards": ["Alpha"]},
            "stale": {"bracket": "4", "gameChangers": 1, "cards": ["Alpha", "Bravo"]},
        })
        self.assertEqual(problems, [
            "bad: commander ['Delta'] is not a card name",
            "stale: gameChangers field 1 != recount 2 (['Alpha', 'Bravo'])",
        ])

    def test_absent_commander_is_reported(self):
        problems = self._fleet({"bad": {"bracket": "4", "gameChangers": 1, "commander": ABSENT, "cards": ["Alpha"]}})
        self.assertEqual(problems, ["bad: commander None is not a card name"])

    def test_null_partner_is_fine(self):
        problems = self._fleet({"solo": {"bracket": "4", "gameChangers": 1, "partner": None, "cards": ["Alpha"]}})
        self.assertEqual(problems, [])

    def test_game_changer_commander_counts_toward_the_bracket_cap(self):
        problems = self._fleet({"b3-cmd": {"bracket": "3", "gameChangers": 4, "commander": "Delta", "cards": ["Alpha", "Bravo", "Charlie"]}})
        self.assertEqual(problems, ["b3-cmd: 4 GCs exceeds bracket cap 3 (bracket 3): ['Alpha', 'Bravo', 'Charlie', 'Delta']"])


if __name__ == "__main__":
    unittest.main()
