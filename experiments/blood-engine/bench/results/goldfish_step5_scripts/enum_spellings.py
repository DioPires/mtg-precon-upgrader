"""enum_spellings.py: how listed binaries read a request's enum fields spelt as objects, which the contract
(adapter/goldfish_wire.py) does not have. Each request is one good one, of two games of the first deck that has a tutor
or recursion card in its tables, with one value put in the place of another; printed, by binary: the exit code, whether
stdout is the good request's, and stderr's last line. Nothing is held to a result. From the repository root."""
import copy, json, subprocess, sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(BASE / each) for each in ("adapter", "bench")]
import goldfish_reference, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_wire import Seeded, encode, request_of


def roles(value, path=()):
    """The place of each `role` in the request."""
    for key, each in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        if key == "role":
            yield *path, key
        yield from roles(each, (*path, key))


def put(request: dict, path: tuple, value) -> dict:
    made = copy.deepcopy(request)
    place = made
    for key in path[:-1]:
        place = place[key]
    place[path[-1]] = value
    return made


def good_one(deck_id: str) -> dict:
    deck = goldfish_reference.load(deck_id)
    tables = tables_of(deck.decklist, deck.context, deck.threshold)
    return json.loads(encode(request_of(tables, [Seeded(seed=1, games=2)])))


deck_id, good = next((each, good_one(each)) for each in goldfish_run.PLAYS[goldfish_run.FIGURES]
                     if list(roles(good_one(each))))
places = list(roles(good))
first = places[0]
role = good
for key in first:
    role = role[key]
print(f"{deck_id}: {len(places)} fields `role` in the request; the one that is changed is "
      f"{'.'.join(map(str, first))}, {role!r}")
CASES = {"the good request": good}
for path, said in ((("trace",), good["trace"]), (first, role)):
    for value in ({said: {}}, {said: {"x": 1}}, {said: None}, {"none such": {}}, "none such"):
        CASES[f"{path[-1]}: {json.dumps(value)}"] = put(good, path, value)
for label in (goldfish_run.BROODFIRE, goldfish_run.FIGURES):
    binary, expected = run.binary_of(label, stages=goldfish_run.STAGES), None
    print(f"{label}, {run.sha1(binary.read_bytes())}:")
    for title, request in CASES.items():
        done = subprocess.run([binary], input=json.dumps(request), capture_output=True, encoding="utf-8",
                              env=run.on_threads(1))
        expected = expected or done.stdout
        same = "the good request's answer" if done.stdout == expected else f"stdout {done.stdout!r}"[:60]
        last = done.stderr.splitlines()[-1] if done.returncode else "-"
        print(f"  {title}: exit {done.returncode}, {same}; stderr {last}")
