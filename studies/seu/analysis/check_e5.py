#!/usr/bin/env python3
"""Judge the E5 hypotheses S1-S3 and the H0 check (hypotheses.md, committed before the run).

    check_e5.py [campaign.csv]      default: studies/seu/results/raw/e5.csv

Compares H4 with H0 on W2 (chip cell) and with E2's stored W1/W4 results. Limits are exactly
those in the "Judged by" column. Writes studies/seu/results/e5_hypotheses.json.
"""
import json
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_e2e3 import RAW, RES, cell, fault_sites, overlap  # noqa: E402

W, RUNS = "w2_qsort", 9604
E1_H0_RATE = 0.152              # calculated from E1's W2 rates before the run


def judge(df, e2, sites):
    n = df.groupby("variant").size().to_dict()
    if n != {"h0": RUNS, "h4": RUNS} or df.run_id.duplicated().any() \
            or set(df.workload) != {W} or set(df.unit) != {"chip"} \
            or (df.outcome == "not_injected").any():
        sys.exit(f"E5 data incomplete or unexpected: {n}")
    out = {"cells": {}, "fault_sites": {v: sites[v] for v in ("h0", "h4")}}
    for v, g in df.groupby("variant"):
        c = cell(g)
        c["weight"] = c["failure_rate"] * sites[v]
        c["weight_ci95"] = [x * sites[v] for x in c["ci95"]]
        out["cells"][v] = c
    a, b = out["cells"]["h4"], out["cells"]["h0"]
    ratio = {"ratio": a["weight"] / b["weight"],
             "ci95": [a["weight_ci95"][0] / b["weight_ci95"][1],
                      a["weight_ci95"][1] / b["weight_ci95"][0]]}
    out["ratio_h4_h0"] = ratio
    upper = {w: e2["ratios_all"][f"h4/{w}"]["ci95"][1] for w in ("w1_matmul", "w4_attitude")}
    left = {w: e2["chip"][f"h4/{w}"]["weight_ci95"] for w in ("w1_matmul", "w4_attitude")}
    out["S1"] = {"supported": ratio["ci95"][0] > max(upper.values()), "e2_upper_limits": upper}
    out["S2"] = {"supported": ratio["ci95"][1] < 0.30}
    out["S3"] = {"supported": all(overlap(a["weight_ci95"], x) for x in left.values()),
                 "e2_weight_ci95": left}
    out["S4"] = {"supported": b["ci95"][0] <= E1_H0_RATE <= b["ci95"][1]}
    return out


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(RAW, "e5.csv")
    with open(os.path.join(RES, "e2_hypotheses.json")) as f:
        e2 = json.load(f)
    out = judge(pd.read_csv(path), e2, fault_sites())
    for v, c in out["cells"].items():
        print(f"{v}: failures {c['failures']}/{c['runs']} = {100*c['failure_rate']:.2f}% "
              f"[{100*c['ci95'][0]:.2f}, {100*c['ci95'][1]:.2f}], weight {c['weight']:.1f} "
              f"[{c['weight_ci95'][0]:.1f}, {c['weight_ci95'][1]:.1f}]")
    r = out["ratio_h4_h0"]
    print(f"H4/H0 = {r['ratio']:.3f} [{r['ci95'][0]:.3f}, {r['ci95'][1]:.3f}]")
    for k in ("S1", "S2", "S3", "S4"):
        print(f"{k}: {'SUPPORTED' if out[k]['supported'] else 'NOT SUPPORTED'}")
    with open(os.path.join(RES, "e5_hypotheses.json"), "w") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
