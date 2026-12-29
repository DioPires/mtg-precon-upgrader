import json, statistics as st, sys, collections
rows = [json.loads(l) for l in open(sys.argv[1])]
base = sys.argv[2]
g = collections.defaultdict(list)
for r in rows: g[r["deck"], r["label"]].append(r)
print(sys.argv[1].rsplit("/",1)[1], "load", min(r["load_before"] for r in rows), "to", max(r["load_before"] for r in rows))
for (deck, label), v in sorted(g.items()):
    b = g[deck, base]
    m = lambda k, x=v: st.median(r[k] for r in x)
    print(f"{deck:20} {label:12} n={len(v)} cpu {m('cpu_s'):.2f} ({min(r['cpu_s'] for r in v):.2f}-{max(r['cpu_s'] for r in v):.2f}) "
          f"instr {m('instructions')/1e9:.2f}G ({m('instructions')/m('instructions',b)-1:+.1%}) cycles {m('cycles')/1e9:.2f}G ({m('cycles')/m('cycles',b)-1:+.1%}) "
          f"rss {m('peak_rss_bytes')/2**20:.1f} same={len({r['response_sha1'] for r in v+b})==1}")
