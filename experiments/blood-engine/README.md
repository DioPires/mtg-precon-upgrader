# Blood port of the mana engine

## What this is

The run-time path of `scripts/mana_engine_lib.py` at commit `867d9008`, ported line for line to Blood 0.0.26 for three decks: anvil-chorus, zada-hedron-grinder and broodfire-hatchery. Names stay the keys, as in Python. Contract: `adapter/wire.py`. Each file in `engine/` holds the part of the Python module it is named after. It is an experiment that measures the difference in run time: nothing outside this folder uses it, and the exporter still calls Python. Every measured figure, by stage, with its raw file: [`results.md`](results.md). What follows: [`roadmap.md`](roadmap.md).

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
```

stdout: the records. stderr: `chunk INDEX loop_ns NANOSECONDS` per chunk (wall time). Exit 0 played, 2 refused (stdout empty, reason on stderr's last line), 1 stdin or stdout failed, 101 an `assert` or bounds check stopped the program.

## How to run everything

From the repository root. The tests need the binary (Build and run), except those of the adapter alone and the ones named `test_python_*`.

```bash
# Quick tests: every file, parity at 320 games a deck. 34 s at a load average of 98 to 115.
BLOOD_PARITY_GAMES=320 uv run --with pytest python -m pytest -q experiments/blood-engine/tests

# Full parity: 100,000 games a deck. 13 min 8 s at a load average of 105 at its start and 125 at its end.
uv run --with pytest python -m pytest -q experiments/blood-engine/tests/test_parity.py

# Benchmark: 100,000 games, a warm-up and 7 pairs a deck and layout. 13 min at a load average of 33 to 103.
# runN: the next free number.
uv run python experiments/blood-engine/bench/compare.py --json experiments/blood-engine/bench/results/compare_867d9008_0914dc2b_runN.json

# The shuffles' share of Python's loop: 100,000 games, 5 repeats a deck.
uv run python experiments/blood-engine/bench/shuffle_share.py --json experiments/blood-engine/bench/results/shuffle_share_867d9008_runN.json

