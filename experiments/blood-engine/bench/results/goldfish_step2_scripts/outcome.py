"""outcome.py: a pytest plugin for a run on a mutated source. It prints how each test fails, a line each: ASSERTED, at
an assertion of its own, `pytest.fail` and a `pytest.raises` that sees nothing among them; HARNESS, at an assertion of
the adapter, the bench or the exporter that the test calls; RAISED, as something else is raised in it, such as the
refusal of a good request; INVALID, where the test never ran: its module was not collected, or a fixture
failed. Whose an assertion is, is where it was raised: the innermost frame that is not pytest's. The run ends at
the first ASSERTED."""
import os, tempfile
from pathlib import Path
import pytest

OWN = Path("experiments/blood-engine/tests")


def masked(said: str) -> str:
    """Without this machine's paths. Before anything is cut off: what is left of a path cannot be told for one."""
    temporary = tempfile.gettempdir()
    for place, word in ((os.getcwd(), "..."), (os.path.realpath(temporary), "$TMP"), (temporary, "$TMP"),
                        (str(Path.home()), "~")):
        said = said.replace(place, word)
    return said


def raised_in(excinfo) -> Path:
    """The file of the innermost frame that is not pytest's own."""
    files = [Path(entry.path) for entry in excinfo.traceback]
    return [file for file in files if not {"_pytest", "pytest", "pluggy"} & set(file.parts)][-1]


def pytest_exception_interact(node, call, report):
    said = " ".join(masked(str(call.excinfo.value)).split())[:200]
    if isinstance(report, pytest.CollectReport) or call.when != "call":
        word = "INVALID"
    elif not isinstance(call.excinfo.value, (AssertionError, pytest.fail.Exception)):
        word = "RAISED"
    elif raised_in(call.excinfo).parent.resolve() == OWN.resolve():
        word = "ASSERTED"
        node.session.shouldfail = "an assertion failed"
    else:
        word = "HARNESS"
        said = f"{raised_in(call.excinfo).name}: {said}"
    print(f"\n{word} {node.nodeid}: {type(call.excinfo.value).__name__}: {said}", flush=True)


def verdict(said: str) -> tuple[str, list[str]]:
    """Of a run's output: what became of the edit, by the first of these that there is, and the lines that say so, three
    at most."""
    for word, title in (("ASSERTED", "fails at an assertion"), ("HARNESS", "HARNESS, only its assertion fails"),
                        ("RAISED", "RAISES, no assertion fails"), ("INVALID", "INVALID, no test that ran fails")):
        if lines := [line for line in said.splitlines() if line.startswith(word + " ")]:
            return title, lines[:3]
    return "SURVIVES", []
