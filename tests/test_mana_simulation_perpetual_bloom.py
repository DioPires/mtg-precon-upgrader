"""scripts/mana_simulation_perpetual_bloom.py through its public functions.

Expected values are worked by hand from the card texts (data/card-metadata.json,
2026-11-27) and from the module's stated rules. The land drop: an untapped land
before a tapped one, then the most colours that no land out makes, then a real
land before a spell // land card, then the most colours, the most kinds of
mana, {C} one of them, and the name, last name first. The turn's mana cards: rocks, Three Visits, Utopia
Sprawl, then the mana creatures by mana value, from one pool.
"""

import importlib
import itertools
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_mana_simulation_mana_cards import left_pays

sim = importlib.import_module("scripts.mana_simulation_perpetual_bloom")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = [card["name"] for card in json.loads(
    (ROOT / "data" / "commanders" / "perpetual-bloom" / "deck.json").read_text())["decklist"]
    for _ in range(card.get("quantity", 1))]
WITCH = "Witch Enchanter // Witch-Blessed Meadow"
BALA = "Bala Ged Recovery // Bala Ged Sanctuary"
BOVINE, SAGE = "Transdimensional Bovine", "Somberwald Sage"
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here


def one_game(seven, metadata=METADATA, bottom=()):
    """run_simulation (the function the exporter runs for this deck) over one
    pinned game: ``seven`` padded with fillers is the opening hand (the deck's
    last seven cards), the rest fillers, with ``bottom`` under fifteen of them
    (never drawn in ten turns). Every game the run deals (a mulligan too) is
    dealt from this order."""
    order = list(bottom) + [FILLER] * 15 + list(seven) + [FILLER] * (7 - len(seven))
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


HERD = "Storm Herd"   # {8}{W}{W}: a filler no turn here can cast, so it never counts as a castable spell


def drawn_game(seven, draws=(), filler=HERD, bottom=(), metadata=METADATA):
    """run_simulation over one pinned game: ``seven`` padded with ``filler``
    is the opening hand, ``draws`` the cards drawn on turns 1, 2, ... in that
    order, then ``filler`` for every later draw; ``bottom`` lies under them,
    where a search finds it and no draw reaches it."""
    later = list(draws) + [filler] * (15 - len(draws))
    order = list(bottom) + list(reversed(later)) + list(seven) + [filler] * (7 - len(seven))
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


def played(seven, draws=(), last=1, bottom=()):
    """The same game after turns 1 to ``last``."""
    later = list(draws) + [HERD] * (15 - len(draws))
    order = list(bottom) + list(reversed(later)) + list(seven) + [HERD] * (7 - len(seven))
    land_set = {card for card in order if "Land" in METADATA[card]["type_line"]}
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.ENGINE.commander_mulligan(list(order), METADATA, land_set)
    for turn in range(1, last + 1):
        game.play_turn(turn)
    return game


def held(*args, **more):
    """The hand of the same game after turns 1 to ``last``, but for its Storm
    Herds."""
    return [card for card in played(*args, **more).hand if card != HERD]


def turns(stats, figure, last):
    """A figure of a one-game record on turns 1 to ``last``."""
    by_turn = stats[figure]
    return [by_turn[t][0] if isinstance(by_turn[t], list) else by_turn[t] for t in range(1, last + 1)]


MANA, WHITE, GREEN, CASTABLE = "mana_by_turn", "w_by_turn", "g_by_turn", "castable_spell_by_turn"
FETCH_LANDS = ["Windswept Heath", "Prismatic Vista", "Verdant Catacombs", "Flooded Strand"]
TOWER, CANYONS, TOWNSHIP = "Command Tower", "Winding Canyons", "Gavony Township"
GARDEN, VISTA, FARMLAND = "Temple Garden", "Canopy Vista", "Overgrown Farmland"
TENDER, ELDER, JADZIA = "Bloom Tender", "Faeburrow Elder", "Jadzia Dax, Living Legacy"
SPRAWL, VISITS = "Utopia Sprawl", "Three Visits"


MADE = (MANA, WHITE, "u_by_turn", "b_by_turn", "r_by_turn", GREEN)


