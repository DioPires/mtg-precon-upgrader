"""scripts/mana_simulation_stampede_acres.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-29): Sol Ring costs {1} and adds {C}{C}; Arcane Signet costs {2} and
adds one mana of any color in the commander's color identity (Baylen, the
Haymaker: {R}{G}{W}); Chromatic Lantern costs {3}; Forest adds {G}, Plains {W}.
"""

import importlib
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

from tests.test_mana_simulation_mana_cards import left_pays

sim = importlib.import_module("scripts.mana_simulation_stampede_acres")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
DECK = json.loads((ROOT / "data" / "commanders" / "stampede-acres" / "deck.json").read_text())
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here


def hand_after(last, seven, draws=()):
    """The hand after ``last`` turns of the game one_game plays with these
    cards: the record does not hold it, the kept game does."""
    order = [FILLER] * 12 + list(reversed(draws)) + list(seven) + [FILLER] * (7 - len(seven))
    lands = {card for card in order if "Land" in METADATA[card]["type_line"]}
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        kept = sim.ENGINE.commander_mulligan(list(order), METADATA, lands)
    for turn in range(1, last + 1):
        kept.play_turn(turn)
    return kept.hand


class RockCastTests(unittest.TestCase):
    def test_every_rock_the_deck_runs_is_cast(self):
        # Through run_simulation: Plains and Forest on turns 1 and 2; each
        # rock of the rock table that the deck lists, drawn on turn 2, is
        # paid. Turn 2's total is its highest point: Sol Ring ({1}, adds
        # {C}{C}) leaves one land and {C}{C}, 3; Arcane Signet ({2}, adds
        # one) leaves 1, below the two lands before it, 2. Turn 3 (no land):
        # the lands and the rock, 4 and 3 (2 had it not been cast).
        deck_rocks = sorted({c["name"] for c in DECK["decklist"]} & set(sim.ENGINE.rock_defs))
        self.assertEqual(deck_rocks, ["Arcane Signet", "Sol Ring"])
        for rock, mana in (("Arcane Signet", [2, 3]), ("Sol Ring", [3, 4])):
            with self.subTest(rock=rock):
                stats = one_game(["Plains", "Forest"], draws=[FILLER, rock])
                self.assertEqual([stats["mana_by_turn"][t][0] for t in (2, 3)], mana)

    def test_a_rock_is_cast_only_when_its_cost_is_paid(self):
        # One Forest, no other land: Sol Ring ({1}) is cast on turn 1, {C}{C}
        # then and 3 mana on turn 2; Arcane Signet ({2}), drawn on turn 1 (a
        # paid mulligan bottoms a rock the hand cannot cast), stays in the
        # hand, 1 mana on each.
        for rock, seven, draws, mana, in_hand in (("Sol Ring", ["Forest", "Sol Ring"], [], [2, 3], False),
                                                  ("Arcane Signet", ["Forest"], ["Arcane Signet"], [1, 1], True)):
            with self.subTest(rock=rock):
                self.assertEqual((turns(one_game(seven, draws), "mana_by_turn", 2),
                                  rock in hand_after(2, seven, draws)), (mana, in_hand))

    def test_signet_makes_a_colour_of_the_commander(self):
        # Forest ({G}) and Plains ({W}) cannot pay Baylen's {R}{G}{W}; with
        # Arcane Signet, paid on turn 2, its one mana is the {R} on turn 3.
        without, with_signet = one_game(["Forest", "Plains"]), one_game(["Forest", "Plains", "Arcane Signet"])
        self.assertEqual((without["commander_castable_turn"], with_signet["commander_castable_turn"]), ([], [3]))

    def test_a_card_outside_the_rock_table_is_not_cast_as_a_rock(self):
        # Chromatic Lantern ({3}) is not in the rock table (the deck does not
        # run it): with three lands it stays in the hand, and turn 4 (no land)
        # makes their three mana.
        seven = ["Forest", "Plains", "Mountain", "Chromatic Lantern"]
        self.assertEqual((turns(one_game(seven), "mana_by_turn", 4), "Chromatic Lantern" in hand_after(4, seven)),
                         ([1, 2, 3, 3], True))


