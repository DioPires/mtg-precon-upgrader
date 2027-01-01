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
from itertools import cycle
from unittest.mock import patch

from scripts import export_simulation_results as exporter
from tests.test_mana_engine_lib import DECKS, EVERY_DECK, METADATA, ROOT, TITAN, deck_data, deck_module, engine

BLANK = "Filler Card"   # no card of the game: no land, no source of mana, no spell a figure counts
CARDS = {**METADATA, BLANK: {"type_line": "Sorcery", "cmc": 9}}
SINK = "Sink into Stupor // Soporific Springs"
BLIGHTSTEP = "Blightstep Pathway // Searstep Pathway"
KEY = "Voltaic Key"       # one mana, colourless
ZIATORA = "Ziatora's Proving Ground"


def dealt(hand, draws=(), library=()):
    """A deck in the order it is dealt from its end: ``hand`` and blanks, seven
    cards; the draws of turns 1, 2 and on; blanks; and ``library``, which a
    search finds and no draw reaches. A hand of fewer than two sources pays its
    mulligans with a blank."""
    return [*library, *[BLANK] * (14 - len(draws)), *reversed(draws), *[BLANK] * (7 - len(hand)), *reversed(hand)]


def pinned(*orders):
    """Every shuffle gives the next of the ``orders``, the first after the last."""
    orders = cycle(orders)
    return patch.object(engine.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(orders)))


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


def goldfish_lands_out(deck_id, order, turns):
    """The same of the goldfish's game, off its battlefield as the next turn
    begins: a fetch land that found nothing is still there."""
    boards, untap_step = [], exporter.untap_step

    def noted(permanents):
        boards.append([permanent["name"] for permanent in permanents if permanent["kind"] == "land"])
        untap_step(permanents)

    with pinned(order), patch.object(exporter, "untap_step", noted):
        exporter.simulate_goldfish_game(list(order), goldfish_context(deck_id), 6)
    return boards[-exporter.NUM_TURNS:][turns]      # those before are of the turns that the mulligan plays out


class OneOrderTests(unittest.TestCase):
    """Each case: a deck, the hand, the draws, the library, the lands as they
    come out, in both simulators, and what one turn's mana is by the mana
    simulation; and, where the goldfish's lands are others, those."""

    def check(self, *cases):
        for label, deck_id, hand, draws, library, lands, turn, mana, *there in cases:
            for held, left in ((hand, library), (hand[::-1], library[::-1])):
                with self.subTest(label, hand=held, library=left):
                    order, turns = dealt(held, draws, left), len(hand) + len(draws)
                    self.assertEqual((lands_out(deck_id, order, turns), mana_on(deck_id, order, turn)), (lands, mana))
                    self.assertEqual(goldfish_lands_out(deck_id, order, turns), *there or [lands])
                    if not there:       # and on the same turns, as far as that one
                        self.assertEqual(goldfish_lands_out(deck_id, order, turn), lands_out(deck_id, order, turn))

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
            # So with the {G} of Yavimaya, "Each land is a Forest in addition ...", for Command Beacon, {C}.
            ("a {G} granted", "scorched-orbit", ["Yavimaya, Cradle of Growth", "Command Beacon", "Forest"], [], [],
             ["Yavimaya, Cradle of Growth", "Forest", "Command Beacon"], 2, "2 G2"),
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
            # Nothing to find: after a land that enters tapped. Here no land comes out; in the goldfish the
            # Catacombs stay, and make no mana.
            ("with nothing to find", "eternal-harvest", ["Verdant Catacombs", "Bojuka Bog"], [], [], ["Bojuka Bog"], 2,
             "1 B1", ["Bojuka Bog", "Verdant Catacombs"]),
            # Bala Ged Sanctuary, "{G}" and "enters tapped", adds no colour and is no real land: before it all the same.
            ("with nothing to find, last of all", "perpetual-bloom", [
                "Forest", "Verdant Catacombs", "Bala Ged Recovery // Bala Ged Sanctuary"], [], [],
             ["Forest", "Bala Ged Recovery // Bala Ged Sanctuary"], 2, "1 G1",
             ["Forest", "Bala Ged Recovery // Bala Ged Sanctuary", "Verdant Catacombs"]))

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
            # Beside Steam Vents it makes {U} or {R} and no {C}: two kinds, as Training Center has, the later name. No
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
            # after a basic land that brings no colour, before a land of {C} alone, the later name. In the goldfish
            # each makes {C} alone too, and goes after the later name.
            ("Opal Palace", "exponential-growth", ["Opal Palace", "Island", "Island", "Reliquary Tower"], [], [],
             ["Island", "Island", "Opal Palace", "Reliquary Tower"], 3, "3 U2 G1",
             ["Island", "Island", "Reliquary Tower", "Opal Palace"]),
            ("Hall of Oracles", "exponential-growth", ["Hall of Oracles", "Island", "Island", "Reliquary Tower"], [],
             [], ["Island", "Island", "Hall of Oracles", "Reliquary Tower"], 3, "3 U2 G1",
             ["Island", "Island", "Reliquary Tower", "Hall of Oracles"]),
            ("The Mycosynth Gardens", "hoard-and-bleed", [
                "The Mycosynth Gardens", "Swamp", "Swamp", "Treasure Vault"], [], [],
             ["Swamp", "Swamp", "The Mycosynth Gardens", "Treasure Vault"], 3, "3 B2 R1",
             ["Swamp", "Swamp", "Treasure Vault", "The Mycosynth Gardens"]))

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
        pool = "Reflecting Pool"
        for deck_id, seven, bottom in (
                ("tidal-legion", [SINK, *["Island"] * 6], "Island"),
                ("tidal-legion", [SINK, *["Island"] * 5, "Command Beacon"], "Command Beacon"),
                ("tidal-legion", [SINK, *["Island"] * 4, "Command Beacon", "Lonely Sandbar"], "Lonely Sandbar"),
                # The Pool has nothing to copy on an empty battlefield, but
                # enters untapped: the Bog, tapped, though it makes {B}.
                ("hoard-and-bleed", [pool, "Bojuka Bog", *["Swamp"] * 5], "Bojuka Bog"),
                ("hoard-and-bleed", [pool, "High Market", *["Swamp"] * 5], pool),
                # The fetch land would find Overgrown Tomb, two colours.
                ("eternal-harvest", ["Verdant Catacombs", *["Forest"] * 6], "Forest")):
            for held in (seven, seven[::-1]):
                order, gone = dealt(held, library=["Overgrown Tomb"]), (bottom, Counter([bottom]))
                with self.subTest(deck_id, seven=held), pinned(order):
                    game = deck_module(deck_id).ENGINE.commander_mulligan(
                        list(order), CARDS, land_cards(deck_id, order))
                    self.assertEqual((game.mulligan_attempt, game.library[0], Counter(seven) - Counter(game.hand)),
                                     (2, *gone))
                    library, hand = exporter.commander_mulligan_goldfish(list(order), goldfish_context(deck_id))
                    self.assertEqual((library[0], Counter(seven) - Counter(hand)), gone)


