"""scripts/mana_simulation_scorched_orbit.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-09) and, for the cards this module reads as floors, off its stated
readings (its docstring): the enters-tapped conditions of the lands, Yavimaya,
Cradle of Growth's Forest grant, Urza's Saga's three turns of {C}, the land
searches, Harrow read net of its sacrifice, the lands never played, the mana
creatures whose mana is not read,
and a hybrid cost (Deathrite Shaman's {B/G}, a card the deck held until swap
round 1 of 2026-12-10, its text still in the card data).

The games are worked by hand with the land drop's order: a land that enters
untapped, then the most colours that no land out makes, then the most colours,
then the later name; beside Yavimaya, which makes every land a Forest, {G}
counts for each. Generic mana takes {C} first, then mana of one colour in the
order W, U, B, R, G, then wider mana.
"""

import copy
import importlib
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_mana_simulation_mana_cards import left_pays

sim = importlib.import_module("scripts.mana_simulation_scorched_orbit")
import mana_engine_lib

ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "scorched-orbit" / "deck.json").read_text())
FILLER = "Beast Within"   # an instant: never a land drop or a mana card here
YAVIMAYA, SAGA, WOODLAND, PASSAGE = "Yavimaya, Cradle of Growth", "Urza's Saga", "Shifting Woodland", "Fabled Passage"
GROUND, TOMB, CRYPT = "Stomping Ground", "Overgrown Tomb", "Blood Crypt"
TOWER, PROVING_GROUND = "Command Tower", "Ziatora's Proving Ground"
LORE, VISITS, FARSEEK, DEVICE, HARROW = "Nature's Lore", "Three Visits", "Farseek", "Genesis Device", "Harrow"
BIRDS = "Birds of Paradise"
NEVER_PLAYED = {"Glacial Chasm", "Lotus Field"}
LANDS = {name for name, card in METADATA.items() if "Land" in card.get("type_line", "").split("//")[0]} - NEVER_PLAYED


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation, one game, the shuffle pinned: ``seven`` is the opening
    hand and ``rest`` the library, drawn from its end."""
    order = list(rest) + list(seven)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


COLOSSUS = "Bygone Colossus"   # {9}: a filler no turn here can cast, so it never counts as a castable spell


def dealt(seven, draws=(), bottom=()):
    """The library, from its bottom, of a game whose opening hand is ``seven``,
    held in that order and padded with the filler, whose turns 1, 2, ... draw
    ``draws`` and then fillers, and which has ``bottom`` under all of these (no
    draw reaches it)."""
    return [*bottom, *[COLOSSUS] * (15 - len(draws)), *reversed(draws),
            *[COLOSSUS] * (7 - len(seven)), *reversed(seven)]


def drawn_game(seven, draws=(), bottom=()):
    """run_simulation over that one game. Every deal is this one, so a hand
    that is mulliganed comes back, less the card a paid mulligan bottoms."""
    order = dealt(seven, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), METADATA, 1)


def kept(seven, draws=(), bottom=(), last=1):
    """The same game itself after turns 1 to ``last``: which lands are out, what
    the hand holds and the points of the turn are in no figure of the record."""
    order = dealt(seven, draws, bottom)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        game = sim.ENGINE.commander_mulligan(list(order), METADATA, {*order} & LANDS)
    for turn in range(1, last + 1):
        game.play_turn(turn)
    return game


def lands(game):
    """The lands out, in the order they came, those that came tapped this turn
    marked."""
    return [f"{name} (tapped)" if i in game.tapped else name for i, name in enumerate(game.lands)]


def held(game):
    """The hand but for its fillers."""
    return [card for card in game.hand if card != COLOSSUS]


def pools(game):
    """The mana of each point of the last turn, each mana by what it can be, in
    the order the turn's pool holds them."""
    return [["".join(symbol for symbol in "WUBRGC" if mana & mana_engine_lib.BIT[symbol]) for mana in point.pools[0]]
            for point in game.points]


def points(game):
    """The same, each point's mana sorted."""
    return [sorted(pool) for pool in pools(game)]


class LandReadingTests(unittest.TestCase):
    # Every land the deck plays: what it makes, off its text, and whether it
    # enters tapped as the first land of the game. "Pay 2 life" is free, the
    # table has four players, and any color is one of the commander's three.
    # The fetch lands are in FetchLandTests.
    READINGS = {
        "Swamp": "B", "Mountain": "R", "Forest": "G",
        "Stomping Ground": "RG", "Overgrown Tomb": "BG", "Blood Crypt": "BR",
        "Undergrowth Stadium": "BG", "Spire Garden": "RG", "Luxury Suite": "BR", "Nurturing Peatland": "BG",
        "Command Tower": "BRG", "City of Brass": "BRG",
        "Boseiju, Who Endures": "G", "Yavimaya, Cradle of Growth": "G",
        "Strip Mine": "C", "Command Beacon": "C", "Urza's Saga": "C"}
    TAPPED = {
        "Ziatora's Proving Ground": "BRG",                  # "This land enters tapped."
        "Bojuka Bog": "B", "Dakmor Salvage": "B", "Field of the Dead": "C",
        "Shifting Woodland": "G"}                           # "unless you control a Forest"

    def test_the_readings_are_of_the_lands_the_deck_plays(self):
        # What no game shows: a land of the deck with no row in the tables
        # above, nor in FetchLandTests', which every game built from them would
        # leave out.
        named = {entry["name"] for entry in DECK["decklist"]}
        self.assertEqual({*self.READINGS, *self.TAPPED, *FetchLandTests.FINDS}, named & LANDS)

    def test_what_each_land_makes_alone(self):
        # The land and Sol Ring in the kept seven. Turn 1 plays the land; the
        # first point of turn 2 is the land's mana, and Sol Ring's {C}{C} if
        # the land was there to pay for it on turn 1.
        for name, made in {**self.READINGS, **self.TAPPED}.items():
            with self.subTest(land=name):
                tapped = name in self.TAPPED
                self.assertEqual(
                    (lands(kept([name, "Sol Ring"])), points(kept([name, "Sol Ring"], last=2))[0]),
                    ([f"{name} (tapped)" if tapped else name], sorted([made] + ["C", "C"] * (not tapped))))

    def test_what_each_land_makes_beside_yavimaya(self):
        # "Each land is a Forest in addition to its other land types.": {G}
        # beside its own colours, and {G} alone for a land of {C}, which no
        # cost of the deck asks for. The land on turn 1, Yavimaya, drawn on
        # turn 2, then: both out on turn 3, untapped. Urza's Saga is no land
        # out by then, though its last mana is in that point (UrzasSagaTests).
        beside = {"B": "BG", "R": "RG", "G": "G", "RG": "RG", "BG": "BG", "BR": "BRG", "BRG": "BRG", "C": "G"}
        for name, made in {**self.READINGS, **self.TAPPED}.items():
            if name in (YAVIMAYA, SAGA):
                continue
            with self.subTest(land=name):
                game = kept([name, "Sol Ring"], [COLOSSUS, YAVIMAYA], last=3)
                self.assertEqual((game.lands, points(game)[0]),
                                 ([name, YAVIMAYA], sorted([beside[made], "G", "C", "C"])))


