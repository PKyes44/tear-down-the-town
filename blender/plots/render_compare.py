"""부지 폐허/재건 같은 구도 비교 렌더 (CLAUDE.md 12장). 실제 brick_lib 메쉬 + look.py 매트 칠 재질.

  blender -b --python blender/plots/render_compare.py -- <plot_n> <before|after_A> <out.png> [samples] [cam]
cam: front (정면 왼쪽 3/4, 기본) | side (오른쪽 3/4) | top
같은 plot_n·cam 이면 before/after 카메라가 같다 (부지 격자 기준 고정).
Cycles CPU (이 환경은 GPU 가 없어 EEVEE 가 안 됨). 초가을 오후 햇빛 + 하늘색 앰비언트.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
sys.path.insert(0, str(ROOT / "blender"))
from brick_batch import BrickBatch  # noqa: E402
from grid import GRID_LAYER_M as GZ, GRID_X_M as GX, Block  # noqa: E402
from look import brick_material  # noqa: E402
from palette import BRICK_COLORS  # noqa: E402
from aging import moss_amount  # noqa: E402
import view_plot  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
N, MODE, OUT = int(a[0]), a[1], a[2]
SAMPLES = int(a[3]) if len(a) > 3 else 32
CAM = a[4] if len(a) > 4 else "front"
d = ROOT / "export" / "plots" / f"plot_{N}"
plot = json.loads((d / "plot.json").read_text(encoding="utf-8"))
FW, FD = plot["footprint"]
ruin = MODE == "before"
rnd = random.Random(5)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
coll = bpy.context.scene.collection


def srgb(name):
    h = BRICK_COLORS[name].lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


if ruin:
    blocks = [Block.from_dict(x) for x in json.loads((d / "old.json").read_text(encoding="utf-8"))["blocks"]]
else:
    blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s["rot"])
              for s in json.loads((d / f"new_{MODE.split('_')[1]}.json").read_text(encoding="utf-8"))["steps"]]
top = max(b.layer for b in blocks)
bb = BrickBatch()
for b in blocks:
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    cx, cy, cz = (min(xs) + max(xs) + 1) / 2 * GX, (min(ys) + max(ys) + 1) / 2 * GX, (b.layer + 0.5) * GZ
    if ruin:
        moss = round(moss_amount(b, top) * 4) / 4
        rgb = view_plot.aged_rgba(b.color, b.condition, moss, 0.0)[:3]
    else:
        rgb = tuple(c ** 2.2 for c in srgb(b.color))
    m = Euler((0, 0, math.radians(b.rot))).to_matrix().to_4x4()
    m.translation = Vector((cx, cy, cz - 0.001))
    bb.add_kind(b.type, np.array(m, dtype=np.float32), tuple(rgb), rnd.random())
bb.build("bricks", brick_material("brick_mat", ruin=1.0 if ruin else 0.0), coll)

# 땅: 부지보다 넓은 풀밭 (폐허는 마른 풀빛)
bpy.ops.mesh.primitive_plane_add(size=1, location=(FW * GX / 2, FD * GX / 2, 0))
g = bpy.context.active_object
g.scale = (FW * GX * 4, FD * GX * 4, 1)
gm = bpy.data.materials.new("ground"); gm.use_nodes = True
bs = gm.node_tree.nodes["Principled BSDF"]
bs.inputs["Base Color"].default_value = (0.20, 0.19, 0.10, 1) if ruin else (0.13, 0.22, 0.07, 1)
bs.inputs["Roughness"].default_value = 0.95
g.data.materials.append(gm)

# 빛
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.0 if ruin else 3.6
sun.data.color = (0.95, 0.9, 0.82) if ruin else (1.0, 0.86, 0.68)
sun.data.angle = 0.1
sun.rotation_euler = (math.radians(52), 0, math.radians(-35))
coll.objects.link(sun)
sc = bpy.context.scene
w = sc.world or bpy.data.worlds.new("w"); sc.world = w
w.use_nodes = True
bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.55, 0.64, 0.75, 1) if ruin else (0.50, 0.68, 0.98, 1)
bg.inputs["Strength"].default_value = 0.6

# 카메라: 부지 격자 기준 고정
H = 9.0
center = Vector((FW * GX / 2, FD * GX / 2, H * 0.42))
dirs = {"front": Vector((-0.62, -1.0, 0.42)), "side": Vector((0.8, -0.75, 0.42)), "top": Vector((-0.3, -0.5, 1.2))}
radius = Vector((FW * GX, FD * GX, H)).length / 2
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 40
coll.objects.link(cam)
dist = radius / math.tan(math.radians(48.5 / 2)) * 1.02
cam.location = center + dirs[CAM].normalized() * dist
cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
sc.camera = cam
sc.render.resolution_x = sc.render.resolution_y = 768
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
sc.render.filepath = OUT
print("objects:", [o.name for o in bpy.data.objects], "blocks", len(blocks))
bpy.ops.render.render(write_still=True)
print("[render_compare]", OUT)
