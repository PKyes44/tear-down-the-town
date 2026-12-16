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

GAP = 0.004  # 블록 사이 틈 (m)
SHADE = {"ok": 1.0, "dirty": 0.72, "cracked": 0.85, "broken": 0.6}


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
    if b.type == "slope":
        # 높은 쪽 = 윗면 접촉 줄. rot0:+y, rot90:-x, rot180:-y, rot270:+x. 낮은 쪽 윗꼭짓점을 내린다.
        low = {0: (4, 5), 90: (5, 6), 180: (6, 7), 270: (4, 7)}[b.rot]
        for i in low:
            v[i] = (v[i][0], v[i][1], z0 + 0.08)
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me = bpy.data.meshes.new(f"b{b.id}")
    me.from_pydata(v, [], f)
    me.update()
    return me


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
    for b in blocks:
        ob = bpy.data.objects.new(f"{b.type}_{b.color}_{b.id}", block_mesh(b))
        ob.data.materials.append(material(f"{b.color}_{b.condition}",
                                          hex_rgba(BRICK_COLORS[b.color], SHADE.get(b.condition, 1))))
        ob["layer"] = b.layer
        ob["condition"] = b.condition
        col.objects.link(ob)
    # 바닥, 해, 뷰포트 설정
    bpy.ops.mesh.primitive_plane_add(size=40, location=(3, 2.5, -0.001))
    bpy.context.object.data.materials.append(material("ground", (0.55, 0.62, 0.45, 1)))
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
