"""scripts/mana_simulation_verdant_tide.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json) and the
hand-read mana table (tests/fixtures/goldfish_mana.json): Eladamri, Korvecdal
costs {1}{G}{G}; Snow-Covered Forest adds {G}; Oran-Rief, the Vastwood "enters
tapped. {T}: Add {G}."; Path of Ancestry "enters tapped. {T}: Add one mana of
any color in your commander's color identity." (Eladamri is mono-green: {G});
The Shire "enters tapped unless you control a legendary creature. {T}: Add
{G}." (the module reads no legendary creature for it: always tapped, a floor); Three
Tree City "{T}: Add {C}." with no enters-tapped clause (its {2} ability is not
read: a floor); Wirewood Lodge and Rogue's Passage "{T}: Add {C}."; Growing
Rites of Itlimoc is a transform card whose front face is a Legendary
Enchantment ({2}{G}), not a land; Llanowar Elves {G}, adds {G} from the turn
after it enters; Nature's Lore {1}{G}, "Search your library for a Forest card,
put that card onto the battlefield" (untapped: a Snow-Covered Forest enters
untapped).

How the module ranks the land drop (its choice): an untapped land before a
tapped one, a land that makes {G} before one that makes {C}, and then the
later name; Garden of Freyalise, a spell // land card, after a land of {C} once
a land out makes {G}.
"""

import importlib
import json
import random
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_verdant_tide")
import mana_engine_lib
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FOREST = "Snow-Covered Forest"
# An instant of the deck's colour ({2}{G}): never a land drop or a mana card here.
FILLER = "Beast Within"


def one_game(seven, draws=(), bottom=(), metadata=METADATA, filler=FILLER):
    """run_simulation (the function the exporter runs for this deck)
    over one pinned game: ``seven`` padded with fillers is the opening hand
    (the deck's last seven cards), ``draws`` are the draws of turns 1, 2, ...
    in order, and ``bottom`` sits at the library's bottom under twelve
    fillers. Every game the run deals (a mulligan too) is dealt from this
    order."""
    seven = list(seven) + [filler] * (7 - len(seven))
    order = list(bottom) + [filler] * 12 + list(reversed(draws)) + seven
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


def figures(stats, turn):
    """The published figures of one game on ``turn``: total mana, {G}
    available, and whether Eladamri ({1}{G}{G}) was castable by then."""
    return (stats["mana_by_turn"][turn][0], stats["g_by_turn"][turn][0], stats["commander_by_turn"][turn])


