import json
import unittest

from tests.test_mana_engine_lib import copied_repo, deck_data, run_copy


# Added to a copied exporter: its own export of the deck, at 16 games of each
# simulation, less a key its validate_output asks for.
WITHOUT_THE_GOLDFISH = """

NUM_GAMES = GOLDFISH_GAMES = 16


def export_without_goldfish(metadata):
    result = export_stampede_acres(metadata)
    del result["goldfish"]
    return result


DECK_MAP["stampede-acres"] = ("Field of Blades", export_without_goldfish)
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
        self.assertIn("ValueError: export_without_goldfish produced invalid simulation output", done.stderr)
