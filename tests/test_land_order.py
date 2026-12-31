"""The one order of lands (LandPlace in scripts/mana_engine_lib.py), played
through the decks' modules: the land drop, the land a fetch land finds, the land
a search finds and the land a paid mulligan bottoms; and the same land drops
through the other simulator, the goldfish (scripts/export_simulation_results.py).

The lands expected are worked by hand from the order (owner decisions
2026-12-30) and the card texts (data/card-metadata.json, 2026-12-30). In this
order: a land whose mana is there this turn, one that enters untapped, is no
creature and makes mana where it stands (a paid mulligan, which ranks its lands
on an empty battlefield, does not ask that last, and bottoms every real land
before a spell // land card); the more of the commander's colours that no land
out makes; a real land before a spell // land card; the more of the commander's
colours; the more kinds of mana, {C} one of them; the last name. A fetch land
goes by the land it would find, and of lands that bring as many new colours
finds one that costs no life first; a search asks for no such thing.

titan-convergence plays its own turns by an order of its own, declared in its
module (``land_place``; owner decision 2026-12-29), and so does its goldfish
(owner decision 2026-12-31).

A game's record tells most lands apart by the mana of a turn. Where it does not
(two lands of the same colours), and for the order they came out in, which no
figure publishes, the game itself is read.
"""

import json
import random
import unittest
from collections import Counter
from functools import cache
from unittest.mock import patch

from scripts import export_simulation_results as exporter
from tests.test_mana_engine_lib import DECKS, EVERY_DECK, METADATA, ROOT, TITAN, deck_data, deck_module, engine

BLANK = "Filler Card"   # no card of the game: no land, no source of mana, no spell a figure counts
CARDS = {**METADATA, BLANK: {"type_line": "Sorcery", "cmc": 9}}
SINK = "Sink into Stupor // Soporific Springs"
GARDEN = "Disciple of Freyalise // Garden of Freyalise"
BLIGHTSTEP = "Blightstep Pathway // Searstep Pathway"
KEY = "Voltaic Key"       # one mana, colourless
ZIATORA = "Ziatora's Proving Ground"


def dealt(hand, draws=(), library=()):
    """A deck in the order it is dealt from its end: ``hand`` and blanks, seven
    cards; the draws of turns 1, 2 and on; blanks; and ``library``, which a
    search finds and no draw reaches. A hand of fewer than two sources pays its
    mulligans with a blank."""
    return [*library, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def pinned(order):
    return patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order))


def land_cards(deck_id, order):
    return {name for name in order if name in deck_module(deck_id).DECK.lands}


def lands_out(deck_id, order, turns):
    """The lands of one game in the order they came out, all of which stay."""
    with pinned(order):
        game = deck_module(deck_id).ENGINE.commander_mulligan(list(order), CARDS, land_cards(deck_id, order))
    for turn in range(1, turns + 1):
        game.play_turn(turn)
    return game.lands


def mana_on(deck_id, order, turn):
    """What one game's record says of ``turn``: "3 B2 G1", three mana, two of
    which may be {B} and one {G}."""
    with pinned(order):
        stats = deck_module(deck_id).ENGINE.run_simulation(list(order), CARDS, 1)
    colours = {colour: stats[f"{colour.lower()}_by_turn"][turn][0] for colour in DECKS[deck_id]}
    return " ".join([str(stats["mana_by_turn"][turn][0]), *(f"{colour}{n}" for colour, n in colours.items() if n)])


