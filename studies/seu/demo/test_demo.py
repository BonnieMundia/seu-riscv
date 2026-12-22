"""The demo must show what the talk says it shows (run by `make fi-test`)."""
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import demo  # noqa: E402

built = all(os.path.exists(demo.binary_for(v)) for v, _ in demo.VARIANTS) and os.path.exists(demo.HEX)
needs_build = pytest.mark.skipif(not built, reason="run `make demo` or `make fi-test` first")


@needs_build
def test_default_hit_gives_the_four_outcomes():
    got = {v: outcome for v, _, _, _, outcome in demo.run_demo(8, 3, 10000)}
    assert got == {"h0": "sdc", "h1": "detected", "h2": "masked", "h5": "masked"}


@needs_build
@pytest.mark.parametrize("bit", [0, 3, 31])
def test_same_data_bit_is_flipped_in_every_variant(bit):
    """before/after differ in exactly the data bit the demo claims, H2's reordered word included."""
    for v, _, _, r, _ in demo.run_demo(8, bit, 10000):
        want = demo.SECDED_POS[bit] if v == "h2" else bit
        assert r["injected"], v
        assert int(str(r["before"]), 16) ^ int(str(r["after"]), 16) == 1 << want, v


def test_secded_positions_match_the_rtl():
    text = open(os.path.join(HERE, "..", "rtl", "variants", "regs_secded.v")).read()
    assert re.search(r"if \(!is_pow2\(i\)\) begin c\[i\] = d\[n\]; n = n \+ 1; end", text)
    assert len(demo.SECDED_POS) == 32 and demo.SECDED_POS[:5] == [3, 5, 6, 7, 9]


def test_no_rescue_is_claimed_when_h0_survived():
    r = {"outputs": ["9c86f267"], "cycles": 33800}
    assert "harmless" in demo.explain("h2", "masked", r, h0_failed=False)[1]
    assert "corrected" in demo.explain("h2", "masked", r, h0_failed=True)[1]
