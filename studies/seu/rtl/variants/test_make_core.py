"""Tests of the variant generator (no simulator needed)."""
import importlib.util
import os

import pytest

HERE = os.path.dirname(__file__)
spec = importlib.util.spec_from_file_location("make_core", os.path.join(HERE, "make_core.py"))
mc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mc)


def test_replace_once_refuses_zero_or_two_matches():
    with pytest.raises(SystemExit):
        mc.replace_once("abc", "x", "y", "none")
    with pytest.raises(SystemExit):
        mc.replace_once("aa", "a", "b", "two")
    assert mc.replace_once("abc", "b", "B", "one") == "aBc"


def test_vote_is_majority():
    # evaluate the generated expression for all 8 input combinations
    expr = mc.vote("x").replace("&", " and ").replace("|", " or ")
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                got = eval(expr, {"x_tmr_a": a, "x_tmr_b": b, "x_tmr_c": c})
                assert bool(got) == (a + b + c >= 2)


@pytest.mark.parametrize("variant", ["h3", "h4"])
def test_tmr_converts_every_assignment(variant):
    text, notes = mc.make(variant)
    assert "95 assignments triplicated" in " ".join(notes)
    for name in mc.TMR_REGS:
        assert f"{name}_tmr_a" in text and f"{name}_tmr_c" in text


@pytest.mark.parametrize("variant,module", [("h1", "seu_regs_parity"), ("h2", "seu_regs_secded")])
def test_regfile_hook_and_error_port(variant, module):
    text, _ = mc.make(variant)
    assert text.count(f"`define PICORV32_REGS {module}") == 1
    assert "output            seu_err" in text and ".err(seu_err)" in text


def test_h0_and_h5_are_not_generated():
    for v in ("h0", "h5"):
        with pytest.raises(SystemExit):
            mc.make(v)
