import gc
import importlib
import itertools
import json
import math
import random
import re
import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch


exporter = importlib.import_module("scripts.export_simulation_results")

# Every decklist entry of a nonland card needs a primary_role
# (gate_tags_lib.entry_errors, run by the exporter's substitute_tables). The
# fixtures give their cards this one unless a case needs another: the goldfish
# reads utility as none of interaction, tutor or recursion.
FIXTURE_ROLE = {"primary_role": "utility"}
# The fleet's card data, for fixtures that use real cards' text.
FLEET_METADATA = json.loads((Path(__file__).resolve().parent.parent / "data" / "card-metadata.json").read_text())
# The commander deploy engine (DEC-405) as armory-protocol shipped it, the
# exporter's last COMMANDER_DEPLOY_ENGINE entry until that deck left the fleet
# on 2026-11-27. The deploy tests patch it in under their own deck id.
DEPLOY_ENGINE = {
    "transformCost": {"generic": 4, "U": 1, "R": 1},
    "reducedTransformCost": {"generic": 2, "U": 1, "R": 1},
    "reducerName": "Training Grounds",
    "transformedPower": 5,
    "equipmentPower": {
        "Excalibur, Sword of Eden": 10,
        "Colossus Hammer": 10,
        "Kaldra Compleat": 5,
        "Aettir and Priwen": 15,
        "Embercleave": 1,
        "The Reaver Cleaver": 1,
        "Sword of the Animist": 1,
        "Iron Man Armor": 2,
        "Mjölnir, Hammer of Thor": 0,
    },
    "doubleStrikeNames": {"Fireshrieker", "Embercleave"},
}


class ExportSimulationResultsHelperTests(unittest.TestCase):
    def test_resolve_decks_defaults_to_all(self):
        resolved = exporter.resolve_decks(None)
        self.assertEqual([deck_id for deck_id, _, _ in resolved],
                         [deck_id for deck_id, _, _ in exporter.DECKS])

    def test_resolve_decks_preserves_canonical_order(self):
        resolved = exporter.resolve_decks(["gathering-shadow", "titan-convergence"])
        self.assertEqual([deck_id for deck_id, _, _ in resolved],
                         ["titan-convergence", "gathering-shadow"])

    def test_output_path_for_default_location(self):
        path = exporter.output_path_for("gathering-shadow", None)
        expected = exporter.PROJECT_ROOT / "data" / "commanders" / "gathering-shadow" / "simulation.json"
        self.assertEqual(path, expected)

    def test_output_path_for_custom_directory(self):
        base = Path("/tmp/sim-exports")
        path = exporter.output_path_for("gathering-shadow", base)
        self.assertEqual(path, base / "gathering-shadow" / "simulation.json")

    def test_export_selected_decks_writes_output_on_success(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result = {"metadata": {"ok": True}}
            selected = [("gathering-shadow", "Gathering Shadow", lambda _: result)]

            with patch("builtins.print"), patch.object(exporter, "validate_output", return_value=True):
                failures = exporter.export_selected_decks({}, selected, output_dir)

            self.assertEqual(failures, 0)
            path = output_dir / "gathering-shadow" / "simulation.json"
            self.assertTrue(path.exists())
            self.assertEqual(json.loads(path.read_text()), result)

    def test_export_selected_decks_counts_validation_failures(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            selected = [("gathering-shadow", "Gathering Shadow", lambda _: {"metadata": {"ok": True}})]

            with patch("builtins.print"), patch.object(exporter, "validate_output", return_value=False):
                failures = exporter.export_selected_decks({}, selected, output_dir)

            self.assertEqual(failures, 1)
            self.assertFalse((output_dir / "gathering-shadow" / "simulation.json").exists())

    def test_export_selected_decks_counts_exceptions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)

            def boom(_):
                raise RuntimeError("broken export")

            selected = [("gathering-shadow", "Gathering Shadow", boom)]
            with patch("builtins.print"), patch.object(exporter.traceback, "print_exc"):
                failures = exporter.export_selected_decks({}, selected, output_dir)

            self.assertEqual(failures, 1)


class CopyEngineHelperTests(unittest.TestCase):
    """DEC-393 — commander copy-trigger engine helpers."""

    def test_targets_only_creatures_accepts_single_creature_target(self):
        self.assertTrue(exporter.targets_only_creatures(
            {"oracle_text": "Target creature gains haste until end of turn.\nDraw a card."}))
        self.assertTrue(exporter.targets_only_creatures(
            {"oracle_text": "Create a Role token attached to up to one target creature you control."}))

    def test_targets_only_creatures_rejects_other_target_types(self):
        for oracle in (
            "Copy target instant or sorcery spell. You may choose new targets for the copy.",
            "Grapeshot deals 1 damage to any target.",
            "Choose target opponent.",
            "The owner of target permanent shuffles it into their library.",
            "Create two 1/1 red Goblin creature tokens.",  # no target at all
            "Up to two target creatures each get +2/+0.",  # plural targeting
        ):
            self.assertFalse(exporter.targets_only_creatures({"oracle_text": oracle}), oracle)

    def test_creature_token_count_fixed_counts(self):
        self.assertEqual(exporter.creature_token_count(
            {"oracle_text": "Create two 1/1 red Goblin creature tokens."}), 2)
        self.assertEqual(exporter.creature_token_count(
            {"oracle_text": "When this artifact enters, create a 1/1 white Spirit creature token with flying."}), 1)
        # Granted-ability quote must not hide the create clause.
        self.assertEqual(exporter.creature_token_count(
            {"oracle_text": 'Create a 0/1 black Wizard creature token with "Whenever you cast a noncreature spell, this token deals 1 damage to each opponent."'}), 1)

    def test_creature_token_count_skips_variable_triggered_and_activated(self):
        for oracle in (
            "Create X 1/1 white Warrior creature tokens.",
            "Then create a 1/1 white Monk creature token with prowess for each rally counter on it.",
            "Whenever a Goblin you control dies, create a 1/1 red Goblin creature token.",
            "{3}{R}, Sacrifice a Goblin: Create two 1/1 red Goblin creature tokens.",
            "Create a Treasure token.",  # not a creature token
        ):
            self.assertEqual(exporter.creature_token_count({"oracle_text": oracle}), 0, oracle)

    def test_copy_engine_per_other_creature_counts_others(self):
        engine = exporter.COMMANDER_COPY_ENGINE["zada-hedron-grinder"]
        profile = {"targetsOnlyCreature": True}
        # 5 creatures incl. the commander -> 4 copies.
        self.assertEqual(exporter.copy_engine_copy_count(engine, profile, 5, 0), 4)
        # Commander alone -> no copies; non-qualifying spell -> no copies.
        self.assertEqual(exporter.copy_engine_copy_count(engine, profile, 1, 0), 0)
        self.assertEqual(exporter.copy_engine_copy_count(
            engine, {"targetsOnlyCreature": False}, 5, 0), 0)

    def test_copy_engine_tap_gate_throttles_per_turn(self):
        engine = {"mode": "tap_gate", "tapCost": 3}
        profile = {"targetsOnlyCreature": False}
        # 7 creatures: first two casts copy (3+3 tapped), third finds only 1 untapped.
        self.assertEqual(exporter.copy_engine_copy_count(engine, profile, 7, 0), 1)
        self.assertEqual(exporter.copy_engine_copy_count(engine, profile, 7, 1), 1)
        self.assertEqual(exporter.copy_engine_copy_count(engine, profile, 7, 2), 0)
        # Below the gate entirely.
        self.assertEqual(exporter.copy_engine_copy_count(engine, profile, 2, 0), 0)


class HatchEngineHelperTests(unittest.TestCase):
    """DEC-938 — pure helpers behind the hatch engine and team-haste rule."""

    ENGINE = exporter.COMMANDER_HATCH_ENGINE["broodfire-hatchery"]
    HASTE = exporter.COMMANDER_HASTE_SOURCES["broodfire-hatchery"]

    @staticmethod
    def _board(*names):
        return [{"name": name, "combat": 0, "combatReadyTurn": 99} for name in names]

    def test_egg_multiplier_doubles_per_token_doubler(self):
        self.assertEqual(exporter.hatch_egg_multiplier(self.ENGINE, self._board()), 1)
        self.assertEqual(exporter.hatch_egg_multiplier(
            self.ENGINE, self._board("Mondrak, Glory Dominus")), 2)
        self.assertEqual(exporter.hatch_egg_multiplier(
            self.ENGINE, self._board("Mondrak, Glory Dominus",
                                     "Elspeth, Storm Slayer")), 4)

    def test_entry_eggs_double_on_elesh_norn_then_on_token_doublers(self):
        hatcher = "Palani's Hatcher"
        self.assertEqual(exporter.hatch_entry_eggs(
            self.ENGINE, hatcher, self._board(hatcher)), 2)
        # Elesh Norn doubles the ETB trigger itself: two triggers, two Eggs each.
        self.assertEqual(exporter.hatch_entry_eggs(
            self.ENGINE, hatcher,
            self._board(hatcher, "Elesh Norn, Mother of Machines")), 4)
        # ...and the token doublers then multiply the tokens created.
        self.assertEqual(exporter.hatch_entry_eggs(
            self.ENGINE, hatcher,
            self._board(hatcher, "Elesh Norn, Mother of Machines",
                        "Mondrak, Glory Dominus")), 8)
        self.assertEqual(exporter.hatch_entry_eggs(
            self.ENGINE, "Nesting Dragon", self._board("Nesting Dragon")), 0)

    def test_team_haste_needs_a_source_or_a_complete_pair(self):
        self.assertFalse(exporter.team_haste_active(self.HASTE, self._board()))
        self.assertTrue(exporter.team_haste_active(
            self.HASTE, self._board("Rhythm of the Wild")))
        # Palani's Hatcher only hastes other Dinosaurs — Maskwood Nexus is the
        # other half of the pair.
        self.assertFalse(exporter.team_haste_active(
            self.HASTE, self._board("Palani's Hatcher")))
        self.assertFalse(exporter.team_haste_active(
            self.HASTE, self._board("Maskwood Nexus")))
        self.assertTrue(exporter.team_haste_active(
            self.HASTE, self._board("Palani's Hatcher", "Maskwood Nexus")))

    def test_static_haste_excludes_entry_gated_riot(self):
        # Rhythm's riot applies only as a creature enters, so it is not a
        # continuous grant a permanent already on the battlefield can read.
        self.assertFalse(exporter.static_haste_active(
            self.HASTE, self._board("Rhythm of the Wild")))
        # Surrak and Goreclaw hastes creatures only as they enter (DEC-935
        # round 5), so it is entry-gated like riot.
        self.assertFalse(exporter.static_haste_active(
            self.HASTE, self._board("Surrak and Goreclaw")))
        # The static-name path is tested on a local copy of the config: the
        # live broodfire config has no static anthem since DEC-935 round 6.
        haste = dict(self.HASTE, staticNames={"Rising of the Day"})
        self.assertTrue(exporter.static_haste_active(
            haste, self._board("Rising of the Day")))
        self.assertTrue(exporter.static_haste_active(
            self.HASTE, self._board("Palani's Hatcher", "Maskwood Nexus")))

    def test_set_entry_ready_turn_only_pulls_readiness_forward(self):
        permanents = [{"name": "Bear", "combat": 3, "combatReadyTurn": 5}]
        exporter.set_entry_ready_turn(permanents, "Bear", 4)
        self.assertEqual(permanents[0]["combatReadyTurn"], 4)
        exporter.set_entry_ready_turn(permanents, "Bear", 7)
        self.assertEqual(permanents[0]["combatReadyTurn"], 4)
        # Non-combat permanents are untouched.
        rock = [{"name": "Rock", "combat": 0, "combatReadyTurn": 99}]
        exporter.set_entry_ready_turn(rock, "Rock", 3)
        self.assertEqual(rock[0]["combatReadyTurn"], 99)

    def test_hatch_puts_one_creature_and_bottoms_the_rest(self):
        no_mana = {"landRamp": None, "manaAtoms": [], "manaOnce": [], "manaBoard": [],
                   "manaOnCast": [], "manaSourceDelay": None, "immediateDraw": 0,
                   "landFetch": None, "imprint": None, "manaOneColour": False,
                   "landGrant": None, "landCrack": None, "manaTurns": None}
        profiles = {
            "Rock": {"typeLine": "Artifact", "isPermanent": True, **no_mana,
                     "impact": 1, "combat": 0, "isThreat": False},
            "Wastes": {"typeLine": "Land", "isPermanent": True, **no_mana,
                       "impact": 0, "combat": 0, "isThreat": False},
            "Bear": {"typeLine": "Creature — Bear", "isPermanent": True, **no_mana,
                     "impact": 2, "combat": 2, "isThreat": True},
        }
        # Library bottom -> top; the two cards above the Bear are bottomed.
        library = ["Deep", "Bear", "Wastes", "Rock"]
        permanents, hand, lands = [], [], []
        hatched = exporter.hatch_from_library(
            3, exporter.GoldfishManaPool([]), library, hand, permanents, lands,
            profiles, [])
        self.assertEqual(hatched, "Bear")
        self.assertEqual([p["name"] for p in permanents], ["Bear"])
        self.assertEqual(permanents[0]["combatReadyTurn"], 4)
        self.assertEqual(library, ["Rock", "Wastes", "Deep"])

        # ready_turn pulls the hatch into the current combat (Raph & Mikey).
        library = ["Bear"]
        permanents = []
        exporter.hatch_from_library(
            3, exporter.GoldfishManaPool([]), library, hand, permanents, lands,
            profiles, [], ready_turn=3)
        self.assertEqual(permanents[0]["combatReadyTurn"], 3)

        # A creature-less library hatches nothing and is left intact.
        library = ["Rock", "Wastes"]
        permanents = []
        self.assertIsNone(exporter.hatch_from_library(
            3, exporter.GoldfishManaPool([]), library, hand, permanents, lands,
            profiles, []))
        self.assertEqual(permanents, [])
        self.assertEqual(sorted(library), ["Rock", "Wastes"])


class HatchEngineGoldfishTests(unittest.TestCase):
    """DEC-938 — the hatch engine inside a deterministic goldfish turn loop.

    Synthetic ``broodfire-hatchery`` deck: the engine permanents cost nothing so
    the whole opening hand lands on turn 1, every Bear and Filler costs {9} so
    the goldfish never casts one (Bears exist only to be hatched), and the
    opening hand/library are pinned by patching the mulligan — the only source
    of randomness in ``simulate_goldfish_game``. Each test asserts on the
    ``(turn, ready_turn)`` pairs recorded from every ``hatch_from_library`` call.
    """

    DECK_ID = "broodfire-hatchery"
    COMMANDER = "Atla Palani, Nest Tender"
    FREE_PERMANENTS = {
        "Ashnod's Altar": "Artifact",
        "Goblin Bombardment": "Enchantment",
        "High Market": "Land",
        "Skullclamp": "Artifact — Equipment",
        "Thornbite Staff": "Kindred Artifact — Shaman Equipment",
        "Mondrak, Glory Dominus": "Legendary Creature — Phyrexian Horror",
        "Elspeth, Storm Slayer": "Planeswalker — Elspeth",
        "Annie Joins Up": "Legendary Enchantment",
        "Roaming Throne": "Artifact Creature — Golem",
        "Seedborn Muse": "Creature — Spirit",
        "Palani's Hatcher": "Creature — Dinosaur",
        "Nesting Dragon": "Creature — Dragon",
        "Elesh Norn, Mother of Machines": "Legendary Creature — Phyrexian Praetor",
        "Raph & Mikey, Troublemakers": "Legendary Creature — Mutant Ninja Turtle",
        "Rhythm of the Wild": "Enchantment",
        "Rising of the Day": "Enchantment",
        "Samut, Hazoret's Champion": "Legendary Creature — Human Warrior Cleric",
        "Maskwood Nexus": "Artifact",
        # DEC-940 — extra combat phase, for the per-combat hatch trigger test.
        "Aurelia, the Warleader": "Legendary Creature — Angel",
    }
    BEARS = [f"Bear {i}" for i in range(40)]
    FILLERS = [f"Filler {i}" for i in range(30)]

    def _metadata(self, commander_cmc: int, pre_commander=()) -> dict:
        metadata = {
            "Forest": {
                "name": "Forest", "type_line": "Basic Land — Forest",
                "oracle_text": "({T}: Add {G}.)", "mana_cost": "", "cmc": 0,
                "colors": [], "color_identity": ["G"], "produced_mana": ["G"],
            },
            "Mana Crystal": {
                "name": "Mana Crystal", "type_line": "Artifact",
                "oracle_text": "{T}: Add {C}.", "mana_cost": "{0}", "cmc": 0,
                "colors": [], "color_identity": [], "produced_mana": ["C"],
            },
            self.COMMANDER: {
                "name": self.COMMANDER,
                "type_line": "Legendary Creature — Human Shaman",
                "oracle_text": "", "mana_cost": "{%d}" % commander_cmc,
                "cmc": commander_cmc, "colors": [], "color_identity": ["G"],
            },
        }
        for name, type_line in self.FREE_PERMANENTS.items():
            metadata[name] = {
                "name": name, "type_line": type_line, "oracle_text": "",
                "mana_cost": "" if "Land" in type_line else "{0}", "cmc": 0, "colors": [],
                "color_identity": [],
            }
        # High Market must not be a castable spell — it is the land outlet.
        metadata["High Market"]["oracle_text"] = "{T}: Add {C}."
        metadata["High Market"]["produced_mana"] = ["C"]
        # `proactive_cast_priority` casts mana sources before the commander, so
        # naming a card here is the harness knob for "this permanent is already
        # on the battlefield when the commander enters".
        for name in pre_commander:
            metadata[name]["oracle_text"] = "{T}: Add {C}."
            metadata[name]["produced_mana"] = ["C"]
        for name in self.BEARS:
            metadata[name] = {
                "name": name, "type_line": "Creature — Bear", "oracle_text": "",
                "mana_cost": "{9}", "cmc": 9, "colors": [], "color_identity": [],
            }
        for name in self.FILLERS:
            metadata[name] = {
                "name": name, "type_line": "Sorcery", "oracle_text": "",
                "mana_cost": "{9}", "cmc": 9, "colors": [], "color_identity": [],
            }
        return metadata

    def _run(self, engine_cards, commander_cmc=1, crystals=3, forests=6,
             pre_commander=(), extra_lands=()):
        """Run one pinned game; return (hatch calls, by_turn)."""
        metadata = self._metadata(commander_cmc, pre_commander)
        lands = ["Forest"] * forests + list(extra_lands)
        decklist = (lands + ["Mana Crystal"] * crystals
                    + list(self.FREE_PERMANENTS) + self.BEARS + self.FILLERS)
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist]}
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, self.COMMANDER, ["G"], self.DECK_ID)
        hand = lands + ["Mana Crystal"] * crystals + list(engine_cards)
        # library.pop() draws from the end, so Bears sit on top of the Fillers.
        library = list(self.FILLERS) + list(self.BEARS)

        calls = []
        original = exporter.hatch_from_library

        def recording_hatch(turn, *args, ready_turn=None, **kwargs):
            calls.append((turn, ready_turn))
            return original(turn, *args, ready_turn=ready_turn, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "hatch_from_library", recording_hatch):
            by_turn, _ = exporter.simulate_goldfish_game(
                decklist, context, 6)
        return calls, by_turn

    @staticmethod
    def _per_turn(calls):
        counts = Counter(turn for turn, _ in calls)
        return {turn: counts[turn] for turn in sorted(counts)}

    def test_no_hatch_without_the_commander(self):
        # Commander at {30} is never affordable inside the 10-turn window.
        calls, _ = self._run(["Ashnod's Altar"], commander_cmc=30)
        self.assertEqual(calls, [])

    def test_no_hatch_without_an_outlet(self):
        calls, _ = self._run([])
        self.assertEqual(calls, [])
        # Skullclamp alone does not open the engine (board scope, DEC-938).
        calls, _ = self._run(["Skullclamp"])
        self.assertEqual(calls, [])

    def test_no_own_turn_hatch_on_the_commanders_cast_turn(self):
        calls, _ = self._run(["Ashnod's Altar"])
        self.assertEqual(min(turn for turn, _ in calls), 2)
        self.assertEqual(self._per_turn(calls)[2], 1)

    def test_static_haste_source_covers_the_commander_retroactively(self):
        # Rising of the Day is continuous ("Creatures you control have haste"),
        # so it readies her even though the goldfish casts her first. The live
        # broodfire config has no static anthem since DEC-935 round 6, so the
        # static path is tested on a local copy of the config.
        haste = dict(exporter.COMMANDER_HASTE_SOURCES[self.DECK_ID],
                     staticNames={"Rising of the Day"})
        with patch.dict(exporter.COMMANDER_HASTE_SOURCES, {self.DECK_ID: haste}):
            calls, _ = self._run(["Ashnod's Altar", "Rising of the Day"])
        self.assertEqual(self._per_turn(calls)[1], 1)
        # With haste the hatched creature is combat-ready the turn it entered.
        self.assertEqual(calls[0], (1, 1))

    def test_riot_does_not_ready_the_commander_when_it_enters_after_her(self):
        # Rhythm of the Wild is a replacement effect on entry, so a commander
        # already on the battlefield never gets haste from it.
        calls, _ = self._run(["Ashnod's Altar", "Rhythm of the Wild"])
        self.assertEqual(min(turn for turn, _ in calls), 2)
        # It still hastes creatures that enter later, hatched ones included.
        self.assertEqual(calls[0], (2, 2))

    def test_riot_readies_the_commander_when_it_enters_before_her(self):
        calls, _ = self._run(["Ashnod's Altar", "Rhythm of the Wild"],
                             pre_commander=["Rhythm of the Wild"])
        self.assertEqual(self._per_turn(calls)[1], 1)
        self.assertEqual(calls[0], (1, 1))

    def test_one_egg_per_turn_without_thornbite_and_four_with_it(self):
        base, _ = self._run(["Ashnod's Altar"])
        self.assertEqual(self._per_turn(base)[3], 1)
        # Commander at {4} lands on turn 2, after the Staff — the free attach
        # trigger ("whenever a Shaman enters") is the sim's only equip path.
        staffed, _ = self._run(["Ashnod's Altar", "Thornbite Staff"],
                               commander_cmc=4, crystals=2)
        self.assertEqual(self._per_turn(staffed)[3], 4)
        # Thornbite without Ashnod's Altar has nothing to pay the next
        # activation ({C}{C} off the Egg it just ate), so even with a free
        # unlimited outlet the commander untaps once: one Egg per turn.
        no_altar, _ = self._run(["Goblin Bombardment", "Thornbite Staff"],
                                commander_cmc=4, crystals=2)
        self.assertEqual(self._per_turn(no_altar)[3], 1)

    def test_high_market_is_a_once_per_untap_outlet(self):
        # Only land in the deck, so it is the turn-1 land drop.
        calls, _ = self._run(["High Market", "Mondrak, Glory Dominus"], forests=0)
        # Two Eggs from the doubled activation, but High Market eats one.
        self.assertEqual(self._per_turn(calls)[2], 1)

    def test_token_doublers_multiply_the_eggs(self):
        one, _ = self._run(["Ashnod's Altar"])
        two, _ = self._run(["Ashnod's Altar", "Mondrak, Glory Dominus"])
        four, _ = self._run(["Ashnod's Altar", "Mondrak, Glory Dominus",
                             "Elspeth, Storm Slayer"])
        self.assertEqual(self._per_turn(one)[3], 1)
        self.assertEqual(self._per_turn(two)[3], 2)
        self.assertEqual(self._per_turn(four)[3], 4)

    def test_trigger_doublers_add_one_hatch_per_egg_each(self):
        annie, _ = self._run(["Ashnod's Altar", "Annie Joins Up"])
        both, _ = self._run(["Ashnod's Altar", "Annie Joins Up", "Roaming Throne"])
        self.assertEqual(self._per_turn(annie)[3], 2)
        self.assertEqual(self._per_turn(both)[3], 3)

    def test_hatch_cap_holds_at_eight_per_turn(self):
        calls, _ = self._run(
            ["Ashnod's Altar", "Thornbite Staff", "Mondrak, Glory Dominus",
             "Elspeth, Storm Slayer", "Annie Joins Up", "Roaming Throne",
             "Seedborn Muse"],
            commander_cmc=4, crystals=2)
        per_turn = self._per_turn(calls)
        self.assertTrue(per_turn, "no hatches observed")
        self.assertEqual(max(per_turn.values()), 8)

    def test_seedborn_hatches_are_ready_next_turn_even_under_haste(self):
        calls, _ = self._run(["Ashnod's Altar", "Seedborn Muse",
                              "Rhythm of the Wild"])
        turn_three = [ready for turn, ready in calls if turn == 3]
        # One own-turn Egg (hasted: ready this turn) + three Seedborn Eggs on
        # the opponents' untap steps (ready next turn regardless of haste).
        self.assertEqual(turn_three, [3, None, None, None])

    def test_palanis_hatcher_entry_eggs_and_nesting_dragon_landfall(self):
        hatcher, _ = self._run(["Ashnod's Altar", "Palani's Hatcher"],
                               commander_cmc=4, crystals=2)
        # Turn 2 the commander lands; the Hatcher's two entry Eggs from turn 1
        # are still on the board and her dies-trigger converts them at once.
        self.assertEqual(self._per_turn(hatcher)[2], 2)
        dragon, _ = self._run(["Ashnod's Altar", "Nesting Dragon"])
        # Nesting Dragon lands turn 1; its landfall Egg starts turn 2 and adds
        # one Egg per land drop on top of the commander's activation.
        self.assertEqual(self._per_turn(dragon)[3], 2)

    def test_skullclamp_cannot_eat_nesting_dragons_0_2_eggs(self):
        # High Market is the whole land base so every land drop is an outlet
        # land; Mondrak doubles both Egg streams so supply outruns capacity.
        calls, _ = self._run(
            ["Nesting Dragon", "Skullclamp", "Mondrak, Glory Dominus"],
            forests=0, extra_lands=["High Market"] * 4)
        # Turn 2: two 0/1 Eggs from the doubled activation and two 0/2 Dragon
        # Eggs from landfall. Skullclamp's +1/-1 kills only the 0/1s (two
        # equips at {1}), then High Market eats one 0/2 — three hatches, not
        # the four the Clamp would reach if it could equip a 0/2.
        self.assertEqual(self._per_turn(calls)[2], 3)

    def test_raph_and_mikey_hatch_at_combat_ready_to_attack(self):
        calls, _ = self._run(["Raph & Mikey, Troublemakers"])
        # No commander gate and no outlet needed — the attack trigger stands
        # alone, and printed haste makes them ready the turn they enter.
        self.assertEqual(calls[0], (1, 1))
        self.assertEqual(self._per_turn(calls)[1], 1)
        annie, _ = self._run(["Raph & Mikey, Troublemakers", "Annie Joins Up"])
        self.assertEqual(self._per_turn(annie)[1], 2)

    def test_raph_and_mikey_hatch_again_in_each_extra_combat(self):
        """DEC-940 — the per-combat hatch trigger fires at every combat phase."""
        base, _ = self._run(["Raph & Mikey, Troublemakers"])
        self.assertEqual(self._per_turn(base)[2], 1)
        # Aurelia adds a second combat phase, so the attack trigger fires twice.
        extra, _ = self._run(["Raph & Mikey, Troublemakers",
                              "Aurelia, the Warleader"])
        self.assertEqual(self._per_turn(extra)[2], 2)


class GoldfishManaSpendTests(unittest.TestCase):
    """DEC-937 — mana is spent once per turn, not rebuilt per cast.

    Synthetic deck: 40 Forest + 59 identical {1}{G} two-drops (one of which is
    the commander). No ramp, so end-of-turn ``availableMana`` equals the size of
    the pool the casts were paid from, which makes the ceiling exact:
    ``2 * casts <= availableMana``. Before the fix the turn pool was rebuilt
    from every active source on each pass of the cast loop, so two lands on
    turn 2 paid for as many two-drops as the hand held.
    """

    GAMES = 120
    SEED = 11

    @staticmethod
    def _synthetic_deck():
        forest = {
            "name": "Forest", "type_line": "Basic Land — Forest",
            "oracle_text": "({T}: Add {G}.)", "mana_cost": "", "cmc": 0,
            "colors": [], "color_identity": ["G"], "produced_mana": ["G"],
        }
        decklist = ["Forest"] * 40 + [f"Bear {i}" for i in range(1, 60)]
        metadata = {"Forest": forest}
        for i in range(1, 60):
            metadata[f"Bear {i}"] = {
                "name": f"Bear {i}", "type_line": "Creature — Bear",
                "oracle_text": "", "mana_cost": "{1}{G}", "cmc": 2,
                "colors": ["G"], "color_identity": ["G"],
            }
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist]}
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, "Bear 1", ["G"], "synthetic-two-drops")
        return decklist, metadata, context

    def _casts_by_mana(self):
        """Run GAMES goldfish games; return {availableMana: [casts that turn]}."""
        decklist, metadata, context = self._synthetic_deck()
        casts_this_turn = Counter()
        original = exporter.resolve_cast_effects

        def counting_resolve(name, profile, turn, pool, *args, **kwargs):
            casts_this_turn[turn] += 1
            return original(name, profile, turn, pool, *args, **kwargs)

        by_mana = defaultdict(list)
        with patch.object(exporter, "resolve_cast_effects", counting_resolve):
            random.seed(self.SEED)
            for _ in range(self.GAMES):
                casts_this_turn.clear()
                by_turn, _ = exporter.simulate_goldfish_game(
                    decklist, context, 6)
                for turn in range(1, exporter.NUM_TURNS + 1):
                    by_mana[by_turn[turn]["availableMana"]].append(casts_this_turn[turn])
        return by_mana

    def test_casts_never_exceed_the_turn_pool(self):
        by_mana = self._casts_by_mana()
        self.assertTrue(by_mana, "no goldfish turns observed")
        for mana, casts in sorted(by_mana.items()):
            self.assertLessEqual(
                2 * max(casts), mana,
                f"{max(casts)} two-drops cast on a turn with {mana} mana available")

    def test_two_lands_cast_one_two_drop_and_four_lands_cast_two(self):
        by_mana = self._casts_by_mana()
        self.assertIn(2, by_mana, "no two-mana turn observed")
        self.assertIn(4, by_mana, "no four-mana turn observed")
        self.assertEqual(max(by_mana[2]), 1)
        self.assertEqual(max(by_mana[4]), 2)


class CombatPhaseDamageTests(unittest.TestCase):
    """DEC-940 — the power multipliers inside one combat phase."""

    MODS = exporter.COMBAT_MODIFIERS["broodfire-hatchery"]
    ZOPANDREL = "Zopandrel, Hunger Dominus"
    XENAGOS = "Xenagos, God of Revels"
    RAPHAEL = "Raphael, the Nightwatcher"

    @staticmethod
    def _att(name, combat, entry_phase=None):
        record = {"name": name, "combat": combat, "combatReadyTurn": 1}
        if entry_phase is not None:
            record["combatEntryPhase"] = entry_phase
        return record

    def test_unconfigured_deck_gets_the_plain_sum(self):
        attackers = [self._att("A", 3), self._att("B", 5)]
        self.assertEqual(
            exporter.combat_phase_damage(attackers, None, set(), 0), 8)
        # Configured deck, none of the modifier permanents on the battlefield.
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, {"Forest"}, 0), 8)
        self.assertEqual(
            exporter.combat_phase_damage([], self.MODS, {self.RAPHAEL}, 0), 0)

    def test_zopandrel_compounds_once_per_beginning_of_combat(self):
        attackers = [self._att("A", 3), self._att("B", 5)]
        board = {self.ZOPANDREL}
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 0), 16)
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 1), 32)
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 2), 64)

    def test_zopandrel_only_doubles_triggers_a_creature_was_present_for(self):
        # Hatched during the second combat phase: no doubling that phase, one
        # doubling at the next beginning of combat.
        attackers = [self._att("A", 3), self._att("Hatched", 4, entry_phase=1)]
        board = {self.ZOPANDREL}
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 1),
            3 * 4 + 4)
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 2),
            3 * 8 + 4 * 2)

    def test_xenagos_doubles_only_the_single_largest_attacker(self):
        attackers = [self._att("A", 3), self._att("B", 5), self._att("C", 2)]
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, {self.XENAGOS}, 0),
            3 + 10 + 2)

    def test_xenagos_cannot_target_itself(self):
        # "another target creature you control" — the God is the biggest body
        # on the board but pumps the next-largest attacker instead.
        attackers = [self._att(self.XENAGOS, 9), self._att("A", 3),
                     self._att("B", 2)]
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, {self.XENAGOS}, 0),
            9 + 6 + 2)

    def test_xenagos_cannot_target_a_creature_hatched_in_response(self):
        # The hatch resolves after the beginning-of-combat trigger is already on
        # the stack, so the fresh body is not a legal target this phase.
        attackers = [self._att("A", 3), self._att("Hatched", 9, entry_phase=1)]
        board = {self.XENAGOS}
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 1),
            3 * 2 + 9)
        # From the next combat phase it is a legal target again.
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 2),
            3 + 9 * 2)

    def test_raphael_doubles_the_whole_phase(self):
        attackers = [self._att("A", 3), self._att("B", 5)]
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, {self.RAPHAEL}, 0),
            16)

    def test_multipliers_stack_in_zopandrel_xenagos_raphael_order(self):
        attackers = [self._att("A", 2), self._att("B", 3)]
        board = {self.ZOPANDREL, self.XENAGOS, self.RAPHAEL}
        # Zopandrel -> [4, 6]; Xenagos doubles the 6 -> [4, 12]; Raphael x2.
        self.assertEqual(
            exporter.combat_phase_damage(attackers, self.MODS, board, 0), 32)


class PrintedPowerProfileTests(unittest.TestCase):
    """DEC-940 — printed power reaches the profile without touching the proxy."""

    def _profile(self, **meta):
        base = {"type_line": "Creature — Bear", "oracle_text": "",
                "mana_cost": "{3}", "cmc": 3, "colors": ["G"]}
        base.update(meta)
        return exporter.build_goldfish_profile(
            name="Bear", meta=base, category_names=set(), primary_role=None,
            commander_colors=["G"], commander_name="Other")

    def test_printed_power_is_parsed_and_defaults_to_zero(self):
        self.assertEqual(self._profile(power="7")["printedPower"], 7)
        self.assertEqual(self._profile(power="0")["printedPower"], 0)
        # No printed power (non-creature) and unfixed power both read 0.
        self.assertEqual(self._profile()["printedPower"], 0)
        self.assertEqual(self._profile(power=None)["printedPower"], 0)
        self.assertEqual(self._profile(power="*")["printedPower"], 0)
        self.assertEqual(self._profile(power="1+*")["printedPower"], 0)

    def test_printed_power_does_not_change_the_combat_proxy(self):
        # The proxy stays min(8, MV) + keyword bonus whatever the printed power.
        for power in (None, "0", "7", "15"):
            with self.subTest(power=power):
                self.assertEqual(self._profile(power=power)["combat"], 3)


# Card data for CastTimeDrawTests, DrawEngineGoldfishTests, XSpellGoldfishTests,
# ArmyReadinessGoldfishTests and TokenMakerGoldfishTests: type line, mana
# cost, mana value and oracle text as data/card-metadata.json held them on
# 2026-11-18, pasted so these
# tests stay put when that file is refreshed or a deck drops a card. "−" in
# loyalty costs is U+2212, as Scryfall prints it. "Zero Trinket" and "Probe
# Commander" are made-up cards for the engine fixture.
CARDS = {
    "Island": {
        "type_line": "Basic Land — Island",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "({T}: Add {U}.)",
        "colors": [],
    },
    "Swamp": {
        "type_line": "Basic Land — Swamp",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "({T}: Add {B}.)",
        "colors": [],
    },
    "Forest": {
        "type_line": "Basic Land — Forest",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "({T}: Add {G}.)",
        "colors": [],
    },
    "Mountain": {
        "type_line": "Basic Land — Mountain",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "({T}: Add {R}.)",
        "colors": [],
    },
    "Command Tower": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "{T}: Add one mana of any color in your commander's color "
            "identity."),
        "colors": [],
    },
    "The Ur-Dragon": {
        "type_line": "Legendary Creature — Dragon Avatar",
        "mana_cost": "{4}{W}{U}{B}{R}{G}",
        "cmc": 9.0,
        "oracle_text": (
            "Eminence — As long as The Ur-Dragon is in the command zone or on "
            "the battlefield, other Dragon spells you cast cost {1} less to "
            "cast.\n"
            "Flying\n"
            "Whenever one or more Dragons you control attack, draw that many "
            "cards, then you may put a permanent card from your hand onto the "
            "battlefield."),
        "colors": ["B", "G", "R", "U", "W"],
        "power": "10",
    },
    "The Theorist, Jace Beleren": {
        "type_line": "Legendary Planeswalker — Jace",
        "mana_cost": "{2}{U}{U}",
        "cmc": 4.0,
        "oracle_text": (
            "At the beginning of each opponent's draw step, you draw a card.\n"
            "+1: Create a 1/1 blue Illusion creature token.\n"
            "−2: For each opponent, return up to one target artifact or "
            "creature that player controls to its owner's hand.\n"
            "−6: Draw three cards. Then put X +1/+1 counters on each creature "
            "you control, where X is the number of cards in your hand."),
        "colors": ["U"],
    },
    "The One Ring": {
        "type_line": "Legendary Artifact",
        "mana_cost": "{4}",
        "cmc": 4.0,
        "oracle_text": (
            "Indestructible\n"
            "When The One Ring enters, if you cast it, you gain protection "
            "from everything until your next turn.\n"
            "At the beginning of your upkeep, you lose 1 life for each burden "
            "counter on The One Ring.\n"
            "{T}: Put a burden counter on The One Ring, then draw a card for "
            "each burden counter on The One Ring."),
        "colors": [],
    },
    "Azami, Lady of Scrolls": {
        "type_line": "Legendary Creature — Human Wizard",
        "mana_cost": "{2}{U}{U}{U}",
        "cmc": 5.0,
        "oracle_text": "Tap an untapped Wizard you control: Draw a card.",
        "colors": ["U"],
        "power": "0",
    },
    "Call of the Ring": {
        "type_line": "Enchantment",
        "mana_cost": "{1}{B}",
        "cmc": 2.0,
        "oracle_text": (
            "At the beginning of your upkeep, the Ring tempts you.\n"
            "Whenever you choose a creature as your Ring-bearer, you may pay "
            "2 life. If you do, draw a card."),
        "colors": ["B"],
    },
    "Long River's Pull": {
        "type_line": "Instant",
        "mana_cost": "{U}{U}",
        "cmc": 2.0,
        "oracle_text": (
            "Gift a card (You may promise an opponent a gift as you cast this "
            "spell. If you do, they draw a card before its other effects.)\n"
            "Counter target creature spell. If the gift was promised, instead "
            "counter target spell."),
        "colors": ["U"],
    },
    "Mind Stone": {
        "type_line": "Artifact",
        "mana_cost": "{2}",
        "cmc": 2.0,
        "oracle_text": (
            "{T}: Add {C}.\n"
            "{1}, {T}, Sacrifice this artifact: Draw a card."),
        "colors": [],
    },
    "Hedron Archive": {
        "type_line": "Artifact",
        "mana_cost": "{4}",
        "cmc": 4.0,
        "oracle_text": (
            "{T}: Add {C}{C}.\n"
            "{2}, {T}, Sacrifice this artifact: Draw two cards."),
        "colors": [],
    },
    "Commander's Sphere": {
        "type_line": "Artifact",
        "mana_cost": "{3}",
        "cmc": 3.0,
        "oracle_text": (
            "{T}: Add one mana of any color in your commander's color "
            "identity.\n"
            "Sacrifice this artifact: Draw a card."),
        "colors": [],
    },
    "Ozolith, the Shattered Spire": {
        "type_line": "Legendary Artifact",
        "mana_cost": "{1}{G}",
        "cmc": 2.0,
        "oracle_text": (
            "If one or more +1/+1 counters would be put on an artifact or "
            "creature you control, that many plus one +1/+1 counters are put "
            "on it instead.\n"
            "{1}{G}, {T}: Put a +1/+1 counter on target artifact or creature "
            "you control. Activate only as a sorcery.\n"
            "Cycling {2} ({2}, Discard this card: Draw a card.)"),
        "colors": ["G"],
    },
    "Sauron, the Dark Lord": {
        "type_line": "Legendary Creature — Avatar Horror",
        "mana_cost": "{3}{U}{B}{R}",
        "cmc": 6.0,
        "oracle_text": (
            "Ward—Sacrifice a legendary artifact or legendary creature.\n"
            "Whenever an opponent casts a spell, amass Orcs 1.\n"
            "Whenever an Army you control deals combat damage to a player, "
            "the Ring tempts you.\n"
            "Whenever the Ring tempts you, you may discard your hand. If you "
            "do, draw four cards."),
        "colors": ["B", "R", "U"],
        "power": "7",
    },
    "Belladonna Took": {
        "type_line": "Legendary Creature — Halfling Citizen",
        "mana_cost": "{1}{W}",
        "cmc": 2.0,
        "oracle_text": (
            "Whenever a token you control enters, you gain 1 life if this is "
            "the first time this ability has resolved this turn. If it's the "
            "second time, draw a card. If it's the third time, put a +1/+1 "
            "counter on each creature you control."),
        "colors": ["W"],
        "power": "2",
    },
    "Braids, Arisen Nightmare": {
        "type_line": "Legendary Creature — Nightmare",
        "mana_cost": "{1}{B}{B}",
        "cmc": 3.0,
        "oracle_text": (
            "At the beginning of your end step, you may sacrifice an "
            "artifact, creature, enchantment, land, or planeswalker. If you "
            "do, each opponent may sacrifice a permanent of their choice that "
            "shares a card type with it. For each opponent who doesn't, that "
            "player loses 2 life and you draw a card."),
        "colors": ["B"],
        "power": "3",
    },
    "The Queen of Dale": {
        "type_line": "Legendary Creature — Human Noble",
        "mana_cost": "{1}{W}",
        "cmc": 2.0,
        "oracle_text": (
            "Whenever an opponent casts their first noncreature spell each "
            "turn, you recruit. (Draw a card, then discard a card. If you "
            "discarded a nonland card, create a 1/1 white Human Soldier "
            "creature token.)"),
        "colors": ["W"],
        "power": "2",
    },
    "Summon: Bahamut": {
        "type_line": "Enchantment Creature — Saga Dragon",
        "mana_cost": "{9}",
        "cmc": 9.0,
        "oracle_text": (
            "(As this Saga enters and after your draw step, add a lore "
            "counter. Sacrifice after IV.)\n"
            "I, II — Destroy up to one target nonland permanent.\n"
            "III — Draw two cards.\n"
            "IV — Mega Flare — This creature deals damage equal to the total "
            "mana value of other permanents you control to each opponent.\n"
            "Flying"),
        "colors": [],
        "power": "9",
    },
    "Black Market Connections": {
        "type_line": "Enchantment",
        "mana_cost": "{2}{B}",
        "cmc": 3.0,
        "oracle_text": (
            "At the beginning of your first main phase, choose one or more —\n"
            "• Sell Contraband — Create a Treasure token. You lose 1 life.\n"
            "• Buy Information — Draw a card. You lose 2 life.\n"
            "• Hire a Mercenary — Create a 3/2 colorless Shapeshifter "
            "creature token with changeling. You lose 3 life. (It is every "
            "creature type.)"),
        "colors": ["B"],
    },
    "Teval's Judgment": {
        "type_line": "Enchantment",
        "mana_cost": "{2}{B}",
        "cmc": 3.0,
        "oracle_text": (
            "Whenever one or more cards leave your graveyard, choose one that "
            "hasn't been chosen this turn —\n"
            "• Draw a card.\n"
            "• Create a Treasure token.\n"
            "• Create a 2/2 black Zombie Druid creature token."),
        "colors": ["B"],
    },
    "Archon of Cruelty": {
        "type_line": "Creature — Archon",
        "mana_cost": "{6}{B}{B}",
        "cmc": 8.0,
        "oracle_text": (
            "Flying\n"
            "Whenever this creature enters or attacks, target opponent "
            "sacrifices a creature or planeswalker of their choice, discards "
            "a card, and loses 3 life. You draw a card and gain 3 life."),
        "colors": ["B"],
        "power": "6",
    },
    "Sephiroth, Fabled SOLDIER": {
        "type_line": "Legendary Creature — Human Avatar Soldier // Legendary Creature — Angel Nightmare Avatar",
        "mana_cost": "{2}{B}",
        "cmc": 3.0,
        "oracle_text": (
            "Whenever Sephiroth enters or attacks, you may sacrifice another "
            "creature. If you do, draw a card.\n"
            "Whenever another creature dies, target opponent loses 1 life and "
            "you gain 1 life. If this is the fourth time this ability has "
            "resolved this turn, transform Sephiroth."),
        "colors": ["B"],
        "power": "3",
    },
    "The Sackville-Bagginses": {
        "type_line": "Legendary Creature — Halfling Citizen",
        "mana_cost": "{1}{B}",
        "cmc": 2.0,
        "oracle_text": (
            "When The Sackville-Bagginses enter, you may sacrifice another "
            "creature or artifact. If you do, draw a card and create a "
            "Treasure token.\n"
            "Whenever you sacrifice a token, target opponent loses 1 life."),
        "colors": ["B"],
        "power": "2",
    },
    "Kozilek, the Broken Reality": {
        "type_line": "Legendary Creature — Eldrazi",
        "mana_cost": "{9}",
        "cmc": 9.0,
        "oracle_text": (
            "When you cast this spell, up to two target players each manifest "
            "two cards from their hands. For each card manifested this way, "
            "you draw a card. (To manifest a card, put it onto the "
            "battlefield face down as a 2/2 creature. Turn it face up any "
            "time for its mana cost if it's a creature card.)\n"
            "Other colorless creatures you control get +3/+2."),
        "colors": [],
        "power": "9",
    },
    "Thought Monitor": {
        "type_line": "Artifact Creature — Construct",
        "mana_cost": "{6}{U}",
        "cmc": 7.0,
        "oracle_text": (
            "Affinity for artifacts (This spell costs {1} less to cast for "
            "each artifact you control.)\n"
            "Flying\n"
            "When this creature enters, draw two cards."),
        "colors": ["U"],
        "power": "2",
    },
    "Tataru Taru": {
        "type_line": "Legendary Creature — Dwarf Advisor",
        "mana_cost": "{1}{W}",
        "cmc": 2.0,
        "oracle_text": (
            "When Tataru Taru enters, you draw a card and target opponent may "
            "draw a card.\n"
            "Scions' Secretary — Whenever an opponent draws a card, if it "
            "isn't that player's turn, create a tapped Treasure token. This "
            "ability triggers only once each turn."),
        "colors": ["W"],
        "power": "0",
    },
    "Cryptic Command": {
        "type_line": "Instant",
        "mana_cost": "{1}{U}{U}{U}",
        "cmc": 4.0,
        "oracle_text": (
            "Choose two —\n"
            "• Counter target spell.\n"
            "• Return target permanent to its owner's hand.\n"
            "• Tap all creatures your opponents control.\n"
            "• Draw a card."),
        "colors": ["U"],
    },
    "Kozilek, Butcher of Truth": {
        "type_line": "Legendary Creature — Eldrazi",
        "mana_cost": "{10}",
        "cmc": 10.0,
        "oracle_text": (
            "When you cast this spell, draw four cards.\n"
            "Annihilator 4 (Whenever this creature attacks, defending player "
            "sacrifices four permanents of their choice.)\n"
            "When Kozilek is put into a graveyard from anywhere, its owner "
            "shuffles their graveyard into their library."),
        "colors": [],
        "power": "12",
    },
    "Vaultborn Tyrant": {
        "type_line": "Creature — Dinosaur",
        "mana_cost": "{5}{G}{G}",
        "cmc": 7.0,
        "oracle_text": (
            "Trample\n"
            "Whenever this creature or another creature you control with power "
            "4 or greater enters, you gain 3 life and draw a card.\n"
            "When this creature dies, if it's not a token, create a token "
            "that's a copy of it, except it's an artifact in addition to its "
            "other types."),
        "colors": ["G"],
        "power": "6",
    },
    "Sign in Blood": {
        "type_line": "Sorcery",
        "mana_cost": "{B}{B}",
        "cmc": 2.0,
        "oracle_text": "Target player draws two cards and loses 2 life.",
        "colors": ["B"],
    },
    # X spells (XSpellGoldfishTests).
    "Primordial Hydra": {
        "type_line": "Creature — Hydra",
        "mana_cost": "{X}{G}{G}",
        "cmc": 2.0,
        "oracle_text": (
            "This creature enters with X +1/+1 counters on it.\n"
            "At the beginning of your upkeep, double the number of +1/+1 "
            "counters on this creature.\n"
            "This creature has trample as long as it has ten or more +1/+1 "
            "counters on it."),
        "colors": ["G"],
        "power": "0",
    },
    "Stonecoil Serpent": {
        "type_line": "Artifact Creature — Snake",
        "mana_cost": "{X}",
        "cmc": 0.0,
        "oracle_text": (
            "Reach, trample, protection from multicolored\n"
            "This creature enters with X +1/+1 counters on it."),
        "colors": [],
        "power": "0",
    },
    # data/card-metadata.json, 2026-11-21. A line piece with {X} in two decks,
    # kept in the hand there (decision C), so the cast loop never casts it.
    "Walking Ballista": {
        "type_line": "Artifact Creature — Construct",
        "mana_cost": "{X}{X}",
        "cmc": 0.0,
        "oracle_text": (
            "This creature enters with X +1/+1 counters on it.\n"
            "{4}: Put a +1/+1 counter on this creature.\n"
            "Remove a +1/+1 counter from this creature: It deals 1 damage to any target."),
        "colors": [],
        "power": "0",
    },
    "Hydroid Krasis": {
        "type_line": "Creature — Jellyfish Hydra Beast",
        "mana_cost": "{X}{G}{U}",
        "cmc": 2.0,
        "oracle_text": (
            "When you cast this spell, you gain half X life and draw half X "
            "cards. Round down each time.\n"
            "Flying, trample\n"
            "This creature enters with X +1/+1 counters on it."),
        "colors": ["G", "U"],
        "power": "0",
    },
    "Wan Shi Tong, Librarian": {
        "type_line": "Legendary Creature — Bird Spirit",
        "mana_cost": "{X}{U}{U}",
        "cmc": 2.0,
        "oracle_text": (
            "Flash\n"
            "Flying, vigilance\n"
            "When Wan Shi Tong enters, put X +1/+1 counters on him. Then draw "
            "half X cards, rounded down.\n"
            "Whenever an opponent searches their library, put a +1/+1 counter "
            "on Wan Shi Tong and draw a card."),
        "colors": ["U"],
        "power": "1",
    },
    "Kinetic Ooze": {
        "type_line": "Creature — Ooze",
        "mana_cost": "{X}{G}",
        "cmc": 1.0,
        "oracle_text": (
            "This creature enters with X +1/+1 counters on it.\n"
            "When this creature enters, destroy up to one target artifact or "
            "enchantment with mana value X or less. If X is 5 or more, you draw"
            " a card. If X is 10 or more, double the number of +1/+1 counters "
            "on any number of other target creatures."),
        "colors": ["G"],
        "power": "0",
    },
    "Mind into Matter": {
        "type_line": "Sorcery",
        "mana_cost": "{X}{G}{U}",
        "cmc": 2.0,
        "oracle_text": (
            "Draw X cards. Then you may put a permanent card with mana value X "
            "or less from your hand onto the battlefield tapped."),
        "colors": ["G", "U"],
    },
    "Pull from Tomorrow": {
        "type_line": "Instant",
        "mana_cost": "{X}{U}{U}",
        "cmc": 2.0,
        "oracle_text": "Draw X cards, then discard a card.",
        "colors": ["U"],
    },
    "Transcendent Message": {
        "type_line": "Instant",
        "mana_cost": "{X}{U}{U}{U}{U}",
        "cmc": 4.0,
        "oracle_text": (
            "Convoke (Your creatures can help cast this spell. Each creature "
            "you tap while casting this spell pays for {1} or one mana of that "
            "creature's color.)\n"
            "Draw X cards."),
        "colors": ["U"],
    },
    "Commander's Insight": {
        "type_line": "Instant",
        "mana_cost": "{X}{U}{U}{U}",
        "cmc": 3.0,
        "oracle_text": (
            "Target player draws X cards plus an additional card for each time "
            "they've cast a commander from the command zone this game."),
        "colors": ["U"],
    },
    "Mathemagics": {
        "type_line": "Sorcery",
        "mana_cost": "{X}{X}{U}{U}",
        "cmc": 2.0,
        "oracle_text": (
            "Target player draws 2ˣ cards. (2⁰ = 1, 2¹ = 2, 2² = 4, 2³ = 8, 2⁴ "
            "= 16, 2⁵ = 32, and so on.)"),
        "colors": ["U"],
    },
    "Springleaf Parade": {
        "type_line": "Enchantment",
        "mana_cost": "{X}{G}{G}",
        "cmc": 2.0,
        "oracle_text": (
            "When this enchantment enters, create X 1/1 colorless Shapeshifter "
            "creature tokens with changeling. (They're every creature type.)\n"
            "Creature tokens you control have \"{T}: Add one mana of any "
            "color.\""),
        "colors": ["G"],
    },
    "Summons of Saruman": {
        "type_line": "Sorcery",
        "mana_cost": "{X}{U}{R}",
        "cmc": 2.0,
        "oracle_text": (
            "Amass Orcs X. Mill X cards. You may cast an instant or sorcery "
            "spell with mana value X or less from among them without paying its"
            " mana cost. (To amass Orcs X, put X +1/+1 counters on an Army you "
            "control. It's also an Orc. If you don't control an Army, create a "
            "0/0 black Orc Army creature token first.)\n"
            "Flashback—{3}{U}{R}, Exile X cards from your graveyard."),
        "colors": ["R", "U"],
    },
    "Assault on Osgiliath": {
        "type_line": "Sorcery",
        "mana_cost": "{X}{R}{R}{R}",
        "cmc": 3.0,
        "oracle_text": (
            "Amass Orcs X, then Goblins and Orcs you control gain double strike"
            " and haste until end of turn. (To amass Orcs X, put X +1/+1 "
            "counters on an Army you control. It's also an Orc. If you don't "
            "control an Army, create a 0/0 black Orc Army creature token "
            "first.)"),
        "colors": ["R"],
    },
    "Saruman, the White Hand": {
        "type_line": "Legendary Creature — Avatar Wizard",
        "mana_cost": "{1}{U}{B}{R}",
        "cmc": 4.0,
        "oracle_text": (
            "Whenever you cast a noncreature spell, amass Orcs X, where X is "
            "that spell's mana value. (Put X +1/+1 counters on an Army you "
            "control. It's also an Orc. If you don't control an Army, create a "
            "0/0 black Orc Army creature token first.)\n"
            "Goblins and Orcs you control have ward {2}."),
        "colors": ["B", "R", "U"],
        "power": "2",
    },
    "Swarming of Moria": {
        "type_line": "Sorcery",
        "mana_cost": "{2}{R}",
        "cmc": 3.0,
        "oracle_text": (
            "Create a Treasure token. (It's an artifact with \"{T}, Sacrifice "
            "this token: Add one mana of any color.\")\n"
            "Amass Orcs 2. (Put two +1/+1 counters on an Army you control. It's"
            " also an Orc. If you don't control an Army, create a 0/0 black Orc"
            " Army creature token first.)"),
        "colors": ["R"],
    },
    "Syncopate": {
        "type_line": "Instant",
        "mana_cost": "{X}{U}",
        "cmc": 1.0,
        "oracle_text": (
            "Counter target spell unless its controller pays {X}. If that spell"
            " is countered this way, exile it instead of putting it into its "
            "owner's graveyard."),
        "colors": ["U"],
    },
    "Whir of Invention": {
        "type_line": "Instant",
        "mana_cost": "{X}{U}{U}{U}",
        "cmc": 3.0,
        "oracle_text": (
            "Improvise (Your artifacts can help cast this spell. Each artifact "
            "you tap after you're done activating mana abilities pays for {1}.)"
            "\n"
            "Search your library for an artifact card with mana value X or "
            "less, put it onto the battlefield, then shuffle."),
        "colors": ["U"],
    },
    "Divergent Equation": {
        "type_line": "Instant",
        "mana_cost": "{X}{X}{U}",
        "cmc": 1.0,
        "oracle_text": (
            "Return up to X target instant and/or sorcery cards from your "
            "graveyard to your hand.\n"
            "Exile Divergent Equation."),
        "colors": ["U"],
    },
    # Token makers (TokenMakerGoldfishTests).
    "Plains": {
        "type_line": "Basic Land — Plains",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "({T}: Add {W}.)",
        "colors": [],
    },
    "Baylen, the Haymaker": {
        "type_line": "Legendary Creature — Rabbit Warrior",
        "mana_cost": "{R}{G}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "Tap two untapped tokens you control: Add one mana of any color.\n"
            "Tap three untapped tokens you control: Draw a card.\n"
            "Tap four untapped tokens you control: Put three +1/+1 counters on "
            "Baylen. It gains trample until end of turn."),
        "colors": ["G", "R", "W"],
        "power": "4",
    },
    "Frontline Rush": {
        "type_line": "Instant",
        "mana_cost": "{R}{W}",
        "cmc": 2.0,
        "oracle_text": (
            "Choose one —\n"
            "• Create two 1/1 red Goblin creature tokens.\n"
            "• Target creature gets +X/+X until end of turn, where X is the "
            "number of creatures you control."),
        "colors": ["R", "W"],
    },
    "Warleader's Call": {
        "type_line": "Enchantment",
        "mana_cost": "{1}{R}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "Creatures you control get +1/+1.\n"
            "Whenever a creature you control enters, this enchantment deals 1 "
            "damage to each opponent."),
        "colors": ["R", "W"],
    },
    "Secure the Wastes": {
        "type_line": "Instant",
        "mana_cost": "{X}{W}",
        "cmc": 1.0,
        "oracle_text": "Create X 1/1 white Warrior creature tokens.",
        "colors": ["W"],
    },
    "Pest Infestation": {
        "type_line": "Sorcery",
        "mana_cost": "{X}{X}{G}",
        "cmc": 1.0,
        "oracle_text": (
            "Destroy up to X target artifacts and/or enchantments. Create twice "
            "X 1/1 black and green Pest creature tokens with \"When this token "
            "dies, you gain 1 life.\""),
        "colors": ["G"],
    },
    "Adeline, Resplendent Cathar": {
        "type_line": "Legendary Creature — Human Knight",
        "mana_cost": "{1}{W}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "Vigilance\n"
            "Adeline's power is equal to the number of creatures you control.\n"
            "Whenever you attack, for each opponent, create a 1/1 white Human "
            "creature token that's tapped and attacking that player or a "
            "planeswalker they control."),
        "colors": ["W"],
        "power": "*",
    },
    "Anim Pakal, Thousandth Moon": {
        "type_line": "Legendary Creature — Human Soldier",
        "mana_cost": "{1}{R}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "Whenever you attack with one or more non-Gnome creatures, put a "
            "+1/+1 counter on Anim Pakal, then create X 1/1 colorless Gnome "
            "artifact creature tokens that are tapped and attacking, where X is "
            "the number of +1/+1 counters on Anim Pakal."),
        "colors": ["R", "W"],
        "power": "1",
    },
    "Scute Swarm": {
        "type_line": "Creature — Insect",
        "mana_cost": "{2}{G}",
        "cmc": 3.0,
        "oracle_text": (
            "Landfall — Whenever a land you control enters, create a 1/1 green "
            "Insect creature token. If you control six or more lands, create a "
            "token that's a copy of this creature instead."),
        "colors": ["G"],
        "power": "1",
    },
    "Nature's Lore": {
        "type_line": "Sorcery",
        "mana_cost": "{1}{G}",
        "cmc": 2.0,
        "oracle_text": (
            "Search your library for a Forest card, put that card onto the "
            "battlefield, then shuffle."),
        "colors": ["G"],
    },
    "Anointed Procession": {
        "type_line": "Enchantment",
        "mana_cost": "{3}{W}",
        "cmc": 4.0,
        "oracle_text": (
            "If an effect would create one or more tokens under your control, it "
            "creates twice that many of those tokens instead."),
        "colors": ["W"],
    },
    "Peregrin Took": {
        "type_line": "Legendary Creature — Halfling Citizen",
        "mana_cost": "{2}{G}",
        "cmc": 3.0,
        "oracle_text": (
            "If one or more tokens would be created under your control, those "
            "tokens plus an additional Food token are created instead. (It's an "
            "artifact with \"{2}, {T}, Sacrifice this token: You gain 3 life.\")\n"
            "Sacrifice three Foods: Draw a card."),
        "colors": ["G"],
        "power": "2",
    },
    "Halo Fountain": {
        "type_line": "Artifact",
        "mana_cost": "{2}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "{W}, {T}, Untap a tapped creature you control: Create a 1/1 green "
            "and white Citizen creature token.\n"
            "{W}{W}, {T}, Untap two tapped creatures you control: Draw a card.\n"
            "{W}{W}{W}{W}{W}, {T}, Untap fifteen tapped creatures you control: "
            "You win the game."),
        "colors": ["W"],
    },
    "Castle Ardenvale": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "This land enters tapped unless you control a Plains.\n"
            "{T}: Add {W}.\n"
            "{2}{W}{W}, {T}: Create a 1/1 white Human creature token."),
        "colors": [],
    },
    "Prosperous Partnership": {
        "type_line": "Enchantment",
        "mana_cost": "{1}{R}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "When this enchantment enters, create two 1/1 green and white "
            "Citizen creature tokens.\n"
            "Tap three untapped creatures you control: Create a Treasure token."),
        "colors": ["R", "W"],
    },
    "Staff of the Storyteller": {
        "type_line": "Artifact",
        "mana_cost": "{1}{W}",
        "cmc": 2.0,
        "oracle_text": (
            "When this artifact enters, create a 1/1 white Spirit creature token "
            "with flying.\n"
            "Whenever you create one or more creature tokens, put a story counter "
            "on this artifact.\n"
            "{W}, {T}, Remove a story counter from this artifact: Draw a card."),
        "colors": ["W"],
    },
    "Rosie Cotton of South Lane": {
        "type_line": "Legendary Creature — Halfling Peasant",
        "mana_cost": "{2}{W}",
        "cmc": 3.0,
        "oracle_text": (
            "When Rosie Cotton enters, create a Food token. (It's an artifact "
            "with \"{2}, {T}, Sacrifice this token: You gain 3 life.\")\n"
            "Whenever you create a token, put a +1/+1 counter on target creature "
            "you control other than Rosie Cotton."),
        "colors": ["W"],
        "power": "1",
    },
    "Mondrak, Glory Dominus": {
        "type_line": "Legendary Creature — Phyrexian Horror",
        "mana_cost": "{2}{W}{W}",
        "cmc": 4.0,
        "oracle_text": (
            "If one or more tokens would be created under your control, twice "
            "that many of those tokens are created instead.\n"
            "{1}{W/P}{W/P}, Sacrifice two other artifacts and/or creatures: Put "
            "an indestructible counter on Mondrak. ({W/P} can be paid with "
            "either {W} or 2 life.)"),
        "colors": ["W"],
        "power": "4",
    },
    "Draconic Visitor": {
        "type_line": "Creature — Dragon",
        "mana_cost": "{3}{R}{R}",
        "cmc": 5.0,
        "oracle_text": (
            "Flying\n"
            "If one or more artifact tokens would be created under your control, "
            "that many 5/5 red Dragon creature tokens with flying are created "
            "instead."),
        "colors": ["R"],
        "power": "5",
    },
    "Zero Trinket": {
        "type_line": "Artifact",
        "mana_cost": "{0}",
        "cmc": 0.0,
        "oracle_text": "",
        "colors": [],
    },
    "Probe Commander": {
        "type_line": "Legendary Creature — Test",
        "mana_cost": "{5}",
        "cmc": 5.0,
        "oracle_text": "",
        "colors": [],
        "power": "5",
    },
    # ManaModelGoldfishTests (2026-11-19): data/card-metadata.json as it held
    # them that day, back_face included. "Probe Five", "Probe Two", "Probe BB"
    # and "Probe Nine" are made-up creatures with no text.
    "Wastes": {
        "type_line": "Basic Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "{T}: Add {C}.",
        "colors": [],
    },
    "Mana Vault": {
        "type_line": "Artifact",
        "mana_cost": "{1}",
        "cmc": 1.0,
        "oracle_text": (
            "This artifact doesn't untap during your untap step.\n"
            "At the beginning of your upkeep, you may pay {4}. If you do, untap "
            "this artifact.\n"
            "At the beginning of your draw step, if this artifact is tapped, it "
            "deals 1 damage to you.\n"
            "{T}: Add {C}{C}{C}."),
        "colors": [],
    },
    "Lotus Petal": {
        "type_line": "Artifact",
        "mana_cost": "{0}",
        "cmc": 0.0,
        "oracle_text": "{T}, Sacrifice this artifact: Add one mana of any color.",
        "colors": [],
    },
    "Krark-Clan Ironworks": {
        "type_line": "Artifact",
        "mana_cost": "{4}",
        "cmc": 4.0,
        "oracle_text": "Sacrifice an artifact: Add {C}{C}.",
        "colors": [],
    },
    "Tainted Wood": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "{T}: Add {C}.\n"
            "{T}: Add {B} or {G}. Activate only if you control a Swamp."),
        "colors": [],
    },
    "Hagra Mauling // Hagra Broodpit": {
        "type_line": "Instant // Land",
        "mana_cost": "{2}{B}{B}",
        "cmc": 4.0,
        "oracle_text": (
            "This spell costs {1} less to cast if an opponent controls no basic "
            "lands.\n"
            "Destroy target creature."),
        "colors": ["B"],
        "layout": "modal_dfc",
        "back_face": {"type_line": "Land",
                      "oracle_text": "This land enters tapped.\n{T}: Add {B}."},
    },
    "Brightclimb Pathway": {
        "type_line": "Land // Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "{T}: Add {W}.",
        "colors": [],
        "layout": "modal_dfc",
        "back_face": {"type_line": "Land", "oracle_text": "{T}: Add {B}."},
    },
    "Fabled Passage": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "{T}, Sacrifice this land: Search your library for a basic land "
            "card, put it onto the battlefield tapped, then shuffle. Then if you "
            "control four or more lands, untap that land."),
        "colors": [],
    },
    "Scorched Ruins": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "If this land would enter, sacrifice two untapped lands instead. If "
            "you do, put this land onto the battlefield. If you don't, put it "
            "into its owner's graveyard.\n"
            "{T}: Add {C}{C}{C}{C}."),
        "colors": [],
    },
    "Cultivate": {
        "type_line": "Sorcery",
        "mana_cost": "{2}{G}",
        "cmc": 3.0,
        "oracle_text": (
            "Search your library for up to two basic land cards, reveal those "
            "cards, put one onto the battlefield tapped and the other into your "
            "hand, then shuffle."),
        "colors": ["G"],
    },
    "Wayfarer's Bauble": {
        "type_line": "Artifact",
        "mana_cost": "{1}",
        "cmc": 1.0,
        "oracle_text": (
            "{2}, {T}, Sacrifice this artifact: Search your library for a basic "
            "land card, put that card onto the battlefield tapped, then shuffle."),
        "colors": [],
    },
    "Birgi, God of Storytelling // Harnfel, Horn of Bounty": {
        "type_line": "Legendary Creature — God // Legendary Artifact",
        "mana_cost": "{2}{R}",
        "cmc": 3.0,
        "oracle_text": (
            "Whenever you cast a spell, add {R}. Until end of turn, you don't "
            "lose this mana as steps and phases end.\n"
            "Creatures you control can boast twice during each of your turns "
            "rather than once."),
        "colors": ["R"],
        "layout": "modal_dfc",
        "power": "3",
    },
    "Probe Five": {
        "type_line": "Creature — Test",
        "mana_cost": "{5}",
        "cmc": 5.0,
        "oracle_text": "",
        "colors": [],
    },
    "Probe Two": {
        "type_line": "Creature — Test",
        "mana_cost": "{2}",
        "cmc": 2.0,
        "oracle_text": "",
        "colors": [],
    },
    "Probe BB": {
        "type_line": "Creature — Test",
        "mana_cost": "{B}{B}",
        "cmc": 2.0,
        "oracle_text": "",
        "colors": ["B"],
    },
    "Probe Nine": {
        "type_line": "Creature — Test",
        "mana_cost": "{9}",
        "cmc": 9.0,
        "oracle_text": "",
        "colors": [],
    },
    # Fix pass (2026-11-19): data/card-metadata.json as it held them that day.
    # "Probe Three", "Probe Petal Four", "Probe Slow Land" and "Probe Kill"
    # are made up: a creature with no text, a self-sacrificing {4} artifact,
    # a land that reads the other lands, and interaction (no goldfish target).
    "Llanowar Elves": {
        "type_line": "Creature — Elf Druid",
        "mana_cost": "{G}",
        "cmc": 1.0,
        "oracle_text": "{T}: Add {G}.",
        "colors": ["G"],
        "power": "1",
    },
    "Lotus Field": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "Hexproof\nThis land enters tapped.\nWhen this land enters, sacrifice two "
            "lands.\n{T}: Add three mana of any one color."),
        "colors": [],
    },
    "Simic Growth Chamber": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "This land enters tapped.\nWhen this land enters, return a land you "
            "control to its owner's hand.\n{T}: Add {G}{U}."),
        "colors": [],
    },
    "Ugin's Labyrinth": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "Imprint — When this land enters, you may exile a colorless card with "
            "mana value 7 or greater from your hand.\n{T}: Add {C}. If a card is "
            "exiled with this land, add {C}{C} instead.\n{T}: Return the exiled "
            "card to its owner's hand."),
        "colors": [],
    },
    "Chrome Mox": {
        "type_line": "Artifact",
        "mana_cost": "{0}",
        "cmc": 0.0,
        "oracle_text": (
            "Imprint — When this artifact enters, you may exile a nonartifact, "
            "nonland card from your hand.\n{T}: Add one mana of any of the exiled "
            "card's colors."),
        "colors": [],
    },
    "Basalt Monolith": {
        "type_line": "Artifact",
        "mana_cost": "{3}",
        "cmc": 3.0,
        "oracle_text": (
            "This artifact doesn't untap during your untap step.\n{T}: Add "
            "{C}{C}{C}.\n{3}: Untap this artifact."),
        "colors": [],
    },
    "Sakura-Tribe Elder": {
        "type_line": "Creature — Snake Shaman",
        "mana_cost": "{1}{G}",
        "cmc": 2.0,
        "oracle_text": (
            "Sacrifice this creature: Search your library for a basic land card, "
            "put that card onto the battlefield tapped, then shuffle."),
        "colors": ["G"],
        "power": "1",
    },
    "Urza, Lord High Artificer": {
        "type_line": "Legendary Creature — Human Artificer",
        "mana_cost": "{2}{U}{U}",
        "cmc": 4.0,
        "oracle_text": (
            "When Urza enters, create a 0/0 colorless Construct artifact creature "
            "token with \"This token gets +1/+1 for each artifact you control.\"\n"
            "Tap an untapped artifact you control: Add {U}.\n{5}: Shuffle your "
            "library, then exile the top card. Until end of turn, you may play that "
            "card without paying its mana cost."),
        "colors": ["U"],
        "power": "1",
    },
    "Xander's Lounge": {
        "type_line": "Land — Island Swamp Mountain",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "({T}: Add {U}, {B}, or {R}.)\nThis land enters tapped.\nCycling {3} "
            "({3}, Discard this card: Draw a card.)"),
        "colors": [],
    },
    "Polluted Delta": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "{T}, Pay 1 life, Sacrifice this land: Search your library for an "
            "Island or Swamp card, put it onto the battlefield, then shuffle."),
        "colors": [],
    },
    "Probe Three": {
        "type_line": "Creature — Test",
        "mana_cost": "{3}",
        "cmc": 3.0,
        "oracle_text": "",
        "colors": [],
    },
    "Probe Petal Four": {
        "type_line": "Artifact",
        "mana_cost": "{4}",
        "cmc": 4.0,
        "oracle_text": "{T}, Sacrifice this artifact: Add {C}{C}.",
        "colors": [],
    },
    "Probe Slow Land": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "This land enters tapped unless you control two or more other lands.\n"
            "{T}: Add {C}."),
        "colors": [],
    },
    "Probe Kill": {
        "type_line": "Instant",
        "mana_cost": "{1}{B}",
        "cmc": 2.0,
        "oracle_text": "Destroy target creature.",
        "colors": ["B"],
    },
    # ManaSimPaidMulliganCountTests: eternal-harvest's other two mana sources,
    # as data/card-metadata.json held them on 2026-11-24.
    "Birds of Paradise": {
        "type_line": "Creature — Bird",
        "mana_cost": "{G}",
        "cmc": 1.0,
        "oracle_text": "Flying\n{T}: Add one mana of any color.",
        "colors": ["G"],
        "power": "0",
    },
    "The Soul Stone": {
        "type_line": "Legendary Artifact — Infinity Stone",
        "mana_cost": "{1}{B}",
        "cmc": 2.0,
        "oracle_text": "Indestructible\n{T}: Add {B}.\n{6}{B}, {T}, Exile a creature you control: Harness The Soul Stone. (Once harnessed, its ∞ ability is active.)\n∞ — At the beginning of your upkeep, return target creature card from your graveyard to the battlefield.",
        "colors": ["B"],
    },
    # Review round 1 (2026-11-20): data/card-metadata.json as it held them
    # that day. "Probe Vigilant Elf", "Probe Combo A" and "Probe Combo B" are
    # made up: a vigilant mana Elf and two instants a combo line names.
    "Shineshadow Snarl": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "As this land enters, you may reveal a Plains or Swamp card from your "
            "hand. If you don't, this land enters tapped.\n{T}: Add {W} or {B}."),
        "colors": [],
    },
    "Ancient Tomb": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "{T}: Add {C}{C}. This land deals 2 damage to you.",
        "colors": [],
    },
    "Three Visits": {
        "type_line": "Sorcery",
        "mana_cost": "{1}{G}",
        "cmc": 2.0,
        "oracle_text": (
            "Search your library for a Forest card, put it onto the battlefield, then "
            "shuffle."),
        "colors": ["G"],
    },
    "Drowned Catacomb": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "This land enters tapped unless you control an Island or a Swamp.\n{T}: Add "
            "{U} or {B}."),
        "colors": [],
    },
    "Elvish Archdruid": {
        "type_line": "Creature — Elf Druid",
        "mana_cost": "{1}{G}{G}",
        "cmc": 3.0,
        "oracle_text": "Other Elf creatures you control get +1/+1.\n{T}: Add {G} for each Elf you control.",
        "colors": ["G"],
        "power": "2",
    },
    "Forsaken Monument": {
        "type_line": "Legendary Artifact",
        "mana_cost": "{5}",
        "cmc": 5.0,
        "oracle_text": (
            "Colorless creatures you control get +2/+2.\nWhenever you tap a permanent "
            "for {C}, add an additional {C}.\nWhenever you cast a colorless spell, you "
            "gain 2 life."),
        "colors": [],
    },
    "Urza's Saga": {
        "type_line": "Enchantment Land — Urza's Saga",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "(As this Saga enters and after your draw step, add a lore counter. "
            "Sacrifice after III.)\nI — This Saga gains \"{T}: Add {C}.\"\nII — This "
            "Saga gains \"{2}, {T}: Create a 0/0 colorless Construct artifact creature "
            "token with 'This token gets +1/+1 for each artifact you control.'\"\nIII — "
            "Search your library for an artifact card with mana cost {0} or {1}, put it "
            "onto the battlefield, then shuffle."),
        "colors": [],
    },
    "Probe Vigilant Elf": {
        "type_line": "Creature — Elf",
        "mana_cost": "{G}",
        "cmc": 1.0,
        "oracle_text": "Vigilance\n{T}: Add {G}.",
        "colors": ["G"],
        "power": "1",
    },
    "Probe Combo A": {
        "type_line": "Instant",
        "mana_cost": "{1}{G}",
        "cmc": 2.0,
        "oracle_text": "",
        "colors": ["G"],
    },
    "Probe Combo B": {
        "type_line": "Instant",
        "mana_cost": "{G}",
        "cmc": 1.0,
        "oracle_text": "",
        "colors": ["G"],
    },
    # Review round 2 (2026-11-20): data/card-metadata.json or the local
    # Scryfall mirror as they held them that day. "Probe CCC", "Probe WWW",
    # "Probe GG" and "Probe Metal Rock" are made up: creatures with no text,
    # and an artifact whose mana needs a second artifact.
    "Sol Ring": {
        "type_line": "Artifact",
        "mana_cost": "{1}",
        "cmc": 1.0,
        "oracle_text": "{T}: Add {C}{C}.",
        "colors": [],
    },
    "Chromatic Lantern": {
        "type_line": "Artifact",
        "mana_cost": "{3}",
        "cmc": 3.0,
        "oracle_text": (
            "Lands you control have \"{T}: Add one mana of any color.\"\n{T}: Add one mana "
            "of any color."),
        "colors": [],
    },
    "Reflecting Pool": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "{T}: Add one mana of any type that a land you control could produce.",
        "colors": [],
    },
    "Nykthos, Shrine to Nyx": {
        "type_line": "Legendary Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "{T}: Add {C}.\n{2}, {T}: Choose a color. Add an amount of mana of that color equal "
            "to your devotion to that color. (Your devotion to a color is the number of mana "
            "symbols of that color in the mana costs of permanents you control.)"),
        "colors": [],
    },
    "Myriad Landscape": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": (
            "This land enters tapped.\n{T}: Add {C}.\n{2}, {T}, Sacrifice this land: Search your "
            "library for up to two basic land cards that share a land type, put them onto the "
            "battlefield tapped, then shuffle."),
        "colors": [],
    },
    "High Market": {
        "type_line": "Land",
        "mana_cost": "",
        "cmc": 0.0,
        "oracle_text": "{T}: Add {C}.\n{T}, Sacrifice a creature: You gain 1 life.",
        "colors": [],
    },
    "Probe CCC": {
        "type_line": "Creature — Test",
        "mana_cost": "{C}{C}{C}",
        "cmc": 3.0,
        "oracle_text": "",
        "colors": [],
    },
    "Probe WWW": {
        "type_line": "Creature — Test",
        "mana_cost": "{W}{W}{W}",
        "cmc": 3.0,
        "oracle_text": "",
        "colors": ["W"],
    },
    "Probe GG": {
        "type_line": "Creature — Test",
        "mana_cost": "{G}{G}",
        "cmc": 2.0,
        "oracle_text": "",
        "colors": ["G"],
    },
    "Probe WW": {
        "type_line": "Creature — Test",
        "mana_cost": "{W}{W}",
        "cmc": 2.0,
        "oracle_text": "",
        "colors": ["W"],
    },
    "Probe Metal Rock": {
        "type_line": "Artifact",
        "mana_cost": "{0}",
        "cmc": 0.0,
        "oracle_text": "{T}: Add {C}{C}. Activate only if you control two or more artifacts.",
        "colors": [],
    },
}


class CastTimeDrawTests(unittest.TestCase):
    """Cards the goldfish draws when it casts a card, from the card's oracle text.

    Each case builds the profile from the oracle text (build_goldfish_profile)
    and casts it through resolve_cast_effects, the path the main-phase and
    cascade casts share. Oracle text is copied from Scryfall; "−" in loyalty
    costs is U+2212, as Scryfall prints it.
    """

    def _cards_drawn_on_cast(self, name, type_line, mana_cost, cmc, oracle_text):
        meta = {"name": name, "type_line": type_line, "mana_cost": mana_cost,
                "cmc": cmc, "oracle_text": oracle_text}
        profile = exporter.build_goldfish_profile(
            name=name, meta=meta, category_names=set(), primary_role=None,
            commander_colors=["U", "B", "R"], commander_name="Other")
        library = [f"Library {i}" for i in range(10)]
        hand = []
        exporter.resolve_cast_effects(
            name, profile, 1, exporter.GoldfishManaPool([]), library, hand,
            [], [], {name: profile}, ["U", "B", "R"])
        return len(hand)

    def test_an_unaffordable_minus_loyalty_draw_is_not_drawn_on_cast(self):
        # Enters with 3 loyalty, so −6 cannot be activated on entry; its other
        # draw is an opponent's-draw-step trigger. Neither happens on cast.
        drawn = self._cards_drawn_on_cast(
            "The Theorist, Jace Beleren", "Legendary Planeswalker — Jace",
            "{2}{U}{U}", 4,
            "At the beginning of each opponent's draw step, you draw a card.\n"
            "+1: Create a 1/1 blue Illusion creature token.\n"
            "−2: For each opponent, return up to one target artifact or creature "
            "that player controls to its owner's hand.\n"
            "−6: Draw three cards. Then put X +1/+1 counters on each creature you "
            "control, where X is the number of cards in your hand.")
        self.assertEqual(drawn, 0)

    def test_a_plus_loyalty_draw_keeps_its_count(self):
        # Enters with 7 loyalty; +2 can be activated the turn it is cast.
        drawn = self._cards_drawn_on_cast(
            "Ugin, Eye of the Storms", "Legendary Planeswalker — Ugin", "{7}", 7,
            "When you cast this spell, exile up to one target permanent that's one "
            "or more colors.\n"
            "Whenever you cast a colorless spell, exile up to one target permanent "
            "that's one or more colors.\n"
            "+2: You gain 3 life and draw a card.\n"
            "0: Add {C}{C}{C}.\n"
            "−11: Search your library for any number of colorless nonland cards, "
            "exile them, then shuffle. Until end of turn, you may cast those cards "
            "without paying their mana costs.")
        self.assertEqual(drawn, 1)

    def test_a_zero_loyalty_draw_keeps_its_count(self):
        # Enters with 6 loyalty; 0 can be activated the turn it is cast.
        drawn = self._cards_drawn_on_cast(
            "Vraska, Betrayal's Sting", "Legendary Planeswalker — Vraska",
            "{4}{B}{B/P}", 6,
            "Compleated ({B/P} can be paid with {B} or 2 life. If life was paid, "
            "this planeswalker enters with two fewer loyalty counters.)\n"
            "0: You draw a card and lose 1 life. Proliferate.\n"
            "−2: Target creature becomes a Treasure artifact with \"{T}, Sacrifice "
            "this artifact: Add one mana of any color\" and loses all other card "
            "types and abilities.\n"
            "−9: If target player has fewer than nine poison counters, they get a "
            "number of poison counters equal to the difference.")
        self.assertEqual(drawn, 1)

    def test_floor_a_minus_loyalty_draw_counts_zero_even_when_affordable(self):
        # Documents the floor: the card metadata carries no starting loyalty, so
        # a minus ability is never counted, even one the walker could afford on
        # entry (any starting loyalty of 1 or more pays this −1).
        drawn = self._cards_drawn_on_cast(
            "Synthetic Walker", "Legendary Planeswalker — Test", "{2}{U}", 3,
            "−1: Draw a card.")
        self.assertEqual(drawn, 0)

    def test_a_hyphen_typed_in_place_of_the_minus_sign_is_a_minus_cost(self):
        # Oracle text prints U+2212; a hyphen-minus in its place is the same cost.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Walker", "Legendary Planeswalker — Test", "{2}{U}", 3,
            "-2: Draw two cards.")
        self.assertEqual(drawn, 0)

    def test_floor_a_minus_x_loyalty_draw_counts_zero(self):
        # Documents the floor: −X can be paid with X = 0 at any loyalty, so the
        # walker can draw the turn it is cast, but a minus ability is never
        # counted.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Walker", "Legendary Planeswalker — Test", "{2}{U}", 3,
            "−X: Draw a card.")
        self.assertEqual(drawn, 0)

    def test_a_draw_spell_draws_on_cast(self):
        drawn = self._cards_drawn_on_cast(
            "Night's Whisper", "Sorcery", "{1}{B}", 2,
            "You draw two cards and lose 2 life.")
        self.assertEqual(drawn, 2)

    def test_an_enters_draw_keeps_its_count(self):
        # "draw two cards, then discard two cards": the goldfish credits the two
        # draws and models no discard; this pins that count.
        drawn = self._cards_drawn_on_cast(
            "Seasoned Cryomancer", "Creature — Human Wizard", "{1}{U}{U}", 3,
            "When this creature enters, draw two cards, then discard two cards. "
            "When you discard one or more nonland cards this way, tap up to that "
            "many target creatures and put a stun counter on each of them.\n"
            "{3}{U}{U}, Exile this card from your graveyard: Draw two cards.")
        self.assertEqual(drawn, 2)

    def _drawn(self, name):
        card = CARDS[name]
        return self._cards_drawn_on_cast(
            name, card["type_line"], card["mana_cost"], card["cmc"], card["oracle_text"])

    # Fleet cards (text in CARDS). Expected values are what each card draws
    # as it is cast or enters, read off that text.
    FLEET_CASES = {
        # Reminder text: the gift reminder's draw is the opponent's.
        "Long River's Pull": 0,
        # Activated abilities.
        "Mind Stone": 0,
        "Hedron Archive": 0,
        "Commander's Sphere": 0,
        # Cycling: reminder text and an activated ability.
        "Ozolith, the Shattered Spire": 0,
        # Triggers other than the card's own entering or casting, follow-on
        # sentences included.
        "Sauron, the Dark Lord": 0,
        "Belladonna Took": 0,
        "Braids, Arisen Nightmare": 0,
        "The Queen of Dale": 0,
        # Saga: the draw is chapter III.
        "Summon: Bahamut": 0,
        # Mode lines under a recurring trigger.
        "Black Market Connections": 0,
        "Teval's Judgment": 0,
        # Own entering, worded "Whenever this creature enters"; the draw is
        # the next sentence.
        "Archon of Cruelty": 1,
        # Own entering by short name ("Whenever Sephiroth enters").
        "Sephiroth, Fabled SOLDIER": 1,
        # Own entering by full name, plural verb ("enter").
        "The Sackville-Bagginses": 1,
        # Own entering, the draw in the trigger sentence itself.
        "Thought Monitor": 2,
        "Tataru Taru": 1,
        # Own entering worded "Whenever this creature or another creature
        # ... enters": the trigger sentence's draw is credited once, for its
        # own entry.
        "Vaultborn Tyrant": 1,
        # Own casting, the draw in the trigger sentence itself.
        "Kozilek, Butcher of Truth": 4,
        # "Target player draws": the pilot targets themself.
        "Sign in Blood": 2,
        # A mode line under "Choose two —".
        "Cryptic Command": 1,
    }

    def test_fleet_cards_draw_what_they_draw_on_cast(self):
        for name, expected in self.FLEET_CASES.items():
            with self.subTest(card=name):
                self.assertEqual(self._drawn(name), expected)

    def test_floor_a_variable_cast_trigger_draw_counts_one(self):
        # Kozilek draws one card per card manifested, up to four. The cast
        # trigger is the card's own casting, so the line is kept, and the next
        # sentence's "you draw a card" is credited as 1.
        self.assertEqual(self._drawn("Kozilek, the Broken Reality"), 1)

    def test_an_enters_trigger_by_a_full_name_with_a_comma_keeps_its_count(self):
        drawn = self._cards_drawn_on_cast(
            "Example, the Sage", "Legendary Creature — Test", "{2}{U}", 3,
            "When Example, the Sage enters, draw a card.")
        self.assertEqual(drawn, 1)

    def test_a_token_entering_after_an_attack_is_not_own_entering(self):
        # "enters" after the trigger clause's comma belongs to the token.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Raider", "Creature — Test", "{2}{R}", 3,
            "Whenever this creature attacks, create a token that enters tapped. "
            "Draw a card.")
        self.assertEqual(drawn, 0)

    # Literal synthetic texts below (not fleet cards), expected values read off
    # the text: what the caster draws as the card is cast or enters.

    def test_an_own_entering_draw_with_a_plural_verb_in_the_trigger_sentence(self):
        # "enter", not "enters": the trigger sentence itself holds the draw.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Twins & Triplets", "Legendary Creature — Test", "{2}{B}", 3,
            "When Synthetic Twins & Triplets enter, draw a card.")
        self.assertEqual(drawn, 1)

    def test_an_own_entering_or_attacking_trigger_draws_once_on_entry(self):
        drawn = self._cards_drawn_on_cast(
            "Synthetic Raider", "Creature — Test", "{2}{U}", 3,
            "Whenever this creature enters or attacks, draw a card.")
        self.assertEqual(drawn, 1)

    def test_another_creature_entering_after_an_attack_is_not_own_entering(self):
        # The card's own entry does not trigger this; only "this creature or
        # another ... enters" names its own entering.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Raider", "Creature — Test", "{2}{U}", 3,
            "Whenever this creature attacks or another creature you control "
            "enters, draw a card.")
        self.assertEqual(drawn, 0)

    def test_a_delayed_draw_in_the_entering_trigger_is_not_drawn_on_cast(self):
        drawn = self._cards_drawn_on_cast(
            "Synthetic Raider", "Creature — Test", "{2}{U}", 3,
            "When this creature enters, draw a card at the beginning of the "
            "next turn's upkeep.")
        self.assertEqual(drawn, 0)

    def test_a_draw_by_another_subject_counts_zero(self):
        for text in ("Target opponent draws two cards.", "Each opponent draws a card."):
            with self.subTest(text=text):
                drawn = self._cards_drawn_on_cast(
                    "Synthetic Gift", "Sorcery", "{1}{U}", 2, text)
                self.assertEqual(drawn, 0)

    def test_floor_each_player_draws_counts_zero(self):
        # Documents the floor: the pilot is one of the players and draws two,
        # but of the third-person draws only "target player draws" is counted.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Gift", "Sorcery", "{1}{U}", 2, "Each player draws two cards.")
        self.assertEqual(drawn, 0)

    def test_an_attack_trigger_draw_is_not_drawn_on_cast(self):
        drawn = self._cards_drawn_on_cast(
            "Synthetic Raider", "Creature — Test", "{2}{U}", 3,
            "Whenever this creature attacks, draw a card.")
        self.assertEqual(drawn, 0)

    def test_a_later_trigger_sentence_on_an_own_entering_line_is_not_drawn(self):
        # One line, two sentences: only the first is the entering trigger.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Raider", "Creature — Test", "{2}{U}", 3,
            "When this creature enters, create a token. Whenever it attacks, "
            "draw a card.")
        self.assertEqual(drawn, 0)

    def test_a_chapter_one_saga_draw_is_drawn_on_cast(self):
        # No saga in the fleet draws at chapter I; literal text. The chapter
        # list includes I, so the draw happens as the saga enters.
        drawn = self._cards_drawn_on_cast(
            "Synthetic Saga", "Enchantment — Saga", "{2}{U}", 3,
            "(As this Saga enters and after your draw step, add a lore counter. "
            "Sacrifice after III.)\n"
            "I, II — Draw a card.\n"
            "III — Scry 2.")
        self.assertEqual(drawn, 1)

    def test_an_enters_trigger_by_front_face_name_keeps_its_count(self):
        # Literal text: a double-faced card's front face names itself.
        drawn = self._cards_drawn_on_cast(
            "Front Walker // Back Walker", "Creature — Test // Creature — Test",
            "{2}{U}", 3,
            "When Front Walker enters, draw a card.")
        self.assertEqual(drawn, 1)

    def test_cast_turn_activations_are_credited_by_name_only(self):
        # The oracle parse skips both activated draws; CAST_TURN_ACTIVATION_DRAW
        # credits the first activation on the cast turn.
        for name in ("The One Ring", "Azami, Lady of Scrolls"):
            with self.subTest(card=name):
                self.assertEqual(exporter.immediate_draw_count(name, CARDS[name]), 0)
                self.assertEqual(self._drawn(name), 1)


class SerialPool:
    """multiprocessing.Pool stand-in that maps in this process."""

    def __init__(self, *_args, **_kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    @staticmethod
    def map(fn, iterable):
        return [fn(item) for item in iterable]


class DrawEngineGoldfishTests(unittest.TestCase):
    """PERMANENT_DRAW_ENGINE through the goldfish turn loop.

    One simulate_goldfish_game run with the opening fixed instead of shuffled
    (the mulligan's shuffle is replaced by a given hand and library), under a
    deck id whose shipped config holds the engine; card data from CARDS. The
    library size is read at each turn's land choice, after that turn's draws,
    and once after turn 10; each drop is what was drawn in between. The
    default fixture: the engine card and six Islands in hand, 92 Islands in
    the library and a commander the Islands cannot cast, so the engine card
    is cast on turn 4, the first turn with four lands.
    """

    def _library_sizes(self, deck_id, hand, library, commander="The Ur-Dragon",
                       colors=("U",), hand_sizes=None):
        """Library sizes at each land choice; `hand_sizes`, if given, gets the
        hand size at each land choice (choose_land_to_play's first argument)."""
        decklist = hand + library
        context = exporter.build_goldfish_context(
            decklist, {"decklist": []}, CARDS, commander, list(colors), deck_id)
        sizes = []
        choose_land = exporter.choose_land_to_play

        def record_then_choose(*args, **kwargs):
            sizes.append(len(library))
            if hand_sizes is not None:
                hand_sizes.append(len(args[0]))
            return choose_land(*args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          return_value=(library, hand)), \
                patch.object(exporter, "choose_land_to_play",
                             side_effect=record_then_choose):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return sizes + [len(library)]

    def _engine_card_sizes(self, card, deck_id):
        return self._library_sizes(deck_id, [card] + ["Island"] * 6, ["Island"] * 92)

    def test_jace_draws_three_at_the_start_of_each_later_turn(self):
        # Turns 1-4 draw 1 (the draw step, turn 1 included: CR 103.8c); Jace
        # adds nothing on turn 4, his cast turn; turns 5-10 draw 1 + 3.
        for deck_id in ("tidal-legion", "gathering-shadow"):
            with self.subTest(deck=deck_id):
                self.assertEqual(
                    self._engine_card_sizes("The Theorist, Jace Beleren", deck_id),
                    [91, 90, 89, 88, 84, 80, 76, 72, 68, 64, 64])

    def test_one_ring_sequence_is_unchanged(self):
        # Turns 1-4 draw 1 (the draw step). Cast on turn 4 and draws 1 then
        # (88 -> 87); turns 5, 6, 7 draw the draw step plus activations 2, 3,
        # 4; then the draw step alone. gathering-shadow's shipped config: The
        # One Ring at maxActivations 4.
        self.assertEqual(
            self._engine_card_sizes("The One Ring", "gathering-shadow"),
            [91, 90, 89, 88, 84, 80, 75, 74, 73, 72, 72])

    def test_jace_cards_arrive_before_the_upkeep_tempt(self):
        # gathering-shadow: Call of the Ring tempts at upkeep while the
        # commander is out, and the tempt converts to discard-hand-draw-four
        # only at hand size 2 or less. Hand: Jace, Call of the Ring, a Swamp
        # and four Islands; library: 40 Zero Trinkets ({0}, cast the turn they
        # are drawn, so the hand empties every turn); commander: Probe
        # Commander ({5}). Swamp turn 1, an Island each turn 2-5; Call of the
        # Ring turn 2, Jace turn 4, the commander turn 5. Turns 1-4 each draw
        # a Trinket in the draw step: 39, 38, 37, 36.
        # Turn 5 (commander not out yet, no tempt): 36 - 3 - 1 = 32.
        # Turn 6: the hand is empty after turn 5; Jace's 3 cards make it 3, so
        # the upkeep tempt does not convert, and the draw step adds 1:
        # 32 - 3 - 1 = 28. Were the tempt read before Jace's cards, it would
        # convert on the empty hand (draw 4), then Jace 3 and the draw step 1:
        # 24.
        sizes = self._library_sizes(
            "gathering-shadow",
            hand=["The Theorist, Jace Beleren", "Call of the Ring", "Swamp",
                  "Island", "Island", "Island", "Island"],
            library=["Zero Trinket"] * 40,
            commander="Probe Commander", colors=("U", "B"))
        self.assertEqual(sizes[:6], [39, 38, 37, 36, 32, 28])

    def test_the_upkeep_tempt_reads_the_hand_before_the_draw_step(self):
        # gathering-shadow, no Jace. Hand: Call of the Ring, a Swamp and five
        # Islands; library: 39 Zero Trinkets with an Island on top;
        # commander: Probe Commander ({5}). Turn 1 draws the Island and plays
        # the Swamp; turn 2 draws a Trinket, plays an Island and casts Call of
        # the Ring and the Trinket; turns 3-5 each draw a Trinket, play an
        # Island and cast the Trinket; turn 5's five lands cast the
        # commander. Turn 6 upkeep: two Islands in hand, so the tempt converts
        # (discard 2, draw 4) and then the draw step draws 1: 35 - 4 - 1 = 30,
        # and the hand holds 4 + 1 = 5 at the land choice. Were the draw step
        # first, the tempt would read 3 cards and not convert: 34 and a hand
        # of 3. Were the discard-and-draw done after the draw step, the
        # library would also read 30 but the hand 4.
        # Hand at each land choice: 8 (the Island drawn), 8, 6, 5, 4, then 5.
        hand_sizes = []
        sizes = self._library_sizes(
            "gathering-shadow",
            hand=["Call of the Ring", "Swamp"] + ["Island"] * 5,
            library=["Zero Trinket"] * 39 + ["Island"],
            commander="Probe Commander", colors=("U", "B"), hand_sizes=hand_sizes)
        self.assertEqual(sizes[:6], [39, 38, 37, 36, 35, 30])
        self.assertEqual(hand_sizes[:6], [8, 8, 6, 5, 4, 5])

    # The draw-engine paragraphs of the goldfish methodology, whole.
    ACTIVATED_PARAGRAPH = (
        " Activated draw engines modeled (DEC-472): The One Ring (max 4 "
        "activations). Each turn on the battlefield the engine activates once — "
        "its counter total grows by one and that many cards are drawn (the "
        "cast-turn draw stays on the immediateDraw path). maxActivations is the "
        "stopping rule standing in for The One Ring's upkeep life loss, which the "
        "goldfish does not track. Floors: the on-cast protection turn and "
        "opponent-dependent draw taxes (Rhystic Study / Mystic Remora class) are "
        "not modeled.")
    RECURRING_PARAGRAPH = (
        " Recurring draw triggers modeled (owner-approved 2026-11-17): The "
        "Theorist, Jace Beleren (3 per turn). These stand in for draws on "
        "opponents' turns (The Theorist, Jace Beleren: one card at the beginning "
        "of each opponent's draw step), so the cards are drawn at the start of "
        "each of your turns from the turn after the permanent is cast. Assumes "
        "all three opponents stay in the game and the permanent survives; there "
        "is no stopping rule.")

    def _methodology(self, deck_id):
        decklist = ["The Theorist, Jace Beleren"] + ["Island"] * 98
        with patch.object(exporter, "GOLDFISH_GAMES", 16), \
                patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data={"decklist": []}, metadata=CARDS,
                commander_name="The Ur-Dragon", commander_colors=["U"],
                deck_id=deck_id)
        return goldfish["methodology"]

    def test_methodology_names_a_recurring_trigger_on_its_own(self):
        # tidal-legion has a drawsPerTurn engine and no maxActivations one.
        methodology = self._methodology("tidal-legion")
        self.assertIn(self.RECURRING_PARAGRAPH, methodology)
        self.assertNotIn("Activated draw engines", methodology)

    def test_methodology_names_both_draw_engine_kinds(self):
        # gathering-shadow has The One Ring and Jace.
        methodology = self._methodology("gathering-shadow")
        self.assertIn(self.ACTIVATED_PARAGRAPH, methodology)
        self.assertIn(self.RECURRING_PARAGRAPH, methodology)


class TurnOneDrawTests(unittest.TestCase):
    """Turn 1 has a draw step (owner-approved 2026-11-23). The simulators
    model a four-player free-for-all Commander game, in which no player skips
    the draw step of their first turn (CR 103.8c). So the goldfish and every
    mana simulation draw a card on turn 1, and the hypergeometric curves
    count the opening seven plus one card a turn from turn 1."""

    # A made-up {9} sorcery: no fixture in this class reaches nine mana.
    FILLER = "Probe Filler"
    FILLER_CARD = {"type_line": "Sorcery", "mana_cost": "{9}", "cmc": 9.0,
                   "oracle_text": "", "colors": []}
    BASIC = {"W": "Plains", "U": "Island", "B": "Swamp", "R": "Mountain",
             "G": "Forest", "C": "Wastes"}
    TAPPED_FOREST = {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                     "oracle_text": "This land enters tapped.\n{T}: Add {G}.", "colors": []}

    def test_the_goldfish_plays_the_land_its_turn_1_draw_took(self):
        # simulate_goldfish_game with only the shuffle pinned: it deals the
        # library as given, and draws pop its end. The seven: three Probe
        # Tapped Forests (lands that enter tapped) and four Probe Nines, a
        # keep (three lands). Under them, on top of the library, a Forest.
        # The turn-1 draw takes the Forest and the land drop takes a land
        # usable this turn over a tapped one: one land, one mana on turn 1.
        # With a Probe Nine on top and the Forest under it (the control),
        # the one turn-1 draw takes the Probe Nine and turn 1 plays a tapped
        # land: one land, no mana. So would skipping the turn-1 draw or
        # drawing after the land drop; drawing two on turn 1 would reach the
        # Forest and read one mana.
        cards = dict(CARDS, **{"Probe Tapped Forest": self.TAPPED_FOREST})
        seven = ["Probe Tapped Forest"] * 3 + ["Probe Nine"] * 4
        turn_one = {}
        for top, under in (("Forest", "Probe Nine"), ("Probe Nine", "Forest")):
            order = ["Probe Nine"] * 90 + [under, top] + list(reversed(seven))
            decklist = sorted(order)
            context = exporter.build_goldfish_context(
                decklist, {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist]}, cards,
                "Probe Commander", ["G"], "synthetic-draw")

            def deal(library, order=order):
                library[:] = order

            with patch.object(exporter.random, "shuffle", deal):
                by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
            turn_one[top] = (by_turn[1]["lands"], by_turn[1]["availableMana"])
        self.assertEqual(turn_one, {"Forest": (1, 1), "Probe Nine": (1, 0)})

    def test_the_goldfish_methodology_states_the_turn_1_draw(self):
        decklist = ["Island"] * 99
        with patch.object(exporter, "GOLDFISH_GAMES", 16), \
                patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data={"decklist": []}, metadata=CARDS,
                commander_name="The Ur-Dragon", commander_colors=["U"],
                deck_id="synthetic-draw")
        self.assertIn(
            "16-game solitaire heuristic. Every turn draws a card, turn 1 included: the "
            "simulation models a four-player free-for-all Commander game, in which no player "
            "skips the draw step of their first turn (CR 103.8c). Sequencing:",
            goldfish["methodology"])

    def test_cards_seen_are_the_opening_seven_and_one_a_turn_from_turn_1(self):
        self.assertEqual([exporter.cards_seen_by_turn(turn) for turn in range(1, 11)],
                         [8, 9, 10, 11, 12, 13, 14, 15, 16, 17])
        # The whole 99 is seen by turn 92, and never more than 99.
        self.assertEqual([exporter.cards_seen_by_turn(turn) for turn in (91, 92, 93)],
                         [98, 99, 99])

    def test_one_card_is_seen_by_turn_1_eight_times_in_99(self):
        # One copy in 99 cards is among the first n with probability n / 99;
        # n = 7 + turn: 8/99 = 8.1%, ..., 15/99 = 15.2%, ..., 17/99 = 17.2%.
        self.assertEqual(
            exporter.compute_probability_curve([self.FILLER]),
            {"1": 8.1, "2": 9.1, "3": 10.1, "4": 11.1, "5": 12.1,
             "6": 13.1, "7": 14.1, "8": 15.2, "9": 16.2, "10": 17.2})

    @staticmethod
    def _rock_cost(rock: dict) -> int:
        """A ROCK_DEFS entry's mana value (cmc in every fleet module since
        armory-protocol's, which named it cast_generic, left with that deck)."""
        return rock["cmc"]

    def test_every_mana_simulation_plays_the_land_its_turn_1_draw_took(self):
        # Each deck's mana simulation through run_simulation, one game with
        # the shuffle pinned (library order = list order; draws pop the end).
        # Opening seven: two copies of the deck's dearest rock (two mana
        # sources: the hand is kept) and five fillers, no land. On top of the
        # library: the deck's first-colour basic. The turn-1 draw takes it,
        # the land drop plays it, and a rock of mana value 2 or more cannot be
        # cast from one land: one mana on turn 1. zada-hedron-grinder's only
        # rock is Sol Ring ({1}): the land casts one (its rock loop tries each
        # rock once) and that simulation counts untapped lands and rocks on
        # the battlefield: 1 + 2 = 3. With a filler on top and the basic under
        # it (the control), the one turn-1 draw takes the filler and turn 1
        # has no land: 0. Skipping the turn-1 draw, drawing it after the land
        # drop or drawing two on turn 2 would leave turn 1 at 0 too; drawing
        # two on turn 1 would reach the basic in the control.
        root = Path(__file__).resolve().parent.parent
        colors = {deck["id"]: deck["colors"] for deck in json.loads(
            (root / "data" / "index.json").read_text())["commanders"]}
        self.assertTrue(exporter.DECKS)
        for deck_id, _name, _export in exporter.DECKS:
            with self.subTest(deck=deck_id):
                module = importlib.import_module(
                    "mana_simulation_" + deck_id.replace("-", "_"))
                rock = max(sorted(module.ROCK_DEFS),
                           key=lambda name: self._rock_cost(module.ROCK_DEFS[name]))
                cost = self._rock_cost(module.ROCK_DEFS[rock])
                land = self.BASIC[colors[deck_id][0]]
                metadata = {land: CARDS[land], self.FILLER: self.FILLER_CARD,
                            rock: {"type_line": "Artifact", "mana_cost": "{%d}" % cost,
                                   "cmc": float(cost), "oracle_text": "", "colors": []}}
                turn_one = {}
                for top, under in ((land, self.FILLER), (self.FILLER, land)):
                    decklist = ([self.FILLER] * 19 + [under, top] + [self.FILLER] * 5
                                + [rock] * 2)
                    args = (decklist, metadata)
                    if deck_id == "hidden-legion":
                        args += (set(), set(), set())  # no changelings, Dragons or Elves
                    if deck_id == "titan-convergence":  # run_simulation rebinds it
                        self.addCleanup(setattr, module, "_land_set", module._land_set)
                    with patch("random.shuffle"):
                        stats = module.run_simulation(*args, num_games=1)
                    turn_one[top] = stats["mana_by_turn"][1]
                expected = [3] if deck_id == "zada-hedron-grinder" else [1]
                self.assertEqual(turn_one, {land: expected, self.FILLER: [0]})


class ManaSimMulliganBottomTests(unittest.TestCase):
    """Where the card a paid mulligan bottoms goes in each mana simulation:
    the bottom of the library, index 0 (owner-approved 2026-11-23), the
    position the goldfish has used since 92254668. Ordinary draws pop the
    other end, so they reach it last if it is still in the library; a land
    search can take a bottomed land out earlier. The choice among a module's
    own candidates (highest mana value first) is tested here too: every card
    in the kept seven is a candidate and the {9} sorcery goes.
    ManaSimPaidMulliganCountTests tests what is chosen once a hand runs out
    of the module's own candidates."""

    BASIC = TurnOneDrawTests.BASIC
    # Made up: a sorcery with no mana cost (mana value 0), which no mana
    # simulation counts as castable, and a {9} sorcery, castable with nine
    # lands.
    BLANK = "Probe Blank"
    BLANK_CARD = {"type_line": "Sorcery", "mana_cost": "", "cmc": 0.0,
                  "oracle_text": "", "colors": []}
    NINE = "Probe Nine Sorcery"
    NINE_CARD = {"type_line": "Sorcery", "mana_cost": "{9}", "cmc": 9.0,
                 "oracle_text": "", "colors": []}

    def test_every_mana_simulation_draws_the_bottomed_card_last(self):
        # Each deck's mana simulation through run_simulation, one game with
        # the shuffle pinned (library order = list order; draws pop the end).
        # The deck: nine of its first-colour basic under a seven of six
        # Probe Blanks and the {9} sorcery. The seven has no mana source, so
        # it is mulliganed twice (the pinned shuffle deals it again each
        # time) and kept on the paid mulligan, which bottoms the most
        # expensive spell: the {9} sorcery, under the nine basics. The
        # library is then ten cards and the game draws one a turn from turn
        # 1: the basics on turns 1-9 (one land a turn, one mana each), the
        # {9} sorcery on turn 10, the last card. Mana on turns 1-10: 1, 2,
        # ..., 9, 9. Castable spells: none on turns 1-9 (the Blanks never
        # count, and the sorcery is still in the library on turn 9, the
        # first turn with nine mana), the sorcery on turn 10.
        # On the top of the library instead it would be drawn on turn 1:
        # mana 0, 1, ..., 9. Lost instead of bottomed, turn 10 would have
        # nothing castable; kept in hand as well, turn 9 would.
        root = Path(__file__).resolve().parent.parent
        colors = {deck["id"]: deck["colors"] for deck in json.loads(
            (root / "data" / "index.json").read_text())["commanders"]}
        self.assertTrue(exporter.DECKS)
        for deck_id, _name, _export in exporter.DECKS:
            with self.subTest(deck=deck_id):
                module = importlib.import_module(
                    "mana_simulation_" + deck_id.replace("-", "_"))
                land = self.BASIC[colors[deck_id][0]]
                metadata = {land: CARDS[land], self.BLANK: self.BLANK_CARD,
                            self.NINE: self.NINE_CARD}
                args = ([land] * 9 + [self.NINE] + [self.BLANK] * 6, metadata)
                if deck_id == "hidden-legion":
                    args += (set(), set(), set())  # no changelings, Dragons or Elves
                if deck_id == "titan-convergence":  # run_simulation rebinds it
                    self.addCleanup(setattr, module, "_land_set", module._land_set)
                with patch("random.shuffle"):
                    stats = module.run_simulation(*args, num_games=1)
                self.assertEqual(
                    (dict(stats["mulligan_attempts"]),
                     [stats["mana_by_turn"][turn] for turn in range(1, 11)],
                     [stats["castable_spell_by_turn"][turn] for turn in range(1, 11)]),
                    ({2: 1}, [[1], [2], [3], [4], [5], [6], [7], [8], [9], [9]],
                     [0, 0, 0, 0, 0, 0, 0, 0, 0, 1]))


class ManaSimPaidMulliganCountTests(unittest.TestCase):
    """A hand kept after a paid mulligan always puts a card on the bottom
    (London mulligan; owner-approved 2026-11-24), also when every card in it
    is a land or a mana source. Each module first bottoms its own candidates
    (unchanged). When they run out, as the goldfish does: a hand of five or
    more lands bottoms its lands first, the one the module's land drop ranks
    lowest on an empty battlefield first, then its mana sources; any other
    hand bottoms a mana source (highest mana value first) before a land.

    Each fixture deals three sevens through a scripted shuffle (one deal per
    GameState): two sevens of Probe Blanks, which hold no mana source and are
    mulliganed, then the seven under test, kept on the paid mulligan."""

    BASIC = TurnOneDrawTests.BASIC
    BLANK = ManaSimMulliganBottomTests.BLANK
    BLANK_CARD = ManaSimMulliganBottomTests.BLANK_CARD
    SOL_RING = {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0,
                "oracle_text": "{T}: Add {C}{C}.", "colors": []}

    @staticmethod
    def _deals(*sevens_over_rest):
        """A random.shuffle stand-in dealing each (seven, under) in turn: the
        library becomes `under` with `seven` on top (draws pop the end)."""
        deals = iter(sevens_over_rest)

        def shuffle(library):
            try:
                seven, under = next(deals)
            except StopIteration:
                raise AssertionError(
                    f"the module asked for deal {len(sevens_over_rest) + 1}; "
                    f"the fixture scripts {len(sevens_over_rest)}") from None
            library[:] = list(under) + list(reversed(seven))

        return shuffle

    def _titan_run(self, module, decklist, metadata, deals):
        """titan-convergence's run_simulation (its mulligan is inside it), one
        game; the module-level _land_set it rebinds is restored afterwards."""
        self.addCleanup(setattr, module, "_land_set", module._land_set)
        with patch("random.shuffle", deals):
            return module.run_simulation(decklist, metadata, num_games=1)

    @staticmethod
    def _bad(decklist, blanks):
        """The mulliganed deal: seven Blanks over the rest of `decklist`."""
        rest = list(decklist)
        for card in blanks:
            rest.remove(card)
        return blanks, rest

    def _setup(self, deck_id):
        root = Path(__file__).resolve().parent.parent
        colors = {deck["id"]: deck["colors"] for deck in json.loads(
            (root / "data" / "index.json").read_text())["commanders"]}
        module = importlib.import_module("mana_simulation_" + deck_id.replace("-", "_"))
        land = self.BASIC[colors[deck_id][0]]
        rock = max(sorted(module.ROCK_DEFS),
                   key=lambda name: TurnOneDrawTests._rock_cost(module.ROCK_DEFS[name]))
        cost = TurnOneDrawTests._rock_cost(module.ROCK_DEFS[rock])
        metadata = {land: CARDS[land], self.BLANK: self.BLANK_CARD,
                    rock: {"type_line": "Artifact", "mana_cost": "{%d}" % cost,
                           "cmc": float(cost), "oracle_text": "", "colors": []}}
        extra = (set(), set(), set()) if deck_id == "hidden-legion" else ()
        return module, land, rock, metadata, extra

    def test_every_mana_simulation_bottoms_a_land_from_a_seven_of_lands(self):
        # run_simulation, one game. The kept seven: seven of the deck's
        # first-colour basic, over nine Probe Blanks. One basic goes to the
        # bottom: six lands in the kept hand, played on turns 1-6 (one mana
        # each); turns 1-9 draw the Blanks and turn 10 draws the bottomed
        # basic, the seventh land. Mana on turns 1-10: 1, ..., 6, 6, 6, 6, 7.
        # Kept with seven cards the hand would hold seven lands and turn 7
        # seven mana.
        self.assertTrue(exporter.DECKS)
        for deck_id, _name, _export in exporter.DECKS:
            with self.subTest(deck=deck_id):
                module, land, _rock, metadata, extra = self._setup(deck_id)
                blanks = [self.BLANK] * 7
                deals = self._deals((blanks, [land] * 7 + [self.BLANK] * 2),
                                    (blanks, [land] * 7 + [self.BLANK] * 2),
                                    ([land] * 7, [self.BLANK] * 9))
                if deck_id == "titan-convergence":
                    self.addCleanup(setattr, module, "_land_set", module._land_set)
                with patch("random.shuffle", deals):
                    stats = module.run_simulation([land] * 7 + [self.BLANK] * 9, metadata,
                                                  *extra, num_games=1)
                self.assertEqual(
                    (dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"]),
                     [stats["mana_by_turn"][turn] for turn in range(1, 11)]),
                    ({2: 1}, {6: 1}, [[1], [2], [3], [4], [5], [6], [6], [6], [6], [7]]))

    def test_every_mana_simulation_bottoms_from_a_seven_of_lands_and_sources(self):
        # Four kept sevens, each over nine Probe Blanks, of the deck's first-
        # colour basic and its dearest rock: seven rocks; one basic and six
        # rocks; four basics and three rocks; five basics and two rocks. The
        # first three hands hold fewer than five lands, so a rock goes to the
        # bottom and every basic is kept; the five-land hand bottoms a basic.
        # Seen through commander_mulligan's state: six cards in hand and the
        # bottomed card at index 0 of the library, the end ordinary draws
        # reach last.
        self.assertTrue(exporter.DECKS)
        for deck_id, _name, _export in exporter.DECKS:
            if deck_id == "titan-convergence":
                continue  # its mulligan is inside run_simulation: the next test
            for label, shape, bottomed in (("sources", (0, 7), "rock"),
                                           ("one land", (1, 6), "rock"),
                                           ("four lands", (4, 3), "rock"),
                                           ("five lands", (5, 2), "land")):
                with self.subTest(deck=deck_id, seven=label):
                    module, land, rock, metadata, extra = self._setup(deck_id)
                    seven = [land] * shape[0] + [rock] * shape[1]
                    decklist = seven + [self.BLANK] * 9
                    bad = self._bad(decklist, [self.BLANK] * 7)
                    deals = self._deals(bad, bad, (seven, [self.BLANK] * 9))
                    with patch("random.shuffle", deals):
                        state = module.commander_mulligan(decklist, metadata, {land}, *extra)
                    card = rock if bottomed == "rock" else land
                    kept = list(seven)
                    kept.remove(card)
                    self.assertEqual(
                        (state.mulligan_attempt, sorted(state.hand), state.library[0],
                         len(state.library)),
                        (2, sorted(kept), card, 10))

    def test_titan_convergence_bottoms_from_a_seven_of_lands_and_sources(self):
        # titan-convergence mulligans inside run_simulation, so its kept
        # hand's counts and the game's mana are the observable. Wastes (one
        # mana) and Sol Ring ({1}: "{T}: Add {C}{C}", cast as soon as one mana
        # is free, its mana usable at once); the rest of the deck Probe
        # Blanks. The bottomed card is the library's last card, drawn on turn
        # 10.
        #  - Seven Sol Rings, a Wastes on top of eight Blanks: a Sol Ring goes
        #    to the bottom (6 sources, no land). Turn 1 draws the Wastes and
        #    casts the six: 1 + 6 x 2 = 13 a turn; turn 10 draws and casts the
        #    seventh: 15.
        #  - Six Sol Rings and a Wastes over nine Blanks: a Sol Ring goes (6
        #    sources, 1 land). Turn 1 plays the Wastes and casts five: 11;
        #    turn 10: 13.
        #  - Four Wastes and three Sol Rings over nine Blanks: four lands are
        #    fewer than five, so a Sol Ring goes (6 sources, 4 lands). Turn 1:
        #    Wastes and both Sol Rings, 1 + 4 = 5; one more Wastes a turn to 8
        #    on turn 4; turn 10 draws and casts the third Sol Ring: 10.
        #  - Five Wastes and two Sol Rings over nine Blanks: a Wastes goes (6
        #    sources, 4 lands). Turn 1: Wastes and both Sol Rings, 1 + 4 = 5;
        #    one more Wastes a turn to 8 on turn 4; turn 10 draws the fifth: 9.
        # On top instead, the Sol Ring would come back on turn 1 (the first
        # case: no land, 0 mana); dropped, turn 10 would add nothing.
        module = importlib.import_module("mana_simulation_titan_convergence")
        metadata = {"Wastes": CARDS["Wastes"], "Sol Ring": self.SOL_RING,
                    self.BLANK: self.BLANK_CARD}
        cases = (
            ("sources", ["Sol Ring"] * 7, [self.BLANK] * 8 + ["Wastes"],
             {6: 1}, {0: 1}, [13] * 9 + [15]),
            ("one land", ["Sol Ring"] * 6 + ["Wastes"], [self.BLANK] * 9,
             {6: 1}, {1: 1}, [11] * 9 + [13]),
            ("four lands", ["Wastes"] * 4 + ["Sol Ring"] * 3, [self.BLANK] * 9,
             {6: 1}, {4: 1}, [5, 6, 7, 8, 8, 8, 8, 8, 8, 10]),
            ("five lands", ["Wastes"] * 5 + ["Sol Ring"] * 2, [self.BLANK] * 9,
             {6: 1}, {4: 1}, [5, 6, 7, 8, 8, 8, 8, 8, 8, 9]),
        )
        for label, seven, under, sources, lands, mana in cases:
            with self.subTest(seven=label):
                decklist = seven + under
                bad = self._bad(decklist, [self.BLANK] * 7)
                stats = self._titan_run(module, decklist, metadata,
                                        self._deals(bad, bad, (seven, under)))
                self.assertEqual(
                    (dict(stats["mulligan_attempts"]), dict(stats["hand_source_counts"]),
                     dict(stats["hand_land_counts"]),
                     [stats["mana_by_turn"][turn][0] for turn in range(1, 11)]),
                    ({2: 1}, sources, lands, mana))

    # (deck, kept seven of distinct lands, the land bottomed). Every hand is
    # seven lands, so the land the module's land drop ranks lowest on turn
    # 1's empty battlefield goes; each fixture's comment gives that ranking.
    LAND_SEVENS = (
        # hidden-legion scores 10 untapped or 0 tapped, plus 2 a colour the
        # land adds, 5 for a fetch land, and 3 for each of four named lands
        # (Command Tower, Reflecting Pool, Mana Confluence, City of Brass). Two
        # lands enter tapped: Indatha Triome (white, black, green) 0 + 6 = 6
        # and Path of Ancestry (all five colours, not one of the four) 0 + 10 =
        # 10, so the Triome ranks lowest on colours. Forest 12, Overgrown Tomb
        # 14, Flooded Strand 15, Mana Confluence and Command Tower 10 + 10 + 3
        # = 23.
        ("hidden-legion",
         ["Mana Confluence", "Forest", "Command Tower", "Indatha Triome", "Overgrown Tomb",
          "Path of Ancestry", "Flooded Strand"], "Indatha Triome"),
    )

    def test_a_seven_of_lands_bottoms_the_land_the_land_drop_ranks_lowest(self):
        # Through commander_mulligan's state, over nine Probe Blanks.
        land_card = {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                     "oracle_text": "", "colors": []}
        for deck_id, seven, bottomed in self.LAND_SEVENS:
            with self.subTest(deck=deck_id):
                module = importlib.import_module("mana_simulation_" + deck_id.replace("-", "_"))
                metadata = dict({name: land_card for name in seven},
                                **{self.BLANK: self.BLANK_CARD})
                extra = (set(), set(), set()) if deck_id == "hidden-legion" else ()
                decklist = seven + [self.BLANK] * 9
                bad = self._bad(decklist, [self.BLANK] * 7)
                with patch("random.shuffle", self._deals(bad, bad, (seven, [self.BLANK] * 9))):
                    state = module.commander_mulligan(decklist, metadata, set(seven), *extra)
                kept = list(seven)
                kept.remove(bottomed)
                self.assertEqual((sorted(state.hand), state.library[0]),
                                 (sorted(kept), bottomed))

    def test_the_dearest_mana_source_goes_first(self):
        # eternal-harvest. The three mana sources come from a hand of its
        # seeded run: Llanowar Elves ({G}, mana value 1), Birds of Paradise
        # ({G}, 1) and The Soul Stone ({1}{B}, 2); the four lands are
        # stand-ins from its decklist (the seeded hand's were Darkbore
        # Pathway, Forest, Turbulent Fen and Twilight Mire). The module counts
        # all three as mana sources (its dorks and rocks), so none is its own
        # candidate; four lands are fewer than five, so a source goes, the
        # highest mana value first: The Soul Stone. It sits between the other
        # two in hand order, so taking the first or the last source in hand
        # fails. Seen through commander_mulligan's state, over nine Blanks.
        module = importlib.import_module("mana_simulation_eternal_harvest")
        lands = ["Forest", "Swamp", "Command Tower", "High Market"]
        sources = ["Llanowar Elves", "The Soul Stone", "Birds of Paradise"]
        metadata = dict({name: CARDS[name] for name in lands + sources},
                        **{self.BLANK: self.BLANK_CARD})
        seven = lands + sources
        decklist = seven + [self.BLANK] * 9
        bad = self._bad(decklist, [self.BLANK] * 7)
        with patch("random.shuffle", self._deals(bad, bad, (seven, [self.BLANK] * 9))):
            state = module.commander_mulligan(decklist, metadata, set(lands))
        self.assertEqual((sorted(state.hand), state.library[0]),
                         (sorted(lands + ["Llanowar Elves", "Birds of Paradise"]), "The Soul Stone"))

    def test_titan_convergence_bottoms_the_land_its_land_drop_ranks_lowest(self):
        # Seven lands over ten Probe Blanks (the bottomed land is never
        # drawn): Scorched Ruins, Eye of Ugin, Urza's Mine and four Wastes.
        # On turn 1's empty battlefield titan-convergence's land drop scores
        # Scorched Ruins -1 (it enters only by sacrificing two untapped
        # lands, and none are out), Eye of Ugin 0 (it adds no mana), Urza's
        # Mine and Wastes 3 (one mana each without Tron). Scorched Ruins goes,
        # though it taps for four; the fallback this replaced, which ranked lands
        # by the mana they add on an empty battlefield, bottomed Eye of Ugin
        # (no mana) and kept Scorched Ruins, Urza's Mine and the four Wastes.
        # Kept: four Wastes played on turns 1-4 (they beat Urza's Mine
        # on the name tie-break), Urza's Mine on turn 5, Eye of Ugin on turn 6:
        # 1, 2, 3, 4, 5, 5, 5, 5, 5, 5.
        module = importlib.import_module("mana_simulation_titan_convergence")
        land_card = {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                     "oracle_text": "", "colors": []}
        seven = ["Scorched Ruins", "Eye of Ugin", "Urza's Mine"] + ["Wastes"] * 4
        metadata = dict({name: land_card for name in seven}, **{self.BLANK: self.BLANK_CARD})
        decklist = seven + [self.BLANK] * 10
        bad = self._bad(decklist, [self.BLANK] * 7)
        stats = self._titan_run(module, decklist, metadata,
                                self._deals(bad, bad, (seven, [self.BLANK] * 10)))
        self.assertEqual(
            (dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"]),
             [stats["mana_by_turn"][turn][0] for turn in range(1, 11)]),
            ({2: 1}, {6: 1}, [1, 2, 3, 4, 5, 5, 5, 5, 5, 5]))


class ManaSimGemstoneCavernsTests(unittest.TestCase):
    """Gemstone Caverns in titan-convergence's mana simulation (owner-approved
    2026-11-24). Its text: "If this card is in your opening hand and you're
    not the starting player, you may begin the game with Gemstone Caverns on
    the battlefield with a luck counter on it. If you do, exile a card from
    your hand." The simulation models a four-player free-for-all game, in
    which a player is not the starting player in three seats of four, so a
    kept hand holding the Caverns begins with it on the battlefield when
    random.random() is below 0.75 (the simulation always takes the "may"),
    and the module exiles the hand's non-land of highest mana value. The roll
    is made only for a kept hand holding the Caverns, once whatever its
    outcome, so both thresholds draw the same random numbers and only games
    with a roll in [0.5, 0.75) change."""

    BLANK = ManaSimMulliganBottomTests.BLANK
    BLANK_CARD = ManaSimMulliganBottomTests.BLANK_CARD
    # As data/card-metadata.json held it on 2026-11-24.
    GEMSTONE_CAVERNS = {
        "type_line": "Legendary Land", "mana_cost": "", "cmc": 0.0, "colors": [],
        "oracle_text": "If this card is in your opening hand and you're not the starting "
                       "player, you may begin the game with Gemstone Caverns on the "
                       "battlefield with a luck counter on it. If you do, exile a card from "
                       "your hand.\n{T}: Add {C}. If Gemstone Caverns has a luck counter on "
                       "it, instead add one mana of any color."}

    def test_the_caverns_begin_on_the_battlefield_three_times_in_four(self):
        # run_simulation, one game a case, the shuffle and the roll scripted.
        # Probe Two is a {2} creature with no text (mana value 2), which the
        # module counts as a castable spell once two mana are out; Probe
        # Blanks have no mana cost (mana value 0) and never count. The kept
        # seven: Gemstone Caverns, Wastes, Probe Two and four Blanks, over ten
        # Blanks. Two lands are two mana sources, so the first seven is kept
        # (no mulligan, nothing bottomed); the hand's counts are taken before
        # the Caverns leave it: 2 lands, 2 sources.
        #  - A roll below 0.75 (0.0, 0.5, 0.7 and 0.7499999999999999, the
        #    largest float under 0.75): the Caverns begin on the battlefield
        #    and Probe Two (mana value 2, the Blanks 0) is exiled. Turn 1
        #    draws a Blank and plays the Wastes: two lands at one mana each
        #    (the module counts the Caverns' mana of any colour as one), 2 a
        #    turn on turns 1-10, the draws all Blanks. Nothing castable on any
        #    turn: Probe Two is gone.
        #  - A roll of 0.75 or more (0.75, 0.9): the Caverns stay in hand.
        #    Turn 1 plays one of the two lands (1 mana), turn 2 the other (2
        #    a turn from then on). Probe Two is castable from turn 2.
        #  - No Caverns in the seven (it holds a second Wastes in their
        #    place): no roll is made. The deck still holds a Caverns, at the
        #    bottom of the library under the ten Blanks (draws pop the end),
        #    which the ten turns' draws never reach, so a guard that read the
        #    decklist instead of the hand would roll. The game is the one the
        #    Caverns left in hand play: 1 mana, then 2; Probe Two castable
        #    from turn 2.
        # The 50% threshold this replaced (a roll below 0.5) left the Caverns
        # in hand at 0.5, 0.7 and just under 0.75; a threshold of 0.74 at just
        # under 0.75. Begun on the battlefield without the exile, Probe Two
        # would be castable from turn 1; exiling a Blank instead would leave
        # it castable too.
        module = importlib.import_module("mana_simulation_titan_convergence")
        self.addCleanup(setattr, module, "_land_set", module._land_set)  # run_simulation rebinds it
        metadata = {"Gemstone Caverns": self.GEMSTONE_CAVERNS, "Wastes": CARDS["Wastes"],
                    "Probe Two": CARDS["Probe Two"], self.BLANK: self.BLANK_CARD}
        with_caverns = ["Gemstone Caverns", "Wastes", "Probe Two"] + [self.BLANK] * 4
        without = ["Wastes", "Wastes", "Probe Two"] + [self.BLANK] * 4
        blanks = [self.BLANK] * 10
        caverns_at_bottom = ["Gemstone Caverns"] + blanks
        begun = ([2] * 10, [0] * 10)
        in_hand = ([1] + [2] * 9, [0] + [1] * 9)
        cases = (("0.0", with_caverns, blanks, 0.0, begun),
                 ("0.5", with_caverns, blanks, 0.5, begun),
                 ("0.7", with_caverns, blanks, 0.7, begun),
                 ("largest float under 0.75", with_caverns, blanks, math.nextafter(0.75, 0.0), begun),
                 ("0.75", with_caverns, blanks, 0.75, in_hand),
                 ("0.9", with_caverns, blanks, 0.9, in_hand),
                 ("no Caverns", without, caverns_at_bottom, 0.0, in_hand))
        for label, seven, under, value, (mana, castable) in cases:
            with self.subTest(roll=label):
                with patch("random.shuffle", ManaSimPaidMulliganCountTests._deals((seven, under))), \
                        patch("random.random", return_value=value) as roll:
                    stats = module.run_simulation(seven + under, metadata, num_games=1)
                if "Gemstone Caverns" in seven:
                    roll.assert_called_once_with()
                else:
                    roll.assert_not_called()
                self.assertEqual(
                    (dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"]),
                     dict(stats["hand_source_counts"]),
                     [stats["mana_by_turn"][turn][0] for turn in range(1, 11)],
                     [stats["castable_spell_by_turn"][turn] for turn in range(1, 11)]),
                    ({0: 1}, {2: 1}, {2: 1}, mana, castable))


class XSpellGoldfishTests(unittest.TestCase):
    """X spells through the goldfish turn loop (owner-approved 2026-11-18).

    One simulate_goldfish_game run per case with the opening fixed instead of
    shuffled, as in DrawEngineGoldfishTests; card data from CARDS. Unless a
    case says otherwise the commander is The Ur-Dragon, which the lands here
    can never cast, the deck has no engine config and every land enters
    untapped. library.pop() draws from the end, so `_library_with(card, turn)`
    puts `card` where the draw step of `turn` finds it. Combat: a creature
    scores min(8, mana value) plus one for a listed keyword ("Flying"; the
    lower-case "trample" of Primordial Hydra and Stonecoil Serpent is not
    one), from the turn after it is cast.
    """

    def _run(self, hand, library, commander="The Ur-Dragon", colors=("G", "U"),
             deck_id="synthetic-x", threats=()):
        """One pinned game: (by_turn, library size at each land choice and
        after turn 10). `threats` go in a guide category, which makes them
        threats as a deck's categories do."""
        decklist = hand + library
        deck_data = {"decklist": [], "guideContent": {"deckCategories": [
            {"name": "Big Creatures", "cards": list(threats)}]}}
        context = exporter.build_goldfish_context(
            decklist, deck_data, CARDS, commander, list(colors), deck_id)
        sizes = []
        choose_land = exporter.choose_land_to_play

        def record_then_choose(*args, **kwargs):
            sizes.append(len(library))
            return choose_land(*args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          return_value=(library, hand)), \
                patch.object(exporter, "choose_land_to_play",
                             side_effect=record_then_choose):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn, sizes + [len(library)]

    @staticmethod
    def _library_with(card, turn, land):
        """92 cards: `card` is drawn on `turn` (1-10; one draw step a turn
        from turn 1), lands everywhere else."""
        return [land] * (92 - turn) + [card] + [land] * (turn - 1)

    @staticmethod
    def _damage(by_turn):
        return [by_turn[turn]["cumulativeDamage"] for turn in range(1, 11)]

    def test_an_x_spell_below_x_one_stays_in_hand(self):
        # Forests only. Turn 2's {G}{G} pays the pips but leaves X = 0, so the
        # Hydra stays in hand; turn 3 casts it with X = 1: combat and impact
        # (a threat's impact is max(2, min(8, mana value)), nothing else on
        # this card adds to it) read mana value 2 + 1 = 3.
        by_turn, _ = self._run(["Primordial Hydra"] + ["Forest"] * 6,
                               ["Forest"] * 92, threats=["Primordial Hydra"])
        self.assertEqual(self._damage(by_turn), [0, 0, 0, 3, 6, 9, 12, 15, 18, 21])
        self.assertEqual(by_turn[3]["pressure"], 3)

    def test_x_is_the_mana_left_where_the_spell_sits_in_the_cast_order(self):
        # Turn 3 draws Stonecoil Serpent with three Forests out. Neither is a
        # threat here (mana value below 3, no category); both sort as
        # permanents of impact 0 and the Hydra (mana value 2) goes first: it
        # takes all three Forests (X = 1, combat 3) and leaves the Serpent
        # X = 0, so it waits for turn 4 and four Forests (X = 4, combat 4).
        # Damage: Hydra from turn 4, Serpent from turn 5.
        by_turn, _ = self._run(["Primordial Hydra"] + ["Forest"] * 6,
                               self._library_with("Stonecoil Serpent", 3, "Forest"))
        self.assertEqual(self._damage(by_turn), [0, 0, 0, 3, 10, 17, 24, 31, 38, 45])

    def test_pips_need_their_colour_and_x_takes_any_source(self):
        # Hand lands: two Forests and four Islands; the library holds only
        # Zero Trinkets ({0}, no combat), so the hand's six lands are all the
        # lands. Land choice: Island turn 1 (a tie broken by name), Forest
        # turn 2 (new colour), Islands turns 3-5, the second Forest turn 6.
        # The {G}{G} is payable only on turn 6, and X takes the four Islands:
        # X = 4, combat min(8, 2 + 4) = 6 from turn 7.
        by_turn, _ = self._run(
            ["Primordial Hydra", "Forest", "Forest", "Island", "Island",
             "Island", "Island"],
            ["Zero Trinket"] * 92)
        self.assertEqual(self._damage(by_turn), [0, 0, 0, 0, 0, 0, 6, 12, 18, 24])

    def test_xx_costs_two_per_x_and_mathemagics_draws_two_to_the_x(self):
        # Mathemagics ({X}{X}{U}{U}) is drawn on turn 8 with eight Islands:
        # X = (8 - 2) / 2 = 3, so it draws 2^3 = 8. Each turn's draw step
        # takes one card from turn 1. The first of the eight is Stonecoil
        # Serpent ({X}): Mathemagics paid 2 + 2 x 3 = 8, all eight Islands, so
        # the Serpent gets X = 0 and waits for turn 9, where nine Islands make
        # X = 9 (combat min(8, 9) = 8, from turn 10).
        library = ["Island"] * 83 + ["Stonecoil Serpent", "Mathemagics"] + ["Island"] * 7
        by_turn, sizes = self._run(["Island"] * 7, library, colors=("U",))
        self.assertEqual(sizes, [91, 90, 89, 88, 87, 86, 85, 84, 75, 74, 74])
        self.assertEqual(self._damage(by_turn), [0] * 9 + [8])

    # (card, turn it is drawn and cast with that many Command Towers,
    #  commander, library size at each land choice and after turn 10).
    # Command Tower taps for either colour. The library holds 92 and the draw
    # step takes one card a turn from turn 1 (91 at turn 1, 82 at turn 10);
    # the spell's N cards leave it after its turn's land choice, so each
    # later reading is N lower.
    DRAW_CASES = [
        # {X}{G}{U} with five lands: X = 3, "Draw X cards.": 3 cards.
        ("Mind into Matter", 5, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 83, 82, 81, 80, 79, 79]),
        # {X}{U}{U}, five lands: X = 3, "Draw X cards, then discard a card.": 3.
        ("Pull from Tomorrow", 5, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 83, 82, 81, 80, 79, 79]),
        # {X}{U}{U}{U}{U}, six lands: X = 2, "Draw X cards.": 2.
        ("Transcendent Message", 6, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 86, 83, 82, 81, 80, 80]),
        # {X}{G}{U}, seven lands: X = 5, "draw half X cards. Round down": 2.
        ("Hydroid Krasis", 7, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 86, 85, 82, 81, 80, 80]),
        # {X}{U}{U}, seven lands: X = 5, "draw half X cards, rounded down": 2.
        ("Wan Shi Tong, Librarian", 7, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 86, 85, 82, 81, 80, 80]),
        # {X}{U}{U}{U}, six lands: X = 3, plus one per commander cast; The
        # Ur-Dragon is never cast here: 3.
        ("Commander's Insight", 6, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 86, 82, 81, 80, 79, 79]),
        # Probe Commander ({5}) is cast on turn 5, so X = 3 plus one: 4.
        ("Commander's Insight", 6, "Probe Commander",
         [91, 90, 89, 88, 87, 86, 81, 80, 79, 78, 78]),
        # {X}{G}, five lands: X = 4, below "If X is 5 or more, you draw": 0.
        ("Kinetic Ooze", 5, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 86, 85, 84, 83, 82, 82]),
        # Six lands: X = 5: 1.
        ("Kinetic Ooze", 6, "The Ur-Dragon",
         [91, 90, 89, 88, 87, 86, 84, 83, 82, 81, 81]),
    ]

    def test_draw_spells_draw_at_the_paid_x(self):
        for card, turn, commander, expected in self.DRAW_CASES:
            with self.subTest(card=card, turn=turn, commander=commander):
                _, sizes = self._run(
                    ["Command Tower"] * 7,
                    self._library_with(card, turn, "Command Tower"),
                    commander=commander)
                self.assertEqual(sizes, expected)

    def test_creature_combat_is_capped_at_eight_plus_the_keyword(self):
        # Hydroid Krasis drawn on turn 9 with nine Command Towers: X = 7,
        # mana value 2 + 7 = 9, capped at 8, plus one for Flying = 9 on turn 10.
        by_turn, _ = self._run(["Command Tower"] * 7,
                               self._library_with("Hydroid Krasis", 9, "Command Tower"))
        self.assertEqual(self._damage(by_turn), [0] * 9 + [9])

    def test_amass_x_spells_amass_the_x_paid(self):
        # gathering-shadow's amass engine; the commander is never cast, so no
        # opponent-cast amass. Summons of Saruman ({X}{U}{R}) on turn 5 with
        # five towers: X = 3. Assault on Osgiliath ({X}{R}{R}{R}) on turn 6
        # with six: X = 3. The Army attacks for 3 from the next turn.
        for card, turn, damage in (
                ("Summons of Saruman", 5, [0, 0, 0, 0, 0, 3, 6, 9, 12, 15]),
                ("Assault on Osgiliath", 6, [0, 0, 0, 0, 0, 0, 3, 6, 9, 12])):
            with self.subTest(card=card):
                by_turn, _ = self._run(
                    ["Command Tower"] * 7,
                    self._library_with(card, turn, "Command Tower"),
                    colors=("U", "R"), deck_id="gathering-shadow")
                self.assertEqual(self._damage(by_turn), damage)

    def test_saruman_amasses_the_mana_value_with_x(self):
        # Saruman, the White Hand ({1}{U}{B}{R}, combat 4) is cast on turn 4.
        # Summons of Saruman is drawn on turn 6 with six towers: X = 4. It
        # amasses 4, and Saruman's trigger amasses its mana value on the
        # stack, 2 + 4 = 6: an Army of 10 that attacks from turn 7.
        # Damage: 4 on turns 5-6, then 4 + 10 a turn.
        by_turn, _ = self._run(
            ["Saruman, the White Hand"] + ["Command Tower"] * 6,
            self._library_with("Summons of Saruman", 6, "Command Tower"),
            colors=("U", "B", "R"), deck_id="gathering-shadow")
        self.assertEqual(self._damage(by_turn), [0, 0, 0, 0, 4, 8, 22, 36, 50, 64])

    # Springleaf Parade's text grants "{T}: Add" to creature tokens, which
    # would read as a mana source; as an X spell it is none.

    def _parade_game(self):
        """(by_turn, [(turn, card, total mana paid) for each resolution]).

        Springleaf Parade is drawn on turn 5 with five Forests and Probe
        Commander ({5}) in the command zone. Turn 5 casts the commander and
        leaves no mana; turn 6 casts the Parade with six Forests: {G}{G} and
        X = 4, 6 mana in all."""
        casts = []
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts.append((turn, name, profile["manaCost"]["total"]))
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = self._run(
                ["Forest"] * 7, self._library_with("Springleaf Parade", 5, "Forest"),
                commander="Probe Commander", colors=("G",))
        return by_turn, casts

    def test_an_x_spell_with_a_mana_ability_does_not_sort_ahead_of_the_commander(self):
        # The commander is cast on turn 5 (combat 5 from turn 6) and the
        # Parade waits for turn 6. Sorted as ramp it would take the turn-5
        # mana as X = 3 and push the commander to turn 6.
        by_turn, _ = self._parade_game()
        self.assertEqual(self._damage(by_turn), [0, 0, 0, 0, 0, 5, 10, 15, 20, 25])

    def test_an_x_spell_with_a_mana_ability_is_not_a_ramp_permanent(self):
        # The Parade resolves once, on turn 6, for 6 mana, and is on the
        # battlefield from then on; the ramp count stays 0.
        by_turn, casts = self._parade_game()
        self.assertEqual(
            ([(turn, paid) for turn, name, paid in casts if name == "Springleaf Parade"],
             [by_turn[turn]["ramp"] for turn in range(1, 11)]),
            ([(6, 6)], [0] * 10))

    def test_an_x_spell_with_a_mana_ability_is_not_cheap_ramp_for_the_mulligan(self):
        # The mulligan rule: two lands and no cheap ramp (a mana source or
        # land-ramp spell of mana value 2 or less) is a mulligan. With Mind
        # Stone ({2}, "{T}: Add {C}.") as the third card the hand is kept;
        # with Springleaf Parade in its place it is not.
        hands = {
            "Mind Stone": ["Forest", "Forest", "Mind Stone"] + ["Zero Trinket"] * 4,
            "Springleaf Parade": ["Forest", "Forest", "Springleaf Parade"]
            + ["Zero Trinket"] * 4,
        }
        context = exporter.build_goldfish_context(
            hands["Mind Stone"] + hands["Springleaf Parade"], {"decklist": []},
            CARDS, "Probe Commander", ["G"], "synthetic-x")
        decisions = {card: exporter.should_goldfish_mulligan(hand, context["profiles"], context["handOnlyPieces"])
                     for card, hand in hands.items()}
        self.assertEqual(decisions, {"Mind Stone": False, "Springleaf Parade": True})

    def test_a_copy_of_an_x_spell_keeps_the_x_paid(self):
        # A tap_gate copy engine (one copy of each instant or sorcery while one
        # untapped creature remains; local config, as no fleet deck has one).
        # Probe Commander ({5}) is cast on turn 5 with five Command Towers.
        # Mind into Matter is drawn on turn 6: X = 6 - 2 = 4, so it draws 4
        # and its copy draws 4 more. One card per draw step from turn 1.
        with patch.dict(exporter.COMMANDER_COPY_ENGINE,
                        {"synthetic-copy": {"mode": "tap_gate", "tapCost": 1}}):
            _, sizes = self._run(
                ["Command Tower"] * 7,
                self._library_with("Mind into Matter", 6, "Command Tower"),
                commander="Probe Commander", deck_id="synthetic-copy")
        self.assertEqual(sizes, [91, 90, 89, 88, 87, 86, 77, 76, 75, 74, 74])

    # --- the DEC-944 gate and combo-line pieces ------------------------------

    COMBO_DECK_ID = "synthetic-combo"

    @staticmethod
    def _combo_metadata() -> dict:
        def card(name, type_line, mana_cost, cmc):
            return {"name": name, "type_line": type_line, "oracle_text": "",
                    "mana_cost": mana_cost, "cmc": cmc, "colors": [],
                    "color_identity": []}

        metadata = {
            "Forest": CARDS["Forest"],
            "Stonecoil Serpent": CARDS["Stonecoil Serpent"],
            "Synthetic Commander": card("Synthetic Commander",
                                        "Legendary Creature — Human", "{9}", 9),
            "Piece Permanent": card("Piece Permanent", "Artifact", "{2}", 2),
            "Piece Instant": card("Piece Instant", "Instant", "{2}", 2),
            "X Piece Permanent": card("X Piece Permanent", "Artifact", "{X}{2}", 2),
            "X Piece Instant": card("X Piece Instant", "Instant", "{X}{2}", 2),
            "Bear": card("Bear", "Creature — Bear", "{2}", 2),
        }
        return metadata

    def _run_line(self, pieces, hand, library):
        """Pinned game with one combo win condition; (by_turn, casts by turn)."""
        metadata = self._combo_metadata()
        decklist = hand + library
        deck_data = {
            "decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist],
            "winConditions": [{"kind": "combo", "pieces": list(pieces)}],
        }
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, "Synthetic Commander", ["G"],
            self.COMBO_DECK_ID)
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(
                decklist, context, 6)
        return by_turn, casts

    def test_an_x_spell_pays_x_only_out_of_mana_the_gate_does_not_need(self):
        # Turn 2 casts the permanent piece. Turn 3 draws Stonecoil Serpent
        # with three Forests: the gate still needs {2} for the instant piece,
        # so the Serpent takes X = 1 (combat 1), not 3, and the gate fires.
        by_turn, casts = self._run_line(
            ["Piece Permanent", "Piece Instant"],
            ["Forest"] * 3 + ["Piece Permanent", "Piece Instant"],
            ["Forest"] * 16 + ["Stonecoil Serpent", "Forest", "Forest"])
        self.assertEqual(casts[3], ["Stonecoil Serpent"])
        self.assertEqual(by_turn[3]["comboLethal"], 1)
        self.assertEqual(by_turn[4]["combat"], 1)

    def _pinned_x_game(self, opening, library, deck_extra=None, combos=None):
        """One pinned game (ComboCheckSubstituteTests.pinned_deal: only
        random.shuffle is patched) on _combo_metadata plus Probe Huge A to D,
        {20} sorceries the goldfish never casts; (by_turn, assembly turns,
        casts by turn)."""
        metadata = dict(self._combo_metadata(), **{
            name: {"name": name, "type_line": "Sorcery", "oracle_text": "", "mana_cost": "{20}",
                   "cmc": 20, "colors": [], "color_identity": []}
            for name in ("Probe Huge A", "Probe Huge B", "Probe Huge C", "Probe Huge D")})
        names = list(dict.fromkeys(opening + library))
        deck_data = dict({"decklist": [{"name": name, **FIXTURE_ROLE} for name in names]}, **(deck_extra or {}))
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        with patch.dict(exporter.KEY_COMBOS, {self.COMBO_DECK_ID: combos or []}):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, "Synthetic Commander", ["G"],
                                                      self.COMBO_DECK_ID)
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, assembly = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn, assembly, casts

    def test_a_combo_line_piece_with_x_stays_in_hand_and_counts_for_its_line(self):
        # Decision C (owner-approved 2026-11-23): the line's permanent piece
        # costs {X}{2} and is kept in the hand, never cast. Kept seven: three
        # Forests, the two pieces, Probe Huge A and B; a Forest is drawn each
        # turn, so one land a turn. The gate reads both pieces from the hand,
        # the X piece at X = 0: {2} + {2}, so it fires on turn 4 with four
        # Forests, not on turn 3. The only cast is the commander ({9}) on
        # turn 9 (the instant piece is reserved too).
        by_turn, _, casts = self._pinned_x_game(
            ["Forest"] * 3 + ["X Piece Permanent", "Piece Instant", "Probe Huge A", "Probe Huge B"],
            ["Forest"] * 18,
            {"winConditions": [{"kind": "combo", "pieces": ["X Piece Permanent", "Piece Instant"]}]})
        self.assertEqual((dict(casts), [by_turn[turn]["comboLethal"] for turn in (3, 4)]),
                         ({9: ["Synthetic Commander"]}, [0, 1]))

    def test_an_assembly_member_with_x_stays_in_hand_and_fills_its_slot(self):
        # The same {X}{2} permanent as the only member of a KEY_COMBOS slot
        # (no combo win condition), beside Piece Permanent ({2}) in the other
        # slot. Both are in the kept seven (three Forests, Probe Huge A and B),
        # so the line is assembled on turn 1. Piece Permanent is cast on turn
        # 2 (two Forests) and the commander ({9}) on turn 9; the X member
        # stays in the hand.
        combo = {"name": "Probe X line", "slots": [["X Piece Permanent"], ["Piece Permanent"]],
                 "requiresCommander": False}
        _, assembly, casts = self._pinned_x_game(
            ["Forest"] * 3 + ["X Piece Permanent", "Piece Permanent", "Probe Huge A", "Probe Huge B"],
            ["Forest"] * 18,
            combos=[combo])
        self.assertEqual((dict(casts), assembly), ({2: ["Piece Permanent"], 9: ["Synthetic Commander"]}, [1]))

    def test_a_commander_with_x_that_is_a_line_piece_is_cast_at_x_zero(self):
        # Probe X Commander ({X}{2}) is a piece of the deck's combo line. From
        # the command zone it is cast with the line pieces at X = 0: on turn
        # 2, with two Forests (under the X rule it would wait for a third).
        # Kept seven: three Forests and Probe Huge A to D; Forests are drawn.
        metadata = dict(self._combo_metadata(), **{
            "Probe X Commander": {"name": "Probe X Commander", "type_line": "Legendary Creature — Human",
                                  "oracle_text": "", "mana_cost": "{X}{2}", "cmc": 2, "colors": [],
                                  "color_identity": []},
            **{name: {"name": name, "type_line": "Sorcery", "oracle_text": "", "mana_cost": "{20}",
                      "cmc": 20, "colors": [], "color_identity": []}
               for name in ("Probe Huge A", "Probe Huge B", "Probe Huge C", "Probe Huge D")}})
        opening = ["Forest"] * 3 + ["Probe Huge A", "Probe Huge B", "Probe Huge C", "Probe Huge D"]
        library = ["Piece Permanent"] + ["Forest"] * 18
        names = list(dict.fromkeys(opening + library))
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in names],
                     "winConditions": [{"kind": "combo", "pieces": ["Probe X Commander", "Piece Permanent"]}]}
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, "Probe X Commander", ["G"],
                                                  self.COMBO_DECK_ID)
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual([turn for turn in sorted(casts) if "Probe X Commander" in casts[turn]], [2])

    def test_the_gate_prices_a_combo_line_piece_with_x_at_x_zero(self):
        # Two Forests in all (the library holds Bears). Turn 2 casts the
        # permanent piece; on turn 3 the {X}{2} instant piece is priced at
        # {2}, which the two Forests pay, so the Bear is held and the gate
        # fires.
        by_turn, casts = self._run_line(
            ["Piece Permanent", "X Piece Instant"],
            ["Forest"] * 2 + ["Piece Permanent", "X Piece Instant"],
            ["Bear"] * 20)
        self.assertEqual((casts[3], by_turn[3]["comboLethal"]), ([], 1))

    # --- methodology ---------------------------------------------------------

    # The X paragraph: the policy, then this deck's own credits, then the
    # floors. Every deck gets the policy and the creature sentence; only a
    # deck with X_SPELL_DRAW cards names them, only the amass deck gets the
    # amass sentence.
    X_POLICY = (
        " X spells modeled (owner-approved 2026-11-18): a spell with {X} in its "
        "mana cost keeps its place in the cast order (never the ramp tier) and, "
        "when reached, is cast with X = the largest value the mana left pays "
        "after its coloured pips and the holds above, with no mana-source "
        "exemption; {X}{X} costs two per X. Below X = 1 it stays in hand and the "
        "next spell is tried. Combo-line pieces and KEY_COMBOS assembly members "
        "with {X} are not cast from the hand (owner-approved 2026-11-23): they "
        "stay there for the combo checks (a commander with {X} named in a combo "
        "line's pieces is cast from the command zone at X = 0; one named only in "
        "a KEY_COMBOS slot falls under this rule), and the combo gate prices its pieces "
        "at X = 0. "
        "Credited at the paid X: a creature's combat, and a threat creature's "
        "pressure score, read mana value + X (capped at 8, keyword bonus as "
        "before)")
    X_FLOORS = (
        ". Every other X effect (tokens, life loss, damage, tutoring, pumps, "
        "proliferate, recursion, manifest) is not credited: those spells are only "
        "re-timed. Floors: convoke, improvise and cost reducers are not "
        "modeled.")
    X_DRAWS = "; cards drawn: Mathemagics 2^X, Mind into Matter X"
    X_AMASS = ("; amass X spells amass X, and Saruman, the White Hand's amass "
               "counts the X paid")

    def _methodology(self, decklist, win_conditions=(), roles=None,
                     deck_id="synthetic-x"):
        roles = roles or {}
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **roles.get(name, {}))
                                  for name in decklist],
                     "winConditions": list(win_conditions)}
        with patch.object(exporter, "GOLDFISH_GAMES", 16), \
                patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data=deck_data, metadata=CARDS,
                commander_name="The Ur-Dragon", commander_colors=["G", "U"],
                deck_id=deck_id)
        return goldfish["methodology"]

    def test_methodology_names_only_the_decks_own_x_credits(self):
        cases = {
            # Stonecoil Serpent is in no table: the policy alone.
            "no draw card": (["Stonecoil Serpent"] + ["Forest"] * 98,
                             "synthetic-x", self.X_POLICY + self.X_FLOORS),
            # Two X_SPELL_DRAW cards, named in the table's words, by name.
            "draw cards": (["Mind into Matter", "Mathemagics", "Stonecoil Serpent"]
                           + ["Forest"] * 96, "synthetic-x",
                           self.X_POLICY + self.X_DRAWS + self.X_FLOORS),
            # gathering-shadow's amass engine.
            "amass deck": (["Summons of Saruman"] + ["Forest"] * 98,
                           "gathering-shadow",
                           self.X_POLICY + self.X_AMASS + self.X_FLOORS),
        }
        for label, (decklist, deck_id, paragraph) in cases.items():
            with self.subTest(label):
                self.assertIn(paragraph, self._methodology(decklist, deck_id=deck_id))

    def test_methodology_scores_x_creatures_with_x_only_where_x_spells_are_cast(self):
        with_x = self._methodology(["Stonecoil Serpent"] + ["Forest"] * 98)
        without_x = self._methodology(["Forest"] * 99)
        self.assertEqual(
            ("plus one for a listed combat keyword, MV + X for an X creature cast "
             "with X paid) so the curve" in with_x,
             "plus one for a listed combat keyword) so the curve" in without_x),
            (True, True))

    # A combo line of two non-X permanents, so the deck builds its tutor and
    # reanimation tables.
    PLAIN_COMBO = [{"kind": "combo", "pieces": ["Zero Trinket", "Mind Stone"]}]

    def test_methodology_leaves_the_x_rule_out_when_no_x_spell_is_cast(self):
        cases = {
            "no X card": (["Forest"] * 99, (), None),
            "X cards that are combo-line pieces": (
                ["Stonecoil Serpent", "Primordial Hydra"] + ["Forest"] * 97,
                [{"kind": "combo",
                  "pieces": ["Stonecoil Serpent", "Primordial Hydra"]}], None),
            # "Counter target spell ...": an instant whose primary role is
            # counterspell, held back as interaction, never cast.
            "an interaction X card": (["Syncopate"] + ["Forest"] * 98, (),
                                      {"Syncopate": {"primary_role": "counterspell"}}),
            "a reserved X tutor": (
                ["Whir of Invention", "Zero Trinket", "Mind Stone"] + ["Forest"] * 96,
                self.PLAIN_COMBO,
                {"Whir of Invention": {"primary_role": "tutor"}}),
            # "Return up to X target instant and/or sorcery cards from your
            # graveyard to your hand."
            "a reserved X recursion spell": (
                ["Divergent Equation", "Zero Trinket", "Mind Stone"] + ["Forest"] * 96,
                self.PLAIN_COMBO,
                {"Divergent Equation": {"primary_role": "recursion", "recursion_targets": ["instant", "sorcery"],
                                        "recursion_mode": "to_hand"}}),
        }
        for label, (decklist, win_conditions, roles) in cases.items():
            with self.subTest(label):
                self.assertNotIn("X spells modeled", self._methodology(
                    decklist, win_conditions, roles))

    def test_methodology_states_a_combo_lines_min_x(self):
        # Stonecoil Serpent is cast under the X rule; Walking Ballista, which
        # the cast loop never casts (a line piece with {X}, reserved), is a
        # line piece priced at X = 2 by the line's minX.
        decklist = ["Stonecoil Serpent", "Walking Ballista", "Mind Stone"] + ["Forest"] * 96
        line = {"kind": "combo", "pieces": ["Walking Ballista", "Mind Stone"]}
        min_x_sentence = (
            " A combo line's X piece (winConditions[].minX, owner-approved 2026-11-19) is priced at the "
            "X of the cheapest direct cast with which the line's listed pieces work: Walking Ballista at "
            "X = 2 (each {X} in its cost is X mana). It is supplied from the hand, by a tutor that puts it "
            "into the hand (a bargain tutor by its paid route to the hand) or by a card that returns it to "
            "the hand or lets it be cast from the graveyard, cast at that X; a card that puts it onto the "
            "battlefield and a bargained free cast do not supply it. Known limits: an X piece a card returns "
            "is assumed to be in the graveyard, which is not tracked (an over-read), and an X piece already "
            "on the battlefield counts whatever X it entered with.")
        priced = self._methodology(decklist, [dict(line, minX={"Walking Ballista": 2})])
        plain = self._methodology(decklist, [line])
        self.assertEqual(
            (min_x_sentence in priced,
             self.X_POLICY.replace("pieces at X = 0. ", "pieces at X = 0 except the X pieces above. ") in priced,
             "A combo line's X piece" in plain, self.X_POLICY in plain),
            (True, True, False, True))


class ArmyReadinessGoldfishTests(unittest.TestCase):
    """DEC-533 Army readiness: an Army made by the start-of-turn opponent-cast
    amass attacks that turn; any other amass source's Army waits a turn.

    gathering-shadow's amass engine (3 opponent batches of 1 a turn while the
    commander is out), the opening fixed as in DrawEngineGoldfishTests, card
    data from CARDS. Probe Commander ({5}, combat 5) is cast on turn 5 and
    attacks from turn 6. The hand never drops to 2 cards, so no Ring tempt
    converts.
    """

    def _damage(self, hand, library, colors):
        decklist = hand + library
        context = exporter.build_goldfish_context(
            decklist, {"decklist": []}, CARDS, "Probe Commander", list(colors),
            "gathering-shadow")
        with patch.object(exporter, "commander_mulligan_goldfish",
                          return_value=(library, hand)):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return [by_turn[turn]["cumulativeDamage"] for turn in range(1, 11)]

    def test_an_army_from_opponent_casts_attacks_the_turn_it_is_made(self):
        # Turn 6 starts with the commander out: three batches make an Army of
        # 3 that swings with the commander (5 + 3); each later turn adds 3.
        self.assertEqual(
            self._damage(["Island"] * 7, ["Island"] * 92, ("U", "B")),
            [0, 0, 0, 0, 0, 8, 19, 33, 50, 70])

    def test_an_army_from_an_own_cast_still_waits_a_turn(self):
        # Swarming of Moria ({2}{R}) is cast on turn 3 and amasses 2: the
        # Army is made during turn 3 and first attacks on turn 4. From turn 6
        # the opponent batches add 3 a turn and the commander swings for 5.
        self.assertEqual(
            self._damage(["Swarming of Moria"] + ["Mountain"] * 6,
                         ["Mountain"] * 92, ("B", "R")),
            [0, 0, 0, 2, 4, 14, 27, 43, 62, 84])


class TokenMakerGoldfishTests(unittest.TestCase):
    """TOKEN_MAKER_ENGINE (owner-approved 2026-11-18) through the goldfish loop.

    stampede-acres' shipped config. One simulate_goldfish_game run per case
    with the opening fixed instead of shuffled, as in DrawEngineGoldfishTests;
    card data from CARDS. Unless a case says otherwise the lands are Command
    Towers (any of red, green and white), one played each turn, and the
    commander is The Ur-Dragon, which they never cast. library.pop() draws
    from the end. Combat: a creature card scores min(8, mana value) from the
    turn after it is cast; a creature token deals 1, plus one per anthem, from
    the turn after it is made, or from the turn it is made when it enters
    tapped and attacking. Baylen, the Haymaker's cards are seen as drops in
    the library size, read at each turn's land choice (after that turn's
    draws) and once after turn 10.
    """

    DECK_ID = "stampede-acres"

    def _run(self, hand, library, commander="The Ur-Dragon", colors=("R", "G", "W")):
        """(cumulative damage on turns 1-10, library sizes)."""
        decklist = hand + library
        context = exporter.build_goldfish_context(
            decklist, {"decklist": []}, CARDS, commander, list(colors), self.DECK_ID)
        sizes = []
        choose_land = exporter.choose_land_to_play

        def record_then_choose(*args, **kwargs):
            sizes.append(len(library))
            return choose_land(*args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          return_value=(library, hand)), \
                patch.object(exporter, "choose_land_to_play",
                             side_effect=record_then_choose):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return ([by_turn[turn]["cumulativeDamage"] for turn in range(1, 11)],
                sizes + [len(library)])

    @staticmethod
    def _library_with(card, turn, land="Command Tower"):
        """92 cards: `card` is drawn on `turn` (1-10; one draw step a turn
        from turn 1), lands everywhere else."""
        return [land] * (92 - turn) + [card] + [land] * (turn - 1)

    def test_a_fixed_makers_tokens_attack_from_the_next_turn_with_the_anthem(self):
        # Frontline Rush ({R}{W}) on turn 2 makes two Goblins; Warleader's
        # Call ({1}{R}{W}, "Creatures you control get +1/+1.") on turn 3.
        # From turn 3 the Goblins deal 2 x (1 + 1) = 4 a turn.
        damage, _ = self._run(["Frontline Rush", "Warleader's Call"]
                              + ["Command Tower"] * 5, ["Command Tower"] * 92)
        self.assertEqual(damage, [0, 0, 4, 8, 12, 16, 20, 24, 28, 32])

    def test_each_fixed_maker_makes_its_tokens_and_food_never_attacks(self):
        # Prosperous Partnership ({1}{R}{W}) on turn 3: two Citizens, 2 a turn
        # from turn 4. Staff of the Storyteller ({1}{W}) on turn 2: one
        # Spirit, 1 a turn from turn 3. Frontline Rush on turn 2 (two Goblins)
        # and Rosie Cotton ({2}{W}, combat 3) on turn 3, whose Food never
        # attacks: 2 on turn 3, then 2 + 3 a turn.
        cases = {
            "Prosperous Partnership": (["Prosperous Partnership"],
                                       [0, 0, 0, 2, 4, 6, 8, 10, 12, 14]),
            "Staff of the Storyteller": (["Staff of the Storyteller"],
                                         [0, 0, 1, 2, 3, 4, 5, 6, 7, 8]),
            "Rosie Cotton's Food": (["Rosie Cotton of South Lane", "Frontline Rush"],
                                    [0, 0, 2, 7, 12, 17, 22, 27, 32, 37]),
        }
        for label, (spells, damage) in cases.items():
            with self.subTest(label):
                hand = spells + ["Command Tower"] * (7 - len(spells))
                self.assertEqual(self._run(hand, ["Command Tower"] * 92)[0], damage)

    def test_x_token_spells_make_x_and_twice_x(self):
        # Secure the Wastes ({X}{W}) drawn on turn 4 with four towers: X = 3,
        # three Warriors. Pest Infestation ({X}{X}{G}) drawn on turn 5 with
        # five: X = 2, twice X = four Pests. Each attacks from the next turn.
        for card, turn, damage in (
                ("Secure the Wastes", 4, [0, 0, 0, 0, 3, 6, 9, 12, 15, 18]),
                ("Pest Infestation", 5, [0, 0, 0, 0, 0, 4, 8, 12, 16, 20])):
            with self.subTest(card=card):
                self.assertEqual(self._run(["Command Tower"] * 7,
                                           self._library_with(card, turn))[0], damage)

    def test_adelines_tokens_attack_the_turn_they_are_made_and_keep_attacking(self):
        # Adeline ({1}{W}{W}, combat 3) is cast on turn 3 and attacks from
        # turn 4; each attack makes three Humans tapped and attacking. Turn t
        # (t >= 4) deals 3 + 3 x (t - 3): 6, 9, 12, 15, 18, 21, 24.
        damage, _ = self._run(["Adeline, Resplendent Cathar"] + ["Command Tower"] * 6,
                              ["Command Tower"] * 92)
        self.assertEqual(damage, [0, 0, 0, 6, 15, 27, 42, 60, 81, 105])

    def test_anim_pakal_makes_one_more_gnome_each_attack(self):
        # Anim Pakal ({1}{R}{W}, combat 3) is cast on turn 3; his k-th attack
        # (turn 3 + k) makes k Gnomes tapped and attacking, which keep
        # attacking: turn t deals 3 + (1 + 2 + ... + (t - 3)): 4, 6, 9, 13, 18,
        # 24, 31.
        damage, _ = self._run(["Anim Pakal, Thousandth Moon"] + ["Command Tower"] * 6,
                              ["Command Tower"] * 92)
        self.assertEqual(damage, [0, 0, 0, 4, 10, 19, 32, 50, 74, 105])

    def test_landfall_counts_only_the_natural_land_drop_after_the_cast(self):
        # Forests only. Scute Swarm ({2}{G}, combat 3) is cast on turn 3,
        # after that turn's land drop. Turn 4 draws Nature's Lore: the land
        # drop makes an Insect, and the Forest the Lore puts onto the
        # battlefield makes none. One Insect per drop from then on, each
        # attacking from the next turn: turn t (t >= 4) deals 3 + (t - 4).
        damage, _ = self._run(["Scute Swarm"] + ["Forest"] * 6,
                              self._library_with("Nature's Lore", 4, "Forest"),
                              colors=("G",))
        self.assertEqual(damage, [0, 0, 0, 3, 7, 12, 18, 25, 33, 42])

    def test_each_doubler_doubles_the_tokens(self):
        # One doubler: Anointed Procession ({3}{W}) on turn 4; Frontline Rush,
        # drawn on turn 5, makes 2 x 2 = four Goblins, attacking from turn 6.
        # Two: Mondrak ({2}{W}{W}, combat 4 from turn 5) on turn 4, Anointed
        # Procession on turn 5; Rush, drawn on turn 6, makes 2 x 2 x 2 = eight
        # Goblins: 4 a turn, then 4 + 8 from turn 7.
        cases = {
            "one doubler": (["Anointed Procession"], 5,
                            [0, 0, 0, 0, 0, 4, 8, 12, 16, 20]),
            "two doublers": (["Anointed Procession", "Mondrak, Glory Dominus"], 6,
                             [0, 0, 0, 0, 4, 8, 20, 32, 44, 56]),
        }
        for label, (doublers, turn, damage) in cases.items():
            with self.subTest(label):
                hand = doublers + ["Command Tower"] * (7 - len(doublers))
                self.assertEqual(
                    self._run(hand, self._library_with("Frontline Rush", turn))[0], damage)

    def test_peregrin_adds_one_food_and_then_the_doubler_doubles_it(self):
        # Commander Baylen. Turn 3 Baylen, turn 4 Peregrin Took, turn 5
        # Anointed Procession; Frontline Rush, drawn on turn 6, is one event:
        # two Goblins plus Peregrin's Food, then doubled: four Goblins and two
        # Food. None attacked on turn 6, so Baylen draws 6 // 3 = 2 before
        # turn 7. From turn 7 the Goblins attack and the two Food alone draw
        # nothing. Doubling before the Food (four Goblins, one Food), no Food,
        # or no doubling would each leave five tokens or fewer: one card.
        # Library of 92, one draw step a turn from turn 1: 91 at turn 1's land
        # choice, ..., 86 at turn 6's; turn 7 takes Baylen's 2 and its draw
        # step: 86 - 3 = 83; then 82, 81, 80, and 80 after turn 10.
        _, sizes = self._run(
            ["Peregrin Took", "Anointed Procession"] + ["Command Tower"] * 5,
            self._library_with("Frontline Rush", 6), commander="Baylen, the Haymaker")
        self.assertEqual(sizes, [91, 90, 89, 88, 87, 86, 83, 82, 81, 80, 80])

    def test_food_made_with_attacking_tokens_enters_tapped(self):
        # Commander Baylen on turn 3, Adeline on turn 4 (she sorts ahead of
        # Peregrin Took by name), Peregrin on turn 5. From turn 5 each attack
        # makes three Humans, tapped and attacking, and one Food, which enters
        # tapped. Untapped tokens at the end of turns 5-9: 0, 1, 2, 3, 4 Food
        # (the Humans attacked), so Baylen draws one card before turn 9 and
        # one before turn 10. Counting the tapped Food would draw before
        # turns 8, 9 and 10.
        # With Anointed Procession too (turn 6): from turn 6 each attack makes
        # six Humans and two Food, both tapped. Food at the end of turns 5-9:
        # 1, 3, 5, 7, 9, of which 1, 2, 2, 2, 2 entered tapped that turn, so
        # 0, 1, 3, 5, 7 untapped: one card before turns 8 and 9, two before
        # turn 10. Counting one tapped Food per event would give 0, 2, 4, 6, 8:
        # one before turn 8, two before turns 9 and 10.
        # Library sizes at each land choice and after turn 10: 92 less one
        # draw step a turn from turn 1 (91 at turn 1) and Baylen's cards. No
        # doubler: 91 ... 84 at turn 8; turn 9: 84 - 1 - 1 = 82; turn 10:
        # 82 - 1 - 1 = 80. A doubler: 91 ... 85 at turn 7; turn 8: 85 - 1 - 1
        # = 83; turn 9: 83 - 1 - 1 = 81; turn 10: 81 - 2 - 1 = 78.
        cases = {
            "no doubler": (["Adeline, Resplendent Cathar", "Peregrin Took"],
                           [91, 90, 89, 88, 87, 86, 85, 84, 82, 80, 80]),
            "a doubler": (["Adeline, Resplendent Cathar", "Peregrin Took",
                           "Anointed Procession"], [91, 90, 89, 88, 87, 86, 85, 83, 81, 78, 78]),
        }
        for label, (spells, expected) in cases.items():
            with self.subTest(label):
                _, sizes = self._run(
                    spells + ["Command Tower"] * (7 - len(spells)),
                    ["Command Tower"] * 92, commander="Baylen, the Haymaker")
                self.assertEqual(sizes, expected)

    def test_draconic_visitor_stops_new_food_and_keeps_the_old(self):
        # Commander Baylen on turn 3. New Food: Peregrin Took on turn 4,
        # Draconic Visitor ({3}{R}{R}) on turn 5; Frontline Rush, drawn on turn
        # 6, makes two Goblins, and Peregrin's Food would be a Dragon the engine
        # does not credit: two untapped tokens, no card (three, one card, if
        # the Food counted). Old Food: Rosie Cotton on turn 4 makes a Food;
        # Visitor is drawn and cast on turn 5 and Rush on turn 6: the Food and
        # two Goblins are untapped at the end of turn 6, one card before turn 7.
        # Library sizes: 92 less one draw step a turn from turn 1 (91 at turn
        # 1, 82 at turn 10); with the old Food, turn 7 also takes Baylen's
        # card: 86 - 1 - 1 = 84, then 83, 82, 81.
        tower = "Command Tower"
        cases = {
            "new Food": (["Peregrin Took", "Draconic Visitor"],
                         self._library_with("Frontline Rush", 6),
                         [91, 90, 89, 88, 87, 86, 85, 84, 83, 82, 82]),
            "old Food": (["Rosie Cotton of South Lane"],
                         [tower] * 86 + ["Frontline Rush", "Draconic Visitor"] + [tower] * 4,
                         [91, 90, 89, 88, 87, 86, 84, 83, 82, 81, 81]),
        }
        for label, (spells, library, expected) in cases.items():
            with self.subTest(label):
                _, sizes = self._run(spells + [tower] * (7 - len(spells)), library,
                                     commander="Baylen, the Haymaker")
                self.assertEqual(sizes, expected)

    def test_baylen_draws_per_three_tokens_that_did_not_attack_while_he_is_out(self):
        # Secure the Wastes drawn on turn 7 with seven towers: X = 6, six
        # Warriors. With Baylen cast on turn 3 they are untapped at the end of
        # turn 7: 6 // 3 = 2 cards before turn 8; from turn 8 they attack and
        # draw nothing. With a commander that is never cast, no cards.
        # Library sizes: 92 less one draw step a turn from turn 1 (91 at turn
        # 1, 82 at turn 10); with Baylen, turn 8 also takes his 2: 85 - 2 - 1
        # = 82, then 81, 80.
        library = self._library_with("Secure the Wastes", 7)
        for commander, expected in (
                ("Baylen, the Haymaker", [91, 90, 89, 88, 87, 86, 85, 82, 81, 80, 80]),
                ("The Ur-Dragon", [91, 90, 89, 88, 87, 86, 85, 84, 83, 82, 82])):
            with self.subTest(commander=commander):
                _, sizes = self._run(["Command Tower"] * 7, list(library),
                                     commander=commander)
                self.assertEqual(sizes, expected)

    def test_baylen_draws_in_the_turn_cycle_he_is_cast(self):
        # The towers make only red or white here, so Baylen ({R}{G}{W}) waits
        # for the Forest drawn on turn 2, which is played only once the seven
        # towers are down, on turn 8 (a tower adds two of the commander's
        # colours, the Forest none). Turn 8: Baylen, then Secure the Wastes
        # (drawn that turn) with the five mana left: X = 4, four Warriors. They
        # are untapped at the end of turn 8, so Baylen draws 4 // 3 = 1 card
        # before turn 9. Zero Trinkets fill the library; turn 1 draws one.
        # Library sizes: 92 less one draw step a turn from turn 1 (91 at turn
        # 1, 84 at turn 8); turn 9 also takes Baylen's card: 84 - 1 - 1 = 82,
        # then 81.
        library = (["Zero Trinket"] * 84 + ["Secure the Wastes"] + ["Zero Trinket"] * 5
                   + ["Forest", "Zero Trinket"])
        _, sizes = self._run(["Command Tower"] * 7, library,
                             commander="Baylen, the Haymaker", colors=("R", "W"))
        self.assertEqual(sizes, [91, 90, 89, 88, 87, 86, 85, 84, 82, 81, 81])

    def test_anim_pakals_gnomes_stay_1_1_attackers_under_draconic_visitor(self):
        # Anim Pakal (combat 3) on turn 3, Draconic Visitor ({3}{R}{R}, combat
        # 5 + 1 for Flying = 6 from turn 6) on turn 5. The Gnomes are artifact
        # creature tokens: under Visitor they would be 5/5 flying Dragons, and
        # the engine keeps crediting them as 1/1 attackers (a floor). Gnomes
        # made on turns 4-10: 1, 2, ..., 7, all attacking from the turn made.
        # Turn 4: 3 + 1 = 4; turn 5: 3 + 3 = 6; turn 6: 3 + 6 + 6 = 15; turn 7:
        # 3 + 6 + 10 = 19; then 24, 30, 37.
        damage, _ = self._run(
            ["Anim Pakal, Thousandth Moon", "Draconic Visitor"] + ["Command Tower"] * 5,
            ["Command Tower"] * 92)
        self.assertEqual(damage, [0, 0, 0, 4, 10, 25, 44, 68, 98, 135])

    def test_the_commanders_mana_ability_adds_no_mana(self):
        # Baylen's "Tap two untapped tokens you control: Add one mana of any
        # color." is not modelled. Three towers and Baylen on turn 3, then
        # Castle Ardenvale on turn 4, tapped (no Plains); Zero Trinkets after.
        # From turn 5 four lands make four mana, one short of the Castle's
        # five, so it never makes a Human: Baylen alone deals 3 a turn from
        # turn 4. Mana from Baylen with no tokens would pay it every turn from
        # turn 5.
        damage, _ = self._run(
            ["Command Tower"] * 3 + ["Castle Ardenvale"] + ["Zero Trinket"] * 3,
            ["Zero Trinket"] * 92, commander="Baylen, the Haymaker")
        self.assertEqual(damage, [0, 0, 0, 3, 6, 9, 12, 15, 18, 21])

    def test_halo_fountain_uses_only_unspent_mana_after_an_attack(self):
        # Frontline Rush on turn 2 (two Goblins, attacking from turn 3); Halo
        # Fountain ({2}{W}) on turn 3 takes all three towers, so its {W}
        # activation first comes on turn 4, then every turn: one Citizen a
        # turn, attacking from the next. Damage 2, 2, 3, 4, 5, 6, 7, 8 on
        # turns 3-10. With no creature to attack (Halo alone) nothing is ever
        # tapped and it makes nothing.
        cases = {
            "after an attack": (["Halo Fountain", "Frontline Rush"],
                                [0, 0, 2, 4, 7, 11, 16, 22, 29, 37]),
            "no attack": (["Halo Fountain"], [0] * 10),
        }
        for label, (spells, damage) in cases.items():
            with self.subTest(label):
                hand = spells + ["Command Tower"] * (7 - len(spells))
                self.assertEqual(self._run(hand, ["Command Tower"] * 92)[0], damage)

    def test_castle_ardenvale_needs_three_white_sources_and_to_be_untapped(self):
        # Castle Ardenvale: "{2}{W}{W}, {T}": the Castle itself untapped and
        # {2}{W}{W} from the other lands (white needs two white sources
        # besides the Castle). Zero Trinkets ({0}, no combat) are drawn on turns 1-3
        # where a land would get in the way.
        # Two Plains: Plains turns 1-2 (the Castle loses the name tie-break),
        # the Castle turn 3, Forests after. Turn 5 has five lands, three of
        # them white: one Human a turn from turn 5, attacking from the next.
        # One Plains: the Castle turn 2, Forests after; only two white
        # sources ever, so nothing (charging the {T} as generic mana would
        # make a Human a turn from turn 5).
        # Five towers first: the Castle comes turn 6 and enters tapped (no
        # Plains), so its first Human comes turn 7, though the towers alone
        # could pay on turn 6.
        cases = {
            "two Plains": (["Plains", "Plains", "Castle Ardenvale"] + ["Zero Trinket"] * 4,
                           ["Forest"] * 89 + ["Zero Trinket"] * 3, ("W", "G"),
                           [0, 0, 0, 0, 0, 1, 3, 6, 10, 15]),
            "one Plains": (["Plains", "Castle Ardenvale"] + ["Zero Trinket"] * 5,
                           ["Forest"] * 90 + ["Zero Trinket"] * 2, ("W", "G"), [0] * 10),
            "enters tapped": (["Command Tower"] * 5 + ["Castle Ardenvale", "Zero Trinket"],
                              ["Zero Trinket"] * 92, ("R", "G", "W"),
                              [0, 0, 0, 0, 0, 0, 0, 1, 3, 6]),
        }
        for label, (hand, library, colors, damage) in cases.items():
            with self.subTest(label):
                self.assertEqual(self._run(hand, library, colors=colors)[0], damage)

    # The token paragraph of stampede-acres' goldfish methodology, whole.
    TOKEN_PARAGRAPH = (
        " Token makers modeled (owner-approved 2026-11-18): this deck's token "
        "makers feed the DEC-404 token ledger, one creation event per "
        "resolution, trigger or activation. Credited: creature tokens as a card "
        "resolves or enters: Frontline Rush 2, Prosperous Partnership 2, Staff "
        "of the Storyteller 1; X spells at the X paid: Grand Crescendo X, March "
        "of the Multitudes X, Pest Infestation 2X, Secure the Wastes X; "
        "whenever you attack, tapped and attacking, from the turn after the "
        "maker is cast: Adeline, Resplendent Cathar 3, Anim Pakal, Thousandth "
        "Moon one more each attack (1, 2, 3 ...); one per natural land drop "
        "while on the battlefield: Scute Swarm, Springheart Nantuko; at most "
        "once per turn each, after combat, in this order, paid out of the mana "
        "the turn's casts left: Castle Ardenvale (2 generic + 2 W), Halo "
        "Fountain (1 W; only with a tapped creature, one that attacked or was "
        "tapped for mana, which it untaps); Food as a card resolves or enters: Rosie Cotton of South Lane "
        "1. An activated maker must be untapped and is tapped for its ability "
        "(its {T}, not in the costs above); a land's own mana then leaves the "
        "pool. Peregrin Took adds one Food to each "
        "event before any doubler (the controller orders replacement effects, "
        "so the Food is doubled too); Food made with tokens that enter tapped "
        "enters tapped. Each of Anointed Procession; Elspeth, Storm Slayer; Mondrak, "
        "Glory Dominus doubles every token of an event. While Draconic Visitor is on the "
        "battlefield no new Food is credited: it would be a creature token the "
        "engine does not credit. Combat, the DEC-404 convention: each "
        "creature token deals 1 plus one per anthem on the battlefield "
        "(Warleader's Call) every turn from the turn after it is made, tokens "
        "made tapped and attacking deal damage the turn they are made, every "
        "creature token able to attack attacks, and no token is ever removed or "
        "spent. Commander draw: Baylen, the Haymaker taps 3 untapped tokens to "
        "draw a card. The cost has no {T} symbol, so summoning-sick tokens can "
        "pay, and a token that attacked stays tapped until your untap step; so "
        "at the last opponent's end step before each of your turns, while it is "
        "on the battlefield, the commander draws one card per 3 untapped "
        "tokens: every Food except any that entered tapped on your last turn, "
        "and the creature tokens made on your last turn. The cards arrive "
        "before your upkeep. The maker list is a floor; not credited: "
        "Smothering Tithe, The Queen of Dale (their tokens depend on opponents' "
        "choices); Gleaming Splendor (its Treasure needs an opponent's second "
        "draw in a turn: the goldfish models no opponent draws and never "
        "activates its {2}{W}); Artifact Mutation, The Battle of Bywater (never "
        "cast: held back as interaction); Voice of Victory (its Warriors are "
        "sacrificed at the end of the turn they attack, and the token ledger "
        "never removes a token); Aligned Heart, Cori-Steel Cutter (tokens only on the "
        "second spell in a turn); Caretaker's Talent, Idol of Oblivion "
        "(one-shot activations); Scurry Oak (Squirrels from +1/+1 counters: "
        "with Rosie Cotton of South Lane they are the infinite the combo gate "
        "scores); Draconic Visitor (its 5/5 flying Dragons are not credited: "
        "while it is on the battlefield no new Food is credited, and Anim "
        "Pakal's Gnomes count as 1/1s); nor token copies' own landfall, "
        "landfall from lands a fetch land or ramp spell puts onto the "
        "battlefield, the makers' other abilities (Prosperous Partnership's "
        "Treasure), Elspeth, Storm Slayer's +1 Soldier token, an attack maker's "
        "trigger on the turn it is cast (another "
        "creature attacking would trigger it). Not modeled: the commander's "
        "mana and +1/+1 counter abilities, Halo Fountain's draw and win abilities, Treasure and "
        "Food being spent, untaps on opponents' turns (Seedborn Muse, "
        "Drumbellower), Caretaker's Talent's level 3 anthem (\"Creature tokens "
        "you control get +2/+2.\"), noncombat token payoffs (Impact Tremors, "
        "Purphoros, Warleader's Call's ping), token-draw payoffs (Caretaker's Talent, "
        "Bennie Bracks, Belladonna Took, Staff of the Storyteller's story "
        "counters, Idol of Oblivion, Peregrin Took's Foods).")
    # Its X paragraph names the token X spells' credit and drops "tokens"
    # from the effects it does not credit.
    X_TOKEN_SENTENCE = (
        "; X token spells make their tokens at the X paid (token makers below). "
        "Every other X effect (life loss, damage, tutoring, pumps, proliferate, "
        "recursion, manifest) is not credited")

    def _methodology(self, deck_id):
        decklist = ["Secure the Wastes"] + ["Command Tower"] * 98
        with patch.object(exporter, "GOLDFISH_GAMES", 16), \
                patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data={"decklist": []}, metadata=CARDS,
                commander_name="Baylen, the Haymaker",
                commander_colors=["R", "G", "W"], deck_id=deck_id)
        return goldfish["methodology"]

    def test_methodology_leaves_out_the_sentences_of_empty_keys(self):
        # The shipped config with every optional key emptied but one X maker:
        # the paragraph keeps only the ledger, the X maker, combat and the
        # commander draw, with no anthem list.
        emptied = dict(exporter.TOKEN_MAKER_ENGINE[self.DECK_ID],
                       onResolve={}, perX={"Secure the Wastes": 1}, attackMakers={},
                       growingAttackMakers=set(), landfallMakers=set(),
                       activatedMakers={}, needsTappedCreature=set(), doublerNames=set(),
                       extraFoodName="", artifactTokensReplacedBy="", anthemNames=set(),
                       excluded=(), notCredited=(), notModeled=())
        with patch.dict(exporter.TOKEN_MAKER_ENGINE, {self.DECK_ID: emptied}):
            methodology = self._methodology(self.DECK_ID)
        self.assertEqual(methodology[methodology.find(" Token makers modeled"):], (
            " Token makers modeled (owner-approved 2026-11-18): this deck's token "
            "makers feed the DEC-404 token ledger, one creation event per "
            "resolution, trigger or activation. Credited: X spells at the X paid: "
            "Secure the Wastes X. Combat, the DEC-404 convention: each creature "
            "token deals 1 plus one per anthem on the battlefield every turn from "
            "the turn after it is made, tokens made tapped and attacking deal "
            "damage the turn they are made, every creature token able to attack "
            "attacks, and no token is ever removed or spent. Commander draw: "
            "Baylen, the Haymaker taps 3 untapped tokens to draw a card. The cost "
            "has no {T} symbol, so summoning-sick tokens can pay, and a token that "
            "attacked stays tapped until your untap step; so at the last "
            "opponent's end step before each of your turns, while it is on the "
            "battlefield, the commander draws one card per 3 untapped tokens: "
            "every Food except any that entered tapped on your last turn, and the "
            "creature tokens made on your last turn. The cards arrive before your "
            "upkeep."))

    def test_methodology_states_the_token_makers_only_for_this_deck(self):
        methodology = self._methodology(self.DECK_ID)
        other = self._methodology("synthetic-x")
        self.assertEqual(
            (self.TOKEN_PARAGRAPH in methodology, self.X_TOKEN_SENTENCE in methodology,
             "Token makers modeled" in other, self.X_TOKEN_SENTENCE in other,
             "Every other X effect (tokens, life loss" in other),
            (True, True, False, False, True))


class TokenMakerTableGuardTests(unittest.TestCase):
    """TOKEN_MAKER_ENGINE["stampede-acres"] against the deck as it stands.

    The one token-engine test that reads data/: the live
    data/commanders/stampede-acres/deck.json and data/card-metadata.json, so a
    swap that adds or cuts a token card fails here until the engine's table
    or its exclusion list follows. A card makes or replaces tokens when a line
    of its oracle text says "create(s) ... token(s)" or "token(s) ... would be
    created" within one sentence, or when it is a `produced_by` name of a
    deck.json `tokens[]` entry whose type line starts with "Token"
    (compute_tokens.py writes those from Scryfall's related cards; its "Card"
    markers and "Emblem" entries are skipped). The oracle text here is the
    front face's, so makers on a back face or an adventure face, and keyword
    makers without reminder text (a bare "investigate"), are seen only
    through `tokens[]`: after a swap, run `uv run python
    scripts/compute_tokens.py --deck stampede-acres` before this test. A
    `produced_by` name no longer in the deck is reported on its own: tokens[]
    is stale. Through the deck's goldfish context, the exclusions whose
    reason is that the goldfish never casts the card are never cast, and
    every credited card that is not a land can be cast.
    """

    DECK_ID = "stampede-acres"
    TOKEN_TEXT = re.compile(
        r"\bcreates?\b[^.\n]*\btokens?\b|\btokens?\b[^.\n]*\bwould be created\b",
        re.IGNORECASE)

    @classmethod
    def problems(cls, deck, metadata, token_engines, swarm_engines) -> tuple:
        """(token cards in neither list, listed cards no longer in the deck,
        cards both credited and excluded, "never cast" exclusions the goldfish
        casts, credited non-land cards it never casts, deck ids in both
        TOKEN_MAKER_ENGINE and COMMANDER_TOKEN_ENGINE, tokens[] producers no
        longer in the deck: tokens[] is stale, re-run compute_tokens)."""
        config = token_engines[cls.DECK_ID]
        in_deck = {deck["commander"]} | {card["name"] for card in deck["decklist"]}
        credited = (set(config["onResolve"]) | set(config["perX"])
                    | set(config["attackMakers"]) | config["growingAttackMakers"]
                    | config["landfallMakers"] | set(config["activatedMakers"])
                    | config["doublerNames"] | {config["extraFoodName"]}
                    | config["anthemNames"])
        excluded = {name for _, names in config["excluded"] for name in names}
        never_cast = {name for reason, names in config["excluded"]
                      if reason.startswith("never cast") for name in names}
        token_cards = {name for name in in_deck
                       if cls.TOKEN_TEXT.search(metadata[name].get("oracle_text", ""))}
        producers = {name for entry in deck.get("tokens") or []
                     if entry["type_line"].startswith("Token")
                     for name in entry["produced_by"]}
        token_cards |= producers & in_deck
        decklist = [card["name"] for card in deck["decklist"]
                    for _ in range(card.get("quantity", 1))]
        context = exporter.build_goldfish_context(
            decklist, deck, metadata, deck["commander"],
            metadata[deck["commander"]]["colors"], cls.DECK_ID)
        profiles = context["profiles"]
        return (sorted(token_cards - credited - excluded),
                sorted((credited | excluded | {config["artifactTokensReplacedBy"]})
                       - in_deck),
                sorted(credited & excluded),
                sorted(name for name in never_cast & in_deck
                       if not exporter.goldfish_never_casts(name, profiles[name], context)),
                sorted(name for name in credited & in_deck
                       if not profiles[name]["isLand"]
                       and exporter.goldfish_never_casts(name, profiles[name], context)),
                sorted(set(token_engines) & set(swarm_engines)),
                sorted(producers - in_deck))

    def test_every_token_card_in_the_deck_is_credited_or_excluded(self):
        root = Path(__file__).resolve().parent.parent
        deck = json.loads(
            (root / "data" / "commanders" / self.DECK_ID / "deck.json").read_text())
        metadata = json.loads(Path(exporter.METADATA_FILE).read_text())
        self.assertEqual(
            self.problems(deck, metadata, exporter.TOKEN_MAKER_ENGINE,
                          exporter.COMMANDER_TOKEN_ENGINE),
            ([], [], [], [], [], [], []))


# Made-up cards for the life-gain engine tests, all with no text: creatures
# of {2}{W}, {G}{W}, {G} and {8}; artifacts of {G} and {W}; instants of {9}
# and {12} a combo line names. Where a kept seven needs a spell in place of a
# sixth land, the tests use Utopia Sprawl ("Enchant Forest"), never cast
# with no Forest out: a card no source here can pay instead (a {U} one) is
# checked against the pool before each cast, and a pool of many Lotuses
# (one colour per activation) makes that check slow.
LIFE_GAIN_PROBES = {
    "Probe 2W": {"type_line": "Creature — Test", "mana_cost": "{2}{W}", "cmc": 3.0, "oracle_text": "",
                 "colors": ["W"]},
    "Probe GW": {"type_line": "Creature — Test", "mana_cost": "{G}{W}", "cmc": 2.0, "oracle_text": "",
                 "colors": ["G", "W"]},
    "Probe G Bear": {"type_line": "Creature — Test", "mana_cost": "{G}", "cmc": 1.0, "oracle_text": "",
                     "colors": ["G"]},
    "Probe Eight": {"type_line": "Creature — Test", "mana_cost": "{8}", "cmc": 8.0, "oracle_text": "",
                    "colors": []},
    "Probe G Relic": {"type_line": "Artifact", "mana_cost": "{G}", "cmc": 1.0, "oracle_text": "",
                      "colors": ["G"]},
    "Probe W Relic": {"type_line": "Artifact", "mana_cost": "{W}", "cmc": 1.0, "oracle_text": "",
                      "colors": ["W"]},
    "Probe Big Combo": {"type_line": "Instant", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "", "colors": []},
    "Probe Twelve Combo": {"type_line": "Instant", "mana_cost": "{12}", "cmc": 12.0, "oracle_text": "",
                           "colors": []},
}


def life_gain_context(names, commander="Kwia Vigorbloom", deck_id="perpetual-bloom", deck_data=None):
    """A goldfish context for ``names`` under ``deck_id`` (perpetual-bloom's
    shipped LIFE_GAIN_ENGINE entry by default), commander colours G and W,
    ``deck_data`` (by default none: no combo lines, so no holds). Card data:
    LIFE_GAIN_PROBES, then CARDS, then the fleet's card data."""
    metadata = {name: LIFE_GAIN_PROBES.get(name) or CARDS.get(name) or FLEET_METADATA[name]
                for name in set(names) | {commander}}
    return exporter.build_goldfish_context(list(names), deck_data or {"decklist": []}, metadata, commander,
                                           ["G", "W"], deck_id)


class LifeGainEventHelperTests(unittest.TestCase):
    """The life-gain engine's gain events (LIFE_GAIN_ENGINE, owner-approved
    2026-11-30, layer 1), read from perpetual-bloom's shipped config. A gain
    event is one instance of "you gain life". Expected counts from the cards'
    text: Soul Warden, Essence Warden ("Whenever another creature enters, you
    gain 1 life."), Soul's Attendant and Auriok Champion ("... you may gain 1
    life"), Prosperous Innkeeper ("Whenever another creature you control
    enters, you gain 1 life."), Guide of Souls (the same, and an energy
    counter), Haliya, Guided by Light ("Whenever Haliya or another creature
    or artifact you control enters, you gain 1 life."), Authority of the
    Consuls ("Whenever a creature an opponent controls enters, you gain 1
    life."), Aetherflux Reservoir ("Whenever you cast a spell, you gain 1 life
    for each spell you've cast this turn."), The Great Henge ("{T}: Add {G}{G}.
    You gain 2 life.") and Forbidden Orchard ("Whenever you tap this land for
    mana, target opponent creates a 1/1 colorless Spirit creature token.").
    Heliod, Sun-Crowned: "As long as your devotion to white is less than five,
    Heliod isn't a creature." Records are the minimal board records the
    helpers read.
    """

    WARDENS = ["Soul Warden", "Soul's Attendant", "Essence Warden", "Auriok Champion"]
    OWN = ["Prosperous Innkeeper", "Guide of Souls", "Haliya, Guided by Light"]

    def _board(self, names, entering=None):
        context = life_gain_context(names + ([entering] if entering else []))
        profiles = context["profiles"]
        board = [{"name": name, "kind": "spell", "combat": profiles[name]["combat"], "combatReadyTurn": 1}
                 for name in names + ([entering] if entering else [])]
        return context, board

    def test_entry_events_count_each_card_that_sees_the_permanent_enter(self):
        cases = {
            # Four Wardens, Innkeeper, Guide and Haliya each see a creature.
            "a creature beside all seven": (self.WARDENS + self.OWN, "Probe 2W", 7),
            # Only Haliya sees an artifact.
            "an artifact": (self.WARDENS + self.OWN, "Zero Trinket", 1),
            "an enchantment": (self.WARDENS + self.OWN, "Authority of the Consuls", 0),
            # A Warden does not see itself enter ("another creature").
            "a Warden beside a Warden": (["Soul Warden"], "Essence Warden", 1),
            # Haliya sees herself.
            "Haliya alone": ([], "Haliya, Guided by Light", 1),
            # Devotion to white 3 (Heliod 1, Soul Warden 1, Haliya 1): Heliod
            # is no creature, and nothing sees him.
            "Heliod below his devotion": (["Soul Warden", "Haliya, Guided by Light"], "Heliod, Sun-Crowned", 0),
            # Archangel of Thune adds 2: devotion 5, a creature.
            "Heliod at his devotion": (["Soul Warden", "Haliya, Guided by Light", "Archangel of Thune"],
                                       "Heliod, Sun-Crowned", 2),
        }
        for label, (names, entering, expected) in cases.items():
            with self.subTest(label):
                context, board = self._board(names, entering)
                self.assertEqual(exporter.life_gain_entry_events(board[-1], board, context["profiles"],
                                                                 context["lifeGainEngine"]), expected)

    def test_a_lotus_is_an_artifact_haliya_sees(self):
        context, board = self._board(["Haliya, Guided by Light", "Soul Warden"])
        lotus = {"name": exporter.LOTUS_TOKEN, "kind": "spell", "combat": 0, "combatReadyTurn": 99}
        self.assertEqual(exporter.life_gain_entry_events(lotus, board + [lotus], context["profiles"],
                                                         context["lifeGainEngine"]), 1)

    def test_cast_events_count_reservoir_and_the_mana_sources_a_payment_used(self):
        everyone = ["Forbidden Orchard", "The Great Henge"] + self.WARDENS[:1] + ["Authority of the Consuls"] + self.OWN
        cases = {
            "Reservoir out": (["Aetherflux Reservoir"], [], 1),
            # The Reservoir being cast is not on the battlefield.
            "nothing out": ([], [], 0),
            "Henge tapped": (["The Great Henge"], ["The Great Henge"], 1),
            # The Spirit is an opponent's creature: Soul Warden and Authority
            # see it, Innkeeper, Guide and Haliya do not.
            "Orchard tapped": (everyone, ["Forbidden Orchard"], 2),
            # Henge and Orchard out but not used by this payment.
            "neither tapped": (everyone, [], 0),
            "all three": (everyone + ["Aetherflux Reservoir"], ["Forbidden Orchard", "The Great Henge"], 4),
        }
        for label, (names, used, expected) in cases.items():
            with self.subTest(label):
                context, board = self._board(names)
                self.assertEqual(exporter.life_gain_cast_events(used, board, context["lifeGainEngine"]), expected)


class LifeGainCounterHelperTests(unittest.TestCase):
    """One gain event's +1/+1 counters (LIFE_GAIN_ENGINE layer 2,
    life_gain_counters), each adding one to the creature's combat value, on
    turn 5. From the cards' text: Ajani's Pridemate, Essence Channeler,
    Exemplar of Light ("Whenever you gain life, put a +1/+1 counter on this
    creature."), Tigra, Feline Fury and Dr. Beverly Crusher (the same, on
    themselves); Archangel of Thune ("Whenever you gain life, put a +1/+1
    counter on each creature you control."); Heliod, Sun-Crowned ("Whenever
    you gain life, put a +1/+1 counter on target creature or enchantment you
    control.", a creature only at devotion to white 5) on the creature with
    the highest combat value among those the goldfish could declare as
    attackers now (on the battlefield since an earlier turn, and untapped),
    the first on the battlefield among equals, or on himself when none can;
    Dr. Beverly Crusher ("If you gaining life causes a triggered ability of a
    permanent you control to trigger, that ability triggers an additional
    time."). Ready: on the battlefield since an earlier turn.
    """

    TURN = 5

    def counters(self, board):
        """{name: counters placed} for one gain event on ``board``, a list of
        (name, ready) or (name, ready, tapped), in battlefield order."""
        names = [name for name, *_ in board]
        context = life_gain_context(names)
        profiles = context["profiles"]
        records = [{"name": name, "kind": "spell", "combat": profiles[name]["combat"],
                    "combatReadyTurn": self.TURN if ready else self.TURN + 1, "tapped": bool(rest and rest[0])}
                   for name, ready, *rest in board]
        exporter.life_gain_counters(records, profiles, context["lifeGainEngine"], self.TURN)
        return {record["name"]: record["combat"] - profiles[record["name"]]["combat"] for record in records}

    def test_counters_of_one_gain_event(self):
        cases = {
            "each grower once": ([("Ajani's Pridemate", True), ("Essence Channeler", True),
                                  ("Tigra, Feline Fury", False), ("Exemplar of Light", True)],
                                 {"Ajani's Pridemate": 1, "Essence Channeler": 1, "Tigra, Feline Fury": 1,
                                  "Exemplar of Light": 1}),
            # Crusher doubles every one, her own included.
            "Crusher doubles": ([("Ajani's Pridemate", True), ("Dr. Beverly Crusher", True)],
                                {"Ajani's Pridemate": 2, "Dr. Beverly Crusher": 2}),
            # Devotion to white 4 (Heliod 1, Archangel 2, Probe 2W 1): Heliod is
            # no creature and gets no Archangel counter; his own goes on the one
            # creature that can attack.
            "Archangel and Heliod": ([("Archangel of Thune", True), ("Probe 2W", False),
                                      ("Heliod, Sun-Crowned", True)],
                                     {"Archangel of Thune": 2, "Probe 2W": 1, "Heliod, Sun-Crowned": 0}),
            # The highest combat value among those that can attack: Probe Five
            # (5), not Probe Nine (8, cast this turn).
            "Heliod's target": ([("Heliod, Sun-Crowned", True), ("Probe Two", True), ("Probe Five", True),
                                 ("Probe Nine", False)],
                                {"Heliod, Sun-Crowned": 0, "Probe Two": 0, "Probe Five": 1, "Probe Nine": 0}),
            "Heliod alone": ([("Heliod, Sun-Crowned", True), ("Probe Five", False)],
                             {"Heliod, Sun-Crowned": 1, "Probe Five": 0}),
            # Probe Five is tapped (for mana): it cannot attack this turn.
            "Heliod skips a tapped creature": ([("Heliod, Sun-Crowned", True), ("Probe Two", True),
                                                ("Probe Five", True, True)],
                                               {"Heliod, Sun-Crowned": 0, "Probe Two": 1, "Probe Five": 0}),
            # Probe Three and Probe 2W both score 3: the first on the
            # battlefield. Devotion 2 (Heliod 1, Probe 2W 1).
            "Heliod's tie": ([("Heliod, Sun-Crowned", True), ("Probe Three", True), ("Probe 2W", True)],
                             {"Heliod, Sun-Crowned": 0, "Probe Three": 1, "Probe 2W": 0}),
            # Devotion 6 (Heliod 1, Probe WW 2, Probe WWW 3): Heliod is a
            # creature that can attack, and the highest (3 to 2).
            "Heliod a creature": ([("Heliod, Sun-Crowned", True), ("Probe WW", True), ("Probe WWW", False)],
                                  {"Heliod, Sun-Crowned": 1, "Probe WW": 0, "Probe WWW": 0}),
            # Two Heliod triggers under Crusher, both on Probe Nine.
            "Heliod and Crusher": ([("Heliod, Sun-Crowned", True), ("Dr. Beverly Crusher", True),
                                    ("Probe Nine", True)],
                                   {"Heliod, Sun-Crowned": 0, "Dr. Beverly Crusher": 2, "Probe Nine": 2}),
        }
        for label, (board, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.counters(board), expected)


class LifeGainEngineGoldfishTests(unittest.TestCase):
    """LIFE_GAIN_ENGINE (owner-approved 2026-11-30) through the goldfish loop.

    perpetual-bloom's shipped config. Each case is one simulate_goldfish_game
    run dealt by the goldfish's own mulligan (commander_mulligan_goldfish)
    from a pinned shuffle (ComboCheckSubstituteTests.pinned_deal): only the
    randomness is mocked, and each kept seven is one the keep rule keeps
    (asserted). The library's last card is the first draw, one a turn from
    turn 1; one land is played a turn. Card data as life_gain_context reads
    it. Kwia Vigorbloom: {3}{G}{W}{W}, combat 6 + 1 for Flying = 7; "Flying,
    vigilance, lifelink"; "Whenever you gain life, create a colorless
    artifact token named Lotus with "{T}, Sacrifice this token: Add three
    mana of any one color." This ability triggers only once each turn." The
    Ur-Dragon ({4}{W}{U}{B}{R}{G}), the commander where a case says so, is
    never cast: no source here makes blue, black or red. Command Towers make
    green or white. Combat: a creature card scores max(1, min(8, mana value))
    plus one for a listed keyword (Flying, Trample ...), from the turn after
    it is cast. availableMana counts a Lotus's three mana in the turn it is
    made and in every later turn it is still on the battlefield. Every
    expected curve is worked by hand from the cards and the plan's rules in
    the case's comment.
    """

    DECK_ID = "perpetual-bloom"
    TOWER = "Command Tower"

    def _deal(self, opening, library, commander="Kwia Vigorbloom", deck_data=None, deck_id=DECK_ID,
              assembly=False):
        """by_turn of one game (with ``assembly``, also the turn each
        KEY_COMBOS line of the deck was assembled, None if never):
        ``opening`` is the seven the mulligan keeps (asserted kept by the keep
        rule), ``library``'s last card the first draw."""
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        context = life_gain_context(decklist, commander=commander, deck_id=deck_id, deck_data=deck_data)
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        with patch.object(exporter.random, "shuffle", shuffle):
            by_turn, assembly_turn = exporter.simulate_goldfish_game(decklist, context, 6)
        if assembly:
            return by_turn, {line["name"]: turn for line, turn in zip(context["assemblyLines"], assembly_turn)}
        return by_turn

    def _curves(self, by_turn, *keys):
        curves = tuple([by_turn[turn][key] for turn in range(1, 11)] for key in keys)
        return curves[0] if len(curves) == 1 else curves

    @staticmethod
    def _draws(*cards, filler="Command Tower"):
        """A 92-card library whose draws on turns 1, 2, ... are ``cards``,
        then ``filler``."""
        return [filler] * (92 - len(cards)) + list(reversed(cards))

    @staticmethod
    def _combo_deck(names, pieces):
        """Deck data with one combo win condition of ``pieces``."""
        return {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(names)],
                "winConditions": [{"kind": "combo", "pieces": list(pieces)}]}

    def _warden_and_kwia(self, probe, deck_id=DECK_ID):
        """Kept seven: Soul Warden, five towers and Utopia Sprawl (never
        cast: no Forest); draws: towers, ``probe`` on turn 6."""
        return self._deal(["Soul Warden"] + [self.TOWER] * 5 + ["Utopia Sprawl"],
                          self._draws(*[self.TOWER] * 5, probe), deck_id=deck_id)

    def test_kwias_lotus_comes_once_a_turn(self):
        # Turn 1: a tower, Soul Warden ({W}, combat 1). Turns 2-5: the Warden
        # attacks: damage 1, 2, 3, 4; mana 2, 3, 4, 5. Turn 6: the sixth land
        # (a tower drawn on turn 1); Kwia takes the six towers; she enters, the
        # Warden gains, and the gain makes a Lotus (6 + 3 = 9). Probe 2W
        # ({2}{W}), drawn that turn, is paid with the Lotus (three white); it
        # enters, the Warden gains again, and Kwia makes no second Lotus (12 if
        # she did). The Warden attacks: 5. Turn 7: seven towers; the Warden 1,
        # Kwia 7 and Probe 2W 3 attack: 16; Kwia's lifelink makes a Lotus, never
        # spent: 7 + 3 = 10. Turn 8: 8 towers, the Lotus kept and a new one:
        # 8 + 3 + 3 = 14, damage 27. Turn 9: 9 + 6 + 3 = 18, 38. Turn 10:
        # 10 + 9 + 3 = 22, 49.
        self.assertEqual(self._curves(self._warden_and_kwia("Probe 2W"), "availableMana", "cumulativeDamage"),
                         ([1, 2, 3, 4, 5, 9, 10, 14, 18, 22], [0, 1, 2, 3, 4, 5, 16, 27, 38, 49]))

    def test_a_lotus_makes_three_mana_of_one_colour(self):
        # As the case above, with the creature drawn on turn 6 paid only with
        # the Lotus. Probe 2W ({2}{W}): one colour pays it; it attacks from
        # turn 7: 5 + 1 + 7 + 3 = 16, then 11 a turn. Probe GW ({G}{W}): one
        # colour cannot pay both; it waits for turn 7's towers (its entry
        # then makes turn 7's Lotus) and attacks from turn 8: 5 + 1 + 7 = 13,
        # then 1 + 7 + 2 = 10 a turn.
        for probe, damage in (("Probe 2W", [0, 1, 2, 3, 4, 5, 16, 27, 38, 49]),
                              ("Probe GW", [0, 1, 2, 3, 4, 5, 13, 23, 33, 43])):
            with self.subTest(probe):
                self.assertEqual(self._curves(self._warden_and_kwia(probe), "cumulativeDamage"), damage)

    def test_a_deck_without_an_entry_plays_the_same_hand_without_the_engine(self):
        # The first case's game under a deck id with no LIFE_GAIN_ENGINE
        # entry: no Lotus. Turn 6: Kwia takes the six towers and Probe 2W
        # waits for turn 7 (combat 3 from turn 8). Mana is the towers alone,
        # 1 to 10. Damage: the Warden 1 a turn from turn 2 (1 to 5 by turn 6);
        # turn 7 the Warden and Kwia, 1 + 7: 13; then 1 + 7 + 3 = 11 a turn.
        self.assertEqual(
            self._curves(self._warden_and_kwia("Probe 2W", deck_id="synthetic-no-engine"),
                         "availableMana", "cumulativeDamage"),
            ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [0, 1, 2, 3, 4, 5, 13, 24, 35, 46]))

    def test_a_gain_as_a_spell_is_cast_comes_before_it_resolves(self):
        # Kept seven: Aetherflux Reservoir ({4}), Ajani's Pridemate ({1}{W},
        # combat 2) and five towers; towers after. The Pridemate on turn 2,
        # the Reservoir on turn 4 (neither is out as it is cast). Turn 6: Kwia
        # is cast from the command zone, a spell the Reservoir sees; its gain
        # comes before she resolves, so the Pridemate gets a counter (3) and
        # she makes no Lotus (9 mana if she saw it). From turn 7 her lifelink
        # makes a Lotus a turn, never spent, and a counter after combat.
        # Mana: the towers, 1 to 6; then 7 + 3, 8 + 3 + 3, 9 + 6 + 3,
        # 10 + 9 + 3. Damage: the Pridemate's 2 on turns 3-5 (2, 4, 6), 3 on
        # turn 6 (9), then 3 + 7 (19), 4 + 7 (30), 5 + 7 (42), 6 + 7 (55).
        by_turn = self._deal(["Aetherflux Reservoir", "Ajani's Pridemate"] + [self.TOWER] * 5, self._draws())
        self.assertEqual(self._curves(by_turn, "availableMana", "cumulativeDamage"),
                         ([1, 2, 3, 4, 5, 6, 10, 14, 18, 22], [0, 0, 2, 4, 6, 9, 19, 30, 42, 55]))

    def test_forbidden_orchard_gains_once_for_the_cast_its_mana_pays(self):
        # The Ur-Dragon. Kept seven: Forbidden Orchard, two Plains, Soul
        # Warden, Ajani's Pridemate and two Probe Nines ({9}, never cast with
        # three lands); draws: a Probe Nine, Probe W Relic ({W}), Probe G Relic
        # ({G}), Probe Nines. Lands: the Orchard on turn 1 (two new colours),
        # the Plains after. Turn 1: the Orchard pays for the Warden, which is
        # not out for its Spirit. Turn 2: the Pridemate (cast before the Relic,
        # a cheaper card of the same rank) takes both lands; the Orchard's
        # Spirit comes before it is out, and its own entry, seen by the Warden,
        # gives it a counter (3). Turn 3: Probe G Relic first (by name), which
        # only the Orchard can pay: the Spirit, the Warden's gain, a counter
        # (4); then Probe W Relic, paid by a Plains: the Orchard is not tapped
        # again, so no gain. Damage: the Warden 1 on turn 2; then the Warden 1
        # and the Pridemate 4 a turn: 1, 6, 11 ... 41.
        library = self._draws("Probe Nine", "Probe W Relic", "Probe G Relic", filler="Probe Nine")
        by_turn = self._deal(["Forbidden Orchard", "Plains", "Plains", "Soul Warden", "Ajani's Pridemate",
                              "Probe Nine", "Probe Nine"], library, commander="The Ur-Dragon")
        self.assertEqual(self._curves(by_turn, "cumulativeDamage"), [0, 1, 6, 11, 16, 21, 26, 31, 36, 41])

    def test_the_great_henge_gains_once_per_tap(self):
        # The Ur-Dragon. Kept seven: Tigra, Feline Fury ({1}{G}, combat 2 + 1
        # for Trample; "Whenever you gain life, put a +1/+1 counter on
        # Tigra."), The Great Henge ({7}{G}{G}, its cost reduction not
        # modelled; "{T}: Add {G}{G}. You gain 2 life.") and five Forests;
        # draws: Forests on turns 1-4, Probe Eight ({8}) on turn 5, Forests on
        # turns 6 and 7, a Probe G Bear ({G}, combat 1) on turns 8 and 9,
        # Forests after. Tigra on turn 2, attacking for 3 from turn 3. Turn 8:
        # Probe Eight takes the eight Forests, so the Bear drawn that turn
        # waits. Turn 9: the Henge, a mana source cast first, takes the nine
        # Forests; the first Bear is paid with one of its two mana: one gain,
        # one counter on Tigra (4); the second Bear is paid with the other
        # mana, already made: no second gain. Damage: Tigra 3 a turn on turns
        # 3-8 (3 ... 18); turn 9 Tigra 4 and Probe Eight 8 (30); turn 10 also
        # both Bears, 4 + 8 + 1 + 1 (44): so both Bears resolved.
        library = self._draws("Forest", "Forest", "Forest", "Forest", "Probe Eight", "Forest", "Forest",
                              "Probe G Bear", "Probe G Bear", filler="Forest")
        by_turn = self._deal(["Tigra, Feline Fury", "The Great Henge"] + ["Forest"] * 5, library,
                             commander="The Ur-Dragon")
        self.assertEqual(self._curves(by_turn, "cumulativeDamage"), [0, 0, 3, 6, 9, 12, 15, 18, 30, 44])

    def test_the_combo_checks_reading_of_the_great_henge_gains_nothing(self):
        # A combo line of one piece, Probe Twelve Combo ({12}, an instant kept
        # in the hand). The Ur-Dragon. Kept seven: Sol Ring, Tigra, Feline
        # Fury, The Great Henge, the piece and three Forests; Forests after.
        # Turn 1: Sol Ring ({1}; "{T}: Add {C}{C}."). Turn 2: Tigra (combat 3
        # from turn 3). Turn 7: seven Forests and Sol Ring's two pay the
        # Henge's nine. Turn 8: eight Forests, Sol Ring and the Henge make 12,
        # nothing is cast, and the check after combat pays {12} on trial with
        # the Henge's two (ten without them): combo by turn 8, the Henge never
        # tapped for a cast, no gain. Damage: Tigra 3 a turn from turn 3.
        opening = ["Sol Ring", "Tigra, Feline Fury", "The Great Henge", "Probe Twelve Combo"] + ["Forest"] * 3
        library = self._draws(filler="Forest")
        by_turn = self._deal(opening, library, commander="The Ur-Dragon",
                             deck_data=self._combo_deck(opening + library, ["Probe Twelve Combo"]))
        self.assertEqual(self._curves(by_turn, "comboLethal", "cumulativeDamage"),
                         ([0, 0, 0, 0, 0, 0, 0, 1, 1, 1], [0, 0, 3, 6, 9, 12, 15, 18, 21, 24]))

    def test_the_combo_checks_reading_of_the_orchard_gains_nothing(self):
        # A combo line of one piece, Probe Combo A ({1}{G}, an instant kept in
        # the hand), drawn on turn 4. The Ur-Dragon. Kept seven as in the
        # Orchard case: the Warden on turn 1 and the Pridemate (3) on turn 2.
        # Turn 3: nothing to cast. Turn 4: nothing is cast; the check after
        # combat pays {1}{G} on trial with the Orchard (the only green) and a
        # Plains: combo by turn 4, no Spirit, no gain, the Pridemate stays at
        # 3. Damage: the Warden 1 on turn 2, then 1 + 3 a turn: 1, 5, 9 ... 33.
        opening = ["Forbidden Orchard", "Plains", "Plains", "Soul Warden", "Ajani's Pridemate",
                   "Probe Nine", "Probe Nine"]
        library = self._draws("Probe Nine", "Probe Nine", "Probe Nine", "Probe Combo A", filler="Probe Nine")
        by_turn = self._deal(opening, library, commander="The Ur-Dragon",
                             deck_data=self._combo_deck(opening + library, ["Probe Combo A"]))
        self.assertEqual(self._curves(by_turn, "comboLethal", "cumulativeDamage"),
                         ([0, 0, 0, 1, 1, 1, 1, 1, 1, 1], [0, 1, 5, 9, 13, 17, 21, 25, 29, 33]))

    def test_haliya_gains_as_kwias_lotus_enters(self):
        # Kept seven: five towers, Ajani's Pridemate and Haliya, Guided by
        # Light ({2}{W}, combat 3); towers after. The Pridemate on turn 2;
        # Haliya on turn 3, whose own entry gains (3). Turn 6: Kwia enters,
        # Haliya gains, the gain makes a Lotus, and Haliya gains again as the
        # Lotus enters: two counters (5). From turn 7 Kwia's lifelink does the
        # same after combat: two counters a turn. Damage: the Pridemate 3 on
        # turn 3 (3); with Haliya's 3, 6 on turns 4 and 5 (9, 15); 5 + 3 on
        # turn 6 (23); then 5 + 3 + 7 (38), 7 + 3 + 7 (55), 9 + 3 + 7 (74),
        # 11 + 3 + 7 (95).
        by_turn = self._deal([self.TOWER] * 5 + ["Ajani's Pridemate", "Haliya, Guided by Light"], self._draws())
        self.assertEqual(self._curves(by_turn, "cumulativeDamage"), [0, 0, 3, 9, 15, 23, 38, 55, 74, 95])

    def test_a_lotus_made_in_combat_pays_the_combo_check_after_combat(self):
        # A combo line of one piece, Probe Big Combo ({9}, an instant kept in
        # the hand). Kept seven: five towers, the piece and Utopia Sprawl
        # (never cast: no Forest); towers after. Kwia on turn 6, with nothing that gains: mana 1 to 6.
        # Turn 7: seven towers, two short of {9}; Kwia's lifelink in combat
        # makes a Lotus (7 + 3 = 10), and the check after combat pays {9} with
        # it on trial: combo by turn 7 (by turn 8 if the check could not read
        # it). The check spends nothing: turn 8 reads 8 towers, that Lotus and
        # the turn's new one, 8 + 3 + 3 = 14 (11 if the check had spent it);
        # then 9 + 6 + 3 = 18 and 10 + 9 + 3 = 22.
        opening = [self.TOWER] * 5 + ["Probe Big Combo", "Utopia Sprawl"]
        library = self._draws()
        by_turn = self._deal(opening, library, deck_data=self._combo_deck(opening + library, ["Probe Big Combo"]))
        self.assertEqual(self._curves(by_turn, "comboLethal", "availableMana"),
                         ([0, 0, 0, 0, 0, 0, 1, 1, 1, 1], [1, 2, 3, 4, 5, 6, 10, 14, 18, 22]))

    def test_a_lotus_made_in_combat_pays_the_assembly_check_after_combat(self):
        # perpetual-bloom's KEY_COMBOS line "Heliod Ballista" (Heliod,
        # Sun-Crowned and Walking Ballista; the deck's other two lines need
        # Emiel the Blessed or Archangel of Thune and are not built here).
        # Kept seven: Serra Ascendant ({W}, combat 1, lifelink), Heliod ({2}{W})
        # and five towers; draws: towers on turns 1-5, Ranger-Captain of Eos
        # on turn 6 ({1}{W}{W}; "When this creature enters, you may search
        # your library for a creature card with mana value 1 or less ... put
        # it into your hand"; the deck's tags: tutor, a creature of mana value
        # 1 or less), towers after; Walking Ballista (mana value 0) at the
        # bottom. The goldfish keeps the tutor in the hand; the check pays its
        # cast. Serra on turn 1, Heliod on turn 3. Until turn 6 no card in the
        # hand can fetch the Ballista: no assembly. Turn 6: Kwia takes the six
        # towers; Serra's lifelink in combat makes a Lotus (Kwia is out), and
        # the assembly check after combat pays Ranger-Captain's {1}{W}{W} with
        # its three white: assembled on turn 6 (turn 7 if the check could not
        # read it: seven towers). The check spends nothing: turn 6 reads
        # 6 + 3 = 9, and turn 7 reads seven towers, that Lotus and turn 7's
        # own (Kwia and Serra attack): 7 + 3 + 3 = 13 (10 if it had spent it).
        opening = ["Serra Ascendant", "Heliod, Sun-Crowned"] + [self.TOWER] * 5
        library = self._draws(*[self.TOWER] * 5, "Ranger-Captain of Eos")
        library[0] = "Walking Ballista"
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(opening + library)
                                  if name != "Ranger-Captain of Eos"]
                     + [{"name": "Ranger-Captain of Eos", "primary_role": "tutor", "tutor_targets": ["creature"],
                         "tutor_mv_cap": 1}]}
        by_turn, assembled = self._deal(opening, library, deck_data=deck_data, assembly=True)
        self.assertEqual((assembled, self._curves(by_turn, "availableMana")[5:7]),
                         ({"Heliod Ballista": 6}, [9, 13]))

    def test_without_a_combat_gain_the_assembly_waits(self):
        # The case above with Probe G Bear ({G}, combat 1, no lifelink) in
        # Serra Ascendant's place. Turn 6: Kwia ({3}{G}{W}{W}) takes all six
        # towers and the Bear's hit gains nothing (Kwia cast this turn does
        # not attack; Heliod, devotion to white 3, is no creature): no Lotus,
        # no mana for Ranger-Captain, no assembly; turn 6 reads 6. Turn 7:
        # seven towers pay it: assembled on turn 7; Kwia's lifelink in combat
        # makes that turn's Lotus: 7 + 3 = 10.
        opening = ["Probe G Bear", "Heliod, Sun-Crowned"] + [self.TOWER] * 5
        library = self._draws(*[self.TOWER] * 5, "Ranger-Captain of Eos")
        library[0] = "Walking Ballista"
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(opening + library)
                                  if name != "Ranger-Captain of Eos"]
                     + [{"name": "Ranger-Captain of Eos", "primary_role": "tutor", "tutor_targets": ["creature"],
                         "tutor_mv_cap": 1}]}
        by_turn, assembled = self._deal(opening, library, deck_data=deck_data, assembly=True)
        self.assertEqual((assembled, self._curves(by_turn, "availableMana")[5:7]),
                         ({"Heliod Ballista": 7}, [6, 10]))

    def test_heliods_counter_goes_to_a_creature_that_can_still_attack(self):
        # Heliod below his devotion (Heliod 1, Soul Warden 1, the Pridemate 1).
        # The Ur-Dragon. Kept seven: Soul Warden, Transdimensional Bovine
        # ({2}{G}, combat 3 + 1 for Flying; "{T}: Add two mana of any one
        # color."), Heliod and four towers; draws: towers, Ajani's Pridemate
        # on turn 4. Turn 1 the Warden; turn 3 the Bovine (a mana source,
        # cast before Heliod). Turn 4: Heliod takes three towers; the
        # Pridemate takes the fourth and the Bovine, which is tapped. The
        # Warden's gain: the Pridemate's own counter (3), and Heliod's goes on
        # the Warden (2), the one creature that can still attack (not the
        # tapped Bovine, 4). Damage: the Warden 1 on turns 2 and 3 (1, 2), 2 on
        # turn 4 (4); from turn 5 the Warden 2, the Bovine 4, Heliod 3 (the
        # attack rule ignores devotion) and the Pridemate 3: 12 a turn.
        library = self._draws(self.TOWER, self.TOWER, self.TOWER, "Ajani's Pridemate")
        by_turn = self._deal(["Soul Warden", "Transdimensional Bovine", "Heliod, Sun-Crowned"] + [self.TOWER] * 4,
                             library, commander="The Ur-Dragon")
        self.assertEqual(self._curves(by_turn, "cumulativeDamage"), [0, 1, 2, 4, 16, 28, 40, 52, 64, 76])

    def test_a_counter_placed_before_combat_adds_to_that_combat(self):
        # Layer 2. The Ur-Dragon. Kept seven: Soul Warden, Ajani's Pridemate
        # ({1}{W}, combat 2) and five towers; draws: towers, Probe 2W on turn
        # 4. Turn 1 the Warden; turn 2 the Pridemate: the Warden sees it
        # enter, and the gain gives it a counter (3). Turn 4: Probe 2W enters
        # before combat; the gain gives the Pridemate a second counter, and it
        # attacks for 4 that turn. Damage: 1 on turn 2; 1 + 3 on turn 3 (5);
        # 1 + 4 on turn 4 (10); then 1 + 4 + 3 = 8 a turn (18 ... 58).
        by_turn = self._deal(["Soul Warden", "Ajani's Pridemate"] + [self.TOWER] * 5,
                             self._draws(self.TOWER, self.TOWER, self.TOWER, "Probe 2W"), commander="The Ur-Dragon")
        self.assertEqual(self._curves(by_turn, "cumulativeDamage"), [0, 1, 5, 10, 18, 26, 34, 42, 50, 58])

    def test_each_lifelink_attacker_is_one_gain_after_its_damage(self):
        # Layer 2, no Warden. The Ur-Dragon. Kept seven: Serra Ascendant ({W},
        # combat 1, lifelink), Ajani's Pridemate (combat 2), Enduring
        # Innocence ({1}{W}{W}, combat 3, lifelink) and four towers. Serra on
        # turn 1, the Pridemate on turn 2, Innocence on turn 3. Each lifelink
        # attacker's damage is one gain, one counter on the Pridemate, after
        # the damage: turn 2 Serra (1), Pridemate to 3; turn 3 Serra and the
        # Pridemate (1 + 3: 5), Pridemate to 4; from turn 4 two lifelink
        # attackers, two counters a turn after the damage: 1 + 4 + 3 = 8 (13),
        # Pridemate to 6; 10 (23), to 8; 12 (35), 14 (49), 16 (65), 18 (83),
        # 20 (103).
        by_turn = self._deal(["Serra Ascendant", "Ajani's Pridemate", "Enduring Innocence"] + [self.TOWER] * 4,
                             self._draws(), commander="The Ur-Dragon")
        self.assertEqual(self._curves(by_turn, "cumulativeDamage"), [0, 1, 5, 13, 23, 35, 49, 65, 83, 103])

    def test_crusher_doubles_counters_and_makes_no_second_lotus(self):
        # Layer 2. Kept seven: Soul Warden, Dr. Beverly Crusher ({2}{W},
        # combat 3) and five towers; draws: towers, Probe 2W on turn 6. The
        # Warden on turn 1; Crusher on turn 3: the Warden's gain triggers her
        # counter twice (5). Turn 6: Kwia enters, the Warden gains: one Lotus
        # (her trigger is doubled, but she makes a Lotus once each turn) and
        # two counters (7); Probe 2W, paid with the Lotus, enters: two more
        # (9). Mana as in the first case: 9 on turn 6 (12 with a second
        # Lotus), then 10, 14, 18, 22. Damage: the Warden 1 on turns 2 and 3
        # (1, 2); with Crusher 5 on turns 4 and 5 (8, 14); 1 + 9 on turn 6
        # (24); from turn 7 also Kwia 7 and Probe 2W 3, Kwia's lifelink adding
        # two counters a turn after combat: 1 + 9 + 7 + 3 = 20 (44), then 22
        # (66), 24 (90), 26 (116).
        by_turn = self._deal(["Soul Warden", "Dr. Beverly Crusher"] + [self.TOWER] * 5,
                             self._draws(*[self.TOWER] * 5, "Probe 2W"))
        self.assertEqual(self._curves(by_turn, "availableMana", "cumulativeDamage"),
                         ([1, 2, 3, 4, 5, 9, 10, 14, 18, 22], [0, 1, 2, 8, 14, 24, 44, 66, 90, 116]))

    def test_each_opponent_casts_one_spell_per_turn_cycle(self):
        # The opponents' rule: at the start of each of our turns, three
        # opponent spells, each on a different opponent's turn. Kept seven:
        # Sunscorch Regent ({3}{W}{W}, combat 5 + 1 for Flying = 6; "Whenever
        # an opponent casts a spell, put a +1/+1 counter on this creature and
        # you gain 1 life."), five towers and Utopia Sprawl (never cast: no
        # Forest); towers after. The
        # Regent on turn 5; Kwia on turn 6 (the sixth land drawn). From turn 6
        # the Regent, out before the turn, gets three counters a turn: it
        # attacks for 9 on turn 6, then 12, 15, 18, 21, beside Kwia's 7 from
        # turn 7: damage 9, 28, 50, 75, 103. From turn 7 each of the three
        # gains comes on its own opponent's turn with Kwia out: three Lotuses
        # before the turn, and her lifelink makes a fourth in combat. None is
        # spent: turn 7 reads 7 + 9 + 3 = 19; turn 8, 8 + 12 kept + 9 + 3 =
        # 32; then 9 + 24 + 12 = 45 and 10 + 36 + 12 = 58.
        by_turn = self._deal(["Sunscorch Regent"] + [self.TOWER] * 5 + ["Utopia Sprawl"], self._draws())
        self.assertEqual(self._curves(by_turn, "availableMana", "cumulativeDamage"),
                         ([1, 2, 3, 4, 5, 6, 19, 32, 45, 58], [0, 0, 0, 0, 0, 9, 28, 50, 75, 103]))

    def test_the_lotus_profile_has_the_decks_token_type_line(self):
        # The deck's tokens[] record of Kwia's Lotus (compute_tokens.py, from
        # Scryfall) against the profile the engine builds for it.
        root = Path(__file__).resolve().parent.parent
        tokens = json.loads((root / "data" / "commanders" / self.DECK_ID / "deck.json").read_text())["tokens"]
        record = next(token for token in tokens if token["name"] == exporter.LOTUS_TOKEN)
        profile = life_gain_context(["Command Tower"])["profiles"][exporter.LOTUS_TOKEN]
        self.assertEqual((profile["typeLine"], profile["manaOnce"] and len(profile["manaOnce"])),
                         (record["type_line"], 3))


class LifeGainEngineTableGuardTests(unittest.TestCase):
    """LIFE_GAIN_ENGINE["perpetual-bloom"] against the deck as it stands.

    The guard (problems) reads each deck card's text as
    data/card-metadata.json holds it: the front face, and a back face only
    where the metadata keeps one (a modal card with a land back); reminder
    text included (a Food or extort reminder counts). It fails, naming the
    card, when a deck card has a second face or half the metadata does not
    hold (a transform or modal card, or a name with " // ", with no
    back_face; a "//" in its mana cost), until that face is read by hand
    onto REVIEWED, whose lines the guard then reads as the card's (a face
    line identical to one of the metadata's lines is that line); the deck
    has none today. An ability is one line of that text. It gains life or
    reacts to it when it says "lifelink"; "gain", "gains", "gained" or
    "gaining" and "life" within one sentence, in either order ("life you
    gained"); "life total" or "life totals"; "life than" ("more life than
    an opponent"); "N or more life" or "N or less life"; "exactly N life";
    or starts "Pay N life:". Each such ability is covered, on its own, by a
    credited line or a listed line:
      * a credited line: the one line of the metadata's text of a credited
        card that its key's wording (COVERS, read off the cards' text;
        matched without reminder text) occurs in; a key's wording in no
        line or in two lines of a card fails. The goldfish plays the front
        face, so no key credits a reviewed face's line;
      * a listed line: the one line of a card that a notCredited fragment of
        that card occurs in, under a reason that is not blank; a fragment in
        no line, in two lines, or in a credited line fails.
    INDIRECT, kept by hand, names each ability the engine reads or its
    counters feed whose line has no life wording, as (card, the fragment
    that line must hold, the key that credits it or None): each, for a card
    in the deck today, is bound to that line, credited there by that key or
    listed there. A card cut from the deck drops out of every check but
    one: a credited or listed card no longer in the deck fails, so the
    table follows the swap. Through the deck's goldfish context, the listed
    cards whose reason starts "never cast" are never cast, and every
    credited card that is not a land can be cast. A deck card whose cost
    holds a {C} pip fails (COLOURLESS) until its export is measured and the
    note put on REVIEWED: a Lotus (three mana of one of the commander's
    colours) cannot pay it, and the payment search's rejection of a pip no
    source makes slows sharply as one-colour Lotuses pile up. A table key
    the guard does not know fails too. A REVIEWED entry fails, and lifts
    nothing, unless its card is in the deck, it holds faceLines or
    colourless and no other key, its faceLines is a non-empty tuple or list
    of non-blank strings on a card the face check refuses, and its
    colourless is a non-blank note on a card whose cost holds {C}.

    The live deck (data/commanders/perpetual-bloom/deck.json,
    data/card-metadata.json) is the positive check; the negative cases run
    on FIXTURE_CARDS and FIXTURE_TABLE, so a swap cannot change them.
    """

    DECK_ID = "perpetual-bloom"
    LIFE_TEXT = re.compile(
        r"\blifelink\b|\bgain(?:s|ed|ing)?\b[^.\n]*\blife\b|\blife\b[^.\n]*\bgain(?:s|ed|ing)?\b"
        r"|\blife totals?\b|\blife than\b|\b\d+ or (?:more|less) life\b|\bexactly \d+ life\b|^Pay \d+ life:",
        re.IGNORECASE)
    # Cards a check below refuses, accepted once read by hand (none today),
    # as {card: {key: value}}: "faceLines", a non-empty tuple or list of the
    # ability lines, as printed, of a face or half data/card-metadata.json
    # does not hold, on a card the face check refuses; "colourless", the note
    # of the export measured with that {C}-cost card in the deck. The
    # goldfish plays the front face, so no key credits a face line: a life
    # line among faceLines is covered only by a notCredited fragment.
    REVIEWED: dict = {}
    COVERS = {
        "lotusMaker": r"^Whenever you gain life, create a colorless artifact token named Lotus",
        "anyCreatureEnters": r"^Whenever another creature enters, you (?:may )?gain 1 life",
        "ownCreatureEnters": r"^Whenever another creature you control enters, you gain 1 life",
        "creatureOrArtifactEnters": r"^Whenever \S.* or another creature or artifact you control enters, you gain",
        "opponentCreatureEnters": r"^Whenever a creature an opponent controls enters, you gain 1 life",
        "castGain": r"^Whenever you cast a spell, you gain",
        "manaGain": r"^\{T\}: Add [^.]*\. You gain \d+ life",
        "manaOpponentCreature": r"^Whenever you tap this land for mana, target opponent creates",
        "lifelinkNames": r"^(?:[^,:]+, )*lifelink(?:, [^,:]+)*$",
        "selfCounters": r"^Whenever you gain life, put a \+1/\+1 counter on (?!each |target )",
        "teamCounters": r"^Whenever you gain life, put a \+1/\+1 counter on each creature you control",
        "targetCounters": r"^Whenever you gain life, put a \+1/\+1 counter on target creature",
        "triggerDoubler": r"^If you gaining life causes a triggered ability of a permanent you control to trigger",
        "opponentCastCounters": (r"^Whenever an opponent casts a spell, put a \+1/\+1 counter on this creature and "
                                 r"you gain 1 life"),
    }
    COLOURLESS = ("a {C} pip in its cost: a Lotus cannot pay it, and the payment search slows sharply with many "
                  "Lotuses; measure the export before adding such a card")
    # perpetual-bloom's abilities with no life wording that the engine reads
    # or its counters feed: Forbidden Orchard's Spirit (the Wardens and
    # Authority of the Consuls see it); the draws from the counters the
    # engine puts; and the plan's not-credited abilities with no life
    # wording (Innkeeper's Treasure, Guide of Souls' energy, Castle
    # Ardenvale's token).
    INDIRECT = (
        ("Forbidden Orchard", "target opponent creates a 1/1 colorless Spirit", "manaOpponentCreature"),
        ("Mikey & Leo, Chaos & Order", "Whenever you put a counter on a creature you control, draw a card", None),
        ("Kutzil, Malamet Exemplar", "deals combat damage to a player, draw a card", None),
        ("Exemplar of Light", "counters on this creature, draw a card", None),
        ("Prosperous Innkeeper", "create a Treasure token", None),
        ("Guide of Souls", "you may pay {E}{E}{E}", None),
        ("Castle Ardenvale", "Create a 1/1 white Human creature token", None),
    )

    # The negative cases' cards, made up for this guard (texts after real
    # cards: a Warden, Heliod, Exemplar of Light, Forbidden Orchard, Dawn of
    # Hope, Kwia).
    FIXTURE_CARDS = {
        "Fixture Commander": {"type_line": "Legendary Creature — Test", "mana_cost": "{2}{G}{W}", "cmc": 4.0,
                              "colors": ["G", "W"], "oracle_text": (
            "Flying, vigilance, lifelink\nWhenever you gain life, create a colorless artifact token named Lotus "
            "with \"{T}, Sacrifice this token: Add three mana of any one color.\" This ability triggers only "
            "once each turn.")},
        "Fixture Warden": {"type_line": "Creature — Test", "mana_cost": "{W}", "cmc": 1.0, "colors": ["W"],
                           "oracle_text": "Whenever another creature enters, you gain 1 life."},
        "Fixture God": {"type_line": "Legendary Enchantment Creature — God", "mana_cost": "{2}{W}", "cmc": 3.0,
                        "colors": ["W"], "oracle_text": (
            "Indestructible\nWhenever you gain life, put a +1/+1 counter on target creature or enchantment you "
            "control.\n{1}{W}: Another target creature gains lifelink until end of turn.")},
        "Fixture Exemplar": {"type_line": "Creature — Angel", "mana_cost": "{2}{W}{W}", "cmc": 4.0,
                             "colors": ["W"], "oracle_text": (
            "Flying\nWhenever you gain life, put a +1/+1 counter on this creature.\nWhenever you put one or more "
            "+1/+1 counters on this creature, draw a card. This ability triggers only once each turn.")},
        "Fixture Orchard": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "colors": [], "oracle_text": (
            "{T}: Add one mana of any color.\nWhenever you tap this land for mana, target opponent creates a 1/1 "
            "colorless Spirit creature token.")},
        "Fixture Dawn": {"type_line": "Enchantment", "mana_cost": "{1}{W}", "cmc": 2.0, "colors": ["W"],
                         "oracle_text": (
            "Whenever you gain life, you may pay {2}. If you do, draw a card.\n{3}{W}: Create a 1/1 white Soldier "
            "creature token with lifelink.")},
        "Plains": CARDS["Plains"],
    }
    FIXTURE_TABLE = {
        "lotusMaker": "Fixture Commander",
        "anyCreatureEnters": {"Fixture Warden"},
        "manaOpponentCreature": {"Fixture Orchard"},
        "lifelinkNames": {"Fixture Commander"},
        "selfCounters": {"Fixture Exemplar"},
        "targetCounters": {"Fixture God"},
        "notCredited": (
            ("the goldfish activates none", (
                ("Fixture God", "Fixture God's lifelink ability", ("Another target creature gains lifelink",)),
                ("Fixture Dawn", "Fixture Dawn's Soldier", ("Create a 1/1 white Soldier creature token",)),
            )),
            ("cards drawn are a later layer", (
                ("Fixture Dawn", "Fixture Dawn's draw", ("Whenever you gain life, you may pay {2}",)),
                ("Fixture Exemplar", "Fixture Exemplar's draw", ("counters on this creature, draw a card",)),
            )),
        ),
    }
    FIXTURE_INDIRECT = (
        ("Fixture Orchard", "target opponent creates a 1/1 colorless Spirit", "manaOpponentCreature"),
        ("Fixture Exemplar", "counters on this creature, draw a card", None),
    )

    @classmethod
    def problems(cls, deck, metadata, config, indirect, reviewed=None) -> dict:
        """What the guard finds, by kind; every list empty when the table
        covers the deck. ``reviewed``: REVIEWED by default."""
        reviewed = cls.REVIEWED if reviewed is None else reviewed
        in_deck = {deck["commander"]} | {card["name"] for card in deck["decklist"]}
        credited = {key: (({config[key]} if isinstance(config[key], str) else set(config[key])) - {""}
                          if key in config else set()) for key in cls.COVERS}
        entries = [(reason, name, fragment) for reason, group in config["notCredited"]
                   for name, _, fragments in group for fragment in fragments]

        def metadata_lines(name):
            meta = metadata[name]
            text = (meta.get("oracle_text") or "") + "\n" + ((meta.get("back_face") or {}).get("oracle_text") or "")
            return [line.strip() for line in text.split("\n") if line.strip()]

        def face_refused(name):
            meta = metadata[name]
            return ("//" in (meta.get("mana_cost") or "")
                    or ((meta.get("layout") in ("transform", "modal_dfc") or " // " in name)
                        and not meta.get("back_face")))

        refused_entries, accepted = [], {}
        for name, entry in sorted(reviewed.items()):
            if name not in in_deck:
                refused_entries.append(f"{name}: not in the deck")
                continue
            found = []
            unknown = sorted(set(entry) - {"faceLines", "colourless"})
            if unknown:
                found.append(f"{name}: unknown keys {unknown}")
            if not {"faceLines", "colourless"} & set(entry):
                found.append(f"{name}: neither faceLines nor colourless")
            if "faceLines" in entry:
                face = entry["faceLines"]
                if not (isinstance(face, (tuple, list)) and face
                        and all(isinstance(line, str) and line.strip() for line in face)):
                    found.append(f"{name}: faceLines is not a non-empty tuple or list of non-blank strings")
                elif not face_refused(name):
                    found.append(f"{name}: faceLines on a card the face check does not refuse")
            if "colourless" in entry:
                note = entry["colourless"]
                if not (isinstance(note, str) and note.strip()):
                    found.append(f"{name}: colourless is not a non-blank note")
                elif "{C}" not in (metadata[name].get("mana_cost") or ""):
                    found.append(f"{name}: colourless on a card whose cost holds no {{C}}")
            refused_entries += found
            if not found:
                accepted[name] = entry

        def lines(name):
            # A face line identical to a metadata line is that line.
            own = metadata_lines(name)
            return own + [line.strip() for line in accepted.get(name, {}).get("faceLines", ())
                          if line.strip() not in own]

        def key_lines(key, name):
            # The metadata's lines only: no key credits a face line.
            return [line for line in metadata_lines(name)
                    if re.search(cls.COVERS[key], exporter.strip_reminder_text(line).strip(), re.IGNORECASE)]

        def fragment_lines(name, fragment):
            return [line for line in lines(name) if fragment in line]

        credited_lines: dict = defaultdict(set)
        credits = []
        for key in cls.COVERS:
            for name in sorted(credited[key] & in_deck):
                found = key_lines(key, name)
                if len(found) == 1:
                    credited_lines[name].add(found[0])
                else:
                    credits.append(f"{key}: {name} ({len(found)} lines)")
        listed_lines: dict = defaultdict(set)
        fragments = []
        for _, name, fragment in entries:
            if name not in in_deck:
                continue
            found = fragment_lines(name, fragment)
            if len(found) == 1 and found[0] not in credited_lines[name]:
                listed_lines[name].add(found[0])
            else:
                fragments.append(f"{name}: {fragment} ({len(found)} lines"
                                 + (", credited" if set(found) & credited_lines[name] else "") + ")")
        uncovered = sorted(f"{name}: {line}" for name in in_deck for line in lines(name)
                           if cls.LIFE_TEXT.search(line)
                           and line not in credited_lines[name] and line not in listed_lines[name])
        unbound = []
        for name, fragment, key in indirect:
            if name not in in_deck:
                continue
            found = fragment_lines(name, fragment)
            bound = (len(found) == 1 and (key_lines(key, name) == found and name in credited[key] if key
                                          else found[0] in listed_lines[name]))
            if not bound:
                unbound.append(f"{name}: {fragment}")
        faces = sorted(name for name in in_deck if face_refused(name) and "faceLines" not in accepted.get(name, {}))
        listed = {name for _, name, _ in entries}
        never_cast = {name for reason, name, _ in entries if reason.startswith("never cast")}
        decklist = [card["name"] for card in deck["decklist"] for _ in range(card.get("quantity", 1))]
        context = exporter.build_goldfish_context(
            decklist, deck, metadata, deck["commander"], metadata[deck["commander"]]["colors"], cls.DECK_ID)
        profiles = context["profiles"]
        all_credited = set().union(*credited.values())
        return {
            "uncovered": uncovered,
            "not in the deck": sorted((all_credited | listed) - in_deck),
            "credits": credits,
            "fragments": fragments,
            "blank reasons": sorted({name for reason, name, _ in entries if not reason.strip()}),
            "indirect": unbound,
            "faces": faces,
            "never cast, but cast": sorted(name for name in never_cast & in_deck
                                           if not exporter.goldfish_never_casts(name, profiles[name], context)),
            "credited, never cast": sorted(name for name in all_credited & in_deck
                                           if not profiles[name]["isLand"]
                                           and exporter.goldfish_never_casts(name, profiles[name], context)),
            "unknown keys": sorted(set(config) - set(cls.COVERS) - {"notCredited", "opponentCastsPerTurn"}),
            cls.COLOURLESS: sorted(name for name in in_deck if "{C}" in (metadata[name].get("mana_cost") or "")
                                   and "colourless" not in accepted.get(name, {})),
            "reviewed": refused_entries,
        }

    @staticmethod
    def found(problems: dict) -> dict:
        return {kind: found for kind, found in problems.items() if found}

    def test_every_life_ability_in_the_deck_is_credited_or_listed(self):
        root = Path(__file__).resolve().parent.parent
        deck = json.loads((root / "data" / "commanders" / self.DECK_ID / "deck.json").read_text())
        metadata = json.loads(Path(exporter.METADATA_FILE).read_text())
        self.assertEqual(self.found(self.problems(deck, metadata, exporter.LIFE_GAIN_ENGINE[self.DECK_ID],
                                                  self.INDIRECT)), {})

    def fixture(self, cards=None, table=None, decklist=None, reviewed=None):
        """The guard's findings on the fixture deck (FIXTURE_CARDS but
        Plains, its commander Fixture Commander), with ``cards`` (name: card
        data) added or replacing, ``table`` in place of FIXTURE_TABLE and
        ``decklist`` (names) in place of the fixture's."""
        metadata = dict(self.FIXTURE_CARDS, **(cards or {}))
        names = decklist if decklist is not None else [name for name in metadata if name != "Fixture Commander"]
        deck = {"commander": "Fixture Commander",
                "decklist": [{"name": name, **({} if "Land" in metadata[name]["type_line"] else FIXTURE_ROLE)}
                             for name in names]}
        return self.found(self.problems(deck, metadata, table or self.FIXTURE_TABLE, self.FIXTURE_INDIRECT,
                                        reviewed or {}))

    def table_without(self, test, **keys):
        """FIXTURE_TABLE with the notCredited entries ``test`` accepts
        removed and ``keys`` replaced."""
        return dict(self.FIXTURE_TABLE, **keys, notCredited=tuple(
            (reason, tuple(entry for entry in group if not test(entry)))
            for reason, group in self.FIXTURE_TABLE["notCredited"]))

    def test_the_fixture_table_covers_the_fixture_deck(self):
        self.assertEqual(self.fixture(), {})

    def test_an_ability_dropped_from_a_card_that_keeps_another(self):
        # Fixture Dawn's draw entry deleted; its Soldier entry stays.
        self.assertEqual(self.fixture(table=self.table_without(lambda e: e[1] == "Fixture Dawn's draw")),
                         {"uncovered": ["Fixture Dawn: Whenever you gain life, you may pay {2}. If you do, draw a "
                                        "card."]})

    def test_a_whole_card_dropped(self):
        self.assertEqual(self.fixture(table=self.table_without(lambda e: e[0] == "Fixture Dawn")),
                         {"uncovered": ["Fixture Dawn: Whenever you gain life, you may pay {2}. If you do, draw a "
                                        "card.",
                                        "Fixture Dawn: {3}{W}: Create a 1/1 white Soldier creature token with "
                                        "lifelink."]})

    def test_a_credit_dropped(self):
        # Fixture God out of targetCounters: its counter line is covered by
        # nothing (its lifelink entry's fragment is on the other line).
        self.assertEqual(self.fixture(table=self.table_without(lambda e: False, targetCounters=set())),
                         {"uncovered": ["Fixture God: Whenever you gain life, put a +1/+1 counter on target "
                                        "creature or enchantment you control."]})

    def test_a_fragment_on_two_lines_or_a_credited_line(self):
        # "target creature" is on both of Fixture God's ability lines; "put a
        # +1/+1 counter on target" only on its credited one.
        for fragment, found in (("target creature", "Fixture God: target creature (2 lines, credited)"),
                                ("put a +1/+1 counter on target", "Fixture God: put a +1/+1 counter on target "
                                                                  "(1 lines, credited)")):
            with self.subTest(fragment):
                table = self.table_without(lambda e: e[0] == "Fixture God")
                table["notCredited"] += (("the goldfish activates none", (
                    ("Fixture God", "Fixture God's lifelink ability", (fragment,)),)),)
                self.assertEqual(self.fixture(table=table).get("fragments", []), [found])

    def test_a_credited_wording_on_two_lines(self):
        god = dict(self.FIXTURE_CARDS["Fixture God"], oracle_text=self.FIXTURE_CARDS["Fixture God"]["oracle_text"]
                   + "\nWhenever you gain life, put a +1/+1 counter on target creature you control.")
        self.assertEqual(self.fixture(cards={"Fixture God": god}).get("credits", []),
                         ["targetCounters: Fixture God (2 lines)"])

    def test_an_indirect_ability_is_bound_to_its_line(self):
        # Fixture Exemplar's entry quotes its Flying line instead of its draw;
        # then the entry deleted.
        quoting_flying = self.table_without(lambda e: e[1] == "Fixture Exemplar's draw")
        quoting_flying["notCredited"] += (("cards drawn are a later layer", (
            ("Fixture Exemplar", "Fixture Exemplar's draw", ("Flying",)),)),)
        for label, table in (("another line quoted", quoting_flying),
                             ("entry deleted", self.table_without(lambda e: e[1] == "Fixture Exemplar's draw"))):
            with self.subTest(label):
                self.assertEqual(self.fixture(table=table),
                                 {"indirect": ["Fixture Exemplar: counters on this creature, draw a card"]})

    def test_a_card_cut_with_its_credit_leaves_the_guard_green(self):
        # Fixture Orchard cut from the deck and from its key: no finding.
        decklist = [name for name in self.FIXTURE_CARDS if name not in ("Fixture Commander", "Fixture Orchard")]
        self.assertEqual(self.fixture(table=self.table_without(lambda e: False, manaOpponentCreature=set()),
                                      decklist=decklist), {})

    def test_a_reminder_text_gain(self):
        warden = dict(self.FIXTURE_CARDS["Fixture Warden"], oracle_text=(
            "Whenever another creature enters, you gain 1 life.\nWhen this creature enters, create a Food token. "
            "(It's an artifact with \"{2}, {T}, Sacrifice this artifact: You gain 3 life.\")"))
        self.assertEqual(self.fixture(cards={"Fixture Warden": warden}),
                         {"uncovered": ["Fixture Warden: When this creature enters, create a Food token. (It's an "
                                        "artifact with \"{2}, {T}, Sacrifice this artifact: You gain 3 life.\")"]})

    def test_life_wording_the_detector_reads(self):
        # Made-up cards no key credits or list names, one line each: "life
        # you gained" (after Celestine, the Living Saint), "more life than"
        # (after Glorious Enforcer, without its lifelink), "life totals"
        # (exchanging them), "N or less life" and "exactly N life".
        names = [name for name in self.FIXTURE_CARDS if name != "Fixture Commander"]
        for name, text in (
                ("Fixture Celestine", "At the beginning of your end step, return target creature card with mana "
                                      "value X or less from your graveyard to the battlefield, where X is the "
                                      "amount of life you gained this turn."),
                ("Fixture Enforcer", "As long as you have more life than an opponent, this creature gets +2/+2."),
                ("Fixture Exchange", "{2}{W}: Exchange life totals with target player."),
                ("Fixture Low", "As long as you have 5 or less life, this creature gets +2/+2."),
                ("Fixture Exact", "When this creature enters, if you have exactly 20 life, draw a card.")):
            with self.subTest(name):
                card = {"type_line": "Creature — Test", "mana_cost": "{3}{W}", "cmc": 4.0, "colors": ["W"],
                        "oracle_text": text}
                self.assertEqual(self.fixture(cards={name: card}, decklist=names + [name]),
                                 {"uncovered": [f"{name}: {text}"]})

    # A transform card whose back the metadata does not hold; its front reads
    # "Vigilance".
    FARMHAND = "Fixture Farmhand // Fixture Cathar"
    FARMHAND_CARD = {"type_line": "Creature — Test // Creature — Test", "mana_cost": "{2}{W}", "cmc": 3.0,
                     "colors": ["W"], "layout": "transform", "oracle_text": "Vigilance"}

    def test_a_face_read_by_hand(self):
        # The Farmhand's back ("Lifelink") read by hand onto REVIEWED: the
        # guard reads that line as the card's. The goldfish plays the front
        # face, so no key credits a reviewed face's line: credited, the key's
        # wording is in none of the metadata's lines and the line stays
        # uncovered; listed, it passes. The Twin has the same life line on
        # both faces: the face line is dropped as the front's, which its key
        # credits or its fragment lists, on one line, not two.
        name, twin = self.FARMHAND, "Fixture Twin // Fixture Twin Back"
        twin_card = dict(self.FARMHAND_CARD, oracle_text="Lifelink")
        listed, twin_listed = self.table_without(lambda e: False), self.table_without(lambda e: False)
        listed["notCredited"] += (("the goldfish activates none", ((name, f"{name}'s lifelink", ("Lifelink",)),)),)
        twin_listed["notCredited"] += (("the goldfish activates none",
                                        ((twin, f"{twin}'s lifelink", ("Lifelink",)),)),)
        names = [other for other in self.FIXTURE_CARDS if other != "Fixture Commander"]
        lifelink = self.FIXTURE_TABLE["lifelinkNames"]
        for label, card_name, card, table, found in (
                ("neither", name, self.FARMHAND_CARD, self.FIXTURE_TABLE, {"uncovered": [f"{name}: Lifelink"]}),
                ("credited", name, self.FARMHAND_CARD,
                 self.table_without(lambda e: False, lifelinkNames=lifelink | {name}),
                 {"credits": [f"lifelinkNames: {name} (0 lines)"], "uncovered": [f"{name}: Lifelink"]}),
                ("listed", name, self.FARMHAND_CARD, listed, {}),
                ("the same line on both faces", twin, twin_card,
                 self.table_without(lambda e: False, lifelinkNames=lifelink | {twin}), {}),
                ("the same listed line on both faces", twin, twin_card, twin_listed, {})):
            with self.subTest(label):
                self.assertEqual(self.fixture(cards={card_name: card}, table=table, decklist=names + [card_name],
                                              reviewed={card_name: {"faceLines": ("Lifelink",)}}), found)

    def test_a_colourless_card_measured(self):
        relic = {"type_line": "Artifact", "mana_cost": "{2}{C}", "cmc": 3.0, "colors": [], "oracle_text": ""}
        names = [name for name in self.FIXTURE_CARDS if name != "Fixture Commander"]
        self.assertEqual(self.fixture(cards={"Fixture Relic": relic}, decklist=names + ["Fixture Relic"],
                                      reviewed={"Fixture Relic": {"colourless": "export measured: a made-up note"}}),
                         {})

    def test_a_reviewed_entry_is_checked(self):
        # Each REVIEWED entry: its card in the deck; faceLines a non-empty
        # tuple or list of non-blank strings, on a card the face check
        # refuses; colourless a non-blank note, on a card whose cost holds
        # {C}; no other key. A refused entry lifts nothing: in every case
        # the Farmhand's face and the Relic's {C} stay refused.
        name, relic = self.FARMHAND, "Fixture Relic"
        relic_card = {"type_line": "Artifact", "mana_cost": "{2}{C}", "cmc": 3.0, "colors": [], "oracle_text": ""}
        names = [other for other in self.FIXTURE_CARDS if other != "Fixture Commander"] + [name, relic]
        bad_face = f"{name}: faceLines is not a non-empty tuple or list of non-blank strings"
        for label, reviewed, found in (
                ("a card not in the deck", {"Fixture Absent": {"colourless": "a note"}},
                 {"reviewed": ["Fixture Absent: not in the deck"]}),
                ("a bare string", {name: {"faceLines": ("Lifelink")}}, {"reviewed": [bad_face]}),
                ("no line", {name: {"faceLines": ()}}, {"reviewed": [bad_face]}),
                ("a blank line", {name: {"faceLines": ("Lifelink", " ")}}, {"reviewed": [bad_face]}),
                ("face lines on a card the face check passes", {"Fixture Warden": {"faceLines": ("Lifelink",)}},
                 {"reviewed": ["Fixture Warden: faceLines on a card the face check does not refuse"]}),
                ("a note on a card with no {C}", {"Fixture Warden": {"colourless": "a note"}},
                 {"reviewed": ["Fixture Warden: colourless on a card whose cost holds no {C}"]}),
                ("a blank note", {relic: {"colourless": " "}},
                 {"reviewed": [f"{relic}: colourless is not a non-blank note"]}),
                ("an unknown key", {relic: {"colourless": "a note", "measured": True}},
                 {"reviewed": [f"{relic}: unknown keys ['measured']"]}),
                ("an empty entry", {relic: {}},
                 {"reviewed": [f"{relic}: neither faceLines nor colourless"]})):
            with self.subTest(label):
                self.assertEqual(self.fixture(cards={name: self.FARMHAND_CARD, relic: relic_card}, decklist=names,
                                              reviewed=reviewed),
                                 {**found, "faces": [name], self.COLOURLESS: [relic]})

    def test_a_colourless_pip_in_a_cost(self):
        # A Lotus makes three mana of one of the commander's colours, never
        # {C}; rejecting a {C} pip against many one-colour Lotuses is slow.
        relic = {"type_line": "Artifact", "mana_cost": "{2}{C}", "cmc": 3.0, "colors": [], "oracle_text": ""}
        names = [name for name in self.FIXTURE_CARDS if name != "Fixture Commander"]
        self.assertEqual(self.fixture(cards={"Fixture Relic": relic}, decklist=names + ["Fixture Relic"]),
                         {self.COLOURLESS: ["Fixture Relic"]})

    def test_a_face_the_metadata_does_not_hold(self):
        # A transform card with no back_face, and an adventure card ("//" in
        # its cost), each with a front the table needs nothing for.
        transform = {"type_line": "Creature — Test // Creature — Test", "mana_cost": "{2}{W}", "cmc": 3.0,
                     "colors": ["W"], "layout": "transform", "oracle_text": "Vigilance"}
        adventure = {"type_line": "Creature — Test // Sorcery — Adventure", "mana_cost": "{1}{W} // {W}",
                     "cmc": 2.0, "colors": ["W"], "oracle_text": "Vigilance"}
        names = [name for name in self.FIXTURE_CARDS if name != "Fixture Commander"]
        for name, card in (("Fixture Farmhand // Fixture Cathar", transform),
                           ("Fixture Squire // Fixture Errand", adventure)):
            with self.subTest(name):
                self.assertEqual(self.fixture(cards={name: card}, decklist=names + [name]), {"faces": [name]})


class LifeGainMethodologyTests(unittest.TestCase):
    """The goldfish methodology of a deck with a LIFE_GAIN_ENGINE entry: the
    engine's paragraph, the three fleet-wide sentences it makes untrue for
    that deck (how a creature is scored in combat, counter growth, mana
    tokens), and Kwia Vigorbloom, whose Lotus the engine credits, out of the
    mana model's list of abilities not credited."""

    # perpetual-bloom's engine paragraph, whole (the test's deck holds Faeburrow
    # Elder, a vigilant mana creature, as perpetual-bloom does).
    PARAGRAPH = (
        " Life-gain engine modeled (owner-approved 2026-11-30): the goldfish tracks no life total; it counts "
        "gain events, each one instance of \"you gain life\", and credits what they trigger. Gain events: a "
        "creature of ours entering, one for each other card on the battlefield among Auriok Champion, Essence "
        "Warden, Guide of Souls, Prosperous Innkeeper, Soul Warden, Soul's Attendant; a creature or an "
        "artifact of ours entering, a Lotus included, one for each of Haliya, Guided by Light on the "
        "battlefield, itself included; a creature entering under an opponent's control (only Forbidden "
        "Orchard's Spirit), one for each of Auriok Champion, Authority of the Consuls, Essence Warden, Soul "
        "Warden, Soul's Attendant on the battlefield; each spell cast while Aetherflux Reservoir is on the "
        "battlefield, the commander cast from the command zone included; each tap of The Great Henge for a "
        "cast's mana; each attacking lifelink creature, one per creature (Archangel of Thune, Enduring "
        "Innocence, Kwia Vigorbloom, Serra Ascendant). Forbidden Orchard and The Great Henge count only when "
        "their mana is spent on a cast: the goldfish never taps them just to gain life (reads low: a pilot "
        "would tap The Great Henge every turn), and the combo check's trial payment fires neither. A gain made "
        "by casting a spell or paying for it comes before that spell resolves, so the permanent being cast is "
        "not on the battlefield for it; a gain from entering comes after it resolves, and a lifelink gain "
        "after its combat damage. Kwia Vigorbloom makes a Lotus (three mana of one colour, once; it is "
        "sacrificed as it pays) on the first gain event in each turn while it is on the battlefield: made "
        "before combat, the turn's remaining casts can use it; made in combat, it can pay the combo check and "
        "the combo-assembly check after combat (both read the same mana, and neither spends it) and otherwise "
        "stays for a later turn (there is no second round of casts after combat); mana left over from a Lotus "
        "sacrificed before combat can also pay those checks after combat, as other mana the turn kept does "
        "(this can read high; how often is not measured). Counters: each gain event puts a +1/+1 counter on "
        "each of Ajani's Pridemate, Dr. Beverly Crusher, Essence Channeler, Exemplar of Light, Tigra, Feline "
        "Fury; one on each creature for Archangel of Thune; and for Heliod, Sun-Crowned one on the creature "
        "with the highest combat value among the untapped creatures on the battlefield since before this "
        "turn, the first on the battlefield among equals, or on itself when there is none. Before combat "
        "those are the creatures the goldfish could still declare as attackers (the test its attacker "
        "selection uses); one it picks that is tapped for mana later that turn, or kept home for a combo "
        "line's mana, does not attack (reads low). After combat damage the same test is kept by convention: "
        "the counter goes to an untapped creature (a vigilant attacker, one that stayed home), else on "
        "itself. Each counter adds one to the creature's combat value, with no cap: one placed before combat "
        "adds to that combat, and those a lifelink hit makes do not add to that same hit. A creature with "
        "vigilance that taps for mana (Faeburrow Elder) still attacks on a turn its mana paid for a spell (M9), "
        "so counters from that spell, and casts paid by a Lotus its gains make, can reach an attack it could "
        "not have joined; this reads high: two scratch measurements made on 2026-11-30, with Faeburrow Elder "
        "in the list, put the excess at about 0.2 and 1.6 points of lethal by turn 6, with the same win turn "
        "in both. A card that is a creature only while its devotion is met (Heliod, Sun-Crowned) "
        "sets off no creature-entering gain "
        "below it and gets no counter from Archangel of Thune, though the goldfish's attack rule, which "
        "ignores devotion, still has it attack. Dr. Beverly Crusher makes each of those counter triggers "
        "trigger twice, and no second Lotus (the Lotus ability triggers only once each turn; no ruling settles "
        "it). Opponents' turns, by the fleet's convention (as the amass engine's): each of 3 opponents casts "
        "one spell per turn cycle, credited at the start of each of your turns, one on each opponent's turn "
        "since your last; for each, Sunscorch Regent, on the battlefield since before your turn, gets a +1/+1 "
        "counter and makes one gain event on that opponent's turn, so with Kwia Vigorbloom out each of those "
        "turns can make one Lotus. Not credited: Ajani Resolute's loyalty abilities, Ajani, Strength of the "
        "Pride's loyalty abilities, Castle Ardenvale's token, Heliod, Sun-Crowned's lifelink ability, "
        "Bloombrute's lifelink ability, Dawn of Hope's lifelink Soldier, Aetherflux Reservoir's 50 damage for "
        "50 life (the goldfish activates none); Ajani Resolute's loyalty counter on a gain (the goldfish does "
        "not model loyalty); Prosperous Innkeeper's Treasure and Haliya's gain from it (the goldfish does not "
        "make the Treasure); Guide of Souls' energy (the goldfish tracks no energy); Leyline of Hope's extra "
        "life and its +2/+2, Serra Ascendant's +5/+5 and flying, so she keeps her combat value (the goldfish "
        "tracks no life total); Bloombrute's draw, Dawn of Hope's draw, Exemplar of Light's draw, Haliya's "
        "draw, Kutzil, Malamet Exemplar's draw, Mikey & Leo, Chaos & Order's draw, The Gaffer's draw, Well of "
        "Lost Dreams' draw (cards drawn from life gain or from its counters are a later layer); Akroma's Will, "
        "Case of the Uneaten Feast, Restoration Magic, Swords to Plowshares, Teferi's Protection, Vigorbloom "
        "Charm (never cast: the goldfish holds them in the hand).")
    # The three fleet-wide sentences, (with the engine, without it).
    SENTENCES = (
        ("(max(1, min(8, MV)) plus one for a listed combat keyword, plus one per +1/+1 counter the life-gain "
         "engine puts (below))", "(min(8, MV) plus one for a listed combat keyword)"),
        ("+1/+1 counter growth is not modeled beyond the life-gain engine's counters (below), so a counter "
         "doubler", "+1/+1 counter growth is not modeled, so a counter doubler"),
        ("Named floors (not credited): Treasure and other mana tokens (the life-gain engine's Lotus is "
         "credited, below); rituals", "Named floors (not credited): Treasure and other mana tokens; rituals"),
    )

    def _methodology(self, deck_id):
        decklist = ["Heliod, Sun-Crowned", "Soul Warden", "Faeburrow Elder"] + ["Command Tower"] * 96
        metadata = {name: CARDS.get(name) or FLEET_METADATA[name] for name in set(decklist) | {"Kwia Vigorbloom"}}
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data={"decklist": []}, metadata=metadata,
                commander_name="Kwia Vigorbloom", commander_colors=["G", "W"], deck_id=deck_id)
        return goldfish["methodology"]

    def test_the_engine_paragraph_and_sentences_only_for_its_deck(self):
        engine = self._methodology("perpetual-bloom")
        other = self._methodology("synthetic-no-engine")
        self.assertEqual(
            (self.PARAGRAPH in engine, "Life-gain engine" in other,
             [(with_engine in engine, without in engine, with_engine in other, without in other)
              for with_engine, without in self.SENTENCES],
             "Kwia Vigorbloom (grant floor)" in engine, "Kwia Vigorbloom (grant floor)" in other),
            (True, False, [(True, False, False, True)] * 3, False, True))


def mana_letters(atoms) -> list[str]:
    """Mana atoms as sorted WUBRGC letter strings, for comparisons."""
    return sorted("".join(c for c in "WUBRGC" if c in atom) for atom in atoms)


class ManaModelRuleTests(unittest.TestCase):
    """The mana model's rules (owner-approved 2026-11-19), one table per rule.

    Card texts are copied from data/card-metadata.json (2026-11-19); each
    expected value is read off the text: the mana a pilot gets from the card
    on a normal turn using only itself and the goldfish's own battlefield.
    """

    @staticmethod
    def model(type_line, text, colors=(), power=None, cmd=("B", "G"), back=None, name="Card"):
        meta = {"type_line": type_line, "oracle_text": text, "colors": list(colors),
                "power": power, "mana_cost": "" if "Land" in type_line else "{0}", "cmc": 0}
        if back:
            meta["back_face"] = {"type_line": back[0], "oracle_text": back[1]}
        return exporter.card_mana_model(name, meta, list(cmd))

    # (name, type line, text, colors, power, commander colours, expected fields)
    CASES = [
        # M1: the face on the battlefield, reminder and quoted text removed.
        ("Hagra Mauling // Hagra Broodpit", "Instant // Land",
         "This spell costs {1} less to cast if an opponent controls no basic lands.\nDestroy target creature.",
         ("B",), None, ("B", "G"), {"isLand": True, "mana": ["B"], "landEntry": ("tapped",)}),
        ("Growing Rites of Itlimoc", "Legendary Enchantment // Legendary Land",
         "When Growing Rites of Itlimoc enters, look at the top four cards of your library.\n"
         "At the beginning of your end step, if you control four or more creatures, transform "
         "Growing Rites of Itlimoc.", ("G",), None, ("G",),
         {"isLand": False, "mana": [], "manaSourceDelay": None}),
        ("Dryad Arbor", "Land Creature — Forest Dryad",
         "(This land isn't a spell, it's affected by summoning sickness, and it has \"{T}: Add {G}.\")",
         ("G",), "1", ("G",), {"mana": ["G"], "landEntry": ("untapped",)}),
        ("Urborg, Tomb of Yawgmoth", "Legendary Land",
         "Each land is a Swamp in addition to its other land types.", (), None, ("B",),
         {"mana": ["B"], "eachLandIs": "Swamp"}),
        ("Big Score", "Instant",
         "As an additional cost to cast this spell, discard a card.\nDraw two cards and create two "
         "Treasure tokens. (They're artifacts with \"{T}, Sacrifice this token: Add one mana of any "
         "color.\")", ("R",), None, ("B", "R"), {"mana": [], "manaSourceDelay": None}),
        ("Enduring Vitality", "Enchantment Creature — Elk Glimmer",
         "Vigilance\nCreatures you control have \"{T}: Add one mana of any color.\"\nWhen Enduring "
         "Vitality dies, if it was a creature, return it to the battlefield under its owner's "
         "control. It's an enchantment. (It's not a creature.)", ("G",), "3", ("B", "G"),
         {"mana": ["BG"], "manaSourceDelay": 1}),
        ("Cryptolith Rite", "Enchantment",
         "Creatures you control have \"{T}: Add one mana of any color.\"", ("G",), None, ("B", "G"),
         {"mana": [], "manaSourceDelay": None}),
        ("Urza's Saga", "Enchantment Land — Urza's Saga",
         "(As this Saga enters and after your draw step, add a lore counter. Sacrifice after III.)\n"
         "I — This Saga gains \"{T}: Add {C}.\"\nII — This Saga gains \"{2}, {T}: Create a 0/0 "
         "colorless Construct artifact creature token with 'This token gets +1/+1 for each artifact "
         "you control.'\"\nIII — Search your library for an artifact card with mana cost {0} or {1}, "
         "put it onto the battlefield, then shuffle.", (), None, ("W",),
         {"mana": ["C"], "manaTurns": 3}),
        # M2: activated and plus or zero loyalty abilities; evaluated triggers.
        ("Birgi, God of Storytelling", "Legendary Creature — God // Legendary Artifact",
         "Whenever you cast a spell, add {R}. Until end of turn, you don't lose this mana as steps "
         "and phases end.\nCreatures you control can boast twice during each of your turns rather "
         "than once.", ("R",), "3", ("R",), {"mana": [], "onCast": ["R"]}),
        ("Crime Novelist", "Creature — Goblin Bard",
         "Whenever you sacrifice an artifact, put a +1/+1 counter on this creature and add {R}.",
         ("R",), "1", ("B", "R"), {"mana": [], "manaSourceDelay": None}),
        ("Ugin, Eye of the Storms", "Legendary Planeswalker — Ugin",
         "When you cast this spell, exile up to one target permanent that's one or more colors.\n"
         "+2: You gain 3 life and draw a card.\n0: Add {C}{C}{C}.\n−11: Search your library for "
         "any number of colorless nonland cards, exile them, then shuffle.", (), None, ("C",),
         {"mana": ["C", "C", "C"], "manaSourceDelay": 0}),
        # M3: costs.
        ("Izzet Signet", "Artifact", "{1}, {T}: Add {U}{R}.", (), None, ("U", "R"),
         {"mana": ["UR"], "manaSourceDelay": 1}),
        ("Overflowing Basin", "Land", "{1}, {T}: Add {G}{U}.", (), None, ("U", "G"), {"mana": ["UG"]}),
        ("Hall of Oracles", "Land",
         "{T}: Add {C}.\n{1}, {T}: Add one mana of any color.\n{T}: Put a +1/+1 counter on target "
         "creature. Activate only as a sorcery and only if you've cast an instant or sorcery spell "
         "this turn.", (), None, ("U", "G"), {"mana": ["C"]}),
        ("Ashnod's Altar", "Artifact", "Sacrifice a creature: Add {C}{C}.", (), None, ("B", "G"),
         {"mana": [], "once": [], "manaSourceDelay": None}),
        ("Phyrexian Tower", "Legendary Land",
         "{T}: Add {C}.\n{T}, Sacrifice a creature: Add {B}{B}.", (), None, ("B", "G"), {"mana": ["C"]}),
        # Fix 6: a cost that sacrifices "a"/"an" permanent of a type is fed
        # other permanents: nothing, even when the card is of that type.
        ("Krark-Clan Ironworks", "Artifact", "Sacrifice an artifact: Add {C}{C}.", (), None, ("C",),
         {"mana": [], "once": [], "manaSourceDelay": None}),
        ("Lotus Petal", "Artifact", "{T}, Sacrifice this artifact: Add one mana of any color.",
         (), None, ("B", "R"), {"mana": [], "once": ["BR"], "onceLeaves": True}),
        ("Mana Vault", "Artifact",
         "This artifact doesn't untap during your untap step.\nAt the beginning of your upkeep, you "
         "may pay {4}. If you do, untap this artifact.\n{T}: Add {C}{C}{C}.", (), None, ("C",),
         {"mana": [], "once": ["C", "C", "C"], "onceLeaves": False, "manaSourceDelay": 0}),
        ("Skirk Prospector", "Creature — Goblin", "Sacrifice a Goblin: Add {R}.", ("R",), "1", ("R",),
         {"mana": [], "once": [], "manaSourceDelay": None}),
        ("Baylen, the Haymaker", "Legendary Creature — Rabbit Warrior",
         "Tap two untapped tokens you control: Add one mana of any color.\nTap three untapped tokens "
         "you control: Draw a card.", ("G", "R", "W"), "4", ("R", "G", "W"),
         {"mana": [], "manaSourceDelay": None}),
        ("Three Tree Mascot", "Artifact Creature — Shapeshifter",
         "Changeling\n{1}: Add one mana of any color. Activate only once each turn.", (), "2",
         ("W", "U", "B", "R", "G"), {"mana": [], "manaSourceDelay": None}),
        ("Arena of Glory", "Land",
         "This land enters tapped unless you control a Mountain.\n{T}: Add {R}.\n{R}, {T}, Exert this "
         "land: Add {R}{R}. If any of that mana is spent on a creature spell, it gains haste until end "
         "of turn.", (), None, ("R",), {"mana": ["R"], "landEntry": ("anyType", frozenset({"Mountain"}))}),
        # M4: one activation a turn.
        ("Karplusan Forest", "Land",
         "{T}: Add {C}.\n{T}: Add {R} or {G}. This land deals 1 damage to you.", (), None, ("R", "G"),
         {"mana": ["RGC"]}),
        ("Cascade Bluffs", "Land", "{T}: Add {C}.\n{U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}.",
         (), None, ("U", "R"), {"mana": ["URC"]}),
        ("Talisman of Creativity", "Artifact",
         "{T}: Add {C}.\n{T}: Add {U} or {R}. This artifact deals 1 damage to you.", (), None,
         ("U", "R"), {"mana": ["URC"], "manaSourceDelay": 0}),
        ("Eldrazi Temple", "Land",
         "{T}: Add {C}.\n{T}: Add {C}{C}. Spend this mana only to cast colorless Eldrazi spells or "
         "activate abilities of colorless Eldrazi.", (), None, ("C",), {"mana": ["C", "C"]}),
        ("Relic of Sauron", "Artifact",
         "{T}: Add two mana in any combination of {U}, {B}, and/or {R}.\n{3}, {T}: Draw two cards, "
         "then discard a card.", (), None, ("U", "B", "R"), {"mana": ["UBR", "UBR"]}),
        ("Delighted Halfling", "Creature — Halfling Citizen",
         "{T}: Add {C}.\n{T}: Add one mana of any color. Spend this mana only to cast a legendary "
         "spell, and that spell can't be countered.", ("G",), "1", ("R", "G", "W"),
         {"mana": ["WRGC"], "manaSourceDelay": 1}),
        # M5: conditions, restricted mana, variable amounts.
        ("Tainted Wood", "Land", "{T}: Add {C}.\n{T}: Add {B} or {G}. Activate only if you control a Swamp.",
         (), None, ("B", "G"),
         {"mana": ["C"], "board": [("gate", ("anyType", frozenset({"Swamp"})), (frozenset("BG"),))]}),
        ("Gemstone Caverns", "Legendary Land",
         "If this card is in your opening hand and you're not the starting player, you may begin the "
         "game with Gemstone Caverns on the battlefield with a luck counter on it. If you do, exile a "
         "card from your hand.\n{T}: Add {C}. If Gemstone Caverns has a luck counter on it, instead "
         "add one mana of any color.", (), None, ("C",), {"mana": ["C"], "board": []}),
        ("Shrine of the Forsaken Gods", "Land",
         "{T}: Add {C}.\n{T}: Add {C}{C}. Spend this mana only to cast colorless spells. Activate only "
         "if you control seven or more lands.", (), None, ("C",),
         {"mana": ["C"], "board": [("gate", ("atLeast", "Land", 7), (frozenset("C"),) * 2)]}),
        ("Urza's Tower", "Land — Urza's Tower",
         "{T}: Add {C}. If you control an Urza's Mine and an Urza's Power-Plant, add {C}{C}{C} instead.",
         (), None, ("C",),
         {"mana": ["C"], "board": [("gate", ("landTypes", frozenset({"Mine", "Power-Plant"})),
                                    (frozenset("C"),) * 3)]}),
        ("Urza's Workshop", "Land — Urza's",
         "{T}: Add {C}.\nMetalcraft — {T}: Add {C} for each Urza's land you control. Activate only if "
         "you control three or more artifacts.", (), None, ("C",),
         {"mana": ["C"], "board": [("count", ("type", "Urza's"), frozenset("C"), 0,
                                    ("atLeast", "Artifact", 3))]}),
        ("Cabal Coffers", "Land", "{2}, {T}: Add {B} for each Swamp you control.", (), None, ("B", "R"),
         {"mana": [], "board": [("count", ("type", "Swamp"), frozenset("B"), 2, None)]}),
        ("Elvish Archdruid", "Creature — Elf Druid",
         "Other Elf creatures you control get +1/+1.\n{T}: Add {G} for each Elf you control.",
         ("G",), "2", ("G",),
         {"mana": ["G"], "board": [("count", ("type", "Elf"), frozenset("G"), 0, None)],
          "manaSourceDelay": 1}),
        ("Kami of Whispered Hopes", "Creature — Spirit",
         "{T}: Add X mana of any one color, where X is this creature's power.", ("G",), "1",
         ("U", "G"), {"mana": ["UG"]}),
        ("Vivi Ornitier", "Legendary Creature — Wizard",
         "{0}: Add X mana in any combination of {U} and/or {R}, where X is Vivi Ornitier's power. "
         "Activate only during your turn and only once each turn.", ("R", "U"), "0", ("U", "R", "W"),
         {"mana": [], "manaSourceDelay": None}),
        ("Chrome Mox", "Artifact",
         "Imprint — When this artifact enters, you may exile a nonartifact, nonland card from your "
         "hand.\n{T}: Add one mana of any of the exiled card's colors.", (), None, ("U", "B", "R"),
         {"mana": [], "manaSourceDelay": 0,
          "imprint": {"atoms": None, "colorless": False, "nonartifact": True, "nonland": True,
                      "minValue": 0}}),
        ("Ugin's Labyrinth", "Land",
         "Imprint — When this land enters, you may exile a colorless card with mana value 7 or greater "
         "from your hand.\n{T}: Add {C}. If a card is exiled with this land, add {C}{C} instead.\n"
         "{T}: Return the exiled card to its owner's hand.", (), None, ("C",),
         {"mana": ["C"], "imprint": {"atoms": (frozenset("C"), frozenset("C")), "colorless": True,
                                     "nonartifact": False, "nonland": False, "minValue": 7}}),
        ("Basalt Monolith", "Artifact",
         "This artifact doesn't untap during your untap step.\n{T}: Add {C}{C}{C}.\n{3}: Untap this "
         "artifact.", (), None, ("C",),
         {"mana": [], "once": ["C", "C", "C"], "onceLeaves": False, "manaSourceDelay": 0,
          "onceRearm": {"W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0, "generic": 3, "X": 0,
                        "total": 3}}),
        # Fix 4: Urza taps his own Construct token from the turn he is cast.
        ("Urza, Lord High Artificer", "Legendary Creature — Human Artificer",
         "When Urza enters, create a 0/0 colorless Construct artifact creature token with \"This "
         "token gets +1/+1 for each artifact you control.\"\nTap an untapped artifact you control: "
         "Add {U}.\n{5}: Shuffle your library, then exile the top card. Until end of turn, you may "
         "play that card without paying its mana cost.", ("U",), "1", ("U",),
         {"mana": ["U"], "board": [("count", ("idleArtifacts", 1), frozenset("U"), 0, None)],
          "manaSourceDelay": 0, "manaTapsSelf": False}),
        ("Crypt of Agadeem", "Land",
         "This land enters tapped.\n{T}: Add {B}.\n{2}, {T}: Add {B} for each black creature card "
         "in your graveyard.", (), None, ("B", "G"), {"mana": ["B"], "board": []}),
        ("Howlsquad Heavy", "Creature — Goblin Mercenary",
         "Start your engines!\nOther Goblins you control have haste.\nMax speed — {T}: Add {R} for "
         "each Goblin you control.", ("R",), "2", ("R",), {"mana": [], "manaSourceDelay": None}),
        ("Three Tree City", "Legendary Land",
         "As Three Tree City enters, choose a creature type.\n{T}: Add {C}.\n{2}, {T}: Choose a color. "
         "Add an amount of mana of that color equal to the number of creatures you control of the "
         "chosen type.", (), None, ("U",), {"mana": ["C"], "board": []}),
        ("Nykthos, Shrine to Nyx", "Legendary Land",
         "{T}: Add {C}.\n{2}, {T}: Choose a color. Add an amount of mana of that color equal to your "
         "devotion to that color.", (), None, ("G",),
         {"mana": ["C"], "board": [("count", ("devotion",), frozenset("G"), 2, None)]}),
        ("Bloom Tender", "Creature — Elf Druid",
         "Vivid — {T}: For each color among permanents you control, add one mana of that color.",
         ("G",), "1", ("B", "G"), {"mana": ["G"], "board": [("vivid",)]}),
        ("Mox Amber", "Legendary Artifact",
         "{T}: Add one mana of any color among legendary creatures and planeswalkers you control.",
         (), None, ("U", "R", "W"),
         {"mana": [], "board": [("legendColors", ("Creature", "Planeswalker"))], "manaSourceDelay": 0}),
        ("Crypt Ghast", "Creature — Spirit",
         "Extort\nWhenever you tap a Swamp for mana, add an additional {B}.", ("B",), "2", ("B", "R"),
         {"mana": [], "board": [("extra", "swampsTapped", frozenset("B"), 0)]}),
        ("Badgermole Cub", "Creature — Badger Mole",
         "When this creature enters, earthbend 1. (Target land you control becomes a 0/0 creature "
         "with haste that's still a land.)\nWhenever you tap a creature for mana, add an additional "
         "{G}.", ("G",), "2", ("B", "G"),
         {"mana": [], "board": [("extra", "creatureSources", frozenset("G"), 1)]}),
        # perpetual-bloom (2026-11-27). Gathering Place: only the basic-land
        # branch is read (the goldfish does not track when a land entered).
        ("Gathering Place", "Land",
         "{T}: Add {C}.\n{T}: Add {G} or {W}. Activate only if this land entered this turn or if you "
         "control a basic land.", (), None, ("G", "W"),
         {"mana": ["C"], "board": [("gate", ("atLeast", "Basic", 1), (frozenset("GW"),))]}),
        # Jadzia: the one {G} her first trigger gives with the card alone, from
        # the turn after she enters; not a {T} ability, so she still attacks.
        ("Jadzia Dax, Living Legacy", "Legendary Creature — Trill Scientist",
         "At the beginning of your first main phase, put a +1/+1 counter on Jadzia Dax, then add an "
         "amount of {G} equal to the number of counters on her.\nTransfer Symbiont — {2}{G}, Discard "
         "this card: Put two +1/+1 counters on target creature.", ("G",), "0", ("G", "W"),
         {"mana": ["G"], "board": [], "manaSourceDelay": 1, "manaTapsSelf": False}),
        # The trigger's mana comes beside a {T} ability (not one of M4's
        # alternatives); with no other mana, from the next turn whatever the
        # permanent is (the first main phase of its cast turn has begun).
        ("Probe Counter Elf", "Creature — Elf Druid",
         "At the beginning of your first main phase, put a +1/+1 counter on Probe Counter Elf, then add an "
         "amount of {G} equal to the number of counters on it.\n{T}: Add {W}.", ("G",), "0", ("G", "W"),
         {"mana": ["G", "W"], "manaSourceDelay": 1, "manaTapsSelf": True}),
        ("Probe Counter Relic", "Artifact",
         "At the beginning of your first main phase, put a +1/+1 counter on Probe Counter Relic, then add an "
         "amount of {C} equal to the number of counters on it.", (), None, ("C",),
         {"mana": ["C"], "manaSourceDelay": 1, "manaTapsSelf": False}),
        # Utopia Sprawl: one mana of a commander colour while a Forest is out.
        ("Utopia Sprawl", "Enchantment — Aura",
         "Enchant Forest\nAs this Aura enters, choose a color.\nWhenever enchanted Forest is tapped for "
         "mana, its controller adds an additional one mana of the chosen color.", ("G",), None, ("G", "W"),
         {"mana": [], "board": [("gate", ("anyType", frozenset({"Forest"})), (frozenset("GW"),))],
          "manaSourceDelay": 0, "manaTapsSelf": False}),
        # Kwia's Lotus is a token's ability: a grant floor, nothing credited.
        ("Kwia Vigorbloom", "Legendary Creature — Elder Sphinx",
         "Flying, vigilance, lifelink, ward {2}\nWhenever you gain life, create a colorless artifact "
         "token named Lotus with \"{T}, Sacrifice this token: Add three mana of any one color.\" This "
         "ability triggers only once each turn.", ("G", "W"), "6", ("G", "W"),
         {"mana": [], "once": [], "board": [], "manaSourceDelay": None}),
        # M6: lands.
        ("Lotus Field", "Land",
         "Hexproof\nThis land enters tapped.\nWhen this land enters, sacrifice two lands.\n{T}: Add "
         "three mana of any one color.", (), None, ("W",),
         {"mana": ["W", "W", "W"], "landEntry": ("tapped",),
          "landEntryCost": {"count": 2, "now": False, "toHand": False}}),
        ("Scorched Ruins", "Land", CARDS["Scorched Ruins"]["oracle_text"], (), None, ("C",),
         {"mana": ["C", "C", "C", "C"], "landEntry": ("untapped",),
          "landEntryCost": {"count": 2, "now": True, "toHand": False}}),
        ("Simic Growth Chamber", "Land",
         "This land enters tapped.\nWhen this land enters, return a land you control to its owner's "
         "hand.\n{T}: Add {G}{U}.", (), None, ("U", "G"),
         {"mana": ["G", "U"], "landEntry": ("tapped",),
          "landEntryCost": {"count": 1, "now": False, "toHand": True}}),
        # R3: a fetch land makes no mana of its own; it is cracked as it is
        # played for a land its search finds, which enters as the search says.
        ("Fabled Passage", "Land", CARDS["Fabled Passage"]["oracle_text"], (), None, ("U", "G"),
         {"mana": [], "landEntry": ("untapped",),
          "landCrack": {"count": 1, "toHand": 0, "basicOnly": True, "allowedSubtypes": set(),
                        "perType": [], "sharedType": False, "entersTapped": True,
                        "untapIf": ("landsAtLeast", 4)}}),
        ("Polluted Delta", "Land",
         "{T}, Pay 1 life, Sacrifice this land: Search your library for an Island or Swamp card, put "
         "it onto the battlefield, then shuffle.", (), None, ("U", "B", "R"),
         {"mana": [], "landEntry": ("untapped",),
          "landCrack": {"count": 1, "toHand": 0, "basicOnly": False,
                        "allowedSubtypes": {"Island", "Swamp"}, "perType": [], "sharedType": False,
                        "entersTapped": False, "untapIf": None}}),
        ("Elven Passage", "Land",
         "{T}, Pay 1 life, Sacrifice this land: Search your library for a basic land card, put it onto "
         "the battlefield tapped, then shuffle. You may behold an Elf. If you do, untap that land.",
         (), None, ("U", "G"),
         {"mana": [], "landEntry": ("untapped",),
          "landCrack": {"count": 1, "toHand": 0, "basicOnly": True, "allowedSubtypes": set(),
                        "perType": [], "sharedType": False, "entersTapped": True,
                        "untapIf": ("elf",)}}),
        # R4: wording no rule reads is refused, not credited by accident.
        ("Probe Other Grant", "Creature — Elf",
         "Other creatures you control have \"{T}: Add {G}.\"", ("G",), "1", ("G",),
         {"mana": [], "manaSourceDelay": None}),
        ("Probe Timeless", "Artifact", "Probe Timeless enters tapped.\n{T}: Add {C}.", (), None, ("C",),
         {"mana": ["C"], "manaSourceDelay": 1}),
        ("Probe Pool", "Land", "{T}: Add one mana of any type that a land you control could produce.",
         (), None, ("U", "G"), {"mana": [], "board": [("landColors",)]}),
        ("Lotus Field (one colour)", "Land", "{T}: Add three mana of any one color.", (), None,
         ("W", "U"), {"mana": ["WU", "WU", "WU"], "manaOneColour": True}),
        ("Chromatic Lantern", "Artifact",
         "Lands you control have \"{T}: Add one mana of any color.\"\n{T}: Add one mana of any color.",
         (), None, ("B", "G"), {"mana": ["BG"], "landGrant": frozenset("BG")}),
    ]
    # (text, reason) — each must leave an "unread" verdict.
    UNREAD_CASES = [
        ("{T}: If you control a Dragon, add {C}{C}.", "a condition no rule reads"),
        ("{T}: Add {C}.\nLandfall — Whenever a land you control enters, add {G}.", "a landfall trigger"),
        ("Remove a charge counter from this artifact: Add {C}.", "its own counters"),
        ("Some creatures you control have \"{T}: Add {G}.\"", "a grant subject no rule reads"),
        ("{T}: Add {C}.\n{1}{G}: Level 2\n{T}: Add {G}{G}.", "a level ability"),
        ("At the beginning of your first main phase, add {G}.", "a phase trigger with no counter"),
        ("{T}: Add {G} or {W}. Activate only if this land entered this turn.", "a land's entry turn"),
    ]

    def test_triggered_mana_is_a_named_floor_or_unread(self):
        # Extraplanar Lens's "its controller adds" and Crime Novelist's
        # sacrifice trigger are named floors; any other trigger is unread.
        cases = [
            ("Imprint — When this artifact enters, you may exile target land you control.\nWhenever "
             "a land with the same name as the exiled card is tapped for mana, its controller adds "
             "one mana of any type that land produced.", "trigger floor"),
            ("Whenever you sacrifice an artifact, put a +1/+1 counter on this creature and add {R}.",
             "trigger floor"),
            ("Whenever a land you control enters, its controller adds {G}.", "unread"),
        ]
        for text, verdict in cases:
            with self.subTest(text=text[:40]):
                got = self.model("Artifact", text, name="Probe Card")
                self.assertEqual([v for _, v in got["verdicts"]], [verdict])

    def test_wording_no_rule_reads_is_unread(self):
        for text, reason in self.UNREAD_CASES:
            with self.subTest(reason=reason):
                got = self.model("Artifact", text, name="Probe Card")
                self.assertIn("unread", [verdict for _, verdict in got["verdicts"]])
                meta = {"type_line": "Artifact", "oracle_text": text, "mana_cost": "{0}", "cmc": 0}
                with self.assertRaises(ValueError):
                    exporter.build_goldfish_profile("Probe Card", meta, set(), None, ["G"], "Other")

    def test_each_rule_reads_the_card_text(self):
        keys = {"mana": "manaAtoms", "once": "manaOnce", "onCast": "manaOnCast", "board": "manaBoard"}
        for name, type_line, text, colors, power, cmd, expected in self.CASES:
            with self.subTest(card=name):
                back = None
                if name == "Hagra Mauling // Hagra Broodpit":
                    back = ("Land", "This land enters tapped.\n{T}: Add {B}.")
                got = self.model(type_line, text, colors, power, cmd, back=back, name=name)
                for key, want in expected.items():
                    value = got[keys.get(key, key)]
                    if key in ("mana", "once", "onCast"):
                        value = mana_letters(value)
                    self.assertEqual(value, want, key)
                self.assertNotIn("unread", [verdict for _, verdict in got["verdicts"]])

    def test_a_pathway_keeps_both_land_faces(self):
        got = self.model("Land // Land", "{T}: Add {W}.", cmd=("W", "B"),
                         back=("Land", "{T}: Add {B}."), name="Brightclimb Pathway")
        self.assertEqual([mana_letters(face) for face in got["landFaces"]], [["W"], ["B"]])

    def test_planar_nexus_is_every_nonbasic_land_type(self):
        got = self.model("Land", "This land is every nonbasic land type. (Nonbasic land types include "
                         "Cave, Desert, Gate, Lair, Locus, Mine, Power-Plant, Sphere, Tower, and "
                         "Urza's.)\n{T}: Add {C}.\n{1}, {T}: Add one mana of any color.", cmd=("C",))
        self.assertLessEqual({"Mine", "Power-Plant", "Tower", "Urza's"}, got["landTypes"])
        self.assertEqual(mana_letters(got["manaAtoms"]), ["C"])

    # (text, expected rule) for parse_land_entry
    ENTRY_CASES = [
        ("This land enters tapped unless you control two or fewer other lands.\n{T}: Add {B} or {R}.",
         ("otherLandsAtMost", 2)),
        ("This land enters tapped unless you control two or more other lands.\n{T}: Add {B} or {G}.",
         ("otherLandsAtLeast", 2)),
        ("This land enters tapped unless you control a Swamp or a Mountain.\n{T}: Add {B} or {R}.",
         ("anyType", frozenset({"Swamp", "Mountain"}))),
        ("({T}: Add {B} or {R}.)\nThis land enters tapped unless you control two or more basic lands.",
         ("basicsAtLeast", 2)),
        ("Barad-dûr enters tapped unless you control a legendary creature.\n{T}: Add {B}.",
         ("legendaryCreature",)),
        ("({T}: Add {U}.)\nThis land enters tapped unless you control three or more other Islands.",
         ("otherTypeAtLeast", "Island", 3)),
        ("If you control two or more other lands, this land enters tapped.\n{T}: Add {R}.",
         ("otherLandsAtMost", 1)),
        ("({T}: Add {B} or {R}.)\nAs this land enters, you may pay 2 life. If you don't, it enters tapped.",
         ("untapped",)),
        ("As this land enters, you may pay 3 life. If you don't, it enters tapped.\n{T}: Add {B}.",
         ("untapped",)),
        ("This land enters tapped unless you have two or more opponents.\n{T}: Add {B} or {R}.",
         ("untapped",)),
        # DEC-688 / DEC-929: untapped from the fourth land drop.
        ("({T}: Add {B} or {R}.)\nThis land enters tapped unless your opponents control eight or more lands.",
         ("otherLandsAtLeast", 3)),
        ("As this land enters, you may reveal a Plains or Swamp card from your hand. If you don't, this "
         "land enters tapped.\n{T}: Add {W} or {B}.", ("reveal", frozenset({"Plains", "Swamp"}))),
        ("This land enters tapped unless you control a creature with power 4 or greater.", "unread"),
    ]

    def test_land_entry_rules(self):
        for text, expected in self.ENTRY_CASES:
            with self.subTest(text=text[:50]):
                self.assertEqual(exporter.parse_land_entry(text), expected)

    @staticmethod
    def entry_tapped(rule, lands, others=()):
        """land_enters_tapped with lands (name, land types, basic, each-land-is) and
        other permanents (name, type words, changeling) on the battlefield."""
        profiles, battlefield, permanents = {}, [], []
        for name, types, basic, each in lands:
            profiles[name] = {"landTypes": frozenset(types), "eachLandIs": each}
            battlefield.append({"name": name, "colors": set(), "subtypes": set(types), "isBasic": basic})
        for name, words, changeling in others:
            profiles[name] = {"typeWords": frozenset(words), "changeling": changeling}
            permanents.append({"name": name, "kind": "spell"})
        return exporter.land_enters_tapped(rule, battlefield, permanents, profiles, [])

    def test_land_entry_rules_read_the_battlefield(self):
        forest = ("Forest", {"Forest"}, True, None)
        swamp = ("Swamp", {"Swamp"}, True, None)
        island = ("Island", {"Island"}, True, None)
        urborg = ("Urborg", set(), False, "Swamp")
        tower = ("Tower", set(), False, None)
        cases = [
            (("otherLandsAtMost", 2), [forest, swamp], (), False),
            (("otherLandsAtMost", 2), [forest, swamp, island], (), True),
            (("otherLandsAtLeast", 2), [forest], (), True),
            (("otherLandsAtLeast", 2), [forest, swamp], (), False),
            (("basicsAtLeast", 2), [forest, tower], (), True),
            (("basicsAtLeast", 2), [forest, swamp], (), False),
            (("anyType", frozenset({"Swamp"})), [forest], (), True),
            # Urborg makes every land a Swamp, itself included.
            (("anyType", frozenset({"Swamp"})), [forest, urborg], (), False),
            (("otherTypeAtLeast", "Island", 3), [island, island], (), True),
            (("otherTypeAtLeast", "Island", 3), [island, island, island], (), False),
            (("legendaryCreature",), [forest], [("Bear", {"Creature", "Bear"}, False)], True),
            (("legendaryCreature",), [forest],
             [("Commander", {"Legendary", "Creature", "Elf", "Warrior"}, False)], False),
            # A changeling is an Elf to behold.
            (("elf",), [forest], [("Shapeshifter", {"Creature", "Shapeshifter"}, True)], False),
            (("elf",), [forest], [("Bear", {"Creature", "Bear"}, False)], True),
        ]
        for rule, lands, others, tapped in cases:
            with self.subTest(rule=rule, lands=[land[0] for land in lands]):
                self.assertEqual(self.entry_tapped(rule, lands, others), tapped)

    # (name, type line, text, expected landRamp fields or None)
    RAMP_CASES = [
        ("Cultivate", "Sorcery", CARDS["Cultivate"]["oracle_text"],
         {"count": 1, "toHand": 1, "entersTapped": True, "basicOnly": True}),
        ("Skyshroud Claim", "Sorcery",
         "Search your library for up to two Forest cards, put them onto the battlefield, then shuffle.",
         {"count": 2, "toHand": 0, "entersTapped": False, "allowedSubtypes": {"Forest"}}),
        ("Farseek", "Sorcery",
         "Search your library for a Plains, Island, Swamp, or Mountain card, put it onto the "
         "battlefield tapped, then shuffle.",
         {"count": 1, "entersTapped": True, "basicOnly": False,
          "allowedSubtypes": {"Plains", "Island", "Swamp", "Mountain"}}),
        ("Solemn Simulacrum", "Artifact Creature — Golem",
         "When this creature enters, you may search your library for a basic land card, put that card "
         "onto the battlefield tapped, then shuffle.\nWhen this creature dies, you may draw a card.",
         {"count": 1, "toHand": 0, "entersTapped": True, "basicOnly": True}),
        ("Stoic Farmer", "Creature — Dwarf Peasant",
         "When this creature enters, search your library for a basic Plains card and reveal it. If an "
         "opponent controls more lands than you, put it onto the battlefield tapped. Otherwise, put it "
         "into your hand. Then shuffle.", {"count": 0, "toHand": 1, "allowedSubtypes": {"Plains"}}),
        ("Archaeomancer's Map", "Artifact",
         "When this artifact enters, search your library for up to two basic Plains cards, reveal "
         "them, put them into your hand, then shuffle.\nWhenever a land an opponent controls enters, "
         "if that player controls more lands than you, you may put a land card from your hand onto "
         "the battlefield.", {"count": 0, "toHand": 2}),
        ("Land Tax", "Enchantment",
         "At the beginning of your upkeep, if an opponent controls more lands than you, you may search "
         "your library for up to three basic land cards, reveal them, put them into your hand, then "
         "shuffle.", None),
        ("Eye of Ugin", "Legendary Land",
         "Colorless Eldrazi spells you cast cost {2} less to cast.\n{7}, {T}: Search your library for a "
         "colorless creature card, reveal it, put it into your hand, then shuffle.", None),
    ]

    def test_ramp_spells_move_the_lands_their_text_says(self):
        for name, type_line, text, expected in self.RAMP_CASES:
            with self.subTest(card=name):
                got = exporter.parse_land_ramp_profile({"type_line": type_line, "oracle_text": text})
                if expected is None:
                    self.assertIsNone(got)
                    continue
                for key, want in expected.items():
                    self.assertEqual(got[key], want, key)

    def test_land_fetching_permanents(self):
        verge = self.model("Land", "This land enters tapped.\n{T}: Add {C}.\n{2}, {T}, Sacrifice this "
                           "land: Search your library for a Forest card and a Plains card, put them "
                           "onto the battlefield tapped, then shuffle.")
        self.assertEqual((verge["landFetch"]["count"], verge["landFetch"]["perType"],
                          verge["landFetch"]["cost"]["total"]), (2, ["Forest", "Plains"], 2))
        myriad = self.model("Land", "This land enters tapped.\n{T}: Add {C}.\n{2}, {T}, Sacrifice this "
                            "land: Search your library for up to two basic land cards that share a land "
                            "type, put them onto the battlefield tapped, then shuffle.")
        self.assertEqual((myriad["landFetch"]["count"], myriad["landFetch"]["sharedType"]), (2, True))
        elder = self.model("Creature — Snake Shaman", "Sacrifice this creature: Search your library "
                           "for a basic land card, put that card onto the battlefield tapped, then "
                           "shuffle.", colors=("G",), power="1")
        self.assertEqual((elder["landFetch"]["count"], elder["landFetch"]["cost"]["total"],
                          elder["manaAtoms"]), (1, 0, []))
        bauble = self.model("Artifact", CARDS["Wayfarer's Bauble"]["oracle_text"])
        self.assertEqual(bauble["landFetch"]["cost"]["total"], 2)

    def test_only_lasting_mana_and_land_ramp_are_mana_sources(self):
        cases = {"Sol Ring": True, "Elvish Archdruid": True, "Cultivate": True,
                 "Krark-Clan Ironworks": False, "Mana Vault": False, "Lotus Petal": False,
                 "Archaeomancer's Map": False, "Mox Amber": False, "Big Score": False,
                 # A mana Aura on a land type: mana every turn once it is cast.
                 "Utopia Sprawl": True}
        texts = {name: text for name, _, text, *_ in self.CASES}
        types = {name: type_line for name, type_line, *_ in self.CASES}
        texts.update({"Sol Ring": "{T}: Add {C}{C}.", "Cultivate": CARDS["Cultivate"]["oracle_text"],
                      "Archaeomancer's Map": self.RAMP_CASES[5][2]})
        types.update({"Sol Ring": "Artifact", "Cultivate": "Sorcery", "Archaeomancer's Map": "Artifact"})
        for name, expected in cases.items():
            with self.subTest(card=name):
                meta = {"type_line": types[name], "oracle_text": texts[name], "mana_cost": "{3}",
                        "cmc": 3, "colors": [], "power": "2"}
                profile = exporter.build_goldfish_profile(
                    name=name, meta=meta, category_names=set(), primary_role=None, commander_colors=["G"],
                    commander_name="Other")
                self.assertEqual(exporter.is_mana_source(profile), expected)


class UtopiaSprawlGoldfishTests(unittest.TestCase):
    """Utopia Sprawl ("Enchant Forest") in two pinned games
    (ComboCheckSubstituteTests.pinned_deal): kept seven of three lands, the
    Aura and three {20} sorceries; every draw a land of the same kind. With
    Command Tower only ({G} or {W}: it can pay the Aura's {G}, and it is no
    Forest) it has nothing to enchant and is never cast; with Forests it is
    cast on turn 1 beside the first Forest. The commander costs {20}."""

    def casts(self, land: str) -> dict:
        huge = {f"Probe Huge {k}": {"type_line": "Sorcery", "oracle_text": "", "mana_cost": "{20}", "cmc": 20,
                                    "colors": []} for k in "ABC"}
        metadata = dict(huge, **{name: FLEET_METADATA[name] for name in (land, "Utopia Sprawl")},
                        **{"Probe Commander": {"type_line": "Legendary Creature — Human", "oracle_text": "",
                                               "mana_cost": "{20}", "cmc": 20, "colors": []}})
        opening = [land] * 3 + ["Utopia Sprawl"] + sorted(huge)
        library = [land] * 15
        names = list(dict.fromkeys(opening + library))
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in names]}
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, "Probe Commander", ["G", "W"],
                                                  "synthetic-sprawl")
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return casts

    def test_it_is_cast_only_with_a_forest_out(self):
        self.assertEqual(
            ([turn for turn, names in sorted(self.casts("Command Tower").items()) if "Utopia Sprawl" in names],
             [turn for turn, names in sorted(self.casts("Forest").items()) if "Utopia Sprawl" in names]),
            ([], [1]))


class ManaBoardTests(unittest.TestCase):
    """Board terms read on the goldfish's own battlefield (M5): every card is
    put onto the battlefield on turn 1 and the turn-3 sources are read, so
    each counts. Card texts copied from data/card-metadata.json (2026-11-19).
    """

    TEXTS = {
        "Forest": ("Basic Land — Forest", "({T}: Add {G}.)", ()),
        "Swamp": ("Basic Land — Swamp", "({T}: Add {B}.)", ()),
        "Wastes": ("Basic Land", "{T}: Add {C}.", ()),
        "Tainted Wood": ("Land", CARDS["Tainted Wood"]["oracle_text"], ()),
        "Urborg, Tomb of Yawgmoth": ("Legendary Land", "Each land is a Swamp in addition to its other land types.", ()),
        "Urza's Mine": ("Land — Urza's Mine", "{T}: Add {C}. If you control an Urza's Power-Plant and an Urza's Tower, add {C}{C} instead.", ()),
        "Urza's Tower": ("Land — Urza's Tower", "{T}: Add {C}. If you control an Urza's Mine and an Urza's Power-Plant, add {C}{C}{C} instead.", ()),
        "Planar Nexus": ("Land", "This land is every nonbasic land type.\n{T}: Add {C}.\n{1}, {T}: Add one mana of any color.", ()),
        "Urza's Workshop": ("Land — Urza's", "{T}: Add {C}.\nMetalcraft — {T}: Add {C} for each Urza's land you control. Activate only if you control three or more artifacts.", ()),
        "Mind Stone": ("Artifact", "{T}: Add {C}.\n{1}, {T}, Sacrifice this artifact: Draw a card.", ()),
        "Elvish Archdruid": ("Creature — Elf Druid", "Other Elf creatures you control get +1/+1.\n{T}: Add {G} for each Elf you control.", ("G",)),
        "Llanowar Elves": ("Creature — Elf Druid", "{T}: Add {G}.", ("G",)),
        "Three Tree Mascot": ("Artifact Creature — Shapeshifter", "Changeling\n{1}: Add one mana of any color. Activate only once each turn.", ()),
        "Cabal Coffers": ("Land", "{2}, {T}: Add {B} for each Swamp you control.", ()),
        "Bloom Tender": ("Creature — Elf Druid", "Vivid — {T}: For each color among permanents you control, add one mana of that color.", ("G",)),
        "Probe BB": ("Creature — Test", "", ("B",)),
        "Fiend Artisan": ("Creature — Nightmare", (
            "This creature gets +1/+1 for each creature card in your graveyard.\n{X}{B/G}, {T}, Sacrifice another "
            "creature: Search your library for a creature card with mana value X or less, put it onto the "
            "battlefield, then shuffle. Activate only as a sorcery."), ("B", "G")),
        "Mox Amber": ("Legendary Artifact", "{T}: Add one mana of any color among legendary creatures and planeswalkers you control.", ()),
        "Legend": ("Legendary Creature — Human", "", ("U", "R")),
        "Crypt Ghast": ("Creature — Spirit", "Extort\nWhenever you tap a Swamp for mana, add an additional {B}.", ("B",)),
        "Badgermole Cub": ("Creature — Badger Mole", "When this creature enters, earthbend 1.\nWhenever you tap a creature for mana, add an additional {G}.", ("G",)),
        "Forsaken Monument": ("Legendary Artifact", "Colorless creatures you control get +2/+2.\nWhenever you tap a permanent for {C}, add an additional {C}.", ()),
        "Sol Ring": ("Artifact", "{T}: Add {C}{C}.", ()),
        "Nykthos, Shrine to Nyx": ("Legendary Land", "{T}: Add {C}.\n{2}, {T}: Choose a color. Add an amount of mana of that color equal to your devotion to that color.", ()),
        "Llanowar Tribe": ("Creature — Elf Druid", "{T}: Add {G}{G}{G}.", ("G",)),
        "Shrine of the Forsaken Gods": ("Land", "{T}: Add {C}.\n{T}: Add {C}{C}. Spend this mana only to cast colorless spells. Activate only if you control seven or more lands.", ()),
        "Urza, Lord High Artificer": ("Legendary Creature — Human Artificer", CARDS["Urza, Lord High Artificer"]["oracle_text"], ("U",)),
        "Reflecting Pool": ("Land", "{T}: Add one mana of any type that a land you control could produce.", ()),
        "Chromatic Lantern": ("Artifact", "Lands you control have \"{T}: Add one mana of any color.\"\n{T}: Add one mana of any color.", ()),
        "Basalt Monolith": ("Artifact", CARDS["Basalt Monolith"]["oracle_text"], ()),
        "Zero Trinket": ("Artifact", "", ()),
        # perpetual-bloom (2026-11-27), texts from data/card-metadata.json.
        "Plains": ("Basic Land — Plains", "({T}: Add {W}.)", ()),
        "Gathering Place": ("Land", "{T}: Add {C}.\n{T}: Add {G} or {W}. Activate only if this land entered this "
                            "turn or if you control a basic land.", ()),
        "Temple Garden": ("Land — Forest Plains", "({T}: Add {G} or {W}.)\nAs this land enters, you may pay 2 life. "
                          "If you don't, it enters tapped.", ()),
        "Utopia Sprawl": ("Enchantment — Aura", "Enchant Forest\nAs this Aura enters, choose a color.\nWhenever "
                          "enchanted Forest is tapped for mana, its controller adds an additional one mana of the "
                          "chosen color.", ("G",)),
        "Jadzia Dax, Living Legacy": ("Legendary Creature — Trill Scientist",
                                      "At the beginning of your first main phase, put a +1/+1 counter on Jadzia Dax, "
                                      "then add an amount of {G} equal to the number of counters on her.\nTransfer "
                                      "Symbiont — {2}{G}, Discard this card: Put two +1/+1 counters on target "
                                      "creature.", ("G",)),
        "Urza's Saga": ("Enchantment Land — Urza's Saga", CARDS.get("Urza's Saga", {}).get("oracle_text") or "I — This Saga gains \"{T}: Add {C}.\"\nII — This Saga gains \"{2}, {T}: Create a token.\"\nIII — Search your library for an artifact card with mana cost {0} or {1}, put it onto the battlefield, then shuffle.", ()),
    }
    TEXTS["Disciple of Freyalise // Garden of Freyalise"] = (
        "Creature — Elf Druid // Land",
        "When this creature enters, you may sacrifice another creature. If you do, you gain X life "
        "and draw X cards, where X is that creature's power.", ("G",))
    BACKS = {"Disciple of Freyalise // Garden of Freyalise": {
        "type_line": "Land",
        "oracle_text": "As this land enters, you may pay 3 life. If you don't, it enters tapped.\n{T}: Add {G}."}}
    COSTS = {"Llanowar Tribe": "{G}{G}{G}", "Elvish Archdruid": "{1}{G}{G}", "Llanowar Elves": "{G}",
             "Bloom Tender": "{1}{G}", "Probe BB": "{B}{B}", "Fiend Artisan": "{B/G}{B/G}",
             "Disciple of Freyalise // Garden of Freyalise": "{3}{G}{G}{G}"}

    def board(self, names, colours=("B", "G"), read_turn=3):
        metadata = {name: {"type_line": self.TEXTS[name][0], "oracle_text": self.TEXTS[name][1],
                           "colors": list(self.TEXTS[name][2]),
                           "mana_cost": self.COSTS.get(name, "" if "Land" in self.TEXTS[name][0].split(" // ")[0]
                                                       else "{0}"),
                           "cmc": 0, "power": "1"} for name in names}
        for name in names:
            if name in self.BACKS:
                metadata[name]["back_face"] = self.BACKS[name]
        context = exporter.build_goldfish_context(
            list(names), {"decklist": []}, metadata, "Legend" if "Legend" in names else names[0],
            list(colours), "synthetic-board")
        profiles = context["profiles"]
        permanents, lands = [], []
        for name in names:
            if profiles[name]["isLand"]:
                exporter.put_land_onto_battlefield(name, 1, False, permanents, lands, profiles, list(colours))
            else:
                exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]),
                                              [], [], permanents, lands, profiles, list(colours))
        return mana_letters(exporter.board_mana(permanents, read_turn, profiles))

    def test_perpetual_bloom_gates_and_trigger_mana_on_the_battlefield(self):
        # Commander colours G/W. Gathering Place: {C}, and {G} or {W} with a
        # basic land (Temple Garden is not basic). Utopia Sprawl: one mana of
        # either commander colour while a Forest (Temple Garden is one) is out.
        # Jadzia: {G} from the turn after she enters (cast turn 1: none on 1).
        cases = [
            (["Gathering Place"], 3, ["C"]),
            (["Gathering Place", "Temple Garden"], 3, ["C", "WG"]),
            (["Gathering Place", "Plains"], 3, ["W", "WGC"]),
            (["Utopia Sprawl"], 3, []),
            (["Utopia Sprawl", "Plains"], 3, ["W"]),
            (["Utopia Sprawl", "Temple Garden"], 3, ["WG", "WG"]),
            (["Jadzia Dax, Living Legacy"], 3, ["G"]),
            (["Jadzia Dax, Living Legacy"], 1, []),
        ]
        for names, turn, want in cases:
            with self.subTest(names=names, turn=turn):
                self.assertEqual(self.board(names, colours=("G", "W"), read_turn=turn), want)

    def test_board_terms(self):
        cases = [
            # Tainted Wood's B/G needs a Swamp.
            (["Tainted Wood", "Forest"], ["C", "G"]),
            (["Tainted Wood", "Swamp"], ["B", "BGC"]),
            # Urborg makes every land a Swamp.
            # and every land can tap for {B} (F2: colour only, one mana).
            (["Tainted Wood", "Forest", "Urborg, Tomb of Yawgmoth"], ["B", "BG", "BGC"]),
            # Tron: Planar Nexus is a Power-Plant.
            (["Urza's Mine", "Urza's Tower"], ["C", "C"]),
            (["Urza's Mine", "Urza's Tower", "Planar Nexus"], ["C"] * 6),
            # Metalcraft: one {C} per Urza's land with three artifacts out.
            (["Urza's Workshop", "Urza's Mine", "Mind Stone", "Mind Stone"], ["C"] * 4),
            (["Urza's Workshop", "Urza's Mine", "Mind Stone", "Mind Stone", "Mind Stone"], ["C"] * 6),
            # Archdruid counts itself, Llanowar Elves and the changeling: three.
            (["Elvish Archdruid", "Llanowar Elves", "Three Tree Mascot"], ["G"] * 4),
            # Coffers: three Swamps less its {2}.
            (["Cabal Coffers", "Swamp", "Swamp", "Swamp"], ["B"] * 4),
            # Vivid: green (itself) and black (Probe BB).
            (["Bloom Tender", "Probe BB"], ["B", "G"]),
            # Mox Amber: the legendary creature's colours.
            (["Mox Amber"], []),
            (["Mox Amber", "Legend"], ["UR"]),
            # Crypt Ghast: one more {B} per Swamp.
            (["Crypt Ghast", "Swamp", "Swamp"], ["B"] * 4),
            # Badgermole Cub: one more {G} for Llanowar Elves and its earthbent land.
            (["Badgermole Cub", "Llanowar Elves", "Forest"], ["G"] * 4),
            # ... and for a count creature tapped for mana (Elvish Archdruid).
            (["Badgermole Cub", "Elvish Archdruid", "Forest"], ["G"] * 4),
            # Reflecting Pool: what the other lands could make; nothing alone.
            (["Reflecting Pool"], []),
            (["Reflecting Pool", "Forest", "Swamp"], ["B", "BG", "G"]),
            # Chromatic Lantern: every land makes any colour (one mana each).
            (["Chromatic Lantern", "Forest"], ["BG", "BG"]),
            # Forsaken Monument: one more {C} on Basalt Monolith's one-shot {C}{C}{C}.
            (["Forsaken Monument", "Basalt Monolith"], ["C"] * 4),
            # Forsaken Monument: one more {C} per permanent tapped for {C}.
            (["Forsaken Monument", "Sol Ring", "Wastes"], ["C"] * 5),
            # Nykthos in a green deck: devotion 3 + 2 = 5, less its {2}: three,
            # beside Llanowar Tribe's three and the Archdruid's two Elves.
            (["Nykthos, Shrine to Nyx", "Llanowar Tribe", "Elvish Archdruid"], ["G"] * 8),
            # Devotion 3 nets one: one mana, {C} or {G}.
            (["Nykthos, Shrine to Nyx", "Llanowar Tribe"], ["G", "G", "G", "GC"]),
            # A hybrid symbol counts toward each of its colours (CR 700.5),
            # green second too: Fiend Artisan ({B/G}{B/G}) makes devotion
            # 3 + 2 = 5, less {2}: three, beside Llanowar Tribe's three.
            (["Nykthos, Shrine to Nyx", "Llanowar Tribe", "Fiend Artisan"], ["G"] * 6),
            # An MDFC played as its land face has no mana cost: no devotion.
            (["Nykthos, Shrine to Nyx", "Llanowar Tribe", "Disciple of Freyalise // Garden of Freyalise"],
             ["G", "G", "G", "G", "GC"]),
            # Shrine of the Forsaken Gods: {C}{C} from seven lands.
            (["Shrine of the Forsaken Gods"] + ["Wastes"] * 5, ["C"] * 6),
            (["Shrine of the Forsaken Gods"] + ["Wastes"] * 6, ["C"] * 8),
        ]
        for names, expected in cases:
            colours = (("C",) if "Wastes" in names or "Urza's Mine" in names
                       else ("G",) if "Nykthos, Shrine to Nyx" in names else ("B", "G"))
            with self.subTest(board=names):
                self.assertEqual(self.board(names, colours), expected)

    def test_a_saga_makes_mana_until_its_last_chapter(self):
        # Urza's Saga enters on turn 1 with chapter I ("gains {T}: Add {C}").
        # Chapter III triggers on turn 3 and it is tapped for {C} before it
        # resolves and the Saga is sacrificed: {C} on turns 1 to 3.
        self.assertEqual(self.board(["Urza's Saga"], ("W",), read_turn=3), ["C"])
        self.assertEqual(self.board(["Urza's Saga"], ("W",), read_turn=4), [])

    def test_urza_taps_his_construct_and_idle_artifacts(self):
        # Urza alone: his Construct token pays one {U}. An artifact with no
        # mana of its own (Zero Trinket) pays another; Mind Stone taps for
        # its own {C} instead.
        self.assertEqual(self.board(["Urza, Lord High Artificer"], ("U",), read_turn=1), ["U"])
        self.assertEqual(self.board(["Urza, Lord High Artificer", "Zero Trinket"], ("U",),
                                    read_turn=1), ["U", "U"])
        self.assertEqual(self.board(["Urza, Lord High Artificer", "Mind Stone"], ("U",),
                                    read_turn=1), ["C", "U"])

    def test_a_pathway_enters_as_the_face_of_a_missing_colour(self):
        metadata = {"Brightclimb Pathway": CARDS["Brightclimb Pathway"]}
        context = exporter.build_goldfish_context(
            ["Brightclimb Pathway"], {"decklist": []}, metadata, "Brightclimb Pathway", ["W", "B"], "x")
        profiles = dict(context["profiles"], Plains={"landTypes": frozenset({"Plains"}), "eachLandIs": None})
        # No land out: a tie, the front face (W).
        record = exporter.put_land_onto_battlefield(
            "Brightclimb Pathway", 1, False, [], [], profiles, ["W", "B"])
        self.assertEqual(mana_letters(record["manaAtoms"]), ["W"])
        # A Plains out: the back face (B) adds the missing colour.
        record = exporter.put_land_onto_battlefield(
            "Brightclimb Pathway", 1, False, [],
            [{"name": "Plains", "colors": {"W"}, "subtypes": {"Plains"}, "isBasic": True}],
            profiles, ["W", "B"])
        self.assertEqual(mana_letters(record["manaAtoms"]), ["B"])


class ManaModelGoldfishTests(unittest.TestCase):
    """The mana model through the goldfish turn loop, with the opening fixed
    (the mulligan's shuffle replaced by a given hand and library, as in
    DrawEngineGoldfishTests); card data from CARDS. The commander is The
    Ur-Dragon, which these lands never cast, unless a case names another.
    library.pop() draws from the end, and turn 1 draws too (CR 103.8c), so a
    library whose card for turn 2 is the second from the end has, at the end,
    a card that changes nothing in the turns the case reads (Probe Nine,
    castable only with nine mana; Probe BB, which a deck without black never
    casts).
    """

    def _run(self, hand, library, colors=("C",), commander="The Ur-Dragon", deck_id="synthetic-mana"):
        decklist = hand + library
        # Probe Kill, a removal instant, is held back as interaction by its role.
        context = exporter.build_goldfish_context(
            decklist, {"decklist": [{"name": "Probe Kill", "primary_role": "removal-spot"}]}, CARDS, commander,
            list(colors), deck_id)
        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(library, hand)):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn

    @staticmethod
    def _series(by_turn, key, turns=6):
        return [by_turn[turn][key] for turn in range(1, turns + 1)]

    def test_one_shot_mana_waits_for_the_turn_that_spends_it(self):
        # Turn 1: Wastes pays Mana Vault; its {C}{C}{C} is not needed, so it is
        # kept (available 1 + 3). Turn 2 draws Probe Five: two Wastes and the
        # Vault pay {5} (available 5), spending the Vault. Turn 3 on: Wastes
        # only. Forced onto turn 1, the Vault's mana would be gone and Probe
        # Five would wait for turn 5. Probe Five deals 5 from turn 3.
        library = ["Probe Nine"] * 91 + ["Probe Five", "Probe Nine"]
        by_turn = self._run(["Mana Vault"] + ["Wastes"] * 6, library)
        self.assertEqual(self._series(by_turn, "availableMana"), [4, 5, 3, 4, 5, 6])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 5, 10, 15, 20])

    def test_a_spent_self_sacrificing_source_leaves(self):
        # Turn 1: Wastes and Lotus Petal pay Probe Two; the Petal is sacrificed
        # as its mana is spent, so it is gone from every later reading of turn
        # 1 (its mana counts for the turn). Probe Two deals 2 from turn 2.
        boards = []
        original = exporter.metrics_from_board

        def recording(**kwargs):  # call-through spy
            boards.append(sorted(p["name"] for p in kwargs["permanents"] if p["kind"] != "land"))
            return original(**kwargs)

        with patch.object(exporter, "metrics_from_board", recording):
            by_turn = self._run(["Lotus Petal", "Probe Two"] + ["Wastes"] * 5, ["Probe Nine"] * 92)
        self.assertEqual(self._series(by_turn, "availableMana"), [2, 2, 3, 4, 5, 5])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 2, 4, 6, 8, 10])
        self.assertEqual(boards[:2], [["Probe Two"], ["Probe Two"]])

    def test_a_cast_trigger_adds_mana_for_the_next_spell(self):
        # Birgi ({2}{R}) is cast on turn 3 with the three Mountains. Turn 4
        # draws the second Probe Two: the first costs two of the three
        # Mountains and Birgi adds {R}, which with the third Mountain pays the
        # second. Combat: Birgi 3 from turn 4, each Probe Two 2 from turn 5.
        # Turn 4's available mana counts Birgi's two {R}: 3 + 2. Birgi's
        # trigger does not tap her: she attacks.
        library = ["Probe Nine"] * 89 + ["Probe Two", "Probe Two", "Probe Nine", "Probe Nine"]
        by_turn = self._run(["Birgi, God of Storytelling // Harnfel, Horn of Bounty"]
                            + ["Mountain"] * 3 + ["Probe Nine"] * 3, library, colors=("R",))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 3, 10, 17])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 5, 3, 3])

    def test_a_conditional_land_turns_on_with_its_condition(self):
        # Turn 1 Tainted Wood (two new colours beat the Swamp's one): {C} only.
        # Turn 2 Swamp: Tainted Wood now adds {B}, so {B}{B} pays Probe BB,
        # which deals 2 from turn 3. Without the Swamp check it never could.
        by_turn = self._run(["Tainted Wood", "Swamp", "Probe BB"] + ["Probe Nine"] * 4,
                            ["Probe Nine"] * 92, colors=("B", "G"))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 2, 4, 6, 8])

    def test_a_land_face_is_played_and_enters_tapped(self):
        # Hagra Mauling is the only land in hand: played as Hagra Broodpit,
        # which enters tapped (turn 1: 0) and makes {B} from turn 2; Swamps
        # follow from the library (turn 1 draws a Probe Nine).
        by_turn = self._run(["Hagra Mauling // Hagra Broodpit"] + ["Probe Nine"] * 6,
                            ["Swamp"] * 91 + ["Probe Nine"], colors=("B",))
        self.assertEqual(self._series(by_turn, "availableMana"), [0, 2, 3, 4, 5, 6])

    def test_a_basic_fetch_enters_untapped_with_three_other_lands(self):
        # Fabled Passage is cracked as it is played: the Forest it finds enters
        # tapped and untaps with four lands. Below three other lands it would
        # stay tapped, so the hand's Forests go first; on turn 4 the Forest
        # from the library enters untapped and the Passage is gone. With no
        # basic left in the library it finds nothing and makes nothing.
        hand = ["Fabled Passage", "Forest", "Forest", "Forest"] + ["Probe Nine"] * 3
        by_turn = self._run(list(hand), ["Forest"] + ["Probe Nine"] * 91, colors=("G",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 4, 4, 4])
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 3, 4, 4, 4])
        by_turn = self._run(list(hand), ["Probe Nine"] * 92, colors=("G",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 3, 3, 3])

    def test_a_typed_fetch_puts_a_land_of_its_types_onto_the_battlefield(self):
        # Turn 1 Polluted Delta is cracked for the Swamp in the library. Turn 2
        # Drowned Catacomb ("enters tapped unless you control an Island or a
        # Swamp") sees that Swamp and enters untapped: Probe BB on turn 2.
        # With the Delta kept as a stand-in the Catacomb would enter tapped.
        by_turn = self._run(["Polluted Delta", "Drowned Catacomb", "Probe BB"] + ["Probe Nine"] * 4,
                            ["Swamp"] + ["Probe Nine"] * 91, colors=("U", "B"))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 2, 2, 2, 2])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 2, 4, 6, 8])

    def test_cultivate_puts_one_land_onto_the_battlefield_and_one_in_hand(self):
        # Turn 3: Cultivate fetches a tapped Forest and puts the other in hand
        # (lands 4); turn 4 plays it (lands 5). Two Forests sit at the bottom
        # of the library for the search.
        library = ["Forest", "Forest"] + ["Probe Nine"] * 90
        by_turn = self._run(["Cultivate", "Forest", "Forest", "Forest"] + ["Probe Nine"] * 3,
                            library, colors=("G",))
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 4, 5, 5, 5])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 5, 5, 5])

    def test_a_one_shot_source_is_not_cast_ahead_of_the_commander(self):
        # Turn 5 draws Probe Petal Four ({4}; "{T}, Sacrifice this artifact:
        # Add {C}{C}") with five Wastes out, the first turn Probe Commander
        # ({5}) is castable. The Petal's one-shot {C}{C} is not a mana source
        # for the cast order, so the commander comes first. Sorted as ramp,
        # the Petal would go first and leave 1 + 2 mana: the commander would
        # wait for turn 6.
        library = ["Probe Nine"] * 88 + ["Probe Petal Four"] + ["Probe Nine"] * 4
        by_turn = self._run(["Wastes"] * 6 + ["Probe Nine"], library, commander="Probe Commander")
        self.assertEqual(self._series(by_turn, "commanderCast"), [0, 0, 0, 0, 1, 1])

    def test_a_land_fetching_permanent_is_activated_with_spare_mana(self):
        # Turn 1: Wastes casts Wayfarer's Bauble. Turn 2: two Wastes pay its
        # {2} at the end of the turn and a Wastes from the library enters
        # tapped: the board, read after that, has three lands; the turn had two
        # mana. Turn 3 has four lands, all untapped.
        library = ["Wastes"] + ["Probe Nine"] * 91
        by_turn = self._run(["Wayfarer's Bauble"] + ["Wastes"] * 6, library)
        self.assertEqual(self._series(by_turn, "lands"), [1, 3, 4, 5, 6, 7])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 4, 5, 6, 7])

    def test_a_land_fetch_that_gains_no_land_is_not_activated(self):
        # Krosan Verge: "{2}, {T}, Sacrifice this land: Search your library for
        # a Forest card and a Plains card, put them onto the battlefield
        # tapped". With only Forests in the library it would trade itself for
        # one land: kept. With a Plains too it nets a land: activated.
        verge = {"type_line": "Land", "mana_cost": "", "cmc": 0, "colors": [], "oracle_text": (
            "This land enters tapped.\n{T}: Add {C}.\n{2}, {T}, Sacrifice this land: Search your "
            "library for a Forest card and a Plains card, put them onto the battlefield tapped, then "
            "shuffle.")}
        plains = {"type_line": "Basic Land — Plains", "mana_cost": "", "cmc": 0, "colors": [],
                  "oracle_text": "({T}: Add {W}.)"}
        metadata = {"Krosan Verge": verge, "Forest": CARDS["Forest"], "Plains": plains}
        for library, expected in ((["Forest", "Forest"], ["Forest", "Forest", "Krosan Verge"]),
                                  (["Forest", "Plains"], ["Forest", "Forest", "Forest", "Plains"])):
            with self.subTest(library=library):
                context = exporter.build_goldfish_context(
                    ["Krosan Verge", "Forest", "Plains"], {"decklist": []}, metadata, "Forest",
                    ["G", "W"], "synthetic-fetch")
                profiles = context["profiles"]
                permanents, lands = [], []
                for name in ("Krosan Verge", "Forest", "Forest"):
                    exporter.put_land_onto_battlefield(name, 1, False, permanents, lands, profiles,
                                                       ["G", "W"])
                exporter.activate_land_fetches(
                    2, exporter.GoldfishManaPool([frozenset("C"), frozenset("G"), frozenset("G")]),
                    list(library), [], permanents, lands, profiles, ["G", "W"])
                self.assertEqual(sorted(p["name"] for p in permanents), expected)

    def test_a_land_that_sacrifices_two_lands_waits_for_them(self):
        # Scorched Ruins needs two other lands. In a colourless deck its {C}
        # outscores a Mountain, so it would be played first; it waits:
        # Mountains on turns 1 and 2, then Ruins on turn 3 for its net {C}{C}.
        by_turn = self._run(["Scorched Ruins", "Mountain", "Mountain"] + ["Probe Nine"] * 4,
                            ["Probe Nine"] * 92)
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 4, 4, 4, 4])
        # The two Mountains are gone: one land from turn 3.
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 1, 1, 1, 1])

    def test_lands_given_up_no_longer_count_for_later_lands(self):
        # Turn 3 Scorched Ruins sacrifices both Mountains. On turn 4 Probe
        # Slow Land ("enters tapped unless you control two or more other
        # lands") sees one other land and enters tapped: 4 mana, 5 from
        # turn 5. Counting the sacrificed Mountains it would enter untapped.
        by_turn = self._run(["Scorched Ruins", "Mountain", "Mountain", "Probe Slow Land"]
                            + ["Probe Nine"] * 3, ["Probe Nine"] * 92)
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 1, 2, 2, 2])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 4, 4, 5, 5])

    def test_lands_an_entering_trigger_takes_are_tapped_first(self):
        # Turn 3 draws Probe Two; Lotus Field enters tapped and its trigger
        # sacrifices both Wastes, tapped for {C}{C} in response, which casts
        # Probe Two that turn (2 damage from turn 4). From turn 4 Lotus Field
        # alone makes 3.
        by_turn = self._run(["Lotus Field", "Wastes", "Wastes"] + ["Probe Nine"] * 4,
                            ["Probe Nine"] * 90 + ["Probe Two", "Probe Nine", "Probe Nine"])
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 1, 1, 1, 1])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 2, 3, 3, 3])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 2, 4, 6])

    def test_a_land_returned_to_the_hand_is_played_again(self):
        # Turn 2 Simic Growth Chamber returns the Forest (tapped for {G}
        # first) and enters tapped; turn 3 plays the Forest again.
        by_turn = self._run(["Simic Growth Chamber", "Forest"] + ["Probe Nine"] * 5,
                            ["Probe Nine"] * 92, colors=("U", "G"))
        self.assertEqual(self._series(by_turn, "lands"), [1, 1, 2, 2, 2, 2])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 1, 3, 3, 3, 3])

    def test_a_mana_creature_attacks_when_the_lands_pay(self):
        # Turn 1 Forest and Llanowar Elves. Turn 2 the two Forests pay Probe
        # Two, so the Elves attack (1). Turn 3 the Elves and Probe Two attack.
        by_turn = self._run(["Llanowar Elves", "Forest", "Forest", "Probe Two"] + ["Probe Nine"] * 3,
                            ["Probe Nine"] * 92, colors=("G",))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 1, 4, 7, 10, 13])

    def test_a_mana_creature_tapped_for_a_spell_does_not_attack(self):
        # Turn 2 Probe Three needs the two Forests and the Elves: the Elves are
        # tapped and do not attack. Turn 3 nothing is cast: Elves 1 + Probe 3.
        by_turn = self._run(["Llanowar Elves", "Forest", "Forest", "Probe Three"] + ["Probe Nine"] * 3,
                            ["Probe Nine"] * 92, colors=("G",))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 4, 8, 12, 16])

    def test_a_mana_creature_that_attacked_has_no_mana_after_combat(self):
        # Turn 2 a Forest casts Wayfarer's Bauble; the Elves attack, so the
        # one Forest left cannot pay the Bauble's {2} at the end of the turn.
        # Turn 3 nothing is cast: the Elves attack again and the two Forests
        # pay it; the Forest from the library enters tapped (the board is read
        # after it).
        library = ["Forest"] + ["Probe Nine"] * 91
        by_turn = self._run(["Llanowar Elves", "Forest", "Forest", "Wayfarer's Bauble"]
                            + ["Probe Nine"] * 3, library, colors=("G",))
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 3, 3, 3, 3])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 1, 2, 3, 4, 5])

    def test_ugins_labyrinth_imprints_a_big_colorless_card(self):
        # With Probe Nine (colourless, mana value 9) in hand Ugin's Labyrinth
        # exiles it and makes {C}{C} from turn 1: Probe Two is cast on turn 1
        # and attacks from turn 2. With no such card it makes {C}: Probe Two
        # waits for turn 2 (the Wastes drawn; turn 1 draws a Probe BB, which
        # a colourless deck never casts).
        library = ["Wastes"] * 91 + ["Probe BB"]
        by_turn = self._run(["Ugin's Labyrinth", "Probe Two", "Probe Nine"] + ["Probe BB"] * 4, list(library))
        self.assertEqual(self._series(by_turn, "availableMana"), [2, 3, 4, 5, 6, 7])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 2, 4, 6, 8, 10])
        by_turn = self._run(["Ugin's Labyrinth", "Probe Two"] + ["Probe BB"] * 5, list(library))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 4, 5, 6])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 2, 4, 6, 8])

    def test_chrome_mox_imprints_a_coloured_card(self):
        # Turn 1 Chrome Mox exiles Probe Kill (a black removal instant, held
        # back as interaction) and taps for {B}: with the Swamp it casts Probe BB on
        # turn 1. With only colourless cards to exile the Mox makes nothing
        # and Probe Two waits for turn 2.
        library = ["Swamp"] * 92
        by_turn = self._run(["Chrome Mox", "Swamp", "Probe BB", "Probe Kill"] + ["Probe Nine"] * 3,
                            library, colors=("B",))
        self.assertEqual(self._series(by_turn, "availableMana"), [2, 3, 4, 5, 6, 7])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 2, 4, 6, 8, 10])
        by_turn = self._run(["Chrome Mox", "Swamp", "Probe Two"] + ["Probe Nine"] * 4,
                            library, colors=("B",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 4, 5, 6])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 2, 4, 6, 8])


class ManaRoundOneGoldfishTests(unittest.TestCase):
    """Review round 1 (2026-11-20): one tapped state per permanent, exact
    payment, fetch lands that fetch, Sagas and self-sacrificing sources that
    leave, mana added during the turn. The ManaModelGoldfishTests harness."""

    _run = ManaModelGoldfishTests._run
    _series = staticmethod(ManaModelGoldfishTests._series)

    def test_one_shot_mana_is_spent_after_the_lands(self):
        # Turn 2 draws Probe Two: the two Wastes pay it and Mana Vault's
        # {C}{C}{C} is kept: 3 + 3 on turn 3, until Probe Nine takes it on
        # turn 6. Spending the Vault with the lands, turn 3 would have 3.
        library = ["Probe Nine"] * 91 + ["Probe Two", "Probe Nine"]
        by_turn = self._run(["Mana Vault"] + ["Wastes"] * 6, library)
        self.assertEqual(self._series(by_turn, "availableMana"), [4, 5, 6, 7, 8, 9])

    def test_basalt_monolith_untaps_on_a_later_turn_with_three_mana_left(self):
        # Turn 3 Basalt Monolith (kept, 3 + 3); turn 4 Probe Five takes four
        # Wastes and one of its {C}: spent, with no mana left to untap it.
        # Turn 5 its five Wastes are unspent, so it untaps at the end of the
        # turn: turn 6 has 6 + 3.
        library = ["Probe Nine"] * 89 + ["Probe Five", "Probe Nine", "Probe Nine"]
        by_turn = self._run(["Basalt Monolith"] + ["Wastes"] * 6, library)
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 6, 7, 5, 9])

    def test_a_snarl_reveals_from_the_hand_at_the_land_drop(self):
        # Turn 1 Shineshadow Snarl reveals the Swamp in hand and enters
        # untapped; turn 2 the Swamp. Not reading the hand, the Swamp would go
        # first and the Snarl would enter tapped on turn 2.
        by_turn = self._run(["Shineshadow Snarl", "Swamp"] + ["Probe Nine"] * 5,
                            ["Probe Nine"] * 92, colors=("W", "B"))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 2, 2, 2, 2])

    def test_a_saga_leaves_after_its_last_chapter(self):
        # Wastes turns 1-2 (the Saga loses the name tie-break), Urza's Saga
        # turn 3 ({C} turns 3-5). On turn 5 it is tapped as chapter III
        # resolves and leaves before the land drop: two lands from turn 5,
        # its {C} still in turn 5's mana.
        by_turn = self._run(["Urza's Saga", "Wastes", "Wastes"] + ["Probe Nine"] * 4,
                            ["Probe Nine"] * 92)
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 3, 3, 2, 2])
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 3, 3, 2])

    def test_a_vigilant_attacker_keeps_its_mana(self):
        # Turn 2 a Forest casts Wayfarer's Bauble; Probe Vigilant Elf attacks
        # untapped, so the other Forest and its {G} pay the Bauble at the end
        # of turn 2 (three lands read). Losing its mana in the attack, the
        # Bauble would wait for turn 3.
        library = ["Forest"] + ["Probe Nine"] * 91
        by_turn = self._run(["Probe Vigilant Elf", "Forest", "Forest", "Wayfarer's Bauble"]
                            + ["Probe Nine"] * 3, library, colors=("G",))
        self.assertEqual(self._series(by_turn, "lands"), [1, 3, 3, 3, 3, 3])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 1, 2, 3, 4, 5])

    def test_a_count_mana_creature_tapped_for_mana_does_not_attack(self):
        # Elvish Archdruid ({T}: Add {G} for each Elf) on turn 3; turn 4 draws
        # Probe Five: four Forests and the Archdruid's {G} pay it, so the
        # Archdruid does not attack on turn 4 (3 from turn 5, Probe Five 5
        # from turn 5). Read as a land's mana it would attack on turn 4.
        library = ["Probe Nine"] * 89 + ["Probe Five", "Probe Nine", "Probe Nine", "Probe Nine"]
        by_turn = self._run(["Elvish Archdruid"] + ["Forest"] * 4 + ["Probe Nine"] * 2,
                            library, colors=("G",))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 0, 8, 16])

    def test_an_untapped_land_from_a_ramp_spell_joins_the_turns_mana(self):
        # Turn 2 two Forests cast Three Visits, which puts a Forest onto the
        # battlefield untapped: its {G} is the turn's third mana.
        by_turn = self._run(["Three Visits", "Forest", "Forest"] + ["Probe Nine"] * 4,
                            ["Forest"] + ["Probe Nine"] * 91, colors=("G",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 3, 3, 3, 3, 3])

    def test_lands_given_up_are_the_ones_with_the_least_mana(self):
        # Ancient Tomb ({C}{C}) turn 1, Wastes turns 2-3, Scorched Ruins turn
        # 4: it sacrifices the two Wastes and keeps the Tomb: 2 + 4 from turn
        # 4. Giving up the Tomb would leave 1 + 4.
        library = ["Probe Nine"] * 89 + ["Scorched Ruins", "Wastes", "Wastes", "Probe Nine"]
        by_turn = self._run(["Ancient Tomb"] + ["Probe Nine"] * 6, library)
        self.assertEqual(self._series(by_turn, "availableMana"), [2, 3, 4, 6, 6, 6])

    def test_a_land_fetch_is_paid_without_the_lands_own_mana(self):
        # Forest turn 1, Myriad Landscape turn 2 (tapped). Turn 3 has no land
        # drop: the Forest alone cannot pay {2} with the Landscape tapped for
        # the ability, so it is kept (two lands). Paying with its own {C} it
        # would fetch the two Forests on turn 3 (three lands read).
        myriad = {"type_line": "Land", "mana_cost": "", "cmc": 0, "colors": [], "oracle_text": (
            "This land enters tapped.\n{T}: Add {C}.\n{2}, {T}, Sacrifice this land: Search your "
            "library for up to two basic land cards that share a land type, put them onto the "
            "battlefield tapped, then shuffle.")}
        with patch.dict(CARDS, {"Myriad Landscape": myriad}):
            by_turn = self._run(["Forest", "Myriad Landscape"] + ["Probe Nine"] * 5,
                                ["Forest", "Forest"] + ["Probe Nine"] * 90, colors=("G",))
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 2, 2, 2, 2])

    def test_chrome_mox_is_not_cast_with_nothing_to_exile(self):
        # Only colourless cards in hand: the Mox stays in hand (no ramp
        # permanent on the battlefield). With Probe Kill to exile it is cast.
        by_turn = self._run(["Chrome Mox", "Swamp", "Probe Two"] + ["Probe Nine"] * 4,
                            ["Swamp"] * 92, colors=("B",))
        self.assertEqual(self._series(by_turn, "ramp"), [0] * 6)
        by_turn = self._run(["Chrome Mox", "Swamp", "Probe Kill"] + ["Probe Nine"] * 4,
                            ["Swamp"] * 92, colors=("B",))
        self.assertEqual(self._series(by_turn, "ramp"), [1] * 6)

    def test_urza_makes_his_mana_the_turn_he_enters(self):
        # Turn 1 Island and Zero Trinket (an artifact with no mana). Turn 4
        # four Islands cast Urza: his Construct and the Trinket pay {U}{U} at
        # once, which casts Probe Two that turn (2 from turn 5).
        library = ["Probe Nine"] * 89 + ["Probe Two", "Island", "Island", "Probe Nine"]
        by_turn = self._run(["Urza, Lord High Artificer", "Island", "Island", "Zero Trinket"]
                            + ["Probe Nine"] * 3, library, colors=("U",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 6, 6, 6])
        # Urza 4 and Probe Two 2 from turn 5.
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 0, 6, 12])

    def test_a_reachable_combo_line_keeps_its_mana_creature_home(self):
        # Probe Combo A ({1}{G}) and Probe Combo B ({G}) are a combo line.
        # Turn 2: two Forests and Llanowar Elves pay both, so the line is
        # ready (comboLethal) and the Elves do not attack. Turn 3 on the line
        # has fired: the Elves attack.
        decklist_hand = ["Llanowar Elves", "Forest", "Forest", "Probe Combo A", "Probe Combo B",
                         "Probe Nine", "Probe Nine"]
        library = ["Probe Nine"] * 92
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe line", "kind": "combo", "pieces": ["Probe Combo A", "Probe Combo B"],
             "cards": ["Probe Combo A", "Probe Combo B"], "description": ""}]}
        context = exporter.build_goldfish_context(decklist_hand + library, deck_data, CARDS,
                                                  "The Ur-Dragon", ["G"], "synthetic-line")
        with patch.object(exporter, "commander_mulligan_goldfish",
                          return_value=(list(library), list(decklist_hand))):
            by_turn, _ = exporter.simulate_goldfish_game(decklist_hand + library, context, 6)
        self.assertEqual(self._series(by_turn, "comboLethal"), [0, 1, 1, 1, 1, 1])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 1, 2, 3, 4])


class ManaLegalityReplayTests(unittest.TestCase):
    """An independent limit on the mana the goldfish spends (review rounds 4
    and 5, after review10r5/legal5.py): seeded games of every fleet deck, and
    after every committed payment each mana it used is checked against what
    the reviewed card table (tests/fixtures/goldfish_mana.json, with the
    cards' type lines, mana costs and oracle text from data/card-metadata.json;
    never the exporter's profiles) says that card can make on that board:

    A  the mana each source pays in a turn is within its cap, a gated or
       counted ability's condition read on the board at that payment, an
       extra trigger's bonus only while its source is on the battlefield and
       its condition holds, an imprint's mana as its entry names it (Chrome
       Mox: one);
    B  each mana's colours are colours that card can make, a gated
       ability's only while its condition holds on that board (Spire of
       Industry), a counted ability's only while it counts one or more
       (Cabal Coffers), a Pathway's those of the face it entered as, an
       imprint's those of the card it exiled (Chrome Mox), both as the game
       chose them (Reflecting Pool: what the other lands' abilities could
       make, costs ignored);
    C  a source tapped before the payment, and not already used this turn,
       does not pay with mana that taps it;
    D  a non-land the table says makes mana from the next turn, a land that
       entered tapped (or that the table says enters tapped) and a land
       creature do not pay the turn they entered;
    E  a permanent's own {T} ability and its {T} mana are not both used in a
       turn;
    F  mana with no source is not spent beyond what was added;
    G  a payment uses exactly as many mana as the cost;
    I  one-shot mana is used at most once per arming (its own mana, plus a
       Monument extra on the {C} while Monument is out), counted per arming;
    J  a creature whose {T} mana paid does not attack that turn, and one
       that attacked does not then pay with it (vigilance excepted, read
       from the card's own text);
    K  whether a mana taps its source agrees with the table (a land's and
       Urza's grant to an artifact do)."""

    DECKS = {"titan-convergence": "sim_titan", "eternal-agony": "sim_rakdos", "gathering-shadow": "sim_grixis",
             "eternal-harvest": "sim_golgari", "witherbloom-the-balancer": "sim_witherbloom",
             "the-white-forge": "sim_mono_white", "verdant-tide": "sim_mono_green",
             "creeping-corruption": "sim_wubg_poison",
             "hidden-legion": "sim_hidden_legion", "zada-hedron-grinder": "sim_zada",
             "exponential-growth": "sim_exponential_growth",
             "stampede-acres": "sim_stampede_acres", "tidal-legion": "sim_tidal_legion",
             "hoard-and-bleed": "sim_hoard_and_bleed",
             "broodfire-hatchery": "sim_broodfire_hatchery", "anvil-chorus": "sim_anvil_chorus",
             # Utopia Sprawl's and Gathering Place's gates, Jadzia's trigger mana.
             "perpetual-bloom": "sim_perpetual_bloom",
             "chain-ignition": "sim_chain_ignition"}
    GAMES = 30
    # armory-protocol (Urza, Lord High Artificer beside artifact creatures,
    # 100 games for review round 5's control mutant) left the fleet on
    # 2026-11-27, and no fleet deck plays Urza now. URZA_DECK stands in for it
    # (test_a_pinned_urza_deck_spends_only_the_mana_the_table_gives), with
    # Urza's entry as the table held it then (URZA_TABLE).
    URZA_TABLE = {"Urza, Lord High Artificer": {
        "mana": ["U"], "board": ["count:idleArtifacts:1:U:0"], "from": "now",
        "note": "taps his Construct token, and each noncreature artifact with no mana of its own (fix 4)",
        "taps": False}}
    # Urza as the commander; mana rocks with mana of their own, noncreature
    # artifacts with none (Urza taps them for {U}: Isochron Scepter too, as in
    # armory-protocol, which held it in no combo line, so it was never kept
    # untapped (urzaKeep); the four with a note-only table entry let check K
    # read the taps flag of his grant), and artifact creatures (he does not
    # tap them).
    URZA_DECK = (["Island"] * 30 + ["Sol Ring", "Mind Stone", "Arcane Signet"]
                 + ["Lightning Greaves", "Whispersilk Cloak", "Skullclamp", "Mithril Coat", "Isochron Scepter"]
                 + ["Ashnod's Altar", "Krark-Clan Ironworks", "Cloud Key", "Sapphire Medallion"]
                 + ["Thought Monitor", "Steel Hellkite", "Kappa Cannoneer", "Armory Automaton"])
    # Tokens with mana of their own that the goldfish puts onto the
    # battlefield, in the table's words, read off the text of the card that
    # makes them (the card table holds cards only). Kwia Vigorbloom's Lotus
    # (perpetual-bloom's LIFE_GAIN_ENGINE): "a colorless artifact token named
    # Lotus with "{T}, Sacrifice this token: Add three mana of any one
    # color.""
    TOKEN_TABLE = {"Lotus": {"once": ["cmd", "cmd", "cmd"], "leaves": True, "oneColour": True, "from": "now",
                             "taps": True}}
    ROOT = Path(__file__).resolve().parent.parent
    BASIC_TYPES = {"Plains", "Island", "Swamp", "Mountain", "Forest"}
    LAND_COLOURS = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}

    @classmethod
    def setUpClass(cls):
        cls.table = dict(json.loads((cls.ROOT / "tests" / "fixtures" / "goldfish_mana.json").read_text()),
                         **cls.TOKEN_TABLE)
        cls.meta = json.loads((cls.ROOT / "data" / "card-metadata.json").read_text())

    # ---- what a card is, read from the metadata and the table
    def type_line(self, name):
        return (self.meta.get(name, {}).get("type_line", "") or "").split(" // ")[0]

    def land_type_line(self, name):
        """The type line of the face a land is played as (a modal DFC's back)."""
        meta = self.meta.get(name, {})
        if "Land" not in self.type_line(name) and meta.get("back_face"):
            return meta["back_face"].get("type_line", "")
        return self.type_line(name)

    def has_type(self, permanent, word, permanents):
        if permanent.get("kind") == "land":
            words = set(re.findall(r"[A-Za-z'-]+", self.land_type_line(permanent["name"])))
            if word == "Swamp" and any(p["name"] == "Urborg, Tomb of Yawgmoth" for p in permanents):
                return True
            return word in words or bool(self.table.get(permanent["name"], {}).get("everyNonbasicType")
                                         and word not in self.BASIC_TYPES)
        words = set(re.findall(r"[A-Za-z'-]+", self.type_line(permanent["name"])))
        oracle = self.meta.get(permanent["name"], {}).get("oracle_text", "") or ""
        return word in words or ("Changeling" in oracle and word not in self.BASIC_TYPES
                                 and word not in {"Creature", "Artifact", "Land", "Enchantment"})

    def devotion(self, permanents, colour):
        total = 0
        for p in permanents:
            if p.get("kind") != "land":
                cost = (self.meta.get(p["name"], {}).get("mana_cost", "") or "").split(" // ")[0]
                total += sum(1 for sym in re.findall(r"\{([^}]+)\}", cost) if colour in sym.split("/"))
        return total

    def condition(self, parts, permanents):
        """A table gate ("landTypes:A|B", "atLeast:Type:N", "anyType:A|B")
        read on the board."""
        kind = parts[0]
        if kind == "landTypes":
            return all(any(p.get("kind") == "land" and self.has_type(p, t, permanents) for p in permanents)
                       for t in parts[1].split("|"))
        if kind == "atLeast":
            return sum(1 for p in permanents if self.has_type(p, parts[1], permanents)) >= int(parts[2])
        return any(p.get("kind") == "land" and self.has_type(p, t, permanents)
                   for p in permanents for t in parts[1].split("|"))

    @staticmethod
    def expand(atom, cmd):
        if atom == "cmd":
            return set(cmd) or {"C"}
        if atom == "C+cmd":
            return {"C"} | set(cmd)
        return set(atom)

    def lasting_cap(self, name, permanents, cmd):
        entry = self.table.get(name, {})
        # An imprint makes the mana its table entry names: its atoms, or one
        # mana of the exiled card's colours ("colors": Chrome Mox).
        imprint = entry.get("imprint")
        imprint_cap = 0 if not imprint else 1 if imprint["atoms"] == "colors" else len(imprint["atoms"])
        cap = max(len(entry.get("mana", [])), 1 if entry.get("faces") else 0, imprint_cap)
        for term in entry.get("board", []):
            parts = term.split(":")
            if parts[0] == "gate":
                if self.condition(parts[1:-1], permanents):
                    cap = max(cap, len(parts[-1].split(",")))
            elif parts[0] == "count" and parts[1] == "type":
                if len(parts) > 5 and not self.condition(parts[5:], permanents):
                    continue
                cap = max(cap, sum(1 for p in permanents if self.has_type(p, parts[2], permanents)) - int(parts[4]))
            elif parts[0] == "count" and parts[1] == "devotion":
                colours = cmd if parts[2] == "cmd" else list(parts[2])
                cap = max([cap] + [self.devotion(permanents, c) - int(parts[3]) for c in colours])
            elif parts[0] == "count" and parts[1] == "idleArtifacts":
                cap = max(cap, int(parts[2]))
            elif parts[0] == "vivid":
                cap = max(cap, len(set().union(*(set(self.meta.get(p["name"], {}).get("colors") or [])
                                                  for p in permanents))))
            elif parts[0] in ("legendColors", "landColors"):
                cap = max(cap, 1)
        return cap

    def urza_eligible(self, record, permanents):
        entry = self.table.get(record["name"], {})
        type_line = self.type_line(record["name"])
        return (any(p["name"] == "Urza, Lord High Artificer" for p in permanents) and "Artifact" in type_line
                and "Creature" not in type_line and record.get("kind") != "land"
                and not (entry.get("mana") or entry.get("once") or entry.get("board")))

    def extras(self, permanents):
        """The table's "extra" terms of the permanents on the battlefield."""
        return [term.split(":") for p in permanents for term in self.table.get(p["name"], {}).get("board", [])
                if term.startswith("extra")]

    def caps(self, record, permanents, cmd):
        """(lasting, one-shot) mana one record can make on this board."""
        name = record["name"]
        if name.endswith("(earthbent land)"):
            return 1, 0
        entry = self.table.get(name, {})
        lasting, once = self.lasting_cap(name, permanents, cmd), len(entry.get("once", []))
        if record.get("kind") == "land" and lasting == 0 and any(
                self.table.get(p["name"], {}).get("landGrant") for p in permanents):
            lasting = 1
        if self.urza_eligible(record, permanents):
            lasting += 1
        type_line = self.type_line(name)
        for _, source, _, _ in self.extras(permanents):
            if source == "colorlessSources":
                if lasting and any("C" in self.expand(a, cmd) for a in entry.get("mana", [])
                                   + (["C"] if any(t.startswith(("count", "gate")) for t in entry.get("board", []))
                                      else [])):
                    lasting += 1
                if once and any("C" in self.expand(a, cmd) for a in entry.get("once", [])):
                    once += 1
            elif source == "swampsTapped":
                if record.get("kind") == "land" and self.has_type(record, "Swamp", permanents) and lasting:
                    lasting += 1
            elif source == "creatureSources" and "Creature" in type_line and entry.get("taps") and lasting:
                lasting += 1
        return lasting, once

    def oracle_outputs(self, name, cmd):
        """Colours any of a land's add abilities could make (CR 106.7, costs
        ignored), and its basic land types'."""
        colours = set()
        meta = self.meta.get(name, {})
        text = meta.get("oracle_text", "") or ""
        if "Land" not in self.type_line(name) and meta.get("back_face"):
            text = meta["back_face"].get("oracle_text", "") or ""
        for clause in re.findall(r"[Aa]dd ([^.]*)", re.sub(r"\([^)]*\)", "", text)):
            colours |= set(re.findall(r"\{([WUBRGC])\}", clause))
            if re.search(r"any (?:one )?colou?r|any combination of colors", clause):
                colours |= self.expand("cmd", cmd)
        for word, colour in self.LAND_COLOURS.items():
            if word in self.land_type_line(name):
                colours.add(colour)
        return colours

    def counted(self, parts, permanents, cmd):
        """The mana a "count" term makes on this board before its cost (Cabal
        Coffers: a Swamp each), 0 while its own condition fails."""
        if parts[1] == "type":
            if len(parts) > 5 and not self.condition(parts[5:], permanents):
                return 0
            return sum(1 for p in permanents if self.has_type(p, parts[2], permanents))
        if parts[1] == "devotion":
            return max(self.devotion(permanents, c) for c in (cmd if parts[2] == "cmd" else list(parts[2])))
        return int(parts[2])  # idleArtifacts

    def allowed_colours(self, record, permanents, cmd, depth=0):
        name = record["name"]
        if name.endswith("(earthbent land)"):
            return {"G"}
        entry = self.table.get(name, {})
        colours = set()
        # A Pathway makes the colours of the face it entered as (observed as
        # it entered: self.observed["face"]); with no face observed (its mana
        # matched neither face, or it was never seen entering) it makes no face
        # colours. Every land enters through put_land_onto_battlefield.
        faces = [face for i, face in enumerate(entry.get("faces", []))
                 if i == self.observed["face"].get(id(record))]
        for atom in entry.get("mana", []) + entry.get("once", []) + [a for face in faces for a in face]:
            colours |= self.expand(atom, cmd)
        imprint = entry.get("imprint")
        if imprint and imprint.get("atoms") == "colors":
            # One mana of the colours of the card it exiled (observed as it
            # was exiled: self.observed["imprint"]); nothing exiled, none.
            card = self.observed["imprint"].get(id(record))
            colours |= set(self.meta.get(card, {}).get("colors") or []) if card else set()
        elif imprint:
            colours |= set().union(*(self.expand(a, cmd) for a in imprint["atoms"]))
        for term in entry.get("board", []):
            parts = term.split(":")
            if parts[0] == "count":
                # Counted mana's colours only while it counts one or more
                # (Cabal Coffers with no Swamp makes no black).
                if self.counted(parts, permanents, cmd) >= 1:
                    colours |= self.expand(parts[2] if parts[1] == "devotion" else parts[3], cmd)
            elif parts[0] == "gate" and self.condition(parts[1:-1], permanents):
                # A gated ability's colours only while its condition holds on
                # the board at the payment (Spire of Industry: an artifact).
                for atom in parts[-1].split(","):
                    colours |= self.expand(atom, cmd)
            elif parts[0] in ("legendColors", "vivid"):
                colours |= set("WUBRG")
            elif parts[0] == "landColors" and depth == 0:
                for p in permanents:
                    other = self.table.get(p["name"], {})
                    if (p is not record and p.get("kind") == "land"
                            and "landColors" not in other.get("board", [])):
                        colours |= self.allowed_colours(p, permanents, cmd, 1)
                        # The text's add abilities, costs ignored, except a
                        # Pathway's other face and counted mana, read on the
                        # board above.
                        if not (other.get("faces") or any(t.startswith("count") for t in other.get("board", []))):
                            colours |= self.oracle_outputs(p["name"], cmd)
        if record.get("kind") == "land":
            for p in permanents:
                grant = self.table.get(p["name"], {}).get("landGrant")
                if grant:
                    colours |= self.expand(grant, cmd)
        if self.urza_eligible(record, permanents):
            colours.add("U")
        for _, _, colour, _ in self.extras(permanents):
            colours |= self.expand(colour, cmd)
        return colours

    def table_taps(self, atom):
        """Whether the table says spending this mana taps its source: lands
        and Urza's grant to an artifact do; a non-land by its `taps`."""
        record = atom.source
        entry = self.table.get(record["name"])
        if record["name"].endswith("(earthbent land)") or record.get("kind") == "land" or entry is None:
            return True
        if not (entry.get("mana") or entry.get("once") or entry.get("board")):
            return True  # Urza's grant
        return bool(entry.get("taps"))

    # ---- the replay
    def run_deck(self, deck_id: str, games: int | None = None, deck: dict | None = None,
                 decklist: list[str] | None = None, colours: list[str] | None = None) -> tuple:
        """(violations by rule, mana spent) over the deck's seeded games: a
        fleet deck by its id, or the ``deck``, ``decklist`` and ``colours``
        given. self.observed["urza"] counts the mana Urza's grant paid."""
        if deck is None:
            deck = json.loads((self.ROOT / "data" / "commanders" / deck_id / "deck.json").read_text())
            index = {e["id"]: e for e in json.loads((self.ROOT / "data" / "index.json").read_text())["commanders"]}
            decklist = getattr(exporter, self.DECKS[deck_id]).build_decklist(deck)
            colours = list(index[deck_id]["colors"]) or ["C"]
        context = exporter.build_goldfish_context(decklist, deck, self.meta, deck["commander"], colours, deck_id)
        cmd = [c for c in context["commanderColors"] if c in "WUBRG"]
        violations = defaultdict(list)
        st = {"spent": 0}

        def vigilant(record):
            """Vigilance as a keyword of the creature's own text, read from
            the card data (not the exporter's profile)."""
            text = re.sub(r"\([^)]*\)", "", self.meta.get(record["name"], {}).get("oracle_text", "") or "")
            keywords = {word.strip().lower() for line in text.split("\n") for word in line.split(",")}
            return "vigilance" in keywords and "Creature" in self.type_line(record["name"])

        after, add, floated = exporter.GoldfishManaPool._after, exporter.GoldfishManaPool.add, exporter.floated
        spend, combat, rearm = exporter.spend_mana, exporter.combat_phase_damage, exporter.rearm_once_sources
        metrics, put = exporter.metrics_from_board, exporter.put_land_onto_battlefield
        imprint = exporter.imprint_from_hand
        # What the game chose, read as it happens: the face each Pathway
        # entered as (the table's face whose colours its mana has; None when
        # none matches) and the card each imprint exiled (allowed_colours).
        self.observed = {"face": {}, "imprint": {}, "urza": 0}

        def recording_imprint(record, *args, **kwargs):
            card = imprint(record, *args, **kwargs)
            self.observed["imprint"][id(record)] = card
            return card

        def recording_after(pool, used, pinned):
            out = after(pool, used, pinned)
            out.used_atoms = [pool.sources[i] for i in used]
            return out

        def counting_add(pool, atoms):
            atoms = list(atoms)
            if pool.turn is not None:
                st["free_in"][pool.turn] += len(atoms)
            return add(pool, atoms)

        def counting_floated(atom):
            st["floated"] += 1
            return floated(atom)

        def recording_put(land_name, turn, tapped, permanents, *args, **kwargs):
            record = put(land_name, turn, tapped, permanents, *args, **kwargs)
            st["entered"][id(record)] = (turn, bool(tapped))
            st["alive"].append(record)
            faces = self.table.get(land_name, {}).get("faces")
            if faces:
                made = set().union(*record["manaAtoms"]) if record["manaAtoms"] else set()
                self.observed["face"][id(record)] = next(
                    (i for i, face in enumerate(faces) if set().union(*(self.expand(a, cmd) for a in face)) == made),
                    None)
            return record

        def checked_spend(pool, cost, permanents, battlefield_lands, profiles_, keep=(), strict=True,
                          taps=None, paid=None):
            turn = pool.turn
            st["free_in"][turn] += st["floated"]
            st["floated"] = 0
            tapped_before = {id(p): bool(p.get("tapped")) for p in permanents}
            used_before, board = set(pool.tapped), list(permanents)
            left = spend(pool, cost, permanents, battlefield_lands, profiles_, keep, strict, taps, paid)
            if left is None:
                return left
            used = getattr(left, "used_atoms", [])
            st["spent"] += len(used)
            # A two-colour hybrid symbol is one mana (owner decision 2026-11-30).
            if len(used) != (cost.get("generic", 0) + sum(cost.get(c, 0) for c in "WUBRGC")
                             + len(cost.get("hybrid", ()))):
                violations["G mana used differs from the cost"].append((turn, len(used), dict(cost)))
            for atom in used:
                record = atom.source
                if record is None:
                    st["free_out"][turn] += 1
                    continue
                st["alive"].append(record)  # its id stays unique for the game
                key, name = (turn, id(record)), record["name"]
                st["names"][key] = name
                here = board if any(p is record for p in board) else board + [record]
                lasting, once = self.caps(record, here, cmd)
                st["cap"][key] = (max(st["cap"].get(key, (0, 0))[0], lasting),
                                  max(st["cap"].get(key, (0, 0))[1], once))
                st["once" if atom.once else "lasting"][key] += 1
                if atom.once:
                    st["arming"][id(record)] += 1
                    if st["arming"][id(record)] > once:
                        violations["I one-shot mana over one arming"].append((turn, name, st["arming"][id(record)]))
                if not set(atom) <= self.allowed_colours(record, here, cmd):
                    violations["B a colour the card cannot make"].append((turn, name, "".join(sorted(atom))))
                if self.urza_eligible(record, here):
                    self.observed["urza"] += 1
                if atom.taps and tapped_before.get(id(record)) and id(record) not in used_before:
                    violations["C a tapped source paid with mana that taps it"].append((turn, name))
                entry = self.table.get(name, {})
                entered = st["entered"].get(id(record))
                if record.get("kind") != "land" and record.get("enteredTurn") == turn and entry.get("from") == "next":
                    violations["D paid the turn it entered (from the next turn)"].append((turn, name))
                if entered and entered[0] == turn and (entered[1] or entry.get("entry") == "tapped"):
                    violations["D a land that entered tapped paid that turn"].append((turn, name))
                if entered and entered[0] == turn and "Creature" in self.land_type_line(name):
                    violations["D a land creature paid the turn it entered"].append((turn, name))
                if name in self.table and bool(atom.taps) != self.table_taps(atom):
                    violations["K taps flag differs from the table"].append((turn, name))
                if atom.taps and id(record) in st["attacked"].get(turn, set()) and not vigilant(record):
                    violations["J attacked, then paid with its {T} mana"].append((turn, name))
                if atom.taps and id(record) in st["ability"].get(turn, set()):
                    violations["E {T} ability used, then {T} mana"].append((turn, name))
                if atom.taps:
                    st["tapped_for_mana"].setdefault(turn, set()).add(id(record))
            if taps is not None:
                st["alive"].append(taps)
                if id(taps) in st["tapped_for_mana"].get(turn, set()):
                    violations["E {T} mana spent, then {T} ability"].append((turn, taps["name"]))
                st["ability"].setdefault(turn, set()).add(id(taps))
            for kind, index_ in (("lasting", 0), ("once", 1)):
                for key, n in st[kind].items():
                    if key[0] == turn and n > st["cap"][key][index_]:
                        violations[f"A {kind} mana over the card's cap"].append(
                            (turn, st["names"][key], n, st["cap"][key][index_]))
                        st[kind][key] = -999
            if st["free_out"][turn] > st["free_in"][turn]:
                violations["F mana with no source spent beyond what was added"].append(
                    (turn, st["free_out"][turn], st["free_in"][turn]))
                st["free_out"][turn] = -999
            return left

        def checked_combat(attackers, modifiers, board, phase_index):
            turn = st["turn"]
            st["alive"].extend(attackers)
            for record in attackers:
                st["attacked"].setdefault(turn, set()).add(id(record))
                if (phase_index == 0 and not vigilant(record)
                        and id(record) in st["tapped_for_mana"].get(turn, set())):
                    violations["J paid with its {T} mana, then attacked"].append((turn, record["name"]))
            return combat(attackers, modifiers, board, phase_index)

        def counting_rearm(permanents, pool, battlefield_lands, profiles_):
            spent = {id(p) for p in permanents if p.get("onceSpent")}
            out = rearm(permanents, pool, battlefield_lands, profiles_)
            for p in permanents:
                if id(p) in spent and not p.get("onceSpent"):
                    st["arming"][id(p)] = 0  # a new arming
            return out

        def turn_end(**kwargs):
            st["turn"] = kwargs["turn"] + 1
            return metrics(**kwargs)

        random.seed(exporter.GOLDFISH_SEED)
        with patch.object(exporter.GoldfishManaPool, "_after", recording_after), \
                patch.object(exporter.GoldfishManaPool, "add", counting_add), \
                patch.multiple(exporter, floated=counting_floated, spend_mana=checked_spend,
                               combat_phase_damage=checked_combat, rearm_once_sources=counting_rearm,
                               metrics_from_board=turn_end, put_land_onto_battlefield=recording_put,
                               imprint_from_hand=recording_imprint):
            for _ in range(games or self.GAMES):
                st.update(turn=1, floated=0, free_in=Counter(), free_out=Counter(), lasting=Counter(),
                          once=Counter(), cap={}, names={}, attacked={}, tapped_for_mana={}, ability={},
                          arming=Counter(), entered={}, alive=[])
                exporter.simulate_goldfish_game(decklist, context, 6)
        return violations, st["spent"]

    def test_no_seeded_game_spends_mana_the_table_does_not_give(self):
        for deck_id in self.DECKS:
            with self.subTest(deck=deck_id):
                violations, spent = self.run_deck(deck_id)
                self.assertGreater(spent, 200)
                self.assertEqual({kind: found[:3] for kind, found in violations.items()}, {})

    def test_a_pinned_urza_deck_spends_only_the_mana_the_table_gives(self):
        # URZA_DECK over 100 seeded games, the games review round 5 gave
        # armory-protocol: the same checks as a fleet deck, and Urza's grant
        # pays some of the mana (an artifact the checker reads as eligible).
        deck = {"commander": "Urza, Lord High Artificer",
                "decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(self.URZA_DECK)
                             if name != "Island"] + [{"name": "Island"}]}
        with patch.dict(self.table, self.URZA_TABLE):
            violations, spent = self.run_deck("synthetic-urza", games=100, deck=deck,
                                              decklist=list(self.URZA_DECK), colours=["U"])
        self.assertGreater(spent, 200)
        self.assertGreater(self.observed["urza"], 0)
        self.assertEqual({kind: found[:3] for kind, found in violations.items()}, {})

    def test_reflecting_pool_reads_counted_mana_on_the_payment_board(self):
        # The seeded games never reach this board (hoard-and-bleed: 0 of
        # 1,000 games with the break), so the check is read on it directly.
        # Cabal Coffers makes black only with a Swamp out: Reflecting Pool
        # beside Coffers and a Mountain cannot make black; beside Coffers and
        # a Swamp it can.
        self.observed = {"face": {}, "imprint": {}}
        pool, coffers = {"name": "Reflecting Pool", "kind": "land"}, {"name": "Cabal Coffers", "kind": "land"}
        made = {other: self.allowed_colours(pool, [pool, coffers, {"name": other, "kind": "land"}], ["B", "R"])
                for other in ("Mountain", "Swamp")}
        self.assertEqual(made, {"Mountain": {"R"}, "Swamp": {"B"}})


class ManaOnOfferInvariantTests(unittest.TestCase):
    """I1 (review round 3): the mana on offer always equals what the board
    gives. Seeded games of six fleet decks (data/commanders, the exporter's
    own seed) and of ManaLegalityReplayTests.URZA_DECK; after every resolution (a cast or a put, an imprint, a
    cascade, a land search) and before every read of the pool (each payment
    and payment search, the combo and assembly gates, the end of the turn's
    untaps and land fetches) its unspent mana must be the mana already
    floating (no source, or a source this turn has used) plus board_mana for
    the battlefield as it stands."""

    DECKS = {"titan-convergence": "sim_titan", "the-white-forge": "sim_mono_white",
             "verdant-tide": "sim_mono_green",
             # Chrome Mox; the hatch engine with High Market.
             "gathering-shadow": "sim_grixis", "broodfire-hatchery": "sim_broodfire_hatchery",
             # In place of slivers (removed 2026-11-27): Reflecting Pool, the
             # one board term (landColors) slivers gave that the five above
             # lack. armory-protocol's (Urza's idleArtifacts count) is
             # URZA_DECK's: no fleet deck plays Urza now.
             "hidden-legion": "sim_hidden_legion"}
    GAMES = 12

    @staticmethod
    def canon(atoms) -> Counter:
        return Counter((frozenset(a), exporter.atom_source_id(a), a.once, a.group is not None, a.order,
                        a.reserve, a.taps) for a in atoms)

    def run_deck(self, deck_id: str, deck: dict | None = None, decklist: list[str] | None = None,
                 colours: list[str] | None = None) -> int:
        """The checks run over a fleet deck's seeded games, or over those of
        the ``deck``, ``decklist`` and ``colours`` given."""
        root = Path(__file__).resolve().parent.parent
        metadata = json.loads((root / "data" / "card-metadata.json").read_text())
        if deck is None:
            deck = json.loads((root / "data" / "commanders" / deck_id / "deck.json").read_text())
            index = {e["id"]: e for e in json.loads((root / "data" / "index.json").read_text())["commanders"]}
            decklist = getattr(exporter, self.DECKS[deck_id]).build_decklist(deck)
            colours = list(index[deck_id]["colors"]) or ["C"]
        context = exporter.build_goldfish_context(decklist, deck, metadata, deck["commander"], colours, deck_id)
        profiles = context["profiles"]
        board = {"permanents": None}
        checks = []
        put_land = exporter.put_land_onto_battlefield

        def record_board(land_name, turn, tapped, permanents, *args, **kwargs):
            board["permanents"] = permanents
            return put_land(land_name, turn, tapped, permanents, *args, **kwargs)

        def check(pool, where):
            permanents = board["permanents"]
            if permanents is None or pool.turn is None:
                return
            unspent = [a for a in pool.sources
                       if exporter.atom_source_id(a) is not None and exporter.atom_source_id(a) not in pool.tapped]
            fresh = [a for a in exporter.board_mana(permanents, pool.turn, profiles, pool.tapped)
                     if not (pool.lasting_only and a.once)]
            checks.append(where)
            self.assertEqual(self.canon(unspent), self.canon(fresh), f"{deck_id} T{pool.turn} {where}")

        def checked(name, pool_at, after):
            """Call-through: the pool (argument ``pool_at``: a position, or
            the keyword "pool") checked before the call or after it."""
            original = getattr(exporter, name)

            def call(*args, **kwargs):
                pool = kwargs["pool"] if pool_at == "pool" else args[pool_at]
                if not after:
                    check(pool, name)
                result = original(*args, **kwargs)
                if after:
                    check(pool, name)
                return result
            return name, call

        refresh = exporter.refresh_pool

        def floating_kept(pool, permanents, profiles_, turn):
            """refresh_pool keeps every mana already floating (no source, or a
            source this turn has used)."""
            def floating(p):
                return Counter((frozenset(a), exporter.atom_source_id(a)) for a in p.sources
                               if exporter.atom_source_id(a) is None or exporter.atom_source_id(a) in p.tapped)
            before = floating(pool)
            out = refresh(pool, permanents, profiles_, turn)
            self.assertEqual(floating(out), before, f"{deck_id} T{turn} refresh_pool")
            checks.append("refresh_pool")
            return out

        hooks = [checked("find_payment", 0, False), checked("spend_mana", 0, False),
                 checked("combo_ready_this_turn", "pool", False),
                 checked("combo_assembled_this_turn", "pool", False),
                 checked("rearm_once_sources", 1, False), checked("activate_land_fetches", 1, False),
                 checked("resolve_cast_effects", 3, True), checked("imprint_on_entry", 3, True),
                 checked("resolve_cascade_triggers", 3, True), checked("fetch_lands", 3, True),
                 ("refresh_pool", floating_kept)]
        random.seed(exporter.GOLDFISH_SEED)
        with patch.object(exporter, "put_land_onto_battlefield", record_board), \
                patch.multiple(exporter, **dict(hooks)):
            for _ in range(self.GAMES):
                board["permanents"] = None
                exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertLessEqual({"find_payment", "spend_mana", "resolve_cast_effects", "rearm_once_sources",
                              "activate_land_fetches", "refresh_pool"}, set(checks), deck_id)
        return len(checks)

    def test_the_pool_is_what_the_board_gives_at_every_payment(self):
        for deck_id in self.DECKS:
            with self.subTest(deck=deck_id):
                self.assertGreater(self.run_deck(deck_id), 100)
        urza = ManaLegalityReplayTests
        with self.subTest(deck="synthetic-urza"):
            deck = {"commander": "Urza, Lord High Artificer",
                    "decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(urza.URZA_DECK)
                                 if name != "Island"] + [{"name": "Island"}]}
            self.assertGreater(self.run_deck("synthetic-urza", deck, list(urza.URZA_DECK), ["U"]), 100)


PAY_ONE = {"W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0, "generic": 1, "X": 0, "total": 1}


class PayTruth:
    """A brute force over every legal payment, independent of the exporter's
    allocator (I2). A plain mana makes one of its colours; a one-colour
    activation (``group``) that pays is made as one colour c: it makes as
    many mana as its atoms that contain c, all c, and its unspent mana stays
    that colour; an activation left unused keeps its atoms. A requirement (a
    list of costs) is kept when the pool left pays any one of them."""

    COLOURS = "WUBRGC"

    @classmethod
    def cost(cls, **pips) -> dict:
        out = {c: 0 for c in cls.COLOURS}
        out.update(generic=0, X=0)
        out.update(pips)
        out["total"] = sum(out[c] for c in cls.COLOURS) + out["generic"]
        return out

    @classmethod
    def payable_plain(cls, mana: list, cost: dict) -> bool:
        pips = [c for c in cls.COLOURS for _ in range(cost[c])]
        if len(mana) < len(pips) + cost["generic"]:
            return False
        match: dict = {}

        def augment(p, seen):
            for j, colours in enumerate(mana):
                if pips[p] in colours and j not in seen:
                    seen.add(j)
                    if j not in match or augment(match[j], seen):
                        match[j] = p
                        return True
            return False

        return all(augment(p, set()) for p in range(len(pips)))

    @classmethod
    def pays(cls, left: list, cost: dict) -> bool:
        """``left``: (colours, group or None) pairs."""
        plain = [colours for colours, group in left if group is None]
        groups: dict = {}
        for colours, group in left:
            if group is not None:
                groups.setdefault(group, []).append(colours)
        ids = list(groups)
        for choice in itertools.product(*[[None] + sorted(set().union(*groups[g])) for g in ids]):
            mana = list(plain)
            for group, colour in zip(ids, choice):
                if colour is not None:
                    mana += [frozenset({colour})] * sum(1 for s in groups[group] if colour in s)
            if cls.payable_plain(mana, cost):
                return True
        return False

    @classmethod
    def lefts(cls, atoms: list, cost: dict):
        """Every pool a payment of ``cost`` leaves, as sorted keys of
        (colours, unused one-colour activation) and as (colours, group)
        lists."""
        need = sum(cost[c] for c in cls.COLOURS) + cost["generic"]
        groups: dict = {}
        for i, atom in enumerate(atoms):
            if getattr(atom, "group", None) is not None:
                groups.setdefault(atom.group, []).append(i)
        plain = [i for i, atom in enumerate(atoms) if getattr(atom, "group", None) is None]
        ids = list(groups)
        seen = {}
        for choice in itertools.product(*[[None] + sorted(set().union(*(atoms[i] for i in groups[g])))
                                          for g in ids]):
            mana = [(frozenset(atoms[i]), None) for i in plain]
            open_atoms = []
            for group, colour in zip(ids, choice):
                if colour is None:
                    open_atoms += [(frozenset(atoms[i]), group) for i in groups[group]]
                else:
                    mana += [(frozenset({colour}), None)] * sum(1 for i in groups[group] if colour in atoms[i])
            for used in itertools.combinations(range(len(mana)), need):
                if not cls.payable_plain([mana[j][0] for j in used], cost):
                    continue
                left = [mana[j] for j in range(len(mana)) if j not in used] + open_atoms
                seen.setdefault(cls.key(left), left)
        return seen

    @staticmethod
    def key(left: list) -> tuple:
        return tuple(sorted((tuple(sorted(colours)), group is not None and len(colours) > 1)
                            for colours, group in left))

    @classmethod
    def pool_left(cls, pool) -> list:
        return [(frozenset(atom), getattr(atom, "group", None)) for atom in pool.sources]

    SETS = ["W", "U", "B", "R", "G", "C", "WU", "UB", "BG", "GW", "RG", "WUBRG", "BGR", "CRG", "CW"]

    @classmethod
    def pool(cls, rng) -> list:
        atoms = []
        tapped = set()
        for s in range(rng.randint(1, 5)):
            record = {"name": f"S{s}"}
            kind = rng.choice(["land", "land", "land", "rock", "once", "creature", "creature", "group",
                               "devotion", "reserve"])
            colours = frozenset(rng.choice(cls.SETS))
            if kind == "devotion":
                devotion = {c: rng.randint(0, 3) for c in rng.sample("WUBRG", 2)}
                sets = [frozenset(c for c, n in devotion.items() if n >= k)
                        for k in range(1, max(devotion.values()) + 1)]
                atoms += exporter.tag_atoms(sets, record, 0, group=id(record), taps=True)
            elif kind == "group":
                colours = frozenset(rng.choice(["WU", "WUBRG", "BG"]))
                atoms += exporter.tag_atoms([colours] * rng.randint(2, 3), record, 0, group=id(record),
                                            taps=True)
            elif kind == "once":
                atoms += exporter.tag_atoms([colours] * rng.randint(1, 3), record, 1, once=True, taps=True)
            elif kind == "creature":
                atoms += exporter.tag_atoms([colours] * rng.randint(1, 2), record, rng.randint(2, 6),
                                            taps=True)
            else:
                atoms += exporter.tag_atoms([colours] * (rng.randint(1, 2) if kind == "rock" else 1), record,
                                            0, reserve=kind == "reserve", taps=True)
            if rng.random() < 0.1:
                tapped.add(id(record))
        rng.shuffle(atoms)
        return atoms, tapped

    @classmethod
    def random_cost(cls, rng, most: int, least: int = 0) -> dict:
        pips = {}
        for _ in range(rng.randint(least, max(least, min(most, 5)))):
            colour = "generic" if rng.random() < 0.4 else rng.choice(cls.COLOURS)
            pips[colour] = pips.get(colour, 0) + 1
        return cls.cost(**pips)


def check_pay(exporter_module, seed: int, trials: int, verbose: bool = False) -> list:
    """Run ``trials`` random pools; return the cases where pay() disagrees with
    the brute force (I2): it refuses a payable case, accepts an unpayable one,
    or returns a pool no real payment leaves or that does not keep the
    requirements."""
    rng = random.Random(seed)
    bad = []
    for _ in range(trials):
        atoms, tapped = PayTruth.pool(rng)
        if len(atoms) > 8:
            continue
        cost = PayTruth.random_cost(rng, len(atoms))
        keep = [[PayTruth.random_cost(rng, len(atoms), 1) for _ in range(rng.choice([1, 1, 2]))]
                for _ in range(rng.choice([0, 1, 1, 2]))]
        lefts = PayTruth.lefts(atoms, cost)
        keeping = {key: left for key, left in lefts.items()
                   if all(any(PayTruth.pays(left, c) for c in costs) for costs in keep)}
        got = exporter_module.GoldfishManaPool(atoms, tapped).pay(cost, keep)
        if (got is None) != (not keeping):
            bad.append(("refused" if keeping else "accepted", atoms, cost, keep))
        elif got is not None and PayTruth.key(PayTruth.pool_left(got)) not in keeping:
            bad.append(("not a keeping payment", atoms, cost, keep))
        if verbose and bad and len(bad) <= 5 and bad[-1][1] is atoms:
            print(bad[-1][0], [("".join(sorted(a)), a.source["name"], a.order, a.group is not None)
                               for a in atoms], cost, keep)
    return bad


class ManaPaymentPropertyTests(unittest.TestCase):
    """I2 (review round 3): GoldfishManaPool.pay is exact, holds included,
    against PayTruth's brute force over random pools (lands, rocks, one-shot
    mana, creatures, mana of sources already used, one-colour activations
    uniform and Nykthos-shaped) with costs of pips and generic and zero to
    two requirements: a payment whenever the cost and the requirements can
    be paid together, never otherwise, and the pool returned is one a real
    payment leaves that keeps them."""

    def test_pay_agrees_with_the_brute_force(self):
        # 10,000 random pools (25 seeds of 400): about a second.
        bad = [case for seed in range(20261120, 20261145) for case in check_pay(exporter, seed, 400)]
        self.assertEqual([(kind, cost, keep) for kind, _atoms, cost, keep in bad], [])

    def test_the_cases_review_round_3_found(self):
        pay = PayTruth.cost
        # (a) Lotus Field ({W} or {U}, three of one colour) and a Bird (any
        # colour, could attack): {W}{U}{1} keeping {W} is paid with the Field
        # made white ({W}, {1}, one {W} left) and the Bird's {U}.
        field, bird = {"name": "Lotus Field"}, {"name": "Bird"}
        atoms = (exporter.tag_atoms([frozenset("WU")] * 3, field, 0, group=id(field), taps=True)
                 + exporter.tag_atoms([frozenset("WUBRG")], bird, 3, taps=True))
        got = exporter.GoldfishManaPool(atoms).pay(pay(W=1, U=1, generic=1), [[pay(W=1)]])
        self.assertEqual(sorted(mana_letters(got.sources)), ["W"])
        # (b) Lotus Field (any colour) and a Mountain: {1} cannot keep both
        # {G} and {B}{R} (the Field makes one colour).
        field, mountain = {"name": "Lotus Field"}, {"name": "Mountain"}
        atoms = (exporter.tag_atoms([frozenset("WUBRG")] * 3, field, 0, group=id(field), taps=True)
                 + exporter.tag_atoms([frozenset("R")], mountain, 0, taps=True))
        self.assertIsNone(exporter.GoldfishManaPool(atoms).pay(pay(generic=1), [[pay(G=1)], [pay(B=1, R=1)]]))
        # (c) Nykthos with devotion green 3, white 1 ({W/G}, {G}, {G}) and a
        # Forest: paying {1}{G} leaves no mana of a colour Nykthos did not make.
        nykthos, forest = {"name": "Nykthos"}, {"name": "Forest"}
        atoms = (exporter.tag_atoms([frozenset("WG"), frozenset("G"), frozenset("G")], nykthos, 0,
                                    group=id(nykthos), taps=True)
                 + exporter.tag_atoms([frozenset("G")], forest, 0, taps=True))
        got = exporter.GoldfishManaPool(atoms).pay(pay(G=1, generic=1), [[pay(G=2)]])
        self.assertFalse(got.can_cast(pay(W=1, G=1)))
        # The same Nykthos alone pays {W} made white: its green mana is not
        # made (nothing left).
        got = exporter.GoldfishManaPool(atoms[:3]).pay(pay(W=1))
        self.assertEqual(got.total, 0)
        # Thirteen single-mana sources, {6} keeping {B} (no cap on the search).
        sets = ["B", "G", "U", "R", "W", "C", "GU", "GR", "GW", "RU", "UW", "RW", "CG"]
        atoms = [exporter.tag_atoms([frozenset(s)], {"name": f"L{i}"}, 0, taps=True)[0]
                 for i, s in enumerate(sets)]
        got = exporter.GoldfishManaPool(atoms).pay(pay(generic=6), [[pay(B=1)]])
        self.assertTrue(got is not None and got.can_cast(pay(B=1)))
        # Leaf Gilder ({G}, combat 2) listed first, Priest of Titania ({G}{G},
        # combat 2) and Lotus Petal: {G}{G} takes the Priest alone, not the
        # Gilder and the Petal (equal combat: the fewest one-shot sources).
        gilder, priest, petal = {"name": "Leaf Gilder"}, {"name": "Priest"}, {"name": "Lotus Petal"}
        atoms = (exporter.tag_atoms([frozenset("G")], gilder, 4, taps=True)
                 + exporter.tag_atoms([frozenset("G")] * 2, priest, 4, taps=True)
                 + exporter.tag_atoms([frozenset("WUBRG")], petal, 1, once=True, taps=True))
        got = exporter.GoldfishManaPool(atoms).pay(pay(G=2))
        self.assertEqual(sorted(a.source["name"] for a in got.sources), ["Leaf Gilder", "Lotus Petal"])

    def test_a_keeping_payment_is_the_most_preferred_keeper(self):
        pay = PayTruth.cost
        # {2} keeping {G}: the preferred payment (the Forest and Swamp A, the
        # first of the lands) breaks the hold; of the payments that keep it,
        # two lands come before a land and the one-shot Petal ({W}).
        forest, swamp_a, swamp_b = {"name": "Forest"}, {"name": "Swamp A"}, {"name": "Swamp B"}
        plains, petal = {"name": "Plains"}, {"name": "Lotus Petal"}
        atoms = (exporter.tag_atoms([frozenset("G")], forest, 0, taps=True)
                 + exporter.tag_atoms([frozenset("B")], swamp_a, 0, taps=True)
                 + exporter.tag_atoms([frozenset("W")], petal, 1, once=True, taps=True)
                 + exporter.tag_atoms([frozenset("W")], plains, 0, taps=True)
                 + exporter.tag_atoms([frozenset("B")], swamp_b, 0, taps=True))
        pool = exporter.GoldfishManaPool(atoms)
        self.assertEqual(sorted(a.source["name"] for a in pool.pay(pay(generic=2)).sources),
                         ["Lotus Petal", "Plains", "Swamp B"])
        got = pool.pay(pay(generic=2), [[pay(G=1)]])
        self.assertEqual(sorted(a.source["name"] for a in got.sources), ["Forest", "Lotus Petal", "Plains"])
        # Every requirement is kept, not only the first: keeping {G} and {B},
        # the Forest and a Swamp stay.
        got = pool.pay(pay(generic=2), [[pay(G=1)], [pay(B=1)]])
        self.assertTrue(got.can_cast(pay(G=1)) and got.can_cast(pay(B=1)))
        self.assertEqual(sorted(a.source["name"] for a in got.sources), ["Forest", "Lotus Petal", "Swamp B"])
        # {2} keeping {W}: the preferred payment (Savannah and Elf Y) breaks
        # it. Of the keepers the fewest creatures that could attack come
        # first: Big Elf's {G}{G} (combat 5), not Elves Y and Z (combat 1
        # each), although those come first in the search.
        savannah, big, elf_y, elf_z = ({"name": n} for n in ("Savannah", "Big Elf", "Elf Y", "Elf Z"))
        atoms = (exporter.tag_atoms([frozenset("GW")], savannah, 0, taps=True)
                 + exporter.tag_atoms([frozenset("G")], elf_y, 3, taps=True)
                 + exporter.tag_atoms([frozenset("G")], elf_z, 3, taps=True)
                 + exporter.tag_atoms([frozenset("G")] * 2, big, 7, taps=True))
        pool = exporter.GoldfishManaPool(atoms)
        self.assertEqual(sorted(a.source["name"] for a in pool.pay(pay(generic=2)).sources),
                         ["Big Elf", "Big Elf", "Elf Z"])
        got = pool.pay(pay(generic=2), [[pay(W=1)]])
        self.assertEqual(sorted(a.source["name"] for a in got.sources), ["Elf Y", "Elf Z", "Savannah"])


class ManaRoundTwoPaymentTests(unittest.TestCase):
    """Review round 2 (2026-11-20): one payment path. The spend preference
    (GoldfishManaPool's docstring), payments checked jointly with what the
    turn holds, and each payment settled before the next."""

    ONE = {"W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0, "generic": 1, "X": 0, "total": 1}

    @staticmethod
    def mana(colours, record, order=0, **kwargs):
        return exporter.tag_atoms([frozenset(colours)], record, order, **kwargs)[0]

    def test_floating_mana_pays_before_a_fresh_land(self):
        # Sol Ring was used for one {C}: its other {C} is floating and pays
        # {1} before Castle Ardenvale's {W} (listed first).
        sol, castle = {"name": "Sol Ring"}, {"name": "Castle Ardenvale"}
        pool = exporter.GoldfishManaPool([self.mana("W", castle), self.mana("C", sol)], tapped={id(sol)})
        self.assertEqual([a.source["name"] for a in pool.pay(self.ONE).sources], ["Castle Ardenvale"])

    def test_a_land_whose_tap_ability_the_turn_uses_pays_last_among_lands(self):
        # Castle Ardenvale (listed first) and a Plains: {1} takes the Plains.
        castle, plains = {"name": "Castle Ardenvale"}, {"name": "Plains"}
        pool = exporter.GoldfishManaPool([self.mana("W", castle, reserve=True), self.mana("W", plains)])
        self.assertEqual([a.source["name"] for a in pool.pay(self.ONE).sources], ["Castle Ardenvale"])
        # It still pays before one-shot mana and creatures that could attack.
        petal, elf = {"name": "Lotus Petal"}, {"name": "Elf"}
        pool = exporter.GoldfishManaPool([self.mana("W", petal, 1, once=True), self.mana("W", elf, 3),
                                          self.mana("W", castle, reserve=True)])
        self.assertEqual(sorted(a.source["name"] for a in pool.pay(self.ONE).sources), ["Elf", "Lotus Petal"])

    def test_a_creature_that_could_attack_costs_its_attack_until_combat_is_over(self):
        # {G} from a G/W land or a vigilant Elf ({G}, could attack): before
        # combat the land pays; after combat the Elf, the narrower mana.
        elf, dual = {"name": "Vigilant Elf"}, {"name": "Dual"}
        atoms = [self.mana("GW", dual), self.mana("G", elf, 3)]
        g = dict(self.ONE, generic=0, G=1)
        self.assertEqual([a.source["name"] for a in exporter.GoldfishManaPool(atoms).pay(g).sources],
                         ["Vigilant Elf"])
        after = exporter.GoldfishManaPool(atoms).after_combat()
        self.assertEqual([a.source["name"] for a in after.pay(g).sources], ["Dual"])

    def test_a_payment_that_keeps_the_hold_is_taken_when_the_preferred_one_breaks_it(self):
        # {W}{2} with {G} held (Worldly Tutor): Command Tower pays the {W};
        # the preferred generic (Forest, then a Mountain, the narrowest, listed
        # first) leaves only a Mountain. The two Mountains keep the Forest's
        # {G}: that payment is taken. With nothing held the preferred one is.
        tower, forest = {"name": "Command Tower"}, {"name": "Forest"}
        mountains = [{"name": "Mountain A"}, {"name": "Mountain B"}]
        atoms = ([self.mana("RGW", tower), self.mana("G", forest)]
                 + [self.mana("R", m) for m in mountains])
        cost = dict(self.ONE, generic=2, W=1, total=3)
        held = dict(self.ONE, generic=0, G=1)
        pool = exporter.GoldfishManaPool(atoms)
        self.assertEqual([a.source["name"] for a in pool.pay(cost).sources], ["Mountain B"])
        kept = pool.pay(cost, keep=[[held]])
        self.assertEqual([a.source["name"] for a in kept.sources], ["Forest"])
        # A requirement no payment keeps refuses the spend; a cast that is
        # never held back (strict False) then takes the preferred payment.
        both = dict(self.ONE, generic=0, G=2)
        self.assertIsNone(pool.pay(cost, keep=[[both]]))
        self.assertIsNone(exporter.find_payment(pool, cost, [[both]]))
        self.assertEqual([a.source["name"] for a in
                          exporter.find_payment(pool, cost, [[both]], strict=False).sources], ["Mountain B"])
        # A gate kept by any one of its lines: {G} or {B}.
        self.assertEqual([a.source["name"] for a in
                          pool.pay(cost, keep=[[dict(self.ONE, generic=0, B=1), held]]).sources], ["Forest"])

    def test_each_payment_taps_only_the_permanents_whose_own_tap_paid(self):
        context = exporter.build_goldfish_context(
            ["Urza, Lord High Artificer", "Llanowar Elves", "Wastes"], {"decklist": []}, CARDS,
            "Probe Commander", ["U", "G"], "synthetic-pay")
        profiles = context["profiles"]
        urza = {"name": "Urza, Lord High Artificer", "manaAtoms": [], "kind": "ramp"}
        elves = {"name": "Llanowar Elves", "manaAtoms": [frozenset("G")], "kind": "ramp"}
        wastes = {"name": "Wastes", "manaAtoms": [frozenset("C")], "kind": "land"}
        permanents = [urza, elves, wastes]
        # Urza's {U} (his Construct's) does not tap him; the Elves' and the
        # Wastes' {T} abilities tap them.
        pool = exporter.GoldfishManaPool([self.mana("U", urza), self.mana("G", elves, taps=True),
                                          self.mana("C", wastes, taps=True)])
        three = dict(self.ONE, generic=3, total=3)
        left = exporter.spend_mana(pool, three, permanents, [], profiles)
        self.assertEqual(left.total, 0)
        self.assertEqual([p.get("tapped", False) for p in permanents], [False, True, True])
        # A permanent tapped for its own ability: it must be untapped, its
        # own mana cannot pay, and it is tapped for it.
        castle = {"name": "Wastes", "manaAtoms": [frozenset("C")], "kind": "land"}
        pool = exporter.GoldfishManaPool([self.mana("C", castle, taps=True), self.mana("U", urza)])
        self.assertIsNone(exporter.spend_mana(pool, dict(self.ONE, generic=2, total=2), [castle, urza],
                                              [], profiles, taps=castle))
        left = exporter.spend_mana(pool, self.ONE, [castle, urza], [], profiles, taps=castle)
        self.assertEqual((left.total, castle["tapped"]), (0, True))
        self.assertIsNone(exporter.spend_mana(exporter.GoldfishManaPool([self.mana("U", urza)]), self.ONE,
                                              [castle, urza], [], profiles, taps=castle))

    def test_end_of_turn_payments_are_settled_one_by_one(self):
        # Wayfarer's Bauble ({2}, {T}, sacrifice) comes first and its {2} is
        # paid with Myriad Landscape's {C} (listed first, not reserved here)
        # and a Forest: the Landscape is tapped and cannot pay its own {T}.
        context = exporter.build_goldfish_context(
            ["Wayfarer's Bauble", "Myriad Landscape", "Forest"], {"decklist": []}, CARDS,
            "Probe Commander", ["G"], "synthetic-fetch")
        profiles = dict(context["profiles"])
        profiles["Myriad Landscape"] = dict(profiles["Myriad Landscape"], manaReserve=False)
        permanents, lands = [], []
        bauble = {"name": "Wayfarer's Bauble", "kind": "ramp", "manaAtoms": [], "manaActiveTurn": 1,
                  "combat": 0, "combatReadyTurn": 99}
        permanents.append(bauble)
        myriad = exporter.put_land_onto_battlefield("Myriad Landscape", 1, False, permanents, lands, profiles,
                                                    ["G"])
        forests = [exporter.put_land_onto_battlefield("Forest", 1, False, permanents, lands, profiles, ["G"])
                   for _ in range(3)]
        pool = exporter.GoldfishManaPool(turn=2)
        library = ["Forest"] * 4
        exporter.activate_land_fetches(2, pool, library, [], permanents, lands, profiles, ["G"])
        names = sorted(p["name"] for p in permanents)
        self.assertEqual(names, ["Forest"] * 4 + ["Myriad Landscape"])
        self.assertTrue(myriad["tapped"])

    def test_nykthos_makes_each_colour_its_own_devotion(self):
        # Devotion: green 6 (three {G}{G} permanents), white 0. Nykthos
        # ({2}, {T}) makes four green, never white. A profile's
        # devotionSymbols are its cost's coloured symbols (devotion_symbols).
        profiles = {"Probe GG": {"devotionSymbols": (frozenset("G"), frozenset("G"))},
                    "Nykthos": {"devotionSymbols": ()}}
        permanents = [{"name": "Probe GG", "kind": "spell"}] * 3
        term = ("count", ("devotion",), frozenset("GW"), 2, None)
        atoms = exporter.board_term_atoms(term, [frozenset("C")], permanents, profiles, 3)
        self.assertEqual(mana_letters(atoms), ["G"] * 4)
        # Four green and two white: the activation is one colour.
        profiles["Probe WW"] = {"devotionSymbols": (frozenset("W"), frozenset("W"))}
        permanents = permanents + [{"name": "Probe WW", "kind": "spell"}] * 2
        nykthos = {"name": "Nykthos"}
        atoms = exporter.tag_atoms(exporter.board_term_atoms(term, [frozenset("C")], permanents, profiles, 3),
                                   nykthos, 0, group=id(nykthos))
        pool = exporter.GoldfishManaPool(atoms)
        self.assertEqual(pool.total, 4)
        self.assertTrue(pool.can_cast(dict(self.ONE, generic=0, G=4, total=4)))
        self.assertTrue(pool.can_cast(dict(self.ONE, generic=0, W=2, total=2)))
        self.assertFalse(pool.can_cast(dict(self.ONE, generic=1, W=2, total=3)))
        self.assertEqual(mana_letters(pool.pay(dict(self.ONE, generic=0, W=1, total=1)).sources), ["W"])


class ManaRoundTwoBoardTests(unittest.TestCase):
    """Review round 2 (2026-11-20): board readings, CARDS texts."""

    def test_reflecting_pool_reads_the_face_a_pathway_was_played_as(self):
        # Brightclimb Pathway played as its black face beside an Island:
        # Reflecting Pool makes {U} or {B}, not the Pathway's other face's {W}.
        context = exporter.build_goldfish_context(
            ["Reflecting Pool", "Brightclimb Pathway", "Island"], {"decklist": []}, CARDS,
            "Probe Commander", ["W", "U", "B"], "synthetic-pool")
        profiles = context["profiles"]
        permanents, lands = [], []
        exporter.put_land_onto_battlefield("Island", 1, False, permanents, lands, profiles, ["U", "B"])
        exporter.put_land_onto_battlefield("Brightclimb Pathway", 1, False, permanents, lands, profiles,
                                           ["U", "B"])
        pool_land = exporter.put_land_onto_battlefield("Reflecting Pool", 1, False, permanents, lands,
                                                       profiles, ["U", "B"])
        self.assertEqual(mana_letters(permanents[1]["manaAtoms"]), ["B"])
        self.assertEqual(mana_letters(exporter.record_atoms(pool_land, permanents, profiles, 2)), ["UB"])

    def test_urborg_fetched_during_the_turn_widens_the_lands_not_yet_tapped(self):
        # A Forest's {G} is in the pool; a search puts Urborg onto the
        # battlefield untapped: the Forest (untapped) now makes {B} too, and
        # Urborg's own mana joins with its {B}. A Forest already tapped stays.
        urborg = {"type_line": "Legendary Land", "mana_cost": "", "cmc": 0, "colors": [],
                  "oracle_text": "Each land is a Swamp in addition to its other land types."}
        metadata = {"Urborg, Tomb of Yawgmoth": urborg, "Forest": CARDS["Forest"]}
        context = exporter.build_goldfish_context(["Urborg, Tomb of Yawgmoth", "Forest"], {"decklist": []},
                                                  metadata, "Forest", ["B", "G"], "synthetic-urborg")
        profiles = context["profiles"]
        permanents, lands = [], []
        forests = [exporter.put_land_onto_battlefield("Forest", 1, False, permanents, lands, profiles,
                                                      ["B", "G"]) for _ in range(2)]
        pool = exporter.GoldfishManaPool(exporter.board_mana(permanents, 2, profiles))
        pool = exporter.spend_mana(pool, {"G": 1, "W": 0, "U": 0, "B": 0, "R": 0, "C": 0, "generic": 0,
                                          "X": 0, "total": 1}, permanents, lands, profiles)
        search = {"count": 1, "toHand": 0, "basicOnly": False, "allowedSubtypes": set(), "perType": [],
                  "sharedType": False, "entersTapped": False}
        exporter.fetch_lands(search, 1, 2, pool, ["Urborg, Tomb of Yawgmoth"], [], permanents, lands, profiles,
                             ["B", "G"])
        self.assertEqual(sorted(mana_letters(pool.sources)), ["B", "BG"])
        self.assertEqual(sum(1 for f in forests if f.get("tapped")), 1)

    def test_forsaken_monument_fires_only_for_a_colourless_activation(self):
        # Beside Forsaken Monument, Sol Ring always makes {C}{C} and the extra
        # {C}. Nykthos: with no devotion it taps for {C} (and the extra);
        # with devotion to white 4 for {W}{W} (no extra); with devotion 3 it
        # makes {C} or {W}: one activation, whose extra {C} comes only with
        # the {C} ({C}{C} or {W}, never {W}{C}).
        context = exporter.build_goldfish_context(
            ["Nykthos, Shrine to Nyx", "Forsaken Monument", "Probe WW", "Probe WWW", "Sol Ring"],
            {"decklist": []}, CARDS, "Probe Commander", ["W"], "synthetic-monument")
        profiles = context["profiles"]
        cases = [((), ["C", "C"]), (("Probe WW", "Probe WW"), ["W", "W"]), (("Probe WWW",), ["C", "WC"])]
        for devotion, nykthos in cases:
            with self.subTest(devotion=devotion):
                permanents, lands = [], []
                exporter.put_land_onto_battlefield("Nykthos, Shrine to Nyx", 1, False, permanents, lands,
                                                   profiles, ["W"])
                for name in ("Forsaken Monument", "Sol Ring") + devotion:
                    exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]),
                                                  [], [], permanents, lands, profiles, ["W"])
                got = exporter.board_mana(permanents, 2, profiles)
                by = {name: sorted(mana_letters(a for a in got if a.source["name"] == name))
                      for name in ("Sol Ring", "Nykthos, Shrine to Nyx")}
                self.assertEqual(by, {"Sol Ring": ["C", "C", "C"], "Nykthos, Shrine to Nyx": nykthos})
                if devotion == ("Probe WWW",):
                    only = exporter.GoldfishManaPool([a for a in got if a.source["name"] != "Sol Ring"])
                    pips = dict(PAY_ONE, generic=0)
                    self.assertEqual([only.can_cast(dict(pips, C=2, total=2)), only.can_cast(dict(pips, W=1, total=1)),
                                      only.can_cast(dict(pips, W=1, C=1, total=2))], [True, True, False])

    def test_a_cascaded_chrome_mox_needs_a_card_to_imprint(self):
        # Cascade off a {4} spell finds Chrome Mox. With an empty hand it is
        # declined and bottomed (no ramp); with Probe Kill in hand it is cast,
        # exiles it, and its {B} joins the turn's pool.
        context = exporter.build_goldfish_context(
            ["Chrome Mox", "Probe Kill", "Swamp"], {"decklist": []}, CARDS, "Probe Commander", ["B"],
            "synthetic-cascade")
        profiles = context["profiles"]
        cascade = {"triggers": 1, "minValue": 0, "fromHandOnly": True}
        spell = dict(profiles["Probe Kill"], cmc=4)
        for hand, cast in (([], False), (["Probe Kill"], True)):
            with self.subTest(hand=hand):
                library, permanents, pool = ["Swamp", "Chrome Mox"], [], exporter.GoldfishManaPool([])
                hand = list(hand)
                exporter.resolve_cascade_triggers(spell, cascade, 3, pool, library, hand, permanents, [],
                                                  profiles, ["B"], set(), context, True)
                self.assertEqual([p["name"] for p in permanents], ["Chrome Mox"] if cast else [])
                self.assertEqual(library, ["Swamp"] if cast else ["Chrome Mox", "Swamp"])
                self.assertEqual((hand, mana_letters(pool.sources)), ([], ["B"]) if cast else ([], []))

    def test_a_cascaded_mana_aura_needs_a_land_to_enchant(self):
        # Cascade off a {4} spell finds Utopia Sprawl ("Enchant Forest"). With
        # only a Plains out it is declined and bottomed; with a Forest out it
        # is put onto the battlefield.
        metadata = dict(CARDS, **{name: FLEET_METADATA[name] for name in ("Utopia Sprawl", "Forest", "Plains")})
        context = exporter.build_goldfish_context(
            ["Utopia Sprawl", "Forest", "Plains", "Probe Kill"], {"decklist": []}, metadata, "Probe Commander",
            ["G", "W"], "synthetic-cascade-aura")
        profiles = context["profiles"]
        cascade = {"triggers": 1, "minValue": 0, "fromHandOnly": True}
        spell = dict(profiles["Probe Kill"], cmc=4)
        for land, cast in (("Plains", False), ("Forest", True)):
            with self.subTest(land=land):
                library, permanents, lands = ["Plains", "Utopia Sprawl"], [], []
                exporter.put_land_onto_battlefield(land, 1, False, permanents, lands, profiles, ["G", "W"])
                exporter.resolve_cascade_triggers(spell, cascade, 3, exporter.GoldfishManaPool([]), library, [],
                                                  permanents, lands, profiles, ["G", "W"], set(), context, True)
                self.assertEqual(([p["name"] for p in permanents], library),
                                 ([land, "Utopia Sprawl"], ["Plains"]) if cast
                                 else ([land], ["Utopia Sprawl", "Plains"]))


class ManaRoundTwoGoldfishTests(unittest.TestCase):
    """Review round 2 (2026-11-20) through the goldfish turn loop: the
    ManaModelGoldfishTests harness unless a case builds its own."""

    _run = ManaModelGoldfishTests._run
    _series = staticmethod(ManaModelGoldfishTests._series)

    def test_urza_still_attacks_after_his_mana_pays(self):
        # Turn 4 four Islands cast Urza; his Construct and Zero Trinket give
        # {U}{U}. Turn 5 Probe Five takes the four Islands and one {U} of
        # his: Urza taps an artifact, not himself, and attacks for 4.
        library = ["Probe Nine"] * 88 + ["Probe Five", "Island", "Island", "Probe Nine"]
        by_turn = self._run(["Urza, Lord High Artificer", "Island", "Island", "Zero Trinket"]
                            + ["Probe Nine"] * 3, library, colors=("U",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 6, 6, 6])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 0, 4, 13])

    def test_a_vigilant_mana_creature_is_not_tapped_while_lands_pay(self):
        # Turn 2: two Forests and Probe Vigilant Elf; Probe Two takes the two
        # Forests and the Elf attacks (witherbloom game 47: the lands pay
        # before the vigilant creature). Priced as free before combat, the
        # Elf (listed before the second Forest) would pay and not attack.
        by_turn = self._run(["Probe Vigilant Elf", "Forest", "Forest", "Probe Two"] + ["Probe Nine"] * 3,
                            ["Probe Nine"] * 92, colors=("G",))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 1, 4, 7, 10, 13])

    def test_a_lotus_petal_leaves_as_its_mana_is_spent(self):
        # Turn 1: Lotus Petal, then Probe Two from the Wastes and the Petal
        # (sacrificed at once), then Probe Metal Rock ({0}; {C}{C} only with
        # two or more artifacts): alone, it makes nothing (turn 1: 2 mana).
        # The Petal still there, the Rock would add {C}{C} that turn.
        by_turn = self._run(["Lotus Petal", "Wastes", "Probe Two", "Probe Metal Rock"] + ["Probe Nine"] * 3,
                            ["Probe Nine"] * 92)
        self.assertEqual(self._series(by_turn, "availableMana"), [2, 1, 1, 1, 1, 1])

    def test_a_land_grant_entering_widens_the_lands_not_yet_tapped(self):
        # Turn 4 draws Chromatic Lantern: three Swamps cast it; the fourth
        # Swamp, untapped, now makes any colour, which with the Lantern's own
        # mana casts Probe GG that turn (2 from turn 5).
        library = ["Probe Nine"] * 89 + ["Chromatic Lantern", "Swamp", "Swamp", "Probe Nine"]
        by_turn = self._run(["Probe GG", "Swamp", "Swamp"] + ["Probe Nine"] * 4, library, colors=("B", "G"))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 0, 2, 4])

    def test_forsaken_monument_adds_for_mana_that_comes_online_during_the_turn(self):
        # Five Wastes cast Forsaken Monument on turn 5. Turn 6: each Wastes
        # adds an extra {C} (10); Basalt Monolith enters with {C}{C}{C} and the
        # Monument's {C} for it: 14. The other cards are Probe BB, which a
        # colourless deck never casts.
        library = ["Probe BB"] * 87 + ["Basalt Monolith"] + ["Probe BB"] * 4
        by_turn = self._run(["Forsaken Monument"] + ["Wastes"] * 5 + ["Probe BB"], library)
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 4, 5, 14])
        # Urza's Saga (turns 5-7) and Forsaken Monument (turn 5): on turn 7
        # the Saga is tapped as chapter III resolves; its {C} and the
        # Monument's {C} for it float: four Wastes, four extras, two.
        by_turn = self._run(["Forsaken Monument", "Urza's Saga"] + ["Wastes"] * 4 + ["Probe BB"],
                            ["Probe BB"] * 92)
        self.assertEqual(self._series(by_turn, "availableMana", 7), [1, 2, 3, 4, 5, 10, 10])

    def test_monuments_extra_on_one_shot_mana_is_one_shot(self):
        # Plains turns 1-5; Basalt Monolith turn 3; Forsaken Monument turn 4
        # (four Plains and one of Basalt's {C}); turn 5 untaps Basalt with
        # three of its five Plains. Turn 6: Probe CCC takes Basalt's {C}{C}{C}
        # and Probe WWW three Plains; the Monument's {C} for Basalt is left,
        # one-shot, so the two Plains left cannot untap Basalt: turn 7 has
        # five. Counted as lasting it would untap it: turn 7 would have nine.
        # Probe CCC is drawn on turn 5 (no {C} then), Probe WWW on turn 6; the
        # other cards are Probe BB, which a white deck never casts.
        library = ["Probe BB"] * 87 + ["Probe WWW", "Probe CCC"] + ["Probe BB"] * 4
        by_turn = self._run(["Basalt Monolith", "Forsaken Monument"] + ["Plains"] * 5, library,
                            colors=("W",))
        self.assertEqual(self._series(by_turn, "availableMana", 7), [1, 2, 6, 7, 5, 9, 5])

    def test_myriad_landscape_tapped_for_mana_does_not_fetch(self):
        # Forest turn 1 (and a vigilant Elf), Myriad Landscape turn 2 (tapped;
        # the second Elf), Forest turn 3: Probe Three takes the two Forests
        # and the Landscape's {C} (before the Elves, which attack). The
        # Elves' {G}{G} is left after combat, but the Landscape is tapped: no
        # fetch on turn 3. Turn 4 it fetches the two Forests.
        library = ["Forest", "Forest"] + ["Probe Nine"] * 88 + ["Forest", "Probe Nine", "Probe Nine"]
        by_turn = self._run(["Forest", "Myriad Landscape", "Probe Vigilant Elf", "Probe Vigilant Elf",
                             "Probe Three", "Probe Nine", "Probe Nine"], library, colors=("G",))
        self.assertEqual(self._series(by_turn, "lands", 4), [1, 2, 3, 4])

    def test_a_reachable_assembly_keeps_its_mana_creature_home(self):
        # Probe Combo A in hand fills one slot; Probe Tutor ({1}{G}, a tutor)
        # can fetch Probe Combo B for the other. Turn 2: the Forest and
        # Llanowar Elves pay the tutor, so the Elves stay home and the combo
        # is assembled on turn 2.
        hand = ["Llanowar Elves", "Forest", "Probe Combo A", "Probe Tutor"] + ["Probe Nine"] * 3
        library = ["Probe Combo B", "Forest"] + ["Probe Nine"] * 90
        cards = dict(CARDS, **{"Probe Tutor": {"type_line": "Instant", "mana_cost": "{1}{G}", "cmc": 2.0,
                                                "oracle_text": "", "colors": ["G"]}})
        deck_data = {"decklist": [{"name": "Probe Tutor", "primary_role": "tutor"}]}
        combos = {"synthetic-assembly": [{"name": "Probe line", "pieces": ["Probe Combo A", "Probe Combo B"]}]}
        with patch.dict(exporter.KEY_COMBOS, combos):
            context = exporter.build_goldfish_context(hand + library, deck_data, cards, "The Ur-Dragon", ["G"],
                                                      "synthetic-assembly")
        self.assertEqual(len(context["assemblyLines"]), 1)
        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(list(library), list(hand))):
            by_turn, assembly = exporter.simulate_goldfish_game(hand + library, context, 6)
        self.assertEqual(assembly, [2])
        self.assertEqual(self._series(by_turn, "cumulativeDamage", 3), [0, 0, 1])


class ManaRoundTwoEngineTests(unittest.TestCase):
    """Review round 2 (2026-11-20): {T} abilities of the hatch engine and the
    token makers, through the goldfish turn loop."""

    def _hatch(self, hand_extra, library_extra=(), lands=("Forest", "Forest"), commander_cost="{1}"):
        """The CastPriorityHoldTests hatch deck (broodfire-hatchery's config;
        the commander a vanilla 1-power Shaman costing `commander_cost`):
        (by_turn, the turns of each hatch)."""
        metadata = CastPriorityHoldTests()._hatch_metadata()
        commander = CastPriorityHoldTests.HATCH_COMMANDER
        metadata[commander] = dict(metadata[commander], mana_cost=commander_cost,
                                   cmc=float(commander_cost.strip("{}")))
        metadata["High Market"] = CARDS["High Market"]
        metadata["Thornbite Staff"] = {"type_line": "Kindred Artifact — Shaman Equipment",
                                       "mana_cost": "{2}", "cmc": 2.0, "oracle_text": "", "colors": []}
        bears = [f"Bear {i}" for i in range(20)]
        hand = list(lands) + list(hand_extra)
        library = ["Forest"] * 6 + bears + list(library_extra)
        decklist = hand + library
        context = exporter.build_goldfish_context(
            decklist, {"decklist": [{"name": n, **FIXTURE_ROLE} for n in decklist]}, metadata,
            CastPriorityHoldTests.HATCH_COMMANDER, ["G"], CastPriorityHoldTests.HATCH_DECK_ID)
        hatched = []
        original = exporter.hatch_from_library

        def recording(turn, *args, **kwargs):
            hatched.append(turn)
            return original(turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "hatch_from_library", recording):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn, hatched

    def test_the_commander_is_tapped_by_her_egg_activation(self):
        # Turn 1: Forest, Ashnod's Altar, the commander ({1}, combat 1).
        # Turn 2: two Forests pay {2}, {T}: an Egg, eaten by the Altar, hatches
        # a Bear. She is tapped and does not attack on turn 2; the Bear (8)
        # attacks from turn 3 while she makes an Egg each turn.
        by_turn, hatched = self._hatch(["Ashnod's Altar"])
        self.assertEqual(hatched[:2], [2, 3])
        self.assertEqual([by_turn[t]["cumulativeDamage"] for t in (1, 2, 3)], [0, 0, 8])

    def test_thornbite_staff_untaps_her_after_the_egg_dies(self):
        # Ashnod's Altar turn 1, Thornbite Staff ({2}) turn 2, the commander
        # ({3}, combat 3) turn 3 with the Staff already out. Turn 4: her Eggs
        # die to the Altar and the Staff untaps her each time, so she attacks
        # (3); the Bears they hatch attack from turn 5.
        by_turn, hatched = self._hatch(["Ashnod's Altar", "Thornbite Staff"],
                                       lands=("Forest", "Forest", "Forest"), commander_cost="{3}")
        self.assertEqual(hatched[0], 4)
        self.assertEqual([by_turn[t]["cumulativeDamage"] for t in (3, 4)], [0, 3])

    def test_high_market_tapped_for_mana_cannot_sacrifice(self):
        # Turn 1 Forest and the commander; turn 2 High Market: its {C} and the
        # Forest pay the Egg activation, so High Market is tapped and the Egg
        # waits. Turn 3 two Forests pay the next one and the untapped High
        # Market sacrifices an Egg: the first hatch is on turn 3.
        by_turn, hatched = self._hatch(["High Market"], lands=("Forest",),
                                       library_extra=("Forest", "Bear 0", "Bear 1"))
        self.assertEqual(hatched[:1], [3])

    def test_castle_ardenvale_tapped_for_mana_makes_no_token(self):
        # Plains and Sol Ring turn 1 (with two Lotus Petals kept); turn 2 the
        # Castle enters untapped and Probe WW takes the Plains and the
        # Castle ({W}{W}), not the one-shot Petals. After combat Sol Ring's
        # {C}{C} and the Petals' {W}{W} would pay {2}{W}{W}, but the Castle
        # is tapped: no Human on turn 2. Damage: Probe WW 2 from turn 3, a
        # Human from turn 3's activation attacks from turn 4.
        damage, _ = TokenMakerGoldfishTests()._run(
            ["Plains", "Castle Ardenvale", "Sol Ring", "Lotus Petal", "Lotus Petal", "Zero Trinket",
             "Zero Trinket"],
            ["Zero Trinket"] * 91 + ["Probe WW", "Zero Trinket"], colors=("W",))
        self.assertEqual(damage[:4], [0, 0, 2, 5])


R3_PROBES = {
    # Made up for review round 3 (2026-11-20): a {1} creature, a {1} rock, a
    # {2}{B} tutor, a {1} artifact, instants of {B}, {1}, {2} and {4}{U}{U}
    # that a combo line names, a {G} creature and a {1} basic-land search.
    "Probe One": {"type_line": "Creature — Test", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "",
                  "colors": []},
    "Probe Rock": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "{T}: Add {C}.",
                   "colors": []},
    "Probe Tutor B": {"type_line": "Instant", "mana_cost": "{2}{B}", "cmc": 3.0, "oracle_text": "",
                      "colors": ["B"]},
    "Probe Piece": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "", "colors": []},
    "Probe Finisher": {"type_line": "Instant", "mana_cost": "{B}", "cmc": 1.0, "oracle_text": "",
                       "colors": ["B"]},
    "Probe Finisher One": {"type_line": "Instant", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "",
                           "colors": []},
    "Probe Finisher Two": {"type_line": "Instant", "mana_cost": "{2}", "cmc": 2.0, "oracle_text": "",
                           "colors": []},
    "Probe Finisher Six": {"type_line": "Instant", "mana_cost": "{4}{U}{U}", "cmc": 6.0, "oracle_text": "",
                           "colors": ["U"]},
    "Probe G": {"type_line": "Creature — Test", "mana_cost": "{G}", "cmc": 1.0, "oracle_text": "",
                "colors": ["G"]},
    "Probe Basic Search": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": (
        "Search your library for a basic land card, put it onto the battlefield, then shuffle."),
        "colors": []},
    # The local Scryfall mirror (2026-11-20).
    "Dryad Arbor": {"type_line": "Land Creature — Forest Dryad", "mana_cost": "", "cmc": 0.0, "oracle_text": (
        "(This land isn't a spell, it's affected by summoning sickness, and it has \"{T}: Add {G}.\")"),
        "colors": ["G"], "power": "1"},
    "Spire of Industry": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "oracle_text": (
        "{T}: Add {C}.\n{T}, Pay 1 life: Add one mana of any color. Activate only if you control an "
        "artifact."), "colors": []},
    "Adarkar Wastes": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "oracle_text": (
        "{T}: Add {C}.\n{T}: Add {W} or {U}. This land deals 1 damage to you."), "colors": []},
    "Crypt Ghast": {"type_line": "Creature — Spirit", "mana_cost": "{3}{B}", "cmc": 4.0, "oracle_text": (
        "Extort (Whenever you cast a spell, you may pay {W/B}. If you do, each opponent loses 1 life and you "
        "gain that much life.)\nWhenever you tap a Swamp for mana, add an additional {B}."), "colors": ["B"],
        "power": "2"},
    "Urborg, Tomb of Yawgmoth": {"type_line": "Legendary Land", "mana_cost": "", "cmc": 0.0,
                                 "oracle_text": "Each land is a Swamp in addition to its other land types.",
                                 "colors": []},
}


class ManaRoundThreeGoldfishTests(unittest.TestCase):
    """Review round 3 (2026-11-20) through the goldfish turn loop: the
    ManaModelGoldfishTests harness unless a case builds its own; CARDS plus
    R3_PROBES."""

    _series = staticmethod(ManaModelGoldfishTests._series)

    def _run(self, hand, library, colors=("C",), deck_data=None, combos=None):
        """(by_turn, assembly turns) of one game with the opening fixed."""
        cards = dict(CARDS, **R3_PROBES)
        decklist = hand + library
        deck_id = "synthetic-assembly" if combos else "synthetic-mana"
        with patch.dict(exporter.KEY_COMBOS, {deck_id: combos} if combos else {}):
            context = exporter.build_goldfish_context(decklist, deck_data or {"decklist": []}, cards,
                                                      "The Ur-Dragon", list(colors), deck_id)
        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(list(library), list(hand))):
            return exporter.simulate_goldfish_game(decklist, context, 6)

    TUTOR_LINE = {"decklist": [{"name": "Probe Tutor B", "primary_role": "tutor"}]}
    ASSEMBLY = [{"name": "Probe line", "pieces": ["Probe Combo A", "Probe Combo B"]}]

    def test_a_filler_pays_with_the_payment_that_keeps_the_gate(self):
        # Probe Combo A is in hand and Probe Tutor B ({2}{B}) can fetch Probe
        # Combo B: the assembly gate is {2}{B}. Turn 1 the Swamp (the name
        # tie-break) casts Sol Ring. Turn 2 draws Probe One ({1}) and plays
        # the Forest: the preferred payment (the Swamp, listed first) breaks
        # the gate; the payment that keeps it (Sol Ring's {C}) is the one
        # committed, so the gate is read on turn 2 with {B}, {C} and {G}
        # left. Paying again with the preferred payment it would wait for
        # turn 3.
        hand = ["Swamp", "Forest", "Sol Ring", "Probe Combo A", "Probe Tutor B", "Probe Nine", "Probe Nine"]
        library = ["Probe Combo B"] + ["Probe Nine"] * 89 + ["Probe One", "Probe Nine"]
        by_turn, assembly = self._run(hand, library, ("B", "G"), self.TUTOR_LINE, self.ASSEMBLY)
        self.assertEqual(assembly, [2])
        self.assertEqual(self._series(by_turn, "cumulativeDamage", 3), [0, 0, 1])

    def test_a_cast_never_held_back_still_keeps_the_gate_when_it_can(self):
        # As above with Probe Rock ({1}, a mana source, never held back)
        # drawn on turn 2: it takes Sol Ring's {C}, not the Swamp, and the
        # gate is read on turn 2. Taking the preferred payment regardless of
        # the gate, it would wait for turn 3.
        hand = ["Swamp", "Forest", "Sol Ring", "Probe Combo A", "Probe Tutor B", "Probe Nine", "Probe Nine"]
        library = ["Probe Combo B"] + ["Probe Nine"] * 89 + ["Probe Rock", "Probe Nine"]
        _, assembly = self._run(hand, library, ("B", "G"), self.TUTOR_LINE, self.ASSEMBLY)
        self.assertEqual(assembly, [2])

    def test_a_line_piece_keeps_the_rest_of_its_line(self):
        # G1. Combo line: Probe Piece ({1}, drawn on turn 2) and Probe
        # Finisher ({B}, in hand). Turn 2: the Swamp (turn 1) and the Forest.
        # Casting the Piece keeps the rest of the line ({B}, the Piece on the
        # battlefield), so the Forest pays and the line is ready on turn 2.
        # Holding the Piece's own cost again ({1}{B} beside the {1}), no
        # payment keeps it and the Swamp pays: ready on turn 3.
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe line", "kind": "combo", "pieces": ["Probe Piece", "Probe Finisher"],
             "cards": ["Probe Piece", "Probe Finisher"], "description": ""}]}
        hand = ["Swamp", "Forest", "Probe Finisher"] + ["Probe Nine"] * 4
        library = ["Probe Nine"] * 91 + ["Probe Piece", "Probe Nine"]
        by_turn, _ = self._run(hand, library, ("B", "G"), deck_data)
        self.assertEqual(self._series(by_turn, "comboLethal"), [0, 1, 1, 1, 1, 1])

    def test_a_land_that_enters_tapped_cannot_use_its_tap_ability_that_turn(self):
        # G3. Forests on turns 1-2, Myriad Landscape on turn 3 (it enters
        # tapped): its fetch ({2}, {T}) waits for turn 4 although the two
        # Forests are unspent on turn 3. Read as untapped it would fetch the
        # two Forests on turn 3 (four lands then).
        by_turn, _ = self._run(["Forest", "Forest", "Myriad Landscape"] + ["Probe Nine"] * 4,
                               ["Forest"] * 4 + ["Probe Nine"] * 88, ("G",))
        self.assertEqual(self._series(by_turn, "lands"), [1, 2, 3, 4, 4, 4])

    def test_urza_keeps_his_own_mana_after_he_attacks(self):
        # Urza ({2}{U}{U}) on turn 4 with four Islands; Zero Trinket out from
        # turn 1. Turn 5 draws Probe Finisher Six ({4}{U}{U}), a one-piece
        # combo line: four Islands, his {U} (his Construct is tapped, not
        # him) and the Trinket's {U} pay it. Urza attacks (4) and the line
        # is read after combat with his {U} still there: ready on turn 5.
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe line", "kind": "combo", "pieces": ["Probe Finisher Six"],
             "cards": ["Probe Finisher Six"], "description": ""}]}
        hand = ["Urza, Lord High Artificer", "Island", "Island", "Island", "Zero Trinket", "Probe Nine",
                "Probe Nine"]
        library = ["Probe Nine"] * 88 + ["Probe Finisher Six", "Probe Nine", "Probe Nine", "Island", "Probe Nine"]
        by_turn, _ = self._run(hand, library, ("U",), deck_data)
        self.assertEqual(self._series(by_turn, "comboLethal"), [0, 0, 0, 0, 1, 1])
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 0, 0, 0, 4, 8])

    def test_a_vigilant_mana_creature_pays_and_attacks(self):
        # G6 (M9). Probe Vigilant Elf on turn 1; turn 2 Probe Three takes both
        # Forests and the Elf's {G}: the Elf is not tapped by it and attacks
        # (1). Damage from turn 3: Probe Three 3 and the Elf 1 a turn.
        by_turn, _ = self._run(["Probe Vigilant Elf", "Forest", "Forest", "Probe Three"] + ["Probe Nine"] * 3,
                               ["Probe Nine"] * 92, ("G",))
        self.assertEqual(self._series(by_turn, "cumulativeDamage"), [0, 1, 5, 9, 13, 17])

    def test_forsaken_monument_adds_for_a_land_a_search_puts_onto_the_battlefield(self):
        # Five Wastes cast Forsaken Monument on turn 5. Turn 6 draws Probe
        # Basic Search ({1}): a Wastes pays it and the Wastes it finds enters
        # untapped with its {C} and the Monument's {C} for it: 10 + 2.
        library = ["Wastes"] + ["Probe BB"] * 86 + ["Probe Basic Search"] + ["Probe BB"] * 5
        by_turn, _ = self._run(["Forsaken Monument"] + ["Wastes"] * 5 + ["Probe BB"], library)
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 2, 3, 4, 5, 12])


class ManaRoundThreeEngineTests(unittest.TestCase):
    """Review round 3 (2026-11-20): the hatch engine's holds, High Market
    and Thornbite Staff, and Halo Fountain, through the goldfish turn loop
    (the CastPriorityHoldTests hatch deck: broodfire-hatchery's config, the
    commander a vanilla Shaman of the given cost)."""

    def _hatch(self, hand, library_extra=(), commander_cost="{1}", win_conditions=(), spy=False):
        """(by_turn, turns of each hatch, casts by turn, High Market's tapped
        state at each turn's end, whether its mana was in the end of each
        turn's pool)."""
        metadata = CastPriorityHoldTests()._hatch_metadata()
        commander = CastPriorityHoldTests.HATCH_COMMANDER
        metadata[commander] = dict(metadata[commander], mana_cost=commander_cost,
                                   cmc=float(commander_cost.strip("{}")))
        metadata["High Market"] = CARDS["High Market"]
        metadata["Thornbite Staff"] = {"type_line": "Kindred Artifact — Shaman Equipment", "mana_cost": "{2}",
                                       "cmc": 2.0, "oracle_text": "", "colors": []}
        metadata.update(R3_PROBES)
        library = ["Forest"] * 6 + [f"Bear {i}" for i in range(20)] + list(library_extra)
        decklist = list(hand) + library
        deck_data = {"decklist": [{"name": n, **FIXTURE_ROLE} for n in decklist], "winConditions": list(win_conditions)}
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["G"],
                                                  CastPriorityHoldTests.HATCH_DECK_ID)
        hatched, casts, market_tapped, market_mana = [], defaultdict(list), [], []
        hatch, resolve = exporter.hatch_from_library, exporter.resolve_cast_effects
        metrics, rearm = exporter.metrics_from_board, exporter.rearm_once_sources

        def recording_hatch(turn, *args, **kwargs):  # call-through spies
            hatched.append(turn)
            return hatch(turn, *args, **kwargs)

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return resolve(name, profile, turn, *args, **kwargs)

        def recording_metrics(**kwargs):
            market_tapped.append(any(p.get("tapped") for p in kwargs["permanents"] if p["name"] == "High Market"))
            return metrics(**kwargs)

        def recording_rearm(permanents, pool, *args):
            market_mana.append(any(a.source is not None and a.source["name"] == "High Market"
                                   for a in pool.sources))
            return rearm(permanents, pool, *args)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "hatch_from_library", recording_hatch), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve), \
                patch.object(exporter, "metrics_from_board", recording_metrics), \
                patch.object(exporter, "rearm_once_sources", recording_rearm):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn, hatched, casts, market_tapped, market_mana

    LINE = {"title": "Probe line", "kind": "combo", "description": ""}

    def test_the_held_activation_and_a_gate_are_kept_together(self):
        # G2. Turn 1: Forest, the commander ({1}), Ashnod's Altar. Turns 2-3
        # an Egg is made and hatched each turn (the Two Drops wait: {2} plus
        # the held {2} is more than the turn has). Turn 4 draws Probe
        # Finisher Two ({2}), a one-piece combo line, and has four Forests:
        # the Egg activation and the line are kept together ({4}), so the
        # Two Drop waits again, the Egg is made and hatched, and the line is
        # ready with the {2} left. Kept apart, the Two Drop would keep each
        # ({2} left) and the activation would then break the gate: no hatch
        # on turn 4.
        line = dict(self.LINE, pieces=["Probe Finisher Two"], cards=["Probe Finisher Two"])
        by_turn, hatched, casts, _, _ = self._hatch(
            ["Forest"] * 4 + ["Ashnod's Altar", "Two Drop 0", "Two Drop 1"],
            library_extra=("Probe Finisher Two", "Bear 0", "Bear 1", "Bear 2", "Bear 3", "Bear 4"),
            win_conditions=[line])
        self.assertEqual(hatched[:3], [2, 3, 4])
        self.assertNotIn("Two Drop 0", casts[4])
        self.assertEqual(by_turn[4]["comboLethal"], 1)

    def test_high_market_sacrifices_only_when_its_tap_keeps_the_gate(self):
        # G3. Turn 1 Forest and the commander ({1}); turn 2 Forest; turn 3
        # High Market and Probe Finisher One ({1}, a one-piece line). Two
        # Forests pay the Egg activation; High Market's {T} would take the
        # {C} the line needs, so it sacrifices nothing on turn 3 and the line
        # is ready. Turn 4 (no gate left) it sacrifices the Eggs' first.
        line = dict(self.LINE, pieces=["Probe Finisher One"], cards=["Probe Finisher One"])
        by_turn, hatched, _, _, _ = self._hatch(
            ["Forest", "Forest", "High Market"] + ["Bear 16", "Bear 17", "Bear 18", "Bear 19"],
            library_extra=("Probe Finisher One", "Bear 15", "Bear 14"), win_conditions=[line])
        self.assertEqual(self._series(by_turn, "comboLethal", 4), [0, 0, 1, 1])
        self.assertEqual(hatched[:1], [4])

    _series = staticmethod(ManaModelGoldfishTests._series)

    def test_high_markets_sacrifice_taps_it_and_thornbite_staff_untaps_her(self):
        # G3, G7. Thornbite Staff turn 2, the commander ({3}) turn 3, High
        # Market turn 4: two Forests pay the Egg activation (she is tapped),
        # High Market sacrifices the Egg (tapped, its {C} gone from the
        # turn's mana) and the Staff untaps her as the Egg dies: she attacks
        # (3) on turn 4.
        by_turn, hatched, casts, market_tapped, market_mana = self._hatch(
            ["Forest", "Forest", "Forest", "High Market", "Thornbite Staff", "Bear 18", "Bear 19"],
            commander_cost="{3}")
        self.assertEqual((casts[2], casts[3][:1]), (["Thornbite Staff"], [CastPriorityHoldTests.HATCH_COMMANDER]))
        self.assertEqual(hatched[:1], [4])
        self.assertEqual((market_tapped[3], market_mana[3]), (True, False))
        self.assertEqual(self._series(by_turn, "cumulativeDamage", 4), [0, 0, 0, 3])

    def test_halo_fountain_untaps_a_creature_tapped_for_mana(self):
        # G7. stampede-acres' config. Plains turns 1-2, Dryad Arbor turn 3 (a
        # land creature that never attacks; summoning sick, it enters
        # tapped, so it loses the land choice to the second Plains). Turn 4
        # Halo Fountain takes all three; Probe G ({G}), drawn on turn 4,
        # waits. Turn 5 the Arbor pays Probe G and is tapped, so Halo's {W}
        # (a Plains) untaps it: a Citizen, attacking from turn 6, then one a
        # turn (Probe G attacks from turn 6). Counting only creatures that
        # attacked, the first Citizen would come on turn 6.
        library = ["Zero Trinket"] * 89 + ["Probe G", "Zero Trinket", "Zero Trinket", "Zero Trinket"]
        with patch.dict(CARDS, R3_PROBES):
            damage, _ = TokenMakerGoldfishTests()._run(
                ["Halo Fountain", "Dryad Arbor", "Plains", "Plains"] + ["Zero Trinket"] * 3, library,
                colors=("W", "G"))
        self.assertEqual(damage, [0, 0, 0, 0, 0, 2, 5, 9, 14, 20])


class ManaRoundThreeUnitTests(unittest.TestCase):
    """Review round 3 (2026-11-20): the payment committed, the sources a
    payment settles, Urza's grant and Reflecting Pool, CARDS plus R3_PROBES."""

    ONE = PAY_ONE

    @staticmethod
    def mana(colours, record, order=0, **kwargs):
        return exporter.tag_atoms([frozenset(colours)], record, order, **kwargs)[0]

    def test_spend_mana_commits_the_payment_it_was_given(self):
        # {1} keeping {G}: the payment found takes the Swamp; spend_mana
        # commits that one (the Forest, listed first, stays untapped).
        context = exporter.build_goldfish_context(["Forest", "Swamp"], {"decklist": []}, CARDS,
                                                  "Probe Commander", ["B", "G"], "synthetic-commit")
        profiles = context["profiles"]
        permanents, lands = [], []
        forest = exporter.put_land_onto_battlefield("Forest", 1, False, permanents, lands, profiles, ["B", "G"])
        swamp = exporter.put_land_onto_battlefield("Swamp", 1, False, permanents, lands, profiles, ["B", "G"])
        pool = exporter.GoldfishManaPool(turn=2)
        exporter.refresh_pool(pool, permanents, profiles, 2)
        keep = [[dict(self.ONE, generic=0, G=1)]]
        paid = exporter.find_payment(pool, self.ONE, keep)
        left = exporter.spend_mana(pool, self.ONE, permanents, lands, profiles, paid=paid)
        self.assertIs(left, paid)
        self.assertEqual((forest.get("tapped"), swamp.get("tapped")), (False, True))

    def test_a_payment_settles_only_the_sources_it_newly_used(self):
        # End of a turn that spent Basalt Monolith (it is among the sources
        # the turn used and tapped): five Wastes re-arm it with three, then
        # crack Wayfarer's Bauble with two. The Bauble's payment neither
        # spends nor taps Basalt again: it stays untapped with its mana for
        # the next turn.
        context = exporter.build_goldfish_context(["Basalt Monolith", "Wayfarer's Bauble", "Wastes"],
                                                  {"decklist": []}, CARDS, "Probe Commander", ["C"],
                                                  "synthetic-settle")
        profiles = context["profiles"]
        permanents, lands = [], []
        for name in ("Basalt Monolith", "Wayfarer's Bauble"):
            exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]), [], [],
                                          permanents, lands, profiles, ["C"])
        basalt = permanents[0]
        basalt.update(onceSpent=True, tapped=True)
        for _ in range(5):
            exporter.put_land_onto_battlefield("Wastes", 1, False, permanents, lands, profiles, ["C"])
        pool = exporter.GoldfishManaPool(tapped={id(basalt)}, tapping={id(basalt)}, turn=2, lasting_only=True)
        exporter.refresh_pool(pool, permanents, profiles, 2)
        left = exporter.rearm_once_sources(permanents, pool, lands, profiles)
        self.assertEqual((basalt["onceSpent"], basalt["tapped"]), (False, False))
        exporter.activate_land_fetches(2, left, ["Wastes"] * 3, [], permanents, lands, profiles, ["C"])
        self.assertNotIn("Wayfarer's Bauble", [p["name"] for p in permanents])
        self.assertEqual((basalt["onceSpent"], basalt["tapped"]), (False, False))

    def test_urza_grants_each_idle_artifact_its_own_tap_for_blue(self):
        # G5. Urza with Zero Trinket, Wayfarer's Bauble and an Island: Urza's
        # own {U} (his Construct's) does not tap him; the Trinket's and the
        # Bauble's {U} tap them.
        context = exporter.build_goldfish_context(
            ["Urza, Lord High Artificer", "Zero Trinket", "Wayfarer's Bauble", "Island"], {"decklist": []},
            CARDS, "Probe Commander", ["U"], "synthetic-urza")
        profiles = context["profiles"]
        permanents, lands = [], []
        for name in ("Urza, Lord High Artificer", "Zero Trinket", "Wayfarer's Bauble"):
            exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]), [], [],
                                          permanents, lands, profiles, ["U"])
        urza, trinket, bauble = permanents
        exporter.put_land_onto_battlefield("Island", 1, False, permanents, lands, profiles, ["U"])
        atoms = exporter.board_mana(permanents, 2, profiles)
        self.assertEqual(sorted((a.source["name"], "".join(sorted(a)), a.taps) for a in atoms),
                         [("Island", "U", True), ("Urza, Lord High Artificer", "U", False),
                          ("Wayfarer's Bauble", "U", True), ("Zero Trinket", "U", True)])
        # The Bauble's own {U} cannot pay the {2} of its {T} ability.
        two = dict(self.ONE, generic=2, total=2)
        bauble_and_island = exporter.GoldfishManaPool([a for a in atoms if a.source in (bauble, permanents[3])])
        self.assertIsNone(exporter.find_payment(bauble_and_island, two, taps=bauble))
        self.assertIsNotNone(exporter.find_payment(exporter.GoldfishManaPool(atoms), two, taps=bauble))
        # Spending every {U}: the Trinket, the Bauble and the Island are
        # tapped, not Urza; tapped, the Trinket offers nothing more.
        pool = exporter.GoldfishManaPool(atoms, turn=2)
        exporter.spend_mana(pool, dict(self.ONE, generic=4, total=4), permanents, lands, profiles)
        self.assertEqual([p.get("tapped", False) for p in permanents], [False, True, True, True])
        # Urza tapped (he attacked): his own {U} is still offered; the
        # Trinket, tapped, offers nothing.
        for record in permanents:
            record["tapped"] = record is not bauble
        self.assertEqual(sorted(a.source["name"] for a in exporter.board_mana(permanents, 2, profiles)),
                         ["Urza, Lord High Artificer", "Wayfarer's Bauble"])

    def test_reflecting_pool_reads_every_colour_another_land_could_produce(self):
        # G4. Spire of Industry with no artifact out makes only {C}, but it
        # could produce any colour (its second ability's condition and life
        # cost do not matter): Reflecting Pool makes {C} or any colour.
        cards = dict(CARDS, **R3_PROBES)
        context = exporter.build_goldfish_context(["Reflecting Pool", "Spire of Industry"], {"decklist": []},
                                                  cards, "Probe Commander", ["U", "B"], "synthetic-pool")
        profiles = context["profiles"]
        permanents, lands = [], []
        spire = exporter.put_land_onto_battlefield("Spire of Industry", 1, False, permanents, lands, profiles,
                                                   ["U", "B"])
        reflecting = exporter.put_land_onto_battlefield("Reflecting Pool", 1, False, permanents, lands,
                                                        profiles, ["U", "B"])
        # "Any color" reads as the commander's colours ({U}, {B}).
        self.assertEqual(mana_letters(exporter.record_atoms(spire, permanents, profiles, 2)), ["C"])
        self.assertEqual(mana_letters(exporter.record_atoms(reflecting, permanents, profiles, 2)), ["UBC"])

    def test_mana_read_again_carries_the_triggers_and_grants_out(self):
        # I1, the cases review round 3 found. Crypt Ghast out, a Forest's
        # {G} spent, Urborg put onto the battlefield untapped by a search:
        # the untapped Forest makes {G} or {B} and, a Swamp now, Ghast's
        # extra {B}; Urborg makes {B} and the extra {B}.
        cards = dict(CARDS, **R3_PROBES)
        context = exporter.build_goldfish_context(
            ["Crypt Ghast", "Urborg, Tomb of Yawgmoth", "Forest", "Wastes", "Chromatic Lantern",
             "Forsaken Monument"], {"decklist": []}, cards, "Probe Commander", ["B", "G"], "synthetic-reread")
        profiles = context["profiles"]
        permanents, lands = [], []
        for _ in range(2):
            exporter.put_land_onto_battlefield("Forest", 1, False, permanents, lands, profiles, ["B", "G"])
        exporter.resolve_cast_effects("Crypt Ghast", profiles["Crypt Ghast"], 1, exporter.GoldfishManaPool([]),
                                      [], [], permanents, lands, profiles, ["B", "G"])
        pool = exporter.GoldfishManaPool(turn=2)
        exporter.refresh_pool(pool, permanents, profiles, 2)
        pool = exporter.spend_mana(pool, dict(self.ONE, generic=0, G=1), permanents, lands, profiles)
        search = {"count": 1, "toHand": 0, "basicOnly": False, "allowedSubtypes": set(), "perType": [],
                  "sharedType": False, "entersTapped": False}
        exporter.fetch_lands(search, 1, 2, pool, ["Urborg, Tomb of Yawgmoth"], [], permanents, lands, profiles,
                             ["B", "G"])
        self.assertEqual(sorted(mana_letters(a for a in pool.sources if a.source is not None
                                             and exporter.atom_source_id(a) not in pool.tapped)),
                         ["B", "B", "B", "BG"])
        # Forsaken Monument out, Chromatic Lantern cast: a Wastes makes {C}
        # and the Monument's {C}, or any one colour, never a colour and the
        # extra {C}.
        permanents, lands = [], []
        exporter.put_land_onto_battlefield("Wastes", 1, False, permanents, lands, profiles, ["B", "G"])
        pool = exporter.GoldfishManaPool(turn=2)
        for name in ("Forsaken Monument", "Chromatic Lantern"):
            exporter.resolve_cast_effects(name, profiles[name], 2, pool, [], [], permanents, lands, profiles,
                                          ["B", "G"])
        wastes = exporter.GoldfishManaPool([a for a in pool.sources if a.source["name"] == "Wastes"])
        pips = dict(self.ONE, generic=0)
        self.assertEqual([wastes.can_cast(dict(pips, C=2, total=2)), wastes.can_cast(dict(pips, G=1, total=1)),
                          wastes.can_cast(dict(pips, G=1, C=1, total=2))], [True, True, False])

    def test_forsaken_monument_adds_only_with_a_pain_lands_colourless_mana(self):
        # Adarkar Wastes taps for {C}, or for {W} or {U}: beside Forsaken
        # Monument it makes {C}{C} (the extra comes with the {C}) or {W},
        # never {W} and the extra {C}.
        cards = dict(CARDS, **R3_PROBES)
        context = exporter.build_goldfish_context(["Adarkar Wastes", "Forsaken Monument"], {"decklist": []},
                                                  cards, "Probe Commander", ["W", "U"], "synthetic-pain")
        profiles = context["profiles"]
        permanents, lands = [], []
        exporter.put_land_onto_battlefield("Adarkar Wastes", 1, False, permanents, lands, profiles, ["W", "U"])
        exporter.resolve_cast_effects("Forsaken Monument", profiles["Forsaken Monument"], 1,
                                      exporter.GoldfishManaPool([]), [], [], permanents, lands, profiles,
                                      ["W", "U"])
        pool = exporter.GoldfishManaPool(exporter.board_mana(permanents, 2, profiles))
        pips = dict(self.ONE, generic=0)
        self.assertEqual([pool.can_cast(dict(pips, C=2, total=2)), pool.can_cast(dict(pips, W=1, total=1)),
                          pool.can_cast(dict(pips, W=1, C=1, total=2))], [True, True, False])


R4_PROBES = {
    # The local Scryfall mirror (2026-11-20).
    "The Mycosynth Gardens": {"type_line": "Land — Sphere", "mana_cost": "", "cmc": 0.0, "oracle_text": (
        "{T}: Add {C}.\n{1}, {T}: Add one mana of any color.\n{X}, {T}: This land becomes a copy of target "
        "nontoken artifact you control with mana value X."), "colors": []},
    "Cabal Coffers": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                      "oracle_text": "{2}, {T}: Add {B} for each Swamp you control.", "colors": []},
    "Maze of Ith": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "oracle_text": (
        "{T}: Untap target attacking creature. Prevent all combat damage that would be dealt to and dealt by "
        "that creature this turn."), "colors": []},
    "Nevinyrral's Disk": {"type_line": "Artifact", "mana_cost": "{4}", "cmc": 4.0, "oracle_text": (
        "This artifact enters tapped.\n{1}, {T}: Destroy all artifacts, creatures, and enchantments."),
        "colors": []},
    "Yasharn, Implacable Earth": {"type_line": "Legendary Creature — Elemental Boar", "mana_cost": "{2}{G}{W}",
                                  "cmc": 4.0, "colors": ["G", "W"], "power": "4", "oracle_text": (
        "When Yasharn enters, search your library for a basic Forest card and a basic Plains card, reveal "
        "those cards, put them into your hand, then shuffle.\nPlayers can't pay life or sacrifice nonland "
        "permanents to cast spells or activate abilities.")},
    # Made up: a G/W land, an artifact with a {T} ability a combo line names, an artifact
    # creature, a {G} rock, a {1} land-fetching artifact whose land enters
    # untapped, a {1} tutor, and instants two assembly lines name.
    "Probe Dual GW": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "oracle_text": "{T}: Add {G} or {W}.",
                      "colors": []},
    "Probe Scepter": {"type_line": "Artifact", "mana_cost": "{2}", "cmc": 2.0,
                      "oracle_text": "{2}, {T}: Draw a card.", "colors": []},
    "Probe Golem": {"type_line": "Artifact Creature — Golem", "mana_cost": "{3}", "cmc": 3.0, "oracle_text": "",
                    "colors": [], "power": "3"},
    "Viridian Crystal": {"type_line": "Artifact", "mana_cost": "{0}", "cmc": 0.0, "oracle_text": "{T}: Add {G}.",
                         "colors": []},
    "Probe Untapped Fetcher": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": (
        "{1}, {T}, Sacrifice this artifact: Search your library for a basic land card, put it onto the "
        "battlefield, then shuffle."), "colors": []},
    "Probe Tutor One": {"type_line": "Instant", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "", "colors": []},
    "Probe Line A1": {"type_line": "Instant", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "", "colors": []},
    "Probe Line B1": {"type_line": "Instant", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "", "colors": []},
    "Probe Line A2": {"type_line": "Instant", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "", "colors": []},
    "Probe Line B2": {"type_line": "Instant", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "", "colors": []},
}


class ManaRoundFourGoldfishTests(unittest.TestCase):
    """Review round 4 (2026-11-20) through the goldfish turn loop; CARDS,
    R3_PROBES and R4_PROBES."""

    _series = staticmethod(ManaModelGoldfishTests._series)

    @staticmethod
    def cards() -> dict:
        return dict(CARDS, **R3_PROBES, **R4_PROBES)

    def _run(self, hand, library, colors, deck_data=None, deck_id="synthetic-mana", spy=None):
        """(by_turn, assembly turns); ``spy(name, **kwargs)`` sees each
        metrics_from_board call's permanents."""
        decklist = hand + library
        context = exporter.build_goldfish_context(decklist, deck_data or {"decklist": []}, self.cards(),
                                                  "The Ur-Dragon", list(colors), deck_id)
        metrics = exporter.metrics_from_board

        def recording(**kwargs):
            if spy is not None:
                spy(kwargs["turn"], kwargs["permanents"])
            return metrics(**kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(list(library), list(hand))), \
                patch.object(exporter, "metrics_from_board", recording):
            return exporter.simulate_goldfish_game(decklist, context, 6)

    def test_hatch_payments_keep_a_held_aggravated_assault(self):
        # Fix 1. broodfire-hatchery's config with the CombatModifierGoldfishTests
        # cards (Atla costs {1}). Turn 1: a Forest, two Ruby Crystals ({R}),
        # three Viridian Crystals ({G}; they sort after the Rubies), Atla,
        # Ashnod's Altar, Aggravated Assault and Attacker A. Turn 2: seven
        # mana, two red. Atla's {2} paid the preferred way (the first Forest and
        # the first Ruby Crystal) leaves one red and Assault's {3}{R}{R} fails;
        # the payment that keeps Assault is taken, so turn 2 has two combats:
        # Attacker A deals 1 in the first, Attacker A and Atla (tapped by her
        # Egg, untapped by Assault) 1 each in the second: 3. Spending the
        # Assault mana, turn 2 would deal 1.
        metadata = CombatModifierGoldfishTests()._metadata()
        commander = CombatModifierGoldfishTests.COMMANDER
        metadata[commander] = dict(metadata[commander], mana_cost="{1}", cmc=1)
        metadata["Ashnod's Altar"] = CastPriorityHoldTests()._hatch_metadata()["Ashnod's Altar"]
        metadata["Viridian Crystal"] = dict(R4_PROBES["Viridian Crystal"], name="Viridian Crystal")
        hand = (["Forest", "Forest", "Ruby Crystal", "Ruby Crystal"] + ["Viridian Crystal"] * 3
                + ["Ashnod's Altar", "Aggravated Assault", "Attacker A"])
        library = list(CombatModifierGoldfishTests.FILLERS)
        decklist = hand + library
        context = exporter.build_goldfish_context(decklist,
                                                  {"decklist": [{"name": n, **FIXTURE_ROLE} for n in decklist]},
                                                  metadata, commander, ["G"], CombatModifierGoldfishTests.DECK_ID)
        eggs = []
        hatch = exporter.hatch_from_library

        def recording(turn, *args, **kwargs):  # an Egg died: one was made
            eggs.append(turn)
            return hatch(turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "hatch_from_library", recording):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual(eggs[:1], [2])
        self.assertEqual(by_turn[2]["combat"], 3)

    def test_a_line_piece_keeps_the_rest_of_its_line_whatever_the_order(self):
        # G1, not by board order. Combo line: Probe Piece ({1}, drawn on turn
        # 2) and Probe Finisher ({B}). Turn 1 Probe Dual GW (two new colours),
        # turn 2 the Swamp. The preferred payment of {1} takes the Swamp (the
        # narrowest colours first, though listed second); the Piece keeps the
        # rest of its line ({B}), so the Dual pays and the line is ready on
        # turn 2. Holding the Piece's cost again, it would be ready on turn 3.
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe line", "kind": "combo", "pieces": ["Probe Piece", "Probe Finisher"],
             "cards": ["Probe Piece", "Probe Finisher"], "description": ""}]}
        by_turn, _ = self._run(["Swamp", "Probe Dual GW", "Probe Finisher"] + ["Probe Nine"] * 4,
                               ["Probe Nine"] * 91 + ["Probe Piece", "Probe Nine"], ("B", "G", "W"), deck_data)
        self.assertEqual(self._series(by_turn, "comboLethal"), [0, 1, 1, 1, 1, 1])

    def test_the_held_activation_is_joined_with_each_gate_on_its_own(self):
        # G2 with two gates. Two assembly lines, each with a piece in hand and
        # the other in the library; Probe Tutor One ({1}) can fetch either, so
        # drawn on turn 4 it makes both gates {1}. Turn 4 has four Forests and
        # the Egg activation ({2}) held: each gate is kept together with the
        # activation ({3} each), not the two summed ({4}); Two Drop 0 ({2})
        # waits, the Egg is made and hatched, and both lines are assembled.
        metadata = CastPriorityHoldTests()._hatch_metadata()
        commander = CastPriorityHoldTests.HATCH_COMMANDER
        metadata.update({name: R4_PROBES[name] for name in R4_PROBES if name.startswith("Probe")})
        hand = ["Forest"] * 4 + ["Ashnod's Altar", "Two Drop 0", "Probe Line A1", "Probe Line A2"]
        library = (["Probe Line B1", "Probe Line B2"] + ["Forest"] * 6 + [f"Bear {i}" for i in range(5, 20)]
                   + ["Probe Tutor One", "Bear 0", "Bear 1", "Bear 2", "Bear 3", "Bear 4"])
        decklist = hand + library
        deck_data = {"decklist": [{"name": n, "primary_role": "tutor" if n == "Probe Tutor One" else "utility"}
                                  for n in decklist]}
        combos = {CastPriorityHoldTests.HATCH_DECK_ID: [
            {"name": "Probe line 1", "pieces": ["Probe Line A1", "Probe Line B1"]},
            {"name": "Probe line 2", "pieces": ["Probe Line A2", "Probe Line B2"]}]}
        with patch.dict(exporter.KEY_COMBOS, combos):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["G"],
                                                      CastPriorityHoldTests.HATCH_DECK_ID)
        self.assertEqual(len(context["assemblyLines"]), 2)
        keeps, hatched = [], []
        find, hatch = exporter.find_payment, exporter.hatch_from_library

        def amount(cost):
            return cost.get("generic", 0) + sum(cost.get(c, 0) for c in "WUBRGC")

        def recording_find(pool, cost, keep=(), *args, **kwargs):
            if pool.turn == 4 and amount(cost) == 2:
                keeps.append(sorted(sorted(amount(c) for c in costs) for costs in keep))
            return find(pool, cost, keep, *args, **kwargs)

        def recording_hatch(turn, *args, **kwargs):
            hatched.append(turn)
            return hatch(turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "find_payment", recording_find), \
                patch.object(exporter, "hatch_from_library", recording_hatch):
            _, assembly = exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual(keeps[:1], [[[3], [3]]])
        self.assertIn(4, hatched)
        self.assertEqual(assembly, [4, 4])

    def test_high_market_sacrifices_when_other_mana_keeps_the_gate(self):
        # G3, the other side. Three Forests by turn 3, High Market turn 4 with
        # Probe Finisher One ({1}, a one-piece line) drawn: two Forests pay
        # the Egg activation; the third Forest keeps the line, so High Market
        # sacrifices the Egg (a hatch on turn 4) and the line is ready.
        line = dict(ManaRoundThreeEngineTests.LINE, pieces=["Probe Finisher One"], cards=["Probe Finisher One"])
        by_turn, hatched, _, _, _ = ManaRoundThreeEngineTests()._hatch(
            ["Forest", "Forest", "High Market", "Bear 16", "Bear 17", "Bear 18", "Bear 19"],
            library_extra=("Probe Finisher One", "Bear 15", "Forest", "Bear 14"), win_conditions=[line])
        self.assertEqual(hatched[:1], [4])
        self.assertEqual(self._series(by_turn, "comboLethal", 4), [0, 0, 0, 1])

    def test_halo_fountain_needs_a_tapped_creature_not_one_that_just_entered(self):
        # Fix 5. stampede-acres' config. Plains turns 1-3 (Halo Fountain turn
        # 3), Dryad Arbor turn 4: it enters untapped (summoning sick) and is
        # never tapped, so Halo has no tapped creature to untap: no Citizen.
        with patch.dict(CARDS, R3_PROBES):
            damage, _ = TokenMakerGoldfishTests()._run(
                ["Halo Fountain", "Plains", "Plains", "Plains", "Dryad Arbor", "Zero Trinket", "Zero Trinket"],
                ["Zero Trinket"] * 92, colors=("W", "G"))
        self.assertEqual(damage, [0] * 10)

    def test_halo_fountain_untaps_the_creature_it_pays_with(self):
        # Fix 5. The round-3 Halo game: on turn 5 Dryad Arbor pays Probe G and
        # Halo's cost untaps it: untapped at the end of turn 5.
        arbor = []
        metrics = exporter.metrics_from_board

        def recording(**kwargs):
            arbor.append(next((p.get("tapped") for p in kwargs["permanents"] if p["name"] == "Dryad Arbor"), None))
            return metrics(**kwargs)

        library = ["Zero Trinket"] * 89 + ["Probe G", "Zero Trinket", "Zero Trinket", "Zero Trinket"]
        with patch.dict(CARDS, R3_PROBES), patch.object(exporter, "metrics_from_board", recording):
            TokenMakerGoldfishTests()._run(["Halo Fountain", "Dryad Arbor", "Plains", "Plains"]
                                           + ["Zero Trinket"] * 3, library, colors=("W", "G"))
        # Turn 3 the Arbor entered; turn 4 it paid for Halo and stays tapped
        # (nothing untapped it); turn 5 it paid for Probe G and Halo untapped it.
        self.assertEqual(arbor[2:5], [False, True, False])

    def test_available_mana_counts_a_land_an_end_of_turn_fetch_puts_untapped(self):
        # Fix 9. Probe Untapped Fetcher ({1}; {1}, {T}, sacrifice: a basic
        # land onto the battlefield untapped) is cast on turn 1. Turn 2 a
        # Forest pays its fetch at the end of the turn, and the Forest it finds
        # enters untapped: its {G} is turn 2's third mana.
        by_turn, _ = self._run(["Forest", "Forest", "Probe Untapped Fetcher"] + ["Probe Nine"] * 4,
                               ["Forest"] * 3 + ["Probe Nine"] * 89, ("G",))
        self.assertEqual(self._series(by_turn, "availableMana"), [1, 3, 3, 3, 3, 3])
        self.assertEqual(self._series(by_turn, "lands"), [1, 3, 3, 3, 3, 3])

    def test_the_one_ring_is_tapped_by_its_draw(self):
        # Fix 2. gathering-shadow's draw engine: The One Ring ({4}) on turn
        # 4 draws as it is cast and on turns 5-7 (four activations); each taps
        # it, so Urza could not tap it for {U} those turns. Turn 8 it rests.
        tapped = {}
        by_turn, _ = self._run(["The One Ring"] + ["Island"] * 4 + ["Probe Nine"] * 2, ["Probe Nine"] * 92,
                               ("U",), deck_id="gathering-shadow",
                               spy=lambda turn, permanents: tapped.update({turn: next(
                                   (p.get("tapped") for p in permanents if p["name"] == "The One Ring"), None)}))
        self.assertEqual([tapped[t] for t in range(4, 9)], [True, True, True, True, False])


class ManaRoundFourUnitTests(unittest.TestCase):
    """Review round 4 (2026-11-20): Urza's grant, Reflecting Pool, grants to
    lands, records kept for the turn, the reserve, and the payment search;
    CARDS, R3_PROBES and R4_PROBES."""

    ONE = PAY_ONE

    @staticmethod
    def context(names, colours, deck_data=None, deck_id="synthetic-r4"):
        return exporter.build_goldfish_context(names, deck_data or {"decklist": []},
                                               ManaRoundFourGoldfishTests.cards(), "Probe Commander",
                                               list(colours), deck_id)

    def test_urza_grants_no_blue_to_a_line_member_an_artifact_creature_or_a_tapped_artifact(self):
        # Fix 2. Urza, Zero Trinket, Probe Scepter (a combo line names it),
        # Nevinyrral's Disk (enters tapped), Probe Golem (an artifact
        # creature) and The One Ring (its draw taps it as it is cast). The
        # turn they enter: Urza's {U} and the Trinket's only. Next turn, all
        # untapped: the Disk and the Ring too, never the Scepter or the Golem.
        names = ["Urza, Lord High Artificer", "Zero Trinket", "Probe Scepter", "Nevinyrral's Disk", "Probe Golem",
                 "The One Ring"]
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe line", "kind": "combo", "pieces": ["Probe Scepter", "Probe Finisher"],
             "cards": ["Probe Scepter", "Probe Finisher"], "description": ""}]}
        context = self.context(names + ["Probe Finisher"], ["U"], deck_data)
        profiles = context["profiles"]
        permanents, lands = [], []
        for name in names:
            exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]), [], [],
                                          permanents, lands, profiles, ["U"])
        self.assertEqual(sorted(a.source["name"] for a in exporter.board_mana(permanents, 1, profiles)),
                         ["Urza, Lord High Artificer", "Zero Trinket"])
        for record in permanents:
            record["tapped"] = False  # the next untap step
        self.assertEqual(sorted(a.source["name"] for a in exporter.board_mana(permanents, 2, profiles)),
                         ["Nevinyrral's Disk", "The One Ring", "Urza, Lord High Artificer", "Zero Trinket"])

    def test_reflecting_pool_reads_what_each_ability_would_make_on_this_board(self):
        # Fix 3. The Mycosynth Gardens' "{1}, {T}: Add one mana of any color"
        # counts before its {1} is netted: Reflecting Pool makes {C} or the
        # commander's colours. Cabal Coffers ("{2}, {T}: Add {B} for each
        # Swamp") could produce black only with a Swamp out.
        context = self.context(["Reflecting Pool", "The Mycosynth Gardens", "Cabal Coffers", "Swamp"], ["B", "R"])
        profiles = context["profiles"]
        permanents, lands = [], []
        exporter.put_land_onto_battlefield("The Mycosynth Gardens", 1, False, permanents, lands, profiles, ["B", "R"])
        pool_land = exporter.put_land_onto_battlefield("Reflecting Pool", 1, False, permanents, lands, profiles,
                                                       ["B", "R"])
        self.assertEqual(mana_letters(exporter.record_atoms(pool_land, permanents, profiles, 2)), ["BRC"])
        permanents, lands = [], []
        coffers = exporter.put_land_onto_battlefield("Cabal Coffers", 1, False, permanents, lands, profiles,
                                                     ["B", "R"])
        self.assertEqual(exporter.land_could_produce(coffers, permanents, profiles, 2), frozenset())
        exporter.put_land_onto_battlefield("Swamp", 1, False, permanents, lands, profiles, ["B", "R"])
        self.assertEqual(exporter.land_could_produce(coffers, permanents, profiles, 2), frozenset("B"))

    def test_a_land_grant_reaches_a_land_with_no_mana_ability(self):
        # Fix 4. Maze of Ith has no mana ability: beside Urborg it makes {B}
        # (tapping it), beside Chromatic Lantern any colour (the commander's:
        # {B} or {G}).
        context = self.context(["Maze of Ith", "Urborg, Tomb of Yawgmoth", "Chromatic Lantern"], ["B", "G"])
        profiles = context["profiles"]
        for grant in ("Urborg, Tomb of Yawgmoth", "Chromatic Lantern"):
            with self.subTest(grant=grant):
                permanents, lands = [], []
                exporter.put_land_onto_battlefield("Maze of Ith", 1, False, permanents, lands, profiles, ["B", "G"])
                if grant == "Chromatic Lantern":
                    exporter.resolve_cast_effects(grant, profiles[grant], 1, exporter.GoldfishManaPool([]), [], [],
                                                  permanents, lands, profiles, ["B", "G"])
                else:
                    exporter.put_land_onto_battlefield(grant, 1, False, permanents, lands, profiles, ["B", "G"])
                maze = [(mana_letters([a]), a.taps) for a in exporter.board_mana(permanents, 2, profiles)
                        if a.source["name"] == "Maze of Ith"]
                self.assertEqual(maze, [(["B"], True)] if grant.startswith("Urborg") else [(["BG"], True)])

    def test_a_record_that_leaves_keeps_its_id_for_the_turn(self):
        # Fix 7. Lotus Petal pays and is sacrificed; with every other reference
        # to it gone, the pool the payment left still holds the record its
        # tapped set names, so no record made later that turn reuses its id.
        context = self.context(["Lotus Petal", "Wastes"], ["C"])
        profiles = context["profiles"]
        permanents, lands = [], []
        exporter.resolve_cast_effects("Lotus Petal", profiles["Lotus Petal"], 1, exporter.GoldfishManaPool([]),
                                      [], [], permanents, lands, profiles, ["C"])
        pool = exporter.GoldfishManaPool(turn=1)
        exporter.refresh_pool(pool, permanents, profiles, 1)
        left = exporter.spend_mana(pool, self.ONE, permanents, lands, profiles)
        self.assertEqual(permanents, [])
        stale = set(left.tapped)
        del pool
        gc.collect()  # the payment search's closures hold the pool's mana in cycles
        self.assertEqual({sid: left.records.get(sid, {}).get("name") for sid in stale},
                         {sid: "Lotus Petal" for sid in stale})
        later = [{"name": f"Probe {i}", "kind": "spell", "manaAtoms": []} for i in range(5000)]
        self.assertEqual([r["name"] for r in later if id(r) in stale], [])

    def test_a_fetch_reserves_its_mana_only_when_it_can_net_a_land(self):
        # Fix 8. Myriad Landscape fetches two basics that share a type: with
        # one Forest in the deck it would only swap itself for it, so its mana
        # is not held back for the fetch; with two it is.
        for forests, reserved in ((1, False), (2, True)):
            with self.subTest(forests=forests):
                profiles = self.context(["Myriad Landscape"] + ["Forest"] * forests, ["G"])["profiles"]
                self.assertEqual(bool(profiles["Myriad Landscape"].get("manaReserve")), reserved)

    def test_the_payment_search_has_no_cap(self):
        # Review round 4: one colourless source and fourteen two-colour ones
        # (all ten pairs of WUBRG, and a second W/U, W/B and W/R). {7} keeping
        # {C}: every payment with the colourless source (the narrowest) comes
        # first; the first one that keeps {C} is past the 600th.
        pairs = ["".join(p) for p in itertools.combinations("WUBRG", 2)] + ["WU", "WB", "WR"]
        atoms = [exporter.tag_atoms([frozenset("C")], {"name": "Wastes"}, 0, taps=True)[0]]
        atoms += [exporter.tag_atoms([frozenset(p)], {"name": f"Dual {i}"}, 0, taps=True)[0]
                  for i, p in enumerate(pairs)]
        got = exporter.GoldfishManaPool(atoms).pay(PayTruth.cost(generic=7), [[PayTruth.cost(C=1)]])
        self.assertIsNotNone(got)
        self.assertEqual((got.total, got.can_cast(PayTruth.cost(C=1))), (7, True))

    def test_interchangeable_mana_taps_the_fewest_permanents(self):
        # {1} keeping {G}: the preferred payment (the Forest, listed first)
        # breaks it; of the {U} that keep it, Urza's (his Construct is tapped,
        # not a permanent the turn reads) is taken before the Island's, which
        # would tap the Island.
        forest, island, urza = {"name": "Forest"}, {"name": "Island"}, {"name": "Urza"}
        atoms = (exporter.tag_atoms([frozenset("G")], forest, 0, taps=True)
                 + exporter.tag_atoms([frozenset("U")], island, 0, taps=True)
                 + exporter.tag_atoms([frozenset("U")], urza, 0, taps=False))
        got = exporter.GoldfishManaPool(atoms).pay(self.ONE, [[PayTruth.cost(G=1)]])
        self.assertEqual((sorted(a.source["name"] for a in got.sources), got.tapping), (["Forest", "Island"], set()))


class ManaRoundFourParserTests(unittest.TestCase):
    """Review round 4 (2026-11-20): land searches read as a whole clause or
    refused, and a cost that gives up five lands. Texts from the local
    Scryfall mirror (2026-11-20) unless made up."""

    REFUSED = [
        ("Slimefoot's Survey", "Sorcery", "Domain — Search your library for up to two land cards that each have a "
         "basic land type, put them onto the battlefield tapped, then shuffle.", "{4}{G}", "its land search"),
        ("Reach the Horizon", "Sorcery", "Search your library for up to two basic land cards and/or Town cards "
         "with different names, put them onto the battlefield tapped, then shuffle.", "{3}{G}", "its land search"),
        ("Gaea's Balance", "Sorcery", "As an additional cost to cast this spell, sacrifice five lands.\nSearch "
         "your library for a land card of each basic land type, put those cards onto the battlefield, then "
         "shuffle.", "{3}{G}", "its land search"),
        ("Genesis Device", "Legendary Artifact", "When Genesis Device enters, search your library for a basic land "
         "card or Planet card, put it onto the battlefield tapped, then shuffle.", "{2}{G}", "its land search"),
        # Made up: a plain search behind a cost of five lands.
        ("Probe Five Land Ramp", "Sorcery", "As an additional cost to cast this spell, sacrifice five lands.\n"
         "Search your library for a basic land card, put it onto the battlefield, then shuffle.", "{1}{G}",
         "the land it gives up"),
    ]

    def test_wordings_no_rule_reads_stop_the_export_with_their_reason(self):
        for name, type_line, text, cost, reason in self.REFUSED:
            with self.subTest(card=name):
                with self.assertRaisesRegex(ValueError, re.escape(reason)):
                    exporter.build_goldfish_profile(name, ManaRoundThreeParserTests.card(type_line, text, cost),
                                                    set(), None, ["R", "G", "W"], "Other")

    def test_two_named_basic_types_are_read_as_two_lands(self):
        # Yasharn: "a basic Forest card and a basic Plains card", to the hand.
        meta = dict(R4_PROBES["Yasharn, Implacable Earth"])
        profile = exporter.build_goldfish_profile("Yasharn, Implacable Earth", meta, set(), None, ["G", "W"], "Other")
        ramp = profile["landRamp"]
        self.assertEqual((ramp["count"], ramp["toHand"], ramp["perType"], ramp["basicOnly"]),
                         (0, 2, ["Forest", "Plains"], True))


R5_PROBES = {
    # The local Scryfall mirror (2026-11-20).
    "Noble's Purse": {"type_line": "Artifact", "mana_cost": "{2}", "cmc": 2.0, "colors": [], "oracle_text": (
        "This artifact enters tapped and with three coin counters on it.\n{T}, Remove a coin counter from this "
        "artifact: Create a Treasure token. (It's an artifact with \"{T}, Sacrifice this token: Add one mana of "
        "any color.\")")},
    "Embodiment of Spring": {"type_line": "Creature — Elemental", "mana_cost": "{U}", "cmc": 1.0, "colors": ["U"],
                             "power": "0", "oracle_text": (
        "{1}{G}, {T}, Sacrifice this creature: Search your library for a basic land card, put it onto the "
        "battlefield tapped, then shuffle.")},
    "Viewpoint Synchronization": {"type_line": "Sorcery", "mana_cost": "{4}{G}", "cmc": 5.0, "colors": ["G"],
                                  "oracle_text": (
        "Freerunning {2}{G} (You may cast this spell for its freerunning cost if you dealt combat damage to a "
        "player this turn with an Assassin or commander.)\nSearch your library for up to three basic land cards "
        "and reveal them. Put two of them onto the battlefield tapped and the other into your hand, then "
        "shuffle.")},
    "Shard Convergence": {"type_line": "Sorcery", "mana_cost": "{3}{G}", "cmc": 4.0, "colors": ["G"],
                          "oracle_text": (
        "Search your library for a Plains card, an Island card, a Swamp card, and a Mountain card. Reveal those "
        "cards, put them into your hand, then shuffle.")},
    "Embermouth Sentinel": {"type_line": "Artifact Creature — Chimera", "mana_cost": "{2}", "cmc": 2.0,
                            "colors": [], "power": "2", "oracle_text": (
        "When this creature enters, you may search your library for a basic land card, reveal it, then shuffle "
        "and put that card on top. If you control a Dragon, put that card onto the battlefield tapped "
        "instead.")},
    "Bojuka Bog": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "colors": [], "oracle_text": (
        "This land enters tapped.\nWhen this land enters, exile target player's graveyard.\n{T}: Add {B}.")},
    "Hour of Promise": {"type_line": "Sorcery", "mana_cost": "{4}{G}", "cmc": 5.0, "colors": ["G"], "oracle_text": (
        "Search your library for up to two land cards, put them onto the battlefield tapped, then shuffle. Then "
        "if you control three or more Deserts, create two 2/2 black Zombie creature tokens.")},
    "Skullclamp": {"type_line": "Artifact — Equipment", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                   "oracle_text": ("Equipped creature gets +1/-1.\nWhenever equipped creature dies, draw two "
                                   "cards.\nEquip {1}")},
    # Made up: a rock that enters tapped with a rider, an Equipment a combo
    # line names (no {T} ability), a land creature Forest, a land that makes
    # {W}{W}, three tutors (an instant-only and two sorcery-only ones by their
    # deck entries, one of them blue), an instant and a sorcery two assembly
    # lines name, and a {U} sorcery with no effect.
    "Probe Purse Rock": {"type_line": "Artifact", "mana_cost": "{2}", "cmc": 2.0, "colors": [], "oracle_text": (
        "This artifact enters tapped and with a charge counter on it.\n{T}: Add {C}.")},
    "Probe Sword": {"type_line": "Artifact — Equipment", "mana_cost": "{3}", "cmc": 3.0, "colors": [],
                    "oracle_text": "Equipped creature gets +2/+2.\nEquip {2}"},
    "Probe Treefolk Land": {"type_line": "Land Creature — Forest Treefolk", "mana_cost": "", "cmc": 0.0,
                            "colors": ["G"], "power": "1", "oracle_text": ""},
    "Probe Plains Pair": {"type_line": "Land", "mana_cost": "", "cmc": 0.0, "colors": [],
                          "oracle_text": "{T}: Add {W}{W}."},
    "Probe Tutor W": {"type_line": "Instant", "mana_cost": "{W}", "cmc": 1.0, "oracle_text": "", "colors": ["W"]},
    "Probe Tutor 1W": {"type_line": "Instant", "mana_cost": "{1}{W}", "cmc": 2.0, "oracle_text": "",
                       "colors": ["W"]},
    "Probe Tutor 1U": {"type_line": "Instant", "mana_cost": "{1}{U}", "cmc": 2.0, "oracle_text": "",
                       "colors": ["U"]},
    "Probe Line Sorcery": {"type_line": "Sorcery", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "", "colors": []},
    "Probe U Drop": {"type_line": "Sorcery", "mana_cost": "{U}", "cmc": 1.0, "oracle_text": "", "colors": ["U"]},
    # The local Scryfall mirror (2026-11-17 snapshot), read 2026-11-21.
    "Sylvan Scrying": {"type_line": "Sorcery", "mana_cost": "{1}{G}", "cmc": 2.0, "colors": ["G"], "oracle_text": (
        "Search your library for a land card, reveal it, put it into your hand, then shuffle.")},
    "Tempt with Discovery": {"type_line": "Sorcery", "mana_cost": "{3}{G}", "cmc": 4.0, "colors": ["G"],
                             "oracle_text": (
        "Tempting offer — Search your library for a land card and put it onto the battlefield. Each opponent "
        "may search their library for a land card and put it onto the battlefield. For each opponent who searches "
        "a library this way, search your library for a land card and put it onto the battlefield. Then each "
        "player who searched a library this way shuffles.")},
    # Made up: Embodiment of Spring's fetch on a creature with vigilance.
    "Probe Vigilant Fetcher": {"type_line": "Creature — Elemental", "mana_cost": "{U}", "cmc": 1.0, "colors": ["U"],
                               "power": "0", "oracle_text": (
        "Vigilance\n{1}{G}, {T}, Sacrifice this creature: Search your library for a basic land card, put it onto "
        "the battlefield tapped, then shuffle.")},
    # Made up: a Pathway whose front face is a Swamp, so a fetch land finds it.
    "Probe Swamp Pathway": {"type_line": "Land — Swamp // Land", "mana_cost": "", "cmc": 0.0, "colors": [],
                            "oracle_text": "({T}: Add {B}.)", "layout": "modal_dfc",
                            "back_face": {"type_line": "Land", "oracle_text": "{T}: Add {W}."}},
}


class ManaRoundFiveGoldfishTests(unittest.TestCase):
    """Review round 5 (2026-11-20) through the goldfish turn loop; CARDS and
    the R3, R4 and R5 probes."""

    _series = staticmethod(ManaModelGoldfishTests._series)

    @staticmethod
    def cards() -> dict:
        return dict(CARDS, **R3_PROBES, **R4_PROBES, **R5_PROBES)

    def assault_game(self, hand):
        """broodfire-hatchery's config with the CombatModifierGoldfishTests
        cards (Atla costs {1}), Ashnod's Altar, Skullclamp and High Market:
        (by_turn, the turns of each hatch)."""
        metadata = CombatModifierGoldfishTests()._metadata()
        commander = CombatModifierGoldfishTests.COMMANDER
        metadata[commander] = dict(metadata[commander], mana_cost="{1}", cmc=1)
        metadata["Ashnod's Altar"] = CastPriorityHoldTests()._hatch_metadata()["Ashnod's Altar"]
        metadata["High Market"] = CARDS["High Market"]
        for name in ("Viridian Crystal",):
            metadata[name] = dict(R4_PROBES[name], name=name)
        metadata["Skullclamp"] = dict(R5_PROBES["Skullclamp"], name="Skullclamp")
        library = list(CombatModifierGoldfishTests.FILLERS)
        decklist = list(hand) + library
        context = exporter.build_goldfish_context(decklist,
                                                  {"decklist": [{"name": n, **FIXTURE_ROLE} for n in decklist]},
                                                  metadata, commander, ["G"], CombatModifierGoldfishTests.DECK_ID)
        hatched = []
        hatch = exporter.hatch_from_library

        def recording(turn, *args, **kwargs):  # an Egg died: one was made
            hatched.append(turn)
            return hatch(turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "hatch_from_library", recording):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn, hatched

    BASE = ["Ruby Crystal", "Ruby Crystal", "Aggravated Assault", "Attacker A"]

    def test_skullclamps_equip_keeps_a_held_assault(self):
        # Item 3. Turn 2: seven mana, two red (two Forests, two Ruby
        # Crystals, three Viridian Crystals). The Egg activation keeps
        # Assault's {3}{R}{R}; Skullclamp's {1} equip would take its last
        # mana, so it waits and Ashnod's Altar eats the Egg; Assault is paid:
        # two combats, 3 damage (Attacker A, then Attacker A and Atla).
        by_turn, hatched = self.assault_game(["Forest", "Forest"] + self.BASE + ["Viridian Crystal"] * 3
                                             + ["Ashnod's Altar", "Skullclamp"])
        self.assertEqual((hatched[:1], by_turn[2]["combat"]), ([2], 3))

    def test_high_markets_tap_keeps_a_held_assault(self):
        # Item 3. High Market the only land; turn 2: its {C}, two red, four
        # green. The Egg activation keeps Assault; High Market's {T} would take
        # the {C} Assault needs, so it sacrifices nothing; Assault is paid:
        # 3 damage, no hatch on turn 2.
        by_turn, hatched = self.assault_game(["High Market"] + self.BASE + ["Viridian Crystal"] * 4)
        self.assertEqual((2 in hatched, by_turn[2]["combat"]), (False, 3))

    def test_an_unaffordable_assault_holds_nothing(self):
        # Item 3. Assault out but no red mana: the Egg activation is made on
        # turn 2 (two Forests) and hatched. Keeping an Assault the pool cannot
        # pay, no Egg would ever be made.
        _, hatched = self.assault_game(["Forest", "Forest", "Aggravated Assault", "Attacker A", "Ashnod's Altar"])
        self.assertEqual(hatched[:1], [2])

    def _two_gate_game(self, hand: list, library: list, roles: dict) -> tuple:
        """Two assembly lines on the hatch engine's deck: Probe Line A1 + B1
        and Probe Line A2 + Probe Line Sorcery, the tutors in ``roles`` (name
        -> tutor_targets) to fill them. Returns (casts by turn, hatch turns,
        assembly turns)."""
        metadata = CastPriorityHoldTests()._hatch_metadata()
        commander = CastPriorityHoldTests.HATCH_COMMANDER
        metadata.update({name: R4_PROBES[name] for name in ("Probe Line A1", "Probe Line B1", "Probe Line A2")})
        metadata.update({name: R5_PROBES[name] for name in ("Probe Tutor W", "Probe Tutor 1W", "Probe Tutor 1U",
                                                           "Probe Plains Pair", "Probe Line Sorcery", "Probe U Drop")})
        metadata["Island"] = CARDS["Island"]
        decklist = hand + library
        deck_data = {"decklist": [dict({"name": n, "primary_role": "tutor", "tutor_targets": roles[n]}
                                       if n in roles else {"name": n, **FIXTURE_ROLE}) for n in decklist]}
        combos = {CastPriorityHoldTests.HATCH_DECK_ID: [
            {"name": "Probe line 1", "pieces": ["Probe Line A1", "Probe Line B1"]},
            {"name": "Probe line 2", "pieces": ["Probe Line A2", "Probe Line Sorcery"]}]}
        with patch.dict(exporter.KEY_COMBOS, combos):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["G"],
                                                      CastPriorityHoldTests.HATCH_DECK_ID)
        casts, hatched = defaultdict(list), []
        resolve, hatch = exporter.resolve_cast_effects, exporter.hatch_from_library

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return resolve(name, profile, turn, *args, **kwargs)

        def recording_hatch(turn, *args, **kwargs):
            hatched.append(turn)
            return hatch(turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve), \
                patch.object(exporter, "hatch_from_library", recording_hatch):
            _, assembly = exporter.simulate_goldfish_game(decklist, context, 6)
        return casts, hatched, assembly

    def test_each_gate_is_kept_with_the_activation_by_its_own_colours(self):
        # Item 4. Two assembly lines: Probe Tutor W ({W}, instants only) can
        # fill the first, Probe Tutor 1W ({1}{W}, sorceries only) the second.
        # No white until Probe Plains Pair ({W}{W}) on turn 4: five mana
        # (three Forests and {W}{W}), the Egg activation ({2}) held: the
        # gates are kept as {2}{W} and {3}{W}. Two Drop 0 ({2}) would leave
        # three, which keeps the first but not the second: it waits; the Egg
        # is made and hatched, and both lines are assembled on turn 4.
        hand = ["Forest"] * 3 + ["Probe Plains Pair", "Ashnod's Altar", "Two Drop 0", "Probe Line A1",
                                 "Probe Line A2", "Probe Tutor W", "Probe Tutor 1W"]
        library = (["Probe Line B1", "Probe Line Sorcery"] + ["Forest"] * 6 + [f"Bear {i}" for i in range(20)])
        casts, hatched, assembly = self._two_gate_game(
            hand, library, {"Probe Tutor W": ["instant"], "Probe Tutor 1W": ["sorcery"]})
        self.assertNotIn("Two Drop 0", casts[4])
        self.assertIn(4, hatched)
        self.assertEqual(assembly, [4, 4])

    def test_each_gate_keeps_its_own_coloured_pips(self):
        # Review round 6, item c. The first line's tutor is Probe Tutor W
        # ({W}, instants only), the second's Probe Tutor 1U ({1}{U},
        # sorceries only). Lands: Forest, Forest, Probe Plains Pair ({W}{W}),
        # Island (the only blue source) on turns 1-4; Probe Tutor W is drawn
        # on turn 4, so no gate is reachable before. Turn 4: five mana (G, G,
        # W, W, U), the Egg activation ({2}) held: the gates are kept as
        # {2}{W} and {3}{U}. Probe U Drop ({U}) would take the only blue: it
        # waits (the second gate read with the first gate's pips, {3}{W},
        # would let it be cast); the Egg is made and hatched, both lines are
        # assembled on turn 4, and the U Drop is cast on turn 5.
        hand = ["Forest"] * 2 + ["Probe Plains Pair", "Island", "Ashnod's Altar", "Probe U Drop", "Probe Line A1",
                                 "Probe Line A2", "Probe Tutor 1U"]
        # Draws and hatches take the library's top: turn 1 draws a Bear, turns
        # 2 and 3 each draw a Bear and hatch one, so Probe Tutor W is turn 4's
        # draw.
        library = (["Probe Line B1", "Probe Line Sorcery"] + ["Forest"] * 6 + [f"Bear {i}" for i in range(15)]
                   + ["Probe Tutor W"] + [f"Bear {i}" for i in range(15, 20)])
        casts, hatched, assembly = self._two_gate_game(
            hand, library, {"Probe Tutor W": ["instant"], "Probe Tutor 1U": ["sorcery"]})
        self.assertEqual(("Probe U Drop" in casts[4], "Probe U Drop" in casts[5]), (False, True))
        self.assertIn(4, hatched)
        self.assertEqual(assembly, [4, 4])

    def _run(self, hand, library, colors):
        decklist = hand + library
        context = exporter.build_goldfish_context(decklist, {"decklist": []}, self.cards(), "The Ur-Dragon",
                                                  list(colors), "synthetic-mana")
        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(list(library), list(hand))):
            return exporter.simulate_goldfish_game(decklist, context, 6)

    def test_a_creatures_own_tap_ability_waits_out_the_turn_it_enters(self):
        # Item 6 (round 5) and item d (round 6). Island, Forest, Forest on
        # turns 1-3; turn 3 draws the creature and casts it with the Island,
        # leaving the two Forests. Embodiment of Spring's fetch ({1}{G}, {T})
        # is summoning sick on turn 3 (three lands); on turn 4 the three lands
        # pay it, so it stays out of combat and fetches a Forest (four).
        # Sakura-Tribe Elder's (no {T}) is used on turn 3 (four). No land is
        # drawn after turn 3.
        for creature, lands in (("Embodiment of Spring", [1, 2, 3, 4]), ("Sakura-Tribe Elder", [1, 2, 4, 4])):
            with self.subTest(creature=creature):
                library = ["Forest"] * 3 + ["Probe Nine"] * 87 + [creature, "Probe Nine", "Probe Nine"]
                by_turn, _ = self._run(["Island", "Forest", "Forest"] + ["Probe Nine"] * 4, library, ("G", "U"))
                self.assertEqual(self._series(by_turn, "lands", 4), lands)

    # A fetch creature stays home only when the end of the turn will activate
    # its fetch (X fix round 1, item 6). Each case is (combat, lands) on turn
    # 4 or turn 2: the creature's combat is 1 (mana value 1, no keyword).
    def test_a_fetch_creature_whose_fetch_the_lands_cannot_pay_attacks(self):
        # Three Islands: Embodiment of Spring is cast on turn 3; on turn 4 no
        # green pays {1}{G}, so it attacks and nothing is fetched.
        library = ["Forest"] * 3 + ["Probe Nine"] * 87 + ["Embodiment of Spring", "Probe Nine", "Probe Nine"]
        by_turn, _ = self._run(["Island"] * 3 + ["Probe Nine"] * 4, library, ("G", "U"))
        self.assertEqual((by_turn[4]["combat"], by_turn[4]["lands"]), (1, 3))

    def test_one_shot_mana_does_not_keep_a_fetch_creature_home(self):
        # Turn 1: Forest; a Lotus Petal pays Embodiment of Spring's {U}. Turn
        # 2 draws a second Petal: Forest and Petal would pay {1}{G} now, but
        # the end of the turn pays from lasting mana (the Forest alone), so
        # Embodiment attacks.
        library = ["Forest"] * 3 + ["Probe Nine"] * 87 + ["Lotus Petal", "Probe Nine"]
        by_turn, _ = self._run(["Forest", "Lotus Petal", "Embodiment of Spring"] + ["Probe Nine"] * 4, library,
                               ("G", "U"))
        self.assertEqual((by_turn[2]["combat"], by_turn[2]["lands"]), (1, 1))

    def test_a_vigilant_fetch_creature_attacks_and_fetches(self):
        # Probe Vigilant Fetcher (Embodiment of Spring's fetch with
        # vigilance), cast on turn 3 with the Island: on turn 4 it attacks
        # untapped, then the Forests pay its fetch.
        library = ["Forest"] * 3 + ["Probe Nine"] * 87 + ["Probe Vigilant Fetcher", "Probe Nine", "Probe Nine"]
        by_turn, _ = self._run(["Island", "Forest", "Forest"] + ["Probe Nine"] * 4, library, ("G", "U"))
        self.assertEqual((by_turn[4]["combat"], by_turn[4]["lands"]), (1, 4))

    def test_a_fetch_creature_attacks_when_a_held_gate_needs_the_mana(self):
        # Island, Forest, Forest; Embodiment of Spring cast on turn 3. Turn 4
        # draws Probe Gate Instant ({2}), the one piece of a combo line: the
        # three lands pay the gate or the {1}{G} fetch, not both, so the
        # gate's mana is held, Embodiment attacks, and the gate fires.
        hand = ["Island", "Forest", "Forest"] + ["Probe Nine"] * 4
        library = ["Forest"] * 3 + ["Probe Nine"] * 86 + ["Probe Gate Instant", "Embodiment of Spring",
                                                           "Probe Nine", "Probe Nine"]
        decklist = hand + library
        cards = dict(self.cards(), **{"Probe Gate Instant": {
            "type_line": "Instant", "mana_cost": "{2}", "cmc": 2.0, "oracle_text": "", "colors": []}})
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe gate", "kind": "combo", "pieces": ["Probe Gate Instant"]}]}
        context = exporter.build_goldfish_context(decklist, deck_data, cards, "The Ur-Dragon", ["G", "U"],
                                                  "synthetic-mana")
        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(list(library), list(hand))):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual((by_turn[3]["comboLethal"], by_turn[4]["comboLethal"], by_turn[4]["combat"],
                          by_turn[4]["lands"]), (0, 1, 1, 3))

    def test_a_mana_creature_the_fetch_needs_stays_home_with_the_fetcher(self):
        # Turn 1: Island; a Lotus Petal pays Llanowar Elves' {G}, the Island
        # Embodiment of Spring's {U}. Turn 2, no land: the Island and the
        # Elves pay {1}{G}, so Embodiment stays home; the Elves would take
        # the only lasting green to combat, so they stay home too, and the
        # fetch finds a Forest (two lands, no combat). A second Lotus Petal
        # drawn on turn 2 changes nothing: its one-shot mana is not what the
        # end of the turn pays the fetch with.
        for drawn in ("Probe Nine", "Lotus Petal"):
            with self.subTest(drawn=drawn):
                library = ["Forest"] * 3 + ["Probe Nine"] * 87 + [drawn, "Probe Nine"]
                by_turn, _ = self._run(["Island", "Lotus Petal", "Llanowar Elves", "Embodiment of Spring"]
                                       + ["Probe Nine"] * 3, library, ("G", "U"))
                self.assertEqual((by_turn[2]["combat"], by_turn[2]["lands"]), (0, 2))


class ManaRoundFiveUnitTests(unittest.TestCase):
    """Review round 5 (2026-11-20): entering tapped with a rider, Urza and
    line members, land searches (library faces, entry costs, the land chosen);
    CARDS and the R3, R4 and R5 probes."""

    @staticmethod
    def context(names, colours, deck_data=None):
        return exporter.build_goldfish_context(names, deck_data or {"decklist": []},
                                               ManaRoundFiveGoldfishTests.cards(), "Probe Commander",
                                               list(colours), "synthetic-r5")

    def test_entering_tapped_with_a_rider_is_entering_tapped(self):
        # Item 5. Noble's Purse ("enters tapped and with three coin
        # counters"): tapped as it enters, so Urza's grant passes it by; Probe
        # Purse Rock (the same rider, {T}: Add {C}) makes its mana from the
        # next turn.
        context = self.context(["Urza, Lord High Artificer", "Noble's Purse", "Probe Purse Rock"], ["U"])
        profiles = context["profiles"]
        self.assertEqual((profiles["Noble's Purse"]["entersTapped"], profiles["Probe Purse Rock"]["entersTapped"],
                          profiles["Probe Purse Rock"]["manaSourceDelay"]), (True, True, 1))
        permanents = []
        for name in ("Urza, Lord High Artificer", "Noble's Purse"):
            exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]), [], [],
                                          permanents, [], profiles, ["U"])
        self.assertEqual([a.source["name"] for a in exporter.board_mana(permanents, 1, profiles)],
                         ["Urza, Lord High Artificer"])

    def test_urza_taps_a_line_member_its_line_does_not_need_untapped(self):
        # Item 10. A combo line names Probe Scepter ({2}, {T}: an ability of
        # its own with {T}) and Probe Sword (an Equipment, no {T} ability):
        # Urza never taps the Scepter for {U}; the Sword he does.
        deck_data = {"decklist": [], "winConditions": [
            {"title": "Probe line", "kind": "combo", "pieces": ["Probe Scepter", "Probe Sword", "Probe Finisher"],
             "cards": ["Probe Scepter", "Probe Sword", "Probe Finisher"], "description": ""}]}
        names = ["Urza, Lord High Artificer", "Probe Scepter", "Probe Sword"]
        profiles = self.context(names + ["Probe Finisher"], ["U"], deck_data)["profiles"]
        permanents = []
        for name in names:
            exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool([]), [], [],
                                          permanents, [], profiles, ["U"])
        self.assertEqual(sorted(a.source["name"] for a in exporter.board_mana(permanents, 1, profiles)),
                         ["Probe Sword", "Urza, Lord High Artificer"])

    def test_a_search_reads_a_card_as_it_is_in_the_library(self):
        # Item 8. "Search your library for a land card": Hagra Mauling // Hagra
        # Broodpit is an instant in the library, so Bojuka Bog is found.
        profiles = self.context(["Hagra Mauling // Hagra Broodpit", "Bojuka Bog"], ["B", "G"])["profiles"]
        search = {"count": 1, "toHand": 0, "basicOnly": False, "allowedSubtypes": set(), "perType": [],
                  "sharedType": False, "entersTapped": False}
        found = exporter.select_ramp_targets(["Hagra Mauling // Hagra Broodpit", "Bojuka Bog"], profiles,
                                             ["B", "G"], [], [], search, 1, to_hand=False)
        self.assertEqual(found, ["Bojuka Bog"])

    def test_a_searched_land_pays_its_own_entry_cost(self):
        # Item 9. Five Forests out; Hour of Promise finds a Forest and Simic
        # Growth Chamber, which returns a land to the hand as it enters: six
        # lands on the battlefield and one in the hand.
        names = ["Hour of Promise", "Forest", "Simic Growth Chamber"]
        profiles = self.context(names, ["G", "U"])["profiles"]
        permanents, lands, hand = [], [], []
        for _ in range(5):
            exporter.put_land_onto_battlefield("Forest", 1, False, permanents, lands, profiles, ["G", "U"])
        pool = exporter.GoldfishManaPool(turn=2)
        exporter.refresh_pool(pool, permanents, profiles, 2)
        exporter.resolve_cast_effects("Hour of Promise", profiles["Hour of Promise"], 2, pool,
                                      ["Forest", "Simic Growth Chamber"], hand, permanents, lands, profiles,
                                      ["G", "U"])
        self.assertEqual((sum(1 for p in permanents if p["kind"] == "land"), hand), (6, ["Forest"]))

    # Searched lands (mana-model review round 6, X fix round 1). Tempt with
    # Discovery puts one land card onto the battlefield untapped (the
    # opponents' offer is not modelled); Sylvan Scrying puts one into the
    # hand; Hour of Promise puts lands in tapped.
    def search_game(self, names, colours, lands_out=()):
        """(profiles, permanents, battlefield lands) with ``lands_out`` played."""
        profiles = self.context(list(names) + ["Tempt with Discovery", "Sylvan Scrying", "Hour of Promise"],
                                colours)["profiles"]
        permanents, lands = [], []
        for land in lands_out:
            exporter.put_land_onto_battlefield(land, 1, False, permanents, lands, profiles, list(colours))
        return profiles, permanents, lands

    def test_a_land_a_search_puts_onto_the_battlefield_enters_front_face_up(self):
        # A Plains out, commander W and B: played, Brightclimb Pathway would
        # enter as its back face ({B}, the missing colour); Tempt with
        # Discovery puts it onto the battlefield front face up, {W}.
        profiles, permanents, lands = self.search_game(["Brightclimb Pathway", "Plains"], ["W", "B"], ["Plains"])
        exporter.fetch_lands(profiles["Tempt with Discovery"]["landRamp"], 1, 2, exporter.GoldfishManaPool(turn=2),
                             ["Brightclimb Pathway"], [], permanents, lands, profiles, ["W", "B"])
        self.assertEqual((permanents[-1]["name"], mana_letters(permanents[-1]["manaAtoms"])),
                         ("Brightclimb Pathway", ["W"]))

    def test_a_searched_snarl_reveals_from_the_hand(self):
        # Shineshadow Snarl enters untapped when the hand holds a Plains or
        # Swamp card: a Swamp in hand, untapped; an Island, tapped.
        for hand, tapped in ((["Swamp"], False), (["Island"], True)):
            with self.subTest(hand=hand):
                profiles, permanents, lands = self.search_game(["Shineshadow Snarl", "Swamp", "Island"], ["W", "B"])
                exporter.fetch_lands(profiles["Tempt with Discovery"]["landRamp"], 1, 2,
                                     exporter.GoldfishManaPool(turn=2), ["Shineshadow Snarl"], list(hand),
                                     permanents, lands, profiles, ["W", "B"])
                self.assertEqual((permanents[-1]["name"], permanents[-1]["tapped"]), ("Shineshadow Snarl", tapped))

    def test_a_search_onto_the_battlefield_ranks_a_land_as_it_will_enter(self):
        # Tempt with Discovery, commander W and B, a Plains out. Wastes or
        # Shineshadow Snarl: with a Swamp in hand the Snarl enters untapped
        # and adds B, so it is found; with nothing to reveal it would enter
        # tapped, so the untapped Wastes is. Swamp or Brightclimb Pathway:
        # put onto the battlefield, the Pathway is its front face {W}, which
        # the Plains already makes, so the Swamp, which adds B, is found.
        names = ["Wastes", "Shineshadow Snarl", "Swamp", "Brightclimb Pathway", "Plains"]
        for library, hand, found in ((["Wastes", "Shineshadow Snarl"], ["Swamp"], "Shineshadow Snarl"),
                                     (["Wastes", "Shineshadow Snarl"], [], "Wastes"),
                                     (["Swamp", "Brightclimb Pathway"], [], "Swamp")):
            with self.subTest(library=library, hand=hand):
                profiles, permanents, lands = self.search_game(names, ["W", "B"], ["Plains"])
                exporter.fetch_lands(profiles["Tempt with Discovery"]["landRamp"], 1, 2,
                                     exporter.GoldfishManaPool(turn=2), list(library), list(hand), permanents,
                                     lands, profiles, ["W", "B"])
                self.assertEqual(permanents[-1]["name"], found)

    def test_a_search_into_the_hand_ranks_a_pathway_by_either_face(self):
        # Sylvan Scrying, commander W and B, a Plains out; Swamp or
        # Brightclimb Pathway. The land goes to the hand and is played later,
        # when the Pathway can enter as its {B} face: it adds B and makes both
        # commander colours, so it is found over the Swamp.
        profiles, permanents, lands = self.search_game(["Swamp", "Brightclimb Pathway", "Plains"], ["W", "B"],
                                                       ["Plains"])
        hand = []
        exporter.resolve_cast_effects("Sylvan Scrying", profiles["Sylvan Scrying"], 2,
                                      exporter.GoldfishManaPool(turn=2), ["Swamp", "Brightclimb Pathway"], hand,
                                      permanents, lands, profiles, ["W", "B"])
        self.assertEqual(hand, ["Brightclimb Pathway"])

    def test_a_search_that_puts_lands_in_tapped_ranks_them_as_tapped(self):
        # Hour of Promise (lands put in tapped), one land, commander B and G,
        # a Forest out; Wastes (untapped by its own text) or Bojuka Bog
        # (tapped by its own, {B}). Both enter tapped, so the Bog, which adds
        # the missing B, is found.
        profiles, permanents, lands = self.search_game(["Wastes", "Bojuka Bog", "Forest"], ["B", "G"], ["Forest"])
        exporter.fetch_lands(profiles["Hour of Promise"]["landRamp"], 1, 2, exporter.GoldfishManaPool(turn=2),
                             ["Wastes", "Bojuka Bog"], [], permanents, lands, profiles, ["B", "G"])
        self.assertEqual((permanents[-1]["name"], permanents[-1]["tapped"]), ("Bojuka Bog", True))

    def test_a_fetch_land_puts_a_pathway_onto_the_battlefield_front_face_up(self):
        # Polluted Delta finds Probe Swamp Pathway (a Swamp // Land Pathway:
        # {B} // {W}); commander W and B, a Swamp out. Played, it would enter
        # as its {W} face, the missing colour; found by the crack it enters
        # front face up, {B}, and the land drop scores the Delta by that face.
        profiles, permanents, lands = self.search_game(["Polluted Delta", "Probe Swamp Pathway", "Swamp"],
                                                       ["W", "B"], ["Swamp"])
        score = exporter.land_play_score("Polluted Delta", ["Polluted Delta"], profiles, lands, permanents,
                                         ["W", "B"], ["Probe Swamp Pathway"])
        # (usable this turn, new commander colours, commander colours, colours)
        self.assertEqual(score[:4], (10, 0, 1, 1))
        record = exporter.crack_fetch_land("Polluted Delta", 1, ["Probe Swamp Pathway"], [], permanents, lands,
                                           profiles, ["W", "B"])
        self.assertEqual((record["name"], mana_letters(record["manaAtoms"])), ("Probe Swamp Pathway", ["B"]))

    def test_a_search_chooses_a_land_usable_this_turn_as_a_land_drop_does(self):
        # Item 9. Nature's Lore (a Forest card, onto the battlefield
        # untapped): a plain Forest, not Probe Treefolk Land (a land creature:
        # summoning sick), whose name would win the tie.
        profiles = self.context(["Nature's Lore", "Forest", "Probe Treefolk Land"], ["G"])["profiles"]
        found = exporter.select_ramp_targets(["Probe Treefolk Land", "Forest"], profiles, ["G"], [], [],
                                             profiles["Nature's Lore"]["landRamp"], 1, to_hand=False)
        self.assertEqual(found, ["Forest"])


class ManaRoundFiveParserTests(unittest.TestCase):
    """Review round 5 (2026-11-20): every destination of a land search read,
    or the search refused. Texts from the local Scryfall mirror (2026-11-20)."""

    def test_a_split_between_the_battlefield_and_the_hand_is_read(self):
        profile = exporter.build_goldfish_profile("Viewpoint Synchronization",
                                                  R5_PROBES["Viewpoint Synchronization"], set(), None, ["G"], "Other")
        ramp = profile["landRamp"]
        self.assertEqual((ramp["count"], ramp["toHand"], ramp["entersTapped"]), (2, 1, True))

    def test_a_list_of_cards_and_a_later_instead_are_refused(self):
        # And a split between the battlefield and the hand in other words
        # (made up: the land put untapped).
        split = {"type_line": "Sorcery", "mana_cost": "{2}{G}", "cmc": 3.0, "colors": ["G"], "oracle_text": (
            "Search your library for up to two basic land cards, put one onto the battlefield and the other into "
            "your hand, then shuffle.")}
        for name, meta in (("Shard Convergence", R5_PROBES["Shard Convergence"]),
                           ("Embermouth Sentinel", R5_PROBES["Embermouth Sentinel"]), ("Probe Split Search", split)):
            with self.subTest(card=name):
                with self.assertRaisesRegex(ValueError, re.escape("its land search")):
                    exporter.build_goldfish_profile(name, meta, set(), None, ["G"], "Other")


class ManaRoundTwoParserTests(unittest.TestCase):
    """Review round 2 (2026-11-20): wordings the parser refuses rather than
    guess, and the readings that replaced a guess. Texts from the local
    Scryfall mirror (2026-11-20)."""

    REFUSED = [
        ("Harrow", "Instant", "As an additional cost to cast this spell, sacrifice a land.\nSearch your "
         "library for up to two basic land cards, put them onto the battlefield, then shuffle."),
        ("Roiling Regrowth", "Instant", "Sacrifice a land. Search your library for up to two basic land "
         "cards, put them onto the battlefield tapped, then shuffle."),
        ("Crop Rotation", "Instant", "As an additional cost to cast this spell, sacrifice a land.\nSearch "
         "your library for a land card, put that card onto the battlefield, then shuffle."),
        ("Mox Diamond", "Artifact", "If this artifact would enter, you may discard a land card instead. If "
         "you do, put this artifact onto the battlefield. If you don't, put it into its owner's "
         "graveyard.\n{T}: Add one mana of any color."),
        ("Coral Atoll", "Land", "This land enters tapped.\nWhen this land enters, sacrifice it unless you "
         "return an untapped Island you control to its owner's hand.\n{T}: Add {C}{U}."),
        ("Dormant Volcano", "Land", "This land enters tapped.\nWhen this land enters, sacrifice it unless "
         "you return an untapped Mountain you control to its owner's hand.\n{T}: Add {C}{R}."),
        ("Brokers Hideout", "Land", "When this land enters, sacrifice it. When you do, search your library "
         "for a basic Forest, Plains, or Island card, put it onto the battlefield tapped, then shuffle "
         "and you gain 1 life."),
        ("Grasslands", "Land", "This land enters tapped.\n{T}, Sacrifice this land: Search your library "
         "for a Forest or Plains card, put it onto the battlefield, then shuffle."),
        ("Multiversal Passage", "Land", "As this land enters, choose a basic land type. Then you may pay 2 "
         "life. If you don't, it enters tapped.\nThis land is the chosen type."),
        ("Thran Portal", "Land — Gate", "This land enters tapped unless you control two or fewer other "
         "lands.\nAs this land enters, choose a basic land type.\nThis land is the chosen type in addition "
         "to its other types.\nMana abilities of this land cost an additional 1 life to activate."),
        ("Vesuva", "Land", "You may have this land enter tapped as a copy of any land on the battlefield."),
        ("Prismatic Omen", "Enchantment", "Lands you control are every basic land type in addition to their "
         "other types."),
        ("Dryad of the Ilysian Grove", "Enchantment Creature — Nymph Dryad", "You may play an additional "
         "land on each of your turns.\nLands you control are every basic land type in addition to their "
         "other types."),
        ("Crystal Vein", "Land", "{T}: Add {C}.\n{T}, Sacrifice this land: Add {C}{C}."),
        ("Rose, Cutthroat Raider", "Legendary Artifact Creature — Robot", "First strike\nRaid — At end of "
         "combat on your turn, if you attacked this turn, create a Junk token for each opponent you "
         "attacked.\nWhenever you sacrifice a Junk, add {R}."),
        ("Resonating Lute", "Artifact", "Lands you control have \"{T}: Add two mana of any one color. Spend "
         "this mana only to cast instant and sorcery spells.\"\n{T}: Draw a card. Activate only if you "
         "have seven or more cards in your hand."),
        ("Probe Exhaust Rock", "Artifact", "Exhaust — {T}: Add {C}{C}{C}."),
        # A grant to every land of anything but "{T}: Add" one mana.
        ("Probe Double Grant", "Artifact", "Lands you control have \"{T}: Add {C}{C}.\""),
        ("Probe Restricted Grant", "Artifact", "Lands you control have \"{T}: Add one mana of any color. "
         "Spend this mana only to cast creature spells.\""),
        ("Probe Conditional Grant", "Artifact", "Lands you control have \"{T}: Add {G}.\" as long as you "
         "control a Forest."),
        ("Probe Costed Grant", "Artifact", "Lands you control have \"{1}, {T}: Add {G}.\""),
        # R4 refusal paths.
        ("Probe Search Lead", "Creature — Elf", "When this creature enters, if you control a Forest, search "
         "your library for a basic land card, put it onto the battlefield tapped, then shuffle."),
        ("Probe Entry Rule", "Land", "This land enters tapped unless you control a Dragon.\n{T}: Add {R}."),
        ("Probe Land Search", "Land", "{T}, Sacrifice this land: If you control a Forest, search your "
         "library for a basic land card, put it onto the battlefield, then shuffle."),
        ("Probe Lands Taken", "Land", "When this land enters, sacrifice a Forest.\n{T}: Add {G}{G}."),
    ]

    @staticmethod
    def meta(type_line, text, colors=()):
        return {"type_line": type_line, "oracle_text": text, "colors": list(colors),
                "mana_cost": "" if "Land" in type_line.split(" // ")[0] else "{0}",
                "cmc": 0, "power": "1"}

    # The reason each refusal names (review round 4: the refusal, not only
    # that it raised).
    REASONS = {'Harrow': 'the land it gives up', 'Roiling Regrowth': 'the land it gives up', 'Crop Rotation': 'the land it gives up', 'Mox Diamond': 'gives up a land', 'Coral Atoll': 'lands taken as it enters', 'Dormant Volcano': 'lands taken as it enters', 'Brokers Hideout': 'lands taken as it enters', 'Grasslands': "a fetch land's own entry rule", 'Multiversal Passage': 'a type or copy chosen as it enters', 'Thran Portal': 'a type or copy chosen as it enters', 'Vesuva': 'a type or copy chosen as it enters', 'Prismatic Omen': 'Lands you control are every basic land type', 'Dryad of the Ilysian Grove': 'Lands you control are every basic land type', 'Crystal Vein': 'lasting mana or sacrificing it for more', 'Rose, Cutthroat Raider': 'Whenever you sacrifice a Junk, add {R}.', 'Resonating Lute': '{T}: Add two mana of any one color. Spend this mana only', 'Probe Exhaust Rock': 'Exhaust — {T}: Add {C}{C}{C}.', 'Probe Double Grant': '{T}: Add {C}{C}.', 'Probe Restricted Grant': 'Spend this mana only to cast creature spells.', 'Probe Conditional Grant': '{T}: Add {G}.', 'Probe Costed Grant': '{1}, {T}: Add {G}.', 'Probe Search Lead': 'its land search', 'Probe Entry Rule': 'how it enters', 'Probe Land Search': "'search'", 'Probe Lands Taken': 'lands taken as it enters'}

    def test_wordings_no_rule_reads_stop_the_export(self):
        self.assertEqual(sorted(self.REASONS), sorted(name for name, _, _ in self.REFUSED))
        for name, type_line, text in self.REFUSED:
            with self.subTest(card=name):
                with self.assertRaisesRegex(ValueError, re.escape(self.REASONS[name])):
                    exporter.build_goldfish_profile(name, self.meta(type_line, text), set(), None, ["R", "G", "W"],
                                                    "Other")

    def test_an_opponent_condition_inside_an_ability_is_a_floor(self):
        profile = exporter.build_goldfish_profile(
            "Probe Opponent Rock", self.meta("Artifact", "{T}: If an opponent controls more lands than you, "
                                             "add {C}{C}."), set(), None, ["G"], "Other")
        self.assertEqual((profile["manaAtoms"], [v for _, v in profile["manaVerdicts"]]),
                         ([], ["condition floor"]))

    def test_an_unknown_land_entry_rule_raises(self):
        with self.assertRaises(ValueError):
            exporter.land_enters_tapped(("probe",), [], [], {}, [])

    def test_readings_that_replaced_a_guess(self):
        # "Two mana in any combination of colors": two mana, each the
        # commander's colours (as "one mana of any color").
        model = exporter.card_mana_model("Probe Combination", self.meta(
            "Artifact", "{T}: Add two mana in any combination of colors."), ["B", "G"])
        self.assertEqual(mana_letters(model["manaAtoms"]), ["BG", "BG"])
        model = exporter.card_mana_model("Probe Named Combination", self.meta(
            "Artifact", "{T}: Add two mana in any combination of {R} and/or {G}."), ["B", "G"])
        self.assertEqual(mana_letters(model["manaAtoms"]), ["RG", "RG"])
        # Nissa's Pilgrimage: one Forest onto the battlefield tapped, the
        # other to the hand (spell mastery's third is a floor).
        ramp = exporter.parse_land_ramp_profile(self.meta(
            "Sorcery", "Search your library for up to two basic Forest cards, reveal those cards, and put "
            "one onto the battlefield tapped and the rest into your hand. Then shuffle.\nSpell mastery — "
            "If there are two or more instant and/or sorcery cards in your graveyard, search your library "
            "for up to three basic Forest cards instead of two."))
        self.assertEqual((ramp["count"], ramp["toHand"], ramp["entersTapped"]), (1, 1, True))
        # Harbinger of the Seas: its type-setting is a named floor, not
        # refused and not applied.
        profile = exporter.build_goldfish_profile("Harbinger of the Seas", self.meta(
            "Creature — Merfolk Wizard", "Nonbasic lands are Islands."), set(), None, ["U"], "Other")
        self.assertEqual([v for _, v in profile["manaVerdicts"]], ["land types set, not applied"])
        # A count creature's {T} is recorded: it does not attack when tapped.
        self.assertTrue(exporter.card_mana_model("Elvish Archdruid", CARDS["Elvish Archdruid"],
                                                 ["G"])["manaTapsSelf"])


class ManaRoundThreeParserTests(unittest.TestCase):
    """Review round 3 (2026-11-20): more wordings the parser refuses, and
    readings that replaced a refusal. Texts from the local Scryfall mirror
    (2026-11-20)."""

    meta = staticmethod(ManaRoundTwoParserTests.meta)

    REFUSED = [
        # No mana cost: suspend (read as free it would be cast at once).
        ("Ancestral Vision", "Sorcery", "Suspend 4—{U} (Rather than cast this card from your hand, pay {U} "
         "and exile it with four time counters on it.)\nTarget player draws three cards.", ""),
        # A land's own mandatory self-sacrifice trigger.
        ("City of Traitors", "Land", "When you play another land, sacrifice this land.\n{T}: Add {C}{C}.", ""),
        # Land searches whose count or filter no rule places.
        ("Boundless Realms", "Sorcery", "Search your library for up to X basic land cards, where X is the "
         "number of lands you control, put them onto the battlefield tapped, then shuffle.", "{6}{G}"),
        ("Probe Four Lands", "Sorcery", "Search your library for four basic land cards, put them onto the "
         "battlefield tapped, then shuffle.", "{4}"),
        ("Scapeshift", "Sorcery", "Sacrifice any number of lands. Search your library for up to that many land "
         "cards, put them onto the battlefield tapped, then shuffle.", "{2}{G}{G}"),
        ("Into the North", "Sorcery", "Search your library for a snow land card, put it onto the battlefield "
         "tapped, then shuffle.", "{1}{G}"),
        # A land search behind a cost that keeps the land.
        ("Thawing Glaciers", "Land", "This land enters tapped.\n{1}, {T}: Search your library for a basic land "
         "card, put that card onto the battlefield tapped, then shuffle. Return this land to its owner's hand "
         "at the beginning of the next cleanup step.", ""),
        # "Lands you control are the chosen type".
        ("Realmwright", "Creature — Vedalken Wizard", "As this creature enters, choose a basic land type.\n"
         "Lands you control are the chosen type in addition to their other types.", "{U}"),
        # Setting nonbasic lands' type beside other colours (commander R/G/W).
        ("Blood Moon", "Enchantment", "Nonbasic lands are Mountains.", "{2}{R}"),
        ("Magus of the Moon", "Creature — Human Wizard", "Nonbasic lands are Mountains.", "{2}{R}"),
    ]

    @classmethod
    def card(cls, type_line, text, cost):
        return dict(cls.meta(type_line, text), mana_cost=cost)

    # The reason each refusal names (review round 4).
    REASONS = {'Ancestral Vision': 'how it is cast (no mana cost)', 'City of Traitors': 'When you play another land, sacrifice this land.', 'Boundless Realms': 'its land search', 'Probe Four Lands': 'its land search', 'Scapeshift': 'its land search', 'Into the North': 'its land search', 'Thawing Glaciers': '{1}, {T}: Search your library', 'Realmwright': 'Lands you control are the chosen type', 'Blood Moon': 'Nonbasic lands are Mountains.', 'Magus of the Moon': 'Nonbasic lands are Mountains.'}

    def test_wordings_no_rule_reads_stop_the_export(self):
        self.assertEqual(sorted(self.REASONS), sorted(name for name, _, _, _ in self.REFUSED))
        for name, type_line, text, cost in self.REFUSED:
            with self.subTest(card=name):
                with self.assertRaisesRegex(ValueError, re.escape(self.REASONS[name])):
                    exporter.build_goldfish_profile(name, self.card(type_line, text, cost), set(), None,
                                                    ["R", "G", "W"], "Other")

    def test_a_card_that_gives_up_a_land_is_named_in_the_refusal(self):
        with self.assertRaisesRegex(ValueError, "the land it gives up"):
            exporter.build_goldfish_profile("Harrow", self.card(
                "Instant", "As an additional cost to cast this spell, sacrifice a land.\nSearch your library "
                "for up to two basic land cards, put them onto the battlefield, then shuffle.", "{2}{G}"),
                set(), None, ["G"], "Other")

    def test_readings_that_replaced_a_refusal(self):
        # Harbinger of the Seas in a mono-blue deck: a named floor; Blood Moon
        # in a mono-red deck likewise.
        for name, colours in (("Harbinger of the Seas", ["U"]), ("Blood Moon", ["R"])):
            text = "Nonbasic lands are Islands." if name.startswith("Harbinger") else "Nonbasic lands are Mountains."
            profile = exporter.build_goldfish_profile(name, self.card("Creature — Merfolk Wizard", text, "{U}"),
                                                      set(), None, colours, "Other")
            self.assertEqual([v for _, v in profile["manaVerdicts"]], ["land types set, not applied"])
        # An Aura that makes another permanent a colourless land: a floor.
        profile = exporter.build_goldfish_profile("Imprisoned in the Moon", self.card(
            "Enchantment — Aura", "Enchant creature, land, or planeswalker\nEnchanted permanent is a colorless "
            "land with \"{T}: Add {C}\" and loses all other card types and abilities.", "{2}{U}"),
            set(), None, ["U"], "Other")
        self.assertEqual(([v for _, v in profile["manaVerdicts"]], profile["manaAtoms"]), (["grant floor"], []))
        # "Add five mana in any combination of colors" for {5}: nets nothing.
        profile = exporter.build_goldfish_profile("Cascading Cataracts", self.card(
            "Land", "Indestructible\n{T}: Add {C}.\n{5}, {T}: Add five mana in any combination of colors.", ""),
            set(), None, ["U", "G"], "Other")
        self.assertEqual(mana_letters(profile["manaAtoms"]), ["C"])
        # An entering trigger worded with the card's short name.
        profile = exporter.build_goldfish_profile("Sutina, Speaker of the Tajuru", self.card(
            "Legendary Creature — Elf Scout", "When Sutina enters, search your library for a basic land card, "
            "put it onto the battlefield tapped, then shuffle.\nWhenever Sutina attacks, you may return a land "
            "you control to its owner's hand. When you do, put a +1/+1 counter on target creature.", "{2}{G}"),
            set(), None, ["G"], "Other")
        self.assertEqual((profile["landRamp"]["count"], profile["landRamp"]["entersTapped"]), (1, True))
        # A land sacrificed for a search (Elvish Reclaimer) nets nothing: no
        # land fetch, not refused.
        profile = exporter.build_goldfish_profile("Elvish Reclaimer", self.card(
            "Creature — Elf Warrior", "This creature gets +2/+2 as long as there are three or more land cards in "
            "your graveyard.\n{2}, {T}, Sacrifice a land: Search your library for a land card, put it onto the "
            "battlefield tapped, then shuffle.", "{G}"), set(), None, ["G"], "Other")
        self.assertIsNone(profile["landFetch"])


class ManaPilotHelperTests(unittest.TestCase):
    """The pilot's mana choices (fix pass 2026-11-19), at their helpers: what
    an imprint exiles, which mana is spent first, the colours a fetch finds,
    a Snarl's reveal, a Basalt Monolith's untap. Card data from CARDS."""

    @staticmethod
    def context(names, colors):
        # Probe Kill, a removal instant, is held back as interaction by its role.
        return exporter.build_goldfish_context(
            list(names), {"decklist": [{"name": "Probe Kill", "primary_role": "removal-spot"}]}, CARDS,
            "Probe Commander", list(colors), "synthetic-pilot")

    def test_an_imprint_exiles_the_card_the_goldfish_gets_least_from(self):
        context = self.context(["Chrome Mox", "Ugin's Labyrinth", "Probe BB", "Probe Kill", "Probe Two",
                                "Probe Nine", "Wastes"], ("B",))
        profiles = context["profiles"]
        # (permanent, hand, card exiled, hand after, mana after)
        cases = [
            # A card held back as interaction (never cast) goes first.
            ("Chrome Mox", ["Probe BB", "Probe Kill", "Probe Two"], "Probe Kill",
             ["Probe BB", "Probe Two"], ["B"]),
            # Else the castable card last in the cast order: the only coloured one.
            ("Chrome Mox", ["Probe BB", "Probe Two"], "Probe BB", ["Probe Two"], ["B"]),
            # Colourless cards give the Mox nothing: none is exiled.
            ("Chrome Mox", ["Probe Two", "Probe Nine"], None, ["Probe Two", "Probe Nine"], []),
            # The Labyrinth takes a colourless card of mana value 7 or more.
            ("Ugin's Labyrinth", ["Probe Two", "Probe Nine", "Wastes"], "Probe Nine",
             ["Probe Two", "Wastes"], ["C", "C"]),
            ("Ugin's Labyrinth", ["Probe Two", "Probe BB"], None, ["Probe Two", "Probe BB"], ["C"]),
        ]
        for name, hand, exiled, hand_after, mana in cases:
            with self.subTest(permanent=name, hand=hand):
                record = {"manaAtoms": list(profiles[name]["manaAtoms"])}
                hand = list(hand)
                got = exporter.imprint_from_hand(record, profiles[name], hand, profiles, context, False)
                self.assertEqual((got, hand, mana_letters(record["manaAtoms"])),
                                 (exiled, hand_after, mana))

    def test_an_imprint_never_exiles_a_line_member_tutor_or_reanimation_spell(self):
        # With Probe BB in a combo line and Probe Kill a tutor (by its role),
        # Chrome Mox exiles nothing. Probe Kill a tutor or a reanimation card
        # (by its role) in a deck with no gate, where neither is reserved: the
        # Mox takes Probe BB, though Probe Kill, an instant, is the castable
        # card last in the cast order. Probe Kill as removal: it takes Probe
        # Kill (held back as interaction, never cast).
        names = ["Chrome Mox", "Probe BB", "Probe Kill", "Swamp"]
        tutor = {"name": "Probe Kill", "primary_role": "tutor"}
        line = {"title": "line", "kind": "combo", "description": "",
                "pieces": ["Probe BB", "Swamp"], "cards": ["Probe BB", "Swamp"]}
        hand = ["Probe BB", "Probe Kill"]
        for deck_data, exiled in (({"decklist": [{"name": "Probe Kill", "primary_role": "removal-spot"}]},
                                   "Probe Kill"),
                                  ({"decklist": [tutor]}, "Probe BB"),
                                  ({"decklist": [{"name": "Probe Kill", "primary_role": "recursion"}]},
                                   "Probe BB"),
                                  ({"decklist": [tutor], "winConditions": [line]}, None)):
            with self.subTest(deck=deck_data):
                context = exporter.build_goldfish_context(names, deck_data, CARDS, "Probe Commander",
                                                          ["B"], "synthetic-keep")
                self.assertEqual(exporter.imprint_choice(context["profiles"]["Chrome Mox"], hand,
                                                         context["profiles"], context, False), exiled)

    def test_lands_and_noncreatures_are_spent_before_creatures(self):
        def record(name, combat, ready=1):
            return {"name": name, "combat": combat, "combatReadyTurn": ready}

        profiles = {
            "Forest": {"typeWords": frozenset({"Basic", "Land", "Forest"}), "manaTapsSelf": True,
                       "vigilance": False},
            "Elf": {"typeWords": frozenset({"Creature", "Elf"}), "manaTapsSelf": True, "vigilance": False},
            "Vigilant Elf": {"typeWords": frozenset({"Creature", "Elf"}), "manaTapsSelf": True,
                             "vigilance": True},
            "Urza": {"typeWords": frozenset({"Creature", "Human"}), "manaTapsSelf": False,
                     "vigilance": False},
        }
        cases = [
            (record("Forest", 0), 0),
            # A creature that taps for mana instead of attacking: 2 + its combat.
            (record("Elf", 1), 3),
            (record("Elf", 4), 6),
            # Summoning sick: it could not attack anyway.
            (record("Elf", 1, ready=2), 0),
            # Vigilance (M9): it attacks first and taps for mana after combat.
            (record("Vigilant Elf", 1), 0),
            # Its mana does not tap it (Urza taps another artifact).
            (record("Urza", 1), 0),
        ]
        for rec, order in cases:
            with self.subTest(record=rec):
                self.assertEqual(exporter.spend_order(rec, profiles, 1), order)
        # One generic mana: the land pays, then the least combat.
        land, small, big = (exporter.tag_atoms([frozenset("G")], {"name": n}, o)[0]
                            for n, o in (("Forest", 0), ("Elf", 3), ("Big Elf", 6)))
        one = {"generic": 1, "W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0, "X": 0, "total": 1}
        left = exporter.GoldfishManaPool([big, small, land]).pay(one).sources
        self.assertEqual(sorted(a.source["name"] for a in left), ["Big Elf", "Elf"])
        left = exporter.GoldfishManaPool([big, small]).pay(one).sources
        self.assertEqual([a.source["name"] for a in left], ["Big Elf"])

    def test_a_fetch_land_finds_a_legal_land_of_the_library(self):
        # Polluted Delta finds an Island or a Swamp card. With a Plains and
        # Xander's Lounge (an Island Swamp Mountain that enters tapped) left,
        # the Lounge is the only legal land; with an Island too the Island
        # (untapped) wins; with a Plains alone nothing is found. Only a take
        # removes the land from the library.
        context = self.context(["Polluted Delta", "Island", "Plains", "Xander's Lounge"], ("U", "B", "R"))
        profiles = context["profiles"]
        for library, found in ((["Plains", "Xander's Lounge"], ("Xander's Lounge", True)),
                               (["Xander's Lounge", "Island"], ("Island", False)),
                               (["Plains"], (None, True))):
            with self.subTest(library=library):
                kept = list(library)
                self.assertEqual(exporter.crack_target("Polluted Delta", kept, profiles, ["U", "B", "R"],
                                                       [], [], [], take=False), found)
                self.assertEqual(kept, library)
                exporter.crack_target("Polluted Delta", kept, profiles, ["U", "B", "R"], [], [], [],
                                      take=True)
                self.assertEqual(len(kept), len(library) - (found[0] is not None))

    def test_a_search_for_lands_that_share_a_type_takes_a_legal_set(self):
        # Myriad Landscape: "up to two basic land cards that share a land
        # type". From Forest, Forest, Swamp: the two Forests, not the Swamp
        # alone. "A Forest card and a Plains card" takes at most `count`.
        context = self.context(["Forest", "Swamp", "Plains"], ("B", "G", "W"))
        profiles = context["profiles"]
        shared = {"count": 2, "toHand": 0, "basicOnly": True, "allowedSubtypes": set(), "perType": [],
                  "sharedType": True, "entersTapped": True}
        library = ["Forest", "Forest", "Swamp"]
        self.assertEqual(sorted(exporter.select_ramp_targets(library, profiles, ["B", "G", "W"], [], [],
                                                             shared, 2, to_hand=False)), ["Forest", "Forest"])
        per_type = dict(shared, sharedType=False, basicOnly=False, perType=["Forest", "Plains"])
        for count, taken in ((0, 0), (1, 1), (2, 2)):
            with self.subTest(count=count):
                self.assertEqual(len(exporter.select_ramp_targets(
                    ["Forest", "Plains"], profiles, ["B", "G", "W"], [], [], per_type, count, to_hand=False)), taken)

    def test_an_exact_payment_is_found_and_prefers_lands(self):
        def mana(colours, name, order):
            return exporter.tag_atoms([frozenset(colours)], {"name": name}, order)[0]

        # Atraxa ({W}{U}{B}{G}) from Hallowed Fountain (W/U), a U/B land,
        # Elves of Deep Shadow (B) and Noble Hierarch (G/W/U): only one
        # matching pays it, and greedy land-first spending misses it.
        atraxa = {"W": 1, "U": 1, "B": 1, "G": 1, "R": 0, "C": 0, "generic": 0, "X": 0, "total": 4}
        pool = exporter.GoldfishManaPool([mana("WU", "Fountain", 0), mana("UB", "Delta land", 0),
                                          mana("B", "Elves", 3), mana("GWU", "Hierarch", 3)])
        self.assertTrue(pool.can_cast(atraxa))
        # A wider land pays a {G} before a narrower creature that could attack.
        g = dict(atraxa, W=0, U=0, B=0, total=1)
        left = exporter.GoldfishManaPool([mana("GU", "Dual", 0), mana("G", "Elf", 3)]).pay(g)
        self.assertEqual([a.source["name"] for a in left.sources], ["Elf"])
        # Two generic: one creature that makes two before two that make one.
        two = dict(g, G=0, generic=2, total=2)
        priest = exporter.tag_atoms([frozenset("G")] * 2, {"name": "Priest"}, 5)
        left = exporter.GoldfishManaPool(priest + [mana("G", "Elf A", 3), mana("G", "Elf B", 3)]
                                         ).pay(two)
        self.assertEqual(sorted(a.source["name"] for a in left.sources), ["Elf A", "Elf B"])
        # One-shot mana after the lands: {1} from a Wastes keeps the Vault.
        one = dict(two, generic=1, total=1)
        vault = exporter.tag_atoms([frozenset("C")] * 3, {"name": "Vault"}, 1, once=True)
        left = exporter.GoldfishManaPool(vault + [mana("C", "Wastes", 0)]).pay(one)
        self.assertEqual([a.source["name"] for a in left.sources], ["Vault"] * 3)

    def test_mana_of_any_one_color_pays_one_colour(self):
        # Lotus Field's three mana of one colour (here W or U): {W}{U} cannot be
        # paid from it alone, {W}{W} can, and after a {W} the rest is white.
        field = {"name": "Lotus Field"}
        atoms = exporter.tag_atoms([frozenset("WU")] * 3, field, 0, group=id(field))
        pips = {"W": 0, "U": 0, "B": 0, "R": 0, "G": 0, "C": 0, "generic": 0, "X": 0, "total": 2}
        self.assertFalse(exporter.GoldfishManaPool(atoms).can_cast(dict(pips, W=1, U=1)))
        self.assertTrue(exporter.GoldfishManaPool(atoms).can_cast(dict(pips, W=2)))
        left = exporter.GoldfishManaPool(atoms).pay(dict(pips, W=1, total=1))
        self.assertEqual(mana_letters(left.sources), ["W", "W"])

    def test_a_snarl_reads_the_hand(self):
        rule = exporter.parse_land_entry(
            "As this land enters, you may reveal a Plains or Swamp card from your hand. If you don't, "
            "this land enters tapped.\n{T}: Add {W} or {B}.")
        profiles = {"Swamp": {"subtypes": {"Swamp"}}, "Forest": {"subtypes": {"Forest"}},
                    "Probe BB": {"subtypes": set()}}
        for hand, tapped in ((["Swamp"], False), (["Forest", "Probe BB"], True), ([], True)):
            with self.subTest(hand=hand):
                self.assertEqual(exporter.land_enters_tapped(rule, [], [], profiles, hand), tapped)
        # Urborg makes every land a Swamp on the battlefield only: in the hand
        # it is no Swamp card to reveal.
        urborg = {"type_line": "Legendary Land", "mana_cost": "", "cmc": 0, "colors": [],
                  "oracle_text": "Each land is a Swamp in addition to its other land types."}
        profiles = exporter.build_goldfish_context(
            ["Urborg, Tomb of Yawgmoth"], {"decklist": []}, {"Urborg, Tomb of Yawgmoth": urborg},
            "Urborg, Tomb of Yawgmoth", ["B"], "x")["profiles"]
        self.assertTrue(exporter.land_enters_tapped(rule, [], [], profiles, ["Urborg, Tomb of Yawgmoth"]))

    def test_a_spent_basalt_monolith_untaps_with_three_mana_left(self):
        context = self.context(["Basalt Monolith", "Wastes"], ("C",))
        profiles = context["profiles"]
        for left, rearmed in ((3, True), (2, False)):
            with self.subTest(mana_left=left):
                monolith = {"name": "Basalt Monolith", "onceSpent": True, "tapped": True}
                pool = exporter.rearm_once_sources(
                    [monolith], exporter.GoldfishManaPool([frozenset("C")] * left), [], profiles)
                self.assertEqual((not monolith["onceSpent"], pool.total), (rearmed, 0 if rearmed else left))

    def test_the_methodology_names_the_decks_own_mana_cards(self):
        decklist = ["Mana Vault", "Basalt Monolith", "Chrome Mox", "Lotus Field", "Wayfarer's Bauble",
                    "Llanowar Elves", "Tainted Wood", "Krark-Clan Ironworks",
                    "Birgi, God of Storytelling // Harnfel, Horn of Bounty"] + ["Wastes"] * 90
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist], "winConditions": []}
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data=deck_data, metadata=CARDS,
                commander_name="Probe Commander", commander_colors=["B", "G"], deck_id="synthetic-pilot")
        methodology = goldfish["methodology"]
        for sentence in (
                " Mana model (owner-approved 2026-11-19, review rounds 1 to 5 2026-11-20): a "
                "permanent gives the mana its own text gives a pilot on a normal turn, using only "
                "itself and what the goldfish has on its own battlefield; a wording the parser is "
                "known not to read stops the export.",
                "a tapped creature does not attack, and one that attacked pays for nothing afterwards",
                "Spend order: mana already made (floating) first; then lands, noncreature mana and "
                "creatures that could not attack",
                "The combo and assembly gates' reachability is checked before attackers are declared, "
                "and the gates are read after combat on the mana kept for them",
                "Convention: Exotic Orchard and Fellwar Stone make the commander's colours",
                "\"your opponents control eight or more lands\" is met from the fourth land drop, "
                "DEC-688 / DEC-929",
                "a fetch land is cracked as it is played for the best legal land left in the library",
                "with nothing to find it stays and makes no mana of its own",
                "a non-land ability with mana in its cost (a Signet) also from the next turn, a floor",
                "availableMana is the mana the pilot could have spent that turn",
                "Dryad Arbor is a land and never attacks.",
                "Named floors (not credited): Treasure and other mana tokens; rituals",
                "After every resolution (a cast, a land put onto the battlefield, a permanent leaving, "
                "a grant or trigger source entering) the turn's unspent mana is read from the board again",
                "a payment is found whenever the cost and what the turn holds can be paid together, "
                "never otherwise, and of the payments that keep the holds the most preferred is taken",
                "a vigilant creature is not: M9, the pilot attacks first and casts after combat, so a "
                "vigilant mana creature both attacks and pays",
                "Forsaken Monument's extra belongs to the colourless choice of an activation"):
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, methodology)
        self.assertIn(
            " In this deck, one-shot mana: Basalt Monolith, Mana Vault; untapped with mana left: "
            "Basalt Monolith; imprint: Chrome Mox; lands that take lands as they enter: Lotus Field; "
            "land-fetching permanents: Wayfarer's Bauble; mana read on the battlefield: Tainted Wood; "
            "all of one activation's mana one colour: Lotus Field; mana as spells are cast: Birgi, "
            "God of Storytelling // Harnfel, Horn of Bounty; mana creatures that tap instead of "
            "attacking: Llanowar Elves; abilities not credited: Krark-Clan Ironworks (needs another "
            "resource).", methodology)
        # A count creature is a mana creature too (Elvish Archdruid).
        decklist = ["Elvish Archdruid"] + ["Forest"] * 98
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data={"decklist": [{"name": n, **FIXTURE_ROLE} for n in decklist]},
                metadata=CARDS, commander_name="Probe Commander", commander_colors=["G"],
                deck_id="synthetic-pilot")
        self.assertIn("mana creatures that tap instead of attacking: Elvish Archdruid.",
                      goldfish["methodology"])

    def test_land_fetching_permanents_are_ramp_for_the_cast_order_and_the_mulligan(self):
        context = self.context(["Sakura-Tribe Elder", "Chrome Mox", "Forest"], ("G",))
        profiles = context["profiles"]
        self.assertTrue(exporter.is_mana_source(profiles["Sakura-Tribe Elder"]))
        self.assertEqual(exporter.proactive_cast_priority(
            "Sakura-Tribe Elder", profiles["Sakura-Tribe Elder"], "Probe Commander", False)[0], 0)
        self.assertTrue(exporter.is_mana_source(profiles["Chrome Mox"]))
        hand = ["Forest", "Forest", "Sakura-Tribe Elder", "Probe Nine", "Probe Nine", "Probe Nine",
                "Probe Nine"]
        profiles = dict(profiles, **self.context(["Probe Nine"], ("G",))["profiles"])
        self.assertFalse(exporter.should_goldfish_mulligan(hand, profiles, frozenset()))
        self.assertTrue(exporter.should_goldfish_mulligan(
            ["Forest", "Forest"] + ["Probe Nine"] * 5, profiles, frozenset()))


class GoldfishMulliganTests(unittest.TestCase):
    """The goldfish's Commander mulligan, through commander_mulligan_goldfish
    with only the shuffle scripted: each random.shuffle call records the
    cards it receives and deals a given seven on top of the library (draws
    pop its end), the given cards under it, then the rest of the deck in deck
    order. The first mulligan is free; the second is paid: the third seven is
    kept and one card goes to the bottom. Card data from CARDS; made up:
    "Probe Big Kill" (a removal sorcery of mana value 5), "Probe Wipe" (a
    board wipe of mana value 7), "Probe Raise" (a recursion spell of mana
    value 4 that returns an instant to the hand), "Probe Revive" (a recursion
    spell of mana value 4 that returns a creature to the battlefield), "Probe
    Seek" (a tutor of mana value 7), "Probe Entomb" (a tutor of mana value 1
    that puts its card into the graveyard), "Probe Blade" (an Equipment of
    mana value 4) and "Probe Tapped Forest" (a land that enters tapped and
    makes {G}). Muddle the Mixture as data/card-metadata.json holds it
    ({U}{U}: "Counter target instant or sorcery spell. Transmute {1}{U}{U}"),
    with gandalf-party-guest's roles and tags.

    The deck data gives Probe Kill and Probe Big Kill (removal-spot) and
    Probe Wipe (removal-board) their roles, so the goldfish holds them back
    as interaction (goldfish_holds_back), Muddle the Mixture its
    (counterspell, held; tutor, finding a card of mana value 2: Probe Combo
    A), and Probe Raise, Probe Revive, Probe Seek and Probe Entomb their
    roles and tags; a recursion or tutor role is not interaction. The gate decides what the mulligan keeps
    (mulliganKeep): the line members and the tutor and recursion cards whose
    tags can supply one of them from the hand (decision 6). "combo" is a
    combo line of Probe Combo A and Probe Combo B, two instants (both pieces,
    Probe Seek and Probe Raise; not Probe Revive, which matches no piece, nor
    Probe Entomb, a to-graveyard tutor); "assembly" is the same pair as the
    deck's only assembly line (both members and Probe Seek: assembly reads no
    recursion card); "none" has no gate (nothing); "deploy" has no gate and a
    deploy engine whose Equipment is Probe Blade (Probe Blade)."""

    METADATA = dict(CARDS, **{
        "Muddle the Mixture": FLEET_METADATA["Muddle the Mixture"],
        "Probe Big Kill": {"type_line": "Sorcery", "mana_cost": "{4}{B}", "cmc": 5.0,
                           "oracle_text": "Destroy target creature.", "colors": ["B"]},
        "Probe Wipe": {"type_line": "Sorcery", "mana_cost": "{5}{B}{B}", "cmc": 7.0,
                       "oracle_text": "Destroy all creatures.", "colors": ["B"]},
        "Probe Raise": {"type_line": "Sorcery", "mana_cost": "{2}{B}{B}", "cmc": 4.0,
                        "oracle_text": "Return target instant card from your graveyard to your hand.",
                        "colors": ["B"]},
        "Probe Revive": {"type_line": "Sorcery", "mana_cost": "{2}{B}{B}", "cmc": 4.0,
                         "oracle_text": "Return target creature card from your graveyard to the battlefield.",
                         "colors": ["B"]},
        "Probe Seek": {"type_line": "Sorcery", "mana_cost": "{6}{B}", "cmc": 7.0,
                       "oracle_text": "Search your library for a card, put that card into your hand, then shuffle.",
                       "colors": ["B"]},
        "Probe Entomb": {"type_line": "Instant", "mana_cost": "{B}", "cmc": 1.0,
                         "oracle_text": "Search your library for a card, put that card into your graveyard, "
                                        "then shuffle.",
                         "colors": ["B"]},
        "Probe Blade": {"type_line": "Artifact — Equipment", "mana_cost": "{4}", "cmc": 4.0,
                        "oracle_text": "Equipped creature gets +4/+0.\nEquip {4}", "colors": []},
        "Probe Tapped Forest": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                "oracle_text": "This land enters tapped.\n{T}: Add {G}.", "colors": []},
    })
    ROLES = [{"name": "Probe Raise", "primary_role": "recursion", "recursion_targets": ["instant"],
              "recursion_mode": "to_hand"},
             {"name": "Probe Revive", "primary_role": "recursion", "recursion_targets": ["creature"],
              "recursion_mode": "to_battlefield"},
             {"name": "Probe Seek", "primary_role": "tutor"},
             {"name": "Probe Entomb", "primary_role": "tutor", "tutor_mode": "to_graveyard"},
             {"name": "Probe Kill", "primary_role": "removal-spot"},
             {"name": "Probe Big Kill", "primary_role": "removal-spot"},
             {"name": "Probe Wipe", "primary_role": "removal-board"},
             {"name": "Muddle the Mixture", "primary_role": "counterspell", "secondary_role": "tutor",
              "tutor_mv_exact": 2, "tutor_cost": "{1}{U}{U}"}]
    PAIR = ["Probe Combo A", "Probe Combo B"]
    GATES = {
        "combo": ({"decklist": ROLES, "winConditions": [
            {"title": "Probe line", "kind": "combo", "description": "", "pieces": PAIR, "cards": PAIR}]}, {}, {}),
        "assembly": ({"decklist": ROLES}, {"synthetic-mulligan": [{"name": "Probe line", "pieces": PAIR}]}, {}),
        "none": ({"decklist": ROLES}, {}, {}),
        "deploy": ({"decklist": ROLES}, {}, {"synthetic-mulligan": {
            "transformCost": {"generic": 4}, "reducedTransformCost": {"generic": 2}, "reducerName": "",
            "transformedPower": 5, "equipmentPower": {"Probe Blade": 4}, "doubleStrikeNames": set()}}),
    }
    DECK = (["Forest"] * 29 + ["Probe Tapped Forest", "Polluted Delta"] + ["Swamp"] * 6
            + ["Probe Slow Land"] * 2 + ["Probe Kill", "Probe Big Kill", "Probe Wipe", "Probe Seek"]
            + ["Probe Raise"] * 2 + ["Probe Revive"] + PAIR + ["Probe Entomb", "Probe Blade"] + ["Probe Two"] * 13
            + ["Muddle the Mixture"]
            + ["Probe Three"] * 14 + ["Probe Five"] * 14 + ["Probe Nine"] * 7)
    # One land: a mulligan (should_goldfish_mulligan).
    BAD = ["Forest", "Probe Two", "Probe Three", "Probe Five", "Probe Nine", "Probe Two", "Probe Three"]

    def deal(self, seven, under=()):
        rest = list(self.DECK)
        for card in list(seven) + list(under):
            rest.remove(card)
        return rest + list(reversed(under)) + list(reversed(seven))

    def context(self, colors, gate="combo"):
        deck_data, combos, deploy = self.GATES[gate]
        with patch.dict(exporter.KEY_COMBOS, combos), patch.dict(exporter.COMMANDER_DEPLOY_ENGINE, deploy):
            return exporter.build_goldfish_context(list(self.DECK), deck_data, self.METADATA,
                                                   "Probe Commander", list(colors), "synthetic-mulligan")

    @staticmethod
    def scripted(orders, received):
        orders = iter(orders)

        def shuffle(library):
            received.append(Counter(library))
            library[:] = next(orders)

        return shuffle

    def mulligan(self, sevens, colors=("B", "G"), gate="combo"):
        received = []
        context = self.context(colors, gate)
        with patch.object(exporter.random, "shuffle", self.scripted([self.deal(s) for s in sevens], received)):
            library, hand = exporter.commander_mulligan_goldfish(list(self.DECK), context["profiles"],
                                                                 list(colors), context["mulliganKeep"],
                                                                 context["handOnlyPieces"])
        return library, hand, received

    def test_a_bottomed_card_is_drawn_after_the_rest_of_the_library(self):
        seven = ["Forest", "Forest", "Swamp", "Probe Big Kill", "Probe Two", "Probe Three", "Probe Five"]
        library, hand, _ = self.mulligan([self.BAD, self.BAD, seven])
        draws = [library.pop() for _ in range(len(library))]
        self.assertEqual((len(hand), len(draws), draws.index("Probe Big Kill")), (6, 93, 92))

    def test_the_game_draws_the_card_under_the_kept_seven_not_the_bottomed_one(self):
        # simulate_goldfish_game, read only through its own per-turn data: a
        # landless third seven (Probe Big Kill bottomed, interaction first)
        # dealt over Probe Tapped Forest, the deck's only copy. The goldfish
        # draws from turn 1 (CR 103.8c), so its first draw is that land,
        # played on turn 1; turn 2 draws a Probe Nine (the rest of the deck,
        # in deck order, ends with them): one land on turns 1 and 2. Drawing
        # the bottomed Probe Big Kill first, turn 1 would have no land.
        seven = ["Probe Two", "Probe Three", "Probe Five", "Probe Nine", "Probe Big Kill", "Probe Two",
                 "Probe Three"]
        orders = [self.deal(self.BAD), self.deal(self.BAD), self.deal(seven, under=["Probe Tapped Forest"])]
        with patch.object(exporter.random, "shuffle", self.scripted(orders, [])):
            by_turn, _ = exporter.simulate_goldfish_game(list(self.DECK), self.context(("B", "G")), 6)
        self.assertEqual((by_turn[1]["lands"], by_turn[2]["lands"]), (1, 1))

    def test_the_game_keeps_the_decks_mulligan_set(self):
        # simulate_goldfish_game, read through its own per-turn combat: a
        # third seven of four Forests, Probe Two, Probe Three and one dearer
        # card, dealt over Probe Nines. A Forest a turn and a Probe Nine drawn
        # each turn from turn 1; the commander ({5}) is not cast by turn 4.
        # Probe Two is cast on turn 2 and attacks from turn 3, Probe Three, if
        # kept, is cast on turn 3 and attacks from turn 4. (case, gate, dearer
        # card, combat on turns 3 and 4)
        cases = [
            # Nothing kept: Probe Seek, the dearest spell, goes; 2, then 2 + 3.
            ("no gate", "none", "Probe Seek", (2, 5)),
            # Probe Seek kept (a tutor, the deck has a combo line): Probe
            # Three goes. Probe Seek is never cast (reserved), and the line
            # is not reachable (one tutor, both pieces in the library), so
            # nothing holds Probe Two back: 2, then 2.
            ("combo gate", "combo", "Probe Seek", (2, 2)),
            # Probe Blade kept (the deploy engine's Equipment): Probe Three
            # goes. Probe Blade is never cast, and is deployed only once the
            # commander has transformed, which needs it in play: 2, then 2.
            ("deploy engine", "deploy", "Probe Blade", (2, 2)),
        ]
        for case, gate, dearer, combat in cases:
            with self.subTest(case=case):
                seven = ["Forest"] * 4 + [dearer, "Probe Two", "Probe Three"]
                orders = [self.deal(self.BAD), self.deal(self.BAD),
                          self.deal(seven, under=["Probe Nine"] * 3)]
                context = self.context(("B", "G"), gate)
                with patch.object(exporter.random, "shuffle", self.scripted(orders, [])):
                    by_turn, _ = exporter.simulate_goldfish_game(list(self.DECK), context, 6)
                self.assertEqual((by_turn[3]["combat"], by_turn[4]["combat"]), combat)

    def test_the_paid_mulligan_bottoms_interaction_then_the_dearest_spell_and_a_land_from_five(self):
        # (case, kept seven, commander colours, card bottomed, six kept)
        cases = [
            ("interaction first, the most expensive first, before a 9-drop",
             ["Forest", "Forest", "Swamp", "Probe Kill", "Probe Big Kill", "Probe Nine", "Probe Two"],
             ("B", "G"), "Probe Big Kill",
             ["Forest", "Forest", "Swamp", "Probe Kill", "Probe Nine", "Probe Two"]),
            ("the dearer interaction even with the later name",
             ["Forest", "Forest", "Swamp", "Probe Kill", "Probe Wipe", "Probe Two", "Probe Three"],
             ("B", "G"), "Probe Wipe",
             ["Forest", "Forest", "Swamp", "Probe Kill", "Probe Two", "Probe Three"]),
            ("no interaction: the most expensive spell",
             ["Forest", "Forest", "Swamp", "Probe Two", "Probe Three", "Probe Nine", "Probe Five"],
             ("B", "G"), "Probe Nine",
             ["Forest", "Forest", "Swamp", "Probe Two", "Probe Three", "Probe Five"]),
            ("a kept recursion spell stays; the interaction outside the keep goes",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Kill", "Probe Nine", "Probe Two"],
             ("B", "G"), "Probe Kill",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Nine", "Probe Two"]),
            ("kept before interaction: the 9-drop goes, not the kept recursion spell",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Two", "Probe Three", "Probe Nine"],
             ("B", "G"), "Probe Nine",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Two", "Probe Three"]),
            ("every spell kept: still a spell, the dearest first",
             ["Forest", "Forest", "Swamp", "Swamp", "Probe Raise", "Probe Seek", "Probe Raise"],
             ("B", "G"), "Probe Seek",
             ["Forest", "Forest", "Swamp", "Swamp", "Probe Raise", "Probe Raise"]),
            # Muddle the Mixture (mana value 2) is held back as interaction
            # but kept (its transmute finds Probe Combo A): inside the keep
            # the dearest goes, Probe Seek (7), not the held card.
            ("every spell kept: the dearest first, a held kept card too",
             ["Forest", "Forest", "Swamp", "Swamp", "Muddle the Mixture", "Probe Seek", "Probe Raise"],
             ("B", "G"), "Probe Seek",
             ["Forest", "Forest", "Swamp", "Swamp", "Muddle the Mixture", "Probe Raise"]),
            ("four lands: still a spell",
             ["Forest", "Forest", "Swamp", "Probe Slow Land", "Probe Two", "Probe Three", "Probe Five"],
             ("B", "G"), "Probe Five",
             ["Forest", "Forest", "Swamp", "Probe Slow Land", "Probe Two", "Probe Three"]),
            ("five lands: a land, the one entering tapped on an empty battlefield",
             ["Forest", "Forest", "Swamp", "Swamp", "Probe Slow Land", "Probe Two", "Probe Nine"],
             ("B", "G"), "Probe Slow Land",
             ["Forest", "Forest", "Swamp", "Swamp", "Probe Two", "Probe Nine"]),
            ("five lands, two making only {G}: the tapped one, though Forest comes first by name",
             ["Forest", "Forest", "Swamp", "Swamp", "Probe Tapped Forest", "Probe Two", "Probe Nine"],
             ("B", "G"), "Probe Tapped Forest",
             ["Forest", "Forest", "Swamp", "Swamp", "Probe Two", "Probe Nine"]),
            ("six lands: a land too",
             ["Forest", "Forest", "Forest", "Swamp", "Swamp", "Probe Slow Land", "Probe Two"],
             ("B", "G"), "Probe Slow Land",
             ["Forest", "Forest", "Forest", "Swamp", "Swamp", "Probe Two"]),
            ("five lands: Polluted Delta scores as the untapped Swamp the library holds for it",
             ["Polluted Delta", "Forest", "Forest", "Swamp", "Probe Slow Land", "Probe Two", "Probe Nine"],
             ("B", "G"), "Probe Slow Land",
             ["Polluted Delta", "Forest", "Forest", "Swamp", "Probe Two", "Probe Nine"]),
            ("five untapped lands: the one making no commander colour",
             ["Forest", "Forest", "Forest", "Swamp", "Forest", "Probe Two", "Probe Nine"],
             ("G",), "Swamp",
             ["Forest", "Forest", "Forest", "Forest", "Probe Two", "Probe Nine"]),
            ("seven lands: the one ranked lowest, not the first in hand",
             ["Forest", "Swamp", "Forest", "Probe Slow Land", "Swamp", "Forest", "Forest"],
             ("B", "G"), "Probe Slow Land",
             ["Forest", "Swamp", "Forest", "Swamp", "Forest", "Forest"]),
        ]
        for case, seven, colors, bottomed, kept in cases:
            with self.subTest(case=case):
                library, hand, received = self.mulligan([self.BAD, self.BAD, seven], colors)
                self.assertEqual((hand, library, received),
                                 (kept, [bottomed] + self.deal(seven)[:-7], [Counter(self.DECK)] * 3))

    def test_what_the_mulligan_keeps_follows_the_decks_gates(self):
        # (case, gate, kept seven, card bottomed, six kept)
        cases = [
            ("no gate: interaction goes before a dearer recursion spell", "none",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Kill", "Probe Nine", "Probe Two"],
             "Probe Kill", ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Nine", "Probe Two"]),
            ("no gate: the tutor is the dearest spell and goes", "none",
             ["Forest", "Forest", "Swamp", "Probe Seek", "Probe Two", "Probe Three", "Probe Five"],
             "Probe Seek", ["Forest", "Forest", "Swamp", "Probe Two", "Probe Three", "Probe Five"]),
            ("assembly only: the recursion spell is not kept", "assembly",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Seek", "Probe Two", "Probe Three"],
             "Probe Raise", ["Forest", "Forest", "Swamp", "Probe Seek", "Probe Two", "Probe Three"]),
            ("assembly only: the to_hand tutor and the member stay, a Probe Two goes", "assembly",
             ["Forest", "Forest", "Swamp", "Probe Combo A", "Probe Seek", "Probe Two", "Probe Two"],
             "Probe Two", ["Forest", "Forest", "Swamp", "Probe Combo A", "Probe Seek", "Probe Two"]),
            ("assembly only: the to_graveyard tutor is not kept", "assembly",
             ["Forest", "Forest", "Swamp", "Probe Entomb", "Probe Seek", "Probe Combo A", "Probe Combo B"],
             "Probe Entomb", ["Forest", "Forest", "Swamp", "Probe Seek", "Probe Combo A", "Probe Combo B"]),
            # Decision 6: a to-graveyard tutor supplies nothing, so it is not
            # kept; the pieces and the to-hand tutor stay.
            ("combo: the graveyard tutor is not kept and goes", "combo",
             ["Forest", "Forest", "Swamp", "Probe Entomb", "Probe Seek", "Probe Combo A", "Probe Combo B"],
             "Probe Entomb", ["Forest", "Forest", "Swamp", "Probe Seek", "Probe Combo A", "Probe Combo B"]),
            # Decision 6: a recursion spell whose tags match no piece (a
            # creature to the battlefield; both pieces are instants) is not
            # kept: the dearer spell, it goes before Probe Two...
            ("combo: a recursion spell that matches no piece is not kept and goes", "combo",
             ["Forest", "Forest", "Swamp", "Probe Revive", "Probe Two", "Probe Combo A", "Probe Combo B"],
             "Probe Revive", ["Forest", "Forest", "Swamp", "Probe Two", "Probe Combo A", "Probe Combo B"]),
            # ...and one whose tags match a piece (an instant to the hand) is
            # kept: the spell outside the keep goes, not the dearer kept one.
            ("combo: a recursion spell that matches a piece is kept", "combo",
             ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Two", "Probe Combo A", "Probe Combo B"],
             "Probe Two", ["Forest", "Forest", "Swamp", "Probe Raise", "Probe Combo A", "Probe Combo B"]),
            ("deploy engine: its Equipment stays, the dearer other spell goes", "deploy",
             ["Forest", "Forest", "Swamp", "Probe Blade", "Probe Two", "Probe Three", "Probe Two"],
             "Probe Three", ["Forest", "Forest", "Swamp", "Probe Blade", "Probe Two", "Probe Two"]),
        ]
        for case, gate, seven, bottomed, kept in cases:
            with self.subTest(case=case):
                library, hand, _ = self.mulligan([self.BAD, self.BAD, seven], gate=gate)
                self.assertEqual((hand, library[0]), (kept, bottomed))

    def test_the_third_seven_is_kept_whatever_it_holds(self):
        # Two mulligans at most: a third one-land seven is kept with its
        # most expensive spell bottomed, and no fourth seven is dealt.
        good = ["Forest", "Forest", "Swamp", "Probe Two", "Probe Three", "Probe Five", "Probe Nine"]
        library, hand, received = self.mulligan([self.BAD, self.BAD, self.BAD, good])
        self.assertEqual((hand, library[0], received),
                         (["Forest", "Probe Two", "Probe Three", "Probe Five", "Probe Two", "Probe Three"],
                          "Probe Nine", [Counter(self.DECK)] * 3))

    def test_a_keep_and_a_free_mulligan_bottom_nothing(self):
        good = ["Forest", "Forest", "Swamp", "Probe Two", "Probe Three", "Probe Five", "Probe Nine"]
        for sevens, shuffles in (([good, self.BAD, self.BAD], 1), ([self.BAD, good, self.BAD], 2)):
            with self.subTest(shuffles=shuffles):
                library, hand, received = self.mulligan(sevens)
                self.assertEqual((hand, library, received),
                                 (good, self.deal(good)[:-7], [Counter(self.DECK)] * shuffles))


class GoldfishManaTableGuardTests(unittest.TestCase):
    """Every fleet card's goldfish mana against a reviewed table.

    tests/fixtures/goldfish_mana.json holds, for every card in the 18 decks
    that is a land or has mana text ("add", "adds", "produces", a land
    search), the mana read off its text by hand (owner-approved mana model,
    2026-11-19). The test reads the live decks (data/commanders/*/deck.json,
    data/card-metadata.json) and fails when such a card is missing from the
    table, when a table name is in no deck, when the exporter refuses a card
    (a line of its text no rule reads), or when the exporter's reading
    differs from the table: the mana, whether its ability taps the permanent
    ("taps"), how a land enters, what a fetch land finds ("crack"). A card
    with no mana text may hold a note-only entry (a named floor: mana tokens,
    untappers, cost reducers); the exporter must credit it nothing. After a
    swap, read each new card's text and add its entry; never copy the
    parser's output into it.
    """

    FIXTURE = Path(__file__).resolve().parent / "fixtures" / "goldfish_mana.json"
    # Mana text: "add", "adds", "produces", a land search, or a change to the
    # land types of lands (Urborg, Prismatic Omen, "Nonbasic lands are
    # Islands"), which changes every land's mana.
    MANA_TEXT = re.compile(r"\b(?:adds?|produces?)\b"
                           r"|search your library for [^.]*(land|plains|island|swamp|mountain|forest) cards?"
                           r"|\b(?:each land|lands you control|all lands|nonbasic lands|lands)\b[^.\"]*\b(?:is|are)\b"
                           r"[^.\"]*\b(?:land types?|the chosen type|plains|islands?|swamps?|mountains?|forests?)\b",
                           re.IGNORECASE)

    @staticmethod
    def letters(atom) -> str:
        return "".join(colour for colour in "WUBRGC" if colour in atom)

    @classmethod
    def resolve(cls, text: str, cmd: frozenset) -> str:
        """A table atom ('cmd', 'C+cmd', 'WUC') as WUBRGC letters."""
        colours = set()
        for part in text.split("+"):
            colours |= cmd if part == "cmd" else set(part)
        return cls.letters(colours)

    @staticmethod
    def sorted_bars(text: str) -> str:
        """Order-free comparison of the "A|B" lists inside a term."""
        return ":".join("|".join(sorted(part.split("|"))) for part in text.split(":"))

    @classmethod
    def render(cls, profile: dict) -> dict:
        """The exporter's reading of one card, in the table's words."""
        def atoms(xs):
            return sorted(cls.letters(a) for a in xs)

        def test_text(test):
            if test[0] == "atLeast":
                return f"atLeast:{test[1]}:{test[2]}"
            return f"{test[0]}:" + "|".join(sorted(test[1]))

        def term_text(term):
            if term[0] == "gate":
                return f"gate:{test_text(term[1])}:" + ",".join(cls.letters(a) for a in term[2])
            if term[0] == "count":
                key = ("devotion" if term[1][0] == "devotion"
                       else f"idleArtifacts:{term[1][1]}" if term[1][0] == "idleArtifacts"
                       else f"type:{term[1][1]}")
                gate = f":{test_text(term[4])}" if term[4] else ""
                return f"count:{key}:{cls.letters(term[2])}:{term[3]}{gate}"
            if term[0] == "legendColors":
                return "legendColors:" + ("|".join(term[1]) or "any")
            if term[0] == "extra":
                return f"extra:{term[1]}:{cls.letters(term[2])}:{term[3]}"
            return term[0]

        def search(found, cost=None):
            out = {"count": found["count"], "toHand": found["toHand"], "tapped": found["entersTapped"],
                   "basic": found["basicOnly"], "types": "|".join(sorted(found["allowedSubtypes"])),
                   "perType": "|".join(sorted(found["perType"])), "shared": found["sharedType"]}
            if cost is not None:
                out["cost"] = cost["total"]
            return out

        out = {"mana": atoms(profile["manaAtoms"]), "once": atoms(profile["manaOnce"]),
               "board": sorted(cls.sorted_bars(term_text(t)) for t in profile["manaBoard"]),
               "onCast": atoms(profile["manaOnCast"])}
        if profile["manaOnce"]:
            out["leaves"] = profile["onceLeaves"]
        if profile["onceRearm"]:
            out["rearm"] = profile["onceRearm"]["total"]
        if profile["manaOneColour"]:
            out["oneColour"] = True
        if profile["landGrant"]:
            out["landGrant"] = cls.letters(profile["landGrant"])
        if profile["imprint"]:
            rule = profile["imprint"]
            out["imprint"] = {key: rule[key] for key in ("colorless", "nonartifact", "nonland", "minValue")
                              if rule.get(key)}
            out["imprint"]["atoms"] = "colors" if rule["atoms"] is None else atoms(rule["atoms"])
        if profile["isLand"]:
            entry = profile["landEntry"]
            out["entry"] = entry if isinstance(entry, str) else ":".join(
                "|".join(sorted(part)) if isinstance(part, frozenset) else str(part) for part in entry)
        elif profile["manaAtoms"] or profile["manaOnce"] or profile["manaBoard"] or profile["imprint"]:
            out["from"] = {0: "now", 1: "next"}.get(profile["manaSourceDelay"])
            # Whether the ability it is tapped for mana by has {T} (R1: a
            # creature tapped for mana does not attack).
            out["taps"] = profile["manaTapsSelf"]
        for key, value in (("entryCost", profile["landEntryCost"]), ("turns", profile["manaTurns"]),
                           ("eachLandIs", profile["eachLandIs"])):
            if value:
                out[key] = value
        if profile["landFaces"]:
            out["faces"] = [atoms(face) for face in profile["landFaces"]]
        if profile["landRamp"]:
            out["ramp"] = search(profile["landRamp"])
        if profile["landFetch"]:
            out["fetch"] = dict(search(profile["landFetch"], profile["landFetch"]["cost"]),
                                tapsSelf=profile["landFetch"]["tapsSelf"])
        if profile["landCrack"]:
            crack = profile["landCrack"]
            out["crack"] = {"types": "|".join(sorted(crack["allowedSubtypes"])), "basic": crack["basicOnly"],
                            "tapped": crack["entersTapped"],
                            "untapIf": ":".join(map(str, crack["untapIf"])) if crack["untapIf"] else None}
        if profile["landTypes"] == exporter.NONBASIC_LAND_TYPES:
            out["everyNonbasicType"] = True
        return out

    @classmethod
    def expected(cls, spec: dict, is_land: bool, cmd: frozenset) -> dict:
        """One table entry, with 'cmd' read for this deck."""
        def atoms(xs):
            return sorted(cls.resolve(x, cmd) for x in xs)

        board = [re.sub(r"\bcmd\b", cls.letters(cmd), term) for term in spec.get("board", [])]
        out = {"mana": atoms(spec.get("mana", [])), "once": atoms(spec.get("once", [])),
               "board": sorted(cls.sorted_bars(term) for term in board),
               "onCast": atoms(spec.get("onCast", []))}
        if spec.get("once"):
            out["leaves"] = spec["leaves"]
        for key in ("rearm", "oneColour"):
            if key in spec:
                out[key] = spec[key]
        if "landGrant" in spec:
            out["landGrant"] = cls.resolve(spec["landGrant"], cmd)
        if "imprint" in spec:
            out["imprint"] = dict(spec["imprint"])
            if out["imprint"]["atoms"] != "colors":
                out["imprint"]["atoms"] = atoms(out["imprint"]["atoms"])
        if is_land:
            out["entry"] = cls.sorted_bars(spec.get("entry", "untapped"))
        elif "from" in spec:
            out["from"] = spec["from"]
            out["taps"] = spec["taps"]
        for key in ("entryCost", "turns", "eachLandIs", "everyNonbasicType", "crack"):
            if key in spec:
                out[key] = spec[key]
        if "crack" in spec:
            out["crack"] = dict(spec["crack"], types=cls.sorted_bars(spec["crack"]["types"]))
        if "faces" in spec:
            out["faces"] = [atoms(face) for face in spec["faces"]]
        for key in ("ramp", "fetch"):
            if key in spec:
                out[key] = dict(spec[key], types=cls.sorted_bars(spec[key]["types"]),
                                perType=cls.sorted_bars(spec[key]["perType"]))
        return out

    @classmethod
    def problems(cls, root: Path, exporter_module, metadata: dict | None = None) -> list[str]:
        table = json.loads(cls.FIXTURE.read_text())
        table.pop("_about")
        if metadata is None:
            metadata = json.loads((root / "data" / "card-metadata.json").read_text())
        index = json.loads((root / "data" / "index.json").read_text())
        colours = {entry["id"]: entry["colors"] for entry in index["commanders"]}
        problems, in_decks = [], set()
        for deck_id, _, _ in exporter_module.DECKS:
            deck = json.loads((root / "data" / "commanders" / deck_id / "deck.json").read_text())
            decklist = [card["name"] for card in deck["decklist"]]
            cmd = frozenset(colours[deck_id])
            for name in sorted(set(decklist) | {deck["commander"]}):
                in_decks.add(name)
                meta = metadata[name]
                try:
                    profile = exporter_module.build_goldfish_profile(
                        name, meta, set(), None, sorted(cmd), deck["commander"])
                except ValueError as error:
                    problems.append(f"{name} ({deck_id}): {error}")
                    continue
                text = meta.get("oracle_text", "") + "\n" + (meta.get("back_face") or {}).get("oracle_text", "")
                got = cls.render(profile)
                if "Land" not in meta["type_line"] and not cls.MANA_TEXT.search(text):
                    # A card with no mana text may hold a note-only entry (an
                    # untapper, a cost reducer: a named floor); it gives nothing.
                    if name in table and got != cls.expected(table[name], False, cmd):
                        problems.append(f"{name} ({deck_id}): note-only entry but the exporter credits {got}")
                    continue
                if name not in table:
                    problems.append(f"{name} ({deck_id}): not in {cls.FIXTURE.name}: read its mana "
                                    "off its text and add an entry")
                    continue
                want = cls.expected(table[name], profile["isLand"], cmd)
                if want != got:
                    problems.append(f"{name} ({deck_id}): table {want} but exporter {got}")
        problems += [f"{name}: in {cls.FIXTURE.name} but in no deck: remove it"
                     for name in sorted(set(table) - in_decks)]
        pairs = cls.deck_cards(root, exporter_module)
        problems += [f"{name}: findsByDeck names {deck_id}, which does not hold it"
                     for name in sorted(table) for deck_id in table[name].get("findsByDeck", {})
                     if (name, deck_id) not in pairs]
        return problems

    @staticmethod
    def deck_cards(root: Path, exporter_module) -> set:
        """(card, deck id) for every card of the fleet's decks."""
        pairs = set()
        for deck_id, _, _ in exporter_module.DECKS:
            deck = json.loads((root / "data" / "commanders" / deck_id / "deck.json").read_text())
            pairs |= {(card["name"], deck_id) for card in deck["decklist"]}
        return pairs

    def test_every_fleet_mana_card_matches_the_reviewed_table(self):
        root = Path(__file__).resolve().parent.parent
        problems = self.problems(root, exporter)
        self.assertEqual(problems, [], "\n".join(problems))

    def test_the_guard_sees_changes_to_land_types(self):
        # A permanent that changes land types changes every land's mana: the
        # guard asks for its entry like a card that adds mana.
        for text in ("Nonbasic lands are Islands.",
                     "Lands you control are every basic land type in addition to their other types.",
                     "Each land is a Swamp in addition to its other land types.",
                     "Lands you control are the chosen type in addition to their other types."):
            with self.subTest(text=text[:30]):
                self.assertTrue(self.MANA_TEXT.search(text))
        self.assertFalse(self.MANA_TEXT.search("Creatures you control get +1/+1."))

    def test_the_guard_fails_on_mana_text_no_rule_reads(self):
        # Sol Ring ("{T}: Add {C}{C}.") with a landfall mana trigger, or with a
        # condition inside its ability, is refused: the guard names it.
        root = Path(__file__).resolve().parent.parent
        metadata = json.loads((root / "data" / "card-metadata.json").read_text())
        for added in ("{T}: Add {C}{C}.\nLandfall — Whenever a land you control enters, add {G}.",
                      "{T}: If you control a Dragon, add {C}{C}."):
            with self.subTest(text=added):
                changed = dict(metadata, **{"Sol Ring": dict(metadata["Sol Ring"], oracle_text=added)})
                problems = self.problems(root, exporter, changed)
                self.assertTrue(problems and all(p.startswith("Sol Ring") for p in problems), problems)


class CombatModifierGoldfishTests(unittest.TestCase):
    """DEC-940 — extra combat phases inside a deterministic goldfish turn loop.

    Synthetic ``broodfire-hatchery`` deck built like the DEC-938 harness: the
    combat permanents cost nothing so the whole opening hand lands on turn 1 and
    every attacker is combat-ready on turn 2 (no haste source is ever in play).
    Free creatures all score combat 1 (``max(1, min(8, MV))``), which makes the
    per-turn ``combat`` field a direct count of phases x attackers. The commander
    costs {60} and every Filler {30}, so neither is ever cast: the hatch engine
    stays closed and the whole mana pool is available to Aggravated Assault.
    """

    DECK_ID = "broodfire-hatchery"
    COMMANDER = "Atla Palani, Nest Tender"
    # name -> (type_line, printed power)
    COMBAT_CARDS = {
        "Aurelia, the Warleader": ("Legendary Creature — Angel", "3"),
        "Combat Celebrant": ("Creature — Human Warrior", "4"),
        "Tifa, Martial Artist": ("Legendary Creature — Human Monk", "4"),
        "Zopandrel, Hunger Dominus": ("Legendary Creature — Phyrexian Horror", "9"),
        "Xenagos, God of Revels": ("Legendary Enchantment Creature — God", "6"),
        "Raphael, the Nightwatcher": ("Legendary Creature — Mutant Ninja Turtle", "4"),
        "Aggravated Assault": ("Enchantment", None),
        "Annie Joins Up": ("Legendary Enchantment", None),
        "Attacker A": ("Creature — Bear", "2"),
        "Attacker B": ("Creature — Bear", "2"),
        "Big Attacker": ("Creature — Giant", "7"),
    }
    FILLERS = [f"Filler {i}" for i in range(30)]

    def _metadata(self) -> dict:
        metadata = {
            "Forest": {
                "name": "Forest", "type_line": "Basic Land — Forest",
                "oracle_text": "({T}: Add {G}.)", "mana_cost": "", "cmc": 0,
                "colors": [], "color_identity": ["G"], "produced_mana": ["G"],
            },
            "Ruby Crystal": {
                "name": "Ruby Crystal", "type_line": "Artifact",
                "oracle_text": "{T}: Add {R}.", "mana_cost": "{0}", "cmc": 0,
                "colors": [], "color_identity": ["R"], "produced_mana": ["R"],
            },
            self.COMMANDER: {
                "name": self.COMMANDER,
                "type_line": "Legendary Creature — Human Shaman",
                "oracle_text": "", "mana_cost": "{60}", "cmc": 60,
                "colors": [], "color_identity": ["G"], "power": "2",
                "toughness": "3",
            },
            # A made-up free mana creature (round 1, 2026-11-20).
            "Probe Red Dork": {
                "name": "Probe Red Dork", "type_line": "Creature — Goblin",
                "oracle_text": "{T}: Add {R}.", "mana_cost": "{0}", "cmc": 0,
                "colors": [], "color_identity": ["R"], "power": "1", "toughness": "1",
            },
        }
        for name, (type_line, power) in self.COMBAT_CARDS.items():
            metadata[name] = {
                "name": name, "type_line": type_line, "oracle_text": "",
                "mana_cost": "" if "Land" in type_line else "{0}", "cmc": 0, "colors": [],
                "color_identity": [], "power": power, "toughness": power,
            }
        for name in self.FILLERS:
            metadata[name] = {
                "name": name, "type_line": "Sorcery", "oracle_text": "",
                "mana_cost": "{30}", "cmc": 30, "colors": [],
                "color_identity": [],
            }
        return metadata

    def _run(self, hand_cards, crystals=0, forests=8, deck_id=None):
        """Run one pinned game; return {turn: combat damage dealt that turn}."""
        metadata = self._metadata()
        decklist = (["Forest"] * forests + ["Ruby Crystal"] * max(crystals, 1)
                    + list(self.COMBAT_CARDS) + ["Probe Red Dork"] + self.FILLERS)
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist]}
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, self.COMMANDER, ["G"],
            self.DECK_ID if deck_id is None else deck_id)
        hand = (["Forest"] * forests + ["Ruby Crystal"] * crystals
                + list(hand_cards))
        library = list(self.FILLERS)
        with patch.object(exporter, "commander_mulligan_goldfish",
                          lambda *_: (list(library), list(hand))):
            by_turn, _ = exporter.simulate_goldfish_game(
                decklist, context, 6)
        return {turn: by_turn[turn]["combat"] for turn in by_turn}

    def test_unconfigured_deck_runs_one_unmodified_combat(self):
        hand = ["Aurelia, the Warleader", "Attacker A", "Attacker B"]
        combat = self._run(hand, deck_id="not-configured")
        self.assertEqual(combat[2], 3)
        # Same hand on the configured deck takes Aurelia's extra combat.
        self.assertEqual(self._run(hand)[2], 6)

    def test_aurelia_adds_one_extra_combat_per_turn(self):
        self.assertEqual(self._run(["Attacker A", "Attacker B"])[2], 2)
        combat = self._run(["Aurelia, the Warleader", "Attacker A", "Attacker B"])
        # Three attackers x two phases — "the first time each turn" is one extra
        # combat, not one per phase, so it does not reach the 4-phase cap.
        self.assertEqual(combat[2], 6)
        self.assertEqual(combat[3], 6)

    def test_combat_celebrant_exerts_every_other_turn_and_sits_out(self):
        # Combat Celebrant left the broodfire config at DEC-935 round 5; the
        # exert mechanism is kept under test on a local copy of the config.
        mods = dict(exporter.COMBAT_MODIFIERS[self.DECK_ID],
                    exertCombatNames={"Combat Celebrant"})
        with patch.dict(exporter.COMBAT_MODIFIERS, {self.DECK_ID: mods}):
            combat = self._run(["Combat Celebrant", "Attacker A", "Attacker B"])
        # Turn 2: 3 attackers, then an extra combat without the exerted
        # Celebrant (it untaps all *other* creatures) = 3 + 2.
        self.assertEqual(combat[2], 5)
        # Turn 3: exerted, so it does not untap and cannot attack at all.
        self.assertEqual(combat[3], 2)
        self.assertEqual(combat[4], 5)
        self.assertEqual(combat[5], 2)

    def test_tifa_needs_a_printed_power_seven_attacker(self):
        # Tifa 4 / Attacker 2 / Attacker 2 — nothing reaches power 7.
        self.assertEqual(
            self._run(["Tifa, Martial Artist", "Attacker A", "Attacker B"])[2], 3)
        # Big Attacker is printed 7/7, so the trigger's gate is met.
        self.assertEqual(
            self._run(["Tifa, Martial Artist", "Big Attacker", "Attacker A"])[2],
            6)

    def test_tifa_only_triggers_from_the_first_combat_phase(self):
        combat = self._run(["Tifa, Martial Artist", "Big Attacker",
                            "Aurelia, the Warleader"])
        # One extra combat each from Aurelia and Tifa = 3 phases x 3 attackers.
        # A Tifa that re-triggered in the extra combats would hit the 4 cap (12).
        self.assertEqual(combat[2], 9)

    def test_annie_doubles_the_aurelia_and_tifa_triggers(self):
        self.assertEqual(
            self._run(["Aurelia, the Warleader", "Attacker A"])[2], 4)
        self.assertEqual(
            self._run(["Aurelia, the Warleader", "Attacker A",
                       "Annie Joins Up"])[2], 6)
        self.assertEqual(
            self._run(["Tifa, Martial Artist", "Big Attacker"])[2], 4)
        self.assertEqual(
            self._run(["Tifa, Martial Artist", "Big Attacker",
                       "Annie Joins Up"])[2], 6)

    def test_four_combat_phases_is_the_cap(self):
        # Aurelia + Tifa under Annie queue four extra combats; only three fit.
        combat = self._run(["Aurelia, the Warleader", "Tifa, Martial Artist",
                            "Big Attacker", "Annie Joins Up"])
        self.assertEqual(combat[2], 12)

    def test_a_mana_creature_aggravated_assault_needs_stays_home_for_it(self):
        # Turn 2: two Forests, two Ruby Crystals and Probe Red Dork's {R} are
        # exactly {3}{R}{R}. The Dork stays home in the first combat (Attacker
        # A alone: 1), pays for Aggravated Assault, which untaps the
        # creatures: both attack in the second combat (2). Attacking first,
        # the Dork could not pay: one combat of 2; paying after attacking, 4.
        combat = self._run(["Aggravated Assault", "Attacker A", "Probe Red Dork"], crystals=2)
        self.assertEqual(combat[2], 3)

    def test_aggravated_assault_is_paid_from_the_remaining_pool(self):
        # {3}{R}{R} per extra combat. Turn 2 the pool is two Forests plus the
        # Ruby Crystals that landed on turn 1.
        self.assertEqual(
            self._run(["Aggravated Assault", "Attacker A", "Attacker B"],
                      crystals=2)[2], 2)
        self.assertEqual(
            self._run(["Aggravated Assault", "Attacker A", "Attacker B"],
                      crystals=3)[2], 4)

    def test_aggravated_assault_repeats_while_the_pool_allows(self):
        self.assertEqual(
            self._run(["Aggravated Assault", "Attacker A", "Attacker B"],
                      crystals=8)[2], 6)
        # Pool for four more activations, but the phase cap stops it at four.
        self.assertEqual(
            self._run(["Aggravated Assault", "Attacker A", "Attacker B"],
                      crystals=20)[2], 8)

    def test_zopandrel_compounds_across_the_turns_combat_phases(self):
        # Three attackers at combat 1: phase 0 doubles to 2 each (6), phase 1
        # doubles again to 4 each (12) = 18 for the turn.
        combat = self._run(["Zopandrel, Hunger Dominus",
                            "Aurelia, the Warleader", "Attacker A"])
        self.assertEqual(combat[2], 18)
        # Without the extra combat it is one doubling: 3 attackers x 2.
        self.assertEqual(
            self._run(["Zopandrel, Hunger Dominus", "Attacker A",
                       "Attacker B"])[2], 6)

    def test_raphael_doubles_every_phase(self):
        self.assertEqual(
            self._run(["Raphael, the Nightwatcher", "Attacker A",
                       "Attacker B"])[2], 6)
        # Three attackers doubled in each of Aurelia's two phases.
        self.assertEqual(
            self._run(["Raphael, the Nightwatcher", "Aurelia, the Warleader",
                       "Attacker A"])[2], 12)

    def test_xenagos_doubles_one_attacker_per_phase(self):
        # Four equal attackers (Xenagos included): one of the other three is
        # doubled each phase, so 4 + 1 = 5.
        self.assertEqual(
            self._run(["Xenagos, God of Revels", "Attacker A", "Attacker B",
                       "Big Attacker"])[2], 5)


class CastPriorityHoldTests(unittest.TestCase):
    """DEC-944 — the goldfish holds mana for the turn's line.

    Two pinned synthetic decks, built like the DEC-938/940 harnesses: the
    opening hand and library are fixed by patching the mulligan, so each run is
    deterministic and every assertion is about one sequencing decision.
    """

    HATCH_DECK_ID = "broodfire-hatchery"
    HATCH_COMMANDER = "Atla Palani, Nest Tender"

    @staticmethod
    def _forest() -> dict:
        return {
            "name": "Forest", "type_line": "Basic Land — Forest",
            "oracle_text": "({T}: Add {G}.)", "mana_cost": "", "cmc": 0,
            "colors": [], "color_identity": ["G"], "produced_mana": ["G"],
        }

    # --- (c) engine activations: holding {2} beats casting a two-drop --------

    def _hatch_metadata(self) -> dict:
        metadata = {
            "Forest": self._forest(),
            self.HATCH_COMMANDER: {
                "name": self.HATCH_COMMANDER,
                "type_line": "Legendary Creature — Human Shaman",
                "oracle_text": "", "mana_cost": "{1}", "cmc": 1,
                "colors": [], "color_identity": ["G"],
            },
            "Ashnod's Altar": {
                "name": "Ashnod's Altar", "type_line": "Artifact",
                "oracle_text": "", "mana_cost": "{0}", "cmc": 0,
                "colors": [], "color_identity": [],
            },
        }
        # The filler the hold has to beat: a plain {2} sorcery, no mana, no
        # combat, so the only reason to cast it is "the mana was there".
        for i in range(10):
            metadata[f"Two Drop {i}"] = {
                "name": f"Two Drop {i}", "type_line": "Sorcery",
                "oracle_text": "", "mana_cost": "{2}", "cmc": 2,
                "colors": [], "color_identity": [],
            }
        for i in range(20):
            metadata[f"Bear {i}"] = {
                "name": f"Bear {i}", "type_line": "Creature — Bear",
                "oracle_text": "", "mana_cost": "{9}", "cmc": 9,
                "colors": [], "color_identity": [],
            }
        return metadata

    def _run_hatch(self, forests_in_hand: int, extra_hand: tuple = ()):
        """Pinned hatch-engine game; returns (hatch turns, casts by turn).

        `extra_hand` names CARDS entries added to the deck and the hand."""
        metadata = self._hatch_metadata()
        metadata.update({name: CARDS[name] for name in extra_hand})
        two_drops = [f"Two Drop {i}" for i in range(10)]
        bears = [f"Bear {i}" for i in range(20)]
        decklist = (["Forest"] * 12 + ["Ashnod's Altar"] + two_drops + bears
                    + list(extra_hand))
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist]}
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, self.HATCH_COMMANDER, ["G"],
            self.HATCH_DECK_ID)
        hand = (["Forest"] * forests_in_hand + ["Ashnod's Altar"]
                + two_drops[:2] + list(extra_hand))
        # library.pop() draws from the end: Bears sit on top so a hatch finds one.
        library = ["Forest"] * (12 - forests_in_hand) + bears

        hatch_turns = []
        casts = defaultdict(list)
        original_hatch = exporter.hatch_from_library
        original_resolve = exporter.resolve_cast_effects

        def recording_hatch(turn, *args, **kwargs):
            hatch_turns.append(turn)
            return original_hatch(turn, *args, **kwargs)

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "hatch_from_library", recording_hatch), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return hatch_turns, casts

    def test_two_mana_is_held_for_the_egg_activation(self):
        # Turn 1: Forest, free Altar, {1} commander. Turn 2: second Forest, so
        # exactly {2} is available and the engine is online. The pilot makes an
        # Egg instead of casting the two-drop.
        hatch_turns, casts = self._run_hatch(forests_in_hand=2)
        self.assertEqual(casts[1], [self.HATCH_COMMANDER, "Ashnod's Altar"])
        self.assertNotIn("Two Drop 0", casts[2],
                         "the two-drop ate the activation's mana")
        self.assertIn(2, hatch_turns, "no Egg hatched on the two-mana turn")

    def test_the_hold_is_one_activation_not_a_ban_on_casting(self):
        # Four Forests in hand: turn 4 has {4}, enough for the activation and a
        # two-drop, so both happen. Only one activation is held, not a budget.
        hatch_turns, casts = self._run_hatch(forests_in_hand=4)
        self.assertIn("Two Drop 0", casts[4])
        self.assertIn(4, hatch_turns)

    def test_an_x_spell_pays_x_only_out_of_mana_the_activation_does_not_need(self):
        # Stonecoil Serpent ({X}) joins the hand. Turn 1's Forest casts the
        # commander, so the Serpent gets X = 0 and waits. Turn 2: {2}, all of
        # it held for the Egg activation, so X = 1 or 2 would break the hold
        # and the Serpent waits again while the Egg is made. Turn 3: {3} pays
        # X = 1 and keeps {2} for the activation.
        hatch_turns, casts = self._run_hatch(
            forests_in_hand=4, extra_hand=("Stonecoil Serpent",))
        self.assertEqual(
            ("Stonecoil Serpent" in casts[1] + casts[2], 2 in hatch_turns),
            (False, True))
        self.assertIn("Stonecoil Serpent", casts[3])

    # --- (b) the combo gate -------------------------------------------------

    COMBO_DECK_ID = "synthetic-combo"
    COMBO_COMMANDER = "Synthetic Commander"

    def _combo_metadata(self) -> dict:
        metadata = {
            "Forest": self._forest(),
            self.COMBO_COMMANDER: {
                "name": self.COMBO_COMMANDER,
                "type_line": "Legendary Creature — Human",
                "oracle_text": "", "mana_cost": "{9}", "cmc": 9,
                "colors": [], "color_identity": ["G"],
            },
            # Permanent piece: cast normally, then it waits on the battlefield.
            "Piece Permanent": {
                "name": "Piece Permanent", "type_line": "Artifact",
                "oracle_text": "", "mana_cost": "{2}", "cmc": 2,
                "colors": [], "color_identity": [],
            },
            # Non-permanent piece: reserved from filler casting, so the gate is
            # purely a question of whether {2} is still in the pool.
            "Piece Instant": {
                "name": "Piece Instant", "type_line": "Instant",
                "oracle_text": "", "mana_cost": "{2}", "cmc": 2,
                "colors": [], "color_identity": [],
            },
        }
        for i in range(20):
            metadata[f"Bear {i}"] = {
                "name": f"Bear {i}", "type_line": "Creature — Bear",
                "oracle_text": "", "mana_cost": "{2}", "cmc": 2,
                "colors": [], "color_identity": [],
                "power": "2", "toughness": "2",
            }
        return metadata

    def _run_combo(self, forests_in_hand: int = 3):
        """Pinned combo game; returns (by_turn, casts by turn)."""
        metadata = self._combo_metadata()
        bears = [f"Bear {i}" for i in range(20)]
        decklist = (["Forest"] * 20 + ["Piece Permanent", "Piece Instant"]
                    + bears)
        deck_data = {
            "decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist],
            "winConditions": [{
                "kind": "combo",
                "pieces": ["Piece Permanent", "Piece Instant"],
            }],
        }
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, self.COMBO_COMMANDER, ["G"],
            self.COMBO_DECK_ID)
        self.assertEqual(len(context["comboLines"]), 1)
        hand = (["Forest"] * forests_in_hand
                + ["Piece Permanent", "Piece Instant"] + bears[:2])
        library = ["Forest"] * (20 - forests_in_hand) + bears[2:]

        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(
                decklist, context, 6)
        return by_turn, casts

    def test_the_gate_fires_on_the_turn_the_pieces_are_castable(self):
        by_turn, casts = self._run_combo()
        # Turn 2 casts the permanent piece ({2} out of two Forests); the gate
        # still needs {2} for the instant, which turn 2 no longer has.
        self.assertEqual(casts[2], ["Piece Permanent"])
        self.assertEqual(by_turn[2]["comboLethal"], 0)
        # Turn 3 brings the pool to {3}. A Bear is affordable and would leave
        # {1}, so it is held back and the gate fires instead.
        self.assertEqual(casts[3], [])
        self.assertEqual(by_turn[3]["comboLethal"], 1)

    def test_filler_resumes_once_the_gate_has_fired(self):
        # comboLethal is sticky, so from turn 4 on there is nothing left to
        # protect and the Bears get cast again.
        _, casts = self._run_combo()
        self.assertEqual(casts[4], ["Bear 0"])

    # --- the combo gate with a startPiece ------------------------------------

    def _run_start_piece_combo(self, hand: list, library_top: list):
        """Pinned game for a start piece and its partner on turn 1.

        A free rock that adds {G}{G}{G} makes turn 1 a four-mana turn: the {1}
        start piece and the {2} partner both fit with {1} left over. A free
        cantrip can draw the partner mid-turn. Every other spell costs {9}, so
        nothing else competes for the mana. ``library_top`` is drawn first.
        """
        metadata = {
            "Forest": self._forest(),
            self.COMBO_COMMANDER: {
                "name": self.COMBO_COMMANDER,
                "type_line": "Legendary Creature — Human",
                "oracle_text": "", "mana_cost": "{9}", "cmc": 9,
                "colors": [], "color_identity": ["G"],
            },
            "Triple Rock": {
                "name": "Triple Rock", "type_line": "Artifact",
                "oracle_text": "{T}: Add {G}{G}{G}.", "mana_cost": "{0}", "cmc": 0,
                "colors": [], "color_identity": ["G"],
            },
            "Start Top": {
                "name": "Start Top", "type_line": "Artifact",
                "oracle_text": "", "mana_cost": "{1}", "cmc": 1,
                "colors": [], "color_identity": [],
            },
            "Partner Forge": {
                "name": "Partner Forge", "type_line": "Artifact",
                "oracle_text": "", "mana_cost": "{2}", "cmc": 2,
                "colors": [], "color_identity": [],
            },
            "Cantrip": {
                "name": "Cantrip", "type_line": "Sorcery",
                "oracle_text": "Draw a card.", "mana_cost": "{0}", "cmc": 0,
                "colors": [], "color_identity": [],
            },
        }
        fillers = [f"Filler {i}" for i in range(10)]
        for name in fillers:
            metadata[name] = {
                "name": name, "type_line": "Sorcery", "oracle_text": "",
                "mana_cost": "{9}", "cmc": 9, "colors": [], "color_identity": [],
            }
        decklist = (["Forest"] * 11
                    + ["Triple Rock", "Start Top", "Partner Forge", "Cantrip"]
                    + fillers)
        deck_data = {
            "decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist],
            "winConditions": [{
                "title": "Start Loop",
                "kind": "combo",
                "pieces": ["Start Top", "Partner Forge"],
                "startPiece": "Start Top",
            }],
        }
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, self.COMBO_COMMANDER, ["G"],
            self.COMBO_DECK_ID)
        # library.pop() draws from the end: library_top first, then a Forest
        # every turn.
        library = fillers + ["Forest"] * 10 + list(reversed(library_top))

        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish",
                          lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(
                decklist, context, 6)
        return by_turn, casts

    def test_start_piece_cast_before_its_partner_waits_a_turn(self):
        by_turn, casts = self._run_start_piece_combo(
            ["Forest", "Triple Rock", "Start Top", "Partner Forge"], [])
        # Cheapest line member first: the start piece lands before its partner.
        self.assertEqual(casts[1], ["Triple Rock", "Start Top", "Partner Forge"])
        # {1} is left over, but the start piece entered before its partner, so
        # the loop cannot be started this turn.
        self.assertEqual(by_turn[1]["comboLethal"], 0)
        # Turn 2: nothing else is cast and the start piece's {1} is available.
        self.assertEqual(casts[2], [])
        self.assertEqual(by_turn[2]["comboLethal"], 1)

    def test_partner_drawn_after_the_start_piece_waits_a_turn(self):
        # The turn-1 draw step takes a Forest, so the partner is not in hand
        # and the start piece is cast; the cantrip then draws the partner,
        # which is cast the same turn. The start piece entered before its
        # partner, so the loop waits a turn although {1} is left over, and
        # starts on turn 2 by paying the start piece again.
        by_turn, casts = self._run_start_piece_combo(
            ["Forest", "Triple Rock", "Start Top", "Cantrip"], ["Forest", "Partner Forge"])
        self.assertEqual(casts[1],
                         ["Triple Rock", "Start Top", "Cantrip", "Partner Forge"])
        self.assertEqual(by_turn[1]["comboLethal"], 0)
        self.assertEqual(casts[2], [])
        self.assertEqual(by_turn[2]["comboLethal"], 1)


class ComboStartPieceTests(unittest.TestCase):
    """A combo line's ``startPiece`` is cast to start the loop.

    Shaped on titan-convergence's Sensei's Divining Top loops (Commander
    Spellbook 985-5078-5705 and 5078-5642-5705, both ``manaNeeded`` {1}): the
    loop starts with a Top cast while the other pieces are out. A Top on the
    battlefield is free only when it was the last of the line's pieces to enter
    and it entered this turn; one out since an earlier turn pays its cost
    again; one that entered this turn before a partner cannot restart the loop
    that turn, and neither can a Top that only a return to the battlefield
    could deliver. Synthetic pieces: {1} start piece, {4} and {2} partners, a
    {3} unrelated artifact, a {2} recursion spell that returns a card to the
    battlefield, a {1} to-graveyard tutor (it supplies nothing while the
    graveyard is assumed) and a {2} to-hand tutor. Every board is built
    through ``resolve_cast_effects``, the path the goldfish uses to put a cast
    permanent on the battlefield, in the order listed.
    """

    TURN = 5
    COMMANDER = "Synthetic Commander"
    DECKLIST = [
        {"name": "Top Piece", **FIXTURE_ROLE},
        {"name": "Forge Piece", **FIXTURE_ROLE},
        {"name": "Raker Piece", **FIXTURE_ROLE},
        {"name": "Other Artifact", **FIXTURE_ROLE},
        {"name": "Reanimate Piece", "primary_role": "recursion", "recursion_mode": "to_battlefield"},
        {"name": "Entomb Piece", "primary_role": "tutor",
         "tutor_mode": "to_graveyard"},
        {"name": "Tutor Piece", "primary_role": "tutor"},
    ]
    WINCON = {
        "title": "Top Loop",
        "kind": "combo",
        "pieces": ["Top Piece", "Forge Piece", "Raker Piece"],
        "startPiece": "Top Piece",
    }
    PLAIN = {"title": "Top Loop", "kind": "combo",
             "pieces": ["Top Piece", "Forge Piece", "Raker Piece"]}
    # A second line that is never ready: nothing can supply Other Artifact.
    OTHER = {"title": "Other Loop", "kind": "combo",
             "pieces": ["Other Artifact", "Forge Piece"]}
    # A second start-piece line sharing the start piece.
    SECOND = {"title": "Second Loop", "kind": "combo",
              "pieces": ["Top Piece", "Other Artifact", "Raker Piece"],
              "startPiece": "Top Piece"}

    @staticmethod
    def _metadata() -> dict:
        def card(name, type_line, mana_cost, cmc):
            return {
                "name": name, "type_line": type_line, "oracle_text": "",
                "mana_cost": mana_cost, "cmc": cmc, "colors": [],
                "color_identity": [],
            }

        return {
            "Synthetic Commander": card("Synthetic Commander",
                                        "Legendary Creature — Eldrazi",
                                        "{9}", 9),
            "Top Piece": card("Top Piece", "Artifact", "{1}", 1),
            "Forge Piece": card("Forge Piece", "Artifact", "{4}", 4),
            "Raker Piece": card("Raker Piece", "Artifact", "{2}", 2),
            "Other Artifact": card("Other Artifact", "Artifact", "{3}", 3),
            "Reanimate Piece": card("Reanimate Piece", "Sorcery", "{2}", 2),
            "Entomb Piece": card("Entomb Piece", "Instant", "{1}", 1),
            "Tutor Piece": card("Tutor Piece", "Sorcery", "{2}", 2),
        }

    def _context(self, wincons: list) -> dict:
        deck_data = {
            "decklist": [dict(entry) for entry in self.DECKLIST],
            "winConditions": [dict(wincon) for wincon in wincons],
        }
        return exporter.build_goldfish_context(
            [entry["name"] for entry in self.DECKLIST], deck_data,
            self._metadata(), self.COMMANDER, ["G"], "synthetic-start-piece")

    def _board(self, context: dict, entries: list) -> list[dict]:
        """Resolve each (name, cast turn) onto the battlefield, in order."""
        permanents = []
        for name, cast_turn in entries:
            exporter.resolve_cast_effects(
                name, context["profiles"][name], cast_turn,
                exporter.GoldfishManaPool([]), [], [], permanents, [],
                context["profiles"], ["G"])
        return permanents

    EARLIER_BOARD = [("Top Piece", 3), ("Forge Piece", 4), ("Raker Piece", 4)]
    PARTNERS_OUT = [("Forge Piece", 4), ("Raker Piece", 4)]
    RAKER_MISSING = [("Top Piece", 3), ("Forge Piece", 3)]
    TOP_LAST_LAST_TURN = [("Forge Piece", 3), ("Raker Piece", 3), ("Top Piece", 4)]
    TOP_BEFORE_PARTNER = [("Raker Piece", 3), ("Top Piece", 5), ("Forge Piece", 5)]
    SPARE = 9

    # (label, win conditions, hand, battlefield [(name, cast turn)] in entry
    #  order, mana in the pool, ready). TURN is 5.
    READY_CASES = [
        ("start piece out since turn 3, empty pool",
         [WINCON], [], EARLIER_BOARD, 0, False),
        ("start piece out since turn 3, pool holds its {1}",
         [WINCON], [], EARLIER_BOARD, 1, True),
        ("start piece last to enter but on turn 4, empty pool",
         [WINCON], [], TOP_LAST_LAST_TURN, 0, False),
        ("start piece last to enter but on turn 4, pool holds its {1}",
         [WINCON], [], TOP_LAST_LAST_TURN, 1, True),
        ("start piece out since turn 3, a partner cast this turn, empty pool",
         [WINCON], [], [("Top Piece", 3), ("Raker Piece", 3), ("Forge Piece", 5)],
         0, False),
        ("start piece last to enter on turn 4, unrelated permanent cast this "
         "turn, empty pool",
         [WINCON], [], TOP_LAST_LAST_TURN + [("Other Artifact", 5)], 0, False),
        ("start piece cast this turn before a partner cast this turn, spare mana",
         [WINCON], [], TOP_BEFORE_PARTNER, SPARE, False),
        ("start piece cast this turn after both partners from turn 3, empty pool",
         [WINCON], [], [("Forge Piece", 3), ("Raker Piece", 3), ("Top Piece", 5)],
         0, True),
        ("start piece cast this turn after both partners cast this turn, "
         "empty pool",
         [WINCON], [], [("Forge Piece", 5), ("Raker Piece", 5), ("Top Piece", 5)],
         0, True),
        ("start piece cast this turn last, then an unrelated permanent cast "
         "this turn, empty pool",
         [WINCON], [], [("Forge Piece", 3), ("Raker Piece", 3), ("Top Piece", 5),
                        ("Other Artifact", 5)], 0, True),
        ("start piece cast this turn, {4} partner still in hand, spare mana",
         [WINCON], ["Forge Piece"], [("Raker Piece", 3), ("Top Piece", 5)],
         SPARE, False),
        ("start piece out since turn 3, {4} piece in hand, pool {4}",
         [WINCON], ["Forge Piece"], [("Top Piece", 3), ("Raker Piece", 4)], 4,
         False),
        ("start piece out since turn 3, {4} piece in hand, pool {5}",
         [WINCON], ["Forge Piece"], [("Top Piece", 3), ("Raker Piece", 4)], 5,
         True),
        ("start piece only reachable by reanimation, spare mana",
         [WINCON], ["Reanimate Piece"], PARTNERS_OUT, SPARE, False),
        ("start piece only reachable by to_graveyard tutor + reanimation, "
         "spare mana",
         [WINCON], ["Entomb Piece", "Reanimate Piece"], PARTNERS_OUT, SPARE,
         False),
        ("start piece by to_hand tutor, to_graveyard tutor also in hand, "
         "pool {2} + its {1}",
         [WINCON], ["Entomb Piece", "Reanimate Piece", "Tutor Piece"],
         PARTNERS_OUT, 3, True),
        ("start piece by to_hand tutor, to_graveyard tutor also in hand, "
         "pool holds only the {2} tutor",
         [WINCON], ["Entomb Piece", "Reanimate Piece", "Tutor Piece"],
         PARTNERS_OUT, 2, False),
        ("start piece out since turn 3, partner reanimated, pool {2} + its {1}",
         [WINCON], ["Reanimate Piece"], RAKER_MISSING, 3, True),
        ("start piece in hand, pool holds its {1}",
         [WINCON], ["Top Piece"], PARTNERS_OUT, 1, True),
        ("start piece in hand, empty pool",
         [WINCON], ["Top Piece"], PARTNERS_OUT, 0, False),
        ("start line plus a line without startPiece, start piece out since "
         "turn 3, empty pool",
         [WINCON, OTHER], [], EARLIER_BOARD, 0, False),
        ("start line plus a line without startPiece, start piece cast this "
         "turn last, empty pool",
         [WINCON, OTHER], [], [("Forge Piece", 3), ("Raker Piece", 3),
                               ("Top Piece", 5)], 0, True),
        ("first line refused, second line's start piece entered last, "
         "empty pool",
         [WINCON, SECOND], [], [("Raker Piece", 3), ("Other Artifact", 3),
                                ("Top Piece", 5), ("Forge Piece", 5)], 0, True),
        ("no startPiece, all pieces out since an earlier turn, empty pool",
         [PLAIN], [], EARLIER_BOARD, 0, True),
        ("no startPiece, Top cast this turn before a partner, empty pool",
         [PLAIN], [], TOP_BEFORE_PARTNER, 0, True),
        ("no startPiece, partner reanimated, pool holds exactly its {2}",
         [PLAIN], ["Reanimate Piece"], RAKER_MISSING, 2, True),
        ("no startPiece, partner reanimated, pool {1} short",
         [PLAIN], ["Reanimate Piece"], RAKER_MISSING, 1, False),
        # The to-graveyard tutor supplies nothing, and does not stand in the
        # way of the recursion spell alone, which pays {2}.
        ("no startPiece, to-graveyard tutor and recursion spell, pool exactly {2}",
         [PLAIN], ["Entomb Piece", "Reanimate Piece"], RAKER_MISSING, 2, True),
        ("no startPiece, to-graveyard tutor alone, spare mana",
         [PLAIN], ["Entomb Piece"], RAKER_MISSING, SPARE, False),
    ]

    def test_combo_ready_charges_a_start_piece_already_on_the_battlefield(self):
        for label, wincons, hand, board, mana, expected in self.READY_CASES:
            with self.subTest(label):
                context = self._context(wincons)
                ready = exporter.combo_ready_this_turn(
                    turn=self.TURN, hand=list(hand),
                    permanents=self._board(context, board),
                    combo_lines=context["comboLines"],
                    profiles=context["profiles"],
                    pool=exporter.GoldfishManaPool([frozenset({"G"})] * mana),
                    commander_name=self.COMMANDER)
                self.assertEqual(ready, expected)

    def test_extract_combo_lines_carries_the_start_piece(self):
        lines = self._context([self.WINCON])["comboLines"]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["startPiece"], "Top Piece")

    def test_extract_combo_lines_line_without_start_piece_has_none(self):
        lines = self._context([self.PLAIN])["comboLines"]
        self.assertEqual(len(lines), 1)
        self.assertIsNone(lines[0]["startPiece"])

    def test_extract_combo_lines_rejects_a_start_piece_outside_pieces(self):
        profiles = self._context([self.WINCON])["profiles"]
        deck_data = {"winConditions": [
            dict(self.WINCON, startPiece="Sensei's Divining Top")]}
        with self.assertRaisesRegex(ValueError, "'Top Loop'"):
            exporter.extract_combo_lines(deck_data, profiles)


class ComboLineMinXTests(unittest.TestCase):
    """A combo line's ``minX`` (owner-approved 2026-11-19): the X a piece with
    {X} in its cost is priced at, the cheapest direct cast with which the
    line's listed pieces work.

    Shaped on the-white-forge's Heliod, Sun-Crowned + Walking Ballista
    (priced at X = 2) and eternal-harvest's Walking Ballista + Mikaeus, the
    Unhallowed (X = 1). X Piece carries Walking Ballista's cost and text
    ({X}{X}: X = 2 costs 4 mana, X = 1 costs 2); a line piece with {X} is
    reserved (decision C), so the cast loop never casts it, as with Ballista. Partner
    Piece {3}, an unrelated {1} enchantment (the bargain object), a {2}
    to-hand tutor, a {1} to-graveyard tutor, a {2} recursion spell that
    returns a card to the battlefield and a {1} bargain tutor. The piece is
    priced at minX in hand, through a to-hand tutor and through the bargain
    tutor's paid route to the hand; a return to the battlefield, the
    to-graveyard tutor and the bargain free cast do not supply it. Every
    board is built through ``resolve_cast_effects``.
    """

    TURN = 5
    COMMANDER = "Synthetic Commander"
    BALLISTA_TEXT = ("This creature enters with X +1/+1 counters on it.\n{4}: Put a +1/+1 counter on "
                     "this creature.\nRemove a +1/+1 counter from this creature: It deals 1 damage "
                     "to any target.")
    DECKLIST = [
        {"name": "X Piece", **FIXTURE_ROLE},
        {"name": "Partner Piece", **FIXTURE_ROLE},
        {"name": "Other Enchantment", **FIXTURE_ROLE},
        {"name": "Tutor Piece", "primary_role": "tutor"},
        {"name": "Entomb Piece", "primary_role": "tutor", "tutor_mode": "to_graveyard"},
        {"name": "Reanimate Piece", "primary_role": "recursion", "recursion_mode": "to_battlefield"},
        {"name": "Beseech Piece", "primary_role": "tutor", "tutor_free_cast_via_bargain": True},
    ]
    MINX = {"title": "X Loop", "kind": "combo", "pieces": ["Partner Piece", "X Piece"],
            "minX": {"X Piece": 2}}
    MINX_1 = dict(MINX, minX={"X Piece": 1})
    PLAIN = {"title": "X Loop", "kind": "combo", "pieces": ["Partner Piece", "X Piece"]}
    # The X piece as the start piece: out since turn 4, its cost is paid again.
    START = dict(MINX, startPiece="X Piece")

    @classmethod
    def _metadata(cls) -> dict:
        def card(name, type_line, mana_cost, cmc, text=""):
            return {"name": name, "type_line": type_line, "oracle_text": text, "mana_cost": mana_cost,
                    "cmc": cmc, "colors": [], "color_identity": []}

        return {
            cls.COMMANDER: card(cls.COMMANDER, "Legendary Creature — Eldrazi", "{9}", 9),
            "X Piece": card("X Piece", "Artifact Creature — Construct", "{X}{X}", 0, cls.BALLISTA_TEXT),
            "Partner Piece": card("Partner Piece", "Artifact", "{3}", 3),
            "Other Enchantment": card("Other Enchantment", "Enchantment", "{1}", 1),
            "Tutor Piece": card("Tutor Piece", "Sorcery", "{2}", 2),
            "Entomb Piece": card("Entomb Piece", "Instant", "{1}", 1),
            "Reanimate Piece": card("Reanimate Piece", "Sorcery", "{2}", 2),
            "Beseech Piece": card("Beseech Piece", "Sorcery", "{1}", 1),
        }

    def _context(self, wincons: list) -> dict:
        deck_data = {"decklist": [dict(entry) for entry in self.DECKLIST],
                     "winConditions": [dict(wincon) for wincon in wincons]}
        return exporter.build_goldfish_context(
            [entry["name"] for entry in self.DECKLIST], deck_data, self._metadata(), self.COMMANDER,
            ["G"], "synthetic-min-x")

    def _board(self, context: dict, entries: list) -> list[dict]:
        permanents = []
        for name, cast_turn in entries:
            exporter.resolve_cast_effects(name, context["profiles"][name], cast_turn,
                                          exporter.GoldfishManaPool([]), [], [], permanents, [],
                                          context["profiles"], ["G"])
        return permanents

    PARTNER_OUT = [("Partner Piece", 3)]
    BARGAIN_BOARD = [("Partner Piece", 3), ("Other Enchantment", 3)]
    SPARE = 9

    # (label, win condition, hand, battlefield [(name, cast turn)], mana in
    #  the pool, ready). TURN is 5. Costs by hand: X Piece at X = 2 is 4 mana,
    # at X = 1 is 2 mana, at X = 0 nothing.
    READY_CASES = [
        ("minX 2, X piece in hand, pool 3", MINX, ["X Piece"], PARTNER_OUT, 3, False),
        ("minX 2, X piece in hand, pool 4", MINX, ["X Piece"], PARTNER_OUT, 4, True),
        ("minX 1, X piece in hand, pool 1", MINX_1, ["X Piece"], PARTNER_OUT, 1, False),
        ("minX 1, X piece in hand, pool 2", MINX_1, ["X Piece"], PARTNER_OUT, 2, True),
        ("minX 2, both pieces in hand, pool {3} + 4 - 1", MINX, ["X Piece", "Partner Piece"], [], 6, False),
        ("minX 2, both pieces in hand, pool {3} + 4", MINX, ["X Piece", "Partner Piece"], [], 7, True),
        ("minX 2, to-hand tutor, pool {2} + 4 - 1", MINX, ["Tutor Piece"], PARTNER_OUT, 5, False),
        ("minX 2, to-hand tutor, pool {2} + 4", MINX, ["Tutor Piece"], PARTNER_OUT, 6, True),
        ("minX 2, reanimation only, spare mana", MINX, ["Reanimate Piece"], PARTNER_OUT, SPARE, False),
        ("minX 2, to-graveyard tutor and reanimation, spare mana", MINX, ["Entomb Piece", "Reanimate Piece"],
         PARTNER_OUT, SPARE, False),
        # The bargain tutor's free cast (X = 0) does not supply the piece; its
        # paid route to the hand does, bargained or not: {1} + 4.
        ("minX 2, bargain tutor with an enchantment out, pool {1} + 4 - 1", MINX, ["Beseech Piece"],
         BARGAIN_BOARD, 4, False),
        ("minX 2, bargain tutor with an enchantment out, pool {1} + 4", MINX, ["Beseech Piece"],
         BARGAIN_BOARD, 5, True),
        ("minX 2, bargain tutor with nothing to bargain, pool {1} + 4", MINX, ["Beseech Piece"],
         PARTNER_OUT, 5, True),
        ("minX 2 start piece out since turn 4, pool 3", START, [], PARTNER_OUT + [("X Piece", 4)], 3, False),
        ("minX 2 start piece out since turn 4, pool 4", START, [], PARTNER_OUT + [("X Piece", 4)], 4, True),
        ("no minX, X piece in hand, empty pool", PLAIN, ["X Piece"], PARTNER_OUT, 0, True),
        ("no minX, to-hand tutor, pool {2}", PLAIN, ["Tutor Piece"], PARTNER_OUT, 2, True),
        ("no minX, reanimation, pool {2}", PLAIN, ["Reanimate Piece"], PARTNER_OUT, 2, True),
        ("no minX, reanimation, pool {1}", PLAIN, ["Reanimate Piece"], PARTNER_OUT, 1, False),
        # The to-graveyard tutor supplies nothing; the recursion spell alone pays {2}.
        ("no minX, to-graveyard tutor and reanimation, pool {2}", PLAIN,
         ["Entomb Piece", "Reanimate Piece"], PARTNER_OUT, 2, True),
        ("no minX, to-graveyard tutor and reanimation, pool {1}", PLAIN,
         ["Entomb Piece", "Reanimate Piece"], PARTNER_OUT, 1, False),
        # The missing piece is Partner Piece ({3}, mana value 3): bargained, the
        # bargain tutor casts it free with the enchantment as its object
        # (pool {1}); with no object it goes to the hand: {1} + {3}. The X
        # piece on the battlefield is a line piece, never the object.
        ("no minX, bargain tutor with an enchantment out, pool {1}", PLAIN, ["Beseech Piece"],
         [("X Piece", 3), ("Other Enchantment", 3)], 1, True),
        ("no minX, bargain tutor with nothing to bargain, pool {1}", PLAIN, ["Beseech Piece"],
         [("X Piece", 3)], 1, False),
        ("no minX, bargain tutor with nothing to bargain, pool {1} + {3}", PLAIN, ["Beseech Piece"],
         [("X Piece", 3)], 4, True),
    ]

    def test_the_gate_prices_an_x_piece_at_its_lines_min_x(self):
        for label, wincon, hand, board, mana, expected in self.READY_CASES:
            with self.subTest(label):
                context = self._context([wincon])
                ready = exporter.combo_ready_this_turn(
                    turn=self.TURN, hand=list(hand), permanents=self._board(context, board),
                    combo_lines=context["comboLines"], profiles=context["profiles"],
                    pool=exporter.GoldfishManaPool([frozenset({"G"})] * mana),
                    commander_name=self.COMMANDER)
                self.assertEqual(ready, expected)

    def test_extract_combo_lines_carries_min_x_and_the_priced_cost(self):
        line = self._context([self.MINX])["comboLines"][0]
        self.assertEqual(line["minX"], {"X Piece": 2})
        self.assertEqual([(cost["generic"], cost["total"]) for cost in line["costs"]], [(3, 3), (4, 4)])
        plain = self._context([self.PLAIN])["comboLines"][0]
        self.assertEqual((plain["minX"], [cost["total"] for cost in plain["costs"]]), ({}, [3, 0]))

    # (label, the win condition's changes, accepted). The deck holds Walking
    # Ballista ({X}{X}), Heliod, Sun-Crowned ({2}{W}), Endless One ({X}) and
    # Agadeem's Awakening // Agadeem, the Undercrypt ({X}{B}{B}{B} front),
    # listed by its full name; Hangarback Walker ({X}{X}) is a real card
    # outside the deck.
    AGADEEM = "Agadeem's Awakening // Agadeem, the Undercrypt"
    AGREEMENT_CASES = [
        ("pieces as a string", {"pieces": "Walking Ballista", "minX": {"Walking Ballista": 2}}, False),
        ("pieces as a number, with a startPiece and an empty map",
         {"pieces": 1, "startPiece": "Walking Ballista", "minX": {}}, False),
        ("the full name of a double-faced card with {X}",
         {"pieces": [AGADEEM, "Heliod, Sun-Crowned"], "minX": {AGADEEM: 1}}, True),
        ("a face name of a card the deck lists by its full name",
         {"pieces": ["Agadeem's Awakening", "Heliod, Sun-Crowned"], "minX": {"Agadeem's Awakening": 1}}, False),
        ("a valid map", {"minX": {"Walking Ballista": 2}}, True),
        ("an empty map", {"minX": {}}, True),
        ("an empty list", {"minX": []}, False),
        ("a list of names", {"minX": ["Walking Ballista"]}, False),
        ("a number", {"minX": 2}, False),
        ("on an entry with no kind", {"kind": None, "minX": {"Walking Ballista": 2}}, False),
        ("an {X} card in the deck, not one of the line's pieces", {"minX": {"Endless One": 1}}, False),
        ("a piece that is not in the deck", {"pieces": ["Walking Ballista", "Hangarback Walker"],
                                              "minX": {"Hangarback Walker": 1}}, False),
        ("a piece with no {X}", {"minX": {"Heliod, Sun-Crowned": 1}}, False),
        ("zero", {"minX": {"Walking Ballista": 0}}, False),
        ("negative", {"minX": {"Walking Ballista": -1}}, False),
        ("a string", {"minX": {"Walking Ballista": "2"}}, False),
        ("a boolean", {"minX": {"Walking Ballista": True}}, False),
        ("a float", {"minX": {"Walking Ballista": 2.0}}, False),
    ]

    def test_the_validator_and_the_exporter_accept_the_same_min_x(self):
        validator = importlib.import_module("scripts.validate_deck_json")
        costs = {"Walking Ballista": "{X}{X}", "Heliod, Sun-Crowned": "{2}{W}", "Endless One": "{X}",
                 "Hangarback Walker": "{X}{X}", "Synthetic Commander": "{9}"}
        types = {"Walking Ballista": "Artifact Creature — Construct",
                 "Heliod, Sun-Crowned": "Legendary Enchantment Creature — God",
                 "Endless One": "Creature — Eldrazi", "Hangarback Walker": "Artifact Creature — Construct",
                 "Synthetic Commander": "Legendary Creature — Eldrazi"}
        agadeem = self.AGADEEM
        index = validator.ScryfallNameIndex(
            dict({name: name for name in costs}, **{agadeem: agadeem, "Agadeem's Awakening": agadeem}),
            dict(costs, **{agadeem: "{X}{B}{B}{B}"}))
        # Both readers get the same deck: the exporter's profiles are every
        # card the deck lists, Agadeem's Awakening by its full name.
        decklist = ["Walking Ballista", "Heliod, Sun-Crowned", "Endless One", agadeem]
        metas = {name: {"type_line": types[name], "mana_cost": costs[name], "oracle_text": "", "colors": [],
                        "cmc": 0} for name in decklist[:3] + [self.COMMANDER]}
        metas[agadeem] = {"type_line": "Sorcery // Land", "mana_cost": "{X}{B}{B}{B} // ", "oracle_text": "",
                          "colors": ["B"], "cmc": 3, "layout": "modal_dfc",
                          "back_face": {"type_line": "Land", "oracle_text": "{T}: Add {B}."}}
        profiles = {name: exporter.build_goldfish_profile(name, meta, set(), None, ["W", "B"], self.COMMANDER)
                    for name, meta in metas.items()}
        for label, changes, accepted in self.AGREEMENT_CASES:
            with self.subTest(label):
                wincon = {"title": "Loop", "kind": "combo", "cards": ["Walking Ballista", "Heliod, Sun-Crowned"],
                          "pieces": ["Walking Ballista", "Heliod, Sun-Crowned"]}
                wincon.update(changes)
                deck = {"id": "test-deck", "commander": self.COMMANDER, "winConditions": [wincon],
                        "decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist]}
                with tempfile.TemporaryDirectory() as tmpdir:
                    deck_file = Path(tmpdir) / "deck.json"
                    deck_file.write_text(json.dumps(deck))
                    issues = validator.validate_deck_json([deck_file], index)
                try:
                    exporter.extract_combo_lines(deck, profiles)
                    exported = True
                except ValueError as error:
                    self.assertIn("'Loop'", str(error))
                    exported = False
                self.assertEqual(([issue.issue_type for issue in issues], exported),
                                 ([] if accepted else ["invalid_combo_line"], accepted))

    def test_the_cast_loop_holds_the_x_piece_cost_for_the_gate(self):
        """Pinned game. Turn 1-2: Forests and {1} fillers (the gate needs {3}
        + 4, out of reach). Turn 3: Partner Piece takes the three Forests; the
        gate is the X piece at X = 2, 4 mana, not payable. Turn 4: four
        Forests, a {1} filler in hand: casting it would leave 3, so it is held
        and the gate fires. Turn 5: the gate has fired; the filler is cast."""
        metadata = dict(self._metadata(), Forest=CastPriorityHoldTests._forest())
        fillers = [f"Filler {i}" for i in range(4)]
        bears = [f"Bear {i}" for i in range(10)]
        for name in fillers:
            metadata[name] = {"name": name, "type_line": "Sorcery", "oracle_text": "", "mana_cost": "{1}",
                              "cmc": 1, "colors": [], "color_identity": []}
        for name in bears:
            metadata[name] = {"name": name, "type_line": "Sorcery", "oracle_text": "", "mana_cost": "{9}",
                              "cmc": 9, "colors": [], "color_identity": []}
        hand = ["Forest", "X Piece", "Partner Piece"] + fillers
        library = bears + ["Forest"] * 8
        decklist = hand + library
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in decklist],
                     "winConditions": [dict(self.MINX)]}
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER, ["G"],
                                                  "synthetic-min-x")
        self.assertIn("X Piece", context["reservedPieces"])
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", lambda *_: (list(library), list(hand))), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual([casts[turn] for turn in (1, 2, 3, 4, 5)],
                         [["Filler 0"], ["Filler 1", "Filler 2"], ["Partner Piece"], [], ["Filler 3"]])
        self.assertEqual([by_turn[turn]["comboLethal"] for turn in (3, 4)], [0, 1])


class ComboLineFieldTests(unittest.TestCase):
    """The combo-line corrections' fields (owner decision 27, approved
    2026-11-25), read by combo_line_costs on turn 6: readyPieces and the
    commander rule (decision 1), readyHaste (1b), castFromHand and
    needsCreature (2), list entries in pieces (6), the cards a list entry or
    a KEY_COMBOS slot flagged noPriority names are not line members (6b),
    and extraCost (7). Each line is shaped on its deck-file block (W4, W8,
    W9, W15, W17, W22) and each expected cost is a probe of the plan's
    evidence (controls-and-probes.md) or worked from the printed costs in
    data/card-metadata.json: Heartless Hidetsugu {3}{R}{R}, Lightning Greaves
    equip {0}, Swiftfoot Boots equip {1}, Twinflame {1}{R}, Sublime Epiphany
    {4}{U}{U}, Dualcaster Mage {1}{R}{R}, Conspicuous Snoop {R}{R}, Goblin
    Recruiter {1}{R}, Expedite and Crimson Wisps {R}, Heliod, Sun-Crowned
    {2}{W}, Walking Ballista {X}{X}, Zulaport Cutthroat {1}{B}, Demonic Tutor
    {1}{B}, Sword of Feast and Famine {3}. A board is put on the battlefield
    through resolve_cast_effects, each card on the turn it names. Made up:
    Probe Field Commander, a {9} creature of no use here."""

    TURN = 6
    COMMANDER = "Probe Field Commander"
    GANDALF = "Gandalf, Party Guest"
    CAPTAIN = "Captain America, First Avenger"
    COLORS = ["W", "U", "B", "R", "G"]
    SYNTHETIC = {COMMANDER: {"type_line": "Legendary Creature — Human", "mana_cost": "{9}", "cmc": 9.0,
                             "oracle_text": "", "colors": []}}
    TAGS = {
        "Demonic Tutor": {"primary_role": "tutor", "tutor_targets": ["any"]},
        "Fabricate": {"primary_role": "tutor", "tutor_targets": ["artifact"]},
        "Whir of Invention": {"primary_role": "tutor", "tutor_targets": ["artifact"], "tutor_mv_cap": "X",
                              "tutor_mode": "to_battlefield"},
        "Beseech the Mirror": {"primary_role": "tutor", "tutor_targets": ["any"],
                               "tutor_free_cast_via_bargain": True},
        "Diabolic Intent": {"primary_role": "tutor", "tutor_targets": ["any"],
                            "tutor_extra_cost": "sacrifice-creature"},
        "Reanimate": {"primary_role": "recursion", "recursion_targets": ["creature"],
                      "recursion_mode": "to_battlefield"},
    }

    HIDETSUGU, SOLPHIM = "Heartless Hidetsugu", "Solphim, Mayhem Dominus"
    W4 = {"title": "W4", "kind": "combo", "pieces": [HIDETSUGU, SOLPHIM], "readyPieces": [HIDETSUGU],
          "readyHaste": {"equip": {"Lightning Greaves": "{0}", "Swiftfoot Boots": "{1}"}}}
    W4_PLAIN = {"title": "W4", "kind": "combo", "pieces": [HIDETSUGU, SOLPHIM]}
    W9 = {"title": "W9", "kind": "combo", "pieces": [["Twinflame", "Sublime Epiphany"], "Dualcaster Mage"],
          "castFromHand": ["Dualcaster Mage"], "needsCreature": {"count": 1}}
    W9_PLAIN = {"title": "W9", "kind": "combo", "pieces": ["Twinflame", "Dualcaster Mage"]}
    SNOOP, RECRUITER, TREMORS = "Conspicuous Snoop", "Goblin Recruiter", "Impact Tremors"
    W22 = {"title": "W22", "kind": "combo", "pieces": [SNOOP, RECRUITER, TREMORS], "readyPieces": [SNOOP],
           "readyHaste": {"static": ["Goblin Chieftain", "Howlsquad Heavy"],
                          "instant": {"Expedite": "{R}", "Crimson Wisps": "{R}"}},
           "castFromHand": [RECRUITER]}
    # Two ready pieces, two haste instants: an instant hastes one piece.
    TWO_READY = {"title": "Two ready", "kind": "combo", "pieces": [SNOOP, RECRUITER, TREMORS],
                 "readyPieces": [SNOOP, RECRUITER],
                 "readyHaste": {"instant": {"Expedite": "{R}", "Crimson Wisps": "{R}"}}}
    HELIOD, BALLISTA = "Heliod, Sun-Crowned", "Walking Ballista"
    W17 = {"title": "W17", "kind": "combo", "pieces": [HELIOD, BALLISTA], "minX": {BALLISTA: 2},
           "extraCost": "{1}{W}"}
    W17_PLAIN = {"title": "W17", "kind": "combo", "pieces": [HELIOD, BALLISTA], "minX": {BALLISTA: 2}}
    SWORD, ASSAULT = "Sword of Feast and Famine", "Aggravated Assault"
    W15_PLAIN = {"title": "W15", "kind": "combo", "pieces": [SWORD, ASSAULT, CAPTAIN]}
    W15 = dict(W15_PLAIN, readyPieces=[CAPTAIN],
               readyHaste={"static": ["Dalakos, Crafter of Wonders"], "equip": {"Lightning Greaves": "{0}"}})
    MIKAEUS, BLOOD, ZULAPORT = "Mikaeus, the Unhallowed", "Blood Artist", "Zulaport Cutthroat"
    W8 = {"title": "W8", "kind": "combo", "pieces": [BALLISTA, MIKAEUS, [BLOOD, ZULAPORT]], "minX": {BALLISTA: 1}}

    def context(self, lines, extra=(), commander=COMMANDER, combos=None, deck_id="synthetic-fields") -> dict:
        """A deck of every card the lines name (pieces, list cards, haste
        sources) and ``extra``, the commander apart."""
        names = list(extra)
        for line in lines:
            for entry in line["pieces"]:
                names += entry if isinstance(entry, list) else [entry]
            for sources in line.get("readyHaste", {}).values():
                names += list(sources)
        for combo in combos or []:
            names += [member for slot in exporter.combo_slot_lists(combo) for member in slot]
        names = [name for name in dict.fromkeys(names) if name != commander]
        metadata = {name: self.SYNTHETIC.get(name) or FLEET_METADATA[name] for name in names + [commander]}
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **self.TAGS.get(name, {})) for name in names],
                     "winConditions": [dict(line) for line in lines]}
        with patch.dict(exporter.KEY_COMBOS, {deck_id: combos or []}):
            return exporter.build_goldfish_context(names, deck_data, metadata, commander, self.COLORS, deck_id)

    def board(self, context, entries) -> list[dict]:
        """Each (name, turn) onto the battlefield: a land as the land drop
        puts it (put_land_onto_battlefield), any other card as a cast."""
        permanents = []
        for name, turn in entries:
            if context["profiles"][name]["isLand"]:
                exporter.put_land_onto_battlefield(name, turn, False, permanents, [], context["profiles"],
                                                   self.COLORS)
                continue
            exporter.resolve_cast_effects(name, context["profiles"][name], turn, exporter.GoldfishManaPool([]), [], [],
                                          permanents, [], context["profiles"], self.COLORS)
        return permanents

    def totals(self, lines, hand, board, commander=COMMANDER) -> list[int]:
        """The totals of every cost combo_line_costs gives, sorted."""
        context = self.context(lines, list(hand) + [name for name, _ in board], commander)
        return sorted(cost["total"] for cost in exporter.combo_line_costs(
            self.TURN, list(hand), self.board(context, board), context["comboLines"], context["profiles"],
            commander))

    def check(self, cases, commander=COMMANDER) -> None:
        for label, lines, hand, board, expected in cases:
            with self.subTest(label):
                self.assertEqual(self.totals(lines, hand, board, commander), expected)

    def test_a_ready_piece_counts_out_since_the_turn_began_or_with_listed_haste(self):
        w4, plain = [self.W4], [self.W4_PLAIN]
        hidetsugu, solphim = self.HIDETSUGU, self.SOLPHIM
        self.check([
            ("W4 both out since an earlier turn: ready, 0", w4, [], [(hidetsugu, 5), (solphim, 4)], [0]),
            ("W4 Hidetsugu entered this turn, no haste: not ready", w4, [], [(hidetsugu, 6), (solphim, 4)], []),
            ("W4 Hidetsugu in hand, no haste: not ready", w4, [hidetsugu], [(solphim, 4)], []),
            ("W4 Hidetsugu entered this turn, Lightning Greaves out: ready, equip {0}", w4, [],
             [(hidetsugu, 6), (solphim, 4), ("Lightning Greaves", 3)], [0]),
            ("W4 Hidetsugu in hand, Swiftfoot Boots out: {3}{R}{R} + equip {1}", w4, [hidetsugu],
             [(solphim, 4), ("Swiftfoot Boots", 3)], [6]),
            ("W4 Hidetsugu in hand, both Equipment out: the cheaper equip, {0}", w4, [hidetsugu],
             [(solphim, 4), ("Lightning Greaves", 3), ("Swiftfoot Boots", 3)], [5]),
            ("W4 Hidetsugu in hand, Lightning Greaves in hand only: not ready", w4, [hidetsugu, "Lightning Greaves"],
             [(solphim, 4)], []),
            # Control: the same board with no readyPieces.
            ("W4 without the field, Hidetsugu entered this turn: ready, 0", plain, [],
             [(hidetsugu, 6), (solphim, 4)], [0]),
        ])

    def test_a_haste_instant_is_paid_and_hastes_one_piece(self):
        w22, two = [self.W22], [self.TWO_READY]
        snoop, recruiter, tremors = self.SNOOP, self.RECRUITER, self.TREMORS
        self.check([
            ("W22 Snoop out since an earlier turn, Recruiter in hand: {1}{R}", w22, [recruiter],
             [(snoop, 4), (tremors, 5)], [2]),
            ("W22 Snoop entered this turn, no haste: not ready", w22, [recruiter], [(snoop, 6), (tremors, 5)], []),
            ("W22 Snoop entered this turn, Goblin Chieftain out: static, 2", w22, [recruiter],
             [(snoop, 6), (tremors, 5), ("Goblin Chieftain", 5)], [2]),
            ("W22 Snoop and Expedite in hand: {R}{R} + {1}{R} + {R}", w22, [recruiter, snoop, "Expedite"],
             [(tremors, 5)], [5]),
            ("two ready pieces in hand, one haste instant: not ready", two, [recruiter, snoop, "Expedite"],
             [(tremors, 5)], []),
            ("two ready pieces in hand, two haste instants: {R}{R} + {1}{R} + {R} + {R}", two,
             [recruiter, snoop, "Expedite", "Crimson Wisps"], [(tremors, 5)], [6]),
        ])

    def test_a_cast_piece_counts_only_cast_with_a_creature_to_target(self):
        w9, plain = [self.W9], [self.W9_PLAIN]
        gandalf = self.GANDALF
        self.check([
            ("W9 Dualcaster on the battlefield, Twinflame in hand: not ready", w9, ["Twinflame"],
             [("Dualcaster Mage", 5), (gandalf, 4)], []),
            ("W9 both in hand, no creature to target: not ready", w9, ["Twinflame", "Dualcaster Mage"], [], []),
            ("W9 both in hand, the commander out to target: {1}{R} + {1}{R}{R}", w9,
             ["Twinflame", "Dualcaster Mage"], [(gandalf, 4)], [5]),
            ("W9 Sublime Epiphany route, a creature out: {4}{U}{U} + {1}{R}{R}", w9,
             ["Sublime Epiphany", "Dualcaster Mage"], [(gandalf, 4)], [9]),
            ("W9 both spells and Dualcaster in hand, a creature out: one line per choice", w9,
             ["Twinflame", "Sublime Epiphany", "Dualcaster Mage"], [(gandalf, 4)], [5, 9]),
            # Controls: the same boards with neither field.
            ("W9 without the fields, Dualcaster on the battlefield: {1}{R}", plain, ["Twinflame"],
             [("Dualcaster Mage", 5), (gandalf, 4)], [2]),
            ("W9 without the fields, both in hand, no creature: {1}{R} + {1}{R}{R}", plain,
             ["Twinflame", "Dualcaster Mage"], [], [5]),
        ], commander=gandalf)
        context = self.context([self.W9], commander=gandalf)
        self.assertEqual(("Dualcaster Mage" in context["handOnlyPieces"],
                          "Dualcaster Mage" in context["reservedPieces"]), (True, True))

    def test_a_cast_piece_is_never_supplied_onto_the_battlefield_or_by_a_bargained_cast(self):
        # Sword of Feast and Famine, an artifact of mana value 3: Fabricate
        # finds it to the hand, Whir of Invention onto the battlefield,
        # Beseech the Mirror to the hand or, bargained, cast free.
        tutors = ["Fabricate", "Whir of Invention", "Beseech the Mirror"]
        plain = {"title": "Sword line", "kind": "combo", "pieces": [self.SWORD, self.ASSAULT]}
        routes = {}
        for label, line in (("plain", plain), ("cast", dict(plain, castFromHand=[self.SWORD]))):
            context = self.context([line], tutors)
            routes[label] = sorted((option["card"], option["route"])
                                   for option in context["comboLines"][0]["deliveries"][self.SWORD])
        self.assertEqual(routes, {
            "plain": [("Beseech the Mirror", "bargain"), ("Beseech the Mirror", "hand"), ("Fabricate", "hand"),
                      ("Whir of Invention", "battlefield")],
            "cast": [("Beseech the Mirror", "hand"), ("Fabricate", "hand")]})

    def test_extra_cost_is_charged_each_time_the_line_counts(self):
        heliod, ballista = self.HELIOD, self.BALLISTA
        self.check([
            ("W17 both out since an earlier turn: {1}{W}", [self.W17], [], [(heliod, 4), (ballista, 5)], [2]),
            ("W17 both in hand: {2}{W} + X = 2 {4} + {1}{W}", [self.W17], [heliod, ballista], [], [9]),
            ("W17 without the field, both out: 0", [self.W17_PLAIN], [], [(heliod, 4), (ballista, 5)], [0]),
        ])
        context = self.context([self.W17])
        for mana, expected in (("WW" + "C" * 7, True), ("WW" + "C" * 6, False)):
            with self.subTest(pool=mana):
                self.assertEqual(exporter.combo_ready_this_turn(
                    turn=self.TURN, hand=[heliod, ballista], permanents=[], combo_lines=context["comboLines"],
                    profiles=context["profiles"], pool=exporter.GoldfishManaPool([frozenset({c}) for c in mana]),
                    commander_name=self.COMMANDER), expected)
        # An extra cost and an equip cost with a hybrid and a Phyrexian
        # symbol (owner decision 2026-11-30): a hybrid symbol is one mana that
        # either of its colours pays, a Phyrexian one is paid with 2 life, free
        # in mana. {1}{W/U}{B/P} is {1} and one white or blue mana; {G/W}{R/P}
        # is one green or white mana.
        hybrid = self.context([dict(self.W17, extraCost="{1}{W/U}{B/P}")])
        hybrid_board = self.board(hybrid, [(heliod, 4), (ballista, 5)])
        equip = self.context([dict(self.W4, readyHaste={"equip": {"Lightning Greaves": "{G/W}{R/P}"}})])
        equip_board = self.board(equip, [(self.HIDETSUGU, 6), (self.SOLPHIM, 4), ("Lightning Greaves", 3)])
        for label, priced, board, mana, expected in (
                ("extra cost {1}{W/U}{B/P}, pool C", hybrid, hybrid_board, "C", False),
                ("extra cost {1}{W/U}{B/P}, pool CW", hybrid, hybrid_board, "CW", True),
                ("extra cost {1}{W/U}{B/P}, pool CU", hybrid, hybrid_board, "CU", True),
                ("extra cost {1}{W/U}{B/P}, pool CB", hybrid, hybrid_board, "CB", False),
                ("extra cost {1}{W/U}{B/P}, empty pool", hybrid, hybrid_board, "", False),
                ("equip {G/W}{R/P}, empty pool", equip, equip_board, "", False),
                ("equip {G/W}{R/P}, pool G", equip, equip_board, "G", True),
                ("equip {G/W}{R/P}, pool R", equip, equip_board, "R", False)):
            with self.subTest(label):
                self.assertEqual(exporter.combo_ready_this_turn(
                    turn=self.TURN, hand=[], permanents=board, combo_lines=priced["comboLines"],
                    profiles=priced["profiles"], pool=exporter.GoldfishManaPool([frozenset({c}) for c in mana]),
                    commander_name=self.COMMANDER), expected)
        # Both pieces out: the extra cost is {1}{W}, not two of any mana.
        out = self.board(context, [(heliod, 4), (ballista, 5)])
        for mana, expected in (("CC", False), ("WC", True)):
            with self.subTest(pool=mana, board="both out"):
                self.assertEqual(exporter.combo_ready_this_turn(
                    turn=self.TURN, hand=[], permanents=out, combo_lines=context["comboLines"],
                    profiles=context["profiles"], pool=exporter.GoldfishManaPool([frozenset({c}) for c in mana]),
                    commander_name=self.COMMANDER), expected)

    def test_a_commander_piece_is_never_supplied_by_a_tutor_or_recursion_card(self):
        captain, sword, assault = self.CAPTAIN, self.SWORD, self.ASSAULT
        context = self.context([self.W15_PLAIN], ["Demonic Tutor"], commander=captain)
        deliveries = context["comboLines"][0]["deliveries"]
        self.assertEqual(([option["card"] for option in deliveries[captain]],
                          [option["card"] for option in deliveries[sword]]), ([], ["Demonic Tutor"]))
        # A recursion card neither: Reanimate returns a creature card to the
        # battlefield, Heartless Hidetsugu in a second line (the control),
        # never the commander.
        context = self.context([self.W15_PLAIN, self.W4_PLAIN], ["Reanimate"], commander=captain)
        deliveries = {piece: [option["card"] for option in options]
                      for line in context["comboLines"] for piece, options in line["deliveries"].items()}
        self.assertEqual((deliveries[captain], deliveries[self.HIDETSUGU]), ([], ["Reanimate"]))
        self.check([
            ("Captain America in the command zone, Demonic Tutor in hand: not ready", [self.W15_PLAIN],
             ["Demonic Tutor"], [(sword, 4), (assault, 4)], []),
            # Control: Demonic Tutor finds the Sword, {1}{B} + {3}.
            ("Captain America out, the Sword found by Demonic Tutor", [self.W15_PLAIN], ["Demonic Tutor"],
             [(captain, 4), (assault, 4)], [5]),
            # The commander as a ready piece: the record its cast leaves.
            ("W15 Captain America entered this turn, no haste: not ready", [self.W15], [],
             [(sword, 4), (assault, 4), (captain, 6)], []),
            ("W15 Captain America entered this turn, Dalakos out: ready, 0", [self.W15], [],
             [(sword, 4), (assault, 4), ("Dalakos, Crafter of Wonders", 5), (captain, 6)], [0]),
            ("W15 Captain America out since an earlier turn: ready, 0", [self.W15], [],
             [(sword, 4), (assault, 4), (captain, 5)], [0]),
        ], commander=captain)

    # A line with a creature to target, shaped on W9 (Twinflame {1}{R}, the
    # cast piece Dualcaster Mage {1}{R}{R}).
    TARGET = {"title": "Target", "kind": "combo", "pieces": ["Twinflame", "Dualcaster Mage"],
              "castFromHand": ["Dualcaster Mage"], "needsCreature": {"count": 1}}

    def test_one_card_fills_one_role_and_the_cheapest_haste_counts(self):
        """Owner decision 27, round-1 review: a haste source the line relies
        on is no extra cost's object, one Equipment hastes one piece, a static
        grant any number, a creature to target is no extra cost's object, and
        of the listed sources the cheapest payable counts. Beseech the Mirror
        {1}{B}{B}{B}, bargained, casts Solphim (mana value 4) free; Diabolic
        Intent {1}{B} sacrifices a creature; Kaldra Compleat equip {7};
        Expedite {R}."""
        hidetsugu, solphim = self.HIDETSUGU, self.SOLPHIM
        greaves, boots, kaldra = "Lightning Greaves", "Swiftfoot Boots", "Kaldra Compleat"
        two_equip = {"title": "Two ready", "kind": "combo", "pieces": [hidetsugu, solphim],
                     "readyPieces": [hidetsugu, solphim], "readyHaste": {"equip": {greaves: "{0}", boots: "{1}"}}}
        two_static = dict(two_equip, readyHaste={"static": ["Goblin Chieftain"]})
        kaldra_line = dict(self.W4, readyHaste={"equip": {greaves: "{0}", boots: "{1}", kaldra: "{7}"},
                                                "instant": {"Expedite": "{R}"}})
        target = [self.TARGET]
        self.check([
            ("Greaves hastes Hidetsugu and is the only bargain object: Beseech by its paid route, "
             "{1}{B}{B}{B} + {2}{R}{R}", [self.W4], ["Beseech the Mirror"], [(hidetsugu, 6), (greaves, 3)], [8]),
            ("Boots out too: Greaves hastes, Boots is bargained, {1}{B}{B}{B}", [self.W4], ["Beseech the Mirror"],
             [(hidetsugu, 6), (greaves, 3), (boots, 3)], [4]),
            ("Hammer of Purphoros hastes Hidetsugu and is the only bargain object: {1}{B}{B}{B} + {2}{R}{R}",
             [dict(self.W4, readyHaste={"static": ["Hammer of Purphoros"]})], ["Beseech the Mirror"],
             [(hidetsugu, 6), ("Hammer of Purphoros", 3)], [8]),
            ("Hidetsugu out since turn 5: Hammer of Purphoros is bargained, {1}{B}{B}{B}",
             [dict(self.W4, readyHaste={"static": ["Hammer of Purphoros"]})], ["Beseech the Mirror"],
             [(hidetsugu, 5), ("Hammer of Purphoros", 3)], [4]),
            ("two ready pieces, one Equipment: not ready", [two_equip], [], [(hidetsugu, 6), (solphim, 6), (greaves, 3)],
             []),
            ("two ready pieces, two Equipment: equip {0} + equip {1}", [two_equip], [],
             [(hidetsugu, 6), (solphim, 6), (greaves, 3), (boots, 3)], [1]),
            ("two ready pieces, one static grant hastes both: 0", [two_static], [],
             [(hidetsugu, 6), (solphim, 6), ("Goblin Chieftain", 5)], [0]),
            ("Kaldra Compleat out, Expedite in hand: equip {7} or {R}, both kept", [kaldra_line], ["Expedite"],
             [(hidetsugu, 6), (solphim, 4), (kaldra, 3)], [1, 7]),
            ("the sole creature is the target: Diabolic Intent sacrifices nothing", target,
             ["Dualcaster Mage", "Diabolic Intent"], [(self.BLOOD, 4)], []),
            ("two creatures, one sacrificed, one the target: {1}{B} + {1}{R} + {1}{R}{R}", target,
             ["Dualcaster Mage", "Diabolic Intent"], [(self.BLOOD, 4), (self.ZULAPORT, 4)], [7]),
        ])
        context = self.context([kaldra_line], ["Expedite"])
        board = self.board(context, [(hidetsugu, 6), (solphim, 4), (kaldra, 3)])
        self.assertTrue(exporter.combo_ready_this_turn(
            turn=self.TURN, hand=["Expedite"], permanents=board, combo_lines=context["comboLines"],
            profiles=context["profiles"], pool=exporter.GoldfishManaPool([frozenset({"R"})]),
            commander_name=self.COMMANDER))

    def test_the_creature_to_target_and_a_cast_piece_on_the_battlefield(self):
        """needsCreature counts a creature on the battlefield by its face
        there: a land creature (Dryad Arbor) counts, a Theros god only at its
        devotion (Heliod, Sun-Crowned: five white; Heliod {2}{W}, Cathars'
        Crusade {3}{W}{W}, Gift of Immortality {2}{W}: four; Angelic Renewal
        {1}{W}: five), a piece of the line never. A cast piece on the
        battlefield never counts, a start piece that entered this turn last
        included (Sensei's Divining Top {1}, Echoes of Eternity, Glaring
        Fleshraker)."""
        target, both = [self.TARGET], ["Twinflame", "Dualcaster Mage"]
        epiphany_artist = [{"title": "Own piece", "kind": "combo", "pieces": ["Sublime Epiphany", "Storm-Kiln Artist"],
                            "needsCreature": {"count": 1}}]
        enchantments = [("Heliod, Sun-Crowned", 4), ("Cathars' Crusade", 4), ("Gift of Immortality", 4)]
        top = [{"title": "Echoes", "kind": "combo",
                "pieces": ["Sensei's Divining Top", "Echoes of Eternity", "Glaring Fleshraker"],
                "startPiece": "Sensei's Divining Top", "castFromHand": ["Sensei's Divining Top"]}]
        self.check([
            ("Dryad Arbor, a land creature, the only target: {1}{R} + {1}{R}{R}", target, both,
             [("Dryad Arbor", 4)], [5]),
            ("the only creature is a piece of the line: not ready", epiphany_artist, ["Sublime Epiphany"],
             [("Storm-Kiln Artist", 4)], []),
            ("another creature out: {4}{U}{U}", epiphany_artist, ["Sublime Epiphany"],
             [("Storm-Kiln Artist", 4), (self.BLOOD, 4)], [6]),
            ("Heliod below its devotion is no creature: not ready", target, both, enchantments, []),
            ("Heliod at its devotion: {1}{R} + {1}{R}{R}", target, both, enchantments + [("Angelic Renewal", 4)], [5]),
            ("a cast start piece that entered this turn last: not ready", top, [],
             [("Echoes of Eternity", 3), ("Glaring Fleshraker", 3), ("Sensei's Divining Top", 6)], []),
            ("the cast start piece in hand: {1}", top, ["Sensei's Divining Top"],
             [("Echoes of Eternity", 3), ("Glaring Fleshraker", 3)], [1]),
        ])

    def test_a_list_entry_is_one_line_per_choice(self):
        ballista, mikaeus, blood, zulaport = self.BALLISTA, self.MIKAEUS, self.BLOOD, self.ZULAPORT
        self.check([
            ("W8 Blood Artist out, Ballista in hand: X = 1, {2}", [self.W8], [ballista],
             [(mikaeus, 4), (blood, 4)], [2]),
            ("W8 Zulaport in hand: {2} + {1}{B}", [self.W8], [ballista, zulaport], [(mikaeus, 4)], [4]),
            ("W8 no payoff: not ready", [self.W8], [ballista], [(mikaeus, 4)], []),
            ("W8 both payoffs out: one line each", [self.W8], [ballista], [(mikaeus, 4), (blood, 4), (zulaport, 4)],
             [2, 2]),
        ])
        lines = self.context([self.W8, self.W9], commander=self.GANDALF)["comboLines"]
        self.assertEqual([(line["pieces"], line["minX"]) for line in lines], [
            ([ballista, mikaeus, blood], {ballista: 1}), ([ballista, mikaeus, zulaport], {ballista: 1}),
            (["Twinflame", "Dualcaster Mage"], {}), (["Sublime Epiphany", "Dualcaster Mage"], {})])
        # A minX key in a list prices that card only in the lines that choose it.
        listed = {"title": "Listed X", "kind": "combo", "pieces": [[ballista, "Stonecoil Serpent"], self.HELIOD],
                  "minX": {ballista: 2}}
        lines = self.context([listed])["comboLines"]
        self.assertEqual([(line["pieces"], line["minX"], [cost["total"] for cost in line["costs"]])
                          for line in lines],
                         [([ballista, self.HELIOD], {ballista: 2}, [4, 3]),
                          (["Stonecoil Serpent", self.HELIOD], {}, [0, 3])])

    def test_alternatives_and_no_priority_slots_are_not_line_members(self):
        def sets(context, card):
            return tuple(card in context[key] for key in ("lineMembers", "mulliganKeep", "imprintKeep",
                                                           "handOnlyPieces"))

        fury = {"title": "W12", "kind": "combo", "pieces": ["Fury Storm", "Storm-Kiln Artist", "Twinflame"]}
        w9 = self.context([self.W9], commander=self.GANDALF)
        both = self.context([self.W9, fury], commander=self.GANDALF)
        w8 = self.context([self.W8])
        k22 = {"name": "K22", "slots": [["Fury Storm"], ["Storm-Kiln Artist"],
                                        {"members": ["Twinflame"], "noPriority": True}], "requiresCommander": True}
        slot = self.context([], commander=self.GANDALF, combos=[k22])
        plain_slot = self.context([], commander=self.GANDALF, combos=[dict(k22, slots=[
            ["Fury Storm"], ["Storm-Kiln Artist"], ["Twinflame"]])])
        self.assertEqual({
            "W9 Twinflame, a list card": sets(w9, "Twinflame"),
            "W9 Sublime Epiphany, a list card": sets(w9, "Sublime Epiphany"),
            "W9 Dualcaster Mage, a plain piece": sets(w9, "Dualcaster Mage"),
            "Twinflame, a list card in W9 and a plain piece in W12": sets(both, "Twinflame"),
            "Sublime Epiphany beside W12": sets(both, "Sublime Epiphany"),
            "W8 Zulaport Cutthroat, a permanent list card": sets(w8, self.ZULAPORT),
            "K22 Twinflame in a noPriority slot": sets(slot, "Twinflame"),
            "K22 Storm-Kiln Artist in a plain slot": sets(slot, "Storm-Kiln Artist"),
            "K22 Twinflame in a plain slot": sets(plain_slot, "Twinflame"),
        }, {
            "W9 Twinflame, a list card": (False, False, False, True),
            "W9 Sublime Epiphany, a list card": (False, False, False, True),
            "W9 Dualcaster Mage, a plain piece": (True, True, True, True),
            "Twinflame, a list card in W9 and a plain piece in W12": (True, True, True, True),
            "Sublime Epiphany beside W12": (False, False, False, True),
            "W8 Zulaport Cutthroat, a permanent list card": (False, False, False, False),
            "K22 Twinflame in a noPriority slot": (False, False, False, True),
            "K22 Storm-Kiln Artist in a plain slot": (True, True, True, False),
            "K22 Twinflame in a plain slot": (True, True, True, True),
        })

    def test_an_alternative_kept_in_the_hand_has_no_imprint_protection(self):
        """Chrome Mox ("you may exile a nonartifact, nonland card from your
        hand") through imprint_choice: Torment of Hailfire ({X}{B}{B}, kept in
        the hand) named only in a noPriority slot, or Twinflame ({1}{R}, a
        sorcery) named only in a list entry, can be exiled; named plainly by
        another line or slot, it cannot."""
        mox = "Chrome Mox"
        torment_slot = {"name": "K19", "requiresCommander": False, "slots": [
            ["Sprout Swarm"], {"members": ["Witherbloom Apprentice", "Exsanguinate", "Torment of Hailfire"],
                               "noPriority": True}]}
        plain_slot = dict(torment_slot, slots=[["Sprout Swarm"],
                                               ["Witherbloom Apprentice", "Exsanguinate", "Torment of Hailfire"]])
        fury = {"title": "W12", "kind": "combo", "pieces": ["Fury Storm", "Storm-Kiln Artist", "Twinflame"]}

        def choice(lines, combos, card):
            context = self.context(lines, [mox, card], combos=combos)
            return exporter.imprint_choice(context["profiles"][mox], [card], context["profiles"], context, False)

        # Torment of Hailfire, kept in the hand only by a noPriority slot,
        # ranks with the held cards, ahead of Fury Storm, a castable card.
        context = self.context([], [mox, "Fury Storm"], combos=[torment_slot])
        self.assertEqual(exporter.imprint_choice(context["profiles"][mox], ["Fury Storm", "Torment of Hailfire"],
                                                 context["profiles"], context, False), "Torment of Hailfire")
        # W8's Blood Artist, an alternative the goldfish casts (a creature),
        # is no held card: of it and Fury Storm ({2}{R}{R}, an instant, later
        # in the cast order) the castable card last in the cast order goes.
        context = self.context([self.W8], [mox, "Fury Storm"])
        self.assertEqual(exporter.imprint_choice(context["profiles"][mox], [self.BLOOD, "Fury Storm"],
                                                 context["profiles"], context, False), "Fury Storm")
        self.assertEqual({
            "Torment of Hailfire in a noPriority slot": choice([], [torment_slot], "Torment of Hailfire"),
            "Torment of Hailfire in a plain slot": choice([], [plain_slot], "Torment of Hailfire"),
            "Twinflame in a list entry only": choice([self.W9], None, "Twinflame"),
            "Twinflame in a list entry and plainly in W12": choice([self.W9, fury], None, "Twinflame"),
        }, {
            "Torment of Hailfire in a noPriority slot": "Torment of Hailfire",
            "Torment of Hailfire in a plain slot": None,
            "Twinflame in a list entry only": "Twinflame",
            "Twinflame in a list entry and plainly in W12": None,
        })

    def _converter_game(self, win_conditions, combos):
        """Pinned game (only random.shuffle is pinned,
        ComboCheckSubstituteTests.pinned_deal; the real mulligan keeps the
        seven): three Forests, three {2} cards (Piece Permanent, an artifact;
        Piece Instant; Zeta Converter, an artifact) and a {9} Bear, Forests
        drawn every turn, {9} Bears below; Converter B and Other Instant are
        never drawn. The gate is Piece Permanent + Piece Instant. Returns
        (by_turn, casts by turn)."""
        def card(type_line, cost, cmc):
            return {"type_line": type_line, "oracle_text": "", "mana_cost": cost, "cmc": cmc, "colors": [],
                    "color_identity": []}

        metadata = {"Forest": CastPriorityHoldTests._forest(),
                    self.COMMANDER: card("Legendary Creature — Human", "{9}", 9),
                    "Piece Permanent": card("Artifact", "{2}", 2), "Piece Instant": card("Instant", "{2}", 2),
                    "Zeta Converter": card("Artifact", "{2}", 2), "Converter B": card("Artifact", "{2}", 2),
                    "Other Instant": card("Instant", "{2}", 2)}
        bears = [f"Bear {i}" for i in range(20)]
        for name in bears:
            metadata[name] = card("Creature — Bear", "{9}", 9)
        opening = ["Forest"] * 3 + ["Piece Permanent", "Piece Instant", "Zeta Converter", "Bear 19"]
        library = ["Converter B", "Other Instant"] + bears[:19] + ["Forest"] * 17
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(decklist)],
                     "winConditions": [{"title": "Gate", "kind": "combo",
                                        "pieces": ["Piece Permanent", "Piece Instant"]}] + list(win_conditions)}
        with patch.dict(exporter.KEY_COMBOS, {"synthetic-converter": combos}):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER, ["G"],
                                                      "synthetic-converter")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return by_turn, casts

    def test_a_converter_in_hand_is_held_like_any_card_and_a_member_is_cast(self):
        """Turn 2 casts Piece Permanent ({2}). Turn 3 has {3} and the gate
        needs Piece Instant's {2}: Zeta Converter as a member is cast (a
        line piece is never held back) and the gate waits for turn 4; as a
        list card or in a noPriority slot it is filler, held while it would
        leave the gate unpaid, and the gate fires on turn 3."""
        listed = {"title": "List", "kind": "combo",
                  "pieces": ["Piece Permanent", "Other Instant", ["Zeta Converter", "Converter B"]]}
        named = dict(listed, pieces=["Piece Permanent", "Other Instant", "Zeta Converter"])
        slot = {"name": "Converter line", "requiresCommander": False,
                "slots": [["Piece Permanent"], {"members": ["Zeta Converter", "Converter B"], "noPriority": True}]}
        plain_slot = dict(slot, slots=[["Piece Permanent"], ["Zeta Converter", "Converter B"]])
        outcomes = {}
        for label, win_conditions, combos in (("list card", [listed], []), ("plain piece", [named], []),
                                              ("noPriority slot", [], [slot]), ("plain slot", [], [plain_slot])):
            by_turn, casts = self._converter_game(win_conditions, combos)
            outcomes[label] = ([casts[turn] for turn in (2, 3, 4)],
                               [by_turn[turn]["comboLethal"] for turn in (3, 4)])
        held = ([["Piece Permanent"], [], ["Zeta Converter"]], [1, 1])
        cast = ([["Piece Permanent"], ["Zeta Converter"], []], [0, 1])
        self.assertEqual(outcomes, {"list card": held, "plain piece": cast, "noPriority slot": held,
                                    "plain slot": cast})

    def _methodology(self, win_conditions, commander=COMMANDER, deck_id="synthetic-fields", combos=()) -> dict:
        names = []
        for line in win_conditions:
            for entry in line["pieces"]:
                names += entry if isinstance(entry, list) else [entry]
            for sources in line.get("readyHaste", {}).values():
                names += list(sources)
        for combo in combos:
            names += [member for slot in exporter.combo_slot_lists(combo) for member in slot]
        names = [name for name in dict.fromkeys(names) if name != commander]
        decklist = names + ["Mountain"] * (99 - len(names))
        metadata = {name: self.SYNTHETIC.get(name) or FLEET_METADATA[name] for name in names + ["Mountain", commander]}
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in names] + [{"name": "Mountain"}],
                     "winConditions": [dict(line) for line in win_conditions]}
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool), \
                patch.dict(exporter.KEY_COMBOS, {deck_id: list(combos)}):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data=deck_data, metadata=metadata, commander_name=commander,
                commander_colors=self.COLORS, deck_id=deck_id)
        return goldfish

    def test_the_methodology_states_the_fields_a_deck_uses(self):
        fragments = {
            "ready": "winConditions[].readyPieces",
            "haste": "chosen with the rest of the line's cost",
            "haste instant limit": "a listed haste instant counts only while it is still in the hand",
            "cast": "winConditions[].castFromHand",
            "cast for every line": "for every line of the deck, not only the line that asks for it",
            "creature": "winConditions[].needsCreature",
            "extra": "winConditions[].extraCost",
            "list": "is a choice of one of its cards",
            "list card": "A card named only in a list of a combo line's pieces (owner-approved",
            "slot card": "in a KEY_COMBOS slot flagged noPriority (owner-approved",
            "commander": "a tutor or recursion card never supplies it",
        }
        k22 = {"name": "K22", "slots": [["Fury Storm"], ["Storm-Kiln Artist"],
                                        {"members": ["Twinflame"], "noPriority": True}], "requiresCommander": False}
        fielded = self._methodology([self.W4, self.W9, self.W17, self.W15], commander=self.CAPTAIN)
        plain = self._methodology([self.W4_PLAIN, self.W9_PLAIN, self.W17_PLAIN])
        # A noPriority slot and no list entry: the slot sentence alone.
        slotted = self._methodology([self.W4_PLAIN], combos=[k22])
        self.assertEqual(({key: text in fielded["methodology"] for key, text in fragments.items()},
                          {key: text in plain["methodology"] for key, text in fragments.items()},
                          {key: text in slotted["methodology"] for key, text in fragments.items()}),
                         ({key: key != "slot card" for key in fragments}, {key: False for key in fragments},
                          {key: key == "slot card" for key in fragments}))
        # The section lists one combo line per choice of a list entry.
        self.assertEqual([line["pieces"] for line in fielded["comboLines"]], [
            [self.HIDETSUGU, self.SOLPHIM], ["Twinflame", "Dualcaster Mage"], ["Sublime Epiphany", "Dualcaster Mage"],
            [self.HELIOD, self.BALLISTA], [self.SWORD, self.ASSAULT, self.CAPTAIN]])


class ComboLineCheckTests(unittest.TestCase):
    """The combo-line check (gate_tags_lib.win_conditions_errors) is one
    definition: the validator reports, as invalid_combo_line issues, exactly
    the entries the exporter (extract_combo_lines) raises on. The deck holds
    the real cards below and a partner, Sakashima of a Thousand Faces, read by
    both from data/card-metadata.json (the validator's mirror is written from
    it: names, front-face mana costs and type lines)."""

    COMMANDER = "Probe Field Commander"
    PARTNER = "Sakashima of a Thousand Faces"
    HIDETSUGU, SOLPHIM = "Heartless Hidetsugu", "Solphim, Mayhem Dominus"
    CARDS = [HIDETSUGU, SOLPHIM, "Lightning Greaves", "Swiftfoot Boots", "Walking Ballista", "Stonecoil Serpent",
             "Heliod, Sun-Crowned", "Twinflame", "Sublime Epiphany", "Dualcaster Mage", "Dryad Arbor", "Mountain"]
    BASE = {"title": "Probe line", "kind": "combo", "cards": [HIDETSUGU, SOLPHIM], "pieces": [HIDETSUGU, SOLPHIM]}
    FULL = dict(BASE, readyPieces=[HIDETSUGU],
                readyHaste={"static": ["Dualcaster Mage"], "equip": {"Lightning Greaves": "{0}"},
                            "instant": {"Sublime Epiphany": "{4}{U}{U}"}},
                castFromHand=[SOLPHIM], needsCreature={"count": 1}, extraCost="{1}{W}")

    OMITTED = object()

    def deck_outcome(self, win_conditions, partner_listed=False) -> tuple:
        """(the validator's (issue type, json path, detail) triples, the
        exporter's error or None) for the deck with this winConditions value
        (OMITTED: no winConditions key); with ``partner_listed`` the partner is
        also in the decklist."""
        validator = importlib.import_module("scripts.validate_deck_json")
        cards = self.CARDS + ([self.PARTNER] if partner_listed else [])
        metadata = {name: FLEET_METADATA[name] for name in self.CARDS + [self.PARTNER]}
        metadata[self.COMMANDER] = ComboLineFieldTests.SYNTHETIC[self.COMMANDER]
        index = validator.ScryfallNameIndex({name: name for name in metadata},
                                            {name: meta["mana_cost"] for name, meta in metadata.items()},
                                            {name: meta["type_line"].split(" // ")[0] for name, meta in metadata.items()})
        deck = {"id": "test-deck", "commander": self.COMMANDER, "partner": self.PARTNER,
                "decklist": [{"name": name, **FIXTURE_ROLE} for name in cards]}
        if win_conditions is not self.OMITTED:
            deck["winConditions"] = win_conditions
        with tempfile.TemporaryDirectory() as tmpdir:
            deck_file = Path(tmpdir) / "deck.json"
            deck_file.write_text(json.dumps(deck))
            issues = validator.validate_deck_json([deck_file], index)
        # The exporter's profiles: the decklist and the commander
        # (build_goldfish_context through gate_tags_lib.combo_line_cards).
        profiles = {name: exporter.build_goldfish_profile(name, metadata[name], set(), "utility",
                                                          ["W", "U", "B", "R", "G"], self.COMMANDER)
                    for name in exporter.gate_tags_lib.combo_line_cards(self.COMMANDER, cards)}
        try:
            exporter.extract_combo_lines(deck, profiles)
            error = None
        except ValueError as exc:
            error = str(exc)
        return [(issue.issue_type, issue.reference.json_path, issue.detail) for issue in issues], error

    def outcome(self, wincon) -> tuple:
        """(the validator's (issue type, detail) pairs, the exporter's error
        or None) for a deck with the one win condition."""
        issues, error = self.deck_outcome([wincon])
        return [(issue_type, detail) for issue_type, _, detail in issues], error

    def test_valid_entries_pass_both(self):
        hidetsugu, solphim = self.HIDETSUGU, self.SOLPHIM
        for label, wincon in (
                ("no field", self.BASE),
                ("every field", self.FULL),
                ("a start piece named outside a list", dict(self.BASE, startPiece=hidetsugu)),
                ("a list entry, minX on one of its cards",
                 dict(self.BASE, pieces=[["Walking Ballista", "Stonecoil Serpent"], "Heliod, Sun-Crowned"],
                      minX={"Walking Ballista": 2})),
                ("fields of a combo line beside a list entry",
                 dict(self.FULL, pieces=[hidetsugu, solphim, ["Walking Ballista", "Stonecoil Serpent"]])),
                # A hybrid symbol passes the cost check (one mana either colour pays).
                ("an extra cost with a hybrid symbol", dict(self.BASE, extraCost="{1}{W/U}")),
                ("every key the deck files use", dict(self.BASE, description="", sources=[], mana_cost=4)),
                ("an entry of another kind that lists pieces", dict(self.BASE, kind="combat")),
                ("an entry with no kind that lists pieces",
                 {"title": "Probe line", "cards": self.BASE["cards"], "pieces": self.BASE["pieces"]})):
            with self.subTest(label):
                self.assertEqual(self.outcome(wincon), ([], None))
        for label, value in (("no winConditions key", self.OMITTED), ("an empty list", [])):
            with self.subTest(label):
                self.assertEqual(self.deck_outcome(value), ([], None))

    def test_the_value_and_each_entry_must_be_of_their_type(self):
        for label, value, path, message in (
                ("null in place of the list", None, "winConditions", "winConditions: None is not a list"),
                ("a null entry", [None], "winConditions[0]", "winConditions[0]: None is not an object"),
                ("a string entry", [self.BASE, "Probe line"], "winConditions[1]",
                 "winConditions[1]: 'Probe line' is not an object"),
                ("an object in place of the list", {"Probe line": self.BASE}, "winConditions",
                 "winConditions: {'Probe line':"),
                ("an empty object in place of the list", {}, "winConditions", "winConditions: {} is not a list"),
                ("a string in place of the list", "Probe line", "winConditions",
                 "winConditions: 'Probe line' is not a list")):
            with self.subTest(label):
                issues, error = self.deck_outcome(value)
                self.assertEqual([(issue_type, json_path) for issue_type, json_path, _ in issues],
                                 [("invalid_combo_line", path)])
                self.assertIsNotNone(error)
                self.assertIn(message, error)

    def test_a_nested_list_or_an_object_as_an_element_is_refused_never_raised(self):
        """Each list- or mapping-valued field with a list or an object where a
        card name, a cost or a count goes: the field's refusal in both
        readers, never another exception."""
        hidetsugu, solphim, ballista, heliod = self.HIDETSUGU, self.SOLPHIM, "Walking Ballista", "Heliod, Sun-Crowned"
        base = self.BASE
        hasted = dict(base, readyPieces=[hidetsugu])
        lists_of_pieces = "is not a non-empty list without repeats of its pieces named outside a list"
        cost = 'is not a mana cost with no {X}'
        cases = [
            ("pieces, an object", dict(base, pieces=[hidetsugu, {"name": solphim}]),
             "pieces: {'name': 'Solphim, Mayhem Dominus'} is not a card name or a list of card names"),
            ("pieces, a list holding an object", dict(base, pieces=[[hidetsugu, {"name": solphim}], "Twinflame"]),
             "pieces: ['Heartless Hidetsugu', {'name': 'Solphim, Mayhem Dominus'}] holds {'name': 'Solphim, "
             "Mayhem Dominus'}, not a card name"),
            ("pieces, a list holding a list", dict(base, pieces=[[hidetsugu, [solphim]], "Twinflame"]),
             "pieces: ['Heartless Hidetsugu', ['Solphim, Mayhem Dominus']] holds a list (lists do not nest)"),
            *((f"{key}, {label}", dict(base, **{key: value}), f"{key}: {value!r} {lists_of_pieces}")
              for key in ("readyPieces", "castFromHand")
              for label, value in (("a nested list", [[hidetsugu]]), ("an object", [{"name": hidetsugu}]))),
            ("readyHaste static, a nested list", dict(hasted, readyHaste={"static": [["Dualcaster Mage"]]}),
             "readyHaste: static: [['Dualcaster Mage']] is not a non-empty list of card names"),
            ("readyHaste static, an object", dict(hasted, readyHaste={"static": [{"name": "Dualcaster Mage"}]}),
             "readyHaste: static: [{'name': 'Dualcaster Mage'}] is not a non-empty list of card names"),
            ("readyHaste equip, a list for a cost", dict(hasted, readyHaste={"equip": {"Lightning Greaves": ["{0}"]}}),
             f"readyHaste: equip: 'Lightning Greaves': ['{{0}}'] {cost}"),
            ("readyHaste equip, an object for a cost",
             dict(hasted, readyHaste={"equip": {"Lightning Greaves": {"cost": "{0}"}}}),
             f"readyHaste: equip: 'Lightning Greaves': {{'cost': '{{0}}'}} {cost}"),
            ("readyHaste instant, a list for a cost",
             dict(hasted, readyHaste={"instant": {"Sublime Epiphany": ["{4}{U}{U}"]}}),
             f"readyHaste: instant: 'Sublime Epiphany': ['{{4}}{{U}}{{U}}'] {cost}"),
            ("readyHaste instant, an object for a cost",
             dict(hasted, readyHaste={"instant": {"Sublime Epiphany": {"cost": "{4}{U}{U}"}}}),
             f"readyHaste: instant: 'Sublime Epiphany': {{'cost': '{{4}}{{U}}{{U}}'}} {cost}"),
            *((f"minX, {label}", dict(base, pieces=[ballista, heliod], minX={ballista: value}),
               f"minX: 'Walking Ballista': {value!r} is not a positive integer")
              for label, value in (("a list", [2]), ("an object", {"x": 2}))),
            *((f"needsCreature, {label}", dict(base, needsCreature={"count": value}),
               f"needsCreature: {{'count': {value!r}}} is not {{\"count\": N}} with N a positive integer")
              for label, value in (("a list", [1]), ("an object", {"n": 1}))),
        ]
        for label, wincon, message in cases:
            with self.subTest(label):
                issues, error = self.outcome(wincon)
                self.assertEqual([issue_type for issue_type, _ in issues], ["invalid_combo_line"])
                self.assertIn(message, issues[0][1])
                self.assertIsNotNone(error)
                self.assertIn(message, error)

    def test_the_partner_is_refused_even_when_the_decklist_lists_it(self):
        message = f"pieces: '{self.PARTNER}' is the partner commander, which the goldfish does not model"
        issues, error = self.deck_outcome([dict(self.BASE, pieces=[self.HIDETSUGU, self.PARTNER])],
                                          partner_listed=True)
        self.assertEqual([(issue_type, path) for issue_type, path, _ in issues],
                         [("invalid_combo_line", "winConditions[0]")])
        self.assertIn(message, issues[0][2])
        self.assertIsNotNone(error)
        self.assertIn(message, error)

    def test_every_committed_entry_passes(self):
        gate_tags_lib = exporter.gate_tags_lib
        root = Path(__file__).resolve().parent.parent
        for deck_file in sorted((root / "data" / "commanders").glob("*/deck.json")):
            with self.subTest(deck=deck_file.parent.name):
                deck = json.loads(deck_file.read_text())
                names = gate_tags_lib.combo_line_cards(deck["commander"], [entry["name"] for entry in deck["decklist"]])
                cards = {name: FLEET_METADATA[name]["type_line"].split(" // ")[0] for name in names}
                x_cards = {name for name in names if "{X}" in FLEET_METADATA[name]["mana_cost"].split("//")[0]}
                self.assertEqual(gate_tags_lib.win_conditions_errors(deck.get("winConditions"), cards, x_cards,
                                                                     deck.get("partner")), [])

    def test_each_refusal_is_reported_by_the_validator_and_raised_by_the_exporter(self):
        base, full = self.BASE, self.FULL
        hidetsugu, solphim = self.HIDETSUGU, self.SOLPHIM
        listed = [[hidetsugu, "Twinflame"], solphim]
        lists_of_pieces = "is not a non-empty list without repeats of its pieces named outside a list"
        count = 'is not {"count": N} with N a positive integer'
        cases = [
            # The keys are a closed list (gate_tags_lib.WINCON_KEYS): any
            # other key is refused, not read as no field, on any entry.
            *((key, dict(base, **{key: value}), f"{key}: unknown field")
              for key, value in (("ready_pieces", [hidetsugu]), ("CastFromHand", [solphim]), ("extra_cost", "{1}"),
                                 ("needsCreatures", {"count": 1}), ("readyhaste", {"static": ["Dualcaster Mage"]}),
                                 ("start_piece", hidetsugu), ("min_x", {"Walking Ballista": 1}),
                                 ("needCreature", {"count": 1}), ("castFormHand", [solphim]),
                                 ("startPeice", hidetsugu), ("startingPiece", hidetsugu), ("extraMana", "{1}"),
                                 ("readiedPieces", [hidetsugu]))),
            ("alreadyReviewed on an entry of another kind", dict(base, kind="combat", alreadyReviewed=True),
             "alreadyReviewed: unknown field"),
            # A field is read only on a combo entry.
            ("a field on an entry of another kind", dict(base, kind="combat", readyPieces=[hidetsugu]),
             'readyPieces: read only on a kind "combo" entry'),
            ("a field on an entry with no kind",
             {"title": "Probe line", "cards": base["cards"], "pieces": base["pieces"], "extraCost": "{1}"},
             'extraCost: read only on a kind "combo" entry'),
            # pieces.
            ("pieces as a string", dict(base, pieces=hidetsugu),
             "pieces: 'Heartless Hidetsugu' is not a non-empty list"),
            ("pieces empty", dict(base, pieces=[]), "pieces: [] is not a non-empty list"),
            ("a list of one card", dict(base, pieces=[[hidetsugu], solphim]),
             "pieces: ['Heartless Hidetsugu'] is a list of fewer than two cards"),
            ("a nested list", dict(base, pieces=[[hidetsugu, ["Twinflame", "Sublime Epiphany"]], solphim]),
             "holds a list (lists do not nest)"),
            ("a list holding a number", dict(base, pieces=[[hidetsugu, 3], solphim]),
             "pieces: ['Heartless Hidetsugu', 3] holds 3, not a card name"),
            ("an entry that is a number", dict(base, pieces=[hidetsugu, 3]),
             "pieces: 3 is not a card name or a list of card names"),
            ("a card named plainly and in a list", dict(base, pieces=[hidetsugu, [hidetsugu, "Twinflame"], solphim]),
             "pieces: 'Heartless Hidetsugu' is named twice"),
            ("a card named twice in one list", dict(base, pieces=[["Twinflame", "Twinflame"], solphim]),
             "pieces: 'Twinflame' is named twice"),
            ("a piece not in the deck", dict(base, pieces=[hidetsugu, "Hangarback Walker"]),
             "pieces: 'Hangarback Walker' is not in the deck"),
            ("a list card not in the deck", dict(base, pieces=[hidetsugu, [solphim, "Hangarback Walker"]]),
             "pieces: 'Hangarback Walker' is not in the deck"),
            ("a face name for a card the deck lists by its full name", dict(base, pieces=[hidetsugu, "Solphim"]),
             "pieces: 'Solphim' is not in the deck"),
            # The goldfish models no partner commander.
            ("the partner as a piece", dict(base, pieces=[hidetsugu, self.PARTNER]),
             f"pieces: '{self.PARTNER}' is the partner commander, which the goldfish does not model"),
            ("the partner in a list", dict(base, pieces=[hidetsugu, [solphim, self.PARTNER]]),
             f"pieces: '{self.PARTNER}' is the partner commander, which the goldfish does not model"),
            # startPiece and minX with list entries.
            ("a start piece in a list", dict(base, pieces=listed, startPiece=hidetsugu),
             "startPiece: 'Heartless Hidetsugu' is not one of its pieces named outside a list"),
            ("a start piece outside the pieces", dict(base, startPiece="Twinflame"),
             "startPiece: 'Twinflame' is not one of its pieces named outside a list"),
            ("minX on a list card with no {X}",
             dict(base, pieces=[["Walking Ballista", "Heliod, Sun-Crowned"], solphim],
                  minX={"Heliod, Sun-Crowned": 1}),
             "minX: 'Heliod, Sun-Crowned': 1 is not a positive integer for one of its pieces"),
            # readyPieces and castFromHand.
            *((f"{key} {label}", dict(base, pieces=listed if label == "a list card" else base["pieces"],
                                      **{key: value}),
               f"{key}: {value!r} {lists_of_pieces}")
              for key in ("readyPieces", "castFromHand")
              for label, value in (("as a string", hidetsugu), ("empty", []), ("repeated", [hidetsugu, hidetsugu]),
                                   ("not a piece", ["Twinflame"]), ("a list card", [hidetsugu]),
                                   ("not a string", [3]))),
            # readyHaste.
            ("readyHaste without readyPieces", dict(base, readyHaste={"static": ["Dualcaster Mage"]}),
             "readyHaste: without readyPieces"),
            *((f"readyHaste {label}", dict(base, readyPieces=[hidetsugu], readyHaste=value), message)
              for label, value, message in (
                  ("as a list", ["Dualcaster Mage"],
                   "readyHaste: ['Dualcaster Mage'] is not a non-empty mapping of static, equip, instant"),
                  ("empty", {}, "readyHaste: {} is not a non-empty mapping of static, equip, instant"),
                  ("an unknown kind", {"land": {"Lightning Greaves": "{0}"}},
                   "readyHaste: {'land': {'Lightning Greaves': '{0}'}} is not a non-empty mapping of static, "
                   "equip, instant"),
                  ("static as a string", {"static": "Dualcaster Mage"},
                   "readyHaste: static: 'Dualcaster Mage' is not a non-empty list of card names"),
                  ("static empty", {"static": []}, "readyHaste: static: [] is not a non-empty list of card names"),
                  ("equip as a list", {"equip": ["Lightning Greaves"]},
                   "readyHaste: equip: ['Lightning Greaves'] is not a non-empty mapping of card names to mana costs"),
                  ("an equip cost without braces", {"equip": {"Lightning Greaves": "0"}},
                   "readyHaste: equip: 'Lightning Greaves': '0' is not a mana cost"),
                  ("an instant cost with an unknown symbol", {"instant": {"Sublime Epiphany": "{1}{Q}"}},
                   "readyHaste: instant: 'Sublime Epiphany': '{1}{Q}' is not a mana cost"),
                  # An {X} nothing would pay.
                  ("an equip cost with {X}", {"equip": {"Lightning Greaves": "{X}"}},
                   "readyHaste: equip: 'Lightning Greaves': '{X}' is not a mana cost with no {X}"),
                  ("an instant cost with {X}", {"instant": {"Sublime Epiphany": "{X}{U}"}},
                   "readyHaste: instant: 'Sublime Epiphany': '{X}{U}' is not a mana cost with no {X}"),
                  ("a card not in the deck", {"static": ["Goblin Chieftain"]},
                   "readyHaste: 'Goblin Chieftain' is not in the deck"),
                  ("the partner", {"static": [self.PARTNER]},
                   f"readyHaste: '{self.PARTNER}' is the partner commander, which the goldfish does not model"),
                  ("a card named twice", {"static": ["Lightning Greaves"], "equip": {"Lightning Greaves": "{0}"}},
                   "readyHaste: 'Lightning Greaves' is named twice"),
                  # One card, one role: a source is not a piece of the line.
                  ("a piece of the line as a source", {"static": [solphim]},
                   f"readyHaste: '{solphim}' is one of the line's pieces"),
                  # Dualcaster Mage is a creature, Twinflame a sorcery.
                  ("an equip card that is no Equipment", {"equip": {"Dualcaster Mage": "{1}"}},
                   "readyHaste: equip: 'Dualcaster Mage' is not an Equipment"),
                  ("an instant card that is no instant", {"instant": {"Twinflame": "{1}{R}"}},
                   "readyHaste: instant: 'Twinflame' is not an instant"))),
            # needsCreature.
            *((f"needsCreature {label}", dict(base, needsCreature=value), f"needsCreature: {value!r} {count}")
              for label, value in (("a number", 1), ("count 0", {"count": 0}), ("count a string", {"count": "1"}),
                                   ("count a boolean", {"count": True}),
                                   ("another key", {"count": 1, "notTypes": ["Human"]}), ("empty", {}))),
            # extraCost.
            ("extraCost without braces", dict(base, extraCost="1W"), "extraCost: '1W' is not a mana cost"),
            ("extraCost a number", dict(base, extraCost=2), "extraCost: 2 is not a mana cost"),
            ("extraCost with {X}", dict(base, extraCost="{X}"), "extraCost: '{X}' is not a mana cost with no {X}"),
            # A lower-case x: the message says no {X}, and lists no X.
            ("extraCost with {x}", dict(base, extraCost="{x}"),
             "extraCost: '{x}' is not a mana cost with no {X}, such as \"{1}{W}\" (symbols as cards print them: a "
             "number, W, U, B, R, G, C, a two-colour hybrid symbol such as {B/G} or a Phyrexian symbol such as "
             "{G/P})"),
            # A land as a ready piece: a land's record carries no entry turn.
            *((f"readyPieces a land, {land}", dict(base, pieces=[hidetsugu, land], readyPieces=[land]),
               f"readyPieces: {land!r} is a land: the goldfish does not track when a land entered, so it never "
               "counts on the battlefield")
              # Dryad Arbor: "Land Creature — Forest Dryad"; Mountain: "Basic Land — Mountain".
              for land in ("Dryad Arbor", "Mountain")),
            # A list alternative is one of the line's pieces too.
            ("a list card as a haste source", dict(base, pieces=listed, readyPieces=[solphim],
                                                    readyHaste={"static": ["Twinflame"]}),
             "readyHaste: 'Twinflame' is one of the line's pieces"),
        ]
        for label, wincon, message in cases:
            with self.subTest(label):
                issues, error = self.outcome(wincon)
                self.assertEqual([issue_type for issue_type, _ in issues], ["invalid_combo_line"])
                self.assertIn(message, issues[0][1])
                self.assertIsNotNone(error)
                self.assertIn("'Probe line'", error)
                self.assertIn(message, error)


PERM = ["artifact", "battle", "creature", "enchantment", "land", "planeswalker"]


class ComboCheckSubstituteTests(unittest.TestCase):
    """The combo checks' tutor and recursion rules (owner-approved plan
    "combo checks, step 1", 2026-11-24, rules B1-B9), through
    combo_ready_this_turn and combo_assembled_this_turn.

    Real cards: data/card-metadata.json (the text, mana cost, mana value and
    colours each expected value is read from), tagged as the accepted step-1
    checklist tags them (TAGS). Made up: "Probe Rule Commander" (a creature
    commander of no use here) and "Probe Twofold" (a {1} sorcery that either
    finds a card or returns one to the hand). Every board is put on the
    battlefield on turn 3 through resolve_cast_effects; the check is on turn
    5. A pool is written one letter per mana: W, U, B, R, G or C."""

    TURN = 5
    COMMANDER = "Probe Rule Commander"
    SYNTHETIC = {
        "Probe Rule Commander": {"type_line": "Legendary Creature — Human", "mana_cost": "{9}", "cmc": 9.0,
                                 "oracle_text": "", "colors": []},
        # Norn's Annex as the local Scryfall mirror printed it on 2026-11-30
        # (no deck runs it, so data/card-metadata.json holds no entry).
        "Norn's Annex": {"type_line": "Artifact", "mana_cost": "{3}{W/P}{W/P}", "cmc": 5.0, "colors": ["W"],
                         "oracle_text": ("({W/P} can be paid with either {W} or 2 life.)\nCreatures can't attack you "
                                         "or planeswalkers you control unless their controller pays {W/P} for each "
                                         "of those creatures.")},
        "Probe Twofold": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                          "oracle_text": ("Choose one —\n• Search your library for a card, put that card into your "
                                          "hand, then shuffle.\n• Return target card from your graveyard to your "
                                          "hand.")},
        "Probe Artifact Tutor": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                                 "oracle_text": ("As an additional cost to cast this spell, sacrifice an artifact.\n"
                                                 "Search your library for a card, put that card into your hand, "
                                                 "then shuffle.")},
        "Probe Discard Tutor": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                                "oracle_text": ("As an additional cost to cast this spell, discard a creature card.\n"
                                                "Search your library for a card, put that card into your hand, "
                                                "then shuffle.")},
        "Probe Put Tutor": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                            "oracle_text": "Search your library for a card, put it onto the battlefield, then shuffle."},
        "Probe Put Back": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                           "oracle_text": "Put target card from your graveyard onto the battlefield."},
        "Probe Colorless Seek": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                                 "oracle_text": ("Search your library for a colorless card, put it into your hand, "
                                                 "then shuffle.")},
        "Probe Aura Seek": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "colors": [],
                            "oracle_text": "Search your library for an Aura card, put it into your hand, then shuffle."},
    }
    TAGS = {
        "Trophy Mage": {"primary_role": "tutor", "tutor_targets": ["artifact"], "tutor_mv_exact": 3},
        "Stoneforge Mystic": {"primary_role": "tutor", "tutor_targets": ["artifact"],
                              "tutor_subtypes": ["Equipment"]},
        "Forge Anew": {"primary_role": "recursion", "recursion_targets": ["artifact"],
                       "recursion_subtypes": ["Equipment"], "recursion_mode": "to_battlefield"},
        "Goblin Matron": {"primary_role": "tutor", "tutor_targets": ["any"], "tutor_subtypes": ["Goblin"]},
        "Desecrate Reality": {"primary_role": "recursion", "recursion_targets": PERM, "recursion_mv_odd": True,
                              "recursion_mode": "to_battlefield", "recursion_cost": "{4}{C}{C}{C}"},
        "Natural Order": {"primary_role": "tutor", "tutor_targets": ["creature"], "tutor_colors": ["G"],
                          "tutor_extra_cost": "sacrifice-green-creature", "tutor_mode": "to_battlefield"},
        "Agadeem's Awakening // Agadeem, the Undercrypt": {
            "primary_role": "recursion", "recursion_targets": ["creature"], "recursion_mv_cap": "X",
            "recursion_mode": "to_battlefield"},
        "Inventors' Fair": {"primary_role": "land", "secondary_role": "tutor", "tutor_targets": ["artifact"]},
        "Fabricate": {"primary_role": "tutor", "tutor_targets": ["artifact"]},
        "Whir of Invention": {"primary_role": "tutor", "tutor_targets": ["artifact"], "tutor_mv_cap": "X",
                              "tutor_mode": "to_battlefield"},
        "Step Through": {"primary_role": "tutor", "tutor_targets": ["any"], "tutor_subtypes": ["Wizard"],
                         "tutor_cost": "{2}"},
        "Wishclaw Talisman": {"primary_role": "tutor", "tutor_cost": "{1}"},
        "Diabolic Intent": {"primary_role": "tutor", "tutor_targets": ["any"],
                            "tutor_extra_cost": "sacrifice-creature"},
        "Beseech the Mirror": {"primary_role": "tutor", "tutor_targets": ["any"],
                               "tutor_free_cast_via_bargain": True},
        "Vampiric Tutor": {"primary_role": "tutor", "tutor_targets": ["any"], "tutor_mode": "to_top"},
        "Elena, Turk Recruit": {"primary_role": "recursion", "recursion_targets": ["any"],
                                "recursion_mode": "to_hand"},
        "Eternal Witness": {"primary_role": "recursion", "recursion_targets": ["any"], "recursion_mode": "to_hand"},
        "Pinnacle Monk // Mystic Peak": {"primary_role": "recursion", "recursion_targets": ["instant", "sorcery"],
                                         "recursion_mode": "to_hand"},
        "Flashback": {"primary_role": "recursion", "recursion_targets": ["instant", "sorcery"],
                      "recursion_mode": "cast_from_graveyard"},
        "Sun Titan": {"primary_role": "recursion", "secondary_role": "threat", "recursion_targets": PERM,
                      "recursion_mv_cap": 3, "recursion_mode": "to_battlefield"},
        "Kaya's Ghostform": {"primary_role": "recursion", "recursion_mode": "on_death"},
        "Demonic Tutor": {"primary_role": "tutor", "tutor_targets": ["any"]},
        "Grim Tutor": {"primary_role": "tutor"},
        "Eladamri's Call": {"primary_role": "tutor", "tutor_targets": ["creature"]},
        "Final Parting": {"primary_role": "tutor", "tutor_targets": ["any"], "tutor_mode": "split_hand_graveyard"},
        "Fauna Shaman": {"primary_role": "tutor", "tutor_targets": ["creature"], "tutor_extra_cost": "discard-creature",
                         "tutor_cost": "{G}", "tutor_timing": "later"},
        "Bloodghast": {"primary_role": "recursion", "recursion_mode": "self"},
        "Gift of Immortality": {"primary_role": "recursion", "recursion_mode": "on_death"},
        "Living Death": {"primary_role": "recursion", "recursion_mode": "none"},
        "Reanimate": {"primary_role": "recursion", "recursion_targets": ["creature"],
                      "recursion_mode": "to_battlefield"},
        "Probe Twofold": {"primary_role": "tutor", "secondary_role": "recursion", "recursion_targets": ["any"],
                          "recursion_mode": "to_hand"},
        "Probe Artifact Tutor": {"primary_role": "tutor", "tutor_extra_cost": "sacrifice-artifact"},
        "Probe Discard Tutor": {"primary_role": "tutor", "tutor_extra_cost": "discard-creature"},
        "Probe Put Tutor": {"primary_role": "tutor", "tutor_mode": "to_battlefield"},
        "Probe Put Back": {"primary_role": "recursion", "recursion_mode": "to_battlefield"},
        "Probe Colorless Seek": {"primary_role": "tutor", "tutor_colors": ["C"]},
        "Probe Aura Seek": {"primary_role": "tutor", "tutor_subtypes": ["Aura"]},
        "Shepherd of the Cosmos": {"primary_role": "recursion", "recursion_targets": PERM, "recursion_mv_cap": 2,
                                   "recursion_mode": "to_battlefield"},
    }
    SPARE = "C" * 12

    @staticmethod
    def line(*pieces, **extra) -> dict:
        return dict({"title": "Probe line", "kind": "combo", "pieces": list(pieces)}, **extra)

    def context(self, names, win_conditions=(), combos=None, deck_id="synthetic-substitutes") -> dict:
        names = list(dict.fromkeys(names))
        metadata = {name: self.SYNTHETIC.get(name) or FLEET_METADATA[name] for name in names + [self.COMMANDER]}
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **self.TAGS.get(name, {})) for name in names],
                     "winConditions": list(win_conditions)}
        with patch.dict(exporter.KEY_COMBOS, {deck_id: combos or []}):
            return exporter.build_goldfish_context(names, deck_data, metadata, self.COMMANDER,
                                                   ["W", "U", "B", "R", "G"], deck_id)

    @staticmethod
    def board(context, names) -> list[dict]:
        permanents = []
        for name in names:
            exporter.resolve_cast_effects(name, context["profiles"][name], 3, exporter.GoldfishManaPool([]), [], [],
                                          permanents, [], context["profiles"], ["W", "U", "B", "R", "G"])
        return permanents

    @staticmethod
    def pool(mana: str) -> "exporter.GoldfishManaPool":
        return exporter.GoldfishManaPool([frozenset({letter}) for letter in mana])

    def combo_ready(self, line, hand, battlefield, mana) -> bool:
        context = self.context(list(line["pieces"]) + list(hand) + list(battlefield), [line])
        return exporter.combo_ready_this_turn(
            turn=self.TURN, hand=list(hand), permanents=self.board(context, battlefield),
            combo_lines=context["comboLines"], profiles=context["profiles"], pool=self.pool(mana),
            commander_name=self.COMMANDER)

    def check(self, cases) -> None:
        for label, line, hand, battlefield, mana, expected in cases:
            with self.subTest(label):
                self.assertEqual(self.combo_ready(line, hand, battlefield, mana), expected)

    # Every line below has Heliod, Sun-Crowned on the battlefield as its
    # partner unless it says otherwise.
    HELIOD = "Heliod, Sun-Crowned"

    def test_restrictions_read_the_front_face_and_the_printed_mana_value(self):
        line, heliod = self.line, [self.HELIOD]
        self.check([
            # Trophy Mage ({2}{U}): "an artifact card with mana value 3", to
            # the hand. Ashnod's Altar ({3}) costs {2}{U} + {3}.
            ("Trophy Mage, a mana-value-3 artifact, pool U + 5", line("Ashnod's Altar", self.HELIOD),
             ["Trophy Mage"], heliod, "U" + "C" * 5, True),
            ("Trophy Mage, a mana-value-3 artifact, pool U + 4", line("Ashnod's Altar", self.HELIOD),
             ["Trophy Mage"], heliod, "U" + "C" * 4, False),
            ("Trophy Mage, Isochron Scepter (mana value 2)", line("Isochron Scepter", self.HELIOD),
             ["Trophy Mage"], heliod, "U" + self.SPARE, False),
            ("Trophy Mage, Mystic Forge (mana value 4)", line("Mystic Forge", self.HELIOD),
             ["Trophy Mage"], heliod, "U" + self.SPARE, False),
            # Stoneforge Mystic ({1}{W}): "an Equipment card", to the hand;
            # Sword of Feast and Famine ({3}) is an Equipment.
            ("Stoneforge Mystic, an Equipment, pool W + 4", line("Sword of Feast and Famine", self.HELIOD),
             ["Stoneforge Mystic"], heliod, "W" + "C" * 4, True),
            ("Stoneforge Mystic, an Equipment, pool W + 3", line("Sword of Feast and Famine", self.HELIOD),
             ["Stoneforge Mystic"], heliod, "W" + "C" * 3, False),
            ("Stoneforge Mystic, an artifact that is not an Equipment", line("Ashnod's Altar", self.HELIOD),
             ["Stoneforge Mystic"], heliod, "W" + self.SPARE, False),
            # Forge Anew ({2}{W}): "return target Equipment card ... to the
            # battlefield": the Sword is not paid.
            ("Forge Anew, an Equipment, pool W + 2", line("Sword of Feast and Famine", self.HELIOD),
             ["Forge Anew"], heliod, "WCC", True),
            ("Forge Anew, an Equipment, pool W + 1", line("Sword of Feast and Famine", self.HELIOD),
             ["Forge Anew"], heliod, "WC", False),
            ("Forge Anew, an artifact that is not an Equipment", line("Isochron Scepter", self.HELIOD),
             ["Forge Anew"], heliod, "W" + self.SPARE, False),
            # Goblin Matron ({2}{R}): "a Goblin card", to the hand. Goblin
            # Recruiter ({1}{R}) is a Goblin; Fable of the Mirror-Breaker's
            # front face is a Saga, only its back face a Goblin.
            ("Goblin Matron, a Goblin, pool RR + 3", line("Goblin Recruiter", self.HELIOD),
             ["Goblin Matron"], heliod, "RRCCC", True),
            ("Goblin Matron, a Goblin, pool RR + 2", line("Goblin Recruiter", self.HELIOD),
             ["Goblin Matron"], heliod, "RRCC", False),
            ("Goblin Matron, a card whose back face only is a Goblin",
             line("Fable of the Mirror-Breaker // Reflection of Kiki-Jiki", self.HELIOD),
             ["Goblin Matron"], heliod, "RR" + self.SPARE, False),
            # Desecrate Reality ({7}): adamant, at least three colourless
            # mana, returns "a permanent card with an odd mana value" to the
            # battlefield. Glaring Fleshraker has mana value 3, Mystic Forge 4.
            ("Desecrate Reality, an odd mana value, seven mana with three colourless",
             line("Glaring Fleshraker", self.HELIOD), ["Desecrate Reality"], heliod, "CCCWWWW", True),
            ("Desecrate Reality, an odd mana value, seven mana with two colourless",
             line("Glaring Fleshraker", self.HELIOD), ["Desecrate Reality"], heliod, "CCWWWWW", False),
            ("Desecrate Reality, an even mana value", line("Mystic Forge", self.HELIOD),
             ["Desecrate Reality"], heliod, "CCC" + "W" * 9, False),
            # Natural Order ({2}{G}{G}): sacrifice a green creature, put a
            # green creature card onto the battlefield. Scurry Oak is green,
            # Rosie Cotton of South Lane white; Eternal Witness and Fauna
            # Shaman are green creatures, Viscera Seer a black one.
            ("Natural Order, a spare green creature, pool GG + 2", line("Scurry Oak", "Rosie Cotton of South Lane"),
             ["Natural Order"], ["Rosie Cotton of South Lane", "Eternal Witness"], "GGCC", True),
            ("Natural Order, a spare green creature, pool GG + 1", line("Scurry Oak", "Rosie Cotton of South Lane"),
             ["Natural Order"], ["Rosie Cotton of South Lane", "Eternal Witness"], "GGC", False),
            ("Natural Order, only a non-green spare creature", line("Scurry Oak", "Rosie Cotton of South Lane"),
             ["Natural Order"], ["Rosie Cotton of South Lane", "Viscera Seer"], "GG" + self.SPARE, False),
            ("Natural Order, only a green line piece to sacrifice", line("Scurry Oak", "Eternal Witness"),
             ["Natural Order"], ["Eternal Witness"], "GG" + self.SPARE, False),
            ("Natural Order, a non-green creature piece", line("Rosie Cotton of South Lane", "Scurry Oak"),
             ["Natural Order"], ["Scurry Oak", "Fauna Shaman"], "GG" + self.SPARE, False),
            # A land in hand is never a substitute (Inventors' Fair, tagged
            # as an artifact tutor); Fabricate ({2}{U}) is.
            ("Inventors' Fair in hand", line("Isochron Scepter", self.HELIOD),
             ["Inventors' Fair"], heliod, self.SPARE, False),
            ("Fabricate in hand, pool U + 4", line("Isochron Scepter", self.HELIOD),
             ["Fabricate"], heliod, "UCCCC", True),
            # Agadeem's Awakening keeps its spell ({X}{B}{B}{B}, a land on its
            # back): it returns Blood Artist (mana value 2) at X = 2.
            ("Agadeem's Awakening, Blood Artist, pool BBB + 2", line("Blood Artist", self.HELIOD),
             ["Agadeem's Awakening // Agadeem, the Undercrypt"], heliod, "BBBCC", True),
            ("Agadeem's Awakening, Blood Artist, pool BBB + 1", line("Blood Artist", self.HELIOD),
             ["Agadeem's Awakening // Agadeem, the Undercrypt"], heliod, "BBBC", False),
        ])

    def test_what_the_card_costs_and_its_extra_cost_objects(self):
        line, heliod = self.line, [self.HELIOD]
        self.check([
            # Step Through: "Wizardcycling {2}"; Dualcaster Mage ({1}{R}{R})
            # is a Wizard.
            ("Step Through cycled, pool RR + 3", line("Dualcaster Mage", self.HELIOD),
             ["Step Through"], heliod, "RRCCC", True),
            ("Step Through cycled, pool RR + 2", line("Dualcaster Mage", self.HELIOD),
             ["Step Through"], heliod, "RRCC", False),
            # Wishclaw Talisman ({1}{B}, then "{1}, {T}, ...: Search your
            # library for a card, put it into your hand"): {2}{B} + Ashnod's
            # Altar's {3}.
            ("Wishclaw Talisman, pool B + 5", line("Ashnod's Altar", self.HELIOD),
             ["Wishclaw Talisman"], heliod, "B" + "C" * 5, True),
            ("Wishclaw Talisman, pool B + 4", line("Ashnod's Altar", self.HELIOD),
             ["Wishclaw Talisman"], heliod, "B" + "C" * 4, False),
            # Two missing pieces: Natural Order puts Scurry Oak onto the
            # battlefield (a green creature sacrificed); Diabolic Intent
            # finds Isochron Scepter (a creature sacrificed). One object each.
            ("Natural Order and Diabolic Intent, one spare green creature",
             line("Scurry Oak", "Isochron Scepter", self.HELIOD), ["Natural Order", "Diabolic Intent"],
             [self.HELIOD, "Eternal Witness"], "GGB" + self.SPARE, False),
            ("Natural Order and Diabolic Intent, two spare green creatures",
             line("Scurry Oak", "Isochron Scepter", self.HELIOD), ["Natural Order", "Diabolic Intent"],
             [self.HELIOD, "Eternal Witness", "Fauna Shaman"], "GGB" + self.SPARE, True),
            # The commander is never sacrificed; Viscera Seer can be.
            ("Diabolic Intent, only the commander to sacrifice", line("Ashnod's Altar", self.HELIOD),
             ["Diabolic Intent"], [self.HELIOD, self.COMMANDER], "B" + self.SPARE, False),
            ("Diabolic Intent, Viscera Seer to sacrifice", line("Ashnod's Altar", self.HELIOD),
             ["Diabolic Intent"], [self.HELIOD, self.COMMANDER, "Viscera Seer"], "B" + self.SPARE, True),
            # Beseech the Mirror ({1}{B}{B}{B}), bargained, casts Solphim,
            # Mayhem Dominus (mana value 4) free. Lotus Petal is never the
            # bargain object; Thornbite Staff, an artifact, is.
            ("Beseech bargained, only Lotus Petal out, pool its own cost",
             line("Solphim, Mayhem Dominus", self.HELIOD), ["Beseech the Mirror"], [self.HELIOD, "Lotus Petal"],
             "BBBC", False),
            ("Beseech bargained, Thornbite Staff out, pool its own cost",
             line("Solphim, Mayhem Dominus", self.HELIOD), ["Beseech the Mirror"], [self.HELIOD, "Thornbite Staff"],
             "BBBC", True),
            # Mogis, God of Slaughter ({2}{B}{R}) below its devotion is an
            # enchantment: the only bargain object here (Heliod is a piece).
            ("Beseech bargained, only Mogis below its devotion out, pool its own cost",
             line("Solphim, Mayhem Dominus", self.HELIOD), ["Beseech the Mirror"],
             [self.HELIOD, "Mogis, God of Slaughter"], "BBBC", True),
            # ... and at seven devotion (Heartless Hidetsugu {3}{R}{R}, Fiery
            # Emancipation {3}{R}{R}{R}, both pieces): a creature, still an
            # enchantment.
            ("Beseech bargained, only Mogis at seven devotion out, pool its own cost",
             line("Solphim, Mayhem Dominus", "Heartless Hidetsugu", "Fiery Emancipation"), ["Beseech the Mirror"],
             ["Heartless Hidetsugu", "Fiery Emancipation", "Mogis, God of Slaughter"], "BBBC", True),
        ])

    def test_where_the_card_puts_the_piece(self):
        line, heliod = self.line, [self.HELIOD]
        ballista = line(self.HELIOD, "Walking Ballista", minX={"Walking Ballista": 2})
        top = line("Sensei's Divining Top", "Mystic Forge", "Glaring Fleshraker", startPiece="Sensei's Divining Top")
        forge_out = ["Mystic Forge", "Glaring Fleshraker"]
        self.check([
            # Onto the battlefield (Whir of Invention): never a minX piece nor
            # a start piece. To the hand (Fabricate, {2}{U}): the piece is
            # cast, Walking Ballista at X = 2 ({4}), Sensei's Divining Top {1}.
            ("Whir of Invention, a minX piece", ballista, ["Whir of Invention"], heliod, "UUU" + self.SPARE, False),
            ("Fabricate, a minX piece, pool U + 6", ballista, ["Fabricate"], heliod, "U" + "C" * 6, True),
            ("Fabricate, a minX piece, pool U + 5", ballista, ["Fabricate"], heliod, "U" + "C" * 5, False),
            ("Whir of Invention, a start piece", top, ["Whir of Invention"], forge_out, "UUU" + self.SPARE, False),
            ("Fabricate, a start piece, pool U + 3", top, ["Fabricate"], forge_out, "UCCC", True),
            ("Fabricate, a start piece, pool U + 2", top, ["Fabricate"], forge_out, "UCC", False),
            # Decision 5: back to the hand, the piece is cast and paid.
            # Elena, Turk Recruit ({2}{W}) returns Walking Ballista, cast at
            # X = 2: {2}{W} + {4}.
            ("Elena returns Walking Ballista, pool W + 6", ballista, ["Elena, Turk Recruit"], heliod,
             "W" + "C" * 6, True),
            ("Elena returns Walking Ballista, pool W + 5", ballista, ["Elena, Turk Recruit"], heliod,
             "W" + "C" * 5, False),
            # Eternal Witness ({1}{G}{G}) returns the start piece: + {1}.
            ("Eternal Witness returns the start piece, pool GG + 2", top, ["Eternal Witness"], forge_out,
             "GGCC", True),
            ("Eternal Witness returns the start piece, pool GG + 1", top, ["Eternal Witness"], forge_out,
             "GGC", False),
            # Pinnacle Monk ({3}{R}{R}) returns Twinflame ({1}{R}) to the hand.
            ("Pinnacle Monk returns Twinflame, pool RRR + 4", line("Twinflame", "Dualcaster Mage"),
             ["Pinnacle Monk // Mystic Peak"], ["Dualcaster Mage"], "RRRCCCC", True),
            ("Pinnacle Monk returns Twinflame, pool RRR + 3", line("Twinflame", "Dualcaster Mage"),
             ["Pinnacle Monk // Mystic Peak"], ["Dualcaster Mage"], "RRRCCC", False),
            # Cast from the graveyard: Flashback ({R}) and Reiterate
            # ({1}{R}{R}) cast with flashback.
            ("Flashback casts Reiterate, pool RRR + 1", line("Reiterate", self.HELIOD), ["Flashback"], heliod,
             "RRRC", True),
            ("Flashback casts Reiterate, pool RRR", line("Reiterate", self.HELIOD), ["Flashback"], heliod,
             "RRR", False),
            # Beseech the Mirror with a bargain object out (Thornbite Staff):
            # free only for a piece of mana value 4 or less that is not a
            # minX piece. Heartless Hidetsugu ({3}{R}{R}, mana value 5) and
            # Walking Ballista at X = 2 go to the hand and are paid.
            ("Beseech, mana value 5, pool BBBRR + 4", line("Heartless Hidetsugu", self.HELIOD),
             ["Beseech the Mirror"], [self.HELIOD, "Thornbite Staff"], "BBBRR" + "C" * 4, True),
            ("Beseech, mana value 5, pool BBBRR + 3", line("Heartless Hidetsugu", self.HELIOD),
             ["Beseech the Mirror"], [self.HELIOD, "Thornbite Staff"], "BBBRR" + "C" * 3, False),
            ("Beseech, a minX piece, pool BBB + 5", ballista, ["Beseech the Mirror"], [self.HELIOD, "Thornbite Staff"],
             "BBB" + "C" * 5, True),
            ("Beseech, a minX piece, pool BBB + 4", ballista, ["Beseech the Mirror"], [self.HELIOD, "Thornbite Staff"],
             "BBB" + "C" * 4, False),
            # On top of the library (decision 1a): nothing this turn.
            ("Vampiric Tutor", line("Ashnod's Altar", self.HELIOD), ["Vampiric Tutor"], heliod, "B" + self.SPARE,
             False),
        ])

    def test_one_use_per_card(self):
        line, heliod = self.line, [self.HELIOD]
        loop = line("Sun Titan", "Kaya's Ghostform", "Viscera Seer", "Blood Artist")
        self.check([
            # Sun Titan ({4}{W}{W}) cast as a piece returns Kaya's Ghostform
            # (mana value 1) with its enter trigger: one payment.
            ("Sun Titan as a piece returns Kaya's Ghostform, pool WW + 4", loop, ["Sun Titan"],
             ["Viscera Seer", "Blood Artist"], "WWCCCC", True),
            ("Sun Titan as a piece returns Kaya's Ghostform, pool WW + 3", loop, ["Sun Titan"],
             ["Viscera Seer", "Blood Artist"], "WWCCC", False),
            # A sorcery piece (Demonic Tutor) is cast as the piece and is not
            # also a substitute; Fabricate is.
            ("a sorcery piece is not also a substitute", line("Demonic Tutor", "Isochron Scepter"),
             ["Demonic Tutor"], [], "B" + self.SPARE, False),
            ("the sorcery piece and Fabricate", line("Demonic Tutor", "Isochron Scepter"),
             ["Demonic Tutor", "Fabricate"], [], "BU" + "C" * 5, True),
            # Probe Twofold has both roles and supplies one piece; with
            # Fabricate it supplies the other: {1} + {3} + {2}{U} + {2}.
            ("a card with both roles supplies one piece", line("Ashnod's Altar", "Isochron Scepter", self.HELIOD),
             ["Probe Twofold"], heliod, "U" + self.SPARE, False),
            ("a card with both roles and Fabricate, pool U + 8",
             line("Ashnod's Altar", "Isochron Scepter", self.HELIOD), ["Probe Twofold", "Fabricate"], heliod,
             "U" + "C" * 8, True),
            ("a card with both roles and Fabricate, pool U + 7",
             line("Ashnod's Altar", "Isochron Scepter", self.HELIOD), ["Probe Twofold", "Fabricate"], heliod,
             "U" + "C" * 7, False),
        ])

    def test_a_later_self_on_death_or_none_card_supplies_nothing(self):
        line = self.line("Blood Artist", self.HELIOD)
        every = "WWWUUUBBBRRRGGG" + self.SPARE
        self.check([
            ("later: Fauna Shaman, a creature card to discard", line, ["Fauna Shaman", "Viscera Seer"],
             [self.HELIOD], every, False),
            ("self: Bloodghast", line, ["Bloodghast"], [self.HELIOD], every, False),
            ("on_death: Gift of Immortality", line, ["Gift of Immortality"], [self.HELIOD], every, False),
            ("none: Living Death", line, ["Living Death"], [self.HELIOD], every, False),
            # Reanimate ({B}) puts Blood Artist onto the battlefield.
            ("to_battlefield: Reanimate, pool B", line, ["Reanimate"], [self.HELIOD], "B", True),
        ])

    def test_every_payable_assignment_is_tried(self):
        line = self.line
        self.check([
            # Eladamri's Call ({G}{W}) is the cheapest tutor for Blood Artist
            # but cannot be paid from black mana; Grim Tutor ({1}{B}{B}) can:
            # {1}{B}{B} + {1}{B}.
            ("an off-colour cheapest tutor, pool BBBBB", line("Blood Artist", self.HELIOD),
             ["Eladamri's Call", "Grim Tutor"], [self.HELIOD], "BBBBB", True),
            ("an off-colour cheapest tutor, pool BBBB", line("Blood Artist", self.HELIOD),
             ["Eladamri's Call", "Grim Tutor"], [self.HELIOD], "BBBB", False),
            # Demonic Tutor finds any card, Eladamri's Call only a creature:
            # only Call -> Blood Artist, Demonic -> Isochron Scepter works.
            # {G}{W} + {1}{B} + {1}{B} + {2}.
            ("a wide and a narrow tutor, pool GWBB + 4", line("Blood Artist", "Isochron Scepter", self.HELIOD),
             ["Demonic Tutor", "Eladamri's Call"], [self.HELIOD], "GWBBCCCC", True),
            ("a wide and a narrow tutor, pool GWBB + 3", line("Blood Artist", "Isochron Scepter", self.HELIOD),
             ["Demonic Tutor", "Eladamri's Call"], [self.HELIOD], "GWBBCCC", False),
        ])

    @staticmethod
    def pinned_deal(opening: list[str], library: list[str]) -> tuple[list[str], object]:
        """(the deck, a random.shuffle that puts it in a fixed order). The
        games below mock only the randomness: commander_mulligan_goldfish
        deals its seven from the shuffled library's end and every draw pops
        the end, so the order is ``library`` (its last card the first draw)
        under ``opening`` (its first card dealt first)."""
        order = list(library) + list(reversed(opening))

        def shuffle(cards: list[str]) -> None:
            assert sorted(cards) == sorted(order), "the pinned order is not the deck"
            cards[:] = order

        return order, shuffle

    def test_the_mana_held_back_keeps_the_payable_assignment(self):
        """Pinned game (random.shuffle pinned). Line: Blood Artist + Isochron
        Scepter. Kept seven: three Swamps, the Scepter, Eladamri's Call
        ({G}{W}), Grim Tutor ({1}{B}{B}) and Filler 0 ({2}); draws: Fillers
        1, 2 and 3 on turns 1 to 3, a Swamp on turns 4 and 5. Turn 2: the
        Scepter. Turn 3: three Swamps, the gate ({1}{B}{B} + {1}{B}) is out
        of reach: Filler 0. Turn 4: Fillers 1 and 2. Turn 5: five Swamps
        reach the gate through Grim Tutor, so Filler 3 is held and the gate
        is ready that turn."""
        swamp = CARDS["Swamp"]
        fillers = [f"Filler {i}" for i in range(4)]
        bears = [f"Bear {i}" for i in range(20)]
        opening = ["Swamp", "Swamp", "Swamp", "Isochron Scepter", "Eladamri's Call", "Grim Tutor", "Filler 0"]
        library = ["Blood Artist"] + bears + ["Swamp", "Swamp", "Filler 3", "Filler 2", "Filler 1"]
        names = list(dict.fromkeys(opening + library))
        metadata = {name: FLEET_METADATA[name] for name in ("Isochron Scepter", "Eladamri's Call", "Grim Tutor",
                                                           "Blood Artist")}
        metadata.update({"Swamp": swamp, self.COMMANDER: self.SYNTHETIC[self.COMMANDER]})
        metadata.update({name: {"type_line": "Sorcery", "mana_cost": "{2}", "cmc": 2.0, "oracle_text": "",
                                "colors": []} for name in fillers})
        metadata.update({name: {"type_line": "Sorcery", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "",
                                "colors": []} for name in bears})
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **self.TAGS.get(name, {})) for name in names],
                     "winConditions": [self.line("Blood Artist", "Isochron Scepter")]}
        decklist, shuffle = self.pinned_deal(opening, library)
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER, ["B"],
                                                  "synthetic-substitutes")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual([casts[turn] for turn in (2, 3, 4, 5)],
                         [["Isochron Scepter"], ["Filler 0"], ["Filler 1", "Filler 2"], []])
        self.assertEqual([by_turn[turn]["comboLethal"] for turn in (4, 5)], [0, 1])

    def test_more_restrictions_and_cost_objects(self):
        line, heliod = self.line, [self.HELIOD]
        hidetsugu = line("Heartless Hidetsugu", "Solphim, Mayhem Dominus")
        self.check([
            # Mogis, God of Slaughter: "As long as your devotion to black and
            # red is less than seven, Mogis isn't a creature." Beside Heartless
            # Hidetsugu ({3}{R}{R}) and Mogis ({2}{B}{R}) the devotion is 4:
            # Diabolic Intent ({1}{B}, sacrifice a creature) has nothing to
            # sacrifice; Viscera Seer is a creature.
            ("Diabolic Intent, Mogis below seven devotion", hidetsugu, ["Diabolic Intent"],
             ["Heartless Hidetsugu", "Mogis, God of Slaughter"], "BRR" + self.SPARE, False),
            ("Diabolic Intent, Mogis and Viscera Seer", hidetsugu, ["Diabolic Intent"],
             ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Viscera Seer"], "BRR" + self.SPARE, True),
            # Fiery Emancipation ({3}{R}{R}{R}) makes it 2 + 2 + 3 = 7: Mogis
            # is a creature, sacrificed; {1}{B} + Solphim's {2}{R}{R}.
            ("Diabolic Intent, Mogis at seven devotion, pool BRR + 3", hidetsugu, ["Diabolic Intent"],
             ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Fiery Emancipation"], "BRRCCC", True),
            ("Diabolic Intent, Mogis at seven devotion, pool BRR + 2", hidetsugu, ["Diabolic Intent"],
             ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Fiery Emancipation"], "BRRCC", False),
            # Xenagos, God of Revels ({3}{R}{G}): "As long as your devotion to
            # red and green is less than seven, Xenagos isn't a creature."
            # Raph & Mikey, Troublemakers ({5}{R/G}{R/G}), a piece, adds two,
            # each hybrid symbol once; Hardened Scales ({G}) and Doubling
            # Season ({4}{G}) one each: 6, not a creature. Fiery Emancipation
            # ({3}{R}{R}{R}) instead: 7. Diabolic Intent finds Ashnod's Altar
            # ({3}).
            ("Diabolic Intent, Xenagos at six devotion", line("Ashnod's Altar", "Raph & Mikey, Troublemakers"),
             ["Diabolic Intent"],
             ["Raph & Mikey, Troublemakers", "Xenagos, God of Revels", "Hardened Scales", "Doubling Season"],
             "B" + self.SPARE, False),
            ("Diabolic Intent, Xenagos at seven devotion", line("Ashnod's Altar", "Raph & Mikey, Troublemakers"),
             ["Diabolic Intent"], ["Raph & Mikey, Troublemakers", "Xenagos, God of Revels", "Fiery Emancipation"],
             "B" + self.SPARE, True),
            # A hybrid symbol counts toward its second colour too. Heliod,
            # Sun-Crowned ({2}{W}): "As long as your devotion to white is less
            # than five, Heliod isn't a creature." Zirda, the Dawnwaker
            # ({1}{R/W}{R/W}) adds two, Mikey & Leo, Chaos & Order
            # ({G/W}{G/W}) two: 5, a creature; Elena, Turk Recruit ({2}{W})
            # in Mikey & Leo's place adds one: 4. Both are pieces.
            ("Diabolic Intent, Heliod at five devotion",
             line("Ashnod's Altar", "Zirda, the Dawnwaker", "Mikey & Leo, Chaos & Order"), ["Diabolic Intent"],
             ["Zirda, the Dawnwaker", "Mikey & Leo, Chaos & Order", self.HELIOD], "B" + self.SPARE, True),
            ("Diabolic Intent, Heliod at four devotion",
             line("Ashnod's Altar", "Zirda, the Dawnwaker", "Elena, Turk Recruit"), ["Diabolic Intent"],
             ["Zirda, the Dawnwaker", "Elena, Turk Recruit", self.HELIOD], "B" + self.SPARE, False),
            # A Phyrexian symbol counts toward its colour: Norn's Annex
            # ({3}{W/P}{W/P}) adds two white beside Zirda's two: 5. (A hybrid
            # Phyrexian card such as Ajani, Sleeper Agent stops the export,
            # owner decision 2026-11-30.)
            ("Diabolic Intent, Heliod at five devotion with Norn's Annex",
             line("Ashnod's Altar", "Zirda, the Dawnwaker"), ["Diabolic Intent"],
             ["Zirda, the Dawnwaker", self.HELIOD, "Norn's Annex"], "B" + self.SPARE, True),
            # A Room is played as its first door, whose cost alone counts
            # (only an unlocked door's characteristics are on the battlefield):
            # Unholy Annex ({2}{B}; Ritual Chamber {3}{B}{B} locked) and
            # Spiked Corridor ({3}{R}; Torture Pit {3}{R} locked) add one each:
            # 2 + 2 + 1 + 1 = 6; Dragon Tempest ({1}{R}) makes it 7.
            ("Diabolic Intent, Mogis at six devotion with two Rooms", hidetsugu, ["Diabolic Intent"],
             ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Unholy Annex // Ritual Chamber",
              "Spiked Corridor // Torture Pit"], "BRR" + self.SPARE, False),
            ("Diabolic Intent, Mogis at seven devotion with two Rooms", hidetsugu, ["Diabolic Intent"],
             ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Unholy Annex // Ritual Chamber",
              "Spiked Corridor // Torture Pit", "Dragon Tempest"], "BRR" + self.SPARE, True),
            # Natural Order ({2}{G}{G}) sacrifices a green creature: Xenagos
            # (red and green) at seven devotion is one; it puts Scurry Oak
            # onto the battlefield, not paid. At six it is not a creature.
            ("Natural Order, Xenagos at seven devotion, pool GG + 2",
             line("Scurry Oak", "Raph & Mikey, Troublemakers"), ["Natural Order"],
             ["Raph & Mikey, Troublemakers", "Xenagos, God of Revels", "Fiery Emancipation"], "GGCC", True),
            ("Natural Order, Xenagos at seven devotion, pool GG + 1",
             line("Scurry Oak", "Raph & Mikey, Troublemakers"), ["Natural Order"],
             ["Raph & Mikey, Troublemakers", "Xenagos, God of Revels", "Fiery Emancipation"], "GGC", False),
            ("Natural Order, Xenagos at six devotion", line("Scurry Oak", "Raph & Mikey, Troublemakers"),
             ["Natural Order"],
             ["Raph & Mikey, Troublemakers", "Xenagos, God of Revels", "Hardened Scales", "Doubling Season"],
             "GG" + self.SPARE, False),
            # In the hand a god is a creature card, whatever the devotion.
            ("Probe Discard Tutor discards Mogis from the hand, pool 4", line("Ashnod's Altar", self.HELIOD),
             ["Probe Discard Tutor", "Mogis, God of Slaughter"], heliod, "CCCC", True),
            # A piece of the line in hand is never discarded: Blood Artist is
            # the only creature card; Viscera Seer beside it can be.
            ("Probe Discard Tutor, only a line piece to discard",
             line("Ashnod's Altar", "Blood Artist", self.HELIOD), ["Probe Discard Tutor", "Blood Artist"], heliod,
             "B" + self.SPARE, False),
            ("Probe Discard Tutor, a line piece and Viscera Seer, pool B + 5",
             line("Ashnod's Altar", "Blood Artist", self.HELIOD),
             ["Probe Discard Tutor", "Blood Artist", "Viscera Seer"], heliod, "B" + "C" * 5, True),
            # Probe Artifact Tutor ({1}, sacrifice an artifact) finds Ashnod's
            # Altar ({3}): Thornbite Staff, an artifact, can be sacrificed;
            # Viscera Seer, a creature, cannot; nor Isochron Scepter, a piece.
            ("an artifact to sacrifice, pool 4", line("Ashnod's Altar", self.HELIOD), ["Probe Artifact Tutor"],
             [self.HELIOD, "Thornbite Staff"], "CCCC", True),
            ("an artifact to sacrifice, pool 3", line("Ashnod's Altar", self.HELIOD), ["Probe Artifact Tutor"],
             [self.HELIOD, "Thornbite Staff"], "CCC", False),
            ("only a creature, no artifact, to sacrifice", line("Ashnod's Altar", self.HELIOD),
             ["Probe Artifact Tutor"], [self.HELIOD, "Viscera Seer"], self.SPARE, False),
            ("only an artifact line piece to sacrifice", line("Ashnod's Altar", "Isochron Scepter"),
             ["Probe Artifact Tutor"], ["Isochron Scepter"], self.SPARE, False),
            # Probe Discard Tutor ({1}, discard a creature card): Viscera Seer
            # in hand can be discarded; Eternal Witness cannot when the same
            # assignment uses it to return Isochron Scepter; a sorcery card
            # (Demonic Tutor, unused) is not a creature card.
            ("a creature card to discard, pool 4", line("Ashnod's Altar", self.HELIOD),
             ["Probe Discard Tutor", "Viscera Seer"], heliod, "CCCC", True),
            ("only a sorcery card to discard", line("Ashnod's Altar", self.HELIOD),
             ["Probe Discard Tutor", "Twinflame"], heliod, self.SPARE, False),
            # The commander, a creature card, is never discarded, should the
            # hand ever hold it.
            ("only the commander to discard", line("Ashnod's Altar", self.HELIOD),
             ["Probe Discard Tutor", self.COMMANDER], heliod, self.SPARE, False),
            ("the only creature card is used by the same assignment",
             line("Ashnod's Altar", "Isochron Scepter", self.HELIOD), ["Probe Discard Tutor", "Eternal Witness"],
             heliod, "GG" + self.SPARE, False),
            ("a spare creature card beside the one the assignment uses",
             line("Ashnod's Altar", "Isochron Scepter", self.HELIOD),
             ["Probe Discard Tutor", "Eternal Witness", "Viscera Seer"], heliod, "GG" + self.SPARE, True),
            # A Changeling card has every creature subtype: Goblin Matron
            # ({2}{R}) finds Changeling Outcast ({B}), a Shapeshifter...
            ("Goblin Matron finds a Changeling, pool RB + 2", line("Changeling Outcast", self.HELIOD),
             ["Goblin Matron"], heliod, "RBCC", True),
            ("Goblin Matron finds a Changeling, pool RB + 1", line("Changeling Outcast", self.HELIOD),
             ["Goblin Matron"], heliod, "RBC", False),
            # ...but not the Aura subtype (Probe Aura Seek, {1}).
            ("an Aura tutor and a Changeling", line("Changeling Outcast", self.HELIOD), ["Probe Aura Seek"],
             heliod, "B" + self.SPARE, False),
            # Colour C is colourless (Probe Colorless Seek, {1}): Glaring
            # Fleshraker ({2}{C}) yes, Blood Artist (black) no.
            ("a colourless tutor, a colourless piece, pool C + 3", line("Glaring Fleshraker", self.HELIOD),
             ["Probe Colorless Seek"], heliod, "CCCC", True),
            ("a colourless tutor, a black piece", line("Blood Artist", self.HELIOD), ["Probe Colorless Seek"],
             heliod, "B" + self.SPARE, False),
            # The printed mana value, not the cost read: Zirda, the Dawnwaker
            # ({1}{R/W}{R/W}) has mana value 3, above Shepherd of the Cosmos's
            # "mana value 2 or less"; Blood Artist (2) is not.
            ("Shepherd of the Cosmos, Zirda (mana value 3)", line("Zirda, the Dawnwaker", self.HELIOD),
             ["Shepherd of the Cosmos"], heliod, "WW" + self.SPARE, False),
            ("Shepherd of the Cosmos, Blood Artist (mana value 2), pool WW + 4", line("Blood Artist", self.HELIOD),
             ["Shepherd of the Cosmos"], heliod, "WWCCCC", True),
        ])

    def test_more_destinations(self):
        line, heliod = self.line, [self.HELIOD]
        top = line("Sensei's Divining Top", "Mystic Forge", "Glaring Fleshraker", startPiece="Sensei's Divining Top")
        self.check([
            # A non-permanent piece never goes onto the battlefield: Probe Put
            # Back returns any card there, not Twinflame (a sorcery).
            ("onto the battlefield, a sorcery piece", line("Twinflame", self.HELIOD), ["Probe Put Back"], heliod,
             self.SPARE, False),
            ("onto the battlefield, a permanent piece, pool 1", line("Isochron Scepter", self.HELIOD),
             ["Probe Put Back"], heliod, "C", True),
            # Bargained Beseech the Mirror casts the start piece (Sensei's
            # Divining Top, mana value 1) free: its own cost only, with
            # Thornbite Staff as the bargain object; by the hand route + {1}.
            ("Beseech bargained casts the start piece, pool its own cost", top, ["Beseech the Mirror"],
             ["Mystic Forge", "Glaring Fleshraker", "Thornbite Staff"], "BBBC", True),
            ("Beseech, the start piece, no bargain object, pool its own cost", top, ["Beseech the Mirror"],
             ["Mystic Forge", "Glaring Fleshraker"], "BBBC", False),
        ])

    def assembly_game(self, slots, opening, library, fillers) -> tuple:
        """One pinned game (pinned_deal) with one table line; (casts by turn,
        the line's assembly turn). ``opening``: the seven kept; ``library``:
        its last card the first draw. ``fillers``: name -> (mana cost, mana
        value) of made-up sorceries with no text; "Bear N" are made-up {9}
        sorceries."""
        names = list(dict.fromkeys(opening + library))
        metadata = {name: self.SYNTHETIC.get(name) or FLEET_METADATA.get(name) for name in names + [self.COMMANDER]}
        metadata.update({name: {"type_line": "Sorcery", "mana_cost": cost, "cmc": float(mana_value),
                                "oracle_text": "", "colors": []} for name, (cost, mana_value) in fillers.items()})
        metadata.update({name: {"type_line": "Sorcery", "mana_cost": "{9}", "cmc": 9.0, "oracle_text": "",
                                "colors": []} for name in names if name.startswith("Bear ")})
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **self.TAGS.get(name, {})) for name in names]}
        combo = {"name": "Probe table line", "slots": slots, "requiresCommander": False}
        decklist, shuffle = self.pinned_deal(opening, library)
        with patch.dict(exporter.KEY_COMBOS, {"synthetic-assembly-game": [combo]}):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER,
                                                      ["W", "U", "B", "R", "G"], "synthetic-assembly-game")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            _, assembly = exporter.simulate_goldfish_game(decklist, context, 6)
        return casts, assembly[0]

    def test_the_mana_held_back_keeps_a_payable_assembly(self):
        """Pinned games (random.shuffle pinned), one table line each. (a)
        Sensei's Divining Top + Blood Artist; kept seven: three Swamps, Top,
        Eladamri's Call ({G}{W}), Grim Tutor ({1}{B}{B}) and Phyrexian Arena
        ({1}{B}{B}); every draw a {9} Bear. Turn 1: Top. Turn 3: three Swamps
        pay Grim Tutor, not Eladamri's Call, so Arena is held and the line is
        assembled that turn. (b) Blood Artist + Isochron Scepter, both in the
        library; kept seven: a Swamp, a Plains, a Forest, a Wastes, Demonic
        Tutor ({1}{B}), Eladamri's Call and Filler A ({3}); the turn-1 draw
        is Filler B ({3}), then Bears. Turn 3: three lands, the line needs
        four: a filler. Turn 4: only Call -> Blood Artist, Demonic -> Scepter
        is an assignment ({G}{W} + {1}{B}): the second filler is held and the
        line is assembled that turn."""
        bears = [f"Bear {i}" for i in range(20)]
        casts, turn = self.assembly_game(
            [["Sensei's Divining Top"], ["Blood Artist"]],
            ["Swamp", "Swamp", "Swamp", "Sensei's Divining Top", "Eladamri's Call", "Grim Tutor", "Phyrexian Arena"],
            ["Blood Artist"] + bears, {})
        self.assertEqual(([casts[t] for t in (1, 2, 3)], turn), ([["Sensei's Divining Top"], [], []], 3))
        casts, turn = self.assembly_game(
            [["Blood Artist"], ["Isochron Scepter"]],
            ["Swamp", "Plains", "Forest", "Wastes", "Demonic Tutor", "Eladamri's Call", "Filler A"],
            ["Blood Artist", "Isochron Scepter"] + bears + ["Filler B"],
            {"Filler A": ("{3}", 3), "Filler B": ("{3}", 3)})
        self.assertEqual((casts[3], casts[4], turn), (["Filler A"], [], 4))

    def assembled(self, slots, hand, battlefield, library, mana, win_conditions=()) -> bool:
        combo = {"name": "Probe table line", "slots": slots, "requiresCommander": False}
        names = ([member for slot in slots for member in slot] + list(hand) + list(battlefield) + list(library)
                 + [piece for line in win_conditions for piece in line["pieces"]])
        context = self.context(names, win_conditions, combos=[combo])
        return exporter.combo_assembled_this_turn(
            turn=self.TURN, hand=list(hand), permanents=self.board(context, battlefield), library=list(library),
            assembly_line=context["assemblyLines"][0], profiles=context["profiles"], pool=self.pool(mana),
            commander_name=self.COMMANDER)

    def test_a_tutor_that_puts_onto_the_battlefield_fills_no_slot_with_a_min_x_piece(self):
        # Walking Ballista ({X}{X}: "enters with X +1/+1 counters") put onto
        # the battlefield has X = 0. A to_battlefield tutor (Probe Put Tutor,
        # {1}) fills no slot with it only when every combo line of the deck
        # naming it prices it at a minimum X (minX): perpetual-bloom's three
        # lines (2), the-white-forge's two (2 and 1). A line naming it with no
        # minX works at X = 0, so the tutor fills its slot, alone or beside a
        # line with minX (eternal-harvest: 1 on its drain-payoff line, none on
        # its free-outlet line). Heliod, Sun-Crowned (no {X}) is put either
        # way, and a tutor to the hand (Demonic Tutor, {1}{B}) fills
        # Ballista's slot either way. xRefused (the methodology clause) names
        # Ballista when the deck holds the put tutor and every line naming
        # Ballista prices it, wherever Ballista is.
        heliod_ballista = [["Heliod, Sun-Crowned"], ["Walking Ballista"]]
        priced = self.line("Heliod, Sun-Crowned", "Walking Ballista", minX={"Walking Ballista": 2})
        priced_too = self.line("Walking Ballista", "Mikaeus, the Unhallowed", minX={"Walking Ballista": 1})
        at_zero = self.line("Walking Ballista", "Mikaeus, the Unhallowed")
        bare = self.line("Heliod, Sun-Crowned", "Walking Ballista")
        put_ballista = (["Heliod, Sun-Crowned", "Probe Put Tutor"], ["Walking Ballista"], "C")
        ballista = ["Walking Ballista"]
        cases = [
            ("(c) every line names it with minX", put_ballista, [priced, priced_too], False, ballista),
            ("(c) its one line names it with minX", put_ballista, [priced], False, ballista),
            ("(a) its one line names it without minX", put_ballista, [bare], True, []),
            ("(b) one line with minX, one without", put_ballista, [priced, at_zero], True, []),
            ("no combo line names it", put_ballista, [], True, []),
            ("minX: put onto the battlefield: Heliod", (["Walking Ballista", "Probe Put Tutor"],
                                                       ["Heliod, Sun-Crowned"], "C"), [priced], True, ballista),
            ("minX: to the hand: Ballista", (["Heliod, Sun-Crowned", "Demonic Tutor"], ["Walking Ballista"], "BC"),
             [priced], True, []),
        ]
        for label, (hand, library, mana), win_conditions, want, want_refused in cases:
            with self.subTest(label):
                self.assertEqual(self.assembled(heliod_ballista, hand, [], library, mana, win_conditions), want)
                combo = {"name": "Probe table line", "slots": heliod_ballista, "requiresCommander": False}
                names = [m for slot in heliod_ballista for m in slot] + hand + library + [
                    piece for line in win_conditions for piece in line["pieces"]]
                refused = self.context(names, win_conditions, combos=[combo])["assemblyLines"][0]["xRefused"]
                self.assertEqual(refused, want_refused)

    def test_assembly_pays_the_fetch_and_keeps_a_member_in_each_filled_slot(self):
        scepter_altar = [["Isochron Scepter"], ["Ashnod's Altar"]]
        cases = [
            # Fabricate ({2}{U}) fetches Ashnod's Altar; the Altar is not paid.
            ("the fetch only, pool U + 2", scepter_altar, ["Isochron Scepter", "Fabricate"], [],
             ["Ashnod's Altar"], "UCC", True),
            ("the fetch only, pool U + 1", scepter_altar, ["Isochron Scepter", "Fabricate"], [],
             ["Ashnod's Altar"], "UC", False),
            ("the target is gone from the library", scepter_altar, ["Isochron Scepter", "Fabricate"], [],
             [], "U" + self.SPARE, False),
            # Final Parting ({3}{B}{B}): the card for the hand.
            ("Final Parting's hand half, pool BB + 3", scepter_altar, ["Isochron Scepter", "Final Parting"], [],
             ["Ashnod's Altar"], "BBCCC", True),
            ("Final Parting's hand half, pool BB + 2", scepter_altar, ["Isochron Scepter", "Final Parting"], [],
             ["Ashnod's Altar"], "BBCC", False),
            # Stoneforge Mystic ({1}{W}) fills its own slot and, cast, fetches
            # the Sword for the other.
            ("a permanent member that is a tutor, pool W + 1", [["Stoneforge Mystic"], ["Sword of Feast and Famine"]],
             ["Stoneforge Mystic"], [], ["Sword of Feast and Famine"], "WC", True),
            ("a permanent member that is a tutor, pool W", [["Stoneforge Mystic"], ["Sword of Feast and Famine"]],
             ["Stoneforge Mystic"], [], ["Sword of Feast and Famine"], "W", False),
            # Demonic Tutor, a sorcery, cast leaves its slot: only with a
            # second member of that slot in hand.
            ("a sorcery member that is its slot's only card", [["Demonic Tutor"], ["Ashnod's Altar"]],
             ["Demonic Tutor"], [], ["Ashnod's Altar"], "B" + self.SPARE, False),
            ("a sorcery member with another member of its slot", [["Demonic Tutor", "Grim Tutor"], ["Ashnod's Altar"]],
             ["Demonic Tutor", "Grim Tutor"], [], ["Ashnod's Altar"], "BC", True),
            # Diabolic Intent ({1}{B}) sacrifices a creature: a member of a
            # filled slot that keeps another drawn member.
            ("a spare member pays the sacrifice", [["Viscera Seer", "Blood Artist"], ["Ashnod's Altar"]],
             ["Diabolic Intent"], ["Viscera Seer", "Blood Artist"], ["Ashnod's Altar"], "BC", True),
            ("the slot's only member cannot pay it", [["Viscera Seer", "Blood Artist"], ["Ashnod's Altar"]],
             ["Diabolic Intent"], ["Viscera Seer"], ["Ashnod's Altar", "Blood Artist"], "B" + self.SPARE, False),
            # Every assignment is tried here too: Eladamri's Call ({G}{W}),
            # the cheapest tutor for Blood Artist, cannot be paid from black
            # mana; Grim Tutor ({1}{B}{B}) can.
            ("an off-colour cheapest tutor, pool BBB", [["Isochron Scepter"], ["Blood Artist"]],
             ["Isochron Scepter", "Eladamri's Call", "Grim Tutor"], [], ["Blood Artist"], "BBB", True),
            ("an off-colour cheapest tutor, pool BB", [["Isochron Scepter"], ["Blood Artist"]],
             ["Isochron Scepter", "Eladamri's Call", "Grim Tutor"], [], ["Blood Artist"], "BB", False),
            # Two open slots: Eladamri's Call can fetch only Blood Artist, so
            # Demonic Tutor fetches Isochron Scepter: {G}{W} + {1}{B}.
            ("a wide and a narrow tutor, pool GWB + 1", [["Blood Artist"], ["Isochron Scepter"]],
             ["Demonic Tutor", "Eladamri's Call"], [], ["Blood Artist", "Isochron Scepter"], "GWBC", True),
            ("a wide and a narrow tutor, pool GWB", [["Blood Artist"], ["Isochron Scepter"]],
             ["Demonic Tutor", "Eladamri's Call"], [], ["Blood Artist", "Isochron Scepter"], "GWB", False),
            # Beseech the Mirror fills a slot by its route to the hand: its own
            # cost ({1}{B}{B}{B}), even with a bargain object out.
            ("Beseech the Mirror, pool its own cost", [["Isochron Scepter"], ["Ashnod's Altar"]],
             ["Isochron Scepter", "Beseech the Mirror"], ["Thornbite Staff"], ["Ashnod's Altar"], "BBBC", True),
            ("Beseech the Mirror, pool one short", [["Isochron Scepter"], ["Ashnod's Altar"]],
             ["Isochron Scepter", "Beseech the Mirror"], ["Thornbite Staff"], ["Ashnod's Altar"], "BBB", False),
            # ... and with no bargain object at all.
            ("Beseech the Mirror, nothing on the battlefield, pool its own cost",
             [["Isochron Scepter"], ["Ashnod's Altar"]], ["Isochron Scepter", "Beseech the Mirror"], [],
             ["Ashnod's Altar"], "BBBC", True),
            # A tutor that puts the card onto the battlefield (Probe Put Tutor)
            # fetches a permanent member, not an instant or sorcery one.
            ("onto the battlefield, a sorcery member", [["Isochron Scepter"], ["Twinflame"]],
             ["Isochron Scepter", "Probe Put Tutor"], [], ["Twinflame"], self.SPARE, False),
            ("onto the battlefield, a permanent member", [["Isochron Scepter"], ["Ashnod's Altar"]],
             ["Isochron Scepter", "Probe Put Tutor"], [], ["Ashnod's Altar"], "C", True),
            # Mogis, God of Slaughter below seven devotion (Heartless Hidetsugu
            # and Mogis: 4) is not a creature to sacrifice for Diabolic Intent;
            # with Fiery Emancipation (7) it is.
            ("Diabolic Intent, Mogis below seven devotion", [["Heartless Hidetsugu"], ["Solphim, Mayhem Dominus"]],
             ["Diabolic Intent"], ["Heartless Hidetsugu", "Mogis, God of Slaughter"],
             ["Solphim, Mayhem Dominus"], "B" + self.SPARE, False),
            ("Diabolic Intent, Mogis and Viscera Seer", [["Heartless Hidetsugu"], ["Solphim, Mayhem Dominus"]],
             ["Diabolic Intent"], ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Viscera Seer"],
             ["Solphim, Mayhem Dominus"], "B" + self.SPARE, True),
            ("Diabolic Intent, Mogis at seven devotion", [["Heartless Hidetsugu"], ["Solphim, Mayhem Dominus"]],
             ["Diabolic Intent"], ["Heartless Hidetsugu", "Mogis, God of Slaughter", "Fiery Emancipation"],
             ["Solphim, Mayhem Dominus"], "B" + self.SPARE, True),
        ]
        for label, slots, hand, battlefield, library, mana, expected in cases:
            with self.subTest(label):
                self.assertEqual(self.assembled(slots, hand, battlefield, library, mana), expected)


class SubstituteTagVocabularyTests(unittest.TestCase):
    """The tag checks (gate_tags_lib.entry_errors) are one definition: the
    validator reports exactly what the exporter raises on, for an unknown
    field or value, a tag without its role, a missing recursion_mode on a
    non-land recursion entry of a deck with a combo win condition (rule B9),
    and an "X" cap on a card that pays no {X}. The validator reads each card's
    front face (type line, mana cost) from the oracle mirror
    (load_scryfall_name_index, here a mirror written in its shape: a
    two-faced card's costs on its faces), the exporter from the card
    metadata: both are given the same cards here."""

    COMMANDER = "Probe Rule Commander"
    METADATA = dict(ComboCheckSubstituteTests.SYNTHETIC, **{
        name: FLEET_METADATA[name] for name in ("Reanimate", "Demonic Tutor", "Blood Artist", "Isochron Scepter",
                                                "Academy Ruins", "Viscera Seer", "Whir of Invention",
                                                "Agadeem's Awakening // Agadeem, the Undercrypt",
                                                "Pinnacle Monk // Mystic Peak", "Genesis Hydra")}, **{
        # Printed costs with a symbol the goldfish does not price.
        "Probe Generic Hybrid": {"name": "Probe Generic Hybrid", "type_line": "Creature — Probe",
                                 "mana_cost": "{2/W}{2/W}", "cmc": 4, "oracle_text": ""},
        "Probe Snow": {"name": "Probe Snow", "type_line": "Creature — Probe", "mana_cost": "{1}{S}", "cmc": 2,
                       "oracle_text": ""},
        "Probe Snow Commander": {"name": "Probe Snow Commander", "type_line": "Legendary Creature — Probe",
                                 "mana_cost": "{2}{S}{B}", "cmc": 4, "oracle_text": ""}})
    LINE = {"title": "Probe line", "kind": "combo", "pieces": ["Blood Artist", "Isochron Scepter"],
            "cards": ["Blood Artist", "Isochron Scepter"]}

    def mirror_cards(self) -> list[dict]:
        cards = []
        for name, meta in self.METADATA.items():
            type_lines = meta["type_line"].split(" // ")
            if len(type_lines) == 1:
                cards.append({"name": name, "type_line": meta["type_line"], "mana_cost": meta["mana_cost"]})
                continue
            faces = [{"name": face, "type_line": type_line, "mana_cost": cost}
                     for face, type_line, cost in zip(name.split(" // "), type_lines, [meta["mana_cost"], ""])]
            cards.append({"name": name, "type_line": meta["type_line"], "mana_cost": None, "card_faces": faces})
        return cards

    def outcome(self, entry, win_conditions, details=False):
        """(validator issue types, or their details with ``details``; exporter
        error or None) for a deck with one tagged entry."""
        validator = importlib.import_module("scripts.validate_deck_json")
        names = ["Blood Artist", "Isochron Scepter", entry["name"]]
        deck = {"id": "test-deck", "commander": self.COMMANDER, "winConditions": list(win_conditions),
                "decklist": [{"name": name, **FIXTURE_ROLE} for name in names[:2]] + [entry]}
        with tempfile.TemporaryDirectory() as tmpdir:
            mirror_file = Path(tmpdir) / "scryfall-oracle.json"
            mirror_file.write_text(json.dumps(self.mirror_cards()))
            deck_file = Path(tmpdir) / "deck.json"
            deck_file.write_text(json.dumps(deck))
            issues = validator.validate_deck_json([deck_file], validator.load_scryfall_name_index(mirror_file))
        try:
            exporter.build_goldfish_context(names, deck, self.METADATA, self.COMMANDER, ["B"], "test-deck")
            error = None
        except ValueError as exc:
            error = str(exc)
        return [issue.detail if details else issue.issue_type for issue in issues], error

    def test_an_unknown_field_or_value_fails_in_both(self):
        cases = [
            ("a misspelt field", {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_targts": ["any"]},
             "tutor_targts: unknown field"),
            ("an unknown tutor_mode", {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_mode": "to_library"},
             "tutor_mode: 'to_library' is not one of"),
            ("an unknown target type", {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_targets": ["spell"]},
             "tutor_targets: ['spell'] is not a non-empty list"),
            ("an empty target list", {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_targets": []},
             "tutor_targets: [] is not a non-empty list"),
            ("an unknown extra cost", {"name": "Reanimate", "primary_role": "recursion",
                                       "recursion_mode": "to_battlefield", "recursion_extra_cost": "pay-life"},
             "recursion_extra_cost: 'pay-life' is not one of"),
            ("a malformed cost", {"name": "Reanimate", "primary_role": "recursion",
                                  "recursion_mode": "to_battlefield", "recursion_cost": "1B"},
             "recursion_cost: '1B' is not a mana cost"),
            # A symbol no card prints, which the exporter's cost reader would
            # take as a hybrid of white and white: one white mana.
            ("a cost symbol that does not exist", {"name": "Reanimate", "primary_role": "recursion",
                                                   "recursion_mode": "to_battlefield", "recursion_cost": "{W/W}"},
             "recursion_cost: '{W/W}' is not a mana cost"),
            ("an unknown letter in a cost", {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_cost": "{1}{Q}"},
             "tutor_cost: '{1}{Q}' is not a mana cost"),
            # Symbols no card prints: an empty or a two-letter part, a third
            # part other than P, a hybrid out of its printed order ({W/U},
            # {G/U/P} are printed), lower case, a digit that is not ASCII
            # (superscript two, Arabic-Indic three), a number with a leading
            # zero ({0} alone is printed: Ornithopter).
            *(("a cost symbol " + cost, {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_cost": cost},
               f"tutor_cost: {cost!r} is not a mana cost")
              for cost in ("{/W}", "{W/}", "{WU/B}", "{W/U/G}", "{U/W}", "{U/G/P}", "{b}", "{1}{b}", "{²}",
                           "{٣}", "{01}", "{00}")),
            # A key that only looks like a tag field is refused, not read as no tag.
            ("a key spelt tutorMode", {"name": "Demonic Tutor", "primary_role": "tutor", "tutorMode": "to_top"},
             "tutorMode: unknown field"),
            ("a key spelt tutor-mode", {"name": "Demonic Tutor", "primary_role": "tutor", "tutor-mode": "to_top"},
             "tutor-mode: unknown field"),
            ("a key spelt Recursion_Mode", {"name": "Reanimate", "primary_role": "recursion",
                                            "recursion_mode": "to_battlefield", "Recursion_Mode": "to_hand"},
             "Recursion_Mode: unknown field"),
        ]
        for label, entry, message in cases:
            for win_conditions in ([], [self.LINE]):
                with self.subTest(label, combo=bool(win_conditions)):
                    issues, error = self.outcome(entry, win_conditions)
                    self.assertEqual(issues, ["invalid_tag"])
                    self.assertIn(f"test-deck: {entry['name']}: {message}", error)

    def test_every_priced_mana_symbol_passes_both(self):
        # The symbol forms of printed costs the goldfish prices (owner decision
        # 2026-11-30), as the cards print them: Fiend Artisan {B/G}{B/G}
        # (two-colour hybrid, one mana either colour pays), Birthing Pod
        # {3}{G/P} (Phyrexian, paid with 2 life), Azorius Guildmage {W/U}{W/U}
        # and Boros Reckoner {R/W}{R/W}{R/W} (hybrids in their printed order),
        # Ornithopter {0} and Emrakul, the Aeons Torn {15}; with {X} and {C}.
        # The accepted tags hold {X}{B/G} and {1}{G/P}.
        for cost in ("{B/G}{B/G}", "{3}{G/P}", "{W/U}{W/U}", "{R/W}{R/W}{R/W}", "{0}", "{15}", "{X}{B/G}",
                     "{1}{G/P}", "{4}{C}{C}{C}"):
            with self.subTest(cost):
                entry = {"name": "Reanimate", "primary_role": "recursion", "recursion_targets": ["creature"],
                         "recursion_mode": "to_battlefield", "recursion_cost": cost}
                self.assertEqual(self.outcome(entry, [self.LINE]), ([], None))

    def test_a_printed_symbol_the_goldfish_does_not_price_fails_in_both(self):
        # Ulalek, Fused Atrocity {C/W}{C/U}{C/B}{C/R}{C/G} (colourless hybrid),
        # Tamiyo, Compleated Sage {2}{G}{G/U/P}{U} (hybrid Phyrexian),
        # Spectral Procession {2/W}{2/W}{2/W} (generic hybrid) and a snow {S}:
        # in a cost tag, refused by the tag check in both.
        for cost in ("{C/W}{C/U}{C/B}{C/R}{C/G}", "{2}{G}{G/U/P}{U}", "{2/W}{2/W}{2/W}", "{1}{S}"):
            with self.subTest(tag=cost):
                entry = {"name": "Reanimate", "primary_role": "recursion", "recursion_targets": ["creature"],
                         "recursion_mode": "to_battlefield", "recursion_cost": cost}
                issues, error = self.outcome(entry, [self.LINE])
                self.assertEqual(issues, ["invalid_tag"])
                self.assertIn(f"recursion_cost: {cost!r} is not a mana cost", error)
        # In a decklist card's printed cost: the validator reports it, the
        # export stops on it, both naming the card and the symbol.
        for name, cost, symbol in (("Probe Generic Hybrid", "{2/W}{2/W}", "{2/W}"), ("Probe Snow", "{1}{S}", "{S}")):
            with self.subTest(card=name):
                details, error = self.outcome({"name": name, "primary_role": "threat"}, [], details=True)
                self.assertEqual(len(details), 1)
                self.assertIn(f"mana cost {cost} holds {symbol}", details[0])
                self.assertIn(name, error or "")
                self.assertIn(f"mana cost {cost} holds {symbol}", error or "")

    def test_a_commander_cost_the_goldfish_does_not_price_fails_in_both(self):
        # A commander's printed cost is read too: {2}{S}{B} holds a snow symbol.
        validator = importlib.import_module("scripts.validate_deck_json")
        commander = "Probe Snow Commander"
        deck = {"id": "test-deck", "commander": commander, "decklist": [{"name": "Blood Artist", **FIXTURE_ROLE}]}
        with tempfile.TemporaryDirectory() as tmpdir:
            mirror_file = Path(tmpdir) / "scryfall-oracle.json"
            mirror_file.write_text(json.dumps(self.mirror_cards()))
            deck_file = Path(tmpdir) / "deck.json"
            deck_file.write_text(json.dumps(deck))
            issues = validator.validate_deck_json([deck_file], validator.load_scryfall_name_index(mirror_file))
        with self.assertRaises(ValueError) as raised:
            exporter.build_goldfish_context(["Blood Artist"], deck, self.METADATA, commander, ["B"], "test-deck")
        self.assertEqual(len(issues), 1)
        self.assertIn(f"{commander}: mana cost {{2}}{{S}}{{B}}", issues[0].detail)
        self.assertIn(commander, str(raised.exception))
        self.assertIn("{S}", str(raised.exception))

    # Every non-generic symbol a cost tag accepts, written out by hand: X, the
    # colours and C; the ten hybrid pairs in the order cards print them; the
    # five Phyrexian symbols (colour/P).
    ACCEPTED_SYMBOLS = [
        "X", "W", "U", "B", "R", "G", "C",
        "W/U", "U/B", "B/R", "R/G", "G/W", "W/B", "U/R", "B/G", "R/W", "G/U",
        "W/P", "U/P", "B/P", "R/P", "G/P",
    ]

    def test_every_accepted_symbol_passes_both_and_no_other(self):
        self.assertEqual(len(self.ACCEPTED_SYMBOLS), 22)
        for symbol in self.ACCEPTED_SYMBOLS:
            with self.subTest(symbol):
                entry = {"name": "Demonic Tutor", "primary_role": "tutor", "tutor_cost": "{" + symbol + "}"}
                self.assertEqual(self.outcome(entry, [self.LINE]), ([], None))
        gate_tags_lib = importlib.import_module("scripts.gate_tags_lib")
        self.assertEqual(set(gate_tags_lib.MANA_SYMBOLS), set(self.ACCEPTED_SYMBOLS))

    def test_the_checks_that_read_the_deck_and_the_card_fail_in_both(self):
        cases = [
            # Demonic Tutor ({1}{B}) has no {X} to pay: an "X" cap cannot be read.
            ("an X cap on a card that pays no {X}", {"name": "Demonic Tutor", "primary_role": "tutor",
                                                    "tutor_mv_cap": "X"}, [self.LINE],
             "tutor_mv_cap: \"X\" but the cost the card pays has no {X}"),
            # Whir of Invention ({X}{U}{U}{U}) pays {X}: passes (control).
            ("an X cap on a card that pays {X}", {"name": "Whir of Invention", "primary_role": "tutor",
                                                 "tutor_mv_cap": "X", "tutor_mode": "to_battlefield"}, [self.LINE],
             None),
            ("a recursion entry with no mode, in a deck with a combo line", {"name": "Reanimate",
                                                                             "primary_role": "recursion"},
             [self.LINE], "recursion_mode: missing on a recursion entry in a deck with a kind \"combo\" win condition"),
            ("a recursion entry with no mode, in a deck with no combo line", {"name": "Reanimate",
                                                                              "primary_role": "recursion"},
             [], None),
            ("a land recursion entry with no mode", {"name": "Academy Ruins", "primary_role": "land",
                                                     "secondary_role": "recursion"}, [self.LINE], None),
            # A modal DFC whose back face only is a land: its front face is
            # read, a sorcery (Agadeem's Awakening) or a creature (Pinnacle
            # Monk), so the mode is required.
            ("a spell-face modal DFC recursion entry with no mode",
             {"name": "Agadeem's Awakening // Agadeem, the Undercrypt", "primary_role": "recursion"}, [self.LINE],
             "recursion_mode: missing on a recursion entry in a deck with a kind \"combo\" win condition"),
            ("a creature-face modal DFC recursion entry with no mode",
             {"name": "Pinnacle Monk // Mystic Peak", "primary_role": "recursion"}, [self.LINE],
             "recursion_mode: missing on a recursion entry in a deck with a kind \"combo\" win condition"),
            # A permanent is cast before its cost tag is paid, so its printed
            # {X} counts beside the tag. Genesis Hydra ({X}{G}{G}): "When you
            # cast this spell, reveal the top X cards of your library. You may
            # put a nonland permanent card with mana value X or less from
            # among them onto the battlefield." Its trigger costs nothing more
            # than the cast: the explicit {0} cost tag says so, and the "X"
            # cap reads the X of the printed cost.
            ("an X cap on a permanent with {X} printed and a cost tag",
             {"name": "Genesis Hydra", "primary_role": "tutor",
              "tutor_targets": ["artifact", "battle", "creature", "enchantment", "planeswalker"],
              "tutor_mv_cap": "X", "tutor_cost": "{0}", "tutor_mode": "to_battlefield"}, [self.LINE], None),
            # A forgotten role: Viscera Seer tagged as a tutor without the
            # tutor role, Demonic Tutor carrying a recursion tag.
            ("a tutor tag without the tutor role", {"name": "Viscera Seer", "primary_role": "payoff",
                                                    "tutor_targets": ["any"]}, [self.LINE],
             "tutor_targets: on an entry without the tutor role"),
            ("a recursion tag without the recursion role", {"name": "Demonic Tutor", "primary_role": "tutor",
                                                            "recursion_mode": "to_hand"}, [],
             "recursion_mode: on an entry without the recursion role"),
        ]
        for label, entry, win_conditions, message in cases:
            with self.subTest(label):
                issues, error = self.outcome(entry, win_conditions)
                if message is None:
                    self.assertEqual((issues, error), ([], None))
                else:
                    self.assertEqual((issues, error), (["invalid_tag"], f"test-deck: {entry['name']}: {message}"))

    def test_a_role_that_is_not_a_string_is_reported_in_both(self):
        # Reported with its field named, not a crash that stops the report. A
        # JSON null is a value, not an omitted field: it is reported too.
        cases = [
            ({"name": "Viscera Seer", "primary_role": ["payoff"]}, "primary_role: ['payoff'] is not a string"),
            ({"name": "Demonic Tutor", "primary_role": "tutor", "secondary_role": ["recursion"],
              "tutor_targets": ["any"]}, "secondary_role: ['recursion'] is not a string"),
            ({"name": "Viscera Seer", "primary_role": None}, "primary_role: None is not a string"),
            ({"name": "Demonic Tutor", "primary_role": "tutor", "secondary_role": None, "tutor_targets": ["any"]},
             "secondary_role: None is not a string"),
        ]
        for entry, message in cases:
            for win_conditions in ([], [self.LINE]):
                with self.subTest(message, combo=bool(win_conditions)):
                    self.assertEqual(self.outcome(entry, win_conditions, details=True),
                                     ([f"Deck test-deck: {message}"], f"test-deck: {entry['name']}: {message}"))
        # Control: an omitted secondary_role is no issue.
        for win_conditions in ([], [self.LINE]):
            with self.subTest("omitted secondary_role", combo=bool(win_conditions)):
                self.assertEqual(self.outcome({"name": "Demonic Tutor", "primary_role": "tutor",
                                               "tutor_targets": ["any"]}, win_conditions), ([], None))

    def test_a_role_outside_the_taxonomy_or_a_missing_primary_role_is_reported_in_both(self):
        # The goldfish holds an instant or sorcery back by its primary role
        # (goldfish_holds_back), so a role it cannot read is refused, not read
        # as none: a missing primary role on a card whose front face is not a
        # land (a modal DFC with a spell front included), a typo, a legacy
        # word (docs/role-taxonomy.md's old vocabulary), a secondary role
        # outside the set.
        cases = [
            ({"name": "Viscera Seer"}, "primary_role: missing on a card whose front face is not a land"),
            ({"name": "Agadeem's Awakening // Agadeem, the Undercrypt"},
             "primary_role: missing on a card whose front face is not a land"),
            ({"name": "Viscera Seer", "primary_role": "utilty"},
             "primary_role: 'utilty' is not a role (docs/role-taxonomy.md)"),
            ({"name": "Viscera Seer", "primary_role": "removal"},
             "primary_role: 'removal' is not a role (docs/role-taxonomy.md)"),
            ({"name": "Viscera Seer", "primary_role": "board-wipe"},
             "primary_role: 'board-wipe' is not a role (docs/role-taxonomy.md)"),
            ({"name": "Viscera Seer", "primary_role": "utility", "secondary_role": "sac-outlet"},
             "secondary_role: 'sac-outlet' is not a role (docs/role-taxonomy.md)"),
        ]
        for entry, message in cases:
            for win_conditions in ([], [self.LINE]):
                with self.subTest(message, card=entry["name"], combo=bool(win_conditions)):
                    self.assertEqual(self.outcome(entry, win_conditions, details=True),
                                     ([f"Deck test-deck: {message}"], f"test-deck: {entry['name']}: {message}"))
        # A land needs no role (every entry of the fleet's decks carries a role).
        for win_conditions in ([], [self.LINE]):
            with self.subTest("a land without a role", combo=bool(win_conditions)):
                self.assertEqual(self.outcome({"name": "Academy Ruins"}, win_conditions), ([], None))
        # A card whose front face is not known (front None: the card is in
        # neither the mirror nor the card data) needs one too.
        self.assertEqual(exporter.gate_tags_lib.entry_errors({"name": "Probe Unknown"}, False, None),
                         ["primary_role: missing on a card whose front face is not known"])


class SubstituteFleetTests(unittest.TestCase):
    """The fleet's deck files after the step-1 tags (owner-accepted 2026-11-24;
    21 decks then, 16 since five were removed on 2026-11-27, 17 with
    perpetual-bloom, added the same day, 18 since chain-ignition was added on
    2026-11-30):
    every one loads through the tag vocabulary, and what the combo checks let
    each tutor and recursion entry supply is what the accepted checklist says
    (tests/fixtures/gate_substitutes.json, written by hand from its "Step 1"
    column; for the lines the combo-line corrections changed, owner decision
    27, 2026-11-25, by hand from each entry's tags and the approved line
    blocks)."""

    ROOT = Path(__file__).resolve().parent.parent
    FIXTURE = json.loads((Path(__file__).resolve().parent / "fixtures" / "gate_substitutes.json").read_text())

    def deck_context(self, deck_id: str) -> tuple[dict, dict]:
        deck = json.loads((self.ROOT / "data" / "commanders" / deck_id / "deck.json").read_text())
        index = {e["id"]: e for e in json.loads((self.ROOT / "data" / "index.json").read_text())["commanders"]}
        decklist = [e["name"] for e in deck["decklist"] for _ in range(e.get("quantity", 1))]
        context = exporter.build_goldfish_context(decklist, deck, FLEET_METADATA, deck["commander"],
                                                  list(index[deck_id]["colors"]) or ["C"], deck_id)
        return deck, context

    def test_every_deck_file_loads_through_the_vocabulary(self):
        gate_tags_lib = importlib.import_module("scripts.gate_tags_lib")
        deck_ids = sorted(path.name for path in (self.ROOT / "data" / "commanders").iterdir() if path.is_dir())
        self.assertEqual(len(deck_ids), 18)
        for deck_id in deck_ids:
            with self.subTest(deck=deck_id):
                # Building the context raises on a vocabulary error or a
                # missing recursion_mode; the validator's check is the same.
                deck, _ = self.deck_context(deck_id)
                self.assertEqual([error for entry in deck["decklist"] for error in gate_tags_lib.tag_errors(entry)], [])

    def test_the_assembly_methodology_names_an_x_member_only_where_a_put_tutor_reaches_it(self):
        # perpetual-bloom: Finale of Devastation (creature, mana value up to X,
        # onto the battlefield) could reach Walking Ballista, which each of the
        # deck's three lines naming it prices at X = 2 (minX), so it is refused
        # there. the-white-forge's two lines naming Ballista price it too (2
        # and 1), but it has no tutor that puts Ballista onto the battlefield
        # the turn it is cast: Sun Titan is a recursion card, which fills no
        # slot, and Oswald Fiddlebender's search is tagged tutor_timing
        # "later". Its text is the fleet's, with no clause.
        clause = ("; a piece that every combo line of the deck naming it prices at a minimum X (Walking Ballista) "
                  "is not filled that way: it would enter with X = 0, and a board that keeps it alive at X = 0 "
                  "is not read (a floor)")
        found = {}
        for deck_id in ("perpetual-bloom", "the-white-forge"):
            _, context = self.deck_context(deck_id)
            lines = context["assemblyLines"]
            counts = [{turn: 0 for turn in range(1, exporter.NUM_TURNS + 1)} for _ in lines]
            found[deck_id] = clause in exporter.combo_assembly_from_goldfish(lines, counts)["methodology"]
        self.assertEqual(found, {"perpetual-bloom": True, "the-white-forge": False})

    def test_the_accepted_checklist_agrees_with_the_checks(self):
        lines = 0
        for deck_id, expected in self.FIXTURE.items():
            if deck_id.startswith("_"):
                continue
            with self.subTest(deck=deck_id):
                deck, context = self.deck_context(deck_id)
                profiles = context["profiles"]
                got = defaultdict(lambda: {"combo": defaultdict(set), "assembly": defaultdict(set)})
                for line in context["comboLines"]:
                    for piece, options in line["deliveries"].items():
                        for option in options:
                            got[option["card"]]["combo"][piece].add(option["route"])
                for line in context["assemblyLines"]:
                    for options in line["fetches"]:
                        for option in options:
                            got[option["card"]]["assembly"][line["name"]].add(option["member"])
                as_read = {card: {kind: {key: sorted(value) for key, value in by.items()}
                                  for kind, by in uses.items() if by}
                           for card, uses in got.items()}
                stated = {card: {kind: {key: sorted(value) for key, value in by.items()}
                                 for kind, by in uses.items()}
                          for card, uses in expected.items() if uses}
                self.assertEqual(as_read, stated)
                # The checklist lists every tutor and recursion entry whose
                # front face is not a land, except the recursion entries of a
                # deck with table lines only (assembly reads none).
                listed = {e["name"] for e in deck["decklist"]
                          if not profiles[e["name"]]["libraryLand"]
                          and ("tutor" in (e.get("primary_role"), e.get("secondary_role"))
                               or ("recursion" in (e.get("primary_role"), e.get("secondary_role"))
                                   and context["comboLines"]))}
                self.assertEqual(set(expected), listed)
                lines += len(expected)
        # 113 checklist lines, less the recursion entries of anvil-chorus and
        # armory-protocol, which keep no combo line (W1, W2): 111. Less the
        # blocks of the four removed decks with a combo check (2026-11-27):
        # armory-protocol 5, gandalf-party-guest 7, grave-dividends 29 and
        # shield-doctrine 7, 48 in all: 63. Plus perpetual-bloom's 7 (added
        # 2026-11-27, written by hand from its tags, not an owner checklist): 70.
        # Plus chain-ignition's 9 (2026-11-30): 79. Less its Step Through
        # and Imperial Recruiter, cut in swap round 2 (2026-12-01): 77.
        self.assertEqual(lines, 77)

    def test_a_paid_mulligan_keeps_only_the_substitutes_the_checks_use(self):
        # Decision 6, in the-white-forge (gandalf-party-guest's case until
        # that deck left the fleet): a kept seven of four lands, one line
        # piece (Heliod, Sun-Crowned), Enlightened Tutor (puts the card on top
        # of the library: no credit; it supplies nothing in the accepted
        # checklist) and Hangarback Walker (no line piece), one card to
        # bottom. Neither Tutor nor Walker is kept; the dearer goes:
        # Enlightened Tutor ({W}) before Hangarback Walker ({X}{X}, mana
        # value 0).
        _, context = self.deck_context("the-white-forge")
        hand = ["Plains", "Ancient Den", "Minas Tirith", "War Room", "Heliod, Sun-Crowned",
                "Enlightened Tutor", "Hangarback Walker"]
        self.assertEqual(exporter.goldfish_bottom_cards(hand, 1, context["profiles"], ["W"], [],
                                                        context["mulliganKeep"], context["handOnlyPieces"]),
                         ["Enlightened Tutor"])


class ControlDeckGoldfishEqualityTests(unittest.TestCase):
    """DEC-944 — a deck with no combo and no engine config is untouched.

    ``gathering-shadow`` has no ``winConditions[] kind:'combo'`` entry, no
    KEY_COMBOS line and no hatch/combat-modifier config, so it has no gates to
    protect and no activations to hold: every DEC-944 branch is inert and the
    whole goldfish section must still reproduce the checked-in numbers. The
    goldfish run is seeded per chunk, so this is an exact comparison; the pool
    is mapped serially here to keep the test single-process.
    """

    DECK_ID = "gathering-shadow"
    COLORS = ["U", "B", "R"]

    def test_control_deck_goldfish_section_is_unchanged(self):
        root = Path(__file__).resolve().parent.parent
        deck_data = json.loads(
            (root / "data" / "commanders" / self.DECK_ID / "deck.json").read_text())
        decklist = [card["name"]
                    for card in deck_data["decklist"]
                    for _ in range(card.get("quantity", 1))]
        metadata = json.loads(Path(exporter.METADATA_FILE).read_text())
        context = exporter.build_goldfish_context(
            decklist, deck_data, metadata, deck_data["commander"],
            self.COLORS, self.DECK_ID)
        self.assertEqual(context["comboLines"], [])
        self.assertEqual(context["assemblyLines"], [])
        self.assertIsNone(context["hatchEngine"])
        self.assertIsNone(context["combatModifiers"])
        self.assertIsNone(context["tokenMakers"])

        with patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data=deck_data, metadata=metadata,
                commander_name=deck_data["commander"],
                commander_colors=self.COLORS, deck_id=self.DECK_ID)

        checked_in = json.loads(
            (root / "data" / "commanders" / self.DECK_ID
             / "simulation.json").read_text())["goldfish"]
        for key in ("byTurn", "speed", "commanderCurve", "numGames"):
            if key in checked_in:
                with self.subTest(key=key):
                    self.assertEqual(goldfish[key], checked_in[key])


class GoldfishHoldTests(unittest.TestCase):
    """Which cards the goldfish holds back as interaction (owner-approved
    2026-11-23): a card whose primary role in the deck is removal-spot,
    removal-board, counterspell or protection and that is an instant or
    sorcery (no permanent type on its type line) is never cast from the hand
    (goldfish_holds_back); its secondary role, categories and text are not
    read. Each case is one pinned game (ComboCheckSubstituteTests.pinned_deal:
    only random.shuffle is patched), read through the cards the cast loop
    resolves. The kept seven is three basic lands of the probe's colour, the
    probe and three Probe Nines ({9} creatures, never castable here); every
    draw is a Probe Nine, so three lands are all the mana there is and
    nothing but the probe is ever cast. Made up: Probe Hold Commander ({9}),
    Probe Instant and Probe Sorcery ({G}, no text), Probe Creature ({G}
    creature), Probe Aura ({1}{G} "Enchant creature"), Probe Piece A and B
    ({5} artifacts); every other card as data/card-metadata.json holds it."""

    COMMANDER = "Probe Hold Commander"
    PROBES = {
        COMMANDER: {"type_line": "Legendary Creature — Human", "mana_cost": "{9}", "cmc": 9.0,
                    "oracle_text": "", "colors": []},
        "Probe Instant": {"type_line": "Instant", "mana_cost": "{G}", "cmc": 1.0, "oracle_text": "",
                          "colors": ["G"]},
        "Probe Sorcery": {"type_line": "Sorcery", "mana_cost": "{G}", "cmc": 1.0, "oracle_text": "",
                          "colors": ["G"]},
        "Probe Creature": {"type_line": "Creature — Elf", "mana_cost": "{G}", "cmc": 1.0, "oracle_text": "",
                           "colors": ["G"]},
        "Probe Aura": {"type_line": "Enchantment — Aura", "mana_cost": "{1}{G}", "cmc": 2.0,
                       "oracle_text": "Enchant creature", "colors": ["G"]},
        "Probe Piece A": {"type_line": "Artifact", "mana_cost": "{5}", "cmc": 5.0, "oracle_text": "",
                          "colors": []},
        "Probe Piece B": {"type_line": "Artifact", "mana_cost": "{5}", "cmc": 5.0, "oracle_text": "",
                          "colors": []},
    }
    REACTIVE = ("removal-spot", "removal-board", "counterspell", "protection")
    LINE = {"title": "Probe line", "kind": "combo", "description": "", "pieces": ["Probe Piece A", "Probe Piece B"],
            "cards": ["Probe Piece A", "Probe Piece B"]}

    def game(self, probe, land, entry=None, deck_extra=None, companion=None):
        """(the turns the probe is cast on, by_turn, the deck's goldfish
        context, its deck data, its decklist). ``entry``: the probe's
        decklist fields besides its name; ``companion``: a card kept in place
        of one Probe Nine."""
        opening = [land] * 3 + [probe] + ([companion] if companion else []) + ["Probe Nine"] * (
            2 if companion else 3)
        library = ["Probe Piece A", "Probe Piece B"] + ["Probe Nine"] * 12
        names = list(dict.fromkeys(opening + library))
        metadata = {name: self.PROBES.get(name) or CARDS.get(name) or FLEET_METADATA[name]
                    for name in names + [self.COMMANDER]}
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **(entry or {} if name == probe else {}))
                                  for name in names]}
        deck_data.update(deck_extra or {})
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER,
                                                  ["W", "U", "B", "R", "G"], "synthetic-hold")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts = []
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts.append((turn, name))
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return [turn for turn, name in casts if name == probe], by_turn, context, deck_data, decklist

    def test_each_reactive_role_holds_an_instant_and_a_sorcery(self):
        # Held: never cast. The same probe with a role that is not reactive is
        # cast on turn 1, out of the first Forest. (A missing role is refused:
        # SubstituteTagVocabularyTests.)
        for probe in ("Probe Instant", "Probe Sorcery"):
            for role in self.REACTIVE:
                with self.subTest(probe=probe, role=role):
                    self.assertEqual(self.game(probe, "Forest", {"primary_role": role})[0], [])
            for entry in ({"primary_role": "card-draw"}, {"primary_role": "utility"}):
                with self.subTest(probe=probe, entry=entry):
                    self.assertEqual(self.game(probe, "Forest", entry)[0], [1])

    def test_the_held_roles_are_roles_of_the_one_role_set(self):
        # gate_tags_lib.ROLES is the one role set: the metrics read it, and
        # every held role is one of them.
        metrics = importlib.import_module("scripts.compute_deck_metrics")
        self.assertEqual((exporter.GOLDFISH_HELD_ROLES <= exporter.gate_tags_lib.ROLES,
                          metrics.VALID_ROLES is exporter.gate_tags_lib.ROLES),
                         (True, True))

    def test_a_reactive_secondary_role_is_not_read(self):
        entry = {"primary_role": "card-draw", "secondary_role": "removal-spot"}
        self.assertEqual(self.game("Probe Instant", "Forest", entry)[0], [1])

    def test_a_creature_and_an_aura_with_a_reactive_role_are_cast(self):
        # The creature on turn 1; the Aura ({1}{G}) on turn 2, onto Probe
        # Creature (kept beside it, utility, cast on turn 1). The goldfish does
        # not check that an Aura has something to enchant (a known limit).
        for role in self.REACTIVE:
            with self.subTest(probe="Probe Creature", role=role):
                self.assertEqual(self.game("Probe Creature", "Forest", {"primary_role": role})[0], [1])
            with self.subTest(probe="Probe Aura", role=role):
                self.assertEqual(self.game("Probe Aura", "Forest", {"primary_role": role},
                                           companion="Probe Creature")[0], [2])

    def test_a_card_in_a_counter_named_category_is_cast_and_still_counts_for_health(self):
        # The category name holds "counter" (exponential-growth's "Counter
        # Doublers & Multipliers"): the goldfish no longer reads it, so the
        # payoff instant is cast on turn 1; the health score's interaction
        # count (classify_functional_cards) still counts it.
        categories = {"guideContent": {"deckCategories": [
            {"name": "Counter Doublers & Multipliers", "cards": ["Probe Instant"]}]}}
        turns, _, _, deck_data, decklist = self.game("Probe Instant", "Forest", {"primary_role": "payoff"},
                                                     categories)
        metadata = dict(CARDS, **self.PROBES)
        self.assertEqual((turns, exporter.classify_functional_cards(decklist, deck_data, metadata)["interaction"]),
                         ([1], ["Probe Instant"]))

    def test_a_removal_instant_is_held_in_a_deck_with_no_categories(self):
        # Swords to Plowshares ({W}, "Exile target creature."), in a deck with
        # no guideContent: held by its role; tagged utility it is cast on
        # turn 1, as its text is not read.
        self.assertEqual(
            (self.game("Swords to Plowshares", "Plains", {"primary_role": "removal-spot"})[0],
             self.game("Swords to Plowshares", "Plains", {"primary_role": "utility"})[0]),
            ([], [1]))

    def test_an_adventure_creature_with_a_reactive_role_is_cast(self):
        # Murderous Rider // Swift End ("Creature — Zombie Knight // Instant —
        # Adventure", {1}{B}{B}): a creature card, cast on turn 3 with the
        # third Swamp.
        self.assertEqual(
            self.game("Murderous Rider // Swift End", "Swamp", {"primary_role": "removal-spot"})[0], [3])

    def test_a_land_backed_spell_with_a_reactive_role_is_played_as_its_land(self):
        # Sink into Stupor // Soporific Springs ("Instant // Land", a modal
        # DFC whose back is a land): played as its land beside the three
        # Islands (four lands from turn 4), never cast, and not flagged. The
        # land drop does not read the flag, so the flag is read on the
        # profile.
        turns, by_turn, context, _, _ = self.game("Sink into Stupor // Soporific Springs", "Island",
                                                  {"primary_role": "removal-spot"})
        self.assertEqual(
            (turns, [by_turn[turn]["lands"] for turn in (3, 4, 5)],
             context["profiles"]["Sink into Stupor // Soporific Springs"]["isInteraction"]),
            ([], [3, 4, 4], False))

    def test_a_tutor_is_still_reserved(self):
        # Demonic Tutor ({1}{B}) in a deck with a combo line (its pieces deep
        # in the library) is never cast; in a deck with no line nothing
        # reserves it and it is cast on turn 2.
        tutor = {"primary_role": "tutor"}
        self.assertEqual(
            (self.game("Demonic Tutor", "Swamp", tutor, {"winConditions": [self.LINE]})[0],
             self.game("Demonic Tutor", "Swamp", tutor)[0]),
            ([], [2]))

    def cascade_game(self, revealed: str, bottom: str, roles=None, extra=None, spell_value=3) -> tuple[list, list]:
        """One pinned game with a local cascade config (colourless spells of
        mana value ``spell_value`` or more cast from the hand, one trigger):
        (every (turn, card) the cast loop resolves, every (turn, the library's
        bottom card) after a cascade). Probe Cascade Commander ({1}) is cast
        on turn 1 and the cascade spell, a colourless artifact costing
        ``spell_value``, on that turn with that many Wastes (five at most in
        the kept seven, the rest drawn first); then Probe Nines ({9}) are
        drawn, and the cascade reveals ``revealed``; ``bottom`` is the
        library's bottom card. The deck's combo line is Walking Ballista and
        Probe Partner ({1} artifact), both always in the deck. ``roles``:
        decklist fields by name (utility otherwise); ``extra``: more card
        data."""
        commander = "Probe Cascade Commander"
        spell = f"Probe Spell {spell_value}"
        metadata = {
            commander: {"type_line": "Legendary Creature — Human", "mana_cost": "{1}", "cmc": 1.0,
                        "oracle_text": "", "colors": []},
            spell: {"type_line": "Artifact", "mana_cost": f"{{{spell_value}}}", "cmc": float(spell_value),
                    "oracle_text": "", "colors": []},
            "Probe Partner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "",
                              "colors": []},
            "Walking Ballista": FLEET_METADATA["Walking Ballista"],
            "Wastes": CARDS["Wastes"], "Probe Nine": CARDS["Probe Nine"],
        }
        metadata.update(extra or {})
        line = {"title": "Probe X line", "kind": "combo", "description": "",
                "pieces": ["Walking Ballista", "Probe Partner"], "cards": ["Walking Ballista", "Probe Partner"]}
        cascade = {"minValue": spell_value, "triggers": 1, "colorlessOnly": True, "fromHandOnly": True}
        kept_lands = min(spell_value, 5)
        opening = ["Wastes"] * kept_lands + [spell] + ["Probe Nine"] * (6 - kept_lands)
        # The line's pieces are both in the deck: one not revealed or at the
        # bottom sits just above the bottom card.
        others = [piece for piece in line["pieces"] if piece not in (bottom, revealed)]
        library = ([bottom] + others + ["Probe Nine"] * 6 + [revealed] + ["Probe Nine"] * kept_lands
                   + ["Wastes"] * (spell_value - kept_lands))
        names = list(dict.fromkeys(opening + library))
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **(roles or {}).get(name, {}))
                                  for name in names], "winConditions": [line]}
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        with patch.dict(exporter.COMMANDER_CASCADE, {"synthetic-hold-cascade": cascade}):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["G"],
                                                      "synthetic-hold-cascade")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts, bottoms = [], []
        original_resolve = exporter.resolve_cast_effects
        original_cascade = exporter.resolve_cascade_triggers

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts.append((turn, name))
            return original_resolve(name, profile, turn, *args, **kwargs)

        def recording_cascade(spell_profile, cascade_config, turn, pool, cascade_library, *args, **kwargs):
            original_cascade(spell_profile, cascade_config, turn, pool, cascade_library, *args, **kwargs)
            bottoms.append((turn, cascade_library[0]))

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve), \
                patch.object(exporter, "resolve_cascade_triggers", recording_cascade):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return casts, bottoms

    def test_an_x_line_piece_revealed_by_a_cascade_is_declined_and_bottomed(self):
        # Walking Ballista ({X}{X}, mana value 0), a piece of the deck's combo
        # line, is kept for the hand (decision C): the cascade declines it and
        # puts it on the bottom of the library; nothing else is cast on turn
        # 3, and Ballista is never cast. In its place Probe Partner (the line's
        # other piece, no {X}) is cast free, Ballista still on the bottom.
        casts, bottoms = self.cascade_game("Walking Ballista", "Probe Partner")
        self.assertEqual(([name for turn, name in casts if turn == 3], bottoms,
                          "Walking Ballista" in [name for _, name in casts]),
                         (["Probe Spell 3"], [(3, "Walking Ballista")], False))
        casts, bottoms = self.cascade_game("Probe Partner", "Walking Ballista")
        self.assertEqual(([name for turn, name in casts if turn == 3], bottoms),
                         (["Probe Spell 3", "Probe Partner"], [(3, "Walking Ballista")]))

    def test_a_cascade_declines_a_held_card_and_casts_it_under_a_proactive_role(self):
        # All Is Dust ("Kindred Sorcery — Eldrazi", {7}: "Each player
        # sacrifices all permanents they control that are one or more colors."),
        # titan-convergence's held removal-board card, revealed by a cascade
        # off an {8} spell on turn 8: declined and put on the bottom. Tagged
        # engine instead, it is cast free, and the bottom card stays.
        roles = {"All Is Dust": {"primary_role": "removal-board"}}
        extra = {"All Is Dust": FLEET_METADATA["All Is Dust"]}
        casts, bottoms = self.cascade_game("All Is Dust", "Probe Partner", roles, extra, spell_value=8)
        self.assertEqual(([name for turn, name in casts if turn == 8], bottoms),
                         (["Probe Spell 8"], [(8, "All Is Dust")]))
        roles = {"All Is Dust": {"primary_role": "engine"}}
        casts, bottoms = self.cascade_game("All Is Dust", "Probe Partner", roles, extra, spell_value=8)
        self.assertEqual(([name for turn, name in casts if turn == 8], bottoms),
                         (["Probe Spell 8", "All Is Dust"], [(8, "Probe Partner")]))

    def test_a_cascade_casts_a_tutor_permanent_with_x_that_is_no_line_piece(self):
        # Probe X Seeker ({X}{1} artifact creature, mana value 1), a tutor in
        # a deck with a combo line, is reserved from the hand like every tutor
        # but is no line piece: a cascade casts it free.
        roles = {"Probe X Seeker": {"primary_role": "tutor"}}
        extra = {"Probe X Seeker": {"type_line": "Artifact Creature — Construct", "mana_cost": "{X}{1}",
                                    "cmc": 1.0, "oracle_text": "", "colors": []}}
        casts, bottoms = self.cascade_game("Probe X Seeker", "Walking Ballista", roles, extra)
        self.assertEqual(([name for turn, name in casts if turn == 3], bottoms),
                         (["Probe Spell 3", "Probe X Seeker"], [(3, "Walking Ballista")]))

    def test_a_cascade_declines_a_reserved_recursion_sorcery(self):
        # Reanimate ({B} sorcery: "Put target creature card from a graveyard
        # onto the battlefield under your control. ..."), a recursion card in
        # a deck with a combo line, is reserved and its front face is not a
        # permanent: the cascade declines it and puts it on the bottom.
        roles = {"Reanimate": {"primary_role": "recursion", "recursion_mode": "to_battlefield"}}
        casts, bottoms = self.cascade_game("Reanimate", "Walking Ballista", roles,
                                           {"Reanimate": FLEET_METADATA["Reanimate"]})
        self.assertEqual(([name for turn, name in casts if turn == 3], bottoms),
                         (["Probe Spell 3"], [(3, "Reanimate")]))

    def test_a_cascade_reads_a_land_backed_card_as_the_spell_it_is_in_the_library(self):
        # Agadeem's Awakening // Agadeem, the Undercrypt (mana value 3) is a
        # nonland card in the library (its front is a sorcery): a cascade off
        # a {4} spell stops on it, and as the goldfish plays it as its land
        # and casts no spell face, declines it and puts it on the bottom. The
        # dig does not go on to Probe Partner, the bottom card.
        agadeem = "Agadeem's Awakening // Agadeem, the Undercrypt"
        casts, bottoms = self.cascade_game(agadeem, "Probe Partner", extra={agadeem: FLEET_METADATA[agadeem]},
                                           spell_value=4)
        self.assertEqual(([name for turn, name in casts if turn == 4], bottoms),
                         (["Probe Spell 4"], [(4, agadeem)]))

    def test_a_land_backed_line_piece_is_not_played_as_a_land(self):
        # A modal DFC whose front is a spell and whose back is a land, a piece
        # of the deck's combo line beside Probe Partner, is kept in the hand
        # for the combo check, so it is never played as the turn's land:
        # Agadeem's Awakening // Agadeem, the Undercrypt ({X}{B}{B}{B} sorcery
        # front, kept for its {X} and its front alike) and Sink into Stupor //
        # Soporific Springs ({1}{U}{U} instant front, no {X}: kept because its
        # front face is not a permanent). Kept seven: three basic lands, the
        # card and three Probe Nines; every draw is a Probe Nine: three lands
        # from turn 3 on, never four. In a deck with no line, it is played as
        # the fourth land on turn 4.
        agadeem = "Agadeem's Awakening // Agadeem, the Undercrypt"
        sink = "Sink into Stupor // Soporific Springs"
        lands = {}
        for card, basic in ((agadeem, "Swamp"), (sink, "Island")):
            line = {"title": "Probe land-backed line", "kind": "combo", "description": "",
                    "pieces": [card, "Probe Partner"], "cards": [card, "Probe Partner"]}
            for label, win_conditions in (("line piece", [line]), ("no line", [])):
                opening = [basic] * 3 + [card] + ["Probe Nine"] * 3
                library = ["Probe Partner"] + ["Probe Nine"] * 12
                names = list(dict.fromkeys(opening + library))
                synthetic = {self.COMMANDER: self.PROBES[self.COMMANDER],
                             "Probe Partner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0,
                                               "oracle_text": "", "colors": []}}
                metadata = {name: synthetic.get(name) or CARDS.get(name) or FLEET_METADATA[name]
                            for name in names + [self.COMMANDER]}
                deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in names],
                             "winConditions": win_conditions}
                decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
                context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER,
                                                          ["B", "U"], "synthetic-hold")
                with patch.object(exporter.random, "shuffle", shuffle):
                    by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
                lands[card, label] = [by_turn[turn]["lands"] for turn in (3, 4, 5)]
        self.assertEqual(lands, {(agadeem, "line piece"): [3, 3, 3], (agadeem, "no line"): [3, 4, 4],
                                 (sink, "line piece"): [3, 3, 3], (sink, "no line"): [3, 4, 4]})

    def test_the_mulligan_does_not_count_a_kept_land_backed_piece_as_a_land(self):
        # Agadeem's Awakening, a piece of the deck's combo line, is kept in
        # the hand, so the mulligan does not count it as a land. (a) Two
        # Swamps, Agadeem and four spells: two lands and no cheap mana source,
        # a free mulligan; the next seven (three Swamps) is kept. (b) Two
        # one-land sevens, then four Swamps, Agadeem and two spells: four
        # lands, so the paid mulligan bottoms a spell, the dearest outside the
        # cards it keeps (Probe Spell D, {5}), not a land; Agadeem is kept.
        agadeem = "Agadeem's Awakening // Agadeem, the Undercrypt"
        spells = {f"Probe Spell {letter}": cost for letter, cost in zip("ABCD", (2, 3, 4, 5))}
        metadata = {name: {"type_line": "Sorcery", "mana_cost": f"{{{cost}}}", "cmc": float(cost),
                           "oracle_text": "", "colors": []} for name, cost in spells.items()}
        metadata.update({agadeem: FLEET_METADATA[agadeem], "Swamp": CARDS["Swamp"], "Probe Nine": CARDS["Probe Nine"],
                         "Probe Partner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0,
                                           "oracle_text": "", "colors": []},
                         self.COMMANDER: self.PROBES[self.COMMANDER]})
        deck = ["Swamp"] * 12 + [agadeem, "Probe Partner"] + list(spells) + ["Probe Nine"] * 12
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(deck)],
                     "winConditions": [{"title": "Probe line", "kind": "combo", "description": "",
                                        "pieces": [agadeem, "Probe Partner"], "cards": [agadeem, "Probe Partner"]}]}
        context = exporter.build_goldfish_context(deck, deck_data, metadata, self.COMMANDER, ["B"], "synthetic-hold")

        def mulligan(sevens):
            received = []

            def deal(seven):
                rest = list(deck)
                for card in seven:
                    rest.remove(card)
                return rest + list(reversed(seven))

            orders = iter(deal(seven) for seven in sevens)

            def shuffle(library):
                received.append(len(library))
                library[:] = next(orders)

            with patch.object(exporter.random, "shuffle", shuffle):
                library, hand = exporter.commander_mulligan_goldfish(
                    list(deck), context["profiles"], ["B"], context["mulliganKeep"], context["handOnlyPieces"])
            return hand, library[0], len(received)

        two_lands = ["Swamp", "Swamp", agadeem] + list(spells)
        three_lands = ["Swamp"] * 3 + ["Probe Spell A", "Probe Spell B", "Probe Spell C", "Probe Spell D"]
        one_land = ["Swamp"] + ["Probe Nine"] * 6
        four_lands = ["Swamp"] * 4 + [agadeem, "Probe Spell C", "Probe Spell D"]
        hand, _, shuffles = mulligan([two_lands, three_lands])
        self.assertEqual((hand, shuffles), (three_lands, 2))
        hand, bottomed, shuffles = mulligan([one_land, one_land, four_lands])
        self.assertEqual((hand, bottomed, shuffles),
                         (["Swamp"] * 4 + [agadeem, "Probe Spell C"], "Probe Spell D", 3))

    def test_the_games_mulligan_does_not_count_a_kept_land_backed_piece_as_a_land(self):
        """The same, through simulate_goldfish_game. random.shuffle is
        patched to deal the given sevens in turn (each order as
        ComboCheckSubstituteTests.pinned_deal makes it), counting its calls,
        and resolve_cast_effects is wrapped to record each resolution (it
        calls the original). (a) Agadeem's Awakening ({X}{B}{B}{B}, mana value
        3), a piece of the deck's combo line beside Probe Partner, with two
        Swamps and four {2}-{5} spells, three times: two lands and no cheap
        mana source, so both mulligans are taken (three shuffles). (b) Two
        one-land sevens, then four Swamps, Agadeem, Mind Stone and Sol Ring:
        four lands, so the paid mulligan bottoms a spell outside the kept
        cards, the dearer, Mind Stone ({2}), which is never drawn again; Sol
        Ring is cast on turn 1. Counting Agadeem as a land (five lands) would
        bottom a land and keep Mind Stone; losing its keep priority instead
        would bottom Agadeem (mana value 3). (c) In a deck whose combo line is
        Dark Depths and Thespian's Stage (both lands), two Swamps, Dark Depths
        and the four spells: a line piece that is a playable land counts as
        one, three lands, and the first seven is kept (one shuffle)."""
        agadeem = "Agadeem's Awakening // Agadeem, the Undercrypt"
        spells = {f"Probe Spell {letter}": cost for letter, cost in zip("ABCD", (2, 3, 4, 5))}
        metadata = {name: {"type_line": "Sorcery", "mana_cost": f"{{{cost}}}", "cmc": float(cost),
                           "oracle_text": "", "colors": []} for name, cost in spells.items()}
        metadata.update({name: CARDS[name] for name in ("Swamp", "Probe Nine", "Mind Stone", "Sol Ring")})
        metadata.update({
            agadeem: FLEET_METADATA[agadeem], "Thespian's Stage": FLEET_METADATA["Thespian's Stage"],
            self.COMMANDER: self.PROBES[self.COMMANDER],
            "Probe Partner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "",
                              "colors": []},
            # The local Scryfall mirror (scripts/card_lookup.py), 2026-11-23.
            "Dark Depths": {"type_line": "Legendary Snow Land", "mana_cost": "", "cmc": 0.0, "colors": [],
                            "oracle_text": ("Dark Depths enters with ten ice counters on it.\n{3}: Remove an ice "
                                            "counter from Dark Depths.\nWhen Dark Depths has no ice counters on "
                                            "it, sacrifice it. If you do, create Marit Lage, a legendary 20/20 "
                                            "black Avatar creature token with flying and indestructible.")}})

        def game(pieces, sevens):
            deck = (["Swamp"] * 12 + pieces + ["Mind Stone", "Sol Ring"] + list(spells) + ["Probe Nine"] * 12)
            deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(deck)],
                         "winConditions": [{"title": "Probe line", "kind": "combo", "description": "",
                                            "pieces": pieces, "cards": pieces}]}
            context = exporter.build_goldfish_context(deck, deck_data, metadata, self.COMMANDER, ["B"],
                                                      "synthetic-hold")
            orders = []
            for seven in sevens:
                rest = list(deck)
                for card in seven:
                    rest.remove(card)
                order, _ = ComboCheckSubstituteTests.pinned_deal(seven, rest)
                orders.append(order)
            calls = []

            def shuffle(cards):
                calls.append(len(cards))
                cards[:] = orders[len(calls) - 1]

            casts = []
            original_resolve = exporter.resolve_cast_effects

            def recording_resolve(name, profile, turn, *args, **kwargs):
                casts.append((turn, name))
                return original_resolve(name, profile, turn, *args, **kwargs)

            with patch.object(exporter.random, "shuffle", shuffle), \
                    patch.object(exporter, "resolve_cast_effects", recording_resolve):
                exporter.simulate_goldfish_game(list(deck), context, 6)
            return len(calls), casts

        agadeem_line = [agadeem, "Probe Partner"]
        shuffles, _ = game(agadeem_line, [["Swamp", "Swamp", agadeem] + list(spells)] * 3)
        self.assertEqual(shuffles, 3)
        one_land = ["Swamp"] + ["Probe Nine"] * 6
        shuffles, casts = game(agadeem_line, [one_land, one_land, ["Swamp"] * 4 + [agadeem, "Mind Stone", "Sol Ring"]])
        self.assertEqual((shuffles, [(turn, name) for turn, name in casts if name in ("Mind Stone", "Sol Ring")]),
                         (3, [(1, "Sol Ring")]))
        shuffles, _ = game(["Dark Depths", "Thespian's Stage"], [["Swamp", "Swamp", "Dark Depths"] + list(spells)] * 3)
        self.assertEqual(shuffles, 1)

    def test_a_deploy_engine_never_puts_out_an_x_line_piece(self):
        # A local deploy engine (transform for {4}, then one artifact from
        # the hand put onto the battlefield free each combat). Probe Deploy
        # Commander ({1}) is cast on turn 1 and transforms on turn 4 (four
        # Wastes). Walking Ballista, a piece of the deck's combo line, stays
        # in the hand for the combo check: never cast, never deployed. As no
        # line piece it is cast from the hand under the X rule on turn 2
        # (two Wastes, X = 1).
        commander = "Probe Deploy Commander"
        engine = {"transformCost": {"generic": 4}, "reducedTransformCost": {"generic": 2}, "reducerName": "",
                  "transformedPower": 5, "equipmentPower": {}, "doubleStrikeNames": set()}
        line = {"title": "Probe X line", "kind": "combo", "description": "",
                "pieces": ["Walking Ballista", "Probe Partner"], "cards": ["Walking Ballista", "Probe Partner"]}
        resolved = {}
        for label, win_conditions in (("line piece", [line]), ("no line", [])):
            opening = ["Wastes"] * 5 + ["Walking Ballista", "Probe Nine"]
            library = ["Probe Partner"] + ["Probe Nine"] * 12
            names = list(dict.fromkeys(opening + library))
            synthetic = {commander: {"type_line": "Legendary Creature — Human", "mana_cost": "{1}", "cmc": 1.0,
                                     "oracle_text": "", "colors": []},
                         "Probe Partner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0,
                                           "oracle_text": "", "colors": []}}
            metadata = {name: synthetic.get(name) or CARDS.get(name) or FLEET_METADATA[name]
                        for name in names + [commander]}
            deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in names],
                         "winConditions": win_conditions}
            decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
            with patch.dict(exporter.COMMANDER_DEPLOY_ENGINE, {"synthetic-deploy": engine}):
                context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["G"],
                                                          "synthetic-deploy")
            casts = []
            original_resolve = exporter.resolve_cast_effects

            def recording_resolve(name, profile, turn, *args, casts=casts, original=original_resolve, **kwargs):
                casts.append((turn, name))
                return original(name, profile, turn, *args, **kwargs)

            with patch.object(exporter.random, "shuffle", shuffle), \
                    patch.object(exporter, "resolve_cast_effects", recording_resolve):
                exporter.simulate_goldfish_game(decklist, context, 6)
            resolved[label] = casts
        self.assertEqual({label: [turn for turn, name in casts if name == "Walking Ballista"]
                          for label, casts in resolved.items()},
                         {"line piece": [], "no line": [2]})

    def test_a_deploy_engine_leaves_a_reserved_tutor_in_the_hand(self):
        # armory-protocol's deploy engine (DEPLOY_ENGINE: transform for
        # {4}{U}{R}, then one artifact from the hand put onto the battlefield
        # free at each combat) in a deck with a combo line, Probe Piece A + Probe Piece B
        # ({1} enchantments). Wishclaw Talisman (Artifact, {1}{B}: "{1}, {T},
        # Remove a wish counter from this artifact: Search your library for a
        # card, put it into your hand", tagged as ComboCheckSubstituteTests
        # tags it) is a tutor the combo check reads from the hand, so it is
        # reserved. Pinned game: kept seven two Islands, two Mountains, Probe
        # Piece A and two Probe Huges ({20} sorceries); a Swamp, an Island
        # and a Mountain are drawn on turns 1 to 3, then Probe Nines ({9}
        # creatures), Wishclaw Talisman on turn 7; Probe Piece B is at the
        # bottom of the library. Probe Deploy Commander ({1}) and Probe Piece
        # A are cast on turns 1 and 2; the commander transforms on turn 6
        # with six lands. On turn 7 Wishclaw Talisman is the only artifact in
        # the hand, the one the deploy would choose; it stays in the hand,
        # and seven lands pay the line through it: {1}{B} + {1} + Probe Piece
        # B's {1}.
        commander, wishclaw = "Probe Deploy Commander", "Wishclaw Talisman"
        opening = ["Island", "Island", "Mountain", "Mountain", "Probe Piece A", "Probe Huge A", "Probe Huge B"]
        library = (["Probe Piece B"] + ["Probe Nine"] * 3 + [wishclaw] + ["Probe Nine"] * 3
                   + ["Mountain", "Island", "Swamp"])
        names = list(dict.fromkeys(opening + library))
        synthetic = {commander: {"type_line": "Legendary Creature — Human", "mana_cost": "{1}", "cmc": 1.0,
                                 "oracle_text": "", "colors": []},
                     **{name: {"type_line": "Enchantment", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "",
                               "colors": []} for name in ("Probe Piece A", "Probe Piece B")},
                     **{name: {"type_line": "Sorcery", "mana_cost": "{20}", "cmc": 20.0, "oracle_text": "",
                               "colors": []} for name in ("Probe Huge A", "Probe Huge B")}}
        metadata = {name: synthetic.get(name) or CARDS.get(name) or FLEET_METADATA[name]
                    for name in names + [commander]}
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **ComboCheckSubstituteTests.TAGS.get(name, {}))
                                  for name in names],
                     "winConditions": [{"title": "Probe line", "kind": "combo", "description": "",
                                        "pieces": ["Probe Piece A", "Probe Piece B"],
                                        "cards": ["Probe Piece A", "Probe Piece B"]}]}
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        with patch.dict(exporter.COMMANDER_DEPLOY_ENGINE, {"synthetic-deploy": DEPLOY_ENGINE}):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["U", "B", "R"],
                                                      "synthetic-deploy")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        self.assertEqual(exporter.deploy_engine_choice(context["deployEngine"],
                                                       ["Probe Huge A", "Probe Huge B", wishclaw, "Probe Nine"],
                                                       context["profiles"], set()),
                         wishclaw)
        casts = []
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts.append((turn, name))
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual(([turn for turn, name in casts if name == wishclaw],
                          [by_turn[turn]["comboLethal"] for turn in (6, 7)]),
                         ([], [0, 1]))

    def test_the_methodology_states_the_rule_and_the_cascade_declines(self):
        # titan-convergence's cascade config, a deck of Forests.
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=["Forest"] * 99, deck_data={"decklist": []}, metadata=CARDS,
                commander_name="The Ur-Dragon", commander_colors=["G", "U"], deck_id="titan-convergence")
        methodology = goldfish["methodology"]
        self.assertEqual(
            (methodology.count(
                "Held back as interaction (owner-approved 2026-11-23): a card whose primary role in this deck "
                "is removal-spot, removal-board, counterspell or protection and that is an instant or sorcery "
                "(no permanent type on its type line) is never cast from the hand"),
             methodology.count(
                 "(a card held back as interaction, a combo-line or assembly piece whose front face is not a "
                 "permanent or that has {X} in its cost, a reserved tutor or recursion card that is not a "
                 "permanent, and a card the goldfish plays as its land face are declined and bottomed)")),
            (1, 1))

    def test_the_methodology_names_a_deploy_engine_only_in_a_deck_that_has_one(self):
        # A deck of Forests with armory-protocol's deploy engine (DEPLOY_ENGINE)
        # under a synthetic id; the same deck without it; and the same deck
        # without it while another deck id has the engine. The deploy wording
        # (the engine's note, its Equipment in the mulligan, imprint and
        # reserved-card sentences, "deployed free", the attachment) is in the
        # first only.
        def methodology(engines: dict) -> str:
            with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool), \
                    patch.dict(exporter.COMMANDER_DEPLOY_ENGINE, engines):
                goldfish, _ = exporter.compute_goldfish_section(
                    decklist=["Forest"] * 99, deck_data={"decklist": []}, metadata=CARDS,
                    commander_name="The Ur-Dragon", commander_colors=["G"], deck_id="synthetic-deploy")
            return goldfish["methodology"]

        phrases = ("Commander transform/free-deploy engine modeled (DEC-405)",
                   "the combo checks' cards and a deploy engine's configured Equipment",
                   "the other reserved combo pieces, deploy-engine Equipment, a land",
                   "neither cast from the hand nor deployed free",
                   "from the hand, and a deploy engine's configured Equipment.",
                   "by the mulligan, deployed free or cast from a cascade",
                   "the commander's free deploy attaches the Equipment it puts out")
        with_engine = methodology({"synthetic-deploy": DEPLOY_ENGINE})
        without = methodology({})
        elsewhere = methodology({"other-deck": DEPLOY_ENGINE})
        self.assertEqual(([phrase in with_engine for phrase in phrases], re.findall(r"\bdeploy\w*", without),
                          re.findall(r"\bdeploy\w*", elsewhere)),
                         ([True] * len(phrases), [], []))

    def test_an_imprint_exiles_a_held_card_before_a_castable_one(self):
        """The one path that consumes a held card while step 1 reads the
        hand: an imprint exiles a card held back as interaction first. Pinned
        game: kept seven Chrome Mox, two Swamps, Probe Kill ({1}{B} removal
        instant, held by its role), Probe Big Black ({4}{B} sorcery, no
        role: the castable card last in the cast order) and two Probe Nines;
        a Swamp is drawn each turn. Turn 1: the Mox exiles Probe Kill and
        makes {B}. Turn 4: four Swamps and the Mox cast Probe Big Black.
        Probe Kill is never cast. The same with the two cards in the other
        order in the hand."""
        metadata = {name: CARDS[name] for name in ("Chrome Mox", "Swamp", "Probe Kill", "Probe Nine")}
        metadata.update({self.COMMANDER: self.PROBES[self.COMMANDER],
                         "Probe Big Black": {"type_line": "Sorcery", "mana_cost": "{4}{B}", "cmc": 5.0,
                                             "oracle_text": "", "colors": ["B"]}})
        deck_data = {"decklist": [{"name": "Probe Kill", "primary_role": "removal-spot"},
                                  {"name": "Probe Big Black", **FIXTURE_ROLE}]}
        for pair in (["Probe Kill", "Probe Big Black"], ["Probe Big Black", "Probe Kill"]):
            with self.subTest(hand_order=pair):
                opening = ["Chrome Mox", "Swamp", "Swamp"] + pair + ["Probe Nine", "Probe Nine"]
                decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, ["Swamp"] * 12)
                context = exporter.build_goldfish_context(decklist, deck_data, metadata, self.COMMANDER, ["B"],
                                                          "synthetic-hold")
                casts = []
                original_resolve = exporter.resolve_cast_effects

                def recording_resolve(name, profile, turn, *args, casts=casts, original=original_resolve,
                                      **kwargs):
                    casts.append((turn, name))
                    return original(name, profile, turn, *args, **kwargs)

                with patch.object(exporter.random, "shuffle", shuffle), \
                        patch.object(exporter, "resolve_cast_effects", recording_resolve):
                    exporter.simulate_goldfish_game(decklist, context, 6)
                self.assertEqual([(turn, name) for turn, name in casts
                                  if name in ("Chrome Mox", "Probe Kill", "Probe Big Black")],
                                 [(1, "Chrome Mox"), (4, "Probe Big Black")])


class EngineTableCastGuardTests(unittest.TestCase):
    """The engine tables against the decks as they stand (live
    data/commanders/{id}/deck.json and data/card-metadata.json, read through
    each deck's goldfish context): every card a table credits only while it
    is on the battlefield (SPELL_COST_REDUCERS' reducers included), and every
    KEY_COMBOS or combo-line member that is a
    permanent with no {X}, neither a tutor nor a recursion card, and not a
    line's castFromHand piece (kept in the hand all game: owner decision 27,
    decision 2), is one the goldfish casts from the hand. A table entry the
    goldfish never casts is credited nowhere. Not read here: lands (played),
    the deploy engine's Equipment (held for its free deploy),
    TOKEN_MAKER_ENGINE (its own guard, TokenMakerTableGuardTests) and
    LIFE_GAIN_ENGINE (its own guard, LifeGainEngineTableGuardTests).

    Expected exception, with its reason: Foray of Orcs in gathering-shadow's
    amassOnResolve is a removal-spot sorcery in that deck, held back as
    interaction, so its amass is never credited (it was not cast before the
    rule either)."""

    ROOT = Path(__file__).resolve().parent.parent
    EXCEPTIONS = {"gathering-shadow": ["Foray of Orcs"]}

    @staticmethod
    def battlefield_names() -> dict[str, set[str]]:
        names: dict[str, set[str]] = defaultdict(set)
        for deck_id, cfg in exporter.COMMANDER_HATCH_ENGINE.items():
            names[deck_id] |= (cfg["instantOutletNames"] | cfg["limitedOutletNames"] | cfg["combatOutletNames"]
                               | cfg["tokenDoublerNames"] | cfg["extraHatchNames"] | set(cfg["entryEggNames"])
                               | cfg["landfallEggNames"] | cfg["combatHatchNames"]
                               | {cfg["sorceryOutletName"], cfg["untapperName"], cfg["untapperRequiresName"],
                                  cfg["untapStepName"], cfg["entryEggDoublerName"],
                                  cfg["legendaryTriggerDoublerName"]})
        for deck_id, cfg in exporter.AMASS_ARMY_ENGINE.items():
            names[deck_id] |= (set(cfg["amassOnResolve"]) | cfg["amassXNames"] | set(cfg["amassPerTurn"])
                               | set(cfg["temptPermanents"])
                               | {cfg["perNoncreatureCastMV"], cfg["batchBonusName"], cfg["batchDamageName"]})
        for deck_id, cfg in exporter.COMMANDER_TOKEN_ENGINE.items():
            names[deck_id] |= cfg["anthemNames"]
        for deck_id, cfg in exporter.COMBAT_MODIFIERS.items():
            names[deck_id] |= (cfg["teamDoublerNames"] | cfg["largestDoublerNames"] | cfg["doubleStrikeGrantNames"]
                               | cfg["extraCombatAttackerNames"] | cfg["exertCombatNames"]
                               | cfg["powerGatedCombatNames"]
                               | {cfg["paidCombatName"], cfg["legendaryTriggerDoublerName"]})
        for deck_id, cfg in exporter.COMMANDER_HASTE_SOURCES.items():
            names[deck_id] |= (cfg["staticNames"] | cfg["entryGatedNames"] | cfg["printedHasteNames"]
                               | {name for pair in cfg["staticPairs"] for name in pair})
        for deck_id, cfg in exporter.PERMANENT_DRAW_ENGINE.items():
            names[deck_id] |= set(cfg)
        for deck_id, cfg in exporter.COMMANDER_PING_ENGINE.items():
            names[deck_id] |= (cfg["copyNames"] | set(cfg["typeDoublers"]) | set(cfg["equipDoublers"])
                               | cfg["instantSorceryDoublers"] | set(cfg["damageFloors"]) | set(cfg["pingers"])
                               | set(cfg["damageAdders"]) | cfg["attachedDrawNames"] | cfg["pairedDrawNames"]
                               | set(cfg["spellDrawers"]) | {cfg["drawPingName"]})
        for deck_id, cfg in exporter.SPELL_COST_REDUCERS.items():
            names[deck_id] |= set(cfg["reducers"])
        return names

    def never_cast(self, only: str | None = None) -> dict[str, list[str]]:
        """Per deck (``only``: that deck alone), the checked cards the
        goldfish never casts."""
        metadata = json.loads(Path(exporter.METADATA_FILE).read_text())
        battlefield = self.battlefield_names()
        found = {}
        for deck_dir in sorted((self.ROOT / "data" / "commanders").iterdir()):
            deck_id = deck_dir.name
            if only is not None and deck_id != only:
                continue
            deck = json.loads((deck_dir / "deck.json").read_text())
            decklist = [card["name"] for card in deck["decklist"] for _ in range(card.get("quantity", 1))]
            context = exporter.build_goldfish_context(decklist, deck, metadata, deck["commander"],
                                                      metadata[deck["commander"]]["colors"] or ["C"], deck_id)
            profiles = context["profiles"]
            substitutes = exporter.role_names(deck, "tutor") | exporter.role_names(deck, "recursion")
            # The cast pieces as the deck file declares them, not as the
            # exporter parsed them.
            cast_pieces = {piece for wincon in deck.get("winConditions") or [] if wincon.get("kind") == "combo"
                           for piece in wincon.get("castFromHand", [])}
            members = {name for name in context["lineMembers"]
                       if name in profiles and profiles[name]["isPermanent"] and not profiles[name]["manaCost"]["X"]
                       and name not in substitutes and name not in cast_pieces}
            checked = (battlefield.get(deck_id, set()) | members) & set(decklist)
            never = sorted(name for name in checked if not profiles[name]["isLand"]
                           and exporter.goldfish_never_casts(name, profiles[name], context))
            if never:
                found[deck_id] = never
        return found

    def test_every_battlefield_credit_and_permanent_line_member_is_cast(self):
        self.assertEqual(self.never_cast(), self.EXCEPTIONS)

    def test_a_credited_reducer_the_goldfish_never_casts_is_reported(self):
        # Mana Drain, a counterspell chain-ignition holds back as interaction,
        # credited as a reducer: credited only on the battlefield, which it
        # never reaches.
        entry = dict(exporter.SPELL_COST_REDUCERS["chain-ignition"],
                     reducers={"Mana Drain": {"amount": 1, "spells": "noncreature"}})
        with patch.dict(exporter.SPELL_COST_REDUCERS, {"chain-ignition": entry}):
            self.assertEqual(self.never_cast("chain-ignition"), {"chain-ignition": ["Mana Drain"]})

    def test_a_deploy_engines_mjolnir_waits_for_the_free_deploy(self):
        # Mjölnir, Hammer of Thor (Legendary Artifact — Equipment, {3}{R};
        # "Double all damage equipped creature would deal."): under
        # armory-protocol's deploy engine (DEPLOY_ENGINE) it is a deploy-engine
        # Equipment (bonus 0), so it is never cast from the hand, where it
        # would never attach. Without the engine the same card in the same
        # deck is cast like any other. The deck: Mjölnir with the role
        # armory-protocol gave it (wincon), Islands and Mountains; made up:
        # Probe Deploy Commander ({1}).
        commander, name = "Probe Deploy Commander", "Mjölnir, Hammer of Thor"
        decklist = [name] + ["Island"] * 20 + ["Mountain"] * 20
        metadata = {"Island": CARDS["Island"], "Mountain": CARDS["Mountain"], name: FLEET_METADATA[name],
                    commander: {"type_line": "Legendary Creature — Human", "mana_cost": "{1}", "cmc": 1.0,
                                "oracle_text": "", "colors": []}}
        deck_data = {"decklist": [{"name": name, "primary_role": "wincon"}]}
        never = {}
        for label, engines in (("deploy engine", {"synthetic-deploy": DEPLOY_ENGINE}), ("no engine", {})):
            with patch.dict(exporter.COMMANDER_DEPLOY_ENGINE, engines):
                context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["U", "R"],
                                                          "synthetic-deploy")
            never[label] = ((context["deployEngine"] or {}).get("equipmentPower", {}).get(name),
                            exporter.goldfish_never_casts(name, context["profiles"][name], context))
        self.assertEqual(never, {"deploy engine": (0, True), "no engine": (None, False)})

    def test_a_deploy_engines_mjolnir_enters_through_the_free_deploy(self):
        # armory-protocol's deploy engine (DEPLOY_ENGINE: transform for
        # {4}{U}{R}, then one artifact from the hand put onto the battlefield
        # free at each combat). Pinned game: kept seven two Islands, two Mountains,
        # Mjölnir and two Probe Huges ({20} sorceries); an Island and a
        # Mountain are drawn on turns 1 and 2, then Probe Nines. Probe Deploy
        # Commander ({1}) is cast on turn 1 and transforms on turn 6 with six
        # lands; Mjölnir ({3}{R}, the only artifact in the hand) is never cast
        # from the hand and enters on turn 6 through the free deploy.
        commander, mjolnir = "Probe Deploy Commander", "Mjölnir, Hammer of Thor"
        opening = ["Island", "Island", "Mountain", "Mountain", mjolnir, "Probe Huge A", "Probe Huge B"]
        library = ["Probe Nine"] * 10 + ["Mountain", "Island"]
        metadata = {name: CARDS[name] for name in ("Island", "Mountain", "Probe Nine")}
        metadata.update({mjolnir: FLEET_METADATA[mjolnir],
                         commander: {"type_line": "Legendary Creature — Human", "mana_cost": "{1}", "cmc": 1.0,
                                     "oracle_text": "", "colors": []},
                         **{name: {"type_line": "Sorcery", "mana_cost": "{20}", "cmc": 20.0, "oracle_text": "",
                                   "colors": []} for name in ("Probe Huge A", "Probe Huge B")}})
        deck_data = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(opening + library)
                                  if name != mjolnir] + [{"name": mjolnir, "primary_role": "wincon"}]}
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        with patch.dict(exporter.COMMANDER_DEPLOY_ENGINE, {"synthetic-deploy": DEPLOY_ENGINE}):
            context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, ["U", "R"],
                                                      "synthetic-deploy")
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        casts = []
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts.append((turn, name))
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter.random, "shuffle", shuffle), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        self.assertEqual([turn for turn, name in casts if name == mjolnir], [6])


class FreedEngineCreditTests(unittest.TestCase):
    """Engine-table credits the goldfish never paid before the interaction
    rule (owner-approved 2026-11-23), because the card was held back by its
    guide category or text, through the goldfish loop with each deck's
    shipped config and the real card's data/card-metadata.json text. Each
    game is pinned (ComboCheckSubstituteTests.pinned_deal: only
    random.shuffle is patched) from a seven the project's mulligan keeps.
    Made up: Probe Huge ({20} sorcery, never cast), Probe Blue Sorcery ({U},
    no text) and Probe Swarm Commander ({1} creature)."""

    PROBES = {
        **{name: {"type_line": "Sorcery", "mana_cost": "{20}", "cmc": 20.0, "oracle_text": "", "colors": []}
           for name in ("Probe Huge", "Probe Huge B")},
        "Probe Blue Sorcery": {"type_line": "Sorcery", "mana_cost": "{U}", "cmc": 1.0, "oracle_text": "",
                               "colors": ["U"]},
        "Probe Swarm Commander": {"type_line": "Legendary Creature — Merfolk", "mana_cost": "{1}", "cmc": 1.0,
                                  "oracle_text": "", "colors": []},
    }

    def damage(self, opening, library, commander, colors, deck_id, roles=None):
        """Cumulative damage on turns 1-10 of one pinned game."""
        names = list(dict.fromkeys(opening + library))
        metadata = {name: self.PROBES.get(name) or CARDS.get(name) or FLEET_METADATA[name]
                    for name in names + [commander]}
        deck_data = {"decklist": [dict({"name": name, **FIXTURE_ROLE}, **(roles or {}).get(name, {}))
                                  for name in names]}
        decklist, shuffle = ComboCheckSubstituteTests.pinned_deal(opening, library)
        context = exporter.build_goldfish_context(decklist, deck_data, metadata, commander, list(colors), deck_id)
        self.assertFalse(exporter.should_goldfish_mulligan(opening, context["profiles"], context["handOnlyPieces"]))
        with patch.object(exporter.random, "shuffle", shuffle):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        return [by_turn[turn]["cumulativeDamage"] for turn in range(1, 11)]

    GOBLIN = {"The Great Goblin": {"primary_role": "engine"}}

    def test_the_great_goblin_adds_two_damage_per_amass_batch(self):
        # gathering-shadow's amass engine. The Great Goblin ("Whenever you
        # put one or more counters on a Goblin, Orc, or Army you control, The
        # Great Goblin deals 2 damage to target opponent.", {1}{B/R}{B/R}: a
        # hybrid symbol is one mana that either colour pays, so it costs three,
        # two of them black or red); its 3/2 body (combat 3) attacks the turn
        # after it is cast.
        # (a) Kept seven: four Mountains, the Goblin, Swarming of Moria
        # ({2}{R}: "Create a Treasure token. Amass Orcs 2.") and Probe Huge;
        # every draw is a Probe Huge, so Probe Commander ({5}) is never cast
        # and no opponent amasses. Turns 1 and 2: nothing costs two or less.
        # Turn 3, three Mountains: the Goblin, a threat, is cast ahead of the
        # sorcery (proactive_cast_priority). Turn 4: Swarming, one batch of
        # two counters, 2 damage (not 4), and the Goblin's 3: 5; then 3 and
        # the Army of 2 a turn.
        self.assertEqual(
            self.damage(["Mountain"] * 4 + ["The Great Goblin", "Swarming of Moria", "Probe Huge"],
                        ["Probe Huge"] * 12, "Probe Commander", ["B", "R"], "gathering-shadow", self.GOBLIN),
            [0, 0, 0, 5, 10, 15, 20, 25, 30, 35])
        # (b) Kept seven: five Swamps, the Goblin and Probe Huge; a Swamp is
        # drawn each turn. Probe Commander ({5}) is cast on turn 5; three
        # opponent batches of one counter a turn from turn 6. Seven lands
        # in hand give, from ArmyReadinessGoldfishTests' literal, [0, 0, 0, 0,
        # 0, 8, 19, 33, 50, 70]; the Goblin, cast on turn 3 (three Swamps),
        # adds its 3 a turn from turn 4 and 2 per batch (6 a turn) from turn 6:
        # 3, 6, then 8 + 9 + 6 = 23, 19 + 12 + 12 = 43, 33 + 15 + 18 = 66,
        # 50 + 18 + 24 = 92, 70 + 21 + 30 = 121.
        self.assertEqual(
            self.damage(["Swamp"] * 5 + ["The Great Goblin", "Probe Huge"], ["Swamp"] * 92,
                        "Probe Commander", ["U", "B"], "gathering-shadow", self.GOBLIN),
            [0, 0, 0, 3, 6, 23, 43, 66, 92, 121])
        # (c) The same with Islands, which make no black or red: the Goblin is
        # never cast, so the reading is the literal alone.
        self.assertEqual(
            self.damage(["Island"] * 5 + ["The Great Goblin", "Probe Huge"], ["Island"] * 92,
                        "Probe Commander", ["U", "B"], "gathering-shadow", self.GOBLIN),
            [0, 0, 0, 0, 0, 8, 19, 33, 50, 70])

    def test_vodalian_hexcatcher_pumps_tidal_legions_tokens(self):
        # tidal-legion's token-swarm engine: with the commander out, each
        # noncreature spell cast makes a 1/1 Merfolk per {U} in its cost,
        # ready the next turn; the commander adds 1 per ready token from the
        # turn after he was cast. Vodalian Hexcatcher ({1}{U} 1/1: "Other
        # Merfolk you control get +1/+1.") is an anthem. Kept seven: four
        # Islands, Hexcatcher, Probe Blue Sorcery and Probe Huge; every draw
        # is a Probe Huge. Turn 1: Probe Swarm Commander ({1}, combat 1).
        # Turn 2: Hexcatcher (combat 2). Turn 3: Probe Blue Sorcery, one
        # token. From turn 4: 1 + 2 + (1 + 1 anthem) + 1 = 6 a turn.
        self.assertEqual(
            self.damage(["Island"] * 4 + ["Vodalian Hexcatcher", "Probe Blue Sorcery", "Probe Huge"],
                        ["Probe Huge"] * 12, "Probe Swarm Commander", ["U"], "tidal-legion",
                        {"Vodalian Hexcatcher": {"primary_role": "payoff"}}),
            [0, 1, 4, 10, 16, 22, 28, 34, 40, 46])

    def test_elspeth_doubles_stampede_acres_tokens(self):
        # stampede-acres' token makers, The Ur-Dragon never cast. Kept seven:
        # Elspeth, Storm Slayer ({3}{W}{W}, "If one or more tokens would be
        # created under your control, twice that many of those tokens are
        # created instead."), three Plains, two Mountains and Probe Huge; a
        # Plains is drawn each turn but turn 6's Frontline Rush ({R}{W}, two
        # 1/1 Goblins). Elspeth is cast on turn 5 with five lands; Rush on
        # turn 6 then makes four, each dealing 1 from turn 7. Without Elspeth
        # (Probe Huge B in her place), two.
        library = TokenMakerGoldfishTests._library_with("Frontline Rush", 6, land="Plains")
        elspeth = {"Elspeth, Storm Slayer": {"primary_role": "payoff"}}
        self.assertEqual(
            (self.damage(["Elspeth, Storm Slayer"] + ["Plains"] * 3 + ["Mountain"] * 2 + ["Probe Huge"], library,
                         "The Ur-Dragon", ["R", "G", "W"], "stampede-acres", elspeth),
             self.damage(["Probe Huge B"] + ["Plains"] * 3 + ["Mountain"] * 2 + ["Probe Huge"], library,
                         "The Ur-Dragon", ["R", "G", "W"], "stampede-acres")),
            ([0, 0, 0, 0, 0, 0, 4, 8, 12, 16], [0, 0, 0, 0, 0, 0, 2, 4, 6, 8]))


class ManaShareFigureTests(unittest.TestCase):
    """Threat density and the mana label read the whole mana distribution of
    the mana simulation, not its median (owner-approved 2026-11-25).

    Threat density at turn t: the sum over mana totals m of (share of the games
    with m mana on turn t) x (chance that at least one classified threat of
    mana value <= m is among the 7 + t cards seen of 99), rounded once. On turn
    4 (11 cards seen of 99):
      one threat affordable:  P1 = 11/99 = 0.11111
      two threats affordable: P2 = 1 - C(97,11)/C(99,11) = 1 - (88 x 87)/(99 x 98)
                                 = 2046/9702 = 0.21088

    The mana label: shares of games with the target mana or more, each rounded
    once to one decimal (pct). Targets: avgCmc on turn 4, avgCmc + 2 on turn 5,
    rounded up to whole mana. Turn 5 first: over 51.0 strong, 49.0 to 51.0
    inclusive near strong; below that, turn 4: over 51.0 adequate, in the band
    near adequate, below it light. The deciding share is exported: turn 5's for
    strong and near strong, turn 4's otherwise."""

    THREATS = {
        "Probe Two Drop": {"type_line": "Creature", "mana_cost": "{2}", "cmc": 2.0, "oracle_text": "", "colors": []},
        "Probe Five Drop": {"type_line": "Creature", "mana_cost": "{5}", "cmc": 5.0, "oracle_text": "", "colors": []},
        "Probe Six Drop": {"type_line": "Creature", "mana_cost": "{6}", "cmc": 6.0, "oracle_text": "", "colors": []},
    }

    @staticmethod
    def every_turn(counts: dict) -> dict:
        """The same games-by-mana counts on each simulated turn."""
        return {turn: Counter(counts) for turn in range(1, exporter.NUM_TURNS + 1)}

    def density_t4(self, threats: list[str], counts: dict) -> float:
        return exporter.compute_threat_density(threats, self.THREATS, self.every_turn(counts))["byTurn"]["4"]

    def test_threat_density_weights_each_mana_total_by_its_share_of_games(self):
        # Threats at 2 and 5. Half the games at 3 mana (P1), half at 5 (P2):
        # (0.11111 + 0.21088) / 2 = 0.16100 -> 16.1. The median (4) affords
        # only the 2-drop: 11.1.
        self.assertEqual(self.density_t4(["Probe Two Drop", "Probe Five Drop"], {3: 1, 5: 1}), 16.1)

    def test_threat_density_counts_games_not_mana_totals(self):
        # Threats at 2 and 5. Nine games at 3 mana, one at 5:
        # 0.9 x 0.11111 + 0.1 x 0.21088 = 0.12109 -> 12.1. Equal weight on
        # each mana total seen would read 16.1; the median (3) 11.1.
        self.assertEqual(self.density_t4(["Probe Two Drop", "Probe Five Drop"], {3: 9, 5: 1}), 12.1)

    def test_threat_density_does_not_step_where_the_median_does(self):
        # Threats at 5 and 6. Games 50.1% at 5 mana, 49.9% at 6:
        # 0.501 x 0.11111 + 0.499 x 0.21088 = 0.16090 -> 16.1; then 49.9% at
        # 5, 50.1% at 6: 0.499 x 0.11111 + 0.501 x 0.21088 = 0.16110 -> 16.1.
        # The median moves from 5 to 6 and would read 11.1, then 21.1.
        threats = ["Probe Five Drop", "Probe Six Drop"]
        self.assertEqual((self.density_t4(threats, {5: 501, 6: 499}), self.density_t4(threats, {5: 499, 6: 501})),
                         (16.1, 16.1))

    def test_threat_density_reads_each_turn_its_own_games_and_cards_seen(self):
        # Threats at 2 and 5. Every game has 3 mana up to turn 4 and 5 mana
        # from turn 5. Turn 4 (11 seen): one threat affordable, 11/99 -> 11.1.
        # Turn 5 (12 seen): both, 1 - C(97,12)/C(99,12) = 1 - (87 x 86)/(99 x 98)
        # = 2220/9702 = 0.22882 -> 22.9. Turn 5 read with turn 4's games:
        # 12/99 -> 12.1; with turn 4's 11 cards seen: 21.1.
        counts = {turn: Counter({3: 1} if turn <= 4 else {5: 1}) for turn in range(1, exporter.NUM_TURNS + 1)}
        by_turn = exporter.compute_threat_density(["Probe Two Drop", "Probe Five Drop"], self.THREATS, counts)["byTurn"]
        self.assertEqual((by_turn["4"], by_turn["5"]), (11.1, 22.9))

    def test_threat_density_is_rounded_once(self):
        # Threats at 2 and 5. Two games at 3 mana, 25 at 5:
        # (2 x 0.111111 + 25 x 0.210884) / 27 = (0.222222 + 5.272109) / 27
        # = 0.203494 -> 20.3. Each chance rounded first (11.1 and 21.1):
        # (2 x 11.1 + 25 x 21.1) / 27 = 549.7 / 27 = 20.36 -> 20.4.
        self.assertEqual(self.density_t4(["Probe Two Drop", "Probe Five Drop"], {3: 2, 5: 25}), 20.3)

    def test_enrich_result_hands_the_mana_counts_to_threat_density(self):
        # A 99-card deck: the 2-drop and the 5-drop, threats by their guide
        # category, and 97 Islands; the real goldfish runs (16 games, in this
        # process). Nine games at 3 mana and one at 5 on every turn: 12.1 on
        # turn 4, as in test_threat_density_counts_games_not_mana_totals.
        threats = ["Probe Two Drop", "Probe Five Drop"]
        decklist = threats + ["Island"] * 97
        deck_data = {
            "guideContent": {"deckCategories": [{"name": "Beaters", "cards": threats}]},
            "decklist": [{"name": name, **FIXTURE_ROLE} for name in threats] + [{"name": "Island", "quantity": 97}],
        }
        result = {
            "deckComposition": {"avgCmc": 3.5},
            "manaByTurn": {"4": {"median": 3.0, "p25": 3.0, "p75": 3.0, "mean": 3.2}},
            "mulliganStats": {"paidMulligan": 0.0, "freeMulligan": 0.0},
            "commanderTiming": {"cmc": 3, "byTurn": {"3": 50.0}},
        }
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            enriched = exporter.enrich_result(
                result=result, deck_id="synthetic-density", deck_data=deck_data, decklist=decklist,
                metadata=dict(CARDS, **self.THREATS), commander_name="The Ur-Dragon", colors=["U"],
                mana_counts=self.every_turn({3: 9, 5: 1}))
        self.assertEqual(enriched["goldfish"]["numGames"], 16)
        self.assertEqual(enriched["reliabilityMetrics"]["threatDensity"]["byTurn"]["4"], 12.1)

    # --- the mana label ---

    AVG = 3.2  # turn-4 target ceil(3.2) = 4; turn-5 target ceil(5.2) = 6

    @staticmethod
    def games(target: int, at_or_over: int, total: int = 1000) -> Counter:
        """`at_or_over` games with exactly `target` mana, the rest one short."""
        return Counter({target: at_or_over, target - 1: total - at_or_over})

    def label(self, turn4: Counter, turn5: Counter, avg: float = AVG) -> tuple[str, dict]:
        result = {
            "deckComposition": {"avgCmc": avg},
            "mulliganStats": {"paidMulligan": 0.0},
            "commanderTiming": {"cmc": 3, "medianTurn": 3},
            "colorBalance": None,
        }
        assessment = exporter.derive_assessment(result, {4: turn4, 5: turn5})
        return assessment["manaAdequacy"], assessment["manaAdequacyShare"]

    def test_turn_5_in_the_band_reads_near_strong_before_a_strong_turn_4(self):
        # Turn 5: 500 of 1000 games have 6 or more (50.0, in the band); turn 4:
        # 520 of 1000 have 4 or more (52.0, over 51.0). Turn 5 is read first:
        # near strong, showing turn 5's share.
        self.assertEqual(self.label(self.games(4, 520), self.games(6, 500)),
                         ("near strong", {"turn": 5, "manaTarget": 6, "share": 50.0}))

    def test_turn_5_share_at_each_edge(self):
        # Turn 4 at 1000 of 1000 (100.0): below turn 5's band the label falls
        # to turn 4, adequate. 48.9 below the band; 49.0, 50.0 and 51.0 in it;
        # 51.1 over it.
        turn4 = self.games(4, 1000)
        expected = {
            489: ("adequate", {"turn": 4, "manaTarget": 4, "share": 100.0}),
            490: ("near strong", {"turn": 5, "manaTarget": 6, "share": 49.0}),
            500: ("near strong", {"turn": 5, "manaTarget": 6, "share": 50.0}),
            510: ("near strong", {"turn": 5, "manaTarget": 6, "share": 51.0}),
            511: ("strong", {"turn": 5, "manaTarget": 6, "share": 51.1}),
        }
        self.assertEqual({n: self.label(turn4, self.games(6, n)) for n in expected}, expected)

    def test_turn_4_share_at_each_edge(self):
        # Turn 5 at 0 of 1000: the label is turn 4's. 48.9 light; 49.0, 50.0
        # and 51.0 near adequate; 51.1 adequate. Each shows turn 4's share.
        turn5 = self.games(6, 0)
        expected = {
            489: ("light", {"turn": 4, "manaTarget": 4, "share": 48.9}),
            490: ("near adequate", {"turn": 4, "manaTarget": 4, "share": 49.0}),
            500: ("near adequate", {"turn": 4, "manaTarget": 4, "share": 50.0}),
            510: ("near adequate", {"turn": 4, "manaTarget": 4, "share": 51.0}),
            511: ("adequate", {"turn": 4, "manaTarget": 4, "share": 51.1}),
        }
        self.assertEqual({n: self.label(self.games(4, n), turn5) for n in expected}, expected)

    def test_the_label_reads_the_share_as_shown(self):
        # 4,896 of 10,000 games on turn 4 = 48.96%, shown as 49.0: in the
        # band, near adequate (the unrounded share would read light).
        self.assertEqual(self.label(self.games(4, 4896, 10000), self.games(6, 0)),
                         ("near adequate", {"turn": 4, "manaTarget": 4, "share": 49.0}))

    def test_games_over_the_target_count_toward_it(self):
        # Turn 5 (target 6): 400 games at 6, 120 at 8, 480 at 5: 520 of 1000
        # have 6 or more, 52.0 -> strong. Turn 4: all 1000 at 4. Counting only
        # the games at exactly 6 would read 40.0 and fall to turn 4: adequate.
        self.assertEqual(self.label(Counter({4: 1000}), Counter({6: 400, 8: 120, 5: 480})),
                         ("strong", {"turn": 5, "manaTarget": 6, "share": 52.0}))

    def test_a_whole_number_average_is_its_own_target(self):
        # avgCmc 3.0 (as eternal-harvest's): targets ceil(3.0) = 3 on turn 4 and
        # ceil(5.0) = 5 on turn 5. Turn 4: 520 games at 3, 480 at 2 -> 52.0,
        # adequate (turn 5 all at 4: 0.0). Turn 5: 520 at 5, 480 at 4 -> 52.0,
        # strong. Targets of floor + 1 (4 and 6) would read 0.0 on each turn.
        self.assertEqual(
            (self.label(Counter({3: 520, 2: 480}), Counter({4: 1000}), avg=3.0),
             self.label(Counter({3: 1000}), Counter({5: 520, 4: 480}), avg=3.0)),
            (("adequate", {"turn": 4, "manaTarget": 3, "share": 52.0}),
             ("strong", {"turn": 5, "manaTarget": 5, "share": 52.0})))


class ExportManaCountsWiringTests(unittest.TestCase):
    """The games by mana total that each exporter hands to derive_assessment
    and compute_threat_density are the mana simulation's own games of that
    turn. Each case runs the real export of one committed deck, with 2,000
    seeded mana-simulation games and 16 goldfish games in this process; three
    recorders call the original functions and keep what they returned or were
    given. The simulation's games are counted inside the recorder, before the
    exporter has them, so an exporter that changes them in place cannot move
    the expected counts. Every turn is checked, and each turn's games differ
    from the next turn's, so counts taken from a neighbouring turn fail."""

    def run_export(self, export_fn):
        returned, handed = [], {}
        originals = {name: getattr(exporter, name)
                     for name in ("run_parallel", "derive_assessment", "compute_threat_density")}

        def run_parallel(*args, **kwargs):
            stats = originals["run_parallel"](*args, **kwargs)
            returned.append({t: Counter(stats["mana_by_turn"][t]) for t in range(1, exporter.NUM_TURNS + 1)})
            return stats

        def derive_assessment(result, mana_counts):
            handed["derive_assessment"] = {t: Counter(c) for t, c in mana_counts.items()}
            return originals["derive_assessment"](result, mana_counts)

        def compute_threat_density(threat_cards, metadata, mana_counts):
            handed["compute_threat_density"] = {t: Counter(c) for t, c in mana_counts.items()}
            return originals["compute_threat_density"](threat_cards, metadata, mana_counts)

        with patch.object(exporter, "NUM_GAMES", 2000), patch.object(exporter, "GOLDFISH_GAMES", 16), \
                patch("multiprocessing.Pool", SerialPool), \
                patch.object(exporter, "run_parallel", run_parallel), \
                patch.object(exporter, "derive_assessment", derive_assessment), \
                patch.object(exporter, "compute_threat_density", compute_threat_density), \
                patch("builtins.print"):
            export_fn(FLEET_METADATA)
        return returned, handed

    def check(self, export_fn):
        returned, handed = self.run_export(export_fn)
        self.assertEqual(len(returned), 1)
        games = returned[0]
        turns = range(1, exporter.NUM_TURNS + 1)
        self.assertEqual([sum(games[t].values()) for t in turns], [2000] * exporter.NUM_TURNS)
        self.assertTrue(all(games[t] != games[t + 1] for t in turns[:-1]))
        for receiver in ("derive_assessment", "compute_threat_density"):
            self.assertEqual(sorted(handed[receiver]), list(turns))
            for turn in turns:
                with self.subTest(turn=turn, receiver=receiver):
                    self.assertEqual(handed[receiver][turn], games[turn])

    def test_export_titan_hands_each_turn_its_own_games(self):
        self.check(exporter.export_titan)

    def test_a_coloured_export_hands_each_turn_its_own_games(self):
        # eternal-agony, through _export_colored (one mana-simulation run).
        self.check(exporter.export_rakdos)


class HybridManaCostTests(unittest.TestCase):
    """How the goldfish prices the symbols of a mana cost (owner decision
    2026-11-30): a two-colour hybrid symbol is one mana that either of its
    colours pays; a Phyrexian symbol is paid with 2 life, free in mana (the
    goldfish tracks no life); a generic hybrid, colourless hybrid, hybrid
    Phyrexian or snow symbol is refused. Costs as data/card-metadata.json
    prints them, read on 2026-11-30."""

    def pips(self, name):
        return exporter.parse_generic_mana_cost(FLEET_METADATA[name]["mana_cost"])

    @staticmethod
    def pool(mana):
        return exporter.GoldfishManaPool([frozenset({c}) for c in mana])

    def test_a_hybrid_symbol_is_one_mana_that_either_colour_pays(self):
        cases = [
            # Mikey & Leo, Chaos & Order {G/W}{G/W}: two mana, each green or white.
            ("Mikey & Leo, Chaos & Order", "{G/W}{G/W}",
             (("GW", True), ("GG", True), ("WW", True), ("CC", False), ("GC", False), ("G", False))),
            # The Great Goblin {1}{B/R}{B/R}: one generic and two black or red.
            ("The Great Goblin", "{1}{B/R}{B/R}",
             (("BRC", True), ("BBB", True), ("RRC", True), ("BCC", False), ("BR", False))),
            # Raph & Mikey, Troublemakers {5}{R/G}{R/G}: five generic and two red or green.
            ("Raph & Mikey, Troublemakers", "{5}{R/G}{R/G}",
             (("CCCCCRG", True), ("CCCCCGG", True), ("CCCCCCC", False), ("CCCCCCR", False))),
        ]
        for name, cost, pools in cases:
            self.assertEqual(FLEET_METADATA[name]["mana_cost"], cost)
            self.assertEqual(self.pips(name)["total"], FLEET_METADATA[name]["cmc"])
            for mana, castable in pools:
                with self.subTest(card=name, pool=mana):
                    self.assertEqual(self.pool(mana).can_cast(self.pips(name)), castable)

    def test_a_phyrexian_symbol_is_paid_with_life(self):
        # Vraska, Betrayal's Sting {4}{B}{B/P} and Tezzeret's Gambit {3}{U/P}:
        # "{B/P} can be paid with {B} or 2 life": the goldfish pays the life.
        cases = [("Vraska, Betrayal's Sting", (("CCCCB", True), ("CCCC", False), ("CCCCC", False))),
                 ("Tezzeret's Gambit", (("CCC", True), ("CC", False)))]
        for name, pools in cases:
            for mana, castable in pools:
                with self.subTest(card=name, pool=mana):
                    self.assertEqual(self.pool(mana).can_cast(self.pips(name)), castable)

    def test_a_hybrid_payment_keeps_a_held_cost(self):
        # Mikey & Leo's {G/W}{G/W} from G, G, W with {W} held: both hybrid
        # symbols are paid with green, and the {W} is left. With G, W, W the
        # same: one green and one white pay, and a white is left.
        for mana in ("GGW", "GWW"):
            with self.subTest(pool=mana):
                left = self.pool(mana).pay(self.pips("Mikey & Leo, Chaos & Order"),
                                           keep=[[exporter.parse_generic_mana_cost("{W}")]])
                self.assertEqual((left is not None, left.can_cast(exporter.parse_generic_mana_cost("{W}"))),
                                 (True, True))
        # W, G, G and W, W, G: the preferred payment (the first mana) spends a
        # white and leaves no {W}, so the payment that keeps it is found among
        # the alternatives (_payments, _plain_payable): green pays where it can,
        # and exactly one white is left.
        for mana in ("WGG", "WWG"):
            with self.subTest(pool=mana):
                left = self.pool(mana).pay(self.pips("Mikey & Leo, Chaos & Order"),
                                           keep=[[exporter.parse_generic_mana_cost("{W}")]])
                self.assertIsNotNone(left)
                self.assertEqual(sorted(sorted(atom) for atom in left.sources), [["W"]])
        # G, W: the {W} cannot be kept.
        self.assertIsNone(self.pool("GW").pay(self.pips("Mikey & Leo, Chaos & Order"),
                                              keep=[[exporter.parse_generic_mana_cost("{W}")]]))

    def test_hybrid_pips_survive_a_combined_cost(self):
        # A line's costs are summed (combine_mana_costs): {G/W} and {1} need a
        # green or white mana and one more.
        both = exporter.combine_mana_costs([exporter.parse_generic_mana_cost("{G/W}"),
                                            exporter.parse_generic_mana_cost("{1}")])
        self.assertEqual((self.pool("CC").can_cast(both), self.pool("GC").can_cast(both),
                          self.pool("G").can_cast(both)), (False, True, False))

    def test_the_cheapest_assignment_keeps_a_hybrid_cost_and_a_generic_one_apart(self):
        # Two ways to supply one piece, {G/W} and {1}: neither costs at most as
        # much in every kind of mana, so both are kept and a lone {C} pays one.
        options = [[{"uses": frozenset({"a"}), "cost": exporter.parse_generic_mana_cost("{G/W}")},
                    {"uses": frozenset({"b"}), "cost": exporter.parse_generic_mana_cost("{1}")}]]
        costs = exporter.payable_assignments([], options, lambda chosen: True)
        self.assertEqual((len(costs), any(self.pool("C").can_cast(cost) for cost in costs),
                          any(self.pool("G").can_cast(cost) for cost in costs)), (2, True, True))

    def test_a_cost_tag_with_a_hybrid_symbol_is_priced(self):
        # Fiend Artisan {B/G}{B/G}, tutor_cost {X}{B/G}: a permanent, so its use
        # pays its cast and the tag, three black-or-green mana at X = 0.
        profile = exporter.build_goldfish_profile(
            name="Fiend Artisan", meta=FLEET_METADATA["Fiend Artisan"], category_names=set(),
            primary_role="engine", commander_colors=["B", "G"], commander_name="Other")
        use = exporter.substitute_use({"name": "Fiend Artisan", "primary_role": "engine", "secondary_role": "tutor",
                                       "tutor_cost": "{X}{B/G}"}, "tutor", profile)
        cost = use["useCost"]
        self.assertEqual((cost["total"], use["xCount"]), (3, 1))
        for mana, castable in (("BGB", True), ("GGG", True), ("BGC", False), ("CCC", False)):
            with self.subTest(pool=mana):
                self.assertEqual(self.pool(mana).can_cast(cost), castable)

    def test_a_symbol_the_goldfish_does_not_price_stops_the_export(self):
        # Spectral Procession {2/W}{2/W}{2/W} (generic hybrid), Ulalek, Fused
        # Atrocity's {C/W} (colourless hybrid), Ajani, Sleeper Agent {1}{G}{G/W/P}{W}
        # (hybrid Phyrexian) and a snow {S}: the card is named with the symbol.
        for name, cost, symbol in (("Spectral Procession", "{2/W}{2/W}{2/W}", "{2/W}"),
                                   ("Ulalek, Fused Atrocity", "{C/W}{C/U}{C/B}{C/R}{C/G}", "{C/W}"),
                                   ("Ajani, Sleeper Agent", "{1}{G}{G/W/P}{W}", "{G/W/P}"),
                                   ("Probe Snow", "{1}{S}", "{S}")):
            with self.subTest(card=name):
                meta = {"name": name, "type_line": "Creature — Probe", "mana_cost": cost, "cmc": 3,
                        "oracle_text": ""}
                with self.assertRaises(ValueError) as raised:
                    exporter.build_goldfish_profile(name=name, meta=meta, category_names=set(), primary_role="threat",
                                                    commander_colors=["W"], commander_name="Other")
                self.assertIn(name, str(raised.exception))
                self.assertIn(symbol, str(raised.exception))


# COMMANDER_PING_ENGINE (decisions A-J of 2026-11-27). Card text
# from Scryfall's oracle data (2026-11-27 mirror), front faces as
# data/card-metadata.json stores them; the Probe cards are made up.
PING_CARDS = {
    "Vivi Ornitier": {
        "type_line": "Legendary Creature — Wizard", "mana_cost": "{1}{U}{R}", "cmc": 3.0,
        "oracle_text": (
            "{0}: Add X mana in any combination of {U} and/or {R}, where X is Vivi Ornitier's power. "
            "Activate only during your turn and only once each turn.\n"
            "Whenever you cast a noncreature spell, put a +1/+1 counter on Vivi Ornitier and it deals 1 "
            "damage to each opponent."),
        "colors": ["U", "R"], "power": "0"},
    "Harmonic Prodigy": {
        "type_line": "Creature — Human Wizard", "mana_cost": "{1}{R}", "cmc": 2.0,
        "oracle_text": (
            "Prowess (Whenever you cast a noncreature spell, this creature gets +1/+1 until end of turn.)\n"
            "If a triggered ability of a Shaman or another Wizard you control triggers, that ability "
            "triggers an additional time."),
        "colors": ["R"], "power": "1"},
    "Wizard's Staff": {
        "type_line": "Artifact — Equipment", "mana_cost": "{1}{U}", "cmc": 2.0,
        "oracle_text": (
            "Equipped creature has prowess. (Whenever its controller casts a noncreature spell, that "
            "creature gets +1/+1 until end of turn.)\n"
            "If a triggered ability of equipped creature triggers, that ability triggers an additional "
            "time.\nEquip Wizard {1}\nEquip {3}"),
        "colors": ["U"]},
    "Veyran, Voice of Duality": {
        "type_line": "Legendary Creature — Efreet Wizard", "mana_cost": "{1}{U}{R}", "cmc": 3.0,
        "oracle_text": (
            "Magecraft — Whenever you cast or copy an instant or sorcery spell, Veyran gets +1/+1 until "
            "end of turn.\n"
            "If you casting or copying an instant or sorcery spell causes a triggered ability of a "
            "permanent you control to trigger, that ability triggers an additional time."),
        "colors": ["U", "R"], "power": "2"},
    "Ojer Axonil, Deepest Might // Temple of Power": {
        "type_line": "Legendary Creature — God // Land", "mana_cost": "{2}{R}{R}", "cmc": 4.0,
        "oracle_text": (
            "Trample\n"
            "If a red source you control would deal an amount of noncombat damage less than Ojer "
            "Axonil's power to an opponent, that source deals damage equal to Ojer Axonil's power "
            "instead.\n"
            "When Ojer Axonil dies, return it to the battlefield tapped and transformed under its "
            "owner's control."),
        "colors": ["R"], "power": "4", "layout": "transform"},
    "Guttersnipe": {
        "type_line": "Creature — Goblin Shaman", "mana_cost": "{2}{R}", "cmc": 3.0,
        "oracle_text": ("Whenever you cast an instant or sorcery spell, this creature deals 2 damage to "
                        "each opponent."),
        "colors": ["R"], "power": "2"},
    "Coruscation Mage": {
        "type_line": "Creature — Otter Wizard", "mana_cost": "{1}{R}", "cmc": 2.0,
        "oracle_text": (
            "Offspring {2} (You may pay an additional {2} as you cast this spell. If you do, when this "
            "creature enters, create a 1/1 token copy of it.)\n"
            "Whenever you cast a noncreature spell, this creature deals 1 damage to each opponent."),
        "colors": ["R"], "power": "2"},
    "Fiery Inscription": {
        "type_line": "Enchantment", "mana_cost": "{2}{R}", "cmc": 3.0,
        "oracle_text": ("When this enchantment enters, the Ring tempts you.\n"
                        "Whenever you cast an instant or sorcery spell, this enchantment deals 2 damage "
                        "to each opponent."),
        "colors": ["R"]},
    "Curiosity": {
        "type_line": "Enchantment — Aura", "mana_cost": "{U}", "cmc": 1.0,
        "oracle_text": ("Enchant creature\n"
                        "Whenever enchanted creature deals damage to an opponent, you may draw a card."),
        "colors": ["U"]},
    "Ophidian Eye": {
        "type_line": "Enchantment — Aura", "mana_cost": "{2}{U}", "cmc": 3.0,
        "oracle_text": ("Flash (You may cast this spell any time you could cast an instant.)\n"
                        "Enchant creature\n"
                        "Whenever enchanted creature deals damage to an opponent, you may draw a card."),
        "colors": ["U"]},
    "Lindblum, Industrial Regency // Mage Siege": {
        "type_line": "Land — Town // Instant — Adventure", "mana_cost": "{2}{R}", "cmc": 0.0,
        "oracle_text": "This land enters tapped.\n{T}: Add {R}.", "colors": []},
    "Tandem Lookout": {
        "type_line": "Creature — Human Scout", "mana_cost": "{2}{U}", "cmc": 3.0,
        "oracle_text": (
            "Soulbond (You may pair this creature with another unpaired creature when either enters. "
            "They remain paired for as long as you control both of them.)\n"
            "As long as Tandem Lookout is paired with another creature, each of those creatures has "
            "\"Whenever this creature deals damage to an opponent, draw a card.\""),
        "colors": ["U"], "power": "2"},
    "Torbran, Thane of Red Fell": {
        "type_line": "Legendary Creature — Dwarf Noble", "mana_cost": "{1}{R}{R}{R}", "cmc": 4.0,
        "oracle_text": ("If a red source you control would deal damage to an opponent or a permanent an "
                        "opponent controls, it deals that much damage plus 2 instead."),
        "colors": ["R"], "power": "2"},
    "Archmage Emeritus": {
        "type_line": "Creature — Human Wizard", "mana_cost": "{2}{U}{U}", "cmc": 4.0,
        "oracle_text": "Magecraft — Whenever you cast or copy an instant or sorcery spell, draw a card.",
        "colors": ["U"], "power": "2"},
    "Niv-Mizzet, Parun": {
        "type_line": "Legendary Creature — Dragon Wizard", "mana_cost": "{U}{U}{U}{R}{R}{R}", "cmc": 6.0,
        "oracle_text": ("This spell can't be countered.\nFlying\n"
                        "Whenever you draw a card, Niv-Mizzet deals 1 damage to any target.\n"
                        "Whenever a player casts an instant or sorcery spell, you draw a card."),
        "colors": ["U", "R"], "power": "5"},
    "Chandra's Ignition": {
        "type_line": "Sorcery", "mana_cost": "{3}{R}{R}", "cmc": 5.0,
        "oracle_text": ("Target creature you control deals damage equal to its power to each other "
                        "creature and each opponent."),
        "colors": ["R"]},
    "Crackle with Power": {
        "type_line": "Sorcery", "mana_cost": "{X}{X}{X}{R}{R}", "cmc": 2.0,
        "oracle_text": "Crackle with Power deals five times X damage to each of up to X targets.",
        "colors": ["R"]},
    "Spark Double": {
        "type_line": "Creature — Illusion", "mana_cost": "{3}{U}", "cmc": 4.0,
        "oracle_text": (
            "You may have this creature enter as a copy of a creature or planeswalker you control, except "
            "it enters with an additional +1/+1 counter on it if it's a creature, it enters with an "
            "additional loyalty counter on it if it's a planeswalker, and it isn't legendary."),
        "colors": ["U"], "power": "0"},
    "Artist's Talent": {
        "type_line": "Enchantment — Class", "mana_cost": "{1}{R}", "cmc": 2.0,
        "oracle_text": (
            "(Gain the next level as a sorcery to add its ability.)\n"
            "Whenever you cast a noncreature spell, you may discard a card. If you do, draw a card.\n"
            "{2}{R}: Level 2\nNoncreature spells you cast cost {1} less to cast.\n{2}{R}: Level 3\n"
            "If a source you control would deal noncombat damage to an opponent or a permanent an "
            "opponent controls, it deals that much damage plus 2 instead."),
        "colors": ["R"]},
    "Probe Huge": {"type_line": "Sorcery", "mana_cost": "{20}", "cmc": 20.0, "oracle_text": "",
                   "colors": []},
    "Probe Instant": {"type_line": "Instant", "mana_cost": "{0}", "cmc": 0.0, "oracle_text": "",
                      "colors": []},
    "Probe Cantrip": {"type_line": "Instant", "mana_cost": "{0}", "cmc": 0.0, "oracle_text": "Draw a card.",
                      "colors": []},
    "Probe Three": {"type_line": "Sorcery", "mana_cost": "{3}", "cmc": 3.0, "oracle_text": "",
                    "colors": []},
    "Probe Six Draw": {"type_line": "Sorcery", "mana_cost": "{6}", "cmc": 6.0, "oracle_text": "Draw a card.",
                       "colors": []},
    "Probe UURR": {"type_line": "Sorcery", "mana_cost": "{U}{U}{R}{R}", "cmc": 4.0, "oracle_text": "",
                   "colors": ["U", "R"]},
    "Probe Big Threat": {"type_line": "Creature — Test", "mana_cost": "{25}", "cmc": 25.0, "oracle_text": "",
                         "colors": [], "power": "8"},
    "Probe Unpayable": {"type_line": "Sorcery", "mana_cost": "{99}", "cmc": 99.0, "oracle_text": "",
                        "colors": []},
}
# A fixture config in COMMANDER_PING_ENGINE's shape (decisions A-J of
# 2026-11-27), patched in under a synthetic deck id. It also lists cards the
# live chain-ignition deck does not hold (Lindblum's exclusion), so the rules
# are tested on boards the live deck cannot build; PingEngineLiveConfigTests
# checks the live config's values.
PING_ENGINE = {
    "commanderPing": 1,
    "manaColours": "UR",
    "copyNames": {"Spark Double"},
    "copyStartCounters": 1,
    "typeDoublers": {"Harmonic Prodigy": frozenset({"Shaman", "Wizard"})},
    "equipDoublers": {"Wizard's Staff": {"generic": 1}},
    "instantSorceryDoublers": {"Veyran, Voice of Duality"},
    "damageAdders": {"Torbran, Thane of Red Fell": 2},
    "damageFloors": {"Ojer Axonil, Deepest Might // Temple of Power": 4},
    "pingers": {
        "Guttersnipe": {"damage": 2, "spells": "instantSorcery", "types": frozenset({"Shaman"})},
        "Coruscation Mage": {"damage": 1, "spells": "noncreature", "types": frozenset({"Wizard"})},
        "Fiery Inscription": {"damage": 2, "spells": "instantSorcery", "types": frozenset()},
    },
    "attachedDrawNames": {"Curiosity", "Ophidian Eye"},
    "pairedDrawNames": {"Tandem Lookout"},
    "drawsPerTrigger": 3,
    "drawStopLibrary": 10,
    "spellDrawers": {
        "Archmage Emeritus": {"types": frozenset({"Wizard"}), "spells": "instantSorcery", "noCardTriggers": 0},
        "Niv-Mizzet, Parun": {"types": frozenset({"Wizard"}), "spells": "instantSorcery", "noCardTriggers": 0}},
    "drawPingName": "Niv-Mizzet, Parun",
    "finishers": {"Chandra's Ignition": "commanderPower", "Crackle with Power": "fiveXUpToX"},
    "finishersNeedCommander": {"Chandra's Ignition"},
    "excluded": (
        ("its levels are not modelled: level 2's cost reduction and level 3's 2 extra damage",
         ("Artist's Talent",)),
        ("its Mage Siege adventure (a 0/1 Wizard token that pings on noncreature casts) is not modelled",
         ("Lindblum, Industrial Regency // Mage Siege",)),
    ),
    "notModeled": (
        "prowess and other until-end-of-turn pumps",
        "draws from the commander's combat damage",
    ),
}


class PingEngineGoldfishTests(unittest.TestCase):
    """COMMANDER_PING_ENGINE through the goldfish loop (rules A-G), PING_ENGINE
    patched in under a synthetic deck id, the opening fixed instead of shuffled
    (as in DrawEngineGoldfishTests: the library's last card is the first
    draw). Commander Vivi Ornitier ({1}{U}{R}, combat 3 from the turn after
    it is cast). Command Tower makes {U} or {R}; Zero Trinket is a {0}
    artifact; Probe Huge ({20}) is never cast. Each case reads, per turn 1-10:
    E (tableDamage), tableKill, cumulative damage, available mana, the casts
    and the library size at each land choice (after the turn's draw step) and
    after turn 10."""

    DECK_ID = "synthetic-ping"

    def _run(self, hand, library, config=None, deck=None):
        decklist = hand + library
        metadata = {**CARDS, **PING_CARDS}
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {self.DECK_ID: config or PING_ENGINE}):
            context = exporter.build_goldfish_context(
                decklist, deck or {"decklist": []}, metadata, "Vivi Ornitier", ["U", "R"], self.DECK_ID)
        casts = defaultdict(list)
        sizes = []
        original_resolve = exporter.resolve_cast_effects
        choose_land = exporter.choose_land_to_play

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        def record_then_choose(*args, **kwargs):
            sizes.append(len(library))
            return choose_land(*args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(library, hand)), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve), \
                patch.object(exporter, "choose_land_to_play", side_effect=record_then_choose):
            by_turn, _ = exporter.simulate_goldfish_game(decklist, context, 6)
        turns = range(1, 11)
        return {"E": [round(by_turn[t]["tableDamage"], 4) for t in turns],
                "kill": [by_turn[t]["tableKill"] for t in turns],
                "comboLethal": [by_turn[t]["comboLethal"] for t in turns],
                "damage": [round(by_turn[t]["cumulativeDamage"], 4) for t in turns],
                "mana": [by_turn[t]["availableMana"] for t in turns],
                "casts": dict(casts), "library": sizes + [len(library)]}

    def test_a_commander_mana_comes_when_the_pool_runs_out_once_a_turn(self):
        # Hand: four Command Towers, Probe Six Draw ({6}, "Draw a card.") and
        # two Probe Huges; draws: Huge, Huge, then a Zero Trinket on turns 3
        # and 4, Probe Three ({3}) under them (Six Draw's card), Huges after.
        # T3: Vivi (3 towers), the Trinket: 1 counter, E 1; nothing else is
        # payable, so Vivi adds 1: available 3 + 1. T4: the Trinket (2
        # counters); Six Draw needs 6 of 4, so Vivi adds 2 (not 1: the
        # Trinket grew it first): Six Draw (3 counters) draws Probe Three,
        # which a second activation (3) would pay: not this turn. T5: Three
        # from the four towers (4 counters), then Vivi adds 4: available 8,
        # and 8 every later turn. Cumulative damage: each ping once, and
        # Vivi's combat 3 a turn from turn 4.
        library = ["Probe Huge"] * 20 + ["Probe Three", "Zero Trinket", "Zero Trinket",
                                         "Probe Huge", "Probe Huge"]
        run = self._run(["Command Tower"] * 4 + ["Probe Six Draw", "Probe Huge", "Probe Huge"], library)
        self.assertEqual(
            (run["E"], run["mana"], run["damage"], run["casts"]),
            ([0, 0, 1, 3, 4, 4, 4, 4, 4, 4], [1, 2, 4, 6, 8, 8, 8, 8, 8, 8],
             [0, 0, 1, 6, 10, 13, 16, 19, 22, 25],
             {3: ["Vivi Ornitier", "Zero Trinket"], 4: ["Zero Trinket", "Probe Six Draw"],
              5: ["Probe Three"]}))

    def test_a_the_commanders_mana_is_blue_or_red(self):
        # Three Command Towers, then two Wastes ({C}); Zero Trinkets drawn on
        # turns 3 and 4. T3: Vivi, a Trinket (1 counter). T4: a Wastes, the
        # Trinket (2 counters); Probe UURR ({U}{U}{R}{R}) needs four coloured
        # mana and the towers give three, so Vivi's two pay the rest.
        library = ["Probe Huge"] * 20 + ["Zero Trinket", "Zero Trinket", "Probe Huge", "Probe Huge"]
        run = self._run(["Command Tower"] * 3 + ["Wastes"] * 2 + ["Probe UURR", "Probe Huge"], library)
        self.assertEqual(run["casts"][4], ["Zero Trinket", "Probe UURR"])

    def test_b_each_doubler_adds_a_trigger(self):
        # Hand: five Command Towers, Harmonic Prodigy and Wizard's Staff; draws:
        # Huge, Huge, Veyran on turn 3, Huge, Probe Instant on turn 5, Zero
        # Trinket on turn 6, Huges after. T2 Prodigy, T3 Vivi, T4 Veyran. T5:
        # the Staff, an artifact: 1 + Prodigy (Vivi is a Wizard) = 2 triggers;
        # its equip {1}; Probe Instant: 1 + Prodigy + Staff + Veyran (an
        # instant) = 4: E 6. T6: the Trinket, 1 + Prodigy + Staff = 3: E 9.
        # Available mana: the towers, and from turn 5 Vivi's 6, then 9.
        library = ["Probe Huge"] * 10 + ["Zero Trinket", "Probe Instant", "Probe Huge",
                                         "Veyran, Voice of Duality", "Probe Huge", "Probe Huge"]
        hand = ["Command Tower"] * 5 + ["Harmonic Prodigy", "Wizard's Staff"]
        run = self._run(list(hand), list(library))
        self.assertEqual((run["E"], run["mana"]),
                         ([0, 0, 0, 0, 6, 9, 9, 9, 9, 9], [1, 2, 3, 4, 11, 14, 14, 14, 14, 14]))
        # Without Veyran (a Huge in its place) the Staff comes on turn 4 (2
        # triggers) and is equipped; turn 5 the instant 3, turn 6 the Trinket
        # 3. Without Prodigy (a Huge in hand) the Staff comes on turn 2 and is
        # equipped on turn 4 before Veyran; the instant 1 + Staff + Veyran =
        # 3, the Trinket 2. Without the Staff, the instant 1 + Prodigy +
        # Veyran = 3, the Trinket 2.
        cases = {
            "no Veyran": (hand, [card if card != "Veyran, Voice of Duality" else "Probe Huge"
                                 for card in library], [0, 0, 0, 2, 5, 8, 8, 8, 8, 8]),
            "no Prodigy": (["Command Tower"] * 5 + ["Probe Huge", "Wizard's Staff"], library,
                           [0, 0, 0, 0, 3, 5, 5, 5, 5, 5]),
            "no Staff": (["Command Tower"] * 5 + ["Harmonic Prodigy", "Probe Huge"], library,
                         [0, 0, 0, 0, 3, 5, 5, 5, 5, 5]),
        }
        for label, (case_hand, case_library, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(self._run(list(case_hand), list(case_library))["E"], expected)

    def test_b_ojer_axonil_raises_each_red_ping_to_four(self):
        # Hand: five Command Towers, Ojer Axonil and a Huge; Zero Trinkets
        # drawn on turns 4 and 5. T3 Vivi; T4 Ojer ({2}{R}{R}), then the
        # Trinket: Vivi's 1 damage becomes 4; T5 another 4. Without Ojer (a
        # Huge in its place) 1 a turn.
        library = ["Probe Huge"] * 10 + ["Zero Trinket", "Zero Trinket", "Probe Huge", "Probe Huge",
                                         "Probe Huge"]
        cases = {"Ojer": ("Ojer Axonil, Deepest Might // Temple of Power", [0, 0, 0, 4, 8, 8, 8, 8, 8, 8]),
                 "no Ojer": ("Probe Huge", [0, 0, 0, 1, 2, 2, 2, 2, 2, 2])}
        for label, (card, expected) in cases.items():
            with self.subTest(label):
                run = self._run(["Command Tower"] * 5 + [card, "Probe Huge"], list(library))
                self.assertEqual(run["E"], expected)

    def test_b_torbran_adds_two_and_with_ojer_the_opponent_takes_the_less(self):
        # Zero Trinkets drawn on turns 4 and 5; T3 Vivi. Torbran alone
        # ({1}{R}{R}{R}, T4): each ping 1 + 2 = 3. Ojer (T4, first by name)
        # and Torbran (T5): the T4 Trinket is Ojer's 4, the T5 one under both
        # max(1 + 2, 4) = 4, not max(1, 4) + 2 = 6.
        library = ["Probe Huge"] * 10 + ["Zero Trinket", "Zero Trinket", "Probe Huge", "Probe Huge",
                                         "Probe Huge"]
        cases = {"Torbran": (["Torbran, Thane of Red Fell", "Probe Huge"], [0, 0, 0, 3, 6, 6, 6, 6, 6, 6]),
                 "Torbran and Ojer": (["Torbran, Thane of Red Fell", "Ojer Axonil, Deepest Might // Temple of Power"],
                                      [0, 0, 0, 4, 8, 8, 8, 8, 8, 8])}
        for label, (cards, expected) in cases.items():
            with self.subTest(label):
                run = self._run(["Command Tower"] * 5 + cards, list(library))
                self.assertEqual(run["E"], expected)

    def test_b_ping_damage_under_torbran_ojer_and_both(self):
        # A red source's 1, 2 and 4 damage to an opponent; a blue one is
        # unchanged.
        torbran, ojer = "Torbran, Thane of Red Fell", "Ojer Axonil, Deepest Might // Temple of Power"
        boards = {"none": Counter(), "Torbran": Counter([torbran]), "Ojer": Counter([ojer]),
                  "both": Counter([torbran, ojer])}
        got = {label: [exporter.ping_damage(PING_ENGINE, damage, True, board) for damage in (1, 2, 4)]
               for label, board in boards.items()}
        got["both, blue source"] = [exporter.ping_damage(PING_ENGINE, damage, False, boards["both"])
                                    for damage in (1, 2, 4)]
        self.assertEqual(got, {"none": [1, 2, 4], "Torbran": [3, 4, 6], "Ojer": [4, 4, 4],
                               "both": [4, 4, 6], "both, blue source": [1, 2, 4]})

    def test_c_pingers_deal_their_damage_with_the_doublers(self):
        # Mountains only, so Vivi ({1}{U}{R}) is never cast: the pingers alone.
        # T2 Coruscation Mage, T3 Guttersnipe, T4 Fiery Inscription (an
        # enchantment: the Mage's 1) and Probe Instant (Mage 1 + Guttersnipe 2
        # + Inscription 2): E 6. T5 a Zero Trinket: the Mage's 1. T6 Harmonic
        # Prodigy. T7 Probe Instant: the Mage (a Wizard) and Guttersnipe (a
        # Shaman) trigger twice, the Inscription (no creature type) once:
        # 2 + 4 + 2 = 8, E 15.
        library = ["Probe Huge"] * 10 + ["Probe Instant", "Harmonic Prodigy", "Zero Trinket",
                                         "Probe Instant", "Fiery Inscription", "Probe Huge", "Probe Huge"]
        run = self._run(["Mountain"] * 5 + ["Guttersnipe", "Coruscation Mage"], library)
        self.assertEqual(run["E"], [0, 0, 0, 6, 7, 7, 15, 15, 15, 15])
        # With Ojer Axonil (T4, four Mountains) the Mage's 1 is 4: the T5
        # Trinket deals 4.
        library = ["Probe Huge"] * 10 + ["Zero Trinket", "Probe Huge", "Probe Huge", "Probe Huge",
                                         "Probe Huge"]
        run = self._run(["Mountain"] * 5 + ["Coruscation Mage", "Ojer Axonil, Deepest Might // Temple of Power"],
                        library)
        self.assertEqual(run["E"], [0, 0, 0, 0, 4, 4, 4, 4, 4, 4])

    def test_d_one_target_damage_counts_a_third_toward_e_and_in_full_toward_damage(self):
        # Hand: six Command Towers and Niv-Mizzet, Parun ({U}{U}{U}{R}{R}{R});
        # a 17-card library: Huges, Probe Instant drawn on turn 7. T3 Vivi, T6
        # Niv. T7 Probe Instant: Vivi's trigger deals 1 to each opponent (E 1,
        # damage 1); Niv draws a card and pings one target for 1 (E 1/3,
        # damage 1). Cumulative damage: Vivi's combat 3 a turn from turn 4,
        # Niv's 6 + 1 (Flying) from turn 7: 3, 6, 9, then 9 + 2 + 10 = 21, 31,
        # 41, 51. E never reaches 40 (tableKill 0) although cumulative damage
        # does on turn 9. Library at each land choice: 16 down to 10 on turn
        # 7, Niv's card 9, then 8, 7, 6.
        library = ["Probe Huge"] * 10 + ["Probe Instant"] + ["Probe Huge"] * 6
        run = self._run(["Command Tower"] * 6 + ["Niv-Mizzet, Parun"], library)
        self.assertEqual(
            (run["E"], run["damage"], run["kill"], run["library"]),
            ([0, 0, 0, 0, 0, 0, 1.3333, 1.3333, 1.3333, 1.3333],
             [0, 0, 0, 3, 6, 9, 21, 31, 41, 51], [0] * 10,
             [16, 15, 14, 13, 12, 11, 10, 8, 7, 6, 6]))

    def test_e_curiosity_waits_for_the_commander_and_draws_three_until_ten_are_left(self):
        # Hand: four Command Towers, Curiosity ({U}) and two Huges; a Zero
        # Trinket drawn on turn 4. Curiosity is not cast before Vivi (T3): on
        # T4 it is cast first (its own cast triggers Vivi, E 1), then the
        # Trinket (E 2) draws 3. Library at each land choice: 34 cards, one a
        # turn, 30 on turn 4, then 26 ... 21. With 16 cards the draws stop at
        # 10: two cards on turn 4 (12 -> 10).
        cases = {
            "34 cards": (["Probe Huge"] * 30, [33, 32, 31, 30, 26, 25, 24, 23, 22, 21, 21]),
            "16 cards": (["Probe Huge"] * 12, [15, 14, 13, 12, 9, 8, 7, 6, 5, 4, 4]),
        }
        for label, (bottom, sizes) in cases.items():
            with self.subTest(label):
                library = bottom + ["Zero Trinket", "Probe Huge", "Probe Huge", "Probe Huge"]
                run = self._run(["Command Tower"] * 4 + ["Curiosity", "Probe Huge", "Probe Huge"], library)
                self.assertEqual((run["E"], run["library"], run["casts"][4]),
                                 ([0, 0, 0, 2, 2, 2, 2, 2, 2, 2], sizes, ["Curiosity", "Zero Trinket"]))

    def test_e_tandem_lookout_pairs_with_the_commander(self):
        # Hand: five Command Towers, Tandem Lookout and a Huge; a Zero Trinket
        # drawn on turn 4. T3 Vivi, T4 the Lookout, then the Trinket: paired,
        # Vivi's trigger draws 3 (30 -> 27).
        library = ["Probe Huge"] * 30 + ["Zero Trinket", "Probe Huge", "Probe Huge", "Probe Huge"]
        run = self._run(["Command Tower"] * 5 + ["Tandem Lookout", "Probe Huge"], library)
        self.assertEqual((run["E"], run["library"]),
                         ([0, 0, 0, 1, 1, 1, 1, 1, 1, 1], [33, 32, 31, 30, 26, 25, 24, 23, 22, 21, 21]))


    def test_e_archmage_emeritus_draws_per_instant_with_the_doublers(self):
        # Hand: five Command Towers, Archmage Emeritus ({2}{U}{U}) and
        # Harmonic Prodigy; Probe Instant drawn on turn 6. T2 Prodigy, T3
        # Vivi, T4 Archmage. T6 the instant: Vivi triggers twice (E 2) and
        # Archmage (a Wizard) draws twice (30 -> 28).
        library = ["Probe Huge"] * 30 + ["Probe Instant"] + ["Probe Huge"] * 5
        run = self._run(["Command Tower"] * 5 + ["Archmage Emeritus", "Harmonic Prodigy"], library)
        self.assertEqual((run["E"], run["library"]),
                         ([0, 0, 0, 0, 0, 2, 2, 2, 2, 2], [35, 34, 33, 32, 31, 30, 27, 26, 25, 24, 24]))

    def test_f_chandras_ignition_is_cast_only_when_e_reaches_40(self):
        # Hand: five Command Towers, Chandra's Ignition ({3}{R}{R}) and Probe
        # Six Draw ({6}); four Huges, then Probe Cantrips ({0} instants, "Draw
        # a card."), the first drawn on turn 5. T3 Vivi. T5: the cantrips
        # chain, each a trigger.
        # 25 cantrips: Ignition is tried before each one; after the 19th it
        # triggers once (20 counters) and deals 20: 19 + 1 + 20 = 40, so it
        # is cast then. The other six cantrips: E 46 (26 counters); Vivi's 26
        # mana pays Six Draw (E 47) and one of the four Huges ({20}) drawn on
        # turns 1-4 (E 48); one Huge a turn after: E 49, 50, 51. tableKill
        # from turn 5.
        # 9 cantrips: E 9; Ignition would reach 9 + 1 + 10 = 20 and stays in
        # the hand; Vivi's 9 mana pays Six Draw (cast after Ignition in the
        # order): E 10, and Ignition never comes (10 + 1 + 11 = 22); the
        # Huges never (5 + 10 mana).
        hand = ["Command Tower"] * 5 + ["Chandra's Ignition", "Probe Six Draw"]
        run = self._run(list(hand), ["Probe Cantrip"] * 25 + ["Probe Huge"] * 4)
        self.assertEqual((run["E"], run["kill"], run["casts"][5]),
                         ([0, 0, 0, 0, 48, 49, 50, 51, 51, 51], [0, 0, 0, 0, 1, 1, 1, 1, 1, 1],
                          ["Probe Cantrip"] * 19 + ["Chandra's Ignition"] + ["Probe Cantrip"] * 6
                          + ["Probe Six Draw", "Probe Huge"]))
        run = self._run(list(hand), ["Probe Cantrip"] * 9 + ["Probe Huge"] * 4)
        self.assertEqual((run["E"], run["kill"], run["casts"][5]),
                         ([0, 0, 0, 0, 10, 10, 10, 10, 10, 10], [0] * 10,
                          ["Probe Cantrip"] * 9 + ["Probe Six Draw"]))

    def test_f_a_winning_finisher_goes_before_a_higher_priority_cast(self):
        # Hand: five Command Towers, Chandra's Ignition and Probe Big Threat
        # (a {25} creature: a threat, cast ahead of sorceries); three Probe
        # Unpayables ({99}), then 25 Probe Cantrips from turn 4. T3 Vivi. T4:
        # four towers; the chain makes E 25 (25 counters); nothing is payable,
        # so Vivi adds 25: 29 mana, enough for the Threat or Ignition, not
        # both. Ignition wins (25 + 1 + 26 = 52) and goes first: tableKill on
        # turn 4; the Threat comes on turn 5 (5 towers + 26). Cast in its
        # priority order the Threat takes the 29 and Ignition waits for turn 5.
        run = self._run(["Command Tower"] * 5 + ["Chandra's Ignition", "Probe Big Threat"],
                        ["Probe Cantrip"] * 25 + ["Probe Unpayable"] * 3)
        self.assertEqual((run["E"], run["kill"], run["casts"][4][-1], run["casts"][5]),
                         ([0, 0, 0, 52, 52, 52, 52, 52, 52, 52], [0, 0, 0, 1, 1, 1, 1, 1, 1, 1],
                          "Chandra's Ignition", ["Probe Big Threat"]))

    def test_f_crackle_with_power_takes_its_x_from_the_commanders_mana(self):
        # Hand: five Command Towers, Crackle with Power ({X}{X}{X}{R}{R}) and a
        # Huge; 20 Probe Cantrips from turn 5. T5: E 20 after the chain; the
        # towers pay X = 1 (5 x 1 x 1 / 3 toward E: 22.7, not cast); Vivi's 20
        # mana makes 25: X = 7, 5 x 7 = 35 to each opponent: E 20 + 1 + 35 =
        # 56. Cumulative damage on turn 5: 3 (turn 4's combat) + 20 + 1 + 35
        # + 3.
        run = self._run(["Command Tower"] * 5 + ["Crackle with Power", "Probe Huge"],
                        ["Probe Cantrip"] * 20 + ["Probe Huge"] * 4)
        self.assertEqual((run["E"][4], run["damage"][4], run["casts"][5][-1]), (56, 62, "Crackle with Power"))

    def test_f_crackle_below_x_3_hits_x_targets(self):
        # 5X to each of X targets, E in thirds of a point: at X = 1, 5 to one
        # opponent is 5 thirds (5 / 3) toward E and 5 toward cumulative
        # damage; at X = 2, 10 to two opponents is 20 thirds and 10; at X =
        # 3, 15 to each opponent is 45 thirds (15) and 15.
        profiles = {"Crackle with Power": {"colors": frozenset({"R"})}}
        self.assertEqual(
            [exporter.ping_finisher_damage(
                PING_ENGINE, "Crackle with Power", profiles, "Vivi Ornitier", 0, x, Counter())
             for x in (1, 2, 3)],
            [(5, 5), (20, 10), (45, 15)])

    def test_g_spark_double_is_a_second_commander(self):
        # Hand: five Islands, Spark Double ({3}{U}) and a Huge; a Mountain
        # drawn on turn 5 and a Zero Trinket on turn 7. T4: four Islands pay
        # Spark Double, but it waits for Vivi (T5, with the Mountain). T6:
        # Spark Double enters as a copy with 1 counter and adds 1 mana. T7:
        # the Trinket triggers both (E 2; Vivi 1 counter, the copy 2); each
        # adds its own mana: 6 lands + 2 + 1.
        library = ["Probe Huge"] * 10 + ["Zero Trinket", "Probe Huge", "Mountain"] + ["Probe Huge"] * 4
        run = self._run(["Island"] * 5 + ["Spark Double", "Probe Huge"], library)
        self.assertEqual(
            (run["E"], run["mana"], run["casts"]),
            ([0, 0, 0, 0, 0, 0, 2, 2, 2, 2], [1, 2, 3, 4, 5, 7, 9, 9, 9, 9],
             {5: ["Vivi Ornitier"], 6: ["Spark Double"], 7: ["Zero Trinket"]}))

    def test_f_the_preview_counts_niv_mizzets_pings_on_the_finishers_own_draws(self):
        # The game starts with Vivi at 10 counters and E at 25 (75 thirds).
        # Hand: four Command Towers, Niv-Mizzet, Parun, Curiosity and a Huge;
        # draws: Huges on turns 1-3, Chandra's Ignition on turn 4, Huges under
        # it. T3: Vivi (3 towers); its 10 mana pays Niv-Mizzet ({U}{U}{U}{R}{R}
        # {R}) and Curiosity ({U}; a noncreature spell: 11 counters, E 26, no
        # draw: Curiosity is not on Vivi yet). T4: 4 towers cannot pay Ignition
        # ({3}{R}{R}); Vivi's 11 can. Its cast: 1 trigger (E + 1, 12 counters),
        # Curiosity draws 3, Niv-Mizzet draws 1 (a sorcery), 4 cards: 4 pings
        # of 1 to one target, 4 / 3 toward E; then Ignition, Vivi's power 12
        # to each opponent: 26 + 1 + 4/3 + 12 = 40 1/3. Without the 4 / 3 the
        # preview reads 39 and holds it.
        library = ["Probe Huge"] * 20 + ["Chandra's Ignition", "Probe Huge", "Probe Huge", "Probe Huge"]
        hand = ["Command Tower"] * 4 + ["Niv-Mizzet, Parun", "Curiosity", "Probe Huge"]
        original = exporter.new_ping_state
        with patch.object(exporter, "new_ping_state", lambda: dict(original(), counters=10, tableThirds=75)):
            run = self._run(hand, library)
        self.assertEqual((run["E"], run["kill"], run["casts"][4]),
                         ([25, 25, 26, 40.3333, 40.3333, 40.3333, 40.3333, 40.3333, 40.3333, 40.3333],
                          [0, 0, 0, 1, 1, 1, 1, 1, 1, 1], ["Chandra's Ignition"]))

    def test_f_a_reserved_crackle_is_tried_as_a_finisher_until_e_reaches_40(self):
        # Crackle with Power ({X}{X}{X}{R}{R}) is named in a combo line (with
        # Probe Unpayable, {99}, so the line never holds mana): a reserved piece
        # with {X}, never cast as filler, but still tried as a finisher. Vivi
        # starts at 10 counters; hand: three Command Towers, Crackle, Probe
        # Unpayable and two Huges. T3: the towers pay Vivi; its 10 pay Crackle
        # at X = 2 (5X = 10 to each of two targets, 20 thirds) and its own
        # trigger (1 to each opponent, 3 thirds): 23 thirds. T4 on: 3 towers +
        # Vivi's 10 = 13, X = 3 (15 to each opponent, 45 thirds) + 3: 48.
        #   E from 20 (60 thirds): 83, then 108 every turn, never 120: held.
        #   E from 25 (75 thirds): 98 on T3 (held), 123 on T4: cast, E 41.
        #   E from 40 (120 thirds): the table is already dead: never cast.
        line = ["Crackle with Power", "Probe Unpayable"]
        hand = ["Command Tower"] * 3 + line + ["Probe Huge", "Probe Huge"]
        library = ["Probe Huge"] * 20
        deck = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(hand + library)],
                "winConditions": [{"title": "Probe line", "kind": "combo", "pieces": line, "cards": line,
                                   "description": "A made-up line."}]}
        original = exporter.new_ping_state
        results = {}
        for start in (60, 75, 120):
            with patch.object(exporter, "new_ping_state",
                              lambda start=start: dict(original(), counters=10, tableThirds=start)):
                run = self._run(list(hand), list(library), deck=deck)
            results[start] = ([turn for turn, names in sorted(run["casts"].items()) if "Crackle with Power" in names],
                              run["E"])
        self.assertEqual(results, {
            60: ([], [20] * 10),
            75: ([4], [25, 25, 25, 41, 41, 41, 41, 41, 41, 41]),
            120: ([], [40] * 10),
        })

    def test_f_a_finisher_that_brings_e_to_40_is_paid_without_the_combo_holds(self):
        # The game above, with a combo line in the hand: Probe Six Draw ({6}),
        # Probe UURR and Probe Three ({3}), cast from the hand for 13. T4's
        # pool is 4 towers + Vivi's 11 = 15, so the line is payable and the
        # pool holds 13 for it: Chandra's Ignition ({3}{R}{R}) would leave 10.
        # It is paid anyway, since it brings E to 40 1/3 (the kill); the line
        # is then short of mana until T5 (4 towers + Vivi's 12 = 16).
        library = ["Probe Huge"] * 20 + ["Chandra's Ignition", "Probe Huge", "Probe Huge", "Probe Huge"]
        line = ["Probe Six Draw", "Probe UURR", "Probe Three"]
        hand = ["Command Tower"] * 4 + ["Niv-Mizzet, Parun", "Curiosity"] + line
        deck = {"decklist": [{"name": name, **FIXTURE_ROLE} for name in dict.fromkeys(hand + library)],
                "winConditions": [{"title": "Probe line", "kind": "combo", "pieces": line, "cards": line,
                                   "description": "A made-up line."}]}
        original = exporter.new_ping_state
        with patch.object(exporter, "new_ping_state", lambda: dict(original(), counters=10, tableThirds=75)):
            run = self._run(hand, library, deck=deck)
        self.assertEqual((run["kill"], run["comboLethal"], run["casts"].get(4)),
                         ([0, 0, 0, 1, 1, 1, 1, 1, 1, 1], [0, 0, 0, 0, 1, 1, 1, 1, 1, 1], ["Chandra's Ignition"]))


class PingEngineTableGuardTests(unittest.TestCase):
    """COMMANDER_PING_ENGINE against each configured deck as it stands (live
    data/commanders/{id}/deck.json and data/card-metadata.json: chain-ignition
    since 2026-11-30; every configured id must have its deck file) and
    against a fixture deck with PING_ENGINE, so the check also runs on
    cards no live deck holds. A deck card (the commander
    included) whose front-face oracle text deals damage to each opponent on
    a cast trigger, draws when a creature deals damage to an opponent, draws
    a card when a spell is cast ("Whenever you cast ..." or "Whenever a player
    casts ..." with "draw a card" later on the line), makes a triggered
    ability trigger an additional time, or raises the damage a source you
    control deals, must be credited by the config or listed in its
    exclusions. Also reported: a listed card not in the deck, a card both
    credited and excluded, and a credited non-land card the goldfish never
    casts (held back as interaction: a finisher tagged removal; a finisher
    reserved as a combo-line piece is still tried, ping_finisher_tried). Text
    on an adventure or back face (Lindblum's Mage Siege) is not read: such a
    card passes only through its exclusion."""

    TEXT = (
        re.compile(r"\bwhenever you cast\b[^.\n]*\bdeals? (?:\d+|x) damage to each opponent", re.IGNORECASE),
        re.compile(r"\bdeals? (?:combat )?damage to an opponent, (?:you may )?draw\b", re.IGNORECASE),
        re.compile(r"\bwhenever (?:you cast|a player casts)\b[^\n]*\bdraws? a card\b", re.IGNORECASE),
        re.compile(r"\btriggers? an additional time\b", re.IGNORECASE),
        re.compile(r"\bsources? you control would deal\b", re.IGNORECASE),
    )

    @staticmethod
    def credited(config: dict, commander: str) -> set:
        return ({commander} | config["copyNames"] | set(config["typeDoublers"]) | set(config["equipDoublers"])
                | config["instantSorceryDoublers"] | set(config["damageFloors"]) | set(config["pingers"])
                | set(config["damageAdders"]) | config["attachedDrawNames"] | config["pairedDrawNames"]
                | set(config["spellDrawers"]) | {config["drawPingName"]} | set(config["finishers"])) - {None, ""}

    @classmethod
    def problems(cls, deck: dict, metadata: dict, config: dict, deck_id: str) -> tuple:
        commander = deck["commander"]
        in_deck = {commander} | {card["name"] for card in deck["decklist"]}
        credited = cls.credited(config, commander)
        excluded = {name for _, names in config["excluded"] for name in names}
        matched = {name for name in in_deck
                   if any(pattern.search(metadata[name].get("oracle_text", "")) for pattern in cls.TEXT)}
        decklist = [card["name"] for card in deck["decklist"] for _ in range(card.get("quantity", 1))]
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {deck_id: config}):
            context = exporter.build_goldfish_context(decklist, deck, metadata, commander,
                                                      metadata[commander]["colors"], deck_id)
        profiles = context["profiles"]
        return (sorted(matched - credited - excluded),
                sorted((credited | excluded) - in_deck),
                sorted(credited & excluded),
                sorted(name for name in (credited & in_deck) - {commander}
                       if not profiles[name]["isLand"]
                       and exporter.goldfish_never_casts(name, profiles[name], context)
                       and not exporter.ping_finisher_tried(name, profiles[name], context)))

    FIXTURE_DECK = {
        "commander": "Vivi Ornitier",
        "decklist": ([{"name": name, **FIXTURE_ROLE} for name in sorted(PING_CARDS)
                      if name != "Vivi Ornitier" and not name.startswith("Probe")
                      and name != "Lindblum, Industrial Regency // Mage Siege"]
                     + [{"name": "Lindblum, Industrial Regency // Mage Siege"}, {"name": "Island", "quantity": 40}]),
    }

    def fixture_problems(self, config=None, deck=None):
        metadata = {**CARDS, **PING_CARDS, "Anthropological Mission": REDUCER_CARDS["Anthropological Mission"]}
        return self.problems(deck or self.FIXTURE_DECK, metadata, config or PING_ENGINE, "synthetic-ping")

    def test_every_ping_card_of_a_configured_deck_is_credited_or_excluded(self):
        root = Path(__file__).resolve().parent.parent
        metadata = json.loads(Path(exporter.METADATA_FILE).read_text())
        for deck_id, config in exporter.COMMANDER_PING_ENGINE.items():
            path = root / "data" / "commanders" / deck_id / "deck.json"
            with self.subTest(deck=deck_id):
                # A configured deck id without its deck file is a stale entry,
                # not a deck the guard may skip.
                self.assertTrue(path.exists(), f"{deck_id}: no {path}")
                self.assertEqual(self.problems(json.loads(path.read_text()), metadata, config, deck_id),
                                 ([], [], [], []))
        self.assertEqual(self.fixture_problems(), ([], [], [], []))

    def test_the_guard_names_each_kind_of_problem(self):
        pingers = {name: entry for name, entry in PING_ENGINE["pingers"].items() if name != "Guttersnipe"}
        deck = dict(self.FIXTURE_DECK, decklist=[
            dict(card, primary_role="removal-board") if card["name"] == "Chandra's Ignition" else card
            for card in self.FIXTURE_DECK["decklist"]])
        # Anthropological Mission ("Whenever you cast a noncreature spell, put
        # a quest counter on this enchantment. Draw a card. ...") in the deck,
        # not credited in spellDrawers.
        with_mission = dict(self.FIXTURE_DECK, decklist=self.FIXTURE_DECK["decklist"] + [
            {"name": "Anthropological Mission", "primary_role": "card-draw"}])
        cases = {
            "an uncredited draw on cast": (None, with_mission, (["Anthropological Mission"], [], [], [])),
            "an uncredited pinger": (dict(PING_ENGINE, pingers=pingers), None, (["Guttersnipe"], [], [], [])),
            "an uncredited doubler": (dict(PING_ENGINE, typeDoublers={}), None,
                                      (["Harmonic Prodigy"], [], [], [])),
            "an uncredited draw on damage": (dict(PING_ENGINE, pairedDrawNames=set()), None,
                                             (["Tandem Lookout"], [], [], [])),
            "an unlisted damage raiser": (dict(PING_ENGINE, excluded=PING_ENGINE["excluded"][1:]), None,
                                          (["Artist's Talent"], [], [], [])),
            "a card not in the deck": (dict(PING_ENGINE, damageFloors={"Fiery Emancipation": 3,
                                                                       **PING_ENGINE["damageFloors"]}),
                                       None, ([], ["Fiery Emancipation"], [], [])),
            "credited and excluded": (dict(PING_ENGINE, excluded=PING_ENGINE["excluded"]
                                           + (("a reason", ("Guttersnipe",)),)), None,
                                      ([], [], ["Guttersnipe"], [])),
            "a finisher held back": (None, deck, ([], [], [], ["Chandra's Ignition"])),
        }
        for label, (config, case_deck, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.fixture_problems(config, case_deck), expected)


class PingEngineMethodologyTests(unittest.TestCase):
    """The ping engine's goldfish section (rules D, J): its paragraph, the X
    paragraph's damage wording and the tableKill key are emitted for a deck
    with the engine only. The deck holds Probe Instant as a counterspell (held
    back as interaction) and Probe Cantrip as a utility card (cast)."""

    def _section(self, deck_id):
        decklist = (["Crackle with Power", "Curiosity", "Spark Double", "Probe Instant", "Probe Cantrip"]
                    + ["Command Tower"] * 94)
        deck_data = {"decklist": [{"name": "Probe Instant", "primary_role": "counterspell"},
                                  {"name": "Probe Cantrip", "primary_role": "utility"}]}
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {"synthetic-ping": PING_ENGINE}), \
                patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data=deck_data, metadata={**CARDS, **PING_CARDS},
                commander_name="Vivi Ornitier", commander_colors=["U", "R"], deck_id=deck_id)
        return goldfish

    SENTENCES = (
        " Commander ping engine modeled (decisions A to J of 2026-11-27); every rule is a floor.",
        "Mana: once per own turn Vivi Ornitier adds mana equal to its power, counted as its +1/+1 counters "
        "(no until-end-of-turn pumps), in any combination of {U} and/or {R}, from the turn it is cast;",
        "triggers it once, plus one for each Harmonic Prodigy on the battlefield when the source is a "
        "Shaman or Wizard, plus one for Wizard's Staff attached to the commander (its equip, 1 generic, paid "
        "once, the first time both are out and the turn's mana pays it keeping the holds), plus for an "
        "instant or sorcery one for each Veyran, Voice of Duality on the battlefield; each trigger puts a "
        "+1/+1 counter on it and deals 1 damage to each opponent.",
        "While Torbran, Thane of Red Fell is on the battlefield a red source's damage to an opponent is that "
        "much plus 2. While Ojer Axonil, Deepest Might // Temple of Power is on the battlefield a red source's "
        "damage to an opponent is at least 4. With both, the damaged opponent orders the replacements and "
        "takes the less: the larger of the damage plus the addition and the floor.",
        "Other pingers, with the same doublers but no Equipment: Coruscation Mage 1 to each opponent per "
        "noncreature spell (Wizard); Fiery Inscription 2 to each opponent per instant or sorcery; "
        "Guttersnipe 2 to each opponent per instant or sorcery (Shaman).",
        "damage to one target one third, combat damage not at all",
        "Draws: Curiosity, Ophidian Eye are cast only while the commander is on the battlefield and counted "
        "attached to it, and Tandem Lookout is paired with it while both are out; each draws 3 cards "
        "(one per opponent) per commander trigger, not while the library holds 10 cards or fewer.",
        "Archmage Emeritus, Niv-Mizzet, Parun draw one card per instant or sorcery cast, with the doublers.",
        "Niv-Mizzet, Parun deals 1 damage to one target per card these rules draw",
        "Finishers, tried before every other castable spell and cast only on a turn where their damage, "
        "with their own cast's triggers (their draws and the pings on those draws included), brings E to 40, "
        "never once E has reached 40, paid without keeping mana back for a combo line or a held activation, "
        "else left in the hand while the next spell is tried (X by the X rule): "
        "Chandra's Ignition (the commander's power after its own cast's triggers, to each opponent; only "
        "while the commander is on the battlefield); Crackle with Power (5X to each opponent at X 3 or more, "
        "else 5X to each of X targets, 5X·X/3 toward E).",
        "Copies: Spark Double, cast only while the commander is on the battlefield, enters as a copy of it",
        "Floor: the noncreature cards the goldfish never casts from the hand (held back as interaction, and "
        "in a deck with a combo line the reserved tutor and recursion cards and the line pieces kept in the "
        "hand; cards played as lands are left out) trigger nothing: Probe Instant. Not credited: Artist's Talent (its levels are not modelled: level 2's cost reduction and level 3's 2 "
        "extra damage); Lindblum, Industrial Regency // Mage Siege (its Mage Siege adventure",
        "Not modeled: prowess and other until-end-of-turn pumps; draws from the commander's combat damage.",
    )

    def test_the_paragraph_and_keys_come_only_with_the_engine(self):
        ping, other = self._section("synthetic-ping"), self._section("synthetic-other")
        self.assertEqual(
            ([sentence in ping["methodology"] for sentence in self.SENTENCES],
             "Commander ping engine" in other["methodology"],
             "the X damage finishers deal their damage at the X paid" in ping["methodology"],
             "Every other X effect (tokens, life loss, tutoring" in ping["methodology"],
             "Every other X effect (tokens, life loss, damage, tutoring" in other["methodology"],
             sorted(set(ping["byTurn"]["5"]) - set(other["byTurn"]["5"])), "tableKill" in ping["speed"],
             "tableKill" in other["speed"]),
            ([True] * len(self.SENTENCES), False, True, True, True, ["tableKill"], True, False))


    def test_the_draws_sentence_reads_with_paired_cards_only(self):
        # A config with Tandem Lookout and no Aura: the sentence names the
        # paired card alone, with no empty list before it.
        decklist = ["Tandem Lookout", "Probe Cantrip"] + ["Command Tower"] * 97
        config = dict(PING_ENGINE, attachedDrawNames=set())
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {"synthetic-ping": config}):
            context = exporter.build_goldfish_context(decklist, {"decklist": []}, {**CARDS, **PING_CARDS},
                                                      "Vivi Ornitier", ["U", "R"], "synthetic-ping")
        text = exporter.ping_engine_methodology(config, context, decklist)
        self.assertIn(" Draws: Tandem Lookout is paired with it while both are out; each draws 3 cards (one per "
                      "opponent) per commander trigger, not while the library holds 10 cards or fewer.", text)

    def test_the_live_section_names_crackle_an_x_spell_and_the_engines_damage(self):
        # chain-ignition's goldfish section (16 games): Crackle with Power is
        # reserved as a combo-line piece but still tried as a finisher, so it
        # is one of the deck's X spells (the X paragraph and its damage
        # clause); the lethal proxy and the counter sentence say the engine's
        # noncombat damage and the commander's counters are modeled here.
        root = Path(__file__).resolve().parent.parent
        deck = json.loads((root / "data" / "commanders" / "chain-ignition" / "deck.json").read_text())
        decklist = [card["name"] for card in deck["decklist"] for _ in range(card.get("quantity", 1))]
        with patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
            goldfish, _ = exporter.compute_goldfish_section(
                decklist=decklist, deck_data=deck, metadata=FLEET_METADATA, commander_name=deck["commander"],
                commander_colors=["U", "R"], deck_id="chain-ignition")
        text = goldfish["methodology"]
        self.assertEqual(
            ["X spells modeled" in text,
             "the X damage finishers deal their damage at the X paid" in text,
             "the commander ping engine also adds its noncombat damage to the cumulative total" in text,
             "+1/+1 counter growth is not modeled (except the commander's own counters under the commander "
             "ping engine, below)" in text],
            [True, True, True, True])

    def test_the_live_paragraph(self):
        # chain-ignition as it stands: tableKill is the average damage per
        # opponent, never "every opponent dead"; the floor list names
        # noncreature cards only (Spellseeker and Trinket Mage, creature
        # tutors the combo check reserves, trigger nothing anyway), and
        # Crackle with Power, a piece of the Quicksilver Elemental line, is
        # named as a finisher, not as a card never cast.
        root = Path(__file__).resolve().parent.parent
        deck = json.loads((root / "data" / "commanders" / "chain-ignition" / "deck.json").read_text())
        decklist = [card["name"] for card in deck["decklist"] for _ in range(card.get("quantity", 1))]
        context = exporter.build_goldfish_context(decklist, deck, FLEET_METADATA, deck["commander"], ["U", "R"],
                                                  "chain-ignition")
        text = exporter.ping_engine_methodology(exporter.COMMANDER_PING_ENGINE["chain-ignition"], context,
                                                decklist)
        floor = text.split(" Floor: ")[1].split(" trigger nothing: ")[1].split(". ")[0].split(", ")
        self.assertEqual(
            ("every opponent dead" in text, "average damage per opponent from pings and burn" in text,
             [name for name in floor if "Creature" in FLEET_METADATA[name]["type_line"].split(" // ")[0]],
             "Crackle with Power" in floor, "Dramatic Reversal" in floor,
             " Crackle with Power, a combo-line piece kept in the hand, is cast only as a finisher." in text),
            (False, True, [], False, True, True))


class PingEngineThirdsTests(unittest.TestCase):
    """E is kept exactly, in thirds of a point (rule D): one-target damage
    adds a third a point, and E reaches 40 at exactly 120 thirds. Each cast
    here is an instant with s Niv-Mizzets on the battlefield (the commander
    not out): each draws a card for it and pings for every card drawn, so the
    cast adds s * s one-target damage, s * s thirds. The sequence below adds
    120 thirds, E exactly 40; added as floats, s * s / 3 at a time, it sums
    to 39.999999999999986, under 40."""

    SEQUENCE = [1, 1, 2, 3, 1, 1, 3, 2, 1, 1, 3, 3, 3, 1, 1, 1, 3, 1, 1, 1, 1, 2, 1, 2, 3, 3, 3, 3]

    def test_e_reaches_40_exactly(self):
        decklist = ["Niv-Mizzet, Parun", "Probe Instant"] + ["Command Tower"] * 97
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {"synthetic-ping": PING_ENGINE}):
            profiles = exporter.build_goldfish_context(decklist, {"decklist": []}, {**CARDS, **PING_CARDS},
                                                       "Vivi Ornitier", ["U", "R"], "synthetic-ping")["profiles"]
        state = exporter.new_ping_state()
        library = ["Probe Huge"] * 200
        for s in self.SEQUENCE:
            exporter.ping_on_cast(PING_ENGINE, state, profiles["Probe Instant"],
                                  [{"name": "Niv-Mizzet, Parun"}] * s, profiles, "Vivi Ornitier", False, [],
                                  library)
        row = exporter.metrics_from_board(10, [], {}, "Vivi Ornitier", False, 0.0, 6, False,
                                          table_thirds=state["tableThirds"])
        self.assertEqual((sum(s * s for s in self.SEQUENCE), row["tableDamage"], row["tableKill"]),
                         (120, 40.0, 1))


class PingEngineLiveConfigTests(unittest.TestCase):
    """COMMANDER_PING_ENGINE["chain-ignition"] against its cards' text, with
    the expected values written from that text (data/card-metadata.json), so
    a wrong live value fails: Vivi Ornitier 1 to each opponent a trigger and
    mana in {U} and/or {R}; Coruscation Mage 1 on a noncreature spell;
    Longshot, Rebel Bowman 2 on a noncreature spell (a Human Rebel Ally:
    Harmonic Prodigy does not double it); Fiery Inscription 2 on an instant
    or sorcery; Curiosity,
    Ophidian Eye and Tandem Lookout one card per opponent hit, 3 a trigger;
    Ojer Axonil's floor its power, 4; Torbran plus 2; Harmonic Prodigy doubles
    Shamans and other Wizards, Wizard's Staff the equipped creature, Veyran an
    instant's or sorcery's triggers; Chandra's Ignition the commander's power
    to each opponent, Crackle with Power 5X to each of up to X targets.
    Excluded: Artist's Talent, whose level-1 rummage ("Whenever you cast a
    noncreature spell, you may discard a card. If you do, draw a card.") and
    levels 2 and 3 are not modelled."""

    CONFIG = exporter.COMMANDER_PING_ENGINE["chain-ignition"]

    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parent.parent
        deck = json.loads((root / "data" / "commanders" / "chain-ignition" / "deck.json").read_text())
        decklist = [card["name"] for card in deck["decklist"] for _ in range(card.get("quantity", 1))]
        cls.profiles = exporter.build_goldfish_context(decklist, deck, FLEET_METADATA, deck["commander"],
                                                       ["U", "R"], "chain-ignition")["profiles"]

    def test_the_values_are_the_cards(self):
        c = self.CONFIG
        self.assertEqual(
            {key: c[key] for key in ("commanderPing", "manaColours", "copyNames", "copyStartCounters",
                                     "typeDoublers", "equipDoublers", "instantSorceryDoublers", "damageAdders",
                                     "damageFloors", "pingers", "attachedDrawNames", "pairedDrawNames",
                                     "drawsPerTrigger", "spellDrawers", "drawPingName", "finishers",
                                     "finishersNeedCommander", "excluded")},
            {"commanderPing": 1, "manaColours": "UR", "copyNames": {"Spark Double"}, "copyStartCounters": 1,
             "typeDoublers": {"Harmonic Prodigy": frozenset({"Shaman", "Wizard"})},
             "equipDoublers": {"Wizard's Staff": {"generic": 1}},
             "instantSorceryDoublers": {"Veyran, Voice of Duality"},
             "damageAdders": {"Torbran, Thane of Red Fell": 2},
             "damageFloors": {"Ojer Axonil, Deepest Might // Temple of Power": 4},
             "pingers": {"Coruscation Mage": {"damage": 1, "spells": "noncreature", "types": frozenset({"Wizard"})},
                         "Longshot, Rebel Bowman": {"damage": 2, "spells": "noncreature", "types": frozenset()},
                         "Fiery Inscription": {"damage": 2, "spells": "instantSorcery", "types": frozenset()}},
             "attachedDrawNames": {"Curiosity", "Ophidian Eye"}, "pairedDrawNames": {"Tandem Lookout"},
             "drawsPerTrigger": 3,
             "spellDrawers": {
                 "Archmage Emeritus": {"types": frozenset({"Wizard"}), "spells": "instantSorcery", "noCardTriggers": 0},
                 "Niv-Mizzet, Parun": {"types": frozenset({"Wizard"}), "spells": "instantSorcery", "noCardTriggers": 0}},
             "drawPingName": "Niv-Mizzet, Parun",
             "finishers": {"Chandra's Ignition": "commanderPower", "Crackle with Power": "fiveXUpToX"},
             "finishersNeedCommander": {"Chandra's Ignition"},
             "excluded": (("its level-1 rummage (\"Whenever you cast a noncreature spell, you may discard a "
                           "card. If you do, draw a card.\") and its levels are not modelled: level 2's cost "
                           "reduction and level 3's 2 extra damage", ("Artist's Talent",)),)})

    def each_opponent(self, spell, board, equipped=()):
        state = dict(exporter.new_ping_state(), equipped=set(equipped))
        effect = exporter.ping_cast_effect(self.CONFIG, state, self.profiles[spell], Counter(board),
                                           self.profiles, "Vivi Ornitier", True, 99)
        return effect["eachOpponent"], effect["drawn"]

    def test_one_cast_on_the_live_values(self):
        # Damage to each opponent and cards drawn, per board. Pingers: Vivi,
        # Coruscation Mage, Longshot, Rebel Bowman, Fiery Inscription.
        pingers = ["Vivi Ornitier", "Coruscation Mage", "Longshot, Rebel Bowman", "Fiery Inscription"]
        cases = {
            # Brainstorm, an instant: Vivi 1, Mage 1, Longshot 2, Inscription 2.
            "instant": ("Brainstorm", pingers, (), (1 + 1 + 2 + 2, 0)),
            # Sol Ring, an artifact: Vivi 1, Mage 1, Longshot 2 (any noncreature
            # spell); Inscription waits for an instant or sorcery.
            "artifact": ("Sol Ring", pingers, (), (1 + 1 + 2, 0)),
            # Prodigy: Vivi and the Mage are Wizards, each twice; Longshot (a
            # Human Rebel Ally) and Inscription once.
            "Prodigy": ("Brainstorm", pingers + ["Harmonic Prodigy"], (), (2 + 2 + 2 + 2, 0)),
            # Veyran too: an instant's triggers once more each.
            "Prodigy, Veyran": ("Brainstorm", pingers + ["Harmonic Prodigy", "Veyran, Voice of Duality"], (),
                                (3 + 3 + 4 + 4, 0)),
            # Veyran on an artifact: nothing more.
            "Veyran, artifact": ("Sol Ring", pingers + ["Veyran, Voice of Duality"], (), (1 + 1 + 2, 0)),
            # Wizard's Staff on Vivi: Vivi's trigger twice, the others once.
            "Staff": ("Brainstorm", pingers + ["Wizard's Staff"], ("Wizard's Staff",), (2 + 1 + 2 + 2, 0)),
            # Ojer Axonil: every red ping at least 4 (all four are red).
            "Ojer": ("Brainstorm", pingers + ["Ojer Axonil, Deepest Might // Temple of Power"], (), (4 * 4, 0)),
            # Torbran: every red ping plus 2.
            "Torbran": ("Brainstorm", pingers + ["Torbran, Thane of Red Fell"], (), (3 + 3 + 4 + 4, 0)),
            # The three draw cards on Vivi: 3 each per trigger.
            "draws": ("Sol Ring", ["Vivi Ornitier", "Curiosity", "Ophidian Eye", "Tandem Lookout"], (), (1, 9)),
            # Niv-Mizzet and Archmage Emeritus: one each per instant (both Wizards).
            "spell drawers": ("Brainstorm", ["Vivi Ornitier", "Niv-Mizzet, Parun", "Archmage Emeritus"], (),
                              (1, 2)),
        }
        for label, (spell, board, equipped, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.each_opponent(spell, board, equipped), expected)

    def test_the_finishers(self):
        # Chandra's Ignition with Vivi at 7 counters: 7 to each opponent (21
        # thirds); Crackle with Power at X = 3: 15 to each opponent (45 thirds).
        self.assertEqual(
            [exporter.ping_finisher_damage(self.CONFIG, name, self.profiles, "Vivi Ornitier", 7, x, Counter())
             for name, x in (("Chandra's Ignition", 0), ("Crackle with Power", 3))],
            [(21, 7), (45, 15)])


# Spell cost reducers and draws on each noncreature cast (owner decisions of
# 2026-12-01). Card text: Geist of Saint Thalia and Anthropological Mission as
# Scryfall printed them on 2026-12-01; Longshot, Rebel Bowman and Sol Ring from
# the 2026-11-30 Scryfall mirror. The Probe cards are made up.
REDUCER_CARDS = {
    "Geist of Saint Thalia": {
        "type_line": "Legendary Creature — Spirit Cleric", "mana_cost": "{1}{U}", "cmc": 2.0,
        "oracle_text": "Flying\nNoncreature spells you cast cost {1} less to cast.",
        "colors": ["U"], "power": "1", "toughness": "2"},
    "Longshot, Rebel Bowman": {
        "type_line": "Legendary Creature — Human Rebel Ally", "mana_cost": "{3}{R}", "cmc": 4.0,
        "oracle_text": ("Reach (This creature can block creatures with flying.)\n"
                        "Noncreature spells you cast cost {1} less to cast.\n"
                        "Whenever you cast a noncreature spell, Longshot deals 2 damage to each opponent."),
        "colors": ["R"], "power": "3", "toughness": "3"},
    "Anthropological Mission": {
        "type_line": "Enchantment", "mana_cost": "{2}{U}", "cmc": 3.0,
        "oracle_text": ("Whenever you cast a noncreature spell, put a quest counter on this enchantment. Draw a "
                        "card. Then discard a card unless this enchantment has three or more quest counters on "
                        "it."),
        "colors": ["U"]},
    "Sol Ring": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "{T}: Add {C}{C}.",
                 "colors": []},
    "Probe Sorcery One": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1.0, "oracle_text": "",
                          "colors": []},
    "Probe Sorcery Three": {"type_line": "Sorcery", "mana_cost": "{3}", "cmc": 3.0, "oracle_text": "",
                            "colors": []},
    "Probe 2U": {"type_line": "Sorcery", "mana_cost": "{2}{U}", "cmc": 3.0, "oracle_text": "", "colors": ["U"]},
    "Probe UU": {"type_line": "Sorcery", "mana_cost": "{U}{U}", "cmc": 2.0, "oracle_text": "", "colors": ["U"]},
    "Probe Bear": {"type_line": "Creature — Bear", "mana_cost": "{2}", "cmc": 2.0, "oracle_text": "",
                   "colors": [], "power": "2"},
    # A reducer worded in the singular, with words between "cast" and "costs".
    "Probe Singular Reducer": {"type_line": "Artifact", "mana_cost": "{2}", "cmc": 2.0,
                               "oracle_text": "The first noncreature spell you cast each turn costs {1} less to cast.",
                               "colors": []},
}
REDUCER_METADATA = {**CARDS, **PING_CARDS, **REDUCER_CARDS}
# SPELL_COST_REDUCERS' shape, patched in under a synthetic deck id.
REDUCERS = {
    "reducers": {"Geist of Saint Thalia": {"amount": 1, "spells": "noncreature"},
                 "Longshot, Rebel Bowman": {"amount": 1, "spells": "noncreature"}},
    "notModeled": (("a Class's level 2 needs the Class levelled, which the goldfish does not do",
                    ("Artist's Talent",)),),
}


def reducer_profiles(names):
    decklist = list(names) + ["Command Tower"] * (99 - len(names))
    with patch.dict(exporter.SPELL_COST_REDUCERS, {"synthetic-reducers": REDUCERS}):
        return exporter.build_goldfish_context(decklist, {"decklist": []}, REDUCER_METADATA, "Vivi Ornitier",
                                               ["U", "R"], "synthetic-reducers")["profiles"]


def mana(*colours):
    """A pool of one mana per argument, each a string of the colours it can be."""
    return exporter.GoldfishManaPool(exporter.tag_atoms([frozenset(c) for c in colours], None, 0))


class SpellCostReducerRuleTests(unittest.TestCase):
    """SPELL_COST_REDUCERS (owner decisions of 2026-12-01): a reducer on the
    battlefield takes its amount off the generic part of each spell its
    filter matches ("noncreature": "Noncreature spells you cast cost {1}
    less to cast."), never below zero; reducers stack; coloured pips stay. The
    expected costs are worked by hand from the cards' costs."""

    @classmethod
    def setUpClass(cls):
        cls.PROFILES = reducer_profiles(["Geist of Saint Thalia", "Longshot, Rebel Bowman", "Sol Ring", "Probe 2U",
                                         "Probe UU", "Probe Bear", "Crackle with Power", "Vivi Ornitier"])

    GEIST = [{"name": "Geist of Saint Thalia"}]
    BOTH = [{"name": "Geist of Saint Thalia"}, {"name": "Longshot, Rebel Bowman"}]

    def cost(self, name, board):
        profile = self.PROFILES[name]
        return exporter.reduced_cost(profile["manaCost"],
                                     exporter.spell_cost_reduction(REDUCERS, profile, board))

    def test_sol_ring_costs_nothing_with_one_reducer(self):
        # {1} less 1: {0}, cast from an empty pool.
        cost = self.cost("Sol Ring", self.GEIST)
        self.assertEqual(((cost["generic"], cost["total"]), mana().can_cast(cost)), ((0, 0), True))

    def test_a_2u_spell_pays_u_with_two_reducers(self):
        # {2}{U} less 2: {U}. One blue mana pays it; one colourless does not.
        cost = self.cost("Probe 2U", self.BOTH)
        self.assertEqual(((cost["generic"], cost["U"], cost["total"]), mana("U").can_cast(cost),
                          mana("C").can_cast(cost)), ((0, 1, 1), True, False))

    def test_a_uu_spell_is_unchanged(self):
        # {U}{U} has no generic part to take: still {U}{U}.
        self.assertEqual(self.cost("Probe UU", self.BOTH), self.PROFILES["Probe UU"]["manaCost"])

    def test_a_creature_spell_and_the_commander_are_unchanged(self):
        # "Noncreature spells": Probe Bear ({2}) and Vivi Ornitier ({1}{U}{R},
        # cast from the command zone) pay their printed costs.
        self.assertEqual([self.cost(name, self.BOTH) == self.PROFILES[name]["manaCost"]
                          for name in ("Probe Bear", "Vivi Ornitier")], [True, True])

    def test_a_reducer_counts_only_while_it_is_on_the_battlefield(self):
        # Geist out: {1}{U}... Probe 2U costs {1}{U}; Geist gone (an empty
        # board, or the reducer only in the hand): {2}{U} again.
        profile = self.PROFILES["Probe 2U"]
        self.assertEqual([exporter.spell_cost_reduction(REDUCERS, profile, board)
                          for board in (self.GEIST, [], [{"name": "Probe Bear"}])], [1, 0, 0])

    def test_a_deck_with_no_entry_pays_printed_costs(self):
        self.assertEqual(exporter.spell_cost_reduction(None, self.PROFILES["Probe 2U"], self.BOTH), 0)

    def test_crackle_gets_one_more_x_only_when_the_pool_allows(self):
        # Crackle with Power, {X}{X}{X}{R}{R}. Seven mana (RR and five {C}):
        # X = 1 costs 5, X = 2 costs 8, so X = 1; with Geist X = 2 costs 7:
        # X = 2. Five mana: X = 1 costs 5 (4 with Geist), X = 2 costs 8 (7):
        # X = 1 either way.
        cost = self.PROFILES["Crackle with Power"]["manaCost"]
        found = {}
        for label, pool in (("seven", mana("R", "R", "C", "C", "C", "C", "C")),
                            ("five", mana("R", "R", "C", "C", "C"))):
            for reduction in (0, 1):
                result = exporter.max_x_payment(pool, cost, (), reduction)
                found[(label, reduction)] = None if result is None else result[0]
        self.assertEqual(found, {("seven", 0): 1, ("seven", 1): 2, ("five", 0): 1, ("five", 1): 1})

    def test_an_unknown_filter_or_key_stops_the_export_named(self):
        cases = {
            "filter": {"reducers": {"Geist of Saint Thalia": {"amount": 1, "spells": "creature"}},
                       "notModeled": ()},
            "key": {"reducers": {"Geist of Saint Thalia": {"amount": 1, "spells": "noncreature",
                                                           "colour": "U"}}, "notModeled": ()},
            "amount": {"reducers": {"Geist of Saint Thalia": {"amount": 0, "spells": "noncreature"}},
                       "notModeled": ()},
        }
        for label, config in cases.items():
            with self.subTest(label), self.assertRaises(ValueError) as raised:
                exporter.check_spell_cost_reducers("synthetic-reducers", config)
            self.assertIn("synthetic-reducers", str(raised.exception))
            self.assertIn("Geist of Saint Thalia", str(raised.exception))

    def test_each_malformed_entry_stops_the_export_named(self):
        # Each refusal names the deck, the card it is about (the reason, for
        # a pair with no card) and what is wrong.
        geist, talent = "Geist of Saint Thalia", "Artist's Talent"
        pair = "expected a non-blank reason and a non-empty tuple or list of card names"
        cases = {
            "a missing key": ({"reducers": {geist: {"amount": 1}}, "notModeled": ()}, geist, "missing ['spells']"),
            "a reducer that is not a mapping": ({"reducers": {geist: 1}, "notModeled": ()}, geist,
                                                "is not a mapping"),
            "notModeled a bare string": ({"reducers": {}, "notModeled": talent}, talent,
                                         "expected (reason, cards) pairs"),
            # A one-word name, whose letters would each pass as a card name.
            "cards a bare string": ({"reducers": {}, "notModeled": (("a reason", "Brainstorm"),)}, "Brainstorm",
                                    pair),
            "a blank reason": ({"reducers": {}, "notModeled": (("  ", (talent,)),)}, talent, pair),
            "no cards": ({"reducers": {}, "notModeled": (("a reason", ()),)}, "a reason", pair),
            "a card that is not a string": ({"reducers": {}, "notModeled": (("a reason", (talent, 7)),)}, talent,
                                            pair),
        }
        for label, (config, named, wrong) in cases.items():
            with self.subTest(label):
                with self.assertRaises(ValueError) as raised:
                    exporter.check_spell_cost_reducers("synthetic-reducers", config)
                self.assertIn("synthetic-reducers", str(raised.exception))
                self.assertIn(named, str(raised.exception))
                self.assertIn(wrong, str(raised.exception))


class SpellCostReducerGoldfishTests(unittest.TestCase):
    """SPELL_COST_REDUCERS through the goldfish loop (no ping engine), the
    opening fixed instead of shuffled (the library's last card is the first
    draw). Commander Vivi Ornitier ({1}{U}{R}, a creature: never reduced).
    Hand: three Command Towers, Geist of Saint Thalia ({1}{U}), Probe
    Sorcery Three ({3}) and a Probe Huge ({20}, never cast); the fourth draw
    is Probe Sorcery One ({1}), the others Huges. T1 nothing is payable. T2
    Geist. T3 Vivi (3, the commander first). T4 (three towers): Probe
    Sorcery One at {0} and Probe Sorcery Three at {2}, both. Without Geist
    (a Huge in its place): T3 Vivi; T4 Probe Sorcery One first (a spell that
    is no permanent goes in mana-value order, proactive_cast_priority), then
    Three at {3} is not payable from the two left; T5 Three."""

    DECK_ID = "synthetic-reducers"

    def _casts(self, hand):
        library = ["Probe Huge"] * 30 + ["Probe Sorcery One", "Probe Huge", "Probe Huge", "Probe Huge"]
        decklist = hand + library
        with patch.dict(exporter.SPELL_COST_REDUCERS, {self.DECK_ID: REDUCERS}):
            context = exporter.build_goldfish_context(decklist, {"decklist": []}, REDUCER_METADATA,
                                                      "Vivi Ornitier", ["U", "R"], self.DECK_ID)
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(library, hand)), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return {turn: sorted(names) for turn, names in casts.items()}

    def test_a_reducer_on_the_battlefield_pays_less_in_the_cast_loop(self):
        hand = ["Command Tower"] * 3 + ["Geist of Saint Thalia", "Probe Sorcery Three", "Probe Huge"]
        without = ["Command Tower"] * 3 + ["Probe Huge", "Probe Sorcery Three", "Probe Huge"]
        self.assertEqual(
            (self._casts(list(hand)), self._casts(list(without))),
            ({2: ["Geist of Saint Thalia"], 3: ["Vivi Ornitier"], 4: ["Probe Sorcery One", "Probe Sorcery Three"]},
             {3: ["Vivi Ornitier"], 4: ["Probe Sorcery One"], 5: ["Probe Sorcery Three"]}))


class SpellDrawerScopeTests(unittest.TestCase):
    """COMMANDER_PING_ENGINE spellDrawers with a scope and draws that add no
    card (owner decisions of 2026-12-01). Anthropological Mission: each
    noncreature spell puts a quest counter on it and draws a card, then a
    card is discarded unless it has three or more counters: its first two
    triggers draw and keep no card (the hand is unchanged; which card is
    discarded is not modeled), every later one keeps the card. Veyran doubles
    a trigger from an instant or sorcery (two counters, two draws); Niv-Mizzet,
    Parun deals 1 damage to one target for every card drawn, the discarded
    ones included, and draws a card itself for each instant or sorcery. The
    commander is not out. Each case: five casts; per cast the counters after
    it, the cards added to the hand, the cards taken from the library and
    Niv-Mizzet's damage, worked by hand."""

    CONFIG = dict(PING_ENGINE, spellDrawers={
        **PING_ENGINE["spellDrawers"],
        "Anthropological Mission": {"types": frozenset(), "spells": "noncreature", "noCardTriggers": 2}})
    @classmethod
    def setUpClass(cls):
        cls.PROFILES = reducer_profiles(["Anthropological Mission", "Zero Trinket", "Probe Instant",
                                         "Veyran, Voice of Duality", "Niv-Mizzet, Parun"])

    def _sequence(self, spell, extra):
        state = exporter.new_ping_state()
        board = [{"name": "Anthropological Mission"}] + [{"name": name} for name in extra]
        hand, library = [], ["Probe Huge"] * 60
        rows = []
        for _ in range(5):
            before = (len(hand), len(library))
            event = exporter.ping_on_cast(self.CONFIG, state, self.PROFILES[spell], board, self.PROFILES,
                                          "Vivi Ornitier", False, hand, library)
            rows.append((state["questCounters"]["Anthropological Mission"], len(hand) - before[0],
                         before[1] - len(library), event["singleTarget"]))
        return rows

    def test_five_noncreature_casts(self):
        cases = {
            # An artifact: one trigger each, counters 1 to 5; cards kept from the third.
            "artifacts": ("Zero Trinket", [], [(1, 0, 1, 0), (2, 0, 1, 0), (3, 1, 1, 0), (4, 1, 1, 0),
                                               (5, 1, 1, 0)]),
            # Niv-Mizzet out: 1 damage per card drawn, the first two (discarded) included; it draws
            # nothing itself for an artifact.
            "artifacts, Niv-Mizzet": ("Zero Trinket", ["Niv-Mizzet, Parun"],
                                      [(1, 0, 1, 1), (2, 0, 1, 1), (3, 1, 1, 1), (4, 1, 1, 1), (5, 1, 1, 1)]),
            # Veyran, instants: two triggers a cast, counters 2, 4, ...; the first cast keeps none,
            # the second's triggers are counters 3 and 4: both kept.
            "instants, Veyran": ("Probe Instant", ["Veyran, Voice of Duality"],
                                 [(2, 0, 2, 0), (4, 2, 2, 0), (6, 2, 2, 0), (8, 2, 2, 0), (10, 2, 2, 0)]),
            # Veyran and Niv-Mizzet, instants: Niv-Mizzet's own two draws a cast are kept, and it
            # pings for its two and the Mission's two.
            "instants, Veyran, Niv-Mizzet": ("Probe Instant", ["Veyran, Voice of Duality", "Niv-Mizzet, Parun"],
                                             [(2, 2, 4, 4), (4, 4, 4, 4), (6, 4, 4, 4), (8, 4, 4, 4),
                                              (10, 4, 4, 4)]),
            # Veyran, artifacts: Veyran doubles only an instant's or sorcery's triggers.
            "artifacts, Veyran": ("Zero Trinket", ["Veyran, Voice of Duality"],
                                  [(1, 0, 1, 0), (2, 0, 1, 0), (3, 1, 1, 0), (4, 1, 1, 0), (5, 1, 1, 0)]),
        }
        for label, (spell, extra, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(self._sequence(spell, extra), expected)

    def test_a_doubled_trigger_crosses_the_threshold(self):
        # An artifact, then an instant with Veyran out. The artifact's one
        # trigger is counter 1: drawn, no card kept. The instant's two
        # triggers are counters 2 and 3, each read as it resolves: counter 2
        # keeps no card, counter 3 keeps it. Rows: (counters, cards to the
        # hand, cards off the library, Niv-Mizzet's damage).
        state = exporter.new_ping_state()
        board = [{"name": "Anthropological Mission"}, {"name": "Veyran, Voice of Duality"}]
        hand, library = [], ["Probe Huge"] * 10
        rows = []
        for spell in ("Zero Trinket", "Probe Instant"):
            before = (len(hand), len(library))
            event = exporter.ping_on_cast(self.CONFIG, state, self.PROFILES[spell], board, self.PROFILES,
                                          "Vivi Ornitier", False, hand, library)
            rows.append((state["questCounters"]["Anthropological Mission"], len(hand) - before[0],
                         before[1] - len(library), event["singleTarget"]))
        self.assertEqual(rows, [(1, 0, 1, 0), (3, 1, 2, 0)])

    def test_a_malformed_drawer_stops_the_export_named(self):
        cases = {
            "noCardTriggers a bool": {"types": frozenset(), "spells": "noncreature", "noCardTriggers": True},
            "types a list": {"types": ["Wizard"], "spells": "noncreature", "noCardTriggers": 2},
            "types not strings": {"types": frozenset({1}), "spells": "noncreature", "noCardTriggers": 2},
        }
        for label, entry in cases.items():
            config = dict(PING_ENGINE, spellDrawers={"Anthropological Mission": entry})
            with self.subTest(label):
                with patch.dict(exporter.COMMANDER_PING_ENGINE, {"synthetic-ping": config}), \
                        self.assertRaises(ValueError) as raised:
                    exporter.build_goldfish_context(["Anthropological Mission"] + ["Command Tower"] * 98,
                                                    {"decklist": []}, REDUCER_METADATA, "Vivi Ornitier",
                                                    ["U", "R"], "synthetic-ping")
                self.assertIn("synthetic-ping", str(raised.exception))
                self.assertIn("Anthropological Mission", str(raised.exception))

    def test_a_creature_spell_triggers_no_draw(self):
        # "Whenever you cast a noncreature spell": a creature spell is not one.
        state = exporter.new_ping_state()
        hand, library = [], ["Probe Huge"] * 10
        event = exporter.ping_on_cast(self.CONFIG, state, self.PROFILES["Vivi Ornitier"],
                                      [{"name": "Anthropological Mission"}], self.PROFILES, "Vivi Ornitier",
                                      False, hand, library)
        self.assertEqual((event, len(hand), len(library), state["questCounters"]), (None, 0, 10, {}))

    def test_the_methodology_names_each_scope(self):
        decklist = ["Anthropological Mission", "Archmage Emeritus", "Niv-Mizzet, Parun"] + ["Command Tower"] * 96
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {"synthetic-ping": self.CONFIG}):
            context = exporter.build_goldfish_context(decklist, {"decklist": []}, REDUCER_METADATA,
                                                      "Vivi Ornitier", ["U", "R"], "synthetic-ping")
        text = exporter.ping_engine_methodology(self.CONFIG, context, decklist)
        self.assertEqual(
            (" Archmage Emeritus, Niv-Mizzet, Parun draw one card per instant or sorcery cast, with the doublers."
             in text,
             " Anthropological Mission draws one card per noncreature spell cast, with the doublers; its first 2 "
             "triggers in a game keep no card (the card drawn is counted as the one discarded; which card a pilot "
             "would discard is not modeled), and Niv-Mizzet, Parun's damage still counts them." in text),
            (True, True))

    def test_an_unknown_scope_stops_the_export_named(self):
        config = dict(PING_ENGINE, spellDrawers={
            "Anthropological Mission": {"types": frozenset(), "spells": "creature", "noCardTriggers": 2}})
        with patch.dict(exporter.COMMANDER_PING_ENGINE, {"synthetic-ping": config}), \
                self.assertRaises(ValueError) as raised:
            exporter.build_goldfish_context(["Anthropological Mission"] + ["Command Tower"] * 98,
                                            {"decklist": []}, REDUCER_METADATA, "Vivi Ornitier", ["U", "R"],
                                            "synthetic-ping")
        self.assertIn("Anthropological Mission", str(raised.exception))


class SpellCostReducerTableGuardTests(unittest.TestCase):
    """SPELL_COST_REDUCERS against each configured deck as it stands (live
    deck.json and card-metadata.json) and against a fixture deck: a deck card
    (the commander included) whose front-face text has "spell you cast" or
    "spells you cast", then, in the same sentence, "cost" or "costs" and a
    number or X in braces and "less" ("The first noncreature spell you cast
    each turn costs {1} less") must be credited by the deck's entry or
    listed under notModeled with a reason. Not read: other wordings
    (affinity, convoke, improvise, a spell's own reduction, "cost
    {W}{U}{B}{R}{G} less"). Also reported: a credited or listed card not in
    the deck, a card both credited and listed, and a blank reason. Every
    configured deck id has its deck file."""

    TEXT = re.compile(r"\bspells? you cast\b[^.\n]*\bcosts? \{(?:\d+|X)\} less", re.IGNORECASE)

    @classmethod
    def problems(cls, deck: dict, metadata: dict, config: dict) -> tuple:
        in_deck = {deck["commander"]} | {card["name"] for card in deck["decklist"]}
        credited = set(config["reducers"])
        listed = {name for _, names in config["notModeled"] for name in names}
        matched = {name for name in in_deck if cls.TEXT.search(metadata[name].get("oracle_text", ""))}
        return (sorted(matched - credited - listed), sorted((credited | listed) - in_deck),
                sorted(credited & listed), [reason for reason, _ in config["notModeled"] if not reason.strip()])

    FIXTURE_DECK = {"commander": "Vivi Ornitier",
                    "decklist": [{"name": "Geist of Saint Thalia"}, {"name": "Longshot, Rebel Bowman"},
                                 {"name": "Artist's Talent"}, {"name": "Island", "quantity": 96}]}

    def test_every_reducer_of_a_configured_deck_is_credited_or_listed(self):
        root = Path(__file__).resolve().parent.parent
        metadata = json.loads(Path(exporter.METADATA_FILE).read_text())
        for deck_id, config in exporter.SPELL_COST_REDUCERS.items():
            path = root / "data" / "commanders" / deck_id / "deck.json"
            with self.subTest(deck=deck_id):
                self.assertTrue(path.exists(), f"{deck_id}: no {path}")
                exporter.check_spell_cost_reducers(deck_id, config)
                self.assertEqual(self.problems(json.loads(path.read_text()), metadata, config), ([], [], [], []))
        self.assertEqual(self.problems(self.FIXTURE_DECK, REDUCER_METADATA, REDUCERS), ([], [], [], []))

    def test_the_guard_names_each_kind_of_problem(self):
        geist_only = dict(REDUCERS, reducers={"Geist of Saint Thalia": {"amount": 1, "spells": "noncreature"}})
        cases = {
            "an uncredited reducer": (geist_only, (["Longshot, Rebel Bowman"], [], [], [])),
            "a card not in the deck": (dict(REDUCERS, reducers={**REDUCERS["reducers"], "Probe Bear": {
                "amount": 1, "spells": "noncreature"}}), ([], ["Probe Bear"], [], [])),
            "credited and listed": (dict(REDUCERS, notModeled=REDUCERS["notModeled"] + (
                ("a reason", ("Geist of Saint Thalia",)),)), ([], [], ["Geist of Saint Thalia"], [])),
            "a blank reason": (dict(REDUCERS, notModeled=(("  ", ("Artist's Talent",)),)), ([], [], [], ["  "])),
        }
        for label, (config, expected) in cases.items():
            with self.subTest(label):
                self.assertEqual(self.problems(self.FIXTURE_DECK, REDUCER_METADATA, config), expected)
        # A singular wording, words between "cast" and "costs": Probe
        # Singular Reducer ("The first noncreature spell you cast each turn
        # costs {1} less to cast.") in the deck, neither credited nor listed.
        with_probe = dict(self.FIXTURE_DECK, decklist=self.FIXTURE_DECK["decklist"] + [
            {"name": "Probe Singular Reducer"}])
        with self.subTest("a singular wording"):
            self.assertEqual(self.problems(with_probe, REDUCER_METADATA, REDUCERS),
                             (["Probe Singular Reducer"], [], [], []))


class SpellCostReducerLiveConfigTests(unittest.TestCase):
    """SPELL_COST_REDUCERS as it stands, written from the cards' text: in
    chain-ignition Geist of Saint Thalia and Longshot, Rebel Bowman each read
    "Noncreature spells you cast cost {1} less to cast.", so each is credited
    1 on a noncreature spell; Artist's Talent's level 2 (the same words) is
    listed: the goldfish does not level a Class; and Spirit Water Revival ("As
    an additional cost to cast this spell, you may waterbend {6}. (While
    paying a waterbend cost, you can tap your artifacts and creatures to
    help. Each one pays for {1}.)") is listed: the goldfish does not read the
    optional cost and reads the spell with it unpaid, its draw-two mode."""

    def test_the_values_are_the_cards(self):
        self.assertEqual(exporter.SPELL_COST_REDUCERS, {"chain-ignition": {
            "reducers": {"Geist of Saint Thalia": {"amount": 1, "spells": "noncreature"},
                         "Longshot, Rebel Bowman": {"amount": 1, "spells": "noncreature"}},
            "notModeled": (("a Class's level 2 needs the Class levelled, which the goldfish does not do",
                            ("Artist's Talent",)),
                           ("its waterbend {6}, an optional additional cost that tapped artifacts and creatures "
                            "can help pay, changes how the spell is paid and is not read: the spell is read with "
                            "it unpaid (draw two)", ("Spirit Water Revival",)))}})


class SpellCostReducerMethodologyTests(unittest.TestCase):
    """The reducers' sentence of the goldfish methodology, for a deck with an
    entry only: the rule, the cards credited, the cards not modeled and the
    combo-gate floor."""

    def test_the_sentence_comes_only_with_an_entry(self):
        text = exporter.spell_cost_reducer_methodology(REDUCERS)
        live = exporter.spell_cost_reducer_methodology(exporter.SPELL_COST_REDUCERS["chain-ignition"])
        self.assertEqual(
            (text.startswith(" Spell cost reductions modeled (owner decision 2026-12-01):"),
             "Credited: Geist of Saint Thalia and Longshot, Rebel Bowman (1 less each on a noncreature spell)." in text,
             "Not modeled: Artist's Talent (a Class's level 2 needs the Class levelled" in text,
             "combo lines and the mana kept back for them are priced at printed costs, so they read high"
             in text,
             "Credited: Geist of Saint Thalia and Longshot, Rebel Bowman (1 less each on a noncreature spell)."
             in live,
             "Credited: Geist of Saint Thalia (1 less on a noncreature spell)."
             in exporter.spell_cost_reducer_methodology(dict(REDUCERS, reducers={
                 "Geist of Saint Thalia": REDUCERS["reducers"]["Geist of Saint Thalia"]})),
             "No card in this deck is credited."
             in exporter.spell_cost_reducer_methodology(dict(REDUCERS, reducers={})),
             exporter.spell_cost_reducer_methodology(None)),
            (True, True, True, True, True, True, True, ""))

    def test_the_floors_name_the_reductions_only_with_an_entry(self):
        # Crackle with Power makes the X paragraph; the mana paragraph always
        # comes. With an entry both floors say the reductions are credited
        # (the sentence above); without one, the fleet's wording stays.
        decklist = ["Crackle with Power", "Geist of Saint Thalia"] + ["Command Tower"] * 97
        texts = {}
        for deck_id, config in (("synthetic-reducers", REDUCERS), ("synthetic-other", None)):
            entries = {deck_id: config} if config else {}
            with patch.dict(exporter.SPELL_COST_REDUCERS, entries), \
                    patch.object(exporter, "GOLDFISH_GAMES", 16), patch("multiprocessing.Pool", SerialPool):
                goldfish, _ = exporter.compute_goldfish_section(
                    decklist=decklist, deck_data={"decklist": []}, metadata=REDUCER_METADATA,
                    commander_name="Vivi Ornitier", commander_colors=["U", "R"], deck_id=deck_id)
            texts[deck_id] = goldfish["methodology"]
        sentences = ("Floors: convoke and improvise are not modeled, and cost reducers only as the spell cost "
                     "reductions below credit them.",
                     "; cost reducers (except the spell cost reductions below) and commander cost reductions;",
                     " Spell cost reductions modeled (owner decision 2026-12-01):",
                     "Floors: convoke, improvise and cost reducers are not modeled.",
                     "; cost reducers and commander cost reductions;")
        self.assertEqual([[sentence in texts[deck_id] for sentence in sentences]
                          for deck_id in ("synthetic-reducers", "synthetic-other")],
                         [[True, True, True, False, False], [False, False, False, True, True]])


class SpellCostReducerCandidateTests(SpellCostReducerGoldfishTests):
    """The castable check reads the reduced cost too. Hand: two Command
    Towers, Geist of Saint Thalia, Probe Sorcery Three ({3}) and Huges; every
    draw a Huge. T2 Geist. T3, still two towers: Probe Sorcery Three at {2}
    is payable and cast. Without Geist (a Huge in its place) it is never
    payable from two towers, and Vivi ({1}{U}{R}) never either."""

    def _casts(self, hand):
        library = ["Probe Huge"] * 34
        decklist = hand + library
        with patch.dict(exporter.SPELL_COST_REDUCERS, {self.DECK_ID: REDUCERS}):
            context = exporter.build_goldfish_context(decklist, {"decklist": []}, REDUCER_METADATA,
                                                      "Vivi Ornitier", ["U", "R"], self.DECK_ID)
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(library, hand)), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return {turn: sorted(names) for turn, names in casts.items()}

    def test_a_reducer_on_the_battlefield_pays_less_in_the_cast_loop(self):
        hand = ["Command Tower"] * 2 + ["Geist of Saint Thalia", "Probe Sorcery Three"] + ["Probe Huge"] * 3
        without = ["Command Tower"] * 2 + ["Probe Huge", "Probe Sorcery Three"] + ["Probe Huge"] * 3
        self.assertEqual((self._casts(list(hand)), self._casts(list(without))),
                         ({2: ["Geist of Saint Thalia"], 3: ["Probe Sorcery Three"]}, {}))


REDUCER_CARDS["Probe XXR"] = {"type_line": "Sorcery", "mana_cost": "{X}{X}{R}", "cmc": 1.0, "oracle_text": "",
                              "colors": ["R"]}
REDUCER_METADATA["Probe XXR"] = REDUCER_CARDS["Probe XXR"]


class SpellCostReducerXAndFinisherTests(unittest.TestCase):
    """The reduction where the cast loop pays an X spell and where the ping
    engine pays a finisher (rule F)."""

    def _casts(self, hand, library, deck_id, reducers, ping=None):
        decklist = hand + library
        with patch.dict(exporter.SPELL_COST_REDUCERS, {deck_id: reducers} if reducers else {}), \
                patch.dict(exporter.COMMANDER_PING_ENGINE, {deck_id: ping} if ping else {}):
            context = exporter.build_goldfish_context(decklist, {"decklist": []}, REDUCER_METADATA,
                                                      "Vivi Ornitier", ["U", "R"], deck_id)
        casts = defaultdict(list)
        original_resolve = exporter.resolve_cast_effects

        def recording_resolve(name, profile, turn, *args, **kwargs):
            casts[turn].append(name)
            return original_resolve(name, profile, turn, *args, **kwargs)

        with patch.object(exporter, "commander_mulligan_goldfish", return_value=(library, hand)), \
                patch.object(exporter, "resolve_cast_effects", recording_resolve):
            exporter.simulate_goldfish_game(decklist, context, 6)
        return dict(casts)

    def test_an_x_spell_cast_from_the_hand_pays_the_reduced_cost(self):
        # Two Command Towers, Geist, Probe XXR ({X}{X}{R}); Huges drawn. T2
        # Geist. T3, two towers: X = 1 costs {2}{R} less 1, {1}{R}: cast. With
        # no entry for the deck, {2}{R} is never payable from two towers.
        hand = ["Command Tower"] * 2 + ["Geist of Saint Thalia", "Probe XXR"] + ["Probe Huge"] * 3
        library = ["Probe Huge"] * 34
        self.assertEqual(
            (self._casts(list(hand), list(library), "synthetic-reducers", REDUCERS),
             self._casts(list(hand), list(library), "synthetic-reducers", None)),
            ({2: ["Geist of Saint Thalia"], 3: ["Probe XXR"]}, {2: ["Geist of Saint Thalia"]}))

    def test_a_finisher_pays_the_reduced_cost(self):
        # The ping engine (PING_ENGINE) with Geist. Four Command Towers,
        # Geist, Chandra's Ignition ({3}{R}{R}); three Huges, then 25 Probe
        # Cantrips ({0} instants, "Draw a card.") from turn 4. T2 Geist, T3
        # Vivi. T4: after the 19th cantrip (19 counters, E 19) Ignition brings
        # E to 19 + 1 + 20 = 40 and costs {2}{R}{R}, which the four towers
        # pay: it is cast there, 20th. With no reducer entry it costs 5 and
        # waits until the 25 cantrips are cast and Vivi's mana is added
        # (25 + 1 + 26 = 52): 26th.
        hand = ["Command Tower"] * 4 + ["Geist of Saint Thalia", "Chandra's Ignition", "Probe Huge"]
        library = ["Probe Cantrip"] * 25 + ["Probe Huge"] * 3
        found = []
        for reducers in (REDUCERS, None):
            casts = self._casts(list(hand), list(library), "synthetic-ping", reducers, PING_ENGINE)
            found.append((casts[2], casts[3], casts[4].index("Chandra's Ignition")))
        self.assertEqual(found, [(["Geist of Saint Thalia"], ["Vivi Ornitier"], 19),
                                 (["Geist of Saint Thalia"], ["Vivi Ornitier"], 25)])
