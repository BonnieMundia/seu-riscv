"""Join the shots, add captions, write studies/seu/film/bitflip.mp4 (Blender's own video editor)."""
import json
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "build", "seu", "film"))
RUN = json.load(open(f"{OUT}/run.json"))
SHOTS = [("board", 168), ("open", 144), ("chip", 336), ("spread", 192), ("answer", 216)]
FADE, CARD = 12, 120
GOOD, BAD = RUN["golden"][0].upper(), RUN["answers"]["h0"]["output"][0].upper()
assert RUN["answers"]["h2"]["output"][0].upper() == GOOD and RUN["snaps"][0]["cycle"] == 10000
CELLS, (DW, DH) = len(RUN["cells"]), (v / 1e6 for v in RUN["die_nm"])

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.resolution_x, s.render.resolution_y, s.render.fps = 1280, 720, 24
s.view_settings.view_transform = "Standard"
strips = s.sequence_editor_create().strips
start, where = 1, {}
for i, (name, n) in enumerate(SHOTS):
    files = [f"{f:04d}.jpg" for f in range(n)]
    missing = [f for f in files if not os.path.exists(f"{OUT}/{name}/{f}")]
    if missing:
        sys.exit(f"shot {name}: {len(missing)} frames missing")
    a = strips.new_image(name, f"{OUT}/{name}/{files[0]}", channel=i + 1, frame_start=start, fit_method="FIT")
    for f in files[1:]:
        a.elements.append(f)
    a.frame_final_duration = n
    a.blend_type = "ALPHA_OVER"
    if i:                                                                  # each shot fades in over the one before
        a.blend_alpha = 0; a.keyframe_insert("blend_alpha", frame=start)
        a.blend_alpha = 1; a.keyframe_insert("blend_alpha", frame=start + FADE)
    where[name] = start
    start += n - FADE
end = start + FADE


def text(t, a, b, y=.085, size=46, x=.5, fade=8, color=(1, 1, 1, 1), channel=10, plate=True):
    e = strips.new_effect("text", "TEXT", channel=channel, frame_start=a, length=b - a)
    e.text, e.font_size, e.location, e.color = t, size * 2 / 3, (x, y), color
    e.anchor_x = e.anchor_y = e.alignment_x = "CENTER"
    e.use_box, e.box_color, e.box_margin = plate, (.01, .015, .025, .72), .012
    e.blend_type = "ALPHA_OVER"
    for f, v in ((a, 0), (a + fade, 1), (b - fade, 1), (b, 0)) if fade else ():
        e.blend_alpha = v; e.keyframe_insert("blend_alpha", frame=f)
    return e


w = where
text("What one flipped bit does", w["board"] + 6, w["board"] + 76, y=.86, size=84, plate=False)
text("PicoRV32 processor, SKY130 chip layout, simulated gate by gate", w["board"] + 14, w["board"] + 76, y=.77, size=36, plate=False, channel=11)
text(f"The processor sorts a list. The correct result code is {GOOD}.", w["board"] + 88, w["open"] + 10)
text(f"Inside the package: the core, {DW:.2f} x {DH:.2f} mm", w["open"] + 56, w["chip"] + 8)
text("Every wire you see is from the finished layout", w["chip"] + 20, w["chip"] + 122)
text("One of its flip-flops: it stores bit 3 of register x8", w["chip"] + 134, w["chip"] + 208)
text(f"Clock cycle 10,000: a particle flips it from {RUN['before']} to {1 - RUN['before']}", w["chip"] + 218, w["spread"] + 6)
snaps, n = RUN["snaps"], 192                                               # same timing as snapshot() in film.py
k_of = lambda f: min(len(snaps) - 1, max(0, round((f - 12) * (len(snaps) - 1) / (n - 24))))
f = 12
while f < n - 8:
    g = f
    while g < n - 8 and k_of(g) == k_of(f):
        g += 1
    q = snaps[k_of(f)]
    text(f"Cycle {q['cycle']:,}:  {len(q['wrong']):,} of {CELLS:,} cells have a wrong output", w["spread"] + f, w["spread"] + g, fade=0, channel=10 + k_of(f) % 2)
    f = g
text(f"One flipped bit, wrong result: {BAD}. Nothing warned about it.", w["answer"] + 14, w["answer"] + 112)
text(f"Chip H2 corrects register bits. Same hit, right result: {GOOD}", w["answer"] + 126, w["answer"] + 214)
card = strips.new_effect("card", "COLOR", channel=9, frame_start=end - FADE, length=CARD)
card.color = (.008, .012, .02); card.blend_type = "ALPHA_OVER"
card.blend_alpha = 0; card.keyframe_insert("blend_alpha", frame=end - FADE); card.blend_alpha = 1; card.keyframe_insert("blend_alpha", frame=end)
c0 = end + 2
text("From the simulation: chip layout, spread of the error, both results", c0, end - FADE + CARD, y=.62, size=44, plate=False, channel=12)
text("Illustration: board, package, bond wires, particle. The chip was never manufactured.", c0, end - FADE + CARD, y=.52, size=36, plate=False, channel=13)
text("github.com/BonnieMundia/seu-riscv", c0, end - FADE + CARD, y=.38, size=36, plate=False, channel=14, color=(.55, .8, 1, 1))
s.frame_start, s.frame_end = 1, end - FADE + CARD - 1
if "--still" in sys.argv:
    s.render.image_settings.file_format = "JPEG"
    s.render.resolution_percentage = 35
    os.makedirs(f"{OUT}/test_cut", exist_ok=True)
    for f in range(20, s.frame_end, 61):
        s.frame_set(f); s.render.filepath = f"{OUT}/test_cut/{f:04d}.jpg"; bpy.ops.render.render(write_still=True)
else:
    im = s.render.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "VIDEO"
    im.file_format = "FFMPEG"
    v = s.render.ffmpeg
    v.format, v.codec, v.constant_rate_factor, v.gopsize, v.audio_codec = "MPEG4", "H264", "MEDIUM", 24, "NONE"
    s.render.filepath = f"{HERE}/bitflip.mp4"
    bpy.ops.render.render(animation=True)
print("CUT done:", s.frame_end, "frames,", round(s.frame_end / 24, 1), "s")
