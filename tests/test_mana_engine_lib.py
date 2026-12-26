"""The shared mana engine's contracts (scripts/mana_engine_lib.py) that no
fixed game reaches: what a deck module offers its callers, the record's shape,
the declarations it refuses, its independence of cards and of the hand-read
mana table, and the command line. The games it plays are pinned through the
deck's module (tests/test_mana_simulation_anvil_chorus.py).
"""

import ast
import copy
import importlib
import json
import os
import pickle
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from tests.test_mana_simulation_tables import BASICS, card_names

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import mana_engine_lib as engine

METADATA_FILE = ROOT / "data" / "card-metadata.json"
DECK_FILE = ROOT / "data" / "commanders" / "anvil-chorus" / "deck.json"
MODULE_FILE = ROOT / "scripts" / "mana_simulation_anvil_chorus.py"
ENGINE_FILE = ROOT / "scripts" / "mana_engine_lib.py"
METADATA = json.loads(METADATA_FILE.read_text())
DECK_DATA = json.loads(DECK_FILE.read_text())
# The tests import a deck module by the first name, the exporter by the second.
IMPORT_NAMES = ("scripts.mana_simulation_anvil_chorus", "mana_simulation_anvil_chorus")
TURNS = list(range(1, 11))


class ModuleContractTests(unittest.TestCase):
    def test_a_deck_module_offers_what_the_exporter_and_the_tests_call(self):
        for name in IMPORT_NAMES:
            with self.subTest(module=name):
                sim = importlib.import_module(name)
                cards = sim.build_decklist(DECK_DATA)
                self.assertEqual({type(card) for card in cards}, {str})
                self.assertEqual({kind: type(names) for kind, names in sim.classify_cards(cards, METADATA).items()},
                                 {"lands": list, "rocks": list, "spells": list})
                # The exporter sends _run_chunk to worker processes.
                run_chunk = pickle.loads(pickle.dumps(sim._run_chunk))
                chunk = run_chunk((cards, METADATA, 2))
                self.assertEqual(sum(chunk["mulligan_attempts"].values()), 2)
                self.assertEqual(sum(sim.merge_stats([chunk, chunk])["mulligan_attempts"].values()), 4)
                self.assertEqual(len(sim.run_simulation(cards, METADATA, 3)["mana_by_turn"][1]), 3)
                self.assertEqual(len(sim.run_simulation(cards, METADATA, num_games=1)["mana_by_turn"][10]), 1)
                kept = sim.commander_mulligan(["Plains"] * 20, METADATA, {"Plains"})
                self.assertEqual((kept.hand, kept.library, kept.mulligan_attempt),
                                 (["Plains"] * 7, ["Plains"] * 13, 0))
                self.assertEqual(sim.parse_mana_cost("{X}{3}{W} // {W}{W}"),
                                 {"generic": 3, "W": 1, "total": 4, "X": True})
                self.assertEqual({rock: entry["cmc"] for rock, entry in sim.ROCK_DEFS.items()},
                                 {"Sol Ring": 1, "Arcane Signet": 2})
                self.assertEqual(sim.NUM_TURNS, 10)
                self.assertIs(sim.random, random)


def misfits(record, games):
    """The keys of ``record`` whose figures are not what the exporter reads
    from a run of ``games`` games: whole numbers (no bool, float or text), one
    a game in a list, a count of games elsewhere, by turn or by number."""
    def figure(value, most):
        return type(value) is int and 0 <= value <= most

    def lists(values):
        return list(values) == TURNS and all(
            type(row) is list and len(row) == games and all(figure(value, 99) for value in row)
            for row in values.values())

    def counts(values, turns=TURNS):
        return list(values) == turns and all(figure(value, games) for value in values.values())

    def shares(values, most):
        return (type(values) is Counter and all(figure(key, most) for key in values)
                and all(figure(value, games) for value in values.values()) and sum(values.values()) == games)

    shape = {
        "mana_by_turn": lists, "w_by_turn": lists,
        "zero_w_by_turn": counts, "commander_by_turn": counts, "castable_spell_by_turn": counts,
        "hand_land_counts": lambda values: shares(values, 7),
        "mulligan_attempts": lambda values: shares(values, 2),
        "commander_castable_turn": lambda values: (type(values) is list and len(values) <= games
                                                   and all(figure(turn, 10) and turn for turn in values)),
        "curve_out_games": lambda value: figure(value, games),
        "tapped_land_turns": lambda values: counts(values, [1, 2]),
    }
    return sorted(set(record) ^ set(shape)) + [key for key in shape if key in record and not shape[key](record[key])]