class YavimayaTests(unittest.TestCase):
    """"Each land is a Forest in addition to its other land types.": while
    Yavimaya is on the battlefield each land there can tap for {G}."""

    def test_a_colourless_land_beside_yavimaya_pays_generic_before_a_swamp(self):
        # Beside Yavimaya, Strip Mine, Command Beacon and Field of the Dead
        # ("{T}: Add {C}.") each make {C} or {G}: no colour but green, where
        # the Swamp makes {B} or {G}. Generic mana takes {C}, then mana of one
        # colour, before wider mana, so either way one of them pays it before
        # the Swamp. Yavimaya (one colour, its name after the Swamp's), the
        # Swamp, Strip Mine, Command Beacon and the Field (tapped) on turns 1
        # to 5. Turn 6 draws Nature's Lore ({1}{G}): Yavimaya, the first land
        # of green alone, pays {G} and Strip Mine {1}. Left: the Swamp, the
        # Beacon and the Field; the Lore puts out Stomping Ground, untapped:
        # {B}, {G}, {G} and {R} pay Hearthhull's {1}{B}{R}{G} on turn 6. No
        # land makes {R} before it. (With {1} taken from the Swamp no {B} is
        # left: turn 7.)
        self.assertEqual(METADATA["Nature's Lore"]["mana_cost"], "{1}{G}")
        stats = drawn_game([YAVIMAYA, "Swamp", "Strip Mine", "Command Beacon", "Field of the Dead"],
                           draws=[COLOSSUS] * 5 + ["Nature's Lore"], bottom=["Stomping Ground"])
        self.assertEqual(stats["commander_castable_turn"], [6])

    def test_a_colourless_land_beside_yavimaya_pays_a_green_cost(self):
        # Strip Mine and Command Beacon on turns 1 and 2: no green, nothing is
        # cast. Yavimaya, drawn on turn 3: three green mana. Farseek ({1}{G})
        # takes two, a Swamp comes tapped, and the third casts Birds of
        # Paradise ({G}). Of their own the three lands make one {G}, and the
        # Birds stay in the hand.
        game = kept(["Strip Mine", "Command Beacon", FARSEEK, BIRDS], [COLOSSUS] * 2 + [YAVIMAYA], ["Swamp"], last=3)
        self.assertEqual((held(game), points(game)), ([], [["G", "G", "G"], ["G"], []]))

    def test_every_land_ranks_with_its_green(self):
        # Turn 1: Yavimaya, a later name than the Swamp's. Turn 2 draws
        # Stomping Ground, whose {R} is new, as the Swamp's {B} is; beside
        # Yavimaya the Swamp too has two colours, {B} and {G}, and the later
        # name: the Swamp. (Without her green, one: Stomping Ground.) Turn 3:
        # Stomping Ground.
        # Command Beacon, {G} beside her as Boseiju, goes before it by name.
        game = kept([YAVIMAYA, "Swamp"], [COLOSSUS, GROUND], last=3)
        self.assertEqual(lands(game), [YAVIMAYA, "Swamp", GROUND])
        self.assertEqual(lands(kept([YAVIMAYA, "Boseiju, Who Endures", "Command Beacon"], last=3)),
                         [YAVIMAYA, "Command Beacon", "Boseiju, Who Endures"])


class LandEntryConditionTests(unittest.TestCase):
    """The two lands that read the lands out as they enter."""

    def test_shifting_woodland_after_each_land(self):
        # "This land enters tapped unless you control a Forest." The other
        # land and Sol Ring in the kept seven, the Woodland drawn on turn 2.
        # A Forest: the lands with that type; Yavimaya, by her own text; and
        # what a fetch land found, where it is one.
        forests = {"Forest", "Stomping Ground", "Overgrown Tomb", "Ziatora's Proving Ground", YAVIMAYA}
        for name in {**LandReadingTests.READINGS, **LandReadingTests.TAPPED}:
            if name == WOODLAND:
                continue
            with self.subTest(land=name):
                game = kept([name, "Sol Ring"], [COLOSSUS, WOODLAND], last=2)
                self.assertEqual(lands(game), [name, WOODLAND if name in forests else f"{WOODLAND} (tapped)"])
        for found, second in ((TOMB, WOODLAND), ("Swamp", f"{WOODLAND} (tapped)")):
            with self.subTest(found=found):
                self.assertEqual(lands(kept(["Marsh Flats"], [COLOSSUS, WOODLAND], [found], last=2)), [found, second])

    def test_fabled_passage_counts_the_lands_out(self):
        # "Then if you control four or more lands, untap that land.": the
        # basic it found among them, so three others. Swamp and Mountain, then
        # the Passage's Swamp on turn 3: tapped; Swamp, Mountain and Forest,
        # then the Passage's on turn 4: untapped.
        self.assertEqual(
            (lands(kept(["Swamp", "Mountain"], [COLOSSUS] * 2 + [PASSAGE], ["Swamp"], last=3)),
             lands(kept(["Swamp", "Mountain", "Forest"], [COLOSSUS] * 3 + [PASSAGE], ["Swamp"], last=4))),
            (["Swamp", "Mountain", "Swamp (tapped)"], ["Swamp", "Mountain", "Forest", "Swamp"]))


class FetchLandTests(unittest.TestCase):
    """The eight fetch lands: the land each finds is out in its place."""

    FINDS = {
        "Verdant Catacombs": ["Swamp", "Forest", GROUND, TOMB, CRYPT, PROVING_GROUND],      # "a Swamp or Forest card"
        "Wooded Foothills": ["Mountain", "Forest", GROUND, TOMB, CRYPT, PROVING_GROUND],    # "a Mountain or Forest"
        "Bloodstained Mire": ["Swamp", "Mountain", GROUND, TOMB, CRYPT, PROVING_GROUND],    # "a Swamp or Mountain"
        "Windswept Heath": ["Forest", GROUND, TOMB, PROVING_GROUND],                        # "a Forest or Plains"
        "Marsh Flats": ["Swamp", TOMB, CRYPT, PROVING_GROUND],                              # "a Plains or Swamp"
        "Prismatic Vista": ["Swamp", "Mountain", "Forest"],                                 # "a basic land card"
        PASSAGE: ["Swamp", "Mountain", "Forest"],                                           # the same
        "Riveteers Overlook": ["Swamp", "Mountain", "Forest"]}         # "a basic Swamp, Mountain, or Forest card"

    def test_which_lands_each_finds_and_how_they_enter(self):
        # One land at the library's bottom, the fetch land turn 1's drop.
        # Ziatora's Proving Ground enters tapped by its own text, what Fabled
        # Passage and Riveteers Overlook find by theirs. Undergrowth Stadium has
        # no basic land type.
        basics = self.FINDS[PASSAGE]
        for fetch, found in self.FINDS.items():
            with self.subTest(fetch=fetch):
                out = {land: lands(kept([fetch], bottom=[land]))
                       for land in (*basics, GROUND, TOMB, CRYPT, PROVING_GROUND, "Undergrowth Stadium")}
                self.assertEqual({land: came for land, came in out.items() if came},
                                 {land: [f"{land} (tapped)" if land == PROVING_GROUND
                                         or fetch in (PASSAGE, "Riveteers Overlook") else land] for land in found})
        # The Overlook's stays tapped as the fourth land too.
        self.assertEqual(lands(kept(["Swamp"] * 3, [COLOSSUS] * 3 + ["Riveteers Overlook"], ["Forest"], last=4))[-1],
                         "Forest (tapped)")

    def test_which_of_them_it_finds(self):
        # Untapped, then the most colours that no land out makes, then one that
        # costs no life (Overgrown Tomb costs 2), then the later name.
        for out, library, found in (([], ["Swamp", "Forest", TOMB, PROVING_GROUND], TOMB),
                                    (["Swamp"], ["Swamp", TOMB, "Forest", PROVING_GROUND], "Forest"),
                                    (["Swamp", "Mountain", "Forest"], ["Swamp", "Forest", TOMB], "Swamp")):
            for bottom in (library, library[::-1]):
                with self.subTest(out=out, bottom=bottom):
                    draws = [COLOSSUS] * len(out) + ["Verdant Catacombs"]
                    self.assertEqual(lands(kept(out, draws, bottom, last=len(draws)))[-1], found)