class OneOrderTests(unittest.TestCase):
    """Each case: a deck, the hand, the draws, the library, the lands as they
    come out and what one turn's mana is."""

    def check(self, *cases):
        for label, deck_id, hand, draws, library, lands, turn, mana in cases:
            for held, left in ((hand, library), (hand[::-1], library[::-1])):
                with self.subTest(label, hand=held, library=left):
                    order = dealt(held, draws, left)
                    self.assertEqual((lands_out(deck_id, order, len(hand) + len(draws)), mana_on(deck_id, order, turn)),
                                     (lands, mana))

    def test_each_term_of_the_land_drop_where_it_decides(self):
        self.check(
            # High Market, {C}, before Hissing Quagmire, "{B} or {G}" and "enters tapped".
            ("tapped", "witherbloom-the-balancer", ["Hissing Quagmire", "High Market"], [], [],
             ["High Market", "Hissing Quagmire"], 1, "1"),
            # Dryad Arbor is a creature: it taps for {G} from the next turn on.
            ("a creature", "eternal-harvest", ["Dryad Arbor", "High Market"], [], [],
             ["High Market", "Dryad Arbor"], 1, "1"),
            # "You may pay 2 life. If you don't, it enters tapped.": paid, so two colours before the Swamp's one.
            ("untapped for life", "witherbloom-the-balancer", ["Overgrown Tomb", "Swamp"], [], [],
             ["Overgrown Tomb", "Swamp"], 1, "1 B1 G1"),
            # {B} and {U} out: the Forest, before Watery Grave's two colours. (Later T3: "3 U2 B2".)
            ("new colours", "creeping-corruption", ["Swamp", "Island", "Forest"], [BLANK, BLANK, "Watery Grave"], [],
             ["Swamp", "Island", "Forest", "Watery Grave"], 3, "3 U1 B1 G1"),
            # Arcane Signet, out since T2, makes {G}, and no land does: the Forest, before the third Swamp.
            ("new colours, no rock counted", "witherbloom-the-balancer", ["Swamp", "Swamp", "Swamp", "Arcane Signet"],
             [BLANK, BLANK, "Forest"], [], ["Swamp", "Swamp", "Forest", "Swamp"], 3, "4 B3 G2"),
            # Both colours out: Command Tower, before the Swamp, the later name.
            ("its colours", "witherbloom-the-balancer", ["Swamp", "Forest", "Swamp"], [BLANK, BLANK, "Command Tower"],
             [], ["Swamp", "Forest", "Command Tower", "Swamp"], 3, "3 B2 G2"),
            # "{T}: Add {C}." beside {B} and {G}: before Overgrown Tomb, the later name. No figure tells them apart.
            ("its {C}", "witherbloom-the-balancer", ["Llanowar Wastes", "Overgrown Tomb"], [], [],
             ["Llanowar Wastes", "Overgrown Tomb"], 1, "1 B1 G1"),
            # "{1}, {T}: Add {B}{R}." with nothing to pay it: no mana, so High Market first.
            ("no mana of its own", "hoard-and-bleed", ["Shadowblood Ridge", "High Market"], [], [],
             ["High Market", "Shadowblood Ridge"], 1, "1"),
            ("the last name", "witherbloom-the-balancer", ["Swamp", "Forest"], [], [], ["Swamp", "Forest"], 1, "1 B1"),
            # "Each land is a Swamp in addition to its other land types.": a Mountain makes {B} too, two colours,
            # before the Swamp, the later name.
            ("a colour that a land out grants", "eternal-agony", [
                "Urborg, Tomb of Yawgmoth", "Mountain", "Mountain", "Swamp"], [], [],
             ["Urborg, Tomb of Yawgmoth", "Mountain", "Mountain", "Swamp"], 3, "3 B3 R2"),
            # Beside the {B} that Urborg grants, High Market's own {C} is no kind of mana more: after both Swamps by
            # name, so Vernal Fen enters untapped on turn 4.
            ("no {C} beside a granted colour", "eternal-harvest", [
                "Urborg, Tomb of Yawgmoth", "High Market", "Swamp", "Swamp", "Vernal Fen"], [], [],
             ["Urborg, Tomb of Yawgmoth", "Swamp", "Swamp", "Vernal Fen", "High Market"], 4, "4 B4 G1"),
            # {B} on one face, {R} on the other: two colours in the hand, one once it is out,
            # {R}, since the Swamp in the hand makes {B}.
            ("both faces of a Pathway", "eternal-agony", [BLIGHTSTEP, "Swamp"], [], [], [BLIGHTSTEP, "Swamp"], 2,
             "2 B1 R1"))

    def test_a_spell_land_card_among_the_real_lands(self):
        # Soporific Springs, {U}, "you may pay 3 life".
        self.check(
            # {U} out: Command Beacon, {C}, first.
            ("after one that adds no colour either", "tidal-legion", ["Island", SINK, "Command Beacon"], [], [],
             ["Island", "Command Beacon", SINK], 2, "2 U1"),
            ("before one that enters tapped", "tidal-legion", ["Island", SINK, "Lonely Sandbar"], [], [],
             ["Island", SINK, "Lonely Sandbar"], 2, "2 U2"),
            ("before one that adds fewer missing colours", "tidal-legion", [SINK, "Command Beacon"], [], [],
             [SINK, "Command Beacon"], 1, "1 U1"),
            # The Springs' name is the later. No figure tells them apart.
            ("after one that adds as many", "tidal-legion", [SINK, "Island"], [], [], ["Island", SINK], 1, "1 U1"))

    def test_the_land_a_fetch_land_finds(self):
        mire, catacombs = "Bloodstained Mire", "Verdant Catacombs"
        self.check(
            # {G} out: Blood Crypt brings {B} and {R}, for life; Ziatora's Proving Ground both too, tapped.
            ("the more missing colours", "scorched-orbit", ["Forest"], [BLANK, mire],
             ["Swamp", "Mountain", ZIATORA, "Blood Crypt"], ["Forest", "Blood Crypt"], 2, "2 B1 R1 G1"),
            ("untapped before them", "scorched-orbit", ["Forest"], [BLANK, mire], ["Swamp", ZIATORA],
             ["Forest", "Swamp"], 2, "2 B1 G1"),
            ("a tapped one where there is no other", "scorched-orbit", ["Forest"], [BLANK, mire], [ZIATORA],
             ["Forest", ZIATORA], 2, "1 G1"),
            # Dryad Arbor makes no mana this turn: after a land that costs life.
            ("a creature last", "eternal-harvest", ["Swamp", "Forest"], [BLANK, BLANK, catacombs],
             ["Dryad Arbor", "Overgrown Tomb"], ["Swamp", "Forest", "Overgrown Tomb"], 3, "3 B2 G2"),
            ("a creature where there is no other", "eternal-harvest", ["Swamp", "Forest"], [BLANK, BLANK, catacombs],
             ["Dryad Arbor"], ["Swamp", "Forest", "Dryad Arbor"], 3, "2 B1 G1"),
            # {G} out: the Swamp and the Tomb bring {B} each, the Swamp for no life. (The Tomb: "2 B1 G2".)
            ("no life for as many missing colours", "eternal-harvest", ["Forest"], [BLANK, catacombs],
             ["Overgrown Tomb", "Swamp"], ["Forest", "Swamp"], 2, "2 B1 G1"),
            # Turbulent Fen, untapped beside three lands, {B} or {G}: more colours than the Swamp, and no life.
            ("then the more colours", "eternal-harvest", ["Swamp", "Forest", "Swamp"], [BLANK] * 3 + [catacombs],
             ["Swamp", "Turbulent Fen", "Overgrown Tomb"], ["Swamp", "Forest", "Swamp", "Turbulent Fen"], 4,
             "4 B3 G2"),
            ("then the last name", "eternal-harvest", ["Swamp", "Forest"], [BLANK, BLANK, catacombs],
             ["Forest", "Swamp"], ["Swamp", "Forest", "Swamp"], 3, "3 B2 G1"),
            # One face of the Pathway is out, {B}: the Mountain.
            ("beside the face of a Pathway", "eternal-agony", [BLIGHTSTEP], [BLANK, mire], ["Swamp", "Mountain"],
             [BLIGHTSTEP, "Mountain"], 2, "2 B1 R1"))

    def test_the_place_of_a_fetch_land(self):
        self.check(
            # It would find Overgrown Tomb, two colours: before the Forest.
            ("by its find", "eternal-harvest", ["Forest", "Verdant Catacombs"], [], ["Overgrown Tomb"],
             ["Overgrown Tomb", "Forest"], 1, "1 B1 G1"),
            # It would find a Swamp, a later name than the Forest's; its own is the first.
            ("by its own name", "scorched-orbit", ["Forest", "Bloodstained Mire"], [], ["Swamp"], ["Forest", "Swamp"],
             1, "1 G1"),
            # "... tapped, then shuffle. Then if you control four or more lands, untap that land."
            ("as tapped as its find", "exponential-growth", ["Fabled Passage", "Rogue's Passage"], [], ["Island"],
             ["Rogue's Passage", "Island"], 1, "1"),
            # Nothing to find: after a land that enters tapped, and no land comes out.
            ("with nothing to find", "eternal-harvest", ["Verdant Catacombs", "Bojuka Bog"], [], [], ["Bojuka Bog"], 2,
             "1 B1"))

    def test_the_land_a_search_finds_by_the_same_order_but_for_life(self):
        # {B} and {G} out: Overgrown Tomb, two colours, whatever it costs; a
        # fetch land takes the Forest there. Tapped by the search (Farseek), as
        # every land then is: Ziatora's Proving Ground, two missing colours.
        self.check(
            ("a search", "witherbloom-the-balancer", ["Swamp", "Forest", "Three Visits"], [],
             ["Forest", "Overgrown Tomb"], ["Swamp", "Forest", "Overgrown Tomb"], 3, "3 B2 G2"),
            ("a fetch land", "witherbloom-the-balancer", ["Swamp", "Forest"], [BLANK, BLANK, "Verdant Catacombs"],
             ["Forest", "Overgrown Tomb"], ["Swamp", "Forest", "Forest"], 3, "3 B1 G2"),
            # {B} and {G} out: Breeding Pool brings {U}, Overgrown Tomb, the later name, nothing.
            ("a missing colour first", "hidden-legion", ["Swamp", "Forest", "Three Visits"], [],
             ["Breeding Pool", "Overgrown Tomb"], ["Swamp", "Forest", "Breeding Pool"], 3, "3 U1 B1 G2"),
            ("one that taps", "scorched-orbit", ["Forest", "Forest", "Farseek"], [], ["Swamp", ZIATORA],
             ["Forest", "Forest", ZIATORA], 3, "3 B1 R1 G3"))

    def test_the_lands_whose_mana_turns_on_other_cards(self):
        passage, elf, wood, pool = "Elven Passage", "Elvish Archdruid", "Tainted Wood", "Reflecting Pool"
        forest = "Snow-Covered Forest"
        self.assertIn("Elf", METADATA[elf]["type_line"])
        self.check(
            # "Put it onto the battlefield tapped ... You may behold an Elf. If you do, untap that land."
            ("Elven Passage, no Elf", "verdant-tide", [passage, "Rogue's Passage"], [], [forest],
             ["Rogue's Passage", forest], 1, "1"),
            ("Elven Passage, an Elf in the hand", "verdant-tide", [passage, "Rogue's Passage", elf], [], [forest],
             [forest, "Rogue's Passage"], 1, "1 G1"),
            # "{T}: Add {C}. / {T}: Add {B} or {G}. Activate only if you control a Swamp."
            ("Tainted Wood, no Swamp", "witherbloom-the-balancer", [wood, "Forest"], [], [], ["Forest", wood], 2,
             "2 G1"),
            ("Tainted Wood beside a Swamp", "witherbloom-the-balancer", [wood, "Forest", "Swamp"], [], [],
             ["Swamp", wood, "Forest"], 2, "2 B2 G1"),
            # {C} on turn 2, after the Swamp; both colours on turn 3, before the next.
            ("Tainted Wood once a Swamp is out", "witherbloom-the-balancer", ["Command Tower", wood, "Swamp", "Swamp"],
             [], [], ["Command Tower", "Swamp", wood, "Swamp"], 3, "3 B3 G2"),
            # "Add one mana of any type that a land you control could produce." Alone it makes nothing.
            ("Reflecting Pool alone", "hoard-and-bleed", [pool, "High Market"], [], [], ["High Market", pool], 1, "1"),
            ("Reflecting Pool beside two colours", "hoard-and-bleed", ["Blood Crypt", "Swamp"], [BLANK, pool], [],
             ["Blood Crypt", pool, "Swamp"], 2, "2 B2 R2"),
            # Steam Vents gives it {U} or {R} and no {C}: two kinds, as Training Center has, the later name. No
            # figure tells them apart.
            ("Reflecting Pool beside no {C}", "chain-ignition", ["Steam Vents", pool], [BLANK, "Training Center"], [],
             ["Steam Vents", "Training Center", pool], 3, "3 U3 R3"),
            # The {C} of Underground River too: three kinds, before Watery Grave, the later name.
            ("Reflecting Pool beside {C}", "hidden-legion", ["Underground River", "Watery Grave"], [BLANK, pool], [],
             ["Underground River", pool, "Watery Grave"], 2, "2 U2 B2"),
            ("Reflecting Pool once {C} is there", "hidden-legion", ["Watery Grave", "Watery Grave", pool], [
                BLANK, "Underground River"], [], ["Watery Grave", "Underground River", pool, "Watery Grave"], 3,
             "3 U3 B3"))

    def test_a_land_that_makes_no_mana_where_it_stands(self):
        pool, ridge, coffers = "Reflecting Pool", "Shadowblood Ridge", "Cabal Coffers"
        bog, leechridden = "Bojuka Bog", "Leechridden Swamp"
        self.check(
            # Nothing to copy on turn 1: the Bog, tapped, whose {B} it copies on turn 2. (The Pool first: "1 B1".)
            ("Reflecting Pool alone", "hoard-and-bleed", [pool, bog], [], [], [bog, pool], 2, "2 B2"),
            # It copies {B} on turn 2, before Mines of Moria, tapped, which brings the missing {R}.
            ("Reflecting Pool beside a land", "hoard-and-bleed", ["Swamp", pool, "Mines of Moria"], [], [],
             ["Swamp", pool, "Mines of Moria"], 2, "2 B2"),
            # "{1}, {T}: Add {B}{R}.": the Bog's {B} pays it on turn 2. (The Ridge first: "0".)
            ("Shadowblood Ridge alone", "hoard-and-bleed", [ridge, bog], [], [], [bog, ridge], 2, "2 B1 R1"),
            # Before Turbulent Crater, tapped, of the same colours and a later name.
            ("Shadowblood Ridge beside a land", "hoard-and-bleed", ["Swamp", ridge, "Turbulent Crater"], [], [],
             ["Swamp", ridge, "Turbulent Crater"], 2, "2 B1 R1"),
            # "{2}, {T}: Add {B} for each Swamp you control.": nothing beside two Swamps, so Leechridden Swamp, tapped,
            # goes on turn 3, the third. (The Coffers first: "3 B3".)
            ("Cabal Coffers beside two Swamps", "eternal-agony", ["Swamp", "Swamp", coffers, leechridden], [], [],
             ["Swamp", "Swamp", leechridden, coffers], 4, "4 B4"),
            ("Cabal Coffers beside three Swamps", "eternal-agony", ["Swamp"] * 3 + [coffers, leechridden], [], [],
             ["Swamp"] * 3 + [coffers, leechridden], 4, "4 B4"),
            # {C}, or a colour for a mana ("{1}, {T}: Add one mana of any color"), placed as colourless, declared:
            # after a basic land that brings no colour, before a land of {C} alone, the later name.
            ("Opal Palace", "exponential-growth", ["Opal Palace", "Island", "Island", "Reliquary Tower"], [], [],
             ["Island", "Island", "Opal Palace", "Reliquary Tower"], 3, "3 U2 G1"),
            ("Hall of Oracles", "exponential-growth", ["Hall of Oracles", "Island", "Island", "Reliquary Tower"], [],
             [], ["Island", "Island", "Hall of Oracles", "Reliquary Tower"], 3, "3 U2 G1"),
            ("The Mycosynth Gardens", "hoard-and-bleed", [
                "The Mycosynth Gardens", "Swamp", "Swamp", "Treasure Vault"], [], [],
             ["Swamp", "Swamp", "The Mycosynth Gardens", "Treasure Vault"], 3, "3 B2 R1"))

    def test_mana_for_spells_of_one_kind(self):
        cavern, plaza, seedcore = "Cavern of Souls", "Plaza of Heroes", "The Seedcore"
        self.check(
            # "Spend this mana only to cast Phyrexian creature spells.": in full, four colours. So no colour is
            # missing when Polluted Delta finds its land: one that costs no life.
            ("The Seedcore", "creeping-corruption", [seedcore, "Watery Grave"], [], [], [seedcore, "Watery Grave"], 1,
             "1 W1 U1 B1 G1"),
            ("a fetch land beside The Seedcore", "creeping-corruption", [seedcore], [BLANK, "Polluted Delta"],
             ["Watery Grave", "Island", "Swamp"], [seedcore, "Swamp"], 2, "2 W1 U1 B2 G1"),
            # Six kinds of mana, Command Tower's five.
            ("hidden-legion's Cavern of Souls", "hidden-legion", [cavern, "Command Tower", "Forest"], [], [],
             [cavern, "Command Tower", "Forest"], 1, "1 W1 U1 B1 R1 G1"),
            # Placed as colourless, declared: after a basic land, before a land of {C} alone, the later name; and
            # before a coloured land that enters tapped.
            ("Plaza of Heroes", "perpetual-bloom", [plaza, "Forest", "Winding Canyons"], [], [],
             ["Forest", plaza, "Winding Canyons"], 2, "2 W1 G2"),
            ("chain-ignition's Cavern of Souls", "chain-ignition", [cavern, "Mountain", "Riptide Laboratory"], [], [],
             ["Mountain", cavern, "Riptide Laboratory"], 2, "2 U1 R2"),
            ("zada-hedron-grinder's Cavern of Souls", "zada-hedron-grinder", [cavern, "Mountain", "Kher Keep"], [], [],
             ["Mountain", cavern, "Kher Keep"], 2, "2 R2"),
            ("Cavern of Souls and a tapped land", "zada-hedron-grinder", [cavern, "Spinerock Knoll"], [], [],
             [cavern, "Spinerock Knoll"], 1, "1 R1"))
        # The colour that Plaza of Heroes makes is missing for a fetch land.
        self.check(("a fetch land beside Plaza of Heroes", "perpetual-bloom", [plaza], [BLANK, "Windswept Heath"],
                    ["Forest", "Plains", "Temple Garden"], [plaza, "Temple Garden"], 2, "2 W2 G2"))

    def test_the_land_a_paid_mulligan_bottoms(self):
        # Seven lands go back twice; the third seven is kept and gives up a
        # land: a real one before the Springs, though the land drop plays the
        # Springs last of these; among real lands the one it plays last. No
        # figure says which card is on the bottom of the library.
        for seven, bottom in (([SINK, *["Island"] * 6], "Island"),
                              ([SINK, *["Island"] * 5, "Command Beacon"], "Command Beacon"),
                              ([SINK, *["Island"] * 4, "Command Beacon", "Lonely Sandbar"], "Lonely Sandbar")):
            for held in (seven, seven[::-1]):
                with self.subTest(seven=held), pinned(dealt(held)):
                    game = deck_module("tidal-legion").ENGINE.commander_mulligan(
                        dealt(held), CARDS, land_cards("tidal-legion", held))
                    self.assertEqual((game.mulligan_attempt, game.library[0], Counter(seven) - Counter(game.hand)),
                                     (2, bottom, Counter([bottom])))


