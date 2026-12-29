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
the other. The second is chosen the same way, the first counted among the
lands out: if no land was played this turn it is played as the land drop,
untapped; otherwise it goes to the hand. The module never shuffles after a
search.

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
import mana_engine_lib

ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "exponential-growth" / "deck.json").read_text())
# Never a land drop or a mana card here; a card of the deck's colours ({U}{U}),
# since the module's cost parser stops on a colour it does not read.
FILLER = "Counterspell"
SNARL = "Vineglimmer Snarl"
CHAMBER, WILDERNESS = "Simic Growth Chamber", "Turbulent Wilderness"
PASSAGE, TOWER = "Fabled Passage", "Reliquary Tower"
# A made-up card that is no land, no mana and no castable spell.
BLANK = "Blank Card"
METADATA[BLANK] = {"type_line": "Sorcery", "cmc": 0}
LANDS = {name for name, card in METADATA.items() if "Land" in card.get("type_line", "").split("//")[0]}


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
    bottom."""
    order = dealt(seven, draws, bottom)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.commander_mulligan(list(order), METADATA, {*order} & LANDS)
    for turn in range(1, last + 1):
        game.play_turn(turn)
    return game


def record(seven, draws=(), bottom=()):
    """The record of the same game."""
    order = dealt(seven, draws, bottom)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), METADATA, 1)


def castable(seven, last, draws=(), bottom=()):
    """Whether a spell in the hand is payable on each of turns 1 to
    ``last``."""
    stats = record(seven, draws, bottom)
    return [stats["castable_spell_by_turn"][turn] for turn in range(1, last + 1)]


def held(game):
    """The hand but for its blanks."""
    return sorted(card for card in game.hand if card != BLANK)


def points(game):
    """The mana of each point of the game's last turn, as ({U}, {G}, {C}, one
    mana of either colour) counts; mana of any other kind fails the test."""
    blue, green, colourless = (mana_engine_lib.BIT[symbol] for symbol in "UGC")
    kinds = (blue, green, colourless, blue | green)
    assert all({*point.pool} <= {*kinds} for point in game.points), [point.pool for point in game.points]
    return [tuple(point.pool.count(mana) for mana in kinds) for point in game.points]


def bottomed(seven):
    """A game kept on the paid mulligan with ``seven``, drawn from the last to
    the first, and the card it bottomed. The two sevens before it are blanks
    and hold the same 21 cards."""
    first = [*seven, *[BLANK] * 14]
    deals = iter([first, first, [*[BLANK] * 14, *seven]])
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
        game = sim.commander_mulligan(list(first), METADATA, {*seven} & LANDS)
    return game, (game.mulligan_attempt, game.library[0], len(game.hand))


class RampCastTests(unittest.TestCase):
    """What each ramp card costs and makes, off the game's points and cards:
    the point after a ramp card is the state no run result shows (a turn's
    figures are its highest points). In the tests with three lands and a card
    drawn on turn 4, that turn plays no land."""

    def test_every_ramp_card_the_deck_runs_is_cast(self):
        # Island, Forest, Forest; turn 4 draws the ramp card and no land, and
        # the card is cast. The turn's points: the three lands ({U}, {G}{G}),
        # then what is left after the card's cost plus what it adds this turn:
        # a rock its mana (Simic Signet: its {2} takes {U} and {G}, the {G}
        # left pays its {1} and becomes {G}{U}), a creature nothing (it
        # entered this turn), Nature's Lore and Three Visits the library's
        # only Forest card, a Forest (untapped), Kodama's Reach, as the turn's
        # land drop, an untapped basic (its other basic enters tapped). Which
        # basics are the module's choice (docstring): the tapped one is the
        # library's only Island, so the untapped one is a Forest.
        lands = (1, 2, 0, 0)
        expected = {
            "Arcane Signet": [lands, (0, 1, 0, 1)], "Birds of Paradise": [lands, (1, 1, 0, 0)],
            "Kami of Whispered Hopes": [lands, (0, 0, 0, 0)],
            "Kodama's Reach": [lands, (0, 1, 0, 0)], "Llanowar Elves": [lands, (1, 1, 0, 0)],
            "Nature's Lore": [lands, (0, 2, 0, 0)], "Simic Signet": [lands, (1, 1, 0, 0)],
            "Sol Ring": [lands, (0, 2, 2, 0)], "Three Visits": [lands, (0, 2, 0, 0)],
        }
        for card, want in expected.items():
            with self.subTest(card=card):
                game = kept(["Island", "Forest", "Forest"], [BLANK] * 3 + [card], ["Forest", "Island"], last=4)
                self.assertEqual((card in game.hand, points(game)), (False, want))
        # The ramp cards the module declares are these nine, each in the deck.
        declared = [*sim.DECK.rocks, *sim.DECK.searches, *sim.DECK.creatures]
        in_deck = {card["name"] for card in DECK["decklist"]}
        self.assertEqual((sorted(declared), sorted(expected.keys() & in_deck)), (sorted(expected), sorted(expected)))

    def test_a_ramp_card_is_cast_only_when_its_cost_is_paid(self):
        cases = [
            # Exactly the cost: cast.
            ("Sol Ring", ["Island"], True),                           # {1}
            ("Arcane Signet", ["Forest", "Island"], True),            # {2}
            ("Simic Signet", ["Forest", "Island"], True),             # {2}
            ("Birds of Paradise", ["Forest"], True),                  # {G}
            ("Llanowar Elves", ["Forest"], True),                     # {G}
            ("Three Visits", ["Forest", "Island"], True),             # {1}{G}
            ("Nature's Lore", ["Forest", "Island"], True),            # {1}{G}
            ("Kodama's Reach", ["Forest", "Island", "Island"], True),  # {2}{G}
            ("Kami of Whispered Hopes", ["Forest", "Island", "Island"], True),  # {2}{G}
            # One mana short, or no green: not cast.
            ("Arcane Signet", ["Forest"], False),
            ("Simic Signet", ["Forest"], False),
            ("Birds of Paradise", ["Island"], False),
            ("Llanowar Elves", ["Island"], False),
            ("Three Visits", ["Forest"], False),
            ("Three Visits", ["Island", "Island"], False),
            ("Nature's Lore", ["Forest"], False),
            ("Nature's Lore", ["Island", "Island"], False),
            ("Kodama's Reach", ["Forest", "Island"], False),
            ("Kodama's Reach", ["Island", "Island", "Island"], False),
            ("Kami of Whispered Hopes", ["Forest", "Island"], False),
            ("Kami of Whispered Hopes", ["Island", "Island", "Island"], False),
        ]
        for card, lands, cast in cases:
            with self.subTest(card=card, lands=lands):
                # The lands on turns 1, 2, ...; the card is drawn on the next.
                turn = len(lands) + 1
                game = kept(lands, [BLANK] * len(lands) + [card], ["Forest", "Island"], last=turn)
                self.assertEqual(card not in game.hand, cast)

    def test_a_cost_paid_is_spent(self):
        # Turn 2: Forest and Island pay Arcane Signet; its one mana cannot pay
        # Simic Signet's {2}.
        game = kept(["Forest", "Island", "Arcane Signet", "Simic Signet"], last=2)
        self.assertEqual((list(game.rocks), held(game)), (["Arcane Signet"], ["Simic Signet"]))
        # Turn 1: Forest pays Sol Ring; Sol Ring's {C}{C} pays Arcane Signet.
        game = kept(["Forest", "Sol Ring", "Arcane Signet"])
        self.assertEqual((list(game.rocks), held(game)), (["Sol Ring", "Arcane Signet"], []))

    def test_one_forest_pays_for_one_mana_creature(self):
        # Birds of Paradise and Llanowar Elves cost {G} each; one Forest pays
        # for one of them, and the other stays in the hand.
        game = kept(["Forest", "Birds of Paradise", "Llanowar Elves"])
        self.assertEqual((len(game.creatures), sorted([*game.creatures, *held(game)])),
                         (1, ["Birds of Paradise", "Llanowar Elves"]))

    def test_a_mana_creature_cost_is_spent_before_the_next_card(self):
        # Islands on turns 1 and 2, the Forest on turn 3: three mana pay for
        # Llanowar Elves ({G}) or Kodama's Reach ({2}{G}), not both. The module
        # casts the Elves first (its order), so the Reach stays in the hand.
        game = kept(["Island", "Island", "Forest", "Llanowar Elves", "Kodama's Reach"], bottom=["Forest", "Island"],
                    last=3)
        self.assertEqual((list(game.creatures), game.hand), (["Llanowar Elves"], ["Kodama's Reach"] + [BLANK] * 5))

    def test_an_untapped_land_a_search_finds_pays_for_the_next_card(self):
        # Three Visits or Nature's Lore ({1}{G}), then Kodama's Reach ({2}{G});
        # the library's Forest cards are basic Forests, which enter untapped.
        # Islands first, the Forest last. (A) Turn 4, Island, Island, Island,
        # Forest: the search takes the Forest's {G} and an Island, leaving
        # {U}{U}; the found Forest adds {G}, the only green left, and the Reach
        # is cast. (B) Turn 3, Island, Island, Forest: the search leaves {U};
        # with the found Forest's {G} that is two mana, one short of the Reach.
        # (C) The same turn with no Forest in the library: the search has
        # nothing to find and stays in the hand, and the three mana cast the
        # Reach, which puts one of the two Islands into the hand.
        for search in ("Three Visits", "Nature's Lore"):
            hand = ["Island", "Island", "Forest", search, "Kodama's Reach"]
            for case, extra, library, turn, want in (
                    ("A", ["Island"], ["Forest", "Island", "Island"], 4, ["Island"]),
                    ("B", [], ["Forest", "Island", "Island"], 3, ["Kodama's Reach"]),
                    ("C", [], ["Island", "Island"], 3, ["Island", search])):
                with self.subTest(search=search, case=case):
                    self.assertEqual(held(kept([*extra, *hand], bottom=library, last=turn)), want)

    def test_a_mana_creature_makes_no_mana_the_turn_it_is_cast(self):
        # One Forest, no other land: turn 1 the creature is cast with the
        # Forest's {G} and adds nothing (points: the Forest, then nothing);
        # turn 2 it adds its mana: Birds one of any colour, Llanowar Elves
        # {G}. Kami ({2}{G}) off three Forests on turn 3, and one mana of
        # either colour from turn 4.
        for seven, turn, cast, then in (
                (["Forest", "Birds of Paradise"], 1, [(0, 1, 0, 0), (0, 0, 0, 0)], [(0, 1, 0, 1)]),
                (["Forest", "Llanowar Elves"], 1, [(0, 1, 0, 0), (0, 0, 0, 0)], [(0, 2, 0, 0)]),
                (["Forest"] * 3 + ["Kami of Whispered Hopes"], 3, [(0, 3, 0, 0), (0, 0, 0, 0)], [(0, 3, 0, 1)])):
            with self.subTest(card=seven[-1]):
                self.assertEqual((points(kept(seven, last=turn)), points(kept(seven, last=turn + 1))), (cast, then))

    def test_kodamas_reach_basic_is_the_land_drop_when_none_was_played(self):
        # Island, Forest, Forest, no land in hand on turn 4; the library's only
        # basics are two Islands. One enters tapped (index 3), the other is the
        # turn's land drop (index 4), untapped; the hand is the four blanks
        # dealt and the three drawn. The turn's points: the three lands ({U}{G}{G}); then the Reach's {2}{G}
        # has spent them and the untapped Island adds {U}.
        game = kept(["Island", "Forest", "Forest"], [BLANK] * 3 + ["Kodama's Reach"], ["Island", "Island"], last=4)
        self.assertEqual((list(game.lands), game.tapped, game.land_drop, game.hand, points(game)),
                         (["Island", "Forest", "Forest", "Island", "Island"], {3}, 4, [BLANK] * 7,
                          [(1, 2, 0, 0), (1, 0, 0, 0)]))

    def test_kodamas_reach_basic_stays_in_hand_after_a_land_drop(self):
        # As above, with a third Forest in the hand: that Forest is turn 4's
        # land drop (index 3), one Island enters tapped (index 4) and the other
        # stays in the hand. The turn's points: the four lands ({U}{G}{G}{G}),
        # then the {G} the Reach's {2}{G} leaves.
        game = kept(["Island", "Forest", "Forest", "Forest"], [BLANK] * 3 + ["Kodama's Reach"], ["Island", "Island"],
                    last=4)
        self.assertEqual((list(game.lands), game.tapped, game.land_drop, game.hand, points(game)),
                         (["Island", "Forest", "Forest", "Forest", "Island"], {4}, 3, [BLANK] * 6 + ["Island"],
                          [(1, 3, 0, 0), (0, 1, 0, 0)]))

    def test_a_land_played_last_turn_leaves_this_turns_land_drop_free(self):
        # Turn 1: Island. Turn 2: Forest (the land drop), Llanowar Elves with
        # the Forest's {G}; only the Island's {U} is left, so the Reach
        # ({2}{G}) is two mana short, with no green. Turn 3: no land in hand;
        # Island, Forest and the Elves pay for the Reach. The library's only
        # basics are two Islands: one enters tapped (index 2), and as no land
        # was played this turn the other is the land drop (index 3), untapped.
        game = kept(["Island", "Forest", "Llanowar Elves", "Kodama's Reach"], bottom=["Island", "Island"], last=3)
        self.assertEqual((list(game.lands), game.tapped, game.land_drop, game.hand),
                         (["Island", "Forest", "Island", "Island"], {2}, 3, [BLANK] * 6))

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
        # none of the module's tables (the deck runs none of them): turn 5,
        # with five lands, two of them Forests, each is still in the hand.
        for card in ("Brass Infiniscope", "Elementalist's Palette", "Fyndhorn Elves"):
            with self.subTest(card=card):
                game = kept(["Island"] * 3 + ["Forest"] * 2, [BLANK] * 4 + [card], last=5)
                self.assertEqual((len(game.lands), held(game)), (5, [card]))


class CastOrderTests(unittest.TestCase):
    """A turn casts the ramp cards in one order: Sol Ring, Birds of Paradise,
    Llanowar Elves, Arcane Signet, Simic Signet, Three Visits, Nature's Lore,
    Kodama's Reach, Kami of Whispered Hopes."""

    def test_two_neighbours_of_the_order_and_mana_for_one(self):
        # The turn named is the first with mana for either card, and pays for
        # one. Sol Ring off one Forest leaves {C}{C}, no green. Llanowar Elves,
        # drawn on turn 2, leave one {G} of two Forests. Three Visits off two
        # Forests finds the library's Forest: one {G} is left. Turn 3 off
        # Island, Forest, Forest: Nature's Lore, drawn then, leaves {G} and
        # the {G} of the Forest it finds; the Reach leaves nothing (the
        # Island it finds enters tapped, the land drop is made), and the
        # Forest it puts into the hand stays there.
        three = ["Island", "Forest", "Forest"]
        for first, second, seven, draws, bottom, turn, more in (
                ("Sol Ring", "Birds of Paradise", ["Forest", "Sol Ring", "Birds of Paradise"], [], [], 1, []),
                ("Birds of Paradise", "Llanowar Elves", ["Forest", "Llanowar Elves", "Birds of Paradise"], [], [], 1,
                 []),
                ("Llanowar Elves", "Arcane Signet", ["Forest", "Forest", "Arcane Signet"], [BLANK, "Llanowar Elves"],
                 [], 2, []),
                ("Arcane Signet", "Simic Signet", ["Forest", "Forest", "Simic Signet", "Arcane Signet"], [], [], 2, []),
                ("Simic Signet", "Three Visits", ["Forest", "Forest", "Three Visits", "Simic Signet"], [], ["Forest"],
                 2, []),
                ("Three Visits", "Nature's Lore", ["Forest", "Forest", "Nature's Lore", "Three Visits"], [],
                 ["Forest", "Forest"], 2, []),
                ("Nature's Lore", "Kodama's Reach", [*three, "Kodama's Reach"], [BLANK, BLANK, "Nature's Lore"],
                 ["Forest", "Island", "Forest"], 3, []),
                ("Kodama's Reach", "Kami of Whispered Hopes", [*three, "Kami of Whispered Hopes", "Kodama's Reach"], [],
                 ["Forest", "Island"], 3, ["Forest"])):
            with self.subTest(first=first, second=second):
                self.assertEqual(held(kept(seven, draws, bottom, last=turn)), sorted([second, *more]))

    def test_a_turn_casts_all_three_searches(self):
        # Islands on turns 1 to 4: no green, nothing is cast. Turn 5 draws a
        # Forest: {U}{U}{U}{U}{G}. Three Visits takes the {G} and a {U} and
        # finds a Forest ({G}); Nature's Lore the same; {U}{U}{G} are left and
        # pay Kodama's Reach: four lands make {U}, three {G}: a Forest, tapped;
        # four and four: the Island, to the hand. Turn 6: that Island: five
        # Islands, four Forests.
        hand, draws = ["Island"] * 4 + ["Three Visits", "Nature's Lore", "Kodama's Reach"], [BLANK] * 4 + ["Forest"]
        library = ["Forest", "Forest", "Forest", "Island"]
        game = kept(hand, draws, library, last=5)
        self.assertEqual((held(game), list(game.lands[4:]), game.tapped, points(game)),
                         (["Island"], ["Forest"] * 4, {7}, [(4, 1, 0, 0), (3, 1, 0, 0), (2, 1, 0, 0), (0, 0, 0, 0)]))
        self.assertEqual(points(kept(hand, draws, library, last=6)), [(5, 4, 0, 0)])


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


