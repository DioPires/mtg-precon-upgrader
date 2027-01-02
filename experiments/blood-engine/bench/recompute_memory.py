#!/usr/bin/env python3
"""Make the memory figures of a run of ``compare_layouts.py --memory`` again, off
what it kept: every reading of the sampler (OUT_sweeps_DECK.json.xz) and each
process's start, end and peaks (``by_process`` in OUT.json).

    uv run python experiments/blood-engine/bench/recompute_memory.py OUT.json

Prints them in MiB, and stops with what differs where a sample's figure or a
verdict in OUT.json is another. It uses the same functions as the run
(``compare_layouts.at_least``, ``at_most``, ``memory_verdict``), so "at least" and
"less" hold under the same condition (``held_memory.CONDITION``)."""

import json
import lzma
import sys
from pathlib import Path

import compare_layouts
import compare_stages
import held_memory

MIB = 2 ** 20


def recomputed(deck: dict, sweeps: list[list]) -> list[dict]:
    """The deck's samples, their figures of memory made again; stops at one that
    OUT.json tells otherwise."""
    if len(sweeps) != len(deck["samples"]):
        sys.exit(f"{deck['deck']}: {len(deck['samples'])} samples and the sweeps of {len(sweeps)}")
    again = [{**compare_layouts.at_most(sample["by_process"]), **compare_layouts.at_least(sample["by_process"], seen)}
             for sample, seen in zip(deck["samples"], sweeps)]
    for number, (sample, made) in enumerate(zip(deck["samples"], again)):
        if other := [key for key, value in made.items() if sample[key] != value]:
            sys.exit(f"{deck['deck']}, sample {number}: {', '.join(other)} differ")
    return [{**sample, **made} for sample, made in zip(deck["samples"], again)]


def pairs_of(samples: list[dict]) -> dict:
    """The timed pairs by kind, ``before``'s sample first."""
    pairs = {}
    for sample in samples:
        if not sample["warm_up"]:
            pairs.setdefault((sample["kind"], sample["pair"]), {})[sample["side"]] = sample
    return {kind: [(pair["before"], pair[other]) for (which, _), pair in sorted(pairs.items()) if which == kind]
            for kind, other in compare_stages.KINDS.items()}


def show(deck: dict, sweeps: list[list]) -> None:
    samples = recomputed(deck, sweeps)
    measures = sum(compare_layouts.MEMORY.values(), ())
    figures = compare_stages.figures_of(pairs_of(samples), measures, ())
    verdicts = compare_layouts.memory_verdict(figures)
    if (figures, verdicts) != ({key: deck["figures"][key] for key in measures}, deck["memory_verdict"]):
        sys.exit(f"{deck['deck']}: the figures or the verdicts differ")
    alive, ended = (sum(sample["readings"][place] for sample in samples) for place in (0, 1))
    unsaid = sum(None in sample["sampled"].values() for sample in samples)
    print(f"\n{deck['deck']}: {len(samples)} samples, {alive} readings of living processes and {ended} of ended ones, "
          f"left out; the furthest fall of a living one, bytes: "
          + ", ".join(f"{measure} {max(sample['falls'][measure] for sample in samples)}" for measure in verdicts)
          + f"; samples whose sweeps do not say: {unsaid}")
    for measure, (least, most) in compare_layouts.MEMORY.items():
        low, high = figures[least], figures[most]
        print(f"  {measure}: one process {high['now']['median'] / MIB:.1f} MiB; the others at least "
              f"{low['before']['median'] / MIB:.1f}, at most {high['before']['median'] / MIB:.1f}; {verdicts[measure]}")
        for name, figure in (("at least", low), ("at most", high)):
            print(f"    against {name}: " + "; ".join(
                f"{kind} {figure[kind]['median']:.4f} ({figure[kind]['low']:.4f} to {figure[kind]['high']:.4f})"
                for kind in compare_stages.KINDS))


def main() -> None:
    path = Path(sys.argv[1])
    print(f"\"at least\" is a lower bound, and \"less\" holds, {held_memory.CONDITION}")
    for deck in json.loads(path.read_text())["decks"]:
        show(deck, json.loads(lzma.decompress(compare_layouts.sweeps_file(path, deck["deck"]).read_bytes())))


if __name__ == "__main__":
    main()
