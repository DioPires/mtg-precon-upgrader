# Blood port of the mana engine, and of the goldfish for three decks

## What this is

The run-time path of `scripts/mana_engine_lib.py` at commit `867d9008`, ported line for line to Blood 0.0.26 for three decks: anvil-chorus, zada-hedron-grinder and broodfire-hatchery. Names stay the keys, as in Python. Contract: `adapter/wire.py`. Each file in `engine/` holds the part of the Python module it is named after. `engine-1b/` is the same engine written for Blood, change by change (stage 1b): today its games hold and read cards as numbers, keep their lists from one game to the next, pay for a card without making any, and are recorded in arrays, and one process can play a request's chunks on several threads. It is an experiment that measures the difference in run time: nothing outside this folder uses it, and the exporter still calls Python. Every measured figure, by stage, with its raw file: [`results.md`](results.md), and [`results-stage2.md`](results-stage2.md) for stage 2. What follows: [`roadmap.md`](roadmap.md).

Stage 2 ports another simulator, the goldfish. Of it this folder holds the harness, in Python, and the Blood goldfish of the three decks, the whole game of each on one binary (`goldfish/`): Stage 2: the harness of the goldfish, and Stage 2: the Blood goldfish, below. Everything else in this file is about the mana engine, unless it says otherwise.

### This branch, and the record

The goldfish on `main` has changed since the exporter that the Blood goldfish was ported from, and the port is being brought up to it ("the catch-up": `roadmap.md`). The branch of this file, `worktree-blood-engine-2`, is cut from `main` at `9c17ef8b`. The branch `worktree-blood-engine` is the record: it is kept for good, its head is `2134abe2`, and every commit that a stage table or a ledger names is its. So two things in this folder are of two times:

- **A record, left as it stands**: stage 1 and the twenty labelled binaries, their source (`engine/`, `engine-1b/`, and `goldfish/` as it is at each label's commit), the ledgers' parts before "The catch-up", their raw files and the scripts beside those. They play the rules of the exporter and the engine at commit `867d9008`, which are not in this checkout's `scripts/`. What this file says of them, Build and run to Limits but where it names the catch-up, was written on that branch and is true there.
- **Of today**: the goldfish's harness in Python (`adapter/goldfish_*.py`, `bench/goldfish_*.py`), which reads the exporter of this checkout and speaks version 2 of the contract; and `goldfish/`, which since step 3 reads that version and plays a part of today's rules. Its binaries are those of the catch-up's steps (`goldfish_run.STEPS`, The binaries of the catch-up's steps, below). No binary plays the whole of them yet: the thirteen of the record refuse every request of version 2, and the benchmarks take neither their labels (`goldfish_run.OF_VERSION_1`) nor those of a step.

**The tests are of three kinds**, and where each runs depends on what it needs:

| Kind | Which | Where they run |
|---|---|---|
| (i) They need the engine or the exporter at commit `867d9008`, by which a binary of the record is judged | `test_chunk_schedule.py`, `test_numbered_cards.py`, `test_parity.py`, `test_paying.py`, `test_record_arrays.py`, `test_refusals.py`, `test_same_records.py`, `test_seeded.py`, `test_shadow.py`, `test_storage_between_games.py`, and of `test_wire.py` how a whole declaration is carried and what the binary refuses | At the head of the old branch, by `bench/old_suite.py`, with every other test as it was there: 17,130 passed on the twenty binaries, each built from its own commit and from nothing to its recorded sha1 (`bench/results/old_suite_run3.txt`) |
| (ii) They hold the harness of the goldfish to today's Python | `test_goldfish_reference.py`, `test_goldfish_tables.py`, `test_goldfish_schema.py`, `test_goldfish_wire.py`, `test_goldfish_figures.py`, `test_goldfish_replayed.py`, `test_goldfish_bench.py`, `test_goldfish_pairs.py`, `test_goldfish_answers.py`, `test_goldfish_recorded.py`; and since step 3 `test_goldfish_blood.py`, the binary of the last step beside Python, and `test_goldfish_step3.py`, that step's check | Here. The last two need the built file of `rules-1`. Where another needs a binary, a stand-in plays in its place, Python from the request's tables (`goldfish_stand_in.py`, `goldfish_labels.py`) |
| (iii) They need neither: the benchmarks and what the adapter checks by itself, the sha1 of each binary of the record, and what is read off a source | `test_bench.py`, `test_compare_stages.py`, `test_compare_layouts.py`, `test_stages.py`, `test_wire.py`, `test_goldfish_source.py`, `test_old_suite.py` | Here. In the place of the mana engine's decks and binaries a stand-in plays a deck made up for it (`mana_stand_in.py`); what it must give is written in the tests, not asked of it. `test_stages.py` and the memory's part of `test_compare_layouts.py` start the built files, which git ignores |

**What holds a goldfish binary to Python's games returns with the steps that can pass it.** Step 3's are back. The others are not in this branch's suite; at the old branch's head all of them run on the thirteen goldfish binaries of the record:

| Return | What, as it stands at the old branch's head |
|---|---|
| with step 3: **back, 2027-01-02** | `test_goldfish_blood.py`, the part that compares each game with Python's: games dealt from after their mulligans, without the tutors for the next draw; all of anvil-chorus's and broodfire-hatchery's and zada-hedron-grinder's 8,064. Written anew for today's rules: the order of lands at each of its terms, who each payment is for, how many tries a search makes, and what is refused |
| with step 4 | the same on all of zada-hedron-grinder's; the decks drawn at random (`goldfish_decks.py`, a module that the tests share), dealt from after Python's mulligan |
| with step 5 | the games with the tutors for the next draw, random decks with such a tutor, and the games made by hand for it and for what stands beside it |
| with step 6 | the games from their libraries and from a seed, mulligans with them; random decks through the mulligan; the hands made for its search |
| with step 7 | the rest of `test_goldfish_blood.py`: every refusal, every game made by hand, the further games; and `test_goldfish_figures_blood.py`, the acceptance tests of an answer of figures and its audit |
| after step 7 | `test_goldfish_same_answers.py`, each label's answers beside those of the label before it, from the first label after the caught-up one on |

## Build and run

From the repository root (toolchain pinned to 0.0.26 in `engine/package.blood`; nothing is downloaded):

```bash
cd experiments/blood-engine/engine
BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0 ~/.blood/bin/blood check
BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0 ~/.blood/bin/blood lint
BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0 ~/.blood/bin/blood build -o ./mana-engine
```

`blood build` optimises by default. One request, from the repository root:

```bash
work=$(mktemp -d)
uv run python experiments/blood-engine/adapter/wire.py --deck anvil-chorus --chunk 0 --games 6250 --mode chunk --seeded > "$work/request.json"
experiments/blood-engine/engine/mana-engine < "$work/request.json" > "$work/response.json"
# The binary with threads plays a request's chunks on as many as it is told, one where it is told nothing.
BLOOD_THREADS=16 experiments/blood-engine/engine-1b/build/threads/mana-engine < "$work/request.json" > "$work/response.json"
```

