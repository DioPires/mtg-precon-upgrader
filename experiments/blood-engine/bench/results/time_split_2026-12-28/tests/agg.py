import json,collections,sys
a=collections.defaultdict(lambda:[0,0,0,0]);R=[]
for l in open(sys.argv[1]):
    n,*v=json.loads(l);R.append((n,*v));r=a[n.split("::")[0]];r[0]+=1
    for i in range(3): r[i+1]+=v[i]
for k,v in sorted(a.items(),key=lambda x:-x[1][1]): print(f"{k[6:]:55} n={v[0]:5} wall={v[1]:7.1f} self={v[2]:7.1f} child={v[3]:7.1f}")
print("TOTAL",[round(sum(v[i] for v in a.values()),1) for i in range(4)])
for r in sorted(R,key=lambda r:-(r[2]+r[3]))[:22]: print(r[1:],r[0][6:])