class LandRuleTests(unittest.TestCase):
    """How each land enters and what it makes, played as the land drop: one
    that enters tapped makes nothing that turn."""

    def test_lands_that_ask_for_other_lands(self):
        # The lands named are drawn on turns 1, 2, ..., so each is that turn's
        # land drop. The last turn's mana: every land's, or all but the last
        # one's where it enters tapped.
        thicket, grove, castle = "Razorverge Thicket", "Sunpetal Grove", "Castle Ardenvale"
        cases = [
            # "unless you control two or fewer other lands"
            (["Plains", "Forest", thicket], 3), (["Plains", "Forest", TOWER, thicket], 3),
            # "unless you control two or more other lands"
            (["Plains", FARMLAND], 1), (["Plains", "Forest", FARMLAND], 3),
            # "unless you control a Forest or a Plains"
            ([TOWER, grove], 1), (["Plains", grove], 2), (["Forest", grove], 2), ([GARDEN, grove], 2),
            # "unless you control a Plains"
            (["Forest", castle], 1), ([GARDEN, castle], 2),
            # "unless you control two or more basic lands": Temple Garden is none
            (["Plains", VISTA], 1), (["Plains", "Forest", VISTA], 3), (["Plains", GARDEN, VISTA], 2),
            # Witch-Blessed Meadow: "you may pay 3 life. If you don't, it enters tapped": always paid. Bala Ged
            # Sanctuary: "This land enters tapped."
            ([WITCH], 1), (["Plains"] * 6 + [WITCH], 7), (["Forest", BALA], 1), (["Plains", "Forest", BALA], 2),
        ]
        for lands, mana in cases:
            with self.subTest(lands=lands):
                self.assertEqual(turns(drawn_game([], draws=lands), MANA, len(lands))[-1], mana)

    def test_each_land_as_the_first_and_as_the_fourth(self):
        # Turn 1's mana, 0 for a land that enters tapped with nothing out; turn
        # 2's (mana, {W}, {U}, {B}, {R}, {G}), nothing drawn since; turn 4's
        # mana after three Winding Canyons, 3 where it enters tapped. The deck
        # pays {G} and {W} alone, so what makes any colour counts as these two.
        # The fetch lands: the next tests.
        both, white, green, none = (1, 1, 0, 0, 0, 1), (1, 1, 0, 0, 0, 0), (1, 0, 0, 0, 0, 1), (1, 0, 0, 0, 0, 0)
        cases = {
            **dict.fromkeys([GARDEN, "Brushland", "Horizon Canopy", "Bountiful Promenade", TOWER,
                             "Mana Confluence", "Forbidden Orchard", "Plaza of Heroes"], (1, both, 4)),
            "Razorverge Thicket": (1, both, 3), FARMLAND: (0, both, 4), "Sunpetal Grove": (0, both, 3),
            VISTA: (0, both, 3), "Castle Ardenvale": (0, white, 3), WITCH: (1, white, 4), BALA: (0, green, 3),
            **dict.fromkeys(["Plains", "Eiganjo, Seat of the Empire"], (1, white, 4)),
            **dict.fromkeys(["Forest", "Boseiju, Who Endures", "Hushwood Verge"], (1, green, 4)),
            **dict.fromkeys(["Gathering Place", "Wooded Bastion", CANYONS, TOWNSHIP], (1, none, 4))}
        got = {}
        for land in cases:
            first, fourth = drawn_game([], draws=[land]), drawn_game([], draws=[CANYONS] * 3 + [land])
            got[land] = (turns(first, MANA, 1)[0], tuple(turns(first, figure, 2)[1] for figure in MADE),
                         turns(fourth, MANA, 4)[3])
        self.assertEqual(got, cases)
        deck = json.loads((ROOT / "data" / "commanders" / "perpetual-bloom" / "deck.json").read_text())
        names = {card["name"] for card in deck["decklist"]}
        self.assertEqual({*cases, *FETCH_LANDS}, {name for name in names if "Land" in METADATA[name]["type_line"]})

    def test_what_each_land_makes(self):
        # One (mana, {W}, {G}) on turn 4, untapped, after three Winding Canyons
        # ({C} each); Plaza of Heroes' colour counted ("only to cast a
        # legendary spell"); Wooded Bastion {C} (the next test).
        both = [GARDEN, "Brushland", "Horizon Canopy", "Bountiful Promenade", TOWER, FARMLAND, "Mana Confluence",
                "Forbidden Orchard", "Plaza of Heroes"]
        cases = {**dict.fromkeys(both, (4, 1, 1)), "Boseiju, Who Endures": (4, 0, 1), "Forest": (4, 0, 1),
                 "Eiganjo, Seat of the Empire": (4, 1, 0), "Plains": (4, 1, 0), TOWNSHIP: (4, 0, 0),
                 "Wooded Bastion": (4, 0, 0)}
        got = {}
        for land in cases:
            stats = drawn_game([], draws=[CANYONS] * 3 + [land])
            got[land] = tuple(turns(stats, figure, 4)[-1] for figure in (MANA, WHITE, GREEN))
        self.assertEqual(got, cases)

    def test_wooded_bastion_takes_a_green_or_a_white_for_two_of_either(self):
        # "{T}: Add {C}. {G/W}, {T}: Add {G}{G}, {G}{W}, or {W}{W}." Turn 2's
        # (mana, {W}, {G}) beside the land of turn 1: a Plains or a Forest pays;
        # Winding Canyons' {C} does not, nor Plaza of Heroes' colour, "only to
        # cast a legendary spell", which the figures count alone.
        cases = {"Plains": (2, 2, 2), "Forest": (2, 2, 2), CANYONS: (2, 0, 0), "Plaza of Heroes": (2, 1, 1)}
        got = {}
        for land in cases:
            stats = drawn_game([], draws=[land, "Wooded Bastion"])
            got[land] = tuple(turns(stats, figure, 2)[-1] for figure in (MANA, WHITE, GREEN))
        self.assertEqual(got, cases)

    def test_which_lands_each_fetch_land_finds(self):
        # Windswept Heath "a Forest or Plains card", Prismatic Vista "a basic
        # land card", Verdant Catacombs "a Swamp or Forest card", Flooded
        # Strand "a Plains or Island card": the one land at the library's
        # bottom is turn 1's land out, or none is.
        finds = {"Windswept Heath": ["Forest", "Plains", GARDEN, VISTA], "Prismatic Vista": ["Forest", "Plains"],
                 "Verdant Catacombs": ["Forest", GARDEN, VISTA], "Flooded Strand": ["Plains", GARDEN, VISTA]}
        self.assertEqual({fetch: [land for land in ("Forest", "Plains", GARDEN, VISTA, "Brushland")
                                  if played([fetch], bottom=[land]).lands == [land]] for fetch in FETCH_LANDS}, finds)

    def test_which_of_them_it_finds(self):
        # Untapped first (Canopy Vista asks for two basic lands), then the most
        # missing colours, then one that costs no life (Temple Garden costs 2),
        # then the most colours, then the later name.
        for out, bottom, found in (([], ["Forest", GARDEN, VISTA], GARDEN), ([], [VISTA, "Forest"], "Forest"),
                                   (["Forest"], ["Forest", GARDEN, "Plains"], "Plains"),
                                   ([TOWER], ["Plains", "Forest", GARDEN], "Plains"),
                                   (["Forest", "Plains"], [GARDEN, VISTA, "Plains"], VISTA)):
            for library in (bottom, bottom[::-1]):
                with self.subTest(out=out, library=library):
                    draws = [HERD] * len(out) + ["Windswept Heath"]
                    self.assertEqual(played(out, draws, len(draws), library).lands[-1], found)

    def test_two_basic_lands_found_count_as_two(self):
        # Canopy Vista ("unless you control two or more basic lands") on turn
        # 3 after two fetch lands that found the Forest and the Plains.
        for pair in (["Verdant Catacombs", "Flooded Strand"], ["Windswept Heath", "Prismatic Vista"]):
            with self.subTest(pair=pair):
                stats = drawn_game([], draws=[*pair, VISTA], bottom=["Forest", "Plains"])
                self.assertEqual(turns(stats, MANA, 3), [1, 2, 3])

    def test_a_land_found_has_left_the_library(self):
        # Turn 1 Flooded Strand finds the library's one Plains, the next card
        # to draw: a Storm Herd is drawn instead. One land.
        self.assertEqual(turns(drawn_game(["Flooded Strand"], draws=[HERD, "Plains"]), MANA, 2), [1, 1])

    def test_hushwood_verge(self):
        # "{T}: Add {G}." and "{T}: Add {W}. Activate only if you control a
        # Forest or a Plains." Turn 2's {W} and {G}, beside the land of turn 1:
        # Command Tower is neither.
        cases = {TOWER: (1, 2), "Plains": (2, 1), "Forest": (1, 2), GARDEN: (2, 2)}
        got = {}
        for land in cases:
            stats = drawn_game([], draws=[land, "Hushwood Verge"])
            got[land] = (turns(stats, WHITE, 2)[1], turns(stats, GREEN, 2)[1])
        self.assertEqual(got, cases)

    def test_a_land_found_later_in_the_turn_gives_the_verge_nothing(self):
        # A floor the module states: Boseiju ({G}), Hushwood Verge and Winding
        # Canyons ({C}) on turns 1 to 3; Three Visits, drawn on turn 3, is paid
        # by Boseiju's {G}, the first out, and the {C}, and finds Temple Garden,
        # a Forest Plains. Left: the Verge's {G} and the Garden: one {W} (the
        # card: the Verge can make {W} now: two). Turn 4: the Verge's and the
        # Garden's.
        game = dict(seven=["Boseiju, Who Endures", CANYONS], draws=[HERD, "Hushwood Verge", VISITS], bottom=[GARDEN])
        stats = drawn_game(**game)
        self.assertEqual((turns(stats, MANA, 4), turns(stats, WHITE, 4)), ([1, 2, 3, 4], [0, 0, 1, 2]))
        self.assertEqual(held(**game, last=3), [])

    def test_gathering_place(self):
        # "{T}: Add {C}." and "{T}: Add {G} or {W}. Activate only if this land
        # entered this turn or if you control a basic land." The mana, {W} and
        # {G} of turns 1 to 3, the lands drawn on turns 1 and 2.
        place = "Gathering Place"
        cases = [
            # Alone: a colour on turn 1, {C} after.
            ([place], ([1, 1, 1], [1, 0, 0], [1, 0, 0])),
            # A Plains from turn 2: a colour on every turn.
            ([place, "Plains"], ([1, 2, 2], [1, 2, 2], [1, 1, 1])),
            # Temple Garden, no basic land: a colour on turn 2, as it enters, {C} on turn 3.
            ([GARDEN, place], ([1, 2, 2], [1, 2, 1], [1, 2, 1])),
            # A fetch land finds a basic one, the Plains at the library's bottom.
            ([place, "Flooded Strand"], ([1, 2, 2], [1, 2, 2], [1, 1, 1])),
            # Turn 2, entering beside a basic land: both hold, one mana.
            (["Forest", place], ([1, 2, 2], [0, 1, 1], [1, 2, 2])),
        ]
        for lands, want in cases:
            with self.subTest(lands=lands):
                stats = drawn_game([], draws=lands, bottom=["Plains"])
                self.assertEqual(tuple(turns(stats, figure, 3) for figure in (MANA, WHITE, GREEN)), want)

    def test_gathering_place_is_placed_as_it_enters(self):
        # In the hand it counts for the turn it would enter: {G} or {W}, two
        # colours, above a Plains. Turn 1: {G} (off a Plains, none).
        self.assertEqual(turns(drawn_game(["Gathering Place", "Plains"]), GREEN, 2), [1, 1])

    def test_the_spell_land_cards_among_the_lands(self):
        # Turn 1 the Enchanter's land, before the Recovery's, which enters
        # tapped on turn 2 (no other land in the hand); turn 3 a Plains. With a
        # Plains and Overgrown Farmland in the hand from the start: the Plains;
        # the Enchanter's land, the Farmland tapped beside one land; the
        # Farmland, untapped; the Recovery's, tapped.
        backup = drawn_game([WITCH, BALA], draws=[HERD, HERD, "Plains"])
        self.assertEqual((turns(backup, MANA, 3), turns(backup, GREEN, 3), backup["tapped_land_turns"]),
                         ([1, 1, 3], [0, 0, 1], {1: 0, 2: 1}))
        others = drawn_game([WITCH, BALA, "Plains", FARMLAND])
        self.assertEqual((turns(others, MANA, 5), others["tapped_land_turns"]), ([1, 2, 3, 3, 4], {1: 0, 2: 0}))

    def test_a_spell_land_card_is_a_spell_in_the_hand(self):
        # Witch Enchanter ({3}{W}) is castable off four lands, Bala Ged
        # Recovery ({2}{G}) off three; both stay in the hand until then.
        cases = [(WITCH, [0, 0, 0, 1]), (BALA, [0, 0, 1, 1])]
        for card, want in cases:
            with self.subTest(card=card):
                stats = drawn_game([card, "Plains", "Forest", "Plains", "Forest"])
                self.assertEqual(turns(stats, CASTABLE, 4), want)

    def test_the_order_of_the_land_drop(self):
        # Each pair in the opening hand, and turn 1's (mana, {W}, {G}), which
        # the other land would not give.
        cases = [
            (["Forest", "Brushland"], (1, 1, 1)),               # two colours before one
            (["Plains", "Forest"], (1, 1, 0)),                  # one colour each: the last by name
            ([CANYONS, "Forest"], (1, 0, 1)),                   # a colour before none
            ([FARMLAND, CANYONS], (1, 0, 0)),                   # an untapped {C} before a tapped land of two colours
            (["Boseiju, Who Endures", "Eiganjo, Seat of the Empire"], (1, 1, 0)),
        ]
        for hand, want in cases:
            with self.subTest(hand=hand):
                stats = drawn_game(hand)
                self.assertEqual(tuple(turns(stats, figure, 1)[0] for figure in (MANA, WHITE, GREEN)), want)

    def test_a_land_drop_takes_the_higher_of_two_lands(self):
        # Turn 1, nothing out; the order written lowest first. The fetch lands,
        # with nothing to find; those that enter tapped, the Recovery's, then of
        # {W}, then of both colours; untapped, of {C}, Wooded Bastion with no
        # mana there to pay for its colours among them, Plaza of Heroes the last
        # of them (its colours, for legendary spells, are no colour here but
        # kinds of mana); of one colour, the Enchanter's the first; of both;
        # of both and {C}. A tie goes to the later name.
        order = ["Flooded Strand", "Prismatic Vista", "Verdant Catacombs", "Windswept Heath", BALA,
                 "Castle Ardenvale", VISTA, FARMLAND, "Sunpetal Grove", TOWNSHIP, CANYONS, "Wooded Bastion",
                 "Plaza of Heroes",
                 WITCH, "Boseiju, Who Endures", "Eiganjo, Seat of the Empire", "Forest", "Hushwood Verge", "Plains",
                 "Bountiful Promenade", TOWER, "Forbidden Orchard", "Horizon Canopy", "Mana Confluence",
                 "Razorverge Thicket", GARDEN, "Brushland", "Gathering Place"]
        for lower, higher in zip(order, order[1:]):
            for hand in ([lower, higher], [higher, lower]):
                with self.subTest(hand=hand):
                    self.assertEqual(held(hand), [lower])
        self.assertEqual(len(set(order)), 28)
        # On a later turn, untapped by then, among the others by the same rule:
        # the hand, and the one of its lands left after the turns that play the
        # others. Boseiju's {G} is missing beside a Plains; beside a Forest too
        # it goes after Canopy Vista, of two colours.
        for hand, left in (([GARDEN, GARDEN, "Sunpetal Grove"], "Sunpetal Grove"),
                           (["Plains", "Plains", "Castle Ardenvale"], "Castle Ardenvale"),
                           (["Plains", "Castle Ardenvale", "Boseiju, Who Endures"], "Castle Ardenvale"),
                           (["Plains", "Forest", VISTA, "Boseiju, Who Endures"], "Boseiju, Who Endures")):
            with self.subTest(hand=hand):
                self.assertEqual(held(hand, last=len(hand) - 1), [left])

    def test_the_published_composition(self):
        # 34 lands by their front face and the two spell // land cards; the two
        # rocks; the rest spells, Utopia Sprawl and Three Visits among them.
        deck = json.loads((ROOT / "data" / "commanders" / "perpetual-bloom" / "deck.json").read_text())
        classified = sim.ENGINE.classify_cards(sim.ENGINE.build_decklist(deck), METADATA)
        self.assertEqual({key: len(cards) for key, cards in classified.items()},
                         {"lands": 36, "rocks": 2, "spells": 61})
        self.assertEqual(sorted(classified["rocks"]), ["Arcane Signet", "Sol Ring"])
        self.assertLessEqual({WITCH, BALA}, set(classified["lands"]))
        self.assertLessEqual({SPRAWL, VISITS, SAGE}, set(classified["spells"]))