# Where the two simulators read a land apart, by hand from the decks'
# declarations, the card texts and the goldfish's own table: the card and each
# term of the order, with what it is here and what there, a pair, a list of
# pairs, or a function of the drop, the card and where it is that gives either.
# "colours" are those that count, for the new ones too; "kinds" all that a land
# makes. A list has two pairs, a case each: nothing out pays for the land's
# ability, something does; one case holds for all that is read of the land there
# (``LandDrop.read_apart``).
TABLE = json.loads((ROOT / "tests" / "fixtures" / "goldfish_mana.json").read_text())


def granted(drop, land):
    """The colours that a land out, or ``land`` itself, gives every land."""
    return "".join({"Swamp": "B", "Forest": "G"}[TABLE[name]["eachLandIs"]]
                   for name in {land, *drop.game.lands} if "eachLandIs" in TABLE.get(name, {}))


def both(read):
    """A term's pairs for "kinds" and for "colours"."""
    return {"kinds": read, "colours": lambda *at: [
        tuple(kinds.replace("C", "") for kinds in pair) for pair in read(*at)]}


def converts(drop, land, where):
    """A land that makes {C}, and a colour for a mana: there {C} alone, whatever
    is out; here, by the table, that with nothing to pay for the colour, or,
    once something pays, the colour too. Which of the two is right on this
    board is not asked."""
    ability, given = TABLE[land]["converts"], granted(drop, land)
    free, made = "".join(ability["free"]), "".join(ability["makes"]).replace("cmd", "WUBRG")
    there = word("".join(TABLE[land]["mana"]) + given)
    return [(word(mana + given), there) for mana in (free, free + "".join(set(made) & {*drop.identity}))]


# "{T}: Add {C}." and, for {1}, a mana of a colour, which there it never makes. It counts for no colour in either.
NOT_CREDITED = {"kinds": converts}


def nykthos(here, colour):
    """"{T}: Add {C}." or, for {2}, a mana of ``colour`` for each such symbol in
    the costs of our permanents: never both, so its {C} counts up to one mana.
    There; ``here`` one mana whatever is out. The same pair for both cases of
    ``LandDrop.read_apart``."""
    def read(drop, land, where):
        symbols = sum(METADATA[card]["mana_cost"].count(colour) for card in drop.cards_out)
        return [(here, "C" if symbols < 3 else word(colour + "C") if symbols == 3 else colour)] * 2
    return both(read)


def paid_by_a_lands_colour(drop, land, where):
    """Flooded Grove, "{T}: Add {C}." and "{G/U}, {T}: ...", beside Opal Palace
    or Hall of Oracles: here the colour that the other makes for a mana, any
    that a land or another card out makes, pays for the Grove's, there it makes
    {C} alone. None where another card's {G} or {U} pays in both, or nothing
    pays in either."""
    others = "".join(colours for (name, term, at), colours in drop.goldfish.items()
                     if term == "colours" and isinstance(at, int) and name != land)
    others += "".join(mana.replace("cmd", "UG") for card in drop.cards_out for mana in (
        *TABLE.get(card, {}).get("mana", ()), *TABLE.get(card, {}).get("converts", {}).get("makes", ())))
    makers = len(drop.game.lands) - (where != "hand") + sum("mana" in TABLE.get(card, {}) for card in drop.cards_out)
    paid_here = makers > 1 and {"Opal Palace", "Hall of Oracles"} & {*drop.game.lands}
    return ("UGC", "C") if paid_here and not {*"UG"} & {*others} else None


