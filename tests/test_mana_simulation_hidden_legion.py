"""scripts/mana_simulation_hidden_legion.py through its public functions.

Expected values are read off the card texts in data/card-metadata.json
(2026-12-21) and the module's own choices, which its docstring states: which
land it plays first (untapped first, then a fetch land, then two points for
each colour the land would make (Reflecting Pool: what it would copy from the
lands out) and three for Command Tower, Mana Confluence and City of Brass,
ties by the later name), which land a fetch
finds (the most colours the board lacks first, then untapped, then the most
colours), and which Forest-typed land Three Visits and Nature's Lore find
(untapped first, then the most colours the board lacks). Each game runs
through _run_chunk, the function the exporter calls (twice for this deck:
the mana figures and the engine figures), with the shuffle pinned.
The Ur-Dragon's colour identity is {W}{U}{B}{R}{G}.
"""

import importlib
import json
import unittest
from pathlib import Path
from unittest.mock import patch

sim = importlib.import_module("scripts.mana_simulation_hidden_legion")
ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# An instant of the deck ({W}), not a changeling: never a land drop, a mana
# card or a creature here.
FILLER = "Swords to Plowshares"


def pinned_game(seven, rest=(FILLER,) * 12, metadata=METADATA):
    """_run_chunk, one game, the shuffle pinned: ``seven`` is the opening hand
    and ``rest`` the library, drawn from its end (turn 1 draws ``rest[-1]``)."""
    order = list(rest) + list(seven)
    with patch.object(sim.random, "shuffle", lambda cards: cards.__setitem__(slice(None), order)):
        return sim._run_chunk((list(order), metadata, 1))


def turns(stats, *ts):
    """Mana on each of turns ``ts``."""
    return [stats["mana_by_turn"][t][0] for t in ts]


def colours(stats, t):
    """(W, U, B, R, G): the mana of each colour on turn ``t``."""
    return tuple(stats[f"{c}_by_turn"][t][0] for c in "wubrg")