class LandTableTests(unittest.TestCase):

    def test_lands_that_enter_tapped_and_make_green(self):
        # Oran-Rief, Path of Ancestry, The Shire: tapped, then {G}. (A) Forest,
        # then the land on turn 2: tapped, so one mana and a tapped land drop.
        # (B) Forest, Forest, the land on turn 3: two mana that turn, so
        # Eladamri waits for turn 4, when three {G} pay him.
        for land in ("Oran-Rief, the Vastwood", "Path of Ancestry", "The Shire"):
            with self.subTest(land=land):
                second = one_game([FOREST, land])
                third = one_game([FOREST, FOREST, land])
                self.assertEqual(
                    (figures(second, 2), second["tapped_land_turns"], figures(third, 3), figures(third, 4)),
                    ((1, 1, 0), {1: 0, 2: 1}, (2, 2, 0), (3, 3, 1)))

    def test_three_tree_city_enters_untapped_and_makes_colourless(self):
        # (A) Forest, then Three Tree City on turn 2: untapped, {G} and {C};
        # turn 3 still one {G}. (B) Forest, Forest, the City on turn 3: {G}{G}
        # and {C} pay Eladamri that turn.
        second = one_game([FOREST, "Three Tree City"])
        third = one_game([FOREST, FOREST, "Three Tree City"])
        self.assertEqual(
            (figures(second, 2), second["tapped_land_turns"], figures(second, 3), figures(third, 3)),
            ((2, 1, 0), {1: 0, 2: 0}, (2, 1, 0), (3, 2, 1)))

    def test_three_tree_city_ranks_below_a_land_that_makes_green(self):
        # Three Tree City, an untapped {C} land, goes after Nykthos (kept as
        # one {G}), which adds a colour. Nykthos is the first land drop: {G} on
        # turn 1.
        stats = one_game(["Three Tree City", "Nykthos, Shrine to Nyx"])
        self.assertEqual(figures(stats, 1), (1, 1, 0))

    def test_an_untapped_green_land_ranks_above_three_tree_city(self):
        # Three Tree City, Garden of Freyalise (the land face of Disciple of
        # Freyalise: "As this land enters, you may pay 3 life. If you don't,
        # it enters tapped." and "{T}: Add {G}."; the 3 life is always paid,
        # the kept reading) and Llanowar Elves ({G}, "{T}: Add {G}."). The
        # Garden ranks first: {G} casts the Elves on turn 1. Turn 2: the
        # City's {C}, the Garden's {G} and the Elves' {G} pay Eladamri
        # ({1}{G}{G}).
        stats = one_game(["Three Tree City", "Disciple of Freyalise // Garden of Freyalise", "Llanowar Elves"])
        self.assertEqual((figures(stats, 1), figures(stats, 2)), ((1, 1, 0), (3, 2, 1)))

    def test_a_passage_goes_as_the_forest_it_finds(self):
        # Elven Passage finds the Forest, untapped with Llanowar Elves in the
        # hand: before Three Tree City and Rogue's Passage ({C}), {G} on turn
        # 1. Fabled Passage's enters tapped: after them, {C} on turn 1.
        for colourless in ("Three Tree City", "Rogue's Passage"):
            for passage, green in (("Elven Passage", 1), ("Fabled Passage", 0)):
                with self.subTest(passage=passage, colourless=colourless):
                    stats = one_game([colourless, passage, "Llanowar Elves"], bottom=[FOREST])
                    self.assertEqual(figures(stats, 1), (1, green, 0))

    def test_growing_rites_of_itlimoc_is_not_played_as_a_land(self):
        # Growing Rites in the opening hand beside two Forests: two lands in
        # the hand, two land drops, two mana on turn 3 (the Rites stay a
        # spell in the hand).
        stats = one_game(["Growing Rites of Itlimoc", FOREST, FOREST])
        self.assertEqual((stats["hand_land_counts"], figures(stats, 3)), (Counter({2: 1}), (2, 2, 0)))

    def test_the_published_composition_counts_growing_rites_as_a_spell(self):
        # The exporter's deckComposition is classify_cards' count, which the
        # simulation run does not reach (the exporter reads the deck from
        # deck.json). Growing Rites of Itlimoc (front face a Legendary
        # Enchantment) is a spell; Disciple of Freyalise // Garden of
        # Freyalise (a modal card played by its land face) and a Snow-Covered
        # Forest are lands.
        classified = sim.ENGINE.classify_cards(
            ["Growing Rites of Itlimoc", "Disciple of Freyalise // Garden of Freyalise", FOREST], METADATA)
        self.assertEqual((classified["lands"], classified["spells"]),
                         (["Disciple of Freyalise // Garden of Freyalise", FOREST], ["Growing Rites of Itlimoc"]))

    def test_the_tapped_land_drop_figure_counts_the_land_drop(self):
        # Turn 1: Forest, Llanowar Elves. Turn 2: Oran-Rief (tapped) is the
        # land drop; Forest and the Elves pay Nature's Lore, which puts the
        # library's Snow-Covered Forest onto the battlefield untapped. The
        # land drop entered tapped: turn 2 counts one. (The turn's highest
        # point is point 0, the Forest and the Elves, {G}{G}; after the Lore
        # only the found Forest's {G} is left, so Eladamri waits.)
        stats = one_game([FOREST, "Llanowar Elves", "Nature's Lore", "Oran-Rief, the Vastwood"], bottom=[FOREST])
        self.assertEqual((stats["tapped_land_turns"], figures(stats, 2)), ({1: 0, 2: 1}, (2, 2, 0)))

    def test_nykthos_makes_one_green(self):
        # A kept stand-in (decision 3), untapped. Forest, then Nykthos: {G}{G}.
        self.assertEqual(figures(one_game([FOREST, "Nykthos, Shrine to Nyx"]), 2), (2, 2, 0))

    def test_a_colourless_land_still_makes_colourless(self):
        # Forest, Forest, then Wirewood Lodge or Rogue's Passage ({C}): {G}{G}
        # and {C} pay Eladamri on turn 3.
        for land in ("Wirewood Lodge", "Rogue's Passage"):
            with self.subTest(land=land):
                self.assertEqual(figures(one_game([FOREST, FOREST, land]), 3), (3, 2, 1))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under twelve fillers:
        # the seven and ten draws never reach it. The run stops on it all the
        # same, naming the card and the module, instead of reading it as
        # colourless. (Every land of the deck is played through the run by
        # the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_verdant_tide: .*Probe Land"):
            one_game([FOREST] * 3, bottom=["Probe Land"], metadata=metadata)


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's mana cards are
    paid from one pool, so mana spent on one card does not pay for another,
    and a rock's or an untapped found Forest's mana joins that pool as it
    enters. Card texts: Sol Ring {1}, "{T}: Add {C}{C}."; Llanowar Elves {G},
    "{T}: Add {G}.", from the turn after it enters; Priest of Titania {1}{G}
    (the module's stand-in: two {G} from the turn after it enters); Nature's
    Lore {1}{G}, "Search your library for a Forest card, put that card onto
    the battlefield" (a Snow-Covered Forest enters untapped). The turn's
    mana is its highest point (stage 3)."""

    def test_a_forest_that_paid_for_sol_ring_does_not_pay_for_a_mana_creature(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Llanowar
        # Elves' {G}: points {G}, then {C}{C}: 2. Turn 2: the Forest and Sol
        # Ring (3, point 0); the Forest pays the Elves, which make nothing
        # that turn. Turn 3: the Forest, Sol Ring and the Elves, 4.
        stats = one_game([FOREST, "Sol Ring", "Llanowar Elves"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [2, 3, 4])

    def test_an_untapped_forest_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: Forest pays Llanowar Elves. Turn 2: the second Forest; the
        # two Forests and the Elves ({G}{G}{G}, point 0) pay Nature's Lore
        # ({1}{G}), which finds the library's Forest untapped; its {G} and the
        # {G} left pay Priest of Titania: highest point 3. Turn 3: three
        # Forests, the Elves and the Priest's two {G}, 6.
        stats = one_game([FOREST, FOREST, "Llanowar Elves", "Nature's Lore", "Priest of Titania"], bottom=[FOREST])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [1, 3, 6])


class EmptySearchTests(unittest.TestCase):
    """A ramp sorcery with no Forest left in the library is not cast. Card
    texts: Nature's Lore and Three Visits {1}{G}, a Forest card onto the
    battlefield; Cultivate {2}{G}, up to two basic lands, one onto the
    battlefield tapped, the other to the hand; Skyshroud Claim {3}{G}, up to
    two Forest cards onto the battlefield; Priest of Titania {1}{G} (two {G}
    from the next turn, the module's stand-in); Necklace of Girion {2}{G},
    "{T}: Add {G}." """

    def test_a_ramp_spell_with_no_forest_to_find_is_not_cast(self):
        # Each game turns up the sorcery and a mana card the module casts
        # after it on the turn whose Forests pay for one of the two; no draw
        # is a land. With no Forest in the library the other card is cast.
        # Lore or Visits: turn 2, the Priest: two Forests and {G}{G}, 4 on
        # turn 3. With one Forest it is cast: three Forests, 3 on turn 3.
        # Cultivate: turn 3, the Necklace: 4 on turns 4 and 5. With one
        # Forest: four Forests on turn 4 cast the Necklace, 5 on turn 5.
        # Skyshroud Claim: turn 4 draws the Necklace, cast with three of the
        # four {G}: 5 on turns 5 and 6. With one Forest: five Forests on turn
        # 5 cast the Necklace, 6 on turn 6.
        priest, necklace = "Priest of Titania", "Necklace of Girion"
        claim = [FOREST] * 4 + ["Skyshroud Claim"]
        cases = [
            ("Nature's Lore", [FOREST] * 2 + ["Nature's Lore", priest], [], [1, 2, 4], [1, 2, 3]),
            ("Three Visits", [FOREST] * 2 + ["Three Visits", priest], [], [1, 2, 4], [1, 2, 3]),
            ("Cultivate", [FOREST] * 3 + ["Cultivate", necklace], [], [1, 2, 3, 4, 4], [1, 2, 3, 4, 5]),
            ("Skyshroud Claim", claim, [FILLER] * 3 + [necklace], [1, 2, 3, 4, 5, 5], [1, 2, 3, 4, 5, 6]),
        ]
        for card, seven, draws, without, with_one in cases:
            for bottom, want in (([], without), ([FOREST], with_one)):
                with self.subTest(card=card, library=bottom):
                    stats = one_game(seven, draws=draws, bottom=bottom)
                    self.assertEqual([stats["mana_by_turn"][t][0] for t in range(1, len(want) + 1)], want)


# A card of the deck ({5}{G}{G}{G}) that is neither a land nor a mana card,
# and that no board of these games can cast.
COSTLY = "Craterhoof Behemoth"


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each mana card the module pays for,
    each the pool left plus the mana of what entered that turn (a rock, an
    untapped Forest a ramp spell found; a mana creature makes nothing the
    turn it enters). Total mana and {G} each take their own highest point;
    Eladamri, Korvecdal ({1}{G}{G}) and a spell in the hand count as castable
    when one point pays for them. Card texts: Snow-Covered Forest "{T}: Add
    {G}."; Necklace of Girion {2}{G}, "{T}: Add {G}."; Sol Ring {1}, "{T}:
    Add {C}{C}."; Nature's Lore {1}{G} (an untapped Forest from the library);
    Beast Within {2}{G}; Lightning Greaves {2}; Heroic Intervention {1}{G};
    Craterhoof Behemoth {5}{G}{G}{G}.

    The deck has no hand in which a rock cast that turn casts Eladamri: its
    one rock that nets mana, Sol Ring, is paid with a {G} unless a {C} is
    out, and a point 0 that leaves {G}{G} and one more after that payment
    already pays for him. Its test asserts the missing {G} instead."""

    def test_lands_that_pay_for_a_rock_do_not_count_beside_it(self):
        # The kept seven: three Forests, Necklace of Girion and three
        # Craterhoofs. Turn 3: {G}{G}{G} (point 0) pay the Necklace, which
        # adds {G}: highest point 3, not the four the board makes at the end
        # of the turn.
        stats = one_game([FOREST] * 3 + ["Necklace of Girion"], filler=COSTLY)
        self.assertEqual(figures(stats, 3), (3, 3, 1))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 4 (no land drop): three Forests and the Necklace, 4.
        stats = one_game([FOREST] * 3 + ["Necklace of Girion"], filler=COSTLY)
        self.assertEqual(figures(stats, 4), (4, 4, 1))

    def test_lands_that_pay_for_a_ramp_spell_do_not_also_cast_the_commander(self):
        # The kept seven: two Forests, Nature's Lore and four Craterhoofs; a
        # Forest at the library's bottom. Turn 2: {G}{G} (point 0) pay the
        # Lore; the Forest it finds adds {G}: no point pays Eladamri. Turn 3
        # (no land drop): three Forests pay him.
        stats = one_game([FOREST, FOREST, "Nature's Lore"], bottom=[FOREST], filler=COSTLY)
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((2, 2, 0), (3, 3, 1)))

    def test_sol_ring_cast_this_turn_raises_the_total_but_leaves_one_green(self):
        # The kept seven: two Forests and five Craterhoofs; turn 2 draws Sol
        # Ring. Turn 2: {G}{G} (point 0); one pays Sol Ring: {G}{C}{C}, 3,
        # one {G} short of Eladamri. {G} is read at its own highest point,
        # point 0: 2. Turn 3 (no land drop): {G}{G}{C}{C} pay him.
        stats = one_game([FOREST, FOREST], draws=[COSTLY, "Sol Ring"], filler=COSTLY)
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((3, 2, 0), (4, 2, 1)))

    def test_a_two_faced_card_is_legendary_by_its_front_face(self):
        # A made-up {G}{G} creature that transforms: a spell cast from the
        # hand has its front face's type line. The kept seven: a Forest,
        # Delighted Halfling ({G}, "{T}: Add {C}." or "one mana of any color.
        # Spend this mana only to cast a legendary spell"), the creature and
        # four Craterhoofs. Turn 1: the Halfling. Turn 2: the Forest's {G} and
        # the Halfling's, {G} for a legendary front face, else {C}. (Turn 1's
        # castable spell is the Halfling.)
        for type_line, second in (("Creature // Legendary Creature", 0), ("Legendary Creature // Creature", 1)):
            with self.subTest(type_line=type_line):
                metadata = {**METADATA, "Probe Creature": {"type_line": type_line, "layout": "transform",
                                                           "mana_cost": "{G}{G}", "cmc": 2}}
                stats = one_game([FOREST, "Delighted Halfling", "Probe Creature"], [COSTLY, COSTLY],
                                 metadata=metadata, filler=COSTLY)
                self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [1, second])


