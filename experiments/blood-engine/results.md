# Results: every measured figure, by stage

The one ledger of this work. Every measurement has a row or a table here with its raw file, or the words "raw output not kept". A results file is never overwritten: a new run gets a new file and new rows, and the old ones stay. `README.md` and `roadmap.md` quote this file.

How to read it: medians, with the least and the most in brackets, unless a column says otherwise. CPU is user and system time. Load is the machine's one-minute load average (18 cores). Every run was made on the same shared, busy machine: an Apple M5 Pro, macOS 27.3, Python 3.13.13. Python is `scripts/mana_engine_lib.py` at commit `867d9008`; Blood is 0.0.26, binary sha1 `0914dc2b`, unless a line says otherwise. Raw files are under `bench/results/`. Times of day are UTC.

## Stage 0: Python as it is

### The mana engine alone

Raw: `python_baseline_867d9008.json` (`bench/python_baseline.py`). 2026-12-28 (the file holds no time of day), commit `867d9008`, 100,000 games a deck in the exporter's 16 chunks, n = 5 after a warm-up. Inside: the chunks played and `merge_stats`; in parallel also the start of the exporter's pool of 16 workers. Outside, in wall time: importing the exporter, 0.031 s (once), and reading and checking a deck's data, 0.0026 s for anvil-chorus, 0.0030 for zada-hedron-grinder and 0.0036 for broodfire-hatchery (n = 1 each). Memory and the CPU of the parallel runs were not measured.

| Deck | One core, CPU s | One core, wall s | Parallel, wall s | Load before, after |
|---|---|---|---|---|
| anvil-chorus | 13.16 (12.25 to 13.39) | 16.39 (12.60 to 17.05) | 1.24 (1.23 to 1.36) | 18, 20 |
| zada-hedron-grinder | 13.36 (12.96 to 13.70) | 15.17 (14.43 to 20.03) | 2.15 (1.97 to 2.21) | 20, 39 |
| broodfire-hatchery | 15.07 (12.96 to 16.48) | 19.21 (13.06 to 22.53) | 2.62 (2.23 to 2.91) | 39, 33 |

### One export, by part

Raw: `time_split_2026-12-28/A.jsonl` (seven decks, two runs each) and `A_rest.jsonl` (the other ten decks on the shared core, one run each); driver: `driver.py`, `timedfn.py`. 2026-12-28, commit `867d9008`. Each line is one run (n = 1). Inside "mana" and "goldfish": the CPU of the pools that play them, the workers' start included (hidden-legion and verdant-tide play their mana games twice). Total: the CPU of the whole export. Rest: the wall time outside the mana runs and the goldfish section. perpetual-bloom's and scorched-orbit's mana simulations do not use the shared core.

