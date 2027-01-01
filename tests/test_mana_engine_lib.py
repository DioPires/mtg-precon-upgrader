"""The shared mana engine's contracts (scripts/mana_engine_lib.py) that no
fixed game of a deck reaches: what a deck module offers its callers, the
record's shape, the declarations it refuses, the card data that stops a run,
the mana cards each deck names that no mulligan counts, the declared facts the
card data also holds, its independence of cards and of the hand-read mana
table, and the command line. The games it plays are pinned through the decks'
modules (tests/test_mana_simulation_anvil_chorus.py, _broodfire_hatchery.py,
_chain_ignition.py, _creeping_corruption.py, _eternal_agony.py,
_eternal_harvest.py, _exponential_growth.py, _gathering_shadow.py,
_hidden_legion.py, _hoard_and_bleed.py, _perpetual_bloom.py,
_scorched_orbit.py, _stampede_acres.py, _the_white_forge.py, _tidal_legion.py,
_verdant_tide.py, _witherbloom_the_balancer.py, _zada_hedron_grinder.py,
_mana_cards.py and _tables.py); fifty things no deck's cards show whole
(what a land that copies takes of a land whose richer mana is not there, and of
one that could make more beside it, which mana pays a filter land, a land's mana
for spells of a kind that the land order leaves out, which cards out are an
artifact for a land that asks for one, the place of a land that makes nothing
until its condition is met, what a rock makes where a land is chosen, what a
granted land type does for a rule that asks for several lands, a land of
colourless mana and a fetch land in the hand, a fetch land's choice where a
land out grants a colour, three searches in one turn, with an order of casts of
the deck's own too, a cost that falls for the creatures out the turn one of
them is cast, a card with changeling that is no creature, the order of generic
mana, a new colour before more colours, a search beside a fetch land that found
nothing, a search that finds a land that copies, a kind of card and what comes
off its cost, a mana creature of the deployed kind left for a later turn, a
fixed number of mana of one colour, one mana of one colour, made or left, that
is plain mana, mana restricted to spells of a kind that a land of a colour
makes, or two cards for spells of two kinds, or that casts the commander, whose
front face says whether it may, a rock that enters tapped beside a filter land,
a land that is a creature that a search or a fetch land puts out, that pays a
filter land or that makes either of two colours, a land of
two faces of any mana or with a face of {C} beside a land that copies, a land
of two mana of one colour or of none, mana for each land of several types, a
Signet beside mana that is of neither of its colours, mana that creatures add
to lands of several types, a hybrid cost with
one colour of the deck, a commander payable on one turn and not on the next,
the place of the commander and the payoffs among the turn's other casts, a
payoff held twice, which cards are a creature on top of the library, a land
that gives up others beside one that leaves by itself or is never played, or a
rule that counts lands, which land is given up, what is added to a tap for {C}
of each kind of card, a land that transforms among the modal ones the console
counts, a land that leaves which a search found, which grants a type or beside
which a creature enters, what it is tapped for on its last turn and what the
lands that stay make then, where that turns on the lands out, each term of a
search's and of a fetch land's choice on the same lands, two copies of a search
in the order the hand holds them, a land never played that a caller counts or
that is a spell, a land whose other mana is there as it enters where another
land is found or its face chosen, an Aura on a land of a granted type, of two
mana, or twice, and which is no creature, a creature whose mana grows, twice,
of two mana or of one colour, mana for a kind of spell alone that is of any
colour, or beside mana of one colour for any spell, for another kind or
restricted, and each of these four beside a land that leaves, is never played,
gives up others or makes three mana, a card that adds to a tap and two searches
in one turn, the Aura beside each condition of a land's other mana too, what a
hand that draws nothing can cast from each kind of land and of source, which
decides its mulligan, a card that gives the creatures of a kind a tap for mana
where it is none of them, held twice, or gives {C} or two mana, beside a cost
reducer of the kind, and a tap so given that pays the ability of the creature
that has it) are played here on made-up decks, and which cards are
lands on the decks themselves, two of them with a card added or its data
damaged.
"""

import ast
import copy
import importlib
import json
import os
import pickle
import random
import re
import shutil
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.test_mana_simulation_mana_cards import FILLER, count, game, mana, paid_mulligan, run, stopped
from tests.test_mana_simulation_tables import BASICS, card_names

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import mana_engine_lib as engine

METADATA_FILE = ROOT / "data" / "card-metadata.json"
INDEX_FILE = ROOT / "data" / "index.json"
ENGINE_FILE = ROOT / "scripts" / "mana_engine_lib.py"
METADATA = json.loads(METADATA_FILE.read_text())
# The decks on the engine and the colours their records report: the per-deck
# tests here and in tests/test_land_order.py play these.
DECKS = {"anvil-chorus": "W", "broodfire-hatchery": "WUBRG", "chain-ignition": "UR", "creeping-corruption": "WUBG",
         "eternal-agony": "BR", "eternal-harvest": "BG", "exponential-growth": "UG", "gathering-shadow": "UBR",
         "hidden-legion": "WUBRG", "hoard-and-bleed": "BR", "perpetual-bloom": "WUBRG", "scorched-orbit": "WUBRG",
         "stampede-acres": "WUBRG", "the-white-forge": "W", "tidal-legion": "U", "verdant-tide": "G",
         "witherbloom-the-balancer": "BG", "zada-hedron-grinder": "R"}
# The one deck off that list: titan-convergence plays its own turns on what
# every deck shares (engine.Simulation), and its record reports no colour.
TITAN = "titan-convergence"
EVERY_DECK = {**DECKS, TITAN: ""}
TURNS = list(range(1, 11))


def module_name(deck_id):
    return "mana_simulation_" + deck_id.replace("-", "_")


def module_file(deck_id):
    return ROOT / "scripts" / f"{module_name(deck_id)}.py"


def deck_file(deck_id):
    return ROOT / "data" / "commanders" / deck_id / "deck.json"


def deck_data(deck_id):
    return json.loads(deck_file(deck_id).read_text())


def deck_module(deck_id):
    return importlib.import_module(f"scripts.{module_name(deck_id)}")


class ModuleContractTests(unittest.TestCase):
    """What the exporter and the tests rely on of a deck module: its ENGINE, by
    that one name, and the methods and types they read off it. No game shows
    them: its record says nothing of the methods beside run_simulation."""

    # By deck: a basic land (Plains where none is named), and the mana values
    # of its rocks.
    BASIC = {"chain-ignition": "Island", "creeping-corruption": "Island",
             "eternal-agony": "Swamp", "eternal-harvest": "Swamp", "exponential-growth": "Island",
             "gathering-shadow": "Swamp", "hoard-and-bleed": "Swamp", "scorched-orbit": "Swamp",
             "tidal-legion": "Island",
             "verdant-tide": "Snow-Covered Forest", "witherbloom-the-balancer": "Swamp",
             "zada-hedron-grinder": "Mountain"}
    ROCKS = {"anvil-chorus": {"Sol Ring": 1, "Arcane Signet": 2},
             "broodfire-hatchery": {"Sol Ring": 1, "Arcane Signet": 2},
             "chain-ignition": {"Mox Amber": 0, "Lotus Petal": 0, "Sol Ring": 1, "Arcane Signet": 2,
                                "Talisman of Creativity": 2, "Thought Vessel": 2},
             "creeping-corruption": {"Sol Ring": 1, "Arcane Signet": 2, "Glistening Sphere": 3},
             "eternal-agony": {"Sol Ring": 1, "Arcane Signet": 2, "Rakdos Signet": 2, "Talisman of Indulgence": 2},
             "eternal-harvest": {"Sol Ring": 1, "The Soul Stone": 2},
             "exponential-growth": {"Sol Ring": 1, "Arcane Signet": 2, "Simic Signet": 2},
             "gathering-shadow": {"Chrome Mox": 0, "Sol Ring": 1, "Arcane Signet": 2, "Talisman of Dominance": 2,
                                  "Talisman of Indulgence": 2, "Talisman of Creativity": 2, "Relic of Sauron": 4},
             "hidden-legion": {"Sol Ring": 1, "Arcane Signet": 2, "Fellwar Stone": 2},
             "hoard-and-bleed": {"Lotus Petal": 0, "Sol Ring": 1, "Arcane Signet": 2, "Talisman of Indulgence": 2,
                                 "Fellwar Stone": 2},
             "perpetual-bloom": {"Sol Ring": 1, "Arcane Signet": 2},
             "scorched-orbit": {"Sol Ring": 1}, "stampede-acres": {"Sol Ring": 1, "Arcane Signet": 2},
             "the-white-forge": {"Sol Ring": 1, "Arcane Signet": 2, "The Mind Stone": 2, "White Auracite": 4},
             "tidal-legion": {"Sol Ring": 1, "Arcane Signet": 2, "Thought Vessel": 2, "Commander's Sphere": 3,
                              "Patchwork Banner": 3},
             "verdant-tide": {"Sol Ring": 1, "Necklace of Girion": 3},
             "witherbloom-the-balancer": {"Sol Ring": 1, "Arcane Signet": 2},
             "zada-hedron-grinder": {"Sol Ring": 1}}

    def test_every_deck_the_exporter_lists_is_on_the_lists_the_tests_play(self):
        # No command shows a deck that these tests' own list leaves out.
        exporter = importlib.import_module("scripts.export_simulation_results")
        self.assertCountEqual(EVERY_DECK, exporter.DECKS)

    def test_a_deck_module_offers_what_the_exporter_and_the_tests_call(self):
        # The tests import a deck module by the first name, the exporter by
        # the second.
        for deck_id in DECKS:
            for name in (f"scripts.{module_name(deck_id)}", module_name(deck_id)):
                with self.subTest(module=name):
                    self.check(importlib.import_module(name).ENGINE, deck_id)

    def test_a_deck_module_ends_in_engine_and_its_command_line_and_names_engine_nowhere_else(self):
        """Read off the code, as no run shows it. Before the last two
        statements it sees ENGINE only as a variable read or assigned
        (ast.Name): an import as ENGINE or a parameter called ENGINE goes
        unseen. That is all it checks: a module may read the engine library in
        any way, and a second name that it gives to a method of its DECK or to
        a part of the library passes."""
        for deck_id in EVERY_DECK:
            *before, bound, command_line = ast.parse(module_file(deck_id).read_text()).body
            with self.subTest(deck=deck_id):
                self.assertRegex(ast.unparse(bound), r"^ENGINE = \w+\(DECK\)$")
                self.assertRegex(ast.unparse(command_line), r"^if __name__ == '__main__':\n    ENGINE\.main\(.*\)$")
                self.assertNotIn("ENGINE", {node.id for part in before for node in ast.walk(part)
                                            if isinstance(node, ast.Name)})

    def check(self, sim, deck_id):
        cards = sim.build_decklist(deck_data(deck_id))
        self.assertEqual({type(card) for card in cards}, {str})
        self.assertEqual({kind: type(names) for kind, names in sim.classify_cards(cards, METADATA).items()},
                         {"lands": list, "rocks": list, "spells": list})
        # The exporter sends run_chunk to worker processes.
        run_chunk = pickle.loads(pickle.dumps(sim.run_chunk))
        chunk = run_chunk((cards, METADATA, 2))
        self.assertEqual(sum(chunk["mulligan_attempts"].values()), 2)
        self.assertEqual(sum(sim.merge_stats([chunk, chunk])["mulligan_attempts"].values()), 4)
        self.assertEqual(len(sim.run_simulation(cards, METADATA, 3)["mana_by_turn"][1]), 3)
        self.assertEqual(len(sim.run_simulation(cards, METADATA, num_games=1)["mana_by_turn"][10]), 1)
        basic = self.BASIC.get(deck_id, "Plains")
        # Twenty of a basic land: seven lands go back twice, and the third
        # seven puts one on the bottom.
        kept = sim.commander_mulligan([basic] * 20, METADATA, {basic})
        self.assertEqual((kept.hand, kept.library, kept.mulligan_attempt), ([basic] * 6, [basic] * 14, 2))
        # The kept game takes the turn's number: a card drawn, a land played.
        kept.play_turn(1)
        self.assertEqual((len(kept.hand), len(kept.library)), (6, 13))
        self.assertEqual({rock: entry["cmc"] for rock, entry in sim.rock_defs.items()}, self.ROCKS[deck_id])

    def test_a_spell_land_card_is_published_among_the_lands_and_a_mana_creature_among_the_spells(self):
        # The exporter's composition is not read off a game.
        for deck_id, name, kind in (("zada-hedron-grinder", "Valakut Awakening // Valakut Stoneforge", "lands"),
                                    ("tidal-legion", "Sink into Stupor // Soporific Springs", "lands"),
                                    ("eternal-harvest", "Birds of Paradise", "spells"),
                                    ("verdant-tide", "Llanowar Elves", "spells")):
            with self.subTest(deck=deck_id, card=name):
                self.assertEqual(deck_module(deck_id).ENGINE.classify_cards([name, "Sol Ring"], METADATA),
                                 {"lands": [], "rocks": ["Sol Ring"], "spells": [], kind: [name]})


# The figures a deck reports beyond every deck's, and whether each holds one
# number a game or counts games, by turn, or lists a turn a game at most.
FIGURES = {"hidden-legion": {"changelings_by_turn": "lists", "ur_castable_by_turn": "counts",
                             "engine_ready_by_turn": "counts"},
           "tidal-legion": {"engine_ready_by_turn": "counts"}, TITAN: {"cascade_ready_turns": "turns"},
           "verdant-tide": {"creature_on_top_by_turn": "counts"},
           "zada-hedron-grinder": {"engine_ready_by_turn": "counts"}}


def misfits(record, games, colours, figures):
    """The keys of ``record`` whose figures are not what the exporter reads
    from a run of ``games`` games of a deck reporting ``colours`` and
    ``figures``: whole numbers (no bool, float or text), one a game in a list,
    a count of games elsewhere, by turn or by number."""
    def figure(value, most=float("inf")):
        return type(value) is int and 0 <= value <= most

    def lists(values):
        return list(values) == TURNS and all(
            type(row) is list and len(row) == games and all(figure(value) for value in row)
            for row in values.values())

    def counts(values, turns=TURNS):
        return list(values) == turns and all(figure(value, games) for value in values.values())

    def shares(values, most):
        return (type(values) is Counter and all(figure(key, most) for key in values)
                and all(figure(value, games) for value in values.values()) and sum(values.values()) == games)

    def turns(values):
        return type(values) is list and len(values) <= games and all(figure(turn, 10) and turn for turn in values)

    shape = {
        "mana_by_turn": lists, **{f"{colour.lower()}_by_turn": lists for colour in colours},
        **{f"zero_{colour.lower()}_by_turn": counts for colour in colours},
        "commander_by_turn": counts, "castable_spell_by_turn": counts,
        "hand_land_counts": lambda values: shares(values, 7),
        "mulligan_attempts": lambda values: shares(values, 2),
        "commander_castable_turn": turns,
        "curve_out_games": lambda value: figure(value, games),
        "tapped_land_turns": lambda values: counts(values, [1, 2]),
        **{key: {"lists": lists, "counts": counts, "turns": turns}[kind] for key, kind in figures.items()},
    }
    return sorted(set(record) ^ set(shape)) + [key for key in shape if key in record and not shape[key](record[key])]


class SimulationTests(unittest.TestCase):
    """What a class for a kind of deck must answer (Simulation's abstract
    methods), and what its declaration must (Declaration). No game shows a
    missing answer: it is refused as the simulation is made, before any."""

    ANSWERS = ("cards_of", "new_game", "castable_sources", "land_rank", "play")
    DECLARED = {"deck_id", "commander", "lands", "published", "colours", "figures", "own_record", "refusal"}

    def test_a_class_that_lacks_an_answer_is_refused(self):
        deck = engine.ManaDeck("probe-deck", "B", "{B}", {"Bog": engine.Land("B")}, {}, {})
        engine.ManaEngine(deck)                  # which lacks none
        for answer in self.ANSWERS:
            lacking = type("Lacking", (engine.ManaEngine,), {answer: getattr(engine.Simulation, answer)})
            with self.subTest(answer=answer), self.assertRaisesRegex(TypeError, f"abstract method '{answer}'"):
                lacking(deck)

    def test_a_declaration_that_lacks_an_answer_is_refused(self):
        deck = engine.ManaDeck("probe-deck", "B", "{B}", {"Bog": engine.Land("B")}, {}, {})
        whole = {name: getattr(deck, name) for name in self.DECLARED}
        answers = {name: lambda *_: None for name in self.ANSWERS}
        made_up = type("MadeUp", (engine.Simulation,), answers)
        made_up(SimpleNamespace(**whole))        # which lacks none
        for name in self.DECLARED:
            with self.subTest(name), self.assertRaisesRegex(TypeError, "lacks an answer that Declaration lists"):
                made_up(SimpleNamespace(**{each: value for each, value in whole.items() if each != name}))

    def test_what_every_deck_shares_reads_no_more_of_a_declaration(self):
        # Read off the code: what is read of ``deck`` or ``self.deck`` in
        # Simulation and as the record is made.
        shared = [node for node in ast.parse(ENGINE_FILE.read_text()).body
                  if getattr(node, "name", "") in ("Simulation", "new_record")]
        self.assertEqual({node.attr for part in shared for node in ast.walk(part) if isinstance(node, ast.Attribute)
                          and ast.unparse(node.value) in ("deck", "self.deck")}, self.DECLARED)


class OwnTurnsTests(unittest.TestCase):
    """What the declaration of a deck that plays its own turns refuses
    (engine.OwnTurns). No game shows it: the declaration is refused as it is
    made, before any."""

    LANDS = {"Bog": engine.Land("C"), "Vale": engine.Land("C C", engine.Tapped(), gives_up=2),
             "Eye": engine.Land("")}
    SOURCES = {engine.Category.ROCKS: ("Stone",), engine.Category.SPELLS: ("Lens",)}

    def declared(self, lands=(), sources=(), never_counted=(), first_turns=(), land_place=lambda *land: 0):
        return engine.OwnTurns("probe-deck", "Chief", {**self.LANDS, **dict(lands)}, {**self.SOURCES, **dict(sources)},
                               dict(never_counted), first_turns, land_place)

    def refused(self, why, **tables):
        with self.assertRaises(ValueError) as refused:
            self.declared(**tables)
        self.assertEqual(str(refused.exception).partition(" is not read")[0], f"mana_simulation_probe_deck: {why}")

    def test_a_declaration_with_what_the_turns_read_is_taken(self):
        deck = self.declared(never_counted={"Lens": "it adds to a land's mana"})
        self.assertEqual((dict(deck.lands), dict(deck.sources), dict(deck.never_counted)),
                         (self.LANDS, self.SOURCES, {"Lens": "it adds to a land's mana"}))
        self.assertEqual(deck.published, {"Stone": engine.Category.ROCKS, "Lens": engine.Category.SPELLS})
        with self.assertRaises(TypeError):
            deck.lands["Mire"] = engine.Land("C")

    def test_a_land_that_says_what_the_turns_ignore_is_refused(self):
        for label, land in (
                ("a colour", engine.Land("B")), ("a colour beside {C}", engine.Land("C B")),
                ("no blank", engine.Land("CC")),
                ("two blanks", engine.Land("C  C")), ("a copy", engine.Land(engine.Copies())),
                ("one for each Bog", engine.Land(engine.PerType("C", "Bog"))),
                ("tapped on a condition", engine.Land("C", engine.NeedsOtherLands(3))),
                ("types", engine.Land("C", types="Bog")),
                ("richer mana", engine.Land("", richer=("C", engine.NeedsArtifact()))),
                ("placed as colourless", engine.Land("C", placed_as_colourless=True)),
                ("mana for a mana", engine.Land("C", converts=engine.Conversion("{1}", "B"))),
                ("a type granted", engine.Land("C", grants=("Bog", "B"))),
                ("mana for a kind", engine.Land("C", only_for=engine.OnlyFor("B", "Elf"))),
                ("a second face", engine.Land("C", back="B")), ("a creature", engine.Land("C", creature=True)),
                ("life paid", engine.Land("C", pays_life=True)), ("a last turn", engine.Land("C", turns=3)),
                ("a place among those given up", engine.Land("C", given_up_as=2)),
                ("fewer than none given up", engine.Land("C", gives_up=-1)),
                ("half a land given up", engine.Land("C", gives_up=1.5)),
                ("a fetch land", engine.Fetch("Bog")), ("a land never played", engine.NeverPlayed())):
            with self.subTest(label):
                self.refused(f"Mire: {land}", lands={"Mire": land})

    def test_a_declaration_with_no_order_of_lands_is_refused(self):
        self.refused("land_place: None", land_place=None)

    def test_a_card_named_twice_is_refused(self):
        rocks = engine.Category.ROCKS
        for name, tables in (("Bog", {"sources": {rocks: ("Bog",)}}), ("Chief", {"sources": {rocks: ("Chief",)}}),
                             ("Lens", {"sources": {rocks: ("Lens",)}}),
                             ("Stone", {"sources": {rocks: ("Stone", "Stone")}}),
                             ("Chief", {"lands": {"Chief": engine.Land("C")}})):
            with self.subTest(name=name, tables=tables):
                self.refused(f"{name} is declared more than once", **tables)

    def test_a_never_counted_card_that_is_no_source_is_refused(self):
        for name in ("Bog", "Rite"):
            with self.subTest(name):
                self.refused(f"never_counted: {name}: 'a reason' is no source of the deck with its reason",
                             never_counted={name: "a reason"})

    def test_a_never_counted_card_with_no_reason_is_refused(self):
        for reason in ("", " ", None):
            with self.subTest(reason=reason):
                self.refused(f"never_counted: Lens: {reason!r} is no source of the deck with its reason",
                             never_counted={"Lens": reason})

    def test_sources_published_as_no_rock_and_no_spell_are_refused(self):
        for category, names in ((engine.Category.LANDS, ("Gem",)), ("rocks", ("Gem",)),
                                (engine.Category.ROCKS, "Gem")):
            with self.subTest(category=category, names=names):
                self.refused(f"sources: {category!r}: {names!r} is no tuple of ROCKS or SPELLS",
                             sources={category: names})

    def test_a_key_of_its_own_that_every_record_has_is_refused(self):
        for key in ("mana_by_turn", "curve_out_games"):
            with self.subTest(key):
                self.refused(f"first_turns: {key!r} is a key of every deck's record", first_turns=("own_turns", key))


class BothLoopsTests(unittest.TestCase):
    """The counting of a game into the record is written twice, in the
    engine's loop and in titan-convergence's: the same rules, asked of both.
    hoard-and-bleed: Command Tower, a mana of {B} or {R} a turn; Lotus Petal
    {0}, one mana once; Lightning Greaves {2}; Smaug, Wicked Worm {3}{B}{R}.
    titan-convergence: Wastes {C}; Mana Vault {1}, {C}{C}{C} once, kept until a
    cost needs it; Mind Stone {2}, {C}; Titan's Presence {3}; Zhulodok, Void
    Gorger {5}{C}. Each other card is a filler that is never castable."""

    LAND = {"hoard-and-bleed": "Command Tower", TITAN: "Wastes"}
    ONE_SHOT = {"hoard-and-bleed": "Lotus Petal", TITAN: "Mana Vault"}

    def test_the_commander_counts_from_its_first_payable_turn_on(self):
        # Four lands, a turn each. Turn 4 draws the rock used up once: Smaug's
        # five (four lands and the Petal), Zhulodok's six (four lands, less
        # one for the Vault, and three). Turn 5 makes four again, and he counts
        # as payable by then all the same. Without the rock, never.
        for deck_id, land in self.LAND.items():
            for draws, turns, by_turn in (([FILLER] * 3 + [self.ONE_SHOT[deck_id]], [4], [0] * 3 + [1] * 7),
                                          ([], [], [0] * 10)):
                with self.subTest(deck=deck_id, draws=draws):
                    stats = game(deck_id, [land] * 4, draws)
                    self.assertEqual(mana(stats, 5)[4], 4)
                    self.assertEqual((stats["commander_castable_turn"], count(stats, 10, "commander_by_turn")),
                                     (turns, by_turn))

    def test_the_kept_hand_and_its_lands_are_counted_as_the_game_starts(self):
        # Three lands: kept. Six fillers and a land go back; two lands are kept
        # on the free mulligan. Dealt twice, then a third time, they lose a
        # filler. What the turns draw (a land each) is no land of the hand.
        for deck_id, land in self.LAND.items():
            poor, two = [land] + [FILLER] * 6, [land] * 2 + [FILLER] * 5
            rest = [land] * 2 + [FILLER] * 11 + [land]
            deals = iter([rest + poor, rest[1:] + [FILLER] + two])
            for label, stats, expected in (
                    ("first", game(deck_id, [land] * 3, [land] * 4), ({0: 1}, {3: 1})),
                    ("free", run(deck_id, rest + poor, lambda cards: cards.__setitem__(slice(None), next(deals))),
                     ({1: 1}, {2: 1})),
                    ("paid", paid_mulligan(deck_id, poor), ({2: 1}, {1: 1}))):
                with self.subTest(label, deck=deck_id):
                    self.assertEqual((dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"])), expected)

    def test_a_land_that_leaves_the_kept_hand_before_turn_1_is_counted_in_it(self):
        # titan-convergence alone: Gemstone Caverns begins the game on the
        # battlefield, a card exiled for it. Two lands in the hand; two mana on
        # turn 1, the Caverns' and a Wastes'.
        with patch.object(random, "random", return_value=0.0):
            stats = game(TITAN, ["Gemstone Caverns", "Wastes"])
        self.assertEqual((dict(stats["hand_land_counts"]), mana(stats, 2)), ({2: 1}, [2, 2]))

    def test_a_game_curves_out_on_a_castable_spell_each_of_turns_1_to_4(self):
        # One land. hoard-and-bleed: a Petal a turn, from the hand and then the
        # draws, casts the Greaves until they run out. titan-convergence: the
        # Wastes casts the Vault on turn 1, 3 mana, and the two make 4 until
        # Mind Stone is drawn: the Vault, tapped for it, is spent, and the next
        # turn makes 2, too few for the Presence.
        def played(deck_id, last):
            if deck_id == TITAN:
                return game(TITAN, ["Wastes", "Mana Vault", "Titan's Presence"], [FILLER] * (last - 1) + ["Mind Stone"])
            return game(deck_id, ["Command Tower", "Lotus Petal", "Lightning Greaves"],
                        [FILLER] + ["Lotus Petal"] * (last - 1))
        for deck_id in self.LAND:
            for last, castable, curved in ((3, [1, 1, 1, 0, 0], 0), (4, [1, 1, 1, 1, 0], 1)):
                with self.subTest(deck=deck_id, last=last):
                    stats = played(deck_id, last)
                    self.assertEqual((count(stats, 5, "castable_spell_by_turn"), stats["curve_out_games"]),
                                     (castable, curved))

    def test_a_curve_broken_on_turn_2_alone_is_no_curve(self):
        # One land. hoard-and-bleed: a Petal on turns 1, 3 and 4 casts the
        # Greaves. titan-convergence: turn 1 makes 3 with the Vault, the
        # Presence's cost, then spends it on Mind Stone; turn 2 makes 2; turn
        # 3's second Wastes makes 3 again.
        for deck_id, stats in (
                ("hoard-and-bleed", game("hoard-and-bleed", ["Command Tower", "Lotus Petal", "Lightning Greaves"],
                                         [FILLER] * 2 + ["Lotus Petal"] * 2)),
                (TITAN, game(TITAN, ["Wastes", "Mana Vault", "Titan's Presence", "Mind Stone"],
                             [FILLER] * 2 + ["Wastes"]))):
            with self.subTest(deck=deck_id):
                self.assertEqual((count(stats, 4, "castable_spell_by_turn"), stats["curve_out_games"]),
                                 ([1, 0, 1, 1], 0))

    def test_a_curve_broken_on_turn_1_stays_broken(self):
        # Two lands and nothing to cast until turn 2 draws Lightning Greaves
        # {2}, castable from then on.
        for deck_id, land in self.LAND.items():
            with self.subTest(deck=deck_id):
                stats = game(deck_id, [land] * 2, [FILLER, "Lightning Greaves"])
                self.assertEqual((count(stats, 4, "castable_spell_by_turn"), stats["curve_out_games"]),
                                 ([0, 1, 1, 1], 0))


class LandRuleTests(unittest.TestCase):
    """Which cards are lands: a card whose front face is one, and a card the
    deck declares in ``lands``. Of the decks chain-ignition alone holds a
    transforming card with a land back, Ojer Axonil, so games of two others
    are played with one added."""

    def test_a_transforming_card_with_a_land_back_is_a_spell(self):
        # Search for Azcanta {1}{U}, Legendary Enchantment, and Ojer Axonil,
        # Deepest Might {2}{R}{R}, Legendary Creature, transform into a land on
        # the battlefield; neither can be played as one. As many basics as the
        # card costs: castable from the turn of the last one, never a land
        # drop, and the kept hand holds the basics alone.
        azcanta = {"type_line": "Legendary Enchantment // Legendary Land", "mana_cost": "{1}{U}", "cmc": 2,
                   "layout": "transform"}
        for deck_id, basic, cost, card, data in (
                ("tidal-legion", "Island", 2, "Search for Azcanta // Azcanta, the Sunken Ruin", azcanta),
                *((deck, "Mountain", 4, "Ojer Axonil, Deepest Might // Temple of Power", None)
                  for deck in ("chain-ignition", "zada-hedron-grinder"))):
            with self.subTest(deck=deck_id, card=card):
                sim, metadata = deck_module(deck_id).ENGINE, {**METADATA, **({card: data} if data else {})}
                self.assertEqual(sim.classify_cards([basic, card], metadata),
                                 {"lands": [basic], "rocks": [], "spells": [card]})
                stats = self.play(sim, [basic] * cost + [card], metadata)
                self.assertEqual(([stats["mana_by_turn"][turn][0] for turn in TURNS],
                                  [stats["castable_spell_by_turn"][turn] for turn in TURNS],
                                  dict(stats["hand_land_counts"])),
                                 ([min(turn, cost) for turn in TURNS], [int(turn >= cost) for turn in TURNS],
                                  {cost: 1}))

    def test_a_declared_land_is_one_whatever_its_card_data_says(self):
        # With a type line that names its spell half alone, a declared spell //
        # land card is still a land of the kept hand (a hand of one source
        # would be mulliganed) and the turn-2 land drop: Soporific Springs
        # untapped, Valakut Stoneforge tapped. It is published as a land,
        # with its type line lost too, which no run plays.
        for deck_id, basic, name, second in (
                ("tidal-legion", "Island", "Sink into Stupor // Soporific Springs", 2),
                ("zada-hedron-grinder", "Mountain", "Valakut Awakening // Valakut Stoneforge", 1)):
            for damage in ("", None, "Instant"):
                with self.subTest(deck=deck_id, card=name, type_line=damage):
                    sim = deck_module(deck_id).ENGINE
                    metadata = {**METADATA, name: {**METADATA[name], "type_line": damage}}
                    self.assertEqual(sim.classify_cards([name], metadata),
                                     {"lands": [name], "rocks": [], "spells": []})
                    if not damage:
                        with self.assertRaisesRegex(ValueError, f"^{name}: no type line in the card data$"):
                            sim.run_simulation([basic, name], metadata, 1)
                        continue
                    stats = self.play(sim, [basic, name], metadata)
                    self.assertEqual((dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"]),
                                      [stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)]),
                                     ({0: 1}, {2: 1}, [1, second, 2]))

    def test_any_other_card_with_a_land_face_needs_an_entry(self):
        # A modal card with a land back (how it is read is each deck's to
        # declare), one whose data does not say which kind it is, and a land
        # that transforms into a creature.
        modal = "Hydroelectric Specimen // Hydroelectric Laboratory"
        abbey = "Westvale Abbey // Ormendahl, Profane Prince"
        unsaid = {key: value for key, value in METADATA[modal].items() if key not in ("layout", "back_face")}
        for label, card, metadata in (("modal", modal, METADATA), ("no layout", modal, {**METADATA, modal: unsaid}),
                                      ("a land in front", abbey, METADATA)):
            with self.subTest(label, card=card):
                with self.assertRaisesRegex(ValueError, f"mana_simulation_tidal_legion: {card} has no land entry"):
                    deck_module("tidal-legion").ENGINE.run_simulation([card] + ["Island"] * 17, metadata, 1)

    def test_a_kept_game_names_a_land_with_no_entry_as_it_would_play_it(self):
        # No run gets there: it stops before its first shuffle. The decks'
        # tests deal a game by itself. Two of them: a hand that is kept.
        abbey = "Westvale Abbey // Ormendahl, Profane Prince"
        order = ["Sapphire Medallion"] * 18 + [abbey] * 2
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = deck_module("tidal-legion").ENGINE.commander_mulligan(list(order), METADATA, {abbey})
        with self.assertRaises(Exception) as refused:
            game.play_turn(1)
        self.assertIs(type(refused.exception), ValueError)
        self.assertIn(f"mana_simulation_tidal_legion: {abbey} has no land entry", str(refused.exception))

    def play(self, sim, hand, metadata):
        """One game's record: ``hand``, then cards that are no land and no
        spell read here."""
        order = ([*hand, *["Filler Card"] * (19 - len(hand))])[::-1]
        metadata = {**metadata, "Filler Card": {"type_line": "Sorcery"}}
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            try:
                return sim.run_simulation(list(order), metadata, 1)
            except ValueError as error:
                self.fail(f"the run stopped: {error}")


def malformed_entries(printed: dict) -> list[tuple[str, object, str]]:
    """Each way a card data entry can lack a type line, made from a sound entry
    with a back face, and what is said of it after the card's name: for the
    engine's command line and, in tests/test_export_simulation_results_helpers.py,
    the exporter."""
    def lost(face):
        return [("missing", {key: value for key, value in face.items() if key != "type_line"}),
                *((repr(line), {**face, "type_line": line})
                  for line in (None, 5, ["Land"], "", "  ", " // Land"))]
    front, back = "no type line in the card data", "no type line in the card data for its back face"
    return [*((f"type line {label}", entry, front) for label, entry in lost(printed)),
            *((f"entry {entry!r}", entry, front) for entry in (None, [], [1], "Land")),
            *((f"back face {face!r}", {**printed, "back_face": face}, back) for face in ({}, None, [], "", [1], "Land")),
            *((f"back face's type line {label}", {**printed, "back_face": face}, back)
              for label, face in lost(printed["back_face"]))]


class TypeLineTests(unittest.TestCase):
    def test_a_card_with_no_type_line_stops_the_run(self):
        # Read as of no type, the Stone would leave the Forge at {C}, and the
        # Druid and the Elder be no Elf, without a word. Each card in turn, the
        # Elder and the Word named by no declaration: no entry in the card data
        # or no front type line in it, for a run and an opening hand, before
        # the first shuffle.
        deck = engine.ManaDeck(
            "probe-deck", "BR", "{B}{R}",
            lands={"Forge": engine.Land("C", richer=("BR", engine.NeedsArtifact()), types="Meadow")},
            rocks={"Stone": engine.Rock("{1}", "C")}, creatures={"Druid": engine.Creature("B", per="Elf")},
            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.HAND,))}, discounted="Elf",
            reducers={"Banner": "{1}"}, deploys="Elf", payoffs=("Blade",))
        data = {name: {"type_line": line, "mana_cost": "{1}", "cmc": 1} for name, line in (
            ("Stone", "Artifact"), ("Druid", "Creature — Elf Druid"), ("Map", "Sorcery"), ("Banner", "Artifact"),
            ("Blade", "Artifact — Equipment"), ("Elder", "Creature — Elf"), ("Word", "Sorcery"))}
        data["Forge"] = {"type_line": "Land"}
        sim, decklist = engine.ManaEngine(deck), ["Forge"] * 12 + [name for name in data if name != "Forge"]
        self.assertEqual(len(sim.run_simulation(decklist, data, 2)["mana_by_turn"][1]), 2)
        for name, full in data.items():
            lost = [None, {}, *({**full, "type_line": line} for line in ("", " ", None, " // Sorcery"))]
            for card in lost:
                metadata = {**data, name: card} if card is not None else {k: v for k, v in data.items() if k != name}
                for label, deal in (("a run", lambda: sim.run_simulation(decklist, metadata, 1)),
                                    ("an opening hand", lambda: sim.commander_mulligan(decklist, metadata, {"Forge"}))):
                    with self.subTest(label, name=name, card=card), patch.object(engine.random, "shuffle") as shuffle:
                        with self.assertRaises(Exception) as refused:
                            deal()
                        self.assertEqual((type(refused.exception), str(refused.exception)),
                                         (ValueError, f"{name}: no type line in the card data"))
                        self.assertFalse(shuffle.called)

    def test_a_type_line_that_is_no_text_stops_a_deck_s_run_before_it_finds_the_lands(self):
        # Which cards are lands is read off their type lines: a number there
        # would end in an error that names no card. Alone, and beside a mana
        # cost that is no text either, of which the type line is named.
        for deck_id, name in (("witherbloom-the-balancer", "Llanowar Elves"),
                              ("anvil-chorus", "Swords to Plowshares")):
            sim = deck_module(deck_id).ENGINE
            decklist = sim.build_decklist(deck_data(deck_id))
            self.assertIn(name, decklist)
            for broken in ({"type_line": 5}, {"type_line": 5, "mana_cost": 5}):
                with self.subTest(deck=deck_id, card=name, broken=broken), \
                        patch.object(random, "shuffle") as shuffle:
                    with self.assertRaises(Exception) as stopped:
                        sim.run_simulation(decklist, {**METADATA, name: {**METADATA[name], **broken}}, 1)
                    self.assertEqual((type(stopped.exception), str(stopped.exception)),
                                     (ValueError, f"{name}: no type line in the card data"))
                    self.assertFalse(shuffle.called)

    def test_the_command_line_names_a_card_with_no_type_line_before_it_classifies(self):
        # A made-up deck, its Rite in no declaration, so its type line says
        # whether it is a land. Every malformed entry, and no entry at all, for
        # --json, which writes nothing, and for the console.
        repo = copied_repo(self, "hoard-and-bleed")
        (repo / module_file("probe-deck").relative_to(ROOT)).write_text(
            "from mana_engine_lib import Land, ManaDeck, ManaEngine\n"
            "if __name__ == '__main__':\n"
            "    ManaEngine(ManaDeck('probe-deck', 'B', '{B}', {'Bog': Land('B')}, {}, {})"
            ").main('Probe', 'It')\n")
        folder = repo / deck_file("probe-deck").parent.relative_to(ROOT)
        folder.mkdir()
        (folder / "deck.json").write_text(json.dumps({"decklist": [{"name": "Bog", "quantity": 9}, {"name": "Rite"}]}))
        rite = {"type_line": "Sorcery // Land", "back_face": {"type_line": "Land", "oracle_text": ""}}
        cases = [(label, {"Rite": entry}, said) for label, entry, said in malformed_entries(rite)]
        for label, entry, said in [*cases, ("no entry", {}, "no type line in the card data")]:
            (repo / METADATA_FILE.relative_to(ROOT)).write_text(json.dumps({"Bog": {"type_line": "Land"}, **entry}))
            for mode in (["--json"], ["--games", "1"]):
                with self.subTest(label, mode=mode):
                    done = run_copy(repo, "probe-deck", *mode)
                    self.assertEqual((done.returncode, done.stdout.splitlines(), done.stderr.splitlines()[-1]),
                                     (1, ["Building It decklist...", "Decklist: 10 cards"],
                                      f"ValueError: Rite: {said}"))
                    self.assertFalse((folder / "simulation.json").exists())


class ManaCostTests(unittest.TestCase):
    """The data is broken by hand: every card of the card data has a text for
    its cost. A blank cost that stops the run is in
    tests/test_mana_simulation_mana_cards.py (BlankManaCostTests)."""

    def test_a_card_whose_mana_cost_is_no_text_stops_the_run(self):
        # Each deck's own decklist, the card on top of the library, so that its
        # cost would be read in the first game: named before the first shuffle.
        # Unchecked, a mana creature, a search and a payoff end in an error
        # that names no card (an empty value, null too, in "no mana cost in the
        # card data"); so do any other spell and a spell // land card, but an
        # empty value makes them no castable spell, without a word; and the
        # cost of a land with no spell half and of the commander is not read.
        for kind, deck_id, name in (
                ("a mana creature", "witherbloom-the-balancer", "Llanowar Elves"),
                ("a mana creature", "hidden-legion", "Manaweft Sliver"),
                ("a search", "witherbloom-the-balancer", "Three Visits"),
                ("a search", "anvil-chorus", "Solemn Simulacrum"),
                ("a payoff", "tidal-legion", "Deeproot Pilgrimage"),
                ("a plain spell", "witherbloom-the-balancer", "Viscera Seer"),
                ("a plain spell", "anvil-chorus", "Swords to Plowshares"),
                ("a plain spell", "hidden-legion", "Changeling Outcast"),
                ("a spell // land card", "hoard-and-bleed", "Fell the Profane"),
                ("a rock", "witherbloom-the-balancer", "Sol Ring"),
                ("a land", "witherbloom-the-balancer", "Forest"),
                ("a land never played", "scorched-orbit", "Glacial Chasm"),
                ("the commander", "creeping-corruption", "Atraxa, Praetors' Voice"),
                ("the commander", "verdant-tide", "Eladamri, Korvecdal")):
            sim = deck_module(deck_id).ENGINE
            decklist = sorted(sim.build_decklist(deck_data(deck_id)), key=lambda card: card == name)
            self.assertEqual(decklist[-1] == name, kind != "the commander", name)
            for cost in (None, 0, False, [], {}, 5, True, ["{G}"], {"front": "{G}"}):
                metadata = {**METADATA, name: {**METADATA[name], "mana_cost": cost}}
                with self.subTest(kind, deck=deck_id, card=name, cost=cost), \
                        patch.object(random, "shuffle") as shuffle:
                    with self.assertRaises(Exception) as stopped:
                        sim.run_simulation(decklist, metadata, 1)
                    self.assertEqual((type(stopped.exception), str(stopped.exception)),
                                     (ValueError, f"{name}: the mana cost in the card data is not text"))
                    self.assertFalse(shuffle.called)

    def test_a_card_with_no_mana_cost_is_no_castable_spell(self):
        # Two Swamps and Viscera Seer {B}: castable from T1; with a blank cost,
        # or none, on no turn, and the run goes on. A mana creature with none
        # stops it, as one with a blank cost does (BlankManaCostTests).
        sim = deck_module("witherbloom-the-balancer").ENGINE

        def castable(name, cost):
            card = {key: value for key, value in METADATA[name].items() if key != "mana_cost"} | cost
            with patch.object(random, "shuffle"):
                stats = sim.run_simulation(dealt(["Swamp", "Swamp", name]),
                                           {**METADATA, "Blank": {"type_line": "Sorcery"}, name: card}, 1)
            return [stats["castable_spell_by_turn"][turn] for turn in (1, 2, 3)]
        self.assertEqual(castable("Viscera Seer", {"mana_cost": "{B}"}), [1, 1, 1])
        for cost in ({}, {"mana_cost": ""}, {"mana_cost": "  "}):
            with self.subTest(cost=cost):
                self.assertEqual(castable("Viscera Seer", cost), [0, 0, 0])
        with self.assertRaisesRegex(ValueError, "^Llanowar Elves: no mana cost in the card data$"):
            castable("Llanowar Elves", {})

    def test_a_card_with_spree_and_a_mode_that_does_not_read_stops_the_run(self):
        # One mode of the three that a Spree card of the deck has, or all of
        # them gone; the text as printed and with a blank before each line.
        name = "Great Train Heist"
        text = METADATA[name]["oracle_text"]
        self.assertEqual(text.count("\n+ {2} — "), 1)
        unread = "the cost of a Spree mode does not read in the card data"
        for mode, why in (("+ 2 — ", unread), ("+ {2 — ", unread), ("+ {2}R — ", unread), ("+ — ", unread),
                          ("{2} — ", unread), (None, unread),
                          ("+ {Q} — ", "mana_simulation_zada_hedron_grinder: {Q} in {Q}{R} is not priced here"),
                          ("+ {2//R} — ", "{2//R}{R} does not read as a mana cost")):
            broken = text.splitlines()[0] if mode is None else text.replace("\n+ {2} — ", "\n" + mode)
            for blank in ("", " "):
                with self.subTest(mode=mode, blank=blank):
                    said = stopped("zada-hedron-grinder", "Mountain", name,
                                   oracle_text=blank + broken.replace("\n", "\n" + blank))
                    self.assertTrue(said.startswith(f"{name}: {why}"), said)

    def test_a_cost_that_does_not_read_stops_the_run_drawn_or_not(self):
        # An ordinary spell, a mana creature, and an Aura in a deck with no
        # Forest for it. A cost with a blank front half is not one of nothing.
        for deck_id, basic, name in (("witherbloom-the-balancer", "Swamp", "Viscera Seer"),
                                     ("witherbloom-the-balancer", "Swamp", "Llanowar Elves"),
                                     ("perpetual-bloom", "Plains", "Utopia Sprawl")):
            module = module_name(deck_id)
            for cost, why in (("{Q}", f"{module}: {{Q}} in {{Q}} is not priced here"),
                              ("{1}{Q}", f"{module}: {{Q}} in {{1}}{{Q}} is not priced here"),
                              *((cost, f"{cost} does not read as a mana cost")
                                for cost in ("{G", "G", "{1}G", "1}{G}", "// {G}", " // {G}"))):
                with self.subTest(card=name, cost=cost):
                    said = stopped(deck_id, basic, name, mana_cost=cost)
                    self.assertTrue(said.startswith(f"{name}: {why}"), said)

    def test_a_card_with_spree_and_a_blank_front_half_stops_the_run(self):
        self.assertEqual(stopped("zada-hedron-grinder", "Mountain", "Great Train Heist", mana_cost="// {R}"),
                         "Great Train Heist: // {R} does not read as a mana cost")

    def test_an_aura_with_no_cost_and_no_land_to_enchant_stops_the_run(self):
        self.assertEqual(stopped("perpetual-bloom", "Plains", "Utopia Sprawl", mana_cost=""),
                         "Utopia Sprawl: no mana cost in the card data")

    def test_a_card_whose_front_is_a_land_is_no_castable_spell_whatever_its_cost(self):
        # The data is broken by hand: no land has a mana cost. The third Swamp
        # waits in the hand for turn 3.
        sim = deck_module("witherbloom-the-balancer").ENGINE
        with patch.object(random, "shuffle"):
            stats = sim.run_simulation(dealt(["Swamp"] * 3), {
                **METADATA, "Blank": {"type_line": "Sorcery"}, "Swamp": {**METADATA["Swamp"], "mana_cost": "{B}"}}, 1)
        self.assertEqual([stats["castable_spell_by_turn"][turn] for turn in (1, 2, 3)], [0, 0, 0])


class RecordTests(unittest.TestCase):
    """The record's keys and types, and the empty record before play. A fixed
    game asserts only the few figures it is about, so the games do not show
    the whole record: a figure of another type can equal them (3.0 is 3), and
    a key too many goes unread."""

    SHARED_KEYS = {"mana_by_turn", "hand_land_counts", "mulligan_attempts", "commander_castable_turn",
                   "commander_by_turn", "castable_spell_by_turn", "curve_out_games", "tapped_land_turns"}
    FIVE_COLOURS = {"w_by_turn", "u_by_turn", "b_by_turn", "r_by_turn", "g_by_turn", "zero_w_by_turn",
                    "zero_u_by_turn", "zero_b_by_turn", "zero_r_by_turn", "zero_g_by_turn"}
    COLOUR_KEYS = {"anvil-chorus": {"w_by_turn", "zero_w_by_turn"}, "broodfire-hatchery": FIVE_COLOURS,
                   "chain-ignition": {"u_by_turn", "r_by_turn", "zero_u_by_turn", "zero_r_by_turn"},
                   "creeping-corruption": {"w_by_turn", "u_by_turn", "b_by_turn", "g_by_turn", "zero_w_by_turn",
                                           "zero_u_by_turn", "zero_b_by_turn", "zero_g_by_turn"},
                   "eternal-agony": {"b_by_turn", "r_by_turn", "zero_b_by_turn", "zero_r_by_turn"},
                   "eternal-harvest": {"b_by_turn", "g_by_turn", "zero_b_by_turn", "zero_g_by_turn"},
                   "exponential-growth": {"u_by_turn", "g_by_turn", "zero_u_by_turn", "zero_g_by_turn"},
                   "gathering-shadow": {"u_by_turn", "b_by_turn", "r_by_turn", "zero_u_by_turn", "zero_b_by_turn",
                                        "zero_r_by_turn"},
                   "hidden-legion": FIVE_COLOURS, "perpetual-bloom": FIVE_COLOURS,
                   "scorched-orbit": FIVE_COLOURS, "stampede-acres": FIVE_COLOURS,
                   "hoard-and-bleed": {"b_by_turn", "r_by_turn", "zero_b_by_turn", "zero_r_by_turn"},
                   "the-white-forge": {"w_by_turn", "zero_w_by_turn"},
                   "tidal-legion": {"u_by_turn", "zero_u_by_turn"}, "verdant-tide": {"g_by_turn", "zero_g_by_turn"},
                   "witherbloom-the-balancer": {"b_by_turn", "g_by_turn", "zero_b_by_turn", "zero_g_by_turn"},
                   TITAN: set(),
                   "zada-hedron-grinder": {"r_by_turn", "zero_r_by_turn"}}

    def test_the_record_holds_exactly_the_decks_keys(self):
        # Read off the empty record: a run on one with a key missing, or with
        # a figure of its own begun as the other kind, stops before it
        # returns any.
        for deck_id in EVERY_DECK:
            with self.subTest(deck=deck_id):
                record, own = engine.new_record(deck_module(deck_id).DECK), FIGURES.get(deck_id, {})
                self.assertEqual(set(record), self.SHARED_KEYS | self.COLOUR_KEYS[deck_id] | set(own))
                self.assertEqual({key: record[key] for key in own},
                                 {key: [] if kind == "turns" else {turn: {"lists": [], "counts": 0}[kind]
                                                                   for turn in TURNS} for key, kind in own.items()})

    def test_a_run_and_a_merged_run_return_the_decks_keys_and_whole_numbers(self):
        for deck_id, colours in EVERY_DECK.items():
            sim = deck_module(deck_id).ENGINE
            cards = sim.build_decklist(deck_data(deck_id))
            first, second = sim.run_simulation(cards, METADATA, 20), sim.run_simulation(cards, METADATA, 30)
            merged = sim.merge_stats([first, second])
            for label, record, games in (("a run", first, 20), ("merged", merged, 50)):
                with self.subTest(label, deck=deck_id):
                    self.assertEqual((len(record), misfits(record, games, colours, FIGURES.get(deck_id, {}))),
                                     ({"anvil-chorus": 10, "broodfire-hatchery": 18, "chain-ignition": 12,
                                       "creeping-corruption": 16, "eternal-agony": 12, "eternal-harvest": 12,
                                       "exponential-growth": 12, "gathering-shadow": 14, "hidden-legion": 21,
                                       "hoard-and-bleed": 12, "perpetual-bloom": 18, "scorched-orbit": 18,
                                       "stampede-acres": 18, "the-white-forge": 10, "tidal-legion": 11, TITAN: 9,
                                       "verdant-tide": 11, "witherbloom-the-balancer": 12,
                                       "zada-hedron-grinder": 11}[deck_id], []))

    def test_a_turn_of_more_than_a_hundred_mana_is_a_record_as_any_other(self):
        # titan-convergence: five Wastes, Forsaken Monument (turn 5) and the
        # deck's ten dearest spells, of mana value 13, 12 three times, 11 and 10
        # five times: 110. Turn 10 draws Basalt Monolith: 3, and the pair pays
        # for them all. Zhulodok was payable on turn 6, off ten mana.
        dearest = ["Emrakul, the Promised End", "Rise of the Eldrazi", "Emrakul, the World Anew",
                   "Blightsteel Colossus", "Metalwork Colossus", "Ulamog, the Defiler", "Ulamog, the Ceaseless Hunger",
                   "Kozilek, the Great Distortion", "Kozilek, Butcher of Truth", "Emrakul, the Exigent Doom"]
        stats = game(TITAN, ["Wastes"] * 5 + ["Forsaken Monument", dearest[0]], [*dearest[1:], "Basalt Monolith"])
        self.assertEqual((mana(stats, 10), misfits(stats, 1, "", FIGURES[TITAN])),
                         ([1, 2, 3, 4, 5, 10, 10, 10, 10, 113], []))

    def test_a_merged_run_keeps_the_figures_of_titans_own(self):
        # Seven mana on turn 7 off a Wastes a turn; on turn 5 with Sol Ring's
        # two; never off three Wastes.
        chunks = [game(TITAN, hand, draws) for hand, draws in (
            (["Wastes"] * 5, ["Wastes"] * 2), (["Wastes"] * 5 + ["Sol Ring"], []), (["Wastes"] * 3, []))]
        self.assertEqual(deck_module(TITAN).ENGINE.merge_stats(chunks)["cascade_ready_turns"], [7, 5])

    def test_merging_leaves_its_records_as_they_were(self):
        for deck_id in EVERY_DECK:
            with self.subTest(deck=deck_id):
                sim = deck_module(deck_id).ENGINE
                cards = sim.build_decklist(deck_data(deck_id))
                records = [sim.run_simulation(cards, METADATA, games) for games in (20, 30)]
                before = copy.deepcopy(records)
                sim.merge_stats(records)
                self.assertEqual(records, before)


def made_up_game(deck, order, metadata):
    """The record of one game of a made-up deck, dealt in ``order``: the last
    seven cards are the opening hand, then the draws, from the end."""
    with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return engine.ManaEngine(deck).run_simulation(list(order), metadata, 1)


class TurnsCastsTests(unittest.TestCase):
    """What a turn casts, and the mana cards no mulligan counts."""

    def test_each_deck_names_the_mana_cards_no_mulligan_counts(self):
        # Read off the declarations: the decks' games show each of these left
        # out, not that every other rock and mana creature is counted.
        self.assertEqual({deck_id: sorted(cards) for deck_id in EVERY_DECK
                          if (cards := deck_module(deck_id).DECK.never_counted)}, {
            "chain-ignition": ["Mox Amber"], "exponential-growth": ["Kami of Whispered Hopes"],
            "hidden-legion": ["Three Tree Mascot"], "the-white-forge": ["Forsaken Monument"],
            TITAN: ["Extraplanar Lens", "Forsaken Monument"],
            "verdant-tide": ["Badgermole Cub", "Circle of Dreams Druid", "Llanowar Tribe", "Marwyn, the Nurturer"],
            "witherbloom-the-balancer": ["Badgermole Cub", "Bloom Tender", "Enduring Vitality"]})

    def test_a_turn_casts_every_search_its_mana_pays_for(self):
        # Made up: three searches, {1} each, that put a Field onto the
        # battlefield untapped; two Fields in the hand, three in the library.
        # Turn 1: the Field pays the first, whose find pays the second, whose
        # find pays the third. Turn 2 opens with those four and the turn's
        # Field: 5, all there are.
        maps = ["Map A", "Map B", "Map C"]
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    **{name: {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1} for name in maps}}
        order = ["Field"] * 3 + ["Blank"] * 12 + ["Field"] * 2 + maps + ["Blank"] * 2
        deck = engine.ManaDeck(
            "probe-deck", "W", "{W}",
            lands={"Field": engine.Land("W", types="Meadow")}, rocks={},
            searches={name: engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,)) for name in maps})
        stats = made_up_game(deck, order, metadata)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)], [1, 5, 5, 5])

    def test_a_turn_casts_every_search_in_an_order_of_the_decks_own(self):
        # Made up: two Maps {1}, each for a Field onto the battlefield
        # untapped, then the Stone {1}, {C}{C}, against the engine's own order
        # of rocks before searches. T1: the Field pays Map A, whose find pays
        # Map B, whose find pays the Stone: 2. T2: the Field of T1, T2's, the
        # two found and {C}{C}: 6. T3, no land: 6. The Chart, before them all,
        # finds nothing and stays in the hand.
        names = ("Chart", "Map A", "Map B")
        metadata = {"Field": {"type_line": "Land"}, "Bog": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Stone": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1},
                    **{name: {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1} for name in names}}
        order = ["Field"] * 3 + ["Blank"] * 11 + ["Field", "Field", "Stone", "Map B", "Map A", "Chart", "Blank"]
        deck = engine.ManaDeck(
            "probe-deck", "W", "{W}",
            lands={"Field": engine.Land("W", types="Meadow"), "Bog": engine.Land("W", types="Marsh")},
            rocks={"Stone": engine.Rock("{1}", "C C")},
            searches={name: engine.LandSearch("Marsh" if name == "Chart" else "Meadow", (engine.Goes.BATTLEFIELD,))
                      for name in names[::-1]}, cast_order=(*names, "Stone"))
        stats = made_up_game(deck, order, metadata)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], [2, 6, 6])

    def test_an_order_of_the_decks_own_may_put_a_search_before_a_rock(self):
        # Made up, to play one hand by both orders: verdant-tide casts its four
        # searches before the Necklace of Girion and after Sol Ring. T1: the Field pays the Map {1}, for a tapped
        # Field, and nothing is left for the Stone {1}, {C}{C}: 1. T2: three
        # Fields pay it: two and {C}{C}, 4. The other way round, or with no
        # order: T1 the Stone pays the Map, 2; T2 three Fields and the Stone, 5.
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Stone": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1},
                    "Map": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1}}
        for cast_order, mana in ((("Map", "Stone"), [1, 4]), (("Stone", "Map"), [2, 5]), ((), [2, 5])):
            with self.subTest(cast_order=cast_order):
                deck = engine.ManaDeck(
                    "probe-deck", "W", "{W}",
                    lands={"Field": engine.Land("W", types="Meadow")}, rocks={"Stone": engine.Rock("{1}", "C C")},
                    searches={"Map": engine.LandSearch("Meadow", (engine.Goes.TAPPED,))}, cast_order=cast_order)
                order = ["Field"] + ["Blank"] * 13 + ["Field", "Field", "Stone", "Map"] + ["Blank"] * 3
                stats = made_up_game(deck, order, metadata)
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2)], mana)

    def test_an_order_of_the_decks_own_casts_a_name_once_a_turn(self):
        # Made up: a deck holds one of each. T1: the Field and the Gem {0},
        # {C}{C}, 3, pay one Druid {1} of the two; without a cast_order, both.
        # T2 (no land): 3 and one {G} each.
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Gem": {"type_line": "Artifact", "mana_cost": "{0}", "cmc": 0},
                    "Druid": {"type_line": "Creature — Druid", "mana_cost": "{1}", "cmc": 1}}
        for cast_order, mana in ((("Gem", "Druid"), [3, 4, 5]), ((), [3, 5, 5])):
            with self.subTest(cast_order=cast_order):
                deck = engine.ManaDeck(
                    "probe-deck", "G", "{G}", lands={"Field": engine.Land("G")},
                    rocks={"Gem": engine.Rock("{0}", "C C")}, searches={}, creatures={"Druid": engine.Creature("G")},
                    cast_order=cast_order)
                stats = made_up_game(deck, ["Blank"] * 14 + ["Field", "Gem", "Druid", "Druid"] + ["Blank"] * 3,
                                     metadata)
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], mana)


class MulliganTests(unittest.TestCase):
    """The one mulligan rule (Simulation.should_mulligan), on made-up cards:
    what each kind of land and of source pays for a hand that draws nothing.
    The decks' own hands are in their files' tests of the mulligan."""

    LANDS = {
        "Plain": engine.Land("W", types="Meadow"), "Wood": engine.Land("G", types="Forest"),
        "Waste": engine.Land("C"), "Bog": engine.Land("G", engine.Tapped()), "Vein": engine.Land("C C"),
        "Road": engine.Fetch("Forest Meadow"),
        "Gate": engine.Land("W", back="G"), "Den": engine.Land("C", only_for=engine.OnlyFor("G", "Elf")),
        "Tale": engine.Land("W", turns=2), "Page": engine.Land("G", turns=2), "Chasm": engine.NeverPlayed(),
        "Song // Ruins": engine.Land("W"), "Steppe": engine.Land("G", engine.NeedsOtherLands(3)),
        "Camp": engine.Land("C", richer=("WG", engine.EnteredOrLand("Forest")))}
    ROCKS = {"Stone": engine.Rock("{1}", "C C"), "Seal": engine.Rock("{2}", "WG"),
             "Petal": engine.Rock("{0}", "WG", once=True), "Vault": engine.Rock("{1}", "C C C", once=True)}
    CREATURES = {"Elf": engine.Creature("G"), "Monk": engine.Creature("W"), "Squire": engine.Creature("W"),
                 "Druid": engine.Creature("G"), "Giant": engine.Creature("G"), "Elder": engine.Creature("G"),
                 "Vine": engine.LandAura("G", "Forest"), "Kami": engine.Creature("G"),
                 "Twins": engine.Creature("G")}
    # Mana value and cost of each card that is no land.
    COSTS = {"Stone": (1, "{1}"), "Seal": (2, "{2}"), "Petal": (0, "{0}"), "Vault": (1, "{1}"), "Elf": (1, "{G}"),
             "Monk": (1, "{G}"), "Squire": (1, "{W}"), "Druid": (2, "{G}{G}"), "Giant": (3, "{2}{G}"),
             "Elder": (3, "{G}{G}{G}"), "Vine": (1, "{G}"), "Kami": (1, "{G}"), "Map": (1, "{G}"), "Blank": (0, ""),
             "Relay": (2, "{2}"), "Colossus": (4, "{4}"), "Twins": (2, "{G}{W}"), "Idol": (3, "{3}")}
    METADATA = {**{name: {"type_line": "Basic Land" if name in ("Plain", "Wood") else "Land"} for name in LANDS},
                **{name: {"type_line": "Creature — Human", "mana_cost": cost, "cmc": value}
                   for name, (value, cost) in COSTS.items()},
                "Song // Ruins": {"type_line": "Sorcery // Land", "mana_cost": "{4}{W}", "cmc": 5},
                "Queen": {"type_line": "Legendary Creature — Human", "mana_cost": "{9}", "cmc": 9}}
    METADATA["Elf"]["type_line"] = "Creature — Elf"
    METADATA["Vine"]["type_line"] = "Enchantment — Aura"
    METADATA["Map"]["type_line"] = METADATA["Blank"]["type_line"] = "Sorcery"
    for name in (*ROCKS, "Relay", "Colossus", "Idol"):
        METADATA[name]["type_line"] = "Artifact"

    def kept(self, sevens, library=(), **facts):
        """The game kept where the shuffles deal these hands, each filled up
        with Blanks, in turn and the last for good; ``library``, of which the
        hand draws nothing, is the same each time. Every order holds the same
        cards: what another hand has lies among the library's Blanks."""
        deck = engine.ManaDeck("probe-deck", "WG", "{9}", **{
            "lands": self.LANDS, "rocks": self.ROCKS, "creatures": self.CREATURES,
            "searches": {"Map": engine.LandSearch("Forest", (engine.Goes.TAPPED,))},
            "never_counted": {"Kami": "a reason"}, "commander": "Queen", **facts})
        sevens = [[*seven, *["Blank"] * (7 - len(seven))] for seven in sevens]
        cards = sum((Counter(seven) for seven in sevens), Counter(library) + Counter(["Blank"] * 7))
        orders = [[*(cards - Counter(seven)).elements(), *reversed(seven)] for seven in sevens]
        deals = iter([*orders, *[orders[-1]] * 2])
        with patch.object(engine.random, "shuffle", lambda order: order.__setitem__(slice(None), next(deals))):
            return engine.ManaEngine(deck).commander_mulligan(
                list(orders[0]), self.METADATA, {name for name in deck.lands if name in cards})

    def bottomed(self, seven, library=(), **facts):
        """The card a third hand puts on the bottom, the first two all Blanks:
        of five lands or more the lowest of them; of fewer a Blank, of mana
        value 0, where each source in it is castable, else the dearest that
        is not."""
        game = self.kept([[], [], seven], library, **facts)
        self.assertEqual((game.mulligan_attempt, len(game.hand)), (2, 6))
        (bottom,) = (Counter([*seven, *["Blank"] * (7 - len(seven))]) - Counter(game.hand)).elements()
        self.assertEqual(game.library[0], bottom)
        return bottom

    def test_a_land_and_a_source_it_casts_are_a_hand(self):
        # Each hand is dealt again until the third is kept: 0 or 2 mulligans.
        for hand, library, taken in (
                # {G} by a green land, and by no other: the colour. {2} by one
                # land: the number. The Stone's {C}{C} pays the Seal.
                (["Wood", "Elf"], [], 0), (["Plain", "Elf"], [], 2), (["Wood", "Seal"], [], 2),
                (["Wood", "Stone", "Seal"], [], 0),
                # A land that enters tapped pays from the turn after.
                (["Bog", "Elf"], [], 0),
                # A fetch land pays as a land it can find: a Wood, a Plain.
                (["Road", "Elf"], ["Wood", "Plain"], 0), (["Road", "Squire"], ["Wood", "Plain"], 0),
                (["Road", "Elf"], ["Plain"], 2), (["Road", "Elf"], [], 2),
                # A land of two mana pays two; one of two faces is either.
                (["Vein", "Seal"], [], 0), (["Gate", "Elf"], [], 0), (["Gate", "Squire"], [], 0),
                # {G} for Elf spells alone, {C} for any.
                (["Den", "Elf"], [], 0), (["Den", "Monk"], [], 2), (["Den", "Stone"], [], 0),
                # A rock that is used up is a source.
                (["Wood", "Petal"], [], 0), (["Wood", "Vault"], [], 0),
                # An Aura needs a land it enchants: a Bog is no Forest.
                (["Wood", "Vine"], [], 0), (["Bog", "Vine"], [], 2),
                # Not a card the deck never counts, nor a land search.
                (["Wood", "Kami"], [], 2), (["Wood", "Map"], ["Wood"], 2)):
            with self.subTest(hand=hand, library=library):
                self.assertEqual(self.kept([hand], library).mulligan_attempt, taken)

    def test_a_hand_with_no_land_goes_back(self):
        # The Petal pays the Stone, whose {C}{C} pays the Seal: three sources
        # it can cast. The Chasm, never played, is no land.
        for hand, taken in ((["Petal", "Stone", "Seal"], 2), (["Petal", "Stone", "Seal", "Chasm"], 2),
                            (["Petal", "Stone", "Seal", "Wood"], 0), (["Wood", "Chasm"], 2)):
            with self.subTest(hand=hand):
                self.assertEqual(self.kept([hand]).mulligan_attempt, taken)

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        # The front face says what is a land: the Ruins are a source of the
        # hand and none of the five; nor is the Chasm, never played.
        for hand, taken in ((["Wood"] * 5, 0), (["Wood"] * 6, 2), (["Wood"] * 5 + ["Song // Ruins"], 0),
                            (["Song // Ruins"] * 7, 0), (["Wood"] * 5 + ["Chasm"], 0), (["Wood", "Song // Ruins"], 0)):
            with self.subTest(hand=hand):
                self.assertEqual(self.kept([hand]).mulligan_attempt, taken)

    def test_a_land_that_needs_two_others_is_no_source(self):
        # The Lotus takes two lands; the Coffers make {G} for each Forest less
        # two. Beside one Wood neither makes mana, and the Elf, cast off the
        # Wood, is the second source. The Lake takes one land, so beside a
        # Wood it is played on turn 2; the Grove, a Forest itself, makes {G}
        # for each Forest less one: beside a Wood, one. None pays for the Elf
        # as the only land. All are lands for the limit of five.
        lotus, coffers, lake, grove = ({"Lotus": engine.Land("G", gives_up=2)},
                                       {"Coffers": engine.Land(engine.PerType("G", "Forest", less=2))},
                                       {"Lake": engine.Land("G", gives_up=1)},
                                       {"Grove": engine.Land(engine.PerType("G", "Forest", less=1), types="Forest")})
        wood = {"Wood": self.LANDS["Wood"]}
        for land, beside_one in ((lotus, 2), (coffers, 2), (lake, 0), (grove, 0)):
            (name,) = land
            for hand, taken in ((["Wood", name], beside_one), ([name, "Elf"], 2),
                                (["Wood", name, "Elf"], 0), (["Wood", "Wood", name], 0), (["Wood"] * 5 + [name], 2)):
                with self.subTest(hand=hand), patch.object(
                        MulliganTests, "METADATA", {**self.METADATA, name: {"type_line": "Land"}}):
                    self.assertEqual(self.kept([hand], lands={**wood, **land}, creatures={"Elf": self.CREATURES["Elf"]},
                                               searches={}, never_counted={}).mulligan_attempt, taken)

    def test_a_land_whose_mana_another_s_pays_for_is_a_source(self):
        # The Ridge makes nothing alone, and {W}{G} once a Wood's {G} pays: the
        # two are two sources. A second Ridge has no other mana to pay with and
        # counts all the same: each is judged alone.
        lands = {"Wood": self.LANDS["Wood"], "Ridge": engine.Land("", converts=engine.Conversion("{1}", "W G"))}
        deck = engine.ManaDeck("probe-deck", "WG", "{9}", lands, {}, {})
        metadata = {"Wood": {"type_line": "Land"}, "Ridge": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"}}
        for hand in (["Wood", "Ridge"], ["Ridge", "Ridge"]):
            with self.subTest(hand=hand):
                stats = made_up_game(deck, ["Blank"] * 15 + hand, metadata)
                self.assertEqual(dict(stats["mulligan_attempts"]), {0: 1})

    def test_a_land_that_never_makes_mana_is_no_source(self):
        # Asked of the rule itself: no game shows it. A ManaDeck refuses a land
        # with no mana at all (Eye of Ugin), and a land never played is no land
        # in a game.
        self.assertEqual([engine.is_source(land) for land in (engine.Land(""), engine.NeverPlayed(),
                                                              engine.Land("C"))], [False, False, True])

    def test_the_third_hand_is_kept_whatever_it_holds(self):
        # Two hands go back; the first is free, the second costs a card.
        for third, left in (([], 6), (["Wood"] * 7, 6)):
            with self.subTest(third=third):
                game = self.kept([[], [], third, ["Wood", "Wood"]])
                self.assertEqual((game.mulligan_attempt, len(game.hand)), (2, left))
        self.assertEqual([(game.mulligan_attempt, len(game.hand)) for game in (
            self.kept([["Wood", "Wood"]]), self.kept([[], ["Wood", "Wood"]]))], [(0, 7), (1, 7)])

    def test_a_paid_mulligan_bottoms_the_sources_the_hand_cannot_cast(self):
        for seven, library, bottom in (
                # The number: one land for {2}; two for it, one of them tapped
                # on its turn.
                (["Wood", "Seal"], [], "Seal"), (["Wood", "Wood", "Seal"], [], "Blank"),
                (["Wood", "Bog", "Seal"], [], "Blank"),
                # The mana of a source the hand casts: the Elf's {G} beside the
                # Wood's pays {G}{G}, and with a second Elf's {2}{G}.
                (["Wood", "Druid"], [], "Druid"), (["Wood", "Elf", "Druid"], [], "Blank"),
                (["Wood", "Elf", "Elf", "Giant"], [], "Blank"),
                # The Petal's one mana pays the Elf or the Druid's second {G},
                # not both; beside a Wood it is that second {G}.
                (["Wood", "Petal", "Druid"], [], "Blank"), (["Plain", "Petal", "Elf", "Druid"], [], "Druid"),
                # Two rocks used up on one turn: the Plain pays the Vault, whose
                # {C}{C}{C} and the Petal's {G} pay {2}{G}. The Vault alone: no
                # {G}.
                (["Plain", "Petal", "Vault", "Giant"], [], "Blank"), (["Plain", "Vault", "Giant"], [], "Giant"),
                # {G} for Elf spells pays the Elf and not the Druid.
                (["Den", "Elf", "Druid"], [], "Druid"),
                # The Road can find a Wood, the second {G}; or no Forest.
                (["Road", "Wood", "Druid"], ["Wood", "Plain"], "Blank"),
                (["Road", "Wood", "Druid"], ["Plain"], "Druid"),
                # A land of two faces is either: the Elf stays for the one, the
                # Squire for the other, each on its own line of play. On no line
                # does the Gate make the Elf's {G} and then the {W} of {G}{W};
                # nor does the Road. The Monk ({G}) makes that {W} itself.
                (["Gate", "Elf", "Squire"], [], "Blank"), (["Gate", "Elf", "Twins"], [], "Twins"),
                (["Road", "Elf", "Twins"], ["Wood", "Plain"], "Twins"), (["Gate", "Monk", "Twins"], [], "Blank"),
                # The Camp makes {W} or {G} on the turn it enters and {C} after
                # it: one {G}, for the Elf or for the Monk, and none left to go
                # with the Elf's for the Druid. Beside a Wood, {G} on each turn.
                (["Camp", "Elf", "Monk"], [], "Blank"), (["Camp", "Elf", "Druid"], [], "Druid"),
                (["Camp", "Wood", "Druid"], [], "Blank"),
                # The Aura's {G} beside the Wood's.
                (["Wood", "Vine", "Druid"], [], "Blank"),
                # The Page of turn 1 is gone before two Bogs, tapped on their
                # turns, make their {G}; beside two Woods it is the third land.
                (["Page", "Bog", "Bog", "Elder"], [], "Elder"),
                (["Page", "Wood", "Wood", "Elder"], [], "Blank"),
                # Turn 3 is the last of the Tale, played after the Wood: a Plain
                # played on it pays the Giant {2}{G} beside the two; the Steppe,
                # tapped beside two lands, does not.
                (["Wood", "Tale", "Plain", "Giant"], [], "Blank"),
                (["Wood", "Tale", "Steppe", "Giant"], [], "Giant"),
                # A card never counted goes before a dearer source.
                (["Wood", "Wood", "Wood", "Giant", "Kami"], [], "Kami")):
            with self.subTest(seven=seven, library=library):
                self.assertEqual(self.bottomed(seven, library), bottom)

    def test_a_paid_mulligan_bottoms_a_land_first_from_five_lands_on(self):
        # The owner's rule of 2027-01-01. By the land order, on an empty
        # battlefield: the Bog, tapped; the Waste, {C}; the Plain and the Wood,
        # a colour each, the later name ranked higher. Of four lands a spell
        # goes, the dearest that is no castable source; with none, the dearest
        # source. Read off the library: a run's record shows five lands become
        # four, and not which card went.
        for seven, bottom in (
                (["Wood", "Plain", "Wood", "Plain", "Wood", "Relay", "Map"], "Plain"),
                (["Wood", "Wood", "Waste", "Plain", "Plain", "Colossus", "Blank"], "Waste"),
                (["Wood", "Waste", "Bog", "Plain", "Wood", "Colossus", "Relay"], "Bog"),
                # The Giant is a castable source of mana value 3.
                (["Wood", "Plain", "Wood", "Waste", "Wood", "Elf", "Giant"], "Waste"),
                (["Wood", "Wood", "Wood", "Wood", "Waste", "Plain", "Relay"], "Waste"),
                (["Wood", "Waste", "Bog", "Plain", "Relay", "Colossus", "Map"], "Colossus"),
                (["Wood", "Waste", "Bog", "Plain", "Relay", "Elf", "Giant"], "Relay"),
                (["Wood", "Waste", "Bog", "Plain", "Elf", "Giant", "Stone"], "Giant"),
                # The Ruins, a land its deck plays, are one of the five, and go
                # after a real land. The Chasm, never played, is none.
                (["Wood"] * 4 + ["Song // Ruins", "Relay", "Map"], "Wood"),
                (["Wood"] * 4 + ["Chasm", "Relay", "Map"], "Relay")):
            with self.subTest(seven=seven):
                self.assertEqual(self.bottomed(seven), bottom)

    def test_a_deployed_card_that_makes_mana_is_a_source(self):
        # The Idol, cast for being an Artifact, costs {3}, {2} with the
        # eminence; its {G} beside the Wood's pays the Druid, which the lands
        # do not. Never counted, it goes.
        facts = {"deployed_mana": {"Idol": "G"}, "deploys": "Artifact", "discounted": "Artifact", "eminence": "{1}"}
        for seven, never, bottom in ((["Wood", "Idol"], {}, "Idol"), (["Wood", "Plain", "Idol"], {}, "Blank"),
                                     (["Wood", "Plain", "Idol", "Druid"], {}, "Blank"),
                                     (["Wood", "Plain", "Druid"], {}, "Druid"),
                                     (["Wood", "Plain", "Idol"], {"Idol": "a reason"}, "Idol")):
            with self.subTest(seven=seven, never=never):
                self.assertEqual(self.bottomed(seven, never_counted=never, **facts), bottom)

    def test_a_land_that_copies_makes_what_a_fetch_land_found(self):
        # The Road can find a Wood, and the Mirror beside it makes a second {G}
        # for the Druid, whichever of the two the deck would find; or a Plain
        # alone.
        lands = {**{name: self.LANDS[name] for name in ("Plain", "Wood", "Road")},
                 "Mirror": engine.Land(engine.Copies())}
        with patch.object(MulliganTests, "METADATA", {**self.METADATA, "Mirror": {"type_line": "Land"}}):
            for library, bottom in ((["Wood", "Plain"], "Blank"), (["Plain", "Wood"], "Blank"), (["Plain"], "Druid")):
                with self.subTest(library=library):
                    self.assertEqual(self.bottomed(["Road", "Mirror", "Druid"], library, lands=lands), bottom)

    def test_a_land_that_takes_two_others_pays_three(self):
        # The Lotus waits for two lands and enters tapped; the turn after, its
        # {G}{G}{G} alone pay the Elder. Without it two Plains and a Road that
        # finds a Wood do not.
        lands = {name: self.LANDS[name] for name in ("Plain", "Wood", "Road")}
        lands["Lotus"] = engine.Land("G G G", engine.Tapped(), gives_up=2)
        creatures = {"Elder": self.CREATURES["Elder"]}
        metadata = {**self.METADATA, "Lotus": {"type_line": "Land"}}
        with patch.object(MulliganTests, "METADATA", metadata):
            for seven, bottom in ((["Plain", "Plain", "Road", "Lotus", "Elder"], "Blank"),
                                  (["Plain", "Plain", "Road", "Elder"], "Elder"),
                                  (["Plain", "Lotus", "Elder"], "Elder")):
                with self.subTest(seven=seven):
                    self.assertEqual(self.bottomed(seven, ["Wood"], lands=lands, creatures=creatures,
                                                   never_counted={}), bottom)

    def test_a_rock_that_adds_to_the_taps_of_others_is_read_from_the_turn_after(self):
        # Two Wastes pay the Relay {2}; from the next turn on each tap for {C}
        # adds one: {4} for the Colossus.
        lands = {name: self.LANDS[name] for name in ("Plain", "Waste")}
        rocks = {"Relay": engine.AddsToTaps("{2}", "C"), "Colossus": engine.Rock("{4}", "C C")}
        for seven, bottom in ((["Waste", "Waste", "Relay", "Colossus"], "Blank"),
                              (["Plain", "Plain", "Relay", "Colossus"], "Colossus")):
            with self.subTest(seven=seven):
                self.assertEqual(self.bottomed(seven, lands=lands, rocks=rocks, creatures={}, searches={},
                                               never_counted={}), bottom)


class CommanderCostTests(unittest.TestCase):
    """A commander whose cost falls for the creatures out (LessPerCreature),
    where witherbloom-the-balancer's shows less: {1} a creature, and each it
    counts costs {G}, so a creature takes as much mana as it saves and none
    makes her payable the turn it is cast; she is never cast; no reducer; the
    creatures assumed never get fewer. Made up: a Field ({G}) a turn while the
    hand has one; the Druid {1} and the Elder {1}; the Mox {0}, {G} once the
    commander is out, tells the turn after she was cast."""

    def played(self, commander, less, hand, draws=()):
        """Of T1 to T4: the turn's mana, and whether it pays for her."""
        deck = engine.ManaDeck(
            "probe-deck", "G", commander, lands={"Field": engine.Land("G")},
            rocks={"Mox": engine.Rock("{0}", "G", needs=engine.NeedsCommander())}, searches={},
            creatures={"Druid": engine.Creature("G"), "Elder": engine.Creature("G")}, commander_less=less,
            discounted="Dragon", reducers={"Banner": "{1}"}, casts_commander=True,
            figures={"payable": engine.Figure.COMMANDER_NOW})
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Mox": {"type_line": "Artifact", "mana_cost": "{0}", "cmc": 0},
                    **{name: {"type_line": "Artifact" if name == "Banner" else "Creature — Druid", "mana_cost": "{1}",
                              "cmc": 1} for name in ("Banner", "Druid", "Elder")}}
        draws = [*draws, *["Blank"] * (14 - len(draws))]
        stats = made_up_game(deck, [*reversed(draws), *hand, *["Blank"] * (7 - len(hand))], metadata)
        return [stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)], [stats["payable"][turn]
                                                                           for turn in (1, 2, 3, 4)]

    def test_a_creature_cast_this_turn_makes_her_payable_this_turn(self):
        # {4}{G}, {4} less a Druid. T3: three Fields do not pay it; one pays
        # the Druid, drawn, and of the two left she takes {G}. T4 (no land):
        # the Fields, the Druid and the Mox, 5. (Cast on T4: 4.) The Elder,
        # which does not count, in its place: 4 mana on T4, and never enough,
        # with none assumed on any turn.
        less = engine.LessPerCreature("{4}", ("Druid",))
        for drawn, want in (("Druid", ([1, 2, 3, 5], [0, 0, 1, 1])), ("Elder", ([1, 2, 3, 4], [0, 0, 0, 0]))):
            with self.subTest(drawn=drawn):
                self.assertEqual(self.played("{4}{G}", less, ["Field"] * 3 + ["Mox"], ["Blank", "Blank", drawn]), want)

    def test_a_reducer_and_a_creature_both_come_off(self):
        # {5}{G}, {4} less a Druid and {1} less beside the Banner. T1: the
        # Field pays the Banner. T2: one of two Fields pays the Druid, drawn;
        # the other pays {G}. T3: 2, the Druid's and the Mox's, 4. Without the
        # Banner: {1}{G}, paid on T3 off three; the Mox on T4.
        less = engine.LessPerCreature("{4}", ("Druid",))
        for held, want in (("Banner", ([1, 2, 4, 4], [0, 1, 1, 1])), ("Blank", ([1, 2, 3, 4], [0, 0, 1, 1]))):
            with self.subTest(held=held):
                self.assertEqual(self.played("{5}{G}", less, ["Field", "Field", held, "Mox"], ["Blank", "Druid"]), want)

    def test_the_creatures_assumed_are_those_of_the_turn(self):
        # {4}{G}, {2} less for each: with two {G}, with one {2}{G}, with none
        # {4}{G}. Two Fields: 2 mana from T2 on, which pay {G} alone. (0, 2,
        # 1), a number that falls: T2 only. (0, 0, 2): T3, and T4 by the last
        # number. (2,): every turn.
        for assumed, want in (((0, 2, 1), [0, 1, 0, 0]), ((0, 0, 2), [0, 0, 1, 1]), ((2,), [1, 1, 1, 1])):
            with self.subTest(assumed=assumed):
                less = engine.LessPerCreature("{2}", (), assumed)
                self.assertEqual(self.played("{4}{G}", less, ["Field", "Field"]), ([1, 2, 2, 2], want))


class SearchOrderTests(unittest.TestCase):
    def test_a_new_colour_comes_before_more_colours(self):
        # Made up: every land stampede-acres's search can find makes {G}, so
        # none of one colour adds one that a land of two does not. T1: a Field
        # ({W} or {G}) pays the Map {1}, which finds a land of the type Meadow
        # untapped: Red Meadow ({R}, the one new colour) before Wide Meadow
        # ({W} or {G}, two colours, both out). {R} is 1 on T1 and, beside two
        # Fields, on T2, 3 mana. (The most colours first: no {R}.)
        deck = engine.ManaDeck(
            "probe-deck", "WRG", "{W}",
            lands={"Field": engine.Land("WG"), "Red Meadow": engine.Land("R", types="Meadow"),
                   "Wide Meadow": engine.Land("WG", types="Meadow")}, rocks={},
            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Map": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1}}
        for bottom in (["Wide Meadow", "Red Meadow"], ["Red Meadow", "Wide Meadow"]):
            with self.subTest(bottom=bottom):
                order = bottom + ["Blank"] * 12 + ["Field", "Field", "Map"] + ["Blank"] * 4
                stats = made_up_game(deck, order, metadata)
                self.assertEqual([[stats[key][turn][0] for turn in (1, 2)] for key in ("mana_by_turn", "r_by_turn")],
                                 [[1, 3], [1, 1]])

    def test_a_fetch_land_that_finds_nothing_was_the_turns_land(self):
        # Made up: of the decks with a fetch land exponential-growth alone has a
        # search that finds a land for the hand, a basic land, as its fetch
        # land does: with none left both find nothing. T1 a Field. T2 the Grove,
        # for a type no card of the library has; the Field pays the Map {1}, drawn, and the Field it
        # finds stays in the hand. T3 a Field drawn: one of the two is played, 2
        # mana; T4 the other, 3. (Played on T2: 3 on T3.)
        deck = engine.ManaDeck(
            "probe-deck", "W", "{W}",
            lands={"Field": engine.Land("W", types="Meadow"), "Bog": engine.Land("W", types="Marsh"),
                   "Grove": engine.Fetch("Marsh")}, rocks={},
            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.HAND,))})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Map": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1}}
        order = ["Field"] + ["Blank"] * 10 + ["Field", "Map", "Blank"] + ["Field", "Grove"] + ["Blank"] * 5
        stats = made_up_game(deck, order, metadata)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)], [1, 1, 2, 3])

    def test_a_search_can_find_a_land_that_copies(self):
        # Made up: Reflecting Pool has no land type. T1 the Peak ({R}) pays
        # the Map {1}: the Mirror ({R}, beside the Peak) before the Barrens
        # ({C}). T2 the Field ({W}): {R}, {W} and the Mirror's either, so the
        # commander, {W}{W}, is payable from T2: a figure of its own that
        # needs no kind of card.
        deck = engine.ManaDeck(
            "probe-deck", "WR", "{W}{W}",
            lands={"Peak": engine.Land("R"), "Field": engine.Land("W"),
                   "Mirror": engine.Land(engine.Copies(), types="Meadow"),
                   "Barrens": engine.Land("C", types="Meadow")}, rocks={},
            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))},
            figures={"payable": engine.Figure.COMMANDER_NOW})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Map": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1}}
        for bottom in (["Mirror", "Barrens"], ["Barrens", "Mirror"]):
            with self.subTest(bottom=bottom):
                stats = made_up_game(deck, bottom + ["Blank"] * 12 + ["Peak", "Field", "Map"] + ["Blank"] * 4, metadata)
                self.assertEqual(([[stats[key][turn][0] for turn in (1, 2)]
                                   for key in ("mana_by_turn", "r_by_turn", "w_by_turn")],
                                  [stats["payable"][turn] for turn in (1, 2)]),
                                 ([[1, 3], [1, 2], [0, 2]], [0, 1]))


class LandTextTests(unittest.TestCase):
    """Conditional mana, a granted land type and a fetch land's choice, where
    the cards of gathering-shadow and chain-ignition
    (tests/test_mana_simulation_gathering_shadow.py, _chain_ignition.py) show
    less. Made up: a Well that ``grants`` the type Marsh and its {B}; no spell
    is cast but the rocks and, where a ``commander``'s cost is given, she.
    ``played``: the lands in the hand, the draws of turns 1, 2 and on, and the
    library from the bottom up."""

    def played(self, lands, hand, draws=(), bottom=(), rocks=None, colours="UBR", commander="", searches=None):
        deck = engine.ManaDeck("probe-deck", colours, commander or "{9}", lands=lands, commander="Queen",
                               rocks=rocks or {}, searches=searches or {}, casts_commander=bool(commander))
        metadata = {**{name: {"type_line": "Land"} for name in lands}, "Blank": {"type_line": "Sorcery"},
                    "Queen": {"type_line": "Legendary Creature — Goblin"},
                    **{name: {"type_line": "Artifact", "mana_cost": rock.cost} for name, rock in (rocks or {}).items()},
                    **{name: {"type_line": "Sorcery", "mana_cost": "{1}"} for name in searches or {}}}
        draws = [*draws, *["Blank"] * (10 - len(draws))]
        return made_up_game(deck, [*bottom, *reversed(draws), *hand, *["Blank"] * (7 - len(hand))], metadata)

    def by_turn(self, stats, key, turns):
        return [stats[key][turn][0] for turn in range(1, turns + 1)]

    def test_a_land_that_copies_takes_richer_mana_that_is_not_there(self):
        # What a land could produce counts an ability whose condition is not
        # met (CR 106.7). T1 the Verge, {U} with no Marsh out. T2 the Mirror,
        # drawn: {U} or {B}, so U 2 and B 1. (The mana the Verge makes: B 0.)
        lands = {"Verge": engine.Land("U", richer=("UB", engine.NeedsLand("Marsh"))),
                 "Mirror": engine.Land(engine.Copies()), "Bog": engine.Land("B", types="Marsh")}
        stats = self.played(lands, ["Verge"], ["Blank", "Mirror"])
        self.assertEqual([self.by_turn(stats, key, 2) for key in ("mana_by_turn", "u_by_turn", "b_by_turn")],
                         [[1, 2], [1, 2], [0, 1]])

    def test_a_land_that_copies_takes_what_a_land_makes_of_another_s_mana(self):
        # Whether or not a mana is there to pay (CR 106.7). T1 the Cave, {U}.
        # T2 the Mirror: {U}, or the {R} the Cave would make of any mana: U 2,
        # and R 1, the Mirror's own or the Cave's for it.
        lands = {"Cave": engine.Land("U", converts=engine.Conversion("{1}", "R")),
                 "Mirror": engine.Land(engine.Copies())}
        stats = self.played(lands, ["Cave"], ["Blank", "Mirror"])
        self.assertEqual([self.by_turn(stats, key, 2) for key in ("mana_by_turn", "u_by_turn", "r_by_turn")],
                         [[1, 2], [1, 2], [0, 1]])

    def test_a_filter_land_is_paid_with_a_mana_of_its_colours(self):
        # chain-ignition's Cascade Bluffs in a deck of three colours. The Sieve
        # ("{T}: Add {C}. / {U/R}, {T}: Add {U}{U}, {U}{R}, or {R}{R}.") alone
        # on T1. Then beside a Crag ({C}) or a Bog ({B}): {C}. A Peak ({R}), a
        # Shore ({B} or {R}) or an Isle ({U}) pays: two mana, each of either
        # colour. A second Sieve's {C} does not pay; beside it a Peak pays the
        # first, one of its two the second: three. (mana, {U}, {R}.)
        lands = {"Sieve": engine.Land("C", converts=engine.Conversion("{U/R}", "UR UR")),
                 "Crag": engine.Land("C"), "Peak": engine.Land("R"), "Isle": engine.Land("U"),
                 "Shore": engine.Land("BR"), "Bog": engine.Land("B")}
        for others, want in ((["Crag"], (2, 0, 0)), (["Bog"], (2, 0, 0)), (["Peak"], (2, 2, 2)),
                             (["Shore"], (2, 2, 2)), (["Isle"], (2, 2, 2)), (["Sieve"], (2, 0, 0)),
                             (["Sieve", "Peak"], (3, 3, 3)), (["Sieve", "Crag"], (3, 0, 0))):
            with self.subTest(beside=others):
                stats = self.played(lands, ["Sieve"], ["Blank", *others])
                self.assertEqual(([stats[key][1][0] for key in ("mana_by_turn", "u_by_turn", "r_by_turn")],
                                  tuple(stats[key][1 + len(others)][0]
                                        for key in ("mana_by_turn", "u_by_turn", "r_by_turn"))), ([1, 0, 0], want))

    def test_the_place_of_a_filter_land(self):
        # Placed by what it would make then (LandPlace): T1 the Peak ({R},
        # before the Isle by name), the Sieve being {C}; T2 the Sieve, two
        # colours beside the Peak, before the Isle: both bring {U}. T3 the
        # Isle. Red: 1; the Peak pays the Sieve, 2; the Isle does, 3. (Were it
        # {C} in the hand for good, the Isle would be T2's land and red 1.)
        lands = {"Sieve": engine.Land("C", converts=engine.Conversion("{U/R}", "UR UR")),
                 "Peak": engine.Land("R"), "Isle": engine.Land("U")}
        stats = self.played(lands, ["Sieve", "Isle", "Peak"])
        self.assertEqual([self.by_turn(stats, key, 3) for key in ("mana_by_turn", "r_by_turn")],
                         [[1, 2, 3], [1, 2, 3]])

    def test_a_land_placed_as_colourless_adds_no_colour_to_the_order(self):
        # perpetual-bloom's Plaza of Heroes, chain-ignition's and
        # zada-hedron-grinder's Cavern of Souls: {C}, or {R} for an Elf spell
        # here. By its colours it goes before the Isle, one colour and {C} too;
        # placed as colourless after it, and before the Crag, {C} alone. Out,
        # its {R} is missing all the same: the Trail finds the Peak, by name
        # before the Isle, and the Isle where the Den's {R} counts. ({U} by
        # turn.)
        for mark, drop, find in ((False, [0, 1], 1), (True, [1, 1], 0)):
            with self.subTest(placed_as_colourless=mark):
                lands = {"Den": engine.Land("C", only_for=engine.OnlyFor("R", "Elf"), placed_as_colourless=mark),
                         "Isle": engine.Land("U", types="Hill"), "Peak": engine.Land("R", types="Hill"),
                         "Crag": engine.Land("C"), "Trail": engine.Fetch("Hill")}
                self.assertEqual(self.by_turn(self.played(lands, ["Den", "Isle"]), "u_by_turn", 2), drop)
                self.assertEqual(self.by_turn(self.played(lands, ["Den"], ["Blank", "Trail"], ["Peak", "Isle"]),
                                              "u_by_turn", 2)[1], find)
                self.assertEqual(self.by_turn(self.played(lands, ["Den", "Crag"]), "r_by_turn", 1), [1])

    def test_a_land_counts_as_what_it_makes_then(self):
        # The Verge ({R}; {U} beside a Marsh) out alone, the Trail on T2: the
        # Blue Meadow for the {U} that is not there. Beside the Bog, a Marsh,
        # drawn on T2, no colour is missing: the Trail on T3 finds the Red
        # Meadow, the later name. The Trail on T1: the Verge, a Meadow here, of
        # one colour as the Blue Meadow, the later name. ({U}, {R}.)
        lands = {"Verge": engine.Land("R", richer=("UR", engine.NeedsLand("Marsh")), types="Meadow"),
                 "Blue Meadow": engine.Land("U", types="Meadow"), "Red Meadow": engine.Land("R", types="Meadow"),
                 "Bog": engine.Land("B", types="Marsh"), "Trail": engine.Fetch("Meadow")}
        both = ["Red Meadow", "Blue Meadow"]
        for hand, draws, bottom, want in ((["Verge"], ["Blank", "Trail"], both, [1, 1]),
                                          (["Verge"], ["Blank", "Bog", "Trail"], both, [1, 2]),
                                          (["Trail"], [], ["Blue Meadow", "Verge"], [0, 1])):
            for library in (bottom, bottom[::-1]):
                with self.subTest(hand=hand, draws=draws, library=library):
                    stats = self.played(lands, hand, draws, library)
                    self.assertEqual([stats[key][len(draws) or 1][0] for key in ("u_by_turn", "r_by_turn")], want)

    def test_what_a_rock_makes_moves_no_fetch_lands_choice(self):
        # T1 a Bog ({B}) and the Mox ({R} beside the commander). T2 the Trail:
        # no land out makes {R}, whatever the Mox makes: the Peak, and not the
        # Slough, the later name. With her at {9}, never cast, the Mox makes
        # nothing; cast on T1 for {B}, {R}. (mana, {B}, {R}) by turn.
        lands = {"Bog": engine.Land("B"), "Peak": engine.Land("R", types="Basic Hill"),
                 "Slough": engine.Land("B", types="Basic Marsh"), "Trail": engine.Fetch("Marsh Hill")}
        mox = {"Mox": engine.Rock("{0}", "R", needs=engine.NeedsCommander())}
        for commander, want in (("{9}", [[1, 2], [1, 1], [0, 1]]), ("{B}", [[1, 3], [1, 1], [1, 2]])):
            with self.subTest(commander=commander):
                stats = self.played(lands, ["Bog", "Mox"], ["Blank", "Trail"], ["Slough", "Peak"], mox, "BR",
                                    commander)
                self.assertEqual([self.by_turn(stats, key, 2) for key in ("mana_by_turn", "b_by_turn", "r_by_turn")],
                                 want)

    def test_a_rock_that_enters_tapped_pays_no_ability_the_turn_it_is_cast(self):
        # creeping-corruption's Glistening Sphere, the last card its turn casts,
        # has no filter land beside it. T1 a Peak ({R}) and the Stone {1} ({C}).
        # T2 the Sieve ({C}; {U}{U} for a {U}): three mana for the Sphere {2}
        # ({U}, tapped) and the Map {1}. No {U} is out, so the Map finds the
        # Isle. (Were the Sphere untapped the Sieve would make {U}, and the Peak
        # come out by its name.) T3 five mana, {U} 3: the Isle's or the
        # Sphere's pays the Sieve.
        lands = {"Peak": engine.Land("R", types="Meadow"), "Isle": engine.Land("U", types="Meadow"),
                 "Sieve": engine.Land("C", converts=engine.Conversion("{U/B}", "U U"))}
        rocks = {"Stone": engine.Rock("{1}", "C"), "Sphere": engine.Rock("{2}", "U", tapped=True)}
        stats = self.played(lands, ["Peak", "Sieve", "Sphere", "Stone"], ["Blank", "Map"], ["Isle", "Peak"], rocks,
                            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))})
        self.assertEqual([self.by_turn(stats, key, 3) for key in ("mana_by_turn", "u_by_turn")], [[1, 3, 5], [0, 1, 3]])

    def test_every_land_out_has_the_granted_type(self):
        # T1 the Well; T2 a Field ({R}, of no type). T3 the Shore, tapped
        # unless three Marshes are out: two, tapped, 2 mana. T4 a second Shore:
        # three, untapped, 4 mana, each may be {B}. (Were the Well alone a
        # Marsh: T4 3.) The commander's nine mana are never there.
        lands = {"Well": engine.Land("B", grants=("Marsh", "B")), "Field": engine.Land("R"),
                 "Shore": engine.Land("U", engine.NeedsLand("Marsh", 3)), "Bog": engine.Land("B", types="Marsh")}
        stats = self.played(lands, ["Well"], ["Blank", "Field", "Shore", "Shore"])
        self.assertEqual([self.by_turn(stats, key, 4) for key in ("mana_by_turn", "b_by_turn", "u_by_turn")],
                         [[1, 2, 2, 4], [1, 2, 2, 4], [0, 0, 0, 2]])

    def test_a_granting_land_and_a_land_that_copies_make_the_granted_colour(self):
        # The Well makes {C} here and is a Marsh by its own text: {B} on T1.
        # T2 the Mirror, beside it alone: {B}. T3 a Field: {R} or {B}, and so
        # does the Mirror: B 3, R 2. A Well that copies, with no other land
        # to copy on T1, makes {B} all the same (and on T3 the Field's {R}
        # too: R 3).
        for makes in ("C", engine.Copies()):
            with self.subTest(well=makes):
                lands = {"Well": engine.Land(makes, grants=("Marsh", "B")), "Field": engine.Land("R"),
                         "Mirror": engine.Land(engine.Copies()), "Bog": engine.Land("B", types="Marsh")}
                stats = self.played(lands, ["Well"], ["Blank", "Mirror", "Field"])
                self.assertEqual([self.by_turn(stats, key, 3) for key in ("mana_by_turn", "b_by_turn", "r_by_turn")],
                                 [[1, 2, 3], [1, 2, 3], [0, 0, 2 if makes == "C" else 3]])

    def test_a_fetch_land_in_the_hand_makes_nothing_beside_a_granting_land(self):
        # T1 the Well. T2 the Bog, {B}, before the Trail, which would find
        # nothing: 2 mana, and none for the Trail on T3. (Were the Trail to
        # make the granted {B}, it would go first, the later name: 1 on T2.)
        lands = {"Well": engine.Land("B", grants=("Marsh", "B")), "Bog": engine.Land("B", types="Marsh"),
                 "Trail": engine.Fetch("Marsh")}
        stats = self.played(lands, ["Well", "Bog", "Trail"])
        self.assertEqual(self.by_turn(stats, "mana_by_turn", 3), [1, 2, 2])

    def test_a_fetch_land_counts_what_a_land_out_grants_the_one_it_finds(self):
        # T1 the Well, T2 the Peak: {B} and {R}, none missing. T3 the Trail:
        # the Crag ({R}) is a Marsh beside the Well and makes {B} too, two
        # colours; the Fen one, though its name is the later. {B}, {R}: 3, 2.
        # (By its own mana alone each has one: the Fen, and {R} 1.)
        lands = {"Well": engine.Land("B", grants=("Marsh", "B")), "Peak": engine.Land("R"),
                 "Fen": engine.Land("B", types="Marsh"), "Crag": engine.Land("R", types="Hill"),
                 "Trail": engine.Fetch("Marsh Hill")}
        for library in (["Fen", "Crag"], ["Crag", "Fen"]):
            with self.subTest(library=library):
                stats = self.played(lands, ["Well", "Peak"], ["Blank", "Blank", "Trail"], library)
                self.assertEqual([self.by_turn(stats, key, 3)[2] for key in ("mana_by_turn", "b_by_turn", "r_by_turn")],
                                 [3, 3, 2])


class ArtifactLandTests(unittest.TestCase):
    """A land that asks for an artifact, and one that makes nothing until its
    condition is met, where hoard-and-bleed's Spire of Industry and Shadowblood
    Ridge (tests/test_mana_simulation_hoard_and_bleed.py) show less: its
    artifacts are untapped lands and rocks. Made up; mana as (total, {B},
    {R})."""

    CARDS = {"Forge": "Land", "Anvil": "Artifact Land", "Bog": "Land — Marsh", "Peak": "Land", "Crag": "Land",
             "Sieve": "Land", "Sphere": "Artifact", "Blank": "Sorcery"}

    def played(self, lands, hand, draws, turns, card=None, **more):
        """``card``: (name, type line), a card of cost {1}."""
        metadata = {name: {"type_line": types} for name, types in self.CARDS.items()}
        metadata["Sphere"]["mana_cost"] = "{1}"
        if card:
            metadata[card[0]] = {"type_line": card[1], "mana_cost": "{1}", "cmc": 1}
        deck = engine.ManaDeck("probe-deck", "BR", "{9}", lands=lands,
                               **{"rocks": {}, "searches": {}, **more})
        order = [*["Blank"] * 12, *reversed(draws), *hand, *["Blank"] * (7 - len(hand))]
        stats = made_up_game(deck, order, metadata)
        return [tuple(stats[key][turn][0] for key in ("mana_by_turn", "b_by_turn", "r_by_turn"))
                for turn in range(1, turns + 1)]

    def test_which_permanents_are_an_artifact_for_it(self):
        # T1 a Forge, {C}, pays the card; T2 a second Forge: two {C} or two
        # of either colour, and the card's own {C} where it makes one. An
        # artifact creature, a creature that is none, a cost reducer and a card
        # deployed for its kind, artifacts both; then a payoff that is one,
        # which stands on no battlefield the engine reads (a stated limit).
        forge = {"Forge": engine.Land("C", richer=("BR", engine.NeedsArtifact()))}
        elf = {"deploys": "Elf"}
        for card, more, second in (
                (("Golem", "Artifact Creature — Golem"), {"creatures": {"Golem": engine.Creature("C")}}, (3, 2, 2)),
                (("Druid", "Creature — Elf"), {"creatures": {"Druid": engine.Creature("C")}}, (3, 0, 0)),
                (("Banner", "Artifact"), {"discounted": "Elf", "reducers": {"Banner": "{1}"}}, (2, 2, 2)),
                (("Relic", "Kindred Artifact — Elf"), elf, (2, 2, 2)), (("Scout", "Creature — Elf"), elf, (2, 0, 0)),
                (("Blade", "Artifact"), {"payoffs": ("Blade",)}, (2, 0, 0))):
            with self.subTest(card=card):
                self.assertEqual(self.played(forge, ["Forge", "Forge", card[0]], ["Blank"] * 2, 2, card, **more),
                                 [(1, 0, 0), second])

    def test_a_tapped_artifact_land_is_an_artifact(self):
        # T1 the Forge, {C}; T2 the Anvil enters tapped: the Forge alone, of
        # either colour.
        lands = {"Forge": engine.Land("C", richer=("BR", engine.NeedsArtifact())),
                 "Anvil": engine.Land("R", engine.Tapped())}
        self.assertEqual(self.played(lands, ["Forge"], ["Blank", "Anvil"], 3),
                         [(1, 0, 0), (1, 1, 1), (2, 1, 2)])

    def test_a_rock_that_entered_tapped_is_an_artifact_the_same_turn(self):
        # T1 a Peak ({R}), tapped. T2 a second: they pay the Sphere {1}, which
        # enters tapped and makes nothing yet, and the Map {1}, which finds the
        # Forge: of either colour that turn. T3 (no land) the Peaks, the Forge
        # and the Sphere's {B}.
        lands = {"Peak": engine.Land("R", engine.NeedsOtherLands(1)),
                 "Forge": engine.Land("C", richer=("BR", engine.NeedsArtifact()), types="Meadow")}
        self.assertEqual(self.played(lands, ["Peak", "Peak", "Sphere", "Map"], ["Blank"] * 3 + ["Forge"], 3,
                                     ("Map", "Sorcery"), rocks={"Sphere": engine.Rock("{1}", "B", tapped=True)},
                                     searches={"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))}),
                         [(0, 0, 0), (2, 1, 2), (4, 2, 3)])

    def test_a_land_that_makes_nothing_yet_is_placed_as_one_of_no_colour(self):
        # The Sieve makes nothing, or {B} or {R} beside a Marsh. In the hand
        # with the Peak ({R}): T1 the Peak, T2 the Sieve, nothing. Beside a
        # Bog, out since T1, it has two colours: T2 the Sieve, before the Peak
        # drawn, each bringing {R}. And after a Crag that enters tapped ({R}):
        # T1 the Crag, T2 the Sieve.
        lands = {"Sieve": engine.Land("", richer=("BR", engine.NeedsLand("Marsh"))), "Peak": engine.Land("R"),
                 "Bog": engine.Land("B", types="Marsh"), "Crag": engine.Land("R", engine.Tapped())}
        for hand, draws, want in ((["Peak", "Sieve"], [], [(1, 0, 1), (1, 0, 1)]),
                                  (["Bog", "Sieve"], ["Blank", "Peak"], [(1, 1, 0), (2, 2, 1), (3, 2, 2)]),
                                  (["Crag", "Sieve"], [], [(0, 0, 0), (1, 0, 1), (1, 0, 1)])):
            for held in (hand, hand[::-1]):
                with self.subTest(hand=held):
                    self.assertEqual(self.played(lands, held, [*draws, "Blank", "Blank"], len(want)), want)


class KindTests(unittest.TestCase):
    """Kinds of card and what comes off their costs, where hidden-legion's
    cards show less: its mana creatures that count a kind are of it, no rock
    of its is, its kinds stand on no back face alone, no card of a kind that
    costs less has a hybrid symbol and no reducer costs less than a mana
    creature of the kind."""

    def test_a_creature_counts_every_card_out_of_its_kind_and_no_other(self):
        # T1 a Field pays the Stone {1}, an Elf artifact that makes {C}. T2
        # two Fields and {C}: the Elder {2}, of a made-up kind whose name
        # holds the word Elf. T3, no land: three and the Elder's {G} for the
        # Stone, 4 (3 were rocks not counted, 5 were the Elder counted). The
        # Stone is the one Elf out each turn.
        deck = engine.ManaDeck(
            "probe-deck", "G", "{G}", lands={"Field": engine.Land("G")},
            rocks={"Stone": engine.Rock("{1}", "C")}, searches={}, creatures={"Elder": engine.Creature("G", per="Elf")},
            deploys="Elf", figures={"elves": engine.Figure.KIND_OUT})
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Stone": {"type_line": "Kindred Artifact — Elf", "mana_cost": "{1}", "cmc": 1},
                    "Elder": {"type_line": "Creature — Elfling", "mana_cost": "{2}", "cmc": 2}}
        stats = made_up_game(deck, ["Blank"] * 14 + ["Field", "Field", "Stone", "Elder"] + ["Blank"] * 3, metadata)
        self.assertEqual([[stats[key][turn][0] for turn in (1, 2, 3)] for key in ("mana_by_turn", "elves")],
                         [[1, 3, 4], [1, 1, 1]])

    def test_a_card_with_changeling_is_of_every_kind_but_no_creature_by_it(self):
        # witherbloom-the-balancer's Badgermole Cub counts creatures; no rock
        # of its deck has changeling. The Core {1}, {C}, a Kindred Artifact
        # with changeling. T1: the Field pays both Cores, one the other. T2:
        # {G}{G}{C}{C} pay the Elder {2}, a Druid. T3 (no land): 4 and one {G}
        # for each creature out, itself, or each Elf, the Cores.
        for kind, mana in (("Creature", 5), ("Elf", 6)):
            with self.subTest(kind=kind):
                deck = engine.ManaDeck(
                    "probe-deck", "G", "{G}", lands={"Field": engine.Land("G")},
                    rocks={"Core A": engine.Rock("{1}", "C"), "Core B": engine.Rock("{1}", "C")}, searches={},
                    creatures={"Elder": engine.Creature("G", per=kind)})
                core = {"type_line": "Kindred Artifact — Shapeshifter", "mana_cost": "{1}", "cmc": 1,
                        "oracle_text": "Changeling (This card is every creature type.)"}
                metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"}, "Core A": core,
                            "Core B": core, "Elder": {"type_line": "Creature — Druid", "mana_cost": "{2}", "cmc": 2}}
                stats = made_up_game(deck, ["Blank"] * 14 + ["Field", "Field", "Core A", "Core B", "Elder", "Blank",
                                                             "Blank"], metadata)
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], [1, 4, mana])

    def test_a_reducer_is_cast_once_and_takes_no_hybrid_symbol_off(self):
        # The Banner {1}: Dragon spells cost {1}{W} less; no eminence. A Whelp
        # {1}{G/W} then costs {G/W}. T1 a Field pays the Banner; nothing is
        # left for a Whelp (were the hybrid symbol off too, both would be
        # out). T2 two Fields pay both Whelps, the second Banner staying in
        # the hand (cast, it would leave one). T3, two mana: the Sleeper, a
        # Dragon on its back half only, stays in the hand.
        deck = engine.ManaDeck(
            "probe-deck", "WG", "{G}", lands={"Field": engine.Land("WG")},
            rocks={}, searches={}, discounted="Dragon", reducers={"Banner": "{1}{W}"}, deploys="Dragon",
            figures={"dragons": engine.Figure.KIND_OUT})
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Banner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1},
                    "Whelp": {"type_line": "Creature — Dragon", "mana_cost": "{1}{G/W}", "cmc": 2},
                    "Sleeper": {"type_line": "Creature — Human // Creature — Dragon", "mana_cost": "{W}", "cmc": 1}}
        order = ["Blank"] * 14 + ["Field", "Field", "Banner", "Banner", "Whelp", "Whelp", "Sleeper"]
        stats = made_up_game(deck, order, metadata)
        self.assertEqual([stats["dragons"][turn][0] for turn in (1, 2, 3)], [0, 2, 2])

    def test_a_mana_creature_of_the_deployed_kind_is_cast_in_its_own_place_only(self):
        # The Drake {3}, a Dragon that makes {G}. T2, two Fields: it is not
        # paid for; then the Banner {1}, drawn, takes {2} off it, and the one
        # mana left would pay for it now, after its place in the turn. T3, no
        # land: the Drake at {1}. T4: two Fields and its {G}.
        deck = engine.ManaDeck(
            "probe-deck", "G", "{G}", lands={"Field": engine.Land("G")},
            rocks={}, searches={}, creatures={"Drake": engine.Creature("G")}, discounted="Dragon",
            reducers={"Banner": "{2}"}, deploys="Dragon", figures={"dragons": engine.Figure.KIND_OUT})
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Banner": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1},
                    "Drake": {"type_line": "Creature — Dragon", "mana_cost": "{3}", "cmc": 3}}
        order = ["Blank"] * 12 + ["Banner", "Blank"] + ["Field", "Field", "Drake"] + ["Blank"] * 4
        stats = made_up_game(deck, order, metadata)
        self.assertEqual([[stats[key][turn][0] for turn in (1, 2, 3, 4)] for key in ("mana_by_turn", "dragons")],
                         [[1, 2, 2, 3], [0, 0, 1, 1]])


class TurnOrderTests(unittest.TestCase):
    """Made up: the two decks that cast their commander and their payoffs,
    tidal-legion and zada-hedron-grinder, have no search, mana creature, cost
    reducer or card cast for its kind, and hold each payoff once. A turn pays for those that
    make or save mana, then the commander, then the cards of the deployed
    kind, then the payoffs.

    Two Fields ({G}) and no third, so two mana on T2 and after, but for what
    the cards add. The commander costs {2}. Dragon spells but the commander
    cost {1} less, and the Banner {2} takes one more off each, the commander's
    too. The payoffs: Spark {1}, Flare {2}, and Idol {3}, a Dragon artifact:
    {2}. ``dragons`` counts the Dragons cast for their kind."""

    def played(self, *hand, draws=("Blank",) * 3):
        """Of T1 to T4: the total mana, whether one payoff and whether two
        have been cast, the Dragons out, whether a spell in the hand is
        payable."""
        deck = engine.ManaDeck(
            "probe-deck", "G", "{2}", lands={"Field": engine.Land("G", types="Meadow")},
            rocks={}, searches={"Map": engine.LandSearch("Meadow", (engine.Goes.TAPPED,))},
            creatures={"Druid": engine.Creature("G")}, discounted="Dragon", eminence="{1}",
            reducers={"Banner": "{1}"}, deploys="Dragon", casts_commander=True, payoffs=("Spark", "Flare", "Idol"),
            figures={"one": engine.PayoffsCast(1), "two": engine.PayoffsCast(2), "dragons": engine.Figure.KIND_OUT})
        cards = {"Map": ("Sorcery", 2), "Druid": ("Creature — Druid", 2), "Banner": ("Artifact", 2),
                 "Whelp": ("Creature — Dragon", 3), "Spark": ("Instant", 1), "Flare": ("Instant", 2),
                 "Idol": ("Kindred Artifact — Dragon", 3)}
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    **{name: {"type_line": types, "mana_cost": f"{{{value}}}", "cmc": value}
                       for name, (types, value) in cards.items()}}
        held = ["Field", "Field", *hand, *["Blank"] * (5 - len(hand))]
        order = ["Field"] + ["Blank"] * 10 + list(draws)[::-1] + held[::-1]
        stats = made_up_game(deck, order, metadata)
        turns = (1, 2, 3, 4)
        return ([stats["mana_by_turn"][turn][0] for turn in turns], [stats["one"][turn] for turn in turns],
                [stats["two"][turn] for turn in turns], [stats["dragons"][turn][0] for turn in turns],
                [stats["castable_spell_by_turn"][turn] for turn in turns])

    def test_the_commander_waits_for_what_makes_or_saves_mana(self):
        # T2: the two mana pay the Map (a Field, tapped), the Druid or the
        # Banner. T3: with the first two, three mana, of which the commander
        # takes two; with the Banner, two, of which she takes one. The one
        # left pays Spark, drawn, and not Flare, before it in the hand. T4:
        # Flare. (The commander first: T3 pays the other card, and Spark waits
        # for T4. The commander at {2} beside the Banner: the same.)
        for name, mana in (("Map", [1, 2, 3, 3]), ("Druid", [1, 2, 3, 3]), ("Banner", [1, 2, 2, 2])):
            with self.subTest(before=name):
                self.assertEqual(self.played(name, "Flare", draws=("Blank", "Blank", "Spark"))[:3],
                                 (mana, [0, 0, 1, 1], [0, 0, 0, 1]))

    def test_the_commander_then_the_cards_of_a_kind_then_the_payoffs(self):
        # T2 the commander; T3 the Whelp {3}, {1} less; T4 Flare, though it
        # was first in the hand.
        self.assertEqual(self.played("Flare", "Whelp")[:4],
                         ([1, 2, 2, 2], [0, 0, 0, 1], [0, 0, 0, 0], [0, 0, 1, 1]))

    def test_a_payoff_of_the_deployed_kind_is_cast_as_a_payoff_alone(self):
        # T2 the commander. T3 Flare, first in the hand, and not Idol, which
        # would go first were it cast for its kind; T4 Idol at {2}, the second
        # payoff, and no Dragon counted.
        self.assertEqual(self.played("Flare", "Idol")[:4],
                         ([1, 2, 2, 2], [0, 0, 1, 1], [0, 0, 0, 1], [0, 0, 0, 0]))

    def test_a_payoff_is_cast_once_a_game(self):
        # T2 the commander, a Flare being payable then too; T3 a Flare; T4 the
        # second stays in the hand, payable.
        self.assertEqual(self.played("Flare", "Flare"),
                         ([1, 2, 2, 2], [0, 0, 1, 1], [0, 0, 0, 0], [0, 0, 0, 0], [0, 1, 1, 1]))


class PaymentOrderTests(unittest.TestCase):
    """Generic takes {C}; then mana of one colour, in the order W, U, B, R, G;
    then wider mana, the fewest colours first, among equals as they stand.
    Made up: no deck has a turn that shows each step. T1's land ({C}) pays the
    Prism {1}, an artifact of several mana from then on; the Payer, {n}, takes
    n of them and makes {C}; the Reader is cast when what is left holds its
    symbols, and makes {C}. T2, no land: the Prism's mana and one each for the
    land, the Payer and the Reader if T1 cast it (else T2 pays the Reader's
    symbols for its {C}, and the total is one less at least)."""

    def readers_cast(self, prism, readers):
        """By Reader's cost: the numbers from 1 to 4 a Payer of which leaves
        the mana for it."""
        cast = {}
        for reader in readers:
            cast[reader] = []
            for number in (1, 2, 3, 4):
                deck = engine.ManaDeck(
                    "probe-deck", "WUBRG", "{W}{W}{W}{W}{W}{W}",
                    lands={"Crag": engine.Land("C")}, searches={},
                    rocks={"Prism": engine.Rock("{1}", prism), "Payer": engine.Rock(f"{{{number}}}", "C"),
                           "Reader": engine.Rock(reader, "C")})
                metadata = {"Crag": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                            **{name: {"type_line": "Artifact", "mana_cost": rock.cost}
                               for name, rock in deck.rocks.items()}}
                stats = made_up_game(deck, ["Blank"] * 14 + ["Crag", *deck.rocks] + ["Blank"] * 3, metadata)
                # T1's highest point is the Prism's mana.
                self.assertEqual((stats["mana_by_turn"][1][0], stats["mana_by_turn"][2][0] <= 8), (5, True))
                if stats["mana_by_turn"][2][0] == 8:
                    cast[reader].append(number)
        return cast

    def test_mana_of_one_colour_pays_in_the_order_wubrg(self):
        # {G}, {R}, {B}, {U}, {W} as they stand. One takes {W}, two {W}{U},
        # three {W}{U}{B}, four all but {G}. (As they stand: {G} first.)
        self.assertEqual(self.readers_cast("G R B U W", ("{W}", "{U}", "{B}", "{R}", "{G}")),
                         {"{W}": [], "{U}": [1], "{B}": [1, 2], "{R}": [1, 2, 3], "{G}": [1, 2, 3, 4]})

    def test_colourless_then_one_colour_then_the_fewest_colours_as_they_stand(self):
        # {W/U/B}, {R/G}, {W/U}, {G}, {C} as they stand. One takes {C}: {R/G}
        # and {G} pay {G}{G}. Two take {G} too: {R/G} still pays {R}. Three
        # take {R/G}, the first of two sources of two colours: the other and
        # the widest pay {W}{U}. Four take {W/U}: {B} is left.
        self.assertEqual(self.readers_cast("WUB RG WU G C", ("{G}{G}", "{R}", "{W}{U}", "{B}")),
                         {"{G}{G}": [1], "{R}": [1, 2], "{W}{U}": [1, 2, 3], "{B}": [1, 2, 3, 4]})

    def test_lands_stand_before_rocks_and_rocks_before_creatures(self):
        # T1 the Quay ({W/U}) pays the Gem {1} ({W/R}); T2 both pay the Druid
        # {2} ({W/G}). T3 a Payer drawn, whose own mana is {B}: {1} takes the
        # Quay, {2} the Gem too. The Reader needs that {B} and a colour of
        # one of the three. T4: the three, the Payer and the Reader, 5.
        cast = {}
        for reader in ("{B}{U}", "{B}{R}", "{B}{G}"):
            cast[reader] = []
            for number in (1, 2):
                deck = engine.ManaDeck(
                    "probe-deck", "WUBRG", "{W}{W}{W}{W}{W}{W}",
                    lands={"Quay": engine.Land("WU")}, searches={}, creatures={"Druid": engine.Creature("WG")},
                    rocks={"Gem": engine.Rock("{1}", "WR"), "Payer": engine.Rock(f"{{{number}}}", "B"),
                           "Reader": engine.Rock(reader, "C")})
                metadata = {"Quay": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                            "Druid": {"type_line": "Creature — Druid", "mana_cost": "{2}", "cmc": 2},
                            **{name: {"type_line": "Artifact", "mana_cost": rock.cost}
                               for name, rock in deck.rocks.items()}}
                order = ["Blank"] * 11 + ["Payer", "Blank", "Blank", "Quay", "Gem", "Reader", "Druid"] + ["Blank"] * 3
                stats = made_up_game(deck, order, metadata)
                found = [stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)]
                self.assertIn(found, ([1, 2, 3, 4], [1, 2, 3, 5]))
                if found[3] == 5:
                    cast[reader].append(number)
        self.assertEqual(cast, {"{B}{U}": [], "{B}{R}": [1], "{B}{G}": [1, 2]})


class OneColourTests(unittest.TestCase):
    """Mana that is all of one colour, where hidden-legion's one such card
    (its games: OneColourTests in tests/test_mana_simulation_hidden_legion.py)
    shows less."""

    def test_a_fixed_number_of_mana_can_be_of_one_colour(self):
        # Made up: the deck's one such card counts Elves. "Add two mana of any
        # one color", here {G} or {W} in a deck of three colours. T1, T2 a
        # Crag ({C}), T2 the Druid {2}. T3, no land: {C}{C} and the two, 4,
        # {W} 2, {U} 0 and {G} 2; they pay a commander of {G}{G} or {W}{W}
        # and none of {G}{W} or {U}{U}.
        found = {}
        for commander in ("{G}{G}", "{W}{W}", "{G}{W}", "{U}{U}"):
            deck = self.declared(
                "probe-deck", "WUG", commander, lands={"Crag": engine.Land("C")},
                rocks={}, searches={}, creatures={"Druid": engine.Creature("GW GW", one_colour=True)})
            metadata = {"Crag": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                        "Druid": {"type_line": "Creature — Druid", "mana_cost": "{2}", "cmc": 2}}
            stats = made_up_game(deck, ["Blank"] * 14 + ["Crag", "Crag", "Druid"] + ["Blank"] * 4, metadata)
            found[commander] = ([[stats[key][turn][0] for turn in (1, 2, 3)]
                                 for key in ("mana_by_turn", "w_by_turn", "u_by_turn", "g_by_turn")],
                                stats["commander_castable_turn"])
        mana = [[1, 2, 4], [0, 0, 2], [0, 0, 0], [0, 0, 2]]
        self.assertEqual(found, {"{G}{G}": (mana, [3]), "{W}{W}": (mana, [3]), "{G}{W}": (mana, []),
                                 "{U}{U}": (mana, [])})

    def test_the_last_mana_of_one_colour_left_is_plain_mana(self):
        # Made up: hidden-legion's mana of one colour is of any of the five,
        # and no cost of it was found that shows it. Both Crags ({C}) make
        # mana from T2 on, when they pay the Druid {1} and the Sprite {1}
        # ({W} or {U}). T3, no land: {C}{C}, the Druid's two of one colour
        # ({W} or {G}) and the Sprite's, 5. The Stones make {C}: the first,
        # {3}, takes the Crags and one of the two; the second, {W}, the other
        # (the first as they stand of two sources of two colours); the third,
        # {U}, the Sprite's. T4: 5 and the three Stones. (Were the one left
        # still held for last, the Sprite's would pay {W}, the third Stone
        # would wait for T4, and T4 would have 7.)
        stones = {"Stone A": "{3}", "Stone B": "{W}", "Stone C": "{U}"}
        deck = self.declared(
            "probe-deck", "WUG", "{G}", searches={},
            lands={"Crag": engine.Land("C", engine.NeedsOtherLands(1))},
            rocks={name: engine.Rock(cost, "C") for name, cost in stones.items()},
            creatures={"Druid": engine.Creature("GW GW", one_colour=True), "Sprite": engine.Creature("WU")})
        metadata = {"Crag": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    **{name: {"type_line": "Creature", "mana_cost": "{1}", "cmc": 1} for name in deck.creatures},
                    **{name: {"type_line": "Artifact", "mana_cost": cost} for name, cost in stones.items()}}
        stats = made_up_game(deck, ["Blank"] * 14 + ["Crag", "Crag", "Druid", "Sprite", *stones], metadata)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)], [0, 2, 5, 8])

    def test_one_mana_of_one_colour_is_one_mana_of_any(self):
        # Made up: no cost of hidden-legion was found that shows it. T1-T4 the
        # Quay ({W} or {B}), the Peak ({U} or {R}) and two Meads ({W} or {G});
        # the Druid, the one Elf, on T2 off two lands. T5: the four lands and
        # her one mana of any colour, marked or not. {W}{W}{U}{B}{R} asks the
        # five, and by the engine's rule (nothing taken back) is refused: {W}
        # takes the Quay. (The cards allow it: a known limit of engine.pay.)
        # {W}{U}{B}{G} is payable from three lands and her one on T3.
        for one_colour in (False, True):
            found = {}
            for commander in ("{W}{W}{U}{B}{R}", "{W}{U}{B}{G}"):
                deck = engine.ManaDeck(
                    "probe-deck", "WUBRG", commander, rocks={}, searches={},
                    lands={"Quay": engine.Land("WB"), "Peak": engine.Land("UR"), "Mead": engine.Land("WG")},
                    creatures={"Druid": engine.Creature("WUBRG", per="Elf", one_colour=one_colour)})
                metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                            "Druid": {"type_line": "Creature — Elf", "mana_cost": "{2}", "cmc": 2}}
                stats = made_up_game(deck, ["Blank"] * 14 + ["Quay", "Peak", "Mead", "Mead", "Druid", "Blank", "Blank"],
                                     metadata)
                found[commander] = ([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4, 5)],
                                    stats["commander_castable_turn"])
            with self.subTest(one_colour=one_colour):
                self.assertEqual(found, {"{W}{W}{U}{B}{R}": ([1, 2, 4, 5, 5], []),
                                         "{W}{U}{B}{G}": ([1, 2, 4, 5, 5], [3])})

    def declared(self, *args, **kwargs):
        """The deck, which the engine plays."""
        try:
            return engine.ManaDeck(*args, **kwargs)
        except ValueError as refused:
            self.fail(f"refused: {refused}")

    def test_two_copies_of_such_a_card_stop_the_run_before_the_first_shuffle(self):
        # Two of them out could each make another colour; the engine reads
        # one. No legal deck holds two. Through both functions that deal a
        # game; stopped before it, no game shows this.
        sim = deck_module("hidden-legion").ENGINE
        decklist = sim.build_decklist({"decklist": [{"name": "Forest", "quantity": 9},
                                                    {"name": "Wirewood Channeler", "quantity": 2}]})
        for label, deal in (("a run", lambda: sim.run_chunk((decklist, METADATA, 1))),
                            ("an opening hand", lambda: sim.commander_mulligan(decklist, METADATA, {"Forest"}))):
            with self.subTest(label), patch.object(random, "shuffle") as shuffle:
                with self.assertRaises(ValueError) as stopped:
                    deal()
                self.assertIn("mana_simulation_hidden_legion: Wirewood Channeler", str(stopped.exception))
                self.assertFalse(shuffle.called)


class RestrictedManaTests(unittest.TestCase):
    """Mana a card makes for spells of a kind alone (OnlyFor), where
    creeping-corruption's land and verdant-tide's creature (their games:
    SeedcoreTests in tests/test_mana_simulation_creeping_corruption.py,
    HalflingTests in tests/test_mana_simulation_verdant_tide.py) show less:
    what is left after a card is paid for, two kinds in one deck. Made up: a
    deck of {W} and {G}. The Nest makes {C}, or {G} for a legendary spell, the Hive for an Elf
    creature spell; the Halfling, a creature {G}, makes the Nest's. The first
    land out enters tapped where ``played`` says ``late``. The Mox {0} makes
    {W} beside the commander, the Queen."""

    LEGENDARY = engine.OnlyFor("G", "Legendary")

    def played(self, hand, draws=(), cards=None, bottom=(), commander="{W}{W}{W}{W}{W}{W}", late=False, lands=None,
               casts_commander=False, queen=("Legendary Creature — Elf Noble", "")):
        """One game. ``cards``, by name: a rock that makes {C} as (type line,
        cost), a spell as (type line, cost, text). ``queen``: the commander's
        type line and text."""
        entry = engine.NeedsOtherLands(1) if late else engine.Untapped()
        lands = {"Forest": engine.Land("G", entry, "Basic Forest"),
                 "Field": engine.Land("W", entry, "Basic Plains"),
                 "Crag": engine.Land("C", entry), "Nest": engine.Land("C", entry, only_for=self.LEGENDARY),
                 "Hive": engine.Land("C", entry, only_for=engine.OnlyFor("G", "Elf Creature")),
                 **(lands or {})}
        rocks = {name: engine.Rock(card[1], "C") for name, card in (cards or {}).items() if len(card) == 2}
        if casts_commander:
            rocks["Mox"] = engine.Rock("{0}", "W", needs=engine.NeedsCommander())
        deck = engine.ManaDeck(
            "probe-deck", "WG", commander, lands=lands, searches={}, rocks=rocks,
            creatures={"Halfling": engine.Creature("C", only_for=self.LEGENDARY)},
            cast_order=(*rocks, "Halfling"), casts_commander=casts_commander, commander="Queen")
        metadata = {**{name: {"type_line": "Land"} for name in lands}, "Blank": {"type_line": "Sorcery"},
                    "Halfling": {"type_line": "Creature — Halfling Citizen", "mana_cost": "{G}"},
                    "Mox": {"type_line": "Legendary Artifact", "mana_cost": "{0}"},
                    "Queen": {"type_line": queen[0], "oracle_text": queen[1]},
                    **{name: {"type_line": line, "mana_cost": cost, "oracle_text": "".join(text)}
                       for name, (line, cost, *text) in (cards or {}).items()}}
        draws = [*draws, *["Blank"] * (10 - len(draws))]
        return made_up_game(deck, [*bottom, *reversed(draws), *hand, *["Blank"] * (7 - len(hand))], metadata)

    def test_a_creature_makes_a_colour_for_a_spell_of_the_kind_alone(self):
        # T1 the Forest pays the Halfling, a spell. From T2 on the Forest and the
        # Halfling, 2 mana: {G}{G} for a legendary spell and for the
        # commander, {G} and {C} for any other. Green counts the Halfling's.
        for line, castable in (("Sorcery", [1, 0, 0]), ("Legendary Sorcery", [1, 1, 1])):
            with self.subTest(spell=line):
                stats = self.played(["Forest", "Halfling", "Spell"], cards={"Spell": (line, "{G}{G}", "")},
                                    commander="{G}{G}")
                self.assertEqual(([[stats[key][turn][0] for turn in (1, 2, 3)]
                                   for key in ("mana_by_turn", "g_by_turn")],
                                  [[stats[key][turn] for turn in (1, 2, 3)]
                                   for key in ("castable_spell_by_turn", "commander_by_turn")]),
                                 ([[1, 2, 2], [1, 2, 2]], [castable, [0, 1, 1]]))

    def test_its_place_in_a_payment_and_what_is_left_of_it(self):
        # Two lands from T2 on: they pay the Payer and, off what is left, the
        # Reader {G} that turn, or the next, or never. Each makes {C} from then
        # on: T3's and T4's mana is the lands' 2, the Payer's 1, and the
        # Reader's 1 if it was cast. A Payer of {1}: the Nest before the
        # Forest, the Crag before the Nest. A Payer of {G}, legendary: the
        # Forest before the Nest, though the Nest came first (it has {C} too): the
        # Reader is cast on T3; but the Nest, one colour, before the Garden,
        # which makes the Reader's {W}. One Nest left makes {G} for a legendary
        # Reader and for no other, whatever the first paid for.
        legendary, garden = "Legendary Artifact", {"Garden": engine.Land("WG", engine.NeedsOtherLands(1))}
        for lands, payer, reader, mana in (
                (["Forest", "Nest"], ("Artifact", "{1}"), "Artifact", [4, 4]),
                (["Crag", "Nest"], ("Artifact", "{1}"), legendary, [4, 4]),
                (["Crag", "Nest"], ("Artifact", "{1}"), "Artifact", [3, 3]),
                (["Nest", "Nest"], (legendary, "{1}"), "Artifact", [3, 3]),
                (["Nest", "Nest"], (legendary, "{1}"), legendary, [4, 4]),
                (["Nest", "Nest"], ("Artifact", "{1}"), legendary, [4, 4]),
                (["Nest", "Forest"], (legendary, "{G}"), "Artifact", [3, 4]),
                (["Nest", "Forest"], ("Artifact", "{G}"), legendary, [4, 4]),
                (["Nest", "Garden"], (legendary, "{G}"), "White", [4, 4])):
            with self.subTest(lands=lands, payer=payer, reader=reader):
                held = ("Artifact", "{W}") if reader == "White" else (reader, "{G}")
                stats = self.played([*lands, "Payer", "Reader"], cards={"Payer": payer, "Reader": held}, late=True,
                                    lands=garden)
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)], [0, 2, *mana])

    def test_a_commander_cast_is_paid_with_its_colour(self):
        # T1 the Nest, T2 the Forest: {G}{G}, all of it, for the commander, who
        # is legendary. T3 (no land): the two, and the Mox {0}, {W} beside her.
        stats = self.played(["Forest", "Nest", "Mox"], commander="{G}{G}", casts_commander=True)
        self.assertEqual([stats[key][turn][0] for key in ("mana_by_turn", "w_by_turn") for turn in (1, 2, 3)],
                         [1, 2, 3, 0, 1, 1])

    def test_the_commander_is_of_a_kind_by_the_front_half_of_its_type_line(self):
        # Two Hives, {G}{G} on T2 for an Elf creature spell alone: whether they
        # pay for a commander of {G}{G}, and, in a deck that casts it, whether
        # it is cast: the Mox {0}, played on T1, makes its {W} beside it from T2
        # on, 1 white, and a third mana on T3; not cast, neither. The third
        # line is of the shape of Etali, Primal Conqueror, "Legendary Creature
        # — Elder Dinosaur", whose back face alone is Phyrexian.
        out, never_out = ([1, 2, 3], [0, 1, 1]), ([1, 2, 2], [0, 0, 0])     # mana, white on T1 to T3
        for line, text, want in (
                ("Legendary Creature — Elf Noble", "", 1), ("Legendary Creature — Dinosaur", "", 0),
                ("Legendary Creature — Elder Dinosaur // Legendary Creature — Elf Elder Dinosaur", "", 0),
                ("Legendary Creature — Elf Noble // Legendary Planeswalker — Queen", "", 1),
                ("Legendary Planeswalker — Elf // Legendary Creature — Elf", "", 0),
                ("Legendary Creature — Shapeshifter", "Changeling (This card is every creature type.)", 1)):
            for casts, made in ((False, never_out), (True, out if want else never_out)):
                with self.subTest(commander=line, casts=casts):
                    stats = self.played(["Hive", "Hive", "Mox"], commander="{G}{G}", queen=(line, text),
                                        casts_commander=casts)
                    self.assertEqual([stats["commander_by_turn"][turn] for turn in (1, 2)], [0, want])
                    self.assertEqual(tuple([stats[key][turn][0] for turn in (1, 2, 3)]
                                           for key in ("mana_by_turn", "w_by_turn")), made)

    def test_a_named_commander_with_no_type_line_stops_the_run(self):
        # Read as of no kind, the Hives would never pay for the commander,
        # without a word. No entry in the card data, and an entry with no front
        # type line: before the first shuffle, for a run and an opening hand.
        deck = engine.ManaDeck(
            "probe-deck", "G", "{G}{G}", rocks={}, searches={}, commander="Queen",
            lands={"Hive": engine.Land("C", only_for=engine.OnlyFor("G", "Elf Creature"))})
        sim, decklist, hive = engine.ManaEngine(deck), ["Hive"] * 20, {"Hive": {"type_line": "Land"}}
        for card in (None, {}, *({"type_line": line} for line in ("", " ", None, " // Legendary Creature — Elf"))):
            metadata = hive if card is None else {**hive, "Queen": card}
            for label, deal in (("a run", lambda: sim.run_simulation(decklist, metadata, 1)),
                                ("an opening hand", lambda: sim.commander_mulligan(decklist, metadata, {"Hive"}))):
                with self.subTest(label, card=card), patch.object(engine.random, "shuffle") as shuffle:
                    with self.assertRaisesRegex(ValueError, "^Queen: no type line in the card data$"):
                        deal()
                    self.assertFalse(shuffle.called)

    def test_a_land_of_a_colour_keeps_it_for_a_spell_of_the_kind(self):
        # The Tor: {W}, or {G} for a legendary spell. T1: either for one; {W}
        # alone for any other.
        tor = {"Tor": engine.Land("W", only_for=self.LEGENDARY)}
        self.assertEqual({(line, cost): self.played(["Tor", "Spell"], cards={"Spell": (line, cost, "")}, lands=tor)[
            "castable_spell_by_turn"][1] for line in ("Sorcery", "Legendary Sorcery") for cost in ("{W}", "{G}")},
                         {("Sorcery", "{W}"): 1, ("Sorcery", "{G}"): 0, ("Legendary Sorcery", "{W}"): 1,
                          ("Legendary Sorcery", "{G}"): 1})

    def test_each_land_reads_the_kind_of_its_own_text(self):
        # From T2 on two lands and a spell of {G}{G}: castable when both make
        # {G} for it. An Elf creature spell is a creature by its type line, a
        # card with changeling an Elf.
        changeling = "Changeling (This card is every creature type.)"
        for line, text, want in (("Legendary Creature — Elf Druid", "", {"Nest Nest", "Hive Nest", "Hive Hive"}),
                                 ("Legendary Sorcery", "", {"Nest Nest"}),
                                 ("Creature — Elf Druid", "", {"Hive Hive"}),
                                 ("Creature — Shapeshifter", changeling, {"Hive Hive"}),
                                 ("Kindred Instant — Shapeshifter", changeling, set()),
                                 ("Kindred Instant — Elf", "", set()), ("Creature — Goblin", "", set())):
            with self.subTest(spell=line):
                self.assertEqual({lands for lands in ("Nest Nest", "Hive Nest", "Hive Hive") if self.played(
                    [*lands.split(), "Spell"], cards={"Spell": (line, "{G}{G}", text)})["castable_spell_by_turn"][2]},
                                 want)

    def test_it_counts_in_full_for_the_choice_of_a_land(self):
        # The Nest counts as {G} and {C}: the land drop takes it before the
        # Field ({W}), of one kind of mana. (W, G on T1.) The Trail on T2, for
        # a basic: the Field for the {W} no land out makes, and not the Forest,
        # the later name. (W, G on T2: the Trail's find and the Nest.)
        stats = self.played(["Field", "Nest"])
        self.assertEqual((stats["w_by_turn"][1][0], stats["g_by_turn"][1][0]), (0, 1))
        stats = self.played(["Nest"], ["Blank", "Trail"], bottom=["Forest", "Field"],
                            lands={"Trail": engine.Fetch("Basic")})
        self.assertEqual((stats["w_by_turn"][2][0], stats["g_by_turn"][2][0]), (1, 1))

    def test_it_is_no_colour_for_an_ability(self):
        # The Sieve ({C}, or {W} for a mana it takes) on T2 beside a Nest: {G}
        # for a legendary spell pays no ability that takes {G/W}; the Nest pays
        # one that takes any mana, as {C}. (T2's white.)
        for takes, white in (("{G/W}", 0), ("{1}", 1)):
            with self.subTest(takes=takes):
                stats = self.played(["Nest"], ["Blank", "Sieve"], lands={
                    "Sieve": engine.Land("C", converts=engine.Conversion(takes, "W"))})
                self.assertEqual((stats["mana_by_turn"][2][0], stats["w_by_turn"][2][0]), (2, white))

    def test_a_land_that_makes_nothing_alone_reads_the_mana_as_an_ability_does(self):
        # The Sieve (nothing; {W}{G} for a mana it takes, or {W} beside an
        # artifact) on T2 beside a Nest: {G} for a spell of the kind does not
        # pay {G/W}, the Nest's {C} pays {1}, and a land whose mana is for
        # artifact spells is no artifact. (T2's mana and white.)
        for sieve, made in ((engine.Land("", converts=engine.Conversion("{G/W}", "W G")), (1, 0)),
                            (engine.Land("", converts=engine.Conversion("{1}", "W G")), (2, 1)),
                            (engine.Land("", richer=("W", engine.NeedsArtifact())), (1, 0))):
            for kind in ("Legendary", "Artifact"):
                with self.subTest(sieve=sieve, kind=kind):
                    stats = self.played(["Nest"], ["Blank", "Sieve"], lands={
                        "Nest": engine.Land("C", only_for=engine.OnlyFor("G", kind)), "Sieve": sieve})
                    self.assertEqual((stats["mana_by_turn"][2][0], stats["w_by_turn"][2][0]), made)


def dealt(hand, draws=(), bottom=()):
    """An order that deals ``hand`` and Blanks as the opening seven, then
    ``draws``; ``bottom``, from the bottom up, no draw reaches. A hand of fewer
    than two sources loses its dearest other card to the paid mulligan: such a
    hand holds the Bait, {9}."""
    return [*bottom, *["Blank"] * (14 - len(draws)), *reversed(draws), *hand, *["Blank"] * (7 - len(hand))]


BAIT = {"type_line": "Sorcery", "mana_cost": "{9}", "cmc": 9}


def figures(stats, turns, colours):
    """By turn: the mana, then what may be of each of ``colours``."""
    return [tuple(stats[key][turn][0] for key in ("mana_by_turn", *(f"{colour.lower()}_by_turn" for colour in colours)))
            for turn in turns]


class CreatureLandTests(unittest.TestCase):
    """A land that is a creature too (Land.creature), where eternal-harvest's
    Dryad Arbor (its games: DryadArborRuleTests in
    tests/test_mana_simulation_eternal_harvest.py) shows less: one that a
    search puts out, that enters tapped by its own rule, whose mana pays a
    filter land, of two colours. Made up: the Dryad, {W}; the Map costs {0}."""

    LANDS = {"Field": engine.Land("W", types="Basic Meadow"), "Hill": engine.Land("G", types="Basic Meadow"),
             "Dryad": engine.Land("W", types="Thicket", creature=True),
             "Sieve": engine.Land("C", converts=engine.Conversion("{U/W}", "WG WG"))}

    def played(self, hand, draws=(), bottom=(), lands=None, search=None):
        """One game's (mana, white, green) of turns 1 to 3, and its record."""
        deck = engine.ManaDeck("probe-deck", "WG", "{9}", rocks={},
                               lands={**self.LANDS, **(lands or {})}, searches={"Map": search} if search else {})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Dryad": {"type_line": "Land Creature — Elf"}, "Bait": BAIT,
                    "Map": {"type_line": "Sorcery", "mana_cost": "{0}", "cmc": 0}}
        stats = made_up_game(deck, dealt(hand, draws, bottom), metadata)
        return figures(stats, [1, 2, 3], "WG"), stats

    def test_one_that_a_search_puts_out_makes_its_mana_from_the_next_turn(self):
        # T1 the Hill and the Dryad the Map finds, untapped (a land that is no
        # creature: 2 mana on T1) or tapped: 1, then 2. Into the hand, with no
        # land played: it is T1's land, 0, then 1.
        for goes, hand, want in ((engine.Goes.BATTLEFIELD, ["Hill"], [(1, 0, 1), (2, 1, 1), (2, 1, 1)]),
                                 (engine.Goes.TAPPED, ["Hill"], [(1, 0, 1), (2, 1, 1), (2, 1, 1)]),
                                 (engine.Goes.HAND, [], [(0, 0, 0), (1, 1, 0), (1, 1, 0)])):
            with self.subTest(goes=goes):
                found, _ = self.played([*hand, "Map", "Bait"], bottom=["Dryad"],
                                       search=engine.LandSearch("Thicket", (goes,)))
                self.assertEqual(found, want)

    def test_it_enters_by_its_own_rule(self):
        # T1 the Dryad. By {W}'s rule untapped, no tapped land drop; one that
        # enters tapped is one. Its mana comes on T2 all the same.
        for entry, tapped in ((engine.Untapped(), 0), (engine.Tapped(), 1)):
            with self.subTest(entry=entry):
                found, stats = self.played(["Dryad", "Bait"], lands={
                    "Dryad": engine.Land("W", entry, creature=True)})
                self.assertEqual((found, stats["tapped_land_turns"][1]), ([(0, 0, 0), (1, 1, 0), (1, 1, 0)], tapped))

    def test_a_fetch_land_that_finds_it_may_put_it_out_tapped(self):
        # T1 the Grove finds the Dryad, untapped by its own rule. As the first
        # land it is a tapped land drop where the Grove asks for four lands.
        for untapped_from, tapped in ((1, 0), (4, 1)):
            with self.subTest(untapped_from=untapped_from):
                found, stats = self.played(["Grove", "Bait"], bottom=["Dryad"], lands={
                    "Grove": engine.Fetch("Thicket", untapped_from=untapped_from)})
                self.assertEqual((found, stats["tapped_land_turns"][1]), ([(0, 0, 0), (1, 1, 0), (1, 1, 0)], tapped))

    def test_a_filter_land_waits_for_its_mana(self):
        # T1 the Sieve, {C}. T2 the Dryad: no {W} to pay with, so {C}. T3 its
        # {W} pays the Sieve: two mana, each {W} or {G}.
        found, _ = self.played(["Sieve", "Bait"], ["Blank", "Dryad"])
        self.assertEqual(found, [(1, 0, 0), (1, 0, 0), (2, 2, 2)])

    def test_its_place_is_that_of_a_land_that_makes_no_mana_this_turn(self):
        # The Nymph, {W} or {G}: after the Meadow, {W}, on T2; its two colours
        # put it before the Mire, {W}, which enters tapped.
        lands = {"Meadow": engine.Land("W"), "Mire": engine.Land("W", engine.Tapped()),
                 "Nymph": engine.Land("WG", creature=True)}
        for other, want in (("Meadow", [(1, 1, 0), (1, 1, 0), (2, 2, 1)]), ("Mire", [(0, 0, 0), (1, 1, 1), (2, 2, 1)])):
            for hand in (["Nymph", other], [other, "Nymph"]):
                with self.subTest(hand=hand):
                    self.assertEqual(self.played(hand, lands=lands)[0], want)

    def test_it_is_counted_among_the_lands_the_turn_it_enters(self):
        # T1 the Dryad, {W}, then the Map: green is the colour that is not
        # there: the Hill, and not the Plot ({W}), the later name. Not counted,
        # the Plot: white 2 on T2.
        found, _ = self.played(["Dryad", "Map"], bottom=["Plot", "Hill"], search=engine.LandSearch(
            "Meadow", (engine.Goes.TAPPED,)), lands={"Plot": engine.Land("W", types="Meadow")})
        self.assertEqual(found[:2], [(0, 0, 0), (2, 1, 1)])


class FindTests(unittest.TestCase):
    """Which land a search and a fetch land find (LandPlace), each term on the
    same lands, where the decks' own cards show them apart. Made up: lands of
    the type Meadow; the Map costs {0}, and so does the Stone, {G}{G}."""

    LANDS = {"Field": engine.Land("W", types="Meadow"), "Hill": engine.Land("G", types="Meadow"),
             "Isle": engine.Land("U", types="Meadow"), "Heath": engine.Land("WG", engine.Tapped(), "Meadow"),
             "Grotto": engine.Land("UG", types="Meadow", pays_life=True),
             "Vale": engine.Land("WG", types="Meadow", pays_life=True), "Cairn": engine.Land("WC", types="Meadow"),
             "Well": engine.Land("C", types="Marsh", grants=("Marsh", "G")), "Bog": engine.Land("W"),
             "Waste": engine.Land("C", types="Meadow")}
    TAPPED, OUT, HAND = engine.Goes.TAPPED, engine.Goes.BATTLEFIELD, engine.Goes.HAND

    def played(self, bottom, out="Bog", goes=(OUT,), untapped_from=None, hand=()):
        """The game after turn 2, on which the Map or, with ``untapped_from``,
        the Road looks for a land, beside the land ``out``."""
        fetch = untapped_from is not None
        deck = engine.ManaDeck(
            "probe-deck", "WUG", "{9}", rocks={"Stone": engine.Rock("{0}", "G G")},
            lands={**self.LANDS, **({"Road": engine.Fetch("Meadow", untapped_from)} if fetch else {})},
            searches={} if fetch else {"Map": engine.LandSearch("Meadow", goes)})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT, "Map": {"type_line": "Sorcery", "mana_cost": "{0}", "cmc": 0},
                    "Stone": {"type_line": "Artifact", "mana_cost": "{0}", "cmc": 0}}
        order = dealt([out, "Bait", *hand], ["Blank", "Road" if fetch else "Map"], bottom)
        with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, set(deck.lands))
        for turn in (1, 2):
            game.play_turn(turn)
        self.assertEqual(game.lands[0], out)
        return game

    def test_each_term_beside_a_land_of_one_colour(self):
        # {W} out. What a fetch land finds, one whose find enters tapped with
        # it, a search that puts the land out as it enters, and one that taps.
        for label, bottom, *want in (
                ("the later name", ["Hill", "Isle"], "Isle", "Isle", "Isle", "Isle"),
                ("two missing colours, life or not", ["Hill", "Grotto", "Isle"], *["Grotto"] * 4),
                ("a missing colour before more colours", ["Cairn", "Hill"], *["Hill"] * 4),
                ("untapped before more colours", ["Field", "Hill", "Heath"], "Hill", "Heath", "Hill", "Heath"),
                ("untapped before a missing colour", ["Field", "Heath"], "Field", "Heath", "Field", "Heath"),
                ("no life among as many missing colours", ["Hill", "Vale"], "Hill", "Vale", "Vale", "Vale"),
                ("life before entering tapped", ["Vale", "Heath"], "Vale", "Vale", "Vale", "Vale"),
                ("a colour before {C}", ["Waste", "Field"], *["Field"] * 4),
                ("{C} beside a colour", ["Cairn", "Field"], *["Cairn"] * 4)):
            for library in (bottom, bottom[::-1]):
                with self.subTest(label, library=library):
                    self.assertEqual([self.played(library, **how).lands[1:] for how in (
                        {"untapped_from": 1}, {"untapped_from": 4}, {}, {"goes": (self.TAPPED,)})],
                        [[land] for land in want])

    def test_a_land_that_would_make_no_mana_is_no_better_than_a_tapped_one(self):
        # The Sieve makes one mana of any colour beside a Marsh, else nothing.
        # {W} out: the Heath, tapped, for its {G}. Beside the Well, a Marsh
        # that makes {G}: the Sieve, for its mana this turn, and where both
        # enter tapped for two new colours, {W} and {U}, against one.
        with patch.dict(self.LANDS, {"Sieve": engine.Land("", richer=("WUG", engine.NeedsLand("Marsh")),
                                                          types="Meadow")}):
            for out, found in (("Bog", "Heath"), ("Well", "Sieve")):
                for how in ({"untapped_from": 1}, {"untapped_from": 4}, {}, {"goes": (self.TAPPED,)}):
                    for library in (["Heath", "Sieve"], ["Sieve", "Heath"]):
                        with self.subTest(out=out, library=library, **how):
                            self.assertEqual(self.played(library, out, **how).lands[1:], [found])

    def test_a_paid_mulligan_takes_a_fetch_land_by_an_untapped_find(self):
        # The paid seven: the Delta, the Heath, tapped, and five Fields. No
        # land out, the Delta would find the Sieve, which makes nothing yet but
        # enters untapped, rather than the Heath: the Heath goes. (By the land
        # drop's find, a Heath, the Delta would, the earlier name.) No fetch
        # land of a deck finds a land that makes nothing.
        deck = engine.ManaDeck("probe-deck", "WUG", "{9}", rocks={}, searches={}, lands={
            "Field": self.LANDS["Field"], "Heath": self.LANDS["Heath"], "Delta": engine.Fetch("Meadow", 1),
            "Sieve": engine.Land("", richer=("WUG", engine.NeedsLand("Marsh")), types="Meadow"),
            "Fen": engine.Land("G", types="Marsh")})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"}}
        for library in (["Heath", "Sieve"], ["Sieve", "Heath"]):
            with self.subTest(library=library):
                order = [*library, *["Blank"] * 10, "Delta", "Heath", *["Field"] * 5]
                with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, set(deck.lands))
                self.assertEqual((game.mulligan_attempt, game.library[0], sorted(game.hand)),
                                 (2, "Heath", ["Delta", *["Field"] * 5]))

    def test_a_land_out_counts_the_colour_it_is_granted(self):
        # Beside the Well, {C} of its own and {G} as a Marsh, the Field's {W} is
        # new and the Hill's {G} is not; beside the Bog, {W}, the other way.
        self.assertEqual([self.played(["Hill", "Field"], out).lands[1] for out in ("Well", "Bog")], ["Field", "Hill"])

    def test_what_a_rock_makes_does_not_count(self):
        # {W} out and the Stone's {G}{G}: the Hill's {G} is missing all the
        # same. (Counted, the Plot's {W} is as good and its name the later.)
        with patch.dict(self.LANDS, {"Plot": engine.Land("W", types="Meadow")}):
            for how in ({}, {"untapped_from": 1}):
                with self.subTest(**how):
                    game = self.played(["Plot", "Hill"], hand=["Stone"], **how)
                    self.assertEqual((game.rocks, game.lands), (["Stone"], ["Bog", "Hill"]))

    def test_each_land_of_one_search_is_chosen_with_those_before_it_out(self):
        # {W} out: the Isle, the later name; then the Hill, since {U} is out.
        # Into the hand, a second Bog played, the first is not out: two Isles.
        bottom = ["Isle", "Isle", "Hill"]
        self.assertEqual(self.played(bottom, goes=(self.TAPPED,) * 2).lands[1:], ["Isle", "Hill"])
        game = self.played(bottom, goes=(self.HAND,) * 2, hand=["Bog"])
        self.assertEqual((game.lands, [card for card in game.hand if card in bottom]), (["Bog"] * 2, ["Isle"] * 2))


class SearchesAsHeldTests(unittest.TestCase):
    """The searches in the order the hand holds them (searches_as_held), where
    scorched-orbit's (their games: RampTests in
    tests/test_mana_simulation_scorched_orbit.py) show less: two copies of one.
    Made up: the Map for a Field, {W}, the Chart for a Hill, {G}, {1} each, both
    put out untapped."""

    def test_every_copy_in_the_hands_order(self):
        # T1: a Field pays the first held, whose land pays the next, and so on.
        # The lands that come out after the Field, by the searches as the hand
        # holds them (it is drawn from the end of the order).
        lands = {"Field": engine.Land("W", types="Meadow"), "Hill": engine.Land("G", types="Marsh")}
        searches = {"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,)),
                    "Chart": engine.LandSearch("Marsh", (engine.Goes.BATTLEFIELD,))}
        metadata = {**{name: {"type_line": "Land"} for name in lands}, "Blank": {"type_line": "Sorcery"},
                    **{name: {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1} for name in searches}, "Bait": BAIT}
        for as_held, hand, want in (
                (True, ["Chart", "Map", "Chart"], ["Hill", "Field", "Hill"]),
                (True, ["Map", "Chart", "Chart"], ["Field", "Hill", "Hill"]),
                (True, ["Chart", "Chart", "Map", "Chart", "Map"], ["Hill", "Hill", "Field", "Hill", "Field"]),
                (False, ["Chart", "Map", "Chart"], ["Field", "Hill"])):
            with self.subTest(as_held=as_held, hand=hand):
                deck = engine.ManaDeck("probe-deck", "WG", "{9}", lands=lands, rocks={},
                                       searches=searches, searches_as_held=as_held)
                order = dealt([*reversed(hand), "Field", "Bait"], bottom=["Field", "Field", "Hill", "Hill", "Hill"])
                with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, set(lands))
                game.play_turn(1)
                self.assertEqual(game.lands[1:], want)


class LeavingLandTests(unittest.TestCase):
    """A land that leaves (Land.turns), where scorched-orbit's Urza's Saga (its
    games: UrzasSagaTests in tests/test_mana_simulation_scorched_orbit.py)
    shows less: out for other numbers of turns, beside one out for longer, put
    out by a search, tapped, one that grants a type, beside a land that is a
    creature, and where what it or another land makes turns on the lands out.
    Made up: the Tale, {G}, tapped on the last of its turns and gone before that
    turn's land drop; the Map and the Druid cost {0}."""

    def played(self, lands, hand, draws=(), bottom=(), goes=engine.Goes.BATTLEFIELD, turns=(1, 2, 3, 4, 5),
               creatures=None):
        """One game's (mana, white, green) of ``turns``."""
        deck = engine.ManaDeck(
            "probe-deck", "WG", "{9}", rocks={}, commander="Queen",
            lands={"Field": engine.Land("W", types="Meadow"), "Bog": engine.Land("C", types="Marsh"), **lands},
            searches={"Map": engine.LandSearch("Marsh", (goes,))}, creatures=creatures or {})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT, "Map": {"type_line": "Sorcery", "mana_cost": "{0}", "cmc": 0},
                    "Druid": {"type_line": "Creature", "mana_cost": "{0}", "cmc": 0},
                    "Queen": {"type_line": "Legendary Creature — Elf"}}
        return figures(made_up_game(deck, dealt(hand, draws, bottom), metadata), turns, "WG")

    def test_it_is_tapped_on_as_many_turns_as_it_says(self):
        # T1 the Field, T2 the Tale: {G} on as many turns as it says, from T2.
        for turns, out in ((2, 2), (3, 3), (None, 4)):
            with self.subTest(turns=turns):
                self.assertEqual(self.played({"Tale": engine.Land("G", turns=turns)}, ["Field", "Bait"],
                                             ["Blank", "Tale"]),
                                 [(1, 1, 0), *[(2, 1, 1)] * out, *[(1, 1, 0)] * (4 - out)])

    def test_one_that_comes_after_another_has_left_has_its_own_turns(self):
        # T1 the Tale, whose {G} is there on T2 too, beside the Field; T3 the
        # Bog, {C}; T4 a second Tale: {G} on T4 and T5, not on T6.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=2)}, ["Tale", "Field", "Bog"],
                                     ["Blank"] * 3 + ["Tale"], turns=range(1, 7)),
                         [(1, 0, 1), (2, 1, 1), (2, 1, 0), (3, 1, 1), (3, 1, 1), (2, 1, 0)])

    def test_two_leave_each_on_its_own_last_turn(self):
        # T1 the Tale {G}, for two turns; T2, its last, the Epic {W}, for three:
        # {W} on T3 and T4, its last. T5 nothing.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=2), "Epic": engine.Land("W", turns=3)},
                                     ["Tale", "Epic"]),
                         [(1, 0, 1), (2, 1, 1), (1, 1, 0), (1, 1, 0), (0, 0, 0)])

    def test_the_other_lands_stay_however_long_they_are_out(self):
        # T1 the Field, T6 the Tale for two turns: the Field's {W} from T5 to
        # T9, the Tale's {G} on T6 and T7 alone.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=2)}, ["Field", "Bait"],
                                     ["Blank"] * 5 + ["Tale"], turns=range(5, 10)),
                         [(1, 1, 0), (2, 1, 1), (2, 1, 1), (1, 1, 0), (1, 1, 0)])

    def test_the_turn_a_search_puts_it_out_is_its_first(self):
        # T1 the Field; the Map on T2. Untapped its {G} on T2 and T3; tapped on
        # T3 alone.
        for goes, want in ((engine.Goes.BATTLEFIELD, [(2, 1, 1), (2, 1, 1), (1, 1, 0)]),
                           (engine.Goes.TAPPED, [(1, 1, 0), (2, 1, 1), (1, 1, 0)])):
            with self.subTest(goes=goes):
                self.assertEqual(self.played({"Tale": engine.Land("G", types="Marsh", turns=2)}, ["Field", "Bait"],
                                             ["Blank", "Map"], ["Tale"], goes, (2, 3, 4)), want)

    def test_a_land_that_comes_as_it_leaves_is_tapped_in_its_own_place(self):
        # T1 the Tale, T2 the Field. T3, the Tale's last: its {G}; the Mire,
        # tapped, or the Dryad, a creature, whose mana waits, comes out once it
        # is gone: the Field's {W} besides, not theirs. T4 theirs.
        for name, land in (("Mire", engine.Land("G", engine.Tapped())),
                           ("Dryad", engine.Land("G", creature=True))):
            with self.subTest(land=name):
                self.assertEqual(self.played({"Tale": engine.Land("G", turns=3), name: land}, ["Tale", "Field"],
                                             ["Blank", "Blank", name], turns=(1, 2, 3, 4)),
                                 [(1, 0, 1), (2, 1, 1), (2, 1, 1), (2, 1, 1)])

    def test_what_it_grants_goes_with_it(self):
        # T1 the Tale, whose land type each land has, with its {G}; T2 the
        # Field: {W} or {G}. T3, its last: its {G}, and gone, the Field's {W}
        # alone (low: the Field could be tapped for {G} while it is there); the
        # Snarl, drawn then, finds no Marsh out and enters tapped.
        lands = {"Tale": engine.Land("G", types="Marsh", grants=("Marsh", "G"), turns=3),
                 "Snarl": engine.Land("G", engine.NeedsLand("Marsh"))}
        self.assertEqual(self.played(lands, ["Tale", "Field"], ["Blank", "Blank", "Snarl"], turns=(1, 2, 3, 4)),
                         [(1, 0, 1), (2, 1, 2), (2, 1, 1), (2, 1, 1)])

    def test_its_last_tap_is_beside_the_lands_out(self):
        # The Tale for three turns, T1 or, beside the Field, T2; what it is
        # tapped for on its last is what it makes with every land still out,
        # itself among them, and nothing a turn later. A {G} for each Marsh,
        # itself and the Bog: two. {W} or {G} while a Marsh is out, itself.
        # The {G} the Druid of T1 adds to its
        # tap. As a creature it is not summoning sick. The face it was played
        # as, {G}, beside the Field. {G} for Elf spells alone, counted as that.
        for label, tale, first, second, want in (
                ("a mana for each land", engine.Land(engine.PerType("G", "Marsh"), types="Marsh", turns=3),
                 "Tale", "Bog", [(1, 0, 1), (3, 0, 2), (3, 0, 2), (1, 0, 0)]),
                ("richer beside a land", engine.Land(
                    "C", types="Marsh", richer=("WG", engine.NeedsLand("Marsh")), turns=3),
                 "Tale", "Blank", [(1, 1, 1), (1, 1, 1), (1, 1, 1), (0, 0, 0)]),
                ("what a creature adds", engine.Land("C", types="Marsh", turns=3),
                 "Tale", "Druid", [(1, 0, 0), (2, 0, 1), (2, 0, 1), (0, 0, 0)]),
                ("a creature", engine.Land("G", creature=True, turns=3),
                 "Tale", "Blank", [(0, 0, 0), (1, 0, 1), (1, 0, 1), (0, 0, 0)]),
                ("a land of two faces", engine.Land("W", back="G", turns=3),
                 "Field", "Tale", [(1, 1, 0), (2, 1, 1), (2, 1, 1), (2, 1, 1)]),
                ("mana for a kind alone", engine.Land(
                    "C", only_for=engine.OnlyFor("G", "Elf"), turns=3),
                 "Tale", "Blank", [(1, 0, 1), (1, 0, 1), (1, 0, 1), (0, 0, 0)])):
            with self.subTest(label):
                # The second is drawn on T2, the Druid on T1.
                draws = [second] if second == "Druid" else ["Blank", second]
                self.assertEqual(self.played({"Tale": tale}, [first, "Bait"], draws, turns=(1, 2, 3, 4), creatures={
                    "Druid": engine.AddsToLands("G", "Marsh")}), want)

    def test_two_on_their_last_turn_are_tapped_beside_each_other(self):
        # T1 the Tale, for three turns; T2 the Pool, for two, which copies its
        # {G}. T3 is the last of both: {G}{G}. T4 nothing.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=3), "Pool": engine.Land(
            engine.Copies(), turns=2)}, ["Tale", "Pool"], turns=(1, 2, 3, 4)),
            [(1, 0, 1), (2, 0, 2), (2, 0, 2), (0, 0, 0)])

    def test_a_land_that_stays_is_read_without_it_on_its_last_turn(self):
        # T1 the Tale, a Marsh for three turns; T2 the Mirror, which copies its
        # {G}, or the Shrine, a {G} for each Marsh. T3: the Tale's {G} alone
        # (low: tapped while it is there they make {G}).
        for name, makes in (("Mirror", engine.Copies()), ("Shrine", engine.PerType("G", "Marsh"))):
            with self.subTest(land=name):
                self.assertEqual(self.played({"Tale": engine.Land("G", types="Marsh", turns=3),
                                              name: engine.Land(makes)}, ["Tale", name], turns=(1, 2, 3, 4)),
                                 [(1, 0, 1), (2, 0, 2), (1, 0, 1), (0, 0, 0)])

    def test_its_last_mana_pays_for_the_mana_of_another_land(self):
        # T1 the Tale, {G}; T2 the Sieve, {C}, or two of {W} or {G} for a {G}.
        # T3: the Tale gone, its {G}, which waits to be spent, still pays. T4
        # {C}.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=3), "Sieve": engine.Land(
            "C", converts=engine.Conversion("{G/U}", "WG WG"))}, ["Tale", "Sieve"], turns=(1, 2, 3, 4)),
            [(1, 0, 1), (2, 2, 2), (2, 2, 2), (1, 0, 0)])

    def test_a_search_on_its_last_turn_does_not_see_it(self):
        # T1 the Tale, T2 the Field, T3, its last, the Map: no land out makes
        # {G}, so the Glade is found, not the Grange {W}, the later name.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=3), "Glade": engine.Land(
            "G", types="Marsh"), "Grange": engine.Land("W", types="Marsh")}, ["Tale", "Field"],
            ["Blank", "Blank", "Map"], ["Grange", "Glade"], turns=(1, 2, 3, 4)),
            [(1, 0, 1), (2, 1, 1), (3, 1, 2), (2, 1, 1)])

    def test_a_fetch_land_on_its_last_turn_does_not_count_it(self):
        # T1 the Tale, T2 the Field, T3, its last, the Road, whose Glade is
        # untapped with three lands out: two are.
        self.assertEqual(self.played({"Tale": engine.Land("G", turns=3), "Glade": engine.Land(
            "G", types="Marsh"), "Road": engine.Fetch("Marsh", untapped_from=3)}, ["Tale", "Field"],
            ["Blank", "Blank", "Road"], ["Glade"], turns=(1, 2, 3, 4)),
            [(1, 0, 1), (2, 1, 1), (2, 1, 1), (2, 1, 1)])


class NeverPlayedLandTests(unittest.TestCase):
    """A land never played (NeverPlayed), where the games of scorched-orbit's
    (NeverPlayedTests in tests/test_mana_simulation_scorched_orbit.py) deal
    themselves the lands the deck plays: a caller of commander_mulligan that
    counts every land."""

    def test_a_caller_that_counts_it_does_not_have_it_played(self):
        # The Pit and one Field: one source, two mulligans, the Blank with the
        # highest mana value to the bottom; the Pit stays in the hand.
        deck = engine.ManaDeck("probe-deck", "W", "{9}", rocks={}, searches={},
                               lands={"Field": engine.Land("W"), "Pit": engine.NeverPlayed()})
        metadata = {"Field": {"type_line": "Land"}, "Pit": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT}
        order = dealt(["Pit", "Field", "Bait"])
        with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, {"Field", "Pit"})
        for turn in (1, 2):
            game.play_turn(turn)
        self.assertEqual((game.mulligan_attempt, game.library[0], game.lands, "Pit" in game.hand),
                         (2, "Bait", ["Field"], True))

    def test_a_spell_with_a_land_back_is_castable_and_never_cast(self):
        # Hydroelectric Specimen, a creature of {2}{U} with a land on its back
        # (no such card of a deck is declared so): three Islands pay for it from
        # T3 on, in a deck that casts its creatures. It is a castable spell then,
        # is not cast, and is in the hand on T10; the Islands alone make mana.
        name = "Hydroelectric Specimen // Hydroelectric Laboratory"
        self.assertEqual((METADATA[name]["mana_cost"], METADATA[name]["type_line"]),
                         ("{2}{U}", "Creature — Weird // Land"))
        deck = engine.ManaDeck("probe-deck", "U", "{9}", rocks={}, searches={},
                               lands={"Island": engine.Land("U"), name: engine.NeverPlayed()}, deploys="Creature",
                               figures={"creatures": engine.Figure.KIND_OUT})
        metadata = {"Island": METADATA["Island"], name: METADATA[name], "Blank": {"type_line": "Sorcery"}}
        order = dealt([name, *["Island"] * 3])
        stats = made_up_game(deck, order, metadata)
        self.assertEqual([(stats["castable_spell_by_turn"][turn], stats["creatures"][turn], stats["mana_by_turn"][turn])
                          for turn in (2, 3, 4)], [(0, [0], [2]), (1, [0], [3]), (1, [0], [3])])
        with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, {"Island", name})
        for turn in range(1, 11):
            game.play_turn(turn)
        self.assertEqual((name in game.hand, game.lands), (True, ["Island"] * 3))


class EnteredOrLandTests(unittest.TestCase):
    """A land's richer mana where the land entered this turn or a land of a
    type is out (EnteredOrLand): how it counts where another land is chosen,
    which perpetual-bloom's Gathering Place (its games: LandRuleTests in
    tests/test_mana_simulation_perpetual_bloom.py) does not show. Made up: the
    Gate, {C}, or {W} or {U} so; the Bog, {W}; the Mire, {W}, a Fen; the Isle,
    {U}, and the Hill, {G}, to find."""

    LANDS = {"Gate": engine.Land("C", richer=("WU", engine.EnteredOrLand("Fen"))), "Bog": engine.Land("W"),
             "Mire": engine.Land("W", types="Fen"), "Isle": engine.Land("U", types="Basic Meadow"),
             "Hill": engine.Land("G", types="Basic Meadow")}

    def played(self, draws, more=None):
        """The game after a turn for each of ``draws``, the Map {2} in its
        hand, the Isle nearest to the library's bottom and then the Hill."""
        deck = engine.ManaDeck(
            "probe-deck", "WUG", "{9}", rocks={}, lands={**self.LANDS, **(more or {})},
            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT, "Map": {"type_line": "Sorcery", "mana_cost": "{2}", "cmc": 2}}
        order = dealt(["Bait", *([] if more else ["Map"])], draws, ["Isle", "Hill"])
        with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, set(deck.lands))
        for turn in range(1, len(draws) + 1):
            game.play_turn(turn)
        return game

    def test_a_land_out_counts_as_it_is_that_turn(self):
        # T2: two lands out. The Gate of T1 beside the Bog makes {C}: {U} and
        # {G} are not there, and the Isle, {U}, is found, the later name. The
        # Gate that came out this turn, or beside the Mire, makes {U}: the
        # Hill. By a search, and on T3 by a fetch land, the Road.
        for lands, search, fetch in ((["Gate", "Bog"], "Isle", "Isle"), (["Bog", "Gate"], "Hill", "Isle"),
                                     (["Gate", "Mire"], "Hill", "Hill")):
            with self.subTest("a search", lands=lands):
                self.assertEqual(self.played(lands).lands, [*lands, search])
            with self.subTest("a fetch land", lands=lands):
                road = {"Road": engine.Fetch("Meadow")}
                self.assertEqual(self.played([*lands, "Road"], road).lands, [*lands, fetch])

    def test_the_face_of_a_land_is_chosen_beside_it_as_it_is(self):
        # T3 the Path, {U} or {G}, by the colour no land out makes: {U}, the
        # front, where the Gate makes {C}; {G} where a Fen lets it make {U}.
        # (T3's mana, and what may be {U} and {G}.)
        path = {"Path": engine.Land("U", back="G")}
        for lands, want in ((["Gate", "Bog"], (3, 1, 0)), (["Gate", "Mire"], (3, 1, 1))):
            with self.subTest(lands=lands):
                pool = self.played([*lands, "Path"], path).points[0].pools[0]
                counted = [sum(1 for mana in pool if mana & engine.BIT[colour]) for colour in "UG"]
                self.assertEqual((len(pool), *counted), want)


class LandAuraTests(unittest.TestCase):
    """An Aura that adds mana to a land (LandAura), where perpetual-bloom's
    Utopia Sprawl (its games: UtopiaSprawlTests in
    tests/test_mana_simulation_perpetual_bloom.py) shows less: two copies, two
    mana, a type that a land out grants, and the counts of creatures and
    colours out. Made up: the Vine {G}, blue, adds {W}{G} to a Thicket or a
    Fen; the Wood, {G}, is a Thicket, the Grove, {G}, is neither."""

    def played(self, hand, draws=(), vine=("W G", "Thicket Fen"), more=None):
        """One game's (mana, white, blue, green) of turns 1 to 4."""
        creatures = {"Vine": engine.LandAura(*vine), "Tender": engine.CreatureColours(),
                     **{f"Elder of {kind}": engine.Creature("U", per=kind) for kind in ("Creature", "Aura", "Elf")}}
        deck = engine.ManaDeck(
            "probe-deck", "WUG", "{9}", rocks={}, searches={}, creatures=creatures,
            lands={"Wood": engine.Land("G", types="Thicket"), "Grove": engine.Land("G"),
                   "Quag": engine.Land("C", types="Fen"), **(more or {})})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    **{name: {"type_line": "Creature — Elf", "mana_cost": "{G}", "cmc": 1, "colors": ["G"]}
                       for name in creatures}, "Bait": BAIT,
                    "Vine": {"type_line": "Enchantment — Aura", "mana_cost": "{G}", "cmc": 1, "colors": ["U"]}}
        return figures(made_up_game(deck, dealt([*hand, "Bait"], draws), metadata), [1, 2, 3, 4], "WUG")

    def test_each_copy_adds_all_its_mana_from_the_next_turn(self):
        # T1 the Wood pays a Vine. T2 {G}, {W}{G}: 3, which pay the other
        # Vine. T3 and T4: 5.
        self.assertEqual(self.played(["Wood", "Vine", "Vine"]),
                         [(1, 0, 0, 1), (3, 1, 0, 2), (5, 2, 0, 3), (5, 2, 0, 3)])

    def test_it_goes_on_a_land_of_any_of_its_types_a_granted_one_too(self):
        # T1 the Grove, T2 another land, and the Vine then or never: T3's mana.
        # The Well makes {G} and gives each land the type Thicket and {G}; it
        # has no type of its own.
        well = {"Well": engine.Land("G", grants=("Thicket", "G"))}
        for second, enchants, mana in (("Grove", "Thicket Fen", 2), ("Wood", "Thicket Fen", 4),
                                       ("Quag", "Thicket Fen", 4), ("Quag", "Thicket", 2), ("Well", "Thicket", 4),
                                       ("Well", "Fen", 2)):
            with self.subTest(second=second, enchants=enchants):
                found = self.played(["Vine"], ["Grove", second], ("W G", enchants), well)
                self.assertEqual([turn[0] for turn in found], [1, 2, mana, mana])

    def test_it_is_no_creature(self):
        # T1 the Wood pays the Vine; T2 {G}{W}{G} pay a creature {G}, which
        # from T3 on makes a {U} for each card out of its kind, or a mana of
        # each colour of the creatures out. The Vine is an Aura, no creature
        # and no Elf, and its blue counts for nothing. (T3's mana and blue.)
        for name, want in (("Elder of Creature", (4, 1)), ("Elder of Elf", (4, 1)), ("Elder of Aura", (4, 1)),
                           ("Tender", (4, 0))):
            with self.subTest(creature=name):
                found = self.played(["Wood", "Vine"], ["Blank", name])
                self.assertEqual((found[2][0], found[2][2]), want)
        # Two Vines and the Elder of Aura, no Aura itself: two {U}.
        self.assertEqual([turn[2] for turn in self.played(["Wood", "Vine", "Vine"], ["Blank", "Elder of Aura"])],
                         [0, 0, 2, 2])


class GrowingCreatureTests(unittest.TestCase):
    """A creature whose mana grows each turn (Creature.grows), where
    perpetual-bloom's Jadzia Dax (its game: test_jadzia_grows in
    tests/test_mana_simulation_perpetual_bloom.py) shows less: two copies, cast
    on different turns, of two mana; and mana that is all of one colour. Made
    up: the Sprout {1}; Crags make {C}."""

    def played(self, hand, draws, sprout, commander="{9}"):
        deck = engine.ManaDeck("probe-deck", "WG", commander, rocks={}, searches={},
                               lands={"Crag": engine.Land("C")}, creatures={"Sprout": sprout})
        metadata = {"Crag": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"}, "Bait": BAIT,
                    "Sprout": {"type_line": "Creature — Plant", "mana_cost": "{1}", "cmc": 1}}
        return made_up_game(deck, dealt([*hand, "Bait"], draws), metadata)

    def test_each_copy_counts_its_own_turns(self):
        # T1 the Crag pays one Sprout. T2 {C} and its {W}{G}; the second,
        # drawn on T3, is paid then. T3 {C} and 4; T4 {C}, 6 and 2; T5 {C}, 8
        # and 4: (mana, white).
        stats = self.played(["Crag", "Sprout"], ["Blank", "Blank", "Sprout"], engine.Creature("W G", grows=True))
        self.assertEqual(figures(stats, [1, 2, 3, 4, 5], "W"), [(1, 0), (3, 1), (5, 2), (9, 4), (13, 6)])

    def test_its_mana_can_be_all_of_one_colour(self):
        # T1 the Sprout, one more mana each turn, {G} or {W}: {G}{W} is payable
        # on T3 off two of them, and never where they are of one colour;
        # {G}{G} on T3 all the same.
        for one_colour, commander, turns in ((False, "{G}{W}", [3]), (True, "{G}{W}", []), (True, "{G}{G}", [3])):
            with self.subTest(one_colour=one_colour, commander=commander):
                stats = self.played(["Crag", "Sprout"], [], engine.Creature("WG", one_colour=one_colour, grows=True),
                                    commander)
                self.assertEqual((figures(stats, [1, 2, 3, 4], "G"), stats["commander_castable_turn"]),
                                 ([(1, 0), (2, 1), (3, 2), (4, 3)], turns))


class SpentOnTests(unittest.TestCase):
    """Mana that pays for the spells of a kind alone (Creature.spent_on), where
    perpetual-bloom's Somberwald Sage (its games: ManaOfOneColourTests in
    tests/test_mana_simulation_perpetual_bloom.py) shows less: the kind read
    off a card's front half, a commander that is not of it, what is left of it
    after a spell, its place in a payment, and beside another card's of one
    colour, of another kind or restricted by an OnlyFor. Made up: the Sage {1},
    two mana of {W} or {G} for an Elf creature spell; the Druid {1}, two of
    {W} or {G}, both of one colour, for any spell; the Monk {1}, a {W} and a
    {G} for a Cleric; Crags make {C}, Fields {W}, the Nest {C}, or {G} for a
    legendary spell. A turn casts these three, then the rocks, which make {C}
    each."""

    ELF, STONE = "Artifact Creature — Elf", "Artifact"
    CHANGELING = "Changeling (This card is every creature type.)"

    def played(self, hand, draws=(), cards=None, sage="WG WG", one_colour=False, commander="{9}",
               queen=("Legendary Creature — Elf", "")):
        """One game. ``cards``, by name: a rock as (type line, cost), a spell as
        (type line, cost, text)."""
        rocks = {name: engine.Rock(card[1], "C") for name, card in (cards or {}).items() if len(card) == 2}
        deck = engine.ManaDeck(
            "probe-deck", "WG", commander, rocks=rocks, searches={}, commander="Queen",
            creatures={"Sage": engine.Creature(sage, one_colour=one_colour, spent_on="Elf Creature"),
                       "Druid": engine.Creature("WG WG", one_colour=True),
                       "Monk": engine.Creature("W G", spent_on="Cleric")},
            lands={"Crag": engine.Land("C"), "Field": engine.Land("W"),
                   "Nest": engine.Land("C", only_for=engine.OnlyFor("G", "Legendary"))},
            cast_order=("Sage", "Druid", "Monk", *rocks))
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT, "Queen": {"type_line": queen[0], "oracle_text": queen[1]},
                    **{name: {"type_line": "Creature — Human", "mana_cost": "{1}", "cmc": 1}
                       for name in deck.creatures},
                    **{name: {"type_line": line, "mana_cost": cost, "oracle_text": "".join(text)}
                       for name, (line, cost, *text) in (cards or {}).items()}}
        return made_up_game(deck, dealt([*hand, "Bait"], draws), metadata)

    def test_it_pays_for_a_spell_of_its_kind_alone_and_counts_for_every_figure(self):
        # T1 the Crag pays the Sage. T2 {C} and her two: 3 mana, white 2,
        # green 2, whatever the hand holds. A spell of {G}{W}, or of {2}, is
        # castable, and a commander of {G}{W} payable, where it is an Elf
        # creature by its front half, or a creature with changeling; {1} is,
        # off the Crag, for any.
        for line, text, want in (
                ("Creature — Elf Druid", "", 1), ("Creature — Goblin", "", 0), ("Kindred Sorcery — Elf", "", 0),
                ("Creature — Shapeshifter", self.CHANGELING, 1),
                ("Kindred Instant — Shapeshifter", self.CHANGELING, 0),
                ("Creature — Elder Dinosaur // Creature — Elf", "", 0),
                ("Creature — Elf // Planeswalker — Jace", "", 1)):
            for cost, castable in (("{G}{W}", want), ("{2}", want), ("{1}", 1)):
                with self.subTest("a spell", line=line, text=text, cost=cost):
                    stats = self.played(["Crag", "Sage"], ["Blank", "Spell"], {"Spell": (line, cost, text)})
                    self.assertEqual((figures(stats, [1, 2], "WG"), stats["castable_spell_by_turn"][2]),
                                     ([(1, 0, 0), (3, 2, 2)], castable))
            with self.subTest("the commander", line=line, text=text):
                stats = self.played(["Crag", "Sage"], commander="{G}{W}", queen=(f"Legendary {line}", text))
                self.assertEqual(stats["commander_castable_turn"], [2] if want else [])

    def test_what_is_left_of_it_is_for_its_kind_still(self):
        # T1 the Crag pays the Sage. T2 {C} and her two: a Payer and then a
        # Reader. The Payer {1}, a Stone, takes {C} and makes {C}: hers are
        # there for the Reader, an Elf, and not for a Stone. The Payer {G}, an
        # Elf, takes one of hers: the other is for an Elf still, of {W} too, or
        # of {G} alone where hers are of one colour. The Payer {2}, an Elf,
        # takes {C} and one of hers: the other is of either colour. (T3's mana:
        # {C}, her two and a {C} for each of the two cast on T2.)
        elf, stone = self.ELF, self.STONE
        for one_colour, payer, reader, mana in (
                (False, (stone, "{1}"), (elf, "{G}{W}"), 5), (False, (stone, "{1}"), (elf, "{3}"), 5),
                (False, (stone, "{1}"), (stone, "{2}"), 4), (False, (elf, "{G}"), (elf, "{W}"), 5),
                (False, (elf, "{G}"), (stone, "{W}"), 4), (True, (stone, "{1}"), (elf, "{G}{G}"), 5),
                (True, (stone, "{1}"), (elf, "{G}{W}"), 4), (True, (elf, "{G}"), (elf, "{G}"), 5),
                (True, (elf, "{G}"), (elf, "{W}"), 4), (True, (elf, "{G}"), (stone, "{G}"), 4),
                (True, (elf, "{2}"), (elf, "{W}"), 5), (True, (elf, "{2}"), (elf, "{G}"), 5),
                (True, (elf, "{2}"), (stone, "{W}"), 4)):
            with self.subTest(one_colour=one_colour, payer=payer, reader=reader):
                stats = self.played(["Crag", "Sage", "Reader"], ["Blank", "Payer"], {"Payer": payer, "Reader": reader},
                                    one_colour=one_colour)
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], [1, 3, mana])

    def test_its_place_in_a_payment(self):
        # T1 the land pays the Sage, here of {W}{W}; T2 the land and hers. An
        # Elf of {1} takes {C} before hers (then a Stone of {2} finds the
        # Payer's {C} alone) and hers before the Field's {W} (which pays a
        # Stone of {W}); an Elf of {W} takes the Field's before hers.
        for land, payer, reader, mana in (("Crag", "{1}", "{2}", 4), ("Field", "{1}", "{W}", 5),
                                          ("Field", "{W}", "{W}", 4)):
            with self.subTest(land=land, payer=payer, reader=reader):
                stats = self.played([land, "Sage", "Reader"], ["Blank", "Payer"], {
                    "Payer": (self.ELF, payer), "Reader": (self.STONE, reader)}, sage="W W")
                self.assertEqual(stats["mana_by_turn"][3][0], mana)

    def test_beside_mana_for_another_kind(self):
        # T1 the Crag pays the Sage, T2 the Monk; T3 {C}, her two and the
        # Monk's {W}{G}: 5 mana. Of {1}{W}{G} either pays for its own kind; of
        # {2}{W}{G} both do, for a card of the two.
        for line, three, four in (("Creature — Elf", 1, 0), ("Creature — Cleric", 1, 0),
                                  ("Kindred Sorcery — Cleric", 1, 0), ("Kindred Sorcery — Elf", 0, 0),
                                  ("Creature — Elf Cleric", 1, 1)):
            for cost, want in (("{1}{W}{G}", three), ("{2}{W}{G}", four)):
                with self.subTest(line=line, cost=cost):
                    stats = self.played(["Crag", "Sage", "Monk"], ["Blank", "Blank", "Spell"],
                                        {"Spell": (line, cost, "")})
                    self.assertEqual((figures(stats, [3], "WG"), stats["castable_spell_by_turn"][3]),
                                     ([(5, 3, 3)], want))

    def test_beside_mana_of_one_colour_for_any_spell(self):
        # T1 the Crag pays the Sage, T2 the Druid; T3 {C} and two of one colour
        # of each, hers for an Elf creature alone. The commander's turn: hers
        # and the Druid's can be of two colours, and neither of two by itself.
        for cost, elf, goblin in (("{W}{W}{G}{G}", [3], []), ("{G}{G}{G}{G}", [3], []), ("{W}{W}{W}{G}", [], []),
                                  ("{W}{W}", [2], [3]), ("{W}{G}", [3], [])):
            for line, turns in (("Legendary Creature — Elf", elf), ("Legendary Creature — Goblin", goblin)):
                with self.subTest(cost=cost, commander=line):
                    stats = self.played(["Crag", "Sage", "Druid"], commander=cost, one_colour=True, queen=(line, ""))
                    self.assertEqual((figures(stats, [3], "WG"), stats["commander_castable_turn"]),
                                     ([(5, 4, 4)], turns))
        # T3 an Elf of {W}: hers takes a colour before the Druid's does, which
        # then pays a Stone of {G}{G}. T4 the two rocks too: 7.
        stats = self.played(["Crag", "Sage", "Druid", "Reader"], ["Blank", "Blank", "Payer"], {
            "Payer": (self.ELF, "{W}"), "Reader": (self.STONE, "{G}{G}")}, one_colour=True)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (2, 3, 4)], [3, 5, 7])

    def test_beside_mana_restricted_by_an_only_for(self):
        # T1 the Nest pays the Sage; T2 the Nest's {C}, or {G} for a legendary
        # spell, and her two for an Elf creature.
        for line, cost, want in (("Legendary Creature — Elf", "{G}{G}{G}", 1), ("Creature — Elf", "{G}{G}{G}", 0),
                                 ("Creature — Elf", "{1}{G}{G}", 1), ("Legendary Sorcery", "{G}", 1),
                                 ("Legendary Sorcery", "{1}{G}", 0), ("Sorcery", "{G}", 0), ("Sorcery", "{1}", 1)):
            with self.subTest(line=line, cost=cost):
                stats = self.played(["Nest", "Sage"], ["Blank", "Spell"], {"Spell": (line, cost, "")})
                self.assertEqual(stats["castable_spell_by_turn"][2], want)


class BesideTheOtherPartsTests(unittest.TestCase):
    """A land that asks how it stands (EnteredOrLand), an Aura on a land
    (LandAura), a creature whose mana grows (Creature.grows) and mana for a
    kind of spell alone (Creature.spent_on), each beside a land that leaves
    (turns), is never played, gives up others or is given up by a number, or
    makes three mana, a card that adds to a tap (AddsToTaps) and two searches
    in one turn: no deck has two of them that meet. What is refused is in
    DeclarationTests: an Aura on a land that leaves or converts a mana, or
    where one gives up others, and beside a card that adds to a tap, or a land
    that gives up others, a land that asks; beside the card, mana for a kind
    alone. Made up: the lands of a hand, one a turn as named; colours {W} and
    {G}."""

    TYPES = {"Vine": "Enchantment — Aura", "Sprout": "Creature — Plant", "Monk": "Creature — Human",
             "Monument": "Artifact", "Map": "Sorcery", "Chart": "Sorcery"}

    def played(self, hand, lands, bottom=(), queen="Legendary Creature — Elf", **more):
        """The record of one game: the lands of ``hand`` drawn one a turn, its
        other cards held, and then Blanks. The searches and the Monument cost
        {0} and are cast first, the Vine and the creatures {1}, the Queen
        {8}."""
        tables = {"rocks": {}, "searches": {}, "creatures": {}, **more}
        deck = engine.ManaDeck("probe-deck", "WG", "{8}", lands=lands,
                               commander="Queen", cast_order=tuple(name for table in tables.values() for name in table),
                               **tables)
        cost = dict.fromkeys(("Map", "Chart", "Monument"), "{0}")
        metadata = {**{name: {"type_line": "Land"} for name in lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT, "Queen": {"type_line": queen},
                    **{name: {"type_line": line, "mana_cost": cost.get(name, "{1}")}
                       for name, line in self.TYPES.items()}}
        held = [name for name in hand if name not in lands]
        return made_up_game(deck, dealt([*held, "Bait"], [name for name in hand if name in lands], bottom), metadata)

    def test_a_land_that_asks_beside_a_land_of_another_part(self):
        # T1 the Gate, as it enters {W} or {G}; T2 the Fen, a land of the type
        # it asks for: one for two turns, whose {W} on T3 is beside a Gate of
        # {C} again (low: the Gate could be tapped while it is there); one
        # never played, so the Bog on T3, and {C} from T2 on; one of three
        # mana. And the Gate itself beside a Fen that stays: for three turns,
        # on T3, its last, {W} or {G} still; for two, {C} on T2, tapped before
        # the Fen comes.
        meadow = engine.EnteredOrLand("Meadow")
        gate, fen = engine.Land("C", richer=("WG", meadow)), engine.Land("W", types="Meadow")
        bog = engine.Land("W")
        for label, lands, want in (
                ("leaves", {"Gate": gate, "Fen": engine.Land("W", types="Meadow", turns=2)},
                 [(1, 1, 1), (2, 2, 1), (2, 1, 0), (1, 0, 0)]),
                ("is never played", {"Gate": gate, "Fen": engine.NeverPlayed(), "Other": fen, "Bog": bog},
                 [(1, 1, 1), (1, 0, 0), (2, 1, 0), (2, 1, 0)]),
                ("makes three mana", {"Gate": gate, "Fen": engine.Land("W W W", types="Meadow")},
                 [(1, 1, 1), (4, 4, 1), (4, 4, 1), (4, 4, 1)]),
                ("comes as the Gate leaves", {"Gate": engine.Land("C", richer=("WG", meadow), turns=2), "Fen": fen},
                 [(1, 1, 1), (2, 1, 0), (1, 1, 0), (1, 1, 0)]),
                ("stays, the Gate does not", {"Gate": engine.Land("C", richer=("WG", meadow), turns=3), "Fen": fen},
                 [(1, 1, 1), (2, 2, 1), (2, 2, 1), (1, 1, 0)])):
            with self.subTest(fen=label):
                self.assertEqual(figures(self.played(
                    ["Gate", "Fen", *(["Bog"] if "Bog" in lands else [])], lands), [1, 2, 3, 4], "WG"), want)

    def test_each_land_that_asks_found_in_one_turn_has_just_entered(self):
        # T1 the Field {W} and a Gate for each of two searches, each {W} or {G}
        # that turn and {C} on the next.
        lands = {"Field": engine.Land("W"), "Fen": engine.Land("W", types="Marsh"),
                 "Gate": engine.Land("C", types="Meadow", richer=("WG", engine.EnteredOrLand("Marsh")))}
        stats = self.played(["Field", "Map", "Chart"], lands, ["Gate", "Gate"], searches=dict.fromkeys(
            ("Map", "Chart"), engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))))
        self.assertEqual(figures(stats, [1, 2], "WG"), [(3, 3, 2), (3, 1, 0)])

    def test_an_aura_beside_a_land_of_another_part(self):
        # T1 the land pays the Vine, which adds {G} to a Meadow from T2 on: one
        # of three mana, once for its one tap. Beside a Meadow never played, on a Field, no Vine is cast.
        wood = {"Wood": engine.Land("G", types="Meadow")}
        for label, hand, lands, want in (
                ("makes three mana", ["Slab"], {"Slab": engine.Land("W W W", types="Meadow")},
                 [(3, 3, 0), (4, 3, 1)]),
                ("is never played", ["Field", "Pit"], {"Field": engine.Land("W"), "Pit": engine.NeverPlayed(),
                                                       **wood}, [(1, 1, 0), (1, 1, 0)])):
            with self.subTest(land=label):
                stats = self.played([*hand, "Vine"], lands, creatures={"Vine": engine.LandAura("G", "Meadow")})
                self.assertEqual(figures(stats, [1, 2], "WG"), want)

    def test_an_aura_beside_what_the_mana_of_another_land_turns_on(self):
        # T1 the Wood {G} pays the Vine, which adds {W} to it from T2 on. T2
        # the Odd land, {C}, or two of {W} or {G} for a {W}, which the Wood
        # makes besides (and not without the Vine): with its {G}, three. {C}, or
        # {W} or {G}, not for an artifact, which the
        # Vine is not, nor for two Meadows; for a Marsh only as it enters. A
        # land of {W} for each Meadow makes one, and a creature paid on T2 adds
        # its {G} to the same tap of the Wood from T3 on.
        def other(condition):
            return engine.Land("C", richer=("WG", condition))
        vine = {"Vine": engine.LandAura("W", "Meadow")}
        sieve = engine.Land("C", converts=engine.Conversion("{U/W}", "WG WG"))
        for label, odd, creatures, want in (
                ("a mana that pays", sieve, vine, [(1, 0, 1), (3, 2, 3), (3, 2, 3)]),
                ("a mana that pays, and no Vine", sieve, {}, [(1, 0, 1), (2, 0, 1), (2, 0, 1)]),
                ("an artifact", other(engine.NeedsArtifact()), vine, [(1, 0, 1), (3, 1, 1), (3, 1, 1)]),
                ("two lands", other(engine.NeedsLand("Meadow", 2)), vine, [(1, 0, 1), (3, 1, 1), (3, 1, 1)]),
                ("a land, or its own turn", other(engine.EnteredOrLand("Marsh")), vine,
                 [(1, 0, 1), (3, 2, 2), (3, 1, 1)]),
                ("the lands of a type", engine.Land(engine.PerType("W", "Meadow")), vine,
                 [(1, 0, 1), (3, 2, 1), (3, 2, 1)]),
                ("nothing, beside a creature that adds", engine.Land("C"),
                 {**vine, "Monk": engine.AddsToLands("G", "Meadow")}, [(1, 0, 1), (3, 1, 1), (4, 1, 2)])):
            with self.subTest(turns_on=label):
                stats = self.played(["Wood", "Odd", *creatures], {
                    "Wood": engine.Land("G", types="Meadow"), "Odd": odd, "Fen": engine.Land("W", types="Marsh")},
                    creatures=creatures)
                self.assertEqual(figures(stats, [1, 2, 3], "WG"), want)

    def test_an_aura_goes_on_a_land_found_by_a_second_search(self):
        # T1 the Field, the Bog {W}{G} that the Map finds and the Wood that the
        # Chart does, a Marsh: 4 mana, which pay the Vine; T2 its {G} too.
        lands = {"Field": engine.Land("W"), "Wood": engine.Land("G", types="Marsh"),
                 "Bog": engine.Land("W G", types="Meadow")}
        maps = {"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,)),
                "Chart": engine.LandSearch("Marsh", (engine.Goes.BATTLEFIELD,))}
        stats = self.played(["Field", "Map", "Chart", "Vine"], lands, ["Bog", "Wood"], searches=maps,
                            creatures={"Vine": engine.LandAura("G", "Marsh")})
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], [4, 5, 5])

    def test_what_an_aura_or_a_counter_makes_is_no_tap_for_colourless_mana(self):
        # T1 the Crag pays the card, the Monument out. T2 the Crag {C}{C}; the
        # Vine {C}, or the Sprout {C}, on T3 {C}{C}: they are not tapped for it.
        # (The Druid, tapped: one more.)
        for name, card, want in (("Vine", engine.LandAura("C", "Meadow"), [1, 3, 3]),
                                 ("Sprout", engine.Creature("C", grows=True), [1, 3, 4]),
                                 ("Monk", engine.Creature("C"), [1, 4, 4])):
            with self.subTest(card=name):
                stats = self.played(["Crag", "Monument", name], {"Crag": engine.Land("C", types="Meadow")},
                                    rocks={"Monument": engine.AddsToTaps("{0}", "C")}, creatures={name: card})
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], want)

    def test_growing_mana_and_mana_for_a_kind_beside_a_land_of_another_part(self):
        # T1 the Field {W} pays the Sprout, {G} on T2, {G}{G} on T3 and so on;
        # T2 the Monk is paid, {W}{G} from T3 on for Elf spells alone. (Turns 1
        # to 5: mana, white, green.) The Queen, {8}, is payable with the Monk's
        # two where she is an Elf, without them where she is not.
        # leaves: the Odd {C} on T2 and T3, its last. never played: the Bog on
        # T3. gives up: the Lotus takes the Field on T2, {W}{W}{W} from T3 on.
        # as a number: the Field counts as three, so the Hill of T2 goes on T3,
        # the Lotus there from T4 on.
        # is found: two Bogs {C} and both creatures on T1.
        field, lotus = engine.Land("W", types="Meadow"), engine.Land("W W W", engine.Tapped(), gives_up=1)
        for label, hand, lands, want, elf, goblin in (
                ("leaves", ["Odd"], {"Odd": engine.Land("C", turns=2)},
                 [(1, 1, 0), (3, 1, 1), (6, 2, 3), (6, 2, 4), (7, 2, 5)], 6, 8),
                ("is never played", ["Odd", "Bog"], {"Odd": engine.NeverPlayed(), "Bog": engine.Land("C")},
                 [(1, 1, 0), (2, 1, 1), (6, 2, 3), (7, 2, 4), (8, 2, 5)], 5, 7),
                ("gives up another", ["Lotus"], {"Lotus": lotus},
                 [(1, 1, 0), (2, 1, 1), (7, 4, 3), (8, 4, 4), (9, 4, 5)], 4, 6),
                ("is given up as a number", ["Hill", "Lotus"], {
                    "Field": engine.Land("W", types="Meadow", given_up_as=3), "Hill": engine.Land("C"),
                    "Lotus": lotus}, [(1, 1, 0), (3, 1, 1), (6, 2, 3), (9, 5, 4), (10, 5, 5)], 4, 5),
                ("makes three mana", ["Odd"], {"Odd": engine.Land("C C C")},
                 [(1, 1, 0), (5, 1, 1), (8, 2, 3), (9, 2, 4), (10, 2, 5)], 3, 5),
                ("is found, two in one turn", ["Map", "Chart"], {"Bog": engine.Land("C", types="Marsh")},
                 [(3, 1, 0), (6, 2, 2), (7, 2, 3), (8, 2, 4), (9, 2, 5)], 4, 6)):
            for kind, turn in (("Elf", elf), ("Goblin", goblin)):
                with self.subTest(land=label, queen=kind):
                    stats = self.played(
                        ["Field", *hand, "Sprout", "Monk"], {"Field": field, **lands}, ["Bog"] * 2 * ("Map" in hand),
                        f"Legendary Creature — {kind}", searches={
                            name: engine.LandSearch("Marsh", (engine.Goes.BATTLEFIELD,))
                            for name in ("Map", "Chart") if name in hand},
                        creatures={"Sprout": engine.Creature("G", grows=True),
                                   "Monk": engine.Creature("W G", spent_on="Elf")})
                    self.assertEqual((figures(stats, [1, 2, 3, 4, 5], "WG"), stats["commander_castable_turn"]),
                                     (want, [turn]))


class TwoFacesTests(unittest.TestCase):
    """A land played as one of two faces (Land.back), where chain-ignition's,
    eternal-agony's and eternal-harvest's (their games: PathwayTests in
    tests/test_mana_simulation_chain_ignition.py, PathwayTests and
    PathwayFaceTests in _eternal_agony.py, PathwayFaceTests in
    _eternal_harvest.py) show less: faces of other mana than one colour each,
    a creature that adds another colour, a face of {C} beside a land that
    copies, a land of colours that count for no place in the hand, a second
    copy."""

    LANDS = {"Field": engine.Land("W"), "Lake": engine.Land("U")}

    def test_the_face_makes_the_more_colours_no_land_out_makes(self):
        # The Gate comes after the lands named; its turn's (mana, white, blue,
        # green). Of {W/U} // {G}: two new colours against one; beside {W},
        # one each, the front; beside {W} and {U}, none against one. {C} is no
        # colour.
        for front, back, out, want in (
                ("C", "W", [], (1, 1, 0, 0)), ("C", "W", ["Field"], (2, 1, 0, 0)),
                ("WU", "G", [], (1, 1, 1, 0)), ("WU", "G", ["Field"], (2, 2, 1, 0)),
                ("WU", "G", ["Field", "Lake"], (3, 1, 1, 1)), ("W", "UG", [], (1, 0, 1, 1)),
                ("W", "UG", ["Lake"], (2, 1, 1, 0))):
            with self.subTest(front=front, back=back, out=out):
                deck = engine.ManaDeck("probe-deck", "WUG", "{G}", rocks={}, searches={},
                                       lands={**self.LANDS, "Gate": engine.Land(front, back=back)})
                metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"}}
                stats = made_up_game(deck, dealt(out, ["Blank"] * len(out) + ["Gate"]), metadata)
                self.assertEqual(figures(stats, [len(out) + 1], "WUG"), [want])

    def test_a_land_placed_as_colourless_makes_no_colour_in_the_hand(self):
        # T1 the Gate, {W} // {U}: with a Field, {W}, in the hand its back;
        # with the Core, whose {W} counts for no place, its front.
        core = engine.Land("W", only_for=engine.OnlyFor("WG", "Elf"), placed_as_colourless=True)
        deck = engine.ManaDeck("probe-deck", "WUG", "{9}", commander="Queen", rocks={}, searches={},
                               lands={**self.LANDS, "Gate": engine.Land("W", back="U"), "Core": core})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Queen": {"type_line": "Creature"}}
        for held, want in (("Field", (1, 0, 1, 0)), ("Core", (1, 1, 0, 0))):
            with self.subTest(held=held):
                self.assertEqual(figures(made_up_game(deck, dealt(["Gate", held]), metadata), [1], "WUG"), [want])

    def test_the_colours_counted_are_those_the_lands_out_make_themselves(self):
        # The Grove makes {G}: the back of {G} // {W}. The Dryad {W}, out from T1, adds a {U} to the Field, which is
        # no colour the Field makes: a tie, the front of {U} // {G}.
        creature = {"Dryad": engine.AddsToLands("U", "Meadow")}
        for front, back, hand, want in (("G", "W", ["Grove"], (2, 1, 0, 1)),
                                        ("U", "G", ["Field", "Dryad"], (3, 1, 2, 0))):
            with self.subTest(front=front, back=back):
                deck = engine.ManaDeck(
                    "probe-deck", "WUG", "{G}{G}{G}{G}", rocks={}, searches={},
                    creatures=creature,
                    lands={"Field": engine.Land("W", types="Meadow"), "Gate": engine.Land(front, back=back),
                           "Grove": engine.Land("G")})
                metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                            "Bait": BAIT, "Dryad": {"type_line": "Creature", "mana_cost": "{W}", "cmc": 1}}
                order = dealt([*hand, "Bait"], ["Blank", "Gate"])
                self.assertEqual(figures(made_up_game(deck, order, metadata), [2], "WUG"), [want])

    def test_the_face_that_is_not_out_is_no_kind_of_mana_for_a_land_that_copies(self):
        # The Gate, {C} // {W}: T1 its back, {W}. T2 the Mirror would make
        # {W} alone, as the Plot does, the later name. (With the {C} of the
        # other face it would be of two kinds, before the Plot.) Beside the
        # Field the Gate is its front: the Mirror's {W} and {C} on T3.
        deck = engine.ManaDeck("probe-deck", "WU", "{9}", rocks={}, searches={}, lands={
            "Gate": engine.Land("C", back="W"), "Mirror": engine.Land(engine.Copies()), "Field": engine.Land("W"),
            "Plot": engine.Land("W")})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT}
        for hand, draws, want in ((["Gate", "Mirror", "Plot"], [], ["Gate", "Plot", "Mirror"]),
                                  (["Field", "Mirror"], ["Gate", "Plot"], ["Field", "Gate", "Mirror", "Plot"])):
            with self.subTest(hand=hand):
                order = dealt([*hand, "Bait"], ["Blank", *draws])
                with patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    game = engine.ManaEngine(deck).commander_mulligan(list(order), metadata, set(deck.lands))
                for turn in range(1, 6):
                    game.play_turn(turn)
                self.assertEqual(game.lands, want)

    def test_two_copies_stop_the_run_before_the_first_shuffle(self):
        # Two of them out could each be another face; the engine reads one. No
        # legal deck holds two. Through both functions that deal a game;
        # stopped before it, no game shows this.
        deck = engine.ManaDeck("probe-deck", "WUG", "{G}", rocks={}, searches={},
                               lands={**self.LANDS, "Gate": engine.Land("W", back="G")})
        sim, decklist = engine.ManaEngine(deck), ["Field"] * 9 + ["Gate", "Gate"]
        metadata = {name: {"type_line": "Land"} for name in deck.lands}
        for label, deal in (("a run", lambda: sim.run_simulation(decklist, metadata, 1)),
                            ("an opening hand", lambda: sim.commander_mulligan(decklist, metadata, {"Field"}))):
            with self.subTest(label), patch.object(engine.random, "shuffle") as shuffle:
                with self.assertRaisesRegex(ValueError, "^mana_simulation_probe_deck: Gate is in the decklist 2 times"):
                    deal()
                self.assertFalse(shuffle.called)


class TwoManaLandTests(unittest.TestCase):
    """A land that makes two mana (Land.makes, "G U"), where
    exponential-growth's Simic Growth Chamber (its games:
    SimicGrowthChamberTests in tests/test_mana_simulation_exponential_growth.py)
    shows less: two mana of one colour, which are that colour and no other, or
    of none, and a land that copies beside it."""

    def played(self, lands, order):
        deck = engine.ManaDeck("probe-deck", "WG", "{G}{G}{G}{G}{G}{G}", rocks={},
                               searches={}, lands=lands)
        metadata = {**{name: {"type_line": "Land"} for name in lands}, "Blank": {"type_line": "Sorcery"}}
        return made_up_game(deck, order, metadata)

    def test_two_mana_of_one_colour_are_that_colour_for_a_fetch_land(self):
        # T1 the Field ({W}). T2 the Road, for a Meadow: no land out makes {G},
        # which the Grove makes twice, or beside a {C}: 3 mana, two of it {G},
        # or one, and not the Plot's {W}, the later name. T3 the Wood: 4.
        for makes, green in (("G G", 2), ("C G", 1), ("G C", 1)):
            with self.subTest(makes=makes):
                stats = self.played({
                    "Field": engine.Land("W"), "Wood": engine.Land("G"),
                    "Plot": engine.Land("W", types="Meadow"), "Grove": engine.Land(makes, types="Meadow"),
                    "Road": engine.Fetch("Meadow")},
                    dealt(["Field"], ["Blank", "Road", "Wood"], bottom=["Plot", "Grove"]))
                self.assertEqual(figures(stats, [1, 2, 3], "WG"), [(1, 1, 0), (3, 1, green), (4, 1, green + 1)])

    def test_two_mana_of_one_colour_are_one_colour_in_the_land_drop(self):
        # The Delta's two colours go before the Grove's one, and
        # the Grove before the Slab, which makes none, though its name is the
        # later.
        stats = self.played({"Delta": engine.Land("WG"), "Grove": engine.Land("G G"),
                             "Slab": engine.Land("C C")}, dealt(["Grove", "Slab", "Delta"]))
        self.assertEqual(figures(stats, [1, 2, 3], "WG"), [(1, 1, 1), (3, 1, 3), (5, 1, 3)])

    def test_a_land_that_copies_makes_one_mana_of_what_it_could_produce(self):
        # T1 the land of two mana, T2 the Mirror, nothing alone: one mana of either
        # colour beside {W}{G}, {G} beside {G}{G} or {G}{C}, {C} beside {C}{C}.
        for makes, want in (("W G", (3, 2, 2)), ("G G", (3, 0, 3)), ("G C", (3, 0, 2)), ("C C", (3, 0, 0))):
            with self.subTest(makes=makes):
                stats = self.played({"Garth": engine.Land(makes), "Mirror": engine.Land(engine.Copies())},
                                    dealt(["Garth", "Mirror"]))
                self.assertEqual(figures(stats, [2], "WG"), [want])

    def test_a_fetch_land_takes_no_mana(self):
        # It has no such field, so it is refused before a deck declares it.
        with self.assertRaisesRegex(TypeError, "unexpected keyword argument 'makes'"):
            engine.Fetch("Meadow", makes="W G")


class LandsGivenUpTests(unittest.TestCase):
    """A land that gives up others (Land.gives_up), where the-white-forge's
    Lotus Field (its games: LotusFieldTests in
    tests/test_mana_simulation_the_white_forge.py) shows less: beside a land
    that leaves by itself or is never played, with a rule of its own that counts
    lands, beside a creature that adds to a land's mana, and which land goes
    where a number of mana is declared below what it makes. Made up: lands of
    {W} or {G}, one a turn as named; the Lotus last, {W}{W}{W}."""

    def played(self, hand, lands, creatures=None, draws=()):
        """One game's (mana, white, green) of turns 1 to 5: the lands of
        ``hand`` drawn one a turn, its other cards held, then ``draws``."""
        deck = engine.ManaDeck("probe-deck", "WG", "{9}", rocks={}, searches={}, lands={
            "Field": engine.Land("W", types="Meadow"), "Hill": engine.Land("G"), **lands},
                               creatures=creatures or {})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Ghast": {"type_line": "Creature — Spirit", "mana_cost": "{1}", "cmc": 1}, "Bait": BAIT}
        lands = [name for name in hand if name in deck.lands]
        held = [name for name in hand if name not in deck.lands]
        return figures(made_up_game(deck, dealt([*held, "Bait"], [*lands, *draws]), metadata), range(1, 6), "WG")

    def test_a_land_that_leaves_counts_its_turns_past_another_given_up(self):
        # T1 the Field, T2 the Saga {C}, for three turns. T3 the Lotus: the
        # Field goes, its {W} beside the Saga's {C}: 2. T4 the Saga's last, and
        # {W}{W}{W}: 4. T5: 3. (By the Field's turn: gone on T3.)
        self.assertEqual(self.played(["Field", "Saga", "Lotus"], {
            "Saga": engine.Land("C", turns=3), "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=1)}),
            [(1, 1, 0), (2, 1, 0), (2, 1, 0), (4, 3, 0), (3, 3, 0)])

    def test_a_land_that_leaves_is_not_there_to_give_up(self):
        # T1 the Saga {C}, for three turns, T2 the Field. T3 the Saga is tapped
        # and gone, and one land is out, too few for the Lotus: {C}{W}. T4 the
        # Hill; T5 the Lotus takes both, {W}{G}. (By the lands of T2: played on
        # T3.)
        self.assertEqual(self.played(["Saga", "Field", "Lotus"], {
            "Saga": engine.Land("C", turns=3), "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=2)},
            draws=["Hill"]),
            [(1, 0, 0), (2, 1, 0), (2, 1, 0), (2, 1, 1), (2, 1, 1)])

    def test_a_land_that_gives_up_others_leaves_too(self):
        # T1 and T2 a Field each. T3 the Lotus, for two turns, takes one:
        # {W}{W}. T4, its last, {W}{W}{W} beside the other: 4. T5 that alone.
        self.assertEqual(self.played(["Field", "Field", "Lotus"], {
            "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=1, turns=2)}),
            [(1, 1, 0), (2, 2, 0), (2, 2, 0), (4, 4, 0), (1, 1, 0)])

    def test_the_types_of_a_land_given_up_go_with_it(self):
        # The Strand is a Meadow. T1 it pays the Ghast {1}: {G} more for
        # each Meadow tapped. T2 the Hill, which counts as two mana: 3. T3 the
        # Lotus takes the Strand, {W}{G}, beside the Hill's {G}. T4 the Snarl,
        # untapped where a Meadow is out, is tapped: the Hill's {G} and the
        # Lotus's {W}{W}{W}, 4. T5: 5.
        lands = {"Strand": engine.Land("W", types="Meadow"),
                 "Snarl": engine.Land("G", engine.NeedsLand("Meadow")),
                 "Hill": engine.Land("G", given_up_as=2),
                 "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=1)}
        self.assertEqual(self.played(["Strand", "Hill", "Lotus", "Ghast"], lands,
                                     {"Ghast": engine.AddsToLands("G", "Meadow")}, ["Snarl"]),
                         [(1, 1, 0), (3, 1, 2), (3, 1, 2), (4, 3, 1), (5, 3, 2)])

    def test_a_land_never_played_is_none_to_give_up(self):
        # The Pit stays in the hand, so one land is out when the Lotus asks for
        # two: it stays there too.
        self.assertEqual(self.played(["Field", "Pit", "Lotus"], {
            "Pit": engine.NeverPlayed(), "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=2)}),
            [(1, 1, 0)] * 5)

    def test_how_it_enters_is_read_before_the_lands_go(self):
        # T3: two other lands are out as the Lotus enters, so it is untapped;
        # then both go, {W}{W} beside {W}{W}{W}: 5. (Read after: tapped, 2.)
        self.assertEqual(self.played(["Field", "Field", "Lotus"], {
            "Lotus": engine.Land("W W W", engine.NeedsOtherLands(2), gives_up=2)}),
            [(1, 1, 0), (2, 2, 0), (5, 5, 0), (3, 3, 0), (3, 3, 0)])

    def test_what_a_creature_adds_is_there_for_a_land_given_up(self):
        # T1 the Field pays the Ghast {1}: {G} more for each Meadow tapped. T2
        # two Fields: 4. T3 the Lotus: one Field given up and one out, {W}{G}
        # each: 4. T4 the Field's two and {W}{W}{W}: 5.
        self.assertEqual(self.played(["Field", "Field", "Lotus", "Ghast"], {
            "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=1)}, {
                "Ghast": engine.AddsToLands("G", "Meadow")}),
            [(1, 1, 0), (4, 2, 2), (4, 2, 2), (5, 4, 1), (5, 4, 1)])

    def test_the_land_of_the_least_mana_goes_unless_a_number_is_declared(self):
        # T1 the Garth {W}{W}, T2 the Hill {G}. T3 the Lotus: the Hill goes, or
        # the Garth counted as one mana, whose name is the first; 3 mana either
        # way. T4: the Garth's two, or the Hill's one, and {W}{W}{W}.
        for number, last in ((None, (5, 5, 0)), (1, (4, 3, 1))):
            with self.subTest(given_up_as=number):
                self.assertEqual(self.played(["Garth", "Hill", "Lotus"], {
                    "Garth": engine.Land("W W", given_up_as=number),
                    "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=1)}),
                    [(2, 2, 0), (3, 2, 1), (3, 2, 1), last, last])


class AddsToTapsTests(unittest.TestCase):
    """A card that adds {C} to each tap for {C} (AddsToTaps), where
    the-white-forge's Forsaken Monument (its games: ForsakenMonumentTests in
    tests/test_mana_simulation_the_white_forge.py) shows less: a land of two
    {C}, two such cards, and a card that comes out after it on its turn: a rock,
    one used up, a creature, a land a search finds, a deployed card; and beside a
    creature that adds to a land's mana. Made up: the Slab makes {C}{C}, the
    Monument and the Relic cost {1}, the others {0}."""

    DECK = engine.ManaDeck(
        "probe-deck", "W", "{9}",
        lands={"Slab": engine.Land("C C"), "Field": engine.Land("W"),
               "Waste": engine.Land("C", types="Marsh")},
        rocks={"Monument": engine.AddsToTaps("{1}", "C"), "Ring": engine.Rock("{0}", "C"),
               "Gem": engine.Rock("{0}", "W"), "Petal": engine.Rock("{0}", "C", once=True),
               "Obelisk": engine.AddsToTaps("{0}", "C")},
        searches={"Map": engine.LandSearch("Marsh", (engine.Goes.BATTLEFIELD,))},
        creatures={"Druid": engine.Creature("C"), "Ghast": engine.AddsToLands("W", "Marsh")}, deploys="Elf",
        deployed_mana={"Relic": "C"})
    METADATA = {**{name: {"type_line": "Land"} for name in DECK.lands}, "Blank": {"type_line": "Sorcery"},
                **{name: {"type_line": types, "mana_cost": cost, "cmc": int(cost[1])} for name, types, cost in (
                    ("Monument", "Artifact", "{1}"), ("Ring", "Artifact", "{0}"), ("Gem", "Artifact", "{0}"),
                    ("Petal", "Artifact", "{0}"), ("Obelisk", "Artifact", "{0}"), ("Map", "Sorcery", "{0}"),
                    ("Druid", "Creature — Druid", "{0}"), ("Ghast", "Creature — Spirit", "{0}"),
                    ("Relic", "Kindred Artifact — Elf", "{1}"))}}

    def test_each_tap_for_colourless_mana_makes_one_more(self):
        # T1 the Slab pays the Monument and one {C} is left, to which nothing
        # is added: 2, unless the third card makes more: {C}{C} for a rock, one
        # used up and a land found, {W} for the Gem (the Field is drawn on T2).
        # T2 the Slab makes three, one more for its one tap; beside it two of
        # the third card but the Petal, gone; {W} of the Gem or the Field; and
        # with the Obelisk the Slab makes four.
        for third, mana in (("Blank", [2, 3]), ("Ring", [3, 5]), ("Petal", [3, 3]), ("Map", [3, 5]),
                            ("Druid", [2, 5]), ("Gem", [2, 4]), ("Field", [2, 4]), ("Obelisk", [2, 4])):
            with self.subTest(third=third):
                more = {"hand": ["Slab", "Monument"], "draws": ["Blank", third] if third == "Field" else [third]}
                stats = made_up_game(self.DECK, dealt(**more, bottom=["Waste"]), self.METADATA)
                self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2)], mana)

    def test_a_land_that_another_card_adds_to_makes_one_more_too(self):
        # T1 the Waste pays the Monument; the Ghast, for each Marsh tapped {W}
        # more. T2 the Waste {C}{C}{W}, the Slab {C}{C}{C}: 6.
        stats = made_up_game(self.DECK, dealt(["Waste", "Slab", "Monument", "Ghast"]), self.METADATA)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2)], [1, 6])

    def test_a_deployed_card_makes_one_more_at_once(self):
        # T2, the Relic drawn: the Slab's three pay {1}, and {C}{C} beside the
        # two left: 4. T3: 5.
        stats = made_up_game(self.DECK, dealt(["Slab", "Monument"], ["Blank", "Relic"]), self.METADATA)
        self.assertEqual([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)], [2, 4, 5])


class PerTypeTests(unittest.TestCase):
    """A land that makes a mana for each land of a type (PerType), where
    eternal-agony's Cabal Coffers (its games: CabalCoffersTests in
    tests/test_mana_simulation_eternal_agony.py) shows less: one of the type
    itself, several types, none less, mana of two colours or of none, a place
    in the land drop and in a fetch land's choice by the mana it makes then."""

    LANDS = {"Field": engine.Land("W", types="Meadow"), "Bog": engine.Land("W", types="Marsh"),
             "Grove": engine.Land(engine.PerType("G", "Meadow"), types="Meadow"),
             "Glade": engine.Land(engine.PerType("G", "Meadow")),
             "Shrine": engine.Land(engine.PerType("WG", "Meadow")),
             "Den": engine.Land(engine.PerType("C", "Meadow Marsh", less=1))}

    def played(self, order, searches=()):
        deck = engine.ManaDeck("probe-deck", "WG", "{G}{G}{G}{G}{G}{G}", rocks={},
                               lands=self.LANDS, searches={name: engine.LandSearch(
                                   "Meadow", (engine.Goes.BATTLEFIELD,)) for name in searches})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Map": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1}, "Bait": BAIT}
        return made_up_game(deck, order, metadata)

    def test_it_makes_one_mana_for_each_land_of_the_types_out(self):
        # One land drawn a turn; the last turn's (mana, white, green). The
        # Grove counts itself, a Meadow; the Den counts Meadows and Marshes
        # less one, and never makes less than nothing.
        for lands, want in ((["Grove"], (1, 0, 1)), (["Field", "Grove"], (3, 1, 2)), (["Grove", "Grove"], (4, 0, 4)),
                            (["Bog", "Glade"], (1, 1, 0)), (["Field", "Shrine"], (2, 2, 1)),
                            (["Field", "Field", "Shrine"], (4, 4, 2)), (["Den"], (0, 0, 0)),
                            (["Field", "Den"], (1, 1, 0)), (["Field", "Field", "Den"], (3, 2, 0)),
                            (["Field", "Bog", "Den"], (3, 2, 0)), (["Bog", "Bog", "Bog", "Den"], (5, 3, 0))):
            with self.subTest(lands=lands):
                self.assertEqual(figures(self.played(dealt([], lands)), [len(lands)], "WG"), [want])

    def test_a_land_that_comes_out_later_in_the_turn_is_counted_from_the_next(self):
        # T1 the Glade, beside no Meadow. T2 the Field, drawn: {W} and one {G}.
        # The {W} pays the Map {1}, for a second Field, untapped: {G} and its
        # {W}, 2 again. T3 (no land): {W}{W}{G}{G}.
        stats = self.played(dealt(["Glade", "Map", "Bait"], ["Blank", "Field"], ["Field"]), ["Map"])
        self.assertEqual(figures(stats, [1, 2, 3], "WG"), [(0, 0, 0), (2, 1, 1), (4, 2, 2)])

    def black_red(self, order):
        """A deck of black and red whose Pit makes {B} for each Swamp less two,
        with a fetch land."""
        deck = engine.ManaDeck(
            "probe-deck", "BR", "{R}{R}{R}{R}{R}{R}", rocks={}, searches={},
            lands={"Swamp": engine.Land("B", types="Swamp"), "Hill": engine.Land("R", types="Mountain"),
                   "Twin": engine.Land("BR"), "Pit": engine.Land(engine.PerType("B", "Swamp", less=2)),
                   "Road": engine.Fetch("Swamp Mountain")})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"}}
        return made_up_game(deck, order, metadata)

    def test_several_mana_of_one_colour_are_that_colour_for_a_fetch_land(self):
        # T1 to T4 the Swamps, T5 the Pit, {B}{B}: 6. T6 the Road, drawn: the
        # lands out make {B} alone, so the Hill, {R}, not the Swamp, the later
        # name: 7, one of it red.
        stats = self.black_red(dealt(["Swamp"] * 4 + ["Pit"], ["Blank"] * 5 + ["Road"], ["Swamp", "Hill"]))
        self.assertEqual(figures(stats, [5, 6], "BR"), [(6, 6, 0), (7, 6, 1)])

    def test_several_mana_of_one_colour_are_that_colour_in_the_land_drop(self):
        # T1 to T5 the Swamps, T6 the Hill. T7 the Twin, whose two colours go
        # before the Pit's {B}{B}{B}, one: 7. T8 the Pit: 10. The last three
        # are drawn: five lands in the opening hand.
        stats = self.black_red(dealt(["Swamp"] * 5, ["Blank"] * 4 + ["Pit", "Hill", "Twin"]))
        self.assertEqual(figures(stats, [5, 6, 7, 8], "BR"), [(5, 5, 0), (6, 5, 1), (7, 6, 2), (10, 9, 2)])


class SignetTests(unittest.TestCase):
    """A Signet ("{1}, {T}: Add {G}{U}.": Conversion) on the turn it is cast and
    later, where eternal-agony's (its games: SpendableManaTests and
    RakdosSignetTests in tests/test_mana_simulation_eternal_agony.py) shows
    less: beside a colour that is neither of its two. Made up: the Seal {0},
    {U}{G}, so that every land out is left when it is paid for, and a spell that
    asks both colours."""

    def test_one_mana_left_becomes_one_of_each_colour(self):
        # The lands out, then the Seal drawn: that turn and the next, with no
        # land: (mana, white, blue, green), and whether the spell is castable.
        # Nothing to pay with: nothing. {W}, {U} and {U/G} alone pay: {U}{G}.
        # {W}{U}: the {W} pays, {U}{U}{G}, or the {U}. {U}{G}: either pays, for
        # {U}{U}{G} or {U}{G}{G}. {C} or {W} beside them pays: {U}{U}{G}{G}.
        for lands, spell, turns, castable in (
                ([], "{U}", [(0, 0, 0, 0), (0, 0, 0, 0)], [0, 0]),
                (["Field"], "{U}{G}", [(2, 1, 1, 1), (2, 1, 1, 1)], [1, 1]),
                (["Lake"], "{U}{G}", [(2, 0, 1, 1), (2, 0, 1, 1)], [1, 1]),
                (["Delta"], "{U}{G}", [(2, 0, 1, 1), (2, 0, 1, 1)], [1, 1]),
                (["Field", "Lake"], "{U}{U}{G}", [(3, 1, 2, 1), (3, 1, 2, 1)], [1, 1]),
                (["Lake", "Wood"], "{U}{U}{G}", [(3, 0, 2, 2), (3, 0, 2, 2)], [1, 1]),
                (["Lake", "Wood"], "{U}{G}{G}", [(3, 0, 2, 2), (3, 0, 2, 2)], [1, 1]),
                (["Lake", "Wood"], "{U}{U}{G}{G}", [(3, 0, 2, 2), (3, 0, 2, 2)], [0, 0]),
                (["Crag", "Lake", "Wood"], "{U}{U}{G}{G}", [(4, 0, 2, 2), (4, 0, 2, 2)], [1, 1]),
                (["Field", "Lake", "Wood"], "{U}{U}{G}{G}", [(4, 1, 2, 2), (4, 1, 2, 2)], [1, 1])):
            with self.subTest(lands=lands, spell=spell):
                deck = engine.ManaDeck(
                    "probe-deck", "WUG", "{W}{W}{W}{W}{W}", searches={},
                    lands={"Field": engine.Land("W"), "Lake": engine.Land("U"), "Wood": engine.Land("G"),
                           "Crag": engine.Land("C"), "Delta": engine.Land("UG")},
                    rocks={"Seal": engine.Rock("{0}", "", converts=engine.Conversion("{1}", "G U"))})
                metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                            "Seal": {"type_line": "Artifact", "mana_cost": "{0}"},
                            "Spell": {"type_line": "Sorcery", "mana_cost": spell, "cmc": 4},
                            "Bait": BAIT}
                last = max(len(lands), 1)
                order = dealt([*lands, "Spell", "Bait"], ["Blank"] * (last - 1) + ["Seal"])
                stats = made_up_game(deck, order, metadata)
                self.assertEqual((figures(stats, [last, last + 1], "WUG"),
                                  [stats["castable_spell_by_turn"][turn] for turn in (last, last + 1)]),
                                 (turns, castable))


class ConversionTests(unittest.TestCase):
    """Mana that takes mana (Conversion): what no deck's game shows. A creature
    that adds to the tap of such a land, with no other mana of its colour out
    (in eternal-agony Urborg, which makes Graven Cairns a Swamp for Crypt Ghast,
    makes {B} itself); two mana cards paid for in turn, each by a colour that
    one of two lands would have to keep, or the first by two symbols; a commander
    of two hybrid symbols that is cast; a land that a search puts out as the
    first mana that pays for the ability; and mana of one colour that pays for
    an ability of {1}, or that may be of a colour the ability does not take.
    Made up: the Sieve, {C} or {U/R} for two of {U} or {R}; the Ridge, {1} for
    {B}{R}. ``played``: by turn (mana, blue, black, red), and whether a
    commander of the cost given is payable then."""

    LANDS = {"Sieve": engine.Land("C", converts=engine.Conversion("{U/R}", "UR UR")),
             "Ridge": engine.Land("", converts=engine.Conversion("{1}", "B R")),
             "Peak": engine.Land("R"), "Isle": engine.Land("U"), "Crag": engine.Land("C"),
             "Shore": engine.Land("UB"), "Dock": engine.Land("UR")}

    def played(self, hand, draws=(), bottom=(), turns=(1,), commander="{9}", **more):
        deck = engine.ManaDeck("probe-deck", "UBR", commander, lands={**self.LANDS, **more.pop("lands", {})},
                               **{"rocks": {}, "searches": {}, "commander": "Queen",
                                  "figures": {"payable": engine.Figure.COMMANDER_NOW}, **more})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Bait": BAIT, "Queen": {"type_line": "Legendary Creature — Goblin"},
                    **{name: {"type_line": "Artifact", "mana_cost": rock.cost, "cmc": 1}
                       for name, rock in deck.rocks.items()},
                    **{name: {"type_line": "Creature — Cleric", "mana_cost": "{0}", "cmc": 1}
                       for name in deck.creatures},
                    **{name: {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1} for name in deck.searches}}
        stats = made_up_game(deck, dealt([*hand, "Bait"], draws, bottom), metadata)
        return figures(stats, turns, "UBR"), [stats["payable"][turn] for turn in turns]

    def test_what_a_creature_adds_to_the_tap_does_not_pay_for_that_tap(self):
        # The Ghoul adds {R} when a Hill is tapped for mana, here the Sieve. T2
        # the Sieve alone: {C} and that {R}, which comes with the tap. (Paid
        # with it, two of {U} or {R}.) T2 beside a Peak, whose {R} pays: two of
        # {U} or {R} and the added {R}. (The Ghoul is refused beside the Ridge,
        # which makes nothing by itself: here a plain land.)
        more = {"creatures": {"Ghoul": engine.AddsToLands("R", "Hill")}, "lands": {
            "Ridge": engine.Land("B"),
            "Sieve": engine.Land("C", types="Hill", converts=engine.Conversion("{U/R}", "UR UR"))}}
        self.assertEqual(self.played(["Sieve", "Ghoul"], turns=(2,), commander="{U}", **more), ([(2, 0, 0, 1)], [0]))
        self.assertEqual(self.played(["Peak", "Sieve", "Ghoul"], turns=(2,), commander="{U}{U}{R}", **more),
                         ([(3, 2, 0, 3)], [1]))

    def test_both_mana_of_a_use_pay_for_a_card_of_two_symbols(self):
        # T3: Peak, Crag and Sieve. The Stone {U}{U}, which makes {B} once paid
        # for: the Peak pays the Sieve for them, and the Crag's {C} is left.
        # (Each cost takes the Stone's {B}, so it is not payable before. A
        # Stone of {1}{U}: LandTests in
        # tests/test_mana_simulation_eternal_harvest.py.)
        for cost, payable in (("{1}{B}", 1), ("{R}{B}", 0)):
            with self.subTest(commander=cost):
                self.assertEqual(self.played(["Peak", "Crag", "Sieve"], ["Blank", "Blank", "Stone"], turns=(3,),
                                             commander=cost, rocks={"Stone": engine.Rock("{U}{U}", "B")})[1], [payable])

    def test_a_commander_is_payable_on_the_turn_that_casts_it(self):
        # T3: Isle {U}, Peak {R} and Sump, {C}, whose ability takes a {B/G} that
        # neither makes. {1}{U/R}{U/B}: {R}, {U} and {C}, the one way (the {U}
        # spent on {U/R}, no {U/B}). It is cast: the Mox, {0}, makes its mana
        # beside it from T4 on, the fourth.
        self.assertEqual(self.played(
            ["Isle", "Peak", "Sump", "Mox"], turns=(2, 3, 4), commander="{1}{U/R}{U/B}", casts_commander=True,
            lands={"Sump": engine.Land("C", converts=engine.Conversion("{B/G}", "B B"))},
            rocks={"Mox": engine.Rock("{0}", "R", needs=engine.NeedsCommander())}),
            ([(2, 1, 0, 1), (3, 1, 0, 1), (4, 1, 0, 2)], [0, 1, 1]))

    def test_a_cost_above_the_mana_there_is_builds_no_payment(self):
        # T2: the Peak pays the Sieve, two mana, and the commander costs a
        # million: no list of what pays each of them, which takes 16 MB.
        tracemalloc.start()
        try:
            self.assertEqual(self.played(["Peak", "Sieve"], turns=(2,), commander="{1000000}", casts_commander=True),
                             ([(2, 2, 0, 2)], [0]))
            self.assertLess(tracemalloc.get_traced_memory()[1], 8_000_000)
        finally:
            tracemalloc.stop()

    def test_no_land_is_spent_that_a_later_card_needs(self):
        # T3: Dock ({U} or {R}), Shore ({U} or {B}) and Sieve, 3. The Stone {U},
        # drawn, makes {C}{C}: the Dock pays, or one of the two the Sieve
        # makes of its mana, since the Shore alone makes the {B} of the Idol
        # {2}{B}. Left then: one of {U} or {R} and the Idol's four, 5. (The
        # Shore spent on the Stone, the Idol waits: 4.)
        self.assertEqual(self.played(
            ["Dock", "Shore", "Sieve", "Idol"], ["Blank", "Blank", "Stone"], turns=(3,),
            rocks={"Stone": engine.Rock("{U}", "C C"), "Idol": engine.Rock("{2}{B}", "C C C C")})[0], [(5, 3, 1, 3)])

    def test_a_land_found_later_in_the_turn_pays(self):
        # T2 the Sieve beside a Crag, whose {C} pays the Map: the Isle that it
        # puts out untapped pays the Sieve of T1: two, not {C} and {U}.
        self.assertEqual(self.played(["Crag", "Sieve"], ["Blank", "Map"], ["Isle"], turns=(2,), searches={
            "Map": engine.LandSearch("Lake", (engine.Goes.BATTLEFIELD,))}, lands={
                "Isle": engine.Land("U", types="Lake")})[0], [(2, 2, 0, 2)])

    def test_of_mana_of_one_colour_the_one_that_pays_says_the_colour(self):
        # The Sage's two mana are of one colour. One as {R} or {U} pays the
        # Sieve, so the other is no {B}: {B}{R}{R} is not there. One that pays
        # the Ridge's {1} leaves the other any colour: {B}{R} and {U}.
        sage = {"Sage": engine.Creature("UBR UBR", one_colour=True)}
        for hand, cost, payable in ((["Sieve", "Sage"], "{U}{R}{R}", 1), (["Sieve", "Sage"], "{B}{R}{R}", 0),
                                      (["Ridge", "Sage"], "{U}{B}{R}", 1), (["Ridge", "Sage"], "{U}{U}{R}", 0)):
            with self.subTest(hand=hand, commander=cost):
                self.assertEqual(self.played(hand, turns=(2,), commander=cost, creatures=sage)[1], [payable])


class GivesTapTests(unittest.TestCase):
    """A card that gives each creature of a kind a tap for mana (GivesTap) and
    a creature that turns a mana into another with no tap (Conversion.taps),
    where hidden-legion's Manaweft Sliver and Three Tree Mascot (their games:
    SliverAndMascotTests in tests/test_mana_simulation_hidden_legion.py) show
    less: that giver is a Sliver itself, in the deck once, gives one mana of any
    colour, and the deck's cost reducer that is one costs six. Made up, each
    {1}: the Keeper, a Human that gives Bees a tap; the Drone and the Queen,
    Bees, of which the Queen takes {1} off Dragons; the Comb, a Bee and no
    creature; the Smith, a Bee, "{1}: Add {W}." once a turn."""

    METADATA = {"Wood": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"}, "Bait": BAIT, **{
        name: {"type_line": line, "mana_cost": "{1}", "cmc": 1} for name, line in (
            ("Keeper", "Creature — Human"), ("Drone", "Creature — Bee"), ("Queen", "Creature — Bee Noble"),
            ("Comb", "Kindred Artifact — Bee"), ("Smith", "Creature — Bee Artificer"), ("Monument", "Artifact"))}}

    def played(self, hand, draws=(), turns=(1, 2, 3), gives="G", takes="{1}", land="G", **more):
        """By turn: (mana, white, green)."""
        deck = engine.ManaDeck("probe-deck", "WG", "{9}", lands={"Wood": engine.Land(land)}, searches={}, **{
            "rocks": {}, "discounted": "Dragon", "reducers": {"Queen": "{1}"}, "deploys": "Bee", "creatures": {
                "Keeper": engine.GivesTap(gives, "Bee"),
                "Smith": engine.Creature("", converts=engine.Conversion(takes, "W", taps=False))}, **more})
        return figures(made_up_game(deck, dealt([*hand, "Bait"], draws), self.METADATA), turns, "WG")

    def test_each_creature_of_the_kind_taps_and_the_giver_is_none(self):
        # T1 the Wood pays the Keeper, T2 two Woods the third card. T3, no
        # land: two Woods, and {G} for a Bee that is a creature.
        for third, mana in (("Blank", 2), ("Drone", 3), ("Queen", 3), ("Comb", 2)):
            with self.subTest(third=third):
                self.assertEqual(self.played(["Wood", "Wood", "Keeper", third], turns=(3,)), [(mana, 0, mana)])

    def test_a_second_giver_gives_no_second_tap(self):
        # The Wood made {W}. T1 the Keeper, T2 the Drone. T3 another Keeper is
        # drawn: two {W} and the Drone's {G}; a {W} pays it (generic takes {W}
        # before {G}), and {G} is there once, on T4 too.
        self.assertEqual(self.played(["Wood", "Wood", "Keeper", "Drone"], ["Blank", "Blank", "Keeper"], (3, 4),
                                     land="W"), [(3, 2, 1), (3, 2, 1)])

    def test_a_giver_has_the_creatures_tap_once_it_is_paid_for(self):
        # T1 the Smith. T2 the Keeper is drawn: two Woods, {W} for one of them
        # by the Smith's {1}; one pays the Keeper, and the Smith's tap makes it
        # two again (three, were it there before). T3, no land: three.
        self.assertEqual(self.played(["Wood", "Wood", "Smith"], ["Blank", "Keeper"]),
                         [(1, 0, 1), (2, 1, 2), (3, 1, 3)])

    def test_a_tap_given_pays_for_the_ability_of_its_creature(self):
        # The Wood made {C}, and the Smith's ability {G/W}, which {C} does not
        # pay. T1 the Keeper, T2 the Smith. T3: {C} and the {G} of the Smith's
        # own tap, which its ability turns into {W}.
        self.assertEqual(self.played(["Wood", "Keeper", "Smith"], takes="{G/W}", land="C"),
                         [(1, 0, 0), (1, 0, 0), (2, 1, 1)])

    def test_the_tap_given_makes_what_the_card_says(self):
        # T3 beside two Woods, for the Drone: {W}{G}; or {C}, and one more
        # beside a Monument (T1; T2 the other two) that adds {C} to a tap for
        # {C}.
        self.assertEqual(self.played(["Wood", "Wood", "Keeper", "Drone"], turns=(3,), gives="W G"), [(4, 1, 3)])
        more = {"rocks": {"Monument": engine.AddsToTaps("{1}", "C")},
                "creatures": {"Keeper": engine.GivesTap("C", "Bee")}}
        self.assertEqual([self.played(["Wood", "Wood", *cards], turns=(3,), **more) for cards in (
            ["Keeper", "Drone"], ["Keeper", "Drone", "Monument"])], [[(3, 0, 2)], [(4, 0, 2)]])

    def test_a_creature_of_the_kind_with_mana_of_its_own_stops_the_run(self):
        # It has one {T} for the two. Declared as a mana creature, a rock or a
        # deployed card; read off the card data, so before the first shuffle.
        # The Comb, no creature, is given no tap.
        keeper = {"Keeper": engine.GivesTap("G", "Bee")}
        for label, card, facts in (
                ("a creature", "Drone", {"creatures": {**keeper, "Drone": engine.Creature("G")}}),
                ("one that counts colours", "Drone", {"creatures": {**keeper, "Drone": engine.CreatureColours()}}),
                ("a rock", "Drone", {"creatures": keeper, "rocks": {"Drone": engine.Rock("{1}", "C")}}),
                ("a deployed card", "Drone", {"creatures": keeper, "deployed_mana": {"Drone": "C"}}),
                ("no creature", "Comb", {"creatures": keeper, "deployed_mana": {"Comb": "C"}})):
            with self.subTest(label):
                if card == "Comb":
                    self.assertEqual(self.played(["Wood", "Wood", "Keeper", card], turns=(3,), **facts), [(3, 0, 2)])
                else:
                    with self.assertRaisesRegex(ValueError, "mana_simulation_probe_deck: Drone is a Bee creature with "
                                                            "mana of its own, which Keeper gives a tap for mana"):
                        self.played(["Wood", "Wood", "Keeper", card], **facts)


class AddsToLandsTests(unittest.TestCase):
    """A creature that adds mana to a land's tap (AddsToLands), where
    eternal-agony's Crypt Ghast (its games: CryptGhastTests and
    CryptGhastSwampTests in tests/test_mana_simulation_eternal_agony.py) shows
    less: a colour the land does not make, two such creatures, several types, a
    land that a search puts out, a land that makes nothing."""

    def played(self, order, cost="{1}"):
        """One game's (mana, white, green) on turns 1 to 3."""
        deck = engine.ManaDeck(
            "probe-deck", "WG", "{G}{G}{G}{G}{G}{G}", rocks={},
            lands={"Field": engine.Land("W", types="Meadow"), "Bog": engine.Land("W", types="Marsh"),
                   "Mirror": engine.Land(engine.Copies(), types="Meadow")},
            searches={"Map": engine.LandSearch("Meadow", (engine.Goes.BATTLEFIELD,))},
            creatures={"Dryad": engine.AddsToLands("G", "Meadow"), "Twin": engine.AddsToLands("W G", "Meadow Marsh")})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Map": {"type_line": "Sorcery", "mana_cost": "{1}", "cmc": 1}, "Bait": BAIT,
                    **{name: {"type_line": "Creature", "mana_cost": cost, "cmc": 1} for name in deck.creatures}}
        return figures(made_up_game(deck, order, metadata), [1, 2, 3], "WG")

    def test_each_adds_its_mana_to_each_land_of_its_types(self):
        # T1 the Field pays the Dryad. T2 the Field's {W} and {G}, the Bog's
        # {W}; one pays the Twin. T3 (no land): the Field's {W}, {G} and
        # {W}{G}, the Bog's {W} and {W}{G}.
        self.assertEqual(self.played(dealt(["Field", "Bog", "Dryad", "Twin"])), [(1, 1, 0), (3, 2, 1), (7, 4, 3)])

    def test_a_land_a_search_puts_out_that_turn_gets_nothing(self):
        # T1 the Field pays the Dryad. T2 (no land): {W}{G}; the {W} pays the
        # Map {1}, for a Field: its {W} alone, 2 again. T3: two of each.
        self.assertEqual(self.played(dealt(["Field", "Dryad", "Bait"], ["Blank", "Map"], ["Field"])),
                         [(1, 1, 0), (2, 1, 1), (4, 2, 2)])

    def test_a_land_that_makes_no_mana_gets_nothing(self):
        # The Mirror, a Meadow, has no land to copy on T1 and T2; the Dryad
        # {0} is out from T1. T3 the Field: {W}{G} each.
        self.assertEqual(self.played(dealt(["Mirror", "Dryad", "Bait"], ["Blank", "Blank", "Field"]), cost="{0}"),
                         [(0, 0, 0), (0, 0, 0), (4, 2, 2)])


class FigureTests(unittest.TestCase):
    def test_a_commander_payable_on_one_turn_may_not_be_on_the_next(self):
        # Made up: no game of hidden-legion was found that shows it. The
        # commander {R/G}{R/G}{W/B}. T1 the Field ({G}) pays the Stone {1},
        # which makes {W} or {G}. T2 the Mirror copies {G}: {G}, {G} and the
        # Stone's {W} pay. T3 the Pass ({U} or {R}) enters tapped and the
        # Mirror may be {G}, {U} or {R}: by the engine's rule (the source of
        # the fewest colours first, nothing taken back) the Field and then the
        # Stone pay the two {R/G}, and the Mirror cannot pay {W/B}. (The cards
        # allow it: a known limit of engine.pay.) T4 the Pass, untapped,
        # stands before the Stone, which is left for {W/B}. The figure of its
        # own counts the turn; "payable by that turn" stays.
        deck = engine.ManaDeck(
            "probe-deck", "WURG", "{R/G}{R/G}{W/B}",
            lands={"Field": engine.Land("G"), "Mirror": engine.Land(engine.Copies()),
                   "Pass": engine.Land("UR", engine.Tapped())},
            rocks={"Stone": engine.Rock("{1}", "WG")}, searches={}, figures={"payable": engine.Figure.COMMANDER_NOW})
        metadata = {**{name: {"type_line": "Land"} for name in deck.lands}, "Blank": {"type_line": "Sorcery"},
                    "Stone": {"type_line": "Artifact", "mana_cost": "{1}", "cmc": 1}}
        stats = made_up_game(deck, ["Blank"] * 14 + ["Field", "Mirror", "Pass", "Stone"] + ["Blank"] * 3, metadata)
        self.assertEqual(([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3, 4)],
                          [[stats[key][turn] for turn in (1, 2, 3, 4)] for key in ("payable", "commander_by_turn")]),
                         ([1, 3, 3, 4], [[0, 1, 0, 1], [0, 1, 1, 1]]))


class CreatureOnTopTests(unittest.TestCase):
    """The figure of the library's top card (Figure.CREATURE_ON_TOP), on cards
    and beside a figure that verdant-tide (its games: TopCardTests in
    tests/test_mana_simulation_verdant_tide.py) does not have."""

    # The cards on top at the end of turns 1 to 9, by type line and text, and
    # whether each is a creature card (a card in the library is its front face;
    # changeling gives every creature type, not the card type). Turn n + 1
    # draws turn n's.
    TOPS = (("Creature — Elf Druid", "", 1), ("Sorcery", "", 0), ("Legendary Enchantment Creature — God", "", 1),
            ("Enchantment // Creature — Elf", "", 0), ("Creature — Elf // Land", "", 1),
            ("Land Creature — Forest Dryad", "", 1), ("Creature — Elf // Artifact — Vehicle", "", 1),
            ("Kindred Instant — Shapeshifter", "Changeling (This card is every creature type.)", 0),
            ("Legendary Planeswalker — Elf // Creature — Elf", "", 0))
    ON_TOP = [1, 0, 1, 0, 1, 1, 1, 0, 0, 0]     # turn 10: the library is empty

    def test_which_cards_are_a_creature_on_top_of_the_library(self):
        # Alone, and before or after the figure that reads the commander: {G},
        # payable from T1 on the Field, or {U}{U}, never. (Two of the cards
        # have a land face and are declared as lands, the Dryad as one that is a
        # creature: no count of the cards out, so it is read as any card.)
        own, now = {"on top": engine.Figure.CREATURE_ON_TOP}, {"payable": engine.Figure.COMMANDER_NOW}
        metadata = {**{f"Card {n}": {"type_line": line, "oracle_text": text}
                       for n, (line, text, _) in enumerate(self.TOPS, 1)},
                    "Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"}}
        # The seven, two Fields and five Blanks, is kept: a mulligan would put
        # a card on the bottom. Under it ten cards: T1 draws the Blank, T2 to
        # T10 Cards 1 to 9, the last one the library holds.
        order = [*(f"Card {n}" for n in range(9, 0, -1)), "Blank", *["Field"] * 2, *["Blank"] * 5]
        self.assertEqual([want for *_, want in self.TOPS], self.ON_TOP[:9])
        for figures in (own, {**own, **now}, {**now, **own}):
            for cost, payable in (("{G}", [1] * 10), ("{U}{U}", [0] * 10)):
                with self.subTest(figures=list(figures), commander=cost):
                    deck = engine.ManaDeck(
                        "probe-deck", "UG", cost, rocks={}, searches={}, figures=figures,
                        lands={"Field": engine.Land("G"), "Card 5": engine.Land("G"),
                               "Card 6": engine.Land("G", creature=True)})
                    stats = made_up_game(deck, order, metadata)
                    self.assertEqual(dict(stats["mulligan_attempts"]), {0: 1})
                    self.assertEqual({key: list(stats[key].values()) for key in figures},
                                     {key: self.ON_TOP if key == "on top" else payable for key in figures})


class CardDataTests(unittest.TestCase):
    """The declared facts data/card-metadata.json also holds. A game shows a
    wrong fact only where its figures turn on it; a land type such as Jetmir's
    Garden's Plains shows in none."""

    @staticmethod
    def land_types(name):
        """The types a rule or a search can name, off each half of the type
        line that is a land: "Basic" and the words after the dash."""
        halves = [half.partition("—") for half in METADATA[name]["type_line"].split(" // ") if "Land" in half.split()]
        return ({"Basic" for supertypes, _, _ in halves if "Basic" in supertypes.split()}
                | {word for _, _, subtypes in halves for word in subtypes.split()})

    def test_each_deck_declares_the_lands_it_holds(self):
        # A land with no entry stops the run, and an entry for a land the deck
        # does not hold is never read, without a word. The engine's own rule
        # says which cards of the deck are lands.
        for deck_id in DECKS:
            with self.subTest(deck=deck_id):
                sim = deck_module(deck_id).ENGINE
                held = {name for name in sim.build_decklist(deck_data(deck_id)) if sim.is_land(name, METADATA)}
                declared = set(sim.deck.lands)
                self.assertEqual(declared, held, f"{deck_id}: with no entry: {sorted(held - declared)}; "
                                                 f"declared and not in the deck: {sorted(declared - held)}")

    def test_each_declared_land_has_a_land_face(self):
        # A declared land is one whatever its card data says (LandRuleTests),
        # so no game refuses Opt declared as a land that makes {U}. A face it
        # can be played as: the front, or the back of a modal card.
        for deck_id in DECKS:
            for name in deck_module(deck_id).DECK.lands:
                with self.subTest(deck=deck_id, card=name):
                    card = METADATA[name]
                    faces = [card["type_line"].split(" // ")[0]]
                    if card.get("layout") == "modal_dfc":
                        faces.append(card["back_face"]["type_line"])
                    self.assertIn("Land", [word for face in faces for word in face.split("—")[0].split()])

    def test_the_types_of_each_land(self):
        for deck_id in DECKS:
            lands = deck_module(deck_id).DECK.lands
            self.assertEqual({name: set(land.types.split()) for name, land in lands.items()},
                             {name: self.land_types(name) for name in lands}, deck_id)

    def test_richer_mana_and_its_condition_are_what_the_card_says(self):
        # "{T}: Add {U}. / {T}: Add {B}. Activate only if you control an
        # Island or a Swamp.", or a mana of two colours and one type. No game
        # shows a wording a land has and its declaration lacks. Or "{T}: Add
        # {C}. / {T}, Pay 1 life: Add one mana of any color. Activate only if
        # you control an artifact.", any colour being the deck's. Or "{T}: Add
        # {C}. / {T}: Add {G} or {W}. Activate only if this land entered this
        # turn or if you control a basic land."
        wording = re.compile(r"\{T\}: Add \{(\w)\}(?: or \{(\w)\})?\. "
                             r"Activate only if you control an? (\w+)(?: or an? (\w+))?\.")
        artifact = ("{T}: Add {C}.\n"
                    "{T}, Pay 1 life: Add one mana of any color. Activate only if you control an artifact.")
        entered = re.compile(r"\{T\}: Add \{(\w)\}\.\n\{T\}: Add \{(\w)\} or \{(\w)\}\. "
                             r"Activate only if this land entered this turn or if you control a (\w+) land\.")
        found = {}
        for deck_id, deck_colours in DECKS.items():
            for name, land in deck_module(deck_id).DECK.lands.items():
                text = METADATA[name]["oracle_text"]
                said = wording.search(text)
                if text == artifact or land.richer and land.richer[1] == engine.NeedsArtifact():
                    found[deck_id, name] = land.richer
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual((text, land.makes, land.richer),
                                         (artifact, "C", (deck_colours, engine.NeedsArtifact())))
                elif entered.fullmatch(text) or land.richer and isinstance(land.richer[1], engine.EnteredOrLand):
                    found[deck_id, name] = land.richer
                    with self.subTest(deck=deck_id, card=name):
                        makes, *colours, kind = entered.fullmatch(text).groups()
                        self.assertEqual((land.makes, *land.richer),
                                         (makes, "".join(colours), engine.EnteredOrLand(kind.capitalize())))
                elif said or land.richer:
                    colours, types = set(said.group(1, 2)) - {None}, [kind for kind in said.group(3, 4) if kind]
                    found[deck_id, name] = land.richer
                    with self.subTest(deck=deck_id, card=name):
                        self.assertIn(f"{{T}}: Add {{{land.makes}}}.", METADATA[name]["oracle_text"])
                        self.assertEqual((set(land.richer[0]) - set(land.makes), land.richer[1].count,
                                          land.richer[1].types.split()), (colours, 1, types))
        self.assertEqual(found, {("chain-ignition", "Riverpyre Verge"): ("UR", engine.NeedsLand("Island Mountain")),
                                 ("eternal-agony", "Tainted Peak"): ("BR", engine.NeedsLand("Swamp")),
                                 ("gathering-shadow", "Gloomlake Verge"): ("UB", engine.NeedsLand("Island Swamp")),
                                 ("hoard-and-bleed", "Spire of Industry"): ("BR", engine.NeedsArtifact()),
                                 ("perpetual-bloom", "Gathering Place"): ("GW", engine.EnteredOrLand("Basic")),
                                 ("perpetual-bloom", "Hushwood Verge"): ("GW", engine.NeedsLand("Forest Plains")),
                                 ("witherbloom-the-balancer", "Tainted Wood"): ("BG", engine.NeedsLand("Swamp"))})

    def test_what_a_land_grants_is_what_the_card_says(self):
        # The type off the granting card, its colour off the basic land of
        # that type ("({T}: Add {B}.)").
        found = {}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                said = re.search(r"Each land is a (\w+) in addition to its other land types\.",
                                 METADATA[name]["oracle_text"])
                if said or land.grants:
                    colour, = re.findall(r"Add \{(\w)\}", METADATA[said[1]]["oracle_text"])
                    found[deck_id, name] = land.grants
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(land.grants, (said[1], colour))
        self.assertEqual(found, {("eternal-agony", "Urborg, Tomb of Yawgmoth"): ("Swamp", "B"),
                                 ("eternal-harvest", "Urborg, Tomb of Yawgmoth"): ("Swamp", "B"),
                                 ("gathering-shadow", "Urborg, Tomb of Yawgmoth"): ("Swamp", "B"),
                                 ("scorched-orbit", "Yavimaya, Cradle of Growth"): ("Forest", "G")})

    def test_a_land_that_leaves_is_a_saga(self):
        # Both ways: a land with the type Saga, "Sacrifice after III." The
        # turns declared, and the chapters of the card: it is tapped on the turn
        # of the last too.
        found = {}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                if "Saga" in self.land_types(name) or land.turns is not None:
                    said = re.search(r"Sacrifice after (I+)\.", METADATA[name]["oracle_text"])
                    found[deck_id, name] = land.turns, said and len(said[1])
        self.assertEqual(found, {("scorched-orbit", "Urza's Saga"): (3, 3), ("the-white-forge", "Urza's Saga"): (3, 3)})

    def test_a_land_that_takes_lands_as_it_enters_gives_them_up_or_is_never_played(self):
        # Both ways: "When this land enters, sacrifice a land." or "two lands".
        found = {}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                said = re.search(r"When this land enters, sacrifice (a land|two lands)\.",
                                 METADATA[name]["oracle_text"])
                if said or isinstance(land, engine.NeverPlayed) or land.gives_up:
                    found[deck_id, name] = type(land), said and said[1]
        self.assertEqual(found, {("scorched-orbit", "Glacial Chasm"): (engine.NeverPlayed, "a land"),
                                 ("scorched-orbit", "Lotus Field"): (engine.NeverPlayed, "two lands"),
                                 ("the-white-forge", "Lotus Field"): (engine.Land, "two lands")})

    def test_a_fetch_land_finds_and_untaps_what_the_card_says(self):
        # Both ways: "Search your library for a Swamp or Forest card", "a basic
        # land card" or "a basic Swamp, Mountain, or Forest card" (declared as
        # any basic land: every basic land of the deck is one of the three), of
        # the types the deck's lands have; "tapped" or not; "Then if you control
        # four or more lands, untap that land", or "You may behold an Elf. If
        # you do, untap that land."
        text = re.compile(r"[Ss]acrifice (?:this land: |it\. When you do, )[Ss]earch your library for an? (.*?) card, "
                          r"put it onto the battlefield( tapped)?, then shuffle(.*)", re.DOTALL)
        found = {}
        for deck_id in DECKS:
            lands = deck_module(deck_id).DECK.lands
            held = set().union(*(self.land_types(name) for name in lands))
            for name, land in lands.items():
                said = text.search(METADATA[name]["oracle_text"])
                if not said and not isinstance(land, engine.Fetch):
                    continue
                with self.subTest(deck=deck_id, card=name):
                    named = {word for word in re.findall(r"[A-Z]\w+", said[1])}
                    if said[1].startswith("basic"):
                        basics = [self.land_types(land) for land in lands if "Basic" in self.land_types(land)]
                        self.assertTrue(not named or all(types & named for types in basics))
                        named = {"Basic"}
                    self.assertEqual(set(land.finds.split()), named & held)
                    lands_out = re.search(r"Then if you control (\w+) or more lands, untap that land\.", said[3])
                    beheld = re.search(r"You may behold an? (\w+)\. If you do, untap that land\.", said[3])
                    from_, beholds = land.untapped_from, land.beholds
                    if not said[2] or beheld:
                        self.assertEqual((from_, beholds), (1, beheld[1] if beheld else ""))
                    else:
                        self.assertEqual((from_, beholds), ({"four": 4}[lands_out[1]] if lands_out else None, ""))
                    if said[2]:
                        found[deck_id, name] = from_, beholds
        self.assertEqual(found, {
            **{(deck_id, "Fabled Passage"): (4, "") for deck_id in (
                "creeping-corruption", "exponential-growth", "hidden-legion", "hoard-and-bleed", "scorched-orbit",
                "stampede-acres", "verdant-tide")},
            ("scorched-orbit", "Riveteers Overlook"): (None, ""), ("verdant-tide", "Elven Passage"): (1, "Elf")})

    def test_a_land_pays_life_to_enter_untapped_where_the_card_says_so(self):
        # Both ways, off the face it is a land by: "As this land enters, you may
        # pay 2 life. If you don't, it enters tapped."
        text = re.compile(r"enters, you may pay \d life\. If you don't, it enters tapped\.")
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                card = METADATA[name]
                face = card if "Land" in card["type_line"].split(" // ")[0].split() else card["back_face"]
                with self.subTest(deck=deck_id, card=name):
                    self.assertIs(land.pays_life, bool(text.search(face["oracle_text"])))

    def test_a_land_of_colours_makes_colourless_mana_where_the_card_says_so(self):
        # Both ways: "{T}: Add {C}. / {T}: Add {R} or {W}. This land deals 1
        # damage to you.", over the lands declared to make a colour. One keeps
        # another reading, which its deck's docstring says.
        kept = {("verdant-tide", "Nykthos, Shrine to Nyx")}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                if isinstance(land.makes, str) and set(land.makes) & set("WUBRG") and (deck_id, name) not in kept:
                    with self.subTest(deck=deck_id, card=name):
                        self.assertIs("C" in land.makes, "{T}: Add {C}." in METADATA[name]["oracle_text"])

    def test_an_aura_on_a_land_adds_what_the_card_says(self):
        # "Enchant Forest / As this Aura enters, choose a color. / Whenever
        # enchanted Forest is tapped for mana, its controller adds an
        # additional one mana of the chosen color." Both ways, over the cards
        # declared among the creatures; the colour, one of the deck's commander,
        # is the declaration's to choose.
        text = re.compile(r"Enchant (\w+)\nAs this Aura enters, choose a color\.\nWhenever enchanted \1 is tapped for "
                          r"mana, its controller adds an additional one mana of the chosen color\.")
        found = {}
        for deck_id in DECKS:
            for name, card in deck_module(deck_id).DECK.creatures.items():
                said = text.fullmatch(METADATA[name]["oracle_text"])
                if said or isinstance(card, engine.LandAura) or "Aura" in METADATA[name]["type_line"].split():
                    found[deck_id, name] = card
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(card.enchants, said[1])
                        self.assertIn(card.makes, METADATA[deck_data(deck_id)["commander"]]["colors"])
        self.assertEqual(found, {("perpetual-bloom", "Utopia Sprawl"): engine.LandAura("W", "Forest")})

    def test_a_creature_whose_mana_grows_is_what_the_card_says(self):
        # "At the beginning of your first main phase, put a +1/+1 counter on
        # Jadzia Dax, then add an amount of {G} equal to the number of counters
        # on her." Both ways, over the creatures declared.
        text = re.compile(r"At the beginning of your first main phase, put a \+1/\+1 counter on [\w ]+, then add an "
                          r"amount of \{(\w)\} equal to the number of counters on \w+\.")
        found = {}
        for deck_id in DECKS:
            for name, creature in deck_module(deck_id).DECK.creatures.items():
                said = text.search(METADATA[name]["oracle_text"])
                if said or getattr(creature, "grows", False):
                    found[deck_id, name] = said and said[1]
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(creature, engine.Creature(said[1], grows=True))
        self.assertEqual(found, {("perpetual-bloom", "Jadzia Dax, Living Legacy"): "G"})

    def test_a_tap_given_and_a_conversion_with_no_tap_are_what_the_cards_say(self):
        # "Sliver creatures you control have "{T}: Add one mana of any color.""
        # and "{1}: Add one mana of any color. Activate only once each turn.",
        # any colour being the deck's. Both ways, over the creatures declared.
        gives = re.compile(r'(\w+) creatures you control have "\{T\}: Add one mana of any color\."')
        converts = re.compile(r"(?m)^(\{1\}): Add one mana of any color\. Activate only once each turn\.$")
        found = {}
        for deck_id, colours in DECKS.items():
            for name, creature in deck_module(deck_id).DECK.creatures.items():
                given, said = (text.search(METADATA[name]["oracle_text"]) for text in (gives, converts))
                if given or said or isinstance(creature, engine.GivesTap) or getattr(creature, "converts", None):
                    found[deck_id, name] = creature
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(creature, engine.GivesTap(colours, given[1]) if given else engine.Creature(
                            "", converts=engine.Conversion(said[1], colours, taps=False)))
        self.assertEqual({key: type(creature) for key, creature in found.items()}, {
            ("hidden-legion", "Manaweft Sliver"): engine.GivesTap,
            ("hidden-legion", "Three Tree Mascot"): engine.Creature})

    def test_several_mana_of_one_colour_are_what_the_card_says(self):
        # "{T}: Add three mana of any one color. Spend this mana only to cast
        # creature spells.": how many, of the commander's colours, and the kind
        # they pay for. Both ways, over the creatures declared (hidden-legion's
        # Wirewood Channeler adds X, which no number says).
        text = re.compile(r"\{T\}: Add (two|three) mana of any one color\."
                          r"(?: Spend this mana only to cast (\w+) spells\.)?")
        found = {}
        for deck_id in DECKS:
            deck = deck_module(deck_id).DECK
            for name, creature in deck.creatures.items():
                said = text.search(METADATA[name]["oracle_text"])
                alike = getattr(creature, "one_colour", False) and not creature.per
                if said or alike or getattr(creature, "spent_on", ""):
                    found[deck_id, name] = said and said.groups()
                    with self.subTest(deck=deck_id, card=name):
                        makes = creature.makes.split()
                        self.assertEqual([sorted(mana) for mana in makes], [sorted(METADATA[deck_data(deck_id)[
                            "commander"]]["colors"])] * {"two": 2, "three": 3}[said[1]])
                        self.assertEqual((creature.one_colour, creature.spent_on), (True, (said[2] or "").capitalize()))
        self.assertEqual(found, {("perpetual-bloom", "Transdimensional Bovine"): ("two", None),
                                 ("perpetual-bloom", "Somberwald Sage"): ("three", "creature")})

    def test_the_two_faces_of_a_land_make_what_the_card_says(self):
        # A modal card of two lands, "{T}: Add {B}." and "{T}: Add {R}.": the
        # front is ``makes``, the back ``back``. None is declared otherwise.
        found, unread = {}, set()
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                card = METADATA[name]
                if land.back:
                    found[deck_id, name] = land.back
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual((card["layout"], card["oracle_text"], card["back_face"]["oracle_text"]),
                                         ("modal_dfc", f"{{T}}: Add {{{land.makes}}}.", f"{{T}}: Add {{{land.back}}}."))
                elif card.get("layout") == "modal_dfc" and card["type_line"].split(" // ")[0] == "Land":
                    unread.add((deck_id, name))
        self.assertEqual((found, unread), ({("chain-ignition", "Riverglide Pathway // Lavaglide Pathway"): "R",
                                            ("eternal-agony", "Blightstep Pathway // Searstep Pathway"): "R",
                                            ("eternal-harvest", "Darkbore Pathway"): "G"}, set()))

    def test_a_land_that_is_a_creature_is_one_on_its_front_face(self):
        # Both ways: "Land Creature — Forest Dryad" makes no mana the turn it
        # enters, and a game reads the declaration, not the card. A land whose
        # other face is a creature is none.
        found = set()
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                front = METADATA[name]["type_line"].split(" // ")[0].partition("—")[0].split()
                with self.subTest(deck=deck_id, card=name):
                    self.assertIs(land.creature, {"Land", "Creature"} <= set(front))
                if land.creature:
                    found.add((deck_id, name))
        self.assertEqual(found, {("eternal-harvest", "Dryad Arbor")})

    def test_mana_for_each_land_of_a_type_is_what_the_card_says(self):
        # "{2}, {T}: Add {B} for each Swamp you control.", less the mana it
        # asks. Both ways: a game reads the declaration, not the card.
        text = re.compile(r"\{(\d)\}, \{T\}: Add \{(\w)\} for each (\w+) you control\.")
        found = {}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                said = text.search(METADATA[name]["oracle_text"])
                if said or isinstance(land.makes, engine.PerType):
                    found[deck_id, name] = land.makes
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(land.makes, engine.PerType(said[2], said[3], less=int(said[1])))
        self.assertEqual(found, {("eternal-agony", "Cabal Coffers"): engine.PerType("B", "Swamp", 2)})

    def test_what_a_creature_adds_to_the_lands_is_what_the_card_says(self):
        # "Whenever you tap a Swamp for mana, add an additional {B}." Both
        # ways, over the creatures declared (a land type has a capital:
        # Badgermole Cub's "a creature" is none).
        text = re.compile(r"Whenever you tap an? ([A-Z]\w+) for mana, add an additional \{(\w)\}\.")
        found = {}
        for deck_id in DECKS:
            for name, creature in deck_module(deck_id).DECK.creatures.items():
                said = text.search(METADATA[name]["oracle_text"])
                if said or isinstance(creature, engine.AddsToLands):
                    found[deck_id, name] = said and said.groups()
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(creature, engine.AddsToLands(said[2], said[1]))
        self.assertEqual(found, {("eternal-agony", "Crypt Ghast"): ("Swamp", "B")})

    def test_a_land_makes_two_mana_or_three_where_the_card_says_so(self):
        # "{T}: Add {G}{U}." or "{T}: Add three mana of any one color." (the
        # deck's one colour), an ability of the land's own with no cost but its
        # tap. Both ways, over the lands declared.
        text = re.compile(r"^\{T\}: Add \{(\w)\}\{(\w)\}\.$", re.MULTILINE)
        three = re.compile(r"^\{T\}: Add three mana of any one color\.$", re.MULTILINE)
        found = {}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                if isinstance(land, engine.NeverPlayed):
                    continue                 # never out, so its mana is not declared
                said = text.search(METADATA[name]["oracle_text"])
                said = said.groups() if said else three.findall(METADATA[name]["oracle_text"]) and [DECKS[deck_id]] * 3
                makes = land.makes.split() if isinstance(getattr(land, "makes", None), str) else []
                if said or len(makes) > 1:
                    found[deck_id, name] = sorted(makes)
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(sorted(said), sorted(makes))
        self.assertEqual(found, {("exponential-growth", "Simic Growth Chamber"): ["G", "U"],
                                 ("the-white-forge", "Lotus Field"): ["W", "W", "W"]})

    def test_a_land_gives_up_as_many_lands_as_the_card_says(self):
        # "When this land enters, sacrifice two lands." Both ways, over the
        # lands declared.
        text, number = re.compile(r"When this land enters, sacrifice (\w+) lands?\."), {"a": 1, "two": 2, "three": 3}
        found = {}
        for deck_id in DECKS:
            for name, land in deck_module(deck_id).DECK.lands.items():
                if isinstance(land, engine.NeverPlayed):
                    continue                 # never out, so what it takes is not declared
                said = text.search(METADATA[name]["oracle_text"])
                if said or land.gives_up:
                    found[deck_id, name] = land.gives_up
                    with self.subTest(deck=deck_id, card=name):
                        self.assertEqual(land.gives_up, number[said[1]] if said else 0)
        self.assertEqual(found, {("the-white-forge", "Lotus Field"): 2})

    def test_what_a_rock_adds_to_a_tap_is_what_the_card_says(self):
        # "Whenever you tap a permanent for {C}, add an additional {C}." Both
        # ways, over every card of a deck on the engine: one that is no rock of
        # its deck adds nothing.
        text = re.compile(r"Whenever you tap a permanent for \{(\w)\}, add an additional \{\1\}\.")
        found = {}
        for deck_id in DECKS:
            rocks = deck_module(deck_id).DECK.rocks
            for name in sorted({card["name"] for card in deck_data(deck_id)["decklist"]}):
                said = text.search(METADATA[name]["oracle_text"])
                if said or isinstance(rocks.get(name), engine.AddsToTaps):
                    found[deck_id, name] = said and said[1]
                    with self.subTest(deck=deck_id, card=name):
                        self.assertIsInstance(rocks.get(name), engine.AddsToTaps)
                        self.assertEqual(rocks[name].makes, said and said[1])
        self.assertEqual(found, {("the-white-forge", "Forsaken Monument"): "C"})

    def test_a_mana_ability_that_takes_a_mana_is_what_the_card_says(self):
        # Both ways, over the lands and rocks declared: "{T}: Add {C}. / {U/R},
        # {T}: Add {U}{U}, {U}{R}, or {R}{R}." (two mana, each of either
        # colour); "{1}, {T}: Add {B}{R}." and nothing for the tap alone; and
        # "{T}: Add {C}. / {1}, {T}: Add one mana of any color.", any colour
        # being the deck's, as "any color in your commander's color identity".
        filtering = re.compile(r"\{(\w)/(\w)\}, \{T\}: Add \{\1\}\{\1\}, \{\1\}\{\2\}, or \{\2\}\{\2\}\.")
        both = re.compile(r"\{1\}, \{T\}: Add \{(\w)\}\{(\w)\}\.")
        found = {}
        for deck_id, deck_colours in DECKS.items():
            deck = deck_module(deck_id).DECK
            for name, card in {**deck.lands, **deck.rocks}.items():
                lines = METADATA[name]["oracle_text"].split("\n")
                said = [each for line in lines for each in (filtering.fullmatch(line), both.fullmatch(line)) if each]
                any_colour = any(line.startswith("{1}, {T}: Add one mana of any color") for line in lines)
                if not (said or any_colour or card.converts):
                    continue
                found[deck_id, name] = card.converts.takes, card.converts.makes
                with self.subTest(deck=deck_id, card=name):
                    self.assertEqual(card.makes, "C" if "{T}: Add {C}." in lines else "")
                    if any_colour:
                        self.assertEqual((card.converts.takes, card.converts.makes), ("{1}", deck_colours))
                    elif said[0].re is both:
                        self.assertEqual((card.converts.takes, sorted(card.converts.makes.split())),
                                         ("{1}", sorted(said[0].groups())))
                    else:
                        one, other = said[0].groups()
                        self.assertEqual(card.converts.takes, f"{{{one}/{other}}}")
                        self.assertEqual([sorted(word) for word in card.converts.makes.split()],
                                         [sorted((one, other))] * 2)
        self.assertEqual(found, {("chain-ignition", "Cascade Bluffs"): ("{U/R}", "UR UR"),
                                 ("eternal-agony", "Graven Cairns"): ("{B/R}", "BR BR"),
                                 ("eternal-agony", "Rakdos Signet"): ("{1}", "B R"),
                                 ("eternal-harvest", "Twilight Mire"): ("{B/G}", "BG BG"),
                                 ("exponential-growth", "Flooded Grove"): ("{G/U}", "UG UG"),
                                 ("exponential-growth", "Hall of Oracles"): ("{1}", "UG"),
                                 ("exponential-growth", "Opal Palace"): ("{1}", "UG"),
                                 ("exponential-growth", "Overflowing Basin"): ("{1}", "G U"),
                                 ("exponential-growth", "Simic Signet"): ("{1}", "G U"),
                                 ("gathering-shadow", "Cascade Bluffs"): ("{U/R}", "UR UR"),
                                 ("hoard-and-bleed", "Shadowblood Ridge"): ("{1}", "B R"),
                                 ("hoard-and-bleed", "The Mycosynth Gardens"): ("{1}", "BR"),
                                 ("perpetual-bloom", "Wooded Bastion"): ("{G/W}", "GW GW"),
                                 ("stampede-acres", "Fire-Lit Thicket"): ("{R/G}", "RG RG"),
                                 ("stampede-acres", "Wooded Bastion"): ("{G/W}", "GW GW"),
                                 ("witherbloom-the-balancer", "Twilight Mire"): ("{B/G}", "BG BG")})

    def test_a_modal_card_with_a_land_back_is_a_land_or_a_spell_half_with_a_cost(self):
        # Its front half: a land, with no cost, or no land, with the cost it
        # is castable at. One with no cost would never count, without a word.
        found = {True: set(), False: set()}
        for deck_id in DECKS:
            for card in deck_data(deck_id)["decklist"]:
                entry = METADATA[card["name"]]
                front, _, back = entry["type_line"].partition(" // ")
                if entry.get("layout") == "modal_dfc" and "Land" in back.split():
                    found["Land" in front.split()].add(card["name"])
                    with self.subTest(deck=deck_id, card=card["name"]):
                        self.assertRegex(entry["mana_cost"].split(" // ")[0],
                                         r"\A\Z" if "Land" in front.split() else r"\A(\{[^{}]+\})+\Z")
        self.assertTrue(all(found.values()), found)

    def test_a_land_that_needs_the_commander_asks_for_what_the_commander_is(self):
        # "unless you control a legendary creature": the entry rule reads the
        # commander alone, so he must be one. A game reads the rule, not the
        # card.
        waiting = {(deck_id, name) for deck_id in DECKS for name, land in deck_module(deck_id).DECK.lands.items()
                   if isinstance(land.entry, engine.NeedsCommander)}
        self.assertEqual(waiting, {("tidal-legion", "Rivendell")})
        for deck_id, name in waiting:
            with self.subTest(deck=deck_id, card=name):
                self.assertIn(" enters tapped unless you control a legendary creature.", METADATA[name]["oracle_text"])
                front = METADATA[deck_data(deck_id)["commander"]]["type_line"].split("—")[0].split()
                self.assertEqual({"Legendary", "Creature"} - set(front), set())

    def test_a_rock_that_needs_the_commander_makes_what_the_commander_lets_it(self):
        # "Add one mana of any color among legendary creatures and
        # planeswalkers you control.": the commander must be one, and the mana
        # is of his colours. A game reads the declaration, not the card.
        text = "{T}: Add one mana of any color among legendary creatures and planeswalkers you control."
        found = {}
        for deck_id in DECKS:
            commander = METADATA[deck_data(deck_id)["commander"]]
            for name, rock in deck_module(deck_id).DECK.rocks.items():
                if rock.needs or text in METADATA[name]["oracle_text"]:
                    found[deck_id, name] = rock.needs
                    with self.subTest(deck=deck_id, card=name):
                        self.assertIn(text, METADATA[name]["oracle_text"])
                        self.assertEqual(sorted(rock.makes), sorted(commander["colors"]))
                        front = commander["type_line"].split("—")[0].split()
                        self.assertEqual({"Legendary", "Creature"} - set(front), set())
        self.assertEqual(found, {("chain-ignition", "Mox Amber"): engine.NeedsCommander()})

    def test_a_rock_used_up_is_one_the_card_sacrifices(self):
        # Both ways: a rock that is not declared so stands for the game, and
        # no game says that its card does not.
        for deck_id in DECKS:
            rocks = deck_module(deck_id).DECK.rocks
            self.assertEqual({name: rock.once for name, rock in rocks.items()},
                             {name: "Sacrifice this artifact: Add " in METADATA[name]["oracle_text"] for name in rocks},
                             deck_id)

    def test_a_rock_enters_tapped_as_the_card_says(self):
        # Both ways: a game reads the declaration, not the card.
        for deck_id in DECKS:
            rocks = deck_module(deck_id).DECK.rocks
            self.assertEqual({name: rock.tapped for name, rock in rocks.items()},
                             {name: "This artifact enters tapped." in METADATA[name]["oracle_text"] for name in rocks},
                             deck_id)

    def test_restricted_mana_is_what_the_card_says(self):
        # "{T}: Add {C}. / {T}: Add one mana of any color. Spend this mana
        # only to cast Phyrexian creature spells.": what is declared, any color
        # being each of the commander's (no other pays a cost of the deck; a
        # deck's record can hold more, stampede-acres' all five), and the
        # commander named is the deck's: the engine reads its type line for
        # this mana. "A creature spell of the chosen type" is one of the type
        # the owner chose, listed here, which is the commander's too. Any
        # colour is one of the commander's. Mana for a kind alone is
        # test_several_mana_of_one_colour_are_what_the_card_says's.
        # A mana card with a "Spend this mana only" and nothing declared would
        # keep another reading; there is none. The owner leaves the colours
        # of three of these lands out of the land order (placed_as_colourless),
        # and of three that take a mana for theirs (Conversion).
        text = re.compile(r"\{T\}: Add \{(\w)\}\.\n\{T\}: Add one mana of any color\. "
                          r"Spend this mana only to cast (?:an? )?(\w+(?: \w+)?) spells?( of the chosen type)?[,.]")
        chosen = {"chain-ignition": "Wizard", "hidden-legion": "Dragon", "zada-hedron-grinder": "Goblin"}
        found, unread = {}, set()
        for deck_id in DECKS:
            deck = deck_module(deck_id).DECK
            for name, card in {**deck.lands, **deck.creatures}.items():
                said, only = text.search(METADATA[name]["oracle_text"]), getattr(card, "only_for", None)
                if "Spend this mana only " in METADATA[name]["oracle_text"] and not only and not getattr(
                        card, "spent_on", ""):
                    unread.add((deck_id, name))
                elif only:
                    found[deck_id, name] = getattr(card, "placed_as_colourless", None)
                    with self.subTest(deck=deck_id, card=name):
                        kind = [word.capitalize() for word in said[2].split()]
                        commander = METADATA[deck_data(deck_id)["commander"]]
                        if said[3]:
                            kind.insert(0, chosen[deck_id])
                            self.assertIn(chosen[deck_id], commander["type_line"].partition("—")[2].split())
                        self.assertEqual((card.makes, sorted(only.makes), only.kind.split()),
                                         (said[1], sorted(commander["colors"]), kind))
                        self.assertEqual(deck.commander, deck_data(deck_id)["commander"])
        self.assertEqual((found, unread), ({
            ("creeping-corruption", "The Seedcore"): False, ("perpetual-bloom", "Plaza of Heroes"): True,
            ("perpetual-bloom", "Delighted Halfling"): None, ("verdant-tide", "Delighted Halfling"): None,
            ("stampede-acres", "Delighted Halfling"): None, ("hidden-legion", "Cavern of Souls"): False,
            ("zada-hedron-grinder", "Cavern of Souls"): True, ("chain-ignition", "Cavern of Souls"): True}, set()))

    def test_every_plains_of_anvil_chorus_and_the_white_forge_is_basic(self):
        # Archaeomancer's Map and Stoic Farmer find a "basic Plains card"; the
        # declarations say the land type Plains, and a search that names two
        # types takes a land of either.
        for deck_id, searches in (("anvil-chorus", "Archaeomancer's Map and Stoic Farmer"),
                                  ("the-white-forge", "Archaeomancer's Map")):
            with self.subTest(deck=deck_id):
                nonbasic = [name for name, land in deck_module(deck_id).DECK.lands.items()
                            if "Plains" in land.types.split() and "Basic" not in land.types.split()]
                self.assertEqual(nonbasic, [], f"a nonbasic Plains: {searches}, for basic Plains only, would find it; "
                                               "the engine needs a way to say both types")

    def test_the_cost_of_the_commander_and_of_each_rock(self):
        for deck_id in DECKS:
            deck, commander = deck_module(deck_id).DECK, deck_data(deck_id)["commander"]
            self.assertEqual({commander: deck.commander_cost, **{name: rock.cost for name, rock in deck.rocks.items()}},
                             {name: METADATA[name]["mana_cost"] for name in [commander, *deck.rocks]}, deck_id)

    def test_each_declared_kind_is_on_a_card_of_the_deck(self):
        # A kind no card has reads as nothing out, or nothing cheaper: no
        # stop. A kind is a word before the dash of a front half (Creature), a
        # word after the dash of one that is a creature and of no other card
        # type (Legendary is a supertype), or Changeling, the ability's name.
        # The words after the dash of a front of two card types are not read,
        # since they can be another type's (Equipment, Saga): a kind found only
        # on such a front needs this guard extended. Read without the
        # changeling rule, which gives a card any kind.
        for deck_id in DECKS:
            deck, data = deck_module(deck_id).DECK, deck_data(deck_id)
            names = [data["commander"], *(entry["name"] for entry in data["decklist"])]
            fronts = [METADATA[name]["type_line"].split("//")[0].partition("—") for name in names]
            types = {word for before, _, after in fronts if set(before.split()) - {"Legendary"} == {"Creature"}
                     for word in after.split()}
            types |= {word for before, _, _ in fronts for word in before.split()}
            types |= {"Changeling" for name in names if "Changeling (" in METADATA[name]["oracle_text"]}
            kinds = {deck.discounted, deck.deploys, *(getattr(card, "per", "") for card in deck.creatures.values())}
            kinds |= {word for card in (*deck.lands.values(), *deck.creatures.values())
                      if getattr(card, "only_for", None) for word in card.only_for.kind.split()}
            kinds |= {word for card in deck.creatures.values() for word in getattr(card, "spent_on", "").split()}
            kinds |= {card.kind for card in deck.creatures.values() if isinstance(card, engine.GivesTap)}
            self.assertEqual(kinds - {""} - types, set(), deck_id)

    def test_what_comes_off_a_cost_is_what_the_card_says(self):
        # "cost {1} less": the commander's eminence and each reducer. The
        # engine takes the commander to be of the kind they discount.
        for deck_id in DECKS:
            deck, commander = deck_module(deck_id).DECK, deck_data(deck_id)["commander"]
            offs = {**({commander: deck.eminence} if deck.eminence else {}), **deck.reducers}
            self.assertEqual([name for name, off in offs.items()
                              if f" cost {off} less " not in METADATA[name]["oracle_text"]], [], deck_id)
            if offs:
                self.assertIn(deck.discounted, METADATA[commander]["type_line"].split(), deck_id)

    def test_what_comes_off_the_commander_for_creatures_is_what_the_card_says(self):
        # "This spell costs {1} less to cast for each creature you control.":
        # the commander's text both ways, and the cards counted are creatures.
        # A game reads the declaration, not the card.
        found = {}
        for deck_id in DECKS:
            deck = deck_module(deck_id).DECK
            said = re.search(r"This spell costs (\{\d+\}) less to cast for each creature you control\.",
                             METADATA[deck_data(deck_id)["commander"]]["oracle_text"])
            less = deck.commander_less
            if said or less:
                found[deck_id] = said and said[1]
                with self.subTest(deck=deck_id):
                    self.assertEqual(less and less.off, found[deck_id])
                    self.assertEqual([name for name in less.counted
                                      if "Creature" not in METADATA[name]["type_line"].split("—")[0].split()], [])
        self.assertEqual(found, {"witherbloom-the-balancer": "{1}"})

    def test_a_deployed_mana_card_is_a_permanent_of_the_kind_and_no_creature(self):
        # A creature's mana would wait a turn; an entry for a card that is not
        # deployed would never be read.
        for deck_id in DECKS:
            deck, names = deck_module(deck_id).DECK, {entry["name"] for entry in deck_data(deck_id)["decklist"]}
            for name in deck.deployed_mana:
                with self.subTest(deck=deck_id, card=name):
                    words = METADATA[name]["type_line"].split()
                    self.assertIn(name, names)
                    self.assertTrue({"Artifact", "Enchantment"} & set(words))
                    self.assertFalse({"Creature", "Instant", "Sorcery"} & set(words))
                    self.assertTrue(deck.deploys in words or "Changeling (" in METADATA[name]["oracle_text"])


class DeclarationTests(unittest.TestCase):
    """A made-up deck the engine plays, then one fault at a time: refused as
    it is declared, so before any deal."""

    GOOD = {
        "deck_id": "probe-deck", "colours": "WG", "commander_cost": "{W}{G/W}",
        "lands": {"Field": engine.Land("W", types="Basic Meadow"),
                  "Slow Field": engine.Land("C", engine.Tapped()), "Mirror": engine.Land(engine.Copies()),
                  "Glass": engine.Land(engine.Copies(), types="Glade"),
                  "Grove": engine.Fetch("Meadow", untapped_from=3),
                  "Ruse // Ruins": engine.Land("G"),
                  "Hall": engine.Land("G", engine.NeedsCommander()),
                  "Verge": engine.Land("W", richer=("WG", engine.NeedsLand("Meadow Marsh", 2))),
                  "Sieve": engine.Land("C", converts=engine.Conversion("{G/W}", "WG WG")),
                  "Barn": engine.Land("C", converts=engine.Conversion("{1}", "WG")),
                  "Forge": engine.Land("C", richer=("WG", engine.NeedsArtifact())),
                  "Ridge": engine.Land("", converts=engine.Conversion("{1}", "W G")),
                  "Kiln": engine.Land("", richer=("C", engine.NeedsArtifact())),
                  "Snarl": engine.Land("G", engine.NeedsInHand("Meadow Marsh")),
                  "Cave": engine.Land("W", engine.Tapped(), "Glade", converts=engine.Conversion("{G/U}", "C G")),
                  "Well": engine.Land("C", types="Marsh", grants=("Marsh", "G")),
                  "Trail": engine.Fetch("Meadow", beholds="Elf"),
                  "Cairn": engine.Land("WC", pays_life=True)},
        "rocks": {"Stone": engine.Rock("{1}", "C C"), "Petal": engine.Rock("{0}", "WG", once=True),
                  "Mox": engine.Rock("{0}", "W", needs=engine.NeedsCommander(),
                                     published=engine.Category.SPELLS)},
        "searches": {"Map": engine.LandSearch("Meadow", (engine.Goes.HAND,))},
        "creatures": {"Druid": engine.Creature("WG"), "Elder": engine.Creature("G", per="Elf"),
                      "Tender": engine.CreatureColours()},
        "discounted": "Dragon", "eminence": "{1}", "reducers": {"Banner": "{2}{W}{G}"},
        "deploys": "Elf", "deployed_mana": {"Relic": "C WG"},
        "casts_commander": True, "payoffs": ("Spark", "Flare"), "commander": "Queen",
        "figures": {"elves": engine.Figure.KIND_OUT, "payable": engine.Figure.COMMANDER_NOW,
                    "ready": engine.Figure.COMMANDER_AND_KIND, "all cast": engine.PayoffsCast(2),
                    "on top": engine.Figure.CREATURE_ON_TOP},
    }

    def faults(self):
        """What is wrong, the changed fields, and what the refusal names."""
        def land(*facts, **more):
            return {"lands": {**self.GOOD["lands"], "Odd Land": engine.Land(*facts, **more)}}

        def rock(*facts, **more):
            return {"rocks": {"Odd Rock": engine.Rock(*facts, **more)}}

        def search(*facts):
            return {"searches": {"Odd Map": engine.LandSearch(*facts)}}

        def fetch(*facts, **more):
            return {"lands": {**self.GOOD["lands"], "Odd Land": engine.Fetch(*facts, **more)}}

        def creature(*facts, **more):
            return {"creatures": {"Odd Druid": engine.Creature(*facts, **more)}}

        def aura(*facts, **more):
            return {"creatures": {"Odd Vine": engine.LandAura(*facts, **more)}}
        # With no kind of card named, a deck that leaves out what turns on it.
        no_discount = {"discounted": "", "eminence": "", "reducers": {}}
        no_deploys = {"deploys": "", "deployed_mana": {}, "figures": {}}

        def less(*facts):
            return {"commander_less": engine.LessPerCreature(*facts)}
        to_hand = (engine.Goes.HAND,)
        two_maps = {**self.GOOD["searches"], "Chart": engine.LandSearch("Meadow", to_hand)}
        ordered = ("Map", "Stone", "Druid", "Petal", "Elder", "Mox", "Tender")
        no_grant = {"lands": {name: card for name, card in self.GOOD["lands"].items() if name != "Well"} | {
            "Bog": engine.Land("C", types="Marsh")}}
        no_names = ("", " ", "Odd Card ", " Odd Card", 3, None)
        meadow = engine.NeedsLand("Meadow")
        no_copies = {name: card for name, card in self.GOOD["lands"].items() if name not in ("Mirror", "Glass")}
        no_copies_no_grant = {name: card for name, card in no_copies.items() if name != "Well"} | {
            "Bog": no_grant["lands"]["Bog"]}
        # Where a land gives up others, or a card adds to a tap for {C}, no land
        # makes richer mana or converts any; where one adds, none makes {C}
        # beside a colour.
        givers = {name: card for name, card in no_copies_no_grant.items()
                  if not (card.richer or card.converts) and name != "Cairn"}
        sieve = self.GOOD["lands"]["Sieve"].converts
        untapped = engine.Conversion("{1}", "WG", taps=False)
        lotus = engine.Land("W W W", engine.Tapped(), gives_up=2)

        def adds(lands=givers, creatures=None, **facts):
            return {"lands": lands, "creatures": creatures or {"Druid": engine.Creature("WG")}, "rocks": {
                "Odd Rock": engine.AddsToTaps(**{"cost": "{5}", "makes": "C", **facts})}}

        def beside(lands, *facts, **more):
            return {"lands": {**lands, "Odd Land": engine.Land(*facts, **more)}}
        return (
            ("no colour", {"colours": ""}, "no list of colours"),
            ("colourless", {"colours": "WC"}, "no list of colours"),
            ("colours out of order", {"colours": "GW"}, "no list of colours"),
            ("a colour twice", {"colours": "WWG"}, "no list of colours"),
            *((f"a mulligan that never counts {name!r}", {"never_counted": {name: "a reason"}},
               f"never_counted: {name!r} is no rock, no mana creature and no deployed card that makes mana")
              for name in ("Field", "Map", "Odd Card", " Stone", "", 3, None)),
            *((f"no reason in {reason!r}", {"never_counted": {"Stone": reason}},
               f"never_counted: Stone: {reason!r} is no reason")
              for reason in ("", " ", " padded", "padded ", 3, None)),
            *((f"a commander called {name!r}", {"commander": name}, f"{name!r} is no card name")
              for name in no_names if name != ""),
            ("a commander that is a card of the deck too", {"commander": "Stone"}, "Stone is declared more than once"),
            *((f"no commander named beside {made} whose mana is for a kind", {**facts, "commander": ""}, "commander=''")
              for made, facts in (
                  ("a creature", {"creatures": {**self.GOOD["creatures"], "Odd Druid": engine.Creature(
                      "C", only_for=engine.OnlyFor("G", "Elf"))}}),
                  ("a creature, alone,", {"creatures": {
                      "Odd Druid": engine.Creature("G G", spent_on="Elf")}}),
                  ("a land", {"lands": {**no_grant["lands"], "Odd Land": engine.Land(
                      "C", only_for=engine.OnlyFor("G", "Elf"))}}))),
            ("a commander cost of another colour", {"commander_cost": "{U}"}, "{U}"),
            ("a commander cost of two other colours", {"commander_cost": "{U/R}"}, "{U/R}"),
            ("a commander cost with one such symbol of two", {"commander_cost": "{G/W}{U/R}"}, "{G/W}{U/R}"),
            ("a blank commander cost", {"commander_cost": " "}, "the commander"),
            ("a commander cost that is no text", {"commander_cost": None}, "the commander: None is no mana cost"),
            ("a commander cost of two halves", {"commander_cost": "{W//U}"}, "the commander"),
            ("a commander cost with {X}", {"commander_cost": "{X}{W}"}, "the commander"),
            ("a land that is no Land", {"lands": {**self.GOOD["lands"], "Odd Land": SimpleNamespace(
                makes="W", entry=engine.Untapped(), types="")}}, "Odd Land"),
            ("a land of either of two colours, one another deck's", land("WU"), "Odd Land"),
            ("a land of another colour", land("U"), "Odd Land"),
            ("a land of two mana beside one that grants a type", land("W G"),
             "Odd Land: makes='W G' is not read: a land makes one mana, two or three"),
            *((f"a land that makes {makes!r}", beside(no_grant["lands"], makes),
               f"Odd Land: makes={makes!r} is not read: a land makes one mana, two or three, each a word of the "
               "deck's colours or C, one blank between them and no other") for makes in (
                   "W G ", " W G", "W  G", "W\tG", "W G W W", "C C C C", "W W  W", "W W W ", "W W U", "W U", "U G",
                   "W GG", "WC G", "W x")),
            *((f"a land of two mana with {field}", beside(
                no_copies_no_grant, "C C", **{field: value}), refused)
              for field, value, refused in (
                  ("richer", ("WG", meadow), "Odd Land: makes='C C' is not read: a land makes one mana, two or three, "
                   "each a word of the deck's colours or C, one blank between them and no other; and one that makes "
                   "more than one has no richer"),
                  ("back", "W", "Odd Land: back='W' is not read: it is one mana of a colour that the front does not "
                   "make, on a land of no type whose front makes one mana"),
                  ("only_for", engine.OnlyFor("G", "Elf"), "Odd Land: only_for=OnlyFor(makes='G', kind='Elf') "
                   "is not read: beside the card's one mana"))),
            *((f"a land whose mana is {makes!r}", beside(no_grant["lands"], makes), "Odd Land: Land(makes=")
              for makes in (("W", "G"), ["W G"], b"W G", None, 2)),
            ("two mana for each land of a type", beside(no_copies, engine.PerType("W G", "Meadow")),
             "Odd Land: PerType(makes='W G'"),
            *((f"a land whose one mana is {makes!r}", land(makes), f"Odd Land: Land(makes={makes!r}, ")
              for makes in ("W\t", "\tW", "W\n", "W ", " W", "C\t")),
            ("a land that names a colour twice", land("WW"), "Odd Land"),
            ("a land with no mana", land(""), "Odd Land"),
            ("a land with no mana but for a kind", {"lands": {**no_grant["lands"], "Odd Land": engine.Land(
                "", only_for=engine.OnlyFor("G", "Elf"))}}, "Odd Land: Land(makes='', "),
            ("a land whose mana is a blank", land(" ", richer=("W", engine.NeedsArtifact())), "Odd Land"),
            *((f"richer mana {makes!r} of a land with no mana", land("", richer=(makes, engine.NeedsArtifact())),
               "Odd Land: richer=") for makes in ("", " ", "U", "WC", "W G", None)),
            ("land types that are no text", land("W", engine.Tapped(), ("Meadow",)), "Odd Land"),
            ("an entry rule it does not know", land("W", "tapped"), "Odd Land"),
            ("a land that needs a commander never cast", {"casts_commander": False}, "Hall"),
            ("a land that needs the commander, not filled in", land("W", engine.NeedsCommander), "Odd Land"),
            ("an entry rule not filled in", land("W", engine.Tapped), "Odd Land"),
            *((f"{rule.__name__} of {number!r}", land("W", rule(number)), "Odd Land")
              for rule in (engine.NeedsOtherLands, engine.AtMostOtherLands)
              for number in ("2", 0, True)),
            *((f"{number!r} needed lands", land("W", engine.NeedsLand("Meadow", number)), "Odd Land")
              for number in ("2", 0, True)),
            ("needed land types that are no text", land("W", engine.NeedsLand(frozenset({"Meadow"}))), "Odd Land"),
            ("no needed land type", land("W", engine.NeedsLand("")), "Odd Land"),
            ("a needed land type no land has", land("W", engine.NeedsLand("Medow")), "Odd Land"),
            ("a second needed land type no land has", land("W", engine.NeedsLand("Meadow Medow")), "Odd Land"),
            *((f"land types {types!r} needed in the hand", land("W", engine.NeedsInHand(types)), "Odd Land")
              for types in ("", " ", "Medow", "Meadow Medow", "Field", ("Meadow",), None)),
            *((f"richer mana {makes!r} of a land that makes {{W}}", land("W", richer=(makes, meadow)),
               "Odd Land: richer=")
              for makes in ("W", "W ", " W", "G", "C", "WU", "WG WG", "WWG", "WC", "", " ", ("W", "G"), None)),
            ("richer mana of the same two colours", land("WG", richer=("GW", meadow)), "Odd Land: richer="),
            *((f"richer mana {makes!r} of a land that makes {{C}}", land("C", richer=(makes, meadow)),
               "Odd Land: richer=")
              for makes in ("C", "C ", "WC", "C C", "U", "", "G\t", "\tG", "G\n", "G ", " WG")),
            ("richer mana of a land that copies", land(engine.Copies(), richer=("WG", meadow)), "Odd Land: richer="),
            *((f"richer mana while {condition!r}", land("W", richer=("WG", condition)), "Odd Land: richer=")
              for condition in (engine.Untapped(), engine.NeedsOtherLands(2), engine.NeedsLand, "Meadow", None,
                                engine.NeedsLand("Medow"), engine.NeedsLand(""), engine.NeedsLand("Meadow", 0),
                                engine.NeedsInHand("Meadow"), engine.NeedsArtifact,
                                engine.EnteredOrLand, *map(engine.EnteredOrLand, (
                                    "", " ", "Medow", "Meadow Medow", "Field", ("Meadow",), None, "Meadow ", " Meadow",
                                    "Meadow  Marsh")))),
            *((f"richer mana given as {richer!r}", land("W", richer=richer), "Odd Land: richer=")
              for richer in ("WG", ("WG",), ["WG", meadow], ("WG", meadow, 1), (), False)),
            *((f"another face that makes {back!r}, beside a front of {front!r}", beside(no_copies, front, back=back),
               "Odd Land: back=")
              for front, backs in (("W", ("W", "C", "U", "GG", "GC", "G G", "G ", " G", " ", ("G",), None, False, 0)),
                                   ("WG", ("W", "G", "GW")), ("C", ("C", "U")))
              for back in backs),
            *((f"another face on a land with {field}", beside(no_copies, "W", back="G", **{field: value}),
               "Odd Land: back=") for field, value in (
                ("types", "Meadow"),
                ("richer", ("WG", meadow)),
                ("grants", ("Marsh", "G")))),
            ("another face on a land that makes nothing until its condition holds", beside(
                no_copies, "", back="G", richer=("WG", meadow)), "Odd Land: back="),
            ("another face on a land with only_for", beside(
                {name: card for name, card in no_copies.items() if name != "Well"} | {"Bog": no_grant["lands"]["Bog"]},
                "W", back="G", only_for=engine.OnlyFor("G", "Elf")), "Odd Land: back="),
            *((f"a land that is a creature: {mark!r}", land("W", creature=mark), "Odd Land: Land(makes=")
              for mark in (1, 0, "yes", None)),
            *((f"a land that is a creature with {label}", facts, "Odd Land: creature=True is not read beside richer")
              for label, facts in (
                ("richer mana", land("W", richer=("WG", meadow), creature=True)),
                ("no mana until its condition holds", land("", richer=("WG", meadow), creature=True)),
                ("another face", beside(no_copies, "W", back="G", creature=True)),
                ("a mana for each land", beside(no_copies, engine.PerType("W", "Meadow"), creature=True)),
                ("the mana it copies", land(engine.Copies(), creature=True)))),
            ("a land that is a creature with two mana", beside(no_grant["lands"], "W G", creature=True),
             "Odd Land: creature=True is not read beside richer, copied, counted or more than one mana"),
            *((f"a land that is a creature beside {label}", {
                "lands": {"Field": self.GOOD["lands"]["Field"], "Odd Land": engine.Land("W", creature=True)},
                **no_deploys, "creatures": {}, **change},
               f"Odd Land: creature=True is not read beside {counting}: these counts read no land")
              for label, counting, change in (
                ("a creature that counts a kind", "Elder", {"creatures": {"Elder": engine.Creature("G", per="Elf")}}),
                ("a card that gives a kind a tap", "Keeper", {"creatures": {"Keeper": engine.GivesTap("G", "Elf")}}),
                ("a creature of the creatures' colours", "Tender", {"creatures": {"Tender": engine.CreatureColours()}}),
                ("a commander that costs less for each creature", "commander_less", {
                    "creatures": {"Druid": engine.Creature("G")}, **less("{1}", ("Druid",))}),
                ("a commander taken to cost less", "commander_less", less("{1}", (), (1,))),
                ("a deployed kind, no figure asked for", "deploys='Creature'", {"deploys": "Creature"}),
                ("a deployed kind of its own", "deploys='Dryad'", {"deploys": "Dryad"}),
                ("the cards of a kind out", "deploys='Elf'", {
                    "deploys": "Elf", "figures": {"elves": engine.Figure.KIND_OUT}}),
                ("the commander and a card of a kind", "deploys='Elf'", {
                    "deploys": "Elf", "figures": {"ready": engine.Figure.COMMANDER_AND_KIND}}),
                ("each of them", "Elder and Tender and commander_less and deploys='Elf'", {
                    "creatures": {"Elder": engine.Creature("G", per="Elf"), "Tender": engine.CreatureColours()},
                    "deploys": "Elf", **less("{1}", ("Elder",))}))),
            *((f"a land that gives up {count!r} lands", beside(givers, "W", gives_up=count),
               f"Odd Land: gives_up={count!r} is not read: it is a whole number of lands, on a land with no types and "
               "no other face, in a deck where no land copies, grants a type, makes a mana for each land of a type, "
               "converts mana or has richer mana")
              for count in (-1, 2.0, "2", True, False, None, (2,))),
            *((f"a land that gives up lands {label}", facts, "Odd Land: gives_up=1 is not read") for label, facts in (
                ("that a search finds", beside(givers, "W", gives_up=1, types="Meadow")),
                ("with another face", beside(givers, "W", gives_up=1, back="G")),
                ("beside one that copies", beside({**givers, "Mirror": self.GOOD["lands"]["Mirror"]}, "W",
                                                  gives_up=1)),
                ("beside one that grants a type", beside({**givers, "Well": self.GOOD["lands"]["Well"]}, "W",
                                                         gives_up=1)),
                ("beside one that asks how it stands", beside({**givers, "Gate": engine.Land(
                    "C", richer=("WG", engine.EnteredOrLand("Meadow")))}, "W", gives_up=1)),
                *((f"beside the {name}, richer by the cards out", beside(
                    {**givers, name: self.GOOD["lands"][name]}, "W", gives_up=1))
                  for name in ("Verge", "Forge")),
                ("beside one that converts a mana", beside({**givers, "Barn": self.GOOD["lands"]["Barn"]}, "W",
                                                           gives_up=1)),
                ("beside one that makes a mana for each land of a type", beside({**givers, "Coffer": engine.Land(
                    engine.PerType("G", "Meadow", less=2))}, "W", gives_up=1)))),
            *((f"a land that gives up lands before a land that is {later!r}", {"lands": {
                **givers, "Lotus": lotus, "Odd Land": later}}, "Odd Land: ")
              for later in ("Meadow", None, *(engine.Land("W", richer=richer) for richer in ("WG", ("WG", None))))),
            *((f"a land given up as {number!r}", beside({**givers, "Lotus": lotus}, "C", given_up_as=number),
               f"Odd Land: given_up_as={number!r} is not read: it is a whole number of mana, 1 or more and not what "
               "the land always makes, on a land that is still out at a later land drop, in a deck where a land gives "
               "up others")
              for number in (0, -1, 2.0, "2", True, False, (2,), 1)),
            *((f"a land of {makes!r} given up as the mana it makes", beside(
                {**givers, "Lotus": lotus}, makes, given_up_as=number),
               f"Odd Land: given_up_as={number} is not read")
              for makes, number in (("W G", 2), ("C C C", 3))),
            ("a land given up as a number, gone before another land drop", beside(
                {**givers, "Lotus": lotus}, "C", turns=2, given_up_as=2), "Odd Land: given_up_as=2 is not read"),
            ("a land given up as a number, its mana counted, before one that gives up others", {"lands": {
                **givers, "Odd Land": engine.Land(engine.PerType("W", "Meadow"), given_up_as=1), "Lotus": lotus}},
             "Lotus: gives_up=2 is not read"),
            ("a land given up as a number where none gives up lands", beside(givers, "C", given_up_as=2),
             "Odd Land: given_up_as=2 is not read"),
            *((f"a card that adds {makes!r} to a tap", adds(makes=makes), "Odd Rock: AddsToTaps(")
              for makes in ("W", "C C", "C ", " C", "WC", "WG", "", " ", ("C",), None)),
            *((f"a card that adds to a tap with {field}", adds(**{field: value}),
               "is not read: it adds C, is neither used up, tapped nor with a condition, and no land of the deck "
               "copies or grants a type or makes C beside a colour, no card converts mana, and no mana is richer or "
               "for spells of a kind")
              for field, value in (
                ("once", True), ("tapped", True), ("needs", engine.NeedsCommander()))),
            *((f"a card that adds to a tap beside {label}", facts, "Odd Rock: AddsToTaps(") for label, facts in (
                *((f"the {name}", adds(lands={**givers, name: self.GOOD["lands"][name]}))
                  for name in ("Mirror", "Well", "Verge", "Forge", "Barn", "Cairn")),
                ("a rock that converts a mana", {**adds(), "rocks": {
                    "Odd Rock": engine.AddsToTaps("{5}", "C"), "Seal": engine.Rock("{2}", "", converts=sieve)}}),
                ("a land that asks how it stands", adds(lands={**givers, "Gate": engine.Land(
                    "C", richer=("WG", engine.EnteredOrLand("Meadow")))})),
                ("mana for a kind alone", adds(creatures={"Monk": engine.Creature("W", spent_on="Elf")})),
                ("a land's mana for a kind", adds(lands={**givers, "Core": engine.Land(
                    "C", only_for=engine.OnlyFor("G", "Elf"))})),
                ("a creature's mana for a kind", adds(creatures={"Halfling": engine.Creature(
                    "C", only_for=engine.OnlyFor("G", "Elf"))})))),
            *((f"a card that adds to a tap at the cost {cost!r}", adds(cost=cost),
               f"Odd Rock: {cost!r} is no mana cost") for cost in (2, None, "", " {2}")),
            *((f"a rock of {makes!r} that needs the commander, {where} a card that adds to a tap", {
                "lands": givers, "rocks": dict(rocks)}, "is not read beside a card that adds to each tap for C")
              for makes in ("C", "W C") for where, rocks in (
                  ("before", (("Odd Rock", engine.Rock("{0}", makes, needs=engine.NeedsCommander())),
                              ("Monument", engine.AddsToTaps("{5}", "C")))),
                  ("after", (("Monument", engine.AddsToTaps("{5}", "C")),
                             ("Odd Rock", engine.Rock("{0}", makes, needs=engine.NeedsCommander())))))),
            ("a card that adds to a tap, not filled in", {"rocks": {"Odd Rock": engine.AddsToTaps}}, "Odd Rock"),
            ("another face on a land that copies", beside(no_copies, engine.Copies(), back="G"), "Odd Land: back="),
            ("another face on a land that makes a mana for each land", beside(
                no_copies, engine.PerType("W", "Meadow"), back="G"), "Odd Land: back="),
            ("a land that copies beside a mana for each land", {"lands": {
                **self.GOOD["lands"], "Odd Land": engine.Land(engine.PerType("W", "Meadow"))}},
             "Copies() is not read beside a land that makes a mana for each land of a type"),
            ("a land that makes a mana for each land, not filled in", beside(no_copies, engine.PerType),
             "Odd Land: Land(makes="),
            *((f"a land that makes {makes}", beside(no_copies, makes), "is not read: it is one mana of the deck, "
               "with no blanks, land types of the deck, one blank between them, and how many less, 0 or more")
              for makes in (*(engine.PerType(mana, "Meadow") for mana in (
                  "", " ", "W ", " W", "U", "WU", "WC", "WW", "W G", ("W",), None, engine.Copies())),
                            *(engine.PerType("W", types) for types in (
                                "", " ", "Meadow ", " Meadow", "Meadow  Marsh", "Medow", "Meadow Medow", "Field",
                                ("Meadow",), None)),
                            *(engine.PerType("W", "Meadow", less) for less in ("2", -1, 2.0, True, None)))),
            # The types it counts are looked for on every land, each a land by then.
            *((f"a mana for each land on a land of types {types!r}", beside(
                no_copies, engine.PerType("W", "Meadow"), types=types), "Odd Land: Land(makes=")
              for types in (("Meadow",), None, 3)),
            *((f"a mana for each land before a land that is {later!r}", {"lands": {
                "Shrine": engine.Land(engine.PerType("W", "Meadow")), "Odd Land": later}}, "Odd Land: ")
              for later in ("Meadow", None, engine.Land("W", types=("Meadow",)), engine.Land("W", types=None))),
            *((f"{made} that makes a mana for each land of a type", facts, "Odd ") for made, facts in (
                ("a rock", rock("{1}", engine.PerType("W", "Meadow"))),
                ("a creature", creature(engine.PerType("W", "Meadow"))))),
            *((f"a land that makes a mana for each land, with {field}", beside(
                no_copies, engine.PerType("W", "Meadow"), **{field: value}), f"Odd Land: {field}=")
              for field, value in (("richer", ("WG", meadow)), ("converts", sieve),
                                   ("only_for", engine.OnlyFor("G", "Elf")))),
            # An ability that takes a mana: what it takes, what it makes, then
            # what does not go with it.
            *((f"a {card} that converts by {converts!r}", facts, said + "it takes one mana, {1} or a hybrid symbol "
               "with a colour of the deck, and makes mana of the deck, one blank between two and no other")
              for converts in (
                  *(engine.Conversion(takes, "W G") for takes in (
                      "", " ", "1", "{2}", "{0}", "{X}", "{C}", "{W}", "{U/R}", "{2/W}", "{W/P}", "{G/W/P}", "{C/W}",
                      "{1}{1}", "{G/W}{1}", " {1}", "{1} ", "{G/W}\n", ("{1}",), None, 1)),
                  *(engine.Conversion("{1}", makes) for makes in (
                      "", " ", "U", "WU", "WC", "WW", "W  G", " W", "W ", "W\tG", ("W", "G"), None)),
                  "{1}", ("{1}", "W G"), engine.Conversion, True, False, ())
              for card, facts, said in (
                  ("land", land("C", converts=converts), f"Odd Land: converts={converts!r} is not read: "),
                  ("rock", rock("{2}", "C", converts=converts), "is not read: "))),
            *((f"a land that converts a mana with {field}", beside(no_copies_no_grant, "W", **{
                "converts": sieve, field: value}), "Odd Land: ") for field, value in (
                  ("richer", ("WG", meadow)), ("back", "G"), ("only_for", engine.OnlyFor("G", "Elf")),
                  ("pays_life", True), ("creature", True), ("turns", 3), ("grants", ("Marsh", "G")),
                  ("gives_up", 1), ("given_up_as", 2))),
            *((f"a land of {makes!r} that converts a mana", beside(no_copies_no_grant, makes, converts=sieve),
               "Odd Land: ") for makes in ("W G", "C C", " ", "U", engine.PerType("W", "Meadow"), engine.Copies())),
            ("a creature that adds to lands beside a land that makes nothing alone", {
                "lands": {**givers, "Odd Land": engine.Land("", converts=sieve)},
                "creatures": {"Ghast": engine.AddsToLands("G", "Meadow")}},
             "is not read beside a land that converts a mana and makes none by itself"),
            *((f"a rock that converts a mana with {field}", rock("{2}", makes, converts=sieve, **{field: value}),
               "Odd Rock: Rock(") for makes in ("", "C") for field, value in (
                  ("once", True), ("tapped", True), ("needs", engine.NeedsCommander()))),
            *((f"a {card} whose ability has no tap", facts, "is not read: it takes one mana") for card, facts in (
                ("land", land("C", converts=engine.Conversion("{1}", "W", taps=False))),
                ("rock", rock("{2}", "C", converts=engine.Conversion("{1}", "W", taps=False))))),
            *((f"a creature that {label}", creature(*facts, converts=converts, **more),
               "Odd Druid: Creature(") for label, facts, converts, more in (
                ("converts a mana by a tap", ("",), engine.Conversion("{1}", "W"), {}),
                ("converts with taps=1", ("",), engine.Conversion("{1}", "W", taps=1), {}),
                ("converts with taps=0", ("",), engine.Conversion("{1}", "W", taps=0), {}),
                ("takes two mana", ("",), engine.Conversion("{2}", "W", taps=False), {}),
                ("makes another colour of it", ("",), engine.Conversion("{1}", "U", taps=False), {}),
                ("converts by no Conversion", ("",), "{1}", {}),
                ("converts by a Conversion not filled in", ("",), engine.Conversion, {}),
                ("makes mana beside a conversion", ("G",), untapped, {}),
                ("counts a kind beside a conversion", ("", "Elf"), untapped, {}),
                *((f"has {field} beside a conversion", ("",), untapped, {field: value}) for field, value in (
                    ("one_colour", True), ("grows", True), ("spent_on", "Elf"),
                    ("only_for", engine.OnlyFor("G", "Elf")))))),
            *((f"a card that gives {kind!r} a tap for {makes!r}", {"creatures": {
                "Odd Druid": engine.GivesTap(makes, kind)}}, "Odd Druid: GivesTap(") for makes, kind in (
                  *((makes, "Bee") for makes in ("", " ", "U", " G", "G ", "G  W", ("G",), None)),
                  *(("G", kind) for kind in ("", " ", "Bee Elf", " Bee", ("Bee",), None)))),
            ("a card that gives a tap not filled in", {"creatures": {"Odd Druid": engine.GivesTap}}, "Odd Druid"),
            ("two cards that give a tap", {"creatures": {
                "Odd Druid": engine.GivesTap("G", "Bee"), "Keeper": engine.GivesTap("W", "Elf")}},
             "Odd Druid and Keeper: one card alone can give creatures a tap for mana"),
            *((f"a creature that adds {makes!r} to lands of {types!r}", {"creatures": {
                "Odd Druid": engine.AddsToLands(makes, types)}}, "is not read: it adds mana of the deck to land types "
               "of the deck, one blank between two mana or two types and no other")
              for makes, types in (*((makes, "Meadow") for makes in (
                  "", " ", "G ", " G", "G  W", "U", "WU", "WC", ("G",), None)),
                                   *(("G", types) for types in (
                                       "", " ", "Meadow ", " Meadow", "Meadow  Marsh", "Medow", "Meadow Medow",
                                       "Field", ("Meadow",), None)))),
            ("a creature that adds to lands not filled in", {"creatures": {"Odd Druid": engine.AddsToLands}},
             "Odd Druid"),
            *((f"an Aura that adds {makes!r} to a land of {types!r}", aura(makes, types), "is not read: it adds mana "
               "of the deck to one land out of the types of the deck's it enchants, one blank between two mana or two "
               "types and no other; each land that has one of them makes mana by itself; it, and each "
               "land in a deck that grants one, stays out and converts no mana; and no land of the deck gives up "
               "others")
              for makes, types in (*((makes, "Meadow") for makes in (
                  "", " ", "G ", " G", "G  W", "U", "WU", "WC", ("G",), None)),
                                   *(("G", types) for types in (
                                       "", " ", "Meadow ", " Meadow", "Meadow  Marsh", "Medow", "Meadow Medow",
                                       "Field", ("Meadow",), None)))),
            ("an Aura not filled in", {"creatures": {"Odd Vine": engine.LandAura}}, "Odd Vine"),
            *((f"an Aura for a land that {label}", {
                "lands": {**no_copies, "Odd Land": odd}, "searches": {}, **aura("G", "Meadow")},
               "Odd Vine: LandAura(") for label, odd in (
                ("makes nothing until its condition holds", engine.Land(
                    "", types="Meadow", richer=("WG", engine.NeedsArtifact()))),
                ("makes a mana for each land", engine.Land(engine.PerType("W", "Marsh"), types="Meadow")),
                ("converts a mana", engine.Land("G", types="Meadow", converts=sieve)),
                ("leaves", engine.Land("W", types="Meadow", turns=3)))),
            *((f"an Aura for a type that a land out grants, {which} leaving", {
                "lands": {**givers, "Dune": engine.Land("W", turns=dune),
                          "Well": engine.Land("G", grants=("Marsh", "G"), turns=well)}, **aura("G", "Marsh")},
               "Odd Vine: LandAura(")
              for which, dune, well in (("a land that is given it", 2, None), ("the one that grants it", None, 2))),
            ("an Aura for a type that a land out grants to one that converts a mana", {
                "lands": {**givers, "Well": engine.Land("G", grants=("Marsh", "G")), "Dune": engine.Land(
                    "C", converts=sieve)}, **aura("W", "Marsh")}, "Odd Vine: LandAura("),
            ("an Aura beside a land that gives up others", {"lands": {**givers, "Lotus": lotus}, **aura("G", "Meadow")},
             "Odd Vine: LandAura("),
            ("an Aura for a land that copies", {"lands": {**self.GOOD["lands"], "Odd Land": engine.Land(
                engine.Copies(), types="Meadow")}, **aura("G", "Meadow")}, "Odd Vine: LandAura("),
            ("an Aura among the creatures that take from the commander's cost", {
                "creatures": {"Odd Vine": engine.LandAura("G", "Meadow")}, **less("{1}", ("Odd Vine",))},
             "commander_less="),
            *((f"a granted type {kind!r}", land("W", grants=(kind, "G")), "Odd Land: grants=")
              for kind in ("Medow", "Basic", "Meadow Marsh", " Marsh", "", ("Marsh",), None)),
            *((f"a granted type that brings {colour!r}", land("W", grants=("Marsh", colour)), "Odd Land: grants=")
              for colour in ("C", "U", "WG", "G G", "G ", "", " ", None)),
            *((f"a grant given as {grants!r}", land("W", grants=grants), "Odd Land: grants=")
              for grants in ("Marsh", ("Marsh",), ["Marsh", "G"], ("Marsh", "G", "W"), (), False)),
            *((f"a land out for {turns!r} turns", land("W", turns=turns), f"Odd Land: turns={turns!r} is not read: "
               "it is a whole number of turns, 2 or more and at most the 10 of a game")
              for turns in (0, -1, 1, 11, 2.0, "2", True, False, (2,))),
            ("a land never played, not filled in", {"lands": {
                **self.GOOD["lands"], "Odd Land": engine.NeverPlayed}}, "Odd Land: <class"),
            *((f"searches as held: {value!r}", {"searches_as_held": value, "searches": two_maps},
               f"searches_as_held={value!r} is not read: it is True or False, and True for a deck of two searches or "
               "more that has no cast_order") for value in (1, 0, "yes", None)),
            ("searches as held of a deck with one search", {"searches_as_held": True}, "searches_as_held=True"),
            ("searches as held beside an order of casts", {
                "searches_as_held": True, "searches": two_maps, "cast_order": (*ordered, "Chart")},
             "searches_as_held=True"),
            ("a land that needs an artifact to enter untapped", land("W", engine.NeedsArtifact()), "Odd Land"),
            ("a rock that is no Rock", {"rocks": {"Odd Rock": SimpleNamespace(cost="{1}", makes="C")}}, "Odd Rock"),
            ("a rock of another colour", rock("{1}", "WU"), "Odd Rock"),
            ("a rock with no mana", rock("{1}", ""), "Odd Rock"),
            ("a rock whose mana is no text", rock("{1}", ["C"]), "Odd Rock"),
            *((f"a rock that needs {needs!r}", rock("{1}", "W", needs=needs), "Odd Rock")
              for needs in (engine.NeedsCommander, engine.Untapped(), meadow, "commander", True, False)),
            *((f"a rock whose {field} is {mark!r}", rock("{1}", "W", **{field: mark}), "Odd Rock")
              for field in ("once", "tapped") for mark in (1, 0, "yes", None)),
            *((f"a rock published among {where!r}", rock("{1}", "W", published=where), "Odd Rock")
              for where in ("rocks", engine.Category.LANDS, engine.Category, True, None)),
            ("a rock used up that enters tapped", rock("{0}", "W", once=True, tapped=True), "Odd Rock"),
            ("a rock that waits and enters tapped", rock("{0}", "W", needs=engine.NeedsCommander(), tapped=True),
             "Odd Rock"),
            ("a rock used up that waits", rock("{0}", "W", needs=engine.NeedsCommander(), once=True), "Odd Rock"),
            ("a rock that needs a commander never cast", {"casts_commander": False, "lands": {
                "Field": self.GOOD["lands"]["Field"]}}, "Mox"),
            ("a rock cost it does not read", rock("{S}", "W"), "{S}"),
            ("a rock cost that is no text", rock(2, "W"), "Odd Rock: 2 is no mana cost"),
            ("a rock cost of two other colours", rock("{U/R}", "W"), "{U/R}"),
            ("a blank rock cost", rock("", "W"), "Odd Rock"),
            ("a rock cost without braces", rock("1", "W"), "Odd Rock"),
            ("a rock cost of two halves", rock("{1//2}", "W"), "Odd Rock"),
            ("a rock cost with {X}", rock("{X}", "W"), "Odd Rock"),
            ("a search that is no LandSearch", {"searches": {"Odd Map": SimpleNamespace(
                finds="Meadow", goes=to_hand)}}, "Odd Map"),
            ("a destination it does not know", search("Meadow", ("hand",)), "Odd Map"),
            ("no destination", search("Meadow", ()), "Odd Map"),
            ("destinations that can be changed", search("Meadow", [engine.Goes.HAND]), "Odd Map"),
            ("a search for a land type no land has", search("Isle", to_hand), "Odd Map"),
            ("a search whose second land type no land has", search("Meadow Isle", to_hand), "Odd Map"),
            ("a search for no land type", search("", to_hand), "Odd Map"),
            ("a search that can find a land that converts a mana", {"searches": {
                "Odd Map": engine.LandSearch("Marsh", to_hand)}, "lands": {
                    **self.GOOD["lands"], "Odd Land": engine.Land("C", types="Marsh", converts=sieve)}},
             "Odd Map is not read beside Odd Land: "),
            ("a search for a land by its name", search("Field", to_hand), "Odd Map"),
            ("a creature that is no Creature", {"creatures": {"Odd Druid": SimpleNamespace(makes="W")}}, "Odd Druid"),
            ("a creature of another colour", {"creatures": {"Odd Druid": engine.Creature("U")}}, "Odd Druid"),
            ("a creature with no mana", {"creatures": {"Odd Druid": engine.Creature("")}}, "Odd Druid"),
            ("a card that is a land and a rock", {"rocks": {"Field": engine.Rock("{1}", "W")}}, "Field"),
            ("a card that is a land and a search", {"searches": {"Field": engine.LandSearch("Meadow", to_hand)}},
             "Field"),
            ("a card that is a rock and a search", {"searches": {"Stone": engine.LandSearch("Meadow", to_hand)}},
             "Stone"),
            ("a card that is a rock and a creature", {"creatures": {"Stone": engine.Creature("W")}}, "Stone"),
            ("a card that is a creature and a reducer", {"reducers": {"Druid": "{1}"}}, "Druid"),
            ("a card that is a reducer and deployed for mana", {"deployed_mana": {"Banner": "C"}}, "Banner"),
            ("a land that copies not filled in", land(engine.Copies), "Odd Land"),
            ("a fetch land that finds a type no land has", fetch("Isle"), "Odd Land"),
            ("a fetch land whose second type no land has", fetch("Meadow Isle"), "Odd Land"),
            ("a fetch land that finds no type", fetch(""), "Odd Land"),
            ("a fetch land that finds a land by its name", fetch("Field"), "Odd Land"),
            ("a fetch land whose types are no text", fetch(("Meadow",)), "Odd Land"),
            *((f"a find untapped from {number!r} lands", fetch("Meadow", number), "Odd Land")
              for number in ("4", 0, True)),
            *((f"a fetch land that beholds {kind!r}", fetch("Meadow", beholds=kind), "Odd Land: Fetch(")
              for kind in ("Elf Druid", " Elf", " ", None, ("Elf",))),
            *((f"a land whose {field} is {mark!r}", beside(no_grant["lands"], "C", **{
                "only_for": engine.OnlyFor("G", "Elf"), field: mark}), "Odd Land: Land(makes=")
              for field in ("pays_life", "placed_as_colourless") for mark in (1, 0, "yes", None)),
            *((f"a land of {makes!r} placed as colourless, no mana of it for a kind", land(
                makes, placed_as_colourless=True), "Odd Land: placed_as_colourless=True is not read: it is for a land "
               "with mana for spells of a kind (only_for) or an ability that takes a mana (converts)")
              for makes in ("C", "W", "WG")),
            *((f"a creature that counts {kind!r}", creature("G", kind), "Odd Druid")
              for kind in ("Elf Druid", " Elf", " ", None, ("Elf",))),
            ("facts of a creature that makes no mana", {"creatures": {"Odd Druid": engine.ManaCreature()}},
             "Odd Druid"),
            *((f"an order of casts that is {order!r}", {"cast_order": order}, "cast_order=")
              for order in (list(ordered), "Map", None, False, ordered[1:], (*ordered, "Map"), (*ordered[1:], "Stone"),
                            (*ordered[1:], "Mop"), (*ordered, "Mop"), (*ordered, "Field"), (*ordered, "Banner"),
                            (*ordered[1:], "Map "), (*ordered[1:], 3), (*ordered[1:], ["Map"]))),
            *((f"a cost per creature that is {value!r}", {"commander_less": value}, "commander_less=")
              for value in ("{1}", ("{1}", ("Druid",)), engine.LessPerCreature, False)),
            *((f"{off!r} less for each creature", less(off, ("Druid",)), "commander_less=")
              for off in ("", " ", "1", "{0}", "{0}{0}", "{X}", "{G/W}", "{W/P}", "{C}", "{U}", "{1} ", None, 1)),
            *((f"creatures counted that are {names!r}", less("{1}", names, (1,)), "commander_less=")
              for names in (["Druid"], "Druid", ("Nobody",), ("Stone",), ("Druid", "Druid"), ("Druid ",), (3,),
                            (["Druid"],), None)),
            *((f"creatures assumed that are {numbers!r}", less("{1}", ("Druid",), numbers), "commander_less=")
              for numbers in ([0, 1], 1, None, (1.0,), (-1,), (1, -1), (True,), ("1",), (None,), (0,), (0, 0),
                              (1,) * 11)),
            ("a cost per creature that counts none", less("{1}", ()), "commander_less="),
            *((f"a one-colour mark that is {mark!r}", creature("GW", "Elf", mark), "Odd Druid")
              for mark in (1, 0, "yes", None)),
            ("mana of one colour and colourless mana", creature("GW C", "", True), "Odd Druid"),
            ("colourless mana of one colour", creature("C C", "", True), "Odd Druid"),
            ("mana of one colour out of different ones", creature("GW G", "", True), "Odd Druid"),
            ("two cards whose mana is of one colour", {"creatures": {
                "Druid": engine.Creature("GW", "Elf", True), "Odd Druid": engine.Creature("GW GW", "", True)}},
             "Druid and Odd Druid: of the cards whose mana is all of one colour, one alone can have mana for any "
             "spell"),
            *((f"a creature that grows: {mark!r}", creature("G", grows=mark), f", grows={mark!r}, ")
              for mark in (1, 0, "yes", None)),
            *((f"mana {makes!r} of a creature with {facts}", creature(makes, **facts),
               "Odd Druid: Creature(") for facts in ({"grows": True}, {"spent_on": "Elf"})
              for makes in ("G ", " G", "G  W")),
            ("a creature that counts a kind and grows", creature("G", "Elf", grows=True), "Odd Druid: Creature("),
            *((f"mana for spells of the kind {kind!r} alone", creature("G", spent_on=kind), "Odd Druid: Creature(")
              for kind in (" ", "Elf ", " Elf", "Elf  Druid", ("Elf",), None, False, True)),
            *((f"{made} whose mana is for {only!r}", {**no_grant, table: {
                **{**self.GOOD, **no_grant}[table], "Odd Card": card(only)}},
               "Odd Card: only_for=")
              for made, table, card in (
                  ("a land", "lands", lambda only: engine.Land("C", only_for=only)),
                  ("a creature", "creatures", lambda only: engine.Creature("C", only_for=only)))
              for only in ("G", ("G", "Elf"), engine.OnlyFor, True, False,
                           *(engine.OnlyFor(makes, "Elf") for makes in ("", " ", "C", "GC", "U", "GU", "GG", "W G",
                                                                        " G ", "G ", " G", ("G",), None)),
                           *(engine.OnlyFor("G", kind) for kind in ("", " ", "Elf ", " Elf", "Elf  Druid", ("Elf",),
                                                                    None)))),
            *((f"a land of {makes!r} whose mana is for {only!r}", {"lands": {
                **no_grant["lands"], "Odd Land": engine.Land(makes, only_for=only)}}, "Odd Land: only_for=")
              for makes, only in (("G", engine.OnlyFor("G", "Elf")), ("W", engine.OnlyFor("C", "Elf")),
                                  ("WG", engine.OnlyFor("G", "Elf")))),
            *((f"a creature of {makes!r} whose mana is for a kind", {"creatures": {
                "Odd Druid": engine.Creature(makes, only_for=engine.OnlyFor("G", "Elf"))}}, "Odd Druid: only_for=")
              for makes in ("C C", "WG")),
            # Read as it is, refused for what stands beside it, which the refusal says.
            *((f"mana for a kind {label}", facts, "that card's mana is not richer, copied, counted by a kind, of one "
               "colour, growing or spent on a kind alone, nor a land's in a deck where a land grants a type")
              for label, facts in (
                ("on a land that copies", {"lands": {**no_grant["lands"], "Odd Land": engine.Land(
                    engine.Copies(), only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a land with richer mana", {"lands": {**no_grant["lands"], "Odd Land": engine.Land(
                    "W", richer=("WG", engine.NeedsLand("Meadow")), only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a land that makes nothing until its condition is met", {"lands": {
                    **no_grant["lands"], "Odd Land": engine.Land("", richer=("WG", engine.NeedsArtifact()),
                                                                 only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a creature that counts a kind", {"creatures": {"Odd Druid": engine.Creature(
                    "W", per="Elf", only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a creature of one colour", {"creatures": {"Odd Druid": engine.Creature(
                    "W", one_colour=True, only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a creature that grows", {"creatures": {"Odd Druid": engine.Creature(
                    "W", grows=True, only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a creature whose mana is for a kind alone", {"creatures": {"Odd Druid": engine.Creature(
                    "W", spent_on="Elf", only_for=engine.OnlyFor("G", "Elf"))}}),
                ("on a land beside one that grants a type", land("C", only_for=engine.OnlyFor("G", "Elf"))))),
            ("a creature of colours not filled in", {"creatures": {"Odd Druid": engine.CreatureColours}}, "Odd Druid"),
            *((f"{name} that is {kind!r}", {name: kind}, repr(kind)) for name in ("discounted", "deploys")
              for kind in ("Elf Dragon", " Elf", " ", None, ("Elf",))),
            ("an eminence on no kind", {**no_discount, "eminence": "{1}"}, "the eminence"),
            ("a reducer of no kind", {**no_discount, "reducers": {"Banner": "{1}"}}, "Banner"),
            *((f"an eminence of {off!r}", {"eminence": off}, "the eminence")
              for off in (" ", "1", "{X}", "{G/W}", "{W/P}", "{C}", "{U}", "{1} ", None, 1)),
            *((f"a reducer of {off!r}", {"reducers": {"Banner": off}}, "Banner")
              for off in ("", " ", "1", "{X}", "{G/W}", "{W/P}", "{C}", "{U}", None, 1)),
            ("mana of a card deployed for no kind", {**no_deploys, "deployed_mana": {"Relic": "C"}}, "Relic"),
            ("a deployed card of another colour", {"deployed_mana": {"Relic": "U"}}, "Relic"),
            ("a deployed card with no mana", {"deployed_mana": {"Relic": ""}}, "Relic"),
            ("a deployed card whose mana is no text", {"deployed_mana": {"Relic": ["C"]}}, "Relic"),
            *((f"a figure called {key!r}", {"figures": {key: engine.Figure.COMMANDER_NOW}}, str(key))
              for key in ("mana_by_turn", "g_by_turn", "zero_w_by_turn", "curve_out_games")),
            *((f"a figure called {key!r}", {"figures": {key: figure}}, f"{key!r} is no name of a figure")
              for key in ("", " ", "\t", " on top", "on top ", "on top\n", "on  top", 3, None)
              for figure in (engine.Figure.CREATURE_ON_TOP, engine.Figure.KIND_OUT, engine.PayoffsCast(1))),
            ("a figure it does not know", {"figures": {"payable": "COMMANDER_NOW"}}, "payable"),
            *((f"a creature on top given as {value!r}", {"figures": {"on top": value}}, "on top")
              for value in ("CREATURE_ON_TOP", engine.Figure, True, None)),
            *((f"a creature on top called {key!r}", {"figures": {key: engine.Figure.CREATURE_ON_TOP}}, str(key))
              for key in ("commander_by_turn",)),
            *((f"casts_commander that is {value!r}", {"casts_commander": value}, f"casts_commander={value!r}")
              for value in (1, 0, "yes", None)),
            *((f"payoffs that are {names!r}", {"payoffs": names, "figures": {}}, "payoffs=")
              for names in (["Spark"], "Spark", None)),
            *((f"a payoff called {name!r}", {"payoffs": ("Spark", name)}, repr(name)) for name in no_names),
            *((f"a card of the {table} called {name!r}", {table: {**self.GOOD[table], name: card}}, repr(name))
              for table, card in (("lands", engine.Land("W")), ("rocks", engine.Rock("{1}", "C")),
                                  ("searches", engine.LandSearch("Meadow", to_hand)),
                                  ("creatures", engine.Creature("G")), ("reducers", "{1}"), ("deployed_mana", "C"))
              for name in no_names),
            ("a payoff named twice", {"payoffs": ("Spark", "Flare", "Spark")}, "Spark"),
            *((f"a payoff that is in {table} too", {"payoffs": ("Spark", name)}, name) for table, name in (
                ("the lands", "Field"), ("the rocks", "Stone"), ("the searches", "Map"), ("the creatures", "Druid"),
                ("the reducers", "Banner"), ("the deployed cards", "Relic"))),
            *((f"a figure of {least!r} payoffs, out of two", {"figures": {"odd": engine.PayoffsCast(least)}}, "odd")
              for least in (0, -1, 3, 1.0, "1", None, True)),
            ("a figure of payoffs in a deck with none", {"payoffs": (), "figures": {"odd": engine.PayoffsCast(1)}},
             "odd"),
            ("a figure of payoffs not filled in", {"figures": {"odd": engine.PayoffsCast}}, "odd"),
            ("a figure of payoffs called as every deck's", {"figures": {"g_by_turn": engine.PayoffsCast(1)}},
             "g_by_turn"),
            *((f"{figure} with no kind deployed", {**no_deploys, "figures": {"odd": figure}}, "odd")
              for figure in (engine.Figure.KIND_OUT, engine.Figure.COMMANDER_AND_KIND)),
        )

    def test_a_deck_the_engine_cannot_play_is_refused(self):
        no_discount = {"discounted": "", "eminence": "", "reducers": {}}
        no_deploys = {"deploys": "", "deployed_mana": {},
                      "figures": {"payable": engine.Figure.COMMANDER_NOW, "all cast": engine.PayoffsCast(2),
                                  "on top": engine.Figure.CREATURE_ON_TOP}}
        # Blanks around a rock's or a creature's mana are not read (refused:
        # a land's, only_for, PerType, Conversion, AddsToLands).
        blanks = {"rocks": {**self.GOOD["rocks"], "Stone": engine.Rock("{1}", " C ")}}
        ordered = {"cast_order": ("Map", "Stone", "Druid", "Petal", "Elder", "Mox", "Tender")}
        # Mana for spells of a kind: a creature's beside a land that grants a
        # type, a land's with none; and a rock that enters tapped.
        halfling = {"creatures": {**self.GOOD["creatures"], "Halfling": engine.Creature(
            " C", only_for=engine.OnlyFor("G", "Legendary"))}}
        core = {"lands": {"Field": self.GOOD["lands"]["Field"], "Core": engine.Land(
            "W", only_for=engine.OnlyFor("WG", "Elf Creature"), placed_as_colourless=True),
                          "Trail": engine.Fetch("Meadow", untapped_from=None)}}
        sphere = {"rocks": {**self.GOOD["rocks"], "Sphere": engine.Rock("{3}", "WG", tapped=True)}}
        # A land of two faces and one that makes a mana for each land of a
        # type, where no land copies; a creature that adds to lands.
        no_copies = {name: card for name, card in self.GOOD["lands"].items() if name not in ("Mirror", "Glass")}
        faces = {"lands": {**no_copies, "Gate": engine.Land("W", back="G"),
                           "Barrens": engine.Land("C", engine.Tapped(), back="WG"),
                           "Shrine": engine.Land(engine.PerType("WG", "Meadow Marsh"), types="Meadow"),
                           "Coffer": engine.Land(engine.PerType("G", "Marsh", less=2))}}
        # Lands of two mana or three, where none grants a type.
        ungranted = {name: card for name, card in self.GOOD["lands"].items() if name != "Well"} | {
            "Bog": engine.Land("C", types="Marsh")}
        two = {"lands": {**ungranted, "Garth": engine.Land("W G", engine.Tapped()), "Slab": engine.Land("C C"),
                         "Field Three": engine.Land("W G W"), "Slab Three": engine.Land("C C C"),
                         "Dell": engine.Land("G C"), "Glen": engine.Land("G G", types="Meadow")}}
        # Lands that give up others, one that leaves itself, beside every other
        # fact a deck may have with them, lands never played included; a card
        # that adds to a tap for {C}.
        givers = {name: card for name, card in ungranted.items()
                  if name not in ("Mirror", "Glass", "Cairn") and not (card.richer or card.converts)}
        gives = {"lands": {**givers, "Lotus": engine.Land("W W W", engine.Tapped(), gives_up=2),
                           "Crater": engine.Land("C", engine.NeedsOtherLands(2), gives_up=1, turns=3),
                           "Fen": engine.Land("G", engine.NeedsLand("Meadow")), "Page": engine.NeverPlayed(),
                           "Saga": engine.Land("C", types="Marsh", turns=3, given_up_as=2),
                           "Delta": engine.Land("W G", turns=10, given_up_as=1)}}
        adds = {"lands": givers,
                "rocks": {**self.GOOD["rocks"], "Monument": engine.AddsToTaps("{5}", "C"),
                          "Obelisk": engine.AddsToTaps("{0}", "C", published=engine.Category.SPELLS)}}
        # Rocks that convert a mana, beside mana for a kind alone; and where a
        # creature adds to lands, only lands with mana of their own.
        seal = {"rocks": {**self.GOOD["rocks"],
                          "Seal": engine.Rock("{2}", "", converts=engine.Conversion("{1}", "W G")),
                          "Prism": engine.Rock("{2}", "C", converts=engine.Conversion("{U/W}", "WG"),
                                               published=engine.Category.SPELLS)},
                "creatures": {"Monk": engine.Creature("G G", spent_on="Elf")}}
        paid = {name: card for name, card in self.GOOD["lands"].items() if name != "Ridge"}
        ghast = {"lands": paid,
                 "creatures": {**self.GOOD["creatures"], "Ghast": engine.AddsToLands("G C", "Meadow Marsh")}}
        # Constructed, with no game played. A land that is a creature, by itself
        # and beside its other facts, is not refused where no creatures or cards
        # of a kind are counted: beside a Forge that asks for an artifact, a
        # Sieve for a mana to pay, a Mirror that copies, a Ghast that adds to lands
        # and figures that read no such count.
        dryads = {**no_deploys, "creatures": {name: ghast["creatures"][name] for name in ("Druid", "Ghast")},
                  "lands": {**paid, "Dryad": engine.Land("G", types="Meadow", creature=True),
                            "Nymph": engine.Land("WG", engine.Tapped(), "Marsh", grants=("Marsh", "G"),
                                                 creature=True),
                            "Imp": engine.Land("C", creature=True)}}
        # A land that leaves on its second turn or its tenth, whatever else it
        # is, and lands
        # never played; and beside them, or a land that gives up others, or a
        # card that adds to a tap, or lands of three mana, what is read of an
        # Aura, a creature that grows, mana for a kind alone and a land that
        # asks how it stands.
        leaving = {"lands": {**self.GOOD["lands"], "Tale": engine.Land("W", turns=2),
                             "Epic": engine.Land("C", types="Marsh", grants=("Marsh", "G"), turns=10),
                             "Verse": engine.Land("W", richer=("WG", engine.NeedsLand("Meadow")), turns=2),
                             "Pool": engine.Land(engine.Copies(), turns=3),
                             "Page": engine.NeverPlayed(), "Leaf": engine.NeverPlayed()}}
        vine, sprout = engine.LandAura("G", "Meadow"), engine.Creature("G", grows=True)
        monk = engine.Creature("W G", spent_on="Elf")
        slab = {"Slab": engine.Land("W W W", types="Meadow"), "Page": engine.NeverPlayed()}
        tale = {"Tale": engine.Land("C", turns=2)}
        mixed = {
            "that leave": {"lands": {**givers, **tale, "Gate": engine.Land("C", richer=(
                "WG", engine.EnteredOrLand("Meadow")), turns=2)},
                           "creatures": {"Vine": vine, "Sprout": sprout, "Monk": monk}},
            "that give up others": {"lands": {**givers, **tale, "Lotus": engine.Land(
                "W W W", engine.Tapped(), gives_up=2), "Saga": engine.Land("C", given_up_as=2)},
                                    "creatures": {"Sprout": sprout, "Monk": monk}},
            "of three mana": {"lands": {**givers, **slab, "Gate": engine.Land("C", richer=(
                "WG", engine.EnteredOrLand("Meadow")))}, "creatures": {"Vine": vine, "Sprout": sprout, "Monk": monk}},
            "tapped for one more": {"lands": {**givers, **slab}, "rocks": {"Monument": engine.AddsToTaps("{5}", "C")},
                                    "creatures": {"Vine": vine, "Sprout": sprout}}}
        # A land whose other mana is there as it enters; an Aura; a creature
        # that grows; and beside it two whose mana is for a kind alone, one
        # card's of one colour.
        gated = {"lands": {**self.GOOD["lands"], "Gate": engine.Land("C", richer=("WG", engine.EnteredOrLand(
            "Meadow Marsh"))), "Strand": engine.Land("WG", types="Marsh")}, "creatures": {
                **self.GOOD["creatures"], "Vine": engine.LandAura("W G", "Meadow"),
                "Sprout": engine.Creature("G WG", grows=True)}}
        spent = {"creatures": {
            **self.GOOD["creatures"], "Sage": engine.Creature("WG WG", one_colour=True, spent_on="Elf Creature"),
            "Monk": engine.Creature("W C", grows=True, spent_on="Cleric"),
            "Channeler": engine.Creature("WG", "Elf", True),
            "Halfling": engine.Creature("C", only_for=engine.OnlyFor("G", "Legendary"))}}
        # A card that gives a tap, beside a creature that converts with none.
        given = {"creatures": {**self.GOOD["creatures"], "Keeper": engine.GivesTap("WG C", "Elf"), "Smith":
                               engine.Creature("", converts=engine.Conversion("{G/W}", "W C", taps=False))}}
        for label, change in (("as it is", {}), ("no kind discounted", no_discount), ("no kind deployed", no_deploys),
                              ("a tap given, and a conversion with none", given),
                              ("lands that are creatures", dryads),
                              ("lands that leave or stay in the hand", leaving),
                              ("a land that asks how it stands, an Aura and a creature that grows", gated),
                              ("mana for a kind alone", spent),
                              *((f"these beside lands {label}", facts) for label, facts in mixed.items()),
                              ("a creature's mana for a kind", halfling), ("a rock that enters tapped", sphere),
                              ("a land's mana for a kind", core), ("no commander named", {"commander": ""}),
                              ("two faces, and mana for each land", faces), ("rocks that convert a mana", seal),
                              ("a creature that adds to lands", ghast),
                              ("lands of two mana or three", two), ("lands that give up others", gives),
                              ("cards that add to a tap", adds),
                              ("blanks around its mana", blanks), ("its own order of casts", ordered),
                              *((f"{less}", {"commander_less": less}) for less in (
                                  engine.LessPerCreature("{1}{G}", ("Druid", "Tender"), (0, 3, 1) + (2,) * 7),
                                  engine.LessPerCreature("{2}", (), (1,)), engine.LessPerCreature("{2}", ("Elder",))))):
            with self.subTest("a deck the engine plays", deck=label):
                try:
                    engine.ManaDeck(**{**self.GOOD, **change})
                except ValueError as refused:
                    self.fail(f"refused: {refused}")
        for label, fault, said in self.faults():
            with self.subTest(label):
                with self.assertRaises(Exception) as refused:
                    engine.ManaDeck(**{**self.GOOD, **fault})
                self.assertIs(type(refused.exception), ValueError)
                self.assertIn("mana_simulation_probe_deck: ", str(refused.exception))
                self.assertIn(said, str(refused.exception))

    def test_a_hybrid_cost_with_one_colour_of_the_deck_is_played(self):
        # Made up: a deck of {W} whose commander and Stone cost {G/W} each.
        # T1: the Field's {W} would pay the commander, and pays the Stone
        # ({C}{C}): 2. T2: two Fields and the Stone, 4.
        try:
            deck = engine.ManaDeck(
                "probe-deck", "W", "{G/W}",
                lands={"Field": engine.Land("W")}, rocks={"Stone": engine.Rock("{G/W}", "C C")}, searches={})
        except ValueError as refused:
            self.fail(f"refused: {refused}")
        metadata = {"Field": {"type_line": "Land"}, "Blank": {"type_line": "Sorcery"},
                    "Stone": {"type_line": "Artifact", "mana_cost": "{G/W}", "cmc": 1}}
        stats = made_up_game(deck, ["Blank"] * 14 + ["Field", "Field", "Stone"] + ["Blank"] * 4, metadata)
        self.assertEqual(([stats["mana_by_turn"][turn][0] for turn in (1, 2)], stats["commander_castable_turn"]),
                         ([2, 4], [1]))

    def test_a_checked_table_cannot_be_changed(self):
        # Neither through the declaration nor through the table it was given,
        # here and in the copy a worker process gets.
        field = engine.Land("W", types="Meadow")
        given = {"Field": field}
        deck = engine.ManaDeck(**{**self.GOOD, "lands": given, "commander_less": engine.LessPerCreature(
            "{1}", ("Druid",), (0, 1)), "cast_order": ("Map", "Stone", "Druid", "Petal", "Elder", "Mox", "Tender")})
        given["Field"] = engine.Land("WU")
        self.assertEqual(deck.lands["Field"], field)
        try:
            sent = pickle.loads(pickle.dumps(deck))
        except TypeError as error:
            self.fail(f"the declaration cannot be sent: {error}")
        self.assertEqual(sent, deck)
        for label, copy in (("declared", deck), ("sent", sent)):
            for table, card in (("lands", "Field"), ("rocks", "Stone"), ("searches", "Map"),
                                ("creatures", "Druid"), ("reducers", "Banner"), ("deployed_mana", "Relic"),
                                ("figures", "elves")):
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


# Run in a fresh process, for the module and the deck file it is given: every
# file opened while the deck module is imported, every file opened while games
# are played, and where the engine came from.
OPENED_FILES = f"""
import importlib, json, sys
opened = []
sys.addaudithook(lambda event, args: event == "open" and opened.append(str(args[0])))
sys.path.insert(0, {str(ROOT / "scripts")!r})
sim = importlib.import_module(sys.argv[1]).ENGINE
imported = list(opened)
metadata = json.load(open({str(METADATA_FILE)!r}))
cards = sim.build_decklist(json.load(open(sys.argv[2])))
opened.clear()
sim.run_chunk((cards, metadata, 50))
print(json.dumps([imported, list(opened), sys.modules["mana_engine_lib"].__spec__.origin]))
"""


class IndependenceTests(unittest.TestCase):
    """Decision 13 of 2026-12-22: the engine holds no card fact, and the
    hand-read mana table is no input of it. No game shows where a fact came
    from: it plays the same from the table as from the declaration."""

    def test_the_engine_names_no_card(self):
        # A literal that is a card's name, a face's or a basic land's. Not
        # seen: a name built from parts.
        names = card_names() | BASICS
        self.assertIn("Plains", names)
        self.assertEqual([text for text in code_strings(ENGINE_FILE) if text in names], [])

    def test_no_code_of_the_engine_or_a_deck_module_refers_to_the_table(self):
        self.assertEqual([(path.name, text) for path in (ENGINE_FILE, *map(module_file, EVERY_DECK))
                          for text in code_strings(path)
                          if "goldfish_mana" in text or "fixtures" in text], [])

    def test_importing_and_running_a_deck_module_reads_neither_the_table_nor_any_file(self):
        # Nothing under tests/ is opened as the module is imported (through
        # another module too), and nothing at all while games are played. Not
        # seen: a fact copied by hand from the table. Run without cached
        # bytecode, then with it (Python then opens no .py file), in a cache
        # folder of its own.
        for deck_id in EVERY_DECK:
            with tempfile.TemporaryDirectory() as cache:
                environment = {**os.environ, "PYTHONPYCACHEPREFIX": cache}
                environment.pop("PYTHONDONTWRITEBYTECODE", None)
                for label, reads_source in (("cold", True), ("warm", False)):
                    with self.subTest(deck=deck_id, cache=label):
                        done = subprocess.run(
                            [sys.executable, "-c", OPENED_FILES, module_name(deck_id), str(deck_file(deck_id))],
                            env=environment, capture_output=True, text=True, check=True)
                        imported, played, origin = json.loads(done.stdout)
                        self.assertEqual(Path(origin).resolve(), ENGINE_FILE)
                        self.assertEqual(str(ENGINE_FILE) in imported, reads_source)
                        self.assertEqual([path for path in imported
                                          if path.startswith(str(ROOT / "tests")) or "goldfish_mana" in path], [])
                        self.assertEqual(played, [])


def copied_repo(test, deck_id) -> Path:
    """A temporary copy (no link) of the files a deck module's command line
    needs, so that a run that writes cannot reach the checkout."""
    folder = tempfile.TemporaryDirectory()
    test.addCleanup(folder.cleanup)
    repo = Path(folder.name)
    shutil.copytree(ROOT / "scripts", repo / "scripts", ignore=lambda path, names: [
        name for name in names if not name.endswith(".py")])
    shutil.copytree(deck_file(deck_id).parent, repo / deck_file(deck_id).parent.relative_to(ROOT))
    for path in (METADATA_FILE, INDEX_FILE):
        shutil.copy(path, repo / path.relative_to(ROOT))
    return repo


def run_copy(repo, deck_id, *arguments):
    """The copied module as its user runs it, from the copy's root and with no
    module path inherited."""
    environment = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
    return subprocess.run([sys.executable, str(repo / module_file(deck_id).relative_to(ROOT)), *arguments],
                          cwd=repo, env=environment, capture_output=True, text=True)


class CommandLineTests(unittest.TestCase):
    """stampede-acres's --json run and the export it refuses are in
    tests/test_simulation_json_exports.py."""

    # The deck's counts are those of each module's DeckTests.
    CONSOLE = {"anvil-chorus": ("Anvil Chorus", "Fíli the Pathfinder",
                                r"Lands: 39 \(incl\. 3 MDFCs\), rocks: 2, spells: 58"),
               "broodfire-hatchery": ("Broodfire Hatchery", "Atla Palani, Nest Tender",
                                      r"Lands: 37 \(incl\. 0 MDFCs\), rocks: 2, spells: 60"),
               "chain-ignition": ("Chain Ignition", "Vivi Ornitier",
                                  r"Lands: 33 \(incl\. 5 MDFCs\), rocks: 5, spells: 61"),
               "creeping-corruption": ("Creeping Corruption", "Atraxa, Praetors' Voice",
                                       r"Lands: 37 \(incl\. 1 MDFCs\), rocks: 3, spells: 59"),
               "eternal-agony": ("Eternal Agony", "Valgavoth, Harrower of Souls",
                                 r"Lands: 37 \(incl\. 1 MDFCs\), rocks: 4, spells: 58"),
               "eternal-harvest": ("Eternal Harvest", "Meren of Clan Nel Toth",
                                   r"Lands: 37 \(incl\. 3 MDFCs\), rocks: 2, spells: 60"),
               "exponential-growth": ("Exponential Growth", "Zimone, Infinite Analyst",
                                      r"Lands: 37 \(incl\. 0 MDFCs\), rocks: 3, spells: 59"),
               "gathering-shadow": ("Gathering Shadow", "Sauron, the Dark Lord",
                                    r"Lands: 39 \(incl\. 0 MDFCs\), rocks: 7, spells: 53"),
               "hidden-legion": ("Hidden Legion", "The Ur-Dragon",
                                 r"Lands: 39 \(incl\. 0 MDFCs\), rocks: 3, spells: 57"),
               "hoard-and-bleed": ("Hoard and Bleed", "Smaug, Wicked Worm",
                                   r"Lands: 40 \(incl\. 2 MDFCs\), rocks: 5, spells: 54"),
               "perpetual-bloom": ("Perpetual Bloom", "Kwia Vigorbloom",
                                   r"Lands: 36 \(incl\. 2 MDFCs\), rocks: 2, spells: 61"),
               "scorched-orbit": ("Scorched Orbit", "Hearthhull, the Worldseed",
                                  r"Lands: 39 \(incl\. 0 MDFCs\), rocks: 1, spells: 59"),
               "stampede-acres": ("Field of Blades", "Baylen, the Haymaker",
                                  r"Lands: 37 \(incl\. 0 MDFCs\), rocks: 2, spells: 60"),
               "the-white-forge": ("The White Forge", "Gandalf the White",
                                   r"Lands: 36 \(incl\. 0 MDFCs\), rocks: 4, spells: 59"),
               "tidal-legion": ("Tidal Legion", "Namor the Sub-Mariner",
                                r"Lands: 38 \(incl\. 1 MDFCs\), rocks: 5, spells: 56"),
               TITAN: ("Titan Convergence", "Zhulodok, Void Gorger",
                       r"Lands: 39 \(incl\. 0 MDFCs\), rocks: 10, spells: 50"),
               "verdant-tide": ("Verdant Tide", "Eladamri, Korvecdal",
                                r"Lands: 35 \(incl\. 1 MDFCs\), rocks: 2, spells: 62"),
               "witherbloom-the-balancer": ("Witherbloom Balance", "Witherbloom, the Balancer",
                                            r"Lands: 37 \(incl\. 1 MDFCs\), rocks: 2, spells: 60"),
               "zada-hedron-grinder": ("Hedron Storm", "Zada, Hedron Grinder",
                                       r"Lands: 34 \(incl\. 1 MDFCs\), rocks: 1, spells: 64")}
    MEDIANS = ", ".join(rf"T{turn} \d+(\.5)?" for turn in TURNS)
    SHARES = ", ".join(rf"T{turn} \d+\.\d%" for turn in TURNS)
    # The lines of the figures a deck reports beyond every deck's.
    FIGURE_LINES = {"hidden-legion": (rf"  changelings_by_turn: {MEDIANS}\n  ur_castable_by_turn: {SHARES}\n"
                                      rf"  engine_ready_by_turn: {SHARES}\n"),
                    "tidal-legion": rf"  engine_ready_by_turn: {SHARES}\n",
                    "verdant-tide": rf"  creature_on_top_by_turn: {SHARES}\n",
                    "zada-hedron-grinder": rf"  engine_ready_by_turn: {SHARES}\n"}

    # A decklist of a deck's own cards whose every printed figure is certain,
    # whatever the shuffle, and those figures, worked by hand: seven cards are
    # the opening hand whole; of 99 of one land every hand and draw is that
    # land. The figures: the deck's counts, the mana of turns 1 to 10, whether
    # the first hand is kept, the turn the commander is payable from (None:
    # never, and the console gives no median), and the lines of the deck's own
    # figures.
    CERTAIN = {
        # {3}{W}. Seven lands are mulliganed, in every deck.
        "anvil-chorus": [({"Plains": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 4, [])],
        # {1}{R}{G}{W} and {R}{G}{W}, a Tower a turn.
        "broodfire-hatchery": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS,
                                False, 4, [])],
        "stampede-acres": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS,
                            False, 3, [])],
        # {1}{U}{R}. T1 the Petal's mana beside a Tower's. T3 Vivi, who takes
        # all three; the Mox, among the spells, makes one from then on.
        "chain-ignition": [({"Command Tower": 5, "Lotus Petal": 1, "Mox Amber": 1},
                            "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [2, 2, 3, 5, 6, 6, 6, 6, 6, 6], True, 3,
                            [])],
        # {G}{W}{U}{B}.
        "creeping-corruption": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False,
                                 4, [])],
        # {2}{B}{R}. T1 Blood Crypt pays Sol Ring,
        # {C}{C} left. T2, 4 mana, all of it for Crypt Ghast {3}{B}, one of the
        # spells; from T3 on each land, a Swamp, makes two.
        "eternal-agony": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 4,
                           []),
                          ({"Blood Crypt": 1, "Swamp": 4, "Sol Ring": 1, "Crypt Ghast": 1},
                           "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [2, 4, 8, 10, 12, 12, 12, 12, 12, 12],
                           True, 2, [])],
        # {2}{B}{G}. T1 the Tower, of both colours before
        # Dryad Arbor, pays Llanowar Elves; T2 The Soul Stone {1}{B}, of 3
        # mana. T3 three Towers and the two: 5. T5 the Arbor, whose mana comes
        # on T6.
        "eternal-harvest": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 4,
                             []),
                            ({"Command Tower": 4, "Dryad Arbor": 1, "Llanowar Elves": 1, "The Soul Stone": 1},
                             "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [1, 3, 5, 6, 6, 7, 7, 7, 7, 7], True, 3,
                             [])],
        # {1}{G}{U}. T1 the Tower pays Birds of Paradise. T2 two Towers and the
        # bird, 3 mana: she is payable, and two of it pay the Signet, whose {1}
        # the third becomes {G}{U}: 2, below the 3. T3 three Towers, the bird
        # and the Signet.
        "exponential-growth": [
            ({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 3, []),
            ({"Command Tower": 5, "Birds of Paradise": 1, "Simic Signet": 1},
             "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [1, 3, 5, 6, 7, 7, 7, 7, 7, 7], True, 2, [])],
        # {3}{U}{B}{R}.
        "gathering-shadow": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False,
                              6, [])],
        "hidden-legion": [
            # {4}{W}{U}{B}{R}{G}: T9, with no changeling, so never ready.
            ({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 9,
             [("changelings_by_turn", [0] * 10), ("ur_castable_by_turn", 9), ("engine_ready_by_turn", None)]),
            # T1 the Tower pays Sol Ring, {C}{C} left. T4, 6 mana: Morophon
            # {7}, a changeling and so a Dragon, {1} less by The Ur-Dragon. T5,
            # 7 mana: he takes {W}{U}{B}{R}{G} off The Ur-Dragon; {4} is paid.
            ({"Command Tower": 5, "Sol Ring": 1, "Morophon, the Boundless": 1},
             "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [2, 4, 5, 6, 7, 7, 7, 7, 7, 7], True, 5,
             [("changelings_by_turn", [0, 0, 0, 1, 1, 1, 1, 1, 1, 1]), ("ur_castable_by_turn", 5),
              ("engine_ready_by_turn", 5)])],
        # {3}{B}{R}. T1 the Tower and the Petal pay Sol Ring, {C}{C} and one
        # left. T3 three Towers and {C}{C}.
        "hoard-and-bleed": [({"Command Tower": 5, "Lotus Petal": 1, "Sol Ring": 1},
                             "Lands: 5 (incl. 0 MDFCs), rocks: 2, spells: 0", [3, 4, 5, 6, 7, 7, 7, 7, 7, 7], True, 3,
                             [])],
        # {3}{G}{W}{W}. T1 a Garden pays
        # the Sprawl, whose {W} is there from T2 on; T2, 3 mana, Jadzia, who
        # makes one {G} on T3, two on T4 and so on; both are spells.
        "perpetual-bloom": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 6,
                             []),
                            ({"Temple Garden": 5, "Utopia Sprawl": 1, "Jadzia Dax, Living Legacy": 1},
                             "Lands: 5 (incl. 0 MDFCs), rocks: 0, spells: 2", [1, 3, 5, 7, 9, 10, 11, 12, 13, 14], True,
                             4, [])],
        # {1}{B}{R}{G}. T1 the Tower pays Sol Ring, {C}{C} left; T2, 4 mana,
        # the Tower's of one colour. T4: the Saga, {C}, after three Towers of
        # {B}, {R} and {G} (payable from T3): 6; T5 the Saga still, and T6, its
        # last turn: 6. T7: 5.
        "scorched-orbit": [({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 4,
                            []),
                           ({"Command Tower": 3, "Urza's Saga": 1, "Glacial Chasm": 1, "Sol Ring": 1, "Zuran Orb": 1},
                            "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [2, 4, 5, 6, 6, 6, 5, 5, 5, 5], True, 3,
                            [])],
        # {3}{W}{W}. T1 a Plains pays Sol Ring, {C}{C} left. T3 three Plains
        # and {C}{C} pay Forsaken Monument {5}, one of the spells. T4 the Saga
        # and Sol Ring, one more for the tap of each: three, two and three. T5
        # Lotus Field takes two of the Plains, whose {W}{W} is there that turn.
        # T6, the Saga's last: a Plains, {W}{W}{W}, three and its two. T7: 7.
        "the-white-forge": [
            ({"Plains": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 5, []),
            ({"Plains": 3, "Urza's Saga": 1, "Lotus Field": 1, "Sol Ring": 1, "Forsaken Monument": 1},
             "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [2, 4, 5, 8, 8, 9, 7, 7, 7, 7], True, 3, [])],
        # {1}{U}{U}. T2 the Pilgrimage {1}{U}, T3 Namor, T4 the Mentor
        # {1}{U}{U}, the second payoff.
        "tidal-legion": [({"Island": 5, "Deeproot Pilgrimage": 1, "Lullmage Mentor": 1},
                          "Lands: 5 (incl. 0 MDFCs), rocks: 0, spells: 2", [1, 2, 3, 4, 5, 5, 5, 5, 5, 5], True, 3,
                          [("engine_ready_by_turn", 4)])],
        # {5}{C}. T1 a Wastes pays Sol Ring, {C}{C}. T4 four Wastes and {C}{C}.
        # T5, 7 mana, pays Ugin, one of the spells, who makes three from then
        # on: T6 five Wastes, {C}{C} and his three.
        TITAN: [({"Wastes": 5, "Sol Ring": 1, "Ugin, Eye of the Storms": 1},
                 "Lands: 5 (incl. 0 MDFCs), rocks: 1, spells: 1", [2, 4, 5, 6, 7, 10, 10, 10, 10, 10], True, 4, [])],
        "verdant-tide": [
            # {1}{G}{G}. The top card is a Forest.
            ({"Snow-Covered Forest": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 3,
             [("creature_on_top_by_turn", None)]),
            # A creature that makes no mana, so no source to keep and nothing
            # to pay with; the top card is one from T1 on.
            ({"Champions of the Perfect": 99}, "Lands: 0 (incl. 0 MDFCs), rocks: 0, spells: 99", [0] * 10, False,
             None, [("creature_on_top_by_turn", 1)])],
        "witherbloom-the-balancer": [
            # {6}{B}{G}, {1} less for each creature: T6, with two assumed,
            # {4}{B}{G}.
            ({"Command Tower": 99}, "Lands: 99 (incl. 0 MDFCs), rocks: 0, spells: 0", TURNS, False, 6, []),
            # T1 the Tower pays Llanowar Elves; T2, 3 mana, the Birds. T3: 5
            # mana, the two and one assumed: {3}{B}{G}.
            ({"Command Tower": 5, "Llanowar Elves": 1, "Birds of Paradise": 1},
             "Lands: 5 (incl. 0 MDFCs), rocks: 0, spells: 2", [1, 3, 5, 6, 7, 7, 7, 7, 7, 7], True, 3, [])],
        # {3}{R}. The three payoffs cost {R} each: one on T1, two on T2.
        "zada-hedron-grinder": [({"Mountain": 4, "Expedite": 1, "Crimson Wisps": 1, "Ancestral Anger": 1},
                                 "Lands: 4 (incl. 0 MDFCs), rocks: 0, spells: 3", [1, 2, 3, 4, 4, 4, 4, 4, 4, 4],
                                 True, 4, [("engine_ready_by_turn", 2)])]}

    def test_the_console_figures_are_read_off_as_many_games_as_asked(self):
        def medians(mana):
            return ", ".join(f"T{turn} {number}" for turn, number in zip(TURNS, mana))

        def shares(first):
            return ", ".join(f"T{turn} {'100.0' if first and turn >= first else '0.0'}%" for turn in TURNS)

        self.assertEqual(set(self.CERTAIN), set(EVERY_DECK))
        for deck_id, cases in self.CERTAIN.items():
            for cards, counts, mana, kept, payable, figures in cases:
                with self.subTest(deck=deck_id, cards=cards):
                    repo = copied_repo(self, deck_id)
                    copied = repo / deck_file(deck_id).relative_to(ROOT)
                    copied.write_text(json.dumps({**deck_data(deck_id), "decklist": [
                        {"name": name, "quantity": number} for name, number in cards.items()]}))
                    done = run_copy(repo, deck_id, "--games", "3")
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(re.sub(r"\(\d+ workers\)", "(N workers)", done.stdout).splitlines(), [
                        f"Building {self.CONSOLE[deck_id][1]} decklist...",
                        f"Decklist: {sum(cards.values())} cards",
                        counts,
                        "Running 3 game simulations (N workers)...",
                        "",
                        "--- Results (3 games) ---",
                        f"  Median mana: {medians(mana)}",
                        f"  Kept first hand: {'100.0' if kept else '0.0'}%",
                        f"  Commander payable by turn: {shares(payable)}",
                        *([f"  Commander median turn: {payable}"] if payable else []),
                        *(f"  {key}: {medians(figure) if isinstance(figure, list) else shares(figure)}"
                          for key, figure in figures)])

    def test_the_json_mode_writes_the_decks_simulation(self):
        # The real run, exporter included, over a marker. The literals: the
        # commander, the games, a deck of 99. tidal-legion's run is the whole
        # one, 100,000 games; each other deck's copied exporter plays 16 of
        # each simulation. --games is checked beside --json, and then not
        # read: tidal-legion's run asks for three.
        for deck_id, commander in (("anvil-chorus", "Fíli the Pathfinder"),
                                   ("broodfire-hatchery", "Atla Palani, Nest Tender"),
                                   ("chain-ignition", "Vivi Ornitier"),
                                   ("creeping-corruption", "Atraxa, Praetors' Voice"),
                                   ("eternal-agony", "Valgavoth, Harrower of Souls"),
                                   ("eternal-harvest", "Meren of Clan Nel Toth"),
                                   ("exponential-growth", "Zimone, Infinite Analyst"),
                                   ("gathering-shadow", "Sauron, the Dark Lord"),
                                   ("hidden-legion", "The Ur-Dragon"),
                                   ("hoard-and-bleed", "Smaug, Wicked Worm"),
                                   ("perpetual-bloom", "Kwia Vigorbloom"),
                                   ("scorched-orbit", "Hearthhull, the Worldseed"),
                                   ("the-white-forge", "Gandalf the White"),
                                   ("tidal-legion", "Namor the Sub-Mariner"),
                                   (TITAN, "Zhulodok, Void Gorger"),
                                   ("verdant-tide", "Eladamri, Korvecdal"),
                                   ("witherbloom-the-balancer", "Witherbloom, the Balancer"),
                                   ("zada-hedron-grinder", "Zada, Hedron Grinder")):
            with self.subTest(deck=deck_id):
                repo = copied_repo(self, deck_id)
                written = repo / deck_file(deck_id).parent.relative_to(ROOT) / "simulation.json"
                written.write_text("marker")
                asked, games = (["--games", "3"], 100_000) if deck_id == "tidal-legion" else ([], 16)
                if not asked:
                    with open(repo / "scripts" / "export_simulation_results.py", "a") as exporter:
                        exporter.write("\n\nNUM_GAMES = GOLDFISH_GAMES = 16\n")
                else:
                    done = run_copy(repo, deck_id, "--json", "--games", "0")
                    self.assertEqual((done.returncode, written.read_text()), (2, "marker"), done.stderr)
                done = run_copy(repo, deck_id, "--json", *asked)
                self.assertEqual(done.returncode, 0, done.stderr)
                text = written.read_text()
                self.assertNotEqual(text, "marker")
                try:
                    result = json.loads(text)
                except json.JSONDecodeError as error:
                    self.fail(f"the file written is not JSON: {error}")
                self.assertEqual((result["commanderTiming"]["name"], result["metadata"]["numGames"],
                                  result["deckComposition"]["totalCards"]), (commander, games, 99))

    def test_the_arguments_are_read_before_any_file(self):
        # With no deck.json, then one that is no JSON: --help still explains
        # the module, an unknown option is still refused as one, and so is a
        # number of games that is not a whole number of 1 or more.
        for deck_id, (deck_name, commander, _) in self.CONSOLE.items():
            repo = copied_repo(self, deck_id)
            copied = repo / deck_file(deck_id).relative_to(ROOT)
            for label, damage in (("no deck.json", copied.unlink), ("no JSON", lambda: copied.write_text("{"))):
                damage()
                with self.subTest(label, deck=deck_id, option="--help"):
                    done = run_copy(repo, deck_id, "--help")
                    self.assertEqual((done.returncode, done.stderr), (0, ""))
                    self.assertIn(f"Monte Carlo mana base simulation for {deck_name} ({commander})",
                                  " ".join(done.stdout.split()))
                with self.subTest(label, deck=deck_id, option="--nope"):
                    done = run_copy(repo, deck_id, "--nope")
                    self.assertEqual(done.returncode, 2, done.stderr)
                    self.assertIn("unrecognized arguments: --nope", done.stderr)
                for number in ("0", "-3", "2.5", "1e3", "ten", ""):
                    with self.subTest(label, deck=deck_id, option="--games", number=number):
                        done = run_copy(repo, deck_id, "--games", number)
                        self.assertEqual(done.returncode, 2, done.stderr)
                        self.assertIn(f"argument --games: {number!r} is no whole number of 1 or more", done.stderr)

    def test_the_console_mode_prints_the_deck_and_its_figures(self):
        # Turn 1 pays for no deck's commander but titan-convergence's, in a game
        # in thousands (Gemstone Caverns, Ancient Tomb, Mana Vault and Sol Ring
        # make six): one land and the rocks make at
        # most two mana, or, with Sol Ring and Chrome Mox or Lotus Petal,
        # three (Sauron, the Dark Lord costs six; Vivi Ornitier needs {U} and
        # {R}, and two of the three are Sol Ring's {C}{C}). The median line is printed only when a game
        # pays for the commander, which these unseeded games cannot promise:
        # the games of CERTAIN hold it to its figure. One deck is run with no
        # --games, for the 100,000 it then plays; the others play 100.
        for deck_id, (_, commander, counts) in self.CONSOLE.items():
            with self.subTest(deck=deck_id):
                asked, games = ([], "100,000") if deck_id == "verdant-tide" else (["--games", "100"], "100")
                done = run_copy(copied_repo(self, deck_id), deck_id, *asked)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertRegex(done.stdout, "".join((
                    rf"\ABuilding {commander} decklist\.\.\.\n",
                    r"Decklist: 99 cards\n",
                    rf"{counts}\n",
                    rf"Running {games} game simulations \(\d+ workers\)\.\.\.\n",
                    rf"\n--- Results \({games} games\) ---\n",
                    r"  Median mana: ", self.MEDIANS, r"\n",
                    r"  Kept first hand: \d+\.\d%\n",
                    r"  Commander payable by turn: T1 ", r"\d+\.\d" if deck_id == TITAN else r"0\.0", "%, ",
                    ", ".join(rf"T{turn} \d+\.\d%" for turn in TURNS[1:]), r"\n",
                    r"(  Commander median turn: \d+(\.5)?\n)?", self.FIGURE_LINES.get(deck_id, ""), r"\Z")))

    def test_the_console_counts_the_modal_lands_alone(self):
        # A made-up deck, two of each card: a land that transforms into a
        # creature, as none of the decks on the engine runs; one with no other
        # face; a card played as either of its two lands and a spell with a
        # land back, named by its front face alone, which are the four
        # counted; and an enchantment that transforms into a land, a spell.
        repo = copied_repo(self, "hoard-and-bleed")
        (repo / module_file("probe-deck").relative_to(ROOT)).write_text(
            "from mana_engine_lib import Land, ManaDeck, ManaEngine\n"
            "LANDS = {name: Land('B') for name in ('Abbey', 'Bog', 'Path // Road', 'Rite')}\n"
            "if __name__ == '__main__':\n"
            "    ManaEngine(ManaDeck('probe-deck', 'B', '{B}', LANDS, {}, {})).main('Probe', 'It')\n")
        folder = repo / deck_file("probe-deck").parent.relative_to(ROOT)
        folder.mkdir()
        cards = {"Abbey": ("Land // Legendary Creature — Demon", "transform"), "Bog": ("Land", None),
                 "Path // Road": ("Land // Land", "modal_dfc"), "Rite": ("Instant // Land", "modal_dfc"),
                 "Oath // Hall": ("Enchantment // Land", "transform")}
        (folder / "deck.json").write_text(json.dumps({"decklist": [{"name": name, "quantity": 2} for name in cards]}))
        (repo / METADATA_FILE.relative_to(ROOT)).write_text(json.dumps(
            {name: {"type_line": types, **({"layout": layout} if layout else {})}
             for name, (types, layout) in cards.items()}))
        done = run_copy(repo, "probe-deck", "--games", "1")
        self.assertEqual((done.returncode, done.stdout.splitlines()[:3]), (0, [
            "Building It decklist...", "Decklist: 10 cards", "Lands: 8 (incl. 4 MDFCs), rocks: 0, spells: 2"]),
            done.stderr)


if __name__ == "__main__":
    unittest.main()
