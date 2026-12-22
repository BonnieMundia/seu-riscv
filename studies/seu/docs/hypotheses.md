# Hypotheses for E1 (baseline campaign)

Status: **APPROVED by Boniface, 6 Nov 2026, before E1 ran.**
Written 6 Nov 2026, before any E1 run.

**Honest note on what was already seen.** These predictions are not fully blind. Before
writing them we had seen about a dozen hand-picked flips on W2 (docs/learning/phase4.md §4b)
and the 70-run smoke campaign on W2 (10 runs per unit, same counts in the plumbing check
and in `make smoke`). Neither has real statistical weight, but both can bias a prediction,
and the paper must say so.

Rules: a hypothesis is judged by the 95% Wilson intervals and the tests named below. A
contradicted hypothesis stays in this file, is marked contradicted, and is reported plainly.
"Failure" = SDC + crash + hang. A rate is per flip in the unit: P(failure | one random flip
in a random flip-flop of that unit at a random cycle).

| # | Prediction | Reason (from the design) | Judged by |
|---|---|---|---|
| H1 | `counters` has **zero** failures in all 5 workloads. | No workload reads `rdcycle`/`rdinstret`, so the value can never reach an output. | 0 failures in 5,340 runs. Any failure means a bug in the injector or a wrong assumption: stop and investigate. |
| H2 | `control` has the highest failure rate of the 7 units, on every workload. | `cpu_state` is one-hot and used every cycle; a second bit set can leave the state machine stuck. | Its Wilson interval lies above every other unit's, per workload. |
| H3 | `control` failures are mostly hangs; `regfile` and `alu` failures are mostly SDC. | A broken state machine stops; a wrong data value flows on to the answer. | Largest outcome share per unit, all workloads pooled. |
| H4 | `pc` failure rate is above `regfile`, `alu`, `memif` and `counters`. | Both PC registers are read at every instruction boundary, while most register words are idle at any moment. | Non-overlapping Wilson intervals, all workloads pooled. |
| H5 | In `pc`, low bits (2–9) give a larger SDC share than high bits (16–31), and high bits give a larger crash share. | A low bit lands on a real instruction nearby; a high bit lands outside the 64 KB RAM, where reads return 0, an illegal instruction. | Two-proportion comparison with Wilson intervals on the `bit` column. Bits 10–15 stay in the program's address space only in part, so they are left out. |
| H6 | `regfile` failure rate differs between workloads. | Workloads use different numbers of registers for different lengths of time. | Chi-square across the 5 workloads, p < 0.05 / 7 (Bonferroni, one test per unit). |
| H7 | `regfile` per-flip rate is below `control`, even though it has by far the most bits. | Most words are unused or about to be overwritten at any moment. | Non-overlapping Wilson intervals, all workloads pooled. |

Not predicted in advance: the order of `decoder`, `alu` and `memif`, because we have no
strong design reason for one. Any statement about their order is exploratory.

## Verdicts (E1, 6 Nov 2026)

From `studies/seu/analysis/check_hypotheses.py` (numbers: `studies/seu/results/e1_hypotheses.json`,
37,380 runs at commit 4d97e70). Failure rates are all workloads pooled unless stated.

| # | Verdict | Evidence |
|---|---|---|
| H1 | Supported | counters: 0 failures in 5,340 runs, 95% upper limit 0.07% |
| H2 | Supported | control's interval is above every other unit on all 5 workloads (64.2% pooled) |
| H3 | Supported | largest failure type: control hang 2,244 of 3,429; regfile SDC 922 of 1,599; alu SDC 540 of 656 |
| H4 | Supported | pc 46.8% [45.4, 48.1], above regfile 29.9% [28.7, 31.2], memif, alu, counters |
| H5 | Supported | low bits: SDC 22.4%, crash 12.2%; high bits: SDC 0 of 2,738, crash 47.8% |
| H6 | Supported | regfile chi2 = 357, dof 4, p = 5.4e-76 (limit 0.00714) |
| H7 | Supported | regfile 29.9% is below control 64.2%; intervals do not overlap |

All seven supported is not proof of good foresight: see the note at the top of this file.

Exploratory, not predicted:
- If every bit is equally likely to be hit, the regfile gives 76.8% of a chip's failures, because
  of its 992 bits, although control has the highest rate per flip. Control gives 3.3%.
