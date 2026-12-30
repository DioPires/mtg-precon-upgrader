"""python_edits.py [NUMBER ...]: each edit of the adapter and the bench below by itself, in a copy of the
repository's scripts, data, tests and this experiment, against the goldfish tests that need no binary and those of the
tables' bounds and of what an instant is, which play the listed one, up to the first assertion that fails (outcome.py);
of the numbers alone, where there are any. An edit counts as caught by an assertion alone: one after which a test's
module cannot even be imported is said apart. What an edit lets in, or puts otherwise, the way back from the tables to a
set-up (`set_up_of`) has to know too, or that is what stops: such an edit is of both places."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
import outcome

ADAPTER, BENCH = "adapter/goldfish_", "bench/goldfish_"
EDITS = [
    (ADAPTER + "tables", 'raise refused(cost, "a cost whose total is the sum of its mana", *path)', "pass"),
    (ADAPTER + "tables", "for cost in costs) for kind in (\"generic\", *COLOURS)", "for cost in costs[:1]) for kind in "
     "(\"generic\", *COLOURS)"),
    (ADAPTER + "tables", "return OtherLandsAtMost(lands=lands)", "return OtherLandsAtMost(lands=lands + 1)",
     "(\"otherLandsAtMost\", entry.lands)", "(\"otherLandsAtMost\", entry.lands - 1)"),
    (ADAPTER + "tables", 'if fetch["card"] in members and not fetch["use"]["frontPermanent"]:', "if False:"),
    (ADAPTER + "tables", "fetches=fetches if any(fetches) else []", "fetches=fetches"),
    (ADAPTER + "tables", 'if len(line["costs"]) != len(pieces):', "if False:"),
    (ADAPTER + "tables", 'if len(line["deliveries"]) != len(pieces):', "if False:"),
    (ADAPTER + "tables", 'if piece not in line["deliveries"]:', "if False:"),
    (ADAPTER + "tables", "            if card not in pieces:\n", "            if False:\n"),
    (ADAPTER + "tables", 'if delivery["card"] in pieces:', "if False:"),
    (ADAPTER + "tables", 'cost=sum_of(cost_of(delivery["use"]["useCost"], *path, "use", "useCost"), *parts)',
     'cost=cost_of(delivery["use"]["useCost"], *path, "use", "useCost")'),
    (ADAPTER + "tables", 'cast_from_hand=piece in line["castFromHand"]', "cast_from_hand=False"),
    (ADAPTER + "tables", 'for number in spells if cards[number]["targetsOnlyCreature"]]',
     'for number in range(len(cards)) if cards[number]["targetsOnlyCreature"]]'),
    (ADAPTER + "tables", 'if "Creature" in card["typeLine"]]', 'if card["isPermanent"]]'),
    (ADAPTER + "tables", 'if lands := sorted(name for name in context["handOnlyPieces"]', "if lands := sorted(name for "
     "name in frozenset()"),
    (ADAPTER + "tables", "len(each.makes) * copies[each.card] for each in", "len(each.makes) for each in"),
    (ADAPTER + "tables", "sum(total([piece.cost]) + total(", "sum(max(total([piece.cost]), 0) + 0 * total("),
    (ADAPTER + "tables", "+ len(line.ready) * total(", "+ total("),
    (ADAPTER + "tables", "return total(card.cost for card in tables.cards) + max(", "return max("),
    (ADAPTER + "tables", "most += most * tokens.get(card, 0)", "most += tokens.get(card, 0)"),
    (ADAPTER + "tables", "if value or field not in silent}", "}"),
    (ADAPTER + "schema", "return all(same(keys[key], key) and same(found[key], each) for", "return all(same("
     "keys[key], key) for"),
    (ADAPTER + "schema", "refusal.path[0] if isinstance(each, Items) and refusal.path else 0, refusal", "0, refusal"),
    (ADAPTER + "wire", 'min(turn["comboLethal"], int(bool(tables.combo_lines)))', 'turn["comboLethal"]'),
    (ADAPTER + "wire", 'max(before["comboLethal"], ', "max(0, "),
    (BENCH + "test_inventory", 'compare("combo line", line, COMBO_LINE)', "pass"),
    (BENCH + "test_inventory", "compare(\"tutor of an assembly line\", fetch, FETCH)", "pass"),
    (BENCH + "fields", '**of_copies(profile, context["copyEngine"])', "**{}"),
    (BENCH + "fields", "use=closed(USE, each[\"use\"])) for each in tutors]", "use=each[\"use\"]) for each in tutors]"),
    (BENCH + "fields", "if tables.combo_lines:\n", "if False:\n"),
    # What is no permanent is an instant or a sorcery only by its type; ways that are refused; the bounds.
    (ADAPTER + "tables", """
              and ("Instant" in card["typeLine"] or "Sorcery" in card["typeLine"])]""", "]"),
    (ADAPTER + "tables", '"route": Only("hand")', '"route": OneOf((Only("hand"), Only("bargain")))',
     '"card": names[supply.card], "role"', '"route": "hand", "card": names[supply.card], "role"'),
    (ADAPTER + "tables", '"parts": Each(list, COST), "kinds": Only(())', '"parts": Each(list, COST), "kinds": OneOf(('
     'Only(()), Only(("bargain",))))', '"card": names[supply.card], "role"',
     '"kinds": (), "card": names[supply.card], "role"'),
    (ADAPTER + "tables", "for card in tables.cards) + max(", "for card in tables.cards) - 1 + max("),
    (ADAPTER + "tables", "most = 1 + copies.total() + once", "most = copies.total() + once"),
    (ADAPTER + "tables", "most += most * tokens.get(card, 0)", "most += (most - 1) * tokens.get(card, 0)"),
    (ADAPTER + "tables", "if card not in engine.copied)", "if False)"),
]

temporary = tempfile.TemporaryDirectory()          # its own, and taken away at the end
root, work = Path.cwd(), Path(temporary.name).resolve()
for folder in ("scripts", "data", "tests"):
    shutil.copytree(root / folder, work / folder, ignore=shutil.ignore_patterns("__pycache__"))
shutil.copytree(root / "experiments", work / "experiments", ignore=shutil.ignore_patterns(
    "__pycache__", "build", "results"))
for label in ("anvil-2", "zada-3"):
    shutil.copytree(root / f"experiments/blood-engine/goldfish/build/{label}",
                    work / f"experiments/blood-engine/goldfish/build/{label}")
for file in ("pyproject.toml", "uv.lock", "pytest.ini"):
    if (root / file).exists(): shutil.copy(root / file, work / file)
TESTS = [f"experiments/blood-engine/tests/test_goldfish_{name}.py" for name in (
    "schema", "tables", "wire", "bench", "blood")]
QUICK = ("not test_goldfish_bench and not test_goldfish_blood or beyond_the_schema or fields_that_a_decks or "
         "bound_of_a_games_sums or no_instant_or_sorcery")
found, OUTCOME = {}, {"PYTHONPATH": str(Path(__file__).resolve().parent)}
for number, edit in enumerate([None, *EDITS]):
    if sys.argv[1:] and number and str(number) not in sys.argv[1:]:
        continue
    path = source = None
    title = "no edit"
    if edit:
        file, *places = edit
        path = work / "experiments/blood-engine" / f"{file}.py"
        source = edited = path.read_text()
        for old, new in zip(places[::2], places[1::2], strict=True):
            assert edited.count(old) == 1, (number, old, edited.count(old))
            edited = edited.replace(old, new)
        path.write_text(edited)
        title = f"{file}.py: " + "; ".join(
            f"{old!r} -> {new!r}" for old, new in zip(places[::2], places[1::2]))
    said = subprocess.run(["uv", "run", "--with", "pytest", "python", "-m", "pytest", "-q", "-p",
                           "no:cacheprovider", "-p", "outcome", "--continue-on-collection-errors", "--tb=line",
                           *TESTS, "-k", QUICK],
                          cwd=work, capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "COLUMNS": "250",
                               "BLOOD_PARITY_GAMES": "320", **OUTCOME})
    if edit: path.write_text(source)
    result, lines = outcome.verdict(output := outcome.masked(said.stdout.replace(str(work), "...")))
    wrong = outcome.masked(said.stderr.replace(str(work), "..."))
    assert (result == "SURVIVES") == (said.returncode == 0), output[-2000:] + wrong[-300:]
    if edit: found[result] = found.get(result, 0) + 1
    print(number, f"{result}:", title, *(lines or output.splitlines()[-1:]), sep="\n    ", flush=True)
print(sum(found.values()), "edits beside the control:", found)
