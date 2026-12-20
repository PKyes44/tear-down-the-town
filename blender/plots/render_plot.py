"""부지 블록 데이터 -> 768px 프리뷰 (새 매트 칠 재질 look.py + 실제 brick_lib 메쉬). 폐허/재건 같은 카메라.

  blender -b --python blender/plots/render_plot.py -- <plot_dir> <old|new_A> <out.png> [view] [samples]
view: front (정면 3/4, 전/후 비교 기본) | back (뒤 3/4) | top (위) | cut<L> (L단 위를 잘라낸 단면)
Cycles CPU (이 환경에 GPU 없음). 부지 로컬 격자 그대로 그린다 (정면 = -y).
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
from aging import moss_amount  # noqa: E402
import view_plot  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
PDIR, WHICH, OUT = Path(argv[0]), argv[1], argv[2]
VIEW = argv[3] if len(argv) > 3 else "front"
SAMPLES = int(argv[4]) if len(argv) > 4 else 32
RUIN = WHICH == "old"
RUIN_DESAT = 0.38


def M4(loc, rz):
    m = Euler((0, 0, rz)).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


plot = json.loads((PDIR / "plot.json").read_text(encoding="utf-8"))
FW, FD = plot["footprint"]
data = json.loads((PDIR / f"{WHICH}.json").read_text(encoding="utf-8"))
if "blocks" in data:
    blocks = [Block.from_dict(d) for d in data["blocks"]]
else:
    blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s.get("rot", 0)) for s in data["steps"]]
cut = int(VIEW[3:]) if VIEW.startswith("cut") else None
if cut is not None:
    blocks = [b for b in blocks if b.layer <= cut]

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
coll = bpy.context.scene.collection
rnd = random.Random(1)
top = max(b.layer for b in blocks)
bb = BrickBatch()
for b in blocks:
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    if RUIN:
        moss = round(moss_amount(b, top) * 4) / 4
        lc = view_plot.aged_rgba(b.color, b.condition, moss, RUIN_DESAT)[:3]
    else:
        lc = view_plot.aged_rgba(b.color, "ok", 0.0, 0.0)[:3]
    loc = ((min(xs) + max(xs) + 1) / 2 * GX, (min(ys) + max(ys) + 1) / 2 * GX, (b.layer + 0.5) * GZ)
    bb.add_kind(b.type, M4(loc, math.radians(b.rot)), lc, rnd.random())
bb.build("bricks", brick_material("brick", ruin=1.0 if RUIN else 0.0), coll)


def lin(c):
    return tuple(max(0, a) ** 2.2 for a in c)


# 바닥: 부지 바깥 풀밭 + 부지 안 흙/풀
def plane(name, x0, y0, x1, y1, z, rgb):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = lin(rgb) + (1,)
    p.inputs["Roughness"].default_value = 0.95
    me.materials.append(m)
    coll.objects.link(bpy.data.objects.new(name, me))


W, D = FW * GX, FD * GX
if RUIN:
    plane("ground", -20, -20, W + 20, D + 20, -0.002, (0.47, 0.46, 0.33))
    plane("pad", 0, 0, W, D, -0.001, (0.44, 0.40, 0.31))
else:
    plane("ground", -20, -20, W + 20, D + 20, -0.002, (0.40, 0.53, 0.27))
    plane("pad", 0, 0, W, D, -0.001, (0.45, 0.55, 0.29))

sc = bpy.context.scene
w = bpy.data.worlds.new("w"); w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = lin((0.66, 0.78, 0.90) if not RUIN else (0.64, 0.68, 0.72)) + (1,)
bg.inputs["Strength"].default_value = 1.2
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.4 if not RUIN else 2.4
sun.data.color = (1.0, 0.86, 0.68)
sun.data.angle = math.radians(6)
sun.rotation_euler = (math.radians(52), 0, math.radians(-35))
coll.objects.link(sun)

cx, cy = W / 2, D / 2
tgt = Vector((cx, cy + 0.3, 3.0))
cams = {
    "front": (Vector((cx + 13.0, cy - 17.0, 7.5)), 34),
    "back": (Vector((cx - 14.0, cy + 15.5, 8.0)), 34),
    "top": (Vector((cx + 0.01, cy - 0.01, 22.0)), 40),
}
pos, lens = cams.get("top" if cut is not None else VIEW, cams["front"])
if cut is not None:
    pos = Vector((cx + 6.0, cy - 9.0, 13.0))
    lens = 30
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = lens
cam.location = pos
cam.rotation_euler = ((Vector((cx, cy, 0.3)) if VIEW == "top" else tgt) - pos).to_track_quat("-Z", "Y").to_euler()
coll.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 768, 576
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast"
sc.render.filepath = OUT
print("[render_plot] objects:", [o.name for o in bpy.data.objects])
bpy.ops.render.render(write_still=True)
print("rendered", OUT, len(blocks), "blocks")
