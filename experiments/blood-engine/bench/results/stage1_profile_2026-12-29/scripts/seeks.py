import sys, collections, pathlib; sys.path.insert(0, sys.argv[0].rsplit("/",1)[0])
from tree import load
R = pathlib.Path(sys.argv[1]); c=collections.Counter()
for p in sorted(R.glob("*_run*.txt")):
    for n, fr in load(p):
        for f in ("std.seek","std.Vec.contains","std.Map","std.Set","std.Vec.index_of","std.seek_slow","std.map"):
            if fr[-1][0].startswith(f): 
                par=next(x for x in reversed(fr) if "mana_engine" in x[1]); c[(fr[-1][1][:44],par[0],par[2])]+=n; break
for k,n in c.most_common(60): print(n,*k)
