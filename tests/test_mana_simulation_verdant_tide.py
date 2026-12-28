"""scripts/mana_simulation_verdant_tide.py through its public functions.

Expected values are read off the card texts (data/card-metadata.json) and the
hand-read mana table (tests/fixtures/goldfish_mana.json): Eladamri, Korvecdal
costs {1}{G}{G}; Snow-Covered Forest adds {G}; Oran-Rief, the Vastwood "enters
tapped. {T}: Add {G}."; Path of Ancestry "enters tapped. {T}: Add one mana of
any color in your commander's color identity." (Eladamri is mono-green: {G});
The Shire "enters tapped unless you control a legendary creature. {T}: Add
{G}." (the module reads no legendary creature for it: always tapped, a floor); Three
Tree City "{T}: Add {C}." with no enters-tapped clause (its {2} ability is not
read: a floor); Wirewood Lodge and Rogue's Passage "{T}: Add {C}."; Growing
Rites of Itlimoc is a transform card whose front face is a Legendary
Enchantment ({2}{G}), not a land; Llanowar Elves {G}, adds {G} from the turn
after it enters; Nature's Lore {1}{G}, "Search your library for a Forest card,
put that card onto the battlefield" (untapped: a Snow-Covered Forest enters
untapped).

How the module ranks the land drop (its choice): an untapped land before a
tapped one, a Snow-Covered Forest first among them, a land that makes {G}
before one that makes {C}; equal ranks go by name, last name first.
"""

import importlib
import json
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_verdant_tide")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
FOREST = "Snow-Covered Forest"
# An instant of the deck's colour ({2}{G}): never a land drop or a mana card here.
FILLER = "Beast Within"


def one_game(seven, draws=(), bottom=(), metadata=METADATA, filler=FILLER):
    """run_simulation (the function the exporter runs for this deck, twice)
    over one pinned game: ``seven`` padded with fillers is the opening hand
    (the deck's last seven cards), ``draws`` are the draws of turns 1, 2, ...
    in order, and ``bottom`` sits at the library's bottom under twelve
    fillers. Every game the run deals (a mulligan too) is dealt from this
    order."""
    seven = list(seven) + [filler] * (7 - len(seven))
    order = list(bottom) + [filler] * 12 + list(reversed(draws)) + seven
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim.run_simulation(list(order), metadata, 1)


def figures(stats, turn):
    """The published figures of one game on ``turn``: total mana, {G}
    available, and whether Eladamri ({1}{G}{G}) was castable by then."""
    return (stats["mana_by_turn"][turn][0], stats["g_by_turn"][turn][0], stats["commander_by_turn"][turn])


