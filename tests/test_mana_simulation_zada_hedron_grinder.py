"""scripts/mana_simulation_zada_hedron_grinder.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json and
tests/fixtures/goldfish_mana.json, 2026-12-21): Mountain adds {R}; Den of the
Bugbear "If you control two or more other lands, this land enters tapped. /
{T}: Add {R}."; Arena of Glory and Castle Embereth "This land enters tapped
unless you control a Mountain. / {T}: Add {R}."; Kher Keep "{T}: Add {C}.";
Buried Ruin "{T}: Add {C}."; Spinerock Knoll "This land enters tapped. / {T}:
Add {R}."; Sokenzan, Crucible of Defiance "{T}: Add {R}."; Cavern of Souls {C},
or {R} for a Goblin creature spell (CavernTests); the modes of the cards with
Spree (SpreeTests).
"""

import importlib
import json
import random
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_zada_hedron_grinder")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Lightning Bolt"   # an instant: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.ENGINE.run_simulation(list(order), metadata, 1)


def turns(stats, key, n):
    return [stats[key][t][0] for t in range(1, n + 1)]


class LandRowTests(unittest.TestCase):
    """The rows of the mana-table fix (owner-approved 2026-11-30), each
    through one pinned game of run_simulation: mana_by_turn and r_by_turn are
    the turn's highest point (no card is paid for in these games, so the mana
    after the land drop); tapped_land_turns counts the
    games whose turn-1 or turn-2 land drop entered tapped."""

    def test_den_of_the_bugbear_enters_untapped_with_fewer_than_two_other_lands(self):
        # The kept seven: Den of the Bugbear, Buried Ruin and five fillers.
        # Turn 1: the Den, untapped (no other land): {R}. Turn 2: Buried
        # Ruin: {R}{C}. Neither drop entered tapped.
        stats = pinned_game(["Den of the Bugbear", "Buried Ruin"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), turns(stats, "r_by_turn", 2),
                          stats["tapped_land_turns"]),
                         ([1, 2], [1, 1], {1: 0, 2: 0}))

    def test_den_of_the_bugbear_enters_tapped_with_two_other_lands(self):
        # The kept seven: two Mountains, Den of the Bugbear and four fillers.
        # Turns 1 and 2: the Mountains. Turn 3: the Den, tapped (two other
        # lands): 2. Turn 4: 3.
        stats = pinned_game(["Mountain", "Mountain", "Den of the Bugbear"] + [FILLER] * 4)
        self.assertEqual(turns(stats, "mana_by_turn", 4), [1, 2, 2, 3])

    def test_den_of_the_bugbear_counts_every_other_land_not_only_mountains(self):
        # The kept seven: Mountain, Buried Ruin and five fillers; Den of the
        # Bugbear is turn 3's draw. Turns 1 and 2: Mountain and Buried Ruin
        # (two other lands, one of them not a Mountain). Turn 3: the Den,
        # tapped: 2 mana that turn. Turn 4: 3.
        stats = pinned_game(["Mountain", "Buried Ruin"] + [FILLER] * 5,
                            rest=[FILLER] * 9 + ["Den of the Bugbear", FILLER, FILLER])
        self.assertEqual(turns(stats, "mana_by_turn", 4), [1, 2, 2, 3])

    def test_arena_of_glory_enters_untapped_with_a_mountain(self):
        # The kept seven: Mountain, Arena of Glory and five fillers. Turn 1:
        # Mountain (Arena would enter tapped with no Mountain). Turn 2: Arena,
        # untapped beside the Mountain: {R}{R}; no tapped drop.
        stats = pinned_game(["Mountain", "Arena of Glory"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), stats["tapped_land_turns"]),
                         ([1, 2], {1: 0, 2: 0}))

    def test_kher_keep_makes_colourless(self):
        # The kept seven: Kher Keep, Buried Ruin and five fillers. Turn 1:
        # Kher Keep, {C} (placed with the colourless lands, before Buried
        # Ruin by name): no red. Turn 2: Buried Ruin: still no red.
        stats = pinned_game(["Kher Keep", "Buried Ruin"] + [FILLER] * 5)
        self.assertEqual((turns(stats, "mana_by_turn", 2), turns(stats, "r_by_turn", 2),
                          stats["zero_r_by_turn"][1], stats["zero_r_by_turn"][2]),
                         ([1, 2], [0, 0], 1, 1))