# Coverage of the adapter and the benchmark's Python.
export BLOOD_PARITY_GAMES=320 COVERAGE_FILE=$(mktemp -d)/.coverage
uv run --with coverage --with pytest python -m coverage run --rcfile=experiments/blood-engine/tests/coverage.ini -m pytest -q experiments/blood-engine/tests
uv run --with coverage python -m coverage combine --rcfile=experiments/blood-engine/tests/coverage.ini
uv run --with coverage python -m coverage report --rcfile=experiments/blood-engine/tests/coverage.ini -m
```

**A results file is never overwritten.** Each run gets a name of its own and a row in [`results.md`](results.md); the scripts in `bench/` make the `--json` file before they measure and refuse a path that is there already, so the second of two runs started on one path stops. A run that stops before its first results leaves no file. Each report is written whole to a file beside it and then put in its place, so a write that fails, on a full disk for one, leaves the decks written before it.

`BLOOD_PARITY_GAMES` is a whole number of 1 or more; the run stops on any other value. `compare.py` takes 32 games or more (2 for each of the 16 chunks) and runs on macOS only: it reads the CPU's name through `sysctl`. It hashes the binary before the first sample and after each deck, and writes nothing more once the hash differs.

`coverage combine` warns of files it cannot read: they belong to workers of the exporter's pool, which it stops while they write them. The report does not need them.

## How correctness is shown

- **Parity** (`tests/test_parity.py`): Python plays the exporter's 16 seeded chunks, 100,000 games a deck, and each library is copied as it is shuffled. Blood gets the same libraries. Its records equal Python's game by game (one record a game) and chunk by chunk (one record a chunk, the mode the benchmark times), and the merged record has the fingerprint of `bench/results/python_baseline_867d9008.json`. One built order covers a branch that seeded games rarely reach: a paid mulligan whose hand is all lands, the one to bottom neither first nor last in it. Last full run, on the binary the benchmark timed (sha1 `0914dc2b...`) and with the adapter's extended checks of the answer: 12 passed in 466.52 s (`bench/results/parity_867d9008_0914dc2b_run3.txt`). The run before it, ahead of those checks: 12 passed in 787.95 s (`bench/results/parity_867d9008_0914dc2b_run2.txt`).
- **Shadow run** (`tests/test_shadow.py`): the three decks' own hand-worked tests run unchanged, and each of their calls of `run_simulation` is played again by Blood on the same cards and libraries. Where Python raises, Blood must refuse and name the same card, symbol or field. Replayed, and asserted deck by deck once each comparison has held: anvil-chorus 47 runs (41 records, 6 refusals), zada-hedron-grinder 104 (103, 1), broodfire-hatchery 31 (30, 1).
- **Wire** (`tests/test_wire.py`): the adapter refuses a fourth deck and every declaration the port does not play, a land of two mana among them; an answer of the binary that breaks the contract is refused before any of it is used (`decoded` in `adapter/run.py`, which the parity test and the benchmark share; what each key of a record must hold is the table in `invariants` there, and what it leaves out follows this list); the binary refuses an unknown or missing field, a deal that is not a permutation of the decklist, deals left over or missing, a card twice and a card without an entry.
- **Seeded deals** (`tests/test_seeded.py`): one seed gives one record, another seed another, and a chunk's record is its games' merged.
- **Benchmark** (`tests/test_bench.py`, and `bench/compare.py` at each sample): Python's record must have the baseline's fingerprint, and Blood's figures must lie within 4 standard errors of Python's.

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

### Coverage

From the quick tests, sides run by the benchmark in processes of their own included: `adapter/run.py`, `adapter/wire.py`, `bench/compare.py`, `bench/python_baseline.py` and `bench/shuffle_share.py` 100% each (measured on 2026-12-29, raw output not kept).

Blood: not measured. `blood test` and `blood build` in 0.0.26 have no source coverage, and these checks drive the binary from outside. The nearest tool counts how often each function ran (below, Speed, size, tools).

## Results

`bench/compare.py`, 100,000 games, n = 7 pairs a deck and layout after one warm-up pair, 2026-12-29 00:03 to 00:15 UTC, Apple M5 Pro, 18 cores, Python 3.13.13, Blood 0.0.26, binary sha1 `0914dc2b`. Void samples: 0, which rests on one distinct comparison a deck: the seeds are fixed, so each side's record is the same at every sample. Each pair runs Python first, so effects of the order are not controlled. Every raw sample: `bench/results/compare_867d9008_0914dc2b_run2.json`.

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

- The port follows the Python engine part for part, with names as keys. What still differs is the languages' own: static types, ownership (copies where Python shares a reference), string hashing (Python keeps a string's hash) and JSON at the boundary; and the few steps listed under "Python idioms that needed another shape".
- End to end, the two sides prepare differently. Python builds the engine's tables once, at import, outside the figures; Blood builds them in every process, inside them. The exporter's parallel workers each start an interpreter, receive every card's data and check the declaration again; a Blood process receives its deck's cards only.
- Timed runs use each side's own shuffle (Python's `random.shuffle`, Blood's `std.rand`), so the figures include the generators. Python's shuffles are 8.1% (7.9 to 8.4) of its loop's CPU for anvil-chorus, 8.8% (8.6 to 9.2) for zada-hedron-grinder and 7.1% (6.8 to 7.3) for broodfire-hatchery: median and range of 5 repeats, measured apart by `bench/shuffle_share.py` at a load average of 54 to 161 (`bench/results/shuffle_share_867d9008_run1.json`). What Blood's own shuffles cost was not separated.
- Three of the simplest decks. Nothing is learned about decks that use the parts not ported.
- Blood 0.0.26 is a pre-alpha compiler with open bugs that give wrong results without an error. The evidence is equal records on the recorded games (3 x 100,000 seeded, and the hand-worked ones), and a record does not show everything: which land a mulligan bottomed shows only through later turns.
- The engine on `main` keeps changing. The port matches `867d9008` only.
- The machine was shared and busy during every run, and no run on a quiet machine was made. Wall times carry that load; CPU times carry it less, but not free of it (shared caches, faster and slower cores).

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

### JSON, stdin, timing

- `@std.Json(deny_unknown_fields)` refuses an unknown key at every depth. A missing or null key is refused unless its type is an `Option`, which reads both as `.None`. Repeated keys, trailing text, fractions for integers, negative numbers for `u64` and invalid UTF-8 are refused. Checked key by key on the built binary.
- The error names the field, not its path: `field \`rank\`: expected i64, found Token.Missing at byte 32090`.
- A field with a default in its declaration (`rank: i64 = 0`) is no longer refused when missing.
- `tag: "kind"` gives Python-style tagged unions.
- `std.perf.now_ns()` is wall time: with the machine loaded, one request took 1.3 s and later 9.7 s, at 1.2 to 1.4 s of CPU both times (measured once on 2026-12-28, raw output not kept).

