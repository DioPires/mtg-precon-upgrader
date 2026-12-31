#!/usr/bin/env python3
"""Measure how many creatures the goldfish of witherbloom-the-balancer has out
as a turn begins: the numbers its mana simulation assumes (``commander_less``
in mana_simulation_witherbloom_the_balancer.py) are these means, rounded.

    uv run python scripts/measure_witherbloom_creatures.py

After a change to the deck's list, or one that moves its goldfish's figures,
first re-export its simulation.json, then run this. Where a rounded mean and the
declared number differ on turns 1 to 7, write the new numbers, the means and the
date in the declaration, in the module's notes and in the exporter's
``COMMANDER_TIMING_METHOD``, and export again. The last number stands for every
later turn, whatever its mean.

It plays the exporter's own goldfish, its games and seeds unchanged, and reads
the battlefield at the first pricing of the commander each turn: after the land
drop, before any cast. Counted are the creatures that take {1} off her cost
there but for those the mana simulation counts by itself (``counted``), over
the games in which she was not cast on an earlier turn. The run stops when its
figures by turn are not those of the committed simulation.json: the file is
stale, or the reading changed the games.
"""

import json
import statistics
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))

import export_simulation_results as exporter
import mana_simulation_witherbloom_the_balancer as sim

ROOT = Path(__file__).resolve().parent.parent
FOLDER = ROOT / "data" / "commanders" / sim.DECK.deck_id
LESS = sim.DECK.commander_less
TURNS = range(1, exporter.NUM_TURNS + 1)
RUN_CHUNK, MERGE = exporter._run_goldfish_chunk, exporter.merge_goldfish_stats


def read_chunk(chunk: tuple) -> tuple[dict, list[dict[int, int]]]:
    """The exporter's worker, and for each of its games the count on each turn
    on which the commander was not out as it began."""
    commander, games = chunk[1]["commanderName"], []
    deal, untap, reduction = (exporter.commander_mulligan_goldfish, exporter.untap_step,
                              exporter.spell_cost_reduction)
    turn = 0

    def dealt(*arguments):
        # The mulligan untaps and prices cards too: the game begins after it.
        nonlocal turn
        hand = deal(*arguments)
        turn = 0
        games.append({})
        return hand

    def untapped(permanents):
        nonlocal turn
        turn += 1
        return untap(permanents)

    def priced(config, profile, permanents, commander_name=None, profiles=None, state=None):
        if profile["name"] == commander and turn and turn not in games[-1]:
            games[-1][turn] = sum(card["name"] not in LESS.counted
                                  and exporter.creature_now(profiles[card["name"]], permanents, profiles)
                                  for card in permanents)
        return reduction(config, profile, permanents, commander_name, profiles, state)

    with patch.multiple(exporter, commander_mulligan_goldfish=dealt, untap_step=untapped,
                        spell_cost_reduction=priced):
        return RUN_CHUNK(chunk), games


def main() -> None:
    deck_data = json.loads((FOLDER / "deck.json").read_text())
    committed = json.loads((FOLDER / "simulation.json").read_text())
    games = []

    def merge(chunks):
        games.extend(game for _, read in chunks for game in read)
        return MERGE([stats for stats, _ in chunks])

    with patch.multiple(exporter, _run_goldfish_chunk=read_chunk, merge_goldfish_stats=merge):
        section, _ = exporter.compute_goldfish_section(
            decklist=sim.ENGINE.build_decklist(deck_data), deck_data=deck_data,
            metadata=json.loads(exporter.METADATA_FILE.read_text()),
            commander_name=committed["commanderTiming"]["name"], commander_colors=list(sim.DECK.colours),
            deck_id=sim.DECK.deck_id)
    if section["byTurn"] != committed["goldfish"]["byTurn"]:
        sys.exit(f"The goldfish differs from {FOLDER.name}/simulation.json: export the deck first.")

    print("turn  games   mean  rounded  declared  % of games with 0, 1, 2, 3, 4 or more")
    for turn in TURNS:
        counts = [game[turn] for game in games if turn in game]
        if not counts:
            print(f"{turn:>4}  {0:>5}")
            continue
        mean, share = statistics.mean(counts), Counter(min(count, 4) for count in counts)
        print(f"{turn:>4}  {len(counts):>5}  {mean:>5.2f}  {round(mean):>7}  "
              f"{LESS.assumed[min(turn, len(LESS.assumed)) - 1]:>8}  "
              + "  ".join(f"{100 * share[number] / len(counts):.1f}" for number in range(5)))


if __name__ == "__main__":
    main()