class LandDropTests(unittest.TestCase):
    # Every land as turn 1 plays it, the first before the last: untapped of
    # three colours, of two, of one, of {C}; tapped of three, of one, of {C};
    # the fetch lands, with nothing to find. Among equals the later name.
    ORDER = [TOWER, "City of Brass",
             "Undergrowth Stadium", GROUND, "Spire Garden", TOMB, "Nurturing Peatland", "Luxury Suite", CRYPT,
             YAVIMAYA, "Swamp", "Mountain", "Forest", "Boseiju, Who Endures",
             SAGA, "Strip Mine", "Command Beacon",
             PROVING_GROUND, WOODLAND, "Dakmor Salvage", "Bojuka Bog", "Field of the Dead",
             "Wooded Foothills", "Windswept Heath", "Verdant Catacombs", "Riveteers Overlook", "Prismatic Vista",
             "Marsh Flats", PASSAGE, "Bloodstained Mire"]

    def test_every_land_before_the_next_of_the_order(self):
        # Each two neighbours in one hand, held in either order: the first is
        # turn 1's land.
        self.assertEqual(sorted(self.ORDER), sorted({entry["name"] for entry in DECK["decklist"]} & LANDS))
        for first, second in zip(self.ORDER, self.ORDER[1:]):
            for hand in ([first, second], [second, first]):
                with self.subTest(hand=hand):
                    game = kept(hand)
                    self.assertEqual((held(game), game.lands),
                                     ([second], [] if first in self.ORDER[-8:] else [first]))

    def test_the_two_conditional_lands_where_they_enter_untapped(self):
        # Shifting Woodland beside Stomping Ground, a Forest: after the Swamp,
        # whose {B} is new, and before the Mountain by name. Fabled Passage,
        # whose Swamp would enter tapped, waits for the lands of {C}; on turn 4
        # it goes before Boseiju, drawn, by its own name.
        self.assertEqual(lands(kept(["Mountain", WOODLAND, "Swamp", GROUND], last=4)),
                         [GROUND, "Swamp", WOODLAND, "Mountain"])
        self.assertEqual(lands(kept([PASSAGE, "Strip Mine", "Command Beacon", TOWER],
                                    [COLOSSUS] * 3 + ["Boseiju, Who Endures"], ["Swamp"], last=5)),
                         [TOWER, "Strip Mine", "Command Beacon", "Swamp", "Boseiju, Who Endures"])

    def test_a_fetch_land_goes_as_the_land_it_finds_by_its_own_name(self):
        # The Vista's Mountain after the Tower, of three colours, and before
        # Dakmor Salvage, tapped; after a Swamp and before a Forest by name.
        self.assertEqual(lands(kept(["Dakmor Salvage", "Prismatic Vista", TOWER], bottom=["Mountain"], last=3)),
                         [TOWER, "Mountain", "Dakmor Salvage (tapped)"])
        for basic, want in (("Swamp", ["Swamp", "Mountain"]), ("Forest", ["Mountain", "Forest"])):
            with self.subTest(basic=basic):
                self.assertEqual(lands(kept(["Prismatic Vista", basic], bottom=["Mountain"], last=2)), want)

    def test_an_untapped_land_of_no_colour_before_a_tapped_one_of_three(self):
        # City of Brass, of three colours, Blood Crypt of two, the Forest of
        # one, Strip Mine, then Ziatora's Proving Ground.
        self.assertEqual(lands(kept([PROVING_GROUND, "Strip Mine", "Forest", CRYPT, "City of Brass"], last=5)),
                         ["City of Brass", CRYPT, "Forest", "Strip Mine", f"{PROVING_GROUND} (tapped)"])

    def test_tapped_lands_in_the_same_order(self):
        # The Proving Ground, of three colours, Dakmor Salvage and Bojuka Bog,
        # of one (the later name first), Field of the Dead.
        self.assertEqual(lands(kept(["Field of the Dead", "Bojuka Bog", "Dakmor Salvage", PROVING_GROUND], last=4)),
                         [PROVING_GROUND, "Dakmor Salvage", "Bojuka Bog", "Field of the Dead (tapped)"])

    def test_a_land_drop_that_enters_tapped_makes_no_mana_that_turn(self):
        # The kept seven: Dakmor Salvage and Bojuka Bog ("This land enters
        # tapped.", each {B}) and five fillers. Dakmor Salvage on turn 1 (no
        # mana), Bojuka Bog on turn 2 (one, the Salvage's), both on turn 3;
        # each turn's land drop entered tapped.
        stats = pinned_game(["Dakmor Salvage", "Bojuka Bog"] + [FILLER] * 5)
        self.assertEqual(([stats["mana_by_turn"][t] for t in (1, 2, 3)], stats["tapped_land_turns"]),
                         ([[0], [1], [2]], {1: 1, 2: 1}))


