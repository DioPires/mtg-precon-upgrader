"""scripts/mana_simulation_exponential_growth.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, adds one mana of
any color in the commander's color identity ({G} or {U}); Simic Signet {2},
"{1}, {T}: Add {G}{U}."; Birds of Paradise {G}, adds one mana of any color;
Llanowar Elves {G}, adds {G}; Nature's Lore {1}{G}, "Search your library for
a Forest card, put that card onto the battlefield", and Three Visits {1}{G},
"Search your library for a Forest card, put it onto the battlefield" (neither
says tapped or untapped: the land enters as its own text says); Kodama's Reach {2}{G}, "Search your library for up to two basic land cards,
reveal those cards, put one onto the battlefield tapped and the other into
your hand"; Sodden Verdure enters tapped unless you control two or more basic
lands. Forest adds {G}, Island {U}. A creature cannot tap for mana the turn it
enters; a land that enters untapped can pay for the next spell that turn; a
land put into the hand can be the turn's land drop if none was played.

Pools are read as the module's (U, G, C, flexible) counts, flexible being one
mana of {U} or {G}. Arcane Signet and Birds of Paradise each add one flexible
(card text: any one colour, here {U} or {G}). Simic Signet also adds one
flexible: that is the module's model of its text (it takes {1} and adds
{G}{U}, one mana more than it takes), not the text itself. For Nature's Lore
and Three Visits the module finds only a basic Forest, which enters untapped.

How the module plays Kodama's Reach (its choices, where the card leaves them
to the player): it takes as many basics as the library holds, up to two. The
first goes onto the battlefield tapped: an Island while the lands out that
make {U} are no more than those that make {G}, else a Forest, falling back to
the other. If no land was played this turn, the second is played as the land
drop, untapped, chosen the same way; otherwise it goes to the hand, the first
basic in library order. The module never shuffles after a search.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_exponential_growth")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "exponential-growth" / "deck.json").read_text())
# Never a land drop or a mana card here; a card of the deck's colours ({U}{U}),
# since the module's cost parser stops on a colour it does not read.
FILLER = "Counterspell"


def state(hand, lands=(), library=(FILLER,) * 5):
    """A game state with this hand and these lands (all untapped), and
    ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(library)
    land_set = {n for n in names if "Land" in METADATA[n].get("type_line", "")}
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    return st


def counts(pool):
    return (pool.U, pool.G, pool.C, pool.flexible)