class KodamasReachTests(unittest.TestCase):
    """Kodama's Reach ({2}{G}): "Search your library for up to two basic land
    cards, reveal those cards, put one onto the battlefield tapped and the
    other into your hand, then shuffle." Which basic is which is the module's
    choice (owner decision 2026-12-28 for the one that goes to the hand): each
    by the scarcer colour, an Island while the lands out that make {U} are no
    more than those that make {G}, else a Forest, else the other; the first,
    tapped, counts for the second. Here turn 3's land drop is made and its
    three lands pay the Reach; the basic in the hand is turn 4's land drop.
    ``bottom`` lists the library's basics, the lowest first. figures: total,
    {U}, {G}, Zimone."""

    def played(self, lands, bottom, want):
        stats = one_game([*lands, "Kodama's Reach"], bottom=bottom)
        self.assertEqual({turn: figures(stats, turn) for turn in want}, want)

    def test_the_basic_for_the_hand_is_of_the_scarcer_colour(self):
        # Island, Forest, Forest: one land makes {U}, two {G}: the first is an
        # Island; two and two, a tie: again an Island, wherever a Forest lies.
        # Turn 4: three Islands, two Forests: 5, 3 blue, 2 green.
        for bottom in (["Forest", "Island", "Island"], ["Island", "Forest", "Island"], ["Island", "Island", "Forest"]):
            with self.subTest(library=bottom):
                self.played(["Island", "Forest", "Forest"], bottom, {3: (3, 1, 2, 1), 4: (5, 3, 2, 1)})

    def test_the_first_basic_counts_for_the_second(self):
        # Command Tower ({G} or {U}), Island, Forest: two make {U}, two {G}:
        # the first is an Island; three and two: the second is a Forest.
        # Turn 4: the Tower, two Islands, two Forests: 5, 3 blue, 3 green.
        for bottom in (["Island", "Island", "Forest"], ["Forest", "Island", "Island"]):
            with self.subTest(library=bottom):
                self.played(["Command Tower", "Island", "Forest"], bottom, {3: (3, 2, 2, 1), 4: (5, 3, 3, 1)})

    def test_the_lands_in_the_hand_do_not_count(self):
        # As above with a second Forest in the hand (the land drop's order:
        # the Tower, the Island, a Forest): on the battlefield three make {U}
        # and two {G}, so the second is a Forest all the same (with the hand's
        # Forest counted, a tie: an Island). Turn 4 plays one Forest, turn 5
        # the other: 6, 3 blue, 4 green.
        self.played(["Command Tower", "Island", "Forest", "Forest"], ["Island", "Island", "Forest"],
                    {4: (5, 3, 3, 1), 5: (6, 3, 4, 1)})

    def test_with_one_basic_type_left_the_other_goes_to_the_hand(self):
        # Island, Forest, Forest: the first is the one Island; two and two
        # ask for an Island, none is left: a Forest: 2 blue, 3 green. The
        # Tower, Island, Forest: the first is an Island; three and two ask for
        # a Forest, none is left: an Island: 4 blue, 2 green.
        self.played(["Island", "Forest", "Forest"], ["Forest", "Island", "Forest"], {4: (5, 2, 3, 1)})
        self.played(["Command Tower", "Island", "Forest"], ["Island", "Island"], {4: (5, 4, 2, 1)})

    def test_with_one_basic_left_none_goes_to_the_hand(self):
        # The library's one basic enters tapped: turn 4 has no land drop: 4.
        self.played(["Island", "Forest", "Forest"], ["Island"], {4: (4, 2, 2, 1), 5: (4, 2, 2, 1)})
        self.played(["Island", "Forest", "Forest"], ["Forest"], {4: (4, 1, 3, 1), 5: (4, 1, 3, 1)})


