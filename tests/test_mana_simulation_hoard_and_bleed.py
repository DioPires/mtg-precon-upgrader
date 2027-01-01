"""scripts/mana_simulation_hoard_and_bleed.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-21) and, for the cards this module reads as stand-ins, off its stated
readings (its docstring):
- Reflecting Pool: "{T}: Add one mana of any type that a land you control
  could produce." By the card's rulings (inventory of the mana-table fix,
  Scryfall rulings 2025-07-25) a tapped land counts, costs are ignored, and
  the Pool makes nothing with no other land; rocks are not lands.
- Bojuka Bog: "This land enters tapped." and "{T}: Add {B}."
- Smoldering Marsh: "This land enters tapped unless you control two or more
  basic lands." Turbulent Crater: "This land enters tapped unless your
  opponents control eight or more lands." (the module's stated reading,
  DEC-929: from the fourth land drop). Bloodstained Mire: "Search your library
  for a Swamp or Mountain card, put it onto the battlefield" (not tapped: the
  land enters by its own rule).
- Sol Ring {1}, "{T}: Add {C}{C}."; Arcane Signet {2}, one mana of the
  commander's colour identity (black or red); Lotus Petal {0}, one mana of
  any colour, credited on the turn it is cast only (the module's docstring).
- Smaug, Wicked Worm costs {3}{B}{R}. Mycosynth Lattice ({6}) is the filler:
  never a land and never cast here.
- Talisman of Indulgence {2}: "{T}: Add {C}." and "{T}: Add {B} or {R}."
  (the module counts it as {B} or {R}). Swamp adds {B}, Mountain {R}.
- Spire of Industry: "{T}: Add {C}." and "{T}, Pay 1 life: Add one mana of
  any color. Activate only if you control an artifact." Lotus Petal: "{T},
  Sacrifice this artifact: Add one mana of any color." Phyrexian Reclamation
  costs {B}: never cast here, read by "a spell castable".

The spendable-mana reading (owner-approved plan, decisions 2 and 3,
2026-11-30): the pool is looked at after the land drop and after each card
paid for; the turn's total and each colour are the highest over those
points, and Smaug and "a spell castable" count when payable at one of them.
The module pays a generic cost with {C} first, then {B}, then {R}, then
mana of either colour; with Shadowblood Ridge or The Mycosynth Gardens out
every way to pay stays open.
"""

import copy
import importlib
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_hoard_and_bleed")
import mana_engine_lib
from tests.test_mana_simulation_mana_cards import left_pays
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Mycosynth Lattice"
POOL = "Reflecting Pool"
DECK = json.loads((ROOT / "data" / "commanders" / "hoard-and-bleed" / "deck.json").read_text())
BLANK = "Filler Card"   # no card of the game: never a land, a mana source or a castable spell
METADATA[BLANK] = {"type_line": "Sorcery"}
SPIRE, RIDGE, GARDENS = "Spire of Industry", "Shadowblood Ridge", "The Mycosynth Gardens"
HALLS, MARKET, FAULT = "Dragon-Cursed Halls", "High Market", "Volatile Fault"
VAULT, WHISPERS, FURNACE = "Treasure Vault", "Vault of Whispers", "Great Furnace"
BOG, MINES, FELL, MALAKIR = "Bojuka Bog", "Mines of Moria", "Fell the Profane", "Malakir Rebirth"
CRYPT, MARSH, CRATER = "Blood Crypt", "Smoldering Marsh", "Turbulent Crater"
MIRE, VISTA, PASSAGE = "Bloodstained Mire", "Prismatic Vista", "Fabled Passage"
PETAL, SOL_RING, SIGNET, TALISMAN, STONE = ("Lotus Petal", "Sol Ring", "Arcane Signet", "Talisman of Indulgence",
                                            "Fellwar Stone")


def dealt(hand, draws=(), bottom=()):
    """A deck in the order it is dealt from its end: ``hand`` padded with
    blanks, the draws of turns 1, 2, ... in order, blanks after them, and
    ``bottom``, from the bottom up, where a fetch land finds it and no draw
    reaches it."""
    return [*bottom, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def played(hand, draws=(), bottom=(), last=4):
    """The record of one game dealt so, as (mana, black, red) on turns 1 to
    ``last``, and the record itself."""
    order = dealt(hand, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        stats = sim.ENGINE.run_simulation(list(order), METADATA, 1)
    return [tuple(stats[key][t][0] for key in ("mana_by_turn", "b_by_turn", "r_by_turn"))
            for t in range(1, last + 1)], stats


def kept(hand, draws=(), bottom=(), last=1):
    """The same game itself after turns 1 to ``last``: the cards out, the
    cards in the hand and the turn's points are in no figure of the record."""
    order = dealt(hand, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.ENGINE.commander_mulligan(list(order), METADATA, {*order} & {*LandOrderTests.ORDER})
    for turn in range(1, last + 1):
        game.play_turn(turn)
    return game


def points(game):
    """The most mana of each point of the game's last turn, as ({B}, {R}, {C},
    {B} or {R}) counts, the abilities that take a mana used where they add to
    it; where there is more than one such mana, the set of them."""
    bit = mana_engine_lib.BIT
    found = []
    for point in game.points:
        ways = [*game.cards.manas(point.pools)]
        most = {tuple(way.count(mana) for mana in (bit["B"], bit["R"], bit["C"], bit["B"] | bit["R"]))
                for way in ways if len(way) == max(map(len, ways))}
        found.append(most if len(most) > 1 else most.pop())
    return found


def castable(hand, last, draws=()):
    """Whether a spell in the hand is payable on each of turns 1 to
    ``last``."""
    stats = played(hand, draws)[1]
    return [stats["castable_spell_by_turn"][t] for t in range(1, last + 1)]


def bottomed(seven):
    """A game kept on the paid mulligan with ``seven``, drawn from the last to
    the first: the mulligans taken, the card at the library's bottom, the
    number of cards left in the hand."""
    rest = [BLANK] * 14
    deals = iter([rest + [BLANK] * 7, rest + [BLANK] * 7, rest + list(seven)])
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
        game = sim.ENGINE.commander_mulligan(rest + list(seven), METADATA, {*seven} & {*LandOrderTests.ORDER})
    return game.mulligan_attempt, game.library[0], len(game.hand)


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end (turn 1 draws
    ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


def by_turn(stats, key, turns):
    return [stats[key][t] for t in turns]


class ReflectingPoolTests(unittest.TestCase):
    def test_the_pool_reads_the_other_lands_tapped_ones_included(self):
        # The kept seven: Reflecting Pool, Bojuka Bog and five fillers. Turn
        # 1: the Bog, tapped (the Pool, the only land, would make nothing).
        # Turn 2: the Pool makes {B}, the one type the Bog could produce, and
        # so does the Bog: two black, no red; turn 3 the same.
        stats = pinned_game([POOL, "Bojuka Bog"] + [FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "b_by_turn", (1, 2, 3)),
             by_turn(stats, "r_by_turn", (1, 2, 3)), stats["tapped_land_turns"]),
            ([[0], [2], [2]], [[0], [2], [2]], [[0], [0], [0]], {1: 1, 2: 0}))

    def test_beside_a_swamp_the_pool_makes_black_only(self):
        # The kept seven: Reflecting Pool, Swamp and five fillers. Turn 1:
        # Swamp (a Pool with no other land would make nothing), one black.
        # Turn 2: the Pool makes {B}, the one type the Swamp could produce:
        # two black, no red.
        stats = pinned_game([POOL, "Swamp"] + [FILLER] * 5)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
             by_turn(stats, "r_by_turn", (1, 2))),
            ([[1], [2]], [[1], [2]], [[0], [0]]))

    def test_a_rock_is_not_a_land_the_pool_copies(self):
        # The kept seven: Reflecting Pool, Lotus Petal, Sol Ring, Arcane
        # Signet and three fillers; no land is drawn. Turn 1: the Pool, which
        # makes nothing with no other land (0); Lotus Petal ({0}) adds one
        # mana of either colour (1, black possible); it pays Sol Ring ({1}),
        # which adds {C}{C} (2, no black); they pay Arcane Signet ({2}),
        # which adds one of either colour (1). Highest: 2 mana, 1 black.
        # Turn 2: Sol Ring and Signet, 3, one of them black. Smaug's
        # {3}{B}{R} is never payable.
        stats = pinned_game([POOL, "Lotus Petal", "Sol Ring", "Arcane Signet"] + [FILLER] * 3)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
             stats["commander_castable_turn"]),
            ([[2], [3]], [[1], [1]], []))

    def test_the_pool_reads_the_types_a_land_could_produce_not_what_it_is_counted_as(self):
        # The Mycosynth Gardens: "{T}: Add {C}." and "{1}, {T}: Add one mana
        # of any color.": it could produce every colour (costs ignored), so the
        # Pool beside it makes {B} or {R}, its own or, paying for it, the
        # Gardens' one. Treasure Vault ("{T}: Add {C}.") could produce {C}
        # only: the Pool makes {C}. Turn 2, both lands out untapped: (mana,
        # black, red).
        gardens = pinned_game([POOL, "The Mycosynth Gardens"] + [FILLER] * 5)
        vault = pinned_game([POOL, "Treasure Vault"] + [FILLER] * 5)
        self.assertEqual(
            ((gardens["mana_by_turn"][2], gardens["b_by_turn"][2], gardens["r_by_turn"][2]),
             (vault["mana_by_turn"][2], vault["b_by_turn"][2], vault["r_by_turn"][2])),
            (([2], [1], [1]), ([2], [0], [0])))