class ThreeVisitsTests(unittest.TestCase):
    """{1}{G}: "Search your library for a Forest card, put it onto the
    battlefield, then shuffle." The module's choice: one that enters untapped
    first, then the most colours no land out makes, then the most colours,
    then the last by name."""

    def test_which_forest_it_finds(self):
        # Cast on turn 2 off the two lands; the library's Forest cards, from
        # the bottom up; {W} on turns 1 to 3 shows the find.
        cases = [
            # One basic land out: the Vista would enter tapped: the Forest, though the Vista has the missing {W}.
            (["Forest", CANYONS], ["Forest", VISTA], [1, 2, 3], [0, 0, 0]),
            # Two out: the Vista enters untapped, with the missing {W}.
            (["Forest", "Forest"], ["Forest", VISTA], [1, 2, 3], [0, 1, 1]),
            # The Tower makes both colours: the Garden, of two colours, before a Forest, of one.
            ([TOWER, CANYONS], ["Forest", GARDEN], [1, 2, 3], [1, 1, 2]),
            ([TOWER, CANYONS], [GARDEN, "Forest"], [1, 2, 3], [1, 1, 2]),
            # Nothing that enters untapped: the tapped Vista, which makes its mana from turn 3.
            (["Forest", CANYONS], [VISTA], [1, 2, 3], [0, 0, 1]),
        ]
        for lands, library, mana, white in cases:
            with self.subTest(lands=lands, library=library):
                stats = drawn_game([*lands, VISITS], bottom=library)
                self.assertEqual((turns(stats, MANA, 3), turns(stats, WHITE, 3)), (mana, white))

    def test_temple_garden_before_canopy_vista_wherever_they_lie(self):
        # Plains and Forest out: both would enter untapped and make the same
        # colours. The later name, the Garden, is taken. One of the two is
        # turn 3's draw: the Garden is gone by then (three lands), the Vista is
        # not (four, untapped beside two basic lands).
        for bottom, drawn, want in ((VISTA, GARDEN, 3), (GARDEN, VISTA, 4)):
            with self.subTest(drawn=drawn):
                stats = drawn_game(["Plains", "Forest", VISITS], draws=[HERD, HERD, drawn], bottom=[bottom])
                self.assertEqual(turns(stats, MANA, 3), [1, 2, want])

    def test_the_found_land_pays_for_the_next_card(self):
        # Turn 2: two Forests pay it; the third Forest, untapped, pays
        # Llanowar Elves ({G}), which add {G} on turn 3: 4.
        stats = drawn_game(["Forest", "Forest", VISITS], draws=[HERD, "Llanowar Elves"], bottom=["Forest"])
        self.assertEqual(turns(stats, MANA, 3), [1, 2, 4])

    def test_with_nothing_to_find_it_is_not_cast(self):
        # Turn 2's two Forests pay for one of Three Visits and Bloom Tender
        # ({1}{G}). A library with no Forest card: the Tender is cast, 3 on
        # turns 3 and 4. A fetch land is no Forest card, though it can find
        # one; nor is a Plains. With one Forest: three lands on turn 3 cast the
        # Tender, 4 on turn 4.
        cases = [([], [1, 2, 3, 3]), (FETCH_LANDS, [1, 2, 3, 3]), (["Plains"], [1, 2, 3, 3]),
                 (["Forest"], [1, 2, 3, 4])]
        for library, want in cases:
            with self.subTest(library=library):
                stats = drawn_game(["Forest", "Forest", VISITS, TENDER], bottom=library)
                self.assertEqual(turns(stats, MANA, 4), want)


