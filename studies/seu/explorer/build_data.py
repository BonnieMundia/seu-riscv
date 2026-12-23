#!/usr/bin/env python3
"""Turn the finished chip layouts into data for the 3D explorer (explorer.html).

For each variant H0-H5 this reads LibreLane's final results (build/seu/synth/<v>/runs/*/final):
  nl/*.v     the gate-level netlist: which standard cells exist and how they are wired
  def/*.def  where each cell was placed on the die
and the SKY130 library: the logic function of each cell type (.lib) and its size (.lef).
Output: data/<variant>.json.gz and data/programs.json. engine.js runs that netlist gate by
gate; test_engine.mjs checks it against the Verilator results.

Usage: build_data.py [h0 h1 ...]
"""
import base64
import glob
import gzip
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "platform", "fi"))
import descriptor  # noqa: E402

PDK = os.path.expanduser("~/.ciel/ciel/sky130/versions/*/sky130A/libs.ref/sky130_fd_sc_hd")
PREFIX = "sky130_fd_sc_hd__"
SITE_X, SITE_Y = 460, 2720                 # one placement site of the library, in nm
NOTHING = 0xFFFFFFFF
TURNS = ["N", "S", "FN", "FS"]              # how a cell is mirrored when placed
KINDS = ["logic", "buffer", "clock", "tie",
         "regfile", "pc", "control", "decoder", "alu", "memif", "counters", "other"]
BUFFERS = ("buf", "clkbuf", "dlygate4sd3", "clkdlybuf4s25", "bufbuf", "dlymetal6s2s",
           "clkdlybuf4s50", "clkdlybuf4s15", "clkdlybuf4s18", "dlygate4sd1", "dlygate4sd2",
           "dlymetal6s4s", "dlymetal6s6s", "probe_p", "probec_p")
PHYSICAL = ("decap", "fill", "tapvpwrvgnd", "diode")


def one(pattern):
    hits = sorted(glob.glob(pattern))
    if not hits:
        sys.exit(f"not found: {pattern}")
    return hits[-1]


def library():
    """{cell type: {output pin: boolean function}} from the .lib, {cell type: width in
    sites} and {cell type: metal rectangles [layer, x0, y0, x1, y1]} from the .lef."""
    functions, cell, pin = {}, None, None
    for line in open(one(PDK + "/lib/*__tt_025C_1v80.lib")):
        s = line.strip()
        m = re.match(r'cell \("(.*?)"\)', s)
        if m:
            cell, pin = m[1], None
            functions[cell] = {}
        elif re.match(r'pin ?\("(.*?)"\)', s):
            pin = re.match(r'pin ?\("(.*?)"\)', s)[1]
        elif s.startswith("function :") and cell and pin:
            functions[cell][pin] = s.split('"')[1]
    widths, cell, shapes, layer = {}, None, {}, None
    for line in open(one(PDK + "/lef/sky130_fd_sc_hd.lef")):
        t = line.split()
        if t[:1] == ["MACRO"]:
            cell, layer = t[1], None
            shapes[cell] = []
        elif t[:1] == ["LAYER"]:
            layer = {"li1": 0, "met1": 1}.get(t[1])
        elif t[:1] == ["RECT"] and cell and layer is not None:   # real metal inside the cell, in nm
            shapes[cell].append([layer] + [round(float(v) * 1000) for v in t[1:5]])
        elif t[:1] == ["SIZE"] and cell:
            widths[cell] = round(float(t[1]) * 1000 / SITE_X)
    return functions, widths, shapes


def postfix(expr, pins):
    """'(!A) | (B&C)' -> 'a!bc&|' with a, b, c... = index of the pin. Precedence ! & ^ |."""
    tokens = re.findall(r"[A-Za-z_]\w*|[!&|^()01]", expr)
    prec, out, ops = {"|": 1, "^": 2, "&": 3, "!": 4}, [], []
    for t in tokens:
        if t == "(":
            ops.append(t)
        elif t == ")":
            while ops[-1] != "(":
                out.append(ops.pop())
            ops.pop()
        elif t in prec:
            while t != "!" and ops and ops[-1] != "(" and prec[ops[-1]] >= prec[t]:
                out.append(ops.pop())
            ops.append(t)
        else:
            out.append(t if t in "01" else chr(97 + pins.index(t)))
    return "".join(out + ops[::-1])