def one_game(seven, draws=(), bottom=(), metadata=METADATA, filler=FILLER):
    """run_simulation (the function the exporter runs for this deck) over one
    pinned game: ``seven`` padded with ``filler`` is the opening hand (the
    deck's last seven cards), ``draws`` are the draws of turns 1, 2, ... in
    order, and ``bottom`` sits at the library's bottom under twelve fillers.
    Every game the run deals (a mulligan too) is dealt from this order."""
    seven = list(seven) + [filler] * (7 - len(seven))
    order = list(bottom) + [filler] * 12 + list(reversed(draws)) + seven
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's mana cards are
    paid from one pool, so mana spent on one card does not pay for another,
    and a rock's or an untapped found land's mana joins that pool as it
    enters. Card texts (data/card-metadata.json): Sol Ring {1}, "{T}: Add
    {C}{C}."; Arcane Signet {2}, one mana of the commander's colours ({R},
    {G} or {W}); Nature's Lore {1}{G}, "Search your library for a Forest
    card, put that card onto the battlefield" (a basic Forest enters
    untapped); Elvish Mystic {G}, "{T}: Add {G}.", from the turn after it
    enters; Forest {G}, Plains {W}. The turn's record is its highest point
    (stage 3): after the land drop, or after a mana card, from what is left."""

    def test_mana_spent_on_a_rock_does_not_pay_for_a_ramp_spell(self):
        # Turn 1: the Forest's {G} pays Sol Ring; its {C}{C} cannot pay
        # Nature's Lore's {G}: {G} 1 before Sol Ring, {C}{C} after it, 2.
        # Turn 2: no land; the Forest and Sol Ring, 3 ({G} 1); {G} and {C}
        # pay Nature's Lore, which finds the library's Forest: {C} and the
        # new Forest's {G}, 2 ({G} 1). Had the Lore been cast on turn 1, turn
        # 2 would start at two Forests and Sol Ring, 4.
        stats = one_game(["Forest", "Sol Ring", "Nature's Lore"], bottom=["Forest"])
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2)],
                          [stats["g_by_turn"][t][0] for t in (1, 2)]),
                         ([2, 3], [1, 1]))

    def test_mana_spent_on_a_rock_does_not_pay_for_a_mana_creature(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Elvish Mystic's
        # {G}: 2 after Sol Ring. Turn 2: the Forest and Sol Ring, 3; the
        # Forest pays the Mystic, which makes no mana that turn. Turn 3: the
        # Forest, Sol Ring and the Mystic, 4.
        stats = one_game(["Forest", "Sol Ring", "Elvish Mystic"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [2, 3, 4])

    def test_a_rocks_mana_pays_for_the_next_rock(self):
        # Turn 1: the Forest pays Sol Ring and Sol Ring's {C}{C} pays Arcane
        # Signet: 1, then {C}{C}, then the Signet's one, so 2. Turn 2 (no
        # land): the Forest, Sol Ring and the Signet, 4 (3 had the Signet
        # waited for turn 2).
        stats = one_game(["Forest", "Sol Ring", "Arcane Signet"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2)], [2, 4])

    def test_an_untapped_land_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: Plains (ranked above the Forest by name): {W}, no {G} for
        # the Mystic. Turn 2: the Forest; {W}{G} pay Nature's Lore, which
        # finds the library's Forest untapped; its {G} pays Elvish Mystic: 2
        # before the Lore, 1 after it, 0 after the Mystic (which makes
        # nothing yet). Turn 3: Plains, two Forests and the Mystic, 4.
        stats = one_game(["Forest", "Plains", "Nature's Lore", "Elvish Mystic"], bottom=["Forest"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [1, 2, 4])


HOOF = "Craterhoof Behemoth"   # {5}{G}{G}{G}: a filler no turn here can cast, never a castable spell


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop, and after
    each mana card the module pays for, from what is left of the turn's one
    pool plus the mana of what entered. Card texts: Baylen, the Haymaker
    {R}{G}{W}; Arcane Signet {2}, one mana of the commander's colours; Sol
    Ring {1}, "{T}: Add {C}{C}."; Elvish Mystic {G}, "{T}: Add {G}." (summoning
    sick the turn it enters); Forest {G}, Plains {W}.
    Equal land-drop ranks go by name, last name first: Plains before Forest.

    No hand of this deck casts Baylen with mana a rock nets the turn it is
    cast: his cost is all coloured and Sol Ring, the rock that nets mana,
    makes {C}. A test asserts that missing colour; another that Arcane
    Signet, which nets none, casts him the turn it is cast by making the {R}
    the lands lack."""

    def test_lands_that_pay_for_a_signet_do_not_also_cast_baylen(self):
        # Turn 2: Plains, Forest, then Arcane Signet paid with both: {G}{W}
        # before it, one mana of R/G/W after it. Baylen is castable at
        # neither point (old reading: Plains, Forest and the Signet, 3).
        # Turn 3: a second Forest; the lands and the Signet, 4 with
        # {R}{G}{W}: Baylen is castable on turn 3.
        stats = one_game(["Plains", "Forest", "Forest", "Arcane Signet"], filler=HOOF)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (2, 3)], stats["commander_castable_turn"]),
                         ([2, 4], [3]))

    def test_each_colour_is_taken_at_its_own_highest_point(self):
        # The same turn 2: {W} 1 and {G} 1 before the Signet, {R} 1 only
        # after it; 2 mana.
        stats = one_game(["Plains", "Forest", "Forest", "Arcane Signet"], filler=HOOF)
        self.assertEqual([stats[k][2][0] for k in ("mana_by_turn", "w_by_turn", "r_by_turn", "g_by_turn")],
                         [2, 1, 1, 1])

    def test_sol_ring_raises_the_total_but_makes_no_colour_for_baylen(self):
        # Turn 2: Plains, Forest; Sol Ring drawn, paid with the Plains: the
        # Forest and {C}{C}, 3. Before it {G}{W}; neither point has {R}:
        # Baylen is not castable. White is highest before Sol Ring (1) and
        # gone after it: the turn records 1.
        stats = one_game(["Plains", "Forest"], draws=[HOOF, "Sol Ring"], filler=HOOF)
        self.assertEqual((stats["mana_by_turn"][2], stats["r_by_turn"][2], stats["w_by_turn"][2],
                          stats["commander_by_turn"][2]),
                         ([3], [0], [1], 0))

    def test_a_signet_cast_that_turn_makes_the_missing_red(self):
        # Turn 4: Plains x3 and a Forest, no {R}; Arcane Signet drawn, paid
        # with two Plains: Plains, Forest and the Signet's one mana, {R}
        # among it: Baylen is castable on turn 4. The total: 4 (before the
        # Signet).
        stats = one_game(["Plains", "Plains", "Plains", "Forest"],
                         draws=[HOOF] * 3 + ["Arcane Signet"], filler=HOOF)
        self.assertEqual((stats["mana_by_turn"][4], stats["commander_castable_turn"]), ([4], [4]))

    def test_a_spell_castable_before_the_turn_s_mana_card_counts(self):
        # Turn 1: Forest, Elvish Mystic. After the land drop {G} casts the
        # Mystic: the turn has a castable spell (it is the Mystic), though
        # none is left in the hand once it is cast.
        stats = one_game(["Forest", "Forest", "Elvish Mystic"], filler=HOOF)
        self.assertEqual(stats["castable_spell_by_turn"][1], 1)


