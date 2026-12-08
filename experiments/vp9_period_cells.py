"""Reviewer-requested breakdown (7B review A): VP-9 month/session/regime cells separately for DISC, CONF, ROB.
Same residuals and test as vp9_e003_adversarial.py (imported logic re-used by exec of its definitions, no rule change).
Writes experiments/results_vp9/VP9_PERIOD_CELLS.csv. Frozen spec pooled the cells; this table is ADDITIONAL evidence."""
import os, sys, math
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "experiments/vp9_e003_adversarial.py").read_text()
head = src.split("base = {p: residuals(p, fr) for p in PERIODS}")[0]      # definitions only (data, deciles, residuals, test)
exec(compile(head, "vp9_defs", "exec"))
base = {p: residuals(p, fr) for p in PERIODS}
rows = []
for item, var, cells in (("month", month, range(1, 13)), ("session", session, ["asia", "london", "ny", "other"]), ("regime", regime, [0, 1, 2])):
    for p in PERIODS:
        for cval in cells:
            r = test(base, keep=lambda pos, var=var, cval=cval: var[pos] == cval, periods=(p,))
            lo, hi = (r["effect"] - 1.96 * r["se"], r["effect"] + 1.96 * r["se"]) if r["available"] else (np.nan, np.nan)
            rows.append(dict(item=item, period=p, cell=str(cval), n_top=r["n_top"], n_bottom=r["n_bottom"], effect=r["effect"],
                             ci_lo=lo, ci_hi=hi, t=r["t"], p_raw_two_sided=math.erfc(abs(r["t"]) / math.sqrt(2)) if r["available"] else np.nan,
                             available=r["available"], positive=bool(r["available"] and r["effect"] > 0),
                             positive_and_t_ge_2=bool(r["available"] and r["effect"] > 0 and r["t"] >= 2)))
T = pd.DataFrame(rows); T.to_csv(OUT / "VP9_PERIOD_CELLS.csv", index=False)
need = {"month": 10, "session": 4, "regime": 3}
S = T.groupby(["item", "period"]).agg(cells=("cell", "size"), available=("available", "all"), positive=("positive", "sum"),
                                     positive_t2=("positive_and_t_ge_2", "sum"), min_n_top=("n_top", "min"), min_n_bottom=("n_bottom", "min"),
                                     min_effect=("effect", "min"), min_t=("t", "min")).reset_index()
S["need"] = S["item"].map(need); S["sign_rule_met"] = S["available"] & (S["positive"] >= S["need"])
S.to_csv(OUT / "VP9_PERIOD_CELLS_SUMMARY.csv", index=False)
pd.set_option("display.width", 250)
print(S.round(4).to_string(index=False))
print(T[~T.positive_and_t_ge_2].round(4).to_string(index=False))