class RampCastTests(unittest.TestCase):
    def test_every_ramp_card_the_deck_runs_is_cast(self):
        # Forest, Island, Forest, no land in hand; each ramp card of the
        # module's tables that the deck lists, alone in the hand, is cast. The
        # module records the turn's mana as everything the board makes, the
        # lands that paid for the card included (its convention, not the card
        # text): the three lands ({U}, {G}{G}) plus what the card adds this
        # turn: a rock its mana, a creature nothing (it entered this turn),
        # Nature's Lore and Three Visits the basic Forest the module finds
        # (untapped), Kodama's
        # Reach a tapped basic and, as the turn's land drop, an untapped one.
        # Which basics are the module's choice (docstring): the tapped one is
        # the library's only Island, so the untapped one is a Forest.
        tables = set(sim.ROCK_DEFS) | set(sim.DORK_DEFS) | set(sim.CREATURE_RAMP)
        deck_ramp = sorted({c["name"] for c in DECK["decklist"]} & tables)
        expected = {
            "Arcane Signet": (1, 2, 0, 1), "Birds of Paradise": (1, 2, 0, 0),
            "Kodama's Reach": (1, 3, 0, 0), "Llanowar Elves": (1, 2, 0, 0),
            "Nature's Lore": (1, 3, 0, 0), "Simic Signet": (1, 2, 0, 1),
            "Sol Ring": (1, 2, 2, 0), "Three Visits": (1, 3, 0, 0),
        }
        self.assertEqual(deck_ramp, sorted(expected))
        for card in deck_ramp:
            with self.subTest(card=card):
                st = state([card], lands=["Forest", "Island", "Forest"],
                           library=[FILLER, "Forest", "Island", FILLER, FILLER])
                st.play_turn(3)
                self.assertEqual((card in st.hand, counts(st.mana_per_turn[-1])), (False, expected[card]))

    def test_a_ramp_card_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Sol Ring", ["Island"], True),                           # {1}
            ("Arcane Signet", ["Forest", "Island"], True),            # {2}
            ("Llanowar Elves", ["Forest"], True),                     # {G}
            ("Kodama's Reach", ["Forest", "Island", "Island"], True),  # {2}{G}
            # One mana short, or no green: not cast.
            ("Arcane Signet", ["Forest"], False),
            ("Llanowar Elves", ["Island"], False),
            ("Kodama's Reach", ["Forest", "Island"], False),
            ("Kodama's Reach", ["Island", "Island", "Island"], False),
        ]
        for card, lands, cast in cases:
            with self.subTest(card=card, lands=lands):
                st = state([card], lands=lands, library=[FILLER, "Forest", "Island", FILLER, FILLER])
                st.play_turn(2)
                self.assertEqual(card not in st.hand, cast)

    def test_a_cost_paid_is_spent(self):
        cases = [
            # Forest and Island pay Arcane Signet; its one mana cannot pay
            # Simic Signet's {2}.
            (["Forest", "Island"], ["Arcane Signet", "Simic Signet"], ["Arcane Signet"]),
            # Forest pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
            (["Forest"], ["Sol Ring", "Arcane Signet"], ["Sol Ring", "Arcane Signet"]),
        ]
        for lands, hand, want in cases:
            with self.subTest(lands=lands, hand=hand):
                st = state(hand, lands=lands)
                st.play_turn(2)
                self.assertEqual(st.battlefield_rocks, want)

    def test_one_forest_pays_for_one_mana_creature(self):
        # Birds of Paradise and Llanowar Elves cost {G} each; one Forest pays
        # for one of them, and the other stays in the hand.
        pair = ["Birds of Paradise", "Llanowar Elves"]
        st = state(pair, lands=["Forest"])
        st.play_turn(2)
        dorks = list(st.battlefield_dorks)
        self.assertEqual((len(dorks), sorted(dorks + [c for c in st.hand if c in pair])), (1, pair))

    def test_a_mana_creature_cost_is_spent_before_the_next_card(self):
        # Forest, Island, Forest: three mana pay for Llanowar Elves ({G}) or
        # Kodama's Reach ({2}{G}), not both. The module casts the Elves first
        # (its order), so the Reach stays in the hand.
        st = state(["Llanowar Elves", "Kodama's Reach"], lands=["Forest", "Island", "Forest"],
                   library=[FILLER, "Forest", "Island", FILLER, FILLER])
        st.play_turn(3)
        self.assertEqual((st.battlefield_dorks, st.hand),
                         (["Llanowar Elves"], ["Kodama's Reach", FILLER]))

    def test_a_rock_with_no_mana_cost_in_the_card_data_stops_the_run(self):
        # Card data that does not give Arcane Signet's {2}: the module must
        # stop with a clear error, not read the rock as free and cast it from
        # one Forest.
        signet = METADATA["Arcane Signet"]
        cases = {
            "card missing": {k: v for k, v in METADATA.items() if k != "Arcane Signet"},
            "no mana_cost": {**METADATA, "Arcane Signet": {k: v for k, v in signet.items() if k != "mana_cost"}},
            "blank mana_cost": {**METADATA, "Arcane Signet": {**signet, "mana_cost": ""}},
            "whitespace mana_cost": {**METADATA, "Arcane Signet": {**signet, "mana_cost": " "}},
        }
        for case, metadata in cases.items():
            with self.subTest(case=case):
                st = state(["Arcane Signet"], lands=["Forest"])
                st.metadata = metadata
                with self.assertRaisesRegex(ValueError, "Arcane Signet: no mana cost"):
                    st.play_turn(2)

    def test_an_untapped_land_a_search_finds_pays_for_the_next_card(self):
        # Three Visits or Nature's Lore ({1}{G}), then Kodama's Reach ({2}{G});
        # the module's search finds a basic Forest, which enters untapped.
        # (A) Island, Island, Forest, Island: the search takes the Forest's
        # {G} and an Island, leaving {U}{U}; the found Forest adds {G}, the
        # only green left, and the Reach is cast. (B) Island, Forest, Island:
        # the search leaves {U}; with the found Forest's {G} that is two mana,
        # one short of the Reach. (C) Forest, Island, Forest, Island with no
        # Forest in the library: the search finds nothing, two mana are left
        # and the Reach stays in the hand.
        with_forest = ["Forest", "Island", "Island", FILLER, FILLER]
        cases = [
            ("A", ["Island", "Island", "Forest", "Island"], with_forest, True),
            ("B", ["Island", "Forest", "Island"], with_forest, False),
            ("C", ["Forest", "Island", "Forest", "Island"], ["Island", "Island", FILLER, FILLER, FILLER], False),
        ]
        for search in ("Three Visits", "Nature's Lore"):
            for case, lands, library, reach_cast in cases:
                with self.subTest(search=search, case=case):
                    st = state([search, "Kodama's Reach"], lands=lands, library=library)
                    st.play_turn(4)
                    self.assertEqual((search in st.hand, "Kodama's Reach" in st.hand), (False, not reach_cast))

    def test_a_mana_creature_makes_no_mana_the_turn_it_is_cast(self):
        # One Forest, no land drops: turn 1 the creature is cast with the
        # Forest's {G} and adds nothing; turn 2 it adds its mana: Birds one of
        # any colour, Llanowar Elves {G}.
        cases = [("Birds of Paradise", [(0, 1, 0, 0), (0, 1, 0, 1)]),
                 ("Llanowar Elves", [(0, 1, 0, 0), (0, 2, 0, 0)])]
        for card, want in cases:
            with self.subTest(card=card):
                st = state([card], lands=["Forest"])
                st.play_turn(1)
                st.play_turn(2)
                self.assertEqual([counts(p) for p in st.mana_per_turn], want)

    def test_kodamas_reach_basic_is_the_land_drop_when_none_was_played(self):
        # Forest, Island, Forest, no land in hand; the library's only basics
        # are two Islands. One enters tapped (index 3), the other is the
        # turn's land drop (index 4), untapped: four mana, nothing new in the
        # hand.
        st = state(["Kodama's Reach"], lands=["Forest", "Island", "Forest"],
                   library=["Island", "Island", FILLER, FILLER, FILLER])
        st.play_turn(3)
        self.assertEqual((st.battlefield_lands, st.tapped_lands, st.land_drop_idx, st.hand,
                          st.mana_per_turn[-1].total),
                         (["Forest", "Island", "Forest", "Island", "Island"], {3}, 4, [FILLER], 4))

    def test_kodamas_reach_basic_stays_in_hand_after_a_land_drop(self):
        # As above, with a Forest in the hand: the Forest is the land drop
        # (index 3), one Island enters tapped (index 4) and the other stays in
        # the hand.
        st = state(["Kodama's Reach", "Forest"], lands=["Forest", "Island", "Forest"],
                   library=["Island", "Island", FILLER, FILLER, FILLER])
        st.play_turn(3)
        self.assertEqual((st.battlefield_lands, st.tapped_lands, st.land_drop_idx, sorted(st.hand),
                          st.mana_per_turn[-1].total),
                         (["Forest", "Island", "Forest", "Forest", "Island"], {4}, 3, sorted(["Island", FILLER]), 4))

    def test_a_land_played_last_turn_leaves_this_turns_land_drop_free(self):
        # Island out; Forest, Llanowar Elves and Kodama's Reach in hand; the
        # library's only basics are two Islands. Turn 1: Forest (the land
        # drop), Llanowar Elves with the Forest's {G}; only the Island's {U}
        # is left, so the Reach ({2}{G}) is two mana short, with no green. Turn 2:
        # no land in hand; Island, Forest and the Elves pay for the Reach. One
        # Island enters tapped (index 2), and as no land was played this turn
        # the other is the land drop (index 3), untapped.
        st = state(["Forest", "Llanowar Elves", "Kodama's Reach"], lands=["Island"],
                   library=["Island", "Island", FILLER, FILLER, FILLER])
        st.play_turn(1)
        st.play_turn(2)
        self.assertEqual((st.battlefield_lands, st.tapped_lands, st.land_drop_idx, st.hand),
                         (["Island", "Forest", "Island", "Island"], {2}, 3, [FILLER, FILLER]))

    def test_the_tapped_land_drop_figure_counts_only_the_land_drop(self):
        # run_simulation's turn-1/2 figure (etbTapped), one pinned game each:
        # the seven dealt are the deck's last seven, turn 1 draws a filler,
        # turn 2 the card named. (A) Forest, Llanowar Elves, Kodama's Reach;
        # turn 2 draws an Island. Turn 1: Forest, Llanowar Elves. Turn 2:
        # Island (untapped), then Kodama's Reach puts a basic onto the
        # battlefield tapped. Neither land drop entered tapped: 0 and 0.
        # (B) Sodden Verdure and Llanowar Elves; turn 2 draws a Forest. Turn 1:
        # Sodden Verdure, tapped (no basic land out). Turn 2: Forest,
        # untapped: 1 and 0. (C) Forest and Llanowar Elves; turn 2 draws
        # Sodden Verdure. Turn 1: Forest, untapped. Turn 2: Sodden Verdure,
        # tapped (one basic land out, not two): 0 and 1.
        def figure(seven, turn_2_draw):
            order = ["Island", "Forest"] + [FILLER] * 12 + [turn_2_draw, FILLER] + seven
            with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                return sim.run_simulation(list(order), METADATA, 1)["tapped_land_turns"]

        self.assertEqual(
            (figure(["Forest", "Llanowar Elves", "Kodama's Reach"] + [FILLER] * 4, "Island"),
             figure(["Sodden Verdure", "Llanowar Elves"] + [FILLER] * 5, "Forest"),
             figure(["Forest", "Llanowar Elves"] + [FILLER] * 5, "Sodden Verdure")),
            ({1: 0, 2: 0}, {1: 1, 2: 0}, {1: 0, 2: 1}))

    def test_a_card_outside_the_tables_is_not_cast_as_ramp(self):
        # Brass Infiniscope, Elementalist's Palette and Fyndhorn Elves are in
        # none of the module's tables (the deck runs none of them): with five
        # lands each stays in the hand.
        for card in ("Brass Infiniscope", "Elementalist's Palette", "Fyndhorn Elves"):
            with self.subTest(card=card):
                st = state([card], lands=["Forest", "Forest", "Forest", "Island", "Island"])
                st.play_turn(5)
                self.assertEqual(card in st.hand, True)


if __name__ == "__main__":
    unittest.main()
