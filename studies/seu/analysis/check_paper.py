#!/usr/bin/env python3
"""Recompute the numbers in the paper's text from the result files (make paper-check).

1. CLAIMS: each phrase is rebuilt from studies/seu/results/*.json (and raw/*.csv if present) and
   must appear word for word in paper.md. A changed result or a typo makes the phrase differ.
2. Tables in the paper must equal a fresh tables.py run.
3. Any other number in the text must be listed in REVIEWED with where it comes from, so a new
   number cannot slip in unchecked. Section 2 (related work) and the references are left out:
   those numbers come from other papers' abstracts and were checked by hand on 22 Dec 2026.
What it cannot check: whether the words around a number are a fair reading of it.
"""
import csv
import json
import math
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tables  # noqa: E402
sys.path.insert(0, os.path.join(tables.ROOT, "platform", "stats"))
from rates import wilson  # noqa: E402
from tables import BITS, ROOT, UNITS, VARIANTS, WL, load  # noqa: E402

W1, W2, W4 = "w1_matmul", "w2_qsort", "w4_attitude"
FAIL = ("sdc", "crash", "hang")


def ci(x, c, d=1, k=100, unit="%"):
    return f"{k*x:.{d}f}{unit} [{k*c[0]:.{d}f}, {k*c[1]:.{d}f}]"


