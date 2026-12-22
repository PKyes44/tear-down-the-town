"""부지 전/후 비교 렌더: old.json(폐허) 과 new_A.json(재건) 을 plot.json 의 같은 카메라로 찍는다.

  blender -b --python blender/plots/render_compare.py -- <plot_n> <out_dir> [samples] [old|new|both]
  환경변수: TDT_CAM 로컬 카메라, TDT_SUN 해 방위(도), TDT_MAXL 이 단까지만(층별 단면), TDT_SUFFIX 파일 이름 뒤
  -> <out_dir>/before.png, after_A.png (768px, Cycles CPU)

재질 = blender/lib/look.py (2026-12-18 사용자 OK 매끈한 매트 칠). 폐허는 ruin=1 + 채도↓·때·이끼 (view_plot.aged_rgba).
카메라 = plot.json cam_before_after (월드) 를 부지 로컬 좌표로 옮긴 것. 로컬 원점 = 격자 (0,0) 모서리.
"""
import json
import math
import os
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
from palette import BRICK_COLORS  # noqa: E402

RUIN_DESAT = 0.35
DATA = Path(os.environ.get("TDT_DATA", ROOT / "export" / "plots"))   # 시안 데이터 폴더
BRICK_COLORS.update(kv.split("=") for kv in os.environ.get("TDT_COLORS", "").split(",") if kv)   # 시안 색 "이름=#HEX"
MAXL = int(os.environ.get("TDT_MAXL", "999"))
SUFFIX = os.environ.get("TDT_SUFFIX", "")


def M4(loc, rz):
    m = Euler((0, 0, rz)).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


def to_local(plot, p):
    fw, fd = plot["footprint"]
    cx, cy = plot["center_m"]
    th = math.radians(180 - plot["facing"])
    dx, dy = p[0] - cx, p[1] - cy
    c, s = math.cos(-th), math.sin(-th)
    return (c * dx - s * dy + fw * GX / 2, s * dx + c * dy + fd * GX / 2, p[2] - plot.get("base_z_m", 0.0))


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)


def scene(plot, ruin):
    sc = bpy.context.scene
    coll = sc.collection
    fw, fd = plot["footprint"]
    # 땅: 부지 패드 + 둘레 풀밭
    bpy.ops.mesh.primitive_plane_add(size=1, location=(fw * GX / 2, fd * GX / 2, -0.002))
    g = bpy.context.active_object
    g.scale = (60, 60, 1)
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    b = gm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.16, 0.19, 0.08, 1) if ruin else (0.13, 0.24, 0.07, 1)
    b.inputs["Roughness"].default_value = 0.95
    g.data.materials.append(gm)
    pad = bpy.data.objects.new("pad", bpy.data.meshes.new("pad"))
    v = [(0, 0, 0), (fw * GX, 0, 0), (fw * GX, fd * GX, 0), (0, fd * GX, 0)]
    pad.data.from_pydata(v, [], [(0, 1, 2, 3)])
    pm = bpy.data.materials.new("pad")
    pm.use_nodes = True
    pb = pm.node_tree.nodes["Principled BSDF"]
    pb.inputs["Base Color"].default_value = (0.22, 0.18, 0.12, 1) if ruin else (0.30, 0.25, 0.17, 1)
    pb.inputs["Roughness"].default_value = 1.0
    pad.data.materials.append(pm)
    pad.location.z = -0.001
    coll.objects.link(pad)
    # 해 + 하늘 (CLAUDE.md 12장: 따뜻한 오후 햇빛 + 하늘색 앰비언트)
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.4
    sun.data.color = (1.0, 0.86, 0.68)
    sun.data.angle = 0.1
    sun.rotation_euler = (math.radians(52), 0, math.radians(float(os.environ.get("TDT_SUN", "-120"))))
    coll.objects.link(sun)
    w = sc.world or bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.52, 0.68, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.6 if not ruin else 0.5
    return coll


def bricks(blocks, ruin, coll):
    bb = BrickBatch()
    rnd = random.Random(1)
    top = max(b.layer for b in blocks)
    for b in (b for b in blocks if b.layer <= MAXL):
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        cx, cy = (min(xs) + max(xs) + 1) / 2 * GX, (min(ys) + max(ys) + 1) / 2 * GX
        cz = (b.layer + 0.5) * GZ
        if ruin:
            moss = round(moss_amount(b, top) * 4) / 4
            lc = view_plot.aged_rgba(b.color, b.condition, moss, RUIN_DESAT)[:3]
        else:
            lc = view_plot.aged_rgba(b.color, "ok", 0.0, 0.0)[:3]
        bb.add_kind(b.type, M4((cx, cy, cz - 0.001), math.radians(b.rot)), lc, rnd.random())
    return bb.build("bricks", brick_material("brick", ruin=1.0 if ruin else 0.0), coll)


def camera(plot):
    c = plot["cam_before_after"]
    pos = Vector(to_local(plot, c["pos"]))
    tgt = Vector(to_local(plot, c["target"]))
    if os.environ.get("TDT_CAM"):  # 클로즈업: "x,y,z,tx,ty,tz" 부지 로컬 미터
        v = [float(t) for t in os.environ["TDT_CAM"].split(",")]
        pos, tgt = Vector(v[:3]), Vector(v[3:])
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.angle = math.radians(c.get("fov", 50))
    cam.location = pos
    cam.rotation_euler = (tgt - pos).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(cam)
    bpy.context.scene.camera = cam


def render(plot, blocks, ruin, out, samples):
    clear()
    coll = scene(plot, ruin)
    bricks(blocks, ruin, coll)
    camera(plot)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x = sc.render.resolution_y = 768
    sc.render.filepath = str(out)
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    print("씬 오브젝트:", [o.name for o in bpy.data.objects])
    bpy.ops.render.render(write_still=True)
    print(f"[render_compare] {out}")


def main():
    a = sys.argv[sys.argv.index("--") + 1:]
    n, out_dir = int(a[0]), Path(a[1])
    samples = int(a[2]) if len(a) > 2 else 64
    which = a[3] if len(a) > 3 else "both"
    d = DATA / f"plot_{n}"
    plot = json.loads((d / "plot.json").read_text(encoding="utf-8"))
    out_dir.mkdir(parents=True, exist_ok=True)
    if which in ("old", "both"):
        old = [Block.from_dict(x) for x in json.loads((d / "old.json").read_text(encoding="utf-8"))["blocks"]]
        render(plot, old, True, out_dir / f"before{SUFFIX}.png", samples)
    if which in ("new", "both"):
        nw = json.loads((d / "new_A.json").read_text(encoding="utf-8"))["steps"]
        blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s["rot"]) for s in nw]
        render(plot, blocks, False, out_dir / f"after_A{SUFFIX}.png", samples)


main()
