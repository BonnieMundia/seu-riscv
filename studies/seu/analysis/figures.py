#!/usr/bin/env python3
"""All paper figures, from result files only (no number is typed in by hand).

    figures.py            # writes studies/seu/paper/figures/*.pdf and *.png   (make figures)

Inputs (studies/seu/results/): e1_rates.json, e2_hypotheses.json, e3_hypotheses.json,
cells_h*.json (Yosys generic cells), sky130_h*.json (LibreLane; used when present).
Every rate is drawn with its 95% Wilson interval as an error bar.
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RES = os.path.join(ROOT, "studies/seu/results")
OUT = os.path.join(ROOT, "studies/seu/paper/figures")

UNITS = ["control", "pc", "regfile", "memif", "decoder", "alu", "counters"]
BITS = {"regfile": 992, "pc": 62, "control": 20, "decoder": 125, "alu": 133, "memif": 107, "counters": 128}
WL = {"w1_matmul": "W1 matmul", "w2_qsort": "W2 qsort", "w3_crc32": "W3 CRC-32",
      "w4_attitude": "W4 attitude", "w5_adsb_crc24": "W5 ADS-B"}
VARIANTS = ["h0", "h1", "h2", "h3", "h4", "h5"]
VNAME = {"h0": "H0 none", "h1": "H1 parity", "h2": "H2 SEC-DED", "h3": "H3 TMR PC+ctrl",
         "h4": "H4 = H2+H3", "h5": "H5 full TMR"}
# Okabe-Ito colour-blind-safe palette
PAL = ["#0072B2", "#E69F00", "#009E73", "#CC79A7", "#56B4E9", "#D55E00", "#000000"]
OUTCOME_COL = {"masked": "#BBBBBB", "detected": "#009E73", "sdc": "#D55E00",
               "crash": "#E69F00", "hang": "#0072B2"}

plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 150, "savefig.bbox": "tight"})


def load(name):
    path = os.path.join(RES, name)
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return json.load(f)


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"))
    plt.close(fig)
    print(f"wrote studies/seu/paper/figures/{name}.pdf/.png")


def err(c):
    r = c["failure_rate"]
    return [[100 * (r - c["ci95"][0])], [100 * (c["ci95"][1] - r)]]


def fig1_e1_units(e1):
    """E1: failure rate per unit, per workload (RQ1)."""
    fig, ax = plt.subplots(figsize=(7, 2.8))
    ws = list(WL)
    width = 0.15
    for i, w in enumerate(ws):
        for j, u in enumerate(UNITS):
            c = e1["units"][u]["workloads"][w]
            ax.bar(j + (i - 2) * width, 100 * c["failure_rate"], width, yerr=err(c),
                   color=PAL[i], ecolor="#333333", capsize=1, linewidth=0,
                   label=WL[w] if j == 0 else None)
    ax.set_xticks(range(len(UNITS)), [f"{u}\n({BITS[u]} bits)" for u in UNITS])
    ax.set_ylabel("failure rate per upset (%)")
    ax.set_title("E1 (H0): P(failure | one flip in the unit), 1,068 runs per bar, 95% Wilson")
    ax.set_ylim(0, 85)
    ax.legend(ncol=5, frameon=False, loc="upper center", fontsize=7, bbox_to_anchor=(0.5, 1.0))
    save(fig, "fig1_e1_unit_rates")


def fig2_e1_share(e1):
    """E1: per-flip rate vs share of a chip's failures (rate x bits, all workloads pooled)."""
    pooled = {u: e1["units"][u]["all_workloads"] for u in UNITS}
    weight = {u: pooled[u]["failure_rate"] * BITS[u] for u in UNITS}
    total = sum(weight.values())
    fig, (a, b) = plt.subplots(1, 2, figsize=(7, 2.8))
    x = range(len(UNITS))
    a.bar(x, [100 * pooled[u]["failure_rate"] for u in UNITS],
          yerr=[[100 * (pooled[u]["failure_rate"] - pooled[u]["ci95"][0]) for u in UNITS],
                [100 * (pooled[u]["ci95"][1] - pooled[u]["failure_rate"]) for u in UNITS]],
          color=PAL[0], capsize=2, linewidth=0)
    a.set_xticks(x, UNITS, rotation=30)
    a.set_ylabel("failure rate per upset (%)")
    a.set_title("(a) per upset in the unit (95% Wilson)", fontsize=9)
    b.bar(x, [100 * weight[u] / total for u in UNITS], color=PAL[5], linewidth=0)
    b.set_xticks(x, UNITS, rotation=30)
    b.set_ylabel("share of all failures (%)")
    b.set_title("(b) share of the chip's failures (rate x bits)", fontsize=9)
    fig.tight_layout()
    save(fig, "fig2_e1_per_flip_vs_per_chip")