def claims():
    e1 = load("e1_rates.json")
    e2, e3, e5 = (load(f"e{i}_hypotheses.json") for i in (2, 3, 5))
    gold = load("golden_runs.json")
    sky = {v: load(f"sky130_{v}.json") for v in VARIANTS}
    U, C, chip, rat = e1["units"], e2["cells"], e2["chip"], e2["ratios_all"]

    def rt(v, w, d=2):
        q = rat[f"{v}/{w}"]
        return f"{q['ratio']:.{d}f} [{q['ci95'][0]:.{d}f}, {q['ci95'][1]:.{d}f}]"

    def area(v):
        return f"{100*(sky[v]['core_area_um2']/sky['h0']['core_area_um2']-1):+.0f}%"

    def times(v, k):
        return f"{sky[v][k]/sky['h0'][k]:.2f}×"

    def allw(u):
        return U[u]["all_workloads"]

    def rf(w):
        return U["regfile"]["workloads"][w]
    reg = {w: rf(w)["failure_rate"] for w in WL}
    lo, hi = min(reg, key=reg.get), max(reg, key=reg.get)
    assert (lo, hi) == (W2, W4), "lowest/highest register-file workload changed"
    out = []

    def say(section, text):
        out.append((section, text))

    # abstract
    q5 = e5["ratio_h4_h0"]
    r5 = f"{q5['ratio']:.2f} [{q5['ci95'][0]:.2f}, {q5['ci95'][1]:.2f}]"
    h5 = [C[f"h5/{w}/{u}"] for w in (W1, W4) for u in UNITS + ["chip"]]
    assert sum(c["failures"] for c in h5) == 0
    n5 = sum(c["runs"] for c in h5)
    n2 = sum(c["runs"] for c in C.values())
    pct0 = lambda x: f"{100*x:.0f}%"  # noqa: E731
    say("abstract", f"({pct0(allw('control')['failure_rate'])} and {pct0(allw('pc')['failure_rate'])} of flips")
    say("abstract", f"the register file, {pct0(BITS['regfile']/e2['fault_sites']['h0'])} of the bits")
    say("abstract", f"from {pct0(reg[lo])} to {pct0(reg[hi])}. In {n2:,} further injections")
    say("abstract", f"{rt('h2', W1)} (matrix multiply) and {rt('h2', W4)} (attitude filter) of the unprotected core for {area('h2')} cell area")
    say("abstract", f"{rt('h4', W1)} and {rt('h4', W4)} for {area('h4')}")
    say("abstract", f"the same variant leaves {r5}")
    say("abstract", f"no failure in {n5:,} injections, at {times('h5', 'core_area_um2')} the area")
    # method
    names = ["W1 integer matrix multiply ({:,} cycles)", "W2 quicksort ({:,})", "W3 CRC-32 ({:,})",
             "W4 fixed-point attitude filter ({:,})", "W5 ADS-B CRC-24 ({:,})"]
    say("3.2", ", ".join(n.format(gold[w]["cycles"]) for n, w in zip(names, WL)))
    say("3.3", f"H0 has {e2['fault_sites']['h0']:,} fault sites")
    for n, m in ((1068, 3), (2401, 2)):
        assert round(100 * 1.96 * math.sqrt(0.25 / n)) == m
    say("3.5", "1,068 runs give ±3% at 95% confidence in the worst case, 2,401 give ±2%")
    # 4.1
    say("4.1", f"(E1, {e1['runs']:,} runs)")
    say("4.1", f"control state ({ci(allw('control')['failure_rate'], allw('control')['ci95'])} of flips")
    say("4.1", f"the PC ({ci(allw('pc')['failure_rate'], allw('pc')['ci95'])})")
    say("4.1", f"register file ({ci(allw('regfile')['failure_rate'], allw('regfile')['ci95'])})")
    mid = [allw(u)["failure_rate"] for u in ("memif", "decoder", "alu")]
    say("4.1", f"lie between {100*min(mid):.0f}% and {100*max(mid):.0f}%")
    assert allw("counters")["failures"] == 0
    say("4.1", f"The {BITS['counters']} cycle and instruction counter bits never")
    say("4.1", f"ranges from {ci(reg[W2], rf(W2)['ci95'])} on W2 (quicksort) to {ci(reg[W4], rf(W4)['ci95'])} on W4")
    sig = {u for u in UNITS if U[u]["workload_test"] and U[u]["workload_test"]["p"] < 0.05 / 7}
    assert sig == {"regfile", "control", "memif"}, sig
    share = {w: {u: U[u]["workloads"][w]["failure_rate"] * BITS[u] for u in UNITS} for w in WL}
    assert all(max(s, key=s.get) == "regfile" for s in share.values())
    say("4.1", f"The register file holds {BITS['regfile']} of the {sum(BITS.values()):,} fault sites")
    say("4.1", f"control state together have {BITS['pc']+BITS['control']} sites")
    # 4.2
    say("4.2", f"(E2, {n2:,} runs; E5, {sum(c['runs'] for c in e5['cells'].values()):,} runs)")
    prot = {"h1": ["regfile"], "h2": ["regfile"], "h3": ["pc", "control"],
            "h4": ["regfile", "pc", "control"], "h5": UNITS}
    cells = [C[f"{v}/{w}/{u}"] for v, us in prot.items() for u in us for w in (W1, W4)]
    assert all(c["failures"] == 0 and c["runs"] == 2401 for c in cells) and not e2["P6"]["not_overlapping"]
    say("4.2", f"(upper limit {100*max(c['ci95'][1] for c in cells):.2f}% per cell)")
    say("4.2", f"H1 (parity) leaves {rt('h1', W1)} on W1 and {rt('h1', W4)} on W4, for {area('h1')} cell area")
    say("4.2", f"H2 (SEC-DED) leaves {rt('h2', W1)} and {rt('h2', W4)}, for {area('h2')}")
    det = [chip[f"h1/{w}"]["detected"] / chip[f"h1/{w}"]["runs"] for w in (W1, W4)]
    say("4.2", f"stops the program on {pct0(det[0])} (W1) and {pct0(det[1])} (W4) of all upsets")
    say("4.2", f"leaves {rt('h3', W1)} on W1 and {rt('h3', W4)} on W4, for {area('h3')} area")
    pcc = [sum(C[f"h0/{w}/{u}"]["failure_rate"] * BITS[u] for u in ("pc", "control"))
           / chip[f"h0/{w}"]["weight"] for w in (W1, W4)]
    assert pct0(pcc[0]) == pct0(pcc[1])
    say("4.2", f"about {pct0(pcc[0])} of H0's failure weight")
    say("4.2", f"leaves {rt('h4', W1)} and {rt('h4', W4)}, for {area('h4')} area")
    say("4.2", f"no failure in {n5:,} injections (at most {max(rat[f'h5/{w}']['ci95'][1] for w in (W1, W4)):.3f} of H0's weight), at "
               f"{times('h5', 'core_area_um2')} the area and {times('h5', 'power_mw')} the estimated power")
    assert all(c["runs"] == 9604 for c in e5["cells"].values())
    say("4.2", "Table 5, 9,604 runs per variant")
    est = sum(share[W2].values()) / 1567
    se = math.sqrt(sum((BITS[u] / 1567) ** 2 * r * (1 - r) / 1068
                       for u in UNITS for r in [U[u]["workloads"][W2]["failure_rate"]]))
    calc = sum(share[W2][u] for u in ("decoder", "alu", "memif")) / sum(share[W2].values())
    say("4.2", f"H4 leaves {r5} of H0's failure weight there, more than on W1 or W4, as predicted (calculated value {calc:.3f})")
    left = [chip[f"h4/{W1}"]["weight"], chip[f"h4/{W4}"]["weight"], e5["cells"]["h4"]["weight"]]
    say("4.2", f"on all three ({min(left):.0f} to {max(left):.0f} fault-site equivalents)")
    a = e5["cells"]["h0"]
    assert not a["ci95"][0] <= est <= a["ci95"][1] and est + 1.96 * se > a["ci95"][0]
    say("4.2", f"chip rate on W2, {ci(a['failure_rate'], a['ci95'], 2)}, excludes the {100*est:.1f}% calculated from E1")
    say("4.2", f"(about ±{196*se:.1f} points)")
    assert all(sum(s["signoff"].values()) == 0 and s["setup_slack_ns_tt"] > 0 for s in sky.values())
    assert all((sky[v]["setup_slack_ns_ss"] < 0) == (v != "h5") for v in VARIANTS)
    say("4.2", f"H5 meets it by only {sky['h5']['setup_slack_ns_ss']:.2f} ns")
    say("4.2", f"rises to {times('h2', 'power_mw')} for H2 and {times('h4', 'power_mw')} for H4")
    # 4.3
    x, y, q3 = e3["e3"], e3["e1_w2_pc"], e3["Q3"]
    say("4.3", f"(E3, {x['runs']:,} runs)")
    say("4.3", f"give {ci(x['failure_rate'], x['ci95'], 2)}, inside the 1,068-run estimate of {ci(y['failure_rate'], y['ci95'])}")
    half = [50 * (d["ci95"][1] - d["ci95"][0]) for d in (y, x)]
    say("4.3", f"half-width from {half[0]:.2f} to {half[1]:.2f} points")
    say("4.3", f"The {q3['e1_sites']} bits differ strongly (chi-square {q3['chi2']:,.0f}, {q3['dof']} degrees of freedom)")
    g = {}
    for s, d in e3["per_site"].items():
        m = re.match(r"cpu\.(\w+)\[(\d+)\]", s)
        b = int(m[2])
        k = (m[1], "9+" if b >= 9 else "2-8" if b >= 2 else "1")
        g.setdefault(k, [0, 0])
        g[k][0] += d["failures"]
        g[k][1] += d["runs"]
    f = lambda *ks: 100 * sum(g[k][0] for k in ks) / sum(g[k][1] for k in ks)  # noqa: E731
    say("4.3", f"about {f(('reg_next_pc', '9+')):.0f}% of the time in bits 9 and up and {f(('reg_next_pc', '2-8')):.0f}% in bits 2–8")
    say("4.3", f"about {f(('reg_pc', '9+'), ('reg_pc', '2-8')):.0f}% of the time, except bit 1 ({f(('reg_pc', '1')):.0f}%)")
    say("4.3", f"only {q3['e1_sites_wider_than_15pts']} of {q3['e1_sites']} were")
    # 4.4: the replay on the finished netlists (studies/seu/explorer/test_all.js)
    with open(os.path.join(ROOT, "studies/seu/explorer/data/fault_check.json")) as fh:
        chk = json.load(fh)
    pairs = [(*k.split(">"), n) for c in chk["chips"] for k, n in c["pairs"].items()]
    count = lambda t: sum(n for a, b, n in pairs if t(a, b))  # noqa: E731
    rtl, both = count(lambda a, b: a in FAIL), count(lambda a, b: a in FAIL and b in FAIL)
    kind, only = count(lambda a, b: a in FAIL and a == b), count(lambda a, b: a not in FAIL and b in FAIL)
    assert count(lambda a, b: True) == chk["runs"] and count(lambda a, b: a == b) == chk["same"]
    assert both + only == rtl, "the two levels no longer count the same number of failures"
    drawn, per = sum(c["drawn"] for c in chk["chips"]), {c["drawn"] for c in chk["chips"]}
    ran = {w: ", ".join(c["variant"].upper() for c in chk["chips"] if c["workload"] == w) for w in (W1, W2)}
    differ = [d.split(":")[0] for c in chk["chips"] for d in c["differ"]]
    state = differ.count("cpu_state")
    assert all(re.match(r"cpu_state|instr_|is_|decoded_", d) for d in differ) and len(differ) == chk["runs"] - chk["same"]
    share = lambda k, n: ci(k / n, wilson(k, n))  # noqa: E731
    say("4.4", f"{per.pop()} per variant, on W1 ({ran[W1]}) or W2 ({ran[W2]})")
    say("4.4", f"in all {chk['golden']} combinations of variant and workload")
    say("4.4", f"Of the {drawn:,} sampled injections, {drawn-chk['runs']} aim at a bit")
    say("4.4", f"Of the other {chk['runs']:,}, {chk['same']:,} end with the same outcome: {share(chk['same'], chk['runs'])}")
    say("4.4", f"Of the {rtl} injections that fail in the RTL, {both} also fail on the netlist ({share(both, rtl)}), "
               f"and {kind} fail in the same way ({share(kind, rtl)}). Another {only} fail only on the netlist, so both levels count {rtl} failures")
    say("4.4", f"All {len(differ)} differences come from flips in control logic: {state} in the state register")
    say("4.4", f"and {len(differ)-state} in decoder registers")
    say("5", f"the same outcome in {100*chk['same']/chk['runs']:.1f}% of injections")
    # conclusion
    gone = lambda r: f"{100*(1-r):.0f}%"  # noqa: E731
    say("6", f"removed about {gone(rat[f'h4/{W1}']['ratio'])} (W1), {gone(rat[f'h4/{W4}']['ratio'])} (W4) and "
             f"{gone(q5['ratio'])} (W2) of the expected failures per chip for {area('h4')} cell area, "
             f"against {times('h5', 'core_area_um2')} for full TMR")
    assert 2.7 < reg[W4] / reg[W2] < 3
    say("6", "changed almost threefold")
    return out


