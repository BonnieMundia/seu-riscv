"""Run by KLayout (see the Makefile): from the finished H0 layout, write build/seu/film/
  die_top.png, die_low.png   the whole die, all metal layers / only the lowest ones
  window.json                every shape in a small window around the struck flip-flop, for 3D"""
import json
import os

import pya

OUT = os.environ["FILM_OUT"]
run = json.load(open(f"{OUT}/run.json"))
view = pya.LayoutView()
view.load_layout(os.environ["FILM_GDS"], True)
layout = view.active_cellview().layout()
top = view.active_cellview().cell
W, H = (v / 1000 for v in run["die_nm"])
# name: (GDS layer, datatype), colour of the picture
LAYERS = {"diff": (65, 20, 0x24405c), "poly": (66, 20, 0x6b2f3a), "li1": (67, 20, 0x4b5d78), "met1": (68, 20, 0x7f8fa8), "met2": (69, 20, 0xb08a5a),
          "met3": (70, 20, 0xc79c5e), "met4": (71, 20, 0xd9b070), "met5": (72, 20, 0xf0cf8e)}
CUTS = {"licon": (66, 44), "mcon": (67, 44), "via": (68, 44), "via2": (69, 44), "via3": (70, 44), "via4": (71, 44)}


def picture(name, layers, box, w, h):
    view.clear_layers()
    for n in layers:                                                       # later layers are drawn on top
        l, d, c = LAYERS[n]
        p = pya.LayerPropertiesNode()
        p.source = f"{l}/{d}"
        p.fill_color = p.frame_color = c
        p.dither_pattern = 0
        p.width = 0
        view.insert_layer(view.end_layers(), p)
    for k, v in (("background-color", "#0d141d"), ("grid-visible", "false"), ("text-visible", "false"), ("cell-box-visible", "false"), ("guiding-shape-visible", "false")):
        view.set_config(k, v)
    view.max_hier()
    view.get_pixels_with_options(w, h, 1, 2, 1.0, box).write_png(f"{OUT}/{name}.png")


die = pya.DBox(0, 0, W, H)
picture("die_top", LAYERS, die, 6000, round(6000 * H / W))
picture("die_low", ["diff", "poly", "li1", "met1"], die, 6000, round(6000 * H / W))

sx, sy = (v / 1000 for v in run["site_nm"])
x, y, sites, _ = run["cells"][run["hit_cell"]]
cell = [x * sx, y * sy, (x + sites) * sx, (y + 1) * sy]
cx, cy = (cell[0] + cell[2]) / 2, (cell[1] + cell[3]) / 2
box = [cx - 34, cy - 24, cx + 34, min(cy + 24, H)]
clip = pya.Region(pya.DBox(*box).to_itype(layout.dbu))
shapes = {}
for n, spec in {**LAYERS, **CUTS}.items():
    r = pya.Region(top.begin_shapes_rec_touching(layout.layer(spec[0], spec[1]), pya.DBox(*box).to_itype(layout.dbu))) & clip
    r.merge()
    shapes[n] = []
    for p in r.each():
        for q in ([p] if p.holes() == 0 else p.decompose_trapezoids()):
            q = q if isinstance(q, pya.Polygon) else pya.Polygon(q)
            shapes[n].append([round(v * layout.dbu, 3) for pt in q.each_point_hull() for v in (pt.x, pt.y)])
json.dump({"box": box, "cell": cell, "shapes": shapes}, open(f"{OUT}/window.json", "w"))
print("cell", cell, "window", box, {k: len(v) for k, v in shapes.items()})