SHIRE, NYKTHOS, CITY = "The Shire", "Nykthos, Shrine to Nyx", "Three Tree City"
GARDEN, ELVEN, FABLED = "Disciple of Freyalise // Garden of Freyalise", "Elven Passage", "Fabled Passage"
ORAN_RIEF, PATH, ROGUES, LODGE = "Oran-Rief, the Vastwood", "Path of Ancestry", "Rogue's Passage", "Wirewood Lodge"
SOL_RING, NECKLACE = "Sol Ring", "Necklace of Girion"
LLANOWAR, MYSTIC, HALFLING = "Llanowar Elves", "Elvish Mystic", "Delighted Halfling"
PRIEST, ARCHDRUID, CUB = "Priest of Titania", "Elvish Archdruid", "Badgermole Cub"
TRIBE, DRUID, MARWYN = "Llanowar Tribe", "Circle of Dreams Druid", "Marwyn, the Nurturer"
LORE, VISITS, CULTIVATE, CLAIM = "Nature's Lore", "Three Visits", "Cultivate", "Skyshroud Claim"
DECK = json.loads((ROOT / "data" / "commanders" / "verdant-tide" / "deck.json").read_text())
BLANK = "Filler Card"   # no card of the game: never a land, a mana source, a castable spell or a creature
METADATA[BLANK] = {"type_line": "Sorcery"}