| Deck | Run | Mana, CPU s | Goldfish, CPU s | Total, CPU s | Mana share | Goldfish share | Total wall s | Rest, wall s | Load |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 15.0 | 27.6 | 43.1 | 34.8% | 64.1% | 5.5 | 0.35 | 26 |
| anvil-chorus | 2 | 16.3 | 28.9 | 45.8 | 35.7% | 63.1% | 5.9 | 0.41 | 33 |
| zada-hedron-grinder | 1 | 15.6 | 53.1 | 69.2 | 22.6% | 76.7% | 8.9 | 0.37 | 28 |
| zada-hedron-grinder | 2 | 16.1 | 51.6 | 68.2 | 23.6% | 75.7% | 8.5 | 0.40 | 39 |
| broodfire-hatchery | 1 | 15.8 | 40.6 | 57.0 | 27.7% | 71.3% | 4.6 | 0.47 | 36 |
| broodfire-hatchery | 2 | 18.2 | 45.9 | 64.9 | 28.1% | 70.7% | 10.0 | 0.69 | 39 |
| eternal-harvest | 1 | 16.2 | 48.9 | 65.6 | 24.6% | 74.6% | 5.5 | 0.39 | 39 |
| eternal-harvest | 2 | 17.8 | 56.3 | 74.8 | 23.9% | 75.2% | 15.2 | 0.67 | 40 |
| scorched-orbit | 1 | 30.6 | 29.4 | 60.7 | 50.4% | 48.5% | 4.7 | 0.49 | 40 |
| scorched-orbit | 2 | 35.2 | 31.5 | 67.4 | 52.1% | 46.8% | 8.0 | 0.59 | 49 |
| chain-ignition | 1 | 16.0 | 134.3 | 150.9 | 10.6% | 89.0% | 14.6 | 0.46 | 38 |
| chain-ignition | 2 | 16.2 | 142.3 | 159.0 | 10.2% | 89.5% | 17.9 | 0.44 | 50 |
| perpetual-bloom | 1 | 37.3 | 60.7 | 98.5 | 37.8% | 61.6% | 12.7 | 0.42 | 38 |
| perpetual-bloom | 2 | 38.5 | 63.4 | 102.5 | 37.5% | 61.9% | 9.9 | 0.44 | 50 |
| creeping-corruption | 1 | 21.1 | 28.2 | 50.1 | 42.0% | 56.2% | 8.8 | 0.81 | 51 |
| eternal-agony | 1 | 20.6 | 30.3 | 51.5 | 39.9% | 58.8% | 8.4 | 0.57 | 51 |
| exponential-growth | 1 | 18.5 | 40.6 | 59.7 | 31.0% | 68.0% | 9.3 | 0.49 | 50 |
| gathering-shadow | 1 | 20.4 | 34.4 | 55.6 | 36.7% | 61.9% | 9.7 | 0.73 | 47 |
| hoard-and-bleed | 1 | 18.0 | 73.6 | 92.3 | 19.5% | 79.8% | 14.2 | 0.58 | 49 |
| tidal-legion | 1 | 17.9 | 29.4 | 47.8 | 37.5% | 61.4% | 6.9 | 0.39 | 48 |
| witherbloom-the-balancer | 1 | 21.3 | 34.8 | 56.7 | 37.6% | 61.3% | 10.0 | 0.65 | 52 |
| stampede-acres | 1 | 19.6 | 36.2 | 56.6 | 34.7% | 63.9% | 9.9 | 0.79 | 51 |
| hidden-legion | 1 | 67.9 | 31.1 | 100.2 | 67.8% | 31.0% | 19.1 | 1.65 | 47 |
| verdant-tide | 1 | 39.6 | 36.6 | 76.8 | 51.6% | 47.7% | 13.1 | 0.43 | 48 |

The 15 decks on the shared core, the first run of each: mana 343.6, goldfish 679.6, total 1033.1 CPU-s, so 33% and 66%.

### The simulation tests

Raw: `time_split_2026-12-28/tests/` (`B_cpu.jsonl`, `B2_cpu.jsonl`: a line a test; `B.log`, `B2.log`: the runs' output; `B2_sample.json`: where the tests' own process stood, sampled every 10 ms; `agg.py` sums a file). 2026-12-28, commit `867d9008`, the 29 files of `files.txt`, 2,048 tests, all passed; n = 1 a run. Inside CPU: each test's own and that of the processes it waited for; outside: starting pytest and collecting.

| Run | CPU s | Of it the tests' own process | Processes they started | `test_mana_engine_lib.py`, CPU s | `test_the_json_mode_writes_the_decks_simulation`, 14 exports | pytest's wall s | Load before, after |
|---|---|---|---|---|---|---|---|
| 1 (`B`), 21:41 to 22:00 | 2,104 | 81 | 2,023 | 1,453 | 1,089 (52%) | 1,140 | 39, 63 |
| 2 (`B2`), 22:01 to 22:07 | 1,663 | 68 | 1,595 | 1,318 | 999 (60%) | 342 | 61, 51 |