class VineglimmerSnarlTests(unittest.TestCase):
    """"As this land enters, you may reveal a Forest or Island card from your
    hand. If you don't, this land enters tapped. {T}: Add {G} or {U}." The
    deck's Forest or Island cards, by type line: Forest, Island, and Breeding
    Pool, Sodden Verdure and Turbulent Wilderness ("Land - Forest Island").
    The reveal is free, so it is made whenever the hand holds one. The land
    drop's order (LandTableTests) ranks the Snarl by how it would enter: an
    untapped land of both colours with one, else a tapped land. Fillers are
    Counterspells. figures: total, {U}, {G}, Zimone; ``tapped``: whether the
    land drops of turns 1 and 2 entered tapped."""

    def played(self, seven, want, tapped=None, **game):
        stats = one_game(seven, **game)
        self.assertEqual({turn: figures(stats, turn) for turn in want}, want)
        if tapped is not None:
            self.assertEqual(stats["tapped_land_turns"], tapped)

    def test_a_forest_or_island_card_in_the_hand_lets_it_enter_untapped(self):
        # Turn 1: the Snarl goes first and enters untapped: one {G} or {U}.
        # Turn 2: the other card: a Forest adds {G}, an Island {U}, Breeding
        # Pool either; Sodden Verdure (no basic land out) and Turbulent
        # Wilderness enter tapped, so the Snarl's mana alone.
        for card, second, late in (("Forest", (2, 1, 2, 0), 0), ("Island", (2, 2, 1, 0), 0),
                                   ("Breeding Pool", (2, 2, 2, 0), 0), ("Sodden Verdure", (1, 1, 1, 0), 1),
                                   ("Turbulent Wilderness", (1, 1, 1, 0), 1)):
            for hand in ([card, SNARL], [SNARL, card]):
                with self.subTest(hand=hand):
                    self.played(hand, {1: (1, 1, 1, 0), 2: second}, tapped={1: 0, 2: late})

    def test_alone_in_the_hand_it_enters_tapped_on_turn_1(self):
        # Turn 1: tapped, no mana. Turn 2 (no land): one {G} or {U}.
        self.played([SNARL], {1: (0, 0, 0, 0), 2: (1, 1, 1, 0)}, tapped={1: 1, 2: 0})

    def test_a_card_without_either_type_is_not_revealed(self):
        # Otawara ("Legendary Land", {U}), Yavimaya Coast ("Land", {G} or
        # {U}) and Reliquary Tower ("Land", {C}) enter untapped and go first;
        # turn 2: the Snarl, tapped though another land is out: turn 1's mana
        # again; turn 3 (no land): both. Nature's Lore names a Forest card and
        # is none; with no Forest card in the library it is not cast.
        for card, first, both in (("Otawara, Soaring City", (1, 1, 0, 0), (2, 2, 1, 0)),
                                  ("Yavimaya Coast", (1, 1, 1, 0), (2, 2, 2, 0)),
                                  ("Reliquary Tower", (1, 0, 0, 0), (2, 1, 1, 0))):
            for spells in ([], ["Nature's Lore"]):
                with self.subTest(card=card, spells=spells):
                    self.played([card, SNARL, *spells], {1: first, 2: first, 3: both}, tapped={1: 0, 2: 1})

    def test_a_second_snarl_is_not_revealed(self):
        # Two Snarls (made up: the deck has one), type line "Land": each
        # enters tapped. Turn 2: the first's mana; turn 3: both.
        self.played([SNARL, SNARL], {1: (0, 0, 0, 0), 2: (1, 1, 1, 0), 3: (2, 2, 2, 0)}, tapped={1: 1, 2: 1})

    def test_later_the_hand_counts_and_not_the_lands_out(self):
        # Island on turn 1, Forest on turn 2, the Snarl drawn on turn 3. No
        # other land in the hand: tapped, {U}{G} (2); turn 4: 3, Zimone. With
        # a second Forest in the hand: untapped, 3 and Zimone on turn 3; turn
        # 4 that Forest: 4.
        draws = [FILLER, FILLER, SNARL]
        self.played(["Island", "Forest"], {2: (2, 1, 1, 0), 3: (2, 1, 1, 0), 4: (3, 2, 2, 1)}, draws=draws)
        self.played(["Island", "Forest", "Forest"], {2: (2, 1, 1, 0), 3: (3, 2, 2, 1), 4: (4, 2, 3, 1)}, draws=draws)

    def test_it_waits_behind_untapped_lands_until_a_card_can_be_revealed(self):
        # Turn 1 Command Tower; turn 2 Reliquary Tower ({C}, untapped) before
        # the Snarl, which would enter tapped: one {G} or {U} and {C}. Turn 3
        # draws a Forest: the Snarl reveals it and goes first: two of either
        # colour and {C}, Zimone. Turn 4: the Forest.
        self.played(["Command Tower", "Reliquary Tower", SNARL],
                    {1: (1, 1, 1, 0), 2: (2, 1, 1, 0), 3: (3, 2, 2, 1), 4: (4, 2, 3, 1)},
                    tapped={1: 0, 2: 0}, draws=[FILLER, FILLER, "Forest"])

    def test_a_basic_kodamas_reach_puts_into_the_hand_is_revealed(self):
        # Command Tower, Island, Forest; turn 3's three mana pay Kodama's
        # Reach ({2}{G}), after the land drop: an Island onto the battlefield
        # tapped (two lands out make {U}, two {G}), the library's other basic
        # to the hand. Turn 4 draws the Snarl. Two Islands in the library: one
        # is in the hand, the Snarl enters untapped: Tower, two Islands,
        # Forest, Snarl: 5, 4 blue, 3 green. One Island: it is on the
        # battlefield, nothing to reveal: tapped: 4, 3 blue, 2 green.
        hand, draws = ["Command Tower", "Island", "Forest", "Kodama's Reach"], [FILLER, FILLER, FILLER, SNARL]
        self.played(hand, {3: (3, 2, 2, 1), 4: (5, 4, 3, 1)}, draws=draws, bottom=["Island", "Island"])
        self.played(hand, {3: (3, 2, 2, 1), 4: (4, 3, 2, 1)}, draws=draws, bottom=["Island"])

    def test_a_paid_mulligan_ranks_it_by_the_hand(self):
        # Two hands of blanks are mulliganed; the third, seven lands, is kept
        # and gives up one card, its lowest land by turn 1's land drop order.
        # With a Forest to reveal the Snarl is an untapped land of both
        # colours: the first by name of the untapped lands that make {C}
        # goes. With Command Tower in its place the Snarl would enter tapped,
        # the only one: it goes.
        colourless = ["Alchemist's Refuge", "Fountainport", "Hall of Oracles", "Opal Palace", "Reliquary Tower"]
        for card, want in (("Forest", "Alchemist's Refuge"), ("Command Tower", SNARL)):
            with self.subTest(beside=card):
                seven = [SNARL, card, *colourless]
                game, bottom = bottomed(seven)
                self.assertEqual((bottom, sorted(game.hand)), ((2, want, 6), sorted(set(seven) - {want})))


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
        # Vineglimmer Snarl: "{T}: Add {G} or {U}." Turn 1: it reveals an
        # Island (VineglimmerSnarlTests) and, untapped and of both colours,
        # goes before it; then the two Islands: {G} from turn 1 (from turn 2
        # under the stand-in this module had, an Island first), Zimone on
        # turn 3.
        stats = one_game(["Island", "Island", SNARL])
        self.assertEqual([figures(stats, turn) for turn in (1, 2, 3)], [(1, 1, 1, 0), (2, 2, 1, 0), (3, 3, 1, 1)])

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

    def test_a_fabled_passage_with_no_basic_to_find_uses_up_the_land_drop(self):
        # No basic land in the library. Turn 1: the Passage keeps its rank and
        # goes before the Island in the hand; sacrificed, it finds nothing:
        # no mana, no land that entered tapped, and the Island waits. Turn 2:
        # the Island, {U}. Turn 3 (no land): {U}.
        stats = one_game(["Island", "Fabled Passage"])
        self.assertEqual(([figures(stats, turn) for turn in (1, 2, 3)], stats["tapped_land_turns"]),
                         ([(0, 0, 0, 0), (1, 1, 0, 0), (1, 1, 0, 0)], {1: 0, 2: 0}))

    def test_a_fabled_passage_that_found_nothing_is_no_other_land_for_the_sanctum(self):
        # The Passage puts no land out (owner decision 2026-12-28; it stayed
        # as a land with no mana before). No basic land in the library.
        # Botanical Sanctum: "enters tapped unless you control two or fewer
        # other lands." Untapped lands of both colours go by name, last name
        # first: Yavimaya Coast, the Passage (nothing), Command Tower, the
        # Sanctum. Turn 4: two other lands, untapped: 3 of either colour,
        # Zimone (tapped beside a Passage that stayed: 2).
        stats = one_game(["Yavimaya Coast", "Fabled Passage", "Command Tower", "Botanical Sanctum"])
        self.assertEqual([figures(stats, turn) for turn in (1, 2, 3, 4)],
                         [(1, 1, 1, 0), (1, 1, 1, 0), (2, 2, 2, 0), (3, 3, 3, 1)])

    def test_a_fabled_passage_that_found_nothing_is_no_other_land_for_the_cascade(self):
        # Dreamroot Cascade: "enters tapped unless you control two or more
        # other lands." The Passage (nothing), the Island (untapped, before
        # the Cascade, which would enter tapped), the Cascade on turn 3 beside
        # one other land, tapped: {U} (2 mana beside a Passage that stayed).
        # Turn 4 (no land): 2, 2 blue, 1 green.
        stats = one_game(["Fabled Passage", "Island", "Dreamroot Cascade"])
        self.assertEqual([figures(stats, turn) for turn in (1, 2, 3, 4)],
                         [(0, 0, 0, 0), (1, 1, 0, 0), (1, 1, 0, 0), (2, 2, 1, 0)])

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


