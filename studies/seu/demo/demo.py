#!/usr/bin/env python3
"""Live demo: flip the SAME register bit, at the SAME moment, in four versions of the CPU.

    demo.py [--reg 8] [--bit 3] [--cycle 10000] [--random] [--step]

The program is W2 (quicksort of 64 numbers, one checksum as its answer). Every line printed is a
real simulation run now: nothing is scripted, so a flip you choose may turn out harmless.
Built and run by `make demo`; pass options with ARGS, e.g. make demo ARGS="--reg 5 --bit 31".
"""
import argparse
import os
import random
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "platform", "fi"))
from classify import classify  # noqa: E402
from descriptor import Site  # noqa: E402
from injector import binary_for, run  # noqa: E402

HEX = os.path.join(ROOT, "build", "seu", "w2_qsort.hex")
MAX_CYCLES = 200_000        # only for the fault-free run; faulty runs get 2x its length

# Where data bit n sits in H2's 39-bit word: positions 1..38 that are not powers of two
# (regs_secded.v). Bit 0 and the powers of two hold check bits.
SECDED_POS = [i for i in range(1, 39) if i & (i - 1)]

VARIANTS = [
    ("h0", "H0  no protection"),
    ("h1", "H1  parity"),
    ("h2", "H2  error correction"),
    ("h5", "H5  three CPUs, majority vote"),
]
DETECT = {"h1": "cpu.seu_err", "h2": "cpu.seu_err"}
COLOUR = {"good": "32", "warn": "33", "bad": "31"}


def site(variant, reg, bit):
    """The flip-flop holding data bit `bit` of register x`reg` in this variant."""
    if variant == "h0":
        return Site("regfile", f"cpu.cpuregs[{reg}]", bit, ())
    if variant == "h1":
        return Site("regfile", f"cpu.cpuregs.regs[{reg}]", bit, ())
    if variant == "h2":
        return Site("regfile", f"cpu.cpuregs.regs[{reg}]", SECDED_POS[bit], ())
    if variant == "h5":                                     # one of the three CPUs
        return Site("regfile", f"cpu.cpu_b.cpuregs[{reg}]", bit, ())
    raise ValueError(variant)


def explain(variant, outcome, r, h0_failed):
    """(colour, text) for one result. Claims a rescue only if the same flip broke H0."""
    out = " ".join(r["outputs"]) or "none"
    if outcome == "sdc":
        return "bad", f"WRONG ANSWER ({out}), and no warning"
    if outcome == "crash":
        return "bad", "CRASHED (the CPU trapped)"
    if outcome == "hang":
        return "bad", "HUNG (never finished)"
    if outcome == "detected":
        return "warn", f"CAUGHT at cycle {r['cycles']:,}: stopped before using the bad value"
    if outcome == "masked":
        saved = {"h2": ", the bad bit was corrected", "h5": ", the bad CPU was outvoted"}
        return "good", f"correct answer ({out})" + (
            saved.get(variant, "") if h0_failed else ", this flip was harmless anyway")
    return "warn", "no flip happened (the program had already finished)"


def run_demo(reg, bit, cycle):
    """Yield (variant, label, golden, result, outcome) for each version."""
    for v, label in VARIANTS:
        kw = {"binary": binary_for(v), "detect": DETECT.get(v)}
        golden = run(HEX, MAX_CYCLES, **kw)
        if golden["status"] != "done":
            sys.exit(f"{v}: the fault-free run did not finish; run `make golden VARIANT={v}`")
        if not 0 < cycle < golden["cycles"]:
            sys.exit(f"--cycle must be between 1 and {golden['cycles'] - 1}")
        r = run(HEX, 2 * golden["cycles"], site=site(v, reg, bit), cycle=cycle, **kw)
        yield v, label, golden, r, classify(r, golden, r["status"] == "detected")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--reg", type=int, default=8, choices=range(1, 32), metavar="1..31")
    ap.add_argument("--bit", type=int, default=3, choices=range(32), metavar="0..31")
    ap.add_argument("--cycle", type=int, default=10000)
    ap.add_argument("--random", action="store_true", help="pick the register, bit and cycle at random")
    ap.add_argument("--step", action="store_true", help="wait for Enter before each version")
    a = ap.parse_args()
    if a.random:
        a.reg, a.bit, a.cycle = random.randint(1, 31), random.randint(0, 31), random.randint(1, 33000)
    colour = sys.stdout.isatty()

    print("\nOne radiation hit, four versions of the same small CPU")
    print("Program: sort 64 numbers and report a checksum")
    print(f"Hit:     register x{a.reg}, bit {a.bit}, at clock cycle {a.cycle:,}\n")
    h0_failed = False
    for v, label, golden, r, outcome in run_demo(a.reg, a.bit, a.cycle):
        if v == "h0":
            h0_failed = outcome in ("sdc", "crash", "hang")
            print(f"  {'without the hit':<31} correct answer ({' '.join(golden['outputs'])})")
        if a.step:
            input(f"  [Enter] {label} ")
        c, text = explain(v, outcome, r, h0_failed)
        print(f"  {label:<31} " + (f"\033[{COLOUR[c]}m{text}\033[0m" if colour else text), flush=True)
    print("\nSimulation only. One hit is an example, not a statistic: the measured rates are in")
    print("studies/seu/paper/tables.md. Another hit: make demo ARGS=--random\n")


if __name__ == "__main__":
    main()