stdout: the records. stderr: `chunk INDEX loop_ns NANOSECONDS` per chunk (wall time). Exit 0 played, 2 refused (stdout empty, reason on stderr's last line), 1 stdin or stdout failed, 101 an `assert`, a bounds check or an integer overflow stopped the program (stdout empty).

### What the binary checks of a request

Every request the binary is given is built by the adapter (the benchmark `bench/compare_stages.py` starts the binary itself, with a request the adapter built). The adapter checks part of it and passes the rest on (`adapter/wire.py`):

- **Checked before a request is built**: the declaration, by Python (`ManaDeck.__post_init__`) and then by the adapter, which refuses what the port does not play (`carried`, `entry_of`, `land_of`, `deck_of`); in the card data, a null for `cmc`, `colors` or `back_face` (`card_of`); recorded deals, each a permutation of the decklist (`given`).
- **Passed on as it stands**: the texts of the card data (`type_line`, `mana_cost`, `oracle_text`, `colors`, `layout`), and a decklist's card that has no entry in it. The binary refuses what Python refuses there, a missing type line at the start of a run and a cost once a game reads it (`adapter/wire.py`, "The binary's side"). Costs that add up to 2^64 it does not refuse; they stop it (the last point below). So a request that the adapter accepts can end in 101.

Of a request written by hand the binary refuses the mana, colours and written costs in the table of `results.md`, Change 4. What stays different, as seen on `payment` (`11f21cb3`, whose lines are the ones named) and not changed since:

- **Which fault is named.** Where a declaration holds several, the binary may name another than Python. After the colours, which both read first, it reads the figures' keys, then the commander's cost, the lands, the rocks and the creatures (`engine.blood:109`, `:185`, `:193` to `:212`), and refuses a land of several mana where it meets it. Python reads the commander's cost, the lands of one mana, those of several, the rocks, the creatures and last the figures (`mana_engine_lib.py:491`, `:504` to `:595`, `:632`). The adapter sends no declaration with a fault.
- **A message of more than one line.** A refusal quotes the request's text as it is, so a line break in it breaks the message, and stderr's last line is then only its end. The three decks' declarations cannot cause it: their colours, mana and costs hold letters, digits, braces and single blanks. Nor can any colours or cost that Python validates, which hold no line break. A `makes` could, by the next point.
- **Blanks between two mana.** The binary parts words at ASCII whitespace alone (space, tab, line feed, form feed, carriage return). Python's `split` also parts them at a vertical tab, U+001C to U+001F and Unicode's blanks, so it and the adapter read a `makes` with one of those, and the binary refuses it. No deck here writes one. A land's `types` and `finds` are parted the same way (`engine.blood:144`, `:149`) and nothing refuses there: with such a blank between two types Python reads two types and the binary one word, and the game is played (by reading; not run), so its record could differ. Parity on recorded deals would show it.
- **Costs of 2^64 and more.** A number that large in one symbol is refused, and symbols that add up to it stop the program (exit 101, `cost.blood:123`, `:139`); Python plays on. The largest number in the three decks' costs, cards included, is 10.

Since `records` one thing more is refused, for the sake of what the binary itself keeps and not of the request: a decklist whose cards make more than 65,535 mana together, every copy counted ("the decklist's cards make 65536 mana: this engine counts 65535 a turn at most", exit 2). It is checked at the start of each run of the simulation, before that run's first game: one run a chunk in the mode "chunk", of no games too, and one a game in "per_game". So in "per_game" the chunks of no games that stand before the first game have their timer lines first, as the chunks played before any refusal have, and a request that plays no game is not refused. Of several faults the first in this order is named: a land without an entry, a card without a type line, more than 256 names, too much mana, then what a game meets, such as a cost it reads (`engine.blood:457`, `:397`, `:398`, `:462`). A turn's figures are held in two bytes, and a turn counts each card's mana once at most. Python and the earlier binaries play such a deck (`tests/test_record_arrays.py`); the three decks' decklists make 42, 36 and 42 (anvil-chorus, zada-hedron-grinder, broodfire-hatchery; `bench/results/decklists_mana_run1.txt`).

### On several threads

Since `threads`; each rule with its test in `tests/test_chunk_schedule.py`, and the contract in `adapter/wire.py`, "The binary's side".

- **`BLOOD_THREADS`**: a whole number from 1 to 64 in decimal digits; not set, 1, so that whoever does not ask for threads gets what `records` does. Any other value, `0`, `04`, ` 4` and the empty text among them, is refused: exit 2, "BLOOD_THREADS is not a number from 1 to 64". Blood's own pool reads the same variable and takes such a value for one thread a processor, without a word. 64 is the most that the library function plays at once, whatever is asked for (measured: Threads, below).
- **stdout** is the same bytes on any number of threads, more than there are chunks too.
- **A chunk is one task**, in both modes: "per_game" plays a chunk's games one after another on one thread, a record each.
- **Refusals**: the lowest chunk's is told, whichever was met first. stderr holds the timer lines of the chunks before it, then the message, and none of a later chunk, though on several threads the later ones have been played.
- **Timer lines** are written after the last chunk has ended, in the chunks' order; on one thread as each chunk ends. The times of chunks that play at once overlap, so their sum is no time that passed. The land checks and the tables (`Board` in `engine.blood`, an abstraction that this change adds), made once for the request, are in none of them: 70, 66 and 82 microseconds, once (anvil-chorus, zada-hedron-grinder, broodfire-hatchery). The plan had them inside a chunk's timer; the owner accepted the departure on 2026-12-29. For `threads` the figure "loop, one core" of `bench/compare.py` leaves them out; every other figure is of whole processes and counts them (the list: `results.md`, Change 6).
- **A program that stops** (101) in one thread ends the process: stdout is empty, stderr holds what the program says and no timer line. On one thread the lines of the chunks before it stand first.
- **The one difference that the number of threads makes to the exit**: a chunk that would stop the program behind one that is refused. One thread never comes to it (2); several play it (101). The adapter accepts such a request: a cost `{2/W}` read in chunk 0, and `{18446744073709551615}{1}` in chunk 1, both in the card data. The three decks' cards hold neither.

## Labelled binaries

`STAGES` in `adapter/run.py` lists every binary of the mana engine that the tests and benchmarks can run (the goldfish's has a table of its own: Stage 2: the Blood goldfish, below): label, the commit it is built from, the source folder in that commit, the build flags, the path of the built file, its sha1. Whatever runs a binary takes a label (default `stage1`), never a path of its own. `engine/` is frozen. Today there are seven:

| Label | Source | Flags | sha1 | What it is |
|---|---|---|---|---|
| `stage1` | `engine/` at `f7ee7534` | none | `0914dc2b` | stage 1, line for line |
| `lto` | the same | `--lto thin` | `24d00a1d` | stage 1b, change 1: kept |
| `ids` | `engine-1b/` at the commit that `STAGES` names | `--lto thin` | `05f511b1` | stage 1b, change 2: cards by number, kept |
| `buffers` | the same, at its own | `--lto thin` | `6ce3437c` | stage 1b, change 3: lists kept from turn to turn and game to game, kept |
| `payment` | the same, at its own | `--lto thin` | `11f21cb3` | stage 1b, change 4: payment without building lists, kept |
| `records` | the same, at its own | `--lto thin` | `5ba75ad1` | stage 1b, change 5: records in arrays, kept |
| `threads` | the same, at its own | `--lto thin` | `acf305fb` | stage 1b, change 6: a request's chunks on several threads, kept |

- Whatever starts a binary gets its path from `binary_of` in `adapter/run.py`, which hashes the file, once a process and again when its time or size has changed, and raises unless its sha1 is the recorded one. So another file fails every test that would run it, as the binary under test or as the one compared with, and `bench/compare.py` and `bench/compare_stages.py` refuse to time it. Both write each label's commit, flags and sha1 into their report, and check the sha1 again after each deck.
- The check runs before the clocks: in `compare_stages.py` before each sample's; in `compare.py` in the Blood side's own process, before its timed part. `compare.py`'s whole-process figures count all of that process, so for Blood they hold one hash of the binary: 0.45 ms for its 650,392 bytes (`python -m timeit`, best of 7 times 200, 2026-12-29, load 79, raw output not kept).
- `binary_of` and `fault` take another table of the same form as `stages`: `run.binary_of(label, stages=goldfish_run.STAGES)`, by keyword, since the second argument of `binary_of` is the number of threads. So a goldfish binary gets the same check, without an entry in `STAGES`, every label of which the mana engine's tests run.
- The parity, same-records, refusal, numbered-cards, storage, paying, record-arrays, chunk-schedule, shadow, seeded and wire tests run every listed binary, so an entry in the table is all that a new one needs. `-k "[LABEL or LABEL]"` picks one, by the bracket before or after it: a label stands first or last among a test's parameters. A plain `-k LABEL` also picks every test whose name or file holds the label, as several tests' names hold "records" (`bench/results/collected_by_label_run12.txt`: 252 tests a label and 267 for `threads`, 313 with `-k records`).
- A change of stage 1b is one commit, and its entry in `STAGES` lands with the source: the sha1 is that of the binary built from the working tree and measured, the commit is written `"PENDING"`, since a commit cannot hold its own hash. Then the binary is built again from that commit by the recipe below, into `engine-1b/build/LABEL/`, which git ignores; it must have the recorded sha1; and the commit that follows writes the hash into the entry. So the change before and the change now stand side by side, and any of them can be built again.

What `engine-1b/` has beside stage 1's files, since change 2:

- `ids.blood`: `CardId`, one byte, and `Names`, the one place where a name becomes an id and back. A run numbers the different names of its decklist in the order of the names, so the smaller id has the smaller name and every tie that Python breaks by name is broken by comparing ids. Copies of a card are one id. More than 256 different names are refused; 257 to 65,536 would need a two-byte id, and no Commander deck has more than 100. `Table` is a row for each card of the run, read by id; an integer is no id to the compiler.
- `tables.blood`: `Tables`, what a game reads of the declaration and the card data, copied by id at the start of each run of the simulation, inside the chunk's timer: once a chunk in the mode "chunk", which the benchmark times, and once a game in "per_game" (since change 6 once a request, outside it: below). That is after the checks that stage 1 makes before the first game. Costs are not among them: `Cards` holds two tables, what a mana card costs and what a castable spell costs, each filled for a card when a game first asks, as in Python.

Names are left where the request is read and checked (`engine.blood`), and in what a refusal says.

Since change 3:

- `scratch.blood`: the storage that the games of one run share. `Points` holds the points of a turn: `now` gives this turn's alone, and `add` writes every field of the slot it takes. `Scratch` holds one list for each step that gathers one (the lands in the hand, the mana the battlefield makes, what a mulligan bottoms). `Game.new` takes the game before it and empties each of its zones; it names every field, so a field added later without a default does not compile until it says there what becomes of it. A step empties its list before it fills it, with one exception: the land drop adds its mana to `made` as it finds that list, and `pool`, next, empties it unread and counts the land with the battlefield. Each run of the simulation makes its storage anew, so nothing passes from one chunk to the next.
- The records were still made anew, until change 5.

Since change 4:

- `pay.blood` makes no list. A payment copies the pool into `Scratch.left`, takes the coloured and hybrid symbols out of it, sorts it and drops the generic off its front; what is left stays there until the turn's next point copies it. The pool is only read, so a payment that fails partway needs no undoing.
- `payable` is the same answer for a caller that spends nothing (`castable`, the commander's turn): it neither sorts nor takes generic.
- `castable` reads the cost of every card of the hand, then reads them again to pay: the first pass is where a cost that is not priced is refused.

Since change 5:

- `record.blood`: a `Record` is arrays where Python's is dictionaries. Turn `t` stands at `t - 1`, a colour at its place among the deck's, a number of lands or mulligans at itself (`Counter`, which also keeps the order in which its numbers came first, since that is the order of the answer's keys). What Python appends to a list for each game is one `Row` a game: the ten turns' highest total and of each colour, and the commander's first turn, in two bytes a figure. `Record.write` gathers each of the answer's lists out of the rows as it writes it.
- The rows' list is made once a run, for as many games as the run says and 10,000 at most; a run of more grows it. So no game writes to a list that has to grow, up to that number.
- The figures are held in two bytes, which is why a decklist of more than 65,535 mana is refused (What the binary checks of a request).

Since change 6:

- `main.blood` holds the chunk schedule, and nothing else does: how many threads, who plays what, what is told and in which order (On several threads, above). `Playing` is what the chunks share, and they only read it; `play` makes what a chunk changes.
- `engine.blood`: `Board`, an abstraction that this change adds and the plan's table does not name: the tables and the numbered decklist, made once a request by `ManaEngine.board` and read by every run of the simulation. Its refusal is held and told by the first run, so that a request that plays no game is still not refused.
- A chunk's records become text on the chunk's own thread, and are dropped there. The texts are what waits for the last chunk; they are written one after another and never joined into one.
- `STAGES` says of a binary whether it is `threaded`. The adapter and the benchmarks always set `BLOOD_THREADS`, to 1 unless a caller asks for more, never leave it to the caller's own environment, and refuse to ask a binary of one thread for several.

From the repository root, with the entry's commit, folder, flags and label (`lto`: `commit=f7ee7534 folder=engine label=lto flags=(--lto thin)`):

```bash
commit=COMMIT folder=engine-1b label=LABEL flags=(--lto thin)
out=$PWD/experiments/blood-engine/engine-1b/build/$label
source=$(mktemp -d)
git archive "$commit" "experiments/blood-engine/$folder" | tar -x -C "$source"
mkdir -p "$out"
(cd "$source/experiments/blood-engine/$folder" &&
 BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0 ~/.blood/bin/blood build "${flags[@]}" -o "$out/mana-engine")
shasum "$out/mana-engine"
```

The file's name must stay `mana-engine`: the same source built under another name has another sha1, while the folders of the source and of the output change nothing (checked on 2026-12-29 with `f7ee7534`: `0914dc2b` from two folders, another hash under another name). The builds are reproducible, so the recorded sha1 also tells a binary built anew: `lto` gave `24d00a1d` from two source folders with the usual build cache and from a third with an empty one, and `stage1` its `0914dc2b` with either (`bench/results/builds_f7ee7534_run1.txt`); `ids` its `05f511b1` likewise, built from the working tree before its commit (`bench/results/builds_ids_05f511b1_run1.txt`), and so `buffers` its `6ce3437c` (`bench/results/builds_buffers_6ce3437c_run1.txt`; two comments of its source were changed after that, and it still builds to `6ce3437c`: `results.md`, Correctness runs of change 3), `payment` its `11f21cb3` (`bench/results/builds_payment_11f21cb3_run1.txt`), `records` its `5ba75ad1` (`bench/results/builds_records_5ba75ad1_run1.txt`), and `threads` its `acf305fb` (`bench/results/builds_threads_acf305fb_run1.txt`).

## How to run everything

### On this branch

From the repository root. Of the tests only those that start a built file need anything beside this repository (the third kind, above).

```bash
# Every test of this branch, the goldfish's games at 320 a deck: 1,233 tests, 20 min with coverage at a load of 17 before and 4 after.
BLOOD_PARITY_GAMES=320 uv run --with pytest python -m pytest -q experiments/blood-engine/tests

# Python against itself, the export's 10,000 games a deck: recorded, replayed and merged to the figures that main has committed; with
# and without what its payment search remembers; with and without the tutors for the next draw. 12 min at a load of 4 before and 4 after.
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -v -s experiments/blood-engine/tests/test_goldfish_reference.py

# Python from the tables against Python from the deck, the same games: records, libraries, questions, counts. 3 min at a load of 4 before and 6 after.
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -v experiments/blood-engine/tests/test_goldfish_tables.py -k the_tables_alone

# The exporter's own whole-game tests, each game played again from its tables. 2 min at a load of 6 before and 5 after.
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -v experiments/blood-engine/tests/test_goldfish_replayed.py

# The export's games as the steps of the catch-up are held to them: what tells each chunk, the sums of the counts, and which games have a mana
# for one kind of spell. With --against, whether Python still plays them so. 13 s.
uv run python experiments/blood-engine/bench/goldfish_recorded.py [--against FILE] --json OUT

# Whether today's exporter without the tutors for the next draw plays the games of the commit before that rule, and whether it plays those of
# the pin as it is. 3 min at a load of 9 before and 8 after, each. OUT keeps what tells each game.
uv run python -B experiments/blood-engine/bench/results/goldfish_catchup_scripts/rule_off.py c68189dd off OUT.json.xz
uv run python -B experiments/blood-engine/bench/results/goldfish_catchup_scripts/rule_off.py ee8b2b74 on OUT.json.xz

# The binary of the catch-up's step 3 against Python: the export's games from after their mulligans, each game's record, questions and
# counts of work, and that it refuses the games that the record of step 2 names and no other. 10,000 a deck, some 30 s at a load of 26
# before and 21 after. It needs the built file (The binaries of the catch-up's steps). Of fewer games a chunk of which the
# beginning alone is played is held to no hash of that record: each deck's line says how many there are of each kind.
uv run python experiments/blood-engine/bench/goldfish_step3.py [--games N]

# What the tests of step 3 fail on: 111 edits of the Blood source, which each build a binary, of the check, of the
# table of labels and of the tests, each by itself. 2 min.
# The runs of its HAND_MADE titles have to be found wrong, all but the one in which the binary traps.
BLOOD_CACHE_DIR=$HOME/.blood/cache uv run --with pytest python -B \
  experiments/blood-engine/bench/results/goldfish_catchup_step3_scripts/mutate_blood.py [TITLE ...]

# Every place where the Blood source can stop early, beside what Python does there.
uv run python -B experiments/blood-engine/bench/results/goldfish_catchup_scripts/exits.py

# What the harness's tests fail on: 168 edits of it, each by itself. 5 min at a load of 5 before and 5 after.
uv run --with pytest python -B experiments/blood-engine/bench/results/goldfish_catchup_scripts/mutate_harness.py [TITLE ...]

# Which of the exporter's own whole-game tests a dealt request can replay. 2 min.
uv run --with pytest python experiments/blood-engine/bench/goldfish_test_inventory.py --json OUT

# The old branch's suite at its head: each of the twenty binaries built from its own commit, with nothing in the compiler's cache, and held
# to its sha1, then every test at 320 games a deck. The builds 34 s, the tests 32 min at a load of 2 before and 5 after (old_suite_run3.txt).
uv run --with pytest python experiments/blood-engine/bench/old_suite.py --log OUT

# One goldfish binary against another beside a control, and its answer of figures against its records, once there is a label to name.
uv run python experiments/blood-engine/bench/goldfish_pairs.py --before LABEL --now LABEL --json OUT
uv run python experiments/blood-engine/bench/goldfish_answers.py --label LABEL --json OUT

# Coverage: the three lines at the end of the block below, as they stand.
```

What times a binary (`goldfish_parity.py`, `goldfish_compare.py`, `goldfish_pairs.py`, `goldfish_answers.py`) takes no default label and has none to take before step 7: `--label`, and of `goldfish_pairs.py` `--before` and `--now`, name one of `STAGES` that reads version 2. No benchmark takes a label of a step (`STEPS`): it plays a part of the rules. `goldfish_compare.py` has one Python side, this checkout's as it is; `--patched`, `--further` and `goldfish_parity.py --same-as` are gone with the second.

### At the head of the old branch

As it was written there, and as it can be run there. Of what follows, `goldfish_reach.py`, `goldfish_fields.py`, `goldfish_baseline.py` and the coverage run on this branch too.

From the repository root. The tests need every listed binary (Labelled binaries), except those of the adapter alone and the ones named `test_python_*`. Of the goldfish's, `test_goldfish_reference.py`, `test_goldfish_schema.py`, `test_goldfish_tables.py` and `test_goldfish_wire.py` need no binary, and the others its own thirteen listed ones (Stage 2: the Blood goldfish).

```bash
# Quick tests: every file, parity at 320 games a deck. 56 to 109 s with five binaries listed, at a load average of 3 to 44.
# That was before the final run's harness and its tests: with them 144 s at a load average of 9 to 19, and with six binaries
# 177 s at 25 to 31; with seven 170 s at 7 to 10. What it took, run by run: results.md.
# With the goldfish's tests, in this command since stage 2's step 0: 2,307 tests with seven binaries, 262 s;
# since step 1 2,560 with those seven and the goldfish's one, 530 s at a load of 25 before and 9 after
# (one test more since); since step 2 3,149 with its second binary, 866 s
# at a load of 27 before and 49 after; since step 3 4,100 with its third, 659 s
# at a load of 28 before and 11 after; since step 5's change B 5,546 with its fourth, 1,009 s
# at a load of 13 before and 11 after; since the first group of step 5's change C 11,922 with nine, 3,193 s with coverage
# at a load of 9 before and 6 after; since the second group 17,130 with thirteen, 3,837 s
# with coverage at a load of 7 before and 9 after; without coverage not timed (results-stage2.md).
BLOOD_PARITY_GAMES=320 uv run --with pytest python -m pytest -q experiments/blood-engine/tests

# Full parity: 100,000 games a deck. About 2 to 8 min a label at a load average of 6 to 53.
BLOOD_PARITY_GAMES=100000 uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_parity.py

# The same records as stage 1's on the benchmark's chunks: 100,000 games a deck, on 16 threads too where a binary can. 11 to 15 s a label at a load average of 3 to 32.
BLOOD_PARITY_GAMES=100000 uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_same_records.py

# When a cost is read and which fault a refusal names (in the quick tests too). Under 1 s.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_refusals.py

# Ties and orders, copies, the number of names (in the quick tests too). Under 1 s.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_numbered_cards.py

# What a game, a turn or a step may not leave to the next (in the quick tests too). 2 to 4 s.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_storage_between_games.py

# Which mana pays and what is left (in the quick tests too). About 1 s.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_paying.py

# What a record's arrays hold, turn by turn, and the order of the answer's keys (in the quick tests too). 12 to 28 s at a load average of 42 to 46.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_record_arrays.py

# The chunks on several threads: order, refusals, settings, a program that stops (in the quick tests too). 14 s.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_chunk_schedule.py

# Blood against Blood, beside a control: 100,000 games, a warm-up and 20 pairs a deck, the fewest that give a verdict.
# 5 min at a load average of 5 to 9.
uv run python experiments/blood-engine/bench/compare_stages.py --before LABEL --now LABEL --json experiments/blood-engine/bench/results/compare_stages_BEFORE_NOW_runN.json

# One process on 16 threads against 16 processes, beside a control: 100,000 games, a warm-up and 30 pairs a deck, then five
# rounds on 1, 2, 4, 8 and 16 threads. 2 min at a load average of 6 to 25.
uv run python experiments/blood-engine/bench/compare_layouts.py --before LABEL --now LABEL --pairs 30 --curve 5 --json experiments/blood-engine/bench/results/compare_layouts_BEFORE_NOW_runN.json

# What the 16 processes held at once, an estimate from below and an upper bound, against the one: beside a sampler, so its wall time is not judged.
# Each reading goes to a file a deck beside the JSON. 2 min at a load average of 18 to 33; with --games 400000 7.5 min.
uv run python experiments/blood-engine/bench/compare_layouts.py --before LABEL --now LABEL --pairs 30 --memory --json experiments/blood-engine/bench/results/compare_layouts_memory_BEFORE_NOW_runN.json

# That run's figures and verdicts of memory, made again off the readings; stops at one that differs. 10 s.
uv run python experiments/blood-engine/bench/recompute_memory.py experiments/blood-engine/bench/results/compare_layouts_memory_BEFORE_NOW_runN.json

# Against Python: 100,000 games, stage1 alone, a warm-up and 4 groups a deck and layout, the defaults. (7 pairs, before
# the groups had to be a multiple of 4: 13 min at a load average of 33 to 103.) runN: the next free number.
uv run python experiments/blood-engine/bench/compare.py --json experiments/blood-engine/bench/results/compare_867d9008_0914dc2b_runN.json

# The final run of stage 1b: Python, stage 1 and the binary of every change that passed its checks, in one run.
# --labels: stage1 first, which the others are set against, then those labels, today lto, ids, buffers, payment, records and threads.
# --pairs GROUPS: chosen at the run, a multiple, for each layout, of twice its sides, Python one of them: with seven labels
# 16, 32, 48 and so on. Another number is refused. Every binary plays on one thread but in the layout "one process", which the
# labels that play on several threads have beside the others. With 32 groups it took 51 min at a load of 3 to 72 (run 1).
uv run python experiments/blood-engine/bench/compare.py --labels stage1 lto ids buffers payment records threads --pairs GROUPS --json experiments/blood-engine/bench/results/compare_867d9008_stage1b_runN.json

# The shuffles' share of Python's loop: 100,000 games, 5 repeats a deck.
uv run python experiments/blood-engine/bench/shuffle_share.py --json experiments/blood-engine/bench/results/shuffle_share_867d9008_runN.json

# The goldfish's tests, the harness's and the Blood binaries', quick: 320 games a deck (in the quick tests too). With step 1's one
# binary they took 129 to 311 s, at loads of 11 to 36, with step 2's two 284 to 349 s, at loads of 8 to 32, and with step 3's three
# 352 s, begun at a load of 7, and 692 s, begun at 33 (2,062 tests): no measure of speed (results-stage2.md, Step 1, The tests as
# handed over, and Step 3, after its first review). Two settings beside the games: BLOOD_RANDOM_DECKS and BLOOD_PYTHON_PROCESSES, below.
BLOOD_PARITY_GAMES=320 uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_*.py

# The export's 10,000 games a deck, recorded, replayed and merged to the committed figures. The same work took 569, 1,152 and 888 s
# on a busy machine, at loads of 45 to 18, 27 to 29 and 31 to 35: no measure of speed (results-stage2.md, Step 0).
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -v -s experiments/blood-engine/tests/test_goldfish_reference.py

# The Blood goldfish against Python, each binary on the decks that it plays: the export's 10,000 games, the committed figures, other decks,
# refusals. In step 1 the first test alone, which plays those games, took 35 s for one binary and one deck, at a load of 25 to 32.
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -v -s experiments/blood-engine/tests/test_goldfish_blood.py

# The same answers from each listed goldfish binary as from the one before it, byte for byte, on every deck that both play: 100,000
# games off the binary's own shuffles, in one process and in a process a chunk; and a few games of each kind of deal, with each trace
# where both binaries count the searches (from broodfire-2 on) and with the trace off alone for the pairs before (in the quick tests
# too, at 320). Where the later label leaves out tries of a search (tries-1 and payable-1) their number is no part of "byte for byte":
# it is to be no more than the label's before in any of those few, 160 games a deck and kind of deal; the 100,000 show no count. The four labels
# after payable-1 make as many tries as it does, and are held to that number with the rest. Two that send figures are held to the same figures too. The six cases of
# 100,000 games of four binaries took 256 s at loads of 36 before and 30 after (goldfish_same_answers_step5_run3.txt), the six of one
# pair of labels 99 s at 40 before and 27 after (-k 'before_it and tries-1-payable-1'; goldfish_same_answers_step5_payable-1_run1.txt).
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_same_answers.py

# The acceptance tests of an answer of figures, on each binary that sends one (goldfish_run.WITH_FIGURES, figures-1 and the nine after it): against
# Python's own games and against the same binary's records, random decks, and the refusals (in the quick tests too, at 320 games).
# 452 s for figures-1 alone at loads of 30 before and 26 after (goldfish_figures_acceptance_step5_run2.txt).
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_figures_blood.py

# The exporter's own whole-game tests on the binaries' games, and two hands of others, on each binary against literals: 588 tests with
# thirteen binaries, 392 with nine, 147 with four. The two longest, of 4,500 games together, run only at the export's 10,000. With four the file took 452 s then, at loads of 21
# before and 8 after (goldfish_replayed_step5_figures-1_run1.txt).
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_replayed.py

# What one new label is held to, at 10,000 games: these five files with -k LABEL. Four checks read the source and not a binary (the early
# exits, the statements that the rules of the figures quote, who makes an id, and who changes the library), and -k LABEL leaves them out: hence the "or". 1,167 s for strict-1, at loads of 27 before and 32 after, with
# -k 'strict-1 and not the_one_listed' on four of the files: without the checks of the source, and without test_goldfish_figures.py
# (goldfish_acceptance_step5_strict-1_run1.txt).
BLOOD_PARITY_GAMES=10000 uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_goldfish_{blood,figures,figures_blood,same_answers,replayed}.py -k 'LABEL or early_exit or rule_true or becomes_an_id or own_functions'

# Whether the counters of the searches see a search that the port leaves out or adds: each that an earlier binary made otherwise, and others
# of the kind, put back into today's source one at a time, on 625 games off each of the export's 16 seeds, against Python's. No test: it
# needs the compiler and builds 30 binaries, 3.5 min at a load of 15 before and 13 after.
uv run --with pytest python -B experiments/blood-engine/bench/results/goldfish_step3_scripts/counted.py zada-hedron-grinder 16 625

# 100,000 further games, off the 160 seeds after the export's, on 16 processes. 69 s for broodfire-hatchery on broodfire-2, at a
# load of 14 before and 25 after (goldfish_parity_step3_further_run2.txt). In this script and in
# goldfish_compare.py --deck names the deck and --label the binary that plays it; without them, anvil-chorus on broodfire-2, which plays the three decks.
# With --first-seed 14599011 --chunks 176 the export's own 10,000 are played first, in the same run: 78 s at a load of 25
# (goldfish_parity_step3_broodfire-hatchery_run5.txt).
uv run python experiments/blood-engine/bench/goldfish_parity.py --deck broodfire-hatchery --label broodfire-2 --json experiments/blood-engine/bench/results/goldfish_parity_runN.json

# The same for a binary that sends figures, the export's 10,000 games first: records, questions and counters, and then the figures of
# each of those 176 chunks and of the export's own 16, asked for twice, of the libraries of each game's shuffles and
# of the hands after Python's mulligans. What such a label is accepted by. The label has to be named: without --label it is broodfire-2,
# which sends no figures, and none is looked at. Of a label that leaves out tries of a search the report says so.
# 67 s for broodfire-hatchery on figures-1 at loads of 28 before and 33 after (goldfish_parity_step5_figures-1_broodfire-hatchery_run2.txt),
# 108 on payable-1 at 31 and 40 (goldfish_parity_step5_payable-1_broodfire-hatchery_run1.txt).
uv run python experiments/blood-engine/bench/goldfish_parity.py --deck DECK --label LABEL --first-seed 14599011 --chunks 176 --json experiments/blood-engine/bench/results/goldfish_parity_step5_LABEL_DECK_runN.json

# A Python with a speed-up patch, held once to the pinned one on the same 100,000 games. CHECKOUT: a folder with scripts/ and data/, the
# patch applied, and this folder's adapter/ and bench/ (the owner's patch is not in this repository). PINNED: the same deck's report
# of the 100,000 further games alone, the first of the commands of goldfish_parity.py above, 160 chunks. A report of 176 chunks does not
# serve: this run plays the chunks of PINNED, and goldfish_compare.py takes as FURTHER only a report of those 160.
uv run python CHECKOUT/experiments/blood-engine/bench/goldfish_parity.py --deck broodfire-hatchery --same-as PINNED --json experiments/blood-engine/bench/results/goldfish_parity_patched_runN.json

# The Blood goldfish against both Pythons, timed: 10,000 games, a warm-up and 10 pairs. FURTHER: the patched Python's report, of the
# run above. Without --patched and --further, against the pinned one alone. 10 min for anvil-chorus at loads of 6 to 20, 18 for
# zada-hedron-grinder at loads of 5 to 31, 27 to 31 on a busier one, 13 for broodfire-hatchery at loads of 4 to 14;
# the first two on broodfire-2, 11 to 12 at loads of 12 to 31 and 22 at loads of 8 to 52. To be started at a load
# under 25.
uv run python experiments/blood-engine/bench/goldfish_compare.py --deck broodfire-hatchery --label broodfire-2 --patched CHECKOUT --further FURTHER --json experiments/blood-engine/bench/results/goldfish_compare_runN.json

# The same with what the binary is asked to send named: records, figures, or figures with one chunk's records beside them. The label has
# to be named here too. With all three 18, 25 and 33 min (anvil-chorus, zada-hedron-grinder, broodfire-hatchery) on a busy machine,
# with records and figures alone 11, 18 and 24, and with figures alone, on payable-1, 12, 20 and 15. Then the tables off such runs; --pool: the runs of one deck shown as one too.
uv run python experiments/blood-engine/bench/goldfish_compare.py --deck DECK --label figures-1 --answers records figures audited --patched CHECKOUT --further FURTHER --json experiments/blood-engine/bench/results/goldfish_compare_step5_figures-1_DECK_runN.json
uv run python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/compared.py --pool RUN RUN

# One goldfish binary against another, beside a control: 100,000 games a sample, both asked for figures; without --answer for records,
# and figures are refused for a label that sends none. 20 pairs a deck, the fewest that give a verdict, tell a difference of about 5%,
# 40 one of about 3% (One change against another, below). On the three decks 40 pairs took 14 to 34 min with figures at loads of 5 to
# 42, and 29 with records at loads of 6 to 19. To be started at a load under 25. A deck that is stopped by SIGTERM or Ctrl-C, or by an
# error, prints the samples it had as one line of JSON; so do compare_stages.py, compare_layouts.py and goldfish_answers.py (Its limits, below).
uv run python experiments/blood-engine/bench/goldfish_pairs.py --before BEFORE --now NOW --answer figures --pairs 40 --json experiments/blood-engine/bench/results/goldfish_pairs_step5_BEFORE_NOW_runN.json

# A label by its source: each edit of the lines that decide, by itself, against the label's tests (goldfish/ has to hold that label's
# source); and the tries that its searches make in the export's 10,000 games, beside Python's. After LABEL, edits by their titles alone.
uv run --with pytest python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/mutate_label.py LABEL
uv run python experiments/blood-engine/bench/results/goldfish_step5_scripts/tries.py LABEL LABEL

# What three checks fail on, beside the labels' edits: the source test of the library, the test of a run that is stopped, and the reading
# of a question's turn. 11 edits, 27 s at a load of 7 (mutations_goldfish_step5_held_run4.txt). TITLE: an edit alone. Exit 1 unless the case
# meant, and no other, fails at an assertion or a `pytest.fail`, with no error: two cases made by hand, 'made by hand: a fixture of the test
# fails' and 'made by hand: another case than the one meant fails', are refused (mutations_goldfish_step5_held_hand_made_run2.txt).
uv run --with pytest python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/mutate_held.py [TITLE ...]

# The forms that were tried of each change of the search for a payment, counted: instructions, the least of three runs. A form that is
# a label is the listed binary; each other is built anew off its patch in goldfish_step5_trials/, and its sha1 held to the 8 digits
# noted of the first trial, where there was one. A screen to choose a form by, and no timing. SOURCE: goldfish/ as in strict-1's
# commit. A new form gets a patch there and its output a file: the first counts of these were not kept and had to be made again.
uv run python experiments/blood-engine/bench/results/goldfish_step5_scripts/trials.py SOURCE

# How much there is to do for the lines in a game of each deck, off Python's games: the export's 10,000, or GAMES. It times nothing.
uv run python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/line_work.py [GAMES]

# One form of a change of the lines' pricing: goldfish/ as it stands against its commit BASE. Its patch is written to
# goldfish_step5_trials/NAME.patch and built from there; its sha1 and each of three counts of instructions and cycles a deck are printed beside
# payable-1's. A screen, and no timing. WHAT: what the form is, in words. `again`: kept patches put on their commits and built, and each sha1
# held to the one measured; it counts nothing.
uv run python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/line_trial.py NAME BASE WHAT
uv run python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/line_trial.py again NAME ...

# What of the gain of change C's two groups Python could have by leaving the same work out, and what goes with it: arithmetic on the raw
# files of the runs, and nothing is timed.
uv run python -B experiments/blood-engine/bench/results/goldfish_step5_scripts/left_out.py

# Where a label's time goes: 8 profiles of each of two builds of the source in goldfish/, and the shares by group. The first argument is
# an absolute path that is not there yet. A profile whose call graph `sample` left empty is made again, and the output says so (prof.py).
ANSWER=figures zsh experiments/blood-engine/bench/results/goldfish_step2_scripts/profile.sh $PWD/experiments/blood-engine/bench/results/goldfish_profile_step5_LABEL_DECK_runN DECK 'Records.write_figures=the figures made and written'
python3 -B experiments/blood-engine/bench/results/goldfish_step5_scripts/groups.py experiments/blood-engine/bench/results/goldfish_profile_step5_LABEL_DECK_runN

# An answer of figures against the same binary's records, beside a control: with --end-to-end all that a caller pays for, 10,000 games a
# sample, 5 min for the three decks at loads of 12 to 16, on figures-1; without it the binary alone, 100,000 games a sample, 18 min at loads of 7 to 38.
uv run python experiments/blood-engine/bench/goldfish_answers.py --label figures-1 --end-to-end --pairs 20 --json experiments/blood-engine/bench/results/goldfish_answers_step5_figures-1_end-to-end_runN.json

# Off runs of goldfish_compare.py with an answer of records alone (no --answers) and with --patched and --further, so with their four
# sides; for a run with --answers, compared.py above. Which rounds of each are quiet (every sample at a one-minute load under 18); and the tables, over the patched
# Python too, with Python's part and the wall time over the quiet rounds. RUN+RUN: two runs of a deck, their rounds pooled. RUN,RUN: how the second
# differs from the first; either may be pooled. Neither script times anything.
uv run python -B experiments/blood-engine/bench/results/goldfish_step2_scripts/quiet.py RUN
uv run python -B experiments/blood-engine/bench/results/goldfish_step4_scripts/summary.py RUN RUN+RUN RUN,RUN+RUN

# The outcomes of each condition over a deck's 10,000 goldfish games.
uv run python experiments/blood-engine/bench/goldfish_reach.py --deck anvil-chorus --json experiments/blood-engine/bench/results/goldfish_reach_anvil-chorus_runN.json

# The same over the games that the binaries' tests have Python play, 100 random decks of each kind among them, in the tests' own
# process, where they are counted: BLOOD_PYTHON_PROCESSES=0. 14 min at a load of 4. Not many more: the 283rd of at_random off zada-hedron-grinder has a payment that takes Python over a minute.
BLOOD_PARITY_GAMES=320 BLOOD_RANDOM_DECKS=100 BLOOD_PYTHON_PROCESSES=0 uv run --with pytest python experiments/blood-engine/bench/goldfish_reach.py --tests experiments/blood-engine/tests/test_goldfish_blood.py experiments/blood-engine/tests/test_goldfish_replayed.py --json experiments/blood-engine/bench/results/goldfish_reach_tests_runN.json

# Which fields of a deck's tables its games show: 320 games for each field.
uv run python experiments/blood-engine/bench/goldfish_fields.py --deck broodfire-hatchery --json experiments/blood-engine/bench/results/goldfish_fields_runN.json

# The exporter's own whole-game tests, sorted by whether a dealt request can replay them.
uv run --with pytest python experiments/blood-engine/bench/goldfish_test_inventory.py --json experiments/blood-engine/bench/results/goldfish_test_inventory_runN.json

# Python's goldfish timed: a warm-up and 10 samples a side and deck. To be started at a load under 25.
uv run python experiments/blood-engine/bench/goldfish_baseline.py --json experiments/blood-engine/bench/results/goldfish_baseline_runN.json

# Coverage of the adapter and the benchmark's Python, the goldfish's too. Its two settings stay in the shell afterwards, so the
# commands above that need another number of games give their own.
export BLOOD_PARITY_GAMES=320 COVERAGE_FILE=$(mktemp -d)/.coverage
uv run --with coverage --with pytest python -m coverage run --rcfile=experiments/blood-engine/tests/coverage.ini -m pytest -q experiments/blood-engine/tests
uv run --with coverage python -m coverage combine --rcfile=experiments/blood-engine/tests/coverage.ini
uv run --with coverage python -m coverage report --rcfile=experiments/blood-engine/tests/coverage.ini -m
```

**A results file is never overwritten.** Each run gets a name of its own and a row in [`results.md`](results.md), or in [`results-stage2.md`](results-stage2.md) for the goldfish; the scripts in `bench/` make the `--json` file before they measure and refuse a path that is there already, so the second of two runs started on one path stops. `compare_layouts.py --memory` does the same for its files of readings, makes each as a new one, and takes no deck twice. A run that stops before its first results leaves no file. Each report is written whole to a file beside it and then put in its place, so a write that fails, on a full disk for one, leaves the decks written before it. A results file that is text starts with the exact command, the settings that matter (`BLOOD_PARITY_GAMES`, or that it is not set; `-k`). One of pytest's holds the tests' names with their labels (`-v`), or at least the counts collected and deselected. (Files made before this rule, 2026-12-29 10:45 UTC, do not all do so; `results.md` says what ties them to their run.)

**The load of a timing.** That the one-minute load is under 25 is a condition for the start of a timed run of the goldfish, which whoever starts it checks, and says nothing of the run: the one of step 0 began at 23.8, and samples of it started at up to 36.2. Give each sample's load, and take a ratio of two sides only from pairs run in turn.

`BLOOD_PARITY_GAMES` is a whole number of 1 or more; the run stops on any other value. It sets the goldfish's games too, 10,000 at most, but in `test_goldfish_same_answers.py`, which plays the whole number: only at 10,000 are the committed figures what they are compared with, and at fewer the exporter is run then and there on as many. `BLOOD_RANDOM_DECKS` sets how many decks `test_goldfish_blood.py`, and `test_goldfish_figures_blood.py` for the binaries that send figures, draw at random, from seed 0 on, for each binary and each deck that it plays, and of each kind: one kind for anvil-chorus, three for zada-hedron-grinder and four for broodfire-hatchery (40 where it is not set); `test_goldfish_blood.py` draws five fixed seeds besides, three for the kind `with_lines` and two for `short_of_a_colour` (`FURTHER`). `BLOOD_PYTHON_PROCESSES` sets how many processes play Python's games of those decks ahead of the tests of `test_goldfish_blood.py` that ask for them (8 where it is not set; `test_goldfish_figures_blood.py` plays each deck's games in its test's own process); at 0 each game is played in its test's own process, which `goldfish_reach.py --tests` needs, since it counts there. `compare.py` takes 32 games or more (2 for each of the 16 chunks) and runs on macOS only: it reads the CPU's name through `sysctl`. `compare_stages.py` and `compare_layouts.py` take the same, and the first reads cycles and instructions off macOS's `time -l`. All three hash each binary before the first sample and after each deck, and write nothing more once a hash differs.

`coverage combine` warns of files it cannot read, 11 to 21 a run: databases cut short, inferred to be of workers of the exporter's pool, which it stops while they write them. The report does not need them.

## How correctness is shown

*Of stage 1's binaries, and where the tests named here run: at the head of the branch `worktree-blood-engine` (This branch, and the record, above). Of the goldfish's harness: its section, below.*

- **Parity** (`tests/test_parity.py`): Python plays the exporter's 16 seeded chunks, 100,000 games a deck, and each library is copied as it is shuffled. Blood gets the same libraries. Its records equal Python's game by game (one record a game) and chunk by chunk (one record a chunk, the mode the benchmark times), and the merged record has the fingerprint of `bench/results/python_baseline_867d9008.json`. One built order covers a branch that seeded games rarely reach: a paid mulligan whose hand is all lands, the one to bottom neither first nor last in it. Last full run, on `stage1` (sha1 `0914dc2b...`), the binary the benchmark timed, chosen by its label, 2026-12-29 09:40 to 09:45, together with the same-records test: 15 passed in 265.19 s (`bench/results/parity_867d9008_0914dc2b_run6.txt`). On `lto` (sha1 `24d00a1d...`), 2026-12-29 10:19 to 10:23: 4 passed in 260.91 s, every test of the file that runs a binary (`bench/results/parity_867d9008_24d00a1d_run1.txt`); on `ids` (sha1 `05f511b1...`), 11:07 to 11:12: the same 4 passed in 316.85 s (`bench/results/parity_867d9008_05f511b1_run1.txt`); on `buffers` (sha1 `6ce3437c...`), 12:26 to 12:30: the same 4 passed in 222.78 s (`bench/results/parity_867d9008_6ce3437c_run1.txt`); on `payment` (sha1 `11f21cb3...`), 14:16 to 14:23: the same 4 passed in 446.54 s, beside other work (`bench/results/parity_867d9008_11f21cb3_run1.txt`); on `records` (sha1 `5ba75ad1...`), 15:35 to 15:38: the same 4 passed in 223.91 s (`bench/results/parity_867d9008_5ba75ad1_run1.txt`); on `threads` (sha1 `acf305fb...`), 17:15 to 17:17: the same 4 passed in 112.01 s (`bench/results/parity_867d9008_acf305fb_run1.txt`), on one thread, since a request here holds one chunk. Earlier runs: `results.md`, Correctness runs. Python's games are played again for each label.
- **Same records as stage 1** (`tests/test_same_records.py`): every listed binary plays the benchmark's 16 seeded chunks, 100,000 games a deck, off its own shuffles, in one request and in a request a chunk; its records must equal stage 1's exactly. It covers what parity does not: Blood's generator, and several chunks in one process. Whether the answers are the same bytes is printed, not required; but what `threads` writes on 16 threads must be the bytes that it writes on one; there too the exit code, stderr and each chunk's records are checked. `lto` gives stage 1's records, and its answers byte for byte (`bench/results/same_records_24d00a1d_run1.txt`); so do `ids` (`bench/results/same_records_05f511b1_run1.txt`), `buffers` (`bench/results/same_records_6ce3437c_run1.txt`), `payment` (`bench/results/same_records_11f21cb3_run1.txt`), `records` (`bench/results/same_records_5ba75ad1_run1.txt`) and `threads`, on both (`bench/results/same_records_acf305fb_run2.txt`). `stage1`'s own case compares it with itself and shows nothing of it; the mutations below show what the test sees.
- **Refusals** (`tests/test_refusals.py`): made-up declarations and card data, played through Python and every listed binary: whether each refuses, the card or symbol named, and the records where none does. A cost is priced only when a game first reads it, so a fault that no game reaches refuses nothing; beside each case that refuses nothing stands one in which the same card is read and refused. The cases: an unpriced spell and a blank mana card that no game draws; an unpriced card that is only in a later point's hand, once the first point pays; a blank cost under each of the two readers, `Cards.printed_cost` (a search, a mana creature, a payoff) and `Cards.spell`; a blank search that is first passed over as a spell and refused a turn later, as the card to cast; an unpriced cost on an ordinary land, on a land declared castable, and on a rock, in its card data (not read) and in its declaration (refused as the engine is built); two faults at once, six cases; a refusal in the second chunk of a request, after the first was played, as its timer line on stderr says. `printed_cost` has a fourth reader, the cast of a mana creature, that is never the first to read: the turn's sort of the creatures reads each before. Two of them are reached in a way of their own. The later point: a search puts a castable land into the hand after the turn's land drop, and the next turn plays it before any point is priced. The rock's declaration: Python refuses it before there is an engine for the adapter to read, so the fault is put into the request.
- **Cards by number** (`tests/test_numbered_cards.py`): small libraries, played through Python and every listed binary, on what a number could decide otherwise than a name: the land drop's tie, the mana creatures', the bottomed land's; the orders that no name decides, each in a case where the name's order gives another record (the land that a search finds, the spell that is bottomed, the rocks, the searches, the payoffs); two copies of a payoff; which of two copies a search and the land drop take; a card that is in `cards` and not in the decklist; the two costs of one card. A decklist of 256 different names is played, with a 257th in `cards` too, one of 257 refused by the binaries that number cards, after the faults that Python finds, and played by stage 1. A decklist name with no card entry is a case of the wire test.
- **Storage between games** (`tests/test_storage_between_games.py`): what one game, turn or step leaves behind must not reach the next. Small chunks in which a game that leaves much behind (lands, rocks, creatures, payoffs, a commander, a library, a search's finds, a mulligan's sevens) comes before one that has less, played through Python, which makes every list anew, and through every listed binary; the second game's figures are also written out by hand. Beside them, for each deck, 400 of its own seeded games in one chunk, the richest in mana, the poorest, the second richest and so on. The parity and same-records tests play thousands of games in one storage too, and parity plays them also one a storage. Every chunk in them has ten turns a game, as every game of the engine does: what differs is how much a game puts out.
- **Paying** (`tests/test_paying.py`): which mana pays a cost and what is left, played through Python and every listed binary, with the answer also written out by hand. A rock at {0} makes the pool under test, a second rock takes the cost under test, and a mana creature shows what is left by being cast or not. The cases: the scarcest colour first, for what it still needs; ties between colours and between sources; hybrid symbols after the coloured, as printed; generic's order, in a pool of 17 mana too, and that of what is left; {X} where no turn has any mana, and Phyrexian symbols; a spell, a card and a commander that fail partway beside one that then needs the whole pool; a hand priced whole before its first spell is paid.
- **Record in arrays** (`tests/test_record_arrays.py`): what a place in an array could tell otherwise than a dictionary's key. Every listed binary's answer is held against figures written out by hand before the adapter's checks or Python see it; then Python plays the same. Each deck's own games in both modes, whose answers must be stage 1's byte for byte. A commander, a payoff and a colour that come on turn 10; tapped land drops on turns 1, 2 and 3; a game that curves out on turns 1 to 4 and one that misses the fourth; hands of seven lands and of none; no figure of the deck's own, and two whose names stand in another order than they are declared; numbers counted in the order met; a total and a colour highest at different points of a turn, at the first, and after a first point with no mana; a rich game before a poor one, in one chunk and in the next; a chunk of no games, one of 10,001, and one that says 2^60 and has one deal; 65,535 mana in a turn, and more, which `records` refuses: where, and beside which other faults (What the binary checks of a request).
- **Chunk schedule** (`tests/test_chunk_schedule.py`): the rules of "On several threads", each read off the binary's raw output against texts and figures written out by hand. Every listed binary plays the cases on one thread, and one that can also on 2, 3, 16 and 64: no chunk; chunks of no games; four chunks of which the first is by far the longest; 16 chunks of other sizes and seeds, each of which must have the records that stage 1 gives it alone. Refusals: the lowest refusing chunk plays 3,000 games and refuses at its last, or after it, and the next refuses in its only game, 20 times over on each number of threads; how often the wrong one would be told: `results.md`, Change 6. A fault of the decklist, with chunks of no games before the first that plays. That chunks overlap where several threads are asked for, and only there: their loop times together, against the time that the process took. It does not count how many play at once, and two would pass where 16 were asked for; that was counted once in an instrumented build (`bench/results/chunks_at_once_threads_run1.txt`).
- **Shadow run** (`tests/test_shadow.py`): the three decks' own hand-worked tests run unchanged, and each of their calls of `run_simulation` is played again by Blood on the same cards and libraries. Where Python raises, Blood must refuse and name the same card, symbol or field. Replayed, and asserted deck by deck once each comparison has held: anvil-chorus 47 runs (41 records, 6 refusals), zada-hedron-grinder 104 (103, 1), broodfire-hatchery 31 (30, 1).
- **Wire** (`tests/test_wire.py`): the adapter refuses a fourth deck and every declaration the port does not play, a land of two mana among them; an answer of the binary that breaks the contract is refused before any of it is used (`decoded` in `adapter/run.py`, which the parity test and the benchmark share; what each key of a record must hold is the table in `invariants` there, and what it leaves out follows this list); the binary refuses an unknown or missing field, a deal that is not a permutation of the decklist, deals left over or missing, a card twice and a card without an entry; since `payment`, also what Python's declaration refuses for its mana, its colours, a cost it writes or a figure named as a key of the record, and a land of more than one mana (the ten checks: `results.md`, Change 4). The binaries before it play all of these, and the tests say so.
- **Seeded deals** (`tests/test_seeded.py`): one seed gives one record, another seed another, and a chunk's record is its games' merged.
- **Benchmark** (`tests/test_bench.py`, and `bench/compare.py` at each sample): at 100,000 games, the baseline's size, Python's merged record must have the baseline's fingerprint; at any other size it must only be the same at every sample. Blood's 16 records, chunk by chunk before the merge, must be the same at every sample and for every label, or the run stops; each label's figures must lie within 4 standard errors of Python's. `bench/compare_stages.py` (`tests/test_compare_stages.py`) holds each answer against the contract, and stops when any answer's records differ from the first's. Answers of the same records in other bytes are reported, not refused. `bench/compare_layouts.py` (`tests/test_compare_layouts.py`) does the same, and stops when the answers of the thread counts differ in a byte. The memory's bounds and verdict are held against hand-made sweeps and peaks, the sampler's readings against `ps` and against a real process that has ended and was not asked for, and a run's figures against those that `bench/recompute_memory.py` makes of its kept readings.

`decoded` checks the answer's shape, its key set, each key's range and the relations the table lists. It does not establish that a record is one the engine could have produced. Relations across keys that it does not hold include: a colour's mana at most the turn's total; the hand land counts against the mulligans (broodfire-hatchery's six lands only after a paid mulligan, seven lands only without a paid mulligan); an upper limit on a turn's mana; the commander payable only with enough mana. The values themselves are established by the parity test, which compares every record in full with Python's.

### Checks shown to fail

Each line is a mutation of one place, built, run (parity at 320 games) and undone. Measured once on 2026-12-28, raw output not kept; the rows marked * on 2026-12-29, on the tests as they stand now, likewise.

| Mutation | What failed |
|---|---|
| Land drop: ties by hand order, not by name (`best_land`) | parity and shadow run, all three decks |
| Bottoming: lowest mana value first (`by_value`) | parity, all three decks; shadow run, broodfire-hatchery |
| * Bottoming: lands left in the hand's order, not ranked (`bottom_cards`) | the built order alone; the seeded games at 320 a deck and the shadow run passed |
| Payment: colourless mana last among generic (`generic_order`) | parity, anvil-chorus and broodfire-hatchery; shadow run, anvil-chorus and zada-hedron-grinder |
| Two games' `curve_out_games` swapped in the one-record-a-game output | parity game by game; the chunk records alone still agreed (0 of 16 chunks differ, each deck), as did the shadow run |
| A count of 0 not appended when a chunk is played whole | parity chunk by chunk, after the same games had passed one by one |
| * Shadow run: the wrapper left out, or one run of each deck not replayed | the count of replayed runs, all three decks |
| Blood's land check before the first game left out | shadow run: "Blood plays what Python refuses", all three decks |
| Sol Ring and Arcane Signet reversed in the request | parity and shadow run, anvil-chorus and broodfire-hatchery; the request test. zada-hedron-grinder has one rock, so it has no order to show |
| Unknown field allowed (request, land, entry rule, card) | the wire case of each |
| Missing field allowed (`mode`, `rank`) | the wire case of each |
| Deal: check of the range, of repeats, of the length, of deals left over, each left out | the wire case of each; without the range check the program stops on a bounds check (exit 101, not 2) |
| Card without an entry, card twice, each let through | the wire case of each |
| The adapter's deck-id check left out | the fourth-deck test |
| * A land of two mana let through; a chunk index of -1 or of 16 let through | the adapter's case of each |
| * The binary's answer: each check of `decoded`, `invariants` and `agreements` left out or loosened, one at a time | the case of each in `tests/test_wire.py` |
| * `BLOOD_PARITY_GAMES` not checked | the runs at 0, -16, "many" and no text |
| Seed ignored | another seed gave the same record |
| Clock mixed into the seed | one seed gave two records |
| Biased shuffle: the last position never moves | the benchmark voids every Blood sample of every deck, at 3,200 and at 100,000 games, and exits 1 |
| Benchmark: loop time or peak memory in another unit, a void pair kept, exit 0 with void samples, records not compared, another standard error, no check for the binary | the test of each in `tests/test_bench.py` |
| * Benchmark: a figure read off another sample, the ratio inverted, the games counted wrong, 31 games let through, a binary that changed or a side that stopped not noticed, a results file written over, a second run let onto the first one's file, an empty file left by a run that stopped, written decks lost by one that stopped later or whose next write failed partway, a failed write's part left behind, a report put in place before the disk confirmed it; the shuffles too few; the baseline's records not compared | the test of each in `tests/test_bench.py` |

On 2026-12-29, for the checks added before stage 1b, raw output not kept. The Blood mutations are one-line changes of a copy of stage 1's source, built and listed under a label of its own for the run.

| Mutation | What failed |
|---|---|
| Land drop: ties by hand order, not by name (`best_land`) | same records, all three decks |
| One shuffle more at each deal (`Dealer.deal`) | same records, all three decks; parity and the seeded tests passed |
| One deal more, in a request of one chunk alone | same records, a request a chunk, all three decks |
| Every card of the decklist priced as a spell before the first game | refusals: the undrawn spell, the later point, the castable land, the two unpriced cards (both orders), the blank mana card beside an unpriced spell, the second chunk |
| Every search of the decklist priced as a mana card before the first game | refusals: the undrawn mana card; the search passed over as a spell |
| A blank cost that `spell` passed over kept as a mana card's too, as free: one memo for both readers | refusals: the search passed over as a spell alone |
| A blank mana creature left out of the turn's sort; a blank payoff not cast | refusals: the case of each |
| Every chunk played once before the first timer line | refusals: the second chunk alone |
| Every point of a turn priced before the first is paid (`castable`) | refusals: the later point alone |
| The hand priced from its last card (`castable`) | refusals: the two unpriced cards, both orders |
| A blank cost let through (`printed_cost`); refused (`spell`) | refusals: the blank cost of each reader, "", blanks and null; the undrawn mana card's control, the mana creature and the payoff (let through); the search passed over as a spell (both) |
| Every land priced (`spell`); no land priced | refusals: the ordinary land; its control, the castable land and the later point |
| A rock priced (`spell`); a rock's declared cost not read (`ManaEngine.new`) | refusals: the case of each |
| Lands with no entry in the decklist's order; type lines in name order; type lines before lands | refusals: the case of each |
| A refused chunk answered with an empty record (`answer`) | refusals: every case that refuses but the rock's declaration |
| `STAGES`: another sha1 recorded; the hash or the file not checked; a file replaced after its check not hashed again; `run_blood`, `answered` or either benchmark starting a binary without the check; a label not handed on from `compare.py` to its sides' processes, or from a side to the binary | `tests/test_stages.py`, every test that runs a binary, `tests/test_bench.py`; the file replaced after its check: `tests/test_compare_stages.py` |
| Stage 1's file with one byte changed, `-k` another label | same records, all three decks |
| `compare_stages.py`: `before` always first, the change always first, both orders in step, the warm-up counted, a ratio inverted, the control read off the change, cycles read off another line, peak memory in another unit or of another kind, wall time and CPU time mixed up, a 90% or a 98% interval, a verdict at 19 pairs and none at 20, the mean for the median, a touching interval taken for a gain or a loss, gain and loss swapped, CPU time deciding, other records let through, from the first sample or a later one, other bytes of the same records refused or not told | the test of each in `tests/test_compare_stages.py` |

For cards by number, 2026-12-29: each a one-place change of a copy of `engine-1b/`, built and listed under a label of its own, against the one test named: 40 runs of 36 distinct edits, all caught. Raw, with the script: `bench/results/mutations_ids_05f511b1_run2.txt` (`_run1.txt`: the first 36 runs, 32 edits, on the tests before the first review). Two edits more after the second review, both caught: `_run3.txt`, `_run4.txt`.

| Mutation | What failed |
|---|---|
| Ids in the decklist's order, not the names' | `test_numbered_cards.py`: the land drop's tie, the creatures', the bottomed land's; parity |
| A tie left to the hand's order: the land drop (`best_land`), the creatures (`mana_creatures`), the bottomed lands (`bottom_cards`); the land drop's given to the first by name | `test_numbered_cards.py`: the case of each |
| An order by id where no name decides: rocks, searches, the lands a search finds (and the last of the best for the first), equal spells to bottom, payoffs | `test_numbered_cards.py`: the case of each; the seeded games at 320 a deck had let the equal spells pass (raw output not kept) |
| The hand priced in the ids' order (`castable`) | refusals: the two unpriced cards |
| One memo for both costs: a mana card's cost taken for a spell's; a spell's reading taken for a mana card's | `test_numbered_cards.py`: the search that is no spell (the seeded games at 320 a deck had let it pass, raw output not kept); refusals: the search passed over as a spell |
| Each of the 13 tables of `Tables` built one card off; the decklist numbered one card off | parity, each |
| The last of two copies taken, by a search or by the land drop | `test_numbered_cards.py`: the case of each |
| The names of the card data counted toward the limit; a card beside the decklist refused | `test_numbered_cards.py`: the case of each |
| Tables numbered by the card data's names, the library by the decklist's: every table; the printed costs alone | `test_numbered_cards.py`: the card beside the decklist (every table: the engine stops for want of a deal; the costs: other records than without the card) |
| A number for each copy, not each name | `test_numbered_cards.py`: two copies are one card |
| The limit at 255 or 257 names, or on cards and not names; names counted before the type lines are checked | `test_numbered_cards.py`: the case of each |

For storage kept from game to game, 2026-12-29: each a change of a copy of `engine-1b/`, built and listed under a label of its own, against the one test named: 36 runs of 32 distinct edits, all caught. Raw, with the scripts: `bench/results/mutations_buffers_6ce3437c_run1.txt`. In 8 of them the program stopped before a record was compared; `_run2.txt` has, for each of those checks and for a search that puts two lands out, a change that plays to the end: 11 edits, all caught by the comparison of the records, on each of the three decks where the test plays the decks' own games. `_run3.txt` has 13 one-line edits with every check of the engine as it is, all caught, each test's comparison by at least one (`results.md`, Correctness runs of change 3). Five edits more that no test tells, for the reason beside each: `results.md`, Change 3. The first set of tests let four edits pass (every slot of a turn's points read; the last slot taken for the last point; a rock's or a search's mana put before what is left; a tapped land's mana counted when it is found), and a case for each was added or found.

| Mutation | What failed |
|---|---|
| A zone not emptied for the next game: library, hand, lands, rocks, creatures, payoffs; the commander still out | `test_storage_between_games.py`: the case of each; the library also in the same records, off the binary's own shuffles; the hand and the lands also in the decks' own games |
| The hand not emptied after a mulligan | the mulliganed seven |
| A turn's points not cleared, or those of earlier turns read as this turn's; the last slot taken for the last point; a slot's pool or hand not cleared | the lands, rocks and hand; the turn's own points; its own last point |
| A slot's commander cost not written; tapped lands not cleared at a new turn | parity |
| Each list of a step not cleared: the lands in the hand, the hand for the payoffs, the lands a search finds, the mana out, the turn's mana (battlefield, search, rock), and a mulligan's four | the case of each |
| The sorted cards added to their list, not put in its place (`by_value`); every land counted as of the type asked for (`of_type`) | parity |
| A mulligan's lands always first, or never | the mulligan of six lands and a rock, or of four lands and three rocks |
| Mana made put before the mana left; not added at all; that of a land found tapped added; of the two lands of one search, only the first's or the last's added | the case of each |

For payment, 2026-12-29: each a change of one place in a copy of `engine-1b/`, every check of the engine as it is, against the one test named: 69 runs of 64 distinct edits, all caught, 45 by the comparison of the records and 24 by what is refused. Raw, with the scripts: `bench/results/mutations_payment_11f21cb3_run4.txt` (runs 1 to 3, on the two builds before: `results.md`). Every case of `test_paying.py` and every request that Python's declaration refuses fails on at least one. One edit more that no test tells: `results.md`, Change 4. "Paying" is `test_paying.py`.

| Mutation | What failed |
|---|---|
| The list of the payment before not emptied, or what it holds taken for the pool | paying: a spell, a card and a commander that cannot be paid |
| The pool's size not tested; a hybrid symbol not counted in it; nothing paid from an empty pool; {X} counted 1 | paying: hybrid symbols; a cost of no mana |
| A coloured symbol that nothing makes let through; a colour's symbols counted once | paying: coloured symbols, too few of a colour and too few mana |
| The scarcest colour by its sources alone, by its need at first, or not sought; the last of equals | paying: coloured symbols; of two colours as scarce |
| The source: the last of equals; the first whatever its colours; the last mana put into its place, or taken out for it | paying: of two sources as good; coloured and hybrid symbols; the others as they stood |
| Hybrid symbols before the coloured, in the other order, by one of the two colours, unpaid and let through | paying: hybrid symbols |
| Generic: not sorted, or in another order (five edits), or by the unstable sort; not taken, taken from the other end; one mana at least | paying: generic; a Phyrexian symbol |
| What is left sorted only where the cost has generic | paying: the order of what is left |
| The hand not priced before its first spell is paid; the turn's last hand priced first | paying: a hand is priced whole; refusals: the later point |
| The last point's pool for every point, for the spells or for the commander | storage: the turn's own points; its own last point |
| The reader (`pool_of`): a symbol twice, "C" beside a colour, a colour outside the deck's, no mana, or any letters let through; a land of two mana or more | wire: what is no mana of the deck; a land of more than one mana |
| Colours: none, another order, or any list let through | wire: colours that are no list in order |
| A written cost: nothing, other text, two halves, {X}, a hybrid of other colours let through; the commander's or a rock's not checked | wire: a declared cost |
| A figure's key: a colour's, a colour's zero, either half of the others, or none looked for | wire: a figure named as a key of every record |
| A search's mana out gathered in the list that holds what is left; what was made put before what is left (search, rock) | paying: what a search leaves, a rock's mana; storage: a point holds what is left |
| The next point not made from what is left: creature, payoff, commander; a card not paid for leaves the hand | paying: the order of what is left; `test_numbered_cards.py`: payoffs; storage: the commander, a land of its own library |

For records in arrays, 2026-12-29: each a change of one place in a copy of `engine-1b/` but for four of two places, every check of the engine as it is, against the test named and against the whole file: 67 edits, all caught, each at an assertion of the test's own, before the adapter or Python look at the answer. Every `assert` of `test_record_arrays.py` is where a case stops under at least one of them. Raw, with the scripts and that list: `bench/results/mutations_records_5ba75ad1_run3.txt`, and `_run4.txt` for where too much mana is refused, in both modes (runs 1 and 2: the tests' first form). Two edits more that no game tells: `results.md`, Change 5. "Arrays" is `test_record_arrays.py`.

| Mutation | What failed |
|---|---|
| The commander's turn, the curve-out, a turn's highest total or colour of the game before still there; the records of the chunk before | arrays: a rich game before a poor one; the curve-out |
| The list of the answer not cleared between two turns, or before the commander's | arrays: the same |
| A figure written a turn on, turn 10 into turn 1's place (six figures, one at a time, and all at once); the commander's turn one less | arrays: turn 10's commander, payoff and colour |
| Tapped land drops of turns 1 and 2 the other way round, of turn 1 alone, of turn 3 too; the curve-out to turn 3 or 5 | arrays: the case of each |
| Keys from 0; turn 1 or turn 10 not written | arrays: a chunk of no games |
| Seven lands counted as six, none as one, two mulligans as one | arrays: hands of lands alone or of none |
| A colour's counts at the first colour's place, written or read; places past the deck's colours written; a colour there counted as missing | arrays: stage 1's bytes (broodfire-hatchery, five colours); a chunk of no games; the colour of turn 10 |
| A figure that the deck lacks; the first figure alone; the figures turned round, or by name; more payoffs than the least asked for | arrays: a deck's own figures; turn 10's payoff |
| A turn's highest read off its first point, its first point with any mana, or its last, total or colour | arrays: a first point with no mana; a turn that ends with less |
| The commander's last turn for its first; counted on that turn alone; a game without one written as 0 | arrays: a rich game before a poor one |
| Numbers counted written last first, ascending, or by place | arrays: the order met |
| One byte a figure; the refusal left out, one mana late or one early; one card's mana for all the cards', or cards beside the decklist counted | arrays: 65,535 mana, more, and a card that the decklist lacks |
| The refusal asked once for the request, before its first chunk; not for a chunk of no games; before Python's faults or the count of names, in both modes or in "per_game" alone; left out beside a cost that a game reads; a chunk of no games without its timer line, or every line with one chunk's number | arrays: where the first record starts, and where none does; the fault beside another |
| Room made for as many games as the request says; games past 10,000 dropped | arrays: 2^60 games; 10,001 |

For several labels in one run of `compare.py`, 2026-12-29: each a one-place change of `bench/compare.py`, against one named test of `tests/test_bench.py`: 47 runs of 36 distinct edits, all caught, raw output not kept; the 36 again with five binaries listed, 45 runs, all caught, raw with the script: `bench/results/mutations_harness_55b5aea3_run1.txt`.

- The order: the sides in a ring instead of the design's row; the same row in every group; moved on the other way or by two; an odd number's second cycle not reversed, an even number's reversed; the row's steps swapped.
- The samples: a label not handed on to its side's process; Blood's merged record told instead of its chunks; records held apart label by label; one layout's records in another shape; another group's sample; the records fingerprinted before the side's peak is read.
- The figures: the warm-up counted; a group kept with one void sample, with the first or the last label's alone, or with any; only the first label's samples held against the bounds; positions counted twice; a label's figures read off the first one's samples; the ratio against the first label inverted, read off another figure or layout, or given for the first label itself; the mean for the median; another label's name printed.
- The options: a label listed twice let through; a repeated `--labels` that drops the labels before it; more than one label for one side; a number of groups that is no multiple of 2 x sides, or of a wrong count of sides; another default; the binaries after the first not checked before the run or after a deck.

For threads, 2026-12-29: each a change of a copy of `engine-1b/`, against the test named: 34 runs of 26 distinct edits, 25 of one place and one of two, and of one binary under an older label, all caught, each at an assertion of the test's own; every `assert` of `test_chunk_schedule.py` is where a case stops under one of them. Raw, with the scripts and that list: `bench/results/mutations_threads_acf305fb_run2.txt`. One edit more that no test tells: `results.md`, Change 6. Shared storage does not build: `bench/results/shared_storage_refused_threads_run1.txt`.

| Mutation | What failed |
|---|---|
| Answers told as the chunks end; timer lines written as they end (two places) | the order of the answers and lines; the records of each chunk; a program that stops |
| The refusal of the first chunk to end, or of the highest; without the timer lines before it, or with one after it; deals left over not told | of several refusals the lowest |
| Every chunk dealt the first one's deals | the records of each chunk |
| One record a chunk in "per_game"; exit 3 once played; a comma missing between chunks; the text not closed without a chunk | the order; an answer with no record |
| 16 threads where the setting is not there; one whatever it says; 0, 65 or any text let through | whether chunks overlap; a setting that is no number |
| The decklist's fault told at once; too much mana asked at once, or not refused; either told by a chunk of no games, with another message, or without the lines before it | a decklist's fault |
| The pool on one thread too; the overflow left out; something written to stdout or stderr before the chunks have ended | a program that stops |

For the thread count in the harness, `bench/compare_layouts.py` and `bench/held_memory.py`, 2026-12-29: 113 changes of `bench/compare.py`, `bench/compare_stages.py`, `bench/compare_layouts.py`, `bench/held_memory.py`, `bench/recompute_memory.py` and `adapter/run.py`, each against one named test, all caught by an assertion of the test, and the 45 runs of the list above again. Raw, with the script: `bench/results/mutations_harness_threads_run5.txt`, `_run6.txt`, `_run7.txt` and `_run8.txt`.

- The setting: the caller's own `BLOOD_THREADS` passed on, by the adapter or by either script; another number than asked for; a binary of one thread taken for several.
- `compare.py`: one process timed on one thread, or its overlapping loops told as a time; its figures or peaks left out; Python's or Blood's other layout in its place; the labels of one thread in it, or none; the least number of groups off the largest layout alone; another number of threads or of cores told.
- `compare_layouts.py`: the largest peak for the sum and the sum for the largest; one process's CPU for all; 16 threads for the 16 processes, one for the one; the change as its own control; a process a chunk on both sides; the adapter's time put among the binaries', or left out of the whole; the curve's warm-up counted, its rounds in one order or one too few; another verdict's measures; other records or answers let through; a binary of one thread, or one label twice, taken.
- The memory held at once: a process counted before its start or after its end; the least of the sums for the most; one sweep's reading alone, or without the 48 KiB; a process that has ended, still listed or not, or one that is being started; a further fall let through, or one as far as allowed refused; no sweep taken for nothing held; the children that run another binary; resident size and footprint in each other's place; a highest footprint read before the process has ended; a kept reading left out, or one that says something else let through by `recompute_memory.py`; a file of readings written over, one that was there or one made meanwhile; a deck named twice; the condition left out of what the scripts print; either bound, its control or the limit of 1 left out of the verdict; a verdict on too few pairs; the wall time judged beside the sampler.

For the same records on several threads, 2026-12-29: six changes of a copy of `engine-1b/`, on each deck: another exit code, a line more on stderr, a chunk off another's deals and a blank more in the answer, on several threads alone; another exit code on one; other shuffles. All caught. Raw: `bench/results/mutations_same_records_acf305fb_run1.txt`.

For the table of stages as an argument, 2026-12-29: three one-line changes of `adapter/run.py` (`binary_of` or `fault` reading the module's own table, or the first not handing its own to the second), all caught by `test_a_table_of_its_own_gives_its_own_binary_and_its_own_check` in `tests/test_stages.py`. Raw, with the script: `bench/results/mutations_stage_table_run1.txt`. For the goldfish's harness: `results-stage2.md`, Violating cases.

For the second group of change C of the goldfish (the lines and the assembly's costs; Its binaries, below), 2027-01-01: 57 edits of the four labels' source, each by itself, built, against the label's tests at 320 games and two random decks a draw (`mutate_label.py`). **55 fail at an assertion and 2 stop the binary on Blood's overflow check**, a count of copies going under nothing, which is no assertion of a test. None passes. Raw: `bench/results/mutations_goldfish_step5_{fetches-1,zones-1,library-1,sets-1}_run1.txt`, and `_run2.txt` to `_run4.txt` for the last two labels.

| Label | Edits | What is edited, and what failed |
|---|---|---|
| `fetches-1` | 6, all at an assertion | A tutor that is not in the hand, or that brings what the library does not hold; a slot without a tutor left out, or ending the slots; another slot's fetches: the answers beside Python's. The last tutor of a slot first: a payment question of a random deck |
| `zones-1` | 7, all at an assertion | The zones of another moment (before the attack, without the spell being cast, of the turn before) or read for the other kind of line; a combo asked for again once it was ready; the assembly lines before the combo: the answers beside Python's |
| `library-1` | 14: 12 at an assertion, 2 stop | A card that is drawn, taken, dealt or hatched still held; one put under the library not held; the count of the copies; the order of the cards that a hatch passes over, or of those above one that is taken: the answers beside Python's, and two tests written for three of them (`test_a_line_s_card_that_is_cast_is_looked_for_in_the_library`, `test_a_line_s_card_that_hatches_and_is_no_permanent_is_gone_from_the_library`) |
| `sets-1` | 30, all at an assertion | Which pieces lack, where each is and what is paid for; which slot is open; the supplies, tutors and roles of each; what is passed over; each half of a set; the order of pieces, slots, supplies and lines: the answers beside Python's, its counts and questions, and a test written for one of them (`test_a_second_copy_of_a_piece_that_is_out_is_not_paid_for`) |

- **The two that stop, with the count let go round in place of stopping** (`wrapping_sub`), fail at assertions too: a card put under the library that is not counted, in the case of the hatch's test where a mulligan has put the line's card under; and a library that counts on from the one before, in `test_a_deck_drawn_at_random`. So the trap is not all that would show them. `mutations_goldfish_step5_library-1_run4.txt` has both as they are and shows one that raises, not two: the library that counts on is told there as failing at an assertion, because the message of the test that fails first is the binary's own, the trap's.
- **A card that hatches still held to be in the library** was let stand by the tests at first: in the three decks such a card is a permanent and stays on the battlefield, where a line looks first. The hatch's test deals a card that hatches and is none, which the tables allow and no deck of the three has.
- **Eleven more edits**, kept in `mutate_held.py` (2027-01-02, `mutations_goldfish_step5_held_run4.txt`), each failing the test that it is for, ten at an assertion and one at the test's own `pytest.fail`: seven for the source test of the library (a field written, or read, in another file; the library under another name; a function of another file that empties one; a card counted out from another file; a card that hatches not counted out; the lines handed the library to change), three for a run that is stopped, and one for how a test reads a question's turn.
- **What the source test of the library is** (`test_the_library_is_changed_by_its_own_functions_alone`): it counts spellings in the source. Code that changes the library in other words passes it. What would hold it is the compiler, with a namespace of its own for `Library`; that is for the catch-up to `main` (`roadmap.md`).

### Coverage

Of this branch, from every test at 320 games a deck, in processes of their own included: the goldfish's files, 2,806 statements of 18 files, 12 not covered, 99.6%; the least `bench/goldfish_step3.py`, `bench/goldfish_pairs.py` and `adapter/goldfish_trace.py`, 97% each; the others, 1,320 statements of 10 files, 8 not covered, 99.4%; the least `bench/shuffle_share.py`, 98% (`bench/results/goldfish_tests_catchup_step3_run4.txt`, which names each line that is not covered). What follows is of the old branch.

From the quick tests, sides run by the benchmark in processes of their own included: `adapter/run.py`, `adapter/wire.py`, `bench/compare.py`, `bench/compare_stages.py`, `bench/compare_layouts.py`, `bench/held_memory.py`, `bench/python_baseline.py`, `bench/recompute_memory.py` and `bench/shuffle_share.py` 100% each, 1,167 statements (2026-12-29, all seven binaries listed: `bench/results/coverage_threads_acf305fb_run5.txt`). The goldfish's files, from their own tests: 100% each but `bench/goldfish_compare.py`, 99%, `adapter/goldfish_trace.py`, 97%, and `bench/goldfish_parity.py`, 97% (2026-12-31, `bench/results/goldfish_coverage_step5_figures-1_run1.txt`, which names each line that is not covered; the run and why a share can be too low: `results-stage2.md`, Step 5, the table "Check of the whole"). The same shares again for both sets from one run of every test with all sixteen binaries, the first set 1,178 statements by then, both together 3,658, of which 11 not covered (2027-01-01, `goldfish_tests_step5_payable-1_run4.txt`). And from one with all twenty, 3,667 statements, 11 of them not covered (2027-01-02, `goldfish_tests_step5_sets-1_run9.txt`).

Blood: not measured. `blood test` and `blood build` in 0.0.26 have no source coverage, and these checks drive the binary from outside. The nearest tool counts how often each function ran (below, Speed, size, tools).

## One change against another: the verdict

The benchmark of Blood against Blood is `bench/compare_stages.py`. It is a script of its own because `compare.py` times two languages through a Python process a side, with a sampling check in place of equal records; the two share the seeds, the binaries' check and the report's writing.

It times a change of stage 1b against the one before (`--before`, `--now`). A sample is one fresh process of a binary that plays the benchmark's request, 100,000 games in 16 seeded chunks, under `/usr/bin/time -l`. Each number has two pairs: the change, and a control, `before` against itself. Which pair runs first and which side runs first in both alternate, so that four numbers in a row hold each order once (`schedule`). The first number is a warm-up.

- **Figures.** Cycles, instructions and peak memory (maximum resident set size, in bytes: checked against `getrusage` on a process that holds 256 MiB) as `time -l` prints them for the binary; CPU time (user and system) in seconds, off `getrusage`, which counts microseconds where `time -l` prints hundredths of a second, with that of `time` itself in it, about 2 ms; wall time.
- **Interval.** A pair's ratio is now over before. Per deck and figure: the median ratio, with a 95% interval, the 2.5th and 97.5th percentiles of the medians of 10,000 resamples of the pairs (bootstrap, seeded).
- **Verdict**, deck by deck: "gain" when the change's interval lies wholly below the control's, "loss" when wholly above, "within the noise" otherwise. Under 20 pairs there is no verdict but "too few pairs"; the figures are given all the same. Cycles decide. CPU time is judged by the same rule, and a line says where the two disagree. A change is kept when it gains on at least one deck and loses on none; one within the noise on every deck is kept only if it makes the code no harder to read.
- **What it can see.** Two reviewers' simulations, pairs drawn from each deck's pooled ratios and taken as independent, those of run 1 drawn from the ratios made symmetric (each log-ratio and its negative): estimates, not measurements. On run 1's ratios (load 3 to 5) a true gain in cycles at 20 pairs is called a gain about 58, 27 and 13% of the time at 1% (anvil-chorus, zada-hedron-grinder, broodfire-hatchery), 96, 87 and 63% at 2% and about 100% at 3% (drawn without making them symmetric, another reviewer's estimate for broodfire-hatchery at 2% is about 82%, not 63%); on run 2's (load 5 to 9) 43, 28 and 17% at 2%, 90, 53 and 48% at 3%, 99, 80 and 80% at 4% and 100, 95 and 96% at 5%. On run 1's, two identical binaries get a false verdict under 1% of the time a deck. So at loads like run 2's an effect under about 4 to 5% needs more pairs (`--pairs`) or a quieter machine, and "within the noise" on a small change is not evidence of no gain.
- **Noise.** `stage1` against itself on 2026-12-29, 20 pairs a deck, load 5 to 9 (`bench/results/compare_stages_stage1_stage1_run2.json`): within the noise on all three decks, by cycles and by CPU time. The change's medians lie within 0.5% of 1 for both; the intervals, change and control, are 1.6 to 4.4% wide for cycles and 2.4 to 7.0% for CPU time. An earlier run at a load of 3 to 5, with the control always second, had narrower ones and one that left out 1 although both sides are one binary, which only the control kept from passing for a gain (`results.md`, Change 0).

**The goldfish's binaries** are compared by the same functions: `bench/goldfish_pairs.py` hands `in_pairs` of `compare_stages.py` its own table (`goldfish_run.STAGES`) and what plays a deck. The schedule, the clocks, the control, the intervals and the verdict are the ones above; a sample is 100,000 games in the export's 16 chunks, off the binary's own shuffles, with the trace off. Both sides are asked for records, or with `--answer figures` for figures, of which a smaller part of the time is the answer. An answer's sha1 is of its bytes as they were written, for both scripts. What differs:

- **What is kept in step 5**, of a change to the binary's own work: a gain in cycles on at least one deck, beyond the control's interval, over 20 pairs or more, and a loss on none. So change A was judged, and each label of change C but `strict-1`, which the owner decided; change B, an answer of another form, by the rule two points down. A change within the noise on every deck is not kept, however its code reads.
- **What it can tell** (`broodfire-2` against itself, 20 pairs a deck at loads of 7 to 53, and a simulation off its ratios: an estimate, not a measurement; `goldfish_can_see_step5_run1.txt`). A true gain of 5% in cycles is called one in 93 to 100 of 100 runs at 20 pairs, one of 3% in 40 to 89 at 20 pairs and in 77 to 100 at 40, one of 2% in 32 to 91 at 40, and one of 1% in 6 to 37 at 40. So 20 pairs tell about 5% and 40 about 3%, and "within the noise" on less says nothing against a small gain.
- **An answer of another form is another comparison**: `bench/goldfish_answers.py` times figures against the same binary's records, by the same schedule and verdict. With `--end-to-end` the CPU time of the whole decides, on one core and the binary's own shuffles, from the deck's context in memory to the exporter's merged result in memory, and change B was to be kept only for a gain on every deck, beyond the control's interval, over 20 pairs or more, since what an answer of figures saves is Python's work and not the binary's.

**One process against several** is `bench/compare_layouts.py`, with the same schedule of pairs, intervals and rule for a verdict: `before` as 16 processes of one chunk each on one thread, as many at once as the exporter's cap allows, against `now` as one process on as many threads, with `before` again as the control. It has a verdict on the binaries' wall time, which on both sides holds the making and the end of Python's pool of threads, and tells the peaks, the CPU time and the adapter's own time beside it. The sum of the 16 processes' peaks is an upper bound of what they held at once and gets no verdict. (The exporter's own layout today is 16 Python processes of `multiprocessing`, 6,250 games each.)

With `--memory` it has a verdict on the memory held at once and none on time. It has one for each of two measures: resident size, in which pages that processes share count in each, and macOS's footprint, in which they count in none; the footprint is the closer to what a layout needs. The 16 processes stand between an upper bound, the largest sum of the peaks of processes that were there together ("at most"), and an estimate ("at least"): what a sampler beside them (`bench/held_memory.py`, a process of its own, a sweep about every 0.1 ms) read of those that the next sweep still found alive, less 48 KiB each, the furthest that a living process was seen to fall. It is a lower bound only if none fell further between two readings, which is observed and not guaranteed, and "less" holds under that condition. A sample whose own readings show a further fall has the largest process's peak in its place. Every reading is kept, and `bench/recompute_memory.py` makes the figures again from them. "Less" needs the one process's interval below 1 and below the control's against "at least", "more" the same above against "at most"; else "not decided by these measurements". Change 6 was judged by it (`results.md`, Change 6).

## Several binaries against Python: the schedule

`bench/compare.py --labels LABEL ...` times Python and every label listed in one run (one label, `stage1`, by default), for the final run of stage 1b. The sides are Python, then the labels as listed. In a group each side plays the same request once, in a process of its own; `--pairs` is the number of timed groups, by default the least that is a multiple of 2 x sides in every layout (the least common multiple: 2 x sides, unless the layout of one process does not divide it). Each layout, one core, then parallel, then one process, starts with group 0, a warm-up. The last is there when a listed label plays on several threads: Python's pool of 16 workers once more, beside one process of each such label on 16 threads, and no other label. A Blood process plays on one thread in the first two. The report gives the threads of each layout (`threads`).

Who plays which deals: Python plays its own shuffles, from the exporter's 16 seeds; the Blood labels play their own generator's, from 16 seeds of theirs. So only the Blood labels share deals with one another, and their records are checked to be equal; Python's games are other games of the same decks, and the check between the two is one of sampling (4 standard errors).

The order changes from group to group (`schedule`), by a Williams design: with k sides, the first row takes the sides 0, 1, k-1, 2, k-2 and so on, and each group's row moves every side on by one. For an odd k every second k groups run backwards. With `--labels stage1 lto`:

| Group | 1st | 2nd | 3rd |
|---|---|---|---|
| 0, the warm-up | python | stage1 | lto |
| 1 | stage1 | lto | python |
| 2 | lto | python | stage1 |
| 3 | lto | stage1 | python |
| 4 | python | lto | stage1 |
| 5 | stage1 | python | lto |
| 6 | python | stage1 | lto |

So in any 2 x k groups in a row each side stands twice at each position, and within the groups runs twice directly after each other side (counted for 2 to 8 sides, `tests/test_bench.py`). **`--pairs` must be a multiple of 2 x sides**, 4 with one label, 6 with two, 8 with three; any other number is refused. The layout of one process has sides of its own to fit, Python and the labels that can: with today's seven labels 16 fits both; with two labels, one of them threaded, it takes 12. The report counts how often each side held each position in the groups that its figures come from (`positions`).

What is left uneven is the step from one group to the next. With those steps counted too, the warm-up's into group 1 among them, in 2 x k groups:

| Sides | How often a side runs directly after each other side |
|---|---|
| 2 | 2 times, and 2 times after itself |
| 3 | 2 or 3 times; two of the three sides run once after themselves |
| 4, 6, 8 | 4 times after one of the others, 2 times after each of the rest |
| 5, 7 | 3 times after two of the others, 2 times after each of the rest |

So some labels follow Python more often than others: with two labels the second 3 times and the first 2; with three the third 4 times and the others 2; with four the third and the fourth 3 times and the others 2; with five the fourth 4 times and the others 2; with six the fourth and the fifth 3 times and the others 2; with seven, today's table, the fifth (`payment`) 4 times and the others 2. A multiple of these groups keeps the proportions. What following Python does to a sample is not measured.

Per deck, the report holds:

- `figures`, by label: Python against that label, as with one label: loop, engine alone, end to end, parallel, one process (wall and CPU) and peak memory, with the ratio Python / label group by group for the times. For peak memory it gives both sides' figures and no ratio: the two sides' processes are not alike (Results, Peak memory).
- `against_first`, by label after the first: the ratio first label / this label of the same figures, group by group, off the same groups. Above 1 this label is faster, or takes less memory, than the first, the same way round as Python / Blood; `compare_stages.py` divides the other way (now over before).
- `samples`: every raw sample, the warm-up's too, with its `side`, `label`, group (`pair`) and `position`, and the `fingerprint` of its records: Python's merged, Blood's 16 before the merge (the `records_sha256` of `compare_stages.py`).

A void sample leaves its group out for every side, so every ratio of a layout comes from the same groups. This is no verdict on a change: `compare_stages.py` gives that, by cycles and beside a control, which this run has not.

## Stage 2: the harness of the goldfish

Stage 2 ports a second simulator, the goldfish: `simulate_goldfish_game` in `scripts/export_simulation_results.py`, 10,000 games a deck, each with its board and its payments, where the mana engine above plays 100,000 simpler ones. It is another contract, other tables and another binary, and shares with stage 1 the table's form (`Stage`), the check of a binary's sha1 and the timer lines. Its step 0, done, is what the port is held against, and all of it is Python; steps 1 to 3 are the Blood goldfish of anvil-chorus, zada-hedron-grinder and broodfire-hatchery, step 4 is the three on one binary against Python, and step 5, under way, is speed: all in the next section. Since the catch-up's step 2 (2027-01-02) this section describes the harness on the exporter of this checkout, `main`'s at `9c17ef8b`; the next one is the record of the binaries on the exporter at commit `867d9008`. What every run gave: [`results-stage2.md`](results-stage2.md).

| File | What it is |
|---|---|
| `adapter/goldfish_wire.py` | The wire contract, version 2 (docstring): the request, the three kinds of deals, the two kinds of answer (records, or figures with or without an audited chunk), refusals; the rules between the parts of a request and of an answer of records. Of a game it has the work of its mulligan and the work after it apart |
| `adapter/goldfish_figures.py` | The type of a chunk's figures, and the 17 rules that they are held to, each with the statement of `goldfish/`, or the line of the contract, that makes it true |
| `adapter/goldfish_schema.py` | The one walker that holds the exporter's set-up, a request and an answer against what is declared for them: exact types, containers, keys and ranges, each refusal with its path |
| `adapter/goldfish_tables.py` | What a game reads that is not its deal, as tables; the declaration of the set-up that they come from; the check that any tables, built by hand too, are those of such a set-up (`canonical`). It holds what the three decks have. With zada-hedron-grinder came `Fetch`, `Piece`, `Supply`, `Haste`, `ComboLine` (a line that wins, its pieces, the ways to have each, what gives them haste), `ManaOnCast`, `TokenMaker`, `CopyEngine` and `OtherLandsAtMost`. A field marked `LEFT_OUT` is not sent when it says nothing, so the request of a deck without it is the one that the binaries from before the field read. With broodfire-hatchery came `Crack` (a fetch land), `God` and `Symbols` (a creature only at a devotion, and what counts for it), `EntryTriggers`, `HasteSources`, `HatchEngine`, `CombatModifiers`, `reserves` (mana that is kept back), `greatest_power` and `powers`, a combo line's `haste_equip`, and the symbol {R/G} in a cost. What another deck would bring is refused, by the name and path of the feature: What it refuses, below |
| `adapter/goldfish_trace.py` | The payment trace and the work counters, version 2: how both are counted and written, and Python's, taken from outside the exporter. A question says who is paid for, and a mana what limits it. The counters are four and `Searches`, 51 more, one a field; `COUNTED` says what of the exporter each counts, and the docstring what needs one |
| `adapter/goldfish_reference.py` | The reference player: the Python of this checkout on given deals, in the shape of a binary's answer; its decks are `exporter.DECKS`. `without_top_tutors`: a deck without its tutors for the next draw, for the catch-up's steps 3 and 4; step 5 deletes it |
| `adapter/goldfish_merge.py` | From games, or from a chunk's figures, to a chunk's result (`chunk_of_either`); the audit, one chunk's figures held to its records (`check_audit`); and to the published `goldfish` and `comboAssembly` sections by the exporter's own merge |
| `adapter/goldfish_run.py` | Runs a goldfish binary on a request; `STAGES`, the table of the goldfish's binaries, which `run.binary_of` and `run.fault` take as `stages`; `PLAYS`, the decks whose tables each binary reads; `STEPS`, a table of its own for the binaries of the catch-up's steps, which no benchmark takes; `OF_VERSION_1`, the labels of the record, none of which reads a request of today, and `of_today()`, the others, which the benchmarks take; `as_counted_by`, Python's games as a binary is to answer them, which every comparison goes through: with the binary's own count of tries in each part of a game, where that is no more than Python's and is none only where Python makes none |
| `bench/goldfish_reach.py` | Counts the outcomes of every condition that a game can reach, those inside a line among them, in a copy of the exporter made in memory: over a deck's games, or with `--tests` over the games that tests play |
| `bench/goldfish_fields.py` | Python playing from the tables alone (`playing_from`), combo lines, tutors, mana as a spell is cast, the copy engine and broodfire-hatchery's engines among them; with one field at a time saying nothing, how many games change |
| `bench/goldfish_test_inventory.py` | Which of the exporter's own whole-game tests a `dealt` request can replay |
| `bench/goldfish_baseline.py` | Python's timings: one core, and the export's 16 processes |
| `bench/goldfish_parity.py` | Further games, 100,000 by default, Python's against the binary's, one by one, and in how many each figure is not zero; and each chunk's figures, from the libraries and from after the mulligans |
| `bench/goldfish_recorded.py` | The export's 10,000 games a deck as today's Python plays them, in both recorded kinds of deal, with their work, for the steps that hold a binary to them: what tells each chunk again, which games have a mana for one kind of spell, and, from the seed, the games themselves (`recorded`) |
| `bench/goldfish_step3.py` | The check of the catch-up's step 3: the binary of a step against Python, game by game, and which games it refuses, held to what `goldfish_recorded.py` kept |
| `bench/goldfish_compare.py` | Python, this checkout's as it is, and the binary timed in turn: one core, and 16 processes. `--answers`: what the binary is asked to send. Every sample is written as it is taken |
| `bench/goldfish_pairs.py` | One goldfish binary against another beside a control, on the functions of `compare_stages.py`. `--answer`: what both are asked to send. A deck that is stopped prints the samples it had (`in_pairs`) |
| `bench/goldfish_answers.py` | An answer of figures against the same binary's records beside a control, end to end or the binary alone |
| `bench/results/goldfish_profile_run2/scripts/` | The profile and the allocations of a game, by `sample` and `blood profile` (`profile.sh`, `allocs.sh`) |
| `bench/results/goldfish_step2_scripts/` | Step 2's scripts: its profile, allocations, pairs of two binaries, ablations, edits of the source and of the Python, payments and reach. And four that hold the port to the work that Python does: `exits.py`, every place where the source can stop early beside what Python does there, and every loop; `searches.py`, three kinds of question, counted on both sides before the counters of step 3 did (it fits `zada-3`'s source alone); `passes.py`, how many elements each pass of Python's goes through and how many the port does; `seen.py`, which edits that no game shows the list of `exits.py` does |
| `bench/results/goldfish_step3_scripts/` | Step 3's scripts: `counted.py` (which counter shows a search left out or added), `totals.py` (how often a deck does what each counts), `counting.py` and `ablations.py` (what the counters, and what else the third deck brought, cost), `assignments.py`, `passes.py` and `left.py` (the assignment search, the passes and the reach), `edits.py` with `mutate.py`, `python_edits.py`, `replayed.py`, `hands.py`, `forms.py` and `written_first.py` (edits against the tests), `random_decks.py`. The profile, the allocations and `exits.py` stay in step 2's folder |
| `bench/results/goldfish_step4_scripts/` | `summary.py`: the tables of step 4 off the samples of `bench/goldfish_compare.py`, over both Pythons, Python's part, for a run or for runs of a deck pooled, and how two differ |
| `bench/results/goldfish_step5_scripts/` | Step 5's scripts. Where the time goes: `adapter_parts.py`, `binary_phases.py`, `groups.py`, `parts_summary.py`, and with an answer of figures `figures_parts.py` and `figures_cpu.py`. The pairs: `can_see.py`, what a number of pairs can tell. The change that was not kept: `kept_attackers.patch`, `given_back.sh`. The figures: `compared.py` with `compared_refusals.sh` and `without_rounds.py`, the tables against Python; `histograms.py` with `by_sorting.patch` and `histogram_ratios.py`, two ways to count; `enum_spellings.py` and `enum_fields.py`, names spelt as objects. The search for a payment: `trials.py`, the forms tried: the labels' own binaries, and the others built off their patches in `bench/results/goldfish_step5_trials/`; `list_lengths.py`, how long its lists are; `tries.py`, how often it tries. The lines and the assembly's costs: `line_work.py`, how much there is to do for them; `line_trial.py`, one form of a change, its patch, sha1 and every count kept, and with `again` kept patches built anew; `left_out.py`, the arithmetic on what Python could leave out too. Edits against the tests: `mutate.py`, `mutate_pairs.py`, `mutate_figures.py`, `mutate_answers.py`, `mutate_label.py` (a label's own edits, for each from `strict-1` on), `mutate_held.py` (the source test of the library, a run that is stopped, the turn of a question), `mutate_end.py` (what is said and held of the tries), `on_another.py` (a label's tests on another's binary), `figures_mutants.py`, `violations.py`, `line_ends.py`, and `figures_acceptance.py`, the acceptance tests on the stand-in. And `builds.sh LABEL OUT`: a label's source built three times, `blood check` and `blood lint`, into a new file. `allocs.sh` and `profile.sh` stay in step 2's folder and take `ANSWER=figures`. **What the profile scripts cannot tell**: `groups.py` files each function of `Pool` and of `Library` by its name and stops at one that it does not know, but a new function of another type that has a pattern of its own, `Game` for one, goes to that pattern's group unasked; and `shares.py` of step 2 names the search by hand and says nothing of a function it lacks |
| `bench/old_suite.py` | The old branch's tests at its head, in a clone of their own: every listed binary built from its commit and held to its sha1, then the suite. How many files each build put into its own empty cache is in its log. It removes the clone only once its commit was checked out and git has found nothing changed or new in it; else the clone is left and named. `tests/test_old_suite.py` holds it on a repository made up there |
| `bench/results/goldfish_catchup_scripts/` | The catch-up's scripts: `rule_off.py` (the games without the tutors for the next draw against those of the commit before them, and the games as they are against the pin's), `mutate_harness.py` (edits of the harness against its tests), `exits.py` (step 2 of the stage's script of that name for today's source and exporter: every early exit with its verdict) and `stand_in_records.py` (what those of the mana engine's benchmarks write down of a stand-in's games, played without it) |
| `bench/results/goldfish_catchup_step3_scripts/` | `mutate_blood.py`: edits of the Blood source and of the check against the tests of step 3, each of the source built; `picked.py`, its pytest plugin; `run1_binary.patch`, which gives the source of the binary of the check's run 1 again; `for_step_4.py`, what step 3's binary takes and step 4's has to play otherwise or refuse |
| `tests/test_goldfish_blood.py`, `tests/test_goldfish_step3.py` | The binary of the last step beside Python: the export's games, games made by hand, what is refused; and the step's check on binaries that are wrong |
| `tests/test_goldfish_reference.py`, `_schema.py`, `_tables.py`, `_wire.py`, `_recorded.py`, `tests/goldfish_records.py` | The harness's tests, and what the goldfish's tests share. None needs a binary |
| `bench/results/goldfish_catchup_memo_trial/` | How often Python tries a payment at `c68189dd` with what it found kept and with nothing kept, and its search for castable sources: the script, `measure.py`, which reads the exporter of that commit unpacked beside it as `main/`, and what it gave |
| `tests/test_goldfish_bench.py`, `tests/test_goldfish_pairs.py`, `tests/test_goldfish_answers.py` | The benchmarks' tests, on labels of their own (`tests/goldfish_labels.py`) that the stand-in plays; what every benchmark's run shares, its results file among it, is in `tests/test_bench.py` |
| `tests/test_goldfish_source.py` | Three checks of the source's text: who makes an id, who changes the library, and the early exits |
| `tests/test_goldfish_figures.py` | The figures and the audit on Python's side: each rule seen to refuse an answer that breaks it alone, through the stand-in; each rule's quoted statement still in the source |
| `tests/goldfish_stand_in.py` | A binary's stand-in, a program that reads a request of version 2: Python plays it from its tables and nothing else, and a chunk's figures and the refusals are written there from the contract. Its own shuffles are Python's off other seeds. `keeping`: the same, asked once for each request, for a benchmark's many samples |
| `tests/test_goldfish_replayed.py` | 60 of the exporter's own tests, unchanged, each game played again by Python from the tables that its request would hold: the 47 of before the catch-up, all there on `main`, one under another class's name; 11 of `tests/test_top_tutors.py`; and one each of the mulligan's rule and of what a pool remembers. And two hands of its tests that replace a function inside the game and so cannot be replayed, held to literals worked out by hand from those tests |
| `results-stage2.md` | The ledger of stage 2 |

**Version 2 of the contract** (the catch-up's step 2; read by the binaries of its steps since step 3). Declared where version 1 was, in the docstrings and dataclasses of `adapter/goldfish_wire.py`, `goldfish_tables.py` and `goldfish_trace.py`:

| Part | What is new | What of the exporter it holds |
|---|---|---|
| A card | `placed_as_colourless`; `pays_life`; `mulligan_source` | the land order counts no colour of it; a fetch land finds it after an equal that costs no life; beside the lands, what a hand can cast to be kept |
| The tables | `mulligan_lands`, `mulligan_source_lands`; `limited_mana`, by card the spells that its mana is for and what it is for anything else; `top_tutors`, by card what each can find | `mulliganLands`, `mulliganSourceLands`, `oneKind`, `topTutors` |
| The set-up's check | the numbers of the mulligan's rule, as the mana engine has them: two mulligans, one land at the least, five at the most, two sources (`goldfish_tables.ENGINE`) | another rule on `main` is refused |
| A question | who is paid for: a spell by its card's number, an ability (`a`), or nobody (`-`), where the whole pool is asked; the whole pool either way, each mana with its limit (`l13/C`: of card 13's entry in `limited_mana`, {C} for anything else) | `paying_for`, `Limit` |
| A game's work | two parts, `mulligan` and `work`, each counted, numbered and digested from nothing. The second is that of the same game of `Dealt` | `commander_mulligan_goldfish`, and the rest |
| The counters | 55, where version 1 had 48. Gone with their lines: `land_play_score`, `present_colors_played`, `crack_target_entry`. New, each by the function of the exporter that it counts the calls of: `land_ranks`, `land_place`, `colours_out`; `paying_for`; `any_payment` (`GoldfishManaPool._any_payment`, the one try of a question); `castable_sources` (`goldfish_castable_sources`), `opening_turn` (`OpeningLine.next_turn`), `opening_casts` (`OpeningLine.casting`); `mana_left_over` (the tutor's step entered), `top_tutor_choice` (a choice asked) | `goldfish_trace.COUNTED` |

`allocate` is entered from `pay` alone in the exporter, so a port that counts it where it asks whether a cost is payable counts too many. **The tries are those of a search that remembers nothing**: the exporter keeps the answers of its payment search while a pool's mana stands, and the recorder has it forget before each question (`goldfish_trace.recorded`; the owner's reading of "no more tries than Python's", 2027-01-01). Nothing else that is recorded moves with it, in 10,000 games a deck.

**Still refused**, by name, since none of the three decks has it: what version 1 refused, and a card that turns a mana into others (a filter land, a Signet: `manaConverts`); a land with two faces; a deck's own order of lands; one-shot mana; a mana for one kind of spell that is nothing for anything else, or that the mulligan takes for any, or beside a card that makes every creature every type; a tutor for the next draw beside a card that takes the draw away (Necropotence, Theater of Horrors), or beside a commander who cascades, copies, makes tokens or amasses.

**The deals** (`Deals` in `adapter/goldfish_wire.py`). `Seeded`: the binary shuffles, from one seed a chunk, so a game depends on those before it in its chunk. `Orders`: the one to three libraries that a game's shuffles gave, recorded from Python. `Dealt`: a hand and a library, from after the mulligan, for built cases and for tests of the exporter played again. A test of the exporter may deal other cards than the decklist it passes (35 do): its replay gives the dealt cards as the decklist, beside the test's own context.

**What it checks**

- **Python against itself**, for all three decks (`tests/test_goldfish_reference.py`): games recorded, played again from their deals alone and merged give the exporter's own chunks and the committed sections of `simulation.json`, at 10,000 games a deck. So a binary that gives the same games gives the published figures. The same games with what the payment search remembers and without; each game's two parts; and the counts against what the interpreter sees.
- **The tables**: they are held to be what the exporter's set-up gives, field by field, and a set-up that the port does not play is refused with the path to the reason. Python plays the export's games of each of the three decks from its tables and nothing else with the same libraries, records, questions and counts of work (`test_the_tables_alone_give_the_same_games`; 10,000 a deck: `bench/results/goldfish_tables_catchup_run1.txt`). Every sum that a game makes of their numbers stays within 2^31 - 1 (`goldfish_tables.together`; the counts of `Work` have 64 bits).
- **A request**, when it is built (`goldfish_wire.request_of`) and again when it is sent (`goldfish_run.played`, `goldfish_wire.encode`), since a list of it may have changed between the two.
- **An answer of records**, whole, before any of it is used: each value of each game for its type, range and keys, and each game's figures against each other, its deals and its tables (`goldfish_wire.game_fault`).
- **An answer of figures is held as a sum, not game by game.** The request may ask for `"answer": "figures"`: for each chunk, by turn, the values that each of seven numbers has and in how many games, five counts, and the games that have each assembly line. No game is in it. Its types, ranges and keys are checked, and each chunk's sums by 17 rules (`goldfish_figures.RULES`) that hold for any games of these tables. Figures that some games could give pass, those of this chunk or not: a field's histogram in another's place, a turn's in another's, one game's error that another's hides.
- **With `"audit": n`** the records of chunk `n` come too, are held to all that an answer of records is, and that chunk's figures must be theirs (`goldfish_merge.check_audit`). It finds those faults in its one chunk. Where nothing else chooses the chunk, `goldfish_wire.audit_of` does, off the first seed.
- **The owner accepted the check of the sum for this experiment alone** (2026-12-31), as an exception to checking everything that comes from another program. What stands in for it is the parity of the figures with Python's own games, on the export's 10,000 and 100,000 further games a deck. The audit is the alternative, built and measured, and is the default if the exporter is ever to call a binary: wiring it opens the question again.
- **Fidelity**, beside equal records: the payment questions of a game in their order with their answers, as a count and a digest or in full, and how much of 55 kinds of work it does: how often four functions are called, and the 51 counts of `Searches`; each of the mulligan and of the rest apart. One of the 55, the tries of a search (`match`), is held to be no more than Python's in either part (`goldfish_run.as_counted_by`).

**Its limits**

- **What may be sent to it.** The harness checks everything the adapter can send and the declared kinds; stranger hand-built inputs are a listed limit (owner, 2026-12-29). The rest of this list says which are known.
- **`run.started` and `wire.encode` check nothing** when they are called directly: neither is for a goldfish's request. Build it with `request_of` and send it with `goldfish_run.played`.
- **A `Reducer` built by hand** may name a set of cards that no filter of the exporter's gives: the tables do not hold the filter.
- **A built case calls Blood outside `playing_from`'s block.** Within it the exporter's module holds the tables' values and stand-ins, so a request is refused there, one that is right too (tried on 2026-12-29, raw output not kept). Edit the tables (`dataclasses.replace`), have Python play them inside the block (`goldfish_reference.play`), leave it, then build and send the request.
- **Equal games of a deck show what that deck has.** Two of the four counts of work were wrong while every game of both decks was right: decks drawn at random found them, not the 10,000 games of either (`results-stage2.md`, Two counters that were wrong while every game was right). Step 3's found three faults of the game itself, each in what no game of the three decks can show, however many are played; the third by 4 decks of 3,200, where the suite's 40 of a kind did not meet it (there, Three faults that no parity game shows). So a step that adds a feature adds a kind of random deck in which it meets the others.
- **What no game shows** (measured on the exporter at `867d9008`, and to be measured again when a port plays today's rules; the random decks are the old branch's and come back with step 4). Of anvil-chorus's fields, 320 games show nothing of `vigilance`, `enters_tapped` and `search.types`, and seven say nothing in this deck: `cost.U`, `cost.B`, `cost.R`, `cost.G`, `cost.C`, `mana_delay`, `tap_used`. Equal records of this deck would not tell that a port reads them wrongly: the decks drawn at random (`tests/goldfish_decks.py`) draw each of them. Some others show in ten games or fewer (`results-stage2.md`, What anvil-chorus's games show of each field). Of zada-hedron-grinder's, 320 games show nothing of ten that say something, `mana_delay`, `tap_used` and a combo piece's `cast_from_hand` among them; the random decks and built cases hold all ten (there, Fields that do not vary). Of broodfire-hatchery's, nothing of five: `cards.colours`, `is_legendary`, `vigilance`, `library_basic` and `tap_used`; the random decks draw each (there, in Step 3, Fields that do not vary).
- **`comboLethal` is 0 in every game of anvil-chorus**, and its assembly line is assembled in 63 of the export's 10,000. What shows them are the two others: `comboLethal` is seen in 644 of zada-hedron-grinder's 10,000 games and its two assembly lines in 504 and 1,625, in broodfire-hatchery's in 721, 1,407 and 794 (`bench/results/goldfish_recorded_catchup_run1.txt`).
- **Fidelity is of questions and counts.** The order of work inside one question is left to review. Work that is skipped shows only where it has a counter: a search, or a part of one, that differs inside a call that both sides count shows in none (What "equal to Python" means here, below). The digest is a CRC-32, to find differences. A question's text leaves out a pool's `added`, which no question reads and `availableMana` shows; `refresh_pool` is counted whether or not the board has changed.
- **A clock around `goldfish_run.played` counts the check of the request**, which walks every card of every recorded game. The binary's own `loop_ns` does not.
- **The reference player's own runs at 10,000 games, of step 0, kept no digest of the records**, only equal summaries. Its test prints one now, the sha256 of each deck's games in play order; the next such run is the first to have it. The Blood binaries' runs have theirs, a sha256 a deck (`results-stage2.md`, "The same checks on the new binary", steps 1 and 2, and "The plan's list", step 3).

