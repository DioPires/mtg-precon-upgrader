"""tries.py LABEL ...: the tries of a search for a payment that each label makes in the export's 10,000 games of each
deck, off Python's shuffles, beside those that Python makes. With no other count: goldfish_parity.py holds those. From
the repository root."""
import sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_wire import request_of

for deck_id in goldfish_run.PLAYS[sys.argv[1]]:
    deck = goldfish_reference.load(deck_id)
    games, orders = zip(*(goldfish_reference.play(deck, chunk, "digest")
                          for chunk in goldfish_reference.export_chunks(10_000)))
    count = lambda chunks: sum(game.work.match for chunk in chunks for game in chunk)
    request = request_of(tables_of(deck.decklist, deck.context, deck.threshold), list(orders), trace="digest")
    made = count(games)
    print(f"{deck_id}: Python {made / 10_000:.1f} a game", flush=True)
    for label in sys.argv[1:]:
        found = count(goldfish_run.played(run.binary_of(label, stages=goldfish_run.STAGES), request).answer.chunks)
        print(f"  {label}: {found / 10_000:.1f} a game, {found / made:.3f} of Python's", flush=True)