class UtopiaSprawlTests(unittest.TestCase):
    """{G}: "Enchant Forest / As this Aura enters, choose a color. / Whenever
    enchanted Forest is tapped for mana, its controller adds an additional one
    mana of the chosen color." The module: any land out that is a Forest,
    tapped or not; {W}; from the turn after it is cast."""

    def test_each_land_it_enchants_adds_a_white_mana_from_the_next_turn(self):
        # Turn 1 the land, or the one it finds, which pays {G}; from turn 2 one
        # mana more, {W}.
        for land, found, white in (("Forest", [], 0), (GARDEN, [], 1), ("Windswept Heath", [GARDEN], 1),
                                   ("Prismatic Vista", ["Forest"], 0), ("Verdant Catacombs", ["Forest"], 0)):
            with self.subTest(land=land):
                stats = drawn_game([land, SPRAWL], bottom=found)
                self.assertEqual((turns(stats, MANA, 3), turns(stats, WHITE, 3), turns(stats, GREEN, 3)),
                                 ([1, 2, 2], [white, white + 1, white + 1], [1, 1, 1]))

    def test_a_forest_that_entered_tapped(self):
        # Turn 1 Brushland; turn 2 Canopy Vista enters tapped (no basic land)
        # and is enchanted, Brushland paying {G}: 1. Turn 3: both and {W}, 3.
        stats = drawn_game([SPRAWL], draws=["Brushland", VISTA])
        self.assertEqual((turns(stats, MANA, 3), stats["tapped_land_turns"]), ([1, 1, 3], {1: 0, 2: 1}))

    def test_the_turn_it_is_cast_adds_nothing(self):
        # A floor the module states. Two Forests, the Sprawl drawn on turn 2:
        # one Forest pays, the other's {G} is left, no {W} (the card: the
        # other Forest, enchanted and tapped then, adds {W}). Turn 3: 3, {W} 1.
        stats = drawn_game(["Forest", "Forest"], draws=[HERD, SPRAWL])
        self.assertEqual((turns(stats, MANA, 3), turns(stats, WHITE, 3)), ([1, 2, 3], [0, 0, 1]))

    def test_it_waits_for_a_forest_and_is_no_castable_spell_until_then(self):
        # No Forest out. It stays in the hand: one mana each turn, and no
        # castable spell, though that land's {G} would pay for it: the card
        # needs a Forest to enchant.
        for land in ("Brushland", TOWER):
            with self.subTest(land=land):
                stats = drawn_game([land, SPRAWL])
                self.assertEqual((turns(stats, MANA, 3), turns(stats, CASTABLE, 3)), ([1, 1, 1], [0, 0, 0]))
        # A Forest on turn 2: cast then, and gone from the hand.
        stats = drawn_game(["Brushland", SPRAWL], draws=[HERD, "Forest"])
        self.assertEqual((turns(stats, MANA, 3), turns(stats, CASTABLE, 3)), ([1, 2, 3], [0, 1, 0]))

    def test_it_is_cast_after_three_visits_and_before_the_creatures(self):
        # Turn 1 Winding Canyons; turn 2 a Forest: Three Visits takes both and
        # finds a Forest, whose {G} pays the Sprawl, not Llanowar Elves. Turn
        # 3: three lands and {W}, 4.
        stats = drawn_game([VISITS, SPRAWL, "Llanowar Elves"], draws=[CANYONS, "Forest"], bottom=["Forest"])
        self.assertEqual((turns(stats, MANA, 3), turns(stats, WHITE, 3)), ([1, 2, 4], [0, 0, 1]))
        # Turn 1 a Forest: the Sprawl. Turn 2: two Forests and {W}, 3.
        stats = drawn_game(["Forest", "Forest", "Llanowar Elves", SPRAWL])
        self.assertEqual((turns(stats, MANA, 2), turns(stats, WHITE, 2)), ([1, 3], [0, 1]))


class CreatureManaTests(unittest.TestCase):
    """What each mana creature makes, from the turn after it is cast."""

    def test_a_creature_of_one_mana(self):
        # {G} each, off a Forest on turn 1. Turn 2's (mana, {W}, {G}): the
        # Forest's {G}, and Birds "one mana of any color", Pilgrim {W}, the
        # Elves and the Mystic {G}.
        cases = {"Birds of Paradise": (2, 1, 2), "Avacyn's Pilgrim": (2, 1, 1), "Llanowar Elves": (2, 0, 2),
                 "Elvish Mystic": (2, 0, 2), "Fyndhorn Elves": (2, 0, 2)}
        got = {}
        for card in cases:
            stats = drawn_game(["Forest", card])
            got[card] = tuple(turns(stats, figure, 2)[1] for figure in (MANA, WHITE, GREEN))
        self.assertEqual(got, cases)

    def test_the_elves_make_one_green_mana_whatever_is_out(self):
        # Two of the three beside Faeburrow Elder, Command Tower, Temple Garden
        # and a Forest: cast on turns 1, 2 and 3, the Elder ({1}{G}{W}) off
        # five mana. Turn 4's: three lands, a {G} each and the Elder's {W}{G};
        # {W} from the Tower, the Garden and the Elder, {G} from all.
        for pair in itertools.combinations(["Llanowar Elves", "Elvish Mystic", "Fyndhorn Elves"], 2):
            with self.subTest(pair=pair):
                stats = drawn_game([TOWER, GARDEN, "Forest", *pair, ELDER])
                self.assertEqual((turns(stats, MANA, 4), [turns(stats, figure, 4)[3] for figure in (WHITE, GREEN)]),
                                 ([1, 3, 5, 7], [3, 6]))

    def test_the_signet_makes_either_colour(self):
        # "Add one mana of any color in your commander's color identity": two
        # Forests cast it on turn 2; turn 3's {W} is its own.
        stats = drawn_game(["Forest", "Forest", "Arcane Signet"])
        self.assertEqual([turns(stats, figure, 3)[2] for figure in MADE], [3, 1, 0, 0, 0, 3])

    def test_jadzia_grows(self):
        # "At the beginning of your first main phase, put a +1/+1 counter on
        # Jadzia Dax, then add an amount of {G} equal to the number of counters
        # on her." Two Forests cast her on turn 2; nothing that turn; 1 on turn
        # 3, 2 on turn 4, ... 8 on turn 10, beside the two Forests.
        stats = drawn_game(["Forest", "Forest", JADZIA])
        self.assertEqual((turns(stats, MANA, 10), turns(stats, GREEN, 10), turns(stats, WHITE, 10)),
                         ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10], [0] * 10))

    def test_one_mana_of_each_colour_out(self):
        # "For each color among permanents you control, add one mana of that
        # color." Command Tower and Temple Garden cast the Tender on turn 2:
        # {G} (itself) on turn 3, which with the lands casts Faeburrow Elder
        # ({1}{G}{W}). Turn 4: the lands, and {W}{G} each: 6, {W} 4. A white
        # card the module does not cast (Soul Warden) is not read: a floor.
        stats = drawn_game([TOWER, GARDEN, TENDER, "Soul Warden"], draws=[HERD] * 2 + [ELDER])
        self.assertEqual((turns(stats, MANA, 4), turns(stats, WHITE, 4)), ([1, 2, 3, 6], [1, 2, 2, 4]))

    def test_the_creatures_are_cast_by_mana_value_and_then_in_the_modules_order(self):
        # Each pair in the hand on the turn whose lands pay for one of the two:
        # the first is cast. The next turn's (mana, {W}, {G}) shows which: the
        # lands and what the first makes.
        two, three = [TOWER, CANYONS], [TOWER, CANYONS, TOWNSHIP]
        cases = [
            (["Forest"], ["Birds of Paradise", "Avacyn's Pilgrim"], (2, 1, 2)),
            (["Forest"], ["Avacyn's Pilgrim", "Delighted Halfling"], (2, 1, 1)),
            (["Forest"], ["Delighted Halfling", "Llanowar Elves"], (2, 1, 2)),
            (three, [TENDER, SAGE], (4, 1, 2)),
            (three, [SAGE, BOVINE], (6, 4, 4)),
        ]
        for lands, pair, want in cases:
            for hand in (pair, pair[::-1]):
                with self.subTest(hand=hand):
                    stats = drawn_game(hand, draws=lands)
                    turn = len(lands) + 1 - (pair[0] == TENDER)
                    self.assertEqual(tuple(turns(stats, figure, turn)[-1] for figure in (MANA, WHITE, GREEN)), want)
        # Jadzia ({1}{G}) before the Tender: turn 4 has her second {G}.
        for hand in ([JADZIA, TENDER], [TENDER, JADZIA]):
            with self.subTest(hand=hand):
                self.assertEqual(turns(drawn_game(hand, draws=two), MANA, 4), [1, 2, 3, 5])

    def test_two_neighbours_of_the_cast_order_and_mana_for_one(self):
        # Of each two neighbours (but Sol Ring, below), on the first turn whose
        # lands pay for either, the cheaper drawn on it so that it could not be
        # cast before: the first is cast, the second waits. Three Visits finds
        # Canopy Vista, tapped, which pays nothing. Llanowar Elves, the Mystic
        # and the Fyndhorn Elves make the same.
        order = ["Arcane Signet", VISITS, SPRAWL, "Birds of Paradise", "Avacyn's Pilgrim", "Delighted Halfling",
                 "Llanowar Elves", "Elvish Mystic", "Fyndhorn Elves", JADZIA, TENDER, SAGE, ELDER, BOVINE]
        value = {**dict.fromkeys(order[2:9], 1), **dict.fromkeys([*order[:2], JADZIA, TENDER], 2),
                 **dict.fromkeys(order[11:], 3)}
        for first, second in zip(order, order[1:]):
            turn = max(value[first], value[second])
            waits, drawn = sorted((second, first), key=value.get, reverse=True)
            with self.subTest(first=first, second=second):
                self.assertEqual(held([*["Forest", GARDEN, FARMLAND][:turn], waits], [HERD] * (turn - 1) + [drawn],
                                      last=turn, bottom=[VISTA]), [second])

    def test_sol_ring_is_cast_before_the_signet(self):
        # Turn 1 Overgrown Farmland, tapped; turn 2 it and a Forest. One mana
        # pays the Ring; the other and its {C}{C} are the turn's highest, 3,
        # and pay the Signet: 2. (The Signet first: 2, then its one, then 2.)
        stats = drawn_game([FARMLAND, "Arcane Signet", "Sol Ring"], draws=[HERD, "Forest"])
        self.assertEqual(turns(stats, MANA, 3), [0, 3, 5])

    def test_which_mana_cards_count_as_a_castable_spell(self):
        # On the first turn whose lands pay for it, no other spell in the hand
        # castable: the lands of the turns before pay for none. It is cast then,
        # and gone.
        cards = {**dict.fromkeys(["Sol Ring", SPRAWL, "Birds of Paradise", "Avacyn's Pilgrim", "Delighted Halfling",
                                  "Llanowar Elves", "Elvish Mystic", "Fyndhorn Elves"], [1, 0, 0]),
                 **dict.fromkeys(["Arcane Signet", VISITS, JADZIA, TENDER], [0, 1, 0]),
                 **dict.fromkeys([SAGE, ELDER, BOVINE], [0, 0, 1])}
        for card, want in cards.items():
            with self.subTest(card=card):
                stats = drawn_game(["Forest", GARDEN, FARMLAND, card], bottom=["Forest"])
                self.assertEqual(turns(stats, CASTABLE, 3), want)

    def test_cards_that_make_mana_and_are_not_cast(self):
        # Floors the module states: Prosperous Innkeeper's Treasure ({1}{G}),
        # Radagast's {2} off ({2}{G}{G}), Green Sun's Zenith's find ({X}{G}).
        # Lands alone, two Forests and two Plains, pay for each of them by turn
        # 4: all three stay in the hand. Four mana would also pay for Kwia
        # ({3}{G}{W}{W}) at {2} off, {1}{G}{W}{W}: she stays unpayable.
        cards = ["Prosperous Innkeeper", "Radagast of Rhosgobel", "Green Sun's Zenith"]
        game = dict(seven=["Forest"] * 2 + ["Plains"] * 2 + cards, bottom=["Llanowar Elves"])
        stats = drawn_game(**game)
        self.assertEqual((turns(stats, MANA, 5), turns(stats, "commander_by_turn", 5),
                          sorted(held(**game, last=5))),
                         ([1, 2, 3, 4, 4], [0, 0, 0, 0, 0], sorted(cards)))

    def test_the_great_henge_is_priced_as_printed_and_not_cast(self):
        # "This spell costs {X} less to cast, where X is the greatest power
        # among creatures you control": {7}{G}{G} here, a floor. Four Forests,
        # and Jadzia from turn 2: 7 mana on turn 5, when her three counters
        # would make it 6; 9 on turn 7, castable then (Jadzia herself is, on
        # turn 2). It is not cast: 10 on turn 8, without its {G}{G}.
        henge = "The Great Henge"
        game = dict(seven=["Forest"] * 4 + [JADZIA, henge])
        stats = drawn_game(**game)
        self.assertEqual((turns(stats, MANA, 8), turns(stats, CASTABLE, 8), held(**game, last=8)),
                         ([1, 2, 4, 6, 7, 8, 9, 10], [0, 1, 0, 0, 0, 0, 1, 1], [henge]))


