"""python_edits.py WORKERS [NUMBER ...]: step 2's python_edits.py for this step: each of its edits that the source still
has, then each edit of the adapter and the bench below, by itself, in a copy of the repository's scripts, data, tests
and this experiment, against the goldfish tests that need no binary, those of the counters, of the reach, of the
tables' bounds and of what an instant is, which play the listed ones, up to the first assertion that fails
(outcome.py); of the numbers alone, where there are any. Each worker has a copy of its own. What an edit lets in, or
puts otherwise, the way back from the tables to a set-up (`set_up_of`) has to know too, or that is what stops: such an
edit is of both places. With pytest, from the repository root."""
import os, shutil, subprocess, sys, tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import SimpleQueue

STEP2 = Path(__file__).resolve().parent.with_name("goldfish_step2_scripts")
sys.path.insert(0, str(STEP2))
import outcome

ADAPTER, BENCH = "adapter/goldfish_", "bench/goldfish_"
TABLES, TRACE = ADAPTER + "tables", ADAPTER + "trace"
NEW = [
    # What the set-up may hold.
    (TABLES, 'OneOf(tuple(map(Only, sorted(HYBRID))))', "COLOUR"),
    (TABLES, 'sorted(HYBRID)))), least=2', 'sorted(HYBRID)))), least=1'),
    (TABLES, 'ABILITY_COST = Keys({"generic": Whole(least=1)', 'ABILITY_COST = Keys({"generic": Whole()'),
    (TABLES, '"count": Only(1), "toHand": Only(0)', '"count": WHOLE, "toHand": Only(0)'),
    (TABLES, '"entersTapped": Only(False), "untapIf": Only(None)', '"entersTapped": FLAG, "untapIf": Only(None)'),
    (TABLES, '"entersTapped": Only(False), "untapIf": Only(None)', '"entersTapped": Only(False), "untapIf": '
     'OneOf((Only(None), Items((Only("landsAtLeast"), WHOLE))))'),
    (TABLES, '"staticNames": Only(set())', '"staticNames": NAMES'),
    (TABLES, '"exertCombatNames": Only(set())', '"exertCombatNames": NAMES'),
    (TABLES, 'ENTRY_TRIGGER_DOUBLER": NAME', 'ENTRY_TRIGGER_DOUBLER": Only("Elesh Norn, Mother of Machines")'),
    # What the encoder makes of it.
    (TABLES, '{"RG": len(cost.get("hybrid", ()))}', '{"RG": int("hybrid" in cost)}'),
    (TABLES, 'if profiles[name]["conditionalCreature"] != (devotion is not None):', "if False:"),
    (TABLES, "gods.append(God(card=number, colours=letters(devotion[0]), least=devotion[1]))",
     "gods.append(God(card=number, colours=letters(devotion[0]), least=devotion[1] + 1))"),
    (TABLES, 'if gods and profiles[name]["devotionSymbols"]]', 'if profiles[name]["devotionSymbols"]]'),
    (TABLES, 'doubler=known(names, module["ENTRY_TRIGGER_DOUBLER"])) if cards else None', "doubler=None) if cards "
     "else None"),
    (TABLES, 'for pair in config["staticPairs"] if {*pair} <= {*names}]', 'for pair in config["staticPairs"]]'),
    (TABLES, 'printed=numbers(names, config["printedHasteNames"]), entering=numbers(names, config["entryGatedNames"])',
     'printed=numbers(names, config["entryGatedNames"]), entering=numbers(names, config["printedHasteNames"])'),
    (TABLES, 'most_activations=engine["maxEggsPerTurn"], most_hatches=engine["maxHatchesPerTurn"]',
     'most_activations=engine["maxHatchesPerTurn"], most_hatches=engine["maxEggsPerTurn"]'),
    (TABLES, '"limited_outlets": "limitedOutletNames"', '"limited_outlets": "instantOutletNames"'),
    (TABLES, '"untapper": "untapperName"', '"untapper": "untapperRequiresName"'),
    (TABLES, '"team_doublers": "teamDoublerNames", "largest_doublers": "largestDoublerNames"',
     '"team_doublers": "largestDoublerNames", "largest_doublers": "teamDoublerNames"'),
    (TABLES, 'if reduced["greatest_power"] or context["combatModifiers"] else []', "if True else []"),
    (TABLES, 'types=in_order(crack["allowedSubtypes"]))', "types=[])"),
    (TABLES, 'reserves=[number for number, name in enumerate(names) if profiles[name].get("manaReserve")]',
     "reserves=[]"),
    (TABLES, '"greatest_power": of_itself["greatestPower"],', '"greatest_power": [],'),
    # Step 2's 2, 14, 19, 21, 28 and 34, whose lines are written otherwise now.
    (TABLES, "for cost in costs) for kind in fields(Cost)})", "for cost in costs[:1]) for kind in fields(Cost)})"),
    (TABLES, 'if "Creature" in profiles[name]["typeLine"]]', 'if profiles[name]["isPermanent"]]'),
    (TABLES, "for card in tables.cards), *abilities]) + max(lines, default=0)",
     "for card in tables.cards), *abilities]) - 1 + max(lines, default=0)"),
    (TABLES, "if each or field not in silent}", "}"),
    (BENCH + "fields", "**of_engines(profile, tables))", "**{})"),
    # The rules between the parts, and the bounds of a game's sums.
    (TABLES, '"every_type_cards", "reserves", "greatest_power"):', '"every_type_cards"):'),
    (TABLES, 'for field in ("mana_on_cast", "cracks", "gods", "symbols")', 'for field in ("mana_on_cast",)'),
    (TABLES, 'yield from one_place(("entry_triggers", "doubler"), tables.entry_triggers.doubler)', "pass"),
    (TABLES, 'yield from one_place((name, field), getattr(engine, field))', "pass"),
    (TABLES, 'for index, maker in enumerate(tables.hatch_engine.entry_eggs))', "for index, maker in ())"),
    (TABLES, "        reducing |= {*getattr(tables, field)}\n", ""),
    (TABLES, "tables.hatch_engine.creatures != tables.copy_engine.creatures)", "False)"),
    (TABLES, "raised = 2 * sum(", "raised = sum("),
    (TABLES, "phases = max(1, modifiers.most_phases)", "phases = 1"),
    (TABLES, "2 ** (bool(modifiers.largest_doublers) + bool(modifiers.double_strikes)",
     "2 ** (bool(modifiers.largest_doublers)"),
    (TABLES, "+ bool(modifiers.team_doublers) * min(phases, 64))", "+ bool(modifiers.team_doublers))"),
    (TABLES, "a_turn = engine.most_activations + engine.untap_step_activations", "a_turn = engine.most_activations"),
    (TABLES, "entering = 2 * sum(maker.eggs", "entering = sum(maker.eggs"),
    (TABLES, "* 2 ** len(engine.token_doublers)", "* 2"),
    (TABLES, "return max(eggs, engine.most_hatches) * (1 + len(engine.extra_hatches))", "return max(eggs, "
     "engine.most_hatches)"),
    (TABLES, "for each in (*line.haste_equip, *line.haste_instants))", "for each in line.haste_instants)"),
    (TABLES, "return total([*(card.cost for card in tables.cards), *abilities])",
     "return total(card.cost for card in tables.cards)"),
    (TABLES, "+ sum(\n        total([cost]) for cost in abilities)", ""),
    # What is counted of Python.
    (TRACE, "recorder.searches[on_entry[id(code)]] += 1", "recorder.searches[on_entry[id(code)]] = 1"),
    (TRACE, "return sys.monitoring.DISABLE", "return None"),
    (TRACE, "if place.word in words and line == place.line:", "if place.word in words:"),
    (TRACE, "if (id(whole), place) not in FOUND:", "if not any(kept == place for _, kept in FOUND):",
     "return FOUND[id(whole), place][1]", "return next(found for (_, kept), (_, found) in FOUND.items() if kept == "
     "place)"),
    # Two functions told apart, and a count made at a line beside the one it stands for.
    (TRACE, '"self_reduction", "creature_entry_triggers", "entry_trigger_times", "static_haste_active", '
     '"team_haste_active",', '"self_reduction", "creature_entry_triggers", "entry_trigger_times", "team_haste_active",',
     '    "allocate": "GoldfishManaPool._allocate",',
     '    "static_haste_active": "team_haste_active", "allocate": "GoldfishManaPool._allocate",'),
    (TRACE, '"held_reach", "mark_combat_entry", "engine_hold_cost", "assault_hold", "hatch_engine_state",',
     '"held_reach", "mark_combat_entry", "assault_hold", "hatch_engine_state",',
     '    "allocate": "GoldfishManaPool._allocate",',
     '    "engine_hold_cost": f"{GAME}.<locals>.assault_hold", "allocate": "GoldfishManaPool._allocate",'),
    (TRACE, 'Place(GAME, "main_deaths = clamp_deaths + free_deaths - combat_outlet_deaths",\n'
     '                                "main_deaths")', 'Place(GAME, "clamp_deaths = 0", "clamp_deaths")'),
    # What is written out symbol by symbol, and what a commander's Eggs are doubled to.
    (TABLES, "RG: Annotated[int, Whole(most=MOST_PIPS), LEFT_OUT] = 0", "RG: Annotated[int, Whole(), LEFT_OUT] = 0"),
    (TABLES, "Pips = Annotated[int, Whole(most=MOST_PIPS)]", "Pips = Annotated[int, Whole()]"),
    (TABLES, 'COST = Keys({"generic": WHOLE, **dict.fromkeys(COLOURS, Whole(most=MOST_PIPS))',
     'COST = Keys({"generic": WHOLE, **dict.fromkeys(COLOURS, WHOLE)'),
    (TABLES, "least=1,\n                            most=MOST_PIPS)}", "least=1)}"),
    (TABLES, "**dict.fromkeys(COLOURS, Whole(least=1, most=MOST_PIPS))}", "**dict.fromkeys(COLOURS, Whole(least=1))}"),
    (TABLES, "        2 ** len(tables.hatch_engine.token_doublers) if tables.hatch_engine else 1))", "        1))"),
    (ADAPTER + "wire", "searches and Searches(**searches)", "None"),
    (ADAPTER + "run", "return games\n    return [replace(", "return games\n    return games or [replace("),
    # The fields that a deck shows.
    (BENCH + "fields", "*(OF_POWER if tables.powers else ())", "*()"),
    (BENCH + "fields", "*(OF_DEVOTION if tables.gods else ())", "*()"),
    # The tables written out as a set-up before they are gone through.
    (TABLES, "    walked(tables, TABLES)          # first", "    set_up_of(tables)\n    "
     "walked(tables, TABLES)  # first"),
]

