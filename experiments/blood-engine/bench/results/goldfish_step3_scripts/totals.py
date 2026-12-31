"""totals.py GAMES: how often the export's first GAMES games of each deck do what the counters count, by the listed
binary on Python's own deals, where the parity runs hold its counts to Python's in every game. From the repository
root."""
import sys
from dataclasses import asdict, fields
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_trace import Searches
from goldfish_wire import request_of
NAMES = [each.name for each in fields(Searches)] + ["asked", "match", "refresh_pool", "combo_line_costs",
                                                   "assembly_tutor_cost"]
N = int(sys.argv[1])
found = {}
for deck_id in goldfish_run.PLAYS[goldfish_run.BROODFIRE]:
    deck = r.load(deck_id)
    deals = [r.play(deck, chunk)[1] for chunk in r.export_chunks(N)]
    request = request_of(tables_of(deck.decklist, deck.context, deck.threshold), deals, "digest")
    answer = goldfish_run.played(run.binary_of(goldfish_run.BROODFIRE, stages=goldfish_run.STAGES), request).answer
    works = [asdict(game.work) for chunk in answer.chunks for game in chunk]
    found[deck_id] = {name: sum((work | work["searches"])[name] for work in works) for name in NAMES}
print(*("calls", *found), sep=" | ")
for name in NAMES:
    print(name, *(f"{total[name]:,}" for total in found.values()), sep=" | ")