def fig5_e3_sites(e3):
    """E3: failure rate of each PC flip-flop bit (20,000 runs) vs E1's single interval."""
    sites = e3["per_site"]

    def key(s):
        name, bit = s.rsplit("[", 1)
        return (name, int(bit.rstrip("]")))
    names = sorted(sites, key=key)
    fig, ax = plt.subplots(figsize=(7, 2.6))
    for i, s in enumerate(names):
        d = sites[s]
        r = d["failures"] / d["runs"]
        col = PAL[0] if s.startswith("cpu.reg_pc[") else PAL[1]
        ax.errorbar(i, 100 * r, yerr=[[100 * (r - d["ci95"][0])], [100 * (d["ci95"][1] - r)]],
                    fmt="o", ms=2.5, color=col, elinewidth=0.8)
    lo, hi = e3["e1_w2_pc"]["ci95"]
    ax.axhspan(100 * lo, 100 * hi, color="#999999", alpha=0.25, lw=0,
               label=f"E1 whole-unit interval (1,068 runs)")
    x3 = e3["e3"]
    ax.axhline(100 * x3["failure_rate"], color="#000000", lw=0.8,
               label=f"E3 whole unit {100*x3['failure_rate']:.1f}% (20,000 runs)")
    ax.axvline(30.5, color="#999999", lw=0.6, ls=":")
    # tick labels come from the sorted site names, so they cannot disagree with the points
    regs = [n.rsplit("[", 1)[0] for n in names]
    groups = list(dict.fromkeys(regs))
    ax.set_xticks([regs.index(g) + (regs.count(g) - 1) / 2 for g in groups],
                  [f"{g.replace('cpu.', '')} bits 1..31" for g in groups], fontsize=8)
    ax.set_ylabel("failure rate (%)")
    ax.set_title("E3: W2, PC unit, per flip-flop bit (about 320 runs each, 95% Wilson)")
    ax.legend(frameon=False, fontsize=7, loc="center right")
    save(fig, "fig5_e3_pc_bits")


def fig3_e2_cost_benefit(e2, cost, cost_label):
    """E2: chip failure weight relative to H0 against hardware cost relative to H0 (RQ2)."""
    fig, axes = plt.subplots(1, 2, figsize=(7, 3), sharey=True)
    for ax, w in zip(axes, ["w1_matmul", "w4_attitude"]):
        for i, v in enumerate(VARIANTS):
            r = e2["ratios_all"][f"{v}/{w}"]
            x = cost[v] / cost["h0"]
            ax.errorbar(x, r["ratio"], yerr=[[r["ratio"] - r["ci95"][0]], [r["ci95"][1] - r["ratio"]]],
                        fmt="o", color=PAL[i], ms=5, capsize=2, label=VNAME[v])
        ax.set_title(f"{WL[w]} (95% conservative intervals)", fontsize=9)
        ax.set_xlabel(f"{cost_label} relative to H0")
        ax.axhline(1, color="#999999", lw=0.6)
    axes[0].set_ylabel("chip failure weight relative to H0\n(rate x fault sites; lower is better)")
    axes[1].legend(frameon=False, fontsize=7, loc="upper right")
    save(fig, "fig3_e2_cost_benefit")


def fig4_e2_outcomes(e2):
    """E2: outcome mix of the `chip` cell per variant."""
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.6), sharey=True)
    order = ["sdc", "crash", "hang", "detected"]
    for ax, w in zip(axes, ["w1_matmul", "w4_attitude"]):
        bottom = [0] * len(VARIANTS)
        for o in order:
            vals = [100 * e2["cells"][f"{v}/{w}/chip"][o] / e2["cells"][f"{v}/{w}/chip"]["runs"]
                    for v in VARIANTS]
            ax.bar(range(len(VARIANTS)), vals, bottom=bottom, color=OUTCOME_COL[o], label=o, linewidth=0)
            bottom = [b + x for b, x in zip(bottom, vals)]
        ax.set_xticks(range(len(VARIANTS)), [v.upper() for v in VARIANTS])
        ax.set_title(f"{WL[w]}: chip cell, 2,401 upsets per bar", fontsize=9)
    axes[0].set_ylabel("% of upsets (rest masked)")
    axes[1].legend(frameon=False, fontsize=7)
    save(fig, "fig4_e2_outcomes")


def main():
    e1 = load("e1_rates.json")
    fig1_e1_units(e1)
    fig2_e1_share(e1)
    e3 = load("e3_hypotheses.json")
    if e3:
        fig5_e3_sites(e3)
    e2 = load("e2_hypotheses.json")
    if e2:
        fig4_e2_outcomes(e2)
        sky = {v: load(f"sky130_{v}.json") for v in VARIANTS}
        if all(sky.values()):
            fig3_e2_cost_benefit(e2, {v: sky[v]["core_area_um2"] for v in VARIANTS}, "SKY130 cell area")
        else:
            cells = {v: load(f"cells_{v}.json")["cells"] for v in VARIANTS}
            fig3_e2_cost_benefit(e2, cells, "Yosys generic cells")


if __name__ == "__main__":
    main()
