# Results: every measured figure, by stage

The ledger of this work; stage 2's own is [`results-stage2.md`](results-stage2.md), of which this file has a summary. Every measurement has a row or a table here with its raw file, or the words "raw output not kept". A results file is never overwritten: a new run gets a new file and new rows, and the old ones stay. `README.md` and `roadmap.md` quote this file.

How to read it: medians, with the least and the most in brackets, unless a column says otherwise. CPU is user and system time. Load is the machine's one-minute load average (18 cores). Every run was made on the same shared machine, busy but for the runs quoted under Stage 2 with their loads, whose rounds were quiet in part or all: an Apple M5 Pro, macOS 27.3, Python 3.13.13. Python is `scripts/mana_engine_lib.py` at commit `867d9008`; Blood is 0.0.26, binary sha1 `0914dc2b`, unless a line says otherwise. Raw files are under `bench/results/`. Times of day are UTC.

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

Each change against the last one kept before it (a rejected change is skipped), never against Python: that was timed once, at the end (The final run of stage 1b, below). How a verdict is reached: `README.md`, One change against another.

### Stage 1b so far

One row a change, each against its predecessor only: the last change kept before it, which for the first change is stage 1. No row is against Python. Change in cycles, which decide, and in CPU time: medians of the paired ratios.

| Change | Before, now | Cycles: anvil-chorus | zada-hedron-grinder | broodfire-hatchery | CPU: anvil-chorus | zada-hedron-grinder | broodfire-hatchery | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0, the harness | `stage1`, `stage1` | none: it measures the noise | | | | | | in place |
| 1, `--lto thin` | `stage1`, `lto` | -7.6% | -7.9% | -6.7% | -7.5% | -8.0% | -6.8% | kept |
| 2, cards by number | `lto`, `ids` | -58.3% | -57.9% | -52.7% | -58.1% | -57.7% | -52.7% | kept |
| 3, lists kept from game to game (run 2) | `ids`, `buffers` | -12.5% | -11.1% | -8.7% | -10.5% | -11.2% | -8.7% | kept |
| 4, payment without building lists (run 4) | `buffers`, `payment` | -35.8% | -37.8% | -37.9% | -35.3% | -37.9% | -37.3% | kept |
| 5, records in arrays | `payment`, `records` | -7.9% | -10.5% | -9.4% | -5.4% | -11.0% | -9.1% | kept |
| 6, threads (run 2), on one thread | `records`, `threads` | -0.4% | -2.2% | -1.4% | -0.1% | -3.0% | -1.2% | within the noise on each; kept by the rule below |

Change 6 is not judged by cycles but on the whole request, one process on 16 threads against 16 processes: 63, 64 and 67% less wall time (2.7, 2.8 and 3.0 times as fast). Memory: by resident size an estimated 22 and 24% less (the median pair; the weak ends of the intervals are 15 and 18%) than the 16 held at once on anvil-chorus and zada-hedron-grinder, under a condition that is observed and not guaranteed; everything else not decided; no loss shown. It holds 5.5 to 7.5 times as much as the largest of the 16, at 400,000 games 9.7 to 11.3 times (Change 6, threads).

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

### Change 3, lists kept from turn to turn and game to game: `buffers`

**Kept**: a gain in cycles on all three decks in both runs, a loss on none. Change 4 is built on `buffers` and compared with it.

`engine-1b/`: the source of `ids` with the lists that a game, a turn or a step made anew taken from storage that a run owns and its games share (`scratch.blood`; `README.md`, Labelled binaries). In the mode "chunk", which the benchmark times, a chunk is one run; in "per_game" each game is one, so its storage is new. `ids` (binary `05f511b1`) before, `buffers` (binary `6ce3437c`) now, both `--lto thin`. Raw: `compare_stages_ids_buffers_run1.json` and `_run2.json`, in which `buffers` has no commit yet ("PENDING"): the sha1 ties it to its source. 2026-12-29, 100,000 games a deck in 16 chunks, one process on one core, n = 30 pairs of each kind a deck and run, after a warm-up. Each ratio is the median of the paired ratios with its 95% interval.

The figures are run 2's, 12:41 to 12:47. The first run was to start at a load under 25 and did not (below), so the limit was raised to 35 before the second, which started at 34.9.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.8754 (0.8538 to 0.9047) | 0.9757 (0.9597 to 0.9965) | gain | 0.8949 (0.8748 to 0.9150) | 1.0099 (0.9907 to 1.0276) | gain | 31 to 35, median 34 |
| zada-hedron-grinder | 0.8891 (0.8646 to 0.8989) | 1.0217 (1.0001 to 1.0266) | gain | 0.8876 (0.8626 to 0.8986) | 1.0188 (0.9990 to 1.0267) | gain | 19 to 34, median 24 |
| broodfire-hatchery | 0.9125 (0.9019 to 0.9217) | 0.9974 (0.9908 to 1.0129) | gain | 0.9132 (0.9027 to 0.9217) | 0.9991 (0.9895 to 1.0108) | gain | 16 to 40, median 33 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.94 and 1.69 | 0.48 and 0.43 s | 0.57 and 0.50 s | 0.8781 (0.8340 to 0.9127) | 0.9437 (0.9155 to 1.0084) | 20.8 and 21.0 MiB | 1.0059 (0.9989 to 1.0183) | 9.17 and 7.65 | 0.8351 (0.8348 to 0.8353) |
| zada-hedron-grinder | 1.66 and 1.47 | 0.40 and 0.35 s | 0.42 and 0.37 s | 0.8906 (0.8708 to 0.9143) | 1.0246 (1.0114 to 1.0749) | 19.4 and 19.4 MiB | 1.0119 (0.9799 to 1.0660) | 8.78 and 7.37 | 0.8393 (0.8390 to 0.8396) |
| broodfire-hatchery | 2.71 and 2.50 | 0.64 and 0.59 s | 0.75 and 0.77 s | 0.9020 (0.8736 to 0.9724) | 0.9499 (0.8349 to 1.0348) | 51.5 and 50.3 MiB | 0.9802 (0.9522 to 1.0347) | 10.50 and 9.07 | 0.8639 (0.8635 to 0.8642) |

**Run 1, apart: it broke the rule on load.** 12:35 to 12:41: after 5 min of waiting for a load under 25 it started all the same, at 62. Its verdicts are the same.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.8804 (0.8695 to 0.8930) | 1.0054 (0.9917 to 1.0175) | gain | 0.8796 (0.8643 to 0.8931) | 1.0099 (0.9965 to 1.0292) | gain | 41 to 63, median 48 |
| zada-hedron-grinder | 0.8626 (0.8505 to 0.8699) | 0.9913 (0.9812 to 1.0136) | gain | 0.8678 (0.8466 to 0.8794) | 1.0122 (0.9916 to 1.0274) | gain | 37 to 48, median 43 |
| broodfire-hatchery | 0.9157 (0.9057 to 0.9206) | 1.0021 (0.9904 to 1.0078) | gain | 0.9113 (0.9077 to 0.9217) | 0.9859 (0.9696 to 0.9999) | gain | 37 to 56, median 44 |

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.96 and 1.74 | 0.50 and 0.44 s | 0.66 and 0.56 s | 0.8461 (0.7953 to 0.9119) | 1.0040 (0.9340 to 1.0788) | 20.7 and 21.1 MiB | 1.0043 (0.9985 to 1.0215) | 9.17 and 7.65 | 0.8351 (0.8349 to 0.8353) |
| zada-hedron-grinder | 1.73 and 1.49 | 0.46 and 0.40 s | 0.58 and 0.46 s | 0.8338 (0.7804 to 0.8776) | 1.0139 (0.9715 to 1.0670) | 20.6 and 19.9 MiB | 0.9989 (0.9704 to 1.0032) | 8.77 and 7.36 | 0.8392 (0.8392 to 0.8394) |
| broodfire-hatchery | 2.57 and 2.37 | 0.65 and 0.60 s | 0.98 and 0.86 s | 0.9980 (0.8540 to 1.0235) | 0.8755 (0.8419 to 0.9937) | 52.8 and 54.3 MiB | 1.0016 (0.9986 to 1.0213) | 10.50 and 9.06 | 0.8636 (0.8634 to 0.8639) |

- Cycles and CPU time agree on every deck. Every answer has stage 1's bytes.
- Three controls of cycles and CPU time leave out 1, though both sides are one binary: cycles of anvil-chorus (0.9757) and of zada-hedron-grinder (1.0217) in run 2, and CPU time of broodfire-hatchery (0.9859) in run 1. So do two of wall time, broodfire-hatchery's in run 1 (0.8755) and zada-hedron-grinder's in run 2 (1.0246), and one of instructions, anvil-chorus's in run 2 (0.9997 (0.9996 to 0.99997)). So the noise in cycles reaches about 2%; the smallest gain, broodfire-hatchery's, is 8.7%.
- Wall time shows nothing on broodfire-hatchery in either run. Run 2: medians of 0.75 and 0.77 s, and a change, 0.9020 (0.8736 to 0.9724), inside the control's interval, 0.8349 to 1.0348. Run 1: the change's interval holds 1 and lies across the control's.
- Peak memory: no difference that these runs can tell. The storage of a run is some short lists; the peak is the answer's text and the records.
- **Against the plan's estimate**, 5 to 15% for this change: 8.7 to 12.5% off the cycles of the change before. In stage 1's CPU, the unit of change 2's estimate, about 4 to 5%, from the medians of three changes' runs (this one's run 2) and not measured in one.
- **What the gain is of**: the lists reused, and one small simplification, not measured apart. `of_type` counts the lands of a type where Python lists them: nothing in this port reads more of that list than its length. The figures include it.
- No new time profile of `buffers` was taken: the plan has one after change 4.

Allocations a game, from an instrumented build and not from the two binaries timed: the same method, request and counters as change 2's, n = 1 (counts), 12:25, load 36. It gave stage 1's answer byte for byte. Raw, with the script: `allocations_buffers_6ce3437c_run1.txt`; before: `allocations_ids_05f511b1_run1.txt`.

| Deck | Allocations, before and now | Bytes, before and now | Buffer copies, before and now |
|---|---|---|---|
| anvil-chorus | 179.2 and 106.8 (-40%) | 27,539 and 17,177 (-38%) | 29.0 and 0.0 |
| zada-hedron-grinder | 182.8 and 113.9 (-38%) | 28,322 and 18,204 (-36%) | 28.9 and 0.0 |
| broodfire-hatchery | 194.5 and 124.1 (-36%) | 29,522 and 19,242 (-35%) | 30.1 and 1.2 |

What is left is payment's (change 4) and the records' (change 5). The 1.2 copies of broodfire-hatchery are the hybrid symbols of the costs that `castable` lists.

**Where a game allocates**, a game: count and bytes, over 100,000 games a deck, from `blood profile --alloc`, whose counts are those of an unoptimised build (below the table), n = 1 (counts), 12:25 to 12:26, load 35 at the start. The counts are the whole process's, so sites that a chunk or the process passes once are left out here. Raw, with the script: `allocation_sites_ids_buffers_run1.txt`. Lines are those of `ids`.

| Site in `ids` | anvil-chorus | zada-hedron-grinder | broodfire-hatchery | With `buffers` |
|---|---|---|---|---|
| `game.blood:319`, the list of a turn's points | 10.0, 7,761 B | 10.0, 7,761 B | 10.0, 7,761 B | gone |
| `game.blood:162`, the battlefield's mana (`pool`), as it grows | 18.6, 992 B | 16.9, 815 B | 18.7, 993 B | gone |
| `game.blood:319`, the hand in each point | 10.9, 347 B | 12.0, 384 B | 11.0, 353 B | gone |
| `game.blood:229`, the hand walked for payoffs | 10.0, 320 B | 10.0, 320 B | 10.0, 320 B | gone |
| `game.blood:243`, the lands in the hand (`best_land`) | 7.3, 234 B | 6.2, 199 B | 6.6, 211 B | gone |
| `game.blood:127`, a land's mana (`put_land`) | 7.0, 224 B | 5.7, 183 B | 6.7, 215 B | gone |
| `deals.blood:36`, the library | 1.1, 156 B | 1.3, 172 B | 1.2, 163 B | gone |
| `game.blood:80`, the hand | 1.1, 37 B | 1.3, 41 B | 1.2, 38 B | gone |
| `game.blood:122`, the lands out | 1.0, 33 B | 1.0, 33 B | 1.0, 33 B | gone |
| `game.blood:124`, the set of tapped lands, five allocations each | 2.1, about 130 B | 2.2, about 135 B | 1.1, about 65 B | gone |
| `game.blood:408`, the mana out (`mana_out`) | 1.2, 63 B | none | 0.5, 24 B | gone |
| `game.blood:373`, the lands a search can take (`find`) | 0.7, 21 B | none | 0.3, 11 B | gone |
| `engine.blood:277`, the lands of a type (`of_type`) | 0.6, 21 B | 1.2, 38 B | 0.7, 21 B | not made: counted |
| `game.blood:302` and `:305`, the rocks out, and the pool a rock adds to | 0.6, 23 B | 0.3, 12 B | 0.6, 22 B | gone |
| `game.blood:268` and `:292`, the mana creatures in the hand, and those out | none | none | 0.8, 43 B | gone |
| `game.blood:233`, the payoffs cast | none | 0.6, 19 B | none | gone |
| `engine.blood:316` to `:355`, what a mulligan bottoms (with a little of what a search adds) | 0.1, 4 B | 0.2, 10 B | 0.1, 9 B | gone |
| `engine.blood:415`, the costs that `castable` lists | 17.3, 9,895 B | 18.4, 11,006 B | 19.0, 10,402 B | left: change 4 |
| `pay.blood`, seven lists and copies | 100.6, 7,468 B | 108.0, 7,407 B | 117.2, 8,254 B | left: change 4 |
| the records, as they grow | 0.04, 419 B | 0.04, 419 B | 0.1, 1,259 B | left: change 5 |

What this table leaves with `buffers` is more than the counters gave above: 117.9, 126.4 and 136.3 allocations a game, with the few of a chunk or the process 118.1, 126.7 and 136.5, against 106.8, 113.9 and 124.1. The difference is one site, `pay.blood:57`, the copy of the pool at the start of `pay_symbols`: 11.3, 12.7 and 12.5 a game, each a buffer copy, which only the unoptimised build makes. Counted with the same counters, three builds of `buffers`: `--dev` 118.1, 126.7 and 136.5 allocations and 11.3, 12.7 and 13.7 copies, the profile's figures; `--release`, and no flag, which is the same binary, 106.8, 113.9 and 124.1 and 0.0, 0.0 and 1.2. `--lto thin` changes no count, in `ids` or in `buffers`. n = 1 (counts), 12:59 to 13:01, load 44 at the start. Raw, with the scripts: `allocations_buffers_dev_run1.txt`, `allocations_ids_buffers_no_lto_run1.txt`.

**What could be carried over.** Every place where a list used again, or a value beside it, could take something from one game, turn or step to the next. Python makes each of these lists anew, but the ones cleared at a turn's start. "Emptied" is `clear()`, which keeps the buffer. Lines are those of `engine-1b/` at `5406b85f`. The last column: the change, and the test that catches it (raw, `mutations_buffers_6ce3437c_run1.txt` and `_run2.txt`); tests with no file named are those of `test_storage_between_games.py`. Where run 1's change stopped the program, or left it without a deal, before any record was compared, run 2 has one that plays to the end and fails on the records: rows marked *. Run 3 has one-line changes alone, with every check of the engine as it is.

| Site | `buffers` | A change that its test catches |
|---|---|---|
| `game.blood:82`, the library | emptied for each deal; `Dealer.deal` asserts that it is, then fills it | not emptied, without the assert: a search finds a land of the game before; same records |
| * `game.blood:83`, the hand | emptied for each deal, a mulligan's too | not emptied: the lands, rocks and hand. One card of the seven before left: the mulliganed seven. The hand of the game before added once the opening hand is counted: the decks' own games, each of the three |
| `game.blood:84`, the lands out | emptied for each game | not emptied: the lands, rocks and hand; the decks' own games, each of the three |
| `game.blood:87`, the rocks out | the same | the same: the lands, rocks and hand |
| `game.blood:90`, the creatures out | the same | the same: the mana creatures |
| `game.blood:94`, the payoffs cast | the same | the same: the payoffs and the commander |
| `game.blood:93`, whether the commander is out | false for each game | kept from the game before: the payoffs and the commander |
| `game.blood:217`, the tapped lands | emptied at each turn, as in Python | not emptied: parity |
| `game.blood:85`, the same at a new game | emptied | none can tell: the first turn empties them before they are read |
| `game.blood:86`, `:88`, `:89`, `:91`, `:92`: lands that cannot attack yet, tapped rocks, faces, other cards out, cost reductions | emptied | none can tell: no card of these decks puts anything there |
| `game.blood:95`, `:96`, `:98`: the turn's land drop, its place, the mulligans | written for each game | not tried: each is written again before it is read, by the turn or by the deal |
| `game.blood:220`, the points of the turn before | `used` set to 0; the slots stay | left as it was: the turn's own points |
| `game.blood:97`, the same at a new game | the same | none can tell: the first turn does it again |
| `scratch.blood:53`, `Points.now` | a slice of the first `used` slots | every slot: the lands, rocks and hand |
| `scratch.blood:59`, `Points.last` | the last of the first `used` slots | the last slot of all: its own last point |
| `scratch.blood:70`, a slot's mana | emptied, then filled | not emptied: the turn's own points |
| `scratch.blood:73`, a slot's hand | the same | the same |
| `scratch.blood:75`, a slot's cost reductions | the same | none can tell: there are none in these decks |
| `scratch.blood:78`, a slot's commander cost | written | not written: parity |
| `scratch.blood:77`, a slot's cards of a kind | written, always 0 in these decks | not tried |
| `game.blood:273`, the lands in the hand | emptied, then filled | not emptied: the land drop |
| `game.blood:298`, the mana creatures in the hand | the same | not emptied, no test here can tell, and none could with a declaration that Python plays: an entry left over is passed over once its card is gone, and tried again in vain while it is there. That rests on a card being declared once: Python refuses one that stands in two tables, a creature that is also a payoff for one (`mana_engine_lib.py`, `ManaDeck`), and Blood checks each table alone (`ManaDeck.of`, `engine.blood:70`). And the list would grow from turn to turn and game to game, and with it the work and the storage |
| * `game.blood:257`, the hand walked for payoffs | the same | not emptied: a payoff of its own game |
| * `game.blood:402`, the lands a search can take | the same | the same: a land of its own library |
| `game.blood:440`, the mana out | the same | the same: the lands out in its own game |
| `game.blood:189`, the turn's mana | the same; it drops what the land drop put there, which is counted with the battlefield | the same: the turn's own points |
| `game.blood:380`, a search's mana | the same, once a search and not once a land it finds | the same: its own lands' mana alone. Emptied at each land, or the first land's kept alone: the mana of each land a search puts out |
| `game.blood:334`, a rock's mana | the same | the same: the lands, rocks and hand |
| * `engine.blood:318`, what a mulligan bottoms | the same | the same: a mulligan's own seven |
| * `engine.blood:326`, `:327`, `:353`: the lands ranked, the other sources, the mana values | the same | the same, each |
| `engine.blood:358`, the list that `by_value` sorts | emptied once its cards stand in the list of mana values, then filled from that | not emptied, so that the sorted cards follow the unsorted: parity |
| Paths that hang on what a list has held: `scratch.blood:66`, a new slot or a used one | both write every field | the slots' rows above |
| Views kept while a list is changed: `Points.now`, `Points.last` | the compiler refuses a change of the game while one is held | none: it does not build |
| A refusal in mid-game | ends the request, as in stage 1; the storage goes with its run | `test_refusals.py`, the second chunk |

Besides these: a mulligan's lands always first or never (a mulligan's own seven), what is made put before what is left (a point holds what is left), or left out (the lands, rocks and hand), the mana of a land found tapped counted (its own test) and every land counted by `of_type` (parity).

Every game has ten turns, so "games that differ in length" are here games that differ in how much they put out: for each deck, 400 of its seeded games in one chunk, the richest in mana and the poorest in turn (`test_long_games_and_short_ones_in_turn`).

The builds, 12:25, load 38 before, 36 after, each from a copy of the source in a folder of its own; raw, with the script and the sha1 of each source file: `builds_buffers_6ce3437c_run1.txt`. Those of `game.blood` and `scratch.blood` are from before a comment in each was changed; the source as it is now builds to the same binary (below, Rebuild after two comments of the source changed). `--lto thin`, output name `mana-engine`: `6ce3437c`, 648,344 bytes, twice with the usual build cache and once with one empty at the start.

### Correctness runs of change 3

n = 1 each, 2026-12-29, the binary `6ce3437c`. Each raw file starts with its command.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `-k buffers test_same_records.py`, 100,000 games a deck, 12:26 | 3 passed; every answer the same bytes | 14.02 s | 32 before, 32 after | `same_records_6ce3437c_run1.txt` |
| Refusal cases, cards by number, storage between games, shadow run, seeded, wire and the table of the binaries, `-k buffers`, the tests' own few games, 12:26 | 88 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 2.25 s | 32 before, 31 after | `refusals_buffers_storage_shadow_seeded_wire_6ce3437c_run1.txt` |
| Full parity 1, `-k buffers test_parity.py`, 100,000 games a deck, 12:26 to 12:30 | 4 passed, every test of the file that runs a binary | 222.78 s | 31 before, 40 after | `parity_867d9008_6ce3437c_run1.txt` |
| Mutations of `engine-1b/`, each run against one named test, 12:22 to 12:25: 36 runs of 32 distinct edits; and 5 edits that no test is expected to tell, each against every test that plays a binary | the 36 all caught; the 5 told by none, for the reasons in the table above. 8 of the 36 were caught by the program's stop, not by a comparison of records; and of the decks' own games anvil-chorus's alone were played, since `-x` ends at the first failure | 127 s | 38 before, 38 after | `mutations_buffers_6ce3437c_run1.txt` |
| An earlier set of the same script, by 12:18 | four edits passed the test they were given: every slot read, the last slot taken for the last point, what is made put before what is left, a tapped land's mana. One was then given another test of the file, three a new one. A fifth edit, a library shuffled again and not filled again, was dropped: no game reaches it, since a library dealt from has lost at least seven cards | not timed | 63 after | raw output not kept |
| Which tests `-k LABEL` picks, `--collect-only`, 12:47 | 95 of 544 for each of the four labels | | | `collected_by_label_run2.txt` |
| Quick, every test file, all four binaries, parity and same records at 320 games a deck, 12:47 to 12:49 | 544 passed | 90.20 s | 29 before, 22 after | raw output not kept |
| Mutations 2, 12:59, after the first review: 11 edits, one for each of those 8 (the hand's two, the lists of the payoffs, of the lands found and of the mulligans), the lands out again, and two for a new case, one search that puts two lands out untapped; every case of the named test, no `-x`; and a control | the 11 all caught, every failing case by the comparison of the records, all three decks of the decks' own games; the control, passing over a card that is not there and nothing else, passes all 22 | 37 s | 43 before, 44 after | `mutations_buffers_6ce3437c_run2.txt` |
| Trials of that script, 12:57 to 12:59 | the hand of the game before, added before the opening hand was counted, was refused for anvil-chorus by the adapter's check of the answer (more than seven lands), so it is now added after; six edits and the control did not build and were rewritten | not timed | 33 before | raw output not kept |
| Mutations 3, 13:10, after the second review: 13 one-line edits, every check of the engine left as it is, for the strengthened payoff test and each test that had in run 2 only an edit of several lines, or one for its lists; every case of the named test, no `-x` | all 13 caught; how, in the table below | 20 s | 10 before, 10 after | `mutations_buffers_6ce3437c_run3.txt` |
| Rebuild after two comments of the source changed, by 12:57, `--lto thin`, from a copy in a scratch folder | sha1 `6ce3437c47b6f49b2d1526b7f54f66cced41bdda`, the one measured | not timed | 33 | raw output not kept |
| Which tests `-k LABEL` picks, 13:01 | 96 of 548 for each of the four labels | | | `collected_by_label_run3.txt` |
| Quick 2, the same as Quick, after the first review (tests and comments alone changed), 13:01 to 13:03 | 548 passed | 80.15 s | 30 before, 26 after | raw output not kept |
| Quick 3, all four binaries, 13:11 to 13:12, after the third review (documents alone changed since Quick 2) | 548 passed | 51.25 s | 3 | raw output not kept |
| Rebuild from the commit, 13:13: `engine-1b/` of `5406b85f` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `6ce3437c47b6f49b2d1526b7f54f66cced41bdda`, the one measured; the entry's commit written by the following commit | not timed | 3 | raw output not kept |

How the one-line edits of run 3 fail their test. Each of the five tests has one that its comparison of the records catches. Leaving out the `clear` of the payoffs' hand, of the lands found, of what a mulligan bottoms or of its other sources never gets that far in these tests' games: the card left over is not where `remove` looks for it, and its assertion stops the program first (a game in which the card left over is also in the zone searched would go on with the wrong card; by reading, not run). For those four, run 2's edit with that assertion left out shows that the comparison would catch the list otherwise.

| Test | Caught by the comparison of the records | Caught by the program's stop |
|---|---|---|
| A payoff is cast from the hand of its own game | the hand not emptied for the next game | the payoffs' hand not cleared (`remove`) |
| A mulliganed seven does not stay in the hand | the hand emptied but for one card | the hand not emptied (no deal is left) |
| A search finds a land of its own library | the lands out not emptied | the lands found not cleared (`remove`) |
| A mulligan bottoms a card of its own seven | the bottomed card left in the hand, all four cases; the mana values not cleared, lands before a rock; the ranked lands not cleared, other sources | what is bottomed not cleared, all four cases; the mana values, spells and other sources; the ranked lands, lands and lands before a rock; the other sources, their own case (`remove`, each) |
| Long games and short ones in turn | the lands out not emptied, all three decks | the hand not emptied, all three decks (deals run out, or are left over) |

No coverage run: of the Python measured, only a new entry of the table in `adapter/run.py` changed.

### One-off measurements of change 3

2026-12-29, raw output not kept; no figure of a table above rests on them.

| What | Result |
|---|---|
| A trial build of the source, before its last edits, against `ids`, 100,000 games a deck, n = 1, 12:11, load 81 | the same bytes; cycles 1.95 to 1.75, 1.76 to 1.59 and 2.59 to 2.29 billion (anvil-chorus, zada-hedron-grinder, broodfire-hatchery) |
| `play_turn`'s loop over the mana creatures written over the list and not by index | it builds, to another sha1 of the same size; not timed |

### Change 4, payment without building lists: `payment`

**Kept**: a gain in cycles and in CPU time on all three decks, a loss on none. Change 5 is built on `payment` and compared with it.

`engine-1b/`: the source of `buffers` with payment done in one list that the run keeps (`left`, in `scratch.blood`; `README.md`, Labelled binaries). `buffers` (binary `6ce3437c`) before, `payment` (binary `11f21cb3`) now, both `--lto thin`. Raw: `compare_stages_buffers_payment_run4.json`, in which `payment` has no commit yet ("PENDING"): the sha1 ties it to its source. 2026-12-29, 14:30 to 14:34, load 27 at the start, under the limit of 35; 100,000 games a deck in 16 chunks, one process on one core, n = 30 pairs of each kind a deck, after a warm-up. Each ratio is the median of the paired ratios with its 95% interval.

**Three builds.** The binary's reader played declarations that Python's `ManaDeck` refuses. The adapter sends none of them, so no figure or record here was touched, but a request written by hand got an answer. Two reviews' findings, each closed with a build of its own; the three differ in nothing but the reader, which runs once a request, before the first game:

- `5fd7533b`, the first: `pool_of` added the bits of a mana's symbols, so "CC" was 64, the mark of ONE_COLOUR mana, and "WW" was blue. It stopped on "CC" in a land (exit 101, the assertion of `payable`, `pay.blood:43`) and played the rest; every binary before it plays all of them.
- `23f8ea9b`, the second: a symbol twice in one mana is refused. 3 lines added and 2 removed, all in `cost.blood`. Raw: `symbol_twice_5fd7533b_run1.txt`, `symbol_twice_23f8ea9b_run1.txt`.
- `11f21cb3`, the third: every check of the declaration's mana, colours and written costs, below. Beside the second, 38 lines added and 4 removed in `cost.blood`, 19 and 9 in `engine.blood`, 18 and 2 in `record.blood` (the keys, and the letter in a colour's keys now made in one function). Raw, 59 requests on every listed binary, beside what Python says of each: `refused_text_23f8ea9b_run1.txt` (the second plays the 50 new ones, stopping on none) and `refused_text_11f21cb3_run1.txt` (all 59 refused, exit 2, the message naming the text).

The figures are the third build's unless a line names another.

**Python's checks of the declaration's mana, colours and written costs, one by one** (`mana_engine_lib.py`; the other checks of a declaration, on names, types, ranks and counts, were not gone through). Ten read what is on the wire:

| Python | What it refuses | The binary |
|---|---|---|
| `:485`, `colours` | none; one twice; not in the order WUBRG | `engine.blood:77`. New for these: only a letter outside WUBRG was refused |
| `:491`, the commander's cost (`check_typed_cost`, `:794`) | text that is not symbols alone, nothing, two halves, {X} | `cost.blood:167`, new |
| `:491`, the same (`:796`) | a hybrid symbol of which neither colour is the deck's | `cost.blood:173`, new |
| `:572`, a rock's cost | the same as the commander's | the same lines, new |
| `:825`, a symbol in a cost | one that is not priced | `cost.blood:132`, as before |
| `:507`, a land's mana (`reads_mana`, `:652`) | no mana; a word that is not "C" or some of the deck's colours, none twice | `cost.blood:44`, `:51`. New: no mana, "CW", another deck's colour |
| `:507`, `:523`, how many mana a land makes | three or more; two, but in a deck and land that it plays | `engine.blood:194`, new, any but one: the adapter sends no land of two (`land_of`) |
| `:561`, a rock's mana (`reads_mana`) | as a land's | the same lines |
| `:584`, a creature's mana (`reads_mana`) | as a land's | the same lines |
| `:632`, a figure's key (`standard_record`) | a key that every record of the deck's colours has | `engine.blood:109`, new; the binaries before wrote the key twice, which the adapter refuses to read |

Seventeen read what the wire has no field for. They are the adapter's alone: `carried` refuses a field that is not at its default and a card of another type, `land_of` a land whose mana is no text. They are mana that is no text (`Copies`, and `PerType`'s mana, `:696`); `richer` and its condition's mana (`:729`); `placed_as` (`:740`); `could` (`:755`); `grants` (`:761`); `back` (`:705`); `only_for` (`:768`); `placed_ungranted` (`:748`); `creature` beside two mana (`:548`); the lands a `ScarcestColour` counts (`:723`); a `Signet`'s two colours (`:567`); `AddsToLands`' mana (`:589`); `one_colour`, its mana (`:594`) and that one card alone has it (`:603`); `commander_less` (`:663`); what `reducers` and `eminence` take off (`:617`); `deployed_mana` (`:621`).

What the binary's reader still does otherwise than Python, and why it stands (the adapter's Python side is the validator): `README.md`, What the binary checks of a request.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.6416 (0.6350 to 0.6609) | 1.0169 (0.9957 to 1.0244) | gain | 0.6469 (0.6382 to 0.6590) | 1.0099 (0.9927 to 1.0279) | gain | 18 to 27, median 22 |
| zada-hedron-grinder | 0.6216 (0.6127 to 0.6279) | 1.0008 (0.9924 to 1.0079) | gain | 0.6214 (0.6165 to 0.6267) | 1.0063 (0.9933 to 1.0147) | gain | 21 to 35, median 31 |
| broodfire-hatchery | 0.6214 (0.6155 to 0.6333) | 0.9855 (0.9749 to 1.0070) | gain | 0.6267 (0.6173 to 0.6384) | 0.9870 (0.9774 to 1.0013) | gain | 16 to 28, median 20 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.69 and 1.09 | 0.40 and 0.26 s | 0.42 and 0.28 s | 0.6499 (0.6364 to 0.6696) | 1.0138 (0.9690 to 1.0278) | 19.8 and 20.1 MiB | 1.0164 (0.9620 to 1.0339) | 7.66 and 4.41 | 0.5760 (0.5759 to 0.5762) |
| zada-hedron-grinder | 1.59 and 0.99 | 0.38 and 0.24 s | 0.47 and 0.34 s | 0.6300 (0.6035 to 0.6913) | 1.0505 (0.9465 to 1.1185) | 19.5 and 20.2 MiB | 1.0260 (1.0007 to 1.0600) | 7.37 and 4.11 | 0.5575 (0.5572 to 0.5576) |
| broodfire-hatchery | 2.30 and 1.43 | 0.56 and 0.35 s | 0.59 and 0.38 s | 0.6284 (0.6190 to 0.6480) | 0.9826 (0.9615 to 1.0304) | 50.3 and 51.3 MiB | 0.9883 (0.9413 to 1.0347) | 9.07 and 5.46 | 0.6016 (0.6014 to 0.6021) |

Run 3, of the same build with 20 pairs in place of 30 by an oversight (14:13 to 14:15, load 13 at the start; `compare_stages_buffers_payment_run3.json`), was followed by run 4 for that reason alone:

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.6462 (0.6328 to 0.6526) | 1.0033 (0.9819 to 1.0481) | gain | 0.6519 (0.6377 to 0.6594) | 1.0079 (0.9878 to 1.0337) | gain | 12 to 17, median 15 |
| zada-hedron-grinder | 0.6174 (0.5885 to 0.6336) | 1.0186 (0.9936 to 1.0471) | gain | 0.6217 (0.6025 to 0.6346) | 1.0218 (0.9966 to 1.0460) | gain | 14 to 16, median 15 |
| broodfire-hatchery | 0.6329 (0.6259 to 0.6457) | 0.9941 (0.9806 to 1.0155) | gain | 0.6348 (0.6300 to 0.6481) | 0.9917 (0.9799 to 1.0155) | gain | 15 to 26, median 23 |

