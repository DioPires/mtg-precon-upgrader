"""forms.py: the hands and the deck of tests/test_goldfish_blood.py that were built for the searches which `broodfire-1`
made otherwise, on the source as it stands and on each form of `broodfire-1` (the first eight of edits.py's KNOWN, of
which the fourth is a variation) by itself, built as mutate.py does. By form: which of the five tests fail, and the
counts that the first assertion found, != those that it holds, or its words. With pytest, from the repository root."""
import re, subprocess, sys, tempfile
from pathlib import Path
B = "experiments/blood-engine/"
sys.path.append(B + "bench/results/goldfish_step2_scripts")         # behind this folder, which has an edits.py too
import outcome
from counted import built
from edits import KNOWN

TESTS = ("test_an_outlet_is_looked_for_with_no_egg_left_for_it",
         "test_an_added_combat_of_a_deck_with_no_egg_and_with_nobody_at_home",
         "test_only_the_attackers_up_to_the_first_of_enough_power_are_looked_at",
         "test_how_a_land_that_a_fetch_land_finds_enters_is_asked_twice",
         "test_a_deck_without_the_single_cards_that_its_engines_name")
RUNNER = f"""
import sys
from pathlib import Path
sys.path[:0] = ["{B}adapter", "{B}bench", "{B}tests"]
import pytest, goldfish_run, run
binary = Path(sys.argv[1])
stage = goldfish_run.STAGES[goldfish_run.BROODFIRE]._replace(binary=binary, sha1=run.sha1(binary.read_bytes()))
goldfish_run.STAGES[goldfish_run.BROODFIRE] = stage
sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "--tb=short", "-vvv",
                      "{B}tests/test_goldfish_blood.py", "-k", "{' or '.join(TESTS)}"]))
"""

with tempfile.TemporaryDirectory() as work:
    for number, (name, edit) in enumerate([("as it stands", None), *list(KNOWN.items())[:8]]):
        binary = built(Path(work).resolve() / str(number), edit)
        done = subprocess.run([sys.executable, "-c", RUNNER, str(binary)], capture_output=True, text=True)
        if done.returncode not in (0, 1):
            raise SystemExit(f"{name}: exit code {done.returncode}")
        said = outcome.masked(done.stdout)
        parts = re.split(r"^_+ (test_\w+) _+$", said.split("\n=")[1] if "\n=" in said else said, flags=re.M)
        failed = [f"{test}: " + ("; ".join(re.findall(r"^E +(\w+: \d+ != \d+)(?:\.\.\.)?$", text, re.M))
                                 or re.search(r"^E +(.*)$", text, re.M)[1][:200])
                  for test, text in zip(parts[1::2], parts[2::2], strict=True)]
        print(name, *failed, said.splitlines()[-1], sep="\n    ", flush=True)