class FetchedLandEntryTests(unittest.TestCase):
    def test_a_fetched_smoldering_marsh_enters_by_its_own_rule(self):
        # (A) The kept seven: Bloodstained Mire and six fillers; the
        # library's one Swamp or Mountain card is Smoldering Marsh. Turn 1:
        # the Mire finds the Marsh, which enters tapped (no basic land out):
        # no mana, a tapped land drop. Turn 2 draws High Market; both, 2.
        # (B) The kept seven: Swamp, Mountain and five fillers; turn 3 draws
        # the Mire. Swamp, then Mountain, then the Mire finds the Marsh, which
        # enters untapped (two basic lands out): 3 on turn 3.
        first = pinned_game(["Bloodstained Mire"] + [FILLER] * 6,
                            ["Smoldering Marsh"] + [FILLER] * 10 + [MARKET, FILLER])
        second = pinned_game(["Swamp", "Mountain"] + [FILLER] * 5,
                             ["Smoldering Marsh"] + [FILLER] * 9 + ["Bloodstained Mire", FILLER, FILLER])
        self.assertEqual(
            (by_turn(first, "mana_by_turn", (1, 2)), first["tapped_land_turns"],
             by_turn(second, "mana_by_turn", (1, 2, 3))),
            ([[0], [2]], {1: 1, 2: 0}, [[1], [2], [3]]))

    def test_a_fetched_turbulent_crater_enters_by_its_own_rule(self):
        # (A) The kept seven: Bloodstained Mire and six fillers; the
        # library's one Swamp or Mountain card is Turbulent Crater. Turn 1:
        # the Mire finds the Crater, which enters tapped (first land drop):
        # no mana, a tapped land drop. Turn 2 draws High Market; 2. (B) The kept seven:
        # Swamp, Mountain, Mountain and four fillers; turn 4 draws the Mire.
        # Swamp, Mountain, Mountain, then the Mire finds the Crater as the
        # fourth land drop: untapped, 4 on turn 4.
        first = pinned_game(["Bloodstained Mire"] + [FILLER] * 6,
                            ["Turbulent Crater"] + [FILLER] * 10 + [MARKET, FILLER])
        second = pinned_game(["Swamp", "Mountain", "Mountain"] + [FILLER] * 4,
                             ["Turbulent Crater"] + [FILLER] * 8 + ["Bloodstained Mire"] + [FILLER] * 3)
        self.assertEqual(
            (by_turn(first, "mana_by_turn", (1, 2)), first["tapped_land_turns"],
             by_turn(second, "mana_by_turn", (1, 2, 3, 4))),
            ([[0], [2]], {1: 1, 2: 0}, [[1], [2], [3], [4]]))


FOUR_LANDS = ["Swamp", "Mountain", "Swamp", "Mountain"] + [FILLER] * 3


