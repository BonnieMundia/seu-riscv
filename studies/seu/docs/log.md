# Weekly log

Format per entry: done · numbers · blockers · next.

## Week 0 (to 2026-10-11)
- Done: toolchain installed (steps 1–8); repo created with folder layout, CLAUDE.md, environment.md, decision log.
- Numbers: —
- Blockers: LibreLane install not found on this machine; no waveform viewer installed.
- Next: Phase 1 hello-world SoC on Verilator.

## Week 1 (2026-10-12 – 2026-10-16) — started early, 2026-10-08
- Done: Phase 1 hello-world SoC. rtl/soc.v (PicoRV32 RV32I + 64 KB RAM + out/done ports), tb/tb_soc.v, sw/ (crt0.S, link.ld, hello.c), Makefile (`make sw`, `make sim`, `make wave`, `make clean`).
- Numbers: hello-world prints OUT 00c0ffee, DONE cycles=191 (Verilator 5.052); Icarus 13.0 gives the identical result (191 cycles). Hang path (+max_cycles=100) and trap path (ebreak, TRAP cycles=7) both checked.
- Blockers: none for Phase 1. LibreLane install still not found; no waveform viewer installed.
- Done (later 2026-10-08): CLAUDE.md now asks for trainer/supervisor style; docs/learning/phase1.md written (file-by-file explanation, 6 exercises, sources, viva questions). Remote set to github.com/BonnieMundia/seu-riscv.
- Numbers: hello-world = 44 executed instructions; PicoRV32 README CPI table predicts 141 cycles; waveform shows 48 memory transfers with 1 wait cycle each -> 141 + 48 + ~2 start-up ≈ 191 measured.
- Blockers: push needs GitHub authentication on this Mac (no gh, no SSH key, no credential helper); LibreLane launch command unknown.
- Next: push; Boniface works through phase1.md exercises; Phase 2 workloads W1–W5; papers 1–5.
- Done (2026-10-12): single working copy at ~/Documents/GitHub/seu-riscv (old copy to Trash). Phase 1 exercises 1-2 done + answer key. Phase 2 started: sw/common.h, W1 matmul, Python reference sw/ref/workloads.py, `make check`, docs/learning/phase2.md.
- Numbers: W1 = OUT 36c7bde8, 147,409 cycles (Verilator = Icarus), matches Python reference. Signed-input W1 was 344,337 cycles (rejected).
- Next: W2 quicksort (Claude), W3 CRC-32 (Boniface writes, Claude reviews), W4 attitude filter (Claude), W5 ADS-B CRC-24 (Boniface).

