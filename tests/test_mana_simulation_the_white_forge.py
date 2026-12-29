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

The other cards (data/card-metadata.json, 2026-12-28): Forsaken Monument {5}
"Whenever you tap a permanent for {C}, add an additional {C}."; Archaeomancer's
Map {2}{W} "search your library for up to two basic Plains cards, reveal them,
put them into your hand"; Solemn Simulacrum {4} "search your library for a basic
land card, put that card onto the battlefield tapped"; Gandalf the White
{3}{W}{W}, read as payable or not and never cast.

How the module plays (its docstring): a turn draws, makes the land drop, then
casts Sol Ring, Arcane Signet, The Mind Stone, White Auracite, the Map, Solemn
and the Monument, in this order, each once and from the mana the ones before it
leave. A generic cost takes {C} before {W}. The land drop takes the first of
these that is in the hand: an untapped Plains, Ancient Den, Urza's Saga,
Monumental Henge, Minas Tirith, Eiganjo, Nykthos, Inventors' Fair, Buried Ruin,
War Room, Tyrite Sanctum, Scavenger Grounds, Reliquary Tower, Darksteel Citadel,
then a Henge that would enter tapped, Lotus Field and Emeria (the places the
module gives them, the later name first among equals).
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_the_white_forge")
import mana_engine_lib

ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "the-white-forge" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # never a land drop or a mana card here
P, DEN, EIGANJO, MINAS = "Plains", "Ancient Den", "Eiganjo, Seat of the Empire", "Minas Tirith"
HENGE, EMERIA, FIELD = "Monumental Henge", "Emeria, the Sky Ruin", "Lotus Field"
NYKTHOS, SAGA, RUIN, FAIR = "Nykthos, Shrine to Nyx", "Urza's Saga", "Buried Ruin", "Inventors' Fair"
CITADEL, TOWER, GROUNDS = "Darksteel Citadel", "Reliquary Tower", "Scavenger Grounds"
SANCTUM, WAR_ROOM = "Tyrite Sanctum", "War Room"
RING, SIGNET, STONE, AURACITE = "Sol Ring", "Arcane Signet", "The Mind Stone", "White Auracite"
MAP, SOLEMN, MONUMENT = "Archaeomancer's Map", "Solemn Simulacrum", "Forsaken Monument"
# A made-up card that is no land, no mana and no castable spell.
BLANK = "Blank Card"
METADATA[BLANK] = {"type_line": "Sorcery", "cmc": 0}


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def turns(stats, key, n):
    return [stats[key][t][0] for t in range(1, n + 1)]


def dealt(seven, draws=(), bottom=()):
    """The library, from its bottom, whose opening hand is ``seven``, padded
    with blanks, whose turns 1, 2, ... draw ``draws`` and then blanks, and
    which has ``bottom`` under all of these; no draw reaches it."""
    return [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(seven)), *reversed(seven)]


def kept(seven, draws=(), bottom=(), last=1):
    """A game itself after turns 1 to ``last``: the cards out, those in the
    hand and the points of the turn are in no figure of the record. Every deal
    is this one, so a hand that is mulliganed comes back as six cards, a card
    that is no mana source (a blank, unless a dearer one is held) put on the
    bottom. A shuffle after the deal fails the test."""
    order = dealt(seven, draws, bottom)
    lands = {card for card in order if "Land" in METADATA[card]["type_line"]}
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.commander_mulligan(list(order), METADATA, lands)
    with patch.object(sim.random, "shuffle", side_effect=AssertionError("shuffled after the deal")):
        for turn in range(1, last + 1):
            game.play_turn(turn)
    return game


def record(seven, draws=(), bottom=()):
    """The record of the same game."""
    order = dealt(seven, draws, bottom)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


def mana(last, seven, draws=(), bottom=(), key="mana_by_turn"):
    """The mana of turns 1 to ``last``, or their {W}."""
    return turns(record(seven, draws, bottom), key, last)


def castable(last, seven, draws=(), bottom=()):
    """Whether a spell in the hand is payable on each of turns 1 to
    ``last``."""
    stats = record(seven, draws, bottom)
    return [stats["castable_spell_by_turn"][turn] for turn in range(1, last + 1)]


def held(game):
    """The hand but for its blanks."""
    return sorted(card for card in game.hand if card != BLANK)


def points(game):
    """The mana of each point of the game's last turn, as ({W}, {C}) counts;
    mana of any other kind fails the test."""
    white, colourless = mana_engine_lib.BIT["W"], mana_engine_lib.BIT["C"]
    assert all({*point.pool} <= {white, colourless} for point in game.points), [point.pool for point in game.points]
    return [(point.pool.count(white), point.pool.count(colourless)) for point in game.points]


def bottomed(seven):
    """A game kept on the paid mulligan with ``seven``, drawn from the last to
    the first: the mulligans taken, the card bottomed and the cards kept. The
    two sevens before it are blanks and hold the same 21 cards."""
    first = [*seven, *[BLANK] * 14]
    deals = iter([first, first, [*[BLANK] * 14, *seven]])
    lands = {card for card in seven if "Land" in METADATA[card]["type_line"]}
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
        game = sim.commander_mulligan(list(first), METADATA, lands)
    return game.mulligan_attempt, game.library[0], len(game.hand)


