# Phase 6 walkthrough: hardening variants H1–H5 (Gate 3)

Goal: build five protected versions of the core, prove each one still runs every program
exactly like H0, and make sure synthesis keeps the protection. Commands (all take
`VARIANT=h0..h5`): `make golden`, `make lockstep`, `make ffs`, `make targets`, `make fi`,
`make cells`, `make variant-diff`, and `make fi-test` (all variants).

---

## 1. The five variants in plain words

| Variant | What is added | What one upset does now |
|---|---|---|
| H1 parity | 1 extra bit per register: "is the number of 1s even?" | Caught when the register is **used**: the run stops as `detected` (it cannot be fixed, only noticed). |
| H2 SEC-DED | 7 extra bits per register (Hamming code + overall parity) | Fixed on every read: the core never sees the wrong bit. Two wrong bits in one word would be detected. |
| H3 TMR on PC + control | 3 copies of the 84 PC and control-state flip-flops, plus a vote | The wrong copy is out-voted (2 against 1) and repaired at the next write. |
| H4 = H2 + H3 | both | Register file, PC and control are all covered. |
| H5 full TMR | 3 whole cores + a vote on every output | Any single upset is out-voted. Costs about 3× the hardware. |

E1 told us where the failures come from: per chip, about 77% from the register file, 11% from
PC + control, the rest from decoder, ALU and memory interface. H4 is "selective": it protects
the parts that matter most and leaves the rest. E2 measures whether that pays off.

## 2. Never editing PicoRV32: `studies/seu/rtl/variants/make_core.py`

We may not edit `platform/rtl/picorv32/picorv32.v` (pinned upstream). So H1–H4 are **generated
copies**: the script reads the upstream file and makes a few exact text replacements. Every
replacement must match **exactly once**, or the script stops (try it: section 6, task 1). So if
PicoRV32 ever changed, we would get an error, not a half-converted core.
`make variant-diff VARIANT=h3` prints every change.

- **H1/H2** use a hook PicoRV32 already has: if the macro `PICORV32_REGS` is defined, the core
  uses an external register-file module instead of its own array (picorv32.v line 51; the
  instance is at line ~1376). Our modules are `regs_parity.v` and `regs_secded.v`. The script
  adds three ports: `ren1`/`ren2` ("the core is using this value now") and `err`.
- **H3** turns each protected `reg x` into `x_tmr_a/b/c` plus a wire `x` = majority vote, and
  every line `x <= e;` into `begin x_tmr_a <= e; x_tmr_b <= e; x_tmr_c <= e; end`. The rest of
  the core reads `x` as before, so it now reads the vote. 95 assignment lines were converted, the
  same number we counted by searching the upstream file.
- **H5** needs no change to PicoRV32: `tmr_core.v` instantiates it three times and votes.
  `soc.v` uses a macro `SEU_CORE` (default `picorv32`) so H5 can swap in the wrapper.

**Majority vote of three bits:** `(a & b) | (a & c) | (b & c)`. It is 1 when at least two
inputs are 1. Try all 8 combinations on paper: one wrong input never changes the answer.

## 3. Why the parity check is "gated"

PicoRV32 reads two registers **every cycle**, whatever the instruction. For `addi x5, x6, 12`,
the "rs2" field is really part of the immediate 12, but the register file still reads some
register. If parity were checked on every read, an upset in a register nobody uses would be
"detected", even though the program would have been fine. So the check only counts when the
core really copies the value into `reg_op1`/`reg_op2` (state `ld_rs1`, for the instruction
types that use rs1/rs2). We wrote that rule by reading the `cpu_state_ld_rs1` case of
picorv32.v (lines ~1580–1760). The generated core contains a **self-check** that compares our
rule with PicoRV32's own debug flags `dbg_rs1val_valid`/`dbg_rs2val_valid` every cycle and
stops the simulation (`$fatal`) on any difference. All golden and lockstep runs pass with it on,
and a deliberately broken rule trips it.

When the check fires, the run stops with status `detected`. A real system would raise a trap
or restart the program. We count it separately from failures.

## 4. Two traps in synthesis (both found and fixed on 12 Dec)

1. **Yosys merged the TMR copies back into one.** Three flip-flops with the same input are, to
   an optimiser, the same flip-flop (`opt_merge`: "merge identical cells"). Our first flip-flop
   list for H3 had one `trap` flip-flop instead of three. `(* keep *)` on the reg keeps the
   *wire*, not the flip-flop. Fix in `list_ffs.py` and `cells.py`: after `proc; flatten`, put
   `keep` on every flip-flop that drives a `(* keep *)` reg (`setattr -set keep 1 w:* a:keep %i
   %ci1 c:* %i`). Check: H3 now has 252 PC/control flip-flop bits = 3 × 84. H0's list did not
   change at all (byte-identical file).
