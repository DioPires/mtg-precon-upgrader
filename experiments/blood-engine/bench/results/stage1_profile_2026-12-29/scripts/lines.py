import sys, collections, pathlib; sys.path.insert(0, sys.argv[0].rsplit("/",1)[0])
from tree import load
R = pathlib.Path(sys.argv[1]); pats = sys.argv[2:]
c=collections.Counter(); 
for p in sorted(R.glob("*_run*.txt")):
    for n, fr in load(p):
        leaf=fr[-1]
        if any(leaf[0].startswith(x) for x in pats): c[(leaf[0][:34], leaf[2], "<", fr[-2][0][:40], fr[-2][2])]+=n
for k,n in c.most_common(28): print(n,*k)
