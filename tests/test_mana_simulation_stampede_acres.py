"""scripts/mana_simulation_stampede_acres.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-29): Sol Ring costs {1} and adds {C}{C}; Arcane Signet costs {2} and
adds one mana of any color in the commander's color identity (Baylen, the
Haymaker: {R}{G}{W}); Chromatic Lantern costs {3}; Forest adds {G}, Plains {W}.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim =importlib.import_module("scripts.mana_simulation_stampede_acres")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "stampede-acres" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here
BAYLEN = {"generic": 0, "W": 1, "U": 0, "B": 0, "R": 1, "G": 1}   # {R}{G}{W}


def state(hand, lands=(), rocks=(), library=(FILLER,) * 5):
    """A game state with this hand, these lands (all untapped) and rocks, and
    ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(library)
    land_set = {n for n in names if "Land" in METADATA[n].get("type_line", "")}
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    st.battlefield_rocks = list(rocks)
    return st


class RockCastTests(unittest.TestCase):
    def test_every_rock_the_deck_runs_is_cast(self):
        # Forest and Plains, no land drop. Each rock of the rock table that the
        # deck lists, alone in the hand, is paid and put onto the battlefield.
        # The module records the turn's mana as everything the board makes,
        # the lands that paid for the rock included (its convention, not the
        # card text): the two lands plus the rock's mana, Sol Ring ({1}, adds
        # {C}{C}) 4, Arcane Signet ({2}, adds one) 3.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        self.assertEqual(deck_rocks, ["Arcane Signet", "Sol Ring"])
        for rock, mana in (("Arcane Signet", 3), ("Sol Ring", 4)):
            with self.subTest(rock=rock):
                st = state([rock], lands=["Forest", "Plains"])
                st.play_turn(2)
                self.assertEqual((st.battlefield_rocks, rock in st.hand, st.mana_per_turn[-1].total),
                                 ([rock], False, mana))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # One Forest, no land drop: Sol Ring ({1}) is cast; Arcane Signet ({2})
        # stays in the hand.
        cases = [("Sol Ring", ["Sol Ring"]), ("Arcane Signet", [])]
        for rock, want in cases:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Forest"])
                st.play_turn(2)
                self.assertEqual((st.battlefield_rocks, rock in st.hand), (want, not want))

    def test_signet_makes_a_colour_of_the_commander(self):
        # Forest ({G}) and Plains ({W}) cannot pay Baylen's {R}{G}{W}; with
        # Arcane Signet out, its one mana is the {R}.
        without = state([], lands=["Forest", "Plains"]).compute_mana_pool(3)
        with_signet = state([], lands=["Forest", "Plains"], rocks=["Arcane Signet"]).compute_mana_pool(3)
        self.assertEqual((without.can_cast(BAYLEN), with_signet.can_cast(BAYLEN)), (False, True))

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Chromatic Lantern ({3}) is not in the rock table (the deck does not
        # run it): with three lands it stays in the hand and the turn ends.
        st = state(["Chromatic Lantern"], lands=["Forest", "Plains", "Mountain"])
        st.play_turn(3)
        self.assertEqual((st.battlefield_rocks, "Chromatic Lantern" in st.hand), ([], True))


def one_game(seven, draws=(), bottom=(), metadata=METADATA):
    """run_simulation (the function the exporter runs for this deck) over one
    pinned game: ``seven`` padded with fillers is the opening hand (the deck's
    last seven cards), ``draws`` are the draws of turns 1, 2, ... in order,
    and ``bottom`` sits at the library's bottom under twelve fillers. Every
    game the run deals (a mulligan too) is dealt from this order."""
    seven = list(seven) + [FILLER] * (7 - len(seven))
    order = list(bottom) + [FILLER] * 12 + list(reversed(draws)) + seven
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's mana cards are
    paid from one pool, so mana spent on one card does not pay for another,
    and a rock's or an untapped found land's mana joins that pool as it
    enters. Card texts (data/card-metadata.json): Sol Ring {1}, "{T}: Add
    {C}{C}."; Arcane Signet {2}, one mana of the commander's colours ({R},
    {G} or {W}); Nature's Lore {1}{G}, "Search your library for a Forest
    card, put that card onto the battlefield" (a basic Forest enters
    untapped); Elvish Mystic {G}, "{T}: Add {G}.", from the turn after it
    enters; Forest {G}, Plains {W}. The turn's mana record is still the board
    at the end of the turn (stage 3 changes that reading)."""

    def test_mana_spent_on_a_rock_does_not_pay_for_a_ramp_spell(self):
        # Turn 1: the Forest's {G} pays Sol Ring; its {C}{C} cannot pay
        # Nature's Lore's {G}: the Forest and Sol Ring, 3 ({G} 1). Turn 2:
        # no land; {G} and {C} pay Nature's Lore, which finds the library's
        # Forest: two Forests and Sol Ring, 4 ({G} 2).
        stats = one_game(["Forest", "Sol Ring", "Nature's Lore"], bottom=["Forest"])
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2)],
                          [stats["g_by_turn"][t][0] for t in (1, 2)]),
                         ([3, 4], [1, 2]))

    def test_mana_spent_on_a_rock_does_not_pay_for_a_mana_creature(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Elvish Mystic's
        # {G}. Turn 2: the Forest pays the Mystic, which makes no mana that
        # turn: 3. Turn 3: the Forest, Sol Ring and the Mystic, 4.
        stats = one_game(["Forest", "Sol Ring", "Elvish Mystic"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [3, 3, 4])

    def test_a_rocks_mana_pays_for_the_next_rock(self):
        # Turn 1: the Forest pays Sol Ring and Sol Ring's {C}{C} pays Arcane
        # Signet: the Forest, Sol Ring and the Signet, 4.
        stats = one_game(["Forest", "Sol Ring", "Arcane Signet"])
        self.assertEqual(stats["mana_by_turn"][1], [4])

    def test_an_untapped_land_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: Plains (ranked above the Forest by name): {W}, no {G} for
        # the Mystic. Turn 2: the Forest; {W}{G} pay Nature's Lore, which
        # finds the library's Forest untapped; its {G} pays Elvish Mystic: 3
        # (the Mystic makes nothing yet). Turn 3: Plains, two Forests and the
        # Mystic, 4.
        stats = one_game(["Forest", "Plains", "Nature's Lore", "Elvish Mystic"], bottom=["Forest"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [1, 3, 4])


class LandTableTests(unittest.TestCase):
    """Lands through the whole simulation run. Card texts: Castle Ardenvale
    "enters tapped unless you control a Plains. {T}: Add {W}."; Plains adds
    {W}, Mountain {R}, Forest {G}; Sacred Foundry is a Land — Mountain Plains
    ({R} or {W}); Elvish Mystic {G}, adds {G} from the turn after it enters;
    Nature's Lore {1}{G}, "Search your library for a Forest card, put that
    card onto the battlefield" (a basic Forest enters untapped). How the
    module ranks the land drop (its choice): an untapped land before a tapped
    one, then two points for each colour it makes; equal ranks go by name,
    last name first."""

    def test_castle_ardenvale_enters_tapped_unless_you_control_a_plains(self):
        # Turn 1 the other land, turn 2 the Castle. Beside a Mountain it
        # enters tapped: one mana on turn 2, and a tapped land drop. Beside a
        # Plains or Sacred Foundry (a Plains) it enters untapped: two mana.
        cases = [("Mountain", 1, {1: 0, 2: 1}), ("Plains", 2, {1: 0, 2: 0}), ("Sacred Foundry", 2, {1: 0, 2: 0})]
        for first, mana, tapped in cases:
            with self.subTest(first=first):
                stats = one_game(["Castle Ardenvale", first])
                self.assertEqual((stats["mana_by_turn"][2], stats["tapped_land_turns"]), ([mana], tapped))

    def test_the_tapped_land_drop_figure_counts_the_land_drop(self):
        # Turn 1: Forest, Elvish Mystic. Turn 2: Castle Ardenvale (no Plains
        # out: tapped) is the land drop; Forest and the Mystic pay Nature's
        # Lore, which puts the library's Forest onto the battlefield untapped.
        # The land drop entered tapped: turn 2 counts one. (The turn's mana
        # record is the board at the end of the turn, the mana that paid for
        # Nature's Lore included: two Forests and the Mystic.)
        stats = one_game(["Forest", "Elvish Mystic", "Nature's Lore", "Castle Ardenvale"], bottom=["Forest"])
        self.assertEqual((stats["tapped_land_turns"], stats["mana_by_turn"][2]), ({1: 0, 2: 1}, [3]))

    def test_a_standing_fetchland_is_still_ranked_and_read(self):
        # Kept stand-in (decision 3): Prismatic Vista stands as a land that
        # makes {R}, {G} or {W}, and ranks above a Forest as the land drop.
        stats = one_game(["Prismatic Vista", "Forest"])
        self.assertEqual([stats[f"{c}_by_turn"][1] for c in "wrg"], [[1], [1], [1]])

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under twelve fillers:
        # the seven and ten draws never reach it. The run stops on it all the
        # same, naming the card and the module, instead of reading it as
        # colourless. (Every land of the deck is played through the run by
        # the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_stampede_acres: .*Probe Land"):
            one_game(["Forest"] * 3, bottom=["Probe Land"], metadata=metadata)


if __name__ == "__main__":
    unittest.main()
