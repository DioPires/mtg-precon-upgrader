"""scripts/mana_simulation_tidal_legion.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2} and Commander's
Sphere {3}, one mana of the commander's color identity (blue); Thought Vessel
{2}, adds {C}; Patchwork Banner {3}, one mana of any color (the module counts
it as {U}, the one colour this deck uses). Island
adds {U}. A rock's mana can pay for the next rock the turn it enters; mana
spent on one rock cannot pay for another.

Lands (data/card-metadata.json, 2026-12-21): "{T}: Add {U}." on Island,
Mystic Sanctuary, Rivendell, Lonely Sandbar, Cephalid Coliseum, Seat of the
Synod and Soporific Springs (the land face of Sink into Stupor); "{T}: Add
{C}." on Fountainport, Reliquary Tower, Command Beacon, Ash Barrens and Three
Tree City (its {2} ability is not read: the module's floor).
"""

import copy
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_tidal_legion")
import mana_engine_lib
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "tidal-legion" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # never a land drop or a mana card here
BLANK = "Filler Card"             # no card of the game: never a land, a mana source or a castable spell
METADATA[BLANK] = {"type_line": "Sorcery"}
SINK = "Sink into Stupor // Soporific Springs"


# A card of the deck ({4}{U}{U}) that is neither a land, a rock nor a payoff,
# and that two or three Islands cannot cast.
COSTLY = "Harmonized Crescendo"


