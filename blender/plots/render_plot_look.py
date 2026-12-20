"""부지 블록 데이터 → 전/후 비교 렌더 (새 매트 재질 look.py + 실제 블록 메쉬 brick_batch.py, Cycles CPU).

  blender -b --python blender/plots/render_plot_look.py -- <old.json|new_X.json> <plot.json> <out.png> [samples] [cam]
cam: plot (기본, plot.json cam_before_after = 게임 속 전/후 컷과 같은 구도) | wide (같은 방향, 1.45배 뒤) | near (정면 왼쪽 3/4)
old.json 은 폐허 룩(상태·이끼 색, 채도↓, ruin=1), new_*.json 은 깨끗한 룩.
좌표: 부지 로컬 미터 (칸 (0,0) 모서리 = 원점). 강은 town.json 기준 위치에 수면 판으로만 표시.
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
from aging import moss_amount  # noqa: E402
import view_plot  # noqa: E402

a = sys.argv[sys.argv.index("--") + 1:]
SRC, PJ, OUT = a[0], a[1], a[2]
SAMPLES = int(a[3]) if len(a) > 3 else 32
CAM = a[4] if len(a) > 4 else "plot"
data = json.loads(Path(SRC).read_text(encoding="utf-8"))
plot = json.loads(Path(PJ).read_text(encoding="utf-8"))
RUIN = "blocks" in data
rnd = random.Random(1)


def M4(loc, rot):
    m = Euler(rot).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


def srgb(name):
    h = BRICK_COLORS[name].lstrip("#")
    return [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]


if RUIN:
    blocks = [Block.from_dict(d) for d in data["blocks"]]
else:
    blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s["rot"]) for s in data["steps"]]
top = max(b.layer for b in blocks)

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
coll = bpy.context.scene.collection
bb = BrickBatch()
for b in blocks:
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    if RUIN:
        moss = round(moss_amount(b, top) * 4) / 4
        lc = view_plot.aged_rgba(b.color, b.condition, moss, 0.0)
        col = tuple(lc[:3])
    else:
        col = tuple(c ** 2.2 for c in srgb(b.color))
    loc = ((min(xs) + max(xs) + 1) / 2 * GX, (min(ys) + max(ys) + 1) / 2 * GX, (b.layer + 0.5) * GZ - 0.001)
    bb.add_kind(b.type, M4(loc, (0, 0, math.radians(b.rot))), col, rnd.random())
bb.build("bricks", brick_material("brick", ruin=1.0 if RUIN else 0.0), coll)

# 부지 로컬 변환 (export_plots.local_origin 의 역변환)
th = math.radians(180 - plot["facing"])
ox, oy = plot["grid_origin"]
bz = plot.get("base_z_m", 0.0)


def to_local(p):
    dx, dy = p[0] - ox, p[1] - oy
    c, s = math.cos(-th), math.sin(-th)
    return Vector((c * dx - s * dy, s * dx + c * dy, p[2] - bz))


fw, fd = plot["footprint"][0] * GX, plot["footprint"][1] * GX


def plane(name, x0, y0, x1, y1, z, rgb, rough=0.95):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bs = m.node_tree.nodes["Principled BSDF"]
    bs.inputs["Base Color"].default_value = tuple(c ** 2.2 for c in rgb) + (1,)
    bs.inputs["Roughness"].default_value = rough
    me.materials.append(m)
    coll.objects.link(bpy.data.objects.new(name, me))


plane("ground", -40, -40, fw + 40, fd + 40, 0, (0.47, 0.46, 0.33) if RUIN else (0.45, 0.55, 0.30))
plane("pad", 0, 0, fw, fd, 0.002, (0.52, 0.48, 0.38) if RUIN else (0.50, 0.56, 0.34))
# 강 (town.json: 부지 8 기준 로컬 y 약 13 m 부터) — 수면은 지형, 블록 아님
river = to_local((plot["center_m"][0], 13.0, bz))
if 0 < river.y < 40:
    plane("river", -40, river.y, fw + 40, river.y + 7, -0.25, (0.33, 0.47, 0.52) if RUIN else (0.30, 0.52, 0.62), 0.15)

sc = bpy.context.scene
w = bpy.data.worlds.new("w"); w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = tuple(c ** 2.2 for c in ((0.62, 0.68, 0.74) if RUIN else (0.62, 0.74, 0.86))) + (1,)
bg.inputs["Strength"].default_value = 1.3
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 2.6 if RUIN else 3.3
sun.data.color = (1.0, 0.88, 0.72)
sun.data.angle = math.radians(8)
sun.rotation_euler = (math.radians(52), 0, math.radians(-35))  # 남서쪽 오후 해 (town.py 와 같음)
coll.objects.link(sun)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cb = plot["cam_before_after"]
if CAM in ("plot", "wide"):
    pos, tgt = to_local(cb["pos"]), to_local(cb["target"])
    if CAM == "wide":  # 같은 방향에서 뒤로 물러나 높은 지붕·굴뚝까지 (2026-12-20 건물이 커짐)
        tgt = tgt + Vector((0, 0, 2.2))
        pos = tgt + (pos - tgt) * 1.45
    cam.data.angle = math.radians(cb.get("fov", 50))
else:
    tgt = Vector((fw / 2, fd / 2, 3.6))
    pos = tgt + Vector((-0.55, -1.0, 0.5)).normalized() * max(fw, fd) * 1.9
    cam.data.angle = math.radians(50)
cam.location = pos
cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
coll.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 4
sc.render.resolution_x, sc.render.resolution_y = 768, 512
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast"
sc.render.filepath = OUT
print("scene objects:", [o.name for o in bpy.data.objects], "blocks", len(blocks))
bpy.ops.render.render(write_still=True)
print("rendered", OUT)
