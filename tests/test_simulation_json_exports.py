import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tests.test_mana_engine_lib import ROOT, copied_repo, deck_data, run_copy


# Added to a copied exporter: its own export of the deck, at 16 games of each
# simulation, less a key its validate_output asks for.
WITHOUT_THE_GOLDFISH = """

NUM_GAMES = GOLDFISH_GAMES = 16


whole_export = export_deck


def export_deck(deck_id, metadata):
    result = whole_export(deck_id, metadata)
    del result["goldfish"]
    return result
"""


class EngineCommandLineTests(unittest.TestCase):
    """The --json run of a module on the shared mana engine, as its user runs
    it, in a temporary copy, with the project's own exporter and validation."""

    SIMULATION = "data/commanders/stampede-acres/simulation.json"

    def test_a_valid_export_of_the_deck_is_written(self):
        # The file written over a marker is stampede-acres' own, not another
        # deck's: its commander, Baylen, the Haymaker, and the combo lines the
        # goldfish read are those of its deck file (winConditions kind
        # "combo").
        repo = copied_repo(self, "stampede-acres")
        (repo / self.SIMULATION).write_text("marker")
        done = run_copy(repo, "stampede-acres", "--json")
        self.assertEqual(done.returncode, 0, done.stderr)
        result = json.loads((repo / self.SIMULATION).read_text())
        lines = [{"pieces": w["pieces"]} for w in deck_data("stampede-acres")["winConditions"]
                 if w.get("kind") == "combo"]
        self.assertTrue(lines)
        self.assertEqual((result["commanderTiming"]["name"], result["metadata"]["numGames"],
                          result["goldfish"]["comboLines"]),
                         ("Baylen, the Haymaker", 100_000, lines))

    def test_an_invalid_export_is_refused_and_leaves_the_file_as_it_was(self):
        repo = copied_repo(self, "stampede-acres")
        with open(repo / "scripts" / "export_simulation_results.py", "a") as exporter:
            exporter.write(WITHOUT_THE_GOLDFISH)
        before = (repo / self.SIMULATION).read_bytes()
        done = run_copy(repo, "stampede-acres", "--json")
        self.assertEqual((repo / self.SIMULATION).read_bytes(), before)
        self.assertIn("VALIDATION FAIL [stampede-acres]: missing key 'goldfish'", done.stdout)
        self.assertEqual(done.returncode, 1)
        self.assertIn("ValueError: stampede-acres: the export produced invalid simulation output", done.stderr)


def add_deck(repo, deck_id):
    folder = f"data/commanders/{deck_id}"
    shutil.copytree(ROOT / folder, repo / folder)


def before_main(repo, code):
    """Put ``code`` into the copied exporter before it runs: a worker process
    imports the file too, and runs it."""
    exporter = repo / "scripts/export_simulation_results.py"
    text, main = exporter.read_text(), '\nif __name__ == "__main__":\n'
    assert text.count(main) == 1
    exporter.write_text(text.replace(main, code + main))


def export(repo, *arguments, games=16):
    """The copied exporter's command line, as its user runs it."""
    return subprocess.run([sys.executable, str(repo / "scripts/export_simulation_results.py"), *arguments,
                           "--games", str(games), "--goldfish-games", "16"], cwd=repo, capture_output=True, text=True)


def simulation(folder, deck_id):
    return json.loads((folder / deck_id / "simulation.json").read_text())


# A new deck's module, whose declaration holds what the engine's Declaration
# lists and nothing more, and whose simulation is never run.
NEW_DECK = """
from types import SimpleNamespace

from mana_engine_lib import Simulation


def answer(*_):
    raise AssertionError("not run")


ENGINE = type("NewDeck", (Simulation,), dict.fromkeys(
    ("cards_of", "new_game", "castable_sources", "land_rank", "play"), answer))(SimpleNamespace(
        deck_id="new-deck", commander="", lands={}, published={}, colours="W", figures={}, own_record=dict,
        refusal=ValueError))
"""


