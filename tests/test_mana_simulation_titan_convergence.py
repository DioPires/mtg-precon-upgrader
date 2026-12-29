"""scripts/mana_simulation_titan_convergence.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json,
2026-12-02): Darksteel Monolith costs {8} and reads "Indestructible / Once
each turn, you may pay {0} rather than pay the mana cost for a colorless spell
you cast from your hand.": it adds no mana, so it is no mana rock. Sol Ring
{1} adds {C}{C}. Wastes adds {C}.

The land and rock readings (data/card-metadata.json and
tests/fixtures/goldfish_mana.json, 2026-12-21): Ancient Tomb "{T}: Add
{C}{C}."; Mirrorpool "This land enters tapped. / {T}: Add {C}."; Worn
Powerstone {3} "This artifact enters tapped. / {T}: Add {C}{C}."; Extraplanar
Lens {3} "When this artifact enters, you may exile target land you control. /
Whenever a land with the same name as the exiled card is tapped for mana, its
controller adds one mana of any type that land produced."; Shrine of the
Forsaken Gods "{T}: Add {C}{C} ... Activate only if you control seven or more
lands."; Eye of Ugin has no mana ability; Scorched Ruins "{T}: Add
{C}{C}{C}{C}."; Eldrazi Temple's {C}{C} (restricted to Eldrazi; only Ugin, Eye
of the Storms is refused its second {C}, tests/test_mana_simulation_mana_cards.py)
and Ugin's Labyrinth's {C}{C} are read in full, as the module's notes state.
"""

import dataclasses
import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_titan_convergence")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
MONOLITH = "Darksteel Monolith"
FILLER = "Not of This World"   # an instant: never a land drop or a mana card here
DECKLIST = sim.build_decklist(json.loads(
    (ROOT / "data" / "commanders" / "titan-convergence" / "deck.json").read_text()))


def game_on_a_board(library=(FILLER,)):
    """A game of the deck with no hand dealt, for a test that plays one turn
    on a board of its own."""
    return sim.GameState(list(library), sim.ENGINE.cards_of(DECKLIST, METADATA, set(sim.DECK.lands)))


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def mana(stats, turns):
    return [stats["mana_by_turn"][t][0] for t in range(1, turns + 1)]


class DarksteelMonolithTests(unittest.TestCase):
    """Darksteel Monolith is a mana value 8 spell to this module, never a
    mana source: the mulligan does not count it, the classification puts it
    among the spells, and a turn does not cast it as a rock."""

    def test_it_is_classified_as_a_spell(self):
        classified = sim.classify_cards([MONOLITH, "Sol Ring", "Wastes"], METADATA)
        self.assertEqual((MONOLITH in classified["spells"], MONOLITH in classified["rocks"],
                          "Sol Ring" in classified["rocks"]), (True, False, True))

    def test_the_mulligan_does_not_count_it_as_a_source(self):
        # One Wastes and the Monolith: one mana source, so the hand is
        # mulliganed, twice, as each deal is the same; one Wastes and Sol
        # Ring: two, so it is kept.
        found = [dict(pinned_game(["Wastes", card] + [FILLER] * 5)["mulligan_attempts"])
                 for card in (MONOLITH, "Sol Ring")]
        self.assertEqual(found, [{2: 1}, {0: 1}])

    def test_a_turn_never_casts_it_as_a_rock(self):
        # Eight Wastes, one a turn, and the Monolith ({8}) in the hand from the
        # start; each other card is Emrakul ({13}). From turn 8 on eight mana
        # pay for it, and it is in the hand, castable, turn after turn; as a
        # rock it would leave the hand and be no castable spell.
        stats = pinned_game(["Wastes"] * 6 + [MONOLITH], rest=[COSTLY] * 10 + ["Wastes"] * 2)
        self.assertEqual((mana(stats, 10), [stats["castable_spell_by_turn"][t] for t in range(1, 11)]),
                         ([1, 2, 3, 4, 5, 6, 7, 8, 8, 8], [0] * 7 + [1] * 3))


class LandAndRockReadingTests(unittest.TestCase):
    """The rows of the mana-table fix (owner-approved 2026-11-30), each
    through one pinned game of run_simulation: mana_by_turn is the turn's
    highest point (stage 3 of the spendable-mana plan): after the land drop,
    or after a card paid for, the mana left plus what entered that turn
    makes."""

    def test_ancient_tomb_makes_two_and_is_played_as_a_two_mana_land(self):
        # The kept seven: Ancient Tomb, Wastes and five fillers. Ancient Tomb
        # ({C}{C}) ranks with the two-mana lands, above Wastes: turn 1 it
        # makes 2; turn 2 adds the Wastes ({C}): 3.
        stats = pinned_game(["Ancient Tomb", "Wastes"] + [FILLER] * 5)
        self.assertEqual(mana(stats, 3), [2, 3, 3])

    def test_mirrorpool_makes_no_mana_the_turn_it_enters(self):
        # The kept seven: Mirrorpool, Eye of Ugin (no mana ability) and five
        # fillers. Turn 1: Mirrorpool, which enters tapped: 0. Turn 2: Eye of
        # Ugin; Mirrorpool's {C}: 1.
        stats = pinned_game(["Mirrorpool", "Eye of Ugin"] + [FILLER] * 5)
        self.assertEqual((mana(stats, 3), stats["tapped_land_turns"]), ([0, 1, 1], {1: 1, 2: 0}))

    def test_mirrorpool_counts_as_a_land_the_turn_it_enters(self):
        # The kept seven: five Wastes, Shrine of the Forsaken Gods and
        # Mirrorpool, played in that order (one a turn). Turn 7: Mirrorpool
        # enters tapped and is the seventh land, so Shrine makes {C}{C}: five
        # Wastes and the Shrine's two, 7. Turn 8: Mirrorpool's {C} too, 8.
        stats = pinned_game(["Wastes"] * 5 + ["Shrine of the Forsaken Gods", "Mirrorpool"])
        self.assertEqual(mana(stats, 8), [1, 2, 3, 4, 5, 6, 7, 8])

    def test_worn_powerstone_makes_no_mana_the_turn_it_is_cast(self):
        # The kept seven: three Wastes, Worn Powerstone and three fillers.
        # Turn 3: the three Wastes pay for the Powerstone ({3}), which enters
        # tapped: the board makes 3. Turn 4: its {C}{C} too, 5.
        stats = pinned_game(["Wastes"] * 3 + ["Worn Powerstone"] + [FILLER] * 3)
        self.assertEqual(mana(stats, 4), [1, 2, 3, 5])

    def test_extraplanar_lens_adds_nothing_when_no_wastes_was_exiled(self):
        # The kept seven: Scavenger Grounds, Reliquary Tower, Buried Ruin
        # (each {C}), Extraplanar Lens and three fillers; turn 4 draws a
        # Wastes. The Lens waits for two Wastes (OrderOfPlayTests) and one
        # comes: 3 on turn 3, and the Wastes adds {C} and nothing more: 4.
        stats = pinned_game(["Scavenger Grounds", "Reliquary Tower", "Buried Ruin", "Extraplanar Lens"]
                            + [FILLER] * 3,
                            rest=[FILLER] * 8 + ["Wastes", FILLER, FILLER, FILLER])
        self.assertEqual(mana(stats, 5), [1, 2, 3, 4, 4])

    def test_extraplanar_lens_doubles_the_other_wastes_once_one_is_exiled(self):
        # The kept seven: four Wastes, Extraplanar Lens and two fillers.
        # Turn 3: the three Wastes (3, point 0) pay for the Lens, which
        # exiles one (the module adds no mana for the Lens the turn it is
        # cast, a floor). Turn 4: a third Wastes; the three make {C} and one
        # more each: 6.
        stats = pinned_game(["Wastes"] * 4 + ["Extraplanar Lens"] + [FILLER] * 2)
        self.assertEqual(mana(stats, 4), [1, 2, 3, 6])


# A card of the deck ({13}) that is neither a land nor a mana card, and that
# no board of these games can cast.
COSTLY = "Emrakul, the Promised End"


