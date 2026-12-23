"""One shot of the film, run by Blender:  blender -b --python film.py -- SHOT [percent] [step] [samples]
Shots: board, open, chip, spread, answer. Frames go to build/seu/film/<SHOT>/. film_cut.py joins them.

Real: the board (KiCad), every shape and picture of the chip (finished SKY130 layout), the struck
flip-flop, which cells go wrong in which cycle, the answers. Illustration: package, wires, particle."""
import json
import math
import os
import random
import sys
import time

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.path.join(ROOT, "build", "seu", "film")
sys.path.insert(0, os.path.join(HERE, "..", "board"))
import make_models  # noqa: E402

LENGTH = {"board": 168, "open": 144, "chip": 336, "spread": 192, "answer": 216}
argv = sys.argv[sys.argv.index("--") + 1:]
SHOT, PERCENT, STEP, SAMPLES = argv[0], int((argv + ["100"])[1]), int((argv + ["100", "1"])[2]) if len(argv) > 2 else 1, int(argv[3]) if len(argv) > 3 else 8
RUN = json.load(open(f"{OUT}/run.json"))
GOOD, BAD = RUN["golden"][0].upper(), RUN["answers"]["h0"]["output"][0].upper()
LENS = 50
TAN = 36 * 9 / 16 / LENS                                                   # picture height / distance


def ease(t, a=0, b=1):
    t = max(0, min(1, (t - a) / (b - a)))
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    return Vector(a) * (1 - t) + Vector(b) * t


# ---------- building blocks ----------
def material(name, color, rough=.5, metal=0, glow=0, alpha=1, image=None, attribute=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    b = n["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value, b.inputs["Alpha"].default_value = rough, metal, alpha
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = glow
    if image:
        t = n.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(f"{OUT}/{image}")
        l.new(t.outputs[0], b.inputs["Base Color"]); l.new(t.outputs[0], b.inputs["Emission Color"])
    if attribute:
        a = n.new("ShaderNodeAttribute")
        a.attribute_name = attribute
        k = n.new("ShaderNodeMath"); k.operation = "MULTIPLY"; k.inputs[1].default_value = glow
        l.new(a.outputs["Fac"], k.inputs[0]); l.new(k.outputs[0], b.inputs["Emission Strength"]); l.new(a.outputs["Fac"], b.inputs["Alpha"])
    return m


def bsdf(m, name, value):
    m.node_tree.nodes["Principled BSDF"].inputs[name].default_value = value


def mesh(name, verts, faces, mat, uv=None):
    d = bpy.data.meshes.new(name)
    d.from_pydata(verts, [], faces)
    if uv:
        layer = d.uv_layers.new()
        for i, c in enumerate(uv):
            layer.data[i].uv = c
    d.materials.append(mat)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    return o


BOX = ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5))