class LandTableTests(unittest.TestCase):
    """Lands through the whole simulation run. Card texts: Castle Ardenvale
    "enters tapped unless you control a Plains. {T}: Add {W}."; Plains adds
    {W}, Mountain {R}, Forest {G}; Sacred Foundry is a Land — Mountain Plains
    ({R} or {W}); Elvish Mystic {G}, adds {G} from the turn after it enters;
    Nature's Lore {1}{G}, "Search your library for a Forest card, put that
    card onto the battlefield" (a basic Forest enters untapped)."""

    def test_castle_ardenvale_enters_tapped_unless_you_control_a_plains(self):
        # Turn 1 the other land, turn 2 the Castle. Beside a Mountain it
        # enters tapped: one mana on turn 2, and a tapped land drop. Beside a
        # Plains or Sacred Foundry (a Plains) it enters untapped: two mana.
        cases = [("Mountain", 1, {1: 0, 2: 1}), ("Plains", 2, {1: 0, 2: 0}), ("Sacred Foundry", 2, {1: 0, 2: 0})]
        for first, mana, tapped in cases:
            with self.subTest(first=first):
                stats = one_game(["Castle Ardenvale", first])
                self.assertEqual((stats["mana_by_turn"][2], stats["tapped_land_turns"]), ([mana], tapped))

    def test_the_tapped_land_drop_figure_counts_the_land_drop(self):
        # Turn 1: Forest, Elvish Mystic. Turn 2: Castle Ardenvale (no Plains
        # out: tapped) is the land drop; Forest and the Mystic pay Nature's
        # Lore, which puts the library's Forest onto the battlefield untapped.
        # The land drop entered tapped: turn 2 counts one. (The turn's mana:
        # the Forest and the Mystic before Nature's Lore, 2; the found Forest
        # after it, 1.)
        stats = one_game(["Forest", "Elvish Mystic", "Nature's Lore", "Castle Ardenvale"], bottom=["Forest"])
        self.assertEqual((stats["tapped_land_turns"], stats["mana_by_turn"][2]), ({1: 0, 2: 1}, [2]))

    def test_a_fetch_land_goes_as_the_land_it_finds_by_its_own_name(self):
        # Prismatic Vista finds the library's one Mountain ("a basic land
        # card"): before the Forest, one colour each, by the Vista's name.
        # Command Tower, of three colours, goes before it.
        stats = one_game(["Prismatic Vista", "Forest"], bottom=["Mountain"])
        self.assertEqual([turns(stats, f"{c}_by_turn", 2) for c in "wrg"], [[0, 0], [1, 1], [0, 1]])
        stats = one_game(["Prismatic Vista", "Command Tower"], bottom=["Mountain"])
        self.assertEqual([turns(stats, f"{c}_by_turn", 2) for c in "wrg"], [[1, 1], [1, 2], [1, 1]])

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under twelve fillers:
        # the seven and ten draws never reach it. The run stops on it all the
        # same, naming the card and the module, instead of reading it as
        # colourless. (Every land of the deck is played through the run by
        # the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_stampede_acres: .*Probe Land"):
            one_game(["Forest"] * 3, bottom=["Probe Land"], metadata=metadata)


def turns(stats, key, last):
    """A figure of the one game on turns 1 to ``last``."""
    return [stats[key][t][0] if isinstance(stats[key][t], list) else stats[key][t] for t in range(1, last + 1)]


