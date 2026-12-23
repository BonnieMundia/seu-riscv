"""Place the parts, wire them with route.cpp, add the copper planes: seu_board.kicad_pcb.
Run with KiCad's own Python (see the Makefile). The connections come from the schematic."""
import math
import os
import re
import subprocess
import sys

import pcbnew as K

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import design as D  # noqa: E402
from make_sch import kid, parse, uid  # noqa: E402

APP = "/Applications/KiCad/KiCad.app/Contents"
OX, OY = 60, 50                                                            # where the board sits on the drawing sheet
BUILD = os.path.join(HERE, "..", "..", "..", "build", "seu", "board")
mm = K.FromMM
P = lambda x, y: K.VECTOR2I(mm(x + OX), mm(y + OY))
F, B, IN1, IN2 = K.F_Cu, K.B_Cu, K.In1_Cu, K.In2_Cu
W, H = D.BOARD
# Inner layer 2 is shared by the three supplies: (x0, y0, x1, y1) rectangles. +3V3 fills what is left.
ZONE = {D.V5: [(0, 0, 19.6, 94), (0, 66.5, 130, 94)], D.V18: [(19.9, 32, 36, 44), (35.5, 29.5, 52.5, 46.5), (38, 21.2, 50.5, 30)]}
HEAVY = {("J1", D.V5): 3, ("J1", D.GND): 3, ("U4", D.V5): 3, ("U4", D.V33): 3, ("U5", D.V5): 2, ("U5", D.V18): 3, ("C1", D.V5): 3, ("C1", D.GND): 3, ("C5", D.V5): 3, ("C5", D.GND): 3}


