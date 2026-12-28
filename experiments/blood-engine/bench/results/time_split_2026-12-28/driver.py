"""Times one deck's export by phase. usage: driver.py SCRIPTS_DIR DECK OUTDIR JSONL ; env T0=time.time() at launch."""
import sys, os, time
if __name__ == "__main__":
    entered = time.time()
    import json, resource, multiprocessing
    from timedfn import TimedFn
    scripts, deck, out, log = sys.argv[1:5]
    t0 = float(os.environ["T0"]); load = os.getloadavg()
    sys.path.insert(0, scripts)
    def cpu(who):
        r = resource.getrusage(who); return r.ru_utime + r.ru_stime
    def snap(): return time.perf_counter(), cpu(resource.RUSAGE_SELF), cpu(resource.RUSAGE_CHILDREN)
    def diff(a, b): return dict(zip(("wall", "self_cpu", "child_cpu"), (round(y - x, 3) for x, y in zip(a, b))))
    import export_simulation_results as E
    imported = time.time()
    pools = []; phases = {}
    Real = multiprocessing.Pool
    class Pool:
        def __init__(self, n): self.a = snap(); self.p = Real(n); self.n = n
        def __enter__(self): self.p.__enter__(); return self
        def map(self, fn, args):
            rs = self.p.map(TimedFn(fn), args)
            self.chunk_cpu = round(sum(r[1] for r in rs), 3); self.chunk_wall_max = round(max(r[2] for r in rs), 3)
            self.chunk_wall_sum = round(sum(r[2] for r in rs), 3)
            return [r[0] for r in rs]
        def __exit__(self, *x):
            self.p.__exit__(*x); self.p.join()
            d = diff(self.a, snap()); d.update(workers=self.n, chunk_cpu=self.chunk_cpu, chunk_wall_max=self.chunk_wall_max, chunk_wall_sum=self.chunk_wall_sum)
            pools.append(d)
    multiprocessing.Pool = Pool
    def wrap(name):
        f = getattr(E, name)
        def g(*a, **k):
            s = snap(); r = f(*a, **k); d = diff(s, snap()); o = phases.get(name); phases[name] = {k: round(d[k] + o[k], 3) for k in d} if o else d; return r
        setattr(E, name, g)
    s_main = snap()
    for n in ("run_parallel", "compute_goldfish_section", "export_selected_decks"): wrap(n)
    sys.argv = ["export", "--deck", deck, "--output-dir", out]
    E.main()
    end = time.time()
    rec = dict(deck=deck, load=[round(x, 1) for x in load], total_wall=round(end - t0, 3), start_to_python=round(entered - t0, 3),
               imports=round(imported - entered, 3), before_export=round(end - t0 - phases["export_selected_decks"]["wall"], 3),
               phases=phases, pools=pools, self_cpu=round(cpu(resource.RUSAGE_SELF), 3), child_cpu=round(cpu(resource.RUSAGE_CHILDREN), 3))
    with open(log, "a") as f: f.write(json.dumps(rec) + "\n")