def milestones(stats):
    """The turns Zhulodok (6 mana) and cascade readiness (7) were first
    reached in the one game. The exporter publishes Zhulodok from the by-turn
    count, which must be 0 before his first turn and 1 from it on, whatever
    the later turns make."""
    first, by_turn = stats["commander_castable_turn"], stats["commander_by_turn"]
    assert by_turn == {t: int(bool(first) and t >= first[0]) for t in range(1, 11)}, (first, by_turn)
    return first, stats["cascade_ready_turns"]


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each card the module pays for (a
    rock, an amplifier, Wayfarer's Bauble and its crack), each the mana
    left plus what entered that turn makes. Total mana is the highest point;
    Zhulodok, Void Gorger ({5}{C}: six mana, all colourless here), cascade
    readiness (seven) and a spell in the hand count when one point reaches
    them. The module has no colours, so no colour figure. Card texts:
    Wastes "{T}: Add {C}."; Thran Dynamo {4}, "{T}: Add {C}{C}{C}."; Sol
    Ring {1}, "{T}: Add {C}{C}."; Mana Vault {1}, "doesn't untap during your
    untap step", "{T}: Add {C}{C}{C}." (HeldManaTests); Worn Powerstone {3}, "This artifact enters tapped." and
    "{T}: Add {C}{C}."; Mind Stone {2}, "{T}: Add {C}."; Thought Vessel {2},
    "{T}: Add {C}."; Lightning Greaves {2}; Titan's Presence {3}; Emrakul,
    the Promised End {13}."""

    def dynamo_game(self):
        # The kept seven: four Wastes and three Emrakuls; turn 4 draws Thran
        # Dynamo, turn 5 a fifth Wastes.
        return pinned_game(["Wastes"] * 4 + [COSTLY] * 3,
                           rest=[COSTLY] * 7 + ["Wastes", "Thran Dynamo", COSTLY, COSTLY, COSTLY])

    def test_lands_that_pay_for_a_rock_do_not_count_beside_it(self):
        # Turn 4: four Wastes (4, point 0) pay Thran Dynamo, which adds
        # {C}{C}{C}: 3. Highest point 4, not the seven the board makes at
        # the end of the turn; neither milestone that turn.
        stats = self.dynamo_game()
        self.assertEqual((mana(stats, 4)[3], 4 in milestones(stats)[0]), (4, False))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 5: five Wastes and the Dynamo, 8 at point 0: Zhulodok and
        # cascade readiness on turn 5.
        stats = self.dynamo_game()
        self.assertEqual((mana(stats, 5)[4], milestones(stats)), (8, ([5], [5])))

    def test_sol_ring_cast_this_turn_casts_the_commander(self):
        # The kept seven: five Wastes and two Emrakuls; turn 5 draws Sol
        # Ring. Turn 5: five Wastes (point 0); one pays Sol Ring, which adds
        # {C}{C}: 6, Zhulodok's six. Turn 6 (no land drop): five Wastes and
        # Sol Ring, 7: cascade readiness.
        stats = pinned_game(["Wastes"] * 5 + [COSTLY] * 2,
                            rest=[COSTLY] * 7 + ["Sol Ring", COSTLY, COSTLY, COSTLY, COSTLY])
        self.assertEqual((mana(stats, 6)[4:], milestones(stats)), ([6, 7], ([5], [6])))

    def test_mana_vault_spent_on_the_turn_it_is_cast_is_gone_on_the_next(self):
        # The kept seven: five Wastes and two Emrakuls; turn 5 draws Mana
        # Vault. Turn 5: five Wastes (point 0); one pays the Vault, which
        # adds {C}{C}{C}: 7, Zhulodok and cascade readiness. That is the first
        # turn with Zhulodok's six, so the Vault's mana is spent. Turn 6 (no
        # land drop): it does not untap: 5.
        stats = pinned_game(["Wastes"] * 5 + [COSTLY] * 2,
                            rest=[COSTLY] * 7 + ["Mana Vault", COSTLY, COSTLY, COSTLY, COSTLY])
        self.assertEqual((mana(stats, 6)[4:], milestones(stats)), ([7, 5], ([5], [5])))

    def test_worn_powerstone_counts_from_the_next_turn(self):
        # The kept seven: four Wastes and three Emrakuls; turn 4 draws Worn
        # Powerstone, turn 5 a fifth Wastes. Turn 4: four Wastes (4, point 0)
        # pay three for the Powerstone, which enters tapped: 1. Turn 5: five
        # Wastes and its {C}{C}, 7: Zhulodok and cascade readiness.
        stats = pinned_game(["Wastes"] * 4 + [COSTLY] * 3,
                            rest=[COSTLY] * 7 + ["Wastes", "Worn Powerstone", COSTLY, COSTLY, COSTLY])
        self.assertEqual((mana(stats, 5)[3:], milestones(stats)), ([4, 7], ([5], [5])))

    def test_worn_powerstone_entering_tapped_leaves_too_little_for_the_next_rock(self):
        # The kept seven: three Wastes, Mind Stone, Worn Powerstone and two
        # Emrakuls; turn 3 draws Thought Vessel. Turn 2: two Wastes pay Mind
        # Stone. Turn 3: three Wastes and Mind Stone (4) pay the Powerstone
        # ({3}), which enters tapped: 1 left, short of the Vessel ({2}).
        # Turn 4 (no land drop): three Wastes, Mind Stone and the
        # Powerstone's {C}{C}, 6. (A Powerstone that made mana the turn it
        # was cast would have paid for the Vessel on turn 3: 7 on turn 4.)
        stats = pinned_game(["Wastes"] * 3 + ["Mind Stone", "Worn Powerstone"] + [COSTLY] * 2,
                            rest=[COSTLY] * 9 + ["Thought Vessel", COSTLY, COSTLY])
        self.assertEqual(mana(stats, 4), [1, 2, 4, 6])

    def test_lands_that_pay_for_a_rock_do_not_also_make_a_spell_castable(self):
        # The kept seven: two Wastes, Mind Stone, Titan's Presence ({3}) and
        # three Emrakuls. Turn 2: {C}{C} (point 0) pay Mind Stone, which adds
        # {C}: neither point pays the Presence. Turn 3 (no land drop): two
        # Wastes and Mind Stone do.
        stats = pinned_game(["Wastes", "Wastes", "Mind Stone", "Titan's Presence"] + [COSTLY] * 3,
                            rest=[COSTLY] * 12)
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 0, 1])

    def test_sol_ring_cast_this_turn_makes_a_spell_castable(self):
        # The kept seven: Wastes, Sol Ring, one spell and four Emrakuls. Turn
        # 1: the Wastes pays Sol Ring: {C}{C}, 2, pays Lightning Greaves
        # ({2}) but not Titan's Presence ({3}).
        found = {}
        for spell in ("Lightning Greaves", "Titan's Presence"):
            stats = pinned_game(["Wastes", "Sol Ring", spell] + [COSTLY] * 4, rest=[COSTLY] * 12)
            found[spell] = (mana(stats, 1), stats["castable_spell_by_turn"][1])
        self.assertEqual(found, {"Lightning Greaves": ([2], 1), "Titan's Presence": ([2], 0)})


class GemstoneCavernsMonumentTests(unittest.TestCase):
    """Gemstone Caverns "If this card is in your opening hand and you're not
    the starting player, you may begin the game with Gemstone Caverns on the
    battlefield with a luck counter on it. If you do, exile a card from your
    hand. / {T}: Add {C}. If Gemstone Caverns has a luck counter on it, instead
    add one mana of any color."; Forsaken Monument {5} "Whenever you tap a
    permanent for {C}, add an additional {C}." With its luck counter the
    Caverns is tapped for a colour, never for {C}, so the Monument adds
    nothing to it. (Corrected 2026-12-29: the module added one.)"""

    SEVEN = ["Gemstone Caverns", COSTLY] + ["Wastes"] * 4 + ["Forsaken Monument"]

    def test_the_monument_adds_nothing_to_a_caverns_with_its_luck_counter(self):
        # Not the starting player: the Caverns begins on the battlefield and
        # Emrakul is exiled. Turns 1 to 4: a Wastes each beside it, 2, 3, 4
        # and 5; turn 4's five pay the Monument. Turn 5: four Wastes, {C}{C}
        # each, and the Caverns' one mana of a colour: 9.
        with patch.object(sim.random, "random", return_value=0.0):
            stats = pinned_game(self.SEVEN)
        self.assertEqual(mana(stats, 6), [2, 3, 4, 5, 9, 9])

    def test_the_monument_adds_one_to_a_caverns_played_from_the_hand(self):
        # The starting player: the Caverns stays in the hand, is played as a
        # land and has no luck counter, so it taps for {C}. Turn 5: five
        # lands pay the Monument. Turn 6: five lands, {C}{C} each: 10.
        with patch.object(sim.random, "random", return_value=0.99):
            stats = pinned_game(self.SEVEN)
        self.assertEqual(mana(stats, 6), [1, 2, 3, 4, 5, 10])


class WayfarersBaubleTests(unittest.TestCase):
    """Wayfarer's Bauble {1} "{2}, {T}, Sacrifice this artifact: Search your
    library for a basic land card, put that card onto the battlefield tapped,
    then shuffle." The Wastes it puts onto the battlefield comes out of the
    library: with none there, nothing does. (Corrected 2026-12-29: the module
    added a Wastes without looking at the library.) It is cast on turn 1 and
    cracked on turn 2, and the Wastes makes mana from turn 3."""

    def test_the_wastes_it_finds_makes_mana_from_the_next_turn(self):
        # The kept seven: three Wastes, the Bauble, three fillers; a Wastes at
        # the library's bottom. Turn 3: three Wastes and the one found, 4.
        stats = pinned_game(["Wastes"] * 3 + ["Wayfarer's Bauble"] + [FILLER] * 3, rest=["Wastes"] + [FILLER] * 11)
        self.assertEqual(mana(stats, 4), [1, 2, 4, 4])

    def test_it_finds_nothing_in_a_library_with_no_basic_land(self):
        # The same hand over a library whose one land, Blast Zone (no basic
        # land), is at its bottom: the three lands of the hand and no more.
        stats = pinned_game(["Wastes"] * 3 + ["Wayfarer's Bauble"] + [FILLER] * 3,
                            rest=["Blast Zone"] + [FILLER] * 11)
        self.assertEqual(mana(stats, 4), [1, 2, 3, 3])

    def test_with_no_basic_land_to_find_it_is_not_cracked(self):
        # Non-e2e: a game's record holds each turn's highest point, which is
        # before the crack, so no game shows a Bauble cracked for nothing.
        # One turn: three Wastes and the Bauble out, Blast Zone (no basic
        # land) and a filler the library, the filler drawn. The Bauble stays
        # on the battlefield and the one point is the three Wastes' 3 mana,
        # none of it spent.
        state = game_on_a_board(["Blast Zone", FILLER])
        state.battlefield_lands = ["Wastes"] * 3
        state.battlefield_baubles = ["Wayfarer's Bauble"]
        state.play_turn()
        self.assertEqual((state.battlefield_baubles, [available for available, _ in state.points]),
                         (["Wayfarer's Bauble"], [3]))

    def test_the_wastes_it_finds_is_not_drawn_later(self):
        # The kept seven: two Wastes, the Bauble, four fillers; the library's
        # one Wastes is turn 4's draw. Turn 2 finds it: turn 3 makes 3, and
        # turn 4 draws a filler, not a fourth land.
        stats = pinned_game(["Wastes"] * 2 + ["Wayfarer's Bauble"] + [FILLER] * 4,
                            rest=[FILLER] * 8 + ["Wastes"] + [FILLER] * 3)
        self.assertEqual(mana(stats, 5), [1, 2, 3, 3, 3])

    def test_the_wastes_it_finds_is_no_tapped_land_drop(self):
        # Turn 1: Ancient Tomb, played untapped, casts Sol Ring: 1 and 2. They
        # cast and crack the Bauble; its Wastes enters tapped, but was not
        # played. Turn 2: the Tomb, the Ring and the Wastes, 5; no land.
        stats = pinned_game(["Ancient Tomb", "Sol Ring", "Wayfarer's Bauble"] + [COSTLY] * 4,
                            rest=["Wastes"] + [COSTLY] * 11)
        self.assertEqual((mana(stats, 2), stats["tapped_land_turns"]), ([3, 5], {1: 0, 2: 0}))

    def test_the_mulligan_counts_it_as_a_source(self):
        # One Wastes beside the Bauble: two sources, the first hand is kept.
        # Beside a filler in its place: one, and both mulligans are taken.
        found = [dict(pinned_game(["Wastes", card] + [FILLER] * 5)["mulligan_attempts"])
                 for card in ("Wayfarer's Bauble", FILLER)]
        self.assertEqual(found, [{0: 1}, {2: 1}])

    def test_it_takes_the_wastes_nearest_the_librarys_bottom(self):
        # The library is not shuffled after a search (the module's notes), so
        # which Wastes is taken is a choice: the last one the game would
        # draw. The same hand, a Wastes at the bottom and one as turn 4's
        # draw: turn 3 makes 3 and turn 4, which still draws a land, 4.
        stats = pinned_game(["Wastes"] * 2 + ["Wayfarer's Bauble"] + [FILLER] * 4,
                            rest=["Wastes"] + [FILLER] * 7 + ["Wastes"] + [FILLER] * 3)
        self.assertEqual(mana(stats, 5), [1, 2, 3, 4, 4])


class HeldManaTests(unittest.TestCase):
    """Mana Vault {1} "This artifact doesn't untap during your untap step. ...
    {T}: Add {C}{C}{C}." and Basalt Monolith {3}, the same with "{3}: Untap
    this artifact.": neither has to be tapped on the turn it is cast. Owner
    decisions 2026-12-29: the three mana are kept until used, and counted
    once, as spent on the first turn the deck has six mana (Zhulodok, Void
    Gorger's cost). A cost is paid with the other sources first, and a rock
    tapped for a part of a cost keeps nothing. Mind Stone {2} {C}; Sol Ring
    {1} {C}{C}. No land is drawn: the lands are the opening hand's Wastes."""

    def game(self, seven, draws=()):
        return pinned_game(seven, rest=[COSTLY] * (12 - len(draws)) + list(reversed(draws)))

    def test_an_unused_vault_is_kept_until_the_turn_with_six_mana(self):
        # Turn 1: a Wastes pays the Vault, 3. Turn 2: two Wastes and the
        # Vault, 5. Turn 3: three and the Vault, 6: Zhulodok, and the Vault is
        # spent. Turn 4: three Wastes.
        stats = self.game(["Wastes"] * 3 + ["Mana Vault"] + [COSTLY] * 3)
        self.assertEqual((mana(stats, 5), milestones(stats)), ([3, 5, 6, 3, 3], ([3], [])))

    def test_an_unused_monolith_is_kept_until_the_turn_with_six_mana(self):
        # Turn 3: three Wastes pay the Monolith, 3. Turn 4: four Wastes and
        # the Monolith, 7: both milestones, and it is spent. Turn 5: four.
        stats = self.game(["Wastes"] * 4 + ["Basalt Monolith"] + [COSTLY] * 2)
        self.assertEqual((mana(stats, 6), milestones(stats)), ([1, 2, 3, 7, 4, 4], ([4], [4])))

    def test_a_vault_tapped_for_a_rock_is_not_kept(self):
        # Turn 1: the Wastes pays the Vault, 3; the Vault pays Sol Ring's {1}
        # and its two left with the Ring's two make 4. Turn 2: two Wastes and
        # the Ring, 4; turn 3: 5.
        stats = self.game(["Wastes"] * 3 + ["Mana Vault", "Sol Ring"] + [COSTLY] * 2)
        self.assertEqual(mana(stats, 4), [4, 4, 5, 5])

    def test_the_other_sources_pay_first(self):
        # Turn 2: two Wastes pay the Mind Stone just drawn, and the Vault is
        # kept: 5 before it, 4 after. Turn 3: three Wastes, the Stone and the
        # Vault, 7: spent. Turn 4: 4.
        stats = self.game(["Wastes"] * 3 + ["Mana Vault"] + [COSTLY] * 3, [COSTLY, "Mind Stone"])
        self.assertEqual(mana(stats, 4), [3, 5, 7, 4])

    def test_a_vault_cast_after_the_deck_has_had_six_mana_is_spent_that_turn(self):
        # Turn 6: six Wastes, 6. Turn 7 draws the Vault: 6 - 1 + 3 = 8, a turn
        # with six mana. Turn 8: 6.
        stats = self.game(["Wastes"] * 6 + [COSTLY], [COSTLY] * 6 + ["Mana Vault"])
        self.assertEqual(mana(stats, 8), [1, 2, 3, 4, 5, 6, 8, 6])

    def test_a_vault_and_a_monolith_held_together_are_spent_together(self):
        # Turn 1: Ancient Tomb ({C}{C}) pays the Vault: 1 and 3. Turn 2: the
        # Tomb, a Wastes and the Vault, 6, and the Monolith just drawn, paid
        # by the two lands, leaves the Vault and itself: 6. Turn 3: 4, and no
        # more on any later turn; Zhulodok, payable on turn 2, stays counted.
        stats = self.game(["Ancient Tomb"] + ["Wastes"] * 2 + ["Mana Vault"] + [COSTLY] * 3,
                          [COSTLY, "Basalt Monolith"])
        self.assertEqual((mana(stats, 10), list(stats["commander_by_turn"].values())),
                         ([4, 6, 4, 4, 4, 4, 4, 4, 4, 4], [0, 1, 1, 1, 1, 1, 1, 1, 1, 1]))


MONOLITH_AND_MONUMENT = ["Basalt Monolith", "Forsaken Monument"]


class MonolithLoopTests(unittest.TestCase):
    """Basalt Monolith {3} "This artifact doesn't untap during your untap
    step. / {T}: Add {C}{C}{C}. / {3}: Untap this artifact."; Forsaken
    Monument {5} "Whenever you tap a permanent for {C}, add an additional
    {C}." With both out the Monolith makes four for three, without limit: any
    amount, once it is untapped or three mana are there to untap it; a land or
    rock not yet tapped when the Monument enters makes its extra {C} that
    turn. Owner decision 2026-12-29: every card in the hand and the commander
    (Zhulodok, Void Gorger, 6) are then payable, and the turn's mana is what
    pays for them, each cost counted once, or the board's own mana where that
    is more. The commander is cast on the first turn he is payable and not
    paid for again. A spell paid for goes on counting as castable, as every
    spell the module does not play does. In the games that cast the Monolith
    on turn 3, turn 4 has its three mana and four lands', 7, which pay for the
    commander if nothing else (HeldManaTests).

    Every land below but Ancient Tomb ({C}{C}) is a Wastes ({C}; {C}{C} with
    the Monument out), and each game has a land for every turn it reads."""

    def game(self, seven, draws):
        """One pinned game: ``draws`` are the draws of turns 1, 2, ..., then
        Wastes to the library's bottom."""
        return pinned_game(seven, rest=["Wastes"] * (12 - len(draws)) + list(reversed(draws)))

    def castable(self, stats, turns):
        return [stats["castable_spell_by_turn"][t] for t in range(1, turns + 1)]

    def test_the_pair_casts_the_hand_and_the_commander_once(self):
        # Titan's Presence ({3}) and Not of This World ({7}) are drawn on
        # turns 1 and 2. Turn 3 casts the Monolith. Turn 4: it and two of the
        # four Wastes pay the Monument; the other two, not yet tapped, make
        # two each and untap it: the Monument, the two spells and the
        # commander, 5 + 3 + 7 + 6 = 21. Turns 5 and 6, with nothing new to
        # pay for: five Wastes, 10, and the Monolith's one tap, 4; then 12 and
        # 4. Turn 7 draws Emrakul, 13 (more than 18 with the spells of turn 4
        # or the commander counted again): 14 and 4, 18. Turn 8: 16 and 4.
        stats = self.game(["Wastes"] * 5 + MONOLITH_AND_MONUMENT,
                          ["Titan's Presence", FILLER] + ["Wastes"] * 4 + [COSTLY])
        self.assertEqual(mana(stats, 8), [1, 2, 3, 21, 14, 16, 18, 20])

    def test_a_spell_the_board_cannot_pay_for_is_payable_and_stays_so(self):
        # Emrakul ({13}) is drawn on turn 1. Turn 4: the board makes 7; the
        # loop pays the Monument's 5, 13 and the commander's 6, 24. Turns 5 to
        # 7: Emrakul still counts as castable and is not paid for again: five,
        # six and seven Wastes at two each and the Monolith's 4.
        stats = self.game(["Wastes"] * 5 + MONOLITH_AND_MONUMENT, [COSTLY])
        self.assertEqual((mana(stats, 7), self.castable(stats, 7)),
                         ([1, 2, 3, 24, 14, 16, 18], [0, 0, 0, 1, 1, 1, 1]))

    def test_the_commander_payable_on_an_earlier_turn_is_not_paid_for_again(self):
        # Turn 4's 7 cast the commander and tap the Monolith. Turn 8: eight
        # Wastes, 8, pay the Monument just drawn, and the three left untap the
        # Monolith: the loop has the Monument's 5 alone to pay (with the
        # commander, 11). Turn 9: nine Wastes, 18, and the Monolith's 4: 22.
        stats = self.game(["Wastes"] * 6 + ["Basalt Monolith"], ["Wastes"] * 7 + ["Forsaken Monument"])
        self.assertEqual(mana(stats, 9), [1, 2, 3, 7, 5, 6, 7, 8, 22])

    def test_two_wastes_left_untapped_by_the_monument_start_the_loop(self):
        # Turn 7: five of seven Wastes pay the Monument just drawn; the two
        # others make two each, 4, and untap the Monolith, tapped since turn
        # 4. Turn 8: eight Wastes, 16, and the Monolith's 4 (16 had the loop
        # not run on turn 7).
        stats = self.game(["Wastes"] * 6 + ["Basalt Monolith"], ["Wastes"] * 6 + ["Forsaken Monument"])
        self.assertEqual(mana(stats, 9), [1, 2, 3, 7, 5, 6, 7, 20, 22])

    def test_one_wastes_left_untapped_by_the_monument_does_not(self):
        # Turn 6: one of six Wastes is left and makes two, short of the {3}.
        # Turn 7: seven Wastes, 14, untap the Monolith, which made nothing
        # before that. Turn 8: 16 and 4.
        stats = self.game(["Wastes"] * 6 + ["Basalt Monolith"], ["Wastes"] * 5 + ["Forsaken Monument"])
        self.assertEqual(mana(stats, 8), [1, 2, 3, 7, 5, 6, 14, 20])

    def test_two_mana_left_over_by_tapped_sources_do_not(self):
        # Turn 3: Scorched Ruins ({C}{C}{C}{C}), for the two Wastes, casts the
        # Monolith, and one and the Monolith's three cast Thran Dynamo ({4},
        # {C}{C}{C}): 4. Turn 4 draws the Monument: the Ruins and the Dynamo,
        # 7, must both be tapped for its 5, and the two left are no source's:
        # no loop, and Emrakul is not payable. Turn 5: 5 and 4 untap the
        # Monolith: the six copies of Emrakul in the hand, 78.
        stats = pinned_game(["Wastes"] * 2 + ["Scorched Ruins", "Basalt Monolith", "Thran Dynamo", COSTLY, COSTLY],
                            rest=[COSTLY] * 8 + ["Forsaken Monument"] + [COSTLY] * 3)
        self.assertEqual((mana(stats, 5), self.castable(stats, 5)), ([1, 2, 4, 7, 78], [0, 0, 0, 0, 1]))

    def test_what_makes_an_extra_mana_on_the_monuments_cast_turn(self):
        # Non-e2e: a game's record holds each turn's highest point, which is
        # before the Monument is paid for. One turn each, the points before
        # and after it. The land and rocks already out make 7 or 8: 2 or 3 are
        # left, and each source that could still be untapped makes one more.
        ruins, dynamo = "Scorched Ruins", "Thran Dynamo"
        cases = (
            # Two of seven Wastes.
            ("untapped", ["Wastes"] * 7, [], [], False, [7, 4]),
            # Ancient Tomb ({C}{C}) makes one more, not two.
            ("one tap for two", ["Ancient Tomb", ruins], ["Mind Stone"], [], False, [7, 3]),
            # The Ruins and the Dynamo were both tapped.
            ("tapped", [ruins], [dynamo], [], False, [7, 2]),
            # Eye of Ugin has no mana ability.
            ("no mana", [ruins, "Eye of Ugin"], [dynamo], [], False, [7, 2]),
            # Mirrorpool is this turn's land: "This land enters tapped."
            ("entered tapped", [ruins], [dynamo], ["Mirrorpool"], False, [7, 2]),
            # Gemstone Caverns with its luck counter makes a colour, not {C}.
            ("a colour", ["Gemstone Caverns"], [dynamo, dynamo], [], True, [7, 2]),
            # The same Caverns without the counter makes {C}: one more.
            ("{C}", ["Gemstone Caverns"], [dynamo, dynamo], [], False, [7, 3]),
            # Mana Vault, tapped on an earlier turn, does not untap.
            ("a spent rock", [ruins, ruins], ["Mana Vault"], [], False, [8, 3]),
        )
        for label, lands, rocks, hand, lucky, points in cases:
            with self.subTest(label):
                state = game_on_a_board()
                state.battlefield_lands, state.battlefield_rocks = list(lands), list(rocks)
                state.hand, state.caverns_lucky = ["Forsaken Monument", *hand], lucky
                state.play_turn()
                self.assertEqual([available for available, _ in state.points], points)

    def test_an_unspent_monolith_starts_the_loop_with_one_other_mana(self):
        # Turn 1: a Wastes casts Sol Ring, 2. Turn 2: two Wastes and the Ring
        # cast the Monolith: 1 and its 3. Turn 3: the Wastes, Ancient Tomb
        # and the Ring, 6, pay the Monument; a Wastes is left, now two, and
        # the Monolith, not yet tapped, makes four: the Monument's 5,
        # Emrakul's 13, Not of This World's 7 and the commander's 6, 31. Turn
        # 4: the Tomb 3, three Wastes 6, the Ring 3 and the Monolith 4: 16.
        stats = self.game(["Wastes"] * 2 + ["Sol Ring", COSTLY, FILLER] + MONOLITH_AND_MONUMENT,
                          ["Wastes", "Wastes", "Ancient Tomb"])
        self.assertEqual(mana(stats, 4), [2, 4, 31, 16])

    def test_the_monolith_cast_beside_the_monument_starts_the_loop_at_once(self):
        # Turn 5 casts the Monument and draws Emrakul. Turn 6: six Wastes,
        # 12, cast the Monolith just drawn, which enters untapped: its 3,
        # Emrakul's 13 and the commander's 6, 22. Turn 7: seven Wastes, 14,
        # and the Monolith's 4: 18.
        stats = self.game(["Wastes"] * 6 + ["Forsaken Monument"],
                          ["Wastes"] * 4 + [COSTLY, "Basalt Monolith"])
        self.assertEqual((mana(stats, 7), self.castable(stats, 7)),
                         ([1, 2, 3, 4, 5, 22, 18], [0, 0, 0, 0, 0, 1, 1]))

    def test_cascade_is_ready_on_a_loop_turn_that_records_six_mana(self):
        # Turn 1: Ancient Tomb casts Mana Vault: 1 and 3. Turn 2: the Tomb, a
        # Wastes and the Vault, 6, Zhulodok's; they cast the Monument. Turn 3:
        # the Tomb 3 and the Wastes 2; Mirrorpool enters tapped (Scorched
        # Ruins, for both lands, would make their 5 again and wait). They cast
        # the Monolith just drawn: 2 and its 4, six, start the loop, which pays
        # {1} each for the Top and the Key, 5 with the Monolith: the turn
        # records six and has any amount, cascade's seven included.
        stats = self.game(["Ancient Tomb", "Wastes", "Mana Vault", "Forsaken Monument", "Mirrorpool",
                           "Eye of Ugin", "Scorched Ruins"],
                          ["Sensei's Divining Top", "Voltaic Key", "Basalt Monolith"])
        self.assertEqual((mana(stats, 3), milestones(stats)), ([4, 6, 6], ([2], [3])))

    def test_ugin_paid_for_by_the_loop_makes_his_mana_from_the_next_turn(self):
        # The game above with Ugin ({7}; his 0 makes {C}{C}{C}) in place of
        # both spells. Turn 3: the board has the last Wastes' 2 and the
        # Monolith's 4 left, 6, short of his {7}: the loop pays 5 + 7 + 6 = 18.
        # Turn 4: 16 and his three, 19; paid for, he goes on counting as
        # castable.
        stats = self.game(["Wastes"] * 3 + ["Sol Ring", "Ugin, Eye of the Storms"] + MONOLITH_AND_MONUMENT,
                          ["Wastes", "Wastes", "Ancient Tomb"])
        self.assertEqual((mana(stats, 4), self.castable(stats, 4)), ([2, 4, 18, 19], [0, 0, 1, 1]))

    def test_ugin_drawn_on_a_loop_turn_is_paid_for_by_the_loop_too(self):
        # The loop runs from turn 4: 5 and the commander's 6. Turn 5 draws
        # Ugin: five Wastes and the Monolith, 14, could pay for him. Turn 6:
        # 12, 4 and his three, 19, and he still counts as castable.
        stats = self.game(["Wastes"] * 5 + MONOLITH_AND_MONUMENT, ["Wastes"] * 4 + ["Ugin, Eye of the Storms"])
        self.assertEqual((mana(stats, 6), self.castable(stats, 6)), ([1, 2, 3, 11, 14, 19], [0, 0, 0, 0, 1, 1]))

    def test_a_bauble_is_cast_and_cracked_on_a_loop_turn(self):
        # Turn 4: the Monument's 5 and the commander's 6. Turn 5: five Wastes,
        # 10, and the Monolith's 4. Turn 6 draws the Bauble: its {1} and {2}
        # are less than 12 and 4. Turn 7: seven Wastes and the one found, 16,
        # and the Monolith's 4: 20.
        stats = self.game(["Wastes"] * 5 + MONOLITH_AND_MONUMENT, ["Wastes"] * 5 + ["Wayfarer's Bauble"])
        self.assertEqual(mana(stats, 7), [1, 2, 3, 11, 14, 16, 20])

    def test_the_monolith_alone_runs_no_loop(self):
        # Turn 3 casts it, turn 4 spends its three. It is not untapped later
        # for its {3} (the module's notes: a floor), and Emrakul ({13}) is
        # never castable.
        stats = self.game(["Wastes"] * 6 + ["Basalt Monolith"], [COSTLY])
        self.assertEqual((mana(stats, 8), self.castable(stats, 8)), ([1, 2, 3, 7, 5, 6, 7, 8], [0] * 8))

    def test_the_monument_alone_pays_for_no_more_than_the_board_makes(self):
        # Turn 5 casts it. Turn 6: six Wastes, 12, short of Emrakul's 13;
        # turn 7: 14.
        stats = self.game(["Wastes"] * 6 + ["Forsaken Monument"], [COSTLY])
        self.assertEqual((mana(stats, 7), self.castable(stats, 7)),
                         ([1, 2, 3, 4, 5, 12, 14], [0, 0, 0, 0, 0, 0, 1]))


class OrderOfPlayTests(unittest.TestCase):
    """The order a player takes, where the module took a worse one (owner
    decision 2026-12-29). Wastes, Scavenger Grounds, Reliquary Tower and
    Buried Ruin make {C}. No draw below is a card the board can cast unless
    the comment names it."""

    def game(self, seven, draws=(), bottom=()):
        return pinned_game(seven, rest=[*bottom, *[COSTLY] * (12 - len(draws)), *reversed(draws)])

    def test_an_urzas_land_is_played_first_beside_planar_nexus(self):
        # Planar Nexus is "every nonbasic land type", Mine and Power-Plant
        # included; Urza's Tower then makes {C}{C}{C}. Turn 1: the Nexus.
        # Turn 2: the Tower, 4. Turns 3 and 4: a Wastes each.
        stats = self.game(["Planar Nexus", "Wastes", "Wastes", "Urza's Tower"] + [COSTLY] * 3)
        self.assertEqual(mana(stats, 4), [1, 4, 5, 6])

    def test_the_third_urzas_land_is_played_before_ancient_tomb(self):
        # Turns 1 to 4: two Wastes, then the Tower and the Power Plant, one
        # each. Turn 5 draws Ancient Tomb ({C}{C}); the Mine completes the
        # three: 2 + 3 + 2 + 2 = 9. Turn 6: the Tomb, 11.
        stats = self.game(["Wastes", "Wastes", "Urza's Mine", "Urza's Power Plant", "Urza's Tower"] + [COSTLY] * 2,
                          [COSTLY] * 4 + ["Ancient Tomb"])
        self.assertEqual(mana(stats, 6), [1, 2, 3, 4, 9, 11])

    def test_a_bauble_is_cracked_on_the_turn_it_is_cast(self):
        # Wayfarer's Bauble {1}, "{2}, {T}, Sacrifice", is no creature: it can
        # be tapped at once. Turn 3 draws it and three Wastes pay both; the
        # Wastes it finds, at the library's bottom, enters tapped. Turn 4: 4.
        stats = self.game(["Wastes"] * 3 + [COSTLY] * 4, [COSTLY] * 2 + ["Wayfarer's Bauble"], ["Wastes"])
        self.assertEqual(mana(stats, 5), [1, 2, 3, 4, 4])

    def test_a_held_vault_is_not_tapped_to_cast_a_bauble(self):
        # Turn 1: a Wastes pays the Vault, 3; the Bauble waits. Turn 2: two
        # Wastes and the Vault, 5; a Wastes casts the Bauble. Turn 3: three
        # and the Vault, 6, and two Wastes crack the Bauble. Turn 4: 4.
        stats = self.game(["Wastes"] * 3 + ["Mana Vault", "Wayfarer's Bauble"] + [COSTLY] * 2, (), ["Wastes"])
        self.assertEqual((mana(stats, 4), milestones(stats)), ([3, 5, 6, 4], ([3], [])))

    def test_a_held_vault_is_not_tapped_to_crack_a_bauble(self):
        # Turn 2 draws the Bauble: one of two Wastes casts it, and the other
        # is short of the {2}. Turns 3 and 4 as above.
        stats = self.game(["Wastes"] * 3 + ["Mana Vault"] + [COSTLY] * 3, [COSTLY, "Wayfarer's Bauble"], ["Wastes"])
        self.assertEqual((mana(stats, 4), milestones(stats)), ([3, 5, 6, 4], ([3], [])))

    def test_the_loop_cracks_a_bauble_the_board_cannot(self):
        # Turns 1 and 2: the Nexus and a Wastes. Turn 3 draws Ancient Tomb: 4
        # cast the Monolith, 1 and 3. Turn 4: the Nexus, two Wastes and the
        # Tomb, 5, pay the Monument; the Monolith makes four and starts the
        # loop; three pay the Lens, which exiles a Wastes, and the last one
        # the Bauble just drawn. The loop cracks it: 5 + 3 + 1 + 2, Emrakul's
        # 13 and the commander's 6, 30. Turn 5: the Nexus 2, the Tomb 3, the
        # Wastes left and the one found 3 each, Buried Ruin 2 and the
        # Monolith 4: 17.
        stats = self.game(["Planar Nexus", "Wastes", "Wastes", "Basalt Monolith", "Extraplanar Lens",
                           "Forsaken Monument", COSTLY],
                          ["Buried Ruin", "Buried Ruin", "Ancient Tomb", "Wayfarer's Bauble", "Buried Ruin"],
                          ["Wastes"])
        self.assertEqual(mana(stats, 5), [1, 2, 4, 30, 17])

    def test_extraplanar_lens_waits_for_a_second_wastes(self):
        # Turn 3: a Wastes and two other lands could pay the Lens ({3}), which
        # would exile the only Wastes. Turn 4 draws the second: four lands
        # pay it and one Wastes is exiled. Turn 5 draws a third: two Wastes
        # at two each and the two other lands, 6.
        stats = self.game(["Wastes", "Scavenger Grounds", "Reliquary Tower", "Extraplanar Lens"] + [COSTLY] * 3,
                          [COSTLY] * 3 + ["Wastes", "Wastes"])
        self.assertEqual(mana(stats, 5), [1, 2, 3, 4, 6])

    def test_extraplanar_lens_is_never_cast_with_one_wastes(self):
        # The same hand, no other Wastes: the three lands stay.
        stats = self.game(["Wastes", "Scavenger Grounds", "Reliquary Tower", "Extraplanar Lens"] + [COSTLY] * 3)
        self.assertEqual(mana(stats, 5), [1, 2, 3, 3, 3])

    def test_a_lens_paid_for_by_the_loop_does_not_exile_the_only_wastes(self):
        # "You may exile target land you control." Turn 1: Ancient Tomb casts
        # Sol Ring, 3, which cast Basalt Monolith, 3. Turn 2: the Tomb, the
        # Wastes and the Ring, 5, and the Monolith, 8; the 5 cast Forsaken
        # Monument and the Monolith starts the loop: 5, the Lens 3, Emrakul 13
        # and the commander 6, 27. Turn 3 plays Scavenger Grounds: the Tomb 3,
        # the Wastes 2, the Grounds 2, the Ring 3 and the Monolith 4, 14.
        stats = self.game(["Ancient Tomb", "Wastes", "Sol Ring", COSTLY, "Extraplanar Lens"] + MONOLITH_AND_MONUMENT,
                          ["Buried Ruin", "Buried Ruin", "Scavenger Grounds"])
        self.assertEqual(mana(stats, 3), [3, 27, 14])

    def test_the_land_that_adds_the_most_mana_is_played_first(self):
        # The Nexus, then the Tower: 1, 4. Turn 3 draws Urza's Workshop ({C}
        # for each Urza's land), the third, which adds three; the Mine in the
        # hand would add two: 1 + 3 + 3 = 7. Turn 4: the Mine's two and one
        # more from the Workshop, 10.
        stats = self.game(["Planar Nexus", "Urza's Tower", "Urza's Mine"] + [COSTLY] * 4,
                          [COSTLY] * 2 + ["Urza's Workshop"])
        self.assertEqual(mana(stats, 4), [1, 4, 7, 10])

    def test_an_urzas_land_is_played_before_a_wastes_beside_the_workshop(self):
        # Turn 1: the Workshop, 1. Turn 2: Urza's Cave makes one and the
        # Workshop two, 3. Turn 3: a Wastes, 4.
        stats = self.game(["Urza's Workshop", "Urza's Cave", "Wastes"] + [COSTLY] * 4)
        self.assertEqual(mana(stats, 3), [1, 3, 4])

    def test_scorched_ruins_wait_while_a_wastes_adds_more(self):
        # Turns 1 and 2: Ancient Tomb and Eldrazi Temple, 2 and 4. Turn 3: the
        # Ruins would take the place of both, 4; the Wastes makes 5. Turn 4:
        # the Ruins for the Wastes and one of the others, 2 + 4.
        stats = self.game(["Ancient Tomb", "Eldrazi Temple", "Wastes", "Scorched Ruins"] + [COSTLY] * 3)
        self.assertEqual(mana(stats, 4), [2, 4, 5, 6])

    def test_scorched_ruins_go_last_where_another_land_makes_as_much(self):
        # Turns 1 and 2: Ancient Tomb and a Wastes, 3. Turn 3: the Ruins, for
        # both, would make 4, the second Wastes makes 4 too. Turn 4: the Ruins
        # for the two Wastes, 2 + 4, Zhulodok.
        stats = self.game(["Ancient Tomb", "Wastes", "Wastes", "Scorched Ruins"] + [COSTLY] * 3)
        self.assertEqual((mana(stats, 4), milestones(stats)), ([2, 3, 4, 6], ([4], [])))

    def test_scorched_ruins_go_after_a_land_that_makes_nothing(self):
        # Turns 1 and 2: the Temple and the Tomb, 4. Turn 3: Eye of Ugin, no
        # mana, or the Ruins for both, 4 either way. Turn 4: the Ruins for the
        # Eye and one of the others, 2 + 4.
        stats = self.game(["Ancient Tomb", "Eldrazi Temple", "Eye of Ugin", "Scorched Ruins"] + [COSTLY] * 3)
        self.assertEqual(mana(stats, 4), [2, 4, 4, 6])

    def test_a_wastes_left_untapped_on_the_lenss_cast_turn_makes_one_more_for_the_monument(self):
        # Turn 1: a Wastes casts Sol Ring, 2, and one casts the Bauble. Turn 2:
        # the Tomb, the Wastes and the Ring, 5, cast Thran Dynamo ({4},
        # {C}{C}{C}) and Worn Powerstone ({3}): 1, too little to crack the
        # Bauble. Turn 3 draws the Monument: two Wastes, the Tomb, the Ring,
        # the Dynamo and the Powerstone, 11. The Lens costs 3 and exiles one
        # of the Wastes that pay for it; four pay Hedron Archive ({C}{C}): 6;
        # five the Monument. The one left is the other Wastes', which now
        # makes two: they crack the Bauble. Turn 4: the Tomb, two Wastes, the
        # Ring, the Powerstone and the Archive at 3, the Dynamo at 4: 22.
        stats = self.game(["Extraplanar Lens", "Thran Dynamo", "Worn Powerstone", "Hedron Archive",
                           "Sol Ring", "Wastes", "Wastes"],
                          ["Wayfarer's Bauble", "Ancient Tomb", "Forsaken Monument"], ["Wastes"])
        self.assertEqual(mana(stats, 4), [2, 5, 11, 22])

    def test_mirrorpool_is_played_after_an_untapped_land(self):
        # "This land enters tapped." Turn 1: Buried Ruin, 1. Turn 2:
        # Mirrorpool, tapped: 1. Turn 3: 2. (Mirrorpool first: 0, 2, 2.)
        stats = self.game(["Mirrorpool", "Buried Ruin"] + [COSTLY] * 5)
        self.assertEqual(mana(stats, 3), [1, 1, 2])

    def test_gemstone_caverns_exiles_a_card_that_makes_no_mana(self):
        # "If you do, exile a card from your hand": Titan's Presence ({3}),
        # not the dearer Forsaken Monument. Turns 1 to 4: the Caverns and a
        # Wastes each, 5 on turn 4, which cast the Monument. Turn 5: four
        # Wastes at two each and the Caverns' one of a colour, 9.
        with patch.object(sim.random, "random", return_value=0.0):
            stats = self.game(["Gemstone Caverns"] + ["Wastes"] * 4 + ["Forsaken Monument", "Titan's Presence"])
        self.assertEqual(mana(stats, 5), [2, 3, 4, 5, 9])

    def test_gemstone_caverns_exiles_the_dearest_of_two_mana_cards(self):
        # Nothing else is there: the Monument ({5}) goes and Sol Ring ({1})
        # stays. Turn 1: the Caverns and a Wastes, 2; the Ring, 3. Turns 2 to
        # 4: 3, 4 and 5 lands and the Ring's two.
        with patch.object(sim.random, "random", return_value=0.0):
            stats = self.game(["Gemstone Caverns"] + ["Wastes"] * 4 + ["Forsaken Monument", "Sol Ring"])
        self.assertEqual(mana(stats, 5), [3, 5, 6, 7, 7])

    def test_gemstone_caverns_exiles_a_land_from_a_hand_of_lands(self):
        # Six Wastes beside the Caverns: one is exiled. Turns 1 to 5: the
        # Caverns and a Wastes each, 6 on turn 5, and no sixth Wastes.
        with patch.object(sim.random, "random", return_value=0.0):
            stats = self.game(["Gemstone Caverns"] + ["Wastes"] * 6)
        self.assertEqual(mana(stats, 7), [2, 3, 4, 5, 6, 6, 6])

    def test_a_rock_that_pays_for_a_doubler_too_is_cast_before_it(self):
        # Turn 3 draws Sol Ring beside Extraplanar Lens: one of three Wastes
        # casts the Ring, 4, which pay the Lens. Turn 4: three Wastes at two
        # each and the Ring, 8, both milestones.
        stats = self.game(["Wastes"] * 4 + ["Extraplanar Lens"] + [COSTLY] * 2, [COSTLY] * 2 + ["Sol Ring"])
        self.assertEqual((mana(stats, 4), milestones(stats)), ([1, 2, 4, 8], ([4], [4])))

    def test_a_vault_goes_first_where_the_lands_still_pay_for_the_doubler(self):
        # Turn 2: two Wastes cast Mind Stone. Turn 3 draws Mana Vault: three
        # Wastes and the Stone, 4, pay for both it and the Lens. The Vault
        # first: 3 and its three, 6, Zhulodok (the Lens first: 4). The Lens is
        # paid by the rest. Turn 4: three Wastes, 6, and the Stone, 7.
        stats = self.game(["Wastes"] * 4 + ["Mind Stone", "Extraplanar Lens", COSTLY], [COSTLY] * 2 + ["Mana Vault"])
        self.assertEqual((mana(stats, 4), milestones(stats)), ([1, 2, 6, 7], ([3], [4])))

    def test_a_rock_that_costs_more_than_it_makes_goes_after_a_doubler_paid_for_anyway(self):
        # Non-e2e: a game's record holds each turn's highest point, which here
        # is before the first cast in either order. The points of one turn,
        # the lands all Wastes, a filler drawn.
        cases = (
            # The Monument leaves two Wastes, now 4; the Stone costs 2, makes 2.
            ("Mind Stone", 7, [7, 4, 4]),
            # The Monument leaves three Wastes, now 6; the Powerstone costs 3
            # and enters tapped.
            ("Worn Powerstone", 8, [8, 6, 3]),
        )
        for rock, wastes, points in cases:
            with self.subTest(rock):
                state = game_on_a_board()
                state.battlefield_lands, state.hand = ["Wastes"] * wastes, [rock, "Forsaken Monument"]
                state.play_turn()
                self.assertEqual([available for available, _ in state.points], points)

    def test_a_vault_does_not_go_before_a_doubler(self):
        # Turn 3 draws Mana Vault: the three Wastes pay the Lens and the
        # Vault, which would be tapped for it, waits. Turn 4: three Wastes, 6;
        # the Vault, 8.
        stats = self.game(["Wastes"] * 4 + ["Extraplanar Lens"] + [COSTLY] * 2, [COSTLY] * 2 + ["Mana Vault"])
        self.assertEqual(mana(stats, 4), [1, 2, 3, 8])

    def test_a_rock_that_enters_tapped_goes_after_the_doubler(self):
        # Turn 1: Ancient Tomb, 2. Turn 2: a Wastes, 3; the Lens waits. Turn 3
        # draws Worn Powerstone ({3}, "enters tapped", {C}{C}) and plays the
        # second Wastes: 4 pay one of the two, and the Powerstone makes no
        # mana this turn to pay for the Lens, so the Lens is cast. Turn 4: the
        # Tomb and a Wastes at two, 4, cast the Powerstone. Turn 5: 6.
        stats = self.game(["Ancient Tomb", "Wastes", "Wastes", "Extraplanar Lens"] + [COSTLY] * 3,
                          [COSTLY] * 2 + ["Worn Powerstone"])
        self.assertEqual(mana(stats, 5), [2, 3, 4, 4, 6])


class DeclarationTests(unittest.TestCase):
    """The turns play the declaration they are given: games on one that says
    something else of a card than DECK does."""

    def game(self, hand, rest=(FILLER,) * 12, **changes):
        run = sim.TitanSimulation(dataclasses.replace(sim.DECK, **changes)).run_simulation
        with patch.object(sim, "run_simulation", run):
            return pinned_game(hand, rest)

    def test_a_card_that_is_declared_no_source_is_no_mana_card(self):
        # It stays in the hand, and only the Wastes make mana. As a source Sol
        # Ring makes two from turn 1 on, the Bauble finds the library's Wastes
        # on turn 3, and Ugin, paid for on turn 7, makes three.
        three, seven = [1, 2, 3, 3, 3, 3, 3, 3], [1, 2, 3, 4, 5, 6, 7, 7]
        for card, wastes, draws, made in (("Sol Ring", 3, [], three), ("Wayfarer's Bauble", 3, [], three),
                                          (sim.UGIN, 6, ["Wastes"], seven)):
            with self.subTest(card):
                sources = {kind: tuple(name for name in names if name != card)
                           for kind, names in sim.DECK.sources.items()}
                hand = ["Wastes"] * wastes + [card] + [COSTLY] * (6 - wastes)
                self.assertEqual(mana(self.game(hand, ["Wastes"] + [COSTLY] * 11 + draws, sources=sources), 8), made)

    def test_a_source_the_turns_do_not_play_is_refused(self):
        # No game shows it: the class is refused as it is made.
        rocks = sim.Category.ROCKS
        sources = {**sim.DECK.sources, rocks: (*sim.DECK.sources[rocks], "Arcane Signet")}
        with self.assertRaisesRegex(ValueError, "Arcane Signet: a source that these turns do not play"):
            sim.TitanSimulation(dataclasses.replace(sim.DECK, sources=sources))


class DeclaredLandGuardTests(unittest.TestCase):
    """Every land of DECK, on a declaration that says another value in each of
    the fields the turns read (OwnTurns refuses every other field): one {C}
    more, tapped for untapped or the reverse, one land given up. The run shows
    the value or the simulation is refused. A land added to DECK is played
    here with no entry of its own, by what it is declared to make; one declared
    as none is today fails until its figures are written. Every land can be
    placed in these games.

    The games: ``small``, the land and a Wastes in the opening hand (two Wastes
    for Scorched Ruins; for a land of one {C} that gives one up Ancient Tomb,
    since one for a Wastes' one reads as a land never played): the mana of
    turns 1 to 4 and the lands that entered tapped on turns 1 and 2. ``large``, the land drawn on turn 7 as the seventh
    land, beside the Urza's Mine, Power Plant and Tower, three Wastes and
    Forsaken Monument (a fourth Wastes for one of the three itself): the mana
    of turns 7 and 8. Without the land they make 2 + 2 + 3 + 3, and 6 for the
    Monument: 16; without one of the three, 6 + 6: 12. The figures are worked
    from the values below and the cards' text; a land given up in the large
    game is a Wastes, which makes least."""

    LAND = sim.mana_engine_lib.Land
    MORE, ENTRY, GIVES = "makes", "entry", "gives_up"
    ONE = {MORE: ([2, 3, 3, 3], [0, 0], [19, 19]),        # {C}{C}, and one for the Monument
           ENTRY: ([1, 1, 2, 2], [0, 1], [16, 18]),
           GIVES: ([2, 1, 1, 1], [0, 0], [16, 16])}
    BY_DECLARATION = {
        LAND("C", 0): ONE,
        LAND("C C", 0): {MORE: ([3, 4, 4, 4], [0, 0], [20, 20]),
                         ENTRY: ([1, 1, 3, 3], [0, 1], [16, 19]),
                         GIVES: ([1, 2, 2, 2], [0, 0], [17, 17])},
        # Eye of Ugin: with no mana ability the Monument adds nothing to it
        LAND("", 0): {MORE: ([1, 2, 2, 2], [0, 0], [18, 18]),
                      ENTRY: ([1, 1, 1, 1], [0, 1], [16, 16]),
                      GIVES: ([1, 0, 0, 0], [0, 0], [14, 14])},
        # Mirrorpool
        LAND("C", 0, sim.Tapped()): {MORE: ([1, 1, 3, 3], [0, 1], [16, 19]),
                                     ENTRY: ([1, 2, 2, 2], [0, 0], [18, 18]),
                                     GIVES: ([2, 0, 1, 1], [0, 1], [14, 16])},
        # Scorched Ruins, for two Wastes; the large game keeps the third
        LAND("C C C C", 0, gives_up=2): {MORE: ([1, 2, 5, 5], [0, 0], [18, 18]),
                                         ENTRY: ([1, 2, 0, 4], [0, 0], [12, 17]),
                                         GIVES: ([1, 4, 5, 5], [0, 0], [19, 19])}}
    # A piece of the three completes them on turn 7, in play tapped or not:
    # the others make 3 and 3 or 4, four Wastes 8, itself 3 or 4.
    MINE = {**ONE, ENTRY: ([1, 1, 2, 2], [0, 1], [15, 18])}
    REFUSED = None
    BY_NAME = {
        "Urza's Mine": MINE,
        "Urza's Power Plant": MINE,
        "Urza's Tower": {**ONE, ENTRY: ([1, 1, 2, 2], [0, 1], [14, 18])},
        # One more {C} with seven lands out, six where it gave one up
        "Shrine of the Forsaken Gods": {MORE: ([2, 3, 3, 3], [0, 0], [20, 20]),
                                        ENTRY: ([1, 1, 2, 2], [0, 1], [16, 19]),
                                        GIVES: ([2, 1, 1, 1], [0, 0], [16, 16])},
        # Four Urza's lands in the large game: 4, and one for the Monument
        "Urza's Workshop": {MORE: REFUSED,
                            ENTRY: ([1, 1, 2, 2], [0, 1], [16, 21]),
                            GIVES: ([2, 1, 1, 1], [0, 0], [19, 19])},
        # Every Wastes of the game is another: two, then four
        "Wastes": {MORE: ([2, 4, 4, 4], [0, 0], [22, 22]),
                   ENTRY: ([0, 1, 2, 2], [1, 1], [16, 18]),
                   GIVES: REFUSED},
        "Gemstone Caverns": {**ONE, GIVES: REFUSED}}

    def substituted(self, name, field):
        land = sim.DECK.lands[name]
        value = {self.MORE: f"{land.makes} C".strip(), self.GIVES: 1,
                 self.ENTRY: sim.mana_engine_lib.Untapped() if land.entry == sim.Tapped() else sim.Tapped()}[field]
        land = dataclasses.replace(land, **{field: value})
        return dataclasses.replace(sim.DECK, lands={**sim.DECK.lands, name: land})

    def game(self, deck, hand, draws=(), starts=False):
        """One game; ``draws`` from turn 1 on; ``starts``: Gemstone Caverns
        begins on the battlefield."""
        run = sim.TitanSimulation(deck).run_simulation
        hand = [*hand, *[FILLER] * (7 - len(hand))]
        with patch.object(sim, "run_simulation", run), patch.object(sim.random, "random", lambda: 0.9 * (not starts)):
            return pinned_game(hand, [FILLER] * (12 - len(draws)) + [*reversed(draws)])

    def figures(self, deck, name, field):
        other = "Ancient Tomb" if field == self.GIVES and sim.DECK.lands[name].makes == "C" else "Wastes"
        small = self.game(deck, [name] + [other] * (2 if name == "Scorched Ruins" else 1))
        beside = ["Wastes" if land == name else land for land in sorted(sim.TRON_PIECES)] + ["Wastes"] * 3
        large = self.game(deck, [*beside, "Forsaken Monument"], [FILLER] * 6 + [name])
        return mana(small, 4), [small["tapped_land_turns"][t] for t in (1, 2)], mana(large, 8)[6:]

    def test_every_declared_value_is_played_or_refused(self):
        for name, land in sim.DECK.lands.items():
            expected = self.BY_NAME.get(name) or self.BY_DECLARATION.get(land, {})
            with self.subTest(land=name):
                self.assertEqual([*expected], [self.MORE, self.ENTRY, self.GIVES], f"no figures for {land}")
            for field, figures in expected.items():
                with self.subTest(land=name, field=field):
                    deck = self.substituted(name, field)
                    if figures is self.REFUSED:
                        with self.assertRaisesRegex(ValueError, f"{name}: .* is not read"):
                            sim.TitanSimulation(deck)
                        continue
                    self.assertEqual(self.figures(deck, name, field), figures)
                    self.assertNotEqual(self.figures(sim.DECK, name, field), figures,
                                        "the games do not show the value")

    def test_a_declared_value_is_played_where_one_card_reads_it(self):
        # Extraplanar Lens, off {C}{C} Wastes: cast on turn 2, one exiled, and
        # each of the others makes three. Off tapped ones: cast on turn 4.
        # Forsaken Monument beside tapped Wastes, one a turn, and Thran Dynamo,
        # cast on turn 5 off four: turn 9 has eight Wastes and the Dynamo's
        # three, 11. The Monument takes five, and the six left are six Wastes
        # still untapped, one more each: 12.
        # Ugin is refused all but the first {C} of Eldrazi Temple: off
        # {C}{C}{C} two, so he waits for nine mana, turn 7. Tapped, it is
        # played on turn 8 after seven Wastes, whose seven pay for him: three
        # more on turn 9, and the Temple's two. Gemstone Caverns with its luck
        # counter makes what it is declared to beside a Wastes, from turn 1.
        # Reliquary Tower at {C}{C} takes a two-mana land's place: beside Planar
        # Nexus it goes before an Urza's Mine that adds two as well, and Urza's
        # Workshop counts two on turn 3, not three. With a land to give up it
        # takes Scorched Ruins' place, after Eye of Ugin, which it then takes.
        wastes, temple = ["Wastes"], "Eldrazi Temple"
        for name, field, hand, draws, starts, made in (
                ("Wastes", self.MORE, wastes * 4 + ["Extraplanar Lens"], [], False, [2, 4, 6, 9]),
                ("Wastes", self.ENTRY, wastes * 4 + ["Extraplanar Lens"], [], False, [0, 1, 2, 3, 6]),
                ("Wastes", self.ENTRY, wastes * 6 + ["Thran Dynamo"],
                 [*wastes * 3, *[FILLER] * 5, "Forsaken Monument"], False, [0, 1, 2, 3, 4, 8, 9, 10, 12]),
                (temple, self.MORE, [temple, *wastes * 5, sim.UGIN], wastes, False, [3, 4, 5, 6, 7, 8, 9, 12]),
                (temple, self.ENTRY, wastes * 7, [temple, *[FILLER] * 6, sim.UGIN], False,
                 [1, 2, 3, 4, 5, 6, 7, 7, 12]),
                ("Gemstone Caverns", self.MORE, ["Gemstone Caverns", *wastes], [], True, [3, 3]),
                ("Reliquary Tower", self.MORE, ["Planar Nexus", "Urza's Mine"],
                 [FILLER, "Reliquary Tower", "Urza's Workshop"], False, [1, 3, 5, 8]),
                ("Reliquary Tower", self.GIVES, ["Reliquary Tower", "Eye of Ugin", *wastes], [], False, [1, 1, 2])):
            with self.subTest(land=name, field=field):
                stats = self.game(self.substituted(name, field), hand, draws, starts)
                self.assertEqual(mana(stats, len(made)), made)


class ManaValueTests(unittest.TestCase):
    def test_a_card_with_no_mana_value_stops_the_run_before_the_first_shuffle(self):
        # Paid for at 0, the loop's turn would record 11 for 24.
        order = [FILLER] * 11 + [COSTLY] + ["Wastes"] * 5 + MONOLITH_AND_MONUMENT
        entry = {key: value for key, value in METADATA[COSTLY].items() if key != "cmc"}
        for label, broken in (("none", entry), ("null", {**entry, "cmc": None}), ("text", {**entry, "cmc": "13"}),
                              ("a truth", {**entry, "cmc": True})):
            with self.subTest(label), patch.object(sim.random, "shuffle") as shuffle:
                with self.assertRaises(Exception) as stopped:
                    sim.run_simulation(order, {**METADATA, COSTLY: broken}, 1)
                self.assertEqual((type(stopped.exception), str(stopped.exception)),
                                 (ValueError, f"{COSTLY}: no mana value in the card data"))
                self.assertFalse(shuffle.called)


class LandTableTests(unittest.TestCase):
    """A land with no entry stops the run (owner decision 2, 2026-11-30).
    Every land of the deck is played through the run by the mana-table guard
    (tests/test_mana_simulation_tables.py)."""

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land with a Land type line at the bottom of the library,
        # under thirteen fillers: the seven and ten draws never reach it. The
        # run stops on it all the same, naming the card and the module.
        made_up = "Made-up Test Land"
        metadata = dict(METADATA, **{made_up: {"type_line": "Land", "cmc": 0, "mana_cost": ""}})
        with self.assertRaisesRegex(ValueError, f"mana_simulation_titan_convergence.*{made_up}"):
            pinned_game(["Wastes"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)
