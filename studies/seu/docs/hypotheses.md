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
