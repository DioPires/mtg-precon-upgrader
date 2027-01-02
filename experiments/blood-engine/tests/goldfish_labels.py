"""Labels of the tests' own for the benchmarks of the goldfish (bench/goldfish_*.py), which time none but a label that
plays today's rules whole: there is no Blood one yet (those of ``goldfish_run.STEPS`` play a part), and a stand-in
(goldfish_stand_in.py) plays in its place."""

from pathlib import Path

import goldfish_reference
import goldfish_run
import goldfish_stand_in
import run

BENCH = run.EXPERIMENT / "bench"
ONE = ("anvil-chorus",)


def listed(monkeypatch, path: Path, plays: Path, script: str = 'exec "$GOLDFISH"',
           decks: tuple[str, ...] = ONE) -> str:
    """A label, the file's name, in this process: a shell script, with the program ``plays`` as $GOLDFISH in it."""
    goldfish_stand_in.program(path, f"#!/bin/sh\nGOLDFISH='{plays}'\n{script}\n")
    monkeypatch.setitem(goldfish_run.STAGES, path.name,
                        run.Stage("0" * 8, path.parent, (), path, run.sha1(path.read_bytes())))
    monkeypatch.setitem(goldfish_run.PLAYS, path.name, decks)
    return path.name


def bench_with(folder: Path, bench: str, before: str = "", **labels: Path) -> Path:
    """The command line of a benchmark, by its module's name, in which these labels are listed too, each a program that
    plays every deck of the port. What it starts itself knows them as well. ``before``: a statement before all."""
    path = folder / f"{bench}_with_labels.py"
    stages = {label: (str(binary), run.sha1(binary.read_bytes())) for label, binary in labels.items()}
    compares = str(folder / "goldfish_compare_with_labels.py")
    if bench != "goldfish_compare" and not Path(compares).exists():
        bench_with(folder, "goldfish_compare", before, **labels)
    path.write_text(f"""import sys
from pathlib import Path
sys.path[:0] = {[str(BENCH.parent / "adapter"), str(BENCH)]!r}
import goldfish_compare, goldfish_run, run
import {bench} as bench
for label, (binary, sha1) in {stages!r}.items():
    goldfish_run.STAGES[label] = run.Stage("0" * 8, Path(binary).parent, (), Path(binary), sha1)
    goldfish_run.PLAYS[label] = {goldfish_reference.DECKS!r}
goldfish_compare.HERE = Path({compares!r})
{before}
if __name__ == "__main__":
    bench.main()
""")
    return path
