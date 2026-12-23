# Selective hardening of an open-source RISC-V core against single-event upsets: a reproducible, workload-by-workload study

Boniface Mundia (github.com/BonnieMundia)

DRAFT. Every result comes from a file in this repository: tables and figures are generated, and
`make paper-check` recomputes the numbers in the text. Rates have 95% Wilson intervals.

## Abstract
Radiation can flip a stored bit in a processor (a single-event upset), and tripling the whole
core is an effective but expensive defence. We measure, entirely with open-source tools and in
simulation, which flip-flops of PicoRV32 (RV32I) cause failures on five small workloads, and
compare five protected variants on failures removed and on SkyWater 130 nm area and power. Control
state and the program counter are the most vulnerable bits per upset (64% and 47% of flips cause
a failure), but the register file, 63% of the bits, dominates per chip, and its failure rate
changes with the program from 15% to 43%. In 230,496 further injections, SEC-DED on the register
file cuts the expected failures per chip to 0.17 [0.14, 0.22] (matrix multiply) and 0.18 [0.14,
0.22] (attitude filter) of the unprotected core for +18% cell area; adding TMR of the PC and
control state cuts them to 0.09 [0.06, 0.12] and 0.07 [0.05, 0.10] for +28%. On
quicksort, where the register file fails less often, the same variant leaves 0.16 [0.13, 0.19], so
the benefit depends on the program. TMR of the PC and control state alone gives no measurable gain. Full TMR showed no failure in 38,416 injections, at
2.95× the area. The practical lesson is to rank units by failure rate times size, on the intended
workload, before choosing what to protect.

## 1. Introduction

A single-event upset (SEU) flips one stored bit when a charged particle strikes a flip-flop or
memory cell. Nothing is damaged, but the stored value is wrong until it is overwritten. Small
processors in satellites, high-altitude systems and safety-critical controllers must survive
such upsets, and the classic fix, triple modular redundancy (TMR) [19] of the whole core, roughly
triples the hardware. *Selective* hardening protects only the parts that cause most failures.
Which parts those are depends on the design and, as we show, on the program it runs.

We ask three questions about PicoRV32, a small open-source RISC-V core, configured as plain
RV32I:

- **RQ1** Where does it break? The probability that one upset causes a failure, per unit
  (register file, program counter, control state, decoder, ALU/operand registers, memory
  interface, counters), and how it changes between five workloads.
- **RQ2** What fixes it cheaply? Five protected variants (register-file parity, register-file
  SEC-DED, TMR of the PC and control state, both, and full TMR) compared on failures removed
  and on hardware cost.
- **RQ3** How many injections are enough? A 1,068-run estimate against a 20,000-run estimate.

Everything is simulation with open-source tools (Verilator, Yosys, cocotb, LibreLane on the
SkyWater 130 nm PDK), and the whole study is reproducible from the repository with `make`.

## 2. Related work

**Not every upset matters.** Mukherjee et al. [1] defined the architectural vulnerability factor, the
probability that a fault in a structure leads to an error, and expressed a structure's error rate as its
raw upset rate times that factor. Our failure weight (failure rate × fault sites) is the same idea with
the raw rate assumed equal for every bit. Wang et al. [2] found by fault injection that estimating this
factor analytically overstates vulnerability, and Cho et al. [3] showed that injecting errors at levels
above the flip-flop can be inaccurate. We therefore inject into flip-flops. Leveugle et al. [4] showed
how many injections a given error margin needs; we use their formula.

**Selective hardening is well established.** Maniatakos and Makris [5] ranked the control-state elements
of an Alpha-like processor's scheduler by susceptibility under a workload, at register-transfer level, to
decide which to harden. CLEAR [6] explored 586 combinations of protection techniques across design
layers and found, among other results, that application-aware hardening of selected circuits alone is
cost-effective. Gutierrez et al. [7] protected the most susceptible part of a circuit's workload with
partial TMR. Our study does not introduce selective hardening; it measures it on one small open core,
unit by unit.

**Register files.** Memik et al. [8] argued that register files had been neglected although errors in them
spread quickly. Ramos et al. [9] protected the register file of a RISC-V soft processor on an FPGA with
parity and existing copies, for much less than TMR. I-COR [10] repairs registers with extra instructions on
the Ibex core, and reports that conventional ECC costs 15.3–20.5% in timing. Our layouts do not measure
that timing cost (Section 3.7), so it should be kept in mind when reading our area results.

