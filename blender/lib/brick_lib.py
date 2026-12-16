"""블록 15종 메쉬 라이브러리 (B1). Blender 5.2, bpy + bmesh.

  blender -b --python blender/lib/brick_lib.py -- export            -> export/bricks/bricks.glb + 삼각형 표
  blender -b --python blender/lib/brick_lib.py -- render out.png    -> 15종 x 상태 3단계 격자 렌더

규칙 (CLAUDE.md 6장)
- 흰색 메쉬, 색은 엔진 인스턴스 색. 머티리얼은 전체 1개 ("brick").
- 격자보다 1 mm 작게 (GAP), 모서리 베벨 BEVEL (22 mm, 3분할) + 면적 가중 노멀로 부드러운 음영.
- LOD0 <= 200 삼각형, LOD1 = 박스(12 삼각형), 콜리전 = 박스 1개 (엔진에서 크기로 생성).
- 원점: rot 0 기준 차지하는 칸들의 바닥면 최소 모서리 (grid.py 의 pos 와 같다).
  엔진은 회전 후 pos 가 최소 모서리가 되도록 grid.py Block._local_to_world 와 같은 오프셋을 쓴다.
- 표면: 매끈한 카툰 (돌기 없음). 실존 장난감 브랜드 각인 없음.
"""
import math
import sys
from pathlib import Path

import bpy
import bmesh
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from grid import GRID_LAYER_M as H, GRID_X_M as U, SHAPES  # noqa: E402

GAP = 0.001          # 격자보다 1 mm 작게
BEVEL = 0.022        # 22 mm: 둥글둥글한 카툰 느낌 (2026-12-17 요청)
BEVEL_SEG = 3
TRI_BUDGET = 200


def _bevel(bm, width=BEVEL, segments=BEVEL_SEG, edges=None):
    bmesh.ops.bevel(bm, geom=list(edges if edges is not None else bm.edges), offset=width,
                    offset_type="OFFSET", segments=segments, profile=0.5, affect="EDGES",
                    clamp_overlap=True)


