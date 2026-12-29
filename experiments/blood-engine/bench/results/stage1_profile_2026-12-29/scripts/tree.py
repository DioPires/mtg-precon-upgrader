import re, sys, collections, pathlib
LINE = re.compile(r"^(?P<pre>[\s+!:|]*)(?P<n>\d+) (?P<fn>.+?)  \(in (?P<lib>[^)]+)\)(?P<rest>.*)$")
def short(fn):
    fn = re.sub(r"\$[0-9a-f]{32}$", "", fn).removeprefix("blood$").removeprefix("mana_engine_mana.")
    return re.sub(r"_[0-9a-f]{12,}$", "", fn)
def load(path):
    """[(self samples, [frames root..leaf])], a frame = (short name, raw name, file:line)"""
    text = pathlib.Path(path).read_text().split("Call graph:\n")[1].split("\n\n")[0]
    stack, out = [], []
    for line in text.splitlines():
        m = LINE.match(line)
        if not m: continue
        depth = m.start("n")
        while stack and stack[-1][0] >= depth: out.append(stack.pop())
        loc = re.search(r"(\S+\.blood:\d+)", m["rest"])
        frame = (short(m["fn"]), m["fn"], loc[1] if loc else "")
        if stack: stack[-1][1] -= int(m["n"])
        stack.append([depth, int(m["n"]), ([*stack[-1][2]] if stack else []) + [frame]])
    out += stack
    return [(n, frames) for _, n, frames in out if n]