**Fault-tolerant RISC-V.** Santos et al. [11] presented a low-cost fault-tolerant RISC-V processor for
space. Trikarenos [12] is a fabricated 28 nm chip with three cores in lockstep and ECC memory, tested under
neutrons and protons. Wilson et al. [13] measured up to 75× better reliability for TMR soft processors under
neutrons, at up to 4.8× the resources. Closest to our H5, Zanone and Saotome [14] triplicated PicoRV32
for use on FPGAs and tested it by fault injection in simulation. Dijks et al. [15] irradiated eight configurations of a
RISC-V softcore with protons on four workloads: silent data corruption varied up to about 9 times between
workloads, and memory was the dominant source of errors. That supports measuring on the intended workload,
and it marks the limit of our study, which assumes the RAM is already protected and looks only at what
remains inside the core.

**What this study adds.** For one small open core, it combines (i) failure rates per unit with
confidence intervals, (ii) partial and full protection compared on the same core, workloads and metric, with
the cost taken from finished SKY130 layouts, (iii) predictions committed before each campaign and reported
whether or not they held, and (iv) a flow that uses only open-source tools and can be rerun. The individual
techniques are not new.

## 3. Method

### 3.1 System under test
PicoRV32 [20] (upstream commit ef203c2b, unmodified, ISC licence) in a minimal SoC: 64 KB RAM, an
output port and a done port (`platform/rtl/soc/soc.v`). Configuration: RV32I without
compressed instructions, multiply/divide, interrupts or co-processor interface; 64-bit cycle
and instruction counters enabled; misaligned and illegal instructions trap; dual-port
32-register file without reset. All configuration choices are logged with dates in
`studies/seu/docs/decisions.md`.

### 3.2 Workloads
Five C programs compiled for RV32I (GCC 16.1, `-O2`), each checked against an independent
Python reference and run for 10k–200k cycles: W1 integer matrix multiply (147,409 cycles),
W2 quicksort (33,800), W3 CRC-32 (119,032), W4 fixed-point attitude filter (192,392), W5
ADS-B CRC-24 (150,997). The RTL matches a separate Python RV32I instruction-set simulator
instruction by instruction on all five and on a test of all 37 RV32I instructions (cocotb
lockstep: program counter of every executed instruction, every register write, every store).

### 3.3 Fault model and injection
One bit flip per run, in a flip-flop of the core or a register-file bit, at a uniformly random
clock cycle of the fault-free run. The RAM is assumed ECC-protected and is never a target;
multi-bit upsets and transients in logic (SETs) are out of scope. Fault targets are the
flip-flops that survive Yosys synthesis (a Verilog `reg` is not always a flip-flop), sorted into
the seven units by a descriptor that must place every bit in exactly one unit or exclude it with
a reason (`studies/seu/targets/`). H0 has 1,567 fault sites. Injection uses Verilator's VPI: the
simulation stops at cycle *t*, inverts the bit, and continues
(`platform/fi/inject.cpp`). A run ends when the program writes the done port, traps, or
reaches twice the fault-free cycle count.

### 3.4 Outcomes
Compared with the fault-free run: **masked** (same outputs), **SDC** (silent data corruption:
finishes with wrong outputs), **crash** (trap), **hang** (no finish within 2× the golden cycles),
and **detected** (a hardened variant's checker fired; the run stops, as a real system would
trap or restart). Failure = SDC + crash + hang.

### 3.5 Sampling and statistics
Statistical fault injection [4]: per cell, sites and cycles are drawn
uniformly with a cell-specific seed. 1,068 runs give ±3% at 95% confidence in the worst case,
2,401 give ±2%. Every rate has a 95% Wilson score interval [16, 17]; workload effects use a chi-square
test per unit with a Bonferroni limit (0.05/7). Hypotheses were written and committed before
each campaign (`studies/seu/docs/hypotheses.md`), including a note of what had been seen before.