def alias(name, known):
    """The layout tools kept another name for some registers; give back the RTL register."""
    name = ALIASES.get(name, name)
    m = re.fullmatch(r"(cpu_[abc]\.)?(\S+?)\[(\d+)\]", name)
    if not m:
        return name
    pre, sig, bit = m[1] or "", m[2], int(m[3])
    if sig in ("o_a", "o_b", "o_c"):                           # H5: outputs of one core (tmr_core.v)
        pre = "cpu_" + sig[-1] + "."
        for port, width in (("mem_wstrb", 4), ("mem_wdata", 32), ("mem_addr", 32)):
            if bit < width:
                return f"{pre}{port}[{bit}]"
            bit -= width
    sig = {"pcpi_rs1": "reg_op1", "pcpi_rs2": "reg_op2", "mem_la_wdata": "reg_op2",
           "cpuregs.raddr1": "decoded_rs1", "cpuregs.raddr2": "decoded_rs2",
           "cpuregs.waddr": "latched_rd"}.get(sig, sig)
    # Jump offset and register numbers are the same instruction bits; Yosys keeps one flip-flop.
    if f"{pre}{sig}[{bit}]" not in known and sig == "decoded_rs1":
        sig, bit = "decoded_imm_j", 15 + bit
    elif f"{pre}{sig}[{bit}]" not in known and sig == "decoded_rs2":
        sig, bit = "decoded_imm_j", bit or 11
    return f"{pre}{sig}[{bit}]"


ALIASES = {}                               # variant-specific names, from ff_aliases.json


def clean(net):
    """Verilog name -> plain name: '\\cpuregs[5][3] ' -> 'cpuregs[5][3]'."""
    return net.strip().lstrip("\\").replace(" ", "")


def netlist(path):
    text = open(path).read()
    ports = {}
    for d, rng, names in re.findall(r"^\s*(input|output)\s*(\[\d+:0\])?\s*([^;]+);", text, re.M):
        for n in names.split(","):
            ports[clean(n)] = (d, int(rng[1:-3]) + 1 if rng else 1)
    assigns = [(clean(a), clean(b)) for a, b in re.findall(r"^\s*assign (.*?) = (.*?);", text, re.M)]
    cells = []
    for kind, name, body in re.findall(
            r"^\s*" + PREFIX + r"(\w+)\s+(\\\S+ |\w+)\s*\((.*?)\);", text, re.M | re.S):
        pins = {p: clean(n) for p, n in re.findall(r"\.(\w+)\s*\(\s*(.*?)\s*\)(?=\s*,|\s*$)", body, re.S)}
        cells.append((kind, clean(name), pins))
    return ports, assigns, cells


def placement(path):
    text = open(path).read()
    die = [int(v) for v in re.search(r"DIEAREA \( 0 0 \) \( (\d+) (\d+) \)", text).groups()]
    body = text[text.index("\nCOMPONENTS"):text.index("END COMPONENTS")]
    where = {}
    for name, x, y, turn in re.findall(r"^\s*- (\S+) \S+ .*?\( (\d+) (\d+) \) (\w+)", body, re.M):
        where[name.replace("\\", "")] = (int(x) / SITE_X, int(y) / SITE_Y, TURNS.index(turn))
    return die, where


def b64(fmt, values):
    return base64.b64encode(struct.pack(f"<{len(values)}{fmt}", *values)).decode()