### Speed, size, tools

- A build after an edit takes about 1 to 4 s of wall time on a loaded machine (1.3 to 1.6 s of CPU); the first took 2.5 s (6 s of CPU); an unchanged one 0.02 s. Two builds of the same source and output name are byte-identical. (Measured once on 2026-12-28, raw output not kept.)
- The binary is about 650 kB.
- A process that plays one game takes about 2.4 ms of CPU and 2.5 MiB (median of 40, load average 126; wall 6 to 7 ms; measured on 2026-12-28, raw output not kept). One process a chunk costs little: the median CPU of the parallel figure is 0.2 to 6.4% above that of the one-core one, where Python's pool adds 8.8 to 13.7%.
- The JSON outside the binary is mostly Python's `json.loads` of the response: 0.06 s of CPU for 4.2 MB, 0.18 s for 12.3 MB (broodfire-hatchery, five colours). Building and encoding the request takes under 0.001 s, `merge_stats` 0.005 to 0.012 s; the checks of `decoded` add about 0.07 s at 12.3 MB (measured once on 2026-12-28, raw output not kept). The binary's wall time outside its loops (it starts, decodes the request and writes the response) was 0.02 to 0.08 s for anvil-chorus, 0.01 to 0.03 s for zada-hedron-grinder and 0.03 to 0.19 s for broodfire-hatchery over the 7 timed one-core samples.
- Memory grows with the games in a request: the binary holds the response's text, which it writes in one piece at the end, and the records of the chunk it is playing, which it adds to that text and drops before the next chunk. 100,000 games of anvil-chorus peak at 20 MiB as 16 chunks and at 39 MiB as one (the 39 measured once on 2026-12-28, raw output not kept), 6,250 games at 6.4 MiB.
- `sample` puts most time in string comparison, map lookup and string hashing (`std.str_eq`, `std.seek`, `std.hash_bytes`): the cost of names as keys, kept on purpose (measured once on 2026-12-28, raw output not kept).
- The compiler reports errors in stages (parse, then types and borrows), so a fixed batch uncovers another; borrow errors came last.
- `blood lint` flags `push_byte` of a byte not proven ASCII; slices or `std.text.from_scalar` avoid it.
- `blood profile` ran the program without the request given on its own stdin (exit 2), so it was no use here; `blood build --symbols` with macOS `sample` works. Without `--symbols` the samples have no names.
- No source coverage. `blood build --pgo generate=DIR` makes a binary that counts, whoever drives it; `xcrun llvm-profdata merge`, then `blood profile --profdata`, list the counts by function. Tried on three requests (once on 2026-12-28, raw output not kept).
- `blood fmt` is not implemented.
- A failed build leaves the old binary in place, so a test run after it tests the old program: compare the binary's hash.
- No miscompile or suspected compiler bug was met.
