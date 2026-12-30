"""The mana cards the per-deck mana simulations play (owner-approved
2026-12-22), one fixed game a case.

Each game runs through the deck module's public entry (``run_simulation``)
with the shuffle pinned, and reads published figures only. Every expected
figure is worked by hand from the card texts of data/card-metadata.json,
quoted in each class.

A turn's mana is its highest point: the mana after the land drop, or what is
left after a card is paid for plus what that card makes at once.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Filler Card"   # no card of the game: never a land, a mana source or a castable spell
METADATA[FILLER] = {"type_line": "Sorcery", "cmc": 0}


def module(deck_id):
    return importlib.import_module("scripts.mana_simulation_" + deck_id.replace("-", "_"))


def run(deck_id, decklist, shuffle):
    sim = module(deck_id)
    with patch.object(sim.random, "shuffle", shuffle):
        return sim.run_simulation(decklist, METADATA, 1)


def game(deck_id, seven, draws=(), library=()):
    """One game: ``seven`` padded with fillers is the opening hand, ``draws``
    are the draws of turns 1, 2, ... in order, and ``library`` sits at the
    library's bottom, never drawn. A mulligan is dealt the same order."""
    seven = list(seven) + [FILLER] * (7 - len(seven))
    order = list(library) + [FILLER] * (14 - len(library) - len(draws)) + list(reversed(draws)) + seven
    return run(deck_id, order, lambda cards: cards.__setitem__(slice(None), order))


def left_pays(sim, spell, turn, seven, draws=(), library=(), metadata=METADATA):
    """Whether what the last card paid for on ``turn`` leaves, with what it
    makes that turn, pays for ``spell``, in a game of the module ``sim`` dealt
    as ``game`` deals one. The record does not say it: a turn that pays for a
    card has a castable spell, that card, whatever is left."""
    order = [*library, *[FILLER] * (14 - len(library) - len(draws)), *reversed(draws),
             *seven, *[FILLER] * (7 - len(seven))]
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        kept = sim.commander_mulligan(list(order), {**metadata, FILLER: METADATA[FILLER]},
                                      {*order} & {*sim.DECK.lands})
    kept.cards.read_costs(spell)            # a card the game need not hold
    for each in range(1, turn + 1):
        kept.play_turn(each)
    return any(kept.cards.pay(spell, kept.points[-1], cost) is not None
               for cost in kept.cards.spells[spell])


def stopped(deck_id, basic, name, **broken):
    """What stops a run with one card's data broken by hand, which no game
    reaches: the card is the library's last, under 25 of a basic land, never
    drawn, and the run ends before the first shuffle."""
    sim, card = module(deck_id), {**METADATA[name], **broken}
    with patch.object(sim.random, "shuffle") as shuffle, patch.dict(METADATA, {name: card}):
        try:
            sim.run_simulation([name, *[basic] * 25], METADATA, 1)
        except ValueError as why:
            assert not shuffle.called, f"{name}: stopped after a shuffle: {why}"
            return str(why)
    raise AssertionError(f"{name}: the run was not stopped")


def paid_mulligan(deck_id, seven):
    """One game kept on the paid mulligan: two sevens of fillers, mulliganed,
    then ``seven`` over fillers, one of its cards put on the bottom. Each deal
    holds the same 21 cards."""
    rest = [FILLER] * 14
    first = list(seven) + rest
    deals = iter([first, first, rest + list(seven)])
    return run(deck_id, first, lambda cards: cards.__setitem__(slice(None), next(deals)))


def mana(stats, turns, key="mana_by_turn"):
    """A per-game figure (total mana, a colour) on turns 1 to ``turns``."""
    return [stats[key][t][0] for t in range(1, turns + 1)]


def count(stats, turns, key):
    """A counted figure (castable, tapped land drop) on turns 1 to ``turns``."""
    return [stats[key][t] for t in range(1, turns + 1)]


def mulligans(stats):
    """The mulligan the one game was kept on: 0 none, 1 free, 2 paid."""
    (attempt,) = stats["mulligan_attempts"]
    return attempt


FOREST = "Snow-Covered Forest"
PASSAGE = "Rogue's Passage"


