"""블록 JSON -> 768px 프리뷰 렌더 (정면 3/4). CLAUDE.md 9장 작업 루프용.

  blender -b --python blender/render_preview.py -- <json> <out.png> [engine]
engine: WORKBENCH (기본, GPU 없이 동작) | EEVEE (GPU 필요) | CYCLES (CPU 가능, 느림)
"""
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import view_plot  # noqa: E402


def main(src, out, engine="WORKBENCH"):
    view_plot.main(src)
    objs = [o for o in bpy.data.objects if o.type == "MESH" and o.name != "Plane"]
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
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
        sc.cycles.samples = 32
    world = sc.world or bpy.data.worlds.new("w")
    sc.world = world
    world.color = (0.62, 0.75, 0.9)
    bpy.ops.render.render(write_still=True)
    print(f"[render_preview] {out}")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(a[0], a[1], a[2] if len(a) > 2 else "WORKBENCH")
