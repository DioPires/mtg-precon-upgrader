# Blood port: where the time goes, and what follows stage 1

Goal (owner, 2026-12-28): keep porting simulation code to Blood for anvil-chorus, zada-hedron-grinder and broodfire-hatchery until the gains in run time, CPU and memory flatten, and learn Blood for future work.

This file holds the measurements that decide what to port next; every figure, with its raw file, is in [`results.md`](results.md), stage 2's in [`results-stage2.md`](results-stage2.md). The stages below are a proposed order; each stage gets its own plan before it starts, and those of stages 1b and 2 are approved.

## Measured 2026-12-28 (Python, commit 867d9008, busy shared machine)

An export of one deck runs two simulations from `scripts/export_simulation_results.py`: the mana simulation (100,000 games on the shared core, `scripts/mana_engine_lib.py`) and the goldfish (10,000 games, game logic inside the exporter). Each runs as 16 chunks in a worker pool.

CPU-seconds per export, two runs each (worker start-up included, about 1.0 to 1.5 s a pool):

| Deck | Mana simulation | Goldfish | Mana share of CPU |
|---|---|---|---|
| anvil-chorus | 15.0 / 16.3 | 27.6 / 28.9 | 35 / 36% |
| zada-hedron-grinder | 15.6 / 16.1 | 53.1 / 51.6 | 23 / 24% |
| broodfire-hatchery | 15.8 / 18.2 | 40.6 / 45.9 | 28 / 28% |
| eternal-harvest | 16.2 / 17.8 | 48.9 / 56.3 | 25 / 24% |
| chain-ignition | 16.0 / 16.2 | 134.3 / 142.3 | 11 / 10% |

- All 15 decks on the shared core, the first run of each: mana 33% of CPU, goldfish 66%; range 11% (chain-ignition) to 68% (hidden-legion).
- Everything else in an export (start, imports, building and writing the output): 0.35 to 0.81 s wall, and 1.65 s for hidden-legion.
- Mana core alone, engine only, one core: 13.2 / 13.4 / 15.1 CPU-s for the three decks (`python_baseline_867d9008.json`).
- Simulation tests (29 files, 2,048 tests): 2,104 CPU-s in a first run (one-minute load 39 before it, 63 after) and 1,663 in a second (61 before, 51 after) (`bench/results/time_split_2026-12-28/tests/`). One test, `test_the_json_mode_writes_the_decks_simulation` (14 full exports), is 52% of the first and 60% of the second. The goldfish in those 14 exports comes to about 39% of the second run's CPU (643.4 of 1,663 CPU-s), if it costs the same CPU seconds inside the test as in the exports run alone; the goldfish that other tests play is not in it, and no split of the whole by kind of work was measured (`results.md`, The simulation tests).
- Raw figures and the driver: `bench/results/time_split_2026-12-28/` (`A.jsonl`: the five decks above, and perpetual-bloom and scorched-orbit, whose mana simulations do not use the shared core, two runs each; `A_rest.jsonl`: the other ten decks on the shared core, one run each).

Outside this work, noted for the owner of the exporter: hidden-legion and verdant-tide run their 100,000 mana games twice per export (`export_simulation_results.py:13515` and `:13717`), about 34 and 20 CPU-s each time.

## What the figures say

