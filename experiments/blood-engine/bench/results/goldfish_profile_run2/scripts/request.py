"""request.py OUT GAMES: anvil-chorus's request of GAMES games off the export's 16 seeds, for the binary to shuffle."""
import sys
from pathlib import Path
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r, goldfish_tables as t, goldfish_wire as w
d = r.load("anvil-chorus")
tables = t.tables_of(d.decklist, d.context, d.threshold)
Path(sys.argv[1]).write_text(w.encode(w.request_of(tables, r.export_chunks(int(sys.argv[2])))))