class RecordTests(unittest.TestCase):
    def test_a_run_and_a_merged_run_return_the_ten_keys_and_whole_numbers(self):
        sim = importlib.import_module(IMPORT_NAMES[0])
        cards = sim.build_decklist(DECK_DATA)
        first, second = sim.run_simulation(cards, METADATA, 20), sim.run_simulation(cards, METADATA, 30)
        merged = sim.merge_stats([first, second])
        for label, record, games in (("a run", first, 20), ("merged", merged, 50)):
            with self.subTest(label):
                self.assertEqual(misfits(record, games), [])

    def test_merging_leaves_its_records_as_they_were(self):
        sim = importlib.import_module(IMPORT_NAMES[0])
        cards = sim.build_decklist(DECK_DATA)
        records = [sim.run_simulation(cards, METADATA, games) for games in (20, 30)]
        before = copy.deepcopy(records)
        sim.merge_stats(records)
        self.assertEqual(records, before)


class DeclarationTests(unittest.TestCase):
    """A made-up deck the engine plays, then one fault at a time: refused as
    it is declared, so before any deal."""

    GOOD = {
        "deck_id": "probe-deck", "colour": "W", "commander_cost": "{W}",
        "lands": {"Field": engine.Land("W", 1), "Slow Field": engine.Land("C", 0, engine.Tapped())},
        "rocks": {"Stone": engine.Rock("{1}", "CC")},
        "searches": {"Map": engine.LandSearch("Field", (engine.Goes.HAND,))},
    }

    def faults(self):
        """What is wrong, the changed fields, and what the refusal names."""
        def land(*facts):
            return {"lands": {**self.GOOD["lands"], "Odd Land": engine.Land(*facts)}}

        def rock(*facts):
            return {"rocks": {"Odd Rock": engine.Rock(*facts)}}

        def search(*facts):
            return {"searches": {"Odd Map": engine.LandSearch(*facts)}}
        to_hand = (engine.Goes.HAND,)
        return (
            ("two colours", {"colour": "WU"}, "one-colour"),
            ("no colour", {"colour": ""}, "one-colour"),
            ("colourless", {"colour": "C"}, "one-colour"),
            ("a commander cost of another colour", {"commander_cost": "{U}"}, "{U}"),
            ("a blank commander cost", {"commander_cost": " "}, "the commander"),
            ("a commander cost of two halves", {"commander_cost": "{W//U}"}, "the commander"),
            ("a commander cost with {X}", {"commander_cost": "{X}{W}"}, "the commander"),
            ("a land that is no Land", {"lands": {**self.GOOD["lands"], "Odd Land": SimpleNamespace(
                makes="W", rank=1, entry=engine.Untapped())}}, "Odd Land"),
            ("a land of either of two colours", land("WU", 1), "Odd Land"),
            ("a land of another colour", land("U", 1), "Odd Land"),
            ("a rank that is a text", land("W", "1"), "Odd Land"),
            ("no rank", land("W", None), "Odd Land"),
            ("an entry rule it does not know", land("W", 1, "tapped"), "Odd Land"),
            ("an entry rule not filled in", land("W", 1, engine.Tapped), "Odd Land"),
            ("a number of other lands that is a text", land("W", 1, engine.NeedsOtherLands("2")), "Odd Land"),
            ("no other land needed", land("W", 1, engine.NeedsOtherLands(0)), "Odd Land"),
            ("needed lands that can be changed", land("W", 1, engine.NeedsLand({"Field"})), "Odd Land"),
            ("no needed land named", land("W", 1, engine.NeedsLand(frozenset())), "Odd Land"),
            ("a needed land not declared", land("W", 1, engine.NeedsLand(frozenset({"Feild"}))), "Odd Land"),
            ("a rock that is no Rock", {"rocks": {"Odd Rock": SimpleNamespace(cost="{1}", makes="C")}}, "Odd Rock"),
            ("a rock of another colour", rock("{1}", "WU"), "Odd Rock"),
            ("a rock with no mana", rock("{1}", ""), "Odd Rock"),
            ("a rock whose mana is no text", rock("{1}", ["C"]), "Odd Rock"),
            ("a rock cost it does not read", rock("{S}", "W"), "{S}"),
            ("a blank rock cost", rock("", "W"), "Odd Rock"),
            ("a rock cost without braces", rock("1", "W"), "Odd Rock"),
            ("a rock cost of two halves", rock("{1//2}", "W"), "Odd Rock"),
            ("a rock cost with {X}", rock("{X}", "W"), "Odd Rock"),
            ("a search that is no LandSearch", {"searches": {"Odd Map": SimpleNamespace(
                finds="Field", goes=to_hand)}}, "Odd Map"),
            ("a destination it does not know", search("Field", ("hand",)), "Odd Map"),
            ("no destination", search("Field", ()), "Odd Map"),
            ("destinations that can be changed", search("Field", [engine.Goes.HAND]), "Odd Map"),
            ("a search for a land not declared", search("Isle", to_hand), "Odd Map"),
            ("a search for a land that enters tapped", search("Slow Field", to_hand), "Odd Map"),
            ("a card that is a land and a rock", {"rocks": {"Field": engine.Rock("{1}", "W")}}, "Field"),
            ("a card that is a land and a search", {"searches": {"Field": engine.LandSearch("Field", to_hand)}},
             "Field"),
            ("a card that is a rock and a search", {"searches": {"Stone": engine.LandSearch("Field", to_hand)}},
             "Stone"),
        )

    def test_a_deck_the_engine_cannot_play_is_refused(self):
        engine.ManaDeck(**self.GOOD)
        for label, fault, said in self.faults():
            with self.subTest(label), self.assertRaises(ValueError) as refused:
                engine.ManaDeck(**{**self.GOOD, **fault})
            with self.subTest(label, part="message"):
                self.assertIn("mana_simulation_probe_deck: ", str(refused.exception))
                self.assertIn(said, str(refused.exception))

    def test_a_checked_table_cannot_be_changed(self):
        # Neither through the declaration nor through the table it was given,
        # here and in the copy a worker process gets.
        given = {"Field": engine.Land("W", 1)}
        deck = engine.ManaDeck(**{**self.GOOD, "lands": given})
        given["Field"] = engine.Land("WU", 5)
        self.assertEqual(deck.lands["Field"], engine.Land("W", 1))
        try:
            sent = pickle.loads(pickle.dumps(deck))
        except TypeError as error:
            self.fail(f"the declaration cannot be sent: {error}")
        self.assertEqual(sent, deck)
        for label, copy in (("declared", deck), ("sent", sent)):
            for table, card in (("lands", "Field"), ("rocks", "Stone"), ("searches", "Map")):
                with self.subTest(label, table=table), self.assertRaises(TypeError):
                    getattr(copy, table)[card] = None