class SimicSignetTests(unittest.TestCase):
    """"{1}, {T}: Add {G}{U}." Its cast turn with nothing, a {G}, a {C}, or a
    {G} and a {U} left is in SpendableManaTests. On later turns it is one mana
    of either colour, a stand-in."""

    def test_a_colourless_mana_pays_its_one_beside_a_green_and_a_blue(self):
        # Turns 1 to 3 three lands of {C}; turn 4 Simic Growth Chamber,
        # tapped; turn 5 draws the Signet and no land: {C}{C}{C}{U}{G}. No
        # green before that turn, so Three Visits waits. The Signet's {2} takes
        # {C}{C}; {C}, {U}, {G} are left, and the {C} pays its {1}: {U}{U}{G}{G}
        # (had the {U} or the {G} paid it, a {C} would stand among them).
        # Three Visits takes a {G} and, generic taking blue before green, a
        # {U}; Breeding Pool enters untapped: {U}{G} and one of either.
        game = kept([TOWER, "Opal Palace", "Alchemist's Refuge", CHAMBER, "Three Visits"],
                    [BLANK] * 4 + ["Simic Signet"], ["Breeding Pool"], last=5)
        self.assertEqual((held(game), points(game)), ([], [(1, 1, 3, 0), (2, 2, 0, 0), (1, 1, 0, 1)]))

    def test_later_it_is_one_mana_of_either_colour_whatever_is_beside_it(self):
        # Cast on turn 2 off its two lands. Turn 3 with two Islands: {U}{U}
        # and one of either, so three blue: high, by the card one {U} pays for
        # {G}{U}, two blue at most. With Reliquary Tower and Opal Palace:
        # {C}{C} and one of either, which does not pay Simic Ascendancy
        # ({G}{U}): low, by the card a {C} becomes {G}{U}.
        self.assertEqual(points(kept(["Island", "Island", "Simic Signet"], last=3)), [(2, 0, 0, 1)])
        self.assertEqual(record(["Island", "Island", "Simic Signet"])["u_by_turn"][3], [3])
        colourless = [TOWER, "Opal Palace", "Simic Signet", "Simic Ascendancy"]
        self.assertEqual((points(kept(colourless, last=3)), castable(colourless, 3)), ([(0, 0, 2, 1)], [0, 0, 0]))