# A card of the deck ({3}{R}{R}) that is neither a land, a rock nor a payoff,
# and that one to four Mountains cannot cast.
COSTLY = "Siege-Gang Commander"


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's Sol Ring, the
    commander and the payoffs are paid from one pool, so mana spent on one
    does not pay for another, and a payoff that was cast leaves the hand.
    Card texts: Zada, Hedron Grinder {3}{R}; Sol Ring {1}, "{T}: Add
    {C}{C}."; Expedite, Crimson Wisps and Ancestral Anger {R}; Fists of Flame
    and Ancestors' Aid {1}{R}; Mountain {R}. The module casts Zada once it can
    pay for her after Sol Ring; the engine figure counts the turns with three
    payoffs cast."""

    def test_mana_spent_on_the_commander_does_not_pay_for_a_payoff(self):
        # Turn 1: Mountain pays Expedite. Turn 3 (three Mountains) draws
        # Fists of Flame and pays it. Turn 4 draws Ancestors' Aid: four
        # Mountains pay Zada and nothing is left for the Aid. Turn 5: no
        # land; the four Mountains pay it, the third payoff.
        stats = pinned_game(["Mountain"] * 4 + ["Expedite"] + [COSTLY] * 2,
                            rest=[COSTLY] * 10 + ["Ancestors' Aid", "Fists of Flame", COSTLY, COSTLY])
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (3, 4, 5)], [0, 0, 1])

    def test_mana_spent_on_sol_ring_and_the_commander_does_not_pay_for_a_payoff(self):
        # Turn 1: Mountain pays Sol Ring; {C}{C} cannot pay a {R} payoff.
        # Turn 2: two Mountains and Sol Ring ({R}{R}{C}{C}) pay Zada, nothing
        # is left. Turn 3: no land; {R}{R} pay Ancestral Anger and Crimson
        # Wisps, first in the hand (``seven`` is drawn from its end). Turn 4:
        # the third, Expedite.
        stats = pinned_game(["Mountain", "Mountain", "Sol Ring", "Expedite", "Crimson Wisps", "Ancestral Anger",
                             COSTLY], rest=[COSTLY] * 12)
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (1, 2, 3, 4)], [0, 0, 0, 1])

    def test_sol_rings_mana_pays_for_the_commander_the_turn_it_enters(self):
        # Turn 1: Mountain pays Expedite. Turn 2: two Mountains pay Ancestors'
        # Aid, which the hand holds before Fists of Flame. Turn 3 draws Sol
        # Ring: a Mountain pays it; the other two and its {C}{C} pay Zada, and
        # nothing is left for the Fists. Turn 4: no land; they are the third
        # payoff.
        stats = pinned_game(["Mountain"] * 3 + ["Expedite", "Fists of Flame", "Ancestors' Aid", COSTLY],
                            rest=[COSTLY] * 9 + ["Sol Ring", COSTLY, COSTLY])
        self.assertEqual([stats["engine_ready_by_turn"][t] for t in (2, 3, 4)], [0, 0, 1])

    def test_a_payoff_that_was_cast_leaves_the_hand(self):
        # Turn 1: at point 0 the hand holds Expedite, which the Mountain pays
        # for (castable that turn, stage 3's reading). From then on the hand
        # holds only Siege-Gang Commander, which two Mountains cannot cast: no
        # castable spell on turn 2.
        stats = pinned_game(["Mountain", "Mountain", "Expedite"] + [COSTLY] * 4, rest=[COSTLY] * 12)
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [1, 0])


BLANK = "Filler Card"   # no card of the game: never a land, a mana source or a castable spell
METADATA[BLANK] = {"type_line": "Sorcery"}


def held_game(hand, draws=()):
    """pinned_game with the opening hand in the order the hand holds it, blanks
    behind it, and the draws of turns 1, 2, ... in order, blanks after them."""
    held, drawn = [*hand, *[BLANK] * (7 - len(hand))], [*draws, *[BLANK] * (12 - len(draws))]
    return pinned_game(held[::-1], rest=drawn[::-1])


def games(stats, key, n):
    return [stats[key][t] for t in range(1, n + 1)]


class CastOrderTests(unittest.TestCase):
    """A turn casts Sol Ring, then Zada, Hedron Grinder ({3}{R}), once, then
    the payoffs in the order the hand holds them, each paid from what is left.
    Costs: Expedite, Crimson Wisps, Ancestral Anger {R}; Fists of Flame,
    Ancestors' Aid {1}{R}; Sol Ring {1}, "{T}: Add {C}{C}."; Mountain {R};
    Buried Ruin {C}. What was cast is no longer castable from the hand, so the
    castable turns say how long a card stayed there."""

    def test_the_commander_is_cast_on_the_first_turn_that_pays_for_her_and_leaves_the_rest(self):
        # Three Mountains; Sol Ring drawn on T2. T1: {R} pays Expedite. T2:
        # {R}{R}, one pays Sol Ring: {R}{C}{C}, 3; the {R} pays Crimson Wisps.
        # T3: {R}{R}{R}{C}{C}, 5, the first turn with four: Zada takes {R} for
        # her symbol and {C}{C} and {R} for {3}; the {R} left pays Ancestral
        # Anger, the third payoff, and not Fists of Flame. T4, 5 mana: she is
        # not cast again; the Fists are castable and are cast. T5: nothing is
        # left to cast. (Zada not cast: the Fists would go on T3. Cast every
        # turn: they would still be there on T5.)
        stats = held_game(["Mountain"] * 3 + ["Expedite", "Crimson Wisps", "Ancestral Anger", "Fists of Flame"],
                          [BLANK, "Sol Ring"])
        self.assertEqual((stats["commander_castable_turn"], turns(stats, "mana_by_turn", 5),
                          turns(stats, "r_by_turn", 5), games(stats, "engine_ready_by_turn", 5),
                          games(stats, "castable_spell_by_turn", 5)),
                         ([3], [1, 3, 5, 5, 5], [1, 2, 3, 3, 3], [0, 0, 1, 1, 1], [1, 1, 1, 1, 0]))

    def test_the_payoffs_wait_for_sol_ring_and_the_commander(self):
        # Expedite is first in the hand. T1: the Mountain pays Sol Ring, so
        # the turn's most is {C}{C}, 2 (Expedite first: 1), and {C} pays no
        # {R}. T2: {R}{R}{C}{C} pay Zada and nothing is left. T3, no land:
        # {R}{R} pay Expedite and Crimson Wisps. T4: Ancestral Anger, the
        # third. T5: nothing left. (Payoffs before Zada: the third on T3.)
        stats = held_game(["Expedite", "Mountain", "Mountain", "Sol Ring", "Crimson Wisps", "Ancestral Anger"])
        self.assertEqual((turns(stats, "mana_by_turn", 5), stats["commander_castable_turn"],
                          games(stats, "engine_ready_by_turn", 5), games(stats, "castable_spell_by_turn", 5)),
                         ([2, 4, 4, 4, 4], [2], [0, 0, 0, 1, 1], [1, 1, 1, 1, 0]))

    def test_the_payoffs_are_cast_in_the_order_the_hand_holds_them(self):
        # Three Mountains and the same four payoffs in two orders; no fourth
        # land, so no Zada. Wisps before Fists: T1 Expedite; T2 Wisps, and the
        # {R} left pays no {1}{R}; T3 Fists, the third, and the {R} left does
        # not pay the Aid; T4 the Aid; T5 nothing. Fists and Aid before Wisps:
        # T1 Expedite; T2 Fists; T3 the Aid and Wisps; T4 nothing. (One order
        # for both hands, the declared one or the cheapest first, gives one
        # record for both.)
        found = [games(held_game(["Mountain"] * 3 + payoffs), "castable_spell_by_turn", 5) for payoffs in (
            ["Expedite", "Crimson Wisps", "Fists of Flame", "Ancestors' Aid"],
            ["Expedite", "Fists of Flame", "Ancestors' Aid", "Crimson Wisps"])]
        self.assertEqual(found, [[1, 1, 1, 1, 0], [1, 1, 1, 0, 0]])

    def test_the_engine_is_ready_from_the_turn_the_third_payoff_is_cast(self):
        # One {R} a turn: a Mountain on T1, Buried Ruin on T2. T1 Expedite; T2
        # {R}{C}: Crimson Wisps, two cast; T3 Ancestral Anger, three; T4
        # Ancestors' Aid, off both lands, four; T5 nothing left to cast.
        stats = held_game(["Mountain", "Buried Ruin", "Expedite", "Crimson Wisps", "Ancestral Anger",
                           "Ancestors' Aid"])
        self.assertEqual((games(stats, "engine_ready_by_turn", 5), games(stats, "castable_spell_by_turn", 5)),
                         ([0, 0, 1, 1, 1], [1, 1, 1, 1, 0]))

    def test_the_five_payoffs_are_cast_and_no_other_spell(self):
        # Six Mountains, the sixth drawn, one a turn, and one spell of the deck,
        # none dearer than five mana nor with more than three {R}. From T6 on,
        # Zada being out since T4, six mana pay for any of them: a payoff has
        # left the hand by T10, any other spell is still castable from it.
        deck = json.loads((ROOT / "data" / "commanders" / "zada-hedron-grinder" / "deck.json").read_text())
        spells = [card["name"] for card in deck["decklist"]
                  if "Land" not in METADATA[card["name"]]["type_line"] and card["name"] != "Sol Ring"]
        self.assertEqual([spell for spell in spells
                          if not held_game(["Mountain"] * 5 + [spell], ["Mountain"])["castable_spell_by_turn"][10]],
                         ["Expedite", "Crimson Wisps", "Fists of Flame", "Ancestral Anger", "Ancestors' Aid"])


class LandOrderTests(unittest.TestCase):
    """The land drop: a land that enters untapped before one that does not,
    {R} before {C}, and Valakut Awakening {2}{R} // Valakut Stoneforge ("This
    land enters tapped. {T}: Add {R}.") after every other land."""

    def test_valakut_is_a_castable_spell_until_it_is_played_after_every_other_land(self):
        # T1 to T3 the Mountains: on T3 they pay for Awakening. T4 Spinerock
        # Knoll, tapped: 3, Awakening still in the hand and castable. T5 the
        # Stoneforge, tapped: 4 off the other lands, and nothing castable. T6:
        # 5. The kept hand holds five lands, the Stoneforge one of them.
        stats = held_game(["Mountain"] * 3 + ["Valakut Awakening // Valakut Stoneforge", "Spinerock Knoll"])
        self.assertEqual((turns(stats, "mana_by_turn", 6), games(stats, "castable_spell_by_turn", 6),
                          dict(stats["hand_land_counts"])),
                         ([1, 2, 3, 3, 4, 5], [0, 0, 1, 1, 0, 0], {5: 1}))

    COLOURLESS = ("Buried Ruin", "Kher Keep")   # "{T}: Add {C}."

    def test_an_untapped_red_land_comes_before_a_colourless_one(self):
        # T1 the red land, T2 the other: {R} 1 and 1 (the other first: 0 and
        # 1). Arena of Glory and Castle Embereth enter untapped once T1's
        # Mountain is out: {R} 2 on T2, and T3 the colourless land.
        for colourless in self.COLOURLESS:
            for red in ("Mountain", "Sokenzan, Crucible of Defiance", "Cavern of Souls", "Den of the Bugbear"):
                with self.subTest(red=red, colourless=colourless):
                    self.assertEqual(turns(held_game([colourless, red]), "r_by_turn", 2), [1, 1])
            for red in ("Arena of Glory", "Castle Embereth"):
                with self.subTest(red=red, colourless=colourless):
                    stats = held_game([colourless, red, "Mountain"])
                    self.assertEqual((turns(stats, "r_by_turn", 3), turns(stats, "mana_by_turn", 3)),
                                     ([1, 2, 2], [1, 2, 3]))

    # Arena of Glory and Castle Embereth enter tapped with no Mountain out,
    # Spinerock Knoll always.
    OTHER_RED = ("Cavern of Souls", "Den of the Bugbear", "Arena of Glory", "Castle Embereth", "Spinerock Knoll")

    def test_mountain_is_the_first_land_played_but_for_sokenzan(self):
        # T1: Mountain out, the other land still in the hand. Sokenzan, an
        # untapped {R} too, is the later name.
        for first, other in (("Sokenzan, Crucible of Defiance", "Mountain"),
                             *(("Mountain", other) for other in self.OTHER_RED + self.COLOURLESS)):
            with self.subTest(other=other):
                order = [BLANK] * 12 + [first, other] + [BLANK] * 5
                with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    kept = sim.ENGINE.commander_mulligan(list(order), METADATA, {first, other})
                kept.play_turn(1)
                self.assertEqual((kept.lands, other in kept.hand), ([first], True))

    def test_a_paid_seven_of_lands_bottoms_the_other_land_and_keeps_the_mountains(self):
        # Two hands of blanks, then six Mountains and the other land: one card
        # goes to the bottom of the library, which is drawn from its end.
        for other in self.OTHER_RED + self.COLOURLESS:
            with self.subTest(other=other):
                blanks, lands = [BLANK] * 19, [BLANK] * 12 + ["Mountain"] * 6 + [other]
                orders = iter((blanks, blanks, lands))
                with patch.object(random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(orders))):
                    kept = sim.ENGINE.commander_mulligan(list(lands), METADATA, {"Mountain", other})
                self.assertEqual((kept.mulligan_attempt, kept.library[0], kept.hand), (2, other, ["Mountain"] * 6))

    def test_other_untapped_red_lands_are_played_by_name_the_last_first(self):
        # With Mountain and Den of the Bugbear, which enters tapped as the third
        # land. T1 Mountain, T2 the Den, T3 the other land: 3. Sokenzan comes
        # before both, and the Den is T3's, tapped: 2. The Cavern comes after
        # every one of them (CavernTests), a land of no colour in the order.
        for name, mana in (("Cavern of Souls", [1, 2, 3, 3]), ("Castle Embereth", [1, 2, 3, 3]),
                           ("Arena of Glory", [1, 2, 3, 3]), ("Sokenzan, Crucible of Defiance", [1, 2, 2, 3])):
            with self.subTest(land=name):
                self.assertEqual(turns(held_game([name, "Den of the Bugbear", "Mountain"]), "mana_by_turn", 4), mana)

    def test_an_untapped_colourless_land_comes_before_a_tapped_red_one(self):
        # T1 the colourless land, {C}. T2 Spinerock Knoll, tapped: 1, no {R}.
        # T3: 2.
        for colourless in self.COLOURLESS:
            with self.subTest(colourless=colourless):
                stats = held_game([colourless, "Spinerock Knoll"])
                self.assertEqual((turns(stats, "mana_by_turn", 3), turns(stats, "r_by_turn", 3)),
                                 ([1, 1, 2], [0, 0, 1]))

    def test_castle_embereth_enters_tapped_with_no_mountain(self):
        # T1 Buried Ruin: the Castle would enter tapped. T2 the Castle, tapped
        # beside it: 1. T3: 2.
        self.assertEqual(turns(held_game(["Castle Embereth", "Buried Ruin"]), "mana_by_turn", 3), [1, 1, 2])