class VerdantTideTests(unittest.TestCase):
    """Snow-Covered Forest "{T}: Add {G}."; Rogue's Passage "{T}: Add {C}.";
    Sol Ring {1} "{T}: Add {C}{C}."; Llanowar Elves, Elvish Mystic {G} "{T}:
    Add {G}."; Necklace of Girion {2}{G}, an artifact, "{T}: Add {G}.".

    Cultivate {2}{G} "Search your library for up to two basic land cards ...
    put one onto the battlefield tapped and the other into your hand";
    Skyshroud Claim {3}{G} "up to two Forest cards, put them onto the
    battlefield"; Llanowar Tribe {G}{G}{G} "{T}: Add {G}{G}{G}."; Circle of
    Dreams Druid {G}{G}{G} "{T}: Add {G} for each creature you control.";
    Marwyn, the Nurturer {2}{G}, legendary, power 1, "Add an amount of {G}
    equal to Marwyn's power."; Badgermole Cub {1}{G} "earthbend 1" (a land
    becomes a creature) and "Whenever you tap a creature for mana, add an
    additional {G}."; Delighted Halfling {G} "{T}: Add {C}." or "one mana of
    any color. Spend this mana only to cast a legendary spell"; Nature's
    Lore, Three Visits {1}{G} "Search your library for a Forest card, put that
    card onto the battlefield"; Priest of Titania {1}{G}, Elvish Archdruid
    {1}{G}{G}, {G} for each Elf: two {G} here (the module's stand-in).

    A creature makes mana from the turn after it is cast."""

    def game(self, *args, **kwargs):
        return game("verdant-tide", *args, **kwargs)

    def test_cultivate_puts_one_forest_onto_the_battlefield_tapped_and_one_into_the_hand(self):
        # T3: three Forests (3) pay Cultivate: one Forest enters tapped, the
        # other goes to the hand (the land drop is used). T4: the four and
        # the land drop, 5.
        stats = self.game([FOREST] * 3 + ["Cultivate"], library=[FOREST] * 2)
        self.assertEqual(mana(stats, 4), [1, 2, 3, 5])

    def test_cultivates_second_forest_is_the_land_drop_when_none_was_played(self):
        # T1: the Forest pays Sol Ring, {C}{C}: 2. T2: no land in the hand;
        # {G}{C}{C} (3) pay Cultivate: one Forest tapped, the other played
        # untapped: {G} 1 (2 with both untapped). T3: a Forest is drawn and
        # played: four Forests and Sol Ring, 6, {G} 4.
        stats = self.game([FOREST, "Sol Ring", "Cultivate"], [FILLER, FILLER, FOREST], [FOREST] * 2)
        self.assertEqual((mana(stats, 3), mana(stats, 3, "g_by_turn")), ([2, 3, 6], [1, 1, 4]))

    def test_cultivate_with_fewer_forests_left(self):
        # One left: it enters tapped, nothing for the hand: T4 4, T5 4. None
        # left: Cultivate is not cast, T4 and T5 3. With no land drop made,
        # the one Forest left still enters tapped: T2 {G}{C}{C} 3, T3 two
        # Forests and Sol Ring 4.
        self.assertEqual(
            (mana(self.game([FOREST] * 3 + ["Cultivate"], library=[FOREST]), 5),
             mana(self.game([FOREST] * 3 + ["Cultivate"]), 5),
             mana(self.game([FOREST, "Sol Ring", "Cultivate"], library=[FOREST]), 3)),
            ([1, 2, 3, 4, 4], [1, 2, 3, 3, 3], [2, 3, 4]))

    def test_the_forests_cultivate_finds_leave_the_library(self):
        # T3: Cultivate takes both Forests, one onto the battlefield and one
        # into the hand, which then holds two. T4: one of them is played, 5;
        # Skyshroud Claim, payable, has no Forest left to find and is not
        # cast. T5: the other is played, 6, and no more.
        stats = self.game([FOREST] * 4 + ["Cultivate", "Skyshroud Claim"], library=[FOREST] * 2)
        self.assertEqual(mana(stats, 7), [1, 2, 3, 5, 6, 6, 6])

    def test_skyshroud_claim_puts_up_to_two_untapped_forests_onto_the_battlefield(self):
        # T1: the Forest pays Sol Ring: 2. T2: Forest, Passage and Sol Ring,
        # 4, one of it {G}. With a Forest left they pay the Claim, and each
        # Forest found makes {G} at once: {G} 2 with two found, 1 with one.
        # With none left the Claim is not cast: {G} 1, the first Forest's. T3:
        # the two lands, Sol Ring and the Forests found.
        for left, green, third in ((2, 2, 6), (1, 1, 5), (0, 1, 4)):
            with self.subTest(forests_left=left):
                stats = self.game([FOREST, "Sol Ring", PASSAGE, "Skyshroud Claim"], library=[FOREST] * left)
                self.assertEqual((mana(stats, 3), stats["g_by_turn"][2]), ([2, 4, third], [green]))

    def test_llanowar_tribe_makes_three_from_the_turn_after(self):
        # T3: three Forests pay the Tribe. T4: 3 and {G}{G}{G}, 6; three of
        # it pay the Necklace. T5: 3, 3 and the Necklace's {G}, 7. (Mana from
        # the Tribe on T3 would have paid the Necklace then: 7 on T4.)
        stats = self.game([FOREST] * 3 + ["Llanowar Tribe", "Necklace of Girion"])
        self.assertEqual(mana(stats, 5), [1, 2, 3, 6, 7])

    def test_circle_of_dreams_druid_counts_the_mana_creatures_out(self):
        # T1: the Forest pays Llanowar Elves. T2: two Forests and the Elves
        # pay the Druid. T3: three Forests, the Elves and {G} for each of the
        # two creatures: 6.
        stats = self.game([FOREST] * 3 + ["Llanowar Elves", "Circle of Dreams Druid"])
        self.assertEqual(mana(stats, 3), [1, 3, 6])

    def test_marwyn_makes_one_from_the_turn_after(self):
        # Two mana creatures by T2 (T1 the Elves; T2 two Forests and the
        # Elves, 3, pay the Mystic). T3: three Forests and both, 5, pay
        # Marwyn; the 2 left do not pay the Necklace ({2}{G}). T4: 3, 2 and
        # Marwyn's one, 6. (Mana from Marwyn on T3 would have paid the
        # Necklace then: 7 on T4.)
        stats = self.game([FOREST] * 3 + ["Llanowar Elves", "Elvish Mystic", "Marwyn, the Nurturer",
                                          "Necklace of Girion"])
        self.assertEqual(mana(stats, 4), [1, 3, 5, 6])

    def test_badgermole_cub_adds_one_for_its_land_and_one_for_each_mana_creature_tapped(self):
        # T1: the Elves. T2: two Forests and the Elves (3) pay the Cub. T3:
        # two Forests, the Elves, one more for the Elves and one more for the
        # earthbent Forest: 5.
        stats = self.game([FOREST] * 2 + ["Llanowar Elves", "Badgermole Cub"])
        self.assertEqual(mana(stats, 3), [1, 3, 5])

    def test_badgermole_cub_beside_llanowar_tribe(self):
        # T2: the Cub. T3: three Forests and the earthbent one's extra {G},
        # 4, pay the Tribe. T4: those 4, the Tribe's 3 and one for tapping
        # it: 8.
        stats = self.game([FOREST] * 3 + ["Badgermole Cub", "Llanowar Tribe"])
        self.assertEqual(mana(stats, 4), [1, 2, 4, 8])

    def test_circle_of_dreams_druid_does_not_count_the_earthbent_land(self):
        # A floor: the card counts it. T3: 4 pay the Druid. T4: 4, {G} for
        # the Druid and the Cub, and one for tapping the Druid: 7 (8 on the
        # card).
        stats = self.game([FOREST] * 3 + ["Badgermole Cub", "Circle of Dreams Druid"])
        self.assertEqual(mana(stats, 4), [1, 2, 4, 7])

    def test_delighted_halfling_pays_no_green_for_a_nonlegendary_creature(self):
        # T1: the Halfling. T2 and T3: two Forests and the Halfling, 3, of
        # which two can be the {G}{G}{G}. T4: a third Forest, 4: the creature
        # is cast. T5: 4 and the Tribe's 3, or the Druid's 2 (itself and the
        # Halfling).
        for creature, fifth in (("Llanowar Tribe", 7), ("Circle of Dreams Druid", 6)):
            with self.subTest(creature=creature):
                stats = self.game([FOREST] * 2 + ["Delighted Halfling", creature], [FILLER] * 3 + [FOREST])
                self.assertEqual(mana(stats, 5), [1, 3, 3, 4, fifth])

    def test_delighted_halfling_pays_no_green_for_badgermole_cub(self):
        # T1: the Halfling. T2: Forest, Passage and the Halfling, 3; the
        # Forest pays the Elves just drawn, and the Passage's {C} and the
        # Halfling do not make the Cub's {G}. T3: 4 pay the Cub. T4: 4, one
        # for the earthbent land and one each for the Elves and the Halfling:
        # 7.
        stats = self.game([FOREST, PASSAGE, "Delighted Halfling", "Badgermole Cub"], [FILLER, "Llanowar Elves"])
        self.assertEqual(mana(stats, 4), [1, 3, 4, 7])

    def test_delighted_halfling_pays_no_green_for_a_land_search(self):
        # T1: the Forest pays Sol Ring. T2: Forest, Passage and Sol Ring, 4;
        # the Forest pays the Halfling. T3: 5; the Forest pays the Elves just
        # drawn, and {C}{C}{C} and the Halfling make no {G}. T4: 6, with the
        # Elves' or the Forest's {G}: the search is cast and two Forests come
        # (Cultivate's second is the land drop). T5: 8.
        for search in ("Cultivate", "Skyshroud Claim"):
            with self.subTest(search=search):
                stats = self.game([FOREST, PASSAGE, "Sol Ring", "Delighted Halfling", search],
                                  [FILLER, FILLER, "Llanowar Elves"], [FOREST] * 2)
                self.assertEqual(mana(stats, 5), [2, 4, 5, 6, 8])

    def test_delighted_halfling_pays_a_generic_cost(self):
        # T2: the Forest's {G}, the Passage's {C} and the Halfling's {C} pay
        # Cultivate ({2}{G}): a Forest tapped, one to the hand. T3: four
        # lands and the Halfling, 5.
        stats = self.game([FOREST, PASSAGE, "Delighted Halfling", "Cultivate"], library=[FOREST] * 2)
        self.assertEqual(mana(stats, 3), [1, 3, 5])

    def test_delighted_halfling_pays_for_marwyn(self):
        # T2: Forest, Passage and the Halfling pay {2}{G}. T3: 3 and
        # Marwyn's one.
        stats = self.game([FOREST, PASSAGE, "Delighted Halfling", "Marwyn, the Nurturer"])
        self.assertEqual(mana(stats, 4), [1, 3, 4, 4])

    def test_delighted_halfling_pays_marwyns_green(self):
        # T1: the Forest pays Sol Ring: 2. T2: Forest, Passage and Sol Ring,
        # 4; the Forest pays the Halfling. T3: 5; the Forest pays the Elves
        # just drawn, and {C}{C}{C} and the Halfling's {G} (Marwyn is
        # legendary) pay {2}{G}. T4: the two lands, Sol Ring's 2, the
        # Halfling, the Elves and Marwyn's one, 7 (6 had she waited for the
        # Forest's {G}).
        stats = self.game([FOREST, PASSAGE, "Sol Ring", "Delighted Halfling", "Marwyn, the Nurturer"],
                          [FILLER, FILLER, "Llanowar Elves"])
        self.assertEqual(mana(stats, 4), [2, 4, 5, 7])

    def test_the_halflings_mana_once_spent_withholds_nothing(self):
        # T3: Nature's Lore ({1}{G}) is drawn. Three Forests and the
        # Halfling, 4: the Halfling's {C} and one Forest pay the Lore; the
        # Forest found and the other two make the Tribe's {G}{G}{G}. T4: four
        # Forests, the Halfling and the Tribe's 3: 8.
        stats = self.game([FOREST] * 3 + ["Delighted Halfling", "Llanowar Tribe"],
                          [FILLER, FILLER, "Nature's Lore"], [FOREST])
        self.assertEqual(mana(stats, 4), [1, 3, 4, 8])

    def test_delighted_halfling_pays_no_green_for_a_two_mana_card(self):
        # T1: the Halfling. T2: Forest, Passage and the Halfling, 3; the
        # Forest pays the Elves just drawn, and the Passage's {C} and the
        # Halfling do not make the card's {G}. T3: 4, of them the Forest's and
        # the Elves' {G}: cast. T4: 4 and the Forest found, 5, or the Priest's
        # two, 6. (Cast on T2, T3 would have had that mana.)
        for card, fourth in (("Nature's Lore", 5), ("Three Visits", 5), ("Priest of Titania", 6)):
            with self.subTest(card=card):
                stats = self.game([FOREST, PASSAGE, "Delighted Halfling", card], [FILLER, "Llanowar Elves"], [FOREST])
                self.assertEqual(mana(stats, 4), [1, 3, 4, fourth])

    def test_delighted_halfling_pays_no_green_for_elvish_archdruid(self):
        # T1: the Halfling. T2 and T3: Forest, Passage and the Halfling, 3,
        # one {G} short of {1}{G}{G}. T4: a second Forest, 4: cast. T5: 4 and
        # the Archdruid's two, 6.
        stats = self.game([FOREST, PASSAGE, "Delighted Halfling", "Elvish Archdruid"], [FILLER] * 3 + [FOREST])
        self.assertEqual(mana(stats, 5), [1, 3, 3, 4, 6])

    def test_delighted_halfling_pays_elvish_archdruids_generic(self):
        # T2: two Forests pay {G}{G} and the Halfling's {C} pays {1}. T3: 3
        # and the Archdruid's two, 5.
        stats = self.game([FOREST] * 2 + ["Delighted Halfling", "Elvish Archdruid"])
        self.assertEqual(mana(stats, 3), [1, 3, 5])

    def test_delighted_halfling_pays_the_necklaces_green(self):
        # Necklace of Girion is a legendary artifact ({2}{G}). T1: the Forest
        # pays Sol Ring: 2. T2: Forest, Passage and Sol Ring, 4; the Forest
        # pays the Halfling. T3: 5; the Forest pays the Elves just drawn, and
        # two {C} and the Halfling's {G} pay the Necklace. T4: the two lands,
        # Sol Ring's 2, the Halfling, the Elves and the Necklace, 7 (6 had it
        # waited for the Forest's {G}).
        stats = self.game([FOREST, PASSAGE, "Sol Ring", "Delighted Halfling", "Necklace of Girion"],
                          [FILLER, FILLER, "Llanowar Elves"])
        self.assertEqual(mana(stats, 4), [2, 4, 5, 7])

    def test_a_forest_and_the_halfling_do_not_make_a_double_green_spell_castable(self):
        # T1: the Halfling. Leaf-Crowned Visionary {G}{G}, not legendary. T2 and
        # T3: the
        # Forest's {G} and the Halfling's {C}. T4: a second Forest.
        stats = self.game([FOREST, "Delighted Halfling", "Leaf-Crowned Visionary"], [FILLER] * 3 + [FOREST])
        self.assertEqual(count(stats, 4, "castable_spell_by_turn"), [1, 0, 0, 1])

    def test_the_halflings_green_makes_only_a_legendary_spell_castable(self):
        # T1: the Forest pays Sol Ring. T2: Forest, Passage and Sol Ring, one
        # {G}; the Forest pays the Halfling. T3: {G}{C}{C}{C} and the Halfling:
        # its {G} is the second of a legendary spell's; for another spell it is
        # {C}. T4: a second Forest makes {G}{G} for either. (T1 and T2 pay for
        # the Ring and the Halfling, spells themselves.)
        for spell, third in (
                ("Radagast of Rhosgobel", 1),    # legendary creature, {2}{G}{G}
                ("Dwynen, Gilt-Leaf Daen", 1),   # legendary creature, {2}{G}{G}
                ("Timeless Witness", 0),         # creature, {2}{G}{G}
                ("Vivien Reid", 1)):             # legendary planeswalker, {3}{G}{G}
            with self.subTest(spell=spell):
                stats = self.game([FOREST, PASSAGE, "Sol Ring", "Delighted Halfling", spell],
                                  [FILLER] * 3 + [FOREST])
                self.assertEqual(count(stats, 4, "castable_spell_by_turn"), [1, 1, third, 1])

    def test_the_halflings_green_casts_eladamri_and_counts_as_green(self):
        # Eladamri, Korvecdal {1}{G}{G}, legendary. T1: the Halfling, which
        # makes nothing that turn. T2: Forest, Passage and the Halfling pay
        # him: 3 mana, two of it {G} (the figure counts the Halfling's).
        stats = self.game([FOREST, PASSAGE, "Delighted Halfling"])
        self.assertEqual((mana(stats, 2), mana(stats, 2, "g_by_turn"), count(stats, 2, "commander_by_turn")),
                         ([1, 3], [1, 2], [0, 1]))

    def test_the_halflings_mana_pays_a_castable_spells_generic(self):
        # T1: the Halfling. Timeless Witness {2}{G}{G}, not legendary. T3: two
        # Forests' {G}{G}, the Passage's {C} and the Halfling's {C}.
        stats = self.game([FOREST] * 2 + [PASSAGE, "Delighted Halfling", "Timeless Witness"])
        self.assertEqual(count(stats, 3, "castable_spell_by_turn"), [1, 0, 1])

    def test_the_halflings_mana_once_spent_withholds_no_spell(self):
        # T1: the Forest pays Sol Ring. T2: the Forest pays the Halfling. T3:
        # {G}{C}{C} and the Halfling's {C} pay Skyshroud Claim ({3}{G}); the
        # two Forests found make {G}{G}, Leaf-Crowned Visionary's cost.
        self.assertTrue(left_pays(module("verdant-tide"), "Leaf-Crowned Visionary", 3,
                                  [FOREST, "Sol Ring", "Delighted Halfling", "Skyshroud Claim"], library=[FOREST] * 2))

    NEW_CREATURES = ("Badgermole Cub", "Llanowar Tribe", "Circle of Dreams Druid", "Marwyn, the Nurturer")

    def test_no_mulligan_counts_a_new_mana_creature(self):
        # Three Forests cast each of them. The third hand gives up the card of
        # the highest mana value that is no source: the creature, not a filler
        # (mana value 0). 1, 2, 3 and no fourth land: 3 (4 or more with it).
        for creature in self.NEW_CREATURES:
            with self.subTest(creature=creature):
                stats = paid_mulligan("verdant-tide", [FOREST] * 3 + [creature] + [FILLER] * 3)
                self.assertEqual((mulligans(stats), mana(stats, 4)), (2, [1, 2, 3, 3]))


