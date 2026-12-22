#!/usr/bin/env python3
"""Paper tables as Markdown, generated from result files only (make tables).

Writes studies/seu/paper/tables.md and puts the same tables into paper.md. Every rate has its 95% Wilson interval.
"""
import json
import os
import re

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
RES = os.path.join(ROOT, "studies/seu/results")
OUT = os.path.join(ROOT, "studies/seu/paper/tables.md")
PAPER = os.path.join(ROOT, "studies/seu/paper/paper.md")
UNITS = ["control", "pc", "regfile", "memif", "decoder", "alu", "counters"]
BITS = {"regfile": 992, "pc": 62, "control": 20, "decoder": 125, "alu": 133, "memif": 107, "counters": 128}
WL = ["w1_matmul", "w2_qsort", "w3_crc32", "w4_attitude", "w5_adsb_crc24"]
VARIANTS = ["h0", "h1", "h2", "h3", "h4", "h5"]
VNAME = {"h0": "H0 none", "h1": "H1 regfile parity", "h2": "H2 regfile SEC-DED",
         "h3": "H3 TMR PC + control", "h4": "H4 = H2 + H3", "h5": "H5 full TMR"}


def load(name):
    p = os.path.join(RES, name)
    return json.load(open(p)) if os.path.exists(p) else None


def pct(r, ci):
    return f"{100*r:.1f} [{100*ci[0]:.1f}, {100*ci[1]:.1f}]"


def table_e1(e1):
    rows = ["| unit (bits) | " + " | ".join(w.split("_")[0].upper() for w in WL) + " | all | p (workload) |",
            "|---|" + "---|" * (len(WL) + 2)]
    for u in UNITS:
        d = e1["units"][u]
        t = d["workload_test"]
        p = "n/a" if t is None else f"{t['p']:.2g}"
        rows.append(f"| {u} ({BITS[u]}) | " + " | ".join(pct(d["workloads"][w]["failure_rate"], d["workloads"][w]["ci95"]) for w in WL)
                    + f" | {pct(d['all_workloads']['failure_rate'], d['all_workloads']['ci95'])} | {p} |")
    return ("### Table 1. E1 (H0): failure rate per upset, % [95% Wilson], 1,068 runs per cell\n\n"
            + "\n".join(rows) + "\n\n`p (workload)`: chi-square across the 5 workloads (Bonferroni limit 0.05/7 = 0.0071).\n")


def table_e2(e2, cost):
    rows = ["| variant | fault sites | W1 chip failure % | W1 weight vs H0 | W4 chip failure % | W4 weight vs H0 | "
            + " | ".join(cost["cols"]) + " |",
            "|---|---|---|---|---|---|" + "---|" * len(cost["cols"])]
    for v in VARIANTS:
        cells = []
        for w in ("w1_matmul", "w4_attitude"):
            ch = e2["chip"][f"{v}/{w}"]
            ra = e2["ratios_all"][f"{v}/{w}"]
            cells += [pct(ch["rate"], ch["ci95"]),
                      f"{ra['ratio']:.3f} [{ra['ci95'][0]:.3f}, {ra['ci95'][1]:.3f}]"]
        rows.append(f"| {VNAME[v]} | {e2['fault_sites'][v]:,} | " + " | ".join(cells) + " | "
                    + " | ".join(cost["vals"][v]) + " |")
    return ("### Table 2. E2: one upset anywhere in the core (`chip` cell, 2,401 runs per cell)\n\n"
            + "\n".join(rows) + "\n\n"
            "Weight = failure rate × fault sites (expected failures per unit time if every flip-flop is "
            "equally likely to be upset), relative to H0; interval conservative (low/high ends combined). "
            "Cost columns relative to H0 in brackets.\n")


def table_e2_units(e2):
    rows = ["| unit | " + " | ".join(v.upper() for v in VARIANTS) + " |", "|---|" + "---|" * len(VARIANTS)]
    for w in ("w1_matmul", "w4_attitude"):
        rows.append(f"| **{w.split('_')[0].upper()}** |" + " |" * len(VARIANTS))
        for u in UNITS:
            out = []
            for v in VARIANTS:
                c = e2["cells"][f"{v}/{w}/{u}"]
                s = pct(c["failure_rate"], c["ci95"])
                if c["detected"]:
                    s += f" (det. {100*c['detected']/c['runs']:.1f})"
                out.append(s)
            rows.append(f"| {u} | " + " | ".join(out) + " |")
    return ("### Table 3. E2 per unit: failure rate % [95% Wilson] (detected % in brackets), 2,401 runs per cell\n\n"
            + "\n".join(rows) + "\n")


