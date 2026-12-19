"""부지 6 전/후 프리뷰 렌더: 블록 + 돌 기초 + 강·둑 (부지 주변만, 마을 전체 씬 아님).

  blender -b --python blender/plots/render_plot_6.py -- <data_dir> <out_dir> [prefix] [samples]
data_dir 에 old.json, new_A.json, foundations.json (plot_6.py --preview 또는 export/plots/plot_6).
같은 카메라(plot.json cam_before_after + 서쪽 3/4)로 before / after_A 를 찍는다. 768x480.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector, noise

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
sys.path.insert(0, str(ROOT / "blender"))
sys.path.insert(0, str(ROOT / "blender" / "plots"))
from grid import GRID_LAYER_M as GZ, GRID_X_M as GX, Block  # noqa: E402
from brick_batch import BrickBatch  # noqa: E402
from look import brick_material  # noqa: E402
from aging import moss_amount  # noqa: E402
import view_plot  # noqa: E402
import plot_6 as P  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DATA = Path(argv[0]) if argv else ROOT / "export/plots/plot_6"
OUT = Path(argv[1]) if len(argv) > 1 else ROOT / "renders/plot_6"
PREFIX = argv[2] if len(argv) > 2 else ""
SAMPLES = int(argv[3]) if len(argv) > 3 else 32
PLOT = json.loads((ROOT / "export/plots/plot_6/plot.json").read_text(encoding="utf-8"))
OX, OY = PLOT["grid_origin"]
BASE = PLOT["base_z_m"]
rnd = random.Random(3)


def lin(c):
    return tuple(v ** 2.2 for v in c)


def M4(loc, rz):
    m = Euler((0, 0, rz)).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


def blocks_batch(blocks, aged):
    bb = BrickBatch()
    top = max(b.layer for b in blocks)
    for b in blocks:
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        if aged:
            moss = round(moss_amount(b, top) * 4) / 4
            lc = view_plot.aged_rgba(b.color, b.condition, moss, 0.22)[:3]
        else:
            lc = view_plot.hex_rgba(view_plot.BRICK_COLORS[b.color])[:3]
            lc = lin(lc)
        cx = (min(xs) + max(xs) + 1) / 2 * GX
        cy = (min(ys) + max(ys) + 1) / 2 * GX
        cz = (b.layer + 0.5) * GZ
        bb.add_kind(b.type, M4((cx, cy, cz - 0.001), math.radians(b.rot)), lc, rnd.random())
    return bb


def vc_mat(name, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"
    b = nt.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = rough
    nt.links.new(at.outputs["Color"], b.inputs["Base Color"])
    return m


def terrain_z(lx_m, ly_m):
    """부지 로컬 미터 -> 지면 높이 (부지 바닥 기준). 강 + 돌 축대 쪽 가파른 둑."""
    wx, wy = OX + lx_m, OY + ly_m
    pts = P.TL.RIVER["centerline"]
    rd = min(P._seg(wx, wy, a, b) for a, b in zip(pts, pts[1:]))
    hw = P.RIVER_HW
    z = 0.06 * noise.noise(Vector((wx * 0.3, wy * 0.3, 0.5))) - 0.02
    if rd < hw:
        z = -1.6 + 1.2 * (rd / hw) ** 2 - BASE
    elif rd < hw + 0.6:
        t = (rd - hw) / 0.6
        z = (-0.4 - BASE) * (1 - t) + z * t
    return z, rd


def build_ground(coll, aged):
    n, ext = 140, 16.0
    xs = np.linspace(-ext + 3, P.FW * GX + ext - 3, n)
    ys = np.linspace(-ext, P.FD * GX + ext, n)
    verts, cols = [], []
    for y in ys:
        for x in xs:
            z, rd = terrain_z(x, y)
            verts.append((x, y, z))
            g = (0.42, 0.45, 0.27) if not aged else (0.44, 0.43, 0.31)
            n1 = noise.noise(Vector((x * 0.5, y * 0.5, 2.0)))
            g = tuple(c * (0.9 + 0.15 * n1) for c in g)
            if rd < P.RIVER_HW + 0.7:
                g = (0.36, 0.33, 0.28)
            if abs(x - P.FW * GX / 2) < 1.6 and not (P.RIVER_HW - 0.2 < rd):
                pass
            if abs(x - P.FW * GX / 2) < 1.5 and rd > P.RIVER_HW + 0.6:   # 흙길
                g = (0.45, 0.38, 0.29)
            cols.append(lin(g))
    faces = []
    for j in range(n - 1):
        for i in range(n - 1):
            a = j * n + i
            faces.append((a, a + 1, a + n + 1, a + n))
    me = bpy.data.meshes.new("ground")
    me.from_pydata(verts, [], faces)
    ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    ca.data.foreach_set("color", np.hstack([np.array(cols, np.float32), np.ones((len(cols), 1), np.float32)]).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(faces), dtype=bool))
    me.materials.append(vc_mat("ground_vc"))
    coll.objects.link(bpy.data.objects.new("ground", me))
    # 물
    w = bpy.data.meshes.new("water")
    w.from_pydata([(-30, -30, -0.9 - BASE), (40, -30, -0.9 - BASE), (40, 50, -0.9 - BASE), (-30, 50, -0.9 - BASE)], [], [(0, 1, 2, 3)])
    wm = bpy.data.materials.new("water")
    wm.use_nodes = True
    b = wm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin((0.24, 0.33, 0.34)) + (1,)
    b.inputs["Roughness"].default_value = 0.1
    w.materials.append(wm)
    coll.objects.link(bpy.data.objects.new("water", w))


def build_foundations(coll, fd):
    bb = BrickBatch()
    col = lin((0.50, 0.49, 0.46))
    for k, f in fd.items():
        x0, y0, x1, y1 = f["cells"]
        z0, z1 = f["z_m"]
        # 돌 쌓기: 0.4 x 0.3 m 돌 상자 엇쌓기
        sx, sz = 0.38, 0.28
        nrow = int(math.ceil((z1 - z0) / sz))
        for r in range(nrow):
            z = z1 - (r + 0.5) * sz
            for side_y in (y0, y1 + 1):
                xx = x0 * GX + (r % 2) * sx / 2
                while xx < (x1 + 1) * GX:
                    w = min(sx, (x1 + 1) * GX - xx)
                    c = tuple(v * rnd.uniform(0.8, 1.1) for v in col)
                    bb.add(0, 0, M4((xx + w / 2, side_y * GX, z), 0), c, rnd.random(), size_m=(w - 0.01, 0.12, sz - 0.01))
                    xx += sx
            for side_x in (x0, x1 + 1):
                yy = y0 * GX + (r % 2) * sx / 2
                while yy < (y1 + 1) * GX:
                    w = min(sx, (y1 + 1) * GX - yy)
                    c = tuple(v * rnd.uniform(0.8, 1.1) for v in col)
                    bb.add(0, 0, M4((side_x * GX, yy + w / 2, z), 0), c, rnd.random(), size_m=(0.12, w - 0.01, sz - 0.01))
                    yy += sx
        # 속 채움
        bb.add(0, 0, M4(((x0 + x1 + 1) / 2 * GX, (y0 + y1 + 1) / 2 * GX, (z0 + z1) / 2), 0), col, 0.5,
               size_m=((x1 - x0 + 1) * GX - 0.05, (y1 - y0 + 1) * GX - 0.05, z1 - z0 - 0.02))
    bb.build("foundations", brick_material("stone_found", ruin=0.6), coll)


def setup_world(aged):
    sc = bpy.context.scene
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = lin((0.62, 0.70, 0.80) if not aged else (0.62, 0.67, 0.72)) + (1,)
    bg.inputs["Strength"].default_value = 0.9
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.6 if not aged else 3.0
    sun.data.color = (1.0, 0.87, 0.70)
    sun.data.angle = math.radians(5)
    sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
    sc.collection.objects.link(sun)


CAMS = {
    # plot.json cam_before_after (월드 -> 부지 로컬)
    "front34": dict(pos=tuple(PLOT["cam_before_after"]["pos"][i] - (OX, OY, BASE)[i] for i in range(3)),
                    target=tuple(PLOT["cam_before_after"]["target"][i] - (OX, OY, BASE)[i] for i in range(3)), lens=28),
    "west": dict(pos=(-12.5, 3.0, 4.2), target=(3.2, 7.4, 1.8), lens=28),
}


def render(name, cams):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = 768, 480
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    OUT.mkdir(parents=True, exist_ok=True)
    for cn in cams:
        c = CAMS[cn]
        cam = bpy.data.objects.new(f"cam_{cn}", bpy.data.cameras.new(cn))
        sc.collection.objects.link(cam)
        cam.location = c["pos"]
        cam.data.lens = c["lens"]
        cam.data.clip_end = 500
        cam.rotation_euler = (Vector(c["target"]) - Vector(c["pos"])).to_track_quat("-Z", "Y").to_euler()
        sc.camera = cam
        sc.render.filepath = str(OUT / f"{PREFIX}{name}_{cn}.png")
        bpy.ops.render.render(write_still=True)
        print("rendered", sc.render.filepath)


def scene(state):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    coll = bpy.data.collections.new(state)
    bpy.context.scene.collection.children.link(coll)
    aged = state == "before"
    fd = json.loads((DATA / "foundations.json").read_text(encoding="utf-8")) if (DATA / "foundations.json").exists() \
        else {k: v for k, v in PLOT["foundations"].items() if not k.startswith("_")}
    if state == "before":
        blocks = [Block.from_dict(d) for d in json.loads((DATA / "old.json").read_text(encoding="utf-8"))["blocks"]]
    else:
        st_ = json.loads((DATA / "new_A.json").read_text(encoding="utf-8"))["steps"]
        blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s["rot"]) for s in st_]
    build_ground(coll, aged)
    build_foundations(coll, fd)
    blocks_batch(blocks, aged).build("bricks", brick_material(f"brick_{state}", ruin=1.0 if aged else 0.0), coll)
    setup_world(aged)
    print(f"== 씬 오브젝트 ({state}) ==")
    for o in coll.all_objects:
        print(f"  {o.name}: {len(o.data.polygons) if o.type == 'MESH' else '-'} faces")
    return len(blocks)


for state in ("before", "after_A"):
    n = scene(state)
    print(state, "블록", n)
    render(state, ["front34", "west"])