# Numbers that are settings or facts, not results: (phrase in the paper, where it comes from).
REVIEWED = [
    ("SkyWater 130 nm", "PDK name"), ("`-O2`", "Makefile"),
    ("has a 95% Wilson score interval", "rates.py"),
    ("A 1,068-run estimate against a 20,000-run estimate", "experiments/e1.yaml, e3.yaml"),
    ("upstream commit ef203c2b", "platform/rtl/picorv32/UPSTREAM_COMMIT"),
    ("64 KB RAM", "platform/rtl/soc/soc.v"), ("64-bit cycle and instruction counters", "decisions.md"),
    ("32-register file", "RV32I"), ("GCC 16.1", "docs/environment.md"), ("10k–200k cycles", "G1 budget, Makefile"),
    ("all 37 RV32I instructions", "platform/tests/sw/isa_test"), ("within 2× the golden cycles", "classify.py"),
    ("(0.05/7)", "seven units"), ("one parity bit per register (33 flip-flops per word)", "regs_parity.v"),
    ("(39,32)", "regs_secded.v"), ("H3 triplicates the 84 PC", "make_core.py; hypotheses.md"),
    ("LibreLane 3.0.17", "docs/environment.md"), ("sky130_fd_sc_hd", "sky130.py"),
    ("40% target utilisation", "sky130.py"), ("25 ns clock (40 MHz)", "sky130.py"),
    ("(25 °C, 1.80 V)", "corner tt_025C_1v80"), ("assumed 5 ns pin delay", "max.rpt external delay"),
    ("once the 25 ns target", "sky130.py"), ("All meet 40 MHz", "slack signs asserted in claims()"),
    ("(100 °C, 1.60 V)", "corner ss_100C_1v60"), ("2,401-run cells", "e2.yaml"),
    ("(conservative 95% intervals)", "check_e2e3.py"), ("have 95% Wilson intervals", "rates.py"),
    ("with 95% intervals", "rates.py"), ("(2,401 runs per bar)", "e2.yaml"),
    ("For the PC unit on W2, 20,000 runs", "e3.yaml"), ("W2 is 496 bytes long", "riscv64-unknown-elf-size"),
    ("wider than ±15 points", "hypotheses.md Q3"), ("near 0% and 100%", "property of the Wilson interval"),
    ("(642 vs 647 non-memory flip-flop bits", "decisions.md 2 Nov"),
]


