"""on_another.py LABEL OTHER PYTEST_ARGS ...: tests as they run on LABEL, with OTHER's binary in its place, which
STAGES lists too: where the change between them is what a test is for, it fails. From the repository root, with
pytest."""
import sys

BASE = "experiments/blood-engine/"
sys.path[:0] = [BASE + "adapter", BASE + "bench", BASE + "tests"]
import goldfish_run, pytest

label, other, *args = sys.argv[1:]
goldfish_run.STAGES[label] = goldfish_run.STAGES[other]
print(f"{other}'s binary in the place of {label}'s")
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", *args]))
