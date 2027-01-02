"""figures_acceptance.py [PYTEST_ARGS]: the acceptance tests of a binary that sends figures
(tests/test_goldfish_figures_blood.py), run on the tests' stand-in for one (tests/goldfish_stand_in.py), which has
broodfire-2 play and makes the figures of its records in Python. It shows that the tests can pass, and nothing of a
Blood binary. From the repository root, with pytest."""
import sys, tempfile
from pathlib import Path

B = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(B / each) for each in ("adapter", "bench", "tests")]
import goldfish_run, goldfish_stand_in, pytest, run


def main() -> int:
    plays = run.binary_of(goldfish_run.BROODFIRE, stages=goldfish_run.STAGES)
    with tempfile.TemporaryDirectory() as folder:
        binary = goldfish_stand_in.script(Path(folder), plays)
        goldfish_run.STAGES["stand-in"] = run.Stage("none", Path(folder), (), binary, run.sha1(binary.read_bytes()))
        goldfish_run.PLAYS["stand-in"] = goldfish_run.PLAYS[goldfish_run.BROODFIRE]
        goldfish_run.WITH_FIGURES += ("stand-in",)
        return pytest.main([str(B / "tests/test_goldfish_figures_blood.py"), *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