def code_strings(path: Path) -> list:
    """The string literals of a file's code, f-string parts included; no
    comment or docstring."""
    tree = ast.parse(path.read_text())
    documentation = {id(node.body[0].value) for node in ast.walk(tree)
                     if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef))
                     and ast.get_docstring(node, clean=False) is not None}
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in documentation]


# Run in a fresh process: every file opened while the deck module is imported,
# every file opened while games are played, and where the engine came from.
OPENED_FILES = f"""
import json, sys
opened = []
sys.addaudithook(lambda event, args: event == "open" and opened.append(str(args[0])))
sys.path.insert(0, {str(ROOT / "scripts")!r})
import mana_simulation_anvil_chorus as sim
imported = list(opened)
metadata = json.load(open({str(METADATA_FILE)!r}))
cards = sim.build_decklist(json.load(open({str(DECK_FILE)!r})))
opened.clear()
sim._run_chunk((cards, metadata, 50))
print(json.dumps([imported, list(opened), sys.modules["mana_engine_lib"].__spec__.origin]))
"""


class IndependenceTests(unittest.TestCase):
    """Decision 13 of 2026-12-22: the engine holds no card fact, and the
    hand-read mana table is no input of it."""

    def test_the_engine_names_no_card(self):
        # A literal that is a card's name, a face's or a basic land's. Not
        # seen: a name built from parts.
        names = card_names() | BASICS
        self.assertIn("Plains", names)
        self.assertEqual([text for text in code_strings(ENGINE_FILE) if text in names], [])

    def test_no_code_of_the_engine_or_the_deck_module_refers_to_the_table(self):
        self.assertEqual([(path.name, text) for path in (ENGINE_FILE, MODULE_FILE) for text in code_strings(path)
                          if "goldfish_mana" in text or "fixtures" in text], [])

    def test_importing_and_running_the_deck_module_reads_neither_the_table_nor_any_file(self):
        # Nothing under tests/ is opened as the module is imported (through
        # another module too), and nothing at all while games are played. Not
        # seen: a fact copied by hand from the table. Run without cached
        # bytecode, then with it (Python then opens no .py file), in a cache
        # folder of its own.
        with tempfile.TemporaryDirectory() as cache:
            environment = {**os.environ, "PYTHONPYCACHEPREFIX": cache}
            environment.pop("PYTHONDONTWRITEBYTECODE", None)
            for label, reads_source in (("cold", True), ("warm", False)):
                with self.subTest(cache=label):
                    done = subprocess.run([sys.executable, "-c", OPENED_FILES], env=environment,
                                          capture_output=True, text=True, check=True)
                    imported, played, origin = json.loads(done.stdout)
                    self.assertEqual(Path(origin).resolve(), ENGINE_FILE)
                    self.assertEqual(str(ENGINE_FILE) in imported, reads_source)
                    self.assertEqual([path for path in imported
                                      if path.startswith(str(ROOT / "tests")) or "goldfish_mana" in path], [])
                    self.assertEqual(played, [])


