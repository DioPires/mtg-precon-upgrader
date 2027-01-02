# compared_refusals.sh: what compared.py says to runs that are not to be pooled, made of two runs of figures-1 in a new
# temporary folder: two files of one name in two folders, one run named twice (by two paths too), and one whose
# exporters are others. Shown: the first lines, and the exit code. From the repository root, with zsh. Ends with exit
# code 1 when one is not refused, or the two of one name are not both read.
set -eu
here=experiments/blood-engine/bench/results
compared=$here/goldfish_step5_scripts/compared.py
runs=(${PWD}/$here/goldfish_compare_step5_figures-1_anvil-chorus_run{1,2}.json)
folder=$(mktemp -d)
trap 'rm -r -- "$folder"' EXIT
mkdir "$folder/one" "$folder/two"
cp "$runs[1]" "$folder/one/run.json"
cp "$runs[2]" "$folder/two/run.json"
ln -s "$runs[1]" "$folder/again.json"
uv run python -B -c 'import json, sys
report = json.load(open(sys.argv[1]))
report["admitted"]["patched"]["exporter_sha1"] = "0" * 40
json.dump(report, open(sys.argv[2], "x"))' "$runs[2]" "$folder/other.json"

refused() {
    print -r -- "$1"
    local code=0
    uv run python -B $compared --pool "${@:3}" > "$folder/out" 2>&1 || code=$?
    tail -n 1 "$folder/out"
    print "exit code $code"
    [[ $code == 1 ]] && grep -qF -- "$2" "$folder/out"
}
print "two files of one name in two folders"
uv run python -B $compared --pool "$folder/one/run.json" "$folder/two/run.json" > "$folder/out"
grep -m 1 "20 rounds" "$folder/out"
refused "one run twice" "named twice" "$runs[1]" "$runs[1]"
refused "one run by two paths" "named twice" "$runs[1]" "$folder/again.json"
refused "other exporters" "other" "$runs[1]" "$folder/other.json"