def of_step2() -> list:
    """Its list, without running what stands below it."""
    found = {}
    exec((STEP2 / "python_edits.py").read_text().split("\ntemporary = ")[0], found)
    return found["EDITS"]


def stands(edit) -> bool:
    file, *places = edit
    source = (Path("experiments/blood-engine") / f"{file}.py").read_text()
    return all(source.count(old) == 1 for old in places[::2])


old = [edit for edit in of_step2() if stands(edit)]
if gone := [edit for edit in NEW if not stands(edit)]:
    raise SystemExit(f"not once in the source: {gone}")
EDITS = [*old, *NEW]
print(len(old), "edits of step 2, of", len(of_step2()), "and", len(NEW), "of this one", flush=True)
if sys.argv[1] == "0":
    raise SystemExit(0)

ROOT, OWN = Path.cwd(), Path("experiments/blood-engine")
TESTS = [str(OWN / f"tests/test_goldfish_{name}.py") for name in (
    "schema", "wire", "tables", "bench", "reference", "blood")]
QUICK = ("not test_goldfish_bench and not test_goldfish_blood and not test_goldfish_reference or beyond_the_schema or "
         "fields_that_a_decks or counters_are_the_calls or bound_of_a_games_sums or no_instant_or_sorcery or "
         "each_question or reach_of_a_decks_games")


