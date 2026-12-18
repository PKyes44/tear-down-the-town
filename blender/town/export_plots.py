"""layout.py → export/plots/plot_<n>/plot.json (부지 2~12 뼈대, 부지 1은 배치 필드만 갱신) + export/town/town.json.

  python blender/town/export_plots.py
좌표: 미터, x 동 / y 북 / z 위 (Blender). Godot 은 (x, z, -y).
supply·variants 는 각 부지 세션에서 채운다 (CLAUDE.md 9장).
"""
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import layout as L  # noqa: E402

GX = L.GRID_X_M


def local_origin(p):
    """부지 로컬 칸 (0,0) 모서리의 월드 미터 (massing.Plot.world 와 같은 변환)."""
    w, d = p["cells"]
    th = math.radians(180 - p["facing"])
    x, y = -w / 2 * GX, -d / 2 * GX
    c, s = math.cos(th), math.sin(th)
    return (round(p["c"][0] + c * x - s * y, 3), round(p["c"][1] + s * x + c * y, 3))


def camera(p):
    """같은 구도 전/후 카메라: 정면 왼쪽 3/4, 눈높이보다 조금 높게."""
    w, d = (v * GX for v in p["cells"])
    a = math.radians(p["facing"])
    fx, fy = math.sin(a), math.cos(a)
    sx, sy = fy, -fx
    dist = max(w, d) * 1.05 + 4
    z0 = L.ground_z(*p["c"])
    pos = (p["c"][0] + fx * dist - sx * dist * 0.55, p["c"][1] + fy * dist - sy * dist * 0.55, z0 + max(3.0, dist * 0.35))
    tgt = (p["c"][0], p["c"][1], z0 + 2.0)
    dx, dy, dz = (tgt[i] - pos[i] for i in range(3))
    rot = (round(math.degrees(math.atan2(math.hypot(dx, dy), -dz)), 2), 0.0,
           round(math.degrees(math.atan2(dy, dx)) - 90, 2))
    return {"pos": [round(v, 2) for v in pos], "rot": list(rot), "target": [round(v, 2) for v in tgt], "fov": 50}


def main():
    wx, wy = L.WORKSHOP["center"]
    rows = []
    for p in L.PLOTS:
        out = ROOT / f"export/plots/plot_{p['n']}/plot.json"
        data = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {
            "plot": p["n"], "supply": {}, "variants": [], "self_sufficient_A": None}
        sx, sy = L.sign_pos(p)
        dist = math.hypot(sx - wx, sy - wy)
        data.update({
            "plot": p["n"], "ring": p["ring"], "name": p["name"], "target_blocks": p["blocks"],
            "footprint": list(p["cells"]), "grid_origin": list(local_origin(p)), "grid_origin_unit": "m",
            "center_m": list(p["c"]), "facing": p["facing"], "base_z_m": round(L.ground_z(*p["c"]), 3),
            "sign_m": [round(sx, 2), round(sy, 2)], "walk_from_workshop_m": round(dist, 1),
            "unlock_tool": p["tool"], "opens_path_to": [], "cam_before_after": camera(p),
        })
        data.pop("rubble", None)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        rows.append((p["n"], p["name"], dist))
    town = {
        "_note": "마을 전체 배치 (layout.py 에서 생성). 미터, x 동 / y 북 / z 위. Godot 변환 = (x, z, -y).",
        "map_half_m": L.MAP_HALF_M, "spawn_m": list(L.SPAWN), "workshop": L.WORKSHOP,
        "river": L.RIVER, "ford_m": list(L.FORD), "hill": L.HILL, "wall1": L.WALL1,
        "roads": {k: {"width_m": v["width_m"], "pts": [list(q) for q in v["pts"]]} for k, v in L.ROADS.items()},
        "plots": [{"plot": p["n"], "data": f"plots/plot_{p['n']}/plot.json"} for p in L.PLOTS],
        "rubble": [],
    }
    tp = ROOT / "export/town/town.json"
    tp.write_text(json.dumps(town, ensure_ascii=False, indent=1), encoding="utf-8")
    print("작업장 → 표지판 거리표")
    for n, name, d in rows:
        print(f"  {n:>2} {name:<10} {d:5.1f} m")
    print("max", max(r[2] for r in rows), "≤", L.MAX_WALK_M, "검사:", L.checks() or "통과")


if __name__ == "__main__":
    main()
