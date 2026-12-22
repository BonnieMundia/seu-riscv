"""The paper checker must notice a wrong number, not only accept right ones."""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tables  # noqa: E402
from check_paper import claims, text_problems  # noqa: E402

PAPER = open(tables.PAPER).read()
TODO = claims()
LABEL = re.compile(r"PicoRV32|RV32I|CRC-\d+|SKY130|RQ\d|[WHEPQS]\d|\[\d+(, \d+)*\]|"
                   r"(Tables?|Figures?|Section) \d(\.\d)?(–\d)?|^#+ [\d.]+|table \d -->", re.M)


def checked_numbers():
    """Positions of every number the checker is responsible for."""
    skip = [m.span() for m in LABEL.finditer(PAPER)]
    skip += [m.span() for m in re.finditer(r"<!-- table (\d) -->.*?<!-- end table \1 -->|!\[[^\n]*", PAPER, re.S)]
    skip.append((PAPER.index("## 2. Related work"), PAPER.index("## 3. Method")))
    skip.append((PAPER.index("## References"), len(PAPER)))
    return [m for m in re.finditer(r"\d+", PAPER) if not any(a <= m.start() < b for a, b in skip)]


def test_paper_is_clean():
    assert text_problems(PAPER, TODO) == []


def test_every_changed_number_is_noticed():
    nums = checked_numbers()
    assert len(nums) > 200
    missed = []
    for m in nums:
        wrong = str((int(m[0][-1]) + 1) % 10)               # change the last digit
        if not text_problems(PAPER[:m.end() - 1] + wrong + PAPER[m.end():], TODO):
            missed.append(PAPER[max(0, m.start() - 40):m.end() + 20])
    assert missed == []


def test_new_unchecked_number_is_noticed():
    text = PAPER.replace("## 6. Conclusion", "It is 12.5 times better.\n\n## 6. Conclusion")
    assert any("12.5" in p for p in text_problems(text, TODO))