**To add a deck or a field**

- A new field of the tables takes three entries: its type in the dataclass, its key in `SET_UP`, its way back in `set_up_of`. `canonical` refuses the first deck or case that uses it when one is missing, and `tests/test_goldfish_schema.py` fails until its hand-kept lists say what is right there. A feature that brings a sum of its own adds it to `together`.
- A search, a scan or a count that a new feature brings, and that Python makes also where its answer is known already, takes a counter of its own: a field of `Searches`, its place in `COUNTED`, and the same field in `trace.blood`, added to in the function that makes the scan.
- Two more reads are not supported and stop a game: `urzaKeep`, and a type word other than "Creature", "Legendary" and "Land". None of the three decks needs them for the export's 10,000 games: none of zada-hedron-grinder's or broodfire-hatchery's comes to such a read (`bench/results/goldfish_reach_zada-hedron-grinder_run2.json`, `goldfish_reach_broodfire-hatchery_run2.json`; for `urzaKeep`, `urza` is false each time that lines 7227 and 7252 of the exporter ask).

### The binaries of the catch-up's steps

`STEPS` in `adapter/goldfish_run.py`, a table of its own in the form of `STAGES` (Labelled binaries). Each reads version 2 of the contract whole, plays a part of today's rules and refuses a request, or the game in which it comes up, that needs the rest: `goldfish/unplayed.blood` lists what it refuses (`Unplayed`: a mulligan, a tutor for the next draw, mana for one kind of spell). **One rule it plays the old way and does not refuse, until step 4**: how much mana a turn is said to have had (`availableMana`) where a source's mana leaves the pool and comes back. Python counts what is more than the most that the source was ever credited with, the binary what is more than is in the pool now (`Pool.refresh`), so each return of a source's mana adds again, and it can say more. No game of the check shows it: `availableMana` is part of each record, and the records of all its 28,064 games are equal. Of the 1,936 games that it refuses nothing is known. Tables that the adapter accepts can (`results-stage2.md`, The catch-up, Step 3, For step 4's build). **No benchmark takes a label of this table.** The binary that plays all of today's rules gets its row in `STAGES` with step 7.

