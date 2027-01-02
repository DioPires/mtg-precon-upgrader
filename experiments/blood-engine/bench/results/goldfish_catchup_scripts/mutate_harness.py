"""mutate_harness.py [TITLE ...]: each edit of EDITS by itself in a copy of adapter/, bench/, goldfish/ and tests/,
for the test named beside it: that what the harness on today's rules says is held by an assertion that has been seen to
fail. A line an edit: how the test ended by goldfish_step2_scripts/outcome.py, and what it said, without this machine's
paths before it is cut to a line's length (``masked``, for which this file is a pytest plugin too). In a new temporary
folder, which this run makes and takes away, sixteen at a time. With pytest, from the repository root. Exit 1 if a TITLE
is none of them, if a test fails under no edit, or if one does not fail at an assertion of its own under its edit."""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path("experiments/blood-engine").resolve()
HERE = Path(__file__).resolve().parent
STEP_2 = HERE.parent / "goldfish_step2_scripts"
sys.path.insert(0, str(STEP_2))
import outcome

TRACE, TABLES, WIRE, RUN, REFERENCE, SCHEMA = (f"adapter/goldfish_{name}.py" for name in (
    "trace", "tables", "wire", "run", "reference", "schema"))
COMPARE, PARITY, RECORDED, FIELDS, ANSWERS = (f"bench/goldfish_{name}.py" for name in (
    "compare", "parity", "recorded", "fields", "answers"))
OLD, INVENTORY, COMPARISON = "bench/old_suite.py", "bench/goldfish_test_inventory.py", "bench/compare.py"
MANA_WIRE, MANA_RUN, LAYOUTS = "adapter/wire.py", "adapter/run.py", "bench/compare_layouts.py"
STAND_IN, MANA_STAND_IN = "tests/goldfish_stand_in.py", "tests/mana_stand_in.py"
# A test by its file, without "test_" and ".py", and what -k picks of it.
REMEMBERS = ("goldfish_reference", "remembers_changes and anvil")
SEEN = ("goldfish_reference", "interpreter_sees and anvil")
PAID = ("goldfish_reference", "who_is_paid_for")
AFTER = ("goldfish_reference", "from_after_its_mulligan and anvil")
WITHOUT = ("goldfish_reference", "without_its_tutors and broodfire")
BY_HAND = ("goldfish_tables", "version_2_read_by_hand")
LISTS = ("goldfish_tables", "lists_of_the_mulligan")
TRIES = ("goldfish_bench", "count_of_tries_that_cannot_be")
WRONG_GAME = ("goldfish_wire", "no_game_gives")
ASKED_FOR = ("goldfish_wire", "those_asked_for")
LOOKS_LIKE = ("goldfish_tables", "only_looks_like")
WRONG_FILE = ("goldfish_recorded", "not_such_a_run")
OF_TODAY = "            if label not in OF_VERSION_1 and ("
REFERENCE_TESTS, FIRST = "tests/test_goldfish_reference.py", "    first = [pools_of(game.work.questions[0])[0][0]"
AS_CONTRACTED, OF_THE_DATA = ("wire", "contract_has_it"), ("wire", "entry_in_the_card_data")
SENDS, PLAYS = ("bench", "sends_the_declaration"), ("bench", "plays_the_declaration")
WRITTEN_DOWN = ("bench", "is_that_of_the_deck_made_up")
NOT_OUT = "    if there and not checked_out:\n"


def refuses(case: str) -> tuple[str, str]:
    return "goldfish_tables", f"test_refused and {case}"


def not_played(case: str) -> tuple[str, str]:
    return "bench", f"stand_in_refuses and {case}"


