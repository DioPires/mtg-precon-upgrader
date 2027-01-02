"""Writes the benchmark's 16-chunk seeded request of each deck (compare.blood_chunks)."""
import sys, pathlib
exp = pathlib.Path(sys.argv[1]) / "experiments" / "blood-engine"
sys.path[:0] = [str(exp / "adapter"), str(exp / "bench")]
import run, compare
for deck in run.wire.DECK_IDS:
    engine, decklist, metadata = run.load(deck)
    r = run.wire.build_request(engine, decklist, metadata, compare.blood_chunks(run, 100_000), "chunk")
    pathlib.Path(sys.argv[2], deck + ".json").write_text(run.wire.encode(r))