| Label | Source | Flags | sha1 | What it is |
|---|---|---|---|---|
| `rules-1` | `goldfish/` at the commit of step 3, `PENDING` in the table until the commit after it names it | `--lto thin` | `750d6b50` | Step 3: who a payment is for, the order of lands, the find that costs no life; games from after their mulligans |

Build it from the working tree, from the repository root; the recipe for an older label is the record's (Its binaries, below), with the commit of the entry:

```bash
cd experiments/blood-engine/goldfish && mkdir -p build/rules-1
BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0 ~/.blood/bin/blood build --lto thin -o build/rules-1/goldfish
shasum build/rules-1/goldfish     # 750d6b506f6ac950cf573d1a1bbf3bcd74157026
```

**What the tests hold it to**: the export's games from after their mulligans, without the tutors for the next draw, each as Python plays it (`goldfish_step3.held`), and that it refuses the games in which a mana for one kind of spell comes into the pool, those that the record of step 2 names, one by one; each question in full with who is paid for; games made by hand for each term of the order of lands; each refusal. What they fail on: `mutate_blood.py`. What they do not show: `results-stage2.md`, The catch-up, Step 3.

## Stage 2: the Blood goldfish

*The record of the binaries on the exporter at commit `867d9008`, as written on the branch `worktree-blood-engine`: its tests, commands and counts are those of that branch's head (This branch, and the record, above).*

