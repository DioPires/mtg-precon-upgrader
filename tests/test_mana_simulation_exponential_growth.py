"""scripts/mana_simulation_exponential_growth.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, adds one mana of
any color in the commander's color identity ({G} or {U}); Simic Signet {2},
"{1}, {T}: Add {G}{U}."; Birds of Paradise {G}, adds one mana of any color;
Llanowar Elves {G}, adds {G}; Kami of Whispered Hopes {2}{G}, adds X mana of
any one color, X being its power (1); Nature's Lore {1}{G}, "Search your library for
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
(card text: any one colour, here {U} or {G}). Simic Signet on the turn it is
cast: one mana left after its {2} pays its {1} and becomes {G}{U}; with none
left it adds nothing. On later turns it adds one flexible: that is the
module's stand-in for its text (it takes {1} and adds {G}{U}, one mana more
than it takes), not the text itself. Nature's Lore and Three Visits find any
Forest card, basic or not, which enters as its own text says (ForestSearchTests).

How the module plays Kodama's Reach (its choices, where the card leaves them
to the player): it takes as many basics as the library holds, up to two. The
first goes onto the battlefield tapped: an Island while the lands out that
make {U} are no more than those that make {G}, else a Forest, falling back to
the other. If no land was played this turn, the second is played as the land
drop, untapped, chosen the same way; otherwise it goes to the hand, the first
basic in library order. The module never shuffles after a search.

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for (what is left, plus what entered and can make mana that turn: a
rock, an untapped land a search found or the land drop Kodama's Reach
played; a creature cast that turn adds nothing). The turn's total and each
colour are the highest over those points, and Zimone and "a spell castable"
count when payable at one of them. The module pays a generic cost with {C}
first, then {U}, then {G}, then mana of either colour. Beast Within costs
{2}{G}: a spell the module never casts, read by its "a spell castable"
figure.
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
    """These tests read the module's point list of a turn, not a run result:
    the point after a ramp card is the state no run result shows (a turn's
    figures are its highest points), and it is what each card's cost and
    mana come down to."""

    def test_every_ramp_card_the_deck_runs_is_cast(self):
        # Forest, Island, Forest, no land in hand; each ramp card of the
        # module's tables that the deck lists, alone in the hand, is cast.
        # The turn's points: the three lands ({U}, {G}{G}), then what is
        # left after the card's cost plus what it adds this turn: a rock its
        # mana (Simic Signet: its {2} takes {U} and {G}, the {G} left pays its
        # {1} and becomes {G}{U}), a creature nothing (it entered this turn), Nature's Lore and
        # Three Visits the library's only Forest card, a Forest (untapped), Kodama's
        # Reach, as the turn's land drop, an untapped basic (its other basic
        # enters tapped). Which basics are the module's choice (docstring):
        # the tapped one is the library's only Island, so the untapped one is
        # a Forest.
        tables = set(sim.ROCK_DEFS) | set(sim.DORK_DEFS) | set(sim.CREATURE_RAMP)
        deck_ramp = sorted({c["name"] for c in DECK["decklist"]} & tables)
        lands = (1, 2, 0, 0)
        expected = {
            "Arcane Signet": [lands, (0, 1, 0, 1)], "Birds of Paradise": [lands, (1, 1, 0, 0)],
            "Kami of Whispered Hopes": [lands, (0, 0, 0, 0)],
            "Kodama's Reach": [lands, (0, 1, 0, 0)], "Llanowar Elves": [lands, (1, 1, 0, 0)],
            "Nature's Lore": [lands, (0, 2, 0, 0)], "Simic Signet": [lands, (1, 1, 0, 0)],
            "Sol Ring": [lands, (0, 2, 2, 0)], "Three Visits": [lands, (0, 2, 0, 0)],
        }
        self.assertEqual(deck_ramp, sorted(expected))
        for card in deck_ramp:
            with self.subTest(card=card):
                st = state([card], lands=["Forest", "Island", "Forest"],
                           library=[FILLER, "Forest", "Island", FILLER, FILLER])
                st.play_turn()
                self.assertEqual((card in st.hand, [counts(p) for p in st.points_per_turn[-1]]),
                                 (False, expected[card]))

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
                st.play_turn()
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
                st.play_turn()
                self.assertEqual(st.battlefield_rocks, want)

    def test_one_forest_pays_for_one_mana_creature(self):
        # Birds of Paradise and Llanowar Elves cost {G} each; one Forest pays
        # for one of them, and the other stays in the hand.
        pair = ["Birds of Paradise", "Llanowar Elves"]
        st = state(pair, lands=["Forest"])
        st.play_turn()
        dorks = list(st.battlefield_dorks)
        self.assertEqual((len(dorks), sorted(dorks + [c for c in st.hand if c in pair])), (1, pair))

    def test_a_mana_creature_cost_is_spent_before_the_next_card(self):
        # Forest, Island, Forest: three mana pay for Llanowar Elves ({G}) or
        # Kodama's Reach ({2}{G}), not both. The module casts the Elves first
        # (its order), so the Reach stays in the hand.
        st = state(["Llanowar Elves", "Kodama's Reach"], lands=["Forest", "Island", "Forest"],
                   library=[FILLER, "Forest", "Island", FILLER, FILLER])
        st.play_turn()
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
                    st.play_turn()

    def test_an_untapped_land_a_search_finds_pays_for_the_next_card(self):
        # Three Visits or Nature's Lore ({1}{G}), then Kodama's Reach ({2}{G});
        # the library's Forest cards are basic Forests, which enter untapped.
        # (A) Island, Island, Forest, Island: the search takes the Forest's
        # {G} and an Island, leaving {U}{U}; the found Forest adds {G}, the
        # only green left, and the Reach is cast. (B) Island, Forest, Island:
        # the search leaves {U}; with the found Forest's {G} that is two mana,
        # one short of the Reach. (C) Forest, Island, Forest, Island with no
        # Forest in the library: the search has nothing to find and stays in
        # the hand, and the four mana cast the Reach.
        with_forest = ["Forest", "Island", "Island", FILLER, FILLER]
        cases = [
            ("A", ["Island", "Island", "Forest", "Island"], with_forest, True, True),
            ("B", ["Island", "Forest", "Island"], with_forest, True, False),
            ("C", ["Forest", "Island", "Forest", "Island"], ["Island", "Island", FILLER, FILLER, FILLER], False, True),
        ]
        for search in ("Three Visits", "Nature's Lore"):
            for case, lands, library, search_cast, reach_cast in cases:
                with self.subTest(search=search, case=case):
                    st = state([search, "Kodama's Reach"], lands=lands, library=library)
                    st.play_turn()
                    self.assertEqual((search in st.hand, "Kodama's Reach" in st.hand),
                                     (not search_cast, not reach_cast))

    def test_a_mana_creature_makes_no_mana_the_turn_it_is_cast(self):
        # One Forest, no land drops: turn 1 the creature is cast with the
        # Forest's {G} and adds nothing (points: the Forest, then nothing);
        # turn 2 it adds its mana: Birds one of any colour, Llanowar Elves
        # {G}.
        cases = [("Birds of Paradise", [[(0, 1, 0, 0), (0, 0, 0, 0)], [(0, 1, 0, 1)]]),
                 ("Llanowar Elves", [[(0, 1, 0, 0), (0, 0, 0, 0)], [(0, 2, 0, 0)]])]
        for card, want in cases:
            with self.subTest(card=card):
                st = state([card], lands=["Forest"])
                st.play_turn()
                st.play_turn()
                self.assertEqual([[counts(p) for p in turn] for turn in st.points_per_turn], want)

    def test_kodamas_reach_basic_is_the_land_drop_when_none_was_played(self):
        # Forest, Island, Forest, no land in hand; the library's only basics
        # are two Islands. One enters tapped (index 3), the other is the
        # turn's land drop (index 4), untapped; nothing new in the hand. The
        # turn's points: the three lands ({U}{G}{G}); then the Reach's
        # {2}{G} has spent them and the untapped Island adds {U}.
        st = state(["Kodama's Reach"], lands=["Forest", "Island", "Forest"],
                   library=["Island", "Island", FILLER, FILLER, FILLER])
        st.play_turn()
        self.assertEqual((st.battlefield_lands, st.tapped_lands, st.land_drop_idx, st.hand,
                          [counts(p) for p in st.points_per_turn[-1]]),
                         (["Forest", "Island", "Forest", "Island", "Island"], {3}, 4, [FILLER],
                          [(1, 2, 0, 0), (1, 0, 0, 0)]))

    def test_kodamas_reach_basic_stays_in_hand_after_a_land_drop(self):
        # As above, with a Forest in the hand: the Forest is the land drop
        # (index 3), one Island enters tapped (index 4) and the other stays in
        # the hand. The turn's points: the four lands ({U}{G}{G}{G}), then
        # the {G} the Reach's {2}{G} leaves.
        st = state(["Kodama's Reach", "Forest"], lands=["Forest", "Island", "Forest"],
                   library=["Island", "Island", FILLER, FILLER, FILLER])
        st.play_turn()
        self.assertEqual((st.battlefield_lands, st.tapped_lands, st.land_drop_idx, sorted(st.hand),
                          [counts(p) for p in st.points_per_turn[-1]]),
                         (["Forest", "Island", "Forest", "Forest", "Island"], {4}, 3, sorted(["Island", FILLER]),
                          [(1, 3, 0, 0), (0, 1, 0, 0)]))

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
        st.play_turn()
        st.play_turn()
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
                st.play_turn()
                self.assertEqual(card in st.hand, True)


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


def figures(stats, turn):
    """The published figures of one game on ``turn``: total mana, {U} and {G}
    available, and whether Zimone ({1}{G}{U}) was castable by then."""
    return (stats["mana_by_turn"][turn][0], stats["u_by_turn"][turn][0], stats["g_by_turn"][turn][0],
            stats["commander_by_turn"][turn])


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (module docstring), through
    run_simulation. No hand of this deck has a rock that nets mana the turn
    it is cast cast Zimone that turn: Sol Ring off one of two lands leaves
    one of the two colours Zimone needs, three lands pay Zimone before any
    rock, and the deck's other mana cards net no mana on their turn. The Sol
    Ring test asserts the missing colour."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_zimone_that_turn(self):
        # The kept seven: Island, Forest, Arcane Signet. Turn 1: Island; the
        # Signet's {2} is not payable. Turn 2: Forest ({U}{G}, 2) pays the
        # Signet, which adds one (1): Zimone's {1}{G}{U} is payable at
        # neither point. Turn 3 (no land): the lands and the Signet, 3,
        # Zimone payable: the Signet counts from the following turn.
        stats = one_game(["Island", "Forest", "Arcane Signet"])
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((2, 1, 1, 0), (3, 2, 2, 1)))

    def test_sol_ring_off_one_land_raises_the_total_and_leaves_zimone_a_colour_short(self):
        # The kept seven: Island, Forest; turn 2 draws Sol Ring. Turn 2:
        # {U}{G} (2); the Island pays Sol Ring, which adds {C}{C}: {G}{C}{C}
        # (3), no blue, so Zimone is not payable. Turn 3 (no land):
        # {U}{G}{C}{C}, 4, Zimone payable.
        stats = one_game(["Island", "Forest"], draws=[FILLER, "Sol Ring"])
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((3, 1, 1, 0), (4, 1, 1, 1)))

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Island, Island, Arcane Signet. Turn 2: two Islands
        # ({U}{U}: 2 blue, no green) pay the Signet, which adds {G} or {U}
        # (1 blue, 1 green): 2 mana, 2 blue, 1 green, at different points.
        # Turn 3: two Islands and the Signet: 3, 3 blue, 1 green.
        stats = one_game(["Island", "Island", "Arcane Signet"])
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((2, 2, 1, 0), (3, 3, 1, 1)))

    def test_a_spell_counts_as_castable_only_when_payable_at_one_point(self):
        # (A) The kept seven: Island, Forest, Arcane Signet, Beast Within
        # ({2}{G}). Turn 2: {U}{G} (2) pay the Signet (1): Beast Within is
        # payable at neither point (nor is a filler's {U}{U}). Turn 3 (no
        # land): the lands and the Signet, 3 with green: it is. (B) The kept
        # seven: Island, Forest, Beast Within; turn 2 draws Sol Ring. Turn 2:
        # {U}{G} (2) cannot pay Beast Within; the Island pays Sol Ring:
        # {G}{C}{C} can.
        signet = one_game(["Island", "Forest", "Arcane Signet", "Beast Within"])
        sol_ring = one_game(["Island", "Forest", "Beast Within"], draws=[FILLER, "Sol Ring"])
        self.assertEqual(([signet["castable_spell_by_turn"][t] for t in (1, 2, 3)],
                          sol_ring["castable_spell_by_turn"][2]),
                         ([0, 0, 1], 1))

    def test_simic_signet_adds_nothing_the_turn_no_mana_is_left_to_pay_its_one(self):
        # Simic Signet: "{1}, {T}: Add {G}{U}." Mystic Remora costs {U}.
        # The kept seven: Forest, Forest, Simic Signet, Mystic Remora. Turn 2:
        # two Forests ({G}{G}, 2) pay the Signet; nothing is left for its
        # {1}: no blue that turn, and the Remora is payable at no point.
        # Turn 3 (no land): the Forests and the Signet (the module's stand-in,
        # one mana of either colour): 3, 1 blue, the Remora payable.
        stats = one_game(["Forest", "Forest", "Simic Signet", "Mystic Remora"])
        self.assertEqual(([figures(stats, t)[:3] for t in (2, 3)],
                          [stats["castable_spell_by_turn"][t] for t in (2, 3)]),
                         ([(2, 0, 2), (3, 1, 3)], [0, 1]))

    def test_simic_signet_turns_a_spare_mana_into_green_and_blue_the_turn_it_is_cast(self):
        # The kept seven: Forest, Forest, Forest, Mystic Remora; turn 3 draws
        # Simic Signet. Turn 3: three Forests ({G}{G}{G}, 3, no blue) pay the
        # Signet's {2}; the {G} left pays its {1}: {G}{U} (2, 1 blue), and
        # the Remora is payable at that point.
        stats = one_game(["Forest", "Forest", "Forest", "Mystic Remora"],
                         draws=[FILLER, FILLER, "Simic Signet"])
        self.assertEqual((figures(stats, 3)[:3], stats["castable_spell_by_turn"][3]), ((3, 1, 3), 1))

    def test_simic_signet_turns_a_colourless_mana_left_into_green_and_blue(self):
        # Reliquary Tower ("{T}: Add {C}.") and Sol Ring ({1}; "{T}: Add
        # {C}{C}.") in the kept seven; turn 2 draws Simic Signet ({2}; "{1},
        # {T}: Add {G}{U}.") and no land. Turn 1: the Tower pays Sol Ring.
        # Turn 2: {C}{C}{C} (3, no colour) pay the Signet's {2}; the {C} left
        # pays its {1}: {G}{U} (2, 1 blue, 1 green). Turn 2: 3, 1 blue, 1
        # green.
        stats = one_game(["Reliquary Tower", "Sol Ring"], draws=[FILLER, "Simic Signet"])
        self.assertEqual(figures(stats, 2)[:3], (3, 1, 1))

    def test_simic_signet_with_green_and_blue_left_keeps_either_colour(self):
        # Forest, Island and Sol Ring in the kept seven; turn 2 draws Simic
        # Signet. Turn 1: a land pays Sol Ring. Turn 2: both lands and Sol
        # Ring ({G}{U}{C}{C}, 4) before the Signet; its {2} takes {C}{C},
        # leaving {G}{U}; either pays its {1} for {G}{U}: {G}{G}{U} or
        # {G}{U}{U} (3), so 2 blue or 2 green at that point. Turn 2: 4, 2
        # blue, 2 green.
        stats = one_game(["Forest", "Island", "Sol Ring"], draws=[FILLER, "Simic Signet"])
        self.assertEqual(figures(stats, 2)[:3], (4, 2, 2))


class EmptySearchTests(unittest.TestCase):
    """A search the module would find nothing with is not cast. The kept
    seven: Island, two Forests and Kami of Whispered Hopes ({2}{G}); turn 3
    draws the search, which comes before Kami in the module's order, and no
    draw is a land. Turn 3's three lands pay for the search or for Kami.
    Search not cast: they cast Kami, which makes one mana from turn 4: 4 on
    turns 4 and 5. Search cast: its land is out, Kami is one mana short, turn
    4's four lands cast her, and turn 5 makes 5."""

    NOT_CAST, CAST = [1, 2, 3, 4, 4], [1, 2, 3, 4, 5]

    def mana(self, search, bottom):
        stats = one_game(["Island", "Forest", "Forest", "Kami of Whispered Hopes"],
                         draws=[FILLER, FILLER, search], bottom=bottom)
        return [stats["mana_by_turn"][t][0] for t in range(1, 6)]

    def test_a_search_with_nothing_to_find_is_not_cast(self):
        # Kodama's Reach finds a basic land, Three Visits and Nature's Lore a
        # Forest: an Island alone is a card for the Reach only.
        cases = [("Kodama's Reach", [], self.NOT_CAST), ("Kodama's Reach", ["Island"], self.CAST),
                 ("Kodama's Reach", ["Forest"], self.CAST)]
        for search in ("Three Visits", "Nature's Lore"):
            cases += [(search, [], self.NOT_CAST), (search, ["Island"], self.NOT_CAST), (search, ["Forest"], self.CAST)]
        for search, bottom, want in cases:
            with self.subTest(search=search, library=bottom):
                self.assertEqual(self.mana(search, bottom), want)

    def test_a_forest_search_with_only_a_dual_left_is_cast(self):
        # Three Visits and Nature's Lore say "a Forest card", which each "Land
        # - Forest Island" of the deck is. Turn 3's three lands pay {1}{G};
        # Breeding Pool and Sodden Verdure (three basic lands out) enter
        # untapped, so 2 mana are left, one short of Kami; Turbulent
        # Wilderness enters tapped, 1 left. Turn 4: four lands, 4, cast Kami;
        # turn 5: 5.
        for search in ("Three Visits", "Nature's Lore"):
            for land in ("Breeding Pool", "Sodden Verdure", "Turbulent Wilderness"):
                with self.subTest(search=search, land=land):
                    self.assertEqual(self.mana(search, [land]), self.CAST)

    def test_a_land_without_the_forest_type_is_not_a_forest_card(self):
        # Type lines: Fabled Passage, Command Tower, Yavimaya Coast,
        # Hinterland Harbor and Simic Growth Chamber "Land" (the last four make
        # {G}); Island "Basic Land - Island". With all of them in the library
        # and no Forest card, the search has nothing to find.
        others = ["Fabled Passage", "Command Tower", "Yavimaya Coast", "Hinterland Harbor", "Simic Growth Chamber",
                  "Island"]
        for search in ("Three Visits", "Nature's Lore"):
            with self.subTest(search=search):
                self.assertEqual(self.mana(search, others), self.NOT_CAST)


