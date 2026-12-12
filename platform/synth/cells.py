#!/usr/bin/env python3
"""Technology-independent cost of a core: Yosys generic synthesis, cell and flip-flop counts.

    cells.py --variant h3 --out studies/seu/results/cells_h3.json <rtl files...>

Synthesises the CORE only (the module soc.v instantiates as `cpu`, with soc.v's parameters),
not the SoC's RAM or I/O, down to Yosys's generic gates (AND, OR, XOR, MUX, NOT, ... and
flip-flops; `synth -flatten`, then `abc` with its default gate library). The register file
becomes flip-flops (memory_map), as it would in a standard-cell flow without SRAM macros.

These counts are NOT chip area: a SKY130 flip-flop is several times larger than a NAND gate.
They are a quick, tool-independent first look; area/power/fmax come from LibreLane.

Two Yosys details matter for hardened designs (docs/learning/phase6.md):
  - flip-flops driving a (* keep *) reg get `keep`, so opt_merge cannot fold TMR copies
    back into one (same rule as list_ffs.py);
  - sub-modules marked (* keep_hierarchy *) (the three cores of h5) stay separate and are
    counted once per instance (`stat -top`).
"""
import argparse
import json
import os
import re
import subprocess
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def soc_core_params():
    """Module name and parameters of the core instance in soc.v (so the two cannot drift)."""
    with open(os.path.join(ROOT, "platform/rtl/soc/soc.v")) as f:
        text = f.read()
    block = text[text.index("`SEU_CORE #("):text.index(") cpu (")]
    return dict(re.findall(r"\.(\w+)\s*\(([^)]*)\)", block))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--variant", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()

    top = "seu_tmr_core" if args.variant == "h5" else "picorv32"
    params = soc_core_params()
    def value(v):                       # Verilog constant -> decimal (32'h0001_0000 -> 65536)
        m = re.fullmatch(r"\d*'h([0-9a-fA-F_]+)", v.strip())
        return str(int(m.group(1).replace("_", ""), 16)) if m else v.strip()
    chparam = " ".join(f"-set {k} {value(v)}" for k, v in params.items())
    rtl = [f for f in args.files if not f.endswith("soc.v")]
    with tempfile.TemporaryDirectory() as tmp:
        stat = os.path.join(tmp, "stat.json")
        script = (f"read_verilog {' '.join(rtl)}; chparam {chparam} {top}; "
                  f"hierarchy -top {top}; proc; flatten; "
                  f"setattr -set keep 1 w:* a:keep %i %ci1 c:* %i; "
                  f"synth -top {top}; tee -q -o {stat} stat -json -top {top}")
        subprocess.run(["yosys", "-q", "-p", script], check=True, cwd=ROOT)
        with open(stat) as f:
            s = json.load(f)
    design = s["design"]
    cells = design["num_cells_by_type"]
    ffs = sum(n for t, n in cells.items() if "DFF" in t.upper())
    out = {"variant": args.variant, "top": top,
           "yosys": subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip(),
           "cells": design["num_cells"], "flip_flops": ffs, "logic_cells": design["num_cells"] - ffs,
           "by_type": dict(sorted(cells.items()))}
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump(out, f, indent=1)
        f.write("\n")
    print(f"{args.variant}: {out['cells']} cells = {ffs} flip-flops + {out['logic_cells']} logic -> {args.out}")


if __name__ == "__main__":
    main()
