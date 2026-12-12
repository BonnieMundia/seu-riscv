# cocotb lockstep test (RTL vs golden ISS). Normally run from the top level:
#   make lockstep STUDY=seu        make lockstep W=w1_matmul
# Direct use: make -C platform/tests/cocotb WORKLOAD=w1_matmul STUDY=seu COCOTB_PLUSARGS=+hex=<abs path>
SIM                 ?= verilator
TOPLEVEL_LANG       ?= verilog
ROOT                := $(abspath ../../..)
# RTL_SOURCES / VARIANT / LOCKSTEP_CORE come from the top-level Makefile (SEU hardening variants).
RTL_SOURCES         ?= $(ROOT)/platform/rtl/picorv32/picorv32.v $(ROOT)/platform/rtl/soc/soc.v
VERILOG_SOURCES     := $(RTL_SOURCES)
VARIANT             ?= h0
SIM_BUILD           := sim_build$(if $(filter h0,$(VARIANT)),,_$(VARIANT))
COCOTB_TOPLEVEL     := soc
COCOTB_TEST_MODULES := test_lockstep
COMPILE_ARGS        += -Wno-fatal

export WORKLOAD
export STUDY
export LOCKSTEP_CORE

include $(shell cocotb-config --makefiles)/Makefile.sim
