#!/usr/bin/env python3
"""Draw seu_board.kicad_sch (and our three symbols, lib/seu.kicad_sym) from design.py."""
import json
import os
import re
import uuid

import design as D

HERE = os.path.dirname(os.path.abspath(__file__))
KICAD = os.environ.get("KICAD_SHARE", "/Applications/KiCad/KiCad.app/Contents/SharedSupport")
G = 2.54


def uid(name):
    return str(uuid.uuid5(uuid.UUID("5e0b0a2d-0000-4000-8000-000000000001"), name))


# ---------- small S-expression reader and writer ----------
class Q(str):
    """A quoted string."""


def parse(text):
    stack = [[]]
    for m in re.finditer(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)', text):
        if m[2] == "(":
            stack.append([])
        elif m[2] == ")":
            x = stack.pop()
            stack[-1].append(x)
        else:
            stack[-1].append(Q(m[1]) if m[1] is not None else m[3])
    return stack[0][0]


def dump(x):
    if isinstance(x, list):
        return "(" + " ".join(dump(i) for i in x) + ")"
    if isinstance(x, Q):
        return f'"{x}"'
    return f"{round(x, 4):g}" if isinstance(x, float) else str(x)


def kid(x, name):
    return next((i for i in x if isinstance(i, list) and i[0] == name), None)


# ---------- symbols ----------
def text(size=1.27, hide=False, justify=None):
    e = ["effects", ["font", ["size", size, size]]]
    if justify:
        e.append(["justify", justify])
    if hide:
        e.append(["hide", "yes"])
    return e


def our_symbol(name, ref, desc, pins, w, h, sheet):
    """pins: (number, name, type, x, y, angle, hidden)."""
    s = ["symbol", Q(name), ["pin_names", ["offset", 1.016]], ["exclude_from_sim", "no"], ["in_bom", "yes"], ["on_board", "yes"]]
    for k, v, y in (("Reference", ref, h / 2 + 13.97), ("Value", name, h / 2 + 11.43), ("Footprint", "", 0), ("Datasheet", sheet, 0), ("Description", desc, 0)):
        s.append(["property", Q(k), Q(v), ["at", 0, float(y), 0], text(hide=k not in ("Reference", "Value"))])
    s.append(["symbol", Q(name + "_0_1"), ["rectangle", ["start", -w / 2, h / 2], ["end", w / 2, -h / 2],
                                          ["stroke", ["width", 0.254], ["type", "default"]], ["fill", ["type", "background"]]]])
    body = ["symbol", Q(name + "_1_1")]
    for num, pn, kind, x, y, a, hidden in pins:
        p = ["pin", kind, "line", ["at", float(x), float(y), a], ["length", 0 if hidden else G]]
        if hidden:
            p.append(["hide", "yes"])
        body.append(p + [["name", Q(pn), text()], ["number", Q(str(num)), text(1.0)]])
    s.append(body)
    return s


def column(items, x, angle, top):
    return [(n, name, kind, x, top - G * i, angle, False) for i, (n, name, kind) in enumerate(items) if name]


