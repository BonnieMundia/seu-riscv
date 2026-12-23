# Phase 10: the explorer, your chips running in a browser

Open it with `make explorer` (or double-click `studies/seu/explorer/explorer.html`; no internet needed).

## What it is
A 3D page that zooms from a circuit board down to the metal inside one flip-flop. The chip is not an
animation: the browser computes every gate of our finished layout in every clock cycle.

| Part | What it does | What breaks without it |
|---|---|---|
| `build_data.py` | Packs the netlist, placement and cell shapes of H0-H5 into `data/` | Nothing to simulate or draw |
| `engine.js` | Turns the gates into WebAssembly and runs 32 copies at once: copy 0 healthy, the others hit | No live chip, no red "wrong" cells |
| `match_names.py` | Finds which flip-flop is which RTL register bit | You would hit the wrong bit |
| `test_all.js` | The proof (below) | A pretty page that might be lying |
| `scene.js`, `app.js`, `page.html` | Drawing, controls, guided session | No page |
| `build_page.py` | Packs it all into one file, with the study's rates read from `results/` | Numbers copied by hand |

**32 copies at once:** a computer word has 32 bits. Bit 0 of every word belongs to the healthy chip, bit 1
to the hit one, and so on. One AND instruction then works out that gate for 32 chips. A value is wrong
when its bit differs from bit 0.

## How we know it is right (`make explorer-test`, about 1 minute)
- **Golden first:** H0-H5 with W1-W5, 30 runs, all with the right output in the exact cycle count.
- **Faults:** 3,720 random runs from E2 and E5 replayed on the finished chips. 5 aim at flip-flops that
  synthesis removed. Of the other 3,715, 3,699 (99.6%) end the same way as in the study.

The 16 differences: some registers are set to "don't care" in the source, so the simulator and the real
gates may hold different values there. And a hit on the state register can create a state nobody defined;
the RTL then tends to hang, while the gates do something else. Ten of the 16 change a failure into no
failure or back, five each way, so they do not push the failure rate in one direction.

**What this does and does not say:** it supports using RTL injection for this study's rates, on W1 and W2.
It is one sample, not a new campaign. The paper reports it in Section 4.4.

**Why 99.6% alone is not enough:** most hits do nothing, so two simulators agree on them easily. Look at the
323 hits that fail in the study: 318 (98.5%) also fail on the finished chip.

**A trap we hit:** synthesis renumbered the state register. The page showed "Storing to memory" during an
instruction fetch, which was the clue. Comparing every flip-flop with the RTL found and fixed it.

## What is illustration
Board, package, pads, gold wires and the particle. No chip was made. The page says so under "What is real here?".

## Do it yourself
1. Predict, then try: chip H1, program W2, hit register x8 bit 3 at cycle 10,000 (compare `make demo`).
   Expected: "Caught" at cycle 10,033.
2. Open "Many hits" on H0 with W2 and fire about 1,000 hits. Expected: your 95% range usually contains
   the study's 16.2%. Then do H5. Expected: 0 failures. Why is the range not exactly zero wide?
3. Hit a counter bit, then a program counter bit, on H0. Which one ends the program, and why?
4. On a `play/` branch, change `0x71` (AND) to `0x72` (OR) in the `OP` line of `engine.js` and run
   `make explorer-test`. Expected: it fails. Undo with `git restore`.

## Sources
- PicoRV32 source, `platform/rtl/picorv32/picorv32.v`: `cpu_state_*` constants, `mem_wordsize`, `'bx` defaults.
- Yosys manual, command `fsm_recode` (re-encoding of state machines).
- SKY130 cell library files used by our layout: `sky130_fd_sc_hd` `.lib` (what a gate computes) and `.lef` (its shapes).
- WebAssembly core specification, "Binary Format"; WebGL 2.0 specification (Khronos).
