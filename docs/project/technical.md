# seu-riscv: Technical documentation

**Selective hardening of an open-source RISC-V core against single-event upsets: a reproducible, workload-by-workload study.**

| | |
|---|---|
| Doc version | v3 (22 Dec 2026). Changes since v1: `CHANGELOG.md` |
| Repo state described | `main` at commit `2dd42c7` ("[seu] Gate 4 signed off by Boniface"), 22 Dec 2026 |
| Project stage | All four gates signed off: G1 2 Nov (due 6 Nov), G2 7 Nov (due 27 Nov), G3 22 Dec (due 18 Dec, 4 days late), G4 22 Dec (due 1 Jan 2027). The paper is a draft: not submitted, not peer reviewed. |
| Rule | Every number below is copied from a repo file; the source file is named next to it. Section 8.2 lists what was planned but not built. |

---

## 1. Purpose and research questions

A single-event upset (SEU) is one stored bit flipped by a particle strike. Nothing is damaged, but the stored value is wrong until overwritten. The study asks which parts of a small RISC-V CPU actually matter when that happens, and what the cheapest protection is. Everything is simulation; no FPGA or radiation testing. (Source: `README.md`, `CLAUDE.md`.)

- **RQ1, where it breaks.** Per-bit failure rate per unit (register file, PC, control state, decoder, ALU/operand registers, memory interface, counters), by workload.
- **RQ2, what fixes it cheaply.** Selective protection (parity, SEC-DED, partial TMR) against full TMR, with cost in area and estimated power on SkyWater 130 nm. (A maximum clock was planned but is not reported: section 6.8.)
- **RQ3, how many runs are enough.** A 1,068-run campaign against a 20,000-run campaign on one unit.

**Fault model and assumptions** (`studies/seu/docs/decisions.md`, 2026-10-08):
- Single bit flips only in core flip-flops and the register file. No SETs, no multi-bit upsets.
- RAM is assumed ECC-protected and is never a fault target.

---

## 2. Architecture

### 2.1 Hardware under test

**Core:** PicoRV32, upstream commit `ef203c2b0a3fb793280f5114941416c425c5b461` (`platform/rtl/picorv32/UPSTREAM_COMMIT`), copied unchanged under its ISC licence. It is never edited; all project logic lives in separate files.

**Core configuration** (set explicitly in `platform/rtl/soc/soc.v`; authoritative list in `decisions.md`, 2026-10-08):

| Parameter group | Setting | Why |
|---|---|---|
| ISA | `ENABLE_MUL=0`, `ENABLE_FAST_MUL=0`, `ENABLE_DIV=0`, `COMPRESSED_ISA=0` | Plain RV32I |
| Disabled features | `ENABLE_IRQ=0`, `ENABLE_PCPI=0`, `ENABLE_TRACE=0` | Not needed; inputs tied to 0 so Verilator, Icarus and Yosys see the same hardware |
| Counters | `ENABLE_COUNTERS=1`, `ENABLE_COUNTERS64=1` | "Counters" is an RQ1 unit |
| Traps | `CATCH_MISALIGN=1`, `CATCH_ILLINSN=1` | So faults can appear as crash/trap |
| Register file | `ENABLE_REGS_16_31=1`, `ENABLE_REGS_DUALPORT=1`, `REGS_INIT_ZERO=0` | Full 32 registers; no reset of the regfile (realistic hardware) |
| Datapath | `TWO_STAGE_SHIFT=1`, `BARREL_SHIFTER=0`, `TWO_CYCLE_COMPARE=0`, `TWO_CYCLE_ALU=0`, `LATCHED_MEM_RDATA=0` | Small core |
| Reset | `PROGADDR_RESET=0x0`, `STACKADDR=0x0001_0000` | Matches memory map |

**SoC** (`platform/rtl/soc/soc.v`): PicoRV32 + 64 KB RAM + two ports.

| Address | Function |
|---|---|
| `0x0000_0000`–`0x0000_FFFF` | 64 KB RAM (program + stack; stack top `0x1_0000`) |
| `0x1000_0000` | Output port: every write is logged as a result (`OUT <hex>`) |
| `0x1000_0004` | Done port: any write ends the run |
| anything else | Reads return 0; sticky `bad_addr` flag goes high |

