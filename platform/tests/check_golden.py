"""Build and run every workload of a study on the RTL, and compare against its Python reference.

Usage:  make golden STUDY=seu   (or: python platform/tests/check_golden.py --study seu [workload ...])

For each workload in studies/<study>/sw/ref/workloads.py:
  1. `make sw STUDY=<study> PROG=<name>` builds the ELF + hex into build/<study>/,
  2. the Verilator simulation runs it and prints OUT / DONE|TRAP|HANG lines,
  3. the OUT values are compared with the Python reference, and the cycle count with
     the 10k-200k budget.
Writes studies/<study>/results/golden_runs.json (outputs + cycle counts of the
fault-free runs); the fault-injection "Hang" rule (> 2x golden cycles) reads it.

With --variant hN (an SEU hardening variant, not h0) the same checks run on that variant's
RTL, and the outputs AND cycle counts must also equal the h0 golden runs exactly: hardening
must not change what the program does or how long it takes. Writes golden_runs_hN.json.
"""

import argparse
import json
import re
import subprocess
import sys

from programs import ROOT, build_dir, golden_path, load

def sim_path(variant):
    return ROOT / ("obj_dir" if variant == "h0" else f"obj_dir_{variant}") / "Vtb_soc"
MAX_CYCLES = 1_000_000
BUDGET = (10_000, 200_000)  # project scope: each workload runs 10k-200k cycles


def run(study, name, sim):
    subprocess.run(["make", "-s", "sw", f"STUDY={study}", f"PROG={name}"], cwd=ROOT, check=True)
    hexfile = build_dir(study) / f"{name}.hex"
    out = subprocess.run(
        [str(sim), f"+hex={hexfile}", f"+max_cycles={MAX_CYCLES}"],
        cwd=ROOT, capture_output=True, text=True, check=True,
    ).stdout
    outs = [int(v, 16) for v in re.findall(r"^OUT ([0-9a-f]{8})$", out, re.M)]
    end = re.search(r"^(DONE|TRAP|HANG) cycles=(\d+)$", out, re.M)
    return outs, end.group(1), int(end.group(2))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", default="seu")
    ap.add_argument("--variant", default="h0")
    ap.add_argument("workloads", nargs="*")
    args = ap.parse_args()
    WORKLOADS, _ = load(args.study)
    if not WORKLOADS:
        sys.exit(f"study {args.study!r} has no workloads yet "
                 f"(studies/{args.study}/sw/ref/workloads.py missing)")
    names = args.workloads or list(WORKLOADS)
    sim = sim_path(args.variant)
    subprocess.run(["make", "-s", str(sim.relative_to(ROOT)), f"VARIANT={args.variant}"],
                   cwd=ROOT, check=True)
    base = None
    if args.variant != "h0":
        base = json.loads(golden_path(args.study).read_text())   # h0 golden runs
    golden, failures = {}, 0
    print(f"{'workload':<14} {'status':<6} {'cycles':>9}  result")
    for name in names:
        expected = WORKLOADS[name]()
        outs, status, cycles = run(args.study, name, sim)
        correct = status == "DONE" and outs == expected
        in_budget = BUDGET[0] <= cycles <= BUDGET[1]
        same_as_h0 = base is None or (base[name]["cycles"] == cycles and
                                      base[name]["outputs"] == [f"{v:08x}" for v in outs])
        ok = correct and in_budget and same_as_h0
        failures += not ok
        if not correct:
            verdict = (f"FAIL expected {[f'{v:08x}' for v in expected]}"
                       f" got {[f'{v:08x}' for v in outs]}")
        elif not in_budget:
            verdict = f"FAIL correct, but outside the {BUDGET[0]:,}-{BUDGET[1]:,} cycle budget"
        elif not same_as_h0:
            verdict = f"FAIL differs from h0 golden ({base[name]['cycles']} cycles)"
        else:
            verdict = "PASS"
        print(f"{name:<14} {status:<6} {cycles:>9}  {verdict}")
        golden[name] = {"outputs": [f"{v:08x}" for v in outs], "status": status,
                        "cycles": cycles, "match_reference": correct,
                        "in_budget": in_budget}
    results = golden_path(args.study)
    if args.variant != "h0":
        results = results.with_name(f"golden_runs_{args.variant}.json")
    results.write_text(json.dumps(golden, indent=2) + "\n")
    print(f"wrote {results.relative_to(ROOT)}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