class PaymentTests(unittest.TestCase):
    """Which mana pays with neither filter land out (beside one every way to
    pay stays open: FilterLandTests): each coloured symbol in turn, the colour
    with the fewest sources for what it still needs first, from the source of
    the fewest colours, among equals the one that stands first (lands in play
    order). Then generic takes {C}; then Delighted Halfling's (HalflingTests);
    then mana of one colour, in the order W, U, B, R, G; then wider mana. Card
    texts beside those above: Sacred Foundry {R} or {W}; Temple Garden, Brushland {G} or {W}; Karplusan
    Forest, Stomping Ground {R} or {G} (Brushland's and Karplusan Forest's {C}
    is not read); Mountain {R}; Peregrin Took {2}{G}."""

    def test_the_scarcest_colour_is_paid_first(self):
        # T1 Sacred Foundry, T2 Temple Garden, T3 Forest. Baylen {R}{G}{W}: {R}
        # has one source, {G} and {W} two each. {R} takes the Foundry, then
        # {W} (now one source) the Garden, {G} the Forest: payable on T3.
        # ({W} first: it takes the Foundry, and no {R} is left, ever.)
        stats = one_game(["Sacred Foundry", "Forest"], draws=[HOOF, "Temple Garden"], filler=HOOF)
        self.assertEqual((turns(stats, "mana_by_turn", 3), stats["commander_castable_turn"]), ([1, 2, 3], [3]))

    def test_the_scarcest_colour_is_read_against_what_the_cost_still_needs(self):
        # A made-up {R}{R}{W} sorcery; T1 Sacred Foundry, T2 Temple Garden, T3
        # Mountain. {R} has two sources for two symbols, {W} two for one: {R}
        # takes the Mountain, then the Foundry, {W} the Garden. (Sources
        # alone: a tie, {W} first takes the Foundry, and one {R} is left.)
        metadata = {**METADATA, "Probe": {"type_line": "Sorcery", "mana_cost": "{R}{R}{W}", "cmc": 3}}
        stats = one_game(["Sacred Foundry", "Mountain", "Probe"], draws=[HOOF, "Temple Garden"],
                         metadata=metadata, filler=HOOF)
        self.assertEqual(turns(stats, "castable_spell_by_turn", 3), [0, 0, 1])

    def test_generic_mana_takes_colourless_mana_before_a_land_that_stands_first(self):
        # T1: the Mountain (Mountain comes after Forest by name) pays Sol
        # Ring. T2: Forest, the Signet drawn; {R}{G}{C}{C}: its {2} takes
        # {C}{C}, leaving {R}, {G} and the Signet's {W}: Baylen on T2. ({R}
        # and {G}, which stand first: {C}{C} and the Signet's one, no Baylen
        # before T3.)
        stats = one_game(["Mountain", "Forest", "Sol Ring"], draws=[HOOF, "Arcane Signet"], filler=HOOF)
        self.assertEqual((turns(stats, "mana_by_turn", 3), stats["commander_castable_turn"]), ([2, 4, 5], [2]))

    def test_a_coloured_symbol_and_generic_mana_take_the_narrowest_source(self):
        # T1 Temple Garden, T2-T4 Forests. T4: the Lore drawn takes {G} and
        # {1} from two Forests and finds Stomping Ground untapped: Garden {W},
        # Forest {G}, Stomping Ground {R}: Baylen on T4, whose lands alone
        # make no {R}. (The Garden spent on either symbol: no {W} left on T4,
        # Baylen on T5.)
        stats = one_game(["Temple Garden"] + ["Forest"] * 3, draws=[HOOF] * 3 + ["Nature's Lore"],
                         bottom=["Stomping Ground"], filler=HOOF)
        self.assertEqual((turns(stats, "mana_by_turn", 5), stats["commander_castable_turn"]), ([1, 2, 3, 4, 5], [4]))

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # T1 Forest, T2 the Plains drawn; Sol Ring drawn on T3 takes the
        # Plains' {W}: {G}{C}{C} pays Peregrin Took {2}{G}. (The Forest, which
        # stands first, spent: {W}{C}{C} does not.)
        hand, draws = ["Forest", HOOF], [HOOF, "Plains", "Sol Ring"]
        self.assertEqual((turns(one_game(hand, draws=draws, filler=HOOF), "mana_by_turn", 3),
                          left_pays(sim, "Peregrin Took", 3, hand, draws)), ([1, 2, 3], True))

    def test_among_equal_sources_the_first_pays_a_coloured_symbol(self):
        # T1 Brushland, T2 Karplusan Forest, T3 Plains and the Lore drawn. Its
        # {G} takes Brushland, the first of two sources of {G} as wide, its
        # {1} the Plains; it finds Stomping Ground: Karplusan Forest and
        # Stomping Ground make {R} twice. (Karplusan Forest spent: once.)
        stats = one_game(["Brushland", "Plains"], draws=[HOOF, "Karplusan Forest", "Nature's Lore"],
                         bottom=["Stomping Ground"], filler=HOOF)
        self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "r_by_turn", 3)), ([1, 2, 3], [0, 1, 2]))

    def test_colours_as_scarce_as_each_other_are_paid_in_the_order_wubrg(self):
        # No rock, search or mana creature of the deck costs two colours, so
        # two costs are made up: Nature's Lore {R}{W}, Elvish Mystic {W}{W}. T1
        # Sacred Foundry, T2 Stomping Ground, T3 Overgrown Farmland (it would
        # enter tapped before): two sources of {R}, two of {W}. {W} first takes
        # the Foundry, {R} Stomping Ground; the Farmland and the Temple Garden
        # found, both untapped, pay the Mystic. T4, no land: four lands and the
        # Mystic, 5. ({R} first takes the Foundry, {W} the Farmland: Stomping
        # Ground and the Garden hold one {W}, the Mystic waits for T4, 4.)
        metadata = {**METADATA, "Nature's Lore": {**METADATA["Nature's Lore"], "mana_cost": "{R}{W}"},
                    "Elvish Mystic": {**METADATA["Elvish Mystic"], "mana_cost": "{W}{W}"}}
        stats = one_game(["Sacred Foundry", "Overgrown Farmland", "Elvish Mystic"],
                         draws=[HOOF, "Stomping Ground", "Nature's Lore"], bottom=["Temple Garden"],
                         metadata=metadata, filler=HOOF)
        self.assertEqual(turns(stats, "mana_by_turn", 4), [1, 2, 3, 5])