class CavernTests(unittest.TestCase):
    """Cavern of Souls: "As this land enters, choose a creature type. / {T}: Add
    {C}. / {T}: Add one mana of any color. Spend this mana only to cast a
    creature spell of the chosen type". The type is Goblin, Zada's: {R} for her
    and for a Goblin creature, {C} for any other spell. Kher Keep and Buried
    Ruin make {C}, Mountain {R}."""

    def test_its_red_pays_a_goblin_creature_spell_and_no_other(self):
        # T1 Cavern (before the lands that make {C} alone), T2 and T3 the
        # other two: 1, 2 and 3 mana, {R} once and for a Goblin creature
        # alone. A spell is castable from the turn its mana value is there.
        for spell, castable in (
                ("Goblin Lackey", [1, 1, 1]),           # Goblin creature, {R}
                ("Goblin Recruiter", [0, 1, 1]),        # Goblin creature, {1}{R}
                ("Pashalik Mons", [0, 0, 1]),           # legendary Goblin creature, {2}{R}
                ("Conspicuous Snoop", [0, 0, 0]),       # Goblin creature, {R}{R}
                ("Harmonic Prodigy", [0, 0, 0]),        # Human creature, {1}{R}
                ("Boggart Shenanigans", [0, 0, 0]),     # Kindred Enchantment, a Goblin, {2}{R}
                # {2}{R}, an enchantment by its front face, a Goblin creature by its back
                ("Fable of the Mirror-Breaker // Reflection of Kiki-Jiki", [0, 0, 0]),
                ("Goblin Bombardment", [0, 0, 0]),      # enchantment, {1}{R}
                ("Gamble", [0, 0, 0])):                 # sorcery, {R}
            with self.subTest(spell=spell):
                stats = held_game(["Cavern of Souls", "Kher Keep", "Buried Ruin", spell])
                self.assertEqual((turns(stats, "mana_by_turn", 3), games(stats, "castable_spell_by_turn", 3)),
                                 ([1, 2, 3], castable))

    def test_it_pays_no_red_for_a_payoff(self):
        # T1: the Mountain pays Expedite {R}. T2: its {R} pays Crimson Wisps
        # {R}, and the Cavern's {C} pays no Ancestral Anger {R}, which the
        # Mountain pays on T3, the third payoff. T4: nothing left to cast.
        stats = held_game(["Mountain", "Cavern of Souls", "Expedite", "Crimson Wisps", "Ancestral Anger"])
        self.assertEqual((games(stats, "engine_ready_by_turn", 4), games(stats, "castable_spell_by_turn", 4)),
                         ([0, 0, 1, 1], [1, 1, 1, 0]))

    def test_a_land_that_makes_red_for_any_spell_goes_down_before_it(self):
        # T1: the Mountain pays Expedite {R}. T2: the other land, untapped
        # beside a Mountain: {R}{R} pay Crimson Wisps {R} and Ancestral Anger
        # {R}, the third payoff. T3 the Cavern, nothing left to cast. (The
        # Cavern on T2: its {C} pays neither, and the third waits for T3.)
        for land in ("Arena of Glory", "Castle Embereth"):
            with self.subTest(land=land):
                stats = held_game(["Mountain", "Cavern of Souls", land, "Expedite", "Crimson Wisps", "Ancestral Anger"])
                self.assertEqual((games(stats, "engine_ready_by_turn", 3), games(stats, "castable_spell_by_turn", 3),
                                  turns(stats, "mana_by_turn", 3)), ([0, 1, 1], [1, 1, 0], [1, 2, 3]))

    def test_it_pays_zada_and_the_red_figure_counts_it(self):
        # T1: the Cavern pays Sol Ring {1}: {C}{C}, 2. T2: Cavern, Kher Keep
        # and the Ring, 4, the Cavern's the one {R}: Zada {3}{R}. Expedite {R},
        # an instant, is never castable; the Ring is, on T1.
        stats = held_game(["Cavern of Souls", "Kher Keep", "Sol Ring", "Expedite"])
        self.assertEqual((stats["commander_castable_turn"], turns(stats, "mana_by_turn", 3),
                          turns(stats, "r_by_turn", 3), games(stats, "castable_spell_by_turn", 3)),
                         ([2], [2, 4, 4], [1, 1, 1], [1, 0, 0]))

    def test_it_pays_generic_mana_before_a_mountain_does(self):
        # T1 the Mountain pays Expedite {R}. T2 the Cavern, 2, and Sol Ring
        # drawn: the Cavern's {C} pays it, and {R}{C}{C} Crimson Wisps {R}. T3
        # all four mana pay Zada. T4 Ancestral Anger {R}, the third payoff.
        # (The Mountain spent on the Ring: no {R} for the Wisps until T4, and
        # the third payoff on T5.)
        stats = held_game(["Mountain", "Cavern of Souls", "Expedite", "Crimson Wisps", "Ancestral Anger"],
                          [BLANK, "Sol Ring"])
        self.assertEqual((turns(stats, "mana_by_turn", 2), games(stats, "engine_ready_by_turn", 4)),
                         ([1, 3], [0, 0, 0, 1]))


