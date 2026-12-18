"""블록 개별 질감 룩데브: 무너진 벽 조각 + 앞쪽 떨어진 블록 더미 근접샷.

  blender -b --python blender/lookdev/brick_lookdev.py -- <out.png> <mode> [samples]
  mode: before (지금 마을 프리뷰: 각진 상자 + 단색 무광) | clean (새 재질, 재건 블록) | ruin (새 재질, 폐허)
"""
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
sys.path.insert(0, str(ROOT / "blender" / "town"))
from brick_batch import BrickBatch  # noqa: E402
from grid import GRID_LAYER_M as GZ, GRID_X_M as GX  # noqa: E402
from look import brick_material  # noqa: E402
from palette import BRICK_COLORS  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
OUT, MODE = argv[0], argv[1]
SAMPLES = int(argv[2]) if len(argv) > 2 else 64
rnd = random.Random(3)


def srgb(name, desat=0.0):
    h = BRICK_COLORS[name].lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    g = sum(c) / 3
    c = [a * (1 - desat) + g * desat for a in c]
    return c


def lin(c):
    return tuple(max(0, a) ** 2.2 for a in c)


DESAT = 0.38 if MODE in ("ruin", "before") else 0.0


def M4(loc, rot=(0, 0, 0)):
    m = Euler(rot).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


items = []  # (w, d, loc, rot, color)
# 벽 A: 크림 + 빨강 모서리, x 방향 28칸, 16단, 창문, 무너진 윗단
W, H = 28, 16
prof = [H - int(max(0, 7 * (1 - abs(i - 20) / 7.0))) - (rnd.random() < 0.3) for i in range(W)]
for k in range(H):
    off = 2 if k % 2 else 0
    i = -off
    while i < W:
        a, b = max(i, 0), min(i + 4, W)
        i += 4
        if b <= a or k >= min(prof[a:b]):
            continue
        if 8 <= a < 16 and 5 <= k < 11:  # 창문
            continue
        color = "red" if (a == 0 or b - a < 4) else "cream"
        if k in (4, 11) and 6 <= a <= 16:
            color = "white"
        items.append((b - a, 1, ((a + b) / 2 * GX, 0.5 * GX, (k + 0.5) * GZ), (0, 0, 0), color))
# 벽 B: 왼쪽에서 앞으로 꺾이는 빨강 벽
for k in range(12):
    off = 2 if k % 2 else 0
    j = -off
    while j < 14:
        a, b = max(j, 0), min(j + 4, 14)
        j += 4
        if b <= a or k > 11 - a // 4:
            continue
        items.append((1, b - a, (0.5 * GX, -(a + b) / 2 * GX, (k + 0.5) * GZ), (0, 0, 0), "red"))
# 앞쪽 블록 더미
heights = {}
for _ in range(150):
    ang, r = rnd.uniform(0, math.tau), 0.9 * math.sqrt(rnd.random())
    x, y = 2.4 + math.cos(ang) * r * 1.3, -1.6 + math.sin(ang) * r
    key = (round(x / 0.25), round(y / 0.25))
    z = heights.get(key, 0.0)
    heights[key] = z + GZ * 0.8
    w, d = rnd.choice([(1, 4), (1, 2), (2, 2), (2, 4), (1, 3), (1, 6), (2, 3)])
    items.append((w, d, (x, y, z + GZ / 2 + 0.01), (rnd.uniform(-0.45, 0.45), rnd.uniform(-0.45, 0.45), rnd.uniform(0, math.tau)),
                  rnd.choice(["red", "red", "cream", "white", "yellow", "brown", "brown", "gray"])))

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
coll = bpy.context.scene.collection

if MODE == "before":
    # 지금 town.py 와 같은 방식: 각진 상자 + 면 색 + 무광 0.9
    vs, fs, cs = [], [], []
    for w, d, loc, rot, color in items:
        m = Euler(rot).to_matrix()
        hx, hy, hz = (w * GX - 0.006) / 2, (d * GX - 0.006) / 2, (GZ - 0.006) / 2
        o = len(vs)
        for c in [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                  (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]:
            vs.append(tuple(m @ Vector(c) + Vector(loc)))
        for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
            fs.append(tuple(i + o for i in f))
            j = 1 + rnd.uniform(-0.07, 0.07)
            cs.append(lin([a * j for a in srgb(color, DESAT)]) + (1,))
    me = bpy.data.meshes.new("bricks")
    me.from_pydata(vs, [], fs)
    a = me.color_attributes.new("Col", "FLOAT_COLOR", "FACE")
    a.data.foreach_set("color", [x for c in cs for x in c])
    mat = bpy.data.materials.new("flat")
    mat.use_nodes = True
    b = mat.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Specular IOR Level"].default_value = 0.08
    at = mat.node_tree.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"
    mat.node_tree.links.new(at.outputs["Color"], b.inputs["Base Color"])
    me.materials.append(mat)
    coll.objects.link(bpy.data.objects.new("bricks", me))
else:
    bb = BrickBatch()
    for w, d, loc, rot, color in items:
        bb.add(w, d, M4(loc, rot), lin(srgb(color, DESAT)), rnd.random())
    bb.build("bricks", brick_material("brick", ruin=1.0 if MODE == "ruin" else 0.0), coll)

# 바닥
g = bpy.data.meshes.new("ground")
g.from_pydata([(-8, -8, 0), (8, -8, 0), (8, 8, 0), (-8, 8, 0)], [], [(0, 1, 2, 3)])
gm = bpy.data.materials.new("ground")
gm.use_nodes = True
gb = gm.node_tree.nodes["Principled BSDF"]
gb.inputs["Base Color"].default_value = lin((0.45, 0.44, 0.30) if MODE != "clean" else (0.42, 0.52, 0.28)) + (1,)
gb.inputs["Roughness"].default_value = 0.95
g.materials.append(gm)
coll.objects.link(bpy.data.objects.new("ground", g))

sc = bpy.context.scene
w = bpy.data.worlds.new("w"); w.use_nodes = True
bg = w.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = lin((0.62, 0.74, 0.86) if MODE == "clean" else (0.62, 0.68, 0.74)) + (1,)
bg.inputs["Strength"].default_value = 1.35
sc.world = w
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
sun.data.energy = 3.2 if MODE == "clean" else 2.6
sun.data.color = (1.0, 0.88, 0.72)
sun.data.angle = math.radians(8)
sun.rotation_euler = (math.radians(50), 0, math.radians(-40))
coll.objects.link(sun)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.lens = 28
cam.location = (4.6, -4.2, 1.05)
cam.rotation_euler = (Vector((2.0, 0.2, 1.1)) - cam.location).to_track_quat("-Z", "Y").to_euler()
coll.objects.link(cam)
sc.camera = cam
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = 768, 480
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Base Contrast"
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("rendered", OUT)