The `$readmemh`/`$value$plusargs` block is guarded with `` `ifndef SYNTHESIS `` so Yosys can read the file (added 2 Nov; `make gate1` re-run gave identical results).

Memory interface: native PicoRV32 valid/ready. Every request is answered one cycle after `mem_valid` (registered `mem_ready` and `mem_rdata`), with no further wait states.

**Testbench** (`platform/rtl/soc/tb_soc.v`): holds reset for 5 cycles, counts clock edges from reset release, and prints `OUT`, `DONE|TRAP|HANG cycles=<n>` and a one-time `WARN bad_addr`. Plusargs: `+hex=`, `+max_cycles=` (default 1,000,000), `+vcd`. This cycle definition is the one used for golden cycle counts and for the hang rule.

### 2.2 Software runtime (`platform/sw/runtime/`)

- `crt0.S`: zeroes x1 and x3–x31, sets `sp = 0x10000`, clears `.bss`, calls `main`, writes `main`'s return value to the done port. Needed because PicoRV32 does not reset its register file.
- `link.ld`: places the program at address 0 in the 64 KB RAM.
- `common.h`: `report()` (volatile write to the output port), `xorshift32()` (seeded pseudo-random generator using only shifts and XORs, so no multiply needed), `mix()` (checksum step: rotate left 5, XOR; order-sensitive).
- Toolchain: `riscv64-unknown-elf-gcc -march=rv32i -mabi=ilp32 -O2 -nostdlib -ffreestanding`, linked with `-lgcc` for software multiply/divide.
- Program image: `objcopy -O verilog --verilog-data-width=4` (word addresses, one little-endian 32-bit word per entry), loaded with `$readmemh`. Verified on binutils 2.46.

### 2.3 Golden model (`platform/model/rv32i_iss.py`, 243 lines)

A Python RV32I instruction-set simulator of the SoC. It loads the ELF's `PT_LOAD` segments with pyelftools, copies PicoRV32's reset state (`pc = 0`, `x2 = 0x10000`), the memory map, ports and traps (ECALL/EBREAK, illegal instruction, misaligned access or jump target). FENCE and counter CSRs are deliberately not modelled and raise `NotImplementedError`.

### 2.4 Repository layout (since 2 Nov 2026, `docs/platform.md`)

```
platform/        shared, core-agnostic
  rtl/picorv32/  upstream core (untouched) + COPYING + UPSTREAM_COMMIT
  rtl/soc/       soc.v, tb_soc.v
  sw/runtime/    crt0.S, link.ld, common.h
  model/         rv32i_iss.py (golden ISS)
  tests/         check_golden.py, programs.py, list_programs.py,
                 cocotb/test_lockstep.py, sw/ (hello.c, isa_test.c, tests_ref.py)
  synth/         list_ffs.py (Yosys flip-flop list), cells.py (generic cell counts),
                 sky130.py (SKY130 mapping + LibreLane), progress.py (live progress bar)
  fi/            inject.cpp (VPI harness), injector.py, descriptor.py, classify.py,
                 campaign.py + tests
  stats/         rates.py (Wilson intervals, chi-square) + tests
  viz/ web_export/   not built (empty)
  requirements.lock   119 pinned Python packages
studies/seu/     this study
  sw/            w1–w5 C workloads + ref/workloads.py (Python references)
  rtl/variants/  make_core.py (generates H1–H4), regs_parity.v, regs_secded.v, tmr_core.v + tests
  targets/       ff_list_h0–h5.json, soc_h0–h5.yaml (fault sites and units)
  experiments/   smoke, e1, e2, e3, e5 (.yaml)
  analysis/      check_hypotheses.py, check_e2e3.py, check_e5.py, tables.py, figures.py, check_paper.py
  results/       golden_runs*, cells_*, sky130_*, e*_rates, e*_hypotheses (.json; raw CSVs git-ignored)
  demo/          demo.py (make demo) + tests
  paper/         paper.md (draft), tables.md, figures/ (both generated)
  docs/          decisions.md, log.md, hypotheses.md
