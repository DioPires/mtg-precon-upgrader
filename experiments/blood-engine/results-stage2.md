# Results of stage 2: the goldfish

The ledger of stage 2, in the form of `results.md`. Every measurement has a row or a table here with its raw file, or the words "raw output not kept". A results file is never overwritten: a new run gets a new file and new rows.

How to read it: medians, with the least and the most in brackets, unless a column says otherwise. CPU is user and system time. Load is the machine's one-minute load average (18 cores). Every run was made on the same shared, busy machine: an Apple M5 Pro, macOS 27.3, Python 3.13.13. Python's goldfish is `scripts/export_simulation_results.py` as at commit `4f11de5b`, unchanged at `6bc140d2`. Raw files are under `bench/results/`, unless a heading says otherwise. No Blood goldfish exists yet.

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
