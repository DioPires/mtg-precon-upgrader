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

Taken 2026-12-29 on commit `f7ee7534`, binary `0914dc2b`, to decide what stage 1b changes. Raw files, the scripts that made them and how each was produced: `bench/results/stage1_profile_2026-12-29/` (its `README.md`). The figures below were recomputed from the raw files on 2026-12-29 by its `scripts/recompute.py`, whose output is `recomputed_run1.txt`. A share is taken run by run and its median given, with the least and the most; `sample` counts wall time and some causes are told by source line, so shares are approximate. A change is the median over the runs of the paired change, the label against stage 1 in the same run.

| What | anvil-chorus | zada-hedron-grinder | broodfire-hatchery | n, load | Raw |
|---|---|---|---|---|---|
| Share in name lookup (string compare, hash, map seek) | 46.3% (37.6 to 58.8) | 43.9% (36.0 to 58.5) | 40.3% (30.7 to 46.6) | 16 runs a deck, 51 to 84 | `sample/`, `sample2/` |
| Share in allocating, freeing and dropping | 18.2% (15.5 to 29.7) | 21.7% (14.0 to 27.0) | 16.9% (10.1 to 22.6) | the same | the same |
| Share in copies | 10.8% (5.9 to 22.1) | 12.8% (7.9 to 20.1) | 11.2% (7.0 to 17.3) | the same | the same |
| Share in payment logic | 7.4% (0.0 to 9.2) | 5.9% (4.2 to 10.8) | 12.9% (9.1 to 16.9) | the same | the same |
| Share in the shuffle | 2.0% (0.0 to 4.7) | 2.9% (1.4 to 5.5) | 1.9% (1.2 to 6.0) | the same | the same |
| Allocations a game | 221.6, 40.7 kB | 219.3, 41.9 kB | 225.5, 42.3 kB | 1 | `heap_counts.txt` |
| `--lto thin`, change in cycles | -6.5% (-8.4 to -6.4) | -7.6% (-9.8 to -7.5) | -6.9% (-7.2 to -5.2) | 5, 52 to 97 | `build_flags_run1.jsonl` |
| `--lto full`, change in cycles | -8.1% (-10.3 to -7.0) | -9.2% (-11.3 to -7.0) | -7.3% (-7.7 to -6.1) | the same | the same; `recomputed_run1.txt` |
| `--lto full` against `--lto thin`, change in cycles, run by run. No reason was recorded when thin was chosen for stage 1b; judged on 2026-12-29, after change 1: full's further gain is under 1% and two of its three ranges hold 0, and it executes more instructions than thin on two decks (+1.6, -0.5 and +0.8%) | -0.9% (-4.1 to -0.2) | -0.7% (-2.2 to +0.5) | -0.4% (-2.7 to +1.1) | the same | `build_flags_run1.jsonl` |
| `--opt 2`, change in cycles | +1.1% (-1.5 to +3.9) | -0.5% (-1.4 to +1.2) | +0.8% (+0.2 to +1.5) | the same | the same |
| `BLOOD_CPU=native`, change in cycles | +1.5% (-0.3 to +1.9) | -1.1% (-3.9 to +1.7) | -0.8% (-1.1 to +0.1) | the same | the same |
| PGO with thin LTO against thin LTO alone, change in cycles | -2.6% (-5.8 to -1.9) | -4.3% (-5.1 to -1.9) | -1.1% (-3.5 to -0.3) | the same | the same |
| Experiment, library and hand as `u8` ids, two readers by id and `castable`'s lists of costs removed (`ids_experiment.diff`, its hunk on `castable`), so not ids alone: median CPU | 1.34 to 0.80 s | 1.17 to 0.66 s | 1.50 to 0.97 s | 5, 48 to 55 | `ids_experiment_run1.jsonl`, `ids_experiment.diff` |
| The same, change in CPU | -40.3% (-41.8 to -39.7) | -43.3% (-48.3 to -41.7) | -35.3% (-37.1 to -34.0) | the same | the same |
| The same, change in instructions | -31.0% | -33.5% | -29.6% | the same | the same |
| Stage 1's cycles, the most over the least | 10.8% | 14.6% | 9.8% | 5, 52 to 97 | `build_flags_run1.jsonl` |
| Stage 1's instructions, the most over the least | 0.4% | 0.4% | 0.3% | the same | the same |
| Stage 1's CPU, the most over the least | 11.3% | 31.0% | 16.4% | 7, 33 to 69 | `compare_867d9008_0914dc2b_run2.json`, one core |

| What | Figure | n, load | Raw |
|---|---|---|---|
| Lookup by kind of table | `Map<str>` 6.35 ns (5.99 to 7.15), `Map<u32>` 1.40 ns (1.37 to 1.61), `Vec[id]` 0.28 ns (0.27 to 0.39) | 5, 36 | `probe_lookups.txt` |
| Threads probe, 16 jobs over one shared table, wall | 811 ms (718 to 845) at 1 thread, 65 ms (59 to 81) at 16 | 3, 36 | `probe_threads.txt` |
| An index past a list's end in a release build, with and without thin LTO | stopped: `bounds_check`, exit 101 | 1, not a timing | `probe_bounds_run1.txt` |