**The second build, `23f8ea9b`, apart.** Superseded; its raw files are kept. Raw: `compare_stages_buffers_payment_run2.json`, 13:51 to 13:54, load 13 at the start, n = 30 pairs of each kind a deck. Its verdicts are the same.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.6389 (0.6231 to 0.6552) | 0.9970 (0.9867 to 1.0120) | gain | 0.6429 (0.6322 to 0.6523) | 0.9963 (0.9916 to 1.0128) | gain | 12 to 14, median 13 |
| zada-hedron-grinder | 0.6085 (0.5973 to 0.6217) | 0.9989 (0.9751 to 1.0155) | gain | 0.6138 (0.5983 to 0.6258) | 1.0036 (0.9737 to 1.0193) | gain | 9 to 12, median 10 |
| broodfire-hatchery | 0.6241 (0.6174 to 0.6351) | 1.0064 (0.9926 to 1.0190) | gain | 0.6258 (0.6180 to 0.6358) | 1.0055 (0.9963 to 1.0207) | gain | 7 to 9, median 8 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.81 and 1.14 | 0.44 and 0.28 s | 0.48 and 0.30 s | 0.6342 (0.6240 to 0.6631) | 0.9895 (0.9805 to 1.0233) | 20.0 and 20.0 MiB | 0.9943 (0.9644 to 1.0273) | 7.68 and 4.42 | 0.5760 (0.5758 to 0.5766) |
| zada-hedron-grinder | 1.44 and 0.88 | 0.35 and 0.21 s | 0.37 and 0.23 s | 0.6169 (0.5996 to 0.6341) | 1.0039 (0.9737 to 1.0239) | 19.4 and 19.4 MiB | 1.0016 (0.9343 to 1.0453) | 7.37 and 4.11 | 0.5573 (0.5570 to 0.5577) |
| broodfire-hatchery | 2.21 and 1.37 | 0.53 and 0.33 s | 0.56 and 0.35 s | 0.6391 (0.6225 to 0.6536) | 1.0081 (0.9882 to 1.0198) | 47.4 and 45.2 MiB | 0.9711 (0.9317 to 1.0009) | 9.07 and 5.46 | 0.6018 (0.6013 to 0.6021) |

**The first build, `5fd7533b`, apart.** Superseded; its raw files are kept. Raw: `compare_stages_buffers_payment_run1.json`, 13:22 to 13:25, load 3.7 at the start, n = 30 pairs of each kind a deck. Its verdicts are the same.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.6543 (0.6506 to 0.6558) | 1.0022 (0.9966 to 1.0097) | gain | 0.6534 (0.6501 to 0.6585) | 1.0074 (1.0010 to 1.0126) | gain | 2.9 to 3.7, median 3.2 |
| zada-hedron-grinder | 0.6218 (0.6190 to 0.6237) | 1.0023 (0.9930 to 1.0064) | gain | 0.6239 (0.6195 to 0.6307) | 1.0014 (0.9881 to 1.0125) | gain | 3.0 to 4.0, median 3.6 |
| broodfire-hatchery | 0.6346 (0.6318 to 0.6363) | 0.9982 (0.9949 to 1.0036) | gain | 0.6343 (0.6317 to 0.6391) | 0.9979 (0.9920 to 1.0039) | gain | 2.8 to 4.4, median 3.0 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.50 and 0.98 | 0.35 and 0.23 s | 0.35 and 0.24 s | 0.6614 (0.6570 to 0.6648) | 1.0071 (1.0017 to 1.0139) | 17.8 and 17.7 MiB | 0.9939 (0.9895 to 0.9939) | 7.64 and 4.40 | 0.5759 (0.5758 to 0.5759) |
| zada-hedron-grinder | 1.34 and 0.83 | 0.32 and 0.20 s | 0.32 and 0.20 s | 0.6308 (0.6262 to 0.6388) | 0.9990 (0.9870 to 1.0118) | 17.8 and 17.7 MiB | 0.9956 (0.9921 to 0.9965) | 7.36 and 4.10 | 0.5573 (0.5573 to 0.5575) |
| broodfire-hatchery | 2.03 and 1.28 | 0.48 and 0.30 s | 0.49 and 0.32 s | 0.6483 (0.6403 to 0.6563) | 0.9960 (0.9870 to 1.0039) | 39.3 and 39.2 MiB | 0.9962 (0.9938 to 0.9980) | 9.05 and 5.44 | 0.6015 (0.6014 to 0.6015) |

- Cycles and CPU time agree on every deck. Every answer has stage 1's bytes.
- Every control of run 4 holds 1, as run 2's do. Three of run 1 leave it out, all anvil-chorus's, though both sides are one binary: CPU time (1.0074), wall time (1.0071) and instructions (1.00002). The smallest gain in cycles, anvil-chorus's, is 35.8% (35.4, 36.1 and 34.6% in runs 3, 2 and 1). On each deck the four runs' intervals for the change in cycles overlap; the load was 27, 13, 13 and 4 at the start.
- Peak memory: no difference that run 4 can tell on two decks; on zada-hedron-grinder 2.6% more, 0.07 to 6.0%, which run 3, of the same binaries, and the runs of the two builds before do not show. In run 1, at the lowest load, 0.4 to 0.6% less, 0.1 MiB. The peak is the answer's text and the records.
- **Against the plan's estimate**, 8 to 15% for this change in stage 1's CPU: about 12, 13 and 15% (anvil-chorus, zada-hedron-grinder, broodfire-hatchery), from the medians of four changes' runs multiplied and not measured in one. Of the change before it is 35 to 38%, where 28 to 37% of the samples stood inside payment in the profile of `ids`: `castable`'s list of costs was made outside it, and change 3 had made the whole smaller.
- **What the gain is of**: the lists, and three steps that go with them, not measured apart. `castable` and the count of points that pay for the commander ask `payable`, which does not sort or take generic, since any mana pays it and the pool's size says the rest. `take` finds the source and removes it in one walk. The loop over the colours of ONE_COLOUR mana is gone: these decks have none.

**Allocations a game**, from an instrumented build and not from the two binaries timed: the method, request and counters of changes 2 and 3, `--lto thin` on both sides, n = 1 (counts), 14:25, load 46. It gave stage 1's answer byte for byte. Raw, with the script: `allocations_payment_11f21cb3_run1.txt` (the two earlier builds' counts are the same to the last one: `allocations_payment_23f8ea9b_run1.txt`, `allocations_payment_5fd7533b_run1.txt`); before: `allocations_buffers_6ce3437c_run1.txt`.

| Deck | Allocations, before and now | Bytes, before and now | Buffer copies, before and now |
|---|---|---|---|
| anvil-chorus | 106.8 and 0.24 | 17,177 and 486 | 0.0 and 0.0 |
| zada-hedron-grinder | 113.9 and 0.26 | 18,204 and 488 | 0.0 and 0.0 |
| broodfire-hatchery | 124.1 and 0.35 | 19,242 and 1,329 | 1.2 and 0.0 |

**Whether a game after the first allocates**: payment makes no list any more, but its kept list can still grow, and the aim is not reached to the letter. More than 99% of the games after a chunk's first allocate nothing; a few hundred of 99,984 do. Counted around each game in another instrumented build, whose answer is stage 1's byte for byte; n = 1 (counts), 14:25, load 47. Raw, with the scripts: `allocations_by_game_payment_11f21cb3_run1.txt` (the two earlier builds' counts are the same: `allocations_by_game_payment_23f8ea9b_run1.txt`, `allocations_by_game_payment_5fd7533b_run1.txt`).

| Allocations in 100,000 games | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Before and after the games, inside the counters: tables, ids, the record's lists; the answer's writing is outside them | 13,904 | 14,064 | 16,160 |
| In the 16 first games | 1,810 | 1,992 | 2,548 |
| In the later games, the records' lists as they grow (change 5) | 3,696, in 265 games | 3,697, in 304 | 10,736, in 300 |
| In the later games, a card's cost when a game first reads it | 4,662, in 247 games | 5,616, in 254 | 5,347, in 245 |
| In the later games, all else: inferred, kept lists that grow past what they held, `left` among them; not told apart | 255, in 112 games | 249, in 123 | 352, in 168 |
| All | 24,327 | 25,618 | 35,143 |

"All" is 16 more than the table above: this build's own count, one list a chunk.

`left` grows where `payable` copies the pool into it: 47, 48 and 48 times in 100,000 games, about three a chunk (`allocation_sites_buffers_payment_run1.txt`, lines 453, 576 and 706). In which games was not told apart, so it is not shown that payment allocates nothing after a chunk's first game.

**Where it allocated**: the sites of `buffers`, a game: count and bytes, over 100,000 games a deck, from `blood profile --alloc`, whose counts are those of an unoptimised build, n = 1 (counts), 13:33 to 13:34, on the first build. Raw, with the script: `allocation_sites_buffers_payment_run1.txt`. Each report lists the 60 largest sites of a whole process and no more, so it cannot be made to agree with the counters to the last allocation. Lines are those of `buffers`.

| Site in `buffers` | anvil-chorus | zada-hedron-grinder | broodfire-hatchery | With `payment` |
|---|---|---|---|---|
| `engine.blood:423`, the costs that `castable` lists | 17.3, 9,895 B | 18.4, 11,006 B | 17.8, 10,363 B | gone: read from the memo |
| the same line, their hybrid symbols | none | none | 1.2, 39 B | gone |
| `pay.blood:91`, the sources of a colour | 35.9, 2,413 B | 40.5, 2,613 B | 50.2, 3,215 B | gone: counted |
| `pay.blood:40` and `:42`, the pool with a colour chosen, and back | 26.0, 1,783 B | 25.7, 1,677 B | 26.6, 1,804 B | gone |
| `pay.blood:81`, the mana that fits a hybrid symbol | none | none | 0.1, 8 B | gone |
| `pay.blood:43`, the keys of the sort | 8.4, 1,524 B | 8.5, 1,269 B | 7.5, 1,354 B | gone: compared, not kept |
| `pay.blood:33`, the colours to try | 11.3, 720 B | 12.7, 814 B | 12.5, 799 B | gone |
| `pay.blood:57`, the copy of the pool: the unoptimised build alone | 11.3, 672 B | 12.7, 696 B | 12.5, 742 B | copied into `left` |
| `pay.blood:44`, what is left after generic | 7.8, 357 B | 7.9, 339 B | 7.8, 332 B | gone: taken off the front |
| the records, as they grow | 0.04, 419 B | 0.04, 419 B | 0.1, 1,259 B | left: change 5 |
| all else, once a chunk or a process, or a card's first cost | 0.2, 235 B | 0.2, 236 B | 0.3, 406 B | left |
| Whole process, `buffers` | 118.1, 18,018 B | 126.7, 19,069 B | 136.5, 20,321 B | |
| Whole process, `payment` | 0.2, 655 B | 0.3, 657 B | 0.4, 1,666 B | |

Without the copy at `pay.blood:57`, which `blood build` takes out by itself, the counts of `buffers` are the counters' 106.8, 113.9 and 124.1.

**What could differ once the lists are gone.** Every place where payment's answer, or what it leaves, could be another than Python's. Lines are those of `engine-1b/` with this change; Python's of `mana_engine_lib.py`. The last column: the change of one place, and the test that catches it, in `test_paying.py` unless another file is named (raw, all of them on the third build: `mutations_payment_11f21cb3_run4.txt`; on the second, `mutations_payment_23f8ea9b_run3.txt`; on the first, `mutations_payment_5fd7533b_run1.txt`, `_run2.txt`).

| Site | Python | `payment` | A change that its test catches |
|---|---|---|---|
| `pay.blood:44`, the pool | a new list at each payment, so one that fails has changed nothing | copied into `left`, emptied first; the pool is only read | not emptied, so that the payment tried before is still in it; or what the one before left taken for the pool (`engine.blood:434`): a spell, a card and a commander that cannot be paid (three tests) |
| `pay.blood:40`, too few mana | tested first | the same | left out, or a hybrid symbol not counted: hybrid symbols. A colour's symbols counted once as the cost is read: coloured symbols, too few mana |
| `pay.blood:69`, a coloured symbol that nothing left makes | ends it: None | ends it: false | let through: coloured symbols, too few of a colour |
| `pay.blood:64`, the scarcest colour | sources over what the colour still needs | the same, sources counted | by the sources alone, by the need at first, or the first colour that needs any: coloured symbols |
| `pay.blood:65`, equals among colours | `min` keeps the first, W to G | the first stays unless one is lower | the last of equals: of two colours as scarce |
| `pay.blood:101`, equals among sources | `min` keeps the first as they stand | the same | the last of equals: of two sources as good. The first of all, whatever its colours: coloured symbols; hybrid symbols |
| `pay.blood:106`, the source taken out | `list.remove` takes the first mana equal to it: it is that one, since equal mana stand equal in the order and the first was chosen | removed at its place, the others move up | the last mana put into its place, or the last mana taken out for it: the others as they stood |
| `pay.blood:74`, hybrid symbols | after the coloured, as printed; one that cannot be paid ends it | the same | before the coloured; in the other order; by one of the two colours; unpaid and let through: hybrid symbols |
| `pay.blood:31`, the order generic is taken in | `left.sort(key=generic_order)`, in place and stable; also when the cost has no generic | the same, by a comparison of two mana | not sorted; colourless last; width not read; one colour as it stands; wider mana by its colours; equals the other way round, or sorted by the library's unstable sort: generic. Sorted for generic alone: the order of what is left |
| `pay.blood:32`, generic taken | a slice from that number on | dropped from the front | not taken, or taken from the other end: generic. One at least: generic, none; a Phyrexian symbol |
| `pay.blood:39`, `payable` without generic | `pay`, and whether it answers | the pool's size, then the symbols | the size rows above; an empty pool refused: a cost of no mana |
| `pay.blood:9`, `:19`, restricted mana | rebuilt for the spell, and back | none in these decks: `assert` | not tried |
| `pay.blood:43`, ONE_COLOUR mana | each colour tried | none in these decks: `assert`, now before the symbols are tried; stage 1's stood after a payment that held. No request reaches it: a mana text gives only sums of different symbols, 32 at most, since `pool_of` refuses a symbol named twice and "C" beside a colour (`cost.blood:44`) | the assertion left out: no test can tell, for want of such mana. The reader's checks left out one by one: `test_wire.py`, what is no mana of the deck |
| Phyrexian symbols and {X} | take no mana (`cost.blood`, unchanged) | the same | one mana at least: a Phyrexian symbol. {X} counted 1: a cost of no mana, where no turn has any |
| `engine.blood:431`, a hand is priced whole | the list of costs is built before the first is paid | read once for every card, then once more for each payment, off the memo | not read first: a hand is priced whole. The turn's last hand read first: `test_refusals.py`, a later point's hand |
| `engine.blood:434`, each point's own pool | the same | the same | the last point's pool: `test_storage_between_games.py`, the turn's own points |
| `engine.blood:494`, the points that pay for the commander | `pay` at each point, until a turn has one | `payable` in the same list as the spells, before them; each point's own pool | the last point's pool: `test_storage_between_games.py`, its own last point. What it leaves taken for a spell's pool: a commander that cannot be paid |
| `left` between the callers | none is shared | a payment that passes the test of size empties it, then fills it. One that fails the test returns before that and `left` holds what it held; no caller reads `left` after `false`. A cast's rest is copied into the next point before anything else is paid | the rows of a failed payment above |
| `game.blood:375`, a search between its payment and its point | its own list | `left` waits while the search gathers in `found`, `out` and `made` | the mana out gathered in `left`: what a search leaves |
| `game.blood:338`, `:376`: what is left, then what was made | joined in that order | the same | the other way round: a rock's mana; `test_storage_between_games.py`, a point holds what is left |
| `game.blood:253`, `:264`, `:322`: the next point | from what is left | from `left` | from another list of the turn: creatures, the order of what is left; `test_numbered_cards.py`, payoffs; `test_storage_between_games.py`, the commander |
| `game.blood:360`, a card that is not paid for | stays in the hand | the same | leaves it: `test_storage_between_games.py`, a land of its own library |

Whether the sort is stable shows only in a pool of more than 16 mana. Read, not run: Blood 0.0.26's `sort_unstable_by` sorts up to 16 elements by insertion, which keeps equals in order, and longer lists by partition (`SORT_UNSTABLE_INSERTION` in the library's `std/slice.blood`; `blood show std.SORT_UNSTABLE_INSERTION`, `std.sort_unstable_core_by`). Run: from {U/B}, {W/U} and fifteen {C}, a cost of {16} leaves the {W/U}, as Python does; with the unstable sort it leaves the other, and the case fails. No deck here was looked at for a pool as large.

**Profile of `payment`**: `payment_profile_2026-12-29/` (its `README.md` has the method, what differs from the profile of `ids`, and more rows). It is of the first build and was not taken again: the second and the third add checks of the declaration alone, made once a request, as the engine is built, before the first game; making the ids and tables, once a chunk, is 0.0 to 0.2% of the samples. Medians of 16 runs a deck of the share of samples, on a build without link-time optimisation; `ids` in brackets, so changes 3 and 4 together. Where a row holds several causes they are added within each run before the median is taken (`table_run1.txt`).

| Cause | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Lookups: lists searched, tables read, names | 20.6% (9.6%) | 15.4% (5.9%) | 13.4% (5.2%) |
| Copies | 14.3% (15.0%) | 16.4% (15.5%) | 11.0% (12.4%) |
| Payment | 9.4% (14.8%) | 13.0% (14.4%) | 21.1% (25.7%) |
| Record keeping | 8.1% (4.6%) | 8.1% (4.7%) | 12.7% (7.9%) |
| u64-keyed sets (tapped, records) | 2.6% (1.4%) | 3.3% (1.6%) | 2.4% (1.2%) |
| Shuffle | 9.5% (5.5%) | 12.7% (5.8%) | 7.9% (4.1%) |
| JSON, both ways, start and exit | 5.5% (3.0%) | 6.3% (2.8%) | 9.7% (5.3%) |
| Allocate, free, drop | 0.8% (30.4%) | 0.9% (34.8%) | 0.5% (24.7%) |
| Sorts (mulligan, creatures) | 0.0% (0.1%) | 0.2% (0.2%) | 0.0% (0.1%) |
| Ids and tables made, once a chunk | 0.0% (0.0%) | 0.2% (0.0%) | 0.1% (0.0%) |
| Game logic and other inlined code | 29.0% (15.0%) | 25.0% (13.4%) | 20.5% (12.4%) |
| The column added up; medians need not make 100% | 99.9% (99.3%) | 101.4% (99.2%) | 99.2% (99.0%) |
| Anywhere inside payment, whatever the cause; not in the sum | 9.9% (27.9%) | 14.0% (28.0%) | 22.0% (37.4%) |

No single cause is large any more. Change 5's part is record keeping, 8 to 13% here and 12 to 18% in the build with `--lto thin`, and whatever of the sets, 2 to 3% in either, is the records' and not the tapped lands': the samples do not tell the two apart.

The builds, 14:25, load 44 before, 46 after, each from a copy of the source in a folder of its own; raw, with the script and the sha1 of each source file: `builds_payment_11f21cb3_run1.txt`. `--lto thin`, output name `mana-engine`: `11f21cb3`, 648,328 bytes, twice with the usual build cache and once with one empty at the start. The other two likewise, of the same size, each three times one sha1: `builds_payment_23f8ea9b_run1.txt`, `builds_payment_5fd7533b_run1.txt`.

### Correctness runs of change 4

n = 1 each, 2026-12-29, the binary `11f21cb3`, one run after another. Each raw file starts with its command.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `-k payment test_same_records.py`, 100,000 games a deck, 14:15 | 3 passed; every answer the same bytes, in one request and in a request a chunk | 10.82 s | 20 before, 18 after | `same_records_11f21cb3_run1.txt` |
| Refusal cases, cards by number, storage between games, paying, shadow run, seeded, wire and the table of the binaries, `-k payment`, the tests' own few games, 14:15 to 14:16 | 185 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 2.16 s | 18 before, 17 after | `refusals_payment_paying_storage_shadow_seeded_wire_11f21cb3_run1.txt` |
| Full parity, `-k payment test_parity.py`, 100,000 games a deck, 14:16 to 14:23 | 4 passed, every test of the file that runs a binary | 446.54 s, beside other work | 17 before, 41 after | `parity_867d9008_11f21cb3_run1.txt` |
| Quick, every test file, all five binaries, parity and same records at 320 games a deck, 14:23 to 14:25 | 1,124 passed | 109.37 s | 41 before, 44 after | `quick_all_labels_11f21cb3_run1.txt` |
| The same again, before the second review (time not recorded) | 1,124 passed | 84.74 s | 26 | raw output not kept |
| Which tests `-k LABEL` picks, `--collect-only`, 14:25 | 192 of 1,124 for each of the five labels | | | `collected_by_label_run6.txt` |
| The 59 requests that Python or the adapter refuses, every binary, 14:25 | `payment` refuses all of them, and the 59 tests pass; the earlier binaries play them | under 2 s | 47 | `refused_text_11f21cb3_run1.txt` |
| The same on the second build, 14:12, before the third's source was written | it plays 50 and refuses the 9 with a symbol twice: 50 of the 59 tests fail | under 2 s | 12 | `refused_text_23f8ea9b_run1.txt` |
| Mutations 4, 14:25 to 14:30: every mutant of run 3 again, the reader's written for the reader as it is now, and 21 more, for each check above that is the binary's and new: 69 runs of 64 distinct edits, each against one named test; and one edit that no test is expected to tell, against every test | the 69 all caught, 45 by the comparison of the records. Of the other 24, two change when a cost is read (as in run 3) and 22 let through what must be refused: the binary plays it, or refuses it for a later fault | 278 s | 47 before, 27 after | `mutations_payment_11f21cb3_run4.txt` |
| Quick, all five binaries, 14:45 to 14:47, after the third review (documents alone changed since the run above) | 1,124 passed | 80.27 s | 23 | raw output not kept |
| Rebuild from the commit, 14:47: `engine-1b/` of `dbb479e9` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `11f21cb3ce792afd88d6a0232e973dc9929c50f3`, the one measured; the entry's commit written by the following commit | not timed | 26 | raw output not kept |

Run 4 ends with how many edits fail each case of `test_paying.py` and each of the 59 requests above: none is without one. "Colourless twice" is refused by two of the reader's tests and "two halves" outside a symbol by two of the cost's, so of the edits of one line only the one that leaves the whole test of the letters out lets the first through, and the one that leaves out a field's check the second.

The second build, `23f8ea9b`. The first two runs, and the parity run's first seconds, overlapped with the counts of allocations; no conclusion rests on their times.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `-k payment test_same_records.py`, 100,000 games a deck, 14:00 | 3 passed; every answer the same bytes, in one request and in a request a chunk | 15.36 s | 20 before, 19 after | `same_records_23f8ea9b_run1.txt` |
| Refusal cases, cards by number, storage between games, paying, shadow run, seeded, wire and the table of the binaries, `-k payment`, the tests' own few games, 14:00 | 135 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 3.91 s | 19 | `refusals_payment_paying_storage_shadow_seeded_wire_23f8ea9b_run1.txt` |
| Full parity, `-k payment test_parity.py`, 100,000 games a deck, 14:00 to 14:04 | 4 passed, every test of the file that runs a binary | 194.36 s | 19 before, 15 after | `parity_867d9008_23f8ea9b_run1.txt` |
| Quick, every test file, all five binaries, parity and same records at 320 games a deck, 14:04 to 14:05 | 874 passed | 55.96 s | 15 before, 9 after | `quick_all_labels_23f8ea9b_run1.txt` |
| Which tests `-k LABEL` picks, `--collect-only`, 14:04 | 142 of 874 for each of the five labels | | | `collected_by_label_run5.txt` |
| A mana that names a symbol twice, in a land, a rock and a creature, every binary, 14:00 | `payment` refuses all nine; the earlier binaries play them | under 1 s | 19 | `symbol_twice_23f8ea9b_run1.txt` |
| Mutations 3, 13:57 to 14:00: every mutant of runs 1 and 2 again and ten runs more, each against one named test, every case of it, every check of the engine as it is: 48 runs of 43 distinct edits; and one edit that no test is expected to tell, against every test | the 48 all caught, 45 by the comparison of the records. Of the other three, two change when a cost is read (one lets the binary play what Python refuses, one makes it refuse what Python plays) and one is the reader's check left out, whose nine cases the binary plays or, once, stops on | 173 s | 15 before, 19 after | `mutations_payment_23f8ea9b_run3.txt` |
| A draft of that script, 13:54 to 13:57 | the same, but that the commander's probe was run against every test: 18 failed | not timed | 14 after | raw output not kept |

Run 3 also plays the whole of `test_paying.py` on each mutant and ends with how many fail each case: none of the 37 is without one. The cases that no mutant of runs 1 and 2 had failed for its own reason have one now: too few of a colour (a coloured symbol unpaid and let through), too few mana (a colour's symbols counted once: two checks refuse that cost, so no edit of one of them alone lets it through), generic with none to pay (one at least), and a spell and a commander's spell after a failed payment that took nothing they need (what the payment before left, taken for the pool). Leaving out the test of size, or refusing an empty pool, fails most of the cases for another reason: the second rock is then cast, or the first is not.

One edit is to more than one line, the hybrid symbols moved before the coloured: two loops change places, and an edit of one line that tried a hybrid symbol early would leave it to be paid again where it stands. Of the four in runs 1 and 2, the last mana put into the place of the one taken is one line now (`swap_remove`), and so are the hybrid symbols in the other order, turned round where a cost is read (`cost_of`). The pool turned round before the sort is one line added: the sort's own line sees two mana and not where they stand, so no edit of it turns equals round in a short pool.

The first build, `5fd7533b`, whose source lacks the reader's check alone:

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `-k payment test_same_records.py`, 100,000 games a deck, 13:30 | 3 passed; every answer the same bytes, in one request and in a request a chunk | 11.03 s | 10 before, 9 after | `same_records_5fd7533b_run1.txt` |
| Refusal cases, cards by number, storage between games, paying, shadow run, seeded, wire and the table of the binaries, `-k payment`, the tests' own few games, 13:30 | 125 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 1.86 s | 9 | `refusals_payment_paying_storage_shadow_seeded_wire_5fd7533b_run1.txt` |
| Full parity, `-k payment test_parity.py`, 100,000 games a deck, 13:30 to 13:32 | 4 passed, every test of the file that runs a binary | 133.03 s | 9 before, 6 after | `parity_867d9008_5fd7533b_run1.txt` |
| Mutations of `engine-1b/`, each run against one named test, every case of it, every check of the engine as it is, 13:28 to 13:29: 36 runs of 33 distinct edits, and 2 that no test is expected to tell, each against every test | the 36 all caught, 34 by the comparison of the records; the other two change when a cost is read, and one let the binary play what Python refuses, the other made it refuse what Python plays. No assertion of the engine fired first. The 2 told by none | 72 s | 9 before, 10 after | `mutations_payment_5fd7533b_run1.txt` |
| Mutations 2, 13:29: two edits for the costs that take no mana, one of whose tests was made stronger first | both caught by the comparison of the records | 5 s | 9 before, 11 after | `mutations_payment_5fd7533b_run2.txt` |
| An earlier set of the first script, 13:27 | two edits did not build; the hand not priced first passed both tests it was given, in which an earlier point had read the cost or the first card was itself unpriced: a case in which no earlier point has was written in the place of one | not timed | 10 after | raw output not kept |
| Which tests `-k LABEL` picks, `--collect-only`, 13:37 | 132 of 824 for each of the five labels | | | `collected_by_label_run4.txt` |
| Quick, every test file, all five binaries, parity and same records at 320 games a deck, 13:36 to 13:37 | 824 passed | 61.01 s | 3 | raw output not kept |
| The same again, 13:55 | 824 passed | 66.02 s | 7 | raw output not kept |

No coverage run: of the Python measured, only a new entry of the table in `adapter/run.py` changed.

### One-off measurements of change 4

2026-12-29, raw output not kept; no figure of a table above rests on them.

| What | Result |
|---|---|
| Requests on `11f21cb3` that the limits in `README.md` (What the binary checks of a request) name, one game each | a figure named `w_by_turn` beside the commander's cost "3W": the binary names the figure, Python the cost. A land of "C C C" before one of "G": the binary names the first, Python the second. "X", a line break and "Y" as a rock's mana: a message of two lines. Two {C} parted by a vertical tab, U+001C, U+00A0 or U+2028: refused, where Python and the adapter read them; by a tab or a line feed: played. A rock's {18446744073709551615}{1}: exit 101, `integer_overflow` at `cost.blood:123`; with {W}, at `:139`; {18446744073709551616}: refused; Python and the adapter read all three |
| Three ways to sort what is left, 100,000 games a deck, n = 5 each in turn, 13:19, load 6: `sort_by_key` on Python's three values packed in one number; on a tuple of the three; `sort_by`, which compares two mana | no difference that n = 5 shows: medians of 1.03 to 1.10, 0.87 to 0.89 and 1.32 to 1.39 billion cycles (anvil-chorus, zada-hedron-grinder, broodfire-hatchery). The tuple as a key allocates its keys, 0.81 allocations a game in all against 0.24 for the other two (anvil-chorus). `sort_by` was taken: it keeps Python's tuple |
| What the library says of its sorts, read with `blood show` inside `engine-1b/`, 13:19 and 13:49 | `sort_by` allocates nothing up to 256 items (`SORT_STACK_MAX`), `sort_by_key` with an integer key nothing up to 32; `sort_unstable_by` sorts by insertion up to 16. No count was made at those limits |

### Change 5, records in arrays: `records`

**Kept**: a gain in cycles and in CPU time on all three decks, a loss on none. Change 6 is built on `records` and compared with it.

`engine-1b/`: the source of `payment` with the record held in arrays (`record.blood`, the loop of `run_simulation` in `engine.blood`, a sum in `tables.blood`; `README.md`, Labelled binaries). `payment` (binary `11f21cb3`) before, `records` (binary `5ba75ad1`) now, both `--lto thin`. Raw: `compare_stages_payment_records_run1.json`, in which `records` has no commit yet ("PENDING"): the sha1 ties it to its source. 2026-12-29, 15:42 to 15:45, load 25 at the start, under the limit of 35; 100,000 games a deck in 16 chunks, one process on one core, n = 30 pairs of each kind a deck, after a warm-up. Each ratio is the median of the paired ratios with its 95% interval.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.9207 (0.9097 to 0.9315) | 0.9916 (0.9848 to 1.0370) | gain | 0.9456 (0.9323 to 0.9578) | 0.9888 (0.9804 to 1.0292) | gain | 24 to 26, median 25 |
| zada-hedron-grinder | 0.8950 (0.8823 to 0.9200) | 0.9961 (0.9837 to 1.0205) | gain | 0.8903 (0.8818 to 0.9050) | 0.9863 (0.9674 to 0.9987) | gain | 22 to 26, median 23 |
| broodfire-hatchery | 0.9061 (0.8996 to 0.9149) | 0.9991 (0.9910 to 1.0163) | gain | 0.9092 (0.9026 to 0.9214) | 1.0016 (0.9907 to 1.0092) | gain | 17 to 22, median 20 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.09 and 0.99 | 0.27 and 0.26 s | 0.30 and 0.28 s | 0.9317 (0.9019 to 0.9532) | 0.9900 (0.9650 to 1.0525) | 19.9 and 16.3 MiB | 0.8124 (0.7823 to 0.8268) | 4.41 and 4.03 | 0.9145 (0.9143 to 0.9148) |
| zada-hedron-grinder | 0.95 and 0.85 | 0.24 and 0.21 s | 0.26 and 0.23 s | 0.9080 (0.8813 to 0.9330) | 0.9868 (0.9717 to 1.0062) | 20.6 and 16.2 MiB | 0.7952 (0.7774 to 0.8022) | 4.10 and 3.50 | 0.8531 (0.8528 to 0.8533) |
| broodfire-hatchery | 1.47 and 1.34 | 0.36 and 0.33 s | 0.39 and 0.36 s | 0.9231 (0.8985 to 0.9381) | 1.0038 (0.9860 to 1.0337) | 54.1 and 32.1 MiB | 0.5926 (0.5811 to 0.6170) | 5.45 and 4.61 | 0.8452 (0.8448 to 0.8455) |

- Cycles and CPU time agree on every deck. Every answer has stage 1's bytes.
- Every control of cycles and of wall time holds 1. Two of zada-hedron-grinder's others leave it out though both sides are one binary: CPU time (0.9674 to 0.9987) and peak memory (0.9588, 0.9260 to 0.9989). Both changes lie far below them.
- **Peak memory falls**, for the first time in stage 1b: 19% (anvil-chorus), 20% (zada-hedron-grinder) and 41% (broodfire-hatchery). What makes it fall was not measured (Peak memory by the number of chunks, below).
- **Against the plan's estimate**, 2 to 4% for this change in stage 1's CPU: about 1, 2 and 2% (anvil-chorus, zada-hedron-grinder, broodfire-hatchery), from the medians of five changes' runs multiplied and not measured in one. Of the change before it is 5 to 11%.
- **Against the profile**: the sites below stood under 8.8, 11.5 and 14.1% of the samples of `payment`'s build without link-time optimisation, and the change takes 7.9, 10.5 and 9.4% off the cycles. The counting of a colour's mana is among them and is left.

**The sites of the record**, from the profile of `payment` (`payment_profile_2026-12-29/`), every sample put down to the innermost line of the engine's own source it stood in. Raw, with the script and every line: `record_sites_payment_run2.txt`. (Run 1 counted as the record's four lines of the loop that call for the game itself, `:454`, `:460`, `:484` and `:493`: 9.7, 12.4 and 14.7% in all, in place of 8.8, 11.5 and 14.1%.) Shares are of all samples of a deck's 16 runs together, so that lines add up to their row; the ledger's table of change 4 has medians over runs, which is why its rows differ by up to 0.6 of a point. Lines are the profiled build's; `engine.blood`'s stand 10 further down in `dbb479e9`, `record.blood`'s 16. Allocations are those of the later games of a chunk (`allocations_by_game_payment_11f21cb3_run1.txt`).