class UrzasSagaTests(unittest.TestCase):
    """Urza's Saga: "As this Saga enters and after your draw step, add a lore
    counter. Sacrifice after III." and, chapter I, "{T}: Add {C}.". On its third
    turn it is tapped while chapter III waits to resolve, and sacrificed before
    a land can be played; that {C} is there for the turn."""

    def test_urzas_saga_makes_colourless_on_three_turns_then_is_gone(self):
        # The kept seven hold a Forest and Urza's Saga. Turn 1: the Forest
        # (one colour; the Saga none): 1. Turn 2: the Saga, chapter
        # I's "{T}: Add {C}.": 2. Turn 3: chapter II, the Saga still taps for
        # {C}: 2. Turn 4: chapter III; tapped once more, then sacrificed: 2.
        # Turn 5: the Forest alone, 1.
        stats = drawn_game(["Forest", "Urza's Saga"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3, 4, 5)], [1, 2, 2, 2, 1])

    def test_the_saga_gone_is_no_land_for_fabled_passage(self):
        # Turn 1: the Saga, whose {C} pays for Sol Ring: {C}{C}. Turn 2: the
        # Swamp drawn: 4. Turn 3: the Saga's {C} once more, and it is gone; the
        # Mountain: 5. Turn 4: Fabled Passage's Forest beside two lands, tapped: 4.
        # (With the Saga still counted it is the fourth land, untapped: 5.)
        # Turn 5: 5.
        stats = drawn_game([SAGA, "Sol Ring"], [COLOSSUS, "Swamp", "Mountain", PASSAGE], ["Forest"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3, 4, 5)], [2, 4, 5, 4, 5])

    def test_it_leaves_before_the_land_drop_of_its_third_turn(self):
        # The Swamp, then the Saga on turn 2, the Mountain drawn on turn 3.
        # Turn 4, the Saga's third: its {C}; then the Forest that Fabled
        # Passage finds, drawn that turn, beside the Swamp and the Mountain
        # alone, tapped. (Beside the Saga too, untapped.)
        game = kept(["Swamp", SAGA], [COLOSSUS] * 2 + ["Mountain", PASSAGE], ["Forest"], last=4)
        self.assertEqual((lands(game), points(game)), (["Swamp", "Mountain", "Forest (tapped)"], [["B", "C", "R"]]))

    def test_each_of_two_counts_its_own_turns(self):
        # Turn 1: one Saga, 1. Turn 2: both, 2. Turn 3: both tapped, the first
        # for the last time, 2. Turn 4: the second, 1. Turn 5: none.
        stats = drawn_game([SAGA, SAGA])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3, 4, 5)], [1, 2, 2, 1, 0])

    def test_beside_yavimaya_it_makes_green_for_its_three_turns(self):
        # Yavimaya, {G}, on turn 1, before the Saga, {C} then; the Saga on turn
        # 2: {G}{G} on turns 2, 3 and 4, {G} on turn 5.
        stats = drawn_game([SAGA, YAVIMAYA])
        self.assertEqual([[stats[key][t][0] for t in (1, 2, 3, 4, 5)] for key in ("mana_by_turn", "g_by_turn")],
                         [[1, 2, 2, 2, 1]] * 2)

    def test_its_last_mana_is_made_before_the_land_drop(self):
        # Turn 3, the Saga's third, draws Yavimaya: she is played once it is
        # gone, so it made {C}, not {G}.
        game = kept([SAGA], [COLOSSUS, COLOSSUS, YAVIMAYA], last=3)
        self.assertEqual((lands(game), points(game)), ([YAVIMAYA], [["C", "G"]]))

    def test_its_last_mana_pays_that_turn(self):
        # The Forest, then the Saga on turn 2. Turn 4, its third, draws Nature's
        # Lore ({1}{G}): {C} and {G} pay, and a Forest comes out untapped. Turn
        # 4 of another game: the Swamp, the Mountain and the Forest drawn then
        # and the {C} pay for Hearthhull ({1}{B}{R}{G}), as no later turn's
        # three lands would.
        game = kept(["Forest", SAGA], [COLOSSUS] * 3 + [LORE], ["Forest"], last=4)
        stats = drawn_game(["Swamp", SAGA], [COLOSSUS] * 2 + ["Mountain", "Forest"])
        self.assertEqual((lands(game), points(game), stats["commander_castable_turn"]),
                         (["Forest", "Forest"], [["C", "G"], ["G"]], [4]))

    def test_the_mulligan_counts_it_as_a_land(self):
        # The Saga and a Forest: two sources, kept. The Saga alone: one.
        self.assertEqual([dict(drawn_game(seven)["mulligan_attempts"]) for seven in ([SAGA, "Forest"], [SAGA])],
                         [{0: 1}, {2: 1}])


class NeverPlayedTests(unittest.TestCase):
    """Glacial Chasm ("When this land enters, sacrifice a land.", no mana) and
    Lotus Field ("When this land enters, sacrifice two lands."; "Add three
    mana of any one color.") stay in the hand, a floor for the Field."""

    def test_glacial_chasm_and_lotus_field_are_never_played(self):
        # The kept seven: Glacial Chasm, Lotus Field, Swamp, Mountain and three
        # fillers. Neither counts as a land (two in the opening hand) nor is
        # played: Swamp on turn 1, Mountain on turn 2, no land on turn 3.
        stats = pinned_game(["Glacial Chasm", "Lotus Field", "Swamp", "Mountain"] + [FILLER] * 3)
        self.assertEqual((dict(stats["hand_land_counts"]), [stats["mana_by_turn"][t] for t in (1, 2, 3)]),
                         ({2: 1}, [[1], [2], [2]]))

    def test_they_are_in_the_hand_on_the_last_turn(self):
        # From turn 3 on they are the only lands in the hand, and no land is
        # played: none is out but the Swamp and the Mountain on turn 10.
        game = kept(["Glacial Chasm", "Lotus Field", "Swamp", "Mountain"], last=10)
        self.assertEqual((lands(game), held(game)), (["Swamp", "Mountain"], ["Glacial Chasm", "Lotus Field"]))

    def test_a_hand_of_one_other_land_is_mulliganed(self):
        # The Swamp is its one source: two mulligans, and the third hand, the
        # same, is kept, less a filler. (Counted as lands they make three.)
        stats = drawn_game(["Glacial Chasm", "Lotus Field", "Swamp"])
        self.assertEqual((dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"])), ({2: 1}, {1: 1}))

    def test_a_hand_of_five_other_lands_is_kept(self):
        # Five lands and the two: at most five lands are kept. (Counted: seven.)
        stats = drawn_game(["Swamp", "Swamp", "Mountain", "Forest", "Forest", "Glacial Chasm", "Lotus Field"])
        self.assertEqual((dict(stats["mulligan_attempts"]), dict(stats["hand_land_counts"])), ({0: 1}, {5: 1}))

    def test_a_paid_mulligan_bottoms_one_before_a_land(self):
        # Two hands of fillers go back. The third, four lands, Sol Ring, Birds
        # of Paradise and the Chasm, gives up the one card that is no mana
        # source, the Chasm. (Counted as a land it makes five, of which Bojuka
        # Bog, tapped, would go.)
        four = ["Swamp", "Mountain", "Forest", "Bojuka Bog", "Sol Ring", BIRDS]
        cards = [COLOSSUS] * 14 + [*four, "Glacial Chasm"]
        orders = iter([cards[7:] + cards[:7]] * 2 + [cards])
        with patch.object(random, "shuffle", lambda order: order.__setitem__(slice(None), next(orders))):
            game = sim.ENGINE.commander_mulligan(list(cards), METADATA, {*cards} & LANDS)
        self.assertEqual((game.mulligan_attempt, game.library[0], sorted(game.hand)),
                         (2, "Glacial Chasm", sorted(four)))

    def test_the_composition_counts_them_among_the_lands(self):
        # What no game shows: the composition, which is published and which no
        # turn reads; in a game the two are no lands. Sol Ring is the one rock;
        # Birds of Paradise is among the spells.
        composition = sim.ENGINE.classify_cards(sim.ENGINE.build_decklist(DECK), METADATA)
        self.assertEqual((len(composition["lands"]), NEVER_PLAYED <= {*composition["lands"]}, composition["rocks"],
                          len(composition["spells"]), BIRDS in composition["spells"]),
                         (39, True, ["Sol Ring"], 59, True))


class LandEntryTests(unittest.TestCase):
    """Every land of the deck is played through the run by the mana-table
    guard (tests/test_mana_simulation_tables.py)."""

    def test_the_colourless_lands_make_colourless(self):
        # Strip Mine and Command Beacon: "{T}: Add {C}."; Field of the Dead:
        # "This land enters tapped." and "{T}: Add {C}.". The three in the
        # kept seven: Strip Mine and Command Beacon (untapped, equal rank,
        # the later name first) on turns 1 and 2, the Field on turn 3,
        # tapped: 1, 2, 2, then 3 mana, none of a colour.
        stats = pinned_game(["Strip Mine", "Command Beacon", "Field of the Dead"] + [FILLER] * 4)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2, 3, 4)],
                          [stats[f"{c}_by_turn"][4][0] for c in "wubrg"]),
                         ([1, 2, 2, 3], [0, 0, 0, 0, 0]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module.
        metadata = copy.deepcopy(METADATA)
        metadata["Made-up Land"] = {"type_line": "Land", "oracle_text": "{T}: Add {C}.", "cmc": 0}
        with self.assertRaisesRegex(ValueError, r"mana_simulation_scorched_orbit: Made-up Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Made-up Land"] + [FILLER] * 13, metadata=metadata)


