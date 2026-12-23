# Project documents: version log

Three documents live here (rule set by Boniface, 2 Nov 2026):
1. `technical.md`: in-depth technical documentation
2. `summary.md`: plain-language summary for non-engineers
3. `seu-riscv-deck.pptx`: slide deck (visual collage of stages and results)

Source of truth is the repo. Numbers are only copied from repo files, never invented.
On "update docs": re-read the repo from the latest commit below onwards (`git log <commit>..HEAD`),
add what changed, bump the version, and add an entry here listing the changes.

## Correction (23 Dec 2026) — repo at `3a2f511`
**summary.md**: it said the interactive viewer and demo video had not been made. Both now exist (3D explorer and film); link to the project page added.
**technical.md**, list of what was not built: demo video removed from the list; film and 3D explorer noted.

## v3 (22 Dec 2026) — repo at `2dd42c7`
Covers `361b4b9..2dd42c7`: Gates 3 and 4 built and signed off.

**technical.md**
- New project title. Header, stage, RQ2/RQ3 wording and repository layout updated.
- New §5.9 hardened variants H1–H5; §5.7 test counts (fi-test 71, stats-test 16).
- New §6.6–6.10: E2, E5, SKY130 layouts, E3, and the verdicts on their predictions, including the four not supported.
- §7: LibreLane and PDK versions, new commands. §8 rewritten from plan to status, with a list of what was not built. §9 gaps updated.
- Maximum clock (fmax) removed as a reported cost: the first figures measured assumed pin delays, not the core.

**summary.md**
- Rewritten around the answer (what to protect, what it costs), the H3 surprise, the check on a third program, and how far to trust it.

**seu-riscv-deck.pptx** (17 → 24 slides)
- New: the answer up front; five protection variants; failures left (E2); area and power; third program (E5); RQ3 (E3); the four failed predictions; limits.
- Updated: title, timeline (four gates done), RQ2 without clock speed, closing slide. The Gate 3 plan slide is gone.
- Corrected: "the PC does not change with the program" is now "no change was detected".
- `deck-src/build.js` reads the E2, E3, E5 and layout numbers from `studies/seu/paper/tables.md` and runs from any clone (usage in its first lines).

## v2 (7 Nov 2026) — repo at `361b4b9`
Covers 11 new commits (`dbbaa48..361b4b9`): Gate 2 built, E1 run, Gate 2 signed off 7 Nov.

**technical.md**
- Header: v2, repo state `361b4b9`, stage = Gate 2 signed off.
- §2.1: `ifndef SYNTHESIS` guard added to `soc.v` (Yosys).
- §2.4: layout updated (synth/, fi/, stats/ built; targets/, experiments/, analysis/, hypotheses.md, E1 results, docs/project/).
- New §5 Fault-injection platform: Yosys flip-flop list (647 bits), target descriptor (1,567 fault sites in 7 units, exclusions, gate-level threat to validity), VPI injector, outcome classifier rules, campaign runner and results schema, statistics (Wilson, chi-square, Bonferroni), tests (fi-test 29, stats-test 15), smoke campaign.
- §6 Results: new §6.4 hypotheses (with not-fully-blind caveat) and §6.5 E1 (per-unit pooled table, unit × workload table with chi-square, all 7 hypothesis verdicts, exploratory per-chip shares, Gate 2 sign-off).
- §7 Reproducibility: new make targets (ffs, targets, fi, fi-test, stats-test, smoke, campaign, rates).
- §8 Planned: Gate 2 items removed; E1 marked done; H1 named as next step; platform items still to build.
- §9 Gaps: hypotheses.md removed (now exists); added Faultergeist cross-check and first heat-map figure (in the guide's Gate 2 plan, not in the repo).

**summary.md**
- "Where the project is today" rewritten for two milestones done; plain-language E1 findings; honest note on the predictions. Next-steps table trimmed to Gates 3–4.

**seu-riscv-deck.pptx** (12 → 17 slides)
- Title, footer, timeline (Gate 2 done) and closing slide updated.
- New Gate 2 section: how a fault experiment works; per-flip failure rates chart; unit × workload heat-map table; per-flip vs per-chip charts; seven hypotheses with verdicts and caveat.
- "Next" slide: E1 marked done, Gate 3 plan.
- Deck generator script saved as `deck-src/build.js` (needs pptxgenjs, react-icons, sharp).

## v1 (2 Nov 2026) — repo at `dbbaa48`
First version of all three documents. Covers everything up to Gate 1 sign-off:
- Week 0 setup, Phase 1 hello-world SoC (191 cycles), tool versions.
- Workloads W1–W5 with golden outputs and cycle counts (`studies/seu/results/golden_runs.json`) and the design decisions behind them (`studies/seu/docs/decisions.md`).
- Python RV32I golden model, cocotb lockstep check, isa_test (37/37 instructions), planted-bug test.
- Gate 1 met and signed off 2 Nov 2026; platform migration done the same day.
- Planned work (injector, H0–H5, E1–E4, synthesis, deliverables) included and marked PLANNED, with no results.
- Gaps noted: no literature review, hypotheses.md or LibreLane version in the repo yet.