class ForestSearchTests(unittest.TestCase):
    """Three Visits and Nature's Lore ({1}{G}): "Search your library for a
    Forest card", put it onto the battlefield, "then shuffle". The deck's
    Forest cards: Forest; Breeding Pool ("you may pay 2 life. If you don't, it
    enters tapped": paid, life is not tracked); Sodden Verdure (tapped unless
    two or more basic lands are out); Turbulent Wilderness (tapped unless the
    opponents control eight or more lands: a goldfish has none). The last three
    are "Land - Forest Island", {G} or {U}. Which one is taken is the module's
    choice, its land drop's order: one that enters untapped before one that
    enters tapped, then one of both colours before a Forest. ``bottom`` lists
    the library's lands, the lowest first. figures: total, {U}, {G}, Zimone."""

    def each_search(self, seven, bottom, want):
        """The figures of the turns ``want`` names, for each of the two cards."""
        for search in ("Three Visits", "Nature's Lore"):
            with self.subTest(search=search, library=bottom):
                stats = one_game([*seven, search], bottom=bottom)
                self.assertEqual({turn: figures(stats, turn) for turn in want}, want)

    def test_an_untapped_land_of_both_colours_is_taken_before_a_forest(self):
        # Turn 2: two Forests ({G}{G}, 2) pay the search; Breeding Pool, or
        # Sodden Verdure beside those two basic lands, enters untapped: one
        # {G} or {U} (blue 1). Turn 3 (no land): {G}{G} and {G} or {U}: 3, 1
        # blue, 3 green, Zimone. So too with a Forest lower or higher in the
        # library, or with a dual that would enter tapped lower.
        for land in ("Breeding Pool", "Sodden Verdure"):
            for bottom in ([land], ["Forest", land], [land, "Forest"], ["Turbulent Wilderness", land]):
                self.each_search(["Forest", "Forest"], bottom, {2: (2, 1, 2, 0), 3: (3, 1, 3, 1)})

    def test_a_land_that_enters_tapped_makes_mana_from_the_next_turn(self):
        # Turbulent Wilderness: as above, but tapped on turn 2: no blue.
        self.each_search(["Forest", "Forest"], ["Turbulent Wilderness"], {2: (2, 0, 2, 0), 3: (3, 1, 3, 1)})
        # Sodden Verdure beside one basic land: turn 1 Forest, turn 2
        # Reliquary Tower ({C}); {G}{C} pay the search and the Verdure enters
        # tapped: no blue. Turn 3: {G}{C} and {G} or {U}: 3, 1 blue, 2 green.
        self.each_search(["Forest", "Reliquary Tower"], ["Sodden Verdure"], {2: (2, 0, 1, 0), 3: (3, 1, 2, 1)})

    def test_a_forest_is_taken_before_a_land_that_would_enter_tapped(self):
        # The two games above with a Forest also in the library, higher up:
        # the Forest is taken, no blue on turn 3.
        self.each_search(["Forest", "Forest"], ["Turbulent Wilderness", "Forest"],
                         {2: (2, 0, 2, 0), 3: (3, 0, 3, 0)})
        self.each_search(["Forest", "Reliquary Tower"], ["Sodden Verdure", "Forest"],
                         {2: (2, 0, 1, 0), 3: (3, 0, 2, 0)})

    def test_the_land_found_has_left_the_library(self):
        # Both searches in the kept seven, Breeding Pool and a Forest in the
        # library. Turn 2: Three Visits takes the Pool. Turn 3 (no land): 3;
        # {G}{G} pay Nature's Lore, which takes the Forest. Turn 4: three
        # Forests and the Pool: 4, 1 blue, 4 green.
        stats = one_game(["Forest", "Forest", "Three Visits", "Nature's Lore"], bottom=["Breeding Pool", "Forest"])
        self.assertEqual([figures(stats, turn) for turn in (2, 3, 4)], [(2, 1, 2, 0), (3, 1, 3, 1), (4, 1, 4, 1)])

    def test_the_untapped_land_found_pays_for_the_next_card(self):
        # Islands on turns 1 to 3 (the land drop's order), the Forest on turn
        # 4: {U}{U}{U}{G}, 4. The search takes the {G} and a {U}; Breeding
        # Pool's {G} and the {U}{U} left pay Kodama's Reach ({2}{G}), which
        # puts the library's one basic, a Forest, out tapped. Turn 5: six
        # lands, three Islands, two Forests and the Pool: 6, 4 blue, 3 green.
        self.each_search(["Island", "Island", "Island", "Forest", "Kodama's Reach"], ["Forest", "Breeding Pool"],
                         {4: (4, 3, 1, 1), 5: (6, 4, 3, 1)})

    def test_kodamas_reach_chooses_its_basics_beside_the_dual_found(self):
        # Islands on turns 1 and 2, the Forest on turn 3: {G} and {U} pay the
        # search, which takes Breeding Pool. Turn 4 (no land): 4 pay Kodama's
        # Reach ({2}{G}): three lands out make {U}, two {G}, so its first
        # basic is a Forest (tapped); then three and three, the Island (not the
        # second Forest), the land drop. Turn 5: three Islands, two Forests, the Pool: 6, 4 blue,
        # 3 green.
        self.each_search(["Island", "Island", "Forest", "Kodama's Reach"],
                         ["Forest", "Forest", "Island", "Breeding Pool"],
                         {3: (3, 2, 1, 1), 5: (6, 4, 3, 1)})

    def test_a_dual_found_is_no_basic_land_for_sodden_verdure(self):
        # Turn 1 Forest, turn 2 Reliquary Tower (untapped; the Verdure would
        # enter tapped); the search takes Breeding Pool. Turn 3: Sodden Verdure
        # with one basic land out enters tapped: 3. Turn 4: 4, 2 blue, 3 green.
        self.each_search(["Forest", "Reliquary Tower", "Sodden Verdure"], ["Forest", "Breeding Pool"],
                         {3: (3, 1, 2, 1), 4: (4, 2, 3, 1)})


