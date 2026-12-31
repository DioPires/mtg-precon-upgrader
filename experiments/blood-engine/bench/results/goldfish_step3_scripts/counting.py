"""counting.py REQUEST: what the counters of the searches cost broodfire-hatchery's games, in instructions of the whole
process, as ablations.py measures them: the listed binary beside its source without them. The request asks for no trace,
so neither writes them. With pytest, from the repository root."""
import statistics, sys, tempfile
from pathlib import Path
from ablations import SOURCE, VARIANTS, build, measured, said
request = Path(sys.argv[1])
listed, answer = measured(SOURCE / "build/broodfire-2/goldfish", request)
with tempfile.TemporaryDirectory() as work:
    without, same = measured(build(Path(work), VARIANTS["without the new counters"]), request)
if answer != same:
    sys.exit("another answer")
print(f"broodfire-2 {said(listed)}, without the counters {said(without)}: they are "
      f"{(statistics.median(listed) / statistics.median(without) - 1) * 100:+.2f}%")