EDITS = {
    # --- The trace and the counts of work ---
    "the payment search remembers as it does by itself": (
        REMEMBERS, TRACE, "any_payment if remembers else asked_anew", "any_payment"),
    "the same, by the interpreter's count": (SEEN, TRACE, "any_payment if remembers else asked_anew", "any_payment"),
    "nobody is ever paid for": (PAID, TRACE, "return self.recorder.pay(self.pool, pips, keep, self.payer)",
                                "return self.recorder.pay(self.pool, pips, keep)"),
    "an ability is paid for as nobody": (PAID, TRACE, 'NOBODY, ABILITY = "-", "a"', 'NOBODY, ABILITY = "-", "-"'),
    "the payer's view is written, not the whole pool": (PAID, TRACE, "        pool = pool.whole or pool\n", ""),
    "a limit is not written": (PAID, TRACE, "        if atom.limit is not None:\n", "        if False:\n"),
    "a limit without what it is for anything else": (PAID, TRACE, "/{letters(atom.limit.others)}", "/"),
    "the mulligan's work is the game's": (AFTER, TRACE, "        recorder.mulliganed()\n", ""),
    "the sources are numbered on after the mulligan": (
        AFTER, TRACE, "        self.mulligan, self.part = self.part, Part()\n",
        "        self.mulligan, self.part = self.part, Part()\n        self.part.sources = self.mulligan.sources\n"),
    "the first source is numbered 10": (
        AFTER, TRACE, "(len(self.part.sources), atom.source)", "(len(self.part.sources) + 10, atom.source)"),
    "a source first seen after the first question is numbered one higher": (
        AFTER, TRACE, "(len(self.part.sources), atom.source)",
        "(len(self.part.sources) + bool(self.part.lines), atom.source)"),
    "a source in TAPPED is one that nothing has shown": (
        AFTER, TRACE, "sorted(self.part.sources[source][0] for source in sources)",
        "sorted(self.part.sources[source][0] + 10 for source in sources)"),
    "TAPPED and TAPPING are written empty": (AFTER, TRACE, "[0] for source in sources)))", "[0] for source in ())))"),
    "no game first asks of a pool that has a source": (
        AFTER, REFERENCE_TESTS, FIRST, "    games = [each for each in games if not sources_seen(each.work.questions[:1])]\n" + FIRST),
    "every game first asks of a pool that has a source": (
        AFTER, REFERENCE_TESTS, FIRST, "    games = [each for each in games if sources_seen(each.work.questions[:1])]\n" + FIRST),
    "two sources that are alike have one number": (
        ("goldfish_reference", "two_sources_of_one_colour"), TRACE, "(len(self.part.sources), atom.source)",
        "(next((each for each, held in self.part.sources.values() if held == atom.source), len(self.part.sources)), "
        "atom.source)"),
    "the payer is counted where a pool is asked": (
        SEEN, TRACE, '"paying_for": "GoldfishManaPool.paying_for"', '"paying_for": "GoldfishManaPool.can_cast"'),
    "another function is counted for a land's place": (
        SEEN, TRACE, '"combat_phase_damage")},', '"combat_phase_damage")}, "land_place": "land_enters_tapped",'),
    "the orders of casts are counted as turns": (
        ("goldfish_reference", "interpreter_sees and brood"), TRACE, '"opening_casts": "OpeningLine.casting"',
        '"opening_casts": "OpeningLine.next_turn"'),
    "a choice is counted as its step": (
        SEEN, TRACE, '"combat_phase_damage")},', '"combat_phase_damage")}, "top_tutor_choice": "mana_left_over",'),
    # --- The reference ---
    "a paid mulligan keeps the tutors that are off": (
        WITHOUT, REFERENCE, '"mulliganKeep": deck.context["mulliganKeep"] - tutors.keys()',
        '"mulliganKeep": deck.context["mulliganKeep"]'),
    "the tutors that are off are on": (
        WITHOUT, REFERENCE, '        "topTutors": {}, ', '        "topTutors": tutors, '),
    "another hand is kept without the tutors": (
        WITHOUT, REFERENCE_TESTS, "        with goldfish_parity.starts_of(plain) as others:\n",
        "        with goldfish_parity.starts_of(plain) as others, patch.object(\n"
        "                exporter, 'goldfish_bottom_cards', lambda hand, count, *_: sorted(hand)[:count]):\n"),
    # --- The tables ---
    "no land costs life": (BY_HAND, TABLES, 'pays_life=profile.get("paysLife", False)', "pays_life=False"),
    "no land is placed as colourless": (
        BY_HAND, TABLES, 'placed_as_colourless=profile.get("placedAsColourless", False)', "placed_as_colourless=False"),
    "every permanent that makes mana is a source": (
        LISTS, TABLES, 'mulligan_source=name in context["mulliganSources"]',
        'mulligan_source=bool(profile["isPermanent"] and profile["manaAtoms"] and not profile["isLand"])'),
    "a limited mana is for anything else what it is": (
        BY_HAND, TABLES, "others=list(map(letters, mana.others))",
        'others=list(map(letters, profiles[name]["manaAtoms"]))'),
    "a tutor finds the first card alone": (
        BY_HAND, TABLES, "for index, card in enumerate(finds)))", "for index, card in enumerate(sorted(finds)[:1])))"),
    "every land of the mulligan is a source": (
        LISTS, TABLES, '("mulligan_source_lands", "mulliganSourceLands"))',
        '("mulligan_source_lands", "mulliganLands"))'),
    "a card that turns a mana is taken": (
        refuses("turns"), TABLES, '"manaConverts": Only(None),', '"manaConverts": Unread("not read"),'),
    "limited mana of fewer others is taken": (
        refuses("alone"), TABLES, 'if len(mana.others) != len(profiles[name]["manaAtoms"]):', "if False:"),
    "limited mana is taken beside a card of every type": (
        refuses("beside"), TABLES, "if found and (every :=", "if False and (every :="),
    "a mulligan that reads its cards otherwise is taken": (
        refuses("mulligan"), TABLES, "if read is not profiles and (different", "if read is None and (different"),
    "a card that the mulligan alone has is taken": (
        ("goldfish_tables", "other_cards_than and more"), TABLES, "if other := sorted(read.keys() ^ profiles.keys()):",
        "if other := sorted(profiles.keys() - read.keys()):"),
    "a card that the mulligan alone lacks is not told": (
        ("goldfish_tables", "other_cards_than and another"), TABLES, "read.keys() ^ profiles.keys()",
        "read.keys() - profiles.keys()"),
    "a mulligan's profile is compared by its values alone": (
        LOOKS_LIKE, TABLES, "if not same(read_of(read[name]), read_of(profiles[name]))",
        "if read_of(read[name]) != read_of(profiles[name])"),
    "a mana for one kind is compared as the tuple of what is read": (
        ("goldfish_tables", "only_looks_like and what_is_read or only_looks_like and plain"), TABLES,
        "        else value._replace(**{field: None for field, kind in zip(value._fields, ONE_KIND.kinds) if isinstance(\n"
        "            kind, Unread)}) if type(value) is exporter.OneKind else value\n",
        "        else value[1::2] if type(value) is exporter.OneKind else value\n"),
    "a key that is not carried may be missing in the mulligan's": (
        LOOKS_LIKE, TABLES, "        for key, value in profile.items()}\n",
        "        for key, value in profile.items() if not isinstance(PROFILE.keys.get(key), Unread)}\n"),
    "the mulligan's profiles in another container are taken": (
        ("goldfish_tables", "may_be_a_copy"), TABLES,
        'ByName(Unread("the game\'s own, ``profiles``: ``encoded`` refuses another"))', 'Unread("the game\'s own")'),
    "a number of the mulligan's rule is not in the schema": (
        ("goldfish_tables", "every_number_of_the_mulligans"), TABLES, ', "LEAST_SOURCES": Only(2)})', "})"),
    "a field of version 2 is not among those that say nothing": (
        ("goldfish_bench", "came_with_version_2"), FIELDS, '        yield "limited_mana.spells", replace(',
        '        yield "limited_mana.cards", replace('),
    "a deck's own order of lands is taken": (
        refuses("order"), TABLES, 'context["manaDeclaration"].land_place is not None:', "False:"),
    "a tutor is taken beside a card that takes the draw": (
        refuses("draw"), TABLES, "if tutors and (there := sorted(stoppers & {*names})):",
        "if False and (there := sorted(stoppers & {*names})):"),
    "a tutor is taken beside a commander who copies": (
        refuses("copies"), TABLES, 'if tutors and context["copyEngine"]:', "if False:"),
    "a tutor that stays out is taken": (
        refuses("stays"), TABLES, "if tables.cards[tutor.card].is_permanent or tables.cards[tutor.card].is_land:",
        "if False:"),
    "a land of the mulligan that is played as none is taken": (
        ("goldfish_wire", "no_set_up_gives"), TABLES, "        if not tables.cards[card].is_land:\n",
        "        if False:\n"),
    "a source that is no land of the mulligan is taken": (
        ("goldfish_wire", "no_set_up_gives"), TABLES, "        if card not in tables.mulligan_lands:\n",
        "        if False:\n"),
    "a land is taken for a source beside the lands": (
        ("goldfish_wire", "no_set_up_gives"), TABLES, "if card.mulligan_source and (card.is_land or",
        "if False and (card.is_land or"),
    "another rule of the mulligan is taken": (
        ("goldfish_tables", "another_rule_of_the_mulligan"), TABLES, '"MOST_LANDS": Only(5)', '"MOST_LANDS": WHOLE'),
    "a tuple is taken for a named one": (
        ("goldfish_schema", "every_wrong_value and set-up"), SCHEMA, "type(value) is kind.of and len(value)", "isinstance(value, tuple) and len(value)"),
    "what a game reads without the tables having it is not seen": (
        ("goldfish_tables", "cannot_be_read or cannot_be_used"), FIELDS,
        "        raise AssertionError(f\"a game reads {key!r}, which the tables do not hold\")\n",
        "        return None\n"),
    # --- The wire ---
    "a mulligan with no work is taken": (
        WRONG_GAME, WIRE, '(None if isinstance(deals, Dealt) else work_fault("mulligan", game["mulligan"], trace))',
        "None"),
    "a mulligan of a game that is dealt is taken": (
        ASKED_FOR, WIRE, 'if isinstance(deals, Dealt) and game["mulligan"] is not None:', "if False:"),
    "the version is 1": (("goldfish_wire", "request_on_the_wire"), WIRE, "VERSION = 2\n", "VERSION = 1\n"),
    # --- The binaries, and what times and compares them ---
    "more tries than Python's are taken for its own": (
        TRIES, RUN, "min(ours.match, 1) <= theirs.match <= ours.match", "min(ours.match, 1) <= theirs.match"),
    "no try is taken for some": (
        TRIES, RUN, "min(ours.match, 1) <= theirs.match <= ours.match", "theirs.match <= ours.match"),
    "the mulligan's tries are not looked at": (
        TRIES, RUN, "mulligan=counted(game.mulligan, own.mulligan)", "mulligan=own.mulligan"),
    "a label of version 1 is one of today": (
        ("stages", "all_there_are"), RUN, OF_TODAY, "            if ("),
    "a refusal is not handed on by a process of the pool": (
        ("goldfish_bench", "that_refuses_ends"), MANA_RUN, "        return BloodError, (self.returncode, self.message)\n",
        "        return super().__reduce__()\n"),
    "an answer that is refused is not handed on by a process of the pool": (
        ("goldfish_bench", "answer_that_is_refused and records"), SCHEMA, "super().__init__(value, kind)",
        "super().__init__()"),
    "the same, by the walk over every fault": (
        ("goldfish_bench", "every_fault"), SCHEMA, "super().__init__(value, kind)", "super().__init__()"),
    "a refusal is handed on without its path": (
        ("goldfish_bench", "every_fault"), SCHEMA, "    def names_keys(self) -> bool:\n",
        "    def __reduce__(self):\n        return Refused, (self.value, self.kind)\n\n"
        "    def names_keys(self) -> bool:\n"),
    "a new fault of the harness is not walked": (
        ("goldfish_bench", "every_fault"), "adapter/goldfish_merge.py", "\n\ndef numbered(",
        "\n\nclass Another(Exception):\n    pass\n\n\ndef numbered("),
    "a label of version 1 is compared in pairs": (("goldfish_pairs", "version_1"), RUN, OF_TODAY, "            if ("),
    "a label of version 1 is asked for figures": (("goldfish_answers", "version_1"), RUN, OF_TODAY, "            if ("),
    "a label of version 1 is held to today's games": (
        ("goldfish_bench", "version_1_is_not_held"), RUN, OF_TODAY, "            if ("),
    "a label of version 1 is timed": (
        ("goldfish_bench", "version_1_is_not_timed"), RUN, OF_TODAY, "            if ("),
    "a label of today plays every deck": (
        ("stages", "of_today_is_told"), RUN, "deck_id in PLAYS[label])]", "True)]"),
    "a request of today says that it is of version 1": (
        ("stages", "refuses_a_request_of_today"), WIRE, "VERSION = 2\n", "VERSION = 1\n"),
    "too few games are taken": (
        ("bench", "too_few_games_of_the_goldfish"), COMPARISON, "    if number < LEAST_GAMES:\n", "    if False:\n"),
    "a goldfish that is not built is told without where that is said": (
        ("bench", "no_goldfish_runs"), MANA_RUN, " is not built (README.md, Build and run)", " is not built"),
    "a slower binary is a gain": (
        ("goldfish_pairs", "slower_binary"), "bench/compare_stages.py", '        return "loss"\n', '        return "gain"\n'),
    "the stand-in's first answers are made in the samples": (
        ("goldfish_pairs", "every_deck_that_both"), STAND_IN,
        "    done = subprocess.run(first, capture_output=True, text=True)\n",
        "    done = subprocess.CompletedProcess(first, 0)\n"),
    # --- The mana engine's contract and benchmarks, on stand-ins ---
    "a card's back face is not carried": (
        OF_THE_DATA, MANA_WIRE, 'back_face=None if back is None else BackFace(type_line=back.get("type_line"))',
        "back_face=None"),
    "a fourth deck is refused and not named": (
        ("wire", "a_deck_the_port and tidal"), MANA_WIRE, 'f"{deck.deck_id}: the port plays', 'f"the port plays'),
    "what a deck has beyond the contract is refused and not named": (
        ("wire", "a_deck_the_port and discounted"), MANA_WIRE, 'f"{where}: {each.name}={held!r} is not played by the port"',
        'f"{where}: it is not played by the port"'),
    "a part of another type is carried": (
        ("wire", "a_part_of_a_deck"), MANA_WIRE, "    if type(value) is not engine_type:\n", "    if False:\n"),
    "where a search's land goes is written otherwise": (
        ("wire", "plays_are_carried"), MANA_WIRE, '"goes": [goes.name.lower() for goes in search.goes]',
        '"goes": [goes.name for goes in search.goes]'),
    "a binary plays what is not asked": (
        ("stages", "plays_nothing and stage1"), MANA_RUN, "    return played(binary_of(label), request)\n",
        "    return Result([[]], [])\n"),
    "a land's place among the lands is not sent": (
        AS_CONTRACTED, MANA_WIRE, "json.dumps(request, default=vars,",
        "json.dumps(request, default=lambda part: {key: value for key, value in vars(part).items() if key != 'rank'},"),
    "a request's letters are escaped": (AS_CONTRACTED, MANA_WIRE, "ensure_ascii=False", "ensure_ascii=True"),
    "a whole mana value is sent as a whole number": (
        OF_THE_DATA, MANA_WIRE, "cmc=float(cmc) if type(cmc) is int else cmc", "cmc=cmc"),
    "a card that is not in the decklist is sent": (
        ("wire", "decklist_that_the_card_data_has"), MANA_WIRE, "for name in dict.fromkeys(decklist) if",
        "for name in dict.fromkeys([*decklist, *metadata]) if"),
    "a null that the engine does not read as missing is sent": (
        ("wire", "a_null_the_engine"), MANA_WIRE, "        if key in entry and entry[key] is None:\n", "        if False:\n"),
    "a card in the middle of the decklist is another": (
        SENDS, MANA_WIRE, "decklist=decklist, chunks=chunks)",
        "decklist=[*decklist[:60], decklist[61], *decklist[61:]], chunks=chunks)"),
    "a card is sent without its text": (SENDS, MANA_WIRE, 'oracle_text=entry.get("oracle_text")', "oracle_text=None"),
    "the stand-in counts another number of payoffs than it is told": (
        PLAYS, MANA_STAND_IN, 'PayoffsCast(figure["least"])', 'PayoffsCast(min(figure["least"], 2))'),
    "the stand-in plays by other rules without a word": (
        not_played("most_lands"), MANA_STAND_IN, '"payoffs", "figures"), ASSUMED)',
        '"payoffs", "figures"), {key: deck[key] for key in ASSUMED})'),
    "the stand-in leaves a land's place among the lands unread": (
        not_played("rank"), MANA_STAND_IN, '{"rank": 0, ', '{"rank": land["rank"], '),
    "the stand-in leaves whether a land is castable unread": (
        not_played("castable"), MANA_STAND_IN, '"castable": False})', '"castable": land["castable"]})'),
    "the stand-in answers in another mode than it is asked": (
        not_played("mode"), MANA_STAND_IN, '{"mode": "chunk"}', '{"mode": asked["mode"]}'),
    "the stand-in takes another kind of deals": (
        not_played("kind"), MANA_STAND_IN, '{"kind": "seeded"}', '{"kind": chunk["deals"]["kind"]}'),
    "the stand-in takes another deck's id": (
        not_played("deck_id"), MANA_STAND_IN, '    if deck["deck_id"] not in MOUNTAINS:\n', "    if False:\n"),
    "the stand-in does not look at how a land enters": (
        not_played("entry"), MANA_STAND_IN, "        if land[\"entry\"][\"kind\"] not in entries:\n", "        if False:\n"),
    "the stand-in takes a key that it does not know": (
        not_played("card"), MANA_STAND_IN, "    if said.keys() != {*read, *assumed}:\n", "    if False:\n"),
    "the stand-in ends well where it refuses": (
        not_played("mode"), MANA_STAND_IN, "        return 2\n", "        return 0\n"),
    "two of the decks made up have each other's lands": (
        ("compare_stages", "every_deck_with_its_control"), MANA_STAND_IN,
        '"anvil-chorus": 10, "zada-hedron-grinder": 10, "broodfire-hatchery": 15}',
        '"anvil-chorus": 15, "zada-hedron-grinder": 10, "broodfire-hatchery": 10}'),
    "a report's binaries are in another order than asked for": (
        ("bench", "every_listed_binary"), COMPARISON, "            for label in labels}\n\n\ndef machine",
        "            for label in sorted(labels)}\n\n\ndef machine"),
    "the stand-in plays a deck that it knows by its id": (
        PLAYS, MANA_STAND_IN, 'engine_of(asked["deck"])',
        'Deck(asked["deck"]["deck_id"]).ENGINE'),
    "the cards are sent in another order": (
        SENDS, MANA_WIRE, "decklist=decklist, chunks=chunks)",
        "decklist=sorted(decklist), chunks=chunks)"),
    "the stand-in's figures are of another count of payoffs": (
        SENDS, MANA_STAND_IN, 'wire.PayoffsCast(name="engine_ready_by_turn", least=1)',
        'wire.PayoffsCast(name="engine_ready_by_turn", least=2)'),
    "the declaration of another deck is written down under an id": (
        WRITTEN_DOWN, MANA_STAND_IN, '        deck_id="broodfire-hatchery", ', '        deck_id="anvil-chorus", '),
    "a declaration written down has other colours than the deck made up": (
        WRITTEN_DOWN, MANA_STAND_IN, 'deck_id="anvil-chorus", colours="W"', 'deck_id="anvil-chorus", colours="WR"'),
    "the decks made up have a dearer commander than is written down": (
        WRITTEN_DOWN, MANA_STAND_IN, 'deck_id=deck_id, colours="W", commander_cost="{3}{W}"',
        'deck_id=deck_id, colours="W", commander_cost="{4}{W}"'),
    "a deck made up has fewer payoffs than are written down": (
        WRITTEN_DOWN, MANA_STAND_IN, "payoffs=SPELLS[:3] if ready", "payoffs=SPELLS[:2] if ready"),
    "a deck made up has another figure than is written down": (
        WRITTEN_DOWN, MANA_STAND_IN, '{"engine_ready_by_turn": PayoffsCast(1)}', '{"engine_ready_by_turn": PayoffsCast(2)}'),
    "the decks made up have another land than is written down": (
        WRITTEN_DOWN, MANA_STAND_IN, '= "Plains", "Mountain" ', '= "Plains", "Hill" '),
    "a deck with no declaration written down has another's": (
        ("bench", "with_no_declaration_written_down"), MANA_STAND_IN,
        '        raise ValueError(f"{deck.deck_id}: no declaration written down for the stand-in")\n',
        '        return CARRIED["anvil-chorus"]\n'),
    "the command line plays the declaration written down, not the one that it is sent": (
        PLAYS, MANA_STAND_IN, "        said = answer(json.load(sys.stdin))\n",
        '        asked = json.load(sys.stdin)\n        said = answer(asked | {"deck": json.loads(json.dumps('
        'CARRIED[asked["deck"]["deck_id"]], default=vars))})\n'),
    "the command line ends with a fault where it has played": (
        PLAYS, MANA_STAND_IN, "    return 0\n", "    return 1\n"),
    "a land's name is read before its keys are looked at": (
        not_played("land and without"), MANA_STAND_IN, 'land.get("name", f"land {index}")', 'land["name"]'),
    "a figure's name is read before its keys are looked at": (
        not_played("figure and without"), MANA_STAND_IN, 'figure.get("name", f"figure {index}")', 'figure["name"]'),
    "a card's name is read before its keys are looked at": (
        not_played("nameless"), MANA_STAND_IN, 'card.get("name", f"card {index}")', 'card["name"]'),
    "a back face with a key that the stand-in does not know is taken": (
        not_played("face and more"), MANA_STAND_IN, '        if card["back_face"] is not None:\n', "        if False:\n"),
    "a back face that lacks a key is not told for it": (
        not_played("face and less"), MANA_STAND_IN, '        if card["back_face"] is not None:\n',
        '        if card["back_face"]:\n'),
    "of two lands of one name the second counts": (
        not_played("same and land"), MANA_STAND_IN, '    once("lands", deck["lands"])\n', ""),
    "of two cards of one name the second counts": (
        not_played("same and card"), MANA_STAND_IN, '    once("cards", asked["cards"])\n', ""),
    "a binary is asked for other games than are written down": (
        ("bench", "every_listed_binary"), COMPARISON, "seed=BLOOD_SEED + i", "seed=BLOOD_SEED - i"),
    "the same, where binaries are compared in pairs": (
        ("compare_stages", "every_deck_with_its_control"), COMPARISON, "seed=BLOOD_SEED + i", "seed=BLOOD_SEED - i"),
    "a label's file is another than the one written down": (
        ("bench", "every_figure_of_every_deck"), MANA_STAND_IN, "}}, of tests/mana_stand_in.py\n", "}}, of tests\n"),
    "the same, where binaries are compared in pairs, by its label": (
        ("compare_stages", "every_deck_with_its_control"), MANA_STAND_IN, "}}, of tests/mana_stand_in.py\n",
        "}}, of tests\n"),
    "a mulligan is no deal": (
        ("bench", "as_many_as_the_games_deals"), "bench/shuffle_share.py", "(mulligans + 1) * played", "played"),
    "a run's record is told by the order of its keys": (
        ("bench", "baseline_times"), "bench/python_baseline.py", "sort_keys=True, separators", "separators"),
    "a stand-in's games are not those of the side beside it": (
        ("bench", "every_figure_of_every_deck"), MANA_STAND_IN, "MOUNTAIN: Land(\"W\", Tapped())}",
        "MOUNTAIN: Land(\"W\")}"),
    "a binary of other games is timed": (
        ("goldfish_bench", "other_games_than_pythons"), COMPARE, "        for side in SAME_GAMES:\n",
        "        for side in ():\n"),
    "a further game's trace is not looked at": (
        ("goldfish_bench", "another_count_than"), PARITY, "for number, (ours, theirs) in pairs if ours != theirs)",
        "for number, (ours, theirs) in pairs if ours.turns != theirs.turns)"),
    "a sample end to end is asked of a script without the labels": (
        ("goldfish_answers", "asked_for_its_own"), ANSWERS, "goldfish_compare.HERE", "goldfish_compare.__file__"),
    # --- The games recorded ---
    "no game has a limited mana": (
        ("goldfish_recorded", "which_games"), RECORDED, "games[-1][now[0]] |= any(", "games[-1][now[0]] |= 0 * any("),
    "a limited mana of the mulligan is the game's": (
        ("goldfish_recorded", "which_games"), RECORDED, '        now[0] = "mulligan"\n', '        now[0] = "work"\n'),
    "a chunk of other questions is as it was": (
        ("goldfish_recorded", "earlier_one"), RECORDED, "(key for key in before if found[key] != before[key])",
        "(key for key in before if key != 'works' and found[key] != before[key])"),
    "the sums of a deck are not looked at": (
        ("goldfish_recorded", "earlier_one"), RECORDED, "if before and (part := differs(deck, before[number])):",
        "if False and (part := differs(deck, before[number])):"),
    "what is wrong with a file is not told": (
        WRONG_FILE, RECORDED, '        sys.exit(str(refusal))\n', '        sys.exit("another file")\n'),
    "a file with a key twice is taken": (
        ("goldfish_recorded", "key_twice"), RECORDED, ", object_pairs_hook=run.object_of", ""),
    "a file of fewer decks is taken": (
        WRONG_FILE, RECORDED, '"decks": Each(list, DECK, *[len(asked)] * 2)', '"decks": Each(list, DECK)'),
    "a file of other decks is taken": (
        WRONG_FILE, RECORDED, 'if [(deck["deck"], deck["rules"]) for deck in decks] != asked:', "if False:"),
    "a deck of fewer chunks is taken": (
        WRONG_FILE, RECORDED, "*[goldfish_reference.exporter.GOLDFISH_CHUNKS] * 2)", "0)"),
    "rules that there are not are those without the tutors": (
        ("goldfish_recorded", "rules_that_there_are_not"), RECORDED, "    if rules not in RULES:\n", "    if False:\n"),
    "a count in the file is not the one that main has published": (
        ("goldfish_recorded", "what_is_recorded"), "tests/test_goldfish_recorded.py",
        'KEPT = json.loads(FILE.read_text())["decks"]\n', 'KEPT = json.loads(FILE.read_text())["decks"]\n'
        'KEPT[2]["games_not_zero"]["comboLethal"] += 100\n'),
    "the games are recorded with the tutors on": (
        ("goldfish_recorded", "as_it_was_recorded and without and brood"), RECORDED,
        "return deck if rules == AS_IT_IS else goldfish_reference.without_top_tutors(deck)", "return deck"),
    # --- The old suite ---
    "a binary of another sha1 is taken": (
        ("old_suite", "stops_the_run"), OLD, '        if sha1 != stage["sha1"]:\n', "        if False:\n"),
    "a binary without a commit is not told": (
        ("old_suite", "stops_the_run"), OLD, 'if not re.fullmatch("[0-9a-f]{8,40}", stage["commit"])]', "if False]"),
    "a binary is built from the head": (
        ("old_suite", "built_from_its_commit"), OLD, '"archive", stage["commit"], part)', '"archive", "HEAD", part)'),
    "a clone with a new file is removed": (
        ("old_suite", "new_file_is_left and not git"), OLD, "changed = there and asked(", 'changed = "" and asked('),
    "a clone is removed where git is set to show no new file": (
        ("old_suite", "set_to_show_none"), OLD, '"--untracked-files=all", ', ""),
    "a clone is removed where git cannot look at it": (
        ("old_suite", "cannot_look_at"), OLD, "    except (SystemExit, OSError) as fault:\n",
        "    except (SystemExit, OSError) as fault:\n        shutil.rmtree(folder)\n"),
    "the exit code of what failed first is lost where the clone is left": (
        ("old_suite", "cannot_look_at"), OLD, "        code = code or 3\n", "        code = 3\n"),
    "the same, where the compiler failed first": (
        ("old_suite", "told_beside"), OLD, "        code = code or 3\n", "        code = 3\n"),
    "a clone that is left since git cannot look is right": (
        ("old_suite", "cannot_look_at"), OLD, "        code = code or 3\n", "        pass\n"),
    "a clone that cannot be taken away is not told": (
        ("old_suite", "cannot_be_taken_away"), OLD, "except (SystemExit, OSError) as fault:",
        "except SystemExit as fault:"),
    "a clone whose checkout failed is removed with what is in it": (
        ("old_suite", "checkout_failed and file and not ignores"), OLD,
        '    asked("the clone", f"git checkout of {commit}", "git", "-C", tree, "checkout", "--quiet", "--detach", commit)\n',
        '    try:\n        asked("the clone", f"git checkout of {commit}", "git", "-C", tree, "checkout", "--quiet", '
        '"--detach", commit)\n    except SystemExit:\n        shutil.rmtree(tree, ignore_errors=True)\n        raise\n'),
    "a clone whose checkout failed is removed where git finds nothing in it": (
        ("old_suite", "checkout_failed and ignores"), OLD, NOT_OUT, "    if False:\n"),
    "what is left of a commit that is not there is what git finds": (
        ("old_suite", "whose_commit_is_not_there"), OLD, NOT_OUT, "    if False:\n"),
    "the folder of a clone that was not checked out is not named": (
        ("old_suite", "whose_commit_is_not_there"), OLD,
        '        print(f"the folder: {folder}", file=sys.stderr)\n        return 3\n', "        return 3\n"),
    "a clone that was not checked out and is left is a step that failed": (
        ("old_suite", "whose_commit_is_not_there"), OLD, "        return 3\n", "        return code\n"),
    "the folder is left where nothing was cloned": (
        ("old_suite", "repository_that_is_not_there"), OLD, NOT_OUT, "    if not checked_out:\n"),
    "a build that compiles nothing is taken": (
        ("old_suite", "compiles_nothing"), OLD, "if before or not after:", "if before:"),
    "the files of a cache are not counted after": (
        ("old_suite", "built_from_its_commit"), OLD, "(before, files_in(cache)))", "(before, before + 2))"),
    "the folder of this Python is told": (
        ("old_suite", "tables_that_cannot_be_read"), OLD, '(Path(sys.prefix), "PYTHON"), ', ""),
    "a clone that a failing compiler wrote in is removed": (
        ("old_suite", "failing_compiler_wrote_in"), OLD,
        "changed = there and asked(", 'changed = "" and asked('),
    "a clone is left where the compiler fails": (
        ("old_suite", "compiler_that_fails"), OLD, "            shutil.rmtree(folder)\n", "            pass\n"),
    "what the compiler said is not told": (
        ("old_suite", "compiler_that_fails"), OLD, '(done.stderr, done.stdout)', "()"),
    "a commit that is not there is not told": (
        ("old_suite", "commit_that_is_not_there"), OLD, '{what} ended with exit code', "{what} ended with"),
    "a folder is made before the log": (
        ("old_suite", "log_that_is_there"), OLD, '    with open(args.log, "x") as log:\n',
        '    tempfile.mkdtemp(prefix="old-suite-")\n    with open(args.log, "x") as log:\n'),
    "a build finds the cache of the one before": (
        ("old_suite", "built_from_its_commit"), OLD, 'folder / "cache" / label\n', 'folder / "cache" / "all"\n'),
    "the suite's exit code is lost": (
        ("old_suite", "failing_suite"), OLD, "    return running.returncode\n", "    return 0\n"),
    "another compiler is taken": (
        ("old_suite", "another_compiler"), OLD, 'version.split()[:2] != ["blood", BLOOD_VERSION]:',
        "version.split() == []:"),
    "a compiler of a longer version is taken": (
        ("old_suite", "another_compiler"), OLD,
        'version.split()[:2] != ["blood", BLOOD_VERSION]:', "BLOOD_VERSION not in version:"),
    # --- The inventory ---
    "a tutor beside a card that takes the draw is nothing beyond": (
        ("goldfish_bench", "beyond_the_schema"), INVENTORY,
        '        found.add("tutor for the next draw beside a card that takes it")\n', "        pass\n"),
}


