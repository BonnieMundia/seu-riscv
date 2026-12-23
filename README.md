# seu-riscv

**Selective hardening of an open-source RISC-V core against single-event upsets: a
reproducible, workload-by-workload study.**

This project measures which parts of a small RISC-V CPU (PicoRV32, configured as plain
RV32I) fail most often when a single stored bit is flipped by radiation (a single-event
upset, SEU), across five small workloads (matrix multiply, quicksort, CRC-32, a
fixed-point attitude filter and an ADS-B CRC-24 check). It then compares selective
protections (register-file parity, SEC-DED ECC, partial TMR) with full TMR in terms of
reliability gained against area and estimated power on SkyWater 130 nm. Everything
is simulation only, built with open-source tools (Verilator, Yosys, LibreLane, cocotb).

## Status
All four gates are signed off: baseline campaign, hardened variants, comparison campaign, SKY130
layouts, demo and paper draft (`studies/seu/paper/paper.md`, not yet submitted or peer reviewed).

## Main results (simulation; 95% intervals in the paper and `studies/seu/paper/tables.md`)
- The control state and program counter fail most often per flipped bit, but the register file
  causes most failures per chip because it holds 63% of the bits. Its failure rate depends strongly
  on the program (15% to 43%).
- Error correction on the register file plus triplicated PC and control state (H4) removes about
  91–93% of the expected failures on matrix multiply and the attitude filter, and 84% on
  quicksort, where the register file matters less. Triplicating the PC and control
  state alone (H3) gives no measurable gain.
- Full triplication (H5) had no failure in 38,416 injections.

![Failures left against cell area](studies/seu/paper/figures/fig3_e2_cost_benefit.png)

## Try it
```sh
make demo                       # one bit flip, four versions of the CPU, live
make explorer                   # 3D page: the finished chips running in your browser
make board                      # KiCad demonstration board: build, check, export (concept, not manufactured)
make film                       # Blender film: one real bit flip, from the board down to the flip-flop
make gate1                      # golden outputs + instruction-by-instruction check
make fi-test                    # injector and variant tests
make smoke                      # 70 injections, a few seconds
make figures                    # redraw the figures from the stored results
make synth VARIANT=h4           # map a variant to SKY130 cells (add RUN=1 for the full layout)
```
Tool versions and installation: `docs/environment.md`. Walkthroughs in plain language:
`docs/learning/`.

## Layout
A shared, core-agnostic platform plus two studies (details: `docs/platform.md`):

- `platform/`: pinned PicoRV32 (`rtl/picorv32/`, untouched, ISC licence), SoC +
  testbench (`rtl/soc/`), C runtime (`sw/runtime/`), Python RV32I golden model
  (`model/`), tests (`tests/`: golden checks, cocotb lockstep, test programs), fault injector
  (`fi/`), statistics (`stats/`) and synthesis (`synth/`).
- `studies/seu/`: this project's workloads, hardened variants, experiments, analysis,
  results and paper.
- `studies/hdc/`: a second study on hyperdimensional computing (separate branch).
- `docs/`: tool versions (`environment.md`), platform design, learning walkthroughs.

## Raw data
All 307,084 runs: `studies/seu/release/seu-riscv-data-v1.zip` (3.4 MB, CC BY 4.0). Unpack it and run `python3 verify.py`.

## Licence
Code: MIT (`LICENSE`). Paper and figures: CC BY 4.0. PicoRV32 and a few other parts keep their own
licences: see `LICENSES.md`.