Every run in `build_flags_run1.jsonl` and `ids_experiment_run1.jsonl` gave stage 1's answer byte for byte. One of anvil-chorus's 16 sampled runs holds only 34 samples, which is why its least share in payment is zero.

This section's earlier version had 41% for broodfire-hatchery's name lookup and 12% for zada-hedron-grinder's copies; recomputed, they are 40.3% and 12.8%.

## Stage 1b

Each change against the last one kept before it (a rejected change is skipped), never against Python: that is timed once, at the end. How a verdict is reached: `README.md`, One change against another.

### Stage 1b so far

One row a change, each against its predecessor only: the last change kept before it, which for the first change is stage 1. No row is against Python. Change in cycles, which decide, and in CPU time: medians of the paired ratios.

| Change | Before, now | Cycles: anvil-chorus | zada-hedron-grinder | broodfire-hatchery | CPU: anvil-chorus | zada-hedron-grinder | broodfire-hatchery | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0, the harness | `stage1`, `stage1` | none: it measures the noise | | | | | | in place |
| 1, `--lto thin` | `stage1`, `lto` | -7.6% | -7.9% | -6.7% | -7.5% | -8.0% | -6.8% | kept |
| 2, cards by number | `lto`, `ids` | -58.3% | -57.9% | -52.7% | -58.1% | -57.7% | -52.7% | kept |

### Change 0, the harness: stage 1 against itself

Raw: `compare_stages_stage1_stage1_run1.json` and `_run2.json` (`bench/compare_stages.py`). 2026-12-29, `stage1` (commit `f7ee7534`, binary `0914dc2b`) as before and as now, 100,000 games a deck in 16 chunks, one process on one core, n = 20 pairs of each kind a deck after a warm-up. Each ratio is the median of the paired ratios with its 95% interval. No speed was changed: this is the noise.

- Run 1, 08:11 to 08:15, load 3 to 5: taken with the control's pair always second.
- Run 2, 08:40 to 08:45, load 5 to 9: the change's pair and the control's in alternating order. **`README.md` quotes run 2.**

| Deck | Run | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 1.0014 (0.9968 to 1.0061) | 1.0017 (0.9939 to 1.0071) | within the noise | 1.0063 (0.9902 to 1.0171) | 0.9969 (0.9781 to 1.0129) | within the noise |
| anvil-chorus | 2 | 0.9966 (0.9843 to 1.0104) | 1.0019 (0.9936 to 1.0100) | within the noise | 0.9964 (0.9817 to 1.0150) | 1.0019 (0.9915 to 1.0150) | within the noise |
| zada-hedron-grinder | 1 | 1.0016 (0.9887 to 1.0076) | 0.9967 (0.9896 to 1.0007) | within the noise | 1.0040 (0.9865 to 1.0077) | 0.9937 (0.9865 to 1.0045) | within the noise |
| zada-hedron-grinder | 2 | 1.0045 (0.9743 to 1.0114) | 1.0102 (0.9926 to 1.0224) | within the noise | 1.0010 (0.9510 to 1.0207) | 1.0118 (0.9891 to 1.0228) | within the noise |
| broodfire-hatchery | 1 | 0.9909 (0.9865 to 0.9986) | 0.9992 (0.9907 to 1.0090) | within the noise | 0.9871 (0.9759 to 1.0023) | 1.0011 (0.9869 to 1.0135) | within the noise |
| broodfire-hatchery | 2 | 0.9951 (0.9797 to 1.0090) | 0.9931 (0.9715 to 1.0155) | within the noise | 0.9958 (0.9795 to 1.0070) | 0.9902 (0.9675 to 1.0101) | within the noise |

The other figures, before and now: medians of the 20 samples of each side; both sides are `stage1`.

| Deck | Run | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Instructions, billion |
|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 4.42 and 4.43 | 1.02 and 1.02 s | 1.03 and 1.03 s | 1.0067 (0.9876 to 1.0158) | 0.9965 (0.9775 to 1.0159) | 17.8 and 17.8 MiB | 21.15 and 21.15 |
| anvil-chorus | 2 | 4.56 and 4.55 | 1.08 and 1.07 s | 1.10 and 1.09 s | 0.9964 (0.9821 to 1.0209) | 1.0026 (0.9876 to 1.0185) | 19.4 and 18.9 MiB | 21.17 and 21.17 |
| zada-hedron-grinder | 1 | 3.88 and 3.88 | 0.91 and 0.90 s | 0.92 and 0.91 s | 1.0031 (0.9824 to 1.0103) | 0.9930 (0.9843 to 1.0067) | 17.8 and 17.7 MiB | 18.60 and 18.60 |
| zada-hedron-grinder | 2 | 4.05 and 4.01 | 0.96 and 0.95 s | 0.99 and 0.98 s | 1.0015 (0.9478 to 1.0284) | 1.0117 (0.9877 to 1.0295) | 19.3 and 18.7 MiB | 18.62 and 18.62 |
| broodfire-hatchery | 1 | 4.99 and 4.96 | 1.16 and 1.16 s | 1.19 and 1.18 s | 0.9844 (0.9712 to 1.0023) | 1.0003 (0.9855 to 1.0138) | 40.0 and 40.4 MiB | 21.91 and 21.90 |
| broodfire-hatchery | 2 | 5.16 and 5.20 | 1.25 and 1.27 s | 1.29 and 1.31 s | 0.9919 (0.9772 to 1.0127) | 0.9879 (0.9495 to 1.0200) | 47.1 and 46.3 MiB | 21.93 and 21.93 |