def netlist():
    path = f"{BUILD}/board.net"
    subprocess.run([f"{APP}/MacOS/kicad-cli", "sch", "export", "netlist", "-o", path, f"{HERE}/seu_board.kicad_sch"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    net, nets = parse(open(path).read()), {}
    for n in kid(net, "nets")[1:]:
        for node in n:
            if isinstance(node, list) and node[0] == "node":
                nets[kid(node, "ref")[1], kid(node, "pin")[1]] = str(kid(n, "name")[1])
    about = {str(kid(c, "ref")[1]): {"Description": str((kid(c, "description") or ["", ""])[1]), "Datasheet": str((kid(c, "datasheet") or ["", ""])[1])}
             for c in kid(net, "components")[1:]}
    return nets, about


def outline(board):
    r = 3
    pts = [((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))]
    for a, b in pts:
        s = K.PCB_SHAPE(board, K.SHAPE_T_SEGMENT); s.SetStart(P(*a)); s.SetEnd(P(*b)); s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(.1)); board.Add(s)
    for cx, cy, a in ((r, r, 180), (W - r, r, 270), (W - r, H - r, 0), (r, H - r, 90)):
        q = lambda t: P(cx + r * math.cos(math.radians(t)), cy + r * math.sin(math.radians(t)))
        s = K.PCB_SHAPE(board, K.SHAPE_T_ARC); s.SetArcGeometry(q(a), q(a + 45), q(a + 90)); s.SetLayer(K.Edge_Cuts); s.SetWidth(mm(.1)); board.Add(s)


def zone(board, net, layer, rects, priority):
    z = K.ZONE(board)
    poly = z.Outline()                                                     # KiCad owns this object, we only fill it
    for x0, y0, x1, y1 in rects:
        one = K.SHAPE_POLY_SET(); one.NewOutline()
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            q = P(x, y); one.Append(q.x, q.y)
        poly.BooleanAdd(one)
    z.SetLayer(layer); z.SetNet(board.FindNet(net)); z.SetAssignedPriority(priority)
    z.SetLocalClearance(mm(.2)); z.SetMinThickness(mm(.2)); z.SetThermalReliefGap(mm(.25)); z.SetThermalReliefSpokeWidth(mm(.35)); z.SetIslandRemovalMode(K.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)


def words(board, t, x, y, size, layer=K.F_SilkS):
    s = K.PCB_TEXT(board); s.SetText(t); s.SetPosition(P(x, y)); s.SetTextSize(K.VECTOR2I(mm(size), mm(size))); s.SetTextThickness(mm(size * .15)); s.SetLayer(layer); board.Add(s)


def main():
    os.makedirs(BUILD, exist_ok=True)
    nets, about = netlist()
    path = f"{HERE}/seu_board.kicad_pcb"
    if os.path.exists(path):
        os.remove(path)
    board = K.NewBoard(path)
    board.SetCopperLayerCount(4)
    board.SetLayerType(IN1, K.LT_POWER); board.SetLayerType(IN2, K.LT_POWER)
    ids = {}
    for name in sorted(set(nets.values())):
        n = K.NETINFO_ITEM(board, name); board.Add(n); ids[name] = n.GetNetCode()
    outline(board)
    pads, power, by_net = [], [], {}
    for ref, (sym, value, fp, _, (x, y, rot), _) in D.PARTS.items():
        lib, name = fp.split(":")
        f = K.FootprintLoad(f"{HERE}/lib/seu.pretty" if lib == "seu" else f"{APP}/SharedSupport/footprints/{lib}.pretty", name)
        f.SetFPID(K.LIB_ID(lib, name)); f.SetReference(ref); f.SetValue(value); f.SetPath(K.KIID_PATH("/" + uid("sym" + ref)))
        for k, v in about.get(ref, {}).items():
            f.GetField(k).SetText(v)
        board.Add(f); f.SetOrientationDegrees(rot); f.SetPosition(P(0, 0))
        # centre of all pads, in plain numbers (KiCad's merged box objects do not stay valid in Python)
        e = [(b.GetLeft(), b.GetTop(), b.GetRight(), b.GetBottom()) for b in (p.GetBoundingBox() for p in f.Pads())]
        cx, cy = ((min(v[0] for v in e) + max(v[2] for v in e)) // 2, (min(v[1] for v in e) + max(v[3] for v in e)) // 2) if e else (P(0, 0).x, P(0, 0).y)
        f.SetPosition(K.VECTOR2I(P(0, 0).x + P(x, y).x - cx, P(0, 0).y + P(x, y).y - cy))
        f.Value().SetVisible(False)
        t = f.Reference(); small = ref[0] in "RCD" and ref[:2] != "DS"
        t.SetTextSize(K.VECTOR2I(mm(.8), mm(.8))) if small else None
        t.SetTextThickness(mm(.12)) if small else None
        if ref == "C13":                                                   # no room above it, next to the oscillator
            t.SetPosition(t.GetPosition() + K.VECTOR2I(mm(3), mm(1.4)))
        if ref[0] == "H":
            t.SetVisible(False)
        for p in f.Pads():
            net = nets.get((ref, p.GetNumber()))
            if net:
                p.SetNet(board.FindNet(net))
            b, code = p.GetBoundingBox(), ids.get(net, 0)
            thru = p.GetAttribute() in (K.PAD_ATTRIB_PTH, K.PAD_ATTRIB_NPTH)
            r = [K.ToMM(v) - o for v, o in ((b.GetLeft(), OX), (b.GetTop(), OY), (b.GetRight(), OX), (b.GetBottom(), OY))]
            if not (thru or p.IsOnLayer(F)):
                continue
            pads.append((*r, 3 if thru else 1, code))
            if net in D.POWER:
                if not thru:
                    power += [(net, len(pads) - 1)] * HEAVY.get((ref, net), 1)
            elif net:
                by_net.setdefault(net, []).append(len(pads) - 1)
    # ---- wires
    lines = [f"size {W} {H} {len(ids)}"] + ["pad " + " ".join(f"{v:.3f}" for v in p[:4]) + f" {p[4]} {p[5]}" for p in pads]
    order = {D.GND: 0, D.V5: 1, D.V18: 2, D.V33: 3}
    free = [(19.8, 0, 130, 19.3), (52.7, 0, 130, 66.3), (19.8, 0, 35.3, 31.8), (19.8, 46.7, 130, 66.3), (19.8, 44.2, 35.3, 66.3), (50.7, 0, 130, 29.3)]
    for n, rects in ((D.GND, [(0, 0, W, H)]), (D.V5, ZONE[D.V5]), (D.V18, ZONE[D.V18]), (D.V33, free)):
        lines.append(f"zone {order[n]} " + " ".join(f"{v}" for r in rects for v in r))
    lines += [f"net {ids[n]} " + " ".join(map(str, p)) for n, p in sorted(by_net.items()) if len(p) > 1]
    lines += [f"drop {ids[n]} {p} {order[n]}" for n, p in power]
    open(f"{BUILD}/route.in", "w").write("\n".join(lines) + "\n")
    subprocess.run(["clang++", "-O2", "-std=c++17", "-o", f"{BUILD}/route", f"{HERE}/route.cpp"], check=True)
    out = subprocess.run([f"{BUILD}/route", f"{BUILD}/route.in"], stdout=subprocess.PIPE, text=True)
    print("router:", "all connections made" if out.returncode == 0 else f"NOT finished (code {out.returncode})")
    names = {v: k for k, v in ids.items()}
    for line in out.stdout.splitlines():
        k, *v = line.split()
        net = int(v[0])
        if k == "seg":
            t = K.PCB_TRACK(board); t.SetStart(P(float(v[2]), float(v[3]))); t.SetEnd(P(float(v[4]), float(v[5]))); t.SetLayer(B if v[1] == "1" else F); t.SetWidth(mm(.15))
        else:
            t = K.PCB_VIA(board); t.SetPosition(P(float(v[1]), float(v[2]))); t.SetWidth(mm(.6)); t.SetDrill(mm(.3))
        t.SetNetCode(net); board.Add(t)
    # ---- copper areas: ground on inner layer 1 and in every gap outside, supplies on inner layer 2
    all_ = [(.5, .5, W - .5, H - .5)]
    zone(board, D.GND, IN1, all_, 0)
    zone(board, D.V33, IN2, all_, 0)
    clip = lambda r: (max(r[0], .5), max(r[1], .5), min(r[2], W - .5), min(r[3], H - .5))
    zone(board, D.V5, IN2, [clip(r) for r in ZONE[D.V5]], 2)
    zone(board, D.V18, IN2, ZONE[D.V18], 3)
    zone(board, D.V5, F, [(6, 10, 17.5, 16.8), (6, 12, 19.6, 46), (4, 20, 19.6, 60)], 2)
    zone(board, D.V33, F, [(22.3, 7, 30, 15)], 3)
    zone(board, D.V18, F, [(18.4, 33, 25.3, 41.5)], 3)
    zone(board, D.GND, F, all_, 0); zone(board, D.GND, B, all_, 0)
    words(board, "SEU study: PicoRV32 demonstration board", 78, 3.2, 1.3)
    words(board, "concept only, CPU chip not manufactured", 78, 5.6, 1)
    for t, y in (("DONE", 33), ("TRAP", 41), ("ERROR", 49), ("POWER", 57)):
        words(board, t, 122, y + 2.6, 1)
    words(board, "RESET", 119, 18.6, 1.2); words(board, "5 V 3 A", 5, 21, 1)
    K.SaveBoard(path, board)
    board = K.LoadBoard(path)                                              # loaded again so that the project's distance rules apply
    K.ZONE_FILLER(board).Fill(board.Zones())
    K.SaveBoard(path, board)
    print("tracks", sum(t.GetClass() == "PCB_TRACK" for t in board.GetTracks()), "vias", sum(t.GetClass() == "PCB_VIA" for t in board.GetTracks()))


main()
