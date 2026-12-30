"""request.py OUT GAMES DECK [recorded]: the deck's request of GAMES games off the export's 16 seeds, for the binary to
shuffle, or with the libraries that Python's shuffles give. OUT is a new file, DECK one that
goldfish_reference lists."""
import sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference as r, goldfish_tables as t, goldfish_wire as w
d = r.load(sys.argv[3])
tables = t.tables_of(d.decklist, d.context, d.threshold)
chunks = r.export_chunks(int(sys.argv[2]))
if sys.argv[4:] == ["recorded"]: chunks = [r.play(d, chunk)[1] for chunk in chunks]
with open(sys.argv[1], "x") as out: out.write(w.encode(w.request_of(tables, chunks)))