def dealt(hand, draws=(), bottom=()):
    """A deck in the order it is dealt from its end: ``hand`` padded with
    blanks, the draws of turns 1, 2, ... in order, blanks after them, and
    ``bottom``, from the bottom up, where a search finds it and no draw
    reaches it."""
    return [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def played(hand, draws=(), bottom=(), last=4):
    """The record of one game dealt so, as (mana, green) on turns 1 to
    ``last``, and the record itself."""
    order = dealt(hand, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        stats = sim.ENGINE.run_simulation(list(order), METADATA, 1)
    return [(stats["mana_by_turn"][t][0], stats["g_by_turn"][t][0]) for t in range(1, last + 1)], stats


def kept(hand, draws=(), bottom=(), last=1):
    """The same game itself after turns 1 to ``last``: the cards out, the
    cards in the hand and the turn's points are in no figure of the record."""
    order = dealt(hand, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.ENGINE.commander_mulligan(list(order), METADATA, {*order} & {*LandOrderTests.ORDER})
    for turn in range(1, last + 1):
        game.play_turn(turn)
    return game


def held(game):
    return sorted(card for card in game.hand if card != BLANK)


def points(game):
    """The mana of each point of the game's last turn, as ({G}, Delighted
    Halfling's {G}, {C}) counts."""
    green, colourless = mana_engine_lib.BIT["G"], mana_engine_lib.BIT["C"]
    halfling = green | mana_engine_lib.RESTRICTED
    return [tuple(point.pools[0].count(mana) for mana in (green, halfling, colourless)) for point in game.points]


def castable(hand, last, draws=(), bottom=()):
    """Whether a spell in the hand is payable on each of turns 1 to
    ``last``."""
    stats = played(hand, draws, bottom)[1]
    return [stats["castable_spell_by_turn"][t] for t in range(1, last + 1)]


def bottomed(seven):
    """A game kept on the paid mulligan with ``seven``, drawn from the last to
    the first: the mulligans taken, the card at the library's bottom, the
    number of cards left in the hand."""
    # The two sevens before it are blanks and hold the same 21 cards.
    first = [*seven, *[BLANK] * 14]
    deals = iter([first, first, [*[BLANK] * 14, *seven]])
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
        game = sim.ENGINE.commander_mulligan(list(first), METADATA, {*seven} & {*LandOrderTests.ORDER})
    return game.mulligan_attempt, game.library[0], len(game.hand)


class HalflingTests(unittest.TestCase):
    """Delighted Halfling {G}: "{T}: Add {C}." and "{T}: Add one mana of any
    color. Spend this mana only to cast a legendary spell, and that spell
    can't be countered." More of its games are in
    tests/test_mana_simulation_mana_cards.py."""

    def test_it_makes_its_mana_from_the_turn_after_and_counts_as_green(self):
        # T1: the Forest pays for it, and nothing is left. T2, no land: the
        # Forest and the Halfling, 2, both counted as {G}.
        self.assertEqual([points(kept([FOREST, HALFLING], last=turn)) for turn in (1, 2)],
                         [[(1, 0, 0), (0, 0, 0)], [(1, 1, 0)]])
        self.assertEqual(played([FOREST, HALFLING], last=2)[0], [(1, 1), (2, 2)])

    def test_generic_takes_it_right_after_colourless(self):
        # The Halfling off the first Forest. T3: two Forests, the Halfling and
        # Rogue's Passage; Nature's Lore {1}{G}, drawn, takes a Forest and the
        # {C}, and the Forest it finds adds {G}. T2, no Passage: it takes a
        # Forest and the Halfling's, not the other Forest.
        self.assertEqual(points(kept([FOREST, FOREST, ROGUES, HALFLING], [BLANK, BLANK, LORE], [FOREST], last=3)),
                         [(2, 1, 1), (2, 1, 0)])
        self.assertEqual(points(kept([FOREST, FOREST, HALFLING], [BLANK, LORE], [FOREST], last=2)),
                         [(2, 1, 0), (2, 0, 0)])

    def test_after_a_legendary_spell_it_is_still_for_legendary_spells_alone(self):
        # T1: the Forest pays Sol Ring. T2 (Wirewood Lodge): it pays the
        # Halfling. T3 (Rogue's Passage): {G}, the Halfling's and four {C}.
        # Marwyn {2}{G} takes the Forest's {G}, the Halfling's being the last a
        # {G} takes, and two {C}: the Halfling's and two {C} are left. They do
        # not pay Cultivate {2}{G}, with two Forests to find; they pay Necklace
        # of Girion {2}{G}, a legendary artifact, which adds {G}.
        board = [FOREST, ROGUES, LODGE, SOL_RING, HALFLING, MARWYN]
        cultivate = kept([*board, CULTIVATE], bottom=[FOREST] * 2, last=3)
        self.assertEqual((points(cultivate), held(cultivate)), ([(1, 1, 4), (0, 1, 2)], [CULTIVATE]))
        necklace = kept([*board, NECKLACE], last=3)
        self.assertEqual((points(necklace), held(necklace)), ([(1, 1, 4), (0, 1, 2), (1, 0, 0)], []))

    def test_the_games_the_correction_of_its_mana_was_shown_on(self):
        # Forest, the Halfling, Rogue's Passage: T1 the Halfling, T2 {G}, the
        # Halfling's and {C}. Leaf-Crowned Visionary {G}{G} is never payable
        # (T1's castable spell is the Halfling).
        # Elvish Archdruid {1}{G}{G} is not cast. Nature's Lore {1}{G}: with
        # Llanowar Elves drawn on T2, which take the Forest, not on T2; on T3
        # ({G}{G}, the Halfling's, {C}) it is. Ezuri, Renegade Leader
        # {1}{G}{G}, legendary, is payable on T2.
        board = [FOREST, HALFLING, ROGUES]
        self.assertEqual(castable([*board, "Leaf-Crowned Visionary"], 4), [1, 0, 0, 0])
        self.assertEqual(played([*board, ARCHDRUID])[0], [(1, 1), (3, 2), (3, 2), (3, 2)])
        self.assertEqual(held(kept([*board, ARCHDRUID], last=4)), [ARCHDRUID])
        self.assertEqual([held(kept([*board, LORE], [BLANK, LLANOWAR], [FOREST], last=turn)) for turn in (2, 3)],
                         [[LORE], []])
        self.assertEqual(played([*board, LORE], [BLANK, LLANOWAR], [FOREST])[0], [(1, 1), (3, 2), (4, 3), (5, 4)])
        self.assertEqual(castable([*board, "Ezuri, Renegade Leader"], 4), [1, 1, 1, 1])

    def test_its_green_is_for_a_legendary_spell_that_is_no_creature(self):
        # The Great Henge {7}{G}{G}, a legendary artifact, and Apex Altisaur
        # {7}{G}{G}, not legendary. T1 Forest and Sol Ring, T2 the Halfling;
        # three lands of {C}, then Rogue's Passage twice more (made up: the
        # deck has one). T6: the Forest's {G}, the Halfling's and seven {C}.
        # The Henge is payable then. The Henge's own reduction is not read.
        # (T1 and T2: the Ring and the Halfling.)
        for spell, sixth in (("The Great Henge", 1), ("Apex Altisaur", 0)):
            with self.subTest(spell=spell):
                hand, draws = [FOREST, SOL_RING, HALFLING, ROGUES, CITY, LODGE, spell], [ROGUES, ROGUES]
                self.assertEqual(castable(hand, 7, draws), [1, 1, 0, 0, 0, sixth, sixth])

    def test_it_pays_for_eladamri(self):
        # Eladamri, Korvecdal {1}{G}{G}, legendary: T2 off a Forest, the
        # Halfling and Rogue's Passage; off two lands of {C} beside it, with
        # no Forest, there is no {G} to cast it.
        self.assertEqual([played(hand)[1]["commander_castable_turn"]
                          for hand in ([FOREST, HALFLING, ROGUES], [ROGUES, HALFLING, CITY])], [[2], []])


class ManaCreatureTests(unittest.TestCase):
    """The nine creatures that make mana, from the turn after they are cast
    (their texts: tests/test_mana_simulation_mana_cards.py)."""

    def test_what_each_costs_and_makes(self):
        # Three Forests, the creature drawn on T3: the turn's first point, 3,
        # and what is left once it is paid for; then T4's first point, no land
        # drop: 3 and its mana. Priest of Titania and Elvish Archdruid make
        # {G}{G} (the module's stand-in, alone more than the card's one);
        # Badgermole Cub's {G} is its earthbent land's; Circle of Dreams Druid
        # counts itself; Marwyn's power is 1.
        for creature, left, after in ((LLANOWAR, 2, (4, 0, 0)), (MYSTIC, 2, (4, 0, 0)), (HALFLING, 2, (3, 1, 0)),
                                      (PRIEST, 1, (5, 0, 0)), (ARCHDRUID, 0, (5, 0, 0)), (CUB, 1, (4, 0, 0)),
                                      (TRIBE, 0, (6, 0, 0)), (DRUID, 0, (4, 0, 0)), (MARWYN, 0, (4, 0, 0))):
            with self.subTest(creature=creature):
                self.assertEqual([points(kept([FOREST] * 3, [BLANK, BLANK, creature], last=turn)) for turn in (3, 4)],
                                 [[(3, 0, 0), (left, 0, 0)], [after]])

    def test_which_symbols_each_asks_for(self):
        # As many lands as it costs mana: with as many Forests as it has {G},
        # the rest Rogue's Passage and Three Tree City, it is cast on that
        # turn; with one Forest fewer (none for one {G}), the creature drawn on
        # turn 1 (a paid mulligan bottoms one the hand cannot cast), it is in
        # the hand, that turn and the next.
        for creature, enough, short in (
                (LLANOWAR, [FOREST], [ROGUES]), (MYSTIC, [FOREST], [ROGUES]), (HALFLING, [FOREST], [ROGUES]),
                (CUB, [FOREST, ROGUES], [ROGUES, CITY]), (PRIEST, [FOREST, ROGUES], [ROGUES, CITY]),
                (ARCHDRUID, [FOREST, FOREST, ROGUES], [FOREST, ROGUES, CITY]),
                (TRIBE, [FOREST] * 3, [FOREST, FOREST, ROGUES]), (DRUID, [FOREST] * 3, [FOREST, FOREST, ROGUES]),
                (MARWYN, [FOREST, ROGUES, CITY], [ROGUES, CITY, LODGE])):
            with self.subTest(creature=creature):
                self.assertEqual(list(kept([*enough, creature], last=len(enough)).creatures), [creature])
                self.assertEqual([held(kept(short, [creature], last=turn)) for turn in (len(short), len(short) + 1)],
                                 [[creature], [creature]])

    def test_the_two_elf_lords_make_two_whatever_elves_are_out(self):
        # The stand-in, low beside many Elves. T1 the Elves, T2 (two Forests
        # and the Elves, 3) the Mystic and the Priest. T3: 2, 1, 1 and the
        # Priest's 2, 6 (the card: three Elves, 7). T1 the Elves, T2 the
        # Mystic, T3 (5) the Archdruid. T4: 3, 1, 1 and 2, 7 (the card: 8).
        self.assertEqual(points(kept([FOREST] * 2 + [LLANOWAR, MYSTIC, PRIEST], last=3)), [(6, 0, 0)])
        self.assertEqual(points(kept([FOREST] * 3 + [LLANOWAR, MYSTIC, ARCHDRUID], last=4)), [(7, 0, 0)])

    def test_the_tribe_makes_three_whatever_elves_are_out(self):
        # T1 the Elves. T2: two Forests and the Elves pay the Tribe {G}{G}{G}.
        # T3: three Forests, the Elves' one and the Tribe's three, 7.
        self.assertEqual(points(kept([FOREST] * 3 + [LLANOWAR, TRIBE], last=3)), [(7, 0, 0)])

    def test_the_druid_counts_the_mana_creatures_and_no_rock(self):
        # T1 Sol Ring; T2 the Elves; T3: three Forests, the Elves and {C}{C}:
        # {G}{G}{G} pay the Druid. T4: 3, 1 and one for each of the two
        # creatures, 6, beside {C}{C}: Sol Ring is none.
        game = [FOREST] * 3 + [SOL_RING, LLANOWAR, DRUID]
        self.assertEqual([points(kept(game, last=turn)) for turn in (3, 4)], [[(4, 0, 2), (1, 0, 2)], [(6, 0, 2)]])

    def test_the_druid_is_read_as_the_turn_starts(self):
        # A floor. T3 the Druid. T4: three Forests and the Druid's one, 4; the
        # Elves, drawn, take one: 3, though the Druid, unspent, would now
        # count two (the cards: 4, which pay Skyshroud Claim). T5: 3, 1 and 2.
        hand, draws = [FOREST] * 3 + [DRUID, CLAIM], [BLANK, BLANK, BLANK, LLANOWAR]
        fourth = kept(hand, draws, [FOREST], last=4)
        self.assertEqual((points(fourth), held(fourth)), ([(4, 0, 0), (3, 0, 0)], [CLAIM]))
        self.assertEqual(points(kept(hand, draws, last=5)), [(6, 0, 0)])

    def test_the_cub_adds_one_for_each_other_mana_creature_out(self):
        # T1 the Halfling. T2 (two Forests and it) the Cub: a Forest and the
        # Halfling's. T3: three Forests, the Halfling's, the Cub's land's one
        # and one, plain {G}, for the Halfling: 5 and 1; the Tribe takes
        # three. T4: 3, the Halfling's, the Tribe's three, and 1, 1 and 1: 9
        # and 1.
        hand = [FOREST] * 3 + [HALFLING, CUB, TRIBE]
        self.assertEqual([points(kept(hand, last=turn)) for turn in (2, 3, 4)],
                         [[(2, 1, 0), (1, 0, 0)], [(5, 1, 0), (2, 1, 0)], [(9, 1, 0)]])

    def test_the_cub_adds_nothing_for_a_rock(self):
        # T1 Sol Ring. T2: two Forests and {C}{C}, of which {C} and {G} pay
        # the Cub. T3, no land: 2, {C}{C} and the Cub's land's one.
        self.assertEqual([points(kept([FOREST] * 2 + [SOL_RING, CUB], last=turn)) for turn in (2, 3)],
                         [[(2, 0, 2), (1, 0, 1)], [(3, 0, 2)]])

    def test_marwyn_makes_one_whatever_elf_enters_after_her(self):
        # A floor: her counters are not tracked. T3 Marwyn, T4 the Elves,
        # drawn. T5, no land: 3, 1 and 1 (the card: her power is 2, so 6).
        self.assertEqual(points(kept([FOREST] * 3 + [MARWYN], [BLANK, BLANK, BLANK, LLANOWAR], last=5)), [(5, 0, 0)])


class RockTests(unittest.TestCase):
    """Sol Ring {1} "{T}: Add {C}{C}."; Necklace of Girion {2}{G} "{T}: Add
    {G}.": each makes its mana the turn it is cast."""

    def test_what_each_costs_and_makes(self):
        # Sol Ring off a Forest, and off a land of {C}. The Necklace off three
        # Forests on T3, T4 no land; off three lands of {C} never.
        self.assertEqual([points(kept([land, SOL_RING], last=turn)) for land in (FOREST, LODGE) for turn in (1, 2)],
                         [[(1, 0, 0), (0, 0, 2)], [(1, 0, 2)], [(0, 0, 1), (0, 0, 2)], [(0, 0, 3)]])
        self.assertEqual([points(kept([FOREST] * 3 + [NECKLACE], last=turn)) for turn in (2, 3, 4)],
                         [[(2, 0, 0)], [(3, 0, 0), (1, 0, 0)], [(4, 0, 0)]])
        self.assertEqual(held(kept([ROGUES, CITY, LODGE, NECKLACE], last=4)), [NECKLACE])


class CastOrderTests(unittest.TestCase):
    """The order a turn casts its mana cards in, each at most once, whatever
    the order of the hand."""

    def test_two_neighbours_of_the_order_and_mana_for_one(self):
        # Both in the hand from the start, in either order; one Forest a turn,
        # and on the turn named, the first that pays for either, they pay for
        # one. Three Forests at the library's bottom for the searches: the one
        # that the Lore or the Visits find pays for no second card of {1}{G}.
        for first, second, turn in ((SOL_RING, LLANOWAR, 1), (LLANOWAR, MYSTIC, 1), (MYSTIC, HALFLING, 1),
                                    (LORE, VISITS, 2), (VISITS, CUB, 2), (CUB, PRIEST, 2), (ARCHDRUID, TRIBE, 3),
                                    (TRIBE, DRUID, 3), (DRUID, MARWYN, 3), (MARWYN, CULTIVATE, 3)):
            for hand in ([first, second], [second, first]):
                with self.subTest(hand=hand):
                    game = kept([*hand, *[FOREST] * turn], bottom=[FOREST] * 3, last=turn)
                    self.assertEqual((first in game.hand, second in game.hand), (False, True))

    def test_two_neighbours_of_different_cost(self):
        # The cheaper one would be cast a turn earlier, so it is drawn on the
        # turn named, the other in the hand from the start. T2: the Halfling
        # {G} leaves one mana for the Lore's {1}{G}. T3: the Priest {1}{G}
        # leaves one for the Archdruid's {1}{G}{G}. T4: Cultivate {2}{G} leaves
        # one for the Claim's {3}{G}; and the Claim's two Forests make two for
        # the Necklace's {2}{G}.
        for first, second, turn, held_from_the_start, drawn in (
                (HALFLING, LORE, 2, LORE, HALFLING), (PRIEST, ARCHDRUID, 3, ARCHDRUID, PRIEST),
                (CULTIVATE, CLAIM, 4, CLAIM, CULTIVATE), (CLAIM, NECKLACE, 4, CLAIM, NECKLACE)):
            with self.subTest(first=first, second=second):
                game = kept([held_from_the_start, *[FOREST] * turn], [BLANK] * (turn - 1) + [drawn], [FOREST] * 3,
                            last=turn)
                self.assertEqual((first in game.hand, second in game.hand), (False, True))

    def test_a_turn_casts_all_four_searches(self):
        # Rogue's Passage five times (made up: the deck has one) and Sol Ring
        # on T1: {C} alone, so no search is cast; T6 The Shire, tapped. T7 a
        # Forest: {G}{G} and seven {C}. The Lore and the Visits {1}{G} each
        # put out a Forest that makes {G}; Cultivate {2}{G} one tapped and one
        # into the hand; the Claim {3}{G} two.
        hand = [SOL_RING, LORE, VISITS, CULTIVATE, CLAIM, ROGUES, ROGUES]
        game = kept(hand, [ROGUES, ROGUES, ROGUES, BLANK, BLANK, SHIRE, FOREST], [FOREST] * 6, last=7)
        self.assertEqual((points(game), held(game)),
                         ([(2, 0, 7), (2, 0, 6), (2, 0, 5), (1, 0, 3), (2, 0, 0)], [FOREST]))


class SearchTests(unittest.TestCase):
    """What the four searches find and where it goes (their texts and more of
    their games: EmptySearchTests, tests/test_mana_simulation_mana_cards.py)."""

    # What each costs: that many Forests, one a turn, cast it on that turn.
    TURN = {LORE: 2, VISITS: 2, CULTIVATE: 3, CLAIM: 4}

    def test_where_each_land_goes(self):
        # Three Forests in the library. The lands out, which of them are
        # tapped, the hand, and the Forests left in the library.
        for search, lands, tapped, hand, left in ((LORE, 3, set(), [], 2), (VISITS, 3, set(), [], 2),
                                                  (CULTIVATE, 4, {3}, [FOREST], 1), (CLAIM, 6, set(), [], 1)):
            with self.subTest(search=search):
                game = kept([FOREST] * self.TURN[search] + [search], bottom=[FOREST] * 3, last=self.TURN[search])
                self.assertEqual((list(game.lands), game.tapped, held(game), game.library.count(FOREST)),
                                 ([FOREST] * lands, tapped, hand, left))

    def test_no_other_land_of_the_deck_is_one_they_find(self):
        # Snow-Covered Forest is the deck's one land with a land type, and its
        # one basic. The library holds every other land: nothing is cast, on
        # that turn or the next.
        others = [ORAN_RIEF, PATH, SHIRE, LODGE, ROGUES, CITY, GARDEN, ELVEN, FABLED, NYKTHOS]
        for search, turn in self.TURN.items():
            with self.subTest(search=search):
                game = kept([FOREST] * turn + [search], bottom=others, last=turn + 1)
                self.assertEqual((held(game), len(game.lands)), ([search], turn))

    def test_the_forest_that_is_cultivates_land_drop(self):
        # T1 the Forest and Sol Ring; T2, no land in the hand: {G}{C}{C} pay
        # Cultivate. Two Forests left: one tapped, the other the turn's land
        # drop, untapped. One left: tapped, and no land drop. Neither is a
        # land drop that entered tapped.
        for left, lands in ((2, 3), (1, 2)):
            with self.subTest(left=left):
                game = kept([FOREST, SOL_RING, CULTIVATE], bottom=[FOREST] * left, last=2)
                self.assertEqual((len(game.lands), game.tapped, held(game)), (lands, {1}, []))
                self.assertEqual(played([FOREST, SOL_RING, CULTIVATE], bottom=[FOREST] * left)[1]["tapped_land_turns"],
                                 {1: 0, 2: 0})


class LandTests(unittest.TestCase):
    """What each land makes and how it enters, the kept readings among them."""

    def test_each_land_alone(self):
        # Turns 1 and 2, (mana, green), and the turns whose land drop entered
        # tapped. The Shire is read as always tapped; Nykthos as one {G}; the
        # Garden's 3 life as paid. The two Passages: the next tests.
        untapped, green, colourless = {1: 0, 2: 0}, [(1, 1)] * 2, [(1, 0)] * 2
        tapped = {1: 1, 2: 0}
        for land, mana, drops in (
                (FOREST, green, untapped), (NYKTHOS, green, untapped), (GARDEN, green, untapped),
                (CITY, colourless, untapped),
                (ROGUES, colourless, untapped), (LODGE, colourless, untapped), (SHIRE, [(0, 0), (1, 1)], tapped),
                (ORAN_RIEF, [(0, 0), (1, 1)], tapped), (PATH, [(0, 0), (1, 1)], tapped)):
            with self.subTest(land=land):
                # Beside it Necklace of Girion, which keeps the hand and which
                # these turns cannot pay for.
                figures, stats = played([land, NECKLACE], last=2)
                self.assertEqual((figures, stats["tapped_land_turns"]), (mana, drops))

    def test_the_shire_is_tapped_beside_a_legendary_creature(self):
        # A floor. T3 Marwyn, legendary. T4 The Shire, drawn: 3 and her one,
        # 4 (the card: untapped, 5). T5: 5.
        self.assertEqual([points(kept([FOREST] * 3 + [MARWYN], [BLANK] * 3 + [SHIRE], last=turn)) for turn in (4, 5)],
                         [[(4, 0, 0)], [(5, 0, 0)]])

    def test_the_two_passages_find_a_forest(self):
        # T1, no Elf: the Forest is out in the Passage's place, tapped, and
        # gone from the library; T2 its {G}. With none in the library no land.
        for passage in (ELVEN, FABLED):
            with self.subTest(passage=passage):
                first, second = (kept([passage, NECKLACE], bottom=[FOREST, FOREST], last=turn) for turn in (1, 2))
                self.assertEqual((first.lands, first.tapped, points(first), first.library.count(FOREST)),
                                 ([FOREST], {0}, [(0, 0, 0)], 1))
                self.assertEqual((second.lands, points(second)), ([FOREST], [(1, 0, 0)]))
                self.assertEqual(kept([passage, NECKLACE], last=1).lands, [])

    def test_elven_passage_untaps_the_forest_for_an_elf(self):
        # "you may behold an Elf. If you do, untap that land." (Behold: choose
        # one you control or reveal one from the hand.) An Elf card in the
        # hand, Disciple of Freyalise's front one of them; an Elf out, cast on
        # T1; Birds of Paradise in the hand are none. Fabled Passage asks for
        # four lands.
        hands = (([LLANOWAR], False), ([GARDEN], False), (["Eladamri, Korvecdal"], False),
                 (["Birds of Paradise"], True), ([], True))
        for hand, tapped in hands:
            with self.subTest(hand=hand):
                game = kept([ELVEN, NECKLACE, *hand], bottom=[FOREST])
                self.assertEqual((game.lands, game.tapped), ([FOREST], {0} if tapped else set()))
        self.assertEqual(kept([FABLED, NECKLACE, LLANOWAR], bottom=[FOREST]).tapped, {0})
        beside = kept([FOREST, LLANOWAR], [BLANK, ELVEN], [FOREST], last=2)
        self.assertEqual((beside.lands, beside.tapped, held(beside)), ([FOREST, FOREST], set(), []))

    def test_fabled_passage_untaps_the_fourth_land(self):
        for lands, tapped in ((2, {2}), (3, set())):
            with self.subTest(lands=lands):
                game = kept([FOREST] * lands + [NECKLACE], [BLANK] * lands + [FABLED], [FOREST], last=lands + 1)
                self.assertEqual((game.lands, game.tapped), ([FOREST] * (lands + 1), tapped))

    def test_no_second_ability_is_read(self):
        # On a board where each would make more. T1 Llanowar Elves; T2 (3)
        # Elvish Mystic and Priest of Titania; T3 (three Forests, 1, 1 and the
        # Priest's 2: 7) Llanowar Tribe. T4 the land, drawn: 3, 1, 1, 2 and the
        # Tribe's three, 10, and the land's one, 11. The cards beside those
        # ten: Wirewood Lodge "{G}, {T}: Untap target Elf", the Tribe tapped
        # twice, 12; Three Tree City "{2}, {T}", {G} for each of four Elves,
        # 12; Nykthos "{2}, {T}", {G} for each {G} in the four Elves' costs
        # ({G}, {G}, {1}{G}, {G}{G}{G}), six, 14.
        hand = [FOREST] * 3 + [LLANOWAR, MYSTIC, PRIEST, TRIBE]
        for land, want in ((LODGE, (10, 0, 1)), (CITY, (10, 0, 1)), (NYKTHOS, (11, 0, 0))):
            with self.subTest(land=land):
                game = kept(hand, [BLANK] * 3 + [land], last=4)
                self.assertEqual((list(game.creatures), points(game)), ([LLANOWAR, MYSTIC, PRIEST, TRIBE], [want]))

    def test_the_garden_in_the_hand_is_a_castable_spell(self):
        # Disciple of Freyalise {3}{G}{G}{G}: six Forests, T6, pay it. It is
        # played as the Garden on T7. Whiptongue Hydra {5}{G} in its place
        # counts on T7 too.
        self.assertEqual([castable([FOREST] * 5 + [card], 7, [FOREST]) for card in (GARDEN, "Whiptongue Hydra")],
                         [[0, 0, 0, 0, 0, 1, 0], [0, 0, 0, 0, 0, 1, 1]])


class LandOrderTests(unittest.TestCase):
    """The land drop's order, written lowest first: a fetch land with nothing
    to find; a land that enters tapped before one that does not; a land of {C}
    before one of {G}, Garden of Freyalise the first of these; a tie goes to
    the later name."""

    ORDER = [ELVEN, FABLED, ORAN_RIEF, PATH, SHIRE, ROGUES, CITY, LODGE, GARDEN, NYKTHOS, FOREST]

    def test_a_land_drop_takes_the_higher_of_two_lands(self):
        # Off the played game's hand: the record does not say which of two
        # lands of the same mana was played.
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for hand in ([lower, higher], [higher, lower]):
                with self.subTest(hand=hand):
                    self.assertEqual(held(kept(hand)), [lower])
        # The third drop, after two Forests, drawn on T1 and T2: the Garden's
        # {G} is no longer missing, and the lands of {C} go before it.
        third = [ELVEN, FABLED, ORAN_RIEF, PATH, SHIRE, GARDEN, ROGUES, CITY, LODGE, NYKTHOS]
        for lower, higher in zip(third, third[1:]):
            with self.subTest(third=(lower, higher)):
                self.assertEqual(held(kept([lower, higher], [FOREST, FOREST], last=3)), [lower])

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Either of the two held six times. The land drop's order, but the
        # Garden goes after every other land.
        order = [*(land for land in self.ORDER if land != GARDEN), GARDEN]
        for lower, higher in zip(order, order[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    self.assertEqual(bottomed(seven), (2, lower, 6))

    def test_the_order_names_every_land_of_the_deck(self):
        # No game shows a land left out: the tests above would compare it with
        # nothing. Growing Rites of Itlimoc, which transforms into a land, is
        # cast as its front.
        lands = {entry["name"] for entry in DECK["decklist"] if "Land" in METADATA[entry["name"]]["type_line"]}
        self.assertEqual(sorted(self.ORDER), sorted(lands - {"Growing Rites of Itlimoc"}))


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, the two
    rocks and five of the nine mana creatures. The first mulligan is free, the
    second bottoms one card."""

    def test_which_cards_keep_a_hand_with_one_land(self):
        # The same seven is dealt each time. A Forest does not cast a card of
        # {2} or more.
        for card, taken in ((SOL_RING, 0), (NECKLACE, 2), (LLANOWAR, 0), (MYSTIC, 0), (HALFLING, 0), (PRIEST, 2),
                            (ARCHDRUID, 2), (GARDEN, 0), (ELVEN, 0), (ROGUES, 0),
                            (CUB, 2), (TRIBE, 2), (DRUID, 2), (MARWYN, 2),
                            (LORE, 2), (VISITS, 2), (CULTIVATE, 2), (CLAIM, 2), ("Growing Rites of Itlimoc", 2)):
            with self.subTest(card=card):
                self.assertEqual(dict(played([FOREST, card])[1]["mulligan_attempts"]), {taken: 1})

    def test_a_source_the_hand_cannot_cast_does_not_count(self):
        # Two creatures or two rocks and no land; Llanowar Elves beside a land
        # that makes {C}.
        for hand in ([PRIEST, ARCHDRUID], [SOL_RING, NECKLACE], [ROGUES, LLANOWAR]):
            with self.subTest(hand=hand):
                self.assertEqual(dict(played(hand)[1]["mulligan_attempts"]), {2: 1})

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        for lands, taken in ((2, 0), (5, 0), (6, 2), (7, 2)):
            with self.subTest(lands=lands):
                self.assertEqual(dict(played([FOREST] * lands)[1]["mulligan_attempts"]), {taken: 1})

    def test_what_a_paid_mulligan_bottoms(self):
        # Two sevens of blanks are mulliganed; the third is kept and bottoms
        # one card, read off the kept game's library: of five lands or more a
        # land, whatever else the hand holds; of fewer the dearest card that is
        # no source (Craterhoof Behemoth {5}{G}{G}{G}), the first drawn among
        # equals (a seven is drawn from its last card), and with none the
        # dearest source that is no land.
        for seven, bottom in (([FOREST] * 3 + [LLANOWAR, SOL_RING, MARWYN, COSTLY], COSTLY),
                              ([FOREST] * 3 + [LLANOWAR, SOL_RING, MARWYN, CUB], MARWYN),
                              ([FOREST] * 3 + [LLANOWAR, ARCHDRUID, TRIBE, DRUID], DRUID),
                              ([FOREST] * 3 + [LLANOWAR, ARCHDRUID, DRUID, TRIBE], TRIBE),
                              ([FOREST] * 4 + [LLANOWAR, NECKLACE, LORE], LORE),
                              ([FOREST] * 6 + [CUB], FOREST), ([FOREST] * 5 + [CUB, COSTLY], FOREST),
                              ([FOREST] * 4 + [CUB, SOL_RING, LLANOWAR], CUB),
                              ([FOREST] * 4 + [ARCHDRUID, PRIEST, LLANOWAR], ARCHDRUID),
                              ([FOREST] * 4 + [HALFLING, PRIEST, SOL_RING], PRIEST),
                              ([FOREST] * 4 + [NECKLACE, ARCHDRUID, MYSTIC], ARCHDRUID),
                              ([FOREST] * 4 + [ARCHDRUID, NECKLACE, MYSTIC], NECKLACE),
                              ([FOREST] * 5 + [LLANOWAR, SOL_RING], FOREST),
                              ([FOREST] * 3 + [LODGE, SHIRE, ARCHDRUID, NECKLACE], SHIRE)):
            with self.subTest(seven=seven):
                self.assertEqual(bottomed(seven), (2, bottom, 6))


class CommanderTests(unittest.TestCase):
    """Eladamri, Korvecdal {1}{G}{G}, read as payable or not and never
    cast."""

    def test_the_first_turn_that_pays_for_him(self):
        # Two {G} and a third mana. T2 with Llanowar Elves, or Sol Ring, from
        # T1. One Forest beside lands of {C}: never.
        for hand, first in (([FOREST] * 3, [3]), ([FOREST, FOREST, LODGE], [3]), ([FOREST, FOREST, LLANOWAR], [2]),
                            ([FOREST, FOREST, SOL_RING], [2]), ([FOREST, FOREST], []),
                            ([FOREST, ROGUES, CITY, LODGE], [])):
            with self.subTest(hand=hand):
                self.assertEqual(played(hand)[1]["commander_castable_turn"], first)

    def test_he_takes_no_mana(self):
        # Three Forests pay for him from T3 on: 3 mana each turn, all of it
        # left at T3's one point.
        figures, stats = played([FOREST] * 3, last=5)
        self.assertEqual(([mana for mana, _ in figures], [stats["commander_by_turn"][turn] for turn in range(1, 6)]),
                         ([1, 2, 3, 3, 3], [0, 0, 1, 1, 1]))
        self.assertEqual(points(kept([FOREST] * 3, last=3)), [(3, 0, 0)])


class CastableTests(unittest.TestCase):
    """"A spell castable": a card in the hand payable at a point of the turn,
    by the printed cost of its front half, {X} as 0. No land counts but the
    spell // land card."""

    def test_which_cards_in_the_hand_count(self):
        # One Forest a turn, four turns, and a Forest at the library's bottom.
        # A mana card is cast, and gone, on the first turn that pays for it.
        # The Garden's spell half costs {3}{G}{G}{G}.
        for turn, cards in ((1, (SOL_RING, LLANOWAR, MYSTIC, HALFLING)), (2, (PRIEST, CUB, LORE, VISITS)),
                            (3, (NECKLACE, ARCHDRUID, TRIBE, DRUID, MARWYN, CULTIVATE)), (4, (CLAIM,)),
                            (None, (ROGUES, GARDEN))):
            for card in cards:
                with self.subTest(card=card):
                    self.assertEqual(castable([FOREST] * 4 + [card], 4, bottom=[FOREST]),
                                     [int(each == turn) for each in (1, 2, 3, 4)])
        # Heritage Druid {G} and Dionus {3}{G}, whose mana is not played, are
        # spells. Emeritus of Abundance {2}{G} // Regrowth {1}{G}: the front
        # half's cost. Finale of Devastation and Nature's Rhythm {X}{G}{G}: X
        # is 0 (reads high). Champions of the Perfect {3}{G} "behold an Elf and
        # exile it": no Elf is asked for (high). Sapling Nursery {6}{G}{G}:
        # affinity for Forests is not read (low: {2}{G}{G} on T4).
        for card, want in (("Haywire Mite", [1, 1, 1, 1]), ("Heritage Druid", [1, 1, 1, 1]),
                           ("Leaf-Crowned Visionary", [0, 1, 1, 1]), ("Finale of Devastation", [0, 1, 1, 1]),
                           ("Nature's Rhythm", [0, 1, 1, 1]), ("Emeritus of Abundance // Regrowth", [0, 0, 1, 1]),
                           ("Growing Rites of Itlimoc", [0, 0, 1, 1]), ("Champions of the Perfect", [0, 0, 0, 1]),
                           ("Dionus, Elvish Archdruid", [0, 0, 0, 1]), ("Sapling Nursery", [0, 0, 0, 0])):
            with self.subTest(card=card):
                self.assertEqual(castable([FOREST] * 4 + [card], 4), want)


class TopCardTests(unittest.TestCase):
    """The figure creature_on_top_by_turn: the games in which a creature card
    is on top of the library at the end of the turn (Eladamri: "You may cast
    creature spells from the top of your library."). The top card is the next
    turn's draw."""

    def top(self, hand, draws, last):
        stats = played(hand, draws)[1]
        return [stats["creature_on_top_by_turn"][t] for t in range(1, last + 1)]

    def test_it_is_read_at_the_end_of_each_turn(self):
        # After the draw: T1 reads T2's card, and so on. T10 reads the
        # eleventh. A Forest and Rogue's Passage never pay for Eladamri: the
        # figure does not ask whether he could be out.
        draws = [COSTLY, COSTLY, BLANK, COSTLY, COSTLY, BLANK, BLANK, COSTLY, BLANK, BLANK, COSTLY]
        self.assertEqual(self.top([FOREST, ROGUES], draws, 10), [1, 0, 1, 1, 0, 0, 1, 0, 0, 1])

    def test_which_cards_are_creatures(self):
        # By the type line of the front: Disciple of Freyalise, though the
        # module plays it as a land; an artifact creature; an enchantment
        # creature; a creature // sorcery card. Not a creature: a land, a
        # sorcery, a planeswalker, an artifact, Growing Rites of Itlimoc.
        for card, want in ((LLANOWAR, 1), (GARDEN, 1), ("Haywire Mite", 1), ("Springheart Nantuko", 1),
                           ("Emeritus of Abundance // Regrowth", 1), (FOREST, 0), (LORE, 0), ("Vivien Reid", 0),
                           (SOL_RING, 0), ("Growing Rites of Itlimoc", 0)):
            with self.subTest(card=card):
                self.assertEqual(self.top([FOREST, ROGUES], [BLANK, card], 1), [want])

    def test_an_empty_library_has_no_top_card(self):
        # Ten cards: seven in the hand, three draws. T1 and T2 a creature on
        # top; T3 draws the last card.
        order = [COSTLY, COSTLY, BLANK, *[BLANK] * 5, FOREST, FOREST]
        with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
            stats = sim.ENGINE.run_simulation(list(order), METADATA, 1)
        self.assertEqual([stats["creature_on_top_by_turn"][t] for t in range(1, 11)], [1, 1, 0, 0, 0, 0, 0, 0, 0, 0])

    def test_it_is_read_after_the_turns_searches(self):
        # T2: the library's one Forest is its top card. With no search it is
        # still there; Nature's Lore takes it, and the creature below it is on
        # top (the library is not shuffled). T3 draws the creature, or the
        # Forest, and reads the card below.
        draws = [BLANK, BLANK, FOREST, COSTLY]
        self.assertEqual([self.top(hand, draws, 3) for hand in ([FOREST, FOREST], [FOREST, FOREST, LORE])],
                         [[0, 0, 1], [0, 1, 0]])


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: 25 Snow-Covered Forests,
        # nine other lands and Disciple of Freyalise, played as its land; two
        # rocks; 62 other cards, the nine mana creatures among them. A swap that
        # moves these counts updates them by hand. No run shows them all: the
        # console prints the numbers, not which cards are the rocks.
        cards = sim.ENGINE.build_decklist(DECK)
        kinds = sim.ENGINE.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), cards.count(FOREST), {kind: len(names) for kind, names in kinds.items()},
                          sorted(kinds["rocks"])),
                         (99, 25, {"lands": 35, "rocks": 2, "spells": 62}, [NECKLACE, SOL_RING]))


if __name__ == "__main__":
    unittest.main()
