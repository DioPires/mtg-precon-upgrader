"""assignments.py: how often the search for the ways to fill what a line lacks (`payable_assignments`, exporter
7318-7352) is made for broodfire-hatchery's tables, and which outcomes its conditions have: in the export's 10,000 games
and its 100,000 further ones, counted by the listed binary (the parity run holds its counts to Python's, game by game);
and in the games of the decks drawn at random from this deck's tables that tests/test_goldfish_blood.py plays, ten each,
counted in Python (bench/goldfish_reach.py)."""
import sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench", B + "tests"]
import goldfish_decks, goldfish_fields, goldfish_reach, goldfish_reference as r, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_wire import Seeded, request_of
deck = r.load("broodfire-hatchery")
tables = tables_of(deck.decklist, deck.context, deck.threshold)
binary = run.binary_of(goldfish_run.BROODFIRE, stages=goldfish_run.STAGES)
chunks = [r.play(deck, Seeded(seed=14599011 + chunk, games=625), "digest") for chunk in range(int(sys.argv[1]))]
for name, some in (("the export's", chunks[:16]), ("the further", chunks[16:])):
    if some:
        answer = goldfish_run.played(binary, request_of(tables, [orders for _, orders in some], "digest")).answer
        counts = [game.work.searches.payable_assignments_search for chunk in answer.chunks for game in chunk]
        print(f"{name} {len(counts):,} games: {sum(counts)} calls, in {sum(map(bool, counts))} games", flush=True)
SEEDS = range(40)
for name in ("at_random", "with_lines", "short_of_a_colour", "with_engines"):
    drawn = [getattr(goldfish_decks, name)(seed, tables) for seed in SEEDS]
    with goldfish_reach.counted() as sites:
        for seed, each in zip(SEEDS, drawn):
            with goldfish_fields.playing_from(each) as made:
                r.play(made, Seeded(seed=seed, games=10), "digest")
    print(f"{name}, {len(SEEDS)} decks, {10 * len(SEEDS)} games")
    for site in sites:
        if site["function"] == "payable_assignments":
            print(f"  {site['line']}:{site['column']} {site['kind']} {site['text'][:80]}: {site['outcomes']}")
