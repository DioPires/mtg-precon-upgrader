"""can_see.py RUN PAIRS [PAIRS ...]: how often the verdict of compare_stages.py would call a true gain a gain, by
simulation off a run of goldfish_pairs.py of a binary against itself. An estimate, not a measurement.

By deck and measure: the run's ratios, the change's and the control's together since both are of one binary, and each
one's inverse beside it, so that the pool leans to neither side. A trial draws so many pairs for a change and as many
for a control out of the pool, independently and with replacement, takes the change's ratios down by the gain and has
the rule's own interval and verdict judge them. TRIALS trials, a generator of a fixed seed each, the same draws for
every gain. Refused: a run of two binaries, or one that has not every deck of the binary, as one that was stopped has
not: its file is written after each deck."""
import json, random, sys
from concurrent.futures import ProcessPoolExecutor
sys.path[:0] = ["experiments/blood-engine/bench", "experiments/blood-engine/adapter"]
import compare_stages, goldfish_run

TRIALS, GAINS = 400, (0, 0.5, 1, 1.5, 2, 3, 4, 5, 7, 10)


def seen(pool: list[float], pairs: int, seed: int) -> list[str]:
    draw = random.Random(seed)
    change, control = (compare_stages.interval(draw.choices(pool, k=pairs)) for _ in range(2))
    return [compare_stages.verdict({end: change[end] * (1 - gain / 100) for end in change}, control, pairs)
            for gain in GAINS]


def main():
    run = json.loads(open(sys.argv[1]).read())
    if run["before"] != run["now"]:
        sys.exit(f"{sys.argv[1]} is not a run of a binary against itself")
    if missing := set(goldfish_run.PLAYS[run["before"]]) - {deck["deck"] for deck in run["decks"]}:
        sys.exit(f"{sys.argv[1]} is not a whole run: no {', '.join(sorted(missing))}")
    print(f"{run['before']} against itself, {run['games']} games, {run['pairs']} pairs; {TRIALS} trials a row")
    print("deck, measure, pairs: true gain in % called a gain in % of the trials; [at 0: a false gain, a false loss]")
    with ProcessPoolExecutor(8) as workers:
        for pairs in map(int, sys.argv[2:]):
            for deck in run["decks"]:
                for measure in compare_stages.JUDGED:
                    figure = deck["figures"][measure]
                    ratios = figure["change"]["ratios"] + figure["control"]["ratios"]
                    pool = ratios + [1 / ratio for ratio in ratios]
                    found = list(workers.map(seen, [pool] * TRIALS, [pairs] * TRIALS, range(TRIALS), chunksize=10))
                    called = [100 * sum(row[at] == "gain" for row in found) / TRIALS for at in range(len(GAINS))]
                    lost = 100 * sum(row[0] == "loss" for row in found) / TRIALS
                    print(f"{deck['deck']}, {measure}, {pairs}: " + ", ".join(
                        f"{gain}: {share:.0f}" for gain, share in zip(GAINS[1:], called[1:]))
                        + f" [{called[0]:.1f}, {lost:.1f}]", flush=True)


if __name__ == "__main__":
    main()
