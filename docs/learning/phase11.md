# Phase 11: a circuit board for the chip, in KiCad

`make board` rebuilds everything. To look around, open `studies/seu/board/seu_board.kicad_pro` in KiCad.

**This is a concept board.** The chip was never manufactured, so its package and pin order are ours to
choose. The other parts are real, with real pin numbers. The board has not been built or simulated.

## What is on it
| Part | Job | Without it |
|---|---|---|
| U1 | Our processor in a 144-pin ceramic package | Nothing computes |
| U2, U3 | Two 16-bit memories side by side, 32 bits wide | No program, no data |
| DS1-DS8 | One hex digit each; every digit remembers its 4 bits | You cannot read the answer |
| U7 | Drives the "remember now" signal to all eight digits | One weak pin drives eight inputs |
| J1, U4, U5 | USB-C 5 V in, turned into 3.3 V (pads, memory) and 1.8 V (core) | No power |
| X1 | 10 MHz clock | Nothing moves |
| SW1, R4, C6, U6 | Reset button; R4 and C6 also hold reset for a moment at power-on | Random start state |
| C7-C25 | Tiny energy stores beside the supply pins | Voltage dips at every clock edge |

Think of it as a small network: U1 is the only talker that chooses an address, D0-D31 is a shared
segment, and chip-enable and strobe lines say who may listen or answer.

## Four copper layers
Top and bottom carry signals. Inner layer 1 is solid ground. Inner layer 2 carries the supplies, cut into
3.3 V, 5 V and 1.8 V areas. A via is a plated hole that joins layers.

## The files
| File | What it does | What breaks without it |
|---|---|---|
| `design.py` | The only place with parts, connections, positions | No board |
| `make_sch.py` | Draws the schematic | Nothing to check the copper against |
| `make_models.py` | 3D shapes of the CPU package and the display | Two parts invisible in 3D |
| `make_pcb.py` | Places parts, adds copper areas; reads connections back from the schematic | No layout |
| `route.cpp` | Finds a path for every wire | 217 connections by hand |
| `check.py` | The proof (below) | "Looks right" is all you have |

**How the router works.** It is like routing with link costs that react to congestion. In round one every
wire takes its cheapest path, even through another wire. Shared spots then get dearer and the wires
involved are laid again. After 17 rounds nothing is shared.

## How we know it is right (`make board-check`)
1. All 349 pins in the schematic are connected as `design.py` says.
2. KiCad's electrical rules: 0 findings. 3. KiCad's board rules: 0 findings (warnings included).
4. Three deliberate faults (a cut wire, a shifted wire, two swapped data lines) are all found.

**What this does not show:** signal timing, heat, supply noise, or that a factory would accept it. KiCad
also leaves 5 minor board rules and 4 minor schematic rules off by default; we did not turn them on.

## Do it yourself
Undo each one with `git restore studies/seu/board` (after the board is committed) or by reversing the edit.
1. **Follow one wire.** In the PCB editor click the pad of D0 at U1 (pin 72) and press the `` ` `` key.
   Predict which parts light up. Expected: U1, U2 and DS8 only.
2. **Break a rule.** Drag C13 up onto X1, then Inspect > Design Rules Checker. Expected: at least a
   "courtyards overlap" error. Close without saving.
3. **Change a value.** In `design.py` set `R5` to `"1k"` and run `make board`. Expected: DONE would glow
   dimmer, the wiring is the same, and the check still passes.
4. **Think.** Why may D0 and D1 be swapped at a memory chip but not at a display? Expected: memory gives
   back each bit on the pin where it was stored; the display gives each pin a fixed weight (1, 2, 4, 8).

## Sources
- TI, *TIL311 Hexadecimal Display With Logic*, SODS001D: "mechanical data" (pins, sizes), "recommended
  operating conditions" (50 ns, 40 ns). The part is obsolete; a real build would need old stock.
- ISSI, *IS61WV6416BLL* datasheet, April 2019: "Pin Configurations", 44-pin TSOP-II.
- KiCad 10 part libraries (CC-BY-SA 4.0 with an exception for designs that use them).
- Router idea: McMurchie and Ebeling, "PathFinder", FPGA 1995 (cited from memory, not re-read).