def boxes(name, items, mat, bevel=0):
    v, f = [], []
    for x0, y0, z0, x1, y1, z1 in items:
        f += [tuple(len(v) + i for i in q) for q in BOX]
        v += [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    o = mesh(name, v, f, mat)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3
    return o


def plane(name, x0, y0, x1, y1, z, mat):
    return mesh(name, [(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [(0, 1, 2, 3)], mat, [(0, 0), (1, 0), (1, 1), (0, 1)])


def light(kind, at, target, energy, size=1, color=(1, 1, 1)):
    d = bpy.data.lights.new("light", kind)
    d.energy, d.color = energy, color
    d.specular_factor = .12 if kind == "AREA" else .5                      # no mirror image of the lamps on the displays
    if kind == "AREA":
        d.size = size
    if kind == "SUN":
        d.angle = .1
    o = bpy.data.objects.new("light", d)
    o.location = at
    o.rotation_euler = (Vector(target) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)
    return o


def setup(world, near, far):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "BLENDER_EEVEE"
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = 1280, 720, PERCENT
    s.render.fps = 24
    s.eevee.taa_render_samples = SAMPLES
    s.eevee.use_raytracing = True
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 95
    w = bpy.data.worlds.new("w"); s.world = w
    w.use_nodes = True
    n, l = w.node_tree.nodes, w.node_tree.links                            # a soft sky: brighter above, dark below
    c, sep, ramp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeSeparateXYZ"), n.new("ShaderNodeValToRGB")
    l.new(c.outputs["Generated"], sep.inputs[0]); l.new(sep.outputs["Z"], ramp.inputs[0]); l.new(ramp.outputs[0], n["Background"].inputs[0])
    ramp.color_ramp.elements[0].color, ramp.color_ramp.elements[1].color = (.004, .006, .010, 1), (*world, 1)
    cam = bpy.data.cameras.new("cam"); cam.lens = LENS; cam.clip_start, cam.clip_end = near, far
    o = bpy.data.objects.new("cam", cam)
    s.collection.objects.link(o); s.camera = o
    glow_filter(s)
    return s, o


def glow_filter(s):
    """Bright things get a soft halo, as in a real lens."""
    t = bpy.data.node_groups.new("glow", "CompositorNodeTree")
    s.compositing_node_group = t
    t.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    r, g, o = t.nodes.new("CompositorNodeRLayers"), t.nodes.new("CompositorNodeGlare"), t.nodes.new("NodeGroupOutput")
    g.inputs["Type"].default_value = "Bloom"
    g.inputs["Threshold"].default_value, g.inputs["Strength"].default_value, g.inputs["Size"].default_value = 1.2, .35, .5
    t.links.new(r.outputs["Image"], g.inputs["Image"]); t.links.new(g.outputs["Image"], o.inputs[0])


def aim(cam, at, target, up=None):
    cam.location = at
    d = Vector(target) - Vector(at)
    if up is None:
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    else:                                                                  # looking (almost) straight down: keep "up" fixed
        z = -d.normalized(); x = Vector(up).cross(z).normalized(); y = z.cross(x)
        cam.rotation_euler = __import__("mathutils").Matrix((x, y, z)).transposed().to_euler()


def save_blend(update, look_at):
    """Turn the scripted movement into ordinary keyframes and save the scene as a Blender file."""
    s = bpy.context.scene
    s.frame_start, s.frame_end = 0, LENGTH[SHOT] - 1
    sockets = [(m, i) for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"
               for i in n.inputs if i.name in ("Alpha", "Emission Strength", "Base Color", "Emission Color") and not i.is_linked]
    plain = lambda v: tuple(v) if hasattr(v, "__len__") else v
    tracks = [(o, k) for o in s.objects for k in ("location", "rotation_euler", "scale", "hide_render")]
    tracks += [(i, "default_value") for _, i in sockets] + [(l, "energy") for l in bpy.data.lights] + [(c, "clip_start") for c in bpy.data.cameras]
    values, last = [], None
    for f in range(LENGTH[SHOT]):
        update(f)
        e = s.camera.rotation_euler                                        # no sudden full turns between two frames
        if last:
            e.make_compatible(last)
        last = e.copy()
        s.camera.rotation_euler = e
        values.append([plain(getattr(o, k)) for o, k in tracks])
    for t, (o, k) in enumerate(tracks):
        v = [row[t] for row in values]
        if all(x == v[0] for x in v):
            continue
        for f, x in enumerate(v):
            if f and f + 1 < len(v) and v[f - 1] == x == v[f + 1]:         # nothing happens here: no keyframe needed
                continue
            setattr(o, k, x); o.keyframe_insert(k, frame=f)
            if k == "hide_render":
                o.hide_viewport = x; o.keyframe_insert("hide_viewport", frame=f)
    s.frame_set(look_at)
    for screen in bpy.data.screens:                                        # open with a coloured view through the camera
        for a in screen.areas:
            if a.type == "VIEW_3D":
                a.spaces[0].shading.type = "MATERIAL"; a.spaces[0].region_3d.view_perspective = "CAMERA"; a.spaces[0].clip_end = 5000
    bpy.ops.file.pack_all()
    path = f"{HERE}/{ {'open': 'board_and_package', 'chip': 'chip_layers'}.get(SHOT, SHOT) }.blend"
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print("SAVED", path, len(s.objects), "objects")


def render(update):
    s = bpy.context.scene
    if os.environ.get("SAVE"):
        return save_blend(update, int(os.environ["SAVE"]))
    folder = f"{OUT}/{SHOT}" if PERCENT == 100 and STEP == 1 else f"{OUT}/test_{SHOT}"
    os.makedirs(folder, exist_ok=True)
    for f in range(0, LENGTH[SHOT], STEP):
        path = f"{folder}/{f:04d}.jpg"
        if STEP == 1 and os.path.exists(path):                             # continue an interrupted run
            continue
        s.frame_set(f)
        update(f)
        s.render.filepath = path
        bpy.ops.render.render(write_still=True)
        time.sleep(float(os.environ.get("REST", ".5")))                   # let a fanless Mac cool a little
    print("SHOT", SHOT, "done")


# ---------- the board (1 unit = 1 cm, origin in the middle of the board) ----------
FONT = {"0": ".11.1..11..11..11..11..1.11.", "2": "111....1...1.11.1...1...1111", "5": "11111...1...111....1...1111.", "6": ".11.1...1...111.1..11..1.11.",
        "7": "1111...1...1...1...1...1...1", "8": ".11.1..11..1.11.1..11..1.11.", "9": ".11.1..11..1.111...1...1.11.", "A": ".11.1..11..111111..11..11..1",
        "B": "111.1..11..1111.1..11..1111.", "C": ".1111...1...1...1...1....111", "F": "11111...1...111.1...1...1..."}   # TIL311 datasheet, page 2
TOP = .16
at = lambda x, y, z=0: ((x - 65) / 10, (47 - y) / 10, TOP + z / 10)        # design.py millimetres -> scene


def dots(text, mat, z):
    v = []
    for i, ch in enumerate(text):
        x0, y0, _ = at(17 + 13.5 * i, 78)
        for k in range(28):
            if FONT.get(ch, "1" * 28)[k] == "1":
                r, c = divmod(k, 4)
                x = x0 + (-2.15 + c * 1.433 + (3 - r) * 1.15 * .0875) / 10; y = y0 + (5.84 - r * 1.15) / 10
                v.append((x - .027, y - .027, TOP + z / 10, x + .027, y + .027, TOP + z / 10 + .003))
    return boxes("dots", v, mat)


def board():
    s, cam = setup((.30, .34, .42), .01, 200)
    bpy.ops.import_scene.gltf(filepath=f"{ROOT}/build/seu/board/seu_board.glb")
    root = bpy.data.objects.new("board", None); s.collection.objects.link(root)
    for o in list(s.objects):
        if o.parent is None and o not in (cam, root):
            o.parent = root
    root.scale = (100, 100, 100); root.location = (-12.5, 9.7, 0)
    kill = [c for o in s.objects if o.name.split(".")[0] in ["U1"] + [f"DS{i}" for i in range(1, 9)] for c in o.children_recursive]
    for o in kill:
        bpy.data.objects.remove(o)
    look = {"mat_21": ((.95, .62, .25), .3, 1), "mat_22": ((.8, .8, .78), .3, 1), "mat_24": ((.010, .085, .042), .22, 0), "mat_25": ((.010, .085, .042), .22, 0),
            "mat_26": ((.25, .22, .10), .8, 0), "mat_0": ((.62, .62, .60), .25, 1), "mat_7": ((.012, .012, .014), .45, 0), "mat_12": ((.01, .01, .02), .4, 0),
            "mat_2": ((.8, .8, .77), .3, 1), "mat_8": ((.8, .8, .77), .3, 1), "mat_14": ((.8, .8, .77), .3, 1), "mat_20": ((.8, .8, .77), .3, 1), "mat_9": ((.3, .3, .3), .5, 0),
            "mat_3": ((.20, .10, .06), .5, 0), "mat_15": ((.01, .01, .01), .4, 0), "mat_17": ((.02, .02, .02), .4, 0), "mat_18": ((.02, .02, .02), .4, 0),
            "mat_19": ((.05, .05, .05), .45, 0), "mat_1": ((.95, .7, .3), .3, 1), "mat_16": ((.5, .8, .5), .3, 0)}
    for m in bpy.data.materials:
        if m.name in look:
            c, r, k = look[m.name]
            bsdf(m, "Base Color", (*c, 1)); bsdf(m, "Roughness", r); bsdf(m, "Metallic", k)
    for n in ("mat_24", "mat_25"):
        bsdf(bpy.data.materials[n], "Alpha", .86); bsdf(bpy.data.materials[n], "Coat Weight", .6); bsdf(bpy.data.materials[n], "Coat Roughness", .12)
    plane("table", -300, -300, 300, 300, -.9, material("table", (.012, .015, .02), .35))
    # displays: a red body, unlit dots, lit dots
    body, pins = [], []
    for i in range(8):
        for b in make_models.til311():
            q = (*at(17 + 13.5 * i - 3.81 + b[0], 78 - 7.62 - b[1], b[2]), *at(17 + 13.5 * i - 3.81 + b[3], 78 - 7.62 - b[4], b[5]))
            (body if b[5] == 3.6 else pins if b[5] == .4 else []).append(q)
    m = material("red", (.13, .004, .006), .16); bsdf(m, "Coat Weight", .8); bsdf(m, "Coat Roughness", .05)
    boxes("displays", body, m, .03); boxes("pins", pins, material("tin", (.75, .75, .73), .3, 1))
    dots("########", material("off", (.09, .012, .012), .5), 3.6)
    cpu = package()
    light("AREA", (-9, -4, 11), (0, 0, 0), 1500, 6, (1, .93, .84)); light("AREA", (10, 7, 9), (0, 0, 0), 1100, 7, (.75, .86, 1)); light("AREA", (0, 14, 5), (0, 0, 0), 900, 8)
    power = bpy.data.materials["mat_16"]
    return s, cam, cpu, power


def package():
    """U1 opened: ceramic, gold cavity floor, silicon with our core in the middle, 144 bond wires. Millimetres / 10."""
    cx, cy, _ = at(44.05, 38.05)
    put = lambda b: (cx + b[0] / 10, cy + b[1] / 10, TOP + b[2] / 10, cx + b[3] / 10, cy + b[4] / 10, TOP + b[5] / 10)
    groups = {}
    for b in make_models.cpu():
        groups.setdefault(b[6], []).append(put(b))
    ceramic, gold, lead, silicon = (material("ceramic", (.16, .13, .15), .6), material("gold", (1, .66, .24), .25, 1), material("lead", (.8, .8, .77), .3, 1), material("silicon", (.02, .022, .03), .5, 0))
    for (c, items), mat in zip(groups.items(), (ceramic, gold, silicon, lead)):
        boxes("package", items, mat)
    w, h = (v / 1e7 for v in RUN["die_nm"])
    z = TOP + .1502
    die = material("die", (1, 1, 1), .35, .3, .55, image="die_top.png")
    plane("core", cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, z, die)
    pads, wires = [], bpy.data.curves.new("wires", "CURVE")
    wires.dimensions = "3D"; wires.bevel_depth = .0013; wires.bevel_resolution = 2
    for i in range(36):
        p, q = (i - 17.5) * .0033, (i - 17.5) * .0125
        for turn in range(4):
            r = lambda x, y: [(x, y), (-y, x), (-x, -y), (y, -x)][turn]
            a, b = r(.0615, p), r(.31, q)
            pads.append((cx + a[0] - .0011, cy + a[1] - .0011, z - .0002, cx + a[0] + .0011, cy + a[1] + .0011, z + .0002))
            sp = wires.splines.new("POLY"); sp.points.add(14)
            for k in range(15):
                t = k / 14; zz = z * (1 - t) + (TOP + .161) * t + .035 * math.sin(math.pi * t ** .7)
                sp.points[k].co = (cx + a[0] * (1 - t) + b[0] * t, cy + a[1] * (1 - t) + b[1] * t, zz, 1)
    boxes("pads", pads, gold)
    wires.materials.append(gold)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("wires", wires))
    shelf = []
    for i in range(36):
        q = (i - 17.5) * .0125
        for s_ in (-1, 1):
            for lo, hi in ((.29, .368),):
                a, b = sorted((s_ * lo, s_ * hi))
                shelf += [(cx + a, cy + q - .004, TOP + .1601, cx + b, cy + q + .004, TOP + .161), (cx + q - .004, cy + a, TOP + .1601, cx + q + .004, cy + b, TOP + .161)]
    boxes("fingers", shelf, gold)
    lid = boxes("lid", [(-.45, -.45, 0, .45, .45, .025)], material("lidmetal", (.85, .80, .70), .28, 1), .006)
    lid.location = (cx, cy, TOP + .234)
    return {"at": Vector((cx, cy, z)), "lid": lid, "die": die}


def shot_board():
    s, cam, cpu, power = board()
    lit = material("lit", (1, .10, .04), .4, 0, 0)
    answer = dots(GOOD, lit, 3.62)
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 1.2

    def update(f):
        t = f / (LENGTH["board"] - 1)
        k = ease(t)
        a = math.radians(-125 + 48 * k)
        r = 19 - 5.5 * k
        target = mix((-.3, .3, 0), (.2, -1.7, .1), k)
        aim(cam, target + Vector((math.cos(a) * r, math.sin(a) * r, 6.2 + 3.2 * k)), target)
        cam.data.dof.focus_distance = (cam.location - target).length
        answer.hide_render = f < 84
        bsdf(lit, "Emission Strength", 6 * ease(f, 84, 90))
    render(update)


def shot_open():
    s, cam, cpu, power = board()
    dots(GOOD, material("lit", (1, .10, .04), .4, 0, 6), 3.62)
    c = cpu["at"]; lid0 = cpu["lid"].location.copy()
    end = .056 / TAN                                                       # the picture is 0.56 mm high at the end: same as the start of "chip"

    def update(f):
        t = f / (LENGTH["open"] - 1)
        up = ease(t, .16, .52)
        cpu["lid"].location = lid0 + Vector((-1.9 * ease(t, .30, .62), 1.2 * ease(t, .30, .62), 1.1 * up))
        cpu["lid"].rotation_euler = (.5 * up, .35 * up, 0)
        k = ease(t, 0, .97)
        d = math.exp(math.log(9.5) * (1 - k) + math.log(end) * k)
        tilt = math.radians(48 * (1 - ease(t, .25, .95)))
        turn = math.radians(-70 - 20 * ease(t))
        v = Vector((math.cos(turn) * math.sin(tilt), math.sin(turn) * math.sin(tilt), math.cos(tilt)))
        up_vec = mix((-math.cos(turn), -math.sin(turn), 0), (0, 1, 0), ease(t, .5, .95))
        aim(cam, c + v * d, c, up_vec)
        cam.data.clip_start = min(.05, d * .1)
    render(update)


def shot_answer():
    s, cam, cpu, power = board()
    wrong, right = material("wrong", (1, .10, .04), .4, 0, 6), material("right", (1, .10, .04), .4, 0, 0)
    a, b = dots(BAD, wrong, 3.62), dots(GOOD, right, 3.62)
    cam.data.dof.use_dof = True; cam.data.dof.aperture_fstop = 1.6
    change = 120

    def update(f):
        k = ease(f / (LENGTH["answer"] - 1))
        target = Vector((-.05, -3.0, .5))
        ang = math.radians(-112 + 44 * k)
        aim(cam, target + Vector((math.cos(ang) * 13.4, math.sin(ang) * 13.4, 10.5)), target)
        cam.data.dof.focus_distance = (cam.location - target).length
        a.hide_render, b.hide_render = not 8 <= f < change, f < change + 8
        bsdf(wrong, "Emission Strength", 6 * ease(f, 8, 14) * (1 - ease(f, change - 14, change - 8))); bsdf(right, "Emission Strength", 6 * ease(f, change + 8, change + 14))
    render(update)


# ---------- the chip (1 unit = 1 micrometre) ----------
W, H = (v / 1000 for v in RUN["die_nm"])
STACK = {"diff": (0, .2062, (.10, .30, .34)), "poly": (.3262, .18, (.55, .10, .13)), "licon": (.5062, .43, (.45, .45, .48)), "li1": (.9361, .10, (.30, .38, .62)), "mcon": (1.0361, .34, (.5, .5, .52)),
         "met1": (1.3761, .36, (.55, .62, .74)), "via": (1.7361, .27, (.5, .5, .52)), "met2": (2.0061, .36, (.80, .55, .30)), "via2": (2.3661, .42, (.5, .5, .52)), "met3": (2.7861, .845, (.86, .60, .30)),
         "via3": (3.6311, .39, (.5, .5, .52)), "met4": (4.0211, .845, (.92, .68, .34)), "via4": (4.8661, .505, (.5, .5, .52)), "met5": (5.3711, 1.26, (1, .78, .42))}   # heights: SKY130 PDK, sky130A.tech


def extrude(name, polys, z0, z1, mat):
    v, f = [], []
    for p in polys:
        n, b = len(p) // 2, len(v)
        pts = [(p[2 * i], p[2 * i + 1]) for i in range(n)]
        if sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n)) < 0:
            pts.reverse()
        v += [(x, y, z0) for x, y in pts] + [(x, y, z1) for x, y in pts]
        f.append(tuple(b + n + i for i in range(n)))
        f += [(b + i, b + (i + 1) % n, b + n + (i + 1) % n, b + n + i) for i in range(n)]
    return mesh(name, v, f, mat)


