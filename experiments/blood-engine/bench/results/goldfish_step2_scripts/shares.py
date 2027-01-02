"""shares.py OUTDIR TREE_FOLDER [FUNCTION=TITLE ...] (TREE_FOLDER: stage 1's scripts, for tree.py): every sample under
the outermost of the port's functions named in WHERE that it is inside (share of a run's samples, median over the runs,
least to most), then under the function it stood in. Further functions are named on the command line. The search is
named by its two ways in and by a try (Pool.match_pips), which stands alone where the call before it was its caller's
last. A further function of the search has to be named here by hand: nothing says so here; groups.py of step 5 stops
at a function of Pool that it does not know."""
import collections, gzip, pathlib, statistics, sys, tempfile
sys.path.insert(0, sys.argv[2])
from tree import load
SEARCH = "the search for a payment (Pool.allocate, is_payable, match_pips)"
WHERE = [("Pool.refresh", "the board read for mana (Pool.refresh)"),
         ("Pool.allocate", SEARCH), ("Pool.is_payable", SEARCH), ("Pool.match_pips", SEARCH),
         ("tap_ways", "convoke's ways (tap_ways)"), ("cast_cost", "reductions (cast_cost)"),
         ("cast_order", "the order of the casts (cast_order)"),
         ("Zones.of", "the zones as sets, for the lines (Zones.of)"),
         ("combo_costs", "the combo lines priced (combo_costs)"),
         ("assembly_costs", "the assembly lines priced (assembly_costs)"),
         ("list_payments", "every payment listed (list_payments)"),
         ("shuffled", "the shuffle (Dealer.shuffled)"), ("find_land", "a land searched for (find_land)"),
         ("land_score", "a land scored (Board.land_score)"), ("end_turn", "the turn's record (end_turn)"),
         ("Records.write", "the answer written"), ("Request.read", "the request read and the tables made"),
         ("Tables.of", "the request read and the tables made")]
WHERE = [tuple(each.split("=", 1)) for each in sys.argv[3:]] + WHERE
def where(frames):
    names = [f[0].removeprefix("goldfish_goldfish.").removeprefix("goldfish.") for f in frames]
    for name in names:
        for part, title in WHERE:
            if name.endswith(part): return title
    if any(name.endswith(("Game.play", "Game.play_turn")) for name in names): return "the rest of a game"
    return "outside the games: start, stdin, stdout, exit"
ASKERS = [("Game.pays_one", "whether a line is payable (Game.pays_one)"),
          ("Game.is_payable", "whether a spell is payable (Game.is_payable)"),
          ("Pool.find_keeping", "a payment that keeps the lines (Pool.find_keeping)"),
          ("Pool.keeps", "whether the lines are kept (Pool.keeps)"),
          ("Pool.pay", "the payment itself (Pool.pay)"), ("loses_hold", "who stays home (loses_hold)")]
def asked_by(frames):
    if where(frames) != SEARCH: return "no search"
    names = [f[0] for f in frames]
    for part, title in ASKERS:
        if any(name.endswith(part) for name in names): return title
    return "elsewhere"
def read(path):
    with tempfile.NamedTemporaryFile("wb") as file:
        file.write(gzip.decompress(path.read_bytes()) + b"\n\n")
        file.flush()
        return load(file.name)
runs = [read(path) for path in sorted(pathlib.Path(sys.argv[1]).glob("*_run*.txt.gz"))]
for title, of in (("INSIDE", where), ("THE SEARCH FOR A PAYMENT, BY WHO ASKS", asked_by),
                  ("STOOD IN", lambda frames: frames[-1][0][:70])):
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