# Where the goldfish reads a land otherwise, by hand from the decks'
# declarations and its own table: the card, the terms of the order that it
# reads apart and each simulator's reading of them, here first (ANY: whatever
# the lands out give it). "colours" are those that count, for the new ones too;
# "kinds" all that it makes. A land of a condition is read here as the board
# has it, and by the goldfish as if the condition held; that it holds when it
# should is for each deck's own tests.
ANY = "any"


def makes(here, there):
    return {"colours": (here.replace("C", ""), there.replace("C", "")), "kinds": (here, there)}


FACE = {"by the hand": (True, False)}    # here a land of two faces breaks its tie by the hand; there, the front
IDLE = {"usable": (False, True)}    # untapped, with no mana to make yet: there, played ahead of a tapped land
POOL = {**makes(ANY, ""), **IDLE}
READ_APART = {
    "chain-ignition": {
        "Cascade Bluffs": makes("C", "URC"), "Riverpyre Verge": makes("R", "UR"), "Reflecting Pool": POOL,
        "Cavern of Souls": {"colours": ("", "UR")},                               # for a few spells alone
        "Riverglide Pathway // Lavaglide Pathway": FACE},
    "creeping-corruption": {"Reflecting Pool": POOL},
    "eternal-agony": {
        "Tainted Peak": makes("C", "BRC"), "Graven Cairns": makes("C", "BRC"),
        "Cabal Coffers": {**makes("", "B"), **IDLE}, "Blightstep Pathway // Searstep Pathway": FACE},
    "eternal-harvest": {"Twilight Mire": makes("C", "BGC"), "Darkbore Pathway": FACE},
    "gathering-shadow": {"Cascade Bluffs": makes("C", "URC"), "Gloomlake Verge": makes("U", "UB")},
    "hidden-legion": {"Reflecting Pool": POOL},
    "hoard-and-bleed": {
        "Shadowblood Ridge": {**makes("", "BR"), **IDLE}, "Spire of Industry": makes("C", "BRC"),
        "The Mycosynth Gardens": {"kinds": (ANY, "C")}, "Reflecting Pool": POOL},
    "perpetual-bloom": {
        "Wooded Bastion": makes("C", "WGC"),
        "Hushwood Verge": makes("G", "WG"), "Gathering Place": makes("C", "WGC"),
        "Plaza of Heroes": {"colours": ("", "WG")}},                              # for legendary spells alone
    "scorched-orbit": {"Lotus Field": {"played": (False, True)}},                 # there, two lands given up
    "exponential-growth": {
        "Flooded Grove": makes("C", "UGC"), "Overflowing Basin": {**makes("", "UG"), **IDLE},
        "Opal Palace": {"kinds": (ANY, "C")}, "Hall of Oracles": {"kinds": (ANY, "C")},
        "Simic Growth Chamber": {"played": (True, False)}},                       # there, no land to return
    "stampede-acres": {"Fire-Lit Thicket": makes("C", "RGC"), "Wooded Bastion": makes("C", "WGC")},
    "the-white-forge": {"Nykthos, Shrine to Nyx": makes("C", "WC")},              # there, its {2} ability
    "verdant-tide": {
        "Nykthos, Shrine to Nyx": makes("G", "GC"),
        "The Shire": {"usable": (False, True)},          # here, always tapped; there, with a legendary creature
        "Elven Passage": {"usable": (True, False)}},     # there, no Elf in a card that it plays as a land
    "witherbloom-the-balancer": {"Tainted Wood": makes("C", "BGC"), "Twilight Mire": makes("C", "BGC")},
    "zada-hedron-grinder": {"Cavern of Souls": {"colours": ("", "R")}},
    # What a land makes there, by what it makes here, once one of the hand is played, on the turn it is (None: the
    # cause is not on this board).
    TITAN: {
        # There, {C}{C} only where a card was exiled from the hand as it entered.
        "Ugin's Labyrinth": lambda drop, played, here: None if drop.exiled[played] else here - 1,
        # There, more than its {C}, and Forsaken Monument's, only with three artifacts out.
        "Urza's Workshop": lambda drop, played, here: 1 + drop.game.has_forsaken if drop.artifacts < 3 else None,
        # Here, one more once Extraplanar Lens exiled a Wastes.
        "Wastes": lambda drop, played, here: here - 1 if drop.game.lens_doubles else None,
        # Each takes two lands by a rule of its own (RuinsTests), so where the two differ a drop of the Ruins is not
        # compared; where they are the same it is, like any other.
        "Scorched Ruins": None},
}
NOT_THERE = {"a real land", "costs no life"}    # the terms that the goldfish has not: every land is both
IDENTITY = {row["id"]: [colour for colour in "WUBRG" if colour in row["colors"]]
            for row in json.loads((ROOT / "data" / "index.json").read_text())["commanders"]}