Peak memory, from the output of `time -l` at the end of each log ("maximum resident set size", bytes): 266,567,680, or 254.2 MiB, in run 1 (`B.log`, line 72) and 307,838,976, or 293.6 MiB, in run 2 (`B2.log`, line 64). It is the highest resident size of any one process among the command and those that ended under it, not a sum; which one it was is not recorded.

What the files say of the kinds of work, for run 2, in CPU seconds alone:

- The 14 exports of that one test are 999 of 1,663, 60%.
- The same 14 decks, exported alone (the first run of each, above), took 976.5, of it 643.4 in the goldfish: 66%. So the goldfish of the 14 exports is about 643.4 / 1,663 = 39% of the tests' CPU, if it costs the same CPU seconds inside the test as in the exports run alone. (If instead it were the same share of the test's exports, 66% of 999, it would be about 39.6%.)
- The tests' own process took 68, 4%: no more than that can be goldfish games played in it. The goldfish in the other processes that tests start (597 CPU-s outside the 14 exports) was not split off.

Withdrawn on 2026-12-29: an earlier split (goldfish about 44%, mana core at most 36%, start-up and compiling about 20%), whose arithmetic was not kept, and a recount of 42% for the goldfish, which added 51.7 seconds of wall time (`B2_sample.json` holds the time between samples) to CPU seconds.

## Stage 1: the line-for-line port

### First rough timings

2026-12-28, three runs a deck in each of two sets (n = 3, least to most). Raw output not kept; the number of games and the binary's sha1 were not noted with them. Inside: the binary alone, one process on one core; loop is the sum of `loop_ns`, wall time; CPU and peak footprint are the process's.

| Set | Load | Deck | Loop, wall s | CPU s | Peak footprint, MB |
|---|---|---|---|---|---|
| A | 29 to 37 | anvil-chorus | 1.23 to 1.36 | 1.16 to 1.22 | 20 to 21 |
| A | 29 to 37 | zada-hedron-grinder | 1.20 to 1.49 | 1.04 to 1.08 | 21 |
| A | 29 to 37 | broodfire-hatchery | 1.43 to 1.55 | 1.34 to 1.42 | 56 to 57 |
| B | 46 to 47 | anvil-chorus | 9.4 to 9.8 | 1.37 | 12 to 15 |
| B | 46 to 47 | zada-hedron-grinder | 6.1 to 7.6 | 1.17 | 11 to 16 |
| B | 46 to 47 | broodfire-hatchery | 5.2 to 5.9 | 1.46 to 1.49 | 39 to 52 |

### Benchmark, runs 1 and 2

Raw: `compare_867d9008_0914dc2b_run1.json` and `_run2.json` (`bench/compare.py`). Commit `867d9008`, binary `0914dc2b`, 100,000 games a deck in 16 chunks, n = 7 pairs a deck and layout after a warm-up pair, Python first in each pair. Each side's records are the same in both runs and at every sample.

| Run | Time | Load before a timed sample: anvil-chorus | zada-hedron-grinder | broodfire-hatchery | Void samples |
|---|---|---|---|---|---|
| 1 | 2026-12-28 22:57 to 23:30 | 113 to 181, median 166 | 130 to 185, median 175 | 97 to 148, median 119 | 0 |
| 2 | 2026-12-29 00:03 to 00:15 | 36 to 64, median 41 | 33 to 61, median 40 | 36 to 103, median 69 | 0 |

How they differ: run 2's adapter holds the binary's whole answer against the contract before it is used, so Blood's end-to-end and parallel figures hold that work too (run 1's checked little of it; the checks added after run 2 are under One-off measurements); and run 2 met a lower load, so its wall times are shorter. The binary and the engine-alone figure are the same work in both. **`README.md` and `roadmap.md` quote run 2.**

The ratio is Python's figure over Blood's, pair by pair. Inside:

