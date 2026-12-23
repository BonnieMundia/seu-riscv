#!/usr/bin/env python3
"""3D models (STEP) and footprints for the parts KiCad does not have: the CPU package and the TIL311.
Every shape is a set of coloured boxes. x right, y up, z out of the board, in mm."""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = os.environ.get("KICAD_SHARE", "/Applications/KiCad/KiCad.app/Contents/SharedSupport")


def step(path, name, boxes):
    """boxes: (x0, y0, z0, x1, y1, z1, (r, g, b))."""
    out, n = [], 0

    def add(text):
        nonlocal n
        n += 1
        out.append(f"#{n}={text};")
        return f"#{n}"

    app = add("APPLICATION_CONTEXT('core data for automotive mechanical design processes')")
    add(f"APPLICATION_PROTOCOL_DEFINITION('international standard','automotive_design',2000,{app})")
    prod = add(f"PRODUCT('{name}','{name}','',({add(f'PRODUCT_CONTEXT($,{app},$)'.replace('$', chr(39) * 2, 1).replace('$', chr(39) + 'mechanical' + chr(39)))}))")
    form = add(f"PRODUCT_DEFINITION_FORMATION('','',{prod})")
    pd = add(f"PRODUCT_DEFINITION('design','',{form},{add(f'''PRODUCT_DEFINITION_CONTEXT('part definition',{app},'design')''')})")
    shape = add(f"PRODUCT_DEFINITION_SHAPE('','',{pd})")
    mm, rad, sr = add("(LENGTH_UNIT()NAMED_UNIT(*)SI_UNIT(.MILLI.,.METRE.))"), add("(NAMED_UNIT(*)PLANE_ANGLE_UNIT()SI_UNIT($,.RADIAN.))"), add("(NAMED_UNIT(*)SI_UNIT($,.STERADIAN.)SOLID_ANGLE_UNIT())")
    unc = add(f"UNCERTAINTY_MEASURE_WITH_UNIT(LENGTH_MEASURE(1.E-05),{mm},'distance_accuracy_value','')")
    ctx = add(f"(GEOMETRIC_REPRESENTATION_CONTEXT(3)GLOBAL_UNCERTAINTY_ASSIGNED_CONTEXT(({unc}))GLOBAL_UNIT_ASSIGNED_CONTEXT(({mm},{rad},{sr}))REPRESENTATION_CONTEXT('',''))")
    num = lambda v: f"{v:.5f}"
    point = lambda p: add(f"CARTESIAN_POINT('',({','.join(map(num, p))}))")
    direction = lambda d: add(f"DIRECTION('',({','.join(map(num, d))}))")
    solids, styles = [], []
    for x0, y0, z0, x1, y1, z1, color in boxes:
        c = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
        vert = [add(f"VERTEX_POINT('',{point(p)})") for p in c]
        edges = {}

        def edge(a, b):
            if (a, b) in edges:
                return edges[a, b], ".T."
            if (b, a) in edges:
                return edges[b, a], ".F."
            d = [q - p for p, q in zip(c[a], c[b])]
            length = sum(abs(v) for v in d)
            line = add(f"LINE('',{point(c[a])},{add(f'''VECTOR('',{direction([v / length for v in d])},1.)''')})")
            edges[a, b] = add(f"EDGE_CURVE('',{vert[a]},{vert[b]},{line},.T.)")
            return edges[a, b], ".T."

        faces = []
        for loop, normal, ref in (((0, 2, 3, 1), (0, 0, -1), (1, 0, 0)), ((4, 5, 7, 6), (0, 0, 1), (1, 0, 0)), ((0, 1, 5, 4), (0, -1, 0), (1, 0, 0)),
                                  ((2, 6, 7, 3), (0, 1, 0), (1, 0, 0)), ((0, 4, 6, 2), (-1, 0, 0), (0, 1, 0)), ((1, 3, 7, 5), (1, 0, 0), (0, 1, 0))):
            oe = []
            for a, b in zip(loop, loop[1:] + loop[:1]):
                e, sense = edge(a, b)
                oe.append(add(f"ORIENTED_EDGE('',*,*,{e},{sense})"))
            bound = add(f"FACE_OUTER_BOUND('',{add(f'''EDGE_LOOP('',({','.join(oe)}))''')},.T.)")
            plane = add(f"PLANE('',{add(f'''AXIS2_PLACEMENT_3D('',{point(c[loop[0]])},{direction(normal)},{direction(ref)})''')})")
            faces.append(add(f"ADVANCED_FACE('',({bound}),{plane},.T.)"))
        s = add(f"MANIFOLD_SOLID_BREP('',{add(f'''CLOSED_SHELL('',({','.join(faces)}))''')})")
        solids.append(s)
        rgb = add(f"COLOUR_RGB('',{','.join(map(num, color))})")
        fill = add(f"SURFACE_STYLE_FILL_AREA({add(f'''FILL_AREA_STYLE('',({add(f'''FILL_AREA_STYLE_COLOUR('',{rgb})''')}))''')})")
        style = add(f"PRESENTATION_STYLE_ASSIGNMENT(({add(f'''SURFACE_STYLE_USAGE(.BOTH.,{add(f'''SURFACE_SIDE_STYLE('',({fill}))''')})''')}))")
        styles.append(add(f"STYLED_ITEM('color',({style}),{s})"))
    axis = add(f"AXIS2_PLACEMENT_3D('',{point((0, 0, 0))},{direction((0, 0, 1))},{direction((1, 0, 0))})")
    rep = add(f"ADVANCED_BREP_SHAPE_REPRESENTATION('',({','.join([axis] + solids)}),{ctx})")
    add(f"SHAPE_DEFINITION_REPRESENTATION({shape},{rep})")
    add(f"MECHANICAL_DESIGN_GEOMETRIC_PRESENTATION_REPRESENTATION('',({','.join(styles)}),{ctx})")
    with open(path, "w") as f:
        f.write("ISO-10303-21;\nHEADER;\nFILE_DESCRIPTION(('" + name + "'),'2;1');\nFILE_NAME('" + name + "','2026-12-23T00:00:00',(''),(''),'','','');\n"
                "FILE_SCHEMA(('AUTOMOTIVE_DESIGN { 1 0 10303 214 1 1 1 1 }'));\nENDSEC;\nDATA;\n" + "\n".join(out) + "\nENDSEC;\nEND-ISO-10303-21;\n")


