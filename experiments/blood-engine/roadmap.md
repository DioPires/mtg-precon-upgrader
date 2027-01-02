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
3. **Stage 2 (approved 2026-12-29; steps 1 and 2 done 2026-12-30, steps 3 and 4 on 2026-12-31; step 5 under way): the goldfish for the three decks.** The largest share. Written for Blood from the start, one deck at a time, the smallest first (anvil-chorus, about 28 CPU-s). Same correctness method, identical records on the same library orders, and beside it the same payment questions in the same order and the same counts of work: four since step 1, and 44 counts of searches since step 3. The port equals Python in every decision, every payment question and its answer, and every counted kind of work but one: since step 5's `tries-1` a search for a payment makes fewer tries where its answer cannot change, and their number is held only to be no more than Python's in any of 110,000 games a deck, and exactly in 120 games a label (`README.md`, What "equal to Python" means here, which has each check with its games). It does not repeat Python's bookkeeping passes over its dictionaries, makes the mana costs of a combo line's ways once, in set-up, keeps running totals as they grow, and may make small look-ups that nothing counts otherwise than Python, so a part of the difference in speed is work left out; how much of the time is not measured. By an approximate inventory by counts of elements, no share of the time, it is 47% of what Python goes through in a game of zada-hedron-grinder, 46% for anvil-chorus and 36% for broodfire-hatchery (`results-stage2.md`, What the port does not repeat, counted, in Steps 2 and 3). That departs from the plan's words, "no work is removed before step 5"; each part was put to the owner, who accepted the passes and the sums on 2026-12-30, the small look-ups on 2026-12-31 and the fewer tries on 2027-01-01 (`README.md`, What "equal to Python" means here).
   - 0: the harness, in Python: the reference player, the deals, anvil-chorus's tables, the trace, Python's timings, which of the exporter's tests can be replayed. **Done 2026-12-29** (`results-stage2.md`; `README.md`, Stage 2: the harness of the goldfish).
   - 1: anvil-chorus, the whole game, in `goldfish/`. **Done 2026-12-30**: equal to Python's on the export's 10,000 games and on 100,000 further ones, timed and profiled. Less CPU time than pinned Python and than Python with the owner's separate speed-up patch, medians of 10 pairs (`results-stage2.md`, Which figure to quote, and The benchmark, run 4; `README.md`, Stage 2: the Blood goldfish):

     | | One core | 16 processes |
     |---|---|---|
     | **The engine alone on Python's exact games** | **107x and 72x** | 115x and 79x |
     | The engine alone on its own shuffles, as an export would run it | 135.5x and 92x | 136x and 93x |
     | End to end on its own shuffles | 26x and 17x | 23x and 16x |
     | The same, wall time, all ten rounds | 26x and 17x, load 6 to 15 | 2.3x and 1.7x, load 9 to 20 |
     | The same, peak memory, an upper bound for Blood and for the 16 processes | -1.5x on both (50% more) | 5.5x and 5.4x less |

     Python's part of the end-to-end CPU time, on the binary's own shuffles, is 81% on one core and 83% with 16 processes.
   - 2: zada-hedron-grinder, the whole game, on one binary with anvil-chorus: combo lines and their tutors, payments that keep a line payable, a commander who copies spells. **Done 2026-12-30**: equal to Python's on the export's 10,000 games and on 100,000 further ones, for each deck, timed and profiled. Less CPU time than pinned and than patched Python, medians of 10 pairs (`results-stage2.md`, Which figure to quote for this deck, on `zada-3`; the wall times and their loads: The benchmark, run 6):

     | | One core | 16 processes |
     |---|---|---|
     | **The engine alone on Python's exact games** | **109x and 74x** | 120x and 85x |
     | The engine alone on its own shuffles, as an export would run it | 123x and 84x | 130x and 96x |
     | End to end on its own shuffles | 38x and 26x | 30x and 22x |
     | The same, wall time, the quiet rounds (every sample at a one-minute load under 18) | 36x and 25x, eight rounds | 3.0x and 2.4x, four rounds |
     | The same, peak memory, an upper bound for Blood and for the 16 processes | -1.6x on both (60% more) | 5.2x less on both |

     Python's part of the end-to-end CPU time, on the binary's own shuffles, is 69% on one core and 77% with 16 processes. anvil-chorus takes 2.6% more instructions on this binary than on `anvil-2` (+2.3% to +2.8%), and 2.0% more CPU time by the median (-8.1% to +9.4%).
   - **The owner's decisions of 2026-12-30**: the other two decks follow, zada-hedron-grinder and then broodfire-hatchery, with a report to the owner after the first. Both are done. The policy above holds, for the passes and for the sums; **on 2026-12-31** the owner accepted the small look-ups too, the known ones listed (`results-stage2.md`, Searches the port makes differently, known). The order of the decks was decided on step 1's CPU, wall time and memory against Python twice, the pinned goldfish and the goldfish with the owner's separate speed-up patch, on what it has cost and on the estimate for the rest (`results-stage2.md`, What the next two decks would take).
   - 3: broodfire-hatchery, the whole game, on one binary with the two others, `broodfire-2`: fetch lands, a commander whose Eggs hatch creatures out of the library, what gives haste, counters as creatures enter, several combats a turn. **Done 2026-12-31**: equal to Python's on the export's 10,000 games and on 100,000 further ones, for each of the three decks, in records, payment questions, the four counters and the 44 of the searches. Less CPU time than pinned and than patched Python, medians of 10 pairs, every round at a load under 18 (`results-stage2.md`, The benchmark on `broodfire-2`):

     | | One core, load 4 to 6 | 16 processes, load 4 to 14 |
     |---|---|---|
     | **The engine alone on Python's exact games** | **66x and 50x** (66.3x, 49.6x) | 83x and 63x (83.2x, 62.6x) |
     | The engine alone on its own shuffles, as an export would run it | 72x and 54x (72.4x, 54.2x) | 89x and 68x (89.1x, 67.7x) |
     | End to end on its own shuffles | 29x and 22x (28.7x, 21.5x) | 27x and 21x (27.2x, 20.6x) |
     | The same, wall time, all ten rounds | 29x and 22x (28.7x, 21.5x) | 2.6x and 2.0x (2.60x, 1.99x) |
     | The same, peak memory, an upper bound for Blood and for the 16 processes | -1.5x on both (50% more) | 5.0x and 4.9x less |

     Python's part of the end-to-end CPU time, on the binary's own shuffles, is 60% on one core and 69% with 16 processes. Its first task was to count the searches that equal records do not show: the counters found two places in `zada-3`, one search too few and one too many, with no decision changed, and reading found seven more in this step's first binary, which `broodfire-2` makes as Python does (`README.md`, What "equal to Python" means here).

     The three decks as measured, **each on the binary that was made for it**, over pinned and patched Python; what `broodfire-2` costs the first two over `zada-3`:

     | | anvil-chorus, `anvil-2` | zada-hedron-grinder, `zada-3` | broodfire-hatchery, `broodfire-2` |
     |---|---|---|---|
     | **The engine alone on Python's exact games, CPU, one core** | **107x and 72x** | **109x and 74x** | **66x and 50x** |
     | End to end on its own shuffles, CPU, one core | 26x and 17x | 38x and 26x | 29x and 22x |
     | The same, 16 processes | 23x and 16x | 30x and 22x | 27x and 21x |
     | End to end, peak memory, one core | -1.5x on both | -1.6x on both | -1.5x on both |
     | The same, 16 processes | 5.5x and 5.4x less | 5.2x less on both | 5.0x and 4.9x less |
     | `broodfire-2` over `zada-3`, instructions and CPU time | +4.3% and +2.7% | +5.1% and +2.8% | |
   - 4: the summary of the faithful port, under the policy above and before any tuning. **Done 2026-12-31**: the three decks on one binary, `broodfire-2`, against pinned and patched Python. anvil-chorus and zada-hedron-grinder were timed again on it, twice each on a busy machine, and both runs count: medians over their 20 pairs, wall time also over the quiet rounds alone. broodfire-hatchery's run of step 3 stands, 10 pairs, all quiet (`results-stage2.md`, Step 4):

     | | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
     |---|---|---|---|
     | Load: one core; 16 processes | 12 to 31; 12 to 29 | 8 to 39; 16 to 52 | 4 to 6; 4 to 14 |
     | **The engine alone on Python's exact games, CPU, one core** | **104x and 69x** | **105x and 75x** | **66x and 50x** |
     | End to end on its own shuffles, CPU, one core | 25x and 17x | 39x and 26x | 29x and 22x |
     | The same, 16 processes | 21x and 14x | 29x and 20x | 27x and 21x |
     | The same, wall time, one core, quiet rounds | 26x and 16x, two rounds, load 12 to 14 | 39x and 28x, 7 rounds, load 8 to 16 | 29x and 22x, 10 rounds, load 4 to 6 |
     | The same, all rounds | 24x and 16x, load 12 to 31 | 40x and 26x, load 8 to 39 | the same ten |
     | The same, wall time, 16 processes, quiet rounds | 2.3x and 1.5x, 10 rounds, load 12 to 17 | 3.2x and 2.1x, two rounds, load 16 to 18 | 2.6x and 2.0x, 10 rounds, load 4 to 14 |
     | The same, all rounds | 2.4x and 1.6x, load 12 to 29 | 3.3x and 2.4x, load 16 to 52 | the same ten |
     | End to end, peak memory, one core, an upper bound for Blood | -1.6x on both | -1.7x and -1.6x | -1.5x on both |
     | Python's part of the end-to-end CPU on its own shuffles, one core | 81% | 69% | 60% |

     It is the combined gain of the faithful port on the games checked: language, layout and the work left out under the policy, not measured apart; what repeating that work would cost is not known.
   - 5: speed, one change measured at a time as in stage 1b, threads last. **Under way** since 2026-12-31 (`results-stage2.md`, Step 5: speed); figures in the order anvil-chorus, zada-hedron-grinder, broodfire-hatchery, one core, own shuffles:
     - **The measurement, done**: where the time went on `broodfire-2`, on a loaded machine. Python's part was 81%, 70% and 63% of the CPU time end to end, and `held`, which holds each value of an answer of records against the contract, 57%, 48% and 44% by itself. The load overstates Python's part: broodfire-hatchery's is 60% in its quiet run.
     - **The owner's decision of 2026-12-31 on it**: step 5 may change how Python handles the binary's answer, and the binary computes each chunk's figures itself, with the records of each game only when a test or the comparison asks.
     - **Change A, `kept-attackers`, one list of a turn kept from turn to turn: measured, not kept.** 6.0x, 2.3x and 1.1x fewer allocations a game (10,000 games, each chunk's first left out); over 40 pairs of 100,000 games, at loads of 6 to 19, 0.25% to 0.53% fewer instructions, and within the noise in cycles and CPU time on each deck. The lesson: all of allocation, copying and freeing is 1.1% to 3.5% of the binary's profile, so a change of storage alone does not show in time.
     - **Change B, `figures-1`, the answer as each chunk's figures: kept by its rule**, a gain on every deck in CPU time end to end against the same binary's records, 20 pairs beside a control, at loads of 12 to 16: 4.2x, 2.8x and 2.3x less. Over 20 further rounds beside Python 4.05x, 2.75x and 2.35x less, and 106x, 99x and 76x less than pinned Python, 70x, 70x and 57x less than patched, at loads of 5 to 40. Python's part is 22%, 18% and 14% in those 20 rounds. An answer of figures is checked as a sum and not game by game, which the owner accepted for this experiment alone; the audit of one chunk is the alternative, and the default if the exporter is ever to call a binary.
     - **Refused since `strict-1`** (owner, 2026-12-31; done 2027-01-01): a name spelt as an object, which `broodfire-2` and `figures-1` play, and an audit past the contract's own bound, which `figures-1` refuses only as past the number of chunks, so that it would pass in a request of more than 2^31 chunks alone (by reading, not observed). The adapter sends neither. Within the noise in speed, as expected.
     - **Change C, the binary's own work, one label a change. Its first group, the search for a payment: done 2027-01-01**, four candidates tried and four kept, by cycles of the binary against the label before, 40 pairs each beside a control at loads of 6 to 42, answers of figures: `insert-1` 1.02x, 1.04x and 1.18x fewer, `passes-1` 1.04x, 1.03x and 1.04x, `tries-1` 1.12x, 1.09x and 1.11x, `payable-1` within the noise, 1.02x and 1.06x. Multiplied, 1.21x, 1.18x and 1.44x fewer than `figures-1`, and by arithmetic about 1.15x, 1.14x and 1.35x less CPU time end to end; neither was measured directly. In `payable-1` the search is 9.4% to 9.7%, 7.4% to 7.5% and 15.3% to 17.1% of the binary's profile, where it was 24.5%, 20.0% and 41.8%.
     - **Which of it is the language's**: by label, those that make every try give 1.06x, 1.06x and 1.23x and those that leave tries out 1.15x, 1.11x and 1.17x. The owner allowed the fewer tries on 2027-01-01 where the answer cannot change. What Python could leave out too is at the least the second and, with all of `passes-1`, whose own share was not separated, at the most 1.19x, 1.14x and 1.22x. anvil-chorus's 1.15x has `payable-1`'s 2.3% in it, within the noise there; `tries-1` alone is 1.12x. That Python would gain as much is inferred.
     - **Against Python, `payable-1`**, CPU time end to end on one core, the quiet rounds (6, 8 and 10 of 10, at loads of 11 to 17, 6 to 14 and 5 to 15): 125x, 107x and 94x less than pinned and 79x, 75x and 68x less than patched. Wall time with 16 processes, all ten rounds, few of them quiet (1, 3 and 5; loads of 11 to 31): 8.4x, 5.9x and 6.4x, and 5.0x, 4.2x and 4.7x faster.
     - **Change C's second group, the lines and the assembly's costs: done, landed 2027-01-02**, four candidates tried and four kept, measured on 2027-01-01 in the same way (40 pairs each beside a control, loads of 5 to 23, answers of figures), by cycles against the label before: `fetches-1` 1.35x, 1.34x and 1.29x fewer, `zones-1` within the noise, 1.09x and 1.06x, `library-1` within the noise, 1.11x and 1.01x, `sets-1` within the noise, 1.12x and 1.02x. Multiplied, 1.34x, 1.82x and 1.41x fewer than `payable-1`, and by arithmetic about 1.23x, 1.56x and 1.31x less CPU time end to end on one core; neither was measured directly. The lines are 6.3% to 7.0%, 30.2% to 30.9% and 7.8% to 8.0% of `sets-1`'s profile, where they were 24% to 26%, 56% to 60% and 30% to 32%.
     - **That group is mainly work left out, not the language.** What Python could leave out too (inferred): `fetches-1` and `zones-1` alone 1.35x, 1.46x and 1.37x; with all of `sets-1` 1.35x, 1.64x and 1.39x; with `library-1` as well 1.35x, 1.82x and 1.41x, which on the last two decks is the whole group (`results-stage2.md`, What of the gain is less work than Python's).
     - **Against Python, `sets-1`**, CPU time end to end on one core, the quiet rounds (8, 8 and 10 of 10): 136x, 178x and 118x less than pinned and 91x, 127x and 91x less than patched. By arithmetic, without what Python could leave out too in both groups, at the lowest of its three rows and the first group's part at its most, 96x, 103x and 76x, and 64x, 74x and 58x. Wall time with 16 processes, all ten rounds (10, 4 and 10 of them quiet): 5.4x, 5.6x and 6.6x, and 4.1x, 4.1x and 5.1x faster. On two decks that is under `payable-1`'s, because Python's own time moved: on anvil-chorus 8.4x and 5.0x then, pinned Python 3.79 s then and 2.13 now (44% less, 1.78x faster) while Blood took 12% less (1.14x faster); on zada-hedron-grinder 5.9x and 4.2x then, pinned Python 6% less (1.06x faster) and Blood 1% less (1.01x faster). They are two separate runs, so they cannot give the group's gain in wall time.
     - **The owner's decision 17, 2027-01-01**: a line's pricing is not remembered while hand, library and battlefield have not moved. Five of the 47 counters would fall below Python's, for at most, by arithmetic, 1.02x, 1.08x and 1.03x less CPU time end to end on one core.
     - **What is left, by the most each could give end to end on one core** if all of it went (two profiles of `sets-1` at loads of 7 to 16, and the run that splits Python's part, at 10 to 11). The board and the search are ported again from `main` first, below:

       | | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
       |---|---|---|---|
       | Python's part, all of it | 1.45x | 1.47x | 1.29x |
       | The board read for mana | 1.20x | 1.11x | 1.15x to 1.16x |
       | Casts | 1.19x to 1.20x | 1.15x | 1.10x |
       | The rest of the search for a payment | 1.09x to 1.10x | 1.09x | 1.22x |
       | The rest of the lines and the assembly's costs | 1.05x | 1.26x to 1.27x | 1.06x to 1.07x |

     - **Next: the catch-up to `main`**, below. Then the owner's go-ahead for change D, threads: they have more to give than with an answer of records, since the binary is 69.1%, 67.9% and 77.4% of the CPU time of a process that asks for all 16 chunks (`sets-1`, the run that splits Python's part), where it was 19% to 37% (the measurement on `broodfire-2`, at loads of 12 to 44). The export's own layout, 16 processes of a chunk each, gains nothing by them.
   - **The catch-up: the Blood goldfish on `main`'s rules** (the owner's decisions 14 to 16, 2027-01-01). **Under way: steps 1 and 2 done 2027-01-02, step 3 next.** The goldfish on `main` has changed since the exporter that this port equals (a new mulligan, a new land order, mana that pays one kind of spell only, tutors that put their card on top of the library), and threads and the final summary are to describe the one in use. `main` is pinned at `ee8b2b74`; a later change there that alters a game of the three decks is brought to the owner. It had moved three commits by the day of the cut, to `9c17ef8b`, none of which alters a game: the exporter's Python there gives the committed figures of the three decks exactly (`results-stage2.md`, The catch-up, Step 2). The branch of this file, `worktree-blood-engine-2`, is cut from `9c17ef8b`; `worktree-blood-engine` is the record, at whose head the tests run that hold stage 1's engines and the goldfish labels so far to the old exporter. Which tests return with which of the steps below: `README.md`, This branch, and the record. "No more tries than Python's" is read there as Python with its memory of answers switched off. Stage 1's engine is not ported again. The steps:
     1. The mulligan's trial, in a copy of today's source: whether a list that grows can hold 58 copies of the board and the pool, each played forward by itself. If it needs another design of `Game`, the owner decides before anything else is built. **Done 2027-01-02: it can, with a module of its own and no change to `Game`** (`results-stage2.md`, The catch-up, Step 1). A line needs its hand and library beside the two.
     2. The new branch, and the harness on `main`'s Python. No rule in Blood yet. **Done 2027-01-02** (there, Step 2): version 2 of the contract on Python's side (`README.md`, Stage 2: the harness of the goldfish), the export's 10,000 games a deck recorded in both kinds of deal with their work, and the old suite run at its head.
     3. In Blood: who a payment is for, handed to every call; the land order; among equal finds of a fetch land the one that costs no life. Held to the games recorded in step 2 without the tutors of step 5 (`goldfish_reference.without_top_tutors`), dealt from after their mulligans: all 10,000 of anvil-chorus and broodfire-hatchery, and the 8,064 of zada-hedron-grinder in which no mana of Cavern of Souls is ever in a pool (`limited` in `bench/results/goldfish_recorded_catchup_run1.json` names the others).
     4. Mana that pays one kind of spell only, and mana added counted by its source.
     5. The tutors that put their card on top of the library. Four checks of this step alone: the real hand and library are unchanged after a pricing for supposed ones; the card that is found counts as in the hand where a line is passed over because no card of the hand can supply it; what the library holds, the set and the copies, is right as soon as one copy has moved to the top; and the line checks are right when they are asked of some of the lines and not all.
     6. The mulligan.
     7. The whole proof, as for the labels here, and a new baseline: timings, a profile and a ranking, and one session in which five sides are timed together: the last binary of the old branch and the caught-up one, the old Python as pinned, the old Python with the speed-up patch, and `main`'s. Two checks hold a label to the one before it, the same bytes of its answers and the comparison of 160 games a deck and kind of deal: neither can cross the change of rules, so both resume with the label that follows the caught-up one.

     **What a caller there meets in `lines.blood`, `library.blood` and `game.blood`** as they stand, since `main` also prices lines for a hand and a library that are only supposed:
     - The library that is supposed drops every copy of the card that is found: `library.held().without(...)`, and not `take`, which drops one.
     - `combo_costs` and `assembly_costs` take a whole `Library` and ask it for `held()` alone: a set of cards would do, and can be made up.
     - `Zones.hand` is a set of cards without their number. A tutor that is spent leaves by one copy, which the set cannot say; and `Zones.of`'s `cast` takes one copy out of the hand but also puts the card out on the battlefield.
     - Zones read with `for_combo` false (`lines.blood:20`) leave out which permanents are out as spells (`out_as_spell`) and which are ready (`settled`). They are no empty battlefield: `out` is whole all the same (`:43`), and the spell being cast is in `out_as_spell` in either case (`:52` to `:56`). To `combo_costs` a piece on the battlefield that is in neither the hand, the library nor `out_as_spell` then reads as out as a land, which nothing brings (`:219` to `:231`), so its line is dropped without a word. Nothing prevents that they are handed to it: a type for each, or none without.
     - `combo_costs` goes through all the combo lines; `main` prices one, or some.
     - `main` prices the combo lines in another form there (`costs_in_reach` in the exporter): every piece is kept, but none has to be ready and none has to start the line (`readyPieces` and `startPiece` are cleared), and where the commander is not on the battlefield the lines that name it are priced as if it were, with its cost added.
     - `Game.combo_is_open` cannot be used again there: it says whether the deck has a combo line and none was ready yet.
     - `game.costs` and `game.lacking` are shared by all pricings, so one made inside another can overwrite the outer one's. `Game.price_combos` and `Game.price_assembly` empty `game.costs`; `combo_costs` and `assembly_costs` only add to it. `Lacking.clear` empties the ways and leaves `open` as it was (`lines.blood:82`), which `assembly_costs` alone empties.
     - Python counts each pricing of a supposed hand and library as it counts the others, so each has to be made and counted.
     - `Library` cannot put a card on top.
     - `Library.new` has an empty list of cards beside the deck's full counts until `begin` (`library.blood:14`): a game that asks it before is told that every card is there.
     - A namespace of its own for `Library`, with its parts private there, would let the compiler hold what a count of spellings in the source only looks for now.
   - 6: the summary of the stage, after the catch-up and change D. The goldfish's new mulligan comes with the catch-up; stage 1's engine keeps the old one, since it is not ported again (decision 14).
4. **Stage 3: the export path.** Process start, JSON across the boundary and the merge, once the two simulations are in Blood; then what the tests gain from it. Measured in change 6: with 16 threads the binary's part of a request takes 26 to 41 ms, and the adapter's reading and checking of the answer in Python 68 to 209 ms after it, so the boundary is now the larger part. The final run of stage 1b has it at 73 to 86% of the wall time of one process on 16 threads, and 25 to 44% of the CPU time on one core. An unmeasured expectation: at full size the mana simulation alone takes a fifth to a third of a second of CPU in Blood today (change 5: 0.21 to 0.33 s at a load of 17 to 26); the goldfish took 28 to 53 CPU-seconds in Python on these decks on a busy machine, and is ported for all three: end to end on one core it takes, on its own shuffles, 0.85 CPU-seconds for anvil-chorus, 81% of them Python's, 1.09 for zada-hedron-grinder, 69% of them Python's, and 1.08 for broodfire-hatchery, 60% of them Python's (stage 2, steps 1 to 3, each deck on its own binary, with an answer of records), so there the boundary was the larger part too. With an answer of figures, step 5's change B, it is 0.23, 0.42 and 0.58 CPU-seconds, 22%, 18% and 14% of them Python's, on a loaded machine, on `payable-1` 0.20, 0.39 and 0.37, 26%, 21% and 17% of them Python's (10 rounds, loads of 5 to 32), and on `sets-1` 0.158, 0.248 and 0.295, 32%, 32% and 24% of them Python's (10 rounds, loads of 5 to 26): that part of this stage, the reading and checking of the answer, is done for the goldfish. No export has run on any Blood binary, since the exporter still calls Python, so no figure exists yet for a whole one. For a deck whose two simulations are both ported, full-size coverage could be restored in the tests.

Stop when a stage's gain is small against its cost; record why.
