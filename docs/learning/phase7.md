# Phase 7 — E2/E3 results and the SKY130 chip layout (Gate 3)

Plain-language walkthrough of what was added on 19 Dec 2026, why, and how to check it yourself.
All numbers come from files in `studies/seu/results/`; nothing below is typed in by hand
without a file behind it.

## 1. E2 and E3: what the campaigns found

**E2** flipped one random flip-flop bit in 230,496 runs: 6 variants (H0–H5) × 2 workloads
(W1 matmul, W4 attitude) × 8 cells (7 units + "chip") × 2,401 runs. The "chip" cell picks a bit
uniformly from *all* the variant's flip-flops, so it answers "a particle hits this chip
somewhere: what happens?".

Since the variants have different numbers of flip-flops, we compare **failure weight** =
chip failure rate × number of fault sites. A bigger chip is a bigger target, so it gets hit
more often; failure weight counts that. The ratio to H0 says how many failures are left after
hardening (1.0 = no gain, 0 = all gone).

What happened (`studies/seu/results/e2_hypotheses.json`, run `make verdicts`):
- Register-file protection (H1 parity, H2 SEC-DED) removes 82–87% of the failure weight on
  both workloads, because the register file is most of the core's flip-flops and fails ~40%
  of the time when hit.
- TMR on PC + control state alone (H3) does **not** measurably help: ratio 0.90 [0.79, 1.02] on
  W1, 0.94 [0.84, 1.06] on W4. Those 82 fault sites are the most vulnerable per flip (E1), but they are a small
  target (about 8% of H0's failure weight). This is the prediction (P7) that failed, and it is the most interesting result.
- H4 (= H2 + H3) leaves 7–9% of the failure weight; full TMR (H5) leaves 0 failures in 38,416
  runs (upper limit ~1.6% of H0's weight).
- H1 turns failures into **detections** (the run stops with `seu_err`); H2 corrects silently.

**E3** flipped the PC unit on W2 20,000 times. Whole-unit rate 45.73% [45.05, 46.43], inside
E1's interval, and about 4 times narrower (±0.69 against ±2.99 points). Per bit (fig 5) the two
PC registers behave completely differently: flips in `reg_next_pc` bits 9 and up fail about 91%
of the time (bits 2–8: 58%), flips in `reg_pc` only about 5–6%, except bit 1 (60%). The
prediction Q3 half-failed: the bits differ (as predicted), but E1's per-bit intervals were *not*
mostly wider than ±15 points, because rates near 0% or 100% give narrow Wilson intervals even
with 17 runs. The reasoning was wrong; the data is fine.

Why the difference? Read `picorv32.v`:
- The next fetch address is computed **from `reg_next_pc`** (line 1495). A flip there usually
  sends the CPU to a wrong address.
- `reg_pc` (the address of the current instruction) is read only by some instructions:
  `auipc`/jumps (line 1642), branch targets (1806) and the return address (1317). Otherwise the
  flip is overwritten at the next fetch (1526) and nobody notices.
- Bit 1 of `reg_pc` is special: line 1938 checks the alignment of the instruction address, so a
  flip there can trap.

This is a reading of the source that fits the measurement; no separate experiment tested it.

## 2. From Verilog to a chip layout: LibreLane on SKY130

**SKY130** is SkyWater's open 130 nm manufacturing process (PDK = Process Design Kit: the
rules and the library of standard cells — AND gates, flip-flops, buffers — each with known
area, delay and power). **LibreLane** is the open flow that turns our netlist into a layout
(GDS) a fab could build, using Yosys (synthesis), OpenROAD (placement, clock tree, routing,
timing), Magic and KLayout (design-rule check, DRC) and Netgen (layout-vs-schematic, LVS).

`platform/synth/sky130.py` does it in two steps:
1. **Our own Yosys run** maps the core to SKY130 cells *with the `keep` rule* (so the three
   TMR copies are not merged into one — see phase 6) and writes `netlist.v`.
2. **LibreLane** takes that netlist through floorplan → placement → clock tree → routing →
   signoff, at a 25 ns clock (40 MHz target). It writes `runs/<RUN>/final/metrics.json`, and
   `summarise_run()` copies the numbers we need into `studies/seu/results/sky130_<v>.json`.

What the numbers mean:
- `core_area_um2`: area of all placed cells, except filler cells (filler only fills gaps).
- `power_mw`: OpenROAD's estimate at 40 MHz, typical corner, with a *default* switching
  activity (not a real workload). Use it to compare variants, not as an absolute figure; XOR-heavy
  ECC logic is exactly where a default activity guess is least reliable.
- `setup_slack_ns_tt` / `_ss`: time left over on the slowest path at 25 ns, at the typical
  corner (25 °C, 1.80 V) and the slow one (100 °C, 1.60 V). Positive = meets 40 MHz. Every
  variant meets it at the typical corner; at the slow corner **H0–H4 miss it** and H5 passes by
  only 0.05 ns.
- `r2r_mhz`: speed implied by flip-flop-to-flip-flop paths only.
- `signoff`: DRC and LVS error counts. 0 means the layout follows the manufacturing rules
  and matches the netlist.

**Why there is no "fmax" column.** The first version of the script reported 1/(25 − slack) as
fmax and seemed to show H1 and H2 about 25% slower than H0. The timing report (`max.rpt`) showed
that was not real: the slowest path in H0–H4 ends at a chip pin, and includes LibreLane's
assumed 5 ns pin delay. In H1, H2 and H4 the pin is our own `seu_err` output. Flip-flop-to-flip-flop
paths give 76 MHz for H0 and 86 MHz for H1, and parity cannot make a core faster: once the 25 ns
target is met the tools stop optimising, so what is left is placement noise. Ranking the variants
by speed would need runs with a much tighter clock.

**Problem found and fixed.** LibreLane's own smoke test failed: the repair step inserted
4,352 buffers into 37 wires and the design no longer fit (DPL-0038, 286% utilisation).
Reason: `DESIGN_REPAIR_MAX_WIRE_LENGTH` (and two similar variables) default to 0, meant as "no
limit", but the OpenROAD build packaged by nixpkgs reads `-max_wire_length 0.0` literally
("no wire longer than 0 µm") and buffers every net. We set all three to 1,000 µm. Without
this fix no variant would get through placement.

## 3. Do it yourself

1. **Predict, then check H3's ratio.** Before running, predict: if H3 removes all PC/control
   failures, and those units are 82 of 1,567 fault sites (PC 62 at 44%, control 20 at 61% on W1), what fraction of H0's
   chip failure weight can H3 remove at most? Then run
   `python3 -c "import json;r=json.load(open('studies/seu/results/e2_hypotheses.json'));print(r['ratios_all']['h3/w1_matmul'])"`.
   Expected: your bound is about 8%, and the measured ratio is ~0.90 with an interval
   that includes 1.0.
2. **Re-read the LibreLane metrics.** Run
   `python3 platform/synth/sky130.py --variant h0 --metrics-only x` (it only re-reads the
   last run). Expected: area ~97,433 µm², power 5.82 mW, slack tt 11.83 ns / ss −1.34 ns, 0 signoff
   errors.
3. **See why a `reg_pc` flip is usually masked.** `make wave PROG=w2_qsort`, open the VCD and
   watch `reg_next_pc`, `reg_pc` and `cpu_state` for a few instructions. Expected: at each fetch
   `reg_pc` is overwritten with the address that came from `reg_next_pc`.
4. **Break the fix (on a play/ branch).** Delete the three `*_MAX_WIRE_LENGTH` lines from
   `config()`, run `make synth VARIANT=h0 RUN=1`. Expected: failure at
   `OpenROAD.RepairDesignPostGPL` with DPL-0038. Restore with `git restore`.

## 4. Watching a long run

`python3 platform/synth/progress.py h5` draws a live progress bar. It only reads the run's step
folders, and weights each step by how long it took in a finished run (H4), because routing takes
minutes and checks take milliseconds. The percentage is therefore an estimate.

## 5. Sources (checked to exist 19 Dec 2026)

- LibreLane documentation, https://librelane.readthedocs.io/en/latest/ — flow steps and
  configuration variables; the variable definitions themselves are in the installed package,
  `librelane/steps/openroad.py` (`DESIGN_REPAIR_MAX_WIRE_LENGTH`, `CTS_CLK_MAX_WIRE_LENGTH`,
  default 0) and `librelane/scripts/openroad/repair_design.tcl` line 46 (`-max_wire_length`).
- LibreLane source, https://github.com/librelane/librelane (version 3.0.17).
- SkyWater SKY130 PDK documentation, https://skywater-pdk.readthedocs.io/en/main/ — section
  "Libraries", `sky130_fd_sc_hd` (high-density standard cells).
- ciel (PDK version manager), https://github.com/fossi-foundation/ciel.
- OpenROAD documentation, https://openroad.readthedocs.io/en/latest/ (front page checked; the
  resizer page moved, so no deep link).
- Wilson interval near 0/100%: Wilson (1927), doi:10.1080/01621459.1927.10502953 (already in
  the paper's references).