class SearchTests(unittest.TestCase):
    """Nature's Lore {1}{G}: when it is cast, and which Forest card it takes
    (the module's choice): one that enters untapped first, then the one that
    adds the most colours the lands out do not make, then the one of the most
    colours, then the later name."""

    def test_a_search_with_nothing_to_find_is_not_cast(self):
        # T1 Plains, T2 Forest: {W}{G} would pay the Lore, but the library
        # holds no Forest card, so the Forest's {G} pays Elvish Mystic. T3:
        # Plains, Forest and the Mystic, 3. (The Lore cast: the Mystic waits
        # for T3, 2 mana.)
        stats = one_game(["Forest", "Plains", "Nature's Lore", "Elvish Mystic"])
        self.assertEqual(turns(stats, "mana_by_turn", 3), [1, 2, 3])

    def test_a_search_finds_no_other_basic(self):
        # T1 Plains, T2 Forest: {W}{G} would pay the Lore, but the library's
        # one land is no Forest card: it is not cast. T3, no land: 2 mana
        # still. (The basic found: 3.)
        for basic in ("Plains", "Mountain"):
            with self.subTest(library=basic):
                stats = one_game(["Forest", "Plains", "Nature's Lore"], bottom=[basic])
                self.assertEqual(turns(stats, "mana_by_turn", 3), [1, 2, 2])

    def test_a_search_in_the_hand_is_a_castable_spell(self):
        # T1: Plains, {W}: nothing. T2: {W}{G} pay the Lore, the one spell of
        # the hand these turns can cast. T3: it is gone.
        stats = one_game(["Forest", "Plains", "Nature's Lore"], bottom=["Forest"], filler=HOOF)
        self.assertEqual(turns(stats, "castable_spell_by_turn", 3), [0, 1, 0])

    def test_it_takes_a_colour_the_lands_out_lack(self):
        # T2: Plains and Forest pay the Lore. Stomping Ground adds {R}, Temple
        # Garden, nearer the bottom, nothing new. T3: Baylen.
        stats = one_game(["Forest", "Plains", "Nature's Lore"], bottom=["Temple Garden", "Stomping Ground"])
        self.assertEqual((turns(stats, "r_by_turn", 3), stats["commander_castable_turn"]), ([0, 1, 1], [3]))

    def test_the_colours_of_a_rock_out_do_not_count(self):
        # T2: Plains and Forest pay Arcane Signet ({R}, {G} or {W}). T3, no
        # land: no land out makes {R}, so the Lore finds Stomping Ground: {R}
        # twice from T3, with the Signet's. (The Signet's colours counted:
        # Temple Garden, the later name, and {R} once.)
        for bottom in (["Temple Garden", "Stomping Ground"], ["Stomping Ground", "Temple Garden"]):
            with self.subTest(bottom=bottom):
                stats = one_game(["Forest", "Plains", "Arcane Signet", "Nature's Lore"], bottom=bottom)
                self.assertEqual((turns(stats, "mana_by_turn", 4), turns(stats, "r_by_turn", 4)),
                                 ([1, 2, 3, 4], [0, 1, 2, 2]))

    def test_the_colour_of_a_tapped_land_out_is_not_new(self):
        # T1: the Forest pays the Mystic. T2: Castle Ardenvale, no Plains out:
        # tapped. The Forest and the Mystic pay the Lore: {W} is the Castle's,
        # so Stomping Ground's {R} is the new colour. (The tapped Castle not
        # counted: Temple Garden, nearer the bottom, adds {W}: no {R}.)
        stats = one_game(["Forest", "Elvish Mystic", "Castle Ardenvale", "Nature's Lore"],
                         bottom=["Temple Garden", "Stomping Ground"])
        self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "r_by_turn", 3)), ([1, 2, 4], [0, 1, 1]))

    def test_the_colours_of_a_creature_out_are_new(self):
        # T1: the Forest pays Birds of Paradise. T2: Eiganjo ({W}; its name
        # comes before Forest), the Lore: {R} is made by the Birds alone and
        # counts as new: Stomping Ground. {R} on T3: the Birds' and Stomping
        # Ground's, 2. (Else Temple Garden: 1.)
        stats = one_game(["Forest", "Eiganjo, Seat of the Empire", "Birds of Paradise", "Nature's Lore"],
                         bottom=["Temple Garden", "Stomping Ground"])
        self.assertEqual((stats["mana_by_turn"][3], stats["r_by_turn"][3]), ([4], [2]))

    def test_with_no_new_colour_it_takes_the_land_of_the_most_colours(self):
        # T1 Karplusan Forest ({R} or {G}), T2 Forest: neither land adds a
        # colour, and Stomping Ground makes two: {R} on T3 is 2. (The basic
        # Forest, nearer the bottom: 1.)
        stats = one_game(["Karplusan Forest", "Forest", "Nature's Lore"], bottom=["Forest", "Stomping Ground"])
        self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "r_by_turn", 3)), ([1, 2, 3], [1, 1, 2]))