class CommandLineTests(unittest.TestCase):
    def copied_repo(self) -> Path:
        """A temporary copy (no link) of the files the module's command line
        needs, so that a run that writes cannot reach the checkout."""
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        repo = Path(folder.name)
        shutil.copytree(ROOT / "scripts", repo / "scripts", ignore=lambda path, names: [
            name for name in names if not name.endswith(".py")])
        shutil.copytree(DECK_FILE.parent, repo / DECK_FILE.parent.relative_to(ROOT))
        shutil.copy(METADATA_FILE, repo / METADATA_FILE.relative_to(ROOT))
        return repo

    @staticmethod
    def run_copy(repo, *arguments):
        """The copied module as its user runs it, from the copy's root and with
        no module path inherited."""
        environment = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
        return subprocess.run([sys.executable, str(repo / MODULE_FILE.relative_to(ROOT)), *arguments],
                              cwd=repo, env=environment, capture_output=True, text=True)

    def test_the_json_mode_writes_the_decks_simulation(self):
        # The real run, exporter included, over a marker. The literals: the
        # commander, 100,000 games, a deck of 99. Not covered: an export the
        # exporter's validate_output refuses, which no edit of the copied data
        # makes (it asks for keys and turns the exporter always writes).
        repo = self.copied_repo()
        written = repo / DECK_FILE.parent.relative_to(ROOT) / "simulation.json"
        written.write_text("marker")
        done = self.run_copy(repo, "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        text = written.read_text()
        self.assertNotEqual(text, "marker")
        try:
            result = json.loads(text)
        except json.JSONDecodeError as error:
            self.fail(f"the file written is not JSON: {error}")
        self.assertEqual((result["commanderTiming"]["name"], result["metadata"]["numGames"],
                          result["deckComposition"]["totalCards"]), ("Fíli the Pathfinder", 100_000, 99))

    def test_the_arguments_are_read_before_any_file(self):
        # With no deck.json, then one that is no JSON: --help still explains
        # the module and an unknown option is still refused as one.
        repo = self.copied_repo()
        deck_file = repo / DECK_FILE.relative_to(ROOT)
        for label, damage in (("no deck.json", deck_file.unlink), ("no JSON", lambda: deck_file.write_text("{"))):
            damage()
            with self.subTest(label, option="--help"):
                done = self.run_copy(repo, "--help")
                self.assertEqual((done.returncode, done.stderr), (0, ""))
                self.assertIn("Monte Carlo mana base simulation for Anvil Chorus (Fíli the Pathfinder)",
                              " ".join(done.stdout.split()))
            with self.subTest(label, option="--nope"):
                done = self.run_copy(repo, "--nope")
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn("unrecognized arguments: --nope", done.stderr)

    def test_the_console_mode_prints_the_deck_and_seven_figures(self):
        # The deck's counts are those of DeckTests in
        # test_mana_simulation_anvil_chorus.py.
        done = self.run_copy(self.copied_repo())
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertRegex(done.stdout, "".join((
            r"\ABuilding Fíli the Pathfinder decklist\.\.\.\n",
            r"Decklist: 99 cards\n",
            r"Lands: 39 \(incl\. 3 MDFCs\), rocks: 2, spells: 58\n",
            r"Running 100,000 game simulations \(\d+ workers\)\.\.\.\n",
            r"\n--- Results \(100,000 games\) ---\n",
            *(rf"  T{turn} median mana: \d+\n" for turn in (3, 4, 5)),
            r"  Kept first hand: \d+\.\d%\n",
            *(rf"  Commander by T{turn}: \d+\.\d%\n" for turn in (4, 5)),
            r"  Commander median turn: \d+\.\d\n\Z")))


if __name__ == "__main__":
    unittest.main()
