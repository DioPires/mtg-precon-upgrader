# allocs.sh DECK [LABEL]: the allocations of each game and their sites, by the source as it stands, which is LABEL's
# (broodfire-2 without one). From the repository root. What it builds is in a new temporary folder, which it makes and
# takes away; its path and the home folder's are masked before a line is cut. ANSWER=figures in the environment asks
# for those, not for records: the games' allocations are counted before either answer is made; the whole run's hold the
# request read, the games and the answer made; the sites are of the whole run too.
set -eo pipefail
set -o noclobber
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0
mkdir -p "$work/counted" "$work/file" "$work/bin"
uv run python "$(dirname "$0")/request.py" "$work/request.json" 10000 "$1" ${ANSWER:+"$ANSWER"}
cp experiments/blood-engine/goldfish/*.blood "$work/counted/"
cp experiments/blood-engine/goldfish/*.blood "$work/file/"
python3 - "$work/counted/main.blood" "$work/file/main.blood" "$work/file/package.blood" <<'P'
import sys
def edit(path, *pairs):
    text = open(path).read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"{text.count(old)} times: {old}")
        text = text.replace(old, new)
    open(path, "w").write(text)
edit(sys.argv[1], ("    for _ in 0..deals.games() {\n        game.play(tables, deals, mut dealer, mut records)?\n",
    "    let (first, later, some, bytes): (u64, u64, u64, u64) = (0, 0, 0, 0)\n    for number in 0..deals.games() {\n"
    "        let (before, held) = (std.perf.heap_allocs(), std.perf.heap_bytes())\n"
    "        game.play(tables, deals, mut dealer, mut records)?\n"
    "        let made = std.perf.heap_allocs() - before\n"
    "        if number == 0 { first = made } else {\n            later += made\n"
    "            bytes += std.perf.heap_bytes() - held\n            some += if made > 0 { 1 } else { 0 }\n        }\n"),
    ("    }\n    records\n", "    }\n    std.sys.Stdio.eprintln(\"first game $first later games $later bytes $bytes "
     "games with one or more $some of ${deals.games() - 1}\")\n    records\n"),
    ("-> Records fails { Refusal } {", "-> Records needs { std.sys.Stdio } fails { Refusal } {"),
    ("        std.sys.Stdio.write_out(out.finish())?\n", "        std.sys.Stdio.write_out(out.finish())?\n"
     "        std.sys.Stdio.eprintln(\"whole run ${std.perf.heap_allocs()} allocations, "
     "${std.perf.heap_bytes()} bytes\")\n"))
edit(sys.argv[2], ("needs { std.sys.Stdio } {", "needs { std.sys.Stdio, std.sys.Fs, std.sys.Env } {"),
    ("std.sys.Stdio.read_all_bytes(std.u64.MAX)?", "std.sys.Fs.read(std.os.args()[0])?"))
edit(sys.argv[3], ("[.Stdio]", "[.Stdio, .Fs, .Env]"))
P
(cd "$work/counted" && ~/.blood/bin/blood build --lto thin -o "$work/bin/counted")
listed="experiments/blood-engine/goldfish/build/${2:-broodfire-2}/goldfish"
"$listed" < "$work/request.json" 2> /dev/null > "$work/expected.json"
echo "== allocations by game, 16 chunks of 625 games; the instrumented binary, --lto thin"
"$work/bin/counted" < "$work/request.json" 2> "$work/counts.txt" > "$work/answer.json"
cmp "$work/answer.json" "$work/expected.json"
echo "its answer is the listed binary's, byte for byte"
grep -e first -e whole "$work/counts.txt"
echo "== sites: blood profile --alloc, without --lto thin, the request read from a file"
cd "$work/file"
~/.blood/bin/blood profile goldfish.main --alloc --limit 60 --runs 2 --no-checksum -- "$work/request.json" 2>&1 |
  sed -n -e "s#/private$work#WORK#g; s#$work#WORK#g; s#$HOME#~#g" -e '/^ALLOC:/,$p' | cut -c1-200
