import sys, pathlib, collections; sys.path.insert(0, str(pathlib.Path(__file__).parent))
from tree import load
dirs=[pathlib.Path(d) for d in sys.argv[1].split(",")]
for deck in ("anvil-chorus","zada-hedron-grinder","broodfire-hatchery"):
    t=0; c=collections.Counter()
    for d in dirs:
        for p in d.glob(deck+"_run*.txt"):
            for n,fr in load(p):
                t+=n; names={f[0] for f in fr}
                if "pay" in names or "Cards.pay" in names: c["pay, callees included"]+=n
                if any(f[1].startswith("blood$priv._own.see") for f in fr): c["pay_symbols, callees included"]+=n
                if "std.sort.sort_by_key" in names: c["sort_by_key (pay's generic order)"]+=n
                if "Game.land_rank" in names: c["land_rank"]+=n
                if "Game.find" in names: c["find"]+=n
                if "ManaEngine.of_type" in names: c["of_type"]+=n
                if fr[-1][0]=="castable" : c["castable self"]+=n
    print(deck, {k: f"{v/t:.1%}" for k,v in c.most_common()})
