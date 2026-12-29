"""Every deck's mana simulation that has a cost parser prices each symbol of a
cost's front half or stops on it (owner decisions of 2026-11-30): a number,
{X} and the colours its parser reads are read; a two-colour hybrid symbol is
one mana that either of its colours pays in perpetual-bloom and the sixteen
modules on the shared engine; a Phyrexian symbol is paid with 2 life, so it
adds no mana; any other symbol ({C}, a colour outside the
parser's colours, a two-colour hybrid symbol in the one module other than
those seventeen, a generic hybrid, colourless hybrid, hybrid Phyrexian or snow
symbol) stops the module. The mana simulations do not import gate_tags_lib: of
the 18 with a cost parser, 2 have their own, and anvil-chorus,
broodfire-hatchery, chain-ignition, creeping-corruption, eternal-agony,
eternal-harvest, exponential-growth, gathering-shadow, hidden-legion,
hoard-and-bleed, scorched-orbit, stampede-acres, tidal-legion, verdant-tide,
witherbloom-the-balancer and zada-hedron-grinder share the one in
scripts/mana_engine_lib.py, the engine they run on (it reads hybrid symbols for
every deck on it: owner decision of 2026-12-27). titan-convergence's module has
no cost parser: it prices a spell by its mana value.
"""

import importlib
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
METADATA = json.loads((ROOT / "data" / "card-metadata.json").read_text())
# Each module with a cost parser and the colours it reads, as its parser's
# keys hold them.
MODULE_COLOURS = {
    "anvil_chorus": "W", "eternal_agony": "BR", "exponential_growth": "UG", "hidden_legion": "WUBRG",
    "hoard_and_bleed": "BR", "stampede_acres": "WUBRG", "the_white_forge": "W", "tidal_legion": "U",
    "verdant_tide": "G", "witherbloom_the_balancer": "BG", "zada_hedron_grinder": "R",
    "gathering_shadow": "UBR", "broodfire_hatchery": "WUBRG", "eternal_harvest": "BG",
    "creeping_corruption": "WUBG", "perpetual_bloom": "WUBRG", "chain_ignition": "UR",
    "scorched_orbit": "WUBRG",
}
# The modules that price a two-colour hybrid symbol.
HYBRID = {"anvil_chorus", "broodfire_hatchery", "hidden_legion", "stampede_acres", "tidal_legion", "zada_hedron_grinder",
          "chain_ignition", "gathering_shadow", "eternal_agony", "eternal_harvest", "exponential_growth",
          "creeping_corruption", "perpetual_bloom", "scorched_orbit", "witherbloom_the_balancer", "hoard_and_bleed",
          "verdant_tide"}
NO_PARSER = "titan_convergence"


def module(name):
    return importlib.import_module(f"scripts.mana_simulation_{name}")


def expected(name, **pips):
    """The literal pips of a cost for module ``name``: every colour it reads,
    generic, total and X, with ``pips`` set and the rest 0 (False for X)."""
    result = {colour: 0 for colour in MODULE_COLOURS[name]}
    result.update(generic=0, total=0, X=False)
    if name in HYBRID:
        result["hybrid"] = []
    result.update(pips)
    return result