class LandTests(unittest.TestCase):
    def test_reflecting_pool_makes_a_type_another_land_could_produce(self):
        # "{T}: Add one mana of any type that a land you control could
        # produce." Alone it makes nothing; a tapped land counts; colourless
        # is a type. With no other land out it ranks 10, under a Swamp (12)
        # and level with Path of Ancestry (tapped, five colours: 10) and
        # Bonders' Enclave ({C}: 10), which it beats on the later name.
        cases = {
            # Swamp on turn 1; the Pool on turn 2 copies {B}.
            "beside a Swamp": (["Reflecting Pool", "Swamp"], [1, 2], (0, 0, 2, 0, 0)),
            # Path of Ancestry ("This land enters tapped. {T}: Add one mana of
            # any color in your commander's color identity.") on turn 2,
            # tapped: the Pool copies its five colours.
            "beside a tapped Path of Ancestry": (["Reflecting Pool", "Path of Ancestry"], [0, 1],
                                                 (1, 1, 1, 1, 1)),
            # Bonders' Enclave: "{T}: Add {C}."; the Pool copies {C}.
            "beside Bonders' Enclave": (["Reflecting Pool", "Bonders' Enclave"], [0, 2], (0, 0, 0, 0, 0)),
            # Sol Ring ({1}) cannot be paid by a Pool alone.
            "alone, with Sol Ring": (["Reflecting Pool", "Sol Ring"], [0, 0], (0, 0, 0, 0, 0)),
        }
        got = {}
        for label, (cards, _mana, _colours) in cases.items():
            stats = pinned_game(cards + [FILLER] * 5)
            got[label] = (cards, turns(stats, 1, 2), colours(stats, 2))
        self.assertEqual(got, cases)

    def test_the_land_drop_ranks_reflecting_pool_by_what_it_would_make(self):
        # Reflecting Pool: "{T}: Add one mana of any type that a land you
        # control could produce." On an empty battlefield it would make
        # nothing, so it ranks 10 (untapped) and a Swamp ("{T}: Add {B}.")
        # 10 + 2 = 12: the Swamp is the turn-1 land drop (one mana), the Pool
        # comes down on turn 2 and copies {B} (two black mana).
        stats = pinned_game(["Reflecting Pool", "Swamp"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 2, 0, 0)))

    def test_a_fetch_ranks_its_finds_by_what_the_reflecting_pool_really_makes(self):
        # Turn 1 Swamp (12 over the Pool's 10), turn 2 Reflecting Pool (it
        # copies {B}), turn 3 Flooded Strand is drawn and played: the board makes B
        # only, so Raugrin Triome (Island Mountain Plains: U, R, W, three
        # colours the board lacks) goes before Hallowed Fountain (W, U: two).
        # The Triome "enters tapped": turn 3 has the Swamp's {B} and the
        # Pool's one mana of B/U/R/W.
        rest = ["Raugrin Triome", "Hallowed Fountain"] + [FILLER] * 8 + ["Flooded Strand", FILLER, FILLER]
        stats = pinned_game(["Swamp", "Reflecting Pool"] + [FILLER] * 5, rest)
        self.assertEqual((turns(stats, 1, 2, 3), colours(stats, 3)), ([1, 2, 2], (1, 1, 2, 1, 0)))

    def test_a_searched_triome_enters_tapped(self):
        # Three Visits: "Search your library for a Forest card, put it onto
        # the battlefield"; Nature's Lore: "... put that card onto the
        # battlefield". Each Triome: "This land enters tapped." Plains on
        # turn 1, Forest on turn 2; Plains and Forest pay the spell's {1}{G}
        # and the library's one Forest card, the Triome, enters tapped: two
        # mana on turn 2, three on turn 3. Both land drops entered untapped.
        cases = {
            ("Three Visits", "Ketria Triome"): ([1, 2, 3], {1: 0, 2: 0}),
            ("Nature's Lore", "Indatha Triome"): ([1, 2, 3], {1: 0, 2: 0}),
            ("Three Visits", "Zagoth Triome"): ([1, 2, 3], {1: 0, 2: 0}),
        }
        got = {}
        for spell, triome in cases:
            stats = pinned_game(["Plains", "Forest", spell] + [FILLER] * 4, [triome] + [FILLER] * 12)
            got[(spell, triome)] = (turns(stats, 1, 2, 3), stats["tapped_land_turns"])
        self.assertEqual(got, cases)

    def test_the_tapped_land_drop_figure_reads_the_land_drop(self):
        # Turn 1: Forest (12; Indatha Triome ranks 6) and Sol Ring off it.
        # Turn 2 draws Three Visits; the land drop is Indatha Triome ("This
        # land enters tapped."); Forest and Sol Ring pay Three Visits, which
        # puts the library's basic Forest onto the battlefield untapped. The
        # turn's land drop entered tapped: counted on turn 2. Turn 2's mana:
        # two Forests and Sol Ring's {C}{C}.
        stats = pinned_game(["Forest", "Indatha Triome", "Sol Ring"] + [FILLER] * 4,
                            ["Forest"] + [FILLER] * 10 + ["Three Visits", FILLER])
        self.assertEqual((turns(stats, 1, 2), stats["tapped_land_turns"]), ([3, 4], {1: 0, 2: 1}))

    def test_a_land_with_no_entry_stops_the_run_before_it_is_drawn(self):
        # A made-up land at the bottom of the library, under thirteen
        # fillers: the seven and ten draws never reach it. The run stops on
        # it all the same, naming the card and the module. (Every land of the
        # deck is played through the run by the mana-table guard,
        # tests/test_mana_simulation_tables.py.)
        probe = dict(METADATA, **{"Probe Land": {"type_line": "Land", "mana_cost": "", "cmc": 0.0,
                                                  "oracle_text": "{T}: Add {C}.", "colors": []}})
        with self.assertRaisesRegex(ValueError, "mana_simulation_hidden_legion.*Probe Land"):
            pinned_game(["Swamp"] * 3 + [FILLER] * 4, ["Probe Land"] + [FILLER] * 13, metadata=probe)

    def test_a_colourless_land_still_reads(self):
        # Bonders' Enclave: "{T}: Add {C}." Swamp first (12 to 10), then the
        # Enclave: two mana on turn 2, one of them black.
        stats = pinned_game(["Bonders' Enclave", "Swamp"] + [FILLER] * 5)
        self.assertEqual((turns(stats, 1, 2), colours(stats, 2)), ([1, 2], (0, 0, 1, 0, 0)))

    def test_a_fetch_land_is_played_before_a_basic_by_name(self):
        # Each fetch land and a Swamp in the kept seven; the library's one
        # land is an Island (Flooded Strand: "a Plains or Island card";
        # Fabled Passage: "a basic land card ... onto the battlefield
        # tapped", fewer than four lands out). Turn 1 plays the fetch, which
        # finds the Island; turn 2 the Swamp. Turn 1's (W, U, B, R, G), and
        # the mana of turns 1 and 2.
        cases = {"Flooded Strand": ((0, 1, 0, 0, 0), [1, 2]),
                 "Fabled Passage": ((0, 0, 0, 0, 0), [0, 2])}
        for fetch, (turn_one, mana) in cases.items():
            with self.subTest(fetch=fetch):
                stats = pinned_game([fetch, "Swamp"] + [FILLER] * 5, ["Island"] + [FILLER] * 12)
                self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), (turn_one, mana))

    def test_a_fetch_land_is_played_before_an_untapped_dual(self):
        # Flooded Strand and Watery Grave (Land — Island Swamp; "As this land
        # enters, you may pay 2 life. If you don't, it enters tapped.") in
        # the kept seven; the library's one land is an Island, the Strand's
        # only find ("a Plains or Island card"). The fetch ranks first: turn
        # 1 is the Island alone, blue only; turn 2 adds the Grave. Turn 1's
        # (W, U, B, R, G), and the mana of turns 1 and 2.
        stats = pinned_game(["Flooded Strand", "Watery Grave"] + [FILLER] * 5, ["Island"] + [FILLER] * 12)
        self.assertEqual((colours(stats, 1), turns(stats, 1, 2)), ((0, 1, 0, 0, 0), [1, 2]))


