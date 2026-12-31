# builds.sh LABEL OUT: the listed binary of LABEL, whose source goldfish/ is to be, built three times: from the
# source's own folder, from a copy of it in another, and with an empty cache; then blood check and blood lint. From the
# repository root. OUT is a new file, and one that is there is refused. What it builds is in a new temporary folder,
# which it makes and takes away.
set -eo pipefail
set -o noclobber
[[ $# -eq 2 ]] || { sed -n 1,4p "$0" >&2; exit 2; }
[[ -e "$2" ]] && { echo "$2 is there" >&2; exit 1; }
from=experiments/blood-engine/goldfish; listed=$from/build/$1/goldfish
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
export BLOOD_CACHE_DIR=$HOME/.blood/cache BLOOD_TOOLCHAIN_AUTO=0
built() {
  mkdir "$work/$2"
  (cd "$1" && ~/.blood/bin/blood build --lto thin -o "$work/$2/goldfish" > /dev/null)
  echo "$(shasum < "$work/$2/goldfish" | cut -c1-40)  $3"
}
{
  echo "Command, zsh, from the repository root: zsh $0 $1 $2"
  echo "Settings: --lto thin, one build a case"
  date -u; uptime
  mkdir "$work/source"
  cp $from/*.blood $from/blood-lint.json "$work/source/"
  built $from own "from the source's own folder, the usual cache"
  built "$work/source" copy "from a copy of the source in another folder, the usual cache"
  BLOOD_CACHE_DIR=$work/cache built "$work/source" empty "the same, with an empty cache"
  echo "$(shasum < $listed | cut -c1-40)  build/$1/goldfish, the listed one"
  echo "blood check and blood lint, in the source's folder:"
  (cd $from && ~/.blood/bin/blood check && ~/.blood/bin/blood lint) 2>&1
  echo "Exit code: 0"
  date -u; uptime
} > "$2"
