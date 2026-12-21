"""scripts/mana_simulation_titan_convergence.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-02): Darksteel Monolith costs {8} and reads "Indestructible / Once
each turn, you may pay {0} rather than pay the mana cost for a colorless spell
you cast from your hand.": it adds no mana, so it is no mana rock. Sol Ring
{1} adds {C}{C}. Wastes adds {C}.

The land and rock readings (data/card-metadata.json and
tests/fixtures/goldfish_mana.json, 2026-12-21): Ancient Tomb "{T}: Add
{C}{C}."; Mirrorpool "This land enters tapped. / {T}: Add {C}."; Worn
Powerstone {3} "This artifact enters tapped. / {T}: Add {C}{C}."; Extraplanar
Lens {3} "When this artifact enters, you may exile target land you control. /
Whenever a land with the same name as the exiled card is tapped for mana, its
controller adds one mana of any type that land produced."; Shrine of the
Forsaken Gods "{T}: Add {C}{C} ... Activate only if you control seven or more
lands."; Eye of Ugin has no mana ability; Scorched Ruins "{T}: Add
{C}{C}{C}{C}."; Eldrazi Temple's {C}{C} (restricted to Eldrazi) and Ugin's
Labyrinth's {C}{C} are read in full, as the module's notes state.
"""

import contextlib
import importlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_titan_convergence")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
MONOLITH = "Darksteel Monolith"
FILLER = "Not of This World"   # an instant: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def mana(stats, turns):
    return [stats["mana_by_turn"][t][0] for t in range(1, turns + 1)]


class DarksteelMonolithTests(unittest.TestCase):
    """Darksteel Monolith is a mana value 8 spell to this module, never a
    mana source: the mulligan does not count it, the classification puts it
    among the spells, and a turn does not cast it as a rock."""

    def test_it_is_classified_as_a_spell(self):
        classified = sim.classify_cards([MONOLITH, "Sol Ring", "Wastes"], METADATA)
        self.assertEqual((MONOLITH in classified["spells"], MONOLITH in classified["rocks"],
                          "Sol Ring" in classified["rocks"]), (True, False, True))

    def test_the_mulligan_does_not_count_it_as_a_source(self):
        # One Wastes and the Monolith: one mana source, so the hand is
        # mulliganed; one Wastes and Sol Ring: two, so it is kept.
        with patch.object(sim, "_land_set", {"Wastes"}):
            found = [sim.should_mulligan(["Wastes", card] + [FILLER] * 5) for card in (MONOLITH, "Sol Ring")]
        self.assertEqual(found, [True, False])

    def test_a_turn_never_casts_it_as_a_rock(self):
        # Eight Wastes on the battlefield and the Monolith in the hand: the turn
        # casts no rock, and the Monolith stays in the hand.
        with patch.object(sim, "_land_set", {"Wastes"}):
            state = sim.GameState([FILLER] * 10)
            state.library = [FILLER] * 10
            state.hand = [MONOLITH]
            state.battlefield_lands = ["Wastes"] * 8
            state.play_turn()
        self.assertEqual((state.battlefield_rocks, MONOLITH in state.hand), ([], True))