def is_a(card, *words):
    return all(word in METADATA[card]["type_line"] for word in words)


# A fetch land with nothing to find: here gone all the same; there it stays, with no mana of its own.
STAYS = {"Bloodstained Mire", "Fabled Passage", "Flooded Strand", "Marsh Flats", "Polluted Delta", "Prismatic Vista",
         "Verdant Catacombs", "Windswept Heath", "Wooded Foothills", "Elven Passage"}
# "alone": all the terms of a land that one of the two alone can play, by the one that does.
READ_APART = {
    "hoard-and-bleed": {"The Mycosynth Gardens": NOT_CREDITED},
    "exponential-growth": {
        "Opal Palace": NOT_CREDITED, "Hall of Oracles": NOT_CREDITED,
        "Flooded Grove": {"kinds": paid_by_a_lands_colour, "colours": lambda *at: (
            ("UG", "") if paid_by_a_lands_colour(*at) else None)},
        # "return a land you control to its owner's hand": there played beside one alone, though a paid mulligan does
        # not ask; here whatever is out.
        "Simic Growth Chamber": {
            "played": lambda drop, land, where: (True, drop.bottomed or len(drop.lands) >= 1),
            "alone": {"colours": "UG", "kinds": "UG", "usable": False, "a real land": True, "copies": 1}}},
    # "sacrifice two lands", then one mana of any colour thrice; "enters tapped". Here never played.
    "scorched-orbit": {"Lotus Field": {
        "played": lambda drop, land, where: (False, len(drop.lands) >= 2),
        "alone": {"colours": "BRG", "kinds": "BRG", "usable": False, "a real land": True, "copies": 1}}},
    "the-white-forge": {"Nykthos, Shrine to Nyx": nykthos("C", "W")},
    "verdant-tide": {
        "Nykthos, Shrine to Nyx": nykthos("G", "G"),
        # "This land enters tapped unless you control a legendary creature.": here, always tapped.
        "The Shire": {"usable": lambda drop, land, where: (
            False, any(is_a(card, "Legendary", "Creature") for card in drop.cards_out))}},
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
IDENTITY = {row["id"]: [colour for colour in "WUBRG" if colour in row["colors"]]
            for row in json.loads((ROOT / "data" / "index.json").read_text())["commanders"]}
GAMES, TURNS = 200, 8


def word(symbols):
    return "".join(symbol for symbol in "WUBRGC" if symbol in symbols)


def letters(mana):
    return "".join(symbol for symbol in "WUBRGC" if mana & engine.BIT[symbol])


def order(read, bottomed=False):
    """The land played and the land that it finds (itself, where it finds none
    and stays), or the face it is played as, by a reading of the board, and each
    land's place: the order of LandPlace, of its find and of the faces
    (Game.choose_face), written out; or the land ``bottomed`` by a paid
    mulligan. A reading maps a card, a term and where the card is (the number of
    a land out, "hand", or the fetch land that would find it) to a value."""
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
            colour not in out, -sum(read[name, "copies", "hand"] for name in held if colour in held[name])))

    playable = {name for (name, term, _), value in read.items() if term == "played" and value}
    if bottomed:       # every real land before a spell // land card, the third of its terms
        places = {name: (not in_hand(name)[2], *in_hand(name)) for name in playable}
        return (min(places, key=places.get), None), places
    land = max(playable, key=in_hand, default=None)
    with_it = None
    if (land, "faces", "hand") in read:
        with_it = face(land)
    elif land in playable and (land, "usable", "hand") not in read:
        with_it = found(land) or land * read[land, "stays", "hand"] or None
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


def lands_of(permanents):
    return Counter(permanent["name"] for permanent in permanents if permanent["kind"] == "land")


