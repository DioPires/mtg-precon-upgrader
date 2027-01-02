"""Picklable wrapper: runs a pool chunk and returns its result with its own CPU and wall."""
import time
class TimedFn:
    def __init__(self, fn): self.fn = fn
    def __call__(self, a):
        w, c = time.perf_counter(), time.process_time()
        r = self.fn(a)
        return r, time.process_time() - c, time.perf_counter() - w
