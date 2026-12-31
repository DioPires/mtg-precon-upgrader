"""The one cost parser of the mana simulations (``ManaDeck.parse_mana_cost`` in
scripts/mana_engine_lib.py) prices each symbol of a cost's front half or stops
on it (owner decisions of 2026-11-30 and 2026-12-27): a number, {X} and the
colours that the deck declares are read; a two-colour hybrid symbol is one mana
that either of its colours pays; a Phyrexian symbol is paid with 2 life, so it
adds no mana; any other symbol ({C}, another colour, a generic hybrid,
colourless hybrid, hybrid Phyrexian or snow symbol) stops the run. The mana
simulations do not import gate_tags_lib. The parser is tested here once, on
made-up decks; every deck but titan-convergence reads its costs by it, each by
its own colours, and FleetCostTests reads every card of each through its own
deck. titan-convergence has no cost parser: it prices a spell by its mana
value. What pays a symbol is each deck's own test file's.
"""

import importlib
import json
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import mana_engine_lib
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# Each deck module with a cost parser and the colours it reads.
MODULE_COLOURS = {
    "anvil_chorus": "W", "eternal_agony": "BR", "exponential_growth": "UG", "hidden_legion": "WUBRG",
    "hoard_and_bleed": "BR", "stampede_acres": "WUBRG", "the_white_forge": "W", "tidal_legion": "U",
    "verdant_tide": "G", "witherbloom_the_balancer": "BG", "zada_hedron_grinder": "R",
    "gathering_shadow": "UBR", "broodfire_hatchery": "WUBRG", "eternal_harvest": "BG",
    "creeping_corruption": "WUBG", "perpetual_bloom": "WUBRG", "chain_ignition": "UR",
    "scorched_orbit": "WUBRG",
}
NO_PARSER = "titan_convergence"


def module(name):
    return importlib.import_module(f"scripts.mana_simulation_{name}")


class ParserTests(unittest.TestCase):
    """Read off the parser, symbol by symbol: a game shows a misreading only
    where it changes a figure the game records or stops the run. The decks are
    of all five colours, of two, and of one."""

    DECKS = {colours: mana_engine_lib.ManaDeck(
        "probe-deck", colours, f"{{{colours[0]}}}", {"Probe Land": mana_engine_lib.Land(colours[0])}, {}, {})
        for colours in ("WUBRG", "BG", "W")}

    def check(self, colours, cost, **pips):
        """``cost`` reads, for the deck of ``colours``, as these pips: every
        colour of the deck, generic and total 0, no {X} and no hybrid symbol
        where none is given."""
        expected = {**dict.fromkeys(colours, 0), "generic": 0, "total": 0, "X": False, "hybrid": [], **pips}
        with self.subTest(colours=colours, cost=cost):
            try:
                read = self.DECKS[colours].parse_mana_cost(cost)
            except ValueError as refused:
                self.fail(f"not read: {refused}")
            self.assertEqual(read, expected)

    def test_numbers_x_and_the_decks_colours_read_as_literal_pips(self):
        for colours in self.DECKS:
            self.check(colours, "")
            self.check(colours, "{2}", generic=2, total=2)
            for colour in colours:
                self.check(colours, f"{{1}}{{{colour}}}", generic=1, total=2, **{colour: 1})
                self.check(colours, f"{{X}}{{{colour}}}{{{colour}}}", total=2, X=True, **{colour: 2})

    def test_only_the_front_half_of_a_two_part_cost_is_read(self):
        # {X} counts 0 in the total; the back half's pips and its {S} are not read.
        for colours in self.DECKS:
            for colour in colours:
                one, two = f"{{{colour}}}", f"{{{colour}}}" * 2
                self.check(colours, f"{{1}}{one} // {{2}}{two}", generic=1, total=2, **{colour: 1})
                self.check(colours, f"{{X}}{{3}}{one} // {two}", generic=3, total=4, X=True, **{colour: 1})
                self.check(colours, f"{{1}}{one} // {{X}}{{S}}", generic=1, total=2, **{colour: 1})

    def test_a_hybrid_symbol_is_one_mana(self):
        # Whether or not its colours are the deck's. A pair written the other
        # way round and one colour twice are read too (cards print neither),
        # and each symbol of a cost, in its order, a pair printed twice
        # counted twice.
        for colours in self.DECKS:
            for cost, generic, pairs, total in (
                    ("{1}{G/W}", 1, ["GW"], 2), ("{1}{W/G}", 1, ["GW"], 2), ("{1}{W/W}", 1, ["W"], 2),
                    ("{1}{W/U}", 1, ["UW"], 2), ("{1}{B/G}{U/R}{G/W}", 1, ["BG", "UR", "GW"], 4),
                    ("{1}{B/G}{U/R}{B/G}", 1, ["BG", "UR", "BG"], 4), ("{G/W}{G/W}", 0, ["GW", "GW"], 2),
                    ("{B/G}{B/G}", 0, ["BG", "BG"], 2), ("{1}{B/R}{B/R}", 1, ["BR", "BR"], 3),
                    ("{5}{R/G}{R/G}", 5, ["RG", "RG"], 7)):
                self.check(colours, cost, generic=generic, total=total, hybrid=[*map(frozenset, pairs)])

    def test_a_phyrexian_symbol_reads_as_its_mana_part_only(self):
        # {3}{W/P}: three generic mana; the {W/P} is paid with 2 life, also
        # where the colour is not the deck's.
        for colours in self.DECKS:
            for colour in "WUBRG":
                self.check(colours, f"{{3}}{{{colour}/P}}", generic=3, total=3)

    def test_a_symbol_that_is_not_priced_stops_the_run(self):
        # The refusal names the module, the symbol and the cost as the card
        # data gives it, spaces included, but for a cost of two halves, whose
        # front half is trimmed; and it says what the deck does read.
        reads = {"WUBRG": "W, U, B, R and G", "BG": "B and G", "W": "W"}
        for colours, deck in self.DECKS.items():
            others = [("{1}{%s}" % colour, "{%s}" % colour, "{1}{%s}" % colour) for colour in "WUBRG"
                      if colour not in colours]
            for cost, symbol, quoted in (
                    ("{3}{C}", "{C}", "{3}{C}"), ("{1}{2/W}", "{2/W}", "{1}{2/W}"), ("{1}{C/W}", "{C/W}", "{1}{C/W}"),
                    ("{1}{G/W/P}", "{G/W/P}", "{1}{G/W/P}"), ("{1}{S}", "{S}", "{1}{S}"), (" {S} ", "{S}", " {S} "),
                    (" {S} // {W}", "{S}", "{S}"), *others):
                with self.subTest(colours=colours, cost=cost):
                    with self.assertRaises(ValueError) as refused:
                        deck.parse_mana_cost(cost)
                    self.assertEqual(
                        str(refused.exception),
                        f"mana_simulation_probe_deck: {symbol} in {quoted} is not priced here: this module reads "
                        f"numbers, {{X}}, {reads[colours]}, two-colour hybrid symbols and Phyrexian symbols (2 life)")


