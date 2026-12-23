# Top-level Makefile: shared platform + studies (see docs/platform.md).
#   make sw PROG=x        compile x.c (from studies/$(STUDY)/sw/ or platform/tests/sw/) to ELF + hex
#   make sim PROG=x       build the Verilator SoC simulation and run x
#   make wave PROG=x      same as sim, but also dump tb_soc.vcd
#   make golden           run every workload of $(STUDY), compare with its Python reference,
#                         check the cycle budget, write studies/$(STUDY)/results/golden_runs.json
#   make lockstep [W=x]   cocotb: RTL must match the golden ISS instruction by instruction
#                         (all workloads of $(STUDY) + platform tests); run `make golden` first
#   make gate1            golden + lockstep (the Gate 1 criterion)
#   make ffs              Yosys: list the SoC's flip-flops -> studies/$(STUDY)/targets/ff_list_$(VARIANT).json
#   make targets          check the target descriptor studies/$(STUDY)/targets/soc_$(VARIANT).yaml
#   make fi               build the Verilator fault-injection harness (obj_dir_fi/Vinject)
#   make fi-test          injector + classifier + campaign-planner tests (pytest)
#   make stats-test       tests of the statistics code (pytest)
#   make rates EXP=x      failure rates + Wilson intervals + chi-square for campaign x
#   make smoke            70-run smoke campaign (studies/$(STUDY)/experiments/smoke.yaml)
#   make campaign EXP=x   run studies/$(STUDY)/experiments/x.yaml (> 1,000 runs: add CONFIRM=1)
#   make variant-diff     show what make_core.py changed in PicoRV32 for VARIANT (h1-h4)
#   make cells            Yosys cell + flip-flop counts of VARIANT (technology-independent cost)
#   make verdicts         judge the E1 and E2/E3 hypotheses from the raw campaign CSVs
#   make demo             one register-bit flip in H0, H1, H2, H5, live (ARGS=--random)
#   make paper-check      recompute the numbers in the paper's text from the results
#   make explorer         rebuild and open the 3D page studies/seu/explorer/explorer.html
#   make explorer-test    check the page's gate-level chips: golden runs + real faults (~1 min)
#   make board            rebuild the KiCad board, check it, export pictures + 3D file (build/seu/board/)
#   make board-check      KiCad's rules + 3 deliberate faults on studies/seu/board (~10 s)
#   make film             render the Blender film studies/seu/film/bitflip.mp4 (needs make board; ~10 min)
#   make data-package     pack the raw campaign data for publication and test the package
#   make data-replay      redraw all samples from their seeds, repeat 400 random runs
#   make film-blend       save two film scenes as Blender files, to explore and edit
#   make figures          all paper figures (studies/seu/paper/figures/)
#   make synth [RUN=1]    SKY130 netlist of VARIANT (+ LibreLane place & route with RUN=1)
#   make clean            remove build outputs
#   (check = golden, kept as an alias)
# Choose the study with STUDY=seu|hdc (default seu), the program with PROG=<name> (default hello),
# the SEU hardening variant with VARIANT=h0..h5 (default h0 = unmodified PicoRV32; see
# studies/seu/rtl/variants/ and docs/learning/phase6.md). Every target above takes VARIANT.

STUDY   ?= seu
PROG    ?= hello
PREFIX  := riscv64-unknown-elf-
CC      := $(PREFIX)gcc
OBJCOPY := $(PREFIX)objcopy
OBJDUMP := $(PREFIX)objdump
RUNTIME := platform/sw/runtime
CFLAGS  := -march=rv32i -mabi=ilp32 -O2 -nostdlib -ffreestanding -Wall -I$(RUNTIME)
LDFLAGS := -T $(RUNTIME)/link.ld -Wl,--no-warn-rwx-segments -lgcc

# Program source: the study's sw/ first, then the platform test programs.
SRC     := $(firstword $(wildcard studies/$(STUDY)/sw/$(PROG).c platform/tests/sw/$(PROG).c))
SWB     := build/$(STUDY)
ELF     := $(SWB)/$(PROG).elf
HEX     := $(SWB)/$(PROG).hex