- Allocations a game were not measured in these runs: they come from an instrumented build. Stage 1's, which a change is set against, are 221.6, 219.3 and 225.5 a game (40.7, 41.9 and 42.3 kB), n = 1, under Between stages (`heap_counts.txt`).
- broodfire-hatchery's interval for the change left out 1 in run 1 (0.9865 to 0.9986) and holds it in run 2 (0.9797 to 1.0090). One run in the new order does not say whether the order or chance was behind the first. The control's interval overlapped it, so the verdict held; against 1 alone it would have passed for a gain.
- Run 2's intervals are wider: 1.6 to 4.4% for cycles and 2.4 to 7.0% for CPU time, where run 1's are 0.9 to 1.9% and 1.8 to 3.5%.
- What 20 pairs can see, by two reviewers' simulations (pairs drawn from each deck's pooled ratios, taken as independent, those of run 1 drawn from the ratios made symmetric (each log-ratio and its negative): estimates, not measurements): on run 1's ratios (load 3 to 5) a true gain in cycles at 20 pairs is called a gain about 58, 27 and 13% of the time at 1% (anvil-chorus, zada-hedron-grinder, broodfire-hatchery), 96, 87 and 63% at 2% and about 100% at 3% (drawn without making them symmetric, another reviewer's estimate for broodfire-hatchery at 2% is about 82%, not 63%); on run 2's (load 5 to 9) 43, 28 and 17% at 2%, 90, 53 and 48% at 3%, 99, 80 and 80% at 4% and 100, 95 and 96% at 5%.
- So at loads like run 2's an effect under about 4 to 5% needs more pairs (`--pairs`) or a quieter machine, and "within the noise" on a small change is not evidence of no gain.
- Instructions: every ratio's median is within 0.03% of 1.
- These CPU times are lower than those of the benchmark against Python (1.40, 1.18 and 1.49 s, run 2), which met a one-core load of 33 to 69: figures of different runs are not compared.

### Correctness runs of the harness

The binary `0914dc2b`, n = 1 each, 2026-12-29. Inside: pytest's wall time.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, 100,000 games a deck, 08:15 to 08:16; `stage1` is the only listed binary, so it is held against itself | 3 passed; every answer the same bytes | 15.30 s | 3 before, 3 after | `same_records_0914dc2b_run1.txt` |
| Full parity 4, 08:17 to 08:22, with the binary chosen by label | 12 passed | 295.39 s | 4 before, 20 after | `parity_867d9008_0914dc2b_run4.txt` |
| Quick 6, 08:16, with the checks added in change 0 | 207 passed | 27.71 s | 3 before, 4 after | raw output not kept |
| Quick, under `coverage`, 08:17 (an unused import of `compare_stages.py` was removed after it) | 207 passed; 838 statements, 0 missed: `adapter/run.py` 140, `adapter/wire.py` 183, `bench/compare.py` 229, `bench/compare_stages.py` 111, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each | 43.61 s | 4 before, 5 after | raw output not kept |
| Same records 2, 100,000 games a deck, 08:45, after the review's fixes: the binary checked at each start | 3 passed; every answer the same bytes | 15.46 s | 8 before, 7 after | `same_records_0914dc2b_run2.txt` |
| Full parity 5, from 08:45, the same | 12 passed | 283.39 s by pytest's clock; the file's times lie 35 min 40 s apart, since the machine slept during it (its power log) | 7 before, 20 after | `parity_867d9008_0914dc2b_run5.txt` |
| Quick 7, 09:22, the same | 211 passed | 39.96 s | 18 before, 17 after | raw output not kept |
| Quick, under `coverage`, 09:22 to 09:23, the same | 211 passed; 853 statements, 0 missed: `adapter/run.py` 148, `adapter/wire.py` 183, `bench/compare.py` 229, `bench/compare_stages.py` 118, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each | 62.80 s | 17 before, 15 after | raw output not kept |
| Quick 8, 09:36 to 09:37, after the second review's fixes: a binary hashed again once its file has changed, the benchmark's timed part given a checked path | 215 passed | 72.95 s | 28 before, 31 after | raw output not kept |
| Quick, under `coverage`, 09:37 to 09:39, the same | 215 passed; 858 statements, 0 missed: `adapter/run.py` 154, `adapter/wire.py` 183, `bench/compare.py` 228, `bench/compare_stages.py` 118, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 13 data files of the runs' processes could not be read, which can only hide lines | 128.31 s | 31 before, 44 after | raw output not kept |
| Full parity 6 and same records 3 in one run, 100,000 games a deck, 09:40 to 09:45, through the adapter's changed path (`played`) | 15 passed, the evidence for all three decks: the file holds only the last three lines of the output (broodfire-hatchery's same-records line, the progress line and the summary), not the other two decks' same-records lines | 265.19 s | 49 before, 6 after | `parity_867d9008_0914dc2b_run6.txt` |
| Quick 9, 10:03 to 10:04, after the third review's sweep of the tests | 216 passed | 69.09 s | 21 before, 35 after | raw output not kept |
| Quick, under `coverage`, 10:04 to 10:05, the same | 216 passed; the same 858 statements, 0 missed, 100% each file; 15 data files unread, as before | 91.18 s | 35 before, 29 after | raw output not kept |
| Quick 10, 10:11 to 10:12, after the fourth review's fixes to the tests | 218 passed | 56.21 s | 8 before, 16 after | raw output not kept |
| Quick, under `coverage`, 10:12 to 10:14, the same | 218 passed; the same 858 statements, 0 missed, 100% each file; 11 data files unread, as before | 99.88 s | 16 before, 34 after | raw output not kept |