class LandAndRockReadingTests(unittest.TestCase):
    """The rows of the mana-table fix (owner-approved 2026-11-30), each
    through one pinned game of run_simulation: mana_by_turn is the board's
    mana at the end of each turn, the lands and rocks that paid for that
    turn's casts included (the module's convention)."""

    def test_ancient_tomb_makes_two_and_is_played_as_a_two_mana_land(self):
        # The kept seven: Ancient Tomb, Wastes and five fillers. Ancient Tomb
        # ({C}{C}) ranks with the two-mana lands, above Wastes: turn 1 it
        # makes 2; turn 2 adds the Wastes ({C}): 3.
        stats = pinned_game(["Ancient Tomb", "Wastes"] + [FILLER] * 5)
        self.assertEqual(mana(stats, 3), [2, 3, 3])

    def test_mirrorpool_makes_no_mana_the_turn_it_enters(self):
        # The kept seven: Mirrorpool, Eye of Ugin (no mana ability) and five
        # fillers. Turn 1: Mirrorpool, which enters tapped: 0. Turn 2: Eye of
        # Ugin; Mirrorpool's {C}: 1.
        stats = pinned_game(["Mirrorpool", "Eye of Ugin"] + [FILLER] * 5)
        self.assertEqual(mana(stats, 3), [0, 1, 1])

    def test_mirrorpool_counts_as_a_land_the_turn_it_enters(self):
        # The kept seven: five Wastes, Shrine of the Forsaken Gods and
        # Mirrorpool, played in that order (one a turn). Turn 7: Mirrorpool
        # enters tapped and is the seventh land, so Shrine makes {C}{C}: five
        # Wastes and the Shrine's two, 7. Turn 8: Mirrorpool's {C} too, 8.
        stats = pinned_game(["Wastes"] * 5 + ["Shrine of the Forsaken Gods", "Mirrorpool"])
        self.assertEqual(mana(stats, 8), [1, 2, 3, 4, 5, 6, 7, 8])

    def test_worn_powerstone_makes_no_mana_the_turn_it_is_cast(self):
        # The kept seven: three Wastes, Worn Powerstone and three fillers.
        # Turn 3: the three Wastes pay for the Powerstone ({3}), which enters
        # tapped: the board makes 3. Turn 4: its {C}{C} too, 5.
        stats = pinned_game(["Wastes"] * 3 + ["Worn Powerstone"] + [FILLER] * 3)
        self.assertEqual(mana(stats, 4), [1, 2, 3, 5])

    def test_extraplanar_lens_adds_nothing_when_no_wastes_was_exiled(self):
        # The kept seven: Scavenger Grounds, Reliquary Tower, Buried Ruin
        # (each {C}), Extraplanar Lens and three fillers; turn 4 draws a
        # Wastes. Turn 3: the three lands pay for the Lens, with no Wastes to
        # exile: 3. Turn 4: the Wastes adds {C} and nothing more, as no
        # Wastes was exiled: 4.
        stats = pinned_game(["Scavenger Grounds", "Reliquary Tower", "Buried Ruin", "Extraplanar Lens"]
                            + [FILLER] * 3,
                            rest=[FILLER] * 8 + ["Wastes", FILLER, FILLER, FILLER])
        self.assertEqual(mana(stats, 5), [1, 2, 3, 4, 4])

    def test_extraplanar_lens_doubles_the_other_wastes_once_one_is_exiled(self):
        # The kept seven: four Wastes, Extraplanar Lens and two fillers.
        # Turn 3: the three Wastes pay for the Lens, which exiles one; the
        # two left make {C} and one more each: 4. Turn 4: a third Wastes, 6.
        stats = pinned_game(["Wastes"] * 4 + ["Extraplanar Lens"] + [FILLER] * 2)
        self.assertEqual(mana(stats, 4), [1, 2, 4, 6])


class LandTableTests(unittest.TestCase):
    """A land with no entry stops the run (owner decision 2, 2026-11-30).
    Every land of the deck is played through the run by the mana-table guard
    (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land with a Land type line at the bottom of the library,
        # under thirteen fillers: the seven and ten draws never reach it. The
        # run stops on it all the same, naming the card and the module.
        made_up = "Made-up Test Land"
        metadata = dict(METADATA, **{made_up: {"type_line": "Land", "cmc": 0, "mana_cost": ""}})
        with self.assertRaisesRegex(ValueError, f"mana_simulation_titan_convergence.*{made_up}"):
            pinned_game(["Wastes"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)


class PrintedInventoryTests(unittest.TestCase):
    def test_the_printed_inventory_lists_ancient_tomb_with_the_two_mana_lands(self):
        # The static analysis the module's CLI prints (print_static_analysis,
        # called by main) on the deck's 99. Ancient Tomb: "{T}: Add {C}{C}.
        # Ancient Tomb deals 2 damage to you." It is listed under "2+ mana
        # lands", not under "1-mana lands".
        deck = json.loads((ROOT / "data" / "commanders" / "titan-convergence" / "deck.json").read_text())
        decklist = sim.build_decklist(deck)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            sim.print_static_analysis(decklist, METADATA, sim.classify_cards(decklist, METADATA))
        text = out.getvalue()
        two = text.split("  2+ mana lands")[1].split("  Conditional/scaling lands")[0]
        one = text.split("  1-mana lands")[1].split("--- ")[0]
        self.assertEqual(("    Ancient Tomb\n" in two, "    Ancient Tomb\n" in one), (True, False))
