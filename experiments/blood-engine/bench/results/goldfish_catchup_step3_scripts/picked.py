"""picked.py: a pytest plugin for mutate_blood.py. Of the test named by PICKED_TEST it runs the cases of PICKED_CASE alone:
those with a parameter of that text or an id that ends in it, or all where it is empty. And it says at the run's end, in a
line ENDED each, every exit code of a goldfish binary that the contract does not name, which are 0, 2 and, for one that
stops itself, 101: whatever a test makes of it, a stdin that fails or a signal is no answer of the source."""
import os, subprocess
from pathlib import Path

ended, run = set(), subprocess.run


def told(args, *rest, **options):
    done = run(args, *rest, **options)
    if isinstance(args, list) and Path(args[0]).name == "goldfish" and done.returncode not in (0, 2, 101):
        ended.add(done.returncode)
    return done


subprocess.run = told


def pytest_terminal_summary(terminalreporter):
    for code in sorted(ended):
        terminalreporter.write_line(f"ENDED {code}")


def pytest_collection_modifyitems(config, items):
    test, case = os.environ["PICKED_TEST"], os.environ["PICKED_CASE"]

    def picked(item) -> bool:
        values = item.callspec.params.values() if hasattr(item, "callspec") else ()
        return item.originalname == test and (
            not case or case in [value for value in values if isinstance(value, str)] or item.name.endswith(f"{case}]"))
    kept = [item for item in items if picked(item)]
    config.hook.pytest_deselected(items=[item for item in items if item not in kept])
    items[:] = kept