### Change 1, flags only: `--lto thin`

**Kept**: a gain in cycles on all three decks, a loss on none. The changes after it are built with `--lto thin`. Each is built on the last one kept and compared with it; a rejected change is skipped.

Stage 1's source, unchanged (commit `f7ee7534`): `stage1` (binary `0914dc2b`, no flags) before, `lto` (binary `24d00a1d`, `--lto thin`) now. Raw: `compare_stages_stage1_lto_run1.json`. 2026-12-29, 10:25 to 10:39, 100,000 games a deck in 16 chunks, one process on one core, n = 30 pairs of each kind a deck after a warm-up (30 and not 20: under this machine's load 20 can miss an effect under 5%). Load: 20 at the start, after a wait of 2 min for it to fall from 35; it rose again during the run. Each ratio is the median of the paired ratios with its 95% interval.

| Deck | Run | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 0.9235 (0.9138 to 0.9328) | 0.9972 (0.9862 to 1.0013) | gain | 0.9253 (0.9195 to 0.9324) | 1.0012 (0.9943 to 1.0131) | gain | 12 to 55, median 15 |
| zada-hedron-grinder | 1 | 0.9208 (0.9137 to 0.9299) | 0.9930 (0.9837 to 1.0008) | gain | 0.9197 (0.9136 to 0.9321) | 0.9934 (0.9852 to 1.0029) | gain | 16 to 57, median 31 |
| broodfire-hatchery | 1 | 0.9325 (0.9234 to 0.9379) | 1.0040 (0.9928 to 1.0066) | gain | 0.9325 (0.9259 to 0.9348) | 0.9968 (0.9890 to 1.0036) | gain | 11 to 63, median 44 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Run | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 4.85 and 4.41 | 1.14 and 1.04 s | 1.19 and 1.08 s | 0.9265 (0.9076 to 0.9445) | 1.0006 (0.9894 to 1.0193) | 19.8 and 20.4 MiB | 1.0040 (0.9977 to 1.0374) | 21.17 and 19.36 | 0.9145 (0.9144 to 0.9146) |
| zada-hedron-grinder | 1 | 4.07 and 3.69 | 0.97 and 0.88 s | 0.99 and 0.90 s | 0.9208 (0.9114 to 0.9331) | 0.9886 (0.9719 to 0.9988) | 19.3 and 19.4 MiB | 1.0164 (0.9891 to 1.0451) | 18.60 and 17.10 | 0.9194 (0.9194 to 0.9196) |
| broodfire-hatchery | 1 | 6.09 and 5.70 | 1.45 and 1.36 s | 2.70 and 2.74 s | 0.9288 (0.8813 to 0.9956) | 1.0056 (0.9053 to 1.0644) | 54.2 and 52.3 MiB | 0.9968 (0.9800 to 1.0010) | 21.94 and 20.12 | 0.9169 (0.9167 to 0.9171) |

- Cycles and CPU time agree on every deck. Every answer has stage 1's bytes.
- The earlier trial of thin LTO alone (`build_flags_run1.jsonl`, n = 5) had cycles at -6.5% (-8.4 to -6.4), -7.6% (-9.8 to -7.5) and -6.9% (-7.2 to -5.2), in the decks' order above: median and range. This run's medians, -7.6, -7.9 and -6.7%, lie in those ranges, so the two agree. The trial's binary has another sha1 (`b8e26af0`) because its file was named `thin`: the same build under that name gives it again (The builds, below).
- broodfire-hatchery's wall time is no guide here: its load was the highest, its wall medians are about twice its CPU time and go the other way from the paired ratio, whose interval is 11% wide.
- Peak memory: no difference that this run can tell; each deck's interval holds 1.
- Allocations: thin LTO removes none. The counts below are the same with and without it, chunk by chunk.