- Engine alone, CPU: Python, the 16 `run_chunk` calls; Blood, its whole process, JSON included. Wall: Python, the same calls; Blood, the sum of its loop timers.
- End to end: from the decklist and card data in memory to the merged record in memory.
- Parallel: between the same points, 16 workers (Python, the pool's start included) or 16 processes (Blood).

| Figure | Deck | Run 1: Python s | Blood s | Ratio | Run 2: Python s | Blood s | Ratio |
|---|---|---|---|---|---|---|---|
| Engine alone, CPU | anvil-chorus | 14.55 | 1.42 | 10.3 (10.0 to 10.4) | 14.38 | 1.40 | 10.3 (9.1 to 10.9) |
| Engine alone, CPU | zada-hedron-grinder | 14.86 | 1.23 | 12.1 (12.0 to 12.6) | 13.89 | 1.18 | 12.1 (10.9 to 12.7) |
| Engine alone, CPU | broodfire-hatchery | 17.58 | 1.56 | 11.3 (11.1 to 11.8) | 16.69 | 1.49 | 11.2 (10.9 to 11.6) |
| Engine alone, wall | anvil-chorus | 69.41 | 7.14 | 10.7 (8.9 to 16.0) | 28.90 | 2.75 | 9.1 (6.8 to 14.5) |
| Engine alone, wall | zada-hedron-grinder | 55.78 | 4.28 | 12.3 (7.7 to 16.9) | 18.96 | 1.54 | 12.9 (10.2 to 16.2) |
| Engine alone, wall | broodfire-hatchery | 72.65 | 4.96 | 14.4 (6.7 to 22.4) | 26.87 | 2.59 | 11.7 (8.3 to 13.6) |
| End to end, CPU | anvil-chorus | 14.56 | 1.49 | 9.8 (9.5 to 9.9) | 14.38 | 1.50 | 9.6 (8.6 to 10.2) |
| End to end, CPU | zada-hedron-grinder | 14.87 | 1.30 | 11.4 (11.3 to 11.9) | 13.89 | 1.27 | 11.2 (10.1 to 11.6) |
| End to end, CPU | broodfire-hatchery | 17.60 | 1.79 | 9.9 (9.7 to 10.3) | 16.71 | 1.77 | 9.4 (9.1 to 9.8) |
| End to end, wall | anvil-chorus | 69.42 | 7.50 | 10.1 (8.4 to 15.5) | 28.91 | 2.93 | 8.6 (6.5 to 13.8) |
| End to end, wall | zada-hedron-grinder | 55.95 | 4.45 | 11.9 (7.4 to 16.3) | 18.99 | 1.66 | 11.9 (9.4 to 15.3) |
| End to end, wall | broodfire-hatchery | 72.72 | 5.81 | 12.7 (5.9 to 19.4) | 26.91 | 2.95 | 10.1 (7.4 to 11.2) |
| Parallel, CPU | anvil-chorus | 16.03 | 1.55 | 10.3 (10.1 to 10.6) | 15.94 | 1.57 | 10.2 (10.1 to 10.4) |
| Parallel, CPU | zada-hedron-grinder | 15.99 | 1.31 | 12.2 (12.1 to 12.5) | 15.11 | 1.27 | 11.9 (11.5 to 12.5) |
| Parallel, CPU | broodfire-hatchery | 19.13 | 1.86 | 10.2 (10.1 to 10.4) | 18.99 | 1.88 | 10.1 (9.9 to 10.3) |
| Parallel, wall | anvil-chorus | 4.80 | 0.30 | 15.6 (10.7 to 23.6) | 3.20 | 0.23 | 14.6 (11.9 to 16.0) |
| Parallel, wall | zada-hedron-grinder | 8.82 | 0.74 | 11.6 (9.8 to 13.8) | 2.17 | 0.20 | 11.2 (6.3 to 11.9) |
| Parallel, wall | broodfire-hatchery | 5.53 | 0.48 | 11.6 (8.6 to 11.8) | 5.21 | 0.54 | 9.9 (8.6 to 11.9) |

Peak memory, MiB, medians of the highest resident size of each process, which need not fall together. "Process" is the side's own Python process, about 37 MiB of it there before the timed part; "largest" the largest Python worker or Blood binary; "sum" the 16 binaries' peaks added, an upper bound.

| Deck | Layout | Run 1: Python process | Python largest | Blood's Python process | Blood largest | Blood sum | Run 2: Python process | Python largest | Blood's Python process | Blood largest | Blood sum |
|---|---|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | one core | 82.2 | none | 89.2 | 20.0 | 20.0 | 89.0 | none | 89.8 | 20.0 | 20.0 |
| anvil-chorus | parallel | 83.1 | 39.7 | 84.3 | 6.4 | 95.6 | 84.0 | 39.7 | 85.0 | 6.4 | 95.5 |
| zada-hedron-grinder | one core | 87.8 | none | 89.3 | 19.8 | 19.8 | 88.6 | none | 88.6 | 21.1 | 21.1 |
| zada-hedron-grinder | parallel | 82.6 | 39.6 | 85.9 | 6.4 | 94.1 | 83.5 | 39.5 | 83.8 | 6.4 | 97.0 |
| broodfire-hatchery | one core | 192.8 | none | 199.4 | 55.2 | 55.2 | 198.9 | none | 200.0 | 55.3 | 55.3 |
| broodfire-hatchery | parallel | 166.8 | 53.1 | 168.1 | 13.6 | 202.2 | 167.0 | 52.8 | 168.3 | 13.6 | 200.6 |

What Blood's one-core figure holds beside the engine: the CPU outside the binary (the request built, the answer read and checked, the merge), and the binary's wall time outside its loops (start, the request decoded, the response written).

| Deck | Response | Run 1: CPU outside the binary, s | Wall outside the loops, s | Run 2: CPU outside the binary, s | Wall outside the loops, s |
|---|---|---|---|---|---|
| anvil-chorus | 4.3 MB | 0.073 | 0.019 to 0.233 | 0.096 | 0.018 to 0.078 |
| zada-hedron-grinder | 4.2 MB | 0.073 | 0.023 to 0.150 | 0.098 | 0.013 to 0.027 |
| broodfire-hatchery | 12.3 MB | 0.221 | 0.061 to 0.308 | 0.287 | 0.032 to 0.195 |

### The shuffles in Python's loop

Raw: `shuffle_share_867d9008_run1.json` (`bench/shuffle_share.py`). 2026-12-28 23:50 to 23:57, commit `867d9008` (the file holds no time and no commit but in its name), 100,000 games a deck, n = 5. Inside: the CPU of as many `random.shuffle` calls on the 99 cards as the games made deals, over the CPU of the 16 chunks played in the same process. Blood's own shuffles were not separated.

| Deck | Deals | Loop, CPU s | Shuffles, CPU s | Share | Load |
|---|---|---|---|---|---|
| anvil-chorus | 114,703 | 13.83 (13.59 to 14.08) | 1.13 (1.12 to 1.14) | 8.1% (7.9 to 8.4) | 54 to 82 |
| zada-hedron-grinder | 126,434 | 14.28 (13.86 to 14.72) | 1.26 (1.25 to 1.28) | 8.8% (8.6 to 9.2) | 56 to 161 |
| broodfire-hatchery | 119,548 | 16.90 (15.48 to 17.09) | 1.17 (1.11 to 1.20) | 7.1% (6.8 to 7.3) | 63 to 127 |

### Correctness runs

The binary `0914dc2b`, n = 1 each. Inside: pytest's wall time. Full parity is `tests/test_parity.py` at 100,000 games a deck; quick is every test file, parity at 320 games a deck.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Full parity 1, 2026-12-28 | 11 passed | 1,059.89 s | 50 to 134 | raw output not kept |
| Full parity 2, 2026-12-29 00:15 to 00:29, after the review's fixes | 12 passed | 787.95 s | 105 before, 125 after | `parity_867d9008_0914dc2b_run2.txt` |
| Full parity 3, 2026-12-29 00:59 to 01:07, with the adapter's extended checks of the answer | 12 passed | 466.52 s | 63 before, 70 after | `parity_867d9008_0914dc2b_run3.txt` |
| Quick 1, 2026-12-28 | not noted | 25 s | 107 | raw output not kept |
| Quick 2, 2026-12-29 00:30, after the review's fixes | 121 passed | 33.91 s | 115 before, 98 after | raw output not kept |
| Quick 3, 2026-12-29 00:49, after the second review's fixes | 154 passed | 42.20 s | 62 before, 90 after | raw output not kept |
| Quick 4, 2026-12-29 00:53, the same with one test more | 155 passed | 51.91 s | 115 before, 98 after | raw output not kept |
| Quick, under `coverage`, 2026-12-29 00:55 to 00:57 | 155 passed; 685 statements, 0 missed: `adapter/run.py` 121, `adapter/wire.py` 183, `bench/compare.py` 212, `bench/python_baseline.py` 122 and `bench/shuffle_share.py` 47, 100% each | 105.84 s | 98 at about its start | raw output not kept |
| Quick 5, 2026-12-29 01:04, after the third review's fixes | 160 passed | 36.67 s | 51 before, 60 after | raw output not kept |
| Quick, under `coverage`, 2026-12-29 01:05 to 01:06, the same | 160 passed; 687 statements, 0 missed: as above but `bench/python_baseline.py` 124, 100% each | 69.30 s | 60 before, 65 after | raw output not kept |

### One-off measurements

On 2026-12-28, but for the row that says otherwise. Raw output not kept, but the binary's size, which `ls` shows. One measurement each (n = 1), unless the row says otherwise.

| What | Figure | Inside, n, load |
|---|---|---|
| Size of the binary | 650,392 bytes | n = 1 |
| `blood build` after an edit | 1 to 4 s wall, 1.3 to 1.6 s CPU | several builds, loaded machine |
| `blood build`, the first | 2.5 s wall, 6 s CPU | n = 1 |
| `blood build`, nothing changed | 0.02 s wall | n = 1 |
| A process that plays one game | 2.4 ms CPU, 6 to 7 ms wall, 2.5 MiB peak | median of 40, load 126 |
| `json.loads` of the response | 0.06 s CPU at 4.2 MB, 0.18 s at 12.3 MB | Python's side, zada-hedron-grinder and broodfire-hatchery |
| Building and encoding a request | under 0.001 s CPU | Python's side |
| `merge_stats` | 0.005 to 0.012 s CPU | Python's side, the three decks |
| `decoded`, the parsing and the checks | 0.25 to 0.26 s CPU at 12.3 MB, 0.19 s of it `json.loads` | broodfire-hatchery, n = 3 and 1, load not noted |
| `decoded` before and after the checks added on 2026-12-29, after benchmark run 2 | 0.081 to 0.085 s and 0.083 to 0.086 s CPU at 4.2 and 4.3 MB; 0.239 to 0.252 s and 0.246 to 0.256 s at 12.3 MB: 0.002 to 0.003 s more, and 0.005 to 0.007 s | measured once on 2026-12-29, raw output not kept: medians of 15, the two in turn in one process, in each of three sets; the 100,000-game answers of the benchmark's seeds; load about 100 |
| Peak memory of one chunk of 100,000 games | 39 MiB, where 16 chunks in one process take 20 | the binary alone, anvil-chorus |
| Profile (`sample`) | most time in `std.str_eq`, `std.seek` and `std.hash_bytes` | string comparison, map lookup and string hashing; no shares noted |
| One request on a loaded machine, twice | 1.3 s and 9.7 s wall, 1.2 to 1.4 s CPU both times | the binary alone |

## Between stages: stage 1's profile and the probes for stage 1b

Taken 2026-12-29 on commit `f7ee7534`, binary `0914dc2b`, to decide what stage 1b changes. Raw files, the scripts that made them and how each was produced: `bench/results/stage1_profile_2026-12-29/` (its `README.md`). The figures below are that folder's, quoted from the run's report and not yet recomputed here; stage 1b's first step recomputes them from the raw files and replaces this note.

| What | Figure (anvil-chorus / zada-hedron-grinder / broodfire-hatchery) | n, load | Raw |
|---|---|---|---|
| Share of samples in name lookup (string compare, hash, map seek) | 46 / 44 / 41% | 16 runs a deck, 51 to 84 | `shares.txt`, `sample/`, `sample2/` |
| Share in allocating, freeing and dropping | 18 / 22 / 17% | the same | the same |
| Share in copies | 11 / 12 / 11% | the same | the same |
| Share in payment logic | 7 / 6 / 13% | the same | the same |
| Allocations a game | about 220, 41 to 42 kB | 1 | `heap_counts.txt`, `alloc_*.txt` |
| Unchanged source with `--lto thin`, change in cycles | -6.5 to -7.6% | 5, 53 to 97 | `build_flags_run1.jsonl` |
| Experiment: library and hand as `u8` ids, two readers by id, CPU | 1.34 to 0.80 s / 1.17 to 0.66 s / 1.50 to 0.97 s | 5, 48 to 55 | `ids_experiment_run1.jsonl`, `ids_experiment.diff` |
| Lookup by kind of table | `Map<str>` 6.3 ns, `Map<u32>` 1.4 ns, `Vec[id]` 0.28 ns | 5, 36 | `probe_lookups.txt` |
| Threads probe, 16 jobs over one shared table, wall | about 0.8 s at 1 thread, 0.06 to 0.08 s at 16 | 3, 36 | `probe_threads.txt` |

## Gains so far

One row a stage and deck, against stage 0 (Python as it is) and against the stage before; a later stage adds its rows and changes none. Python's figures are those of the same pairs (run 2). Ratios are medians of the paired ratios. Memory is medians of peaks: on one core Python's one process; then Blood's Python process and its binary, read apart, and the most the two can have held at once (the median of each sample's sum). What they held at once was not measured.