GAMES, TURNS = 200, 8


def word(symbols):
    return "".join(symbol for symbol in "WUBRGC" if symbol in symbols)


def letters(mana):
    return "".join(symbol for symbol in "WUBRGC" if mana & engine.BIT[symbol])


def order(read):
    """The land played and the land that it finds, or the face it is played as,
    by a reading of the board: the order of LandPlace, of its find and of the
    faces (Game.choose_face), written out. A reading maps a
    card, a term and where the card is (the number of a land out, "hand", or
    the fetch land that would find it) to a value."""
    out = {colour for (_, _, where), colours in read.items() if isinstance(where, int) for colour in colours}

    def place(name, where, usable, own_term):
        colours, kinds = read[name, "colours", where], read[name, "kinds", where]
        return usable, len(set(colours) - out), own_term, len(colours), len(kinds)

    def found(fetch):
        lands = {name: read[fetch, "usable", name] for name, term, where in read
                 if (term, where) == ("costs no life", fetch)}
        return max(lands, default=None, key=lambda name: (*place(
            name, fetch, lands[name], lands[name] and read[name, "costs no life", fetch]), name))

    def in_hand(name):
        if (name, "usable", "hand") in read:
            return *place(name, "hand", read[name, "usable", "hand"], read[name, "a real land", "hand"]), name
        if (land := found(name)) is None:
            return False, -1, True, 0, 0, name
        return *place(land, name, read[name, "usable", land], True), name

    def face(land):
        held = {name: read.get((name, "colours", "hand")) for name in playable - {land}}
        held |= {name: read[find, "colours", name] if (find := found(name)) else ""
                 for name, colours in held.items() if colours is None}
        return max(read[land, "faces", "hand"], key=lambda colour: (
            colour not in out, read[land, "by the hand", "hand"] and -sum(
                read[name, "copies", "hand"] for name in held if colour in held[name])))

    playable = {name for (name, term, _), value in read.items() if term == "played" and value}
    land = max(playable, key=in_hand, default=None)
    with_it = None
    if (land, "faces", "hand") in read:
        with_it = face(land)
    elif land in playable and (land, "usable", "hand") not in read:
        with_it = found(land)
    return (land, with_it), {name: in_hand(name) for name in playable}


@cache
def goldfish_context(deck_id):
    """What the goldfish reads of a deck, the blank card with it."""
    deck = deck_data(deck_id)
    context = exporter.build_goldfish_context(
        deck_module(deck_id).ENGINE.build_decklist(deck), deck, METADATA, deck["commander"], IDENTITY[deck_id], deck_id)
    blank = exporter.build_goldfish_profile(BLANK, {**CARDS[BLANK], "mana_cost": "{9}"}, None, IDENTITY[deck_id],
                                            deck["commander"])
    return {**context, "profiles": {**context["profiles"], BLANK: blank}}