class HiddenLegionTests(unittest.TestCase):
    """The Ur-Dragon's eminence: "other Dragon spells you cast cost {1} less";
    a changeling "is every creature type". Firdoch Core {3}, an artifact with
    changeling, "{T}: Add one mana of any color."; Manaweft Sliver {1}{G}
    "Sliver creatures you control have '{T}: Add one mana of any color.'";
    Realmwalker {2}{G}, a creature with changeling; Priest of Titania {1}{G}
    "{T}: Add {G} for each Elf on the battlefield."."""

    def game(self, *args, **kwargs):
        return game("hidden-legion", *args, **kwargs)

    def test_firdoch_core_makes_any_colour_from_the_turn_it_is_cast(self):
        # T2: Forest and Island pay the Core at {2}; its mana, 1, is {W}, {B}
        # or {R} at once. T3: 3.
        stats = self.game(["Forest", "Island", "Firdoch Core"])
        self.assertEqual((mana(stats, 3), [mana(stats, 2, f"{c}_by_turn") for c in "wbr"]),
                         ([1, 2, 3], [[0, 1]] * 3))

    def test_manaweft_sliver_makes_any_colour_from_the_turn_after(self):
        # T2: the Sliver. T3: two Forests and one mana of any colour.
        stats = self.game(["Forest"] * 2 + ["Manaweft Sliver"])
        self.assertEqual((mana(stats, 3), mana(stats, 3, "w_by_turn")), ([1, 2, 3], [0, 0, 1]))

    def test_manaweft_sliver_gives_no_other_sliver_its_mana(self):
        # A floor (owner decision): the card gives Realmwalker the ability
        # too. T3: three Forests and the Sliver, 4, pay Realmwalker. T4: 4 (5
        # on the cards).
        stats = self.game(["Forest"] * 3 + ["Manaweft Sliver", "Realmwalker"])
        self.assertEqual(mana(stats, 4), [1, 2, 4, 4])

    def test_manaweft_sliver_is_cast_before_priest_of_titania(self):
        # The mana creatures go by mana value, then name. T2: two Forests pay
        # one of the two, the Sliver. T3: 3, {W} among it.
        stats = self.game(["Forest"] * 2 + ["Manaweft Sliver", "Priest of Titania"])
        self.assertEqual((mana(stats, 3), mana(stats, 3, "w_by_turn")), ([1, 2, 3], [0, 0, 1]))

    def test_a_mulligan_counts_manaweft_sliver_where_the_hand_can_cast_it(self):
        # {1}{G}. Two Forests cast it: a filler goes to the bottom, not the
        # Sliver. T3 (no land): two Forests and its mana. One Forest does not:
        # mulliganed each time, and it goes: a Forest drawn on T1 makes 2 on
        # T2 and on T3.
        cast = paid_mulligan("hidden-legion", ["Forest"] * 2 + ["Manaweft Sliver"] + [FILLER] * 4)
        stays = self.game(["Forest", "Manaweft Sliver"], ["Forest"])
        self.assertEqual([(mulligans(stats), mana(stats, 3)) for stats in (cast, stays)],
                         [(2, [1, 2, 3]), (2, [1, 2, 2])])