class RampTests(unittest.TestCase):
    """The land searches: Nature's Lore and Three Visits {1}{G}, "Search your
    library for a Forest card, put that card onto the battlefield"; Farseek
    {1}{G}, "a Plains, Island, Swamp, or Mountain card, put it onto the
    battlefield tapped"; Genesis Device {2}{G}, "a basic land card or Planet
    card, put it onto the battlefield tapped"; Harrow {2}{G}, "up to two basic
    land cards, put them onto the battlefield"."""

    def test_the_lands_each_search_finds(self):
        # Three Forests on turns 1 to 3, the search drawn on turn 3 and one
        # land at the bottom of the library, each of the deck's lands in turn:
        # those it finds, and which of them come tapped. A fetch land finds no
        # Forest as a card, and none is one in the library, nor is Yavimaya.
        # A search that finds nothing is not cast.
        forest = {"Forest": "Forest", GROUND: GROUND, TOMB: TOMB,
                  PROVING_GROUND: f"{PROVING_GROUND} (tapped)"}         # "This land enters tapped."
        for search, finds in {
                LORE: forest, VISITS: forest,
                FARSEEK: {name: f"{name} (tapped)"
                          for name in ("Swamp", "Mountain", GROUND, TOMB, CRYPT, PROVING_GROUND)},
                DEVICE: {name: f"{name} (tapped)" for name in ("Swamp", "Mountain", "Forest")},
                HARROW: {name: name for name in ("Swamp", "Mountain", "Forest")}}.items():
            for name in [*LandReadingTests.READINGS, *LandReadingTests.TAPPED, *NEVER_PLAYED]:
                with self.subTest(search=search, land=name):
                    game = kept(["Forest"] * 3, [COLOSSUS] * 2 + [search], [name], last=3)
                    self.assertEqual((held(game), lands(game)[3:]),
                                     ([], [finds[name]]) if name in finds else ([search], []))

    def test_the_searches_are_cast_in_the_order_the_hand_holds_them(self):
        # Turn 2: a Swamp and a Forest, mana for one search. Either finds
        # Stomping Ground: Nature's Lore, held first, puts it out untapped;
        # Farseek, held first, tapped. The other stays.
        for hand, land in (([LORE, FARSEEK], GROUND), ([FARSEEK, LORE], f"{GROUND} (tapped)")):
            with self.subTest(hand=hand):
                game = kept(["Swamp", "Forest", *hand], bottom=[GROUND], last=2)
                self.assertEqual((lands(game), held(game)), (["Swamp", "Forest", land], hand[1:]))

    def test_a_search_that_cannot_be_paid_for_is_passed_over(self):
        # Turn 2: two lands do not pay for Harrow, held first; Farseek is
        # cast, a Mountain tapped. Turn 3 (no land left in the hand): three
        # lands pay for Harrow: the Swamp.
        game = kept(["Swamp", "Forest", HARROW, FARSEEK], bottom=["Mountain", "Swamp"], last=2)
        after = kept(["Swamp", "Forest", HARROW, FARSEEK], bottom=["Mountain", "Swamp"], last=3)
        self.assertEqual((held(game), lands(game), held(after), lands(after)),
                         ([HARROW], ["Swamp", "Forest", "Mountain (tapped)"],
                          [], ["Swamp", "Forest", "Mountain", "Swamp"]))

    def test_a_search_with_nothing_to_find_leaves_its_mana_to_the_next(self):
        # Farseek, held first, finds no Swamp and no Mountain: a Forest is not
        # "a Plains, Island, Swamp, or Mountain card". The two lands pay for
        # Nature's Lore, held after it.
        game = kept(["Swamp", "Forest", FARSEEK, LORE], bottom=["Forest"], last=2)
        self.assertEqual((held(game), lands(game)), ([FARSEEK], ["Swamp", "Forest", "Forest"]))

    def test_a_searched_land_pays_for_the_next_search(self):
        # Swamp, Mountain and Forest: the first {G} on turn 3. Nature's Lore
        # takes it and the {B}, and puts out Stomping Ground (as many colours
        # as Overgrown Tomb, the later name): {R}, and {R} or {G}, pay for
        # Three Visits: Overgrown Tomb, whose {B} or {G} is left.
        game = kept(["Swamp", "Mountain", "Forest", LORE, VISITS], bottom=[GROUND, TOMB], last=3)
        self.assertEqual((lands(game), points(game)),
                         (["Swamp", "Mountain", "Forest", GROUND, TOMB], [["B", "G", "R"], ["R", "RG"], ["BG"]]))

    def test_a_turn_casts_all_five(self):
        # No green until Yavimaya on turn 8: Swamp (Sol Ring cast), Mountain,
        # Swamp, Mountain, Strip Mine, Luxury Suite, Command Beacon, Yavimaya.
        # Eight lands, each {G} or more, and {C}{C}: 10. Nature's Lore and
        # Three Visits take two and add an untapped Forest each: 8. Farseek 2,
        # Genesis Device 3, Harrow 3 and its untapped basic: 1. Turn 9 (Bojuka
        # Bog, tapped): 13 lands and {C}{C}, 15.
        seven, draws = ["Swamp", "Mountain", LORE, VISITS, FARSEEK, DEVICE, HARROW], [
            "Sol Ring", "Mountain", "Swamp", "Strip Mine", "Command Beacon", "Luxury Suite", "Bojuka Bog", YAVIMAYA]
        bottom = ["Forest", "Forest", "Swamp", "Swamp", "Mountain", "Mountain"]
        game, stats = kept(seven, draws, bottom, last=8), drawn_game(seven, draws, bottom)
        self.assertEqual((held(game), lands(game)[8:], [len(point) for point in points(game)],
                          [stats["mana_by_turn"][t][0] for t in (8, 9)]),
                         (["Bojuka Bog"], ["Forest", "Forest", "Swamp (tapped)", "Swamp (tapped)", "Mountain"],
                          [10, 9, 8, 6, 3, 1], [10, 15]))

    def test_a_turn_has_no_limit_of_searches(self):
        # Two Swamps and four Mountains on turns 1 to 6: no {G}. Yavimaya on
        # turn 7: seven lands of {G}. Each Nature's Lore takes two mana and
        # adds an untapped Forest: all six are cast, one mana is left. More
        # copies than the deck holds: it has one of each of five searches.
        game = kept(["Swamp", "Swamp", *[LORE] * 5], ["Mountain"] * 4 + [LORE, COLOSSUS, YAVIMAYA], ["Forest"] * 6,
                    last=7)
        self.assertEqual((held(game), lands(game)[7:], [len(point) for point in points(game)]),
                         ([], ["Forest"] * 6, [7, 6, 5, 4, 3, 2, 1]))

    def test_a_turn_casts_seven_searches(self):
        # Two Swamps and five Mountains on turns 1 to 7: no {G}. Yavimaya on
        # turn 8: eight lands of {G}. Seven copies of Nature's Lore, each two
        # mana for an untapped Forest: 15 lands, one mana left.
        game = kept(["Swamp", "Swamp", *[LORE] * 5], ["Mountain"] * 5 + [LORE, LORE, YAVIMAYA], ["Forest"] * 7,
                    last=8)
        self.assertEqual((held(game), len(game.lands), lands(game)[8:], [len(point) for point in points(game)]),
                         ([], 15, ["Forest"] * 7, [8, 7, 6, 5, 4, 3, 2, 1]))

    def test_harrow_is_read_as_one_untapped_basic(self):
        # Read net of "sacrifice a land": three Forests pay {2}{G}; one Swamp
        # of the two in the library enters untapped and no land leaves. Four
        # lands, as the card leaves; low that turn, by the second untapped
        # basic of the card ({B}{B}, a Forest tapped for it sacrificed).
        game = kept(["Forest"] * 3 + [HARROW], bottom=["Swamp", "Swamp"], last=3)
        self.assertEqual((lands(game), game.library.count("Swamp"), points(game)),
                         (["Forest"] * 3 + ["Swamp"], 1, [["G", "G", "G"], ["B"]]))

    def test_harrow_reads_high_with_one_basic_left(self):
        # One Swamp in the library: four lands on turn 4, where the card gives
        # up a land for one.
        stats = drawn_game(["Forest"] * 3 + [HARROW], bottom=["Swamp"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (3, 4)], [3, 4])


