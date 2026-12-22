"""5곳 마을 배치(blender/town/layout_5.py) -> Godot 맵 engine/data/town_5.json.

  python -I tools/export_town_engine.py

- Blender 월드 (x 동, y 북, z 위) -> Godot (x, z, -y).
- 부지 로컬 격자 (0,0) 모서리 = export_plots.local_origin 과 같은 변환. 회전은 Godot +Y 축으로 (180 - facing)도.
- 지형: town.py terrain() 과 같은 언덕·계단 언덕·부지 패드·강 (잔물결 노이즈는 뺌) -> 1 m 격자 높이 + 길 마스크.
  강은 여울 징검돌(FORD)로만 건넌다: 강 가운데 보이지 않는 벽 + 징검돌 상자.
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
HALF = 85          # 지형 격자 범위 ±85 m (맵 ±60 + 외곽 숲 둑, town.py build_terrain 과 같음)
BOUND = 61.0       # 걸어 다닐 수 있는 범위 (보이지 않는 울타리)


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def seg_dist(px, py, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * vx + (py - a[1]) * vy) / (vx * vx + vy * vy + 1e-9)))
    return math.hypot(px - a[0] - vx * t, py - a[1] - vy * t)


def poly_dist(px, py, pts):
    return min(seg_dist(px, py, a, b) for a, b in zip(pts, pts[1:]))


def pad_z(p):
    """부지 바닥 높이 = 정면(표지판) 쪽 지면. layout_5 는 부지 가운데 높이를 쓰는데, 교회는 가운데 4.9 m / 정면 0.4 m 라
    정면에 4 m 넘는 둑이 생겨 강 건너 길에서 못 오른다 (2026-12-22 엔진 걷기 테스트). 뒤쪽은 언덕이 덮는다."""
    return round(L.ground_z(*L.sign_pos(p)), 3)


PADS = [(L.plot_rect(p), pad_z(p)) for p in L.PLOTS]
SPURS = [(L.sign_pos(p), L.nearest_road_point(*L.sign_pos(p))) for p in L.PLOTS]


def terrain_z(x, y):
    """town.py terrain() 의 높이 (노이즈 없음). 엔진용 보정 두 가지:
    부지 사각형 안은 그 부지 높이 그대로 (교회 패드 둑이 풍차 부지를 들어 올리던 것),
    강둑 깎기는 부지에서 2.5 m 안에서 줄어든다 (풍차 앞이 강둑으로 꺼지던 것). 물길(강폭)은 그대로."""
    z = L.ground_z(x, y)
    edge = max(abs(x), abs(y)) - L.MAP_HALF_M
    if edge > 0:
        z += smooth(edge / 25) * 2.5
    near = []
    for (x0, y0, x1, y1), pz in PADS:
        d = math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))
        if d == 0:
            return pz
        near.append((d, pz))
    near.sort(reverse=True)          # 가까운 부지가 마지막에 덮는다
    for d, pz in near:
        blend = 3.5 + 2.0 * abs(pz - L.ground_z(x, y))
        if d < blend:
            t = smooth(d / blend)
            z = pz * (1 - t) + z * t
    dpad = near[-1][0]
    rd = poly_dist(x, y, L.RIVER["centerline"])
    hw = L.RIVER["width_m"] / 2
    if rd < hw + 4:
        bank = min(z, L.RIVER["bank_m"]) if rd > hw else L.RIVER["bank_m"]
        if rd < hw:
            zr = L.RIVER["bed_m"] + (L.RIVER["bank_m"] - L.RIVER["bed_m"]) * smooth(rd / hw) ** 2
            k = 1.0
        else:
            zr = bank * (1 - smooth((rd - hw) / 4)) + z * smooth((rd - hw) / 4)
            k = smooth(dpad / 2.5)
        z = z * (1 - k) + zr * k
    return z


def road_mask(x, y):
    d = 1e9
    for r in L.ROADS.values():
        d = min(d, poly_dist(x, y, r["pts"]) - r["width_m"] / 2)
    for a, b in SPURS:
        d = min(d, seg_dist(x, y, a, b) - 1.0)
    wx, wy = L.WORKSHOP["center"]
    d = min(d, math.hypot(x - wx, y - wy) - L.WORKSHOP["square_r_m"])
    return 1.0 - smooth((d + 0.3) / 0.8)


def _hash(i, j, k):
    h = (i * 374761393 + j * 668265263 + k * 2147483647) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, k=0):
    """값 노이즈 -1..1 (Blender noise.noise 대신, 결정적)."""
    i, j = math.floor(x), math.floor(y)
    fx, fy = smooth(x - i), smooth(y - j)
    a = _hash(i, j, k) + (_hash(i + 1, j, k) - _hash(i, j, k)) * fx
    b = _hash(i, j + 1, k) + (_hash(i + 1, j + 1, k) - _hash(i, j + 1, k)) * fx
    return (a + (b - a) * fy) * 2 - 1


def village_dist(x, y):
    wx, wy = L.WORKSHOP["center"]
    d = math.hypot(x - wx, y - wy) - L.WORKSHOP["square_r_m"]
    for (x0, y0, x1, y1), _ in PADS:
        d = min(d, math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)))
    return d


def forest_density(x, y):
    """town.py veg_density 의 forest 값 (맵 가장자리 + 마을에서 먼 곳, 길·강·시작 빈터는 비움)."""
    rd = 1e9
    for r in L.ROADS.values():
        rd = min(rd, poly_dist(x, y, r["pts"]) - r["width_m"] / 2)
    rv = poly_dist(x, y, L.RIVER["centerline"]) - L.RIVER["width_m"] / 2
    edge = max(abs(x), abs(y)) - L.MAP_HALF_M
    f = max(smooth((edge - 1.0) / 5.0), smooth((village_dist(x, y) - 9.0) / 6.0)) * smooth((rd - 2.0) / 2.0) * smooth((rv - 1.5) / 2.0)
    if abs(x - L.SPAWN[0]) < 6 and L.SPAWN[1] - 4 < y < L.SPAWN[1] + 6:
        f = 0.0
    return f


def outskirts():
    """외곽: 숲 나무 (지형 위), 마을 안 나무 몇 그루, 바깥 산 고리 (town.py build_terrain/build_town_plants 와 같은 규칙)."""
    import random
    rnd = random.Random(7)
    trees = []   # [x, ground_y, z, kind(0 가문비 / 1 활엽 / 2 단풍 / 3 마른 나무), scale, yaw]
    # 숲: 2.6 m 격자 + 흔들기, 밀도 = forest (town.py 0.11/m² 보다 성기게 → 엔진 예산)
    step = 2.6
    v = -HALF + 1.0
    while v < HALF - 1.0:
        u = -HALF + 1.0
        while u < HALF - 1.0:
            x, y = u + rnd.uniform(-1.0, 1.0), v + rnd.uniform(-1.0, 1.0)
            f = forest_density(x, y)
            if f > 0.05 and rnd.random() < f * 0.85:
                k = rnd.choices([0, 1, 2], [0.62, 0.28, 0.10])[0]
                trees.append([round(x, 2), round(terrain_z(x, y) - 0.1, 2), round(-y, 2), k,
                              round(rnd.uniform(0.9, 1.5) * (1.0 + 0.25 * f), 2), round(rnd.uniform(0, 6.28), 2)])
            u += step
        v += step
    # 마을 안 나무 (폐허 상태: 가문비·활엽·마른 나무, 부지·길·강에서 3 m 떨어짐)
    placed, tries = 0, 0
    while placed < 22 and tries < 6000:
        tries += 1
        x, y = rnd.uniform(-50, 50), rnd.uniform(-40, 60)
        if village_dist(x, y) > 8 or village_dist(x, y) < 3.0 or forest_density(x, y) > 0.05:
            continue
        rd = min(poly_dist(x, y, r["pts"]) - r["width_m"] / 2 for r in L.ROADS.values())
        if rd < 2.5 or poly_dist(x, y, L.RIVER["centerline"]) < L.RIVER["width_m"] / 2 + 2.0:
            continue
        if any(math.hypot(x - t[0], y + t[2]) < 3.0 for t in trees[-placed:] if placed):
            continue
        k = rnd.choices([0, 1, 3], [0.42, 0.36, 0.22])[0]
        trees.append([round(x, 2), round(terrain_z(x, y) - 0.1, 2), round(-y, 2), k,
                      round(rnd.uniform(0.85, 1.2), 2), round(rnd.uniform(0, 6.28), 2)])
        placed += 1
    # 바깥 산 고리 (반지름 85 m -> 약 2.4 km)
    R = [HALF * 1.12 ** k for k in range(30)]
    A = 120
    sky = (0.62, 0.68, 0.74)
    mz, mcol = [], []
    mtrees = []
    for k, r in enumerate(R):
        for a in range(A):
            t = a / A * math.tau
            x, y = r * math.cos(t), r * math.sin(t)
            n = 0.5 + 0.5 * vnoise(math.cos(t) * 2.2 + 10, math.sin(t) * 2.2 + r * 0.004, 1)
            n2 = 0.5 + 0.5 * vnoise(math.cos(t) * 5.0 + 20, math.sin(t) * 5.0 + r * 0.002, 2)
            z = 4 + smooth((r - 90) / 170) * (30 + 55 * n) + smooth((r - 380) / 500) * (140 + 260 * n2 * n)
            if k == 0:
                z = terrain_z(max(-HALF, min(HALF, x)), max(-HALF, min(HALF, y)))
            fo = [0.48 + (0.30 - 0.48) * smooth((n - 0.35) / 0.25), 0.38 + (0.33 - 0.38) * smooth((n - 0.35) / 0.25),
                  0.24 + (0.20 - 0.24) * smooth((n - 0.35) / 0.25)]
            col = [c + (0.5 - c) * smooth((z - 120) / 80) for c in fo]
            col = [c + (w - c) * smooth((z - 230) / 50) for c, w in zip(col, (0.92, 0.93, 0.95))]
            col = [c + (s_ - c) * smooth((r - 150) / 1400) * 0.75 for c, s_ in zip(col, sky)]
            mz.append(round(z, 2))
            mcol.extend(round(c, 3) for c in col)
            # 산비탈 숲 (가까운 고리만, 나무는 엔진에서 고리 위에 세운다)
            if 0 < k and r < 420 and z < 115 and rnd.random() < 0.55 * smooth((0.5 + 0.5 * vnoise(x * 0.01 + 5, y * 0.01, 4) - 0.25) / 0.2):
                for _ in range(3 if r < 200 else 2):
                    tt = t + rnd.uniform(-0.5, 0.5) * math.tau / A
                    rr = r * rnd.uniform(0.97, 1.06)
                    mtrees.append([round(rr * math.cos(tt), 1), round(z - 0.4, 1), round(-rr * math.sin(tt), 1),
                                   rnd.choices([0, 2], [0.8, 0.2])[0], round(rnd.uniform(1.3, 2.2) * (1 + r / 300), 2),
                                   round(rnd.uniform(0, 6.28), 2)])
    return trees, {"R": [round(r, 2) for r in R], "A": A, "z": mz, "col": mcol, "trees": mtrees}


def terrain():
    n = 2 * HALF + 1
    h, road, forest = [], [], []
    # Godot 격자: 행 = Godot z (= -y) 가 -HALF..HALF, 열 = x. HeightMapShape3D 와 같은 순서.
    for j in range(n):
        gz = -HALF + j
        for i in range(n):
            x, y = -HALF + i, -gz
            h.append(round(terrain_z(x, y), 3))
            road.append(round(road_mask(x, y), 2))
            forest.append(round(forest_density(x, y), 2))
    fx, fy = L.FORD
    stones = []
    for k in range(-5, 6):  # town.py 와 같은 줄 (0.8 m 간격), 윗면은 둑과 이어지게
        sy = fy + k * 0.8
        top = max(terrain_z(fx, sy) + 0.06, L.RIVER["bank_m"] - 0.12)
        stones.append({"c": [fx, -sy], "top": round(top, 3), "size": [0.75, 0.78]})
    # 강 가운데 벽 (여울 ±1.7 m 비움, 엔진이 벽 길이를 양끝 0.5 m 늘림). Godot (x, z) 선분
    walls = []
    pts = L.RIVER["centerline"]
    g = 1.7
    for a, b in zip(pts, pts[1:]):
        lerp = lambda t, a=a, b=b: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        tx = lambda x, a=a, b=b: (x - a[0]) / (b[0] - a[0])
        segs = []
        if b[0] <= fx - g or a[0] >= fx + g:
            segs = [(a, b)]
        else:
            if a[0] < fx - g:
                segs.append((a, lerp(tx(fx - g))))
            if b[0] > fx + g:
                segs.append((lerp(tx(fx + g)), b))
        for p0, p1 in segs:
            walls.append([[round(p0[0], 3), round(-p0[1], 3)], [round(p1[0], 3), round(-p1[1], 3)]])
    trees, mountains = outskirts()
    print(f"  외곽: 숲·마을 나무 {len(trees)}그루, 산비탈 나무 {len(mountains['trees'])}그루")
    return {"half_m": HALF, "step_m": 1.0, "size": n, "height": h, "road": road, "forest": forest,
            "bound_m": BOUND, "trees": trees, "mountains": mountains,
            "water_y": -0.9, "stones": stones, "river_walls": walls}


# 빠진 부지 (2026-12-22 사용자: 잡화점 빼고 2층 돌집으로 교체 예정). 데이터는 보관.
EXCLUDE: set = set()   # 빠진 부지 번호 (데이터는 보관)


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
                       "origin_m": [round(ox, 3), pad_z(p), round(-oy, 3)],
                       "rot_y_deg": (180 - p["facing"]) % 360, "aged": True})
        print(f"  부지 {p['n']} {p['name']}: origin {fields[-1]['origin_m']} rot {fields[-1]['rot_y_deg']}")
    wx, wy = L.WORKSHOP["center"]
    sx, sy = L.SPAWN
    tdst = ROOT / "engine/data/terrain_5.json"
    tdst.write_text(json.dumps(terrain(), separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"  -> {tdst.relative_to(ROOT)}")
    out = {"_note": "tools/export_town_engine.py 가 layout_5.py 에서 생성. 지형 = terrain_5.json.",
           "terrain": "res://data/terrain_5.json",
           "ground_size_m": [2 * L.MAP_HALF_M, 2 * L.MAP_HALF_M],
           "player_spawn_m": [sx, round(terrain_z(sx, sy), 3) + 0.05, -sy + 0.0],
           "workshop_m": [wx, round(terrain_z(wx, wy), 3), -wy],
           "fields": fields}
    dst = ROOT / "engine/data/town_5.json"
    dst.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  -> {dst.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
