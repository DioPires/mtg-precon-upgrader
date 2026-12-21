import importlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


validator = importlib.import_module("scripts.validate_deck_json")

# The label, the land-denial rulings and the newest set every deck must hold
# (bracket_lib.parse_label, bracket_lib.land_denial_errors,
# validator.iter_last_updated_set_issues), for the fixtures whose cases test
# something else; index_entries gives their data/index.json entries.
BRACKET_FIELDS = {"bracket": "4", "landDenialRulings": [], "lastUpdatedSet": "Star Trek"}


def index_entries(*deck_ids: str) -> dict[str, dict[str, str]]:
    """data/index.json entries by id, each holding the lastUpdatedSet of BRACKET_FIELDS."""
    return {deck_id: {"id": deck_id, "lastUpdatedSet": "Star Trek"} for deck_id in deck_ids}


class ValidateDeckJsonTests(unittest.TestCase):
    def test_load_scryfall_name_index_includes_face_names(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mirror_file = Path(tmpdir) / "scryfall-oracle.json"
            mirror_file.write_text(json.dumps([
                {
                    "name": "Growing Rites of Itlimoc // Itlimoc, Cradle of the Sun",
                    "card_faces": [
                        {"name": "Growing Rites of Itlimoc"},
                        {"name": "Itlimoc, Cradle of the Sun"},
                    ],
                }
            ]))

            names = validator.load_scryfall_name_index(mirror_file)

        self.assertEqual(
            names.resolve("Growing Rites of Itlimoc // Itlimoc, Cradle of the Sun"),
            "Growing Rites of Itlimoc // Itlimoc, Cradle of the Sun",
        )
        self.assertEqual(
            names.resolve("Growing Rites of Itlimoc"),
            "Growing Rites of Itlimoc // Itlimoc, Cradle of the Sun",
        )
        self.assertEqual(
            names.resolve("Itlimoc, Cradle of the Sun"),
            "Growing Rites of Itlimoc // Itlimoc, Cradle of the Sun",
        )

    def test_validate_deck_json_reports_missing_and_off_deck_references(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            deck_file = Path(tmpdir) / "test-deck" / "deck.json"
            deck_file.parent.mkdir()
            deck_file.write_text(
                json.dumps({
                    "id": "test-deck",
                    "commander": "Known Commander",
                    **BRACKET_FIELDS,
                    "decklist": [
                        {"name": "Known Spell", "primary_role": "utility"},
                        {"name": "Known DFC Front", "primary_role": "utility"},
                    ],
                    "adds": [{"name": "Known Add"}],
                    "highlights": [{"name": "Off Deck Highlight"}],
                    "synergies": [
                        {
                            "title": "Narrative slot",
                            "cards": ["any damage source"],
                        }
                    ],
                })
            )
            scryfall_names = validator.ScryfallNameIndex({
                "Known Commander": "Known Commander",
                "Known Spell": "Known Spell",
                "Known Add": "Known Add",
                "Known DFC Front": "Known DFC // Known Back",
                "Known DFC // Known Back": "Known DFC // Known Back",
                "Off Deck Highlight": "Off Deck Highlight",
            })

            issues = validator.validate_deck_json([deck_file], scryfall_names, index_entries("test-deck"))

        self.assertEqual(
            [(issue.issue_type, issue.reference.json_path, issue.reference.name) for issue in issues],
            [
                ("not_in_decklist", "adds[0].name", "Known Add"),
                ("not_in_decklist", "highlights[0].name", "Off Deck Highlight"),
                ("missing_scryfall", "synergies[0].cards[0]", "any damage source"),
            ],
        )

    def test_validate_deck_json_reports_malformed_candidate_pins(self):
        no_key = object()
        with tempfile.TemporaryDirectory() as tmpdir:
            decks = {
                "list-pins": [
                    "Bare String Pin",
                    {"reason": "Pin without a name (DEC-996)."},
                    {"name": "  ", "reason": "Blank name (DEC-996)."},
                    {"name": "Known Spell", "reason": "Well-formed pin (DEC-996)."},
                ],
                "string-pins": "Known Spell",
                "null-pins": None,
                "no-pins": no_key,
            }
            deck_files = []
            for deck_id, pins in decks.items():
                deck = {"id": deck_id, "commander": "Known Commander", **BRACKET_FIELDS,
                        "decklist": [{"name": "Known Spell", "primary_role": "utility"}]}
                if pins is not no_key:
                    deck["candidate_pins"] = pins
                deck_file = Path(tmpdir) / deck_id / "deck.json"
                deck_file.parent.mkdir()
                deck_file.write_text(json.dumps(deck))
                deck_files.append(deck_file)
            scryfall_names = validator.ScryfallNameIndex({
                "Known Commander": "Known Commander",
                "Known Spell": "Known Spell",
            })

            issues = validator.validate_deck_json(deck_files, scryfall_names, index_entries(*decks))

        self.assertEqual(
            [(issue.issue_type, issue.reference.deck_id, issue.reference.json_path) for issue in issues],
            [
                ("invalid_candidate_pins", "list-pins", "candidate_pins[0]"),
                ("invalid_candidate_pins", "list-pins", "candidate_pins[1]"),
                ("invalid_candidate_pins", "list-pins", "candidate_pins[2]"),
                ("invalid_candidate_pins", "null-pins", "candidate_pins"),
                ("invalid_candidate_pins", "string-pins", "candidate_pins"),
            ],
        )
        for issue in issues:
            self.assertIn(f"Deck {issue.reference.deck_id}:", issue.detail)

    def test_validate_deck_json_refuses_a_hand_typed_price_or_price_band(self):
        """Owner decision 2026-12-01: deck records hold no highlights[].price and no root cost."""
        with tempfile.TemporaryDirectory() as tmpdir:
            decks = {
                "priced": {"cost": "$350-450", "highlights": [
                    {"name": "Known Spell", "price": "$8-10"},
                    {"name": "Known Spell", "reason": "No price."},
                    {"name": "Known Spell", "price": None},
                ]},
                "clean": {"highlights": [{"name": "Known Spell", "reason": "No price."}]},
            }
            deck_files = []
            for deck_id, extra in decks.items():
                deck = {"id": deck_id, "commander": "Known Commander", **BRACKET_FIELDS,
                        "decklist": [{"name": "Known Spell", "primary_role": "utility"}], **extra}
                deck_file = Path(tmpdir) / deck_id / "deck.json"
                deck_file.parent.mkdir()
                deck_file.write_text(json.dumps(deck))
                deck_files.append(deck_file)
            scryfall_names = validator.ScryfallNameIndex({
                "Known Commander": "Known Commander",
                "Known Spell": "Known Spell",
            })

            issues = validator.validate_deck_json(deck_files, scryfall_names, index_entries(*decks))

        self.assertEqual(
            [(issue.issue_type, issue.reference.deck_id, issue.reference.json_path) for issue in issues],
            [
                ("removed_price_field", "priced", "cost"),
                ("removed_price_field", "priced", "highlights[0].price"),
                ("removed_price_field", "priced", "highlights[2].price"),
            ],
        )
        for issue in issues:
            self.assertIn("Deck priced:", issue.detail)
            self.assertIn("removed on 2026-12-01", issue.detail)

    def test_checked_in_decks_hold_no_hand_typed_price_or_price_band(self):
        """Needs no Scryfall mirror, so it runs in CI, where the fleet test below skips. Reads the raw keys
        of every checked-in deck record itself (owner decision 2026-12-01)."""
        deck_files = sorted((Path(__file__).resolve().parent.parent / "data" / "commanders").glob("*/deck.json"))
        self.assertNotEqual(deck_files, [])
        found = []
        for deck_file in deck_files:
            deck = json.loads(deck_file.read_text())
            if "cost" in deck:
                found.append((deck_file.parent.name, "cost"))
            for index, highlight in enumerate(deck.get("highlights") or []):
                if isinstance(highlight, dict) and "price" in highlight:
                    found.append((deck_file.parent.name, f"highlights[{index}].price"))
        self.assertEqual(found, [])

    def test_the_command_line_refuses_a_hand_typed_price_or_price_band(self):
        """The validator's command line on a copy of itself whose data folder holds two temporary decks."""
        scripts = Path(validator.__file__).resolve().parent
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "scripts").mkdir()
            for name in ("validate_deck_json.py", "gate_tags_lib.py", "bracket_lib.py"):
                (root / "scripts" / name).write_text((scripts / name).read_text())
            decks = {
                "priced": {"cost": None, "highlights": [{"name": "Known Spell", "price": "$1"}]},
                "clean": {"highlights": [{"name": "Known Spell"}]},
            }
            for deck_id, extra in decks.items():
                deck_dir = root / "data" / "commanders" / deck_id
                deck_dir.mkdir(parents=True)
                (deck_dir / "deck.json").write_text(json.dumps({
                    "id": deck_id, "commander": "Known Commander", **BRACKET_FIELDS,
                    "decklist": [{"name": "Known Spell", "primary_role": "utility"}], **extra,
                }))
            (root / "data" / "index.json").write_text(json.dumps({"commanders": list(index_entries(*decks).values())}))
            mirror = root / "mirror.json"
            mirror.write_text(json.dumps([
                {"name": "Known Commander", "mana_cost": "{2}{G}", "type_line": "Legendary Creature — Elf"},
                {"name": "Known Spell", "mana_cost": "{1}", "type_line": "Artifact"},
            ]))

            proc = subprocess.run(
                [sys.executable, str(root / "scripts" / "validate_deck_json.py"), "--mirror-file", str(mirror), "--json"],
                cwd=root, capture_output=True, text=True,
            )
            clean = subprocess.run(
                [sys.executable, str(root / "scripts" / "validate_deck_json.py"), "--mirror-file", str(mirror),
                 "--deck", "clean"],
                cwd=root, capture_output=True, text=True,
            )

        self.assertEqual(proc.returncode, 1, proc.stderr)
        report = json.loads(proc.stdout)
        self.assertEqual(
            [(issue["issue_type"], issue["reference"]["deck_id"], issue["reference"]["json_path"]) for issue in report],
            [("removed_price_field", "priced", "cost"), ("removed_price_field", "priced", "highlights[0].price")],
        )
        self.assertEqual(clean.returncode, 0, clean.stderr)

    def test_checked_in_decks_hold_their_folder_id_and_index_copy_of_last_updated_set(self):
        """The command line on the committed fleet and data/index.json, with a stand-in mirror that holds no
        card (CI has no Scryfall mirror), so it reports card names as unknown in every deck: the run must
        exit 1 with a report, not crash, report each deck folder, and report no id or lastUpdatedSet issue."""
        script = Path(validator.__file__).resolve()
        with tempfile.TemporaryDirectory() as tmpdir:
            mirror = Path(tmpdir) / "mirror.json"
            mirror.write_text("[]")
            proc = subprocess.run([sys.executable, str(script), "--mirror-file", str(mirror), "--json"],
                                  cwd=script.parent.parent, capture_output=True, text=True)

        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        issues = json.loads(proc.stdout)
        commanders = Path(__file__).resolve().parent.parent / "data" / "commanders"
        folders = {folder.name for folder in commanders.iterdir() if (folder / "deck.json").is_file()}
        self.assertGreater(len(folders), 0)
        self.assertEqual({issue["reference"]["deck_id"] for issue in issues if issue["issue_type"] == "missing_scryfall"},
                         folders)
        self.assertEqual(
            [(issue["reference"]["deck_id"], issue["issue_type"], issue["detail"]) for issue in issues
             if issue["issue_type"] in ("invalid_deck_id", "invalid_last_updated_set")],
            [],
        )

    def test_load_scryfall_name_index_reads_the_front_face_mana_cost(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            mirror_file = Path(tmpdir) / "scryfall-oracle.json"
            mirror_file.write_text(json.dumps([
                {"name": "Walking Ballista", "mana_cost": "{X}{X}"},
                {"name": "Fire // Ice", "mana_cost": "{1}{R} // {1}{U}",
                 "card_faces": [{"name": "Fire"}, {"name": "Ice"}]},
                {"name": "Front Spell // Back Land", "mana_cost": None,
                 "card_faces": [{"name": "Front Spell", "mana_cost": "{X}{B}"},
                                {"name": "Back Land", "mana_cost": ""}]},
            ]))

            names = validator.load_scryfall_name_index(mirror_file)

        self.assertEqual(
            [names.mana_cost(name) for name in ("Walking Ballista", "Ice", "Back Land", "Unknown")],
            ["{X}{X}", "{1}{R}", "{X}{B}", ""],
        )

    def test_validate_deck_json_reports_malformed_min_x(self):
        pieces = ["Walking Ballista", "Heliod, Sun-Crowned"]
        # (label, minX, what the issue's detail names, or None when valid). The
        # combo-line check (gate_tags_lib.wincon_errors) reports each error of
        # an entry as one invalid_combo_line issue on that entry.
        cases = [
            ("valid", {"Walking Ballista": 2}, None),
            ("empty", {}, None),
            ("not one of the line's pieces", {"Hangarback Walker": 1}, "Hangarback Walker"),
            ("a piece with no {X} in its cost", {"Heliod, Sun-Crowned": 1}, "Heliod, Sun-Crowned"),
            ("zero", {"Walking Ballista": 0}, "Walking Ballista"),
            ("negative", {"Walking Ballista": -1}, "Walking Ballista"),
            ("a string", {"Walking Ballista": "2"}, "Walking Ballista"),
            ("a boolean", {"Walking Ballista": True}, "Walking Ballista"),
            ("a float", {"Walking Ballista": 2.0}, "Walking Ballista"),
            ("not a mapping", ["Walking Ballista"], ["Walking Ballista"]),
        ]
        scryfall_names = validator.ScryfallNameIndex(
            {name: name for name in ["Known Commander", "Hangarback Walker"] + pieces},
            {"Walking Ballista": "{X}{X}", "Heliod, Sun-Crowned": "{2}{W}", "Hangarback Walker": "{X}{X}"},
        )
        for label, min_x, reported in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as tmpdir:
                deck_file = Path(tmpdir) / "test-deck" / "deck.json"
                deck_file.parent.mkdir()
                deck_file.write_text(json.dumps({
                    "id": "test-deck",
                    "commander": "Known Commander",
                    **BRACKET_FIELDS,
                    "decklist": [{"name": name, "primary_role": "utility"} for name in pieces + ["Hangarback Walker"]],
                    "winConditions": [
                        {"title": "No minX", "kind": "combo", "cards": pieces, "pieces": pieces},
                        {"title": "Loop", "kind": "combo", "cards": pieces, "pieces": pieces, "minX": min_x},
                    ],
                }))

                issues = validator.validate_deck_json([deck_file], scryfall_names, index_entries("test-deck"))

                self.assertEqual(
                    [(issue.issue_type, issue.reference.json_path, issue.reference.name,
                      f"minX: {reported!r}" in issue.detail) for issue in issues],
                    [] if reported is None else [("invalid_combo_line", "winConditions[1]", "Loop", True)],
                )

    @unittest.skipUnless(
        validator.MIRROR_FILE.exists(),
        "local Scryfall mirror is generated by scripts/refresh_scryfall_mirror.py",
    )
    def test_checked_in_deck_card_names_exist_in_local_scryfall_mirror(self):
        scryfall_names = validator.load_scryfall_name_index()
        missing = validator.validate_deck_json(
            validator.available_deck_paths(),
            scryfall_names,
            validator.load_index_entries(),
        )

        self.assertEqual(missing, [])


class LastUpdatedSetCommandLineTests(unittest.TestCase):
    """validate_deck_json.py's lastUpdatedSet check (owner decision 2026-12-21), run as its command line on
    a copy of itself whose data folder holds a temporary fleet and its data/index.json. The deck's
    value must be present, a non-empty string with no leading or trailing space, not end in " Commander",
    and equal the copy in the index entry whose id is the deck's folder name; the index must load."""

    # folder -> (the deck's "id", the deck's lastUpdatedSet). NO_KEY: no such key.
    NO_KEY = object()
    DECKS = {
        "a-missing": ("a-missing", NO_KEY),
        "b-null": ("b-null", None),
        "c-number": ("c-number", 2026),
        "d-empty": ("d-empty", ""),
        "e-blank": ("e-blank", "  "),
        "f-padded": ("f-padded", " Star Trek"),
        "g-companion": ("g-companion", "Reality Fracture Commander"),
        "h-differs": ("h-differs", "Star Trek"),
        "i-index-no-field": ("i-index-no-field", "Star Trek"),
        "j-no-index-entry": ("j-no-index-entry", "Star Trek"),
        "k-clean": ("k-clean", "Star Trek"),
        "l-clean-other": ("l-clean-other", "The Hobbit"),
        # Its "id" names k-clean, whose entry holds its value; its own folder's entry does not.
        "m-other-id": ("k-clean", "Star Trek"),
        # Its "id" names k-clean; its own folder's entry holds its value.
        "n-borrowed-id": ("k-clean", "Star Trek"),
        # No "id" key.
        "p-no-id": (NO_KEY, "Star Trek"),
    }
    # The index rows, in order. NO_KEY: the row has no lastUpdatedSet; j-no-index-entry has no row.
    INDEX = [
        ("a-missing", "Star Trek"),
        ("b-null", None),
        ("c-number", 2026),
        ("d-empty", ""),
        ("e-blank", "  "),
        ("f-padded", " Star Trek"),
        ("g-companion", "Reality Fracture Commander"),
        ("h-differs", "Reality Fracture"),
        ("i-index-no-field", NO_KEY),
        ("k-clean", "Star Trek"),
        ("l-clean-other", "The Hobbit"),
        ("m-other-id", "The Hobbit"),
        ("n-borrowed-id", "Star Trek"),
        ("p-no-id", "Star Trek"),
        # q-borrowed-defects is written by its own test; its row holds another set than the deck.
        ("q-borrowed-defects", "The Hobbit"),
    ]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scripts = Path(validator.__file__).resolve().parent
        (self.root / "scripts").mkdir()
        for name in ("validate_deck_json.py", "gate_tags_lib.py", "bracket_lib.py"):
            (self.root / "scripts" / name).write_text((scripts / name).read_text())
        for folder, (deck_id, value) in self.DECKS.items():
            deck = {"id": deck_id, "commander": "Known Commander", "bracket": "4", "landDenialRulings": [],
                    "decklist": [{"name": "Known Spell", "primary_role": "utility"}]}
            if deck_id is self.NO_KEY:
                del deck["id"]
            if value is not self.NO_KEY:
                deck["lastUpdatedSet"] = value
            (self.root / "data" / "commanders" / folder).mkdir(parents=True)
            (self.root / "data" / "commanders" / folder / "deck.json").write_text(json.dumps(deck))
        rows = []
        for deck_id, value in self.INDEX:
            rows.append({"id": deck_id} if value is self.NO_KEY else {"id": deck_id, "lastUpdatedSet": value})
        self.index_file = self.root / "data" / "index.json"
        self.index_file.write_text(json.dumps({"commanders": rows}))
        self.mirror = self.root / "mirror.json"
        self.mirror.write_text(json.dumps([
            {"name": "Known Commander", "mana_cost": "{2}{G}", "type_line": "Legendary Creature — Elf"},
            {"name": "Known Spell", "mana_cost": "{1}", "type_line": "Artifact"},
            # A commander whose cost holds a snow symbol, which the goldfish does not price.
            {"name": "Snow Commander", "mana_cost": "{S}{G}", "type_line": "Legendary Creature — Elf"},
        ]))

    def run_validator(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(self.root / "scripts" / "validate_deck_json.py"), "--mirror-file", str(self.mirror),
             *args],
            cwd=self.root, capture_output=True, text=True,
        )

    @staticmethod
    def reported(proc: subprocess.CompletedProcess) -> list[tuple[str, str, str]]:
        return [(issue["reference"]["deck_file"], issue["issue_type"], issue["detail"])
                for issue in json.loads(proc.stdout)]

    def test_the_fleet_run_reports_each_defect_by_the_deck_s_folder(self):
        proc = self.run_validator("--json")

        self.assertEqual(proc.returncode, 1, proc.stderr)
        not_a_name = "is not a non-empty string with no leading or trailing space"
        self.assertEqual(self.reported(proc), [
            ("data/commanders/a-missing/deck.json", "invalid_last_updated_set",
             "Deck a-missing: lastUpdatedSet is missing"),
            ("data/commanders/b-null/deck.json", "invalid_last_updated_set",
             f"Deck b-null: lastUpdatedSet None {not_a_name}"),
            ("data/commanders/c-number/deck.json", "invalid_last_updated_set",
             f"Deck c-number: lastUpdatedSet 2026 {not_a_name}"),
            ("data/commanders/d-empty/deck.json", "invalid_last_updated_set",
             f"Deck d-empty: lastUpdatedSet '' {not_a_name}"),
            ("data/commanders/e-blank/deck.json", "invalid_last_updated_set",
             f"Deck e-blank: lastUpdatedSet '  ' {not_a_name}"),
            ("data/commanders/f-padded/deck.json", "invalid_last_updated_set",
             f"Deck f-padded: lastUpdatedSet ' Star Trek' {not_a_name}"),
            ("data/commanders/g-companion/deck.json", "invalid_last_updated_set",
             "Deck g-companion: lastUpdatedSet 'Reality Fracture Commander' ends in ' Commander', the name of a "
             "Commander companion set; name its main set"),
            ("data/commanders/h-differs/deck.json", "invalid_last_updated_set",
             "Deck h-differs: lastUpdatedSet 'Star Trek' differs from its data/index.json entry's "
             "'Reality Fracture'"),
            ("data/commanders/i-index-no-field/deck.json", "invalid_last_updated_set",
             "Deck i-index-no-field: lastUpdatedSet 'Star Trek' differs from its data/index.json entry's, "
             "which is missing"),
            ("data/commanders/j-no-index-entry/deck.json", "invalid_last_updated_set",
             "Deck j-no-index-entry: data/index.json has no entry whose id is the deck's folder name"),
            ("data/commanders/m-other-id/deck.json", "invalid_deck_id",
             "Deck m-other-id: id 'k-clean' is not the deck's folder name 'm-other-id'"),
            ("data/commanders/m-other-id/deck.json", "invalid_last_updated_set",
             "Deck m-other-id: lastUpdatedSet 'Star Trek' differs from its data/index.json entry's 'The Hobbit'"),
            ("data/commanders/n-borrowed-id/deck.json", "invalid_deck_id",
             "Deck n-borrowed-id: id 'k-clean' is not the deck's folder name 'n-borrowed-id'"),
            ("data/commanders/p-no-id/deck.json", "invalid_deck_id",
             "Deck p-no-id: id None is not the deck's folder name 'p-no-id'"),
        ])

    def test_a_deck_run_reports_a_value_that_differs_from_the_index(self):
        proc = self.run_validator("--json", "--deck", "h-differs")

        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), [{
            "issue_type": "invalid_last_updated_set",
            "reference": {"deck_id": "h-differs", "deck_file": "data/commanders/h-differs/deck.json",
                          "json_path": "lastUpdatedSet", "name": "'Star Trek'", "require_in_deck": False},
            "detail": "Deck h-differs: lastUpdatedSet 'Star Trek' differs from its data/index.json entry's "
                      "'Reality Fracture'",
        }])

    def test_a_repeated_deck_option_checks_every_deck_it_names(self):
        for order in (("h-differs", "k-clean"), ("k-clean", "h-differs")):
            with self.subTest(order):
                proc = self.run_validator("--json", "--deck", order[0], "--deck", order[1])

                self.assertEqual(proc.returncode, 1, proc.stderr)
                self.assertEqual([deck_file for deck_file, _, _ in self.reported(proc)],
                                 ["data/commanders/h-differs/deck.json"])

    def test_two_selected_defective_decks_are_both_reported(self):
        proc = self.run_validator("--json", "--deck", "m-other-id", "--deck", "h-differs")

        self.assertEqual(proc.returncode, 1, proc.stderr)
        self.assertEqual([deck_file for deck_file, _, _ in self.reported(proc)], [
            "data/commanders/h-differs/deck.json",
            "data/commanders/m-other-id/deck.json",
            "data/commanders/m-other-id/deck.json",
        ])

    def test_a_deck_with_a_borrowed_id_is_named_by_its_folder_in_every_report(self):
        """A deck folder copied from k-clean, its id not changed, with one defect for each check that names
        the deck: every report gives the folder name, in the reference and in the message."""
        folder = self.root / "data" / "commanders" / "q-borrowed-defects"
        folder.mkdir()
        (folder / "deck.json").write_text(json.dumps({
            "id": "k-clean", "commander": "Snow Commander", "bracket": "6", "landDenialRulings": [],
            "lastUpdatedSet": "Star Trek", "cost": 1, "candidate_pins": "Known Spell", "winConditions": "x",
            "decklist": [{"name": "Known Spell", "primary_role": "bogus"},
                         {"name": "Unknown Card", "primary_role": "utility"}],
        }))

        proc = self.run_validator("--json", "--deck", "q-borrowed-defects")

        self.assertEqual(proc.returncode, 1, proc.stderr)
        issues = json.loads(proc.stdout)
        self.assertEqual(
            [(issue["reference"]["deck_id"], issue["reference"]["json_path"], issue["issue_type"])
             for issue in issues],
            [
                ("q-borrowed-defects", "decklist[1].name", "missing_scryfall"),
                ("q-borrowed-defects", "id", "invalid_deck_id"),
                ("q-borrowed-defects", "candidate_pins", "invalid_candidate_pins"),
                ("q-borrowed-defects", "cost", "removed_price_field"),
                ("q-borrowed-defects", "bracket", "invalid_bracket"),
                ("q-borrowed-defects", "lastUpdatedSet", "invalid_last_updated_set"),
                ("q-borrowed-defects", "winConditions", "invalid_combo_line"),
                ("q-borrowed-defects", "decklist[0]", "invalid_tag"),
                ("q-borrowed-defects", "commander", "invalid_cost"),
            ],
        )
        for issue in issues[1:]:
            with self.subTest(issue["issue_type"]):
                self.assertTrue(issue["detail"].startswith("Deck q-borrowed-defects: "), issue["detail"])

    def test_two_clean_decks_with_different_sets_pass(self):
        proc = self.run_validator("--deck", "k-clean", "--deck", "l-clean-other")

        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("across 2 deck(s)", proc.stdout)

    def test_an_index_that_does_not_load_stops_the_run_with_exit_2(self):
        # (label, the file written as data/index.json (bytes, or None: no file), the start of the one stderr line)
        cases = [
            ("missing", None, "missing deck index: data/index.json"),
            ("not UTF-8", b'{"commanders": ["\xff"]}', "data/index.json: not valid UTF-8 ("),
            ("not JSON", b'{"commanders": [', "data/index.json: not valid JSON ("),
            ("a list", b"[]", "data/index.json: top level is list, not an object"),
            ("no commanders", b"{}", "data/index.json: 'commanders' is missing or not a list"),
            ("commanders an object", b'{"commanders": {}}', "data/index.json: 'commanders' is missing or not a list"),
            ("a null row", b'{"commanders": [null, {"id": "k-clean", "lastUpdatedSet": "Star Trek"}]}',
             "data/index.json: commanders[0] None is not an object"),
            ("a row with no id", b'{"commanders": [{"lastUpdatedSet": "Star Trek"}]}',
             "data/index.json: commanders[0] id None is not a non-empty string"),
            ("an empty id", b'{"commanders": [{"id": ""}]}',
             "data/index.json: commanders[0] id '' is not a non-empty string"),
            ("a number id", b'{"commanders": [{"id": 5}]}',
             "data/index.json: commanders[0] id 5 is not a non-empty string"),
            ("a repeated id", b'{"commanders": [{"id": "k-clean", "lastUpdatedSet": "Star Trek"}, '
                              b'{"id": "k-clean", "lastUpdatedSet": "The Hobbit"}]}',
             "data/index.json: commanders[1] repeats the id 'k-clean'"),
        ]
        for label, content, message in cases:
            with self.subTest(label):
                if content is None:
                    self.index_file.unlink(missing_ok=True)
                else:
                    self.index_file.write_bytes(content)

                proc = self.run_validator("--deck", "k-clean")

                self.assertEqual(proc.returncode, 2, proc.stderr)
                self.assertEqual(len(proc.stderr.splitlines()), 1, proc.stderr)
                self.assertTrue(proc.stderr.startswith(message), proc.stderr)
                self.assertEqual(proc.stdout, "")

    def test_an_index_that_cannot_be_read_stops_the_run_with_exit_2(self):
        self.index_file.unlink()
        self.index_file.mkdir()

        proc = self.run_validator("--deck", "k-clean")

        self.assertEqual(proc.returncode, 2, proc.stderr)
        self.assertEqual(len(proc.stderr.splitlines()), 1, proc.stderr)
        self.assertTrue(proc.stderr.startswith("data/index.json: cannot be read (IsADirectoryError"), proc.stderr)


class ImportTests(unittest.TestCase):
    def test_the_module_imports_in_a_new_process(self):
        """The validator puts its own folder on sys.path, so its sibling
        gate_tags_lib imports when the validator is imported or run as
        scripts.validate_deck_json from the repository root, without another
        module having done it first."""
        root = Path(validator.__file__).resolve().parent.parent
        imported = "import scripts.validate_deck_json as m; print(m.gate_tags_lib.__name__)"
        for label, args in (("import", ["-c", imported]), ("-m", ["-m", "scripts.validate_deck_json", "--help"])):
            with self.subTest(label):
                proc = subprocess.run([sys.executable, *args], cwd=root, capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("gate_tags_lib" if label == "import" else "usage:", proc.stdout)


if __name__ == "__main__":
    unittest.main()