# Core RTL per SEU variant. h1-h4 are generated copies of PicoRV32 (make_core.py), so the
# upstream file is never edited; h5 is three upstream cores + a voter (tmr_core.v, which must
# come before soc.v because it defines SEU_CORE).
VARIANT ?= h0
UPSTREAM := platform/rtl/picorv32/picorv32.v
VDIR    := studies/seu/rtl/variants
GENCORE := build/seu/rtl/picorv32_$(VARIANT).v
CORE_h0 := $(UPSTREAM)
CORE_h1 := $(GENCORE) $(VDIR)/regs_parity.v
CORE_h2 := $(GENCORE) $(VDIR)/regs_secded.v
CORE_h3 := $(GENCORE)
CORE_h4 := $(GENCORE) $(VDIR)/regs_secded.v
CORE_h5 := $(UPSTREAM) $(VDIR)/tmr_core.v
ifeq ($(CORE_$(VARIANT)),)
$(error unknown VARIANT=$(VARIANT) (h0..h5))
endif
RTL     := $(CORE_$(VARIANT)) platform/rtl/soc/soc.v
# Build directories: h0 keeps the original names, other variants get a suffix.
VSUFFIX := $(if $(filter h0,$(VARIANT)),,_$(VARIANT))
TB      := platform/rtl/soc/tb_soc.v
VFLAGS  := --binary -Wno-fatal --top-module tb_soc -j 0
SIMBIN  := obj_dir$(VSUFFIX)/Vtb_soc
MAXCYC  ?= 1000000
PYTHON  ?= $(HOME)/.venv/bin/python
TARGETS := studies/$(STUDY)/targets

.PHONY: all sw sim wave golden check lockstep gate1 ffs targets fi fi-test stats-test rates smoke campaign figures synth clean variant-diff cells verdicts demo paper-check explorer explorer-test board board-check board-pdf board-png board-glb film film-data film-blend data-package data-replay
all: sim

sw: $(HEX)

$(ELF): $(RUNTIME)/crt0.S $(SRC) $(RUNTIME)/common.h $(RUNTIME)/link.ld | $(SWB)
	@test -n "$(SRC)" || { echo "no source for PROG=$(PROG) in studies/$(STUDY)/sw or platform/tests/sw"; exit 1; }
	$(CC) $(CFLAGS) $(RUNTIME)/crt0.S $(SRC) $(LDFLAGS) -o $@
	$(OBJDUMP) -d $@ > $(SWB)/$(PROG).dis

# Word-addressed, one 32-bit little-endian word per entry: loads directly into
# soc.v's ram[] with $readmemh (checked with binutils 2.46, see studies/seu/docs/decisions.md).
$(HEX): $(ELF)
	$(OBJCOPY) -O verilog --verilog-data-width=4 $< $@

$(SWB):
	mkdir -p $@

$(SIMBIN): $(RTL) $(TB)
	verilator $(VFLAGS) -Mdir obj_dir$(VSUFFIX) $(RTL) $(TB)

build/seu/rtl/picorv32_%.v: $(UPSTREAM) $(VDIR)/make_core.py
	$(PYTHON) $(VDIR)/make_core.py $* $@

variant-diff: $(GENCORE)
	-diff -u $(UPSTREAM) $(GENCORE)

sim: $(SIMBIN) $(HEX)
	./$(SIMBIN) +hex=$(HEX) +max_cycles=$(MAXCYC)

wave: $(HEX)
	verilator $(VFLAGS) --trace -Mdir obj_dir_trace$(VSUFFIX) $(RTL) $(TB)
	./obj_dir_trace$(VSUFFIX)/Vtb_soc +hex=$(HEX) +max_cycles=$(MAXCYC) +vcd

golden:
	$(PYTHON) platform/tests/check_golden.py --study $(STUDY) --variant $(VARIANT)

check: golden

# Lockstep list: the study's workloads + the platform test programs.
LOCKSTEP_LIST := $(shell $(PYTHON) platform/tests/list_programs.py --study $(STUDY))
W ?= $(LOCKSTEP_LIST)

lockstep: $(RTL)
	@for w in $(W); do \
	  $(MAKE) -s sw STUDY=$(STUDY) PROG=$$w >/dev/null && \
	  PATH="$(HOME)/.venv/bin:$$PATH" $(MAKE) -s -C platform/tests/cocotb WORKLOAD=$$w STUDY=$(STUDY) \
	    VARIANT=$(VARIANT) RTL_SOURCES="$(addprefix $(CURDIR)/,$(RTL))" \
	    LOCKSTEP_CORE=$(if $(filter h5,$(VARIANT)),cpu.cpu_a,cpu) \
	    COCOTB_PLUSARGS=+hex=$(CURDIR)/$(SWB)/$$w.hex || exit 1; \
	done