class OnePoolTests(unittest.TestCase):

    def test_one_mana_pays_once(self):
        # Turn 1 Plains, turn 2 Forest: Arcane Signet ({2}) takes both and adds
        # one mana of either colour, which pays Llanowar Elves ({G}); Elvish
        # Mystic waits for turn 3: 4 then, 5 on turn 4.
        hand = ["Plains", "Forest", "Arcane Signet", "Llanowar Elves", "Elvish Mystic"]
        self.assertEqual((turns(drawn_game(hand), MANA, 4), held(hand, last=2), held(hand, last=3)),
                         ([1, 2, 4, 5], ["Elvish Mystic"], []))

    def test_generic_is_paid_with_colourless_first(self):
        # Turn 1 Plains and Sol Ring. Turn 2 Forest: Arcane Signet, drawn then,
        # takes Sol Ring's {C}{C}, so the Forest's {G} and the Signet's mana
        # pay Avacyn's Pilgrim and Llanowar Elves ({G} each); the Plains' {W}
        # is left beside them, so {W} was 2 at the point after the Signet (1,
        # had it paid). Turn 3: two lands, {C}{C}, the Signet and both
        # creatures, 7, of which {W} the Plains', the Signet's and the
        # Pilgrim's.
        game = dict(seven=["Plains", "Forest", "Sol Ring", "Avacyn's Pilgrim", "Llanowar Elves"],
                    draws=[HERD, "Arcane Signet"])
        stats = drawn_game(**game)
        self.assertEqual((turns(stats, MANA, 3), turns(stats, WHITE, 3), held(**game, last=2)),
                         ([2, 4, 7], [1, 2, 3], []))

    def test_a_summoning_sick_creature_makes_no_mana(self):
        # Llanowar Elves and Elvish Mystic ({G} each, "{T}: Add {G}.") beside
        # one Forest; a Plains drawn on turn 2. Turn 1: the Forest's {G} pays
        # the Elves (the module's order), which add nothing that turn: the
        # Mystic waits (1). Turn 2: Forest, Plains and the Elves (3) pay the
        # Mystic, which adds nothing: 3. Turn 3 (no land): Forest, Plains, the
        # Elves and the Mystic, 4. (Elves making mana the turn they enter would
        # cast both on turn 1 and give 4 on turn 2.)
        stats = drawn_game(["Forest", "Llanowar Elves", "Elvish Mystic"], draws=[HERD, "Plains"])
        self.assertEqual(turns(stats, MANA, 3), [1, 3, 4])

    def test_the_tapped_land_drop_figure_counts_only_the_land_drop(self):
        # run_simulation's turn-1/2 figure (etbTapped), one pinned game each.
        # (A) Turn 1 Temple Garden; turn 2 Forest, untapped, then Three Visits
        # puts Canopy Vista tapped (one basic out). (B) Turn 1 Temple Garden
        # and Sol Ring; turn 2 no land, Three Visits puts Canopy Vista tapped
        # (no basic out). Neither turn's land drop entered tapped: 0 and 0 in
        # both. (C) The seven hold Canopy Vista and Sol Ring: turn 1's land drop
        # is the Vista, tapped ("unless you control two or more basic lands":
        # none out); turn 2 has no land drop: 1 and 0. Beside each figure, the
        # lands out on turn 2, those tapped and the land drop, by place.
        cases = [([GARDEN, "Forest", VISITS], (0, 0), ([GARDEN, "Forest", VISTA], {2}, 1)),
                 ([GARDEN, "Sol Ring", VISITS], (0, 0), ([GARDEN, VISTA], {1}, None)),
                 ([VISTA, "Sol Ring"], (1, 0), ([VISTA], set(), None))]
        for seven, tapped, out in cases:
            with self.subTest(seven=seven):
                bottom = [VISTA] * (VISITS in seven)
                game = played(seven, last=2, bottom=bottom)
                self.assertEqual((drawn_game(seven, bottom=bottom)["tapped_land_turns"],
                                  (game.lands, game.tapped, game.land_drop)), ({1: tapped[0], 2: tapped[1]}, out))


