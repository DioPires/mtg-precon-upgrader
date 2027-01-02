"""line_trial.py NAME BASE WHAT: one form of a change of the lines' pricing, counted and kept. The source goldfish/ as
it stands is the form and BASE the commit that it is a change of; what it changes is written to
goldfish_step5_trials/NAME.patch, a new file or one that says the same, which `patch -p1` in that commit's goldfish/
makes the form of again: it is, in a copy, and what it makes has to be the source, file by file; that is then built
with --lto thin. Printed: WHAT, the patch's and the binary's sha1 in
full; then a deck, 100,000 games off the binary's own shuffles, answers of figures: instructions and cycles of each of
the three runs, in billions; and whether its records of 20,000 games, and its figures, are `payable-1`'s. Then the same
counts of `payable-1`'s listed binary, run in turn with the form's. Of a form that the compiler refuses, its message
(exit 1). A screen of counts, not a timing: other programs may run beside it. Exit 1 if an answer differs.

line_trial.py again NAME ...: each of these kept patches put on the commit that its results name, built, and the
binary's sha1 held against the one measured with them. Nothing is counted. Exit 1 if a patch does not go on, or the
sha1 is another.

From the repository root."""
import hashlib, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path[:0] = [str(BASE / each) for each in ("adapter", "bench")]
import goldfish_run, run

FILES = "experiments/blood-engine/goldfish"
TRIALS = HERE.parent / "goldfish_step5_trials"


def source_of(commit: str, folder: Path) -> None:
    """The commit's goldfish/, written to the folder."""
    folder.mkdir()
    for path in subprocess.run(["git", "ls-tree", "--name-only", f"{commit}:{FILES}"], check=True,
                               capture_output=True, encoding="utf-8").stdout.split():
        (folder / path).write_bytes(subprocess.run(["git", "show", f"{commit}:{FILES}/{path}"], check=True,
                                                   capture_output=True).stdout)


def patched(commit: str, patch: str, folder: Path) -> None:
    """The commit's goldfish/ with the patch put on it, which has to go on whole."""
    source_of(commit, folder)
    done = subprocess.run(["patch", "-p1", "-s", "-F0"], cwd=folder, input=patch, capture_output=True,
                          encoding="utf-8")
    left = [path.name for path in folder.iterdir() if path.suffix in (".orig", ".rej")]
    if done.returncode or left:
        sys.exit(f"  the patch does not go on {commit}'s goldfish/: {done.stdout}{done.stderr}{left}")


def made_to(folder: Path, out: Path) -> str:
    """Builds the folder's source to the file, which its full sha1 tells."""
    out.parent.mkdir()
    built = subprocess.run([Path.home() / ".blood/bin/blood", "build", "--lto", "thin", "-o", out], cwd=folder,
                           capture_output=True, encoding="utf-8", env=run.on_threads(1) | {
                               "BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"), "BLOOD_TOOLCHAIN_AUTO": "0"})
    if built.returncode:
        sys.exit("  " + "\n  ".join((built.stdout + built.stderr).strip().splitlines()))
    return run.sha1(out.read_bytes())


def made_again(name: str) -> bool:
    """Whether the kept patch gives the binary that each of the trial's results names."""
    told = [path.read_text() for path in sorted(HERE.parent.glob(f"goldfish_line_trial_step5_{name}_run*.txt"))]
    facts = {(re.search(r"^  \S+\.patch, sha1 \w{40}, of (\w+)'s goldfish/$", each, re.M)[1],
              re.search(r"^  sha1 (\w{40})$", each, re.M)[1]) for each in told}
    if len(facts) != 1:
        sys.exit(f"{name}: {len(facts)} binaries in {len(told)} results")
    [(commit, sha1)] = facts
    patch = (TRIALS / f"{name}.patch").read_text()
    with tempfile.TemporaryDirectory() as made:
        patched(commit, patch, Path(made) / "form")
        found = made_to(Path(made) / "form", Path(made) / "out/goldfish")
    print(f"{name}.patch, sha1 {hashlib.sha1(patch.encode()).hexdigest()}, on {commit}: sha1 {found}, "
          f"{'as measured' if found == sha1 else f'NOT the one measured, {sha1}'}", flush=True)
    return found == sha1


if sys.argv[1:2] == ["again"] and len(sys.argv) > 2:
    sys.exit(not all([made_again(each) for each in sys.argv[2:]]))
if len(sys.argv) != 4:
    sys.exit(__doc__)
name, commit, what = sys.argv[1:]
listed = run.binary_of("payable-1", stages=goldfish_run.STAGES)


def answer(binary: Path, request: Path) -> str:
    with request.open() as asked:
        said = subprocess.run([binary], stdin=asked, capture_output=True, check=True, env=run.on_threads(1)).stdout
    return hashlib.sha1(re.sub(rb'"loop_ns":\d+', b"", said)).hexdigest()


def counted(binary: Path, request: Path) -> tuple[float, float]:
    with request.open() as asked:
        said = subprocess.run(["/usr/bin/time", "-l", binary], stdin=asked, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, encoding="utf-8", check=True, env=run.on_threads(1)).stderr
    return tuple(int(re.search(rf"(\d+)  {each}", said)[1]) / 1e9
                 for each in ("instructions retired", "cycles elapsed"))


print(f"{name}: {what}")
wrong = False
with tempfile.TemporaryDirectory() as made:
    work = Path(made)
    source_of(commit, work / "a")
    shutil.copytree(BASE / "goldfish", work / "b", ignore=shutil.ignore_patterns("build"))
    told = subprocess.run(["diff", "-ruN", "a", "b"], cwd=work, capture_output=True, encoding="utf-8")
    if told.returncode != 1:        # 0: the source is the commit's; 2: trouble
        sys.exit(f"diff ended with {told.returncode}: {told.stderr}")
    patch = re.sub(r"(?m)^(---|\+\+\+) (\S+)\t.*$", r"\1 \2", told.stdout)
    patched(commit, patch, work / "form")
    if subprocess.run(["diff", "-r", "form", "b"], cwd=work).returncode:
        sys.exit("the patch does not make the source of again")
    kept = TRIALS / f"{name}.patch"
    if kept.exists() and kept.read_text() != patch:
        sys.exit(f"{kept.name} is there, of another form")
    kept.write_text(patch)
    print(f"  {name}.patch, sha1 {hashlib.sha1(patch.encode()).hexdigest()}, of {commit}'s goldfish/")
    form = work / "out/goldfish"
    print(f"  sha1 {made_to(work / 'form', form)}", flush=True)
    for deck in goldfish_run.PLAYS["payable-1"]:
        asked = [work / f"{deck}.{kind}.json" for kind in ("figures", "records")]
        for path, asks in zip(asked, (["100000", deck, "figures"], ["20000", deck])):
            subprocess.run([sys.executable, HERE.parent / "goldfish_step2_scripts/request.py", path, *asks], check=True)
        runs = [(counted(form, asked[0]), counted(listed, asked[0])) for _ in range(3)]
        same = [answer(form, path) == answer(listed, path) for path in asked]
        wrong |= not all(same)
        print(f"  {deck}: figures {'the same' if same[0] else 'OTHER'}, records {'the same' if same[1] else 'OTHER'}")
        for side, label in enumerate((name, "payable-1")):
            print(f"    {label}: instructions {', '.join(f'{each[side][0]:.3f}' for each in runs)}; "
                  f"cycles {', '.join(f'{each[side][1]:.3f}' for each in runs)}", flush=True)
sys.exit(wrong)
