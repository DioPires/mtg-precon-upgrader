"""An estimate of the memory that processes that run side by side hold at once. It
is a lower bound of it only if no living process stands more than ``FALL`` below
a size it had before, which cannot be shown for the time between two readings.
Two measures, each on its own:

- resident size: the pages that a process has in memory. A page that several
  processes share, of the binary or of the system's libraries, counts in each;
- footprint, macOS's: the pages that are a process's own, compressed ones too.
  Shared pages count in none.

``sampled`` starts this file as a process of its own, which reads both of its
parent's children that run one binary, over and over until it is told to stop,
through macOS's libproc (the system's own; nothing is installed). A child that
has been forked and does not run the binary yet is none of them. One that has
ended is, until its parent has asked for its end: the system goes on telling the
resident size it had. So each reading says whether its process had ended.

A sweep reads one process after another, not all at one moment. ``at_once`` tells
what they held between two sweeps: each process that the later one still finds
alive counts with what the earlier one read, less ``FALL``. Under the condition
above that is no more than it held there. Without it, it can be more: of two
processes that hold 10 and 1 MiB in turn, 11 together, both can be read at 10,
twice.

What speaks for the condition is observed, not proved: ``records``, read every
microsecond or so in runs of its own, never fell further between its start and
its end (results.md, Change 6), and ``largest_fall`` holds each run's own readings
against ``FALL``. Where they break it, or no two sweeps say anything, the figure
is None. They do as a process ends: the system takes its memory back, and for up
to a few milliseconds does not say yet that it has ended.

A sweep that did not come moves the figure either way: it misses the highest
moment, or it misses such a fall, and then a figure stands where None would.

macOS only.
"""

import ctypes
import json
import os
import select
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

# <sys/resource.h>: struct rusage_info_v4 is 16 bytes, then 35 uint64_t; four of them by their place among 8-byte words.
RUSAGE_INFO_V4, WORDS, RESIDENT, FOOTPRINT, ENDED, HIGHEST_FOOTPRINT = 4, 2 + 35, 2 + 6, 2 + 7, 2 + 9, 2 + 28
FALL = 48 * 1024            # bytes: the furthest that a process was seen below a size it had before, once
CONDITION = f"only if no living process fell by more than {FALL} bytes between two readings, which is not shown"
LAUNCHED = 1024 * 1024      # it had held so much. While it is started it falls by more; it counts from there on.


def living(sweeps: list[list], place: int) -> list[dict[int, int]]:
    """Each sweep's processes that had not ended, with what stands at ``place``
    in their readings: 0 for the resident size, 1 for the footprint."""
    return [{pid: sizes[place] for pid, *sizes, ended in processes if not ended} for *_, processes in sweeps]


def largest_fall(sweeps: list[list], place: int) -> int:
    """The furthest that a living process was read below an earlier reading of
    ``LAUNCHED`` or more."""
    highest, fall = {}, 0
    for sweep in living(sweeps, place):
        for pid, held in sweep.items():
            highest[pid] = max(held, highest.get(pid, 0))
            if highest[pid] >= LAUNCHED:
                fall = max(fall, highest[pid] - held)
    return fall


def at_once(sweeps: list[list], place: int) -> int | None:
    """The most that the processes held together between two sweeps, in bytes, at
    least, under ``CONDITION``; None where the sweeps do not say."""
    if largest_fall(sweeps, place) > FALL:
        return None
    readings = living(sweeps, place)
    return max((sum(held - FALL for pid, held in before.items() if held >= LAUNCHED and pid in after)
                for before, after in zip(readings, readings[1:])), default=0) or None


@contextmanager
def sampled(binary) -> Iterator[list[list]]:
    """The sweeps made meanwhile over this process's children that run ``binary``,
    there once the block is left: when each began and ended, in microseconds from
    the sampler's start, and the processes it found, [pid, resident size,
    footprint, 1 if it had ended or else 0]. A sweep that found none is left out."""
    sweeps = []
    sampler = subprocess.Popen([sys.executable, __file__, os.path.realpath(binary)], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE)
    with sampler:
        sampler.stdout.readline()       # it is at work
        yield sweeps
        sampler.stdin.close()
        sweeps += json.loads(sampler.stdout.read())


def usage(system, pid: int, words) -> bool:
    """Whether the system told what the process holds, and has written it to ``words``."""
    return system.proc_pid_rusage(pid, RUSAGE_INFO_V4, words) == 0


def highest_footprint(pid: int) -> int:
    """The highest footprint that a child of this process ever had, once it has
    ended and before this process has asked for its end: the system's own count."""
    words = (ctypes.c_uint64 * WORDS)()
    os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
    if not usage(ctypes.CDLL(None), pid, words):
        raise OSError(f"the system does not tell what process {pid} held")
    return words[HIGHEST_FOOTPRINT]


def main() -> None:
    system, parent, wanted = ctypes.CDLL(None), os.getppid(), sys.argv[1].encode()
    children, words = (ctypes.c_int * 4096)(), (ctypes.c_uint64 * WORDS)()
    path = ctypes.create_string_buffer(4096)
    told = select.poll()
    told.register(sys.stdin, select.POLLIN | select.POLLHUP)
    running, sweeps = set(), []
    print("sampling", flush=True)
    start = time.perf_counter_ns()
    while not told.poll(0):
        began, processes = (time.perf_counter_ns() - start) // 1000, []
        for pid in children[:system.proc_listchildpids(parent, children, ctypes.sizeof(children))]:
            if pid not in running and system.proc_pidpath(pid, path, len(path)) > 0 and path.value == wanted:
                running.add(pid)
            if pid in running and usage(system, pid, words):
                processes.append([pid, words[RESIDENT], words[FOOTPRINT], int(words[ENDED] > 0)])
        if processes:
            sweeps.append([began, (time.perf_counter_ns() - start) // 1000, processes])
    print(json.dumps(sweeps))


if __name__ == "__main__":
    main()
