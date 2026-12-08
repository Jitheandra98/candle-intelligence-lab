# Milestone 5 control-exclusion sensitivity rule (written 2026-12-02 BEFORE running)

Primary analysis (unchanged): a bar is NOT eligible as a control if it is an event bar of the same family or one of
the 3 bars after such an event (`exclude = 3`).

Sensitivity rule (causal, labelled "ctrl10"): a bar t is NOT eligible as a control if there is an event bar e of the
same family with e <= t <= e + 10, i.e. at time t the bar is ALREADY inside an active 10-bar event outcome window.
- Only events that started at or before t are used (an event's existence is known at its bar's close).
- No control is excluded because an event begins later (pre-event bars stay eligible - the A2 look-ahead fix).
- Event resolutions are never used.
Implementation: the same `matched_controls` code with `exclude = 10`, selected only by the environment variable
CI_CONTROL_EXCLUDE_AFTER=10. Without the variable, behaviour is byte-identical to v0.3.1 (exclude = 3).
Outputs go to experiments/results_v02_ctrl10; nothing in results_v02 is touched.