`goldfish/` plays the whole goldfish game of three decks, anvil-chorus, zada-hedron-grinder and broodfire-hatchery, on one binary, from the mulligan to the last turn, on a request of `adapter/goldfish_wire.py`: 5,379 lines of Blood 0.0.26 (2,552 for anvil-chorus alone, 3,578 with zada-hedron-grinder, 5,040 with broodfire-hatchery and before the answer of figures, 5,208 with it, 5,270 in `payable-1`), written for Blood from the start, with cards and permanents as typed numbers and structs in place of Python's dictionaries. One process, one thread: it plays a request's chunks one after another. Set-up, the merge and the output stay in Python, and nothing outside this folder calls it. What every run gave: [`results-stage2.md`](results-stage2.md), Steps 1 to 5.

### Its binaries

`STAGES` in `adapter/goldfish_run.py`, thirteen entries today, of the same form as the mana engine's and with the same check of the sha1 (Labelled binaries):

| Label | Source | Flags | sha1 | What it is |
|---|---|---|---|---|
| `anvil-2` | `goldfish/` at `80294ccc` | `--lto thin` | `87212baa` | anvil-chorus, the whole game |
| `zada-3` | `goldfish/` at `0d4fe4a6` | `--lto thin` | `d2910bcb` | anvil-chorus and zada-hedron-grinder, the whole game of each |
| `broodfire-2` | `goldfish/` at `78d35e91` | `--lto thin` | `b31b5f4b` | The three decks, the whole game of each, with the 44 counts of its searches |
| `figures-1` | `goldfish/` at `55809d15` | `--lto thin` | `38937073` | The same games, and beside the answer of records the one of figures. Step 5's change B, kept |
| `strict-1` | `goldfish/` at `6bb0c4b2` | `--lto thin` | `79c42bb5` | The same, with a request held to the contract in two places more (What it refuses, below). Kept by the owner's decision; no gain in speed, and none meant |
| `insert-1` | `goldfish/` at `b34d8916` | `--lto thin` | `35bd7227` | The same games. Change C: the lists of a search for a payment are put in order as they are filled. Kept |
| `passes-1` | `goldfish/` at `6f68b42a` | `--lto thin` | `f5eb5ba4` | The same games. What each try of a search did again is done once a question. Kept |
| `tries-1` | `goldfish/` at `6103e827` | `--lto thin` | `e798da8d` | The same games and payments, with fewer tries than Python: a search ends with the first payment it finds. Kept |
| `payable-1` | `goldfish/` at `eacd794c` | `--lto thin` | `ee9535ea` | The same games and payments, with fewer tries yet: whether a cost is payable is asked of the first try alone. Kept; fewer cycles than `tries-1` on zada-hedron-grinder and broodfire-hatchery (by CPU time within the noise on zada-hedron-grinder), within its noise on anvil-chorus |
| `fetches-1` | `goldfish/` at `16bc5a17` | `--lto thin` | `0ab5f4da` | The same games, payments and tries, as of each below. Change C's second group: the library is gone through for an open slot of an assembly line only once a tutor for it is in the hand, and no set is made of it. **Less work than Python, in what nothing counts.** Kept: 1.35x, 1.34x and 1.29x fewer cycles than `payable-1` |
| `zones-1` | `goldfish/` at `ce9736f9` | `--lto thin` | `a7077519` | The hand and the battlefield are read into sets once for all the lines that are priced together, not once a line. **Less work than Python, in what nothing counts.** Kept: within the noise of `fetches-1` on anvil-chorus, 1.09x and 1.06x fewer cycles on the two others |
| `library-1` | `goldfish/` at `ecc4f5ad` | `--lto thin` | `dbcaa338` | Which cards the library holds is kept as they leave it, where each piece was searched for. **The same counted work faster**; that Python could keep such a set too is inferred. Kept: within the noise of `zones-1`, 1.11x and 1.01x |
| `sets-1` | `goldfish/` at `db131c66` | `--lto thin` | `15227df3` | A line's cards are sets, held against those of the hand, the battlefield and the library; what no card in the hand can bring is passed over. **Mixed**: the share of its fall in instructions that is work left out: on anvil-chorus the change is too small to divide; 31.4% on zada-hedron-grinder; on broodfire-hatchery about a third by the same count, but the two builds are 0.7% apart, and two pairs of builds of the same code were 0.3% and 0.4% apart on this deck and up to 0.9% on another, so the share is not firm. Kept: within the noise of `library-1`, 1.12x and 1.02x; on anvil-chorus 0.14% fewer instructions all the same. The latest kept label, and what the source as it stands builds |

`PLAYS`, beside it, says which decks' tables each reads; the tests run every binary on every deck of its own, so anvil-chorus's games are held on all thirteen, zada-hedron-grinder's on twelve and broodfire-hatchery's on eleven. (The multiples in the last four rows are in the order anvil-chorus, zada-hedron-grinder, broodfire-hatchery, each label against the one before it: Its figures, below.) `anvil-2` and `zada-3` stay for that, and because their figures are the ones on record for their decks; each refuses the tables of a deck that came after it, whose parts it has no field for. Neither counts the searches, so what it answers is compared without them (`as_counted_by`). Asked for figures, the three before `figures-1` refuse the key and play nothing. The scripts of `bench/` that take one `--label` have `broodfire-2` without it, but for `goldfish_answers.py`, which has the last that sends figures, `sets-1`.

Four labels came before these and are not listed: `anvil`, two builds of which did less than Python at five places; `zada` and `zada-2`, the first two of step 2, of which `zada-2` did less at three; and `broodfire-1`, which did less at six places and more at one. Their source has no commit; the ledger keeps their sha1s and figures (`results-stage2.md`, Work that the first binary left out, Work that `zada-2` left out, and Searches that `broodfire-1` left out). A fifth, `kept-attackers`, is step 5's first change, which was not kept: `bench/results/goldfish_step5_scripts/kept_attackers.patch` on `broodfire-2`'s source gives it again.

`goldfish/` in the working tree is none of these labels' source: since the catch-up's step 3 it is `rules-1`'s. Each of these is built from its commit, by the recipe at the end of this section.

Git ignores `goldfish/build/`. The file's name must stay `goldfish`: built from another folder, into another, and with an empty cache the source gives the listed sha1, under another file name it does not (`bench/results/goldfish_builds_87212baa_run1.txt`; all but the other name again with `zada-3`, `goldfish_builds_d2910bcb_run1.txt`, with `broodfire-2`, `goldfish_builds_b31b5f4b_run3.txt`, with `figures-1`, `goldfish_builds_38937073_run1.txt`, and with each label since, `goldfish_builds_step5_LABEL_run1.txt`).

A commit cannot hold its own hash, so an entry is made in two, as the mana engine's are:

1. The source is committed with its entry in `STAGES`: the sha1 of the binary that was measured, and `"PENDING"` for the commit.
2. The binary is built again from that commit, off `git archive` in an empty folder, into the entry's place, and must have the listed sha1. Then the next commit writes the hash in place of `"PENDING"`.

The same recipe builds a listed binary once `goldfish/` has changed, as it has for each of them. From the repository root, with the commit and the label of the entry (`zada-3`: `0d4fe4a6`; `broodfire-2`: `78d35e91`; `figures-1`: `55809d15`; `strict-1`: `6bb0c4b2`; `insert-1`: `b34d8916`; `passes-1`: `6f68b42a`; `tries-1`: `6103e827`; `payable-1`: `eacd794c`; `fetches-1`: `16bc5a17`; `zones-1`: `ce9736f9`; `library-1`: `ecc4f5ad`; `sets-1`: `db131c66`):

```bash
commit=80294ccc folder=goldfish label=anvil-2 flags=(--lto thin)
out=$PWD/experiments/blood-engine/goldfish/build/$label
source=$(mktemp -d)
git archive "$commit" "experiments/blood-engine/$folder" | tar -x -C "$source"
mkdir -p "$out"
(cd "$source/experiments/blood-engine/$folder" &&
 BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0 ~/.blood/bin/blood build "${flags[@]}" -o "$out/goldfish")
shasum "$out/goldfish"     # anvil-2: 87212baa3f4d4af40cdcc580175acd6edba62a95; zada-3: d2910bcb8afa4c34303e830abed6331c9a4fc851;
                           # broodfire-2: b31b5f4b392f55d77a6bf54281f6edd92df6b25d; figures-1: 389370737dbbfb3b2976552b63b0f70799c56dc9;
                           # strict-1: 79c42bb54ba01e2c7da013b39ced3630c8838379; insert-1: 35bd7227353acad881d2294aac0f87f7047708e3;
                           # passes-1: f5eb5ba4e679fef2e5d36b62a2401e56bd050493; tries-1: e798da8d0a45dd9ebbf1bbff04e757c28e0b9d1c;
                           # payable-1: ee9535ea83bc6379a93f12ac36675e0c20af2f6b; fetches-1: 0ab5f4da606ea4890da89d7f1c0e0ccd82ad5af2;
                           # zones-1: a7077519df1278f6fcae6d15b8b6a2c1aa782c3f; library-1: dbcaa338cd7e9cd3548c871f9e8047274ed2e91b;
                           # sets-1: 15227df3a7597c6f27ccad90d8fea44cb13675c2
```

### What "equal to Python" means here

The port equals Python in every decision, every question of a payment with its answer, and every counted kind of work but one: the four counters of step 1 and 44 counters of searches, compared game by game on the export's 10,000 games and 100,000 further ones of each deck. The one is how often a search for a payment tries (`match`, one of the four), which is Python's up to `passes-1` and less from `tries-1` on. The port is written with typed ids and structs, not line for line. It does not do all that Python does. Four things are left out or done otherwise, each accepted by the owner:

1. **Bookkeeping passes over dictionaries are not repeated** (decision 5, 2026-12-30). This departs from the plan's words, "no work is removed before step 5".
2. **Sums are made once, or kept as they grow** (decision 7, 2026-12-30). For zada-hedron-grinder the mana costs of a combo line's ways are added up in set-up, 221 sums a game, 5,298 additions, and 103 running totals a game are kept as the ways are chosen, where Python adds each up again from the first (807 additions). The two other decks have neither.
3. **Small look-ups that nothing counts may be made differently from Python's** (decision 8, 2026-12-31): a test whether a card is there, a short scan, the order of the two, where no decision, no question of a payment and no counter depends on it. Those known are listed: five, the tests of four sets that are always empty, and since the labels of change C's second group one for each of them (`results-stage2.md`, "Searches the port makes differently, known"): no set of the library for an assembly line, the hand and the battlefield read once for the lines priced together, the library's cards kept as a set, and a slot or a piece passed over that no card in the hand can bring. That there are no more is not claimed. A search that has been restored and has a counter stays as Python makes it.
4. **A search for a payment makes fewer tries than Python's where the answer cannot change** (decision 13, 2027-01-01; `results-stage2.md`, Tries of the search that the port leaves out). Since `tries-1`: none of the one choice where no creature could attack, none of the choice that pays a second time, and none of the other choices of as much combat after it. Since `payable-1` also none after the first where only whether a cost is payable is asked. Tries a game in the export's 10,000: 86.8, 119.9 and 137.9 in Python, 29.1, 40.4 and 53.5 in `payable-1` (`goldfish_tries_step5_run1.txt`, which ran `insert-1` to `payable-1`). The four labels after it are compared with the label before on 160 games a deck and kind of deal, where the tries must be equal, neither more nor fewer (`test_each_trace_each_deal_and_an_answer_that_is_named`), and on 110,000 games a deck they are held to no more than Python's; no count of theirs over the export's games is on record. Python could leave them out too.

What is held of those two labels and of the four after them, which are `goldfish_run.FEWER_TRIES`, and how closely:

| | Held to | Where |
|---|---|---|
| Records, each question of a payment with its answer, the 47 other counters, `payments` (how often a search is begun) among them | Python's, exactly | every comparison with Python |
| The number of tries of a game | a bound: any number from 1 to Python's, and 0 only where Python makes 0 | the same (`goldfish_run.as_counted_by`): the export's 10,000 games and 100,000 further ones of each deck (`goldfish_parity.py`), and the tests' games beside Python's |
| the same | for `tries-1` and `payable-1` a bound: no more than the label's before. For the four after them the label's before, exactly | `test_each_trace_each_deal_and_an_answer_that_is_named` alone: 160 games a deck, in four chunks of 40, for each of three kinds of deal. The comparison of 100,000 games with the label before has the trace off and sees no count |
| the same | the exact number, worked out off Python's own tries | `test_how_many_tries_a_search_makes`: 120 games a label, 40 a deck, by each game's total |

So a wrong number of tries from 1 to Python's, with right answers, shows in those 120 games alone, and there only where two errors do not cancel within a game; or in those 160 too: for `tries-1` and `payable-1` where it is above the label's before, for the four after them wherever it is not the same.

(Decision 6, 2026-12-30, is the order of the decks: zada-hedron-grinder, then broodfire-hatchery.) A payment that has to keep only what costs nothing asks the pool for it, as Python does; `zada-3` leaves that question out. Any ratio against Python is of the port under this policy; how much of `payable-1`'s is item 4, how much of `sets-1`'s items 3 and 4, and what Python could have too: Its figures, below.

**How much of the bookkeeping is left out is an approximate inventory by counts of elements, not a measurement** (`results-stage2.md`, What the port does not repeat, counted, in Step 2, after its first review, and in Step 3; What the port does not repeat, measured again). An element is one step of a loop over a list, a set or a dictionary. Python's counts are exact for the games counted, 320 of each of the first two decks and 1,600 of broodfire-hatchery; which loop of the port's stands beside a pass, and that none does, is by reading.

| Elements a game that Python goes through | zada-hedron-grinder, beside `zada-3` | anvil-chorus, beside `zada-3` | broodfire-hatchery, beside `broodfire-2` |
|---|---|---|---|
| **Left out** | **about 18,400 of 38,978 (47%)** | **about 8,300 of 18,127 (46%)** | **about 12,800 of 35,605 (36%)** |
| over a value that the encoder refuses unless it is empty | 7,800 | 4,800 | 7,000 |
| kept, sorted or gone through in another way | 4,600 | 3,500 | 5,900 |
| the 221 sums that the encoder makes once | 6,000 | none | none |
| Done differently, the port doing other work in its place | 2,200 | 1,000 | 1,900 |
| In passes of fewer than 20 elements, which nobody looked at | 150 | 150 | 250 |

The rest is the same by reading, or gone through by the port too; of the passes that nobody looked at neither is said. An element of one pass is not worth one of another, so these are no shares of the time: **what repeating the work would cost is not measured.**

**The counters of the searches.** A search that stops where Python goes on, or that is not made because its answer is known, gives the same records, questions and four counts. That happened in each of the three steps, and reading the two sources side by side found it each time. So since step 3 each search, scan or count of the zones, the board, the lines or the payments that Python makes also where its answer is known already takes a counter of its own, 44 in all (`Searches`, in `adapter/goldfish_trace.py` and `goldfish/trace.blood`); the small ones found after that have none, and are the list of item 3.

- **Python's side is the exporter's own code**, neither changed nor wrapped for this: the interpreter reports each entry of a function (`sys.monitoring`), or each time that one word of one line is come to. A line is found by its text, which has to be there once, and the word by its place among the line's instructions. Two of the 44 are counted at the statement beside theirs, since their own line is there twice.
- **What they found in `zada-3`**: one search of a payment too few, for a hold that costs nothing (670 in 250 of zada-hedron-grinder's 10,000 games, 0.09% of those searches; 31 in 30 of anvil-chorus's), and one search for the ways of a line too many, of a line that lacks nothing (6,832 in 484 games, 0.73%; 124 in 33). No record, question or decision differs (`results-stage2.md`, What the counters found in the landed port).
- **What reading found after them** in the first binary of step 3, `broodfire-1`, whose 23 counters were then equal in 110,000 games a deck: six searches left out and one added. `broodfire-2` makes the seven as Python does, and each has a counter (there, Searches that `broodfire-1` left out).
- **What they do not see**: a search, or a part of one, that differs inside a call that both sides count; how far a search goes in such a call; and whatever has no counter, the known look-ups of item 3 among it. For those there is reading alone.
- **What they cost**: +0.8% of the instructions for broodfire-hatchery, +0.9% for anvil-chorus and +1.5% for zada-hedron-grinder, 100,000 games on the binary's own shuffles, one core. What they cost in time was not measured. They stay in the timed binary; the Python that is timed counts nothing.