class RockCastTests(unittest.TestCase):
    """What each rock costs and makes, off the game's points and cards: the
    point after a rock is the state no run result shows (a turn's figures are
    its highest points)."""

    def test_every_rock_the_deck_runs_is_cast(self):
        # Plains on turns 1 to 4; turn 5 draws the rock and no land, and the
        # rock is cast. The turn's points: the four Plains, then what is left
        # once the rock's cost is paid plus the rock's mana from its text.
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ROCK_DEFS))
        expected = {SIGNET: [(4, 0), (3, 0)], RING: [(4, 0), (3, 2)], STONE: [(4, 0), (3, 0)],
                    AURACITE: [(4, 0), (1, 0)]}
        self.assertEqual((deck_rocks, sorted(sim.ROCK_DEFS)), (sorted(expected), sorted(expected)))
        for rock, want in expected.items():
            with self.subTest(rock=rock):
                game = kept([P] * 4, [BLANK] * 4 + [rock], last=5)
                self.assertEqual((game.rocks, held(game), points(game)), ([rock], [], want))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # The lands are played on turns 1, 2, ...; a rock beside them is
        # paid for on turn 1; the rock under test is drawn on the turn after
        # the last land, which plays none.
        cases = [
            # Exactly the cost: cast.
            (RING, [P], [], True),                      # {1}
            (RING, [CITADEL], [], True),
            (SIGNET, [P, P], [], True),                 # {2}
            (SIGNET, [CITADEL, RUIN], [], True),
            (STONE, [P, CITADEL], [], True),            # {1}{W}
            (AURACITE, [P, P], [RING], True),           # {2}{W}{W}
            # One mana short, or the colour missing: not cast.
            (RING, [], [], False),
            (SIGNET, [P], [], False),
            (STONE, [P], [], False),
            (STONE, [CITADEL], [RING], False),          # no {W}
            (AURACITE, [P] * 3, [], False),
            (AURACITE, [P, CITADEL], [RING], False),    # one {W}
        ]
        for rock, lands, rocks, cast in cases:
            with self.subTest(rock=rock, lands=lands, rocks=rocks):
                game = kept([*lands, *rocks], [BLANK] * len(lands) + [rock], last=len(lands) + 1)
                self.assertEqual((game.rocks, held(game)), ([*rocks, *[rock] * cast], [rock] * (not cast)))

    def test_mana_spent_on_a_rock_does_not_pay_for_the_next(self):
        cases = [
            # Four Plains, turn 4 draws the Signet: two pay it; two Plains and
            # its {W} are three, one short of White Auracite.
            ([P] * 4 + [AURACITE], [BLANK] * 3 + [SIGNET], [SIGNET], [AURACITE], [(4, 0), (3, 0)]),
            # Turn 1: the Plains pays Sol Ring; its {C}{C} pays Arcane Signet.
            ([P, RING, SIGNET], [], [RING, SIGNET], [], [(1, 0), (0, 2), (1, 0)]),
            # Two Plains, turn 2 draws Sol Ring: a Plains pays it; {C}{C}:
            # Arcane Signet; the Plains and the Signet's {W}: The Mind Stone;
            # its {W} alone cannot pay White Auracite.
            ([P, P, SIGNET, STONE, AURACITE], [BLANK, RING], [RING, SIGNET, STONE], [AURACITE],
             [(2, 0), (1, 2), (2, 0), (1, 0)]),
        ]
        for seven, draws, rocks, hand, want in cases:
            with self.subTest(seven=seven):
                game = kept(seven, draws, last=len(draws) or 1)
                self.assertEqual((game.rocks, held(game), points(game)), (rocks, hand, want))

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Mind Stone, Pearl Medallion and Basalt Monolith are not in the rock
        # table (the deck runs none of them): with four Plains each stays in
        # the hand.
        for card in ("Mind Stone", "Pearl Medallion", "Basalt Monolith"):
            with self.subTest(card=card):
                game = kept([P] * 4 + [card], last=4)
                self.assertEqual((game.rocks, held(game), points(game)), ([], [card], [(4, 0)]))


class CastOrderTests(unittest.TestCase):
    """The order a turn casts the mana cards in: Sol Ring, Arcane Signet, The
    Mind Stone, White Auracite, Archaeomancer's Map, Solemn Simulacrum,
    Forsaken Monument."""

    def test_two_neighbours_of_the_order_and_mana_for_one(self):
        # Both are in the hand for the first time on the last turn, whose lands
        # (Plains, one a turn) pay for the first and not for both. The last is
        # the one drawn that turn, as it would have been cast before. The
        # Map's two Plains go to the hand, the land drop being made.
        for first, second, plains, drawn, more in (
                (SIGNET, STONE, 2, SIGNET, []), (STONE, AURACITE, 4, STONE, []), (AURACITE, MAP, 4, MAP, []),
                (MAP, SOLEMN, 4, MAP, [P, P]), (SOLEMN, MONUMENT, 5, SOLEMN, [])):
            with self.subTest(first=first, second=second):
                early, late = (first if drawn == second else second), drawn
                game = kept([P] * plains + [early], [BLANK] * (plains - 1) + [late], [P, P, P], last=plains)
                self.assertEqual(held(game), sorted([second, *more]))

    def test_sol_ring_first_pays_for_the_signet_beside_one_plains_more(self):
        # Turn 2: two Plains. Sol Ring (one {W}) leaves {W}{C}{C}; its {C}{C}
        # pay the Signet: {W}{W}. The Signet first would leave its {W} alone,
        # then Sol Ring's {C}{C}.
        self.assertEqual(points(kept([P, P, SIGNET], [BLANK, RING], last=2)), [(2, 0), (1, 2), (2, 0)])

    def test_a_turn_casts_both_searches(self):
        # Turn 1: Nykthos, {C}; it draws the Signet. Turn 2: Darksteel Citadel
        # and Sol Ring, drawn: {C}{C}; one pays the Ring, {C}{C}{C}; two pay
        # the Signet, {W}{C}; they pay The Mind Stone, {W}. Turn 3: {W}{W} and
        # {C}{C}{C}{C}: the Map takes {W}{C}{C} and its first Plains is the
        # land drop: {W}{W}{C}{C}, which pay Solemn. Turn 4: the Map's second
        # Plains: Nykthos, the Citadel, three Plains and the rocks' {C}{C}{W}{W}.
        hand, draws, library = [NYKTHOS, STONE, CITADEL, MAP, SOLEMN], [SIGNET, RING], [P, P, P]
        self.assertEqual(points(kept(hand, draws, library, last=3)), [(2, 4), (2, 2), (0, 0)])
        self.assertEqual(points(kept(hand, draws, library, last=4)), [(5, 4)])