class SimicGrowthChamberTests(unittest.TestCase):
    """"This land enters tapped. When this land enters, return a land you
    control to its owner's hand. {T}: Add {G}{U}." Two mana, one of each
    colour; the return is not played, so alone on the battlefield it stays,
    where the card would return itself: reads high."""

    def test_it_enters_tapped_and_then_makes_one_green_and_one_blue(self):
        # Turn 1: tapped. Sol Ring in the hand waits. Turn 2: {G}{U}; generic
        # takes blue before green, so Sol Ring's {1} leaves the {G}, and it
        # adds {C}{C}.
        self.assertEqual([points(kept([CHAMBER, "Sol Ring"], last=turn)) for turn in (1, 2)],
                         [[(0, 0, 0, 0)], [(1, 1, 0, 0), (0, 1, 2, 0)]])
        self.assertEqual(record([CHAMBER, "Sol Ring"])["tapped_land_turns"], {1: 1, 2: 0})

    def test_which_costs_it_pays_alone(self):
        # Turn 2, the spell drawn then: {G}{U}, and a cost of one or two mana
        # with at most one symbol of each colour; not {U}{U} nor {G}{G}.
        for spell, want in (("Simic Ascendancy", 1),        # {G}{U}
                            ("Reality Shift", 1),           # {1}{U}
                            ("Heroic Intervention", 1),     # {1}{G}
                            ("The Ozolith", 1),             # {1}
                            ("Mystic Remora", 1),           # {U}
                            ("Hardened Scales", 1),         # {G}
                            ("Counterspell", 0),            # {U}{U}
                            ("Primordial Hydra", 0),        # {X}{G}{G}
                            ("Inspiring Call", 0)):         # {2}{G}
            with self.subTest(spell=spell):
                self.assertEqual(castable([CHAMBER], 2, draws=[BLANK, spell]), [0, want])

    def test_it_is_played_after_every_untapped_land(self):
        # Turn 1 Reliquary Tower ({C}, untapped), turn 2 the Chamber, tapped;
        # turn 3: {C}{G}{U}.
        self.assertEqual([points(kept([CHAMBER, TOWER], last=turn)) for turn in (1, 2, 3)],
                         [[(0, 0, 1, 0)], [(0, 0, 1, 0)], [(1, 1, 1, 0)]])

    def test_fabled_passage_counts_it_for_both_colours(self):
        # Alone it makes as much blue as green: an Island, though a Forest lies
        # lower. Beside an Island (turn 1) blue leads: a Forest, though an
        # Island lies lower.
        self.assertEqual(kept([CHAMBER], [BLANK, PASSAGE], ["Forest", "Island"], last=2).lands, [CHAMBER, "Island"])
        self.assertEqual(kept([CHAMBER, "Island"], [BLANK, BLANK, PASSAGE], ["Island", "Forest"], last=3).lands,
                         ["Island", CHAMBER, "Forest"])

    def test_kodamas_reach_counts_it_for_both_colours(self):
        # Turn 1 the Island, turn 2 the Chamber; turn 3 draws the Reach and no
        # land: {U}{U}{G} pay it. Two blue and one green out: a Forest, tapped;
        # two and two: an Island, the land drop.
        game = kept([CHAMBER, "Island"], [BLANK, BLANK, "Kodama's Reach"], ["Forest", "Island", "Forest", "Island"],
                    last=3)
        self.assertEqual((game.lands, game.tapped, points(game)),
                         (["Island", CHAMBER, "Forest", "Island"], {2}, [(2, 1, 0, 0), (1, 0, 0, 0)]))