def _box(bm, x0, y0, z0, x1, y1, z1):
    vs = [bm.verts.new(v) for v in [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
                                     (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]]
    for f in [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]:
        bm.faces.new([vs[i] for i in f])
    return vs


def _extrude_profile(bm, profile_yz, x0, x1):
    """YZ 평면 다각형(반시계)을 x0..x1 로 밀어낸 프리즘."""
    a = [bm.verts.new((x0, y, z)) for y, z in profile_yz]
    b = [bm.verts.new((x1, y, z)) for y, z in profile_yz]
    n = len(profile_yz)
    bm.faces.new(list(reversed(a)))
    bm.faces.new(b)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new([a[i], a[j], b[j], b[i]])


def build_bmesh(kind: str) -> bmesh.types.BMesh:
    w, d = SHAPES[kind]
    bm = bmesh.new()
    x0, y0, z0 = GAP / 2, GAP / 2, 0.0
    x1, y1, z1 = w * U - GAP / 2, d * U - GAP / 2, H - GAP
    if kind in ("slope", "slope12"):
        # 낮은 쪽 -y, 높은 쪽 +y 한 칸(윗면 접촉 줄)은 평평
        lip = U * 0.15 + 0.0
        prof = [(y0, z0), (y1, z0), (y1, z1), (y1 - U, z1), (y0, z0 + lip)]
        _extrude_profile(bm, prof, x0, x1)
        _bevel(bm, BEVEL * 0.6, 2)
    elif kind == "slope_inv":
        # 역경사: 윗면 전체, 아랫면은 높은 쪽(+y) 한 칸만 바닥에 닿고 -y 로 갈수록 올라간다
        lip = U * 0.15
        prof = [(y1 - U, z0), (y1, z0), (y1, z1), (y0, z1), (y0, z1 - lip)]
        _extrude_profile(bm, prof, x0, x1)
        _bevel(bm, BEVEL * 0.6, 2)
    elif kind in ("arch", "arch6"):
        # 양 끝 한 칸씩 발, 가운데는 아치형으로 파임 (반원 근사 8분할)
        prof = [(y0, z0), (y0 + U, z0)]
        cy0, cy1 = y0 + U, y1 - U
        r = (cy1 - cy0) / 2
        cz = z0
        top = z1 - H * 0.28
        rz = top - cz
        for i in range(9):
            t = math.pi - math.pi * i / 8
            prof.append((cy0 + r + r * math.cos(t), cz + rz * math.sin(t)))
        prof += [(y1 - U, z0), (y1, z0), (y1, z1), (y0, z1)]
        # 중복 꼭짓점 제거
        clean = []
        for p in prof:
            if not clean or (abs(clean[-1][0] - p[0]) > 1e-6 or abs(clean[-1][1] - p[1]) > 1e-6):
                clean.append(p)
        _extrude_profile(bm, clean, x0, x1)
        outer = [e for e in bm.edges if all(abs(v.co.x - x0) < 1e-6 or abs(v.co.x - x1) < 1e-6 for v in e.verts)
                 and len({round(v.co.x, 6) for v in e.verts}) == 2]
        _bevel(bm, BEVEL * 0.6, 2, outer)
    elif kind == "column":
        r = U / 2 - GAP / 2 - 0.006
        res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=12,
                                    radius1=r, radius2=r, depth=z1 - z0)
        bmesh.ops.translate(bm, vec=Vector((U / 2, U / 2, (z1 - z0) / 2)), verts=res["verts"])
        rim = [e for e in bm.edges if len(e.link_faces) == 2 and
               abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
        _bevel(bm, BEVEL * 0.8, 2, rim)
    else:
        _box(bm, x0, y0, z0, x1, y1, z1)
        _bevel(bm)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def build_broken_bmesh() -> bmesh.types.BMesh:
    """파손 블록 메쉬 1종 (2x2 크기, 모서리가 깨진 조각)."""
    bm = bmesh.new()
    x1, y1, z1 = 2 * U - GAP, 2 * U - GAP, H - GAP
    prof = [(0, 0), (y1, 0), (y1, z1 * 0.55), (y1 * 0.7, z1), (y1 * 0.3, z1 * 0.8), (0, z1)]
    _extrude_profile(bm, prof, 0, x1 * 0.8)
    _bevel(bm, BEVEL * 0.5, 1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def tri_count(me) -> int:
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def make_mesh(name, bm, soft=True):
    """soft: 부드러운 음영 + 면적 가중 노멀 (넓은 면은 평평, 둥근 모서리는 매끈)."""
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = soft
    if soft:
        # 각진 모서리(면 사이 60도 초과)는 날카롭게 나눈다. 아치 안쪽 곡면과 옆면이 노멀을 공유하면
        # 옆면 삼각형에 줄무늬 음영이 생긴다 (2026-12-17 인게임 버그). 베벨 분할(약 30도)은 부드럽게 유지.
        sharp = me.attributes.get("sharp_edge") or me.attributes.new("sharp_edge", "BOOLEAN", "EDGE")
        ek = {tuple(sorted(e.vertices)): e.index for e in me.edges}
        faces_of = {}
        for poly in me.polygons:
            for k in poly.edge_keys:
                faces_of.setdefault(k, []).append(poly.normal.copy())
        for k, ns in faces_of.items():
            if len(ns) == 2 and ns[0].angle(ns[1], 0.0) > math.radians(60):
                sharp.data[ek[tuple(sorted(k))]].value = True
        tmp = bpy.data.objects.new("_wn_tmp", me)
        bpy.context.scene.collection.objects.link(tmp)
        mod = tmp.modifiers.new("wn", "WEIGHTED_NORMAL")
        mod.mode = "FACE_AREA"
        mod.weight = 100
        mod.keep_sharp = True
        with bpy.context.temp_override(object=tmp, active_object=tmp, selected_objects=[tmp]):
            bpy.ops.object.modifier_apply(modifier=mod.name)
        bpy.data.objects.remove(tmp, do_unlink=True)
    return me


def lod1_mesh(kind):
    w, d = SHAPES[kind]
    bm = bmesh.new()
    _box(bm, GAP / 2, GAP / 2, 0, w * U - GAP / 2, d * U - GAP / 2, H - GAP)
    bmesh.ops.triangulate(bm, faces=bm.faces)
    return make_mesh(f"brick_{kind}_LOD1", bm, soft=False)


def white_material():
    m = bpy.data.materials.get("brick") or bpy.data.materials.new("brick")
    m.diffuse_color = (1, 1, 1, 1)
    return m


def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


def build_all():
    """씬에 brick_<type>, brick_<type>_LOD1, brick_broken 오브젝트를 만들고 (이름, 삼각형) 표를 돌려준다."""
    clear_scene()
    mat = white_material()
    table = []
    col = bpy.data.collections.get("bricks") or bpy.data.collections.new("bricks")
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    for i, kind in enumerate(SHAPES):
        me = make_mesh(f"brick_{kind}", build_bmesh(kind))
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"brick_{kind}", me)
        ob.location = (i * 2.0, 0, 0)
        col.objects.link(ob)
        lo = bpy.data.objects.new(f"brick_{kind}_LOD1", lod1_mesh(kind))
        lo.data.materials.append(mat)
        lo.location = (i * 2.0, -2.0, 0)
        col.objects.link(lo)
        table.append((kind, tri_count(me), tri_count(lo.data)))
    me = make_mesh("brick_broken", build_broken_bmesh())
    me.materials.append(mat)
    ob = bpy.data.objects.new("brick_broken", me)
    ob.location = (len(SHAPES) * 2.0, 0, 0)
    col.objects.link(ob)
    table.append(("broken", tri_count(me), 0))
    return table


def export(out_dir: Path):
    table = build_all()
    out_dir.mkdir(parents=True, exist_ok=True)
    # 위치는 미리보기용 배치였으므로 0으로 되돌린 뒤 내보낸다
    for o in bpy.data.objects:
        o.location = (0, 0, 0)
    bpy.ops.export_scene.gltf(filepath=str(out_dir / "bricks.glb"), export_format="GLB",
                              use_selection=False, export_apply=True, export_materials="EXPORT")
    bad = [(k, t) for k, t, _ in table if t > TRI_BUDGET]
    lines = ["| 블록 | LOD0 삼각형 | LOD1 삼각형 |", "|---|---|---|"]
    lines += [f"| {k} | {t} | {l} |" for k, t, l in table]
    (out_dir / "bricks_report.md").write_text(
        "# 블록 메쉬 삼각형 수\n\n" + "\n".join(lines) +
        f"\n\n예산 LOD0 <= {TRI_BUDGET}: {'통과' if not bad else '초과 ' + str(bad)}\n", encoding="utf-8")
    print("\n".join(lines))
    print("budget ok" if not bad else f"OVER BUDGET {bad}")
    print("objects:", sorted(o.name for o in bpy.data.objects))
    return table


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["export"]
    root = HERE.parents[1]
    if a[0] == "export":
        export(root / "export" / "bricks")