def shot_chip():
    s, cam = setup((.55, .62, .75), .5, 5000)
    s.render.film_transparent = False
    win = json.load(open(f"{OUT}/window.json"))
    x0, y0, x1, y1 = win["cell"]
    c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, .6))
    die = material("die", (1, 1, 1), .45, .2, .5, image="die_top.png")
    plane("die", 0, 0, W, H, -.06, die)
    plane("silicon", -400, -400, W + 400, H + 400, -.4, material("si", (.012, .014, .02), .3, .3))
    inside = lambda p: x0 - .1 <= sum(p[0::2]) / (len(p) // 2) <= x1 + .1 and y0 + .3 <= sum(p[1::2]) / (len(p) // 2) <= y1 - .3 and max(p[0::2]) - min(p[0::2]) < 11
    mats, objs = {}, {}
    for n, (z, t, color) in STACK.items():
        metal = n not in ("diff", "poly")
        mats[n] = material(n, color, .32, .75 if metal else .1)
        cell = [p for p in win["shapes"][n] if inside(p)] if n in ("diff", "poly", "li1") else []
        objs[n] = extrude(n, [p for p in win["shapes"][n] if p not in cell], z, z + t, mats[n])
        if cell:
            mats[n + "*"] = material(n + "*", color, .32, .3)
            objs[n + "*"] = extrude(n + "*", cell, z, z + t, mats[n + "*"])
    sun = light("SUN", (c.x - 60, c.y - 50, 90), c, 2.4, color=(1, .94, .86)); light("SUN", (c.x + 80, c.y + 40, 60), c, 1.3, color=(.7, .82, 1))
    # the particle: a bright line that ends in the silicon, and the charge it leaves behind
    hit = 214
    a, b = c + Vector((-26, 20, 40)), Vector((c.x, c.y, -.3))
    ray_m = material("ray", (.55, .8, 1), .5, 0, 40)
    ray = boxes("ray", [(-.05, -.05, 0, .05, .05, 1)], ray_m)
    ray.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    rnd = random.Random(1)
    charge_m = material("charge", (.45, .75, 1), .5, 0, 18)
    charge = []
    for i in range(110):
        p = b + (a - b).normalized() * rnd.random() * 3.2; r = .035 + .03 * rnd.random()
        o = boxes("q", [(-r, -r, -r, r, r, r)], charge_m); charge.append((o, p, Vector([rnd.gauss(0, 1) for _ in range(3)])))
    flash = bpy.data.lights.new("flash", "POINT"); flash.color = (.6, .8, 1); flash.shadow_soft_size = .3
    fo = bpy.data.objects.new("flash", flash); fo.location = c + Vector((0, 0, 2.5)); s.collection.objects.link(fo)
    start = .56 / TAN * 1000

    def update(f):
        t = ease(f, 0, 150)
        d = math.exp(math.log(start) * (1 - t) + math.log(34) * t)
        d *= 1 - .30 * ease(f, 150, 335)
        tilt = math.radians(52 * ease(f, 70, 180)); turn = math.radians(-90 + 38 * ease(f, 90, 335))
        v = Vector((math.cos(turn) * math.sin(tilt), math.sin(turn) * math.sin(tilt), math.cos(tilt)))
        # slide the view to the flip-flop as the picture shrinks, so that it stays on screen
        u = (d / start) if f < 150 else 0
        target = mix((c.x, c.y, .6), (W / 2, H / 2, 0), u)
        aim(cam, target + v * d, target, (-math.cos(turn), -math.sin(turn), 0) if tilt > .001 else (0, 1, 0))
        cam.data.clip_start = d * .05
        bsdf(die, "Emission Strength", .36 - .30 * ease(f, 60, 140))
        near = ease(-d, -190, -120)                                        # the 3D shapes appear once they fill the picture
        for n in mats:
            bsdf(mats[n], "Alpha", near)
        for o in objs.values():
            o.hide_render = near <= 0
        for n, o in objs.items():                                          # peel the metal away, top layer first
            k = {"met5": 0, "via4": 0, "met4": 1, "via3": 1, "met3": 2, "via2": 2, "met2": 3, "via": 3, "met1": 4, "mcon": 4}.get(n)
            if k is not None:
                e = ease(f, 126 + 9 * k, 156 + 9 * k)
                o.location.z = 11 * e * e
                bsdf(mats[n], "Alpha", near * (1 - e)); o.hide_render = e >= 1 or near <= 0
        q = (f - hit) / 7
        ray.hide_render = not -1 <= q <= .6
        length = (b - a).length
        head, tail = max(0, min(1, q + 1)), max(0, min(1, q + .4))
        ray.location = a + (b - a) * tail; ray.scale = (1, 1, max(.001, (head - tail) * length))
        g = f - hit
        flash.energy = 9000 * math.exp(-g / 5) if g >= 0 else 0
        for o, p, dirn in charge:
            o.hide_render = not 0 <= g < 70
            o.location = p + dirn * (.05 + .55 * (1 - math.exp(-max(0, g) / 22))); k = max(.01, 1 - g / 70) if g >= 0 else .01; o.scale = (k, k, k)
        red = ease(f, hit + 4, hit + 26)
        for n in ("diff*", "poly*", "li1*"):
            base = STACK[n[:-1]][2]
            col = mix(base, (1, .05, .03), red)
            bsdf(mats[n], "Base Color", (*col, 1)); bsdf(mats[n], "Emission Color", (1, .04, .02, 1))
            bsdf(mats[n], "Emission Strength", red * (1.3 + .5 * math.sin(g / 5)))
    render(update)


def shot_spread():
    s, cam = setup((.5, .56, .7), 1, 5000)
    die = material("die", (1, 1, 1), .5, .2, .16, image="die_top.png")
    plane("die", 0, 0, W, H, 0, die)
    plane("silicon", -900, -900, W + 900, H + 900, -1, material("si", (.010, .012, .018), .3, .3))
    sx, sy = (v / 1000 for v in RUN["site_nm"])
    cells = boxes("cells", [(x * sx, y * sy, .2, (x + n) * sx, (y + 1) * sy, 4) for x, y, n, _ in RUN["cells"]], material("wrong", (1, .03, .015), .5, 0, 2.2, attribute="heat"))
    heat = cells.data.attributes.new("heat", "FLOAT", "FACE")
    level = [0.0] * len(RUN["cells"])
    hx, hy, hn, _ = RUN["cells"][RUN["hit_cell"]]
    ring = bpy.data.curves.new("ring", "CURVE"); ring.dimensions = "3D"; ring.bevel_depth = .5
    sp = ring.splines.new("POLY"); sp.points.add(47); sp.use_cyclic_u = True
    for i in range(48):
        sp.points[i].co = ((hx + hn / 2) * sx + 13 * math.cos(i * math.tau / 48), (hy + .5) * sy + 13 * math.sin(i * math.tau / 48), 5, 1)
    ring.materials.append(material("ringm", (.5, .8, 1), .5, 0, 3)); s.collection.objects.link(bpy.data.objects.new("ring", ring))
    light("SUN", (-200, -300, 500), (W / 2, H / 2, 0), 1.6, color=(1, .94, .86))

    def update(f):
        now = set(RUN["snaps"][snapshot(f)]["wrong"])
        for i in range(len(level)):
            level[i] = 1.0 if i in now else level[i] * .72 if level[i] > .02 else 0.0
        heat.data.foreach_set("value", [v for v in level for _ in range(6)]); cells.data.update()
        t = ease(f / (LENGTH["spread"] - 1))
        c = Vector((W / 2, H / 2 + 6, 0)); tilt, turn = math.radians(20 + 24 * t), math.radians(-104 + 30 * t)
        v = Vector((math.cos(turn) * math.sin(tilt), math.sin(turn) * math.sin(tilt), math.cos(tilt)))
        aim(cam, c + v * (1190 - 90 * t), c, (-math.cos(turn), -math.sin(turn), 0))
    render(update)


def snapshot(f):
    """Which moment of the run is shown in frame f of "spread"."""
    return min(len(RUN["snaps"]) - 1, max(0, round((f - 12) * (len(RUN["snaps"]) - 1) / (LENGTH["spread"] - 24))))


if __name__ == "__main__":
    globals()["shot_" + SHOT]()
