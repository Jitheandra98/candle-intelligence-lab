#!/bin/zsh
# Re-run every affected experiment on a given processed-data root into a given results dir (never the v0.1 dirs).
# Usage: scripts/rerun_v02.sh <data_root> <results_dir> [full|sensitivity]
set -u
ROOT="${0:A:h:h}"
PY=~/anaconda3/bin/python
export CI_DATA_ROOT="$1"
export CI_RESULTS_DIR="$2"
MODE="${3:-full}"
mkdir -p "$CI_RESULTS_DIR"
cd "$ROOT"
run() { echo "=== $*  ($(date +%H:%M:%S))"; $PY -W ignore "$@" > "$CI_RESULTS_DIR/$(basename $1 .py)_${2:-default}_stdout.txt" 2>&1; echo "exit $?"; }
run experiments/e000b_levels.py spot_xau_5m
run experiments/m3_e001_e009_e002.py spot_xau_5m
run experiments/m4_experiments.py spot_xau_5m
if [[ "$MODE" == "full" ]]; then
  run experiments/e000_levels.py spot_xau_5m
  run experiments/e008_sequences.py spot_xau_5m
  run experiments/m5_adversarial.py all
  run experiments/p2_reproduce.py spot_xau_5m
  run experiments/p2_costs.py all
  run experiments/p2_volume.py gc_5m
  $PY -W ignore experiments/p2_volume_v5_check.py > "$CI_RESULTS_DIR/p2_volume_v5_check.txt" 2>&1; echo "v5 exit $?"
  $PY -W ignore experiments/p2_volume_v6_check.py > "$CI_RESULTS_DIR/p2_volume_v6_check.txt" 2>&1; echo "v6 exit $?"
fi
echo "done $(date +%H:%M:%S)"
