# Profile of `payment`, 2026-12-29

Where the time of stage 1b's change 4 goes, by the method of `../ids_profile_2026-12-29/` (its `README.md`): macOS `sample PID 60 1 -mayDie` on a build with symbols, 400,000 games a run, one fresh process a run, by `../stage1_profile_2026-12-29/scripts/prof.py`. The source is that of the binary `5fd7533b`, the first build of `payment`. The two after it, `23f8ea9b` and `11f21cb3`, check more of the declaration, once a request, before the first game, so the profile was not taken again.

What differs from the profile of `ids`:

- **The load**: 3 to 4 here (each run's in `runs.jsonl`), 33 to 61 there. So the CPU seconds of the two do not compare; the shares do, with care.
- **`buffers` was not profiled** (the plan has a profile after changes 2 and 4), so what moved between the two is the work of changes 3 and 4 together.
- **What counts as payment**: `scripts/classify_payment.py` puts this source's functions (`payable`, `pay_symbols`, `take`, `sources`) beside `pay`, and otherwise calls `classify_ids2.py` unchanged. It also prints the share of samples anywhere inside payment, whatever their cause: `ids` had most of its payment under allocation and copies.

Both builds with symbols gave stage 1's answers byte for byte on the benchmark's three requests. Every run holds samples: 16 a deck in `sample/`, 6 in `sample_lto/`.

- `sample/`: built with `--symbols` and no `--lto` (binary `f1689273`). Median CPU a run 0.92, 0.80 and 1.20 s (anvil-chorus, zada-hedron-grinder, broodfire-hatchery).
- `sample_lto/`: built with `--symbols --lto thin` (binary `490b7e11`), the flags of the binary timed. No source lines, so table reads, inlined copies and the shuffle fall under "rest".
- `table_run1.txt`: the ledger's rows, every cause in one of them, added within each run before the median (`scripts/table.py`).
- `shares.txt`: the shares of both, by cause and by phase, and the samples of `ids` put through the same script.

Medians over the runs of `sample/` of the share of a run's samples; those of `ids` in brackets. `payment` takes about 0.58 (anvil-chorus, broodfire-hatchery) and 0.55 (zada-hedron-grinder) of the CPU time of `ids`, from the paired ratios of changes 3 and 4 multiplied, so a share 1.7 to 1.8 times as large is about the same time.

| Cause | anvil-chorus | zada-hedron-grinder | broodfire-hatchery |
|---|---|---|---|
| Lookup: the three below | 20.6% (9.6%) | 15.4% (5.9%) | 13.4% (5.2%) |
| of it, a name looked up | 0.0% (0.0%) | 2.4% (1.3%) | 0.0% (0.0%) |
| of it, a list of cards searched | 8.0% (4.7%) | 2.9% (1.5%) | 5.3% (2.6%) |
| of it, a table read | 12.3% (5.1%) | 9.8% (2.7%) | 8.4% (2.6%) |
| Allocate, free, drop | 0.8% (30.4%) | 0.9% (34.8%) | 0.5% (24.7%) |
| Copies | 14.3% (15.0%) | 16.4% (15.5%) | 11.0% (12.4%) |
| Payment | 9.4% (14.8%) | 13.0% (14.4%) | 21.1% (25.7%) |
| Record keeping | 8.1% (4.6%) | 8.1% (4.7%) | 12.7% (7.9%) |
| u64-keyed sets (tapped, records) | 2.6% (1.4%) | 3.3% (1.6%) | 2.4% (1.2%) |
| Sorts (mulligan, creatures) | 0.0% (0.1%) | 0.2% (0.2%) | 0.0% (0.1%) |
| Shuffle | 9.5% (5.5%) | 12.7% (5.8%) | 7.9% (4.1%) |
| JSON written | 3.4% (2.4%) | 3.7% (2.0%) | 7.1% (4.4%) |
| JSON read, start, stdout, exit | 2.1% (0.6%) | 2.7% (0.7%) | 2.3% (0.9%) |
| Ids and tables made, once a chunk | 0.0% (0.0%) | 0.2% (0.0%) | 0.1% (0.0%) |
| Game logic and other inlined code | 29.0% (15.0%) | 25.0% (13.4%) | 20.5% (12.4%) |
| Anywhere inside payment, its copies and allocations too | 9.9% (27.9%) | 14.0% (28.0%) | 22.0% (37.4%) |

- The rows are medians of their own, so a column need not make 100%: without "of it" and "anywhere inside payment", 99.8, 101.6 and 99.0% for `payment`.
- By phase, `castable` fell to 10.8, 12.8 and 19.4%, from 37.1, 36.6 and 40.4%.
- With `--lto thin`: record keeping 12.5, 14.8 and 17.7%, payment 8.3, 10.7 and 19.2%, copies 9.7, 11.1 and 9.0%, allocation 0.2% each.