class LandRowTests(unittest.TestCase):
    """The rows of the mana-table fix (owner-approved 2026-11-30), each
    through one pinned game of run_simulation: mana_by_turn and w_by_turn are
    the turn's highest point (no rock is cast in these games, so the mana
    after the land drop), lands sacrificed that turn included for the mana
    tapped from them first; tapped_land_turns counts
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
        # Saga's chapter III; it is tapped and sacrificed: {C} beside Lotus
        # Field's {W}{W}{W}, 4. Turn 6: 3.
        stats = pinned_game(["Plains", "Ancient Den", "Urza's Saga", "Lotus Field"] + [FILLER] * 3)
        self.assertEqual((turns(stats, "mana_by_turn", 6), turns(stats, "w_by_turn", 6)),
                         ([1, 2, 3, 3, 4, 3], [1, 2, 2, 2, 3, 3]))


# A card of the deck ({9}) that is neither a land nor a rock, and that no
# board of these games can cast.
COSTLY = "Portal to Phyrexia"


def figures(stats, key, turns_):
    return [stats[key][t][0] if isinstance(stats[key][t], list) else stats[key][t] for t in turns_]


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each card the module pays for, each
    the pool left plus the mana of what entered that turn. Total mana and
    {W} each take their own highest point; Gandalf the White ({3}{W}{W}) and
    a spell in the hand count as castable when one point pays for them.
    Card texts: Plains "{T}: Add {W}."; Arcane Signet {2}, one mana of the
    commander's colour identity ({W}); Sol Ring {1}, "{T}: Add {C}{C}.";
    Generous Gift {2}{W}; Ethersworn Canonist {1}{W}; Arcbound Ravager {2};
    Portal to Phyrexia {9}; Darksteel Citadel "{T}: Add {C}."."""

    def signet_game(self):
        # The kept seven: four Plains and three Portals; turn 4 draws Arcane
        # Signet, turn 5 a fifth Plains.
        return pinned_game(["Plains"] * 4 + [COSTLY] * 3,
                           rest=[COSTLY] * 7 + ["Plains", "Arcane Signet", COSTLY, COSTLY, COSTLY])

    def test_lands_that_pay_for_a_rock_do_not_also_cast_the_commander(self):
        # Turn 4: four Plains ({W}{W}{W}{W}, point 0); two pay Arcane Signet,
        # which adds {W}: {W}{W}{W}. Highest point 4, not the five the board
        # makes at the end of the turn, and no point pays Gandalf's five.
        stats = self.signet_game()
        self.assertEqual((figures(stats, "mana_by_turn", [4]), figures(stats, "w_by_turn", [4]),
                          figures(stats, "commander_by_turn", [4])), ([4], [4], [0]))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 5: five Plains and the Signet, 6 at point 0; {W}{W} and three
        # more pay Gandalf: castable on turn 5.
        stats = self.signet_game()
        self.assertEqual((figures(stats, "mana_by_turn", [5]), figures(stats, "commander_by_turn", [4, 5])),
                         ([6], [0, 1]))

    def test_sol_ring_cast_this_turn_casts_the_commander_and_raises_the_total(self):
        # Turn 4: four Plains (point 0: {W}{W}{W}{W}); one pays Sol Ring, which
        # adds {C}{C}: {W}{W}{W}{C}{C}, 5, which pays Gandalf. {W} is read at
        # its own highest point, point 0: 4. Turn 5: five Plains and Sol
        # Ring, 7.
        stats = pinned_game(["Plains"] * 4 + [COSTLY] * 3,
                            rest=[COSTLY] * 7 + ["Plains", "Sol Ring", COSTLY, COSTLY, COSTLY])
        self.assertEqual((figures(stats, "mana_by_turn", [4, 5]), figures(stats, "w_by_turn", [4]),
                          figures(stats, "commander_by_turn", [3, 4])), ([5, 7], [4], [0, 1]))

    def test_white_is_read_at_its_highest_point_when_a_rock_raises_it(self):
        # The kept seven: Darksteel Citadel, Sol Ring, Arcane Signet and four
        # Portals. Turn 1: the Citadel ({C}, no {W}) pays Sol Ring
        # ({C}{C}), which pays the Signet ({W}). The record: 2 mana (after
        # Sol Ring), {W} 1 (after the Signet).
        stats = pinned_game(["Darksteel Citadel", "Sol Ring", "Arcane Signet"] + [COSTLY] * 4,
                            rest=[COSTLY] * 12)
        self.assertEqual((figures(stats, "mana_by_turn", [1]), figures(stats, "w_by_turn", [1])), ([2], [1]))

    def test_the_commander_payable_before_a_rock_is_paid_counts(self):
        # The kept seven: five Plains and two Portals; turn 5 draws Arcane
        # Signet. Turn 5: five Plains (point 0) pay Gandalf's {3}{W}{W}; two
        # then pay the Signet: {W}{W}{W} and its {W}, 4, which do not.
        # Castable on turn 5 (and not on turn 4: four Plains).
        stats = pinned_game(["Plains"] * 5 + [COSTLY] * 2,
                            rest=[COSTLY] * 7 + ["Arcane Signet", COSTLY, COSTLY, COSTLY, COSTLY])
        self.assertEqual(figures(stats, "commander_by_turn", [4, 5]), [0, 1])

    def test_lands_that_pay_for_a_rock_do_not_also_make_a_spell_castable(self):
        # The kept seven: two Plains, Arcane Signet, Generous Gift ({2}{W})
        # and three Portals. Turn 2: {W}{W} (point 0) pay the Signet: {W}.
        # Neither point pays the Gift. Turn 3 (no land): two Plains and the
        # Signet pay it.
        stats = pinned_game(["Plains", "Plains", "Arcane Signet", "Generous Gift"] + [COSTLY] * 3,
                            rest=[COSTLY] * 12)
        self.assertEqual(figures(stats, "castable_spell_by_turn", [1, 2, 3]), [0, 0, 1])

    def test_sol_ring_cast_this_turn_makes_a_colourless_spell_castable(self):
        # The kept seven: Plains, Sol Ring, one spell and four Portals. Turn
        # 1: the Plains pays Sol Ring: {C}{C} pays Arcbound Ravager ({2}) but
        # not Ethersworn Canonist ({1}{W}): the {W} that paid for Sol Ring is
        # spent.
        found = {}
        for spell in ("Arcbound Ravager", "Ethersworn Canonist"):
            stats = pinned_game(["Plains", "Sol Ring", spell] + [COSTLY] * 4, rest=[COSTLY] * 12)
            found[spell] = figures(stats, "castable_spell_by_turn", [1])
        self.assertEqual(found, {"Arcbound Ravager": [1], "Ethersworn Canonist": [0]})