class SpreeTests(unittest.TestCase):
    """Spree, "Choose one or more additional costs": a card with it is castable
    where any one of its modes can be paid. A Mountain makes {R}, Kher Keep and
    Buried Ruin {C}; the Mountains are played first."""

    def test_mountains_alone_pay_for_the_cheapest_mode_first(self):
        # Great Train Heist {R}, its modes {2}{R}, {2} and {R}: two mana.
        # Return the Favor {R}{R}, each of its two modes {1}: three.
        for spell, castable in (("Great Train Heist", [0, 1, 1]), ("Return the Favor", [0, 0, 1])):
            with self.subTest(spell=spell):
                self.assertEqual(games(held_game(["Mountain"] * 3 + [spell]), "castable_spell_by_turn", 3), castable)

    def test_blanks_before_the_lines_of_its_text_change_nothing(self):
        # No game reaches it: the text is broken by hand. Two mana, as above.
        name = "Great Train Heist"
        text = METADATA[name]["oracle_text"]
        for broken in (" " + text, "\n" + text, text.replace("\n", "\n  "), "\t" + text.replace("\n", "\n\t")):
            with self.subTest(text=broken[:9]), \
                    patch.dict(METADATA, {name: {**METADATA[name], "oracle_text": broken}}):
                self.assertEqual(games(held_game(["Mountain"] * 3 + [name]), "castable_spell_by_turn", 3), [0, 1, 1])

    def test_a_mode_that_is_not_the_cheapest_can_be_the_payable_one(self):
        # One {R} and two {C}: Great Train Heist's {2} mode, {2}{R} in all;
        # its {R} mode, {R}{R}, is never payable. Return the Favor, {1}{R}{R}
        # with either mode, takes two Mountains.
        keep, ruin = "Kher Keep", "Buried Ruin"
        for spell, lands, castable in (("Great Train Heist", ["Mountain", keep, ruin], [0, 0, 1]),
                                       ("Great Train Heist", [keep, ruin, "Mountain"], [0, 0, 1]),
                                       ("Great Train Heist", [keep, ruin, keep], [0, 0, 0]),
                                       ("Return the Favor", ["Mountain", "Mountain", keep], [0, 0, 1]),
                                       ("Return the Favor", ["Mountain", keep, ruin], [0, 0, 0])):
            with self.subTest(spell=spell, lands=lands):
                self.assertEqual(games(held_game([*lands, spell]), "castable_spell_by_turn", 3), castable)


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each card the module pays for (Sol
    Ring, Zada, a payoff), each the pool left plus the mana of what entered
    that turn. Total mana and {R} each take their own highest point; Zada,
    Hedron Grinder ({3}{R}) and a spell in the hand of that moment count as
    castable when one point pays for them. Card texts: Mountain "{T}: Add
    {R}."; Sol Ring {1}, "{T}: Add {C}{C}."; Siege-Gang Commander {3}{R}{R}.
    Sol Ring is the deck's one rock."""

    def test_lands_that_pay_for_a_rock_do_not_also_cast_the_commander(self):
        # The kept seven: two Mountains and five Siege-Gangs; turn 2 draws
        # Sol Ring. Turn 2: {R}{R} (point 0); one pays Sol Ring: {R}{C}{C},
        # 3: no point pays Zada's four; the board's end-of-turn four would
        # have.
        stats = pinned_game(["Mountain", "Mountain"] + [COSTLY] * 5, rest=[COSTLY] * 10 + ["Sol Ring", COSTLY])
        self.assertEqual((stats["mana_by_turn"][2][0], stats["commander_by_turn"][2]), (3, 0))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 3 (no land drop): two Mountains and Sol Ring, 4 at point 0,
        # which pays Zada.
        stats = pinned_game(["Mountain", "Mountain"] + [COSTLY] * 5, rest=[COSTLY] * 10 + ["Sol Ring", COSTLY])
        self.assertEqual((stats["mana_by_turn"][3][0], stats["commander_by_turn"][3]), (4, 1))

    def test_sol_ring_cast_this_turn_casts_the_commander_and_raises_the_total(self):
        # The kept seven: three Mountains and four Siege-Gangs; turn 3 draws
        # Sol Ring. Turn 3: {R}{R}{R} (point 0); one pays Sol Ring:
        # {R}{R}{C}{C}, 4, which pays Zada. {R} is read at its own highest
        # point, point 0: 3.
        stats = pinned_game(["Mountain"] * 3 + [COSTLY] * 4, rest=[COSTLY] * 9 + ["Sol Ring", COSTLY, COSTLY])
        self.assertEqual((stats["mana_by_turn"][3][0], stats["r_by_turn"][3][0],
                          [stats["commander_by_turn"][t] for t in (2, 3)]), (4, 3, [0, 1]))


class LandTableTests(unittest.TestCase):
    """A land with no entry stops the run (owner decision 2, 2026-11-30).
    Every land of the deck is played through the run by the mana-table guard
    (tests/test_mana_simulation_tables.py), Valakut Awakening // Valakut
    Stoneforge as its land face included."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land with a Land type line at the bottom of the library,
        # under thirteen fillers: the seven and ten draws never reach it. The
        # run stops on it all the same, naming the card and the module.
        made_up = "Made-up Test Land"
        metadata = dict(METADATA, **{made_up: {"type_line": "Land", "cmc": 0, "mana_cost": ""}})
        with self.assertRaisesRegex(ValueError, f"mana_simulation_zada_hedron_grinder.*{made_up}"):
            pinned_game(["Mountain"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)


if __name__ == "__main__":
    unittest.main()