class LandTableTests(unittest.TestCase):
    """Each land of the deck read from its card (data/card-metadata.json) and
    the hand-read table (tests/fixtures/goldfish_mana.json), through the whole
    simulation run. Zimone, Infinite Analyst costs {1}{G}{U}. Island adds
    {U}, Forest {G}. How the module ranks the land drop (its choice): an
    untapped land before a tapped one, then a land that makes both {U} and {G}
    before one that makes one of them; equal ranks go by name, last name
    first (Island before Forest)."""

    def test_dreamroot_cascade_makes_green_or_blue(self):
        # Dreamroot Cascade: "enters tapped unless you control two or more
        # other lands. {T}: Add {G} or {U}." Island, Island, then the Cascade
        # (untapped, two other lands): {U}{U} and {G} or {U} pay Zimone on
        # turn 3.
        stats = one_game(["Island", "Island", "Dreamroot Cascade"])
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((2, 2, 0, 0), (3, 3, 1, 1)))

    def test_sodden_verdure_enters_untapped_with_two_basic_lands_and_makes_green_or_blue(self):
        # Sodden Verdure: "({T}: Add {G} or {U}.) This land enters tapped
        # unless you control two or more basic lands." Island, Forest, then
        # the Verdure on turn 3 (two basic lands: untapped): three mana pay
        # Zimone that turn.
        stats = one_game(["Island", "Forest", "Sodden Verdure"])
        self.assertEqual(figures(stats, 3), (3, 2, 2, 1))

    def test_vineglimmer_snarl_makes_green_or_blue(self):
        # Vineglimmer Snarl: "{T}: Add {G} or {U}." Its entry stays the
        # module's stand-in for the reveal (untapped with one other land out).
        # Island, then the Snarl (untapped), then Island: {G} from turn 2,
        # Zimone on turn 3.
        stats = one_game(["Island", "Island", "Vineglimmer Snarl"])
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((2, 2, 1, 0), (3, 3, 1, 1)))

    def test_filter_lands_are_netted_to_one_green_or_blue(self):
        # Overflowing Basin ("{1}, {T}: Add {G}{U}.", table: one {U} or {G})
        # and Flooded Grove ("{T}: Add {C}. {G/U}, {T}: Add {G}{G}, {G}{U}, or
        # {U}{U}.", table: one {U}, {G} or {C}) are netted: one free mana of
        # their colours (decision 1). Each enters untapped and makes both
        # colours, so it is the first land drop; then two Islands, and Zimone
        # on turn 3.
        for land in ("Overflowing Basin", "Flooded Grove"):
            with self.subTest(land=land):
                stats = one_game(["Island", "Island", land])
                self.assertEqual((figures(stats, 1), figures(stats, 3)), ((1, 1, 1, 0), (3, 3, 1, 1)))

    def test_exotic_orchard_makes_the_commanders_colours(self):
        # Exotic Orchard: "{T}: Add one mana of any color that a land an
        # opponent controls could produce." Read as the commander's colours
        # (table: cmd), {G} or {U}. It is the first land drop; Zimone on turn 3.
        stats = one_game(["Island", "Island", "Exotic Orchard"])
        self.assertEqual((figures(stats, 1), figures(stats, 3)), ((1, 1, 1, 0), (3, 3, 1, 1)))

    def test_simic_growth_chamber_makes_green_and_blue(self):
        # Simic Growth Chamber: "This land enters tapped. ... {T}: Add {G}{U}."
        # (its return of a land stays abstracted). Island, Island, the
        # Chamber on turn 3 (tapped: two mana), then turn 4: {U}{U}{G}{U}.
        stats = one_game(["Island", "Island", "Simic Growth Chamber"])
        self.assertEqual((figures(stats, 3), figures(stats, 4)), ((2, 2, 0, 0), (4, 3, 1, 1)))

    def test_fabled_passage_is_cracked_for_a_basic_tapped_below_four_lands(self):
        # Fabled Passage: "{T}, Sacrifice this land: Search your library for a
        # basic land card, put it onto the battlefield tapped, then shuffle.
        # Then if you control four or more lands, untap that land." The
        # module's basic search takes an Island while the lands out that make
        # {U} are no more than those that make {G}, else a Forest, falling
        # back to the other; here the library's only basic is a Forest.
        # (A) The Passage is the only land of the kept seven (Sol Ring is the
        # second mana card the hand keeps on): the first land drop. The
        # Forest enters tapped (one land): no mana on turn 1 and a tapped
        # land drop.
        first = one_game(["Fabled Passage", "Sol Ring"], bottom=["Forest"])
        self.assertEqual((figures(first, 1), first["tapped_land_turns"][1]), ((0, 0, 0, 0), 1))
        # (B) Island, Island, then the Passage drawn on turn 3: three lands,
        # the Forest stays tapped; Zimone on turn 4.
        third = one_game(["Island", "Island"], draws=[FILLER, FILLER, "Fabled Passage"], bottom=["Forest"])
        self.assertEqual((figures(third, 3), figures(third, 4)), ((2, 2, 0, 0), (3, 2, 1, 1)))
        # (C) Three Islands, then the Passage drawn on turn 4: four lands, the
        # Forest is untapped: Zimone on turn 4.
        fourth = one_game(["Island", "Island", "Island"], draws=[FILLER, FILLER, FILLER, "Fabled Passage"],
                          bottom=["Forest"])
        self.assertEqual((figures(fourth, 3), figures(fourth, 4)), ((3, 3, 0, 0), (4, 3, 1, 1)))

    def test_fabled_passage_keeps_its_rank_as_an_untapped_land_of_both_colours(self):
        # The module ranks Fabled Passage as an untapped land that makes {U}
        # and {G} (the plan keeps that rank), above a Forest. Kept seven:
        # Forest and the Passage; the library's only basic is an Island.
        # Turn 1: the Passage, cracked for the Island, which enters tapped
        # (one land): no mana and a tapped land drop. Turn 2: Forest, two
        # mana, an untapped drop. Turn 3: no land, two mana.
        stats = one_game(["Forest", "Fabled Passage"], bottom=["Island"])
        self.assertEqual(([stats["mana_by_turn"][turn][0] for turn in (1, 2, 3)],
                          {turn: stats["tapped_land_turns"][turn] for turn in (1, 2)}),
                         ([0, 2, 2], {1: 1, 2: 0}))

    def test_a_fabled_passage_with_no_basic_to_find_stays_and_makes_no_mana(self):
        # No basic land left in the library: the Passage, the only land of
        # the kept seven, stays on the battlefield as a land and adds no mana
        # (it has no mana ability); Sol Ring ({1}) is never paid.
        stats = one_game(["Fabled Passage", "Sol Ring"])
        self.assertEqual((figures(stats, 1), figures(stats, 2)), ((0, 0, 0, 0), (0, 0, 0, 0)))

    def test_a_colourless_land_still_makes_colourless(self):
        # Reliquary Tower: "{T}: Add {C}." Island, Forest, then the Tower:
        # three mana, Zimone on turn 3.
        stats = one_game(["Island", "Forest", "Reliquary Tower"])
        self.assertEqual(figures(stats, 3), (3, 1, 1, 1))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under twelve fillers:
        # the seven and ten draws never reach it. The run stops on it all the
        # same, naming the card and the module, instead of reading it as
        # colourless. (Every land of the deck is played through the run by
        # the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_exponential_growth: .*Probe Land"):
            one_game(["Island"] * 3, bottom=["Probe Land"], metadata=metadata)


if __name__ == "__main__":
    unittest.main()