Allocations a game, from an instrumented build and not from the two binaries timed (to run the kept script again, give it the folder as an absolute path and first save the file's `counters.diff` part into that folder): stage 1's source with `std.perf`'s `heap_allocs`, `heap_bytes` and `buffer_copies` printed in place of the loop time, built with each set of flags. The counters are the calling thread's, and the engine has one; they are read around each chunk's loop, so reading the request, checking the declaration and writing the answer are not in them. The benchmark's request, 100,000 games a deck, n = 1 (counts), 10:46, load 46 before, 43 after. Both builds gave stage 1's answer byte for byte. Raw, with the script and the edit: `allocations_stage1_lto_run1.txt`. Stage 1's counts are those of `heap_counts.txt` again.

| Deck | Allocations, no flags and `--lto thin` | Bytes, no flags and `--lto thin` | Buffer copies, no flags and `--lto thin` |
|---|---|---|---|
| anvil-chorus | 221.6 and 221.6 | 40,697 and 40,697 | 29.0 and 29.0 |
| zada-hedron-grinder | 219.3 and 219.3 | 41,892 and 41,892 | 28.9 and 28.9 |
| broodfire-hatchery | 225.5 and 225.5 | 42,290 and 42,290 | 30.1 and 30.1 |

The builds, all of `f7ee7534`, each from a source folder of its own, 10:45 to 10:46, load 45 before, 46 after. Raw, with the script: `builds_f7ee7534_run1.txt`.

| Flags | Output name | Build cache | sha1 | Size |
|---|---|---|---|---|
| `--lto thin` | `mana-engine` | usual, twice | `24d00a1d` both times, the listed `lto` | 648,296 bytes |
| `--lto thin` | `mana-engine` | empty at the start | `24d00a1d` | 648,296 bytes |
| none | `mana-engine` | usual | `0914dc2b`, the listed `stage1` | 650,392 bytes |
| none | `mana-engine` | empty at the start | `0914dc2b` | 650,392 bytes |
| `--lto thin` | `thin` | usual | `b8e26af0`, the earlier trial's | 648,289 bytes |

Earlier builds, 10:16 to 10:18, gave the same three sha1s (raw output not kept).

### Correctness runs of change 1

n = 1 each, 2026-12-29. Each row names its command (pytest's arguments, files under `tests/`) and its games. Inside: pytest's wall time.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `-k lto test_same_records.py`, 100,000 games a deck, 10:18 to 10:19 | 3 passed; every answer the same bytes | 31.85 s | 56 before, 54 after | `same_records_24d00a1d_run1.txt` |
| Refusal cases, shadow run, seeded, wire and the table of the binaries, `-k lto` on `test_refusals.py`, `test_shadow.py`, `test_seeded.py`, `test_wire.py` and `test_stages.py`, the tests' own few games, 10:19 | 47 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 2.28 s | 54 before, 53 after | `refusals_shadow_seeded_wire_24d00a1d_run1.txt` |
| Full parity 1, `-k lto test_parity.py`, 100,000 games a deck, 10:19 to 10:23 | 4 passed, every test of the file that runs a binary. The file itself shows neither the label nor the games: its name, with the binary's sha1, and its 261 s are what tie it to `lto` at full size | 260.91 s | 53 before, 34 after | `parity_867d9008_24d00a1d_run1.txt` |
| Quick, every test file, `stage1` and `lto` both played (no `-k`), parity and same records at 320 games a deck, 10:16 to 10:18 | 272 passed | 77.94 s | 59 before, 55 after | raw output not kept |
| Quick, under `coverage`, 10:40 to 10:42, the same | 272 passed; 858 statements, 0 missed: `adapter/run.py` 154, `adapter/wire.py` 183, `bench/compare.py` 228, `bench/compare_stages.py` 118, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 13 data files unread, as before | 102.38 s | 42 before, 37 after | raw output not kept |

### Change 2, cards by number: `ids`

**Kept**: a gain in cycles on all three decks, a loss on none. Change 3 is built on `ids` and compared with it.

`engine-1b/`: stage 1's source with a card held as a one-byte id wherever a game holds one, every table a game reads read by id, and the two cost memos by id (`README.md`, Labelled binaries). `lto` (binary `24d00a1d`) before, `ids` (binary `05f511b1`, `--lto thin`) now. Raw: `compare_stages_lto_ids_run1.json`, in which `ids` has no commit yet ("PENDING"): the sha1 ties it to its source. 2026-12-29, 11:17 to 11:24, 100,000 games a deck in 16 chunks, one process on one core, n = 20 pairs of each kind a deck after a warm-up. Load: 16 at the start, after a wait of 4 min for it to fall from 43; it rose again during the run. Each ratio is the median of the paired ratios with its 95% interval.

| Deck | Run | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 0.4171 (0.4062 to 0.4232) | 1.0087 (0.9934 to 1.0242) | gain | 0.4186 (0.4086 to 0.4237) | 1.0086 (0.9937 to 1.0231) | gain | 15 to 21, median 17 |
| zada-hedron-grinder | 1 | 0.4209 (0.4127 to 0.4248) | 0.9999 (0.9773 to 1.0105) | gain | 0.4230 (0.4161 to 0.4285) | 0.9942 (0.9838 to 1.0162) | gain | 18 to 32, median 27 |
| broodfire-hatchery | 1 | 0.4734 (0.4677 to 0.4804) | 0.9973 (0.9896 to 1.0045) | gain | 0.4726 (0.4705 to 0.4814) | 0.9906 (0.9758 to 1.0064) | gain | 24 to 75, median 29 |

The other figures, before and now: medians of the 20 samples of each side.

| Deck | Run | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1 | 4.60 and 1.88 | 1.09 and 0.45 s | 1.12 and 0.46 s | 0.4262 (0.4095 to 0.4302) | 1.0029 (0.9909 to 1.0232) | 19.6 and 20.1 MiB | 1.0072 (0.9786 to 1.0474) | 19.36 and 9.16 | 0.4732 (0.4730 to 0.4732) |
| zada-hedron-grinder | 1 | 4.28 and 1.78 | 1.04 and 0.44 s | 1.37 and 0.51 s | 0.3851 (0.3681 to 0.3986) | 1.0298 (0.9486 to 1.1077) | 20.6 and 19.9 MiB | 0.9965 (0.9487 to 1.0166) | 17.12 and 8.77 | 0.5126 (0.5125 to 0.5127) |
| broodfire-hatchery | 1 | 5.37 and 2.53 | 1.32 and 0.63 s | 1.63 and 0.77 s | 0.4684 (0.4449 to 0.5004) | 0.9995 (0.9740 to 1.0641) | 53.3 and 52.7 MiB | 0.9987 (0.9700 to 1.0003) | 20.11 and 10.50 | 0.5220 (0.5218 to 0.5221) |

- Cycles and CPU time agree on every deck. Every answer has stage 1's bytes.
- **What the gain is of**: ids and three small simplifications made with them, together. No run tells them apart.
  - The lookup, by name at each payment, of what restricted mana may pay for that spell is gone. It was a memo by name whose every entry was empty, and stage 1 stopped the program on one that was not: no deck of the port restricts mana. `ManaEngine.pay` asserts instead that the engine holds no restricted mana.
  - The copy of a mana card's cost at each cast is gone; the cost is read where the memo holds it. Nothing changes a cost once it is read. It had been copied because the memo was borrowed by a call that also changed it, and the call no longer does. It arguably belongs to change 4.
  - The refusal, inside a game, of a land with no entry is gone. Every land of the decklist is checked for one before the first game, and no other land comes into a game.
- Payment's lists, the copies of zones at each point and the records are as in stage 1: changes 3 to 5. `castable` still builds a list of the hand's costs, without the place in the hand that stage 1 kept beside each.
- Peak memory: no difference that this run can tell; each deck's interval holds 1. The peak is the answer's text and the records, which hold no cards.
- Cycles fell by more than instructions (52.7 to 58.3% against 47.8 to 52.7%).
- **Against the plan's estimate**, 50 to 65% of stage 1's CPU for this change. In that unit, from the medians of two runs (`stage1` to `lto`, `lto` to `ids`; not measured in one run): 53.8, 53.1 and 49.2% of stage 1's CPU, at the low end, broodfire-hatchery just under it. What is left after both changes is 0.39, 0.39 and 0.44 of stage 1's CPU.
- **Against the trial** (`ids_experiment_run1.jsonl`, n = 5). Its library and hand held ids, a card's cost and the hand's lands were read by id and every other table by name, and it also removed `castable`'s list of costs, which is change 4's and still here. With thin LTO, CPU against stage 1: -44.1, -46.2 and -38.7%, where the two changes together now give -61.3, -61.1 and -55.9%. The two differ in more than one thing (the restricted mana's lookups, the copies of costs and how a zone is held as well), so the comparison does not say which of them the difference is. (Without LTO the trial had -40.3, -43.3 and -35.3%.)

Allocations a game, from an instrumented build and not from the two binaries timed: the source of `ids` with the edit of `allocations_stage1_lto_run1.txt`, `--lto thin`. The benchmark's request, 100,000 games a deck, n = 1 (counts), 11:12, load 38 before, 39 after. It gave stage 1's answer byte for byte. Raw, with the script: `allocations_ids_05f511b1_run1.txt`; before: `allocations_stage1_lto_run1.txt`.

| Deck | Allocations, before and now | Bytes, before and now | Buffer copies, before and now |
|---|---|---|---|
| anvil-chorus | 221.6 and 179.2 (-19%) | 40,697 and 27,539 (-32%) | 29.0 and 29.0 |
| zada-hedron-grinder | 219.3 and 182.8 (-17%) | 41,892 and 28,322 (-32%) | 28.9 and 28.9 |
| broodfire-hatchery | 225.5 and 194.5 (-14%) | 42,290 and 29,522 (-30%) | 30.1 and 30.1 |

Copies of zones are as many as before, and smaller.

**Profile of `ids`**: `ids_profile_2026-12-29/` (its `README.md` has the shares beside stage 1's and the method; the categories are defined in its `scripts/classify_ids2.py`). Not quite stage 1's method: 400,000 games a run and not 100,000; one of anvil-chorus's 16 runs holds no samples; and the shares are of a build without LTO, as stage 1's were, not of the binary timed. Lookups fell from 46.3, 43.9 and 40.3% of the samples to 9.6, 5.9 and 5.2%: names 0.0, 1.3 and 0.0%, lists of cards searched 4.7, 1.5 and 2.6%, tables read 5.1, 2.7 and 2.6%. (These replace the first split, 8.8, 5.3 and 4.7%, whose script put some samples under the wrong lookup or under none: `shares.txt`, its first line.) The largest shares are now allocation (30.4, 34.8 and 24.7%), payment (14.8, 14.4 and 25.7%) and copies (15.0, 15.5 and 12.4%); by phase, `castable` has 37.1, 36.6 and 40.4%.

**Orders.** Where stage 1 compares or sorts names, or leans on an order, and what `ids` does. Where the last column names a change, a test catches it (`README.md`, Checks shown to fail; raw, `mutations_ids_05f511b1_run2.txt`). Lines are those of `engine/`; those of `engine-1b/` in brackets where a row was added after the first review.

| Site | Stage 1 | `ids` | A change that its test catches |
|---|---|---|---|
| `game.blood:260`, `best_land` | highest rank, then the last name | rank, then the largest id | tie by hand order; tie to the first name; ids in the decklist's order |
| `game.blood:278`, `mana_creatures` | cost, then name | cost, then id | tie by hand order; ids in the decklist's order |
| `engine.blood:330`, `bottom_cards` | lands by rank, then name | rank, then id | tie by hand order; ids in the decklist's order |
| `engine.blood:352`, `by_value` | highest mana value, equal ones as in the hand | the same, stable sort | equal ones by id |
| `game.blood:210`, rocks cast | the declaration's order (`Map`) | a list of ids in that order, `rock_order` | the list sorted by id |
| `game.blood:213`, searches cast | the same | `search_order` | the list sorted by id |
| `game.blood:232`, payoffs cast | the hand's order | the same | by id |
| `game.blood:377`, `find` | a set of names in the library's order, the first of the best | a list of ids in that order, each once | by id; the last of the best |
| `engine.blood:410`, `castable` | costs read in the hand's order | the same | by id |
| `engine.blood:359`, `check_type_lines` | each name once, in the decklist's order | unchanged, on names, before any id is made | names counted before it |
| `engine.blood:434`, the land check | names sorted | unchanged, on names | none here: the code is stage 1's, whose mutation is in `README.md` |
| `game.blood:399` and `:424` (`:395`, `:421`), the copy that `find` takes | the first in the library, the nearest to the bottom | the same | the last copy: another card is drawn next |
| `game.blood:265` (`:261`), the copy that the land drop takes | the first in the hand | the same | the last copy: the hand's order changes, and with it the first unpriced cost, whose symbol a refusal names (neither engine names the card there) |
| `game.blood:332` (`:328`), the copy that `cast` takes from the hand, and `engine.blood:393` (`:397`), the copy that bottoming takes from it | the first in the hand | the same | none of their own: both go through `remove`, the function that `find` calls, and the change caught there (the last copy) is made in `remove` itself |
| `engine.blood:332` (`:335`), `by_value` on mulligan sources that are no lands | equal ones as in the hand | the same, stable sort | none of its own: the function is that of the spells above |
| `engine.blood:183` to `:205` (`:185` to `:207`), `ManaEngine.new` checks what lands, rocks and creatures make | the declaration's order | unchanged, on names, before any request is played | none here: the code is stage 1's |
| `engine.blood:488` (`:493`), `record.blood:45` and `:102`, a record's figures | the declaration's order (`Map`) | unchanged, on names | none here: the code is stage 1's |

`contains` in `find` keeps a card from being listed twice, as the set did. Without it the first of the best is the same, so no test can tell.

The builds, 11:12, load 39 before, 41 after, each from a copy of the source in a folder of its own; raw, with the script and the sha1 of each source file: `builds_ids_05f511b1_run1.txt`. `--lto thin`, output name `mana-engine`: `05f511b1`, 648,328 bytes, twice with the usual build cache and once with one empty at the start.

### Correctness runs of change 2

n = 1 each, 2026-12-29, the binary `05f511b1`. Each raw file starts with its command. In two, marked *, that first line was corrected after the run: it had quoted the command wrongly. Their output is untouched. `test_ids.py` is the name that `test_numbered_cards.py` had until the first review: with it `-k ids` picked every binary's tests of that file.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `-k ids test_same_records.py`, 100,000 games a deck, 11:06 to 11:07 | 3 passed; every answer the same bytes | 17.04 s | 36 before, 33 after | `same_records_05f511b1_run1.txt` * |
| Refusal cases, cards by number, shadow run, seeded, wire and the table of the binaries, `-k 'ids and not lto and not stage1'` on `test_refusals.py`, `test_ids.py`, `test_shadow.py`, `test_seeded.py`, `test_wire.py` and `test_stages.py`, the tests' own few games, 11:07 | 64 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 1.86 s | 33 before, 33 after | `refusals_ids_shadow_seeded_wire_05f511b1_run1.txt` * |
| The same again, 11:07, for the command line that run 1 had quoted wrongly | the same | 1.88 s | 33 before, 32 after | `refusals_ids_shadow_seeded_wire_05f511b1_run2.txt` |
| The same, `-k ids`, 11:48, after the first review: the test file renamed, three cases more | 67 passed; the same shadow run | 2.03 s | 32 before, 32 after | `refusals_ids_shadow_seeded_wire_05f511b1_run3.txt` |
| Which tests `-k LABEL` picks, `--collect-only`, 11:48 | 74 of 386 for `stage1`, for `lto` and for `ids`, the same 74 but for the label | | | `collected_by_label_run1.txt` |
| Full parity 1, `-k ids test_parity.py`, 100,000 games a deck, 11:07 to 11:12 | 4 passed, every test of the file that runs a binary | 316.85 s | 32 before, 39 after | `parity_867d9008_05f511b1_run1.txt` |
| Mutations of `engine-1b/`, each run against one named test, 11:29 to 11:30: 36 runs of 32 distinct edits (ids in the decklist's order against four tests; rocks and searches sorted by id, one edit, against two) | all caught | 54 s | 39 before, 35 after | `mutations_ids_05f511b1_run1.txt` |
| Two of these edits against parity at 320 games a deck, before they had a test of their own, by 11:06: equal spells bottomed by id; a mana card's cost taken for a spell's | 3 passed each time: not caught | 3.71 and 1.79 s | not recorded | raw output not kept |
| Mutations 2, 11:47 to 11:48, after the first review: the 36 runs again and 4 more edits (the last copy taken by `find`, and by the land drop; the card data's names counted toward the limit; a card beside the decklist refused), 40 runs of 36 distinct edits | all caught | 60 s | 35 before, 33 after | `mutations_ids_05f511b1_run2.txt` |
| Quick, every test file, `stage1`, `lto` and `ids` all played, parity and same records at 320 games a deck, 11:32 to 11:33 | 377 passed | 90.29 s | 32 before, 41 after | raw output not kept |
| Quick, under `coverage`, 11:33 to 11:36, the same | 377 passed; 858 statements, 0 missed: `adapter/run.py` 154, `adapter/wire.py` 183, `bench/compare.py` 228, `bench/compare_stages.py` 118, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 14 data files unread, as before | 141.85 s | 41 before, 59 after | raw output not kept |
| Quick 2, all three binaries, 11:50 to 11:51, after the first review (tests alone changed, so no new coverage run) | 386 passed | 73.20 s | 28 before, 25 after | raw output not kept |
| Mutations 3, 11:57 to 11:58, after the second review (the test of a card beside the decklist now also compares the binary's records with and without it): the four edits that run 2 added, and a new one, every table numbered by the card data and the library by the decklist | all caught; the new one by the engine's stop for want of a second deal, before the comparison | 7 s | 22 before, 22 after | `mutations_ids_05f511b1_run3.txt` |
| Mutations 4, 11:58, for that comparison: the table of printed costs alone numbered by the card data | caught, by the comparison | 1 s | 22 before, 22 after | `mutations_ids_05f511b1_run4.txt` |
| Quick 3, all three binaries, 11:58 to 11:59, after the second review (tests alone changed) | 386 passed | 67.13 s | 22 before, 22 after | raw output not kept |
| Rebuild from the commit, 12:04: `engine-1b/` of `67fb268b` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `05f511b16b2d8556a92670f293950b9a38ccfde4`, the one measured; the entry's commit written by the following commit | not timed | not recorded | raw output not kept |

### One-off measurements of change 2

2026-12-29, raw output not kept; no figure of a table above rests on them.

| What | Result |
|---|---|
| 1,000 reads of a row through `Table.row`, in a small program, `std.perf.heap_allocs` before and after, n = 1 | 0 allocations |
| Trial profiles of `ids` at 100,000 games, 2 runs a deck, once of a build with LTO and once without, load 41 to 46 | dropped: of the 6 runs without LTO, 2 held samples (512 of zada-hedron-grinder, 218 of broodfire-hatchery); those with LTO held 134, 373 and 792 a deck. The kept profile plays 400,000 |

## Gains so far

One row a stage and deck, against stage 0 (Python as it is) and against the stage before; a later stage adds its rows and changes none. Python's figures are those of the same pairs (run 2). Ratios are medians of the paired ratios. Memory is medians of peaks: on one core Python's one process; then Blood's Python process and its binary, read apart, and the most the two can have held at once (the median of each sample's sum). What they held at once was not measured.

| Stage | Deck | Engine alone, CPU | End to end on one core, CPU | End to end on one core, wall | Parallel, wall | Peak memory, one core | Largest worker, parallel | Against the stage before |
|---|---|---|---|---|---|---|---|---|
| 1, line for line | anvil-chorus | 14.38 to 1.40 s, ratio 10.3 | 14.38 to 1.50 s, ratio 9.6 | 28.91 to 2.93 s, ratio 8.6 | 3.20 to 0.23 s, ratio 14.6 | 89.0 MiB; Blood 89.8 and 20.0, at most 109.7 at once | 39.7 to 6.4 MiB | the same: stage 0 is the stage before |
| 1, line for line | zada-hedron-grinder | 13.89 to 1.18 s, ratio 12.1 | 13.89 to 1.27 s, ratio 11.2 | 18.99 to 1.66 s, ratio 11.9 | 2.17 to 0.20 s, ratio 11.2 | 88.6 MiB (88.594); Blood 88.6 (88.578) and 21.1, at most 109.4 at once | 39.5 to 6.4 MiB | the same: stage 0 is the stage before |
| 1, line for line | broodfire-hatchery | 16.69 to 1.49 s, ratio 11.2 | 16.71 to 1.77 s, ratio 9.4 | 26.91 to 2.95 s, ratio 10.1 | 5.21 to 0.54 s, ratio 9.9 | 198.9 MiB; Blood 200.0 and 55.3, at most 255.3 at once | 52.8 to 13.6 MiB | the same: stage 0 is the stage before |

As a whole, an export has gained nothing yet: the exporter still calls Python.
