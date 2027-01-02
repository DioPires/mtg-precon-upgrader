"""list_lengths.py: how long the lists are that Python's search for a payment puts in order, in the export's 10,000
games of each deck: the mana that a try may use and the coloured pips to pay, a try (`_match`); the creatures that
could attack and make mana, a search (`_allocate`, where there is mana enough). The port keeps the same lists in order.
For each: how many lists, the mean, and the share of the lists at each length. Counted in Python's own games, by
methods wrapped here; nothing is timed. From the repository root."""
import collections, sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference, goldfish_run
import export_simulation_results as exporter

LISTS = MANA, PIPS, CREATURES = "the mana of a try", "the pips of a try", "the creatures of a search"
counts = {}
pool = exporter.GoldfishManaPool
match, allocate = pool._match, pool._allocate


def counted_match(self, colours, need, indices):
    counts[MANA][len(indices)] += 1
    counts[PIPS][len(colours)] += 1
    return match(self, colours, need, indices)


def counted_allocate(self, pips):
    if 0 < len(exporter.coloured_pips(pips)) + pips.get("generic", 0) <= self.total:
        counts[CREATURES][len({exporter.atom_source_id(atom) for atom in self.sources if self.rank(atom) > 2})] += 1
    return allocate(self, pips)


pool._match, pool._allocate = counted_match, counted_allocate
for deck_id in goldfish_run.PLAYS[goldfish_run.STRICT]:
    counts.update({each: collections.Counter() for each in LISTS})
    deck = goldfish_reference.load(deck_id)
    games = [game for chunk in goldfish_reference.export_chunks(10_000)
             for game in goldfish_reference.play(deck, chunk, "digest")[0]]
    if (tries := sum(game.work.match for game in games)) != counts[MANA].total():
        sys.exit(f"{deck_id}: {counts[MANA].total()} tries counted here and {tries} by the trace")
    print(f"{deck_id}: {len(games)} games")
    for name in LISTS:
        of, total = counts[name], counts[name].total()
        print(f"  {name}: {total} lists, mean {sum(length * n for length, n in of.items()) / total:.2f}, longest "
              f"{max(of)}; " + ", ".join(f"{length}: {of[length] / total:.1%}" for length in sorted(of)), flush=True)