class LandDrop:
    """One land drop of a game, the same hand and board read by both
    simulators; ``played`` is the land that this one plays. ``here`` and
    ``there``, the goldfish's: the land, and the land that it finds or the face
    it is played as."""

    def __init__(self, deck_id, game, played, context):
        self.game, self.context, self.identity = game, context, IDENTITY[deck_id]
        self.profiles = profiles = context["profiles"]
        self.apart = READ_APART.get(deck_id, {})
        self.lands, self.permanents = [], []
        for name, turn in zip(game.lands, game.came_out):
            land = exporter.put_land_onto_battlefield(
                name, turn, False, self.permanents, self.lands, profiles, self.identity)
            if name in game.faces:     # the face that is out, whichever the goldfish would have played
                land["manaAtoms"] = [set(letters(mana)) for mana in game.faces[name]]
                self.lands[-1]["colors"] = set().union(*land["manaAtoms"])
        for name in game.rocks + game.creatures + game.others + [context["commanderName"]] * game.commander_out:
            self.permanents.append({"name": name, "kind": "spell", "manaAtoms": []})
        there = self.goldfish_plays(game.hand)
        self.here = played, game.would_find(game.deck.lands[played], game.colours_out()) if self.fetch(played) else None
        self.there = there, self.goldfish_finds(there, game.library) if self.fetch(there) else None
        if played in game.engine.faces:
            with patch.object(game, "hand", [card for card in game.hand if card != played]):
                self.here = played, letters(engine.bits_of(game.choose_face(played)))
        if there and profiles[there]["landFaces"]:
            self.there = there, word(set().union(*exporter.put_land_onto_battlefield(
                there, game.turn, False, [*self.permanents], [*self.lands], profiles, self.identity)["manaAtoms"]))
        self.read, self.goldfish = self.reading(), self.goldfish_reading()
        grants = {name: (types, 0) for name, (types, _) in game.engine.grants.items()}
        with patch.object(game.engine, "grants", grants):
            self.plain = self.reading()        # but for the colour that a land out grants the others
        # A land that has that colour alone to make is usable all the same.
        self.plain |= {key: value for key, value in self.read.items() if key[1] == "usable"}

    def fetch(self, name):
        return hasattr(self.game.deck.lands.get(name), "finds")

    def goldfish_plays(self, hand):
        return exporter.choose_land_to_play(list(hand), self.lands, self.permanents, self.game.turn,
                                            list(self.game.library), self.context, self.context["handOnlyPieces"])

    def goldfish_finds(self, fetch, library):
        return exporter.crack_target(fetch, list(library), self.profiles, self.identity, self.lands, self.permanents,
                                     [card for card in self.game.hand if card != fetch], take=False)[0]

    def reading(self):
        """The mana simulation's."""
        game, deck, lands, read = self.game, self.game.engine, self.game.deck.lands, {}

        def mana(name, where, entered=True):
            made = game.land_makes(name, entered) if where == "out" else game.would_make(name)
            colourless = made and (name in deck.colourless_too or name in deck.copies and any(
                game.could_make(other) & engine.COLOURLESS for other in game.lands))
            kinds = letters(engine.bits_of(made) | engine.COLOURLESS * bool(colourless))
            read[name, "colours", where] = "" if lands[name].placed_as_colourless else kinds.replace("C", "")
            if where != "out":
                read[name, "kinds", where] = kinds

        for number, (name, entered) in enumerate(game.lands_out()):
            mana(name, "out", entered)
            read[name, "colours", number] = read.pop((name, "colours", "out"))
        for name in {name for name in game.hand if self.profiles[name]["isLand"]}:
            read[name, "played", "hand"] = name in game.cards.land_set and (
                len(game.lands) >= deck.land(name).gives_up)
            if not read[name, "played", "hand"]:
                continue
            read[name, "copies", "hand"] = game.hand.count(name)
            if name in deck.faces:
                read[name, "faces", "hand"] = [letters(engine.bits_of(face)) for face in deck.faces[name]]
                read[name, "by the hand", "hand"] = True
            if not self.fetch(name):
                mana(name, "hand")
                read[name, "usable", "hand"] = read[name, "kinds", "hand"] != "" and not (
                    game.enters_tapped(name) or lands[name].creature)
                read[name, "a real land", "hand"] = game.cards.is_a(name, "Land")
                continue
            for found in deck.of_types[lands[name].finds].intersection(game.library):
                mana(found, name)
                read[name, "usable", found] = read[found, "kinds", name] != "" and not (
                    game.found_tapped(lands[name], found) or lands[found].creature)
                read[found, "costs no life", name] = not lands[found].pays_life
        return read

    def goldfish_reading(self):
        read, colours_of = {}, exporter.land_colors
        for number, land in enumerate(self.lands):
            read[land["name"], "colours", number] = word(land["colors"] & {*self.identity})

        def usable(name, library=()):
            return exporter.land_play_score(name, list(self.game.hand), self.lands, self.permanents, self.game.turn,
                                            library, self.context)[0] > 0

        def mana(name, where, colours):
            read[name, "colours", where] = word(colours & {*self.identity})
            read[name, "kinds", where] = word(colours)

        for name in {name for name in self.game.hand if self.profiles[name]["isLand"]}:
            read[name, "played", "hand"] = self.goldfish_plays([name]) == name
            if not read[name, "played", "hand"]:
                continue
            read[name, "copies", "hand"] = self.game.hand.count(name)
            if self.profiles[name]["landFaces"]:
                read[name, "faces", "hand"] = [word(set().union(*face)) for face in self.profiles[name]["landFaces"]]
                read[name, "by the hand", "hand"] = False
            if not self.fetch(name):
                mana(name, "hand", colours_of(self.profiles[name]))
                read[name, "usable", "hand"], read[name, "a real land", "hand"] = usable(name), True
                continue
            for found in {found for found in self.game.library if self.goldfish_finds(name, [found])}:
                mana(found, name, colours_of(self.profiles[found], played=False))
                read[name, "usable", found], read[found, "costs no life", name] = usable(name, [found]), True
        return read

    def faults(self):
        """What is wrong on this board: a land whose place here is not that of
        what it is read as, a choice of either that is not that of its reading,
        and each card and term read apart otherwise than the list has it."""
        choice, places = order(self.read)
        ranked = {name: tuple(self.game.land_rank(name, self.game.colours_out())) for name in places}
        if (choice, places) != (self.here, ranked):
            yield "this simulator's order", choice, places, self.here, ranked
        if order(self.goldfish)[0] != self.there:
            yield "the goldfish's order", order(self.goldfish)[0], self.there
        granted = {letters(colour) for name, (_, colour) in self.game.engine.grants.items() if name in self.game.lands}
        for (name, term, where), here in self.plain.items():
            value = self.read[name, term, where]
            if term != "kinds" and value != (word({*here, *granted}) if term == "colours" else here):
                yield "granted", name, term, where, here, value
        for name, term, where in self.plain.keys() | self.goldfish.keys():
            here, there = (read.get((name, term, where)) for read in (self.plain, self.goldfish))
            known = self.apart.get(name, {}).get(term, ("", ""))
            if here == there or term in NOT_THERE and there or (
                    None in (here, there) and "played" in self.apart.get(name, {})):
                continue
            if known[0] not in (here, ANY) or there not in known[1:]:
                yield "read apart", name, term, where, here, there

    def as_the_goldfish(self):
        """The choice here, were each listed term of each listed card, the two
        terms that the goldfish has not and the colour a land out grants read
        as the goldfish reads them, and all else as here."""
        read = dict(self.plain)
        for (name, term, where), value in self.goldfish.items():
            if term in NOT_THERE or term in self.apart.get(name, ()) or "played" in self.apart.get(name, ()):
                read[name, term, where] = value
        return order(read)[0]


def titan_order(read):
    """The lands of the hand by titan-convergence's own order (owner decision
    2026-12-29), written out: how much all the lands make this turn once it is
    played, its place beside the lands out and its name; the highest is played.
    ``read``: by the land of the hand the lands out with it and what each makes,
    None where it cannot be played."""
    out, lands = read
    places = {"Ancient Tomb": 8, "Eldrazi Temple": 8, "Ugin's Labyrinth": 8, "Urza's Workshop": 6, "Eye of Ugin": 0,
              "Planar Nexus": 7 if {"Urza's Mine", "Urza's Power Plant", "Urza's Tower"} & {*out} else 4,
              "Scorched Ruins": -1}
    return {name: (-1, -1, name) if after is None else (
        sum(after[1][land] * copies for land, copies in after[0].items()), places.get(name, 3), name)
        for name, after in lands.items()}


class TitanLandDrop:
    """One land drop of titan-convergence, the same hand and board read by both
    simulators before it is made. Rebuilt for the goldfish is what the order
    reads: the lands, Ugin's Labyrinth among them with or without a card exiled
    (``exiled_before``: what the drop that played it read), the artifacts that
    Urza's Workshop counts, Forsaken Monument, Extraplanar Lens and Ugin, all
    out since an earlier turn. Not rebuilt: whether a rock is tapped or spent;
    and the artifacts that are no source of mana, of which the mana simulation
    keeps none, those its loop pays for included, so that after such a turn the
    count can be short, in both readings alike."""

    def __init__(self, game, context, exiled_before=frozenset()):
        self.game, self.context, self.profiles = game, context, context["profiles"]
        self.apart, self.lands, self.permanents = READ_APART[TITAN], [], []
        self.exiled, self.exiled_before = {}, exiled_before
        for name in game.battlefield_lands:
            land = exporter.put_land_onto_battlefield(name, 1, False, self.permanents, self.lands, self.profiles, [])
            if name == "Ugin's Labyrinth" and exiled_before:
                land["manaAtoms"] = [{"C"}, {"C"}]
            elif name == "Gemstone Caverns" and game.caverns_lucky:
                land["manaAtoms"] = [set("WUBRG")]
        artifacts = [*game.battlefield_rocks, *game.battlefield_baubles, *["Forsaken Monument"] * game.has_forsaken,
                     *["Extraplanar Lens"] * game.has_lens]
        self.artifacts = len(artifacts)
        for name in [*artifacts, *["Ugin, Eye of the Storms"] * game.ugin_out]:
            exporter.resolve_cast_effects(name, self.profiles[name], 1, exporter.GoldfishManaPool([]), [], [],
                                          self.permanents, self.lands, self.profiles, ["C"])
        hand = {name for name in game.hand if game._is_land(name)}
        self.here = {name: (*game._land_priority(name), name) for name in hand}
        self.there = {name: exporter.land_play_score(name, list(game.hand), self.lands, self.permanents, 2, [], context)
                      for name in hand}
        self.plays = exporter.choose_land_to_play(list(game.hand), self.lands, self.permanents, 2, [], context,
                                                  context["handOnlyPieces"])
        self.read = [*game.battlefield_lands], {name: self.reading(name) for name in hand}
        self.goldfish_read = self.read[0], {name: self.goldfish_reading(name) for name in hand}

    def reading(self, name):
        """The lands out with ``name`` and the mana that each makes, by the
        mana simulation; the same by the goldfish below."""
        if len(self.game.battlefield_lands) < self.game.cards.gives_up[name]:
            return None
        lands = self.game._lands_with(name)
        return Counter(lands), {land: 0 if land == name == "Mirrorpool" else self.game._land_mana(land, lands)
                                for land in lands}

    def goldfish_reading(self, name):
        if self.there[name][0] < 0:
            return None
        board, lands = list(self.permanents), list(self.lands)
        # What the Labyrinth has exiled once this one is played.
        self.exiled[name] = set() if name == "Ugin's Labyrinth" else self.exiled_before
        exporter.drop_land(name, 2, [], list(self.game.hand), board, lands, self.profiles, self.context, False,
                           self.exiled[name] if name == "Ugin's Labyrinth" else set(), [])
        made = {land["name"]: 0 for land in lands}
        for record in board:
            if record["kind"] == "land":
                made[record["name"]] = sum(atom.source is record for atom in exporter.board_mana(
                    board, 2, self.profiles))
        return Counter(land["name"] for land in lands), made

    def faults(self):
        """As ``LandDrop.faults``, of the whole order: its lowest is the land
        that a paid mulligan bottoms first."""
        if titan_order(self.read) != self.here:
            yield "this simulator's order", titan_order(self.read), self.here
        if titan_order(self.goldfish_read) != self.there:
            yield "the goldfish's order", titan_order(self.goldfish_read), self.there
        for name, after in self.read[1].items():
            there = self.goldfish_read[1][name]
            if (after is None) != (there is None):
                yield "played", name, after, there
            if None in (after, there):
                continue
            if after[0] != there[0]:
                if name != "Scorched Ruins":
                    yield "takes", name, after[0], there[0]
                continue
            for land in after[1].keys() & there[1].keys():
                here = after[1][land]
                known = self.apart.get(land)
                if here != there[1][land] and (known is None or known(self, name, here) != there[1][land]):
                    yield "read apart", name, land, here, there[1][land]


