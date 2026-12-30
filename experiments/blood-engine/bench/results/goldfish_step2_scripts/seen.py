"""seen.py: whether exits.py, the test of the suite that mutate.py leaves out, fails on the source with each edit of
edits.py that no game shows, and with the two searches as `zada-2` had them (ablations.py)."""
import subprocess, sys, tempfile
from pathlib import Path
import edits
S, SOURCE = Path(__file__).parent, Path("experiments/blood-engine/goldfish")
every = [None, *edits.read(S.parent / "mutations_goldfish_step1_run7.txt", SOURCE), *edits.NEW]
tried = {"no edit": []} | {f"edit {n}": [every[n]] for n in (103, 108, 126, 153, 155, 167, 181, 194, 249, 259)}
text, sys.argv = (S / "ablations.py").read_text(), ["", "", ""]
exec(text[:text.index("def build(")], variants := {})
tried |= {name: variants["VARIANTS"][name] for name in ("add_supplies as in zada-2", "assembly_costs as in zada-2")}
for name, changes in tried.items():
    with tempfile.TemporaryDirectory() as work:
        for path in SOURCE.glob("*.blood"):
            source = path.read_text()
            for file, old, new in changes:
                if file == path.stem:
                    assert source.count(old) == 1, (name, old)
                    source = source.replace(old, new)
            (Path(work) / path.name).write_text(source)
        done = subprocess.run([sys.executable, "-B", str(S / "exits.py"), work], capture_output=True, text=True)
    assert (done.returncode, done.stderr.startswith("no verdict: ")) in ((0, False), (1, True)), done.stderr
    print(f"{name}: exits.py {'fails' if done.returncode else 'passes'}", *(changes and [changes[0][:2]]))
