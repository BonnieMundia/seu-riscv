#!/usr/bin/env python3
"""Map one core variant to SKY130 standard cells, then hand the netlist to LibreLane.

    sky130.py --variant h3 --pdk-root ~/.ciel <rtl files...>          # synthesis + config
    sky130.py --variant h3 --pdk-root ~/.ciel --run <rtl files...>    # ... and run LibreLane

Why our own synthesis step first (docs/learning/phase7.md): LibreLane's Yosys script would merge
the three identical flip-flops of every TMR group back into one (opt_merge), which is exactly
what happened in our first H3 flip-flop list. So we synthesise with the same `keep` rule as
list_ffs.py / cells.py, map to sky130_fd_sc_hd cells, and give LibreLane that gate netlist.
Yosys never merges library cells it does not know (opt_merge works on its built-in cell types
only), so LibreLane keeps every flip-flop we pass it. LibreLane then does floorplan, placement,
clock tree, routing, static timing (OpenSTA) and power.

Outputs in build/seu/synth/<variant>/: netlist.v, area.json (Yosys `stat -liberty`: cell area
before placement), config.json (LibreLane). LibreLane's own run directory goes in runs/.
"""
import argparse
import json
import os
import re
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.dirname(__file__))
from cells import soc_core_params  # noqa: E402

PDK_HASH = "8afc8346a57fe1ab7934ba5a6056ea8b43078e71"   # librelane 3.0.17 pdk_hashes.yaml (sky130)
SCL = "sky130_fd_sc_hd"
LIB_CORNER = "tt_025C_1v80"                              # typical corner, 25 C, 1.8 V
CLOCK_PERIOD_NS = 25.0                                   # 40 MHz target; fmax is read from STA


def value(v):
    m = re.fullmatch(r"\d*'h([0-9a-fA-F_]+)", v.strip())
    return str(int(m.group(1).replace("_", ""), 16)) if m else v.strip()


def liberty(pdk_root):
    path = os.path.join(pdk_root, "ciel", "sky130", "versions", PDK_HASH, "sky130A", "libs.ref",
                        SCL, "lib", f"{SCL}__{LIB_CORNER}.lib")
    if not os.path.exists(path):
        sys.exit(f"liberty file not found: {path}\n(LibreLane downloads the PDK on its first run)")
    return path


def synthesise(variant, files, lib, out):
    top = "seu_tmr_core" if variant == "h5" else "picorv32"
    chparam = " ".join(f"-set {k} {value(v)}" for k, v in soc_core_params().items())
    rtl = [f for f in files if not f.endswith("soc.v")]
    area = os.path.join(out, "stat.json")
    script = "; ".join([
        f"read_verilog {' '.join(rtl)}", f"chparam {chparam} {top}",
        f"hierarchy -top {top}", "proc", "flatten",
        "setattr -set keep 1 w:* a:keep %i %ci1 c:* %i",           # keep TMR flip-flops apart
        f"synth -top {top}",
        f"dfflibmap -liberty {lib}", f"abc -liberty {lib}",
        "opt_clean -purge",
        f"hilomap -singleton -hicell {SCL}__conb_1 HI -locell {SCL}__conb_1 LO",
        "setundef -zero", "splitnets", "opt_clean -purge",
        f"write_verilog -noattr -noexpr -nohex -nodec {os.path.join(out, 'netlist.v')}",
        f"tee -q -o {area} stat -json -liberty {lib} -top {top}",
    ])
    subprocess.run(["yosys", "-q", "-p", script], check=True, cwd=ROOT)
    with open(area) as f:
        s = json.load(f)["design"]
    cells = s["num_cells_by_type"]
    res = {"variant": variant, "top": top, "liberty": os.path.basename(lib),
           "cell_area_um2": s.get("area"), "cells": s["num_cells"],
           "flip_flops": sum(n for t, n in cells.items() if "df" in t.lower())}
    with open(os.path.join(out, "area.json"), "w") as f:
        json.dump(res, f, indent=1)
    return top, res


def config(variant, top, out):
    cfg = {
        "DESIGN_NAME": top,
        "VERILOG_FILES": ["dir::netlist.v"],
        "CLOCK_PORT": "clk",
        "CLOCK_PERIOD": CLOCK_PERIOD_NS,   # LibreLane's default SDC: this clock, default I/O delays
        "FP_CORE_UTIL": 40,
        "RUN_LINTER": False,               # the input is a gate netlist, not RTL
    }
    with open(os.path.join(out, "config.json"), "w") as f:
        json.dump(cfg, f, indent=1)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--variant", required=True)
    ap.add_argument("--pdk-root", default=os.path.expanduser("~/.ciel"))
    ap.add_argument("--run", action="store_true", help="run LibreLane after synthesis")
    ap.add_argument("--librelane", default=os.path.expanduser("~/eda/librelane-3.0.17/bin/librelane"))
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()
    out = os.path.join(ROOT, "build/seu/synth", args.variant)
    os.makedirs(out, exist_ok=True)
    top, res = synthesise(args.variant, args.files, liberty(args.pdk_root), out)
    config(args.variant, top, out)
    print(f"{args.variant}: {res['cells']} cells, {res['flip_flops']} flip-flops, "
          f"cell area {res['cell_area_um2']:.0f} um2 -> {os.path.relpath(out, ROOT)}")
    if args.run:
        subprocess.run([args.librelane, "--pdk-root", args.pdk_root, "--manual-pdk",
                        "--pdk", "sky130A", "--scl", SCL, os.path.join(out, "config.json")],
                       check=True, cwd=out)


if __name__ == "__main__":
    main()