def played(places):
    place = max(places.values(), default=(-1, -1, None))
    return place[2] if place[0] >= 0 else None


def titan_drops(game, turns):
    """What ``BothSimulatorsTests.drops`` says of a game of titan-convergence,
    played with its ten turns."""
    seen, drop_land, exiled = [], game.drop_land, set()

    def read_by_both():
        drop, out = TitanLandDrop(game, goldfish_context(TITAN), exiled), tuple(game.battlefield_lands)
        faults, best = list(drop.faults()), played(titan_order(drop.read))
        here = game.battlefield_lands[-1] if drop_land() else None
        exiled.update(drop.exiled.get(here, ()))
        if here != best:
            faults.append(("not the order's land", best, here))
        # All that the two read apart is listed, or a fault: the order on the goldfish's reading.
        seen.append((len(seen) + 1, out, (here, None), (drop.plays, None), faults,
                     (played(titan_order(drop.goldfish_read)), None)))
        return here is not None

    game.drop_land = read_by_both
    simulation = deck_module(TITAN).ENGINE
    simulation.play(game, engine.new_record(simulation.deck))
    return seen[:turns]


class TitanConvergenceOrderTests(unittest.TestCase):
    """titan-convergence's land order, declared once in its module
    (``land_place``), in whole games of both simulators: the mana of each turn,
    by hand from the card texts. Nothing is cast: the other cards are blanks."""

    def mana(self, hand, draws, turns):
        """The mana of each turn by the mana simulation and by the goldfish."""
        order, context = dealt(hand, draws), goldfish_context(TITAN)
        with pinned(order):
            here = deck_module(TITAN).ENGINE.run_simulation(list(order), CARDS, 1)["mana_by_turn"]
            there, _ = exporter.simulate_goldfish_game(list(order), context, 6)
        return [here[turn][0] for turn in range(1, turns + 1)], [there[turn]["availableMana"]
                                                                 for turn in range(1, turns + 1)]

    def test_the_most_mana_this_turn_then_the_lands_place(self):
        mine, tower, plant, nexus = "Urza's Mine", "Urza's Tower", "Urza's Power Plant", "Planar Nexus"
        for label, hand, draws, mana in (
                # "{T}: Add {C}{C}." before a Wastes, the later name.
                ("two mana", ["Wastes", "Ancient Tomb"], [], [2, 3]),
                # The Mine with the other two out: {C}{C} each and the Tower's {C}{C}{C}, before the Wastes drawn.
                ("the third of Urza's lands", [mine, tower, plant], [BLANK, BLANK, "Wastes"], [1, 2, 7, 8]),
                # The Nexus is every nonbasic land type: before the Tower and the Wastes, and beside it the Tower
                # makes three.
                ("Planar Nexus", ["Wastes", tower, nexus], [], [1, 4, 5]),
                # A card of mana value 7 or more to exile (a blank's nine): {C}{C}.
                ("the Labyrinth, a card exiled", ["Wastes", "Ugin's Labyrinth"], [], [2, 3]),
                # On turn 3 the Ruins, for the two lands out, and a second Wastes both make four: the Wastes; on
                # turn 4 the Ruins take both Wastes, two and four.
                ("the Ruins wait", ["Wastes", "Wastes", "Ancient Tomb", "Scorched Ruins"], [], [2, 3, 4, 6]),
                # "This land enters tapped.": after the lands that make mana at once, and before the Eye, with none.
                ("tapped", ["Mirrorpool", "Eye of Ugin", "Buried Ruin"], [], [1, 1, 2])):
            for held in (hand, hand[::-1]):
                with self.subTest(label, hand=held):
                    self.assertEqual(self.mana(held, draws, len(mana)), (mana, mana))

    def test_the_land_a_paid_mulligan_of_lands_bottoms(self):
        # The Ruins, which cannot be played on an empty battlefield, before the Eye, with no mana; without them the
        # Eye, before Mirrorpool, tapped.
        for seven, bottomed in ((["Scorched Ruins", "Eye of Ugin", "Urza's Mine", *["Wastes"] * 4], "Scorched Ruins"),
                                (["Eye of Ugin", "Mirrorpool", "Buried Ruin", *["Wastes"] * 4], "Eye of Ugin")):
            for held in (seven, seven[::-1]):
                with self.subTest(seven=held), pinned(dealt(held)):
                    game = deck_module(TITAN).ENGINE.commander_mulligan(dealt(held), CARDS, land_cards(TITAN, held))
                    library, hand = exporter.commander_mulligan_goldfish(dealt(held), goldfish_context(TITAN))
                    self.assertEqual((game.library[0], len(game.hand), library[0], len(hand)),
                                     (bottomed, 6, bottomed, 6))


class RuinsTests(unittest.TestCase):
    """The two lands that Scorched Ruins ("sacrifice two untapped lands
    instead") take in each simulator, by the lands out in the order played.
    The mana simulation: the land that makes least as the board stands, the
    first played of equals, then so again without it. The goldfish
    (least_mana_first): the least mana, a land whose text can make more
    counted one higher, whether it does or not, and Forsaken Monument's not
    counted; then the fewest colours; then the first name. The boards with a
    lucky Gemstone Caverns pin that colour term alone: no game of the goldfish
    reaches them, since there the Caverns never have their luck counter
    (tests/fixtures/goldfish_mana.json)."""

    def test_the_two_lands_that_each_takes(self):
        tomb, temple, strip, cavern = "Ancient Tomb", "Eldrazi Temple", "Strip Mine", "Gemstone Caverns"
        mine, plant, tower = "Urza's Mine", "Urza's Power Plant", "Urza's Tower"
        shrine = "Shrine of the Forsaken Gods"
        for label, out, monument, here, there in (
                # One each, against the Temple's two; there the Tower counts two, and the Temple goes by name.
                ("the Tower alone", [temple, "Wastes", tower], False, ["Wastes", tower], ["Wastes", temple]),
                ("the Tower beside two of two", [tomb, temple, "Wastes", tower], False, ["Wastes", tower],
                 ["Wastes", tomb]),
                ("the Shrine", [temple, "Wastes", shrine], False, ["Wastes", shrine], ["Wastes", temple]),
                # {C} each: the first two played; the first two names.
                ("equal lands", ["Wastes", strip, "Blast Zone"], False, ["Wastes", strip], ["Blast Zone", strip]),
                # One mana of any colour is as much as {C}, and five colours: there it stays, though its name is first.
                ("colours", [cavern, "Wastes", strip], False, [cavern, "Wastes"], [strip, "Wastes"]),
                # The Monument adds one to a land tapped for {C}: the Caverns make least here.
                ("colours, the Monument out", ["Wastes", strip, cavern], True, ["Wastes", cavern], [strip, "Wastes"]),
                # All three out: two, two and three. Without the Mine the Plant makes one, less than the Tomb. There
                # two each, and the Tomb and the Mine are the first names.
                ("Urza's three", [mine, tomb, plant, tower], False, [mine, plant], [tomb, mine])):
            with self.subTest(label):
                simulation = deck_module(TITAN).ENGINE
                game = simulation.new_game([], simulation.cards_of([], METADATA, {"Scorched Ruins"}))
                game.battlefield_lands, game.hand = [*out], ["Scorched Ruins"]
                game.has_forsaken, game.caverns_lucky = monument, cavern in out
                left = TitanLandDrop(game, goldfish_context(TITAN)).goldfish_read[1]["Scorched Ruins"][0]
                self.assertTrue(game.drop_land())
                self.assertEqual([Counter(out) - left, Counter(out) - Counter(game.battlefield_lands)],
                                 [Counter(there), Counter(here)])


