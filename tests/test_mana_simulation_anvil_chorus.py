"""scripts/mana_simulation_anvil_chorus.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json and
tests/fixtures/goldfish_mana.json, 2026-12-21): Plains, Eiganjo, Seat of the
Empire and Minas Tirith add {W}; Windbrisk Heights and Emeria, the Sky Ruin
"This land enters tapped." and add {W}; Castle Ardenvale "This land enters
tapped unless you control a Plains." and adds {W}; Three Tree City and War
Room add {C} (Three Tree City's {2} ability is not read, a floor); the land
faces of Emeria's Call, Witch Enchanter and Razorgrass Ambush "As this land
enters, you may pay 3 life. If you don't, it enters tapped." and add {W}.
Two readings are the module's stated stand-ins, kept by the mana-table fix
(owner-approved 2026-11-30): Minas Tirith enters tapped while fewer than two
lands are out (for "unless you control a legendary creature"), and the three
modal land faces always pay the 3 life.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_anvil_chorus")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FILLER = "Swords to Plowshares"   # an instant: never a land drop or a mana card here


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """run_simulation (the function the exporter's chunks run), one game, the
    shuffle pinned: ``seven`` is the opening hand and ``rest`` the library,
    drawn from its end (the last card of ``rest`` is turn 1's draw)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


# A card of the deck ({5}{W}{W}{W}) that is neither a land nor a rock, and
# that no board of these games can cast.
COSTLY = "Moonshaker Cavalry"


def figures(stats, key, turns):
    return [stats[key][t][0] if isinstance(stats[key][t], list) else stats[key][t] for t in turns]


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each rock the module pays for, each the
    pool left plus the mana of what entered that turn. Total mana and {W}
    each take their own highest point; Fíli the Pathfinder ({3}{W}) and a
    spell in the hand count as castable when one point pays for them. Card
    texts: Plains "{T}: Add {W}."; Arcane Signet {2}, one mana of the
    commander's colour identity ({W}); Sol Ring {1}, "{T}: Add {C}{C}.";
    Generous Gift {2}{W}; Pearl Medallion {2}; Tataru Taru {1}{W}; Moonshaker
    Cavalry {5}{W}{W}{W}; War Room "{T}: Add {C}."."""

    def signet_game(self):
        # The kept seven: three Plains and four Cavalries; turn 3 draws
        # Arcane Signet, turn 4 a fourth Plains.
        return pinned_game(["Plains"] * 3 + [COSTLY] * 4,
                           rest=[COSTLY] * 8 + ["Plains", "Arcane Signet", COSTLY, COSTLY])

    def test_lands_that_pay_for_a_rock_do_not_also_cast_the_commander(self):
        # Turn 3: three Plains (point 0); two pay Arcane Signet, which adds
        # {W}: {W}{W}. Highest point 3, not the four the board makes at the
        # end of the turn, and no point pays Fíli's four.
        stats = self.signet_game()
        self.assertEqual((figures(stats, "mana_by_turn", [3]), figures(stats, "commander_by_turn", [3])),
                         ([3], [0]))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 4: four Plains and the Signet, 5 at point 0, which pays Fíli.
        stats = self.signet_game()
        self.assertEqual((figures(stats, "mana_by_turn", [4]), figures(stats, "commander_by_turn", [3, 4])),
                         ([5], [0, 1]))

    def test_sol_ring_cast_this_turn_casts_the_commander_and_raises_the_total(self):
        # Turn 3: three Plains (point 0: {W}{W}{W}); one pays Sol Ring, which
        # adds {C}{C}: {W}{W}{C}{C}, 4, which pays Fíli. {W} is read at its
        # own highest point, point 0: 3. Turn 4: four Plains and Sol Ring, 6.
        stats = pinned_game(["Plains"] * 3 + [COSTLY] * 4,
                            rest=[COSTLY] * 8 + ["Plains", "Sol Ring", COSTLY, COSTLY])
        self.assertEqual((figures(stats, "mana_by_turn", [3, 4]), figures(stats, "w_by_turn", [3]),
                          figures(stats, "commander_by_turn", [2, 3])), ([4, 6], [3], [0, 1]))

    def test_white_is_read_at_its_highest_point_when_a_rock_raises_it(self):
        # The kept seven: War Room, Sol Ring, Arcane Signet and four
        # Cavalries. Turn 1: War Room ({C}, no {W}) pays Sol Ring ({C}{C}),
        # which pays the Signet ({W}). The record: 2 mana (after Sol Ring),
        # {W} 1 (after the Signet).
        stats = pinned_game(["War Room", "Sol Ring", "Arcane Signet"] + [COSTLY] * 4, rest=[COSTLY] * 12)
        self.assertEqual((figures(stats, "mana_by_turn", [1]), figures(stats, "w_by_turn", [1])), ([2], [1]))

    def test_the_commander_payable_before_a_rock_is_paid_counts(self):
        # The kept seven: four Plains and three Cavalries; turn 4 draws
        # Arcane Signet. Turn 4: four Plains (point 0) pay Fíli's {3}{W}; two
        # then pay the Signet: {W}{W} and its {W}, 3, which do not.
        # Castable on turn 4 (and not on turn 3: three Plains).
        stats = pinned_game(["Plains"] * 4 + [COSTLY] * 3,
                            rest=[COSTLY] * 8 + ["Arcane Signet", COSTLY, COSTLY, COSTLY])
        self.assertEqual(figures(stats, "commander_by_turn", [3, 4]), [0, 1])

    def test_lands_that_pay_for_a_rock_do_not_also_make_a_spell_castable(self):
        # The kept seven: two Plains, Arcane Signet, Generous Gift ({2}{W})
        # and three Cavalries. Turn 2: {W}{W} (point 0) pay the Signet: {W}.
        # Neither point pays the Gift. Turn 3 (no land): two Plains and the
        # Signet pay it.
        stats = pinned_game(["Plains", "Plains", "Arcane Signet", "Generous Gift"] + [COSTLY] * 3,
                            rest=[COSTLY] * 12)
        self.assertEqual(figures(stats, "castable_spell_by_turn", [1, 2, 3]), [0, 0, 1])

    def test_sol_ring_cast_this_turn_makes_a_colourless_spell_castable(self):
        # The kept seven: Plains, Sol Ring, one spell and four Cavalries.
        # Turn 1: the Plains pays Sol Ring: {C}{C} pays Pearl Medallion ({2})
        # but not Tataru Taru ({1}{W}): the {W} that paid for Sol Ring is
        # spent.
        found = {}
        for spell in ("Pearl Medallion", "Tataru Taru"):
            stats = pinned_game(["Plains", "Sol Ring", spell] + [COSTLY] * 4, rest=[COSTLY] * 12)
            found[spell] = figures(stats, "castable_spell_by_turn", [1])
        self.assertEqual(found, {"Pearl Medallion": [1], "Tataru Taru": [0]})


class LandTableTests(unittest.TestCase):
    """A land with no entry stops the run (owner decision 2, 2026-11-30).
    Every land of the deck is played through the run by the mana-table guard
    (tests/test_mana_simulation_tables.py)."""

    def test_a_colourless_land_still_reads_in_a_game(self):
        # The kept seven: War Room, Three Tree City and five fillers. Turn 1:
        # War Room ({C}), turn 2: Three Tree City ({C}): 1 and 2, no white.
        stats = pinned_game(["War Room", "Three Tree City"] + [FILLER] * 5)
        self.assertEqual(([stats["mana_by_turn"][t][0] for t in (1, 2)],
                          [stats["w_by_turn"][t][0] for t in (1, 2)]),
                         ([1, 2], [0, 0]))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land with a Land type line at the bottom of the library,
        # under thirteen fillers: the seven and ten draws never reach it. The
        # run stops on it all the same, naming the card and the module.
        made_up = "Made-up Test Land"
        metadata = dict(METADATA, **{made_up: {"type_line": "Land", "cmc": 0, "mana_cost": ""}})
        with self.assertRaisesRegex(ValueError, f"mana_simulation_anvil_chorus.*{made_up}"):
            pinned_game(["Plains"] * 3 + [FILLER] * 4, rest=[made_up] + [FILLER] * 13, metadata=metadata)


MAP = "Archaeomancer's Map"
CALL = "Emeria's Call // Emeria, Shattered Skyclave"
WITCH = "Witch Enchanter // Witch-Blessed Meadow"
AMBUSH = "Razorgrass Ambush // Razorgrass Field"


def game(hand, draws=(), metadata=METADATA):
    """One pinned game: ``hand`` filled up to seven with Cavalries, then
    ``draws`` on turns 1, 2, ... and Cavalries after them."""
    return pinned_game(hand + [COSTLY] * (7 - len(hand)),
                       [COSTLY] * (12 - len(draws)) + list(reversed(draws)), metadata)


class FixedGameTests(unittest.TestCase):
    """The turn, the payment and the counts, one rule a game. Card texts
    beside those above: Sol Ring {1}; Archaeomancer's Map {2}{W}, up to two
    basic Plains into the hand (one is the turn's land drop when none was
    made); Swords to Plowshares {W}."""

    def test_a_plains_is_played_before_a_colourless_land(self):
        # Turn 1: the Plains, {W}. Turn 2: War Room beside it, still one {W}.
        # (War Room first: no {W} on turn 1.)
        self.assertEqual(figures(game(["War Room", "Plains"]), "w_by_turn", (1, 2)), [1, 1])

    def test_an_untapped_land_is_played_before_a_tapped_one(self):
        # Turn 1: War Room, untapped: 1. Turn 2: Windbrisk Heights enters
        # tapped: still 1, and one tapped land drop.
        stats = game(["Windbrisk Heights", "War Room"])
        self.assertEqual((figures(stats, "mana_by_turn", (1, 2)), figures(stats, "tapped_land_turns", (1, 2))),
                         ([1, 1], [0, 1]))

    def test_a_tie_between_lands_goes_to_the_later_name(self):
        # War Room ({C}) and a modal land ({W}) tie. "Witch Enchanter" comes
        # after "War Room" and is played on turn 1: {W}. "Emeria's Call" and
        # "Razorgrass Ambush" come before it: War Room, no {W}. The hand's
        # order does not matter.
        for modal, white in ((WITCH, 1), (CALL, 0), (AMBUSH, 0)):
            for hand in ([modal, "War Room"], ["War Room", modal]):
                with self.subTest(hand=hand):
                    self.assertEqual(figures(game(hand), "w_by_turn", (1,)), [white])

    def test_a_rock_is_cast_before_a_land_search(self):
        # Turn 3: three Plains, Sol Ring drawn. It takes one: {W}{W}{C}{C},
        # 4, the turn's highest. The Map takes three of those and its two
        # Plains go to the hand. Turn 4: four Plains and Sol Ring, 6. (The Map
        # first: 3 on turn 3, and Sol Ring not cast.)
        stats = pinned_game(["Plains"] * 3 + [MAP] + [COSTLY] * 3,
                            rest=["Plains"] * 2 + [COSTLY] * 10 + ["Sol Ring", COSTLY, COSTLY])
        self.assertEqual(figures(stats, "mana_by_turn", (2, 3, 4)), [2, 4, 6])

    def test_generic_is_paid_with_colourless_mana_first(self):
        # Turn 1: a Plains pays Sol Ring. Turn 2: {W}{W}{C}{C}; {C}{C} pays
        # the Signet, which adds {W}: three {W}. (Paid with {W}{W}: two at
        # most.)
        stats = game(["Plains", "Plains", "Sol Ring"], [COSTLY, "Arcane Signet"])
        self.assertEqual(figures(stats, "w_by_turn", (2,)), [3])

    def test_a_land_search_card_is_no_mulligan_source(self):
        # One Plains and the Map: one source, so mulliganed; dealt the same
        # again, mulliganed a second time and kept.
        self.assertEqual(dict(game(["Plains", MAP])["mulligan_attempts"]), {2: 1})

    def test_which_sevens_are_mulliganed(self):
        # The owner's examples (2026-12-27). A Plains does not cast Arcane
        # Signet {2}: one source. A Plains casts Sol Ring, whose {C}{C} pays the
        # Signet (its own part in that: PaidMulliganTests). Five lands and
        # Emeria's Call, a spell on its front face: kept. This deck kept them
        # before too; perpetual-bloom's hands of five Plains and a spell // land
        # card are the ones the old limit sent back.
        # Six or seven lands: too many. No source at all: mulliganed twice, and
        # the third hand is kept whatever it holds.
        for hand, taken in ((["Plains", "Arcane Signet"], 2), (["Plains", "Sol Ring", "Arcane Signet"], 0),
                            (["Plains"] * 5, 0), (["Plains"] * 5 + [CALL], 0), (["Plains"] * 6, 2),
                            (["Plains"] * 7, 2), ([], 2)):
            with self.subTest(hand=hand):
                self.assertEqual(dict(game(hand)["mulligan_attempts"]), {taken: 1})

    def test_two_land_searches_are_cast_in_one_turn(self):
        # Solemn Simulacrum {4}: a basic land onto the battlefield tapped.
        # T1: War Room pays Sol Ring. T5: the fifth land, Windbrisk Heights,
        # enters tapped; no {W} before T6. T6, no land in the hand: four War
        # Rooms, the Heights and Sol Ring, {W} and six {C}, 7. The Map takes
        # {W}{C}{C} and finds two Plains, one of them the land drop: {W} and
        # {C}{C}{C}{C}. Those four pay Solemn, which puts the third Plains
        # down tapped. T7: the Plains in the hand: eight lands and Sol Ring,
        # 10. (One search a turn: Solemn waits for T7, whose first point is
        # seven lands and Sol Ring, 9.)
        stats = pinned_game(["War Room"] * 4 + ["Sol Ring", MAP, "Windbrisk Heights"],
                            rest=["Plains"] * 3 + [COSTLY] * 8 + ["Solemn Simulacrum"] + [COSTLY] * 5)
        self.assertEqual(figures(stats, "mana_by_turn", (5, 6, 7)), [6, 7, 10])

    def test_three_land_searches_are_cast_in_one_turn_while_a_plains_is_left_to_find(self):
        # Stoic Farmer {3}{W}: a basic Plains, kept in the hand here. T1-T7:
        # seven War Rooms, one a turn, and Sol Ring; T8 Windbrisk Heights,
        # tapped; T9 draws Solemn, no land in the hand: {W} and nine {C}. The
        # Map takes {W}{C}{C} and gives a Plains to play and one to keep: {W}
        # and seven {C}. Solemn takes {C}{C}{C}{C}: a Plains tapped. The
        # Farmer takes {C}{C}{C}{W}: the fourth Plains to the hand. The record
        # reads the same with two searches a turn, so the hand is read: two
        # Plains and no search left. (Two a turn: the Farmer and one Plains.)
        # With three Plains in the library the Map and Solemn take them all:
        # the Farmer, payable but with nothing to find, stays in the hand
        # beside the Map's one Plains. (Cast all the same: no search left.)
        searches = [MAP, "Solemn Simulacrum", "Stoic Farmer"]
        for plains, left, in_hand in ((4, [], 2), (3, ["Stoic Farmer"], 1)):
            order = (["Plains"] * plains + [COSTLY] * 3 + ["Solemn Simulacrum", "Windbrisk Heights"] + [COSTLY] * 4
                     + ["War Room"] * 3 + ["War Room"] * 4 + ["Sol Ring", MAP, "Stoic Farmer"])
            with self.subTest(plains=plains):
                with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
                    kept = sim.commander_mulligan(list(order), METADATA, {"Plains", "War Room", "Windbrisk Heights"})
                for turn in range(1, 10):
                    kept.play_turn(turn)
                self.assertEqual((kept.mulligan_attempt, [card for card in kept.hand if card in searches],
                                  kept.hand.count("Plains")), (0, left, in_hand))

    def test_a_turn_without_white_is_counted(self):
        # Turn 1: War Room, no {W}. Turn 2: the Plains drawn, {W}. Sol Ring is
        # the second source, which keeps the hand.
        self.assertEqual(figures(game(["War Room", "Sol Ring"], [COSTLY, "Plains"]), "zero_w_by_turn", (1, 2)), [1, 0])

    def test_the_commander_counts_from_its_first_payable_turn_on(self):
        # Four Plains, one a turn: {3}{W} is first payable on turn 4, and
        # turns 4 to 10 count.
        stats = game(["Plains"] * 4)
        self.assertEqual((figures(stats, "commander_by_turn", range(1, 11)), stats["commander_castable_turn"]),
                         ([0, 0, 0, 1, 1, 1, 1, 1, 1, 1], [4]))

    def test_the_commander_needs_white(self):
        # Turn 2: War Room, Three Tree City and Sol Ring make four {C}, which
        # do not pay {3}{W}. Turn 3: a Plains too, 5: payable.
        stats = game(["War Room", "Three Tree City", "Sol Ring"], [COSTLY, COSTLY, "Plains"])
        self.assertEqual((figures(stats, "mana_by_turn", (2, 3)), figures(stats, "commander_by_turn", (2, 3))),
                         ([4, 5], [0, 1]))

    def test_a_spell_payable_only_before_a_rock_is_paid_counts(self):
        # Turn 2: {W}{W} would pay Pearl Medallion {2}; the Signet is paid and
        # leaves its {W}. The point after the land drop counts.
        stats = game(["Plains", "Plains", "Arcane Signet", "Pearl Medallion"])
        self.assertEqual(figures(stats, "castable_spell_by_turn", (1, 2)), [0, 1])

    def test_a_mana_card_left_in_the_hand_is_no_castable_spell(self):
        # Turn 3: {W}{W}{W} would pay the Map {2}{W}; the Signet drawn is paid
        # first and the Map stays in the hand: no castable spell.
        stats = game(["Plains"] * 3 + [MAP], [COSTLY, COSTLY, "Arcane Signet"])
        self.assertEqual(figures(stats, "castable_spell_by_turn", (2, 3)), [0, 0])

    def test_a_modal_land_in_the_hand_is_no_castable_spell(self):
        # T2: two Plains ({W}{W}), played before Razorgrass Ambush, which the
        # module reads as a land only: its front face, {1}{W}, does not count.
        stats = game(["Plains", "Plains", AMBUSH])
        self.assertEqual(figures(stats, "castable_spell_by_turn", (1, 2)), [0, 0])

    def test_curve_out_needs_a_castable_spell_from_turn_1(self):
        # Swords {W} is castable on each of turns 1-4. Pearl Medallion {2} is
        # not on turn 1.
        self.assertEqual([game(["Plains"] * 3 + [spell])["curve_out_games"] for spell in (FILLER, "Pearl Medallion")],
                         [1, 0])

    def test_a_spell_costing_x_alone_is_castable_and_one_that_takes_no_mana_is_not_counted(self):
        # Made-up sorceries, and no land in the game: {X} at X = 0 is payable
        # from no mana. {0}, or {W/P} (2 life), takes no mana: passed over.
        for cost, castable in (("{X}", 1), ("{0}", 0), ("{W/P}", 0)):
            with self.subTest(cost=cost):
                stats = game(["Sol Ring", "Sol Ring", "Probe"], metadata=self.with_probe(cost))
                self.assertEqual(figures(stats, "castable_spell_by_turn", (1,)), [castable])

    def test_an_unread_symbol_stops_the_run_beside_a_payable_spell(self):
        # Turn 1: the Plains pays Swords {W}. A made-up {S} spell in the same
        # hand is read all the same, on either side of it.
        for spells in ([FILLER, "Probe"], ["Probe", FILLER]):
            with self.subTest(hand=spells), self.assertRaisesRegex(
                    ValueError, r"mana_simulation_anvil_chorus: \{S\} in \{S\} is not priced here"):
                game(["Plains", "Plains"] + spells, metadata=self.with_probe("{S}"))

    def test_a_refused_cost_is_quoted_as_the_card_data_gives_it(self):
        # Spaces around the symbol stay in the message; only the front half of
        # a two-faced cost is trimmed. Read in a game, and off the parser the
        # module exposes: the game reads the Probe's cost through the deck's
        # parser, not through that function.
        for cost, quoted in ((" {S} ", " {S} "), (" {S} // {W}", "{S}")):
            for label, read in (("game", lambda: game(["Plains", "Plains", "Probe"], metadata=self.with_probe(cost))),
                                ("parser", lambda: sim.parse_mana_cost(cost))):
                with self.subTest(cost=cost, read=label), self.assertRaises(ValueError) as refused:
                    read()
                with self.subTest(cost=cost, read=label, part="message"):
                    self.assertIn(f": {{S}} in {quoted} is not priced here", str(refused.exception))

    def test_a_hybrid_symbol_is_paid_only_by_one_of_its_colours(self):
        # Made-up sorceries (no card of the deck has such a symbol) and one
        # Plains: its {W} pays {G/W}, not {R/G}, though each is one mana.
        for cost, castable in (("{G/W}", 1), ("{R/G}", 0)):
            with self.subTest(cost=cost):
                stats = game(["Plains", "Plains", "Probe"], metadata=self.with_probe(cost))
                self.assertEqual(figures(stats, "castable_spell_by_turn", (1,)), [castable])

    def test_a_cost_that_is_a_number_stops_the_run(self):
        # Bad card data (a number, not a text) is no free spell; the card is named.
        with self.assertRaisesRegex(ValueError, "^Probe: the mana cost in the card data is not text$"):
            game(["Plains", "Plains", "Probe"], metadata=self.with_probe(3))

    def test_a_spell_with_no_cost_in_the_card_data_is_passed_over(self):
        # A made-up sorcery whose cost is blank: the run goes on and counts no
        # castable spell on turn 1.
        try:
            stats = game(["Plains", "Plains", "Probe"], metadata=self.with_probe(""))
        except (TypeError, ValueError) as error:
            self.fail(f"the run stopped: {error!r}")
        self.assertEqual(figures(stats, "castable_spell_by_turn", (1,)), [0])

    @staticmethod
    def with_probe(cost):
        return dict(METADATA, Probe={"type_line": "Sorcery", "mana_cost": cost, "cmc": 0})


class PaidMulliganTests(unittest.TestCase):
    """Two sevens mulliganed, the third kept with one card bottomed. The cards
    that are no mana source go first, so the order of the lands and the rocks
    is not read, nor the card data behind it, while such a card is left. Read
    off the kept game: the record does not say which card was bottomed."""

    def kept(self, seven, metadata, land_set):
        """The kept game: two sevens of Cavalries, then ``seven``."""
        cavalries = [COSTLY] * 14
        deals = iter([seven + cavalries, seven + cavalries, cavalries + seven])
        with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
            try:
                return sim.commander_mulligan(seven + cavalries, metadata, land_set)
            except (TypeError, ValueError) as error:
                self.fail(f"the mulligan stopped: {error!r}")

    def test_a_rock_with_no_mana_value_is_not_read_beside_a_spell(self):
        # Two Plains, both rocks (Sol Ring's mana value null in the card data)
        # and three Cavalries: a Cavalry is bottomed.
        metadata = dict(METADATA, **{"Sol Ring": {**METADATA["Sol Ring"], "cmc": None}})
        game = self.kept(["Plains", "Plains", "Sol Ring", "Arcane Signet"] + [COSTLY] * 3, metadata, {"Plains"})
        self.assertEqual((game.mulligan_attempt, game.library[0], sorted(game.hand)),
                         (2, COSTLY, ["Arcane Signet", COSTLY, COSTLY, "Plains", "Plains", "Sol Ring"]))

    def test_a_rock_the_hand_cannot_cast_is_bottomed_before_a_spell(self):
        # Arcane Signet {2}, a Plains and Swords {W}: beside Sol Ring, whose
        # {C}{C} pays it, a Swords is bottomed; without, the Signet.
        for rocks, bottom in ((["Sol Ring", "Arcane Signet"], FILLER), (["Arcane Signet"], "Arcane Signet")):
            with self.subTest(rocks=rocks):
                game = self.kept(["Plains", *rocks, *[FILLER] * (6 - len(rocks))], METADATA, {"Plains"})
                self.assertEqual((game.mulligan_attempt, game.library[0]), (2, bottom))

    def test_a_land_with_no_entry_is_not_read_beside_a_spell(self):
        # A made-up land, two Plains and four Swords: a Swords is bottomed.
        metadata = {**METADATA, "Made-up Land": {"type_line": "Land"}}
        game = self.kept(["Made-up Land", "Plains", "Plains"] + [FILLER] * 4, metadata, {"Made-up Land", "Plains"})
        self.assertEqual((game.mulligan_attempt, game.library[0], sorted(game.hand)),
                         (2, FILLER, ["Made-up Land", "Plains", "Plains"] + [FILLER] * 3))


class LandOrderTests(unittest.TestCase):
    """The land drop's order on an empty battlefield, written lowest first. A
    land that enters untapped is played before one that enters tapped; then
    Plains, then Castle Ardenvale, Eiganjo and Minas Tirith, then the two
    lands that always enter tapped, then the rest; a tie goes to the later
    name. Castle Ardenvale (no Plains out) and Minas Tirith (no two lands out)
    enter tapped here."""

    ORDER = ["Emeria, the Sky Ruin", "Windbrisk Heights", "Castle Ardenvale", "Minas Tirith", CALL, AMBUSH,
             "Three Tree City", "War Room", WITCH, "Eiganjo, Seat of the Empire", "Plains"]

    def test_a_paid_mulligan_bottoms_the_lower_of_two_lands(self):
        # Off the kept game: the record does not say which land was bottomed.
        # A seven of lands kept on the paid mulligan bottoms the one the land
        # drop ranks lowest. The deck is that seven and fourteen Cavalries;
        # its deals: two sevens of Cavalries (no source, mulliganed), then the
        # seven of lands. Each neighbouring pair of ORDER, with either of the
        # two held six times.
        for lower, higher in zip(self.ORDER, self.ORDER[1:]):
            for seven in ([lower] + [higher] * 6, [higher] + [lower] * 6):
                with self.subTest(lower=lower, higher=higher, seven=seven[1]):
                    rest = [COSTLY] * 14
                    deals = iter([seven + rest, seven + rest, rest + seven])
                    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), next(deals))):
                        kept = sim.commander_mulligan(seven + rest, METADATA, set(seven))
                    self.assertEqual((kept.mulligan_attempt, kept.library[0], len(kept.hand)), (2, lower, 6))


class DeckTests(unittest.TestCase):
    def test_the_decklist_and_its_composition(self):
        # Counted by hand in deck.json, 2026-12-23: 60 entries are no land,
        # Sol Ring and Arcane Signet among them (2 rocks; 58 spells, the three
        # land-search cards and Pearl Medallion included). Lands: 29 Plains
        # (one entry of quantity 29), 7 other lands and 3 modal cards. A swap
        # that moves these counts updates them by hand. No run shows them all:
        # the console prints the lands, the modal ones among them, the rocks
        # and the spells, not how many Plains nor which card is counted where.
        deck = json.loads((ROOT / "data" / "commanders" / "anvil-chorus" / "deck.json").read_text())
        cards = sim.build_decklist(deck)
        kinds = sim.classify_cards(cards, METADATA)
        self.assertEqual((len(cards), cards.count("Plains"), {kind: len(names) for kind, names in kinds.items()}),
                         (99, 29, {"lands": 39, "rocks": 2, "spells": 58}))
        self.assertEqual((sorted(kinds["rocks"]), {MAP, "Solemn Simulacrum", "Stoic Farmer"} - set(kinds["spells"]),
                          {CALL, WITCH, AMBUSH} - set(kinds["lands"])),
                         (["Arcane Signet", "Sol Ring"], set(), set()))


class MalformedDecklistTests(unittest.TestCase):
    def test_an_entry_with_no_name_stops_the_run_at_any_quantity(self):
        # A quantity of 0 too: the entry is read before it is counted. No
        # fixed game reaches it: a game is dealt the names already read.
        for quantity in (0, 1):
            with self.subTest(quantity=quantity), self.assertRaises(KeyError):
                sim.build_decklist({"decklist": [{"quantity": quantity}]})


class MergeTests(unittest.TestCase):
    """No fixed game reaches it: run_simulation plays one chunk, and the
    chunks' records are merged by its callers."""

    def test_two_chunks_add_up(self):
        # One game of four Plains (Fíli payable on turn 4) and one of three
        # War Rooms and four Swords (three mana from turn 3, no {W} at all).
        merged = sim.merge_stats([game(["Plains"] * 4), game(["War Room"] * 3 + [FILLER] * 4)])
        self.assertEqual((merged["mana_by_turn"][4], merged["w_by_turn"][4], merged["zero_w_by_turn"][1],
                          merged["commander_by_turn"][4], merged["commander_castable_turn"]),
                         ([4, 3], [4, 0], 1, 1, [4]))
        self.assertEqual((dict(merged["hand_land_counts"]), dict(merged["mulligan_attempts"])), ({4: 1, 3: 1}, {0: 2}))

    def test_a_count_of_games_adds_up(self):
        # Three Plains and four Swords curve out: two such games, 2.
        self.assertEqual(sim.merge_stats([game(["Plains"] * 3 + [FILLER] * 4)] * 2)["curve_out_games"], 2)


if __name__ == "__main__":
    unittest.main()