studies/hdc/     second study (HDC), skeleton only, separate branch
docs/            environment.md, platform.md, learning/phase1–9.md, project/ (these documents)
```

Status: `rtl`, `sw/runtime`, `model`, `tests`, `synth`, `fi`, `stats` and `requirements.lock` are built; `viz` and `web_export` are not.

---

## 3. Workloads (frozen at Gate 1)

Each workload builds inputs from a fixed seed, does the work, reduces the result to a checksum with `mix()`, writes it to the output port and returns. Each has an independent Python reference in `studies/seu/sw/ref/workloads.py`. A 10k–200k cycle budget per workload is enforced by `make check`.

| ID | Workload | What it does | Outputs (golden) | Cycles |
|---|---|---|---|---|
| W1 | `w1_matmul` | 8×8 matrix multiply (512 software multiplies via libgcc `__mulsi3`), inputs 0..255 | `36c7bde8` | 147,409 |
| W2 | `w2_qsort` | Recursive quicksort (Lomuto, last-element pivot) of 64 signed int32, seed `0x51ED5EED`; reference = Python `sorted()` | `9c86f267` | 33,800 |
| W3 | `w3_crc32` | CRC-32/ISO-HDLC (zlib) with a 16-entry nibble table; CRC of "123456789", then CRC of 1 KB from seed `0x0BADF00D` | `cbf43926`, `0a6e4633` | 119,032 |
| W4 | `w4_attitude` | 3-axis complementary filter + PD attitude hold, Q16.16, dt = 1/64 s, 200 steps, no multiplies | `8ec3e146` | 192,392 |
| W5 | `w5_adsb_crc24` | Mode S / ADS-B DF17 CRC-24 (generator `0x1FFF409`) syndrome check on 32 frames (4 real, 14 synthetic, 14 one-bit-corrupted) | `00000012` (18 valid), `32f0a6da` | 150,997 |

Sources: outputs and cycles from `studies/seu/results/golden_runs.json`; descriptions from `decisions.md` and `docs/learning/phase2.md`. `cbf43926` is the standard CRC-32 check value; W3 also matches zlib.

### Design decisions that shaped the workloads (`decisions.md`)
- **W1 inputs unsigned.** `__mulsi3` loops up to the highest 1-bit of one operand, so negative operands always cost 32 passes. Signed inputs gave 344,337 cycles (over budget); unsigned gives 147,409.
- **W3 implementation.** Measured: bitwise 483,740 cycles; 256-entry table 203,291 (table build alone 118,483); 16-entry nibble table 119,032. Nibble table chosen.
- **W4 budget.** Earlier correct versions took 242,986, 207,768 and 199,992 cycles; rejected for budget or too little margin. Final 192,392. Filter quality (Python trace): roll/pitch RMS error 0.005 / 0.008 rad; yaw drifts (no reference sensor).
- **W5 frames.** 4 real frames from "The 1090 MHz Riddle" (verified remainder 0). Reference uses big-integer long division, a different method from the C shift register.
- **Authorship change.** W3 and W5 were written by Claude and reviewed by Boniface (originally Boniface was to write them), to protect the Gate 1 date.

---

## 4. Verification method (Gate 1)

Two independent checks must both pass before any fault is injected ("golden first", `CLAUDE.md`).

### 4.1 Golden output check (`make golden`, alias `make check`)
`platform/tests/check_golden.py` builds each workload, runs it on the Verilator SoC, compares every `OUT` value with the Python reference, checks the cycle count against the 10k–200k budget, and writes `studies/seu/results/golden_runs.json`. It was tested once with a deliberately wrong reference value and correctly reported FAIL with exit code 1 (`phase2.md` §5).

### 4.2 Lockstep check (`make lockstep`)
`platform/tests/cocotb/test_lockstep.py` runs the ISS first, then the RTL under cocotb, sampling on the falling clock edge. Three streams must be identical:

| Stream | ISS | RTL |
|---|---|---|
| Executed PCs | `pc` at each `step()` | `cpu.next_pc` when `cpu.launch_next_insn` is high |
| Register writes | each write to x1..x31 | `latched_rd`, `cpuregs_wrdata` when `cpuregs_write` is high and `latched_rd != 0` |
| Stores | each SB/SH/SW | bus: `mem_valid & mem_ready & mem_wstrb != 0` |

It also checks outputs against the reference, DONE status, and cycle count against `golden_runs.json`. Internal signals are probed instead of RVFI so that the verified RTL is byte-identical to the RTL that will be injected.

### 4.3 Problems found on the way (`phase3.md` §3)
1. **Bus fetches are not executed instructions.** PicoRV32 prefetches and discards after taken branches (W2: 6,610 fetches for 5,913 executed instructions). Fixed by using `launch_next_insn`.
2. **Hidden first write.** After reset the RTL writes `x2 = 0x10000` through the normal write port. The ISS now logs it as write #0.
3. **Off-by-one cycle count.** `tb_soc.v` prints before its non-blocking increment; the test uses the same convention (`cycles - 1`).

None was fixed by loosening the test.

### 4.4 Does the test catch bugs?
A planted bug (SRAI made logical in the ISS) made lockstep FAIL on W4 at instruction 173 (`phase3.md` §4; `decisions.md`).

### 4.5 Instruction coverage
W1–W5 execute 27 of the 37 RV32I instructions. `platform/tests/sw/isa_test.c` covers the other 10 (AUIPC, BLTU, LB, LH, SLTI, ORI, SLL, SLT, SLTU, SRA) with 16 hand-computed values. Hand values = ISS = RTL, so all 37 instructions are verified.

---

## 5. Fault-injection platform (Gate 2, built 2–6 Nov 2026)

Sources: `studies/seu/docs/decisions.md` (entries 2026-11-02 to 2026-11-07), `docs/learning/phase4.md`, `docs/learning/phase5.md`, `studies/seu/targets/soc_h0.yaml`.

### 5.1 Fault sites from Yosys (`platform/synth/list_ffs.py`, `make ffs`)
Yosys runs `synth -flatten -nofsm -run :fine` (word-level optimisation, no gate mapping) and lists every flip-flop output bit under the name of the RTL `reg` that holds it. Only regs that really become flip-flops are injected (for example `mem_instr`, unused by the SoC, is removed). `-nofsm` keeps PicoRV32's 8-bit one-hot `cpu_state`, as the simulator has it. Result: 647 flip-flop bits in 98 signals, plus the register file and RAM memories.

A flip-flop that holds several RTL bits (`decoded_imm_j[31:20]`, merged sign bit) is one fault site; the injector flips all its bits together.

### 5.2 Target descriptor (`studies/seu/targets/soc_h0.yaml`, `make targets`)
Maps every flip-flop bit to exactly one unit or to an exclusion with a reason; the check fails otherwise (4 negative tests caught).

| Unit | Contents | Fault sites |
|---|---|---|
| regfile | `cpu.cpuregs` words x1–x31 | 992 |
| alu | `reg_op1`, `reg_op2`, `reg_out`, `alu_out_q`, `reg_sh` | 133 |
| counters | `count_cycle`, `count_instr` (64-bit each) | 128 |
| decoder | `instr_*`, `is_*`, `decoded_*`, decoder triggers | 125 |
| memif | `cpu.mem_*` | 107 |
| pc | `reg_pc`, `reg_next_pc` | 62 |
| control | `cpu_state`, `trap`, `latched_*` | 20 |
| **Total** | | **1,567** |

Excluded: SoC glue and observation points (`mem_ready`, `mem_rdata`, `out_data`, `out_valid`, `done`, `bad_addr`), RAM (ECC assumption), register x0 (never written or read), and 4 bits that are constant 0 in the netlist (`reg_pc[0]`, `reg_next_pc[0]`, `mem_addr[1:0]`).

**Threat to validity (to report in the paper).** Full gate-level synthesis merges a few more bits: 642 instead of 647 non-memory flip-flop bits. Injection is at RTL level, and the SKY130 netlist differs again.

### 5.3 Injector (`platform/fi/inject.cpp`, `make fi`)
A Verilator C++ harness (top = `soc`, built with `--vpi --public-flat-rw -O3`). One run = one program, at most one flip, one JSON line out. At cycle T (T clock edges after reset release) it reads the signal with `vpi_get_value`, XORs the chosen bit(s), writes it back with `vpi_put_value` and re-evaluates. It checks `out_valid`, `done`, `trap` and the time limit in the same order as `tb_soc.v`, so fault-free runs reproduce `golden_runs.json` exactly (tested on W1–W5). About 0.01 s per run. The harness reports raw facts only; `platform/fi/injector.py` is a thin Python wrapper.

### 5.4 Outcome classifier (`platform/fi/classify.py`)
Rules, applied in order: not_injected → detected → crash (trap) → hang (time limit = 2 × golden cycles) → masked (outputs identical; cycles may differ) → SDC. `bad_addr` is recorded but does not change the outcome. Runaway output loops are capped at 64 recorded outputs. Written by Claude at Boniface's request and reviewed by Boniface (originally planned as Boniface's exercise).

### 5.5 Campaign runner (`platform/fi/campaign.py`, `make smoke`, `make campaign EXP=x`)
Statistical fault injection (Leveugle 2009): per (workload, unit) cell, sites uniform within the unit and injection cycles uniform in [0, golden cycles). Each cell's RNG is seeded with sha256(seed/workload/unit), so cells are independent and reproducible. Experiments are YAML files in `studies/<study>/experiments/`. One CSV row per run (run_id, study, variant, workload, unit, signal, bit, also, cycle, outcome, sub_outcome, status, cycles_run, bad_addr, detected, seed); tool versions and git commit once per campaign in `<name>.meta.json`. Raw CSVs live in `studies/<study>/results/raw/` (git-ignored). Guards: more than 1,000 runs needs `CONFIRM=1` (Boniface approves), a campaign lock file, 8 workers by default, rows flushed per run so a rerun resumes.

### 5.6 Statistics (`platform/stats/rates.py`, `make rates EXP=x`)
Failure = SDC + crash + hang; detected counted separately; not_injected left out and reported. Rates are per flip in the unit. 95% Wilson intervals (match `scipy` `binomtest` on 7 cases). Chi-square of failed/not failed across workloads, per unit, with Bonferroni limit p < 0.05/7 and a warning if any expected count is below 5.

### 5.7 Tests
At commit `2dd42c7`: `make fi-test` 71 passed (injector, classifier, campaign planner, variants, demo), `make stats-test` 16 passed, `make paper-check` 0 problems. (At Gate 2: 29 and 15.)

### 5.8 Smoke campaign (6 Nov)
70 runs on W2 (7 units × 10), seed 1. Plumbing check only, not a result: resume works, delete-and-rerun gives a byte-identical sorted CSV, and `rates.py` runs on it.

---

### 5.9 Hardened variants (Gate 3)
Sources: `docs/learning/phase6.md`, `decisions.md` (12 Dec), `studies/seu/rtl/variants/`. PicoRV32 itself is never edited: H1–H4 are generated copies in which every text replacement must match exactly once.

| Variant | Protection | One upset in the protected part | Fault sites |
|---|---|---|---|
| H0 | none | — | 1,567 |
| H1 | one parity bit per register | detected when the register is used; the run stops | 1,598 |
| H2 | SEC-DED (39,32) code per register | corrected on every read (no scrubbing) | 1,784 |
| H3 | TMR on the 84 PC + control flip-flops | outvoted; the bad copy is repaired at the next write | 1,731 |
| H4 | H2 + H3 | both | 1,948 |
| H5 | three whole cores, majority vote on the outputs | outvoted (no resynchronisation) | 4,704 |

- **Checks before injection:** every variant gives H0's outputs **and cycle counts** on W1–W5 and passes lockstep.
- **Detection:** H1, H2 and H4 raise `cpu.seu_err` only when a bad value is actually used; the harness records `detected`.
- **Injection covers the protection too:** parity bits, check bits and TMR copies are fault sites. Voters and ECC decoders are pure logic, so this fault model never hits them.
- **Two synthesis traps fixed:** Yosys merged identical TMR copies back into one, and removed a parity checker whose output went nowhere.

---

## 6. Results

### 6.1 Baseline bring-up (Phase 1, `studies/seu/docs/log.md`)
Hello-world prints `OUT 00c0ffee`, `DONE cycles=191` on Verilator 5.052 and Icarus 13.0 (identical). It executes 44 instructions. The PicoRV32 README CPI table predicts 141 cycles; the extra comes from 48 memory transfers with one wait cycle each, plus about 2 start-up cycles (141 + 48 + ~2 ≈ 191). Hang path (`+max_cycles=100`) and trap path (EBREAK, `TRAP cycles=7`) were both checked.

### 6.2 Gate 1 results (`docs/learning/phase3.md` §6)

| Workload | Cycles | Instructions | Register writes | Stores | Golden check | Lockstep |
|---|---|---|---|---|---|---|
| W1 matmul | 147,409 | 28,903 | 19,417 | 397 | PASS | PASS |
| W2 qsort | 33,800 | 5,913 | 3,856 | 836 | PASS | PASS |
| W3 crc32 | 119,032 | 22,073 | 18,841 | 1,316 | PASS | PASS |
| W4 attitude | 192,392 | 36,077 | 29,656 | 2,820 | PASS | PASS |
| W5 adsb_crc24 | 150,997 | 29,760 | 19,958 | 549 | PASS | PASS |
| isa_test | — | 96 | — | — | — | PASS |

Register writes include the reset write of x2. Verilator and Icarus agree on W1–W5 cycles (`decisions.md`).

**Gate 1 status:** criterion met Mon 2 Nov 2026, 4 days before the Fri 6 Nov deadline. Signed off by Boniface the same day after reproducing `make clean && make gate1` on their own machine (all PASS). Scope frozen: W1–W5 and their cycle counts are the E1 baseline; changing them now needs a dated decision.

### 6.3 Platform migration (2 Nov 2026)
Repo restructured into `platform/` + `studies/{seu,hdc}` (commit `01238ed`; tag `pre-restructure` marks the old layout). Brought forward from Mon 9 Nov. All six migration tests passed: `golden_runs.json` byte-identical before and after, and a fresh clone passes (`docs/platform.md`, `decisions.md`).

### 6.4 Hypotheses (written before E1)
`studies/seu/docs/hypotheses.md` sets out seven predictions, approved by Boniface on 6 Nov before E1 ran. **They are not fully blind:** about a dozen hand-picked flips on W2 and the 70-run smoke campaign were seen first. The paper must say so.

### 6.5 E1: baseline vulnerability map (RQ1)
**Design** (`studies/seu/experiments/e1.yaml`): variant H0, 5 workloads × 7 units × 1,068 runs = 37,380 runs, seed 20261106. Run 6 Nov at commit `4d97e70` on 8 workers in 119 s. Integrity checks: 37,380 unique runs, 1,068 in every cell, 0 not_injected, every hang stopped at exactly 2 × golden cycles, and 350 random rows replayed one by one with the same outcome and cycle count. Raw CSV (4.6 MB) is git-ignored; regenerate with `make campaign EXP=e1 CONFIRM=1`. Committed results: `studies/seu/results/e1_rates.json`, `e1_hypotheses.json`.

**Failure rate per unit, all workloads pooled** (5,340 runs per unit; 95% Wilson interval):

| Unit | Fault sites | Masked | SDC | Crash | Hang | Failure rate [95% CI] |
|---|---|---|---|---|---|---|
| control | 20 | 1,911 | 778 | 407 | 2,244 | 64.2% [62.9, 65.5] |
| pc | 62 | 2,843 | 312 | 2,119 | 66 | 46.8% [45.4, 48.1] |
| regfile | 992 | 3,741 | 922 | 127 | 550 | 29.9% [28.7, 31.2] |
| memif | 107 | 4,597 | 248 | 397 | 98 | 13.9% [13.0, 14.9] |
| decoder | 125 | 4,618 | 433 | 212 | 77 | 13.5% [12.6, 14.5] |
| alu | 133 | 4,684 | 540 | 46 | 70 | 12.3% [11.4, 13.2] |
| counters | 128 | 5,340 | 0 | 0 | 0 | 0.0% [0.0, 0.07] |

**Failure rate per unit and workload** (%, 1,068 runs per cell; intervals in `e1_rates.json`):

| Unit | W1 matmul | W2 qsort | W3 CRC-32 | W4 attitude | W5 ADS-B | Workload effect χ² (dof 4), p |
|---|---|---|---|---|---|---|
| control | 58.8 | 58.7 | 69.7 | 67.9 | 66.0 | 49.3, 5.1e-10 ✔ |
| pc | 46.3 | 47.0 | 48.0 | 47.7 | 44.8 | 2.86, 0.58 |
| regfile | 41.5 | 15.2 | 17.0 | 43.2 | 32.9 | 357, 5.4e-76 ✔ |
| memif | 13.4 | 12.5 | 17.1 | 14.7 | 11.9 | 15.6, 0.0036 ✔ |
| decoder | 13.1 | 13.3 | 15.7 | 14.0 | 11.4 | 8.93, 0.063 |
| alu | 10.0 | 12.4 | 14.7 | 13.2 | 11.1 | 13.0, 0.011 |
| counters | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | — |

✔ = passes the Bonferroni limit p < 0.05/7 = 0.00714.

**Hypothesis verdicts** (`hypotheses.md`, `check_hypotheses.py`): all seven supported.

| # | Prediction | Evidence |
|---|---|---|
| H1 | counters never fail | 0 failures in 5,340 runs; 95% upper limit 0.07% |
| H2 | control has the highest rate on every workload | interval above every other unit on all 5 workloads (64.2% pooled) |
| H3 | control fails mostly by hang; regfile and alu mostly by SDC | control hang 2,244 of 3,429; regfile SDC 922 of 1,599; alu SDC 540 of 656 |
| H4 | pc above regfile, alu, memif, counters | pc 46.8% [45.4, 48.1] vs regfile 29.9% [28.7, 31.2] and lower |
| H5 | in pc, low bits give more SDC, high bits more crashes | bits 2–9: SDC 22.4%, crash 12.2%; bits 16–31: SDC 0 of 2,738, crash 47.8% |
| H6 | regfile rate differs by workload | χ² = 357, dof 4, p = 5.4e-76 |
| H7 | regfile per-flip rate below control | 29.9% vs 64.2%, intervals do not overlap |

All seven being supported is not proof of good foresight (see the note on blindness above).

**Exploratory findings (not predicted):**
- **Per flip vs per chip.** If every bit is equally likely to be hit, the regfile causes 76.8% of the chip's failures (rate × 992 bits), while control, the worst unit per flip, causes 3.3%. So hardening the regfile (H2) and hardening control (H3) fix different things; E2 (section 6.6) measured both. This assumes a regfile bit is as easy to upset as a flip-flop bit; a real regfile is often built differently, and the paper must say so.
- **Workload effect.** It passes the corrected limit for regfile, control and memif, but not for alu, decoder or pc. The regfile rate ranges from 15.2% (W2) to 43.2% (W4). A candidate explanation, not yet measured: a register matters only while it holds a value that will be read later, and that time differs per workload, while the PC is in use all the time.
- `bad_addr` was raised in 1,731 crash, 475 SDC, 390 hang and 129 masked runs.

**Gate 2 status:** criterion met 6 Nov; signed off by Boniface 7 Nov, three weeks before the Fri 27 Nov deadline.

### 6.6 E2: protection compared (RQ2)
**Design** (`experiments/e2.yaml`): 6 variants × W1, W4 × 8 cells (7 units + `chip`, a flip anywhere in the core) × 2,401 = 230,496 runs. Started 12 Dec, interrupted by a session end, resumed 19 Dec with the same seeds. Integrity: 230,496 unique runs, 2,401 in each of 96 cells, 0 not_injected.

**Table 2. E2: one upset anywhere in the core (`chip` cell, 2,401 runs per cell)**

| variant | fault sites | W1 chip failure % | W1 weight vs H0 | W4 chip failure % | W4 weight vs H0 | Yosys cells | flip-flops | SKY130 cell area µm² | power mW | setup slack at 25 ns, tt / ss (ns) |
|---|---|---|---|---|---|---|---|---|---|---|
| H0 none | 1,567 | 31.3 [29.5, 33.2] | 1.000 [0.888, 1.126] | 34.1 [32.2, 36.0] | 1.000 [0.895, 1.118] | 9,230 (1.00×) | 1,565 | 97,433 (1.00×) | 5.82 (1.00×) | +11.83 / -1.34 |
| H1 regfile parity | 1,598 | 4.0 [3.3, 4.9] | 0.132 [0.102, 0.170] | 5.7 [4.8, 6.7] | 0.170 [0.136, 0.211] | 9,732 (1.05×) | 1,596 | 101,345 (1.04×) | 6.78 (1.17×) | +7.46 / -3.09 |
| H2 regfile SEC-DED | 1,784 | 4.7 [4.0, 5.7] | 0.173 [0.136, 0.219] | 5.3 [4.5, 6.3] | 0.178 [0.142, 0.223] | 11,368 (1.23×) | 1,782 | 115,165 (1.18×) | 11.19 (1.92×) | +6.86 / -4.72 |
| H3 TMR PC + control | 1,731 | 25.4 [23.7, 27.2] | 0.899 [0.791, 1.021] | 29.0 [27.2, 30.8] | 0.940 [0.835, 1.058] | 9,687 (1.05×) | 1,738 | 106,824 (1.10×) | 6.52 (1.12×) | +8.75 / -0.92 |
| H4 = H2 + H3 | 1,948 | 2.2 [1.7, 2.8] | 0.086 [0.062, 0.119] | 2.0 [1.5, 2.7] | 0.074 [0.053, 0.104] | 11,951 (1.29×) | 1,955 | 124,574 (1.28×) | 10.33 (1.78×) | +6.07 / -5.66 |
| H5 full TMR | 4,704 | 0.0 [0.0, 0.2] | 0.000 [0.000, 0.016] | 0.0 [0.0, 0.2] | 0.000 [0.000, 0.015] | 28,199 (3.06×) | 4,695 | 286,973 (2.95×) | 17.77 (3.06×) | +12.17 / +0.05 |

Weight = failure rate × fault sites (expected failures per unit time if every flip-flop is equally likely to be upset), relative to H0; interval conservative (low/high ends combined). Cost columns relative to H0 in brackets.

- **Selective protection works when it covers the register file.** H4 leaves 0.086 [0.062, 0.119] of H0's failure weight on W1 and 0.074 [0.053, 0.104] on W4.
- **H3 alone gives no measurable gain** (both intervals include 1): the most fragile bits are a small target.
- **H5:** 0 failures in 38,416 runs (all its cells).
- **H1 and H2 are not separated in failures**, but H1 stops the program on 28% (W1) and 37% (W4) of all upsets.
- Per-unit rates for every variant: `studies/seu/paper/tables.md`, Table 3.

### 6.7 E5: does H4 hold on another program?
W1 and W4 are the workloads on which the register file fails most, which favours H4. E5 (added 22 Dec, not in the original plan) ran H0 and H4 on W2, `chip` cell, 9,604 runs each = 19,208 runs, with predictions approved by Boniface beforehand.

**Table 5. H4 against H0 on three workloads (`chip` cell)**

| workload | runs per variant | H0 weight | H4 weight | H4 / H0 |
|---|---|---|---|---|
| W1 (E2) | 2,401 | 490.1 [461.6, 519.6] | 42.2 [32.2, 55.1] | 0.086 [0.062, 0.119] |
| W4 (E2) | 2,401 | 533.9 [504.6, 563.9] | 39.8 [30.1, 52.4] | 0.074 [0.053, 0.104] |
| W2 (E5) | 9,604 | 253.4 [242.1, 265.1] | 40.4 [35.2, 46.3] | 0.159 [0.133, 0.191] |

H4 leaves about the same absolute amount on all three; what differs is how much H0 had to lose.

### 6.8 SKY130 layouts (`make synth VARIANT=hN RUN=1`, `results/sky130_h*.json`)
LibreLane 3.0.17, sky130_fd_sc_hd, 25 ns clock. All six layouts have 0 design-rule, layout-versus-schematic and antenna errors. Area, power and slack are in the table of section 6.6.

- **Power is indicative only:** typical corner, default switching activity, no workload trace.
- **No maximum clock is reported.** All variants meet 40 MHz at the typical corner; at the slow corner (100 °C, 1.60 V) H0–H4 miss it and H5 passes by 0.05 ns. The worst path of H0–H4 ends at a pin and contains an assumed 5 ns pin delay, and once 25 ns is met the tools stop optimising.
- **Tool problem fixed:** LibreLane's default wire-length limit of 0 made OpenROAD insert thousands of buffers; it is now set to 1,000 µm (`docs/learning/phase7.md`).

### 6.9 E3: is a small campaign enough? (RQ3)
H0, PC unit, W2, 20,000 runs.

**Table 4. E3: PC unit on W2, 1,068 vs 20,000 runs**

| campaign | runs | failure % [95% Wilson] | half-width | runs per PC bit (median) |
|---|---|---|---|---|
| E1 | 1,068 | 47.0 [44.0, 50.0] | ±2.99 | 17 |
| E3 | 20,000 | 45.7 [45.0, 46.4] | ±0.69 | 322 |

Across the 62 PC bits (E3): chi-square = 12753, dof 61, p < 1e-300.

The small campaign was enough to separate the most vulnerable units. The large one resolves single bits: flips in `reg_next_pc` bits 9 and up fail about 91% of the time, in `reg_pc` about 6% (except bit 1, 60%).

### 6.10 Predictions for E2, E3 and E5
All were committed before their runs (`hypotheses.md`). E2's and E3's were shown to Boniface only afterwards; E5's were approved first.

| Campaign | Supported | Not supported |
|---|---|---|
| E2 | P2, P3, P4, P5, P6, P8 | **P1:** H1's detections exceed H0's failure rate on W4 but not measurably on W1. **P7:** H0 > H3 and, on W1, H1 > H4 are not separated. |
| E3 | Q1, Q2 | **Q3:** the bits differ, but only 23 of 62 small-campaign intervals were wider than ±15 points, not most. |
| E5 | S1, S2, S3 | **S4:** H0's rate 16.17% [15.45, 16.92] excludes the 15.2% calculated from E1. The rule ignored E1's own uncertainty (about ±1.4 points). |

---

## 7. Reproducibility

### 7.1 Tool versions (`docs/environment.md`, recorded 2026-10-08)

| Tool | Version |
|---|---|
| Verilator | 5.052 |
| Icarus Verilog | 13.0 |
| Yosys | 0.69+post |
| RISC-V GCC | riscv64-unknown-elf-gcc 16.1.0 |
| GNU binutils (objcopy) | 2.46 |
| cocotb | 2.1.0 |
| Python | 3.9.6 (venv `~/.venv`); packages pinned in `platform/requirements.lock` |
| Host | macOS 27.0.1, Apple M5, 10 cores |
| LibreLane | 3.0.17 (nixpkgs build, `~/eda/librelane-3.0.17`) |
| SKY130 PDK | `8afc8346a57fe1ab7934ba5a6056ea8b43078e71`, in `~/.ciel` |
| PicoRV32 | `ef203c2` |

Known environment issues: no waveform viewer installed. Always use `~/.venv/bin/python -m pip`, never `~/.venv/bin/pip` (points at a different Python).

### 7.2 Commands

```sh
make clean && make gate1        # full Gate 1 check from scratch (golden + lockstep)
make golden                     # W1-W5 vs Python references + cycle budget; writes golden_runs.json
make lockstep                   # RTL vs ISS, all workloads + platform tests
make lockstep W=w2_qsort        # one workload
make sim PROG=hello             # one program; expect OUT 00c0ffee, DONE cycles=191
make wave PROG=w2_qsort         # same, with a VCD dump
make golden STUDY=seu           # explicit study selection

