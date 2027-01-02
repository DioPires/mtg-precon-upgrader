import sys, collections, pathlib; sys.path.insert(0, sys.argv[0].rsplit("/",1)[0])
from tree import load
R = pathlib.Path(sys.argv[1])
for deck in ("anvil-chorus", "zada-hedron-grinder", "broodfire-hatchery"):
    c, total = collections.Counter(), 0
    for p in sorted(R.glob(f"{deck}_run*.txt")):
        for n, fr in load(p):
            total += n
            leaf = fr[-1]; par = next((f for f in reversed(fr) if f[1].startswith("blood$mana")), ("-",))
            c[leaf[0]] += n
    print(deck, total)
    for k, n in c.most_common(45): print(f"  {n/total:6.1%} {n} {k}")
