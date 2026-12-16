"""에셋 검증 (CLAUDE.md 10장 validate_asset): glb 를 빈 씬에 불러와 확인한다.

  blender -b --python tools/validate_asset.py -- export/bricks/bricks.glb

- 이름 규칙: brick_<종류>, brick_<종류>_LOD1 (+ brick_broken)
- 폴리곤 예산: LOD0 <= 200, LOD1 <= 24 삼각형
- scale = 1
- 빈 머티리얼 없음
- 노멀: 축에 평평한 면(넓이 >= 2e-4 m²)의 꼭짓점 음영 노멀이 면 노멀에서 25도 넘게 틀어지면 실패
  (2026-12-17 아치 옆면 줄무늬 버그 재발 방지)
"""
import math
import sys

import bpy

LOD0_MAX, LOD1_MAX = 200, 24
NORMAL_TOL_DEG = 25.0


def main(path: str) -> int:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=path)
    fails = []
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]
    for ob in sorted(meshes, key=lambda o: o.name):
        me = ob.data
        me.calc_loop_triangles()
        tris = len(me.loop_triangles)
        lod1 = ob.name.endswith("_LOD1")
        if not ob.name.startswith("brick_"):
            fails.append(f"{ob.name}: 이름 규칙")
        if tris > (LOD1_MAX if lod1 else LOD0_MAX):
            fails.append(f"{ob.name}: 삼각형 {tris} 예산 초과")
        if any(abs(s - 1.0) > 1e-6 for s in ob.scale):
            fails.append(f"{ob.name}: scale {tuple(ob.scale)}")
        if not me.materials or any(m is None for m in me.materials):
            fails.append(f"{ob.name}: 빈 머티리얼")
        cn = me.corner_normals
        worst = 0.0
        for t in me.loop_triangles:
            n = t.normal
            if t.area < 2e-4 or max(abs(n.x), abs(n.y), abs(n.z)) < 0.999:
                continue
            for li in t.loops:
                worst = max(worst, math.degrees(cn[li].vector.angle(n, 0.0)))
        if worst > NORMAL_TOL_DEG:
            fails.append(f"{ob.name}: 평평한 면 음영 노멀 {worst:.1f}도 틀어짐")
        print(f"  {ob.name:24s} tris {tris:4d}  flat-normal worst {worst:5.1f}")
    for f in fails:
        print("FAIL", f)
    print(f"\n{'OK' if not fails else 'NG'}: 메쉬 {len(meshes)}개, 실패 {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    sys.exit(main(argv[0] if argv else "export/bricks/bricks.glb"))