make ffs                        # Yosys flip-flop list -> studies/seu/targets/ff_list_<variant>.json
make targets                    # check the target descriptor soc_h0.yaml
make fi                         # build the fault-injection harness (obj_dir_fi/Vinject)
make fi-test                    # injector, classifier, planner, variant and demo tests (71)
make stats-test                 # statistics tests (16)
make smoke                      # 70-run smoke campaign on W2
make campaign EXP=e1 CONFIRM=1  # E1, 37,380 runs (> 1,000 runs needs CONFIRM=1)
make rates EXP=e1               # failure rates, Wilson intervals, chi-square
```

Added since v2 (most targets take `VARIANT=h0..h5`):

```sh
make demo                       # the same bit flip in H0, H1, H2, H5, live
make campaign EXP=e2 CONFIRM=1  # also e3, e5
make verdicts                   # judge the E1, E2, E3 and E5 predictions
make figures                    # redraw all figures from the results
make paper-check                # recompute every number in the paper's text
make cells VARIANT=h4           # generic Yosys cell counts
make synth VARIANT=h4 RUN=1     # SKY130 mapping + full LibreLane layout (about 10 minutes; H5 about 25)
```

### 7.3 Adding a workload
Add `studies/<study>/sw/x.c` and one function in `studies/<study>/sw/ref/workloads.py`. Any change to W1–W5 after Gate 1 needs a dated entry in `decisions.md`.

---

## 8. Status of the plan

### 8.1 Experiments

| ID | Design | Runs | Status |
|---|---|---|---|
| E1 | H0, 5 workloads × 7 units × 1,068 (RQ1) | 37,380 | Done 6 Nov (6.5) |
| E2 | H0–H5, W1 and W4, 8 cells × 2,401 (RQ2) | 230,496 | Done 19 Dec (6.6) |
| E3 | H0, PC unit, W2 (RQ3) | 20,000 | Done 12 Dec (6.9) |
| E5 | H0 and H4, W2, whole core × 9,604 | 19,208 | Done 22 Dec (6.7) |
| E4 (optional) | Faultergeist random vs physics-timed | — | Not done |
| **Total** | | **307,084** | |

**Sample sizes** (Leveugle et al., p = 0.5, 95% confidence): 1,068 → ±3%, 2,401 → ±2%, 9,604 → ±1%.

### 8.2 Deliverables
Built: figures and tables from code, paper draft (`studies/seu/paper/paper.md`), README, command-line demo.

**Not built**, although named in earlier plans: the SwiftUI visualizer, the trace/diff export, `viz/` and `web_export/`, and an IEEE-format version of the paper. The demo video was made on 23 Dec 2026 (`studies/seu/film/`, `make film`), and a browser-based 3D explorer (`studies/seu/explorer/`) was added.

### 8.3 Known limits (paper, section 5)
- Simulation only; single bit flips; RAM assumed protected; every bit assumed equally likely to be hit.
- Variants compared on W1 and W4, plus H4 on W2. No protected variant was measured on W3 or W5.
- One layout per variant, one clock target, power without a workload trace.

---

## 9. Not recorded in the repo
- Full-text literature review. The paper's related-work section cites 15 studies, based on their abstracts; every DOI was matched in Crossref (`docs/learning/phase9.md`).
- Faultergeist cross-check on one workload (a Gate 2 item in the guide).
