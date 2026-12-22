# Phase 9: checking the paper (Gate 4)

## What was added
- **Related work** (paper, section 2). It says plainly that selective hardening is not new; section 2 ends
  with what this study adds. Be ready to defend that paragraph.
- **Tables inside the paper**: `tables.py` writes each table between `<!-- table N -->` markers, so
  nobody copies numbers by hand.
- **`make paper-check`** (`studies/seu/analysis/check_paper.py`). It rebuilds each phrase that contains a
  result from `studies/seu/results/` and looks for it word for word in the paper. Any other number must be
  on a reviewed list with its source. Without it, one edited digit could reach a reader unnoticed.

A checker that never complains proves nothing, so `test_check_paper.py` changes the last digit of every
number it covers (296 when written), one at a time, and requires a complaint each time.

**What it cannot do:** judge whether a sentence is a fair reading of its number, or check section 2. Those
statements come from the abstracts of the cited papers, not their full text.

## Read these before you defend the paper
1. Maniatakos and Makris 2010, doi:10.1109/VTS.2010.5469589. Our first title was very close to theirs, so ours was
   changed on 22 Dec 2026. Ask: what do
   they rank, how, and what do we measure that they do not?
2. Cheng et al. (CLEAR) 2018, doi:10.1109/TCAD.2017.2752705. It explores far more techniques than we do.
3. Dijks et al. 2026, doi:10.1109/TNS.2026.3760145. Real protons, a RISC-V softcore, four workloads. Their
   main error source is memory, which we assume is protected.

## Do it yourself
1. Change 0.16 to 0.15 in the paper's abstract and run `make paper-check`. Expected: it names the missing
   phrase and the unchecked number. Undo the change.
2. Add the sentence "H4 is 5 times better." to the conclusion and run it again. Expected: "unchecked
   number '5'". Why is it right to complain even if a claim like that were true?
3. Explain in two sentences, without notes, how our study differs from reference [5].

## Sources
Paper reference list, `studies/seu/paper/paper.md`. The 19 references with a DOI were matched against
Crossref (title, first author) on 22 Dec 2026.
