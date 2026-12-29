"""table.py SAMPLE_DIR ENGINE_DIR: the rows of the ledger's table, every cause in one of them. The causes of a row are
added within each run and the median is taken over the runs' sums, so a row of several causes is not the sum of their
medians, and the medians of a column need not add up to 100%. The causes are those of classify_payment.py, which prints
its own tables first."""
import pathlib, runpy
globals().update(runpy.run_path(str(pathlib.Path(__file__).with_name("classify_payment.py")), run_name="classify_payment"))
import collections
ids2 = classified
ROWS = {"lookups: lists, tables, names": (ids2["NAME"], ids2["LIST"], ids2["TABLE"]), "copies": ("copies", "copies, inlined"),
        "payment": ("payment",), "record keeping": ("record keeping",), "sets with places for keys (tapped lands, records)": (ids2["SETS"],),
        "shuffle": ("shuffle",), "JSON, both ways, start and exit": ("JSON written", "JSON read, start, stdout, exit"),
        "allocate, free, drop": ("allocate, free, drop",), "sorts (mulligan, creatures)": ("sorts (mulligan, creatures)",),
        "ids and tables made": (ids2["MADE"],), "game logic and other inlined code": ("rest: game logic and the other inlined code",)}
DECKS = ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery")
shares = {deck: [] for deck in DECKS}
for deck in DECKS:
    for path in classify2.files(deck):
        one = collections.Counter()
        for n, fr in classify2.load(path): one[ids2["cause"](fr)] += n
        assert set(one) <= {cause for causes in ROWS.values() for cause in causes}, set(one)
        if one: shares[deck].append([sum(one[cause] for cause in causes) / one.total() for causes in ROWS.values()])
print("\nTHE LEDGER'S ROWS: median over runs of the row's share of a run's samples")
medians = {deck: [statistics.median(column) for column in zip(*shares[deck], strict=True)] for deck in DECKS}
for place, row in enumerate(ROWS): print(f"  {row:52}" + "".join(f"{medians[deck][place]:8.1%}" for deck in DECKS))
print(f"  {'the column added up':52}" + "".join(f"{sum(medians[deck]):8.1%}" for deck in DECKS))
