"""pytest plugin: every 10 ms, classify the main thread's stack; per-test counts (seconds) to $SAMPLE_LOG."""
import collections, json, os, sys, threading, time, pytest
MAIN = threading.main_thread().ident
STEP = 0.01
cur = [None]; last = [time.perf_counter()]; acc = collections.defaultdict(lambda: collections.defaultdict(float))
def classify(f):
    sub = False
    while f is not None:
        file, name = os.path.basename(f.f_code.co_filename), f.f_code.co_name
        if file == "subprocess.py": sub = True
        if sub and file.startswith("test_"): return "subprocess"
        if file == "mana_engine_lib.py": return "mana core"
        if file.startswith("mana_simulation_"): return "mana module (own code)"
        if file == "export_simulation_results.py":
            if name == "run_parallel": return "mana core"
            if name in ("simulate_goldfish_game", "_run_goldfish_chunk"): return "goldfish game"
            if name == "compute_goldfish_section":
                return "goldfish pool/section"
            g, sec = f, None
            while g is not None:
                if os.path.basename(g.f_code.co_filename) == "export_simulation_results.py":
                    if g.f_code.co_name in ("simulate_goldfish_game", "_run_goldfish_chunk"): return "goldfish game"
                    if g.f_code.co_name == "compute_goldfish_section": sec = "goldfish pool/section"
                g = g.f_back
            return sec or "exporter other"
        f = f.f_back
    return "test code/other"
def loop():
    while True:
        time.sleep(STEP); now = time.perf_counter(); dt = now - last[0]; last[0] = now
        if cur[0]:
            f = sys._current_frames().get(MAIN)
            acc[cur[0]][classify(f)] += dt
threading.Thread(target=loop, daemon=True).start()
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    cur[0] = item.nodeid; yield; cur[0] = None
def pytest_unconfigure(config):
    json.dump(acc, open(os.environ["SAMPLE_LOG"], "w"))