class FleetCostTests(unittest.TestCase):
    """Every deck's commander and decklist costs (data/card-metadata.json)
    through that deck's own parser, in one loop (check_fleet): no error, the
    total each reads is the card's mana value less its Phyrexian symbols
    (paid with life), and its X flag says whether the front half holds {X}.
    An {X} counts 0 in both totals. A two-part cost is read by its
    front half, whose mana value is the card's, but for the Rooms
    (eternal-agony's two; scorched-orbit's one left the deck in swap round 2
    of 2026-12-10), whose mana value is both doors': their front doors are
    pinned (FRONT_TOTAL), each in its deck (ROOMS). No game shows it: a cost
    misread changes a record without naming the card, and one too dear to pay
    either way changes nothing."""

    # Unholy Annex {2}{B} // Ritual Chamber {3}{B}{B} (mana value 8) and
    # Spiked Corridor {3}{R} // Torture Pit {3}{R} (mana value 8) in
    # eternal-agony (data/card-metadata.json).
    ROOMS = {"eternal-agony": {"Unholy Annex // Ritual Chamber": 3, "Spiked Corridor // Torture Pit": 4}}
    FRONT_TOTAL = {card: total for rooms in ROOMS.values() for card, total in rooms.items()}
    # What test_every_deck_reads_a_cost_as_its_literal_pips gives each deck: the
    # pips of its colours, the whole cost's total, and what those pips read as.
    FIVE_COLOURS = ("{W}{B}{B}{G}", 9, {"W": 1, "U": 0, "B": 2, "R": 0, "G": 1})
    READ = {
        "anvil_chorus": ("{W}", 6, {"W": 1}),
        "eternal_agony": ("{B}{R}{R}", 8, {"B": 1, "R": 2}),
        "exponential_growth": ("{U}{G}{G}", 8, {"U": 1, "G": 2}),
        "hidden_legion": FIVE_COLOURS,
        "hoard_and_bleed": ("{B}{B}{R}", 8, {"B": 2, "R": 1}),
        "stampede_acres": FIVE_COLOURS,
        "the_white_forge": ("{W}{W}", 7, {"W": 2}),
        "tidal_legion": ("{U}{U}", 7, {"U": 2}),
        "verdant_tide": ("{G}", 6, {"G": 1}),
        "witherbloom_the_balancer": ("{B}{G}{G}", 8, {"B": 1, "G": 2}),
        "zada_hedron_grinder": ("{R}", 6, {"R": 1}),
        "gathering_shadow": ("{U}{B}{B}", 8, {"U": 1, "B": 2, "R": 0}),
        "broodfire_hatchery": FIVE_COLOURS,
        "eternal_harvest": ("{B}{B}{G}", 8, {"B": 2, "G": 1}),
        "creeping_corruption": ("{W}{U}{U}{G}", 9, {"W": 1, "U": 2, "B": 0, "G": 1}),
        "perpetual_bloom": FIVE_COLOURS,
        "chain_ignition": ("{U}{U}{R}", 8, {"U": 2, "R": 1}),
        "scorched_orbit": FIVE_COLOURS,
    }

    def decks(self):
        return sorted(path.name for path in (ROOT / "data" / "commanders").iterdir() if path.is_dir())

    def deck_costs(self, deck_id):
        deck = json.loads((ROOT / "data" / "commanders" / deck_id / "deck.json").read_text())
        names = [deck["commander"]] + ([deck["partner"]] if deck.get("partner") else []) + [
            entry["name"] for entry in deck["decklist"]]
        return {name: (METADATA[name].get("mana_cost") or "", METADATA[name].get("cmc") or 0) for name in names}

    def fleet_costs(self):
        """{deck id: {card: (mana cost, mana value)}} for every deck whose
        module has a cost parser."""
        return {deck_id: self.deck_costs(deck_id) for deck_id in self.decks()
                if deck_id.replace("-", "_") != NO_PARSER}

    def check_fleet(self, fleet):
        """Run each deck's costs through that deck's own parser; raise
        AssertionError naming the deck and the card on a refusal or on a
        total that is not the card's mana value (or its front door's, for a
        Room) less its Phyrexian symbols."""
        for deck_id, costs in fleet.items():
            parse = module(deck_id.replace("-", "_")).ENGINE.parse_mana_cost
            for card, (cost, cmc) in costs.items():
                try:
                    pips = parse(cost)
                except ValueError as exc:
                    raise AssertionError(f"{deck_id}: {card} ({cost}): {exc}") from exc
                front = cost.split("//")[0]
                want = self.FRONT_TOTAL.get(card, cmc) - len(re.findall(r"\{[WUBRG]/P\}", front))
                if pips["total"] != want:
                    raise AssertionError(f"{deck_id}: {card} ({cost}): total {pips['total']}, expected {want}")
                if bool(pips["X"]) != ("{X}" in front):
                    raise AssertionError(f"{deck_id}: {card} ({cost}): X {pips['X']}, expected {'{X}' in front}")

    def test_the_modules_cover_every_deck(self):
        modules = {deck_id.replace("-", "_") for deck_id in self.decks()}
        self.assertEqual(modules - {NO_PARSER}, set(MODULE_COLOURS))
        self.assertIn(NO_PARSER, modules)
        self.assertFalse(hasattr(module(NO_PARSER).ENGINE, "parse_mana_cost"))

    def test_every_deck_reads_a_cost_as_its_literal_pips(self):
        # One cost a deck, of its own colours in unlike numbers, with every
        # kind of symbol that ParserTests reads: {X}, three generic, a hybrid
        # symbol of each of two pairs and a Phyrexian symbol, which adds none.
        for name, (pips, total, read) in self.READ.items():
            with self.subTest(module=name):
                self.assertEqual(
                    module(name).ENGINE.parse_mana_cost("{X}{3}" + pips + "{B/G}{U/R}{W/P} // {S}"),
                    {**read, "generic": 3, "X": True, "hybrid": [frozenset("BG"), frozenset("UR")], "total": total})
        self.assertEqual({name: "".join(read) for name, (_, _, read) in self.READ.items()}, MODULE_COLOURS)

    def test_every_deck_card_cost_is_read_by_its_deck_module(self):
        fleet = self.fleet_costs()
        # Each pinned Room is in the deck it is pinned for.
        self.assertEqual({deck_id: sorted(card for card in rooms if card in fleet[deck_id])
                          for deck_id, rooms in self.ROOMS.items()},
                         {deck_id: sorted(rooms) for deck_id, rooms in self.ROOMS.items()})
        self.check_fleet(fleet)

    def test_each_deck_is_read_by_its_own_colours(self):
        # Control, through the fleet loop: one the-white-forge card given
        # {U}{U} is refused by the-white-forge's declaration, of {W} alone,
        # naming the deck and the card; perpetual-bloom's, on the same engine,
        # prices it (two mana). So the loop reads each deck by its own module.
        fleet = self.fleet_costs()
        card = next(iter(fleet["the-white-forge"]))
        fleet["the-white-forge"] = dict(fleet["the-white-forge"], **{card: ("{U}{U}", 2)})
        with self.assertRaises(AssertionError) as raised:
            self.check_fleet(fleet)
        # The refusal itself, for the-white-forge's own declaration, naming the symbol.
        self.assertIn(f"the-white-forge: {card} ({{U}}{{U}}): mana_simulation_the_white_forge: {{U}} in "
                      "{U}{U} is not priced here", str(raised.exception))
        self.assertEqual(module("perpetual_bloom").ENGINE.parse_mana_cost("{U}{U}")["total"], 2)


if __name__ == "__main__":
    unittest.main()
