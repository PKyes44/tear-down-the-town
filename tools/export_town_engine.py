"""5곳 마을 배치(blender/town/layout_5.py) -> Godot 맵 engine/data/town_5.json.

  python -I tools/export_town_engine.py

- Blender 월드 (x 동, y 북, z 위) -> Godot (x, z, -y).
- 부지 로컬 격자 (0,0) 모서리 = export_plots.local_origin 과 같은 변환. 회전은 Godot +Y 축으로 (180 - facing)도.
- 프로토타입은 평지 (언덕·강 높이 없음). 수평 거리는 layout_5 그대로라 걷는 시간은 실제 배치 기준.
- 데이터(export/plots/plot_<n>/old.json + new_A.json)가 있는 부지만 넣는다.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender" / "town"))
import layout_5 as L  # noqa: E402

GX = L.GRID_X_M
# 빠진 부지 (2026-12-22 사용자: 잡화점 빼고 2층 돌집으로 교체 예정). 데이터는 보관.
EXCLUDE = {4}


def local_origin(p):
    w, d = p["cells"]
    th = math.radians(180 - p["facing"])
    x, y = -w / 2 * GX, -d / 2 * GX
    c, s = math.cos(th), math.sin(th)
    return p["c"][0] + c * x - s * y, p["c"][1] + s * x + c * y


def main() -> None:
    fields = []
    for p in L.PLOTS:
        if p["n"] in EXCLUDE:
            print(f"  부지 {p['n']} {p['name']}: 제외")
            continue
        d = ROOT / "export/plots" / f"plot_{p['n']}"
        if not ((d / "old.json").exists() and (d / "new_A.json").exists()):
            print(f"  부지 {p['n']} {p['name']}: 데이터 없음 -> 건너뜀")
            continue
        ox, oy = local_origin(p)
        fields.append({"id": f"plot_{p['n']}", "name": p["name"],
                       "data": f"res://data/plots/plot_{p['n']}/old.json",
                       "origin_m": [round(ox, 3), 0.0, round(-oy, 3)],
                       "rot_y_deg": (180 - p["facing"]) % 360, "aged": True})
        print(f"  부지 {p['n']} {p['name']}: origin {fields[-1]['origin_m']} rot {fields[-1]['rot_y_deg']}")
    wx, wy = L.WORKSHOP["center"]
    sx, sy = L.SPAWN
    out = {"_note": "tools/export_town_engine.py 가 layout_5.py 에서 생성. 평지 프로토타입 (언덕·강 없음).",
           "ground_size_m": [2 * L.MAP_HALF_M, 2 * L.MAP_HALF_M],
           "player_spawn_m": [sx, 0.05, -sy + 0.0],
           "workshop_m": [wx, 0.0, -wy],
           "fields": fields}
    dst = ROOT / "engine/data/town_5.json"
    dst.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  -> {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