- The mana core is about a quarter to a third of export CPU for the three decks (23 to 36%). A perfect port of it cannot remove more than that.
- The goldfish is the larger part: 63 to 77% of export CPU for the three decks (anvil-chorus 63 and 64%, broodfire-hatchery 71 and 71%, zada-hedron-grinder 76 and 77%), on a tenth of the games.
- For the tests, most of the cost is full exports, so the tests get faster only as far as an export does.
- On 2026-12-29 it was proposed, in the fleet migration, to run the full-size command-line tests (`tests/test_mana_engine_lib.py`) at full size for one deck a test and at 16 or 100 games for the others, which would take about 1,566 CPU-seconds out of the suite (the proposal's figure, not measured here; not part of this branch). If that lands, the tests' figures above are older than it, and the tests are largely no longer a reason for the port: the target is export time.

## Stage 1 and the proposed order after it

Every stage reports wall time, CPU time and peak memory against the stage before it, on a tree where parity passes, and adds what it taught us about Blood to `README.md`.

1. **Stage 1 (done): the mana core, line for line.** String names as keys, same structure as Python: the closest figure to a language-only comparison. Python takes 10.3 (anvil-chorus), 12.1 (zada-hedron-grinder) and 11.2 (broodfire-hatchery) times Blood's CPU for the engine alone on one core, medians of 7 pairs (`README.md`, Results). Ceiling: the mana share above.
2. **Stage 1b (approved 2026-12-29, done 2026-12-30): the same core written for Blood**, for the same three decks, in `engine-1b/`; stage 1's `engine/` is frozen. Seven changes, one commit each, each measured against the one before (`README.md`, One change against another), so the gain from design is separate from the gain from the language and the ledger shows what each change bought. A change that gains on no deck or loses on one is taken out again, but one within the noise may stay if it makes the code no harder to read.
   - 0: the harness: labelled binaries, a benchmark of Blood against Blood with a control, the same-records check, the refusal cases. No speed change. **Done 2026-12-29** (`results.md`, Change 0).
   - 1: flags only: stage 1's source built with `--lto thin`. **Done 2026-12-29, kept**: 7 to 8% fewer cycles on each deck (`results.md`, Change 1).
   - 2: integer card ids: zones hold ids, and every table and cost memo is read by id. Costs stay lazy: a card is priced when a game first reads it, by the same two readers and in the same order as in Python, so no refusal moves. **Done 2026-12-29, kept**: 53 to 58% fewer cycles on each deck than change 1 (`results.md`, Change 2).
   - 3: buffers reused across turns and games. **Done 2026-12-29, kept**: 8.7 to 12.5% fewer cycles than change 2 and 8.7 to 11.2% less CPU, a deck, 36 to 40% fewer allocations (`results.md`, Change 3).
   - 4: payment without building lists. **Done 2026-12-29, kept**: 35 to 38% fewer cycles and less CPU than change 3 on each deck, 0.2 to 0.4 allocations a game where there were 107 to 124 (`results.md`, Change 4).
   - 5: records kept in arrays. **Done 2026-12-29, kept**: 8 to 10% fewer cycles and 5 to 11% less CPU than change 4, a deck, and 19 to 41% less peak memory, the cause of which was not measured; in runs of up to 10,000 games no game allocates for its record any more (`results.md`, Change 5).
   - 6: threads: one process plays the 16 chunks on a pool. Judged on the whole request by a rule of its own (owner, 2026-12-29: one process on 16 threads against 16 processes, wall time and peak memory, and no loss in cycles on one thread). **Done 2026-12-29, kept**: 63 to 67% less wall time for the binaries' part of the request, a deck, and an estimated 22 and 24% less (the median pair; the weak ends of the intervals are 15 and 18%) resident memory than the 16 processes held at once on anvil-chorus and zada-hedron-grinder, only if no living process fell by more than 48 KiB between two readings, which is observed and not guaranteed; not decided on broodfire-hatchery, by footprint on any deck, or at 400,000 games; no loss shown; 5.5 to 7.5 times as much as the largest of the 16, at 400,000 games 9.7 to 11.3; within the noise in cycles on one thread (`results.md`, Change 6). Landed as `ed02aa8d`, its commit named in `STAGES` by `725e1f46`.

   The answer's format stays version 1, JSON; it is chosen anew in stage 3. **The final run, done 2026-12-30**: Python timed again once, together with stage 1 and all six changes, 32 groups a deck, on a loaded machine (`results.md`, The final run of stage 1b, and Gains so far). In the order anvil-chorus, zada-hedron-grinder, broodfire-hatchery, medians, with `threads`, the last binary:

   | One core | Against Python | Against stage 1 |
   |---|---|---|
   | The engine alone, CPU | 48.4, 58.9 and 43.2x (zada-hedron-grinder in the groups in which Python ran fast; 69.2x over all) | 4.87, 5.20 and 4.16x over all groups (79, 81 and 76% less) |
   | End to end, CPU | 36.5, 42.2 and 24.4x (zada-hedron-grinder likewise; 48.1x over all) | 3.89, 3.99 and 2.79x (74, 75 and 64% less) |
   | The binary's peak memory | not set against each other: the two sides' processes are not alike | 2.08, 2.02 and 2.39x less (52, 50 and 58%) |

   Which kinds of change paid: `README.md`, Stage 1b as a whole. An export has gained nothing yet: the exporter still calls Python.
3. **Stage 2 (approved 2026-12-29; step 1 done 2026-12-30; the owner decided the same day that the other two decks follow, zada-hedron-grinder first): the goldfish for the three decks.** The largest share. Written for Blood from the start, one deck at a time, the smallest first (anvil-chorus, about 28 CPU-s). Same correctness method, identical records on the same library orders, and beside it the same payment questions in the same order and the same four counts of work. The port is equal to Python in every decision and does not repeat Python's bookkeeping passes over its dictionaries, so a part of the difference in speed is work left out: some 10% more CPU time if it were repeated, an estimate from stand-ins and not a measurement. That departs from the plan's words, "no work is removed before step 5"; it was put to the owner on 2026-12-30, who accepted it the same day (`results-stage2.md`, Work that the first binary left out).
   - 0: the harness, in Python: the reference player, the deals, anvil-chorus's tables, the trace, Python's timings, which of the exporter's tests can be replayed. **Done 2026-12-29** (`results-stage2.md`; `README.md`, Stage 2: the harness of the goldfish).
   - 1: anvil-chorus, the whole game, in `goldfish/`. **Done 2026-12-30**: equal to Python's on the export's 10,000 games and on 100,000 further ones, timed and profiled. Less CPU time than pinned Python and than Python with the owner's separate speed-up patch, medians of 10 pairs on a quiet machine (`results-stage2.md`, Which figure to quote, and The benchmark, run 4; `README.md`, Stage 2: the Blood goldfish):

     | | One core | 16 processes |
     |---|---|---|
     | **The engine alone on Python's exact games** | **107x and 72x** | 115x and 79x |
     | The engine alone on its own shuffles, as an export would run it | 135x and 92x | 136x and 93x |
     | End to end on its own shuffles | 26x and 17x | 23x and 16x |
     | The same, wall time | 26x and 17x | 2.3x and 1.7x |
     | The same, peak memory, an upper bound for Blood and for the 16 processes | -1.5x on both (50% more) | 5.5x and 5.4x less |

     Python's part of the end-to-end CPU time is 81% on one core and 83% with 16 processes.
   - **The owner decided on 2026-12-30**: the other two decks follow, zada-hedron-grinder first, with a report to the owner after it; and the policy above holds. The decision was made on step 1's CPU, wall time and memory against Python twice, the pinned goldfish and the goldfish with the owner's separate speed-up patch, on what it has cost and on the estimate for the rest (`results-stage2.md`, What the next two decks would take). Nothing of steps 2 to 6 is started.
   - 2 and 3, if the owner has them follow: zada-hedron-grinder, then broodfire-hatchery. 4: the port, under the policy that the owner settles, against Python, each deck. 5: speed, one change measured at a time as in stage 1b. 6: the summary.
4. **Stage 3: the export path.** Process start, JSON across the boundary and the merge, once the two simulations are in Blood; then what the tests gain from it. Measured in change 6: with 16 threads the binary's part of a request takes 26 to 41 ms, and the adapter's reading and checking of the answer in Python 68 to 209 ms after it, so the boundary is now the larger part. The final run of stage 1b has it at 73 to 86% of the wall time of one process on 16 threads, and 25 to 44% of the CPU time on one core. An unmeasured expectation: at full size the mana simulation alone takes a fifth to a third of a second of CPU in Blood today (change 5: 0.21 to 0.33 s at a load of 17 to 26); the goldfish took 28 to 53 CPU-seconds in Python on these decks on a busy machine, and is ported for anvil-chorus alone, where it takes 0.85 CPU-seconds end to end on one core of a quiet one, 0.69 of them Python's (stage 2, step 1), so there the boundary is the larger part too. No export has run on either binary, so no figure exists yet for a whole one. For a deck whose two simulations are both ported, full-size coverage could be restored in the tests.

Stop when a stage's gain is small against its cost; record why.