class BothSimulatorsTests(unittest.TestCase):
    """The same land drops through both simulators. In titan-convergence both
    go by its own order (``TitanLandDrop``). Elsewhere the goldfish keeps its own
    rule (land_play_score: usable this turn, new colours, colours, kinds of
    mana, name): it has no term for a spell // land card nor for the life that
    a find costs, counts no colour that a land grants the others, and reads
    the lands of READ_APART otherwise. On every board, whatever is played, the
    two read nothing else apart, each chooses by the order from what it reads,
    and this order, with all of that read as the goldfish reads it, gives the
    goldfish's choice, the land that a fetch land finds and the face of a land
    of two with it. Not compared: the lands a search spell finds and, but in
    titan-convergence, those a paid mulligan bottoms."""

    def drops(self, deck_id, game, turns):
        """A game played out, each of its land drops read by both: turn, lands
        out, the two choices (the land, and what it finds), what is wrong and
        the choice here with the listed readings of the goldfish."""
        if deck_id == TITAN:
            return titan_drops(game, turns)
        seen, land_to_play = [], game.land_to_play

        def read_by_both():
            land = land_to_play()
            drop = LandDrop(deck_id, game, land, goldfish_context(deck_id))
            seen.append((game.turn, tuple(game.lands), drop.here, drop.there, list(drop.faults()),
                         drop.as_the_goldfish()))
            return land

        game.land_to_play = read_by_both
        for turn in range(1, turns + 1):
            game.play_turn(turn)
        return seen

    def dealt_drops(self, deck_id, hand, draws, library, turns):
        order = dealt(hand, draws, library)
        with pinned(order):
            game = deck_module(deck_id).ENGINE.commander_mulligan(list(order), CARDS, land_cards(deck_id, order))
        return self.drops(deck_id, game, turns)

    def test_a_land_whose_mana_is_all_granted_is_usable_in_both(self):
        # Beside Urborg, "Each land is a Swamp in addition to its other land
        # types.", Cabal Coffers makes {B}: on turn 2, before Leechridden
        # Swamp, tapped. (Once it is out its ability counts two Swamps, one
        # short of making more than the {2} it costs.)
        urborg, coffers = "Urborg, Tomb of Yawgmoth", "Cabal Coffers"
        for hand in ([urborg, coffers, "Leechridden Swamp"], ["Leechridden Swamp", coffers, urborg]):
            with self.subTest(hand=hand):
                self.assertEqual([drop[1:5] for drop in self.dealt_drops("eternal-agony", hand, [], [], 3)], [
                    (out, (land, None), (land, None), []) for out, land in (
                        ((), urborg), ((urborg,), coffers), ((urborg, coffers), "Leechridden Swamp"))])

    def test_no_land_drop_differs_but_for_a_listed_cause(self):
        for deck_id in EVERY_DECK:
            simulation = deck_module(deck_id).ENGINE
            decklist = simulation.build_decklist(deck_data(deck_id))
            lands = {name for name in decklist if simulation.is_land(name, METADATA)}
            random.seed(20261230)
            seen = [drop for _ in range(GAMES) for drop in self.drops(
                deck_id, simulation.commander_mulligan(decklist, METADATA, lands), TURNS)]
            with self.subTest(deck_id):
                self.assertGreater(sum(here[0] is not None for _, _, here, *_ in seen), 4 * GAMES)
                self.assertEqual([drop for drop in seen if drop[-2] or drop[-1] != drop[3]], [])

    def test_each_listed_cause_is_there(self):
        """One game a cause, played from the hand, the draws and the library:
        the turn, and the land that each simulator plays on it, a fetch land
        with the land that it finds, a land of two faces with its face. A cause that is gone comes off the list."""
        cavern, pool, tower, forest = "Cavern of Souls", "Reflecting Pool", "Command Tower", "Snow-Covered Forest"
        nykthos, growth, mire = "Nykthos, Shrine to Nyx", "Simic Growth Chamber", "Bloodstained Mire"
        riverglide, blightstep = "Riverglide Pathway // Lavaglide Pathway", "Blightstep Pathway // Searstep Pathway"
        darkbore = "Darkbore Pathway"
        games = (
            ("chain-ignition", "Cascade Bluffs", ["Cascade Bluffs", "Mountain"], [], [], 1, "Mountain",
             "Cascade Bluffs"),
            ("chain-ignition", "Riverpyre Verge", ["Riverpyre Verge", tower], [], [], 1, tower, "Riverpyre Verge"),
            ("chain-ignition", cavern, [cavern, "Mountain"], [], [], 1, "Mountain", cavern),
            ("chain-ignition", pool, [tower, pool, "Mountain"], [], [], 2, pool, "Mountain"),
            ("creeping-corruption", pool, [tower, pool, "Swamp"], [], [], 2, pool, "Swamp"),
            ("eternal-agony", "Tainted Peak", ["Tainted Peak", "Swamp"], [], [], 1, "Swamp", "Tainted Peak"),
            # Alone, a land whose colours another mana pays for, against one that makes a colour, or enters tapped.
            ("eternal-harvest", "Twilight Mire", ["Twilight Mire", "Swamp"], [], [], 1, "Swamp", "Twilight Mire"),
            ("exponential-growth", "Flooded Grove", ["Flooded Grove", "Forest"], [], [], 1, "Forest", "Flooded Grove"),
            ("exponential-growth", "Overflowing Basin", ["Overflowing Basin", "Forest"], [], [], 1, "Forest",
             "Overflowing Basin"),
            ("exponential-growth", "Overflowing Basin", ["Overflowing Basin", "Dreamroot Cascade"], [], [], 1,
             "Dreamroot Cascade", "Overflowing Basin"),
            ("gathering-shadow", "Cascade Bluffs", ["Cascade Bluffs", "Island"], [], [], 1, "Island",
             "Cascade Bluffs"),
            ("perpetual-bloom", "Wooded Bastion", ["Wooded Bastion", "Plains"], [], [], 1, "Plains", "Wooded Bastion"),
            ("stampede-acres", "Fire-Lit Thicket", ["Fire-Lit Thicket", "Forest"], [], [], 1, "Forest",
             "Fire-Lit Thicket"),
            ("stampede-acres", "Wooded Bastion", ["Wooded Bastion", "Plains"], [], [], 1, "Plains", "Wooded Bastion"),
            ("witherbloom-the-balancer", "Twilight Mire", ["Twilight Mire", "Swamp"], [], [], 1, "Swamp",
             "Twilight Mire"),
            # The basic land's mana pays for a colour, a kind of mana more than the other's {C}, though it counts
            # for no colour; the goldfish does not read the ability, and takes the later name.
            ("hoard-and-bleed", "The Mycosynth Gardens", ["Swamp", "The Mycosynth Gardens", "Treasure Vault"], [], [],
             2, "The Mycosynth Gardens", "Treasure Vault"),
            ("exponential-growth", "Opal Palace", ["Island", "Opal Palace", "Reliquary Tower"], [], [], 2,
             "Opal Palace", "Reliquary Tower"),
            ("exponential-growth", "Hall of Oracles", ["Island", "Hall of Oracles", "Reliquary Tower"], [], [], 2,
             "Hall of Oracles", "Reliquary Tower"),
            ("eternal-agony", "Graven Cairns", ["Graven Cairns", "Swamp"], [], [], 1, "Swamp", "Graven Cairns"),
            ("eternal-agony", "Cabal Coffers", ["Mountain", "Cabal Coffers", "Shivan Gorge"], [], [], 2,
             "Shivan Gorge", "Cabal Coffers"),
            ("gathering-shadow", "Gloomlake Verge", ["Gloomlake Verge", "Darkslick Shores"], [], [], 1,
             "Darkslick Shores", "Gloomlake Verge"),
            ("hidden-legion", pool, [tower, pool, "Swamp"], [], [], 2, pool, "Swamp"),
            ("hoard-and-bleed", "Shadowblood Ridge", ["Shadowblood Ridge", "Swamp"], [], [], 1, "Swamp",
             "Shadowblood Ridge"),
            ("hoard-and-bleed", "Spire of Industry", ["Spire of Industry", "Swamp"], [], [], 1, "Swamp",
             "Spire of Industry"),
            ("hoard-and-bleed", pool, [tower, pool, "Swamp"], [], [], 2, pool, "Swamp"),
            # Untapped, with no mana to make yet, against a land that enters tapped.
            ("hoard-and-bleed", pool, [pool, "Mines of Moria"], [], [], 1, "Mines of Moria", pool),
            ("hoard-and-bleed", "Shadowblood Ridge", ["Shadowblood Ridge", "Bojuka Bog"], [], [], 1, "Bojuka Bog",
             "Shadowblood Ridge"),
            ("eternal-agony", "Cabal Coffers", ["Swamp", "Cabal Coffers", "Leechridden Swamp"], [], [], 2,
             "Leechridden Swamp", "Cabal Coffers"),
            ("perpetual-bloom", "Hushwood Verge", ["Hushwood Verge", tower], [], [], 1, tower, "Hushwood Verge"),
            # With no basic land out it makes {C} from its second turn on: Eiganjo's {W} is out, {G} missing.
            ("perpetual-bloom", "Gathering Place", [
                "Gathering Place", "Eiganjo, Seat of the Empire", "Boseiju, Who Endures"],
             [BLANK, BLANK, "Plains"], [], 3, "Boseiju, Who Endures", "Plains"),
            ("perpetual-bloom", "Plaza of Heroes", ["Plaza of Heroes", "Forest"], [], [], 1, "Forest",
             "Plaza of Heroes"),
            ("the-white-forge", nykthos, [nykthos, "Plains"], [], [], 1, "Plains", nykthos),
            ("verdant-tide", nykthos, [nykthos, forest], [], [], 1, forest, nykthos),
            # Marwyn, a legendary creature, is cast on turn 3.
            ("verdant-tide", "The Shire", [*[forest] * 4, "The Shire", "Marwyn, the Nurturer"], [], [], 4,
             forest, "The Shire"),
            ("verdant-tide", "Elven Passage", [forest, "Elven Passage", GARDEN], [], [forest], 2,
             ("Elven Passage", forest), GARDEN),
            ("witherbloom-the-balancer", "Tainted Wood", ["Tainted Wood", "Swamp"], [], [], 1, "Swamp",
             "Tainted Wood"),
            ("zada-hedron-grinder", cavern, [cavern, "Mountain"], [], [], 1, "Mountain", cavern),
            ("scorched-orbit", "Lotus Field", ["Swamp", "Forest", "Lotus Field", "Bojuka Bog"], [], [], 3,
             "Bojuka Bog", "Lotus Field"),
            ("exponential-growth", growth, [growth], [], [], 1, growth, None),
            # {C}{C} from either here, the last name; there the Labyrinth makes one, with no card to exile.
            (TITAN, "Ugin's Labyrinth", ["Ugin's Labyrinth", "Ancient Tomb", *["Wastes"] * 5], ["Wastes"], [], 1,
             "Ugin's Labyrinth", "Ancient Tomb"),
            # The Labyrinth out since turn 1, and a Wastes: the Ruins take both, for four in both. A second Wastes makes
            # four here, and goes first; there three, as no card of the hand had mana value 7.
            (TITAN, "Ugin's Labyrinth out", ["Ugin's Labyrinth", "Wastes", "Wastes", "Scorched Ruins", *[KEY] * 3],
             [KEY] * 3, [], 3, "Wastes", "Scorched Ruins"),
            # Beside the Cave the Workshop makes two here: three mana, against two with a Wastes. There, two each way.
            (TITAN, "Urza's Workshop", ["Urza's Workshop", "Urza's Cave", "Wastes"], [], [], 2, "Urza's Cave",
             "Wastes"),
            # Extraplanar Lens, cast on turn 3, exiled a Wastes: the two out and a third make six here, or five with
            # Planar Nexus; there one each, and the Nexus goes first.
            (TITAN, "Wastes", ["Extraplanar Lens", *["Wastes"] * 4], [BLANK, BLANK, BLANK, "Planar Nexus"], [], 4,
             "Wastes", "Planar Nexus"),
            # Eldrazi Temple, a Wastes and Urza's Tower out: here the Ruins take the last two, 2 + 4; there the
            # Tower stays for the mana it would make beside the two others, 1 + 4, as much as with a second Wastes.
            (TITAN, "Scorched Ruins", ["Eldrazi Temple", "Wastes", "Urza's Tower", "Scorched Ruins"],
             [BLANK, BLANK, BLANK, "Wastes"], [], 4, "Scorched Ruins", "Wastes"),
            ("tidal-legion", "a spell // land card", ["Island", SINK, "Command Beacon"], [], [], 2, "Command Beacon",
             SINK),
            ("eternal-agony", "a granted colour", ["Urborg, Tomb of Yawgmoth", "Mountain", "Mountain", "Haunted Ridge"],
             [], [], 3, "Mountain", "Haunted Ridge"),
            # Swamp, for no life, or Blood Crypt: as the only land in the hand, and beside a Mountain.
            ("scorched-orbit", "a fetch land's find", [tower, mire], [], ["Swamp", "Blood Crypt"], 2,
             (mire, "Swamp"), (mire, "Blood Crypt")),
            ("scorched-orbit", "a fetch land by its find", [tower, mire, "Mountain"], [], ["Swamp", "Blood Crypt"], 2,
             "Mountain", (mire, "Blood Crypt")),
            # Both colours missing, that of the front in the hand.
            ("chain-ignition", riverglide, [riverglide, "Island"], [], [], 1, (riverglide, "R"), (riverglide, "U")),
            ("eternal-agony", blightstep, [blightstep, "Swamp"], [], [], 1, (blightstep, "R"), (blightstep, "B")),
            ("eternal-harvest", darkbore, [darkbore, "Swamp"], [], [], 1, (darkbore, "G"), (darkbore, "B")),
            # Two causes at once: the Pool's {U} and {R}, and the life that Steam Vents costs.
            ("chain-ignition", "the Pool and a find", [tower, pool], [BLANK, "Polluted Delta"],
             ["Island", "Steam Vents"], 2, pool, ("Polluted Delta", "Steam Vents")),
        )
        for deck_id, cause, hand, draws, library, turn, here, there in games:
            with self.subTest(deck_id, cause=cause):
                here, there = (land if isinstance(land, tuple) else (land, None) for land in (here, there))
                self.assertEqual(self.dealt_drops(deck_id, hand, draws, library, turn)[-1][2:],
                                 (here, there, [], there))
        listed = {(deck_id, name) for deck_id, names in READ_APART.items() for name in names}
        self.assertEqual(listed - {game[:2] for game in games}, set())

    def test_every_artifact_out_counts_toward_metalcraft(self):
        # Turn 1: the Workshop's {C} casts Sol Ring, its two Mind Stone, whose one Wayfarer's Bauble: nothing is left
        # to crack it. Turn 2: beside three artifacts the Workshop makes {C} for each Urza's land, two with the
        # Cave: three mana, against two with a Wastes, in both.
        for hand in (["Urza's Workshop", "Sol Ring", "Mind Stone", "Wayfarer's Bauble", "Urza's Cave", "Wastes"],
                     ["Wastes", "Urza's Cave", "Wayfarer's Bauble", "Mind Stone", "Sol Ring", "Urza's Workshop"]):
            with self.subTest(hand=hand):
                cave = "Urza's Cave", None
                self.assertEqual(self.dealt_drops(TITAN, hand, [], [], 2)[-1],
                                 (2, ("Urza's Workshop",), cave, cave, [], cave))