class WitherbloomTests(unittest.TestCase):
    """Three Visits {1}{G} "Search your library for a Forest card, put it onto
    the battlefield"; Overgrown Tomb, a Swamp Forest, "you may pay 2 life. If
    you don't, it enters tapped" (paid; life is not tracked); Underground
    Mortuary, a Swamp Forest, "This land enters tapped."; Hissing Quagmire
    "enters tapped", {B} or {G}; High Market {C}; Verdant Catacombs "Search
    your library for a Swamp or Forest card". Badgermole Cub {1}{G} as in
    verdant-tide; Bloom Tender {1}{G}, green, "For each color among permanents
    you control, add one mana of that color."; Enduring Vitality {1}{G}{G}
    "Creatures you control have '{T}: Add one mana of any color.'". Llanowar
    Elves {G} "{T}: Add {G}.". Witherbloom, the Balancer {6}{B}{G}, affinity
    for creatures: the module counts its first mana creatures and a declared
    number of others, one on turn 4 and two from turn 5 on."""

    def game(self, *args, **kwargs):
        return game("witherbloom-the-balancer", *args, **kwargs)

    def test_three_visits_puts_an_untapped_forest_onto_the_battlefield(self):
        # T1: the Forest pays the Elves. T2: two Forests and the Elves, 3, pay
        # Three Visits; the 1 left and the Forest found pay Bloom Tender
        # ({1}{G}). T3: three Forests, the Elves and the Tender's {G}, 5 (4
        # with the Forest found tapped: no Tender on T2).
        stats = self.game(["Forest"] * 2 + ["Llanowar Elves", "Three Visits", "Bloom Tender"], library=["Forest"])
        self.assertEqual(mana(stats, 3), [1, 3, 5])

    def test_three_visits_finds_overgrown_tomb_first(self):
        # T1: the Forest pays the Elves. T2: the Quagmire enters tapped (the
        # land drop); Forest and Elves, 2, pay Three Visits; the Tomb is
        # untapped: 1, {B} or {G}. T3: three lands and the Elves, 4, {B} 2.
        # The tapped land drop counts, the found land does not.
        stats = self.game(["Forest", "Llanowar Elves", "Three Visits", "Hissing Quagmire"],
                          library=["Forest", "Overgrown Tomb"])
        self.assertEqual((mana(stats, 3), mana(stats, 3, "b_by_turn"), count(stats, 2, "tapped_land_turns")),
                         ([1, 2, 4], [0, 1, 2], [0, 1]))

    def test_three_visits_finds_a_forest_before_underground_mortuary(self):
        # T2: Forest, High Market and the Elves, 3. T3: with the found land,
        # 4. The Mortuary makes {B} from T3; the Forest none. The found land
        # is no land drop: no tapped land drop is counted.
        for library, black in ((["Underground Mortuary"], [0, 0, 1]),
                               (["Underground Mortuary", "Forest"], [0, 0, 0])):
            with self.subTest(library=library):
                stats = self.game(["Forest", "Llanowar Elves", "Three Visits", "High Market"], library=library)
                self.assertEqual(
                    (mana(stats, 3), mana(stats, 3, "b_by_turn"), count(stats, 2, "tapped_land_turns")),
                    ([1, 3, 4], black, [0, 0]))

    def test_three_visits_with_no_forest_left_is_not_cast(self):
        # T2: the two Forests pay Bloom Tender instead. T3: 3.
        stats = self.game(["Forest"] * 2 + ["Three Visits", "Bloom Tender"])
        self.assertEqual(mana(stats, 3), [1, 2, 3])

    def test_the_land_three_visits_finds_leaves_the_library(self):
        # T2: Three Visits takes the library's one Overgrown Tomb. T3:
        # Verdant Catacombs is drawn and finds nothing: Forest, High Market,
        # the Tomb and the Elves, 4.
        stats = self.game(["Forest", "Llanowar Elves", "Three Visits", "High Market"],
                          [FILLER, FILLER, "Verdant Catacombs"], ["Overgrown Tomb"])
        self.assertEqual(mana(stats, 3), [1, 3, 4])

    def test_badgermole_cub(self):
        # As in verdant-tide: T3 two Forests, the Elves, and one more each for
        # the Elves and the earthbent Forest: 5.
        stats = self.game(["Forest"] * 2 + ["Llanowar Elves", "Badgermole Cub"])
        self.assertEqual(mana(stats, 3), [1, 3, 5])

    def test_bloom_tender_makes_green_from_the_turn_after(self):
        # T2: cast. T3: the two lands and {G}. A Swamp has no colour: beside
        # one, {B} stays the Swamp's own.
        beside_forest = self.game(["Forest"] * 2 + ["Bloom Tender"])
        beside_swamp = self.game(["Forest", "Swamp", "Bloom Tender"])
        self.assertEqual(
            [(mana(s, 3), mana(s, 3, "g_by_turn")[2], mana(s, 3, "b_by_turn")[2])
             for s in (beside_forest, beside_swamp)],
            [([1, 2, 3], 3, 0), ([1, 2, 3], 2, 1)])

    def test_enduring_vitality_makes_one_of_either_colour_from_the_turn_after(self):
        # T3: three Forests pay {1}{G}{G}. T4: 4, one of it {B} or {G}.
        stats = self.game(["Forest"] * 3 + ["Enduring Vitality"])
        self.assertEqual((mana(stats, 4), mana(stats, 4, "b_by_turn")), ([1, 2, 3, 4], [0, 0, 0, 1]))

    def test_enduring_vitality_needs_two_green(self):
        stats = self.game(["Forest", "Swamp", "Swamp", "Enduring Vitality"])
        self.assertEqual(mana(stats, 4), [1, 2, 3, 3])

    def test_badgermole_cub_beside_enduring_vitality(self):
        # T3: three Forests and the earthbent one's extra {G}, 4, pay the
        # Vitality. T4: 4, its own 1 and one for tapping it: 6.
        stats = self.game(["Forest"] * 3 + ["Badgermole Cub", "Enduring Vitality"])
        self.assertEqual(mana(stats, 4), [1, 2, 4, 6])

    def test_a_new_mana_creature_is_not_counted_again_for_affinity(self):
        # T3: the Vitality. T4: four lands and its mana, 5, and {5}{B}{G}.
        # T5, two others assumed: {4}{B}{G}, one short. T6: a fifth land, 6,
        # pays it. (The Vitality counted beside the two: {3}{B}{G} on T5.)
        stats = self.game(["Forest"] * 3 + ["Swamp", "Enduring Vitality"], [FILLER] * 5 + ["Swamp"])
        self.assertEqual((mana(stats, 6), count(stats, 6, "commander_by_turn")),
                         ([1, 2, 3, 5, 5, 6], [0, 0, 0, 0, 0, 1]))

    NEW_CREATURES = ("Badgermole Cub", "Bloom Tender", "Enduring Vitality")

    def test_no_mulligan_counts_a_new_mana_creature(self):
        # Three Forests cast each of them. The third hand gives up the
        # creature, not a filler (mana value 0): 1, 2, 3 and no fourth land: 3
        # (4 or more with it).
        for creature in self.NEW_CREATURES:
            with self.subTest(creature=creature):
                stats = paid_mulligan("witherbloom-the-balancer", ["Forest"] * 3 + [creature] + [FILLER] * 3)
                self.assertEqual((mulligans(stats), mana(stats, 4)), (2, [1, 2, 3, 3]))


MAP = "Archaeomancer's Map"
MONUMENT = "Forsaken Monument"


class PlainsSearchTests(unittest.TestCase):
    """the-white-forge and anvil-chorus. Plains {W}; Buried Ruin, War Room
    {C}; Sol Ring {1} {C}{C}. Archaeomancer's Map {2}{W} "search your library
    for up to two basic Plains cards ... put them into your hand"; Solemn
    Simulacrum {4} "search your library for a basic land card, put that card
    onto the battlefield tapped"."""

    DECKS = ("the-white-forge", "anvil-chorus")

    def check(self, want, figures, seven, draws=(), library=()):
        for deck_id in self.DECKS:
            with self.subTest(deck=deck_id):
                self.assertEqual(figures(game(deck_id, seven, draws, library)), want)

    def test_solemn_simulacrum_finds_one_tapped_plains(self):
        # T4: four Plains, 4. With a Plains left in the library they pay
        # Solemn, which finds it: T5 5. With none left Solemn is not cast: T5
        # 4.
        for left, fifth in ((1, 5), (0, 4)):
            self.check([1, 2, 3, 4, fifth], lambda s: mana(s, 5),
                       ["Plains"] * 4 + ["Solemn Simulacrum"], library=["Plains"] * left)

    def test_solemns_plains_is_no_land_drop(self):
        # T1: the Plains pays Sol Ring: 2. T2: a Plains is the land drop, 4
        # pay Solemn, whose Plains enters tapped: no tapped land drop. T3:
        # three Plains and Sol Ring, 5.
        self.check(([2, 4, 5], [0, 0]), lambda s: (mana(s, 3), count(s, 2, "tapped_land_turns")),
                   ["Plains", "Sol Ring", "Solemn Simulacrum"], [FILLER, "Plains"], ["Plains"])

    def test_solemns_plains_makes_no_white_the_turn_it_enters(self):
        # T4: four {C} lands pay Solemn; the Plains is tapped: no {W}. T5: its
        # {W}, 5 in all.
        for deck_id, land in (("the-white-forge", "Buried Ruin"), ("anvil-chorus", "War Room")):
            with self.subTest(deck=deck_id):
                stats = game(deck_id, [land] * 4 + ["Solemn Simulacrum"], library=["Plains"])
                self.assertEqual((mana(stats, 5), mana(stats, 5, "w_by_turn")), ([1, 2, 3, 4, 5], [0, 0, 0, 0, 1]))

    def test_archaeomancers_map_puts_up_to_two_plains_into_the_hand(self):
        # T3: three Plains, 3. With a Plains left in the library they pay the
        # Map: a land drop on T4 and T5 with two found, on T4 with one. With
        # none left the Map is not cast: no land drop, 3.
        for left, later in ((2, [4, 5, 5]), (1, [4, 4, 4]), (0, [3, 3, 3])):
            self.check([1, 2, 3] + later, lambda s: mana(s, 6), ["Plains"] * 3 + [MAP], library=["Plains"] * left)

    def test_a_plains_the_map_finds_is_the_land_drop_when_none_was_played(self):
        # T1: 2. T2: Plains and Sol Ring, 3, pay the Map; one Plains is
        # played. T3: the other: three Plains and Sol Ring, 5.
        self.check([2, 3, 5], lambda s: mana(s, 3), ["Plains", "Sol Ring", MAP], library=["Plains"] * 2)

    def test_the_plains_found_leave_the_library(self):
        # T3: the Map takes both Plains. T4: the first of them, 4; Solemn,
        # payable, has no Plains left to find and is not cast. T5: the second
        # Plains, 5, and no more.
        self.check([1, 2, 3, 4, 5, 5, 5], lambda s: mana(s, 7),
                   ["Plains"] * 3 + [MAP, "Solemn Simulacrum"], library=["Plains"] * 2)


