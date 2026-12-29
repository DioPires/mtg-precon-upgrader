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

import contextlib
import importlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_titan_convergence")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
MONOLITH = "Darksteel Monolith"
FILLER = "Not of This World"   # an instant: never a land drop or a mana card here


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
        # mulliganed; one Wastes and Sol Ring: two, so it is kept.
        with patch.object(sim, "_land_set", {"Wastes"}):
            found = [sim.should_mulligan(["Wastes", card] + [FILLER] * 5) for card in (MONOLITH, "Sol Ring")]
        self.assertEqual(found, [True, False])

    def test_a_turn_never_casts_it_as_a_rock(self):
        # Eight Wastes on the battlefield and the Monolith in the hand: the turn
        # casts no rock, and the Monolith stays in the hand.
        with patch.object(sim, "_land_set", {"Wastes"}):
            state = sim.GameState([FILLER] * 10)
            state.library = [FILLER] * 10
            state.hand = [MONOLITH]
            state.battlefield_lands = ["Wastes"] * 8
            state.play_turn()
        self.assertEqual((state.battlefield_rocks, MONOLITH in state.hand), ([], True))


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
        self.assertEqual(mana(stats, 3), [0, 1, 1])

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
        # Wastes. Turn 3: the three lands pay for the Lens, with no Wastes to
        # exile: 3. Turn 4: the Wastes adds {C} and nothing more, as no
        # Wastes was exiled: 4.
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
    reached, as the exporter reads them."""
    return stats["zhulodok_turns"], stats["cascade_ready_turns"]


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
    untap step", "{T}: Add {C}{C}{C}." (the module counts it the turn it is
    cast only); Worn Powerstone {3}, "This artifact enters tapped." and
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

    def test_mana_vault_counts_the_turn_it_is_cast_only(self):
        # The kept seven: five Wastes and two Emrakuls; turn 5 draws Mana
        # Vault. Turn 5: five Wastes (point 0); one pays the Vault, which
        # adds {C}{C}{C}: 7, Zhulodok and cascade readiness. Turn 6 (no land
        # drop): the Vault does not untap: 5.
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
        with patch.object(sim, "_land_set", {"Wastes", "Blast Zone"}):
            state = sim.GameState([FILLER])
            state.library = ["Blast Zone", FILLER]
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

    def test_it_takes_the_wastes_nearest_the_librarys_bottom(self):
        # The library is not shuffled after a search (the module's notes), so
        # which Wastes is taken is a choice: the last one the game would
        # draw. The same hand, a Wastes at the bottom and one as turn 4's
        # draw: turn 3 makes 3 and turn 4, which still draws a land, 4.
        stats = pinned_game(["Wastes"] * 2 + ["Wayfarer's Bauble"] + [FILLER] * 4,
                            rest=["Wastes"] + [FILLER] * 7 + ["Wastes"] + [FILLER] * 3)
        self.assertEqual(mana(stats, 5), [1, 2, 3, 4, 4])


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


class PrintedInventoryTests(unittest.TestCase):
    def test_the_printed_inventory_lists_ancient_tomb_with_the_two_mana_lands(self):
        # The static analysis the module's CLI prints (print_static_analysis,
        # called by main) on the deck's 99. Ancient Tomb: "{T}: Add {C}{C}.
        # Ancient Tomb deals 2 damage to you." It is listed under "2+ mana
        # lands", not under "1-mana lands".
        deck = json.loads((ROOT / "data" / "commanders" / "titan-convergence" / "deck.json").read_text())
        decklist = sim.build_decklist(deck)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            sim.print_static_analysis(decklist, METADATA, sim.classify_cards(decklist, METADATA))
        text = out.getvalue()
        two = text.split("  2+ mana lands")[1].split("  Conditional/scaling lands")[0]
        one = text.split("  1-mana lands")[1].split("--- ")[0]
        self.assertEqual(("    Ancient Tomb\n" in two, "    Ancient Tomb\n" in one), (True, False))