### 3.6 Hardened variants
The upstream core file is never edited. H1–H4 are generated copies (`make_core.py`, exact text
edits that must each match once). H1 stores one parity bit per register (33 flip-flops per
word); H2 stores a (39,32) extended Hamming code [18] (SEC-DED; corrects one flipped bit on every
read, no scrubbing). Both use PicoRV32's external register-file hook, with the check gated so
that it fires only when the core actually uses a value: PicoRV32 reads two registers every
cycle whatever the instruction, and an ungated check would flag upsets in values that are never
used. The gating rule is verified in every fault-free simulation against the core's own debug
flags. H3 triplicates the 84 PC and control-state flip-flops with bitwise majority voting; a
bad copy is repaired at the register's next write. H4 = H2 + H3. H5 runs three unmodified
cores in lockstep with a majority voter on every output. All five give exactly the fault-free
outputs **and cycle counts** of H0 on all workloads, and pass the lockstep test.

Two synthesis pitfalls had to be fixed for the redundancy to exist in hardware: Yosys merged
the identical TMR flip-flops back into one (we mark them `keep` after elaboration), and it
removed the parity checker whose output went nowhere (the error flag is now a core output).

### 3.7 Cost
Yosys generic synthesis of the core alone (cells and flip-flops), and SKY130 layout with
LibreLane 3.0.17 [21] (sky130_fd_sc_hd): our own Yosys run maps the core to standard cells with the
`keep` rule; LibreLane then floorplans (40% target utilisation), places, builds the clock tree,
routes and checks the layout, all at a 25 ns clock (40 MHz). We report placed cell area without
filler, power at the typical corner (25 °C, 1.80 V) with the tool's default switching activity, and
setup slack. We do not report a maximum clock: the worst path of H0–H4 ends at a pin and
contains an assumed 5 ns pin delay, and once the 25 ns target is met the tools stop optimising.

## 4. Results

### 4.1 RQ1: where the core breaks (E1, 37,380 runs)
<!-- table 1 -->
**Table 1.** E1 (H0): failure rate per upset, % [95% Wilson], 1,068 runs per cell

| unit (bits) | W1 | W2 | W3 | W4 | W5 | all | p (workload) |
|---|---|---|---|---|---|---|---|
| control (20) | 58.8 [55.8, 61.7] | 58.7 [55.7, 61.6] | 69.7 [66.8, 72.3] | 67.9 [65.0, 70.6] | 66.0 [63.1, 68.8] | 64.2 [62.9, 65.5] | 5.1e-10 |
| pc (62) | 46.3 [43.4, 49.3] | 47.0 [44.0, 50.0] | 48.0 [45.0, 51.0] | 47.7 [44.7, 50.7] | 44.8 [41.8, 47.8] | 46.8 [45.4, 48.1] | 0.58 |
| regfile (992) | 41.5 [38.6, 44.5] | 15.2 [13.1, 17.4] | 17.0 [14.9, 19.4] | 43.2 [40.2, 46.2] | 32.9 [30.1, 35.7] | 29.9 [28.7, 31.2] | 5.4e-76 |
| memif (107) | 13.4 [11.5, 15.6] | 12.5 [10.6, 14.6] | 17.1 [15.0, 19.5] | 14.7 [12.7, 17.0] | 11.9 [10.1, 14.0] | 13.9 [13.0, 14.9] | 0.0036 |
| decoder (125) | 13.1 [11.2, 15.3] | 13.3 [11.4, 15.5] | 15.7 [13.7, 18.0] | 14.0 [12.1, 16.3] | 11.4 [9.7, 13.5] | 13.5 [12.6, 14.5] | 0.063 |
| alu (133) | 10.0 [8.4, 12.0] | 12.4 [10.5, 14.5] | 14.7 [12.7, 17.0] | 13.2 [11.3, 15.4] | 11.1 [9.4, 13.2] | 12.3 [11.4, 13.2] | 0.011 |
| counters (128) | 0.0 [0.0, 0.4] | 0.0 [0.0, 0.4] | 0.0 [0.0, 0.4] | 0.0 [0.0, 0.4] | 0.0 [0.0, 0.4] | 0.0 [0.0, 0.1] | n/a |

`p (workload)`: chi-square across the 5 workloads (Bonferroni limit 0.05/7 = 0.0071).

<!-- end table 1 -->