class BloomTenderTests(unittest.TestCase):
    def test_bloom_tender_makes_the_colours_of_the_creatures_out(self):
        # "Vivid — {T}: For each color among permanents you control, add one
        # mana of that color." Lands are colourless; Bloom Tender is green,
        # Changeling Outcast ({B}) black. Nameless Inversion is a Kindred
        # Instant: not a permanent. Turn 1 Command Tower; turn 2 the second
        # land, which with the Tower pays Tender's {1}{G}; turn 3 Tender adds
        # one mana of each colour among the creatures out. With Changeling
        # Outcast or Nameless Inversion in the hand, the module casts it on
        # turn 1 ({B} after the Ur-Dragon's {1} less) off the Tower.
        cases = {
            # Tower (W/U/B/R/G), Forest, Tender's {G}.
            "alone": (["Command Tower", "Forest", "Bloom Tender"], [3], (1, 1, 1, 1, 3)),
            # Tower, Swamp, Tender's {B} and {G}.
            "with Changeling Outcast": (["Command Tower", "Swamp", "Bloom Tender", "Changeling Outcast"], [4],
                                        (1, 1, 3, 1, 2)),
            # Tower, Swamp, Tender's {G}.
            "with Nameless Inversion": (["Command Tower", "Swamp", "Bloom Tender", "Nameless Inversion"], [3],
                                        (1, 1, 2, 1, 2)),
        }
        got = {}
        for label, (cards, _mana, _colours) in cases.items():
            stats = pinned_game(cards + [FILLER] * (7 - len(cards)))
            got[label] = (cards, turns(stats, 3), colours(stats, 3))
        self.assertEqual(got, cases)