def make_symbols():
    kind = lambda n: "power_in" if n in D.POWER else "input" if n in ("CLK", "~{RESET}") else "bidirectional" if n[0] == "D" and n[1:].isdigit() else "output"
    order = lambda n: (0, int(n[1:])) if n[1:].isdigit() and n[0] in "AD" else (1, 0)
    by = {}
    for pin, n in D.U1.items():
        by.setdefault(n, []).append(pin)
    sig = lambda f: sorted([(by[n][0], n, kind(n)) for n in by if n and n not in D.POWER and f(n)], key=lambda p: order(p[1]))
    gap = [(0, "", "")]
    left = sig(lambda n: n in ("CLK", "~{RESET}")) + gap + sig(lambda n: n in ("STROBE", "DONE", "TRAP", "ERROR")) + gap
    for v in (D.V18, D.V33, D.GND):
        left += [(p, v.strip("+"), "power_in") for p in by[v]] + gap * 2
    right = sig(lambda n: n[0] == "D" and n[1:].isdigit()) + gap + sig(lambda n: n[0] == "A") + gap + sig(lambda n: n[:3] in ("~{C", "~{O", "~{W", "~{B"))
    h = G * (max(len(left), len(right)) // 2 * 2 + 2)
    pins = column(left, -G * 11, 0, h / 2 - G) + column(right, G * 11, 180, h / 2 - G)
    pins += [(p, "NC", "no_connect", -G * 3 + G * (i % 6), h / 2 - G * 4 - G * (i // 6), 0, True) for i, p in enumerate(by[None])]
    cpu = our_symbol("SEU_CPU", "U", "PicoRV32 core of this study in an assumed 144-pin ceramic package (never manufactured)", pins, G * 20, h, "")

    P = {n: p for p, n in D.SRAM_PINS.items()}
    num = lambda n: next(p for p, m in D.SRAM_PINS.items() if m == n)
    left = [(num(f"A{i}"), f"A{i}", "input") for i in range(16)] + gap + [(P[n], n, "input") for n in ("~{CE}", "~{OE}", "~{WE}", "~{LB}", "~{UB}")]
    right = [(num(f"IO{i}"), f"IO{i}", "bidirectional") for i in range(16)]
    h = G * 24
    pins = column(left, -G * 6, 0, h / 2 - G) + column(right, G * 6, 180, h / 2 - G)
    many = lambda n: [p for p, m in D.SRAM_PINS.items() if m == n]
    pins += [(p, "VDD", "power_in", -G + 2 * G * i, h / 2 + G, 270, False) for i, p in enumerate(many("VDD"))]
    pins += [(p, "GND", "power_in", -G + 2 * G * i, -h / 2 - G, 90, False) for i, p in enumerate(many("GND"))]
    pins += [(p, "NC", "no_connect", 0, -G * 6 - G * i, 0, True) for i, p in enumerate(many("NC"))]
    ram = our_symbol("IS61WV6416BLL", "U", "64K x 16 static RAM, 3.3 V, 12 ns, TSOP-II-44", pins, G * 10, h, "IS61/64WV6416BLL, ISSI, April 2019")

    n = {v: k for k, v in D.HEX_PINS.items()}
    pins = column([(n["A"], "A", "input"), (n["B"], "B", "input"), (n["C"], "C", "input"), (n["D"], "D", "input"), (n["STB"], "STB", "input"),
                   (n["BI"], "BI", "input")], -G * 4, 0, G * 3)
    pins += column([(n["DPL"], "DPL", "passive"), (n["DPR"], "DPR", "passive")], G * 4, 180, G * 3)
    pins += [(n["VCC"], "VCC", "power_in", -G, G * 5, 270, False), (n["VLED"], "VLED", "power_in", G, G * 5, 270, False), (n["GND"], "GND", "power_in", 0, -G * 5, 90, False)]
    hexd = our_symbol("TIL311", "DS", "Hexadecimal LED display with latch and decoder (obsolete part)", pins, G * 6, G * 8, "SODS001D, Texas Instruments")
    return {"seu:" + s[1]: s for s in (cpu, ram, hexd)}


_libs = {}


def library_symbol(lib_id):
    """A KiCad library symbol with its parent merged in ("extends"), ready to embed in a sheet."""
    lib, name = lib_id.split(":")
    if lib not in _libs:
        _libs[lib] = {s[1]: s for s in parse(open(f"{KICAD}/symbols/{lib}.kicad_sym").read()) if isinstance(s, list) and s[0] == "symbol"}
    s = _libs[lib][name]
    parent = kid(s, "extends")
    if parent:
        own = {p[1]: p for p in s if isinstance(p, list) and p[0] == "property"}
        base = _libs[lib][parent[1]]
        out = [own.get(x[1], x) if isinstance(x, list) and x[0] == "property" else x for x in base]
        out = parse(dump(out).replace(f'(symbol "{parent[1]}', f'(symbol "{name}'))
        return out
    return s


def pins_of(sym):
    out = {}
    for unit in sym:
        if isinstance(unit, list) and unit[0] == "symbol":
            for p in unit:
                if isinstance(p, list) and p[0] == "pin":
                    x, y, a = (float(v) for v in kid(p, "at")[1:4])
                    out[kid(p, "number")[1]] = (x, y, int(a), p[1])
    return out


# ---------- the sheet ----------
class Sheet:
    def __init__(self):
        self.items, self.libs, self.n = [], {}, 0
        self.root = uid("root")

    def key(self, what):
        self.n += 1
        return uid(f"{what}{self.n}")

    def wire(self, a, b):
        if a != b:
            self.items.append(["wire", ["pts", ["xy", *map(float, a)], ["xy", *map(float, b)]], ["stroke", ["width", 0], ["type", "default"]], ["uuid", Q(self.key("w"))]])

    def label(self, net, at, angle):
        just = "right" if angle in (180, 270) else "left"
        self.items.append(["label", Q(net), ["at", float(at[0]), float(at[1]), angle], ["effects", ["font", ["size", 1.27, 1.27]], ["justify", just, "bottom"]], ["uuid", Q(self.key("l"))]])

    def note(self, t, at, size):
        self.items.append(["text", Q(t), ["exclude_from_sim", "no"], ["at", float(at[0]), float(at[1]), 0], ["effects", ["font", ["size", size, size]], ["justify", "left", "top"]], ["uuid", Q(self.key("t"))]])

    def symbol(self, lib_id, ref, value, footprint, at, hidden=()):
        sym = self.libs.get(lib_id)
        if sym is None:
            sym = OURS.get(lib_id) or library_symbol(lib_id)
            self.libs[lib_id] = sym = ["symbol", Q(lib_id)] + sym[2:]
        x, y = at
        s = ["symbol", ["lib_id", Q(lib_id)], ["at", float(x), float(y), 0], ["unit", 1], ["exclude_from_sim", "no"], kid(sym, "in_bom"), ["on_board", "yes"], ["dnp", "no"], ["uuid", Q(uid("sym" + ref))]]
        for p in sym:
            if isinstance(p, list) and p[0] == "property" and p[1] in ("Reference", "Value", "Footprint", "Datasheet", "Description"):
                px, py, pa = (float(v) for v in kid(p, "at")[1:4])
                v = {"Reference": ref, "Value": value, "Footprint": footprint}.get(p[1], p[2])
                eff = kid(p, "effects") or text()
                just = kid(eff, "justify")
                hide = p[1] not in ("Reference", "Value") or p[1] in hidden
                s.append(["property", Q(p[1]), Q(v), ["at", x + px, y - py, int(pa)], text(hide=hide, justify=just[1] if just else None)])
        for n in pins_of(sym):
            s.append(["pin", Q(n), ["uuid", Q(uid(f"pin{ref}{n}"))]])
        s.append(["instances", ["project", Q("seu_board"), ["path", Q("/" + self.root), ["reference", Q(ref)], ["unit", 1]]]])
        self.items.append(s)
        return {n: (x + px, y - py, a, kind) for n, (px, py, a, kind) in pins_of(sym).items()}

    def power(self, net, at):
        self.pw = getattr(self, "pw", 0) + 1
        self.symbol("power:" + net, f"#PWR{self.pw:03d}", net, "", at, hidden=("Reference",))

    def part(self, ref, at):
        lib_id, value, fp, nets, _, _ = D.PARTS[ref]
        nets = {str(k): v for k, v in nets.items()}
        groups, seen = {}, set()
        for n, (x, y, a, kind) in self.symbol(lib_id, ref, value, fp, at).items():
            if kind == "no_connect" or (x, y) in seen:                   # pins drawn on top of each other are one connection
                continue
            seen.add((x, y))
            net = nets.get(n)
            dx, dy = {0: (-1, 0), 180: (1, 0), 90: (0, 1), 270: (0, -1)}[a]
            if net is None:
                self.items.append(["no_connect", ["at", float(x), float(y)], ["uuid", Q(self.key("nc"))]])
                continue
            far = 3 if net in D.POWER and dx and ref not in ("U1", "J1", "X1") else 1   # clear of the neighbours' labels
            end = (x + dx * G * far, y + dy * G)
            if net in D.POWER:
                groups.setdefault((net, a, x if dx else None), []).append(end)
                self.wire((x, y), end)
            elif dx:
                self.wire((x, y), end)
                self.label(net, end, 180 if dx < 0 else 0)
            else:
                self.wire((x, y), end)
                self.label(net, end, 270 if dy > 0 else 90)
        for (net, a, x), ends in groups.items():                         # join neighbours, then one power symbol
            ends.sort(key=lambda p: (p[1], p[0]))
            run = [ends[0]]
            for p in ends[1:] + [None]:
                if p and x is not None and abs(p[1] - run[-1][1] - G) < .01:
                    self.wire(run[-1], p)
                    run.append(p)
                    continue
                if x is None or len(run) == 1:
                    for q in run:
                        self.power(net, q)
                else:
                    self.power(net, run[-1] if net == D.GND else run[0])
                run = [p]
        # note: joined ends need a junction dot wherever three wires meet
        for (net, a, x), ends in groups.items():
            if x is not None:
                for p in ends:
                    if sum(abs(p[1] - q[1]) < G + .01 for q in ends) == 3:
                        self.items.append(["junction", ["at", *map(float, p)], ["diameter", 0], ["color", 0, 0, 0, 0], ["uuid", Q(self.key("j"))]])

    def save(self, path):
        libs = ["lib_symbols"] + list(self.libs.values())
        head = ["kicad_sch", ["version", 20250114], ["generator", Q("eeschema")], ["generator_version", Q("9.0")], ["uuid", Q(self.root)], ["paper", Q("A2")],
                ["title_block", ["title", Q("SEU study: PicoRV32 demonstration board")], ["date", Q("2026-12-23")], ["rev", Q("1")],
                 ["comment", 1, Q("Concept only: chip U1 was never made, its package is assumed")]], libs]
        tail = [["sheet_instances", ["path", Q("/"), ["page", Q("1")]]], ["embedded_fonts", "no"]]
        with open(path, "w") as f:
            f.write("(" + "\n ".join(dump(x) for x in head + self.items + tail) + "\n)\n")


OURS = make_symbols()


def main():
    with open(f"{HERE}/lib/seu.kicad_sym", "w") as f:
        f.write(dump(["kicad_symbol_lib", ["version", 20241209], ["generator", Q("make_sch")], ["generator_version", Q("9.0")]] + list(OURS.values())) + "\n")
    s = Sheet()
    g = lambda c, r: (G * c, G * r)
    s.note("CPU", g(14, 11), 4)
    s.part("U1", g(35, 50))
    s.note("MEMORY  64K x 32", g(66, 11), 4)
    s.part("U2", g(76, 32))
    s.part("U3", g(76, 66))
    s.note("POWER  USB-C 5 V in, 3.3 V for pads and memory, 1.8 V for the core", g(100, 11), 4)
    s.part("J1", g(108, 26))
    for i, r in enumerate(("R1", "R2", "C1", "C2")):
        s.part(r, g(121 + 7 * i, 26))
    s.part("U4", g(154, 24)); s.part("C3", g(165, 26)); s.part("U5", g(178, 24)); s.part("C4", g(189, 26)); s.part("C5", g(198, 26))
    for i, net in enumerate((D.V5, D.GND)):                              # tell the rule checker where power enters
        p = g(205 + 8 * i, 26)
        s.symbol("power:PWR_FLAG", f"#FLG{i + 1:02d}", "PWR_FLAG", "", p, hidden=("Reference",))
        s.wire(p, (p[0] + G * 2, p[1])); s.power(net, (p[0] + G * 2, p[1]))
    s.note("CLOCK, RESET, STATUS LIGHTS", g(100, 40), 4)
    s.part("X1", g(108, 52)); s.part("R3", g(121, 52)); s.part("R4", g(130, 52)); s.part("C6", g(137, 52)); s.part("SW1", g(148, 52)); s.part("U6", g(164, 52)); s.part("U7", g(182, 52))
    for i, (d, r) in enumerate((("D1", "R5"), ("D2", "R6"), ("D3", "R7"), ("D4", "R8"))):
        s.part(d, g(108 + 25 * i, 66)); s.part(r, g(117 + 25 * i, 66))
    s.note("ANSWER DISPLAY  32 data bits, 4 per digit, captured by LATCH", g(66, 88), 4)
    for i in range(8):
        s.part(f"DS{i + 1}", g(72 + 18 * i, 100))
    s.note("DECOUPLING  one 100 nF next to each supply pin group", g(100, 74), 4)
    for i in range(19):
        s.part(f"C{7 + i}", g(103 + 6 * i, 82))
    for i in range(4):
        s.part(f"H{i + 1}", g(14 + 8 * i, 103))
    s.save(f"{HERE}/seu_board.kicad_sch")
    json.dump({"meta": {"filename": "seu_board.kicad_pro", "version": 3}, "board": {"design_settings": {"rules": {
        "min_clearance": .15, "min_track_width": .15, "min_via_diameter": .6, "min_through_hole_diameter": .3, "min_copper_edge_clearance": .4, "min_hole_to_hole": .25, "min_via_annular_width": .13}}},
        "net_settings": {"classes": [{"name": "Default", "clearance": .15, "track_width": .15, "via_diameter": .6, "via_drill": .3, "wire_width": 6, "bus_width": 12}], "meta": {"version": 4}}},
        open(f"{HERE}/seu_board.kicad_pro", "w"), indent=1)
    for t, ext, uri in (("sym", "kicad_sym", "seu.kicad_sym"), ("fp", "", "seu.pretty")):
        with open(f"{HERE}/{t}-lib-table", "w") as f:
            f.write(f'({t}_lib_table\n (version 7)\n (lib (name "seu")(type "KiCad")(uri "${{KIPRJMOD}}/lib/{uri}")(options "")(descr "Parts of this board"))\n)\n')


if __name__ == "__main__":
    main()