![Figure 1](figures/fig1_e1_unit_rates.png)

**Figure 1.** E1: failure rate per upset for each unit (H0), with 95% intervals.

![Figure 2](figures/fig2_e1_per_flip_vs_per_chip.png)

**Figure 2.** E1: the same units ranked per flipped bit and by their share of a chip's failures.

Table 1 and Figures 1–2 give the result. Per upset, the most vulnerable unit is the control state (64.2% [62.9,
65.5] of flips cause a failure, all workloads together), then the PC (46.8% [45.4, 48.1]) and the
register file (29.9% [28.7, 31.2]). The memory interface, decoder and ALU registers lie between 12%
and 14%. The 128 cycle and instruction counter bits never caused a failure, because no workload
reads them.

The workload matters most where most of the bits are. The register-file rate ranges from 15.2%
[13.1, 17.4] on W2 (quicksort) to 43.2% [40.2, 46.2] on W4 (attitude filter). The effect is also
significant after Bonferroni correction for the control state and the memory interface, but not
for the PC, decoder or ALU registers (Table 1).

Weighting each unit by its size changes the ranking (Figure 2). The register file holds 992 of the
1,567 fault sites and is the largest contributor to failures on every workload; the PC and control
state together have 82 sites.

### 4.2 RQ2: selective against full hardening (E2, 230,496 runs; E5, 19,208 runs)
<!-- table 2 -->
**Table 2.** E2: one upset anywhere in the core (`chip` cell, 2,401 runs per cell)

| variant | fault sites | W1 chip failure % | W1 weight vs H0 | W4 chip failure % | W4 weight vs H0 | Yosys cells | flip-flops | SKY130 cell area µm² | power mW | setup slack at 25 ns, tt / ss (ns) |
|---|---|---|---|---|---|---|---|---|---|---|
| H0 none | 1,567 | 31.3 [29.5, 33.2] | 1.000 [0.888, 1.126] | 34.1 [32.2, 36.0] | 1.000 [0.895, 1.118] | 9,230 (1.00×) | 1,565 | 97,433 (1.00×) | 5.82 (1.00×) | +11.83 / -1.34 |
| H1 regfile parity | 1,598 | 4.0 [3.3, 4.9] | 0.132 [0.102, 0.170] | 5.7 [4.8, 6.7] | 0.170 [0.136, 0.211] | 9,732 (1.05×) | 1,596 | 101,345 (1.04×) | 6.78 (1.17×) | +7.46 / -3.09 |
| H2 regfile SEC-DED | 1,784 | 4.7 [4.0, 5.7] | 0.173 [0.136, 0.219] | 5.3 [4.5, 6.3] | 0.178 [0.142, 0.223] | 11,368 (1.23×) | 1,782 | 115,165 (1.18×) | 11.19 (1.92×) | +6.86 / -4.72 |
| H3 TMR PC + control | 1,731 | 25.4 [23.7, 27.2] | 0.899 [0.791, 1.021] | 29.0 [27.2, 30.8] | 0.940 [0.835, 1.058] | 9,687 (1.05×) | 1,738 | 106,824 (1.10×) | 6.52 (1.12×) | +8.75 / -0.92 |
| H4 = H2 + H3 | 1,948 | 2.2 [1.7, 2.8] | 0.086 [0.062, 0.119] | 2.0 [1.5, 2.7] | 0.074 [0.053, 0.104] | 11,951 (1.29×) | 1,955 | 124,574 (1.28×) | 10.33 (1.78×) | +6.07 / -5.66 |
| H5 full TMR | 4,704 | 0.0 [0.0, 0.2] | 0.000 [0.000, 0.016] | 0.0 [0.0, 0.2] | 0.000 [0.000, 0.015] | 28,199 (3.06×) | 4,695 | 286,973 (2.95×) | 17.77 (3.06×) | +12.17 / +0.05 |

Weight = failure rate × fault sites (expected failures per unit time if every flip-flop is equally likely to be upset), relative to H0; interval conservative (low/high ends combined). Cost columns relative to H0 in brackets.

<!-- end table 2 -->

<!-- table 3 -->
**Table 3.** E2 per unit: failure rate % [95% Wilson] (detected % in brackets), 2,401 runs per cell