class ForsakenMonumentInTheWhiteForgeTests(unittest.TestCase):
    """Forsaken Monument {5} "Whenever you tap a permanent for {C}, add an
    additional {C}."; Lotus Field "enters tapped. When this land enters,
    sacrifice two lands. {T}: Add three mana of any one color."; Buried Ruin,
    Darksteel Citadel {C}; Plains {W}; Sol Ring {1} "{T}: Add {C}{C}."."""

    def game(self, *args, **kwargs):
        return game("the-white-forge", *args, **kwargs)

    def test_each_colourless_land_makes_one_more_from_the_turn_after(self):
        # T5: five Ruins pay the Monument. T6: five Ruins, 10.
        stats = self.game(["Buried Ruin"] * 5 + [MONUMENT])
        self.assertEqual(mana(stats, 6), [1, 2, 3, 4, 5, 10])

    def test_a_rock_makes_one_more_for_its_one_tap_and_plains_none(self):
        # T3: three Plains and Sol Ring, 5, pay the Monument. T4: three
        # Plains and Sol Ring's {C}{C} and one more: 6.
        stats = self.game(["Plains", "Sol Ring", MONUMENT], [FILLER, "Plains", "Plains"])
        self.assertEqual(mana(stats, 4), [2, 4, 5, 6])

    def test_a_rock_cast_after_it_makes_one_more_at_once(self):
        # T6: five Plains; one pays Sol Ring: 4 and 3, 7.
        stats = self.game(["Plains"] * 5 + [MONUMENT], [FILLER] * 5 + ["Sol Ring"])
        self.assertEqual(mana(stats, 6), [1, 2, 3, 4, 5, 7])

    def test_the_lands_lotus_field_sacrifices_make_one_more(self):
        # T5: the Monument. T6: Lotus Field enters tapped; the two {C} lands
        # are tapped for {C}{C} each and sacrificed: with three Plains, 7. T7:
        # three Plains and the Field's 3, 6.
        stats = self.game(["Plains"] * 3 + ["Buried Ruin", "Darksteel Citadel", MONUMENT],
                          [FILLER] * 5 + ["Lotus Field"])
        self.assertEqual(mana(stats, 7), [1, 2, 3, 4, 5, 7, 6])


class StoicFarmerTests(unittest.TestCase):
    """anvil-chorus. Stoic Farmer {3}{W} "search your library for a basic
    Plains card and reveal it. If an opponent controls more lands than you,
    put it onto the battlefield tapped. Otherwise, put it into your hand."
    The Plains goes to the hand and is not played the turn Farmer is cast (a
    floor in both modes)."""

    def game(self, *args, **kwargs):
        return game("anvil-chorus", *args, **kwargs)

    def test_one_plains_into_the_hand(self):
        # T4: four Plains pay Farmer. T5: the one Plains found, 5, though a
        # second is left; 4 with none left.
        for left, fifth in ((2, 5), (0, 4)):
            with self.subTest(plains_left=left):
                stats = self.game(["Plains"] * 4 + ["Stoic Farmer"], library=["Plains"] * left)
                self.assertEqual(mana(stats, 6), [1, 2, 3, 4, fifth, fifth])

    def test_its_plains_is_not_played_that_turn(self):
        # T3: no land in the hand; two Plains and Sol Ring, 4, pay Farmer.
        # T4: a second Plains is drawn: one is played, 5. T5: the other, 6.
        # (Played on T3, it would make 6 on T4.)
        stats = self.game(["Plains", "Plains", "Sol Ring"], [FILLER, FILLER, "Stoic Farmer", "Plains"], ["Plains"])
        self.assertEqual(mana(stats, 5), [2, 4, 4, 5, 6])


FELL = "Fell the Profane"
MALAKIR = "Malakir Rebirth"
VALAKUT = "Valakut Awakening // Valakut Stoneforge"


class SpellLandCardTests(unittest.TestCase):
    """hoard-and-bleed and zada-hedron-grinder. Fell the Profane {2}{B}{B} //
    Fell Mire "you may pay 3 life. If you don't, it enters tapped. {T}: Add
    {B}." (paid; life is not tracked); Malakir Rebirth {B} // Malakir Mire
    "This land enters tapped. {T}: Add {B}."; Valakut Awakening {2}{R} //
    Valakut Stoneforge "This land enters tapped. {T}: Add {R}."; Bojuka Bog,
    Spinerock Knoll "This land enters tapped.". Each is played as a land after
    a real land that brings as many new colours and enters as it does (owner
    decision 2026-12-30), and is castable as a spell while it is in the
    hand."""

    def hoard(self, *args, **kwargs):
        return game("hoard-and-bleed", *args, **kwargs)

    def zada(self, *args, **kwargs):
        return game("zada-hedron-grinder", *args, **kwargs)

    def test_each_keeps_a_hand_as_a_land(self):
        # One basic and the card: two mana sources, the first hand is kept.
        self.assertEqual([mulligans(s) for s in (self.hoard(["Swamp", FELL]), self.hoard(["Swamp", MALAKIR]),
                                                 self.zada(["Mountain", VALAKUT]))], [0, 0, 0])

    def test_fell_mire_enters_untapped(self):
        self.assertEqual(mana(self.hoard(["Swamp", FELL]), 2), [1, 2])

    def test_malakir_mire_waits_for_the_swamps_and_enters_tapped(self):
        # T1, T2: the Swamps, untapped. T3: the Mire, tapped. T4: 3.
        stats = self.hoard(["Swamp"] * 2 + [MALAKIR])
        self.assertEqual((mana(stats, 4), count(stats, 2, "tapped_land_turns")), ([1, 2, 2, 3], [0, 0]))

    def test_fell_is_played_before_malakir(self):
        # T3: Fell Mire, 3. T4: Malakir Mire, tapped, 3. T5: 4.
        self.assertEqual(mana(self.hoard(["Swamp"] * 2 + [FELL, MALAKIR]), 5), [1, 2, 3, 3, 4])

    def test_fell_is_played_before_a_tapped_land(self):
        # T2: Fell Mire: 2. T3: Bojuka Bog, tapped: 2.
        self.assertEqual(mana(self.hoard(["Swamp", "Bojuka Bog", FELL]), 3), [1, 2, 2])

    def test_each_is_castable_until_it_is_played(self):
        # Malakir {B}: payable on T1, the Mire on T2. Fell {2}{B}{B}: payable
        # on T4, the Mire on T5. Awakening {2}{R}: payable on T3, the
        # Stoneforge on T4 (tapped: 3), 4 on T5.
        malakir = self.hoard(["Swamp", MALAKIR])
        fell = self.hoard(["Swamp"] * 4 + [FELL])
        valakut = self.zada(["Mountain"] * 3 + [VALAKUT])
        self.assertEqual([(count(s, n, "castable_spell_by_turn"), mana(s, n))
                          for s, n in ((malakir, 3), (fell, 5), (valakut, 5))],
                         [([1, 0, 0], [1, 1, 2]), ([0, 0, 0, 1, 0], [1, 2, 3, 4, 5]),
                          ([0, 0, 1, 0, 0], [1, 2, 3, 3, 4])])

    def test_valakut_stoneforge_enters_tapped(self):
        # T2: the Stoneforge, tapped: 1. T3: 2.
        self.assertEqual(mana(self.zada(["Mountain", VALAKUT]), 3), [1, 1, 2])

    def test_a_land_heavy_paid_mulligan_keeps_the_spell_land_card(self):
        # Seven lands on the paid mulligan: one goes to the bottom, the tapped
        # land. The spell stays in the hand until T6, after the five basic
        # lands, and is castable: Malakir from T1, Fell from T4, Awakening from
        # T3.
        cases = (("hoard-and-bleed", ["Swamp"] * 5 + ["Bojuka Bog", MALAKIR], [1, 1, 1, 1, 1, 0]),
                 ("hoard-and-bleed", ["Swamp"] * 5 + ["Bojuka Bog", FELL], [0, 0, 0, 1, 1, 0]),
                 ("zada-hedron-grinder", ["Mountain"] * 5 + ["Spinerock Knoll", VALAKUT], [0, 0, 1, 1, 1, 0]))
        for deck_id, seven, castable in cases:
            with self.subTest(deck=deck_id, card=seven[-1]):
                stats = paid_mulligan(deck_id, seven)
                self.assertEqual((mulligans(stats), count(stats, 6, "castable_spell_by_turn")), (2, castable))

    def test_a_land_heavy_paid_mulligan_bottoms_a_basic_land_before_either(self):
        # A Swamp goes. Four Swamps, then Fell Mire on T5 and Malakir Mire,
        # tapped, on T6. Malakir is castable until then.
        stats = paid_mulligan("hoard-and-bleed", ["Swamp"] * 5 + [FELL, MALAKIR])
        self.assertEqual((count(stats, 6, "castable_spell_by_turn"), mana(stats, 6)),
                         ([1, 1, 1, 1, 1, 0], [1, 2, 3, 4, 5, 5]))