class EmptySearchTests(unittest.TestCase):
    def test_a_land_search_with_no_plains_to_find_is_not_cast(self):
        # Archaeomancer's Map ({2}{W}, up to two basic Plains to the hand) and
        # Solemn Simulacrum ({4}, a basic land onto the battlefield tapped).
        # The kept seven: four Plains, Darksteel Citadel, Forsaken Monument
        # ({5}; a {C} source makes one more {C}) and a filler; turn 5 draws
        # the search. Turn 5: five lands pay for the search or the Monument,
        # the search first in the module's order. No Plains in the library:
        # the Monument is cast, and turns 6 and 7 make {W}{W}{W}{W}{C}{C}, 6.
        # One Plains: the search is cast; turn 6 has six lands (Solemn's
        # Plains, or the Map's as the land drop) and casts the Monument: 7 on
        # turn 7.
        for card in ("Archaeomancer's Map", "Solemn Simulacrum"):
            for plains, want in (([], [5, 6, 6]), (["Plains"], [5, 6, 7])):
                with self.subTest(card=card, library=plains):
                    stats = pinned_game(["Plains"] * 4 + ["Darksteel Citadel", "Forsaken Monument", FILLER],
                                        rest=plains + [FILLER] * 7 + [card] + [FILLER] * 4)
                    self.assertEqual(figures(stats, "mana_by_turn", [5, 6, 7]), want)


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


class LotusFieldTests(unittest.TestCase):
    """Lotus Field, held in the hand until two other lands are out; the two it
    gives up are tapped for their mana first."""

    def test_it_waits_for_two_other_lands(self):
        # With none or one out it stays in the hand, and that turn plays no
        # land. With two, on turn 3, it is played at once: it takes both,
        # {W}{W} this turn, and enters tapped.
        for lands, turn, want in (([], 2, ([], [FIELD], set(), [(0, 0)])),
                                  ([P], 2, ([P], [FIELD], set(), [(1, 0)])),
                                  ([P, DEN], 2, ([P, DEN], [FIELD], set(), [(2, 0)])),
                                  ([P, DEN], 3, ([FIELD], [], {0}, [(2, 0)])),
                                  ([P, DEN], 4, ([FIELD], [], set(), [(3, 0)]))):
            with self.subTest(lands=lands, turn=turn):
                game = kept([FIELD, *lands], last=turn)
                self.assertEqual((game.lands, held(game), game.tapped, points(game)), want)

    def test_as_the_fourth_land_it_keeps_one(self):
        # Turn 4: three Plains; two are tapped and given up, {W}{W}, and the
        # third makes {W}. Turn 5: that Plains and {W}{W}{W}.
        game = kept([P, P, P, FIELD], last=4)
        self.assertEqual((game.lands, game.tapped, points(game)), ([P, FIELD], {1}, [(3, 0)]))
        self.assertEqual(mana(5, [P, P, P, FIELD]), [1, 2, 3, 3, 4])

    def test_which_two_lands_it_takes(self):
        # Three or four lands are out on the turn it is played. Each makes one
        # mana, so the first two by name go; Nykthos counts as two, so it goes
        # last, though its name is before Plains.
        for lands, left in (([P, P, CITADEL], [P]), ([P, WAR_ROOM, SANCTUM], [WAR_ROOM]), ([MINAS, P, CITADEL], [P]),
                            ([EIGANJO, FAIR, GROUNDS], [GROUNDS]), ([DEN, RUIN, CITADEL], [CITADEL]),
                            ([P, HENGE, EIGANJO], [P]), ([P, NYKTHOS, WAR_ROOM], [NYKTHOS]),
                            ([P, TOWER, NYKTHOS, MINAS], [NYKTHOS, TOWER])):
            with self.subTest(lands=lands):
                game = kept([*lands, FIELD], last=len(lands) + 1)
                self.assertEqual((sorted(game.lands), held(game)), (sorted([*left, FIELD]), []))

    def test_every_other_land_goes_as_one_mana(self):
        # Turn 4 draws the Field. Beside Tyrite Sanctum and War Room, whose
        # names are later, each land goes, tapped or not when it was played;
        # and so do the War Room and, in its second turn, the Saga, drawn on
        # turn 3, beside Nykthos, whose name is before theirs.
        for land in (P, DEN, EIGANJO, MINAS, HENGE, EMERIA, RUIN, FAIR, CITADEL, TOWER, GROUNDS):
            with self.subTest(land=land):
                game = kept([land, SANCTUM, WAR_ROOM], [BLANK] * 3 + [FIELD], last=4)
                self.assertEqual(game.lands, [WAR_ROOM, FIELD])
        game = kept([NYKTHOS, WAR_ROOM], [BLANK] * 2 + [SAGA, FIELD], last=4)
        self.assertEqual(game.lands, [NYKTHOS, FIELD])

    def test_nykthos_goes_after_a_land_of_one_mana_and_before_one_of_three(self):
        # A deck with two Lotus Fields. Turns 1 to 4: three Plains and Nykthos,
        # 4. Turn 5: a Field takes two Plains, 4. Turn 6: the other takes the
        # third Plains and Nykthos (two, against the first Field's three): {W}
        # and {C} tapped first and the first Field's {W}{W}{W}, 5. Turn 7: two
        # Fields, 6.
        self.assertEqual(mana(7, [FIELD, FIELD, P, P, NYKTHOS, P]), [1, 2, 3, 4, 4, 5, 6])

    def test_the_mana_of_the_lands_given_up_pays_that_turn_and_is_gone_the_next(self):
        # Turn 5: Lotus Field takes two of four Plains: {W}{W} and the two
        # others' {W}{W} pay White Auracite, which makes {W}. Turn 6: two
        # Plains, {W}{W}{W} and the Auracite, 6.
        hand, draws = [P] * 4 + [FIELD], [BLANK] * 4 + [AURACITE]
        self.assertEqual([points(kept(hand, draws, last=turn)) for turn in (5, 6)], [[(4, 0), (1, 0)], [(6, 0)]])

    def test_colourless_lands_given_up_are_tapped_for_colourless(self):
        # Turn 4: Buried Ruin and Darksteel Citadel are tapped for {C}{C}, the
        # War Room makes {C}. They pay Arcane Signet, not The Mind Stone.
        hand, draws = [RUIN, CITADEL, WAR_ROOM, FIELD], [BLANK] * 3
        for rock, want in ((SIGNET, [(0, 3), (1, 1)]), (STONE, [(0, 3)])):
            with self.subTest(rock=rock):
                self.assertEqual(points(kept(hand, [*draws, rock], last=4)), want)

    def test_its_three_mana_are_white(self):
        # Turn 5: {W}{W}{W} and Reliquary Tower's {C} pay White Auracite
        # ({2}{W}{W}); turn 4's {W}{W} given up and that {C}, 3, do not.
        hand = [P, DEN, TOWER, FIELD, AURACITE]
        self.assertEqual([points(kept(hand, last=turn)) for turn in (4, 5)], [[(2, 1)], [(3, 1), (1, 0)]])

    def test_a_land_given_up_is_no_plains_for_the_henge(self):
        # Turn 3: Lotus Field takes the Plains and the Citadel, {W}{C}. Turn 4
        # draws Monumental Henge: no Plains is out, so it enters tapped: 3.
        game = kept([P, CITADEL, FIELD], [BLANK] * 3 + [HENGE], last=4)
        self.assertEqual((game.lands, game.tapped, points(game)), ([FIELD, HENGE], {1}, [(3, 0)]))

    def test_it_waits_while_the_map_finds_the_land_drop(self):
        # Turn 1: the Plains pays Sol Ring, 2. Turn 2: one land is out, so the
        # Field waits; 3 pay the Map, whose first Plains is the land drop.
        # Turn 3: the other Plains, 5. Turn 4: the Field takes two of the three:
        # 5 still. Turn 5: a Plains, the Ring and the Field's three, 6.
        self.assertEqual(mana(5, [P, RING, FIELD, MAP], bottom=[P, P]), [2, 3, 5, 5, 6])