| unit | H0 | H1 | H2 | H3 | H4 | H5 |
|---|---|---|---|---|---|---|
| **W1** | | | | | | |
| control | 60.6 [58.6, 62.5] | 62.2 [60.3, 64.1] | 63.0 [61.0, 64.9] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| pc | 44.2 [42.3, 46.2] | 45.6 [43.7, 47.6] | 45.8 [43.8, 47.8] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| regfile | 40.3 [38.4, 42.3] | 0.0 [0.0, 0.2] (det. 43.9) | 0.0 [0.0, 0.2] | 41.8 [39.8, 43.8] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| memif | 13.7 [12.4, 15.1] | 13.1 [11.8, 14.5] | 13.5 [12.2, 15.0] | 11.8 [10.6, 13.1] | 12.6 [11.4, 14.0] | 0.0 [0.0, 0.2] |
| decoder | 10.5 [9.4, 11.8] | 9.9 [8.8, 11.2] | 10.6 [9.5, 11.9] | 9.9 [8.7, 11.1] | 10.6 [9.4, 11.9] | 0.0 [0.0, 0.2] |
| alu | 11.0 [9.8, 12.3] | 10.7 [9.6, 12.0] | 10.4 [9.2, 11.7] | 8.8 [7.7, 10.0] | 10.0 [8.9, 11.3] | 0.0 [0.0, 0.2] |
| counters | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| **W4** | | | | | | |
| control | 66.9 [65.0, 68.7] | 66.8 [64.9, 68.6] | 67.8 [65.9, 69.6] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| pc | 46.4 [44.5, 48.4] | 47.7 [45.7, 49.7] | 48.1 [46.2, 50.1] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| regfile | 43.0 [41.0, 45.0] | 0.0 [0.0, 0.2] (det. 57.4) | 0.0 [0.0, 0.2] | 42.5 [40.6, 44.5] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |
| memif | 15.1 [13.7, 16.6] | 15.5 [14.1, 17.0] | 15.1 [13.7, 16.6] | 15.8 [14.4, 17.3] | 16.6 [15.1, 18.1] | 0.0 [0.0, 0.2] |
| decoder | 13.0 [11.7, 14.4] | 11.7 [10.5, 13.1] | 12.5 [11.2, 13.8] | 13.1 [11.8, 14.5] | 13.7 [12.4, 15.1] | 0.0 [0.0, 0.2] |
| alu | 13.7 [12.4, 15.2] | 12.6 [11.4, 14.0] | 14.6 [13.3, 16.1] | 14.2 [12.9, 15.7] | 13.5 [12.2, 14.9] | 0.0 [0.0, 0.2] |
| counters | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] | 0.0 [0.0, 0.2] |

<!-- end table 3 -->

![Figure 3](figures/fig3_e2_cost_benefit.png)

**Figure 3.** E2: failure weight left, against cell area, both relative to H0. Intervals are conservative.

![Figure 4](figures/fig4_e2_outcomes.png)

**Figure 4.** E2: what one upset anywhere in the core does, per variant (2,401 runs per bar).

Tables 2–3 and Figures 3–4 give the result. Each protection does its own job completely within this fault model: no
flip in a protected unit caused a failure in any of the 2,401-run cells (upper limit 0.16% per cell).
Unprotected units kept H0's rates.

Per chip the variants differ widely. We compare failure weight, the failure rate of an upset anywhere
in the core times the number of fault sites, relative to H0 (conservative 95% intervals):

- **Register-file protection removes most failures.** H1 (parity) leaves 0.13 [0.10, 0.17] on W1
  and 0.17 [0.14, 0.21] on W4, for +4% cell area; H2 (SEC-DED) leaves 0.17 [0.14, 0.22] and 0.18
  [0.14, 0.22], for +18%. The two are not separated in failures, but differ in what the user sees:
  H1 stops the program on 28% (W1) and 37% (W4) of all upsets and needs a restart mechanism; H2
  corrects silently.
- **Protecting the most vulnerable bits alone does not measurably help.** H3 (TMR on PC and control
  state) leaves 0.90 [0.79, 1.02] on W1 and 0.94 [0.84, 1.06] on W4, for +10% area. We had predicted
  a separable gain (P7); it was not supported. Those units have the highest rates per flip but only
  about 8% of H0's failure weight on these workloads.