class SearchedLandTests(unittest.TestCase):
    """Which land a search takes: one that enters untapped, unless the search
    taps it anyway; then the most colours that no land out makes; then the most
    colours; then the later name, wherever it lies in the library."""

    def found(self, search, seven, library, draws=(), last=2):
        """The last land out with the library's lands at its bottom in this
        order and in the other."""
        return [lands(kept([*seven, search] if not draws else seven, draws, bottom, last=last))[-1]
                for bottom in (library, library[::-1])]

    def test_an_untapped_forest_before_the_proving_ground(self):
        # Swamp and Forest out. Ziatora's Proving Ground is a new colour ({R})
        # and three in all, but enters tapped: the Forest.
        self.assertEqual(self.found(LORE, ["Swamp", "Forest"], [PROVING_GROUND, "Forest"]), ["Forest"] * 2)

    def test_a_search_that_taps_does_not_ask_how_the_land_enters(self):
        # Farseek taps either. Both make {R}, new: the Proving Ground has
        # three colours, Blood Crypt two.
        self.assertEqual(self.found(FARSEEK, ["Swamp", "Forest"], [PROVING_GROUND, CRYPT]),
                         [f"{PROVING_GROUND} (tapped)"] * 2)

    def test_a_missing_colour_before_more_colours(self):
        # Swamp and Forest make {B} and {G}: the Mountain's {R} is new, neither
        # of Overgrown Tomb's two is.
        self.assertEqual(self.found(FARSEEK, ["Swamp", "Forest"], [TOMB, "Mountain"]), ["Mountain (tapped)"] * 2)

    def test_more_colours_among_lands_of_no_new_one(self):
        # Swamp, Mountain and Forest make all three: Blood Crypt has two
        # colours, the Swamp, the later name, one. Farseek, drawn on turn 3.
        self.assertEqual(self.found(FARSEEK, ["Swamp", "Mountain", "Forest"], [CRYPT, "Swamp"],
                                    [COLOSSUS] * 2 + [FARSEEK], 3),
                         [f"{CRYPT} (tapped)"] * 2)

    def test_the_later_name_among_equals(self):
        # Lands of {G} out: a Swamp and a Mountain each bring one colour. For
        # the two that find a Forest, Swamp, Mountain and Forest out:
        # Overgrown Tomb and Stomping Ground bring none and have two.
        three = ["Swamp", "Mountain", "Forest"]
        for search, seven, library, want in ((FARSEEK, ["Forest"] * 2, ["Mountain", "Swamp"], "Swamp (tapped)"),
                                             (DEVICE, ["Forest"] * 3, ["Mountain", "Swamp"], "Swamp (tapped)"),
                                             (HARROW, ["Forest"] * 3, ["Mountain", "Swamp"], "Swamp"),
                                             (LORE, three, [TOMB, GROUND], GROUND),
                                             (VISITS, three, [TOMB, GROUND], GROUND)):
            with self.subTest(search=search):
                self.assertEqual(self.found(search, seven, library, last=len(seven)), [want] * 2)

    def test_what_the_birds_make_is_not_counted(self):
        # Swamp, Forest and Birds of Paradise, which make {R}: Farseek, drawn
        # on turn 3, still takes the Mountain for its {R}. (Counted, both
        # basics bring nothing and the later name is the Swamp.)
        self.assertEqual(self.found(FARSEEK, ["Swamp", "Forest", BIRDS], ["Mountain", "Swamp"],
                                    [COLOSSUS] * 2 + [FARSEEK], 3), ["Mountain (tapped)"] * 2)

    def test_the_library_s_lands_count_their_green_beside_yavimaya(self):
        # Yavimaya, Swamp and Mountain: {B}, {R} and {G}, none new. Farseek,
        # drawn on turn 4: Stomping Ground has two colours, and beside Yavimaya
        # a Swamp too, the later name. (Of its own a Swamp has one.)
        self.assertEqual(self.found(FARSEEK, [YAVIMAYA, "Swamp", "Mountain"], [GROUND, "Swamp"],
                                    [COLOSSUS] * 3 + [FARSEEK], 4), ["Swamp (tapped)"] * 2)