class SymbolTableTests(unittest.TestCase):
    """Read off each parser, symbol by symbol: a game shows a misreading only
    where it changes a figure the game records or stops the run."""

    def read(self, name, cost):
        pips = module(name).parse_mana_cost(cost)
        return {key: pips[key] for key in expected(name)}

    def test_each_colour_and_x_reads_as_literal_pips(self):
        for name, colours in MODULE_COLOURS.items():
            with self.subTest(module=name, cost="{2}"):
                self.assertEqual(self.read(name, "{2}"), expected(name, generic=2, total=2))
            for colour in colours:
                with self.subTest(module=name, cost=f"{{1}}{{{colour}}}"):
                    self.assertEqual(self.read(name, f"{{1}}{{{colour}}}"),
                                     expected(name, generic=1, total=2, **{colour: 1}))
                with self.subTest(module=name, cost=f"{{X}}{{{colour}}}{{{colour}}}"):
                    self.assertEqual(self.read(name, f"{{X}}{{{colour}}}{{{colour}}}"),
                                     expected(name, total=2, X=True, **{colour: 2}))

    def test_only_the_front_half_of_a_two_part_cost_is_read(self):
        # {1}{c} // {2}{c}{c}: the front half's pips, one generic and one {c}.
        for name, colours in MODULE_COLOURS.items():
            colour = colours[0]
            cost = f"{{1}}{{{colour}}} // {{2}}{{{colour}}}{{{colour}}}"
            with self.subTest(module=name, cost=cost):
                self.assertEqual(self.read(name, cost), expected(name, generic=1, total=2, **{colour: 1}))

    def test_a_hybrid_symbol_is_one_mana_where_a_module_prices_it(self):
        # A pair written the other way round and one colour twice are read too
        # (cards print neither), and each symbol of a cost, in its order, a
        # pair printed twice counted twice.
        for name in HYBRID:
            for cost, pairs, total in (("{1}{G/W}", ["GW"], 2), ("{1}{W/G}", ["GW"], 2), ("{1}{W/W}", ["W"], 2),
                                       ("{1}{B/G}{U/R}{G/W}", ["BG", "UR", "GW"], 4),
                                       ("{1}{B/G}{U/R}{B/G}", ["BG", "UR", "BG"], 4)):
                with self.subTest(module=name, cost=cost):
                    try:
                        read = self.read(name, cost)
                    except ValueError as refused:
                        self.fail(f"not read: {refused}")
                    self.assertEqual(read, expected(name, generic=1, total=total, hybrid=[*map(frozenset, pairs)]))

    def test_a_phyrexian_symbol_reads_as_its_mana_part_only(self):
        # {3}{W/P}: three generic mana; the {W/P} is paid with 2 life.
        for name in MODULE_COLOURS:
            with self.subTest(module=name):
                self.assertEqual(self.read(name, "{3}{W/P}"), expected(name, generic=3, total=3))

    def test_a_symbol_a_module_does_not_price_stops_it(self):
        for name, colours in MODULE_COLOURS.items():
            others = [f"{{1}}{{{colour}}}" for colour in "WUBRG" if colour not in colours]
            refused = ["{3}{C}", "{1}{2/W}", "{1}{C/W}", "{1}{G/W/P}", "{1}{S}", *others]
            if name not in HYBRID:
                refused.append("{1}{G/W}")
            for cost in refused:
                symbol = re.findall(r"\{[^}]+\}", cost)[-1]
                with self.subTest(module=name, cost=cost):
                    with self.assertRaises(ValueError) as raised:
                        module(name).parse_mana_cost(cost)
                    message = str(raised.exception)
                    self.assertIn(f"mana_simulation_{name}", message)
                    self.assertIn(symbol, message)
                    if name not in HYBRID:
                        self.assertIn("mana_simulation_perpetual_bloom.py", message)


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
            parse = module(deck_id.replace("-", "_")).parse_mana_cost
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
        self.assertFalse(hasattr(module(NO_PARSER), "parse_mana_cost"))

    def test_every_deck_card_cost_is_read_by_its_deck_module(self):
        fleet = self.fleet_costs()
        # Each pinned Room is in the deck it is pinned for.
        self.assertEqual({deck_id: sorted(card for card in rooms if card in fleet[deck_id])
                          for deck_id, rooms in self.ROOMS.items()},
                         {deck_id: sorted(rooms) for deck_id, rooms in self.ROOMS.items()})
        self.check_fleet(fleet)

    def test_the_ramp_spell_costs_a_module_holds_are_read(self):
        # The land-search sorceries' costs written in the modules (RAMP_DEFS),
        # against the cards' mana values.
        for name in MODULE_COLOURS:
            ramp = getattr(module(name), "RAMP_DEFS", {})
            for card, definition in ramp.items():
                with self.subTest(module=name, card=card):
                    pips = module(name).parse_mana_cost(definition["mana_cost"])
                    self.assertEqual((definition["mana_cost"], pips["total"]),
                                     (METADATA[card]["mana_cost"], METADATA[card]["cmc"]))

    def test_each_deck_is_read_by_its_own_parser(self):
        # Control, through the fleet loop: one the-white-forge card given
        # {G/W}{G/W} stops the-white-forge's parser, naming the deck and the
        # card; perpetual-bloom's parser would price it (two mana).
        fleet = self.fleet_costs()
        card = next(iter(fleet["the-white-forge"]))
        fleet["the-white-forge"] = dict(fleet["the-white-forge"], **{card: ("{G/W}{G/W}", 2)})
        with self.assertRaises(AssertionError) as raised:
            self.check_fleet(fleet)
        # The refusal itself, from the-white-forge's own module, naming the symbol.
        self.assertIn(f"the-white-forge: {card} ({{G/W}}{{G/W}}): mana_simulation_the_white_forge: {{G/W}} in "
                      "{G/W}{G/W} is not priced here", str(raised.exception))
        self.assertEqual(module("perpetual_bloom").parse_mana_cost("{G/W}{G/W}")["total"], 2)


if __name__ == "__main__":
    unittest.main()