class ForsakenMonumentTests(unittest.TestCase):
    """Forsaken Monument: a tap for {C} makes one {C} more, however many it
    makes. More of its games: ForsakenMonumentInTheWhiteForgeTests in
    tests/test_mana_simulation_mana_cards.py."""

    def test_it_costs_five(self):
        # Five Plains pay it on turn 5 and nothing is left; four do not.
        for plains, want in ((4, ([MONUMENT], [(4, 0)])), (5, ([], [(5, 0), (0, 0)]))):
            with self.subTest(plains=plains):
                game = kept([P] * plains + [MONUMENT], last=5)
                self.assertEqual((held(game), points(game)), want)

    def test_colourless_mana_and_white_after_it(self):
        # Turn 3: three {C} lands and Sol Ring, 5, pay it. Turn 4: {C}{C} from
        # each of the lands and {C}{C}{C} from the Ring's one tap: 9. Turn 5
        # draws no land; turn 6 a Plains, {W} alone.
        hand, draws = [RING, FAIR, RUIN, TOWER, MONUMENT], [BLANK] * 5 + [P]
        self.assertEqual(mana(6, hand, draws), [2, 4, 5, 9, 9, 10])
        self.assertEqual(points(kept(hand, draws, last=6)), [(1, 9)])

    def test_a_source_left_unspent_on_its_cast_turn_makes_no_more(self):
        # Turn 6 draws it: six lands, {C} each; five of them pay it and the
        # sixth, still untapped, is read as {C}. By the card it would make
        # {C}{C}: a floor. Turn 7: six times {C}{C}.
        hand, draws = [FAIR, RUIN, WAR_ROOM, SANCTUM, GROUNDS, TOWER], [BLANK] * 5 + [MONUMENT]
        self.assertEqual([points(kept(hand, draws, last=turn)) for turn in (6, 7)], [[(0, 6), (0, 1)], [(0, 12)]])

    def test_nykthos_is_one_tap(self):
        # Turn 5: four Plains and Nykthos pay it. Turn 6: {W}{W}{W}{W} and
        # {C}{C}.
        self.assertEqual(points(kept([P] * 4 + [NYKTHOS, MONUMENT], last=6)), [(4, 2)])

    def test_lotus_field_takes_the_lands_as_without_it(self):
        # Turn 7: of three Plains, Buried Ruin and the Citadel the Field takes
        # these two, though each makes {C}{C} beside the Monument.
        game = kept([P] * 3 + [RUIN, CITADEL, MONUMENT], [BLANK] * 6 + [FIELD], last=7)
        self.assertEqual((game.lands, points(game)), ([P, P, P, FIELD], [(3, 4)]))