gate1: golden lockstep

# Fault targets (see docs/learning/phase4.md): Yosys flip-flop list, then the descriptor
# check (every flip-flop bit in exactly one unit, or excluded with a reason).
ffs: $(RTL)
	$(PYTHON) platform/synth/list_ffs.py --top soc --out $(TARGETS)/ff_list_$(VARIANT).json $(RTL)

targets:
	$(PYTHON) platform/fi/descriptor.py $(TARGETS)/soc_$(VARIANT).yaml

# Fault-injection harness: the SoC (no testbench) + inject.cpp, every signal reachable
# through VPI by name (--vpi --public-flat-rw). See platform/fi/inject.cpp.
# SEU_NO_GATE_CHECK: the register-file self-check (make_core.py) is for fault-free runs only;
# an injected fault may legitimately break it.
FIBIN := obj_dir_fi$(VSUFFIX)/Vinject
fi: $(FIBIN)

$(FIBIN): $(RTL) platform/fi/inject.cpp
	verilator --cc --exe --build -j 0 -Wno-fatal -O3 --vpi --public-flat-rw --top-module soc \
	  -DSEU_NO_GATE_CHECK -Mdir obj_dir_fi$(VSUFFIX) -o Vinject $(RTL) platform/fi/inject.cpp

fi-test:
	@for v in h0 h1 h2 h3 h4 h5; do $(MAKE) -s fi VARIANT=$$v || exit 1; done
	@for w in $(shell $(PYTHON) platform/tests/list_programs.py --study $(STUDY)); do \
	  $(MAKE) -s sw STUDY=$(STUDY) PROG=$$w >/dev/null || exit 1; done
	$(PYTHON) -m pytest -q platform/fi studies/seu/rtl/variants studies/seu/demo

# Live demo: one register-bit flip in H0, H1, H2 and H5 (options: ARGS="--random --step").
demo:
	@for v in h0 h1 h2 h5; do $(MAKE) -s fi VARIANT=$$v >/dev/null || exit 1; done
	@$(MAKE) -s sw STUDY=seu PROG=w2_qsort >/dev/null
	@$(PYTHON) studies/seu/demo/demo.py $(ARGS)

# Campaigns: results go to studies/$(STUDY)/results/raw/ (git-ignored); re-running resumes.
smoke: $(FIBIN)
	$(PYTHON) platform/fi/campaign.py studies/$(STUDY)/experiments/smoke.yaml

campaign: $(FIBIN)
	@test -n "$(EXP)" || { echo "usage: make campaign EXP=<name> [CONFIRM=1]"; exit 1; }
	$(PYTHON) platform/fi/campaign.py studies/$(STUDY)/experiments/$(EXP).yaml $(if $(CONFIRM),--confirm)

stats-test:
	$(PYTHON) -m pytest -q platform/stats

rates:
	@test -n "$(EXP)" || { echo "usage: make rates EXP=<name>"; exit 1; }
	$(PYTHON) platform/stats/rates.py studies/$(STUDY)/results/raw/$(EXP).csv

# Technology-independent cost of a variant: Yosys generic synthesis of the core only
# (RAM left out), cell and flip-flop counts. SKY130 area/power/fmax: make synth (LibreLane).
cells: $(RTL)
	$(PYTHON) platform/synth/cells.py --variant $(VARIANT) --out studies/$(STUDY)/results/cells_$(VARIANT).json $(RTL)

# SEU analysis: hypothesis verdicts (E1; E2 + E3) and all paper figures, from results only.
verdicts:
	$(PYTHON) studies/seu/analysis/check_hypotheses.py
	$(PYTHON) studies/seu/analysis/check_e2e3.py
	$(PYTHON) studies/seu/analysis/check_e5.py

figures:
	$(PYTHON) studies/seu/analysis/figures.py

# Paper: refresh its tables, recompute every number in its text, and test the checker itself.
paper-check:
	$(PYTHON) studies/seu/analysis/check_paper.py
	$(PYTHON) -m pytest -q studies/seu/analysis