class ManaCardOrderTests(unittest.TestCase):
    """A turn casts Sol Ring, then the searches, then Birds of Paradise."""

    def test_sol_ring_pays_for_a_search(self):
        # Turn 2: {B}{G}, the Device held, Sol Ring drawn: paid with the {B},
        # it leaves {G}{C}{C}, which is Genesis Device's {2}{G}.
        game = kept(["Swamp", "Forest", DEVICE], [COLOSSUS, "Sol Ring"], ["Mountain"], last=2)
        self.assertEqual((held(game), points(game)), ([], [["B", "G"], ["C", "C", "G"], []]))

    def test_a_search_is_cast_before_the_birds(self):
        # Turn 2: {B}{G} pay for Farseek or for the Birds, held first.
        game = kept(["Swamp", "Forest", BIRDS, FARSEEK], bottom=["Mountain"], last=2)
        self.assertEqual((held(game), lands(game)), ([BIRDS], ["Swamp", "Forest", "Mountain (tapped)"]))


class MulliganTests(unittest.TestCase):
    """The sources are the lands and, where the hand can cast them, Sol Ring
    and Birds of Paradise. A hand is sent back twice at most; the second costs
    a card."""

    def test_the_sources_and_the_lands_it_counts(self):
        # A Forest casts Birds of Paradise, a Swamp does not. A land search is
        # no source.
        for seven, attempts in ((["Forest", "Sol Ring"], 0), (["Forest", BIRDS], 0), (["Swamp", BIRDS], 2),
                                (["Forest", LORE], 2),
                                (["Forest"], 2), (["Swamp", "Forest"], 0),
                                (["Swamp", "Swamp", "Mountain", "Forest", "Forest"], 0),
                                (["Swamp", "Swamp", "Mountain", "Forest", "Forest", "Forest"], 2)):
            with self.subTest(seven=seven):
                self.assertEqual(dict(drawn_game(seven)["mulligan_attempts"]), {attempts: 1})

    def test_a_paid_mulligan_of_lands_bottoms_the_last_of_the_land_drop_s_order(self):
        # Six lands and Sol Ring, no other card: of five lands or more the
        # lowest goes, Field of the Dead, {C} and tapped, before Sol Ring.
        game = kept(["Field of the Dead", "Sol Ring", "Swamp", "Swamp", "Mountain", "Forest", TOWER], last=0)
        self.assertEqual((game.mulligan_attempt, game.library[0], len(game.hand)), (2, "Field of the Dead", 6))