def masked(said: str) -> str:
    """Without this machine's paths and its user's name. Before anything is cut off here; and what pytest has cut a path
    to, three dots in the place of its end, of its beginning or of its middle, is told by being a part of one."""
    temporary, user = tempfile.gettempdir(), f"pytest-of-{Path.home().name}"
    places = [(os.getcwd(), "..."), *((each + inner, "$TMP" + word) for inner, word in (
        (f"/{user}", "/pytest-of-USER"), ("", "")) for each in (os.path.realpath(temporary), temporary)),
              (sys.prefix, "PYTHON"), (str(Path.home()), "~"), (user, "pytest-of-USER")]
    for place, word in places:
        said = said.replace(place, word)
    for place, word in places[1:-1]:
        beginnings, ends = ("|".join(map(re.escape, parts)) for parts in (
            [place[:length] for length in range(len(place) - 1, 0, -1)],
            [place[start:] for start in range(1, len(place))]))
        said = re.sub(rf"(?<![\w.~/$])(?:{beginnings})(?=\.\.\.|$)", word, said)
        said = re.sub(rf"(?<=\.\.\.)(?:{ends})(?=/|$)", word, said)
    return said


outcome.masked = masked         # of that script, a record of step 2, which knows no path that is cut


def tree(folder: Path) -> Path:
    """A copy of the harness in a repository's place, what it only reads linked."""
    engine = folder / "experiments/blood-engine"
    for part in ("adapter", "bench", "goldfish", "tests"):
        shutil.copytree(BASE / part, engine / part, ignore=shutil.ignore_patterns("results", "build", "__pycache__"))
    for name in ("engine", "engine-1b", "goldfish/build", "bench/results"):
        (engine / name).symlink_to(BASE / name)
    for name in ("scripts", "data", "tests"):
        (folder / name).symlink_to(BASE.parents[1] / name)
    return engine


