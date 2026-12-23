#!/usr/bin/env python3
"""Check this data package. Needs only Python 3.8+, nothing to install:  python3 verify.py

1. Every file matches SHA256SUMS (nothing missing, damaged or changed).
2. Each campaign has the planned number of runs, unique run ids and consistent columns.
3. Failure counts and rates are counted again from the raw rows and must equal the study's result
   files (summary/), from which the paper's tables are made. Prints the main ones.
"""
import csv
import hashlib
import json
import math
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = ("sdc", "crash", "hang")
STATUS = {"done": ("masked", "sdc"), "trap": ("crash",), "hang": ("hang",), "detected": ("detected",)}
bad = []


def check(ok, text):
    if not ok:
        bad.append(text)


def load(name):
    with open(os.path.join(HERE, name)) as f:
        return json.load(f)


def wilson(k, n, z=1.959963984540054):
    p, z2 = k / n, z * z
    mid, half = (p + z2 / (2 * n)) / (1 + z2 / n), z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return mid - half, mid + half


def same(name, count, want):
    """count: Counter of outcomes from the raw rows; want: one entry of a result file."""
    n, k = sum(count.values()), sum(count[o] for o in FAIL)
    check(n == want["runs"] and k == want["failures"]
          and all(count[o] == want[o] for o in FAIL + ("masked", "detected")), f"{name}: counts differ from summary")
    check(all(abs(a - b) < 1e-9 for a, b in zip(wilson(k, n), want["ci95"])), f"{name}: interval differs from summary")
    lo, hi = wilson(k, n)
    return f"{k:>6,} of {n:>6,} runs fail = {100*k/n:5.2f}% [{100*lo:.2f}, {100*hi:.2f}]"


def main():
    listed = {}
    with open(os.path.join(HERE, "SHA256SUMS")) as f:
        for line in f:
            digest, name = line.rstrip("\n").split("  ", 1)
            listed[name] = digest
    for name, digest in listed.items():
        path = os.path.join(HERE, name)
        if not os.path.exists(path):
            sys.exit(f"FAILED: {name} is missing")
        with open(path, "rb") as f:
            check(hashlib.sha256(f.read()).hexdigest() == digest, f"{name}: checksum differs")
    print(f"{len(listed)} files compared with SHA256SUMS")

    cells, total = {}, 0
    for e in ("e1", "e2", "e3", "e5"):
        ids, c = set(), Counter()
        with open(os.path.join(HERE, "data", e + ".csv"), newline="") as f:
            for r in csv.DictReader(f):
                ids.add(r["run_id"])
                total += 1
                c[r["variant"], r["workload"], r["unit"], r["outcome"]] += 1
                check(r["outcome"] in STATUS.get(r["status"], ()), f"{r['run_id']}: outcome does not fit status")
                check((r["detected"] == "1") == (r["outcome"] == "detected"), f"{r['run_id']}: detected column")
        planned = load(f"data/{e}.meta.json")["runs_planned"]
        check(len(ids) == sum(c.values()) == planned, f"{e}: expected {planned} unique runs")
        for (v, w, u, o), n in c.items():
            cells.setdefault((e, v, w, u), Counter())[o] = n
    print(f"{total:,} runs read\n")

    print("E1, unprotected core, five workloads together:")
    e1 = load("summary/e1_rates.json")["units"]
    for u, d in e1.items():
        pool = Counter()
        for w, want in d["workloads"].items():
            same(f"e1 {u} {w}", cells["e1", "h0", w, u], want)
            pool += cells["e1", "h0", w, u]
        print(f"  {u:9}", same(f"e1 {u}", pool, d["all_workloads"]))
    print("E2, flips anywhere in the core:")
    for key, want in sorted(load("summary/e2_hypotheses.json")["cells"].items()):
        v, w, u = key.split("/")
        line = same(f"e2 {key}", cells["e2", v, w, u], want)
        if u == "chip":
            print(f"  {v} {w:12}", line)
    print("E3, program counter on W2:")
    print("  h0 w2_qsort    ", same("e3", cells["e3", "h0", "w2_qsort", "pc"], load("summary/e3_hypotheses.json")["e3"]))
    print("E5, flips anywhere in the core on W2:")
    for v, want in load("summary/e5_hypotheses.json")["cells"].items():
        print(f"  {v} w2_qsort    ", same(f"e5 {v}", cells["e5", v, "w2_qsort", "chip"], want))

    print("\n" + ("ALL CHECKS PASSED" if not bad else f"FAILED: {len(bad)} problem(s)"))
    for b in bad[:20]:
        print("  -", b)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