def flat(s):
    return re.sub(r"\s+", " ", s)


def text_problems(paper, todo):
    """Problems in the paper's text (not its tables) against the rebuilt phrases."""
    bad = []
    i, j = paper.index("## 2. Related work"), paper.index("## 3. Method")
    text = paper[:i] + paper[j:paper.index("## References")]
    text = re.sub(r"<!-- table (\d) -->.*?<!-- end table \1 -->", " ", text, flags=re.S)
    text = re.sub(r"!\[[^\n]*", " ", text)
    text = flat(text)
    rest = text
    for sec, c in todo:
        c = flat(c)
        if c not in text:
            bad.append(f"section {sec}: not in the paper: {c}")
        rest = rest.replace(c, " ")
    for c, _ in REVIEWED:
        rest = rest.replace(flat(c), " ")
    # labels that are not quantities: W1, H4, E2, P7, RV32I, CRC-32, [12], Table 3, 1-2, headings
    rest = re.sub(r"\b(?:PicoRV32|RV32I|CRC-\d+|SKY130|[WHEPQS]\d(?:–[WHEPQS]?\d)?|RQ\d)\b", " ", rest)
    rest = re.sub(r"\[\d+(?:, \d+)*\]|(?:Tables?|Figures?|Section) \d(?:\.\d)?(?:–\d)?|#+ \d(?:\.\d)?\.?", " ", rest)
    for m in re.finditer(r"\d[\d.,]*", rest):
        bad.append(f"unchecked number {m[0]!r}: ...{rest[max(0, m.start()-45):m.end()+25]}...")
    return bad


