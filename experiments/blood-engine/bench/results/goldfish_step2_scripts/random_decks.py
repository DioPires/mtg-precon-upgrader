"""random_decks.py FROM TO: zada-hedron-grinder's tables with values drawn at random (tests/goldfish_decks.py), each
drawing off the seeds FROM to TO - 1, ten games a deck: records, payment digests and counts of work of the listed binary
against Python's. A deck whose games take Python more than 60 s is left out and named: a payment of it has too many ways
(README.md, Its limits)."""
import signal, sys
from concurrent.futures import ProcessPoolExecutor
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench", B + "tests"]
import goldfish_decks, goldfish_fields, goldfish_reference as r, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_wire import Seeded, request_of


def differs(which) -> bool | None:
    name, seed = which
    deck = r.load("zada-hedron-grinder")
    tables = getattr(goldfish_decks, name)(seed, tables_of(deck.decklist, deck.context, deck.threshold))
    signal.alarm(60)
    try:
        with goldfish_fields.playing_from(tables) as made:
            games, orders = r.play(made, Seeded(seed=seed, games=10), "digest")
    except TimeoutError:
        return None
    finally:
        signal.alarm(0)
    binary = run.binary_of(goldfish_run.ZADA, stages=goldfish_run.STAGES)
    return goldfish_run.played(binary, request_of(tables, [orders], "digest")).answer.chunks != [games]


def stop(*_):
    raise TimeoutError


signal.signal(signal.SIGALRM, stop)
if __name__ == "__main__":
    seeds, wrong = range(int(sys.argv[1]), int(sys.argv[2])), 0
    with ProcessPoolExecutor(8) as pool:
        for name in ("at_random", "with_lines", "short_of_a_colour"):
            found = dict(zip(seeds, pool.map(differs, [(name, seed) for seed in seeds])))
            others, late = ([seed for seed, other in found.items() if other is what] for what in (True, None))
            wrong += len(others)
            print(f"{name}: {len(seeds)} decks, {len(others)} of them with a game that is not Python's {others}, "
                  f"{len(late)} left out {late}", flush=True)
    sys.exit(bool(wrong))
