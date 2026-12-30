"""payments.py: how often Python's games ask for another payment than the preferred one (GoldfishManaPool._payments),
and how that ends, in zada-hedron-grinder's 10,000 games of the export, its 100,000 further games (the seeds of
bench/goldfish_parity.py), and ten games of each random deck that tests/test_goldfish_blood.py plays."""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench", B + "tests"]
import goldfish_decks, goldfish_fields, goldfish_reference as r
from goldfish_tables import tables_of
from goldfish_wire import Seeded
POOL, DECK = r.exporter.GoldfishManaPool, "zada-hedron-grinder"
MOST = "most tried in one entry"
FURTHER = {"with_lines": (52, 215, 658), "short_of_a_colour": (79, 259)}


def counted(play) -> Counter:
    """What ``play`` asks of _payments: it stops at the first payment that keeps every line."""
    found, listed = Counter(), POOL._payments

    def payments(pool, pips):
        found["entries"] += 1
        given = 0
        for each in listed(pool, pips):
            given += 1
            found["payments tried"] += 1
            found[MOST] = max(found[MOST], given)
            yield each
        # Read to its end: no payment kept every line.
        found["entries in which none keeps the lines"] += 1
    with patch.object(POOL, "_payments", payments):
        play()
    return found


def seeded(chunk: Seeded) -> Counter:
    return counted(lambda: r.play(r.load(DECK), chunk)) + Counter(games=chunk.games)


def drawn(which) -> Counter:
    name, seed = which
    deck = r.load(DECK)
    tables = getattr(goldfish_decks, name)(seed, tables_of(deck.decklist, deck.context, deck.threshold))
    with goldfish_fields.playing_from(tables) as made:
        found = counted(lambda: r.play(made, Seeded(seed=seed, games=10)))
    return found + Counter({"games": 10, "decks with an entry": bool(found)})


def total(counts) -> dict:
    counts = list(counts)
    return dict(sum(counts, Counter())) | {MOST: max(count[MOST] for count in counts)}


if __name__ == "__main__":
    with ProcessPoolExecutor(12) as pool:
        print("the export's:", total(pool.map(seeded, r.export_chunks(10_000))), flush=True)
        further = [Seeded(seed=seed, games=625) for seed in range(14599027, 14599187)]
        print("the further:", total(pool.map(seeded, further)), flush=True)
        for name in ("at_random", "with_lines", "short_of_a_colour"):
            print(f"random decks, {name}:", total(pool.map(
                drawn, [(name, seed) for seed in (*range(40), *FURTHER.get(name, ()))])), flush=True)