# Raw data for publication: pack and test the package (nothing is uploaded); redraw every sample
# from its seed and simulate 400 random rows again.
data-package:
	$(PYTHON) studies/seu/release/make_package.py
data-replay:
	@for v in h0 h1 h2 h3 h4 h5; do $(MAKE) -s fi VARIANT=$$v >/dev/null || exit 1; done
	@for w in $(shell $(PYTHON) platform/tests/list_programs.py --study seu); do $(MAKE) -s sw STUDY=seu PROG=$$w >/dev/null || exit 1; done
	$(PYTHON) studies/seu/release/replay.py

# The 3D page. Its chip data is committed; rebuild that with explorer/build_data.py after a new layout.
explorer:
	$(PYTHON) studies/seu/explorer/build_page.py
	open studies/seu/explorer/explorer.html

explorer-test:
	node studies/seu/explorer/test_all.js

# The demonstration board. KiCad needs its library lists; ours are kept apart from your own settings.
KICAD   ?= /Applications/KiCad/KiCad.app/Contents
BOARD   := studies/seu/board
BOUT    := build/seu/board
KCLI    := KICAD_CONFIG_HOME=$(CURDIR)/$(BOUT)/config $(KICAD)/MacOS/kicad-cli
$(BOUT)/config/10.0/sym-lib-table:
	mkdir -p $(@D)
	cp $(KICAD)/SharedSupport/template/sym-lib-table $(KICAD)/SharedSupport/template/fp-lib-table $(@D)/

board: $(BOUT)/config/10.0/sym-lib-table
	python3 $(BOARD)/make_models.py
	python3 $(BOARD)/make_sch.py
	KICAD_CONFIG_HOME=$(CURDIR)/$(BOUT)/config $(KICAD)/Frameworks/Python.framework/Versions/3.9/bin/python3 $(BOARD)/make_pcb.py
	$(MAKE) -j4 board-check board-pdf board-png board-glb

board-pdf:
	$(KCLI) sch export pdf -o $(BOUT)/schematic.pdf $(BOARD)/seu_board.kicad_sch
board-png:
	$(KCLI) pcb render --quality high --perspective --rotate "-35,0,18" --zoom 0.95 -w 1800 --height 1200 -o $(BOUT)/board.png $(BOARD)/seu_board.kicad_pcb
board-glb:
	$(KCLI) pcb export glb -f --subst-models --include-tracks --include-pads --include-zones --include-silkscreen --include-soldermask -o $(BOUT)/seu_board.glb $(BOARD)/seu_board.kicad_pcb

board-check: $(BOUT)/config/10.0/sym-lib-table
	KICAD_CONFIG_HOME=$(CURDIR)/$(BOUT)/config python3 $(BOARD)/check.py

# The film. Interrupted? Run it again: finished frames are kept. After changing film.py, remove build/seu/film/<shot>/.
FILM    := studies/seu/film
FOUT    := build/seu/film
KLAYOUT ?= $(firstword $(wildcard /nix/store/*-klayout-0.30.14/bin/klayout))
film-data:
	node $(FILM)/extract_run.js
	FILM_OUT=$(CURDIR)/$(FOUT) FILM_GDS=$(firstword $(wildcard build/seu/synth/h0/runs/*/final/gds/picorv32.gds)) $(KLAYOUT) -b -r $(FILM)/extract_layout.py

film: film-data
	for shot in chip spread open board answer; do blender -b --python-exit-code 1 --python $(FILM)/film.py -- $$shot || exit 1; done
	blender -b --python-exit-code 1 --python $(FILM)/film_cut.py

film-blend:
	SAVE=70 blender -b --python-exit-code 1 --python $(FILM)/film.py -- open
	SAVE=150 blender -b --python-exit-code 1 --python $(FILM)/film.py -- chip

# SKY130: map the core to sky130_fd_sc_hd with our own Yosys run (keeps TMR copies apart), then
# LibreLane (floorplan, place, CTS, route, STA, power). Needs LibreLane: ask Boniface before running.
synth: $(RTL)
	$(PYTHON) platform/synth/sky130.py --variant $(VARIANT) $(if $(RUN),--run) $(RTL)

clean:
	rm -rf obj_dir obj_dir_* build tb_soc.vcd \
	       platform/tests/cocotb/sim_build platform/tests/cocotb/results.xml
