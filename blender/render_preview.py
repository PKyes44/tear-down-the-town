"""블록 JSON -> 768px 프리뷰 렌더 (정면 3/4). CLAUDE.md 9장 작업 루프용.

  blender -b --python blender/render_preview.py -- <json> <out.png> [engine] [WxD 고정 구도]
engine: WORKBENCH (기본, GPU 없이 동작) | EEVEE (GPU 필요) | CYCLES (CPU 가능, 느림)
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import view_plot  # noqa: E402


SAMPLES = 48
# 재질 룩 (2026-12-17: 사용자 "빛반사가 너무 많다" → 칠한 나무 확정)
import os as _os
MAT_ROUGH = float(_os.environ.get("TDT_ROUGH", 0.9))
MAT_SPEC = float(_os.environ.get("TDT_SPEC", 0.08))
MAT_COAT = float(_os.environ.get("TDT_COAT", 0.0))
MAT_WOOD = _os.environ.get("TDT_WOOD", "1") == "1"  # 칠한 나무 (2026-12-17 확정)
WOOD_SCALE = float(_os.environ.get("TDT_WSCALE", 1.2))
WOOD_CONTRAST = float(_os.environ.get("TDT_WCON", 0.42))
WOOD_BUMP = float(_os.environ.get("TDT_WBUMP", 1.0))
WOOD_DIST = float(_os.environ.get("TDT_WDIST", 2.0))
WOOD_RING_W = float(_os.environ.get("TDT_RINGW", 0.2))    # 나이테 무늬 비중
WOOD_FIBER_W = float(_os.environ.get("TDT_FIBERW", 0.8))  # 곧은 섬유결 비중
WOOD_FIBER_XZ = float(_os.environ.get("TDT_FIBERXZ", 45.0))  # 섬유 촘촘함
WOOD_FIBER_Y = float(_os.environ.get("TDT_FIBERY", 1.5))     # 섬유 길이 (작을수록 길다)


def _upgrade_material(m):
    """블록 재질: 살짝 반투명한 무광 플라스틱/점토 느낌 + 블록마다 미세한 색 차이."""
    if m.name in ("ground",) or m.get("_looked"):
        return
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        return
    base = tuple(m.diffuse_color)
    if m.name.startswith("glass"):  # 유리 블록 (부지 10~): 맑은 반투명, 폐허는 뿌옇게
        clean = m.name.startswith("glass_ok_0.0")
        bsdf.inputs["Base Color"].default_value = base
        bsdf.inputs["Roughness"].default_value = 0.05 if clean else 0.35
        bsdf.inputs["Transmission Weight"].default_value = 0.85 if clean else 0.55
        bsdf.inputs["IOR"].default_value = 1.2
        m["_looked"] = True
        return
    bsdf.inputs["Roughness"].default_value = MAT_ROUGH
    bsdf.inputs["Specular IOR Level"].default_value = MAT_SPEC
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.12
        bsdf.inputs["Subsurface Radius"].default_value = (0.02, 0.012, 0.008)
        bsdf.inputs["Subsurface Scale"].default_value = 0.05
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = MAT_COAT
        bsdf.inputs["Coat Roughness"].default_value = 0.3
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["To Min"].default_value = 0.9
    mr.inputs["To Max"].default_value = 1.06
    rgb = nt.nodes.new("ShaderNodeRGB")
    rgb.outputs[0].default_value = base
    mul = nt.nodes.new("ShaderNodeVectorMath")
    mul.operation = "SCALE"
    nt.links.new(oi.outputs["Random"], mr.inputs["Value"])
    nt.links.new(rgb.outputs[0], mul.inputs[0])
    nt.links.new(mr.outputs[0], mul.inputs["Scale"])
    color_out = mul.outputs[0]
    if MAT_WOOD:
        # 칠한 나무: 블록 긴 축(로컬 Y)을 중심으로 한 나이테 + 노이즈 왜곡 + 블록마다 다른 결 위치.
        # 결은 명도·거칠기·범프만 바꾸고 색상(hue)은 팔레트 그대로 둔다.
        tc = nt.nodes.new("ShaderNodeTexCoord")
        off = nt.nodes.new("ShaderNodeVectorMath")
        off.operation = "MULTIPLY_ADD"
        off.inputs[1].default_value = (3.7, 5.3, 2.9)
        nt.links.new(tc.outputs["Object"], off.inputs[0])
        nt.links.new(oi.outputs["Random"], off.inputs[2])
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.wave_type = "RINGS"
        wave.rings_direction = "Y"
        wave.wave_profile = "SAW"
        wave.inputs["Scale"].default_value = WOOD_SCALE
        wave.inputs["Distortion"].default_value = WOOD_DIST
        wave.inputs["Detail"].default_value = 4.0
        wave.inputs["Detail Scale"].default_value = 1.2
        wave.inputs["Detail Roughness"].default_value = 0.6
        nt.links.new(off.outputs[0], wave.inputs["Vector"])
        fine = nt.nodes.new("ShaderNodeTexNoise")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (WOOD_FIBER_XZ, WOOD_FIBER_Y, WOOD_FIBER_XZ)
        nt.links.new(off.outputs[0], mp.inputs["Vector"])
        nt.links.new(mp.outputs["Vector"], fine.inputs["Vector"])
        fine.inputs["Scale"].default_value = 3.0
        mix = nt.nodes.new("ShaderNodeMath")
        mix.operation = "MULTIPLY_ADD"
        mix.inputs[1].default_value = WOOD_RING_W
        nt.links.new(wave.outputs["Fac"], mix.inputs[0])
        fm = nt.nodes.new("ShaderNodeMath")
        fm.operation = "MULTIPLY"
        fm.inputs[1].default_value = WOOD_FIBER_W
        nt.links.new(fine.outputs["Fac"], fm.inputs[0])
        nt.links.new(fm.outputs[0], mix.inputs[2])
        g = nt.nodes.new("ShaderNodeMapRange")
        g.inputs["To Min"].default_value = 1.0 - WOOD_CONTRAST
        g.inputs["To Max"].default_value = 1.0
        nt.links.new(mix.outputs[0], g.inputs["Value"])
        mul2 = nt.nodes.new("ShaderNodeVectorMath")
        mul2.operation = "SCALE"
        nt.links.new(color_out, mul2.inputs[0])
        nt.links.new(g.outputs[0], mul2.inputs["Scale"])
        color_out = mul2.outputs[0]
        # 결 따라 거칠기 살짝 변화 (진한 결이 더 거칠다)
        rr = nt.nodes.new("ShaderNodeMapRange")
        rr.inputs["To Min"].default_value = MAT_ROUGH + 0.08
        rr.inputs["To Max"].default_value = MAT_ROUGH - 0.06
        nt.links.new(mix.outputs[0], rr.inputs["Value"])
        nt.links.new(rr.outputs[0], bsdf.inputs["Roughness"])
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = WOOD_BUMP
        bump.inputs["Distance"].default_value = 0.002
        nt.links.new(mix.outputs[0], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
        if "Subsurface Weight" in bsdf.inputs:
            bsdf.inputs["Subsurface Weight"].default_value = 0.0
    nt.links.new(color_out, bsdf.inputs["Base Color"])
    m["_looked"] = True


def look_dev(sc):
    """CLAUDE.md 12장: 따뜻한 오후 햇빛 + 하늘색 앰비언트."""
    for m in bpy.data.materials:
        _upgrade_material(m)
    g = bpy.data.materials.get("ground")
    if g:
        g.use_nodes = True
        b = next(n for n in g.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        b.inputs["Base Color"].default_value = (0.20, 0.27, 0.11, 1)
        b.inputs["Roughness"].default_value = 0.9
    sun = bpy.data.objects.get("sun")
    if sun:
        sun.data.energy = 3.2
        sun.data.color = (1.0, 0.88, 0.72)
        sun.data.angle = 0.12
        sun.rotation_euler = (0.95, 0.15, 0.65)
    w = sc.world
    w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.55, 0.70, 0.95, 1)
    bg.inputs["Strength"].default_value = 0.55
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass


def main(src, out, engine="WORKBENCH", frame=None):
    view_plot.main(src)
    bpy.context.view_layer.update()
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Plane"]
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    if frame:  # 부지 격자 기준 고정 구도 (전/후 비교용): frame = "W x D" 칸, 높이 6 m 가정
        from grid import GRID_X_M
        if "," in frame:  # "x0,y0,x1,y1,높이m" 칸 범위 클로즈업
            x0c, y0c, x1c, y1c, hz = (float(v) for v in frame.split(","))
            lo = Vector((x0c * GRID_X_M, y0c * GRID_X_M, 0)); hi = Vector((x1c * GRID_X_M, y1c * GRID_X_M, hz))
        else:
            fw, fd = (int(v) for v in frame.lower().split("x"))
            lo = Vector((0, 0, 0)); hi = Vector((fw * GRID_X_M, fd * GRID_X_M, 6.0))
    center = (lo + hi) / 2
    radius = (hi - lo).length / 2
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    bpy.context.scene.collection.objects.link(cam)
    d = radius / math.tan(math.radians(39.6 / 2)) * 1.15
    direction = Vector((-0.75, -1.0, 0.62)).normalized()
    cam.location = center + direction * d
    cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.resolution_x = sc.render.resolution_y = 768
    sc.render.filepath = out
    eng = {"EEVEE": "BLENDER_EEVEE", "WORKBENCH": "BLENDER_WORKBENCH", "CYCLES": "CYCLES"}[engine]
    sc.render.engine = eng
    if eng == "BLENDER_WORKBENCH":
        sh = sc.display.shading
        sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_shadows = True; sh.show_cavity = True
    if eng == "CYCLES":
        sc.cycles.device = "CPU"
        sc.cycles.samples = SAMPLES
        sc.cycles.use_denoising = True
        sc.cycles.max_bounces = 4
        look_dev(sc)
    world = sc.world or bpy.data.worlds.new("w")
    sc.world = world
    world.color = (0.62, 0.75, 0.9)
    bpy.ops.render.render(write_still=True)
    print(f"[render_preview] {out}")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(a[0], a[1], a[2] if len(a) > 2 else "WORKBENCH", a[3] if len(a) > 3 else None)