class LandDrop:
    """One land drop of a game, the same hand and board read by both simulators
    before it is made, and then made by each: ``here`` and ``there``, the
    goldfish's, are what came of it, the land that left the hand, and the land
    that came out of the library for it or the face it is out as (``seen``).
    Rebuilt for the goldfish is what the order reads: the lands, and by name the
    other cards out. Or, before the first turn (``bottomed``), the hand of a paid
    mulligan, and the land that each put on the bottom of its library."""

    def __init__(self, deck_id, game, context, bottomed=False):
        self.game, self.context, self.identity = game, context, IDENTITY[deck_id]
        self.profiles = profiles = context["profiles"]
        self.apart, self.bottomed = READ_APART.get(deck_id, {}), bottomed
        self.lands, self.permanents = [], []
        for name, turn in zip(game.lands, game.came_out):
            land = exporter.put_land_onto_battlefield(
                name, turn, False, self.permanents, self.lands, profiles, self.identity)
            if name in game.faces:     # the face that is out, whichever the goldfish would have played
                land["manaAtoms"] = [set(letters(mana)) for mana in game.faces[name]]
        self.cards_out = game.rocks + game.creatures + game.others + [context["commanderName"]] * game.commander_out
        for name in self.cards_out:     # each since an earlier turn: at the land drop all their mana is there
            exporter.resolve_cast_effects(name, profiles[name], 1, exporter.GoldfishManaPool(turn=1), [], [],
                                          self.permanents, self.lands, profiles, self.identity)
            if profiles[name]["imprint"]:   # Chrome Mox: the card it exiled is not in the mana simulation's record
                self.permanents[-1]["manaAtoms"] = [frozenset(self.identity)]
        self.here, self.there, self.tapped = (None, None), (None, None), {}
        self.read, self.goldfish = self.reading(), self.goldfish_reading()
        here, there = ([name for (name, term, _), value in read.items() if term == "played" and value]
                       for read in (self.read, self.goldfish))
        ranks = {name: game.land_rank(name, game.colours_out(), bottomed) for name in here}
        self.ranks = {"here": {name: place.bottomed() if bottomed else place for name, place in ranks.items()},
                      "there": self.goldfish_ranks(there)}
        self.unlisted = list(self.read_apart())

    def seen(self, played, came_out, library, left, face):
        """What came of a drop, by the lands that ``came_out``, the ``library``
        before it and what is ``left`` of it: the land, and with it the one that
        it found (the land itself, where it found none and is out; None, where
        it is gone) or its face. The library is the same but for that find. Any
        other outcome as it is, which is no choice of the order."""
        fetch, before, after = self.fetch(played), Counter(library), Counter(left)
        if after + Counter(came_out if fetch and came_out != [played] else []) == before:
            if fetch and len(came_out) < 2:
                return played, came_out[0] if came_out else None
            if came_out == [played]:
                return played, face
        return played, came_out, "gone", before - after, "added", after - before, face

    def play_here(self, played, play_land):
        game = self.game
        lands, library = Counter(game.lands), list(game.library)
        mana = play_land(played)
        came_out = [*(Counter(game.lands) - lands).elements()]
        self.here = self.seen(played, came_out, library, game.library, letters(
            engine.bits_of(game.faces[played])) if played in game.faces else None)
        self.tapped["here"] = {land: len(game.lands) - 1 in game.tapped for land in came_out}
        return mana

    def play_there(self):
        game, played = self.game, self.goldfish_plays(self.game.hand)
        if played is None:
            return
        hand, library = list(game.hand), list(game.library)
        board, lands = [dict(permanent) for permanent in self.permanents], [dict(land) for land in self.lands]
        exporter.drop_land(played, game.turn, library, hand, board, lands, self.profiles, self.context,
                           game.commander_out, set(), [])
        came_out = [*(lands_of(board) - lands_of(self.permanents)).elements()]
        face = None
        if self.profiles[played]["landFaces"]:      # as each of the two records of the land has it, the same one
            faces = {word(set().union(*board[-1]["manaAtoms"])), word(lands[-1]["colors"])}
            face = min(faces) if len(faces) == 1 else faces
        self.there = self.seen(played, came_out, game.library, library, face)
        self.tapped["there"] = {name: board[-1]["tapped"] for name in came_out}

    def fetch(self, name):
        return hasattr(self.game.deck.lands.get(name), "finds")

    def goldfish_plays(self, hand):
        return exporter.choose_land_to_play(list(hand), self.lands, self.permanents, self.game.turn,
                                            list(self.game.library), self.context, self.context["handOnlyPieces"])

    def goldfish_finds(self, fetch, library):
        """Whether it may take the one land of this ``library``."""
        return exporter.crack_target(
            fetch, self.game.turn, list(library), self.profiles, self.identity, self.lands, self.permanents,
            [card for card in self.game.hand if card != fetch], 0) is not None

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
            read[name, "played", "hand"] = self.bottomed or name in game.cards.land_set and (
                len(game.lands) >= deck.land(name).gives_up)
            if not read[name, "played", "hand"]:
                continue
            read[name, "copies", "hand"] = game.hand.count(name)
            if name in deck.faces:
                read[name, "faces", "hand"] = [letters(engine.bits_of(face)) for face in deck.faces[name]]
            if not self.fetch(name):
                mana(name, "hand")
                read[name, "usable", "hand"] = (self.bottomed or read[name, "kinds", "hand"] != "") and not (
                    game.enters_tapped(name) or lands[name].creature)
                read[name, "a real land", "hand"] = game.cards.is_a(name, "Land")
                continue
            read[name, "stays", "hand"] = False
            for found in deck.of_types[lands[name].finds].intersection(game.library):
                mana(found, name)
                read[name, "usable", found] = (self.bottomed or read[found, "kinds", name] != "") and not (
                    game.found_tapped(lands[name], found) or lands[found].creature)
                read[found, "costs no life", name] = not lands[found].pays_life
        return read

    def goldfish_reading(self):
        read, turn = {}, self.game.turn

        def mana(land, name, where, board):
            kinds = letters(exporter.land_makes(land, board, self.profiles, turn, self.identity))
            read[name, "kinds", where] = word(read.get((name, "kinds", where), "") + kinds)
            read[name, "colours", where] = "" if self.profiles[name].get("placedAsColourless") else (
                read[name, "kinds", where].replace("C", ""))

        def would_make(name, where, faces):
            for atoms in faces:
                land = {"name": name, "kind": "land", "manaAtoms": atoms, "manaActiveTurn": turn,
                        "landedTurn": turn, **{key: self.profiles[name][key] for key in ("manaBoard", "manaConverts")}}
                mana(land, name, where, [*self.permanents, land])

        def usable(name, library=()):
            return self.goldfish_ranks([name], library)[name][self.bottomed]

        for number, land in enumerate([record for record in self.permanents if record["kind"] == "land"]):
            mana(land, land["name"], number, self.permanents)
            del read[land["name"], "kinds", number]
        for name in {name for name in self.game.hand if self.profiles[name]["isLand"]}:
            read[name, "played", "hand"] = self.bottomed or self.goldfish_plays([name]) == name
            if not read[name, "played", "hand"]:
                continue
            read[name, "copies", "hand"] = self.game.hand.count(name)
            faces = self.profiles[name]["landFaces"]
            if faces:
                read[name, "faces", "hand"] = [word(set().union(*face)) for face in faces]
            if not self.fetch(name):
                would_make(name, "hand", faces or [self.profiles[name]["manaAtoms"]])
                read[name, "usable", "hand"] = usable(name)
                read[name, "a real land", "hand"] = self.profiles[name]["libraryLand"]
                continue
            read[name, "stays", "hand"] = not self.profiles[name]["landCrack"].get("onEntry")
            for found in {found for found in self.game.library if self.goldfish_finds(name, [found])}:
                would_make(found, name, [self.profiles[found]["manaAtoms"]])
                read[name, "usable", found] = usable(name, [found])
                read[found, "costs no life", name] = not self.profiles[found].get("paysLife")
        return read

    def goldfish_ranks(self, names, library=None):
        return exporter.land_ranks(names, list(self.game.hand), self.lands, self.permanents, self.game.turn,
                                   list(self.game.library if library is None else library), self.context,
                                   self.bottomed)

    def pair(self, name, term, where):
        """What a term may be here and there by the list, a pair or a list of
        them; None where it is no term read apart, so the same."""
        if term == "stays":
            return False, name in STAYS
        apart = self.apart.get(name, {})
        if term != "played" and "played" in apart:
            here, there = apart["played"](self, name, where)
            if here != there:
                return tuple(apart["alone"][term] if plays else None for plays in (here, there))
        pair = apart.get(term)
        return pair(self, name, where) if callable(pair) else pair

    def read_apart(self):
        """Each card, and where it is, of which no one case of the list has all
        the terms as the two read them, on the board before the drop."""
        places = {}
        for name, term, where in self.read.keys() | self.goldfish.keys():
            here, there = (read.get((name, term, where)) for read in (self.read, self.goldfish))
            places.setdefault((name, where), {})[term] = here, there
        for (name, where), terms in places.items():
            listed = [self.pair(name, term, where) or (here, here) for term, (here, _) in terms.items()]
            if (*terms.values(),) not in zip(*(pair if isinstance(pair, list) else [pair] * 2 for pair in listed),
                                             strict=True):
                yield "read apart", name, where, terms

    def faults(self):
        """What is wrong with this drop: what came of it in either simulator, or
        the place of a land of the hand, that is not that of its reading; a land
        that came out tapped, or untapped, against its reading; and what the two
        read apart otherwise than the list has it."""
        for side, read, outcome in (("here", self.read, self.here), ("there", self.goldfish, self.there)):
            best, places = order(read, self.bottomed)
            if (best, places) != (outcome, self.ranks[side]):
                yield side, best, places, outcome, self.ranks[side]
            for name, tapped in self.tapped.get(side, {}).items():
                at, by = (name, "hand") if (name, "usable", "hand") in read else (outcome[0], name)
                usable = read.get((at, "usable", by))      # None: a fetch land that found nothing
                makes = read.get((name, "kinds", outcome[0] if by == name else "hand"))
                if usable and tapped or usable is False and makes and not tapped and not is_a(name, "Creature"):
                    yield side, "tapped" if tapped else "untapped", name
        yield from self.unlisted

    def as_the_goldfish(self):
        """The choice here, were each listed term of each listed card read as
        the goldfish reads it, and all else as here."""
        read = dict(self.read)
        for (name, term, where), value in self.goldfish.items():
            if term in {"stays", *self.apart.get(name, ())} or "played" in self.apart.get(name, ()):
                read[name, term, where] = value
        return order(read, self.bottomed)[0]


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
        self.there = exporter.land_ranks(hand, list(game.hand), self.lands, self.permanents, 2, [], context)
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
                here, listed = after[1][land], self.apart.get(land)
                known = listed and listed(self, name, here)
                if there[1][land] != (here if known is None else known):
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
    go by its own order (``TitanLandDrop``). Elsewhere both go by LandPlace,
    each on its own board: the land drop, the land that a fetch land finds, the
    face of a land of two and the land that a paid mulligan bottoms, each read
    off the battlefield and the library once both have made it. The goldfish
    keeps a fetch land that finds nothing (STAYS) and reads the lands of
    READ_APART otherwise. On every board, whatever is played, the two read
    nothing else apart, each places every land of the hand and plays by the
    order from what it reads, tapped or not as it reads it, and this order, with
    all of that read as the goldfish reads it, gives what the goldfish played.
    Not compared: the lands a search spell finds, which the goldfish chooses by
    a rule of its own (choose_best_land_index), one of them played from the hand
    the same turn among them; the lands that a land takes as it enters; and
    which card other than a land a paid mulligan bottoms."""

    def drops(self, deck_id, game, turns):
        """A game played out, each of its land drops read and made by both:
        turn, lands out, what came of it in the two (``LandDrop.seen``), what is
        wrong and the choice here with the listed readings of the goldfish."""
        if deck_id == TITAN:
            return titan_drops(game, turns)
        seen, made, land_to_play, play_land = [], [], game.land_to_play, game.play_land

        def read_by_both():
            drop = LandDrop(deck_id, game, goldfish_context(deck_id))
            drop.play_there()
            seen.append((game.turn, tuple(game.lands), drop))
            if (land := land_to_play()) is not None:
                made.append(drop)
            return land

        def play(land):        # one that a search has just put into the hand is no choice of the order's
            return made.pop().play_here(land, play_land) if made else play_land(land)

        game.land_to_play, game.play_land = read_by_both, play
        for turn in range(1, turns + 1):
            game.play_turn(turn)
        return [(turn, out, drop.here, drop.there, list(drop.faults()), drop.as_the_goldfish())
                for turn, out, drop in seen]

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

    def test_a_mana_that_a_card_out_lends_pays_for_a_filter_land(self):
        # Turn 1: Cavern of Souls, which counts for no colour, and Mox Amber. Turn 2: Riptide Laboratory; Vivi
        # Ornitier, {1}{U}{R}, a legendary creature, for the mana of the Cavern, the Laboratory and Lotus Petal. Turn 3:
        # Mox Amber, "Add one mana of any color among legendary creatures and planeswalkers you control.", pays for
        # Cascade Bluffs: {U}, {R} and {C}, so before a Mountain. In the hand before that, with nothing to pay for it,
        # the Bluffs, {C} alone, go after the Cavern, of three kinds of mana ({U}, {R} and {C}), and after the
        # Laboratory, the later name. Drawn on turn 3, the Bluffs are the one land in the hand.
        cavern, laboratory, bluffs = "Cavern of Souls", "Riptide Laboratory", "Cascade Bluffs"
        for hand, drawn in (([], bluffs), ([bluffs], "Mountain")):
            with self.subTest(drawn=drawn):
                self.assertEqual([drop[2:5] for drop in self.dealt_drops(
                    "chain-ignition", [cavern, "Mox Amber", laboratory, *hand], [BLANK, "Lotus Petal", drawn], [], 3)],
                    [((land, None), (land, None), []) for land in (cavern, laboratory, bluffs)])

    def test_a_land_that_turns_a_mana_is_usable_once_something_pays(self):
        # "{1}, {T}: Add {B}{R}.", of a land that enters untapped. Turn 1: nothing pays for it, so the later name of the
        # two basic lands. Turn 2: the basic land pays, and it goes, of two colours, before the other basic land, which
        # makes the missing one too.
        for deck_id, turns_a_mana, first, last in (("hoard-and-bleed", "Shadowblood Ridge", "Swamp", "Mountain"),
                                                   ("exponential-growth", "Overflowing Basin", "Island", "Forest")):
            for hand in ([first, turns_a_mana, last], [last, turns_a_mana, first]):
                with self.subTest(hand=hand):
                    self.assertEqual([drop[2:5] for drop in self.dealt_drops(deck_id, hand, [], [], 3)], [
                        ((land, None), (land, None), []) for land in (first, turns_a_mana, last)])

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

    def test_no_bottomed_land_differs_but_for_a_listed_cause(self):
        """Seven lands that both send back twice, more than a kept hand holds; then a hand of five, six or seven lands
        that is kept as it is the third, a card that is never played in none: both bottom one of its lands. Not
        titan-convergence, whose lands go by an order of its own that ``LandDrop`` does not read:
        ``test_no_land_drop_differs_but_for_a_listed_cause`` compares that order, its lowest too, and
        ``test_the_land_a_paid_mulligan_of_lands_bottoms`` names the land that goes from hands of seven lands."""
        for deck_id in DECKS:
            simulation, context = deck_module(deck_id).ENGINE, goldfish_context(deck_id)
            decklist = simulation.build_decklist(deck_data(deck_id))
            lands = {name for name in decklist if simulation.is_land(name, METADATA)}
            cards = simulation.cards_of(decklist, METADATA, lands)
            flood = [name for name in decklist if context["profiles"][name]["libraryLand"]][:7]
            sent_back = [*(Counter(decklist) - Counter(flood)).elements(), *flood]
            dealt_from = [name for name in decklist if name in context["mulliganLands"] or name not in lands]
            random.seed(20261231)
            with self.subTest(deck_id):
                for dealt_game in range(GAMES):
                    seven = self.hand_of(5 + dealt_game % 3, dealt_from, context["mulliganLands"])
                    library = [*(Counter(decklist) - Counter(seven)).elements()]
                    game = simulation.new_game([*library], cards)
                    game.hand = seven
                    drop = LandDrop(deck_id, game, context, bottomed=True)
                    with pinned(sent_back, sent_back, library + seven[::-1]):
                        kept = simulation.commander_mulligan(decklist, METADATA, lands)
                        there = exporter.commander_mulligan_goldfish(decklist, context)
                    drop.here, drop.there = (
                        (left[0], None) if left[1:] == library and sorted([left[0], *hand]) == sorted(seven)
                        else (left, hand) for left, hand in ((kept.library, kept.hand), there))
                    self.assertEqual((list(drop.faults()), drop.as_the_goldfish()), ([], drop.there))

    @staticmethod
    def hand_of(count, decklist, lands):
        """Seven cards of the deck at random, ``count`` of them ``lands``."""
        seven = [*random.sample([name for name in decklist if name in lands], count),
                 *random.sample([name for name in decklist if name not in lands], 7 - count)]
        random.shuffle(seven)
        return seven

    def test_a_paid_mulligan_bottoms_a_land_from_five_lands_on_and_no_other(self):
        """One rule for the two (owner decision 2027-01-01): each counts what its deck plays as a land, a spell // land
        card too, but for a land never played. Two hands of seven go back; the third is kept. The two count the same
        cards, but that the goldfish counts no spell // land card that it keeps in the hand as a piece
        (``handOnlyPieces``), which the mana simulation plays as a land. The sets are read directly because a game
        shows a difference in them only in the rare hand of four other lands plus the held card, and the library
        because a record's lands in hand fall from five to four whichever land went."""
        for deck_id in EVERY_DECK:
            simulation, context = deck_module(deck_id).ENGINE, goldfish_context(deck_id)
            decklist = simulation.build_decklist(deck_data(deck_id))
            lands = {name for name in decklist if simulation.is_land(name, METADATA)}
            counted = {name for name in lands if not isinstance(simulation.deck.lands[name], engine.NeverPlayed)}
            random.seed(20270101)
            with self.subTest(deck_id):
                spells = {name for name in counted if "Land" not in METADATA[name]["type_line"].split("//")[0]}
                there = counted - (spells & context["handOnlyPieces"])
                self.assertEqual((simulation.cards_of(decklist, METADATA, lands).land_set, context["mulliganLands"]),
                                 (counted, there))
                flood = self.hand_of(7, decklist, counted - spells)
                for count in [*range(8)] * 5:
                    seven = self.hand_of(count, decklist, counted)
                    orders = [[*(Counter(decklist) - Counter(hand)).elements(), *hand] for hand in (flood, seven)]
                    with pinned(orders[0], orders[0], orders[1]):
                        game = simulation.commander_mulligan(decklist, METADATA, lands)
                        library, hand = exporter.commander_mulligan_goldfish(decklist, context)
                    self.assertEqual(
                        [(len(left), bottom in own) for left, bottom, own in (
                            (game.hand, game.library[0], counted), (hand, library[0], there))],
                        [(6, count >= 5), (6, sum(name in there for name in seven) >= 5)], seven)

    def test_each_listed_cause_is_there(self):
        """One game a cause, played from the hand, the draws and the library:
        the turn, and the land that each simulator plays on it, a fetch land
        with the land that it finds. A cause that is gone comes off the list."""
        tower, forest, nykthos = "Command Tower", "Snow-Covered Forest", "Nykthos, Shrine to Nyx"
        growth, mire = "Simic Growth Chamber", "Bloodstained Mire"
        games = (
            # The basic land's mana pays for a colour, a kind of mana more than the other's {C}, though it counts
            # for no colour; the goldfish does not read the ability, and takes the later name.
            ("hoard-and-bleed", "The Mycosynth Gardens", ["Swamp", "The Mycosynth Gardens", "Treasure Vault"], [], [],
             2, "The Mycosynth Gardens", "Treasure Vault"),
            ("exponential-growth", "Opal Palace", ["Island", "Opal Palace", "Reliquary Tower"], [], [], 2,
             "Opal Palace", "Reliquary Tower"),
            ("exponential-growth", "Hall of Oracles", ["Island", "Hall of Oracles", "Reliquary Tower"], [], [], 2,
             "Hall of Oracles", "Reliquary Tower"),
            # The Passage pays for the Hall's {G} or {U}, and that for the Grove's two colours; there no more than {C}
            # is out, and the Grove, {C} alone, goes after the later name.
            ("exponential-growth", "Flooded Grove", ["Rogue's Passage", "Hall of Oracles", "Flooded Grove",
                                                     "Reliquary Tower"], [], [], 3, "Flooded Grove", "Reliquary Tower"),
            # Sol Ring, cast off the Palace on turn 1, pays for it.
            ("exponential-growth", "Flooded Grove", ["Opal Palace", "Sol Ring", "Flooded Grove"],
             [BLANK, "Reliquary Tower"], [], 2, "Flooded Grove", "Reliquary Tower"),
            # The Mind Stone and White Auracite are out, three {W} in their costs, less the {2}: a {W} there, a
            # colour, before {C}. Here {C}, as the Tower's, the later name.
            ("the-white-forge", nykthos, ["Plains"] * 3 + ["The Mind Stone", "White Auracite", nykthos,
                                                           "Reliquary Tower"], [], [], 4, "Reliquary Tower", nykthos),
            # {G} here; there {C} beside no such symbol, as Rogue's Passage makes, the later name.
            ("verdant-tide", nykthos, [forest, nykthos, "Rogue's Passage"], [], [], 2, nykthos, "Rogue's Passage"),
            # Marwyn, a legendary creature, is cast on turn 3.
            ("verdant-tide", "The Shire", [*[forest] * 4, "The Shire", "Marwyn, the Nurturer"], [], [], 4,
             forest, "The Shire"),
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
        )
        for deck_id, cause, hand, draws, library, turn, here, there in games:
            with self.subTest(deck_id, cause=cause):
                here, there = (land if isinstance(land, tuple) else (land, None) for land in (here, there))
                self.assertEqual(self.dealt_drops(deck_id, hand, draws, library, turn)[-1][2:],
                                 (here, there, [], there))
        # An Island beside the Palace: its {U} pays for the Grove's colours in both.
        with self.subTest("Flooded Grove, paid for in both"):
            grove = ("Flooded Grove", None)
            self.assertEqual(self.dealt_drops("exponential-growth", ["Island", "Opal Palace"], [
                BLANK, "Reliquary Tower", "Flooded Grove"], [], 3)[-1][2:], (grove, grove, [], grove))
        # Swamp, for no life, or Blood Crypt, two colours: as the only land in the hand, and beside a Mountain.
        for hand, plays in (([tower, mire], (mire, "Swamp")), ([tower, mire, "Mountain"], ("Mountain", None))):
            with self.subTest("both spare our life", hand=hand):
                self.assertEqual(self.dealt_drops("scorched-orbit", hand, [], ["Swamp", "Blood Crypt"], 2)[-1][2:],
                                 (plays, plays, [], plays))
        # With nothing to find a fetch land is gone here and stays there, but for the one that its own trigger
        # sacrifices ("When this land enters, sacrifice it."), gone in both.
        fetches = {(deck_id, name) for deck_id in DECKS for name, land in deck_module(deck_id).DECK.lands.items()
                   if hasattr(land, "finds")}
        self.assertEqual({name for _, name in fetches}, {*STAYS, "Riveteers Overlook"})
        for deck_id, name in sorted(fetches):
            with self.subTest(deck_id, nothing_for=name):
                there = name, None if name == "Riveteers Overlook" else name
                self.assertEqual(self.dealt_drops(deck_id, [name], [], [], 1)[-1][2:], ((name, None), there, [], there))
        listed = {(deck_id, name) for deck_id, names in READ_APART.items() for name in names}
        self.assertEqual(listed - {game[:2] for game in games}, set())

    def test_the_face_that_a_pathway_is_played_as(self):
        """The Pathway played on its turn, and its face, in both: the colour that
        no land out makes; of both or neither, the one that fewer lands in the
        hand make; else the front."""
        riverglide, darkbore = "Riverglide Pathway // Lavaglide Pathway", "Darkbore Pathway"
        chain, delta, stupor = "chain-ignition", "Polluted Delta", "Sink into Stupor // Soporific Springs"
        for label, deck_id, pathway, hand, draws, library, face in (
                # Riverglide "{T}: Add {U}.", Lavaglide "{T}: Add {R}."; Blightstep {B}, Searstep {R}; Darkbore {B},
                # Slitherbore {G}. Alone, the front.
                ("no other land", chain, riverglide, [riverglide], [], [], "U"),
                ("the front's colour in the hand", chain, riverglide, [riverglide, "Island"], [], [], "R"),
                ("the back's", chain, riverglide, [riverglide, "Mountain"], [], [], "U"),
                ("black, red", "eternal-agony", BLIGHTSTEP, [BLIGHTSTEP, "Swamp"], [], [], "R"),
                ("black, green", "eternal-harvest", darkbore, [darkbore, "Swamp"], [], [], "G"),
                ("two lands to one", chain, riverglide, [riverglide, "Mountain", "Island", "Island"], [], [], "R"),
                ("one to two", chain, riverglide, [riverglide, "Island", "Mountain", "Mountain"], [], [], "U"),
                # The Delta, "a Swamp or Island card", would find: an Island; Steam Vents, of both colours; nothing.
                ("a fetch land by its find", chain, riverglide, [riverglide, delta], [], ["Island"], "R"),
                ("a find of both", chain, riverglide, [riverglide, delta], [], ["Steam Vents"], "U"),
                ("a fetch land with nothing to find", chain, riverglide, [riverglide, delta], [], [], "U"),
                # Soporific Springs: "{T}: Add {U}."
                ("a spell // land card by its land", chain, riverglide, [riverglide, stupor], [], [], "R"),
                # A Mountain out: {U} is missing, whatever the hand makes.
                ("the missing colour first", chain, riverglide, ["Mountain", "Island"], [BLANK, riverglide], [], "U"),
                # A Mountain and an Island out: neither is missing, and an Island is left in the hand.
                ("none missing", chain, riverglide, ["Mountain", "Island", "Island"], [BLANK, BLANK, riverglide], [],
                 "R")):
            for dealt_hand in (hand, hand[::-1]):
                with self.subTest(label, hand=dealt_hand):
                    drop = self.dealt_drops(deck_id, dealt_hand, draws, library, max(1, len(draws)))[-1]
                    self.assertEqual(drop[2:], ((pathway, face), (pathway, face), [], (pathway, face)))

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