- Workload effect passes the 0.05/7 limit for control (p = 5.1e-10) and memif (p = 0.0036), as well as
  regfile. alu (p = 0.011), decoder (p = 0.063) and pc (p = 0.58) do not.

---

# Hypotheses for E2 (hardening variants) and E3 (sample size)

Status: **written 12 Dec 2026 and committed before E2 and E3 ran.** Boniface approved this
procedure on 12 Dec 2026 ("run after commit"): the git commit time proves these came first, and
Boniface reviews them after the runs. They were NOT reviewed by Boniface before the runs.

**Honest note on what was already seen.** Before writing these we had: all E1 results (H0); the
variant behaviour tests (a handful of chosen flips on W2, `studies/seu/rtl/variants/test_variants.py`);
and the Yosys generic cell counts of every variant (`studies/seu/results/cells_h*.json`). So the
cost side is not predicted at all, only reported. The fault-tolerance predictions below follow
from how each variant is built; the tests above only show that each mechanism works once.

Definitions as for E1 ("failure" = SDC + crash + hang; `detected` is counted separately and is
not a failure). New: the `chip` cell samples a flip uniformly over ALL fault sites of a variant,
so its rate is P(failure | one upset somewhere in that core). If every flip-flop is equally likely
to be upset, the expected number of failures per unit time is proportional to
**rate × fault sites** ("chip failure weight"); fault sites per variant: H0 1,567, H1 1,598,
H2 1,784, H3 1,731, H4 1,948, H5 4,704 (`make targets VARIANT=...`). Its 95% interval is the Wilson
interval times the (fixed) site count. A ratio of two weights gets a conservative interval: low =
low_a / high_b, high = high_a / low_b.

E2: variants H0–H5 × workloads W1, W4 × cells (the 7 units + `chip`) × 2,401 runs.
Each prediction is judged on both workloads separately; "supported" needs both.

| # | Prediction | Reason (from the design) | Judged by |
|---|---|---|---|
| P1 | H1 (parity): the `regfile` cell has **0 failures**, and its `detected` rate is **above** H0's regfile failure rate. | Every use of a register value goes through the gated check (self-check in make_core.py), and the run stops before the bad value is used. Parity also flags flips that would have been masked (a used value whose wrong bit does not matter, or the parity bit itself). | 0 of 2,401; detected interval above E2-H0 regfile failure interval. |
| P2 | H2 (SEC-DED): `regfile` has **0 failures and 0 detected**. | One flipped bit in a 39-bit word is always corrected on read. | 0 of 2,401 for both. |
| P3 | H3 (TMR PC + control): `pc` and `control` have **0 failures**. | One upset copy is out-voted; the copy is rewritten on the register's next write. | 0 of 2,401 each. |
| P4 | H4 (= H2 + H3): `pc`, `control` and `regfile` have **0 failures**, `regfile` 0 detected. | P2 + P3. | 0 of 2,401 each. |
| P5 | H5 (full TMR): **every** cell, `chip` included, has **0 failures**. | One upset core is out-voted by the other two for the rest of the run. | 0 of 2,401 per cell. |
| P6 | A unit a variant does not protect keeps its H0 failure rate (e.g. `decoder`, `alu`, `memif` in H1–H4; `regfile` in H3; `pc`/`control` in H1, H2). | The protected parts do not change what those flip-flops do. | Wilson interval overlaps E2's H0 interval for the same unit and workload, in every such cell. |
| P7 | Chip failure weight, largest to smallest: **H0 > H3 > H1 ≈ H2 > H4 > H5**. | E1: on W1/W4 the register file gives about 80% of the weight, PC + control about 8%, decoder + ALU + memif about 9–10%. | Each ">" = non-overlapping intervals of the weight; "≈" = overlapping. |
| P8 | Selective hardening: H4's chip failure weight is **0 < H4/H0 < 0.25**; H5's is **H5/H0 < 0.02**. | From E1's W1/W4 rates, H4 leaves only decoder + ALU + memif failures, about 9–10% of H0's weight. | Conservative ratio interval: H4 upper limit < 0.25 and H4 chip failures > 0; H5 upper limit < 0.02. |

E3: unit `pc`, workload W2, variant H0, 20,000 runs (RQ3: is 1,068 enough?).

