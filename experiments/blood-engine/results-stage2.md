# Results of stage 2: the goldfish

The ledger of stage 2, in the form of `results.md`. Every measurement has a row or a table here with its raw file, or the words "raw output not kept". A results file is never overwritten: a new run gets a new file and new rows.

How to read it: medians, with the least and the most in brackets, unless a column says otherwise. CPU is user and system time. Load is the machine's one-minute load average (18 cores). Every run was made on the same shared machine, an Apple M5 Pro, macOS 27.3, Python 3.13.13. It was busy in most of them, and quiet in run 4 of the benchmark, whose figures are the ones to quote (load 6 to 20). Python's goldfish is `scripts/export_simulation_results.py` as at commit `4f11de5b`, unchanged at `6bc140d2`. Raw files are under `bench/results/`, unless a heading says otherwise. The Blood goldfish: step 1, at the end.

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

- Each game to what a game of these tables can be (`goldfish_wire.game_fault`), as every answer is.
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

**This departs from the plan's words**, "no work is removed before step 5". It rests on a reading of the owner's decision 3, put to the owner on 2026-12-30. The owner's answer: *pending*. If the answer is that the plan's words hold, the passes below are to be written in and run 4's figures taken again; if the policy holds, this paragraph records it.

The passes known to be left out or made together with others are below, with their size. **The list is not claimed to be complete.** What `anvil-2` restored (the table above) stays restored. Steps a game, a step being one element of a pass, from `goldfish_lines_run1.txt`:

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

Raw: `goldfish_compare_run4` (`.json` holds every sample), 01:36:13 to 01:45:58 UTC. The same benchmark as run 2 but for the memory of the pool's processes, read as each ends: 10,000 games in 16 chunks, four sides in turn, a warm-up round left out, n = 10 a side and layout. **The machine was quiet**: load 6 as it began, 6 to 15 before a sample on one core, 9 to 20 with 16 processes, on 18 cores. On one core wall time is 2% above CPU time.

Median (least to most); a multiple is pinned Python over the side, round by round, and the patched Python over it below that.

One core:

| | Python, pinned | Python, patched | Blood, its own shuffles | Blood, Python's games |
|---|---|---|---|---|
| Engine alone, CPU s | 21.55 (19.52 to 29.34) | 14.46 (12.12 to 16.30) | 0.161 (0.148 to 0.170) | 0.201 (0.181 to 0.216) |
| over pinned | | 1.49x (1.35x to 1.89x) | **135x (129x to 178x)** | 107x (98x to 144x) |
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

Of run 4, on a quiet machine; less CPU time, by the median of ten pairs:

| | Over pinned Python | Over patched Python |
|---|---|---|
| **The engine on the same games** (Python's own libraries, read from the request), one core | **107x** | **72x** |
| the same, 16 processes | 115x | 79x |
| The engine as an export would run it (its own shuffles: other games off the same seeds), one core | 135x | 92x |
| the same, 16 processes | 136x | 93x |
| End to end as an export would run it, one core | 26x | 17x |
| the same, 16 processes | 23x | 16x |

- **Like for like is the first row.** The second kind is not lighter games: they have 1.1% more payment questions and 0.1% to 0.8% more of the other three counts (`goldfish_counts_run1.txt`: 59.2 questions a game against 58.5), and the games themselves take the same time (0.155 s of wall time against 0.158). The difference is 4.6 MB of libraries that the first kind reads.
- All of it is for the port under the policy above, which leaves out some of Python's bookkeeping: repeating that would cost some 10% more CPU time by an estimate from stand-ins, not by a measurement.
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
