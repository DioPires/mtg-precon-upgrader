"""written_first.py CASE: the test of the bound of a cost's symbols (tests/test_goldfish_tables.py) in one case:

traced    the adapter as it stands, with memory traced already and 300 MB taken and given back before, so that the
          peak stands above what the test takes: it has to pass, and memory has to be traced still
unbound   without the bound, MOST_PIPS a number that nothing reaches here: it has to fail for each kind, since
          nothing is refused (DID NOT RAISE)
first     `canonical` writes the tables out as a set-up before it goes through them, python_edits.py's last edit, which
          another test stops first there: it has to fail for the hybrid symbols alone, by the memory held

With pytest, from the repository root. Exit code 0 where the case came out as it has to: these three tests run and
no other, those of them fail that have to, and each for its reason."""
import inspect, re, sys, tracemalloc, types
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench", B + "tests"]
import pytest


def edited(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        sys.exit(f"{source.count(old)} times: {old}")
    return source.replace(old, new)


TEST = "test_tables_whose_cost_has_too_many_symbols_are_refused_before_they_are_written_out"
KINDS, UNREFUSED, HELD = ("W", "C", "RG"), r"Failed: DID NOT RAISE .*ValueError.*", r"assert \d+ < \(10 \*\* 6\)"
# Of each case, the kinds that have to fail, and why.
FAILING = {"traced": {}, "unbound": dict.fromkeys(KINDS, UNREFUSED), "first": {"RG": HELD}}


class Outcomes:
    """How each test came out: None where it passed, the first line of its reason where it did not."""
    def __init__(self):
        self.of = {}

    def pytest_runtest_logreport(self, report):
        if report.when == "call" or not report.passed:
            crash = getattr(report.longrepr, "reprcrash", None)
            self.of[report.nodeid.split("::")[1]] = None if report.passed else (
                crash.message if crash else str(report.longrepr)).splitlines()[0]


case = sys.argv[1]
if case not in FAILING:
    sys.exit(f"no such case: {case}")
if case == "unbound":
    path = B + "adapter/goldfish_tables.py"
    module = sys.modules["goldfish_tables"] = types.ModuleType("goldfish_tables")
    module.__file__ = path
    with open(path) as file:
        exec(compile(edited(file.read(), "MOST_PIPS = 100 ", "MOST_PIPS = 2**31 - 1 "), path, "exec"), vars(module))
if case == "first":
    import goldfish_tables
    walked = "    walked(tables, TABLES)"
    exec(edited(inspect.getsource(goldfish_tables.canonical), walked, "    set_up_of(tables)\n" + walked),
         vars(goldfish_tables))
if case == "traced":
    tracemalloc.start()
    bytearray(300 * 10**6)
outcomes = Outcomes()
code = pytest.main(["-q", "-p", "no:cacheprovider", "--no-header", "--tb=line", B + "tests/test_goldfish_tables.py",
                    "-k", "too_many_symbols"], plugins=[outcomes])
print(f"{case}: exit code {int(code)}; memory traced after it: {tracemalloc.is_tracing()}")
print(outcomes.of)
expected = {f"{TEST}[{kind}]": FAILING[case].get(kind) for kind in KINDS}
sys.exit(not (tracemalloc.is_tracing() == (case == "traced") and outcomes.of.keys() == expected.keys() and all(
    said is None if why is None else said is not None and re.fullmatch(why, said)
    for said, why in ((outcomes.of[test], why) for test, why in expected.items()))))
