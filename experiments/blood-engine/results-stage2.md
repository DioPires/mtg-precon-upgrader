# Results of stage 2: the goldfish

The ledger of stage 2, in the form of `results.md`. Every measurement has a row or a table here with its raw file, or the words "raw output not kept". A results file is never overwritten: a new run gets a new file and new rows.

How to read it: medians, with the least and the most in brackets, unless a column says otherwise. CPU is user and system time. Load is the machine's one-minute load average (18 cores). Every run was made on the same shared machine, an Apple M5 Pro, macOS 27.3, Python 3.13.13. It was busy in most of them, and less so in run 4 of the benchmark, whose figures are the ones to quote for anvil-chorus on its own binary, `anvil-2` (load 6 to 15 on one core, 9 to 20 with 16 processes); zada-hedron-grinder's are run 6's, of the binary `zada-3` (load 5 to 31 on one core, 7 to 23 with 16 processes), and for broodfire-hatchery run 4 of step 3 is the one, on `broodfire-2` (load 4 to 6 on one core, 4 to 14 with 16 processes). **The three decks on one binary, `broodfire-2`: "Step 4". With an answer of figures, on `figures-1`: "Step 5", the last section, "Change B".** Python's goldfish is `scripts/export_simulation_results.py` as at commit `4f11de5b`, unchanged at `6bc140d2`. Raw files are under `bench/results/`, unless a heading says otherwise. The Blood goldfish: steps 1 to 5, from "Step 1" on.

"The export's games" are the 10,000 games a deck of `compute_goldfish_section`: 16 chunks of 625, seeds 14599011 to 14599026.

## Before step 0: the investigation

2026-12-29, commit `4f11de5b`, one process at a time, load 28 to 96. The raw files are in the owner's private notes and not in this repository. Method and more figures: `findings.md` and `feasibility.md` there.

### What a game costs in Python, and where

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery | n | Raw file (private notes) |
|---|---|---|---|---|---|
| Statements executed, 10,000 games | 892 | 1,005 | 1,243 | 1 run | `cover_run.log` |
| The same, 300 games | 880 | 998 | 1,208 | 1 run | `cover_run.log` |
| CPU ms a game, 320 games | 2.48 | 4.76 | 4.02 | 1 run, load 46 to 47 | `timing.txt` |
| The same, another run | 2.7 | 5.2 | 4.8 | 1 run, load to 69 | raw output not kept (`findings.md` has the figures) |
| Games a CPU second, first run | 404 | 210 | 248 | 1 run, load 46 to 47 | `timing.txt` |
| The same, the other run | 374 | 194 | 210 | 1 run, load to 69 | raw output not kept |
| CPU s, 10,000 games, records kept | 19.4 to 26.6 | 45.1 to 49.9 | 35.0 to 46.2 | 3 runs, load 9 to 81 | `fe_play_{deck}_*.txt` |
| CPU s, 10,000 games, records and deals kept | 20.6 | 49.6 | 44.6 | 1 run, load 7 to 96 | `fe_play_{deck}_a.txt` |
| CPU s, 10,000 games replayed, forward | 26.2 | 50.1 | 42.5 | 1 run, load 35 to 63 | `fe_replay_{deck}_forward.txt` |
| CPU s, 10,000 games replayed, in reverse | 24.6 | 50.8 | 41.6 | 1 run, load 31 to 62 | `fe_replay_{deck}_reverse.txt` |
| Games under cProfile | 8,000 | 4,800 | 4,800 | 1 run, load 32 to 45 | `profile_{deck}_top40.txt` |
| their CPU s, which cProfile inflates | 65.3 | 68.3 | 67.9 | the same | `profile_{deck}_top40.txt` |
| their function calls, millions | 303 | 302 | 316 | the same | `profile_{deck}_top40.txt` |
| Set-up, CPU ms a deck, median of 20 | 15.2 | 12.7 | 18.0 | 1 run, load 46 to 47 | `timing.txt` |
| The same, as `findings.md` has it: 13 to 21, all three | | | | | raw output not kept for the 21 |
| Shuffles a game (3 at most) | 1.57 | 1.81 | 1.50 | 320 games | `model_{deck}.txt` |
| Payment searches a game | 57.7 | 72.3 | 100.4 | 320 games | `model_{deck}.txt` |
| of those, answered no | 28.8 | 31.5 | 54.5 | 320 games | `model_{deck}.txt` |
| of those, by the count of mana alone | 28.6 | 30.8 | 52.1 | 320 games | `model_{deck}.txt` |
| with the pool and cost of an earlier one of the game | 26.1 | 38.3 | 37.6 | 320 games | `model_{deck}.txt` |
| Pool readings a game (board unchanged in) | 78 (52) | 87 (62) | 98 (61) | 320 games | `model_{deck}.txt` |

The three decks execute 1,355 statements together and 777 in common; static reach from `simulate_goldfish_game` is 145 functions, 5,113 lines and 2,539 statements (`reach.txt`). Records are equal under other hash seeds (`hash_seed.txt`, 640 games a deck; `fe_seeds.txt`, 10,000).

Shares of the games' CPU, sampled each ms of CPU over 3,200 games a deck, load 38 to 63 (`samples.txt`):

| Part | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Payment search | 36.5% | 28.5% | 40.5% |
| Reading the board into the pool | 25.7% | 13.3% | 23.0% |
| Combo and assembly checks | 4.6% | 37.6% | 8.5% |
| Cost reductions and convoke | 11.6% | 7.0% | 8.0% |
| The turn loop's own code | 11.3% | 7.5% | 9.3% |
| Hatch and combat rules | 2.4% | 1.5% | 3.2% |
| Land drop and searches | 3.6% | 1.7% | 3.0% |
| The record | 1.9% | 1.3% | 1.5% |
| Resolving a card | 1.3% | 0.6% | 2.1% |
| Shuffle and mulligan | 0.8% | 0.6% | 0.7% |
| Cast order | 0.4% | 0.3% | 0.3% |

### Changes to Python alone, tried and measured

CPU left, of the exporter's as it is (1.00), cumulative; medians of 5 rounds of 640 games, the last row 3 rounds; load 32 to 58 for A to D (`variants.txt`, `variants_f.txt`). Every variant gave the exporter's records on those games, the last one also on 4,800 games a deck (`variants_f_4800.txt`). In brackets: D again, in the last row's run. Runs of one variant differ by up to 0.07. None is in the exporter; they became the owner's separate patch.

| Change | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| A. No one-shot source and no attacking mana creature: the first payment found is kept | 0.76 | 0.86 | 0.86 |
| B. A pool remembers its answers; a cost larger than the pool is refused by count | 0.73 | 0.81 | 0.82 |
| C. The grant to every land is read once a board reading | 0.67 | 0.79 | 0.77 |
| D. No reducer on the battlefield: no reduction worked out | 0.66 (0.70) | 0.79 (0.72) | 0.72 (0.78) |
| E. Each mana's rank remembered inside a search: no effect beyond the noise, rejected | 0.67 | 0.76 | 0.76 |
| F. A combo line that no card in hand can complete is left early; cheaper cost sums | 0.71 | 0.66 | 0.78 |

### One call into Blood

CPU a call (`ffi_call.txt`): a Python function of two integers 0.03 us; a Blood library's, through `ctypes`, 0.23 us; over 100 bytes 0.36 us; the same with a pool of 7 mana packed by Python 1.77 us. A process that plays one game of stage 1: about 2,400 us.

### Feasibility: recorded deals

10,000 games a deck (`fe_play_{deck}_*.txt`, `fe_replay_{deck}_*.txt`, `fe_sections.txt`, `fe_seeds.txt`).

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Records equal while recording, replayed forward, replayed in reverse | 10,000 each | 10,000 each | 10,000 each |
| Chunk results rebuilt from the records | 16 of 16 | 16 of 16 | 16 of 16 |
| Committed sections, as JSON text | equal | equal | equal |
| Libraries dealt (games with 1, 2, 3) | 15,518 (6,066, 2,350, 1,584) | 18,045 (4,741, 2,473, 2,786) | 15,005 (6,302, 2,391, 1,307) |
| Different records | 9,998 | 9,986 | 9,984 |
| Largest `combat`, `cumulativeDamage` | 39, 196 | 69, 204 | 12,662, 53,581 |
| Lines assembled, of all | 33 of 10,000 | 1,961 of 20,000 | 1,395 of 20,000 |
| Of 500 games, record unchanged when the first draw and the bottom card change places | 97 | 85 | 86 |
| The deals kept, gzip | 1.37 MB | 1.65 MB | 1.52 MB |

## Step 0: the harness

2026-12-29, base `6bc140d2`, working tree. No Blood. A load is the one-minute average at the start and at the end of a run; the machine was shared, and loads of over 60 were seen between them.

**No duration of step 0 is a measurement of speed, those of "Python's goldfish timed" excepted.** A timed run is to start at a load under 25 (`README.md`), and that one did, at 24. These, which only count and compare, began above it, so what they took means nothing: the reference runs 1 and 2 (45 and 27; run 2's 1,151.83 s are twice run 1's 568.64 s for much the same work), the reach runs of anvil-chorus (run 3, 58) and zada-hedron-grinder (49), the fields' run 1 (36), the inventory's runs 1 and 2 (29 and 33), `goldfish_schema_before_run1` (35) the mutation runs 3, 4 and 7 (32, 27 and 35), the reference run 3 (31, 888.23 s), of the fourth pass `goldfish_tests_run2` (26), the fields' run 3 (33), the inventory's run 4 (26), `goldfish_dropped_cases_run1` (30) and `goldfish_schema_before_run3` (26), and every run of the fifth: `goldfish_schema_before_run4` (31), `goldfish_coverage_run4` (33), `goldfish_tests_run3` (30) and the mutation run 8 (32). The rest began under 25, beside other work on the machine, and mean no more. What a run counted or compared does not depend on the load.

### Python's games recorded, replayed and merged

Raw: `goldfish_reference_run3.txt` (`tests/test_goldfish_reference.py`), the export's games, n = 1, on the code of the fourth pass: 17 passed in 888.23 s (no measure of speed, above), 18:14 to 18:29 UTC, load 31 to 35; paths of the machine were cut from the file after the run. The fifth pass did not run it again: these games are played by `goldfish_reference.play`, which sends no request, so the check at dispatch is not on its path. What that pass changed on it is the encoder's refusals alone, and at 320 games a deck the test gives the same (`goldfish_tests_run3.txt`). Run 2 (`goldfish_reference_run2.txt`, 17 passed in 1,151.83 s, 16:22 to 16:42 UTC, load 27 to 29), before the walker, gave the same figures. Run 1 (`goldfish_reference_run1.txt`, 14:24 to 14:34 UTC, load 45 to 18) gave the same figures; it compared the untraced games with the traced ones by the chunk's results alone, and one by one for 10 games a deck. None of the three prints a digest of the records: that they are the same is said of the printed figures. The test prints one since the fifth pass, the sha256 of each deck's games in play order, for a later run to be held to; `goldfish_tests_run3.txt` has it for 320 games a deck. For each deck and chunk:

- the games played with the deals, the trace and the counters recorded give the native chunk's result, value types included, and leave the generator as the native chunk does;
- the untraced games, one by one, are the traced ones;
- the deals alone give the same games, questions and counts of work;
- the merged games give the committed `goldfish` and `comboAssembly` sections as JSON text, where a chunk put in another's place does not.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Committed sections, as JSON text | equal | equal | equal |
| Chunk results from the games | 16 of 16 | 16 of 16 | 16 of 16 |
| Libraries dealt (games with 1, 2, 3) | 15,518 (6,066, 2,350, 1,584) | 18,045 (4,741, 2,473, 2,786) | 15,005 (6,302, 2,391, 1,307) |
| Games in which each assembly line is assembled | 33 | 442, 1,519 | 966, 429 |
| Payment questions a game | 58.5 | 68.8 | 88.8 |
| Payment searches (`match`) a game | 86.8 | 119.9 | 137.9 |
| Pool readings a game | 78.1 | 86.9 | 97.0 |
| `combo_line_costs` calls a game | 0.0 | 33.0 | 35.0 |
| `assembly_tutor_cost` calls a game | 29.7 | 65.0 | 68.7 |

Games in which a field is not 0 on some turn, of 10,000:

| Field | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| `lands` | 10,000 | 9,999 | 9,999 |
| `ramp` | 4,617 | 2,482 | 7,749 |
| `threats` | 9,989 | 9,952 | 9,911 |
| `availableMana` | 10,000 | 9,998 | 9,999 |
| `pressure` | 9,999 | 9,978 | 9,966 |
| `combat` | 9,998 | 9,976 | 9,863 |
| `cumulativeDamage` | 9,998 | 9,976 | 9,863 |
| `commanderCast` | 9,963 | 9,837 | 9,786 |
| `firstThreat` | 9,989 | 9,952 | 9,911 |
| `meaningfulBoard` | 9,984 | 9,804 | 9,623 |
| `lethalProxy` | 9,646 | 9,354 | 9,181 |
| `comboLethal` | 0 | 623 | 378 |

A field that does not vary: anvil-chorus's `comboLethal`, 0 in every game, since the deck has no combo line and its tables cannot move it. It is left to zada-hedron-grinder, the first deck that moves it.

### What crosses the boundary, and how it is checked

**The walker.** `held` in `adapter/goldfish_schema.py` goes through a value and what is declared for it together, every entry included, whether or not another part names it: exact container, exact keys, a kind for each leaf. A type is meant exactly (True is no 1, a Counter is no dict, a subclass of `str` is no text), of a dict's keys and of the members of an only value too; a name is never empty. The declarations: `SET_UP` in `goldfish_tables.py` for the exporter's set-up; the dataclasses of `goldfish_tables.py`, `goldfish_wire.py` and `goldfish_trace.py`, by their type hints, for a request, an answer and the games that Python plays (`goldfish_reference.game_of`, which went round the walker until the third pass).

**The tables are held to the set-up.** `canonical` in `goldfish_tables.py` takes tables, those of the encoder and those built by hand alike, only if the set-up that they stand for (`set_up_of`) passes `SET_UP`'s walk and is encoded as these very tables. What `tables_of` cannot give is therefore refused, whether or not anyone thought of it, and a field added to one of the two and not to the other is refused at the first deck or case that uses it. It walks the tables' exact types itself, first: to Python True and 1 are equal, and it took `commander=True` when it was called alone. `goldfish_fields.playing_from` and every request pass through it.

**A request is held at dispatch.** `sendable` in `goldfish_wire.py` is all of the check: the walk, the version included, then `canonical`, then each deal. `request_of` asks it, and `goldfish_run.played` and `goldfish_wire.encode` ask it again of whatever they are given, so a `Request` that was built directly, or one whose lists were changed since, is refused before a process starts. `test_no_request_is_sent_unchecked`: four built directly, three changed after `request_of`; the code of the fourth pass sent all seven (`goldfish_schema_before_run4.txt`).

- **One part is not closed this way**: which cards a `Reducer` matches (`matches`, `matches_every_type`). They are the answers of the exporter's `spell_matches_reducer`, and the tables hold neither the filter nor what it reads (a card's type line, whether it is a changeling, whether it is colourless), so they do not lead back to a filter. Held of them: places in `cards`, in order, each once, and all of `matches` in `matches_every_type`. Tables built by hand can still name a set of cards that no one filter of the exporter's matches, and are taken; a game played from them is well defined.
- Rules with words and a path of their own, since a reader of the tables relies on them (`together`): a card's number is a place in `cards`; `cards` in name order, each once, 256 at most; one reducer a card, and none for a card with convoke; `matches` within `matches_every_type`; a land has an entry; every sum that a game makes of the tables' numbers within 2^31 - 1, next; no card with a trigger as a creature enters. By their kinds: a line has a slot, a mana has a colour, a card has a name.
- The sums, each at the most that any order of the deck gives, the commander counted beside the decklist: a cost's total; the damage over all turns; the pressure; the mana made at once; a card's mana with the lands that it finds (what orders two mana sources: `_proactive_cast_key`); what the reducers take off a spell, copies counted (`spell_cost_reduction`); the last turn with 99 or a card's delay added (`resolve_cast_effects`, `combatReadyTurn` and `manaActiveTurn`). The last four are the fifth pass's: until then the code said that no sum can pass 2^31 - 1, and these could. They were found by reading each addition, multiplication and `sum` in the functions that a game reaches; the rest are on lines of features that the tables refuse, or count cards. Anvil-chorus's tables come near none of the bounds.
- `test_tables_that_no_set_up_gives` (`tests/test_goldfish_wire.py`) puts 36 faults, one or more for each rule and seven that only the round trip sees, to a request and to Python's side; the encoder of round 2 took 17 of the 28 that there were in the fourth pass (`goldfish_schema_before_run3.txt`), that of round 3 the six of the new sums (`goldfish_schema_before_run4.txt`). `test_tables_built_by_hand_that_a_set_up_gives`: each field of a card with another value is taken, and each new sum at its bound. `test_tables_follow_the_schema_of_the_set_up`: a key of `SET_UP` made stricter refuses the request.

Rules between other parts (a total that is the sum, a list of tutors for each slot, a deal that is the decklist, a digest) are checked after the walk, by name.

**The test.** `tests/test_goldfish_schema.py` puts each of a list of wrong values at the first and the last place of every declared path, and at the first that holds something: True, 1.0, NaN, inf, -1, 2^70, a text that is not ASCII, a text with half a surrogate pair, which UTF-8 cannot write, as a value and as a key, a dict, a list, None, a complex number; a number for a flag and a flag for a number; nothing in a text or a container; the same text of a subclass of `str`, as a value, a member or a key; the same members in each other container, a Counter and a subclass of list among them; an OrderedDict, a look-alike, a subclass; each key missing, a key more, an empty key, a key that is no text, a key twice in the JSON, a name that is not its key. Each is to be refused with exactly the path to it, compared key by key; a member of a list or a tuple by its own index, which the check took any index for until the fifth pass. A set's member has none. What is right after all (True for a flag, another text for a text, None or nothing where it may be) is listed there by hand.

| | Declared paths tried | Wrong values, all refused | Not tried: not carried | Not tried: the adapter writes it | Of these values, round 2's code let through (`goldfish_schema_before_run3.txt`) | Of round 2's list, round 1's code let through or was stopped by another error (`goldfish_schema_before_run2.txt`) |
|---|---|---|---|---|---|---|
| the set-up | 141 | 3,743 | 35 | 2 | 32 | 88 of 2,976 |
| a request | 97 | 2,700 | 0 | 2 | 6 | 1,806 of 2,026 |
| an answer | 20 | 460 | 0 | 0 | 0 | 0 of 398 |

- Not carried: a wrong value there is taken and changes no table (`test_what_is_not_carried_changes_nothing`); the reasons are in the table below. The adapter writes itself: the outermost dict and the dict of the module's values of a set-up; the outermost record and `version` of a request.
- Refusals with no path, or with the path to another part: a key twice in the JSON (the parser's hook, `run.object_of`, sees the object and names its keys), and the rules between parts that a right kind can break (`ELSEWHERE` and `ANOTHER_RULE` in the test, each with its words): an answer's `work` or `questions` null under a trace that asks for them, and what holds nothing (no profiles, no cards, no decklist, no colours of the exporter's filters, a hand, a library or a game's list with nothing in it).
- What round 4's found in round 3's code, all fixed (`goldfish_schema_before_run4.txt`): a text that UTF-8 cannot write was taken in 21 places, a card's name among them, which stopped the encoding later, and refused by another rule, with another path, in 5.
- What round 3's values and faults found in round 2's code, all fixed: the 17 faults of tables above; an empty name of a card wherever one is declared, in a set-up and in a request, an empty creature type or type word, and an empty key of a dict by name; a dict's key or a member of an only value (`("untapped",)`) of a subclass of `str`; Python's own games not held as an answer is.
- What round 2's values found in round 1's code, all fixed:
  - set-up: a reducer whose name is no card of the deck was not looked at, nor was what an entry of `CREATURE_ENTRY_TRIGGERS` holds;
  - request: nothing of `tables` was checked in `request_of`, neither types nor ranges nor containers, nor that a card's number is a place in `cards`; a Counter, tuple or subclass of list passed for a library, a game or the list of games, a look-alike or a subclass for a `Start`, a field more for any of the deals; a value of another type for `tables`, `chunks`, a game or a library stopped with an AttributeError or a TypeError that names nothing;
  - answer: none was let through. A question that is not ASCII was refused with an error that did not name it.

The set-up:

| Of | Keys | Taken |
|---|---|---|
| `tables_of`'s arguments | `decklist` | a list of (a UTF-8 text of 1 or more letters) |
| `tables_of`'s arguments | `context` | a dict of its keys, below |
| `tables_of`'s arguments | `meaningful_threshold` | a whole number from 0 to 2^31 - 1 |
| the context | `profiles` | a dict by name of (a dict of its keys, below), whose name is its key |
| the context | `commanderName` | a UTF-8 text of 1 or more letters |
| the context | `commanderColors` | a list of (a letter of WUBRGC), none twice |
| the context | `assemblyLines` | a list of (a dict of its keys, below) |
| the context | `spellCostReducers` | None or a dict of its keys, below |
| the context | `mulliganKeep`, `reservedPieces`, `lineMembers`, `earlyCasts` | a frozenset of (a UTF-8 text of 1 or more letters) |
| the context | `comboLines` | only `[]` |
| the context | `handOnlyPieces` | only `frozenset()` |
| the context | `cascade`, `copyEngine`, `tokenEngine`, `deployEngine`, `drawEngines`, `amassEngine`, `hatchEngine`, `tokenMakers`, `lifeGainEngine`, `hasteSources`, `combatModifiers`, `pingEngine`, `landEngine` | only `None` |
| the context | `imprintKeep`, `heldAlternatives` | not carried: an imprint's, which is refused |
| the context | `castSubstitutes`, `earlyMoved` | not carried: the method text's |
| a card's profile | `name` | a UTF-8 text of 1 or more letters |
| a card's profile | `typeLine` | a UTF-8 text |
| a card's profile | `typeWords` | a frozenset of (a UTF-8 text of 1 or more letters) |
| a card's profile | `colors` | a frozenset of (a letter of WUBRGC) |
| a card's profile | `manaCost` | a dict of its keys, below |
| a card's profile | `manaAtoms` | a list of (a frozenset of 1 or more (a letter of WUBRGC)) |
| a card's profile | `manaSourceDelay` | None or a whole number from 0 to 2^31 - 1 |
| a card's profile | `landEntry` | None or ('untapped',) or ('tapped',) or ('legendaryCreature',) or a tuple of ('anyType'), (a frozenset of (a basic land type)) |
| a card's profile | `landTypes` | a frozenset of (a basic land type) |
| a card's profile | `librarySubtypes` | a set of (a basic land type) |
| a card's profile | `landRamp` | None or a dict of its keys, below |
| a card's profile | `cmc`, `immediateDraw`, `impact`, `combat` | a whole number from 0 to 2^31 - 1 |
| a card's profile | `isLand`, `isPermanent`, `isThreat`, `isDraw`, `isInteraction`, `manaTapsSelf`, `vigilance`, `entersTapped`, `drawTapsSelf`, `libraryLand`, `libraryBasic`, `changeling`, `isColorless` | True or False |
| a card's profile | `manaOnce`, `manaBoard`, `manaOnCast`, `manaLandfall` | only `[]` |
| a card's profile | `onceLeaves`, `manaOneColour`, `neverPlayed`, `landSwap`, `conditionalCreature` | only `False` |
| a card's profile | `onceRearm`, `manaTurns`, `imprint`, `landEntryCost`, `landFaces`, `landFetch`, `landCrack`, `eachLandIs`, `landGrant`, `enchantsLandType`, `creatureDevotion` | only `None` |
| a card's profile | `landOutputs` | not carried: Reflecting Pool's, whose board term is refused |
| a card's profile | `printedPower` | not carried: The Great Henge's, a combat modifier's or a land engine's, which are refused |
| a card's profile | `devotionSymbols` | not carried: a devotion's, and what reads one is refused |
| a card's profile | `subtypes` | not carried: a land's that enters by a reveal, which is refused |
| a card's profile | `isBasic` | not carried: copied to a land's record for the rule of one that enters by a count of basic lands, which is refused |
| a card's profile | `targetsOnlyCreature`, `tokenCreatures` | not carried: a copy, hatch, deploy or cascade engine's, which are refused |
| a card's profile | `libraryTypeWords` | not carried: a combo line's or a tutor's extra cost's, which are refused |
| a card's profile | `wastedAhead`, `tapAbility`, `libraryColors`, `libraryChangeling` | not carried: read by the set-up alone |
| a card's profile | `manaVerdicts` | not carried: the method text's |
| a card's profile | `tapUsed` | True or False (may be missing) |
| a card's profile | `manaReserve`, `landEngineHeld`, `stationBody` | only `False` (may be missing) |
| a card's profile | `xPaid` | only `0` (may be missing) |
| a card's profile | `urzaKeep` | not carried: Urza's, whose board term is refused (may be missing) |
| its `manaCost` | `generic`, `W`, `U`, `B`, `R`, `G`, `C`, `total` | a whole number from 0 to 2^31 - 1 |
| its `manaCost` | `X` | only `0` |
| its `landRamp` | `count`, `toHand` | a whole number from 0 to 2^31 - 1 |
| its `landRamp` | `basicOnly`, `entersTapped` | True or False |
| its `landRamp` | `allowedSubtypes` | a set of (a basic land type) |
| its `landRamp` | `perType` | only `[]` |
| its `landRamp` | `sharedType` | only `False` |
| an assembly line | `slots` | a list of 1 or more (a dict of its keys, below) |
| an assembly line | `fetches` | a list of ([]) |
| an assembly line | `name`, `pieces`, `requiresCommander`, `description`, `xRefused` | not carried: the method text's |
| a slot | `members` | a list of (a UTF-8 text of 1 or more letters) |
| a slot | `isCommander` | only `False` |
| a slot | `noPriority` | not carried: read by the set-up alone |
| `spellCostReducers` | `reducers` | a dict by name of (a dict of its keys, below or a dict of its keys, below) |
| `spellCostReducers` | `allCreatureTypes` | a tuple of (a UTF-8 text of 1 or more letters) (may be missing) |
| `spellCostReducers` | `notModeled` | not carried: the method text's (may be missing) |
| a reducer with a filter | `amount` | a whole number from 0 to 2^31 - 1 |
| a reducer with a filter | `spells` | 'artifact' or 'black' or 'blue' or 'colourless' or 'colourless7' or 'creature' or 'green' or 'instantSorcery' or 'nonartifact' or 'noncreature' or 'red' or 'white' or 'x' |
| a reducer with a filter | `creatureType` | a UTF-8 text of 1 or more letters (may be missing) |
| a convoke card's entry | `amount` | only `'convoke'` |
| a convoke card's entry | `self` | only `True` |
| the exporter's module | `NUM_TURNS`, `GOLDFISH_LETHAL_DAMAGE_PROXY` | a whole number from 0 to 2^31 - 1 |
| the exporter's module | `CAST_TURN_ACTIVATION_DRAW` | a dict by name of (a whole number from 0 to 2^31 - 1) |
| the exporter's module | `SPELL_COST_REDUCER_COLOURS` | a dict by name of (a letter of WUBRG) |
| the exporter's module | `COLOR_SYMBOLS` | only `'WUBRGC'` |
| the exporter's module | `CREATURE_ENTRY_TRIGGERS` | a dict by name of (a dict of its keys, below) |
| the exporter's module | `ENTRY_TRIGGER_DOUBLER` | not carried: of CREATURE_ENTRY_TRIGGERS, whose cards are refused |
| the exporter's module | `COST_KEYS`, `HYBRID_PIPS` | not carried: a combo line's or a tutor's extra cost's, which are refused |
| the exporter's module | `PIECE_SUPPLY` | not carried: a combo line's, which is refused |
| the exporter's module | `LOTUS_TOKEN` | not carried: the life-gain engine's and a combo line's, which are refused |
| the exporter's module | `X_SPELL_DRAW`, `X_SPELL_MIN_X` | not carried: a cost's with {X}, which is refused |
| the exporter's module | `CARD_TYPE_WORDS` | not carried: a board term's, which is refused |
| the exporter's module | `LAND_SUBTYPE_COLORS` | not carried: a board term's or a search's for lands that share a type, which are refused |
| the exporter's module | `gate_tags_lib` | not carried: a copy, hatch, deploy or cascade engine's, which are refused |

The request and the answer (`Work`, `Game` and `Answer`):

| Of | Fields | Taken |
|---|---|---|
| `Request` | `version` | 1 |
| `Request` | `trace` | 'off' or 'digest' or 'full' |
| `Request` | `tables` | a Tables |
| `Request` | `chunks` | a list of (a Seeded or an Orders or a Dealt) |
| `Tables` | `turns`, `lethal_damage`, `meaningful_pressure`, `commander` | a whole number from 0 to 2^31 - 1 |
| `Tables` | `commander_colours` | a text of letters of WUBRGC, in that order, none twice |
| `Tables` | `cards` | a list of (a Card) |
| `Tables` | `decklist`, `convoke`, `every_type_cards` | a list of (a whole number from 0 to 2^31 - 1) |
| `Tables` | `reducers` | a list of (a Reducer) |
| `Tables` | `assembly_lines` | a list of (an AssemblyLine) |
| `Card` | `name` | a UTF-8 text of 1 or more letters |
| `Card` | `mana_value`, `mana_delay`, `draws`, `impact`, `combat` | a whole number from 0 to 2^31 - 1 |
| `Card` | `cost` | a Cost |
| `Card` | `colours` | a text of letters of WUBRGC, in that order, none twice |
| `Card` | `is_land`, `is_permanent`, `is_creature`, `is_legendary`, `is_interaction`, `is_threat`, `is_draw`, `taps_for_mana`, `vigilance`, `enters_tapped`, `library_land`, `library_basic`, `tap_used`, `reserved`, `mulligan_keep`, `line_member`, `early` | True or False |
| `Card` | `makes` | a list of (a text of 1 or more letters of WUBRGC, in that order, none twice) |
| `Card` | `entry` | an Untapped or a Tapped or a NeedsLegendaryCreature or a NeedsLandType or None |
| `Card` | `land_types`, `library_types` | a list of (a basic land type), none twice |
| `Card` | `search` | a LandSearch or None |
| `Cost` | `generic`, `W`, `U`, `B`, `R`, `G`, `C` | a whole number from 0 to 2^31 - 1 |
| `Untapped` | `kind` | 'untapped' |
| `Tapped` | `kind` | 'tapped' |
| `NeedsLegendaryCreature` | `kind` | 'needs_legendary_creature' |
| `NeedsLandType` | `kind` | 'needs_land_type' |
| `NeedsLandType` | `types` | a list of (a basic land type), none twice |
| `LandSearch` | `to_battlefield`, `to_hand` | a whole number from 0 to 2^31 - 1 |
| `LandSearch` | `basic_only`, `enters_tapped` | True or False |
| `LandSearch` | `types` | a list of (a basic land type), none twice |
| `Reducer` | `card`, `generic` | a whole number from 0 to 2^31 - 1 |
| `Reducer` | `matches`, `matches_every_type` | a list of (a whole number from 0 to 2^31 - 1) |
| `AssemblyLine` | `slots` | a list of 1 or more (a list of (a whole number from 0 to 2^31 - 1)) |
| `Seeded` | `kind` | 'seeded' |
| `Seeded` | `seed` | a whole number from 0 to 2^63 - 1 |
| `Seeded` | `games` | a whole number from 1 to 2^31 - 1 |
| `Orders` | `kind` | 'orders' |
| `Orders` | `games` | a list of 1 or more (a list of 1 to 3 (a list of (a whole number from 0 to 2^31 - 1))) |
| `Dealt` | `kind` | 'dealt' |
| `Dealt` | `games` | a list of 1 or more (a Start) |
| `Start` | `hand`, `library` | a list of (a whole number from 0 to 2^31 - 1) |
| `Answer` | `version` | 1 |
| `Answer` | `chunks` | a list of (a list of (a Game)) |
| `Game` | `shuffles` | a whole number from 0 to 3 |
| `Game` | `turns` | a list of (a list of 12 (a whole number from 0 to 2^31 - 1)) |
| `Game` | `assembly` | a list of (a whole number from 1 to 2^31 - 1 or None) |
| `Game` | `work` | a Work or None |
| `Work` | `asked`, `match`, `refresh_pool`, `combo_line_costs`, `assembly_tutor_cost` | a whole number from 0 to 2^63 - 1 |
| `Work` | `digest` | a whole number from 0 to 2^32 - 1 |
| `Work` | `questions` | a list of (an ASCII text) or None |

### What anvil-chorus's games show of each field

Raw: `goldfish_fields_run3.json` and `.txt` (`bench/goldfish_fields.py`), 18:10 to 18:11 UTC, load 33 to 26, on the code of the fourth pass; the fifth changed only what is refused, and did not run it again. The same figures as run 2 (`goldfish_fields_run2`), 17:19 to 17:20 UTC, load 7 to 6, the same figures as run 1 (`goldfish_fields_run1`), whose Python could read three values that the tables do not hold without stopping (`urzaKeep`, a type word other than three, a function's default from the module); run 1: 15:53 to 15:55 UTC, load 36 to 33: 160 games off the export's first seed and 160 off seed 7, played from the tables alone, with one field at a time saying nothing (0, false or empty in every card; for the rest, as named). "Constant": it says nothing in this deck as it is. The trace is the games' digest and counts of work.

| Field | Constant | Of 320 games, another record | Another record or trace |
|---|---|---|---|
| `turns` + 1 |  | 320 | 320 |
| `lethal_damage` + 1 |  | 26 | 26 |
| `meaningful_pressure` + 1 |  | 12 | 12 |
| `commander`: another card |  | 320 | 320 |
| `commander_colours` |  | 10 | 77 |
| `cards.mana_value` |  | 186 | 205 |
| `cards.cost.generic` |  | 320 | 320 |
| `cards.cost.W` |  | 311 | 320 |
| `cards.cost.U` | yes | 0 | 0 |
| `cards.cost.B` | yes | 0 | 0 |
| `cards.cost.R` | yes | 0 | 0 |
| `cards.cost.G` | yes | 0 | 0 |
| `cards.cost.C` | yes | 0 | 0 |
| `cards.colours` |  | 0 | 38 |
| `cards.is_land` |  | 320 | 320 |
| `cards.is_permanent` |  | 320 | 320 |
| `cards.is_creature` |  | 52 | 83 |
| `cards.is_legendary` |  | 50 | 50 |
| `cards.is_interaction` |  | 15 | 254 |
| `cards.is_threat` |  | 320 | 320 |
| `cards.is_draw` |  | 18 | 29 |
| `cards.makes` |  | 320 | 320 |
| `cards.mana_delay` | yes | 0 | 0 |
| `cards.taps_for_mana` |  | 0 | 320 |
| `cards.vigilance` |  | 0 | 0 |
| `cards.enters_tapped` |  | 0 | 0 |
| `cards.entry`: needs_land_type as untapped |  | 1 | 1 |
| `cards.entry`: needs_legendary_creature as untapped |  | 8 | 10 |
| `cards.entry`: tapped as untapped |  | 106 | 108 |
| `cards.land_types` |  | 57 | 57 |
| `cards.library_land` |  | 132 | 132 |
| `cards.library_basic` |  | 132 | 132 |
| `cards.library_types` |  | 73 | 73 |
| `cards.search` |  | 132 | 141 |
| `cards.search.to_battlefield` |  | 71 | 71 |
| `cards.search.to_hand` |  | 73 | 73 |
| `cards.search.basic_only` |  | 4 | 4 |
| `cards.search.types` |  | 0 | 0 |
| `cards.search.enters_tapped` |  | 71 | 71 |
| `cards.draws` |  | 95 | 103 |
| `cards.impact` |  | 320 | 320 |
| `cards.combat` |  | 320 | 320 |
| `cards.tap_used` | yes | 0 | 0 |
| `cards.reserved` |  | 0 | 44 |
| `cards.mulligan_keep` |  | 3 | 3 |
| `cards.line_member` |  | 55 | 143 |
| `cards.early` |  | 83 | 97 |
| `reducers.generic` |  | 58 | 81 |
| `reducers.matches` |  | 55 | 77 |
| `reducers.matches_every_type`: as matches |  | 3 | 4 |
| `convoke` |  | 3 | 38 |
| `every_type_cards` |  | 3 | 4 |
| `assembly_lines.slots`: each line's first left out |  | 10 | 10 |

- No game shows `cards.vigilance`, `cards.enters_tapped`, `cards.search.types`: parity on these games would not see the port read them wrongly. They need built cases in step 1.
- `cards.cost.U`, `cards.cost.B`, `cards.cost.R`, `cards.cost.G`, `cards.cost.C`, `cards.mana_delay`, `cards.tap_used` say nothing in this deck: a wrong reading of them is not seen before a deck that has them, or a built case.
- `decklist` is the deal itself, and a card's `name` is read by no game: neither is in the table.

### The outcomes of the conditions

Raw: `goldfish_reach_anvil-chorus_run3`, `goldfish_reach_zada-hedron-grinder_run2` and `goldfish_reach_broodfire-hatchery_run2`, each `.json` (every site with its counts) and `.txt` (its command, and each site read that did not give every outcome); `bench/goldfish_reach.py`, the export's games, n = 1: 16:12 to 16:15 UTC, load 58 to 49; 16:15 to 16:19 UTC, load 49 to 23; 16:19 to 16:22 UTC, load 23 to 27. The counting copy of the exporter gave the exporter's own records, questions and counts of work for each deck.

| Deck | Sites | In reach of a game | Read | Every outcome seen | One or more not seen |
|---|---|---|---|---|---|
| anvil-chorus | in a line | 996 | 323 | 130 | 193 |
| anvil-chorus | statements | 679 | 260 | 78 | 182 |
| zada-hedron-grinder | in a line | 996 | 341 | 141 | 200 |
| zada-hedron-grinder | statements | 679 | 302 | 93 | 209 |
| broodfire-hatchery | in a line | 996 | 449 | 255 | 194 |
| broodfire-hatchery | statements | 679 | 366 | 160 | 206 |

- What is a site: in a line, each operand of an `and` or `or`, the condition of each `A if CONDITION else B` and each `if` of a comprehension; statements, each `if`, `while` and `for`.
- What a loop's outcomes are: "empty" (no item), "exhausted" (gone through, one item or more) and, only where a `break`, a `return` or a generator's `yield` can leave it, "left". A `while` has its condition's true and false. Not seen: a `while` left by `break`, how many items a comprehension went through, exceptions.
- Anvil-chorus's 323 sites in a line against the plan's "240 to 309": the plan counts expressions on executed lines, a whole `and` or `or` as one: 240 for anvil-chorus (139 `and`/`or`, 53 conditional expressions, 48 comprehensions with an `if`), 255 for zada-hedron-grinder, 309 for broodfire-hatchery (counted from `coverage_lines_{deck}_10000.json`). Here each operand of an `and` or `or` is a site, so one expression gives two or more (231 operands, 52 conditions of conditional expressions and 40 filters are read), and a site counts as read only when it is itself read, not its line.
- Run 1 for anvil-chorus (`goldfish_reach_anvil-chorus_run1`, 14:34 to 14:35 UTC, load 18 to 29) counted a loop only as empty or not (statements: 78 with both outcomes, 182 with one); its counts in a line are run 3's. The instrument of run 1 stopped on the other two decks: it made the exporter's enums anew, and a table of the exporter is keyed by the first ones. Between them an instrument that lost some counts of loops left at a `yield` was run on anvil-chorus (run 2) and zada-hedron-grinder (run 1); its raw output was deleted, since its counts were wrong. broodfire-hatchery has no run 1: the queue was stopped at zada-hedron-grinder's fault before it began, and its file is numbered 2 to go with zada-hedron-grinder's.

What each site with an outcome not seen is, a refused table value, impossible, or in need of a built case, is not said here: that is step 1's, against its own code.

### Existing whole-game tests

Raw: `goldfish_test_inventory_run4.json` (each test by name, its group and why, whether it deals its own hand, what else it replaces) and `.txt`; `bench/goldfish_test_inventory.py`: `tests/test_export_simulation_results_helpers.py` and `tests/test_combo_assembly.py` run with every game watched, n = 1, 18:11 to 18:14 UTC, load 26 to 30, on the code of the fourth pass (run 3, 17:20 to 17:22 UTC, load 6 to 7, has the same tests, groups and reasons; run 2, 15:55 to 15:56 UTC, load 33 to 36, looked at the reducers of the deck's cards alone and had 45 tests and 915 games in "later", 129 and 11,796 in "never": two tests of `CommanderBeforeDearerSourceTests`, 32 games each, carry verdant-tide reducer entries (affinity, and one of another shape) for cards that they do not deal, which the encoder refuses since this pass; the other groups are the same). 816 tests ran and passed; 430 of them play a whole game, 19,092 games together. This replaces the investigation's count by reading (357 and 2).

| Group | Tests | Games | What it means |
|---|---|---|---|
| now | 9 | 10 | Each game's hand and library are the test's own, and anvil-chorus's tables hold the rest |
| later | 43 | 851 | The same, but it needs what zada-hedron-grinder or broodfire-hatchery has: a combo line, combat modifiers, haste sources and the hatch, ... |
| schema | 0 | 0 | The same, but the encoder refuses it for another reason |
| unpinned | 10 | 4,836 | A game's hand and library come off Python's generator, not from the test: nothing of the test's to replay |
| never | 131 | 11,860 | Needs what none of the three decks has, and the encoder refuses: one-shot mana, a cost with {X}, the life-gain engine, ... |
| spies | 237 | 1,535 | Replaces a function that a game reaches, other than the deal: `resolve_cast_effects`, `choose_land_to_play`, `spend_mana`, ... |

- 35 tests (22 of "spies", 12 of "later", 1 of "never") deal a hand and a library that together are not the decklist they pass. A replay gives the dealt cards as the decklist, beside the test's own context: the rule and its reason are at `Dealt` in `adapter/goldfish_wire.py`, and `test_a_deal_of_other_cards_is_replayed_with_them_as_the_decklist` shows it on the three decks.
- One test of "never" sets up a value that no deck has, under a kind that broodfire-hatchery has: `CombatModifierGoldfishTests::test_combat_celebrant_exerts_every_other_turn_and_sits_out` (`exertCombatNames`). Its input is for a refusal test when combat modifiers are ported.
- 3 tests replace only functions that no game reaches, and are grouped by the rest ("never", all): `ExportManaCountsWiringTests::test_a_coloured_export_hands_each_turn_its_own_games`, `ExportManaCountsWiringTests::test_export_titan_hands_each_turn_its_own_games`, `TitanAncientTombExportTests::test_the_export_reads_ancient_tomb_as_two_mana_and_plays_it_first`.
- "now" does not say that the test asserts on the record alone: whether it reads something beside it is not seen, and is read test by test when they are replayed.
- Run 1 (`goldfish_test_inventory_run1`) did not look at who deals: it called 16 tests "now", 7 of which deal nothing, and 49 "later", 3 of which deal nothing and one is the refusal above; and it called spies the 3 tests above.

### Violating cases

Raw: `mutations_goldfish_step0_run7.txt`, 18:29 to 19:35 UTC, load 35 to 6: 149 one-line edits of the adapter and bench files as the fourth pass left them, each made alone in a copy and run against that pass's tests, with its first failing assertion and a short traceback: **all 149 fail a test**, 137 at an assertion and 12 by an error that the edit lets through to a later line or to the deck itself.

The fifth pass ran only the checks that it added or changed, `mutations_goldfish_step0_run8.txt`, 19:56 to 19:58 UTC, load 32 to 26: 25 edits, **all 25 fail a test**, 22 at an assertion and 3 by another error (a refusal of tables at the bound itself, the stand-in's own exit on another version, an IndexError on tables that are not held). Seven are of a text or a check of the walker, the dispatch or the path to it, 12 of the sums and of `canonical` alone, two of `goldfish_fields.py`, one of the test's own path check, three of `sendable`'s parts. Run 7 stands for the rest, whose code did not change.

What stops those of run 7 first:

| File | Test | Its first failure | Edits |
|---|---|---|---|
| `test_goldfish_bench.py` | `test_a_counting_copy_that_plays_other_games_is_refused` | nothing was refused | 1 |
| `test_goldfish_bench.py` | `test_an_inventory_of_failing_tests_is_no_inventory` | values differ | 1 |
| `test_goldfish_bench.py` | `test_each_outcome_of_a_hand_worked_function_is_counted` | values differ | 7 |
| `test_goldfish_bench.py` | `test_python_is_timed_on_both_sides_in_turn` | values differ | 2 |
| `test_goldfish_bench.py` | `test_samples_that_disagree_stop_the_timing` | nothing was refused | 1 |
| `test_goldfish_bench.py` | `test_the_fields_that_a_decks_games_show` | values differ | 3 |
| `test_goldfish_bench.py` | `test_the_inventory_puts_each_test_in_its_group` | values differ | 4 |
| `test_goldfish_bench.py` | `test_the_reach_of_a_decks_games` | values differ | 1 |
| `test_goldfish_bench.py` | `test_what_of_a_context_is_beyond_the_schema` | values differ | 1 |
| `test_goldfish_reference.py` | `test_a_paid_mulligan_puts_the_dearest_spell_that_no_line_needs_on_the_bottom` | values differ | 1 |
| `test_goldfish_reference.py` | `test_a_record_that_the_wire_would_change_is_refused` | nothing was refused | 3 |
| `test_goldfish_reference.py` | `test_a_source_that_left_does_not_give_its_number_to_a_later_one` | values differ | 1 |
| `test_goldfish_reference.py` | `test_an_order_too_few_and_one_too_many_are_refused` | nothing was refused | 1 |
| `test_goldfish_reference.py` | `test_sections_are_of_the_exports_chunks_alone` | nothing was refused | 1 |
| `test_goldfish_reference.py` | `test_the_counters_are_the_calls_the_interpreter_sees` | values differ | 2 |
| `test_goldfish_reference.py` | `test_the_digest_is_crc_32` | values differ | 1 |
| `test_goldfish_reference.py` | `test_the_exports_games_recorded_replayed_and_merged_to_the_published_figures` | values differ | 6 |
| `test_goldfish_reference.py` | `test_the_exports_games_recorded_replayed_and_merged_to_the_published_figures` | stopped by another error | 1 |
| `test_goldfish_reference.py` | `test_the_lines_of_a_hand_worked_trace` | values differ | 2 |
| `test_goldfish_reference.py` | `test_the_trace_does_not_depend_on_the_hash_seed` | values differ | 1 |
| `test_goldfish_schema.py` | `test_every_declared_path_refuses_every_wrong_value` | values differ | 39 |
| `test_goldfish_schema.py` | the file does not load: the deck itself is refused | stopped by another error | 1 |
| `test_goldfish_tables.py` | `test_a_key_that_the_tables_do_not_hold_cannot_be_read` | nothing was refused | 3 |
| `test_goldfish_tables.py` | `test_a_module_table_that_the_port_does_not_hold_is_refused` | nothing was refused | 1 |
| `test_goldfish_tables.py` | `test_a_value_that_the_tables_do_not_hold_cannot_be_used` | nothing was refused | 1 |
| `test_goldfish_tables.py` | `test_cards_read_by_hand` | stopped by another error | 2 |
| `test_goldfish_tables.py` | `test_cards_read_by_hand` | values differ | 2 |
| `test_goldfish_tables.py` | `test_refused` | nothing was refused | 11 |
| `test_goldfish_tables.py` | `test_refused` | stopped by another error | 1 |
| `test_goldfish_tables.py` | `test_refused` | values differ | 1 |
| `test_goldfish_tables.py` | `test_the_defaults_that_the_module_gave_at_import_are_known` | nothing was refused | 1 |
| `test_goldfish_tables.py` | `test_the_schema_names_every_module_value_a_game_can_read` | values differ | 1 |
| `test_goldfish_tables.py` | `test_the_tables_alone_give_the_same_games` | values differ | 3 |
| `test_goldfish_tables.py` | `test_the_types_of_a_card_that_the_tables_do_not_hold_cannot_be_asked_for` | nothing was refused | 1 |
| `test_goldfish_tables.py` | `test_what_each_reducer_matches` | values differ | 1 |
| `test_goldfish_wire.py` | `test_a_deck_with_no_first_seven` | nothing was refused | 1 |
| `test_goldfish_wire.py` | `test_a_refusal_and_lines_that_are_no_timers` | stopped by another error | 2 |
| `test_goldfish_wire.py` | `test_a_trace_that_there_is_not` | nothing was refused | 1 |
| `test_goldfish_wire.py` | `test_an_answer_of_another_shape_is_refused` | nothing was refused | 1 |
| `test_goldfish_wire.py` | `test_an_answer_that_no_game_gives_is_refused` | nothing was refused | 5 |
| `test_goldfish_wire.py` | `test_an_answer_that_no_game_gives_is_refused` | refused, in other words | 2 |
| `test_goldfish_wire.py` | `test_deals_that_the_decklist_cannot_give` | refused, in other words | 4 |
| `test_goldfish_wire.py` | `test_deals_that_the_decklist_cannot_give` | nothing was refused | 2 |
| `test_goldfish_wire.py` | `test_tables_built_by_hand_that_a_set_up_gives` | stopped by another error | 1 |
| `test_goldfish_wire.py` | `test_tables_follow_the_schema_of_the_set_up` | nothing was refused | 1 |
| `test_goldfish_wire.py` | `test_tables_that_no_set_up_gives` | refused, in other words | 7 |
| `test_goldfish_wire.py` | `test_tables_that_no_set_up_gives` | values differ | 4 |
| `test_goldfish_wire.py` | `test_tables_that_no_set_up_gives` | nothing was refused | 4 |
| `test_goldfish_wire.py` | `test_tables_that_no_set_up_gives` | stopped by another error | 3 |
| `test_goldfish_wire.py` | the file does not load: the deck itself is refused | stopped by another error | 1 |

Run 7 supersedes these, all made on earlier states of the tests or of the code, whose checks of the tables and the wire the walker has replaced:

| Raw | When | Edits | Tests failed | Tests passed |
|---|---|---|---|---|
| `mutations_goldfish_step0_run1.txt` | first pass, 14:14 to 14:24 UTC, load 12 to 47 | 45 | 44 | 1: a source's record not held by the recorder; a test was added |
| raw output not kept | first pass, after run 1: the inventory's two edits again, since that file was changed after it | 2 | 2 | 0 |
| `mutations_goldfish_step0_run2.txt` | 15:32 to 15:51 UTC, load 4 to 32 | 94 | 92 | 2: a pip left as it is by `goldfish_fields.py`, for which its test now names the constant fields; a method of `NotHeld` that another stood in for, removed |
| `mutations_goldfish_step0_run3.txt` | 15:51 to 15:53 UTC, load 32 to 35 | 3 | 3 | 0 |
| `mutations_goldfish_step0_run4.txt` | 16:45 to 16:46 UTC, load 27 to 18 | 9 | 9 | 0 |
| `mutations_goldfish_step0_run5.txt` | 17:24 to 17:45 UTC, load 13 to 7 | 123 | 123: 115 at an assertion, 7 by an error that the edit lets through to a later line or to the deck itself, 1 as said beside | 0; one of them ("a float for a number") only by a TypeError that the edit itself made, which shows nothing |
| `mutations_goldfish_step0_run6.txt` | 17:47 to 17:47 UTC, load 17 to 19 | 1: that one, put right | 1: 1.0 let through fails the schema test | 0 |
| raw output not kept | fourth pass, a trial of 36 of run 7's edits before the last runs | 36 | 36 | 0 |
| raw output not kept | third pass, a trial of 78 of run 5's edits before the tests were final | 78 | 73 | 5: two were run against a file that does not test them; for a profile of another name, a tuple of another length and a reducer of another kind in the inventory a test was changed or added |

Paths of the machine were cut from runs 5 and 6 after the runs, as from the reference's run 3; the later files were written with them cut.

Beside these: the refusals of the set-up against the first pass's encoder (`goldfish_schema_before_run1.txt`: 53 of 128 cases failed) and the wrong values against round 1's encoder and decoder and, with the faults of tables, against round 2's and round 3's (`goldfish_schema_before_run2.txt` to `_run4.txt`, above), and `test_the_tables_alone_give_the_same_games`, which named four keys that games read and the schema's first draft called unread or did not have: `isBasic`, `creatureDevotion`, `xPaid` and `givesUp` (raw output not kept).

### The tests as handed over

Raw: `goldfish_tests_run3.txt`, all goldfish tests at 320 games a deck, with what they print, n = 1: 269 passed in 93.76 s, 19:54 to 19:56 UTC, load 30 to 32. Run 2 (`goldfish_tests_run2.txt`, 18:08 to 18:10 UTC, load 26 to 33), at the end of the fourth pass: 250 passed in 118.44 s. Run 1 (`goldfish_tests_run1.txt`, 17:48 to 17:50 UTC, load 21 to 28), at the end of the third pass: 227 passed in 102.38 s. The export's 10,000 games: `goldfish_reference_run3.txt`, above.

How the number of tests went, by file (each case of a parametrised test is one):

| | bench | reference | schema | tables | wire | All |
|---|---|---|---|---|---|---|
| Second pass | 10 | 17 | | 196 | 54 | 277 |
| Third pass | 11 | 17 | 9 | 126 | 64 | 227 |
| Fourth pass | 11 | 17 | 10 | 128 | 84 | 250 |
| Fifth pass, as handed over | 11 | 17 | 10 | 128 | 103 | 269 |

From 277 to 227, 81 cases of the tables went and 31 came. A case of the schema test is a whole tree of paths (three cases, 6,903 wrong values now), which is why fewer cases check more. The 81 (`goldfish_dropped_cases_run1.txt` lists each case of the second line with its refusal by the code as it is now, and the declared path at which the schema test tries it):

| Gone from `test_goldfish_tables.py` | Cases | What covers them |
|---|---|---|
| `test_no_carried_key_takes_a_value_of_any_type`: a complex number under each key that is carried | 48 | the schema test gives one to every declared path, those 48 among them |
| `test_refused`: a wrong type or container under one key (a name, a set of words, colours, land types, lines, slots, members, reducers, ...) | 32 | the schema test, at the path of each; all 32 are refused by the code as it is now |
| `test_every_key_of_the_schema_has_one_rule` | 1 | `held` raises a TypeError on a kind that is none (`test_a_hint_with_no_kind_is_no_schema`), and the schema test fails on a declared path that it did not try |

The two exact values that the third pass did not try, 1 for `tapUsed` and 0 for a slot's `isCommander` (it tried True, 1.0 and others there), are cases of `test_refused` again, and the schema test now gives 0 and 1 to every flag. The 31 that came: 9 of the schema, 10 of tables that do not hold together, 8 of `typeWords`, 2 of `test_refused`, one of the defaults bound at import and one of the inventory's. The fourth pass took the 10 into the 28 of `test_tables_that_no_set_up_gives` and added 2 of `test_refused`, one of the path check itself and two of tables built by hand. The fifth added 8 of `test_tables_that_no_set_up_gives`, 4 of `canonical` asked alone and 7 of requests that `request_of` did not give.

### The harness applied to the branch of stage 1b

2026-12-29, step 0 applied to commit `725e1f46`, where stage 1b's change 6 had given `adapter/run.py` a thread count since step 0's base. n = 1 each. The files of step 0 are as handed over but for this one, and what changed is in `adapter/run.py`: `started` plays on one thread where it is told no number, and `binary_of` and `fault` take the table of stages as an argument, `stages`. The reference test at 10,000 games was not run again here, nor the mutations of step 0, nor its coverage.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| `test_goldfish_wire.py` before any change of `adapter/run.py`, 21:39 | 4 failed, 99 passed: `goldfish_run.played` calls `run.started` without the thread count, which change 6 had made necessary | 1.84 s | 4 before, 4 after | `goldfish_integration_before_run1.txt` |
| Mutations of the new argument, three one-line edits of `adapter/run.py`, each put back, against its test in `test_stages.py`, 21:39 | all caught, each at an assertion of the test's own | not recorded | 5 before, 5 after | `mutations_stage_table_run1.txt` |
| Quick, every test file, the mana engine's and the goldfish's, all seven binaries, 320 games a deck, 21:40 to 21:44 | 2,307 passed: stage 1b's 2,037, step 0's 269 and the new one | 261.96 s | 5 before, 8 after | `goldfish_quick_all_labels_run1.txt` |

### Coverage of the new Python

Raw: `goldfish_coverage_run4.txt`, `tests/coverage.ini`, `tests/test_goldfish_*.py` at 320 games a deck: 269 passed in 168.54 s, 19:51 to 19:54 UTC, load 33 to 30.

| File | Statements | Not run | Coverage |
|---|---|---|---|
| `adapter/goldfish_merge.py` | 25 | 0 | 100% |
| `adapter/goldfish_reference.py` | 77 | 0 | 100% |
| `adapter/goldfish_run.py` | 17 | 0 | 100% |
| `adapter/goldfish_schema.py` | 191 | 0 | 100% |
| `adapter/goldfish_tables.py` | 279 | 0 | 100% |
| `adapter/goldfish_trace.py` | 80 | 1 | 99% |
| `adapter/goldfish_wire.py` | 120 | 0 | 100% |
| `bench/goldfish_baseline.py` | 68 | 0 | 100% |
| `bench/goldfish_fields.py` | 117 | 0 | 100% |
| `bench/goldfish_reach.py` | 126 | 0 | 100% |
| `bench/goldfish_test_inventory.py` | 134 | 0 | 100% |

- Not run: in `goldfish_trace.py`, a guard for a `pay` called inside a `pay`, which the pool never does.
- The figures hold the subprocesses' data. `coverage combine` says "Combined 18 files, skipped 98, 7 files errored": it took the files of the test's process and of the scripts that the tests start (those skipped add nothing); a file that it cannot read, malformed or without its tables, it leaves where it is, and `coverage report` then tries to combine what is left and fails on it once more. Run 1 (`goldfish_coverage_run1.txt`, 16:43 to 16:45 UTC, 277 passed) shows that second message alone, "Combined 0 files, 3 files errored", because the command's own `combine` was not kept in it. Run 2 (`goldfish_coverage_run2.txt`, 17:22 to 17:24 UTC, load 7 to 14, 227 passed in 129.39 s): "Combined 15 files, skipped 90, 2 files errored", the same coverage of each file. Run 3 (`goldfish_coverage_run3.txt`, 18:06 to 18:08 UTC, load 11 to 26, 250 passed in 132.05 s): "Combined 18 files, skipped 99, 10 files errored", the same again.
- The files that cannot be read are numbered like the workers of one pool: the exporter's, which stops its workers when it is done, in the middle of a write (inferred, as the README says of the mana engine's; not traced). What only such a worker ran would be missing from the figures; nothing is, but the line above.
- The first pass, before the review: 141 passed in 65 s at 320 games a deck, raw output not kept; the files that there were 100%, but `goldfish_trace.py` and `goldfish_test_inventory.py` 99%.

### Runs of the tests whose raw output is not kept

The first pass is step 0 as first handed over, the second to the fifth its four rounds of fixes after review.

| When | What | Result |
|---|---|---|
| first pass | all goldfish tests, 320 games a deck, under coverage | 141 passed in 65 s |
| second pass | `test_goldfish_reference.py`, 1 game a deck, and 5 | 17 passed, each |
| second pass, code final | all goldfish tests, 1 game a deck | 277 passed in 56.06 s |
| second pass, comments in the tests final | all goldfish tests, 320 games a deck | 277 passed in 117.44 s |
| third pass | `tests/test_goldfish_schema.py` and `tests/test_goldfish_bench.py`, 32 games a deck, under coverage, to read what `combine` says | 19 passed in 102 s; "Combined 12 files, skipped 56", none errored |
| third pass, two tests before the final ones | all goldfish tests, 320 games a deck, load 8 at the end | 225 passed in 75.99 s |
| third pass, one test before the final ones | the coverage run above, 17:17 to 17:19 UTC, load 8; its file was deleted and the run made again once the last test was added | 226 passed in 113.38 s; 6 files errored; `goldfish_schema.py` and `goldfish_test_inventory.py` 99% (a line each, since removed and tested), the rest as above |
| fifth pass, the code but for one test's words | all goldfish tests, 20 games a deck | 1 failed, 266 passed in 114.88 s: a test had the old words for a text; it has the new ones |
| fifth pass, two tests before the final ones | the same | 267 passed in 98.55 s |
| fifth pass | a trial of 5 of the mutation run 8's edits, 19:51 UTC, load 33 to 35 | 5 fail a test |

Runs of one test file or a few tests while the code was written are not listed: they gave no figure used here.

### Python's goldfish timed

Raw: `goldfish_baseline_run1.json` (every sample, its load and the merged result's fingerprint) and `.txt`; `bench/goldfish_baseline.py`, the export's games, 10 samples a side and deck after a warm-up, sides in turn, 14:39 to 15:02 UTC, begun at a load under 25. Timed: from the context in memory to the merged result in memory, the pool's start included; imports and set-up are not. Peak memory is of whole processes; what the pool's 16 hold at once was not measured.

| Deck | Side | CPU s | Wall s | Peak of the side's process, MiB | Peak of its largest pool process, MiB | Load before a sample |
|---|---|---|---|---|---|---|
| anvil-chorus | one core | 23.81 (18.41 to 24.60) | 25.40 (18.44 to 26.68) | 70.84 (69.20 to 72.34) | - | 21.7 to 34.5 |
| anvil-chorus | 16 processes | 27.19 (23.92 to 28.23) | 3.21 (1.57 to 3.74) | 63.44 (62.84 to 65.81) | 38.00 (37.84 to 38.17) | 25.8 to 29.6 |
| zada-hedron-grinder | one core | 37.41 (33.84 to 42.59) | 41.87 (33.86 to 54.58) | 70.41 (68.28 to 71.38) | - | 10.7 to 24.6 |
| zada-hedron-grinder | 16 processes | 45.17 (43.35 to 50.61) | 3.24 (2.87 to 6.23) | 63.48 (62.73 to 67.12) | 37.05 (36.97 to 37.20) | 10.6 to 23.2 |
| broodfire-hatchery | one core | 40.86 (33.92 to 44.41) | 47.63 (34.10 to 82.86) | 70.85 (69.58 to 71.70) | - | 13.0 to 36.2 |
| broodfire-hatchery | 16 processes | 46.05 (40.67 to 48.29) | 5.75 (2.91 to 7.21) | 63.73 (62.80 to 64.66) | 38.12 (38.03 to 38.28) | 14.0 to 34.6 |

**Indicative only.** The machine was shared, and the samples fall into two regimes, which a median hides:

- anvil-chorus, one core: 22.9 to 24.6 CPU s nine times, then 18.4; 16 processes: 2.9 to 3.7 s of wall time eight times, then 1.6 twice;
- zada-hedron-grinder, 16 processes: 2.9 to 3.3 s of wall time six times, 4.8 to 6.2 four times;
- broodfire-hatchery, one core: 33.9 to 34.5 CPU s three times, 40.1 to 44.4 seven times, with a wall time of 34.1 to 82.9 s; 16 processes: 2.9 and 3.0 s of wall time twice, 4.4 to 7.2 eight times.

The load of 25 was a condition for the start alone: the run began at 23.8 and samples started at up to 36.2. No ratio is to be taken from this table: step 1's comes only from pairs of Python and Blood run in turn, with each sample's load.

## Step 1, milestone A: anvil-chorus's whole game in Blood

2026-12-29, base `6bc140d2`, working tree, Blood 0.0.26. The binary `anvil` of `adapter/goldfish_run.py`: `goldfish/`, built with `--lto thin`, sha1 `47ad9a261e3894286dd69d74ba09fa568141798b`, 2,400 lines of Blood. One core; no threads.

### The same games

Raw: `goldfish_blood_run1.txt` (`tests/test_goldfish_blood.py -k exports_games`), the export's 10,000 games in its 16 chunks and seeds, n = 1, 21:00 to 21:01 UTC, load 32 to 25: passed. Python played each seeded chunk; the binary played the libraries that its shuffles gave, no fewer and no more (a game that asks for another or leaves one over is refused).

| | Compared | Result |
|---|---|---|
| Parity | every figure of every turn, the assembly lines and the libraries taken, game by game | 10,000 of 10,000 equal |
| Fidelity | the count and the CRC-32 of the payment questions, and the calls of `match`, `refresh_pool`, `combo_line_costs` and `assembly_tutor_cost`, game by game | 10,000 of 10,000 equal |
| Published figures | the binary's games through `goldfish_merge.sections` against the committed `goldfish` and `comboAssembly` sections, as JSON text | equal |
| Without the trace | the same games | 10,000 of 10,000 equal |

- The binary's games in play order have the sha256 `5792c86fd585721a6ee3ef70b099fb9511d464b38821a4b3bb5a89905ef534ab` (each as its answer's JSON, with its digest).
- Work, all games: 585,359 questions, 868,203 searches, 780,964 pool readings, 296,687 checks of an assembly line: the figures a game of step 0's table.

### Other decks

What anvil-chorus's games do not show is held by other tables, each played by Python (`goldfish_fields.playing_from`) and by the binary:

| Decks | Games each | Compared | Result |
|---|---|---|---|
| The tables without one field at a time (`goldfish_fields.variants`, 53 cases) | 20 | records, digests, counts | all equal, in the test |
| 40 decks with values drawn at random (`tests/goldfish_decks.py`) | 10 | the same, and every question's text | all equal, in the test |
| 260 more (`goldfish_random_decks_run1.txt`, seeds 40 to 299) | 10 | the same | all equal |
| 4 games worked out by hand | 1 | the same, and the payment questions against literals | all equal, in the test |

The four are of what no deck above showed, each found by an edit of the source that no test failed on: a payment that asks again without its hold, a commander who completes a line as she is cast, two copies of a reducer, and two payments with as much combat.

### Violating cases

Raw: `mutations_goldfish_step1_run1.txt`, 21:06 to 21:14 UTC, load 23 to 25: 117 one-line edits of the Blood source, each built and run against `test_goldfish_blood.py` at 320 games. **115 fail a test**, 105 of them at a test's assertion, 9 where the adapter refuses the answer or the binary refuses a good request, and 1 by an IndexError in the test before its assertion, which now stands first (`mutations_goldfish_step1_run2.txt`: that edit again, at the assertion). Two survive, and change nothing that the tables of this deck can show:

- the attackers' mana taken out of the pool after combat: they are tapped by then, so the reading that follows leaves it out too;
- the rank of an attacker's mana after combat: what is asked then costs nothing. Both matter once a deck pays after combat (step 2).

Each test of the file fails on one of them, `test_a_binary_that_is_not_the_one_recorded` on a `binary_of` without its checks. Two earlier runs of the first 110 edits, before the last tests were written (raw output not kept): the first was stopped after 77, 23 of them surviving; of the second 100 failed and 10 survived. The decks drawn at random came of the first, their creatures that make mana and the four games by hand of the second.

### The first timing

The export's 10,000 games, five pairs in turn after a warm-up. **Indicative only**, no benchmark (milestone B's). Raw: `goldfish_first_timing_run2.txt`, 21:19 to 21:21 UTC, load before a sample 6.3 to 8.4; and `goldfish_first_timing_run1.txt`, 21:01 to 21:06 UTC, load 15.8 to 30.8, in which one pair's wall times are of a stalled machine. Median (least to most):

| | Run 2, the quieter | Run 1 |
|---|---|---|
| Python, one core: CPU s of the games and the merge | 19.75 (18.93 to 22.17) | 29.15 (27.81 to 33.99) |
| Blood, the recorded libraries: CPU ms of the whole process, the reading of the request (4.6 MB of libraries) and the writing of the answer in it | 163.02 (154.25 to 171.52) | 177.77 (165.16 to 191.92) |
| the same: wall ms of the games alone | 112.48 (105.78 to 120.78) | 131.32 (118.26 to 874.88) |
| Blood, its own shuffles: CPU ms of the whole process | 117.24 (112.62 to 127.11) | 133.85 (118.78 to 147.76) |
| Python's CPU over Blood's, by pair, recorded libraries | 123x (115x to 136x) | 165x (156x to 187x) |
| Python's CPU over Blood's, by pair, its own shuffles | 169x (155x to 189x) | 218x (208x to 246x) |

Python's side leaves out its imports and set-up; Blood's holds all of its process. With its own shuffles Blood plays other games than Python, as many. Under load Python's CPU time grew by about half and Blood's by a tenth: the larger ratios of run 1 are the machine's (inferred: not traced).

### The tests as handed over

Raw: `goldfish_tests_run4.txt`, all goldfish tests at 320 games a deck: 468 passed in 109.32 s, 21:14 to 21:16 UTC, load 15; 199 of them are `test_goldfish_blood.py`'s. Coverage (`goldfish_coverage_run5.txt`, 21:16 to 21:18 UTC, load 15 to 6, 468 passed in 155.57 s): 100% of each goldfish file of `adapter/` and `bench/`, `goldfish_trace.py` 99%, as in step 0. The Blood source has no coverage tool.

A run of `test_goldfish_blood.py` at 320 games in the review, on the binary above: 199 passed in 14.69 s, load 6, 21:23 UTC, n = 1 (raw output not kept).

## Step 1, milestone B: the rest of the plan's checks, the benchmark and the profile

2026-12-29, base `6bc140d2`, working tree, Blood 0.0.26. The binary `anvil` is now sha1 `1d0b5e7179ee433624cd17b52585e06c1547b230`, `--lto thin`. What changed in the source since milestone A: permanents' ids are given and read in one place (`ids.blood`, `board.blood`), and what the pool and the trace keep of a permanent is a table by id. No figure moved: the 10,000 games have milestone A's sha256.

### The plan's list

| | Check | Result | Raw |
|---|---|---|---|
| 1 | Parity: the export's 10,000 games | 10,000 of 10,000 records equal; sha256 `5792c86f...ef534ab`, milestone A's | `goldfish_blood_run2.txt` |
| 1 | Parity: 100,000 further games, 160 chunks of 625 off the seeds 14599027 to 14599186, the ones after the export's | 100,000 of 100,000 equal | `goldfish_parity_run1` |
| 2 | Fidelity: questions (count and CRC-32) and four counts of work, game by game | equal in all 110,000 | the same two |
| 3 | The published `goldfish` and `comboAssembly` sections | equal, as JSON text | `goldfish_blood_run2.txt` |
| 4 | Reach: each outcome of Python's conditions reached, refused or impossible | below | `goldfish_reach_tests_run1`, `goldfish_reach_left_run1.txt` |
| 5 | The binary's own shuffles | below | `goldfish_blood_run2.txt` |
| 6 | The exporter's own whole-game tests on the binary's games | 16 of 16 tests, 330 games | `goldfish_tests_run5.txt` |
| 7 | Refusals: 95 requests with one fault each, controls at the bounds, the first faulty chunk named after the good one before it is played | all pass | `goldfish_tests_run5.txt` |
| 8 | Fields that do not vary | `comboLethal` alone; below | `goldfish_parity_run1` |
| 9 | An edit for each order-sensitive place | below | `mutations_goldfish_step1_run3.txt` |

### Reach

`bench/goldfish_reach.py --tests` counts the outcomes of Python's conditions over the games that `test_goldfish_blood.py` and `test_goldfish_replayed.py` have it play (4,825 games, 300 decks drawn at random among them, 21:45 to 21:53 UTC), each of which the binary plays too. Put together with the 10,000 games of `goldfish_reach_anvil-chorus_run3`:

| Of Python's 1,675 conditions that a game could reach | |
|---|---|
| read | 599 |
| with every outcome seen | 293 |
| of them, thanks to the tests' games | 74 |
| read, with an outcome missing | 306 |
| never read | 1,076: each stands behind one of the 306, or in a function that only such a branch calls |

The 306 by name, each with its reason, are in `goldfish_reach_left_run1.txt`:

| Why the outcome is missing | Conditions |
|---|---|
| The encoder refuses the card's or the land's value that it needs (one-shot mana, a fetch land, imprint, an entry cost, ...) | 125 |
| The encoder refuses the engine, combo line, held activation or combat modifier | 122 |
| The encoder refuses the kind of reducer | 25 |
| The encoder refuses a line that a tutor or the commander fills | 3 |
| A hold costs nothing here (below) | 9 |
| The tables answer it: which cards a reducer takes from | 4 |
| Nothing is paid after combat | 1 |
| Impossible, by a guard above or a written value, named beside each | 17 |

**Corrected later** ("Reach, two groups corrected", under "Step 1, after its first review"): four of these an accepted deck does reach, and a case has since, and nine stand under a wrong reason. The reasons are written by hand from the source; the instrument shows only that the outcome was not seen.

### Not ported, by name

| | In Python | Why no figure shows it | What brings it |
|---|---|---|---|
| The search for another payment, one that leaves the holds payable | `GoldfishManaPool.pay` from its second check on, and `_payments` | A hold is a line whose pieces are all there, and costs nothing, so the first payment keeps it: `_keeps` (exporter 5104) was true in all of the 92,019 payments of the export's games and the 57,396 of the tests' | zada-hedron-grinder's lines |
| The check of each hold on the pool that a payment leaves | `_keeps` | Its answer is always yes, and neither the trace nor the counts of work see it: it is asked inside a payment, and a cost of nothing is answered before any search | the same |

The encoder takes tables with empty `comboLines` and `fetches` and no engine alone, the wire has no field for a hold's cost, and the binary refuses a key it does not know: a deck that needs either is refused, not played wrongly. Every other feature of Python's goldfish that is not ported is refused by the encoder by name (`goldfish_tables.py`), above by kind. That is of features; the work that is not repeated is another list ("What the port does not repeat, by policy", below).

### The binary's own shuffles

Python's shuffles cannot be asked of the binary, so its games differ and only their distribution can be held:

- Each game to what a game of these tables can be (`goldfish_wire.game_fault`), as every answer of records is.
- 10,000 games off the export's seeds: the mean of each of 133 figures (every field by turn, the line by turn, the shuffles) within five standard errors of Python's 10,000. A top card that is never moved fails it.
- A deck of one land, put first, in the middle and last in the decklist, 5,000 games each: on turn t the land is out in (7 + t)/99 of the games, worked out by hand, within five standard errors. A first card that never moves fails this one and passed the one above.
- The seed alone decides a chunk.

### The exporter's own tests

`tests/test_goldfish_replayed.py` runs 16 of them unchanged, on the record that the binary gives for the hand and library that each game was dealt, which is seen to equal Python's with its questions: the nine that deal their own game (10 games) and the seven whose hands Python's generator gives (320). Which of them judge the binary by their own literals: "Step 1, after its first review". The other 414 of the 430 (`goldfish_test_inventory_run5`): 237 replace a function inside the game (`resolve_cast_effects`, `choose_land_to_play`, `spend_mana` and others), 131 set up what the encoder refuses and no deck of this stage has, 43 what zada-hedron-grinder or broodfire-hatchery has (850 of their 851 games refused), and 3 more take Python's deals of refused tables. Of the 237, 17 have no refused game: they hand in a function of Python's to look at, or change, a cast, which a binary cannot call.

### Fields that do not vary

Over the 100,000 further games: every field of a turn is not zero in 45,791 games or more, but `comboLethal`, which is 0 in all: the deck has no combo line. It is left to zada-hedron-grinder. The assembly line is assembled in 364 games.

### Violating cases

131 one-line edits of the Blood source, each built and run at 320 games (`mutations_goldfish_step1_run3.txt`, 21:55 to 22:05 UTC, load 15 to 30): **126 fail a test**, 116 of them at a test's assertion and 10 where the binary refuses a good request, stops, or gives an answer that the adapter refuses. They are the 117 of milestone A again, the five sorts made unstable, the ids and the board's reading, and the shuffle. Five survive and change nothing that this deck's tables can show:

| Edit | Why nothing shows it |
|---|---|
| the attackers' mana left in the pool after combat; the rank of an attacker's mana after combat | nothing is paid after combat in this deck (step 2 runs them again) |
| a source's count of mana not cleared as the board is read | a card makes the same number of mana at every reading (step 2 again) |
| `best.sort_by` made unstable, the order of convoke's ways | no two keys are equal |
| ids that go on from game to game | an id is only compared within a game. It does cost: the tables by permanent grow with the ids and are filled again each game (corrected after the review; now it stops the binary) |

The order-sensitive places that this deck cannot reach are in the list above, refused: the order of the colours' letters (exporter 5225 to 5228), one-colour groups and `manaOneColour`.

- The source check (`test_a_number_becomes_an_id_in_one_place`) fails on each of five lines added to `casts.blood` (`mutations_goldfish_step1_run5.txt`).
- `test_goldfish_replayed.py` alone fails on 6 of the 9 edits put to it (`mutations_goldfish_step1_run4.txt`), each of its 16 on one. That is its own comparison with Python's record, which stood before the exporter's test: it does not show that the exporter's literals judge the binary (corrected after the review).

### Where the binary's time goes

Raw: `goldfish_profile_run1.txt`, 23:56 to 23:57 UTC, load 29 to 36: macOS `sample` at 1 ms on 8 fresh processes of 100,000 games, own shuffles, the listed source and flags with `--symbols`. 13,245 samples; 1.36 CPU s a process, 13.6 us a game. The samples and scripts of this run were not kept; run 2, on the next binary, keeps both. Median share of a process's samples (least to most):

| Part | Share | Python's, step 0's investigation |
|---|---|---|
| The search for a payment | 34% (28% to 37%) | 36.5% |
| The board read for mana | 17% (13% to 26%) | 25.7% |
| Reductions and convoke's ways | 10% (two rows: 8.6% and 1.3%) | 11.6% |
| The assembly line | 3% (2% to 6%) | 4.6% |
| A land searched for | 3% (2% to 7%) | (3.6% with the land drop) |
| The shuffle | 3% (2% to 4%) | 0.8% with the mulligan |
| The order of the casts | 1% (0% to 1%) | 0.4% |
| The rest of a game: gathering the casts, combat, the record, the turn | 22% (20% to 25%) | |
| The answer written | 5% (2% to 11%) | |
| Start, stdin, stdout, exit | 2% (1% to 3%) | |

- The shape is Python's: half of it is payments and the readings before them. A change that saves work there (step 5's) has the most to win; no other single part is above a tenth.
- A function that the compiler put into its caller counts as the caller. The same source without `--lto thin`, where fewer are, gives the same order (34%, 18%); its rows are in the raw file.

### Allocations a game

Raw: `goldfish_allocations_run1.txt`, the export's 10,000 games on their own shuffles. The counted binary's answer is the listed one's, byte for byte. In the 16 chunks, their first game left out:

- 15,648 allocations in 9,984 games: **1.57 a game**, 1.3 kB a game, all in 14% of the games. The first game of a chunk makes 37 on average (26 to 57).
- They are the records' lists as they grow and convoke's ways (`casts.blood`: `tap_ways`, `covers_of`, `way_of`), which are new lists at each spell that convoke can pay.
- Of the 20.3 MiB that a run takes in all, 10.5 are the records and 8 the answer's text.

### The benchmark

Raw: `goldfish_compare_run2` (`bench/goldfish_compare.py`; `.json` holds every sample), 23:05 to 23:32 UTC. The export's 10,000 games in 16 chunks; four sides in turn, which goes first alternating; a warm-up round left out, then n = 10 a side and layout. Before the timing each side played the games once: the patched exporter (`goldfish-speedups.patch`, exporter sha1 `b2525297...`) and the binary on recorded libraries gave the pinned exporter's record of every game, or the run would have stopped.

**The machine was busy with other work**: load 28 as the run began, 32 to 63 before a sample on one core and 59 to 80 with 16 processes. CPU times and the ratios of a round spread by a tenth through that; **wall times are of a loaded machine** and spread by two to three times.

"Shuffled" is the binary on its own shuffles, as an export would use it; "recorded" the binary on Python's libraries, 4.6 MB of request, the same games as Python. Median (least to most); the ratio is pinned Python over the side, round by round.

One core:

| | Python, pinned | Python, patched | Blood, shuffled | Blood, recorded |
|---|---|---|---|---|
| Engine alone, CPU s | 26.77 (24.96 to 27.78) | 17.49 (16.02 to 17.93) | 0.141 (0.134 to 0.152) | 0.173 (0.161 to 0.189) |
| pinned over it | | 1.54x (1.45x to 1.62x) | **186x (177x to 201x)** | 155x (137x to 161x) |
| Engine alone, wall s | 54.79 (30.53 to 79.37) | 31.89 (20.06 to 46.27) | 0.153 (0.139 to 0.391) | 0.193 (0.166 to 0.332) |
| pinned over it | | 1.73x (1.17x to 2.44x) | 351x (150x to 522x) | 265x (156x to 428x) |
| End to end, CPU s | 26.77 (24.96 to 27.78) | 17.50 (16.02 to 17.93) | 0.946 (0.903 to 0.997) | 2.374 (2.278 to 2.476) |
| pinned over it | | 1.54x (1.45x to 1.62x) | **28x (26x to 30x)** | 11x (11x to 12x) |
| End to end, wall s | 54.80 (30.53 to 79.37) | 31.89 (20.07 to 46.27) | 1.518 (1.009 to 2.858) | 3.266 (2.663 to 6.766) |
| pinned over it | | 1.73x (1.17x to 2.44x) | 38x (18x to 57x) | 13x (10x to 23x) |
| Peak memory of what plays, MiB | 58.5 (57.7 to 58.7) | 58.3 (57.8 to 58.7) | 10.0 (9.8 to 10.3) | 37.5 (37.0 to 37.8) |
| pinned over it | | 1.00x | 5.9x | 1.6x |
| Peak memory of the Python process that asks or merges, MiB | 72.4 (70.7 to 74.2) | 72.1 (70.9 to 74.1) | 98.5 (97.1 to 100.6) | 130.9 (128.9 to 133.8) |
| **End to end, peak memory, MiB** | **72.4**: one process, which plays and merges | 72.1 | **98.5 to 108.5** | 130.9 to 168.4 |
| against pinned, by the medians | | 1.00x | **-1.4x to -1.5x (worse)** | -1.8x to -2.3x (worse) |

16 processes, a chunk each:

| | Python, pinned | Python, patched | Blood, shuffled | Blood, recorded |
|---|---|---|---|---|
| Engine alone, CPU s, all processes | 28.58 (28.38 to 29.49) | 19.67 (19.49 to 19.88) | 0.176 (0.171 to 0.181) | 0.213 (0.211 to 0.222) |
| pinned over it | | 1.45x (1.44x to 1.48x) | **161x (157x to 173x)** | 134x (129x to 140x) |
| End to end, CPU s | 28.58 (28.39 to 29.49) | 19.68 (19.49 to 19.88) | 1.312 (1.278 to 1.341) | 2.819 (2.780 to 2.834) |
| pinned over it | | 1.45x (1.44x to 1.48x) | **22x (22x to 22x)** | 10x (10x to 11x) |
| End to end, wall s | 6.37 (5.87 to 15.02) | 4.47 (3.90 to 8.04) | 1.215 (1.123 to 2.132) | 2.750 (2.679 to 3.819) |
| pinned over it | | 1.44x (1.35x to 1.87x) | 5.3x (4.9x to 7.0x) | 2.3x (1.7x to 4.1x) |
| Peak memory of what plays, summed, an upper bound, MiB | 687.5 (684.7 to 687.9) | 681.5 (680.3 to 682.6) | 47.8 (47.4 to 48.6) | 73.4 (71.9 to 74.9) |
| pinned over it | | 1.01x | 14x | 9.4x |
| Peak memory of the Python process that asks or merges, MiB | 64.8 (63.7 to 65.2) | 65.0 (63.6 to 65.6) | 92.4 (90.5 to 93.5) | 123.4 (121.6 to 128.8) |
| **End to end, peak memory, both summed, an upper bound, MiB** | **752** | 747 | **140** | 197 |
| pinned over it, by the medians | | 1.01x | **5.4x** | 3.8x |

- **Against the patched Python**, by the medians: 124x less CPU for the engine on one core, 112x with 16 processes; 18x and 15x end to end.
- **End to end the binary is a seventh of what is left**: 0.14 of 0.95 CPU s. The rest is Python's: the tables, the request, the checks of the answer, the chunks' figures and their merge. Splitting the games over 16 processes makes that dearer (1.31 CPU s). Which layout is the shorter these runs do not say: the two were timed one after the other, under different loads.
- **On one core, end to end, Blood holds more memory than Python, not less.** Python is one process: 58.5 MiB when its last chunk ends, 72.4 once it has merged, the same process. Blood is two, which are there together: the binary (10.0) and the Python that asks it (98.5), so 98.5 at the least and 108.5 at the most. The asking process is why (`goldfish_memory_run1.txt`, n = 1): on top of the 39 MiB with which any side starts it holds the whole answer, first as text (9 MiB), then as the objects of 10,000 records (24), then as the chunks' lists (13), and the merge (15). Python's own games put their figures straight into those lists. The binary alone holds a sixth of Python (10.0 against 58.5).
- With 16 processes every summed figure is an upper bound: the peaks of the processes need not meet, and shared pages count in each. Python's were read as a process ended its last chunk, not as it ended, and a process that got no chunk was missed; run 4 reads each as it ends.
- A second run (`goldfish_compare_run3`, 23:57 to 00:28 UTC into 2026-12-30, begun at load 31, 39 to 72 before a sample on one core and 44 to 60 with 16 processes), made in the hope of a quieter machine, was no quieter on one core. The same CPU ratios: the engine 190x (179x to 211x) on one core and 165x (158x to 177x) with 16 processes, end to end 28x and 22x; the patched exporter 1.51x and 1.46x. Its wall ratios end to end: 29x (22x to 67x) on one core, 4.7x (3.0x to 5.4x) with 16 processes. Wall times of a quiet machine: run 4, below.
- Load moves the CPU ratio too, in Blood's favour: milestone A's first timing at load 6 to 8 (n = 5, the binary before change 1) has Python at 19.75 CPU s against 26.77 here, and Blood at 0.117 against 0.141: 169x. On a quiet machine expect that rather than 186x (inferred).

### The tests as handed over

All goldfish tests at 320 games a deck (`goldfish_tests_run5.txt`, 22:07 to 22:12 UTC, load 12 to 36): 503 passed in 310.94 s. Coverage: `goldfish_coverage_run7.txt` (2026-12-30, 00:34 to 00:44 UTC, load 60 to 68, 503 passed again in 607.03 s): 100% of each goldfish file of `adapter/` and `bench/`, `goldfish_trace.py` 99%, but `goldfish_parity.py`, 84%: the pool's processes were ended before they had written their counts. The script now closes its pool and waits for it, which changes no figure; its own test alone then gives 98% (`goldfish_coverage_run8.txt`, 00:46 UTC, load 72). After that edit only this test was run again. The Blood source, 2,519 lines, has no coverage tool; `blood check` and `blood lint` find nothing.

### Runs that were cut

- `goldfish_compare_run1` (`.txt` and an empty `.json`): the benchmark, begun 22:17 UTC. The process that had started it was ended from outside and this with it, after its games were admitted and before a sample was written. No figure is taken from it; run 2 is the benchmark.
- `goldfish_coverage_run6.txt`: no network for `uv` to look the coverage package up, so nothing ran (22:16 UTC). Run 7 takes the package from the cache.

## Step 1, after its first review

2026-12-30, base `6bc140d2`, working tree, Blood 0.0.26. Three reviews of milestone B, one of them a line-by-line search for bugs, found no wrong record of a game. The binary is now `anvil-2`, sha1 `87212baa3f4d4af40cdcc580175acd6edba62a95`, `--lto thin`, 2,552 lines of Blood. The figures of `anvil` above stay as they were measured.

### Work that the first binary left out

The rule of the plan is that no work is removed before step 5. `anvil` gave Python's records with less work than Python at places that no counter of the trace sees. `anvil-2` does these five again:

| | Python | `anvil` |
|---|---|---|
| The mulligan | asks of the third hand too whether it is to go back (exporter 6746) | did not ask |
| A land search | goes through the library once for each land it may find, whether the one before found any (4762) | stopped at the first that found none |
| Draws | tries each, with cards left or none (8354) | no more than the library had |
| An assembly line | asks every slot (7687), and then puts the hand and the library into two sets, for the tutors of the first open slot (7691): 30 times a game, some 90 cards each | stopped at the first open slot, made no sets |
| A pool that is read again | makes the whole of its key before it compares (7274) | stopped at the first permanent that differs |

- Nothing reads the two sets where no tutor is in the tables: `CardSet.keep` stops the compiler from leaving them out, until step 5 may.
- **It costs a third more CPU time**: 1.76 s against 1.32 for 100,000 games, and 15% more instructions (`goldfish_work_run2.txt`, three runs a binary in turn; the medians), nearly all of it the two sets. So `anvil`'s ratios above are too good by about as much for a port under the policy below.
- No test can fail on work that changes no record and that no counter counts: these five are held by reading the two sources side by side, and by the instructions above.

**What the port does not repeat, by policy**: the port is equal to Python in every decision: the records, the payment questions and their answers, the four work counters. By the owner's decision 3 it is written with typed ids and structs, not line for line, so it does not repeat Python's bookkeeping passes over its dictionaries.

**This departs from the plan's words**, "no work is removed before step 5". It rests on a reading of the owner's decision 3, put to the owner on 2026-12-30. The owner's answer, 2026-12-30: yes, the policy holds. The passes below stay left out, and run 4's figures stand as those of the port under this policy.

The passes known to be left out or made together with others are below, with their size. **The list is not claimed to be complete.** What `anvil-2` restored (the table above) stays restored. **Corrected 2026-12-30: it did not.** The binaries `zada` and `zada-2` of step 2 again stopped at the first open slot of an assembly line with no tutor, as `anvil` had; `zada-3` asks every slot, as Python does. Both make the library's set. The hand's set a second time, one of the two that `anvil-2` made, is left out since (Step 2, after its first review).

Steps a game, a step being one element of a pass, from `goldfish_lines_run1.txt`. **Corrected 2026-12-30:** that file counts the times that a line is run, which is not always the elements that a pass takes: counted at the pass itself the lands' grants are 1,279 and not 750, the mana sorted again 409 and not 320; most others are within a tenth. Those counts are in the table of "What the port does not repeat, counted" (Step 2, after its first review):

| Pass | Exporter | Steps a game |
|---|---|---|
| *Over a value that the encoder refuses unless it is empty: the tables have no field for it* | | |
| the lands' grants, asked over all permanents for each land that is read | 6966 | 750 |
| board terms, Urza's grant, "each land is", at each reading of the board | 7130, 7245, 7254 | 740 |
| the names out and the pool's sources, for improvise, at each question of what a spell can tap | 5622, 9676 | 560 |
| the pool's mana looked through for activations of one colour, at each try of a payment | 5133 to 5137 | 400 |
| the groups of the mana that a payment uses (`touched`) | 5277 | 260 |
| mana on a cast, first spells of a turn, creatures' entry triggers, at each cast | 10137, 5705, 8821 | 250 |
| mana that ends, landfall, one-shot mana, land fetches, haste, once or twice a turn | 9924, 8248, 8933, 9119, 10519, 10584 | 550 |
| *Kept, sorted or gone through in another way* | | |
| the turn's record, one pass over the permanents for each figure, and the attackers read again | 7738 to 7743, 10566, 10586, 10754 | 800, where the port makes one pass |
| the mana left after the pips sorted again, for the generic part | 5271 | 320 sorted, where the port goes twice through the order it has (`pool.blood` `Pool.match_pips`) |
| a reference to each permanent that the pool has read, so that its `id()` stays its own (`pool.records`) | 7308 | 290; the port's ids need none |
| every permanent looked at to tap those that paid | 8845 | 80, where the port taps them as it goes through the mana (`Pool.spend`) |

**What repeating them would cost is not measured. An estimate, from stand-ins: 14% more instructions, 10% more CPU time.** They are of a third binary with loops that only read a flag of each permanent (`goldfish_work_run2.txt`), not the passes themselves, which could cost more or less. It had loops for the first review's list, and none for the rows of 5133, 5277, 5271, 7308 and 8845, some 1,350 steps. The other way round, the port goes through the permanents once for each reducer where Python counts the names out once (5521), and Python sorts the hand to put one card to the bottom (0.3 times a game) where the port looks for the first.

**Not to be used for what is left out now (added 2026-12-30):** the 10% is of stand-ins, for this deck and for a shorter list than the present one, so it bounds nothing for either deck. The present list is "What the port does not repeat, counted" (Step 2, after its first review); what repeating it would cost is not measured.

### The same checks on the new binary

| | Result | Raw |
|---|---|---|
| The export's 10,000 games | records, payment digests, work counts and published figures are Python's; the games' sha256 `5792c86f...` is `anvil`'s too | `goldfish_blood_run3.txt`, load 24 |
| 10,000 games of its own shuffles | 133 figures, each mean within 5 standard errors of Python's | same |
| 100,000 further games, 160 other seeds | records, digests and work counts are Python's | `goldfish_parity_run2`, load 21 |
| The same 100,000 on the patched Python | records and libraries are the pinned Python's: until now it had been held to the export's 10,000 only | `goldfish_parity_patched_run1`, load 35 |
| 131 one-line edits of the source | 127 fail a test. The four left: the three that `README.md` names (Not ported, which zada-hedron-grinder would need), and the unstable sort of convoke's ways, which never has two equal keys | `mutations_goldfish_step1_run7.txt`; edit 9 again, by itself: run 11 |
| 9 one-line edits of `bench/` and `adapter/` | all fail | runs 9 and 10 |

### Who can make an id

The first test of it (`test_a_number_becomes_an_id_in_one_place`) matched the receivers' names: `let n = tables.numbers` and then `n.card(3)` passed. Now:

- The compiler holds what it can: `Entries`, which gives permanents their ids, is declared in `board.blood`, and each of its functions is that file's alone (`priv fn` with a type's name: a language rule). `CardId { raw: .. }` is refused outside the namespace `goldfish.ids`.
- The rest is held by name and count: `mint_card`, `mint_permanent`, `Numbers`, `Entries`, `raw`, `Ordinal` and `namespace goldfish.ids` may be named as often in each file as they are now. An alias, a parameter or a function kept as a value has to name one of them once more. Blood 0.0.26 has no plain type alias.
- 13 violating lines, each refused by the compiler or failing the test (`mutations_goldfish_step1_run6.txt`): 5 are refused, and all 13 fail the test. A first run of the same lines found that `id.raw`, read in another file, passed; `raw` is counted since (its output not kept).
- A game that goes on from the ids of the one before now stops the binary: `Entries.mint_permanent` gives no more ids than the deck has cards and one, which is what bounds the tables by permanent.

### Reach, two groups corrected

- Four conditions were said to be out of reach that an accepted table reaches: a reducer of noncreature, colourless or artifact spells (exporter 5461, 5471, 5475) and a {T} draw on a card that `CAST_TURN_ACTIVATION_DRAW` does not name (8345). The tests' decks changed the tables, where the answers stand, so Python never asked. `test_other_reducers_and_a_tap_that_draws_nothing` changes Python's set-up instead and plays 400 games on it, by every filter but a colour's, both outcomes of each taken; the binary gives Python's records and questions.
- A reducer without `spells` (5470) is refused by the encoder.
- Eight "refused" ones are impossible: six empty constants after an `or`, the one card that a paid mulligan bottoms (6752), and as many mana left as the generic part needs (5274). One that the review put with them stays "refused": too few usable mana (5250) is reached with a source whose mana is of one colour, which the encoder refuses (tried on two such mana: Python's first choice takes this branch).
- `goldfish_reach_left_run2.txt`, from `goldfish_reach_tests_run4` and the 10,000 games of before: of 1,675 conditions 608 are read (599 before) and 303 of them never take one outcome or more (306): 268 for what the encoder refuses, 9 as a hold costs nothing here, 1 after combat, 25 impossible. Runs 2 and 3 of the tests' games are of the new test with fewer filters in it; run 4 is of the test as it stands.

### The exporter's own tests, by what judges them

`test_goldfish_replayed.py` now lets the exporter's test end before it compares the binary's record with Python's, so a wrong record meets the test's own literals first. All 131 edits put to it (`mutations_goldfish_step1_run8.txt`): 108 fail none of the sixteen tests, 23 fail one or more.

- **Ten tests hold a figure of the game**: each fails on a literal of its own for one to six of the edits, eight edits together. They are the nine that deal their own game and `test_the_goldfish_threat_flag_reads_neither_a_group_name_nor_a_role`.
- **Six do not**: the three role counts, `test_the_card_text_is_not_a_fallback`, `test_enrich_result_hands_the_mana_counts_to_threat_density` and `test_the_goldfish_methodology_states_the_turn_1_draw`. No edit failed a literal of theirs; a wrong record fails them only by its difference from Python's. They are parity on more decks, no more.

### Seeded games: what the check can see

- Two sides of 10,000 games, five standard errors of the difference: a share of 50% must be off by 3.5 points to fail, one of 10% by 2.1, one of 1% by 0.7. A smaller fault of the binary's shuffle would pass.
- That the shuffle is uniform rests on Blood's: `std.rand.Rng.shuffle`, "in place uniformly via a Fisher-Yates (Durstenfeld) pass using `Rng.below`", which throws away the draws that would favour a number (`blood show std.rand.Rng.shuffle` and `std.rand.Rng.below` print both sources; read). Its generator is a SplitMix64 of 64 bits of state, so a seed gives one of at most 2^64 orders. The places of one card, checked at three starts, would show a gross fault only.

### Where the binary's time goes, run 2

Raw: `goldfish_profile_run2.txt`, with its scripts and all 16 call graphs beside it (`goldfish_profile_run2/`), 01:46 to 01:47 UTC, load 10 to 13. macOS `sample` at 1 ms, 8 fresh processes a build, 100,000 games each; the share of a run's samples, median (least to most):

| | `--lto thin`, as listed, 11,997 samples | without it, 10,041 samples |
|---|---|---|
| The search for a payment | 25% (23% to 27%) | 25% (24% to 28%) |
| The assembly line | 22% (21% to 23%) | 22% (20% to 25%) |
| The board read for mana | 16% (16% to 18%) | 16% (13% to 17%) |
| Reductions of a spell's cost | 7% (6% to 9%) | in the rest |
| The answer written | 3% (2% to 3%) | 3% (2% to 3%) |
| The shuffle | 2% (1% to 3%) | 3% (2% to 3%) |
| The rest of a game | 19% (17% to 21%) | 23% (22% to 26%) |

- The assembly line is second now, by the two sets that nothing reads yet: the first thing that step 5 may take out.
- Allocations are as they were: 1.57 a game after a chunk's first, 1.3 kB, in 14% of the games; 37 in the first (`goldfish_allocations_run2.txt`).

### The benchmark, run 4

Raw: `goldfish_compare_run4` (`.json` holds every sample), 01:36:13 to 01:45:58 UTC. The same benchmark as run 2 but for the memory of the pool's processes, read as each ends: 10,000 games in 16 chunks, four sides in turn, a warm-up round left out, n = 10 a side and layout. **The machine was quiet**: load 6 as it began, 6 to 15 before a sample on one core, 9 to 20 with 16 processes, on 18 cores. On one core wall time is 2% above CPU time. (Added 2026-12-30: by the rule set since, a round is quiet where every sample was taken at a load under 18; so are all ten on one core, and eight with 16 processes, load 9 to 16, whose wall time end to end on Blood's own shuffles is 2.3x (2.1x to 2.6x) over pinned and 1.6x (1.5x to 2.0x) over patched Python: `goldfish_quiet_rounds_run2.txt`.)

Median (least to most); a multiple is pinned Python over the side, round by round, and the patched Python over it below that.

One core:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 21.55 (19.52 to 29.34) | 14.46 (12.12 to 16.30) | 0.161 (0.148 to 0.170) | 0.201 (0.181 to 0.216) |
| over pinned | | 1.49x (1.35x to 1.89x) | **135.5x (129x to 178x)** | 107x (98x to 144x) |
| over patched | | | 92x (82x to 104x) | 72x (66x to 79x) |
| End to end, CPU s | 21.55 (19.52 to 29.35) | 14.46 (12.12 to 16.30) | 0.849 (0.756 to 0.896) | 2.111 (1.906 to 2.242) |
| over pinned | | 1.49x (1.35x to 1.89x) | **26x (24x to 33x)** | 10x (10x to 14x) |
| over patched | | | 17x (16x to 19x) | 7.0x (6.4x to 7.4x) |
| End to end, wall s | 21.90 (19.59 to 38.33) | 14.76 (12.13 to 18.99) | 0.867 (0.756 to 0.918) | 2.152 (1.907 to 2.402) |
| over pinned | | 1.48x (1.32x to 2.35x) | **26x (24x to 42x)** | 10x (10x to 18x) |
| over patched | | | 17x (15x to 22x) | 7.0x (6.4x to 7.9x) |
| End to end, peak memory, MiB; Blood's two processes summed, an upper bound | 70.6 (69.9 to 71.3) | 71.0 (70.8 to 72.5) | 105.8 (103.8 to 110.9) | 165.2 (163.6 to 168.6) |
| over pinned | | 1.0x | **-1.5x (50% more)** | -2.3x (134% more) |
| over patched | | | -1.5x | -2.3x |
| Peak memory of what plays, MiB | 58.0 (57.5 to 58.6) | 58.3 (58.0 to 59.1) | 9.3 (9.1 to 9.6) | 36.7 (36.2 to 37.2) |
| over pinned | | 1.0x | 6.2x | 1.6x |
| over patched | | | 6.3x | 1.6x |

**Corrected 2026-12-31:** 135x stood here, and in the table of "Which figure to quote"; the median of the ten pairs is 135.501.

16 processes, a chunk each:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s, all processes | 26.45 (25.50 to 27.78) | 18.17 (17.52 to 19.91) | 0.195 (0.182 to 0.217) | 0.228 (0.222 to 0.239) |
| over pinned | | 1.45x (1.38x to 1.49x) | **136x (120x to 144x)** | 115x (109x to 125x) |
| over patched | | | 93x (87x to 103x) | 79x (75x to 90x) |
| End to end, CPU s | 26.46 (25.50 to 27.78) | 18.17 (17.53 to 19.91) | 1.127 (1.074 to 1.264) | 2.419 (2.340 to 2.477) |
| over pinned | | 1.45x (1.38x to 1.49x) | **23x (21x to 25x)** | 11x (10x to 12x) |
| over patched | | | 16x (15x to 18x) | 7.5x (7.2x to 8.4x) |
| End to end, wall s | 2.208 (1.919 to 2.595) | 1.530 (1.360 to 1.900) | 0.924 (0.885 to 1.064) | 2.173 (2.098 to 2.223) |
| over pinned | | 1.42x (1.17x to 1.53x) | **2.3x (2.1x to 2.8x)** | 1.0x (0.9x to 1.2x) |
| over patched | | | 1.7x (1.5x to 2.0x) | -1.4x (-1.6x to -1.1x) |
| End to end, peak memory, MiB, the processes summed, an upper bound | 754.8 (753.9 to 759.2) | 749.0 (747.8 to 754.0) | 138.3 (136.3 to 139.6) | 193.3 (189.6 to 200.3) |
| over pinned | | 1.0x | **5.5x (82% less)** | 3.9x (74% less) |
| over patched | | | 5.4x | 3.9x |

- **One process is the better layout for a deck in Blood**: 0.87 s against 0.92 with 16, in 25% less CPU time. It is also 2.5x faster than the pinned Python on 16 processes (2.21 s), and 1.8x than the patched one (1.53 s), by the medians.
- **Most of what is left is Python's**: 81% of Blood's end-to-end CPU on one core (80% to 82%; 0.69 of 0.85 s), 83% with 16 processes; on Python's games 91% in both.
- The patched Python was held to 100,000 further games before this run, of this deck, off the 160 seeds after the export's, by both exporters as they stand (`goldfish_parity_patched_run1.json`). The script asked for less then: it would have timed a patched exporter without that report, or with one of another deck, seeds or number of games. It now refuses each before any game is played.

### Which figure to quote

Of run 4, at a load of 6 to 20; less CPU time, by the median of ten pairs:

| | Over pinned Python | Over patched Python |
|---|---|---|
| **The engine on the same games** (Python's own libraries, read from the request), one core | **107x** | **72x** |
| the same, 16 processes | 115x | 79x |
| The engine as an export would run it (its own shuffles: other games off the same seeds), one core | 135.5x | 92x |
| the same, 16 processes | 136x | 93x |
| End to end as an export would run it, one core | 26x | 17x |
| the same, 16 processes | 23x | 16x |

- **Like for like is the first row.** The second kind is not lighter games: they have 1.1% more payment questions and 0.1% to 0.8% more of the other three counts (`goldfish_counts_run1.txt`: 59.2 questions a game against 58.5), and the games themselves take the same time (0.155 s of wall time against 0.158). The difference is 4.6 MB of libraries that the first kind reads.
- All of it is for the port under the policy above, which leaves out some of Python's bookkeeping: repeating that would cost some 10% more CPU time by an estimate from stand-ins, not by a measurement. (Added 2026-12-30: that estimate bounds nothing for the present list, which is longer: "What the port does not repeat, counted" (Step 2, after its first review).)
- **Not run 2's 186x**: that was the first binary, which also left out the five passes restored since, on a loaded machine, where Python loses more than Blood (26.8 CPU s for the games that take 21.5 here).
- **Memory is worse on one core**: up to 1.5x that of either Python (an upper bound), as the asking Python holds all 10,000 records. With 16 processes it is 5.5x less than the pinned Python's and 5.4x less than the patched one's, which have 16 interpreters.

### What the next two decks would take

**Inferred**, for the owner's decision on step 2. Step 1 took 4 hours 46 minutes from its assignment (20:04 UTC) to milestone B's report (about 00:50), much of milestone B waiting for a quiet machine, and this round after it; in lines: 2,552 of Blood, about 980 of tests, 520 of bench and adapter.

| | Statements beside step 1's 892 | Of step 1 | Conditions it reads that anvil-chorus does not |
|---|---|---|---|
| zada-hedron-grinder | about 204 (23%) | 0.3 to 0.5 | 125 |
| broodfire-hatchery, after zada | about 259 (29%) | 0.5 to 0.8 | 292, of which it shares part with zada |

How the range came about: by statements alone they would be 0.2 and 0.3 of step 1, whose harness, tables, tests and benchmark stand. The lower ends add the checks, which run again whole for each deck; the upper ends add that both decks change what is written, not only add to it. **The upper ends are the likelier ones, 0.5 and 0.8**, and either could go past them, for these reasons, read off the source:

- `holds` is a count and must become the list of each hold's costs through `Pool.pay`, `Trace.pay` and `count_holds`; the search for a payment that keeps them (`_payments`, `_keeps`) is not written, and no test here can say anything of it;
- the ranks of mana kept back and of one-shot mana are missing, one of them not a whole number in Python (1.5), where a rank is one here;
- permanents that leave: `read_as_it_stands` compares counts and taps alone, and no code moves a place on the board;
- fetch lands, the copy engine and the hatch engine, mana with no source, new fields in the record: each touches the wire, the tables, the trace or the record, and so the adapter's tests.

This round is a measure of the same: a port with no wrong game took one more round for what its checks do not see.

### The tests as handed over, again

- All goldfish tests at 320 games a deck: 511 passed in 128.60 s (`goldfish_tests_run7.txt`, 02:10 to 02:12 UTC, load 12), after the last edit of source and tests.
- Coverage (`goldfish_coverage_run9.txt`, 02:12 to 02:17 UTC, the 511 again): 100% of each goldfish file of `adapter/` and `bench/`, but `goldfish_trace.py` 99% and `goldfish_parity.py` 95%. The lines missed in the second are `--same-as`: its test runs them from another checkout, which is not counted.
- `goldfish_tests_run6.txt` was stopped by hand after its first tests, for one more edit of a test.

### After the review's second round

2026-12-30, the same source and binary. The review's second round recomputed run 4 to the same medians and found no wrong game. Changed since:

- The policy, the list of passes and the figures to quote, above.
- **Three functions that make ids of numbers could be called from any file**: `card_at`, `cards_at` and `card_set` (`tables.blood`), free functions, are the namespace's and not the file's. `test_a_number_becomes_an_id_in_one_place` now counts them, and every use of a `Numbers`, without which none can be called. Four violating lines, each accepted by `blood check`, fail it (`mutations_goldfish_step1_run12.txt`).
- `goldfish_compare.py` times a patched exporter only with its report of further games, and only one of the same deck, seeds and number of games and of both exporters: nine cases through the script, and six edits of it that each fail one or more (`mutations_goldfish_step1_run13.txt`).
- `allocs.sh` ended with exit code 0 when the counted binary's answer was wrong or `blood profile` failed; it stops now (`mutations_goldfish_step1_run14.txt`, with a stand-in for `blood`). Run again (`goldfish_allocations_run3.txt`), it gives run 2's counts by game.
- After `goldfish_tests_run7.txt` one trailing space was taken out of `bench/goldfish_reach.py`, and only the reach tests were run again. The suite has run since, whole: 518 passed in 203.87 s at 320 games a deck (`goldfish_tests_run8.txt`, 02:33 to 02:36 UTC, load 11 to 20). Coverage was not taken again.
- `test_bench.py::test_the_label_reaches_the_side_s_process`, a test of stage 1, fails in the worktree where this was written: stage 1's binary is not built there. It is no part of the goldfish suite.

### After the review's third round

2026-12-30, the same source and binary.

- The policy is named a departure from the plan's words, and what the passes left out would cost an estimate.
- **What `test_a_number_becomes_an_id_in_one_place` is: a pattern check on the source.** It catches an id made of a number where that is written plainly, not one hidden on purpose (behind a raw string `r#".."#`, or a string inside another's `${..}`). It cut each line at its first `//`, also one inside a string, so `let _ = ("Front // Back", card_at(tables.numbers, 3)?)`, which `blood check` accepts, passed; strings are left whole now, and it fails (`mutations_goldfish_step1_run15.txt`).
- **The compiler does not enforce it**, by Blood's rules (the toolchain's guide, `language.md`, "Definitions & visibility"): a `priv` item is open, by its bare name, to every file of its namespace and package; only a `priv fn T.f` is its file's alone. For the compiler to hold it, each function that makes an id would have to be such a one, in the file of all its callers. `Entries` is. `Numbers.mint_card` has callers in two files of another namespace (`tables.blood`, `deals.blood`) and so is `pub`; `card_at`, `cards_at` and `card_set` could be made such functions of a type in `tables.blood`, but then what they call is still `pub`.
- `goldfish_compare.py` refuses three things more, each before any game: `--games` that are not 16 equal chunks beside `--patched` (33 to 47 were let in on 32 games' evidence), a report with no fingerprint of its records, and `--side` called by hand to time a side: a side is timed only with the sha1 of the exporter that the comparison admitted, and only if that is the exporter it finds. That is a guard against a mistake, not a proof: `--side patched --admitted SHA1`, the script's own way to start a side, typed by hand in the patched checkout with that exporter's sha1, still times it without the report of its further games. It is left so on purpose, as internal, and no run that is kept was made so. Four edits, each failing a test (`mutations_goldfish_step1_run16.txt`). Run 4 is of 16 equal chunks, its report has the fingerprint, and its sides were called by the comparison.
- The suite, whole: 523 passed in 285.51 s at 320 games a deck (`goldfish_tests_run9.txt`, 02:42 to 02:47 UTC, load 22 to 33). Coverage was not taken again.
- `mutations_goldfish_step1_run12.txt` and other raw outputs have spaces at the end of lines, as their programs wrote them.

### Step 1 applied to the branch of stage 1b

2026-12-30, step 1 applied to commit `30d6a262`, the end of stage 1b with step 0 in it. The Blood source is as handed over. What changed is in Python: `goldfish_run.binary_of` is gone, a second copy of the shared lookup, and its four callers (`bench/goldfish_compare.py`, `bench/goldfish_parity.py`, `tests/test_goldfish_blood.py`, `tests/test_goldfish_replayed.py`) call `run.binary_of(label, stages=goldfish_run.STAGES)`. `test_a_binary_that_is_not_the_one_recorded` went with it. `test_a_table_of_its_own_gives_its_own_binary_and_its_own_check` in `tests/test_stages.py` holds the shared lookup to a table that it is given, on a stand-in under a label of the mana engine's; `test_a_binary_that_is_not_the_one_listed_is_refused` in `tests/test_goldfish_blood.py`, added after the whole suite below had run, holds it to the goldfish's own table: with another sha1 in a copy of the entry, the listed binary is refused in the shared words.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| The binary built four times, 03:59 | in place, from another folder into another, and with an empty cache: `87212baa3f4d4af40cdcc580175acd6edba62a95`, the listed one, 548,757 bytes; under another file name another sha1, as with the mana engine's | under 4 s, all four | 7 before, 8 after | `goldfish_builds_87212baa_run1.txt` |
| `test_goldfish_blood.py`, `test_goldfish_replayed.py` and `test_goldfish_bench.py` at 20 games, begun 03:55 | 264 passed | 130.75 s | 13 before | raw output not kept |
| Quick, every test file, the mana engine's and the goldfish's, the seven binaries and `anvil-2`, 320 games a deck, 04:01 to 04:10 | 2,560 passed: stage 1b's 2,038 and the goldfish's 522 | 530.02 s | 25 before, 9 after | `goldfish_quick_all_labels_run2.txt` |
| One line put into `run.binary_of`, no check for a goldfish binary, and taken out again, against the two tests named above, 04:14 | the new test fails, as nothing is refused; the one of `test_stages.py` passes, so it does not see it; both pass without the line | 0.21 s and 0.22 s | 17 | `mutations_goldfish_stage_table_run1.txt` |
| `test_goldfish_blood.py` and `test_stages.py` at 320 games, the new test in them, 04:14 to 04:15 | 228 passed | 17.47 s | 17 before, 14 after | `goldfish_stage_table_tests_run1.txt` |
| The whole quick suite on the state as committed, every test file, the mana engine's seven binaries and `anvil-2`, 320 games a deck, 04:15 to 04:20 | 2,561 passed | 308.16 s | 12 before, 4 after | not kept |
| Rebuild from the commit, 04:21: `goldfish/` of `80294ccc` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `87212baa3f4d4af40cdcc580175acd6edba62a95`, the one measured; the entry's commit is then written in | | 3 at 04:21 | not kept |

- **Not run again here**: parity on the export's 10,000 games and on the 100,000 further ones, the patched Python's, the reach, the mutations, the coverage, the profile and every benchmark. Their figures are those of the runs above, made in the worktree where step 1 was written, on a binary of the same sha1.
- In `goldfish_blood_run1.txt`, and in `goldfish_reference_run3.txt` of step 0, the folder that pytest prints as its `rootdir` was cut to `...` afterwards; the header of each says so. Nothing else in them was changed.

## Step 2: zada-hedron-grinder's whole game in Blood

2026-12-30, base `068e6d37`, working tree, Blood 0.0.26. The binary `zada-2` of `adapter/goldfish_run.py`: `goldfish/`, built with `--lto thin`, sha1 `c51a2fca92d37df930ca900ec68a48353299b1b7`, 3,536 lines of Blood (2,552 in step 1). It plays both decks. One core; no threads. **`zada-3` has taken its place**: the same games, and more of Python's work done again (Step 2, after its first review, where the checks, the benchmark and the sizes are its own); what follows here is of `zada-2`, unless it says otherwise. The policy of step 1 holds: equal in every decision, no dictionary bookkeeping.

What the deck needs beside anvil-chorus: combo lines and assembly lines that cost mana, their tutors and recursion, the haste that a piece needs, payments that keep a line payable and who stays home for one, mana as a spell is cast, a commander who copies spells and the tokens of those spells, a land that enters by how many others there are.

### The plan's list

| | Check | Result | Raw |
|---|---|---|---|
| 1 | Parity: the export's 10,000 games | 10,000 of 10,000 records equal, for each deck; the games' sha256 `2462abb52735b6c6caa91480d29d0d79b75ecebc3c93e0cd188a8fd74837fcb0` (zada-hedron-grinder) and step 1's `5792c86f...ef534ab` (anvil-chorus) | `goldfish_blood_run4.txt`, 11:07 to 11:10 UTC |
| 1 | Parity: 100,000 further games, 160 chunks of 625 off the seeds 14599027 to 14599186 | 100,000 of 100,000 equal, for each deck | `goldfish_parity_run3` (zada-hedron-grinder), `run4` (anvil-chorus), 11:10 to 11:11 UTC |
| 1 | The same 100,000 of zada-hedron-grinder on the patched Python | records and libraries are the pinned Python's | `goldfish_parity_patched_run2` |
| 2 | Fidelity: questions (count and CRC-32) and four counts of work, game by game | equal in all 220,000 | the first two rows |
| 3 | The published `goldfish` and `comboAssembly` sections | equal, as JSON text, for each deck | `goldfish_blood_run4.txt` |
| 4 | Reach | below | `goldfish_reach_tests_run5`, `goldfish_reach_left_run3.txt` |
| 5 | The binary's own shuffles, 10,000 games a deck | 143 figures of zada-hedron-grinder and 133 of anvil-chorus, each mean within 5 standard errors of Python's | `goldfish_blood_run4.txt` |
| 6 | The exporter's own whole-game tests on the binary's games | 33 of 33, below | `goldfish_replayed_run1.txt` |
| 7 | Refusals | below | `goldfish_tests_run11.txt` |
| 8 | Fields that do not vary | none, below | `goldfish_parity_run3` |
| 9 | An edit for each order-sensitive place | below | `mutations_goldfish_step2_run1.txt` |

- Work of zada-hedron-grinder's 10,000 games: 688,246 questions, 1,198,778 searches, 869,122 pool readings, 329,723 pricings of the combo lines, 649,783 of an assembly line.
- Beside them, 2,400 decks drawn at random off zada-hedron-grinder's tables, ten games each: records, digests and counts of work are Python's in all 23,960 games of 2,396; four decks of `at_random` (282, 303, 313, 575) were left out, whose payments take Python more than a minute: they were not run on either side to the end, so the dearest payment searches of this generator are untested in Blood (`goldfish_random_decks_run3.txt`).

### Two counters that were wrong while every game was right

Both were found by decks drawn at random, not by the 10,000 games of either deck, whose counters were all equal. No record was wrong in either.

| Counter | What was wrong | Why the deck's games did not show it | What fails now when it is put back |
|---|---|---|---|
| `match`, too low | The check that a payment keeps the lines was left out when any of a line's costs was nothing. Python tries a line's costs in order, so it searches for those before the free one | Inferred from the equal counts: where a cost of its lines is free, it is the first asked | 180: `test_a_deck_drawn_at_random`, `at_random-21` |
| `refresh_pool`, too high | The commander's own spell was copied, where she is in the decklist too and is cast from the hand | She is not in her own decklist | 153: `test_a_deck_drawn_at_random`, `at_random-20` |

What that says of the parity games: they hold what the deck shows. The rest is held by tables that no deck has, and those have to be drawn so that the new parts meet (`with_lines`, `short_of_a_colour`): plain random values seldom make a payment that takes what a line needs.

**The commander's own spell is never copied: that is Python's rule**, not a simplification of the port: `scripts/export_simulation_results.py` 10165, `and chosen != commander_name`.

### Payments that keep a line

Python asks for another payment than the preferred one (`GoldfishManaPool._payments`) where the preferred one would take the mana of a line that is payable now (`goldfish_payments_run1.txt`):

| Games | Entries | Payments tried | Most in one entry |
|---|---|---|---|
| The export's 10,000 | 45 | 45 | 1 |
| The 100,000 further | 429 | 446 | 2 |
| 40 random decks, `at_random`, 400 games | 10, in 5 decks | 56 | 31 |
| 43, `with_lines`, 430 games | 3, in 3 | 5 | 2 |
| 42, `short_of_a_colour`, 420 games | 169, in 19 | 588 | 14 |

- The branches of `pay`, over the export's 10,000 games and over the tests' (`goldfish_reach_zada-hedron-grinder_run2`, `goldfish_reach_tests_run5`): the preferred payment keeps the lines, or there are none, 108,886 and 167,676 times; it does not, and no payment could, since spell and line cannot be paid together, 5,384 and 1,945; `_payments` is read 45 and 323 times, and gives a payment 45 and 322 times.
- In each of the entries of the table some payment keeps the lines. That none does, though each line could be paid beside the spell, is a game built by hand (`test_no_payment_keeps_each_of_two_lines`): {W} and {U}, a line for each, and a spell of {1}. Two others built by hand: `test_a_payment_that_keeps_a_line_takes_one_large_attacker_before_two_small_ones`, and `test_a_way_to_complete_a_line_that_a_later_one_betters_is_left_out`, of the lines' costs.
- **Every side of the branches of `pay`, `_keeps`, `_payments` and `_preference` that an accepted table can take is taken** by those games (`goldfish_reach_tests_run5`). What is left: one-shot mana and one-colour activations, which the encoder refuses; and the empty loops of a cost of no mana or a pool of none, which do not get there.

### Reach

Of 1,675 conditions of Python's goldfish 741 are read by zada-hedron-grinder's 10,000 games and the games of the binary's tests together (`goldfish_reach_zada-hedron-grinder_run2`, `goldfish_reach_tests_run5`: 320 games of the export, 100 random decks of each kind, the games by hand, the replayed tests). 108 that the deck's own games leave without one of their outcomes have it in the tests' games. **329 never take one, each with its reason, none unexplained** (`goldfish_reach_left_run3.txt`, written by `goldfish_step2_scripts/left.py`):

| Why | Conditions |
|---|---|
| a value of a card, a land's entry or a cost that is refused | 119 |
| another engine, a held activation, combat modifiers, haste sources: refused | 104 |
| a reducer of another kind: refused | 37 |
| a combo or assembly line with a start piece, an extra cost, creatures, feeders, an Equipment's haste, the commander in a slot, or no piece: refused | 19 |
| impossible, as the reason beside each says | 50 |

- What the deck's 10,000 games do not take and only the tests' games do, among them: a creature that stays home because its mana keeps a line payable (0 turns of theirs, 76 of the tests'), mana of a creature that could attack in the list of payments, and a payment that the pool cannot make.

### The exporter's own tests

`goldfish_test_inventory_run6`, 11:06 UTC: of the exporter's 430 whole-game tests (19,092 games) 23 deal their own game and need nothing that the port refuses (9 in step 1), 224 games; 10 take what Python's generator deals (4,836 games). `tests/test_goldfish_replayed.py` runs all 33 unchanged on `zada-2`, and the 16 of step 1 on `anvil-2` too: the exporter's literals judge the binary's record first, and then it is held to Python's. 49 pass (`goldfish_replayed_run1.txt`); two of them play 4,500 games, a process each, and run only at the export's 10,000 games.

| The other 397 | Tests | Games |
|---|---|---|
| replace a function inside the game | 237 | 1,535 |
| need what no deck of the three has | 144 | 12,420 |
| need what broodfire-hatchery has: 12 its combat modifiers, 3 its lands, 1 The Great Henge | 16 | 77 |

An error of the inventory itself, found on this run and mended before it: it took a card cast from the graveyard, which has no use to compare, for a fault, and eight of the exporter's tests failed under it.

### Fields that do not vary

- Over the 100,000 further games every figure of zada-hedron-grinder's is seen not to be zero, `comboLethal` in 6,313 games and the two assembly lines in 4,692 and 15,271. `comboLethal` was the one that anvil-chorus left.
- What 320 games show of each of its 58 tables' fields: `goldfish_fields_run4`. With the field emptied, no record and no trace changes for `cards.colours`, `is_creature`, `is_legendary`, `mana_delay`, `library_land`, `library_basic`, `library_types`, `tap_used`, `early` and `combo_lines.pieces.cast_from_hand`: all but `mana_delay`, `tap_used` and the last change anvil-chorus's (`goldfish_fields_run3`), and the tests' random decks and built cases hold all of them.

### Refusals and bounds

- **The features still refused are refused twice**: by the encoder, by Python's name and path, one test a kind (`test_refused` and `LINES_REFUSED` in `tests/test_goldfish_tables.py`), and by the binary, as a word that the wire does not have, one a word (`tests/test_goldfish_blood.py`). Among them mana of the two ranks that the port does not have: 1.5, kept back (`manaReserve`; on the wire `mana_reserve`, or a `rank` of 1.5), and 2, one-shot (`manaOnce`, `mana_once`).
- **What broodfire-hatchery needs of them** (`goldfish_refused_broodfire_run1.txt`, its set-up put to the encoder):

| Refused now | Held by |
|---|---|
| mana kept back, the rank 1.5 (`manaReserve`) | High Market |
| fetch lands (`landCrack`) | Windswept Heath, Bloodstained Mire, Flooded Strand, Wooded Foothills |
| a hybrid symbol in a cost | Raph & Mikey, Troublemakers |
| a creature only at a devotion (`conditionalCreature`, `creatureDevotion`) | Xenagos, God of Revels |
| what draws as a creature enters (`CREATURE_ENTRY_TRIGGERS`), and a reducer by the greatest power | The Great Henge |
| the hatch engine, haste sources, combat modifiers (ten kinds of them) | the deck's engine tables |
| haste by an Equipment for a combo line's piece | its combo line |

- One-shot mana (rank 2), a cost with {X}, activations of one colour and the engines of other decks are in none of the three decks.
- **Sums are bounded by the adapter alone.** What a game can add up (a spell with a line that it keeps payable, `dearest`; the creatures that a spell is copied for, `most_copies`) is at most 2^31 - 1 by the check `together` of `adapter/goldfish_tables.py`, when a request is made and again when it is sent. A deck exactly at each bound plays as Python's does, 200 games, and one more is refused (`test_a_deck_at_the_bound_of_a_games_sums`). **A request written by hand, past the adapter, is held to the bound of each value but not of these two sums.** What then happens depends on the sum, which was put wrongly here before (2026-12-30, corrected):

| Sum of the generic mana of a line's pieces in the hand | The adapter | The binary |
|---|---|---|
| to 2^31 - 1 | sends it | plays it |
| 2^31 to 2^32 - 1 | refuses it | plays it, and rightly: a `Cost` counts in 32 bits without a sign (`mana.blood`). Seen for 2^31, 2^32 - 2 and 2^32 - 1: the pool is asked for that very sum (`test_a_line_past_what_the_adapter_sends_that_32_bits_hold`) |
| 2^32 and more | refuses it | stops on Blood's overflow check in `Cost.plus`: exit status 101, nothing on stdout, `blood trap: integer_overflow in goldfish:goldfish.Cost.plus` first on stderr. A refusal ends with status 2 and one line of its own |

The tokens count in 64 bits, so the adapter's bound is the only one that a game can meet: to pass 2^64 they would have to be copied for longer than a test can run (inferred).

### Violating cases

266 one-line edits of the Blood source, each built and run against `tests/test_goldfish_blood.py` at 320 games up to the first test that fails (`mutations_goldfish_step2_run1.txt`, 11:52 to 12:19 UTC, the edits in `goldfish_step2_scripts/edits.py`): the 111 of step 1's whose line still stands, and 155 new ones, of `holds.blood`, `lines.blood`, `payments.blood` and what else this step wrote, with each sort made unstable and three of them turned round. The control, no edit, passes. **255 fail**: 239 at an assertion, 9 as the binary refuses a good request or stops, 7 as the adapter refuses the answer. 11 change nothing that an accepted table can show:

| Edit | Why nothing shows it |
|---|---|
| 103: the order of convoke's ways, unstable | no two keys are equal |
| 192, 241: the order of a line's ways, and of the kinds of mana in `payments.blood`, unstable | their keys can be equal, but the lists seen in these games were left in their order all the same. That `sort_by` keeps the order of equals is what the library's documentation says of it, and was not tested here on a long list of them (it is now: both fail, Step 2, after its first review). The same two with the list turned round first (263 to 265, the order of casts among them) fail |
| 108: a source's count of mana not cleared as the board is read | a card makes the same number of mana at every reading |
| 126: the attackers' mana left in the pool after combat | they are tapped, so the reading that follows leaves it out |
| 154: a spell copied without the commander out | such a spell waits for her in the hand, and she never leaves |
| 167: who stays home, asked with nothing held | it is a loop over nothing |
| 181, 259: a hold with no cost at all, in the check and in the trace | a line is held only where it can be paid now, so it has a cost |
| 194: a line's piece with no way to have it | the search for a way over it then finds none, with the same answer |
| 249: what the kinds left could still pay | it only ends a search that finds nothing |

154 (153 since), 167, 194 and 249 change how much is done, which no game shows; which check sees each: Step 2, after its first review, "Violating cases" (added 2026-12-30).

- The rank of an attacker's mana after combat, which nothing showed in step 1, fails now (66: a cost is asked for after combat).
- Seven of the new edits passed when first tried (133, 184, 190, 196, 208, 230, 232; raw output not kept). Each fails now: a game by hand was added for a way that a later one betters, and five random decks picked for what they show (`FURTHER` in `tests/test_goldfish_blood.py`).
- **The exporter's own tests that came with this deck**, alone, on the 155 new edits: each of the 15 short ones fails on 2 to 51 of them; 14 on a literal of their own, for 1 to 15 edits. `test_zada_publishes_valakut_awakening_as_a_land` holds the binary only by its difference from Python's record (`mutations_goldfish_step2_run2.txt`).
- **The adapter and the bench**: 30 edits, against the tests that need no binary: 26 failed (`mutations_goldfish_step2_run3.txt`). For the other four, 18, 22, 29 and 30, a test each was written, and they fail now (`mutations_goldfish_step2_run4.txt`): haste for two pieces past the bound, a dict that is the only value to its types, a key of a line that the tables do not hold, and which fields of a line are looked at.

### anvil-chorus on the new binary

The first binary of step 2, `zada` (sha1 `02de3363288a1f22f050dba04f0d0848eb0b9669`, milestone A's), took more time for anvil-chorus than `anvil-2`. 100,000 games, 20 rounds in turn, the whole process but for the games' own wall time, over `anvil-2`:

| | `zada` | `zada-2` |
|---|---|---|
| Instructions | +7.3% (+7.1% to +7.4%) | +1.8% (+1.5% to +1.9%) |
| Cycles | +6.8% (+1.4% to +10.4%) | +3.4% (-1.5% to +7.4%) |
| CPU time | +6.5% (+1.7% to +9.6%), more in 20 of 20 rounds | +2.9% (-1.7% to +7.1%), more in 19 of 20 |
| The games' wall time | +11.6% (-38.9% to +49.6%), more in 14 of 20 rounds | +8.0% (-21% to +56%), more in 15 of 20 |
| Peak memory | +0.7% | +1.2% |
| Raw, load as a round starts | `goldfish_pairs_anvil_run1.txt`, 17.4 to 32.2 | `goldfish_pairs_anvil_run2.txt`, 20.7 to 27.9; its first round began at 27.9, above the 25 that `README.md` asks for: an exception |

The load was above the cores' 18 in most rounds, and the wall time scatters with it (that the load is the cause is inferred): only the first three rows say something of the binaries.

**Cause, measured** by putting one place back at a time and counting instructions, which load does not move (`goldfish_ablations_run1.txt`):

| One place at a time, in `zada-2` | anvil-chorus, over `zada-2` | over `anvil-2` | zada-hedron-grinder, over `zada-2` |
|---|---|---|---|
| `zada-2` as it stands | | +1.8% | |
| the sources that a payment may use looked up by `Vec.contains`, a call, in place of a loop written out | **+3.6%** | +5.4% | +1.8% |
| a combo line's zones made as sets for an assembly line too, which reads neither | +0.8% | +2.6% | +0.8% |
| `Pool.pay_each_pip` not marked for inlining: the compiler calls it, once it has a second caller | +0.8% | +2.6% | +0.6% |
| those three together | **+5.2%** | +7.1% | +3.3% |
| *without* the pass for mana as a spell is cast | -0.9% | +0.8% | other games |
| *without* the question who stays home | -0.2% | +1.5% | -0.7% |

- So 5.3 of the 7.1 points that these three runs give `zada` over `anvil-2` (7.08 less 1.77; 7.3 in the pairs above) were how three places were written, most of it one call in the innermost loop. The figures are measured; that the compiler does not put a longer function in place once it has a second caller, and what it does with the loop, is inferred from them. `zada-2` is `zada` without them; none is a change of what is asked or decided, and the answers to 100,000 games of anvil-chorus (`anvil-2` and both binaries) and of zada-hedron-grinder (`zada`, `zada-2`) are the same byte for byte.
- For zada-hedron-grinder `zada-2` retires 3.3% fewer instructions than `zada` (20 of 20 rounds) and takes 2.8% less CPU time (17 of 20; `goldfish_pairs_zada_run1.txt`).
- Of the 1.8% that are left, 0.9 are work that Python has and `anvil-2` left out: a look at each permanent, as a spell is cast, for mana that it adds. The rest is not attributed; the question who stays home is 0.2 of it. Left for the speed step.

### Where the binary's time goes

Raw: `goldfish_profile_run3.txt`, 11:41 to 11:42 UTC, load 16 to 9, with its 16 call graphs (`goldfish_profile_run3/`); the scripts are in `goldfish_step2_scripts/`. macOS `sample` at 1 ms, 8 fresh processes a build, 100,000 games each; the share of a run's samples, median (least to most):

| | `--lto thin`, as listed, 18,017 samples | without it, 19,454 samples |
|---|---|---|
| The assembly lines priced | 28% (26% to 28%) | 27% (25% to 29%) |
| The search for a payment | 22% (21% to 23%) | 21% (19% to 23%) |
| The combo lines priced | 14% (13% to 15%) | 16% (15% to 18%) |
| The board read for mana | 8% (7% to 9%) | 8% (6% to 8%) |
| The zones as sets, for both kinds of line | 5% (5% to 6%) | 8% (6% to 8%) |
| Reductions of a spell's cost | 3% (3% to 4%) | in the rest |
| The rest of a game | 16% (15% to 17%) | 17% (15% to 18%) |

- **Nearly half of the time is what the lines cost** (47%), and most of that the hand and the library made into sets at each pricing, 65 times a game for the assembly lines: the same place as in step 1, and the first for the speed step.
- The search for another payment is under 0.1%.

Allocations (`goldfish_allocations_run4.txt`): 5.5 a game after a chunk's first, 1.7 kB, in 35% of the games (anvil-chorus: 1.57, 1.3 kB, 14%); 29 to 45 in the first game of a chunk, and 365 in one chunk's. By site, of 54,500 copies of a list in the 10,000 games: 14,089 are of a card list as a card is cast (`Game.cast_one`), the most of any one list; 22,818 of a pool's two lists, for a payment that is tried on the copy (`Pool.keeps`, `Game.loses_hold`); 15,486 of the holds' two (`Game.pay`); 2,156 of the attackers (`Game.keep_home`).

### The benchmark

**Of `zada-2`; run 6, of `zada-3` and on a quieter machine, is the one to quote (Step 2, after its first review).** Raw: `goldfish_compare_run5` (`.json` holds every sample), 11:20 to 11:38 UTC, started at a load of 31.4, above the 25 that `README.md` asks for (an exception), `bench/goldfish_compare.py` as in step 1's run 4: zada-hedron-grinder's 10,000 games of the export in 16 chunks, four sides in turn, a warm-up round left out, n = 10 a side and layout. Before the timing each side played the games and gave Python's records; the patched Python was let in on its 100,000 further games. Load before a sample: 6 to 25 on one core, 7 to 43 with 16 processes, on 18 cores.

Median (least to most); a multiple is pinned Python over the side, round by round, and the patched Python over it below that.

One core:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 36.16 (34.19 to 52.25) | 26.85 (23.81 to 31.20) | 0.300 (0.281 to 0.326) | 0.352 (0.322 to 0.377) |
| over pinned | | 1.44x (1.23x to 1.93x) | 126x (106x to 171x) | 107x (93x to 151x) |
| over patched | |  | 88x (81x to 102x) | 77x (72x to 84x) |
| End to end, CPU s | 36.16 (34.19 to 52.25) | 26.85 (23.81 to 31.20) | 1.043 (0.928 to 1.181) | 2.573 (2.294 to 2.782) |
| over pinned | | 1.44x (1.23x to 1.93x) | 37x (30x to 53x) | 15x (13x to 22x) |
| over patched | |  | 27x (24x to 28x) | 11x (10x to 12x) |
| End to end, wall s | 36.91 (34.24 to 66.21) | 27.55 (23.85 to 42.46) | 1.089 (0.929 to 2.134) | 2.774 (2.295 to 3.226) |
| over pinned | | 1.43x (1.14x to 2.4x) | 37x (23x to 66x) | 15x (12x to 27x) |
| over patched | |  | 26x (20x to 30x) | 11x (8.8x to 13x) |
| End to end, peak memory, MiB, Blood's two processes summed, an upper bound | 70.5 (64.6 to 73.4) | 70.3 (64.4 to 71.2) | 106.5 (105.6 to 109.2) | 175.6 (172.6 to 178.2) |
| over pinned | | 1.0x (-1.1x to 1.1x) | -1.5x (-1.6x to -1.5x) | -2.5x (-2.7x to -2.4x) |
| over patched | |  | -1.5x (-1.7x to -1.5x) | -2.5x (-2.8x to -2.5x) |
| Peak memory of what plays, MiB | 57.7 (50.2 to 58.7) | 57.7 (51.8 to 58.0) | 9.9 (9.4 to 10.7) | 41.0 (40.5 to 41.9) |
| over pinned | | 1.0x (-1.2x to 1.1x) | 5.7x (5.0x to 6.3x) | 1.4x (1.2x to 1.4x) |
| over patched | |  | 5.8x (4.8x to 6.2x) | 1.4x (1.2x to 1.4x) |

16 processes, a chunk each:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 51.04 (47.04 to 51.83) | 36.10 (34.54 to 37.62) | 0.374 (0.365 to 0.396) | 0.419 (0.408 to 0.449) |
| over pinned | | 1.41x (1.33x to 1.45x) | 134x (127x to 141x) | 118x (112x to 124x) |
| over patched | |  | 95x (89x to 101x) | 86x (81x to 90x) |
| End to end, CPU s | 51.05 (47.04 to 51.84) | 36.10 (34.54 to 37.63) | 1.801 (1.714 to 1.862) | 3.463 (3.283 to 3.558) |
| over pinned | | 1.41x (1.33x to 1.45x) | 28x (27x to 30x) | 14x (14x to 15x) |
| over patched | |  | 20x (19x to 21x) | 10x (10x to 11x) |
| End to end, wall s | 7.43 (3.73 to 13.07) | 5.27 (3.45 to 6.59) | 1.476 (1.337 to 1.558) | 3.105 (2.861 to 3.435) |
| over pinned | | 1.40x (1.07x to 2.0x) | 4.9x (2.8x to 8.4x) | 2.4x (1.30x to 4.2x) |
| over patched | |  | 3.6x (2.6x to 4.7x) | 1.65x (1.21x to 2.1x) |
| End to end, peak memory, MiB, the processes summed, an upper bound | 754.8 (751.9 to 756.1) | 752.8 (751.5 to 756.3) | 145.7 (144.1 to 148.4) | 211.0 (208.9 to 213.3) |
| over pinned | | 1.0x (1.0x to 1.0x) | 5.2x (5.1x to 5.2x) | 3.6x (3.5x to 3.6x) |
| over patched | |  | 5.2x (5.1x to 5.2x) | 3.6x (3.5x to 3.6x) |
| Peak memory of what plays, MiB, summed | 690.0 (687.2 to 690.9) | 687.1 (686.1 to 687.6) | 52.6 (51.4 to 53.2) | 81.1 (80.0 to 82.1) |
| over pinned | | 1.0x (1.0x to 1.0x) | 13x (13x to 13x) | 8.5x (8.4x to 8.6x) |
| over patched | |  | 13x (13x to 13x) | 8.5x (8.4x to 8.6x) |

### Which figure to quote for this deck

Less CPU time, by the median of ten pairs:

| | Over pinned Python | Over patched Python |
|---|---|---|
| **The engine on the same games** (Python's own libraries, read from the request), one core | **107x** | **77x** |
| the same, 16 processes | 118x | 86x |
| The engine as an export would run it (its own shuffles: other games off the same seeds), one core | 126x | 88x |
| the same, 16 processes | 134x | 95x |
| End to end as an export would run it, one core | 37x | 27x |
| the same, 16 processes | 28x | 20x |

- **Like for like is the first row**: 36.16 s of Python's CPU time against 0.352 s. anvil-chorus's was 107x and 72x (step 1).
- End to end in wall time, as an export would run it: 1.09 s on one core against 36.9 s (37x; 23x to 66x, load 6 to 25), 1.48 s with 16 processes against 7.4 s. **That last is no figure to quote, 4.9x over pinned and 3.6x over patched Python** (corrected 2026-12-30): it goes with the load. That the load is its cause is inferred, not measured, though it stood here as a fact. The two rounds that began at a load of 7 to 12 give 2.8x and 4.0x over pinned, 2.6x and 2.8x over patched; the eight at 17 to 43 give 3.6x to 8.4x. Python's 16 processes need the cores for longer than Blood's, so they may lose more to others' work (inferred). **One process is the better layout** here too: 26% less wall time and 42% less CPU time than 16.
- **Most of what is left is Python's**: 71% of Blood's end-to-end CPU time on one core (69% to 73%), 79% with 16 processes; on Python's games 86% and 88%.
- **Memory is worse on one core**: 1.5x that of either Python by the median, up to 1.7x in a round, as the asking Python holds all 10,000 records. With 16 processes it is 5.2x less by the median. Both are upper bounds of what is held at once: the peaks of the processes added, each at its own time (two for Blood on one core, 17 for each side with 16).

### What the port does not repeat for this deck

**This table's sizes are wrong, and `zada-2` left out more than it lists (corrected 2026-12-30).** They count the times that a line is run (`goldfish_lines_run2.txt`, 200 games), and a pass over two lines, or a loop's last look, more than once: the hybrid symbols are 1,113 a game in that file and not 2,450, the pieces looked at for the hand's 974 and not 2,070. The table to read is "What the port does not repeat, counted" (Step 2, after its first review). As it stood:

By the policy of step 1; the list is not claimed to be complete. Steps a game, a step being one element of a pass (`goldfish_lines_run2.txt`, 200 games):

| Pass | Exporter | Steps a game |
|---|---|---|
| *New with this deck* | | |
| ten kinds of hybrid symbol counted in each cost that is compared, all none | 7317 | 2,450 |
| the pieces in the hand as a set of their own, for each combo line | 7591 | 2,070 |
| the permanents by name a second time, for each pricing of the combo lines | 7526 | 330 |
| what fills each slot of an assembly line, for a tutor that would spend it, and the search for objects that no line asks for | 7702 to 7712 | 480 |
| a graveyard counted, creatures that a line needs, a piece that has to be cast last, an extra cost | 7530, 7537 to 7545, 7589, 7595 | 3,080 |
| *Step 1's list, in this deck* | | |
| the lands' grants | 6966 | 1,300 |
| board terms, Urza's grant, "each land is" | 7130, 7245, 7254 | 740 |
| the names out and the pool's sources, for improvise | 5622, 9676 | 900 |
| activations of one colour | 5133 to 5137 | 1,910 |
| the groups of the mana that a payment uses | 5277 | 410 |
| first spells of a turn, creatures' entry triggers | 5705, 8821 | 190 |
| mana that ends, landfall, one-shot mana, land fetches, haste, once or twice a turn | 9924, 8248, 8933, 9119, 10519, 10584 | 500 |
| the turn's record, one pass for each figure, and the attackers read again | 7738 to 7743, 10566, 10586, 10754 | 840, where the port makes one pass |
| the mana left after the pips sorted again | 5271 | 920 sorted, where the port goes twice through the order it has |
| a reference to each permanent that the pool has read | 7308 | 280 |
| every permanent looked at to tap those that paid | 8845 | 110 |

- Mana as a spell is cast (10137) was on step 1's list and is done now, for both decks.
- What repeating them would cost was not measured. Step 1's estimate, 10% more CPU time, was of stand-ins and of the other deck; this deck's list is longer.

### What broodfire-hatchery would take

**Done 2026-12-31**: "Step 3: broodfire-hatchery's whole game in Blood".

**Inferred.** What zada-hedron-grinder took, against the estimate of 0.3 to 0.5 of step 1, the upper end the likelier:

| | Step 1 | Step 2 |
|---|---|---|
| To milestone A's report (the export's games equal, fidelity, other decks) | 77 min and more (20:04 UTC to its last run's end, 21:21) | 83 min (08:29 to 09:52 UTC) |
| From the assignment to milestone B's report | 4 h 46 min | about 5 h 30 min (08:29 to 14:00 UTC), 4 h of it milestone B, most of that checks that run one after another |
| Lines of Blood | 2,552 | 984 more, 147 replaced |
| of adapter and bench | 520 | 490 more |
| of tests | 980 | 870 more |
| Reused as it was | | the harness, the trace, the merge, the benchmark, the profile, parity and reach; the shuffle, the board, convoke and the land searches |

- By lines it was 0.4 of step 1, by time as long to milestone A and 1.2 of it in all: what the games do not show (the two counters above, the random decks that show them) took the time, not the writing.
- Three places rest on it that no permanent leaves the battlefield, and have to be written again for a deck in which one does: `Pool.read_as_it_stands` (the board is as it was read if as many permanents are there, tapped as before), `Pool.refresh` (what a source has unspent is counted anew only for the permanents that are out) and `Board.places` (a permanent's place on the board is found by its id, and nothing moves one).
- For broodfire-hatchery the statements beside are some 259 (29% of step 1's 892; zada-hedron-grinder's were 204). What it changes goes deeper into what stands: a rank that is not a whole number in Python (1.5), permanents that leave (fetch lands), creatures that come from the library (the hatch), several combats a turn. **Likely 0.5 to 0.8 of step 1's lines, some 1,300 to 2,000, and as long as this step or up to half longer**, with a few hours of checks at the end that run whole for three decks.

### The tests as handed over

- All goldfish tests at 320 games a deck, both binaries: 1,094 passed in 286.87 s (`goldfish_tests_run11.txt`, 13:55 to 14:00 UTC), after the last edit of source and tests.
- Coverage (`goldfish_coverage_run10.txt`, 13:33 to 13:44 UTC, load 16 to 24, 1,094 passed): 100% of each goldfish file of `adapter/` and `bench/`, but `goldfish_trace.py` 99%, `goldfish_compare.py` 99% and `goldfish_parity.py` 95%, whose missed lines are `--same-as`: its test runs them from another checkout, which is not counted.
- `tests/test_stages.py`: 7 pass and 7 fail, one for each binary of the mana engine, none of which is built where this was written (`goldfish_stages_run1.txt`). Nothing of the mana engine is changed.

Runs that were cut short or replaced:

- `goldfish_random_decks_run2.txt` was stopped by hand after eight minutes: Python was still at one deck, a payment of which has too many ways. Run 3 leaves out a deck that takes Python more than 60 s, and names it.
- `goldfish_tests_run10.txt` (1,091 passed) came before three of the four tests of the adapter's edits.
- The first run of the mutations of the source was stopped at the 45th edit, and gone on with once Python's games were kept from one edit to the next; that and two more until each edit was settled are not kept. `mutations_goldfish_step2_run1.txt` is of the whole list, in one go, on the tests as they stand.

## Step 2, after its first review

2026-12-30, base `068e6d37`, working tree. The binary `zada-3`: `goldfish/`, built with `--lto thin`, sha1 `d2910bcb8afa4c34303e830abed6331c9a4fc851`, 3,578 lines of Blood. It takes the place of `zada-2` (`c51a2fca...`), which is in no commit; what the sections above say of `zada-2` stays as its record. No game, no trace entry and no counter of any accepted table was wrong in `zada-2`: what changed is how much of Python's work is done again.

### Work that `zada-2` left out

It stopped in three places where Python goes on. None is a pass of bookkeeping, so the owner's answer on the policy does not cover them.

| | Python, and `zada-3` | `zada-2` | Times a game: zada-hedron-grinder, anvil-chorus |
|---|---|---|---|
| A combo line's missing pieces | finds out where every one is (7594), then looks for ways to have each | stopped at the first with no way to have it: 312 a game (`goldfish_lines_run2.txt`) | 735 zones, none |
| An assembly line's slots | asks each whether it is open (7687), then makes the library a set (7691), then looks for tutors | made the set as Python does, but stopped at the first open slot with no tutor | 229 slots; 89 slots |
| An instant or a sorcery as it is cast | counts the creatures where the commander is out (10164), copied or not | counted them only for a spell that she copies | 2.8 counts, none |

- **Held to Python's count, game by game**: `goldfish_step2_scripts/searches.py` builds the source with three counters of the trace put to these questions and counts Python's from outside. All 1,600 games of each deck are equal in all three (`goldfish_searches_run1.txt`, `run2`, 14:45 to 14:46 UTC). The same source made to stop early in one of the places differs from Python in 1,364, 1,600 and 1,268 of zada-hedron-grinder's games.
- **What it costs**, 100,000 games, 20 rounds in turn, the whole process, over `zada-2`: zada-hedron-grinder +9.9% instructions (+9.7% to +10.0%), +7.3% cycles, +7.1% CPU time (+3.2% to +10.0%, more in 20 of 20 rounds; `goldfish_pairs_zada_run2.txt`, load 13 to 17). anvil-chorus is below.
- How the library is searched is the port's own (a list gone through, or a set of bits), as the policy lets it be; how often is Python's.

### Every early exit, beside Python's

`goldfish_step2_scripts/exits.py` lists each line in the nine files of a game that has a `return`, `break` or `continue`, an `.any(`, an `&&` or an `||`, whatever stands behind it, with what Python does there, read by hand, and fails on a line with no verdict: 147 (`goldfish_exits_run2.txt`), and the three above, which are none any more. **Corrected:** `goldfish_exits_run1.txt` had 116. Its pattern took an `&&` or an `||` only before a call of some receivers, so 31 lines were not on it, `paid == 0 || augment(...)` (`pool.blood:513`) and `found && !holds.are_free()` (`pool.blood:239`) among them. All 31 have a verdict now, and none of them stops where Python goes on but `pool.blood:239`, whose row was there under `holds.blood:46`.

**A test of the suite holds it**: `test_every_early_exit_has_a_verdict` runs the script on the source, which has to pass, and on the source changed in three places, which has to fail.

**Corrected 2026-12-30: two of the three were not the early stops of `zada-2`.** They were a bare `break` put after a line. `zada-2` had no such line: it had one loop where Python has two, and the exits of the two forms are the same, line by line. With the two loops of `add_supplies` or of `assembly_costs` fused into one (which builds, and gives the same answers in 100,000 games of each deck) the script ended with 0, so the test did not guard what this section said it does (raw output not kept). **Corrected again: the fused forms are not `zada-2`'s functions.** They keep every exit line as it stands now. `zada-2`'s had other exit lines, on which the script failed before too, with no loops listed (raw output not kept); and its `assembly_costs` made the library's set once, at the first open slot, where the fused form makes it at each. Now:

- The script lists every loop too, each `for`, `loop` and `while` by its text, and of each line how far in it is: 147 places, with the verdicts of before, and **132 loops** (`goldfish_exits_run4.txt`): 131 in rows of their own, and `pool.blood:409`, a `while` with an `&&`, which is one of the 147. Counted by the pattern that begins a line, or stands behind `= `, with `for`, `loop` or `while`. (133 stood here, of `goldfish_exits_run3.txt`: 131 and two messages of a refusal with the word "for" in them.) Seven verdicts had no reason beside them; each has one now.
- The test's cases are the two searches fused into one loop, and the creatures counted for a copied spell alone. The script fails on each, and names the line that is gone. It fails on the two functions as `zada-2` had them as well (`goldfish_exits_seen_run1.txt`).
- **What it still does not see**: work moved from one loop into another while both stay, or taken out of one; a refusal, by a `?` (9 lines of `game`, 5 of `deals`) or a `fail` (8 of `deals`), which ends the run and not a search; and what follows. **For work that no list of lines can show, `searches.py` is the guard**: it counts the zones, the slots and the creature counts of every game on both sides.

**What neither sees**: work behind a plain `if` or `match` with none of those words; a range or a list that is shorter than Python's, and a step that is not there at all; where a function of the library stops inside (`contains`, `retain`). `searches.py` stays a script beside it: it builds nine binaries (four until 2026-12-30).

Blood's line, and the exporter's in brackets:

| Verdict | Places | |
|---|---|---|
| Restored | 3 | `lines` `add_supplies` (7594), `assembly_costs` (7687); `game` `copies_of` (10164) |
| Python stops here too | 76 | `game` 119 (6746), 185 (6754), 208 (10682), 213 (10695), 224 (6811), 229 (6813), 240 (10022), 245 (10091), 262 (10094), 271 (10164), 286 (3298), 289 (9976), 290 (10001), 321 (9681), 343 (8876), 344 (9707), 403 (4736), 404 (4738), 411 (4688), 439 (7661), 450 (9447), 455 (9451), 463 (9466), 497 (10570), 499 (10570), 524 (10538); `casts` 12 (5548), 60 (5638), 62 (5638), 67 (5651), 83 (5594), 99 (5647), 101 (5649), 113 (5651); `lines` 95 (6002), 118 (7630), 145 (7341), 151 (7345), 157 (7347), 163 (7350), 182 (7587), 194 (7555), 206 (7575), 215 (7583), 232 (7554), 242 (7611), 246 (7630), 264 (7688), 272 (7697), 276 (7698); `payments` 161 (5322), 164 (5325), 182 (5365); `pool` 83 (7290), 104 (7249), 127 (7107), 240 (5104), 259 (5119), 267 (5119), 276 (5108), 282 (5355), 286 (5113), 332 (5078), 343 (5149), 347 (5151), 358 (5160), 365 (5178), 371 (5180), 383 (5187), 439 (5250), 442 (5265), 483 (5265), 510 (5258), 513 (5261), 515 (5262); `mana` 97 (7336) |
| Nothing is passed over: the least of a sort kept, a comparison's fields, a value | 51 | `game` 137 (6671), 141 (6674), 156 (6722), 160 (6718), 162 (6717), 166 (6725), 226 (6816), 336 (9703), 379 (8209), 405 (4703), 407 (4712), 477 (2932), 542 (10531), 580 (7761); `casts` 123 (5653), 126 (5653), 127 (5653), 128 (5653), 129 (5653), 145 (5656), 176 (6895), 177 (6899), 179 (6897), 188 (6918), 191 (6920), 193 (6925), 194 (6927), 195 (6929), 196 (6931), 197 (6933); `holds` 46 (5119); `payments` 120 (5307), 148 (5305), 170 (5329); `pool` 87 (7295), 101 (7276), 121 (7276), 247 (8848), 312 (5196), 314 (5125), 316 (5126), 318 (5126), 333 (5082); `board` 63 (2922), 201 (4673), 249 (7801); `mana` 34, 60 (5311); `deals` 27, 65, 105 |
| The same question by another structure: a list gone through where Python has a set or a dict | 16 | `game` 518 (10542); `casts` 84 (5594), 139 (5655); `lines` 43 (7523), 96 (6006); `payments` 99 (5305), 117 (5305), 188 (5363); `pool` 133 (10535), 353 (5155), 409 (5174), 412 (5174), 433 (5210), 454 (5271), 469 (5271); `board` 120 (5522) |
| Left out | 3 | `pool` 239 (5104; the question itself is 5119's): where the first cost of every line to keep is nothing, Python asks the pool for it, 0.04 times a game; `board` 164 (4646) and 170 (4641): the lands' types and the legendary creatures listed before `any` stops, in the table below |
| No caller | 1 | `board` 112, a function that nothing uses |

### What the port does not repeat, counted

Elements a game, each counted as the pass takes it from what it goes through, 320 games a deck (`goldfish_step2_scripts/passes.py`; `goldfish_passes_zada-hedron-grinder_run3.txt`, `goldfish_passes_anvil-chorus_run3.txt`; run 2 has the same counts to one place). Python's: the exporter's functions compiled again in memory with a count at every loop, comprehension, `set`, `list`, `sorted` and `sum`. The port's: a counter of the trace put to the loop that does the same, in a build of its own a row. Both must give the exporter's own games. Left out is Python's count less the port's, and nothing where the port's is the larger. **It is an inventory by counts of elements, not a measurement of work**: which loop of the port's stands beside a pass, and that none does, is by reading, and the totals are approximate (below, "The whole account"). It takes the place of step 1's table and of step 2's, whose sizes counted the times a line is run.

| Pass | Exporter | zada-hedron-grinder: Python | the port | left out | anvil-chorus: Python | the port | left out |
|---|---|---|---|---|---|---|---|
| *Over a value that the encoder refuses unless it is empty* | | | | | | | |
| ten kinds of hybrid symbol counted in each cost that is compared | 7317 | 1,026 | none | 1,026 | none | none | none |
| the lands' grants, asked over the permanents for each land that is read | 6966 | 1,044 | none | 1,044 | 1,279 | none | 1,279 |
| board terms, Urza's grant, 'each land is', at each reading of the board | 7130, 7245, 7254 | 621 | none | 621 | 744 | none | 744 |
| 'each land is', as a land that asks for a land type enters | 4614 | 6.6 | none | 6.6 | 6.0 | none | 6.0 |
| the names out, the reducers and the pool's sources, for improvise (for convoke the port has the last too) | 5622, 5623, 5629, 9676 | 802 | none | 802 | 799 | 0.14 | 799 |
| the mana looked through for activations of one colour, at each try of a payment | 5133 | 523 | none | 523 | 409 | none | 409 |
| the groups of the mana that a payment uses, and what of it was fixed | 5277 | 284 | none | 284 | 263 | none | 263 |
| the choices of one-shot sources and of activations, the choice of none alone | 5165, 5166, 5231 | 203 | none | 203 | 145 | none | 145 |
| a reducer's amount of each of six kinds, as a cost is reduced (the port: the generic one) | 5745 | 394 | 65.6 | 328 | 346 | 57.7 | 288 |
| first spells of a turn, creatures' entry triggers, at each cast | 5705, 5706, 5714, 8820 | 186 | none | 186 | 227 | none | 227 |
| mana that ends, landfall, one-shot mana, land fetches, haste, once or twice a turn | 9923, 8247, 8248, 8932, 9118, 10519, 10584 | 509 | none | 509 | 583 | none | 583 |
| one-shot mana again, for what of a pool lasts | 5072 | 23.1 | none | 23.1 | 23.8 | none | 23.8 |
| a combo line with a start piece looked for | 7530 | 262 | none | 262 | none | none | none |
| the pieces of a line in the graveyard counted, for one cast from there | 7595 | 726 | none | 726 | none | none | none |
| the pieces in the hand as a set of their own, for a tutor that is fed | 7591 | 848 | none | 848 | none | none | none |
| a line's pieces as a set, for a card that its ways would take | 7641, 7643 | 140 | none | 140 | none | none | none |
| what fills each slot of an assembly line, for a card that its tutors would take | 7702, 7703, 7704, 7708, 7709, 7712, 7713 | 278 | none | 278 | none | none | none |
| *Kept, sorted or gone through in another way* | | | | | | | |
| the permanents by name, for each pricing of the combo lines | 7523, 7526 | 561 | 278 | 283 | none | none | none |
| the hand as a set, for each pricing of an assembly line | 7686, 7691 | 687 | 349 | 337 | 238 | 119 | 118 |
| the turn's record | 7738, 7739, 7740, 7741, 7743 | 421 | 109 | 313 | 478 | 121 | 357 |
| the attackers of a turn | 2921, 2932, 2943, 2945, 10534, 10559, 10565, 10566, 10571, 10572, 10573, 10576, 10586, 10600, 10754 | 557 | 136 | 422 | 621 | 147 | 474 |
| the mana that a try of a payment may use, listed and sorted, and the rest of it for generic | 5210, 5246, 5252, 5253, 5267, 5270, 5271, 5276 | 3,636 | 3,751 | none | 2,773 | 2,848 | none |
| the pool's mana by its source, for each payment looked for | 5154, 5157, 5160 | 513 | 175 | 338 | 402 | 137 | 266 |
| what a payment uses and what it leaves | 5125, 5126, 5195 | 104 | 49.9 | 54.0 | 100 | 43.9 | 56.4 |
| the board read for mana: who makes some, which, how much of it is new | 7090, 7200, 7243, 7249, 7257, 7293, 7299, 7301, 7302 | 954 | 337 | 617 | 1,096 | 392 | 704 |
| a reference to each permanent that the pool has read | 7308 | 223 | none | 223 | 265 | none | 265 |
| every permanent looked at to tap those that paid | 8845 | 95.6 | 24.7 | 70.9 | 83.1 | 27.4 | 55.6 |
| a pool's sources and taps, listed anew for each pool made (the port: for a pool on trial) | 5029, 5030, 5031 | 317 | 32.1 | 285 | 316 | none | 316 |
| a cost's seven kinds as a tuple, to compare it | 7316 | 718 | none | 718 | none | none | none |
| the hand without its repeats, listed and gone through | 3296, 9974 | 230 | 119 | 111 | 155 | 79.2 | 75.5 |
| the hand listed anew for each land that may be played, the commander's colours as a set | 6833, 6847, 6848 | 173 | none | 173 | 151 | none | 151 |
| a land's colours put together from its mana (the encoder: once) | 4660 | 24.9 | none | 24.9 | 40.1 | none | 40.1 |
| the hand gone through for a mulligan, and for the card to the bottom | 6666, 6669, 6715, 6717 | 29.1 | 14.6 | 14.6 | 24.3 | 12.2 | 12.2 |
| the words of a spell's type line, for a reducer's filter (the encoder: once) | 3403 | 20.1 | none | 20.1 | 26.9 | none | 26.9 |
| what a land that enters asks of the lands or permanents out | 4615, 4641, 4644, 4646 | 8.5 | 2.0 | 6.5 | 14.6 | 3.9 | 10.7 |
| the card that a way uses, as a set of one | 7581, 7621, 7694 | 173 | none | 173 | none | none | none |
| the holds that a payment has to keep | 5109, 5119 | 1.9 | 1.8 | 0.04 | none | none | none |
| the list, made anew, that a loop goes through, beside the loop (added 2026-12-30, run 4) | 5524, 5706, 5714, 8845, 8932, 9118, 9923 | 421 | none | 421 | 582 | none | 582 |
| *A question to the pool, no pass over a dictionary* | | | | | | | |
| whether the pool still pays each cost of a hold, a cost of nothing among them | 5108, 5119 | 2.6 | 2.5 | 0.04 | none | none | none |
| Left out, the passes together: superseded, without the row added | | | | 11,992 | | | 7,696 |
| **Left out, the passes together** (run 4) | | | | **about 12,400** | | | **about 8,300** |
| **and the sums of costs that the encoder makes once** (7619, below; run 4) | | | | **about 6,000** | | | none |

**The whole account** (`goldfish_passes_zada-hedron-grinder_run4.txt`, `goldfish_passes_anvil-chorus_run4.txt`, 17:03 to 17:05 UTC). Each count is exact for its 320 games; which of the four a pass is in is by reading. So the parts are given to two or three figures:

| Elements a game that Python goes through | zada-hedron-grinder | anvil-chorus | How it is told |
|---|---|---|---|
| **Left out** | **18,400** (47%) | **8,300** (46%) | |
| - over a value that the encoder refuses unless it is empty | 7,800 | 4,800 | counted in Python; that the port has no such loop, by reading |
| - kept, sorted or gone through in another way | 4,600 | 3,500 | counted on both sides where the port has a loop for it; which loop, by reading |
| - the sums of costs that the encoder makes once | 6,000 | none | counted in Python: 662 costs, and the eight parts of each |
| **Done differently: the port does other work in its place**, more or less, not counted | **2,200** | **1,000** | by reading |
| - a cost's pips listed, once a question, 72.3 times a game for zada-hedron-grinder; the port lists them at each try of a payment that has mana enough, up to 121.9 | 670 | 490 | |
| - the names out counted once for all reducers; the port goes through the permanents once for each | 540 | 400 | |
| - the lands out, and the library for a land and then those found; the port, every permanent, and the library once | 50 | 120 | |
| - the sums of costs of which the port keeps a running one | 910 | none | |
| The same, element for element | 13,000 | 4,800 | by reading, `SAME` in the script |
| What the port goes through too in the passes of the table above | 5,300 | 3,900 | the rest: counted on both sides, up to Python's count |
| In passes of fewer than 20 elements, which nobody looked at | 150 | 150 | |
| **Together** | 38,978 | 18,127 | counted |

**The list is not claimed to be complete, and no figure of it says what the work would cost**: an element of one pass is not worth one of another.

**Superseded:** what stood here gave 21,507 and 6,366 elements as "in passes that the port makes too". 6,892 of zada-hedron-grinder's are the sums of mana costs, most of which it does not make; 421 and 582 are lists made only to be gone through once more, which it does not make either; and 1,260 and 1,002 are done differently.

**Corrected.** The first count (`goldfish_passes_*_run1.txt`) gave 10,553 and 6,880 left out, from Python's side alone:

- It took for left out what the port does. A payment that has to keep a line's cost asks the pool for it in the port as in Python: 2.57 costs a game in Python and 2.52 in the port, where 2.6 were given as left out. The mana left after a payment's pips is gone through by the port too; it goes through more than Python in a try of a payment.
- It took a pass for the whole of a row where Python has two (4614 and 4615), and it did not see some passes at all (a cost made a tuple), or of a row only some (the attackers, the board read for mana, the names out, the pool's mana by its source).

**Left out and not bookkeeping.** Two sums of mana costs. Put to the owner on 2026-12-30 and accepted the same day; they stay left out:

| | Exporter | zada-hedron-grinder | anvil-chorus |
|---|---|---|---|
| What a way to a combo line's piece costs, added up from its card, its use and its parts. Python does so in the game, for each way that it finds; the encoder does it once, as the tables are made | 7619 | 221 sums of three costs, 5,298 additions | none |
| What the ways chosen so far cost, with the line's cards in the hand. Python adds it up from the first at each step of the search; the port keeps a running sum | 7339, 7637 | 103 sums, 807 additions; 0.2 sums and 4 additions more for a line that lacks nothing | none |

The second is another order of adding, not less of it: the port makes 160 sums of two costs a game for the same, 55 as it takes a way and 105 of the cards in the hand, which it adds up for a line that then lacks a piece too.

Beside them, a question to the pool that is not asked: whether it pays a cost of nothing, 0.04 times a game for zada-hedron-grinder (5119; "5104, 5108" stood here, which are the lines around it). Python's pool answers it before it looks for a payment (5147): no decision, no question of the trace and no counter depends on it. Named to the owner on 2026-12-30 with the other figures, and left out.

**Asked since step 3 (added 2026-12-31)**: a counter shows it, and `broodfire-1` asks as often as Python ("Step 3: broodfire-hatchery's whole game in Blood", What the counters found in the landed port). It was left out 670 times in 250 of zada-hedron-grinder's 10,000 games and 31 times in 30 of anvil-chorus's.

- On step 1's list and done since `zada`: mana as a spell is cast (10137).
- Where the port does more than Python: the permanents gone through once for each reducer, where Python counts the names out once (5521); and all the permanents for the colours of the lands that are out, for each land that may be played, where Python has the lands in a list of their own (6830).
- **What repeating them would cost is not measured.** Step 1's estimate, 10% more CPU time, was of stand-ins, for anvil-chorus, and for less than this list.

### The same checks on the new binary

**Added 2026-12-31: what these checks did not see.** With 23 counts of searches beside the four, `zada-3` differs from Python in two: one search too few, the cost of nothing above, and one too many, the ways to fill a line that lacks nothing, 6,832 calls in 484 of zada-hedron-grinder's 10,000 games. Every record, question and count below stands ("Step 3: broodfire-hatchery's whole game in Blood", What the counters found in the landed port).

| Check | Result | Raw |
|---|---|---|
| Parity and fidelity, the export's 10,000 games of each deck | all records, questions (count and CRC-32) and four counters equal; the games' sha256 `2462abb5...37fcb0` and `5792c86f...ef534ab`, as before | `goldfish_blood_run5.txt`, 14:18 to 14:19 UTC, load 6 |
| The published `goldfish` and `comboAssembly` sections | equal, as JSON text, for each deck | the same |
| The binary's own shuffles, 10,000 games a deck | 143 and 133 figures, each mean within 5 standard errors of Python's | the same |
| Parity and fidelity, 100,000 further games of each deck | all equal | `goldfish_parity_run5` (zada-hedron-grinder), `run6` (anvil-chorus), 14:20 to 14:21 UTC |
| The same 100,000 of zada-hedron-grinder on the patched Python | the pinned Python's records and libraries | `goldfish_parity_patched_run3` |
| 2,400 decks drawn at random off zada-hedron-grinder's tables, ten games each | in 23,960 games of 2,396 every record, digest and count is Python's. The same four of `at_random` as before were not run on either side to the end | `goldfish_random_decks_run4.txt` |
| The exporter's own whole-game tests | 49 pass: 33 on `zada-3`, 16 on `anvil-2` | `goldfish_replayed_run2.txt` |

### anvil-chorus on `zada-3`

100,000 games, 20 rounds in turn, the whole process but for the games' own wall time, over `anvil-2` (`goldfish_pairs_anvil_run3.txt`, load 14.7 to 22.0 as a round starts):

| | `zada-2` | `zada-3` |
|---|---|---|
| Instructions | +1.8% (+1.5% to +1.9%) | +2.6% (+2.3% to +2.8%) |
| Cycles | +2.2% (-6.8% to +14.1%), more in 13 of 20 rounds | +1.3% (-7.8% to +8.9%), more in 15 of 20 |
| CPU time | +3.1% (-5.1% to +15.1%), more in 14 of 20 | +2.0% (-8.1% to +9.4%), more in 16 of 20 |
| The games' wall time | +2.3% (-33% to +52%), more in 12 of 20 | +1.6% (-18% to +11%), more in 12 of 20 |
| Peak memory | +0.9% | +0.6% |

The answers of the three are the same byte for byte. `anvil-2` asked every slot and `zada-2` did not, so `zada-2`'s 1.8% was net of work left out. Each of the three functions as `zada-2` had it, in `zada-3` (`goldfish_ablations_run4.txt`):

| Instructions, over `zada-3` | anvil-chorus | zada-hedron-grinder |
|---|---|---|
| `add_supplies`: where the missing pieces are | none | **-7.8%** |
| `assembly_costs`: the slots asked | -0.9% | -1.3% |
| `copies_of`: the creatures counted | +0.1% | -0.2% |
| all three | -0.3% | -9.0%, which is `zada-2`'s count to 0.3% |

- So most of it is the library gone through for some 420 pieces more a game.
- The library's set is no part of the difference: `zada-2` made it as often as Python does. The sets made where the hand has no tutor for the first open slot, which nothing then reads, are 8% to 9% of the instructions for either deck (`goldfish_ablations_run3.txt`; again, 9.0% and 7.6%, in run 5, with the variant kept in the script): the first thing for the speed step.
- The variants of `goldfish_ablations_run1.txt` give in `zada-3` what they gave in `zada-2`, within 0.3 points (`goldfish_ablations_run2.txt`).

### Where the binary's time goes

`goldfish_profile_run4.txt`, 14:47 to 14:48 UTC, load 26 to 16, as run 3; the listed build, 23,570 samples, beside run 3's of `zada-2`:

| | `zada-3` | `zada-2` |
|---|---|---|
| The assembly lines priced | 26% (25% to 28%) | 28% (26% to 28%) |
| The search for a payment | 20% (19% to 21%) | 22% (21% to 23%) |
| The combo lines priced | 19% (17% to 20%) | 14% (13% to 15%) |
| The board read for mana | 7% (7% to 9%) | 8% (7% to 9%) |
| The zones as sets, for both kinds of line | 5% (5% to 6%) | 5% (5% to 6%) |
| Reductions of a spell's cost | 3% (3% to 3%) | 3% (3% to 4%) |
| The rest of a game | 15% (14% to 17%) | 16% (15% to 17%) |

- Half of the time is what the lines cost (50%).
- Allocations are as they were (`goldfish_allocations_run5.txt`): 5.5 a game after a chunk's first, 1.7 kB, in 35% of the games; the same lists by site.

### The benchmark, run 6

**Added 2026-12-31**: the work of `zada-3` that is timed here is Python's but for the two differences named above, 0.1% of its searches for a payment left out and 0.7% of its searches for a line's ways added. What the later binary takes for this deck: "Step 3: broodfire-hatchery's whole game in Blood", What the third deck costs the two others.

Raw: `goldfish_compare_run6` (`.json` holds every sample), 14:22 to 14:39 UTC, begun at a load of 16, under the 25 that `README.md` asks for. As run 5: zada-hedron-grinder's 10,000 games of the export in 16 chunks, four sides in turn, a warm-up round left out, n = 10 a side and layout; each side let in by its records. Load before a sample: 5 to 31 on one core, 7 to 23 with 16 processes, on 18 cores.

Median (least to most); a multiple is pinned Python over the side, round by round, and the patched Python over it below that.

One core:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 39.52 (34.07 to 47.99) | 29.42 (23.94 to 32.01) | 0.347 (0.302 to 0.365) | 0.390 (0.344 to 0.420) |
| over pinned | | 1.42x (1.25x to 1.61x) | 123x (100x to 135x) | 109x (91x to 120x) |
| over patched | |  | 84x (78x to 94x) | 74x (67x to 86x) |
| End to end, CPU s | 39.52 (34.07 to 47.99) | 29.43 (23.94 to 32.02) | 1.090 (0.953 to 1.260) | 2.652 (2.302 to 2.862) |
| over pinned | | 1.42x (1.25x to 1.61x) | 38x (29x to 44x) | 16x (13x to 18x) |
| over patched | |  | 26x (23x to 29x) | 11x (10x to 12x) |
| End to end, wall s | 40.63 (34.14 to 50.69) | 30.61 (23.98 to 33.98) | 1.130 (0.953 to 1.362) | 2.735 (2.305 to 3.088) |
| over pinned | | 1.44x (1.21x to 1.65x) | 38x (27x to 44x) | 16x (12x to 18x) |
| over patched | |  | 26x (22x to 30x) | 11x (10x to 13x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 68.3 (63.6 to 73.6) | 66.5 (64.4 to 72.6) | 108.5 (104.9 to 111.7) | 175.5 (172.5 to 177.8) |
| over pinned | | 1.0x (-1.1x to 1.1x) | -1.6x (-1.7x to -1.5x) | -2.6x (-2.8x to -2.4x) |
| over patched | |  | -1.6x (-1.7x to -1.5x) | -2.7x (-2.8x to -2.4x) |
| Peak memory of what plays, MiB | 56.1 (50.1 to 58.2) | 56.2 (50.3 to 58.5) | 9.9 (9.3 to 10.8) | 41.3 (40.5 to 42.1) |
| over pinned | | 1.0x (-1.2x to 1.1x) | 5.5x (4.9x to 6.2x) | 1.4x (1.2x to 1.4x) |
| over patched | |  | 5.6x (5.0x to 6.2x) | 1.4x (1.2x to 1.4x) |

16 processes, a chunk each:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 49.98 (48.25 to 52.05) | 35.12 (33.78 to 38.10) | 0.380 (0.351 to 0.441) | 0.417 (0.385 to 0.471) |
| over pinned | | 1.41x (1.31x to 1.44x) | 130x (118x to 141x) | 120x (106x to 128x) |
| over patched | |  | 96x (83x to 100x) | 85x (77x to 91x) |
| End to end, CPU s | 49.99 (48.26 to 52.06) | 35.13 (33.78 to 38.10) | 1.617 (1.525 to 1.982) | 3.176 (2.924 to 3.405) |
| over pinned | | 1.41x (1.31x to 1.44x) | 30x (26x to 33x) | 16x (14x to 17x) |
| over patched | |  | 22x (18x to 23x) | 11x (10x to 12x) |
| End to end, wall s | 4.11 (3.71 to 4.59) | 2.92 (2.51 to 3.73) | 1.244 (1.176 to 1.673) | 2.793 (2.528 to 3.042) |
| over pinned | | 1.43x (1.0x to 1.66x) | 3.2x (2.4x to 3.9x) | 1.55x (1.29x to 1.79x) |
| over patched | |  | 2.3x (1.56x to 2.7x) | 1.07x (-1.20x to 1.30x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 754.6 (717.7 to 755.6) | 751.4 (690.5 to 752.8) | 145.5 (142.8 to 149.1) | 205.8 (190.8 to 210.6) |
| over pinned | | 1.0x (1.0x to 1.1x) | 5.2x (4.8x to 5.3x) | 3.7x (3.4x to 3.9x) |
| over patched | |  | 5.2x (4.7x to 5.3x) | 3.6x (3.4x to 3.9x) |
| Peak memory of what plays, MiB, added, an upper bound | 689.4 (669.7 to 690.5) | 685.6 (640.2 to 687.7) | 52.0 (51.5 to 53.2) | 79.8 (78.9 to 82.3) |
| over pinned | | 1.0x (1.0x to 1.1x) | 13x (13x to 13x) | 8.6x (8.3x to 8.7x) |
| over patched | |  | 13x (12x to 13x) | 8.6x (8.1x to 8.7x) |

**Wall time is given with the load.** Measured: over pinned Python the ratio is higher in the loaded rounds with 16 processes, in both runs, and on one core in run 6, not on one core in run 5. That the load is the cause is inferred. One rule for every layout and run: a round is quiet where every sample of it, all four sides', was taken at a 1-minute load under 18, the machine's cores. End to end (`goldfish_step2_scripts/quiet.py`, `goldfish_quiet_rounds_run1.txt`), over pinned Python and over patched Python:

| Run, layout | Rounds | Load before their samples | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| **Run 6, `zada-3`, one core** | **8 quiet** | 4.9 to 15.4 | **36x (27x to 41x), 25x (22x to 27x)** | 15x (12x to 17x), 11x (10x to 11x) |
| | 2 not | 11 to 31 | 44x (43x to 44x), 29x (28x to 30x) | 18x (18x to 18x), 12x (11x to 13x) |
| **Run 6, 16 processes** | **4 quiet** | 6.8 to 16.7 | **3.0x (2.7x to 3.6x), 2.4x (2.2x to 2.7x)** | 1.46x (1.32x to 1.59x), 1.18x (-1.08x to 1.30x) |
| | 6 not | 17.5 to 23.3 | 3.2x (2.4x to 3.9x), 2.3x (1.6x to 2.6x) | 1.57x (1.29x to 1.79x), 1.07x (-1.20x to 1.14x) |
| Run 5, `zada-2`, one core | 6 quiet | 5.9 to 16.5 | 37x (27x to 51x), 26x (21x to 30x) | 15x (12x to 22x), 10x (9x to 13x) |
| | 4 not | 9.2 to 24.9 | 34x (23x to 66x), 26x (20x to 29x) | 16x (12x to 27x), 11x (10x to 13x) |
| Run 5, 16 processes | 2 quiet | 7.2 to 11.8 | 2.8x and 4.0x, 2.6x and 2.8x | 1.30x and 2.00x, 1.21x and 1.40x |
| | 8 not | 16.9 to 42.9 | 5.2x (3.6x to 8.4x), 3.75x (3.1x to 4.7x) | 2.45x (1.65x to 4.2x), 1.75x (1.45x to 2.1x) |

**Corrected:** the table here had groups of another size for each layout, "the six quietest" rounds and "the four quietest", by no rule.

Run 5 is an exception to the README's rule that a timed run starts at a load under 25: its load was 31.4 as it was started.

### Which figure to quote for this deck, on `zada-3`

Less CPU time, by the median of ten pairs, beside run 5's:

| | Over pinned Python | Over patched Python | Run 5, `zada-2` |
|---|---|---|---|
| **The engine on the same games** (Python's own libraries, read from the request), one core | **109x** | **74x** | 107x and 77x |
| the same, 16 processes | 120x | 85x | 118x and 86x |
| The engine as an export would run it (its own shuffles: other games off the same seeds), one core | 123x | 84x | 126x and 88x |
| the same, 16 processes | 130x | 96x | 134x and 95x |
| End to end as an export would run it, one core | 38x | 26x | 37x and 27x |
| the same, 16 processes | 30x | 22x | 28x and 20x |

- **Like for like is the first row**: 39.52 s of Python's CPU time against 0.390 s.
- **What the restored work costs is measured by the pair in turn, above: +7.1% CPU time, `zada-3` over `zada-2`.** Runs 5 and 6 do not measure it. On one core Blood's CPU time went from 0.352 s to 0.390 s and pinned Python's from 36.2 s to 39.5 s, so the ratio hardly moved. With 16 processes neither rose: Blood 0.419 s and 0.417 s, pinned Python 51.0 s and 50.0 s, at loads of 7 to 43 in run 5 and 7 to 23 in run 6. That the quieter machine hides the added work there is inferred.
- **One process is the better layout**: 1.13 s of wall time on one core against 1.24 s with 16 processes, by the medians, and 33% less CPU time.
- Most of what is left is Python's: 69% of Blood's end-to-end CPU time on one core (68% to 71%), 77% with 16 processes; on Python's games 85% and 87%.
- **Memory is worse on one core**: 1.6x that of either Python by the median, up to 1.7x in a round; with 16 processes 5.2x less by the median. Both are upper bounds of what is held at once: the peaks of the processes added.

### Reach, corrected

The tests' games of Python counted again with the tests of this section (`goldfish_reach_tests_run6`, 15:23 to 15:32 UTC), and the reasons gone through again for two mistakes of the same kind: a word of a type line that the encoder lets pass, and a count that can be nothing (`goldfish_reach_left_run5.txt`):

- **An outcome that was called impossible is reachable**: a card that is no permanent, targets a creature alone and is neither an instant nor a sorcery (10006, 10007). The encoder takes such a set-up, and the commander copies no such card. A built case has it, Expedite with the type line "Kindred": Python plays other games with it than with "Sorcery", and the binary plays them too (`test_a_card_that_targets_a_creature_and_is_no_instant_or_sorcery`; `zada-2` had it right as well, since the encoder asks both words).
- **Three were called impossible for a wrong reason**, that the way to tap nothing for a spell is always there: a white creature that pays the {W} of a convoke cost takes that way out. What holds is that of the ways one is within no other, so one is always given (5653, 9703); and that the way that taps nothing is put into the list before the list is gone through (5644).
- **Three were filed under what is refused, and are impossible for an accepted table and a refused one alike**: the mana looked through is never none (5133), one count of one-shot sources at least is tried, and with all of them the mana pays, as was just asked (5165, 5180), and there is always one choice of no activation (5231).
- **A fourth has two reasons, and stays refused** (5166, the choices of so many one-shot sources; `goldfish_reach_left_run4.txt` called it impossible, by the first alone). That there is no choice is impossible. That every choice is tried and none pays is not: with a land and a one-shot source that has to pay, the choice of none ends so and the choice of one pays, which `goldfish_step2_scripts/once.py` counts in Python's own pool (`goldfish_reach_once_run1.txt`). What keeps it out is that the encoder refuses every card with one-shot mana, the only mana of rank 2. The other loop with a missing "exhausted" that was called impossible is (5172: with every creature the mana pays, as was just asked).
- The other reasons hold as they stand.

| Why, of the conditions that never take one of their outcomes | Before | Now |
|---|---|---|
| a value of a card, a land's entry or a cost that is refused | 119 | 116 |
| another engine, a held activation, combat modifiers, haste sources: refused | 104 | 104 |
| a reducer of another kind: refused | 37 | 37 |
| a combo or assembly line of a kind that is refused, or with no piece | 19 | 19 |
| impossible | 50 | 51 |
| **Together**, none unexplained | 329 | **327** |

### Refusals and bounds, held more closely

- **A way by a bargain is refused twice**: a delivery of the exporter's with `route="bargain"` and `kinds=("bargain",)` by the encoder, by the name of the field, each field by itself (`LINES_REFUSED`), and the same two words on the wire by the binary (`LINE_FAULTS`), where only a value 1 was tried before.
- **The bounds are worked out by hand now**, not by the function that they check (`test_a_deck_at_the_bound_of_a_games_sums`): 5 for the dearest card, 19 for the rest of a line and 2,147,483,623 for its first piece; 1 + 100 + 2,147,483,546 for tokens made once; and, new, a card that makes tokens and is copied: 101 + 101 x 21,262,213, where one token more is 101 more. A deck at each is played as Python plays it, one past it is refused with the sum in the refusal.
- **The end of the binary is held to its status and its words**: a line of 2^31 and one of 2^32 - 1 mana is asked for by that sum, one of 2^32 ends with status 101, nothing on stdout, and `blood trap: integer_overflow in goldfish:goldfish.Cost.plus` first on stderr.
- `sort_by` on more than sixteen equal keys: twenty-six tutors for one card, ten for two mana and sixteen for three, mixed, and twenty attackers of one kind keep their order (`test_ways_and_mana_of_equal_order_keep_the_order_they_were_in`). An unstable sort fails it in both places (below).

### Violating cases

All 276 edits of the source of `zada-3`, at 320 games a deck (`mutations_goldfish_step2_run8.txt`, 16:06 to 16:19 UTC, `goldfish_step2_scripts/edits.py`), and all 37 of the adapter and the bench (`mutations_goldfish_step2_run9.txt`, 16:19 to 16:53 UTC). An edit counts as shown only by a failed assertion of a test; what else ends a test is told apart by a plugin of pytest (`outcome.py`), and a test that was not collected, or whose fixture failed, shows nothing. The controls, no edit, pass.

| | The source, 276 | The adapter and the bench, 37 |
|---|---|---|
| A test's assertion fails | **258** | **36** (37 stood here) |
| Only an assertion of the harness fails, which a test calls | 0 | 1 (0 stood here) |
| No assertion fails, and a test that ran is ended by an error: of the harness, which refuses the binary's answer, or of the binary | 8 | 0 |
| Only modules that are not collected or fixtures that fail: the edit is shown by nothing (0: there was no such edit) | 0 | 0 |
| No test fails, of those run: the test that reads the source's exits is left out (below) | 10 | 0 |

- **The one by the harness** (corrected 2026-12-30): edit 28 is stopped in `bench/goldfish_fields.py`, whose tables refuse to have a field read that they do not hold, before the test compares a game. `outcome.py` took every `AssertionError` of a test's run for the test's own; it goes by the file that raises it now. Run again, the edit is told so (`mutations_goldfish_step2_run10.txt`). The other 36, and the 258, are the tests' own by what their lines say; they were not run again. The new `outcome.py` tells the control, edit 16 and edit 23 as run 8 did (`mutations_goldfish_step2_run11.txt`).
- **The 8 by an error**: 49, 50 and 51 give an answer whose figures do not agree with one another, which the adapter's reader refuses; 92 gives a turn 0 that the answer may not have; 97 names one chunk sixteen times on stderr; with 23 and 24 the binary asks for a library more or less than the request holds, and refuses it; with 104 it stops on an assertion of its own.
- **Two orders fail only since the tests of this section**: 192 and 241, the order of a line's ways and of the kinds of mana, unstable, on the lists of more than sixteen, mixed. So do 275 and 276, `Cost.plus` that wraps past 2^32, and one that stops at 2^31 - 1.
- **The ten that no game shows**: 103, 108, 126, 167, 181, 194, 249 and 259 for the reason given in step 2's table; 153, its 154 there; and 155, the creatures counted for a permanent too as it is cast, which gives none all the same, and no counter of the trace counts it.
- **Five of the ten change the work done, not only its order or a value that nothing reads** (added 2026-12-30): 153 and 155 count creatures where Python does not, 167 asks who stays home with nothing held, 194 goes on over a piece that no way supplies, 249 goes on with a search that finds nothing. The games are equal because the work has no result, and no counter of the trace sees it: this is the limit of the early exits' list above, not a proof that the edits are equal. Two checks beside the games see four of them:

| Edit | What it changes | `searches.py`, by count, 1,600 games of zada-hedron-grinder (`goldfish_searches_run3.txt`) | `test_every_early_exit_has_a_verdict`, by the text of the line (`goldfish_exits_seen_run1.txt`) |
|---|---|---|---|
| 153 | creatures counted for a spell cast without the commander out | **yes**: the creature counts differ in 703 | yes |
| 155 | creatures counted for a card that is no instant or sorcery | **yes**: the creature counts differ in 1,550 | yes |
| 167 | with nothing held, the attackers' list copied and `loses_hold` called once more, which ends at once | no | yes |
| 194 | a line gone on with past a piece that nothing gives haste, or that nothing supplies: so its missing pieces are looked for where Python has given the line up | **yes**: the zones differ in 1,545 | yes |
| 249 | the walk over the payments gone on with where the kinds left hold too little mana | no | **no** |

So **249 escapes both**, and 167 is held by its text alone: the same work written in other words, with a verdict, would pass. `mutate.py` leaves the test of the text out, as it fails on any edit of a listed line, whatever the edit does; of the other five of the ten it fails on 181 (its line) and passes 103, 108, 126 and 259. ("Nothing guards the work that these two change" stood here, which was wrong for 167.)

**Corrected.** What stood here was wrong in three points:

- **32 of 33 failures of two edits were no failures of a test.** In run 6 the edits 32 and 33, a bargain let in as a route and as a kind, dropped the field from the tables, and the way back from the tables to Python's set-up then had none to give, so test modules were not collected. The two put the field's constant back in the set-up now. The same was so for edit 3 in run 3, which is mended in the same way. In run 9 each of the three fails at an assertion.
- **The lines of the 200 edits not run again were not all as in run 1.** 156 and 157 change the count of `copies_of`, which was written anew (`game.blood:274`), and 134 and 135 lie in `Tables.of`, which had changed. All 276 were run on `zada-3`'s source now; these four fail at an assertion.
- In step 2's section "255 fail" adds three kinds: 239 at an assertion, 9 as the binary refuses or stops, 7 as the adapter refuses. Only the first is a test that shows the edit; of the other 16, eight are the eight above, seven fail at an assertion too now that a run goes on past an error, and one is of a line written anew since.

Run 5 had 76 of the edits and the control: 64 failed, 11 and the control passed, and 206 was not built, for a slip in its own text (corrected 2026-12-30: "66 failed" stood here). Run 7 had the control and three of those again, 192, 206 and 241, on the tests of this section: the three fail. Run 6 had 13 of the adapter's.

### Scripts that took a folder away

`mutate.py`, `replayed.py` and `ablations.py` of `goldfish_step2_scripts/` deleted a folder that the caller named, and `mutate.py` read games that an earlier run had kept there. Each script makes a temporary folder of its own now and takes only that away, and reads no game that the run did not play itself; `allocs.sh`, `profile.sh` and `python_edits.py` too. Their commands in the raw files of before name the folder that they were given. The scripts kept with step 1 (`goldfish_profile_run2/scripts/` and the four folders of stage 1's profiles) were read for the same: none deletes a folder or reads a kept game; two write into a folder that the caller calls empty, over files of the same names.

**Corrected.** Those two were `allocs.sh` and `profile.sh` of `goldfish_profile_run2/scripts/`, and `request.py` there and in `goldfish_step2_scripts/` wrote over a file that was there. `prof.py`, in both, put a deck's name into a path as it was given, so `../name` left the new folder, and took the sampler's file away without a look at how the sampler had ended. Now, in both folders: a deck is one that the repository has; an output that is there is refused (`open(..., "x")`, `set -o noclobber`); what is made on the way lies in a temporary folder of the script's own; and a sampler that fails, or writes nothing, stops the script. Each was seen: an output that is there, `../../escaped` for a deck, and `false` for the sampler. The four shell scripts were run to their end on `zada-3`'s source (raw output not kept). `allocs.sh` and `profile.sh` of step 1 take one argument less than their raw files say.

**Further, 2026-12-30.** Both `prof.py` held the deck, the binary's end and the sampler's by `assert`, which `python -O` takes out, and opened `runs.jsonl` anew for each run, to add to it. They stop with a message now, and make that file once, as a new one. Under `python -O` a deck of no such name and a sampler that fails each stop them, and both were run to their end (raw output not kept). Both `profile.sh` make their folder OUT, and stop if it is there. `outcome.py` cut a message to 200 characters before the machine's paths were taken out, so the start of one was left in a line of `mutations_goldfish_step2_run8.txt`: the path goes first now, in the compiler's messages too, and that line is mended, as its header says. No other raw file of the step has such a path; `mutations_goldfish_step0_run5.txt` and `run7.txt` were read for the same and have none.

### The tests as handed over, on `zada-3`

| | Result | Raw |
|---|---|---|
| `tests/test_goldfish_blood.py` alone, after the last edit | 706 passed in 161 s | `goldfish_tests_run15.txt`, 2026-12-30, 17:23 to 17:25 UTC, load 19 to 24 |
| **The folder's suite, at 320 games** | **1,111 passed in 306 s** | `goldfish_tests_run14.txt`, 2026-12-30, 17:09 to 17:15 UTC, load 32 to 14. `searches.py` was saved six seconds after it began: no test uses that script, so the run stands. After it only `exits.py`, `python_edits.py`, `searches.py`'s heading, a comment in `tests/test_goldfish_blood.py` and the new `seen.py` were changed, and the row above ran since |
| The same before the last five cases | 1,106 passed in 284 s | `goldfish_tests_run12.txt`, 15:34 to 15:38 UTC, load 8 to 9 |
| The folder's suite, at 320 games | 1,111 passed in 349 s | `goldfish_tests_run13.txt`, 16:25 to 16:31 UTC, load 13 to 17 |
| The exporter's whole-game tests with the port behind them, at 10,000 games | 49 passed | `goldfish_replayed_run2.txt` |
| Coverage of the `goldfish_*` Python, line by line, the suite as it was before its last five cases (1,106 passed); the Python that it covers has not changed since | 95% to 100% a file: `goldfish_parity.py` 95%, `goldfish_compare.py` and `goldfish_trace.py` 99%, the other nine 100% | `goldfish_coverage_run11.txt` |

Seven of the coverage run's data files, of processes that a side started, could not be read back, as nine in run 10 and seven in run 9: what they covered is missing from the count, so it can only be too low.

### Step 2 applied to the work branch

2026-12-30, step 2 applied to commit `068e6d37`, which has step 1 in it. Source, adapter, scripts and tests are as handed over.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| `zada-3` built three times, 17:43 UTC | in place, from another folder into another, and with an empty cache: `d2910bcb8afa4c34303e830abed6331c9a4fc851`, the listed one, 697,509 bytes. `blood check` and `blood lint` find nothing (17:27, raw output not kept) | 10 s, all three | 47 before, 48 after | `goldfish_builds_d2910bcb_run1.txt` |
| Quick, every test file, the mana engine's and the goldfish's, the seven binaries, `anvil-2` and `zada-3`, 320 games a deck, 17:28 to 17:42 UTC | 3,149 passed: the mana engine's 2,038 and the goldfish's 1,111, `test_every_early_exit_has_a_verdict` among them | 866.32 s | 27 before, 49 after | `goldfish_quick_all_labels_run3.txt` |
| `searches.py`, 1,600 games of zada-hedron-grinder, 17:43 to 17:44 UTC | zones, slots and creature counts equal to Python's in every game; each of the three early stops shows, and of the five edits 153, 155 and 194, as in run 3 | 88 s | 48 before, 32 after | `goldfish_searches_run4.txt` |
| The same of anvil-chorus, 17:44 to 17:45 UTC | equal in every game; of the early stops and the edits, the stop at the slots and 155 show, since the deck has no combo line and no copied spell | 59 s | 32 before, 34 after | `goldfish_searches_run5.txt` |
| `test_goldfish_blood.py` and `test_stages.py` at 320 games on the state as committed, 17:54 to 17:58 UTC | 720 passed | 236.42 s | 10 before | not kept |
| Rebuild from the commit, 17:58 UTC: `goldfish/` of `0d4fe4a6` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `d2910bcb8afa4c34303e830abed6331c9a4fc851`, the one measured; the entry's commit is then written in | | 42 at 17:58 | not kept |

- **Not run again here**: parity on the export's 10,000 games and on the 100,000 further ones, the patched Python's, the separate campaign of 2,400 random decks (the suite above draws its own, 40 of each kind for each binary and deck, and five picked by seed), the mutations, the coverage, the reach, the profile and every benchmark. Their figures are those of the runs above, on a binary of the same sha1.
- The suite's time is no measure of speed: other work on the machine took its load from 27 to 49 meanwhile.

## Step 3: broodfire-hatchery's whole game in Blood

2026-12-30 and 31, base `2a119942`, working tree, Blood 0.0.26. The binary `broodfire-1` of `adapter/goldfish_run.py`: `goldfish/`, built with `--lto thin`, sha1 `b3c180ee7284ba12450292627904bee97ebc2d31`, 4,866 lines of Blood (3,578 in `zada-3`: 1,529 written, 241 taken out). It plays all three decks. One core; no threads. The policy of step 1 holds, with the owner's two answers of 2026-12-30 on step 2: equal in every decision, payment trace and count of work; no pass that only keeps a dictionary; a sum may be made once or kept as it grows; no search, scan or count of Python's is left out because its answer is already known. **Corrected 2026-12-31:** `broodfire-1`, which this section is about, left six searches out where their answer was known, and made one that Python does not; no record, question or count of its own showed it. `broodfire-2` makes them as Python does: "Step 3, after its first review" below, which has its figures.

What the deck needs beside the other two: fetch lands, so permanents that leave the battlefield; mana whose {T} the turn has another use for, spent late (High Market); a hybrid symbol, {R/G}; a creature only at a devotion (Xenagos, God of Revels); a cost that falls by our greatest power, and counters and cards as creatures enter (The Great Henge); a commander who makes Eggs that hatch creatures out of the library; what gives haste, by a card and by a pair of cards; up to four combats a turn, what doubles power in one, and one more combat for {3}{R}{R}.

### What it adds and changes

| | Where | What |
|---|---|---|
| `Searches` | `adapter/goldfish_trace.py`, `goldfish/trace.blood` | 23 counts of work, in each game's answer beside the four of step 1. An answer without them is that of a binary from before (`LEFT_OUT`, `goldfish_run.as_counted_by`). **Corrected 2026-12-31:** 44 in `broodfire-2` |
| `Crack`, `God`, `Symbols`, `EntryTriggers`, `HasteSources`, `HatchEngine`, `CombatModifiers`; `reserves`, `greatest_power`, `powers`; {R/G} as a seventh kind of `Cost` | `adapter/goldfish_tables.py`, `goldfish/wire.blood`, `tables.blood` | The tables of the deck. A field that says nothing is not sent (`LEFT_OUT`), so a request of the other two decks is what it was |
| `Board.leave` | `goldfish/board.blood` | The one way off the battlefield: it moves the places after the one that left, so an id still finds its permanent. **Corrected 2026-12-31:** no game ran the moving, and nothing tested it. In `broodfire-2` it is `Board.leave_last`, which takes the last permanent off and refuses another; what moves the places comes with its test, when a deck needs a permanent to leave from the middle |
| `Source.as_it_is`, `Pool.read_as_it_stands` | `goldfish/pool.blood` | The board is as the pool read it if each permanent is the one it was, tapped as before, of the same combat value and attacking from the same turn: Python's `board_key`. Step 2 could compare the count and the taps alone, since nothing left and nothing grew |
| The rank of a source, twice Python's | `goldfish/pool.blood` | 1.5, kept back, is a whole number so |
| `Eggs`, `hatch.blood`; `combat.blood` | `goldfish/` | The commander's engine, and the combats of a turn, moved out of `game.blood` |
| `Game.find_holds(cast, held)` | `goldfish/game.blood` | The lines to keep payable, and an ability's cost beside them, joined as Python's `held_reach` joins them |

### The plan's list

| | Check | Result | Raw |
|---|---|---|---|
| 1 | Parity: the export's 10,000 games and 100,000 further ones, 176 chunks of 625 off the seeds 14599011 to 14599186 | 110,000 of 110,000 records equal, for each of the three decks | `goldfish_parity_step3_broodfire-hatchery_run4`, `_zada-hedron-grinder_run4`, `_anvil-chorus_run4`, 2026-12-31, 02:02 to 02:05 UTC |
| 1 | broodfire-hatchery on the patched Python: the 100,000 further games; the 10,000 are checked again as the benchmark begins | records and libraries are the pinned Python's | `goldfish_parity_step3_patched_run2` against `goldfish_parity_step3_further_run1`, 01:38 to 01:39 UTC |
| 2 | Fidelity: questions (count and CRC-32), the four counts of step 1 and the 23 new ones, game by game | equal in all 330,000 | the first row |
| 3 | The published `goldfish` and `comboAssembly` sections | equal, as JSON text, for each deck | `goldfish_published_step3_run3.txt`, 02:05 to 02:08 UTC |
| 4 | Reach | below | `goldfish_reach_tests_step3_run1`, `goldfish_reach_left_step3_run1.txt` |
| 5 | The binary's own shuffles, 10,000 games a deck | 143 figures of broodfire-hatchery and zada-hedron-grinder and 133 of anvil-chorus, each mean within 5 standard errors of Python's | `goldfish_published_step3_run3.txt` |
| 6 | The exporter's own whole-game tests on the binary's games, with the two that play 4,500 games | 96 passed: 47 tests, on each binary that plays what they need | `goldfish_replayed_step3_run2.txt` |
| 7 | Refusals | below | `goldfish_tests_step3_run1.txt` |
| 8 | Fields that do not vary | none over the 110,000, below | the first row |
| 9 | An edit for each order-sensitive place | below | `mutations_goldfish_step3_run1.txt` |

- Work of broodfire-hatchery's 10,000 games: 888,024 questions, 1,378,690 searches, 969,850 pool readings, 350,017 pricings of a combo line, 686,695 of an assembly line; the 23 others are in the table below.
- The games' sha256, in play order, each as its answer's JSON: `d10d62d8...a41074dd` (broodfire-hatchery), `0dd27cfb...bbae6d0b` (zada-hedron-grinder), `abc0cb39...ed22b115` (anvil-chorus). The last two are not step 2's, since an answer holds the 23 counts now. The binary before the listed one gave the same three.

### What the counters found in the landed port

The counters were put into the source of `zada-3` first. **In two places it did not do Python's work.** No record, no question, no digest and none of the old four counters differs in any game: `goldfish_step3_scripts/counted.py` puts each form back into today's source, one at a time, and holds the export's 10,000 games to Python's (`goldfish_counted_step3_zada-hedron-grinder_run2.txt`, `goldfish_counted_step3_anvil-chorus_run2.txt`).

| | `zada-3` | Python | The counter that shows it | zada-hedron-grinder, 10,000 games | anvil-chorus |
|---|---|---|---|---|---|
| **One search too few.** A payment that has only lines of no cost to keep | `Pool.pay`, `pool.blood:239` there: `found && !holds.are_free()`, so the pool that is left was not asked for their costs | asks it for each, a cost of nothing among them (5104, 5119; `_allocate`, 5139) | `allocate` | 670 less, in 250 games, of 711,975: -0.09% | 31 less, in 30 games, of 585,390: -0.005% |
| **One search too many.** A combo line whose pieces are all there, or an assembly line that is assembled | `Lacking.cheapest`, `lines.blood:128` there, went into the search for ways with nothing to look for: one call, which gives the cost back | gives the cost and makes no search (7636, 7689) | `payable_assignments_search` | 6,832 more, in 484 games, beside 931,978: +0.73% | 124 more, in 33 games, beside none |

- **The first is the zero-cost question** that step 2 told the owner of as left out, "0.04 times a game" ("What the port does not repeat, counted", over 320 games; 0.07 times over the 10,000). It is done as Python does now, so nothing of it is left out.
- **What it means for step 2's figures.** `zada-3`'s games, questions and four counters stand: no decision was wrong. Its times are of a hair less work in one place and a hair more in another. What either costs was not measured by itself. 670 searches of a cost of nothing end before the pool is looked at (5151), and 6,832 calls find nothing to choose.
- **A third difference was reported with milestone A (the step's first part: the export's games equal) as latent in `zada-3`. That was wrong**: the binary of `zada-3` makes that search, for the best land in the library, as often as Python. What was missed was a count of it in the first build with counters, where a search that finds no land returned before it was counted.

### The counters

**The rule** (docstring of `adapter/goldfish_trace.py`) as it was for `broodfire-1`: a search, a scan or a count of the game's zones, board, lines or payments is counted (1) where Python makes it also when what the game has already found out says what it will give, or when nothing uses it, and (2) where how often it is made follows from none of the record, the questions and the other counters. Python's side is its own code: the interpreter reports each entry of the functions named, and for `open_slot` each time a word of a condition is read (`sys.monitoring`), so nothing of the exporter is changed or wrapped.

**Corrected 2026-12-31: the second half of the rule was wrong.** That the number follows from another counter says nothing of a port that leaves the search out and adds to the other counter all the same. The rule has one part now, the first, and each such search has a counter of its own, 44 in all; three of the 23 below added two functions up, so that one too few and one too many would have cancelled, and are two each now ("Step 3, after its first review").

| Counter | Exporter's lines | broodfire-hatchery | zada-hedron-grinder | anvil-chorus |
|---|---|---|---|---|
| `should_goldfish_mulligan` | 6660, asked in 6746 | 15,005 | 18,045 | 15,518 |
| `land_play_score` | 6820 | 159,211 | 177,792 | 181,908 |
| `choose_best_land_index` | 4676 | 23,975 | 0 | 6,420 |
| `crack_target` | 6777 | 19,982 | 0 | 0 |
| `spell_cost_reduction` | 5495 | 769,908 | 653,497 | 585,169 |
| `tap_payments` | 5602 | 769,908 | 653,497 | 585,169 |
| `allocate` | 5139 | 983,345 | 711,975 | 585,390 |
| `plain_payable` | 5386 | 199 | 56 | 0 |
| `payable_assignments_search` | 7338 | 48 | 931,978 | 0 |
| `card_zone` | 5983 | 409,649 | 7,339,841 | 0 |
| `open_slot` | 7687 | 1,373,390 | 2,279,568 | 890,061 |
| `count_creature_permanents` | 8365, asked in 10169 | 0 | 28,212 | 0 |
| `held_reach_walk` | 10537 (`held_reach`), 5321 (`walk`) | 119,476 | 102,808 | 100,033 |
| `devotion_to` | 4824 | 881 | 0 | 0 |
| `self_reduction` | 5668 | 12,340 | 0 | 0 |
| `entry_trigger_times` | 8803 | 16,092 | 0 | 0 |
| `haste_active` | 8723 (`static_haste_active`), 8736 (`team_haste_active`) | 505,664 | 0 | 0 |
| `ability_holds` | 9398 (`engine_hold_cost`), 9417 (`assault_hold`) | 123,183 | 110,013 | 92,019 |
| `hatch_engine_state` | 9361 | 190,355 | 0 | 0 |
| `hatch_egg_multiplier` | 8783 | 41,455 | 0 | 0 |
| `hatch_from_library` | 8748 | 82,756 | 0 | 0 |
| `run_combat_phase_hatches` | 9313 | 21,912 | 0 | 0 |
| `combat_phase_damage` | 2935 | 121,912 | 100,000 | 100,000 |

Calls over the export's 10,000 games (`goldfish_totals_step3_run1.txt`); the binary's are the same in every game of every parity run below.

- **Edit 249 of step 2, which escaped every check, is seen now**: a walk over the payments that goes on where too little mana is left is 70 calls more in 21 games of zada-hedron-grinder, 896 in 55 of broodfire-hatchery. So are 167 (every game), 153 and 155 (`counted.py`).
- **What is not counted**: `creature_entry_triggers`' look over the board as a creature enters (8821), whose number follows from the casts and the hatches (**Corrected 2026-12-31:** it is counted now, and so are 18 more); how far a search goes inside one call (which land, which card of the library, which atom first: the exits' list and the reach hold that); and every pass that only keeps a dictionary, in the inventory below. A step that both leave out of a call that both count is seen by none of these.
- **They stay in the timed binary**: one binary for the three decks. The Python that is timed counts nothing. What counting costs is Blood's in every comparison with Python below. It was measured in instructions alone, on 100,000 games of the binary's own shuffles on one core: +0.6% for broodfire-hatchery, +0.4 to +0.6% for anvil-chorus and +0.9 to +1.2% for zada-hedron-grinder ("What the third deck costs the two others").

### The assignment search

The search for the ways to fill what a line lacks (`payable_assignments`, 7318 to 7352) is nearly idle in this deck: no tutor finds a piece of its line, and an Equipment's haste is the one thing that a way can give (`goldfish_assignments_step3_run1.txt`).

| Games, on Python's recorded deals | Calls of the search | In how many games |
|---|---|---|
| The export's 10,000 | 48 | 7 |
| The 100,000 further | 602 | 91 |

(The 34 calls that milestone A named are of another set, 10,000 games of the binary's own shuffles off the export's seeds. The three are not to be compared.) So the parity games hold the search for this deck's own line and hardly for its branches. What holds them, by what carries it:

Decks drawn at random off this deck's tables, 40 of a kind, ten games each:

| Side of the search | `with_engines` | `with_lines` |
|---|---|---|
| a way found before costs no more in any part (7341): yes, no | 611, 3,830 | 544, 3,622 |
| every thing that lacks has its way (7343): yes, no | 2,083, 1,747 | 1,859, 1,763 |
| a way found drops an earlier, dearer one (7346) | none | none |
| a way's card is taken by another way (7350): yes, no | 20, 2,912 | 26, 2,560 |

- `short_of_a_colour` has both sides of the first two as well, and `at_random` never comes here. The one side that these decks leave, a way that drops an earlier one, is held by a game built by hand: `test_a_way_to_complete_a_line_that_a_later_one_betters_is_left_out`.
- Two sides cannot be: a thing that lacks and has no way ends the line before (7349), and a choice that a line refuses (`leaf_ok`, 7344) takes an extra cost, which the encoder refuses.

### Three faults that no parity game shows

All were found by decks drawn at random, and the records were wrong in each: the first two before the binary of milestone A was built; **the third in that binary and in the one after it**, by 4 decks of the 3,200 of `goldfish_random_decks_step3_broodfire_run1.txt` (`at_random` 541, `with_lines` 294, `with_engines` 118 and 783; 800 decks a kind, where the suite's 40 did not meet it).

| Fault | What was wrong | Why no game of the three decks shows it | What fails now when it is put back |
|---|---|---|---|
| Convoke tapped a creature that was none | `tappers_out` asked a card's type and not its devotion, so a god below it could tap for a spell | It takes convoke and a god in one deck: anvil-chorus has the one (Bennie Bracks, Zoologist), broodfire-hatchery the other (Xenagos, God of Revels) | `test_a_deck_drawn_at_random`, off broodfire-hatchery's tables from the first deck on (edit 445 of `mutations_goldfish_step3_run1.txt`) |
| The commander's entry was taken anew | A copy of the commander's card cast from the hand set her entry again: the turn she is ready from, and the Staff on her | None of the decks holds its commander among its 99 | `test_a_deck_without_one_field` with another card as the commander, and the random decks (edit 426) |
| A creature kept home was held there against Python's own comparison | One that stays home for its mana stays in the turn's further combats while that mana is there. Python asks whether it is among the first attackers with `not in` on a list of its records (10595), which compares what they hold: beside a second copy of the card that attacked, entered the same turn and is tapped or not as it is, it is taken for the one that attacked and goes | It takes two copies of a creature that taps for mana, in one deck. In the three decks only basic lands come more than once | `test_a_creature_kept_home_that_is_as_one_that_attacked_attacks_in_the_next_combat`, whose 3, 4 and 4 combat are worked out by hand; it failed on the binary before (`Permanent.is_as`, `board.blood`; edits 385, 386) |

- **None of the three could have been shown by a parity game of any of the three decks, however many**: the deck's own cards do not allow it.
- The third is a property of Python's program and not of the game: two like creatures are told apart by which they are everywhere else in it. It is ported as it stands. No deck of the repository that has more than one combat a turn (broodfire-hatchery alone, `COMBAT_MODIFIERS`) holds two copies of a creature, so no published figure rests on it.
- Python's rule for the second is by the first entry (10246: `if commander_play_turn is None`).

### Decks drawn at random

The generator (`tests/goldfish_decks.py`) has one kind more, `with_engines`: the tables of `with_lines` with everything drawn that a deck with a hatch engine has: the commander who makes Eggs, what kills them, what each death brings; what gives haste, sees a creature enter, doubles damage and adds combats; fetch lands, creatures at a devotion, a reduction by our greatest power, mana kept back, {R/G}. Ten games a deck, held in records, questions, digests and all 27 counts:

| Off the tables of | Decks | With Python's games | Raw |
|---|---|---|---|
| broodfire-hatchery | 4,800: the four kinds, 1,200 each | **4,800**, 48,000 games | `goldfish_random_decks_step3_broodfire_run2.txt`, 2026-12-31, 02:13 to 02:20 UTC |
| zada-hedron-grinder | 400: the four kinds, 100 each | 399; one was not compared (`with_engines` 53), whose games take Python more than 60 s | `goldfish_random_decks_step3_zada-hedron-grinder_run2.txt` |
| anvil-chorus | 400 | 400 | `goldfish_random_decks_step3_anvil-chorus_run2.txt` |

None was refused by the encoder. In how many of the 4,800 a game does it once or more: a fetch land's search in 3776, a hatch in 3525, a hatch in combat in 2916, a creature seen as it enters in 3159, a reduction by our greatest power in 2325, a devotion in 2099, the assignment search in 2152. Run 1 had 3,200 of them on the binary before, and the four that found the third fault above: 1,600 of run 2's are new to it.

### Reach

Of 1,675 conditions of Python's goldfish 929 are read by broodfire-hatchery's 10,000 games and the games of the binaries' tests together (`goldfish_reach_broodfire-hatchery_run2`, of the same exporter; `goldfish_reach_tests_step3_run1`: 320 games of the export for each deck, 100 random decks of each kind, the games by hand, the replayed tests but the 14 that came with this deck). 124 that the deck's own games leave without one of their outcomes have it in the tests' games. **314 never take one, each with its reason, none unexplained** (`goldfish_reach_left_step3_run1.txt`, written by hand in `goldfish_step3_scripts/left.py`). **Corrected 2026-12-31:** the reason of one of them was wrong, since a table that the encoder takes does come to it (8715: haste looked for with nothing on the battlefield), and it has a game now; that of another did not say why (9291). Both are in "Step 3, after its first review":

| Why | Conditions |
|---|---|
| refused: a value of a card, a land's entry or a cost | 116 |
| refused: another engine, a held activation, what always gives haste by itself, a creature that exerts | 75 |
| refused: a reducer of another kind | 34 |
| refused: a combo or assembly line with a start piece, an extra cost, creatures or feeders, the commander in a slot, or no piece | 19 |
| impossible, as the reason beside each says | 70 |

- "Refused" is a table that the encoder does not take, so the game would be one that Python plays and the port does not. "Impossible" is a condition that no table can turn: a constant, a loop over what was asked for being there, a thing out that nothing takes off the battlefield.
- Among those new for this deck: the Staff that was out as the commander entered is always out; an engine that is online has an outlet out; a turn's land drop comes before its casts, so a card that lays an Egg for a land came in an earlier turn.

### The exporter's own tests

`goldfish_test_inventory_step3_run1`: of the exporter's 430 whole-game tests **37 deal their own game and need nothing that the port refuses** (23 in step 2), 295 games; 10 take what Python's generator deals, as before. The 14 new ones are the 12 of `CombatModifierGoldfishTests` that need no exerted creature, a typed fetch land, and The Great Henge that waits for the commander (71 games). `tests/test_goldfish_replayed.py` runs them unchanged on `broodfire-1`, whose record the exporter's literals judge first: all pass, 96 with the other binaries' (`goldfish_replayed_step3_run2.txt`). **Each of the 14 was seen to fail on a literal of its own**, on 1 to 6 of this step's 221 edits of the source (`mutations_goldfish_step3_replayed_run1.txt`); 44 edits fail one of them or more.

237 replace a function inside the game, the 16 of `HatchEngineGoldfishTests` among them (`hatch_from_library`): no test of the exporter's holds the hatch engine of the port to a literal. **Corrected 2026-12-31:** the eight of `GreatHengeEntryTests` and `GreatHengeHatchTests` are among the 237 too, so none held what sees a creature enter to a literal either. Two hands do now, one of each, with the figures that those tests have ("Step 3, after its first review"). 146 need what no table of the port holds, two of them of the 16 that step 2 put down to this deck: a fetch land that looks to the other lands as it finds one, and Riveteers Overlook, which is sacrificed as it enters.

### Fields that do not vary

- Over the 110,000 games of the parity run every figure of a record is seen not to be zero: `comboLethal` in 4,148 games, the assembly lines in 10,390 and 4,642.
- With one field of the tables at a time saying nothing (`goldfish_fields_step3_run1`, 320 games, 118 cases): 88 change a record or the trace, 25 say nothing in this deck as it is, and **five say something that no game of the 320 shows**: `cards.colours`, `is_legendary`, `vigilance`, `library_basic` and `tap_used`. Four show in three games or fewer: `mulligan_keep`, the devotion that Xenagos needs, Elesh Norn's doubling of the Eggs that a card brings, and the card that Thornbite Staff needs beside it. The decks drawn at random draw each of the nine.

### What is still refused

Each has a case at the encoder, which names it by Python's word (`tests/test_goldfish_tables.py`), and one at the binary, which has no word for it (`tests/test_goldfish_blood.py`).

| Refused | The encoder's case | The binary's |
|---|---|---|
| `startPiece`, `minX`, `needsCreature`, `extraCost` of a combo line | "a line begun by one piece", "a piece with {X}", "a line that needs a creature", "a line with a cost of its own" | "a line's start_piece", "min_x", "needs_creature", "extra_cost" |
| A tutor's route to the battlefield or by a bargain; a card taken for it; a tutor that puts the piece into the graveyard first | "a way onto the battlefield", "a way by a bargain", "a way that takes a card for a bargain", "a way that a tutor feeds" | "a way's route, battlefield", "route, bargain", "kinds", "feeders" |
| One-shot mana (`manaOnce`, `onceLeaves`, `onceRearm`), mana of one colour an activation (`manaOneColour`), mana that counts the board (`manaBoard`) | "manaOnce of a card" and the like | "a card's mana_once", "once_leaves", "mana_one_colour", "mana_board" |
| A cost with {X}; a hybrid symbol other than {R/G} | "{X}", "an ability that costs {X}", "a hybrid symbol of other colours" | "a cost with {X}", "a hybrid symbol of other colours" |
| Abilities that fetch a land (`landFetch`); of a fetch land, one that finds it tapped, one that looks to the other lands as it finds (`untapIf`), one that does more as it enters (`onEntry`), one that finds two | "landFetch of a card", "one whose land enters tapped", "one whose land untaps on a condition", "a fetch land that finds two", "one that is given up as it enters" | "a card's land_fetch"; `cracks`' "untap_if", "count", "enters_tapped" |
| Token makers, a commander's tokens, cascade, amass, free Equipment, life gain, pings, land sacrifice, held activations | "engine ..." | "the deck's ..." |
| What gives haste to all by itself (`staticNames`), a creature that exerts (`exertCombatNames`) | "haste for all from one card", "a creature that exerts" | "statics", "exert_combats" |

**What that leaves out of broodfire-hatchery: nothing.** Its four fetch lands (Bloodstained Mire, Flooded Strand, Windswept Heath, Wooded Foothills) are played whole: which land each finds, that it leaves, that what it finds enters untapped or not. "One-shot" mana is a Lotus Petal's, and "land-fetch abilities" are an activated ability of a permanent that is kept for a later turn, as Myriad Landscape's; no card of this deck has either.

One value is refused by the encoder alone: {R/G} in the cost of an ability, not of a card. The binary would play it, as it plays it in a card's cost.

Bounds of the sums, by hand (`test_the_most_that_the_engines_of_a_deck_add_up_to`; past them the encoder refuses; what the binary does, by itself, is below the table). **Corrected 2026-12-31:** two bounds were missing, of a cost's symbols of one kind and of the token doublers ("Step 3, after its first review"):

| What adds up | The most that passes | One more |
|---|---|---|
| The damage, by the counters that a creature gets as it enters | 33,554 counters | 2,147,520,000 |
| The Eggs, by the commander's activations in the untap steps of the others | 17,894,695 | 2,147,483,760 |
| The mana, by what an Equipment's haste costs a line | 2,147,483,619 | 2,147,483,648 |
| The mana, by what an ability costs | 1,073,741,815 | 2,147,483,648 |

**Corrected 2026-12-31:** "the binary counts in 32 bits that trap" stood above, of all four. That is so of the sums of mana and of one creature's combat value with its counters. The tokens, the Eggs and the damage of a turn have 64 bits; the damage of a combat or of a game past 2^31 - 1 is refused as the record is written, exit 2 (`total`, `record.blood:25`). By reading; not run past the encoder here.

### What the port does not repeat, counted

For this deck, as step 2 counted it for the two others ("Step 2, after its first review", the section of this name): elements a game, 1,600 games, Python's by a count at each pass, the port's by a counter put to the loop that does the same (`goldfish_step3_scripts/passes.py`, `goldfish_passes_step3_broodfire-hatchery_run1.txt`). **An approximate inventory by counts of elements, not a measurement of work**: which loop stands beside a pass, and that none does, is by reading, and an element of one pass is not worth one of another.

| | Elements a game | Of Python's 35,605 |
|---|---|---|
| **Left out** | **about 12,800** | **36%** (47% for zada-hedron-grinder, 46% for anvil-chorus) |
| over a value that the encoder refuses unless it is empty | 6,970 | 20% |
| kept, sorted or gone through in another way | 5,853 | 16% |
| Gone through by the port too, by reading | 12,081 | 34% |
| Done differently, the port doing other work in its place | 1,946 | 5% |
| In passes of fewer than 20 elements, not looked at | 250 | 0.7% |

The rest, some 8,500, is what the port goes through of the passes in the table below. The deck has no sums of costs that the encoder makes once: no tutor finds a piece of its line.

| Pass | Exporter | Python | The port | Left out |
|---|---|---|---|---|
| *Over a value that the encoder refuses unless it is empty* | | | | |
| the lands' grants, asked over the permanents for each land that is read | 6966 | 1,873 | none | 1,873 |
| board terms, Urza's grant, 'each land is', at each reading of the board | 7130, 7245, 7254 | 1,421 | none | 1,421 |
| the names out, the reducers and the pool's sources, for improvise (for convoke the port has the last too) | 5622, 5623, 5629, 9676 | 1,132 | none | 1,132 |
| the mana looked through for activations of one colour, at each try of a payment | 5133 | 761 | none | 761 |
| the groups of the mana that a payment uses, and what of it was fixed | 5277 | 497 | none | 497 |
| the choices of one-shot sources and of activations, the choice of none alone | 5165, 5166, 5231 | 215 | none | 215 |
| a reducer's amount of each of six kinds, as a cost is reduced (the port: the generic one) | 5745 | 464 | 77 | 386 |
| first spells of a turn, at each cast | 5705, 5706, 5714 | 99 | none | 99 |
| mana that ends, landfall, one-shot mana, land fetches, haste, once or twice a turn | 9923, 8247, 8248, 8932, 9118 | 420 | none | 420 |
| a combo line with a start piece looked for | 7530 | 35 | none | 35 |
| the pieces of a line in the graveyard counted, for one cast from there | 7595 | 41 | none | 41 |
| the pieces in the hand as a set of their own, for a tutor that is fed | 7591 | 71 | none | 71 |
| *Kept, sorted or gone through in another way* | | | | |
| the list, made anew, that a loop goes through, beside the loop | 5524, 5706, 5714, 8845, 8932, 9118, 9923 | 523 | none | 523 |
| the permanents by name, for each pricing of the combo lines | 7523, 7526 | 770 | 383 | 387 |
| the hand as a set, for each pricing of an assembly line | 7686, 7691 | 733 | 371 | 362 |
| the turn's record | 7738, 7739, 7740, 7741, 7743 | 520 | 104 | 416 |
| the attackers of a turn | 2921, 2932, 2943, 2945, 10534, 10559, 10565, 10566, 10571, 10572, 10573, 10576, 10586, 10600, 10754 | 817 | 235 | 582 |
| the mana that a try of a payment may use, listed and sorted, and the rest of it for generic | 5210, 5246, 5252, 5253, 5267, 5270, 5271, 5276 | 5,647 | 5,854 | none |
| the pool's mana by its source, for each payment looked for | 5154, 5157, 5160 | 794 | 272 | 522 |
| what a payment uses and what it leaves | 5125, 5126, 5195 | 196 | 102 | 94 |
| the board read for mana: who makes some, which, how much of it is new | 7090, 7200, 7243, 7249, 7257, 7293, 7299, 7301, 7302 | 1,764 | 693 | 1,071 |
| a reference to each permanent that the pool has read | 7308 | 527 | none | 527 |
| every permanent looked at to tap those that paid | 8845 | 140 | 36 | 104 |
| a pool's sources and taps, listed anew for each pool made (the port: for a pool on trial) | 5029, 5030, 5031 | 515 | 184 | 331 |
| the hand without its repeats, listed and gone through | 3296, 9974 | 195 | 98 | 97 |
| the hand listed anew for each land that may be played, the commander's colours as a set | 6833, 6847, 6848 | 215 | none | 215 |
| a land's colours put together from its mana (the encoder: once) | 4660 | 46 | none | 46 |
| the hand gone through for a mulligan, and for the card to the bottom | 6666, 6669, 6715, 6717 | 22 | 11 | 11 |
| the commander's colours and a land's as sets, for each land found or scored | 4704, 4708 | 201 | none | 201 |
| the library copied for a fetch land's search, twice for its score | 6784, 6836 | 203 | none | 203 |
| a pair of cards that give haste, as a set | 8733 | 52 | none | 52 |
| the board's names for each hold of the abilities, beside whether the card is out (the port has one for both questions) | 9411, 9424 | 157 | 157 | none |
| the values of a combat's attackers: listed, doubled, summed, the largest of them | 2951, 2960, 2965, 2968 | 161 | 60 | 101 |
| the attackers of the combats that are added, listed twice | 10595, 10596 | 59 | 55 | 3.7 |

**Corrected 2026-12-31:** of 10595 `broodfire-1` left out more than the count of the passes says: each creature that could attack is looked for among the first attackers, and it looked for none where nobody stayed home. `broodfire-2` looks for each; the row is measured again in "Step 3, after its first review". (The other row that names the two lines, 10594 with them, is the list of who can attack.)


11 more rows are of fewer than 20 elements, 44 a game together.

### Allocations a game

`goldfish_allocations_step3_run2.txt`, 10,000 games on the binary's own shuffles, first games of the 16 chunks left out: **71 a game, 9.6 kB, in all but 29 of 9,984 games**, where zada-hedron-grinder has 5.5 and 1.7 kB and anvil-chorus 1.57 and 1.3 kB. By site, of 712,300 (a build without `--lto thin`):

| Site | Allocations a game | What it is |
|---|---|---|
| `Pool.keeps`, `pool.blood:282` | 5.7 for the sources, 5.7 for the mana | the pool that a payment would leave, made to ask it for the lines and the ability to keep: Python makes one too |
| `Game.hatch_one`, `hatch.blood:305` | 7.1 and 7.6 | the cards that an Egg looks through, as a list |
| `Game.attack`, `combat.blood:17` | 7.9 | a turn's attackers |
| `Game.pay_with_tap`, `game.blood:427` | 2.8 | the pool without the source that is tapped, put back where nothing pays |
| `Game.loses_hold`, `Game.keep_home`, `combat.blood` | 1.3 and 0.9 | the pool without an attacker's mana |

The pools on trial and the two lists could be kept from game to game as the others are; that is no work of Python's left out, and is left for step 5.

### What the third deck costs the two others

Less or more by the pair in turn, 100,000 games of each deck off the export's 16 seeds, 6,250 each (**Corrected 2026-12-31:** "160 seeds" stood here and stands in the headers of `goldfish_pairs_step3_*`; the requests that they name hold 16, 14599011 to 14599026), on the binary's own shuffles, trace off, 10 rounds: `broodfire-1` over `zada-3`, median (least to most):

| | anvil-chorus | zada-hedron-grinder |
|---|---|---|
| Instructions | +4.1% (+4.0% to +4.2%) | +4.8% (+3.8% to +5.2%) |
| Cycles | +3.9% (+0.8% to +6.5%) | +2.8% (-13% to +9.6%) |
| CPU time | **+4.5%** (+0.7% to +8.1%), more in 10 of 10 rounds | **+2.6%** (-16% to +11%), more in 7 of 10 |
| The games' wall time | +4.4% (-0.3% to +9.7%), more in 9 of 10 | +2.4% (-26% to +17%), more in 6 of 10 |
| Peak memory | +4.7% | +5.4% |
| CPU seconds, `zada-3` and `broodfire-1` | 1.52 and 1.60 | 3.23 and 3.34 |
| Raw, load as a round starts | `goldfish_pairs_step3_anvil_run4.txt`, 6.4 to 8.8 | `goldfish_pairs_step3_zada_run4.txt`, 10.2 to 19.5 |

**The instructions are the figure to go by**: two runs of 10 rounds agree on them to 0.1 points. CPU time does not: +1.7% and +2.9% in run 3 the hour before, of the binary before this one, which plays these two decks by the same source.

The answers are the same byte for byte on `zada-3`, `counted` and `broodfire-1`, of each deck. The build at milestone A took 7.5% and 6.2% more CPU time (`_run2`).

**What it is made of**, by leaving one part out at a time of the source as it stands and counting the instructions of the whole process, 100,000 games on its own shuffles, trace off, the answers the same byte for byte. The source is that of 2026-12-30, before the last change, which only a second combat meets (`goldfish_step3_scripts/ablations.py`; run 1, `goldfish_ablations_step3_run1.txt`; the counters and "all six" again in run 2, `_run2.txt`, where all 23 counters are out and not 13). The two runs' counts of one binary are 0.1 to 0.3% apart, so a part of that size is not told from nothing:

| Left out | anvil-chorus | zada-hedron-grinder |
|---|---|---|
| `zada-3` itself, run 1 and run 2 | 23.92 G, 23.95 G | 47.15 G, 47.29 G |
| nothing: the source of `broodfire-1`, over `zada-3` | +4.1%, +3.8% | +4.8%, +4.5% |
| that the board is read again where a permanent's combat or turn has changed | -1.3% | -0.7% |
| the seventh kind of a cost, {R/G} | -0.65% | -0.7% |
| the counters: 13 of them, all 23 | -0.6%, -0.4% | -1.2%, -0.9% |
| the cards out, listed for a combat | -0.55% | -0.2% |
| an ability's cost asked for at each payment | -0.3% | -0.1% |
| what is asked as a permanent enters | -0.2% | -0.1% |
| **all six** | **-3.3%, -3.1%** | **-3.3%, -3.3%** |
| all six, over `zada-3` | +0.65%, +0.55% | +1.3%, +1.0% |

- Measured: the six parts, together 72 to 85% of the difference. The last 0.6% and 1.2% were not taken apart: a source's rank has 64 bits now, a payment is asked for a hold of no cost, a larger program is laid out in another way.
- **The counters are the small part, not half of it.** The binary `counted`, `zada-3` with the counters and the two differences mended, takes 4.3% and 3.5% more instructions than `zada-3` (run 4 of the pairs; 2.0% and 1.6% more CPU time there, 3.9% and 2.6% in run 2), which milestone A put down to the counters. Most of that is another thing: it made the pool that a payment leaves also where there is nothing to keep, which `zada-3` had not. That pool put into today's source is +3.5% and +2.1% of the instructions (run 1); that it is the same cost in `counted` is inferred, from its source.
- **Two such pools were taken out before this binary**: that one, and the one made to ask who stays home for no hold (+2.3% and +1.1% if put back). No question and no counter changes by it.
- None of the six is taken out. Five are what the third deck needs, or what keeps the reading of the board right where a creature is given haste; the sixth is the counters. A build a deck would save the two decks 3%, and be three binaries to hold.
- For broodfire-hatchery the counters are +0.6% of the instructions (`goldfish_counting_step3_run1.txt`: 61.56 G with them, 61.18 G without).

### Violating cases

Counted as in step 2, by `outcome.py`: an edit is caught where an assertion of a test fails; where the harness or the binary only stops, that is said apart. No edit is counted for a test that did not run.

**The source of `broodfire-1`** (`goldfish_step3_scripts/mutate.py`, `mutations_goldfish_step3_run1.txt`, 2026-12-31, 02:22 to 02:57 UTC): 462 edits, the 241 of the steps before that the source still has and 221 of this step's, against `tests/test_goldfish_blood.py` at 320 games. The control passes, 803 tests.

| Outcome | Edits |
|---|---|
| a test's assertion fails | **433** |
| no assertion fails, and an error ends a test that ran: the reader refuses the answer, or the binary stops | 9: 23, 24, 45, 46, 47, 84, 89, 96, 372 |
| only the harness's own assertion fails; not built, or its tests did not run | 0; 0 |
| survives | 20 |

- **Two of the 20 were gaps, and each has a case since** (`mutations_goldfish_step3_run2.txt`: both fail at an assertion now): a list of powers longer than the cards (451) and a pair of three cards that give haste (455) were taken by the edited binary. The encoder makes neither.
- **The other 18 are equal in result and in the work that is counted**, by what the program can reach: **Corrected 2026-12-31:** "the work that is counted" was too little. Seven of the edits (245, 287, 291, 293, 301, 362 and 400) are looked at again in "Step 3, after its first review": 291 and 293 change searches that Python makes, and both are caught there.

| Edit | Why nothing shows it |
|---|---|
| 95: the order of convoke's ways, unstable | no two keys are equal, as in step 2 |
| 102: the length of the last reading not forgotten at a new turn | the sources are emptied in the same place, and a permanent is never as an emptied one has it; an empty board read again gives nothing |
| 225: a hold with no cost at all, in the trace | a line is held only where it can be paid, so it has a cost, as in step 2 |
| 245: the Staff on the commander not forgotten from game to game | it is read only once she is out, and set as she enters. **Corrected 2026-12-31:** equal in result; asked in later games, which nothing counts |
| 272: an Egg for a land on the turn its maker entered too | the land drop comes before the casts, so its maker came in an earlier turn |
| 287, 362: whether the Staff, or the card that sells a combat, is out asked once less, or anew | what is out stays, but for a fetch land. **Corrected 2026-12-31:** equal in result; each differs in a search that nothing counts |
| 291: the outlets asked with no Egg there | with none there, none dies |
| 293: haste not given as a card hatches | what gives it is asked again as the card enters, which gives the same |
| 301: no outlet asked for in the untap steps of the others | she is online only with one, and none leaves. **Corrected 2026-12-31:** equal in result; one or two tests less, which nothing counts |
| 355: a creature listed twice among those whose mana goes | the list is only looked through |
| 389: the turn a creature attacks from set to this one, not to the lesser | what enters attacks from this turn or a later one |
| **400: the places behind a permanent that left not moved** (**Corrected 2026-12-31:** the line is gone, and the edit with it) | **only a fetch land leaves, as it enters, so none is behind it: no game of this port runs the loop's body.** It is there for a permanent that leaves later than it came, which a sacrifice in another deck would bring, and is not tested |
| 406: mana kept back dearer after combat too | after combat the pool is only asked, and which mana a way would use changes no answer |
| 409, 413: the pool left asked, or made, where nothing is to keep | the answer is yes either way, and no search is made. 413 costs instructions ("What the third deck costs the two others") |
| 410: the board not read again where a permanent's combat alone has changed | counters come as a creature enters, before the pool has read it |
| 428: whether the source is tapped, asked again as it pays | the two callers look for an untapped one |

- **Caught now, where nothing did in step 2**: its edits 108, 153, 155, 194 and 249, here 100, 137, 139, 163 and 217. Its 167 is no line of today's source; `counted.py` puts the same work back out, and a counter shows it.
- The three faults above, put back: by number 445 (convoke), 426 (the commander's entry) and 385 (a creature at home; 386 compares the card's name alone).

**The Python of the adapter and the bench** (`goldfish_step3_scripts/python_edits.py`; `mutations_goldfish_step3_adapter_run1.txt`): 87 edits, the 31 of step 2's 37 that the source still has and 56 of this step's. The control passes, 374 tests.

| Outcome | Edits |
|---|---|
| fails at an assertion of a test | 70 |
| stops: an exception of the adapter's own checks, no assertion | 10 |
| only the harness's own assertion fails: a game reads what the tables do not hold | 3 |
| survives | 4 |

- Of the four, **three were gaps, and each has a case since** (`mutations_goldfish_step3_adapter_run2.txt`: 33 and 34 fail at an assertion now, 46 ends its test with an error): a hybrid symbol of one colour was taken by the edited encoder (33), an ability's cost with a part of nothing (34), and a pair of cards that give haste of which the deck lacks one (46).
- The fourth is equivalent (80): without it the interpreter goes on reporting instructions that the counter then passes over. The counts are the same; it is slower.

### Where the binary's time goes

Raw: `goldfish_profile_step3_run1.txt`, 2026-12-31, 02:01 to 02:02 UTC, load 5 to 6, with its 16 call graphs (`goldfish_profile_step3_run1/`). macOS `sample` at 1 ms, 8 fresh processes a build, 100,000 games of broodfire-hatchery each, of the binary's own shuffles; the share of a run's samples, median (least to most); a place counts what is under it but for the places above it in the list of `shares.py`:

| | `--lto thin`, as listed, 28,539 samples | without it, 28,764 samples |
|---|---|---|
| The search for a payment | 39% (38% to 40%) | 39% (38% to 41%) |
| The combats | 16% (15% to 17%) | 16% (15% to 16%) |
| The hatch engine | 10% (9% to 11%) | 10% (9% to 11%) |
| The assembly lines priced | 9% (9% to 10%) | 9% (9% to 10%) |
| The board read for mana | 4% (4% to 5%) | 4% (4% to 4%) |
| The zones as sets, for the lines | 2% (2% to 3%) | 2% (2% to 2%) |
| Reductions of a spell's cost | 2% (2% to 2%) | in the rest |
| The combo lines priced | 1% (1% to 1%) | 1% (1% to 1%) |
| The rest of a game | 12% (11% to 13%) | 15% (13% to 16%) |

- **Another deck, another first place.** In zada-hedron-grinder, on `zada-3`, what the lines cost is 50% and the search for a payment 20% (`goldfish_profile_run4.txt`); here, on `broodfire-1`, the lines are 12% and the search is 39%, with the combats and the hatches behind it. The set of zones made at each pricing is 2% here. The speed step would begin elsewhere for each. **Corrected 2026-12-31:** 47% and 22% stood here with no binary named; they are `zada-2`'s (`goldfish_profile_run3.txt`).
- Allocations (`goldfish_allocations_step3_run2.txt`): "What the port does not repeat for this deck", above.

### The benchmark

Raw: `goldfish_compare_step3_broodfire_run3` (`.json` holds every sample), 2026-12-31, 03:29 to 03:43 UTC, begun at a load of 4.0, under the 25 that `README.md` asks for. broodfire-hatchery's 10,000 games of the export in 16 chunks, four sides in turn, a warm-up round left out, n = 10 a side and layout; each side let in by its records. Load before a sample: 4 to 11 on one core, 11 to 26 with 16 processes, on 18 cores.

It is the second run on this binary. Run 2 (01:39 to 01:57 UTC, begun at 24.0) had 7 to 27 on one core and 19 to 41 with 16 processes, where no round was quiet; run 3 was made on the same terms once the machine was idle, for that reason, and is the one to quote. Both stay, and run 2's figures are below. (Run 1 stopped before its first sample: the patched Python's evidence was of other seeds than the script asks for.)

Median (least to most); a multiple is pinned Python over the side, round by round, and the patched Python over it below that. Blood counts its searches in these games, and neither Python does. What that costs was measured in instructions, on 100,000 games of its own shuffles on one core: +0.6%. It was not measured for these times.

One core:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 32.14 (31.01 to 35.18) | 24.93 (23.47 to 25.94) | 0.443 (0.432 to 0.481) | 0.486 (0.469 to 0.494) |
| over pinned | | 1.3x (1.3x to 1.4x) | 72x (67x to 81x) | 67x (65x to 73x) |
| over patched | | | 56x (50x to 59x) | 52x (49x to 53x) |
| End to end, CPU s | 32.14 (31.01 to 35.18) | 24.94 (23.47 to 25.95) | 1.142 (1.084 to 1.196) | 2.335 (2.250 to 2.394) |
| over pinned | | 1.3x (1.3x to 1.4x) | 28x (27x to 32x) | 14x (13x to 15x) |
| over patched | | | 22x (20x to 23x) | 11x (10x to 11x) |
| End to end, wall s | 32.32 (31.05 to 35.49) | 25.40 (23.53 to 26.47) | 1.163 (1.087 to 1.298) | 2.362 (2.255 to 2.435) |
| over pinned | | 1.3x (1.2x to 1.4x) | 28x (25x to 32x) | 14x (13x to 15x) |
| over patched | | | 22x (19x to 23x) | 11x (10x to 11x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 70.9 (65.9 to 71.9) | 71.8 (66.7 to 72.1) | 108.6 (108.0 to 110.1) | 161.1 (160.5 to 161.6) |
| over pinned | | 1.0x (-1.1x to 1.1x) | -1.5x (-1.6x to -1.5x) | -2.3x (-2.5x to -2.2x) |
| over patched | | | -1.5x (-1.6x to -1.5x) | -2.2x (-2.4x to -2.2x) |
| Peak memory of what plays, MiB | 58.5 (52.3 to 59.1) | 59.2 (57.7 to 59.4) | 10.8 (10.5 to 11.4) | 36.5 (36.2 to 36.6) |
| over pinned | | 1.0x (-1.1x to 1.0x) | 5.4x (4.8x to 5.5x) | 1.6x (1.4x to 1.6x) |
| over patched | | | 5.5x (5.1x to 5.6x) | 1.6x (1.6x to 1.6x) |

16 processes, a chunk each:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 41.74 (40.46 to 43.51) | 31.43 (30.54 to 33.43) | 0.470 (0.456 to 0.501) | 0.499 (0.491 to 0.515) |
| over pinned | | 1.3x (1.3x to 1.4x) | 89x (87x to 92x) | 84x (81x to 86x) |
| over patched | | | 67x (66x to 70x) | 63x (61x to 66x) |
| End to end, CPU s | 41.74 (40.46 to 43.52) | 31.43 (30.55 to 33.44) | 1.543 (1.490 to 1.629) | 2.730 (2.671 to 2.824) |
| over pinned | | 1.3x (1.3x to 1.4x) | 27x (27x to 28x) | 15x (15x to 16x) |
| over patched | | | 21x (20x to 21x) | 12x (11x to 12x) |
| End to end, wall s | 2.824 (2.683 to 3.087) | 2.116 (2.069 to 2.335) | 1.070 (1.027 to 1.120) | 2.216 (2.163 to 2.296) |
| over pinned | | 1.3x (1.2x to 1.5x) | 2.6x (2.5x to 2.9x) | 1.3x (1.2x to 1.4x) |
| over patched | | | 2.0x (1.9x to 2.1x) | 1.0x (-1.1x to 1.0x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 772.2 (771.5 to 773.5) | 762.0 (761.5 to 763.2) | 151.1 (149.8 to 152.3) | 201.0 (198.3 to 204.4) |
| over pinned | | 1.0x (1.0x to 1.0x) | 5.1x (5.1x to 5.2x) | 3.8x (3.8x to 3.9x) |
| over patched | | | 5.0x (5.0x to 5.1x) | 3.8x (3.7x to 3.8x) |
| Peak memory of what plays, MiB, added, an upper bound | 707.1 (706.2 to 708.2) | 696.6 (696.1 to 697.9) | 56.9 (56.7 to 58.0) | 79.7 (79.6 to 79.8) |
| over pinned | | 1.0x (1.0x to 1.0x) | 12x (12x to 12x) | 8.9x (8.9x to 8.9x) |
| over patched | | | 12x (12x to 12x) | 8.7x (8.7x to 8.8x) |

**Wall time by the load**, by the rule of step 2: a round is quiet where every sample of it, all four sides', was taken at a 1-minute load under 18 (`goldfish_quiet_rounds_step3_run2.txt`). End to end, over pinned Python and over patched Python:

| Run, layout | Rounds | Load before their samples | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| **3, one core** | **10 quiet, all** | 4.0 to 11.2 | **28x (25x to 32x), 22x (19x to 23x)** | 14x (13x to 15x), 11x (10x to 11x) |
| **3, 16 processes** | **6 quiet** | 10.8 to 15.2 | **2.6x (2.6x to 2.8x), 2.0x (1.9x to 2.1x)** | 1.3x (1.2x to 1.3x), -1.0x (-1.1x to 1.0x) |
| | 4 not | 15.6 to 26.2 | 2.6x (2.5x to 2.9x), 2.0x (2.0x to 2.0x) | 1.2x (1.2x to 1.4x), -1.1x (-1.1x to -1.0x) |
| 2, one core | 3 quiet | 7.0 to 13.6 | 29x (27x to 29x), 22x (21x to 23x) | 14x (11x to 14x), 10x (8x to 11x) |
| | 7 not | 8.8 to 27.4 | 24x (18x to 52x), 21x (15x to 34x) | 12x (5x to 25x), 11x (5x to 15x) |
| 2, 16 processes | 10 not | 18.7 to 40.5 | 3.7x (2.1x to 6.3x), 3.3x (2.0x to 4.9x) | 1.7x (1.0x to 3.3x), 1.6x (-1.1x to 2.6x) |

- **With 16 processes the gain in wall time is small**: 2.6x and 2.0x on its own shuffles, and none over the patched Python on Python's games, where one process writes the requests and reads the answers of all 16.
- Run 2's CPU time, over pinned and patched Python: the engine on the same games 69x and 53x on one core, 80x and 60x with 16 processes; end to end on its own shuffles 29x and 22x, 25x and 20x. Run 3's differ from them by 7% or less.

### Which figure to quote for this deck

Less CPU time, by the median of ten pairs, beside step 2's for zada-hedron-grinder:

| | Over pinned Python | Over patched Python | zada-hedron-grinder on `zada-3` |
|---|---|---|---|
| **The engine on the same games** (Python's own libraries, read from the request), one core | **67x** | **52x** | 109x and 74x |
| the same, 16 processes | 84x | 63x | 120x and 85x |
| The engine as an export would run it (its own shuffles: other games off the same seeds), one core | 72x | 56x | 123x and 84x |
| the same, 16 processes | 89x | 67x | 130x and 96x |
| End to end as an export would run it, one core | 28x | 22x | 38x and 26x |
| the same, 16 processes | 27x | 21x | 30x and 22x |

- **Like for like is the first row**: 32.14 s of Python's CPU time against 0.486 s.
- **The gain is smaller than for zada-hedron-grinder.** Python takes less time for this deck's 10,000 games (32.1 s, and 39.5 s for zada-hedron-grinder's), and Blood more (0.486 s and 0.390 s), in two runs at different loads. Why is inferred: more of this deck's time is the search for a payment, which has no set or dictionary to do without, and less of it the lines, where Python makes sets of names at each pricing.
- The patch helps Python less too: 1.3x here, 1.4x there.
- **One process is the better layout in CPU time**: 1.14 s end to end on one core against 1.54 s with 16 processes. In wall time 16 processes save little: 1.16 s and 1.07 s, 1.1x.
- Most of what is left is Python's: 61% of Blood's end-to-end CPU time on one core (58% to 63%), 70% with 16 processes; on Python's games 79% and 82%.
- **Memory is worse on one core**: 1.5x that of either Python by the median, up to 1.6x in a round; with 16 processes 5.1x less by the median. Both are upper bounds of what is held at once: the peaks of the processes added.

### The tests as handed over

2026-12-31, on the listed binary:

| | Result | Raw |
|---|---|---|
| The whole goldfish suite, seven files, 320 games | **2,040 passed in 388 s**, begun at a load of 11, most of it at 6 to 10 | `goldfish_tests_step3_run1.txt` |
| `test_goldfish_blood.py` alone, 320 games | 1,539 passed in 126 s, load 7 to 24 | `goldfish_tests_step3_run2.txt` |
| `test_goldfish_replayed.py`, 10,000 games | 96 passed in 294 s | `goldfish_replayed_step3_run2.txt` |
| Lines covered, the same suite | 100% of each file of this port in `adapter/` but `goldfish_trace.py` (97%); 95% to 100% of those in `bench/` | `goldfish_coverage_step3_run1.txt` |

- What is not covered: in `goldfish_trace.py`, what `sys.monitoring` calls (tests read the counts it makes), and one early return; in `goldfish_parity.py`, what its own processes play, and a refusal; two refusals of `goldfish_compare.py`.
- The tests of stage 1 were not run on this source: their binaries are not built in the tree it was made in, and none of their files has changed.

**What takes the time of `tests/test_goldfish_blood.py`** at 320 games (run 2 above, by its durations, 125 s): a deck without one field at a time, 420 tests, 46 s; the decks drawn at random, 535 tests, 32 s; a card that targets a creature, 4 tests, 10 s; other reducers, 12 tests, 8 s; the export's games, 6 tests, 7 s; the bounds of the sums, 6 tests, 7 s; the rest 15 s. Nearly all of it is Python playing: the games that the port is held to.

- Milestone A's file took 1,011 s at 320 games (load 34, raw output not kept). Two changes, no check dropped: each binary plays only the decks that `PLAYS` lists for it, as before; and **Python's games are played by eight processes ahead of the tests that ask for them** (`BLOOD_PYTHON_PROCESSES`, 8; 0 plays them in the test's own process, which `goldfish_reach.py --tests` needs, since it counts there). In turn, at loads of 50 to 60: 708 s without the processes, 436 s with them, 1.6x faster (raw output not kept). The 126 s above is the same file on an idle machine: most of the 1,011 s was the load.

### Builds

`broodfire-1` built three times, from the source's own folder, from a copy elsewhere and with an empty cache: `b3c180ee7284ba12450292627904bee97ebc2d31` each time, 846,229 bytes (`goldfish_builds_b3c180ee_run1.txt`). `blood check` and `blood lint` find nothing.

**Corrected 2026-12-31:** the sentence below said of `broodfire-1` that 129 of its places stop where Python stops. Of three that was not so: a free outlet looked for only where an Egg is left (`hatch.blood:239` there), the creatures at home asked for only where there are any and the attackers' powers without the card that asks (`combat.blood:36` and `:82`). The test holds that each place has a verdict, not that the verdict is true. Each verdict "stops" of `hatch.blood` and `combat.blood` names its line of Python now: "Step 3, after its first review".

Early exits: 224 places in the source that can stop early, each with what Python does there, and 160 loops (`goldfish_exits_step3_run2.txt`; 147 and 132 in `zada-3`): 129 stop where Python stops, 70 pass nothing over, 23 ask the same by another structure, 2 leave something out, the lands' types and the legendary creatures listed for a land that enters (4646, 4641: in the inventory).

### Runs that later ones replace

**Corrected 2026-12-31:** "two binaries" stood here, and run 1 of the parity and of the pairs under the second of them. Four binaries before the listed one were called `broodfire-1` for a time, as the headers of the raw files have it. `8b7baff3` and, minutes later, `0471e504` were built while milestone A was made; what sets the one apart from the other was not kept. `52d74610ebe79a7127ba2c74204287b14f06eef2`, of milestone A, made two pools a payment more. `e094100fc3fb7c68092cba9a9f6ee25ae1edcd8d` kept a second copy of a creature home ("Three faults that no parity game shows"). The last three play the three decks' games as the listed one does, with the same counts; of `8b7baff3` only the times of two decks were taken, whose answers are `zada-3`'s. **None of the figures of the runs below is to be quoted**; the files stay.

| Raw | Binary | What it was | In its place |
|---|---|---|---|
| `goldfish_parity_step3_*_run1` | `0471e504` | parity, all equal | `_run4` |
| `goldfish_parity_step3_*_run2`, `goldfish_published_step3_run1.txt` | `52d74610` | parity and the published sections, all equal | `_run4`, `goldfish_published_step3_run3.txt` |
| `goldfish_parity_step3_*_run3`, `goldfish_parity_step3_patched_run1`, `goldfish_published_step3_run2.txt`, `goldfish_replayed_step3_run1.txt` | `e094100f` | the same, and the exporter's tests, all equal | the same, `_patched_run2`, `goldfish_replayed_step3_run2.txt` |
| `goldfish_pairs_step3_anvil_run1.txt`, `goldfish_pairs_step3_zada_run1.txt` | `8b7baff3` | the two landed decks against `zada-3` | `_run4` |
| `goldfish_pairs_step3_anvil_run2.txt`, `goldfish_pairs_step3_zada_run2.txt` | `52d74610` | the same: +7.5% and +6.2% CPU time. Its rows of `counted` stand, since that binary has not changed | `_run4` |
| `goldfish_pairs_step3_anvil_run3.txt`, `goldfish_pairs_step3_zada_run3.txt` | `e094100f` | the same: +4.0% and +4.7% of the instructions, +1.7% and +2.9% CPU time, at loads of 17 to 28 | `_run4` |
| `goldfish_compare_step3_broodfire_indicative_run1` | `52d74610` | one core, to see whether the deck was worth going on with | "The benchmark" |
| `goldfish_compare_step3_broodfire_run2`, `goldfish_quiet_rounds_step3_run1.txt` | the listed one | the benchmark at loads of 7 to 41 | `_run3`, `goldfish_quiet_rounds_step3_run2.txt` (run 2's figures are in "The benchmark") |
| `goldfish_counted_step3_broodfire-hatchery_run1.txt`, `_zada-hedron-grinder_run1.txt` | none is listed: they build the source of 18:42 UTC, 2026-12-30 | the edits that the counters show | `_run2` |
| `goldfish_random_decks_step3_broodfire_run1.txt` | `e094100f` | the run that found the third fault | `_run2` |
| `goldfish_exits_step3_run1.txt`, `goldfish_allocations_step3_run1.txt` | the source of `e094100f` | the exits; the allocations | `_run2` |

- Of the source of `e094100f` too, and not made again, since the change is one comparison in a second combat: `goldfish_ablations_step3_run1.txt`, `_run2`, `goldfish_counting_step3_run1.txt`, `goldfish_counted_step3_*_run2.txt`. The runs that ask Python alone, or the tables, know no binary: the reach, the fields and the inventory of tests. **Corrected 2026-12-31:** the totals, the assignments and the passes stood among them, and are not of them. `goldfish_totals_step3_run1.txt` and the counts of `goldfish_assignments_step3_run1.txt` over the export's and the further games are the listed binary's of that evening, 21:36 to 22:06 UTC. The headers of these two say `broodfire-1`; whether it was `52d74610` or `e094100f` was not kept: **uncertain**. `goldfish_passes_step3_broodfire-hatchery_run1.txt`, 22:53, builds the source as it stood, and its header names none: that was `e094100f`'s, inferred from the ablations of an hour before (21:53), whose source took 4.12% and 4.79% more instructions than `zada-3`, as `e094100f` did in the pairs (+4.0% and +4.7%). The counts of the first two are those of both binaries all the same, since each played these games with Python's counts in its parity run (`_run2`, `_run3`). The totals and the passes were made again on `broodfire-2` (`_run2` of each); the assignments were not.
- **Loads**: the heavy untimed runs of 2026-12-30 (the reach, the assignments, the edits of the Python, the ablations, the fields, the allocations, the counting) began at one-minute loads of 45 to 101, over the 35 that such runs are asked to start under, because other programs held the machine there all evening. None of them measures time. The timed runs of 2026-12-31 began under 25.

## Step 3, after its first review

2026-12-31, base `2a119942`, working tree, Blood 0.0.26. The binary `broodfire-2` of `adapter/goldfish_run.py`, sha1 `b31b5f4b392f55d77a6bf54281f6edd92df6b25d`, 5,040 lines of Blood (359 written, 185 taken out since `broodfire-1`). It gives the three decks' games as `broodfire-1` does, and does Python's work where that did not. The figures of `broodfire-1` above stay as its history; those to quote for broodfire-hatchery are here.

### Searches that `broodfire-1` left out

The policy was that no search, scan or count of Python's is left out because its answer is known (**Corrected 2026-12-31:** since that day the owner lets small look-ups that nothing counts differ, those listed below in "Searches the port makes differently, known"; since 2027-01-01, decision 13, a search for a payment may make fewer tries). `broodfire-1` left out six at some places, and made one that Python does not. No record and no question differs by any of them, and its counters could not say so: none of the seven had a count of its own. Each has one now, and each form of `broodfire-1` put back into today's source, by itself, moves it and fails an assertion of the tests (`mutate.py`, 459 to 461 and 463 to 466: `mutations_goldfish_step3_run5.txt`). In the export's 10,000 games of each deck (`goldfish_step3_scripts/counted.py`, whose `KNOWN` are these and others of the same kind; `goldfish_counted_step3_*_run4.txt`). **Corrected 2026-12-31:** run 3 put three of the seven back in words that were not `broodfire-1`'s: the first attackers in two halves, the powers up to the first that is enough, and the found land's second question made and its count taken back. Run 4 has the three as `broodfire-1`'s own source has them, each with the counter put to it, and the last column is of run 4:

| What Python does | Exporter | In `broodfire-1` | Now | Its counter | Calls less or more with the old form put back, in how many games of broodfire-hatchery's 10,000 |
|---|---|---|---|---|---|
| looks for an outlet to tap, then asks whether an Egg is left for it | 10437, 10441 | `hatch.blood:239`: only with an Egg left | `hatch.blood:253` | `limited_outlet` | -217 in 136 |
| counts what adds a hatch, as each added combat begins | 9329 | `hatch.blood:339`: only where an Egg dies | `hatch.blood:355` | `extra_hatches_combat` | -19,288 in 5,073 |
| in an added combat, looks for each creature that could attack among the first combat's attackers | 10595 | `combat.blood:21`: not at all where nobody stayed home, | `combat.blood:75` | `first_attackers` | -280,936 in 5,298, the two together (**Corrected 2026-12-31:** -264,556 in 5,203 stood here, of the first half alone) |
| | | `combat.blood:34`: and otherwise only for one at home whose mana is in the pool | | | as above |
| **looks through the attackers for one of enough power only where the card that asks attacks**, and until one is found | 10623 to 10626 | `combat.blood:82`: every attacker, with no such card too (**work added**) | `combat.blood:104`, `:119` to `:121` | `powers_compared` | +248,850 in 9,847 (**Corrected 2026-12-31:** +115,774 in 9,742 stood here, of a form that stops at the first of enough power, which `broodfire-1` did not) |
| asks how a land that a fetch land finds enters, after the search asked the same | 6791 | `game.blood:267`: only as the fetch land is played, not as it is scored | `game.blood:287` | `crack_target_entry` | -12,036 in 6,036, and as many of `land_enters_tapped` (**Corrected 2026-12-31:** -19,981 stood here, of the question left out as the land is played too; `broodfire-1` left it out as the fetch land is scored) |
| looks through the board, as a permanent enters, for what sees it | 8820 | `game.blood:458`: not in a deck without such a card | `game.blood:483` | `creature_entry_triggers` | none: it has such a card. -74,902 in 9,996 of zada-hedron-grinder's, -88,771 in 10,000 of anvil-chorus's |
| and for what doubles that trigger | 8808 | `game.blood:491`: not in a deck without one | `game.blood:504` | `entry_trigger_times` | none: it has one |

(Lines of Blood: of `broodfire-1`'s source in the third column, of `broodfire-2`'s in the fourth.) None of the three decks shows the last: broodfire-hatchery has the doubler, and the two others no such trigger. Hands and decks built for the seven are in `tests/test_goldfish_blood.py`:

| Test | What it holds |
|---|---|
| `test_an_outlet_is_looked_for_with_no_egg_left_for_it` | High Market looked for in 7 turns, tapped in none beside Skullclamp and in 7 without it |
| `test_an_added_combat_of_a_deck_with_no_egg_and_with_nobody_at_home` | six added combats: six counts of what adds a hatch, six creatures looked for among the first attackers, no hatch |
| `test_only_the_attackers_up_to_the_first_of_enough_power_are_looked_at` | three attackers, the second of enough power: two looked at in each turn |
| `test_how_a_land_that_a_fetch_land_finds_enters_is_asked_twice` | six questions, where `broodfire-1` asks five (**Corrected 2026-12-31:** "four" stood here) |
| `test_a_deck_without_the_single_cards_that_its_engines_name` | a deck without the doubler, the card that untaps the commander and the one that sells a combat: each is looked for |

**Those tests against each form of `broodfire-1`, by its own source** (`goldfish_step3_scripts/forms.py`, `goldfish_forms_step3_run3.txt`; as the source stands all five pass; a cell is empty where the test holds the whole game and the counts were not printed):

| Form of `broodfire-1`, by itself | Fails | What it counts, and what it has to |
|---|---|---|
| the outlet | `test_an_outlet_...` | `limited_outlet` 0, 7 |
| what adds a hatch | `test_an_added_combat_...`, `test_a_deck_without_...` | `extra_hatches_combat` 0, 6 |
| the first attackers, its two halves together | the same two, and `test_only_the_attackers_...` | `first_attackers` 0, 6 |
| the attackers' power | the same three | `powers_compared` 6, 0 |
| how a found land enters | `test_how_a_land_...`, `test_a_deck_without_...` | `land_enters_tapped` 5, 6; `crack_target_entry` 1, 2 |
| what sees a permanent enter | `test_only_the_attackers_...` | |
| what doubles that trigger | `test_a_deck_without_...` | |

- **How the rest was looked for**: every function of `hatch.blood` and `combat.blood`, what sees a creature enter, the search and the scoring of lands and the fetch lands were read again beside the exporter's lines, condition by condition and in their order. **Corrected 2026-12-31:** "No eighth was found" stood here. More were found since, small ones that nothing counts: they are in the next section, and stay. It is by reading: a search left out of a call that both count is still seen by nothing.
- **The twelve others of `KNOWN`** (**Corrected 2026-12-31:** and 462, which was given as a form of `broodfire-1` and is a variation of its kind) are searches that `broodfire-1` made as Python does, some without a count of their own: each is left out, or done again, in the same way. The export's games of broodfire-hatchery show seven. Five they do not: what untaps the commander and the card that sells a combat, not looked for in a deck without them; what adds a hatch, counted on the opponents' turns only where an Egg has died; no combat marked in a deck where that decides nothing; an Egg's maker looked for in the turn that it came in. The first four fail an assertion of the tests; the fifth no game can show ("Edits that were called equal", below).

### Searches the port makes differently, known

**Put to the owner on 2026-12-31 and accepted the same day: they stay as they are, listed.** The goldfish in Blood may make small look-ups, a test whether a card is there, a short scan, the order of the two, otherwise than Python where no decision, no question of a payment and no counter depends on it. The seven restored above stay restored, with their counters.

These are known, five and the tests of four sets that are always empty. The fifth and two of the sets were added to the list later on 2026-12-31, under the same decision. The answers are the same by what the lines say, and the records, the questions and the 48 counts are equal in 110,000 games of each deck with them in place. Often: a game, over broodfire-hatchery's 10,000 of the export, from the conditions' outcomes in `goldfish_reach_broodfire-hatchery_run2.json`. The two other decks have no hatch engine and one combat a turn, and come to none of the first four; to the fifth they come, not counted here.

| `broodfire-2` | Exporter | What differs | How often |
|---|---|---|---|
| `hatch.blood:56`, `:57` | 9387, 9388 | Whether an outlet is out, as the engine's state is read: Python meets both sets of outlets with the board, always; Blood asks for the limited ones only where no instant one is out | the state is read 19.0 times a game (190,355); in 5.5 of them (55,070) an instant one is out, and the second is not asked |
| `hatch.blood:175`, `:177` | 10379, 10389 to 10391 | Whether the Staff is out: Python asks as it notes that the Staff is attached, and once more where the engine is ready; Blood uses its first answer | 0.18 a game (1,822): the Staff attached and the engine ready |
| `hatch.blood:354` | 9327, 9328 | Whether an outlet is out, in an added combat: Python makes one set of the two kinds and meets it with the board; Blood meets the one, then the other only without the first | 2.2 a game (21,912). In how many of them the second is not asked was not counted |
| `combat.blood:31`, `:38`, `:76` to `:80` | 10584, 10594, 10595 | Who stays home in an added combat: Python lists the names on the board, then makes a set of the pool's sources, once, and then looks for each creature among the first attackers; Blood looks for the creatures first, goes through the pool for each that did not attack, up to its mana, and lists the board last. Where everyone attacked it does not read the pool at all (the Aurelia hand, `tests/test_goldfish_blood.py`) | Python's set 2.2 a game (21,912 over the 10,000; 2.15, and 4.20 elements, over the 1,600 of `goldfish_passes_step3_broodfire-hatchery_run2.txt`); Blood's look at the pool 0.16 a game (1,610), its elements not counted |
| `combat.blood:172` to `:175`, `:204` to `:206` | 10570, 10542 | Whether any hold is payable, and whether any is lost, as the attackers are declared: Python's `any` stops at the first; Blood goes through all the answers. The payments themselves have been asked before that, in both | Python stops at one that is payable in 0.59 a game (5,903 of 100,000 times asked) and at one that is lost in 0.18 (1,753). How many answers Blood reads past those was not counted |

- Four sets are always empty, since the encoder refuses whatever would fill them, and are no field of the port. They are of the kind that is left out by the owner's decision of 2026-12-30, "over a value that the encoder refuses unless it is empty", and are not in the table:
  - `staticNames` met with the board: 8731, 25.8 a game;
  - `exertCombatNames` met with the attackers: 10628, 10.0 a game;
  - `excluded_attackers`, which exerting fills, asked for each creature: 10567, 10586 and 10597, 28.9, 28.8 and 30.9 a game;
  - `fetch_home`, which a creature's land search fills, asked for each creature: 10565, 10567 and 10598, 32.4, 28.9 and 30.9 a game.
- **And one that Python does count, `_match`, by the owner's decision 13 of 2027-01-01**: since `tries-1` the search for a payment leaves out tries whose answer is known (`Pool.allocate`; exporter 5160 to 5187), and since `payable-1` also where only whether a cost is payable is asked (`Pool.is_payable`; 5088). Python makes 86.8, 119.9 and 137.9 tries a game on anvil-chorus, zada-hedron-grinder and broodfire-hatchery, `payable-1` 29.1, 40.4 and 53.5. What is left out, why, and what the count is held to: "Tries of the search that the port leaves out".
- **And four more by the labels of change C's second group, 2027-01-01**, each of the same kind and under the owner's decisions 5 and 8; each label says so of itself (below). `fetches-1`: no set is made of the library for an assembly line (exporter 7691, made at nearly every one of its pricings) and the library is asked for a card only once its tutor is in the hand (7697). `zones-1`: the hand and the battlefield are read into sets once for all the lines priced together, and not once a line (7523, 7524, 7686, 7691). `library-1`: which cards the library holds is kept as they leave it, and no search is made for each (6002; the pieces looked for are counted as before). `sets-1`: a slot or a piece is passed over where none of the cards that could bring it is in the hand, and its fetches or supplies are then not gone through (7696, 7603). Two differences more go the other way or are for a request made by hand. `zones-1` reads the hand and the battlefield into sets at each turn's end (`game.blood:223`) and for each look at what a payment must keep (`:596`) also where no line is open, or the deck has none: the source before it, and Python's `gate_costs`, made none there; nothing counts it. And since `sets-1` the reading of a request's combo line (`combo_line_of` in `tables.blood`) refuses a piece's own number before those of its supplies, where it was the other way round: a request with both faults names the other one.
- **How far it was looked**: `hatch.blood` and `combat.blood` beside the exporter's lines. That these are all of their kind, there or elsewhere, is not claimed: no check would show another.
- `exits.py` names the first four as places that differ ("Reach and early exits"), and the fifth's 10542 as the same question by another structure. Since `sets-1` it names three more, in `lines.blood`, where what no card in the hand can bring is passed over.

### The counters, 44

**The rule**: a search, a scan or a count of the game's zones, board, lines or payments that Python makes also where what the game has already found out says what it will give, or where nothing uses it, has a counter of its own. That its number follows from another counter is no reason to go without. A pass that only keeps a dictionary has none. Python's side is still the interpreter's report on the exporter's own code: a function entered, or one word of one line come to (`Place`, `goldfish_trace.py`), which is found by the line's text and has to be there once.

Three counters of the 23 added up two functions each, so that one search too few beside one too many would not have shown. They are two each now: `held_reach` and `walk`, `static_haste_active` and `team_haste_active`, `engine_hold_cost` and `assault_hold`. 18 are new. Calls over the export's 10,000 games (`goldfish_totals_step3_run2.txt`), the 24 split and new; the 20 others are as in the table of the section above:

| Counter | What is counted | Exporter | broodfire-hatchery | zada-hedron-grinder | anvil-chorus |
|---|---|---|---|---|---|
| `held_reach` | which holds are payable, asked of a pool as the attackers are declared (**Corrected 2026-12-31:** "what a cast has to leave for the lines" stood here) | 10537 | 113,615 | 102,260 | 100,033 |
| `walk` | the calls of the search that lists every payment beside the preferred one; it calls itself, and each call counts, also one that ends with a payment found or for too little mana left (5321 to 5337): for one kind, with one mana there and one to pay, three (**Corrected 2026-12-31:** "what it would leave" stood here) | 5321 | 5,861 | 548 | 0 |
| `static_haste_active` | a card that gives haste, by itself | 8723 | 257,622 | 0 | 0 |
| `team_haste_active` | the same, for the team | 8736 | 248,042 | 0 | 0 |
| `engine_hold_cost` | what a cast has to keep for the abilities that are ready, her activation and the combat that is sold (**Corrected 2026-12-31:** "what the commander's activation has to keep" stood here) | 9398 | 90,355 | 110,013 | 92,019 |
| `assault_hold` | what a payment of the hatch engine has to keep for the combat that is sold | 9417 | 32,828 | 0 | 0 |
| `present_colors_played` | the colours of the lands, for a land's score | 6829 | 159,211 | 177,792 | 181,908 |
| `present_colors_searched` | the same, for a land that is found | 4691 | 23,974 | 0 | 6,420 |
| `land_enters_tapped` | how a land enters | 4623 | 459,534 | 250,682 | 373,731 |
| `crack_target_entry` | how the land that was found enters, again | 6791 | 19,981 | 0 | 0 |
| `creature_entry_triggers` | what sees a permanent enter | 8811, 8820 | 145,987 | 74,902 | 88,771 |
| `set_entry_ready_turn` | the card that entered, from the end | 8709 | 78,451 | 0 | 0 |
| `mark_combat_entry` | who entered in a combat | 9284 | 10,359 | 0 | 0 |
| `landfall_maker` | a maker of Eggs, as a land enters | 9549, 9550 | 4,885 | 0 | 0 |
| `untapper` | what untaps the commander | 10252 | 9,786 | 0 | 0 |
| `engine_hold_combat` | the board gone through for the card that sells a combat, for a cast's hold | 9411, 9412 | 90,355 | 0 | 0 |
| `assault_hold_combat` | the same, for a hold of the engine's payment | 9424 to 9426 | 32,828 | 0 | 0 |
| `commander_out` | the commander on the battlefield | 9373 | 190,355 | 0 | 0 |
| `limited_outlet` | an outlet to tap | 10437 | 4,402 | 0 | 0 |
| `extra_hatches_main` | what adds a hatch, before combat | 10454 | 24,462 | 0 | 0 |
| `extra_hatches_untap` | the same, on the opponents' turns | 10490 | 7,073 | 0 | 0 |
| `extra_hatches_combat` | the same, in an added combat | 9329 | 21,912 | 0 | 0 |
| `first_attackers` | a creature among the first combat's attackers | 10595 | 281,651 | 0 | 0 |
| `powers_compared` | an attacker of enough power | 10624 | 38,745 | 0 | 0 |

**Two are counted at the statement beside the one they are of**: `extra_hatches_main` at 10455 (`main_deaths = ...`) for the count on 10454, and `extra_hatches_untap` at 10491 (`run_hatches(...)`) for the one on 10490. The count's own line, `hatches_per_egg = 1 + len(...)`, is there twice in the function in the same words, and a place is found by a text that is there once. Nothing stands between the two lines, so the one is come to as often as the other.

`test_the_counters_are_the_calls_the_interpreter_sees` holds each of the 44 to a second count, by the interpreter's calls or, for a place inside a function, by the conditions beside it in a counting copy of the source, and names the counters that a deck never moves.

### Edits that were called equal

All of `mutate.py` again, on the source of `broodfire-2` (`mutations_goldfish_step3_run3.txt`, 2026-12-31, 04:43 to 05:18 UTC, begun at a load of 5): 483 edits, the 239 of the steps before that the source still has and 244 of this step's. The control passes, 818 tests.

| Outcome | Edits |
|---|---|
| a test's assertion fails | **456** |
| no assertion fails, and an error ends a test that ran | 10: 23, 24, 44, 45, 46, 82, 87, 94, 369, 483 |
| not built: an edit of the steps before whose line has a `?` today | 1: 30; its like in today's words is 484, fails at an assertion (`_run4`) |
| survives | 16 |

- **Two that were called equal are not**, and are caught now: the engine's kills and hatches gone through with no Egg there (291 in run 1, 289 here), by the counts of the game's work; and haste not given to a card as it hatches (293, 291 here), which took a look for the card from the end away: `set_entry_ready_turn`.
- 400 is gone with its line. The fifteen others of run 1's 18: **Corrected 2026-12-31:** "are equal still" stood here, of all of them. **Eleven** are, by the reasons in the table there: 93, 100, 223, 270, 352, 386, 402, 405, 406, 409 and 424 here. None of them makes one search of Python's more or less (409 makes the list of the pool's mana that is left once more, 424 no longer reads one permanent's state). **Four are equal in result and differ in a search that nothing counts**, which is why no test sees them:

| Edit, run 3's number | What it does to the search |
|---|---|
| 243: the Staff on the commander not forgotten from game to game | whether the Staff is out is asked in later games before she is, where neither Python nor the port asks |
| 285: whether the Staff is out not asked | one test less, 0.48 a game (4,847; exporter 10379) |
| 299: no outlet asked for in the untap steps of the others | one or two tests less (10482, 10483; **Corrected 2026-12-31:** 10472 and 10473 stood here) |
| 359: the board's names for the card that sells a combat gathered anew | the names listed once more (10639) |


- **One of `KNOWN` survives**, 476: a maker of Eggs looked for in the turn that it came in. No game comes to it, since a land drop is before the turn's casts and hatches.
- The nineteen others of `KNOWN` fail at an assertion, 459 to 475, 477 and 478. **Corrected 2026-12-31:** "the first eight of them the forms of `broodfire-1`" stood here; 461, 463 and 464 were not (above). In its own words, with 461 for the whole of what it did with the first attackers, all seven fail at an assertion, and so does 462, the variation (`mutations_goldfish_step3_run5.txt`, 8 of 8, the control passing).

### A permanent that leaves from between others

`Board.leave` moved the places of the permanents behind the one that left. No game ran that: a fetch land leaves as it enters, so it is the last. `Board.leave_last` (`board.blood:334`) takes the last off and refuses another ("the battlefield: a permanent leaves that did not enter last", exit 2); the edit that lets the found land in first is stopped by it. The moving comes with its test when a deck needs it.

### Bounds

Two were missing at the binary's edge and at the encoder's.

| | Before | Observed | Now | Tests |
|---|---|---|---|---|
| The symbols of one kind in a cost | any number to 2^31 - 1, and the check of the tables wrote each symbol out in a list, as the binary's trace does | not run at that size: the list alone would be some 16 GiB by arithmetic | **100**, by the encoder before it writes any out, and by the binary as it reads the tables | 100 passes; 101 and a million are refused, for less than 1 MB of memory where a million written out take 8: `test_tables_whose_cost_has_too_many_symbols_are_refused_before_they_are_written_out` (**Corrected 2026-12-31:** it put nothing in the place of the function that writes them out, and asked for 2^31 - 1; it runs that function now, and fails for each kind without its bound, `mutations_goldfish_step3_adapter_run5.txt`, and for the hybrid symbols, which that function writes out, with the writing before the check, 8.3 MB held; what it measures is the memory that the call adds, also where memory is traced already: all three cases in `goldfish_written_first_step3_run4.txt`, each held to the kinds that have to fail and to why), `test_a_refusal`, `test_a_refusal_of_a_deck_with_a_hatch_engine` |
| The cards that double tokens | bounded only in the product with the Eggs that a deck can make, which is 0 for a deck that makes none | with 64 of them the binary stopped, exit 101, `blood trap: shift_out_of_bounds in goldfish:goldfish.Game.egg_multiplier`; with 30, 31 and 63 it played as Python does, and Python plays with 64 too (raw output not kept) | **30**, 2^30 tokens for one, by itself | 30 passes in a game that makes no Egg, 31 is refused: `test_thirty_token_doublers_in_a_game_that_makes_no_egg`, the two tests of refusals |

The comment in `hatch.blood` that said a shift that far gives 0 is corrected: it stops the binary.

### Two hands of the exporter's tests, on the binary

The exporter's tests of the hatch and of what sees a creature enter replace functions inside the game, so they cannot be played on the binary as they are. `tests/test_goldfish_replayed.py` deals the hands of two of them to it and holds what each turn's combats deal to literals, before it compares the record with Python's. The literals are worked by hand from what those tests say of the hand (which card is hatched, drawn and cast in which turn, and Elesh Norn's 5 and the One Drop's 3 of combat), in the test's docstring:

| The exporter's test | Combat, turns 1 to 6 | Fails, at the literal, with this edit of the source (`goldfish_hands_step3_run1.txt`) |
|---|---|---|
| `test_a_hatch_draws_and_its_card_waits_for_the_next_turn` | 0, 0, 9, 22, 31, 40 | nothing drawn as a creature enters: 0, 0, 9, then less; a hatched creature attacks in its turn: 9 in turn 2 |
| `test_elesh_norn_doubles_the_trigger_her_own_entry_included` | 0, 0, 0, 8, 8, 8 | nothing drawn: 5 in turn 4; a doubled trigger puts one counter: 6 from turn 4 |

A doubled trigger that draws one card fails neither: the second card can be cast in neither hand. **Corrected 2026-12-31:** "The records do show it" stood here, and nothing kept supports it: both tests, which compare the record too, pass with that edit, so the record of these six turns does not show it. The export's games do: the edit, 433, fails at an assertion of `test_the_exports_games_and_the_published_figures` (`mutations_goldfish_step3_run3.txt`).

### Reach and early exits

- **One condition was called impossible, and a table that the encoder takes reaches it**: the search from the end for the card that entered, with nothing on the battlefield (8715). A spell that is no permanent and has printed haste is asked for as it resolves (9271 to 9273), here in a deck without lands and with a commander that is never cast: `test_haste_for_a_spell_that_is_no_permanent_is_looked_for_on_an_empty_battlefield`. The reason of another did not say why (9291). Two more stood in `left.py` for conditions that the decks drawn at random do reach, so they were never printed (9382, 10460: a commander who is no permanent); they are out of it, and `test_a_commander_who_is_no_permanent_is_cast_and_never_there` is a game of its own for them. The other reasons of the kind were read again, and hold.
- Of 1,675 conditions 929 are read, 125 that the deck's own games leave without an outcome have it in the tests' games, and **313 never take one, none unexplained** (`goldfish_reach_tests_step3_run2`, `goldfish_reach_left_step3_run2.txt`): 69 impossible, 244 refused, as before.
- **Early exits**: 225 places and 162 loops (`goldfish_exits_step3_run4.txt`): 138 stop where Python stops, 63 pass nothing over, 18 ask the same by another structure, 2 leave something out, as before, and **4 differ in a search that nothing counts**. **Corrected 2026-12-31:** 137, 67, 19 and 2 stood here (`_run3`): the four of "Searches the port makes differently, known" were called equal, and whether the Staff is out (10379) a value, where it is a test that stops as Python's does. 17 lines can end a game with a refusal, and 9 raise one. The verdicts for the places above are corrected, and each "stops" of `hatch.blood` and `combat.blood` names the exporter's line, each looked up again. That a verdict is true is still by reading.

### The same checks on the new binary

| Check | Result | Raw, 2026-12-31 UTC |
|---|---|---|
| Parity and fidelity: the export's 10,000 games and 100,000 further ones a deck; records, questions with their CRC-32, four counters and the 44 | **110,000 of 110,000 equal, for each of the three decks** | `goldfish_parity_step3_broodfire-hatchery_run5`, `_zada-hedron-grinder_run5`, `_anvil-chorus_run5`, 05:19 to 05:23 |
| broodfire-hatchery on the patched Python, the 100,000 further games | records and libraries are the pinned Python's | `goldfish_parity_step3_patched_run3` against `goldfish_parity_step3_further_run2` |
| The published `goldfish` and `comboAssembly` sections, and the binary's own shuffles | equal as JSON text for each deck; 143 figures of broodfire-hatchery and zada-hedron-grinder and 133 of anvil-chorus, each mean within 5 standard errors of Python's | `goldfish_published_step3_run4.txt` |
| The exporter's own whole-game tests, and the two hands | 98 passed: 96 as before, and 2 | `goldfish_replayed_step3_run3.txt` |
| Decks drawn at random, ten games each | broodfire-hatchery's tables 4,800 of 4,800, zada-hedron-grinder's 400 of 400, anvil-chorus's 400 of 400 | `goldfish_random_decks_step3_broodfire_run3.txt`, `_zada-hedron-grinder_run3`, `_anvil-chorus_run3` |
| The goldfish suite, seven files, 320 games | **2,062 passed in 352 s**, begun at a load of 6.7 | `goldfish_tests_step3_run3.txt` |
| Lines covered, the same suite | 100% of each file of this port in `adapter/` but `goldfish_trace.py` (97%); 95% to 100% of those in `bench/`. Not covered: what `sys.monitoring` calls, whose counts tests read, and one early return; what `goldfish_parity.py`'s own processes play and a refusal; two refusals of `goldfish_compare.py`. **Five data files of processes that the tests started could not be read back** ("Combined 43 files, skipped 404, 5 files errored"): what only those five ran would stand as not covered, never as covered, so the shares can be too low and not too high | `goldfish_coverage_step3_run2.txt` |
| The 14 replayed tests that came with this deck, against this step's edits | each fails on 11 to 29 of the 245 edits, and at a literal of its own on 1 to 6 | `mutations_goldfish_step3_replayed_run2.txt` |
| The Python of the adapter and the bench | 95 edits, 31 of step 2's and 64 of this step's: 76 fail at an assertion, 13 stop at an exception, 3 at the harness's own assertion, 3 survive. Of the three, one is equal in counts and slower (80), one counts at another line of the same branch (85), and one was asked of tests that do not come to it: with the tests of the reach it fails (82, `mutations_goldfish_step3_adapter_run4.txt`) | `mutations_goldfish_step3_adapter_run3.txt` |
| Builds | three times, from the source's own folder, from a copy elsewhere and with an empty cache: the listed sha1 each time, 846,229 bytes; `blood check` and `blood lint` find nothing | `goldfish_builds_b31b5f4b_run1.txt` |
| Builds, from the source as it is handed over: a comment at the head of `tables.blood` was wrapped anew after the row above | from its own folder, from a copy and with an empty cache: `b31b5f4b392f55d77a6bf54281f6edd92df6b25d` each time, the listed one; `blood check` and `blood lint` find nothing | `goldfish_builds_b31b5f4b_run2.txt` |
| The goldfish suite, seven files, 320 games, before the last change of `tests/test_goldfish_tables.py` (the row below) | **2,062 passed in 692 s**, begun at a load of 33 (352 s in the row above, begun at 6.7) | `goldfish_tests_step3_run4.txt` |
| `tests/test_goldfish_tables.py` by itself, as it is handed over: how the memory of a refusal is measured has changed since the suite's run (a comment before that, after which the file was run too, raw output not kept) | **195 passed** | `goldfish_tables_tests_step3_run1.txt` |
| Allocations a game | 78 and 10.5 kB (`broodfire-1`: 71 and 9.6 kB), in all but 29 of 9,984 games: the seven more are the lists of who attacked first and of who could, which an added combat's searches go through. `allocs.sh` masks paths before it cuts a line since that run; as edited it was run once, with the same 16 lines of counts, raw output not kept | `goldfish_allocations_step3_run3.txt` |

- The fingerprint of a deck's 110,000 records and their libraries, all Python's (`records` in the `.json`), is that of `broodfire-1`'s run 4: `4746063e...f15d5f9` for broodfire-hatchery, `878cc392...0edce1c` for zada-hedron-grinder, `e4ab8503...54c1847` for anvil-chorus.
- **Counting on Python's side was slow, and is not now.** A place in a function was looked for anew for each game that was played by itself, and each count hashed the whole code of its function. The games and the counts are the same as before. **Corrected 2026-12-31:** the times that stood here had no raw output kept, and are taken out: how much faster it is, is not on record. The parity runs, the published sections, the 98 cases and the decks off broodfire-hatchery's tables were made before that, the decks off the two others and the suite after.

### Against `broodfire-1` and `zada-3`

The binaries in turn, 100,000 games off the export's 16 seeds, 6,250 each (**Corrected 2026-12-31:** "160 seeds" stood here, as in the files' headers), on the binary's own shuffles, trace off, 10 rounds, 2026-12-31, 05:36 to 05:42 UTC; median (least to most):

| `broodfire-2` over `broodfire-1` | broodfire-hatchery | zada-hedron-grinder | anvil-chorus |
|---|---|---|---|
| Instructions | **+1.35%** (+1.28% to +1.38%) | +0.27% (+0.25% to +0.28%) | +0.19% (+0.17% to +0.20%) |
| CPU time | **+1.3%** (+0.2% to +1.9%), more in 10 of 10 rounds | +0.3% (-0.6% to +1.0%), 7 of 10 | -0.7% (-1.9% to +1.3%), 2 of 10 |
| CPU seconds | 4.260 and 4.315 | 3.110 and 3.120 | 1.540 and 1.530 |
| Peak memory | +1.4% | +1.9% | +1.9% |
| Raw, load as a round starts | `goldfish_pairs_step3_broodfire_run1.txt`, 3.5 to 4.3 | `goldfish_pairs_step3_zada_run6.txt`, 3.9 to 4.7 | `goldfish_pairs_step3_anvil_run6.txt`, 3.7 to 3.8 |

| `broodfire-2` over `zada-3` | zada-hedron-grinder | anvil-chorus |
|---|---|---|
| Instructions | +5.1% (+5.0% to +5.1%) | +4.3% (+4.2% to +4.3%) |
| CPU time | **+2.8%** (+2.0% to +3.7%), more in 10 of 10 rounds | **+2.7%** (+2.0% to +4.0%), 10 of 10 |
| CPU seconds | 3.030 and 3.115 | 1.490 and 1.535 |
| Peak memory | +6.7% | +6.8% |
| `broodfire-1` over `zada-3` in the same rounds, CPU time | +2.6% (+2.0% to +4.3%) | +2.7% (+2.0% to +4.0%) |
| Raw, load as a round starts | `goldfish_pairs_step3_zada_run5.txt`, 5.8 to 12.2 | `goldfish_pairs_step3_anvil_run5.txt`, 4.4 to 5.3 |

- The answers are the same byte for byte, of each deck on every binary that plays it.
- **What the restored searches and their 21 counters more cost broodfire-hatchery is 1.3%**; for the two others it is not told from nothing in CPU time.
- The two landed decks' +4.5% and +2.6% above were taken at loads of 6 to 20. These rounds are quieter and agree with each other: +2.7% and +2.8%.
- **The counters cost**, in instructions of the whole process on 100,000 games of the binary's own shuffles, one core, against the same source without them: +0.8% for broodfire-hatchery (`goldfish_counting_step3_run2.txt`: 62.28 G and 61.76 G), +0.9% for anvil-chorus and +1.5% for zada-hedron-grinder (`goldfish_ablations_step3_run3.txt`: 24.85 G and 24.62 G, 49.42 G and 48.69 G). They stay in the timed binary, one binary for the three decks. What they cost in time, with Python's games or with 16 processes was not measured.
- **What the third deck costs the two others, taken apart again** (`goldfish_ablations_step3_run3.txt`, each side three times, every count kept), instructions without a part, over the source as it stands. The rows of the section above hold within 0.5 points:

| Left out | anvil-chorus | zada-hedron-grinder |
|---|---|---|
| that the board is read again where a permanent's combat or turn has changed | -1.4% | -0.7% |
| the 44 counters | -0.9% | -1.5% |
| the seventh kind of a cost, {R/G} | -0.45% | -0.8% |
| the cards out, listed for a combat | -0.4% | -0.2% |
| an ability's cost asked for at each payment | -0.3% | -0.2% |
| what is asked as a permanent enters | -0.1% | -0.1% |
| **all six** | **-3.4%** | **-3.25%** |
| nothing: `broodfire-2` over `zada-3` | +4.25% | +5.1% |
| all six, over `zada-3` | +0.75% | +1.65% |

### The benchmark on `broodfire-2`

Raw: `goldfish_compare_step3_broodfire_run4` (`.json` holds every sample), 2026-12-31, 05:23 to 05:36 UTC, begun at a load of 16. As run 3 of `broodfire-1` was made: the export's 10,000 games in 16 chunks, four sides in turn, n = 10 a side and layout after a warm-up round, each side let in by its records, on 18 cores. Load before a sample: 3.6 to 5.9 on one core, 4.2 to 13.9 with 16 processes. **Every round is quiet** by the rule of step 2 (all of it at a load under 18; `goldfish_quiet_rounds_step3_run3.txt`).

Median (least to most); pinned Python over the side, round by round, and the patched Python over it below that:

One core:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 30.98 (30.51 to 31.48) | 23.19 (22.76 to 23.28) | 0.428 (0.427 to 0.429) | 0.467 (0.463 to 0.472) |
| over pinned | | 1.3x (1.3x to 1.4x) | 72x (71x to 74x) | 66x (65x to 67x) |
| over patched | | | 54x (53x to 54x) | 50x (49x to 50x) |
| End to end, CPU s | 30.98 (30.51 to 31.49) | 23.19 (22.76 to 23.28) | 1.080 (1.069 to 1.106) | 2.243 (2.217 to 2.310) |
| over pinned | | 1.3x (1.3x to 1.4x) | 29x (28x to 29x) | 14x (13x to 14x) |
| over patched | | | 22x (21x to 22x) | 10x (10x to 10x) |
| End to end, wall s | 31.00 (30.52 to 31.51) | 23.21 (22.77 to 23.31) | 1.081 (1.070 to 1.157) | 2.244 (2.219 to 2.312) |
| over pinned | | 1.3x (1.3x to 1.4x) | 29x (26x to 29x) | 14x (13x to 14x) |
| over patched | | | 22x (20x to 22x) | 10x (10x to 10x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 71.1 (65.9 to 71.9) | 72.1 (71.5 to 72.1) | 109.3 (108.7 to 109.4) | 160.7 (160.4 to 161.6) |
| over pinned | | 1.0x (-1.1x to 1.0x) | -1.5x (-1.7x to -1.5x) | -2.3x (-2.4x to -2.2x) |
| over patched | | | -1.5x (-1.5x to -1.5x) | -2.2x (-2.3x to -2.2x) |
| Peak memory of what plays, MiB | 58.9 (58.5 to 59.2) | 59.4 (59.3 to 59.4) | 11.5 (11.5 to 11.5) | 36.3 (36.3 to 36.6) |
| over pinned | | 1.0x (1.0x to 1.0x) | 5.1x (5.1x to 5.1x) | 1.6x (1.6x to 1.6x) |
| over patched | | | 5.1x (5.1x to 5.2x) | 1.6x (1.6x to 1.6x) |

16 processes, a chunk each:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 41.56 (40.27 to 42.64) | 31.37 (30.80 to 32.83) | 0.466 (0.459 to 0.475) | 0.499 (0.495 to 0.511) |
| over pinned | | 1.3x (1.3x to 1.3x) | 89x (87x to 91x) | 83x (81x to 85x) |
| over patched | | | 68x (67x to 69x) | 63x (62x to 65x) |
| End to end, CPU s | 41.56 (40.28 to 42.64) | 31.37 (30.81 to 32.83) | 1.528 (1.506 to 1.566) | 2.718 (2.685 to 2.769) |
| over pinned | | 1.3x (1.3x to 1.3x) | 27x (26x to 28x) | 15x (15x to 16x) |
| over patched | | | 21x (20x to 21x) | 12x (11x to 12x) |
| End to end, wall s | 2.765 (2.699 to 2.850) | 2.104 (2.048 to 2.199) | 1.054 (1.037 to 1.086) | 2.201 (2.168 to 2.238) |
| over pinned | | 1.3x (1.3x to 1.3x) | 2.6x (2.6x to 2.7x) | 1.3x (1.2x to 1.3x) |
| over patched | | | 2.0x (2.0x to 2.0x) | 1.0x (-1.1x to 1.0x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 773.9 (772.9 to 774.6) | 764.0 (762.2 to 765.4) | 154.4 (153.3 to 155.5) | 204.0 (201.7 to 207.4) |
| over pinned | | 1.0x (1.0x to 1.0x) | 5.0x (5.0x to 5.0x) | 3.8x (3.7x to 3.8x) |
| over patched | | | 4.9x (4.9x to 5.0x) | 3.7x (3.7x to 3.8x) |
| Peak memory of what plays, MiB, added, an upper bound | 708.6 (708.2 to 709.6) | 698.9 (697.3 to 700.1) | 60.3 (60.0 to 60.5) | 81.2 (81.2 to 81.6) |
| over pinned | | 1.0x (1.0x to 1.0x) | 12x (12x to 12x) | 8.7x (8.7x to 8.7x) |
| over patched | | | 12x (12x to 12x) | 8.6x (8.6x to 8.6x) |

**Which figure to quote for this deck**, less CPU time, beside the run before of `broodfire-1`:

| | `broodfire-2`, over pinned and patched Python | Load | `broodfire-1`, run 3 | Load |
|---|---|---|---|---|
| **The engine on the same games, one core** | **66x and 50x** (66.3x, 49.6x) | 4 to 6 | 66.9x, 51.7x | 4 to 11 |
| the same, 16 processes | 83x and 63x (83.2x, 62.6x) | 4 to 14 | 84.1x, 63.4x | 11 to 26 |
| The engine on its own shuffles, one core | 72x and 54x (72.4x, 54.2x) | 4 to 6 | 71.6x, 55.6x | 4 to 11 |
| the same, 16 processes | 89x and 68x (89.1x, 67.7x) | 4 to 14 | 89.1x, 67.0x | 11 to 26 |
| End to end on its own shuffles, one core | 29x and 22x (28.7x, 21.5x) | 4 to 6 | 28.2x, 21.8x | 4 to 11 |
| the same, 16 processes | 27x and 21x (27.2x, 20.6x) | 4 to 14 | 27.1x, 20.5x | 11 to 26 |
| End to end, wall time, quiet rounds, one core | 29x and 22x (28.7x, 21.5x; 10 rounds) | 4 to 6 | 28.1x, 21.9x (10 rounds) | 4 to 11 |
| the same, 16 processes | 2.6x and 2.0x (2.60x, 1.99x; 10 rounds) | 4 to 14 | 2.64x, 2.00x (6 rounds) | 11 to 15 |

- **The multiples are those of `broodfire-1` within 5%**, some up and some down: what the restored searches cost is measured between the two binaries, above, not here.
- The seconds are less for every side than in run 3, on a quieter machine: pinned Python's 30.98 s and 32.14 s, Blood's 0.467 s and 0.486 s on the same games.
- One process is still the better layout in CPU time, 1.08 s end to end against 1.53 s, and 16 processes save nearly nothing in wall time: 1.08 s and 1.05 s. Of Blood's end-to-end CPU time Python's share is 60% on one core, 69% with 16 processes; on Python's games 79% and 82% (medians of the ten rounds: 60.3%, 69.5%, 79.1%, 81.6%).
- The peak memory end to end is 1.5x either Python's on one core by the median, and 5.0x and 4.9x less with 16 processes; both are the processes' peaks added, an upper bound.

### What the port does not repeat, measured again

`passes.py` again, beside the source of `broodfire-2` (1,600 games, elements a game, `goldfish_passes_step3_broodfire-hatchery_run2.txt`). One row differs from the section above: who could attack in the first combat and who can now, in the combats that are added (10595, 10596), is 58.6 a game in Python and 58.6 in the port, nothing left out, where 3.7 were. The passes left out are together 12,819 a game of 35,605, 36% as before. It is an approximate inventory by counts of elements, with the limits stated there.

### Runs, and what they replace

- What this section names was made on `broodfire-2`, or asks Python alone. It takes the place of the same checks on `broodfire-1` above, whose files stay: `goldfish_parity_step3_*_run4`, `_patched_run2`, `_further_run1`, `goldfish_published_step3_run3.txt`, `goldfish_replayed_step3_run2.txt`, `goldfish_random_decks_step3_*_run2.txt`, `goldfish_tests_step3_run2.txt`, `goldfish_coverage_step3_run1.txt`, `goldfish_reach_tests_step3_run1`, `goldfish_reach_left_step3_run1.txt`, `goldfish_totals_step3_run1.txt`, `goldfish_passes_step3_broodfire-hatchery_run1.txt`, `goldfish_exits_step3_run2.txt`, `goldfish_allocations_step3_run2.txt`, `goldfish_counted_step3_*_run2.txt`, `goldfish_counting_step3_run1.txt`, `goldfish_ablations_step3_run2.txt`, and the edits' `mutations_goldfish_step3_run1.txt` and `_run2`, `_adapter_run1` and `_run2`, `_replayed_run1`.
- `goldfish_compare_step3_broodfire_run3` is `broodfire-1`'s benchmark and stands as that. The pairs of `broodfire-1` over `zada-3` (`goldfish_pairs_step3_*_run4.txt`) stand too; `_run5` holds the same pair on a quieter machine.
- `mutations_goldfish_step3_adapter_run4.txt` is one edit of `_run3`, with the tests of the reach among those that are asked.
- One change came after the runs of the replayed tests and of the suite: the two hands' tests compare with the literals before they compare with Python's record, and not after. They were run again as they are now (`goldfish_hands_step3_run1.txt`).
- **Made later on 2026-12-31**: `mutations_goldfish_step3_run5.txt`, `goldfish_counted_step3_*_run4.txt`, `goldfish_forms_step3_run3.txt` (`_run1` and `_run2` are the same runs, which printed less of what was counted), `goldfish_exits_step3_run4.txt`, `mutations_goldfish_step3_adapter_run5.txt`, `goldfish_written_first_step3_run1.txt`, `goldfish_written_first_step3_run3.txt` (in the place of `_run1`, one of the three cases, and of `_run2`, whose case of memory traced already could not fail), `goldfish_tables_tests_step3_run1.txt`, `goldfish_builds_b31b5f4b_run2.txt` and `goldfish_tests_step3_run4.txt`. No line of the Blood source changed for them, and no parity and no time was measured again. `goldfish_exits_step3_run3.txt` is replaced; of `goldfish_counted_step3_*_run3.txt` the three forms named above are, and of `mutations_goldfish_step3_run3.txt` 461, 463 and 464.

### Limits of what this section says

- **What nothing counts is held by reading alone**: a search, or a part of one, that differs inside a call that both sides count ("Searches the port makes differently, known").
- **One package more was fetched, once**: `pyflakes`, by `uv run --with`, to look for names that nothing uses in this step's Python. It went into uv's cache and into no environment or file of the repository; the leave to install covers the Blood toolchain, and it is not used again. No raw output was kept and no figure rests on it.

### Step 3 applied to the work branch

2026-12-31, step 3 applied to commit `2a119942`, which has steps 1 and 2 in it. Source, adapter, scripts and tests are as handed over.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| `broodfire-2` built three times, 09:10 UTC | in place, from another folder into another, and with an empty cache: `b31b5f4b392f55d77a6bf54281f6edd92df6b25d`, the listed one, 846,229 bytes. `blood check` and `blood lint` find nothing; `anvil-2` and `zada-3` have their listed sha1s | 12 s, all of it | 30 before, 30 after | `goldfish_builds_b31b5f4b_run3.txt` |
| Quick, every test file, the mana engine's and the goldfish's, the seven binaries, `anvil-2`, `zada-3` and `broodfire-2`, 320 games a deck, 09:10 to 09:21 UTC | 4,100 passed: the mana engine's 2,038 and the goldfish's 2,062, `test_every_early_exit_has_a_verdict` and `test_the_counters_are_the_calls_the_interpreter_sees` among them | 659.17 s | 28 before, 11 after | `goldfish_quick_all_labels_run4.txt` |

- **Not run again here**: parity on the export's 10,000 games and on the 100,000 further ones of each deck, the patched Python's, the published sections, the separate campaigns of 4,800, 400 and 400 random decks (the suite above draws its own, 40 of each kind for each binary and deck, and five picked by seed), the mutations, the coverage, the reach and every benchmark. Their figures are those of the runs above, on a binary of the same sha1.
- The suite's time is no measure of speed: other work on the machine took its load from 28 to 11 meanwhile.

**Added after it, 2026-12-31.** No line of the Blood source changed.

| Run | Result | Raw |
|---|---|---|
| `written_first.py`, its three cases | as each has to be. The script took any failure of the test for the right one before; now the three tests have to run, those fail that have to, and each for its reason: without the bound all three kinds, `DID NOT RAISE`; with the writing first the hybrid symbols alone, 8,292,355 bytes held | `goldfish_written_first_step3_run4.txt` |
| `mutate.py 1 0 485`: step 2's edit 170, a sort of the attackers that does not keep equals in their order, on the line as it stands today, `combat.blood:182` | fails at an assertion, in a deck drawn at random (`test_a_deck_drawn_at_random`); the control passes, 818 tests | `mutations_goldfish_step3_run6.txt` |
| `test_goldfish_tables.py` 195, `test_goldfish_replayed.py` at 320 games 94, `test_stages.py` 14; of `test_goldfish_blood.py` the refusal of a binary that is not the listed one and the list of early exits, 7 | 303 and 7 passed | `goldfish_tests_step3_run5.txt` |

**The commit and the rebuild from it, 2026-12-31.**

| Run | Result | Time | Load (1 min) | Raw |
|---|---|---|---|---|
| `test_goldfish_blood.py`, `test_stages.py`, `test_goldfish_tables.py` and `test_goldfish_wire.py` at 320 games on the state as committed, 09:37 to 09:41 UTC | 1,917 passed | 224.95 s | 13 before, 18 after | not kept |
| Rebuild from the commit, 09:41 UTC: `goldfish/` of `78d35e91` unpacked by `git archive` into an empty folder and built with `--lto thin` into a file named `goldfish` | sha1 `b31b5f4b392f55d77a6bf54281f6edd92df6b25d`, the one measured; the entry's commit is then written in | | 14 at 09:41 | not kept |
| The same build into a file of another name, made first by mistake | sha1 `67f716f0361b0895ceebc7722ace7e740016dff6`: the file's name is part of the binary, as the README says of both packages | | 15 at 09:41 | not kept |

## Step 4: the faithful port of the three decks, on one binary

2026-12-31, commit `6d2bdc73`. No Blood source and no adapter changed, and no binary is new; tests were added, 17 of them, for `summary.py`, which makes this section's figures. The binary `broodfire-2` (sha1 `b31b5f4b392f55d77a6bf54281f6edd92df6b25d`) plays the three decks. Until here each deck's figures were of the binary made for it.

### What was run

anvil-chorus and zada-hedron-grinder on `broodfire-2`, by the settings of broodfire-hatchery's run 4 of step 3 ("The benchmark on `broodfire-2`"): `bench/goldfish_compare.py`, the export's 10,000 games in 16 chunks, four sides in turn (pinned Python, the Python with the owner's speed-up patch, exporter sha1 `b2525297...`, Blood on its own shuffles and on Python's games), one core and then 16 processes, 10 pairs after a warm-up round, each side let in by its records, on 18 cores. The patched exporter's 100,000 further games are those of steps 1 and 2 (`goldfish_parity_patched_run1.json`, `_run3.json`), by the same two exporters. One run at a time.

**broodfire-hatchery was not run again**: its run 4 is on this binary and is the figure, 10 pairs, each round of them quiet (`goldfish_compare_step3_broodfire_run4`).

| Run | Time, UTC | Load as it began | Load before a sample: one core; 16 processes | Quiet rounds of ten: one core; 16 processes | Raw |
|---|---|---|---|---|---|
| anvil-chorus, run 1 | 09:43 to 09:56 | 13 | 12 to 29; 18 to 29 | 1; 0 | `goldfish_compare_step4_anvil_run1` |
| anvil-chorus, run 2 | 10:23 to 10:34 | 16 | 12 to 31; 12 to 17 | 1; 10 | `goldfish_compare_step4_anvil_run2` |
| zada-hedron-grinder, run 1 | 09:58 to 10:20 | 23 | 9 to 34; 16 to 22 | 2; 2 | `goldfish_compare_step4_zada_run1` |
| zada-hedron-grinder, run 2 | 10:34 to 10:55 | 17 | 8 to 39; 33 to 52 | 5; 0 | `goldfish_compare_step4_zada_run2` |

- **Other work ran on the machine throughout**, more than in broodfire-hatchery's run (load 4 to 14). Quiet is step 2's rule: every sample of a round at a one-minute load under 18 (`goldfish_quiet_rounds_step4_run1.txt`).
- **Each deck was run twice, and no third time.** Run 1 of anvil-chorus had one quiet round in 20, and its multiples with 16 processes were up to 15% under those of `anvil-2`, where the pairs of binaries tell of about 5% on one core. Run 1 of zada-hedron-grinder had four in 20, and pinned Python took 16% more CPU time on one core than in run 6 where the patched one took the same. The first runs were to be started at a load under 25; the second ones were set to start under 18.
- **What is quoted: both runs of a deck, pooled.** CPU time, memory and Python's part: the medians over the 20 pairs of both runs. Wall time: over the quiet rounds of both, with how many there are, and over all 20. A figure over fewer than four rounds is given with their number and is not to be leant on.
- **Corrected 2026-12-31:** the first presentation of this step quoted one run for each layout, the one with more quiet rounds: run 2, and run 1 for zada-hedron-grinder with 16 processes. That rule was set after run 1 had been read, so it was not independent of the figures. Pooling took its place on 2026-12-31; no run was left out and none was added. Each run's own figures stand beside each other below.

Medians, multiples and shares are made off the samples by `goldfish_step4_scripts/summary.py`; a test holds it to an example worked by hand. It refuses a run that is not whole, and does not pool two runs unless they agree on the deck, the numbers of games and pairs, the binary (label, flags and sha1), the Python's version, the exporter's sha1 of each of the four sides, the digest of the games that each side was let in by, the patched Python's further 100,000 included, and the digest of each side's merged result; the two runs of each deck do. The pooled figures: `goldfish_summary_step4_run3.txt` (`_run2` is the same without the row of the process that asks; `_run4` is by the script as it is now, which compares the Python, Blood's exporters and the games let in too, with each figure the same). Each run by itself, in full: `goldfish_summary_step4_run1.txt`, by the script as it was, which took names for paths. The quiet rounds of each run, and the medians over them, are by step 2's `quiet.py` (`goldfish_quiet_rounds_step4_run1.txt`); `summary.py` pools them by the same rule. Each figure is rounded once, from the median itself; where there is one quiet round, the figure is that one observation and no median.

### The three decks on `broodfire-2`

Over pinned and over patched Python, medians of the paired ratios. **One binary, but not one run**: broodfire-hatchery's was begun between four and five and a quarter hours before the others, on a quieter machine, so a deck is to be set beside another with care.

| | anvil-chorus, both runs | zada-hedron-grinder, both runs | broodfire-hatchery, step 3's run 4 |
|---|---|---|---|
| Pairs, and load before a sample: one core; 16 processes | 20; 12 to 31; 12 to 29 | 20; 8 to 39; 16 to 52 | 10; 4 to 6; 4 to 14 |
| **The engine on Python's exact games, CPU, one core** | **104x and 69x** (104x, 68.7x) | **105x and 75x** (105x, 74.9x) | **66x and 50x** (66.3x, 49.6x) |
| the same, 16 processes | 109x and 75x (109x, 75.5x) | 119x and 84x (119x, 84.1x) | 83x and 63x (83.2x, 62.6x) |
| The engine on its own shuffles, CPU, one core | 129x and 85x (129x, 84.8x) | 129x and 85x (129x, 85.1x) | 72x and 54x (72.4x, 54.2x) |
| the same, 16 processes | 123x and 84x (123x, 84.0x) | 130x and 91x (130x, 91.3x) | 89x and 68x (89.1x, 67.7x) |
| **End to end on its own shuffles, CPU, one core** | **25x and 17x** (24.6x, 16.5x) | **39x and 26x** (39.1x, 26.0x) | **29x and 22x** (28.7x, 21.5x) |
| the same, 16 processes | 21x and 14x (20.6x, 14.4x) | 29x and 20x (29.2x, 20.1x) | 27x and 21x (27.2x, 20.6x) |
| End to end on its own shuffles, wall, one core, quiet rounds | 26x and 16x (26.0x, 16.3x), **two rounds**, load 12 to 14 | 39x and 28x (39.2x, 27.6x), 7 rounds, load 8 to 16 | 29x and 22x (28.7x, 21.5x), 10 rounds, load 4 to 6 |
| the same, all rounds | 24x and 16x (24.3x, 16.3x), 20 rounds, load 12 to 31 | 40x and 26x (40.3x, 26.2x), 20 rounds, load 8 to 39 | the same ten |
| End to end on its own shuffles, wall, 16 processes, quiet rounds | 2.3x and 1.5x (2.25x, 1.55x), 10 rounds, load 12 to 17 | 3.2x and 2.1x (3.25x, 2.08x), **two rounds**, load 16 to 18 | 2.6x and 2.0x (2.60x, 1.99x), 10 rounds, load 4 to 14 |
| the same, all rounds | 2.4x and 1.6x (2.43x, 1.63x), 20 rounds, load 12 to 29 | 3.3x and 2.4x (3.26x, 2.36x), 20 rounds, load 16 to 52 | the same ten |
| End to end, peak memory, one core, an upper bound for Blood | -1.6x on both (108.9 MiB for 67.2 and 69.3) | -1.7x and -1.6x (109.5 MiB for 65.8 and 66.5) | -1.5x on both (109.3 MiB for 71.1 and 72.1) |
| the same, 16 processes, an upper bound for each side | 5.1x and 5.0x less (152.0 MiB for 768.7 and 762.4) | 4.9x less on both (153.6 MiB for 757.5 and 757.6) | 5.0x and 4.9x less (154.4 MiB for 773.9 and 764.0) |
| Python's part of Blood's CPU time end to end, own shuffles: one core; 16 processes | 81%; 83% (80.7%, 83.1%) | 69%; 78% (69.2%, 78.0%) | 60%; 69% (60.3%, 69.5%) |
| the same, on Python's games | 90%; 91% (90.3%, 90.5%) | 85%; 87% (85.0%, 86.9%) | 79%; 82% (79.1%, 81.6%) |

- A figure and the one in brackets are both rounded from the median itself: 1.549 is 1.5x and 1.55x.
- In seconds on one core, pinned Python, patched Python and Blood on the same games, medians: anvil-chorus 23.04, 15.36 and 0.212; zada-hedron-grinder 43.82, 30.29 and 0.408; broodfire-hatchery 30.98, 23.19 and 0.467.
- **On Python's games with 16 processes Blood loses to the patched Python in wall time end to end, on each of the three decks, in the quiet rounds**: anvil-chorus -1.5x (-1.49x; 10 rounds, load 12 to 17), zada-hedron-grinder -1.05x (two rounds, load 16 to 18, one lost and one level: -1.10x and 1.01x) and broodfire-hatchery -1.04x (10 rounds, load 4 to 14). Over all 20 rounds it is -1.3x for anvil-chorus (-1.34x; load 12 to 29), and for zada-hedron-grinder alone a gain, 1.17x (load 16 to 52). Over pinned Python, quiet rounds and then all: anvil-chorus -1.02x and 1.06x, zada-hedron-grinder 1.50x and 1.59x, broodfire-hatchery 1.26x, all quiet. An export would play the binary's own shuffles, the rows above.
- The peaks are the processes' own, added, and need not meet.

### The two runs beside each other

Over pinned and patched Python, each run's own medians, ten rounds, then the 20 pooled. A figure over quiet rounds has their number; those marked "one", anvil-chorus's on one core in each run, are single observations and not medians:

| | anvil-chorus, run 1 | run 2 | both | zada-hedron-grinder, run 1 | run 2 | both |
|---|---|---|---|---|---|---|
| The engine on the same games, one core | 103x, 68.7x | 105x, 69.9x | **104x, 68.7x** | 116x, 73.4x | 99.9x, 75.2x | **105x, 74.9x** |
| the same, 16 processes | 105x, 70.9x | 113x, 77.9x | **109x, 75.5x** | 120x, 83.7x | 118x, 84.7x | **119x, 84.1x** |
| The engine on its own shuffles, one core | 128x, 84.2x | 129x, 85.5x | **129x, 84.8x** | 134x, 84.8x | 118x, 88.5x | **129x, 85.1x** |
| the same, 16 processes | 117x, 81.7x | 136x, 92.7x | **123x, 84.0x** | 131x, 92.9x | 130x, 91.0x | **130x, 91.3x** |
| End to end on its own shuffles, CPU, one core | 24.5x, 16.6x | 25.0x, 16.4x | **24.6x, 16.5x** | 41.1x, 26.0x | 37.5x, 27.3x | **39.1x, 26.0x** |
| the same, 16 processes | 19.9x, 13.9x | 22.8x, 15.6x | **20.6x, 14.4x** | 29.3x, 20.8x | 28.5x, 19.6x | **29.2x, 20.1x** |
| End to end, wall, one core, all rounds | 22.9x, 16.3x | 26.1x, 16.3x | **24.3x, 16.3x** | 41.6x, 25.3x | 37.6x, 28.5x | **40.3x, 26.2x** |
| the same, quiet rounds | 25.7x, 14.9x (one) | 26.3x, 17.8x (one) | **26.0x, 16.3x** (two) | 46.8x, 27.5x (two) | 35.9x, 27.6x (5) | **39.2x, 27.6x** (7) |
| End to end, wall, 16 processes, all rounds | 2.73x, 1.87x | 2.25x, 1.55x | **2.43x, 1.63x** | 3.25x, 2.26x | 3.34x, 2.37x | **3.26x, 2.36x** |
| the same, quiet rounds | none | 2.25x, 1.55x (10) | **2.25x, 1.55x** (10) | 3.25x, 2.08x (two) | none | **3.25x, 2.08x** (two) |

By the sides' medians alone, not by pairs, the pooled wall time on one core is 26.0x and 17.6x for anvil-chorus and 42.3x and 28.7x for zada-hedron-grinder: with a load that changes within a round the two ways differ.

### The runs pooled, in full

Median (least to most) over the 20 rounds of both runs, the multiples round by round; the peaks of the processes added. anvil-chorus, one core, load 12 to 31:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 23.04 (18.53 to 29.79) | 15.36 (12.48 to 17.47) | 0.180 (0.155 to 0.195) | 0.212 (0.191 to 0.238) |
| over pinned | | 1.49x (1.21x to 2.28x) | 129x (104x to 189x) | 104x (84.0x to 147x) |
| over patched | | | 84.8x (79.4x to 94.2x) | 68.7x (62.0x to 78.3x) |
| End to end, CPU s | 23.04 (18.53 to 29.80) | 15.37 (12.48 to 17.47) | 0.920 (0.780 to 1.033) | 2.227 (1.939 to 2.473) |
| over pinned | | 1.49x (1.21x to 2.28x) | 24.6x (20.1x to 38.1x) | 10.0x (8.25x to 14.6x) |
| over patched | | | 16.5x (15.2x to 18.2x) | 6.76x (6.25x to 7.36x) |
| End to end, wall s | 26.36 (18.56 to 44.96) | 17.79 (12.53 to 29.15) | 1.012 (0.781 to 2.098) | 2.441 (1.940 to 4.803) |
| over pinned | | 1.47x (-1.13x to 3.41x) | 24.3x (14.9x to 57.3x) | 9.52x (6.27x to 21.7x) |
| over patched | | | 16.3x (13.9x to 24.9x) | 6.53x (5.51x to 10.3x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 67.2 (65.4 to 71.9) | 69.3 (52.1 to 73.6) | 108.9 (106.9 to 113.0) | 168.4 (152.9 to 173.3) |
| over pinned | | -1.03x (-1.12x to 1.30x) | -1.62x (-1.69x to -1.49x) | -2.48x (-2.58x to -2.25x) |
| over patched | | | -1.56x (-2.17x to -1.47x) | -2.39x (-2.94x to -2.30x) |
| Peak memory of what plays, MiB | 54.0 (50.8 to 59.7) | 56.0 (50.1 to 59.6) | 11.3 (10.1 to 12.9) | 38.0 (36.9 to 39.0) |
| over pinned | | 1.00x (-1.17x to 1.09x) | 4.71x (4.02x to 5.45x) | 1.43x (1.34x to 1.60x) |
| over patched | | | 5.01x (4.05x to 5.72x) | 1.49x (1.30x to 1.61x) |
| Peak memory of the Python process that asks, MiB | 67.2 (65.4 to 71.9) | 69.3 (52.1 to 73.6) | 97.4 (95.5 to 100.1) | 130.2 (114.6 to 134.2) |
| over pinned | | -1.03x (-1.12x to 1.30x) | -1.45x (-1.52x to -1.34x) | -1.92x (-2.00x to -1.69x) |
| over patched | | | -1.41x (-1.92x to -1.32x) | -1.86x (-2.20x to -1.73x) |

anvil-chorus, 16 processes, a chunk each, load 12 to 29:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 26.77 (25.03 to 28.77) | 18.42 (17.57 to 19.98) | 0.220 (0.189 to 0.244) | 0.243 (0.224 to 0.286) |
| over pinned | | 1.46x (1.37x to 1.53x) | 123x (115x to 142x) | 109x (94.3x to 120x) |
| over patched | | | 84.0x (77.9x to 95.6x) | 75.5x (65.6x to 81.8x) |
| End to end, CPU s | 26.77 (25.03 to 28.78) | 18.42 (17.57 to 19.99) | 1.285 (1.127 to 1.471) | 2.520 (2.367 to 2.925) |
| over pinned | | 1.46x (1.37x to 1.53x) | 20.6x (18.6x to 23.7x) | 10.4x (9.02x to 11.3x) |
| over patched | | | 14.4x (13.1x to 16.1x) | 7.06x (6.26x to 7.74x) |
| End to end, wall s | 2.392 (1.853 to 4.636) | 1.797 (1.321 to 3.133) | 1.105 (0.926 to 1.343) | 2.282 (2.118 to 2.940) |
| over pinned | | 1.44x (-1.12x to 2.11x) | 2.43x (1.63x to 4.18x) | 1.06x (-1.32x to 1.80x) |
| over patched | | | 1.63x (1.33x to 2.82x) | -1.34x (-1.71x to 1.37x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 768.7 (767.0 to 771.6) | 762.4 (760.3 to 763.7) | 152.0 (149.4 to 156.5) | 203.8 (198.0 to 211.8) |
| over pinned | | 1.01x (1.00x to 1.01x) | 5.05x (4.91x to 5.15x) | 3.77x (3.64x to 3.90x) |
| over patched | | | 5.02x (4.87x to 5.10x) | 3.74x (3.60x to 3.85x) |
| Peak memory of what plays, MiB | 703.5 (702.3 to 704.6) | 697.1 (695.6 to 698.3) | 58.8 (57.9 to 60.5) | 81.4 (80.1 to 83.4) |
| over pinned | | 1.01x (1.01x to 1.01x) | 12.0x (11.6x to 12.2x) | 8.64x (8.43x to 8.78x) |
| over patched | | | 11.9x (11.5x to 12.0x) | 8.56x (8.36x to 8.70x) |
| Peak memory of the Python process that asks, MiB | 65.3 (64.4 to 68.3) | 65.3 (64.4 to 66.6) | 93.5 (91.0 to 96.0) | 122.5 (117.7 to 129.6) |
| over pinned | | 1.00x (-1.03x to 1.04x) | -1.43x (-1.49x to -1.36x) | -1.89x (-1.98x to -1.75x) |
| over patched | | | -1.43x (-1.47x to -1.41x) | -1.88x (-1.99x to -1.80x) |

zada-hedron-grinder, one core, load 8 to 39:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 43.82 (34.82 to 53.89) | 30.29 (24.19 to 40.07) | 0.347 (0.311 to 0.385) | 0.408 (0.353 to 0.439) |
| over pinned | | 1.43x (1.01x to 1.86x) | 129x (98.2x to 152x) | 105x (88.2x to 132x) |
| over patched | | | 85.1x (67.1x to 110x) | 74.9x (60.4x to 91.4x) |
| End to end, CPU s | 43.82 (34.82 to 53.90) | 30.29 (24.19 to 40.08) | 1.127 (0.971 to 1.312) | 2.730 (2.343 to 3.136) |
| over pinned | | 1.43x (1.01x to 1.86x) | 39.1x (29.8x to 46.6x) | 16.1x (12.6x to 20.1x) |
| over patched | | | 26.0x (22.9x to 35.0x) | 11.0x (8.92x to 14.1x) |
| End to end, wall s | 51.32 (34.93 to 92.15) | 34.79 (24.21 to 71.74) | 1.213 (0.972 to 3.430) | 2.940 (2.345 to 5.993) |
| over pinned | | 1.43x (-1.25x to 2.19x) | 40.3x (16.7x to 78.1x) | 15.0x (7.37x to 34.7x) |
| over patched | | | 26.2x (10.7x to 67.2x) | 10.9x (6.14x to 26.1x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 65.8 (59.8 to 72.2) | 66.5 (64.6 to 71.7) | 109.5 (108.0 to 113.8) | 176.9 (165.8 to 179.4) |
| over pinned | | 1.00x (-1.11x to 1.09x) | -1.66x (-1.84x to -1.53x) | -2.60x (-2.99x to -2.36x) |
| over patched | | | -1.65x (-1.71x to -1.54x) | -2.66x (-2.74x to -2.40x) |
| Peak memory of what plays, MiB | 51.1 (49.1 to 58.8) | 51.8 (48.9 to 58.9) | 11.6 (10.7 to 13.0) | 42.4 (41.0 to 43.8) |
| over pinned | | 1.01x (-1.18x to 1.13x) | 4.47x (3.87x to 5.09x) | 1.22x (1.15x to 1.42x) |
| over patched | | | 4.60x (3.75x to 4.97x) | 1.23x (1.14x to 1.40x) |
| Peak memory of the Python process that asks, MiB | 65.8 (59.8 to 72.2) | 66.5 (64.6 to 71.7) | 98.1 (96.6 to 102.0) | 135.0 (123.1 to 136.9) |
| over pinned | | 1.00x (-1.11x to 1.09x) | -1.48x (-1.64x to -1.38x) | -1.98x (-2.27x to -1.75x) |
| over patched | | | -1.47x (-1.52x to -1.37x) | -2.03x (-2.09x to -1.80x) |

zada-hedron-grinder, 16 processes, load 16 to 52:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 48.73 (46.18 to 60.12) | 34.56 (32.81 to 42.32) | 0.385 (0.343 to 0.442) | 0.415 (0.383 to 0.487) |
| over pinned | | 1.41x (1.34x to 1.52x) | 130x (118x to 145x) | 119x (106x to 130x) |
| over patched | | | 91.3x (85.7x to 100x) | 84.1x (76.1x to 91.0x) |
| End to end, CPU s | 48.73 (46.18 to 60.13) | 34.57 (32.81 to 42.32) | 1.753 (1.517 to 2.190) | 3.169 (2.905 to 3.909) |
| over pinned | | 1.41x (1.34x to 1.52x) | 29.2x (25.1x to 32.5x) | 15.4x (13.4x to 17.1x) |
| over patched | | | 20.1x (18.2x to 22.9x) | 10.9x (9.54x to 12.0x) |
| End to end, wall s | 4.310 (3.196 to 23.325) | 3.307 (2.363 to 13.502) | 1.360 (1.169 to 2.440) | 2.736 (2.500 to 4.452) |
| over pinned | | 1.41x (-1.07x to 1.98x) | 3.26x (2.68x to 11.1x) | 1.59x (1.23x to 6.73x) |
| over patched | | | 2.36x (1.95x to 6.21x) | 1.17x (-1.10x to 3.39x) |
| End to end, peak memory, MiB, the processes' peaks added, an upper bound | 757.5 (664.9 to 764.5) | 757.6 (665.3 to 760.2) | 153.6 (148.2 to 157.4) | 212.7 (201.6 to 219.9) |
| over pinned | | 1.00x (-1.11x to 1.04x) | 4.91x (4.36x to 5.01x) | 3.53x (3.13x to 3.73x) |
| over patched | | | 4.92x (4.44x to 5.00x) | 3.55x (3.25x to 3.70x) |
| Peak memory of what plays, MiB | 692.3 (617.8 to 693.5) | 692.4 (619.0 to 693.6) | 59.8 (57.8 to 61.2) | 85.3 (84.8 to 88.8) |
| over pinned | | 1.00x (-1.09x to 1.03x) | 11.5x (10.3x to 11.8x) | 7.94x (7.01x to 8.16x) |
| over patched | | | 11.5x (10.4x to 11.8x) | 8.06x (7.03x to 8.16x) |
| Peak memory of the Python process that asks, MiB | 65.0 (46.4 to 71.5) | 64.9 (46.3 to 66.6) | 93.8 (89.8 to 96.9) | 127.6 (114.7 to 131.4) |
| over pinned | | 1.00x (-1.43x to 1.12x) | -1.45x (-2.07x to -1.31x) | -1.98x (-2.76x to -1.62x) |
| over patched | | | -1.45x (-1.94x to -1.41x) | -1.97x (-2.49x to -1.77x) |

broodfire-hatchery's: "The benchmark on `broodfire-2`", above.

### How the two decks moved from their own binaries' runs

The engine alone, CPU: the 20 pairs on `broodfire-2` beside the ten of run 4 on `anvil-2` and of run 6 on `zada-3`. A side's change is that of its median between runs at other hours and loads:

| | anvil-chorus, one core | 16 processes | zada-hedron-grinder, one core | 16 processes |
|---|---|---|---|---|
| **Python's exact games**, over pinned Python, by pairs | 107x to 104x (-3.1%) | 115x to 109x (-5.2%) | 109x to 105x (-3.0%) | 120x to 119x (-1.0%) |
| over patched Python, by pairs | 72.1x to 68.7x (-4.7%) | 79.0x to 75.5x (-4.4%) | 73.7x to 74.9x (+1.7%) | 85.3x to 84.1x (-1.5%) |
| Blood's median | +5.8% | +6.8% | +4.6% | -0.6% |
| **Its own shuffles**, over pinned Python, by pairs | 136x to 129x (-4.7%) | 136x to 123x (-9.7%) | 123x to 129x (+4.8%) | 130x to 130x (+0.3%) |
| over patched Python, by pairs | 91.5x to 84.8x (-7.4%) | 93.4x to 84.0x (-10.0%) | 83.6x to 85.1x (+1.8%) | 95.5x to 91.3x (-4.4%) |
| Blood's median | +11.7% | +12.5% | 0.0% | +1.3% |
| Pinned Python's median | +6.9% | +1.2% | +10.9% | -2.5% |
| Patched Python's median | +6.2% | +1.4% | +2.9% | -1.6% |
| **What the binary costs, by pairs of binaries in turn**, one core, own shuffles, 100,000 games | **+2.0%, then +2.7%** | not measured | **+2.8%** | not measured |

- **The later binaries cost anvil-chorus some 5% of CPU time and zada-hedron-grinder 2.8%**: `zada-3` over `anvil-2` +2.0% (-8.1% to +9.4%; `goldfish_pairs_anvil_run3.txt`), `broodfire-2` over `zada-3` +2.7% and +2.8% (`goldfish_pairs_step3_anvil_run5.txt`, `goldfish_pairs_step3_zada_run5.txt`). The 5% is the two multiplied; `broodfire-2` was not set beside `anvil-2`. The pairs are on the binary's own shuffles, so those rows are the ones to set beside them.
- **Python's own difference between runs is as large, or larger.** The same exporter, the same games, one core: pinned Python took 21.55 s, 22.94 s and 23.07 s for anvil-chorus (run 4, runs 1 and 2 here), and 39.52 s, 45.79 s and 40.49 s for zada-hedron-grinder; the patched one 14.46 s, 15.41 s and 15.36 s, and 29.42 s, 29.51 s and 30.69 s.
- So these multiples do not measure the binary's cost. Of the 16, the eight on Python's games are within 5.2% of the runs before; on the binary's own shuffles the four on one core are within 7.4%, and with 16 processes zada-hedron-grinder's are within 4.4% and anvil-chorus's 9.7% and 10.0% lower, which the next point takes apart. Each of the 16 had its earlier median inside the range of the 20 rounds here. On one core anvil-chorus's direction is the pairs'; for zada-hedron-grinder three of its four there rose, where the pairs tell of 2.8% more time. What the binaries cost with 16 processes was not measured.
- **anvil-chorus on its own shuffles with 16 processes: the pooled figure stands between two runs that differ.** Against 136x and 93.4x in run 4 on `anvil-2` (load 9 to 20), run 1 has 117x and 81.7x, and run 2 has 136x and 92.7x; pooled, 123x and 84.0x. The fall is run 1's alone (load 18 to 29: -13.8% and -12.6%); run 2 (12 to 17) is level (-0.1% and -0.7%). Blood's median was 0.195 s in run 4, 0.223 s in run 1 (+14.1%) and 0.196 s in run 2 (+0.1%). That load is the cause is inferred. Single rounds of the two runs overlap: 115x to 130x and 115x to 142x over pinned Python.
- End to end on their own shuffles, CPU, one core: anvil-chorus 25.8x to 24.6x and 17.2x to 16.5x; zada-hedron-grinder 38.4x to 39.1x and 26.2x to 26.0x. With 16 processes: anvil-chorus 23.4x to 20.6x (-12.1%) and 16.1x to 14.4x (-10.1%), again mostly run 1's (-15.0% and -13.3%, against -2.5% and -3.0% in run 2); zada-hedron-grinder 30.5x to 29.2x (-4.2%) and 22.3x to 20.1x (-9.8%), over patched Python more in run 2 (load 33 to 52: -12.1%) than in run 1 (16 to 22: -7.0%).
- **The binary's peak memory is more on this binary**, own shuffles, medians. One core: anvil-chorus 9.3 to 11.3 MiB (+22%), zada-hedron-grinder 9.9 to 11.6 (+17%); end to end, with the Python process that asks, 3.0% and 0.9% more. 16 processes, the binaries' peaks added: 47.7 to 58.8 MiB (+23%) and 52.0 to 59.8 (+15%); end to end 138.3 to 152.0 MiB (+9.9%) and 145.5 to 153.6 (+5.6%). Why was not looked at.

### What the summary says

**The gain of the faithful port on the games that were checked, before any tuning**, like for like and on one core, is 104x (anvil-chorus), 105x (zada-hedron-grinder) and 66x (broodfire-hatchery) less CPU time than the exporter, and 69x, 75x and 50x less than the exporter with the owner's patch. It is one combined gain: of the language, of the layout of the data (typed numbers, structs and sets of bits for names and dictionaries), and of work left out under the owner's policy. The three were not measured apart, and what repeating the work left out would cost is not known:

- Python's bookkeeping passes over its dictionaries are not repeated (decision 5); sums are made once or kept as they grow (decision 7); small look-ups that nothing counts may be made otherwise (decision 8). By the approximate inventory by counts of elements the port leaves out 46%, 47% and 36% of what Python goes through in a game. **What that is in time was not measured**, so no share of the multiples is put down to it.
- Every record, every question of a payment and every counter that was compared is Python's, on the games compared.

**Where the binary's time goes**, by the profiles on record. None is of `broodfire-2`, and none was made here:

| Share of the samples | anvil-chorus on `anvil-2` (`goldfish_profile_run2.txt`) | zada-hedron-grinder on `zada-3` (`goldfish_profile_run4.txt`) | broodfire-hatchery on `broodfire-1` (`goldfish_profile_step3_run1.txt`) |
|---|---|---|---|
| The search for a payment | **25%** | 20% | **39%** |
| The assembly lines | 22%, with their sets | **26%** | 9% |
| The combo lines | none in the deck | 19% | 1% |
| The zones as sets, for the lines | in the row above it | 5% | 2% |
| The board read for mana | 16% | 7% | 4% |
| Combats; the hatch engine | not told apart | not told apart | 16%; 10% |

**What is left, for step 5 to choose from** (a pointer, not a plan):

- **Outside the binary: Python's part** of an end-to-end run, 0.744 of 0.920 s of CPU time for anvil-chorus, 0.785 of 1.127 for zada-hedron-grinder and 0.651 of 1.080 for broodfire-hatchery, medians, one core, own shuffles. It is the tables, the request, the answer read, checked and turned into the chunks' figures, and the merge. How it divides among them is not in this ledger; that the answer's conversion is most of it is inferred, from the 10,000 records it goes through. An engine that took no time at all would make the whole 1.2x, 1.4x and 1.7x faster and no more, by arithmetic.
- **Inside the binary: the search for a payment**, first for broodfire-hatchery on `broodfire-1` (39%) and, narrowly, for anvil-chorus on `anvil-2` (25%, the assembly lines 22%), and second for zada-hedron-grinder on `zada-3` (20%, the assembly lines 26%); and the lines with their sets, of which the library made into a set where nothing reads it is 9.0% and 7.6% of the instructions for anvil-chorus and zada-hedron-grinder on `zada-3` ("anvil-chorus on `zada-3`"). That set is a candidate for the first change.
- Which comes first waits for a profile of `broodfire-2` for each deck, and for a measurement of how Python's part divides.

### Tests

`tests/test_stages.py` and `tests/test_goldfish_bench.py`, with `BLOOD_PARITY_GAMES=320`, a setting that these two files do not play by:

| | Result | Time | Load | Raw |
|---|---|---|---|---|
| Before `summary.py` had tests, 11:00 to 11:02 UTC | 51 passed (14 and 37) | 85.60 s | 7 before and after | `goldfish_tests_step4_run1.txt` |
| With its first 13, 11:13 to 11:15 | 64 passed (14 and 50) | 128.59 s | 34 before, 21 after | `goldfish_tests_step4_run2.txt` |
| **As they stand, 17 of them**, 11:23 to 11:25 | 68 passed (14 and 54) | 133.00 s | 41 before, 32 after | `goldfish_tests_step4_run3.txt` |

In the worked example each side, layout and round has seconds of its own, so that the median of the ratios, the ratio of the medians and the median of the two runs' medians are three numbers. Each expected line was seen to be missing from the output of at least one wrong script, among them scripts that took either of the two others for the median of the ratios, read one run of the two, kept the warm-up, called a load of 18.0 quiet, exchanged sides or layouts, or rounded twice; and each comparison between runs that has a case, taken out, failed that case (raw output not kept). The number of games has none of its own. The rest of the suite was not run: no source and no adapter changed.

## Step 5: speed

### Where the time goes before any change

2026-12-31, commit `56c8172f`, binary `broodfire-2` (sha1 `b31b5f4b...`), the three decks. Measurement only: no source, adapter or test changed, and no binary is new. It is there to choose the first changes from; it chooses none.

**Decided by the owner on 2026-12-31**: (1) step 5 may change how Python handles the binary's answer, which the approved plan left untouched; (2) the binary computes the figures of each chunk itself, and sends the records of each game only when a test or the comparison asks for them; Python then validates a small summary. That is "Change B", below.

**On the export's own shuffles, one core, Python's part of the CPU time is 81% for anvil-chorus, 70% for zada-hedron-grinder and 63% for broodfire-hatchery, and most of it is one function: `held`, which holds each value of the answer against the contract, 57%, 48% and 44% of the whole.** The binary's play is 18%, 29% and 36%. The machine was loaded, which overstates Python's part ("Other work ran", below).

| What was run, UTC | Settings | Load before a sample | Raw |
|---|---|---|---|
| Python's parts, 12:02 to 12:26 | 10,000 games in 16 chunks, one core; each sample a fresh process; decks, deals and modes in turn, the order turned round every other round; 10 rounds after a warm-up, 5 for memory and for the pieces by themselves | 18.5 as it began; 12 to 44 | `goldfish_adapter_step5_run1.json`, `.txt` |
| The binary by itself, 11:42 to 11:46 | fed from memory; 16 games, 10,000 on own shuffles, 10,000 on Python's libraries, 100,000; 10 rounds after a warm-up, in turn | 14 as it began, after 8 minutes' wait; 11 to 79 | `goldfish_phases_step5_run1.json`, `.log.txt` |
| The profiles, 11:48 to 12:00 | the method of runs 2 to 4 and of step 3: macOS `sample` at 1 ms, 8 fresh processes a build, 100,000 games of its own shuffles, trace off, with `--lto thin` and without | 12 to 24 before a run | `goldfish_profile_step5_{deck}_run1.txt`, with 16 call graphs each in the folder of that name |
| Allocations, 12:00 to 12:01 | `allocs.sh`, 10,000 games; untimed | 16.1 and 15.4 as they began | `goldfish_allocations_step5_{deck}_run1.txt` for anvil-chorus and zada-hedron-grinder; broodfire-hatchery's is step 3's `goldfish_allocations_step3_run3.txt`, on the same binary |

Scripts: `goldfish_step5_scripts/` (`adapter_parts.py`, `binary_phases.py`, `groups.py`, `parts_summary.py`) and step 2's `profile.sh`, `shares.py`, `allocs.sh`. The tables and ceilings are `parts_summary.py`'s, off the samples: `goldfish_parts_step5_run2.txt`, by the script as it is now.

- **What changed after the runs.** `goldfish_parts_step5_run1.txt` is by an earlier `parts_summary.py`: it divided the collector's wall time by CPU time, and had neither the quiet run's ceilings nor the laps of the request apart; every other figure is the same. `adapter_parts.py` was edited after its run, with no sample made again: an import that nothing used and a pair of lines that did nothing (the collector switched off and on again) were taken out, and its docstring says what `no_gc` covers and which clock times the collector. None of it touches what the run did.
- **The profiles and the allocations are of fresh builds**, not of the listed binary: `profile.sh` builds the same source, unchanged since `78d35e91`, with `--symbols`, once with the listed `--lto thin` and once without; `allocs.sh` builds one that counts.
- **The clock is the comparison's**, from the tables to the merged result. The statements of the adapter's `played` and `decoded` are written out in the script, with the clocks read after each; the adapter's own functions run in between. Imports (0.07 s of CPU time) and the deck's load (0.03 s) are outside it, as they are in `goldfish_compare.py`.
- **What the timers cost was not seen**: with them Python's CPU time was -2.0%, +0.5% and +1.5% against the same run without, round by round (-11% to +12%). A reading of the clocks takes 1.6 to 2.1 us, and there are 18. The parts leave out 0.1 ms of a sample.
- Each merged result, timed or not, is step 4's (step 3's run 4 for broodfire-hatchery), by its digest, on both kinds of deals.
- **Other work ran on the machine throughout, and it slowed Python more than Blood.** broodfire-hatchery has a quiet run on this binary, step 3's run 4 (load 4 to 6): against it Python's part took 32% more CPU time here (0.860 s without timers for 0.651) and the binary 18% more (0.503 for 0.428). So **Python's part is overstated here and the binary's understated**: 63% for 60%. The order of the parts is the same. The two other decks have no quiet run; step 4's, also on a loaded machine, have Python's part at 0.744 and 0.785 s where it is 0.826 and 0.870 here, and at the same 81% and at 69% for 70%. Wall times are the loaded machine's.

**Python's parts, own shuffles, one core.** Medians of 10: CPU seconds, their share of the whole, Python's and the binary's; then wall seconds, in which the binary is in the row that waits for it. Least and most are in the raw file.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **Each value held against the contract (`held`)** | **0.575, 57.2%**; 0.83 | **0.602, 48.1%**; 0.99 | **0.605, 43.9%**; 1.02 |
| Each game's rules checked (`game_fault`) | 0.086, 8.7%; 0.11 | 0.086, 6.9%; 0.13 | 0.086, 6.3%; 0.12 |
| The answer parsed (`json.loads`) | 0.051, 5.2%; 0.05 | 0.053, 4.1%; 0.05 | 0.052, 3.8%; 0.05 |
| The games made the chunks' figures (`chunk_of`) | 0.050, 5.0%; 0.06 | 0.053, 4.2%; 0.08 | 0.056, 4.1%; 0.10 |
| The tables made (`tables_of`) | 0.011, 1.1%; 0.01 | 0.023, 1.9%; 0.03 | 0.018, 1.3%; 0.02 |
| The request checked as it is made | 0.009, 0.9%; 0.01 | 0.017, 1.4%; 0.02 | 0.013, 1.0%; 0.02 |
| The request checked again as it is sent | 0.012, 1.2%; 0.01 | 0.021, 1.7%; 0.02 | 0.017, 1.2%; 0.02 |
| The games made objects | 0.007, 0.7%; 0.01 | 0.007, 0.5%; 0.01 | 0.007, 0.5%; 0.01 |
| The merge | 0.003, 0.3%; 0.00 | 0.003, 0.3%; 0.00 | 0.003, 0.2%; 0.00 |
| The process started | 0.002, 0.2%; 0.00 | 0.002, 0.2%; 0.00 | 0.002, 0.1%; 0.00 |
| The binary waited for and its answer read | 0.003, 0.3%; 0.23 | 0.003, 0.2%; 0.46 | 0.003, 0.2%; 0.69 |
| The answer's bytes made text | 0.002, 0.2%; 0.00 | 0.002, 0.2%; 0.00 | 0.002, 0.2%; 0.00 |
| The request written as JSON; the rest | under 0.001 each | under 0.001 each | under 0.001 each |
| **The binary** | 0.189, 18.9% | 0.369, 29.8% | 0.506, 36.8% |
| **The whole** | 1.003; 1.39 | 1.238; 1.81 | 1.378; 2.28 |

- **Within `held`**, by itself: the turns' figures, 1.2 million whole numbers, are 0.44 to 0.47 s, 84% to 88% of the four fields' sum; the assembly turns 0.03 to 0.05, `work`, nothing in each of these games, 0.02 to 0.03, and `shuffles` 0.01. It is a call for each value, by reading of the source; nothing counts them.
- **Before the binary**: the tables made are 1.1%, 1.9% and 1.3% of the whole, and the two laps of the request 2.1%, 3.1% and 2.2%. The first lap is a check alone. The second is the same check and, with it, the tables made ready for JSON (`goldfish_wire.sent`), so not all of it would go with the check: its median is 2.8, 4.3 and 3.6 ms longer than the first's. On own shuffles all that both laps read but 16 seeds is the deck's own tables.
- **Python's collector** runs inside the parts, most of it in `held`: 5.5%, 5.4% and 5.5% of the whole wall time, by the wall clock. **Corrected 2026-12-31:** 7.1%, 8.2% and 8.9% of the CPU time stood here, which divided the collector's wall time by CPU time. What it takes in CPU time was measured only by switching it off, for the whole of what is timed, the tables and the merge included: the whole then took 5.3%, 6.5% and 5.4% less CPU time, round by round (medians; from 14% less to 2% more), and the Python process peaked at 136.5, 151.9 and 153.0 MiB for 100.3, 99.5 and 102.6.

**On Python's recorded libraries**, 10,000 games, a request of 4.4 to 5.3 million characters:

| CPU s, share of the whole | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The request checked as it is made | 0.674, 27.6% | 0.787, 27.0% | 0.672, 24.2% |
| The same request checked again as it is sent | 0.684, 27.5% | 0.806, 27.3% | 0.684, 24.3% |
| `held` on the answer | 0.578, 23.5% | 0.606, 20.5% | 0.587, 21.2% |
| `game_fault` | 0.087, 3.5% | 0.089, 3.0% | 0.086, 3.1% |
| The request written as JSON | 0.041, 1.7% | 0.048, 1.6% | 0.041, 1.4% |
| All other parts of Python | under 2.3% each | under 2.0% each | under 2.0% each |
| **The binary** | 0.235, 9.7% | 0.427, 14.6% | 0.554, 19.9% |
| **The whole**; wall s | 2.432; 3.40 | 2.950; 4.36 | 2.774; 3.69 |

**Memory of the Python process, own shuffles.** Resident, the highest so far, medians of 10, MiB; anvil-chorus, the two others within 2 of it. Before the clock 40.0; with the answer's bytes and text 50.5; parsed 73.5; the chunks' figures made 87.6; merged 100.2. By `tracemalloc`, which counts Python's own objects, 43 MiB are held at the end, for each deck. A collection then frees 26 to 27 of them, 141,000 objects, and 16.5 stay: the chunks' and the merged figures. So **the parsed games are not freed when the adapter lets go of them**. The likely reason, inferred: where a value may be of one of several kinds, the check raises and catches a refusal, whose traceback refers to the frames above it and so to the answer, in a cycle that only the collector frees. On recorded libraries the peak is 129 MiB, 66 to 72 of it there before the clock.

**The binary by itself**, medians of 10, CPU seconds:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| 16 games: the start, the request read, the tables made, the end | 0.0033 | 0.0036 | 0.0035 |
| 10,000 games, own shuffles | 0.189 | 0.370 | 0.490 |
| of it the answer written, by the profile's share | 0.006 (3.4%) | 0.006 (1.7%) | 0.006 (1.3%) |
| of it the play: the rest, by arithmetic | 0.179 (95%) | 0.360 (97%) | 0.480 (98%) |
| 10,000 games, Python's libraries, which it reads and checks | 0.231 | 0.420 | 0.543 |
| 100,000 games, own shuffles | 1.85 | 3.72 | 4.96 |

The binary prints one time, that of each chunk's play, in wall time; reading, set-up and writing have no line of their own. At these loads that wall time was more than the CPU time of the whole process in many samples, so taking one from the other divides nothing: the division above is made from the run of 16 games and the profile. On own shuffles the wall time outside the play was 11 ms at least, for each deck.

**The profile**, the build with the listed flags (`--lto thin`), medians of 8 runs (least to most). A sample belongs to the group of the innermost of the port's functions that it is in, so within each run the groups add up to 100%; the medians, each rounded, add up to 99.8%, 98.3% and 99.5%. `shares.py`, whose tables are in the same files, takes the outermost place it names, which is why the combats were 16% for broodfire-hatchery in step 3 and are 5% here: there they hold the holds and payments found in them.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The search for a payment | **25.9%** (23.9 to 27.4) | 20.3% (19.0 to 21.6) | **39.7%** (39.0 to 41.4) |
| Lines and assembly, with their sets | 21.8% (20.0 to 22.9) | **48.8%** (39.9 to 51.8) | 21.0% (19.7 to 22.3) |
| Casts | 16.2% (14.3 to 16.9) | 10.1% (9.3 to 16.0) | 7.4% (6.5 to 8.2) |
| The board read for mana | 15.0% (14.2 to 16.7) | 6.8% (6.0 to 7.3) | 9.5% (9.1 to 11.0) |
| Combat; hatches | 3.4% (2.8 to 4.6); 0.1% (0.0 to 0.3) | 2.0% (1.6 to 3.2); 0.1% (0.0 to 0.5) | 5.2% (4.6 to 5.9); 4.6% (4.0 to 4.9) |
| Lands: played, searched for, scored | 5.2% (3.7 to 6.4) | 1.8% (1.4 to 2.4) | 3.2% (3.0 to 3.8) |
| Payments round the search | 0.9% (0.7 to 1.3) | 1.0% (0.6 to 1.6) | 2.5% (2.3 to 2.8) |
| Holds | 1.2% (0.6 to 1.6) | 1.2% (1.0 to 1.6) | 1.2% (1.0 to 1.3) |
| Set-up: the shuffle, hands, a chunk's state | 2.4% (2.1 to 2.8) | 1.4% (1.2 to 1.9) | 1.0% (0.8 to 1.1) |
| The answer written | 3.4% (3.2 to 3.5) | 1.7% (1.7 to 3.5) | 1.3% (1.2 to 1.4) |
| The request read, the tables made; outside the port | 0.0%; 0.1% (0.0 to 4.1) | none; 0.0% (0.0 to 0.3) | none; 0.0% (0.0 to 0.6) |
| The rest of a game | 4.2% (3.6 to 5.1) | 3.1% (2.6 to 7.2) | 2.9% (2.5 to 3.5) |
| Across the groups: allocation, copies and freeing | 1.2% (0.9 to 1.4) | 1.1% (0.8 to 4.7) | 3.5% (3.2 to 3.7) |
| Across the groups: sorting, by the build without `--lto thin` | 3.3% (2.5 to 4.5) | 5.7% (5.4 to 6.1) | 17.2% (16.3 to 18.3) |
| **Allocations a game**, after a chunk's first; bytes | 9.6; 2.9 kB | 14.0; 3.3 kB | 78; 10.5 kB |

zada-hedron-grinder's last two runs with `--lto thin` are unlike its other six: 4.2 s of CPU time each for 3.2 to 3.6, and a peak of 45 and 47 MiB for 73 to 78. The machine was loaded; why was not looked into. They stay in the medians and the ranges.

The 15 functions of the port with the most samples, the library's functions under them counted with them; sorting is told apart only without `--lto thin`:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| 1 | `assembly_costs` 19.5% | `assembly_costs` 23.8% | `Pool.match_pips` 30.9% |
| 2 | `Pool.match_pips` 18.3% | `Pool.match_pips` 15.3% | `assembly_costs` 14.3% |
| 3 | `Pool.refresh` 14.6% | `ComboLine.add_supplies` 10.9% | `Pool.refresh` 9.2% |
| 4 | `Game.cast_one` 7.2% | `Pool.refresh` 6.6% | `Game.attack` 4.3% |
| 5 | `cast_cost` 5.8% | `Game.cast_one` 5.1% | `Zones.of` 4.0% |
| 6 | `Game.attack` 3.2% | `Zones.of` 4.6% | `Game.cast_one` 3.5% |
| 7 | `Records.write` 2.9% | `combo_costs` 4.0% | `augment` 3.3% |
| 8 | `Pool.allocate` 2.5% | `cast_cost` 3.4% | `Search.line_up_pips` 3.0% |
| 9 | `Game.play_land` 2.2% | `Lacking.close` 2.2% | `Pool.allocate` 2.4% |
| 10 | `Search.line_up_pips` 2.1% | `augment` 2.0% | `cast_cost` 2.3% |
| 11 | `augment` 2.1% | `Game.attack` 1.8% | `Game.best_land` 1.7% |
| 12 | `Game.play` 2.1% | `Pool.allocate` 1.8% | `Game.play_turn` 1.3% |
| 13 | `Dealer.shuffled` 2.0% | `ComboLine.add_haste` 1.7% | `Game.gives_haste` 1.2% |
| 14 | `Game.play_turn` 1.4% | `Lacking.try_from` 1.6% | `Records.write` 1.2% |
| 15 | `Game.best_land` 1.4% | `Records.write` 1.4% | `Game.find_holds` 1.1% |

- **Sorting is half of broodfire-hatchery's largest function**, by the build without `--lto thin`, not the listed flags: 15.6 of the 30.7 points of `Pool.match_pips` are the library's functions under it, and 16.8% of all samples are sorts within the search. For the two others the sorts in the search are 2.9% and 4.4%.
- **Two costs came with `broodfire-2`'s source that anvil-chorus and zada-hedron-grinder have no use for.** Allocations a game went from 1.57 to 9.6 and from 5.5 to 14.0; by site, 8.0 and 7.9 a game are one list, the attackers of a turn (`combat.blood:17`). And a game's record takes 440 bytes where it took 80 and 88 (`goldfish_allocations_run3.txt`, `_run5.txt`), the room for counts that are not sent with the trace off. **That is one possible contributor to the higher peak memory that step 4 recorded; it is not shown.** `main.blood` writes each chunk before it plays the next, so the records of 625 games are held together, some 0.21 MiB more, where step 4 has 2.0 and 1.7 MiB more on one core and 11.1 and 7.8 MiB more over 16 processes: the sizes match neither. What the allocator keeps was not measured.
- The counters count with the trace off too (`game.blood:138`), and only the answer leaves them out (`trace.blood:199`). A fact and no candidate: they stay in the timed binary ("The benchmark on `broodfire-2`").

**Ceilings, by arithmetic, not a prediction**: what would be left if a part cost nothing. Own shuffles, one core, the whole's CPU time over what would be left of it, medians sample by sample; in brackets the share that goes. They overlap and are not to be multiplied.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| All that Python does with the answer free: text, parsing, checks, objects, the chunks' figures | 4.37x (77.1%) | 2.82x (64.5%) | 2.44x (59.1%) |
| of it both checks of the answer | 2.93x (65.9%) | 2.22x (54.9%) | 2.01x (50.4%) |
| of it `held` alone | 2.34x (57.2%) | 1.93x (48.1%) | 1.78x (43.9%) |
| All of Python's part free | 5.30x (81.1%) | 3.35x (70.2%) | 2.71x (63.2%) |
| The answer half its size with the same values: writing, reading, text and parsing halved | 1.03x (3.2%) | 1.03x (2.5%) | 1.02x (2.3%) |
| The answer half its size with half the values: both checks halved too | 1.56x (36.0%) | 1.43x (30.0%) | 1.38x (27.5%) |
| The binary's play free | 1.22x (17.9%) | 1.41x (29.0%) | 1.57x (36.1%) |
| Threads, wall time only: the play spread evenly over 16, on a machine where wall time is CPU time | 1.20x (16.8%) | 1.37x (27.2%) | 1.51x (33.9%) |
| The tables, both checks of the request and its tables made ready for JSON free | 1.03x (3.3%) | 1.05x (5.0%) | 1.04x (3.5%) |

**The same on a quiet machine**, for the one deck that has such a run: broodfire-hatchery, step 3's run 4 (load 4 to 6), 10 rounds, medians. This run's ceilings are too high for what is Python's and too low for what is the binary's; the order is the same:

| broodfire-hatchery | The quiet run | This run |
|---|---|---|
| All of Python's part free | 2.52x (60.3%) | 2.71x (63.2%) |
| All that Python does with the answer free | 2.30x (56.5%), a scaled estimate: this run's 93.8% of Python's part | 2.44x (59.1%) |
| The binary's play free | 1.64x (38.9%), with the start and the writing taken off as in this run | 1.57x (36.1%) |

The share that threads could touch is the play's, 18%, 29% and 36% of the whole in this run and 95% to 98% of the binary; they take no CPU time away. The export plays in up to 16 processes, a chunk each, so threads gain only if one process asks for all 16 chunks.

**Candidate changes, in no order.** The most each could give, end to end on one core by this loaded run's shares, as if all of the part went:

Inside the approved plan, the binary's own work, layout, allocation and threads (anvil-chorus, zada-hedron-grinder, broodfire-hatchery; in brackets of the binary alone):

- The search for a payment: 1.05x, 1.06x, 1.17x (1.35x, 1.25x, 1.66x). Within it the sorts, for broodfire-hatchery 16.8% of the build without `--lto thin`.
- The lines and their sets, the library made into a set only where a tutor reads it among them: 1.04x, 1.17x, 1.08x (1.28x, 1.95x, 1.27x). The set by itself is not told apart here; "anvil-chorus on `zada-3`" has it at 9.0% and 7.6% of the instructions for the first two.
- The board read for mana: 1.03x, 1.02x, 1.04x (1.18x, 1.07x, 1.10x).
- What is worked out for casts: 1.03x, 1.03x, 1.03x (1.19x, 1.11x, 1.08x).
- Allocations and copies, the attackers' list among them: 1.01x at the most on each deck (1.01x, 1.01x, 1.04x). A smaller record of a game: what it would save in memory or time was not measured.
- The answer written faster in the same format: 1.01x at the most on each deck (1.04x, 1.02x, 1.01x).
- Threads: the row above, wall time only, and only where one process asks for all 16 chunks.

Outside the plan as it was approved: the answer's format, what Python checks or converts, or how the exporter would call it. The roadmap's stage 3 already names the process start, JSON across the boundary and the merge, and leaves the answer's format to be chosen there. Of these it names the first two; the others are new. The process start and the merge, at 0.5% of the whole together at most, are no candidates here.

- *Stage 3's.* An answer with fewer values, or the chunks' figures made by the binary: 4.4x, 2.8x, 2.4x if nothing of the conversion were left. The owner's decision above is on this one.
- *Stage 3's.* A shorter way to write the same values: 1.03x, 1.03x, 1.02x at half the size.
- *New.* **The same checks of the answer, made more cheaply**: under 2.9x, 2.2x, 2.0x for both and 2.3x, 1.9x, 1.8x for `held`, figures that assume a check costs nothing. For one, a turn's whole numbers checked as a row, not by a call for each. How much of the cost would go was not measured.
- *New.* The request checked once, not twice, if it could not change between: one check, 0.9%, 1.4% and 1.0% of the whole on own shuffles by the first lap, 27.6%, 27.0% and 24.2% on recorded libraries, which only the tests and the comparison send.
- *New.* The collector off for all that is timed: measured, not a ceiling, 5% to 7% less CPU time for 1.4x to 1.5x the Python process's peak memory. Checks that leave no cycles behind: 26 to 27 MiB held for less long; what that does to the peak was not measured.

**Fewer checks of the answer are not a candidate.** `held` catches a value of the wrong type or out of its bounds and a key that is missing or unknown; `game_fault` catches a game that contradicts itself, its deals or its tables, such as damage that does not add up or a commander who leaves. They are the validation that `goldfish_run.played` promises before any of the answer is used. An answer with fewer values has fewer to check, and what it holds is still checked.

**Corrected 2026-12-31, with change B, below: fewer checks of an answer *of records* are not a candidate.** Of such an answer `goldfish_run.played` promises `held` and `game_fault` for every game before any of it is used, as above. An answer of figures shows no game, and is held to less: `held` for its types, bounds and keys, and `goldfish_figures.RULES` for each chunk's sums, against each other and against the tables. Figures that some games could give pass, those of this chunk or not. With an audit one chunk's games come as records too, are held to all that an answer of records is, and that chunk's figures are held to them. The owner accepted this for this experiment alone. What stands in for the checks of each game is the parity of the figures with Python's games, on the export's 10,000 and 100,000 further games a deck (`goldfish_parity.py`).

**With 16 processes** no saving is given. The comparison makes the tables once there too (`goldfish_compare.py`, `play_blood`), so none are made 15 times over; each of its 16 requests is checked twice and its tables made ready for JSON, and what that costs there was not measured. How the exporter would ask is not settled.

**Not measured**: Python's parts with 16 processes; the parts by themselves on a quiet machine; the binary's reading, set-up and writing by clocks of its own.

**Tests**, after this section was written: `tests/test_stages.py` and `tests/test_goldfish_bench.py`, 12:39 to 12:41 UTC, 68 passed (14 and 54) in 127.37 s, load 19 before and 14 after (`goldfish_tests_step5_run1.txt`). The rest of the suite was not run: no source, adapter or test changed.

### The method

2026-12-31, on commit `103f90bb`. Step 5 is one change at a time, each a binary of its own under a label, set against the one before it. This is how; it was written before any figure of a change, but for the three lines marked as later: the comparison by bytes, what is kept in step 5, and what `compare_stages.py` does otherwise.

**What a change has to show before it is timed.**

1. Parity as before: every record, question of a payment, and all 48 counters equal to Python's, on the export's 10,000 games and 100,000 further ones of each deck that it plays (`goldfish_parity.py`), and the tests, which run every listed binary. A change that alters the trace says so and is held by the records alone. **Corrected 2027-01-01: the rule until `passes-1`.** From `tries-1` on, by the owner's decision 13, the count of tries (`_match`) is the one of the 48 that need not be Python's; the records, every question with its answer and the 47 other counters still have to be, so not the records alone ("Tries of the search that the port leaves out", which says what the count is held to).
2. **The same answers as the binary before it, byte for byte** (new, `tests/test_goldfish_same_answers.py`): the same request to two successive labels, the binary's own shuffles from the export's 16 seeds, the trace off, for each deck that both play. Python plays other games on those seeds, so no other test holds them. Each binary plays the 16 chunks in one process and then a process each; the parts must be the same, and be the whole: so that what a chunk gives does not hang on which chunks are played beside it, which is what threads would need. What is compared is the bytes as they were written, not text that Python has decoded, in which a carriage return before a line feed is lost (below; so since the harness was made stricter, after the first change was measured). `BLOOD_PARITY_GAMES` sets the games, 100,000 without it. A binary whose answer is to have another form needs another test.

**How two binaries are timed**: `bench/goldfish_pairs.py`, on the functions of the mana engine's `bench/compare_stages.py`, whose method is in `README.md`, "One change against another: the verdict". No second implementation: the schedule, the clocks, the intervals, the verdict, the command line's checks and the report are that file's, which now takes the table of the binaries and what plays a deck.

- A sample is one fresh process on one thread, which plays 100,000 games in the export's 16 chunks and from its seeds, off its own shuffles, with the trace off. Each number has two pairs: the change, before and now, and the control, before and the same binary again. Which pair goes first and which side does alternate, so that four numbers in a row hold each order once. Number 0 is a warm-up.
- Told by deck: cycles, CPU time (user and system), wall time, the peak memory of the binary and its instructions: the medians of both sides, and the median of the pairs' ratios with its 95% interval (10,000 resamples of the pairs, seeded). Every answer must hold the same records, or the run stops.
- **The verdict is stage 1b's, unchanged. "Gain": the change's interval lies wholly below the control's; "loss": wholly above; else "within the noise"; under 20 pairs none. Cycles decide; CPU time is judged by the same rule, and where the two disagree it is said. A change is kept when it gains on at least one deck and loses on none; one within the noise on every deck is kept only if it makes the code no harder to read.** Instructions and peak memory get no verdict, only their ratios and intervals: fewer instructions are no gain in time by themselves.
- **What is kept in step 5 is narrower, by its approved plan: a gain in cycles on at least one deck, beyond the control's interval, over 20 pairs or more, and a loss on none.** Within the noise on every deck is not kept, however the code reads. The rule is the plan's; this line was added here after the first change was measured.
- What `compare_stages.py` does otherwise than in stage 1b's runs (added after the first change was measured): the load after a sample is read before the answer is held against the contract, where it was read after, so the `loadavg_after` of the two are not taken at the same moment (no figure uses it); and an answer's sha1 is of its bytes as written. The clocks span the same work.
- Allocations a game are counted apart, by a build that counts (`allocs.sh`, which now takes the label whose answer the build must give).

**What was settled before the first run**: the control run, `broodfire-2` against itself on the three decks, 20 pairs each; then the first change, 40 pairs each, because the profile puts all allocation, copying and freeing at 1.1% to 3.5% of a game, and one list is less than that. Medians and intervals as above; nothing else is chosen after a run is seen. A run starts at a one-minute load under 25; what the load does later is told and not chosen from. A run that is made again is pooled with the first, and each is shown.

**The control run: `broodfire-2` against itself**, 2026-12-31, 13:05 to 13:23 UTC, the first sample at a load of 15. 20 pairs of each kind a deck after a warm-up, 100,000 games a sample. `goldfish_pairs_step5_broodfire-2_broodfire-2_run1.json`, `.txt`. Both sides are one binary: this is the noise. The difference of the median pair, with its 95% interval.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 8 to 17 | 13 to 53 | 7 to 19 |
| Cycles, "change" | -0.95% (-2.33 to -0.17) | -0.67% (-1.88 to +0.05) | +0.51% (+0.26 to +1.43) |
| Cycles, control | -0.67% (-1.93 to +1.95) | -0.10% (-1.31 to +1.28) | -0.33% (-1.63 to +0.88) |
| CPU time, "change" | -0.02% (-1.57 to +0.96) | -0.76% (-2.06 to -0.10) | +0.67% (+0.26 to +1.72) |
| CPU time, control | +0.06% (-1.67 to +2.54) | +0.02% (-1.46 to +1.16) | -0.42% (-2.20 to +0.95) |
| **Verdict, by cycles and by CPU time** | within the noise | within the noise | within the noise |
| Instructions, "change" | -0.04% (-0.08 to +0.02) | -0.01% (-0.09 to +0.03) | +0.04% (+0.01 to +0.06) |
| Instructions, control | +0.01% (-0.02 to +0.08) | +0.03% (-0.05 to +0.07) | 0.00% (-0.03 to +0.03) |
| Peak memory, "change" | -0.89% (-2.83 to +1.60) | +0.53% (-3.62 to +2.44) | -0.55% (-3.45 to +0.35) |
| Peak memory, control | -0.21% (-1.27 to +1.40) | -0.23% (-1.48 to +1.48) | +2.65% (-0.39 to +3.74) |
| One side's medians: cycles, CPU time | 7.00 billion, 1.70 s | 15.47 billion, 3.67 s | 18.87 billion, 4.45 s |
| instructions, peak | 24.90 billion, 76.8 MiB | 49.58 billion, 76.3 MiB | 62.33 billion, 109.5 MiB |

- **49 of zada-hedron-grinder's 84 samples began at a load of 25 or more**, up to 53, though the run began under 25 and the two other decks stayed under it. What that did to its intervals is not known.
- **An interval that leaves out 0 is not yet a difference.** Of the six of the "change" by cycles and CPU time four do, on one and the same binary, by up to 0.26% on the near side. The control beside them is what keeps them from passing for one, as in stage 1b's own control.
- **What it can tell, and what not** (`can_see.py`, `goldfish_can_see_step5_run1.txt`: a simulation off this run's ratios, both kinds pooled with their inverses, pairs taken as independent, 400 trials; an estimate, not a measurement). In how many of 100 runs a true gain in cycles would be called one, anvil-chorus, zada-hedron-grinder and broodfire-hatchery:

| True gain in cycles | 20 pairs | 40 pairs | 80 pairs |
|---|---|---|---|
| 0.5% | 2, 3, 4 | 2, 4, 6 | 2, 4, 8 |
| 1% | 4, 10, 17 | 6, 12, 37 | 8, 25, 78 |
| 2% | 16, 49, 62 | 32, 82, 91 | 58, 99, 100 |
| 3% | 40, 86, 89 | 77, 99, 100 | 97, 100, 100 |
| 5% | 93, 100, 100 | 100, 100, 100 | 100, 100, 100 |

  A false gain or a false loss, where there is no difference: 0% to 1.5% of the trials each. So at these loads (7 to 19, and 13 to 53 for zada-hedron-grinder) 20 pairs tell 5%, 40 tell 3% or a little under, and **a change of 1% or less is mostly "within the noise" even at 40 pairs: that is no evidence that it does nothing**. The two other decks were timed at other loads than zada-hedron-grinder, so the columns do not say that one deck is noisier than another.
- Instructions differ by up to 0.04% between two runs of one binary, with intervals up to 0.09% from 0: a tenth of a percent is told. Peak memory moves by up to 2.7%, with intervals up to 3.7% from 0.
- `records_sha256` in this run's file and in the next one's is the sha256 of the digest of the games, as JSON, and not that digest: it was taken twice. It served, since equal games give equal ones and other games others; from now on it is taken once, so the field of a later run is not comparable with theirs.

### The first change, `kept-attackers`: the list of a turn's attackers. Not kept

**Not kept, 2026-12-31, by the plan's rule: within the noise on all three decks, by cycles and by CPU time.** It takes 0.25% to 0.53% fewer instructions and 1.1x to 6.0x fewer allocations a game, and no gain in time was shown. The source is `broodfire-2`'s again, the label is not in `STAGES`, and the next change is made on `broodfire-2`. The change is in `goldfish_step5_scripts/kept_attackers.patch`, which gives the measured binary's sha1 again, should it be wanted. **What it teaches: all of allocation, copying and freeing is 1.1% to 3.5% of the profile, so a change of storage alone does not show in time here.**

**The label's source is `broodfire-2`'s but for one list: the attackers of a turn (`combat.blood:15`) are the game's own storage (`Game.attackers`), taken out as the combat begins, emptied, filled, and given back as it ends** (lines 17, 18 and 64 of the patched file). The game is a chunk's and each of its games uses it again, as the other lists of a step. The binary is `be422756...`, `--lto thin`. It was chosen from the measurement above: 8.0 of the 9.6 allocations of a game of anvil-chorus and 7.9 of 14.0 of zada-hedron-grinder were this list, which came with step 3. Nothing else changed; the records, the questions and the counters do not.

It is taken out of the game and not used in place because the calls of a combat that change the game read the list too, and the compiler lets no call have both. What a turn leaves in it nobody reads: it is emptied before it is filled.

| Held | Result | Raw |
|---|---|---|
| Parity, questions and all 48 counters, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks | `goldfish_parity_step5_kept-attackers_{deck}_run1.json`, `.txt` |
| The same answers as the binary before it, 100,000 games off the binary's own shuffles: `kept-attackers` and `broodfire-2` on three decks, `broodfire-2` and `zada-3` on two, `zada-3` and `anvil-2` on one | the same text, 6 of 6; and a process a chunk gives the parts of the whole. By bytes at 320 games, "Seen to fail" below | `goldfish_same_answers_step5_run1.txt` |

**Against `broodfire-2`**, 13:27 to 13:56 UTC, the first sample at a load of 12: 40 pairs of each kind a deck, as settled before. `goldfish_pairs_step5_broodfire-2_kept-attackers_run1.json`, `.txt`. The one run made.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 6 to 12 | 6 to 19 | 6 to 16 |
| **Instructions** | **-0.53%** (-0.56 to -0.49) | **-0.25%** (-0.31 to -0.22) | **-0.29%** (-0.33 to -0.25) |
| control | +0.03% (0.00 to +0.06) | 0.00% (-0.03 to +0.03) | +0.01% (-0.02 to +0.06) |
| Cycles | -0.11% (-0.48 to +0.52) | -0.26% (-0.85 to +0.16) | -0.42% (-1.40 to +0.52) |
| control | +0.31% (-0.23 to +1.11) | -0.41% (-0.71 to +0.33) | -0.11% (-0.75 to +0.55) |
| CPU time | -0.09% (-0.56 to +0.52) | -0.37% (-1.93 to +0.55) | -0.22% (-1.72 to +0.86) |
| control | +0.62% (+0.04 to +1.43) | -0.32% (-0.81 to +0.11) | -0.21% (-1.10 to +0.52) |
| **Verdict, by cycles and by CPU time** | **within the noise** | **within the noise** | **within the noise** |
| Peak memory | 0.00% (-0.78 to +0.74) | +0.30% (-1.29 to +1.02) | +0.04% (-1.33 to +1.32) |
| control | +0.03% (-0.11 to +1.88) | -0.75% (-1.25 to -0.02) | -1.12% (-1.88 to +0.07) |
| Medians, before and now: instructions, billion | 24.88 and 24.74 | 49.49 and 49.34 | 62.45 and 62.26 |
| CPU time, s; peak, MiB | 1.59 and 1.60; 74.7 and 74.7 | 3.28 and 3.26; 76.8 and 76.2 | 4.71 and 4.66; 109.5 and 109.5 |
| **Allocations a game**, after a chunk's first | **9.61 to 1.61: 6.0x fewer (-83%)** | **13.98 to 6.12: 2.3x fewer (-56%)** | **78.5 to 70.4: 1.1x fewer (-10%)** |
| Their bytes, kB | 2.9 to 2.6 (-9%) | 3.3 to 3.0 (-8%) | 10.5 to 10.1 (-4%) |

- **It takes fewer instructions on each deck; that it takes less time was not shown.** The profile had promised no more: all of allocation, copying and freeing was 1.1% to 3.5%. It is seven lines more, three of them comments.
- The peak moved by no more than the control's did, so no part of the higher peak that step 4 recorded was shown to be this list.
- Allocations: `goldfish_allocations_step5_kept-attackers_{deck}_run1.txt`, 10,000 games off the binary's own shuffles, whose answers are the listed binary's byte for byte. The list is made or grown 32, 44 and 53 times in all, for 16 chunks, where it was 80,027 times for anvil-chorus, 78,575 for zada-hedron-grinder and 81,197 for broodfire-hatchery, 1,894 of those where a further combat fills it again (`goldfish_allocations_step3_run3.txt`): 2,501x, 1,786x and 1,532x fewer (-99.9% or more). anvil-chorus was back near step 1's 1.57 a game, zada-hedron-grinder near step 2's 5.5.

**Seen to fail** (`mutate.py`, 320 games a deck, `mutations_goldfish_step5_kept-attackers_run2.txt`; run 1 of that name was stopped by hand after its control; run 3, off the patch and with the test by bytes, has the same passes and failures). Each edit by itself in a copy of the source, built as the listed binary is, against the new test of equal answers and `test_goldfish_blood.py`; then three programs around the binary, against the new test.

| Edit | Equal answers | Against Python |
|---|---|---|
| None, the control | passes | passes |
| The list is not emptied before it is filled | **fails**: the binary stops, an index out of bounds | **fails**: other records |
| The list is not given back to the game | passes | passes |
| Each library shuffled twice | **fails** | passes: it plays the libraries that the binary says it dealt |
| Each chunk off the next seed | **fails** | passes, for the same reason |
| A program that writes the same answer anew, the control of the next two | passes | not run |
| Another number in the answer to one chunk alone | **fails**, at the chunk asked for by itself | not run |
| Another number in the answer to several chunks | **fails**, at the whole request | not run |

- **No test of the records sees the list not given back**, and none can: the next turn begins with an empty list, and the answers are the same bytes. Only the allocations tell: 9.61 a game for anvil-chorus again, as before the change (`given_back.sh`, `goldfish_allocations_step5_not_given_back_run2.txt`; run 1, off the script before two lines it did not need were taken out, has the same counts; run 3, off the patch, too). No test counts allocations, so a later edit that loses this line would be noticed only by `allocs.sh` or by the instructions.
- "Whatever the thread layout" is held for processes only, all chunks in one or one in each: no goldfish binary has a thread layout yet. The one that brings threads has to add its layouts to the test.
- No line that decides an order moved: the list is filled, held and walked in the order it was, and the test that reads the source's loop exits (`test_goldfish_blood.py`) passed on that source.

**Lists and copies still made anew**, seen while there, none changed; counts by site at 10,000 games, the lines those of `broodfire-2`'s source, of which the next change starts: **9.6, 14.0 and 78.5 a game in all** (`goldfish_allocations_step5_anvil-chorus_run1.txt`, `goldfish_allocations_step5_zada-hedron-grinder_run1.txt`, `goldfish_allocations_step3_run3.txt`). All of allocation, copying and freeing was 1.2%, 1.1% and 3.5% of the profile of `broodfire-2`, this list among it, so all of them together are worth less than that:

| Made anew | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Copies of the mana pool: `Pool.keeps` (`pool.blood:282`), `Game.pay_with_tap` (`game.blood:441`), `Game.keep_home`, `Game.loses_hold` (`combat.blood:172`, `:200`) | 0.02 a game | 2.4 | **21.1, 47 of 108.4 MiB** |
| **The attackers of a turn (`combat.blood:17`, and `:35` where a further combat fills it again), the list of the change that was not kept** | 8.0 | 7.9 | 8.1 |
| The lists of a hatch (`hatch_one`) | none | none | 14.7 |
| Copies of a cost and its pips in `Game.pay` | 0.01 | 1.5 | 11.5 |
| Other lists of a combat (`combat.blood:20`, `:43`) | none | none | 9.5 |
| What the pool keeps, a list of yes and no (`combat.blood:220`) | 0.01 | 0.4 | 2.2 |
| The ways to tap for a cost (`casts.blood:72` to `:152`) | 1.5 | 0.0 | 0.0 |
| A copy of a list of cards in `Game.cast_one` (`game.blood:311`) | none | 1.4 | none |

The larger parts of the profile are elsewhere ("Where the time goes before any change"): `assembly_costs` 19.5%, 23.8%, 14.3% and `Pool.match_pips` 18.3%, 15.3%, 30.9%.

**Tests of the label**, 14:09 to 14:42 UTC, at 320 games: the goldfish's files, `test_bench.py`, `test_compare_stages.py`, `test_compare_layouts.py` and `test_stages.py`: **3,130 passed**, at a load of 34 before and 38 after, on the busy machine above (`goldfish_tests_step5_kept-attackers_run1.txt`). After it one line of `allocs.sh` was cut in two (`goldfish_allocations_step5_kept-attackers_anvil-chorus_run2.txt` counts as run 1) and a comment in `test_bench.py` was shortened (its four tests of `goldfish_pairs.py` ran again in the runs below).

- Coverage in that run: 100% of `goldfish_pairs.py`, `compare_stages.py`, `compare.py` and `goldfish_run.py`, the Python that is new or changed. 20 data files of subprocesses could not be read, corrupt or empty; the rest had been combined, but this run's output does not show how many, since `combine` was quieted. The line that it does show, "Combined 0 files, 20 files errored", is of `report`, which tries again those that `combine` left. The run below shows both. `run.py` has 92% and `wire.py` 81%, neither changed: see there.
- The tests of the hatches' engine and of the exporter's whole games named `broodfire-2`; they now run each binary that plays the deck (`goldfish_run.playing`), so a new label is held by them without an edit.
- The build three times, from the source's folder, from another, and with an empty cache, gives `be422756...`; `blood check` and `blood lint` find nothing (`goldfish_builds_be422756_run1.txt`).

**Not measured**: the change on 16 processes at once, where allocations might meet; its effect on Python's part of the export, which it cannot change; whether any gain under 1% is there in time.

### The harness made stricter, on `broodfire-2`'s source

2026-12-31, after the runs above, whose figures it does not change. `goldfish/` is as at `103f90bb`, file by file; built three times, also in another folder and with an empty cache, it gives `b31b5f4b...`, the listed sha1 (`goldfish_builds_b31b5f4b_run4.txt`). These builds are made by `goldfish_step5_scripts/builds.sh` from here on: it writes a new file and refuses one that is there (`goldfish_builds_refused_step5_run1.txt`), where the script of run 4 could add to one.

| What | Seen to fail | Raw |
|---|---|---|
| The test of equal answers compares bytes as written, for both labels, whole and chunk by chunk; before, it read them in Python's text mode, which makes a carriage return before a line feed vanish. The later answer is then held against the contract | two programs around `broodfire-2` whose answers differ in that only: the test as it was **passes**, as it is it **fails**; the control, no difference, passes in both | `goldfish_line_ends_step5_run1.txt` (as it was), `_run2.txt` |
| The three listed labels by it, 100,000 games a deck: `anvil-2` and `zada-3` on one deck, `zada-3` and `broodfire-2` on two. broodfire-hatchery has one binary, so none there | 3 passed | `goldfish_same_answers_step5_run2.txt` |
| `compare_stages.py`: an answer's sha1 is of its bytes as written, for the mana engine's runs too | its new test failed on the code before it; and by an edit, below | `mutations_goldfish_pairs_step5_run4.txt` |
| `goldfish_pairs.py`: `records_sha256` is the digest of the games, taken once | its new test failed on the code before it; and by two edits, below. The test holds it to a literal, worked out in a shell off an answer typed by hand | the same |
| `can_see.py` refuses a run that lacks a deck of its binary: a report is written after each deck, with its end time, so a stopped one looked whole | the control run without its last deck, and a run of two binaries, each refused; on the whole run the same figures as before | `goldfish_can_see_step5_refused_run1.txt`, `goldfish_can_see_step5_run2.txt` |

**What the tests of `goldfish_pairs.py` see** (`mutate_pairs.py`, `mutations_goldfish_pairs_step5_run4.txt`): fourteen edits, each by itself in a copy, for its 10 tests, its 4 cases in `test_bench.py` and the new test of an answer's bytes. Unedited, 15 pass.

| Edit | Tests that fail |
|---|---|
| A sample's exit code and times are not looked at | 2 |
| A deck that one of the two does not play is not refused | 1 |
| It is left out, and nothing is said | 1 |
| Every deck of the first is timed, played by the second or not | 2 |
| Every answer has the same fingerprint | 4 |
| An answer is not held against the contract | 1 |
| The digest is taken of the digest | 1 |
| The digest is taken of an object's keys as they come, not in the alphabet's order | 1 |
| Before and now are swapped | 4 |
| The answers are said to be the same bytes, whatever they are | 2 |
| A report that is there is written over | 2 |
| A report is written in place, not beside it first | 10 |
| An answer's sha1 is of its text | 1 |
| The binaries are not looked at again after a deck | 1 |

Run 1 of that name is void, and says so: all ten passed, because the copy's tests imported the unedited file; run 2 lacks the test that sees that an answer's sha1 is of its bytes; in run 3, of ten edits, three tests failed by an exception before their assertion: the refusal of a deck, by the binary's own refusal, and the two that want one deck, as they took it out of a longer list. They now say first which decks they want, and the refusal is asked of a binary that could play the deck.

**Tests**, 15:13 to 15:37 UTC, at 320 games, the files as above (`goldfish_tests_step5_run2.txt`), on `STAGES` of three: **2,263 passed, 1 failed**, at a load of 8 before and 32 after.

- **The one that failed is of the mana engine's memory sampler** (`test_the_sampler_reads_what_ps_reads_of_the_binary_s_processes_alone`): its sweeps gave no figure, which `held_memory.at_once` does where they do not meet its condition. It passed in the earlier run; afterwards it passed 20 of 20 by itself and its whole file 48 of 48, at a load of 31 to 30 (`goldfish_tests_step5_sampler_run1.txt`). The sampler and the test are unchanged since `103f90bb`. **Cause unknown.** The load does not explain it by itself: the run that failed went from 8 to 32, and the one that passed from 34 to 38.
- Fewer cases than with `kept-attackers` listed, 2,264 for 3,130: each binary has its own.
- **Coverage**: 100% of the four files above. `combine` took 167 data files, skipped 2,760 as repeats and could not read 21, corrupt or empty; what those 21 processes ran is not counted, so each percentage may be low by it. `run.py`'s 92% and `wire.py`'s 81% are of these files' tests only: the mana engine's own tests of the two were not run, and what is left out are their refusals, the recording of the mana engine's deals and `wire.py`'s command line.
- **Not run**: the replays of the exporter's tests of 1,000 games or more, which need `BLOOD_PARITY_GAMES=10000`; the goldfish did not change.
- After it only the tests of `goldfish_pairs.py` changed, and the scripts that edit it: `test_goldfish_pairs.py`, `test_goldfish_same_answers.py` and `test_compare_stages.py` again, 15:49 to 15:51 UTC, at 320 games: 35 passed, at a load of 42 before and 38 after (`goldfish_tests_step5_run3.txt`).
- **On the work branch, before the commit**: `test_goldfish_pairs.py`, `test_goldfish_same_answers.py`, `test_compare_stages.py`, `test_stages.py`, `test_bench.py`, `test_goldfish_bench.py` and `test_goldfish_replayed.py`, 21:52 to 21:56 UTC, at 320 games: 285 passed in 293.75 s, at a load of 15 after; output not kept.

### Change B, `figures-1`: the answer as a chunk's figures. Kept

**Kept, 2026-12-31, by its own rule: end to end on one core, off the binary's own shuffles, an answer of figures takes 4.2x less CPU time than the same binary's records for anvil-chorus, 2.8x less for zada-hedron-grinder and 2.3x less for broodfire-hatchery**, each interval wholly below the control's. The games are the same: nothing that plays changed. What the binary does itself costs the same within the noise.

**What it is.** The request may ask for `"answer": "figures"`. The binary then sends for each chunk what the exporter makes of its games and nothing of any one game: by turn, for each of seven numbers, the values some game has and in how many games; five counts by turn; and for each assembly line the games that have it by each turn. With `"audit": n` the records of chunk `n` come too. The contract is the docstring of `adapter/goldfish_wire.py`; what Python holds an answer to is `adapter/goldfish_figures.py`. In Blood: `goldfish/figures.blood` (new), `Request.wanted` in `wire.blood`, and in `main.blood` the choice of what to write, after the chunk's timer line. The label's binary is `38937073...`, `--lto thin`; built three times, also in another folder and with an empty cache, it is the same, and `blood check` and `blood lint` find nothing (`goldfish_builds_38937073_run1.txt`; `_run2.txt`, 20:59 UTC, by `builds.sh`). The contract's text did not have to change for it.

**An answer of figures is validated as a sum, not game by game**; the owner accepted this for this experiment alone. What each kind of answer is held to is said under "Fewer checks" above, as corrected.

**Python's side**, written before the binary's and tested on figures made of `broodfire-2`'s records.

- `adapter/goldfish_figures.py` holds a chunk's figures to 17 rules. Each quotes the statement of the port that makes it true, and `test_goldfish_figures.py` fails when a quoted statement is gone; a new way off the battlefield that leaves the quoted ones in place it does not see. A later change that lets a permanent leave, be sacrificed or change its impact makes two of them wrong (`never_behind_the_turn_before`, `what_stays_true`).
- **What passes them all and may still be wrong**: one field's histogram in another's place, a turn's or a line's in another's, a wrong `meaningful_board` within its bounds, one game's error that another's hides. The audit finds those in its one chunk; the parity runs find them on the games that they play.
- 62 edits of the adapter, the benchmark and the stand-in for a binary, one at a time: the tests fail on each (`goldfish_figures_mutants_step5_run2.txt`). The acceptance tests passed on the stand-in, 370 of 370 (`goldfish_figures_acceptance_step5_run1.txt`). Those runs are of the stand-in as it was then. It took a key given twice, looked at the answer before the version and wrote its JSON with spaces, which tests that came with the binary do not allow. It has been brought to the contract since, and both were run again: 386 of 386, and each of the 62 edits is seen (`goldfish_figures_acceptance_step5_run3.txt`, `goldfish_figures_mutants_step5_run3.txt`). It still stopped with a Python error at a text that is not JSON or a request with no version, where the contract has a refusal; now it refuses these, and names a version, trace, tables or chunks that are not there. Again after that: 394 of 394, with 8 cases of texts that are no request, and 62 of 62 (`_run4.txt` of both).
- Python's CPU time from the answer's text to the exporter's merged lists, before there was a binary (`goldfish_figures_cpu_step5_run1.txt`, `.json`; 10,000 games in 16 chunks, own shuffles, medians of 7, load 12.7 to 14.4), records, figures and audited figures: 648, 13 and 58 ms for anvil-chorus, 672, 13 and 61 ms for zada-hedron-grinder, 696, 23 and 67 ms for broodfire-hatchery: figures 50x, 53x and 31x less than records, audited 11x, 11x and 10x less. The answer has 26x, 26x and 10x fewer characters: 3.3 to 3.4 million, and 126, 130 and 340 thousand.

**The method, settled before the first run.**

- *The keep rule*: `bench/goldfish_answers.py --end-to-end`, 20 pairs a deck, 10,000 games in the export's 16 chunks and one process, no two things at once. A sample is a fresh Python process that makes the tables, asks, checks, and makes the exporter's merged lists. Records before, figures now, and records again as the control, in the order `goldfish_pairs.py` gives its sides; the CPU time of the whole decides, by the medians of the pairs' ratios and their 95% intervals; a gain on each deck, or it is not kept. The binary's own cost is told and may rise.
- *The binary alone*: 100,000 games, one thread, 20 pairs: `goldfish_pairs.py`, `broodfire-2` against `figures-1`, both sending records; and `goldfish_answers.py`, figures against records of `figures-1`.
- *Against Python*: `goldfish_compare.py`, 10 rounds a deck after a warm-up, the pinned and the patched exporter, records, figures and audited figures, own shuffles and Python's games, one core and 16 processes. Quiet rounds are those in which every sample began at a one-minute load under 18, the rule of step 4.
- Each run starts at a load under 25, one at a time.
- *A second run against Python*, stated at 19:55 UTC, before it began, because much of the first was made on a busy machine: `goldfish_compare.py` again, 10 rounds a deck after a warm-up, both layouts, the three decks, records and figures, no audit. A deck starts at a one-minute load under 18; after 30 minutes of waiting for that, at one under 25, and it is said. Both runs are then pooled, all 20 rounds a deck, each run shown beside the pool, and the quiet rounds of both by themselves, by the rule above. No third run follows, whatever it says.

**The keep rule**, 16:00 to 16:05 UTC, load 12 to 16 before a sample (`goldfish_answers_step5_figures-1_end-to-end_run1.json`, `.txt`). Medians, and the median of the pairs' ratios with its 95% interval as "times less":

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **CPU time, records and figures** | 0.932 and 0.226 s | 1.235 and 0.447 s | 1.348 and 0.584 s |
| **figures** | **4.2x less** (4.0 to 4.3) | **2.8x less** (2.7 to 2.8) | **2.3x less** (2.2 to 2.3) |
| the ratio's interval | 0.234 to 0.249 | 0.353 to 0.366 | 0.427 to 0.448 |
| the control's | 0.969 to 1.022 | 0.985 to 1.009 | 0.957 to 1.021 |
| **Verdict** | **gain** | **gain** | **gain** |
| Python's part of it | 0.750 and 0.049 s: 15x less | 0.872 and 0.085 s: 10x less | 0.851 and 0.081 s: 10x less |
| the binary's | 0.180 and 0.176 s | 0.365 and 0.362 s | 0.490 and 0.504 s |
| Wall time | 0.962 and 0.230 s: 4.2x faster | 1.301 and 0.468 s: 2.8x faster | 1.454 and 0.624 s: 2.2x faster |
| Peak of the Python process | 98.6 and 63.0 MiB: 1.6x less (-36%) | 99.6 and 63.8 MiB: 1.5x less (-35%) | 99.7 and 66.5 MiB: 1.5x less (-34%) |
| Peak of the binary | 11.3 and 4.9 MiB: 2.4x less (-58%) | 11.5 and 5.0 MiB: 2.3x less (-56%) | 11.2 and 5.3 MiB: 2.2x less (-54%) |
| Both added, an upper bound | 110.1 and 68.1 MiB (-38%) | 110.8 and 68.9 MiB (-38%) | 111.0 and 71.9 MiB (-36%) |

"Where the time goes before any change" had put the most that could be had at 4.4x, 2.8x and 2.4x, with nothing left of the conversion.

**The binary alone.** In records mode the new binary against `broodfire-2`, 16:05 to 16:25 UTC, load 10 to 37 (`goldfish_pairs_step5_broodfire-2_figures-1_run1.json`, `.txt`); the answers are the same bytes:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Cycles | +0.91% (-0.85 to +1.88) | -0.43% (-1.70 to +1.02) | +0.18% (-1.30 to +0.77) |
| control | +0.81% (-0.55 to +2.45) | +0.28% (-0.70 to +1.67) | +0.15% (-1.04 to +0.99) |
| CPU time | +0.83% (-0.88 to +1.89) | -0.37% (-1.25 to +0.96) | -0.11% (-0.95 to +0.58) |
| Instructions | +0.04% (-0.02 to +0.11) | +0.02% (-0.01 to +0.06) | -0.01% (-0.03 to +0.02) |
| Peak memory | -0.17% (-1.56 to +0.11) | -1.94% (-3.51 to -0.13) | -0.91% (-2.72 to +0.29) |
| **Verdict, by cycles and by CPU time** | within the noise | within the noise | within the noise |

Figures against records, both of `figures-1`, 16:25 to 16:43 UTC, load 7 to 38 (`goldfish_answers_step5_figures-1_binary_run1.json`, `.txt`). This is what making the histograms costs, less the records that need not be written:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Instructions, records and figures | 24.90 and 24.45 billion | 49.53 and 49.08 billion | 62.56 and 62.35 billion |
| | -1.78% (-1.84 to -1.75) | -0.88% (-0.95 to -0.85) | -0.44% (-0.49 to -0.34) |
| Cycles | +0.88% (-0.24 to +1.54) | -0.61% (-2.62 to +0.32) | +1.88% (+0.12 to +3.06) |
| control | -0.24% (-1.97 to +0.80) | -2.40% (-3.42 to -1.08) | -0.06% (-1.18 to +0.95) |
| CPU time | +0.67% (+0.45 to +2.10) | -0.61% (-1.73 to +0.33) | +1.46% (-0.19 to +2.78) |
| control | -1.19% (-1.96 to +0.82) | -2.63% (-3.51 to -1.04) | +0.14% (-0.59 to +0.83) |
| **Verdict, by cycles and by CPU time** | within the noise | within the noise | within the noise |
| Peak, 100,000 games, records and figures | 80.3 and 19.2 MiB: 4.2x less | 76.6 and 15.1 MiB: 5.0x less | 103.6 and 18.5 MiB: 5.4x less |

It takes fewer instructions and, if anything, no fewer cycles: on two decks the median is above the control's, by up to 2%, and the intervals overlap. The second run of `histograms.py`, below, shows no difference in cycles either: by the median of its ten rounds' own ratios figures over records is +3.6% (least to most: -0.6 to +13.7), +1.6% (-1.8 to +4.5) and +0.8% (-12.5 to +5.3), by the ratio of the two medians that its raw file prints +8.1%, +2.2% and -2.1%, and it had no control (`histogram_ratios.py`, `goldfish_histogram_ratios_step5_run2.txt`).

**Allocations** (`allocs.sh DECK figures-1`, with `ANSWER=figures` for those; 10,000 games in 16 chunks off own shuffles; `goldfish_allocations_step5_figures-1_{deck}_records_run1.txt` and `_figures_run1.txt`), records and figures. The games are played the same, so theirs are the same; what the answer adds is in the whole run, which has the request read and the tables made too:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| A game, after a chunk's first: allocations; bytes | 9.6; 2.9 kB | 14.0; 3.3 kB | 78.5; 10.5 kB |
| The whole run by the game, records | 9.69; 3.7 kB | 14.10; 4.2 kB | 78.58; 11.4 kB |
| figures | 9.76 (+0.7%); 2.9 kB (-21%) | 14.17 (+0.5%); 3.4 kB (-19%) | 78.68 (+0.1%); 10.7 kB (-6%) |

**How a histogram is counted.** Each game's value is looked for among the few already found, by halves, and put in its place where it is new. The first version sorted a turn's values and counted them; it is kept as `goldfish_step5_scripts/by_sorting.patch` and measured beside this one by `histograms.py` (100,000 games, 10 rounds after a warm-up; the same bytes), twice. Run 1, 18:20 to 18:27 UTC, load 11 to 25, kept its medians alone (`goldfish_histograms_step5_run1.txt`): sorting takes 1.53, 1.53 and 1.39 billion instructions more (+6.2%, +3.1%, +2.2%), and by the medians 3.0%, 3.0% and 0.1% more cycles. Run 2, 20:51 to 20:58 UTC, load 11 to 22, keeps every sample with its loads (`goldfish_histograms_step5_run2.json`, `.txt`): 1.48, 1.49 and 1.41 billion more, by the medians of the rounds' own ratios, with the least to the most in brackets, +6.1% (+5.8 to +6.5), +3.0% (+2.6 to +3.1) and +2.2% (+2.1 to +2.5); cycles +1.1% (-2.2 to +6.7), +1.1% (-5.0 to +3.1) and +0.3% (-1.4 to +13.9) (`goldfish_histogram_ratios_step5_run2.txt`). The gain in instructions is there in both runs; one in cycles is not shown. No verdict was made for it. A table indexed by the value was not tried: the largest damage of a game has no bound in the contract but that of its type.

**Against Python**, 10,000 games in 16 chunks, two runs of ten rounds a deck after a warm-up, and both as one. Raw: `goldfish_compare_step5_figures-1_{deck}_run1`, `_run2`, `.json` and `.txt`; every row below with its least and most, by `compared.py --pool`, in `goldfish_compared_step5_figures-1_run2.txt`. The script told runs apart by their files' names alone, so that two of one name in two folders would have been taken for one; it goes by the path now, and refuses a run named twice and runs of other exporters (`goldfish_compared_refusals_step5_run1.txt`). On the same six files it prints the same, line for line (`_run3.txt`). Run 1 was made from 16:51 to 18:19 UTC on a machine that was busy for much of it, run 2 from 19:55 to 20:50; each deck of run 2 began at a load under 18, after a wait of 0, 45 and 75 s. During anvil-chorus's one-core rounds of run 2, from 20:01 to 20:04 UTC, a few short test runs of one or two processes, under a minute in all, ran beside it, at loads of 8 to 10, so those rounds count as quiet. Which rounds they were is not known: the samples carry no clock time, and by their durations it is the later ones, from about round 6. As a measure of how much it could matter, and not of what the tests cost: without rounds 5 to 10 the quiet rounds would give 111x and 72x over 7 rounds, where they give 99x and 68x over 13, and both runs 110x and 72x for 106x and 70x; figures over records 4.07x for 4.04x and 4.05x. Without rounds 6 to 10 alone: 108x and 70x over 8, 109x and 72x, 4.05x and 4.07x (`without_rounds.py`, `goldfish_without_rounds_step5_figures-1_run1.txt`). So the multiples of Python kept here may err on the low side, and the keep verdict, whose runs were made before, does not move. Medians of the rounds' own ratios, each rounded once, from the samples in the `.json` files and not from the three digits that `compared.py` prints.

What hangs least on how busy the machine was is **the gain of figures over the same binary's records in the same rounds, both runs, own shuffles: 4.05x, 2.75x and 2.35x less CPU time end to end on one core; with 16 processes 2.6x, 2.1x and 2.1x less wall time**, and 2.15x, 1.72x and 1.67x less CPU time (anvil-chorus, zada-hedron-grinder, broodfire-hatchery). By run and in the quiet rounds alone:

| Figures over records, own shuffles, end to end | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| One core, CPU: run 1; run 2; both | 4.05x; 4.05x; 4.05x | 2.88x; 2.71x; 2.75x | 2.37x; 2.28x; 2.35x |
| quiet rounds | 4.04x | 2.71x | 2.32x |
| 16 processes, wall: run 1; run 2; both | 2.62x; 2.71x; 2.63x | 2.01x; 2.12x; 2.07x | 1.99x; 2.21x; 2.07x |
| quiet rounds | 2.79x | 2.07x | none |

Over Python; the first figure is over the pinned exporter and the second over the patched one, and with a minus sign Blood takes that many times more. One core, one process of Blood, CPU time end to end but where said:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load of run 1; run 2 | 13 to 33; 7 to 10 | 9 to 35; 5 to 14 | 14 to 40; 7 to 31 |
| Quiet rounds of run 1; run 2 | 3; 10 | 4; 10 | none; 5 |
| Own shuffles, figures: run 1 | 110x and 73x | 98x and 81x | 75x and 58x |
| run 2 | 99x and 66x | 102x and 68x | 80x and 56x |
| **both, 20 rounds** | **106x and 70x** | **99x and 70x** | **76x and 57x** |
| **quiet rounds** | **99x and 68x**, of 13 (111x and 72x, of 7, without rounds 5 to 10 of run 2) | **101x and 68x**, of 14 | **76x and 54x**, of 5 |
| Own shuffles, records, quiet rounds | 25x and 16x | 37x and 25x | 32x and 23x |
| the same in step 4, all rounds | 25x and 17x | 39x and 26x | 29x and 22x |
| Own shuffles, audited, run 1 alone | 87x and 59x | 85x and 71x | 69x and 53x |
| Python's games, figures: both | 15x and 9.9x | 21x and 14x | 22x and 17x |
| records: both | 10x and 6.8x | 15x and 11x | 16x and 12x |
| Own shuffles, figures, wall: both | 106x and 71x | 98x and 70x | 77x and 61x |
| quiet rounds | 101x and 68x | 101x and 67x | 76x and 55x |
| Own shuffles, figures, peak, added, an upper bound: both | 1.00x and 1.01x | -1.03x and -1.02x | -1.05x and -1.07x |
| records: both | -1.62x and -1.61x | -1.66x and -1.63x | -1.65x and -1.66x |
| **Python's share of Blood's CPU time, own shuffles, figures**; records: both | 22%; 81% | 18%; 70% | 14%; 63% |

16 processes, own shuffles, wall time end to end but where said:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load of run 1; run 2 | 32 to 43; 10 to 28 | 12 to 22; 9 to 27 | 23 to 43; 19 to 22 |
| Quiet rounds of run 1; run 2 | none; 5 | 7; 5 | **none; none** |
| Figures: run 1 | 7.4x and 5.8x | 6.6x and 4.3x | 12x and 8.4x |
| run 2 | 6.8x and 5.2x | 6.0x and 4.5x | 7.1x and 5.4x |
| **both, 20 rounds** | **7.3x and 5.4x** | **6.3x and 4.4x** | **8.6x and 6.0x** |
| least to most | 5.1x to 26x; 3.6x to 17x | 5.2x to 10x; 3.5x to 6.2x | 4.3x to 18x; 3.3x to 15x |
| **quiet rounds** | **7.4x and 4.8x**, of 5 | **6.0x and 4.3x**, of 12 | **no quiet rounds** |
| Records: run 1; run 2 | 3.0x and 2.2x; 2.5x and 1.8x | 3.1x and 2.1x; 2.7x and 2.1x | 5.4x and 4.0x; 3.9x and 2.6x |
| quiet rounds | 2.6x and 1.8x | 3.0x and 2.1x | none |
| **the same in step 4, quiet rounds** | 2.25x and 1.55x, of 10 | 3.25x and 2.08x, of two | 2.60x and 1.99x, of 10 |
| Audited, run 1 alone | 7.2x and 5.4x | 5.8x and 4.0x | 12x and 8.4x |
| Python's games, figures; records: both | 1.9x and 1.4x; 1.4x and 1.0x | 1.9x and 1.3x; 1.4x and -1.02x | 2.6x and 1.9x; 2.0x and 1.4x |
| CPU time, figures; records: both | 41x and 29x; 19x and 13x | 49x and 35x; 28x and 20x | 41x and 31x; 24x and 18x |
| Peak, added, an upper bound for each side, figures; records: both | 6.3x and 6.3x; 5.0x and 5.0x | 6.1x and 6.1x; 4.9x and 5.0x | 5.6x and 5.6x; 4.6x and 4.6x |

- **A busy machine flatters the wall time with 16 processes**: Python's grows more than Blood's, by inference because the exporter has 16 processes that wait for a core. Run 1 shows it on broodfire-hatchery: at a load of 23 to 43 its *records* came out at 5.4x and 4.0x, where step 4's quiet rounds gave 2.60x and 1.99x, and how records are played had not changed. No round of either run was quiet there. An estimate for a quiet machine is step 4's records times the gain of figures over records, 2.07x: about 5.4x and 4.1x. For anvil-chorus the same product is 5.9x and 4.1x, for zada-hedron-grinder 6.7x and 4.3x.
- **The CPU multiples on one core are flattered too, by less.** On broodfire-hatchery the pinned exporter took 44.2 s of CPU time in run 1, and 39.8 s in the quiet rounds of run 2, where step 3's quiet run, at a load of 4 to 6, had 31.0 s: by that run's records, 28.7x, and the 2.35x of figures over them, it would be about 68x and not 76x.
- **The plan's guess that the peak on one core falls below Python's did not come true**: it is level with it on anvil-chorus, 2% to 3% above on zada-hedron-grinder and 5% to 7% on broodfire-hatchery. Nearly all of it is the Python process that asks; the binary has 5 MiB.
- **The audit costs 21%, 13% and 8% more CPU time than figures alone** on one core off own shuffles (run 1, rounds from +5% to +39%); the plan had about 20% for anvil-chorus. With it the answer is still 3.3x, 2.5x and 2.2x less than records.
- **The engine-alone figures of an answer of figures are not to be set beside step 4's**: they hold the making of the figures, and a much shorter answer to send. The raw files have them, under names that say "engine". What can be compared like for like is the games by the binary's own timer, whose line comes before the figures are made: there, in run 1, the records' time is 0.95x to 1.04x the figures', by medians.
- **The fingerprints of these runs are not those of step 4's**: they are of each chunk's lists sorted, since figures do not say which game had what. Equal ones say equal values in each chunk, not equal games; that the games are equal is said by the parity of the records, below, and by the comparison itself, which admits a binary by its records before it times anything.
- In the end-to-end files of `goldfish_answers.py` that were made before 20:00 UTC (`goldfish_answers_step5_figures-1_end-to-end_run1.json`), a sample's `answer_sha1` is not the sha1 of an answer: it holds the sha256 of the sample's values, the comparison's fingerprint. From here on the script calls it `fingerprint`. In its files of the binary alone, `answer_sha1` is what it says.

**Where the time goes now.** Python's part, 18:19 to 18:20 UTC, load 17 to 21, 10,000 games on one core, medians of 10 (`figures_parts.py`, `goldfish_figures_parts_step5_figures-1_run1.txt`, `.json`), as shares of the whole:

| Part | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The binary | 76.2% | 80.3% | 85.3% |
| **Python, all of it** | **23.8%**, 55 ms | **19.7%**, 84 ms | **14.7%**, 85 ms |
| The tables made | 4.8% | 5.3% | 3.1% |
| The request checked, as it is made and again as it is sent | 3.9% and 5.1% | 3.7% and 5.0% | 2.1% and 2.6% |
| The process started, waited for and read | 1.6% | 1.0% | 0.8% |
| The answer parsed, held against the contract and its rules | 3.5% | 1.9% | 3.0% |
| The figures made the exporter's lists | 2.5% | 1.3% | 1.4% |
| The merge | 1.4% | 0.8% | 0.6% |

The binary, by samples of `sample` on its source built with `--symbols`, 8 runs, `--lto thin`, 18:27 to 18:30 UTC, load 7 to 12 (`goldfish_profile_step5_figures-1_{deck}_run1`, `.txt`):

| Part, of the binary | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The search for a payment | 25.7% | 20.5% | 41.6% |
| The lines and the assembly's costs | 21.0% | 50.6% | 22.1% |
| Casts | 16.0% | 9.9% | 6.7% |
| The board read for mana | 15.2% | 7.3% | 8.8% |
| The figures made and written | 3.7% | 1.6% | 1.5% |

These shares are of the listed form of the binary. `groups.py` says to read the groups off the build without `--lto thin`, because with it a function that was put into its caller counts as the caller's, whose group may be another. Both are in the raw files. By the build without it the five rows are, in the same order, 25.0%, 23.3%, 15.4%, 14.9% and 3.2% for anvil-chorus; 20.0%, 50.0%, 9.7%, 7.2% and 1.7% for zada-hedron-grinder; 41.2%, 21.4%, 6.2%, 9.1% and 1.6% for broodfire-hatchery: no more than 2.3 points from the table, and the order of the first two the same on each deck.

**The next candidates, ranked by the most each could give end to end on one core with an answer of figures**, as if all of the part went (the two tables multiplied, from the unrounded shares; anvil-chorus, zada-hedron-grinder, broodfire-hatchery):

1. The search for a payment: 1.24x, 1.20x, 1.55x.
2. The lines and the assembly's costs: 1.19x, 1.69x, 1.23x.
3. What is worked out for casts: 1.14x, 1.09x, 1.06x.
4. The board read for mana: 1.13x, 1.06x, 1.08x.
5. All of Python's part: 1.31x, 1.24x, 1.17x; in it the second check of the request 1.05x, 1.05x, 1.03x and the tables 1.05x, 1.06x, 1.03x.
6. The making of the figures: 1.03x, 1.01x, 1.01x.

**What it was held to**

| Held | Result | Raw |
|---|---|---|
| Records of the label: every record, question of a payment and all 48 counters, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, twice | `goldfish_parity_step5_figures-1_{deck}_run1`, `_run2`, `.json` and `.txt` |
| Figures of the same 176 chunks a deck and of the export's own 16, against Python's own games, asked for twice: of the libraries of each game's shuffles, and of the same games' hands and libraries after Python's own mulligans | the same, by value and type, in every chunk of both kinds, 110,000 games a deck | `goldfish_parity_step5_figures-1_{deck}_run2.json`, `.txt`, 20:59 to 21:02 UTC. Run 1 asked for the first kind alone |
| The answers of records of `broodfire-2` and of `figures-1`, 100,000 games off own shuffles, the three decks | the same bytes, whole and chunk by chunk; 6 of 6 cases, the older labels' among them | `goldfish_same_answers_step5_run3.txt` |
| The same of four chunks of 40 games: own shuffles, given libraries, hands dealt; the trace off, digest and full; and each with `"answer": "records"` said, for `figures-1` | the same bytes, 6 of 6 cases (beside `anvil-2` and `zada-3` with the trace off alone, as these do not count the searches). The adapter leaves a key out where a deck has nothing to say, and these requests are compared as it writes them | `goldfish_same_answers_step5_run4.txt` |
| The same with an explicit null for each part of the tables that the deck has none of, of `broodfire-2` and `figures-1`, 40 games off own shuffles. Nulls deeper in the tables are not compared | taken by both, the same bytes as without them, on the three decks | `goldfish_tests_step5_figures-1_run5.txt` |
| Figures: random decks, 0 and 1 turns, a deck with no combo line, one with no assembly line, no chunk, a chunk of one game, each kind of deal, own shuffles against the same binary's records; the published sections; the refusals; at the export's 10,000 games and 40 random decks a draw | 382 passed | `goldfish_figures_acceptance_step5_run2.txt` |

The acceptance tests failed on `broodfire-2`'s source before the change, 54 of 66 (`goldfish_figures_red_step5_run1.txt`); the 12 that passed are refusals, which a binary that has no such field makes too. Added to those that came with Python's side: a kind of answer given as an object or null, larger and odd values of the audit, a key given twice, another version said before an answer that there is not, a small answer as text typed by hand, and the answer before the adapter reads it.

**Seen to fail** (`mutate_figures.py`, `mutations_goldfish_step5_figures-1_run2.txt`): 25 edits of the lines of this change, each by itself in a copy of the source, built as the listed binary is, against the acceptance tests at 320 games. Unedited, 78 pass. **24 fail at a test's own assertion**: a value counted twice or written one too high, two histograms or two counts that change places, a histogram of the turn before, a count of the last turn, the first game left out of either, a chunk with a game more, values that fall, a line counted a turn late, one never assembled counted, a turn's own assemblies alone, another line's turns, values kept from turn to turn; the audited chunk the one before, or under the next one's number; and each refusal taken away: an audit past the last chunk, a null one, one beside records, a trace beside figures, another answer, one not said taken for figures, a timer line before the refusals. **One survives: the figures made before the timer line.** No behavioural test can see it: the line's time is then longer, and nothing says how long it should be. The order is read in the source, `main.blood:28-38`. In run 1, stopped by hand, most of the same edits were refused by a rule of the adapter's and not by an assertion: a wrong figure mostly contradicts another. The test that reads the answer before the adapter does was added for that.

**Each assertion of the acceptance tests seen to fail by itself** (`violations.py`, `goldfish_figures_violations_step5_run2.txt`). The runs above did not show that: on the source before the change most tests failed by the adapter's refusal or by unpacking a list of another length. Now each violation is one edit, nearly all of the stand-in for a binary, which then answers wrongly in one way, and the assertion named for it must be the one that fails: 45 of 45. Among them are a key given twice taken, another version not refused by its exit code, and an answer refused before the version; a space after a comma for the answer typed by hand; each trace, each kind of deal and records asked for by name for the test of equal bytes; and for the parity run the figures of the games after their mulligans not asked for, wrong in one chunk of either kind, and a hand the other way round. The test of a chunk with a fault now asserts how many lines there are before it unpacks them. In run 1 one of 45 did not reach its assertion, as a rule of the adapter saw that violation first; it was replaced by one that no rule sees. **Again**, 22:16 to 22:19 UTC, with 8 more: exit code 1 and a line more on stderr beside the right small answer, and beside the right answer of no chunk, which has no timer line; a text that is not JSON, a request with no version and a key that is not there without its name, on the stand-in; and another answer where a null is given: **53 of 53** (`goldfish_figures_violations_step5_run5.txt`). Runs 3 and 4 stopped before their end, at a test that left the stand-in out and at an edit whose text had changed; both are kept.

**The record of a game was looked at and not changed.** `Played` is 440 bytes of which 80 to 88 are what a record says; the rest is room for the counters. A chunk of the export holds 625 of them, 0.26 MiB, and gives them back before the next. With figures the binary's peak is 4.9 to 5.3 MiB of about 70, so a smaller record could save under 0.4% there (arithmetic, not measured). Where it could show is 100,000 games in 16 chunks, 2.6 MiB of 15 to 19, a run that nobody makes for its result.

**The benchmark of the two answers**: nine edits of `goldfish_answers.py`, one at a time (`mutate_answers.py`, `mutations_goldfish_answers_step5_run2.txt`): a test's assertion fails on each. In run 1 one passed: end to end, records asked for on both sides. The test that reads which side is asked for was added for it, after the timed runs; that those had figures is seen in their numbers, 15x less of Python's time among them. With the sample's key named anew (above) and a tenth edit, which gives the fingerprint the old name again, each of the ten is seen (`mutations_goldfish_answers_step5_run4.txt`).

**Tests**, 18:54 to 19:31 UTC, at 320 games: the goldfish's files, `test_bench.py`, `test_compare_stages.py`, `test_compare_layouts.py` and `test_stages.py`: **3,654 passed, 1 failed**, load 26 before and after (`goldfish_tests_step5_figures-1_run1.txt`).

- The one that failed counts by name where the source could make an id of a number (`test_a_number_becomes_an_id_in_one_place`). It counts the word `raw`, which `wire.blood` now has once, in the JSON attribute of the audit's field. That is no id. The test now names it as what it is, by itself, so that one more use of the word, or another in its place, still fails: both seen (`goldfish_ids_named_step5_run1.txt`).
- After it that test and `test_goldfish_answers.py` alone were changed: they, and the tests that read the source or an answer of figures, again, 19:36 to 19:38 UTC: 964 passed (`goldfish_tests_step5_figures-1_run2.txt`).
- Coverage of run 1: 100% of `goldfish_answers.py`, `goldfish_figures.py`, `goldfish_merge.py`, `goldfish_run.py`, `goldfish_schema.py`, `goldfish_wire.py`, `goldfish_pairs.py` and `compare_stages.py`, 99% of `goldfish_compare.py`, 96% of `goldfish_parity.py`. 19 data files of subprocesses could not be read, corrupt or empty; what those processes ran is not counted.
- **All of them again**, 21:16 to 21:46 UTC, at 320 games, after the changes to the tests, the stand-in, `goldfish_parity.py`, `goldfish_answers.py` and `compare_stages.py` that are told above: **3,664 passed, 4 skipped, none failed** (`goldfish_tests_step5_figures-1_run3.txt`). The four are the test that waits for the next label. Coverage as in run 1, with `goldfish_parity.py` at 97%; 21 data files could not be read.
- After the changes to the small answer's test, the stand-in and the test with nulls, the files that hold or use them, 22:07 to 22:13 UTC, at 320 games: **597 passed, 4 skipped** (`goldfish_tests_step5_figures-1_run4.txt`); the equal-answers file once more, as its new test was then widened to later labels: 15 passed (`goldfish_tests_step5_figures-1_run5.txt`).
- Not run at the time: the mana engine's own tests, whose files changed only as said under "The method". They are in the suite below.
- The exporter's own tests replayed on the new binary, those of 1,000 games or more among them, at 10,000 games, 19:39 to 19:46 UTC: 147 passed, each binary that plays the deck (`goldfish_replayed_step5_figures-1_run1.txt`).

| Check of the whole, 2026-12-31, UTC | Result | Time | Load | Raw |
|---|---|---|---|---|
| Quick, every test file, the mana engine's and the goldfish's, the seven binaries, `anvil-2`, `zada-3`, `broodfire-2` and `figures-1`, 320 games a deck, 22:28 to 22:45 | 5,546 passed, 4 skipped: the test that waits for the next label | 1,009.40 s | 13 before, 11 after | `goldfish_quick_all_labels_run5.txt` |
| Lines covered, the goldfish's tests and `test_compare_stages.py`, 320 games a deck, 22:45 to 23:10 | 3,521 passed, 4 skipped. 100% of each file of `adapter/` and `bench/` that step 5's changes touch or add, but `goldfish_compare.py` (99%) and `goldfish_parity.py` (97%); of the goldfish's other files 100%, but `goldfish_trace.py` (97%). 11 data files of processes could not be read, corrupt or empty; what those ran is not counted | 1,506.05 s | 11 before, 8 after | `goldfish_coverage_step5_figures-1_run1.txt` |
| Before the commit, after the documents: `test_goldfish_figures.py`, `test_goldfish_figures_blood.py`, `test_goldfish_same_answers.py`, `test_goldfish_answers.py`, `test_goldfish_pairs.py`, `test_stages.py`, `test_goldfish_bench.py`, `test_goldfish_wire.py` and `test_goldfish_schema.py`, 320 games a deck, 23:23 to 23:30 | 790 passed, 4 skipped | 421.95 s | 7 before, 8 after | not kept |
| Rebuild from the commit, 23:30: `goldfish/` of `55809d15` unpacked by `git archive` into an empty folder and built with `--lto thin` into a file named `goldfish` | sha1 `389370737dbbfb3b2976552b63b0f70799c56dc9`, the one measured; the entry's commit written after it | | 7 before | not kept |

**Not kept**: the outputs of four script starts that failed before any sample, one of `enum_spellings.py` and three of `allocs.sh`. No figure given here is missing for it.

**Not measured**: an answer of figures under threads, of which the binary has none; other sizes than 10,000 and 100,000 games. **Not seen by any test**: that the figures are made after the timer line, which is read in the source.

#### Known, refused from the next label

Two places where the binary reads a request more loosely than the contract (`adapter/goldfish_wire.py`). The adapter writes neither. The owner decided on 2026-12-31 that they are written down here and refused from the next label, and that `figures-1` stays as it is. **Both are refused since `strict-1`** (2027-01-01, below).

1. **The audit's chunk is held to the number of chunks alone** (`Request.audited`, `wire.blood:349-357`), not to the contract's own upper bound as well. The two differ only for a request of more than 2^31 chunks. Read in the source, not observed.
2. **A name may be spelt as an object**, since step 2: where the contract has the text `"off"`, `{"off":{}}` is read as the same. Seen on `broodfire-2` and on `figures-1` alike (`enum_spellings.py`, `goldfish_enum_spellings_step5_run1.txt`), for `trace` and for the `role` of a card that supplies a piece, `"tutor"` or `"recursion"`, in zada-hedron-grinder's tables: `{"off":{}}`, `{"off":{"x":1}}`, `{"tutor":{}}` and `{"tutor":{"x":1}}` are played, exit code 0, with the answer of the good request. `{"off":null}`, a name that there is not, and that in an object are refused, exit code 2, by the field's name. `answer` is read by hand and refuses each of these.

The refusal of the second is written as a test that each label after `figures-1` runs (`test_a_name_that_is_spelt_as_an_object`); on `figures-1` it fails, which is the gap (`goldfish_figures_spelt_red_step5_run1.txt`), and it passes on the stand-in.

### Change C, first group: the search for a payment

2027-01-01, on commit `37ac6beb`. The plan's row C: a profile, then the search for a payment, its sorts first, one label a change, each built on the last one kept. The group begins with a label that changes no speed, `strict-1`, which refuses the two requests above. It ends after at most four candidates of the search, or where the next item of the profile's could give under 2% end to end by arithmetic. The labels' commits: `strict-1` `6bb0c4b2`, `insert-1` `b34d8916`, `passes-1` `6f68b42a`, `tries-1` `6103e827`, `payable-1` `eacd794c`.

**The method, settled before the first run.**

- *What is timed*: `goldfish_pairs.py --answer figures` (the option is new; before it the harness asked for records alone): 100,000 games a sample, off the binary's own shuffles from the export's 16 seeds, one thread, a fresh process a sample, the trace off, both sides asked for figures. A change pair and a control pair a number, in the order of "The method" above, after a warm-up.
- *How many*: **20 pairs a deck for `strict-1`, 40 for each candidate of the search**, which tell about 3% (`can_see.py`, above). The median of the pairs' ratios and its 95% interval.
- *The verdict*, by cycles, is step 5's: kept with a gain on at least one deck, its interval wholly below the control's, and a loss on none. Within the noise on every deck is not kept. `strict-1` is not held to that: it is kept because the owner decided it, and its run is to show that it costs nothing; **within the noise is what is expected of it**, as no line that plays a game changed.
- A run starts at a one-minute load under 25. A run that is made again is pooled with the first and each is shown.
- *Told beside the cycles*: instructions, CPU time, peak memory, and the allocations a game.
- *What is not kept* is taken out of the source and of `STAGES`, and stays as a patch beside its measurements.

**What each candidate has to show before it is timed**: both kinds of answer byte for byte those of the label before (`test_goldfish_same_answers.py`, which now compares figures too, with an audit and without), unless it says that it leaves out a counted search; the records, each question of a payment and the 48 counters (from `tries-1` on, by decision 13, 47 of them and the count of tries within the bounds of "Tries of the search that the port leaves out") Python's on the export's 10,000 games and 100,000 further ones, a deck, and the figures (`goldfish_parity.py`); the tests, random decks among them; and mutants of each line whose order decides what is found, each failing at an assertion.

#### `strict-1`: the two requests refused. Kept, by the owner's decision

The label's source is `figures-1`'s but for the reading of a request, in three files. `Request.audited` refuses a chunk past 2^31 - 1, the contract's bound, before it looks at how many chunks there are (`audit: 2147483648 passes 2147483647`). `trace` and a supply's `role` are read as texts and matched by hand (`Trace.of`, `Role.of`), as `answer` already was: an object is refused by the field's name, and a text that is no name by what it may be (`trace: neither off, digest nor full`). The binary is `79c42bb5...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_strict-1_run1.txt`).

**These two are all the names of a request that an object could stand for.** Each field that the decoder reads into an enum was looked for in the source and asked with an object, a list, a null and a bare text: `trace` and `role` took the object; the enums with fields, a card's `entry` and a chunk of deals, are objects in the contract, with the name in `kind`, and refuse all four; `answer` is read by hand. That was tried on `figures-1`; the tests hold the three names on each label. **Corrected 2027-01-01:** the output of that trial was not kept. It was repeated after the fact on the same binary, 08:51 UTC, with the two decks' every kind of `entry`, both roles, the trace and a chunk, and is kept: `goldfish_enum_fields_step5_figures-1_run1.txt` (`enum_fields.py`). It says the same of what it asked: of these only `trace` and `role` take an object, an empty one and one with a field in it; the same name with a null in it is refused there too, and so is the name in a list. A bare null was not asked again, nor a list in place of a card's `entry` or a chunk, nor the two other kinds of deals.

| Held | Result | Raw |
|---|---|---|
| Parity, questions and all 48 counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks | `goldfish_parity_step5_strict-1_{deck}_run1.json`, `.txt` |
| The same answers as `figures-1`, 100,000 games a deck off the binary's own shuffles: records in one process and in a process a chunk, figures without an audit and with one | the same bytes, 6 of 6 | `goldfish_same_answers_step5_strict-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw, the exporter's own tests replayed among them | 1,273 passed | `goldfish_acceptance_step5_strict-1_run1.txt` |
| The new tests on `figures-1`'s binary | 5 failed, each at its assertion: the four names spelt as an object, the audit past the bound | `goldfish_strict_red_step5_run1.txt` |
| Nine edits of the source, each by itself | each fails at an assertion | `mutations_goldfish_step5_strict-1_run1.txt`, `_run2.txt` |
| Allocations | a game `figures-1`'s, in number and bytes; the whole run up to 10 more, as the request is read | `goldfish_allocations_step5_strict-1_{deck}_figures_run1.txt` |

**Against `figures-1`**, 2027-01-01, 02:42 to 02:56 UTC, the first sample at a load of 23: 20 pairs of each kind a deck, answers of figures. `goldfish_pairs_step5_figures-1_strict-1_run1.json`, `.txt`. The one run made. As expected, within the noise on each deck: the two checks cost nothing that shows.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 10 to 23 | 7 to 14 | 5 to 9 |
| **Cycles** | **-0.13%** (-2.11 to +1.58) | **+0.08%** (-0.33 to +1.03) | **+0.24%** (-0.42 to +1.11) |
| control | -0.08% (-1.36 to +0.69) | +0.26% (-0.13 to +0.60) | +0.09% (-1.36 to +0.55) |
| **Verdict, by cycles; by CPU time** | **within the noise**; within the noise | **within the noise**; within the noise | **within the noise**; within the noise |
| Instructions | 0.00% (-0.03 to +0.04) | 0.00% (-0.01 to +0.01) | +0.01% (-0.01 to +0.08) |
| control | +0.01% (-0.05 to +0.03) | 0.00% (-0.01 to +0.03) | 0.00% (-0.02 to +0.02) |
| CPU time | -0.33% (-2.10 to +1.55) | +0.10% (-0.42 to +2.14) | +0.18% (-0.53 to +1.73) |
| control | -0.34% (-1.78 to +0.84) | +0.05% (-0.23 to +0.75) | -0.01% (-1.45 to +0.60) |
| Wall time | -0.67% (-4.31 to +1.61) | +0.25% (-0.49 to +4.10) | +0.28% (-0.66 to +2.41) |
| control | -0.11% (-2.60 to +1.78) | +0.28% (-0.19 to +1.81) | +0.12% (-1.84 to +0.66) |
| Peak memory | +3.09% (-5.60 to +20.74) | -5.16% (-19.85 to +6.05) | -1.19% (-9.49 to +6.09) |
| control | -0.06% (-4.32 to +5.69) | +7.67% (-7.85 to +18.17) | -4.43% (-10.18 to +0.04) |
| Medians, before and now: cycles, billion | 6.93 and 6.83 | 13.58 and 13.47 | 18.85 and 18.92 |
| instructions, billion | 24.43 and 24.43 | 49.01 and 49.00 | 62.06 and 62.06 |
| CPU time, s; peak, MiB | 1.64 and 1.62; 17.0 and 16.6 | 3.20 and 3.18; 15.0 and 13.8 | 4.50 and 4.47; 18.4 and 18.1 |

Peak memory moves here by up to 7.7% between two runs of one binary, with intervals up to 20.7% from 0, more than with answers of records (2.7% and 3.7%): the peak is a fifth of theirs, and the same few pages are a larger part of it.

#### The profile of `strict-1`, and what was taken first

2027-01-01, 02:56 to 02:59 UTC, load before a run 7 to 9 for the build without `--lto thin`, 8 to 10 with the other: `sample` at 1 ms, 8 processes a build, 100,000 games off the binary's own shuffles, answers of figures (`goldfish_profile_step5_strict-1_{deck}_run1.txt`, with its call graphs in the folder of that name). Shares of the binary, by the build without `--lto thin`, which tells the functions apart:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The search for a payment | 24.5% | 20.0% | 41.8% |
| of it, the library's sorts | 2.5% | 4.4% | 17.9% |
| `Pool.match_pips`, a try, without them or the next two | 16.9% | 11.0% | 16.7% |
| `Search.line_up_pips` and `augment` | 3.3% | 1.6% and less than 1.5% | 5.2% |
| The lines and the assembly's costs | 22.8% | 51.0% | 21.5% |

(The third row is the function's share less what of it is the library's, which is nearly all sorting: 19.1% - 2.2%, 15.2% - 4.2% and 33.5% - 16.8%.)

So the sorts come first, as planned, with 1.03x, 1.05x and 1.22x at most; then what a try does again that an earlier one of the same question has done; then the tries themselves, which Python makes and the port with it although their answer is known. **The change that leaves out counted tries comes last, so that the others do not stand on it should it not be wanted.** Which of several forms of a change was made a label was chosen by counts of instructions of trial builds, the least of three runs each.

**Corrected 2027-01-01:** the forms were not named here, and the outputs of the first counts, 01:55 to 02:13 UTC, were not kept. The source of every form was: each that is not a label is a patch of `strict-1`'s `pool.blood` in `bench/results/goldfish_step5_trials/` now. Built again, each of those gives a sha1 with the same 8 digits as were noted then, or the compiler's refusal, but `payable-split`, which was made later and had no first trial; those digits stand in `trials.py`, and there is no older record of them. The labels were not built again for it: `trials.py` runs their listed binaries. The counts were repeated after the fact, 08:46 to 08:57 UTC (`trials.py`, `goldfish_trials_step5_run1.txt`): 100,000 games, answers of figures, the least of three runs, anvil-chorus / zada-hedron-grinder / broodfire-hatchery. Every form that was built gives `strict-1`'s records on 20,000 games a deck. They are a screen and no measurement: the single runs were not kept, only the least of each three; cycles are in the raw file, at loads that moved.

| For | Form | What it is | Instructions, billion | |
|---|---|---|---|---|
| `insert-1` | `strict-1` | the label before | 24.49 / 49.12 / 62.58 |  |
|  | `insert-a` | the mana and the pips, each put in order by a loop of its own; the creatures still sorted | 23.97 / 47.39 / 52.96 | the creatures too, and one loop for the three, count less |
|  | **`insert-1`** | the creatures too, one function for the three lists, of one type | 23.52 / 46.63 / 51.92 | **taken** |
|  | `insert-b` | and the choices of a single creature not sorted | 23.48 / 46.69 / 51.93 | within 0.2% of `insert-1` on each deck: nothing to be had |
|  | `insert-generic-1` to `-5` | one generic function for lists of any type | - | none was built: the compiler refused all five spellings (below) |
| `passes-1` | `passes-a` | `insert-a`, with the order of the pool's mana made once a question | 23.36 / 46.30 / 50.47 | the next two count less |
|  | `passes-b` | and the mark of the path that tried a mana, and generic in two passes that end | 22.45 / 45.35 / 48.70 | **taken**, on `insert-1`: `passes-1` |
|  | `passes-c` | and the kinds of pips that the cost has listed once a question | 22.38 / 45.19 / 48.19 | 0.3%, 0.4% and 1.0% fewer than `passes-b`, for one more list to keep right |
|  | **`passes-1`** |  | 22.11 / 44.81 / 48.06 | **taken** |
| `tries-1` | `tries-a` | `insert-a`, less the one choice where there is no creature and the second try of the choice that pays | 18.17 / 39.60 / 42.92 | tried before the order of the labels was settled |
|  | `tries-b` | the same two left out of `passes-c` | 17.99 / 39.32 / 41.23 | as above |
|  | `tries-c` | the same two left out of `passes-1` | 17.79 / 39.09 / 41.15 | the next leaves out more and keeps one list less |
|  | `tries-d` | and the other choices of as much combat | 17.83 / 39.10 / 40.67 | **taken**: `tries-1` but for its comments |
|  | **`tries-1`** |  | 17.67 / 38.80 / 40.84 | **taken** |
| `payable-1` | `payable-a` | `passes-b` and `tries-a`'s two, and the first try alone where only whether a cost is payable is asked | 17.88 / 39.22 / 39.53 | tried before the order of the labels was settled |
|  | `payable-b` | the same on `tries-c`, with generic given out once, for the payment that is taken | 17.19 / 38.25 / 37.81 | the next stands on what `tries-1` became |
|  | `payable-c` | the same on `tries-d` | 17.12 / 38.16 / 37.70 | **taken**: `payable-1` but for its comments |
|  | **`payable-1`** |  | 17.14 / 38.18 / 37.82 | **taken** |

- **What the choice rested on can be seen in these counts; the first ones are lost as kept files**, and nothing else was decided by them. Whether a label stays was decided by its pairs.
- **How far two equal forms lie apart in this screen**: `tries-d` and `tries-1` are the same code but for comments, and count 0.9%, 0.8% and 0.4% apart; `payable-c` and `payable-1`, the same pair again, 0.1%, 0.1% and 0.3%. So the screen does not tell differences of that size, and two forms were set aside on such: `insert-b`, within 0.2% of `insert-1`, and `passes-c`, 0.3% to 1.0% under `passes-b`. That either would have gained nothing is not shown.
- *The generic function*: put into its caller it may not call a block twice (`block_expand`, form 1); an element that is only looked at cannot be stored (`convention_mismatch: takes argument 2 by move, but this argument is view`, forms 2 and 4); `Discard` may not be asked of a type that has it (form 3); and `Vec.insert` raises a failure that has to be handled (form 5). No other spelling was tried: two of the three lists became lists of `Ranked`, which the third was.

#### `insert-1`: the lists of a search put in order as they are filled

**Stated before it is measured.** The label's source is `strict-1`'s but for `pool.blood`. Three lists of a search were filled and then sorted by the library's stable sort: the mana that a try may use, the pips to pay, the creatures that could attack. Now each element is put in its place as it comes (`put_in_order`): from the back, past those whose key is greater, so it stands behind its equals. That is what a stable sort of the same elements in the same order gives, so no try sees another list: no answer, no question of the trace and no counted search can change. The choices of several creatures, whose number has no small bound, keep the library's sort: inserting takes the square of a list's length at worst, and the three lists are as long as a turn's mana, a cost's pips and the board's mana creatures. The three now hold one type (`Ranked`), so that one function serves them, and `Creature` is gone; a creature is known by the place of its first mana.

The binary is `35bd7227...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_insert-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, all 48 counters | `goldfish_parity_step5_insert-1_{deck}_run1.json`, `.txt` |
| The same answers as `strict-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_insert-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw | 1,273 passed | `goldfish_acceptance_step5_insert-1_run1.txt` |
| 11 edits of the lines whose order or reach decides, each by itself | each fails at an assertion | `mutations_goldfish_step5_insert-1_run1.txt` |

**Against `strict-1`**, 2027-01-01, 03:25 to 03:59 UTC, the first sample at a load of 24.9: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_strict-1_insert-1_run1.json`, `.txt`. The one run made.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 18 to 36 | 9 to 36 | 9 to 35 |
| **Cycles** | **-2.00%** (-2.53 to -1.35) | **-3.57%** (-3.88 to -2.53) | **-15.07%** (-15.31 to -14.66) |
| control | -0.42% (-1.33 to +0.67) | -0.15% (-1.24 to +0.91) | -0.30% (-0.73 to +0.37) |
| **Verdict, by cycles; by CPU time** | **gain**; gain | **gain**; gain | **gain**; gain |
| Instructions | -4.48% (-4.52 to -4.45) | -5.48% (-5.50 to -5.44) | -17.01% (-17.03 to -16.99) |
| control | +0.02% (-0.02 to +0.06) | +0.01% (-0.03 to +0.04) | 0.00% (-0.03 to +0.03) |
| CPU time | -1.90% (-2.54 to -1.65) | -3.49% (-4.04 to -2.80) | -14.91% (-15.19 to -14.51) |
| control | -0.08% (-1.18 to +0.80) | -0.14% (-1.15 to +1.27) | -0.22% (-0.83 to +0.16) |
| Wall time | -0.23% (-6.71 to +2.22) | -3.37% (-5.63 to -0.05) | -15.70% (-17.09 to -15.04) |
| control | -1.53% (-7.79 to +3.69) | +2.26% (-2.34 to +4.15) | -0.20% (-2.26 to +3.15) |
| Peak memory | +1.03% (-2.53 to +4.99) | -0.73% (-4.08 to +3.05) | +0.81% (-2.00 to +5.11) |
| control | +3.50% (-3.95 to +8.23) | +1.53% (-4.41 to +7.22) | 0.00% (-3.12 to +3.21) |
| Medians, before and now: cycles, billion | 7.94 and 7.77 | 15.02 and 14.60 | 20.89 and 17.58 |
| instructions, billion | 24.48 and 23.38 | 49.12 and 46.43 | 62.19 and 51.62 |
| CPU time, s; peak, MiB | 1.89 and 1.84; 16.6 and 16.6 | 3.58 and 3.45; 16.8 and 16.2 | 4.94 and 4.17; 18.2 and 18.5 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.49 and 78.49; 10.5 and 10.5 |

- **Kept: fewer cycles on each deck, each interval wholly below the control's, by cycles and by CPU time alike**: 2.0%, 3.6% and 15.1%, that is 1.02x, 1.04x and 1.18x. The profile's share of the sorts had allowed 1.03x, 1.05x and 1.22x at most.
- Instructions fall by more than cycles on each deck. Why was not looked into.
- How long the lists are, in Python's games, which are `strict-1`'s too (`list_lengths.py`, `goldfish_list_lengths_step5_run1.txt`, made on 2027-01-01, 08:58 to 09:01 UTC): the mana of a try 4.7, 4.4 and 5.7 on average and 13, 12 and 19 at most (anvil-chorus, zada-hedron-grinder, broodfire-hatchery); the pips it is asked for 0.9, 1.1 and 1.4, at most 3, 7 and 6 (counted also where there is too little mana, and then no list of them is made); the creatures of a search none on the first two decks, and 0.5 and at most 2 on the third. That inserting costs less than the library's sort is shown for lists of these lengths, and for no longer ones.
- **Corrected 2027-01-01:** "Nothing is allocated otherwise within a game" stood here. Over the 9,984 games after a chunk's first, `insert-1` makes 16 allocations more than `strict-1` on zada-hedron-grinder and 8 more on broodfire-hatchery, and as many on anvil-chorus: the same to two decimals a game (`goldfish_allocations_step5_strict-1_{deck}_figures_run1.txt`, `goldfish_allocations_step5_insert-1_{deck}_figures_run1.txt`). Why was not looked into.
- Other programs ran beside it: samples began at loads of up to 36. What that did is in the intervals of both kinds of pairs.

#### `passes-1`: what each try did again, done once

**Stated before it is measured.** The label's source is `insert-1`'s but for `pool.blood`. Three things within one question, each of which an earlier step of the same search had already settled:

1. *The order of the pool's mana* was made for each try, its rank looked up by source each time. Nothing in a search changes the pool, so it is made once a question (`Search.ordered`), and a try takes from it what it may use, in that order: what is left of an ordered list is in order.
2. *The mana that a path has tried* was a list emptied for each pip. Now each mana holds the last pip whose path tried it (`Search.seen`, `augment`), and the list is made once a try.
3. *Generic* asked of each mana twice whether its source is in use, for those that are and then for those that are not. What the second pass meets untaken is of the others, if there is generic left to pay; so it takes what is left, and each pass ends when there is none.

Each try is made as before, in the same order and of the same mana: no answer, no question of the trace and no counted search can change.

The binary is `f5eb5ba4...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_passes-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, all 48 counters | `goldfish_parity_step5_passes-1_{deck}_run1.json`, `.txt` |
| The same answers as `insert-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_passes-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw | 1,273 passed | `goldfish_acceptance_step5_passes-1_run1.txt` |
| 10 edits of the lines whose order or reach decides, each by itself | each fails at an assertion; one more, "a mark for each step of a path", stops the binary | `mutations_goldfish_step5_passes-1_run1.txt`, `_run2.txt` |

**Against `insert-1`**, 2027-01-01, 05:15 to 05:47 UTC, the first sample at a load of 24.9: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_insert-1_passes-1_run1.json`, `.txt`. The one run made.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 18 to 42 | 10 to 33 | 6 to 22 |
| **Cycles** | **-3.41%** (-3.87 to -2.73) | **-2.61%** (-3.57 to -2.06) | **-3.91%** (-4.62 to -3.38) |
| control | +0.06% (-0.69 to +0.86) | -0.04% (-0.52 to +0.33) | -0.07% (-0.68 to +0.72) |
| **Verdict, by cycles; by CPU time** | **gain**; gain | **gain**; gain | **gain**; gain |
| Instructions | -5.88% (-5.93 to -5.81) | -3.87% (-3.92 to -3.85) | -7.63% (-7.67 to -7.59) |
| control | +0.02% (-0.03 to +0.05) | +0.03% (0.00 to +0.06) | -0.01% (-0.04 to +0.04) |
| CPU time | -3.21% (-3.98 to -2.48) | -2.52% (-3.23 to -2.11) | -4.12% (-4.68 to -3.75) |
| control | +0.11% (-0.72 to +0.91) | -0.04% (-0.61 to +0.50) | -0.25% (-0.72 to +0.70) |
| Wall time | -4.14% (-8.60 to +2.48) | -3.68% (-6.49 to -1.64) | -4.49% (-5.49 to -3.99) |
| control | +1.07% (-0.93 to +6.76) | -0.19% (-1.27 to +1.10) | +0.38% (-0.93 to +1.95) |
| Peak memory | +1.68% (-5.41 to +5.04) | -5.01% (-7.01 to +0.37) | +0.65% (-5.78 to +3.46) |
| control | -1.56% (-8.51 to +4.56) | +3.14% (-0.83 to +3.96) | +1.46% (-2.95 to +6.90) |
| Medians, before and now: cycles, billion | 8.36 and 7.99 | 14.62 and 14.42 | 16.19 and 15.68 |
| instructions, billion | 23.45 and 22.08 | 46.52 and 44.71 | 51.53 and 47.60 |
| CPU time, s; peak, MiB | 1.97 and 1.88; 15.0 and 15.0 | 3.48 and 3.45; 15.9 and 15.3 | 3.84 and 3.70; 18.1 and 18.0 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.49 and 78.50; 10.5 and 10.5 |

- **Kept: fewer cycles on each deck, each interval wholly below the control's, by cycles and by CPU time alike**: 3.4%, 2.6% and 3.9%, that is 1.04x, 1.03x and 1.04x.
- The edit that stops the binary marks a mana by the pip that is moved, not by the path: a path then goes round without end.

#### `tries-1`: no try after the answer is known

**Stated before it is measured. This label leaves out counted searches**: it makes fewer of the tries that Python counts as `_match`. The plan allows it where it is said, and then holds the label by parity: every record, every question of a payment with its answer, and each of the 47 other counters stay Python's. The source is the label's before but for `pool.blood` (`Pool.allocate`). Python makes, and the port made with it:

1. a first try with every creature's mana, which says whether the cost can be paid at all. *Where no creature could attack*, the one choice after it is the same mana: the same try. It is not made.
2. a try of each choice of creatures, from the fewest and the least combat. *The first that pays is tried once more*, for the fewest one-shot sources (`fewest_once`); the port has none, so this is the same try. It is not made.
3. *the other choices of as much combat*, for one with fewer one-shot sources. There are none, so none of these can take the first's place. They are not tried.

So the search ends with the first payment that it finds, and that is Python's. What a count of `match` is held to is under "Tries of the search that the port leaves out", below.

The binary is `e798da8d...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_tries-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | every record, every question with its answer and 47 counters equal in every game of the three decks; of tries no more than Python's in any game | `goldfish_parity_step5_tries-1_{deck}_run1.json`, `.txt` |
| The same answers as `passes-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_tries-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw | 1,276 passed | `goldfish_acceptance_step5_tries-1_run1.txt` |
| 8 edits of the lines whose order or reach decides, each by itself | each fails at an assertion | `mutations_goldfish_step5_tries-1_run1.txt` |

**Against `passes-1`**, 2027-01-01, 05:47 to 06:12 UTC, the first sample at a load of 12.0: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_passes-1_tries-1_run1.json`, `.txt`. The one run made.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 9 to 17 | 7 to 15 | 8 to 29 |
| **Cycles** | **-10.87%** (-11.91 to -9.37) | **-8.06%** (-8.45 to -7.03) | **-9.74%** (-10.30 to -9.13) |
| control | -0.19% (-1.24 to +1.18) | -0.49% (-1.55 to +0.50) | -1.17% (-1.73 to -0.68) |
| **Verdict, by cycles; by CPU time** | **gain**; gain | **gain**; gain | **gain**; gain |
| Instructions | -19.52% (-19.56 to -19.48) | -12.89% (-12.90 to -12.85) | -14.56% (-14.60 to -14.52) |
| control | 0.00% (-0.05 to +0.04) | -0.01% (-0.05 to +0.06) | -0.06% (-0.07 to -0.02) |
| CPU time | -11.18% (-12.09 to -8.83) | -8.12% (-8.57 to -7.28) | -9.68% (-10.54 to -8.76) |
| control | -0.30% (-1.18 to +0.90) | -0.64% (-1.77 to +1.27) | -1.09% (-1.67 to -0.47) |
| Wall time | -11.54% (-12.38 to -8.41) | -8.06% (-8.72 to -6.67) | -10.04% (-11.09 to -8.67) |
| control | -0.24% (-2.34 to +1.49) | -0.82% (-2.31 to +1.56) | -1.78% (-2.46 to -0.95) |
| Peak memory | +5.28% (-2.69 to +8.62) | +1.71% (-0.66 to +7.66) | -1.89% (-4.19 to -0.20) |
| control | -3.73% (-15.08 to +8.76) | -4.54% (-6.95 to -0.01) | +1.01% (-1.14 to +5.74) |
| Medians, before and now: cycles, billion | 6.57 and 6.12 | 13.10 and 12.18 | 16.87 and 14.95 |
| instructions, billion | 21.98 and 17.71 | 44.58 and 38.85 | 47.73 and 40.78 |
| CPU time, s; peak, MiB | 1.57 and 1.45; 15.2 and 15.3 | 3.12 and 2.90; 15.7 and 16.0 | 4.03 and 3.58; 19.3 and 19.0 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.50 and 78.50; 10.5 and 10.5 |

- **Kept: fewer cycles on each deck, each interval wholly below the control's, by cycles and by CPU time alike**: 10.9%, 8.1% and 9.7%, that is 1.12x, 1.09x and 1.11x.
- On broodfire-hatchery the control's own interval does not hold zero (-1.73% to -0.68%): both its sides are one binary, and the side called `again` took about 1% fewer cycles than the other whichever of the two ran first. Why is not known; the gain is far outside it.
- On anvil-chorus the medians of the two sides are 7.0% apart, and the median of the pairs' ratios is 10.9%. The ratios are what the rule goes by; both are far outside the control's.
- Tries a game, in the export's 10,000 games (`tries.py`, `goldfish_tries_step5_run1.txt`): 86.8 to 29.1, 119.9 to 40.4 and 137.9 to 71.2, that is 0.335, 0.337 and 0.516 of Python's (**corrected 2027-01-01**: 0.33, 0.34 and 0.52 stood here, two decimals).

#### `payable-1`: whether a cost is payable, by the first try alone

**Stated before it is measured. This label leaves out counted searches too**, of the same kind: fewer `_match`. Python answers `can_cast`, and whether a hold stays payable, by looking for the preferred payment and then asking whether there is one. That there is one, the first try says by itself. So the port now asks it alone there (`Pool.is_payable`); a payment (`Pool.pay`) goes on to the preferred one as before (`Pool.allocate`), from the lists that the first try has made. And a try no longer gives its generic out to the mana: that is done once, for the payment that is taken (`Pool.take`). Every record, every question with its answer, and the 47 other counters stay Python's.

The binary is `ee9535ea...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_payable-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | every record, every question with its answer and 47 counters equal in every game of the three decks; of tries no more than Python's in any game | `goldfish_parity_step5_payable-1_{deck}_run1.json`, `.txt` |
| The same answers as `tries-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_payable-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw | run 1: 1,274 passed and 2 failed, for what a test asked beside the answers (below); run 2, that test's file after it was corrected: 12 passed | `goldfish_acceptance_step5_payable-1_run1.txt`, `_run2.txt` |
| 8 edits of the lines whose order or reach decides, each by itself | each fails at an assertion; one more, "a try that pays keeps the payment before it", stops the binary | `mutations_goldfish_step5_payable-1_run1.txt`, `_run2.txt` |

**Against `tries-1`**, 2027-01-01, 06:12 to 06:35 UTC, the first sample at a load of 12.3: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_tries-1_payable-1_run1.json`, `.txt`. The one run made.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 8 to 22 | 7 to 13 | 7 to 22 |
| **Cycles** | **-2.25%** (-3.06 to -0.84) | **-1.69%** (-2.01 to -0.63) | **-5.63%** (-6.51 to -4.57) |
| control | -0.77% (-1.86 to +0.48) | +0.26% (-0.54 to +0.73) | -0.33% (-0.73 to +0.21) |
| **Verdict, by cycles; by CPU time** | **within the noise**; within the noise | **gain**; within the noise | **gain**; gain |
| Instructions | -3.16% (-3.20 to -3.12) | -1.75% (-1.79 to -1.73) | -7.26% (-7.31 to -7.23) |
| control | -0.03% (-0.07 to +0.01) | 0.00% (-0.04 to +0.03) | -0.03% (-0.05 to 0.00) |
| CPU time | -1.56% (-3.28 to -0.23) | -1.50% (-2.04 to -0.34) | -5.45% (-6.54 to -4.85) |
| control | -0.48% (-1.94 to +0.88) | +0.03% (-0.58 to +0.60) | -0.11% (-0.82 to +0.21) |
| Wall time | -1.70% (-3.29 to -0.19) | -1.53% (-2.04 to +0.19) | -5.62% (-6.77 to -4.34) |
| control | -0.85% (-2.65 to +2.39) | +0.38% (-1.31 to +0.78) | -0.15% (-1.29 to +0.49) |
| Peak memory | +2.03% (-5.76 to +12.98) | +5.48% (-0.37 to +9.91) | +0.43% (-1.52 to +2.61) |
| control | -3.72% (-8.97 to +1.18) | -1.58% (-4.81 to +4.33) | -0.75% (-5.32 to +1.46) |
| Medians, before and now: cycles, billion | 6.13 and 5.98 | 12.22 and 11.98 | 14.54 and 13.63 |
| instructions, billion | 17.72 and 17.16 | 38.84 and 38.15 | 40.72 and 37.74 |
| CPU time, s; peak, MiB | 1.46 and 1.43; 15.5 and 16.2 | 2.90 and 2.85; 15.1 and 16.0 | 3.48 and 3.23; 18.9 and 18.4 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.50 and 78.50; 10.5 and 10.5 |

- **Kept: a gain on zada-hedron-grinder and broodfire-hatchery, a loss on none**: 1.7% and 5.6% fewer cycles, that is 1.02x and 1.06x. On anvil-chorus it is within the noise: 2.3% fewer, and the interval overlaps the control's. By CPU time alone only broodfire-hatchery gains.
- On zada-hedron-grinder the gain is small and the change's interval ends 0.09 points below where the control's begins.
- **In run 1 the control failed too.** The test that compares two labels' answers asked for fewer tries in all than `tries-1` makes, and on anvil-chorus and zada-hedron-grinder there are none more to leave out: both labels make 4,822 tries on anvil-chorus and 6,614 on zada-hedron-grinder in the games that it looks at (**corrected 2027-01-01**: only the first number stood here, for both decks). It now asks for no more in any game. None of the edits of run 1 failed at that test; the control, again in run 2, passes.
- "A try that pays keeps the payment before it" stops the binary, which then has no payment to take from: an index out of range. Run 2's edit keeps the first try's payment in its place.
- Tries a game, in the export's 10,000 games: 29.1, 40.4 and 53.5, from 29.1, 40.4 and 71.2. Only broodfire-hatchery's creatures make mana, so only there is there a second try to leave out.

### Tries of the search that the port leaves out

From `tries-1` on. Python counts a try of its search as `_match`, and the port counted each as the trace's `match`; so this is the first counter of the 48 that the port no longer repeats. It is another thing than the small look-ups above, which nothing counts.

**Decided by the owner on 2027-01-01, decision 13**: the search may make fewer of the tries that Python counts where the answer cannot change, in `tries-1` and `payable-1`, and this ledger says which part of the gain is such a change, which the Python exporter could make too (below). The records, the questions of a payment with their answers and the 47 other counters stay exact.

| Left out | Why its answer is known | Since |
|---|---|---|
| The one choice of creatures where there is no creature to choose | the first try allowed the same mana | `tries-1` |
| The try of the choice that pays, made again for the fewest one-shot sources (`fewest_once`) | the port has no one-shot source (the adapter refuses them), so it is the same try | `tries-1` |
| The other choices of as much combat, after one that pays | none can have fewer one-shot sources than none | `tries-1` |
| Every try after the first, where only whether a cost is payable is asked (`can_cast`) | the first has every creature's mana: it pays if any does | `payable-1` |

Tries a game, in the export's 10,000 games of each deck (`goldfish_tries_step5_run1.txt`):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Python; the port up to `passes-1` | 86.8 | 119.9 | 137.9 |
| `tries-1` | 29.1, 0.335 of Python's | 40.4, 0.337 | 71.2, 0.516 |
| `payable-1` | 29.1, 0.335 of Python's | 40.4, 0.337 | 53.5, 0.388 |

**The group's gain split by label, and which of it is less work than Python does.** In fewer cycles of the binary, by the medians of the paired runs, anvil-chorus / zada-hedron-grinder / broodfire-hatchery:

| Label | What changed | Less work than Python? | Gain |
|---|---|---|---|
| `insert-1` | every try of Python's is made, on the same lists in the same order; only how a list is put in order changed | no: the same work done faster | 1.02x / 1.04x / 1.18x |
| `passes-1` | every try of Python's is made; what Python does again in each (the order of the mana) is done once for all the tries of a question | in part: no try is left out, but a repetition inside them is, which no counter sees and which Python could leave out too. How much of the label's gain that is was not separated | 1.04x / 1.03x / 1.04x |
| `tries-1` | two thirds of Python's tries are not made on the first two decks, half on the third: their answer is known | **yes, all of its gain** | 1.12x / 1.09x / 1.11x |
| `payable-1` | where only whether a cost is payable is asked, the search ends with its first try, and no payment is made up | **yes, in both its parts**: on broodfire-hatchery a quarter of the tries left is not made; on the other two no try less, but the payment that nobody takes. And generic is given out once, for the payment that is taken, where Python does it in each try that pays | within the noise / 1.02x / 1.06x |

- *Seen in `payable-1`'s two parts* (`goldfish_trials_step5_run2.txt`, counts of instructions, a screen): with generic given out once, but the preferred payment looked for at every question (`payable-split`), 0.5% and 0.2% more than `tries-1` on the first two decks and 1.6% fewer on broodfire-hatchery; with the first try alone where that is enough, 3.8%, 2.1% and 6.1% fewer again. So on broodfire-hatchery about a fifth of the label's fall in instructions, 1.6 of 7.6 points, is the generic given out once. Cycles of the two parts were not measured in pairs.
- **By label, multiplied** (arithmetic on the medians of four paired runs, not a measurement): the two labels that make every try, `insert-1` and `passes-1`, 1.06x, 1.06x and 1.23x; the two that leave tries out, `tries-1` and `payable-1`, 1.15x, 1.11x and 1.17x; the four 1.21x, 1.18x and 1.44x. anvil-chorus's 1.15x has `payable-1`'s 2.3% in it, which is within the noise there; `tries-1` alone is 1.12x.
- **Leaving work out is no merit of the language: the part that Python could have too lies between two bounds**, by the same arithmetic:

  | | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
  |---|---|---|---|
  | At the least, the two labels that leave tries out | 1.15x | 1.11x | 1.17x |
  | At the most, all of `passes-1` as well | 1.19x | 1.14x | 1.22x |
  | CPU time over the pinned exporter, as measured (own shuffles, one core, quiet rounds; below) | 125x | 107x | 94x |
  | the same without the first of these parts | about 113x | about 98x | about 82x |
  | without the second | about 110x | about 96x | about 79x |
  | over the patched exporter: as measured; without the first; without the second | 79x; 71x; 69x | 75x; 69x; 68x | 68x; 59x; 57x |

  The multiples without a part are no runs: the binary's 75.0%, 80.0% and 82.9% of the CPU time end to end, taken 1.15x, 1.11x and 1.17x, or 1.19x, 1.14x and 1.22x, as long. That the Python exporter would gain as much by ending its search at the same places, or by making the order of the mana once, is inferred; it was not tried.

- **What is still held**: the records, each question of a payment with its answer, and the 47 other counters, `payments` (how often the search is begun) among them, equal to Python's wherever they were.
- **What a count of tries is held to**, a game: (a) any number from 1 to Python's, and 0 only where Python makes 0, wherever a traced game is compared with Python's (`goldfish_run.as_counted_by`): the export's 10,000 games and 100,000 further ones of each deck (`goldfish_parity.py`), and the tests' games; (b) no more than the label's before, in `test_each_trace_each_deal_and_an_answer_that_is_named` alone (`test_goldfish_same_answers.py`), four chunks of 40 games, 160 a deck for each of three kinds of deal: the comparison of 100,000 games there has the trace off and sees no count; and (c) in 120 games a label, 40 a deck, exactly the number worked out off Python's own tries, by what mana each was allowed and whether it paid, less those of the table (`test_how_many_tries_a_search_makes`).
- **What that leaves open**: the bound (a) takes any count from one try up to Python's. A label that makes a wrong number of tries, too many of those it says it leaves out or too few, passes the parity of 110,000 games and the tests of the binary as long as the answers are right and the count is not above Python's, nor in the 160 games of (b) above the label's before. The number itself is held by the exact test alone, in its 120 games and by each game's total: two errors that cancel within a game pass there too. An answer that is wrong for it cannot pass: the records and the questions are held everywhere.
- Each bound was edited by itself (`mutate_end.py`, `mutations_goldfish_step5_end_run1.txt`, `_run2.txt`). No upper bound, one try more than Python's, no lower bound, and one try refused each fail at an assertion. Two edits change nothing that can be seen, and pass: with `<` in place of `<=` a count equal to Python's is not put in the place of Python's, which is the same number; with a lower bound of 1 also where Python makes no try, the one case that changes is a game with no try on either side, whose 0 is then not put in the place of a 0. Of the line that says it in `goldfish_parity.py`'s report, never said and said of every label fail too; said beside the pinned exporter passed in run 1, and fails since the test of that exporter looks at the line's end.

#### End to end against Python: the method, settled before the run

Stated at 06:39 UTC. `goldfish_compare.py --label payable-1 --answers figures`, the three decks, 10 rounds a deck after a warm-up, 10,000 games in the export's 16 chunks, the pinned and the patched exporter, own shuffles and Python's games, one core and 16 processes. A deck starts at a one-minute load under 18; after 30 minutes of waiting for that, at one under 25, and it is said. Medians of the rounds' own ratios; the quiet rounds, in which every sample began at a load under 18, by themselves. One run, whatever it says.

**The run**, 06:39 to 07:28 UTC; each deck began at a load under 18, after a wait of 0, 60 and 15 s. Raw: `goldfish_compare_step5_payable-1_{deck}_run1.json`, `.txt`; every row with its least and most in `goldfish_compared_step5_payable-1_run1.txt`. The first figure is over the pinned exporter and the second over the patched one; with a minus sign Blood takes that many times more.

| One core, one process of Blood, an answer of figures | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample; quiet rounds | 11 to 32; 6 | 6 to 32; 8 | 5 to 15; 10 |
| **Own shuffles, CPU time, the 10 rounds** | **125x and 81x** | **108x and 76x** | **94x and 68x** |
| quiet rounds | 125x and 79x | 107x and 75x | the same |
| Seconds: pinned, patched, Blood | 23.3, 15.3, 0.198 | 41.9, 31.5, 0.395 | 35.2, 25.3, 0.374 |
| Own shuffles, wall time, the 10 rounds; quiet | 127x and 82x; 127x and 79x | 103x and 75x; 103x and 72x | 95x and 67x; the same |
| Python's games, CPU time | 15.6x and 10.3x | 20.6x and 15.1x | 21.4x and 15.6x |
| Own shuffles, peak, added, an upper bound | 1.00x and -1.01x | -1.03x and -1.03x | -1.05x and -1.03x |
| Python's share of Blood's CPU time, own shuffles | 26% | 21% | 17% |

| 16 processes, an answer of figures | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample; quiet rounds | 14 to 31; 1 | 12 to 22; 3 | 11 to 24; 5 |
| **Own shuffles, wall time, the 10 rounds** | **8.4x and 5.0x** | **5.9x and 4.2x** | **6.4x and 4.7x** |
| quiet rounds | 6.7x and 4.9x, of 1 | 6.0x and 4.2x, of 3 | 6.3x and 4.9x, of 5 |
| Own shuffles, CPU time | 46x and 31x | 49x and 36x | 50x and 38x |
| Python's games, wall time | 1.9x and 1.2x | 1.7x and 1.3x | 2.0x and 1.5x |
| Own shuffles, peak, added, the process that asks with the 16, an upper bound for each side | 6.1x and 6.3x | 6.1x and 6.0x | 6.1x and 6.0x |
| the 16 alone, added, MiB: pinned to Blood | 686.1 to 54.6, 12.6x | 696.2 to 58.1, 11.9x | 711.3 to 58.3, 12.0x |

- **Beside `figures-1`** (quiet rounds, above: 99x and 68x, 101x and 68x, 76x and 54x of CPU time on one core) every multiple is higher. The two were not timed side by side, and Python's own seconds moved between the days, so what the group gave is not to be read from the two tables.
- **What the group gave, by arithmetic from the four paired runs**: the medians multiplied, 1.21x, 1.18x and 1.44x fewer cycles of the binary (anvil-chorus, zada-hedron-grinder, broodfire-hatchery), 1.43x, 1.29x and 1.65x fewer instructions. With the binary's share of `figures-1`'s CPU time end to end, 76%, 80% and 85%, that is about 1.15x, 1.14x and 1.35x less end to end on one core. No run compared `figures-1` with `payable-1` directly.
- **With 16 processes the wall time is about what it was with `figures-1`** (quiet rounds: 7.4x and 4.8x, 6.0x and 4.3x, none for broodfire-hatchery): 58% to 68% of Blood's CPU time there is Python's, which this group did not touch.

#### The profile at the end, and the candidates ranked again

`payable-1`, as `strict-1` was profiled above, twice: 06:35 to 06:39 UTC at a load before a run of 13 to 24 for the build without `--lto thin`, 12 to 25 with the other (`goldfish_profile_step5_payable-1_{deck}_run1`, `.txt`), and 08:26 to 08:29 UTC at 7 to 13, and 7 to 18 (`_run2`), because in run 1 the making of the figures, which no label touched, had 7.9% of anvil-chorus's binary where `strict-1` had 3.1%. In run 2 it has 4.3%. Shares of the binary, by the build without `--lto thin`, run 1 and run 2, each sample under the innermost of the port's functions. **The table is of `goldfish_groups_step5_payable-1_run1.txt` and `_run2.txt`, the same call graphs read again on 2027-01-01, 08:43 UTC**: the `.txt` of the two profiles file `Pool.is_payable`, `Pool.take` and `put_in_order`, which the search had gained since the groups were written, under the board read for mana, and there the search has 6.3%, 4.7% and 11.5% and the board 21.7%, 11.5% and 18.0% (run 1). `groups.py` now files each function of `Pool` by its name and stops at one that it does not know (seen with `is_payable` taken out of it: `goldfish_groups_step5_unfiled_run1.txt`); a new function of another type that has a pattern of its own, such as `Game`, is still taken by that pattern. `shares.py` names the search by its two ways in and by a try: a try that is its caller's last call stands in no caller, and without its own name fell to "the rest of a game".

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The lines and the assembly's costs | 24.2%, 26.4% | 56.3%, 59.7% | 32.2%, 29.8% |
| of it, `assembly_costs` alone | 21.2%, 22.8% | 27.1%, 28.6% | 22.2%, 20.3% |
| The board read for mana | 18.4%, 17.3% | 9.0%, 8.1% | 12.8%, 13.9% |
| Casts | 18.5%, 19.2% | 11.4%, 10.7% | 8.3%, 8.2% |
| **The search for a payment** | **9.4%, 9.7%** | **7.4%, 7.5%** | **17.1%, 15.3%** |
| of it, `Pool.match_pips`, a try, with what the library does in it | 4.6%, 4.9% | 3.0%, 3.4% | 7.3%, 6.6% |
| of it, `Pool.is_payable`, the pool listed in order, and what stands round a try | 3.4%, 3.2% | 2.5%, 3.0% | 5.3%, 4.3% |
| Combat | 4.4%, 4.8% | 2.6%, 2.1% | 7.3%, 7.0% |
| The figures made and written | 7.9%, 4.3% | 3.5%, 1.9% | 2.2%, 4.5% |

The search had 24.5%, 20.0% and 41.8% in `strict-1`, before the three functions were there: the corrected reading of that profile gives the same three figures (`goldfish_groups_step5_strict-1_run1.txt`), so these are of the same work as the search's row here, and the 6.3%, 4.7% and 11.5% of the profiles' own `.txt` are not. Python's part end to end on one core, 07:28 to 07:29 UTC, load 16 to 22 (`goldfish_figures_parts_step5_payable-1_run1.txt`, `.json`): the binary has 75.0%, 80.0% and 82.9% of the CPU time, Python 25.0%, 20.0% and 17.1%.

**Ranked by the most each could give end to end on one core with an answer of figures**, as if all of it went (the two multiplied; anvil-chorus, zada-hedron-grinder, broodfire-hatchery; the lower and the higher of the two profiles):

1. The lines and the assembly's costs: 1.22x to 1.25x, 1.82x to 1.91x, 1.33x to 1.36x; `assembly_costs` alone 1.19x to 1.21x, 1.28x to 1.30x, 1.20x to 1.23x.
2. All of Python's part: 1.33x, 1.25x, 1.21x; in it the second check of the request 1.06x, 1.05x, 1.04x and the tables 1.05x, 1.06x, 1.04x.
3. The board read for mana: 1.15x to 1.16x, 1.07x to 1.08x, 1.12x to 1.13x.
4. Casts: 1.16x to 1.17x, 1.09x to 1.10x, 1.07x.
5. What is left of the search for a payment: 1.08x, 1.06x, 1.15x to 1.17x. **On broodfire-hatchery it outranks the board and the casts**: there only the lines and Python's part could give more. On the other two it is behind both. The group ends because four candidates were its limit, not because nothing is left in it.
6. Combat: 1.03x to 1.04x, 1.02x, 1.06x. The making of the figures: 1.03x to 1.06x, 1.02x to 1.03x, 1.02x to 1.04x.

#### The tests at the end, and what they found

- **The suite**, 07:29 to 08:26 UTC, 320 games a deck, every label, with coverage (`goldfish_tests_step5_payable-1_run1.txt`): 10,045 passed, **2 failed**. Both are mended, and pass with the whole of the second's file (`_run2.txt`, 26 passed).
- **The whole suite after that, every test file, the mana engine's among them**, on the state that is handed over but for this text and for blanks at line ends of raw files, 320 games a deck, every label, with coverage: 09:24 to 10:19 UTC, load 7 before and 14 after: **11,922 passed**, none failed, in 3,300 s (`goldfish_tests_step5_payable-1_run3.txt`).
- **Once more, the same tests in the same way**, while the documents were brought up to date and with no other file changed: 10:28 to 11:22 UTC, load 9 before and 6 after: **11,922 passed**, none failed, in 3,193 s (`goldfish_tests_step5_payable-1_run4.txt`).
- **The first was a check that these labels had not been held to**: `test_every_early_exit_has_a_verdict` reads the source, not a binary, so the runs above, which name a label, left it out. From `insert-1` on `pool.blood` had loops and exits that `exits.py` had no verdict for. They have one now, written by hand in each label's own change: 226, 228, 227 and 227 places for the four labels and 162, 161, 161 and 161 loops (`goldfish_exits_step5_payable-1_run1.txt`). Two places of `tries-1` and `payable-1` are a new kind, `tries`: Python goes on from there with tries that the trace counts. No exit was found that the ledger did not name. **What this check cannot see**: it finds places by the words of the source (the loops, `return`, `break`, `continue`, `.any(`, `&&`, `||`), so a stop that is only a function's last expression has no place in it. `payable-1`'s own skip is one: `Pool.is_payable` ends with the first try, where Python tries on. It is held by the table of "Tries of the search that the port leaves out" and by the tests of the count, not by `exits.py`.
- **The second asked too much of the order of the tests**: that a process of 256 MiB is the largest that pytest has started. By then another test's had 289 MiB. The measurement and the kernel's own figure are now taken in a Python of the test's own, whose children are that run's alone, so no other test's child can be the largest, and it holds 256 MiB again. It fails on a peak in KiB, on one 1,024 times too large and on one at 1,000 bytes a KiB, each edited by itself, and passes after another process of the same pytest held 700 MiB (`mutations_goldfish_step5_end_run2.txt`).
- **Lines covered**: 100% of each file of `adapter/` and `bench/` that this group touches, but `goldfish_trace.py` and `goldfish_parity.py`, 97% each, in all three runs of the suite. In run 1, 21 data files of processes, 19 in run 3 and 21 in run 4 could not be read, corrupt or empty; what those ran is not counted.

**The commits and the rebuilds from them, 2027-01-01.**

| Run | Result | Time | Load (1 min) | Raw |
|---|---|---|---|---|
| Rebuilds from the commits, 10:27 to 10:28 UTC: `goldfish/` of `6bb0c4b2`, `b34d8916`, `6f68b42a` and `6103e827`, each unpacked by `git archive` into an empty folder and built with `--lto thin` into a file named `goldfish` | the sha1s of `strict-1`, `insert-1`, `passes-1` and `tries-1` as listed and measured, each in full | | 14 at 10:27 | not kept |
| `test_goldfish_blood.py`, `test_goldfish_same_answers.py`, `test_goldfish_bench.py`, `test_goldfish_pairs.py`, `test_compare_stages.py`, `test_stages.py`, `test_goldfish_figures_blood.py` and `test_goldfish_wire.py` at 320 games, every label, on the source and tests as committed (the documents' last wording was edited after it began), 11:34 to 11:54 UTC | 9,182 passed, none failed | 1,197.31 s | 4 before, 14 after | not kept |
| Rebuild from the commit, 11:54 UTC: `goldfish/` of `eacd794c`, in the same way | sha1 `ee9535ea83bc6379a93f12ac36675e0c20af2f6b`, `payable-1`'s as measured; the five entries' commits are then written in | | 14 at 11:54 | not kept |

### Change C, second group: the lines and the assembly's costs

2027-01-01, on commit `4b086b2b`. The largest item of the ranking above. One label a change, each built on the last one kept, the first on `payable-1`. It ends after at most four candidates, or where the next item could give under 2% end to end by arithmetic.

**The method, settled before the first paired run**, is the first group's: `goldfish_pairs.py --answer figures`, 100,000 games a sample off the binary's own shuffles, one thread, **40 change pairs and 40 control pairs a deck**, the median of the pairs' ratios and its 95% interval, the verdict by cycles (kept with a gain on at least one deck, its interval wholly below the control's, and a loss on none), the first sample at a one-minute load under 25, one run whatever it says. Instructions, CPU time, peak memory and allocations are told beside it.

**What is added to it: each label says before it is timed which kind it is.** Either *the same work done faster*, or *less work than Python does*. None of them changes a counter: the 47 that are held to Python's stay equal, and the tries are `payable-1`'s. So each label's answers, its traces too, are compared with the label before byte for byte, the count of tries in them included (`test_each_trace_each_deal_and_an_answer_that_is_named`, which allows fewer tries to `tries-1` and `payable-1` alone). That is 160 games a deck and kind of deal, where the tries must be equal, neither more nor fewer; on 110,000 games a deck they are held to no more than Python's. The counts over the export's 10,000 games are `payable-1`'s (`goldfish_tries_step5_run1.txt`); none of these four labels' is on record.

**How much there is to do for the lines, a game**, off Python's own games, the export's 10,000 of each deck (`line_work.py`, `goldfish_line_work_step5_run1.txt`):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| the combo lines priced | 0.0 | 33.0 | 35.0 |
| an assembly line priced | 29.7 | 65.0 | 68.7 |
| slots asked whether they are open | 89.0 | 228.0 | 137.3 |
| pieces looked for in the zones | 0.0 | 734.0 | 41.0 |
| ways tried to have what lacks | 0.0 | 93.2 | 0.0 |
| an assembly line with an open slot | 29.7 | 64.8 | 68.1 |
| and with a tutor for one in the hand | 0.0 | 11.9 | 0.0 |
| cards in the library, each time; in the hand; out | 86.1 / 4.0 / 9.4 | 84.2 / 5.4 / 8.6 | 82.5 / 5.4 / 10.9 |
| an assembly line priced as once before in the chunk | 10.5 | 24.3 | 28.6 |
| the combo lines so | 0.0 | 12.3 | 14.6 |

- On anvil-chorus and broodfire-hatchery no tutor can fill an assembly line's slot, so at each pricing with an open slot, which is nearly every one, a set of the library was made and nothing asked of it.
- The last two rows are pricings that Python makes again for the same zones. They are counted searches: what leaving them out would give is under "What was not built" below.

**The forms that were tried**, each with its patch, its sha1 in full and every sample (`line_trial.py`, `goldfish_step5_trials/lines-*.patch`, `goldfish_line_trial_step5_lines-*_run*.txt`): instructions of 100,000 games, billion, the least of three runs, anvil-chorus / zada-hedron-grinder / broodfire-hatchery. Each was built on the one before it and gives `payable-1`'s records and figures.

| Form | What it adds | Instructions | |
|---|---|---|---|
| `payable-1`, beside `lines-a` | | 17.17 / 38.16 / 37.74 | |
| `lines-a` | the library is asked for an open slot only once its tutor is in the hand | 15.03 / 33.78 / 33.13 | `fetches-1` |
| `lines-b` | the zones read once for the lines priced together | 15.06 / 32.74 / 31.87 | `zones-1` |
| `lines-c` | which cards the library holds kept as they leave it | 15.07 / 29.58 / 31.67 | `library-1` |
| `lines-d` | the members of an assembly slot as a set | 15.13 / 29.47 / 31.44 | with the next one `sets-1`: by itself 0.4% more on anvil-chorus and 0.4% less on zada-hedron-grinder, within what two builds of the same code differed by there (0.1% and 0.9%, 0.1% and 0.8%: `goldfish_trials_step5_run1.txt`), and 0.7% less on broodfire-hatchery, where two such pairs were 0.3% and 0.4% apart |
| `lines-e` | the same of a combo line's pieces; a piece passed over where no card that brings it is in the hand | 15.12 / 25.58 / 31.24 | an earlier state of `sets-1` |
| `lines-f` | `sets-1` without its passing over, of pieces and of slots | 15.08 / 26.65 / 31.23 | not taken; it tells the two kinds in `sets-1` apart |
| `lines-g` | `lines-e`, and a slot passed over too | 15.03 / 25.31 / 31.00 | `sets-1` as listed |

`lines-d`'s first run was stopped from outside before its third deck; its figures here are of the second, whole one. Cycles are in the files and are no measure: other programs ran beside them.

**The patches of `lines-c` to `lines-g` were first written without `library.blood`**, the file that they add: `diff` was not asked for new files, and only named it. So none of the five could be built again from its patch. They are written again from the sources that were measured, and the ones before are kept beside them (`lines-{c,d,e,f,g}_superseded.patch`), since it is their sha1 that the results name. `line_trial.py again NAME ...` puts a kept patch on its commit, builds it and holds the binary's sha1 against the one measured: all seven give theirs (`goldfish_line_trial_step5_again_run1.txt`). A new form is now built from its patch and not from its folder, so that it cannot be measured without one that makes it.

**Lost: the figures of three variants**, which were only counted by a script outside the repository, and of which no output was kept: the library's copies counted anew at each deal, in place of the deck's counts copied; a loop over a set's words written out; and one more set, of the hand and the battlefield together. What they gave cannot be told any more; none was built on.

#### `fetches-1`: the library asked for a slot only once its tutor is in the hand

**Stated before it is measured. This label does less work than Python**, in something that nothing counts. To fill the open slots of an assembly line Python makes a set of the whole library, at each pricing with an open slot (exporter 7691), and then asks for each fetch whether its tutor is in the hand and its card in that set (7697). The port made the same set with it. Now no set is made: where the tutor is in the hand, and only there, the library is gone through for the card. Every slot is still asked whether it is open, in the same order, and every way is still tried; no answer, no question of a payment and no counter can change. It is one loop of `assembly_costs` in `lines.blood`, and `set_of` is gone. It rests on decisions 5 and 8 (a pass that keeps a container, a look-up that nothing counts), and the Python exporter could leave the set out as well.

The comment of `payments` in `trace.blood` names `Pool.is_payable` now, which counts it since `payable-1`; no code changed there.

The binary is `0ab5f4da...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_fetches-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, the 47 counters; the tries 1 to Python's | `goldfish_parity_step5_fetches-1_{deck}_run1.json`, `.txt` |
| The same answers as `payable-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_fetches-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw; each trace, both kinds of deal and the audit, byte for byte as `payable-1`'s, the tries included | 1,288 passed | `goldfish_acceptance_step5_fetches-1_run1.txt` |
| 6 edits of the lines whose order or reach decides, each by itself | each fails at an assertion | `mutations_goldfish_step5_fetches-1_run1.txt` |

**Against `payable-1`**, 2027-01-01, 15:26 to 15:48 UTC, the first sample at a load of 12.8: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_payable-1_fetches-1_run1.json`, `.txt`.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 7 to 13 | 7 to 23 | 10 to 17 |
| **Cycles** | **-25.82%** (-26.11 to -25.52) | **-25.43%** (-26.64 to -24.65) | **-22.35%** (-22.82 to -21.77) |
| control | +0.28% (-0.22 to +0.53) | +0.86% (+0.14 to +1.45) | -0.09% (-1.34 to +0.64) |
| **Verdict, by cycles; by CPU time** | **gain**; gain | **gain**; gain | **gain**; gain |
| Instructions | -12.38% (-12.42 to -12.36) | -11.49% (-11.51 to -11.46) | -12.39% (-12.41 to -12.37) |
| control | -0.01% (-0.02 to +0.02) | +0.01% (-0.02 to +0.04) | -0.04% (-0.09 to +0.04) |
| CPU time | -25.74% (-26.22 to -25.34) | -25.26% (-26.45 to -24.52) | -22.24% (-22.86 to -21.77) |
| control | +0.40% (-0.32 to +0.68) | +0.84% (-0.24 to +1.91) | -0.11% (-1.37 to +0.48) |
| Wall time | -25.68% (-26.23 to -25.38) | -25.23% (-26.76 to -23.62) | -21.99% (-22.98 to -20.96) |
| control | +0.47% (-0.42 to +1.22) | +1.07% (+0.09 to +2.25) | -0.51% (-1.72 to +0.82) |
| Peak memory | -3.65% (-4.98 to +0.29) | -0.02% (-3.05 to +5.47) | +2.20% (-4.10 to +5.19) |
| control | +0.06% (-4.27 to +6.47) | +1.09% (-2.75 to +3.89) | +0.70% (-3.83 to +6.64) |
| Medians, before and now: cycles, billion | 5.70 and 4.22 | 12.45 and 9.24 | 14.44 and 11.27 |
| instructions, billion | 17.15 and 15.03 | 38.18 and 33.80 | 37.84 and 33.14 |
| CPU time, s; peak, MiB | 1.36 and 1.01; 14.7 and 13.8 | 2.97 and 2.21; 15.5 and 15.9 | 3.44 and 2.68; 18.3 and 19.0 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.50 and 78.50; 10.5 and 10.5 |

- **Kept: fewer cycles on each deck, each interval wholly below the control's**: 25.8%, 25.4% and 22.3%, that is 1.35x, 1.34x and 1.29x.
- **Cycles fall about twice as much as instructions do, because the loop that is gone ran slowly.** The estimated net saving for each insertion no longer made, from Python's rounded counts of those pricings and of the cards (`line_work.py`, to one decimal; `left_out.py`, `goldfish_left_out_step5_sets-1_run1.txt`): about 5.8, 5.9 and 5.7 cycles and 8.3, 8.0 and 8.4 instructions. It is the difference of the two medians, so the work put in its place is taken off it. The binary went from 3.01 to 3.56, 3.07 to 3.66 and 2.62 to 2.94 instructions a cycle, and the work removed ran at about 1.4, 1.4 and 1.5. On zada-hedron-grinder the library is still gone through at 11.9 of the 64.8 pricings a game, up to the card that is looked for, so its two figures are a little low. *A hypothesis*: each insertion reads, changes and writes one of the set's four words, often the one that the card before it wrote, so that each waits for the last. No counter of the cache or of branches was read that could confirm it.
- It is the largest gain of a label in step 5's changes C, and all of it is work that Python does and could leave out as well: see "What of the gain is less work than Python's".
- The run was begun once before and stopped, because a test had been started beside it; when and for how long was written nowhere that is kept. No sample of it was saved: the benchmark wrote a deck's samples once the deck was whole, so what it had measured by then is lost, and how many samples that were is not known. Since then a deck that is stopped by SIGTERM or Ctrl-C, or by an error, prints the samples it had (`in_pairs` in `compare_stages.py`, which `goldfish_pairs.py`, `compare_layouts.py:201` and `goldfish_answers.py:66` and `:83` go through as well). *Its limits*: no other signal is heard, and Ctrl-C is ignored by a run that a shell started in the background; a deck that is stopped after its last sample, while its figures are made or before it is written, still loses them; and, as before, a run stopped between two decks leaves a file with the decks it had and an `ended`, in which nothing says that more were asked for (`compare.bench_decks`). `can_see.py:29` refuses such a file.

#### `zones-1`: the zones read once for the lines that are priced together

**Stated before it is measured. This label does less work than Python**, in something that nothing counts. Python reads the hand and the battlefield into sets anew for each assembly line and for the combo lines (exporter 7523, 7524, 7686, 7691), though nothing moves between them: in `gate_costs` all lines are priced one after another, and at the end of a turn only the pool is asked between them. The port did the same (`Zones.of` in `Game.price_combos` and `Game.price_assembly`). Now `Game.find_holds` and `Game.play_turn` read them once and hand them on. Each line is still priced, in the same order; no answer, question or counter can change. It rests on decisions 5 and 8, and Python could do the same.

On anvil-chorus, with one assembly line and no combo, nothing is expected: its zones were read once before too.

The binary is `a7077519...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_zones-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, the 47 counters; the tries 1 to Python's | `goldfish_parity_step5_zones-1_{deck}_run1.json`, `.txt` |
| The same answers as `fetches-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_zones-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw; each trace, both kinds of deal and the audit, byte for byte as `fetches-1`'s, the tries included | 1,288 passed | `goldfish_acceptance_step5_zones-1_run1.txt` |
| 7 edits, the same | each fails at an assertion | `mutations_goldfish_step5_zones-1_run1.txt` |

**Against `fetches-1`**, 2027-01-01, 15:48 to 16:04 UTC, the first sample at a load of 10.4: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_fetches-1_zones-1_run1.json`, `.txt`.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 6 to 10 | 6 to 10 | 7 to 11 |
| **Cycles** | **-0.09%** (-1.10 to +0.74) | **-8.00%** (-9.07 to -7.34) | **-5.71%** (-6.55 to -4.42) |
| control | -0.16% (-0.58 to +0.22) | -0.52% (-1.13 to +0.80) | -0.03% (-0.54 to +1.01) |
| **Verdict, by cycles; by CPU time** | **within the noise**; within the noise | **gain**; gain | **gain**; gain |
| Instructions | +0.06% (+0.02 to +0.08) | -3.28% (-3.31 to -3.25) | -3.91% (-3.94 to -3.86) |
| control | -0.01% (-0.03 to +0.02) | -0.02% (-0.05 to +0.01) | 0.00% (-0.04 to +0.03) |
| CPU time | -0.45% (-1.17 to +0.95) | -8.06% (-8.73 to -7.04) | -5.55% (-6.73 to -4.25) |
| control | -0.27% (-0.91 to +0.52) | -0.68% (-1.49 to +0.84) | -0.10% (-0.53 to +1.19) |
| Wall time | -0.20% (-1.58 to +1.34) | -7.97% (-9.41 to -6.71) | -5.45% (-6.73 to -3.79) |
| control | -0.30% (-1.24 to +0.73) | -0.85% (-1.91 to +1.13) | -0.03% (-1.01 to +1.84) |
| Peak memory | +0.56% (-8.35 to +4.39) | +0.11% (-2.03 to +5.37) | +3.00% (0.00 to +7.57) |
| control | -0.05% (-4.00 to +0.24) | -1.58% (-6.01 to +1.02) | -0.43% (-3.38 to +1.57) |
| Medians, before and now: cycles, billion | 4.18 and 4.21 | 8.88 and 8.16 | 10.28 and 9.73 |
| instructions, billion | 15.02 and 15.03 | 33.80 and 32.70 | 33.08 and 31.78 |
| CPU time, s; peak, MiB | 1.00 and 1.00; 13.3 and 13.4 | 2.13 and 1.97; 15.1 and 15.0 | 2.44 and 2.32; 17.5 and 17.8 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.50 and 78.50; 10.5 and 10.5 |

- **Kept: fewer cycles on zada-hedron-grinder and broodfire-hatchery, each interval wholly below the control's**, 8.0% and 5.7%, that is 1.09x and 1.06x; anvil-chorus within the noise, as was expected.

#### `library-1`: which cards the library holds, kept as they leave it

**Stated before it is measured. This label does the same counted work faster.** For each piece that a combo line lacks Python goes through the library until it finds it (`card_zone`, exporter 6002), and so did the port: 734 times a game on zada-hedron-grinder. Each piece is still looked for, and counted, as often; but the question is put to a set, which is kept up to date as cards are drawn, taken, hatched or put under the library. What is kept is a count of each card's copies and the set of those with any, so a basic land of many copies is gone with its last. That is a running state in place of a search, as decision 7 has it for sums, over a look-up of the kind of decision 8.

**A new abstraction, `Library` (`library.blood`)**: the cards and that set in one type, whose six functions (`begin`, `draw`, `take`, `dig`, `put_under`, and `leaves` under them) are all that changes either. `Game.library` was a list that three files changed. The copies of each card in the deck were counted by `Dealer` for each chunk; `Tables` has them now, and both read them there. The order in which a request's faults are refused stays as it was.

The binary is `dbcaa338...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_library-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, the 47 counters; the tries 1 to Python's | `goldfish_parity_step5_library-1_{deck}_run1.json`, `.txt` |
| The same answers as `zones-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_library-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw; each trace, both kinds of deal and the audit, byte for byte as `zones-1`'s, the tries included | 1,288 passed | `goldfish_acceptance_step5_library-1_run1.txt` |
| 14 edits, the same | 12 fail at an assertion, three of them on a test written for them; 2 stop the binary, a count of copies going under nothing, and are no assertion of a test | `mutations_goldfish_step5_library-1_run1.txt`, `_run2.txt`, `_run3.txt`, `_run4.txt` |

**Against `zones-1`**, 2027-01-01, 16:04 to 16:18 UTC, the first sample at a load of 9.6: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_zones-1_library-1_run1.json`, `.txt`.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 8 to 13 | 7 to 13 | 6 to 19 |
| **Cycles** | **+0.86%** (-0.35 to +2.09) | **-9.88%** (-10.76 to -9.02) | **-0.90%** (-1.25 to -0.23) |
| control | +0.41% (-0.21 to +1.43) | -0.30% (-1.87 to +1.31) | +0.40% (-0.08 to +1.34) |
| **Verdict, by cycles; by CPU time** | **within the noise**; within the noise | **gain**; gain | **gain**; gain |
| Instructions | +0.18% (+0.14 to +0.22) | -9.07% (-9.12 to -9.03) | -0.43% (-0.48 to -0.42) |
| control | 0.00% (-0.04 to +0.01) | 0.00% (-0.08 to +0.03) | +0.01% (-0.01 to +0.06) |
| CPU time | +0.88% (-0.34 to +2.33) | -9.63% (-10.67 to -8.69) | -0.76% (-1.41 to -0.24) |
| control | +0.83% (-0.60 to +1.84) | -0.32% (-2.26 to +1.34) | +0.67% (-0.19 to +1.59) |
| Wall time | +0.90% (-0.83 to +2.77) | -9.63% (-11.26 to -7.09) | -0.71% (-2.02 to -0.07) |
| control | +1.01% (-0.38 to +2.53) | -0.95% (-3.61 to +1.60) | +1.11% (-0.14 to +2.45) |
| Peak memory | +0.37% (-4.29 to +9.89) | -0.37% (-12.04 to +5.50) | +2.03% (0.00 to +4.03) |
| control | -2.50% (-9.11 to +5.85) | -3.01% (-9.18 to 0.00) | -0.33% (-3.30 to +4.68) |
| Medians, before and now: cycles, billion | 4.16 and 4.18 | 8.02 and 7.20 | 9.49 and 9.38 |
| instructions, billion | 15.01 and 15.04 | 32.66 and 29.69 | 31.74 and 31.59 |
| CPU time, s; peak, MiB | 0.99 and 1.00; 13.3 and 13.3 | 1.91 and 1.71; 14.8 and 13.3 | 2.24 and 2.21; 17.4 and 17.5 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.50 and 78.50; 10.5 and 10.5 |

- **Kept: fewer cycles on zada-hedron-grinder, 9.9%, 1.11x, and on broodfire-hatchery, 0.9%, 1.01x**, the interval of each wholly below the control's; anvil-chorus within the noise. Its 0.2% more instructions are the keeping of the set, which is asked for nothing there: no line of that deck has a tutor.
- *The edit that runs 1 and 2 let stand*, a card that hatches still held to be in the library. In the three decks a card that hatches is a permanent and stays on the battlefield, where a line looks first. But the tables name the cards that hatch apart from those that are permanents, and one that is none leaves every zone. `test_a_line_s_card_that_hatches_and_is_no_permanent_is_gone_from_the_library` deals that: the last copy of a line's card hatches with its tutor in the hand, and from then on the pool is not asked for the tutor's cost; with a second copy left it is for one turn more, and with the card put under by a mulligan it is as with the last copy. Python and the binary agree, and the edit fails there.
- *The two that stop the binary*: a card put under the library that is not counted, and a library that counts on from the one before. `library.blood:80` takes one from nothing, and Blood stops the process; in run 1 the second is told as failing at an assertion, because a test's message is the binary's. With the count let go round in place of stopping, both fail at assertions: the first in the case of the test above where a mulligan has put the card under, which was written for it, and the second in `test_a_deck_drawn_at_random`. So the trap is not all that would show them.
- The tests for the other two are the cases of `test_a_line_s_card_that_is_cast_is_looked_for_in_the_library`, a card of a line that is cast and out of every zone: dealt in the hand, drawn, drawn with a second copy left, and not drawn yet. The expected turns of all are worked out by hand, and Python gives them too. They say what each label holds, so each runs them.
- **Nothing enforces that the cards and the two counts of them change together.** `library.blood` is in the namespace of the whole game, where `priv` keeps nothing from another file, so the compiler does not. `test_the_library_is_changed_by_its_own_functions_alone` counts spellings in the source, as the test of the ids does: the fields under the name `library`, the library where no function of it is called, its type, who takes one to change it, and who counts a card out (`leaves`). It fails on each of seven edits: a field written, or read, in another file; the library under another name; a function of another file that empties one; a card counted out from another file; a card that hatches not counted out; and the lines handed the library to change (`mutations_goldfish_step5_held_run3.txt`). Code that gets round it in other words passes. That a card that hatches is counted out is seen in a game too, by the test of the edit above. A namespace of its own, with its parts private there, is for the catch-up.

#### `sets-1`: a line's cards as sets, held against those of the zones

**Stated before it is measured. This label is of both kinds.** *The same work faster*: the members of an assembly slot, and the pieces of a combo line, are sets in the tables (`Slot.members`, `ComboLine.cards`, `from_hand`), so whether a slot is open, which pieces lack and where each of them is are found for all of them at once, by words of 64 cards, where the port went through them card by card. Each slot and each piece is found out as before and counted as often (`open_slot`, `card_zone`). The sum of the pieces in the hand is made once the rest of a line is found, as Python makes it (7339, 7637); the port had made it before. *Less work than Python*, in something that nothing counts: a slot or a piece is passed over at once where none of the cards that could bring it is in the hand (`Slot.tutors`, `Piece.tutors`, `Piece.recursions`); Python looks at each of its fetches or supplies for that (7697, 7603 to 7611). Its own search ends there too, so no way is tried more or less.

It asks that a combo line names a card once, which the adapter holds (`goldfish_tables.py`, `"pieces"`): a request made by hand with a card twice in a line would be counted once in `card_zone`.

The binary is `15227df3...`, `--lto thin`, the same from three builds (`goldfish_builds_step5_sets-1_run1.txt`).

| Held | Result | Raw |
|---|---|---|
| Parity, questions and the counters, and the figures, the export's 10,000 games and 100,000 further ones, a deck | equal in every game of the three decks, the 47 counters; the tries 1 to Python's | `goldfish_parity_step5_sets-1_{deck}_run1.json`, `.txt` |
| The same answers as `library-1`, 100,000 games a deck off the binary's own shuffles, records and figures | the same bytes, 6 of 6 | `goldfish_same_answers_step5_sets-1_run1.txt` |
| The tests of the binary, 10,000 games and 40 random decks a draw; each trace, both kinds of deal and the audit, byte for byte as `library-1`'s, the tries included | 1,276 passed | `goldfish_acceptance_step5_sets-1_run1.txt` |
| 30 edits, the same, three of them of the order in which missing pieces, open slots and the lines at a turn's end are gone through | each fails at an assertion, one of them on a test written for it | `mutations_goldfish_step5_sets-1_run1.txt`, `_run2.txt`, `_run3.txt`, `_run4.txt` |

**Against `library-1`**, 2027-01-01, 16:18 to 16:33 UTC, the first sample at a load of 7.2: 40 pairs of each kind a deck, answers of figures, as settled before. `goldfish_pairs_step5_library-1_sets-1_run1.json`, `.txt`.

|  | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample | 6 to 8 | 5 to 8 | 5 to 17 |
| **Cycles** | **+0.05%** (-0.33 to +0.96) | **-11.08%** (-11.61 to -10.19) | **-1.92%** (-2.55 to -1.29) |
| control | -0.08% (-0.57 to +0.61) | -0.77% (-1.37 to +0.20) | +0.60% (-0.57 to +1.22) |
| **Verdict, by cycles; by CPU time** | **within the noise**; within the noise | **gain**; gain | **gain**; gain |
| Instructions | -0.14% (-0.16 to -0.13) | -14.71% (-14.74 to -14.68) | -1.90% (-1.93 to -1.89) |
| control | 0.00% (-0.01 to +0.02) | -0.02% (-0.06 to +0.02) | +0.02% (-0.03 to +0.05) |
| CPU time | +0.22% (-0.40 to +0.87) | -11.03% (-11.92 to -9.74) | -1.85% (-2.65 to -1.24) |
| control | +0.08% (-0.86 to +0.75) | -0.79% (-1.86 to -0.04) | +0.77% (-0.49 to +1.52) |
| Wall time | +0.02% (-0.63 to +1.14) | -10.88% (-12.18 to -9.33) | -1.70% (-3.21 to -0.63) |
| control | +0.22% (-1.12 to +0.93) | -1.21% (-2.45 to +0.06) | +1.22% (-0.73 to +2.63) |
| Peak memory | +0.14% (-0.19 to +9.02) | +0.20% (-5.14 to +10.08) | 0.00% (-4.50 to +1.19) |
| control | +0.14% (-0.13 to +4.23) | 0.00% (-9.10 to +2.74) | -0.77% (-3.22 to +3.44) |
| Medians, before and now: cycles, billion | 4.13 and 4.18 | 7.07 and 6.30 | 9.63 and 9.45 |
| instructions, billion | 15.03 and 15.02 | 29.66 and 25.30 | 31.63 and 31.02 |
| CPU time, s; peak, MiB | 0.98 and 0.99; 12.7 and 13.3 | 1.67 and 1.48; 13.1 and 12.8 | 2.28 and 2.25; 18.7 and 17.5 |
| Allocations a game, after a chunk's first; their kB | 9.61 and 9.61; 2.9 and 2.9 | 13.98 and 13.98; 3.3 and 3.3 | 78.50 and 78.50; 10.5 and 10.5 |

- **Kept: on anvil-chorus the cycles are within the noise, and the instructions 0.14% fewer, their interval below the control's; fewer cycles on zada-hedron-grinder, 11.1%, 1.12x, and on broodfire-hatchery, 1.9%, 1.02x**, the interval of each wholly below the control's.
- **How much of it is the passing over**, by a count of instructions (`lines-f`, a screen of 100,000 games, no pairs). On anvil-chorus the whole change is 0.05 billion, 0.3%, and no share of it can be told: the three runs of `lines-f` lie further apart than that (15.08 to 15.16). Without it zada-hedron-grinder takes 26.65 billion and with it 25.31, of `library-1`'s 29.58; broodfire-hatchery 31.23 and 31.00, of 31.67. So the share of the label's fall that is work which Python does and the port leaves out is 31.4% on zada-hedron-grinder, whose two builds are 5% apart; on broodfire-hatchery about a third by the same count, but the two builds are 0.7% apart, and two pairs of builds of the same code were 0.3% and 0.4% apart on this deck and up to 0.9% on another, so the share is not firm (`goldfish_trials_step5_run1.txt`). The rest is the same work done faster. `lines-f` still passes over a piece in a zone that nothing can bring it from, as the source before it did; what the comparison tells apart is the two questions of the hand alone.
- The test written for the edit that let run 1 stand is `test_a_second_copy_of_a_piece_that_is_out_is_not_paid_for`. Its first form asked for a cost that the pool could pay in both cases, so run 2 let the edit stand too; run 3 has the cost that it cannot.

#### End to end against Python: the method, settled before the run

Stated at 16:33 UTC, as for the first group: `goldfish_compare.py --label sets-1 --answers figures`, the three decks, 10 rounds a deck after a warm-up, 10,000 games in the export's 16 chunks, the pinned and the patched exporter, own shuffles and Python's games, one core and 16 processes. A deck starts at a one-minute load under 18; after 30 minutes of waiting for that, at one under 25, and it is said. Medians of the rounds' own ratios; the quiet rounds, in which every sample began at a load under 18, by themselves. One run, whatever it says. The profile of the end is made twice, before it and after it, as settled here too: both are told.

**The run**, 16:35 to 17:21 UTC; each deck began at a load under 18, after a wait of 0, 0 and 15 s. Raw: `goldfish_compare_step5_sets-1_{deck}_run1.json`, `.txt`; every row with its least and most in `goldfish_compared_step5_sets-1_run1.txt`. The first figure is over the pinned exporter and the second over the patched one; with a minus sign Blood takes that many times more. In brackets, what Blood takes less (-) or more (+) than each.

| One core, one process of Blood, an answer of figures | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample; quiet rounds, and the load in them | 7 to 22; 8, 7 to 14 | 9 to 26; 8, 9 to 18 | 5 to 12; 10 |
| **Own shuffles, CPU time, the 10 rounds** | **133x and 93x less** (-99.2% and -98.9%) | **182x and 127x less** (-99.4% and -99.2%) | **118x and 91x less** (-99.1% and -98.9%) |
| quiet rounds | 136x and 91x less | 178x and 127x less | the same |
| Seconds: pinned, patched, Blood | 22.1, 14.1, 0.158 | 47.3, 30.8, 0.248 | 34.5, 26.7, 0.295 |
| Own shuffles, wall time, the 10 rounds; quiet | 131x and 93x faster (-99.2% and -98.9%); 133x and 91x | 182x and 127x faster (-99.5% and -99.2%); 176x and 127x | 118x and 91x faster (-99.2% and -98.9%); the same |
| Python's games, CPU time | 14.0x and 9.5x less | 25.1x and 17.4x less | 21.9x and 16.8x less |
| Own shuffles, peak, added, an upper bound | 1.01x and 1.02x less (-0.5% and -1.8%) | -1.04x and -1.04x (+3.8% and +4.3%) | -1.06x and -1.05x (+5.5% and +5.1%) |
| Python's share of Blood's CPU time, own shuffles | 32% | 32% | 24% |

| 16 processes, an answer of figures | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Load before a sample; quiet rounds | 15 to 18; 10 | 11 to 24; 4 | 8 to 18; 10 |
| **Own shuffles, wall time, the 10 rounds** | **5.4x and 4.1x faster** (-81.4% and -75.7%) | **5.6x and 4.1x faster** (-82.1% and -75.7%) | **6.6x and 5.1x faster** (-84.9% and -80.3%) |
| quiet rounds | the same | 5.6x and 4.1x faster, of 4 (load 11 to 18) | the same |
| Own shuffles, CPU time | 50x and 36x less (-98.0% and -97.2%) | 58x and 42x less (-98.3% and -97.6%) | 57x and 43x less (-98.2% and -97.7%) |
| Python's games, wall time | 1.3x faster and -1.1x | 1.6x and 1.2x faster | 1.9x and 1.5x faster |
| Own shuffles, peak, added, the process that asks with the 16, an upper bound for each side | 6.4x and 6.4x less | 6.1x and 6.1x less | 5.9x and 5.9x less |
| the 16 alone, added, MiB: pinned to Blood | 707.4 to 55.9, 12.7x less | 696.1 to 58.6, 11.8x less | 695.7 to 59.1, 11.6x less |

- **Beside `payable-1`** (quiet rounds, above: 125x and 79x, 107x and 75x, 94x and 68x of CPU time on one core) every multiple is higher. The two were not timed side by side, and the exporters' own seconds moved between the runs, so what the group gave is read from the pairs below and not from the two tables.
- **With 16 processes the multiples of wall time beside `payable-1`'s** (the 10 rounds' medians of each run, seconds; `left_out.py`) fell on two decks, on anvil-chorus by much, though Blood took less time in this run on each: 12% less (1.14x faster), 1% (1.01x) and 7% (1.08x). The pinned exporter took 44% less (1.78x faster), 6% (1.06x) and 11% (1.12x): on anvil-chorus the ratio fell because Python's time moved.

  | | pinned, `payable-1`'s run and this | patched | Blood | over pinned | over patched |
  |---|---|---|---|---|---|
  | anvil-chorus | 3.79 and 2.13 | 2.28 and 1.54 | 0.449 and 0.394 | 8.4x and 5.4x | 5.0x and 4.1x |
  | zada-hedron-grinder | 3.90 and 3.68 | 2.73 and 2.73 | 0.655 and 0.648 | 5.9x and 5.6x | 4.2x and 4.1x |
  | broodfire-hatchery | 3.76 and 3.35 | 2.78 and 2.66 | 0.565 and 0.525 | 6.4x and 6.6x | 4.7x and 5.1x |

  The exporter's source is the same in both runs, so its 3.79 s against 2.13 s is no change of its own; what of the machine made it was not looked into. The multiples are the medians of the rounds' own ratios and not the quotients of these seconds. Two runs at different times cannot say what the group gave here; 65% to 76% of Blood's CPU time with 16 processes is Python's, which the group did not touch.

**What the group gave, by arithmetic from the four paired runs** (the medians multiplied; no run compared `payable-1` with `sets-1` directly, and none timed the thirteen labels together: `sets-1` is the latest kept label, and what the source builds):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Fewer cycles of the binary | 1.34x | 1.82x | 1.41x |
| Fewer instructions | 1.14x | 1.51x | 1.22x |
| Less CPU time end to end on one core, with the binary's share of `payable-1`'s, 75.0%, 80.0% and 82.9% | 1.23x | 1.56x | 1.31x |

#### What of the gain is less work than Python's

| Label | Less work than Python? | Gain, in fewer cycles of the binary |
|---|---|---|
| `fetches-1` | **yes, all of it**: no set is made of the library where no tutor for an open slot is in the hand | 1.35x / 1.34x / 1.29x |
| `zones-1` | **yes, all of it**: the hand and the battlefield are read once for all lines and not once a line | within the noise / 1.09x / 1.06x |
| `library-1` | in nothing that is counted: each piece is looked for and counted as often, in a set that is kept in place of a search. But the search is gone, and such a set is a structure that Python could keep as well (inferred) | within the noise / 1.11x / 1.01x |
| `sets-1` | in part: of its fall in instructions, the passing over of what no card in the hand can bring is a share that cannot be told on anvil-chorus, where the change is too small to divide, 31.4% on zada-hedron-grinder and about a third, not firm, on broodfire-hatchery | within the noise / 1.12x / 1.02x |

- **No counter sees any of it**: the 47 are equal to Python's in every game compared, and each of the four labels after `payable-1` makes as many tries as the label before it in the 160-game comparisons, a deck and kind of deal each. It is the kind of work of decisions 5 and 8, a container filled and a look-up that nothing counts.
- **Leaving work out is no merit of the language. What Python could leave out too, in three rows**, each with the one before it, by the same arithmetic, from the unrounded medians (`left_out.py`, `goldfish_left_out_step5_sets-1_run1.txt`). That the exporter would gain as much by the same changes is inferred; it was not tried.

  | | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
  |---|---|---|---|
  | **(i) `fetches-1` and `zones-1` alone**, fewer cycles | 1.35x | 1.46x | 1.37x |
  | **(ii) and all of `sets-1`** | 1.35x | 1.64x | 1.39x |
  | **(iii) and `library-1`** | 1.35x | 1.82x | 1.41x |
  | CPU time over the pinned exporter, as measured (own shuffles, one core, quiet rounds) | 136x | 178x | 118x |
  | the same without this group's (i); (ii); (iii) | 109x; 109x; 109x | 136x; 124x; 115x | 92x; 90x; 90x |
  | and without the first group's too, (i) | 98x to 96x | 126x to 123x | 80x to 77x |
  | (ii) | 98x to 96x | 115x to 112x | 79x to 76x |
  | (iii) | 98x to 96x | 106x to 103x | 78x to 76x |
  | CPU time over the patched exporter, as measured | 91x | 127x | 91x |
  | the same without this group's (i); (ii); (iii) | 73x; 73x; 73x | 97x; 89x; 82x | 71x; 70x; 69x |
  | and without the first group's too, (i) | 66x to 64x | 90x to 88x | 62x to 60x |
  | (ii) | 66x to 64x | 82x to 80x | 61x to 59x |
  | (iii) | 66x to 64x | 75x to 74x | 60x to 58x |

  On zada-hedron-grinder (iii) is the whole group, and on broodfire-hatchery too. The first group's part has two ends of its own, 1.15x, 1.11x, 1.17x and 1.19x, 1.14x, 1.22x (above); each pair of figures is for the one and the other. The multiples without a part are no runs: the binary's 69.1%, 67.9% and 77.4% of the CPU time end to end, taken that many times as long. For anvil-chorus `zones-1`, `library-1` and `sets-1` count as nothing, being within the noise.

#### The profile at the end, and the candidates ranked again

`sets-1`, as `payable-1` was profiled above, twice: 16:33 to 16:35 UTC at a load before a run of 7 to 11, and 17:21 to 17:22 UTC at 9 to 16, both for the build without `--lto thin` (`goldfish_profile_step5_sets-1_{deck}_run1` and `_run2`, `.txt`). Shares of the binary, run 1 and run 2, each sample under the innermost of the port's functions (`groups.py`, which stops at a function that it has in no group; `shares.py`, in the same files, names a few functions alone and files any other under "the rest of a game" or "outside the games" without saying so):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The lines and the assembly's costs | 6.3%, 7.0% | 30.2%, 30.9% | 7.8%, 8.0% |
| of it, the hand and the battlefield read into sets (`Zones.of`) | 3.0%, 3.1% | 5.0%, 5.7% | 4.0%, 4.4% |
| The board read for mana | 24.2%, 23.7% | 14.6%, 14.5% | 17.6%, 17.1% |
| Casts | 22.8%, 23.8% | 19.3%, 19.2% | 11.7%, 11.9% |
| The search for a payment | 13.4%, 11.9% | 11.9%, 12.6% | 23.0%, 23.0% |
| Lands: played, searched, scored | 8.0%, 8.7% | 4.1%, 3.7% | 6.2%, 6.7% |
| Combat | 5.9%, 5.0% | 3.7%, 3.6% | 9.5%, 9.3% |
| The figures made and written | 4.8%, 5.2% | 3.5%, 3.5% | 3.3%, 3.2% |

The lines had 24% to 26%, 56% to 60% and 30% to 32% in `payable-1`. What the other rows have gained in share is that the whole is smaller. Python's part end to end on one core, 16:35 UTC, load 10 to 11 (`goldfish_figures_parts_step5_sets-1_run1.txt`, `.json`): the binary has 69.1%, 67.9% and 77.4% of the CPU time, Python 30.9%, 32.1% and 22.6%.

**Ranked by the most each could give end to end on one core with an answer of figures**, as if all of it went (the two multiplied; anvil-chorus, zada-hedron-grinder, broodfire-hatchery; the lower and the higher of the two profiles):

1. All of Python's part: 1.45x, 1.47x, 1.29x; in it the second check of the request 1.07x, 1.09x, 1.05x and the tables 1.07x, 1.10x, 1.05x.
2. The board read for mana: 1.20x, 1.11x, 1.15x to 1.16x.
3. Casts: 1.19x to 1.20x, 1.15x, 1.10x.
4. The search for a payment: 1.09x to 1.10x, 1.09x, 1.22x; on broodfire-hatchery the second.
5. What is left of the lines and the assembly's costs: 1.05x, 1.26x to 1.27x, 1.06x to 1.07x; on zada-hedron-grinder the second. Of it, the sets of the hand and the battlefield kept as cards move, as the library's is since `library-1`: at most 1.02x, 1.04x and 1.03x, and no counter would change.
6. Lands: 1.06x, 1.03x, 1.05x to 1.06x. Combat: 1.04x, 1.03x, 1.08x. The making of the figures: 1.03x to 1.04x, 1.02x, 1.03x.

The group ends because four candidates were its limit, not because nothing over 2% is left in it.

**Three things about the profile scripts.** `groups.py` has the four new functions of these labels' kind, `Library`'s and `Game.combo_is_open`, filed by name; a function in no group stops it, as before. `prof.py` makes a run again whose call graph `sample` left empty, and says so; one of `lines-e`'s on anvil-chorus was, and the scripts after it then divided by nothing (exit 1; its `.txt` is kept as it ended). No run of `sets-1`'s had to be made again.

#### What was not built: a pricing remembered while nothing has moved

A line is priced again though neither the hand, nor the library, nor the battlefield has changed since once before in the same chunk, for 35% of the assembly lines' pricings on anvil-chorus, 37% of both kinds on zada-hedron-grinder and 42% on broodfire-hatchery (`goldfish_line_work_step5_run1.txt`). Its costs could be remembered. But each pricing is a search that Python makes and that the trace counts (`combo_line_costs`, `assembly_tutor_cost`, and in them `open_slot`, `card_zone`, `payable_assignments_search`): five of the 47 counters would fall below Python's, and decision 13 lets only the tries differ. **It stays unbuilt, by the owner's decision 17 of 2027-01-01** ("yes, leave it unbuilt").

**What it could give**, by arithmetic and as an upper bound: if those pricings cost as much as the others and all of it went, 1.02x, 1.08x and 1.03x end to end on one core. What is left out of that bound is the comparing of what was with what is. The combo lines' pricings are those of the same turn, since what is ready depends on it.

#### The tests at the end, and what they found

- **The suite, every test file**, 320 games a deck, every label, with coverage. **On the final state, run 9: 17,130 passed, none failed.** Only these documents were edited while it ran, which no test reads.

  | Run | State | Time, UTC | Load before, after | Result | Raw |
  |---|---|---|---|---|---|
  | 1 | the four labels, before the corrections to this group's tests and scripts | 2027-01-01, 17:23 to 18:41 | 8, 20 | 17,081 passed, **1 failed**, 4,663 s | `goldfish_tests_step5_sets-1_run1.txt` |
  | 5 | with them | 2027-01-01, 19:44, cut by a restart of the machine at 61% | 35, none | none: the file stands as it ended and counts for nothing | `_run5.txt` |
  | 6 | the same | 2027-01-01, 22:46 to 23:56 | 29, 7 | 17,129 passed, **1 failed**, 4,173 s: the count before that one test was corrected | `_run6.txt` |
  | **9** | the final state: the tests corrected, the four commits named in `STAGES` | 2027-01-02, 00:20 to 01:24 | 7, 9 | **17,130 passed**, none failed, 3,837 s | `_run9.txt` |

  Runs 2, 3, 7 and 8 are of single files or tests, below. There is no run 4.
- **Run 1's failure reads the source, not a binary**: `test_each_statement_that_makes_a_rule_true_is_in_the_port` looks in the port for each statement that the comments of the figures' rules quote, and `zones-1` had moved "no combo line, or one was ready" out of `play_turn` into `Game.combo_is_open`. The two rules that rest on it were read again and hold as they are; the comments of `goldfish_figures.py` say where it stands now. That file's tests passed after it, 121 (`_run2.txt`), and passed in run 6. As with the early exits, a run of the tests by label leaves that test out.
- **Run 6's failure was the test, not what it tests**: `test_a_run_that_is_stopped_tells_the_samples_it_had` sends Ctrl-C to its own process, and a shell starts a program in the background with Ctrl-C ignored, which Python leaves so. It sets the handler itself now. Its file, started in the background as run 6 was, passed then, 15 (`_run7.txt`).
- **After run 6** that test and the source test of the library changed, and `mutate_held.py` was added. 00:06 UTC on 2027-01-02, load 7 before and after (`_run8.txt`): all of the stopped run's file, `test_goldfish_pairs.py`, 15 passed in 7 s; and 99 tests of `test_goldfish_blood.py`, passed in 6 s, each for every label that it is for: the 60 cases of `test_a_line_s_card_that_is_cast_is_looked_for_in_the_library`, the 33 of `test_a_line_s_card_that_hatches_and_is_no_permanent_is_gone_from_the_library` and the six that read the source. Run 8 did not run the third test that this group added, `test_a_second_copy_of_a_piece_that_is_out_is_not_paid_for`; that one is in run 3, for its twelve labels.
- **What the new checks fail on**, 00:14 to 00:15 UTC on 2027-01-02, load 6 before and 8 after (`mutate_held.py`, `mutations_goldfish_step5_held_run2.txt`): 11 edits, each by itself, each failing the test that it is for: ten at an assertion, and SIGTERM not heard at the test's own `pytest.fail`. Seven are for the source test of the library; three for the stopped run: the handler before it not put back, the samples not told, SIGTERM not heard; and one reads the turn of a question by its first digit, which calls turn 10 turn 1. Ctrl-C ignored, as in run 6, is in that run's file.
- **Run 1 of it** (`mutations_goldfish_step5_held_run1.txt`, 00:05 to 00:06 UTC, load 9 before and 7 after) is kept, and has one edit in another form: the lines handed the library to change had the parameter's new name where it is declared and not where it is read, so that source would not have compiled, and it took a slot to have a fetch. In run 2 the name is changed at both places and the edit empties the library's list; `blood check` passes on that source (raw output not kept). The source test fails on either, at the same assertion. Since run 2 the script ends with exit code 1 where a title is none of its own, a test passes under an edit or fails otherwise than at an assertion or a `pytest.fail`, or one fails under no edit; an edit made to change nothing and a test that is not there each gave that (raw output not kept).
- **Run 3**, 01:36 UTC on 2027-01-02, load 9 before and 7 after (`mutations_goldfish_step5_held_run3.txt`): the same 11 edits, each failing as in run 2. Until then the script took any exit code 1 under an edit whose failed tests, if there were any, failed at an assertion, so a fixture that failed would have passed for a failure of the test: pytest names it in an `ERROR` line and no `FAILED` one. Now each test is run by its full name, and under an edit at least one failure is asked for, each of that test and at an assertion or a `pytest.fail`, and no error. A case made by hand, in which a fixture of the stopped run's test fails, is refused: two `ERROR` lines, no failure, exit code 1 (`mutations_goldfish_step5_held_hand_made_run1.txt`). The first form of this check read a bare `E` line as a failure and refused 8 of the 11 edits; it was corrected before run 3 (output not kept).
- **Run 4**, 01:45 UTC on 2027-01-02, load 7 before and after (`mutations_goldfish_step5_held_run4.txt`): the same 11 edits, each failing as in run 3. Until then a failure of any case of the test that is meant would do: of the stopped run's, that of Ctrl-C alone would have passed for SIGTERM not heard. Now each edit names the cases that have to fail, and those are asked for, each and no other. Two runs made by hand are refused, with exit code 1 (`mutations_goldfish_step5_held_hand_made_run2.txt`): the fixture that fails, as before, and SIGTERM not heard with Ctrl-C's case named as the one meant, where SIGTERM's fails. A limit: how a case failed, at an assertion or a `pytest.fail`, is read from the text of pytest's summary line.
- **The edits of the four labels, 57 in all**: 55 fail at an assertion, 6 of 6, 7 of 7, 12 of 14 and 30 of 30; 2 stop the binary. None is left standing.
- **Allocations a game are the same before and after each label, to two decimals**: 9.61, 13.98 and 78.50, after a chunk's first game (`goldfish_allocations_step5_{payable-1,fetches-1,zones-1,library-1,sets-1}_{deck}_figures_run1.txt`).
- **The first two tests written for edits that survived** pass on every label that they are for, the twelve from `zada-3` on, with the tests that read the source: 65 passed (`_run3.txt`). Each test was seen to fail on an edit that it is for.
- **Early exits**: 228 places and 159 loops have a verdict (`goldfish_exits_step5_sets-1_run1.txt`); three places more differ from Python in what nothing counts, those of `sets-1` in `lines.blood`.
- **Lines covered** (run 9; the same in run 6): 100% of each file of `adapter/` and `bench/` that this group touches, which are `goldfish_run.py`, `compare_stages.py` and, by a comment, `goldfish_figures.py`. 20 data files of processes could not be read, corrupt or empty; what those ran is not counted.

**The commits and the rebuilds from them, 2027-01-02.** Each label's `goldfish/` unpacked by `git archive` from its commit and built with `--lto thin` into a file named `goldfish`. Begun and ended within 00:12 UTC, one-minute load 10.50 at the start and 11.34 at the end; the output is in no file here.

| Label | Commit | sha1 | |
|---|---|---|---|
| `fetches-1` | `16bc5a17` | `0ab5f4da606ea4890da89d7f1c0e0ccd82ad5af2` | rebuilt from the commit's archive: equal |
| `zones-1` | `ce9736f9` | `a7077519df1278f6fcae6d15b8b6a2c1aa782c3f` | rebuilt from the commit's archive: equal |
| `library-1` | `ecc4f5ad` | `dbcaa338cd7e9cd3548c871f9e8047274ed2e91b` | rebuilt from the commit's archive: equal |
| `sets-1` | `db131c66` | `15227df3a7597c6f27ccad90d8fea44cb13675c2` | rebuilt from the commit's archive: equal |

The four entries of `STAGES` name these commits since.

**A second run of the tests on the state that is committed, 2027-01-02**, apart from run 9's: `BLOOD_PARITY_GAMES=320`, no coverage, the nine files `test_goldfish_blood.py`, `test_goldfish_same_answers.py`, `test_goldfish_bench.py`, `test_goldfish_pairs.py`, `test_compare_stages.py`, `test_stages.py`, `test_goldfish_figures_blood.py`, `test_goldfish_wire.py` and `test_goldfish_figures.py`: 14,323 passed in 1,529 s, from 01:26 to 01:52 UTC, one-minute load 4.44 before and 6.35 after; its output is in no file here. No Python file of `tests/`, `adapter/` or `bench/` changed after it began but `bench/results/goldfish_step5_scripts/mutate_held.py`, which no test reads; the documents changed too. `test_stages.py` alone ran once more after those: 14 passed.

## The catch-up: the goldfish on `main`'s rules

The steps are in `roadmap.md`. What follows is of `main` at `9c17ef8b`, from which the branch `worktree-blood-engine-2` is cut; what stands above is of `worktree-blood-engine`, whose head is `2134abe2`. "The exporter" below is `scripts/export_simulation_results.py` of `9c17ef8b`.

### Step 1, the mulligan's trial: 58 opening lines in one list, on the old rules

2027-01-02, on the source of `sets-1` (commit `2134abe2`), Blood 0.0.26. Counts alone: nothing was timed, and no load was recorded. Files: `bench/results/goldfish_catchup_step1_trial/`, called the folder in this section.

**The question.** `main`'s new mulligan plays an opening hand forward on boards of its own, up to 18 lines and 58 boards at once in broodfire-hatchery's 10,000 games (a run of Python alone at `c68189dd`, 2027-01-01: the calls of the search, in `bench/results/goldfish_catchup_memo_trial/broodfire-hatchery_memo-off_searches.json`, `frontier` the lines and `peak` the boards). Whether a list that grows can hold 58 copies, each played by itself, or whether the port's `Game` needs another design.

**It passes with a module of its own.** A new type, `OpeningLine { hand, library, board, pool }`, holds one copy. The struct `Game` is as it was: no field added, moved or retyped. Two functions of `game.blood` change shape and not behaviour: `drop_land` is split out of `play_land`, and `discard` becomes public. The board and the pool alone are not enough: a line needs its own hand and library, as `main`'s own `OpeningLine` has.

| File of `trial.patch` | Change | Lines |
|---|---|---|
| `opening.blood` | new: the type, a copy made from a game, one turn played forward | 73 |
| `game.blood` | `drop_land` split out of `play_land`; `discard` public; the trial's call | +9 -3, 2 of them the call |
| `trial.blood`, `dump.blood`, `main.blood` | the trial, its dump of every field of a line, its printing: not needed by the port | 171, 117, +5 -3 |

How a line plays: the steps are today's functions, which ask for a whole `Game`. A second `Game`, which plays no game of its own, is lent a line's four parts for a turn and gives them back. The real game is passed without `mut`, so the compiler refuses a step on it.

**What was seen**, three decks, 100 games each, 50 from dealt hands and 50 seeded ones after their mulligan (the folder's `runs/DECK.trial.stderr.txt.xz`, lines `trial` and `size`):

| Check | Result, in all 300 games |
|---|---|
| 58 copies made before turn 1, each played three turns by its own choices of land and mana source, turn by turn, so that every line is part-way while the others move | done; each copy then branches, 116 lines alive at the end |
| A copy ends as the same plays made alone on a fresh copy of the whole game | 58 of 58 a game |
| Every other line, looked at after each step (9,918 looks a game) | none changed |
| A branch ends as its four turns made alone; the line that it was copied from after the branch played | 58 of 58; unchanged |
| The game, before and after; and played on, with the full trace and counters | equal; its answer byte for byte that of `sets-1` (`runs/run.txt`, `runs/stdout.sha1`) |
| Different ends a game, least, median and most: anvil-chorus, zada-hedron-grinder, broodfire-hatchery | 4, 16, 58; 1, 19, 58; 1, 27, 58 |

**Faults put in on purpose**, each seen by a check (`runs/mutants.txt`; anvil-chorus and broodfire-hatchery, 100 games each): the hand not lent, copies unlike the one alone in 100 and 97 games; the library not lent, in 1 and 37; the pool not lent, in 100 and 100; the board not lent, the run traps (exit 101); a step that touches the next line, another line changed in every game; the trial played on the game itself, refused by the compiler, and with `mut` forced the game's answer changes.

**What it costs.** No type had to be made copyable: `.clone()` works on `Board`, `Pool`, `Library`, `OpeningLine` and `Game`, one heap block for each list that holds something. `blood check` and `blood lint` find nothing (`runs/check_1.txt`, `check_2.txt`, `lint.txt`). Over the 300 games, least to most:

| | Heap blocks | Heap bytes |
|---|---|---|
| One copy before turn 1, beside its struct of 264 bytes | 3 to 6 | 528 to 1,704 |
| One copy of a line after three turns | 4 to 7 | at most 1,136 |
| 58 copies, the list's own growth included | 179 to 353 | 64,840 to 133,048 |
| The 58 lines played three turns | 0 to 355 | 0 to 38,720 |
| For comparison, a copy of a whole `Game`, beside its struct of 1,824 bytes | 4 to 39 | 560 to 4,160 |

A clone of a board also copies the counter that numbers permanents, so two lines give the same number to different permanents. That is sound while no number leaves its line, which is why board and pool are always copied together (inferred). Version 2 of the trace numbers the sources of each line apart (`adapter/goldfish_trace.py`), which step 6 has to give it.

**What of the source reaches beyond the board and the pool** (lines of `2134abe2`; every step also reads the tables and counts into the trace): `Game.play_land` (`game.blood:237`) the hand, the library and, by `lay_landfall_eggs` (`hatch.blood:117`), the Eggs; `Game.discard` (`:193`) the hand; `Game.land_play_score` (`:266`), `Game.crack` (`:287`), `Game.best_land` (`:525`) the library; `Game.pay` (`:435`) the search's lists and the holds; `Game.resolve` (`:461`) the hand, the library and the list `found`; `Game.see_enter` (`:489`), `Game.take_land` (`:516`), `Game.draw` (`:186`) the hand and the library. `Board.untap_all`, `.enters_tapped`, `.put_land`, `.put_spell`, `Pool.begin`, `.refresh`, `.pay` and `cast_cost` take their parts alone. What follows, inferred: the Eggs need no copy; the lent `Game` has a trace of its own, so the mulligan's work is counted apart with no more code; it stands beside the game, since a `Game` cannot hold one.

**In `main`'s search and nowhere in the port** (by reading, none built): `goes_back`, `goldfish_castable_sources`, `OpeningLine.board` and the key of what a pool has left (equality whatever the order), `OpeningLine.next_turn`'s line for each land that a fetch land can find, `OpeningLine.casting`'s casts that draw and find nothing, `choose_land_to_play` with `land_ranks`, `colours_out`, `land_would_make`, `land_place` and `LandPlace`, `crack_target` with `LandPlace.found`, `find_payment(spell=)`, `goldfish_bottom_cards`, and the tables of the mulligan (version 2 of the contract carries them since step 2). `end_sagas`, the imprints and a land of two faces have no counterpart and need none: the adapter refuses such cards.

**Not shown**: `main`'s rules, and that the search finds the same sources; a copy taken inside a turn, between the land drop and the casts, as `main` takes one; the call from inside the mulligan itself.

Of the raw files the two answers of a deck, equal byte for byte, are kept once (`runs/DECK.stdout.json.xz`; the sha1 of both in `runs/stdout.sha1`), and the trial's output and the requests are packed with xz. Binaries: `sets-1`, `15227df3`; the trial's, `23fc4a50`, which `trial.patch` on a fresh archive gives again (`runs/patch_applied.txt`, `binaries.sha1`).

### Step 2, the harness on `main`'s Python

2027-01-02, on `7fc63e13` and the change that this section comes with. Python alone but for the old suite: no Blood source changed, no binary was built to be kept, and nothing was timed. The seconds and loads below are those that the files record, and say nothing of speed. In the files the machine's own folders are not told: Names in the files, below.

**What changed** (each abstraction with its place):

| | What | Where |
|---|---|---|
| The reference | the decks are `exporter.DECKS`; one Python, that of this branch; `without_top_tutors`, a device that step 5 deletes | `adapter/goldfish_reference.py` |
| The tables, version 2 | `Card.placed_as_colourless`, `.pays_life`, `.mulligan_source`; `Tables.mulligan_lands`, `.mulligan_source_lands`, `.limited_mana` (`LimitedMana`), `.top_tutors` (`TopTutor`); the numbers of the mulligan's rule (`ENGINE`); what is refused | `adapter/goldfish_tables.py`; two kinds more exact in `adapter/goldfish_schema.py` (a named tuple, an instance of a class) |
| The trace, version 2 | the payer and the limit in a question; a game's two parts; 55 counters; the tries of a search that remembers nothing | `adapter/goldfish_trace.py` |
| The wire, version 2 | `VERSION`; `Game.mulligan` beside `Game.work` | `adapter/goldfish_wire.py` |
| The binaries | `OF_VERSION_1`, `of_today()`; gone: `WITHOUT_SEARCHES`, `WITHOUT_FIGURES`, `WITH_FIGURES`, `FEWER_TRIES`, which told the old ones apart | `adapter/goldfish_run.py` |
| The comparison | the sides are `python`, `shuffled` and `recorded`; gone: `--patched`, `--further`, `goldfish_parity.py --same-as` | `bench/goldfish_compare.py`, `goldfish_parity.py` |
| New | the games recorded, and what an earlier file must hold for a run to be held to it (`kept`); the old suite's script | `bench/goldfish_recorded.py`, `bench/old_suite.py` |
| The mulligan's profiles | they are the game's to the types of their parts, or the set-up is refused. By value alone a plain tuple in the place of Cavern of Souls's `OneKind` was taken, at which Python's own mulligan stops. They are of the game's cards too, no more and no fewer: a card that the mulligan alone has, with nothing for its profile, was taken at first | `encoded` and `read_of` in `adapter/goldfish_tables.py` |
| A refusal in a process of a pool | it ends the run. Before, `goldfish_parity.py` waited for ever: the pool could not hand the fault on. This was mended twice: first for a binary that refuses and ends with a code of its own (`BloodError`), and only then for what the adapter refuses, in the answer of a binary that ends well too (`Refused`), at which the run still waited. Tests run `goldfish_parity.py` on both, and one reads back every exception that `adapter/` and `bench/` define, which are these two | `BloodError` in `adapter/run.py`, `Refused` in `adapter/goldfish_schema.py` |
| A file of games recorded earlier | one with a key twice in an object is refused: `json` keeps the last, so a first `"decks": []` was not seen | `kept` in `bench/goldfish_recorded.py` |

**`main` since the pin changes no game of the three decks**: the exporter of `9c17ef8b` gives the committed `goldfish` and `comboAssembly` sections of each deck's `simulation.json`, as its exact text, off the export's 10,000 games (the first row below), and it plays each of those games as the exporter of the pin `ee8b2b74` does (the sixth).

| Check | Result | File in `bench/results/` | Time and load that it records |
|---|---|---|---|
| Python against itself, 10,000 games a deck: recorded with the trace, without it, and replayed from the libraries alone; merged to the committed sections | equal: records, libraries, questions, counts, the generator's state, the text of both sections | `goldfish_reference_catchup_run1.txt` | 03:09 to 03:21 UTC; load 4.4 before, 4.3 after |
| The same games with what the payment search remembers and with nothing | equal but for the tries: 31.2 / 43.0 / 59.5 tries a game with nothing remembered, 18.3 / 23.6 / 46.0 as the exporter does | the same | |
| The same games without the tutors for the next draw | 21, 0 and 796 results change; no hand, no library and no count of work of a mulligan does; no step is entered | `goldfish_reference_catchup_run2.txt` | 05:15 to 05:18 UTC; load 5.6 before, 3.1 after |
| Three runs of the recording, 10,000 games a deck, five deck and rule pairs, 80 chunks: libraries, hands, records, the questions and counts of both parts, the games with a limited mana | every chunk as in the first, and in the third every sum too | `goldfish_recorded_catchup_run1.txt` and `.json`, `_run2.txt`, `_run3.txt` | 03:00 to 03:00 UTC; load 4.6 before, 6.7 after; the second 03:25 to 03:26 UTC; load 4.8 before, 10.6 after; the third 05:11 to 05:11 UTC; load 5.4 before, 9.4 after |
| Python from the tables against Python from the deck, 10,000 games a deck and 160 of another seed | equal: libraries, records, questions, counts | `goldfish_tables_catchup_run1.txt` | 03:21 to 03:24 UTC; load 4.3 before, 5.7 after |
| Today's exporter without those tutors against the exporter at `c68189dd`, the commit before them, from its own data: the result, and the library and hand after the mulligan, of each of 10,000 games a deck | none differs; with the tutors 21, 0 and 796 results and no hand. Each game's fingerprint is kept | `goldfish_rule_off_catchup_run2.txt` and `.json.xz`; run 1, without the fingerprints, the same counts | 04:49 to 04:53 UTC; load 8.7 before, 8.5 after |
| Today's exporter as it is against the one at the pin, `ee8b2b74`, from its own data: the same of each of 10,000 games a deck | no result and no hand differs. Each game's fingerprint is kept | `goldfish_since_the_pin_catchup_run2.txt` and `.json.xz`; run 1, without them, the same | 04:53 to 04:56 UTC; load 8.5 before, 7.0 after |
| The exporter's own whole-game tests, sorted | 488 play a whole game: 50 deal their own and can be replayed, 10 more take the generator's hands, 179 hold what the tables refuse, 249 replace a function inside a game. The 47 of before are all there | `goldfish_test_inventory_catchup_run1.txt` and `.json` | 03:04 to 03:06 UTC; load 9.6 before, 8.2 after |
| Those 60, each game played again from its tables, 5,147 games, and two hands of others | each test passes on the games from the tables; records, questions and counts equal | `goldfish_replayed_catchup_run1.txt` | 03:24 to 03:25 UTC; load 5.7 before, 4.8 after |
| Edits of the harness, each by itself against the test named for it | 168 of 168 fail at an assertion of that test; under no edit every one of those tests passes | `mutations_goldfish_catchup_run6.txt`; on the harness as it was then run 1, 56 edits, run 2, 96, run 4, 124, and run 5, 152; run 3, where one of 124 passed the test named for it: an edit of the stand-in's deck, which alone no longer changes what its program plays. Another test holds it, and is named since | 07:48 to 07:53 UTC; load 4.8 before, 4.8 after |
| This branch's tests, 320 games a deck, with coverage | 1126 passed in 1253 s. The goldfish's files: 2,689 statements of 17 files, 9 not covered, 99.7%; the least `bench/goldfish_pairs.py` and `adapter/goldfish_trace.py`, 97% each. The others: 1,320 statements of 10 files, 8 not covered, 99.4%; the least `bench/shuffle_share.py`, 98%. No file is under 95% | `goldfish_tests_catchup_run6.txt`; on the harness as it was then run 3, 1071 passed, run 4, 1095, and run 5, 1115; runs 1 and 2 below | 07:53 to 08:14 UTC; load 4.8 before, 5.1 after |
| The old suite at the old branch's head | twenty binaries, each built from its own commit, in 34 s, with none in its cache before and 344 to 699 files after, each with its recorded sha1; 17,130 passed in 1,935 s; the clone removed | `old_suite_run3.txt`; runs 1 and 2 below | 05:47 to 06:20 UTC; load 1.8 before, 4.5 after |

**The tries a game** (`match`, both parts of a game together), on the exporter of `9c17ef8b` above, and at `c68189dd`, before the tutors for the next draw, by a script of its own on the export's 10,000 games a deck (2027-01-01, `bench/results/goldfish_catchup_memo_trial/`: `measure.py`, its output for each deck and mode, and `run_all.txt` with the time and load of each run). Every run gave the same games: the `goldfish` section equals the committed one; `comboAssembly: false` in its files is the script's own fault, which looks for that section where the file does not hold it.

| At `c68189dd` | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Python, what it found kept, as the exporter does | 17.6 | 23.6 | 45.1 |
| Python, nothing kept | 30.6 (1.74x) | 43.0 (1.82x) | 58.4 (1.29x) |
| The port, inferred: counted in the same runs by what it would ask, and not run | 30.6 (1.74x) | 43.0 (1.82x) | 52.9 (1.17x) |

The multiples are of the first row. Without the tutors the exporter of `9c17ef8b` makes the same 30.6 / 43.0 / 58.4 with nothing kept (`goldfish_recorded_catchup_run1.json`).

**The games recorded for the next steps** (`bench/goldfish_recorded.py`). For each of the export's 16 chunks of each deck, by the rules as they are and, for the two decks that have such a tutor, without it: the sha256 of its libraries, of its hands and libraries after the mulligan, of its records, and of the work of each part. The games themselves are not kept: a deck's libraries alone are some 3.5 MB, and Python gives them again from the seed in seconds, with the same five sha256. What is in the tree is 82 KB. Of zada-hedron-grinder a mana of Cavern of Souls is in a pool after the mulligan in 1,936 of 10,000 games, each named there, and in one of the mulligan's in 10; step 3 is held to the 8,064 others. In some of the 1,936 no question is asked while it is there, so the questions alone would not tell them.

**What of `tests/test_top_tutors.py` bears on the three decks.** It has 29 tests; 26 play a game. Replayed, since the tables hold all that they play: 01 to 04b, 06, 06b, 07, 14 (made-up decks), 13 and 16 (broodfire-hatchery's own). Left out, each by what the tables refuse: 05, one-shot mana; 08 and 08b, a land and a creature whose mana depends on the board; 09, Necropotence; 10 to 10e, chain-ignition's ping engine; 11 and 15, eternal-agony, with such cards and lands of two faces; 12 to 12c and 17, perpetual-bloom's life-gain engine. The three that play none say which decks have such a tutor and which are refused: for the three decks that is held by `tests/test_goldfish_tables.py`.

**The record frozen.** The tests in three kinds: `README.md`, This branch, and the record. `bench/old_suite.py` takes the old branch's head as it is committed, with no built file, builds each binary of both stage tables from the commit that the table names, holds it to its sha1 and runs every test there. Each build starts from an empty cache of its own; the compiler is the installed one. Every label of both tables has a commit, so none had to be kept as a file alone. In each of three runs the twenty binaries have their sha1 and 17,130 tests passed. What else each shows:

| Run | How the binaries were built | What its file shows |
|---|---|---|
| 1, `old_suite_run1.txt` | with the compiler's shared cache, which held their objects | that the sources link to these binaries, not that they compile to them |
| 2, `old_suite_run2.txt` | each with a cache of its own | that each build had a new cache; that it compiled into it, by what the script does and not by a line of the file |
| 3, `old_suite_run3.txt` | the same | the files in each cache: none before a build and 344 to 699 after it |

Since run 2 the script also asks git for every new file whatever its settings show (with `status.showUntrackedFiles=no` such a file was not seen, and the clone was removed with it), leaves the clone where git cannot tell, and tells why a step stopped, with what failed first and its exit code kept where the removal fails too. The machine of these runs has no such setting.

Since run 3 a clone whose commit was not checked out is left, whatever git would say of it, named on stderr and told by exit code 3. Before, it was removed without git being asked, and with it a file that a hook of the checkout had put there. No run came to that: each had its commit checked out. The script as it is now has run on the repository that `tests/test_old_suite.py` makes up, and not on the old branch.

**A stand-in in the place of the old engine** (`tests/mana_stand_in.py`): the benchmarks of the mana engine and the parts of the adapter that the goldfish's share with them are tested here with neither the engine at `867d9008` nor a binary of it. The stand-in's decks are made up, of 40 lands and 59 spells, 57 of them different, and played by today's engine; broodfire-hatchery's has 15 lands that enter tapped where the two others' have 10, so that no two decks have the same records. Its program answers a request as a binary does. It plays by the deck's id (one of the three) and colours, its lands (what each makes, its types, tapped or untapped), the commander's cost, the payoffs, the figures, the cards, the decklist, and each chunk's games and seed.

**What the stand-in refuses**, with exit code 2 and a message that names it: rules other than five lands at most, one search a turn and searches that are no spells; a land with a `rank` other than 0 or that is `castable`; another way for a land to enter; a rock, a search, a mana creature, a deck that casts its commander; the mode `per_game`; deals that are given; a deck's id that is none of the three; a key more or less than the contract has in the request, its deck, a land, its entry, a figure, a card, its back face, a chunk or its deals (a land, figure or card with no name is told by its place, from 0); and a name that two lands or two cards have. What today's engine refuses by a `ValueError` ends so too, in its words. Nothing else is looked for: a value of another type than the contract's can end the program in a Python error, with exit code 1, and of a figure that is there twice the second counts. At first a land, figure or card with no name ended so, with a `KeyError`; the keys of a back face were not looked at; and of two lands or two cards of one name the second counted. At first, too, it read none of the rules, the rank, `castable`, the mode and the kind of deal, and a request with `most_lands` at 4 played the same games.

What these tests expect was at first asked of the stand-in itself: the sha1 of its own file, its own records a second time, a deck that it knew by its id. Now it is written in the tests, off `stand_in_records_catchup_run2.txt`, whose script (`goldfish_catchup_scripts/stand_in_records.py`) has the decks and the seeds again and plays them on `scripts/mana_engine_lib.py`, without the stand-in, the adapter or a benchmark. The script was edited after its first kept output, `_run1.txt`: it has broodfire-hatchery's lands apart, and the records of 200 games of five declarations. Of run 1 only broodfire-hatchery's value has changed.

| | Held to a value from elsewhere, written in the test but where it is said | About the harness's own work alone |
|---|---|---|
| `test_bench.py` | each label's sha1; the sha256 of Python's and of the binary's records of 32 games, the baseline's too; the libraries dealt in 160 games; the whole request that a side sends for zada-hedron-grinder's made-up deck, all 99 places of the decklist and every field of its 59 cards, against one put together in the test from the deck's list of spells and the repository's card data, without the adapter; the sha256 of the stand-in's records of 200 games of that request and of it with a land that enters otherwise, a dearer commander, another figure and fewer payoffs; what the stand-in says of nineteen requests that it refuses. The five declarations and the nineteen refusals go through the stand-in's own command line | the order of the binaries in the report and of the samples, ratios, positions, bounds of time and memory, what is refused and what is written; that each declaration written down for the stand-in has the colours, the commander's cost, the payoffs, the figures and the names of the lands of the deck made up under its id |
| `test_compare_stages.py` | stage 1's sha1; the sha256 of the records of 320 games of each deck, no two alike | the order, ratios, intervals and verdicts, whose numbers are written there as they were on the old branch |
| `test_compare_layouts.py` | nothing of the stand-in's | threads, sums over processes, the curve, memory |
| `test_wire.py` | the text of a whole request with a part of each kind, from a `wire.Request` made by hand in the contract's words; the card that an entry of the card data becomes | which cards a request has, what is refused and how an answer is read, from values in the test |
| `test_stages.py` | the sha1 of each binary of the record, which its table has | that no other binary is started |

They are values of today's engine: when its records change, the script is run again and the change explained. What stays at the old branch's head needs one or the other: how `wire.deck_of` carries a declaration, which reads `rules` and a land's `rank` (`adapter/wire.py`), and what a binary plays and refuses. Here the stand-in's `carried` is put in the place of `deck_of` for the benchmarks' tests, those of the binaries' tables and two of `test_wire.py` (the command line, and which cards a request has): each goes through `build_request`, which calls it, and no deck of today's engine has what it reads. `carried` is fixed data: three declarations written out in `tests/mana_stand_in.py` (`CARRIED`), one for each deck's id, and a look-up that refuses any other id. So no test on this branch says anything of how `deck_of` converts a whole declaration: that is tested at the old branch's head. What `deck_of` refuses is tested here on the function itself, and how an entry, a rock and a search are converted on the functions that it calls for them (`test_wire.py`).

**What the tests that fail on a violating case are**: the edits above; the refusals of `tests/test_goldfish_tables.py`, each on a set-up that holds the one thing refused; and `tests/test_goldfish_schema.py`, which puts wrong values at every path that version 2 declares, in two set-ups, since no deck may have both a limited mana or a commander who copies and a tutor for the next draw.

**A check that was wrong at first.** That a part of a game numbers its sources from 0 was first held by asking that the part's first question be of source 0, and a valid game of zada-hedron-grinder failed it: a game may first ask of a pool with no mana in it (inferred from what took the check's place; that run's output was deleted and is not kept). What took its place let such a question pass and looked no further. Now a part's trace is read line by line (`tests/test_goldfish_reference.py`, `sources_seen`): the sources of the pools' mana are numbered 0, 1, 2 and so on in the order that they are first seen in, and each number in TAPPED and TAPPING is that of a source seen by then. That is done for both parts of 40 games a deck, among which, in the part after the mulligan, there are some that first ask of a pool with no source and some that first ask of one that has one; both are asserted, and that TAPPED or TAPPING holds a source somewhere. That two sources do not have one number no trace can show by itself: a pool of two Plains that are alike, made by hand, has the numbers 0 and 1 (`test_two_sources_of_one_colour_in_a_pool_have_two_numbers`).

**Names in the files.** What stands for a folder of the machine or its user: `~`, the home folder; `TMP` or `$TMP`, the user's temporary folder; `USER`, in the name of pytest's folder there; `PYTHON`, the temporary folder of the interpreter that `uv` makes for a run; `...`, in the edits' files, the copy of the harness that the edit was made in, and what pytest itself leaves out; `TREE` and `WORK`, in the old suite's files, the clone and the folder that holds it. Written by the scripts themselves but in these, where it was done by hand: `PYTHON` in `goldfish_reference_catchup_run1.txt` and `_run2.txt`, `goldfish_tables_catchup_run1.txt` and `goldfish_replayed_catchup_run1.txt`; `PYTHON` and `TMP` in `mutations_goldfish_catchup_run1.txt` and `_run2.txt`, some of them on a path that was cut short; `TMP` and `USER` in `goldfish_tests_catchup_run1.txt`, and `USER` in the second of the edits' files.

**The bounds of the benchmarks' samples.** A first run with coverage (`goldfish_tests_catchup_run1.txt`, 03:26 to 03:43 UTC, load 10.6 before, 10.7 after) ended with 1 failure and 884 passed in 1038 s: 1.66 s of CPU time where a sample is held to one second. The stand-in's first answer to a request is made by Python, and it was made in the sample. A second (`goldfish_tests_catchup_run2.txt`, 03:50 to 04:06 UTC, load 4.7 before, 4.6 after; 885 passed) ran with wider bounds. Since then each request is asked once before the run whose samples are read, and every sample, a warm-up's too, is held to the bounds of the old branch:

| Where | What is held again, as it was |
|---|---|
| `tests/test_goldfish_pairs.py`, every deck with its control | CPU time under 1 s, memory from 1 to 20 MiB, 10^7 to 10^10 instructions, of every sample |
| `tests/test_goldfish_answers.py`, figures against records | memory under 20 MiB, of every sample |
| `tests/test_goldfish_bench.py`, every side in turn | the binary's memory under the driver's; of its processes together over 1 MiB each, where the stand-in was held to Python's 20 |
| `tests/test_compare_stages.py`, every deck with its control | the whole test, `cycles < instructions < 10^10` in it |
| `tests/test_compare_layouts.py`, `tests/test_bench.py`, `tests/test_stages.py` | their tests of a run, which were not on this branch |

**Limits**
- The comparisons of 10,000 games a deck (with `main`'s committed sections, with `ee8b2b74`, with `c68189dd` and the tutors off, with what the payment search remembers and without, and from the tables) were run before the last edits of `adapter/goldfish_schema.py` (the arguments of a refusal), `adapter/goldfish_tables.py` (the comparison of the mulligan's profiles with the game's), `adapter/run.py` (how a pool makes a `BloodError` again, and a message) and `bench/goldfish_recorded.py` (the reader of `--against`). Those edits are in what refuses and what tells a fault: of a set-up that is taken they change nothing. Those that are tests of this branch (`main`'s sections, against an export made then and there, what the search remembers, and the tables) the later code has passed at 320 games a deck, in the last run of them all; the comparisons with the two commits it has not made again.
- No Blood binary has read a request of version 2. That a port can count and number as the trace's docstring says is shown by the stand-in alone, which is Python.
- The work of a mulligan is counted as the exporter does it. Its sources are numbered line by line (`OpeningLine`): a copied line has sources of its own, which step 6 has to give the port.
- `everyCreatureType` is not carried: it is read beside a limited mana alone, and the two are refused together.
- A change inside `DECKS` by one of the exporter's tests is not seen by the inventory, whose copy of it never equals it: another `DECKS` in its place is.

### Step 3, in Blood: who a payment is for, the order of lands, the find that costs no life

2027-01-02, on `5b074496` and the change that this section comes with. Checked on games dealt from after Python's mulligan, by the exporter without the tutors for the next draw (`without_top_tutors`). Nothing was timed; the times and loads below are those that the files record. Decks in the order anvil-chorus, zada-hedron-grinder, broodfire-hatchery.

**What was built** (each abstraction with its place):

| | What | Where |
|---|---|---|
| Version 2, read whole | `VERSION` 2; per card `placed_as_colourless`, `pays_life`, `mulligan_source`; `mulligan_lands`, `mulligan_source_lands`, `limited_mana`, `top_tutors`; a game's `mulligan`, which is `null` of a game that is dealt | `goldfish/wire.blood`, `tables.blood` (`LimitedMana`), `record.blood` |
| Who is paid for | `Payer`: `Nobody`, `Ability` or `Spell { card }`, an argument of `Pool.can_cast` and `Pool.pay`, so no call can leave it out. Today it goes into the trace alone: the mana that depends on it comes with step 4 | `goldfish/pool.blood`; counted in `Game.paying_for` (`game.blood`) |
| The order of lands | `LandPlace`, whose fields are compared in the order that they are declared in: usable, new colours, costs no life (of a land that is found), a real land, our colours, kinds of mana, the card. For the land drop and for what a fetch land finds. The old order, `LandScore`, stays beside it for the lands that spells and abilities find, as in the exporter | `goldfish/board.blood` |
| What is not played yet | `Unplayed`, the list of what is refused for it: a mulligan (step 6), a tutor for the next draw (step 5), mana for one kind of spell (step 4). A step takes its entry out. One rule more of step 4 is played as before and not refused (For step 4's build, below) | `goldfish/unplayed.blood` |
| The counts of version 2 | 55. `allocate` is counted where a payment is made and not where a cost is only asked about; `any_payment` once the pool has as much mana as the cost; `land_ranks`, `land_place`, `colours_out`, `paying_for` | `goldfish/trace.blood`, `pool.blood` |
| The early exit in the lines' costs | a line of which a missing piece has no card in the hand that could bring it, wherever the piece is, is left before its haste sources and its pieces' zones are looked at (`ComboLine.can_be_supplied`), where the exporter leaves it | `goldfish/lines.blood` |
| The labels of the steps | `STEPS`, a table of its own beside `STAGES`: no benchmark takes a label of it | `adapter/goldfish_run.py` |
| Gone | the old mulligan's three functions. They play rules that are `main`'s no more, and step 6 writes today's | `goldfish/game.blood` |

**The check** (`bench/goldfish_step3.py`, the export's 10,000 games a deck, `goldfish_catchup_step3_run2.txt`, 09:01 to 09:01 UTC, load 26.1 before, 20.6 after). Each chunk is first held to the record of step 2, and the games with a mana for one kind of spell that Python finds in it to those that the record names, by number. Of each other game the record, the number and digest of its questions and 54 of the 55 counts are equal to Python's; the 55th, the tries of a search (`match`), is held to be no more.

| | Games | Equal: records, questions, counts | Refused, each one that the record names | Tries, of Python's with nothing remembered | Fewer tries in |
|---|---|---|---|---|---|
| anvil-chorus | 10,000 | 10,000 | 0 | 305,637 of 305,637, 100.0% | 0 games |
| zada-hedron-grinder | 10,000 | 8,064 | 1,936 | 347,020 of 347,020, 100.0% | 0 games |
| broodfire-hatchery | 10,000 | 10,000 | 0 | 527,817 of 582,333, 90.6% | 5,090 games |

Python now stops where the port did: whether a cost is payable takes it one try, and a payment from a pool with no creature that could attack no second one. What is left is the choice of attackers, where the port ends with the first that pays (Tries of the search that the port leaves out). That makes the numbers inferred in step 2 (30.6 / 43.0 / 52.9 a game) those of the binary on anvil-chorus and broodfire-hatchery: 30.6 and 52.8, without the mulligan's.

**Two faults of the check, mended after run 2**, neither of which its numbers rest on. (1) It took a chunk for the beginning of a longer one, and compared none of its five hashes, whenever its number of games was not the record's; so a record that said 624 games for 625 had its hashes passed over, and a limited game numbered past the chunk's last was filtered out. Now the record's chunks have to be the export's own, each by its seed and its number of games, as `goldfish_reference.export_chunks` lays them out, and no limited game may be past its chunk's last, or the check stops before a game is played (`told_by`); and only a chunk of fewer games than the record's is the beginning of one (`held`). The record of step 2 is right in all of this. (2) `--games 1` ended in a division by zero: zada-hedron-grinder's first game is a limited one, so none is played by both, and there are no tries to compare. It says "no ratio" now. And a game that differs is told by its number in the chunk, where it was its place among the games compared, which leaves out the limited ones. Run 3 (`goldfish_catchup_step3_run3.txt`, 10:07 to 10:08 UTC, load 25.7 before, 20.3 after) is the check with these two mended, on the same binary: the numbers of the table again.

**What the check and its tests said too little of, mended after run 3**, and none of it changes a number. (1) The tests read the record as JSON and not through `told_by`, and paired its chunks with the export's only as far as the shorter list went: with a first chunk of 626 games and no right hash the 625 asked for passed for the beginning of it, and without the last chunk 9,375 games were played. Both test files now take it from `recorded_chunks` (`tests/goldfish_records.py`), which reads it by `told_by` and pairs strictly. (2) The check did not say when it compares no hash. A hash is of all the games of a chunk, and fewer than 10,000 games are spread over the 16 chunks: `--games 9999` is fifteen whole chunks and the beginning of one, `--games 700` twelve of 44 games and four of 43, so no hash at all. Each deck's line now counts both kinds. (3) The games with a mana for one kind of spell in a pool of their mulligan (`limited_mulligan`) were held to be in their chunk, and not compared. They are compared now, also where the beginning alone of a chunk is played, as far as that goes: the record has 10 of zada-hedron-grinder and none of the two others. (4) A limited game that the binary refuses otherwise than expected ended the check with the binary's own words alone; the deck and the game's number stand before them now. Run 4 (`goldfish_catchup_step3_run4.txt`, 10:44 to 10:45 UTC, load 3.9 before, 5.8 after) is the check as it is now: the numbers of the table again, each deck's 16 chunks whole.

Run 1 (`goldfish_catchup_step3_run1.txt`, 08:41 to 08:41 UTC, load 4.0 before, 6.0 after) is the same check on the binary before this one, sha1 `8fa24c7e`, with the same numbers. Its source is kept as a patch on `goldfish/` at `5b074496`, `goldfish_catchup_step3_scripts/run1_binary.patch`: put on that commit's files and built by the label's flags it gives that sha1 again (`goldfish_catchup_step3_run1_rebuild.txt`, the commands and what they said). That binary refused a game with such a mana only once it was over (below), and that version of the check did not hold the list of refused games to the record's: its 1,936 were those that Python found as it played.

**The label**: `rules-1`, `--lto thin`, sha1 `750d6b506f6ac950cf573d1a1bbf3bcd74157026`, built from the working tree. A copy of the source in another folder gives the same file. Its commit is `1a6caa6b`: built again from that commit, off `git archive` in an empty folder, it has the same sha1, and the commit after it writes the hash in `STEPS`, as for the labels before (`README.md`, Its binaries).

**Mana for one kind of spell is refused where it would come into the pool.** `Pool.refresh` is the one place where a permanent's mana comes into a pool, and it fails there, before the mana is in and before any question could take it (`goldfish/pool.blood`); every function that reads the board for the pool hands the refusal on. At first the mana went in as if it paid for anything, the game was played to its end and was refused then. The run then ends with exit code 2 and the refusal as its last line, and nothing on stdout: neither that game nor one played before it in the request is told. So the check asks for each such game alone. It is refused there and not at set-up, so that the 8,064 other games of the deck can be played. By hand: a game with a Cavern of Souls in the library, and one with it on the battlefield and tapped for the one turn there is, are played as Python plays them; with one turn more, or with the Cavern untapped, they are refused, and Python's own trace has the limited mana in exactly those.

**Six counters are written as 0** (`NOT_TAKEN` in `goldfish/trace.blood`). None is a guess: what each counts cannot happen in a game that the binary plays, and Python's count is 0 in every game of the check, which compares them.

| Counter | Why it is 0 here | What the binary does where it would not be |
|---|---|---|
| `should_goldfish_mulligan`, `castable_sources`, `opening_turn`, `opening_casts` | they count the mulligan's work, and a game that is dealt begins after it; Python's sums over the part after the mulligan are 0 for each deck (`goldfish_recorded_catchup_run1.json`) | a seed or a game's libraries: refused, `Unplayed.Mulligan` |
| `mana_left_over`, `top_tutor_choice` | no tutor for the next draw in the tables; Python's sums without those tutors are 0, and 10,297 and 6,183 on anvil-chorus and 8,490 and 4,744 on broodfire-hatchery with them | a request whose `top_tutors` has an entry: refused before a game, `Unplayed.TopTutors` |

**The source test's counts.** `tests/test_goldfish_source.py` counts how often some names are in the source, so that an id made of a number or a change of the library somewhere else is seen. Eight of its numbers changed, each by code that is where the test wants it:

| Name, file | Old | New | What accounts for it |
|---|---|---|---|
| `raw`, `ids` | 13 | 14 | `CardId.number`, by which the trace writes who is paid for. It reads an id and makes none. Since it gives any file a card's number, the test now also holds who asks for one: the trace alone |
| `card_at`, `tables` | 21 | 23 | the card of a limited mana; that of a tutor for the next draw |
| `cards_at`, `tables` | 10 | 11 | what such a tutor finds |
| `card_set`, `tables` | 21 | 24 | the spells of a limited mana; the two lists of the mulligan's lands |
| `numbers`, `tables` | 87 | 93 | the argument of these six |
| a field of the library, `library` | 17 | 19 | the loop of `Library.take_card`, which takes the copy that Python's `remove` takes |
| `Library`, `library` | 20 | 22 | its declaration |
| one taken to be changed, `library` | 6 | 7 | the same |

No number for a file that must not have the name changed.

**Every early exit, beside today's Python** (`goldfish_catchup_scripts/exits.py`, its list `goldfish_exits_catchup_step3_run2.txt`): 233 places and 160 loops, each with its verdict: at 139 Python stops too, 60 pass nothing over, 24 ask the same by another structure, 7 differ in a search that nothing counts, 2 leave something out, and at 1 Python goes on with tries that are counted. The list of `sets-1` stays as it was, with the lines of the old exporter. In the new one each verdict has the line of today's, found by the text of the line, and read anew where that text has changed. One had another line than its own in run 1's list: where `Game.discard` stops at the first copy stood line 7388, `hand.remove(card)` of the mulligan's bottoming, which the port no longer has; it is 10150, `hand.remove(land_name)`, for the land drop and 11285, `hand.remove(chosen)`, for a spell. The others were then looked up again: each stands in a function that a game calls after its mulligan, and all but one, 5984, run in the first 60 games of the three decks (raw output not kept). What is new: a land alone in the hand is put in no order (Python: fewer than two names); a card's other copies are passed over, in the hand and in the library (Python: names once, and a set); the exit of the lines' costs, at the same place as Python's; `LandSearch.may_take`, which is in `board.blood` since, so that the list sees it. One verdict is another: a payment with no creature that could attack ended with the try just made where Python tried on, and now Python stops there too.

**Violating cases** (`goldfish_catchup_step3_scripts/mutate_blood.py`, `mutations_goldfish_catchup_step3_run4.txt`, 10:45 to 10:47 UTC, load 5.5 before, 25.6 after): 111 of 111 edits fail the test named for them at an assertion of it, and under no edit each of those tests passes. 72 are of the Blood source, 34 of the check, one of the table of labels and four of the tests: their reader of the record, and two of the games of two terms. Run 3 (`_run3.txt`, 10:06 to 10:07 UTC) had 100, and the script was changed after it; the 11 came with what was mended after the check's run 3. After run 4 `places_beside_first` was changed to take its context without `playing_from`, which puts functions of its own in the place of two of the exporter's; the nine edits whose test it serves were made again (`_run5.txt`, 11:12 UTC, load 5.6 before, 10.6 after): 9 of 9. An edit of the source is built by the label's flags in a copy of the package.

*The order of lands, two terms at a time.* Each of these edits puts two terms that stand beside each other the other way round, and is caught by a game in which the two lands differ in these two terms and in the name alone, which the test holds on Python's own places (`test_two_terms_of_the_order_beside_each_other`). It asks for them as the exporter does, and replaces no function of it: `land_ranks` for the hand, `crack_target` and `LandPlace.found` for a find, on a board on which `drop_land` has put FIRST. FIRST (4 mana) is out on turn 1; on turn 2 LOW (1) has to come before HIGH (2).

| The two terms | The game: LOW, and HIGH |
|---|---|
| usable, new colours | in the hand, FIRST makes W or G: LOW untapped, W or G; HIGH tapped, W or R |
| new colours, no life | found, FIRST W, G or {C}: LOW W or R, for life; HIGH W or G |
| new colours, a real land | in the hand, FIRST W or G: LOW a spell // land card, W or R; HIGH a land, W or G |
| no life, our colours | found, FIRST W, R or G: LOW W or {C}; HIGH W or R, for life |
| a real land, our colours | in the hand, FIRST W or G: LOW a land, R or {C}; HIGH a spell // land card, W or R |
| our colours, kinds | in the hand, FIRST W or G: LOW W or G; HIGH W, R or G, placed as colourless |
| kinds, the name | in the hand, FIRST W or G: LOW W or {C}; HIGH W |

No life and a real land have no such game: the first is the same of every land in a hand, and a land that is found always has a land on its front. So each of the two stands beside the new colours before it and our colours after it. In run 1 the edit "the new colours after the real land" put them behind the life too, and its game had two real lands, so the life alone caught it; and of the other five, three were caught by games in which more than two terms differed, and one moved the life behind three terms.

*What counts as caught.* The test's own assertion, or a binary that traps, which is exit code 101 and no other. A built binary that ends with any code but 0, 2 and 101 is an error of the run, wherever the test then fails, and ends the script with 1; before, every code but 2 counted as a trap. No edit of run 1 rested on that: each of its 88 failed at an assertion. Run 2 (`_run2.txt`, 10:04 to 10:06 UTC) ended with 1: one edit made the check raise, where the test asserts, and was written otherwise. Made by hand, with their output and exit codes (`mutations_goldfish_catchup_step3_hand_made_run1.txt`): found wrong are an edit that does not build, one that changes nothing, a title that there is not, one where the test's set-up fails, one where the binary refuses what is right, and two binaries that end with exit 1, one of them where an assertion looks at the code; found right is a binary that traps. These were made before the script's last edit, which added edits and changed the texts of others, and were not repeated.

Written or changed because an edit passed, or failed otherwise than at an assertion: the cases for a land that makes no mana, for one that makes another's colours alone and for the colours before the kinds, each of which the name decided the same way; a land of the hand that costs life; a fetch land with nothing to find beside a spell // land card that enters tapped; that a game with the Cavern tapped is not refused; that the binary is not asked where the record is of other games.

**The tests** (320 games a deck, with coverage, `goldfish_tests_catchup_step3_run4.txt`, 10:47 to 11:07 UTC, load 17.3 before, 4.2 after): 1233 passed in 1191 s. The goldfish's files: 2,806 statements of 18 files, 12 not covered, 99.6%; the least `bench/goldfish_step3.py`, `bench/goldfish_pairs.py` and `adapter/goldfish_trace.py`, 97% each; of the first the lines left out run in a process of a pool or as the command line. The others as in Step 2: 1,320 statements of 10 files, 8 not covered, 99.4%. No file is under 95%. `tests/test_goldfish_blood.py` was changed after it in `places_beside_first`, and comments of two files of `adapter/`; it and `tests/test_goldfish_step3.py` were run again at 320 games: 106 passed in 56 s (raw output not kept).

Run 3 (`_run3.txt`, 10:08 to 10:28 UTC, load 20.3 before, 3.2 after) was before the check and its tests were mended for the second time: 1226 passed in 1205 s.

Run 2 (`_run2.txt`, 09:25 to 09:45 UTC, load 3.6 before, 3.5 after) was before the check was mended and the seven games of two terms of the order were written: 1205 passed in 1180 s.

Run 1 (`_run1.txt`, 09:05 to 09:25 UTC) ended with 1 failure and 1204 passed: a comment of `adapter/goldfish_figures.py` quotes the statement of the port by which a land that is found enters after the fetch land has left, and that statement is written otherwise since this step. The rule was read again and holds (`Game.play_land`: the one that leaves and the one that enters stand in the same block); the quotation is today's. Nothing else was changed between runs 1 and 2.

**Departures**
- *The mulligan's old functions are gone*, two steps before today's are written. `Library.put_under`, `Dealer.shuffled` and `Dealer.check_used`, which step 6 needs, stay and are called by nothing.
- *`rules-1` is in no stage table*, since a label of `STAGES` that reads version 2 is one that the benchmarks would time.

**Not shown by this step**
- Mana that leaves a source and returns is counted as before, and not refused: the next paragraph and the next section.
- Mana for one kind of spell, tutors for the next draw and the mulligan: refused.
- What the binary makes of fields that it reads and holds to be of the deck's cards, and that nothing uses yet: a right value read into the wrong place would not be seen. The tests see that none can be left out or name a card that is not there. What is in `limited_mana`, its `spells` and `others`, step 4 will use, and its games of zada-hedron-grinder with a Cavern of Souls are the first to show a misreading; `mulligan_source`, `mulligan_lands` and `mulligan_source_lands` step 6 will, with the first games dealt from before their mulligans.
- No deck drawn at random was played: those come with step 4.

**Decided: how mana added is counted for each source stays as it is in `rules-1`.** Python counts what a source has against the most that it was ever credited with, the binary against what is in the pool now. The plan gives this to step 4 (`roadmap.md`, "Mana that pays one kind of spell only, and mana added counted by its source"). The binary does not refuse a game that needs it, since to tell such a game takes the accounting itself. `rules-1` is a label of `STEPS`: no benchmark takes it. `for_step_4.py`, which shows the difference, is step 4's first failing case.

**For step 4's build**
1. *Take today's accounting of a source's mana, or refuse what needs it.* Python adds to `availableMana` what a source has in the pool beyond the most that it was ever credited with (exporter, `credited`); the binary adds what it has beyond what is in the pool now (`Pool.refresh`), the old rule. So each time that a source's mana leaves and comes back the binary adds it again. No game of the check shows it: `availableMana` is one of the fields of each record that it compares, and all 28,064 are equal; of the 1,936 refused games nothing is known. In tables that the adapter takes it does happen: with a commander of broodfire-hatchery who makes {R} too and is untapped again, 10 of 300 games say one more `availableMana` on some turn, with no refusal (`goldfish_catchup_step3_scripts/for_step_4.py`, `goldfish_for_step_4_catchup_step3_run2.txt`, 10:44 UTC, load 3.9; `_run1.txt`, which names no time or load, says the same).
2. *Correct the comment at the head of `unplayed.blood`*, "This is the one list of them": the rule above is not in it.
3. *Correct the comment at the head of `ids.blood`*, "an id's number stays in here": `CardId.number` hands it out, to the trace alone (`test_a_number_becomes_an_id_in_one_place`).
4. *Refuse in Blood what the adapter alone refuses of `limited_mana`*: an empty text in `others`, which the binary reads as a mana of no colour, and two entries for one card, of which it keeps the last (the same script: the binary plays both requests, the adapter refuses both).

The binary of this step stays as it was checked, so none of these is made in it.

**Names in the files**: as in Step 2. `TMP` or `$TMP` is the user's temporary folder, `...` in the edits' file the copy that the edit was made in, and what pytest leaves out.