class OnePoolTests(unittest.TestCase):
    """Legal casts (spendable-mana plan, stage 2): the turn's plays (rocks,
    ramp, mana creatures, cost reducers, changelings) are paid from one pool,
    so mana spent on one card does not pay for another, and a rock's or an
    untapped found land's mana joins that pool as it enters. Card texts:
    Sol Ring {1}, "{T}: Add {C}{C}."; Nature's Lore {1}{G}, "Search your
    library for a Forest card, put that card onto the battlefield" (a basic
    Forest enters untapped; Overgrown Tomb, a Swamp Forest, enters untapped
    for 2 life, which the module pays); Priest of Titania {1}{G}, "{T}: Add
    {G} for each Elf on the battlefield.", from the turn after it enters;
    Realmwalker {2}{G} and Changeling Outcast {B}, changelings, so Dragon
    spells, which the Ur-Dragon's eminence makes cost {1} less ({1}{G} and
    {B}); Forest {G}, Plains {W}. The turn's mana record is still the board
    at the end of the turn (stage 3 changes that reading)."""

    def test_mana_spent_on_a_rock_does_not_pay_for_a_ramp_spell(self):
        # Turn 1: the Forest pays Sol Ring; its {C}{C} cannot pay Nature's
        # Lore's {G}: 3. Turn 2: no land; {G}{C} pay Nature's Lore, which
        # finds the library's Forest: 4.
        stats = pinned_game(["Forest", "Sol Ring", "Nature's Lore"] + [FILLER] * 4,
                            ["Forest"] + [FILLER] * 12)
        self.assertEqual(turns(stats, 1, 2), [3, 4])

    def test_mana_spent_on_a_rock_does_not_pay_for_a_changeling(self):
        # Turn 1: the Forest pays Sol Ring; {C}{C} cannot pay Realmwalker's
        # {1}{G}: no changeling out. Turn 2: the Forest and a {C} pay it.
        stats = pinned_game(["Forest", "Sol Ring", "Realmwalker"] + [FILLER] * 4)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2)], [0, 1])

    def test_mana_spent_on_a_mana_creature_does_not_pay_for_a_changeling(self):
        # Turn 1: Forest, {G}: neither card. Turn 2: the second Forest; {G}{G}
        # pay Priest of Titania, nothing is left for Realmwalker. Turn 3: no
        # land; the two Forests and the Priest (one Elf: {G}) pay it.
        stats = pinned_game(["Forest", "Forest", "Priest of Titania", "Realmwalker"] + [FILLER] * 3)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2, 3)], [0, 0, 1])

    def test_mana_spent_on_a_cost_reducer_does_not_pay_for_a_changeling(self):
        # Dragonlord's Servant {1}{R}: "Dragon spells you cast cost {1} less
        # to cast." Turn 1: Mountain (ranked above the Forest by name), {R}:
        # neither card. Turn 2: the Forest; {R}{G} pay the Servant, nothing
        # is left for Realmwalker (now {G}). Turn 3: no land; the Forest's
        # {G} pays it.
        stats = pinned_game(["Forest", "Mountain", "Dragonlord's Servant", "Realmwalker"] + [FILLER] * 3)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2, 3)], [0, 0, 1])

    def test_an_untapped_land_a_ramp_spell_finds_pays_for_the_next_card(self):
        # Turn 1: Plains (ranked above the Forest by name): {W}. Turn 2: the
        # Forest; {W}{G} pay Nature's Lore, which finds Overgrown Tomb,
        # untapped; its {B} pays Changeling Outcast.
        stats = pinned_game(["Forest", "Plains", "Nature's Lore", "Changeling Outcast"] + [FILLER] * 3,
                            ["Overgrown Tomb"] + [FILLER] * 12)
        self.assertEqual([stats["changelings_by_turn"][t][0] for t in (1, 2)], [0, 1])


if __name__ == "__main__":
    unittest.main()
