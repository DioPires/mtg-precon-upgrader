"""scripts/mana_simulation_the_white_forge.py through its public functions.

Expected values are read off the card texts (scripts/card_lookup.py,
2026-11-30): Sol Ring {1}, adds {C}{C}; Arcane Signet {2}, adds one mana of
the commander's color identity (white); The Mind Stone {1}{W}, adds {W};
White Auracite {2}{W}{W}, adds {W}. Plains adds {W}, Darksteel Citadel {C}.
A rock's mana can pay for the next rock the turn it enters; mana spent on one
rock cannot pay for another.

The land readings (data/card-metadata.json and tests/fixtures/goldfish_mana.json,
2026-12-21): Lotus Field "This land enters tapped. / When this land enters,
sacrifice two lands. / {T}: Add three mana of any one color."; Monumental
Henge "This land enters tapped unless you control a Plains. / {T}: Add {W}.";
Nykthos, Shrine to Nyx "{T}: Add {C}." (its devotion ability read as {C}, a
floor); Urza's Saga's "{T}: Add {C}." from chapter I until it is sacrificed
after chapter III (lore counters as it enters and after each draw step);
Ancient Den and Eiganjo, Seat of the Empire add {W}; Emeria, the Sky Ruin
enters tapped and adds {W}; Buried Ruin, Inventors' Fair, Reliquary Tower,
Scavenger Grounds, Tyrite Sanctum and War Room add {C}. Minas Tirith enters
untapped here (the module's stated stand-in for "unless you control a
legendary creature", kept by the mana-table fix).

How the module plays Lotus Field (the goldfish's play, owner-approved
2026-11-30): it is held until two other lands are out; its trigger takes two
of them, which are tapped for mana first (that mana is this turn's), in the
goldfish's order (least_mana_first): the least mana a turn first, Nykthos's
devotion ability counting one more, then the fewest colours, then by name.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_the_white_forge")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "the-white-forge" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def turns(stats, key, n):
    return [stats[key][t][0] for t in range(1, n + 1)]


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
        # Four Plains, no land drop. Each rock of the rock table that the deck
        # lists, alone in the hand, is cast. The module records the turn's
        # mana as everything the board makes, the Plains that paid for the
        # rock included (its convention, not the card text): the four Plains
        # ({W} each) plus the rock's mana from its text, as ({W}, {C}) counts.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        expected = {"Arcane Signet": (5, 0), "Sol Ring": (4, 2), "The Mind Stone": (5, 0),
                    "White Auracite": (5, 0)}
        self.assertEqual(deck_rocks, sorted(expected))
        for rock in deck_rocks:
            with self.subTest(rock=rock):
                st = state([rock], lands=["Plains"] * 4)
                st.play_turn(4)
                pool = st.mana_per_turn[-1]
                self.assertEqual((st.battlefield_rocks, rock in st.hand, (pool.W, pool.C)),
                                 ([rock], False, expected[rock]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Sol Ring", ["Plains"], [], True),                                  # {1}
            ("Arcane Signet", ["Plains", "Plains"], [], True),                   # {2}
            ("The Mind Stone", ["Plains", "Darksteel Citadel"], [], True),       # {1}{W}
            ("White Auracite", ["Plains", "Plains"], ["Sol Ring"], True),        # {2}{W}{W}
            # One mana short, or the colour missing: not cast.
            ("Arcane Signet", ["Plains"], [], False),
            ("The Mind Stone", ["Plains"], [], False),
            ("The Mind Stone", ["Darksteel Citadel"], ["Sol Ring"], False),      # no {W}
            ("White Auracite", ["Plains"] * 3, [], False),
            ("White Auracite", ["Plains", "Darksteel Citadel"], ["Sol Ring"], False),  # one {W}
        ]
        for rock, lands, rocks, cast in cases:
            with self.subTest(rock=rock, lands=lands, rocks=rocks):
                st = state([rock], lands=lands, rocks=rocks)
                st.play_turn(4)
                self.assertEqual(rock in st.battlefield_rocks, cast)

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        cases = [
            # Two Plains pay Arcane Signet; two Plains and its {W} are three,
            # one short of White Auracite.
            (["Plains"] * 4, ["Arcane Signet", "White Auracite"], ["Arcane Signet"]),
            # Plains pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
            (["Plains"], ["Sol Ring", "Arcane Signet"], ["Sol Ring", "Arcane Signet"]),
            # Plains: Sol Ring; {C}{C}: Arcane Signet; Plains and the Signet's
            # {W}: The Mind Stone; its {W} alone cannot pay White Auracite.
            (["Plains", "Plains"], ["Sol Ring", "Arcane Signet", "The Mind Stone", "White Auracite"],
             ["Sol Ring", "Arcane Signet", "The Mind Stone"]),
        ]
        for lands, hand, want in cases:
            with self.subTest(lands=lands, hand=hand):
                st = state(hand, lands=lands)
                st.play_turn(4)
                self.assertEqual(st.battlefield_rocks, want)

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Mind Stone, Pearl Medallion and Basalt Monolith are not in the rock
        # table (the deck runs none of them): with four Plains each stays in
        # the hand.
        for card in ("Mind Stone", "Pearl Medallion", "Basalt Monolith"):
            with self.subTest(card=card):
                st = state([card], lands=["Plains"] * 4)
                st.play_turn(4)
                self.assertEqual((st.battlefield_rocks, card in st.hand), ([], True))


class LandRowTests(unittest.TestCase):
    """The rows of the mana-table fix (owner-approved 2026-11-30), each
    through one pinned game of run_simulation: mana_by_turn and w_by_turn are
    the board's mana at the end of each turn, lands sacrificed that turn
    included for the mana tapped from them first; tapped_land_turns counts
    the games whose turn-1 or turn-2 land drop entered tapped."""

    def test_monumental_henge_enters_tapped_without_a_plains(self):
        # The kept seven: Monumental Henge, Darksteel Citadel and five
        # fillers. Turn 1: Darksteel Citadel (the Henge would enter tapped).
        # Turn 2: the Henge, tapped (no Plains): {C} only. Turn 3: {W}{C}.
        stats = pinned_game(["Monumental Henge", "Darksteel Citadel"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "w_by_turn", 3),
                          stats["tapped_land_turns"]),
                         ([1, 1, 2], [0, 0, 1], {1: 0, 2: 1}))

    def test_monumental_henge_enters_untapped_beside_a_plains(self):
        # The kept seven: Plains, Monumental Henge and five fillers. Turn 1:
        # Plains. Turn 2: the Henge, untapped beside the Plains: {W}{W}.
        stats = pinned_game(["Plains", "Monumental Henge"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), stats["tapped_land_turns"]),
                         ([1, 2], {1: 0, 2: 0}))

    def test_lotus_field_is_held_until_two_other_lands_then_takes_them(self):
        # The kept seven: Lotus Field, Plains and five fillers; turn 3 draws
        # a Plains. Turn 1: Plains. Turn 2: one other land out, so Lotus
        # Field is held: no land drop, 1. Turn 3: the second Plains, 2.
        # Turn 4: Lotus Field enters tapped and takes both Plains, tapped
        # first: {W}{W} this turn. Turn 5: Lotus Field alone, {W}{W}{W}.
        stats = pinned_game(["Lotus Field", "Plains"] + [FILLER] * 5,
                            rest=[FILLER] * 8 + [FILLER, "Plains", FILLER, FILLER])
        self.assertEqual((turns(stats, "mana_by_turn", 5), turns(stats, "w_by_turn", 5)),
                         ([1, 1, 2, 2, 3], [1, 1, 2, 2, 3]))

    def test_lotus_field_takes_the_lands_with_the_least_mana_first(self):
        # The kept seven: Plains, Darksteel Citadel, Nykthos, Shrine to Nyx,
        # Lotus Field and three fillers. Turns 1-3: Plains, Nykthos, Darksteel
        # Citadel. Turn 4: Lotus Field takes Darksteel Citadel and the Plains
        # (one mana each; Nykthos ranks as two), tapped first: {W}{C} and
        # Nykthos's {C}, 3. Turn 5: Nykthos's {C} and Lotus Field's
        # {W}{W}{W}, 4.
        stats = pinned_game(["Plains", "Darksteel Citadel", "Nykthos, Shrine to Nyx", "Lotus Field"]
                            + [FILLER] * 3)
        self.assertEqual((turns(stats, "mana_by_turn", 5), turns(stats, "w_by_turn", 5)),
                         ([1, 2, 3, 3, 4], [1, 1, 1, 1, 3]))

    def test_urzas_saga_still_leaves_after_lotus_field_takes_two_lands(self):
        # The kept seven: Plains, Ancient Den, Urza's Saga, Lotus Field and
        # three fillers. Turns 1-3: Plains, Ancient Den, Urza's Saga. Turn 4:
        # Lotus Field takes Ancient Den and the Plains (by name, before the
        # Saga), tapped first: {W}{W} and the Saga's {C}, 3. Turn 5: the
        # Saga's chapter III; it is sacrificed: Lotus Field's {W}{W}{W}, 3.
        stats = pinned_game(["Plains", "Ancient Den", "Urza's Saga", "Lotus Field"] + [FILLER] * 3)
        self.assertEqual((turns(stats, "mana_by_turn", 6), turns(stats, "w_by_turn", 6)),
                         ([1, 2, 3, 3, 3, 3], [1, 2, 2, 2, 3, 3]))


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
        with self.assertRaisesRegex(ValueError, f"mana_simulation_the_white_forge.*{made_up}"):
            pinned_game(["Plains"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)


if __name__ == "__main__":
    unittest.main()