class SearchCardsTests(unittest.TestCase):
    """Which cards a search takes and which it leaves, off the lands out and
    the hand: the record says neither."""

    def test_of_two_untapped_duals_the_lower_in_the_library_is_taken(self):
        # Turn 2, two Forests out: Breeding Pool and Sodden Verdure would both
        # enter untapped and make both colours.
        for search in ("Three Visits", "Nature's Lore"):
            for lower, higher in (("Breeding Pool", "Sodden Verdure"), ("Sodden Verdure", "Breeding Pool")):
                with self.subTest(search=search, lower=lower):
                    game = kept(["Forest", "Forest", search], bottom=["Forest", lower, higher], last=2)
                    self.assertEqual((game.lands, game.tapped, game.library[:2]),
                                     (["Forest", "Forest", lower], set(), ["Forest", higher]))

    def test_a_search_with_nothing_to_find_stays_in_the_hand(self):
        # Turn 3's three lands pay each of them. A Forest card for Three
        # Visits and Nature's Lore: an Island, Command Tower, the Chamber and
        # Fabled Passage are none. A basic land for Kodama's Reach: Breeding
        # Pool ("Land - Forest Island") is none.
        for search, library in (("Three Visits", ["Island", "Command Tower", CHAMBER, PASSAGE]),
                                ("Nature's Lore", ["Island", "Command Tower", CHAMBER, PASSAGE]),
                                ("Kodama's Reach", ["Breeding Pool", "Command Tower", CHAMBER, PASSAGE])):
            with self.subTest(search=search):
                game = kept(["Island", "Forest", "Forest", search], bottom=library, last=3)
                self.assertEqual((held(game), game.lands), ([search], ["Island", "Forest", "Forest"]))

    def test_kodamas_reach_with_no_land_drop_plays_the_scarcer_colour(self):
        # Three Forests; turn 4 draws the Reach and no land. No blue: an
        # Island, tapped; one blue and three green: an Island again, though a
        # Forest lies lower, untapped as the land drop: {U} at that point.
        game = kept(["Forest"] * 3, [BLANK] * 3 + ["Kodama's Reach"], ["Forest", "Island", "Island"], last=4)
        self.assertEqual((game.lands, game.tapped, held(game), points(game)),
                         (["Forest"] * 3 + ["Island"] * 2, {3}, [], [(0, 3, 0, 0), (1, 0, 0, 0)]))

    def test_kodamas_reach_with_no_land_drop_and_one_basic_left(self):
        # The one Island enters tapped, and the turn has no land drop.
        game = kept(["Forest"] * 3, [BLANK] * 3 + ["Kodama's Reach"], ["Island"], last=4)
        self.assertEqual((game.lands, game.tapped, game.land_drop, points(game)),
                         (["Forest"] * 3 + ["Island"], {3}, None, [(0, 3, 0, 0), (0, 0, 0, 0)]))

    def test_fabled_passage_finds_the_scarcer_colour(self):
        # Island, Island, Forest out: a Forest, though an Island lies lower;
        # the fourth land, so untapped. Island, Forest out, as many of each: an
        # Island, though a Forest lies lower; the third land, tapped.
        game = kept(["Island", "Forest", "Island"], [BLANK] * 3 + [PASSAGE], ["Island", "Forest"], last=4)
        self.assertEqual((game.lands, game.tapped), (["Island", "Island", "Forest", "Forest"], set()))
        game = kept(["Island", "Forest"], [BLANK] * 2 + [PASSAGE], ["Forest", "Island"], last=3)
        self.assertEqual((game.lands, game.tapped), (["Island", "Forest", "Island"], {2}))

    def test_fabled_passage_finds_no_dual(self):
        # "Search your library for a basic land card": Breeding Pool ("Land -
        # Forest Island") is none, so no land is out and it stays in the library.
        game = kept([PASSAGE], bottom=["Breeding Pool"])
        self.assertEqual((game.lands, "Breeding Pool" in game.library, points(game)), ([], True, [(0, 0, 0, 0)]))


class LandFactsTests(unittest.TestCase):
    """What each land makes and how it enters, the kept readings among
    them."""

    def test_each_land_alone(self):
        # The turn's mana on turns 1 and 2 with no other land, and the turns
        # whose land drop entered tapped. Kept readings: Flooded Grove and
        # Overflowing Basin one free mana of either colour (high here: by
        # their cards {C} and nothing), Exotic Orchard either colour (high: no
        # opponent has a land here), Opal Palace and Hall of Oracles {C}
        # alone. Breeding Pool's 2 life is paid. Fabled Passage finds nothing.
        blue, green, colourless, either, none = (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1), (0, 0, 0, 0)
        for land, first, second, drops in (
                ("Island", blue, blue, {1: 0, 2: 0}), ("Forest", green, green, {1: 0, 2: 0}),
                ("Otawara, Soaring City", blue, blue, {1: 0, 2: 0}),
                ("Breeding Pool", either, either, {1: 0, 2: 0}), ("Command Tower", either, either, {1: 0, 2: 0}),
                ("Exotic Orchard", either, either, {1: 0, 2: 0}), ("Yavimaya Coast", either, either, {1: 0, 2: 0}),
                ("Flooded Grove", either, either, {1: 0, 2: 0}), ("Overflowing Basin", either, either, {1: 0, 2: 0}),
                ("Botanical Sanctum", either, either, {1: 0, 2: 0}),
                ("Dreamroot Cascade", none, either, {1: 1, 2: 0}), ("Hinterland Harbor", none, either, {1: 1, 2: 0}),
                ("Sodden Verdure", none, either, {1: 1, 2: 0}), (SNARL, none, either, {1: 1, 2: 0}),
                (WILDERNESS, none, either, {1: 1, 2: 0}), (CHAMBER, none, (1, 1, 0, 0), {1: 1, 2: 0}),
                ("Alchemist's Refuge", colourless, colourless, {1: 0, 2: 0}),
                ("Fountainport", colourless, colourless, {1: 0, 2: 0}),
                ("Hall of Oracles", colourless, colourless, {1: 0, 2: 0}),
                ("Opal Palace", colourless, colourless, {1: 0, 2: 0}), (TOWER, colourless, colourless, {1: 0, 2: 0}),
                ("Rogue's Passage", colourless, colourless, {1: 0, 2: 0}), (PASSAGE, none, none, {1: 0, 2: 0})):
            with self.subTest(land=land):
                self.assertEqual((points(kept([land])), points(kept([land], last=2)),
                                  record([land])["tapped_land_turns"]), ([first], [second], drops))

    def test_when_a_land_enters_tapped(self):
        # The lands named are played on turns 1, 2, ..., and the land under
        # test, drawn on the next turn, is that turn's only land.
        for land, out, tapped in (
                # "unless you control a Forest or an Island"
                ("Hinterland Harbor", ["Island"], False), ("Hinterland Harbor", ["Forest"], False),
                ("Hinterland Harbor", ["Breeding Pool"], False), ("Hinterland Harbor", ["Sodden Verdure"], False),
                ("Hinterland Harbor", [WILDERNESS], False), ("Hinterland Harbor", ["Command Tower"], True),
                ("Hinterland Harbor", ["Otawara, Soaring City"], True), ("Hinterland Harbor", [CHAMBER], True),
                # "unless you control two or fewer other lands"
                ("Botanical Sanctum", ["Island"] * 2, False), ("Botanical Sanctum", ["Island"] * 3, True),
                # "unless you control two or more other lands"
                ("Dreamroot Cascade", ["Island"], True), ("Dreamroot Cascade", ["Command Tower", TOWER], False),
                # "unless you control two or more basic lands"
                ("Sodden Verdure", ["Island", "Forest"], False), ("Sodden Verdure", ["Forest"] * 2, False),
                ("Sodden Verdure", ["Island"], True), ("Sodden Verdure", ["Island", "Command Tower"], True),
                ("Sodden Verdure", ["Island", "Breeding Pool"], True),
                # "unless your opponents control eight or more lands": always
                # tapped here, a floor (four players' opponents have them by
                # about turn 3).
                (WILDERNESS, ["Island"] * 3, True), (WILDERNESS, ["Island"] * 6, True)):
            with self.subTest(land=land, out=out):
                game = kept(out, [BLANK] * len(out) + [land], last=len(out) + 1)
                self.assertEqual((game.lands[-1], len(out) in game.tapped), (land, tapped))

    def test_the_filter_lands_beside_another_land_read_low(self):
        # Turn 2. Reliquary Tower and Overflowing Basin: {C} and one of either
        # do not pay {G}{U} (by the card the {C} becomes {G}{U}). An Island and
        # Flooded Grove: {U} and one of either do not pay {G}{G} (by the card
        # the {U} becomes {G}{G}).
        self.assertEqual(castable([TOWER, "Overflowing Basin", "Simic Ascendancy"], 2), [0, 0])
        self.assertEqual(castable(["Island", "Flooded Grove", "Primordial Hydra"], 2), [0, 0])

    def test_opal_palace_and_hall_of_oracles_never_make_a_colour(self):
        # Turn 2: an Island and either: {U}{C} do not pay Hardened Scales
        # ({G}). By the cards the Island pays "{1}, {T}: Add one mana of any
        # color": low.
        for land in ("Opal Palace", "Hall of Oracles"):
            with self.subTest(land=land):
                self.assertEqual((points(kept(["Island", land], last=2)),
                                  castable(["Island", land, "Hardened Scales"], 2)), ([(1, 0, 1, 0)], [0, 0]))

    def test_fountainport_makes_no_treasure(self):
        # Turn 5: four Islands and Fountainport. Turn 6 (no land): the same
        # five mana. By the card turn 5's four Islands pay "{4}, {T}: Create a
        # Treasure token", a sixth mana on turn 6: low.
        hand = ["Island"] * 4 + ["Fountainport"]
        self.assertEqual([points(kept(hand, last=turn)) for turn in (5, 6)], [[(4, 0, 1, 0)]] * 2)