KAMI = "Kami of Whispered Hopes"


class KamiOfWhisperedHopesTests(unittest.TestCase):
    """exponential-growth. Kami of Whispered Hopes {2}{G}, power 1, "{T}: Add
    X mana of any one color, where X is this creature's power."."""

    def test_one_mana_of_either_colour_from_the_turn_after(self):
        # T3: three Forests pay it. T4: 4, one of it {U} or {G}.
        stats = game("exponential-growth", ["Forest"] * 3 + [KAMI])
        self.assertEqual((mana(stats, 4), mana(stats, 4, "u_by_turn")), ([1, 2, 3, 4], [0, 0, 0, 1]))

    def test_it_costs_three(self):
        # T1: one Forest and Sol Ring: {C}{C}. T2: {G}{C}{C} pay it. T3: 4.
        stats = game("exponential-growth", ["Forest", "Sol Ring", KAMI])
        self.assertEqual(mana(stats, 3), [2, 3, 4])

    def test_no_mulligan_counts_it(self):
        # Three Forests cast it. The third hand gives it up, not a filler (mana
        # value 0): 1, 2, 3 and no fourth land: 3 (4 on T4 with it).
        stats = paid_mulligan("exponential-growth", ["Forest"] * 3 + [KAMI] + [FILLER] * 3)
        self.assertEqual((mulligans(stats), mana(stats, 4)), (2, [1, 2, 3, 3]))


AMBER = "Mox Amber"


class MoxAmberTests(unittest.TestCase):
    """chain-ignition. Mox Amber {0} "{T}: Add one mana of any color among
    legendary creatures and planeswalkers you control."; Vivi Ornitier
    {1}{U}{R}, legendary, blue and red, power 0; Arcane Signet {2}, one mana
    of the commander's colours. Vivi is cast after the turn's rocks."""

    def game(self, *args, **kwargs):
        return game("chain-ignition", *args, **kwargs)

    def test_it_makes_mana_once_vivi_is_out(self):
        # T3: Island, Mountain, Island pay Vivi. T4: 4. (The Mox's mana on T3
        # is below that turn's 3: tests/test_mana_simulation_chain_ignition.py
        # reads it.)
        stats = self.game(["Island", "Mountain", "Island", AMBER])
        self.assertEqual(mana(stats, 4), [1, 2, 3, 4])

    def test_it_makes_none_with_no_legendary_creature_out(self):
        # Three Islands never pay Vivi's {R}.
        self.assertEqual(mana(self.game(["Island"] * 3 + [AMBER]), 4), [1, 2, 3, 3])

    def test_it_makes_blue_or_red_when_drawn_after_vivi(self):
        # T3: Vivi. T4: the Mox: two Islands, a Mountain and one {U} or {R}:
        # 4, {U} 3, {R} 2.
        stats = self.game(["Island", "Mountain", "Island"], [FILLER] * 3 + [AMBER])
        self.assertEqual((mana(stats, 4), mana(stats, 4, "u_by_turn")[3], mana(stats, 4, "r_by_turn")[3]),
                         ([1, 2, 3, 4], 3, 2))

    def test_vivi_is_paid_from_what_the_rocks_leave(self):
        # T2: Island and Mountain pay the Signet. T3: 4 pay Vivi. T4: three
        # lands, the Signet and the Mox: 5.
        stats = self.game(["Island", "Mountain", "Island", "Arcane Signet", AMBER])
        self.assertEqual((mana(stats, 5), count(stats, 4, "commander_by_turn")), ([1, 2, 4, 5, 5], [0, 0, 1, 1]))

    def test_vivi_castable_the_turn_a_rock_is_cast_instead_comes_a_turn_later(self):
        # T3: three lands could pay Vivi (the published figure), but pay the
        # Signet just drawn: 2 left. T4: 4 pay Vivi. T5: 5 with the Mox.
        stats = self.game(["Island", "Mountain", "Island", AMBER], [FILLER, FILLER, "Arcane Signet"])
        self.assertEqual((mana(stats, 5), count(stats, 4, "commander_by_turn")), ([1, 2, 3, 4, 5], [0, 0, 1, 1]))

    def test_it_keeps_no_hand(self):
        self.assertEqual(mulligans(self.game(["Island", AMBER])), 2)


UGIN = "Ugin, Eye of the Storms"


class UginTests(unittest.TestCase):
    """titan-convergence. Ugin, Eye of the Storms {7} "0: Add {C}{C}{C}.", once
    a turn, on the turn he is cast too; Eldrazi Temple "{T}: Add {C}." or
    "{C}{C}. Spend this mana only to cast colorless Eldrazi spells"; Forsaken
    Monument {5} "Whenever you tap a permanent for {C}, add an additional
    {C}." (a loyalty ability taps nothing); Hedron Archive {4} {C}{C};
    Wayfarer's Bauble {1}, cracked for {2}, its Wastes entering tapped; Wastes {C}."""

    def game(self, *args, **kwargs):
        return game("titan-convergence", *args, **kwargs)

    def test_he_makes_three_each_turn_once_cast(self):
        # T7: seven Wastes pay him. T8 and T9: 7 and 3.
        stats = self.game(["Wastes"] * 5 + [UGIN], ["Wastes"] * 2)
        self.assertEqual(mana(stats, 9), [1, 2, 3, 4, 5, 6, 7, 10, 10])

    def test_he_is_not_cast_with_six(self):
        self.assertEqual(mana(self.game(["Wastes"] * 5 + [UGIN], ["Wastes"]), 8), [1, 2, 3, 4, 5, 6, 6, 6])

    def test_his_mana_counts_the_turn_he_is_cast(self):
        # T7: seven Wastes pay him; his {C}{C}{C} pays {1} for the Bauble just
        # drawn and {2} to crack it for a tapped Wastes. T8 and T9: 11.
        stats = self.game(["Wastes"] * 5 + [UGIN], ["Wastes"] * 2 + [FILLER] * 4 + ["Wayfarer's Bauble"], ["Wastes"])
        self.assertEqual(mana(stats, 9), [1, 2, 3, 4, 5, 6, 7, 11, 11])

    def test_forsaken_monument_adds_nothing_to_his_mana(self):
        # T5: the Monument. T6: six Wastes, 12, pay Ugin. T7: seven Wastes,
        # 14, and his 3: 17.
        stats = self.game(["Wastes"] * 5 + [MONUMENT, UGIN], [FILLER] * 5 + ["Wastes"] * 2)
        self.assertEqual(mana(stats, 7), [1, 2, 3, 4, 5, 12, 17])

    def test_a_rock_is_cast_before_him(self):
        # T7: seven Wastes pay the Archive just drawn. T8: 9 pay Ugin. T9: 12.
        stats = self.game(["Wastes"] * 5, ["Wastes"] * 2 + [FILLER] * 3 + [UGIN, "Hedron Archive"])
        self.assertEqual(mana(stats, 9), [1, 2, 3, 4, 5, 6, 7, 9, 12])

    def test_eldrazi_temples_second_mana_does_not_pay_for_him(self):
        # T1: the Temple, 2. T6: the Temple and five Wastes make 7, of which 6
        # may pay for Ugin, who is no Eldrazi: neither cast nor castable. T7:
        # a sixth Wastes, 8, of which 7: castable and cast. T8: 8 and 3.
        stats = self.game(["Eldrazi Temple"] + ["Wastes"] * 4 + [UGIN], ["Wastes"] + [FILLER] * 5 + ["Wastes"])
        self.assertEqual((mana(stats, 8), count(stats, 8, "castable_spell_by_turn")),
                         ([2, 3, 4, 5, 6, 7, 8, 11], [0, 0, 0, 0, 0, 0, 1, 0]))

    def test_he_keeps_no_hand(self):
        self.assertEqual(mulligans(self.game(["Wastes", UGIN])), 2)