class UrzasSagaTests(unittest.TestCase):
    """Urza's Saga ("As this Saga enters and after your draw step, add a lore
    counter. Sacrifice after III."; chapter I, "{T}: Add {C}.") makes {C} on
    three turns: on the third it is tapped in response to its last chapter, and
    sacrificed before a land can be played."""

    def test_three_turns_on_the_last_of_which_it_is_no_land_out(self):
        for turn, want in ((1, ([SAGA], [(0, 1)])), (2, ([SAGA], [(0, 1)])), (3, ([], [(0, 1)])),
                           (4, ([], [(0, 0)]))):
            with self.subTest(turn=turn):
                game = kept([SAGA], last=turn)
                self.assertEqual((game.lands, points(game)), want)

    def test_its_turns_count_from_the_one_it_was_played(self):
        # Turn 1: a Plains; turn 2: the Saga; turn 3: the Ruin, 3; turn 4: the
        # Saga's third, 3; turn 5: 2.
        self.assertEqual(mana(5, [SAGA, P, RUIN]), [1, 2, 3, 3, 2])

    def test_it_leaves_before_the_land_drop(self):
        # Turn 3: the Saga of turn 1 makes its {C} and is gone; one Plains is
        # out, so Lotus Field waits: 2, and 1 on turn 4.
        self.assertEqual(mana(4, [SAGA, FIELD], [BLANK, P]), [1, 2, 2, 1])

    def test_lotus_field_comes_as_it_leaves(self):
        # Turns 1 to 3: a Plains, the Saga, a Plains. Turn 4, the Saga's third:
        # its {C}; then the Field takes the two Plains, {W}{W}: 3 in all.
        game = kept([P, SAGA], [BLANK] * 2 + [P, FIELD], last=4)
        self.assertEqual((game.lands, points(game)), ([FIELD], [(2, 1)]))

    def test_forsaken_monument_adds_to_its_last_tap(self):
        # Turn 1: a Plains pays Sol Ring. Turn 3: two Plains, the Saga and the
        # Ring's {C}{C} pay the Monument {5}. Turns 4 and 5: {W}{W}, the Ring's
        # three and the Saga's two, 7, its last; turn 6: 5.
        self.assertEqual(mana(6, [P, P, SAGA, RING, MONUMENT]), [2, 4, 5, 7, 7, 5])

    def test_lotus_field_takes_it_in_its_second_turn(self):
        # Turn 3: the Field takes the Plains and the Saga, {W}{C}. Turn 4: the
        # Field alone, 3.
        self.assertEqual((mana(4, [P, SAGA, FIELD]), mana(4, [P, SAGA, FIELD], key="w_by_turn")),
                         ([1, 2, 2, 3], [1, 1, 1, 3]))

    def test_each_of_two_has_its_own_turns(self):
        # A deck with two: played on turns 1 and 2, tapped last on turns 3 and
        # 4.
        self.assertEqual(mana(5, [SAGA, SAGA]), [1, 2, 2, 1, 0])


class NykthosTests(unittest.TestCase):
    def test_its_devotion_is_not_read(self):
        # Turns 1 to 3: Plains; The Mind Stone on turn 2, White Auracite on
        # turn 3. Turn 4: Nykthos: {W}x5 and {C}, 6; the Map is cast and its
        # one Plains waits. Turn 5: {W}x6 and {C}, 7. By the card {2} tapped
        # into it makes {W} for each {W} in the costs of the Stone (1), the
        # Auracite (2) and the Map (1): 8: a floor.
        hand = [P, P, P, NYKTHOS, STONE, AURACITE, MAP]
        self.assertEqual((mana(5, hand, bottom=[P]), mana(5, hand, bottom=[P], key="w_by_turn")),
                         ([1, 2, 4, 6, 7], [1, 2, 4, 5, 6]))


class SearchCardsTests(unittest.TestCase):
    """Archaeomancer's Map and Solemn Simulacrum. More of their games:
    PlainsSearchTests in tests/test_mana_simulation_mana_cards.py."""

    def test_each_costs_what_its_card_says(self):
        # The Map {2}{W}: three lands with one {W}, not two lands, nor three
        # with no {W}. Solemn {4}: four lands of {C}, not three.
        for card, lands, cast in ((MAP, [P, RUIN, TOWER], True), (MAP, [P, P], False),
                                  (MAP, [FAIR, RUIN, TOWER], False), (SOLEMN, [FAIR, RUIN, TOWER, CITADEL], True),
                                  (SOLEMN, [P] * 3, False)):
            with self.subTest(card=card, lands=lands):
                game = kept([*lands, card], bottom=[P], last=len(lands))
                self.assertEqual((card in game.hand, game.library.count(P)), (not cast, 0 if cast else 1))

    def test_no_other_land_is_a_basic_plains_card(self):
        # Every other land of the deck in the library: neither is cast.
        others = [DEN, EIGANJO, MINAS, HENGE, EMERIA, FIELD, NYKTHOS, SAGA, RUIN, FAIR, CITADEL, TOWER, GROUNDS,
                  SANCTUM, WAR_ROOM]
        self.assertEqual({P, *others}, {card["name"] for card in DECK["decklist"] if "Land" in card["type"]})
        for card in (MAP, SOLEMN):
            with self.subTest(card=card):
                game = kept([P] * 4 + [card], bottom=others, last=4)
                self.assertEqual((held(game), points(game), len(game.lands)), ([card], [(4, 0)], 4))

    def test_the_plains_nearest_the_bottom_is_found_and_nothing_is_shuffled(self):
        # Turn 4: Solemn finds the Plains at the bottom. Turn 5 draws the
        # Plains that was on top and plays it: six lands.
        game = kept([P] * 4 + [SOLEMN], [BLANK] * 4 + [P], [P], last=5)
        self.assertEqual((game.lands, game.library.count(P), points(game)), ([P] * 6, 0, [(6, 0)]))

    def test_what_a_turn_does_with_the_plains_found(self):
        # Turn 5 draws the search and no land: four Plains and a Citadel pay
        # it. The Map: the first Plains is the land drop, untapped, the second
        # goes to the hand; a third stays in the library. Solemn: one, tapped.
        for card, want in ((MAP, (6, set(), [P], 1, [(4, 1), (3, 0)])), (SOLEMN, (6, {5}, [], 2, [(4, 1), (1, 0)]))):
            with self.subTest(card=card):
                game = kept([P] * 4 + [CITADEL], [BLANK] * 5 + [card], [P] * 3, last=6)
                self.assertEqual((len(game.lands), game.tapped, held(game), game.library.count(P), points(game)), want)