def build(variant, functions, widths, shapes):
    ALIASES.clear()
    if os.path.exists(os.path.join(HERE, "ff_aliases.json")):
        ALIASES.update(json.load(open(os.path.join(HERE, "ff_aliases.json"))).get(variant, {}))
    final = one(os.path.join(ROOT, "build/seu/synth", variant, "runs/*/final"))
    ports, assigns, cells = netlist(one(final + "/nl/*.v"))
    die, where = placement(one(final + "/def/*.def"))

    # Buffers, delay cells and `assign` do not change a value, so their output is another
    # name for their input. 'root' follows such names back to the cell that makes the value.
    source = dict(assigns)
    drawn, skipped = [], 0
    for kind, name, pins in cells:
        base = kind.rsplit("_", 1)[0]
        if base in PHYSICAL:
            skipped += 1
        elif base in BUFFERS and pins.get("X"):                # some clock loads drive nothing
            source[pins["X"]] = pins["A"]

    def root(net):
        while net in source:
            net = source[net]
        return net

    outport = {root(n): n for n, (d, w) in ports.items() if d == "output" and w == 1}
    for n, (d, w) in ports.items():
        if d == "output" and w > 1 and n in ("mem_addr", "mem_wdata", "mem_wstrb", "pcpi_rs1", "pcpi_rs2"):
            for i in range(w):
                outport.setdefault(root(f"{n}[{i}]"), f"{n}[{i}]")

    # Fault sites of the study, by the name of the flip-flop: 'cpuregs[5][3]' -> Site
    desc, ff = descriptor.load(os.path.join(ROOT, f"studies/seu/targets/soc_{variant}.yaml"))
    sites = {}
    for s in descriptor.sites(desc, ff):
        sig = s.signal[len("cpu."):]
        for b in (s.bit,) + tuple(s.also):
            sites[f"{sig}[{b}]"] = s
            if b == 0:
                sites.setdefault(sig, s)

    ids = {}
    def net(n):
        n = root(n)
        if n in ("1'b0", "1'b1"):
            return ("const0", "const1").index("const" + n[-1])
        return ids.setdefault(n, len(ids) + 2)                 # nets 0 and 1 are constants

    types, type_id, comb, ffs, names, extra = [], {}, [], [], [], []
    columns = {k: [] for k in "txynkr"}                        # type, x, y, net, kind, turn
    for kind, name, pins in cells:
        base = kind.rsplit("_", 1)[0]
        if base in PHYSICAL:
            continue
        x, y, turn = where[name]
        full = PREFIX + kind
        if full not in type_id:
            type_id[full] = len(types)
            types.append([kind, widths[full], shapes[full]])
        site_name = None
        if base in BUFFERS or base == "clkinv" and pins["A"].startswith("clk"):
            is_clock = "clk" in name and "clkbuf" in name or root(pins["A"]) == "clk"
            k, out = "clock" if is_clock else "buffer", pins.get("X") or pins.get("Y") or pins["A"]
        elif base == "conb":
            k, out = "tie", pins.get("LO", pins.get("HI"))
            if "LO" in pins:
                extra.append((net(pins["LO"]), 0))
            if "HI" in pins:
                extra.append((net(pins["HI"]), 1))
        elif base in ("dfxtp", "edfxtp"):
            out = pins["Q"]
            site_name = next((c for c in (alias(n, sites) for n in (out, outport.get(out, ""))) if c in sites), None)
            k = sites[site_name].unit if site_name else "other"
            ffs.append((net(pins["D"]), net(pins["DE"]) if base == "edfxtp" else NOTHING,
                        net(out), len(columns["t"])))
            s = sites.get(site_name)
            names.append(f"{s.signal[4:]}:{s.bit}" if s else "?" + (outport.get(out) or out))
        else:
            k = "logic"
            outs = [p for p in pins if p in functions[full]]
            if not outs:                                       # clock-tree load: output left open
                k, out = "clock", next(iter(pins.values()))
                for c, v in zip("txynkr", (type_id[full], round(x), round(y), net(out), KINDS.index(k), turn)):
                    columns[c].append(v)
                continue
            if len(outs) != 1:
                sys.exit(f"{variant}: {name} ({kind}) has outputs {outs}")
            out = pins[outs[0]]
            used = [p for p in sorted(pins) if p != outs[0]]
            comb.append((net(out), postfix(functions[full][outs[0]], used), [net(pins[p]) for p in used]))
        for c, v in zip("txynkr", (type_id[full], round(x), round(y), net(out), KINDS.index(k), turn)):
            columns[c].append(v)

    # Order the logic so that every gate comes after the gates that feed it.
    maker = {c[0]: i for i, c in enumerate(comb)}
    state, order = [0] * len(comb), []
    for start in range(len(comb)):
        stack = [start]
        while stack:
            i = stack[-1]
            if state[i] == 0:
                state[i] = 1
                for n in comb[i][2]:
                    j = maker.get(n)
                    if j is not None and state[j] == 0:
                        stack.append(j)
                    elif j is not None and state[j] == 1 and j != i:
                        pass                                   # checked below
            else:
                stack.pop()
                if state[i] == 1:
                    state[i] = 2
                    order.append(i)
    seen = set()
    for i in order:
        if any(n in maker and n not in seen for n in comb[i][2]):
            sys.exit(f"{variant}: the logic has a loop")
        seen.add(comb[i][0])

    funcs = sorted({c[1] for c in comb})
    program = []                                               # function, output, inputs...
    for i in order:
        out, f, ins = comb[i]
        program += [funcs.index(f), out] + ins
    driven = {c[0] for c in comb} | {f[2] for f in ffs} | {n for n, _ in extra} | {0, 1}
    inputs = {n: ports[n][1] for n in ports if ports[n][0] == "input" and n != "clk"}
    in_nets = {n: [net(n if w == 1 else f"{n}[{i}]") for i in range(w)] for n, w in inputs.items()}
    driven |= {i for v in in_nets.values() for i in v}
    want = ["mem_valid", "mem_instr", "trap", "mem_addr", "mem_wdata", "mem_wstrb"] + \
           (["seu_err"] if "seu_err" in ports else [])
    out_nets = {n: [net(n if ports[n][1] == 1 else f"{n}[{i}]") for i in range(ports[n][1])] for n in want}
    floating = {n for c in comb for n in c[2]} | {f[0] for f in ffs} | {n for v in out_nets.values() for n in v}
    if floating - driven:
        back = {v: k for k, v in ids.items()}
        sys.exit(f"{variant}: nets without a driver: {[back[n] for n in floating - driven][:5]}")

    found = {n for n in names if n[0] != "?"}
    total = len({(s.signal, s.bit) for s in sites.values()})
    data = {
        "variant": variant, "die_nm": die, "site_nm": [SITE_X, SITE_Y], "kinds": KINDS,
        "types": types, "cells": len(columns["t"]), "physical_cells": skipped,
        "type": b64("B", columns["t"]), "x": b64("H", columns["x"]), "y": b64("H", columns["y"]),
        "net": b64("H", columns["n"]), "kind": b64("B", columns["k"]), "turn": b64("B", columns["r"]),
        "nets": len(ids) + 2, "ties": extra, "funcs": [[f, len({c for c in f if c.isalpha()})] for f in funcs],
        "func_inputs": [next(len(c[2]) for c in comb if c[1] == f) for f in funcs],
        "logic": b64("H", program), "gates": len(order),
        "ffs": b64("I", [v for f in ffs for v in f]), "ff_names": names,
        "inputs": in_nets, "outputs": out_nets,
    }
    if len(ids) + 2 > 65535 or len(types) > 255:
        sys.exit(f"{variant}: too many nets or cell types for the compact format")
    path = os.path.join(HERE, "data", variant + ".json.gz")
    with open(path, "wb") as f:
        f.write(gzip.compress(json.dumps(data, separators=(",", ":")).encode(), 9, mtime=0))
    missing = sorted({f"{s.signal}:{s.bit}" for s in sites.values()} - {"cpu." + n for n in found})
    print(f"{variant}: {len(columns['t']):,} cells, {len(order):,} gates, {len(ffs):,} flip-flops, "
          f"{len(found):,}/{total:,} fault sites found on the die, {os.path.getsize(path) / 1024:.0f} KB"
          + (f"; missing {missing}" if missing else ""))