| Site in `payment` | anvil-chorus | zada-hedron-grinder | broodfire-hatchery | Allocations a chunk, later games | With `records` |
|---|---|---|---|---|---|
| **Record keeping, the row** | **8.16%** | **8.20%** | **13.05%** | | |
| `record.blood:84`, `:85`, `add`: a count of games found by turn in a map | 2.07% | 3.32% | 3.46% | none | an array's place |
| `engine.blood:470`, `:471`, `:475`, the mana of a colour counted | 2.55% | 0.88% | 3.39% | none | left |
| `engine.blood:477`, a colour's figure appended to the list of its turn | 0.85% | 0.86% | 3.20% | 110 a colour | gone: a row's place |
| `engine.blood:465`, the total appended likewise | 0.85% | 0.65% | 0.58% | 110 | gone: a row's place |
| `engine.blood:462`, `:463`, `:468`, the points walked, the highest total | 0.44% | 0.56% | 0.64% | none | left |
| `record.blood:79`, `:80`, `count`: lands and mulligans in a map | 0.27% | 0.31% | 0.15% | once a number | an array's place |
| `engine.blood:500` to `:502`, a figure of the deck's own | 0.08% | 0.33% | 0.07% | none | an array's place |
| `engine.blood:454`, `:460`, `:484`, `:493`, the calls that deal, play and pay | 0.16% | 0.12% | 0.13% | | not of the record: inlined, told by the call's line |
| the other lines of the loop, none above 0.24% | 0.29% | 0.31% | 0.42% | the commander's turns: 11 or 12 | left, but the commander's list |
| `record.blood` without a line | 0.00% | 0.21% | 0.01% | | not told apart |
| the loop without a line | 0.60% | 0.65% | 1.00% | | not told apart |
| **Sets with places for keys, the row** | **2.73%** | **3.14%** | **2.26%** | | |
| `engine.blood:496`, is this a turn of `tapped_land_turns`: a map asked | 0.61% | 0.62% | 0.66% | none | gone: turns 1 and 2 are the array's |
| `engine.blood:497`, is the land dropped among the tapped | 0.05% | 0.08% | 0.06% | none | left: a zone of the game |
| `game.blood:149`, `:191`, `:198`, the tapped lands and rocks, the game's own zones | 2.06% | 2.44% | 1.54% | none after the first games | left: not of the record |
| the same file, no line | 0.01% | 0.00% | 0.00% | | left |
| **Sites under other rows** | | | | | |
| lookups, names: `engine.blood:502`, a figure found by its key | 0.00% | 2.33% | 0.00% | none | gone: walked in order |
| copies: `:465`, `:477`, `:502`, `:506`, into the lists and maps | 0.30% | 0.48% | 0.62% | the above | gone |
| JSON: `record.blood`, the writing itself, no line | 0.38% | 0.44% | 0.70% | | changed: gathered, then written |
| allocate and free; the loop's rest | 0.04% | 0.08% | 0.10% | | gone |
| **Of the record, all rows** | **8.77%** | **11.48%** | **14.06%** | | |

The row "sites under other rows" is not the whole of those rows: what is not of the record there is 20.58, 12.67 and 13.72% of lookups, 14.09, 15.29 and 10.33% of copies (0.80, 0.83 and 0.48% of them at the calls that deal and play) and 5.10, 5.80 and 8.87% of JSON, and nothing of the record is in payment, the shuffle, the sorts and the tables made. All rows, all samples: the raw file.

**Peak memory by the number of chunks**, 2026-12-29, medians of 5 runs a cell, each a fresh process under `/usr/bin/time -l`, the two binaries in turn on requests that the adapter built; maximum resident set size, MiB, `payment` and `records`. Raw, with the scripts, every run and its load: `chunks_peak_memory_payment_records_run1.txt` (100,000 games in all, 16:02 to 16:03, load 28 to 35) and `_run2.txt` (6,250 games a chunk, 16:20, load 22 to 23).

| Games | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| 100,000 in 1 chunk | 40.9 and 33.7 | 41.0 and 33.6 | 99.7 and 47.4 |
| 100,000 in 4 chunks | 30.3 and 19.6 | 24.2 and 19.6 | 72.2 and 35.5 |
| 100,000 in 16 chunks | 21.0 and 16.4 | 19.8 and 15.6 | 48.8 and 31.2 |
| 6,250 in 1 chunk | 5.5 and 3.8 | 5.5 and 3.8 | 11.1 and 4.3 |
| 25,000 in 4 chunks of 6,250 | 9.1 and 6.4 | 10.8 and 6.9 | 21.0 and 10.4 |
| 100,000 in 16 chunks of 6,250 | 19.9 and 16.8 | 19.8 and 16.3 | 52.1 and 31.4 |

Measured:

- `records` peaks lower than `payment` in every cell.
- Both binaries' peaks fall as 100,000 games are split into more chunks.
- At 6,250 games a chunk both rise with the number of chunks, by more than the length of the answer's text does (3.8, 3.8 and 11.0 MiB from 1 chunk to 16): `payment` by 14.4, 14.3 and 41.0 MiB, `records` by 13.0, 12.5 and 27.1.
- The gap between the two at 6,250 games a chunk is 1.7, 1.7 and 6.8 MiB with 1 chunk and 3.1, 3.5 and 20.7 with 16.

The cause was not measured. Peak resident memory does not tell memory that is not given back from the room a list or the answer's writer keeps, or from copies made for a moment. Candidates, inferred, each with arithmetic and no observation behind it:

- Narrower records. Counted from the types, 6,250 games take 8 bytes a figure in `payment` and a row of 122 bytes in `records`: 0.3, 0.3 and 2.2 MiB less, or 0.6, 0.6 and 3.1 if `payment`'s lists have room for 8,192 games.
- Lists that `payment` outgrew. If they double up to 8,192 places and those left behind stay resident, the gap with 1 chunk would be 1.6, 1.6 and 6.0 MiB, narrower records included. `records` makes its one list to size, up to 10,000 games.
- The answer's text. If its buffer doubles as it grows and the outgrown copies stay resident, it would add 2.3, 2.3 and 5.2 MiB from 1 chunk to 4 and 11.3, 11.3 and 26.0 from 1 to 16; `records` was measured at 2.6, 3.1 and 6.1, and at 13.0, 12.5 and 27.1. How the JSON writer grows was not looked at.

What would help settle it, a candidate for change 6 and not done: the bytes allocated by site at 1, 4 and 16 chunks, off the allocation counters, which would show whether a buffer doubles but not whether its outgrown copies stay resident; and the peak with the answer written into a buffer made to size, which tests that for the answer's text only.

**Two bytes or four a figure**, a trial once more with its output kept, since two bytes are what the limit of 65,535 mana comes from. The four-byte variant is no label: a copy of `engine-1b/` in a scratch folder with `u32` for `u16` in seven lines of `record.blood` and `engine.blood`, the refusal left as it is, built by the usual recipe with `--lto thin` (sha1 `0e1965a8`). `records` before, four bytes now, 20 pairs a deck with the control, 100,000 games in 16 chunks, 2026-12-29, 16:00 to 16:02, load 21 to 29; the answers are the same bytes. Raw, with the diff and the script: `trial_row_width_records_four_bytes_run1.txt` and `.json`.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | Instructions, change | Peak memory, change |
|---|---|---|---|---|---|---|
| anvil-chorus | 1.0431 (1.0175 to 1.0737) | 1.0195 (0.9903 to 1.0331) | within the noise | 1.0083 (0.9942 to 1.0530) | 1.0117 | 1.1529 (1.1193 to 1.1655) |
| zada-hedron-grinder | 1.0165 (0.9937 to 1.0304) | 0.9970 (0.9726 to 1.0114) | within the noise | 1.0089 (0.9902 to 1.0303) | 1.0130 | 1.1108 (1.0738 to 1.1698) |
| broodfire-hatchery | 1.0421 (1.0191 to 1.0545) | 0.9993 (0.9850 to 1.0127) | loss | 1.0414 (0.9953 to 1.0730) | 1.0240 | 1.0591 (1.0435 to 1.0632) |

Four bytes are not free: 6 to 15% more peak memory on every deck, 1.2 to 2.4% more instructions, and a loss in cycles on broodfire-hatchery. In CPU time no deck shows a difference. So the limit could be lifted in a later change at about that price; the source is as it was.

**What was left as it is**: the points of a turn, whose pools and hands have no size known when the tables are read (`scratch.blood`, change 3), and the game's sets of tapped permanents, which are zones and not records. Payment and the lookups are untouched.

**Allocations a game**, from an instrumented build and not from the two binaries timed: the method, request and counters of the changes before, `--lto thin` on both sides, n = 1 (counts), 15:34, load 29. It gave stage 1's answer byte for byte. Raw, with the script: `allocations_records_5ba75ad1_run1.txt`; before: `allocations_payment_11f21cb3_run1.txt`. The counters stand around a chunk's games: the writing of the answer is in neither side.

| Deck | Allocations, before and now | Bytes, before and now | Buffer copies, before and now |
|---|---|---|---|
| anvil-chorus | 0.24 and 0.20 | 486 and 167 | 0.0 and 0.0 |
| zada-hedron-grinder | 0.26 and 0.21 | 488 and 168 | 0.0 and 0.0 |
| broodfire-hatchery | 0.35 and 0.22 | 1,329 and 169 | 0.0 and 0.0 |

**Whether a game after the first allocates**: for the record, no game does, in a run of up to 10,000 games. The aim is still not reached to the letter: a few hundred of 99,984 later games allocate for two other reasons, both older than this change. Counted around each game in another instrumented build, whose answer is stage 1's byte for byte; n = 1 (counts), 15:34, load 29. Raw, with the scripts: `allocations_by_game_records_5ba75ad1_run1.txt`.

| Allocations in 100,000 games | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Before and after the games, inside the counters: tables, ids, the record's lists; the answer's writing is outside them | 13,440 | 13,456 | 15,072 |
| In the 16 first games | 1,218 | 1,401 | 1,316 |
| In the later games, the record (`payment`: 3,696, 3,697 and 10,736) | 0 | 0 | 0 |
| In the later games, a card's cost when a game first reads it | 4,662, in 247 games | 5,616, in 254 | 5,347, in 245 |
| In the later games, all else: inferred, kept lists that grow past what they held; not told apart | 255, in 112 games | 249, in 123 | 352, in 168 |
| All | 19,575 | 20,722 | 22,087 |

"All" is 16 more than the table above: this build's own count, one list a chunk. A card's cost is priced when a game first reads it, as in Python, so that a fault no game reaches refuses nothing: those allocations belong to that rule.

**What could differ once a key is a place.** Lines are those of `engine-1b/` with this change; Python's of `mana_engine_lib.py`. The last column: the changes, each of one place unless it says two, that a test of `test_record_arrays.py` catches, each at an assertion of the test's own: a figure written out by hand, or stage 1's bytes, held against the answer before the adapter or Python look at it. Where the program stops or refuses, the exit code fails the assertion. Raw: `mutations_records_5ba75ad1_run3.txt`. (Runs 1 and 2 were made on the tests' first form, in which the adapter's check or the comparison with Python often spoke first.)

| Hazard, site | Python | `records` | A change that its test catches |
|---|---|---|---|
| Not reset between games: `engine.blood:469`, `:470` | `commander_turn` and `curve_out` set anew (`:1750`) | a new `Row`, the colours past the deck's at 0; `curve_out` set anew | the commander's turn of the game before; the curve-out of the game before; its highest total or colour |
| Not reset between turns or colours: `:475`, `:482` | `max` of the turn's points alone | started at 0 | the highest of the colour before. That of the turn before: no game tells, below |
| Not reset between chunks: `:462` | a new record each run (`:1742`) | the same | two places, since each run makes its own and nothing outlives it: the records of the chunk before kept in `main.blood` |
| The answer's one list, filled again: `record.blood:158`, `:182` | a list a figure | emptied before each | not emptied between turns, before the commander's |
| Off by one, turns 1 and 10: `engine.blood:473` | the key is the turn | the place is `t - 1` | `t % 10` for every figure and for the total, a colour, its zeros, the commander, a castable spell, the deck's own figure; the commander's turn one less; `t`: the array's bound stops the program (exit 101, `engine.blood:479`) |
| The keys written: `record.blood:181`, `:194` | as counted | from 1 | from 0, lists and counts; turn 1 or turn 10 not written |
| Turns 1 and 2 of the tapped drop: `engine.blood:511` | `t in` the dictionary (`:1767`) | `turn` below the array's length | the two exchanged; turn 1 alone; two places, for one alone meets the bound: turn 3 counted with turn 2; turn 3 too: the bound (exit 101, `:513`) |
| Turns 1 to 4 of the curve-out: `:510` | the same line | the same | to turn 3, to turn 5 |
| A number at itself: `:467`, `:468`; `record.blood:133` | any number is a key | 0 to 7: a hand is 7 cards and mulligans are 2 at most, held by an assertion (`:107`) | seven lands with six, none with one, two mulligans with one |
| A figure the deck lacks: `:515` | the deck's figures alone (`:1770`) | the same, a list | one added; the first alone |
| A figure's threshold: `:516` | at least | the same | more than |
| A colour the deck lacks: `record.blood:151` | the deck's colours alone | places past them are kept at 0 and not written | written: exit 101, the bound of the deck's colours |
| A colour's place: `engine.blood:492`, `:493`, `record.blood:154` | by letter | by its place among the deck's | another's place, three edits (broodfire-hatchery: five colours); what is there counted as missing |
| A highest that went by order: `:477`, `:490` | `max` | the same, folded | the last point's, where it has less; the first point's; the first point's with any mana, where one with none stands before it and one with more after: total and colour each. The first of a colour takes two places, since a loop knows no first |
| A first that went by order: `:497`, `:507`; `record.blood:160` | the first turn, then kept; no entry where there is none | the same, 0 for none | the last turn; counted on the first alone; 0 written |
| The order of the keys: `record.blood:135`, `:204` | a `Counter`'s: as each number first came | `met` holds that order | last first; ascending, two places, since the loop walks the numbers met; the place for the number |
| The order of the deck's figures: `record.blood:91` | as declared | the same | turned round; by name |
| A count too large for its type: `engine.blood:479`, `:492` | no limit | two bytes, and a decklist of more mana refused (`record.blood:83`, `tables.blood:70`) at the start of each run of the simulation, one a chunk in the mode "chunk" and one a game in "per_game": the timer lines of "per_game" chunks of no games before it come first, and a request in "per_game" that plays no game is not refused. Named after a land without an entry, a card without a type line and more than 256 names, and before what a game meets. The cast itself, `.to_u16()`, cuts without a word | one byte, total and colour; no refusal; one mana late or early (what must be played is refused); one card's mana for all copies'; cards beside the decklist counted (the same). Where it is asked: once for the request, before its first chunk; not for a chunk of no games; before Python's own faults or the count of names |
| A list made for more games than there are: `record.blood:93` | grows as played | made for the run's games, 10,000 at most | made for as many as the request says, 2^60 (exit 101 for exit 2); games past 10,000 dropped |

Counts of games stay in eight bytes, as before. **No index of a record can be past its array**: `turn` is 0 to 9; a colour's place is below the length of the deck's colours, which `ManaDeck.of` holds to a sub-list of WUBRG (`engine.blood:79`) and `record.blood:106` asserts; lands in hand and mulligans as in the table. So no refusal was needed for an index; the one added is for the width.

Two edits more, expected to be told by none and told by none: the highest total, or a colour's, started from the turn before. In this port no permanent leaves the battlefield, so a turn's first point has all the mana that any point of the turn before had, and the highest never falls. None of the three assertions in `Record.new` can be made to fail by a request; an array of another length is another type and does not build.

The builds, 15:34, load 28, each from a copy of the source in a folder of its own; raw, with the script and the sha1 of each source file: `builds_records_5ba75ad1_run1.txt`. `--lto thin`, output name `mana-engine`: `5ba75ad1`, 648,280 bytes, twice with the usual build cache and once with one empty at the start.

No profile of `records` was taken.

### Correctness runs of change 5

n = 1 each, 2026-12-29, the binary `5ba75ad1`. Each raw file starts with its command. The mutations and the 15:36 runs ran beside the parity run, and the second run of the mutations beside the quick run; no conclusion rests on their times. All but the last two rows' runs ended before the benchmark began.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `test_same_records.py`, 100,000 games a deck, 15:34 to 15:35 | 3 passed; every answer the same bytes, in one request and in a request a chunk | 14.03 s | 30 before, 33 after | `same_records_5ba75ad1_run1.txt`; `-k "[records"` |
| Full parity, `test_parity.py`, 100,000 games a deck, 15:35 to 15:38 | 4 passed, every test of the file that runs a binary | 223.91 s | 29 before, 33 after | `parity_867d9008_5ba75ad1_run1.txt`; `-k records` |
| Refusal cases, cards by number, storage between games, paying, record in arrays, shadow run, seeded, wire and the table of the binaries, `-k "[records or records]"`, the tests' own few games, 15:36 | 210 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 4.22 s | 32 before, 33 after | `refusals_5ba75ad1_run2.txt` |
| The same with `-k "[records"`, 15:35, which leaves out the six seeded tests, whose label stands last | 204 passed | 4.46 s | 33 before, 31 after | `refusals_5ba75ad1_run1.txt` |
| Quick, every test file, all six binaries, parity and same records at 320 games a deck, 15:39 to 15:42 | 1,502 passed | 177.36 s | 31 before, 25 after | `quick_all_labels_5ba75ad1_run1.txt` |
| Mutations, 15:35 to 15:39: 59 edits, 56 of one place and 3 of two, each against one named test; and two that no test is expected to tell, against every test of the file | the 59 all caught, on the tests' first form: 36 by a comparison (17 of them the one with Python's record, in `test_refusals.py`), 19 by the adapter's check of a record, 4 by the binary (two bounds, two refusals of what must be played). Superseded by run 3 | 246 s | 29 before, 31 after | `mutations_records_5ba75ad1_run1.txt` |
| The 19 again, 15:40, against the answers' bytes | 16 fail there too. The other three, the two of the curve-out and the first figure alone, change nothing in those decks' few games | 10 s | 28 before, 29 after | `mutations_records_5ba75ad1_run2.txt` |
| Which tests a label picks, `--collect-only`, 15:36 | before the review's fixes: 217 of 1,502 for each of the six labels with `-k "[LABEL or LABEL]"`; 238 with `-k records`: 21 tests of other labels or of none have "records" in their name | | | `collected_by_label_run8.txt`; `_run7.txt`: with the bracket before the label alone |
| Quick again, 15:49 to 15:52 | 1,502 passed | 183.01 s | 30 | not kept |
| `test_record_arrays.py` in its first form, all six binaries | 150 passed | 8.23 to 8.41 s | not noted | not kept |

After the first review round, which changed tests and documents and not the source, the same binary:

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Mutations, 16:10 to 16:16: 69 runs of 64 distinct edits, 60 of one place and 4 of two, each against one named test and against the whole file; and the two that no test is expected to tell | the 64 all caught, each at an assertion of the test's own; each of the file's 40 `assert`s is where a case stops under one of them at least (the list ends the file). The raw file's "68 of 71 caught; expected: 69" (its line 611): the last point's total was run twice, against a test where that point is the highest, which passes (line 422, "1 passed": no miss), and against the test for it, which fails (line 435). The two are told by none | 365 s | 42 before, 48 after | `mutations_records_5ba75ad1_run3.txt` |
| The refusal cases and the rest as above, `-k "[records or records]"`, 16:17 | 220 passed | 4.56 s | 48 | `refusals_5ba75ad1_run3.txt` |
| `test_record_arrays.py`, all six binaries, 16:17 | 210 passed | 12.15 s | 45 to 46 | `record_arrays_all_labels_5ba75ad1_run1.txt` |
| Quick, every test file, all six binaries, parity and same records at 320 games a deck, 16:17 to 16:20 | 1,562 passed | 169.79 s | 46 before, 23 after | `quick_all_labels_5ba75ad1_run2.txt` |
| Which tests a label picks, 16:17 | 227 of 1,562 for each label with `-k "[LABEL or LABEL]"`; 248 with `-k records` | | | `collected_by_label_run9.txt` |
| The mana that each decklist's cards make together, every copy counted: the entries of the adapter's table of what a card makes, summed over the decklist | anvil-chorus 42, zada-hedron-grinder 36, broodfire-hatchery 42 | | | `decklists_mana_run1.txt` |
| Quick again, 16:22 to 16:25 | 1,562 passed | 194.62 s | 18 before | not kept |

After the second round, which changed tests and documents alone, the same binary:

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Mutations, 16:31 to 16:32: where too much mana is refused, on the cases added for both modes; 10 runs of 7 distinct edits, 3 of them new and 4 of run 3 | all caught, each at an assertion of the test named; each `assert` that a case was added to, or that now reads the timer line, is where a case stops | 79 s | 44 before, 38 after | `mutations_records_5ba75ad1_run4.txt` |
| The refusal cases and the rest as above, `-k "[records or records]"`, 16:31 | 225 passed | 6.43 s | 44 to 45 | `refusals_5ba75ad1_run4.txt` |
| `test_record_arrays.py`, all six binaries, 16:38 | 240 passed | 28.25 s | 42 after | not kept |
| Quick, every test file, all six binaries, parity and same records at 320 games a deck, 16:32 to 16:37 | 1,592 passed | 304.19 s | 38 before, 43 after | `quick_all_labels_5ba75ad1_run3.txt` |
| Which tests a label picks, 16:31 | 232 of 1,592 for each label with `-k "[LABEL or LABEL]"`; 253 with `-k records` | | | `collected_by_label_run10.txt` |
| Rebuild from the commit, shortly before 16:42 (start not noted): `engine-1b/` of `f0bda3a8` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `5ba75ad1986f2f221e198b71cdb1a279a6668eba`, the one measured; the entry's commit is then written in | | 25 at 16:42 | not kept |

No coverage run: of the Python measured, only a new entry of the table in `adapter/run.py` changed.

### One-off measurements of change 5

2026-12-29, 15:00 to 15:25, load 5 to 32, on trial sources, each beside `payment` or one another in turn on the benchmark's requests; every answer the same bytes. Raw output not kept; they chose the layout, and no figure of a table above rests on them. The change in cycles, in the order anvil-chorus, zada-hedron-grinder, broodfire-hatchery.

| What | Result |
|---|---|
| Rows of eight-byte figures, written number by number, n = 7 and n = 9 | against `payment` 0.98, 0.92 to 0.97, 1.00 to 1.02 |
| Rows of one-byte figures, written number by number, two layouts, n = 9, one of them twice | 0.94 to 0.955, 0.90 to 0.94, 0.95 to 0.965 |
| The same, each of the answer's lists gathered first and written whole, n = 9 | 0.92, 0.90, 0.91 |
| That with figures of two, four and eight bytes, against one byte, n = 15 | 1.00, 1.03, 1.01; 1.04 to 1.05; 1.07, 1.08, 1.15. Two bytes were taken: one would refuse a decklist of 256 mana, which a request can hold |
| A colour's mana counted five at once off a table of the mana's bits, n = 9 | broodfire-hatchery 0.88 against `payment`, the other two 1 to 2% worse than without: not taken |
| `write_lists` as a function with a closure, not inlined and inlined, against the loops written out, n = 15 | 1.01, 1.02, 1.01; 1.00, 1.00, 0.98 |
| 65,536 mana with the refusal left out (the mutant "width: not refused"), one game | every turn's total 0 |

### Change 6, threads: `threads`

**Kept.** The owner's rule for this change (2026-12-29, the plan's Decisions, item 3): it is judged on the whole request, and kept "if one process with 16 threads beats today's 16 processes on wall time or peak memory on at least one deck and loses on none, and the binary at one thread does not lose on cycles"; gain and loss are read as for every change, by the interval of the median paired ratio against the control's. Against it:

- **Wall time: a gain on all three decks**, 63 to 67% less (2.7 to 3.0 times as fast).
- **Memory: a conditional gain on two decks by resident size, everything else undecided**, on the benchmark's request. By resident size the one process holds an estimated 22 and 24% less (the median pair; the weak ends of the intervals are 15 and 18%) than the 16 held at once on anvil-chorus and zada-hedron-grinder. That is not guaranteed: what the 16 held is estimated from below, and the estimate is a lower bound only if no living process's size fell by more than 48 KiB between two of its readings. The upper bound is sound: against it the one process holds 50% less (48 to 53) and 53% less (48 to 59), medians with their intervals; the gain is that at most. On broodfire-hatchery, and on every deck by footprint, which leaves out the pages that processes share, nothing is decided. How that is known: Memory held at once, below.
- **No loss shown on either**, on any deck. For memory that is less than "no loss": where it is not decided, the measurements leave room for one.
- **On one thread** the binary is within the noise on cycles on all three decks.

Read with the memory verdict:

- Against the largest of the 16 processes alone, the one process takes 5.5 to 7.5 times as much at 100,000 games, and 9.7, 9.7 and 11.3 times at 400,000 (`compare_layouts_memory_400000_records_threads_run2.json`). No single process grew smaller; what fell, where a gain is shown, is the estimate of what the 16 held together, and that only under its condition: no living process's size falling by more than 48 KiB between two readings.
- At 400,000 games nothing is decided, by either measure, on any deck.
- Which measure answers "how much memory does the layout need": the footprint, with the shared pages, just under 1 MiB, added once on either layout. The resident sizes of 16 processes count them 16 times. So the conditional gain by resident size is in part a matter of how it counts.

**Changed by the review of 2026-12-29.** The verdict on memory first rested on the sum of the 16 processes' peaks, called "at most what they held at once" and read as if it were what they held. It is an upper bound: a process that has ended holds nothing while another peaks. A figure below an upper bound proves no gain. Runs 1 and 2 of `compare_layouts` carry that reading in their text (`method`) and their `verdict` on `peak_bytes`; the files stay as they were written, and the script now gives no verdict on that figure.

**Changed again by its second round, the same day.** The lower bound that took its place, "at least 40, 27 and 41% less", was not one, for two reasons, and is withdrawn. It counted processes that had ended, whose resident size macOS goes on telling until their parent asks for their end. And it took a process to have held, between two readings, the less of the two, which a size that dips between them breaks. Both were then looked at on this machine (Memory held at once). Run 1 of the two `compare_layouts_memory` files carries those figures in `held_least_bytes`, `sampled` and `memory_verdict`; their "at most" stands.

**And its wording by the third round.** The figure that replaced it was called a lower bound without its condition. It is an estimate, and a lower bound only under that condition (Memory held at once). The figures are the same. Run 2 of the two `compare_layouts_memory` files still says "a lower bound", without the condition, in its text (`method`); the files stay as they were written.

`engine-1b/`: the source of `records` with the request's chunks played on `BLOOD_THREADS` threads (`main.blood`, all of the schedule) and what a run reads of the decklist and the card data made once a request (`Board` in `engine.blood`). `records` (binary `5ba75ad1`) before, `threads` (binary `acf305fb`) now, both `--lto thin`; `threads` has no commit yet in the raw files ("PENDING"): the sha1 ties it to its source.

**The schedule** (`main.blood`), in short; the contract is in `adapter/wire.py`, "The binary's side":

- `BLOOD_THREADS`, 1 to 64, 1 where it is not set, anything else refused. One chunk is one task in both modes, so in "per_game" a chunk's games are played one after another by one thread.
- On one thread: a plain loop, as in `records`, without a pool. On several: `std.tasks.for_n_bounded`, whose results come back in the chunks' order, whichever ended first.
- A chunk's thread plays it, writes its records as text and drops them. What waits for the join is that text, a piece a chunk; the pieces are written to stdout one after another and never joined.
- After the join the results are gone through from the lowest chunk: its timer line, its text; at the first refusal, the message, and nothing after it.
- **`Board`, an abstraction that this change adds** and the plan's table of them does not name (`engine.blood`; made by `ManaEngine.board`): the tables that a run reads of the decklist and the card data. One is made a request, and every chunk reads it. Before, each run of the simulation made its own.
- What the chunks share, they read (`Playing`). What a chunk changes (its dealer, its two memos of costs, its lists, its record, its writer) is made in `play` or in `run_simulation` for it alone.

**One core**: `compare_stages_records_threads_run2.json`, 2026-12-29, 17:17 to 17:19, load 8 at the start; 100,000 games a deck in 16 chunks, one process on one thread each (`BLOOD_THREADS=1`), n = 30 pairs of each kind a deck, after a warm-up.

| Deck | Cycles, change | Cycles, control | Verdict | CPU, change | CPU, control | Verdict | Load |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.9955 (0.9853 to 1.0171) | 1.0064 (0.9940 to 1.0297) | within the noise | 0.9994 (0.9805 to 1.0073) | 1.0045 (0.9958 to 1.0224) | within the noise | 7 to 8, median 8 |
| zada-hedron-grinder | 0.9778 (0.9379 to 0.9933) | 1.0046 (0.9742 to 1.0228) | within the noise | 0.9699 (0.9404 to 0.9920) | 1.0036 (0.9697 to 1.0261) | within the noise | 7 to 8, median 7 |
| broodfire-hatchery | 0.9861 (0.9802 to 0.9990) | 0.9933 (0.9850 to 1.0083) | within the noise | 0.9881 (0.9748 to 0.9976) | 0.9924 (0.9813 to 1.0107) | within the noise | 7 to 9, median 8 |

The other figures, before and now: medians of the 30 samples of each side.

| Deck | Cycles, billion | CPU | Wall | Wall, change | Wall, control | Peak memory | Peak memory, change | Instructions, billion | Instructions, change |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | 0.98 and 0.98 | 0.24 and 0.24 s | 0.25 and 0.25 s | 0.9958 (0.9796 to 1.0113) | 1.0051 (0.9943 to 1.0337) | 15.5 and 9.3 MiB | 0.6037 (0.5769 to 0.6307) | 4.03 and 4.02 | 0.9973 (0.9967 to 0.9977) |
| zada-hedron-grinder | 0.81 and 0.79 | 0.20 and 0.19 s | 0.21 and 0.20 s | 0.9649 (0.9249 to 0.9923) | 0.9974 (0.9646 to 1.0306) | 15.6 and 9.2 MiB | 0.5819 (0.5547 to 0.6225) | 3.50 and 3.49 | 0.9966 (0.9958 to 0.9974) |
| broodfire-hatchery | 1.24 and 1.24 | 0.30 and 0.30 s | 0.32 and 0.32 s | 0.9822 (0.9719 to 0.9959) | 0.9896 (0.9709 to 1.0098) | 31.2 and 17.2 MiB | 0.5507 (0.5413 to 0.5635) | 4.61 and 4.59 | 0.9962 (0.9957 to 0.9967) |

- Every answer has stage 1's bytes. Zada-hedron-grinder's cycles, 0.9778 (0.9379 to 0.9933), lie below 1 and overlap the control's: no gain is claimed.
- Peak memory falls on one thread too, by 31 to 45% over two runs: 40, 42 and 45% here, 31, 38 and 44% in `memory_threads_acf305fb_run1.txt` (below). What changed there is that a chunk's text is a piece of its own, let go of only once it is written, where `records` adds every chunk to one buffer. That this is the cause is inferred.
- **Not explained**: anvil-chorus on one thread peaks at 8.5, 9.3 and 10.7 MiB in the three tables of this section that hold it (the thread counts, this one, the chunks). The binary and the request are the same; the scripts that start it differ.

