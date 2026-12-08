#!/bin/zsh
# M7A: v0.3.3 official-record rebuild on the frozen v0.2 data. Primary (pre-registered controls) into results_v033/,
# ctrl10 sensitivity into results_v033/ctrl10/. Never writes into results_v02* or results (v0.1).
set -u
ROOT="${0:A:h:h}"; cd "$ROOT"
PY=~/anaconda3/bin/python
export CI_DATA_ROOT="$ROOT/data/processed_v02"
unset CI_CONTROL_EXCLUDE_AFTER
P="$ROOT/experiments/results_v033"; S="$P/ctrl10"
mkdir -p "$P" "$S"
run() { local out=$1; shift; echo "=== $out $*  ($(date +%H:%M:%S))"; CI_RESULTS_DIR="$out" $PY -W ignore "$@" > "$out/$(basename $1 .py)_${2:-default}_stdout.txt" 2>&1; echo "exit $?"; }
echo "PRIMARY (exclude 3)"
run $P experiments/e000_levels.py spot_xau_5m
run $P experiments/e000b_levels.py spot_xau_5m
run $P experiments/m3_e001_e009_e002.py spot_xau_5m
run $P experiments/m4_experiments.py spot_xau_5m
run $P experiments/e008_sequences.py spot_xau_5m
run $P experiments/m5_adversarial.py all
run $P experiments/p2_reproduce.py spot_xau_5m
run $P experiments/p2_costs.py all
run $P experiments/p2_volume.py gc_5m
CI_RESULTS_DIR=$P $PY -W ignore experiments/p2_volume_v5_check.py > "$P/p2_volume_v5_check.txt" 2>&1; echo "v5 exit $?"
CI_RESULTS_DIR=$P $PY -W ignore experiments/p2_volume_v6_check.py > "$P/p2_volume_v6_check.txt" 2>&1; echo "v6 exit $?"
run $P scripts/control_dependence.py
echo "CTRL10 SENSITIVITY (exclude 10)"
export CI_CONTROL_EXCLUDE_AFTER=10
run $S experiments/m3_e001_e009_e002.py spot_xau_5m
cp "$P/e000b_placebo_attempts_spot_xau_5m.parquet" "$S/"   # m4 reads the control-free seed-0 E000b placebo from its OUT dir
run $S experiments/m4_experiments.py spot_xau_5m
run $S experiments/p2_volume.py gc_5m
run $S scripts/control_dependence.py
echo "done $(date +%H:%M:%S)"
