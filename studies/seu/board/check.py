#!/usr/bin/env python3
"""Check the finished board: 1. every connection in the schematic equals design.py, 2. KiCad's electrical
rules, 3. KiCad's board rules, 4. three deliberate faults must be found (otherwise "0 findings" means nothing)."""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

import design as D
from make_sch import kid, parse

HERE = os.path.dirname(os.path.abspath(__file__))
CLI = os.environ.get("KICAD_CLI", "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli")
OUT = os.path.join(HERE, "..", "..", "..", "build", "seu", "board")


def cli(*args):
    r = subprocess.run([CLI, *args], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"kicad-cli {' '.join(args)} failed:\n{r.stderr[-800:]}")


def rules(kind, folder, name):
    out = f"{OUT}/{name}.json"
    if kind == "erc":
        cli("sch", "erc", "--severity-all", "--format", "json", "-o", out, f"{folder}/seu_board.kicad_sch")
    else:
        cli("pcb", "drc", "--schematic-parity", "--severity-all", "--format", "json", "-o", out, f"{folder}/seu_board.kicad_pcb")
    j = json.load(open(out))
    v = [x for s in j.get("sheets", []) for x in s["violations"]] + j.get("violations", []) + j.get("unconnected_items", []) + j.get("schematic_parity", [])
    return [(x["severity"], x["type"], x["description"], [i["description"] for i in x["items"]]) for x in v]


def connections():
    """Pins grouped by net, from the schematic and from design.py; names are ignored, only the grouping counts."""
    cli("sch", "export", "netlist", "-o", f"{OUT}/check.net", f"{HERE}/seu_board.kicad_sch")
    drawn, wanted = {}, {}
    for n in kid(parse(open(f"{OUT}/check.net").read()), "nets")[1:]:
        pins = {(str(kid(x, "ref")[1]), str(kid(x, "pin")[1])) for x in n if isinstance(x, list) and x[0] == "node"}
        if not str(kid(n, "name")[1]).startswith("unconnected-"):
            drawn[str(kid(n, "name")[1]).lstrip("/")] = pins
    for ref, part in D.PARTS.items():
        for pin, net in part[3].items():
            if net:
                wanted.setdefault(net, set()).add((ref, str(pin)))
    a, b = {frozenset(p) for p in drawn.values()}, {frozenset(p) for p in wanted.values()}
    return len(wanted), sum(map(len, wanted.values())), a ^ b


def damaged(name, change):
    folder = f"{OUT}/damaged_{name}"
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    for f in ("seu_board.kicad_sch", "seu_board.kicad_pcb", "seu_board.kicad_pro", "sym-lib-table", "fp-lib-table"):
        shutil.copy(f"{HERE}/{f}", folder)
    shutil.copytree(f"{HERE}/lib", f"{folder}/lib")
    path = f"{folder}/seu_board.kicad_pcb"
    text = open(path).read()
    new = change(text)
    assert new != text
    open(path, "w").write(new)
    return rules("drc", folder, f"damaged_{name}")


SEG = r'\t\(segment\n(?:\t\t.*\n)*?\t\)\n'


def data_wires(t):
    return [m for m in re.finditer(SEG, t) if '(net "/D' in m[0]]


def cut(t):                                                                # remove one piece of a data wire
    m = max(data_wires(t), key=lambda m: length(m[0]))
    return t[:m.start()] + t[m.end():]


def length(s):
    (x0, y0), (x1, y1) = (map(float, re.search(rf"\({k} (\S+) (\S+)\)", s).groups()) for k in ("start", "end"))
    return abs(x1 - x0) + abs(y1 - y0)


def shift(t):                                                              # move one data wire by 0.3 mm onto its neighbours
    m = max(data_wires(t), key=lambda m: length(m[0]))
    s = re.sub(r"\((start|end) (\S+) (\S+)\)", lambda k: f"({k[1]} {float(k[2]) + .3:g} {float(k[3]) + .3:g})", m[0])
    return t[:m.start()] + s + t[m.end():]


def swap(t):                                                               # exchange D0 and D1 in the copper, not in the drawing
    return t.replace('(net "/D0")', '(net "/Dx")').replace('(net "/D1")', '(net "/D0")').replace('(net "/Dx")', '(net "/D1")')


def main():
    os.makedirs(OUT, exist_ok=True)
    ok = True
    nets, pins, diff = connections()
    print(f"connections: {nets} nets, {pins} pins, {len(diff)} differences from design.py")
    ok &= not diff
    with concurrent.futures.ThreadPoolExecutor(5) as pool:
        jobs = {"electrical rules": pool.submit(rules, "erc", HERE, "erc"), "board rules": pool.submit(rules, "drc", HERE, "drc")}
        bad = {n: pool.submit(damaged, n, f) for n, f in (("cut", cut), ("shift", shift), ("swap", swap))}
    for name, job in jobs.items():
        v = job.result()
        print(f"{name}: {len(v)} findings" + "".join(f"\n   {x}" for x in v[:20]))
        ok &= not v
    for name, job in bad.items():
        v = job.result()                                                   # warnings count too: KiCad reports a swapped net as one
        print(f"deliberate fault '{name}': {len(v)} findings ({', '.join(sorted({x[1] for x in v}))})")
        ok &= bool(v)
    print("BOARD CHECK PASS" if ok else "BOARD CHECK FAIL")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