## Week 4 (2026-11-02)
- Done: coordination folder + HDC worktree + migration plan (docs/platform.md); W2, W3, W4, W5; Python RV32I golden ISS; cocotb lockstep RTL-vs-ISS; isa_test (all 37 RV32I instructions); docs/learning/phase3.md.
- Numbers: cycles W1 147,409 · W2 33,800 · W3 119,032 · W4 192,392 · W5 150,997; lockstep PASS on all + isa_test.
- Blockers: none. Gate 1 criterion met on Mon 2 Nov (4 days early), awaiting Boniface review.
- Next: Boniface reviews W2-W5 + phase3.md; Mon 9 Nov platform migration (docs/platform.md); then injector in platform/fi.
- (later 2026-11-02) Gate 1 signed off by Boniface. Platform migration done the same day (≤ 1 day timebox held): all golden/lockstep checks identical after the move. Next: injector in platform/fi (descriptor model), Yosys FF listing → SoC target descriptor.
- (later 2026-11-02) G2 step 1: Yosys FF list (make ffs: 647 FF bits, 98 signals, regfile + RAM memories) and SEU target descriptor H0 (make targets: 1,567 fault sites in 7 units, strict check, 4 negative tests caught). soc.v synthesis guard; gate1 still identical. Next: Verilator VPI injector (one run = one flip, one JSON line).
- (later 2026-11-02) G2 step 2: VPI injector built and tested (make fi, make fi-test: 11/11 injector tests; fault-free = golden on W1–W5, ~0.01 s/run). Classifier left as exercise for Boniface (12 tests, spec in classify.py). Next: campaign runner (sampling, multiprocessing, CSV per results schema), then smoke campaign ≤ 100 runs.
- (later 2026-11-02) G2 step 3: campaign runner + make smoke / make campaign EXP=… (6 planner tests). Full chain checked once with a private reference classifier (70 runs, 0.2 s on 8 workers; resume, >1,000 guard and lock all work); that output was deleted. Waiting on Boniface's classify() for the first real smoke run. Next: hypotheses.md for E1, stats (Wilson intervals), then ask approval for E1 (5 × 7 × 1,068 = 37,380 runs).
- 2026-11-06 G2 step 4: rates.py + 15 tests (make stats-test, make rates EXP=x); E1 experiment file; hypotheses.md drafted (DRAFT, not fully blind: a dozen single flips and the 70-run plumbing check were seen first). No campaign run. Blocked on Boniface: classify(), review of hypotheses.md. G2 due Fri 27 Nov.
- 2026-11-06 G2 step 5: classifier in; first real make smoke (70 runs on W2, plumbing only, not a result): resume works, delete + rerun gives a byte-identical sorted CSV, rates.py runs on it. Waiting on Boniface: hypotheses review, E1 approval.
- 2026-11-06 E1 done: 37,380 runs in 119 s, integrity checks clean, 350/350 sample rows replayed identically. H1-H7 all supported (not fully blind; see hypotheses.md). G2 criterion met, waiting for Boniface's sign-off. Next: H1-H5 variants + E2/E3 (G3, 18 Dec); LibreLane not installed yet (ask first).
- 2026-11-07 Gate 2 signed off by Boniface (3 weeks before the 27 Nov deadline). make fi-test 29 passed, make stats-test 15 passed at 403d2ae. Next: H1 regfile parity variant, then H2–H5, E2/E3 for G3 (Fri 18 Dec).
- 2026-12-12 G3 step 1: variants H1–H5 built (make_core.py, regs_parity.v, regs_secded.v, tmr_core.v); all pass golden (identical outputs + cycles to H0) and lockstep 7/7; descriptors for all; 25 variant behaviour tests (make fi-test: 58 passed). Two synthesis pitfalls found and fixed (TMR flip-flops merged; parity checker removed). E2/E3 hypotheses committed before running. LibreLane 3.0.17 building from source via Nix (FOSSi binary cache ignored: user not a trusted Nix user).
- 2026-12-19 E2 was interrupted at 207,296/230,496 runs when the previous session ended (12 Dec); CSV checked (no malformed rows), stale lock (pid 75939, not running) removed, campaign resumed (resume skips finished run ids, same seeds).
- 2026-12-19 E2 complete (230,496 runs), verdicts written; figures/tables regenerated; LibreLane smoke-test failure diagnosed (max wire length 0) and fixed; H0 through LibreLane with clean signoff; H1–H5 running; docs/learning/phase7.md.
- 2026-12-22 H5 layout was killed when the 19 Dec session ended; restarted detached, with platform/synth/progress.py as a live progress bar. Timing, power and fig 5 errors found and corrected before anything was committed (decisions.md).
- 2026-12-22 H5 layout done, all six variants clean at signoff; tables, figures, paper draft, README and phase 7 complete. E2 integrity: 230,496 unique runs, 96 cells of 2,401. Tests: fi-test 65, stats + make_core 23, gate1 pass. G3 awaits Boniface's review.
- 2026-12-22 Gate 3 signed off by Boniface (at commit 86b5242). E2/E3 hypotheses were committed before the runs but shown to Boniface only afterwards, with the verdicts.
- 2026-12-22 make demo built and tested; E5 predictions drafted for review; docs/learning/phase8.md.
- 2026-12-22 E5 run (19,208 runs, 28 s, commit 61f132b): S1-S3 supported, S4 not (rule ignored E1's uncertainty; verdict kept). H4 leaves 0.159 [0.133, 0.191] on W2. Paper, README and tables updated: benefit 84-93% depending on the program.
- 2026-12-22 G4: related work, embedded tables, paper-check (0 problems; its test corrupts each covered number). Sentence "small campaign was enough to rank units" corrected: it separates only the top three units.
- 2026-12-22 Gate 4 signed off by Boniface (at a7443ad). E4 (optional, Faultergeist) not done.
- 2026-12-23 Explorer built (studies/seu/explorer/, make explorer). Finished layouts H0-H5 reproduce all 30 golden runs (outputs and cycles). Replay of 3,720 random E2/E5 chip runs (W1, W2): 5 sites do not exist on the chip, 3,699 of the other 3,715 (99.6%) end as in the RTL; 10 of the 16 differences change failure to no failure or back (5 each way). docs/learning/phase10.md.
- 2026-12-23 Board built (studies/seu/board/, make board): 59 parts including 4 mounting holes, 72 nets, 4 layers, 130 x 94 mm. KiCad 10.0.9: 0 electrical and 0 board-rule findings, warnings included; connections equal design.py on all 349 pins; three deliberate faults all found. GLB (30 MB, not committed) opens in Blender 5.3.1 with every part as its own object. docs/learning/phase11.md.
- 2026-12-23 Film built (studies/seu/film/bitflip.mp4, 46 s, 720p, make film). Run shown: W2, cpuregs[8] bit 3 flipped 0 to 1 at cycle 10,000: H0 gives a5aba7b0 (wrong), H2 gives 9c86f267 (right). The chip and answer shots and most of the spread shot were rendered at 1080p and scaled down; the rest at 720p with fewer samples to keep the MacBook cool. docs/learning/phase12.md.
- 2026-12-23 make film-blend: board_and_package.blend and chip_layers.blend, film movement baked to keyframes; reopened and rendered at 3 moments each, same pictures as the film. Not committed (recreatable, 36 MB).
- 2026-12-23 Section 4.4 draft: 3,699/3,715 same outcome; 318 of 323 RTL failures also fail on the netlist, 5 fail only there; differences 9 cpu_state, 7 decoder. fault_check.json now stores outcome pairs; make paper-check covers the section. Waiting for review.
- 2026-12-23 Data package tested: 4 of 4 deliberate faults found; fresh clone + packaged data reproduces all result JSON and figures; make data-replay: 307,084 samples redrawn identically, 400 random runs identical. Not uploaded.
