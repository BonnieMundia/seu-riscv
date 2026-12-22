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
import glob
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
CLOCK_PERIOD_NS = 25.0                                   # 40 MHz target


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
        # LibreLane 3.0.17 defaults these to 0 ("no limit"), but the nixpkgs OpenROAD it runs
        # takes 0 literally and buffers every net to death (smoke test: 4,352 buffers, 286%
        # utilisation, DPL-0038). An explicit 1,000 um limit restores the intended behaviour.
        "DESIGN_REPAIR_MAX_WIRE_LENGTH": 1000,
        "GRT_DESIGN_REPAIR_MAX_WIRE_LENGTH": 1000,
        "CTS_CLK_MAX_WIRE_LENGTH": 1000,
    }
    with open(os.path.join(out, "config.json"), "w") as f:
        json.dump(cfg, f, indent=1)


TT, SS = "nom_tt_025C_1v80", "nom_ss_100C_1v60"


def summarise_run(variant, out, res):
    """Read the newest finished LibreLane run and write studies/seu/results/sky130_<v>.json.

    core_area_um2: placed standard cells (logic, flip-flops, clock tree, repair buffers, taps);
      filler cells excluded.
    r2r_mhz: 1 / (period - worst slack) over flip-flop-to-flip-flop paths only. Paths to pins
      are left out because they contain LibreLane's assumed 5 ns input/output delays, which say
      nothing about the core. It is NOT a maximum clock: the tools stop optimising once the
      period is met, so differences between variants are partly placement noise.
    power_mw: OpenROAD's estimate at the typical corner with default switching activity (no
      workload trace). metrics.json's power__total is another corner's, so power.rpt is read.
    """
    runs = sorted(glob.glob(os.path.join(out, "runs", "*", "final", "metrics.json")))
    if not runs:
        sys.exit(f"no LibreLane run with final/metrics.json under {out}/runs")
    with open(runs[-1]) as f:
        m = json.load(f)
    run = os.path.dirname(os.path.dirname(runs[-1]))
    sta = glob.glob(os.path.join(run, "*-openroad-stapostpnr", TT))
    if len(sta) != 1:
        sys.exit(f"expected one post-layout timing report folder in {run}, found {len(sta)}")
    with open(os.path.join(sta[0], "power.rpt")) as f:
        total = [ln.split() for ln in f if ln.startswith("Total")]
    with open(os.path.join(sta[0], "max.rpt")) as f:
        end = next(ln.split()[1] for ln in f if ln.startswith("Endpoint:"))

    def mhz(corner):
        return 1000.0 / (CLOCK_PERIOD_NS - m[f"timing__setup_r2r__ws__corner:{corner}"])
    rec = {
        "variant": variant,
        "run": os.path.relpath(run, ROOT),
        "clock_period_ns": CLOCK_PERIOD_NS,
        "core_area_um2": m["design__instance__area__stdcell"],
        "die_area_um2": m["design__die__area"],
        "stdcell_count": m["design__instance__count__stdcell"],
        "flip_flops": m["design__instance__count__class:sequential_cell"],
        "yosys_cell_area_um2": res["cell_area_um2"],
        "power_mw": 1000.0 * float(total[0][4]),
        "r2r_mhz": mhz(TT),
        "r2r_mhz_ss": mhz(SS),
        "setup_slack_ns_tt": m[f"timing__setup__ws__corner:{TT}"],
        "setup_slack_ns_ss": m[f"timing__setup__ws__corner:{SS}"],
        "worst_path_end_tt": end,
        "hold_slack_ns_worst_corner": m["timing__hold__ws"],
        "max_slew_violations_tt": m[f"design__max_slew_violation__count__corner:{TT}"],
        "signoff": {k: m[k] for k in ["magic__drc_error__count", "klayout__drc_error__count",
                                     "design__lvs_error__count", "route__drc_errors",
                                     "route__antenna_violation__count"]},
    }
    dst = os.path.join(ROOT, "studies/seu/results", f"sky130_{variant}.json")
    with open(dst, "w") as f:
        json.dump(rec, f, indent=1)
    print(f"{variant}: area {rec['core_area_um2']:.0f} um2, power {rec['power_mw']:.2f} mW, "
          f"slack tt {rec['setup_slack_ns_tt']:.2f} / ss {rec['setup_slack_ns_ss']:.2f} ns "
          f"(ends at {end}), r2r {rec['r2r_mhz']:.1f} MHz, "
          f"signoff errors {sum(rec['signoff'].values())} -> {os.path.relpath(dst, ROOT)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--variant", required=True)
    ap.add_argument("--pdk-root", default=os.path.expanduser("~/.ciel"))
    ap.add_argument("--run", action="store_true", help="run LibreLane after synthesis")
    ap.add_argument("--librelane", default=os.path.expanduser("~/eda/librelane-3.0.17/bin/librelane"))
    ap.add_argument("--metrics-only", action="store_true",
                    help="skip synthesis and LibreLane; re-read the newest run's metrics")
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()
    out = os.path.join(ROOT, "build/seu/synth", args.variant)
    os.makedirs(out, exist_ok=True)
    if args.metrics_only:
        summarise_run(args.variant, out, json.load(open(os.path.join(out, "area.json"))))
        return
    top, res = synthesise(args.variant, args.files, liberty(args.pdk_root), out)
    config(args.variant, top, out)
    print(f"{args.variant}: {res['cells']} cells, {res['flip_flops']} flip-flops, "
          f"cell area {res['cell_area_um2']:.0f} um2 -> {os.path.relpath(out, ROOT)}")
    if args.run:
        subprocess.run([args.librelane, "--pdk-root", args.pdk_root,
                        "--pdk", "sky130A", "--scl", SCL, os.path.join(out, "config.json")],
                       check=True, cwd=out)
        summarise_run(args.variant, out, res)


if __name__ == "__main__":
    main()