def main():
    with open(tables.PAPER) as f:
        paper = f.read()
    todo = claims()
    bad = text_problems(paper, todo)
    raw = os.path.join(ROOT, "studies/seu/results/raw")
    if os.path.exists(os.path.join(raw, "e5.csv")):
        e1, e5 = load("e1_rates.json"), load("e5_hypotheses.json")
        want = {"e1": sum(e1["units"][u]["all_workloads"]["failures"] for u in UNITS),
                "e2": sum(c["failures"] for c in load("e2_hypotheses.json")["cells"].values()),
                "e3": load("e3_hypotheses.json")["e3"]["failures"],
                "e5": sum(c["failures"] for c in e5["cells"].values())}
        for e, n in want.items():
            with open(os.path.join(raw, f"{e}.csv")) as f:
                got = sum(r["outcome"] in FAIL for r in csv.DictReader(f))
            if got != n:
                bad.append(f"{e}: {got} failures in the raw data, {n} in the result file")
        print("raw data: failure counts of E1, E2, E3, E5 agree with the result files" if not any(
            b[:2] in want for b in bad) else "raw data: MISMATCH")
    before = paper, open(tables.OUT).read()
    subprocess.run([sys.executable, os.path.join(HERE, "tables.py")], check=True, stdout=subprocess.DEVNULL)
    after = open(tables.PAPER).read(), open(tables.OUT).read()
    if before != after:
        bad.append("tables were out of date (now regenerated: check the difference with git diff)")
    print(f"{len(todo)} result phrases rebuilt, {len(REVIEWED)} reviewed constants, {len(bad)} problem(s)")
    for b in bad:
        print("  -", b)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
