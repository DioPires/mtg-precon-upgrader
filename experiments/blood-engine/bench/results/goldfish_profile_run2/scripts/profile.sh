# profile.sh EMPTY_FOLDER OUT (absolute paths): 8 profiles of each of two builds of the listed source with --symbols:
# plain, without --lto thin, which keeps the functions apart; lto, as the listed binary. From the repository root.
set -eo pipefail
scripts=$(cd "$(dirname "$0")" && pwd)
export BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0
uv run python "$scripts/request.py" "$1/request.json" 100000
for build in plain lto; do
  flags=(); [ $build = lto ] && flags=(--lto thin)
  (cd experiments/blood-engine/goldfish && ~/.blood/bin/blood build "${flags[@]}" --symbols -o "$1/$build" > "$1/$build.txt")
  echo "== $build"
  python3 "$scripts/prof.py" "$1/$build" "$1/request.json" "$2/$build" 8
  python3 "$scripts/shares.py" "$2/$build" "$scripts/../../stage1_profile_2026-12-29/scripts"
done
