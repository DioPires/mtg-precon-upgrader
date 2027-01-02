"""enum_fields.py LABEL: each field of a request that the decoder reads into an enum, one of each name and value that the
requests of two decks have, asked with other spellings: a name as an object (empty, with a field, with null) and as a
list; an object that carries its name in `kind` as the bare name, as an object by the name, and with a field more; a
chunk as the bare word and by the word as a key. Printed for each: the exit code, whether stdout is the good request's
(`loop_ns` aside), and stderr's last line. enum_spellings.py asks two fields of two labels; this one looks for which
fields there are. Nothing is held to a result. From the repository root."""
import copy, json, re, subprocess, sys
B = "experiments/blood-engine/"; sys.path[:0] = [B + "adapter", B + "bench"]
import goldfish_reference, goldfish_run, run
from goldfish_tables import tables_of
from goldfish_wire import Seeded, encode, request_of

NAMES = ("kind", "role", "trace", "answer", "entry")
label = sys.argv[1]
binary = run.binary_of(label, stages=goldfish_run.STAGES)


def fields(value, path=()):
    """The place and the value of each field of NAMES."""
    for key, each in value.items() if isinstance(value, dict) else enumerate(value) if isinstance(value, list) else ():
        if key in NAMES:
            yield (*path, key), each
        yield from fields(each, (*path, key))


def asked(request: dict, good: str = "") -> tuple[str, str]:
    done = subprocess.run([binary], input=json.dumps(request), capture_output=True, encoding="utf-8",
                          env=run.on_threads(1))
    answer = re.sub(r'"loop_ns":\d+', "", done.stdout)
    said = (done.stderr.strip().splitlines() or ["-"])[-1]
    same = "the good request's answer" if answer == good else f"stdout {done.stdout!r}"[:40]
    return answer, f"exit {done.returncode}, {same}; stderr {said}"[:180]


print(f"{label}, {run.sha1(binary.read_bytes())}")
for deck_id in ("zada-hedron-grinder", "broodfire-hatchery"):
    deck = goldfish_reference.load(deck_id)
    request = json.loads(encode(request_of(tables_of(deck.decklist, deck.context, deck.threshold),
                                           [Seeded(seed=1, games=2)])))
    good, _ = asked(request)
    print(f"{deck_id}: the good request: {asked(request, good)[1]}")
    seen = set()
    for path, value in fields(request):
        of = (path[-1], value.get("kind") if isinstance(value, dict) else value)
        if of in seen or value is None:
            continue
        seen.add(of)
        if isinstance(value, dict):
            body = {key: each for key, each in value.items() if key != "kind"}
            others = (value["kind"], {value["kind"]: body}, {**value, "x": 1})
        else:
            others = ({value: {}}, {value: {"x": 1}}, {value: None}, [value])
        for other in others:
            changed = copy.deepcopy(request)
            place = changed
            for key in path[:-1]:
                place = place[key]
            place[path[-1]] = other
            print(f"  {'.'.join(map(str, path))}: {json.dumps(other)[:60]}: {asked(changed, good)[1]}")
    for other in ({"seeded": {"seed": 1, "games": 2}}, "seeded"):
        print(f"  chunks.0: {json.dumps(other)}: {asked({**request, 'chunks': [other]}, good)[1]}")
