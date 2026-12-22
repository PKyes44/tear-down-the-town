"""부지 폐허/재건 같은 카메라 비교 렌더 (CLAUDE.md 12장). 실제 brick_lib 메쉬 + look.py 매트 칠 재질.

  blender -b --python blender/plots/render_compare.py -- <plot_n> <old|new_A> <out.png> [cam] [samples]
cam: front3q (기본, 정면 3/4) | front (정면) | side (오른쪽 측면) | top (부감)
로컬 좌표 그대로 그린다 (정면 = -y). Cycles CPU, 768x576.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
sys.path.insert(0, str(ROOT / "blender"))
from brick_batch import BrickBatch  # noqa: E402
from grid import GRID_LAYER_M as GZ, GRID_X_M as GX, Block  # noqa: E402
from look import brick_material  # noqa: E402
from palette import BRICK_COLORS  # noqa: E402
import view_plot  # noqa: E402
from aging import moss_amount  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
PLOT, KIND, OUT = int(argv[0]), argv[1], argv[2]
CAM = argv[3] if len(argv) > 3 else "front3q"
SAMPLES = int(argv[4]) if len(argv) > 4 else 24
RUIN = KIND == "old"
import os  # noqa: E402
# 색 시안용 (데이터는 그대로): TDT_RECOLOR="cream=white,bottle=green"  /  TDT_BRIGHT=1 = 맑은 오후 조명
RECOLOR = dict(kv.split("=") for kv in os.environ.get("TDT_RECOLOR", "").split(",") if "=" in kv)
BRIGHT = os.environ.get("TDT_BRIGHT") == "1"
MAXL = int(os.environ.get("TDT_MAXL", "999"))  # 층별 단면: 이 단까지만 그린다
SAT = float(os.environ.get("TDT_SAT", "1"))  # 팔레트 채도 올리기 시안 (1 = 그대로)
rnd = random.Random(7)
d = ROOT / "export" / "plots" / f"plot_{PLOT}"
plot = json.loads((d / "plot.json").read_text(encoding="utf-8"))
FW, FD = plot["footprint"]


def srgb(name):
    h = BRICK_COLORS[name].lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


def lin(c):
    return tuple(max(0.0, a) ** 2.2 for a in c)


def desat(c, k):
    g = sum(c) / 3
    return [a * (1 - k) + g * k for a in c]


def M4(loc, rot):
    m = Euler(rot).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
coll = bpy.context.scene.collection

if RUIN:
    blocks = [Block.from_dict(b) for b in json.loads((d / "old.json").read_text(encoding="utf-8"))["blocks"]]
else:
    blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s["rot"])
              for s in json.loads((d / f"{KIND}.json").read_text(encoding="utf-8"))["steps"]]
top = max(b.layer for b in blocks)
blocks = [b for b in blocks if b.layer <= MAXL]
bb = BrickBatch()
for b in blocks:
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    cx, cy = (min(xs) + max(xs) + 1) / 2 * GX, (min(ys) + max(ys) + 1) / 2 * GX
    cz = (b.layer + 0.5) * GZ
    if RUIN:
        moss = round(moss_amount(b, top) * 4) / 4
        lc = view_plot.aged_rgba(b.color, b.condition, moss, 0.0)
        col = lin(desat([a ** (1 / 2.2) for a in lc[:3]], 0.3))
    else:
        col = lin(desat(srgb(RECOLOR.get(b.color, b.color)), 1 - SAT))
    bb.add_kind(b.type, M4((cx, cy, cz - 0.001), (0, 0, math.radians(b.rot))), col, rnd.random())
bb.build("bricks", brick_material("brick", ruin=1.0 if RUIN else 0.0), coll)

# 바닥: 부지 패드 + 주변 풀밭
def plane(name, x0, y0, x1, y1, z, rgb):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = lin(rgb) + (1,)
    bs.inputs["Roughness"].default_value = 0.95
    me.materials.append(m)
    coll.objects.link(bpy.data.objects.new(name, me))


W, D = FW * GX, FD * GX
plane("grass", -15, -15, W + 15, D + 15, -0.004, (0.50, 0.50, 0.34) if RUIN else (0.44, 0.56, 0.30))
plane("pad", 0, 0, W, D, -0.002, (0.52, 0.47, 0.38) if RUIN else (0.58, 0.52, 0.40))

sc = bpy.context.scene
w = bpy.data.worlds.new("w"); w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = lin((0.62, 0.68, 0.74) if RUIN else (0.62, 0.76, 0.90)) + (1,)
bg.inputs["Strength"].default_value = 1.45 if BRIGHT and not RUIN else 1.2
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 2.6 if RUIN else (4.6 if BRIGHT else 3.4)
sun.data.color = (1.0, 0.86, 0.70)
sun.data.angle = math.radians(6)
sun.rotation_euler = (math.radians(52), 0, math.radians(-35))
coll.objects.link(sun)

ctr = Vector((W / 2, D / 2, 0))
TGT = {"front3q": (ctr + Vector((0, 0.3, 3.4)), Vector((-11.5, -17.5, 5.5)), 30),
       "front": (ctr + Vector((0, 0, 4.2)), Vector((0, -22, 0.6)), 30),
       "side": (ctr + Vector((0, 0, 2.6)), Vector((17, 0, 3.0)), 32),
       "top": (ctr + Vector((0, 0, 0)), Vector((-9, -12, 17)), 28)}
tgt, off, lens = TGT[CAM]
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = lens
cam.location = tgt + off
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
coll.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 768, 576
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Medium High Contrast" if BRIGHT and not RUIN else "AgX - Base Contrast"
sc.render.filepath = OUT
print("objects:", [o.name for o in bpy.data.objects], "blocks:", len(blocks))
bpy.ops.render.render(write_still=True)
print("rendered", OUT)