class ManaCreatureTests(unittest.TestCase):
    """Birds of Paradise {G}, one mana of any colour; Elvish Mystic {G}, {G}.
    The module casts its mana creatures cheapest first, equal costs by name."""

    def test_equal_costs_are_cast_by_name(self):
        # T1: the Forest's {G} pays one of the two: the Birds. T2, the second
        # Forest: {G}{G} and the Birds' any colour, {U} among it. (The Mystic
        # first: the Birds are cast on T2, no {U} yet.)
        for hand in (["Forest", "Birds of Paradise", "Elvish Mystic"],
                     ["Elvish Mystic", "Birds of Paradise", "Forest"]):
            with self.subTest(hand=hand):
                stats = one_game(hand + ["Forest"])
                self.assertEqual(turns(stats, "u_by_turn", 2), [0, 1])

    def test_the_cheapest_is_cast_first(self):
        # Every mana creature of the deck costs {G}, so the Birds are given a
        # made-up {1}{G}. Two Forests and no {G} creature payable before them:
        # both are drawn by T2 (the Mystic then). T2: {G}{G}: the Mystic, and
        # one {G} left does not pay the Birds. T3, no land: 3 mana, no {U}.
        # (The Birds first: {U} on T3.)
        metadata = {**METADATA, "Birds of Paradise": {**METADATA["Birds of Paradise"], "mana_cost": "{1}{G}"}}
        stats = one_game(["Forest", "Forest", "Birds of Paradise"], draws=[FILLER, "Elvish Mystic"], metadata=metadata)
        self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "u_by_turn", 3)), ([1, 2, 3], [0, 0, 0]))


class HalflingTests(unittest.TestCase):
    """Delighted Halfling {G}: "{T}: Add {C}." and "{T}: Add one mana of any
    color. Spend this mana only to cast a legendary spell": {R}, {G} or {W} for
    Baylen {R}{G}{W} and every other legendary spell, {C} for any other. It
    makes mana from the turn after it is cast. The Craterhoofs around the hand
    are never castable here."""

    def test_its_colour_pays_a_legendary_spell_and_no_other(self):
        # T1: a Forest pays the Halfling, the turn's castable spell. T2:
        # {G}{G} and the Halfling's: {W} for a legendary spell, else {C}. T3, no
        # land: the same.
        for spell, castable in (
                ("The Queen of Dale", 1),        # legendary creature, {1}{W}
                ("Peregrin Took", 1),            # legendary creature, {2}{G}
                ("Voice of Victory", 0),         # creature, {1}{W}
                ("Staff of the Storyteller", 0),  # artifact, {1}{W}
                ("Impact Tremors", 0),           # enchantment, {1}{R}
                ("Winds of Abandon", 0)):        # sorcery, {1}{W}
            with self.subTest(spell=spell):
                stats = one_game(["Forest", "Forest", "Delighted Halfling", spell], filler=HOOF)
                self.assertEqual(turns(stats, "castable_spell_by_turn", 3), [1, castable, castable])

    def test_a_legendary_spell_need_be_no_creature(self):
        # T1: the Plains (before the Forest by name) pays Sol Ring. T2: the
        # Forest pays the Halfling. T3, no land: {W}{G}{C}{C} and the
        # Halfling's, the second {W} of Elspeth, Storm Slayer {3}{W}{W}, a
        # legendary planeswalker, but not the second {G} of Seedborn Muse
        # {3}{G}{G}, a creature.
        for spell, castable in (("Elspeth, Storm Slayer", 1), ("Seedborn Muse", 0)):
            with self.subTest(spell=spell):
                stats = one_game(["Plains", "Forest", "Sol Ring", "Delighted Halfling", spell], filler=HOOF)
                self.assertEqual((turns(stats, "mana_by_turn", 3), stats["castable_spell_by_turn"][3]),
                                 ([2, 4, 5], castable))

    def test_it_pays_baylen_and_the_colour_figures_count_it(self):
        # T1: a Forest pays the Halfling. T2: the Plains drawn (before the
        # second Forest by name): {G}{W} and the Halfling's {R}: Baylen. {W} 2,
        # {R} 1 and {G} 2 count the Halfling's; {U} and {B}, which no card of
        # the deck costs, do not.
        stats = one_game(["Forest", "Forest", "Delighted Halfling"], draws=[HOOF, "Plains"], filler=HOOF)
        self.assertEqual((stats["commander_castable_turn"], [turns(stats, f"{c}_by_turn", 2) for c in "wubrg"]),
                         ([2], [[0, 2], [0, 0], [0, 0], [0, 1], [1, 2]]))

    def test_it_pays_no_green_for_a_mana_creature(self):
        # T1: the Forest (after Eiganjo by name) pays the Halfling, first of
        # the three by name. T2, Eiganjo {W}: 3; the Forest pays the Mystic, and
        # neither {W} nor the Halfling's {C} the Fyndhorn Elves {G}. T3, no
        # land: 4; the Forest pays them. T4: 5. (Paid on T2: 5 on T3.)
        stats = one_game(["Forest", "Eiganjo, Seat of the Empire", "Delighted Halfling", "Elvish Mystic",
                          "Fyndhorn Elves"], filler=HOOF)
        self.assertEqual(turns(stats, "mana_by_turn", 4), [1, 3, 4, 5])

    def test_it_pays_generic_mana_before_a_land_does(self):
        # T1: a Forest pays the Halfling. T2: two Forests and the Halfling, 3.
        # Sol Ring drawn: the Halfling's {C} pays it, and {G}{G}{C}{C}, 4, pay
        # Natural Order {2}{G}{G}, a sorcery. (A Forest spent on the Ring: one
        # {G} and three {C}, no.) Drumbellower {2}{W}, a creature: the
        # Halfling's {C} is part of its {2} beside a Forest and the Plains drawn.
        hand = ["Forest", "Forest", "Delighted Halfling"]
        ring = [HOOF, "Sol Ring"]
        self.assertEqual((one_game(hand, draws=ring, filler=HOOF)["mana_by_turn"][2],
                          left_pays(sim, "Natural Order", 2, hand, ring)), ([4], True))
        stats = one_game([*hand, "Drumbellower"], draws=[HOOF, "Plains"], filler=HOOF)
        self.assertEqual((stats["mana_by_turn"][2], stats["castable_spell_by_turn"][2]), ([3], 1))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-27: 27 nonbasic lands and ten
        # basics (Plains 5, Forest 4, Mountain 1), Sol Ring and Arcane Signet,
        # 60 other cards, the mana creatures and Nature's Lore among them. A
        # swap that moves these counts updates them by hand. No run shows them
        # all: the console prints the lands, rocks and spells, not how many of
        # each basic nor which cards are the rocks.
        cards = sim.ENGINE.build_decklist(DECK)
        kinds = sim.ENGINE.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), [cards.count(basic) for basic in ("Plains", "Forest", "Mountain")],
                          {kind: len(names) for kind, names in kinds.items()}, sorted(kinds["rocks"])),
                         (99, [5, 4, 1], {"lands": 37, "rocks": 2, "spells": 60}, ["Arcane Signet", "Sol Ring"]))


