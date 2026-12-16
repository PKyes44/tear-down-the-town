"""블록 JSON 을 Blender 씬으로 불러와 보는 뷰어 (확인용, 최종 에셋 아님).

Windows 예:
  "C:\\Program Files\\Blender Foundation\\Blender 5.2\\blender.exe" --python blender\\view_plot.py -- renders\\preview\\plot1_draft.json

{"blocks": [...]} 형식(old.json)이나 {"steps": [...]} 형식(new_*.json) 모두 읽는다.
블록 1개 = 오브젝트 1개 (확인용이라 인스턴싱하지 않음). 경사 블록은 쐐기 모양.
"""
import json
import sys
from pathlib import Path

import bpy

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "lib"))
from grid import GRID_LAYER_M, GRID_X_M, Block  # noqa: E402
from palette import BRICK_COLORS  # noqa: E402
from aging import moss_amount  # noqa: E402

GAP = 0.004  # 블록 사이 틈 (m)
SHADE = {"ok": 1.0, "dirty": 0.82, "cracked": 0.88, "broken": 0.6}
MOSS = (0.30, 0.42, 0.18)
DIRT = (0.36, 0.31, 0.25)
RUIN_DESAT = 0.35  # 미완성 구역 채도 낮춤 (CLAUDE.md 12장)


def aged_rgba(color, condition, moss, desat=RUIN_DESAT):
    h = BRICK_COLORS[color].lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    if condition in ("dirty", "broken"):
        c = [a * 0.7 + d * 0.3 for a, d in zip(c, DIRT)]
    c = [a * SHADE.get(condition, 1.0) for a in c]
    c = [a * (1 - moss) + m * moss for a, m in zip(c, MOSS)]
    g = sum(c) / 3
    c = [a * (1 - desat) + g * desat for a in c]
    # sRGB -> linear (Blender 머티리얼 색은 linear)
    return tuple(a ** 2.2 for a in c) + (1.0,)


def hex_rgba(h, k=1.0):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 * k for i in (0, 2, 4)) + (1.0,)


def material(name, rgba):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = rgba
    if m.node_tree and "Principled BSDF" in m.node_tree.nodes:
        m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = rgba
    return m


def block_mesh(b: Block):
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    x0, x1 = min(xs) * GRID_X_M + GAP, (max(xs) + 1) * GRID_X_M - GAP
    y0, y1 = min(ys) * GRID_X_M + GAP, (max(ys) + 1) * GRID_X_M - GAP
    z0, z1 = b.layer * GRID_LAYER_M, (b.layer + 1) * GRID_LAYER_M - GAP
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    if b.type == "slope_inv":
        hi = {0: (0, 1), 90: (1, 2), 180: (2, 3), 270: (0, 3)}[b.rot]  # 낮은 쪽 아랫꼭짓점을 올린다
        for i in hi:
            v[i] = (v[i][0], v[i][1], z1 - 0.06)
    if b.type in ("slope", "slope12"):
        # 높은 쪽 = 윗면 접촉 줄. rot0:+y, rot90:-x, rot180:-y, rot270:+x. 낮은 쪽 윗꼭짓점을 내린다.
        low = {0: (4, 5), 90: (5, 6), 180: (6, 7), 270: (4, 7)}[b.rot]
        for i in low:
            v[i] = (v[i][0], v[i][1], z0 + 0.08)
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(f"b{b.id}")
    me.from_pydata(v, [], f)
    me.update()
    return me


_MESH_CACHE = {}


def brick_mesh(kind):
    """brick_lib 의 실제 블록 메쉬 (종류별 1개, 공유)."""
    if kind not in _MESH_CACHE:
        import brick_lib
        _MESH_CACHE[kind] = brick_lib.make_mesh(f"brick_{kind}", brick_lib.build_bmesh(kind))
    return _MESH_CACHE[kind]


def place_real(ob, b: Block):
    """메쉬 원점 = rot0 최소 모서리. grid.Block._local_to_world 와 같은 회전·오프셋."""
    from grid import SHAPES
    import math as _m
    w, d = SHAPES[b.type]
    off = {0: (0, 0), 90: (d, 0), 180: (w, d), 270: (0, w)}[b.rot]
    ob.rotation_euler = (0, 0, _m.radians(b.rot))
    ob.location = ((b.pos[0] + off[0]) * GRID_X_M, (b.pos[1] + off[1]) * GRID_X_M, b.layer * GRID_LAYER_M)


USE_REAL = True


def main(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if "blocks" in data:
        blocks = [Block.from_dict(d) for d in data["blocks"]]
    else:
        blocks = [Block(s["i"], s["type"], s["color"], tuple(s["pos"]), s.get("rot", 0))
                  for s in data["steps"]]
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    col = bpy.data.collections.new(Path(path).stem)
    bpy.context.scene.collection.children.link(col)
    top = max(b.layer for b in blocks)
    aged = "blocks" in data  # 재건 설계안(steps)은 새 블록이라 낡음 표현 없음
    for b in blocks:
        moss = round(moss_amount(b, top) * 4) / 4 if aged else 0.0
        cond = b.condition if aged else "ok"
        mat = material(f"{b.color}_{cond}_{moss}", aged_rgba(b.color, cond, moss, RUIN_DESAT if aged else 0.0))
        if USE_REAL:
            me = brick_mesh(b.type)
            if not me.materials:
                me.materials.append(mat)
            ob = bpy.data.objects.new(f"{b.type}_{b.color}_{b.id}", me)
            ob.material_slots[0].link = "OBJECT"
            ob.material_slots[0].material = mat
            place_real(ob, b)
        else:
            ob = bpy.data.objects.new(f"{b.type}_{b.color}_{b.id}", block_mesh(b))
            ob.data.materials.append(mat)
        ob["layer"] = b.layer
        ob["condition"] = b.condition
        col.objects.link(ob)
    # 바닥, 해, 뷰포트 설정
    bpy.ops.mesh.primitive_plane_add(size=40, location=(3, 2.5, -0.001))
    bpy.context.object.data.materials.append(material("ground", (0.22, 0.25, 0.13, 1)))
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.rotation_euler = (0.9, 0.2, 0.8)
    bpy.context.scene.collection.objects.link(sun)
    for area in bpy.context.screen.areas if bpy.context.screen else []:
        if area.type == "VIEW_3D":
            sp = area.spaces[0]
            sp.shading.type = "SOLID"
            sp.shading.color_type = "MATERIAL"
            with bpy.context.temp_override(area=area, region=area.regions[-1]):
                bpy.ops.view3d.view_all()
    print(f"[view_plot] {len(blocks)} blocks loaded from {path}")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("사용: blender --python blender/view_plot.py -- <json>")
    main(argv[0])