def ran(folder: Path, test: tuple[str, str]) -> tuple[int, str]:
    file, picked = test
    done = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "outcome", "-p", "mutate_harness", "-p",
                           "no:cacheprovider", f"experiments/blood-engine/tests/test_{file}.py", "-k", picked],
                          cwd=folder, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          env=os.environ | {"PYTHONPATH": f"{STEP_2}:{HERE}", "BLOOD_PARITY_GAMES": "320"})
    return done.returncode, done.stdout


def tried(title: str | None, work: Path) -> tuple[bool, str]:
    """Under the edit, or under none each test once: whether it is as it should be, and what to say of it."""
    if title is None:
        tree(work / "none")
        tests = sorted({edit[0] for edit in EDITS.values()})
        codes = {test: ran(work / "none", test)[0] for test in tests}
        failed = "".join(f"\n  {test}: {code}" for test, code in codes.items() if code)
        return not failed, f"no edit: {len(tests)} tests, exit codes {sorted(set(codes.values()))}{failed}"
    test, file, text, new = EDITS[title]
    folder = work / str(list(EDITS).index(title))
    source = (path := tree(folder) / file).read_text()
    if source.count(text) != 1:
        return False, f"{title}: {source.count(text)} times in {file}: {text}"
    path.write_text(source.replace(text, new))
    _, said = ran(folder, test)
    how, lines = outcome.verdict(said)
    shutil.rmtree(folder)
    lines = [line.replace("experiments/blood-engine/tests/", "")[:220] for line in lines]
    return how == "fails at an assertion", "\n  ".join([f"{title} ({file}; {test[0]} -k '{test[1]}'): {how}", *lines])


def main() -> int:
    if unknown := [title for title in sys.argv[1:] if title not in EDITS]:
        sys.exit(f"no such edit: {unknown}; those there are: {list(EDITS)}")
    titles, right = sys.argv[1:] or [None, *EDITS], True
    with tempfile.TemporaryDirectory() as folder, ThreadPoolExecutor(16) as pool:
        for good, said in pool.map(tried, titles, [Path(folder)] * len(titles)):
            right &= good
            print(said if good else f"NOT AS IT SHOULD: {said}", flush=True)
    print(f"{len([title for title in titles if title])} edits, {'each' if right else 'NOT each'} as it should be")
    return int(not right)


if __name__ == "__main__":
    sys.exit(main())