def cost_columns():
    cells = {v: load(f"cells_{v}.json") for v in VARIANTS}
    sky = {v: load(f"sky130_{v}.json") for v in VARIANTS}
    cols, vals = ["Yosys cells", "flip-flops"], {v: [] for v in VARIANTS}
    for v in VARIANTS:
        vals[v] += [f"{cells[v]['cells']:,} ({cells[v]['cells']/cells['h0']['cells']:.2f}×)",
                    f"{cells[v]['flip_flops']:,}"]
    if all(sky.values()):
        cols += ["SKY130 cell area µm²", "power mW", "setup slack at 25 ns, tt / ss (ns)"]
        for v in VARIANTS:
            s, b = sky[v], sky["h0"]
            vals[v] += [f"{s['core_area_um2']:,.0f} ({s['core_area_um2']/b['core_area_um2']:.2f}×)",
                        f"{s['power_mw']:.2f} ({s['power_mw']/b['power_mw']:.2f}×)",
                        f"{s['setup_slack_ns_tt']:+.2f} / {s['setup_slack_ns_ss']:+.2f}"]
    return {"cols": cols, "vals": vals}


def table_e3(e3):
    a, b = e3["e3"], e3["e1_w2_pc"]
    q3 = e3["Q3"]
    return ("### Table 4. E3: PC unit on W2, 1,068 vs 20,000 runs\n\n"
            "| campaign | runs | failure % [95% Wilson] | half-width | runs per PC bit (median) |\n|---|---|---|---|---|\n"
            f"| E1 | {b['runs']:,} | {pct(b['failure_rate'], b['ci95'])} | ±{50*(b['ci95'][1]-b['ci95'][0]):.2f} | {q3['e1_runs_per_site_median']:.0f} |\n"
            f"| E3 | {a['runs']:,} | {pct(a['failure_rate'], a['ci95'])} | ±{50*(a['ci95'][1]-a['ci95'][0]):.2f} | {q3['e3_runs_per_site_median']:.0f} |\n\n"
            f"Across the 62 PC bits (E3): chi-square = {q3['chi2']:.0f}, dof {q3['dof']}, p {'< 1e-300' if q3['p'] == 0 else format(q3['p'], '= .2g')}.\n")


def table_e5(e2, e5):
    """H4 against H0 on three workloads: W1 and W4 from E2, W2 from E5."""
    rows = [("W1 (E2)", e2["chip"]["h0/w1_matmul"], e2["chip"]["h4/w1_matmul"], e2["ratios_all"]["h4/w1_matmul"]),
            ("W4 (E2)", e2["chip"]["h0/w4_attitude"], e2["chip"]["h4/w4_attitude"], e2["ratios_all"]["h4/w4_attitude"]),
            ("W2 (E5)", e5["cells"]["h0"], e5["cells"]["h4"], e5["ratio_h4_h0"])]

    def wt(c):
        return f"{c['weight']:.1f} [{c['weight_ci95'][0]:.1f}, {c['weight_ci95'][1]:.1f}]"
    return ("### Table 5. H4 against H0 on three workloads (`chip` cell)\n\n"
            "| workload | runs per variant | H0 weight | H4 weight | H4 / H0 |\n|---|---|---|---|---|\n"
            + "\n".join(f"| {n} | {a['runs']:,} | {wt(a)} | {wt(b)} | {q['ratio']:.3f} "
                        f"[{q['ci95'][0]:.3f}, {q['ci95'][1]:.3f}] |" for n, a, b, q in rows) + "\n")


def embed(paper, tables):
    """Put each table between its `<!-- table N -->` and `<!-- end table N -->` markers."""
    for tab in tables:
        n = re.match(r"### Table (\d+)\.", tab).group(1)
        body = re.sub(r"^### (Table \d+\.)", r"**\1**", tab).strip()
        paper, hits = re.subn(rf"(<!-- table {n} -->\n).*?(<!-- end table {n} -->)",
                              lambda m: m.group(1) + body + "\n\n" + m.group(2), paper, flags=re.S)
        if hits != 1:
            raise SystemExit(f"paper.md: expected one place for table {n}, found {hits}")
    return paper


def main():
    parts = ["# Tables (generated by studies/seu/analysis/tables.py; do not edit by hand)\n"]
    parts.append(table_e1(load("e1_rates.json")))
    e2, e3 = load("e2_hypotheses.json"), load("e3_hypotheses.json")
    if e2:
        parts += [table_e2(e2, cost_columns()), table_e2_units(e2)]
    if e3:
        parts.append(table_e3(e3))
    e5 = load("e5_hypotheses.json")
    if e2 and e5:
        parts.append(table_e5(e2, e5))
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write("\n".join(parts))
    with open(PAPER) as f:
        paper = f.read()
    with open(PAPER, "w") as f:
        f.write(embed(paper, parts[1:]))
    print(f"wrote {os.path.relpath(OUT, ROOT)} and the tables in {os.path.relpath(PAPER, ROOT)}")


if __name__ == "__main__":
    main()