class MulliganTests(unittest.TestCase):
    """The sources are the lands, the spell // land cards and, where the hand
    can cast them, the two rocks, Utopia Sprawl and the mana creatures. The
    first mulligan is free, the second one card to the bottom, and what is
    drawn then is kept."""

    # Six of the deck's spells, no source of mana, the dearest first.
    SPELLS = [HERD, "Sunscorch Regent", "Well of Lost Dreams", "Emiel the Blessed", "The Gaffer", "Soul Warden"]

    def kept(self, *hands):
        """The game kept off the deck's 99 cards, each shuffle an order of them
        that deals the next of these hands."""
        deals = iter(hands)
        land_set = {name for name in DECK if "Land" in METADATA[name]["type_line"]}

        def shuffle(library):
            hand = next(deals)
            for card in hand:
                library.remove(card)
            library.extend(reversed(hand))
        with patch.object(random, "shuffle", shuffle):
            game = sim.ENGINE.commander_mulligan(DECK, METADATA, land_set)
        self.assertEqual(sorted(game.library + game.hand), sorted(DECK))
        return game

    def test_which_hands_are_kept(self):
        # A hand that is not kept goes on to three Forests and four spells. Five
        # lands are kept, six not; a spell // land card is a source and no land
        # of the six. A Forest casts the creatures of {G} and Utopia Sprawl,
        # which enchants it, not a card of {2} or more; a Plains none of them.
        # Three Visits is no source.
        spells = self.SPELLS
        good = ["Forest"] * 3 + spells[:4]
        cases = [
            (["Plains"] * 5 + spells[:2], 0), (["Plains"] * 6 + [HERD], 1), (["Plains"] * 6 + ["Forest"], 1),
            (["Plains"] * 4 + [WITCH, BALA, HERD], 0), (["Plains"] * 3 + [WITCH, BALA] + spells[:2], 0),
            (["Plains"] * 5 + [WITCH, HERD], 0), (["Plains"] * 5 + [WITCH, BALA], 0),
            (["Windswept Heath", "Forest"] + spells[:5], 0), (["Forest", "Sol Ring"] + spells[:5], 0),
            (["Sol Ring", "Arcane Signet"] + spells[:5], 1), (["Forest"] + spells, 1),
            (["Forest", "Birds of Paradise", SPRAWL, VISITS, SAGE] + spells[:2], 0),
            (["Plains", "Birds of Paradise", SPRAWL, VISITS, SAGE] + spells[:2], 1),
            *((["Forest", card] + spells[:5], 0) for card in (
                SPRAWL, "Birds of Paradise", "Avacyn's Pilgrim", "Delighted Halfling", "Llanowar Elves",
                "Elvish Mystic", "Fyndhorn Elves")),
            *((["Forest", card] + spells[:5], 1) for card in (
                VISITS, "Arcane Signet", JADZIA, TENDER, SAGE, ELDER, BOVINE)),
        ]
        for hand, mulligans in cases:
            with self.subTest(hand=hand):
                game = self.kept(hand, good)
                self.assertEqual((game.mulligan_attempt, game.hand), (mulligans, good if mulligans else hand))

    def test_what_a_paid_mulligan_bottoms(self):
        # Two hands of seven lands, then the hand named, one card of it to the
        # library's bottom. The dearest card that is no source (mana values:
        # Storm Herd 10, Archangel of Thune 5, Three Visits and the Tender 2,
        # Birds 1; Plains cast neither creature), the first of two alike, before
        # a dearer source; with none, a hand of five lands and
        # both rocks gives up the real land the land drop would play last on
        # turn 1, neither spell // land card: Overgrown Farmland (tapped), else
        # Canyons ({C}, before Plaza of Heroes, of more kinds of mana), else the
        # Forest (one colour, the first by name).
        rocks = ["Sol Ring", "Arcane Signet"]
        cases = [
            (["Forest"] * 3 + ["Birds of Paradise", "Archangel of Thune", HERD, VISITS], HERD),
            (["Forest"] * 4 + ["Birds of Paradise", "Archangel of Thune", VISITS], "Archangel of Thune"),
            (["Plains"] * 5 + [VISITS, TENDER], VISITS), (["Plains"] * 5 + [TENDER, VISITS], TENDER),
            (["Plains"] * 5 + ["Sol Ring", "Birds of Paradise"], "Birds of Paradise"),
            (["Forest"] * 4 + [SAGE, SPRAWL, "Soul Warden"], "Soul Warden"),
            # Gathering Place, the one land, makes {G} on the turn it enters and
            # {C} after it. That {G} casts Avacyn's Pilgrim, whose {W} and the
            # {C} do not pay the Tender {1}{G}; the other four cost {W}.
            (["Gathering Place", "Avacyn's Pilgrim", TENDER, "Soul Warden", "Path to Exile", "Swords to Plowshares",
              "Enlightened Tutor"], TENDER),
            ([WITCH, BALA, "Forest", FARMLAND, CANYONS] + rocks, FARMLAND),
            ([WITCH, BALA, "Forest", TOWER, "Brushland"] + rocks, "Forest"),
            (["Forest", "Brushland", TOWER, FARMLAND, CANYONS] + rocks, FARMLAND),
            (["Forest", "Brushland", TOWER, "Gathering Place", CANYONS] + rocks, CANYONS),
            (["Forest", "Brushland", TOWER, "Plaza of Heroes", CANYONS] + rocks, CANYONS),
            (["Plains", "Brushland", TOWER, "Gathering Place", "Forest"] + rocks, "Forest"),
        ]
        for hand, bottom in cases:
            with self.subTest(hand=hand):
                game = self.kept(*[["Plains"] * 6 + ["Forest"]] * 2, hand)
                left = list(hand)
                left.remove(bottom)
                self.assertEqual((game.mulligan_attempt, game.hand, game.library[0], len(game.library)),
                                 (2, left, bottom, 93))