class LandFactsTests(unittest.TestCase):
    """What each land makes and how it enters, off the game's points."""

    def test_each_land_alone_on_turns_1_and_2(self):
        # The only land of the hand, so nothing else is out: untapped, its mana
        # from turn 1; tapped, from turn 2.
        white = {P: (1, 0), DEN: (1, 0), EIGANJO: (1, 0)}
        colourless = dict.fromkeys((NYKTHOS, SAGA, RUIN, FAIR, CITADEL, TOWER, GROUNDS, SANCTUM, WAR_ROOM), (0, 1))
        for land, made in {**white, **colourless}.items():
            with self.subTest(land=land):
                self.assertEqual([points(kept([land], last=turn)) for turn in (1, 2)], [[made], [made]])
        for land in (EMERIA, HENGE):
            with self.subTest(land=land):
                self.assertEqual([points(kept([land], last=turn)) for turn in (1, 2)], [[(0, 0)], [(1, 0)]])

    def test_minas_tirith_enters_untapped_with_no_legendary_creature(self):
        # Alone on turn 1 it makes {W}. By the card it enters tapped: high.
        stats = record([MINAS])
        self.assertEqual((turns(stats, "mana_by_turn", 2), turns(stats, "w_by_turn", 2), stats["tapped_land_turns"]),
                         ([1, 1], [1, 1], {1: 0, 2: 0}))

    def test_only_a_plains_lets_the_henge_enter_untapped(self):
        # On turn 2 beside each untapped land that makes {W}, and a {C} land.
        for land, tapped in ((P, set()), (DEN, {1}), (EIGANJO, {1}), (MINAS, {1}), (RUIN, {1})):
            with self.subTest(land=land):
                self.assertEqual(kept([land], [BLANK, HENGE], last=2).tapped, tapped)