class FleetCommandLineTests(unittest.TestCase):
    """The export's own command line in a temporary copy whose data/index.json,
    mana simulation modules or commander's colours do not agree."""

    DECK = "stampede-acres"     # Baylen, the Haymaker {R}{G}{W}; its declaration reads all five colours

    def setUp(self):
        self.repo = copied_repo(self, self.DECK)
        self.index = self.repo / "data/index.json"
        self.rows = json.loads(self.index.read_text())["commanders"]
        self.written = self.repo / f"data/commanders/{self.DECK}/simulation.json"
        self.written.write_text("marker")

    def refuses(self, label, said, rows=None, module=None):
        """An export of the deck stops with ``said`` as its error and writes
        nothing, with these rows, and with a module of a new deck."""
        self.index.write_text(json.dumps({"commanders": self.rows if rows is None else rows}))
        new = self.repo / "scripts/mana_simulation_new_deck.py"
        if module is not None:
            new.write_text(module)
        done = export(self.repo, "--deck", self.DECK)
        new.unlink(missing_ok=True)
        with self.subTest(label):
            self.assertEqual((done.returncode, (done.stderr.splitlines() or [""])[-1], self.written.read_text()),
                             (1, said, "marker"))

    def with_row(self, deck_id, **changes):
        return [{**row, **changes} if row["id"] == deck_id else row for row in self.rows]

    def test_a_deck_that_only_one_side_has_stops_the_export_and_is_named(self):
        new = {"id": "new-deck", "name": "New", "colors": ["W"]}
        self.refuses("a row more", "ValueError: new-deck: in data/index.json, with no mana simulation module in "
                                   "scripts/", [*self.rows, new])
        self.refuses("a row less", "ValueError: tidal-legion: a mana simulation module in scripts/, and no entry in "
                                   "data/index.json", [row for row in self.rows if row["id"] != "tidal-legion"])

    def test_a_new_deck_needs_its_row_and_a_module_the_engine_accepts(self):
        # And no more: its declaration holds what the engine's interface asks.
        self.index.write_text(json.dumps({"commanders": [
            *self.rows, {"id": "new-deck", "name": "New", "colors": ["W"]}]}))
        (self.repo / "scripts/mana_simulation_new_deck.py").write_text(NEW_DECK)
        done = export(self.repo, "--deck", self.DECK)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(self.written.read_text())["commanderTiming"]["name"], "Baylen, the Haymaker")

    def test_a_module_that_is_not_its_decks_stops_the_export(self):
        self.refuses("no ENGINE", "TypeError: mana_simulation_new_deck has no ENGINE that is a "
                                  "mana_engine_lib.Simulation", module="DECK = None\n")
        self.refuses("another deck's", "ValueError: mana_simulation_new_deck declares anvil-chorus, whose module is "
                                       "mana_simulation_anvil_chorus",
                     module="from mana_simulation_anvil_chorus import ENGINE\n")

    def test_a_malformed_row_stops_the_export(self):
        added = f"validate_deck_json.DeckIndexError: data/index.json: commanders[{len(self.rows)}] "
        self.refuses("a repeated id", added + "repeats the id 'eternal-agony'",
                     [*self.rows, {"id": "eternal-agony", "name": "Again", "colors": ["B"]}])
        self.refuses("no object", added + "'new-deck' is not an object", [*self.rows, "new-deck"])
        for name in (None, ""):
            self.refuses(f"the name {name!r}", f"ValueError: anvil-chorus: its name in data/index.json, {name!r}, is "
                                               "not a non-empty string", self.with_row("anvil-chorus", name=name))
        for colours in (None, "W", [], ["W", "W"], ["C", "W"]):
            self.refuses(f"the colours {colours!r}",
                         f"ValueError: anvil-chorus: its colors in data/index.json, {colours!r}, are neither ['C'] "
                         "nor different colours out of W, U, B, R and G", self.with_row("anvil-chorus", colors=colours))
        self.refuses("a colour with no figures", "ValueError: anvil-chorus: data/index.json lists U, which its mana "
                                                 "simulation keeps no figures of",
                     self.with_row("anvil-chorus", colors=["W", "U"]))

    def test_colours_that_are_not_the_commanders_are_refused(self):
        # One too few, one too many (which its declaration reads), and none.
        for colours, listed in ((["R", "G"], "R, G"), (["R", "G", "W", "U"], "R, G, W, U"), (["C"], "no colour")):
            self.refuses(f"the colours {colours!r}",
                         f"ValueError: stampede-acres: data/index.json lists {listed}, and its commander, Baylen, the "
                         "Haymaker, is G, R, W in the card data. A commander whose colour identity is wider than its "
                         "own colours needs this rule widened, which is the owner's decision",
                         self.with_row(self.DECK, colors=colours))

    def test_a_commander_with_no_readable_colours_in_the_card_data_is_refused(self):
        cards = self.repo / "data/card-metadata.json"
        whole = json.loads(cards.read_text())
        entry = {key: value for key, value in whole["Baylen, the Haymaker"].items() if key != "colors"}
        for label, colours, shown in (("none", {}, "None"), ("a string", {"colors": "GRW"}, "'GRW'"),
                                      ("a colour twice", {"colors": ["G", "R", "W", "W"]}, "['G', 'R', 'W', 'W']")):
            cards.write_text(json.dumps({**whole, "Baylen, the Haymaker": {**entry, **colours}}))
            self.refuses(label, f"ValueError: stampede-acres: the colors of its commander, Baylen, the Haymaker, in "
                                f"the card data, {shown}, are not a list of different colours out of W, U, B, R and G")

    def test_a_deck_with_no_entry_for_its_cost_reducers_is_refused(self):
        before_main(self.repo, f"\n\ndel SPELL_COST_REDUCERS[{self.DECK!r}]\n")
        self.refuses("no entry", "ValueError: stampede-acres: no entry in SPELL_COST_REDUCERS: add one, "
                                 "{'reducers': {}, 'notModeled': ()} for a deck whose cards change no cost")

    def test_a_deck_that_fails_is_counted_and_the_next_is_exported(self):
        add_deck(self.repo, "anvil-chorus")     # after stampede-acres in data/index.json
        (self.repo / "data/commanders/anvil-chorus/simulation.json").write_text("marker")
        self.index.write_text(json.dumps({"commanders": self.with_row(self.DECK, colors=["R"])}))
        done = export(self.repo, "--deck", "anvil-chorus", "--deck", self.DECK)
        self.assertEqual((done.returncode, done.stdout.splitlines()[-1]), (1, "Done with 1 failure(s)."))
        self.assertEqual(self.written.read_text(), "marker")
        self.assertEqual(simulation(self.repo / "data/commanders", "anvil-chorus")["commanderTiming"]["name"],
                         "Fíli the Pathfinder")

    def test_an_invalid_export_is_not_written(self):
        before_main(self.repo, WITHOUT_THE_GOLDFISH)
        done = export(self.repo, "--deck", self.DECK)
        self.assertEqual((done.returncode, self.written.read_text()), (1, "marker"), done.stderr)
        self.assertIn("VALIDATION FAIL [stampede-acres]: missing key 'goldfish'", done.stdout)
        self.assertEqual(done.stdout.splitlines()[-1], "Done with 1 failure(s).")


