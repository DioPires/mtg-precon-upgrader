"""lines.py DECK GAMES: how often a game executes each line of Python's exporter (sys.settrace), the mean of the first
GAMES games of the seed 14599011. A line of a comprehension counts each item."""
import sys
from collections import Counter
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r
e, count, games = r.exporter, Counter(), int(sys.argv[2])
source = open(e.__file__).read().split("\n")


def trace(frame, event, _):
    if frame.f_code.co_filename != e.__file__: return None
    if event == "line": count[frame.f_lineno] += 1
    return trace


deck = r.load(sys.argv[1])
sys.settrace(trace)
e._run_goldfish_chunk((deck.decklist, deck.context, games, deck.threshold, 14599011))
sys.settrace(None)
last = 0
for line in sorted(count):
    if line != last + 1: print("   ..")
    print(f"{line} {count[line] / games:9.2f} {source[line - 1]}")
    last = line