class LandOrderTests(unittest.TestCase):
    """The land drop: of two lands in the hand, which is played."""

    # Turn 1: nothing is out, so Monumental Henge would enter tapped, and
    # Lotus Field waits.
    ALONE = (P, DEN, SAGA, MINAS, EIGANJO, NYKTHOS, FAIR, RUIN, WAR_ROOM, SANCTUM, GROUNDS, TOWER, CITADEL, HENGE,
             EMERIA)
    # Turn 3, two Plains out: the Henge would enter untapped, and Lotus Field
    # can be played.
    BESIDE_TWO_PLAINS = (P, DEN, SAGA, HENGE, MINAS, EIGANJO, NYKTHOS, FAIR, RUIN, WAR_ROOM, SANCTUM, GROUNDS, TOWER,
                         CITADEL, FIELD, EMERIA)

    def test_a_land_drop_takes_the_higher_of_two_lands(self):
        for out, order in (([], self.ALONE), ([P, P], self.BESIDE_TWO_PLAINS)):
            for i, higher in enumerate(order):
                for lower in order[i + 1:]:
                    with self.subTest(out=len(out), higher=higher, lower=lower):
                        game = kept([*out, lower, higher], last=len(out) + 1)
                        self.assertEqual(held(game), [lower])

    def test_the_orders_name_every_land_of_the_deck(self):
        # No game shows it: a land that a swap brings in and the two lists lack
        # is played by none of the games above, and they pass.
        lands = {card["name"] for card in DECK["decklist"] if "Land" in card["type"]}
        self.assertEqual((set(self.ALONE) | {FIELD}, set(self.BESIDE_TWO_PLAINS)), (lands, lands))


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the four
    rocks; Forsaken Monument is never one. The first mulligan is free, the
    second bottoms one card."""

    def test_which_cards_keep_a_hand_with_one_land(self):
        # The same seven is dealt each time. A Plains casts none of the rocks
        # but Sol Ring. Lotus Field takes two lands: beside one it stays in
        # the hand.
        for card, taken in ((RING, 0), (SIGNET, 2), (STONE, 2), (AURACITE, 2), (P, 0), (FIELD, 2), (SAGA, 0),
                            (NYKTHOS, 0), (MAP, 2), (SOLEMN, 2), (MONUMENT, 2), ("Walking Ballista", 2)):
            with self.subTest(card=card):
                self.assertEqual(dict(record([P, card])["mulligan_attempts"]), {taken: 1})

    def test_lotus_field_is_no_source_and_one_of_the_five_lands(self):
        # Beside one land it is held, and the land and Sol Ring ({1}) are the
        # two sources; beside Sol Ring alone nothing is cast. Two other lands
        # are the two. It is the sixth land beside five.
        for hand, taken in (([FIELD], 2), ([FIELD, RING], 2), ([FIELD, SAGA], 2), ([FIELD, P, SIGNET], 2),
                            ([FIELD, P, RING], 0), ([FIELD, P, P], 0), ([FIELD, P, SAGA], 0),
                            ([FIELD] + [P] * 4, 0), ([FIELD] + [P] * 5, 2)):
            with self.subTest(hand=hand):
                self.assertEqual(dict(record(hand)["mulligan_attempts"]), {taken: 1})

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        for lands, taken in ((2, 0), (5, 0), (6, 2), (7, 2)):
            with self.subTest(lands=lands):
                self.assertEqual(dict(record([P] * lands)["mulligan_attempts"]), {taken: 1})

    def test_what_a_paid_mulligan_bottoms(self):
        # The dearest card that is no source (the Map, Solemn and the Monument
        # are none), the first drawn among equals (a seven is drawn from its
        # last card). With none: of five lands or more the land drop's lowest
        # on turn 1 (nothing is out: the Henge enters tapped); of fewer, the
        # dearest rock.
        for seven, bottom in (([P] * 5 + [MONUMENT, AURACITE], MONUMENT), ([P] * 5 + [MAP, SOLEMN], SOLEMN),
                              ([P] * 5 + [SOLEMN, "Panharmonicon"], "Panharmonicon"),
                              ([P] * 5 + ["Panharmonicon", SOLEMN], SOLEMN),
                              ([P, DEN, HENGE, EMERIA, FIELD, NYKTHOS, SAGA], EMERIA),
                              ([P, DEN, HENGE, FIELD, NYKTHOS, SAGA, RUIN], FIELD),
                              ([P, P, P, HENGE, NYKTHOS, SAGA, RUIN], HENGE),
                              ([P, P, P, WAR_ROOM, CITADEL, SAGA, RUIN], CITADEL),
                              ([P] * 5 + [RING, AURACITE], P), ([P] * 4 + [RING, SIGNET, AURACITE], AURACITE),
                              ([P] * 4 + [SIGNET, STONE, RING], STONE), ([P] * 4 + [STONE, SIGNET, RING], SIGNET)):
            with self.subTest(seven=seven):
                self.assertEqual(bottomed(seven), (2, bottom, 6))


class GandalfTests(unittest.TestCase):
    """Gandalf the White {3}{W}{W}, read as payable or not and never cast."""

    def test_the_first_turn_that_pays_for_him(self):
        # Five mana, two of them {W}: five lands; three lands and Sol Ring. With
        # Lotus Field the fifth land, 4 on turn 5 (the {W}{C} of the two lands
        # it takes and the two others) and 5 on turn 6. With one {W} or four
        # mana: never.
        for hand, first in (([P] * 5, [5]), ([P, P, RUIN, TOWER, WAR_ROOM], [5]), ([P, P, RING, RUIN], [3]),
                            ([P, P, RUIN, TOWER, FIELD], [6]), ([P, RUIN, TOWER, WAR_ROOM, CITADEL], []),
                            ([P] * 4, [])):
            with self.subTest(hand=hand):
                self.assertEqual(record(hand)["commander_castable_turn"], first)

    def test_he_takes_no_mana_and_doubles_no_search(self):
        # Turn 5: five Plains pay for him, and that is the turn's one point: no
        # card was paid for, so all of it is left. Turn 6 draws Solemn, which
        # finds one of the library's two Plains: beside him it would find both:
        # a floor.
        game = kept([P] * 5, [BLANK] * 5 + [SOLEMN], [P, P], last=6)
        self.assertEqual((points(kept([P] * 5, last=5)), points(game), game.library.count(P)),
                         ([(5, 0)], [(5, 0), (1, 0)], 1))


class CastableSpellTests(unittest.TestCase):
    """"A spell castable": a card in the hand payable at a point of the turn,
    by its printed cost, {X} as 0, whether or not it has a target. No land,
    rock, search nor Forsaken Monument counts."""

    def test_which_cards_in_the_hand_count(self):
        # Plains on turns 1 and 2, {C} lands on turns 3 to 5: {W}, {W}{W}, then
        # {C}, {C}{C} and {C}{C}{C} more.
        lands = [P, P, FAIR, RUIN, TOWER]
        for card in (RING, SIGNET, STONE, AURACITE, MAP, SOLEMN, MONUMENT, EMERIA):
            with self.subTest(card=card):
                self.assertEqual(castable(5, [*lands, card], bottom=[P]), [0] * 5)
        for card, want in (("Hangarback Walker", [1, 1, 1, 1, 1]),            # {X}{X}
                           ("Path to Exile", [1, 1, 1, 1, 1]),                # {W}
                           ("Skullclamp", [1, 1, 1, 1, 1]),                   # {1}
                           ("Ethersworn Canonist", [0, 1, 1, 1, 1]),          # {1}{W}
                           ("Haliya, Guided by Light", [0, 0, 1, 1, 1]),      # {2}{W}; warp {W}: low
                           ("Clever Concealment", [0, 0, 0, 1, 1]),           # {2}{W}{W}; convoke: low
                           ("Teleportation Circle", [0, 0, 0, 1, 1]),         # {3}{W}
                           ("Elesh Norn, Mother of Machines", [0, 0, 0, 0, 1]),
                           ("Sun Titan", [0, 0, 0, 0, 0])):                   # {4}{W}{W}
            with self.subTest(card=card):
                self.assertEqual(castable(5, [*lands, card]), want)

    def test_a_cost_of_x_alone_counts_with_no_mana_at_all(self):
        # Turn 1: Emeria, tapped: no mana, and Walking Ballista ({X}{X}), drawn
        # that turn, counts all the same: high.
        hand, draws = [EMERIA], ["Walking Ballista"]
        self.assertEqual((points(kept(hand, draws)), castable(1, hand, draws)), ([(0, 0)], [1]))

    def test_a_cost_another_card_lowers_is_read_as_printed(self):
        # Alone in the hand, Panharmonicon ({4}) is payable from four Plains
        # and not from three. Foundry Inspector and Cloud Key, by which it would
        # cost {3} on turn 4, are never cast: read as {4}: low.
        self.assertEqual(castable(4, [P] * 4 + ["Panharmonicon"]), [0, 0, 0, 1])
        for card in ("Foundry Inspector", "Cloud Key"):
            with self.subTest(card=card):
                game = kept([P] * 3 + [card, "Panharmonicon"], last=4)
                self.assertEqual((held(game), points(game)), (sorted([card, "Panharmonicon"]), [(3, 0)]))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: 21 Plains and 15 other
        # lands; four rocks; 59 other cards, the Map, Solemn and the Monument
        # among them. A swap that moves these counts updates them by hand. No
        # run shows them all: the console prints the numbers, not which cards
        # are the rocks.
        cards = sim.build_decklist(DECK)
        kinds = sim.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), cards.count(P), {kind: len(names) for kind, names in kinds.items()},
                          sorted(kinds["rocks"]), {MAP, SOLEMN, MONUMENT} <= {*kinds["spells"]}),
                         (99, 21, {"lands": 36, "rocks": 4, "spells": 59}, [SIGNET, RING, STONE, AURACITE], True))


if __name__ == "__main__":
    unittest.main()
