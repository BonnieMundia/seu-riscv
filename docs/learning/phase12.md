# Phase 12: the film, one flipped bit from board to transistor

`make film` rebuilds `studies/seu/film/bitflip.mp4` (about 10 minutes on the MacBook Air, with a rest after every frame; needs `make board` once).

## The story is one real run
Program W2 (sorting). At clock cycle 10,000 bit 3 of register x8 flips from 0 to 1.

| Chip | Result | Meaning |
|---|---|---|
| Healthy | 9C86F267 | Right |
| H0, unprotected | A5ABA7B0 | Wrong, and nothing warned about it |
| H2, corrects register bits | 9C86F267 | Right |

One run is an example, not a rate. For rates use the paper's tables.

## What is real, what is illustration
- **Real:** every metal shape (finished SKY130 layout), the layer heights (from the PDK), which flip-flop is hit,
  which cells are wrong in which cycle, both results, how a TIL311 draws each digit.
- **Illustration:** board, package, bond wires, the particle and its sparks, all colours. In the middle shot
  the layers are lifted off so that you can see in. Time is stretched: the spread is shown at uneven speed.

## The files
| File | What it does | What breaks without it |
|---|---|---|
| `extract_run.js` | Runs the finished chips with the hit; notes the wrong cells at 102 moments | The red cells would be invented |
| `extract_layout.py` | KLayout cuts out 68 x 48 micrometres around the flip-flop, and makes the die pictures | No chip to fly into |
| `film.py` | Blender builds and renders one shot | No pictures |
| `film_cut.py` | Joins the shots and writes the captions, numbers taken from the run | No film |

**Why the error first hides, then explodes.** For about 80 cycles only 1 to 50 of 8,934 cells differ: the bad
bit just sits in x8. Later the program uses x8, takes a different path, and almost 2,000 cells differ. It is
like a wrong entry in a routing table: harmless until a packet needs that route.

## Explore the scenes in Blender
`make film-blend` (under a minute) saves `board_and_package.blend` and `chip_layers.blend` in `studies/seu/film/`.
They are not on GitHub (36 MB, and the command recreates them). The movement in them is ordinary keyframes.
Layer names in the chip file: `diff` and `poly` make the transistors, `li1` and `met1`-`met5` are wires from
bottom to top, `licon`, `mcon`, `via`-`via4` join them. A star (`li1*`) marks the struck flip-flop.
What breaks without it: nothing in the film; you just cannot click on things.

## Do it yourself
1. **Look at the numbers.** Run `node studies/seu/film/extract_run.js`. The pairs read "cycles after the hit :
   wrong cells / wrong memory words". Predict where the memory first goes wrong. Expected: after about 380 cycles.
2. **Another bit.** Change `cpuregs[8]:3` to `cpuregs[8]:4` and run it again. Predict: is H2 still right?
   Expected: yes, H2 corrects any single register bit. H0 may be right or wrong. Undo with `git restore`.
3. **One picture.** `blender -b --python studies/seu/film/film.py -- chip 35 60` renders six small test frames into
   `build/seu/film/test_chip/`. Expected: under 15 seconds.

## Sources
- SKY130 PDK, `libs.tech/magic/sky130A.tech`, the `height` lines (layer heights).
- TI TIL311 datasheet SODS001D, page 2 (dot patterns).
- Blender Python API, KLayout `LayoutView` and `Region` classes (used through the installed versions 5.3.1, 0.30.14).