def programs():
    golden = json.load(open(os.path.join(ROOT, "studies/seu/results/golden_runs.json")))
    out = {}
    for w, g in golden.items():
        words, addr = {}, 0
        for tok in open(os.path.join(ROOT, f"build/seu/{w}.hex")).read().split():
            if tok[0] == "@":
                addr = int(tok[1:], 16)
            else:
                words[addr] = int(tok, 16)
                addr += 1
        text, func, spans = {}, None, []
        for line in open(os.path.join(ROOT, f"build/seu/{w}.dis")):
            m = re.match(r"^([0-9a-f]+) <(.+)>:", line)
            if m:
                func = m[2]
                spans.append([int(m[1], 16), func])
            m = re.match(r"^\s*([0-9a-f]+):\t([0-9a-f]{8})\s+(.*)", line)
            if m and func:
                text[int(m[1], 16)] = re.sub(r"\s+", " ", m[3].split("#")[0]).strip()
        out[w] = {"image": sorted(words.items()), "asm": text, "functions": spans,
                  "cycles": g["cycles"], "outputs": g["outputs"]}
    with open(os.path.join(HERE, "data", "programs.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"))


if __name__ == "__main__":
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    lib = library()
    programs()
    for v in sys.argv[1:] or ["h0", "h1", "h2", "h3", "h4", "h5"]:
        build(v, *lib)