- **Together they work.** H4 (= H2 + H3) leaves 0.09 [0.06, 0.12] and 0.07 [0.05, 0.10], for +28%
  area. The remaining failures come from the unprotected decoder, ALU and memory-interface registers.
- **Full TMR** (H5) had no failure in 38,416 injections (at most 0.016 of H0's weight), at 2.95× the
  area and 3.06× the estimated power.

<!-- table 5 -->
**Table 5.** H4 against H0 on three workloads (`chip` cell)

| workload | runs per variant | H0 weight | H4 weight | H4 / H0 |
|---|---|---|---|---|
| W1 (E2) | 2,401 | 490.1 [461.6, 519.6] | 42.2 [32.2, 55.1] | 0.086 [0.062, 0.119] |
| W4 (E2) | 2,401 | 533.9 [504.6, 563.9] | 39.8 [30.1, 52.4] | 0.074 [0.053, 0.104] |
| W2 (E5) | 9,604 | 253.4 [242.1, 265.1] | 40.4 [35.2, 46.3] | 0.159 [0.133, 0.191] |

<!-- end table 5 -->

**Does it hold on another program?** W1 and W4 are the workloads on which the register file fails most
often, which favours H2 and H4. We therefore predicted from E1's per-unit rates, and then measured, H4 on
W2 (quicksort; E5, Table 5, 9,604 runs per variant). H4 leaves 0.16 [0.13, 0.19] of H0's failure weight
there, more than on W1 or W4, as predicted (calculated value 0.195). The absolute weight it leaves is
similar on all three (40 to 42 fault-site equivalents); what differs is how much the unprotected core had
to lose. One consistency check failed as committed: H0's chip rate on W2, 16.17% [15.45, 16.92], excludes
the 15.2% calculated from E1. That rule ignored E1's own uncertainty (about ±1.4 points); with it, the
two agree.

All six layouts pass design-rule, layout-versus-schematic and antenna checks. All meet 40 MHz at the
typical corner. At the slow corner (100 °C, 1.60 V) H0–H4 miss it and H5 meets it by only 0.05 ns, a
difference we do not interpret (Section 3.7). Estimated power rises
to 1.92× for H2 and 1.78× for H4, more than their area; the ECC logic is made of XOR gates, whose
activity a default-activity estimate captures poorly, so we treat these power figures as indicative.

### 4.3 RQ3: sample size (E3, 20,000 runs)
<!-- table 4 -->
**Table 4.** E3: PC unit on W2, 1,068 vs 20,000 runs

| campaign | runs | failure % [95% Wilson] | half-width | runs per PC bit (median) |
|---|---|---|---|---|
| E1 | 1,068 | 47.0 [44.0, 50.0] | ±2.99 | 17 |
| E3 | 20,000 | 45.7 [45.0, 46.4] | ±0.69 | 322 |

Across the 62 PC bits (E3): chi-square = 12753, dof 61, p < 1e-300.

<!-- end table 4 -->

![Figure 5](figures/fig5_e3_pc_bits.png)

**Figure 5.** E3: failure rate of each PC bit on W2, with 95% intervals.

Table 4 and Figure 5 give the result. For the PC unit on W2, 20,000 runs give 45.73% [45.05, 46.43], inside the
1,068-run estimate of 47.0% [44.0, 50.0]. The small campaign was enough to
separate the most vulnerable units (control, PC and register file, Table 1), not to rank the three
similar ones below them; the large one narrows the half-width from 2.99 to 0.69 points.

What the extra runs buy is resolution inside the unit. The 62 bits differ strongly (chi-square 12,753,
61 degrees of freedom). Flips in `reg_next_pc`, from which the next fetch address is computed, fail
about 91% of the time in bits 9 and up and 58% in bits 2–8; W2 is 496 bytes long, so only the lower
bits can still point inside the program. Flips in `reg_pc`, which only some instructions read, fail
about 6% of the time, except bit 1 (60%), which the core's alignment check examines. We had also
predicted that most per-bit intervals of the small campaign would be wider than ±15 points; only 23 of
62 were (Q3, not supported), because Wilson intervals are narrow near 0% and 100%.

### 4.4 Check on the finished layouts
All campaigns flip bits in the RTL, but a chip is built from the placed and routed netlist. To see whether that
matters, we replayed a random sample of the E2 and E5 whole-chip injections on the six finished SKY130 netlists:
620 per variant, on W1 (H1, H2, H3, H5) or W2 (H0, H4), each with the same bit, cycle and program. A
separate simulator evaluates every gate once per clock cycle, without gate delays (`make explorer-test`). Without
faults it gives the RTL's outputs and cycle counts in all 30 combinations of variant and workload.
Registers were matched to netlist flip-flops by name, and the match was checked against RTL waveforms.

Of the 3,720 sampled injections, 5 aim at a bit with no flip-flop of its own in the netlist. Of the other 3,715,
3,699 end with the same outcome: 99.6% [99.3, 99.7]. Most upsets are harmless, which makes agreement easy, so
the failures are the harder test. Of the 323 injections that fail in the RTL, 318 also fail on the
netlist (98.5% [96.4, 99.3]), and 312 fail in the same way (96.6% [94.0, 98.1]). Another 5 fail only on the
netlist, so both levels count 323 failures: this sample shows no net shift in the failure rate.

All 16 differences come from flips in control logic: 9 in the state register and 7 in decoder registers. The state
register is one-hot, so any single flip gives a state that the design does not define. PicoRV32 marks its state `case`
as `full_case` and `parallel_case`, which allows synthesis to assume that this never happens: the RTL matches no
branch and all of these runs hang, while the gates may do something else. This was a check made after the
campaigns, without a hypothesis written in advance, and it does not cover W3–W5 or timing.

## 5. Threats to validity
- **RTL-level injection.** We flip flip-flops of the synthesised design but simulate the RTL. The
  gate-level netlist merges a few more bits (642 vs 647 non-memory flip-flop bits at generic
  gate level) and the SKY130 netlist differs again. On a sample from W1 and W2 the finished netlists gave
  the same outcome in 99.6% of injections (Section 4.4); single flips in the state register can end differently.
- **Equal upset rate per bit.** The per-chip comparison assumes every flip-flop and register-file
  bit is equally likely to be upset. Real register files are often custom cells with different
  sensitivity.
- **Single upsets only.** No multi-bit upsets, no SETs in logic. TMR voters and ECC decoders are
  pure logic, so they are never hit in this model; H5 has no resynchronisation, so two upsets in
  different cores could defeat it.
- **Hypotheses not fully blind.** A few hand-picked flips and a smoke campaign were seen before
  E1's hypotheses; E1 results and the variant tests were seen before E2's.
- **Five small workloads** with no operating system, interrupts or caches.
- **Estimated cost.** One layout per variant, one clock target, default switching activity. Small
  area differences include placement noise, and speed was not ranked.
- **Few workloads per variant.** All variants were compared on W1 and W4 only; H0 and H4 also on W2. The
  benefit on W3 and W5 is not measured.

## 6. Conclusion
On this core, choosing what to protect by failure rate per flip would have picked the wrong unit. The
control state and PC fail most often when hit, but protecting them alone gave no measurable benefit;
the register file fails less often per flip but is most of the target. SEC-DED on the register file
plus TMR on the PC and control state removed about 91% (W1), 93% (W4) and 84% (W2) of the
expected failures per chip for +28% cell area, against 2.95× for full TMR, which removes the rest. Because the
register-file rate changed almost threefold between programs, the measurement should be repeated on
the workload the processor will actually run. The next steps are to extend protection to the decoder,
ALU and memory-interface registers, to estimate power from workload traces, and to compare maximum
clock rates at a tight timing target.

## References
1. S. S. Mukherjee, C. T. Weaver, J. Emer, S. K. Reinhardt, T. Austin, "A systematic methodology to compute
   the architectural vulnerability factors for a high-performance microprocessor", MICRO-36, 2003,
   pp. 29–40. doi:10.1109/MICRO.2003.1253181
2. N. J. Wang, A. Mahesri, S. J. Patel, "Examining ACE analysis reliability estimates using
   fault-injection", ISCA 2007, pp. 460–469. doi:10.1145/1250662.1250719
3. H. Cho, S. Mirkhani, C.-Y. Cher, J. A. Abraham, S. Mitra, "Quantitative evaluation of soft error
   injection techniques for robust system design", DAC 2013. doi:10.1145/2463209.2488859
4. R. Leveugle, A. Calvez, P. Maistri, P. Vanhauwaert, "Statistical fault injection: quantified error and
   confidence", DATE 2009, pp. 502–506. doi:10.1109/DATE.2009.5090716
5. M. Maniatakos, Y. Makris, "Workload-driven selective hardening of control state elements in modern
   microprocessors", IEEE VLSI Test Symposium 2010, pp. 159–164. doi:10.1109/VTS.2010.5469589
6. E. Cheng et al., "Tolerating soft errors in processor cores using CLEAR (Cross-Layer Exploration for
   Architecting Resilience)", IEEE Trans. CAD 37, 2018, pp. 1839–1852. doi:10.1109/TCAD.2017.2752705
