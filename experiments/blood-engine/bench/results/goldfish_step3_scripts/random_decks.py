"""random_decks.py DECK FROM TO [DRAW ...]: the deck's tables with values drawn at random (tests/goldfish_decks.py),
each drawing off the seeds FROM to TO - 1, ten games a deck: records, payment digests and every count of work of the
listed binary against Python's, in eight processes. A deck whose games take Python more than 60 s is left out and named:
a payment of it has too many ways (README.md, Its limits). One that the encoder refuses is said apart. By drawing too:
in how many of the decks compared a game does what SEEN names, by Python's counts. With
pytest, from the repository root."""
import signal, sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench", B + "tests",
                                              B + "bench/results/goldfish_step2_scripts"]
import goldfish_decks, goldfish_run, outcome, run
from goldfish_tables import Unsupported
from goldfish_wire import request_of
SAME = "with Python's games"
SEEN = ("hatch_from_library", "run_combat_phase_hatches", "entry_trigger_times", "devotion_to", "self_reduction",
        "crack_target", "payable_assignments_search")


def played(which) -> tuple[str, Counter]:
    signal.alarm(60)
    try:
        tables, games, orders = goldfish_decks.games_of(*which)
    except TimeoutError:
        return "left out, past 60 s", Counter()
    except Unsupported as why:
        return f"refused: {outcome.masked(str(why))[:90]}", Counter()
    finally:
        signal.alarm(0)
    binary = run.binary_of(goldfish_run.BROODFIRE, stages=goldfish_run.STAGES)
    same = goldfish_run.played(binary, request_of(tables, [orders], "full")).answer.chunks == [games]
    return SAME if same else "OTHERS", Counter(
        {name for name in SEEN if any(getattr(game.work.searches, name) for game in games)})


def stop(*_):
    raise TimeoutError


signal.signal(signal.SIGALRM, stop)
if __name__ == "__main__":
    deck, seeds, wrong = sys.argv[1], range(int(sys.argv[2]), int(sys.argv[3])), 0
    with ProcessPoolExecutor(8) as pool:
        for name in sys.argv[4:] or ("at_random", "with_lines", "short_of_a_colour", "with_engines"):
            found = dict(zip(seeds, pool.map(played, [(deck, name, seed) for seed in seeds])))
            print(f"{deck}, {name}: {len(seeds)} decks", flush=True)
            for what, count in Counter(what for what, _ in found.values()).most_common():
                others = [seed for seed, (each, _) in found.items() if each == what]
                print(f"  {count} {what}{'' if what == SAME else f' {others}'}", flush=True)
                wrong += what == "OTHERS" or what.startswith("refused")
            print("  decks with one or more:", dict(sum((seen for _, seen in found.values()), Counter())), flush=True)
    sys.exit(bool(wrong))
