# Fault-injection data: selective hardening of a RISC-V core against single-event upsets

Raw results of 307,084 simulated single-bit upsets in PicoRV32 (RV32I) and five protected variants.
Author: Boniface Mundia. Code, paper and hardware descriptions: <https://github.com/BonnieMundia/seu-riscv>.
Everything here is simulation. No chip was built or irradiated.

## Check it first
    python3 verify.py
Needs only Python 3.8 or newer. It compares checksums, counts the failures again from the raw rows, and compares
them with the study's result files. It should end with `ALL CHECKS PASSED`.

## Files
| Path | Content |
|---|---|
| `data/e1.csv` | 37,380 runs: unprotected core, 5 workloads × 7 units × 1,068 |
| `data/e2.csv` | 230,496 runs: 6 variants × 2 workloads × (7 units + whole core) × 2,401 |
| `data/e3.csv` | 20,000 runs: unprotected core, program counter, W2 |
| `data/e5.csv` | 19,208 runs: H0 and H4, whole core, W2, 9,604 each |
| `data/*.meta.json` | Settings, seed, tool versions and git commit of each campaign |
| `experiments/` | The campaign definitions that were run |
| `targets/` | Which flip-flops can be hit, and which unit each belongs to, per variant |
| `golden_runs.json` | Correct outputs and cycle counts of the fault-free programs |
| `hypotheses.md` | The predictions, with dates and what had already been seen |
| `summary/` | Rates and hypothesis results computed from the raw data |

There is no E4: it was an optional experiment that was planned but not run.

## One row = one run with one upset
| Column | Meaning |
|---|---|
| `run_id` | Unique name of the run |
| `study` | Always `seu` |
| `variant` | `h0` none; `h1` register-file parity; `h2` register-file SEC-DED; `h3` triplicated program counter and control state; `h4` = h2 + h3; `h5` three whole cores with voting |
| `workload` | `w1_matmul`, `w2_qsort`, `w3_crc32`, `w4_attitude`, `w5_adsb_crc24` |
| `unit` | Part of the core the flip was drawn from; `chip` = drawn from all fault sites of the core |
| `signal`, `bit` | The flip-flop that was flipped, by its name in the Verilog source |
| `also` | Other bits of the same signal flipped with it. Synthesis keeps one flip-flop for these copies (sign-extension bits), so it is still one upset. Usually empty |
| `cycle` | Clock cycles after reset at which the flip happened |
| `outcome` | `masked` correct result; `sdc` finished with wrong output; `crash` the core trapped; `hang` not finished within twice the fault-free cycles; `detected` the variant's checker stopped the run |
| `sub_outcome` | Not used in this study (empty) |
| `status` | How the simulation ended: `done`, `trap`, `hang` or `detected` |
| `cycles_run` | Cycles until the run ended |
| `bad_addr` | 1 if the program accessed an address outside the memory map. Information only, not used for `outcome` |
| `detected` | 1 if `outcome` is `detected` |
| `seed` | Seed of the row's cell (variant, workload, unit). Read it as text or a 64-bit unsigned integer: spreadsheets round it |

Failure in the paper = `sdc` + `crash` + `hang`. Rows are in the order the runs finished, not in `run_id` order.

## Before you use the rates
- **Do not add up units as if they were a chip.** Each unit got the same number of runs whatever its size. Weight each
  unit's rate by its number of fault sites (`targets/`), or use the `chip` rows.
- **Compare variants by rate × fault sites,** because protection adds flip-flops that can also be hit.
- Only single upsets in the core's flip-flops and register file. The RAM is assumed protected; no upsets in logic.

## Make it again
The bit and cycle of every row come from the seed. In the repository, `make data-replay` draws all of them again
and repeats a random sample of the simulations. `make verdicts` recomputes the results from the raw files placed in
`studies/seu/results/raw/`. When E2, E3 and E5 ran, the working folder had uncommitted changes in documentation files only;
the `meta.json` files list them.

## Licence and credit
Data: Creative Commons Attribution 4.0 International (CC BY 4.0), <https://creativecommons.org/licenses/by/4.0/>.
`verify.py`: MIT. Please credit the author and title, link to the source, and say if you changed anything.
The core is PicoRV32 by Claire Xenia Wolf (ISC licence); it is not included here.