**The timers' boundary moved: an accepted departure from the plan.** The plan has the tables built inside a chunk's timer. In `threads` the land checks and the tables (`Board`) are made once a request, before the first chunk's clock starts, and are in no chunk's `loop_ns`. The owner accepted it on 2026-12-29 (the plan's Decisions, item 4); nothing is rebuilt. Its size, once a request: 70, 66 and 82 microseconds (anvil-chorus, zada-hedron-grinder, broodfire-hatchery; medians of 200 processes, 57 to 198 at the ends, load 7: `memory_threads_acf305fb_run1.txt`, part 2). `records` makes them in each of the 16 chunks, inside the timers. So the 16 lines of `threads` leave out what is about 1.1, 1.1 and 1.3 ms of those of `records` (16 times the figure above, not timed in `records` itself), 0.5, 0.6 and 0.4% of a request on one thread.

| Reads `loop_ns`, so leaves that work out for `threads` | Reads the whole process, so counts it |
|---|---|
| `compare.py`: "loop, one core" (`loop_one_core`), against Python and against the first label | `compare.py`: "engine, one core" CPU, which for Blood is that of its whole process; "end to end", wall and CPU; "parallel" and "one process", wall and CPU; every peak |
| the timer lines on stderr themselves | `compare_stages.py`: cycles, instructions, CPU, wall, peak memory |
| `tests/test_chunk_schedule.py`, whether chunks overlap | `compare_layouts.py`: wall, CPU, memory, the adapter's time, the whole |

No time, memory figure or ratio in the tables of change 6 reads `loop_ns`; the count of chunks at once and one of the one-off measurements do. The final run's "loop, one core" will.

**One process against 16**: `compare_layouts_records_threads_run2.json` (`bench/compare_layouts.py`), the same day, 17:19 to 17:21, load 6 to 7; the same request. Before: 16 processes of `records`, a chunk of 6,250 games each, started by 16 threads of one Python process, as `compare.py` plays Blood in parallel. (The exporter's own layout today is another: 16 Python processes of `multiprocessing`, 6,250 games each.) Now: one process of `threads` on 16 threads. n = 30 pairs a deck and as many of the control (before against before), alternating. Each ratio is the median of the paired ratios with its 95% interval.

| What | Deck | 16 processes and one | Change | Control | Verdict |
|---|---|---|---|---|---|
| **Wall, the binaries** | anvil-chorus | 75 and 28 ms | 0.3716 (0.3511 to 0.4118) | 1.0061 (0.9608 to 1.0443) | gain |
| **Wall, the binaries** | zada-hedron-grinder | 72 and 26 ms | 0.3585 (0.3409 to 0.3855) | 1.0110 (0.9741 to 1.0242) | gain |
| **Wall, the binaries** | broodfire-hatchery | 126 and 41 ms | 0.3322 (0.3150 to 0.3502) | 0.9864 (0.9478 to 1.0581) | gain |
| Peak memory: the sum of 16 (an upper bound of what they held at once), and the one | anvil-chorus | 60.4 and 21.2 MiB | 0.3512 (0.3469 to 0.3583) | 0.9992 (0.9985 to 1.0009) | none: an upper bound |
| Peak memory: the sum of 16 (an upper bound of what they held at once), and the one | zada-hedron-grinder | 60.5 and 21.1 MiB | 0.3497 (0.3448 to 0.3541) | 0.9996 (0.9972 to 1.0012) | none: an upper bound |
| Peak memory: the sum of 16 (an upper bound of what they held at once), and the one | broodfire-hatchery | 68.8 and 33.0 MiB | 0.4780 (0.4695 to 0.4868) | 1.0007 (0.9990 to 1.0026) | none: an upper bound |
| Peak memory: the largest of 16, and the one | anvil-chorus | 3.9 and 21.2 MiB | 5.5172 (5.4280 to 5.6069) | 1.0000 (0.9939 to 1.0000) | not judged |
| Peak memory: the largest of 16, and the one | zada-hedron-grinder | 3.9 and 21.1 MiB | 5.4990 (5.3923 to 5.5657) | 1.0000 (0.9959 to 1.0040) | not judged |
| Peak memory: the largest of 16, and the one | broodfire-hatchery | 4.4 and 33.0 MiB | 7.5240 (7.4014 to 7.6607) | 1.0000 (1.0000 to 1.0036) | not judged |
| CPU, the binaries, summed | anvil-chorus | 0.265 and 0.240 s | 0.9074 (0.8811 to 0.9147) | 1.0107 (0.9993 to 1.0246) | not judged |
| CPU, the binaries, summed | zada-hedron-grinder | 0.222 and 0.198 s | 0.8857 (0.8737 to 0.8967) | 1.0092 (0.9864 to 1.0249) | not judged |
| CPU, the binaries, summed | broodfire-hatchery | 0.329 and 0.305 s | 0.9200 (0.8973 to 0.9341) | 0.9945 (0.9741 to 1.0113) | not judged |
| Adapter: requests built and encoded | anvil-chorus | 6.6 and 0.4 ms | 0.0562 (0.0544 to 0.0593) | 1.0047 (0.9901 to 1.0217) | not judged |
| Adapter: requests built and encoded | zada-hedron-grinder | 6.4 and 0.4 ms | 0.0570 (0.0547 to 0.0577) | 0.9892 (0.9565 to 1.0226) | not judged |
| Adapter: requests built and encoded | broodfire-hatchery | 15.2 and 0.5 ms | 0.0303 (0.0288 to 0.0316) | 1.0747 (0.9988 to 1.5564) | not judged |
| Adapter: answers decoded, checked, merged | anvil-chorus | 70 and 68 ms | 0.9803 (0.9560 to 1.0012) | 0.9966 (0.9772 to 1.0071) | not judged |
| Adapter: answers decoded, checked, merged | zada-hedron-grinder | 70 and 69 ms | 0.9909 (0.9521 to 1.0191) | 1.0098 (0.9707 to 1.0286) | not judged |
| Adapter: answers decoded, checked, merged | broodfire-hatchery | 222 and 209 ms | 0.9459 (0.9141 to 0.9575) | 1.0092 (0.9787 to 1.0560) | not judged |
| The whole, adapter included | anvil-chorus | 152 and 97 ms | 0.6351 (0.6196 to 0.6457) | 0.9970 (0.9626 to 1.0477) | not judged |
| The whole, adapter included | zada-hedron-grinder | 150 and 96 ms | 0.6470 (0.6231 to 0.6527) | 1.0133 (0.9759 to 1.0261) | not judged |
| The whole, adapter included | broodfire-hatchery | 364 and 249 ms | 0.6870 (0.6739 to 0.6932) | 1.0195 (0.9941 to 1.0592) | not judged |

- **What the wall time holds**: from before Python makes its pool of threads (16, or one for the one process) until that pool is gone, on both sides: the pool made, each binary started, its request written, its answer read, its end waited for, the pool taken down. The adapter's two rows are its own time, before and after; the whole is all three.
- The adapter reads and checks the answer after the clock of the binaries: 68, 69 and 209 ms, now two and a half to five times what the binary takes, and hardly changed (5% less on broodfire-hatchery). The request, built and encoded once and not 16 times, takes 0.4 to 0.5 ms and not 6 to 15.
- Where the wall time went was not measured. Inferred: starting 16 processes and reading 16 pipes from one Python process.

**Memory held at once**, between an upper bound and an estimate from below, by two measures. `compare_layouts.py --memory`, 2026-12-29, the same request and pairs, n = 30 pairs a deck and as many of the control, alternating.

- **Resident size**: the pages a process has in memory. A page that several share, of the binary or of the system's libraries, counts in each.
- **Footprint**, macOS's: a process's own pages, compressed ones and page tables too. Shared pages count in none. For one of the 16 it is 0.84 MiB less than the resident size (median of the highest of each), for the one process 0.84 to 0.95.
- **At most**: each process is taken to hold its highest from before it is started until its end is known; the largest sum over processes that were there together.
- **At least, an estimate**, a lower bound only under the condition below: a sampler, a process of its own, reads every process of the binary, over and over (`bench/held_memory.py`; macOS's `proc_pid_rusage`). Between two sweeps, each process that the later one finds alive counts with what the earlier one read, less 48 KiB. The most over all pairs of sweeps, or the highest of the largest process where that is more.
- **One process**: its own highest, both measures exact: the system's count at its end.
- **The rule**, that of every verdict here, one bound at a time. Less, under the same condition: the interval of the one process against "at least" lies wholly below 1 and below the control's. More: against "at most", wholly above both. Else: not decided by these measurements.

**The condition**: no living process's size falls by more than 48 KiB between two of its readings. The 16 cannot be read at one instant, and what happens between two readings is not seen, so it is observed and cannot be shown. Two processes that hold 10 and 1 MiB in turn, 11 together at every moment, could both be read at 10, twice: 19.91 for a true 11. What speaks for it, on this machine:

- **A process that has ended is told as if it held its memory.** One real child, not asked for yet: resident size as before, 110.5 MB, footprint 0, its exit time set (`ended_processes_threads_run1.txt`). In 10 rounds a deck beside a sampler 4 to 9% of the readings were of such processes (`_run2.txt`). They are left out now, by the exit time. (Both files are reruns of 19:54, after the memory runs below, with the scripts that they print. The first runs, before `bench/held_memory.py` was changed, are what led to the change; their output was not kept. The files' second line, "before bench/held_memory.py was changed", is true of those and not of the reruns. The sampler of the second, `watch.py`, is the script's own; the processes were played by `compare_layouts.py` as changed.)
- **A living process's size does fall, by 48 KiB at most, but for its start and its end.** Each of the 16 chunks alone, 3 rounds, at 100,000 and 400,000 games: 288 processes, 10,306,508 readings, one every microsecond or so in the median, 3 to 18% of the time in gaps over 50 us (`size_falls_records_run1.txt`, the readings beside it; also made at 19:54, a rerun, through `held_memory.py` as changed; a first run before the change, with another limit for the start, was not kept). While a process is started it can fall by 608 KiB, before it has held 1 MiB; it counts from there on. In its last reading of all one fell by 1.5 MiB.
- **At its end** the system takes the memory back before it says that the process has ended. The two runs below hold six such falls, 1.0 to 8.2 MiB, each in the last reading of its process alive (`size_falls_in_memory_runs_run1.txt`).
- **Each sample's own readings are held against the condition.** Where they break it the sampler's figure is left out, and the largest process's highest stands alone: 6 of the 744 samples.
- **A sweep that does not come can raise the estimate**, by hiding such a fall. Without sweep 454 of anvil-chorus's sample 45 at 100,000 games, the one that saw a process end, the resident estimate of that sample is 37.375 MiB and not 3.8125 (found by a reviewer, made again from the kept readings; samples and sweeps counted from 0).

**Every figure can be made again**: each reading (time, process, both sizes, ended or not) is kept, a file a deck, `..._run2_sweeps_DECK.json.xz`, 8.6 MB in all. `bench/recompute_memory.py` makes the bounds, intervals and verdicts from them and stops at one that differs; none did (`recompute_memory_run1.txt`, `recompute_memory_400000_run1.txt`; both were made before the script printed the condition, so they say "at least" and "less" without it).

The benchmark's request, 100,000 games, `compare_layouts_memory_records_threads_run2.json`, 19:43 to 19:45, load 18 to 33. MiB, medians; ratios one process over 16:

| Deck | Measure | One process | 16, at least (estimate) | 16, at most | One against at least | Control | One against at most | Control | Reading |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | resident | 22.3 | 28.4 | 45.2 | 0.7845 (0.7243 to 0.8460) | 1.0547 (0.9839 to 1.1886) | 0.5036 (0.4670 to 0.5170) | 0.9996 (0.9379 to 1.0690) | less |
| anvil-chorus | footprint | 21.3 | 21.3 | 35.1 | 0.9837 (0.9142 to 1.0932) | 1.0515 (0.9785 to 1.1796) | 0.6222 (0.5765 to 0.6383) | 0.9995 (0.9382 to 1.0692) | not decided by these measurements |
| zada-hedron-grinder | resident | 21.7 | 28.9 | 47.2 | 0.7608 (0.6733 to 0.8207) | 0.9408 (0.8840 to 1.0090) | 0.4733 (0.4084 to 0.5213) | 1.0055 (0.9952 to 1.0854) | less |
| zada-hedron-grinder | footprint | 20.8 | 21.8 | 36.6 | 0.9572 (0.8474 to 1.0349) | 0.9404 (0.8858 to 1.0064) | 0.5837 (0.5008 to 0.6415) | 1.0074 (0.9933 to 1.0823) | not decided by these measurements |
| broodfire-hatchery | resident | 33.5 | 35.7 | 47.5 | 0.9323 (0.8712 to 1.0036) | 0.9594 (0.8820 to 1.0859) | 0.6745 (0.6373 to 0.7061) | 0.9637 (0.9054 to 1.0035) | not decided by these measurements |
| broodfire-hatchery | footprint | 32.5 | 28.1 | 38.3 | 1.1545 (1.0920 to 1.2491) | 0.9623 (0.8796 to 1.0701) | 0.8133 (0.7697 to 0.8545) | 0.9625 (0.9056 to 1.0051) | not decided by these measurements |

The same with 400,000 games, `compare_layouts_memory_400000_records_threads_run2.json`, 19:45 to 19:53, load 28 to 36:

| Deck | Measure | One process | 16, at least (estimate) | 16, at most | One against at least | Control | One against at most | Control | Reading |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | resident | 95.8 | 99.0 | 143.1 | 0.9878 (0.9014 to 1.1032) | 1.0419 (0.9923 to 1.0768) | 0.6774 (0.6440 to 0.7320) | 1.0057 (0.9681 to 1.0493) | not decided by these measurements |
| anvil-chorus | footprint | 94.9 | 87.7 | 130.4 | 1.1085 (1.0117 to 1.2404) | 1.0438 (0.9979 to 1.0839) | 0.7358 (0.6995 to 0.7950) | 1.0061 (0.9681 to 1.0503) | not decided by these measurements |
| zada-hedron-grinder | resident | 96.0 | 99.1 | 145.0 | 0.9600 (0.9109 to 1.1157) | 0.9729 (0.8757 to 1.1429) | 0.6607 (0.6447 to 0.7331) | 0.9991 (0.9133 to 1.0780) | not decided by these measurements |
| zada-hedron-grinder | footprint | 95.1 | 87.1 | 132.0 | 1.0798 (1.0169 to 1.2456) | 0.9660 (0.8714 to 1.1476) | 0.7191 (0.6998 to 0.7953) | 0.9990 (0.9138 to 1.0786) | not decided by these measurements |
| broodfire-hatchery | resident | 156.1 | 158.5 | 213.4 | 1.0268 (0.9326 to 1.0833) | 0.9754 (0.9476 to 1.0733) | 0.7593 (0.7307 to 0.7817) | 1.0009 (0.9876 to 1.0086) | not decided by these measurements |
| broodfire-hatchery | footprint | 155.3 | 145.0 | 199.9 | 1.1139 (1.0076 to 1.1853) | 0.9719 (0.9421 to 1.0795) | 0.8068 (0.7758 to 0.8302) | 1.0013 (0.9869 to 1.0093) | not decided by these measurements |

- **Less by resident size on anvil-chorus and zada-hedron-grinder, under the condition**: an estimated 22 and 24% less (the median pair; the weak ends of the intervals are 15 and 18%). Not guaranteed. The other ten are not decided. No "more".
- **How wide what is left open is, by footprint**: at 100,000 games the one process is 38, 42 and 19% below the most that the 16 can have held; against the estimate from below it is 2 and 4% below and 15% above. At 400,000, 26, 28 and 19% below the most and 11, 8 and 11% above the estimate.
- **A closer upper bound, looked at after the runs** and no part of the rule: a process that the next sweep finds alive counts with that reading and 48 KiB more, and not with its highest. It rests on the same condition, and changes no reading. By footprint the 16 then held at most 25.3, 24.6 and 30.4 MiB, the one process against them 0.8727 (0.7982 to 0.9714), 0.8531 (0.7682 to 0.9286) and 1.0564 (1.0087 to 1.1523), about 6% more on broodfire-hatchery (-1.06x), within the noise: the control there is 0.9766 (0.8500 to 1.0679); at 400,000 games 1.0483, 1.0363 and 1.0788, each interval on both sides of 1. So on broodfire-hatchery the one process may well need a little more than the 16 held. `memory_closer_upper_bound_run1.txt`.
- **One measure against the other**, as a reviewer set them: the one process's resident peak over the footprint seen of the 16. Off run 1 0.89, 1.12 and 0.83, and 1.19, 1.00 and 1.06 at 400,000 games, as they had it but for 1.20; off run 2 1.03, 1.00 and 1.19, and 1.12, 1.09 and 1.12. It charges the shared pages to the one process and to none of the 16, so it reads a little high for the one: by just under 1 MiB, 3 to 5% at 100,000 games and 1% at 400,000. The rows by footprint above are the like for like.
- A sample of the 16 processes had 741, 650 and 1,166 sweeps that saw one or more (medians over all 93 samples of a deck, the three of the warm-up among them; 187 the fewest), a sweep every 0.09 to 0.12 ms; the longest gap of a sample was 2 to 4 ms in the median and 16 ms at the most. At 400,000 games 1,542, 1,548 and 2,677, 0.11 to 0.12 ms, 3 to 5 ms and 32 ms. A gap that misses a higher moment makes the estimate lower; one that misses a fall makes it higher (above).
- The sampler takes a core of its own, and the wall time of these runs is not judged. Without it more processes overlapped (below).
- A chunk of 25,000 games grows its rows past the 10,000 that they are given at the start (Where the memory goes, below), and the one process keeps 16 such texts until the join: what it holds more at 400,000 games.

**Without the sampler**, `compare_layouts_records_threads_run3.json`, 18:04 to 18:06, load 12 to 23, the benchmark's request, n = 30 pairs a deck: the wall time again a gain on each, 119 to 37, 100 to 30 and 139 to 42 ms: 0.3089 (0.3002 to 0.3339), control 0.9934 (0.9610 to 1.0301); 0.2816 (0.2677 to 0.3103), control 1.0024 (0.9809 to 1.0362); 0.3058 (0.2922 to 0.3281), control 1.0210 (0.9572 to 1.0423). "At most" for the 16 was 53.1, 53.2 and 68.7 MiB, more than beside the sampler.

**By the number of threads**, the same run as the table One process against 16 (run 2), one process of `threads`, 5 rounds a deck after a warm-up, medians with the least and the most; load 6 to 7. The machine has 18 cores of two kinds, 6 that macOS names "Super" and 12 "Performance". Which core a thread ran on was not looked at. On 16 threads five samples spread widely; the 30 of the pairs above have medians of 28, 26 and 41 ms.

| Threads | Deck | Wall | Times as fast as one | CPU | Peak memory |
|---|---|---|---|---|---|
| 1 | anvil-chorus | 225 ms (224 to 227) | 1.0 | 0.218 s (0.217 to 0.220) | 8.5 MiB (8.5 to 8.5) |
| 1 | zada-hedron-grinder | 189 ms (183 to 194) | 1.0 | 0.181 s (0.176 to 0.185) | 8.6 MiB (8.5 to 10.2) |
| 1 | broodfire-hatchery | 305 ms (289 to 321) | 1.0 | 0.289 s (0.277 to 0.301) | 16.4 MiB (16.4 to 17.8) |
| 2 | anvil-chorus | 118 ms (114 to 128) | 1.9 | 0.219 s (0.214 to 0.227) | 9.8 MiB (9.2 to 10.4) |
| 2 | zada-hedron-grinder | 97 ms (95 to 101) | 1.9 | 0.176 s (0.175 to 0.180) | 9.9 MiB (9.2 to 11.0) |
| 2 | broodfire-hatchery | 164 ms (157 to 168) | 1.9 | 0.289 s (0.282 to 0.292) | 17.9 MiB (17.9 to 19.3) |
| 4 | anvil-chorus | 67 ms (65 to 74) | 3.4 | 0.221 s (0.219 to 0.232) | 13.0 MiB (12.4 to 14.7) |
| 4 | zada-hedron-grinder | 60 ms (57 to 62) | 3.1 | 0.183 s (0.180 to 0.188) | 13.1 MiB (12.3 to 14.0) |
| 4 | broodfire-hatchery | 93 ms (87 to 99) | 3.3 | 0.293 s (0.282 to 0.310) | 21.5 MiB (21.0 to 23.4) |
| 8 | anvil-chorus | 39 ms (39 to 39) | 5.8 | 0.227 s (0.225 to 0.228) | 15.9 MiB (15.3 to 16.7) |
| 8 | zada-hedron-grinder | 36 ms (33 to 38) | 5.3 | 0.191 s (0.184 to 0.199) | 16.7 MiB (15.6 to 17.6) |
| 8 | broodfire-hatchery | 55 ms (53 to 57) | 5.6 | 0.292 s (0.288 to 0.298) | 26.9 MiB (25.0 to 27.1) |
| 16 | anvil-chorus | 33 ms (28 to 35) | 6.8 | 0.241 s (0.238 to 0.244) | 21.1 MiB (19.6 to 22.1) |
| 16 | zada-hedron-grinder | 28 ms (24 to 40) | 6.8 | 0.200 s (0.193 to 0.214) | 21.1 MiB (20.5 to 22.3) |
| 16 | broodfire-hatchery | 45 ms (44 to 59) | 6.7 | 0.308 s (0.303 to 0.311) | 32.1 MiB (30.8 to 34.7) |

- 1.9 times as fast on 2 threads, 3.1 to 3.4 on 4, 5.3 to 5.8 on 8 and 6.7 to 6.8 on 16. What holds it back past 4 was not measured. Candidates: the slower cores, which 16 threads need beside the 6 fast ones, and the parts that one thread does, before the first chunk and after the last.
- CPU time rises by 7 to 10% from 1 thread to 16. Peak memory doubles or more (1.9 to 2.5 times): as many chunks' records as there are threads are held at once, where one thread holds one chunk's (inferred).

**Run 1 of both**, 17:01 to 17:06, load 5 to 25, on the build before this one (`d8ed6a2b`): the same verdicts on wall time and cycles on every deck. On 16 threads against 16 processes: wall 0.3268 (0.3125 to 0.3729), 0.3087 (0.2788 to 0.3291) and 0.3249 (0.2967 to 0.3526); peak memory against the sum 0.3651, 0.3703 and 0.4905. On one thread cycles 1.0065, 1.0031 and 0.9807, each within the noise. That build copied the tables anew for every run of the simulation, once a chunk or once a game: `match playing.board { .Ok(board) => board, ... }` gives a copy, not a view, and no check says so. `blood profile --alloc` showed it; the match now calls the simulation in its arm, and everything above was measured again.

**Allocations a game**, from an instrumented build and not from the binaries timed: change 5's counters and request, `--lto thin`, n = 1 (counts), 18:16, load 28 to 29. The counters are the calling thread's, so a chunk's are read in its own task, at its games' start and end; the writing of the answer is in neither side, as in change 5. The answer was stage 1's byte for byte on 1 and on 16 threads. Raw, with the script: `allocations_threads_acf305fb_run1.txt`; before: `allocations_records_5ba75ad1_run1.txt`.

| Deck | Allocations, `records` and `threads` | Bytes, `records` and `threads` | Buffer copies |
|---|---|---|---|
| anvil-chorus | 0.20 and 0.07 | 167 and 136 | 0.0 and 0.0 |
| zada-hedron-grinder | 0.21 and 0.08 | 168 and 137 | 0.0 and 0.0 |
| broodfire-hatchery | 0.22 and 0.08 | 169 and 137 | 0.0 and 0.0 |

- `threads` here is the games of the 16 chunks and the board, over 100,000 games; `records` makes the tables in each chunk, inside the same counters. The board alone: 823, 823 and 924 allocations and 0.20, 0.20 and 0.20 MiB, once.
- A worker's own, a chunk of 6,250 games, without the board: 0.06, 0.08 and 0.07 allocations and 134, 135 and 135 bytes a game, the same for every chunk to 1%, and the same on 1 thread and on 16.

**Where the memory goes**, 2026-12-29, 17:21 to 17:24, load 7 to 13, 100,000 games a deck. Raw, with the scripts: `memory_threads_acf305fb_run1.txt`, `allocation_sites_threads_run1.txt`.

How bytes are counted when several threads play: `std.perf.heap_bytes` counts the calling thread's own, so an instrumented build reads it inside each chunk's task, at its start and end, and hands the difference back with the chunk's text; the chunks' and the main thread's are then added up. `blood profile --alloc` lists the sites of all threads together. Both give the same bytes on 1 thread and on 16, but for 480 bytes, spent on reading the setting.

Bytes allocated in all, MiB, not what is held at once (n = 1, counts):

| Step | anvil-chorus, 1, 4 and 16 chunks | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| The request read and decoded, the board | 0.3, 0.3, 0.3 | 0.3, 0.3, 0.3 | 0.3, 0.3, 0.3 |
| The chunks dealt and played, records included | 29.8, 27.8, 12.8 | 29.8, 27.8, 12.8 | 29.8, 27.8, 12.8 |
| of it, a record's rows made at its start; grown past 10,000 games | 1.2, 4.7, 11.6; 28.6, 22.9, 0 | the same | the same |
| The chunks' text written | 16.5, 16.5, 16.5 | 16.5, 16.5, 16.5 | 32.5, 32.5, 32.5 |
| Length of that text | 4.1, 4.1, 4.1 | 4.0, 4.0, 4.0 | 11.7, 11.7, 11.7 |

- **The writer's buffer doubles** (measured: 96 calls of `std.bytes.Bytes.grow` for 16 chunks of anvil-chorus, six a chunk, 15.8 MiB in all). A chunk's text of 266,000 bytes is just past 256 KiB, so its last buffer is of 512, and the buffers before it add as much again: four times the text, and 2.8 times for broodfire-hatchery, whose texts of 766,000 bytes fill more of their last MiB.
- **A chunk of more than 10,000 games grows its rows**: 23 to 29 MiB of the 28 to 30 at 1 and 4 chunks. The room made at the start is for 10,000 at most (change 5), since a request's number of games is not to be trusted with memory. The benchmark's and the exporter's chunks have 6,250.

Peak resident size, MiB, medians of 5 fresh processes a cell, the binaries in turn; `records` on 1 thread, `threads` on 1 and on 16:

| Chunks of 100,000 games | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| 1 | 32.6, 32.1, 32.1 | 31.8, 32.0, 32.8 | 48.2, 47.6, 48.4 |
| 4 | 19.6, 13.8, 27.8 | 18.6, 13.9, 28.6 | 35.3, 22.9, 44.2 |
| 16 | 15.5, 10.7, 21.0 | 16.2, 10.0, 21.3 | 31.4, 17.5, 32.8 |

- Measured: with one chunk the two binaries peak alike. With 4 and 16, `threads` peaks lower than `records` on one thread, and on 16 threads higher than on one.
- Inferred, of change 5's open question (why the peak rises with the chunks): `records` adds each chunk's text to one buffer that doubles, and with one chunk, where there is nothing to join, the difference is gone. That outgrown buffers stay resident was not shown.
- **The second trial that change 5 names, the answer written into a buffer made to size, was not made.** It was to be made if the peak on several threads were a problem, and the line drawn for that was a loss against the 16 processes on any deck. No loss was shown, on any deck, so that line was not reached, and the trial was not run. That is not to say that there is none: broodfire-hatchery and every comparison by footprint are undecided, and less was shown on two decks by resident size alone, under a condition (Memory held at once). What the trial could save is at most the outgrown buffers and the half-empty last one, by the figures above.

**What threads could break.** Lines are those of `main.blood` with this change unless another file is named. The last column: the changes that a test of `tests/test_chunk_schedule.py` catches, each of one place unless it says two, each at an assertion of the test's own. Raw: `mutations_threads_acf305fb_run1.txt`.

| Hazard, site | What `threads` does | A change that its test catches |
|---|---|---|
| Two threads change one thing: `:94` | the closure can only read what it captures, by the compiler: a scratch, a dealer, a count or the answer's pieces, shared, are each refused (`worker_violation`; `shared_storage_refused_threads_run1.txt`, with a control that passes) | does not build. A chunk off another chunk's deals (`:117`): the records it has alone |
| Answers in the order in which chunks end: `:94` to `:99` | results by the chunk's number | gathered as they end: order of the answers, in both modes; records of each deck |
| Timer lines out of order, or written before the join: `:107` | written after the join, in order | two places: written by each chunk's thread as it ends |
| The refusal of another chunk than the lowest: `:96`, `:97` | the first found from the lowest up | the first to end; the highest |
| Timer lines before the refusal lost, or after it told: `:97` | those before it, none after | none told; a later one told |
| Where a decklist's fault is told: `:83`, `:122`; too much mana: `record.blood:83` | held, and told by the first run of the simulation | told at once, either; told by a chunk of no games in "per_game"; the message or the refusal left out |
| The refusals after a chunk's games: `:128` | in the chunk's own task | deals left over, not told |
| A program that stops in one thread: any | exit 101 and an empty stdout on any number of threads | written to before the chunks are played; the overflow that the test provokes left out |
| One thread no longer as before: `:87` to `:91` | a loop that stops at the first refusal, lines written as chunks end | the pool on one thread too: its lines come late, and a chunk past the refusal is played |
| The setting: `:64` to `:72` | refused unless a number from 1 to 64 | 0; 65; 1 for whatever is no number; 16 where it is not set; one thread whatever it says |
| The text of the pieces: `:86`, `:101`, `:108` | one comma between chunks, closed always | a comma missing; not closed without a chunk |
| The modes: `:120` | "per_game": a run a game, in one task | one record for the chunk |
| Counters a thread: timers, `std.perf` | `now_ns` is wall time, taken by the chunk's own thread | the loops together take longer than the process where several threads are asked for, so chunks overlap, and no longer where one is. It does not see how many overlap: below |
| Memory held until the join: `:94` | the texts, no records | not tested: the figures above |

- **The one difference between the numbers of threads**: a chunk that stops the program behind one that is refused. On one thread it is never reached, and the refusal is told (exit 2); on several it stops the process (101). **A request that the adapter builds and accepts does this**: the test's own. Chunk 0 reads the cost `{2/W}` and is refused; chunk 1 reads `{18446744073709551615}{1}`, which adds up to 2^64, and stops the program. Both costs stand in the card data, whose texts the adapter passes on unread (`README.md`, What the binary checks of a request). The three decks' own cards hold neither: their largest number in a cost is 10. The test holds both exits. (Until the review of 2026-12-29 this line said that no such request was known.)
- **How often the wrong order would show.** In the test of several refusals the lowest refusing chunk plays 3,000 games and the next one a single game. A build that tells the first to end gave the later chunk's refusal in 4,800 of 4,800 runs: 200 for each of three cases, two modes and 2, 3, 16 and 64 threads. The binary as it is gave the lowest chunk's in as many. Each run was held against both messages whole and against exit 2 and an empty stdout; none told anything else. 18:14 to 18:16, load 32 before and 29 after, on `acf305fb`'s source and that binary: `refusal_order_threads_run3.txt`. So one run shows the fault; the test makes 20 a case, for a machine under more load than that. (Runs 1 and 2 were made with `d8ed6a2b` and counted any message but the lowest chunk's as the later one's.)
- **How many chunks play at once.** The kept test sees that chunks overlap, not how many: two at once would pass it where 16 were asked for. Counted with an instrumented build, not in `STAGES`: a copy of `engine-1b/` whose timer lines also tell when each chunk starts, three edits, printed in the raw file. The most at once in each of 50 runs a cell, 18:12 to 18:14, load 30 to 32: with 16 chunks the number asked for, 1, 2, 3, 4 and 8, in every run, 16 of 16 in 49 of 50 (15 in the other), and with 64 asked for 16 in 49 (12 in the other). It was not counted at the load of 6 to 7 of the wall times above. With 100 chunks 16 in every run of 16; with 64 asked for 18 to 60, median 21.5, as these short chunks end before the pool has started all its threads (inferred). `chunks_at_once_threads_run1.txt`.
- **At most 64 at once.** Measured with a program of its own: of 200 tasks with 200 allowed at once, 64 stood at once, at each setting of `BLOOD_THREADS`; `Tasks.carrier_limit()`, the pool's limit on its threads, was 286 on this machine. So the 64 is the library function's own (`PAR_MAX_RUNS`, in the source that `blood show` prints, kept in the raw file) and not the pool's. `tasks_probe_run2.txt`; run 1 did not build.
- One edit more, expected to be told by none and told by none: 64 tasks asked for whatever the setting. Blood's pool reads the same variable for its width, so no more chunks play at once.

The builds, 17:15, load 19 at the start; raw, with the script and the sha1 of each source file: `builds_threads_acf305fb_run1.txt`. `--lto thin`, output name `mana-engine`: `acf305fb`, 881,320 bytes, twice with the usual build cache and once with one empty at the start. `records` is 648,280 bytes: the rest is what the pool brings.

No profile of `threads` by time was taken.

### Correctness runs of change 6

n = 1 each, 2026-12-29, the binary `acf305fb` unless a row says otherwise. Each raw file starts with its command.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Same records as stage 1, `test_same_records.py`, 100,000 games a deck, 17:15, each request on 1 thread and on 16 | 3 passed; every answer the same bytes, on both, in one request and in a request a chunk | 11.81 s | 16 before, 13 after | `same_records_acf305fb_run1.txt` |
| Full parity, `test_parity.py`, 100,000 games a deck, 17:15 to 17:17, on 1 thread: a request here holds one chunk | 4 passed, every test of the file that runs a binary | 112.01 s | 13 before, 8 after | `parity_867d9008_acf305fb_run1.txt` |
| Mutations of the source, 17:24 to 17:26: 34 runs of 26 distinct edits, 25 of one place and 1 of two, and of one binary under an older label; and the one that no test is expected to tell | the 34 all caught, each at an assertion of the test's own; each of the file's 22 `assert`s is where a case stops under one of them (the list ends the file) | 111 s | 13 before, 16 after | `mutations_threads_acf305fb_run1.txt` |
| Mutations of the harness, 17:26 to 17:40: 84 runs of 75 distinct edits of `bench/compare.py`, `compare_stages.py`, `compare_layouts.py` and `adapter/run.py`, each of one place unless the script says two, each against one named test: the 45 runs of `mutations_harness_55b5aea3_run1.txt` again, their texts adapted to the code as it is, and 39 new | all caught: 82 in run 1; run 2 has the other two, one whose text the code no longer had and one that run 1 set against a test that does not read the figure | 794 and 21 s | 17 before, 13 after | `mutations_harness_threads_run1.txt`, `_run2.txt` |
| Every test of the label, `-k "[threads or threads]"`, parity and same records at 320 games a deck, 17:40 | 267 passed; shadow run 41 records and 6 refusals, 103 and 1, 30 and 1, as stage 1 | 13.80 s | 11 before, 10 after | `refusals_acf305fb_run1.txt` |
| Quick, every test file, all seven binaries, parity and same records at 320 games a deck, 17:40 to 17:43 | 1,996 passed | 169.52 s | 10 before, 7 after | `quick_all_labels_acf305fb_run1.txt` |
| Quick, under `coverage`, the same, 17:43 to 17:48 | 1,996 passed; 1,001 statements, 0 missed: `adapter/run.py` 160, `adapter/wire.py` 183, `bench/compare.py` 289, `bench/compare_layouts.py` 70, `bench/compare_stages.py` 124, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 17 data files unread, which can only hide lines: their names held a machine and a process number, as those of side processes do, and were taken out of the raw file; which processes wrote them can no longer be told | 311.47 s | 7 before, 22 after | `coverage_threads_acf305fb_run1.txt` |
| Which tests a label picks, `--collect-only`, 17:40 | 252 of 1,996 for each label with `-k "[LABEL or LABEL]"`, 267 for `threads`; 313 with `-k records` | | | `collected_by_label_run11.txt` |
| Quick again, on the change as first staged, 17:52 to 17:56 | 1,996 passed | 258.08 s | 27 before, 15 after | raw output not kept |
| **After the review of 2026-12-29**, the same binary; tests, `bench/` and documents changed: | | | | |
| Same records as stage 1, 100,000 games a deck, 18:43 to 18:44, on 1 thread and on 16, now with the exit code, stderr and every record of both checked | 3 passed; the same bytes | 24.03 s | 62 before, 69 after | `same_records_acf305fb_run2.txt` |
| Mutations against `test_same_records.py`, 320 games a deck, 18:17 to 18:18: 6 edits of the source, four of them on several threads alone, on three decks | all caught on each deck, at the exit code and stderr, the records, or the bytes | 20 s | 24 before, 21 after | `mutations_same_records_acf305fb_run1.txt` |
| Mutations of the source against `test_chunk_schedule.py`, run 1's again, one test renamed, 18:40 to 18:43 | the same 34 of 34 caught, and the one that none is expected to tell | 170 s | 43 before, 62 after | `mutations_threads_acf305fb_run2.txt` |
| Mutations of the harness, 18:26 to 18:40: 113 runs of 104 distinct edits, the 84 above and 29 new, of the memory's bounds, their verdict and the sampler. An edit counts as caught only where an assertion of the test, `assert` or `pytest.raises`, fails first; run 1 had also counted three that ended in another exception (its edits 52, 74 and 83), whose tests now assert | all caught | 884 s | 29 before, 42 after | `mutations_harness_threads_run4.txt` |
| The same, first attempt, 18:18 to 18:22 | stopped before its first edit: a new test failed on the code as it is. It asked that the sampler see every sample, which it does not when it is off its core. The bound holds then too; the test now asks it of the best sample of each side | | 24 before, 29 after | `mutations_harness_threads_run3.txt` |
| Which tests a label picks, `--collect-only`, 18:44 | 252 of 2,018 for each label with `-k "[LABEL or LABEL]"`, 267 for `threads`; 313 with `-k records` | | | `collected_by_label_run12.txt` |
| Quick, every test file, all seven binaries, parity and same records at 320 games a deck, 18:44 to 19:18 | 2,018 passed | 397.00 s by pytest's own count; the clock went on 34 min, inferred: the machine slept meanwhile | 75 before, 139 after | `quick_all_labels_acf305fb_run2.txt` |
| Quick, under `coverage`, the same, 19:18 to 19:26 | 2,018 passed; 1,074 statements, 0 missed: `adapter/run.py` 160, `adapter/wire.py` 183, `bench/compare.py` 289, `bench/compare_layouts.py` 102, `bench/compare_stages.py` 124, `bench/held_memory.py` 41, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 19 of 2,550 data files unread, which can only hide lines: databases cut short, the twelve measured of 0 to 48 KiB in whole pages, so of processes that ended while they wrote (inferred) | 505.06 s | 139 before, 38 after | `coverage_threads_acf305fb_run2.txt` |
| Quick again, on that state, 19:29 to 19:33 | 2,018 passed | 229.30 s | 30 before, 18 after | raw output not kept |
| **After the second round, 2026-12-29**, the same binary; the memory's instrument, its tests and documents changed: | | | | |
| Mutations of the harness, 20:11 to 20:27: 152 runs of 139 distinct edits, the first 84 of run 4 and 68 new or written anew, of the sampler, the bounds, their verdicts and `recompute_memory.py`; an edit counts as caught as in run 4 | all caught | 923 s | 25 before, 35 after | `mutations_harness_threads_run5.txt` |
| Quick, every test file, all seven binaries, parity and same records at 320 games a deck, 20:27 to 20:34 | 1 failed, 2,032 passed. `test_compare_stages.py` takes its own process of 256 MiB for the largest child of the test run; the new test of the memory had run `compare_layouts.py` at 100,000 games, which held 568 MiB. That test now plays 32,000 | 442.41 s | 36 before, 155 after | `quick_all_labels_acf305fb_run3.txt` |
| Quick, under `coverage`, the same state, 20:34 to 20:53 | the same failure; 1,160 statements, 1 missed: `bench/held_memory.py:102`, what is said when the system does not tell; it has a test now | 1127.13 s | 155 before, 34 after | `coverage_threads_acf305fb_run3.txt` |
| Mutations again, those of the changed test, 20:53 to 20:55, and one of the new, 21:00 | 19 of 19 and 1 of 1 caught | 150 s and under 60 s | 34 before, 36 after; 30 after | `mutations_harness_threads_run6.txt`, `_run7.txt` |
| Which tests a label picks, `--collect-only`, 21:00 | 252 of 2,034 for each label with `-k "[LABEL or LABEL]"`, 267 for `threads`; 313 with `-k records` | | | `collected_by_label_run14.txt` |
| Quick, every test file, all seven binaries, the state as handed over then, parity and same records at 320 games a deck, 21:00 to 21:05 | 2,034 passed | 296.96 s | 30 before, 25 after | `quick_all_labels_acf305fb_run4.txt` |
| Quick, under `coverage`, the same, 21:05 to 21:12 | 2,034 passed; 1,160 statements, 0 missed: `adapter/run.py` 160, `adapter/wire.py` 183, `bench/compare.py` 290, `bench/compare_layouts.py` 121, `bench/compare_stages.py` 124, `bench/held_memory.py` 65, `bench/python_baseline.py` 128, `bench/recompute_memory.py` 42 and `bench/shuffle_share.py` 47, 100% each; 19 of 2,438 data files unread, which can only hide lines (the raw file's "not read: 11" leaves some out, as in the run of the third round) | 436.94 s | 25 before, 26 after | `coverage_threads_acf305fb_run4.txt` |
| Quick again, on that state, 21:14 to 21:18 | 2,034 passed | 215.07 s | 13 before, 8 after | raw output not kept |
| **After the third round, 2026-12-29**, the same binary; wording, `bench/compare_layouts.py`'s refusal of a deck named twice and its files made as new ones, and their tests: | | | | |
| Mutations of those, 21:24, 5 edits: the refusal left out, or only with the sampler; the readings written over a file made meanwhile; the condition left out of what either script prints. The other 153 were not run again; their texts are all still in the code | all caught | 22 s | 8 before, 9 after | `mutations_harness_threads_run8.txt` |
| Quick, every test file, all seven binaries, parity and same records at 320 games a deck, 21:24 to 21:28 | 2,037 passed | 216.99 s | 9 before, 9 after | `quick_all_labels_acf305fb_run5.txt` |
| Quick, under `coverage`, the same, 21:28 to 21:33 | 2,037 passed; 1,167 statements, 0 missed: as above but for `bench/compare_layouts.py` 125, `bench/held_memory.py` 66 and `bench/recompute_memory.py` 44, 100% each; 17 of 1,926 data files unread, which can only hide lines (coverage's own count; the line "not read: 10" of the raw file leaves out those told as "isn't a coverage data file") | 307.44 s | 9 before, 9 after | `coverage_threads_acf305fb_run5.txt` |
| **After the fourth round, 2026-12-29**, wording alone: `test_compare_layouts.py`, 21:36. Four of its tests have new names, their assertions as they were, and so have two cases of the last (`...-the-lower-bound` is now `...-the-estimate`). The raw files of the runs above, the mutations' among them, have the old: `..._between_two_bounds_...` is now `..._between_a_conditional_estimate_and_an_upper_bound_...`, `test_what_was_held_at_once_at_least` `..._is_an_estimate_under_the_condition_on_falls`, `test_the_lower_bounds_of_a_sample` `test_the_estimates_from_below_of_a_sample_under_the_condition`, and `..._only_under_the_lower_bound_...` `..._only_under_the_conditional_estimate_...` | 48 passed | 12.24 s | 3 before, 4 after | `compare_layouts_tests_acf305fb_run1.txt` |
| On `d8ed6a2b`, the build before: builds, same records, parity, 16:52 to 17:00 | the same results: three identical builds; 3 passed, the same bytes; 4 passed | 11.34 s and 116.27 s | 7 to 11 | `builds_threads_d8ed6a2b_run1.txt`, `same_records_d8ed6a2b_run1.txt`, `parity_867d9008_d8ed6a2b_run1.txt` |
| On `d8ed6a2b`: the mutations, 17:06 to 17:11 | run 1, 27 runs: 26 caught. The one missed, 16 threads where the setting is not there, was played once, as the first run of a file just built, whose slow start hid that its chunks overlapped (inferred; run again by hand they overlapped each time). The test now plays three times. Run 2, with that and seven runs more: all 34 caught | | 8 to 21 | `mutations_threads_d8ed6a2b_run1.txt`, `_run2.txt` |
| Rebuild from the commit, 21:37: `engine-1b/` of `ed02aa8d` unpacked by `git archive` into an empty folder and built with `--lto thin` | sha1 `acf305fbaf1ecb2bbe4be869d3309106bda5c057`, the one measured; the entry's commit is then written in | | 4 at 21:37 | not kept |

In the raw files of this change `$WORK` is a scratch folder outside the repository; `show.sh` there prints the scripts named in quotes, then runs the rest of its line.

### One-off measurements of change 6

2026-12-29, raw output not kept; no figure above rests on them.

| What | Result |
|---|---|
| The first build that worked against `records`, 100,000 games in 16 chunks, all three decks, on 1, 2, 16 and 64 threads, one run each, 16:48, load about 8 | the same bytes each time |
| The mutation "16 threads where the setting is not there", three processes by hand, 17:07 | the 16 loops together 0.28 to 0.30 s in processes of 0.035 to 0.049 s: they overlap each time |
| A request of one chunk of 6,000 given deals under `blood profile --alloc`, one thread, 17:14 | the deals are copied once, by a line that this change left as it was; the board's tables not at all. What a run still makes for itself is `Cards`, the costs it has read, since it fills them as it plays: once a chunk in "chunk" (25 MiB allocated in all), once a game in "per_game" (333 MiB in all, 251 of them for those tables) |

## The final-run harness

`bench/compare.py` with several labels: Python and each binary in one run (`README.md`, Several binaries against Python: the schedule). The final run itself was made on 2026-12-30: The final run of stage 1b, below.

Since change 6 a run that lists a label of several threads has a third layout, one process: Python's pool of 16 workers beside one process of that label on 16 threads. Every other Blood process is told to play on one, and the report says so (`threads`). With today's seven labels the least number of groups is 16. Its tests and mutations: Correctness runs of change 6.

### Correctness runs of the final run's harness

n = 1 each, 2026-12-29. `compare.py` with several labels, before it was committed. "First version": on `4f11de5b`, `stage1` and `lto` listed. "Second": on `c35eec0b`, `ids` listed too. "Third": the same after its first review (the Williams order, the records compared chunk by chunk). "Fourth": the same after its second review (a side's peak read before its records are fingerprinted). "Fifth": the same after its third review (tests and wording; the harness's code as in the fourth but for a text in `METHOD`). Inside: pytest's wall time, unless a row says otherwise.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Quick, first version, every test file, parity and same records at 320 games a deck, from 11:40 | 279 passed | 85.85 s | 36 before, after not recorded | raw output not kept |
| Quick, first version with one test fewer, from 11:34 | 278 passed | 106.97 s | 41 before, after not recorded | raw output not kept |
| Quick, under `coverage`, first version with one test fewer, ended 11:38 | 278 passed; 890 statements, 1 missed: `bench/compare.py` 260, the order's reversal, for which the 279th test was written; the other five files 100% each; 16 data files unread | 149.58 s | not recorded before, 44 after | raw output not kept |
| Quick, under `coverage`, second version, all three binaries, 12:13 to 12:17 | 396 passed; 894 statements, 2 missed: `bench/compare.py` 264, 99%, the lines that print the ratios against the first label; the other five files 100% each | 218.18 s | 75 before, 65 after | raw output not kept |
| Quick, under `coverage`, third version, all three binaries, 12:32 to 12:36 | 420 passed; 900 statements, 0 missed: `adapter/run.py` 154, `adapter/wire.py` 183, `bench/compare.py` 270, `bench/compare_stages.py` 118, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 17 data files unread | 273.28 s | 37 before, 42 after | raw output not kept |
| Quick, under `coverage`, fourth version, all three binaries, 12:43 to 12:48 | 422 passed, before the version's last test edit (next row); 900 statements, 0 missed: the six files and their counts as in the third version, 100% each; 18 data files unread | 297.52 s | 25 before, 25 after | raw output not kept |
| The tests that edit could touch (`test_bench.py`, `-k "williams or position or across or peak"`), fourth version, after the quick run. The edit took `assert [after[0, label] for label in range(1, count)] == python`, with its expected values, out of `test_what_the_process_before_is_across_the_groups`: it had not been asked for, had never been seen to fail, and its values for six to eight sides had been read off the function's own output | 23 passed | 21.94 s | not recorded | raw output not kept |
| Quick, under `coverage`, fifth version, all three binaries, 12:56 to 13:00 | 422 passed; 900 statements, 0 missed: the six files and their counts as in the third version, 100% each; unread data files not counted | 253.58 s | 45 before, 40 after | raw output not kept |
| Mutations of `bench/compare.py`, second version, each against one named test of `test_bench.py`: 21 runs | all caught | not recorded; ended 12:13 | not recorded before, 75 after | raw output not kept |
| Mutations of `bench/compare.py`, third version, the same way, 12:28 to 12:31: 42 runs of 35 distinct edits | all caught | 202.53 s, the whole pass | 33 before, 42 after | raw output not kept |
| Mutation of `bench/compare.py`, fourth version, 12:43: the records fingerprinted before the side's peak is read, 2 runs, against `test_a_side_s_peak_leaves_out_its_fingerprint` for Python and for Blood | both caught: the whole process's peak 0.06 MiB above the side's own, where the test asks for more than 1 | 2.99 s and 0.44 s | 34 before, after not recorded | raw output not kept |
| The same mutation, fifth version, 12:55, 2 runs, against the same test, which now takes three samples a side and reads the largest gap | both caught: 0.06 MiB (65,536 bytes) for Python and for Blood | 22.67 s and 2.19 s | 49 before, 47 after | raw output not kept |
| Mutation of `bench/compare.py`, fifth version, 12:55: an odd number of sides' second cycle not run backwards, 1 run, against `test_a_sample_out_of_bounds_is_void_and_the_run_fails`, which now reads three sides' order | caught, at the tenth sample | not recorded | not recorded before, 49 after | raw output not kept |

### The harness on the five binaries

n = 1 each, 2026-12-29, one run after another, on a machine used for other work too. The harness as in the fifth version above, applied to `55b5aea3`, where `buffers` and `payment` are listed too, before its commit.

| Run | Result | Wall | Load | Raw |
|---|---|---|---|---|
| Quick, every test file, all five binaries, parity and same records at 320 games a deck, 14:49 to 14:51 | 1,160 passed: the 1,124 before it and 36 more | 143.58 s | 9 before, 19 after | `quick_harness_55b5aea3_run1.txt` |
| Quick, under `coverage`, the same, 14:52 to 14:56 | 1,160 passed; 900 statements, 0 missed: `adapter/run.py` 154, `adapter/wire.py` 183, `bench/compare.py` 270, `bench/compare_stages.py` 118, `bench/python_baseline.py` 128 and `bench/shuffle_share.py` 47, 100% each; 15 data files unread, which can only hide lines | 230.88 s | 17 before, 27 after | `coverage_harness_55b5aea3_run1.txt` |
| Quick again, 15:03 to 15:07, the staged change as committed | 1,160 passed | 244.93 s | 35 | raw output not kept |
| Which tests `-k LABEL` picks, `--collect-only`, before 14:49 | 192 of 1,160 for each of the five labels | | | raw output not kept |
| Mutations of `bench/compare.py`, every edit of the versions above again, each against one named test, 14:56 to 15:01: 45 runs of 36 distinct edits (the 47 runs above count the peak's two runs twice, once in the fourth version and once in the fifth) | all caught; every edit's place was still there, and each test passed on the script as it is | 285 s, the whole pass | 22 before, 37 after | `mutations_harness_55b5aea3_run1.txt` |

### Small runs of the final run's harness

Checks that the command works, not measurements to quote: 3,200 games a deck in 16 chunks, on a busy machine. 2026-12-29, n = the number of groups after a warm-up; medians, engine alone on one core, CPU. The ratios are medians of the paired ratios, the least and the most in brackets. Both ran before the order became a Williams design (a rotation, reversed every second cycle). No void sample in either. Raw output not kept.

| Run | Deck | n | Python, s | Blood, s | Python / label | `stage1` / label | Load |
|---|---|---|---|---|---|---|---|
| `--labels stage1 lto`, from 11:38 | anvil-chorus | 6 | 0.447 | `stage1` 0.045, `lto` 0.043 | `stage1` 9.76 (9.37 to 11.67), `lto` 10.29 (10.09 to 11.89) | `lto` 1.06 (1.02 to 1.10) | 44 before |
| the same | zada-hedron-grinder | 6 | 0.460 | `stage1` 0.040, `lto` 0.038 | `stage1` 11.30 (10.30 to 11.90), `lto` 11.81 (11.28 to 13.09) | `lto` 1.05 (1.01 to 1.15) | the same |
| the same | broodfire-hatchery | 6 | 0.547 | `stage1` 0.049, `lto` 0.047 | `stage1` 10.81 (10.30 to 12.52), `lto` 11.56 (10.81 to 13.44) | `lto` 1.04 (0.94 to 1.16) | the same |
| `--labels stage1 lto ids`, from 12:13, one deck | anvil-chorus | 8 | 0.459 | `stage1` 0.050, `lto` 0.044, `ids` 0.019 | `stage1` 9.20 (8.75 to 9.65), `lto` 10.52 (9.66 to 10.88), `ids` 24.05 (21.24 to 24.94) | `lto` 1.11 (1.09 to 1.24), `ids` 2.58 (2.36 to 2.85) | 75 before |

Smoke run on the five binaries, 2026-12-29, 15:01 to 15:02, load 36 before and 49 after: `--labels stage1 lto ids buffers payment --games 32 --pairs 12`, the fewest games and groups that the command takes with six sides. **Not a measurement: at 32 games a Blood loop takes about a millisecond, and no figure of it is to be quoted.** It shows that the command and its report work: on all three decks 156 samples (13 groups of six sides in two layouts), each side twice at each of the six positions, `figures` for the five labels, `against_first` for the four after `stage1`, one set of 16 records for all five at every sample, 0 void samples. 69.86 s. Raw: `compare_867d9008_stage1b_smoke_run1.json`.

## The final run of stage 1b

Python, stage 1 and the binary of each of the six changes, in one run. **In short, engine alone on one core, CPU, medians of the paired ratios**: `threads`, the last binary, against Python 48.4, 58.9 and 43.2 times as fast (anvil-chorus, zada-hedron-grinder, broodfire-hatchery), and against stage 1 4.87, 5.20 and 4.16 times over all groups. Zada-hedron-grinder's 58.9 is of the nine groups in which Python ran fast; over all 32 it is 69.2, swollen by a slow Python; against stage 1 those nine have 5.25 (Python's two regimes, below). End to end on one core, the adapter's part included, 36.5, 42.2 (48.1 over all groups) and 24.4 times against Python in CPU, and 36.3, 42.3 (47.0) and 24.4 in wall time. An export as a whole has gained nothing yet: the exporter still calls Python.

- **Command**: `bench/compare.py --labels stage1 lto ids buffers payment records threads --pairs 32`, on tree `91dc686b`; 100,000 games a deck in 16 chunks. 32 groups a deck and layout after a warm-up. `README.md` leaves the number open (16, 32, 48 and so on); the plan asks for 20 pairs at least, and 32 is the least that has them. 48 would have taken about 76 minutes at this run's pace.
- **Raw**: `compare_867d9008_stage1b_run1.json`, every sample; `compare_867d9008_stage1b_run1.txt`, the output, the wait and the load every 30 s; `final_run_steps_run1.txt`, with its script, what is worked out from the samples here and not by the harness: each binary against the one before, the chained ratios, the times of the groups, the adapter's share, the two regimes; `final_run_steps_run2.txt`, the same for the figures added after the review; `final_run_steps_run3.txt`, that once more, corrected: run 2's script asked for a key that does not exist and so left out, without a word, the loops' wall time in its part 1. No figure here came from that line of run 2.
- **When**: 2026-12-30, 02:44:16 to 03:35:41 UTC, 51 min. It waited from 02:22:15 for a load of 15 or less, which came at 02:44:15.
- **Load**, one minute: 14.2 at the start, 15.9 at the end. That it started under 15 says nothing of the run: the machine did other work too, and it went from 2.8 to 71.6 meanwhile.

| Load before a timed sample | One core | Parallel | One process |
|---|---|---|---|
| anvil-chorus | 4.5 to 68.8, median 16.6 | 17.0 to 22.3, median 20.1 | 18.1 to 22.3, median 18.9 |
| zada-hedron-grinder | 8.3 to 28.1, median 15.8 | 20.6 to 27.9, median 25.6 | 18.4 to 21.7, median 20.1 |
| broodfire-hatchery | 2.8 to 16.4, median 5.9 | 8.3 to 13.1, median 10.6 | 10.4 to 17.1, median 11.4 |

- **Held**: 0 void samples; Python's record is the baseline's at every sample, and all seven binaries gave the same 16 records at every sample; each side stood 4 times at each of the eight positions (16 times at each of two in the last layout).
- **This run has no control pair**, so it gives no verdict on a change: those stand under each change. What it gives is every binary against Python and against stage 1 off the same groups.
- **What each clock holds**, as in stage 1's runs (Inside, under their table). Engine alone, CPU: Python, its 16 `run_chunk` calls in its own process; Blood, its whole process, the request read and the answer written included. The loops, wall: the same calls; Blood, the sum of its own loop timers. End to end: from the decklist and card data in memory to the merged record in memory, so Blood's holds the adapter's part too. None of them times an export.
- **Read the CPU ratios.** The machine was loaded: the wall times, those in parallel above all, are of this machine under that load, and one group's ratio of two wall times goes up to 369.

**Three groups overlapped with another test suite, and are kept.** A suite of another worktree, which starts Blood binaries and Python games, ran from 02:42:38 to 02:47:24. The harness records no time of a sample, but its start, the order and each sample's own wall time; added up they end at 03:35:40, where the report has 03:35:41, so a group's start is known to about a second. The suite covers anvil-chorus's warm-up, which no figure uses, and its groups 1, 2 and 3 on one core; group 4 began at 02:47:26. Without the three, the medians of anvil-chorus's **paired ratios** on one core move by 1.6% or less, but one, the peak memory of `records` over that of `threads`, by 3.7% (1.65 to 1.71), and each stays inside the interval it had with them (`final_run_steps_run1.txt`, part 4). Its **absolute medians** move more: Python's engine CPU from 11.015 to 10.502 s (-4.7%) and its wall time end to end by -4.0%; the binaries' engine CPU by -0.4 to -2.9%, end to end by -0.5 to -3.3% in CPU and -0.6 to -4.4% in wall time, and the loops' own wall time by -0.6 to -4.5% (`final_run_steps_run3.txt`, part 1); their peak memory by 0 to -5.2%, but that of `threads` from 9.602 to 8.578 MiB (-10.7%) (`final_run_steps_run2.txt`, part 1). The tables hold all 32 groups; read anvil-chorus's seconds and MiB with that in mind, its ratios as they stand. The load stayed high after it, 33 to 68 at the start of groups 4 to 10, from other work.

How to read the tables: medians, the least in brackets; a ratio is the median of the 32 groups' own, with the least and the most, then what the binary takes less (-) or more (+). "12x" is 12 times as fast (for memory, a 12th of it), "-1.2x" 1.2 times as slow (or as large).

**Engine alone, one core, CPU.**

| Deck | Binary | Python, s | Blood, s | Python over it | `stage1` over it |
|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 11.01 (9.48) | 1.089 (1.015) | 10.0x (8.07 to 13.0), -90.0% | 1 |
| anvil-chorus | `lto` | 11.01 (9.48) | 0.975 (0.920) | 11.0x (10.1 to 14.1), -90.9% | 1.09x (1.05 to 1.28), -8.2% |
| anvil-chorus | `ids` | 11.01 (9.48) | 0.417 (0.396) | 26.2x (23.9 to 32.4), -96.2% | 2.61x (2.35 to 3.16), -61.6% |
| anvil-chorus | `buffers` | 11.01 (9.48) | 0.358 (0.347) | 29.8x (27.0 to 37.6), -96.6% | 2.98x (2.64 to 3.70), -66.4% |
| anvil-chorus | `payment` | 11.01 (9.48) | 0.236 (0.222) | 45.2x (42.7 to 60.2), -97.8% | 4.58x (3.96 to 5.45), -78.2% |
| anvil-chorus | `records` | 11.01 (9.48) | 0.225 (0.214) | 48.3x (38.2 to 62.6), -97.9% | 4.83x (4.06 to 5.60), -79.3% |
| anvil-chorus | `threads` | 11.01 (9.48) | 0.224 (0.210) | 48.4x (44.0 to 62.5), -97.9% | 4.87x (4.39 to 5.80), -79.5% |
| zada-hedron-grinder | `stage1` | 15.11 (9.89) | 0.944 (0.883) | 12.9x (10.7 to 18.7), -92.2% | 1 |
| zada-hedron-grinder | `lto` | 15.11 (9.89) | 0.874 (0.818) | 13.7x (11.5 to 20.4), -92.7% | 1.08x (0.95 to 1.29), -7.6% |
| zada-hedron-grinder | `ids` | 15.11 (9.89) | 0.370 (0.345) | 32.2x (27.8 to 48.3), -96.9% | 2.54x (1.92 to 3.42), -60.7% |
| zada-hedron-grinder | `buffers` | 15.11 (9.89) | 0.323 (0.303) | 36.8x (30.4 to 53.0), -97.3% | 2.92x (2.20 to 3.80), -65.8% |
| zada-hedron-grinder | `payment` | 15.11 (9.89) | 0.199 (0.187) | 60.7x (49.5 to 87.1), -98.4% | 4.69x (3.58 to 6.43), -78.7% |
| zada-hedron-grinder | `records` | 15.11 (9.89) | 0.185 (0.169) | 67.4x (55.4 to 93.2), -98.5% | 5.15x (3.83 to 7.09), -80.6% |
| zada-hedron-grinder | `threads` | 15.11 (9.89) | 0.186 (0.171) | 69.2x (52.9 to 88.6), -98.6% | 5.20x (3.85 to 6.85), -80.8% |
| broodfire-hatchery | `stage1` | 11.92 (11.25) | 1.145 (1.083) | 10.4x (8.37 to 14.4), -90.4% | 1 |
| broodfire-hatchery | `lto` | 11.92 (11.25) | 1.072 (1.002) | 11.1x (8.92 to 15.9), -91.0% | 1.07x (0.91 to 1.12), -6.2% |
| broodfire-hatchery | `ids` | 11.92 (11.25) | 0.522 (0.486) | 22.9x (18.0 to 32.7), -95.6% | 2.21x (1.97 to 2.77), -54.7% |
| broodfire-hatchery | `buffers` | 11.92 (11.25) | 0.473 (0.442) | 25.5x (21.1 to 32.4), -96.1% | 2.44x (2.10 to 3.10), -59.0% |
| broodfire-hatchery | `payment` | 11.92 (11.25) | 0.297 (0.278) | 40.1x (35.0 to 50.1), -97.5% | 3.89x (3.20 to 4.81), -74.3% |
| broodfire-hatchery | `records` | 11.92 (11.25) | 0.278 (0.259) | 43.3x (37.4 to 54.8), -97.7% | 4.15x (3.48 to 5.41), -75.9% |
| broodfire-hatchery | `threads` | 11.92 (11.25) | 0.277 (0.257) | 43.2x (39.8 to 55.4), -97.7% | 4.16x (3.53 to 5.31), -75.9% |

**The loops, one core, wall.** For `threads` the land checks and the tables are in none of its timers (Change 6).

| Deck | Binary | Python, s | Blood, s | Python over it | `stage1` over it |
|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 11.10 (9.49) | 1.102 (1.007) | 10.2x (2.84 to 22.6), -90.2% | 1 |
| anvil-chorus | `lto` | 11.10 (9.49) | 0.972 (0.913) | 10.9x (2.70 to 61.8), -90.8% | 1.09x (0.72 to 5.46), -8.1% |
| anvil-chorus | `ids` | 11.10 (9.49) | 0.413 (0.388) | 26.7x (11.4 to 205.2), -96.3% | 2.63x (1.46 to 29.5), -62.0% |
| anvil-chorus | `buffers` | 11.10 (9.49) | 0.351 (0.341) | 30.4x (13.4 to 229.3), -96.7% | 3.01x (1.29 to 35.1), -66.8% |
| anvil-chorus | `payment` | 11.10 (9.49) | 0.229 (0.215) | 46.3x (20.1 to 356.1), -97.8% | 4.67x (1.21 to 50.5), -78.6% |
| anvil-chorus | `records` | 11.10 (9.49) | 0.216 (0.203) | 50.7x (20.5 to 368.7), -98.0% | 5.04x (1.24 to 53.7), -80.2% |
| anvil-chorus | `threads` | 11.10 (9.49) | 0.214 (0.199) | 51.1x (23.4 to 154.8), -98.0% | 5.06x (1.33 to 54.5), -80.2% |
| zada-hedron-grinder | `stage1` | 17.75 (9.95) | 0.947 (0.878) | 13.1x (10.0 to 23.6), -92.3% | 1 |
| zada-hedron-grinder | `lto` | 17.75 (9.95) | 0.892 (0.814) | 14.0x (10.4 to 27.8), -92.8% | 1.08x (0.82 to 1.38), -7.5% |
| zada-hedron-grinder | `ids` | 17.75 (9.95) | 0.365 (0.338) | 32.6x (25.9 to 67.1), -96.9% | 2.55x (1.16 to 4.57), -60.8% |
| zada-hedron-grinder | `buffers` | 17.75 (9.95) | 0.318 (0.296) | 36.9x (29.5 to 72.3), -97.3% | 2.98x (1.43 to 4.95), -66.4% |
| zada-hedron-grinder | `payment` | 17.75 (9.95) | 0.192 (0.180) | 62.3x (47.0 to 121.6), -98.4% | 4.87x (2.63 to 8.79), -79.5% |
| zada-hedron-grinder | `records` | 17.75 (9.95) | 0.176 (0.158) | 74.9x (50.0 to 116.3), -98.7% | 5.47x (2.61 to 10.0), -81.7% |
| zada-hedron-grinder | `threads` | 17.75 (9.95) | 0.177 (0.160) | 73.4x (51.1 to 114.6), -98.6% | 5.53x (3.06 to 9.43), -81.9% |
| broodfire-hatchery | `stage1` | 11.96 (11.26) | 1.124 (1.063) | 10.6x (8.55 to 15.3), -90.6% | 1 |
| broodfire-hatchery | `lto` | 11.96 (11.26) | 1.056 (0.986) | 11.3x (8.81 to 17.0), -91.1% | 1.06x (0.90 to 1.14), -5.7% |
| broodfire-hatchery | `ids` | 11.96 (11.26) | 0.504 (0.470) | 23.9x (17.4 to 35.8), -95.8% | 2.25x (1.99 to 2.99), -55.5% |
| broodfire-hatchery | `buffers` | 11.96 (11.26) | 0.455 (0.425) | 26.6x (19.9 to 35.7), -96.2% | 2.49x (2.01 to 3.46), -59.8% |
| broodfire-hatchery | `payment` | 11.96 (11.26) | 0.279 (0.261) | 42.8x (35.8 to 56.9), -97.7% | 4.04x (3.14 to 5.51), -75.3% |
| broodfire-hatchery | `records` | 11.96 (11.26) | 0.249 (0.231) | 48.6x (39.3 to 65.4), -97.9% | 4.55x (3.53 to 6.34), -78.0% |
| broodfire-hatchery | `threads` | 11.96 (11.26) | 0.248 (0.230) | 48.5x (42.9 to 65.8), -97.9% | 4.55x (3.55 to 6.37), -78.0% |

**End to end, one core, CPU.**

| Deck | Binary | Python, s | Blood, s | Python over it | `stage1` over it |
|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 11.02 (9.49) | 1.163 (1.085) | 9.41x (7.47 to 12.1), -89.4% | 1 |
| anvil-chorus | `lto` | 11.02 (9.49) | 1.047 (0.988) | 10.2x (9.40 to 13.1), -90.2% | 1.08x (1.04 to 1.29), -7.6% |
| anvil-chorus | `ids` | 11.02 (9.49) | 0.488 (0.466) | 22.4x (20.4 to 27.2), -95.5% | 2.36x (2.14 to 2.80), -57.7% |
| anvil-chorus | `buffers` | 11.02 (9.49) | 0.431 (0.418) | 24.8x (22.5 to 30.9), -96.0% | 2.63x (2.36 to 3.24), -62.0% |
| anvil-chorus | `payment` | 11.02 (9.49) | 0.307 (0.291) | 34.7x (32.0 to 44.2), -97.1% | 3.72x (3.27 to 4.50), -73.1% |
| anvil-chorus | `records` | 11.02 (9.49) | 0.301 (0.284) | 36.7x (29.6 to 45.9), -97.3% | 3.87x (3.36 to 4.45), -74.2% |
| anvil-chorus | `threads` | 11.02 (9.49) | 0.297 (0.277) | 36.5x (33.2 to 45.7), -97.3% | 3.89x (3.38 to 4.60), -74.3% |
| zada-hedron-grinder | `stage1` | 15.12 (9.90) | 1.019 (0.950) | 11.9x (9.88 to 17.4), -91.6% | 1 |
| zada-hedron-grinder | `lto` | 15.12 (9.90) | 0.945 (0.885) | 12.5x (10.5 to 18.8), -92.0% | 1.07x (0.95 to 1.26), -6.9% |
| zada-hedron-grinder | `ids` | 15.12 (9.90) | 0.442 (0.412) | 26.5x (23.0 to 40.5), -96.2% | 2.28x (1.70 to 3.07), -56.1% |
| zada-hedron-grinder | `buffers` | 15.12 (9.90) | 0.399 (0.371) | 29.9x (24.9 to 43.5), -96.7% | 2.54x (1.90 to 3.37), -60.7% |
| zada-hedron-grinder | `payment` | 15.12 (9.90) | 0.271 (0.256) | 43.3x (36.2 to 64.1), -97.7% | 3.68x (2.76 to 5.07), -72.9% |
| zada-hedron-grinder | `records` | 15.12 (9.90) | 0.255 (0.237) | 47.5x (38.2 to 67.0), -97.9% | 3.97x (2.84 to 5.44), -74.8% |
| zada-hedron-grinder | `threads` | 15.12 (9.90) | 0.256 (0.239) | 48.1x (38.2 to 64.4), -97.9% | 3.99x (2.84 to 5.33), -74.9% |
| broodfire-hatchery | `stage1` | 11.93 (11.26) | 1.360 (1.289) | 8.80x (6.98 to 12.1), -88.6% | 1 |
| broodfire-hatchery | `lto` | 11.93 (11.26) | 1.285 (1.208) | 9.24x (7.36 to 13.3), -89.2% | 1.06x (0.92 to 1.11), -5.2% |
| broodfire-hatchery | `ids` | 11.93 (11.26) | 0.733 (0.691) | 16.3x (12.5 to 23.2), -93.9% | 1.86x (1.71 to 2.34), -46.2% |
| broodfire-hatchery | `buffers` | 11.93 (11.26) | 0.684 (0.648) | 17.5x (14.2 to 22.4), -94.3% | 1.99x (1.72 to 2.55), -49.6% |
| broodfire-hatchery | `payment` | 11.93 (11.26) | 0.509 (0.482) | 23.4x (19.9 to 29.0), -95.7% | 2.66x (2.16 to 3.35), -62.4% |
| broodfire-hatchery | `records` | 11.93 (11.26) | 0.492 (0.464) | 24.4x (20.8 to 31.0), -95.9% | 2.78x (2.26 to 3.58), -64.0% |
| broodfire-hatchery | `threads` | 11.93 (11.26) | 0.490 (0.460) | 24.4x (22.3 to 31.7), -95.9% | 2.79x (2.28 to 3.62), -64.2% |

**End to end, one core, wall.**

| Deck | Binary | Python, s | Blood, s | Python over it | `stage1` over it |
|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 11.11 (9.50) | 1.186 (1.086) | 9.46x (2.60 to 21.5), -89.4% | 1 |
| anvil-chorus | `lto` | 11.11 (9.50) | 1.051 (0.990) | 10.1x (2.36 to 58.8), -90.1% | 1.08x (0.68 to 5.59), -7.6% |
| anvil-chorus | `ids` | 11.11 (9.50) | 0.493 (0.466) | 22.3x (9.18 to 170.8), -95.5% | 2.37x (1.39 to 25.9), -57.8% |
| anvil-chorus | `buffers` | 11.11 (9.50) | 0.433 (0.419) | 24.7x (11.5 to 181.6), -95.9% | 2.62x (1.16 to 30.3), -61.9% |
| anvil-chorus | `payment` | 11.11 (9.50) | 0.308 (0.292) | 34.4x (13.3 to 269.1), -97.1% | 3.70x (0.87 to 39.7), -73.0% |
| anvil-chorus | `records` | 11.11 (9.50) | 0.305 (0.284) | 36.0x (13.0 to 259.8), -97.2% | 3.85x (0.84 to 40.4), -74.0% |
| anvil-chorus | `threads` | 11.11 (9.50) | 0.299 (0.278) | 36.3x (18.9 to 110.5), -97.2% | 3.88x (1.16 to 42.4), -74.2% |
| zada-hedron-grinder | `stage1` | 17.75 (9.96) | 1.034 (0.955) | 11.9x (9.18 to 21.7), -91.6% | 1 |
| zada-hedron-grinder | `lto` | 17.75 (9.96) | 0.972 (0.889) | 12.4x (9.44 to 25.3), -91.9% | 1.07x (0.83 to 1.35), -6.8% |
| zada-hedron-grinder | `ids` | 17.75 (9.96) | 0.444 (0.413) | 25.9x (19.5 to 54.9), -96.1% | 2.26x (1.07 to 4.14), -55.8% |
| zada-hedron-grinder | `buffers` | 17.75 (9.96) | 0.405 (0.372) | 28.9x (23.3 to 58.0), -96.5% | 2.54x (1.26 to 4.48), -60.7% |
| zada-hedron-grinder | `payment` | 17.75 (9.96) | 0.273 (0.257) | 43.6x (33.3 to 86.2), -97.7% | 3.68x (1.91 to 6.84), -72.9% |
| zada-hedron-grinder | `records` | 17.75 (9.96) | 0.258 (0.238) | 49.3x (31.8 to 77.8), -98.0% | 3.97x (1.73 to 7.35), -74.8% |
| zada-hedron-grinder | `threads` | 17.75 (9.96) | 0.261 (0.240) | 47.0x (30.5 to 78.2), -97.9% | 3.98x (2.10 to 7.13), -74.9% |
| broodfire-hatchery | `stage1` | 11.97 (11.27) | 1.363 (1.291) | 8.77x (6.96 to 12.7), -88.6% | 1 |
| broodfire-hatchery | `lto` | 11.97 (11.27) | 1.290 (1.210) | 9.24x (7.15 to 14.0), -89.2% | 1.05x (0.91 to 1.12), -4.8% |
| broodfire-hatchery | `ids` | 11.97 (11.27) | 0.735 (0.692) | 16.3x (11.5 to 24.5), -93.9% | 1.86x (1.66 to 2.46), -46.2% |
| broodfire-hatchery | `buffers` | 11.97 (11.27) | 0.685 (0.649) | 17.6x (13.0 to 23.8), -94.3% | 1.98x (1.64 to 2.80), -49.4% |
| broodfire-hatchery | `payment` | 11.97 (11.27) | 0.510 (0.484) | 23.5x (18.8 to 30.6), -95.7% | 2.66x (2.03 to 3.60), -62.4% |
| broodfire-hatchery | `records` | 11.97 (11.27) | 0.494 (0.466) | 24.5x (19.6 to 32.8), -95.9% | 2.77x (2.10 to 3.87), -64.0% |
| broodfire-hatchery | `threads` | 11.97 (11.27) | 0.490 (0.461) | 24.4x (21.3 to 33.7), -95.9% | 2.79x (2.11 to 3.97), -64.1% |

**Parallel, CPU**: 16 workers of Python, 16 processes of Blood of one chunk and one thread each.

| Deck | Binary | Python, s | Blood, s | Python over it | `stage1` over it |
|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 14.98 (14.02) | 1.424 (1.343) | 10.7x (9.65 to 11.5), -90.6% | 1 |
| anvil-chorus | `lto` | 14.98 (14.02) | 1.346 (1.245) | 11.5x (10.5 to 12.3), -91.3% | 1.08x (0.99 to 1.12), -7.1% |
| anvil-chorus | `ids` | 14.98 (14.02) | 0.634 (0.583) | 23.9x (20.3 to 27.1), -95.8% | 2.23x (2.07 to 2.52), -55.1% |
| anvil-chorus | `buffers` | 14.98 (14.02) | 0.590 (0.535) | 26.1x (22.0 to 30.3), -96.2% | 2.44x (2.24 to 2.82), -59.1% |
| anvil-chorus | `payment` | 14.98 (14.02) | 0.439 (0.389) | 34.1x (29.9 to 41.2), -97.1% | 3.23x (2.77 to 3.84), -69.0% |
| anvil-chorus | `records` | 14.98 (14.02) | 0.415 (0.365) | 36.4x (31.8 to 42.1), -97.2% | 3.44x (2.90 to 3.92), -70.9% |
| anvil-chorus | `threads` | 14.98 (14.02) | 0.435 (0.378) | 35.7x (31.6 to 37.8), -97.2% | 3.35x (2.96 to 3.84), -70.1% |
| zada-hedron-grinder | `stage1` | 14.97 (14.18) | 1.239 (1.180) | 12.1x (11.5 to 13.7), -91.7% | 1 |
| zada-hedron-grinder | `lto` | 14.97 (14.18) | 1.153 (1.105) | 13.1x (12.1 to 15.4), -92.3% | 1.07x (1.03 to 1.16), -6.1% |
| zada-hedron-grinder | `ids` | 14.97 (14.18) | 0.583 (0.545) | 25.8x (21.8 to 30.6), -96.1% | 2.09x (1.89 to 2.31), -52.2% |
| zada-hedron-grinder | `buffers` | 14.97 (14.18) | 0.532 (0.497) | 28.2x (23.5 to 33.9), -96.5% | 2.33x (2.04 to 2.56), -57.1% |
| zada-hedron-grinder | `payment` | 14.97 (14.18) | 0.393 (0.353) | 38.2x (32.1 to 45.7), -97.4% | 3.07x (2.65 to 3.45), -67.4% |
| zada-hedron-grinder | `records` | 14.97 (14.18) | 0.362 (0.329) | 41.4x (36.9 to 49.0), -97.6% | 3.46x (2.77 to 3.75), -71.1% |
| zada-hedron-grinder | `threads` | 14.97 (14.18) | 0.373 (0.331) | 40.8x (33.9 to 45.9), -97.5% | 3.32x (2.75 to 3.65), -69.8% |
| broodfire-hatchery | `stage1` | 18.07 (16.94) | 1.696 (1.626) | 10.6x (10.1 to 11.2), -90.6% | 1 |
| broodfire-hatchery | `lto` | 18.07 (16.94) | 1.594 (1.537) | 11.3x (10.7 to 11.9), -91.1% | 1.06x (1.00 to 1.13), -5.6% |
| broodfire-hatchery | `ids` | 18.07 (16.94) | 0.913 (0.879) | 19.7x (18.7 to 20.5), -94.9% | 1.84x (1.75 to 1.96), -45.6% |
| broodfire-hatchery | `buffers` | 18.07 (16.94) | 0.864 (0.819) | 20.7x (19.6 to 21.6), -95.2% | 1.96x (1.86 to 2.05), -49.1% |
| broodfire-hatchery | `payment` | 18.07 (16.94) | 0.654 (0.615) | 27.4x (26.0 to 29.5), -96.4% | 2.59x (2.42 to 2.82), -61.4% |
| broodfire-hatchery | `records` | 18.07 (16.94) | 0.619 (0.583) | 28.9x (26.4 to 30.8), -96.5% | 2.72x (2.43 to 2.94), -63.3% |
| broodfire-hatchery | `threads` | 18.07 (16.94) | 0.616 (0.586) | 28.9x (26.0 to 30.6), -96.5% | 2.75x (2.44 to 2.92), -63.6% |

**Parallel, wall.**

| Deck | Binary | Python, s | Blood, s | Python over it | `stage1` over it |
|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 1.60 (0.99) | 0.198 (0.163) | 8.07x (3.95 to 12.3), -87.6% | 1 |
| anvil-chorus | `lto` | 1.60 (0.99) | 0.199 (0.159) | 8.03x (5.34 to 13.6), -87.6% | 1.04x (0.71 to 1.51), -4.2% |
| anvil-chorus | `ids` | 1.60 (0.99) | 0.143 (0.116) | 11.0x (5.93 to 21.4), -90.9% | 1.42x (1.17 to 2.27), -29.6% |
| anvil-chorus | `buffers` | 1.60 (0.99) | 0.147 (0.112) | 10.9x (6.06 to 22.3), -90.8% | 1.42x (1.03 to 2.27), -29.6% |
| anvil-chorus | `payment` | 1.60 (0.99) | 0.139 (0.109) | 12.0x (7.08 to 22.9), -91.6% | 1.42x (1.07 to 2.87), -29.7% |
| anvil-chorus | `records` | 1.60 (0.99) | 0.131 (0.111) | 11.6x (7.54 to 21.4), -91.4% | 1.47x (1.17 to 2.64), -32.1% |
| anvil-chorus | `threads` | 1.60 (0.99) | 0.148 (0.112) | 11.3x (6.78 to 16.7), -91.1% | 1.42x (0.83 to 2.69), -29.8% |
| zada-hedron-grinder | `stage1` | 1.38 (0.98) | 0.172 (0.149) | 7.82x (6.19 to 18.2), -87.2% | 1 |
| zada-hedron-grinder | `lto` | 1.38 (0.98) | 0.166 (0.146) | 8.24x (5.73 to 21.0), -87.9% | 1.03x (0.80 to 1.75), -2.9% |
| zada-hedron-grinder | `ids` | 1.38 (0.98) | 0.128 (0.112) | 10.9x (5.68 to 26.7), -90.9% | 1.33x (0.90 to 1.95), -24.8% |
| zada-hedron-grinder | `buffers` | 1.38 (0.98) | 0.131 (0.111) | 10.8x (4.93 to 27.0), -90.8% | 1.35x (0.78 to 1.78), -26.1% |
| zada-hedron-grinder | `payment` | 1.38 (0.98) | 0.133 (0.107) | 11.0x (4.43 to 26.6), -90.9% | 1.35x (0.70 to 1.81), -26.0% |
| zada-hedron-grinder | `records` | 1.38 (0.98) | 0.130 (0.106) | 11.1x (7.77 to 25.1), -91.0% | 1.39x (1.03 to 1.82), -28.0% |
| zada-hedron-grinder | `threads` | 1.38 (0.98) | 0.133 (0.107) | 10.9x (4.55 to 24.7), -90.9% | 1.37x (0.72 to 2.03), -27.2% |
| broodfire-hatchery | `stage1` | 1.32 (1.18) | 0.332 (0.306) | 3.95x (3.41 to 4.76), -74.7% | 1 |
| broodfire-hatchery | `lto` | 1.32 (1.18) | 0.325 (0.304) | 4.01x (3.36 to 4.88), -75.1% | 1.00x (0.88 to 1.26), -0.5% |
| broodfire-hatchery | `ids` | 1.32 (1.18) | 0.278 (0.260) | 4.78x (3.40 to 5.90), -79.1% | 1.18x (0.95 to 1.47), -15.5% |
| broodfire-hatchery | `buffers` | 1.32 (1.18) | 0.280 (0.253) | 4.75x (4.25 to 5.99), -78.9% | 1.20x (1.08 to 1.44), -16.7% |
| broodfire-hatchery | `payment` | 1.32 (1.18) | 0.263 (0.247) | 5.02x (4.28 to 6.04), -80.1% | 1.26x (1.12 to 1.46), -20.7% |
| broodfire-hatchery | `records` | 1.32 (1.18) | 0.270 (0.243) | 4.97x (3.39 to 5.44), -79.9% | 1.25x (0.86 to 1.50), -20.1% |
| broodfire-hatchery | `threads` | 1.32 (1.18) | 0.265 (0.245) | 4.93x (4.30 to 5.79), -79.7% | 1.25x (1.07 to 1.51), -20.1% |

**One process** of `threads` on 16 threads, beside Python's 16 workers once more, end to end. A block of groups of its own: not paired with the tables above.

| Deck | Python, CPU s | Blood, CPU s | Python over it | Python, wall s | Blood, wall s | Python over it |
|---|---|---|---|---|---|---|
| anvil-chorus | 14.27 (13.93) | 0.320 (0.304) | 45.9x (42.5 to 49.6), -97.8% | 1.08 (0.92) | 0.107 (0.088) | 11.0x (7.85 to 29.0), -90.9% |
| zada-hedron-grinder | 14.33 (14.19) | 0.269 (0.262) | 53.1x (51.2 to 55.1), -98.1% | 1.00 (0.94) | 0.093 (0.087) | 10.8x (9.47 to 13.2), -90.7% |
| broodfire-hatchery | 17.84 (16.31) | 0.543 (0.509) | 32.4x (31.3 to 34.0), -96.9% | 1.43 (1.07) | 0.282 (0.233) | 5.12x (4.32 to 6.17), -80.5% |

**Peak memory**, MiB, medians of the highest resident size of each process. "Python's" is Python's side: its own process and, in parallel, its largest worker. "Blood's Python process": before the timed part, and at its highest. "Sum" is of the 16 binaries' peaks, an upper bound of what they held at once, as is "at most", the median of each sample's own sum of its Python process and its binaries.

| Deck | Layout | Binary | Python's | Blood's Python process | Largest binary | `stage1` over it | Sum | `stage1` over it | At most, both |
|---|---|---|---|---|---|---|---|---|---|
| anvil-chorus | one core | `stage1` | 86.9 | 37.8; 89.1 | 18.8 | 1 | 18.8 | the same | 107.9 |
| anvil-chorus | one core | `lto` | 86.9 | 37.9; 89.1 | 18.3 | 1.00x (0.86 to 1.19), +0.1% | 18.3 | the same | 108.1 |
| anvil-chorus | one core | `ids` | 86.9 | 37.8; 89.5 | 17.9 | 1.00x (0.85 to 1.19), -0.2% | 17.9 | the same | 108.6 |
| anvil-chorus | one core | `buffers` | 86.9 | 37.8; 89.1 | 17.8 | 1.00x (0.91 to 1.19), +0.2% | 17.8 | the same | 108.3 |
| anvil-chorus | one core | `payment` | 86.9 | 37.9; 89.4 | 18.3 | 1.00x (0.85 to 1.19), -0.3% | 18.3 | the same | 107.9 |
| anvil-chorus | one core | `records` | 86.9 | 37.9; 90.1 | 15.0 | 1.21x (1.09 to 1.43), -17.2% | 15.0 | the same | 105.2 |
| anvil-chorus | one core | `threads` | 86.9 | 37.9; 90.1 | 9.6 | 2.08x (1.54 to 2.49), -51.9% | 9.6 | the same | 100.1 |
| anvil-chorus | parallel | `stage1` | 84.8; 40.3 | 38.0; 86.5 | 6.4 | 1 | 95.0 | 1 | 181.8 |
| anvil-chorus | parallel | `lto` | 84.8; 40.3 | 38.0; 86.8 | 6.4 | 1.00x (0.98 to 1.01), +0.1% | 94.9 | 1.00x (0.95 to 1.07), -0.3% | 181.7 |
| anvil-chorus | parallel | `ids` | 84.8; 40.3 | 38.1; 87.6 | 6.5 | -1.01x (0.98 to 1.00), +1.0% | 95.3 | 1.00x (0.96 to 1.06), +0.2% | 182.8 |
| anvil-chorus | parallel | `buffers` | 84.8; 40.3 | 38.1; 86.9 | 6.5 | -1.01x (0.98 to 1.00), +1.5% | 96.0 | -1.01x (0.95 to 1.05), +1.1% | 183.2 |
| anvil-chorus | parallel | `payment` | 84.8; 40.3 | 38.1; 86.9 | 6.5 | -1.01x (0.98 to 1.00), +1.2% | 94.1 | 1.01x (0.94 to 1.07), -0.7% | 181.4 |
| anvil-chorus | parallel | `records` | 84.8; 40.3 | 38.1; 86.8 | 3.9 | 1.65x (1.63 to 1.69), -39.5% | 60.6 | 1.57x (1.52 to 1.63), -36.2% | 147.5 |
| anvil-chorus | parallel | `threads` | 84.8; 40.3 | 38.2; 87.6 | 4.0 | 1.59x (1.57 to 1.61), -37.0% | 63.3 | 1.50x (1.46 to 1.56), -33.4% | 150.8 |
| anvil-chorus | one process | `threads` | 83.4; 40.3 | 37.9; 89.5 | 20.9 | not in this layout | 20.9 | the same | 110.9 |
| zada-hedron-grinder | one core | `stage1` | 87.8 | 37.9; 90.4 | 18.9 | 1 | 18.9 | the same | 110.4 |
| zada-hedron-grinder | one core | `lto` | 87.8 | 37.9; 90.9 | 19.2 | -1.02x (0.84 to 1.22), +2.3% | 19.2 | the same | 110.2 |
| zada-hedron-grinder | one core | `ids` | 87.8 | 37.9; 91.0 | 18.9 | 1.00x (0.89 to 1.13), 0.0% | 18.9 | the same | 110.3 |
| zada-hedron-grinder | one core | `buffers` | 87.8 | 37.9; 90.6 | 19.1 | 1.00x (0.90 to 1.12), 0.0% | 19.1 | the same | 109.9 |
| zada-hedron-grinder | one core | `payment` | 87.8 | 37.9; 90.4 | 18.4 | 1.02x (0.81 to 1.20), -2.1% | 18.4 | the same | 108.9 |
| zada-hedron-grinder | one core | `records` | 87.8 | 37.9; 90.4 | 15.2 | 1.24x (1.05 to 1.44), -19.3% | 15.2 | the same | 105.3 |
| zada-hedron-grinder | one core | `threads` | 87.8 | 38.1; 90.4 | 9.8 | 2.02x (1.41 to 2.47), -50.5% | 9.8 | the same | 100.0 |
| zada-hedron-grinder | parallel | `stage1` | 84.3; 40.2 | 38.1; 86.4 | 6.4 | 1 | 95.1 | 1 | 183.0 |
| zada-hedron-grinder | parallel | `lto` | 84.3; 40.2 | 38.1; 85.7 | 6.4 | -1.01x (0.99 to 1.01), +0.7% | 95.5 | 1.00x (0.96 to 1.03), -0.2% | 181.2 |
| zada-hedron-grinder | parallel | `ids` | 84.3; 40.2 | 38.0; 86.2 | 6.5 | -1.01x (0.98 to 1.00), +1.2% | 94.6 | 1.00x (0.95 to 1.04), -0.2% | 181.0 |
| zada-hedron-grinder | parallel | `buffers` | 84.3; 40.2 | 38.0; 86.5 | 6.5 | -1.02x (0.97 to 0.99), +2.0% | 95.3 | 1.00x (0.94 to 1.04), +0.2% | 182.2 |
| zada-hedron-grinder | parallel | `payment` | 84.3; 40.2 | 38.0; 86.5 | 6.4 | -1.01x (0.98 to 1.04), +1.0% | 93.1 | 1.02x (0.96 to 1.08), -1.6% | 179.5 |
| zada-hedron-grinder | parallel | `records` | 84.3; 40.2 | 38.0; 85.7 | 3.9 | 1.65x (1.62 to 1.67), -39.2% | 60.7 | 1.57x (1.52 to 1.62), -36.2% | 146.4 |
| zada-hedron-grinder | parallel | `threads` | 84.3; 40.2 | 38.0; 86.2 | 4.0 | 1.58x (1.56 to 1.60), -36.6% | 63.5 | 1.50x (1.45 to 1.54), -33.1% | 149.8 |
| zada-hedron-grinder | one process | `threads` | 83.4; 40.2 | 37.9; 90.3 | 21.5 | not in this layout | 21.5 | the same | 112.0 |
| broodfire-hatchery | one core | `stage1` | 175.8 | 37.9; 187.7 | 39.3 | 1 | 39.3 | the same | 226.9 |
| broodfire-hatchery | one core | `lto` | 175.8 | 37.9; 187.7 | 39.3 | 1.00x (0.79 to 1.10), 0.0% | 39.3 | the same | 227.0 |
| broodfire-hatchery | one core | `ids` | 175.8 | 37.9; 187.7 | 39.3 | 1.00x (0.87 to 1.40), 0.0% | 39.3 | the same | 226.9 |
| broodfire-hatchery | one core | `buffers` | 175.8 | 37.9; 187.7 | 39.3 | 1.00x (0.82 to 1.40), +0.1% | 39.3 | the same | 227.0 |
| broodfire-hatchery | one core | `payment` | 175.8 | 37.9; 187.6 | 39.2 | 1.00x (0.74 to 1.33), 0.0% | 39.2 | the same | 226.9 |
| broodfire-hatchery | one core | `records` | 175.8 | 37.9; 187.7 | 30.4 | 1.29x (1.23 to 1.82), -22.6% | 30.4 | the same | 218.1 |
| broodfire-hatchery | one core | `threads` | 175.8 | 37.9; 187.7 | 16.5 | 2.39x (2.29 to 3.36), -58.2% | 16.5 | the same | 204.1 |
| broodfire-hatchery | parallel | `stage1` | 167.2; 53.7 | 37.9; 173.4 | 13.6 | 1 | 200.1 | 1 | 374.0 |
| broodfire-hatchery | parallel | `lto` | 167.2; 53.7 | 37.9; 173.2 | 13.6 | 1.00x (0.97 to 1.03), +0.1% | 200.7 | 1.00x (0.93 to 1.10), +0.4% | 373.7 |
| broodfire-hatchery | parallel | `ids` | 167.2; 53.7 | 37.9; 173.9 | 13.7 | 1.00x (0.96 to 1.03), +0.5% | 199.2 | 1.02x (0.94 to 1.06), -1.6% | 372.7 |
| broodfire-hatchery | parallel | `buffers` | 167.2; 53.7 | 37.9; 173.2 | 13.7 | -1.01x (0.96 to 1.03), +0.8% | 199.5 | 1.00x (0.93 to 1.08), +0.1% | 373.2 |
| broodfire-hatchery | parallel | `payment` | 167.2; 53.7 | 37.9; 172.7 | 13.7 | 1.00x (0.96 to 1.03), +0.3% | 194.1 | 1.04x (0.95 to 1.09), -4.3% | 365.9 |
| broodfire-hatchery | parallel | `records` | 167.2; 53.7 | 37.9; 173.3 | 4.4 | 3.10x (3.07 to 3.20), -67.7% | 69.0 | 2.90x (2.75 to 3.04), -65.5% | 242.3 |
| broodfire-hatchery | parallel | `threads` | 167.2; 53.7 | 37.9; 172.1 | 4.5 | 2.99x (2.96 to 3.08), -66.6% | 71.6 | 2.79x (2.66 to 2.92), -64.1% | 243.8 |
| broodfire-hatchery | one process | `threads` | 167.3; 53.5 | 38.0; 188.0 | 32.5 | not in this layout | 32.5 | the same | 220.6 |

**The binary's own process** on one core, wall and CPU: the engine's CPU above is the second. Medians, the least in brackets.

| Deck | `stage1` | `lto` | `ids` | `buffers` | `payment` | `records` | `threads` |
|---|---|---|---|---|---|---|---|
| anvil-chorus | 1.115 (1.018); 1.089 (1.015) | 0.982 (0.923); 0.975 (0.920) | 0.424 (0.399); 0.417 (0.396) | 0.361 (0.351); 0.358 (0.347) | 0.239 (0.225); 0.236 (0.222) | 0.231 (0.217); 0.225 (0.214) | 0.229 (0.213); 0.224 (0.210) |
| zada-hedron-grinder | 0.962 (0.889); 0.944 (0.883) | 0.904 (0.825); 0.874 (0.818) | 0.375 (0.348); 0.370 (0.345) | 0.331 (0.306); 0.323 (0.303) | 0.204 (0.191); 0.199 (0.187) | 0.191 (0.172); 0.185 (0.169) | 0.192 (0.174); 0.186 (0.171) |
| broodfire-hatchery | 1.150 (1.088); 1.145 (1.083) | 1.078 (1.007); 1.072 (1.002) | 0.526 (0.490); 0.522 (0.486) | 0.476 (0.447); 0.473 (0.442) | 0.301 (0.282); 0.297 (0.278) | 0.282 (0.263); 0.278 (0.259) | 0.281 (0.261); 0.277 (0.257) |

**In parallel, less is gained than on one core.** From `stage1` to `threads` the CPU time falls by 70, 70 and 64%, the wall time by 30, 27 and 20% (1.42, 1.37 and 1.25x). Against Python the wall time is 11.3, 10.9 and 4.93 times as fast, where the CPU time is 35.7, 40.8 and 28.9 times less. What the adapter does in Python, which no change touches, is the likely reason (inferred for the wall time). Of the CPU time its share is measured: a sample's figure less that of its 16 binaries is 0.130, 0.128 and 0.274 s with `stage1`, 9.1, 10.5 and 16.2% of the whole, and 0.143, 0.128 and 0.269 s with `threads`, 32.5, 35.2 and 43.4% (medians; `final_run_steps_run2.txt`, part 9).

**`threads` as 16 processes on one thread each, against `records`: no consistent speed-up observed.** CPU time -1.02x, -1.03x and 1.00x (+1.8, +2.9 and -0.2%), as ratios 1.0179 (1.0036 to 1.0340), 1.0289 (1.0085 to 1.0450) and 0.9981 (0.9844 to 1.0134), median and 95% interval; wall time -1.02x, -1.01x and 1.01x (+1.9, +1.0 and -0.8%), as ratios 1.0193 (1.0007 to 1.0670), 1.0103 (0.9660 to 1.0855) and 0.9917 (0.9671 to 1.0093); the largest process 4% larger on each (3.9 to 4.0, 3.9 to 4.0 and 4.4 to 4.5 MiB). No control stands beside these. Its cause was not measured. It is the layout that `threads` was made to replace.

**One process on 16 threads against 16 processes** was not measured again: the table One process gives it against Python alone. The figures are change 6's, of 2026-12-29 (Change 6, threads): the binaries' wall time 75 to 28, 72 to 26 and 126 to 41 ms (2.7, 2.8 and 3.0x, or 63, 64 and 67% less; `compare_layouts_records_threads_run2.json`, load 6 to 7), the whole request with the adapter 152 to 97, 150 to 96 and 364 to 249 ms (1.6, 1.5 and 1.5x). Memory, a conditional estimate and no guaranteed saving: by resident size an estimated 22 and 24% less than the 16 held at once on anvil-chorus and zada-hedron-grinder (the median pair; the weak ends of the intervals are 15 and 18%), only if no living process's size fell by more than 48 KiB between two readings, which is observed and not guaranteed; not decided on broodfire-hatchery, by footprint on any deck, or at 400,000 games.

**Outside the binary**: the adapter's part of an end-to-end figure (the request built, the answer read and checked, the merge), which stage 1b leaves as it is. The plan leaves the answer's format to stage 3 and asks for this share. Each sample's figure less its binary's, medians, and its share of the figure:

| Deck | `stage1`, one core, CPU | `threads`, one core, CPU | `threads`, one process on 16 threads, wall |
|---|---|---|---|
| anvil-chorus | 0.072 s, 6% | 0.073 s, 25% | 0.080 s, 73% |
| zada-hedron-grinder | 0.074 s, 7% | 0.071 s, 29% | 0.070 s, 76% |
| broodfire-hatchery | 0.212 s, 16% | 0.212 s, 44% | 0.239 s, 86% |

**Python's two regimes.** On zada-hedron-grinder Python's CPU on one core lies at 9.9 to 11.1 s in 9 groups (1 to 3 and 14 to 19) and at 12.9 to 17.5 in the other 23, in turns that last minutes; its median, 15.11 s, belongs to the second. The other decks have such groups too, fewer. The binaries do not slow down as much, so the ratio against Python hangs on how many slow groups there are, and that against stage 1 hardly. The groups parted at 12.5 s of Python's CPU, medians:

| Deck | Python's CPU | Groups | Load, median | Python over `stage1` | Python over `threads` | `stage1` over `threads` |
|---|---|---|---|---|---|---|
| anvil-chorus | 10.24 s | 20 | 9.9 | 9.7 | 47.2 | 4.80 |
| anvil-chorus | 13.68 s | 12 | 29.7 | 10.7 | 54.5 | 5.07 |
| zada-hedron-grinder | 10.31 s | 9 | 14.0 | 11.3 | 58.9 | 5.25 |
| zada-hedron-grinder | 15.65 s | 23 | 16.3 | 14.1 | 74.0 | 5.15 |
| broodfire-hatchery | 11.87 s | 25 | 5.6 | 10.4 | 43.1 | 4.15 |
| broodfire-hatchery | 15.24 s | 7 | 8.0 | 10.7 | 52.3 | 4.47 |

The parting is by Python's own figure, which leans the ratios down in the first and up in the second. The cause was not measured; the load does not tell the two apart on zada-hedron-grinder. The first of each deck's rows is the careful reading: 47, 59 and 43 times. End to end the same groups give, for `threads`, 35.4, 42.2 and 24.3 times in CPU and 35.5, 42.3 and 24.2 in wall time (`final_run_steps_run2.txt`, part 3).

**The chained ratios beside the direct ones.** Until now a binary's gain on stage 1 was the product of the changes' ratios, each from a run of its own. CPU of the binary on one core: chained from the runs that the table Stage 1b so far quotes, and from there on to Python by stage 1's run 2; direct, off this run's 32 groups; medians with 95% intervals (each run's pairs drawn again by itself for the chain). Peak memory is not chained.

| Deck | Binary | `stage1` over it, chained | Direct | Direct against chained | Python over it, chained | Direct | Direct against chained |
|---|---|---|---|---|---|---|---|
| anvil-chorus | `stage1` | 1 | 1 | none | 10.3 (9.56 to 10.3) | 10.0 (9.67 to 10.5) | -2.0%, overlap |
| anvil-chorus | `lto` | 1.08 (1.07 to 1.09) | 1.09 (1.08 to 1.09) | +0.8%, overlap | 11.1 (10.3 to 11.2) | 11.0 (10.6 to 11.4) | -0.9%, overlap |
| anvil-chorus | `ids` | 2.58 (2.54 to 2.65) | 2.61 (2.58 to 2.69) | +1.0%, overlap | 26.5 (24.5 to 27.3) | 26.2 (25.2 to 28.2) | -1.1%, overlap |
| anvil-chorus | `buffers` | 2.88 (2.81 to 3.00) | 2.98 (2.94 to 3.04) | +3.1%, overlap | 29.6 (27.3 to 30.9) | 29.8 (29.2 to 31.2) | +0.8%, overlap |
| anvil-chorus | `payment` | 4.46 (4.32 to 4.65) | 4.58 (4.50 to 4.75) | +2.6%, overlap | 45.8 (42.1 to 47.9) | 45.2 (44.6 to 49.6) | -1.2%, overlap |
| anvil-chorus | `records` | 4.72 (4.57 to 4.94) | 4.83 (4.78 to 5.04) | +2.4%, overlap | 48.4 (44.5 to 50.9) | 48.3 (46.8 to 52.0) | -0.2%, overlap |
| anvil-chorus | `threads` | 4.72 (4.58 to 4.99) | 4.87 (4.81 to 5.03) | +3.1%, overlap | 48.4 (44.7 to 51.3) | 48.4 (47.3 to 53.2) | +0.0%, overlap |
| zada-hedron-grinder | `stage1` | 1 | 1 | none | 12.1 (11.4 to 12.6) | 12.9 (12.1 to 14.5) | +6.4%, overlap |
| zada-hedron-grinder | `lto` | 1.09 (1.07 to 1.09) | 1.08 (1.07 to 1.10) | -0.4%, overlap | 13.2 (12.3 to 13.7) | 13.7 (13.0 to 17.1) | +3.9%, overlap |
| zada-hedron-grinder | `ids` | 2.57 (2.52 to 2.61) | 2.54 (2.47 to 2.58) | -1.0%, overlap | 31.1 (29.0 to 32.5) | 32.2 (30.4 to 38.8) | +3.5%, overlap |
| zada-hedron-grinder | `buffers` | 2.90 (2.83 to 2.99) | 2.92 (2.87 to 2.96) | +1.0%, overlap | 35.1 (32.6 to 36.9) | 36.8 (35.2 to 45.3) | +5.0%, overlap |
| zada-hedron-grinder | `payment` | 4.66 (4.55 to 4.82) | 4.69 (4.55 to 4.80) | +0.6%, overlap | 56.4 (52.5 to 59.6) | 60.7 (56.6 to 74.1) | +7.5%, overlap |
| zada-hedron-grinder | `records` | 5.24 (5.08 to 5.42) | 5.15 (5.02 to 5.21) | -1.6%, overlap | 63.4 (58.6 to 66.8) | 67.4 (62.0 to 78.9) | +6.2%, overlap |
| zada-hedron-grinder | `threads` | 5.40 (5.18 to 5.67) | 5.20 (5.05 to 5.28) | -3.6%, overlap | 65.4 (60.0 to 69.5) | 69.2 (63.8 to 76.6) | +5.8%, overlap |
| broodfire-hatchery | `stage1` | 1 | 1 | none | 11.2 (11.1 to 11.5) | 10.4 (10.4 to 10.5) | -6.5%, apart |
| broodfire-hatchery | `lto` | 1.07 (1.07 to 1.08) | 1.07 (1.06 to 1.07) | -0.6%, overlap | 12.0 (11.9 to 12.4) | 11.1 (11.0 to 11.2) | -7.3%, apart |
| broodfire-hatchery | `ids` | 2.27 (2.23 to 2.29) | 2.21 (2.19 to 2.23) | -2.7%, overlap | 25.3 (24.8 to 26.2) | 22.9 (22.7 to 23.3) | -9.3%, apart |
| broodfire-hatchery | `buffers` | 2.48 (2.44 to 2.52) | 2.44 (2.40 to 2.46) | -1.8%, overlap | 27.7 (27.1 to 28.7) | 25.5 (25.1 to 25.8) | -8.0%, apart |
| broodfire-hatchery | `payment` | 3.96 (3.86 to 4.05) | 3.89 (3.83 to 3.92) | -1.9%, overlap | 44.2 (43.0 to 46.1) | 40.1 (39.9 to 40.8) | -9.2%, apart |
| broodfire-hatchery | `records` | 4.36 (4.23 to 4.46) | 4.15 (4.11 to 4.22) | -4.9%, apart | 48.6 (47.2 to 50.8) | 43.3 (42.9 to 44.4) | -11.0%, apart |
| broodfire-hatchery | `threads` | 4.41 (4.27 to 4.53) | 4.16 (4.13 to 4.21) | -5.8%, apart | 49.2 (47.6 to 51.4) | 43.2 (42.7 to 43.9) | -12.1%, apart |

- **Against stage 1**: anvil-chorus agrees (the direct ratio 0.8 to 3.1% above the chained), zada-hedron-grinder agrees (3.6% below to 1.0% above), and broodfire-hatchery agrees up to `payment` (0.6 to 2.7% below) and not for the last two: `records` 4.9% and `threads` 5.8% below, the intervals apart. 4.16 times is measured where the chain had 4.41.
- **Against Python**: anvil-chorus agrees (2.0% below to 0.8% above). Zada-hedron-grinder's intervals overlap, the direct ratios 3.5 to 7.5% above, with this run's slow Python in them. Broodfire-hatchery does not agree for any binary, and the first link, Python to `stage1`, already does not: 10.4 where stage 1's run had 11.2, 6.5% below, the intervals apart. `threads` is 12.1% below (43.2 where the chain had 49.2). What lies beyond the first link's 6.5% is not attributed to any change.
- **Change by change the engine's CPU on one core agrees**: for each of the six changes on each of the three decks the interval of this run's ratio against the binary before overlaps that of the change's own run (part 1 of the raw file, beside the tables above). What was measured on broodfire-hatchery, `stage1` over `threads`: 4.413 chained from the changes' own runs; 4.227 as the product of this run's own six medians, 4.2% below the chain; 4.156 direct, 5.8% below it. Medians do not multiply, so the product need not be the direct figure even in one run; the difference is not attributed to single changes (`final_run_steps_run3.txt`, part a).
- **The binary's peak on one core does not agree for `records`**: 16.9, 17.4 and 22.5% less than `payment` here, 18.8, 20.5 and 40.7% in the change's own run, the intervals apart on each deck. Apart too, by less: `payment` on zada-hedron-grinder (1.1% less here, 2.6% more there) and `threads` on broodfire-hatchery (46.0% and 44.9% less) (`final_run_steps_run2.txt`, part 2). The cause was not measured.
- Why the runs differ was not measured. They met other loads on other hours. One known part: the runs of the changes count about 2 ms of `/usr/bin/time` with each binary's CPU, which makes the fastest look up to 1% slower, the other way from broodfire-hatchery's difference.
- **Where the two differ, this run's figure is the one to quote**, since its sides ran in turn in one run.

### Correctness run after the final run

No code or test file changed for the final run: when the suite ran, the documents had been written and three raw files added. One rounded figure in this file was corrected while it ran. After it came text and raw notes alone: this row and the corrections of two reviews in the documents, one phrase in the header of `compare_867d9008_stage1b_run1.txt`, and `final_run_steps_run2.txt` and `final_run_steps_run3.txt`. The suite was not run again.

| Check, 2026-12-30, UTC | Result | Time | Load | Raw |
|---|---|---|---|---|
| Quick, every test file, all seven binaries, parity and same records at 320 games a deck, 03:39 to 03:43 | 2,307 passed | 255.44 s | 4 before, 5 after | `quick_all_labels_acf305fb_run6.txt` |

## Stage 2: the goldfish

Every figure of stage 2 is in [`results-stage2.md`](results-stage2.md). Steps 1 to 4 are done: the Blood goldfish of anvil-chorus, of zada-hedron-grinder and of broodfire-hatchery, and the summary with the three timed on one binary, `broodfire-2` ("Step 4" there; its rows are in "Gains so far", below). Step 5, speed, is under way: its measurement, changes A and B and both groups of change C are done ("Step 5, speed", below). The ratios of steps 1 to 4 are of the port under a policy that departs from the plan's words and that the owner accepted on 2026-12-30 and 31: equal to Python in every decision, every payment question and every counted kind of work (since step 5's `tries-1`, and on 2027-01-01 accepted too, but for the number of tries of a search for a payment, which is held to be no more than Python's in any game of 110,000 a deck, and exactly only in 120 games a label: "Tries of the search that the port leaves out" there), without Python's bookkeeping passes, with sums made once or kept as they grow, and with small look-ups that nothing counts made otherwise, the known ones listed. What repeating that work would cost is not measured ("What the port does not repeat, counted" there). **Each of the first three tables here is of the binary that was made for its deck**; no two are of one binary. On one binary, over pinned and patched Python, the engine alone on Python's exact games takes 104x and 69x (anvil-chorus), 105x and 75x (zada-hedron-grinder) and 66x and 50x (broodfire-hatchery) less CPU time on one core, and end to end on its own shuffles 25x and 17x, 39x and 26x, 29x and 22x less: medians over the 20 pairs of two runs at loads of 8 to 39 for the first two decks, and over 10 pairs at 4 to 6 for the third.

**anvil-chorus, run 4**, 2026-12-30, the binary `anvil-2`, begun at a load of 6, the export's 10,000 games, n = 10 pairs after a warm-up, medians of the paired ratios, against pinned Python and against Python with the owner's separate speed-up patch. Which figure is of what, and the ranges: "Which figure to quote" and "The benchmark, run 4" there. Raw: `goldfish_compare_run4.json` and `.txt`.

| | One core | 16 processes |
|---|---|---|
| **The engine alone on Python's exact games**, CPU | **107x and 72x less** | 115x and 79x less |
| The engine alone on its own shuffles, CPU | 135.5x and 92x less | 136x and 93x less |
| End to end on its own shuffles, CPU | 26x and 17x less | 23x and 16x less |
| End to end on its own shuffles, wall, all ten rounds | 26x and 17x faster (load 6 to 15, each round quiet: every sample at a one-minute load under 18) | 2.3x and 1.7x faster (load 9 to 20) |
| The same, the quiet rounds | the same ten | 2.3x and 1.6x faster (eight rounds, load 9 to 16) |
| End to end, peak memory, the processes summed, an upper bound | -1.5x against both (50% more) | 5.5x and 5.4x less |
| Python's part of Blood's end-to-end CPU, on its own shuffles | 81% | 83% |

**zada-hedron-grinder, run 6**, 2026-12-30, the binary `zada-3`, begun at a load of 16, the same games, pairs and medians. Which figure is of what, and the ranges: "Which figure to quote for this deck, on `zada-3`" and "The benchmark, run 6" there. Raw: `goldfish_compare_run6.json` and `.txt`; the quiet rounds: `goldfish_quiet_rounds_run1.txt`.

| | One core | 16 processes |
|---|---|---|
| **The engine alone on Python's exact games**, CPU | **109x and 74x less** | 120x and 85x less |
| The engine alone on its own shuffles, CPU | 123x and 84x less | 130x and 96x less |
| End to end on its own shuffles, CPU | 38x and 26x less | 30x and 22x less |
| End to end on its own shuffles, wall, the quiet rounds | 36x and 25x faster (eight rounds, load 5 to 15) | 3.0x and 2.4x faster (four rounds, load 7 to 17) |
| The same, all ten rounds | 38x and 26x faster (load 5 to 31) | 3.2x and 2.3x faster (load 7 to 23) |
| End to end, peak memory, the processes' peaks added, an upper bound | -1.6x against both (60% more), to -1.7x in a round | 5.2x less than both |
| Python's part of Blood's end-to-end CPU, on its own shuffles | 69% | 77% |

A round is quiet where every sample of it was taken at a one-minute load under 18, the machine's cores (run 4's: `goldfish_quiet_rounds_run2.txt`). Run 5, of the binary before, `zada-2`, was begun at a load of 31.4, above the limit of 25 for a timed run, and is not to be quoted: its 4.9x and 3.6x of wall time with 16 processes go with loads of 17 to 43 in eight of its ten rounds. That the load is the cause is inferred.

**broodfire-hatchery, step 3's run 4**, 2026-12-31, the binary `broodfire-2`, begun at a load of 16, the export's 10,000 games of this deck, n = 10 pairs after a warm-up, medians. Which figure is of what, and the ranges: "The benchmark on `broodfire-2`" there, in "Step 3, after its first review". Raw: `goldfish_compare_step3_broodfire_run4.json` and `.txt`; the quiet rounds: `goldfish_quiet_rounds_step3_run3.txt`.

| | One core | 16 processes |
|---|---|---|
| **The engine alone on Python's exact games**, CPU | **66x and 50x less** (66.3x, 49.6x) | 83x and 63x less (83.2x, 62.6x) |
| The engine alone on its own shuffles, CPU | 72x and 54x less (72.4x, 54.2x) | 89x and 68x less (89.1x, 67.7x) |
| End to end on its own shuffles, CPU | 29x and 22x less (28.7x, 21.5x) | 27x and 21x less (27.2x, 20.6x) |
| End to end on its own shuffles, wall, all ten rounds, each quiet | 29x and 22x faster (28.7x, 21.5x; load 4 to 6) | 2.6x and 2.0x faster (2.60x, 1.99x; load 4 to 14) |
| End to end, peak memory, the processes' peaks added, an upper bound | -1.5x against both (50% more), to -1.7x in a round over the pinned one | 5.0x and 4.9x less |
| Python's part of Blood's end-to-end CPU, on its own shuffles | 60% | 69% |

The 44 counters of searches that came with step 3 found two places where `zada-3`'s work is not Python's, one search of a payment too few (0.09% of them) and one search for the ways of a line too many (0.73%); no decision differs, and the figures of its table stand ("What the counters found in the landed port" there). On `broodfire-2` the two decks before take 4.3% (anvil-chorus) and 5.1% (zada-hedron-grinder) more instructions than on `zada-3`, and 2.7% and 2.8% more CPU time ("Against `broodfire-1` and `zada-3`"; `goldfish_pairs_step3_anvil_run5.txt`, `goldfish_pairs_step3_zada_run5.txt`); both are timed against Python on it in step 4.

On `zada-3` anvil-chorus takes 2.6% more instructions and 2.0% more CPU time than on `anvil-2`, whose figures the first table has, with the same answers byte for byte (`goldfish_pairs_anvil_run3.txt`).

"Its own shuffles" are other games than Python's, as many and off the same seeds, as an export would run the binary; only the first row of each table sets the two on the same games.

### Step 5, speed: changes A and B, and the two groups of C

2026-12-31 and 2027-01-01. Each change is a binary of its own beside the one before; the method, every run and every range: "Step 5: speed" in `results-stage2.md`.

**Change A, `kept-attackers`: not kept.** One list, the attackers of a turn, in the game's own storage in place of a new one each turn. Against `broodfire-2`, 40 pairs a deck of 100,000 games beside a control, load 6 to 19 (`goldfish_pairs_step5_broodfire-2_kept-attackers_run1.json`, `.txt`):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Allocations a game, 10,000 games, each chunk's first left out (a run of its own) | 6.0x fewer (-83%) | 2.3x fewer (-56%) | 1.1x fewer (-10%) |
| Instructions | -0.53% | -0.25% | -0.29% |
| Cycles; the control's | -0.11%; +0.31% | -0.26%; -0.41% | -0.42%; -0.11% |
| CPU time; the control's | -0.09%; +0.62% | -0.37%; -0.32% | -0.22%; -0.21% |
| **Verdict, by cycles and by CPU time** | within the noise | within the noise | within the noise |

All of allocation, copying and freeing is 1.1% to 3.5% of the profile, so a change of storage alone does not show in time here.

**Change B, `figures-1`: kept.** The binary may answer with each chunk's figures in place of each game's record. The rule, settled before the run: a gain on every deck, where change A's asks for one on at least one deck and a loss on none, in CPU time end to end on one core, own shuffles, figures against the same binary's records, beyond the control's interval. 10,000 games, 20 pairs a deck, load 12 to 16 (`goldfish_answers_step5_figures-1_end-to-end_run1.json`, `.txt`):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **CPU time, records to figures** | 0.932 to 0.226 s: **4.2x less** | 1.235 to 0.447 s: **2.8x less** | 1.348 to 0.584 s: **2.3x less** |
| The ratio's interval; the control's | 0.234 to 0.249; 0.969 to 1.022 | 0.353 to 0.366; 0.985 to 1.009 | 0.427 to 0.448; 0.957 to 1.021 |
| **Verdict** | gain | gain | gain |
| Python's part of it | 15x less | 10x less | 10x less |

What the binary does itself is within the noise, by cycles and by CPU time: its records against `broodfire-2`'s (load 10 to 37), and its figures against its records (load 7 to 38; 100,000 games, 20 pairs a deck each; `goldfish_pairs_step5_broodfire-2_figures-1_run1.json`, `goldfish_answers_step5_figures-1_binary_run1.json`).

Then against Python, two runs of ten rounds a deck after a warm-up, as one: medians of the rounds' own ratios, own shuffles, end to end. Raw: `goldfish_compare_step5_figures-1_{deck}_run1`, `_run2`, `.json` and `.txt`; pooled: `goldfish_compared_step5_figures-1_run2.txt`. **The first two rows are the figure to quote for the change**: figures over records on the same binary, in the same rounds. The others are over pinned and patched Python.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **Figures over records, CPU, one core** | **4.05x less** (-75.3%) | **2.75x less** (-63.7%) | **2.35x less** (-57.5%) |
| **Figures over records, wall, 16 processes** | **2.6x faster** (-62%) | **2.1x faster** (-52%) | **2.1x faster** (-52%) |
| CPU, one core, all 20 rounds | 106x and 70x less (load 7 to 33) | 99x and 70x less (load 5 to 35) | 76x and 57x less (load 7 to 40) |
| the same, the quiet rounds | 99x and 68x, 13 rounds (load 7 to 18) | 101x and 68x, 14 rounds (load 5 to 18) | 76x and 54x, 5 rounds (load 7 to 16) |
| Wall, one core, all 20 rounds | 106x and 71x faster | 98x and 70x faster | 77x and 61x faster |
| the same, the quiet rounds | 101x and 68x | 101x and 67x | 76x and 55x |
| CPU, 16 processes, all 20 rounds | 41x and 29x less | 49x and 35x less | 41x and 31x less |
| Wall, 16 processes, all 20 rounds | 7.3x and 5.4x faster (load 10 to 43) | 6.3x and 4.4x faster (load 9 to 27) | 8.6x and 6.0x faster, **loaded**: load 19 to 43 |
| the same, the quiet rounds | 7.4x and 4.8x, 5 rounds (load 10 to 18) | 6.0x and 4.3x, 12 rounds (load 9 to 18) | none was quiet. **An estimate, not a measurement**: 5.4x and 4.1x |
| Peak memory, one core, the processes' peaks added, an upper bound | 1.00x and 1.01x less | -1.03x and -1.02x | -1.05x and -1.07x |
| the same, 16 processes | 6.3x less on both | 6.1x less on both | 5.6x less on both |
| Python's part of Blood's end-to-end CPU, one core: records, then figures | 81%, 22% | 70%, 18% | 63%, 14% |

- The estimate is step 4's quiet rounds of records, 2.60x and 1.99x, times the gain of figures over records with 16 processes, 2.07x. Loaded rounds flatter the wall time with 16 processes: Python's grows more than Blood's.
- During some of anvil-chorus's quiet one-core rounds of run 2 a few short tests ran beside it. Which rounds is not known; as a measure of how much it could matter, without rounds 5 to 10 of run 2 the quiet rounds would give 111x and 72x over 7, so its figures may err on the low side (`goldfish_without_rounds_step5_figures-1_run1.txt`).
- broodfire-hatchery's 76x is flattered by the load even in its quiet rounds: by step 3's quieter run it would be about 68x over the pinned Python, an estimate too.
- An answer of figures is held to less than one of records: each chunk's sums, and no game. The owner accepted that for this experiment alone (`README.md`, Stage 2: the harness of the goldfish, What it checks).

**Change C, first group, the search for a payment: four labels kept, and one before them that changes no speed.** 2027-01-01. Each against the label before, in cycles of the binary, 100,000 games a sample off its own shuffles, answers of figures, 40 pairs a deck beside a control, 20 for `strict-1`. The rule is change A's: a gain on at least one deck, beyond the control's interval, and a loss on none; `strict-1` is kept by the owner's decision, and within the noise is what was expected of it. Median of the pairs' ratios with its 95% interval, then the control's; raw: `goldfish_pairs_step5_{before}_{label}_run1.json`, `.txt`:

| Label | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| `strict-1`, a request held to the contract in two places more | -0.13% (-2.11 to +1.58); -0.08% (-1.36 to +0.69): within the noise (load 10 to 23) | +0.08% (-0.33 to +1.03); +0.26% (-0.13 to +0.60): within the noise (load 7 to 14) | +0.24% (-0.42 to +1.11); +0.09% (-1.36 to +0.55): within the noise (load 5 to 9) |
| `insert-1`, the lists put in order as they are filled | **-2.00%, 1.02x** (-2.53 to -1.35); -0.42% (-1.33 to +0.67): **gain** (load 18 to 36) | **-3.57%, 1.04x** (-3.88 to -2.53); -0.15% (-1.24 to +0.91): **gain** (load 9 to 36) | **-15.07%, 1.18x** (-15.31 to -14.66); -0.30% (-0.73 to +0.37): **gain** (load 9 to 35) |
| `passes-1`, what each try did again done once | **-3.41%, 1.04x** (-3.87 to -2.73); +0.06% (-0.69 to +0.86): **gain** (load 18 to 42) | **-2.61%, 1.03x** (-3.57 to -2.06); -0.04% (-0.52 to +0.33): **gain** (load 10 to 33) | **-3.91%, 1.04x** (-4.62 to -3.38); -0.07% (-0.68 to +0.72): **gain** (load 6 to 22) |
| `tries-1`, no try after the answer is known | **-10.87%, 1.12x** (-11.91 to -9.37); -0.19% (-1.24 to +1.18): **gain** (load 9 to 17) | **-8.06%, 1.09x** (-8.45 to -7.03); -0.49% (-1.55 to +0.50): **gain** (load 7 to 15) | **-9.74%, 1.11x** (-10.30 to -9.13); -1.17% (-1.73 to -0.68): **gain** (load 8 to 29) |
| `payable-1`, whether a cost is payable by the first try alone | -2.25%, 1.02x (-3.06 to -0.84); -0.77% (-1.86 to +0.48): within the noise (load 8 to 22) | **-1.69%, 1.02x** (-2.01 to -0.63); +0.26% (-0.54 to +0.73): **gain** (load 7 to 13) | **-5.63%, 1.06x** (-6.51 to -4.57); -0.33% (-0.73 to +0.21): **gain** (load 7 to 22) |
| **The four, multiplied**: arithmetic, no run compared `figures-1` with `payable-1` | 1.21x | 1.18x | 1.44x |
| By label: `insert-1` and `passes-1`, which make every try of Python's | 1.06x | 1.06x | 1.23x |
| `tries-1` and `payable-1`, which leave out tries whose answer is known | 1.15x | 1.11x | 1.17x |
| Instructions, the four multiplied | 1.43x | 1.29x | 1.65x |

- **What Python could have too lies between two bounds**: at the least the gain of the two labels that leave tries out, and at the most `passes-1` as well, which does once what Python does again in each try and whose own share was not separated: 1.19x, 1.14x and 1.22x. anvil-chorus's 1.15x has `payable-1`'s 2.3% in it, within the noise there; `tries-1` alone is 1.12x. That the exporter would gain as much by the same change is inferred; it was not tried ("Tries of the search that the port leaves out" there).
- By arithmetic the four give about 1.15x, 1.14x and 1.35x less CPU time end to end on one core.

Then `payable-1` against Python, an answer of figures, own shuffles, end to end, one run of ten rounds a deck after a warm-up: medians of the rounds' own ratios, over pinned and patched Python. Raw: `goldfish_compare_step5_payable-1_{deck}_run1`, `.json` and `.txt`; every row with its least and most: `goldfish_compared_step5_payable-1_run1.txt`.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **CPU, one core, the quiet rounds** | **125x and 79x less**, 6 rounds (load 11 to 17) | **107x and 75x less**, 8 rounds (load 6 to 14) | **94x and 68x less**, 10 rounds (load 5 to 15) |
| the same, all 10 rounds | 125x and 81x less (load 11 to 32) | 108x and 76x less (load 6 to 32) | the same ten |
| the quiet rounds by arithmetic, no run: without `tries-1` and `payable-1` | about 113x and 71x | about 98x and 69x | about 82x and 59x |
| without `passes-1` as well | about 110x and 69x | about 96x and 68x | about 79x and 57x |
| Wall, one core, the quiet rounds | 127x and 79x faster (load 11 to 17) | 103x and 72x faster (load 6 to 14) | 95x and 67x faster (load 5 to 15) |
| the same, all 10 rounds | 127x and 82x faster (load 11 to 32) | 103x and 75x faster (load 6 to 32) | the same ten |
| CPU, 16 processes, all 10 rounds | 46x and 31x less (load 14 to 31) | 49x and 36x less (load 12 to 22) | 50x and 38x less (load 11 to 24) |
| **Wall, 16 processes, all 10 rounds, few of them quiet** | **8.4x and 5.0x faster** (load 14 to 31) | **5.9x and 4.2x faster** (load 12 to 22) | **6.4x and 4.7x faster** (load 11 to 24) |
| the same, the quiet rounds | 6.7x and 4.9x, of 1 | 6.0x and 4.2x, of 3 | 6.3x and 4.9x, of 5 |
| Peak memory, one core, the processes' peaks added, an upper bound | 1.00x and -1.01x | -1.03x on both | -1.05x and -1.03x |
| the same, 16 processes and the Python process that asks them, on each side | 6.1x and 6.3x less | 6.1x and 6.0x less | 6.1x and 6.0x less |
| Python's part of Blood's end-to-end CPU, one core | 26% | 21% | 17% |

- Not to be set against `figures-1`'s table as the gain of the group: the two were timed on two days and Python's own seconds moved.

**Change C, second group, the lines and the assembly's costs: four labels, four kept.** 2027-01-01. The same rule, method and sizes as the first group: each against the label before, cycles of the binary, 100,000 games a sample off its own shuffles, answers of figures, 40 pairs a deck beside 40 of a control. Median of the pairs' ratios with its 95% interval, then the control's; raw: `goldfish_pairs_step5_{before}_{label}_run1.json`, `.txt`:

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
| **The four, multiplied**: arithmetic, no run compared `payable-1` with `sets-1`; fewer cycles | 1.34x | 1.82x | 1.41x |
| fewer instructions | 1.14x | 1.51x | 1.22x |
| CPU time end to end on one core, by arithmetic | 1.23x less | 1.56x less | 1.31x less |

- **`fetches-1`**: the library is gone through for an open slot of an assembly line only once a tutor for it is in the hand; no set is made of it. All of it is work that Python does and the port leaves out.
- **`zones-1`**: the hand and the battlefield are read into sets once for the lines that are priced together. All of it is work left out too. On anvil-chorus, with one assembly line and no combo line, nothing was expected.
- **`library-1`**: which cards the library holds is kept as they leave it, where each piece was searched for. The counted work is the same; that Python could keep such a set too is inferred.
- **`sets-1`**: a line's cards are sets, held against those of the hand, the battlefield and the library, and what no card in the hand can bring is passed over. The share of its fall in instructions that is work left out, by a count of trial builds: on anvil-chorus the change is too small to divide; 31.4% on zada-hedron-grinder; on broodfire-hatchery about a third by the same count, but the two builds are 0.7% apart, and two pairs of builds of the same code were 0.3% and 0.4% apart on this deck and up to 0.9% on another, so the share is not firm.
- No counter sees any of it: the 47 counters are Python's in 110,000 games a deck. The tries of a search are those of the label before, neither more nor fewer, in 160 games a deck and kind of deal, and no more than Python's in the 110,000; the counts over the export's 10,000 games, 29.1, 40.4 and 53.5 a game, are `payable-1`'s, and none of the four labels' is on record. Each label's answers are those of the label before, byte for byte.

**What Python could leave out too: the group is mainly that, and not the language.** Three rows, each with the one before it. All of it is arithmetic on the unrounded medians of the runs (`goldfish_left_out_step5_sets-1_run1.txt`), and no run; Python's part is inferred, since the same changes were not tried in the exporter. The first figure of a pair in the multiples is for the first group's part at its least (1.15x, 1.11x, 1.17x), the second at its most (1.19x, 1.14x, 1.22x):

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **(i) `fetches-1` and `zones-1` alone**, fewer cycles | 1.35x | 1.46x | 1.37x |
| **(ii) and all of `sets-1`** | 1.35x | 1.64x | 1.39x |
| **(iii) and `library-1`** | 1.35x | 1.82x | 1.41x |
| CPU over pinned Python, as measured (one core, quiet rounds) | 136x | 178x | 118x |
| the same without this group's (i); (ii); (iii) | 109x; 109x; 109x | 136x; 124x; 115x | 92x; 90x; 90x |
| and without the first group's too, (i) | 98x to 96x | 126x to 123x | 80x to 77x |
| (ii) | 98x to 96x | 115x to 112x | 79x to 76x |
| (iii) | 98x to 96x | 106x to 103x | 78x to 76x |
| CPU over patched Python, as measured | 91x | 127x | 91x |
| the same without this group's (i); (ii); (iii) | 73x; 73x; 73x | 97x; 89x; 82x | 71x; 70x; 69x |
| and without the first group's too, (i) | 66x to 64x | 90x to 88x | 62x to 60x |
| (ii) | 66x to 64x | 82x to 80x | 61x to 59x |
| (iii) | 66x to 64x | 75x to 74x | 60x to 58x |

On zada-hedron-grinder and broodfire-hatchery (iii) is the whole group. For anvil-chorus `zones-1`, `library-1` and `sets-1` count as nothing, being within the noise.

Then `sets-1` against Python, an answer of figures, own shuffles, end to end, one run of ten rounds a deck after a warm-up, 2027-01-01, 16:35 to 17:21 UTC: medians of the rounds' own ratios, over pinned and patched Python. Raw: `goldfish_compare_step5_sets-1_{deck}_run1`, `.json` and `.txt`; every row with its least and most: `goldfish_compared_step5_sets-1_run1.txt`.

| | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| **CPU, one core, the quiet rounds** | **136x and 91x less**, 8 rounds (load 7 to 14) | **178x and 127x less**, 8 rounds (load 9 to 18) | **118x and 91x less**, 10 rounds (load 5 to 12) |
| the same, all 10 rounds | 133x and 93x less (load 7 to 22) | 182x and 127x less (load 9 to 26) | the same ten |
| Wall, one core, the quiet rounds | 133x and 91x faster | 176x and 127x faster | 118x and 91x faster |
| the same, all 10 rounds | 131x and 93x faster | 182x and 127x faster | the same ten |
| CPU, 16 processes, all 10 rounds | 50x and 36x less | 58x and 42x less | 57x and 43x less |
| **Wall, 16 processes, all 10 rounds** | **5.4x and 4.1x faster**, each quiet (load 15 to 18) | **5.6x and 4.1x faster** (load 11 to 24); the 4 quiet ones give the same | **6.6x and 5.1x faster**, each quiet (load 8 to 18) |
| Peak memory, one core, the processes' peaks added, an upper bound | 1.01x and 1.02x less | -1.04x on both | -1.06x and -1.05x |
| the same, 16 processes and the Python process that asks them, on each side | 6.4x less on both | 6.1x less on both | 5.9x less on both |
| Python's part of Blood's end-to-end CPU, one core | 32% | 32% | 24% |

- **Why the wall time's multiples with 16 processes are lower on two decks than `payable-1`'s, though Blood got faster**: on anvil-chorus 5.4x and 4.1x over pinned and patched Python for 8.4x and 5.0x, on zada-hedron-grinder 5.6x and 4.1x for 5.9x and 4.2x; on broodfire-hatchery they are higher, 6.6x and 5.1x for 6.4x and 4.7x. Python's own time moved. Medians of the ten rounds of each run, `payable-1`'s and this one: pinned Python 3.79 and 2.13 s (44% less, 1.78x faster), patched 2.28 and 1.54 s (32% less, 1.48x faster), Blood 0.449 and 0.394 s (12% less, 1.14x faster). The exporter's source is the same in both runs; what of the machine made it was not looked into. On zada-hedron-grinder Blood took 0.655 and 0.648 s (1% less, 1.01x faster) and pinned Python 3.90 and 3.68 (6% less, 1.06x faster), while the patched one barely moved, 2.731 and 2.729, so these medians alone do not explain its lower multiple over patched Python (each multiple is the median of the rounds' own); on broodfire-hatchery 0.565 and 0.525 (7% less, 1.08x faster) and 3.76 and 3.35 (11% less, 1.12x faster). They are two separate runs, so they cannot give the group's gain in wall time.
- Not to be set against `payable-1`'s table as the gain of the group, for the same reason. With 16 processes 65% to 76% of Blood's CPU time is Python's, which the group did not touch.
- **What is left, by the most each could give end to end on one core** if all of it went: all of Python's part 1.45x, 1.47x and 1.29x; the board read for mana 1.20x, 1.11x and 1.15x to 1.16x; casts 1.19x to 1.20x, 1.15x and 1.10x; the search for a payment 1.09x to 1.10x, 1.09x and 1.22x; the lines and the assembly's costs 1.05x, 1.26x to 1.27x and 1.06x to 1.07x ("The profile at the end, and the candidates ranked again" there).

### Python's goldfish timed, before the port

These are Python's medians for the three decks, copied from the section "Python's goldfish timed" of `results-stage2.md`, which has their ranges, their loads and what is timed. They came before the port, and each deck's pairs above have Python's times of their own.

Raw: `goldfish_baseline_run1.json` and `.txt` (`bench/goldfish_baseline.py`), 2026-12-29, 14:39 to 15:02, the export's 10,000 games a deck, n = 10 samples a side and deck after a warm-up. **Indicative only**: the samples fall into two regimes, which a median hides, and no ratio is to be taken from them.

| Deck | One core, CPU s | One core, wall s | 16 processes, CPU s | 16 processes, wall s | Peak of the one core's process, MiB | Peak of the largest of the 16, MiB |
|---|---|---|---|---|---|---|
| anvil-chorus | 23.81 | 25.40 | 27.19 | 3.21 | 70.84 | 38.00 |
| zada-hedron-grinder | 37.41 | 41.87 | 45.17 | 3.24 | 70.41 | 37.05 |
| broodfire-hatchery | 40.86 | 47.63 | 46.05 | 5.75 | 70.85 | 38.12 |

## Gains so far

Stages 1 and 1b are of the mana engine. Stage 2 is another simulator, the goldfish, 10,000 games a deck where the mana engine plays 100,000: its rows, the last twelve, are not to be set beside those above them. The first three are of `broodfire-2`, step 4 of stage 2 (`results-stage2.md`, Step 4), the next three of `figures-1` with an answer of figures, step 5's change B (there, Change B), the next three of `payable-1` with the same answer, the first group of change C (there, Change C, first group), the last three of `sets-1`, its second group (there, Change C, second group), against pinned Python, then the ratio against the Python with the owner's speed-up patch. There the engine alone plays Python's exact games, the other columns the binary's own shuffles, and parallel is 16 processes. The rows of step 5 have no engine alone: with an answer of figures it holds the making of them. Step 4's figures are medians over the 20 rounds of two runs for the first two decks and over the ten of one, each of them quiet, for broodfire-hatchery; change B's over the 20 rounds of two runs for each deck, change C's, both groups', over the ten of one; a wall time has its load, and beside it the ratios over the quiet rounds alone (every sample at a load under 18), with how many there are.

One row a stage and deck, against stage 0 (Python as it is) and against the stage before; a later stage adds its rows and changes none. Python's figures are those of the same pairs: for stage 1 its run 2, for stage 1b the final run (`compare_867d9008_stage1b_run1.json`), one row a change and deck. Ratios are medians of the paired ratios. Memory is medians of peaks: on one core Python's one process; then Blood's Python process and its binary, read apart, and the most the two can have held at once (the median of each sample's sum). What they held at once was not measured.

| Stage | Deck | Engine alone, CPU | End to end on one core, CPU | End to end on one core, wall | Parallel, wall | Peak memory, one core | Largest worker, parallel | Against the stage before |
|---|---|---|---|---|---|---|---|---|
| 1, line for line | anvil-chorus | 14.38 to 1.40 s, ratio 10.3 | 14.38 to 1.50 s, ratio 9.6 | 28.91 to 2.93 s, ratio 8.6 | 3.20 to 0.23 s, ratio 14.6 | 89.0 MiB; Blood 89.8 and 20.0, at most 109.7 at once | 39.7 to 6.4 MiB | the same: stage 0 is the stage before |
| 1, line for line | zada-hedron-grinder | 13.89 to 1.18 s, ratio 12.1 | 13.89 to 1.27 s, ratio 11.2 | 18.99 to 1.66 s, ratio 11.9 | 2.17 to 0.20 s, ratio 11.2 | 88.6 MiB (88.594); Blood 88.6 (88.578) and 21.1, at most 109.4 at once | 39.5 to 6.4 MiB | the same: stage 0 is the stage before |
| 1, line for line | broodfire-hatchery | 16.69 to 1.49 s, ratio 11.2 | 16.71 to 1.77 s, ratio 9.4 | 26.91 to 2.95 s, ratio 10.1 | 5.21 to 0.54 s, ratio 9.9 | 198.9 MiB; Blood 200.0 and 55.3, at most 255.3 at once | 52.8 to 13.6 MiB | the same: stage 0 is the stage before |
| 1b, change 1, `--lto thin` | anvil-chorus | 11.01 to 0.975 s, ratio 11.0 (-90.9%) | 11.02 to 1.047 s, ratio 10.2 (-90.2%) | 11.11 to 1.051 s, ratio 10.1 (-90.1%) | 1.60 to 0.199 s, ratio 8.03 (-87.6%) | 86.9 MiB; Blood 89.1 and 18.3, at most 108.1 at once | 40.3 to 6.4 MiB, ratio 6.30 (-84.1%) | `stage1`, which is also the stage before: engine CPU 1.09x (-8.2%); end to end CPU 1.08x (-7.6%); wall 1.08x (-7.6%); parallel wall 1.04x (-4.2%); binary's peak 1.00x (+0.1%); largest in parallel 1.00x (+0.1%) |
| 1b, change 1, `--lto thin` | zada-hedron-grinder | 15.11 to 0.874 s, ratio 13.7 (-92.7%); 12.2 where Python ran fast | 15.12 to 0.945 s, ratio 12.5 (-92.0%); 11.3 where Python ran fast | 17.75 to 0.972 s, ratio 12.4 (-91.9%); 11.2 where Python ran fast | 1.38 to 0.166 s, ratio 8.24 (-87.9%) | 87.8 MiB; Blood 90.9 and 19.2, at most 110.2 at once | 40.2 to 6.4 MiB, ratio 6.28 (-84.1%) | `stage1`, which is also the stage before: engine CPU 1.08x (-7.6%); end to end CPU 1.07x (-6.9%); wall 1.07x (-6.8%); parallel wall 1.03x (-2.9%); binary's peak -1.02x (+2.3%); largest in parallel -1.01x (+0.7%) |
| 1b, change 1, `--lto thin` | broodfire-hatchery | 11.92 to 1.072 s, ratio 11.1 (-91.0%) | 11.93 to 1.285 s, ratio 9.24 (-89.2%) | 11.97 to 1.290 s, ratio 9.24 (-89.2%) | 1.32 to 0.325 s, ratio 4.01 (-75.1%) | 175.8 MiB; Blood 187.7 and 39.3, at most 227.0 at once | 53.7 to 13.6 MiB, ratio 3.93 (-74.5%) | `stage1`, which is also the stage before: engine CPU 1.07x (-6.2%); end to end CPU 1.06x (-5.2%); wall 1.05x (-4.8%); parallel wall 1.00x (-0.5%); binary's peak 1.00x (0.0%); largest in parallel 1.00x (+0.1%) |
| 1b, change 2, cards by number | anvil-chorus | 11.01 to 0.417 s, ratio 26.2 (-96.2%) | 11.02 to 0.488 s, ratio 22.4 (-95.5%) | 11.11 to 0.493 s, ratio 22.3 (-95.5%) | 1.60 to 0.143 s, ratio 11.0 (-90.9%) | 86.9 MiB; Blood 89.5 and 17.9, at most 108.6 at once | 40.3 to 6.5 MiB, ratio 6.25 (-84.0%) | `lto`: engine CPU 2.38x (-57.9%); end to end CPU 2.18x (-54.2%); wall 2.17x (-54.0%); parallel wall 1.36x (-26.6%); binary's peak 1.00x (-0.4%); largest in parallel -1.01x (+1.0%). `stage1`: engine CPU 2.61x (-61.6%); end to end CPU 2.36x (-57.7%); wall 2.37x (-57.8%); parallel wall 1.42x (-29.6%); binary's peak 1.00x (-0.2%); largest in parallel -1.01x (+1.0%) |
| 1b, change 2, cards by number | zada-hedron-grinder | 15.11 to 0.370 s, ratio 32.2 (-96.9%); 28.6 where Python ran fast | 15.12 to 0.442 s, ratio 26.5 (-96.2%); 24.0 where Python ran fast | 17.75 to 0.444 s, ratio 25.9 (-96.1%); 24.1 where Python ran fast | 1.38 to 0.128 s, ratio 10.9 (-90.9%) | 87.8 MiB; Blood 91.0 and 18.9, at most 110.3 at once | 40.2 to 6.5 MiB, ratio 6.23 (-84.0%) | `lto`: engine CPU 2.36x (-57.7%); end to end CPU 2.13x (-53.2%); wall 2.14x (-53.2%); parallel wall 1.30x (-23.0%); binary's peak 1.01x (-1.1%); largest in parallel 1.00x (+0.5%). `stage1`: engine CPU 2.54x (-60.7%); end to end CPU 2.28x (-56.1%); wall 2.26x (-55.8%); parallel wall 1.33x (-24.8%); binary's peak 1.00x (0.0%); largest in parallel -1.01x (+1.2%) |
| 1b, change 2, cards by number | broodfire-hatchery | 11.92 to 0.522 s, ratio 22.9 (-95.6%) | 11.93 to 0.733 s, ratio 16.3 (-93.9%) | 11.97 to 0.735 s, ratio 16.3 (-93.9%) | 1.32 to 0.278 s, ratio 4.78 (-79.1%) | 175.8 MiB; Blood 187.7 and 39.3, at most 226.9 at once | 53.7 to 13.7 MiB, ratio 3.91 (-74.4%) | `lto`: engine CPU 2.07x (-51.8%); end to end CPU 1.76x (-43.1%); wall 1.76x (-43.2%); parallel wall 1.18x (-15.1%); binary's peak 1.00x (-0.2%); largest in parallel 1.00x (+0.3%). `stage1`: engine CPU 2.21x (-54.7%); end to end CPU 1.86x (-46.2%); wall 1.86x (-46.2%); parallel wall 1.18x (-15.5%); binary's peak 1.00x (0.0%); largest in parallel 1.00x (+0.5%) |
| 1b, change 3, lists kept | anvil-chorus | 11.01 to 0.358 s, ratio 29.8 (-96.6%) | 11.02 to 0.431 s, ratio 24.8 (-96.0%) | 11.11 to 0.433 s, ratio 24.7 (-95.9%) | 1.60 to 0.147 s, ratio 10.9 (-90.8%) | 86.9 MiB; Blood 89.1 and 17.8, at most 108.3 at once | 40.3 to 6.5 MiB, ratio 6.22 (-83.9%) | `ids`: engine CPU 1.14x (-12.2%); end to end CPU 1.12x (-10.4%); wall 1.11x (-10.2%); parallel wall 1.01x (-1.0%); binary's peak 1.00x (+0.2%); largest in parallel 1.00x (+0.5%). `stage1`: engine CPU 2.98x (-66.4%); end to end CPU 2.63x (-62.0%); wall 2.62x (-61.9%); parallel wall 1.42x (-29.6%); binary's peak 1.00x (+0.2%); largest in parallel -1.01x (+1.5%) |
| 1b, change 3, lists kept | zada-hedron-grinder | 15.11 to 0.323 s, ratio 36.8 (-97.3%); 33.1 where Python ran fast | 15.12 to 0.399 s, ratio 29.9 (-96.7%); 27.1 where Python ran fast | 17.75 to 0.405 s, ratio 28.9 (-96.5%); 27.1 where Python ran fast | 1.38 to 0.131 s, ratio 10.8 (-90.8%) | 87.8 MiB; Blood 90.6 and 19.1, at most 109.9 at once | 40.2 to 6.5 MiB, ratio 6.20 (-83.9%) | `ids`: engine CPU 1.14x (-12.5%); end to end CPU 1.12x (-10.7%); wall 1.13x (-11.1%); parallel wall 1.01x (-1.3%); binary's peak 1.00x (+0.4%); largest in parallel 1.00x (+0.5%). `stage1`: engine CPU 2.92x (-65.8%); end to end CPU 2.54x (-60.7%); wall 2.54x (-60.7%); parallel wall 1.35x (-26.1%); binary's peak 1.00x (0.0%); largest in parallel -1.02x (+2.0%) |
| 1b, change 3, lists kept | broodfire-hatchery | 11.92 to 0.473 s, ratio 25.5 (-96.1%) | 11.93 to 0.684 s, ratio 17.5 (-94.3%) | 11.97 to 0.685 s, ratio 17.6 (-94.3%) | 1.32 to 0.280 s, ratio 4.75 (-78.9%) | 175.8 MiB; Blood 187.7 and 39.3, at most 227.0 at once | 53.7 to 13.7 MiB, ratio 3.90 (-74.3%) | `ids`: engine CPU 1.10x (-9.5%); end to end CPU 1.07x (-6.3%); wall 1.07x (-6.5%); parallel wall 1.00x (-0.3%); binary's peak 1.00x (+0.1%); largest in parallel 1.00x (+0.3%). `stage1`: engine CPU 2.44x (-59.0%); end to end CPU 1.99x (-49.6%); wall 1.98x (-49.4%); parallel wall 1.20x (-16.7%); binary's peak 1.00x (+0.1%); largest in parallel -1.01x (+0.8%) |
| 1b, change 4, payment without lists | anvil-chorus | 11.01 to 0.236 s, ratio 45.2 (-97.8%) | 11.02 to 0.307 s, ratio 34.7 (-97.1%) | 11.11 to 0.308 s, ratio 34.4 (-97.1%) | 1.60 to 0.139 s, ratio 12.0 (-91.6%) | 86.9 MiB; Blood 89.4 and 18.3, at most 107.9 at once | 40.3 to 6.5 MiB, ratio 6.23 (-83.9%) | `buffers`: engine CPU 1.54x (-35.1%); end to end CPU 1.41x (-29.2%); wall 1.41x (-28.8%); parallel wall 1.03x (-2.9%); binary's peak 1.00x (-0.4%); largest in parallel 1.00x (-0.2%). `stage1`: engine CPU 4.58x (-78.2%); end to end CPU 3.72x (-73.1%); wall 3.70x (-73.0%); parallel wall 1.42x (-29.7%); binary's peak 1.00x (-0.3%); largest in parallel -1.01x (+1.2%) |
| 1b, change 4, payment without lists | zada-hedron-grinder | 15.11 to 0.199 s, ratio 60.7 (-98.4%); 52.8 where Python ran fast | 15.12 to 0.271 s, ratio 43.3 (-97.7%); 38.6 where Python ran fast | 17.75 to 0.273 s, ratio 43.6 (-97.7%); 38.5 where Python ran fast | 1.38 to 0.133 s, ratio 11.0 (-90.9%) | 87.8 MiB; Blood 90.4 and 18.4, at most 108.9 at once | 40.2 to 6.4 MiB, ratio 6.26 (-84.0%) | `buffers`: engine CPU 1.62x (-38.4%); end to end CPU 1.45x (-31.0%); wall 1.44x (-30.5%); parallel wall 1.01x (-1.4%); binary's peak 1.01x (-1.1%); largest in parallel 1.01x (-0.7%). `stage1`: engine CPU 4.69x (-78.7%); end to end CPU 3.68x (-72.9%); wall 3.68x (-72.9%); parallel wall 1.35x (-26.0%); binary's peak 1.02x (-2.1%); largest in parallel -1.01x (+1.0%) |
| 1b, change 4, payment without lists | broodfire-hatchery | 11.92 to 0.297 s, ratio 40.1 (-97.5%) | 11.93 to 0.509 s, ratio 23.4 (-95.7%) | 11.97 to 0.510 s, ratio 23.5 (-95.7%) | 1.32 to 0.263 s, ratio 5.02 (-80.1%) | 175.8 MiB; Blood 187.6 and 39.2, at most 226.9 at once | 53.7 to 13.7 MiB, ratio 3.92 (-74.5%) | `buffers`: engine CPU 1.59x (-37.2%); end to end CPU 1.34x (-25.5%); wall 1.34x (-25.5%); parallel wall 1.06x (-5.4%); binary's peak 1.00x (-0.2%); largest in parallel 1.00x (-0.5%). `stage1`: engine CPU 3.89x (-74.3%); end to end CPU 2.66x (-62.4%); wall 2.66x (-62.4%); parallel wall 1.26x (-20.7%); binary's peak 1.00x (0.0%); largest in parallel 1.00x (+0.3%) |
| 1b, change 5, records in arrays | anvil-chorus | 11.01 to 0.225 s, ratio 48.3 (-97.9%) | 11.02 to 0.301 s, ratio 36.7 (-97.3%) | 11.11 to 0.305 s, ratio 36.0 (-97.2%) | 1.60 to 0.131 s, ratio 11.6 (-91.4%) | 86.9 MiB; Blood 90.1 and 15.0, at most 105.2 at once | 40.3 to 3.9 MiB, ratio 10.4 (-90.4%) | `payment`: engine CPU 1.06x (-5.4%); end to end CPU 1.04x (-4.1%); wall 1.04x (-3.8%); parallel wall 1.06x (-5.7%); binary's peak 1.20x (-16.9%); largest in parallel 1.67x (-40.2%). `stage1`: engine CPU 4.83x (-79.3%); end to end CPU 3.87x (-74.2%); wall 3.85x (-74.0%); parallel wall 1.47x (-32.1%); binary's peak 1.21x (-17.2%); largest in parallel 1.65x (-39.5%) |
| 1b, change 5, records in arrays | zada-hedron-grinder | 15.11 to 0.185 s, ratio 67.4 (-98.5%); 58.2 where Python ran fast | 15.12 to 0.255 s, ratio 47.5 (-97.9%); 41.7 where Python ran fast | 17.75 to 0.258 s, ratio 49.3 (-98.0%); 41.8 where Python ran fast | 1.38 to 0.130 s, ratio 11.1 (-91.0%) | 87.8 MiB; Blood 90.4 and 15.2, at most 105.3 at once | 40.2 to 3.9 MiB, ratio 10.4 (-90.4%) | `payment`: engine CPU 1.10x (-8.8%); end to end CPU 1.07x (-6.4%); wall 1.07x (-6.4%); parallel wall 1.02x (-1.5%); binary's peak 1.21x (-17.4%); largest in parallel 1.66x (-39.7%). `stage1`: engine CPU 5.15x (-80.6%); end to end CPU 3.97x (-74.8%); wall 3.97x (-74.8%); parallel wall 1.39x (-28.0%); binary's peak 1.24x (-19.3%); largest in parallel 1.65x (-39.2%) |
| 1b, change 5, records in arrays | broodfire-hatchery | 11.92 to 0.278 s, ratio 43.3 (-97.7%) | 11.93 to 0.492 s, ratio 24.4 (-95.9%) | 11.97 to 0.494 s, ratio 24.5 (-95.9%) | 1.32 to 0.270 s, ratio 4.97 (-79.9%) | 175.8 MiB; Blood 187.7 and 30.4, at most 218.1 at once | 53.7 to 4.4 MiB, ratio 12.2 (-91.8%) | `payment`: engine CPU 1.08x (-7.5%); end to end CPU 1.04x (-3.7%); wall 1.04x (-3.9%); parallel wall 1.00x (-0.2%); binary's peak 1.29x (-22.5%); largest in parallel 3.11x (-67.8%). `stage1`: engine CPU 4.15x (-75.9%); end to end CPU 2.78x (-64.0%); wall 2.77x (-64.0%); parallel wall 1.25x (-20.1%); binary's peak 1.29x (-22.6%); largest in parallel 3.10x (-67.7%) |
| 1b, change 6, threads | anvil-chorus | 11.01 to 0.224 s, ratio 48.4 (-97.9%) | 11.02 to 0.297 s, ratio 36.5 (-97.3%) | 11.11 to 0.299 s, ratio 36.3 (-97.2%) | 16 processes: 1.60 to 0.148 s, ratio 11.3 (-91.1%); one process on 16 threads: 1.08 to 0.107 s, ratio 11.0 (-90.9%) | 86.9 MiB; Blood 90.1 and 9.6, at most 100.1 at once | 16 processes: 40.3 to 4.0 MiB, ratio 10.0 (-90.0%); one process on 16 threads: 40.3 to 20.9 MiB, ratio 1.92 (-48.0%) | `records`: engine CPU 1.01x (-1.1%); end to end CPU 1.00x (0.0%); wall 1.00x (-0.1%); parallel wall -1.02x (+1.9%); binary's peak 1.65x (-39.4%); largest in parallel -1.04x (+4.0%). `stage1`: engine CPU 4.87x (-79.5%); end to end CPU 3.89x (-74.3%); wall 3.88x (-74.2%); parallel wall 1.42x (-29.8%); binary's peak 2.08x (-51.9%); largest in parallel 1.59x (-37.0%) |
| 1b, change 6, threads | zada-hedron-grinder | 15.11 to 0.186 s, ratio 69.2 (-98.6%); 58.9 where Python ran fast | 15.12 to 0.256 s, ratio 48.1 (-97.9%); 42.2 where Python ran fast | 17.75 to 0.261 s, ratio 47.0 (-97.9%); 42.3 where Python ran fast | 16 processes: 1.38 to 0.133 s, ratio 10.9 (-90.9%); one process on 16 threads: 1.00 to 0.093 s, ratio 10.8 (-90.7%) | 87.8 MiB; Blood 90.4 and 9.8, at most 100.0 at once | 16 processes: 40.2 to 4.0 MiB, ratio 10.0 (-90.0%); one process on 16 threads: 40.2 to 21.5 MiB, ratio 1.86 (-46.2%) | `records`: engine CPU 1.01x (-1.3%); end to end CPU 1.01x (-0.7%); wall 1.01x (-0.6%); parallel wall -1.01x (+1.0%); binary's peak 1.59x (-37.0%); largest in parallel -1.04x (+4.4%). `stage1`: engine CPU 5.20x (-80.8%); end to end CPU 3.99x (-74.9%); wall 3.98x (-74.9%); parallel wall 1.37x (-27.2%); binary's peak 2.02x (-50.5%); largest in parallel 1.58x (-36.6%) |
| 1b, change 6, threads | broodfire-hatchery | 11.92 to 0.277 s, ratio 43.2 (-97.7%) | 11.93 to 0.490 s, ratio 24.4 (-95.9%) | 11.97 to 0.490 s, ratio 24.4 (-95.9%) | 16 processes: 1.32 to 0.265 s, ratio 4.93 (-79.7%); one process on 16 threads: 1.43 to 0.282 s, ratio 5.12 (-80.5%) | 175.8 MiB; Blood 187.7 and 16.5, at most 204.1 at once | 16 processes: 53.7 to 4.5 MiB, ratio 11.8 (-91.5%); one process on 16 threads: 53.5 to 32.5 MiB, ratio 1.65 (-39.4%) | `records`: engine CPU 1.01x (-0.6%); end to end CPU 1.01x (-0.6%); wall 1.01x (-0.6%); parallel wall 1.01x (-0.8%); binary's peak 1.85x (-46.0%); largest in parallel -1.04x (+3.6%). `stage1`: engine CPU 4.16x (-75.9%); end to end CPU 2.79x (-64.2%); wall 2.79x (-64.1%); parallel wall 1.25x (-20.1%); binary's peak 2.39x (-58.2%); largest in parallel 2.99x (-66.6%) |
| 2, the goldfish, step 4 | anvil-chorus | 23.04 to 0.212 s, ratio 104 (-99.0%); over the patched Python 69 | 23.04 to 0.920 s, ratio 24.6 (-95.9%); 16.5 | 26.36 to 1.012 s, ratio 24.3 (-95.9%); 16.3 (20 rounds, load 12 to 31); two quiet rounds, load 12 to 14: 26.0; 16.3 | 2.39 to 1.105 s, ratio 2.43 (-58.9%); 1.63 (20 rounds, load 12 to 29); 10 quiet rounds, load 12 to 17: 2.25; 1.55 | 67.2 MiB; Blood 97.4 and 11.3, at most 108.9 at once | not read apart; the 16 added: 703.5 to 58.8 MiB | none: the goldfish's first |
| 2, the goldfish, step 4 | zada-hedron-grinder | 43.82 to 0.408 s, ratio 105 (-99.1%); over the patched Python 75 | 43.82 to 1.127 s, ratio 39.1 (-97.4%); 26.0 | 51.32 to 1.213 s, ratio 40.3 (-97.5%); 26.2 (20 rounds, load 8 to 39); 7 quiet rounds, load 8 to 16: 39.2; 27.6 | 4.31 to 1.360 s, ratio 3.26 (-69.3%); 2.36 (20 rounds, load 16 to 52); two quiet rounds, load 16 to 18: 3.25; 2.08 | 65.8 MiB; Blood 98.1 and 11.6, at most 109.5 at once | not read apart; the 16 added: 692.3 to 59.8 MiB | none: the goldfish's first |
| 2, the goldfish, step 4 | broodfire-hatchery | 30.98 to 0.467 s, ratio 66.3 (-98.5%); over the patched Python 50 | 30.98 to 1.080 s, ratio 28.7 (-96.5%); 21.5 | 31.00 to 1.081 s, ratio 28.7 (-96.5%); 21.5 (10 rounds, all quiet, load 4 to 6) | 2.76 to 1.054 s, ratio 2.60 (-61.5%); 1.99 (10 rounds, all quiet, load 4 to 14) | 71.1 MiB; Blood 97.8 and 11.5, at most 109.3 at once | not read apart; the 16 added: 708.6 to 60.3 MiB | none: the goldfish's first |
| 2, the goldfish, step 5, change B, figures | anvil-chorus | not comparable | 22.82 to 0.233 s, ratio 106 (-99.1%); over the patched Python 70 | 23.80 to 0.238 s, ratio 106 (-99.1%); 71 (20 rounds, load 7 to 33); 13 quiet rounds, load 7 to 18: 101; 68 | 4.06 to 0.529 s, ratio 7.35 (-86.4%); 5.44 (20 rounds, load 10 to 43); 5 quiet rounds, load 10 to 18: 7.37; 4.83 | 66.9 MiB; Blood 62.8 and 4.9, at most 67.5 at once | not read apart; the 16 added: 701.9 to 55.3 MiB | records on the same binary, same rounds: end to end CPU 4.05x (-75.3%); wall 4.06x (-75.4%); parallel wall 2.63x (-62.0%); peak added, one core 1.62x (-38.2%) |
| 2, the goldfish, step 5, change B, figures | zada-hedron-grinder | not comparable | 42.41 to 0.421 s, ratio 99 (-99.0%); over the patched Python 70 | 43.87 to 0.433 s, ratio 98 (-99.0%); 70 (20 rounds, load 5 to 35); 14 quiet rounds, load 5 to 18: 101; 67 | 4.11 to 0.648 s, ratio 6.31 (-84.1%); 4.44 (20 rounds, load 9 to 27); 12 quiet rounds, load 9 to 18: 6.04; 4.25 | 65.3 MiB; Blood 63.1 and 4.6, at most 67.6 at once | not read apart; the 16 added: 695.9 to 57.8 MiB | records on the same binary, same rounds: end to end CPU 2.75x (-63.7%); wall 2.78x (-64.1%); parallel wall 2.07x (-51.6%); peak added, one core 1.61x (-37.8%) |
| 2, the goldfish, step 5, change B, figures | broodfire-hatchery | not comparable | 45.60 to 0.584 s, ratio 76 (-98.7%); over the patched Python 57 | 57.46 to 0.703 s, ratio 77 (-98.7%); 61 (20 rounds, load 7 to 40); 5 quiet rounds, load 7 to 16: 76; 55 | 6.27 to 0.737 s, ratio 8.56 (-88.3%); 6.01 (20 rounds, loaded, 19 to 43; no quiet round; estimated for a quiet machine, not measured: 5.4; 4.1) | 67.6 MiB; Blood 66.6 and 5.3, at most 71.9 at once | not read apart; the 16 added: 654.1 to 56.5 MiB | records on the same binary, same rounds: end to end CPU 2.35x (-57.5%); wall 2.35x (-57.4%); parallel wall 2.07x (-51.6%); peak added, one core 1.55x (-35.4%) |
| 2, the goldfish, step 5, change C, the search for a payment | anvil-chorus | not comparable | 23.31 to 0.198 s, ratio 125 (-99.2%); over the patched Python 81; 6 quiet rounds, load 11 to 17: 125; 79 | 24.25 to 0.203 s, ratio 127 (-99.2%); 82 (10 rounds, load 11 to 32); 6 quiet rounds: 127; 79 | 3.79 to 0.449 s, ratio 8.42 (-88.1%); 5.03 (10 rounds, load 14 to 31, few quiet); one quiet round: 6.73; 4.91 | 65.8 MiB; Blood 62.1 and 4.8, at most 67.2 at once | not read apart; the 16 added: 686.1 to 54.6 MiB, 12.6x less | `figures-1`, not in the same rounds: cycles of the binary 1.21x (-17.5%), four paired runs multiplied; of it 1.15x, and at most 1.19x, is work that Python could leave out too |
| 2, the goldfish, step 5, change C, the search for a payment | zada-hedron-grinder | not comparable | 41.90 to 0.395 s, ratio 108 (-99.1%); over the patched Python 76; 8 quiet rounds, load 6 to 14: 107; 75 | 43.28 to 0.422 s, ratio 103 (-99.0%); 75 (10 rounds, load 6 to 32); 8 quiet rounds: 103; 72 | 3.90 to 0.655 s, ratio 5.93 (-83.1%); 4.23 (10 rounds, load 12 to 22, few quiet); 3 quiet rounds: 6.03; 4.24 | 66.2 MiB; Blood 63.4 and 4.9, at most 68.6 at once | not read apart; the 16 added: 696.2 to 58.1 MiB, 11.9x less | `figures-1`, not in the same rounds: cycles of the binary 1.18x (-15.1%), multiplied as above; of it 1.11x, at most 1.14x, as above |
| 2, the goldfish, step 5, change C, the search for a payment | broodfire-hatchery | not comparable | 35.20 to 0.374 s, ratio 94 (-98.9%); over the patched Python 68 (10 rounds, all quiet) | 36.28 to 0.376 s, ratio 95 (-98.9%); 67 (10 rounds, all quiet, load 5 to 15) | 3.76 to 0.565 s, ratio 6.38 (-84.3%); 4.69 (10 rounds, load 11 to 24); 5 quiet rounds: 6.30; 4.92 | 66.3 MiB; Blood 64.7 and 4.8, at most 69.5 at once | not read apart; the 16 added: 711.3 to 58.3 MiB, 12.0x less | `figures-1`, not in the same rounds: cycles of the binary 1.44x (-30.5%), multiplied as above; of it 1.17x, at most 1.22x, as above |
| 2, the goldfish, step 5, change C, the lines and the assembly's costs | anvil-chorus | not comparable | 22.13 to 0.158 s, 133x less (-99.2%); 93x less over the patched Python; 8 quiet rounds, load 7 to 14: 136x less (-99.3%); 91x less | 22.72 to 0.162 s, 131x faster (-99.2%); 93x faster over the patched Python (10 rounds, load 7 to 22); 8 quiet rounds: 133x faster (-99.2%); 91x faster | 2.13 to 0.394 s, 5.39x faster (-81.4%); 4.11x faster over the patched Python (10 rounds, all quiet, load 15 to 18) | 66.8 MiB; Blood 62.6 and 4.4, at most 66.8 at once: 1.01x less (-0.5%) | not read apart; the 16 added: 707.4 to 55.9 MiB, 12.7x less (-92.1%) | `payable-1`, not in the same rounds: cycles of the binary 1.34x less (-25.2%), four paired runs multiplied; all of it is work that Python could leave out too, which is inferred (1.35x less by `fetches-1`, the three others within the noise and counted as nothing) |
| 2, the goldfish, step 5, change C, the lines and the assembly's costs | zada-hedron-grinder | not comparable | 47.27 to 0.248 s, 182x less (-99.4%); 127x less over the patched Python; 8 quiet rounds, load 9 to 18: 178x less (-99.4%); 127x less | 49.78 to 0.262 s, 182x faster (-99.5%); 127x faster over the patched Python (10 rounds, load 9 to 26); 8 quiet rounds: 176x faster (-99.4%); 127x faster | 3.68 to 0.648 s, 5.60x faster (-82.1%); 4.11x faster over the patched Python (10 rounds, load 11 to 24); 4 quiet rounds, load 11 to 18: 5.60x faster (-82.1%); 4.11x faster | 65.2 MiB; Blood 63.7 and 5.1, at most 69.0 at once: 1.04x more (+3.8%) | not read apart; the 16 added: 696.1 to 58.6 MiB, 11.8x less (-91.5%) | `payable-1`, not in the same rounds: cycles of the binary 1.82x less (-45.0%), multiplied as above; of it at the least 1.46x less, and at the most all, is work that Python could leave out too (inferred) |
| 2, the goldfish, step 5, change C, the lines and the assembly's costs | broodfire-hatchery | not comparable | 34.49 to 0.295 s, 118x less (-99.1%); 91x less over the patched Python (10 rounds, all quiet) | 35.19 to 0.299 s, 118x faster (-99.2%); 91x faster over the patched Python (10 rounds, all quiet, load 5 to 12) | 3.35 to 0.525 s, 6.63x faster (-84.9%); 5.08x faster over the patched Python (10 rounds, all quiet, load 8 to 18) | 66.4 MiB; Blood 65.2 and 5.0, at most 70.1 at once: 1.06x more (+5.5%) | not read apart; the 16 added: 695.7 to 59.1 MiB, 11.6x less (-91.4%) | `payable-1`, not in the same rounds: cycles of the binary 1.41x less (-28.8%), multiplied as above; of it at the least 1.37x less, and at the most all, as above (inferred) |

How to read the rows of stage 1b, which are cumulative: each binary holds the changes before it.

- All of them come from one run on a loaded machine, off the same 32 groups a deck and layout (The final run of stage 1b). Nothing in them is chained from other runs. The Python of these rows is not that of stage 1's rows, and stage 1's rows stay as they are: in the final run `stage1` itself has 10.0, 12.9 and 10.4 for the engine's CPU, where its rows have 10.3, 12.1 and 11.2; in parallel, wall, 8.07, 7.82 and 3.95, where its rows have 14.6, 11.2 and 9.9 (-44.6, -29.9 and -60.0%); and on broodfire-hatchery a peak of 39.3 MiB for the binary, where its row has 55.3 (-29.0%). It is the same binary in both: this is variation between two runs, not a change of the binary (`final_run_steps_run3.txt`, part b).
- **So compare stages through the last column alone**, whose two sides ran in the same run, and not by reading a column downwards. Read downwards, `threads` in parallel (11.3, 10.9 and 4.93) looks slower than stage 1; in the same run it is 1.42, 1.37 and 1.25 times as fast.
- In brackets: what Blood takes less (-) or more (+) than the side it is set against. "-1.02x" is 1.02 times as slow or as large.
- The last column holds two comparisons, medians of the groups' own ratios: against the change before, and against `stage1`, the stage before. "Binary's peak" is the binary's highest resident size on one core, "largest in parallel" that of the largest of the 16 processes. This run has no control, so no figure there is a verdict: a change's verdict stands in its own section.
- Zada-hedron-grinder's ratios against Python on one core are swollen by this run's slow Python. In the groups in which Python ran fast `threads` has 58.9 for the engine's CPU, where the row has 69.2; end to end 42.2 in CPU, where it has 48.1, and 42.3 in wall time, where it has 47.0; `stage1` has 11.3 for the engine's CPU, not 12.9. Each of its rows has both (`final_run_steps_run3.txt`, part 3).
- "Largest worker" has the ratio of the largest single processes, Python's over Blood's, and says nothing of what the processes held together, which was not measured; nor was it for the two processes on one core, whose column has no ratio for that reason.
- One process on 16 threads was timed beside Python in groups of its own, so its row does not compare it with the 16 processes. Change 6 does: 63 to 67% less wall time for the binaries; its saving of memory is a conditional estimate.

As a whole, an export has gained nothing yet: the exporter still calls Python.