| Stage | Deck | Engine alone, CPU | End to end on one core, CPU | End to end on one core, wall | Parallel, wall | Peak memory, one core | Largest worker, parallel | Against the stage before |
|---|---|---|---|---|---|---|---|---|
| 1, line for line | anvil-chorus | 14.38 to 1.40 s, ratio 10.3 | 14.38 to 1.50 s, ratio 9.6 | 28.91 to 2.93 s, ratio 8.6 | 3.20 to 0.23 s, ratio 14.6 | 89.0 MiB; Blood 89.8 and 20.0, at most 109.7 at once | 39.7 to 6.4 MiB | the same: stage 0 is the stage before |
| 1, line for line | zada-hedron-grinder | 13.89 to 1.18 s, ratio 12.1 | 13.89 to 1.27 s, ratio 11.2 | 18.99 to 1.66 s, ratio 11.9 | 2.17 to 0.20 s, ratio 11.2 | 88.6 MiB (88.594); Blood 88.6 (88.578) and 21.1, at most 109.4 at once | 39.5 to 6.4 MiB | the same: stage 0 is the stage before |
| 1, line for line | broodfire-hatchery | 16.69 to 1.49 s, ratio 11.2 | 16.71 to 1.77 s, ratio 9.4 | 26.91 to 2.95 s, ratio 10.1 | 5.21 to 0.54 s, ratio 9.9 | 198.9 MiB; Blood 200.0 and 55.3, at most 255.3 at once | 52.8 to 13.6 MiB | the same: stage 0 is the stage before |

As a whole, an export has gained nothing yet: the exporter still calls Python.
