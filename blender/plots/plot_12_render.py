"""부지 12 전/후 비교 렌더 (같은 카메라). Cycles CPU, look.py 매트 칠 재질 + brick_batch 실제 블록 메쉬.

  blender -b --python blender/plots/plot_12_render.py -- <old.json|new_A.json> <out.png> <cam> [samples]
cam: q34 (정면 3/4, 남동쪽) | front (정면) | rear (뒤 3/4, 북서쪽) | aerial (부감)
old.json 은 폐허 룩(채도↓, 때·이끼), new_A.json 은 재건 룩.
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
from grid import GRID_LAYER_M as GZ, GRID_X_M as GX, SHAPES, Block  # noqa: E402
from look import brick_material  # noqa: E402
from aging import moss_amount  # noqa: E402
import view_plot  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
SRC, OUT, CAM = argv[0], argv[1], argv[2]
SAMPLES = int(argv[3]) if len(argv) > 3 else 24
FW, FD = 110, 150
rnd = random.Random(5)

data = json.loads(Path(SRC).read_text(encoding="utf-8"))
ruin = "blocks" in data
if ruin:
    blocks = [Block.from_dict(d) for d in data["blocks"]]
else:
    blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s["rot"]) for s in data["steps"]]

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
coll = bpy.context.scene.collection


def M4(loc, rot):
    m = Euler(rot).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


bb = BrickBatch()
top = max(b.layer for b in blocks)
for b in blocks:
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    if ruin:
        moss = round(moss_amount(b, top) * 4) / 4
        lc = view_plot.aged_rgba(b.color, b.condition, moss, 0.35)[:3]
    else:
        lc = view_plot.aged_rgba(b.color, "ok", 0.0, 0.0)[:3]
    cx = (min(xs) + max(xs) + 1) / 2 * GX
    cy = (min(ys) + max(ys) + 1) / 2 * GX
    cz = (b.layer + 0.5) * GZ
    bb.add_kind(b.type, M4((cx, cy, cz - 0.001), (0, 0, math.radians(b.rot))), tuple(lc), rnd.random())
bb.build("bricks", brick_material("brick", ruin=1.0 if ruin else 0.0), coll)

# 땅: 부지 패드 + 주변 풀밭
g = bpy.data.meshes.new("ground")
S = 80
g.from_pydata([(-S, -S, 0), (S, -S, 0), (S, S, 0), (-S, S, 0)], [], [(0, 1, 2, 3)])
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gb = gm.node_tree.nodes["Principled BSDF"]
gcol = (0.47, 0.46, 0.33) if ruin else (0.44, 0.56, 0.28)
gb.inputs["Base Color"].default_value = tuple(c ** 2.2 for c in gcol) + (1,)
gb.inputs["Roughness"].default_value = 0.95
g.materials.append(gm)
coll.objects.link(bpy.data.objects.new("ground", g))

sc = bpy.context.scene
w = bpy.data.worlds.new("w"); w.use_nodes = True
bg = w.node_tree.nodes["Background"]
sky = (0.60, 0.66, 0.72) if ruin else (0.60, 0.74, 0.88)
bg.inputs["Color"].default_value = tuple(c ** 2.2 for c in sky) + (1,)
bg.inputs["Strength"].default_value = 1.3
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 2.6 if ruin else 3.4
sun.data.color = (1.0, 0.86, 0.70)
sun.data.angle = math.radians(6)
sun.rotation_euler = (math.radians(52), 0, math.radians(35))
coll.objects.link(sun)

cx, cy = FW / 2 * GX, FD / 2 * GX
CAMS = {
    "q34": ((cx + 27.0, -17.0, 12.0), (cx, cy - 3.0, 6.5), 28),
    "front": ((cx, -30.0, 6.0), (cx, cy - 6.0, 8.5), 30),
    "rear": ((cx - 27.0, FD * GX + 17.0, 12.0), (cx, cy + 3.0, 6.5), 28),
    "aerial": ((cx + 26.0, -10.0, 30.0), (cx, cy, 0.0), 30),
    "close": ((cx + 7.0, -3.0, 3.0), (cx, 9.3, 5.6), 30),     # 정면 창 클로즈업 (정원 앞에서)
}
loc, tgt, lens = CAMS[CAM]
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = lens
cam.location = loc
cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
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
print("objects:", [o.name for o in bpy.data.objects], "blocks:", bb.count())
bpy.ops.render.render(write_still=True)
print("rendered", OUT)
