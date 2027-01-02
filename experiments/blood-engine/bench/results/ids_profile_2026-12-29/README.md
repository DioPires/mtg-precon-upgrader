# Profile of `ids`, 2026-12-29

Where the time of stage 1b's change 2 goes, by the method of `../stage1_profile_2026-12-29/` (its `README.md`): macOS `sample PID 60 1 -mayDie` on a build with symbols, one fresh process a run, by that folder's `scripts/prof.py`. The source is that of the binary `05f511b1` (`engine-1b/` before its commit). The machine was shared and busy: load 33 to 61, each run's in `runs.jsonl`.

Three things differ from stage 1's profile:

- **400,000 games a run, not 100,000**: `scripts/requests.py` of that folder with that number, the same 16 seeds. `ids` plays 100,000 games in about half a second, most of which had gone by when the sampler had attached at this load (of two trial runs a deck, two in all held samples and none of anvil-chorus's; not kept). At 400,000 games a run takes more CPU and about as much wall time as stage 1's did: median CPU 2.16, 1.97 and 2.87 s (anvil-chorus, zada-hedron-grinder, broodfire-hatchery) against 1.48, 1.27 and 1.60 s, median wall time of the loops 3.22, 2.89 and 4.24 s against 3.33, 2.72 and 3.37 s, 16 runs each (`runs.jsonl`; stage 1's `sample/` and `sample2/`).
- **Lookups are split** (`scripts/classify_ids2.py`, on top of that folder's `classify2.py`) into names looked up, lists of cards searched and tables read. What counts as each is defined in that script alone (`LOOKUPS`), and printed at the head of each output.
- **One run of the 48 holds no samples**, one of anvil-chorus's, whose medians are of 15 runs; stage 1's are of 16.

Both profiles are of builds without link-time optimisation, so neither is of a binary that was timed as `ids` or `lto`.

Files:

- `sample/`: 16 runs a deck, built with `--symbols` and no `--lto`, as stage 1's samples were (binary `5fe2ee5f`). These are the shares set beside stage 1's.
- `sample_lto/`: 6 runs a deck, built with `--symbols --lto thin` (binary `15dee58d`), the flags of the binary timed. Such a build has no source lines, so what stage 1's script tells by the line (inlined copies and table reads, the shuffle) falls under "rest"; allocation, payment and record keeping can be compared, and agree with `sample/` within 5 points.
- `shares_run2.txt`: the shares of both, by cause and by phase, and stage 1's samples put through the same script (`classify_ids2.py`). A few of stage 1's samples (0.37, 0.06 and 0.05% of all) stood in the sets of places in play and are left under names, where its own profile has them; for `ids` they are under those sets.
- `shares.txt`: superseded, made by `scripts/classify_ids.py`; its first line says what was wrong.

Both builds with symbols gave stage 1's answers byte for byte on the benchmark's three requests.

Medians over the runs of the share of a run's samples; stage 1's in brackets. The three parts are medians of their own and need not add up to the first row's. Shares of a smaller whole: `ids` takes about 0.4 of stage 1's CPU time, so a share two to two and a half times as large is about the same time.

| Cause | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Lookup: names; for `ids`, the three below | 9.6% (46.3%) | 5.9% (43.9%) | 5.2% (40.3%) |
| of it, a name looked up | 0.0% | 1.3% | 0.0% |
| of it, a list of cards searched | 4.7% | 1.5% | 2.6% |
| of it, a table read | 5.1% | 2.7% | 2.6% |
| Allocate, free, drop | 30.4% (18.2%) | 34.8% (21.7%) | 24.7% (16.9%) |
| Copies | 15.0% (10.8%) | 15.5% (12.8%) | 12.4% (11.2%) |
| Payment | 14.8% (7.4%) | 14.4% (5.9%) | 25.7% (12.9%) |
| Record keeping | 4.6% (2.8%) | 4.7% (2.2%) | 7.9% (4.9%) |
| Shuffle | 5.5% (2.0%) | 5.8% (2.9%) | 4.1% (1.9%) |
| JSON written | 2.4% (0.6%) | 2.0% (0.8%) | 4.4% (1.9%) |
| JSON read, start, stdout, exit | 0.6% (0.2%) | 0.7% (0.2%) | 0.9% (0.4%) |
| Ids and tables made, once a chunk | 0.0% | 0.0% | 0.0% |

- The names left are zada-hedron-grinder's figure, which a record keeps under its key (`run_simulation`): change 5's part.
- By phase, `castable` is the largest: 37.1, 36.6 and 40.4%.
- Ids and tables are made once a chunk. The benchmark's chunks have a quarter of these games, so their share there is up to four times this one.
