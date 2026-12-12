"""Behaviour tests of the SEU hardening variants (run by `make fi-test`).

Each test flips a bit that BREAKS the unprotected core (H0) on W2 (quicksort) at cycle 10,000,
then checks that the variant does what it promises:
  H1 parity    -> the run stops as `detected`
  H2 SEC-DED   -> the answer is still correct (corrected), a double flip is `detected`
  H3 TMR (PC + control), H4 = H2 + H3, H5 full TMR -> the answer is still correct
The H0 results were measured first (docs/learning/phase6.md, section 4); they are asserted
here too, so a test cannot pass just because the chosen flip was harmless.
"""
import os
import sys

import pytest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "platform", "fi"))
from descriptor import Site  # noqa: E402
from injector import binary_for, run  # noqa: E402

HEX = os.path.join(ROOT, "build", "seu", "w2_qsort.hex")
GOLDEN_OUT, GOLDEN_CYC = ["9c86f267"], 33800
MAX = 2 * GOLDEN_CYC
T = 10000
DETECT = {"h1": "cpu.seu_err", "h2": "cpu.seu_err", "h4": "cpu.seu_err"}


def flip(variant, signal, bits):
    if not os.path.exists(binary_for(variant)):
        pytest.skip(f"no harness for {variant}: make fi VARIANT={variant}")
    site = Site("test", signal, bits[0], tuple(bits[1:]))
    return run(HEX, MAX, site=site, cycle=T, binary=binary_for(variant),
               detect=DETECT.get(variant))


def correct(r):
    return r["status"] == "done" and r["outputs"] == GOLDEN_OUT and r["injected"]


# --- the same flips on the unprotected core: all of them fail ---------------------------
def test_h0_register_flip_is_sdc():
    r = flip("h0", "cpu.cpuregs[8]", [3])
    assert r["status"] == "done" and r["outputs"] != GOLDEN_OUT


def test_h0_pc_flip_traps():
    assert flip("h0", "cpu.reg_next_pc", [20])["status"] == "trap"


def test_h0_state_flip_hangs():
    assert flip("h0", "cpu.cpu_state", [0])["status"] == "hang"


# --- fault-free: no variant raises a false alarm, all give the golden answer ---------------
@pytest.mark.parametrize("variant", ["h1", "h2", "h3", "h4", "h5"])
def test_fault_free_is_golden(variant):
    if not os.path.exists(binary_for(variant)):
        pytest.skip(f"no harness for {variant}")
    r = run(HEX, MAX, binary=binary_for(variant), detect=DETECT.get(variant))
    assert r["status"] == "done" and r["outputs"] == GOLDEN_OUT and r["cycles"] == GOLDEN_CYC


# --- H1 parity: detects, cannot correct ----------------------------------------------------
@pytest.mark.parametrize("bit", [3, 32])          # a data bit, and the parity bit itself
def test_h1_parity_detects(bit):
    assert flip("h1", "cpu.cpuregs.regs[8]", [bit])["status"] == "detected"


def test_h1_parity_misses_two_flips_in_one_word():
    # Two flips keep the parity even: not detected (single flips only in this study).
    assert flip("h1", "cpu.cpuregs.regs[8]", [3, 5])["status"] != "detected"


# --- H2 SEC-DED: corrects one flip anywhere in the word, detects two -----------------------
@pytest.mark.parametrize("bit", [0, 1, 3, 32, 38])   # overall parity, check bits, data bits
def test_h2_secded_corrects(bit):
    assert correct(flip("h2", "cpu.cpuregs.regs[8]", [bit]))


def test_h2_secded_detects_two_flips():
    assert flip("h2", "cpu.cpuregs.regs[8]", [3, 5])["status"] == "detected"


# --- H3 / H4 / H5: one upset copy is out-voted ----------------------------------------------
@pytest.mark.parametrize("variant,signal,bit", [
    ("h3", "cpu.reg_next_pc_tmr_a", 20), ("h3", "cpu.cpu_state_tmr_b", 0),
    ("h4", "cpu.reg_next_pc_tmr_c", 20), ("h4", "cpu.cpuregs.regs[8]", 3),
    ("h5", "cpu.cpu_a.reg_next_pc", 20), ("h5", "cpu.cpu_b.cpu_state", 0),
    ("h5", "cpu.cpu_c.cpuregs[8]", 3),
])
def test_tmr_masks(variant, signal, bit):
    assert correct(flip(variant, signal, [bit]))


def test_h3_does_not_protect_the_register_file():
    # Selective hardening: H3 leaves the register file as it is, so this flip still fails.
    r = flip("h3", "cpu.cpuregs[8]", [3])
    assert r["status"] == "done" and r["outputs"] != GOLDEN_OUT