| # | Prediction | Reason | Judged by |
|---|---|---|---|
| Q1 | E3's failure rate lies inside E1's W2 `pc` interval, [44.03%, 50.00%]. | Same experiment, more runs: a 95% interval should cover it (about 19 times in 20). | Point estimate inside the E1 interval. |
| Q2 | E3's 95% interval is at most ±0.75 percentage points wide. | Wilson half-width at n = 20,000 and p ≈ 0.47 is about 0.69 points. | (high − low) / 2 ≤ 0.0075. |
| Q3 | The failure rate differs between the 62 PC bit positions, which 1,068 runs cannot show bit by bit. | E1 (H5 there) showed low and high bits behave differently. | Chi-square over the 62 sites, p < 0.05; and E1's per-site counts (about 17 runs each) give intervals wider than ±15 points for most sites. |

Not predicted: anything about cost (already measured), the size of P1's extra detections, and
how E2's H0 cells compare with E1 (exploratory, RQ3).

## Verdicts (E2 and E3, 19 Dec 2026)

From `studies/seu/analysis/check_e2e3.py` (numbers: `studies/seu/results/e2_hypotheses.json`,
`e3_hypotheses.json`). E2: 230,496 runs, started 12 Dec at commit 0072369, interrupted at
207,296 runs when a session ended, resumed 19 Dec at commit d4d5a35 (no change to the injector,
descriptors or RTL in between; same seeds; resume skips finished run ids). E3: 20,000 runs at 0072369.

| # | Verdict | Evidence |
|---|---|---|
| P1 | **Not supported** (half holds) | regfile failures 0 of 2,401 on both W1 and W4 (holds). Detected above H0's failure rate: W4 yes, 57.4% [55.4, 59.4] vs 43.0% [41.0, 45.0]; **W1 no**, 43.9% [41.9, 45.8] overlaps 40.3% [38.4, 42.3]. |
| P2 | Supported | H2 regfile: 0 failures, 0 detected, on both workloads |
| P3 | Supported | H3 pc and control: 0 failures on both workloads |
| P4 | Supported | H4 pc, control, regfile: 0 failures, regfile 0 detected |
| P5 | Supported | H5: 0 failures in all 16 cells (38,416 runs; chip cell upper limit 0.16%) |
| P6 | Supported | every unprotected unit's interval overlaps H0's, in every variant and workload |
| P7 | **Not supported** | H0 > H3 not separated on either workload (W1 ratio 0.90 [0.79, 1.02], W4 0.94 [0.84, 1.06]); H1 > H4 not separated on W1. All other steps of the order hold. |
| P8 | Supported | H4/H0: W1 0.086 [0.062, 0.119], W4 0.074 [0.053, 0.104], with 52 and 49 chip failures; H5/H0 upper limits 0.016 and 0.015 |
| Q1 | Supported | E3 45.73% [45.05, 46.43] lies inside E1's 47.00% [44.03, 50.00] |
| Q2 | Supported | half-width 0.69 points |
| Q3 | **Not supported** (half holds) | bits differ: chi2 = 12,753, dof 61, p < 1e-300 (holds). But only 23 of 62 E1 per-bit intervals are wider than ±15 points, not most: many PC bits fail almost always or almost never, and Wilson intervals near 0% or 100% are narrow even at 17 runs. The reasoning was wrong, not the data. |

What the contradictions mean:
- **P7**: TMR on PC + control alone (H3) does not measurably reduce a chip's failures at this
  sample size: those 84 flip-flops give under 10% of the failure weight on W1/W4. It only pays
  together with register-file protection (H4). This strengthens, not weakens, the
  workload-aware argument: protect what fails most per chip, not per flip.
- **P1**: parity turns failures into detections, but how many *extra* (would-have-been-masked)
  detections it adds depends on the workload: clearly on W4, not measurably on W1.

Exploratory, not predicted: H1 and H2 give the same chip failure weight (overlapping), but H1
stops the run on 28% (W1) and 37% (W4) of all upsets (`detected`), which H2 corrects silently.

---

# Hypotheses for E5 (H4 on W2, quicksort)

Status: **approved by Boniface as written, before the run** (drafted 22 Dec 2026). Committed together
with the script that judges it (`studies/seu/analysis/check_e5.py`) before E5 started.