class LandOrderTests(unittest.TestCase):
    """The land drop's order, written lowest first: a land that enters tapped
    before one that does not; among each a land of {C}, then one of one colour,
    then one of both; a tie goes to the later name. Fabled Passage counts as an
    untapped land of both colours. Vineglimmer Snarl, whose place the hand
    decides, stands apart."""

    TAPPED = ["Dreamroot Cascade", "Hinterland Harbor", "Simic Growth Chamber", "Sodden Verdure",
              "Turbulent Wilderness"]
    ORDER = [*TAPPED, "Alchemist's Refuge", "Fountainport", "Hall of Oracles", "Opal Palace", "Reliquary Tower",
             "Rogue's Passage", "Forest", "Island", "Otawara, Soaring City", "Botanical Sanctum", "Breeding Pool",
             "Command Tower", "Exotic Orchard", "Fabled Passage", "Flooded Grove", "Overflowing Basin",
             "Yavimaya Coast"]

    def test_a_land_drop_takes_the_higher_of_two_lands(self):
        # Turn 1, nothing out.
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for hand in ([lower, higher], [higher, lower]):
                with self.subTest(hand=hand):
                    self.assertEqual(held(kept(hand)), [lower])

    def test_the_snarls_place(self):
        # Beside a Forest it would enter untapped: after Yavimaya Coast, before
        # Overflowing Basin. With no Forest or Island card in the hand it would
        # enter tapped: before Simic Growth Chamber, after Alchemist's Refuge.
        for hand, played in ((["Yavimaya Coast", SNARL, "Forest"], "Yavimaya Coast"),
                             (["Overflowing Basin", SNARL, "Forest"], SNARL),
                             ([CHAMBER, SNARL], SNARL), (["Alchemist's Refuge", SNARL], "Alchemist's Refuge")):
            with self.subTest(hand=hand):
                self.assertEqual(kept(hand).lands, [played])

    def test_the_place_follows_how_a_land_would_enter_then(self):
        # Islands on the turns before. Turn 2: Hinterland Harbor, tapped on
        # turn 1, would enter untapped beside the Island: before Command Tower,
        # just drawn, by name. Turn 3: so would Dreamroot Cascade beside two
        # other lands and Sodden Verdure beside two basic lands, each tapped
        # until then. Turn 4: Botanical Sanctum, just drawn, would enter tapped
        # beside three: after Reliquary Tower.
        for hand, draws, turn, want, left in (
                (["Island", "Hinterland Harbor"], [BLANK, "Command Tower"], 2, "Hinterland Harbor", "Command Tower"),
                (["Island"] * 2 + ["Dreamroot Cascade"], [BLANK] * 2 + ["Command Tower"], 3, "Dreamroot Cascade",
                 "Command Tower"),
                (["Island"] * 2 + ["Sodden Verdure"], [BLANK] * 2 + ["Command Tower"], 3, "Sodden Verdure",
                 "Command Tower"),
                (["Island"] * 3 + [TOWER], [BLANK] * 3 + ["Botanical Sanctum"], 4, TOWER, "Botanical Sanctum")):
            with self.subTest(land=want, turn=turn):
                game = kept(hand, draws, last=turn)
                self.assertEqual((game.lands, held(game)), (["Island"] * (turn - 1) + [want], [left]))

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Either of the two held six times.
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    self.assertEqual(bottomed(seven)[1], (2, lower, 6))

    def test_the_order_names_every_land_of_the_deck(self):
        # No game shows a land left out: the tests above would compare it with
        # nothing.
        self.assertEqual(sorted([*self.ORDER, SNARL]), sorted({card["name"] for card in DECK["decklist"]} & LANDS))


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the three
    rocks, Birds of Paradise and Llanowar Elves; Kami of Whispered Hopes is
    never one. The first mulligan is free, the second bottoms one card."""

    def test_which_cards_keep_a_hand_with_one_land(self):
        # The same seven is dealt each time. A Forest does not cast the rocks
        # of {2}.
        for card, taken in (("Sol Ring", 0), ("Arcane Signet", 2), ("Simic Signet", 2), ("Birds of Paradise", 0),
                            ("Llanowar Elves", 0), (TOWER, 0), (CHAMBER, 0), (PASSAGE, 0),
                            ("Kami of Whispered Hopes", 2), ("Three Visits", 2), ("Nature's Lore", 2),
                            ("Kodama's Reach", 2), ("Stonecoil Serpent", 2)):
            with self.subTest(card=card):
                self.assertEqual(dict(record(["Forest", card])["mulligan_attempts"]), {taken: 1})

    def test_a_source_the_hand_cannot_cast_does_not_count(self):
        # Two rocks or two creatures and no land; Birds of Paradise beside an
        # Island.
        for hand in (["Arcane Signet", "Simic Signet"], ["Birds of Paradise", "Llanowar Elves"],
                     ["Island", "Birds of Paradise"]):
            with self.subTest(hand=hand):
                self.assertEqual(dict(record(hand)["mulligan_attempts"]), {2: 1})

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        for lands, taken in ((2, 0), (5, 0), (6, 2), (7, 2)):
            with self.subTest(lands=lands):
                self.assertEqual(dict(record(["Forest"] * lands)["mulligan_attempts"]), {taken: 1})

    def test_what_a_paid_mulligan_bottoms(self):
        # Off the kept game's library. The dearest card that is no source (Kami
        # {2}{G} is none), the first drawn among equals (a seven is drawn from
        # its last card). With none: of five lands or more the land drop's
        # lowest on turn 1 (Forest before Island; the tapped Chamber before a
        # land of {C}); of fewer, the dearest source that is no land.
        four, five = ["Forest"] * 4, ["Forest"] * 5
        for seven, bottom in ((four + ["Sol Ring", "Llanowar Elves", "Kami of Whispered Hopes"],
                               "Kami of Whispered Hopes"),
                              (four + ["Llanowar Elves", "Kodama's Reach", "Kami of Whispered Hopes"],
                               "Kami of Whispered Hopes"),
                              (four + ["Llanowar Elves", "Kami of Whispered Hopes", "Kodama's Reach"],
                               "Kodama's Reach"),
                              (five + ["Birds of Paradise", "Three Visits"], "Three Visits"),
                              (four + ["Sol Ring", "Arcane Signet", "Birds of Paradise"], "Arcane Signet"),
                              (four + ["Arcane Signet", "Simic Signet", "Sol Ring"], "Simic Signet"),
                              (four + ["Simic Signet", "Arcane Signet", "Sol Ring"], "Arcane Signet"),
                              (["Forest", "Island", "Island", "Island", "Island", "Llanowar Elves", "Simic Signet"],
                               "Forest"),
                              (["Forest", "Island", CHAMBER, TOWER, "Opal Palace", "Llanowar Elves", "Simic Signet"],
                               CHAMBER)):
            with self.subTest(seven=seven):
                self.assertEqual(bottomed(seven)[1], (2, bottom, 6))

    def test_the_snarl_is_ranked_before_the_bottomed_card_leaves(self):
        # The Snarl, a land it could reveal and five untapped lands of neither
        # type. It ranks as an untapped land of both colours: the other is the
        # lowest and is bottomed. (Ranked as it would enter without that card,
        # it would be below a Forest or an Island and bottomed for it.) With
        # nothing left to reveal it goes last, on turn 6, tapped. A floor.
        colourless = ["Rogue's Passage", TOWER, "Opal Palace", "Hall of Oracles", "Fountainport"]
        both = ["Yavimaya Coast", "Overflowing Basin", "Flooded Grove", "Exotic Orchard", "Command Tower"]
        for card, five in ((WILDERNESS, colourless), ("Sodden Verdure", colourless), ("Forest", both),
                           ("Island", both)):
            with self.subTest(card=card):
                game, bottom = bottomed([SNARL, card, *five])
                for turn in range(1, 7):
                    game.play_turn(turn)
                self.assertEqual((bottom, game.lands, game.tapped), ((2, card, 6), [*five, SNARL], {5}))


class ZimoneTests(unittest.TestCase):
    """Zimone, Infinite Analyst {1}{G}{U}, read as payable or not and never
    cast."""

    def test_the_first_turn_that_pays_for_her(self):
        # A {G}, a {U} and a third mana. Turn 2 with Llanowar Elves off
        # Command Tower on turn 1 ({G}, {U} and one of either). With no blue or
        # no green: never.
        for hand, first in ((["Island", "Forest", TOWER], [3]), (["Command Tower", "Island", "Llanowar Elves"], [2]),
                            (["Forest", "Island", "Birds of Paradise"], [3]), ([TOWER, CHAMBER], [3]),
                            (["Island", "Forest"], []), (["Island", "Island", TOWER], []),
                            (["Forest", "Forest", "Sol Ring", "Llanowar Elves"], [])):
            with self.subTest(hand=hand):
                self.assertEqual(record(hand)["commander_castable_turn"], first)

    def test_she_takes_no_mana(self):
        # Island, Forest and Reliquary Tower pay for her from turn 3 on: 3 mana
        # each turn, all of it left at turn 3's one point.
        hand = ["Island", "Forest", TOWER]
        stats = record(hand)
        self.assertEqual(([stats["mana_by_turn"][turn][0] for turn in range(1, 6)],
                          [stats["commander_by_turn"][turn] for turn in range(1, 6)]),
                         ([1, 2, 3, 3, 3], [0, 0, 1, 1, 1]))
        self.assertEqual(points(kept(hand, last=3)), [(1, 1, 1, 0)])


class CastableSpellTests(unittest.TestCase):
    """"A spell castable": a card in the hand payable at a point of the turn,
    by its printed cost, {X} as 0, whether or not it has a target. No land,
    rock, search or mana creature counts."""

    def test_which_cards_in_the_hand_count(self):
        # Islands on turns 1 and 2, Forests on turns 3 and 4: {U}, {U}{U},
        # {U}{U}{G}, {U}{U}{G}{G}; a Forest at the library's bottom.
        lands = ["Island", "Island", "Forest", "Forest"]
        for card in ("Sol Ring", "Arcane Signet", "Simic Signet", "Birds of Paradise", "Llanowar Elves",
                     "Kami of Whispered Hopes", "Three Visits", "Nature's Lore", "Kodama's Reach", TOWER, CHAMBER):
            with self.subTest(card=card):
                self.assertEqual(castable([*lands, card], 4, bottom=["Forest"]), [0, 0, 0, 0])
        for card, want in (("Stonecoil Serpent", [1, 1, 1, 1]),         # {X}
                           ("Swan Song", [1, 1, 1, 1]),                 # {U}
                           ("Hardened Scales", [0, 0, 1, 1]),           # {G}
                           ("Counterspell", [0, 1, 1, 1]),              # {U}{U}
                           ("Mathemagics", [0, 1, 1, 1]),               # {X}{X}{U}{U}
                           ("Primordial Hydra", [0, 0, 0, 1]),          # {X}{G}{G}
                           ("The Goose Mother", [0, 0, 1, 1]),          # {X}{G}{U}
                           ("Reality Shift", [0, 1, 1, 1]),             # {1}{U}
                           ("Fierce Guardianship", [0, 0, 1, 1]),       # {2}{U}; free beside a commander: low
                           ("Zegana, Utopian Speaker", [0, 0, 0, 1]),   # {2}{G}{U}
                           ("Oversimplify", [0, 0, 0, 0])):             # {3}{G}{U}
            with self.subTest(card=card):
                self.assertEqual(castable([*lands, card], 4), want)

    def test_a_cost_of_x_alone_counts_with_no_mana_at_all(self):
        # Turn 1: the Chamber, tapped: no mana, and Stonecoil Serpent ({X}),
        # drawn that turn, counts all the same: high.
        self.assertEqual((points(kept([CHAMBER], ["Stonecoil Serpent"])),
                          castable([CHAMBER], 1, draws=["Stonecoil Serpent"])), ([(0, 0, 0, 0)], [1]))

    def test_the_great_henge_is_never_cast(self):
        # {7}{G}{G}: payable from the ninth Forest, on turn 9. It stays in the
        # hand, and turn 10 (no land) has nine mana again: its {G}{G} is not
        # read, nor what a creature's power takes off its cost: low.
        hand, draws = ["Forest"] * 5 + ["The Great Henge"], ["Forest"] * 4
        self.assertEqual(castable(hand, 10, draws=draws), [0] * 8 + [1, 1])
        game = kept(hand, draws, last=10)
        self.assertEqual((points(game), held(game)), ([(0, 9, 0, 0)], ["The Great Henge"]))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: twelve Forests, four
        # Islands and 21 other lands; three rocks and three mana creatures,
        # published as rocks; 56 other cards, the three searches among them. A
        # swap that moves these counts updates them by hand. No run shows them
        # all: the console prints the numbers, not which cards are the rocks.
        cards = sim.build_decklist(DECK)
        kinds = sim.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), cards.count("Forest"), cards.count("Island"),
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, 12, 4, {"lands": 37, "rocks": 6, "spells": 56},
                          ["Arcane Signet", "Birds of Paradise", "Kami of Whispered Hopes", "Llanowar Elves",
                           "Simic Signet", "Sol Ring"]))


if __name__ == "__main__":
    unittest.main()
