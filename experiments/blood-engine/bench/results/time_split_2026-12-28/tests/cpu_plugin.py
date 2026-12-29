"""pytest plugin: per-test wall, own CPU, reaped-children CPU, to $CPU_LOG (JSON lines)."""
import json, os, resource, time, pytest
def snap():
    s, c = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.perf_counter(), s.ru_utime + s.ru_stime, c.ru_utime + c.ru_stime
LOG = open(os.environ["CPU_LOG"], "a")
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_protocol(item, nextitem):
    a = snap(); yield; b = snap()
    LOG.write(json.dumps([item.nodeid, *(round(y - x, 4) for x, y in zip(a, b))]) + "\n"); LOG.flush()