class CommanderTests(unittest.TestCase):

    def test_the_first_turn_that_pays_for_kwia(self):
        # {3}{G}{W}{W}, six lands on six turns, the sixth drawn on turn 6: with
        # {G} and {W}{W}; with one {W}; with no {G}; with a Tower for the {G}.
        cases = [(["Plains", "Plains", "Forest", CANYONS, TOWNSHIP], "Forest", [6]),
                 (["Plains", "Forest", "Forest", CANYONS, TOWNSHIP], "Forest", []),
                 (["Plains"] * 5, "Plains", []), (["Plains"] * 5, TOWER, [6])]
        for lands, sixth, want in cases:
            with self.subTest(lands=[*lands, sixth]):
                stats = drawn_game(lands, draws=[HERD] * 5 + [sixth])
                self.assertEqual((stats["commander_castable_turn"], turns(stats, "commander_by_turn", 10)),
                                 (want, [0] * 5 + [len(want)] * 5))


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop, and after
    each mana card the module pays for, from what is left of the turn's one
    pool plus the mana of what entered. Card texts: Kwia Vigorbloom
    {3}{G}{W}{W}; Arcane Signet {2}, "{T}: Add one mana of any color in your
    commander's color identity"; Sol Ring {1}, "{T}: Add {C}{C}"; Llanowar
    Elves {G}, "{T}: Add {G}" (summoning sick the turn it enters); Plains {W},
    Forest {G}. The land drop: Plains by name, the Forest for its new colour,
    then Plains by name again: Plains, Forest, Plains, Plains, Forest."""

    FIVE_LANDS = ["Plains", "Plains", "Plains", "Forest", "Forest"]

    def test_lands_that_pay_for_a_rock_do_not_also_cast_kwia(self):
        # Turn 5: five lands, Arcane Signet drawn. Before the Signet: 5 mana,
        # one short of Kwia. Two lands pay for the Signet: Plains, Forest,
        # Forest and the Signet's one mana, 4. Kwia is not castable on turn 5
        # and the turn's total is 5, not the 6 of lands and Signet together.
        stats = drawn_game(self.FIVE_LANDS, draws=[HERD] * 4 + ["Arcane Signet"])
        self.assertEqual((stats["mana_by_turn"][5], stats["commander_by_turn"][5]), ([5], 0))

    def test_the_rock_counts_from_the_next_turn(self):
        # Turn 6 (no land left in the hand): five lands and the Signet, 6 mana
        # with {G} and {W}{W}: Kwia is castable on turn 6.
        stats = drawn_game(self.FIVE_LANDS, draws=[HERD] * 4 + ["Arcane Signet"])
        self.assertEqual((stats["mana_by_turn"][6], stats["commander_castable_turn"]), ([6], [6]))

    def test_sol_ring_cast_off_one_land_casts_kwia_that_turn(self):
        # Turn 5: five lands, Sol Ring drawn. One Plains pays for it; Plains,
        # Plains, Forest, Forest and {C}{C} are 6, with {G}{W}{W}: Kwia is
        # castable on turn 5, and the turn's total is 6 (not 7: the Plains
        # that paid for Sol Ring is spent).
        stats = drawn_game(self.FIVE_LANDS, draws=[HERD] * 4 + ["Sol Ring"])
        self.assertEqual((stats["mana_by_turn"][5], stats["commander_castable_turn"]), ([6], [5]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # Turn 2: Plains, Plains, then Arcane Signet paid with both. After the
        # land drop: {W}{W}, no {G}; after the Signet: one mana of either. The
        # turn's record: 2 mana, 2 white (before the Signet), 1 green (after).
        stats = drawn_game(["Plains", "Plains", "Arcane Signet"])
        self.assertEqual((stats["mana_by_turn"][2], stats["w_by_turn"][2], stats["g_by_turn"][2]),
                         ([2], [2], [1]))

    def test_a_spell_castable_before_the_turn_s_mana_card_counts(self):
        # Turn 1: Forest, Llanowar Elves in the hand. After the land drop {G}
        # casts the Elves: the turn has a castable spell (it is the Elves),
        # though none is left in the hand once they are cast.
        stats = drawn_game(["Forest", "Forest", "Llanowar Elves"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Forest, then a Plains drawn on turn 2; Sol Ring drawn on turn 3
        # takes the Plains' {W}: {G}{C}{C} pays Somberwald Sage {2}{G}, not
        # The Gaffer {2}{W}. (The Forest, which stands first: the other way
        # round.)
        got = {spell: left_pays(sim, spell, 3, ["Forest", HERD], [HERD, "Plains", "Sol Ring"])
               for spell in ("Somberwald Sage", "The Gaffer")}
        self.assertEqual(got, {"Somberwald Sage": True, "The Gaffer": False})


class ManaOfOneColourTests(unittest.TestCase):
    """Transdimensional Bovine ({2}{G}): "{T}: Add two mana of any one color."
    Somberwald Sage ({2}{G}): "{T}: Add three mana of any one color. Spend this
    mana only to cast creature spells." The board of these games: Forest,
    Winding Canyons and Gavony Township ("{T}: Add {C}.") on turns 1 to 3, in
    that order (a land that makes a colour first, then the last by name); turn
    3 pays for the Sage or the Bovine, which makes its mana from turn 4."""

    LANDS = ["Forest", "Winding Canyons", "Gavony Township"]

    def castable(self, card, creatures, turn, metadata=METADATA):
        """Whether ``card`` counts as castable on ``turn``, with ``creatures``
        cast on turns 3, 4, ..., one a turn."""
        stats = drawn_game(self.LANDS + [card], draws=[HERD] * 2 + creatures, metadata=metadata)
        return stats["castable_spell_by_turn"][turn]

    def test_the_mana_of_one_card_pays_one_colour(self):
        # Turn 4 draws Elvish Mystic ({G}): the Forest pays it. Faeburrow
        # Elder ({1}{G}{W}) then asks {G} and {W} of the card's mana, which is
        # of one colour: it waits. Turn 5 adds the Mystic's {G}.
        # Bovine: turn 4, {G}{C}{C} and two, 5; turn 5, 6. Sage: 6, then 7.
        # (Were each mana of its own colour, the Elder would come out on turn
        # 4 and turn 5 have its {G}{W} too: 8 and 9.)
        for card, want in ((BOVINE, [1, 2, 3, 5, 6]), (SAGE, [1, 2, 3, 6, 7])):
            with self.subTest(card=card):
                stats = drawn_game(self.LANDS + [card, "Faeburrow Elder"], draws=[HERD] * 3 + ["Elvish Mystic"])
                self.assertEqual([stats["mana_by_turn"][t][0] for t in range(1, 6)], want)

    def test_the_sage_pays_for_creature_spells_alone(self):
        # Turn 4: {G}{C}{C} and the Sage's three. Sunscorch Regent ({3}{W}{W},
        # a creature): {W}{W} and one more off the Sage. Well of Lost Dreams
        # ({4}, an artifact) and Dawn of Hope ({1}{W}, an enchantment) have
        # {G}{C}{C} alone: three mana, none white. The Bovine's two pay for
        # any spell: {W}{W} of the Regent's five, one of the Well's four, the
        # Hope's {W}.
        cases = {(SAGE, "Sunscorch Regent"): 1, (SAGE, "Well of Lost Dreams"): 0, (SAGE, "Dawn of Hope"): 0,
                 (BOVINE, "Sunscorch Regent"): 1, (BOVINE, "Well of Lost Dreams"): 1, (BOVINE, "Dawn of Hope"): 1}
        self.assertEqual({case: self.castable(case[1], [case[0]], 4) for case in cases}, cases)

    def test_the_sage_pays_for_kwia(self):
        # Turn 4: Kwia Vigorbloom ({3}{G}{W}{W}, a creature): {G} off the
        # Forest, {W}{W} and {1} off the Sage, {C}{C}.
        stats = drawn_game(self.LANDS + [SAGE])
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (3, 4)], stats["commander_castable_turn"]),
                         ([3, 6], [4]))

    def test_the_sage_pays_for_no_search(self):
        # Winding Canyons, Gavony Township, and Gathering Place ({C}; {G} or
        # {W} only on the turn it entered or with a basic land) drawn on turn
        # 3: its {G} casts the Sage. Turn 4: {C}{C}{C} and the Sage's three,
        # 6. Three Visits ({1}{G}, a sorcery), drawn then, has no {G}: it
        # waits, and turn 5 has 6 again (were it cast, Temple Garden, no basic
        # land, would make 7). Kwia ({3}{G}{W}{W}) is payable on no turn: the
        # Sage's mana alone has a colour, and it is one colour.
        stats = drawn_game(["Winding Canyons", "Gavony Township", SAGE],
                           draws=[HERD, HERD, "Gathering Place", "Three Visits"], bottom=["Temple Garden"])
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (3, 4, 5)], stats["commander_castable_turn"]),
                         ([3, 6, 6], []))

    def test_the_sage_pays_for_no_aura(self):
        # The same three lands and the Sage. Turn 4: Canopy Vista, a Forest,
        # enters tapped (no basic land out): {C}{C}{C} and the Sage's three, 6.
        # Utopia Sprawl ({G}, an enchantment) has no {G}: it waits for the
        # Vista's on turn 5, 7 at that turn's first point, and adds its {W}
        # from turn 6: 8. (Cast on turn 4 it would make turn 5 have 8.)
        stats = drawn_game(["Winding Canyons", "Gavony Township", SAGE, "Utopia Sprawl"],
                           draws=[HERD, HERD, "Gathering Place", "Canopy Vista"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (3, 4, 5, 6)], [3, 6, 7, 8])

    def test_the_sage_pays_for_no_rock(self):
        # Forest, Plains, Plains, the Sage on turn 3. Turn 4 draws Arcane
        # Signet ({2}, an artifact): two of the three lands pay it, and the
        # third and the Signet are two mana for Well of Lost Dreams ({4}, an
        # artifact). (Did the Sage pay for the Signet, the lands and the Signet
        # would be the Well's four.) Turn 5: three lands and the Signet cast it.
        hand, draws = ["Forest", "Plains", "Plains", SAGE], [HERD] * 3 + ["Arcane Signet"]
        self.assertEqual([left_pays(sim, "Well of Lost Dreams", turn, hand, draws) for turn in (4, 5)], [False, True])

    def test_both_in_one_pool_are_each_of_one_colour(self):
        # Sage on turn 3, Bovine on turn 4 ({G} off the Forest). Turn 5:
        # {G}{C}{C}, three of one colour and two of one colour. A made-up spell
        # of coloured symbols alone, beside them:
        # {W}{W}{G}{G}{G}{G}: white off the Bovine, green off the Sage and the
        # Forest. {W}{W}{W}{G}{G}{G}: the other way round. Five {W} and a {G}:
        # both white. {W}{W}{W}{W}{G}{G}: four {W} take both cards, and the
        # Forest alone is green (were each mana of its own colour, one of the
        # five would be the second {G}). A sorcery has {G}{C}{C} and the
        # Bovine's two: {W}{W} beside the Forest's {G}, never three {W}, nor a
        # {W} and two {G}.
        cases = {("Creature", "{W}{W}{G}{G}{G}{G}"): 1, ("Creature", "{W}{W}{W}{G}{G}{G}"): 1,
                 ("Creature", "{W}{W}{W}{W}{W}{G}"): 1, ("Creature", "{W}{W}{W}{W}{G}{G}"): 0,
                 ("Sorcery", "{2}{W}{W}{G}"): 1, ("Sorcery", "{W}{W}{W}"): 0, ("Sorcery", "{W}{G}{G}"): 0}
        got = {}
        for type_line, cost in cases:
            metadata = {**METADATA, "Probe": {"type_line": type_line, "mana_cost": cost, "colors": ["W", "G"]}}
            got[type_line, cost] = self.castable("Probe", [SAGE, BOVINE], 5, metadata)
        self.assertEqual(got, cases)

    def test_what_their_mana_pays_of_wooded_bastion(self):
        # "{T}: Add {C}. / {G/W}, {T}: Add {G}{G}, {G}{W}, or {W}{W}.", in the
        # Township's place. Turn 3: the Forest's {G} pays the Bastion, whose two
        # and {C} cast the Sage or the Bovine. Turn 4, beside {G} and {C}, for a
        # made-up spell. The Bovine's {W} pays the Bastion: {G}{W}, {W}{W}, and
        # the Forest's {G}: {W}{W}{W}{G}. The Sage's pays no ability: a creature
        # has {W}{W}{W} and, the Forest paying the Bastion, any two of {G} and
        # {W}; a sorcery those two alone, no third.
        cases = {(BOVINE, "Sorcery", "{G}{W}{W}"): 1, (BOVINE, "Sorcery", "{W}{W}{W}{G}"): 1,
                 (SAGE, "Creature", "{W}{W}{W}{G}{G}"): 1,
                 (SAGE, "Sorcery", "{G}{W}"): 1, (SAGE, "Sorcery", "{G}{W}{W}"): 0}
        got = {}
        for card, type_line, cost in cases:
            metadata = {**METADATA, "Probe": {"type_line": type_line, "mana_cost": cost, "colors": ["W", "G"]}}
            stats = drawn_game(["Forest", "Winding Canyons", "Wooded Bastion", "Probe"], draws=[HERD] * 2 + [card],
                               metadata=metadata)
            got[card, type_line, cost] = stats["castable_spell_by_turn"][4]
        self.assertEqual(got, cases)


class LegendaryManaTests(unittest.TestCase):
    """Plaza of Heroes: "{T}: Add {C}." and "{T}: Add one mana of any color.
    Spend this mana only to cast a legendary spell." Delighted Halfling ({G}):
    the same two abilities. A colour, {G} or {W} here, for a legendary spell;
    {C} for any other."""

    def test_a_colour_for_a_legendary_spell_alone(self):
        # Turn 2: the Forest's {G} and the card's mana. Ajani Resolute
        # ({1}{W}, a Legendary Planeswalker): its {W}. Ajani's Pridemate
        # ({1}{W}, not legendary): {G}{C}, no {W}. (Turn 1's castable spell is
        # the Halfling itself.) The colour figures count a mana of either
        # colour all the same: {W} 1, {G} 2.
        cases = {("Delighted Halfling", "Ajani Resolute"): [1, 1], ("Delighted Halfling", "Ajani's Pridemate"): [1, 0],
                 ("Plaza of Heroes", "Ajani Resolute"): [0, 1], ("Plaza of Heroes", "Ajani's Pridemate"): [0, 0]}
        for (card, spell), castable in cases.items():
            with self.subTest(card=card, spell=spell):
                stats = drawn_game(["Forest", card, spell])
                self.assertEqual(([stats["castable_spell_by_turn"][t] for t in (1, 2)], stats["w_by_turn"][2],
                                  stats["g_by_turn"][2]), (castable, [1], [2]))

    def test_the_mana_cards_plaza_of_heroes_pays_for(self):
        # The other land and the Plaza, one a turn. The Forest comes first (the
        # land drop reads the Plaza as {C}) and pays Llanowar Elves ({G}) on
        # turn 1: 1, then two lands and the Elves, 3 (the Plaza first: 1, 2,
        # 3). The Plaza, then Winding Canyons ({C}): Jadzia Dax ({1}{G},
        # legendary) is cast on turn 2, Bloom Tender ({1}{G}) never; Arcane
        # Signet ({2}) on turn 2; Three Visits ({1}{G}, a sorcery) never
        # (Temple Garden would make 3 on turn 3). Canopy Vista, a Forest,
        # enters tapped after the Plaza: Utopia Sprawl ({G}, an enchantment)
        # waits for its {G}, on turn 3 (cast on turn 2 it would add {W} on turn
        # 3: 3).
        cases = [("Forest", "Llanowar Elves", [1, 3, 3]), ("Winding Canyons", "Jadzia Dax, Living Legacy", [1, 2, 3]),
                 ("Winding Canyons", "Bloom Tender", [1, 2, 2]), ("Winding Canyons", "Arcane Signet", [1, 2, 3]),
                 ("Winding Canyons", "Three Visits", [1, 2, 2]), ("Canopy Vista", "Utopia Sprawl", [1, 1, 2])]
        for land, card, want in cases:
            with self.subTest(card=card):
                stats = drawn_game(["Plaza of Heroes", land, card], bottom=["Temple Garden"])
                self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], want)

    def test_plaza_of_heroes_is_played_as_a_land_of_no_colour(self):
        # Turns 1 to 3's mana and castable spells beside Liliana the Faultless
        # ({W}, legendary, never cast by the module). Overgrown Farmland enters
        # tapped with fewer than two other lands out: the Plaza first, and its
        # {W} pays; turn 2 the Farmland, tapped; turn 3 both. A Forest is
        # played before the Plaza: no {W} until turn 2 (a floor: the Plaza
        # first would pay on turn 1).
        cases = {"Overgrown Farmland": ([1, 1, 2], [1, 1, 1]), "Forest": ([1, 2, 2], [0, 1, 1])}
        for land, want in cases.items():
            with self.subTest(land=land):
                stats = drawn_game([land, "Plaza of Heroes", "Liliana the Faultless"])
                self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2, 3)],
                                  [stats["castable_spell_by_turn"][t] for t in (1, 2, 3)]), want)

    def test_it_pays_generic_before_a_colour(self):
        # Turn 1: the Forest pays Llanowar Elves. Turn 2: the Plaza, the Forest
        # and the Elves; Sol Ring, drawn then, takes the Plaza's {C} for its
        # {1}, so two {G} pay Elvish Mystic and Fyndhorn Elves ({G} each): 4 at
        # most, {G}{G}{C}{C}. Turn 3: two lands, {C}{C} and three creatures, 7
        # (6, had a {G} paid for the Ring).
        stats = drawn_game(["Plaza of Heroes", "Forest", "Llanowar Elves", "Elvish Mystic", "Fyndhorn Elves"],
                           draws=[HERD, "Sol Ring"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [1, 4, 7])

    def test_it_pays_for_kwia(self):
        # Kwia Vigorbloom ({3}{G}{W}{W}) is legendary. Six lands on turn 6, one
        # Plains and the Plaza for {W}{W}, the Forest for {G}. A made-up
        # creature of the same cost, not legendary, has one {W}: not castable.
        lands = ["Plaza of Heroes", "Plains", "Forest", "Winding Canyons", "Gavony Township"]
        metadata = {**METADATA, "Probe": {"type_line": "Creature", "mana_cost": "{3}{G}{W}{W}", "colors": ["W", "G"]}}
        stats = drawn_game(lands + ["Probe"], draws=[HERD] * 5 + ["Forest"], metadata=metadata)
        self.assertEqual((stats["commander_castable_turn"], stats["castable_spell_by_turn"][6]), ([6], 0))


class LandEntryTests(unittest.TestCase):
    """Every land has an entry; a land with no entry stops the run. Card
    texts: Winding Canyons and Gavony Township "{T}: Add {C}."; Plains adds
    {W}, Forest {G}."""

    def test_a_colourless_land_still_makes_colourless(self):
        # Plains, Forest, then the colourless land on turn 3: three mana, one
        # {W} and one {G}.
        for land in ("Winding Canyons", "Gavony Township"):
            with self.subTest(land=land):
                stats = one_game(["Plains", "Forest", land])
                self.assertEqual((stats["mana_by_turn"][3], stats["w_by_turn"][3], stats["g_by_turn"][3]),
                                 ([3], [1], [1]))

    def test_a_fetch_land_goes_as_the_land_it_finds_by_its_own_name(self):
        # Windswept Heath finds the library's one Plains: before the Forest,
        # one colour each, by the Heath's name.
        stats = one_game(["Windswept Heath", "Forest"], bottom=["Plains"])
        self.assertEqual([(stats["w_by_turn"][turn], stats["g_by_turn"][turn]) for turn in (1, 2)],
                         [([1], [0]), ([1], [1])])

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under fifteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module, instead of reading
        # it as colourless. (Every land of the deck is played through the run
        # by the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_perpetual_bloom: .*Probe Land"):
            one_game(["Forest"] * 3, metadata=metadata, bottom=["Probe Land"])


class HybridCostTests(unittest.TestCase):
    MIKEY = "Mikey & Leo, Chaos & Order"   # {G/W}{G/W}: each symbol is one mana, green or white

    def castable(self, lands, card, metadata=METADATA):
        """Whether ``card`` is castable off these lands, one a turn, on the
        turn the last one comes out."""
        return drawn_game([card], draws=lands, metadata=metadata)[CASTABLE][len(lands)]

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        self.assertEqual(METADATA[self.MIKEY]["mana_cost"], "{G/W}{G/W}")
        cases = [
            (["Forest", "Plains"], 1), (["Forest", "Forest"], 1), (["Plains", "Plains"], 1), ([TOWER, CANYONS], 0),
            ([CANYONS, TOWNSHIP], 0), (["Forest"], 0), ([CANYONS, TOWNSHIP, CANYONS, "Forest"], 0),
            ([CANYONS, "Forest", "Plains"], 1),
        ]
        for lands, want in cases:
            with self.subTest(lands=lands):
                self.assertEqual(self.castable(lands, self.MIKEY), want)

    def test_a_hybrid_cost_counts_toward_the_total(self):
        self.assertEqual(sim.ENGINE.parse_mana_cost("{G/W}{G/W}")["total"], 2)
        self.assertEqual(sim.ENGINE.parse_mana_cost("{1}{G/W}")["total"], 2)

    def test_hybrid_and_coloured_pips_share_the_pool(self):
        # A made-up {G}{G/W} creature needs a {G} and one more green or white.
        metadata = {**METADATA, "Probe": {"type_line": "Creature", "mana_cost": "{G}{G/W}"}}
        cases = [(["Forest", "Plains"], 1), (["Plains", "Plains"], 0), (["Forest", CANYONS], 0)]
        self.assertEqual([(lands, self.castable(lands, "Probe", metadata)) for lands, _ in cases], cases)


if __name__ == "__main__":
    unittest.main()
