"""request.py OUT GAMES: anvil-chorus's request of GAMES games off the export's 16 seeds, for the binary to shuffle.
OUT is a new file."""
import sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r, goldfish_tables as t, goldfish_wire as w
d = r.load("anvil-chorus")
tables = t.tables_of(d.decklist, d.context, d.threshold)
with open(sys.argv[1], "x") as out: out.write(w.encode(w.request_of(tables, r.export_chunks(int(sys.argv[2])))))