class TurbulentLandTests(unittest.TestCase):
    """The lands with "This land enters tapped unless your opponents control
    eight or more lands." in the eight decks that run one, off the four-player
    game: read as untapped with three other lands of ours out
    (mana_engine_lib.OPPONENTS_CONTROL_EIGHT_LANDS), whatever the turn. Each
    makes one mana of either of its two colours; a basic land one."""

    DECKS = (("chain-ignition", "Turbulent Springs", "Island"), ("creeping-corruption", "Turbulent Moor", "Swamp"),
             ("eternal-agony", "Turbulent Crater", "Swamp"), ("eternal-harvest", "Turbulent Fen", "Swamp"),
             ("exponential-growth", "Turbulent Wilderness", "Forest"),
             ("gathering-shadow", "Turbulent Springs", "Island"), ("gathering-shadow", "Turbulent Wetlands", "Island"),
             ("hoard-and-bleed", "Turbulent Crater", "Swamp"), ("stampede-acres", "Turbulent Steppe", "Plains"))

    def test_every_deck_that_runs_one_is_named(self):
        # No game shows a deck left out of DECKS: its land is played nowhere
        # below.
        text = "enters tapped unless your opponents control eight or more lands"
        self.assertEqual(sorted((path.parent.name, entry["name"])
                                for path in (ROOT / "data" / "commanders").glob("*/deck.json")
                                for entry in json.loads(path.read_text())["decklist"]
                                if text in METADATA[entry["name"]].get("oracle_text", "")),
                         sorted((deck_id, land) for deck_id, land, _ in self.DECKS))

    def test_it_enters_untapped_with_three_other_lands_out(self):
        # The basic lands on turns 1, 2, (3); then the land, drawn on the turn
        # named and that turn's only land. T3, two others out: tapped, 2 mana,
        # and 3 from T4. T4, three others out: untapped, 4 mana. T5, two
        # others out: tapped all the same, 2 mana, and 3 on T6. T7, six others
        # out, the sixth drawn on T6: untapped, 7 mana.
        for deck_id, land, basic in self.DECKS:
            for others, turn, want in ((2, 3, [1, 2, 2, 3]), (3, 4, [1, 2, 3, 4]), (2, 5, [1, 2, 2, 2, 2, 3]),
                                       (6, 7, [1, 2, 3, 4, 5, 6, 7])):
                with self.subTest(deck=deck_id, land=land, others=others, turn=turn):
                    held, drawn = [basic] * min(others, 5), [basic] * (others - 5)
                    stats = game(deck_id, held, [FILLER] * (turn - 1 - len(drawn)) + drawn + [land])
                    self.assertEqual(mana(stats, len(want)), want)

    def test_a_land_that_a_search_put_out_counts_among_the_three(self):
        # stampede-acres. T2: Forest and Plains pay Nature's Lore {1}{G}, which
        # puts the library's Forest out. T3: the Steppe is the fourth land:
        # untapped, 4 mana.
        stats = game("stampede-acres", ["Forest", "Plains", "Nature's Lore"], [FILLER] * 2 + ["Turbulent Steppe"],
                     ["Forest"])
        self.assertEqual(mana(stats, 4), [1, 2, 4, 4])


class LegendaryCreatureLandTests(unittest.TestCase):
    """The lands with "enters tapped unless you control a legendary creature."
    in the five decks whose mana simulation casts no legendary creature that an
    entry check reads: always tapped, a floor (by the card, untapped beside one
    of the deck's legends). tidal-legion's casts its commander, and Rivendell
    enters untapped beside him (tests/test_mana_simulation_tidal_legion.py).
    Each makes one mana; so does a basic land."""

    # The deck, its land, the basic lands that pay for the commander and the
    # turn that six of them, one a turn, first do: Fíli {3}{W}, Sauron
    # {3}{U}{B}{R}, Smaug {3}{B}{R}, Gandalf {3}{W}{W}, Eladamri {1}{G}{G}.
    DECKS = (("anvil-chorus", "Minas Tirith", ("Plains",), 4),
             ("gathering-shadow", "Barad-dûr", ("Island", "Swamp", "Mountain"), 6),
             ("hoard-and-bleed", "Mines of Moria", ("Swamp", "Mountain"), 5),
             ("the-white-forge", "Minas Tirith", ("Plains",), 5), ("verdant-tide", "The Shire", (FOREST,), 3))

    def test_every_deck_that_runs_one_is_named(self):
        # No game shows a deck left out of DECKS: its land is played nowhere
        # below.
        text = "enters tapped unless you control a legendary creature"
        self.assertEqual(sorted((path.parent.name, entry["name"])
                                for path in (ROOT / "data" / "commanders").glob("*/deck.json")
                                for entry in json.loads(path.read_text())["decklist"]
                                if text in METADATA[entry["name"]].get("oracle_text", "")),
                         sorted([*((deck_id, land) for deck_id, land, _, _ in self.DECKS),
                                 ("tidal-legion", "Rivendell")]))

    def test_it_always_enters_tapped(self):
        # The land is the only one its turn could play. T1, nothing out: no
        # mana, and one on T2. T3, two basic lands out: 2, and 3 on T4. T7, six
        # out: 6, and 7 on T8, though they could have paid for the commander on
        # an earlier turn.
        for deck_id, land, basics, payable in self.DECKS:
            six = [*basics * 6][:6]
            for seven, draws, want in (([], [land], [0, 1]), (six[:2], [FILLER] * 2 + [land], [1, 2, 2, 3])):
                with self.subTest(deck=deck_id, land=land, turn=len(draws)):
                    self.assertEqual(mana(game(deck_id, seven, draws), len(want)), want)
            with self.subTest(deck=deck_id, land=land, turn=7):
                stats = game(deck_id, six[:5], [FILLER] * 5 + [six[5], land])
                self.assertEqual((stats["commander_castable_turn"], mana(stats, 8)),
                                 ([payable], [1, 2, 3, 4, 5, 6, 6, 7]))


class PayThreeLifeLandTests(unittest.TestCase):
    """The lands with "you may pay 3 life. If you don't, it enters tapped." in
    the nine decks that run one, all but The Black Gate the land face of a
    spell card: the life is always paid, as every shock land's is, and not
    counted. Each makes one mana; so does a basic land."""

    AGADEEM, MEADOW = "Agadeem's Awakening // Agadeem, the Undercrypt", "Witch Enchanter // Witch-Blessed Meadow"
    SPRINGS = "Sink into Stupor // Soporific Springs"
    DECKS = (("anvil-chorus", "Emeria's Call // Emeria, Shattered Skyclave", "Plains"),
             ("anvil-chorus", "Razorgrass Ambush // Razorgrass Field", "Plains"), ("anvil-chorus", MEADOW, "Plains"),
             ("chain-ignition", "Hydroelectric Specimen // Hydroelectric Laboratory", "Island"),
             ("chain-ignition", "Pinnacle Monk // Mystic Peak", "Island"), ("chain-ignition", SPRINGS, "Island"),
             ("creeping-corruption", AGADEEM, "Swamp"), ("eternal-harvest", AGADEEM, "Swamp"),
             ("gathering-shadow", "The Black Gate", "Swamp"), ("hoard-and-bleed", "Fell the Profane", "Swamp"),
             ("perpetual-bloom", MEADOW, "Plains"), ("tidal-legion", SPRINGS, "Island"),
             ("verdant-tide", "Disciple of Freyalise // Garden of Freyalise", FOREST))

    def test_every_deck_that_runs_one_is_named(self):
        # No game shows a deck left out of DECKS: its land is played nowhere
        # below.
        text = "you may pay 3 life. If you don't, it enters tapped"
        self.assertEqual(sorted((path.parent.name, entry["name"])
                                for path in (ROOT / "data" / "commanders").glob("*/deck.json")
                                for entry in json.loads(path.read_text())["decklist"]
                                if text in json.dumps(METADATA[entry["name"]])),
                         sorted((deck_id, land) for deck_id, land, _ in self.DECKS))

    def test_it_enters_untapped_early_and_late(self):
        # Drawn on the turn named, that turn's only land. T1, nothing out: one
        # mana, and one on T2. T8, seven basic lands out: 8, and 8 on T9.
        for deck_id, land, basic in self.DECKS:
            for seven, draws, want in (([], [land], [1, 1]),
                                       ([basic] * 5, [FILLER] * 5 + [basic] * 2 + [land], [1, 2, 3, 4, 5, 6, 7, 8, 8])):
                with self.subTest(deck=deck_id, land=land, turn=len(draws)):
                    self.assertEqual(mana(game(deck_id, seven, draws), len(want)), want)


