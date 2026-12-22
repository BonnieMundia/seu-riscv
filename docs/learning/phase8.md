# Phase 8: the live demo (Gate 4)

`make demo` flips **the same register bit at the same moment** in four versions of the CPU while
they run quicksort (W2), and prints what happened. It takes under a second once built (the first
build of the four simulators takes longer). Each line is a real simulation run at that moment.

| Version | What you see with the default hit | Why |
|---|---|---|
| H0 no protection | wrong answer, no warning | The bad value was used in the sort. This is silent data corruption, the worst case. |
| H1 parity | caught, 33 cycles after the hit | The parity check fails when the register is next *used*. It knows something is wrong, not which bit. |
| H2 error correction | correct answer | Seven extra bits locate the flipped bit, so it is repaired on every read. |
| H5 three CPUs | correct answer | One CPU goes wrong and the other two outvote it. |

## How it works: `studies/seu/demo/demo.py`

- It uses the same injector (`platform/fi/injector.py`) and the same `classify()` as the campaigns, so
  the demo cannot disagree with the study's rules.
- `site()` finds the flip-flop that holds "data bit 3 of x8" in each version. **In H2 that is not
  bit 3 of the stored word**: check bits sit at positions 1, 2, 4, 8, 16 and 32, so data bits 0, 1, 2, 3
  are at 3, 5, 6, 7. Without this step the demo would flip different bits and compare unlike things.
- It runs each version without a hit first, so "correct answer" is compared with a fresh run.
- `explain()` says "corrected" or "outvoted" **only if the same hit broke H0**. If H0 also survived, the
  honest message is that the flip was harmless.

`test_demo.py` (part of `make fi-test`) checks the four outcomes, and that exactly the intended bit
changed in every version. If the core or the program changes, the test fails before your talk does.

## Giving the demo

- `make demo ARGS=--step` waits for Enter before each version, so you can ask "what will happen?"
- Let someone choose: `make demo ARGS="--reg 5 --bit 31 --cycle 20000"`. Try it beforehand: on W2 only
  about 15% of register-file flips cause a failure (E1), so most choices are harmless on H0. That is
  a result worth explaining: most hits land in a register that is rewritten before it is read.
- Be ready for "so H5 is best?" H5 costs 2.95× the cell area. And for "does one hit prove it?" No: the
  rates come from 230,496 runs, not from this.

## Do it yourself

1. **Predict, then run** `make demo ARGS="--reg 20 --bit 7"`. Is x20 used by quicksort? Search for
   `s4` (x20's other name) in `build/seu/w2_qsort.dis`. Expected: harmless in all four versions. The start-up
   code sets it to 0 once (`li s4,0`) and nothing reads it again.
2. **Find a false alarm.** Run `make demo ARGS="--reg 10 --bit 18 --cycle 14320"`. Expected: H0 gives the
   correct answer, but H1 still stops. Parity cannot tell that this bit would not have mattered.
   How often does that happen? Compare H1's detected rate with H0's failure rate in Table 3.
3. **Break the mapping (then `git restore`).** In `site()`, use `bit` instead of `SECDED_POS[bit]` for h2
   and run `~/.venv/bin/python -m pytest -q studies/seu/demo`. Expected: the bit test fails for h2.
   Does the default demo still look right? Why is that dangerous?

## Sources
- The mapping and the correction: `studies/seu/rtl/variants/regs_secded.v` (header comment, `encode`,
  `decode`), after R. W. Hamming, "Error detecting and error correcting codes", Bell System Technical
  Journal 29(2), 1950, doi:10.1002/j.1538-7305.1950.tb00463.x (checked for phase 6).
- Rates quoted here: `studies/seu/paper/tables.md`, Tables 1–3.