def pinned_game(seven, draws=()):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` padded with COSTLY is the opening hand and
    ``draws`` the draws of turns 1, 2, ... in order, then COSTLY."""
    seven = list(seven) + [COSTLY] * (7 - len(seven))
    order = [COSTLY] * 12 + list(reversed(draws)) + seven
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


def dealt(hand, draws=()):
    """The deck, in the order it is dealt from its end: an opening hand in the
    order the hand holds it, blanks behind it, then the draws of turns 1, 2,
    ... in order, blanks after them."""
    return ([*hand, *[BLANK] * (7 - len(hand)), *draws, *[BLANK] * (12 - len(draws))])[::-1]


def held_game(hand, draws=()):
    """The record of one game dealt so."""
    order = dealt(hand, draws)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


def kept_game(hand, draws=(), last=1):
    """The same game itself after turns 1 to ``last``: which cards are out or
    in the hand, and in what order they came out, is in no figure of the
    record."""
    order = dealt(hand, draws)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        kept = sim.commander_mulligan(list(order), METADATA, {
            card for card in order if card == SINK or "Land" in METADATA.get(card, {}).get("type_line", "")})
    for turn in range(1, last + 1):
        kept.play_turn(turn)
    return kept


def turns(stats, key, n):
    """A figure of the one game on turns 1 to ``n``."""
    return [figure[0] if isinstance(figure := stats[key][t], list) else figure for t in range(1, n + 1)]


class RockCastTests(unittest.TestCase):
    """The texts of the five rocks are above. The Islands are played one a
    turn; Namor the Sub-Mariner ({1}{U}{U}) is cast after the rocks, from what
    they leave."""

    def test_every_rock_the_deck_runs_is_cast(self):
        # Three Islands, the rock drawn on T3. The turn's points as ({U}, {C})
        # counts: the three Islands, then what is left once the rock is paid
        # plus the rock's mana; after Sol Ring, {U}{U}{C}{C} also pay Namor, a
        # third point. The points after the rock are in no figure of the
        # record (a turn's figures are its highest points), and they are what
        # the rock's cost and mana come down to.
        expected = {"Arcane Signet": [(3, 0), (2, 0)], "Commander's Sphere": [(3, 0), (1, 0)],
                    "Patchwork Banner": [(3, 0), (1, 0)], "Sol Ring": [(3, 0), (2, 2), (0, 1)],
                    "Thought Vessel": [(3, 0), (1, 1)]}
        self.assertEqual(sorted({card["name"] for card in DECK["decklist"]} & set(sim.ROCK_DEFS)), sorted(expected))
        blue, colourless = (mana_engine_lib.BIT[symbol] for symbol in "UC")
        for rock, points in expected.items():
            with self.subTest(rock=rock):
                kept = kept_game(["Island"] * 3, [BLANK, BLANK, rock], last=3)
                self.assertEqual((kept.rocks, rock in kept.hand,
                                  [(point.pool.count(blue), point.pool.count(colourless)) for point in kept.points]),
                                 ([rock], False, points))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # The rock and as many Islands as it costs: cast on the turn of the
        # last one, its mana there from the next turn on (Sol Ring's {C}{C} on
        # its own turn already is that turn's most). One Island fewer, the rock
        # drawn on T1 (a paid mulligan bottoms a rock the hand cannot cast):
        # never cast, still in the hand, and the total stays at the Islands.
        for rock, cost, mana, blue in (("Sol Ring", 1, [2, 3], [1, 1]), ("Arcane Signet", 2, [1, 2, 3], [1, 2, 3]),
                                       ("Thought Vessel", 2, [1, 2, 3], [1, 2, 2]),
                                       ("Commander's Sphere", 3, [1, 2, 3, 4], [1, 2, 3, 4]),
                                       ("Patchwork Banner", 3, [1, 2, 3, 4], [1, 2, 3, 4])):
            with self.subTest(rock=rock, islands=cost):
                stats = held_game(["Island"] * cost + [rock])
                self.assertEqual((turns(stats, "mana_by_turn", cost + 1), turns(stats, "u_by_turn", cost + 1)),
                                 (mana, blue))
                self.assertEqual(kept_game(["Island"] * cost + [rock], last=cost).rocks, [rock])
            if cost > 1:
                with self.subTest(rock=rock, islands=cost - 1):
                    self.assertEqual(turns(held_game(["Island"] * (cost - 1), [rock]), "mana_by_turn", cost + 1),
                                     [*range(1, cost), cost - 1, cost - 1])
                    kept = kept_game(["Island"] * (cost - 1), [rock], last=cost + 1)
                    self.assertEqual((kept.rocks, rock in kept.hand), ([], True))

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        # Two Islands pay the Signet on T2; its {U} alone cannot pay the
        # Sphere's {3}. T3: 3, which pay it; T4: 4. (The Sphere on T2: 4 on
        # T3.)
        hand = ["Island", "Island", "Arcane Signet", "Commander's Sphere"]
        self.assertEqual(turns(held_game(hand), "mana_by_turn", 4), [1, 2, 3, 4])
        self.assertEqual([kept_game(hand, last=turn).rocks for turn in (1, 2, 3)],
                         [[], ["Arcane Signet"], ["Arcane Signet", "Commander's Sphere"]])

    def test_a_rocks_mana_pays_for_the_next_rock_the_turn_it_enters(self):
        # T1: the Island pays Sol Ring, its {C}{C}, 2, the Signet. T2: two
        # Islands, {C}{C} and the Signet's {U}, 5. The Sphere takes {C}{C} and
        # {U} and adds {U}: {U}{U}{U}, which pay the Banner. T3: the five and
        # the {U} of each, 7, five of them {U}. (The Banner waiting for T3: 6.)
        hand = ["Island", "Island", "Sol Ring", "Arcane Signet", "Commander's Sphere", "Patchwork Banner"]
        stats = held_game(hand)
        self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "u_by_turn", 3)), ([2, 5, 7], [1, 3, 5]))
        self.assertEqual([kept_game(hand, last=turn).rocks for turn in (1, 2)],
                         [["Sol Ring", "Arcane Signet"],
                          ["Sol Ring", "Arcane Signet", "Commander's Sphere", "Patchwork Banner"]])

    def test_three_rocks_are_cast_in_one_turn(self):
        # T1 the Island, 1. T2 Lonely Sandbar, tapped: 1, short of the Signet.
        # T3 Soporific Springs, untapped, {U}{U}{U}, and Sol Ring drawn: {U}
        # pays it, {U}{U}{C}{C}, 4; {C}{C} pay the Signet, {U}{U}{U}; they pay
        # the Sphere, {U}. T4, no land: three lands, {C}{C}, {U} and {U}, 7,
        # five of them {U}. (Two rocks a turn: no Sphere until T4.)
        hand = ["Island", "Lonely Sandbar", SINK, "Arcane Signet", "Commander's Sphere"]
        draws = [BLANK, BLANK, "Sol Ring"]
        stats = held_game(hand, draws)
        self.assertEqual((turns(stats, "mana_by_turn", 4), turns(stats, "u_by_turn", 4)), ([1, 1, 4, 7], [1, 1, 3, 5]))
        self.assertEqual([kept_game(hand, draws, last=turn).rocks for turn in (2, 3)],
                         [[], ["Sol Ring", "Arcane Signet", "Commander's Sphere"]])

    def test_the_rocks_are_tried_in_the_tables_order_whatever_the_hands(self):
        # Two Islands, the Signet and the Vessel, {2} each, in either order: T2
        # casts the Signet, T3 has {U}{U}{U}. (The Vessel first: two {U}.)
        for rocks in (["Arcane Signet", "Thought Vessel"], ["Thought Vessel", "Arcane Signet"]):
            with self.subTest(rocks=rocks):
                self.assertEqual(turns(held_game(["Island", "Island", *rocks]), "u_by_turn", 3), [1, 2, 3])
        # Three Islands, the Sphere {3} in the hand, the Vessel {2} drawn on
        # T3: the Vessel, and T4 has {U}{U}{U}{C}. (The Sphere: four {U}.)
        self.assertEqual(turns(held_game(["Island"] * 3 + ["Commander's Sphere"], [BLANK, BLANK, "Thought Vessel"]),
                               "u_by_turn", 4), [1, 2, 3, 3])
        # Three Islands, the Sphere and the Banner, {3} and {U} each, in either
        # order: T3 casts the Sphere, T4 the Banner. No figure tells the two.
        for rocks in (["Commander's Sphere", "Patchwork Banner"], ["Patchwork Banner", "Commander's Sphere"]):
            with self.subTest(rocks=rocks):
                self.assertEqual([kept_game(["Island"] * 3 + rocks, last=turn).rocks for turn in (3, 4)],
                                 [["Commander's Sphere"], ["Commander's Sphere", "Patchwork Banner"]])

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # The deck runs none of these three artifacts that make mana: the
        # Chalice {0}, the Powerstone and the Monolith {3} each. Three Islands:
        # the total stays 3 after T3, no rock is out and the card is still in
        # the hand: a castable spell from T3 at {3}, never at {0} (a cost that
        # takes no mana is passed over in every module).
        for card, castable in (("Everflowing Chalice", [0, 0, 0, 0, 0]), ("Worn Powerstone", [0, 0, 1, 1, 1]),
                               ("Basalt Monolith", [0, 0, 1, 1, 1])):
            with self.subTest(card=card):
                hand = ["Island"] * 3 + [card]
                stats, kept = held_game(hand), kept_game(hand, last=5)
                self.assertEqual((turns(stats, "mana_by_turn", 5), turns(stats, "castable_spell_by_turn", 5),
                                  kept.rocks, card in kept.hand), ([1, 2, 3, 3, 3], castable, [], True))


class CastOrderTests(unittest.TestCase):
    """A turn casts the rocks, then Namor the Sub-Mariner ({1}{U}{U}), once,
    then the payoffs in the order the hand holds them, each paid from what is
    left. Costs: Deeproot Pilgrimage {1}{U}, Lullmage Mentor {1}{U}{U},
    Roaming Throne {4}, Kindred Discovery {3}{U}{U}, Hullbreaker Horror
    {5}{U}{U}. The engine is ready with two or more payoffs cast. What was
    cast is no longer castable from the hand."""

    def test_the_commander_comes_first_when_the_turn_pays_for_one_of_the_two(self):
        # T3: three Islands pay Namor, though the hand holds the Mentor. T4
        # draws Rivendell, untapped beside him ("unless you control a
        # legendary creature"): 4 mana, which pay the Mentor. T5: nothing
        # castable. (The Mentor on T3: Rivendell enters tapped, 3 on T4.)
        stats = held_game(["Island"] * 3 + ["Lullmage Mentor"], [BLANK, BLANK, BLANK, "Rivendell"])
        self.assertEqual((turns(stats, "mana_by_turn", 4), turns(stats, "castable_spell_by_turn", 5),
                          stats["commander_castable_turn"]), ([1, 2, 3, 4], [0, 0, 1, 1, 0], [3]))

    def test_the_commander_and_a_payoff_are_cast_when_the_turn_pays_for_both(self):
        # T1: the Island pays Sol Ring, {C}{C} the Signet. T2: {U}{U}{U}{C}{C}:
        # Namor takes {C}{U}{U}; the {U}{C} left do not pay the Mentor, first
        # in the hand, and pay the Pilgrimage: one payoff. T3, no land, 5
        # again: the Mentor, the second. T4: nothing castable. (The payoffs
        # first: both on T2. Namor cast again on T3: no Mentor.)
        stats = held_game(["Island", "Island", "Sol Ring", "Arcane Signet", "Lullmage Mentor", "Deeproot Pilgrimage"])
        self.assertEqual((turns(stats, "engine_ready_by_turn", 4), turns(stats, "castable_spell_by_turn", 4),
                          stats["commander_castable_turn"]), ([0, 0, 1, 1], [0, 1, 1, 0], [2]))

    def test_the_payoffs_are_cast_in_the_order_the_hand_holds_them(self):
        # Four Islands. T3 Namor. T4 the Sphere, drawn, takes three: {U}{U}
        # pay neither payoff. T5, 5 mana, draws the Pilgrimage {2}. The Throne
        # {4} first in the hand: it alone; T6 the Mentor {3} and the
        # Pilgrimage. The Mentor first: it and the Pilgrimage, two payoffs, on
        # T5. (One order for both hands gives one record for both.)
        found = [turns(held_game(["Island"] * 4 + [first], [BLANK, BLANK, second, "Commander's Sphere",
                                                             "Deeproot Pilgrimage"]), "engine_ready_by_turn", 6)
                 for first, second in (("Roaming Throne", "Lullmage Mentor"), ("Lullmage Mentor", "Roaming Throne"))]
        self.assertEqual(found, [[0, 0, 0, 0, 0, 1], [0, 0, 0, 0, 1, 1]])

    def test_the_engine_is_ready_from_the_turn_the_second_payoff_is_cast(self):
        # Four Islands. T2 the Pilgrimage, one. T3 Namor. T4 the Mentor, two.
        # T5 the Throne, three. T6: nothing left to cast.
        stats = held_game(["Island"] * 4 + ["Deeproot Pilgrimage", "Lullmage Mentor", "Roaming Throne"])
        self.assertEqual((turns(stats, "engine_ready_by_turn", 6), turns(stats, "castable_spell_by_turn", 6)),
                         ([0, 0, 0, 1, 1, 1], [0, 1, 1, 1, 1, 0]))

    def test_the_five_payoffs_are_cast_and_no_other_spell(self):
        # Seven Islands, one a turn, and one spell of the deck, drawn on T1;
        # none costs more than seven mana. From T7 on, Namor being out since
        # T3, seven mana pay for any of them: a payoff has left the hand by
        # T10, any other spell is still castable from it.
        spells = [card["name"] for card in DECK["decklist"]
                  if "Land" not in METADATA[card["name"]]["type_line"] and card["name"] not in sim.ROCK_DEFS]
        self.assertEqual([spell for spell in spells
                          if not held_game(["Island"] * 7, [spell])["castable_spell_by_turn"][10]],
                         ["Deeproot Pilgrimage", "Lullmage Mentor", "Kindred Discovery", "Hullbreaker Horror",
                          "Roaming Throne"])

    def test_karns_temporal_sundering_is_castable_with_no_legendary_permanent(self):
        # {4}{U}{U}, a legendary sorcery: "You may cast a legendary sorcery
        # only if you control a legendary creature or planeswalker." Kept
        # reading (owner, 2026-12-27): castable on its mana alone. T1 to T4
        # four lands of {C}; T5 and T6 draw an Island each. T5, one {U}: no
        # Namor. T6: six mana at the land drop, Namor not out, pay the
        # Sundering; then they pay Namor, and three are left. (By the text:
        # not before T7.)
        stats = held_game(["Reliquary Tower", "Fountainport", "Command Beacon", "Ash Barrens",
                           "Karn's Temporal Sundering"], [BLANK] * 4 + ["Island", "Island"])
        self.assertEqual((turns(stats, "castable_spell_by_turn", 7), stats["commander_castable_turn"]),
                         ([0, 0, 0, 0, 0, 1, 1], [6]))


class RivendellTests(unittest.TestCase):
    """"Rivendell enters tapped unless you control a legendary creature.
    {T}: Add {U}." The module reads Namor the Sub-Mariner alone, once he has
    been cast."""

    def test_it_enters_untapped_with_the_commander_out(self):
        # T3: three Islands pay Namor. T4 draws Rivendell: 4, all {U}.
        stats = held_game(["Island"] * 3, [BLANK, BLANK, BLANK, "Rivendell"])
        self.assertEqual((turns(stats, "mana_by_turn", 5), turns(stats, "u_by_turn", 5)),
                         ([1, 2, 3, 4, 4], [1, 2, 3, 4, 4]))

    def test_it_enters_tapped_without_him(self):
        # T1 to T3 lands of {C}, which do not pay {1}{U}{U}. T4 draws
        # Rivendell, tapped: 3, no {U}. T5: 4, one {U}.
        stats = held_game(["Reliquary Tower", "Fountainport", "Command Beacon"], [BLANK, BLANK, BLANK, "Rivendell"])
        self.assertEqual((turns(stats, "mana_by_turn", 5), turns(stats, "u_by_turn", 5)),
                         ([1, 2, 3, 3, 4], [0, 0, 0, 0, 1]))

    def test_it_is_played_before_he_is_cast(self):
        # T1, T2 two Islands. T3 draws Rivendell, tapped: 2, and Namor waits.
        # T4: 3, which pay him. With the Signet cast on T2, T3 has 3 mana
        # beside the tapped Rivendell, which pay him: the turn's land entered
        # before him. T4: 4.
        for hand, mana, turn in ((["Island", "Island"], [1, 2, 2, 3], 4),
                                 (["Island", "Island", "Arcane Signet"], [1, 2, 3, 4], 3)):
            with self.subTest(hand=hand):
                stats = held_game(hand, [BLANK, BLANK, "Rivendell"])
                self.assertEqual((turns(stats, "mana_by_turn", 4), stats["commander_castable_turn"]), (mana, [turn]))

    def test_its_place_in_the_land_drop_follows_how_it_enters(self):
        # No Namor: Fountainport ({C}) on T1, Rivendell on T2, tapped: 1. With
        # him out since T3, Rivendell on T4, {U} 4, and Fountainport on T5
        # (Fountainport first: {U} 3 on T4).
        stats = held_game(["Rivendell", "Fountainport"])
        self.assertEqual((turns(stats, "mana_by_turn", 3), stats["tapped_land_turns"]), ([1, 1, 2], {1: 0, 2: 1}))
        stats = held_game(["Island"] * 3 + ["Fountainport", "Rivendell"])
        self.assertEqual((turns(stats, "mana_by_turn", 5), turns(stats, "u_by_turn", 5)),
                         ([1, 2, 3, 4, 5], [1, 2, 3, 4, 4]))

    def test_beside_him_it_comes_after_the_other_untapped_blue_lands(self):
        # Namor out since T3, all three enter untapped and tap for {U}: Island,
        # then Seat of the Synod, the later name, then Rivendell. No figure
        # tells them apart.
        self.assertEqual(kept_game(["Rivendell", "Seat of the Synod"] + ["Island"] * 4, last=6).lands,
                         ["Island"] * 4 + ["Seat of the Synod", "Rivendell"])


class SinkIntoStuporTests(unittest.TestCase):
    """Sink into Stupor {1}{U}{U}, an instant // Soporific Springs: "As this
    land enters, you may pay 3 life. If you don't, it enters tapped. {T}: Add
    {U}." Kept reading (owner, 2026-12-27): the life is paid while fewer than
    six lands are out; in the hand it is a castable spell too."""

    def test_the_life_is_paid_beside_five_lands(self):
        # T6: the sixth land, untapped: 6. In the hand it is castable from
        # T3's three Islands to T5.
        stats = held_game(["Island"] * 5 + [SINK])
        self.assertEqual((turns(stats, "mana_by_turn", 7), turns(stats, "castable_spell_by_turn", 7)),
                         ([1, 2, 3, 4, 5, 6, 6], [0, 0, 1, 1, 1, 0, 0]))

    def test_it_is_not_paid_beside_six(self):
        # T7: the seventh land, tapped: 6. T8: 7.
        stats = held_game(["Island"] * 5 + [SINK], ["Island"])
        self.assertEqual((turns(stats, "mana_by_turn", 8), turns(stats, "castable_spell_by_turn", 8)),
                         ([1, 2, 3, 4, 5, 6, 6, 7], [0, 0, 1, 1, 1, 1, 0, 0]))

    def test_it_is_played_after_a_land_that_enters_tapped(self):
        # T1 Lonely Sandbar, tapped: 0. T2 Soporific Springs, untapped: 2.
        stats = held_game([SINK, "Lonely Sandbar"])
        self.assertEqual((turns(stats, "mana_by_turn", 2), stats["tapped_land_turns"]), ([0, 2], {1: 1, 2: 0}))

    def test_it_is_a_mana_source_and_a_land_of_the_kept_hand(self):
        # An Island and Sink: two sources, kept, two lands.
        stats = held_game(["Island", SINK])
        self.assertEqual((dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"])), ({0: 1}, {2: 1}))


class MulliganTests(unittest.TestCase):
    def test_which_hands_are_mulliganed(self):
        # The lands and, where the hand can cast them, the rocks and
        # Hydro-Channeler {1}{U} are sources: an Island casts Sol Ring alone.
        # More than five lands go back. A hand mulliganed is dealt the same
        # again, and kept after the second.
        hands = [(["Island"], 2), (["Island", "Sol Ring"], 0), (["Island", "Arcane Signet"], 2),
                 (["Island", "Thought Vessel"], 2), (["Island", "Commander's Sphere"], 2),
                 (["Island", "Patchwork Banner"], 2), (["Island"] * 5, 0), (["Island"] * 6, 2), (["Island"] * 7, 2),
                 (["Island", "Sapphire Medallion"], 2), (["Island", "Hydro-Channeler"], 2)]
        for hand, mulligans in hands:
            with self.subTest(hand=hand):
                self.assertEqual(dict(held_game(hand)["mulligan_attempts"]), {mulligans: 1})


class MysticSanctuaryTests(unittest.TestCase):
    def test_another_sanctuary_is_one_of_the_three_islands(self):
        # Land, Island: "enters tapped unless you control three or more other
        # Islands." Two copies, which the deck does not hold: with one, no game
        # tells "Island" from "Basic". T3: two Islands out, tapped, 2. T4: two
        # Islands and the first Sanctuary out, untapped, 4.
        self.assertEqual(turns(held_game(["Island", "Island", "Mystic Sanctuary", "Mystic Sanctuary"]),
                               "mana_by_turn", 5), [1, 2, 2, 4, 4])


class LandOrderTests(unittest.TestCase):
    """The land drop's order on an empty battlefield, written lowest first. A
    land that enters untapped comes before one that enters tapped; then
    Island, then the other lands of {U}, then those of {C}; Sink into Stupor
    after every other land; a tie goes to the later name. Mystic Sanctuary (no
    three Islands out) and Rivendell (no Namor) enter tapped here."""

    ORDER = [SINK, "Lonely Sandbar", "Mystic Sanctuary", "Rivendell", "Ash Barrens", "Command Beacon", "Fountainport",
             "Reliquary Tower", "Three Tree City", "Cephalid Coliseum", "Seat of the Synod", "Island"]

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Off the kept game: the record does not say which land was bottomed.
        # Two sevens of blanks (no source, mulliganed), then a seven of lands,
        # kept with one bottomed: of each neighbouring pair of ORDER, with
        # either of the two held six times, the lower.
        self.assertEqual(set(self.ORDER), {card["name"] for card in DECK["decklist"]
                                           if "Land" in METADATA[card["name"]]["type_line"]})
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    rest = [BLANK] * 14
                    deals = iter([seven + rest, seven + rest, rest + seven])
                    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
                        kept = sim.commander_mulligan(seven + rest, METADATA, set(seven))
                    self.assertEqual((kept.mulligan_attempt, kept.library[0], len(kept.hand)), (2, lower, 6))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: 27 Islands and ten other
        # lands, five rocks, 57 other cards, Sink into Stupor // Soporific
        # Springs among them: published as a spell, though it is played as a
        # land (kept reading; owner, 2026-12-27). A swap that moves these
        # counts updates them by hand. No run shows them all: the console
        # prints the lands, rocks and spells, not which card is counted where.
        cards = sim.build_decklist(DECK)
        kinds = sim.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), cards.count("Island"), {kind: len(names) for kind, names in kinds.items()}),
                         (99, 27, {"lands": 37, "rocks": 5, "spells": 57}))
        self.assertEqual((sorted(kinds["rocks"]), [kind for kind, names in kinds.items() if SINK in names]),
                         (["Arcane Signet", "Commander's Sphere", "Patchwork Banner", "Sol Ring", "Thought Vessel"],
                          ["spells"]))


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's rocks, the
    commander and the payoffs are paid from one pool, so mana spent on one
    does not pay for another, and a payoff that was cast leaves the hand.
    Card texts: Namor the Sub-Mariner {1}{U}{U}, a legendary creature;
    Arcane Signet {2}, one mana of the commander's colours ({U}); Rivendell
    "enters tapped unless you control a legendary creature. {T}: Add {U}.";
    Deeproot Pilgrimage {1}{U}, an enchantment; Lullmage Mentor {1}{U}{U}, a
    creature; Island {U}. The module casts Namor once it can pay for him after
    its rocks; the turn's mana is its highest point (stage 3)."""

    def test_mana_spent_on_a_rock_does_not_pay_for_the_commander(self):
        # Turns 1-3: an Island each (Rivendell would enter tapped). Turn 3
        # draws Arcane Signet: {U}{U}{U} (point 0); two Islands pay it; the
        # third Island and the Signet are {U}{U}, one short of Namor: 3.
        # Turn 4: Rivendell enters tapped (no legendary creature): three
        # Islands and the Signet, 4; they pay Namor. Turn 5: Rivendell too, 5.
        stats = pinned_game(["Island", "Island", "Island", "Rivendell"], draws=[COSTLY, COSTLY, "Arcane Signet"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (3, 4, 5)], [3, 4, 5])

    def test_mana_spent_on_the_commander_does_not_pay_for_a_payoff(self):
        # Turn 2: two Islands pay Deeproot Pilgrimage (one payoff). Turn 3:
        # three Islands pay Namor; nothing is left for Lullmage Mentor, drawn
        # that turn. Turn 4: four Islands pay the Mentor (two payoffs). The
        # engine figure counts the turns with two payoffs out.
        stats = pinned_game(["Island"] * 4 + ["Deeproot Pilgrimage"], draws=[COSTLY, COSTLY, "Lullmage Mentor"])
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (2, 3, 4)], [0, 0, 1])

    def test_a_payoff_that_was_cast_leaves_the_hand(self):
        # Turn 2: at point 0 the hand holds Deeproot Pilgrimage, which the two
        # Islands pay for (castable that turn). From then on the hand holds
        # only Harmonized Crescendo ({4}{U}{U}), which two Islands cannot
        # cast: no castable spell on turns 1 and 3.
        stats = pinned_game(["Island", "Island", "Deeproot Pilgrimage"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 1, 0])


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each card the module pays for (a rock,
    Namor, a payoff), each the pool left plus the mana of what entered that
    turn. Total mana and {U} each take their own highest point; Namor the
    Sub-Mariner ({1}{U}{U}) and a spell in the hand of that moment count as
    castable when one point pays for them. Card texts: Island "{T}: Add
    {U}."; Arcane Signet {2}, one mana of the commander's colour identity
    ({U}); Sol Ring {1}, "{T}: Add {C}{C}."; Tishana's Tidebinder {2}{U};
    Sapphire Medallion {2}; Hydro-Channeler {1}{U}; Harmonized Crescendo
    {4}{U}{U}; Reliquary Tower "{T}: Add {C}."."""

    def signet_game(self):
        # The kept seven: three Islands, Arcane Signet and three Crescendos.
        return pinned_game(["Island", "Island", "Island", "Arcane Signet"])

    def test_lands_that_pay_for_a_rock_do_not_also_cast_the_commander(self):
        # Turn 2: {U}{U} (point 0) pay the Signet, which adds {U}: no point
        # pays Namor's three; the board's end-of-turn three would have.
        stats = self.signet_game()
        self.assertEqual((stats["mana_by_turn"][2][0], stats["commander_by_turn"][2]), (2, 0))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 3: three Islands and the Signet, 4 at point 0, which pays Namor.
        stats = self.signet_game()
        self.assertEqual((stats["mana_by_turn"][3][0], stats["u_by_turn"][3][0], stats["commander_by_turn"][3]),
                         (4, 4, 1))

    def test_sol_ring_cast_this_turn_raises_the_total_but_leaves_one_blue(self):
        # Turn 2 draws Sol Ring: {U}{U} (point 0); one pays Sol Ring:
        # {U}{C}{C}, 3, one {U} short of Namor. {U} is read at its own
        # highest point, point 0: 2. Turn 3 (no land drop): {U}{U}{C}{C} pay
        # him.
        stats = pinned_game(["Island", "Island"], draws=[COSTLY, "Sol Ring"])
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (2, 3)], stats["u_by_turn"][2][0],
                          [stats["commander_by_turn"][t] for t in (2, 3)]), ([3, 4], 2, [0, 1]))

    def test_a_signet_paid_with_colourless_mana_casts_namor_that_turn(self):
        # The kept seven: Island, Sol Ring, Reliquary Tower and four
        # Crescendos; turn 2 draws Arcane Signet. Turn 1: the Island pays Sol
        # Ring. Turn 2: Reliquary Tower: {U}{C}{C}{C} (point 0: 4, one {U},
        # not Namor). Two {C} pay the Signet: {U}{C} and its {U},
        # {U}{U}{C}, 3, which pay Namor ({1}{U}{U}). The record: 4 mana,
        # {U} 2 (after the Signet), Namor castable.
        stats = pinned_game(["Island", "Sol Ring", "Reliquary Tower"], draws=[COSTLY, "Arcane Signet"])
        self.assertEqual((stats["mana_by_turn"][2][0], stats["u_by_turn"][2][0], stats["commander_by_turn"][2]),
                         (4, 2, 1))

    def test_lands_that_pay_for_a_rock_do_not_also_make_a_spell_castable(self):
        # The kept seven: two Islands, Arcane Signet, Tishana's Tidebinder
        # ({2}{U}) and three Crescendos. Turn 2: {U}{U} (point 0) pay the
        # Signet: {U}. Neither point pays the Tidebinder. Turn 3 (no land):
        # two Islands and the Signet do.
        stats = pinned_game(["Island", "Island", "Arcane Signet", "Tishana's Tidebinder"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 0, 1])

    def test_sol_ring_cast_this_turn_makes_a_colourless_spell_castable(self):
        # Turn 1: the Island pays Sol Ring: {C}{C} pays Sapphire Medallion
        # ({2}) but not Hydro-Channeler ({1}{U}): the {U} is spent.
        found = {spell: pinned_game(["Island", "Sol Ring", spell])["castable_spell_by_turn"][1]
                 for spell in ("Sapphire Medallion", "Hydro-Channeler")}
        self.assertEqual(found, {"Sapphire Medallion": 1, "Hydro-Channeler": 0})


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. run_simulation
        # (the function the exporter's chunks run), the shuffle pinned, stops
        # on it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        order = ["Made-up Land"] + [FILLER] * 13 + ["Island"] * 3 + [FILLER] * 4
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            with self.assertRaisesRegex(ValueError, r"mana_simulation_tidal_legion: Made-up Land"):
                sim.run_simulation(list(order), metadata, 1)


if __name__ == "__main__":
    unittest.main()
