#!/usr/bin/env python3
"""Judge the E2 and E3 hypotheses (studies/seu/docs/hypotheses.md, written before the runs).

    check_e2e3.py

Reads studies/seu/results/raw/{e1,e2,e3}.csv, prints one verdict per prediction and writes
studies/seu/results/e2_hypotheses.json and e3_hypotheses.json. The tests are exactly the
"Judged by" column of hypotheses.md; anything else is labelled exploratory.
"""
import json
import os
import sys

import pandas as pd
from scipy.stats import chi2_contingency

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "platform", "stats"))
sys.path.insert(0, os.path.join(ROOT, "platform", "fi"))
import descriptor  # noqa: E402
from rates import FAILURES, cell, wilson  # noqa: E402

RAW = os.path.join(ROOT, "studies/seu/results/raw")
RES = os.path.join(ROOT, "studies/seu/results")
VARIANTS = ["h0", "h1", "h2", "h3", "h4", "h5"]
WORKLOADS = ["w1_matmul", "w4_attitude"]
UNITS = ["pc", "control", "decoder", "alu", "memif", "counters", "regfile"]
# Units each variant protects (P6: every other unit keeps its H0 rate).
PROTECTED = {"h1": {"regfile"}, "h2": {"regfile"}, "h3": {"pc", "control"},
             "h4": {"pc", "control", "regfile"}, "h5": set(UNITS)}


def overlap(a, b):
    return a[0] <= b[1] and b[0] <= a[1]


def above(a, b):
    return a[0] > b[1]


def fault_sites():
    out = {}
    for v in VARIANTS:
        d, ff = descriptor.load(os.path.join(ROOT, f"studies/seu/targets/soc_{v}.yaml"))
        out[v] = len(descriptor.sites(d, ff))
    return out


def e2(df):
    sites = fault_sites()
    c = {(v, w, u): cell(g) for (v, w, u), g in df.groupby(["variant", "workload", "unit"])}
    out = {"fault_sites": sites, "cells": {f"{v}/{w}/{u}": x for (v, w, u), x in c.items()}}

    def zero(v, u, w):
        return c[(v, w, u)]["failures"] == 0

    out["P1"] = {"supported": all(zero("h1", "regfile", w) and above(
        list(wilson(c[("h1", w, "regfile")]["detected"], c[("h1", w, "regfile")]["runs"])),
        c[("h0", w, "regfile")]["ci95"]) for w in WORKLOADS),
        "detail": {w: {"failures": c[("h1", w, "regfile")]["failures"],
                       "detected": c[("h1", w, "regfile")]["detected"],
                       "detected_ci95": list(wilson(c[("h1", w, "regfile")]["detected"],
                                                    c[("h1", w, "regfile")]["runs"])),
                       "h0_failure_ci95": c[("h0", w, "regfile")]["ci95"]} for w in WORKLOADS}}
    out["P2"] = {"supported": all(zero("h2", "regfile", w) and c[("h2", w, "regfile")]["detected"] == 0
                                  for w in WORKLOADS),
                 "detail": {w: [c[("h2", w, "regfile")]["failures"], c[("h2", w, "regfile")]["detected"]]
                            for w in WORKLOADS}}
    out["P3"] = {"supported": all(zero("h3", u, w) for u in ("pc", "control") for w in WORKLOADS),
                 "detail": {f"{u}/{w}": c[("h3", w, u)]["failures"] for u in ("pc", "control") for w in WORKLOADS}}
    out["P4"] = {"supported": all(zero("h4", u, w) for u in ("pc", "control", "regfile") for w in WORKLOADS)
                 and all(c[("h4", w, "regfile")]["detected"] == 0 for w in WORKLOADS),
                 "detail": {f"{u}/{w}": c[("h4", w, u)]["failures"] for u in ("pc", "control", "regfile") for w in WORKLOADS}}
    out["P5"] = {"supported": all(zero("h5", u, w) for u in UNITS + ["chip"] for w in WORKLOADS),
                 "detail": {f"{u}/{w}": c[("h5", w, u)]["failures"] for u in UNITS + ["chip"] for w in WORKLOADS}}

    bad = []
    for v, prot in PROTECTED.items():
        for u in UNITS:
            if u in prot:
                continue
            for w in WORKLOADS:
                if not overlap(c[(v, w, u)]["ci95"], c[("h0", w, u)]["ci95"]):
                    bad.append({"variant": v, "unit": u, "workload": w,
                                "rate": c[(v, w, u)]["failure_rate"], "ci95": c[(v, w, u)]["ci95"],
                                "h0_ci95": c[("h0", w, u)]["ci95"]})
    out["P6"] = {"supported": not bad, "not_overlapping": bad}

    weight = {}
    for v in VARIANTS:
        for w in WORKLOADS:
            x = c[(v, w, "chip")]
            weight[(v, w)] = {"rate": x["failure_rate"], "ci95": x["ci95"],
                              "weight": x["failure_rate"] * sites[v],
                              "weight_ci95": [x["ci95"][0] * sites[v], x["ci95"][1] * sites[v]],
                              "failures": x["failures"], "runs": x["runs"], "detected": x["detected"]}
    out["chip"] = {f"{v}/{w}": d for (v, w), d in weight.items()}

    def W(v, w):
        return weight[(v, w)]["weight_ci95"]
    p7 = {}
    for w in WORKLOADS:
        p7[w] = {"h0>h3": above(W("h0", w), W("h3", w)),
                 "h3>h1": above(W("h3", w), W("h1", w)),
                 "h3>h2": above(W("h3", w), W("h2", w)),
                 "h1~h2": overlap(W("h1", w), W("h2", w)),
                 "h1>h4": above(W("h1", w), W("h4", w)),
                 "h2>h4": above(W("h2", w), W("h4", w)),
                 "h4>h5": above(W("h4", w), W("h5", w))}
    out["P7"] = {"supported": all(all(d.values()) for d in p7.values()), "detail": p7}

    def ratio(v, w):
        a, b = weight[(v, w)], weight[("h0", w)]
        lo = a["weight_ci95"][0] / b["weight_ci95"][1]
        hi = a["weight_ci95"][1] / b["weight_ci95"][0]
        return {"ratio": a["weight"] / b["weight"], "ci95": [lo, hi]}
    p8 = {w: {"h4": ratio("h4", w), "h5": ratio("h5", w),
              "h4_chip_failures": weight[("h4", w)]["failures"]} for w in WORKLOADS}
    out["P8"] = {"supported": all(p8[w]["h4"]["ci95"][1] < 0.25 and p8[w]["h4_chip_failures"] > 0
                                  and p8[w]["h5"]["ci95"][1] < 0.02 for w in WORKLOADS),
                 "detail": p8}
    out["ratios_all"] = {f"{v}/{w}": ratio(v, w) for v in VARIANTS for w in WORKLOADS}
    return out


