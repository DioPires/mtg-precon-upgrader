"""scripts/mana_simulation_perpetual_bloom.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-11-27): the enters-tapped and colour conditions of the lands, what each
mana creature makes, the one-pool casting order, and the spell // land cards
played as backup lands (DEC-471, the tidal-legion pattern).
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_perpetual_bloom")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
G, W, C, GW = frozenset("G"), frozenset("W"), frozenset("C"), frozenset("GW")
WITCH = "Witch Enchanter // Witch-Blessed Meadow"
BALA = "Bala Ged Recovery // Bala Ged Sanctuary"
BOVINE, SAGE = "Transdimensional Bovine", "Somberwald Sage"
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here


def state(hand, lands=(), rocks=(), dorks=(), library=(FILLER,) * 5):
    """A game state with this board (every land entered on turn 0, every mana
    creature ready from turn 1) and ``library`` drawn from its end."""
    names = set(hand) | set(lands) | set(rocks) | {d for d in dorks} | set(library)
    land_set = {n for n in names if sim.is_land_card(METADATA[n])} | (sim.MDFC_LANDS & names)
    st = sim.GameState(list(library), METADATA, land_set)
    st.library = list(library)
    st.hand = list(hand)
    st.battlefield_lands = list(lands)
    st.land_turns = [0] * len(lands)
    st.battlefield_rocks = list(rocks)
    st.battlefield_dorks = [{"name": d, "ready_turn": 1} for d in dorks]
    return st


class LandRuleTests(unittest.TestCase):
    def test_enters_tapped_rules(self):
        cases = [
            # "unless you control two or fewer other lands"
            ("Razorverge Thicket", ["Plains", "Forest"], 40, False),
            ("Razorverge Thicket", ["Plains", "Forest", "Command Tower"], 40, True),
            # "unless you control two or more other lands"
            ("Overgrown Farmland", ["Plains"], 40, True),
            ("Overgrown Farmland", ["Plains", "Forest"], 40, False),
            # "unless you control a Forest or a Plains"; a fetch counts as the basic it finds
            ("Sunpetal Grove", ["Command Tower"], 40, True),
            ("Sunpetal Grove", ["Plains"], 40, False),
            ("Sunpetal Grove", ["Windswept Heath"], 40, False),
            # "unless you control a Plains": Temple Garden is one; Verdant Catacombs ("a Swamp or
            # Forest card") finds only a Forest among basics, Flooded Strand ("a Plains or Island card") a Plains
            ("Castle Ardenvale", ["Forest"], 40, True),
            ("Castle Ardenvale", ["Temple Garden"], 40, False),
            ("Castle Ardenvale", ["Verdant Catacombs"], 40, True),
            ("Castle Ardenvale", ["Flooded Strand"], 40, False),
            # "unless you control two or more basic lands": Temple Garden is not basic
            ("Canopy Vista", ["Plains"], 40, True),
            ("Canopy Vista", ["Plains", "Forest"], 40, False),
            ("Canopy Vista", ["Plains", "Temple Garden"], 40, True),
            # Witch-Blessed Meadow: 3 life paid below six lands and while 13+ life; Sanctuary always tapped
            (WITCH, [], 40, False),
            (WITCH, ["Plains"] * 6, 40, True),
            (WITCH, [], 12, True),
            (BALA, [], 40, True),
        ]
        for name, lands, life, want in cases:
            with self.subTest(land=name, lands=lands, life=life):
                self.assertEqual(sim.land_enters_tapped(name, lands, life), want)

    def test_conditional_colours(self):
        cases = [
            # Hushwood Verge: {G}; {W} only with a Forest or a Plains
            ("Hushwood Verge", [], False, [G]),
            ("Hushwood Verge", ["Command Tower"], False, [G]),
            ("Hushwood Verge", ["Plains"], False, [GW]),
            # Gathering Place: {C}; {G}/{W} the turn it entered or with a basic land
            ("Gathering Place", ["Temple Garden"], False, [C]),
            ("Gathering Place", ["Temple Garden"], True, [GW]),
            ("Gathering Place", ["Forest"], False, [GW]),
        ]
        for name, lands, entered, want in cases:
            with self.subTest(land=name, lands=lands, entered=entered):
                self.assertEqual(sim.compute_land_sources(name, lands, entered), want)


class CreatureManaTests(unittest.TestCase):
    def test_what_each_mana_creature_makes(self):
        green, both = {"permanent_colors": {"G"}}, {"permanent_colors": {"G", "W"}}
        cases = [
            # "For each color among permanents you control, add one mana of that color."
            ("Bloom Tender", green, 1, [G]),
            ("Bloom Tender", both, 1, [W, G]),
            ("Faeburrow Elder", both, 1, [W, G]),
            # "{G} equal to the number of counters on her": one more each first main phase
            ("Jadzia Dax, Living Legacy", green, 3, [G, G, G]),
            # "two mana of any one color" / "three mana of any one color ... only to cast creature spells"
            (BOVINE, green, 1, [GW | {BOVINE}] * 2),
            (SAGE, green, 1, [GW | {SAGE, sim.CREATURES_ONLY}] * 3),
        ]
        for name, board, turns_ready, want in cases:
            with self.subTest(card=name, board=board["permanent_colors"]):
                self.assertEqual(sim.dork_sources(name, board, turns_ready), want)

    def test_tender_reads_the_colours_of_the_permanents_out(self):
        # Bloom Tender alone: green (itself). Beside Faeburrow Elder (green and
        # white): {W}{G}, and the Elder {W}{G}.
        alone = state([], dorks=["Bloom Tender"]).compute_mana_pool(2).sources
        both = state([], dorks=["Bloom Tender", "Faeburrow Elder"]).compute_mana_pool(2).sources
        self.assertEqual((sorted(map(sorted, alone)), sorted(map(sorted, both))),
                         ([["G"]], [["G"], ["G"], ["W"], ["W"]]))


class TurnTests(unittest.TestCase):
    def test_one_mana_pays_once(self):
        # Forest and Plains, no land drop; Arcane Signet ({2}) takes both and
        # adds one G/W, which pays Llanowar Elves ({G}); Elvish Mystic waits.
        st = state(["Arcane Signet", "Llanowar Elves", "Elvish Mystic"], lands=["Forest", "Plains"])
        st.play_turn(2)
        self.assertEqual((st.battlefield_rocks, [d["name"] for d in st.battlefield_dorks],
                          "Elvish Mystic" in st.hand), (["Arcane Signet"], ["Llanowar Elves"], True))

    def test_generic_is_paid_with_colourless_first(self):
        # Forest, Plains and Sol Ring: Arcane Signet's {2} takes Sol Ring's
        # {C}{C}, so the Forest's {G} and the Signet's G/W pay Avacyn's Pilgrim
        # and Llanowar Elves ({G} each).
        st = state(["Arcane Signet", "Avacyn's Pilgrim", "Llanowar Elves"], lands=["Forest", "Plains"],
                   rocks=["Sol Ring"])
        st.play_turn(2)
        self.assertEqual([d["name"] for d in st.battlefield_dorks], ["Avacyn's Pilgrim", "Llanowar Elves"])

    def test_a_summoning_sick_creature_makes_no_mana(self):
        # Through run_simulation (drawn_game, below): Llanowar Elves and
        # Elvish Mystic ({G} each, "{T}: Add {G}.") beside one Forest; a
        # Plains drawn on turn 2. Turn 1: the Forest's {G} pays the Elves
        # (the module's order), which add nothing that turn: the Mystic waits
        # (1). Turn 2: Forest, Plains and the Elves (3) pay the Mystic, which
        # adds nothing: 3. Turn 3 (no land): Forest, Plains, the Elves and
        # the Mystic, 4. (Elves making mana the turn they enter would cast
        # both on turn 1 and give 4 on turn 2.)
        stats = drawn_game(["Forest", "Llanowar Elves", "Elvish Mystic"], draws=[HERD, "Plains"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [1, 3, 4])

    def test_spell_land_cards_are_played_only_with_no_other_land(self):
        with_plains = state([WITCH, "Plains"])
        with_plains.play_turn(1)
        meadow = state([WITCH])
        meadow.play_turn(1)
        sanctuary = state([BALA])
        sanctuary.play_turn(1)
        self.assertEqual(
            ((with_plains.battlefield_lands, WITCH in with_plains.hand, with_plains.life),
             (meadow.battlefield_lands, meadow.tapped_lands, meadow.life),
             (sanctuary.battlefield_lands, sanctuary.tapped_lands, sanctuary.life)),
            ((["Plains"], True, 40), ([WITCH], set(), 37), ([BALA], {0}, 40)))

    def test_a_searched_land_is_not_the_land_drop(self):
        # No land in hand; Three Visits puts Canopy Vista (no basic out:
        # tapped) onto the battlefield. No land was played that turn.
        st = state(["Three Visits"], lands=["Temple Garden", "Command Tower"],
                   library=["Canopy Vista"] + [FILLER] * 5)
        st.play_turn(2)
        self.assertEqual((st.battlefield_lands[-1], 2 in st.tapped_lands, st.land_drop_idx),
                         ("Canopy Vista", True, None))

    def test_the_tapped_land_drop_figure_counts_only_the_land_drop(self):
        # run_simulation's turn-1/2 figure (etbTapped), one pinned game each:
        # the seven dealt are the deck's last seven, the draws the cards above
        # them, Canopy Vista at the bottom. (A) Turn 1 Temple Garden; turn 2
        # Forest, untapped, then Three Visits puts Canopy Vista tapped (one
        # basic out). (B) Turn 1 Temple Garden and Sol Ring; turn 2 no land,
        # Three Visits puts Canopy Vista tapped (no basic out). Neither turn's
        # land drop entered tapped: 0 and 0 in both. (C) The seven hold Canopy
        # Vista and Sol Ring: turn 1's land drop is the Vista, tapped ("unless
        # you control two or more basic lands": none out); turn 2 has no land
        # drop: 1 and 0.
        def figure(seven, bottom=("Canopy Vista",)):
            order = list(bottom) + [FILLER] * 12 + seven
            with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                return sim.run_simulation(list(order), METADATA, 1)["tapped_land_turns"]

        self.assertEqual(
            (figure(["Temple Garden", "Forest", "Three Visits"] + [FILLER] * 4),
             figure(["Temple Garden", "Sol Ring", "Three Visits"] + [FILLER] * 4),
             figure(["Canopy Vista", "Sol Ring"] + [FILLER] * 5, bottom=())),
            ({1: 0, 2: 0}, {1: 0, 2: 0}, {1: 1, 2: 0}))


def one_game(seven, metadata=METADATA, bottom=()):
    """run_simulation (the function the exporter runs for this deck) over one
    pinned game: ``seven`` padded with fillers is the opening hand (the deck's
    last seven cards), the rest fillers, with ``bottom`` under fifteen of them
    (never drawn in ten turns). Every game the run deals (a mulligan too) is
    dealt from this order."""
    order = list(bottom) + [FILLER] * 15 + list(seven) + [FILLER] * (7 - len(seven))
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


HERD = "Storm Herd"   # {8}{W}{W}: a filler no turn here can cast, so it never counts as a castable spell


def drawn_game(seven, draws=(), filler=HERD, bottom=(), metadata=METADATA):
    """run_simulation over one pinned game: ``seven`` padded with ``filler``
    is the opening hand, ``draws`` the cards drawn on turns 1, 2, ... in that
    order, then ``filler`` for every later draw; ``bottom`` lies under them,
    where a search finds it and no draw reaches it."""
    later = list(draws) + [filler] * (15 - len(draws))
    order = list(bottom) + list(reversed(later)) + list(seven) + [filler] * (7 - len(seven))
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


class SpendableManaTests(unittest.TestCase):
    """The turn's record is read at its points: after the land drop, and after
    each mana card the module pays for, from what is left of the turn's one
    pool plus the mana of what entered. Card texts: Kwia Vigorbloom
    {3}{G}{W}{W}; Arcane Signet {2}, "{T}: Add one mana of any color in your
    commander's color identity"; Sol Ring {1}, "{T}: Add {C}{C}"; Llanowar
    Elves {G}, "{T}: Add {G}" (summoning sick the turn it enters); Ajani's
    Pridemate {1}{W}; The Gaffer {2}{W} (no other cost; never cast by the
    module); Plains {W}, Forest {G}. The land drop ranks Plains above
    Forest (equal ranks go by name, last name first), so Plains are played
    first."""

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

    def test_lands_that_pay_for_a_rock_do_not_also_cast_a_spell(self):
        # Turn 1: Plains, Sol Ring, Ajani's Pridemate ({1}{W}). After the land
        # drop: {W}, one short; after Sol Ring, paid with the Plains: {C}{C},
        # no {W}. No point of the turn casts the Pridemate.
        stats = drawn_game(["Plains", "Sol Ring", "Ajani's Pridemate"])
        self.assertEqual(stats["castable_spell_by_turn"][1], 0)

    def test_generic_mana_takes_one_colour_in_the_order_wubrg(self):
        # Forest, then a Plains drawn on turn 2; Sol Ring drawn on turn 3
        # takes the Plains' {W}: {G}{C}{C} pays Somberwald Sage {2}{G}, not
        # The Gaffer {2}{W}. (The Forest, which stands first: the other way
        # round.)
        got = {spell: drawn_game(["Forest", spell], draws=[HERD, "Plains", "Sol Ring"])["castable_spell_by_turn"][3]
               for spell in ("Somberwald Sage", "The Gaffer")}
        self.assertEqual(got, {"Somberwald Sage": 1, "The Gaffer": 0})

    def test_a_spell_payable_only_after_sol_ring_counts(self):
        # Plains, Plains on turns 1 and 2; Sol Ring drawn on turn 2. Turn 2:
        # {W}{W} (2) cannot pay The Gaffer ({2}{W}); a Plains pays Sol Ring:
        # {W}{C}{C} (3) can. Turn 1: {W}, no.
        stats = drawn_game(["Plains", "Plains", "The Gaffer"], draws=[HERD, "Sol Ring"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [0, 1])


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
        # artifact), three before the Signet. (Did the Sage pay for the
        # Signet, the lands and the Signet would be the Well's four.) Turn 5:
        # three lands and the Signet cast it.
        stats = drawn_game(["Forest", "Plains", "Plains", SAGE, "Well of Lost Dreams"],
                           draws=[HERD] * 3 + ["Arcane Signet"])
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (4, 5)], [0, 1])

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
        # turn 1: 1, then two lands and the Elves, 3 (the Plaza first: 1, 2, 3).
        # Winding Canyons ({C}) first: Jadzia Dax ({1}{G}, legendary) is cast
        # on turn 2, Bloom Tender ({1}{G}) never; Arcane Signet ({2}) on turn 2;
        # Three Visits ({1}{G}, a sorcery) never (Temple Garden would make 3 on
        # turn 3). Canopy Vista, a Forest, enters tapped after the Plaza: Utopia
        # Sprawl ({G}, an enchantment) waits for its {G}, on turn 3 (cast on
        # turn 2 it would add {W} on turn 3: 3).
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
    {W}, Forest {G}. How the module ranks the land drop (its choice): an
    untapped land before a tapped one, then two points for each colour it
    makes (Plaza of Heroes: none) and three for Command Tower; the two spell //
    land cards after every other land, tapped or not; equal ranks go by name,
    last name first."""

    def test_a_colourless_land_still_makes_colourless(self):
        # Plains, Forest, then the colourless land on turn 3: three mana, one
        # {W} and one {G}.
        for land in ("Winding Canyons", "Gavony Township"):
            with self.subTest(land=land):
                stats = one_game(["Plains", "Forest", land])
                self.assertEqual((stats["mana_by_turn"][3], stats["w_by_turn"][3], stats["g_by_turn"][3]),
                                 ([3], [1], [1]))

    def test_a_standing_fetchland_is_still_ranked_and_read(self):
        # Kept stand-in (decision 3): Windswept Heath stands as a land that
        # makes {G} or {W}, and ranks above a Forest as the land drop.
        stats = one_game(["Windswept Heath", "Forest"])
        self.assertEqual((stats["w_by_turn"][1], stats["g_by_turn"][1]), ([1], [1]))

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

    def test_a_hybrid_symbol_is_one_mana_of_either_colour(self):
        cost = METADATA[self.MIKEY]["mana_cost"]
        self.assertEqual(cost, "{G/W}{G/W}")
        cases = [
            ([G, W], True), ([G, G], True), ([W, W], True), ([GW, C], False),
            ([C, C], False), ([G], False), ([C, C, C, G], False), ([C, G, W], True),
        ]
        for sources, want in cases:
            with self.subTest(sources=[sorted(s) for s in sources]):
                st = state([self.MIKEY])
                self.assertEqual(sim.can_cast_from_hand(st, sim.ManaPool(sources)) == [self.MIKEY], want)

    def test_a_hybrid_cost_counts_toward_the_total(self):
        self.assertEqual(sim.parse_mana_cost("{G/W}{G/W}")["total"], 2)
        self.assertEqual(sim.parse_mana_cost("{1}{G/W}")["total"], 2)

    def test_hybrid_and_coloured_pips_share_the_pool(self):
        # {G}{G/W} needs a {G} and one more green or white; {W}{W} is not enough.
        pips = sim.parse_mana_cost("{G}{G/W}")
        self.assertEqual((sim.ManaPool([G, W]).can_cast(pips), sim.ManaPool([W, W]).can_cast(pips),
                          sim.ManaPool([G, C]).can_cast(pips)), (True, False, False))


if __name__ == "__main__":
    unittest.main()