`counted.py` (How to run everything) says which counter shows a search that is left out or added again. Beside the counters a test reads the source's text: **`test_every_early_exit_has_a_verdict`**, in the quick suite, runs `exits.py`: in twelve files of the source, by name (`game`, `hatch`, `combat`, `library`, `casts`, `holds`, `lines`, `payments`, `pool`, `board`, `mana` and `deals`), every line with a `return`, `break`, `continue`, `.any(`, `&&` or `||`, 228, with what Python does there (133 stop where Python stops, 63 pass nothing over, 21 ask the same by another structure, 7 differ in a search that nothing counts, 2 leave something out, and at 2 Python goes on with tries that are counted, item 4; the seven are the first four of the look-ups of item 3 and three of `sets-1`'s in `lines.blood`, and the fifth look-up stands under another structure), and 159 loops, with two more among the 228 for the exit in their condition (`goldfish_exits_step5_sets-1_run1.txt`). A new exit, a new loop and two loops made one fail it until the list is written anew: read Python's lines before writing it. The test holds that each place has a verdict, not that the verdict is true: that is by reading. It does not see a file that is not among the twelve, a new one too; work moved from one loop into another while both stay, work behind a plain `if`, a stop that is only a function's last expression (`Pool.is_payable`, where item 4's last skip is), a shorter range, a step that is not there, or a refusal (a `?` or a `fail`).

What such work can cost was measured in step 2: the three searches that `zada-2` left out are 10% of the instructions and 7% of the CPU time for zada-hedron-grinder; for anvil-chorus the slots alone are 0.9% of the instructions and the three together 0.3% (`goldfish_ablations_run4.txt`). The seven of `broodfire-1`, with the 21 counters that came with them: +1.35% of the instructions for broodfire-hatchery, +0.27% for zada-hedron-grinder and +0.19% for anvil-chorus (`results-stage2.md`, Against `broodfire-1` and `zada-3`).

### Its figures

The export's 10,000 games of each deck, medians of the paired ratios, over pinned and over patched Python. "Pinned" is the exporter as it is, "patched" the exporter with the owner's separate speed-up patch.

**With an answer of figures, on `figures-1`** (step 5, change B, 2026-12-31; `results-stage2.md`, Change B, which has the ranges, each run by itself and the audited answer). What a chunk's games add up to is sent in place of the games, so most of what Python did with the answer is gone. End to end on the binary's own shuffles, two runs of 10 rounds a deck. A round is quiet where every sample of it was taken at a one-minute load under 18:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **Figures against the same binary's records, CPU, one core** | **4.05x less** (-75.3%) | **2.75x less** (-63.7%) | **2.35x less** (-57.5%) |
| the same, wall, 16 processes | 2.6x faster (-62%) | 2.1x faster (-52%) | 2.1x faster (-52%) |
| Load: one core; 16 processes | 7 to 33; 10 to 43 | 5 to 35; 9 to 27 | 7 to 40; 19 to 43 |
| Over pinned and patched Python, CPU, one core, all 20 rounds | 106x and 70x | 99x and 70x | 76x and 57x |
| the same, the quiet rounds | 99x and 68x, 13 rounds | 101x and 68x, 14 rounds | 76x and 54x, 5 rounds |
| Wall, 16 processes, all 20 rounds | 7.3x and 5.4x | 6.3x and 4.4x | 8.6x and 6.0x, on a loaded machine |
| the same, the quiet rounds | 7.4x and 4.8x, 5 rounds | 6.0x and 4.3x, 12 rounds | none was quiet; estimated, not measured: about 5.4x and 4.1x |
| Peak memory, one core, an upper bound for Blood | 1.00x and 1.01x less | -1.03x and -1.02x | -1.05x and -1.07x |
| the same, 16 processes, an upper bound for each side | 6.3x less on both | 6.1x less on both | 5.6x less on both |
| Python's part of Blood's end-to-end CPU, one core | 22% | 18% | 14% |

- **The first two rows are the gain of the change**: both sides are one binary in the same rounds, so they hang least on how busy the machine was. The rule by which it was kept, a gain on every deck over 20 pairs beside a control, gave at loads of 12 to 16 4.2x, 2.8x and 2.3x less CPU time (`goldfish_answers_step5_figures-1_end-to-end_run1.txt`).
- **What the binary itself takes did not change beyond the noise**: records against `broodfire-2`'s at loads of 10 to 37, and figures against records at loads of 7 to 38, 100,000 games a sample, 20 pairs a deck each.
- The estimate for broodfire-hatchery's 16 processes is step 4's quiet rounds of records, 2.60x and 1.99x, times the gain of figures over records there, 2.07x. Its multiples of CPU time are flattered by the load too: by step 3's quiet run it would be about 68x over the pinned Python and not 76x, an estimate as well.
- With one chunk audited it takes 21%, 13% and 8% more CPU time than figures alone, and 3.3x, 2.5x and 2.2x less than records (one core, the first run alone, at loads of 13 to 33, 9 to 35 and 14 to 40).
- What an answer of figures gives as "engine" holds the making of the figures and a much shorter answer: it is not to be set beside the rows of the tables below.

**With the search for a payment made faster, on `payable-1`** (step 5, change C, its first group, 2027-01-01; `results-stage2.md`, Change C, first group, which has the ranges). An answer of figures, own shuffles, one run of 10 rounds a deck, over pinned and patched Python:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **CPU, one core, quiet rounds** | **125x and 79x** less, 6 rounds (load 11 to 17) | **107x and 75x** less, 8 rounds (load 6 to 14) | **94x and 68x** less, 10 rounds (load 5 to 15) |
| the same, all 10 rounds | 125x and 81x (load 11 to 32) | 108x and 76x (load 6 to 32) | the same ten |
| Wall, 16 processes, all 10 rounds, few of them quiet (1, 3 and 5) | 8.4x and 5.0x faster (load 14 to 31) | 5.9x and 4.2x faster (load 12 to 22) | 6.4x and 4.7x faster (load 11 to 24) |
| Peak memory, one core, an upper bound for Blood | 1.00x and -1.01x | -1.03x on both | -1.05x and -1.03x |
| the same, 16 processes, an upper bound for each side | 6.1x and 6.3x less | 6.1x and 6.0x less | 6.1x and 6.0x less |
| Python's part of Blood's end-to-end CPU, one core | 26% | 21% | 17% |
| **The group's gain: cycles of the binary, `payable-1` against `figures-1`**, four paired runs multiplied, no run of its own (40 pairs each, loads of 6 to 42) | 1.21x fewer | 1.18x fewer | 1.44x fewer |
| of it the labels that make every try, `insert-1` and `passes-1` | 1.06x | 1.06x | 1.23x |
| of it the labels that leave tries out, `tries-1` and `payable-1` | 1.15x | 1.11x | 1.17x |

- **Part of it is work that Python could leave out too**: at the least the last row, and at the most `passes-1` with it, which does once what Python does again in each try and whose own share was not separated: 1.19x, 1.14x and 1.22x. anvil-chorus's 1.15x has `payable-1`'s 2.3% in it, which is within the noise there; `tries-1` alone is 1.12x. By arithmetic, not by a run, the multiples over pinned Python on one core would be about 113x, 98x and 82x without the first and about 110x, 96x and 79x without the second. That Python would gain as much by the same change is inferred; it was not tried.
- **Not to be set beside the table above as the group's gain**: `figures-1` was timed on another day and Python's own seconds moved. About 1.15x, 1.14x and 1.35x less CPU time end to end on one core is what the group gives by arithmetic, off those four paired runs and the binary's share of `figures-1`'s CPU time (76%, 80% and 85%).
- With 16 processes the group can give less: 58% to 68% of Blood's CPU time there is Python's, which it did not touch. The gain in wall time there was not measured.

**With the lines and the assembly's costs made faster, on `sets-1`** (step 5, change C, its second group, 2027-01-01; `results-stage2.md`, Change C, second group, which has the method, the ranges and the raw files). Each of the four labels against the one before it, 100,000 games a sample off the binary's own shuffles, answers of figures, 40 pairs a deck beside 40 of a control: the median of the pairs' ratios with its 95% interval, then the control's:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| `fetches-1` against `payable-1`, cycles | **-25.82%, 1.35x** (-26.11 to -25.52); +0.28% (-0.22 to +0.53): **gain** (load 7 to 13) | **-25.43%, 1.34x** (-26.64 to -24.65); +0.86% (+0.14 to +1.45): **gain** (load 7 to 23) | **-22.35%, 1.29x** (-22.82 to -21.77); -0.09% (-1.34 to +0.64): **gain** (load 10 to 17) |
| instructions | -12.38% (-12.42 to -12.36); -0.01% (-0.02 to +0.02) | -11.49% (-11.51 to -11.46); +0.01% (-0.02 to +0.04) | -12.39% (-12.41 to -12.37); -0.04% (-0.09 to +0.04) |
| `zones-1` against `fetches-1`, cycles | -0.09% (-1.10 to +0.74); -0.16% (-0.58 to +0.22): within the noise (load 6 to 10) | **-8.00%, 1.09x** (-9.07 to -7.34); -0.52% (-1.13 to +0.80): **gain** (load 6 to 10) | **-5.71%, 1.06x** (-6.55 to -4.42); -0.03% (-0.54 to +1.01): **gain** (load 7 to 11) |
| instructions | +0.06% (+0.02 to +0.08); -0.01% (-0.03 to +0.02) | -3.28% (-3.31 to -3.25); -0.02% (-0.05 to +0.01) | -3.91% (-3.94 to -3.86); 0.00% (-0.04 to +0.03) |
| `library-1` against `zones-1`, cycles | +0.86% (-0.35 to +2.09); +0.41% (-0.21 to +1.43): within the noise (load 8 to 13) | **-9.88%, 1.11x** (-10.76 to -9.02); -0.30% (-1.87 to +1.31): **gain** (load 7 to 13) | **-0.90%, 1.01x** (-1.25 to -0.23); +0.40% (-0.08 to +1.34): **gain** (load 6 to 19) |
| instructions | +0.18% (+0.14 to +0.22); 0.00% (-0.04 to +0.01) | -9.07% (-9.12 to -9.03); 0.00% (-0.08 to +0.03) | -0.43% (-0.48 to -0.42); +0.01% (-0.01 to +0.06) |
| `sets-1` against `library-1`, cycles | +0.05% (-0.33 to +0.96); -0.08% (-0.57 to +0.61): within the noise (load 6 to 8) | **-11.08%, 1.12x** (-11.61 to -10.19); -0.77% (-1.37 to +0.20): **gain** (load 5 to 8) | **-1.92%, 1.02x** (-2.55 to -1.29); +0.60% (-0.57 to +1.22): **gain** (load 5 to 17) |
| instructions | -0.14% (-0.16 to -0.13); 0.00% (-0.01 to +0.02) | -14.71% (-14.74 to -14.68); -0.02% (-0.06 to +0.02) | -1.90% (-1.93 to -1.89); +0.02% (-0.03 to +0.05) |

anvil-chorus has one assembly line, no combo line and no tutor for its line: `zones-1` was expected to give nothing there, and the two labels after it were within the noise there too.

An answer of figures against Python, own shuffles, one run of 10 rounds a deck, over pinned and patched Python:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **CPU, one core, quiet rounds** | **136x and 91x** less, 8 rounds (load 7 to 14) | **178x and 127x** less, 8 rounds (load 9 to 18) | **118x and 91x** less, 10 rounds (load 5 to 12) |
| the same, all 10 rounds | 133x and 93x (load 7 to 22) | 182x and 127x (load 9 to 26) | the same ten |
| Wall, 16 processes, all 10 rounds | 5.4x and 4.1x faster (load 15 to 18, all quiet) | 5.6x and 4.1x faster (load 11 to 24; the 4 quiet ones give the same) | 6.6x and 5.1x faster (load 8 to 18, all quiet) |
| Peak memory, one core, an upper bound for Blood | 1.01x and 1.02x less | -1.04x on both | -1.06x and -1.05x |
| the same, 16 processes, an upper bound for each side | 6.4x less on both | 6.1x less on both | 5.9x less on both |
| Python's part of Blood's end-to-end CPU, one core | 32% | 32% | 24% |
| **The group's gain: cycles of the binary, `sets-1` against `payable-1`**, four paired runs multiplied, no run of its own | 1.34x fewer | 1.82x fewer | 1.41x fewer |
| CPU time end to end on one core, by arithmetic off the same | 1.23x less | 1.56x less | 1.31x less |

- **The group is mainly work left out, and that is no merit of the language.** What Python could leave out too, in three rows, each with the one before it. All of it is arithmetic off the paired runs, no run; that Python would gain as much by the same changes is inferred, and it was not tried:

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| (i) `fetches-1` and `zones-1`, all of which is work left out: fewer cycles | 1.35x | 1.46x | 1.37x |
| (ii) and all of `sets-1`, of whose fall in instructions about a third on zada-hedron-grinder is | 1.35x | 1.64x | 1.39x |
| (iii) and `library-1`, a structure that Python could have too | 1.35x | 1.82x | 1.41x |
| CPU, one core, quiet rounds, over pinned and patched Python, without this group's (i) | 109x and 73x | 136x and 97x | 92x and 71x |
| without its (ii) | 109x and 73x | 124x and 89x | 90x and 70x |
| without its (iii) | 109x and 73x | 115x and 82x | 90x and 69x |
| and without the first group's part too, that at its least to at its most: (i) | 98x to 96x and 66x to 64x | 126x to 123x and 90x to 88x | 80x to 77x and 62x to 60x |
| (ii) | 98x to 96x and 66x to 64x | 115x to 112x and 82x to 80x | 79x to 76x and 61x to 59x |
| (iii) | 98x to 96x and 66x to 64x | 106x to 103x and 75x to 74x | 78x to 76x and 60x to 58x |

- On zada-hedron-grinder and broodfire-hatchery (iii) is the whole group. For anvil-chorus the three labels that are within the noise count as nothing.
- **Not to be set beside `payable-1`'s table as the group's gain**: another run, and Python's own seconds moved. With 16 processes the multiples of wall time over pinned and patched Python fell on two decks, though Blood took less time. On anvil-chorus from 8.4x to 5.4x and from 5.0x to 4.1x: Blood took 12% less time (1.14x faster), 0.449 s and then 0.394, and pinned Python 44% less (1.78x faster), 3.79 s and then 2.13. On zada-hedron-grinder from 5.9x to 5.6x and from 4.2x to 4.1x: Blood took 1% less time (1.01x faster), pinned Python 6% less (1.06x faster). On broodfire-hatchery they rose, from 6.4x to 6.6x and from 4.7x to 5.1x. The exporter's source is the same in both; what of the machine made it was not looked into. They are two separate runs, so they cannot give the group's gain in wall time. 65% to 76% of Blood's CPU time there is Python's, which the group did not touch.
- **What is left**, by the most each could give end to end on one core if all of it went: Python's part 1.45x, 1.47x and 1.29x; the board read for mana 1.20x, 1.11x and 1.15x to 1.16x; casts 1.19x to 1.20x, 1.15x and 1.10x; the search for a payment 1.09x to 1.10x, 1.09x and 1.22x; the lines 1.05x, 1.26x to 1.27x and 1.06x to 1.07x (`roadmap.md`).
- **Not built**: a line's pricing remembered while hand, library and battlefield have not moved. Five of the 47 counters would fall below Python's for at most 1.02x, 1.08x and 1.03x less CPU time end to end on one core, by arithmetic (the owner's decision 17, 2027-01-01).

**The three decks on one binary, `broodfire-2`**, with an answer of records (step 4, 2026-12-31; `results-stage2.md`, Step 4: the faithful port of the three decks, on one binary, which has the ranges and each run by itself):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Pairs, and load: one core; 16 processes | 20, two runs; 12 to 31; 12 to 29 | 20, two runs; 8 to 39; 16 to 52 | 10, one run; 4 to 6; 4 to 14 |
| **The engine alone on Python's exact games**, CPU, one core | **104x and 69x** less | **105x and 75x** less | **66x and 50x** less |
| the same, 16 processes | 109x and 75x | 119x and 84x | 83x and 63x |
| The engine alone on its own shuffles, CPU, one core | 129x and 85x | 129x and 85x | 72x and 54x |
| the same, 16 processes | 123x and 84x | 130x and 91x | 89x and 68x |
| End to end on its own shuffles, CPU, one core | 25x and 17x | 39x and 26x | 29x and 22x |
| the same, 16 processes | 21x and 14x | 29x and 20x | 27x and 21x |
| End to end on its own shuffles, wall, one core, quiet rounds | 26x and 16x faster, two rounds (load 12 to 14) | 39x and 28x faster, 7 rounds (load 8 to 16) | 29x and 22x faster, 10 rounds (load 4 to 6) |
| the same, all rounds | 24x and 16x, 20 rounds (load 12 to 31) | 40x and 26x, 20 rounds (load 8 to 39) | the same ten |
| End to end on its own shuffles, wall, 16 processes, quiet rounds | 2.3x and 1.5x, 10 rounds (load 12 to 17) | 3.2x and 2.1x, two rounds (load 16 to 18) | 2.6x and 2.0x, 10 rounds (load 4 to 14) |
| the same, all rounds | 2.4x and 1.6x, 20 rounds (load 12 to 29) | 3.3x and 2.4x, 20 rounds (load 16 to 52) | the same ten |
| End to end, peak memory, one core, an upper bound for Blood | -1.6x on both | -1.7x and -1.6x | -1.5x on both |
| the same, 16 processes, an upper bound for each side | 5.1x and 5.0x less | 4.9x less on both | 5.0x and 4.9x less |
| Python's part of Blood's end-to-end CPU, on its own shuffles, one core | 81% | 69% | 60% |
| the same, 16 processes | 83% | 78% | 69% |

- One binary, not one run. The first two decks were timed twice each on a busy machine, and both runs count: CPU time, memory and Python's part are medians over the 20 pairs of both, at all the loads of the first row; wall time is given over the quiet rounds of both and over all 20 (`goldfish_compare_step4_anvil_run1`, `_run2`; `goldfish_compare_step4_zada_run1`, `_run2`; pooled in `goldfish_summary_step4_run3.txt`). The third column is step 3's run 4, not made again, on a quieter machine.
- **Against the table below, of each deck's own binary, the first two columns do not measure what the later binaries cost**: Python's own time for the same games differed by up to 16% between the runs on one core. With 16 processes, on its own shuffles, it is Blood's time that differed for anvil-chorus: 0.223 s in the first run (load 18 to 29) and 0.196 s in the second (12 to 17), for 0.195 s on `anvil-2`, where pinned Python's median over both is 1.2% up; so its 123x there stands between 117x and 136x. The pairs of binaries measure the cost, on one core, further below: some 5% and 2.8%.

**Each deck on the binary that was made for it** (steps 1 to 3): the first two columns are not of `broodfire-2`.

- anvil-chorus: run 4, on `anvil-2`, begun at a load of 6 (`results-stage2.md`, The benchmark, run 4, and Which figure to quote).
- zada-hedron-grinder: run 6, on `zada-3`, begun at a load of 16 (there, The benchmark, run 6, and Which figure to quote for this deck, on `zada-3`).
- broodfire-hatchery: step 3's run 4, on `broodfire-2`, begun at a load of 16 (there, The benchmark on `broodfire-2`).

These sections have the ranges.

| | anvil-chorus, `anvil-2` | zada-hedron-grinder, `zada-3` | broodfire-hatchery, `broodfire-2` |
|---|---|---|---|
| **The engine alone on Python's exact games**, CPU, one core | **107x and 72x** less | **109x and 74x** less | **66x and 50x** less (66.3x, 49.6x) |
| the same, 16 processes | 115x and 79x | 120x and 85x | 83x and 63x (83.2x, 62.6x) |
| The engine alone on its own shuffles, CPU, one core | 135.5x and 92x | 123x and 84x | 72x and 54x (72.4x, 54.2x) |
| the same, 16 processes | 136x and 93x | 130x and 96x | 89x and 68x (89.1x, 67.7x) |
| End to end on its own shuffles, CPU, one core | 26x and 17x | 38x and 26x | 29x and 22x (28.7x, 21.5x) |
| the same, 16 processes | 23x and 16x | 30x and 22x | 27x and 21x (27.2x, 20.6x) |
| End to end on its own shuffles, wall, one core | 26x and 17x faster over all ten rounds, each of them quiet (load 6 to 15) | 36x and 25x faster in the eight quiet rounds (load 5 to 15); 38x and 26x over all ten (5 to 31) | 29x and 22x faster (28.7x, 21.5x) over all ten rounds, each of them quiet (load 4 to 6) |
| the same, 16 processes | 2.3x and 1.7x over all ten rounds (load 9 to 20); 2.3x and 1.6x in the eight quiet ones (9 to 16) | 3.0x and 2.4x in the four quiet rounds (load 7 to 17); 3.2x and 2.3x over all ten (7 to 23) | 2.6x and 2.0x (2.60x, 1.99x) over all ten rounds, each of them quiet (load 4 to 14) |
| End to end, peak memory, one core | -1.5x on both (50% more) | -1.6x on both (60% more), to -1.7x in a round | -1.5x on both (109.3 MiB for 71.1 and 72.1), to -1.7x in a round over the pinned one |
| the same, 16 processes | 5.5x and 5.4x less | 5.2x less on both | 5.0x and 4.9x less (154.4 MiB for 773.9 and 764.0) |
| Python's part of Blood's end-to-end CPU, on its own shuffles, one core | 81% | 69% | 60% |
| the same, 16 processes | 83% | 77% | 69% |

- These points are of the table above, each deck on its own binary. Like for like is the first row: for broodfire-hatchery 0.467 s of CPU time for 30.98 s of pinned Python's and 23.19 s of the patched one's. On its own shuffles, as an export would run it, the binary plays other games off the same seeds and does not read the libraries (4.6 MB for anvil-chorus).
- **The engine gains less on broodfire-hatchery than on the two others.** Why is inferred: more of its time is the search for a payment, 39% of the samples on `broodfire-1`, where zada-hedron-grinder has 20% on `zada-3`, which has no set or dictionary to do without (`results-stage2.md`, Step 3, Which figure to quote for this deck, and Where the binary's time goes).
- **A round is quiet** where every sample of it was taken at a one-minute load under 18, the machine's cores (`goldfish_quiet_rounds_run1.txt`; run 4's: `_run2.txt`; broodfire-hatchery's: `goldfish_quiet_rounds_step3_run3.txt`). Wall time is quoted with its load for that: with 16 processes the ratio over pinned Python was higher in the loaded rounds of runs 5 and 6, zada-hedron-grinder's (5.2x for 3.4x, and 3.2x for 3.0x), and that the load is the cause is inferred; it was not in broodfire-hatchery's run 3, on `broodfire-1` (2.60x for 2.64x). Run 5, of `zada-2`, was begun at a load of 31, above the limit of 25: its figures are not to be quoted.
- Python's part, with an answer of records, is the tables, the request, the answer checked and turned into the chunks' figures, and the merge. With Python's recorded libraries, which it has to write and send, it is 91% for anvil-chorus in both layouts, 85% and 87% for zada-hedron-grinder, and 79% and 82% for broodfire-hatchery. There, with 16 processes, the binary takes 4% longer end to end in wall time than the patched Python (-1.04x by the median, slower in each of the ten rounds), and is 1.3x faster than the pinned one.
- The figures of memory are upper bounds for Blood's side and for the 16 processes of either: the sum of the processes' peaks, which need not meet. On one core it is worse than Python, because the Python process that asks holds the whole answer of 10,000 records.
- One process is the better layout for CPU time, on each deck: less than 16 take. In wall time, end to end on its own shuffles, it is less too for the first two on their own binaries: 0.867 s for 0.924 (anvil-chorus, loads 6 to 15 and 9 to 20) and 1.130 for 1.244 (zada-hedron-grinder, 5 to 31 and 7 to 23). On `broodfire-2` over all 20 rounds as well, 1.012 s for 1.105 (loads 12 to 31 and 12 to 29) and 1.213 for 1.360 (8 to 39 and 16 to 52), but not in each run: in anvil-chorus's second, 16 processes took 0.956 s at loads of 12 to 17 where one took 1.012 at 12 to 31. For broodfire-hatchery 16 processes save 2.5%, 1.05 s for 1.08 (4 to 14 and 4 to 6).
- **What the binaries that came later cost the decks before them**, 100,000 games on the binary's own shuffles, trace off, the answers the same byte for byte:

| | Instructions | CPU time, median (least to most) | Rounds, load | Raw |
|---|---|---|---|---|
| anvil-chorus, `zada-3` over `anvil-2` | +2.6% (+2.3% to +2.8%) | +2.0% (-8.1% to +9.4%) | more in 16 of 20, 15 to 22 | `goldfish_pairs_anvil_run3.txt` |
| anvil-chorus, `broodfire-2` over `zada-3` | +4.3% (+4.2% to +4.3%) | +2.7% (+2.0% to +4.0%) | more in 10 of 10, 4 to 5 | `goldfish_pairs_step3_anvil_run5.txt` |
| zada-hedron-grinder, `broodfire-2` over `zada-3` | +5.1% (+5.0% to +5.1%) | +2.8% (+2.0% to +3.7%) | more in 10 of 10, 6 to 12 | `goldfish_pairs_step3_zada_run5.txt` |

  Against Python the first two decks are timed on `broodfire-2` in step 4: the first table of this section.

### Its abstractions, and where each is

What a change to each touches, and what goes through it:

| File | Abstraction | What goes through it |
|---|---|---|
| `goldfish/ids.blood` | `CardId` (one byte), `PermanentId`, `CardTable`, `PermanentTable`, `CardSet`, `Numbers`, `Entries` | Every card and permanent. Only `Numbers.mint_card` makes a `CardId` of a number, or none. Only `Entries.mint_permanent` makes a `PermanentId`; `Entries` is declared in `board.blood`, in this namespace, so that the compiler refuses any other file its functions. What is kept by id is in one of the two tables. `test_a_number_becomes_an_id_in_one_place` holds how often each file names what makes an id or reads its number |
| `goldfish/mana.blood` | `Colours` (six bits), `Cost`: generic mana, a count for each of the six colours and, the seventh kind of symbol, one for {R/G} | Every mana and cost |
| `goldfish/wire.blood` | The request as structs, one for each dataclass of `adapter/goldfish_wire.py` and `goldfish_tables.py`; `Trace.of` and `Role.of`, a name read as text and matched, or its refusal; `Request.wanted`, what the answer is to hold (`Answer`: records, or figures with or without an audited chunk), or its refusal | All that comes in, once |
| `goldfish/tables.blood` | `Tables`: the request by id, checked for what storage and sums rest on; in it `ComboLine`, `AssemblyLine` with its tutors, and by card the mana as a spell is cast and `Copying`, its part in the commander's copying (on the wire one `CopyEngine` for the deck: `wire.blood`). With broodfire-hatchery came `HatchEngine`, `HasteSources`, `CombatModifiers` and `EntryTriggers` for the deck, and by card `Devotion`, what its fetch land finds, whether its mana is kept back, its symbols and its power | All that a game reads that is not its deal; nothing changes it. The sets by which a line is asked are made here, once: an assembly slot's members (`Slot.members`) and the tutors that it has (`Slot.tutors`), a piece's tutors and recursions, a combo line's cards (`ComboLine.cards`) and those to be cast from the hand (`from_hand`). And the deck's copies of each card (`copies`, `deck`), which the library and the deals both read |
| `goldfish/library.blood` | `Library`: the library's cards in their order, each card's copies among them, and the set of those with any | Every card that leaves the library or is put under it, and every question whether a card is in it: the three are changed by its functions alone (`begin`, `draw`, `take`, `dig`, `put_under`, and `leaves` under them). The compiler does not hold that: the file is in the namespace of the whole game, where `priv` keeps nothing from another file. `test_the_library_is_changed_by_its_own_functions_alone` looks for the spellings that would break it (Its limits, below) |
| `goldfish/deals.blood` | `Dealer`: the three kinds of deals behind one interface | Every library and hand |
| `goldfish/board.blood` | `Board`, `Permanent` (its id in it), how a card enters, and `Board.leave_last`, the one way off the battlefield | The battlefield. A permanent's id is not its place. `leave_last` takes off the permanent that entered last, as a fetch land is when it leaves, and refuses another; what moves the places of those behind one that leaves from between others is not there, and comes with its test when a deck needs it. Two orders of lands stand here, each a struct whose fields are compared as they are declared: `LandPlace`, since the catch-up's step 3, for the land drop and what a fetch land finds; `LandScore` for what a spell or an ability finds. The file lists the keys of Python's record that have no field, and why. `Entries` gives at most `Tables.most_permanents` ids a game, or it stops |
| `goldfish/pool.blood` | `Pool`, `Search`: reading the board, ranks, the search for a payment. `Pool.is_payable`: whether a cost is payable, by the search's first try, which is all that such a question needs; `Pool.allocate` goes on from it to the preferred payment, for `Pool.pay` alone, and `Pool.take` makes that up. `put_in_order` is the one way into the lists that the search keeps in order. `Pool.pay` keeps what `Holds` holds (`Pool.keeps`). `Payer` (`Nobody`, `Ability`, `Spell { card }`), since the catch-up's step 3: who a payment is for, an argument of `Pool.can_cast` and `Pool.pay`, so that no call leaves it out; `Game.paying_for` (`game.blood`) counts it. `Source.as_it_is`: what a pool knows of a permanent, so that the board is read again when one was tapped, has grown or attacks from another turn (`Pool.read_as_it_stands`) | Every mana made and paid. A rank is twice Python's, so that its 1.5, mana that is kept back (`reserve`, High Market's), is a whole number: such mana pays after a land's or other mana of Python's rank 1 and before that of a creature that could still attack (3 and more); one-shot mana, rank 2, is refused |
| `goldfish/holds.blood` | `Holds`: what a payment must leave payable, each line by any one of its costs | Every payment with something to keep; the trace writes it |
| `goldfish/payments.blood` | `Payments`: the payments of a cost beside the preferred one, in Python's order; `Preference`, which of two comes first | A payment whose preferred form does not keep a hold. Only `Pool` calls it |
| `goldfish/lines.blood` | `Zones`: hand and battlefield as sets, as a check reads them; the caller reads them once and hands them to every line that is priced together. `Lacking`: what a line lacks and the ways to have it. `combo_costs`, `assembly_costs` | Every question whether a line is ready, and what it costs |
| `goldfish/casts.blood` | A spell's cost as the board stands, convoke's ways, `CastOrder` | Every choice of a spell |
| `goldfish/game.blood` | `Game`, from after the mulligan, which it does not play since the catch-up's step 3 and until step 6: turn, land drop, fetch land, cast, what sees a creature enter, assembly; which lines are held and an ability's cost beside them (`Game.find_holds`), how often a spell is copied (`Game.copies_of`) | One game; a chunk owns one |
| `goldfish/hatch.blood` | `Eggs`: those on the battlefield, by whether the sorcery-speed outlet kills them, the cards that lay one for a land, and how many cards may still hatch this turn. `EngineState`: what is out, the commander's permanent, and whether she can make an Egg with an outlet there to kill it, read anew at each step. The engine's steps, and what gives a creature haste as it enters | Every Egg that is made, dies and hatches |
| `goldfish/combat.blood` | `Game.attack`: a turn's combats, who attacks, who stays home for a hold (`Game.keep_home`), what doubles power in a combat and what adds one | Every attack and its damage |
| `goldfish/record.blood` | `Turn`, `Records`, `total` (the refusal past 2^31 - 1) | Every figure that goes out |
| `goldfish/figures.blood` | `Records.write_figures`: a chunk's records summed up | An answer of figures. It reads the records and nothing else of a game |
| `goldfish/trace.blood` | `Trace`, `Work`, `Searches` (45 counts; with the six of `NOT_TAKEN`, written as 0 since what each counts is not played yet, `should_goldfish_mulligan`, `castable_sources`, `opening_turn`, `opening_casts`, `mana_left_over` and `top_tutor_choice`, the 51 of the contract) | Every question and every count of work. A question of a payment names the costs that it keeps. A search is counted in the function that makes it |
| `goldfish/unplayed.blood` | `Unplayed`: a rule of today's that the binary refuses, with its message. Each of the catch-up's steps 4 to 6 takes its own out | Every refusal of a request with nothing wrong in it |
| `goldfish/main.blood` | The process: refusals, timers, the schedule (one chunk after another), which of the two answers is written, after the chunk's timer line | |

Outside the source two more: `PLAYS`, which decks' tables a binary reads, and `LEFT_OUT`, which fields of the tables are not sent when they say nothing (Stage 2: the harness of the goldfish, the table of files).

Which width holds which sum, and why none overflows (`Tables.of` refuses a number of the tables past 2^31 - 1, a cost whose total is, and a deck whose cards, whose mana at once or whose last turn with 99 or a delay added is; an overflow that were left would stop the program, not wrap):

| Figure | Bits | Why it is enough |
|---|---|---|
| a card's number | 8 | 256 different cards at most; more are refused |
| a permanent's number, `lands`, `ramp`, `threats` | 32 | no more than the deck's cards and the commander, below 2^31 + 1 |
| a cost's parts and total, a turn a permanent acts from | 32 | held to 2^31 - 1 by `Tables.of` |
| the costs of a line's pieces and ways, added up, and a spell's or an ability's with them | 32 | held to 2^31 - 1 by the adapter alone (`dearest`): Its limits, below |
| a card's copies in the library | 32 | no more than the deck's cards; one counted out that is not there stops the binary |
| the creature tokens of a game, and its Eggs | 64 | held to 2^31 - 1 by the adapter alone (`most_copies`, `most_eggs`) |
| what the token doublers make of one Egg | 64 | 2^30: at most 30 doublers, held by both |
| a cost's symbols of one kind | 32 | at most 100, held by both: the trace writes them out one by one |
| a mana's order (2 + combat) | 32 | below 2^31 + 2 |
| a mana's rank, twice Python's | 64 | below 2^33 |
| the key a mana is sorted by | 64 | a rank and three bits: below 2^36 |
| the combat of a choice of attackers | 64 | a sum of fewer than 2^31 ranks below 2^33 |
| the reducers' sum, `added` | 64 | sums of at most 2^32 numbers below 2^32 |
| damage and pressure | 64, then 32 in the record | refused past 2^31 - 1 before it is narrowed (`total`); that a combat's doublings stay within 64 bits, the adapter alone holds (`strongest`) |
| a spell's place in the order of casts | 64, signed | a number below 2^32 or its negative |
| the counts of work and of searches | 64 | |

### What it refuses

The contract is the docstring of `adapter/goldfish_wire.py`, "The binary's side". Exit 2, nothing on stdout and the reason on stderr's last line, after the timer lines of the chunks before it:

- another `version`, a key it does not know, a key twice, a key missing, unless it is one of two kinds: `answer` and `audit`, which may be left out and for which null is refused, and those that may be null as well (`entry` and `search` of a card, the single-card fields of the entry triggers, the hatch engine and the combat modifiers, and the fields that the adapter leaves out when they say nothing: missing or null, it reads none), a number that its field's type does not hold (32 bits, or 64 for card numbers, seeds and games);
- tables that do not hold together: a card number that is no place in `cards`, cards out of name order or more than 256, a land with no `entry`, tutors for more or fewer slots than an assembly line has, a number past 2^31 - 1, a sum that `Tables.of` holds past its bound (the table above), a list of powers that is not one a card, a pair of cards that give haste that is not two;
- a cost with more than 100 symbols of one kind, and more than 30 cards that double tokens;
- a deal ("deal" in the message): a library that is no permutation of the decklist, one too few or too many, a chunk of no games, a deck of fewer than 7 cards where the game is shuffled;
- of what the answer is to hold ("answer" or "audit" in the message), before any chunk is played: an `answer` that is neither text, null among them; figures beside a trace; an audit of an answer of records, or one that is null or no place among the chunks. Either key may be left out;
- a game whose pressure or damage passes 2^31 - 1 ("total" in the message), and one in which a permanent would leave that did not enter last, which no table brings about today.

Only the adapter refuses the rest, so a request written by hand can hold it and is played: tables that no set-up of the exporter gives (`goldfish_tables.canonical`), four sums past 2^31 - 1 (Its limits, below), a seed past 2^63 - 1 (the binary takes any of 64 bits), and a key left out that may be null (`entry` or `search` of a card, a single-card field of the entry triggers, the hatch engine or the combat modifiers), where the adapter writes each. And a combo line that names a card twice: since `sets-1` a line's cards are a set, so the binary counts such a card once in `card_zone`. Exit 1: stdin or stdout failed. The binary does not read `BLOOD_THREADS`: with it at `3`, `x` and empty `anvil-2`'s answer to 10,000 games is the same, byte for byte (raw output not kept).

**Refused since `strict-1`**; the adapter sends neither (the owner's decision of 2026-12-31; `results-stage2.md`, `strict-1`: the two requests refused):

- A name spelt as an object, by the field's name: `{"off":{}}` for the trace `"off"`, `{"tutor":{}}` for the role `"tutor"`, with a field in the object too. `broodfire-2` and `figures-1` play both as the name (`goldfish_enum_spellings_step5_run1.txt`); `anvil-2` and `zada-3` were not asked. The binary reads the two fields as text now and matches the names itself, as it did `answer`, so a text that is no name is told what it may be: `trace: neither off, digest nor full` (`test_a_name_that_is_spelt_as_an_object`).
- An audit of a chunk past 2^31 - 1, the contract's bound, whatever the number of chunks: `audit: 2147483648 passes 2147483647`. Only the message is new for any request that was tried: `figures-1`, the first that has an audit, refuses an index past its chunks already (`audit: 2147483648 is not a place in 2 chunks`, `goldfish_strict_red_step5_run1.txt`) and lacked the contract's own bound, so it would play such an audit only in a request of more than 2^31 chunks. That is by reading; no such request was made (`test_an_audit_past_the_contracts_bound`).

**A feature that the port does not play is refused twice**: by `adapter/goldfish_tables.py`, by the name and path that the exporter has for it, so a deck with one does not come further; and by the binary, which has no word for it and refuses the key (`tests/test_goldfish_tables.py` and `test_goldfish_blood.py`, one case a kind). `anvil-2` and `zada-3` refuse the parts of the tables that came after them in the same way. None of the three decks has any of these; the whole list, with the case of each side: `results-stage2.md`, What is still refused.

- Of a combo line: a piece that begins it, a piece with {X}, creatures that it needs, a cost of its own; a way to a piece onto the battlefield, by a bargain, for a card that it takes, or through the graveyard.
- Of mana: one-shot mana, mana of one colour an activation, mana that counts the board.
- Of a cost: {X}, and a hybrid symbol other than {R/G}. {R/G} in the cost of an ability, not of a card, is refused by the encoder alone: the binary would play it.
- Of lands: an ability that fetches one; a fetch land that finds two, finds one tapped, looks to the other lands as it finds, or does more as it enters.
- Token makers, a commander's tokens, cascade, amass, free Equipment, life gain, pings, land sacrifice, held activations; what gives haste to all by itself, and a creature that exerts.

The adapter holds the two bounds of 100 symbols and 30 doublers too, the first before it writes any symbol out (`results-stage2.md`, Bounds).

### Its limits

- **`comboLethal` is 0 in every game of anvil-chorus**. The two others show it: zada-hedron-grinder in 6,313 of the 100,000 further games, broodfire-hatchery in 4,148 of the 110,000 of its parity run. anvil-chorus's assembly line is assembled in 33 of the export's 10,000 games and 364 of the 100,000 further ones, zada-hedron-grinder's two in 4,692 and 15,271 of the latter, broodfire-hatchery's two in 10,390 and 4,642 of the 110,000.
- **What the labels of change C's second group do otherwise than Python, known**, where nothing counts it (`results-stage2.md`, Searches the port makes differently, known): no set is made of the library for an assembly line, and it is asked for a card only once the card's tutor is in the hand (`fetches-1`); the hand and the battlefield are read into sets once for the lines priced together (`zones-1`), and, the other way round, at each turn's end and for each look at what a payment must keep also where no line is open or the deck has none, where Python reads nothing; the library is not searched for each piece (`library-1`); a slot or a piece is passed over that no card in the hand can bring (`sets-1`).
- **Who changes the library** is held by a count of spellings in the source (`test_the_library_is_changed_by_its_own_functions_alone`), not by the compiler: a change written in other words passes.
- **A run of pairs that is stopped** prints what it had measured of its deck, with limits: it hears SIGTERM and Ctrl-C and no other signal, and not Ctrl-C where a shell started it in the background; a deck stopped after its last sample and before it is written is lost; and a run stopped between two decks leaves a file that does not say that more were asked for.
- **Work left out shows only where it is counted**, and one count, the tries of a search, is held since `tries-1` only within two bounds (from 1 to Python's, 0 only where Python makes 0; and, in 160 games a deck and kind of deal, no more than the label's before, and exactly as many for the four labels after `payable-1`), but for 120 games, where the number itself is held. What the 44 counters see, what the list of early exits holds, and what is held by reading alone: What "equal to Python" means here, above.
- **broodfire-hatchery's own games hardly come to the search for the ways to complete a line**: 48 calls in 7 of the export's 10,000 games, 602 in 91 of the 100,000 further ones. The decks drawn at random and hands built for it hold its branches (`results-stage2.md`, The assignment search).
- **Four sums are held by the adapter alone** (`goldfish_tables.together`, 2^31 - 1): what a spell or an ability costs with a line and the abilities that it has to keep, the tokens of a game, its Eggs, and the damage of a turn. A request written by hand past the first is answered rightly up to 2^32 - 1 mana, which a cost's 32 bits hold. From 2^32 on the binary stops on Blood's overflow check: exit 101, no answer, which is not a refusal (2). The tokens, the Eggs and a turn's damage have 64 bits, a creature's combat value with its counters 32: past its width each stops the binary in the same way.
- **Where the preferred payment does not keep a line, the others are tried in turn until one does.** Alternative payments that Python tried for one spell: at most 2 in the 110,000 games of zada-hedron-grinder, 31 in 125 random decks (`goldfish_payments_run1.txt`). That is no bound on the search: the preferred payment is not in it, nor the choices of mana whose colours do not pay, and both sides list every choice before the first is tried. Their number grows with the kinds of mana, in the port as in Python. The four random decks whose payments take Python more than a minute were not run on either side to the end.
- **What no game and no built case reaches**, and why: `bench/results/goldfish_reach_left_run2.txt` for anvil-chorus, `goldfish_reach_left_run5.txt` for zada-hedron-grinder and `goldfish_reach_left_step3_run2.txt` for broodfire-hatchery, summed up in the ledger ("Reach, two groups corrected"; "Reach, corrected"; "Reach and early exits": 313 conditions of the port as it stands, none unexplained).
- **Its own shuffles** are held against Python by their distribution only, within five standard errors on 10,000 games: a share of 50% must be off by 3.5 points to fail (`results-stage2.md`, "Seeded games: what the check can see"). Beside that each binary must give the bytes of the one before it on them (`test_goldfish_same_answers.py`).
- **An answer of figures is not checked game by game**: What it checks, in the section before.
- **Stable sorts**: the source relies on `sort_by` leaving equal keys in their order, which the library documents (`blood show --docs std.slice.sort_by`). An edit of each of the eight to `sort_unstable_by` fails a test for seven; the eighth, the order of convoke's ways (`casts.blood`), never has two equal keys (`bench/results/mutations_goldfish_step2_run8.txt`). On `broodfire-2`'s source the outcome is the same for each: seven in `mutations_goldfish_step3_run3.txt`, and the order in which the attackers are let go one by one, beside a hold (`combat.blood:182`), in `mutations_goldfish_step3_run6.txt`. Since `insert-1` three of the eight, those of the mana, the pips and the creatures of a search, are no sorts: `put_in_order` puts what comes behind its equals, and an edit that puts it before them fails a test (`mutations_goldfish_step5_insert-1_run1.txt`).
- **How far one more pip goes**: `augment` (`pool.blood`) calls itself once more for each pip that it moves, so no deeper than a cost has coloured pips. Python's does the same and stops with a RecursionError at about 1,000, its default limit; Blood goes on until its stack ends. No card is near either.
- **Requests made by hand** can ask for more than a machine has, and are not refused for it: 2^31 - 1 seeded games in a chunk, whose records stay in memory until the answer; a payment with billions of ways, such as 36 creatures that attack and tap for mana against a cost of 18.
- **Which fault a refusal names**: since `sets-1` a combo line's piece whose own number is no card is named before one among its supplies, where the labels before name the supply: a request with both faults is refused by each, with another message. And a request is decoded whole before its chunks are looked at (`Request.read` in `wire.blood`), so a malformed chunk is named before a deal of an earlier chunk that is no permutation. The order rule of the chunks holds among those that can be read.
- **A refusal is one line only if the names in it are**: a card's name or a land type with a line break in it is put into the message as it is (`LandTypes.of` and `in_name_order` in `tables.blood`).
- **Who makes an id** is held by a pattern check on the source (`test_a_number_becomes_an_id_in_one_place`), not by the compiler: it catches one written plainly, not one hidden on purpose. What the compiler would need: the ledger, "After the review's third round".
- **Ids and `std.Json`**: no id derives it. An id that did might let a request make ids with no counted name. Whether the derive accepts a type with a `priv` field was not tried; it is to be looked at before any id goes into a request's struct.
- **A permanent leaves the battlefield only if it entered last** (`Board.leave_last`): a fetch land, as it is played. A deck in which another leaves is refused by the binary in the game, exit 2, and needs the places of those behind it moved, with a test (`results-stage2.md`, A permanent that leaves from between others).
- Three decks, a goldfish pinned at `4f11de5b` that the main line has moved away from, which the catch-up is to answer (`roadmap.md`), and a compiler that is a pre-alpha.

## Results

**Stage 1b, its final run** (2026-12-30, 32 groups a deck, a load of 3 to 72; `results.md`, The final run of stage 1b): with all six changes the engine alone takes 48.4, 58.9 and 43.2 times less CPU than Python on one core (anvil-chorus, zada-hedron-grinder, broodfire-hatchery) and 4.87, 5.25 and 4.16 times less than stage 1. End to end, Python's part of the work included, 36.5, 42.2 and 24.4 times less. Zada-hedron-grinder's three figures are of the nine groups in which Python ran fast, the other decks' of all 32; over all 32 zada-hedron-grinder has 69.2 and 48.1 against Python, swollen by a slow Python in that run, and 5.20 against stage 1. An export has gained nothing yet: the exporter still calls Python.

**Stage 2, steps 1 to 4, the goldfish of anvil-chorus, zada-hedron-grinder and broodfire-hatchery** (2026-12-31, the three on one binary, `broodfire-2`; 20 pairs of two runs at loads of 8 to 39 for the first two decks, 10 pairs at 4 to 6 for the third): the engine alone, on Python's exact games on one core, takes 104, 105 and 66 times less CPU than Python, and 69, 75 and 50 times less than Python with the owner's speed-up patch; end to end on its own shuffles, 25, 39 and 29, and 17, 26 and 22. With an answer of figures in place of each game's record (step 5, `figures-1`) end to end takes 4.05, 2.75 and 2.35 times less CPU than with records on the same binary: 106, 99 and 76 times less than Python and 70, 70 and 57 times less than the patched one, over 20 rounds at loads of 5 to 40. With the search for a payment made faster (`payable-1`, 2027-01-01), 125, 107 and 94 times less than Python and 79, 75 and 68 than the patched one, over 6, 8 and 10 quiet rounds (every sample at a one-minute load under 18; 11 to 17, 6 to 14 and 5 to 15); a part of that is work that Python could leave out too. With the lines and the assembly's costs made faster (`sets-1`, 2027-01-01), 136, 178 and 118 times less than Python and 91, 127 and 91 than the patched one, over 8, 8 and 10 quiet rounds of ten at loads of 7.0 to 13.5, 9.2 to 17.8 and 5.3 to 12.4; with 16 processes 5.4, 5.6 and 6.6 times faster in wall time than Python and 4.1, 4.1 and 5.1 than the patched one. Its four labels multiplied give 1.34x, 1.82x and 1.41x fewer cycles of the binary than `payable-1`, and by arithmetic 1.23x, 1.56x and 1.31x less CPU time end to end; neither was measured directly. **That group is mainly work left out, not the language**: what Python could leave out too is at the least 1.35x, 1.46x and 1.37x of it, and at the most, on the last two decks, all of it (inferred). Each label against the one before it, cycles and instructions with their intervals and controls, and the multiples without that work: the same place. All of it: Stage 2: the Blood goldfish, Its figures, above. It is not in the figures of this section.

The rest of this section is stage 1's own run.

`bench/compare.py`, 100,000 games, n = 7 pairs a deck and layout after one warm-up pair, 2026-12-29 00:03 to 00:15 UTC, Apple M5 Pro, 18 cores, Python 3.13.13, Blood 0.0.26, binary sha1 `0914dc2b`. Void samples: 0, which rests on one distinct comparison a deck: the seeds are fixed, so each side's record is the same at every sample. Each pair ran Python first, as the script did then, so effects of the order are not controlled. Every raw sample: `bench/results/compare_867d9008_0914dc2b_run2.json`.

This is run 2, on the final binary. After it, the benchmark scripts got argument checks and the no-overwrite rule, which change no timed region, and the adapter's `decoded`, which is inside Blood's end-to-end and parallel figures, got more checks: they add 0.002 to 0.003 s of CPU for anvil-chorus and zada-hedron-grinder and 0.005 to 0.007 s for broodfire-hatchery, under 0.5% of their CPU (measured once on 2026-12-29, raw output not kept; `results.md`, One-off measurements). Run 1 (`..._run1.json`, 2026-12-28, load 97 to 185) came before the adapter checked the binary's whole answer; its engine-alone CPU ratios are 10.3, 12.1 and 11.3, its end-to-end ones 9.8, 11.4 and 9.9. `results.md` has both side by side.

The machine was shared: the one-minute load average before a timed sample was anvil-chorus 36 to 64, median 41; zada-hedron-grinder 33 to 61, median 40 (64 at a warm-up); broodfire-hatchery 36 to 103, median 69. On one core a timed sample took 1.0 to 3.0 times its CPU time to finish, and the median wall time of a side is 1.3 to 2.0 times its median CPU time, so the wall times are those of this machine under this load, and their ratios spread widely. CPU time (user and system) is the figure to read.

### Engine alone, one core

Wall is the loop: for Python the time inside the 16 `run_chunk` calls, for Blood the sum of its 16 loop timers; both hold a chunk's land checks, cost cache and games. CPU: for Python the CPU inside those calls, for Blood the CPU of its whole process, JSON included, since the binary times its loops by wall time only.

| Deck | Time | Python, median (min) | Blood, median (min) | Python / Blood by pair: median (min to max) |
|---|---|---|---|---|
| anvil-chorus | CPU | 14.38 s (12.28) | 1.40 s (1.28) | 10.3 (9.1 to 10.9) |
| anvil-chorus | wall | 28.90 s (13.80) | 2.75 s (1.51) | 9.1 (6.8 to 14.5) |
| zada-hedron-grinder | CPU | 13.89 s (11.07) | 1.18 s (0.95) | 12.1 (10.9 to 12.7) |
| zada-hedron-grinder | wall | 18.96 s (12.01) | 1.54 s (0.95) | 12.9 (10.2 to 16.2) |
| broodfire-hatchery | CPU | 16.69 s (15.41) | 1.49 s (1.34) | 11.2 (10.9 to 11.6) |
| broodfire-hatchery | wall | 26.87 s (18.14) | 2.59 s (1.34) | 11.7 (8.3 to 13.6) |

### End to end, one core

From the decklist and card data in memory to the merged record in memory. Python: the 16 chunks and `merge_stats`. Blood: the request built and encoded, one process, the response decoded, `merge_stats`.

| Deck | Time | Python, median (min) | Blood, median (min) | Python / Blood by pair: median (min to max) |
|---|---|---|---|---|
| anvil-chorus | CPU | 14.38 s (12.28) | 1.50 s (1.36) | 9.6 (8.6 to 10.2) |
| anvil-chorus | wall | 28.91 s (13.81) | 2.93 s (1.61) | 8.6 (6.5 to 13.8) |
| zada-hedron-grinder | CPU | 13.89 s (11.07) | 1.27 s (1.03) | 11.2 (10.1 to 11.6) |
| zada-hedron-grinder | wall | 18.99 s (12.01) | 1.66 s (1.03) | 11.9 (9.4 to 15.3) |
| broodfire-hatchery | CPU | 16.71 s (15.43) | 1.77 s (1.59) | 9.4 (9.1 to 9.8) |
| broodfire-hatchery | wall | 26.91 s (18.16) | 2.95 s (1.62) | 10.1 (7.4 to 11.2) |

The binary's own part of Blood's figure; what is outside the binary is mostly the response, read and checked:

| Deck | Wall, median (min) | CPU, median (min) | Share of Blood's end-to-end CPU | CPU outside the binary, median | Response |
|---|---|---|---|---|---|
| anvil-chorus | 2.83 s (1.54) | 1.40 s (1.28) | 94% | 0.096 s | 4.3 MB |
| zada-hedron-grinder | 1.57 s (0.96) | 1.18 s (0.95) | 92% | 0.098 s | 4.2 MB |
| broodfire-hatchery | 2.65 s (1.37) | 1.49 s (1.34) | 84% | 0.287 s | 12.3 MB |

### Parallel

Between the same two points. Python: the exporter's `run_parallel`, 16 workers, the pool's start included. Blood: 16 processes of one chunk each, started by 16 threads.

| Deck | Time | Python, median (min) | Blood, median (min) | Python / Blood by pair: median (min to max) |
|---|---|---|---|---|
| anvil-chorus | CPU | 15.94 s (15.70) | 1.57 s (1.54) | 10.2 (10.1 to 10.4) |
| anvil-chorus | wall | 3.20 s (2.83) | 0.23 s (0.22) | 14.6 (11.9 to 16.0) |
| zada-hedron-grinder | CPU | 15.11 s (14.81) | 1.27 s (1.20) | 11.9 (11.5 to 12.5) |
| zada-hedron-grinder | wall | 2.17 s (1.49) | 0.20 s (0.18) | 11.2 (6.3 to 11.9) |
| broodfire-hatchery | CPU | 18.99 s (18.95) | 1.88 s (1.85) | 10.1 (9.9 to 10.3) |
| broodfire-hatchery | wall | 5.21 s (4.30) | 0.54 s (0.43) | 9.9 (8.6 to 11.9) |

### Peak memory

Medians of the highest resident size, MiB. "Own process" and "Python process" hold the interpreter, the exporter's modules and the card data, 36.5 to 38.1 MiB before the timed part begins, and the merged record. The peaks of separate processes need not fall together: the sum of the 16 binaries' peaks is an upper bound of what they held at once, not a peak. Python's pool gives only its largest worker.

| Deck | Layout | Python: own process | Python: largest worker | Blood: Python process | Blood: largest binary | Blood: sum of the binaries' peaks |
|---|---|---|---|---|---|---|
| anvil-chorus | one core | 89.0 | none | 89.8 | 20.0 | 20.0 |
| anvil-chorus | parallel | 84.0 | 39.7 | 85.0 | 6.4 | 95.5 |
| zada-hedron-grinder | one core | 88.6 | none | 88.6 | 21.1 | 21.1 |
| zada-hedron-grinder | parallel | 83.5 | 39.5 | 83.8 | 6.4 | 97.0 |
| broodfire-hatchery | one core | 198.9 | none | 200.0 | 55.3 | 55.3 |
| broodfire-hatchery | parallel | 167.0 | 52.8 | 168.3 | 13.6 | 200.6 |

On one core Python's figure is one process. Blood's is two, its Python process and the binary, whose peaks were read apart:

- The two sides' Python processes peak alike: 89.0 (Python) and 89.8 MiB (Blood) for anvil-chorus, 198.9 and 200.0 for broodfire-hatchery, differences smaller than the spread of either side's samples, and equal within rounding for zada-hedron-grinder (88.594 and 88.578).
- The binary's peak comes beside that: 20.0, 21.1 and 55.3 MiB (anvil-chorus, zada-hedron-grinder, broodfire-hatchery).
- What the two held at once was not measured. At most it is the sum of both peaks: 109.7, 109.4 and 255.3 MiB, the median of each sample's own sum. The answer is decoded only once the binary has ended, so the figures do not say that Blood's side takes more memory than Python's.

In parallel the largest Blood process is far smaller than the largest Python worker: 6.4 against 39.7 MiB for anvil-chorus, 6.4 against 39.5 for zada-hedron-grinder, 13.6 against 52.8 for broodfire-hatchery.

## Limits

- Stage 1's port (`engine/`) follows the Python engine part for part, with names as keys. What still differs is the languages' own: static types, ownership (copies where Python shares a reference), string hashing (Python keeps a string's hash) and JSON at the boundary; and the few steps listed under "Python idioms that needed another shape".
- End to end, the two sides prepare differently. Python builds the engine's tables once, at import, outside the figures; Blood builds them in every process, inside them. The exporter's parallel workers each start an interpreter, receive every card's data and check the declaration again; a Blood process receives its deck's cards only.
- Timed runs use each side's own shuffle (Python's `random.shuffle`, Blood's `std.rand`), so the figures include the generators. Python's shuffles are 8.1% (7.9 to 8.4) of its loop's CPU for anvil-chorus, 8.8% (8.6 to 9.2) for zada-hedron-grinder and 7.1% (6.8 to 7.3) for broodfire-hatchery: median and range of 5 repeats, measured apart by `bench/shuffle_share.py` at a load average of 54 to 161 (`bench/results/shuffle_share_867d9008_run1.json`). What Blood's own shuffles cost was not separated.
- No test shows that the binaries' check stays before the benchmarks' clocks.
- Three of the simplest decks. Nothing is learned about decks that use the parts not ported.
- Blood 0.0.26 is a pre-alpha compiler with open bugs that give wrong results without an error. The evidence is equal records on the recorded games (3 x 100,000 seeded, and the hand-worked ones), and a record does not show everything: which land a mulligan bottomed shows only through later turns.
- The engine on `main` keeps changing. The port matches `867d9008` only.
- The machine was shared and busy during every run of the mana engine, and no run of it on a quiet machine was made. Wall times carry that load; CPU times carry it less, but not free of it (shared caches, faster and slower cores).

## What we learned about Blood (0.0.26)

### Compiler errors met, and the fix

- `view_escapes`, a local view returned or looped over: the callee's signature must say what the result borrows (`-> Vec<view str> from { text }`) and take `view str` when it is handed a view.
- `view_escapes`, a view of a `for` element kept in a list (`castable`): refused even inside that loop's body. The list holds positions in the hand instead of names.
- `view_escapes`, indexing a temporary (`table.values_view()[i]`) in a returned view: bind the slice with `let` first.
- `LenderKilled` ("unsupported ownership"): a view read out of a struct cannot be used in a call that takes the struct `mut`, though the call touches another field. `Cards` therefore does not hold the declaration and card data; they are parameters.
- `LenderKilled` again: a view taken from one field of a `mut` struct cannot be stored in a sibling field. It works when the two containers are separate `mut` parameters. Zones therefore hold owned names.
- `convention_mismatch`: storing a view needs `.clone()` or a `let name: view str = card` first; `[name for name in names]` into a `Vec<view str>` is refused.
- `type_mismatch`, `()` against a value: a function with no `->` may not end in a value, and a trailing `;` does not discard it; write `let _ = ...`. The same holds in a closure passed to `for_each`.
- `type_mismatch`, `Map.get_view(...) ?? []`: the literal does not become a view of the map's value type.
- `dot_call`: `.to_owned()` copies a `view`, `.clone()` a `str`, `.to_vec()` a slice; each is refused on the others' types.
- `syntax_error`: there is no `match mut`; a `catch` arm is a pattern or a bare name, not `name: Type`.

### Python idioms that needed another shape

- Objects that hold each other (`Game` holds engine and cards): passed as parameters to each function.
- Generator `mana_cards`: three loops in `play_turn` over one step, `cast_mana_card`. The creatures are still read after the rocks and searches are cast.
- Copies Python does not make, all of strings or small lists: the decklist into a library, the hand in each `Point`, the hand walked for payoffs, the names in `find`'s set, bottomed and ranked cards, cache keys, and a `Cost` held while `Cards` or `Game` is changed.
- `pool` and `land_makes`: `land_makes` copies on neither side; Python returns the engine's own tuple, the port a view of the engine's list. `pool` builds new mana on both; Python gathers it in a list and then copies that into a tuple, the port returns the list it built. `pay` ends the same way.
- Work in the timed part that differs beyond that:
  - Python's `creature_makes` joins the rocks, creatures and other cards out into a new list at every call, though only a creature that counts them reads it; the port does not (broodfire-hatchery alone has mana creatures).
  - Until the commander is payable, Python's `run_simulation` lists each turn's points that pay for it, and it picks each figure's reading by its kind; the port counts those points and compares the payoffs cast with the figure's threshold (zada-hedron-grinder alone has a figure).
  - The port copies a land's mana in `put_land`, and `play_land` hands that copy on, also where the caller discards it, as `play_turn` does with the land drop's; Python passes the tuple by reference.
- `max(key=...)` and `min(key=...)`: written as loops that keep the first among equals. Tuples of up to four compare element by element.
- `sorted(..., reverse=True)`: `sort_by` with the operands swapped; it is stable. `sort_by_key` is stable too.
- `dict` and `set` in insertion order: `Map` and `Set` keep it as long as `.remove` is not used (the port never removes). No `Map.iter()`; `keys_view()`, `values_view()` or `for_each`.
- `table[name]` on a `Map`: no trapping lookup was found, so `at` in `cards.blood` does it.
- `list.remove`: `index_of`, an `assert` that it was found, then `try_remove`.
- `raise ValueError`: `fail Refusal { message }`, `fails { Refusal }` on every function above it, `?` at every call.
- `max(0, a - b)`: unsigned subtraction below zero stops the program, so subtract `min(a, b)`.
- Regular expressions, `str.split`, `str.strip`: `symbols_of` is written by hand; `words_views` and `trim_view` know ASCII whitespace only, and only ASCII digits are read as numbers, where Python takes Unicode's.
- Mana symbols as `dict` keys: a `match` on the byte (`bit`).
- A feature no deck here has: Python's test stays as an `assert`; the code after it is not written. Tables that are always empty hold names only. Left out as nothing reaches them: `Cards.kinds`, `counted`, `eminence`, `declared` and `restricted`, `could_make`, `commander_off`, `of_none`, `Game.turn`, `find`'s `colours_first`.
- The generator of a `Seeded` chunk is cloned out of its enum, used and put back at each deal, since a matched payload cannot be changed in place.

### Cards by number: a typed id and tables read by it

Those marked * rest on small programs or trial edits of 2026-12-29 whose output was not kept.

- * `@derive(Copy, Eq, Ord, Hash, std.arena.Ordinal) pub struct CardId { priv raw: u8 }` in a namespace of its own: the compiler refuses an integer where a card is expected, and `CardId { raw: .. }` anywhere else. `std.arena.Arena<CardId, T>` is then a list that only a `CardId` reads. One way in is left open: `std.arena.Ordinal.of`, by which the library makes ids; past the byte's end it stops the program (`requires_violation in std.arena.narrow_u8`), it does not wrap round.
- * `Arena.at` clones the row; `Arena.at_view` hands out a view. A row read through `Table.row` allocates nothing (1,000 reads, 0 by `std.perf.heap_allocs`; `results.md`, One-off measurements of change 2).
- A struct with a `priv` field and one function that makes it (`Names.table`) is what keeps every table as long as the run's names and in their order. The closure's type, `read: str -> T`, is enough for the compiler to find `T`.
- * An alias is no way to a shorter name: `pub type Rows<T> = ...` is a syntax error, and `type CardSet = Table<bool>` is refused for want of a `where` rule. The type is written out, or wrapped in a struct.
- * `assert false` ends a function that returns a view; `std.unreachable()` does not exist, and `loop { assert false }` is refused (`infinite_loop_without_type`).
- `LenderKilled` again: what games read (`Tables`) and what they fill (`Cards`, `mut`) are two parameters, for a view out of a struct cannot be used in a call that takes the struct `mut`.
- With ids, `Copy` values take the place of owned strings: the `.clone()` of a name, the views kept beside a zone and the places held in the hand for want of them all went.
- A build with `--symbols --lto thin` has function names and no source lines, so what is inlined cannot be told apart in its samples; `--symbols` alone has both.

### Storage kept from game to game

- `clear()` on a `Vec`, `Set` or `Map` keeps its buffer. A list that is made once, cleared and filled again allocates while it grows and then no more: with 6,250 games to a run, what the games themselves took fell to nothing but payment and the records (`results.md`, Change 3, Where a game allocates).
- To hand a struct's buffers on, take it by `move` and build the next one field by field from the old (`hand: emptied(move before.hand)`). A struct literal must name every field that has no default, so the compiler asks what becomes of a new one; one declared with a default may be left out in silence, so `Game` declares none. Taking the fields out one by one is accepted, and nothing is copied.
- `let made = f(...)` becomes `f(..., mut made)`, a list the caller owns. Two fields of one struct can go into one call, both `mut`: `game.find(..., mut scratch.found, mut scratch.out)`.
- `LenderKilled` again, in a new place: `game.point(engine, left, game.rock_makes(tables, card))` is refused, bound by `let` first or not, though the view is declared `from { tables }` and not from `game`: the function that returned it takes `game`, and the call takes `game` as `mut`. The rock's mana is copied into a scratch list first.
- A slot of a list of structs that is used again needs every field written. `append_copy` copies values, `append_cloned` clones those that own something.
- A list may be looped over while the struct that holds it goes into a call as `mut`, as long as the function called does not change that list; if it may, the compiler refuses (`aliased_loop_source`: "collect edits or iterate over a `.clone()`"). The first tried in a copy of `engine-1b/`, the second in a small program, both on 2026-12-29, output not kept; `play_turn` walks its creatures by index, which it need not.
- What it cost: hazards that the type system does not see. A list that is not cleared compiles, and only a test tells.
- `blood profile FUNCTION --alloc` names the line of each allocation, with its count and bytes. It counted what a `--dev` build makes: here one copy at each payment more than `blood build` leaves in, 10 to 11% more allocations than there are (`results.md`, Change 3). It hands the program no stdin, so the copy it profiles reads the request from a file (`bench/results/allocation_sites_ids_buffers_run1.txt`, with the script).

### Payment in a kept list

- An `Option<Vec<T>>` returned becomes a `bool` and a `mut` list of the caller's. The copy at the start takes the place of undoing: 11 to 13 short copies a game, and no path that fails partway needs a line of its own.
- `Vec.drop_front(n)`, `try_remove(place)`, `truncate` and `append_copy` work in the list's own buffer; `slice` and a comprehension make a new one.
- `sort_by(compare)` is stable and allocates nothing up to 256 items by its documentation, which was not tried at that size; on these pools the counters saw nothing of it. `sort_by_key` allocates its keys when they are tuples; with a `u64` key it did not on these short lists (counted once, raw output not kept: `results.md`, One-off measurements of change 4).
- `sort_unstable_by` keeps equals in order up to 16 items, where it sorts by insertion, and not beyond (read in the library; a pool of 17 mana shows it: `results.md`, Change 4). A test on short lists passes with either sort.
- `blood show std.Vec.sort_by`, run inside a package, prints the library's source with its documentation: the quickest way to learn whether a call allocates (tried on 2026-12-29, raw output not kept).
- The optimiser had already removed one list by itself, a copy of the pool that nothing changed afterwards; it did not remove the lists that comprehensions make to be counted or searched.
- A lazy memo that can fail, read twice, takes the place of a list of what it gave: the first pass refuses, the second pays. A view out of the memo goes into the payment as it is.
- The compiler refused nothing in this change; `blood lint` found nothing.

### Records in arrays

- An array's length is a digit in the source: `[u64; NUM_TURNS]` is refused ("expected a written-out number as the array's length"). The lengths are held against the constants by assertions where a record is made.
- An index into an array is checked as one into a list is, in a release build with thin LTO too: exit 101, `blood trap: bounds_check`, naming the line (`bench/results/mutations_records_5ba75ad1_run1.txt`, "turn past the array"). A length in the type does not let the compiler refuse an index that it could work out (`turn` from 1 to 10 into ten places compiled). Whether the check is left out where the index is plainly in range was not looked at.
- `[0; 10]` and `[[0; 10]; 5]` fill an array; an array in a struct lies in the struct itself, so a list of such structs is one allocation, and one that is given its size at the start is the only one.
- `.to_u16()` cuts a number that does not fit and says nothing: 65,536 became 0, where arithmetic that overflows stops the program. Whatever is narrowed needs its own proof or refusal.
- * How wide a figure is held counted for more than that it is in an array: with the rest alike, rows of eight-byte figures took 7 to 15% more cycles than one-byte ones, four-byte ones 4 to 5%, two-byte ones 0 to 3%.
- * The JSON writer takes a `Vec<u64>` whole (`out.field(key, list)`) faster than number by number (`out.u64`): with the second, the writing took back much of what the keeping had gained. So each of the answer's lists is gathered into one kept list first.
- * A closure handed to a small function costs calls: `write_lists` with one took about 1% more cycles until `@inline(always)`.
- * `blood lint` advises against `@derive(Copy)` on a struct of this size (`large_copy_struct`); moved into the list by `push` it needs none.
- * No `.last()` nor `.first()` on a `Vec`, and `.to_u64()` on a `u64` is refused (`dot_call`).

Those marked * were seen on trial sources of 2026-12-29 whose output was not kept (`results.md`, One-off measurements of change 5).

### Threads

- Threads are an effect like any other: a function that forks says `needs { std.tasks.Tasks }`, and `main` gives it `provide { std.tasks.PoolTasks } { ... }`. No other function may provide it without saying so. The package's `caps` must list `.Scheduler`, and `.Env` to read the setting.
- `std.tasks.for_n_bounded(n, limit, { index => ... })` gives its results in the order of the index, whoever ended first; the threads take the indices as they come free, so chunks of unequal length even out. The shipped guide says only that it is the call for a limit known at run time (`~/.blood/default/share/guide/concurrency.md:10`). The rest is read in its source, which `blood show` prints (`bench/results/tasks_probe_run2.txt`).
- At most 64 run at once. Measured: of 200 tasks with a limit of 200, 64 stood at once at every setting of `BLOOD_THREADS`. It is the function's own constant, `PAR_MAX_RUNS`. The pool's limit on its threads is another, `Tasks.carrier_limit()`: 286 on this machine of 18 cores.
- With `limit` 1 it runs the tasks in turn on the calling thread (read in the source). Measured: chunks never overlap at 1. That no pool is started then was not looked at.
- `std.tasks.all_n` gives the error of the first to fail in time, not of the lowest index (read in the source: the first to swap its error into an empty place is told; not run). What telling the first to end does to the refusals was measured with `for_n_unordered`: `results.md`, Change 6. A closure that returns a `Result` (`try play(...)`), and a walk over the results after the join, give the lowest.
- **The compiler refuses shared mutable storage**: a closure for several threads can read what it captures and change none of it (`worker_violation: parallel callbacks can only read captures`), a list, a counter and the generator of the deals alike. What it cannot see is order, and what is told: those took tests.
- `BLOOD_THREADS` is the pool's own variable too: 1 to 4,096, and anything else silently means one thread a processor (`~/.blood/default/share/guide/perf.md:38`; seen for 0 and 5000). A program that wants a wrong setting refused has to read it itself.
- A trap in one thread ends the process with 101, as on one thread.
- `match held { .Ok(value) => value, ... }` bound by `let` gives a copy of `value`, tables and all, and neither the compiler nor `blood lint` says so. `blood profile --alloc` did (`clone<...>`, once a run). Calling on in the arm reads it in place.
- `std.perf`'s allocation counters are each thread's own: read outside a task they miss what it took. `blood profile --alloc` counts all threads.
- The pool costs 233 kB in the binary (648 to 881), and nothing measurable on one thread.

### Stage 1b as a whole: which kinds of change paid

From the final run, which timed every binary in the same groups (`results.md`, The final run of stage 1b; `bench/results/final_run_steps_run1.txt`). It has no control, so the verdicts are those of each change's own section; its figure for each change in the engine's CPU on one core agrees with that change's own run. The peak memory does not always: `records` took 17, 17 and 23% off the binary's peak here, and 19, 20 and 41% in its own run. Each row is against the binary before it, in the order anvil-chorus, zada-hedron-grinder, broodfire-hatchery.

| Kind of change | Engine's CPU, one core | As a multiple | End to end, one core, wall | Section of `results.md` |
|---|---|---|---|---|
| Ids in place of strings, tables read by id | 58, 58 and 52% less | 2.4, 2.4 and 2.1x | 54, 53 and 43% less | Change 2 |
| Payment without lists | 35, 38 and 37% less | 1.5, 1.6 and 1.6x | 29, 30 and 26% less | Change 4 |
| Storage reused from turn to turn and game to game | 12, 12 and 9% less | 1.14, 1.14 and 1.10x | 10, 11 and 7% less | Change 3 |
| Flags alone, `--lto thin` | 8, 8 and 6% less | 1.09, 1.08 and 1.07x | 8, 7 and 5% less | Change 1 |
| Records in arrays | 5, 9 and 7% less | 1.06, 1.10 and 1.08x | 4, 6 and 4% less | Change 5 |
| Threads, on one thread | 1% less on each, within the noise in change 6 | 1.01x | 0, 1 and 1% less | Change 6 |
| All six | 79, 81 and 76% less | 4.87, 5.20 and 4.16x | 74, 75 and 64% less | The final run |

- **The port line for line gave 10.0, 11.3 and 10.4 times against Python in this run, writing it for Blood 4.2 to 5.2 times more** (zada-hedron-grinder's 11.3 in the groups in which Python ran fast; 12.9 over all). Two of the six changes, ids and payment, make most of the second. Their two multiples multiplied are 3.7, 3.8 and 3.3; that is arithmetic, not a timed combination: `buffers` came between them, and the two were never timed together alone.
- **Profile again after each large change: the first ranking did not predict the second gain.** In stage 1's profile name lookup was 40 to 46% of the samples, allocating 17 to 22% and payment logic 6 to 13% (`results.md`, Between stages). Ids, aimed at the first, gave the most, 52 to 58%; but reused storage, aimed at allocating, gave 9 to 12%, and payment 35 to 38%. The profile taken after ids had 28 to 37% of the samples inside payment, whatever they did there, allocating included (`results.md`, Change 4), which is near what the change gave.
- **Removing over 99% of the allocations left the peak nearly unchanged here.** `ids`, `buffers` and `payment` did so, and each left the binary's peak on one core within about 1% of the one before. It fell with `records` (17, 17 and 23%) and with `threads` on one thread (39, 37 and 46%), the changes to what is held at once: the records and the answer's text. What made it fall with `records` was not measured (`results.md`, Change 5).
- **As the engine gets faster, what stands around it becomes the figure.** Python's part (the request, the answer read and checked, the merge) stayed at 0.07 to 0.21 s of CPU throughout: 6 to 16% of an end-to-end run with `stage1`, 25 to 44% with `threads`, and 73 to 86% of the wall time of one process on 16 threads. So records in arrays, 5 to 9% off the engine, are 4 to 6% off the whole. Measure that share early: it says when the next gain is no longer in the engine.
- **In 16 processes the wall time gained least**: from stage 1 to the last binary 30, 27 and 20% less (1.42, 1.37 and 1.25x), where their CPU time fell by 70, 70 and 64%. Threads pay in one process that plays all the chunks, not in processes of one chunk each, where `threads` took 2 to 3% more CPU than `records` on two decks and 4% more memory in the largest process.
- **Time the whole once at the end.** In the engine's CPU on one core, against stage 1, the direct figure came within 4% of the one chained from the six changes' own runs on two decks; on broodfire-hatchery it was 5.8% below it, 4.16 for 4.41, the intervals apart, though each change by itself agreed. Medians do not multiply: even this run's own six medians multiply to 4.23 there. Against Python it was 12.1% below, 43.2 for 49.2, and the first link, Python to `stage1`, was itself 6.5% below, 10.4 for 11.2, the intervals apart; the rest is not attributed.
- **A ratio against Python needs Python's own samples looked at.** Its CPU for the same games fell into two regimes, about 10 and 15 s on zada-hedron-grinder, and the median ratio went with the slower: 69.2, or 58.9 in the fast groups, and end to end 48.1 or 42.2. The ratio between two binaries hardly moved (5.20 and 5.25).

### The goldfish: a whole game written for Blood from the start

Figures: `results-stage2.md`, Steps 1 to 3, by the section named. Those marked * were seen while the source was written, and their output was not kept.

- **Ids as types and one struct a table, from the first line on.** Each of step 1's three builds on record gave Python's records and questions on every game that it was held to: `47ad9a26` on the export's 10,000 ("The same games"), `1d0b5e71` on those and on 100,000 further ones ("The plan's list"), and `87212baa`, the listed one, on both again ("The same checks on the new binary"). * The first source that compiled gave them too, and no edit has been made to fix a wrong game. * The compiler refused eight mistakes on the way, none of them a mix of ids.
- **Equal records do not show work left out.** The first binary did less than Python at five places that no record and no counter showed; reading the two sources side by side found them. Doing them again took a third more CPU time, 1.76 s against 1.32 for 100,000 games ("Work that the first binary left out"). Step 2's first two had three more: doing those took 7.1% more CPU time and 9.9% more instructions for zada-hedron-grinder ("Work that `zada-2` left out"). Reading found them both times and no run did. Step 3 put counters to such searches, which found two more places in step 2's listed binary, and reading found seven in `broodfire-1` after them ("What the counters found in the landed port", "Searches that `broodfire-1` left out").
- **Equal counters say that the same work was done only as far as something is counted.** A counter costs little, all 44 together +0.8% to +1.5% of the instructions of `broodfire-2` ("Against `broodfire-1` and `zada-3`"). So: one for each search that a shortcut of the language could skip, also where its number follows from another counter, and never one for two functions, where one too few and one too many cancel. `broodfire-1`, with 23, gave Python's counts in 110,000 games a deck and still made six searches too few and one too many ("The counters, 44").
- **A condition in another order is a search left out**: `a && search` where Python has `search and a`. Keep the order of the original's operands, not its truth table. In `broodfire-1`: the outlet looked for only with an Egg left, -217 searches in 10,000 games; what adds a hatch, -19,288; the attackers' power, +248,850 ("Searches that `broodfire-1` left out").
- **A counter can be wrong itself**: hold it to cases in which the search finds nothing. The first build with counters missed the search for the best land where there was none, which read as work left out by `zada-3`: a false alarm ("What the counters found in the landed port").
- **Equal games of the deck do not show a wrong count either**, where the deck lacks what makes it wrong: two counters were, over all 10,000 games of each deck right, and random decks found both ("Two counters that were wrong while every game was right"). Step 3's random decks found three faults of the game, in builds before `broodfire-2`, that no game of the three decks can show ("Three faults that no parity game shows").
- **`==` on Python's records compares what they hold; an id in Blood says which one it is.** A port reads the two alike until two records are equal: a second copy of a creature, entered the same turn, is taken by Python's `not in` for the one that attacked. 4 random decks of 3,200 met it (the same section). The port does as Python does (`Permanent.is_as`).
- **Storage kept from the start needs no pass of its own later**: for anvil-chorus 1.57 allocations a game after a chunk's first game, all in 14% of the games ("Allocations a game"; "Where the binary's time goes, run 2"); for zada-hedron-grinder 5.5, in 35% ("Step 2, after its first review", Where the binary's time goes); for broodfire-hatchery, on `broodfire-2`, 78 and 10.5 kB, in nearly all ("The same checks on the new binary", Step 3).
- **`x.clone()` of a struct that owns lists allocates one block a list.** The pool on trial, cloned to ask what a payment would leave, is 11 of the 71 allocations a game of broodfire-hatchery on `broodfire-1` ("Allocations a game", Step 3). Such a pool made also where there is nothing to keep adds 3.5% of the instructions for anvil-chorus and 1.9% for zada-hedron-grinder on `broodfire-2` (`goldfish_ablations_step3_run3.txt`).
- **A general engine costs the decks that do not use it**, though each part of it asks one question a turn: six small parts together are 3.4% of `broodfire-2`'s instructions for anvil-chorus and 3.25% for zada-hedron-grinder, none of them over 1.5% ("Against `broodfire-1` and `zada-3`").
- **What stands around a fast engine is the figure, and here it is the larger part at once** (the figures of anvil-chorus): 81% of the end-to-end CPU time on one core is Python's, on the binary's own shuffles ("The benchmark, run 4"). So one process for a deck beats 16, 0.87 s of wall time against 0.92, in 25% less CPU time. And the whole answer held as Python objects makes the peak memory on one core up to 1.5x Python's peak, an upper bound, since it is the sum of the peaks of two processes; the binary alone peaks at a sixth of Python's ("The benchmark, run 4"; where it goes: "The benchmark", its note on one core, and `goldfish_memory_run1.txt`).
- **A set of bits that is filled one card after another in the same word is dear**: each step waits for the one before it. Inferred from 33% more CPU time for 15% more instructions, nearly all of it two such sets ("Work that the first binary left out").
- `x.black_box()` keeps the compiler from leaving out or putting off work whose result is not needed: step 1's first two sets were kept by it (`CardSet.keep`, gone since step 2), and `Game.copies_of` counts the creatures by it before it asks whether the count is needed. That the compiler would put that count off without it is inferred; with it the counts are Python's (`goldfish_searches_run1.txt`).
- **A call in the innermost loop is dear.** `Vec.contains` in place of a loop written out, where a payment asks whether a source is among those in use, took 3.6% more instructions for anvil-chorus and 1.8% more for zada-hedron-grinder ("anvil-chorus on the new binary").
- **A function can stop being put in place once it has a second caller.** `Pool.pay_each_pip` without `@inline(always)`: 0.8% and 0.6% more instructions. The difference is measured, that the second caller is why is inferred (the same section).
- **Sets that nothing reads are what is left to take**: the library made a set where the hand has no tutor for the first open slot is 9.0% of the instructions for anvil-chorus and 7.6% for zada-hedron-grinder. It was made as Python makes it, and was the first thing for the speed step ("anvil-chorus on `zada-3`"); `fetches-1` does without it (below).
- **An overflow ends the program**: exit 101, nothing on stdout, `blood trap: integer_overflow in ...` first on stderr. That is no refusal, so a bound has to be asked for before the sum ("Refusals and bounds, held more closely"). A shift by the width of the number or more does so too: `1u64 << 64` ends with `shift_out_of_bounds`, and does not give 0 ("Bounds", Step 3).
- **A half needs no float**: a rank of 1.5 kept as twice its value is a whole number, and orders as Python's does (`goldfish/pool.blood`).
- **Code that no table can run is tested by no game**: refuse the case until something needs it. The loop that moved the places behind a permanent that leaves was such code in `broodfire-1`, and an edit that took it out failed no test ("A permanent that leaves from between others").
- * `game.pool.pay(mut game.search, mut game.trace, mut game.board, tables, cost, holds)`: fields of one struct are lent apart in one call, so a game can be one struct with its scratch lists in it.
- * A tuple with a `bool` in it has no order, and one of integers and ids has. A struct with `@derive(Copy, Eq, Ord)` orders by its fields and has names for them: it took the place of both tuples that decide a choice.
- * `let (a, b) = (xs[i].name, xs[j].name)` is refused with words about a `mut` argument, where there is none; `let a: view str = xs[i].name` is what it wants.
- * The last expression of a function that can fail needs its `?` like any other.
- `std.json` with `deny_unknown_fields` and tagged enums is the contract's dataclasses one for one, and refuses a key twice, a key more and a number out of range by itself (the 95 requests with one fault each: "The plan's list"). Its error names the innermost field and the byte, not the path.
- **An id that derives `std.arena.Ordinal` is no protection against a wrong number**: the trait's `of` is public, whatever the field is, so any file can make an id of any number. * The first ids here derived it, and three places made permanents' ids of loop counters. A `Vec` inside the ids' own namespace, read by a function that takes the id, is one ("Who can make an id").
- `priv fn T.f` is its file's alone, `priv fn f` its namespace's, and a `priv` field can be read in the whole package, though written in its namespace only. Two files can declare the same namespace: so a type goes into the file of its one user, in the namespace of what it makes ("After the review's third round").
- `blood show std.slice.sort_by` prints a function's source, and with `--docs` its documentation, which the reference does not have.
- * `std.hash.crc32_from` continues a CRC-32 as zlib's does, so the trace's digest needed no code of its own.

- **A change of storage alone does not show in time here.** The list of a turn's attackers, kept in the game's own storage and not made anew, took 6.0x, 2.3x and 1.1x fewer allocations a game (anvil-chorus, zada-hedron-grinder, broodfire-hatchery; 10,000 games, each chunk's first left out). Over 40 pairs a deck of 100,000 games, at loads of 6 to 19, it took 0.25% to 0.53% fewer instructions and was within the noise in cycles and CPU time: all of allocation, copying and freeing is 1.1% to 3.5% of the profile ("The first change, `kept-attackers`", Step 5). Look at the share of the profile before the count of allocations.
- **What the caller does with the answer can be the larger gain**: the chunks' figures made in the binary cost it nothing beyond the noise and took Python's part from 0.75, 0.87 and 0.85 s to 0.05, 0.09 and 0.08 (10,000 games on one core, 20 pairs a deck, at loads of 12 to 16; "Change B", Step 5).
- **To count few different values, look each up among those found and insert the new ones; do not sort.** Sorting a turn's values first took 1.4 to 1.5 billion instructions more in 100,000 games, +2.2% to +6.1%; a gain in cycles was not shown (10 rounds at loads of 11 to 22; `goldfish_histograms_step5_run2.txt`, and the ratios in `goldfish_histogram_ratios_step5_run2.txt`).
- **Filling a short list in order took less here than sorting it after** (`insert-1`, three lists of the search for a payment): each element put in from the back, past those with a greater key, in place of `sort_by`. 4.5%, 5.5% and 17.0% fewer instructions and 2.0%, 3.6% and 15.1% fewer cycles of the whole run (40 pairs a deck, loads of 9 to 36; `goldfish_pairs_step5_strict-1_insert-1_run1.txt`). Shown for the lists of this search: 4.4 to 5.7 mana on average and 19 at most, 0.9 to 1.4 pips asked for and 7 at most (`goldfish_list_lengths_step5_run1.txt`, in Python's games; a pip counts there also where too little mana keeps the list from being made). Longer lists were not measured, and inserting takes the square of the length at worst.
- **A pass that gave the same in each try was worth making once**: the order of a pool's mana, made once a question in place of once a try, 2.5%, 2.3% and 4.7% fewer instructions on anvil-chorus, zada-hedron-grinder and broodfire-hatchery (`insert-a` to `passes-a`, `goldfish_trials_step5_run1.txt`). That is a screen of trial builds: cycles of this change alone were not measured in pairs. The label that has it, `passes-1`, has two changes more, not told apart in its pairs.
- **Instructions fall by more than cycles** in each of the four labels on each deck, 1.04 to 2.24 times as far in percent: a count says which of two forms is worth a pair, not what it will give. Why was not looked into.
- **What a screen of trial builds tells** (`trials.py`, the least of three counts of instructions): forms that differ by several percent. Two builds of the same code, comments aside, were 0.1% to 0.9% apart (two pairs, three decks), so two forms closer than that are not told apart, and a form set aside on less is not shown to be no better (`goldfish_trials_step5_run1.txt`). A label is kept by its pairs, never by the screen.
- **One generic function for lists of several types was refused in each of five spellings** (`goldfish_trials_step5_run1.txt` has the messages): put into its caller, a function may not call a block twice; an element that is only looked at cannot be stored, it has to be handed over; `Vec.insert` raises a failure to handle. One type for the three lists, a key and a place (`Ranked` in `pool.blood`), did it.
- **A function whose last act is a call was missing from `sample`'s stacks while that call ran**: in `payable-1` `Pool.is_payable` ends with the call of `Pool.match_pips`, and no stack of the profiles, built with `--lto thin` or without, has it as that call's caller; frames above it stand there. In `strict-1`, where the same function is called from within `Pool.allocate`, that one is there in nearly all of the samples. Seen of this one call. So the script that files samples by the caller had to name `Pool.match_pips` too: until then such tries fell under "the rest of a game" (`goldfish_profile_step5_payable-1_{deck}_run1`, its call graphs; "The profile at the end", Step 5).
- **Filling a set from a list at each pricing cost about a quarter of the cycles**: the library, 82.5 to 86.1 cards, put into a set at each pricing of an assembly line with an open slot, 29.7, 64.8 and 68.1 times a game (anvil-chorus, zada-hedron-grinder, broodfire-hatchery, as below). Without it (`fetches-1`) 25.8%, 25.4% and 22.3% fewer cycles and 12.4%, 11.5% and 12.4% fewer instructions. The estimated net saving for each insertion no longer made, from Python's rounded counts: about 5.8, 5.9 and 5.7 cycles and 8.3, 8.0 and 8.4 instructions, with what the work put in its place takes already taken off; zada-hedron-grinder's are a little low, since its library is still gone through at 11.9 of its 64.8 pricings a game. The work removed ran at about 1.4, 1.4 and 1.5 instructions a cycle, where the whole binary ran at 3.01, 3.07 and 2.62 ("`fetches-1`", Step 5; `goldfish_left_out_step5_sets-1_run1.txt`). *A hypothesis*: each insertion reads, changes and writes one of the set's four words, often the one that the card before it wrote, so each waits for the last. No counter of the cache or of branches was read. So fewer instructions do not bound what a change gives in time: here the cycles fell about twice as far.
- **A set of cards as four words of 64 bits, joined, met and counted whole, in place of a loop over a line's cards** (`sets-1`): on anvil-chorus, where no piece is looked for, 0.14% fewer instructions and cycles within the noise; 14.7% fewer instructions and 11.1% fewer cycles on zada-hedron-grinder, where 734 a game are, and 1.9% and 1.9% on broodfire-hatchery with 41. The share of the fall in instructions that is what the sets let be passed over, by a count of trial builds: on anvil-chorus the change is too small to divide; 31.4% on zada-hedron-grinder; on broodfire-hatchery about a third by the same count, but the two builds are 0.7% apart, and two pairs of builds of the same code were 0.3% and 0.4% apart on this deck and up to 0.9% on another, so the share is not firm ("`sets-1`", Step 5).
- **A set that is kept as cards leave costs little where nothing asks it**: +0.18% of the instructions for anvil-chorus, and 9.9% fewer cycles where each of its questions was a search through the library (`library-1`, zada-hedron-grinder). A card with copies needs its count beside the set: it is gone with the last one only.
- **A type's private fields are open to every file of its namespace**, so `priv` does not hold an abstraction inside one: with `mut pile: Library` in `lines.blood`, `pile.cards.clear()` there passes `blood check` (2027-01-02, raw output not kept), though `cards` is `priv` in `library.blood`. A type that the compiler is to hold needs a namespace of its own.
- **A test that counts spellings in the source is no such guard**: it fails on the seven edits that were made for it (`mutations_goldfish_step5_held_run4.txt`), and code that says the same in other words passes.
- **An overflow check can be what shows a fault, and hide whether a test would**: a count that goes under nothing ends the program before any answer is compared. The same edit with `wrapping_sub` says whether an assertion fails too (Checks shown to fail, above).
- **`diff -ru` leaves new files out of a patch** and only names them: five trial patches lacked `library.blood`, which they add, so none of their binaries could be built again from its patch. `-N` puts them in; and a form is now built from its patch, not from its folder, so that one that does not make it cannot be measured (`line_trial.py`; "The forms that were tried", Step 5).
- **`sample` can end well with an empty call graph**: one run of the group's profiles did, and the scripts after it divided by nothing. `prof.py` makes such a run again and says so ("Three things about the profile scripts", Step 5).

### JSON, stdin, timing

- `@std.Json(deny_unknown_fields)` refuses an unknown key at every depth. A missing or null key is refused unless its type is an `Option`, which reads both as `.None`; a field with a default may be missing and still not null (below), as `answer` and `audit` of a request. Repeated keys, trailing text, fractions for integers, negative numbers for `u64` and invalid UTF-8 are refused. Checked key by key on the built binary.
- The error names the field, not its path: `field \`rank\`: expected i64, found Token.Missing at byte 32090`.
- A field with a default in its declaration (`rank: i64 = 0`) is no longer refused when missing. That is the way to a field that may be left out and may not be null: `answer: str = "records"`. For a number, `@std.Json(raw)` on a `str` keeps the value as it is written, empty where there is none, to be read by hand (`goldfish/wire.blood`).
- An enum of names alone takes `{"off":{}}` for `"off"`, the form of a variant with fields (`goldfish_enum_spellings_step5_run1.txt`). Where only the text is right, read a `str` and match it, as `goldfish/wire.blood` does since `strict-1`; the same name with a null in the object was refused already (`goldfish_enum_fields_step5_figures-1_run1.txt`).
- `tag: "kind"` gives Python-style tagged unions.
- `std.perf.now_ns()` is wall time: with the machine loaded, one request took 1.3 s and later 9.7 s, at 1.2 to 1.4 s of CPU both times (measured once on 2026-12-28, raw output not kept).

### Speed, size, tools

- An index past a list's end stops a release build too, thin LTO included: exit 101, `blood trap: bounds_check ... index 6 out of bounds for len 3` (`bench/results/stage1_profile_2026-12-29/probe_bounds_run1.txt`).
- A build after an edit takes about 1 to 4 s of wall time on a loaded machine (1.3 to 1.6 s of CPU); the first took 2.5 s (6 s of CPU); an unchanged one 0.02 s. Two builds of the same source and output name are byte-identical. (Measured once on 2026-12-28, raw output not kept.)
- The binary is about 650 kB, 881 with the pool of threads.
- `--lto thin` on unchanged source takes 7 to 8% off the cycles and the CPU time and 8 to 9% off the instructions, with the same answers byte for byte; the binary is no larger (648,296 bytes against 650,392), and no allocation is removed. 30 pairs a deck (`results.md`, Change 1).
- Cards as one-byte ids and tables read by id, in place of names and maps, take 53 to 58% off the cycles and the CPU time, 14 to 19% off the allocations and 30 to 32% off the bytes allocated, with the same answers byte for byte. 20 pairs a deck (`results.md`, Change 2).
- Lists kept from turn to turn and game to game, in place of new ones, with lands of a type counted and not listed (`of_type`), take 8.7 to 12.5% off the cycles and 8.7 to 11.2% off the CPU time, 14 to 16% off the instructions, 36 to 40% off the allocations and 35 to 38% off the bytes allocated, with the same answers byte for byte; no difference in peak memory was seen, nor in broodfire-hatchery's wall time. 30 pairs a deck (`results.md`, Change 3, run 2; run 1 was to start at a load under 25, started at 62 and stands apart there, and the limit was raised from 25 to 35 before run 2, which started at 34.9).
- Payment done in one kept list, in place of new ones at each step, takes 35 to 38% off the cycles and the CPU time, 40 to 44% off the instructions, and over 99% of the allocations and 93 to 97% of the bytes allocated, with the same answers byte for byte. More than 99% of the games after a chunk's first allocate nothing; the rest are the records' lists as they grow, costs read for the first time and, inferred, kept lists that grow. 30 pairs a deck (`results.md`, Change 4, run 4).
- Records in arrays, one row of two-byte figures a game in a list made to size, in place of maps by turn and lists that grow, take 8 to 10% off the cycles, 5 to 11% off the CPU time, 9 to 15% off the instructions, 19 to 41% off the peak memory (what makes it fall was not measured: `results.md`, Change 5, Peak memory by the number of chunks) and 66 to 87% off the bytes allocated, with the same answers byte for byte. No game allocates for its record, in runs of up to 10,000 games. 30 pairs a deck (`results.md`, Change 5).
- A request's 16 chunks on 16 threads of one process, in place of 16 processes, take 63 to 67% off the wall time of the binaries, 8 to 11% off their CPU time, and an estimated 22 and 24% off the resident memory that the 16 held at once on anvil-chorus and zada-hedron-grinder (the median pair; the weak ends of the intervals are 15 and 18%). That holds only if no living process's size fell by more than 48 KiB between two readings, which is observed and not guaranteed. On broodfire-hatchery nothing is decided, nor on any deck by footprint, which leaves out the pages that processes share, or at 400,000 games. No loss of memory was shown, which is not to say that there is none. The one process holds 5.5 to 7.5 times as much as the largest of the 16, at 400,000 games 9.7 to 11.3 times. One thread to 16 is 6.7 to 6.8 times as fast, on 6 faster and 12 slower cores. On one thread nothing is lost in cycles, and 31 to 45% of the peak memory goes, over two runs. 30 pairs a deck (`results.md`, Change 6).
- A process that plays one game takes about 2.4 ms of CPU and 2.5 MiB (median of 40, load average 126; wall 6 to 7 ms; measured on 2026-12-28, raw output not kept). One process a chunk costs little: the median CPU of the parallel figure is 0.2 to 6.4% above that of the one-core one, where Python's pool adds 8.8 to 13.7%.
- The JSON outside the binary is mostly Python's `json.loads` of the response: 0.06 s of CPU for 4.2 MB, 0.18 s for 12.3 MB (broodfire-hatchery, five colours). Building and encoding the request takes under 0.001 s, `merge_stats` 0.005 to 0.012 s; the checks of `decoded` add about 0.07 s at 12.3 MB (measured once on 2026-12-28, raw output not kept). The binary's wall time outside its loops (it starts, decodes the request and writes the response) was 0.02 to 0.08 s for anvil-chorus, 0.01 to 0.03 s for zada-hedron-grinder and 0.03 to 0.19 s for broodfire-hatchery over the 7 timed one-core samples.
- Memory grows with the games in a request: up to `records` the binary holds the response's text, which it writes in one piece at the end, and the records of the chunk it is playing, which it adds to that text and drops before the next chunk. `threads` holds a text a chunk and the records of the chunks being played. 100,000 games of anvil-chorus peak at 20 MiB as 16 chunks and at 39 MiB as one (the 39 measured once on 2026-12-28, raw output not kept), 6,250 games at 6.4 MiB (stage 1).
- `std.json.Writer`'s buffer doubles as it grows: a chunk's text of 266 kB took 1 MiB of allocations (`results.md`, Change 6, Where the memory goes). `Writer.with_capacity` and `reserve` take a size; not tried.
- `sample` puts most time in string comparison, map lookup and string hashing (`std.str_eq`, `std.seek`, `std.hash_bytes`): the cost of names as keys, kept on purpose (measured once on 2026-12-28, raw output not kept).
- The compiler reports errors in stages (parse, then types and borrows), so a fixed batch uncovers another; borrow errors came last.
- `blood lint` flags `push_byte` of a byte not proven ASCII; slices or `std.text.from_scalar` avoid it.
- `blood profile` runs the program without the request given on its own stdin (exit 2), so it needs a copy that reads a file (above, Storage kept from game to game); `blood build --symbols` with macOS `sample` works. Without `--symbols` the samples have no names.
- No source coverage. `blood build --pgo generate=DIR` makes a binary that counts, whoever drives it; `xcrun llvm-profdata merge`, then `blood profile --profdata`, list the counts by function. Tried on three requests (once on 2026-12-28, raw output not kept).
- `blood fmt` is not implemented.
- A failed build leaves the old binary in place, so a test run after it tests the old program: compare the binary's hash.
- No miscompile or suspected compiler bug was met.
