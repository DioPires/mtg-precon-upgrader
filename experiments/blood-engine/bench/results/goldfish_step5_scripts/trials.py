"""trials.py SOURCE [FORM ...]: the forms that were tried of each change of step 5's search for a payment, counted.
SOURCE is the folder goldfish/ of `strict-1`'s commit; each form is a patch of it in goldfish_step5_trials/. In a folder
of its own each is built with --lto thin; printed: its sha1, and whether that is the first trial's; then a deck,
100,000 games off the binary's own shuffles, answers of figures, the least of three runs: instructions and cycles, in
billions; and whether its records of 20,000 games are `strict-1`'s. Of a form that the compiler refuses, its message.
The labels' own binaries are counted beside them. A screen of counts, not a timing: other programs may run beside it.
Exit 1 if a build is not the first trial's or a record differs. From the repository root."""
import hashlib, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
sys.path[:0] = [str(BASE / each) for each in ("adapter", "bench")]
import goldfish_run, run

DECKS = goldfish_run.PLAYS[goldfish_run.STRICT]
# The form: what it is, and the start of the first trial's sha1: none where the compiler refused it, "LATER" for a
# form that was not among the first trials.
FORMS = {
    "strict-1": ("the label", ""),
    "insert-generic-1": ("one generic function for the three lists, always put into its caller, the key read by a "
                         "block that is called twice", None),
    "insert-generic-2": ("the same, the two keys read in a function of their own", None),
    "insert-generic-3": ("the same, the new key handed over, the type asked to be discardable and copied", None),
    "insert-generic-4": ("the same, the type asked to be copied alone", None),
    "insert-generic-5": ("the same, the element moved in by Vec.insert", None),
    "insert-a": ("the mana and the pips, each by a loop of its own; the creatures still sorted", "0e6395e3"),
    "insert-1": ("the label: the creatures too, one function for the three lists, of one type", ""),
    "insert-b": ("insert-1, and the choices of one creature not sorted", "b8eb34a1"),
    "passes-a": ("insert-a, and the order of the pool's mana made once a question", "d2e816a8"),
    "passes-b": ("passes-a, with the mark of the path that tried a mana, and generic given out in two passes that end",
                 "1f0b513a"),
    "passes-c": ("passes-b, and the kinds of pips that the cost has listed once a question", "b4cbd6d7"),
    "passes-1": ("the label: what passes-b adds, on insert-1", ""),
    "tries-a": ("insert-a without the one choice where there is no creature and the second try of the choice that "
                "pays", "4f4675d5"),
    "tries-b": ("the same two left out of passes-c", "fe24726e"),
    "tries-c": ("the same two left out of passes-1", "2e6ffd1b"),
    "tries-d": ("tries-c, and the other choices of as much combat left out: tries-1 but for its comments", "f7c14387"),
    "tries-1": ("the label", ""),
    "payable-a": ("passes-b and tries-a's two, and where only whether a cost is payable is asked, the first try alone",
                  "25b541ea"),
    "payable-b": ("the same on tries-c, and generic given out once, for the payment that is taken", "17ce92ed"),
    "payable-c": ("the same on tries-d: payable-1 but for its comments", "dcc96475"),
    "payable-1": ("the label", ""),
    "payable-split": ("payable-1, but every question looks for the preferred payment: tries-1's tries, with generic "
                      "given out once. Made later than the others, to tell the label's two parts apart", "LATER"),
}


def count(binary: Path, request: Path) -> tuple[float, float]:
    runs = []
    for _ in range(3):
        with request.open() as asked:
            said = subprocess.run(["/usr/bin/time", "-l", binary], stdin=asked, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.PIPE, encoding="utf-8", check=True, env=run.on_threads(1)).stderr
        runs.append([int(re.search(rf"(\d+)  {what}", said)[1]) / 1e9
                     for what in ("instructions retired", "cycles elapsed")])
    return min(each[0] for each in runs), min(each[1] for each in runs)


def records(binary: Path, request: Path) -> str:
    with request.open() as asked:
        said = subprocess.run([binary], stdin=asked, capture_output=True, check=True, env=run.on_threads(1)).stdout
    return hashlib.sha1(re.sub(rb'"loop_ns":\d+', b"", said)).hexdigest()


if len(sys.argv) < 2 or not set(sys.argv[2:]) <= set(FORMS):
    sys.exit(__doc__)
wrong = False
with tempfile.TemporaryDirectory() as made:
    work, asked, expected = Path(made), {}, {}
    for deck in DECKS:
        asked[deck] = [work / f"{deck}.{kind}.json" for kind in ("figures", "records")]
        for path, asks in zip(asked[deck], (["100000", deck, "figures"], ["20000", deck])):
            subprocess.run([sys.executable, HERE.parent / "goldfish_step2_scripts/request.py", path, *asks], check=True)
        expected[deck] = records(run.binary_of(goldfish_run.STRICT, stages=goldfish_run.STAGES), asked[deck][1])
    for form in sys.argv[2:] or FORMS:
        what, first = FORMS[form]
        print(f"{form}: {what}", flush=True)
        if form in goldfish_run.STAGES:
            binary = run.binary_of(form, stages=goldfish_run.STAGES)
        else:
            source, binary = work / form, work / form / "out/goldfish"
            shutil.copytree(sys.argv[1], source, ignore=shutil.ignore_patterns("build"))
            binary.parent.mkdir()
            subprocess.run(["patch", "-s", "-p1", "-i", HERE.parent / f"goldfish_step5_trials/{form}.patch"],
                           cwd=source, check=True)
            built = subprocess.run([Path.home() / ".blood/bin/blood", "build", "--lto", "thin", "-o", binary],
                                   cwd=source, capture_output=True, encoding="utf-8",
                                   env=run.on_threads(1) | {"BLOOD_CACHE_DIR": str(Path.home() / ".blood/cache"),
                                                            "BLOOD_TOOLCHAIN_AUTO": "0"})
            if built.returncode or first is None:
                wrong |= first is not None or not built.returncode
                print("  " + "\n  ".join((built.stdout + built.stderr).strip().splitlines()))
                continue
        sha1 = run.sha1(binary.read_bytes())
        again = ("the label's" if not first else "no first trial" if first == "LATER"
                 else "the first trial's" if sha1.startswith(first) else "ANOTHER")
        print(f"  sha1 {sha1}, {again}")
        for deck in DECKS:
            instructions, cycles = count(binary, asked[deck][0])
            same = records(binary, asked[deck][1]) == expected[deck]
            wrong |= not same or again == "ANOTHER"
            print(f"  {deck}: {instructions:.2f} instructions, {cycles:.2f} cycles; "
                  f"records {'the same' if same else 'OTHER'}", flush=True)
sys.exit(wrong)