FILLER = "Spine of Ish Sah"     # an artifact of {7}: no mana, no creature, no changeling
# Three games in turn, one off each third of the deck as it is listed: a
# game's hand is the last seven cards of its third, and the draws follow from
# the end.
THREE_GAMES = """

_THIRDS = itertools.cycle((33, 66, 99))


def _next_third_last(cards):
    end = next(_THIRDS)
    cards[:] = [*cards[end:], *cards[:end]]


random.shuffle = _next_third_last

"""


def dealt(*games):
    """The 99 whose three games open with these hands and draw these cards;
    fillers are the rest."""
    return [name for hand, draws in games for name in (
        *[FILLER] * (26 - len(draws)), *reversed(draws), *hand, *[FILLER] * (7 - len(hand)))]


class PublishedFiguresTests(unittest.TestCase):
    """Three decks exported by the command line in a temporary copy that lists
    these alone, each 99 made up of cards its simulation knows and 48 games: 16
    of each of three games worked by hand. Every hand of seven is kept, with
    two to five lands or mana sources."""

    # In this order in data/index.json, which is not that of the modules.
    FLEET = ("verdant-tide", "titan-convergence", "hidden-legion")
    DECKS = {
        # Eladamri: the top card at a turn's end is the one the next turn
        # draws. The first game draws Llanowar Elves on turns 3 and 5, the
        # second on turn 5, the third never.
        "verdant-tide": dealt(
            (["Snow-Covered Forest"] * 4, [FILLER, FILLER, "Llanowar Elves", FILLER, "Llanowar Elves"]),
            (["Snow-Covered Forest"] * 4, [*[FILLER] * 4, "Llanowar Elves"]),
            (["Snow-Covered Forest"] * 4, [])),
        # Seven mana first on turns 3, 5 and 9: median 5, mean 17/3. The first
        # game: turn 1, Ancient Tomb's two pay Sol Ring; turn 2, a Wastes, five
        # in all, which pay Thran Dynamo; turn 3, a Wastes, 2 + 1 + 1 + 2 + 3 =
        # 9. The second: Sol Ring's two and the fifth Wastes. The third: the
        # seventh Wastes, drawn on turn 9, after the sixth on turn 8.
        "titan-convergence": dealt(
            (["Ancient Tomb", "Sol Ring", "Wastes", "Wastes", "Thran Dynamo"], []),
            (["Sol Ring", *["Wastes"] * 4], ["Wastes"]),
            (["Wastes"] * 5, [*[FILLER] * 7, "Wastes", "Wastes"])),
        # Nine lands of any colour by turn 9 in every game: The Ur-Dragon's
        # {4}{W}{U}{B}{R}{G}. The first casts Chomping Changeling {2}{G}, a
        # Dragon as every creature type is its own, on turn 2 ("Other Dragon
        # spells you cast cost {1} less"); the second draws and casts it on
        # turn 4; the third has none.
        "hidden-legion": dealt(
            (["Command Tower"] * 4 + ["Chomping Changeling"], ["Command Tower"] * 5),
            (["Command Tower"] * 4, [*["Command Tower"] * 3, "Chomping Changeling", *["Command Tower"] * 2]),
            (["Command Tower"] * 4, ["Command Tower"] * 5)),
    }

    @classmethod
    def setUpClass(cls):
        cls.repo = copied_repo(SimpleNamespace(addCleanup=cls.addClassCleanup), "verdant-tide")
        for deck_id in cls.FLEET[1:]:
            add_deck(cls.repo, deck_id)
        before_main(cls.repo, THREE_GAMES)
        index = cls.repo / "data/index.json"
        rows = {row["id"]: row for row in json.loads(index.read_text())["commanders"]}
        index.write_text(json.dumps({"commanders": [rows[deck_id] for deck_id in cls.FLEET]}))
        for path in (cls.repo / "scripts").glob("mana_simulation_*.py"):
            if path.stem.removeprefix("mana_simulation_").replace("_", "-") not in cls.FLEET:
                path.unlink()
        for deck_id, names in cls.DECKS.items():
            path = cls.repo / f"data/commanders/{deck_id}/deck.json"
            path.write_text(json.dumps({**json.loads(path.read_text()), "winConditions": [], "decklist": [
                {"name": name, "type": "Artifact", "primary_role": "ramp"} for name in names]}))
            path.with_name("simulation.json").write_text("marker")
        cls.done = export(cls.repo, games=48)

    def published(self, deck_id):
        self.assertEqual(self.done.returncode, 0, self.done.stderr)
        return simulation(self.repo / "data/commanders", deck_id)

    def test_every_deck_is_exported_in_the_order_of_the_index(self):
        self.assertEqual([line for line in self.done.stdout.splitlines() if line.startswith("[")],
                         ["[Verdant Tide]", "[Titan Convergence]", "[Hidden Legion]"])
        for deck_id, commander, colours in (
                ("verdant-tide", "Eladamri, Korvecdal", ["G"]), ("titan-convergence", "Zhulodok, Void Gorger", None),
                ("hidden-legion", "The Ur-Dragon", ["W", "U", "B", "R", "G"])):
            with self.subTest(deck_id):
                result = self.published(deck_id)
                self.assertEqual((result["commanderTiming"]["name"], (result["colorBalance"] or {}).get("colors")),
                                 (commander, colours))

    def test_the_decks_asked_for_are_exported_alone_each_to_its_own_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            done = export(self.repo, "--deck", "hidden-legion", "--deck", "verdant-tide", "--output-dir", folder)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual({path.name for path in Path(folder).iterdir()}, {"hidden-legion", "verdant-tide"})
            for deck_id, commander in (("hidden-legion", "The Ur-Dragon"), ("verdant-tide", "Eladamri, Korvecdal")):
                self.assertEqual(simulation(Path(folder), deck_id)["commanderTiming"]["name"], commander)

    def own_figures(self, deck_id):
        """The figures beside those of every deck; the land drops' are."""
        metrics = self.published(deck_id)["specialMetrics"]
        self.assertIn("etbTapped", metrics)
        return {name: figure for name, figure in metrics.items() if name != "etbTapped"}

    @staticmethod
    def by_turn(*values):
        return {str(turn): value for turn, value in enumerate(values, start=1)}

    def test_titan_convergence_publishes_the_turns_with_seven_mana(self):
        self.assertEqual(self.own_figures("titan-convergence"), {"cascadeReadiness": {
            "byTurn": self.by_turn(0.0, 0.0, 33.3, 33.3, 66.7, 66.7, 66.7, 66.7, 100.0, 100.0), "medianTurn": 5}})

    def test_verdant_tide_publishes_the_creatures_on_top(self):
        figures = self.own_figures("verdant-tide")
        self.assertEqual({name: figure and figure["byTurn"] for name, figure in figures.items()}, {
            "cascadeReadiness": None,
            "creatureTopcast": self.by_turn(0.0, 33.3, 0.0, 66.7, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0)})

    def test_hidden_legion_publishes_its_commander_and_changelings(self):
        figures = self.own_figures("hidden-legion")
        none, one_of_three, two_of_three = (
            {"median": median, "mean": mean} for median, mean in ((0.0, 0.0), (0.0, 0.3), (1.0, 0.7)))
        self.assertEqual(set(figures), {"cascadeReadiness", "engineReadiness", "urDragonCastable",
                                        "changelingsInPlay"})
        self.assertIsNone(figures["cascadeReadiness"])
        self.assertEqual(figures["urDragonCastable"]["byTurn"], self.by_turn(*[0.0] * 8, 100.0, 100.0))
        self.assertEqual(figures["engineReadiness"]["byTurn"], self.by_turn(*[0.0] * 8, 66.7, 66.7))
        self.assertEqual({turn: {name: figure[name] for name in none}
                          for turn, figure in figures["changelingsInPlay"]["byTurn"].items()},
                         self.by_turn(none, *[one_of_three] * 2, *[two_of_three] * 7))


if __name__ == "__main__":
    unittest.main()
