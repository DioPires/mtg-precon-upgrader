"""shares.py OUTDIR TREE_FOLDER (stage 1's scripts, for tree.py): every sample under the outermost of the port's
functions named in WHERE that it is inside (share of a run's samples, median over the runs, least to most), then under
the function it stood in."""
import collections, gzip, pathlib, statistics, sys, tempfile
sys.path.insert(0, sys.argv[2])
from tree import load
WHERE = [("Pool.refresh", "the board read for mana (Pool.refresh)"),
         ("Pool.allocate", "the search for a payment (Pool.allocate)"),
         ("tap_ways", "convoke's ways (tap_ways)"), ("cast_cost", "reductions (cast_cost)"),
         ("cast_order", "the order of the casts (cast_order)"),
         ("is_assembled", "the assembly line (is_assembled)"),
         ("set_of", "the assembly line (is_assembled)"), ("count_holds", "the assembly line (is_assembled)"),
         ("shuffled", "the shuffle (Dealer.shuffled)"), ("find_land", "a land searched for (find_land)"),
         ("land_score", "a land scored (Board.land_score)"), ("end_turn", "the turn's record (end_turn)"),
         ("Records.write", "the answer written"), ("Request.read", "the request read and the tables made"),
         ("Tables.of", "the request read and the tables made")]
def where(frames):
    names = [f[0].removeprefix("goldfish_goldfish.").removeprefix("goldfish.") for f in frames]
    for name in names:
        for part, title in WHERE:
            if name.endswith(part): return title
    if any(name.endswith(("Game.play", "Game.play_turn")) for name in names): return "the rest of a game"
    return "outside the games: start, stdin, stdout, exit"
def read(path):
    with tempfile.NamedTemporaryFile("wb") as file:
        file.write(gzip.decompress(path.read_bytes()) + b"\n\n")
        file.flush()
        return load(file.name)
runs = [read(path) for path in sorted(pathlib.Path(sys.argv[1]).glob("*_run*.txt.gz"))]
for title, of in (("INSIDE", where), ("STOOD IN", lambda frames: frames[-1][0][:70])):
    per = []
    for run in runs:
        count = collections.Counter()
        for n, frames in run: count[of(frames)] += n
        per.append(count)
    totals = [sum(count.values()) for count in per]
    if title == "INSIDE": print(f"{len(runs)} runs, {sum(totals)} samples")
    print(title)
    rows = {key: [count[key] / total for count, total in zip(per, totals)] for key in set().union(*per)}
    for key, shares in sorted(rows.items(), key=lambda row: -statistics.median(row[1]))[:24]:
        print(f"  {statistics.median(shares):6.1%} ({min(shares):.1%} to {max(shares):.1%})  {key}")
