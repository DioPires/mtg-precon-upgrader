# given_back.sh DECK [kept]: allocs.sh on the source of kept_attackers.patch (beside this file; the change was not
# kept) without the line that gives the list back to the game, an edit that no test of the records sees (mutate.py);
# with "kept", on the patch's source as it is. From the repository root. The source is in a new temporary folder,
# which it makes and takes away, beside links to all else that allocs.sh reads. It stops where the patch does not
# build the binary that was measured.
set -eo pipefail
set -o noclobber
root=$PWD
copy=$(mktemp -d)
trap 'rm -rf "$copy"' EXIT
engine=experiments/blood-engine
export BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0
mkdir -p "$copy/$engine"
for name in scripts data; do ln -s "$root/$name" "$copy/$name"; done
for name in adapter bench tests; do ln -s "$root/$engine/$name" "$copy/$engine/$name"; done
cp -R "$engine/goldfish" "$copy/$engine/goldfish"
cd "$copy"
git apply "$engine/bench/results/goldfish_step5_scripts/kept_attackers.patch"
mkdir -p "$engine/goldfish/build/kept-attackers"
(cd "$engine/goldfish" && ~/.blood/bin/blood build --lto thin -o build/kept-attackers/goldfish > /dev/null)
[[ $(shasum < "$engine/goldfish/build/kept-attackers/goldfish") == be422756e12be08af3934a6ce49a31c101be1baa* ]] ||
  { echo "the patch's binary is not the one that was measured"; exit 1; }
[[ $2 == kept ]] || python3 - "$engine/goldfish/combat.blood" <<'P'
import sys
text, line = open(sys.argv[1]).read(), "    game.attackers = move attackers\n"
if text.count(line) != 1:
    sys.exit(f"{text.count(line)} times: {line}")
open(sys.argv[1], "w").write(text.replace(line, ""))
P
zsh "$engine/bench/results/goldfish_step2_scripts/allocs.sh" "$1" kept-attackers