def e3(df3, df1):
    x = cell(df3)
    e1c = cell(df1[(df1["workload"] == "w2_qsort") & (df1["unit"] == "pc")])
    out = {"e3": x, "e1_w2_pc": e1c}
    out["Q1"] = {"supported": e1c["ci95"][0] <= x["failure_rate"] <= e1c["ci95"][1]}
    half = (x["ci95"][1] - x["ci95"][0]) / 2
    out["Q2"] = {"supported": half <= 0.0075, "half_width": half}
    df3 = df3.assign(site=df3["signal"] + "[" + df3["bit"].astype(str) + "]",
                     failed=df3["outcome"].isin(FAILURES))
    table = pd.crosstab(df3["site"], df3["failed"])
    chi2, p, dof, expected = chi2_contingency(table, correction=False)
    e1pc = df1[(df1["workload"] == "w2_qsort") & (df1["unit"] == "pc")]
    e1pc = e1pc.assign(site=e1pc["signal"] + "[" + e1pc["bit"].astype(str) + "]",
                       failed=e1pc["outcome"].isin(FAILURES))
    widths = []
    for site, g in e1pc.groupby("site"):
        lo, hi = wilson(int(g["failed"].sum()), len(g))
        widths.append((hi - lo) / 2)
    wide = sum(1 for h in widths if h > 0.15)
    out["Q3"] = {"supported": p < 0.05 and wide > len(widths) / 2,
                 "chi2": float(chi2), "dof": int(dof), "p": float(p),
                 "min_expected": float(expected.min()),
                 "e1_sites": len(widths), "e1_sites_wider_than_15pts": wide,
                 "e1_runs_per_site_median": float(e1pc.groupby("site").size().median()),
                 "e3_runs_per_site_median": float(df3.groupby("site").size().median())}
    per_site = {}
    for site, g in df3.groupby("site"):
        k = int(g["failed"].sum())
        per_site[site] = {"runs": len(g), "failures": k, "ci95": list(wilson(k, len(g)))}
    out["per_site"] = per_site
    return out


def main():
    d2 = pd.read_csv(os.path.join(RAW, "e2.csv"))
    d3 = pd.read_csv(os.path.join(RAW, "e3.csv"))
    d1 = pd.read_csv(os.path.join(RAW, "e1.csv"))
    for name, d in (("e2", d2), ("e3", d3)):
        assert d["run_id"].is_unique, f"{name}: duplicate run ids"
        assert (d["outcome"] != "not_injected").all(), f"{name}: runs without a flip"
    r2, r3 = e2(d2), e3(d3, d1)
    for k in [f"P{i}" for i in range(1, 9)]:
        print(f"{k}: {'SUPPORTED' if r2[k]['supported'] else 'NOT SUPPORTED'}")
    for k in ("Q1", "Q2", "Q3"):
        print(f"{k}: {'SUPPORTED' if r3[k]['supported'] else 'NOT SUPPORTED'}")
    print("\nchip failure weight (rate x fault sites) and ratio to H0 [conservative 95%]:")
    for w in WORKLOADS:
        for v in VARIANTS:
            ch, ra = r2["chip"][f"{v}/{w}"], r2["ratios_all"][f"{v}/{w}"]
            print(f"  {w:12s} {v}  rate {100*ch['rate']:6.2f}% [{100*ch['ci95'][0]:.2f}, {100*ch['ci95'][1]:.2f}]"
                  f"  detected {ch['detected']:4d}  weight {ch['weight']:7.1f}"
                  f"  ratio {ra['ratio']:.3f} [{ra['ci95'][0]:.3f}, {ra['ci95'][1]:.3f}]")
    print(f"\nE3: {100*r3['e3']['failure_rate']:.2f}% [{100*r3['e3']['ci95'][0]:.2f}, {100*r3['e3']['ci95'][1]:.2f}]"
          f" vs E1 W2 pc {100*r3['e1_w2_pc']['failure_rate']:.2f}% "
          f"[{100*r3['e1_w2_pc']['ci95'][0]:.2f}, {100*r3['e1_w2_pc']['ci95'][1]:.2f}]")
    for name, r in (("e2", r2), ("e3", r3)):
        with open(os.path.join(RES, f"{name}_hypotheses.json"), "w") as f:
            json.dump(r, f, indent=1, default=float)
            f.write("\n")
    print("wrote studies/seu/results/e2_hypotheses.json, e3_hypotheses.json")


if __name__ == "__main__":
    main()