class MulliganTests(unittest.TestCase):
    def test_a_seven_with_more_than_five_lands_is_mulliganed(self):
        # Seven cards, Plains and Craterhoofs: five lands are kept, six are
        # not (dealt the same again, then kept on the paid mulligan).
        found = {lands: dict(one_game(["Plains"] * lands, filler=HOOF)["mulligan_attempts"]) for lands in (5, 6)}
        self.assertEqual(found, {5: {0: 1}, 6: {2: 1}})

    def test_a_mana_creature_is_a_source_where_the_hand_can_cast_it(self):
        # Birds of Paradise {G}: a Forest casts it, two sources, kept. A Plains
        # does not: dealt the same again, mulliganed a second time and kept.
        self.assertEqual([dict(one_game([land, "Birds of Paradise"])["mulligan_attempts"])
                          for land in ("Forest", "Plains")], [{0: 1}, {2: 1}])

    def test_a_filter_land_as_the_only_land_makes_colourless_alone(self):
        # Its {C} casts Sol Ring {1}, no mana creature {G}; beside a Plains
        # Wooded Bastion makes the {G}, Fire-Lit Thicket does not (two lands
        # keep the hand in either case).
        for land in ("Fire-Lit Thicket", "Wooded Bastion"):
            with self.subTest(land=land):
                self.assertEqual([dict(one_game([land, card], filler=HOOF)["mulligan_attempts"])
                                  for card in ("Sol Ring", "Elvish Mystic", "Birds of Paradise", "Plains")],
                                 [{0: 1}, {2: 1}, {2: 1}, {0: 1}])


class CountTests(unittest.TestCase):
    def test_a_turn_without_a_colour_is_counted_for_each_colour(self):
        # T1 Plains: {W} only. T2 Karplusan Forest: {R} or {G} too.
        stats = one_game(["Plains", "Plains"], draws=[FILLER, "Karplusan Forest"])
        self.assertEqual({c: turns(stats, f"zero_{c}_by_turn", 2) for c in "wubrg"},
                         {"w": [0, 0], "u": [1, 1], "b": [1, 1], "r": [1, 0], "g": [1, 0]})

    def test_a_curve_is_a_castable_spell_on_each_of_turns_1_to_4(self):
        # Two Forests and Craterhoofs; a mana creature costing {G}, the turn's
        # one castable spell, is drawn and cast on each of the first turns: on
        # four of them, a curve; on three, none.
        creatures = ["Elvish Mystic", "Delighted Halfling", "Birds of Paradise", "Fyndhorn Elves"]
        for drawn, castable, curves in ((creatures, [1, 1, 1, 1, 0], 1), (creatures[:3], [1, 1, 1, 0, 0], 0)):
            with self.subTest(drawn=len(drawn)):
                stats = one_game(["Forest", "Forest"], draws=drawn + [HOOF] * (5 - len(drawn)), filler=HOOF)
                self.assertEqual((turns(stats, "castable_spell_by_turn", 5), stats["curve_out_games"]),
                                 (castable, curves))