def copied(work: Path) -> Path:
    for folder in ("scripts", "data", "tests"):
        shutil.copytree(ROOT / folder, work / folder, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(ROOT / "experiments", work / "experiments", ignore=shutil.ignore_patterns(
        "__pycache__", "build", "results"))
    for label in ("anvil-2", "zada-3", "broodfire-2"):
        shutil.copytree(ROOT / OWN / "goldfish/build" / label, work / OWN / "goldfish/build" / label)
    for file in ("pyproject.toml", "uv.lock", "pytest.ini"):
        if (ROOT / file).exists():
            shutil.copy(ROOT / file, work / file)
    return work


def tried(number: int) -> tuple[str, str]:
    edit, work = [None, *EDITS][number], free.get()
    title = "no edit"
    if edit:
        file, *places = edit
        path = work / OWN / f"{file}.py"
        source = edited = path.read_text()
        for old, new in zip(places[::2], places[1::2], strict=True):
            edited = edited.replace(old, new)
        path.write_text(edited)
        title = f"{file}.py: " + "; ".join(f"{old!r} -> {new!r}" for old, new in zip(places[::2], places[1::2]))
    said = subprocess.run(["uv", "run", "--with", "pytest", "python", "-m", "pytest", "-q", "-p",
                           "no:cacheprovider", "-p", "outcome", "--continue-on-collection-errors", "--tb=line",
                           *TESTS, "-k", QUICK],
                          cwd=work, capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "COLUMNS": "250",
                               "BLOOD_PARITY_GAMES": "320", "PYTHONPATH": str(STEP2)})
    if edit:
        path.write_text(source)
    free.put(work)
    result, lines = outcome.verdict(output := outcome.masked(said.stdout.replace(str(work), "...")))
    if (result == "SURVIVES") != (said.returncode == 0):
        result = "INVALID, its exit code is another's"
        lines = [output[-600:], outcome.masked(said.stderr.replace(str(work), "..."))[-300:]]
    return result, "\n    ".join([f"{number} {result}:", title, *(lines or output.splitlines()[-1:])])


numbers = [0, *map(int, sys.argv[2:])] if sys.argv[2:] else range(len(EDITS) + 1)
found, free = Counter(), SimpleQueue()
with tempfile.TemporaryDirectory() as temporary, ThreadPoolExecutor(int(sys.argv[1])) as pool:
    for worker in range(int(sys.argv[1])):
        free.put(copied(Path(temporary).resolve() / str(worker)))
    for number, (result, said) in zip(numbers, pool.map(tried, numbers)):
        print(said, flush=True)
        found[result] += number > 0
print(sum(found.values()), "edits beside the control:", dict(found))