def turn_four_draws(card):
    """The library under FOUR_LANDS: turn 4 draws ``card``, every other draw
    is a filler."""
    return [FILLER] * 8 + [card] + [FILLER] * 3


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points (this file's docstring;
    ``ManaEngine.play``)."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_smaug_that_turn(self):
        # FOUR_LANDS: Swamp, Mountain, Swamp, Mountain on turns 1-4; turn 4
        # draws Arcane Signet. Turn 4: four lands (4), two of them pay the
        # Signet, which adds one (3): Smaug's {3}{B}{R} is payable at neither
        # point. Turn 5 (no land): four lands and the Signet, 5, Smaug payable:
        # the Signet's mana counts from the following turn.
        stats = pinned_game(FOUR_LANDS, turn_four_draws("Arcane Signet"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (4, 5)), stats["commander_castable_turn"]),
                         ([[4], [5]], [5]))

    def test_sol_ring_cast_off_one_land_casts_smaug_that_turn(self):
        # FOUR_LANDS; turn 4 draws Sol Ring. Turn 4: four lands (4); a
        # Swamp pays Sol Ring, which adds {C}{C}: {B}, {R}{R}, {C}{C} (5)
        # pay Smaug's {3}{B}{R} that turn. Turn 5: four lands and Sol Ring, 6.
        stats = pinned_game(FOUR_LANDS, turn_four_draws("Sol Ring"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (4, 5)), stats["commander_castable_turn"]),
                         ([[5], [6]], [4]))

    def test_lotus_petal_counts_on_the_turn_it_is_used(self):
        # FOUR_LANDS; turn 4 draws Lotus Petal ({0}). Turn 4: four lands
        # (4), then the Petal's one mana of either colour (5): Smaug is
        # payable. Turn 5: the Petal is gone, 4.
        stats = pinned_game(FOUR_LANDS, turn_four_draws("Lotus Petal"))
        self.assertEqual((by_turn(stats, "mana_by_turn", (4, 5)), stats["commander_castable_turn"]),
                         ([[5], [4]], [4]))

    def test_a_sacrificed_lotus_petal_is_no_artifact_for_spire_of_industry_later(self):
        # The kept seven: Spire of Industry, Mountain, Lotus Petal, Phyrexian
        # Reclamation and three fillers. Turn 1: the Mountain (with no artifact
        # out the Spire makes no colour), and the Petal ({0}), sacrificed for
        # one mana of either colour: {R} and {B} or {R} (2, 1 black), the
        # Reclamation payable. Turn 2: the Spire, "{T}, Pay 1 life: Add one
        # mana of any color. Activate only if you control an artifact.": the
        # Petal is gone, so {C} and {R} (2, no black), the Reclamation payable
        # at no point.
        stats = pinned_game(["Spire of Industry", "Mountain", "Lotus Petal", "Phyrexian Reclamation"]
                            + [FILLER] * 3)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
                          by_turn(stats, "castable_spell_by_turn", (1, 2))),
                         ([[2], [2]], [[1], [0]], [1, 0]))

    def test_an_artifact_land_turns_on_spire_of_industry(self):
        # As above with Great Furnace (Artifact Land, "{T}: Add {R}.") for the
        # Mountain. Turn 1 as above (2, 1 black, the Reclamation payable). Turn
        # 2: the Furnace is an artifact, so the Spire makes one mana of any
        # colour: Spire's {B} and the Furnace's {R} (2, 1 black), Phyrexian
        # Reclamation ({B}) payable.
        stats = pinned_game(["Spire of Industry", "Great Furnace", "Lotus Petal", "Phyrexian Reclamation"]
                            + [FILLER] * 3)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
                          by_turn(stats, "castable_spell_by_turn", (1, 2))),
                         ([[2], [2]], [[1], [1]], [1, 1]))

    def test_each_colour_is_read_at_its_own_highest_point(self):
        # The kept seven: Swamp, Swamp, Talisman of Indulgence and four
        # fillers. Turn 1: Swamp (1 mana, 1 black, no red); the Talisman's
        # {2} is not payable. Turn 2: two Swamps ({B}{B}: 2 black, no red)
        # pay the Talisman, which adds {B} or {R} (1, 1 black, 1 red): 2
        # mana, 2 black, 1 red, at different points. Turn 3: two Swamps and
        # the Talisman: 3, 3 black, 1 red.
        stats = pinned_game(["Swamp", "Swamp", "Talisman of Indulgence"] + [FILLER] * 4)
        self.assertEqual(
            (by_turn(stats, "mana_by_turn", (1, 2, 3)), by_turn(stats, "b_by_turn", (1, 2, 3)),
             by_turn(stats, "r_by_turn", (1, 2, 3))),
            ([[1], [2], [3]], [[1], [2], [3]], [[0], [1], [1]]))

    def test_smaug_is_payable_at_one_point_never_from_colours_of_two(self):
        # The kept seven: five Swamps and two fillers; turn 5 draws Talisman
        # of Indulgence. Turn 5: five Swamps (5 mana, no red), two of them
        # pay the Talisman ({B}{B}{B} and {B} or {R}: 4 mana, 1 red). The
        # turn's highest figures (5 mana, 5 black, 1 red) would pay Smaug's
        # {3}{B}{R}; neither point does. Turn 6 (no land): five Swamps and
        # the Talisman, 6 with red: payable.
        stats = pinned_game(["Swamp"] * 5 + [FILLER] * 2, [FILLER] * 7 + ["Talisman of Indulgence"] + [FILLER] * 4)
        self.assertEqual(
            ((stats["mana_by_turn"][5], stats["b_by_turn"][5], stats["r_by_turn"][5]),
             stats["commander_castable_turn"]),
            (([5], [5], [1]), [6]))


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_a_colourless_land_still_reads_colourless(self):
        # High Market and Treasure Vault: "{T}: Add {C}.", each untapped.
        # Both in the kept seven: turns 1 and 2 make 1 and 2, neither colour.
        stats = pinned_game(["High Market", "Treasure Vault"] + [FILLER] * 5)
        self.assertEqual((by_turn(stats, "mana_by_turn", (1, 2)), by_turn(stats, "b_by_turn", (1, 2)),
                          by_turn(stats, "r_by_turn", (1, 2))),
                         ([[1], [2]], [[0], [0]], [[0], [0]]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        with self.assertRaisesRegex(ValueError, r"mana_simulation_hoard_and_bleed: Made-up Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Made-up Land"] + [FILLER] * 13, metadata=metadata)

    def test_a_fetchland_goes_as_the_land_it_finds_by_its_own_name(self):
        # The kept seven: Prismatic Vista, a basic land and five fillers; the
        # library's one basic land is the other ("a basic land card, put it
        # onto the battlefield", untapped). Turn 1: the Vista after a Swamp and
        # before a Mountain, by name. Turn 2: one of each colour.
        for basic, found, black, red in (("Swamp", "Mountain", [[1], [1]], [[0], [1]]),
                                         ("Mountain", "Swamp", [[1], [1]], [[0], [1]])):
            with self.subTest(basic=basic):
                stats = pinned_game(["Prismatic Vista", basic] + [FILLER] * 5, [found] + [FILLER] * 12)
                self.assertEqual((by_turn(stats, "b_by_turn", (1, 2)), by_turn(stats, "r_by_turn", (1, 2))),
                                 (black, red))


class RockCastTests(unittest.TestCase):
    """A turn casts, after its land drop, each once and from what the ones
    before it leave: Lotus Petal {0}, Sol Ring {1}, Arcane Signet {2},
    Talisman of Indulgence {2}, Fellwar Stone {2} ("{T}: Add one mana of any
    color that a land an opponent controls could produce.": {B} or {R} here).
    With neither Shadowblood Ridge nor The Mycosynth Gardens out, generic takes
    {C}, then {B}, then {R}, then mana of either colour."""

    ROCKS = [SIGNET, STONE, PETAL, SOL_RING, TALISMAN]

    def test_every_rock_the_deck_runs_is_cast(self):
        # Three Swamps, the rock drawn on T3. The turn's points: the three
        # Swamps, then what is left once the rock is paid for plus its mana.
        # The point after a rock is in no figure of the record where the first
        # is higher, and it is what each rock's cost and mana come down to.
        # The Petal is used up: of the rocks it alone is not out.
        expected = {SIGNET: (1, 0, 0, 1), TALISMAN: (1, 0, 0, 1), STONE: (1, 0, 0, 1), PETAL: (3, 0, 0, 1),
                    SOL_RING: (2, 0, 2, 0)}
        names = {card["name"] for card in DECK["decklist"]}
        self.assertEqual((sorted(names & set(sim.ENGINE.rock_defs)), sorted(expected)),
                         (self.ROCKS,) * 2)
        for rock, then in expected.items():
            with self.subTest(rock=rock):
                game = kept(["Swamp"] * 3, [BLANK, BLANK, rock], last=3)
                self.assertEqual((rock in game.hand, list(game.rocks), points(game)),
                                 (False, [] if rock == PETAL else [rock], [(3, 0, 0, 0), then]))

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # As many Swamps as the rock costs: cast on the turn of the last one,
        # its mana beside theirs on the next (no land then). One Swamp fewer,
        # the rock drawn on T1 (a paid mulligan bottoms a rock the hand cannot
        # cast): never cast, in the hand on T4.
        for rock, cost, after in ((SOL_RING, 1, (3, 1, 0)), (SIGNET, 2, (3, 3, 1)), (TALISMAN, 2, (3, 3, 1)),
                                  (STONE, 2, (3, 3, 1))):
            with self.subTest(rock=rock, swamps=cost):
                self.assertEqual(played(["Swamp"] * cost + [rock])[0][cost], after)
            with self.subTest(rock=rock, swamps=cost - 1):
                game = kept(["Swamp"] * (cost - 1), [rock], last=4)
                self.assertEqual((list(game.rocks), rock in game.hand), ([], True))

    def test_two_neighbours_of_the_order_and_mana_for_one(self):
        # No land: the Petal's one pays Sol Ring, {C}{C}; T2 the Ring's two.
        # (Sol Ring first: not payable, nor ever after.) One Swamp: it pays
        # Sol Ring, whose {C}{C} pay the Signet: T1 a red mana. (The Signet
        # first: it waits for T2.)
        for first, second, lands, want in ((PETAL, SOL_RING, [], [(2, 1, 1), (2, 0, 0)]),
                                           (SOL_RING, SIGNET, ["Swamp"], [(2, 1, 1), (4, 2, 1)])):
            for hand in ([first, second], [second, first]):
                with self.subTest(hand=hand):
                    self.assertEqual(played(lands + hand, last=2)[0], want)
        # Two Swamps, T2: they pay one of the two rocks of {2}, whose one mana
        # does not pay the other. The rocks make the same mana, so no figure
        # of the record says which was cast: the cards out do.
        for first, second in ((SIGNET, TALISMAN), (TALISMAN, STONE)):
            for hand in ([first, second], [second, first]):
                with self.subTest(hand=hand):
                    game = kept(["Swamp"] * 2 + hand, last=2)
                    self.assertEqual((list(game.rocks), second in game.hand), ([first], True))

    def test_the_points_of_a_turn_that_casts_four_rocks(self):
        # T1: the Swamp {B}; the Petal, beside it; Sol Ring {1} takes the {B}:
        # {C}{C} and the Petal's; the Signet {2} takes the {C}{C}: two of
        # either; the Talisman {2} takes both and makes one; the Stone {2}
        # waits. The turn's highest: 3 mana, 2 of them black, 2 red. T2, no
        # land: {B}, {C}{C} and two of either, 5, which pay Smaug's {3}{B}{R};
        # the Stone takes the {C}{C}: {B} and three of either.
        for hand in ([PETAL, SOL_RING, SIGNET, TALISMAN, STONE], [STONE, TALISMAN, SIGNET, SOL_RING, PETAL]):
            with self.subTest(hand=hand):
                self.assertEqual([points(kept(["Swamp", *hand], last=turn)) for turn in (1, 2)],
                                 [[(1, 0, 0, 0), (1, 0, 0, 1), (0, 0, 2, 1), (0, 0, 0, 2), (0, 0, 0, 1)],
                                  [(1, 0, 2, 2), (1, 0, 0, 3)]])
                figures, stats = played(["Swamp", *hand], last=3)
                self.assertEqual((figures, stats["commander_castable_turn"]), ([(3, 2, 2), (5, 4, 3), (6, 4, 3)], [2]))

    def test_what_a_rock_takes_beside_the_ridge_or_the_spire(self):
        # Swamp, Shadowblood Ridge, Mountain (played in that order: the Ridge
        # makes no mana alone and both colours beside a land), the Signet
        # drawn on T3. The {B} or the {R} pays the Ridge's {1}: {R}{B}{R} or
        # {B}{B}{R}. The Signet's {2} takes any two: a {B} or an {R} is
        # left, beside the Signet's one of either; or it takes the two basic
        # lands' and the Signet's mana pays the Ridge, {B}{R}. Spire of
        # Industry in the Ridge's place, played last, makes {C} with no artifact
        # out: {2} takes it first, then the {B}. The
        # Swamp, Treasure Vault (by name before the Spire, {C} each) and, T3,
        # the Spire, whose colours the Vault opens: one of either, {B} and {C};
        # {2} takes the {C} and the {B}.
        for lands, want in (([RIDGE, "Swamp", "Mountain"], [{(1, 2, 0, 0), (2, 1, 0, 0)},
                                                            {(1, 0, 0, 1), (0, 1, 0, 1), (1, 1, 0, 0)}]),
                            ([SPIRE, "Swamp", "Mountain"], [(1, 1, 1, 0), (0, 1, 0, 1)]),
                            ([SPIRE, "Swamp", VAULT], [(1, 0, 1, 1), (0, 0, 0, 2)])):
            with self.subTest(lands=lands):
                self.assertEqual(points(kept(lands, [BLANK, BLANK, SIGNET], last=3)), want)

    def test_what_a_rock_leaves_beside_the_ridge_pays_for_bloodghast(self):
        # The same three lands and the Signet: the Mountain pays the Ridge,
        # {B}{R} beside the Swamp's {B}; the Signet takes {B}{R}, and the {B}
        # left and its own one of either are Bloodghast's {B}{B}. For {R}{R} it
        # takes {B}{B}. Two mana are left, no third.
        probe = {**METADATA, "Red": {"type_line": "Sorcery", "mana_cost": "{R}{R}"},
                 "Three": {"type_line": "Sorcery", "mana_cost": "{B}{B}{R}"}}
        self.assertEqual([left_pays(sim, spell, 3, [RIDGE, "Swamp", "Mountain"], [BLANK, BLANK, SIGNET], metadata=probe)
                          for spell in ("Bloodghast", "Red", "Three")], [True, True, False])


class LotusPetalTests(unittest.TestCase):
    """Lotus Petal {0}, "{T}, Sacrifice this artifact: Add one mana of any
    color.": used on the turn it is drawn, never held (kept: reads low)."""

    def test_it_is_used_on_the_turn_it_is_drawn(self):
        # T1 a Swamp (1), T2 the Petal beside it (2, one of them of either
        # colour), T3 the Swamp alone.
        self.assertEqual(played(["Swamp"], [BLANK, PETAL], last=3)[0], [(1, 1, 0), (2, 2, 1), (1, 1, 0)])

    def test_its_mana_pays_for_a_spell_with_the_lands(self):
        # Mayhem Devil {1}{B}{R}: T2 two Swamps and the Petal, drawn, pay it,
        # the {R} by the Petal. T3: two Swamps do not.
        self.assertEqual(castable(["Swamp", "Swamp", "Mayhem Devil"], 3, [BLANK, PETAL]), [0, 1, 0])


class SpireOfIndustryTests(unittest.TestCase):
    """"{T}: Add {C}." and "{T}, Pay 1 life: Add one mana of any color.
    Activate only if you control an artifact." Read once a turn, as its cards
    begin to be cast: one mana of {B} or {R} while an artifact land or a rock
    is out, {C} otherwise. The land drop places it by what it would make."""

    def test_which_lands_are_an_artifact_for_it(self):
        # The deck's lands with Artifact in the type line are the three below.
        # T1 the Spire, {C}. T2 the other land beside it: the three artifact
        # lands open its colours, the turn they enter; the other lands do not
        # (the Tower's one is of either colour, the Spire's still {C}; the Bog,
        # tapped, makes nothing that turn).
        self.assertEqual({entry["name"] for entry in DECK["decklist"]
                          if {"Artifact", "Land"} <= set(METADATA[entry["name"]]["type_line"].split())},
                         {FURNACE, WHISPERS, VAULT})
        for land, second in ((FURNACE, (2, 1, 2)), (WHISPERS, (2, 2, 1)), (VAULT, (2, 1, 1)),
                             (MARKET, (2, 0, 0)), ("Mountain", (2, 0, 1)), ("Command Tower", (2, 1, 1)),
                             (BOG, (1, 0, 0))):
            with self.subTest(beside=land):
                self.assertEqual(played([SPIRE], [BLANK, land], last=2)[0], [(1, 0, 0), second])
        # Oni-Cult Anvil {B}{R}: payable beside the Furnace, not the Mountain.
        self.assertEqual([castable([SPIRE, land, "Oni-Cult Anvil"], 2) for land in (FURNACE, "Mountain")],
                         [[0, 1], [0, 0]])

    def test_every_rock_that_stays_is_an_artifact_for_it_from_the_turn_after(self):
        # T1 the Spire, {C}. T2 High Market, {C}{C}, which pay the rock drawn:
        # its one of either colour. T3, no land: the Spire's, the Market's and
        # the rock's: 3, 2 of them of either colour.
        for rock in (SIGNET, TALISMAN, STONE):
            with self.subTest(rock=rock):
                self.assertEqual(played([SPIRE, MARKET], [BLANK, rock], last=3)[0], [(1, 0, 0), (2, 1, 1), (3, 2, 2)])
        # T1 the Market, T2 the Spire, drawn: {C} each. T3, no land: of the two
        # {C} the first, the Market's, pays for Sol Ring, drawn, and the Spire
        # is left unspent beside a rock that is out: still {C}, so with
        # {C}{C} 3, no colour (the card: one of them any colour). T4, no land:
        # 4, the Spire's of either colour.
        self.assertEqual(played([MARKET], [BLANK, SPIRE, SOL_RING])[0],
                         [(1, 0, 0), (2, 0, 0), (3, 0, 0), (4, 1, 1)])
        # Sol Ring off the Spire's own {C} on T1: no black that turn, and one
        # on T2. The Petal in its place pays for Phyrexian Reclamation {B} on
        # T1 and opens nothing on T2.
        self.assertEqual((played([SPIRE, SOL_RING], last=2)[0],
                          castable([SPIRE, PETAL, "Phyrexian Reclamation"], 3)),
                         ([(2, 0, 0), (3, 1, 1)], [1, 0, 0]))

    def test_a_spell_in_the_hand_that_is_an_artifact_is_none_for_it(self):
        # Skullclamp {1}, an artifact the game never casts: payable off the
        # Spire's {C} each turn, and the Spire stays {C}.
        figures, stats = played([SPIRE, "Skullclamp", MARKET], last=2)
        self.assertEqual((figures, stats["castable_spell_by_turn"][2]), ([(1, 0, 0), (2, 0, 0)], 1))

    def test_it_goes_down_by_what_it_would_make(self):
        # T1, no artifact out: {C}, after the Mountain and before High Market,
        # by name.
        for other, want in (("Mountain", [(1, 0, 1), (2, 0, 1)]), ("Mount Doom", [(1, 1, 1), (2, 1, 1)])):
            for hand in ([SPIRE, other], [other, SPIRE]):
                with self.subTest(hand=hand):
                    self.assertEqual(played(hand, last=2)[0], want)
        self.assertEqual(kept([SPIRE, MARKET]).lands, [SPIRE])
        # T2 beside the Great Furnace, an artifact: {B} or {R}, before the
        # Swamp drawn.
        self.assertEqual(played([SPIRE, FURNACE], [BLANK, "Swamp"], last=2)[0], [(1, 0, 1), (2, 1, 2)])


class ShadowbloodRidgeTests(unittest.TestCase):
    """"{1}, {T}: Add {B}{R}.": nothing without another card's mana, {C} too, to
    pay the {1}. The land drop places it by what it would make."""

    def test_alone_it_makes_nothing(self):
        # Nor do two of them (made up: the deck has one). The Swamp drawn on T3
        # pays the one, {B}{R}, and the {B} or the {R} of that the other: {R}
        # and {B}{R}, or {B} and {B}{R}.
        self.assertEqual(played([RIDGE], last=2)[0], [(0, 0, 0)] * 2)
        self.assertEqual(played([RIDGE, RIDGE], [BLANK, BLANK, "Swamp"], last=3)[0], [(0, 0, 0), (0, 0, 0), (3, 2, 2)])

    def test_what_pays_for_it(self):
        # T1 the Ridge, nothing. T2 the other land, whose mana becomes {B}{R}:
        # of one colour; of {C} alone; Reflecting Pool, which copies the Ridge's
        # own colours; the Bog, tapped, on T2 nothing and on T3 a black mana.
        for land, want in (("Swamp", [(2, 1, 1)] * 2), ("Mountain", [(2, 1, 1)] * 2), (MARKET, [(2, 1, 1)] * 2),
                           (GARDENS, [(2, 1, 1)] * 2), (POOL, [(2, 1, 1)] * 2), (BOG, [(0, 0, 0), (2, 1, 1)])):
            with self.subTest(beside=land):
                self.assertEqual(played([RIDGE], [BLANK, land], last=3)[0], [(0, 0, 0), *want])

    def test_a_rock_pays_for_it_the_turn_it_is_cast(self):
        # T1 the Ridge, nothing; Lotus Petal's one of any colour pays it,
        # {B}{R}, or Sol Ring. The Ring is paid by the Petal, and a {C} of it
        # pays the Ridge: {C}{B}{R}; or by the Ridge's {B} or {R}: the other
        # and {C}{C}. T2, no Petal: {C}{B}{R}.
        self.assertEqual([points(kept([RIDGE, PETAL, SOL_RING], last=turn)) for turn in (1, 2)],
                         [[(0, 0, 0, 0), (1, 1, 0, 0), {(1, 1, 1, 0), (0, 1, 2, 0), (1, 0, 2, 0)}],
                          [(1, 1, 1, 0)]])
        self.assertEqual(played([RIDGE, PETAL, SOL_RING], last=2)[0], [(3, 1, 1), (3, 1, 1)])

    def test_it_makes_one_of_each_colour(self):
        # Beside a Swamp it does not pay Bloodghast {B}{B} on T2: {B} in, {B}{R}
        # out. Beside High Market it pays Oni-Cult Anvil {B}{R}: {C} in.
        self.assertEqual([castable([RIDGE, "Swamp", "Bloodghast"], 2), castable([RIDGE, MARKET, "Oni-Cult Anvil"], 2)],
                         [[0, 0], [0, 1]])

    def test_it_goes_down_by_what_it_would_make(self):
        # T1 alone, nothing: after the Swamp and after the Spire's {C}.
        for other, want in (("Swamp", [(1, 1, 0), (2, 1, 1)]), (SPIRE, [(1, 0, 0), (2, 1, 1)])):
            for hand in ([RIDGE, other], [other, RIDGE]):
                with self.subTest(hand=hand):
                    self.assertEqual(played(hand, last=2)[0], want)
        # T2 beside the Swamp: {B} and {R}, before the Mountain drawn, which
        # brings the {R} alone.
        self.assertEqual(kept([RIDGE, "Swamp"], [BLANK, "Mountain"], last=2).lands, ["Swamp", RIDGE])


class CouldProduceTests(unittest.TestCase):
    """Reflecting Pool beside a land that makes less than it could."""

    def test_the_pool_copies_what_the_unlit_spire_and_the_unpaid_ridge_could_make(self):
        # Costs and conditions are ignored (CR 106.7). T1 the Spire, {C}, T2
        # the Pool: {C} and one of either. T1 the Ridge, T2 the Bog, tapped,
        # T3 the Pool, drawn: the Bog's {B} pays the Ridge, {B}{R}, beside the
        # Pool's one of either.
        self.assertEqual(played([SPIRE], [BLANK, POOL], last=2)[0], [(1, 0, 0), (2, 1, 1)])
        self.assertEqual(played([RIDGE], [BLANK, BOG, POOL], last=3)[0], [(0, 0, 0), (0, 0, 0), (3, 2, 2)])


class MycosynthGardensTests(unittest.TestCase):
    """"{T}: Add {C}.", "{1}, {T}: Add one mana of any color." and "{X}, {T}:
    This land becomes a copy of target nontoken artifact you control with mana
    value X.", which is not read (reads low). Reflecting Pool beside it copies
    any colour (ReflectingPoolTests)."""

    def test_it_turns_a_mana_into_one_of_any_colour(self):
        # T1 a Mountain (a land of one colour goes first), T2 the Gardens: {R}
        # and {C}, 2, or the {R} becomes a {B}, 1. Fatal Push {B} is payable
        # from T2 on, and beside High Market {C} from T2 on too; no {B} and {R}
        # both, Oni-Cult Anvil.
        for hand in (["Mountain", GARDENS], [GARDENS, "Mountain"]):
            with self.subTest(hand=hand):
                self.assertEqual(played(hand, last=2)[0], [(1, 0, 1), (2, 1, 1)])
        for beside, spell, want in (("Mountain", "Fatal Push", [0, 1, 1]), (MARKET, "Fatal Push", [0, 1, 1]),
                                    ("Mountain", "Oni-Cult Anvil", [0, 0, 0])):
            with self.subTest(beside=beside, spell=spell):
                self.assertEqual(castable([beside, GARDENS, spell], 3), want)

    def test_a_land_that_makes_a_colour_for_nothing_goes_first(self):
        # T1 the Swamp. T2 the Mountain, drawn: {B}{R}, Oni-Cult Anvil. (The
        # Gardens there: the Swamp's {B} pays for the {R}, one mana.) T3 the
        # Gardens, the only land left.
        hand, draws = ["Swamp", GARDENS], [BLANK, "Mountain"]
        self.assertEqual(kept(hand, draws, last=3).lands, ["Swamp", "Mountain", GARDENS])
        self.assertEqual(castable([*hand, "Oni-Cult Anvil"], 2, draws), [0, 1])


class FetchLandTests(unittest.TestCase):
    """Bloodstained Mire "Search your library for a Swamp or Mountain card":
    Swamp, Mountain, Blood Crypt, Smoldering Marsh or Turbulent Crater.
    Prismatic Vista "for a basic land card"; Fabled Passage the same, "put it
    onto the battlefield tapped ... Then if you control four or more lands,
    untap that land." Each is the land drop of the turn it is drawn. It finds a
    land that enters untapped; of those the one of the most colours that no
    land out makes; of those one that costs no life (the Crypt costs 2); then
    the most colours and the later name. ``bottom``: the library from the
    bottom up, read both ways. (mana, black, red) of the fetch land's turn."""

    def found(self, fetch, hand, bottom):
        """The fetch land is drawn on the turn after the lands in ``hand`` are
        out."""
        turn = len(hand) + 1
        found = {played(hand, [BLANK] * len(hand) + [fetch], library, last=turn)[0][-1]
                 for library in (bottom, bottom[::-1])}
        self.assertEqual(len(found), 1)
        return found.pop()

    def test_the_mire_finds_the_crypt_where_it_brings_a_colour_more(self):
        # No land out, or the Market's {C}: the Crypt brings two colours. A
        # Swamp or a Mountain out: the basic of the other colour, free.
        for hand, want in (([], (1, 1, 1)), ([MARKET], (2, 1, 1)), (["Swamp"], (2, 1, 1)),
                           (["Swamp", "Swamp"], (3, 2, 1)), (["Mountain", "Mountain"], (3, 1, 2))):
            with self.subTest(out=hand):
                self.assertEqual(self.found(MIRE, hand, ["Mountain", "Swamp", CRYPT]), want)

    def test_untapped_first_then_free_then_the_most_colours_then_the_name(self):
        # No colour missing: the Swamp, the later name, and never the Crypt.
        # Two basic lands out: the Marsh, untapped, of two colours; the Crater
        # enters tapped until the fourth land drop, and then goes before the
        # Marsh by name.
        both = ["Swamp", "Mountain"]
        for hand, bottom, want in ((["Swamp", "Swamp", "Mountain"], [CRYPT, "Swamp", "Mountain"], (4, 3, 1)),
                                   (["Mountain", "Mountain", "Swamp"], [CRYPT, "Mountain", "Swamp"], (4, 2, 2)),
                                   (both, [CRATER, MARSH, "Mountain", "Swamp"], (3, 2, 2)),
                                   (both, [CRATER, "Mountain", "Swamp"], (3, 2, 1)),
                                   ([], [CRATER, MARSH, "Mountain"], (1, 0, 1)),
                                   ([*both, MARKET], [CRATER, "Swamp"], (4, 2, 2))):
            with self.subTest(out=hand, bottom=bottom):
                self.assertEqual(self.found(MIRE, hand, bottom), want)
        self.assertEqual(kept([*both, MARKET], [BLANK] * 3 + [MIRE], [CRATER, MARSH], 4).lands[-1], CRATER)

    def test_the_vista_and_the_passage_find_a_basic_land_by_the_same_order(self):
        # Three Swamps out: the Mountain. No colour missing: the Swamp. The
        # Crater, untapped as the fourth land, is no basic land.
        for fetch in (VISTA, PASSAGE):
            for hand, bottom, want in ((["Swamp"] * 3, ["Swamp", "Mountain"], (4, 3, 1)),
                                       (["Swamp", "Mountain", MARKET], ["Mountain", "Swamp"], (4, 2, 1)),
                                       (["Swamp", "Mountain", MARKET], [CRATER, "Mountain"], (4, 1, 2))):
                with self.subTest(fetch=fetch, out=hand, bottom=bottom):
                    self.assertEqual(self.found(fetch, hand, bottom), want)

    def test_which_lands_count_for_a_colour(self):
        # The land alone, then beside a Swamp, and what the Vista finds on the
        # turn after. A land that makes black alone leaves red missing both
        # times: a Mountain. With one that makes red, black too or not, black
        # or nothing is missing: a Swamp, the later name. One that makes
        # neither: a Swamp, then a Mountain; the Spire has no artifact here.
        # The Ridge makes neither alone, and both beside the Swamp, which pays
        # for it; the Gardens' colour counts for none (placed_as_colourless).
        black, red, neither = ["Mountain"] * 2, ["Swamp"] * 2, ["Swamp", "Mountain"]
        for land, want in ((BOG, black), (MALAKIR, black), (FELL, black), (WHISPERS, black), (FURNACE, red),
                           (MINES, red), ("Command Tower", red), (RIDGE, red),
                           (GARDENS, neither), (MARKET, neither), (SPIRE, neither)):
            for bottom in (["Swamp", "Mountain"], ["Mountain", "Swamp"]):
                with self.subTest(land=land, bottom=bottom):
                    self.assertEqual([kept(hand, [BLANK] * len(hand) + [VISTA], bottom, last=len(hand) + 1).lands[-1]
                                      for hand in ([land], ["Swamp", land])], want)

    def test_the_pool_and_a_rock_move_no_find(self):
        # Swamp, Mountain, the Pool: both colours are out, so neither basic
        # land brings one, and the later name goes first: a Swamp. With the
        # Signet in the Pool's place, cast on T2, the same on T3.
        self.assertEqual(self.found(VISTA, ["Swamp", POOL, "Mountain"], ["Mountain", "Swamp"]), (4, 3, 2))
        self.assertEqual(played(["Swamp", "Mountain", SIGNET], [BLANK, BLANK, VISTA], ["Mountain", "Swamp"])[0][2],
                         (4, 3, 2))

    def test_with_nothing_to_find_it_is_the_turns_land_drop_and_puts_none_out(self):
        # T1 the fetch land: no mana, no tapped land drop; T2 the Market,
        # drawn. The Vista and the Passage find no Crypt. A Swamp in the hand
        # goes before it. Then, made up, a second Mire: the first takes the one
        # Swamp.
        for fetch, bottom in ((MIRE, []), (VISTA, [CRYPT, MARSH]), (PASSAGE, [CRYPT, MARSH])):
            with self.subTest(fetch=fetch):
                figures, stats = played([fetch], [BLANK, MARKET], bottom, last=2)
                self.assertEqual((figures, stats["tapped_land_turns"]), ([(0, 0, 0), (1, 0, 0)], {1: 0, 2: 0}))
                self.assertEqual(played([fetch, "Swamp"], bottom=bottom, last=2)[0], [(1, 1, 0)] * 2)
        self.assertEqual(played([MIRE, MIRE], bottom=["Swamp"], last=2)[0], [(1, 1, 0)] * 2)

    def test_the_passages_basic_untaps_as_the_fourth_land(self):
        # Of n lands out, the Passage's the last: n - 1 mana, and n with four.
        # The Vista's is untapped.
        for fetch, want in ((PASSAGE, [0, 1, 2, 4]), (VISTA, [1, 2, 3, 4])):
            with self.subTest(fetch=fetch):
                self.assertEqual([self.found(fetch, ["Swamp"] * n, ["Mountain"])[0] for n in range(4)], want)


class SpellLandTests(unittest.TestCase):
    """Fell the Profane {2}{B}{B} // Fell Mire and Malakir Rebirth {B} //
    Malakir Mire: their games as a land drop, a mulligan's source and a
    castable spell are in tests/test_mana_simulation_mana_cards.py; their place
    among the lands is in LandOrderTests."""

    def test_each_goes_after_a_real_land_that_does_the_same(self):
        # T1 the Vista finds a Mountain: before Fell Mire, one colour each. T2
        # Fell Mire, untapped, before the Bog. T3 the Bog, tapped, before
        # Malakir Mire, tapped, T4.
        for hand in ([FELL, MALAKIR, BOG, VISTA], [VISTA, BOG, MALAKIR, FELL]):
            with self.subTest(hand=hand):
                self.assertEqual(played(hand, bottom=["Mountain"])[0], [(1, 0, 1), (2, 1, 1), (2, 1, 1), (3, 2, 1)])


class CastableTests(unittest.TestCase):
    """"A spell castable": a card in the hand payable at a point of the
    turn, by its printed cost, {X} as 0. No land counts but the two spell //
    land cards."""

    def test_which_cards_in_the_hand_count(self):
        # A Swamp (the later name), a Mountain (red), a Swamp, a Mountain; the
        # Vista, with nothing to find, after them all. A rock is cast, and
        # gone, as soon as it is payable; a land and the Petal {0} are never
        # counted.
        # Oni-Cult Anvil {B}{R} waits for the first Mountain, T2; Ashnod's
        # Altar {3} for three lands. Goldspan Dragon {3}{R}{R}: not by T4.
        # Exsanguinate {X}{B}{B}, three Swamps: from the second on.
        lands = ["Swamp", "Mountain", "Swamp", "Mountain"]
        for card, want in ((PETAL, [0, 0, 0, 0]), (SOL_RING, [1, 0, 0, 0]), (SIGNET, [0, 1, 0, 0]),
                           (TALISMAN, [0, 1, 0, 0]), (STONE, [0, 1, 0, 0]), (MARKET, [0, 0, 0, 0]),
                           (VISTA, [0, 0, 0, 0]), ("Fatal Push", [1, 1, 1, 1]), ("Oni-Cult Anvil", [0, 1, 1, 1]),
                           ("Ashnod's Altar", [0, 0, 1, 1]), ("Goldspan Dragon", [0, 0, 0, 0])):
            with self.subTest(card=card):
                self.assertEqual(castable([*lands, card], 4), want)
        self.assertEqual(castable(["Swamp"] * 3 + ["Exsanguinate"], 3), [0, 1, 1])


class CommanderTests(unittest.TestCase):
    """Smaug, Wicked Worm {3}{B}{R}, read as payable or not and never
    cast."""

    def test_the_first_turn_that_pays_for_smaug(self):
        # Five lands with a red and a black among them: T5. Five Swamps:
        # never. Five lands of {C} but one Swamp and the Ridge, drawn last:
        # its one mana is the {R}.
        for hand, draws, first in ((["Swamp"] * 4 + ["Mountain"], [], [5]), (["Swamp"] * 6, [], []),
                                   (["Mountain"] * 6, [], []), ([MARKET, HALLS, FAULT, "Swamp"], [BLANK] * 4 + [RIDGE],
                                                                [5]),
                                   (["Swamp", "Mountain", SOL_RING, SIGNET], [], [2])):
            with self.subTest(hand=hand):
                self.assertEqual(played(hand, draws)[1]["commander_castable_turn"], first)

    def test_smaug_takes_no_mana(self):
        # Five Swamps and a Mountain, drawn on T1, down on T2: payable from T5. 6 mana from
        # T6 on, all of it left at T6's last point, its one point (cast, he
        # would leave a second, of one {B}: no figure of the record shows it).
        hand, draws = ["Swamp"] * 5, ["Mountain"]
        figures, stats = played(hand, draws, last=8)
        self.assertEqual(([mana for mana, _, _ in figures], stats["commander_castable_turn"],
                          [stats["commander_by_turn"][turn] for turn in range(1, 9)]),
                         ([1, 2, 3, 4, 5, 6, 6, 6], [5], [0, 0, 0, 0, 1, 1, 1, 1]))
        self.assertEqual(points(kept(hand, draws, last=6)), [(5, 1, 0, 0)])


class MulliganTests(unittest.TestCase):
    """The sources are the lands, the spell // land cards and, where the hand
    can cast them, the five rocks, the Petal too. The first mulligan is free,
    the second bottoms one card."""

    def test_which_cards_keep_a_hand_with_one_land(self):
        # The same seven is dealt each time. A Swamp does not cast the rocks of
        # {2}.
        for card, taken in ((PETAL, 0), (SOL_RING, 0), (SIGNET, 2), (TALISMAN, 2), (STONE, 2), (FELL, 0),
                            (MALAKIR, 0), (MIRE, 0), (RIDGE, 0), ("Ashnod's Altar", 2), ("Skullclamp", 2)):
            with self.subTest(card=card):
                self.assertEqual(dict(played(["Swamp", card])[1]["mulligan_attempts"]), {taken: 1})

    def test_the_ridge_as_the_only_land(self):
        # It makes nothing alone. Lotus Petal {0} is cast all the same and is
        # one source, the Ridge, which it pays, the other; Sol Ring is not cast.
        for hand, taken in (([RIDGE, SOL_RING], 2), ([RIDGE, SIGNET], 2), ([RIDGE, PETAL], 0), ([RIDGE, MARKET], 0)):
            with self.subTest(hand=hand):
                self.assertEqual(dict(played(hand)[1]["mulligan_attempts"]), {taken: 1})

    def test_a_hand_of_more_than_five_lands_goes_back(self):
        # The front faces alone: five Swamps and a spell // land card are kept.
        for hand, taken in ((["Swamp"] * 2, 0), (["Swamp"] * 5, 0), (["Swamp"] * 6, 2), (["Swamp"] * 7, 2),
                            (["Swamp"] * 5 + [MALAKIR], 0), (["Swamp"] * 5 + [MALAKIR, FELL], 0)):
            with self.subTest(hand=hand):
                self.assertEqual(dict(played(hand)[1]["mulligan_attempts"]), {taken: 1})

    def test_what_a_paid_mulligan_bottoms(self):
        # Two sevens of blanks are mulliganed; the third is kept and bottoms
        # one card, read off the kept game's library. The dearest card that is
        # no mana source (Mycosynth Lattice {6}, Skullclamp {1}). With none,
        # the dearest rock of a hand of fewer than five lands, the first drawn
        # among equals (a seven is drawn from its last card). With five or
        # more, a land: the lowest in the order of the land drop, no spell //
        # land card while a real land is held, and no land for making nothing
        # yet: Bojuka Bog, tapped, before Shadowblood Ridge.
        for seven, bottom in ((["Swamp"] * 3 + [PETAL, SIGNET, "Skullclamp", FILLER], FILLER),
                              (["Swamp"] * 3 + [PETAL, SIGNET, STONE, "Skullclamp"], "Skullclamp"),
                              (["Swamp"] * 3 + [PETAL, SOL_RING, SIGNET, TALISMAN], TALISMAN),
                              (["Swamp"] * 3 + [TALISMAN, SIGNET, SOL_RING, PETAL], SIGNET),
                              (["Swamp"] * 4 + [PETAL, SOL_RING, MALAKIR], "Swamp"),
                              (["Swamp"] * 3 + [FELL, PETAL, PETAL, SOL_RING], SOL_RING),
                              (["Swamp"] * 5 + [PETAL, SOL_RING], "Swamp"),
                              (["Swamp"] * 3 + [GARDENS, BOG, RIDGE, SPIRE], BOG),
                              (["Swamp"] * 3 + [GARDENS, RIDGE, RIDGE, SPIRE], RIDGE),
                              (["Swamp"] * 5 + [FELL, MALAKIR], "Swamp")):
            with self.subTest(seven=seven):
                self.assertEqual(bottomed(seven), (2, bottom, 6))


class LandDropTests(unittest.TestCase):
    """How each land enters, off the mana of its turn."""

    def test_how_many_lands_each_entry_rule_asks_for(self):
        # Each land drawn and played on turn n, after n - 1 others of {C} and
        # no type a rule asks for, and that turn's mana: n untapped, n - 1 tapped.
        # Blackcleave Cliffs: two or fewer others; Haunted Ridge: two or more;
        # Turbulent Crater: three here (the opponents' eight). Shadowblood
        # Ridge, untapped, makes nothing alone. Mines of Moria: always tapped
        # here (no legendary creature is read).
        cases = {"Blackcleave Cliffs": [1, 2, 3, 3], "Haunted Ridge": [0, 1, 3, 4], CRATER: [0, 1, 2, 4],
                 "Dragonskull Summit": [0, 1, 2, 3], MARSH: [0, 1, 2, 3], BOG: [0, 1, 2, 3], MINES: [0, 1, 2, 3],
                 MALAKIR: [0, 1, 2, 3], RIDGE: [0, 2, 3, 4],
                 **dict.fromkeys((FELL, CRYPT, "Luxury Suite", SPIRE, GARDENS), [1, 2, 3, 4])}
        plain = [MARKET, HALLS, FAULT]
        for land, want in cases.items():
            with self.subTest(land=land):
                self.assertEqual([played(plain[:n - 1], [BLANK] * (n - 1) + [land], last=n)[0][-1][0]
                                  for n in (1, 2, 3, 4)], want)

    def test_which_lands_let_the_summit_and_the_marsh_in_untapped(self):
        # Dragonskull Summit beside one land with the type Swamp or Mountain,
        # basic or not; the Marsh beside two basic lands, of either name, a
        # Blood Crypt being none.
        for first, mana in (("Swamp", 2), ("Mountain", 2), (CRYPT, 2), (WHISPERS, 1), ("Command Tower", 1)):
            with self.subTest(summit_beside=first):
                self.assertEqual(played([first], [BLANK, "Dragonskull Summit"], last=2)[0][1][0], mana)
        for first, second, mana in (("Swamp", "Swamp", 3), ("Swamp", "Mountain", 3), ("Mountain", "Mountain", 3),
                                    ("Swamp", CRYPT, 2), ("Swamp", WHISPERS, 2)):
            with self.subTest(marsh_beside=(first, second)):
                self.assertEqual(played([first, second], [BLANK, BLANK, MARSH], last=3)[0][2][0], mana)


class LandOrderTests(unittest.TestCase):
    """The land drop's order, written lowest first: a fetch land with nothing
    to find; a land with no mana this turn, tapped or with nothing to make it
    from, before one with some; then the fewer colours that no land out makes;
    then the two spell // land cards; then the fewer colours and the fewer
    kinds of mana, {C} one of them; a tie goes to the later name."""

    # On an empty battlefield, where Reflecting Pool and Shadowblood Ridge make
    # nothing, the Spire {C} and the Gardens {C}.
    ORDER = [
        MIRE, PASSAGE, VISTA,
        POOL, RIDGE,
        MALAKIR, BOG, MINES,
        "Dragonskull Summit", "Haunted Ridge", MARSH, CRATER,
        HALLS, MARKET, SPIRE, GARDENS, VAULT, FAULT,
        FELL, FURNACE, "Mountain", "Swamp", WHISPERS,
        "Blackcleave Cliffs", CRYPT, "City of Brass", "Command Tower", "Exotic Orchard", "Luxury Suite",
        "Mana Confluence", "Mount Doom",
        "Sulfurous Springs"]

    # On turn 4 beside three Sulfurous Springs, no colour missing: Blackcleave
    # Cliffs, Dragonskull Summit and Smoldering Marsh enter tapped, Haunted
    # Ridge and Turbulent Crater untapped; the Ridge makes {B}{R} and the Pool
    # {B}, {R} or {C}. The Gardens stand among the lands of {C}, as the one of
    # more kinds of mana.
    LATE_ORDER = [
        MALAKIR, BOG, MINES,
        "Blackcleave Cliffs", "Dragonskull Summit", MARSH,
        FELL,
        HALLS, MARKET, SPIRE, VAULT, FAULT, GARDENS,
        FURNACE, "Mountain", "Swamp", WHISPERS,
        CRYPT, "City of Brass", "Command Tower", "Exotic Orchard", "Haunted Ridge", "Luxury Suite",
        "Mana Confluence", "Mount Doom", RIDGE, CRATER,
        POOL, "Sulfurous Springs"]

    def held(self, hand, bottom=(), last=1):
        return sorted(card for card in kept(hand, bottom=bottom, last=last).hand if card != BLANK)

    def test_the_first_land_drop_takes_the_higher_of_two_lands(self):
        # Off the played game's hand: the record does not say which of two
        # lands of the same mana was played.
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for hand in ([lower, higher], [higher, lower]):
                with self.subTest(hand=hand):
                    self.assertEqual(self.held(hand), [lower])

    def test_the_fourth_land_drop_takes_the_higher_of_two_lands(self):
        # Three Sulfurous Springs (made up: the deck has one) go first.
        for lower, higher in zip(self.LATE_ORDER, self.LATE_ORDER[1:]):
            with self.subTest(lower=lower, higher=higher):
                hand = ["Sulfurous Springs"] * 3 + [higher, lower]
                self.assertEqual((self.held(hand, last=3), self.held(hand, last=4)),
                                 (sorted([lower, higher]), [lower]))

    def test_the_ridge_counts_the_pool_that_would_copy_it(self):
        # The Pool alone is out and makes nothing. With the Ridge beside it, it
        # makes a colour the Ridge could produce, which pays the Ridge's {1}:
        # before the Bog, tapped. No played game of the deck gets there: either
        # land in the hand goes down before the Pool, and a turn draws one.
        for hand in ([RIDGE, BOG], [BOG, RIDGE]):
            with self.subTest(hand=hand):
                game = kept([POOL], bottom=hand)
                game.start_turn(2)
                game.hand = list(hand)
                self.assertEqual((game.lands, game.land_to_play()), ([POOL], RIDGE))
                game.play_land(RIDGE)
                self.assertEqual((game.lands, max(map(len, game.cards.manas((game.pool(),))))), ([POOL, RIDGE], 2))

    def test_the_pool_beside_a_swamp_stands_among_the_lands_of_one_colour(self):
        # T1 the Swamp; the Pool then makes {B}, no new colour: on T2 after the
        # Mountain and, by name, a second Swamp; before a land of {C} and Fell
        # Mire.
        for other, left in (("Mountain", POOL), ("Swamp", POOL), (MARKET, MARKET), (FELL, FELL)):
            with self.subTest(other=other):
                hand = kept(["Swamp", POOL], [BLANK, other], last=2).hand
                self.assertEqual([card for card in hand if card != BLANK], [left])

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Either of the two held six times. The place is that of the first
        # land drop, but for the two spell // land cards, after every other,
        # and the Pool and the Ridge, after every tapped land.
        order = [land for land in self.ORDER if land not in (MALAKIR, FELL, POOL, RIDGE)]
        order[order.index(CRATER) + 1:order.index(CRATER) + 1] = [POOL, RIDGE]
        order += [MALAKIR, FELL]
        for lower, higher in zip(order, order[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    self.assertEqual(bottomed(seven), (2, lower, 6))

    def test_the_orders_name_every_land_of_the_deck(self):
        # No game shows a land left out: the tests above would compare it with
        # nothing.
        lands = {entry["name"] for entry in DECK["decklist"] if "Land" in METADATA[entry["name"]]["type_line"]}
        self.assertEqual((sorted(self.ORDER), sorted(self.LATE_ORDER)),
                         (sorted(lands), sorted(lands - {MIRE, PASSAGE, VISTA})))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-28: 28 lands in one copy, the
        # two spell // land cards, five Swamps and five Mountains, five rocks,
        # 54 other cards. A swap that moves these counts updates them by hand.
        # No run shows them all: the console prints the lands, rocks and
        # spells, not how many of each basic nor which cards are the rocks.
        cards = sim.ENGINE.build_decklist(DECK)
        kinds = sim.ENGINE.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), [cards.count(basic) for basic in ("Swamp", "Mountain")],
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, [5, 5], {"lands": 40, "rocks": 5, "spells": 54}, RockCastTests.ROCKS))
        self.assertEqual({FELL, MALAKIR} - set(kinds["lands"]), set())


if __name__ == "__main__":
    unittest.main()