class LandTableTests(unittest.TestCase):

    def test_lands_that_enter_tapped_and_make_green(self):
        # Oran-Rief, Path of Ancestry, The Shire: tapped, then {G}. (A) Forest,
        # then the land on turn 2: tapped, so one mana and a tapped land drop.
        # (B) Forest, Forest, the land on turn 3: two mana that turn, so
        # Eladamri waits for turn 4, when three {G} pay him.
        for land in ("Oran-Rief, the Vastwood", "Path of Ancestry", "The Shire"):
            with self.subTest(land=land):
                second = one_game([FOREST, land])
                third = one_game([FOREST, FOREST, land])
                self.assertEqual(
                    (figures(second, 2), second["tapped_land_turns"], figures(third, 3), figures(third, 4)),
                    ((1, 1, 0), {1: 0, 2: 1}, (2, 2, 0), (3, 3, 1)))

    def test_three_tree_city_enters_untapped_and_makes_colourless(self):
        # (A) Forest, then Three Tree City on turn 2: untapped, {G} and {C};
        # turn 3 still one {G}. (B) Forest, Forest, the City on turn 3: {G}{G}
        # and {C} pay Eladamri that turn.
        second = one_game([FOREST, "Three Tree City"])
        third = one_game([FOREST, FOREST, "Three Tree City"])
        self.assertEqual(
            (figures(second, 2), second["tapped_land_turns"], figures(second, 3), figures(third, 3)),
            ((2, 1, 0), {1: 0, 2: 0}, (2, 1, 0), (3, 2, 1)))

    def test_three_tree_city_ranks_below_a_land_that_makes_green(self):
        # The module's ranking (its choice): Three Tree City, an untapped {C}
        # land, ranks as Rogue's Passage, below Nykthos (kept as one {G}).
        # Nykthos is the first land drop: {G} on turn 1.
        stats = one_game(["Three Tree City", "Nykthos, Shrine to Nyx"])
        self.assertEqual(figures(stats, 1), (1, 1, 0))

    def test_an_untapped_green_land_ranks_above_three_tree_city(self):
        # Three Tree City, Garden of Freyalise (the land face of Disciple of
        # Freyalise: "As this land enters, you may pay 3 life. If you don't,
        # it enters tapped." and "{T}: Add {G}."; the 3 life is always paid,
        # the kept reading) and Llanowar Elves ({G}, "{T}: Add {G}."). The
        # Garden ranks first: {G} casts the Elves on turn 1. Turn 2: the
        # City's {C}, the Garden's {G} and the Elves' {G} pay Eladamri
        # ({1}{G}{G}).
        stats = one_game(["Three Tree City", "Disciple of Freyalise // Garden of Freyalise", "Llanowar Elves"])
        self.assertEqual((figures(stats, 1), figures(stats, 2)), ((1, 1, 0), (3, 2, 1)))

    def test_a_kept_passage_ranks_above_a_colourless_land(self):
        # Elven Passage and Fabled Passage stand as untapped lands that make
        # {G} (kept readings): each ranks above Three Tree City and Rogue's
        # Passage ({C}): {G} on turn 1.
        for passage in ("Elven Passage", "Fabled Passage"):
            for colourless in ("Three Tree City", "Rogue's Passage"):
                with self.subTest(passage=passage, colourless=colourless):
                    self.assertEqual(figures(one_game([colourless, passage]), 1), (1, 1, 0))

    def test_growing_rites_of_itlimoc_is_not_played_as_a_land(self):
        # Growing Rites in the opening hand beside two Forests: two lands in
        # the hand, two land drops, two mana on turn 3 (the Rites stay a
        # spell in the hand).
        stats = one_game(["Growing Rites of Itlimoc", FOREST, FOREST])
        self.assertEqual((stats["hand_land_counts"], figures(stats, 3)), (Counter({2: 1}), (2, 2, 0)))

    def test_the_published_composition_counts_growing_rites_as_a_spell(self):
        # The exporter's deckComposition is classify_cards' count, which the
        # simulation run does not reach (the exporter reads the deck from
        # deck.json). Growing Rites of Itlimoc (front face a Legendary
        # Enchantment) is a spell; Disciple of Freyalise // Garden of
        # Freyalise (a modal card played by its land face) and a Snow-Covered
        # Forest are lands.
        classified = sim.classify_cards(
            ["Growing Rites of Itlimoc", "Disciple of Freyalise // Garden of Freyalise", FOREST], METADATA)
        self.assertEqual((classified["lands"], classified["spells"]),
                         (["Disciple of Freyalise // Garden of Freyalise", FOREST], ["Growing Rites of Itlimoc"]))

    def test_the_tapped_land_drop_figure_counts_the_land_drop(self):
        # Turn 1: Forest, Llanowar Elves. Turn 2: Oran-Rief (tapped) is the
        # land drop; Forest and the Elves pay Nature's Lore, which puts the
        # library's Snow-Covered Forest onto the battlefield untapped. The
        # land drop entered tapped: turn 2 counts one. (The turn's highest
        # point is point 0, the Forest and the Elves, {G}{G}; after the Lore
        # only the found Forest's {G} is left, so Eladamri waits.)
        stats = one_game([FOREST, "Llanowar Elves", "Nature's Lore", "Oran-Rief, the Vastwood"], bottom=[FOREST])
        self.assertEqual((stats["tapped_land_turns"], figures(stats, 2)), ({1: 0, 2: 1}, (2, 2, 0)))

    def test_kept_readings_are_unchanged(self):
        # Kept stand-ins (decision 3): Elven Passage, Fabled Passage and
        # Nykthos each make one {G}, untapped. Forest, then the land: {G}{G}.
        for land in ("Elven Passage", "Fabled Passage", "Nykthos, Shrine to Nyx"):
            with self.subTest(land=land):
                self.assertEqual(figures(one_game([FOREST, land]), 2), (2, 2, 0))

    def test_a_colourless_land_still_makes_colourless(self):
        # Forest, Forest, then Wirewood Lodge or Rogue's Passage ({C}): {G}{G}
        # and {C} pay Eladamri on turn 3.
        for land in ("Wirewood Lodge", "Rogue's Passage"):
            with self.subTest(land=land):
                self.assertEqual(figures(one_game([FOREST, FOREST, land]), 3), (3, 2, 1))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under twelve fillers:
        # the seven and ten draws never reach it. The run stops on it all the
        # same, naming the card and the module, instead of reading it as
        # colourless. (Every land of the deck is played through the run by
        # the mana-table guard, tests/test_mana_simulation_tables.py.)
        metadata = {**METADATA, "Probe Land": {"type_line": "Land", "oracle_text": "", "cmc": 0}}
        with self.assertRaisesRegex(ValueError, "mana_simulation_verdant_tide: .*Probe Land"):
            one_game([FOREST] * 3, bottom=["Probe Land"], metadata=metadata)


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's mana cards are
    paid from one pool, so mana spent on one card does not pay for another,
    and a rock's or an untapped found Forest's mana joins that pool as it
    enters. Card texts: Sol Ring {1}, "{T}: Add {C}{C}."; Llanowar Elves {G},
    "{T}: Add {G}.", from the turn after it enters; Priest of Titania {1}{G}
    (the module's stand-in: two {G} from the turn after it enters); Nature's
    Lore {1}{G}, "Search your library for a Forest card, put that card onto
    the battlefield" (a Snow-Covered Forest enters untapped). The turn's
    mana is its highest point (stage 3)."""

    def test_a_forest_that_paid_for_sol_ring_does_not_pay_for_a_mana_creature(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Llanowar
        # Elves' {G}: points {G}, then {C}{C}: 2. Turn 2: the Forest and Sol
        # Ring (3, point 0); the Forest pays the Elves, which make nothing
        # that turn. Turn 3: the Forest, Sol Ring and the Elves, 4.
        stats = one_game([FOREST, "Sol Ring", "Llanowar Elves"])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [2, 3, 4])

    def test_an_untapped_forest_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: Forest pays Llanowar Elves. Turn 2: the second Forest; the
        # two Forests and the Elves ({G}{G}{G}, point 0) pay Nature's Lore
        # ({1}{G}), which finds the library's Forest untapped; its {G} and the
        # {G} left pay Priest of Titania: highest point 3. Turn 3: three
        # Forests, the Elves and the Priest's two {G}, 6.
        stats = one_game([FOREST, FOREST, "Llanowar Elves", "Nature's Lore", "Priest of Titania"], bottom=[FOREST])
        self.assertEqual([stats["mana_by_turn"][t][0] for t in (1, 2, 3)], [1, 3, 6])


class EmptySearchTests(unittest.TestCase):
    """A ramp sorcery with no Forest left in the library is not cast. Card
    texts: Nature's Lore and Three Visits {1}{G}, a Forest card onto the
    battlefield; Cultivate {2}{G}, up to two basic lands, one onto the
    battlefield tapped, the other to the hand; Skyshroud Claim {3}{G}, up to
    two Forest cards onto the battlefield; Priest of Titania {1}{G} (two {G}
    from the next turn, the module's stand-in); Necklace of Girion {2}{G},
    "{T}: Add {G}." """

    def test_a_ramp_spell_with_no_forest_to_find_is_not_cast(self):
        # Each game turns up the sorcery and a mana card the module casts
        # after it on the turn whose Forests pay for one of the two; no draw
        # is a land. With no Forest in the library the other card is cast.
        # Lore or Visits: turn 2, the Priest: two Forests and {G}{G}, 4 on
        # turn 3. With one Forest it is cast: three Forests, 3 on turn 3.
        # Cultivate: turn 3, the Necklace: 4 on turns 4 and 5. With one
        # Forest: four Forests on turn 4 cast the Necklace, 5 on turn 5.
        # Skyshroud Claim: turn 4 draws the Necklace, cast with three of the
        # four {G}: 5 on turns 5 and 6. With one Forest: five Forests on turn
        # 5 cast the Necklace, 6 on turn 6.
        priest, necklace = "Priest of Titania", "Necklace of Girion"
        claim = [FOREST] * 4 + ["Skyshroud Claim"]
        cases = [
            ("Nature's Lore", [FOREST] * 2 + ["Nature's Lore", priest], [], [1, 2, 4], [1, 2, 3]),
            ("Three Visits", [FOREST] * 2 + ["Three Visits", priest], [], [1, 2, 4], [1, 2, 3]),
            ("Cultivate", [FOREST] * 3 + ["Cultivate", necklace], [], [1, 2, 3, 4, 4], [1, 2, 3, 4, 5]),
            ("Skyshroud Claim", claim, [FILLER] * 3 + [necklace], [1, 2, 3, 4, 5, 5], [1, 2, 3, 4, 5, 6]),
        ]
        for card, seven, draws, without, with_one in cases:
            for bottom, want in (([], without), ([FOREST], with_one)):
                with self.subTest(card=card, library=bottom):
                    stats = one_game(seven, draws=draws, bottom=bottom)
                    self.assertEqual([stats["mana_by_turn"][t][0] for t in range(1, len(want) + 1)], want)


# A card of the deck ({5}{G}{G}{G}) that is neither a land nor a mana card,
# and that no board of these games can cast.
COSTLY = "Craterhoof Behemoth"


class SpendableManaTests(unittest.TestCase):
    """The reading (spendable-mana plan, stage 3, decisions 2 and 3, owner-
    approved 2026-11-30): a turn's figures are read at its points, point 0
    after the land drop and one after each mana card the module pays for,
    each the pool left plus the mana of what entered that turn (a rock, an
    untapped Forest a ramp spell found; a mana creature makes nothing the
    turn it enters). Total mana and {G} each take their own highest point;
    Eladamri, Korvecdal ({1}{G}{G}) and a spell in the hand count as castable
    when one point pays for them. Card texts: Snow-Covered Forest "{T}: Add
    {G}."; Necklace of Girion {2}{G}, "{T}: Add {G}."; Sol Ring {1}, "{T}:
    Add {C}{C}."; Nature's Lore {1}{G} (an untapped Forest from the library);
    Beast Within {2}{G}; Lightning Greaves {2}; Heroic Intervention {1}{G};
    Craterhoof Behemoth {5}{G}{G}{G}.

    The deck has no hand in which a rock cast that turn casts Eladamri: its
    one rock that nets mana, Sol Ring, is paid with a {G} unless a {C} is
    out, and a point 0 that leaves {G}{G} and one more after that payment
    already pays for him. Its test asserts the missing {G} instead."""

    def test_lands_that_pay_for_a_rock_do_not_count_beside_it(self):
        # The kept seven: three Forests, Necklace of Girion and three
        # Craterhoofs. Turn 3: {G}{G}{G} (point 0) pay the Necklace, which
        # adds {G}: highest point 3, not the four the board makes at the end
        # of the turn.
        stats = one_game([FOREST] * 3 + ["Necklace of Girion"], filler=COSTLY)
        self.assertEqual(figures(stats, 3), (3, 3, 1))

    def test_the_rocks_mana_counts_from_the_next_turn(self):
        # Turn 4 (no land drop): three Forests and the Necklace, 4.
        stats = one_game([FOREST] * 3 + ["Necklace of Girion"], filler=COSTLY)
        self.assertEqual(figures(stats, 4), (4, 4, 1))

    def test_lands_that_pay_for_a_ramp_spell_do_not_also_cast_the_commander(self):
        # The kept seven: two Forests, Nature's Lore and four Craterhoofs; a
        # Forest at the library's bottom. Turn 2: {G}{G} (point 0) pay the
        # Lore; the Forest it finds adds {G}: no point pays Eladamri. Turn 3
        # (no land drop): three Forests pay him.
        stats = one_game([FOREST, FOREST, "Nature's Lore"], bottom=[FOREST], filler=COSTLY)
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((2, 2, 0), (3, 3, 1)))

    def test_sol_ring_cast_this_turn_raises_the_total_but_leaves_one_green(self):
        # The kept seven: two Forests and five Craterhoofs; turn 2 draws Sol
        # Ring. Turn 2: {G}{G} (point 0); one pays Sol Ring: {G}{C}{C}, 3,
        # one {G} short of Eladamri. {G} is read at its own highest point,
        # point 0: 2. Turn 3 (no land drop): {G}{G}{C}{C} pay him.
        stats = one_game([FOREST, FOREST], draws=[COSTLY, "Sol Ring"], filler=COSTLY)
        self.assertEqual((figures(stats, 2), figures(stats, 3)), ((3, 2, 0), (4, 2, 1)))

    def test_lands_that_pay_for_a_ramp_spell_do_not_also_make_a_spell_castable(self):
        # The kept seven: two Forests, Nature's Lore, Beast Within ({2}{G})
        # and three Craterhoofs; a Forest at the library's bottom. Turn 2:
        # {G}{G}, then the found Forest's {G}: neither point pays Beast
        # Within. Turn 3: three Forests do.
        stats = one_game([FOREST, FOREST, "Nature's Lore", "Beast Within"], bottom=[FOREST], filler=COSTLY)
        self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2, 3)], [0, 0, 1])

    def test_sol_ring_cast_this_turn_makes_a_colourless_spell_castable(self):
        # The kept seven: a Forest, Sol Ring, one spell and four Craterhoofs.
        # Turn 1: the Forest pays Sol Ring: {C}{C} pays Lightning Greaves
        # ({2}) but not Heroic Intervention ({1}{G}): the {G} is spent.
        found = {spell: one_game([FOREST, "Sol Ring", spell], filler=COSTLY)["castable_spell_by_turn"][1]
                 for spell in ("Lightning Greaves", "Heroic Intervention")}
        self.assertEqual(found, {"Lightning Greaves": 1, "Heroic Intervention": 0})

    def test_a_two_faced_card_is_legendary_by_its_front_face(self):
        # A made-up {G}{G} creature that transforms: a spell cast from the
        # hand has its front face's type line. The kept seven: a Forest,
        # Delighted Halfling ({G}, "{T}: Add {C}." or "one mana of any color.
        # Spend this mana only to cast a legendary spell"), the creature and
        # four Craterhoofs. Turn 1: the Halfling. Turn 2: the Forest's {G} and
        # the Halfling's, {G} for a legendary front face, else {C}.
        for type_line, second in (("Creature // Legendary Creature", 0), ("Legendary Creature // Creature", 1)):
            with self.subTest(type_line=type_line):
                metadata = {**METADATA, "Probe Creature": {"type_line": type_line, "layout": "transform",
                                                           "mana_cost": "{G}{G}", "cmc": 2}}
                stats = one_game([FOREST, "Delighted Halfling", "Probe Creature"], [COSTLY, COSTLY],
                                 metadata=metadata, filler=COSTLY)
                self.assertEqual([stats["castable_spell_by_turn"][t] for t in (1, 2)], [0, second])


if __name__ == "__main__":
    unittest.main()
