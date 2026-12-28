# Blood port: where the time goes, and what follows stage 1

Goal (owner, 2026-12-28): keep porting simulation code to Blood for anvil-chorus, zada-hedron-grinder and broodfire-hatchery until the gains in run time, CPU and memory flatten, and learn Blood for future work.

This file holds the measurements that decide what to port next. The stages below are a proposed order, not an approved plan: each stage gets its own plan before it starts.

## Measured 2026-12-28 (Python, commit 867d9008, busy shared machine)

An export of one deck runs two simulations from `scripts/export_simulation_results.py`: the mana simulation (100,000 games on the shared core, `scripts/mana_engine_lib.py`) and the goldfish (10,000 games, game logic inside the exporter). Each runs as 16 chunks in a worker pool.

CPU-seconds per export, two runs each (worker start-up included, about 1.0 to 1.5 s a pool):

| Deck | Mana simulation | Goldfish | Mana share of CPU |
|---|---|---|---|
| anvil-chorus | 15.0 / 16.3 | 27.6 / 28.9 | about 35% |
| zada-hedron-grinder | 15.6 / 16.1 | 53.1 / 51.6 | about 23% |
| broodfire-hatchery | 15.8 / 18.3 | 40.6 / 45.9 | about 28% |
| eternal-harvest | 16.2 / 17.9 | 48.9 / 56.3 | about 25% |
| chain-ignition | 16.0 / 16.2 | 134.3 / 142.3 | about 11% |

- All 15 decks on the shared core, one run each: mana 33% of CPU, goldfish 66%; range 11% (chain-ignition) to 68% (hidden-legion).
- Everything else in an export (start, imports, building and writing the output): about 0.5 s wall.
- Mana core alone, engine only, one core: 13.2 / 13.4 / 15.1 CPU-s for the three decks (`python_baseline_867d9008.json`).
- Simulation tests (29 files, 2,048 tests): 1,663 CPU-s in one run. Derived split, not measured directly: goldfish about 44%, mana core at most 36%, start-up and compiling about 20%. One test, `json_mode_writes_the_decks_simulation` (14 full exports), is 60% of that CPU.
- Raw figures and the driver: `bench/results/time_split_2026-12-28/` (`A.jsonl`: the five decks above, two runs; `A_rest.jsonl`: the other ten core decks, one run).

Outside this work, noted for the owner of the exporter: hidden-legion and verdant-tide run their 100,000 mana games twice per export (`export_simulation_results.py:13515` and `:13717`), about 34 and 20 CPU-s each time.

## What the figures say

- The mana core is at most about a third of export CPU for the three decks (23 to 35%). A perfect port of it cannot remove more than that.
- The goldfish is the larger part: 65 to 77% of export CPU for the three decks, on a tenth of the games.
- For the tests, most of the cost is full exports, so the tests get faster only as far as an export does.

## Proposed order after stage 1

Every stage reports wall time, CPU time and peak memory against the stage before it, on a tree where parity passes, and adds what it taught us about Blood to `README.md`.

1. **Stage 1 (in build): the mana core, line for line.** String names as keys, same structure as Python: the closest figure to a language-only comparison. Ceiling: the mana share above.
2. **Stage 1b: the same core written for Blood.** Integer card ids, tables resolved once, one process for all chunks (threads if Blood offers them), leaner records. Measured against stage 1, so the gain from design is separate from the gain from the language.
3. **Stage 2: the goldfish for the three decks.** The largest share. First step is a profile of which parts of the exporter's goldfish these three decks reach, then the smallest first (anvil-chorus, about 28 CPU-s). Same correctness method: identical records on the same library orders.
4. **Stage 3: the export path.** Process start, JSON across the boundary and the merge, once the two simulations are in Blood; then what the tests gain from it.

Stop when a stage's gain is small against its cost; record why.
