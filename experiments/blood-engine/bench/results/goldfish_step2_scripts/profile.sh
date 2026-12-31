# profile.sh OUT DECK [FUNCTION=TITLE ...] (OUT the absolute path of a folder that is not there yet: it is made; the
# others are for shares.py): 8 profiles of each of two builds of the listed source with --symbols: plain, without
# --lto thin, which keeps the functions apart; lto, as the listed binary. From the repository root. ANSWER=figures
# in the environment asks for those, not for records.
set -eo pipefail
set -o noclobber
work=$(mktemp -d)              # its own, and taken away at the end
trap 'rm -rf "$work"' EXIT
scripts=$(cd "$(dirname "$0")" && pwd)
export BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0
mkdir "$1"
uv run python "$scripts/request.py" "$work/request.json" 100000 "$2" ${ANSWER:+"$ANSWER"}
for build in plain lto; do
  flags=(); [ $build = lto ] && flags=(--lto thin)
  (cd experiments/blood-engine/goldfish &&
    ~/.blood/bin/blood build "${flags[@]}" --symbols -o "$work/$build" > "$work/$build.txt")
  echo "== $build"
  python3 -B "$scripts/prof.py" "$work/$build" "$work/request.json" "$1/$build" 8 "$2"
  python3 -B "$scripts/shares.py" "$1/$build" "$scripts/../stage1_profile_2026-12-29/scripts" "${@:3}"
done