class CreatureManaTests(unittest.TestCase):
    def test_birds_of_paradise_makes_mana_from_the_next_turn(self):
        # "{T}: Add one mana of any color." Cast on turn 1 off a Forest, it
        # adds nothing that turn (the turn's points: the Forest's {G}, then
        # nothing) and one mana of B/R/G on turn 2. The point after the Birds
        # (nothing) is a state no run result shows, since the turn's total is
        # its highest point (the next test reads the run); nor does one show
        # the order of the turn's mana, the lands' before the Birds'.
        seven = ["Forest", BIRDS]
        self.assertEqual((pools(kept(seven, last=1)), pools(kept(seven, last=2))), ([["G"], []], [["G", "BRG"]]))

    def test_birds_of_paradise_through_the_turn_loop(self):
        # The kept seven: Forest, Swamp, Birds of Paradise and four fillers.
        # Swamp on turn 1 (the Birds need {G}); Forest on turn 2, the Birds
        # cast off it: two mana that turn, three from turn 3.
        stats = pinned_game(["Forest", "Swamp", "Birds of Paradise"] + [FILLER] * 4)
        self.assertEqual([stats["mana_by_turn"][t] for t in (1, 2, 3, 4)], [[1], [2], [3], [3]])

    def test_mana_this_module_does_not_read_is_not_cast(self):
        # Landfall (Lotus Cobra, Nissa, Koth, the Geomancer) and a
        # sacrificed land (Evendo Brushrazer): with six lands to pay for all
        # of them, none is cast as a mana creature. Turn 7 plays no land.
        creatures = ["Lotus Cobra", "Nissa, Resurgent Animist", "Koth, the Geomancer", "Evendo Brushrazer"]
        game = kept([*creatures, "Forest", "Forest", "Swamp"],
                    [COLOSSUS] * 3 + ["Mountain", TOWER, "City of Brass"], last=7)
        self.assertEqual((len(game.lands), game.creatures, held(game), [len(point) for point in points(game)]),
                         (6, [], creatures, [6]))


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop, and after
    each mana card the module pays for, from what is left of the turn's one
    pool plus the mana of what entered. Card texts: Hearthhull, the Worldseed
    {1}{B}{R}{G}; Sol Ring {1}, "{T}: Add {C}{C}"; Nature's Lore {1}{G}, a
    Forest card onto the battlefield (Stomping Ground, {R} or {G}, untapped:
    its 2 life are free here); Birds of Paradise {G} (summoning sick the turn
    it enters); Swamp {B}, Mountain {R}, Forest {G}. Equal land-drop ranks go
    by name, last name first: Swamp, Mountain, then Forest.

    Sol Ring, the deck's only rock, is paid with one of the three coloured
    sources Hearthhull needs: the first test asserts the colour its payment
    leaves missing, beside the total it raises. A land search nets no mana
    the turn it is cast, but the land it finds can bring the colour the
    lands lack: Nature's Lore casts Hearthhull that turn (its own test)."""

    def test_lands_that_pay_for_sol_ring_do_not_also_cast_hearthhull(self):
        # Turn 3: Swamp, Mountain, Forest, Sol Ring drawn. Before it: 3 mana,
        # one short. The Swamp pays for it: Mountain, Forest and {C}{C}, 4,
        # with no {B}. The total rises to 4 (not the 5 of lands and Sol Ring
        # together); Hearthhull is castable at neither point.
        stats = drawn_game(["Swamp", "Mountain", "Forest"], draws=[COLOSSUS] * 2 + ["Sol Ring"])
        self.assertEqual((stats["mana_by_turn"][3], stats["commander_by_turn"][3]), ([4], 0))

    def test_sol_ring_counts_from_the_next_turn(self):
        # Turn 4 (no land left): three lands and Sol Ring, 5 mana with
        # {B}{R}{G}: Hearthhull is castable on turn 4.
        stats = drawn_game(["Swamp", "Mountain", "Forest"], draws=[COLOSSUS] * 2 + ["Sol Ring"])
        self.assertEqual((stats["mana_by_turn"][4], stats["commander_castable_turn"]), ([5], [4]))

    def test_a_searched_land_counts_after_the_search_is_paid_for(self):
        # Turn 2: Swamp, Forest; Nature's Lore, paid with both, puts Stomping
        # Ground onto the battlefield untapped. Before it: {B}, {G}; after it:
        # {R} or {G}. The record: 2 mana (not 3), {B} 1 (before), {R} 1
        # (after), {G} 1.
        stats = drawn_game(["Swamp", "Forest", "Nature's Lore"], bottom=["Stomping Ground"])
        self.assertEqual(tuple(stats[k][2] for k in ("mana_by_turn", "b_by_turn", "r_by_turn", "g_by_turn")),
                         ([2], [1], [1], [1]))

    def test_a_spell_castable_before_the_turn_s_mana_card_counts(self):
        # Turn 1: Forest, Birds of Paradise. After the land drop {G} casts the
        # Birds: the turn has a castable spell (it is the Birds), though none
        # is left in the hand once they are cast.
        stats = drawn_game(["Forest", "Forest", "Birds of Paradise"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Mountain, then a Swamp drawn on turn 2; Sol Ring drawn on turn 3
        # takes the Swamp's {B}: {R}{C}{C} pays Koth, the Geomancer {2}{R},
        # not Toxic Deluge {2}{B}. (The Mountain, which stands first: the
        # other way round.)
        got = {spell: left_pays(sim, spell, 3, ["Mountain", COLOSSUS], [COLOSSUS, "Swamp", "Sol Ring"])
               for spell in ("Koth, the Geomancer", "Toxic Deluge")}
        self.assertEqual(got, {"Koth, the Geomancer": True, "Toxic Deluge": False})

    def test_a_land_search_that_finds_the_missing_colour_casts_hearthhull_that_turn(self):
        # Swamp, Forest, Swamp, Forest, Forest on turns 1 to 5 (the deck's
        # two Swamps); Nature's Lore drawn on turn 5; Stomping Ground the
        # library's only Forest card. Turn 5: {B}{B}{G}{G}{G} (5), no {R}:
        # Hearthhull not payable. A Forest's {G} and a Swamp pay the Lore,
        # which puts Stomping Ground onto the battlefield untapped:
        # {B}{G}{G} and {R} or {G}, 4, pay {1}{B}{R}{G}: castable on turn 5.
        stats = drawn_game(["Swamp", "Swamp", "Forest", "Forest", "Forest"],
                           draws=[COLOSSUS] * 4 + ["Nature's Lore"], bottom=["Stomping Ground"])
        self.assertEqual((stats["mana_by_turn"][5], stats["commander_castable_turn"]), ([5], [5]))


class CostTests(unittest.TestCase):
    def test_hearthhull_is_castable_with_one_of_each_colour_and_one_more(self):
        # {1}{B}{R}{G}. Command Tower, Swamp, Mountain and Forest: castable on
        # turn 4, the fourth land. Swamp, Swamp, Mountain and Strip Mine make
        # no {G}: never castable.
        self.assertEqual(METADATA["Hearthhull, the Worldseed"]["mana_cost"], "{1}{B}{R}{G}")
        jund = pinned_game(["Swamp", "Mountain", "Forest", "Command Tower"] + [FILLER] * 3)
        no_green = pinned_game(["Swamp", "Swamp", "Mountain", "Strip Mine"] + [FILLER] * 3)
        self.assertEqual(([jund["commander_by_turn"][t] for t in range(1, 11)],
                          [no_green["commander_by_turn"][t] for t in range(1, 11)]),
                         ([0, 0, 0, 1, 1, 1, 1, 1, 1, 1], [0] * 10))

    def test_deathrite_shaman_castable_through_the_turn_loop(self):
        # Deathrite Shaman ({B/G}) in the kept seven, never cast here, with
        # two lands that make no {G} (the filler, {2}{G}, is never castable):
        # with a Swamp (played on turn 1) it is castable every turn; with a
        # Mountain and Strip Mine ({R}, {C}) never.
        swamp = pinned_game(["Swamp", "Mountain", "Deathrite Shaman"] + [FILLER] * 4)
        no_black = pinned_game(["Mountain", "Strip Mine", "Deathrite Shaman"] + [FILLER] * 4)
        self.assertEqual(([swamp["castable_spell_by_turn"][t] for t in range(1, 11)],
                          [no_black["castable_spell_by_turn"][t] for t in range(1, 11)]),
                         ([1] * 10, [0] * 10))

    def test_deathrite_shaman_hybrid_symbol_is_one_black_or_green_mana(self):
        # The lands alone in play on the turn read, Deathrite Shaman in the
        # hand and no other card a turn could cast.
        self.assertEqual(METADATA["Deathrite Shaman"]["mana_cost"], "{B/G}")
        for made, want in ((["Swamp"], 1), (["Forest"], 1), ([TOWER], 1), (["Mountain"], 0), (["Strip Mine"], 0),
                           (["Mountain", "Strip Mine"], 0)):
            with self.subTest(lands=made):
                stats = drawn_game([*made, "Deathrite Shaman"])
                self.assertEqual(stats["castable_spell_by_turn"][len(made)], want)


class CastableSpellTests(unittest.TestCase):
    """Which cards of the hand count as a spell the turn could cast, and at
    what cost: the module's stated rules."""

    def castable(self, seven, last, draws=(), bottom=()):
        stats = drawn_game(seven, draws, bottom)
        return [stats["castable_spell_by_turn"][turn] for turn in range(1, last + 1)]

    def test_a_land_search_is_one(self):
        # Nature's Lore: {B} on turn 1, {B}{G} on turn 2, when it is cast.
        self.assertEqual(self.castable(["Swamp", "Forest", LORE], 3, bottom=["Forest"]), [0, 1, 0])

    def test_sol_ring_is_one(self):
        # Payable, and cast, on turn 1.
        self.assertEqual(self.castable(["Swamp", "Sol Ring"], 2), [1, 0])

    def test_a_spell_that_costs_nothing_is_none(self):
        # Zuran Orb and Summoner's Pact, {0}: castable on every turn by the
        # card, a floor here.
        self.assertEqual(self.castable(["Swamp", "Mountain", "Zuran Orb", "Summoner's Pact"], 3), [0, 0, 0])

    def test_x_is_read_as_nothing_and_an_additional_cost_as_met(self):
        # Both high. Green Sun's Zenith {X}{G} from the first {G}, which finds
        # nothing at X = 0; Diabolic Intent {1}{B} on turn 2 with no creature
        # to sacrifice.
        self.assertEqual((self.castable(["Forest", "Mountain", "Green Sun's Zenith"], 2),
                          self.castable(["Swamp", "Mountain", "Diabolic Intent"], 2)), ([0, 1], [0, 1]))

    def test_an_alternative_cost_is_not_read(self):
        # Low: Anticausal Vestige {6}, "Warp {4}", with five lands on turn 5.
        self.assertEqual(self.castable(["Swamp", "Mountain", "Forest", TOWER, "City of Brass", "Anticausal Vestige"], 6,
                                       ["Mountain"]), [0, 0, 0, 0, 0, 1])


if __name__ == "__main__":
    unittest.main()