class FilterLandTests(unittest.TestCase):
    """Fire-Lit Thicket: "{T}: Add {C}. {R/G}, {T}: Add {R}{R}, {R}{G}, or
    {G}{G}." Wooded Bastion: the same of "{G/W}", {G} and {W}. (mana, {R}, {G},
    {W}) on the turn the lands of the opening hand are all out."""

    def test_what_pays_for_one(self):
        # A Mountain or a Forest pays for the Thicket, a Plains does not: {W}
        # and {C}. Delighted Halfling's {C}, or a colour for a legendary spell
        # alone, pays for no ability: T1 the Forest casts it, and T2 the Forest
        # pays, beside the Halfling's one of any colour.
        for seven, want in ((["Mountain", "Fire-Lit Thicket"], (2, 2, 2, 0)),
                            (["Forest", "Fire-Lit Thicket"], (2, 2, 2, 0)),
                            (["Plains", "Fire-Lit Thicket"], (2, 0, 0, 1)),
                            (["Plains", "Wooded Bastion"], (2, 0, 2, 2)),
                            (["Forest", "Fire-Lit Thicket", "Delighted Halfling"], (3, 3, 3, 1))):
            with self.subTest(seven=seven):
                stats = one_game(seven, filler=HOOF)
                self.assertEqual(tuple(stats[f"{figure}_by_turn"][2][0] for figure in ("mana", "r", "g", "w")), want)

    def test_one_pays_for_the_other(self):
        # T3 beside a Plains: its {W} pays the Bastion for {G}{G} or {G}{W}, a
        # {G} of it the Thicket. Baylen's {R}{G}{W} is {W} kept off the
        # Bastion, {R}{G} off the Thicket; at most two {R}, three {G}, two {W}.
        stats = one_game(["Plains", "Fire-Lit Thicket", "Wooded Bastion"], filler=HOOF)
        self.assertEqual([stats[f"{figure}_by_turn"][3][0] for figure in ("mana", "r", "g", "w")], [3, 2, 3, 2])
        self.assertEqual(stats["commander_castable_turn"], [3])

    def test_the_land_of_fewer_colours_pays(self):
        # T3 a Forest, Temple Garden and the Thicket: Baylen's {W} is the
        # Garden's alone, so the Forest pays the Thicket for {R}{G}.
        self.assertEqual(one_game(["Forest", "Temple Garden", "Fire-Lit Thicket"], filler=HOOF)[
            "commander_castable_turn"], [3])

    def test_what_a_rock_leaves_beside_one_pays_for_a_legendary_spell(self):
        # T1 the Plains, T2 the Forest, which pays the Halfling, T3 the Thicket.
        # T4, Sol Ring drawn: the Forest pays the Thicket, one of its two the Ring.
        # Left: the Plains' {W}, the other {R} or {G}, the Ring's {C}{C} and
        # the Halfling's {W}: Elspeth, Storm Slayer {3}{W}{W}, legendary, and
        # no Elspeth that is not.
        elspeth = "Elspeth, Storm Slayer"
        self.assertEqual(METADATA[elspeth]["mana_cost"], "{3}{W}{W}")
        plain = {**METADATA, elspeth: {**METADATA[elspeth], "type_line": "Planeswalker — Elspeth"}}
        self.assertEqual([left_pays(sim, elspeth, 4, ["Plains", "Forest", "Fire-Lit Thicket", "Delighted Halfling"],
                                    [HOOF] * 3 + ["Sol Ring"], metadata=metadata) for metadata in (METADATA, plain)],
                         [True, False])


class LandOrderTests(unittest.TestCase):
    """The land drop's order on turn 1's empty battlefield, written lowest
    first: a fetch land with nothing to find; a land that would enter tapped
    before one that would not; then the fewer colours, then the fewer kinds of
    mana, {C} one of them; a tie goes to the later name. Entering tapped here:
    Castle Ardenvale (no Plains), the check lands (none of their types), Canopy
    Vista (no basic land), the slow lands (no other land) and Turbulent Steppe
    (the same). The two filter lands make {C} alone: nothing pays for their
    colours."""

    ORDER = [
        "Fabled Passage", "Prismatic Vista", "Windswept Heath",
        "Castle Ardenvale",
        "Canopy Vista", "Clifftop Retreat", "Overgrown Farmland", "Rockfall Vale", "Rootbound Crag", "Sunpetal Grove",
        "Turbulent Steppe",
        "Fire-Lit Thicket", "Wooded Bastion",
        "Eiganjo, Seat of the Empire", "Forest", "Mountain", "Plains",
        "Horizon Canopy", "Inspiring Vantage", "Razorverge Thicket", "Sacred Foundry", "Spectator Seating",
        "Spire Garden", "Stomping Ground", "Temple Garden",
        "Battlefield Forge", "Brushland", "Karplusan Forest",
        "Command Tower", "Exotic Orchard"]

    def test_the_order_names_every_land_of_the_deck(self):
        # No game shows a land left out of ORDER: the test below would compare
        # it with nothing.
        self.assertEqual(sorted(self.ORDER), sorted({entry["name"] for entry in DECK["decklist"]
                                                     if "Land" in METADATA[entry["name"]]["type_line"]}))

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Off the kept game: the record does not say which land was bottomed.
        # Two sevens of Craterhoofs (no source) are mulliganed; the third deal,
        # seven lands, is kept and bottoms the land the land drop ranks
        # lowest. Each neighbouring pair of ORDER, either of the two held six
        # times.
        rest = [HOOF] * 14
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    deals = iter([rest + [HOOF] * 7, rest + [HOOF] * 7, rest + seven])
                    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
                        kept = sim.ENGINE.commander_mulligan(rest + seven, METADATA, set(seven))
                    self.assertEqual((kept.mulligan_attempt, kept.library[0], len(kept.hand)), (2, lower, 6))


if __name__ == "__main__":
    unittest.main()
