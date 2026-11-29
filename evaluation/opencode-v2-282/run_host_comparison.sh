#!/usr/bin/env bash
# Compare one candidate on two OpenCode releases (used for the 2.4.2 check of 559c01f).
# Model calls use the OpenCode login already stored on this machine; only the fake fixture
# and the EGM bundle are sent.
#
#   ./run_host_comparison.sh <new-output-dir> <checkout-pinned-to-A> <opencode-A> <checkout-pinned-to-B> <opencode-B>
#
# Each checkout must be clean and record the release it is run with (V2_HOST_VERSION in
# adapters/opencode/install.py), because the candidate's scripted probe refuses another one.
set -euo pipefail
OUT=$(realpath -m "${1:?output directory}"); HERE=$(cd "$(dirname "$0")" && pwd)/harness
mkdir -p "$OUT"
jobs_file=$OUT/jobs.txt; : > "$jobs_file"
for side in A B; do
  if [ $side = A ]; then SOURCE=$(realpath "$2"); OPENCODE=$3; else SOURCE=$(realpath "$4"); OPENCODE=$5; fi
  version=$("$OPENCODE" --version | sed 's/.*v//')
  python3 -I "$SOURCE/adapters/opencode/install.py" "$OUT/install-$version" --interface v2 > /dev/null
  python3 "$HERE/verify_install.py" --install "$OUT/install-$version" --source "$SOURCE" > "$OUT/install-check-$version.json"
  python3 "$SOURCE/tests/integration/opencode_v2_native_probe.py" --source "$SOURCE" --opencode "$OPENCODE" \
    --output "$OUT/scripted-probe-$version" > "$OUT/scripted-probe-$version.log" 2>&1 || echo "scripted probe failed on $version"
  for model in deepseek-v4.1-flash:openai qwen3.8-flash:anthropic; do
    name=${model%%:*}; upstream=https://opencode.ai/inference/go/${model##*:}/v1
    for run in "brainstorm-1 brainstorm --timeout 1800" "linked-agents review_stage5 --link-agents-md --timeout 1200" \
               "symlink parent_symlink_probe --timeout 300"; do
      echo "$OUT/opencode-$version/$name $OUT/install-$version $OPENCODE opencode-go/$name $upstream $run" >> "$jobs_file"
    done
  done
done
drive() { # drive <model dir> <install> <opencode> <model> <upstream> <run name> <workflow> [driver options...]
  local dir=$1 install=$2 opencode=$3 model=$4 upstream=$5 name=$6 workflow=$7; shift 7
  mkdir -p "$dir"
  python3 "$HERE/driver.py" "$workflow" --output "$dir/$name" --install "$install" --opencode "$opencode" \
    --model "$model" --upstream "$upstream" "$@" > "$dir/$name.log" 2>&1 || echo "run $dir/$name did not complete"
}
export -f drive; export HERE
xargs -P 4 -L 1 bash -c 'drive "$@"' _ < "$jobs_file"   # four live runs at a time
runs=$(ls -d "$OUT"/opencode-*/*/*/)
python3 "$HERE/analyze.py" $runs > /dev/null
python3 "$HERE/host_facts.py" $runs --markdown "$OUT/facts.md" --json "$OUT/facts.json"