7. M. D. Gutierrez, V. Tenentes, D. Rossi, T. J. Kazmierski, "Susceptible workload evaluation and protection
   using selective fault tolerance", J. Electronic Testing 33, 2017, pp. 463–477.
   doi:10.1007/s10836-017-5668-7
8. G. Memik, M. T. Kandemir, O. Ozturk, "Increasing register file immunity to transient errors", DATE 2005,
   pp. 586–591. doi:10.1109/DATE.2005.181
9. A. Ramos, A. Ullah, P. Reviriego, J. A. Maestro, "Efficient protection of the register file in
   soft-processors implemented on Xilinx FPGAs", IEEE Trans. Computers 67, 2018, pp. 299–304.
   doi:10.1109/TC.2017.2737996
10. Z. Cao, Y. Yang, Q. Wang, "I-COR: Instruction-level fault tolerance for register file in 3-stage pipeline
    RISC-V processors", ACM Trans. Embedded Computing Systems 25, 2026. doi:10.1145/3787103
11. D. A. Santos, L. M. Luza, C. A. Zeferino, L. Dilillo, D. R. Melo, "A low-cost fault-tolerant RISC-V
    processor for space systems", DTIS 2020. doi:10.1109/DTIS48698.2020.9081185
12. M. Rogenmoser et al., "Trikarenos: Design and experimental characterization of a fault-tolerant 28-nm
    RISC-V-based SoC", IEEE Trans. Nuclear Science 72, 2025, pp. 2783–2792. doi:10.1109/TNS.2025.3564739