def ring(outer, inner, z0, z1, color):
    o, i = outer / 2, inner / 2
    return [(-o, i, z0, o, o, z1, color), (-o, -o, z0, o, -i, z1, color), (-o, -i, z0, -i, i, z1, color), (i, -i, z0, o, i, z1, color)]


def cpu():
    ceramic, gold, lead, silicon = (.42, .38, .40), (.90, .70, .28), (.75, .75, .73), (.10, .11, .16)
    b = [(-10, -10, .3, 10, 10, 1.2, ceramic), (-2.5, -2.5, 1.2, 2.5, 2.5, 1.21, gold)]
    b += ring(20, 5, 1.2, 1.6, ceramic) + ring(20, 7.4, 1.6, 2.3, ceramic) + ring(9, 7.4, 2.3, 2.34, gold)
    b.append((-.65, -.65, 1.21, .65, .65, 1.5, silicon))                 # our core is 0.44 x 0.46 mm; the rest is pads
    for i in range(36):
        p = (i - 17.5) * .5
        for s in (-1, 1):
            for lo, hi, z0, z1 in ((10, 10.6, 1.03, 1.16), (10.47, 10.6, .13, 1.03), (10.47, 11.2, 0, .13)):
                a, c = sorted((s * lo, s * hi))
                b += [(a, p - .1, z0, c, p + .1, z1, lead), (p - .1, a, z0, p + .1, c, z1, lead)]
    return b


def til311():
    """Sizes from the drawing on page 1 of the TIL311 datasheet. The origin is pin 1."""
    cx, cy, red, dot, pin = 3.81, -7.62, (.42, .02, .03), (1, .45, .35), (.75, .75, .73)
    b = [(cx - 5.08, cy - 9.4, .4, cx + 5.08, cy + 9.4, 3.6, red)]
    for r in range(7):
        for c in range(4):
            if r in (0, 3, 6) or c in (0, 3):
                y = cy + 5.84 - r * 1.15
                x = cx - 2.15 + c * 1.433 + (3 - r) * 1.15 * .0875       # characters lean 5 degrees
                b.append((x - .25, y - .25, 3.6, x + .25, y + .25, 3.63, dot))
    for n in (1, 2, 3, 4, 5, 7, 8, 10, 12, 13, 14):
        x, y = (0, -2.54 * (n - 1)) if n <= 7 else (7.62, -2.54 * (14 - n))
        b.append((x - .25, y - .25, -3.2, x + .25, y + .25, .4, pin))
    return b


def footprint(source, target, models, change):
    t = open(f"{SHARE}/footprints/{source}.kicad_mod").read()
    old, new = source.split("/")[1], os.path.basename(target)
    t = change(t.replace(f'(footprint "{old}"', f'(footprint "{new}"').replace(f'(property "Value" "{old}"', f'(property "Value" "{new}"'))
    t = t[:t.index("\t(model ")]
    for m in models:
        t += f'\t(model "${{KIPRJMOD}}/lib/models/{m}.step"\n\t\t(offset\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t\t(scale\n\t\t\t(xyz 1 1 1)\n\t\t)\n\t\t(rotate\n\t\t\t(xyz 0 0 0)\n\t\t)\n\t)\n'
    with open(f"{HERE}/lib/{target}.kicad_mod", "w") as f:
        f.write(t + ")\n")


def without_pads(t, numbers):
    for n in numbers:
        t = re.sub(r'\t\(pad "%s" .*?\n\t\)\n' % n, "", t, flags=re.S)
    return t


def main():
    step(f"{HERE}/lib/models/cpu_package.step", "cpu_package", cpu())
    step(f"{HERE}/lib/models/cpu_lid.step", "cpu_lid", [(-4.5, -4.5, 2.34, 4.5, 4.5, 2.59, (.80, .79, .76))])
    step(f"{HERE}/lib/models/til311.step", "til311", til311())
    footprint("Package_QFP.pretty/LQFP-144_20x20mm_P0.5mm", "seu.pretty/CERAMIC-144_20x20mm_P0.5mm", ["cpu_package", "cpu_lid"], lambda t: t)
    footprint("Package_DIP.pretty/DIP-14_W7.62mm", "seu.pretty/TIL311", ["til311"], lambda t: without_pads(t, (6, 9, 11)))


if __name__ == "__main__":
    main()
