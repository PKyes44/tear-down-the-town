"""5곳 마을 배치 초안 (2026-12-22 사용자: "건물을 5개쯤으로 줄이고 싶어").

가정 조합(코디네이터 추천, 사용자 확정 전): 부지 1 마구간, 2 목공소, 4 잡화점, 11 풍차, 12 교회.
2026-12-22 사용자: 잡화점 빼고 2층 돌집(사진 레퍼런스) 추가 → 부지 4 자리·3,892블록 그대로, 이름만 "2층 돌집". 잡화점 작업물은 claude/plot-4-general-store 에 보관.
12곳 배치(layout.py)는 그대로 둔다. town.py 는 TDT_LAYOUT=layout_5 일 때 이 파일을 읽는다.
부지 번호·격자 크기·정면은 기존 그대로. 블록 수는 기존 데이터 그대로 (2026-12-22 사용자: 플레이 후 늘릴지 결정).
"""
from __future__ import annotations

import math

import layout as _L
from layout import GRID_X_M, MAP_HALF_M, MAX_WALK_M  # noqa: F401

SPAWN = (0.0, -40.0)
WORKSHOP = {"center": (0.0, -6.0), "size_m": (12.0, 10.0), "square_r_m": 9.0}
HILL = {"center": (4.0, 40.0), "radius_m": 22.0, "height_m": 2.0, "terrace_y": (18.0, 36.0), "terrace_m": 3.0}
RIVER = _L.RIVER
FORD = (0.5, 14.5)          # 부지 6(돌다리)이 없으므로 여기에 장식 돌다리 + 징검돌
DECOR_BRIDGE = True

PLOTS = [
    dict(n=1,  ring=1, name="마구간",         blocks=1168,  cells=(42, 38),   c=(-7.6, -21.0),  facing=90,  tool=None),
    dict(n=2,  ring=1, name="장작 헛간·목공소", blocks=1952,  cells=(54, 46),   c=(8.35, -21.0),  facing=270, tool="lever"),
    dict(n=4,  ring=1, name="2층 돌집",       blocks=3892,  cells=(72, 62),   c=(15.9, -7.15),  facing=270, tool="mallet"),
    dict(n=11, ring=2, name="풍차",           blocks=3892,  cells=(60, 60),   c=(-14.0, 26.0),  facing=90,  tool=None),
    dict(n=12, ring=2, name="돌 교회·종탑",     blocks=14603, cells=(110, 150), c=(6.0, 37.0),    facing=180, tool=None),
]

WALL1 = {"pts": [(-5.5, 52.5), (17.5, 52.5), (17.5, 23.0)], "gap": None, "height_m": 1.2}
RUBBLE = []

ROADS = {
    "main": dict(width_m=3.6, pts=[SPAWN, (2.0, -34), (-0.6, -29), (-0.4, -24), (0.4, -19), (0, -12)]),
    "north": dict(width_m=3.0, pts=[(0, -1), (0.6, 4), (0.5, 9.5), FORD, (0.4, 19.5), (0, 21.0)]),
    "hill_row": dict(width_m=2.4, pts=[(-6.4, 21.4), (0, 21.0), (8, 21.4), (16, 21.0)]),
    "windmill": dict(width_m=2.0, pts=[(-6.4, 21.4), (-6.4, 29.0)]),
    "ring_s": dict(width_m=2.4, pts=[(-9, -13.5), (-3, -14.5), (3, -14.5), (9, -13.5)]),
    "east": dict(width_m=2.4, pts=[(6, -0.2), (22.8, 0.6), (22.8, -14.5), (17, -16.5)]),
}
CAMS = {"first": dict(pos=(0.7, -37.5, 1.6), target=(-1, 12, 5), lens=24),
        "top": dict(pos=(2, 8, 200), target=(2, 8, 0), lens=0)}
LANES = ("main", "north", "ring_s", "east", "hill_row")

# layout.py 의 함수들을 이 배치로 다시 묶는다.
plot_size_m = _L.plot_size_m
plot_rect = _L.plot_rect
sign_pos = _L.sign_pos
river_y = _L.river_y


def ground_z(x, y):
    hx, hy = HILL["center"]
    r = math.hypot(x - hx, y - hy) / HILL["radius_m"]
    bump = HILL["height_m"] * (0.5 + 0.5 * math.cos(math.pi * min(r, 1.0)))
    y0, y1 = HILL["terrace_y"]
    t = min(max((y - y0) / (y1 - y0), 0.0), 1.0)
    return HILL["terrace_m"] * t * t * (3 - 2 * t) + bump


def nearest_road_point(x, y):
    best, bp = 1e9, (x, y)
    for r in ROADS.values():
        for (ax_, ay), (bx, by) in zip(r["pts"], r["pts"][1:]):
            vx, vy = bx - ax_, by - ay
            t = max(0.0, min(1.0, ((x - ax_) * vx + (y - ay) * vy) / (vx * vx + vy * vy)))
            px, py = ax_ + vx * t, ay + vy * t
            if math.hypot(px - x, py - y) < best:
                best, bp = math.hypot(px - x, py - y), (px, py)
    return bp


def checks():
    saved = {k: getattr(_L, k) for k in ("PLOTS", "ROADS", "WORKSHOP", "HILL", "RIVER")}
    try:
        for k in saved:
            setattr(_L, k, globals()[k])
        errs = _L.checks()
    finally:
        for k, v in saved.items():
            setattr(_L, k, v)
    return [e for e in errs if not e.startswith("부지 6")]


if __name__ == "__main__":
    for p in PLOTS:
        sx, sy = sign_pos(p)
        d = math.hypot(sx - WORKSHOP["center"][0], sy - WORKSHOP["center"][1])
        print(f"{p['n']:>2} {p['name']:<10} {p['blocks']:>6} 블록  작업장→표지판 {d:.1f} m  지면 {ground_z(*p['c']):.1f} m")
    print("합계", sum(p["blocks"] for p in PLOTS), "검사:", checks() or "통과")