13. A. E. Wilson, M. Wirthlin, N. G. Baker, "Neutron radiation testing of RISC-V TMR soft processors on
    SRAM-based FPGAs", IEEE Trans. Nuclear Science 70, 2023, pp. 603–610. doi:10.1109/TNS.2023.3235582
14. R. Zanone, O. Saotome, "Design and evaluation of a TMR-protected PicoRV32 soft processor", Smart
    Innovation, Systems and Technologies (Springer), 2026, pp. 80–88. doi:10.1007/978-3-032-24262-4_9
15. J. Dijks, S. De Jong, G. K. Rauwerda, I. Akay, A. Menicucci, "Workload-dependent soft-error response of
    RISC-V softcore fault-tolerance schemes on a PolarFire FPGA under proton irradiation", IEEE Trans.
    Nuclear Science, 2026 (early access). doi:10.1109/TNS.2026.3760145
16. E. B. Wilson, "Probable inference, the law of succession, and statistical inference", JASA 1927.
    doi:10.1080/01621459.1927.10502953
17. L. D. Brown, T. T. Cai, A. DasGupta, "Interval estimation for a binomial proportion", Statistical Science,
    2001. doi:10.1214/ss/1009213286
18. R. W. Hamming, "Error detecting and error correcting codes", Bell System Technical Journal 29(2), 1950.
    doi:10.1002/j.1538-7305.1950.tb00463.x
19. R. E. Lyons, W. Vanderkulk, "The use of triple-modular redundancy to improve computer reliability", IBM J.
    Res. Dev. 1962. doi:10.1147/rd.62.0200
20. C. Wolf, PicoRV32, https://github.com/YosysHQ/picorv32
21. LibreLane, https://github.com/librelane/librelane