class LandEntryTests(unittest.TestCase):
    """stampede-acres and broodfire-hatchery. Clifftop Retreat "enters tapped
    unless you control a Mountain or a Plains"; Rootbound Crag "a Mountain or
    a Forest"; Sunpetal Grove "a Forest or a Plains"; Castle Ardenvale "a
    Plains"; Inspiring Vantage, Razorverge Thicket "unless you control two or
    fewer other lands"; Canopy Vista, a Forest Plains, "unless you control two
    or more basic lands". Stomping Ground, a Mountain Forest, and Temple
    Garden, a Forest Plains: no basic lands. A fetch land is gone, and the
    land it found counts by its types. Nature's Lore {1}{G} "Search
    your library for a Forest card, put that card onto the battlefield".

    The land named second enters on turn 2: tapped, the turn makes 1;
    untapped, 2."""

    def check(self, deck_id, cases):
        for first, second, untapped in cases:
            with self.subTest(deck=deck_id, land=second, beside=first):
                self.assertEqual(mana(game(deck_id, [first, second]), 3), [1, 2, 2] if untapped else [1, 1, 2])

    def test_a_check_land_reads_the_land_types_out(self):
        self.check("stampede-acres", (
            ("Forest", "Clifftop Retreat", False), ("Plains", "Clifftop Retreat", True),
            ("Mountain", "Clifftop Retreat", True), ("Stomping Ground", "Clifftop Retreat", True),
            ("Plains", "Rootbound Crag", False), ("Mountain", "Rootbound Crag", True),
            ("Forest", "Rootbound Crag", True), ("Temple Garden", "Rootbound Crag", True),
            ("Mountain", "Sunpetal Grove", False), ("Plains", "Sunpetal Grove", True),
            ("Forest", "Sunpetal Grove", True), ("Sacred Foundry", "Sunpetal Grove", True),
            ("Forest", "Castle Ardenvale", False), ("Temple Garden", "Castle Ardenvale", True)))
        self.check("broodfire-hatchery", (
            ("Forest", "Clifftop Retreat", False), ("Plains", "Clifftop Retreat", True),
            ("Mountain", "Clifftop Retreat", True), ("Stomping Ground", "Clifftop Retreat", True),
            ("Plains", "Rootbound Crag", False), ("Mountain", "Rootbound Crag", True),
            ("Forest", "Rootbound Crag", True), ("Temple Garden", "Rootbound Crag", True)))

    def test_the_land_a_fetch_land_finds_counts_by_its_types(self):
        # T1 the fetch land finds the library's one land. T2 the other land.
        for deck_id, fetch, found, land, untapped in (
                ("stampede-acres", "Windswept Heath", "Forest", "Clifftop Retreat", False),
                ("stampede-acres", "Windswept Heath", "Temple Garden", "Clifftop Retreat", True),
                ("stampede-acres", "Windswept Heath", "Temple Garden", "Castle Ardenvale", True),
                ("broodfire-hatchery", "Flooded Strand", "Plains", "Clifftop Retreat", True),
                ("broodfire-hatchery", "Flooded Strand", "Plains", "Rootbound Crag", False)):
            with self.subTest(deck=deck_id, found=found, land=land):
                self.assertEqual(mana(game(deck_id, [fetch, land], library=[found]), 3),
                                 [1, 2, 2] if untapped else [1, 1, 2])

    def stampede(self, *args, **kwargs):
        return game("stampede-acres", *args, **kwargs)

    def test_a_fast_land_enters_untapped_beside_two_lands_and_tapped_beside_three(self):
        for land in ("Inspiring Vantage", "Razorverge Thicket"):
            with self.subTest(land=land):
                third = self.stampede(["Plains"] * 2, [FILLER] * 2 + [land])
                fourth = self.stampede(["Plains"] * 3, [FILLER] * 3 + [land])
                self.assertEqual((mana(third, 4), mana(fourth, 5)), ([1, 2, 3, 3], [1, 2, 3, 3, 4]))

    def test_canopy_vista_counts_basic_lands_only(self):
        # Beside one Plains, tapped; beside two, untapped; beside two typed
        # nonbasic lands, tapped; beside a Forest and a Plains that two fetch
        # lands found, untapped.
        self.assertEqual(
            (mana(self.stampede(["Plains", "Canopy Vista"]), 3),
             [mana(self.stampede(pair, [FILLER] * 2 + ["Canopy Vista"], ["Forest", "Plains"]), 4)
              for pair in (["Plains"] * 2, ["Stomping Ground", "Temple Garden"],
                           ["Prismatic Vista", "Windswept Heath"])]),
            ([1, 1, 2], [[1, 2, 3, 3], [1, 2, 2, 3], [1, 2, 3, 3]]))

    def test_a_canopy_vista_natures_lore_finds_enters_by_its_own_text(self):
        # T2: Forest and Karplusan Forest ({R} or {G}) pay the Lore. One
        # basic is out: the Vista enters tapped, {W} from T3. With a Forest in
        # the library too, the untapped Forest is taken: no {W}.
        for library, white in ((["Canopy Vista"], [0, 0, 1]), (["Forest", "Canopy Vista"], [0, 0, 0])):
            with self.subTest(library=library):
                stats = self.stampede(["Forest", "Karplusan Forest", "Nature's Lore"], library=library)
                self.assertEqual((mana(stats, 3), mana(stats, 3, "w_by_turn")), ([1, 2, 3], white))


SEEDCORE = "The Seedcore"


class SeedcoreTests(unittest.TestCase):
    """creeping-corruption. The Seedcore "{T}: Add {C}." or "{T}: Add one mana
    of any color. Spend this mana only to cast Phyrexian creature spells.".
    Atraxa, Praetors' Voice {G}{W}{U}{B}, Skrelv, Defector Mite {W},
    Blightbelly Rat {1}{B} and Phyrexian Crusader {1}{B}{B} are Phyrexian
    creatures; Grateful Apparition {1}{W} is a Spirit; Swords to Plowshares
    {W} is an instant. Reflecting Pool "Add one mana of any type that a land
    you control could produce."."""

    def castable(self, seven, turns):
        return count(game("creeping-corruption", seven), turns, "castable_spell_by_turn")

    def test_it_pays_any_one_colour_of_atraxa(self):
        # T4: Island, Swamp, Forest and the Seedcore's {W}. The {W} figure
        # counts it.
        stats = game("creeping-corruption", [SEEDCORE, "Island", "Swamp", "Forest"])
        self.assertEqual((count(stats, 4, "commander_by_turn"), mana(stats, 4), mana(stats, 4, "w_by_turn")),
                         ([0, 0, 0, 1], [1, 2, 3, 4], [1, 1, 1, 1]))

    def test_it_pays_one_coloured_symbol_of_a_phyrexian_creature_spell(self):
        # Skrelv on T1; the Rat's {B} beside an Island on T2; one {B} of the
        # Crusader's two, never both.
        self.assertEqual((self.castable([SEEDCORE] * 2 + ["Skrelv, Defector Mite"], 1),
                          self.castable([SEEDCORE, "Island", "Blightbelly Rat"], 2),
                          self.castable([SEEDCORE, "Forest", "Forest", "Phyrexian Crusader"], 3)),
                         ([1], [0, 1], [0, 0, 0]))

    def test_it_pays_no_colour_of_another_spell(self):
        # Neither an instant nor a creature that is not Phyrexian; a generic
        # cost it pays (the Apparition's {1} beside a Godless Shrine, {W} or
        # {B}).
        self.assertEqual((self.castable([SEEDCORE] * 2 + ["Swords to Plowshares"], 1),
                          self.castable([SEEDCORE, "Island", "Grateful Apparition"], 2),
                          self.castable([SEEDCORE, "Godless Shrine", "Grateful Apparition"], 2)),
                         ([0], [0, 0], [0, 1]))

    def test_reflecting_pool_copies_its_colours_without_the_restriction(self):
        # T2: the Pool makes {W} for Swords to Plowshares.
        self.assertEqual(self.castable([SEEDCORE, "Reflecting Pool", "Swords to Plowshares"], 2), [0, 1])

    def test_the_colour_figures_count_it_for_each_colour(self):
        # T1 the Seedcore, of four colours, before the Island.
        stats = game("creeping-corruption", [SEEDCORE, "Island"])
        self.assertEqual([mana(stats, 2, f"{c}_by_turn") for c in "wubg"], [[1, 1], [1, 2], [1, 1], [1, 1]])


class BlankManaCostTests(unittest.TestCase):
    """A mana card whose card data gives no cost stops the run, naming it,
    instead of being cast for nothing. The data is broken by hand: every
    nonland card of these decks has a cost."""

    def test_a_mana_card_with_no_cost_stops_the_run(self):
        cases = (("anvil-chorus", "Plains", (MAP, "Solemn Simulacrum", "Stoic Farmer")),
                 ("the-white-forge", "Plains", (MAP, "Solemn Simulacrum")),
                 ("witherbloom-the-balancer", "Forest", ("Three Visits", "Bloom Tender", "Llanowar Elves",
                                                         "Sol Ring")),
                 ("exponential-growth", "Forest", ("Nature's Lore", "Kodama's Reach", "Birds of Paradise",
                                                    "Kami of Whispered Hopes")),
                 ("perpetual-bloom", "Forest", ("Three Visits", "Utopia Sprawl", "Birds of Paradise",
                                                "Transdimensional Bovine")),
                 ("hidden-legion", "Forest", ("Manaweft Sliver", "Dragonlord's Servant", "Three Visits",
                                              "Firdoch Core")),
                 ("tidal-legion", "Island", ("Deeproot Pilgrimage",)))
        for deck_id, basic, cards in cases:
            for card in cards:
                with self.subTest(deck=deck_id, card=card):
                    self.assertEqual(stopped(deck_id, basic, card, mana_cost=""),
                                     f"{card}: no mana cost in the card data")


if __name__ == "__main__":
    unittest.main()
