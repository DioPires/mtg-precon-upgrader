"""The Game Changers list's five categories (owner-approved plan "Adopt the
official Commander brackets of 2026-12-14", step 1).

data/game-changers.json holds the list as a `categories` object, and
scripts/bracket_lib.py's load_game_changers is its one reader. The command-line
cases run scripts/check_game_changers.py and scripts/generate_candidate_pool.py
from copies of themselves in a temporary fleet, as in
tests/test_validate_deck_card_names.py.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))

import bracket_lib  # noqa: E402

# A valid categories object for the temporary fleets (real names, one or two a
# category).
VALID = {
    "fastMana": ["Mana Vault", "Ancient Tomb"],
    "disruption": ["Tergrid, God of Fright", "Orcish Bowmasters"],
    "tutors": ["Demonic Tutor"],
    "resourceAdvantage": ["Rhystic Study"],
    "comboPieces": ["Thassa's Oracle"],
}


def _copy_scripts(root: Path, *names: str) -> None:
    (root / "scripts").mkdir()
    for name in names:
        (root / "scripts" / name).write_text((SCRIPTS / name).read_text(encoding="utf-8"), encoding="utf-8")


def _ts_mirror(names) -> str:
    rows = "".join(f"  {json.dumps(name)},\n" for name in names)
    return f"export const GAME_CHANGERS: readonly string[] = [\n{rows}];\n"


DIRECTORY = object()  # a `_place_gc_file` content that puts a directory at the file's path
INVALID_UTF8 = b'{"categories": {"fastMana": ["Mox \xff"]}}'


def _place_gc_file(data: Path, content) -> None:
    """Write data/game-changers.json: text, raw bytes, DIRECTORY, or None (no file)."""
    path = data / "game-changers.json"
    if content is DIRECTORY:
        path.mkdir()
    elif isinstance(content, bytes):
        path.write_bytes(content)
    elif content is not None:
        path.write_text(content)


class CheckGameChangersCommandLineTests(unittest.TestCase):
    """check_game_changers.py --offline on a temporary fleet with no decks."""

    def _run(self, gc_file_text, ts_names=None) -> subprocess.CompletedProcess:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            _copy_scripts(root, "check_game_changers.py", "bracket_lib.py", "scryfall_api.py", "scryfall_limit.py",
                          "sync_spellbook_combos.py")
            (root / "data").mkdir()
            (root / "data" / "index.json").write_text(json.dumps({"commanders": []}))
            # The floor check (step 2) reads these two files; with no deck they are read and left unused.
            # The index holds one row, the least sync_spellbook_combos.check_matcher_index accepts.
            (root / "data" / "spellbook").mkdir()
            (root / "data" / "spellbook" / "matcher-index.json").write_text(json.dumps({
                "meta": {"variantCount": 1}, "cards": {"1": {"n": "Card A", "o": ""}, "2": {"n": "Card B", "o": ""}},
                "features": {}, "templates": {}, "variants": [{"id": "1-2", "u": [1, 2], "c": [], "r": [], "p": []}]}))
            (root / "data" / "card-metadata.json").write_text("{}")
            _place_gc_file(root / "data", gc_file_text)
            all_names = [name for names in VALID.values() for name in names]
            ts = root / "web" / "src" / "data" / "gameChangers.ts"
            ts.parent.mkdir(parents=True)
            ts.write_text(_ts_mirror(all_names if ts_names is None else ts_names))
            return subprocess.run(
                [sys.executable, str(root / "scripts" / "check_game_changers.py"), "--offline"],
                cwd=root, capture_output=True, text=True,
            )

    def _file(self, categories) -> str:
        return json.dumps({"description": "test", "categories": categories})

    def test_a_valid_file_and_mirror_pass(self):
        proc = self._run(self._file(VALID))
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("ts mirror: ok (7 cards)", proc.stdout)

    def test_each_malformed_file_exits_1_naming_the_defect(self):
        without_tutors = {k: v for k, v in VALID.items() if k != "tutors"}
        valid_body = json.dumps(VALID)[1:-1]
        cases = [
            ("missing key", self._file(without_tutors), "missing category key(s) ['tutors']"),
            ("extra key", self._file({**VALID, "landDenial": ["Armageddon"]}),
             "unknown category key(s) ['landDenial']"),
            ("empty list", self._file({**VALID, "comboPieces": []}),
             "category 'comboPieces' is not a non-empty list"),
            ("not a list", self._file({**VALID, "comboPieces": "Thassa's Oracle"}),
             "category 'comboPieces' is not a non-empty list"),
            ("blank name", self._file({**VALID, "tutors": ["Demonic Tutor", "  "]}),
             "category 'tutors' holds a blank name '  '"),
            ("non-string", self._file({**VALID, "tutors": ["Demonic Tutor", 7]}),
             "category 'tutors' holds a non-string 7"),
            ("padded name", self._file({**VALID, "tutors": ["Demonic Tutor", " Vampiric Tutor"]}),
             "category 'tutors' holds a name with leading or trailing whitespace ' Vampiric Tutor'"),
            ("trailing-padded name", self._file({**VALID, "resourceAdvantage": ["Rhystic Study", "Mana Drain "]}),
             "category 'resourceAdvantage' holds a name with leading or trailing whitespace 'Mana Drain '"),
            ("full two-faced name", self._file({**VALID, "disruption": [
                "Tergrid, God of Fright // Tergrid's Lantern", "Orcish Bowmasters"]}),
             "category 'disruption' holds \"Tergrid, God of Fright // Tergrid's Lantern\": "
             "the list names a two-faced card by its front face"),
            ("twice in one category", self._file({**VALID, "tutors": ["Demonic Tutor", "Demonic Tutor"]}),
             "'Demonic Tutor' is listed twice in 'tutors'"),
            ("in two categories", self._file({**VALID, "comboPieces": ["Thassa's Oracle", "Demonic Tutor"]}),
             "'Demonic Tutor' is listed in both 'tutors' and 'comboPieces'"),
            ("case variant twice in one category", self._file({**VALID, "tutors": ["Demonic Tutor", "demonic tutor"]}),
             "'demonic tutor' is listed twice in 'tutors' (as 'Demonic Tutor')"),
            ("case variant in two categories", self._file({**VALID, "comboPieces": ["Thassa's Oracle", "DEMONIC TUTOR"]}),
             "'DEMONIC TUTOR' is listed in both 'tutors' and 'comboPieces' (as 'Demonic Tutor')"),
            ("repeated category key", '{"categories": {%s, "fastMana": []}}' % valid_body,
             "repeats the key 'fastMana'"),
            ("repeated categories", '{"categories": {%s}, "categories": {%s}}' % (valid_body, valid_body),
             "repeats the key 'categories'"),
            ("top level not an object", json.dumps([VALID]), "top level is list, not an object"),
            ("categories missing", json.dumps({"description": "test"}), "'categories' is missing or not an object"),
            ("categories not an object", json.dumps({"categories": ["Mana Vault"]}),
             "'categories' is missing or not an object"),
            ("flat list", json.dumps({"description": "test", "cards": ["Mana Vault"]}),
             "holds the old flat 'cards' list"),
            ("missing file", None, "file is missing"),
            ("invalid UTF-8", INVALID_UTF8, "not valid UTF-8"),
            ("directory at the path", DIRECTORY, "cannot be read (IsADirectoryError"),
        ]
        for label, text, defect in cases:
            with self.subTest(label):
                proc = self._run(text)
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn(defect, proc.stdout)
                self.assertNotIn("Traceback", proc.stderr)

    def test_a_name_missing_from_the_ts_mirror_exits_1(self):
        names = [name for names in VALID.values() for name in names if name != "Rhystic Study"]
        proc = self._run(self._file(VALID), ts_names=names)
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn("ts mirror out of sync: ts-only [], json-only ['Rhystic Study']", proc.stdout)


class CandidatePoolGameChangerCommandLineTests(unittest.TestCase):
    """generate_candidate_pool.py --all on a temporary fleet of three decks
    labelled "3", "4" and "5", with an owned file so the private ranking is
    written too.

    The bracket-fit term (`score_breakdown.bracket_fit`) is 15 for a card off
    the list, 10 for a Game Changer at bracket 5 and above, 0 below: the rule
    the plan's ruling R5 keeps, as `score_card` in
    scripts/generate_candidate_pool.py codes it. The mirror names Tergrid by
    its full double-faced name, as Scryfall does; the list names its front face.
    One Game Changer of each category is in the mirror.
    """

    LABELS = {"label-3": "3", "label-4": "4", "label-5": "5"}
    TERGRID = "Tergrid, God of Fright // Tergrid's Lantern"
    # Orcish Bowmasters and Tergrid (disruption), and one card of each other category.
    GAME_CHANGERS = (TERGRID, "Orcish Bowmasters", "Mana Vault", "Demonic Tutor", "Rhystic Study", "Thassa's Oracle")
    ENTERS = "When this creature enters, exile another target creature you control, then return it to the battlefield."

    def _card(self, name, **extra):
        return {"name": name, "cmc": 3, "mana_cost": "", "type_line": "Creature — Test",
                "oracle_text": self.ENTERS, "color_identity": ["B"], **extra}

    def _run(self, root: Path, gc_file_content) -> subprocess.CompletedProcess:
        _copy_scripts(root, "generate_candidate_pool.py", "bracket_lib.py", "auto_tag_roles.py")
        data = root / "data"
        data.mkdir()
        _place_gc_file(data, gc_file_content)
        (data / "discovery-playbook.json").write_text(json.dumps({"archetypes": {"etb-flicker": {
            "name": "ETB Value / Flicker", "oracle_patterns": ["when [^.]*enters"],
            "type_constraints": [], "staples": [], "anti_patterns": [],
        }}}))
        for deck_id, label in self.LABELS.items():
            (data / "commanders" / deck_id).mkdir(parents=True)
            (data / "commanders" / deck_id / "deck.json").write_text(json.dumps({
                "commander": "Test Commander", "bracket": label,
                "archetypes": ["etb-flicker"], "decklist": [],
            }))
        priv = root / "priv_data"
        priv.mkdir()
        tergrid = self._card(self.TERGRID, card_faces=[
            {"name": "Tergrid, God of Fright", "oracle_text": self.ENTERS},
            {"name": "Tergrid's Lantern", "oracle_text": "{T}: Target player loses 3 life."},
        ])
        (priv / "scryfall-oracle.json").write_text(json.dumps(
            [self._card("Test Commander", oracle_text="Vigilance"), tergrid]
            + [self._card(name) for name in self.GAME_CHANGERS[1:] + ("Plain Blinker",)]
        ))
        (priv / "owned_formatted.csv").write_text("name,quantity\nPlain Blinker,1\n")
        return subprocess.run(
            [sys.executable, str(root / "scripts" / "generate_candidate_pool.py"), "--all"],
            cwd=root, capture_output=True, text=True,
        )

    def test_game_changer_flag_and_bracket_fit_at_each_label(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            proc = self._run(root, json.dumps({"categories": VALID}))
            self.assertEqual(proc.returncode, 0, proc.stderr)
            pools = {}
            for deck_id in self.LABELS:
                pools[("public", deck_id)] = json.loads(
                    (root / "data" / "commanders" / deck_id / "candidates.json").read_text())
                pools[("private", deck_id)] = json.loads(
                    (root / "priv_data" / "candidates" / f"{deck_id}.json").read_text())

        gc_fit = {"label-3": 0.0, "label-4": 0.0, "label-5": 10.0}
        for (kind, deck_id), pool in pools.items():
            with self.subTest(kind=kind, deck=deck_id):
                got = {c["name"]: (c["game_changer"], c["score_breakdown"]["bracket_fit"]) for c in pool["candidates"]}
                self.assertEqual(got, {
                    **{name: (True, gc_fit[deck_id]) for name in self.GAME_CHANGERS},
                    "Plain Blinker": (False, 15.0),
                })

    def test_an_unreadable_list_exits_1_naming_the_defect_and_writes_nothing(self):
        cases = [
            ("missing file", None, "file is missing"),
            ("invalid UTF-8", INVALID_UTF8, "not valid UTF-8"),
            ("directory at the path", DIRECTORY, "cannot be read (IsADirectoryError"),
        ]
        for label, content, defect in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve()  # the script names its path resolved
                proc = self._run(root, content)
                self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
                self.assertIn(f"Game Changers list: {root / 'data' / 'game-changers.json'}", proc.stderr)
                self.assertIn(defect, proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)
                self.assertEqual(sorted(p.name for p in root.rglob("candidates*")), [])


class CategoryLiteralTest(unittest.TestCase):
    """Pins data/game-changers.json against an independent source, a case no
    command-line run can reach: the five lists below were typed from the WotC
    announcement "Commander Brackets Beta Update, December 14, 2026"
    (https://magic.wizards.com/en/news/announcements/commander-brackets-beta-update-december-14-2026),
    fetched and read on 2026-12-16. The article lists each card under one
    category; its note that Tainted Pact is also a combo piece does not list
    it there.
    """

    ARTICLE = {
        "disruption": [
            "Aura Shards", "Braids, Cabal Minion", "Cyclonic Rift", "Drannith Magistrate", "Farewell",
            "Fierce Guardianship", "Force of Will", "Glacial Chasm", "Grand Arbiter Augustin IV", "Humility",
            "Narset, Parter of Veils", "Notion Thief", "Opposition Agent", "Orcish Bowmasters",
            "Teferi's Protection", "Tergrid, God of Fright", "The Tabernacle at Pendrell Vale",
        ],
        "tutors": [
            "Crop Rotation", "Demonic Consultation", "Demonic Tutor", "Enlightened Tutor", "Entomb", "Gamble",
            "Gifts Ungiven", "Imperial Seal", "Intuition", "Mystical Tutor", "Natural Order",
            "Survival of the Fittest", "Tainted Pact", "Vampiric Tutor", "Worldly Tutor",
        ],
        "resourceAdvantage": [
            "Bolas's Citadel", "Field of the Dead", "Griselbrand", "Jeska's Will", "Mana Drain", "Necropotence",
            "Rhystic Study", "Seedborn Muse", "Smothering Tithe", "Sylvan Primordial", "The One Ring",
        ],
        "fastMana": [
            "Ancient Tomb", "Chrome Mox", "Gaea's Cradle", "Gemstone Caverns", "Grim Monolith",
            "Lion's Eye Diamond", "Mana Vault", "Mishra's Workshop", "Mox Amber", "Mox Diamond", "Mox Opal",
            "Serra's Sanctum",
        ],
        "comboPieces": ["Ad Nauseam", "Displacer Kitten", "Thassa's Oracle", "Underworld Breach"],
    }

    def test_the_file_holds_the_article_s_five_lists(self):
        names, categories = bracket_lib.load_game_changers(bracket_lib.GAME_CHANGERS_FILE)
        self.assertEqual({k: sorted(v) for k, v in categories.items()},
                         {k: sorted(v) for k, v in self.ARTICLE.items()})
        self.assertEqual(len(names), 59)


if __name__ == "__main__":
    unittest.main()