**Why.** E2 compared the variants only on W1 and W4, the two workloads where the register file fails
most (E1: 41.5% and 43.2%). On W2 it fails 15.2% of the time, so protecting it should be worth less.
If so, the paper's "H4 removes 91–93%" holds only for programs like W1 and W4.

**What was already seen.** All of E1 (including H0 on W2), E2 and E3. The variant tests and
`make demo` flip a few chosen bits on W2. No `chip` cell and no H4 campaign has been run on W2. The
numbers below are calculated from E1, so this is a test of whether E1's per-unit rates predict a
hardened core on another program, not a blind guess.

**Calculation** (E1's W2 rate × fault sites, per unit): H0 weight = 237.7, so a chip rate of 237.7 / 1,567
= 15.2%. H4 leaves only decoder + ALU + memory interface = 46.4, so 46.4 / 1,948 = 2.4%. Ratio = **0.195**.
The same calculation gives 0.089 for W1 and 0.097 for W4, where E2 measured 0.086 and 0.074.

E5: variants H0, H4 × W2 × `chip` × 9,604 runs = 19,208 runs. Weight and conservative ratio interval
as defined for E2.

| # | Prediction | Reason | Judged by |
|---|---|---|---|
| S1 | H4 leaves a **larger share** of failures on W2 than on W1 or W4. | The register file causes about 63% of H0's failures on W2, against 82–83% on W1 and W4. | Lower limit of W2's H4/H0 ratio above E2's upper limits, 0.119 (W1) and 0.104 (W4). |
| S2 | H4 still removes **most** failures on W2: ratio below 0.30. | Calculated ratio 0.195. | Upper limit of the ratio < 0.30. |
| S3 | What H4 leaves is about the **same absolute amount** as on W1 and W4. | The unprotected units' rates change little between programs (E1). | Interval of H4's weight on W2 overlaps E2's on W1 [32.2, 55.1] and on W4 [30.1, 52.4]. |
| S4 | H0's chip rate matches E1's per-unit rates. | Same core, same program, different sampling. | 15.2% lies inside E5's 95% interval for H0. |

**What each result would mean for the paper.** S1 and S2 supported: report H4's benefit as a range
across programs, about 80% to 93%. S1 not supported: the benefit depends less on the program than we
claim, and the "workload-aware" argument must be weakened. S2 not supported: H4 is not enough for
programs like W2.

**Sample size.** Simulating the experiment 4,000 times with the calculated rates, S1 came out clearly
in 82% of repeats with 2,401 runs per cell, 98.9% with 5,000 and more than 99.9% with 9,604.

## Verdicts (E5)

From `studies/seu/analysis/check_e5.py` (numbers: `studies/seu/results/e5_hypotheses.json`). 19,208 runs at
commit 61f132b, which contains the approved predictions and the judging script.

| | Failures / runs | Chip rate, % [95%] | Weight [95%] |
|---|---|---|---|
| H0 | 1,553 / 9,604 | 16.17 [15.45, 16.92] | 253.4 [242.1, 265.1] |
| H4 | 199 / 9,604 | 2.07 [1.81, 2.38] | 40.4 [35.2, 46.3] |

H4/H0 = **0.159 [0.133, 0.191]** (calculated beforehand: 0.195).

| # | Verdict | Evidence |
|---|---|---|
| S1 | Supported | Lower limit 0.133 is above E2's upper limits 0.119 (W1) and 0.104 (W4). |
| S2 | Supported | Upper limit 0.191 is below 0.30. |
| S3 | Supported | H4's weight [35.2, 46.3] overlaps W1's [32.2, 55.1] and W4's [30.1, 52.4]. |
| S4 | **Not supported** | 15.2% is just below E5's interval [15.45, 16.92]. |

**About S4.** The rule was badly designed: it treated the 15.2% calculated from E1 as exact, but it has
its own 95% uncertainty of about ±1.4 points (15.2% [13.8, 16.6]). A test using both uncertainties
(exploratory, chosen after seeing the result) finds no significant difference (z = 1.24). The verdict
stays "not supported", because that was the committed rule.

**Conclusion.** H4 removes about 84% [81, 87] of the expected failures on W2, against 91% on W1 and 93%
on W4. What H4 leaves is about the same absolute amount on all three programs; what changes is how much
there was to remove. So the benefit depends on the program, as the study argues.