2. **Yosys removed the whole parity checker.** The error flag `seu_err` went nowhere, so
   synthesis deleted the logic and the parity bits: H1 had exactly H0's flip-flop count. Fix:
   `seu_err` is now an output port of the core (in real hardware it goes to a trap/reset
   controller anyway). H1 now has 1,596 flip-flops = H0 + 31 (one per register x1..x31).

Lesson: **always check that synthesis kept what you added.** Count the flip-flops.
For H5, the three cores are marked `(* keep_hierarchy *)`, so they stay separate sub-modules,
and `list_ffs.py` now walks into kept sub-modules (names like `cpu.cpu_a.reg_pc`).

## 5. Checks every variant passed

| Check | Command | Result (12 Dec) |
|---|---|---|
| Same outputs and **same cycle count** as H0, all 5 workloads | `make golden VARIANT=hN` | 5/5 for H1–H5 |
| Instruction-by-instruction match with the ISS (H5: core `cpu_a`) | `make lockstep VARIANT=hN` | 7/7 for H1–H5 |
| Every flip-flop bit in exactly one unit | `make targets VARIANT=hN` | PASS for H1–H5 |
| Each variant fixes what it promises, and only that | `make fi-test` | 58 passed |

The behaviour tests (`studies/seu/rtl/variants/test_variants.py`) use flips that we first
showed **break H0** on W2 at cycle 10,000 (x8 bit 3 → wrong answer; `reg_next_pc` bit 20 →
trap; `cpu_state` bit 0 → hang), then check each variant: parity → `detected`; SEC-DED →
correct answer, even when the flipped bit is a check bit; TMR → correct answer. One test
checks the selective part: H3 does **not** protect the register file, so x8 bit 3 still
gives a wrong answer there.

Fault sites (flip-flop bits that can be hit): H0 1,567 · H1 1,598 · H2 1,784 · H3 1,731 ·
H4 1,948 · H5 4,704. Protection adds bits, and every added bit can be upset too.

## 6. Do it yourself

1. **Make the generator refuse.** On a `play/` branch, in `make_core.py` change the string
   `"\treg [7:0] cpu_state;\n"` to `"\treg [7:0] cpu_statex;\n"`, then run
   `python studies/seu/rtl/variants/make_core.py h3 /tmp/x.v`.
   *Expect:* `make_core: cpu_state declaration: expected 1 match, found 0`. Undo with `git restore`.
2. **Read the diff.** `make variant-diff VARIANT=h1 | head -80`. Find the three new ports and
   the gating wires. *Expect:* `.ren1(seu_rs1_used)`, `.ren2(seu_rs2_used)`, `.err(seu_err)`.
3. **Predict, then flip.** Predict the result of flipping bit 20 of `reg_next_pc` at cycle
   10000 on W2 in H0 and in H3 (copy a). Then run
   `./obj_dir_fi/Vinject +hex=build/seu/w2_qsort.hex +max_cycles=67600 +sig=cpu.reg_next_pc +bits=20 +cycle=10000`
   and the same with `./obj_dir_fi_h3/Vinject` and `+sig=cpu.reg_next_pc_tmr_a`.
   *Expect:* H0 `trap` after 10,010 cycles; H3 `done`, outputs `["9c86f267"]`, 33,800 cycles.
4. **SEC-DED by hand.** In `regs_secded.v`, data bit 0 sits at position 3 (binary 011). If only
   that bit flips, which check bits disagree, and what is the syndrome?
   *Expect:* check bits 1 and 2 → syndrome 3, so the decoder flips position 3 back.
   Then run test `test_h2_secded_corrects` (`make fi-test`) to see it on the real design.

## 7. Sources

- **PicoRV32 source** (platform/rtl/picorv32/picorv32.v): `PICORV32_REGS` hook, line 51 and
  the instance at ~1376; `cpu_state_ld_rs1` case ~1580–1760; README section "ENABLE_REGS_DUALPORT".
- **R. W. Hamming (1950)**, "Error Detecting and Error Correcting Codes", *Bell System Technical
  Journal* 29(2). doi:10.1002/j.1538-7305.1950.tb00463.x
- **R. E. Lyons, W. Vanderkulk (1962)**, "The Use of Triple-Modular Redundancy to Improve Computer
  Reliability", *IBM Journal of Research and Development* 6(2). doi:10.1147/rd.62.0200
- **Yosys manual**: command help for `opt_merge` ("merge identical cells") and `flatten`
  ("cells and/or modules with the 'keep_hierarchy' attribute set will not be flattened"):
  `yosys -h opt_merge`, `yosys -h flatten`, or https://yosyshq.readthedocs.io (Command reference).
