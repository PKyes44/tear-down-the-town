"""마을 전체 배치 데이터 (B3 스펙 초안, 2026-12-18). bpy 없이 import 된다.

좌표: 미터, x = 동(+), y = 북(+), z = 높이. 맵 -60..60.
부지 크기는 격자 칸(0.19 m) 정수, 짝수. 위치는 부지 중심.
facing = 건물 정면(문·표지판)이 보는 방향 (도, 0 = 북, 90 = 동).
town.py 와 tools/town_sketch.py 가 이 파일만 읽는다. 숫자는 여기서만 고친다.
"""
from __future__ import annotations

import math

GRID_X_M = 0.19
MAP_HALF_M = 60.0
MAX_WALK_M = 60.0          # CLAUDE.md 4장: 작업장~부지 최대 60 m

SPAWN = (0.0, -56.0)
WORKSHOP = {"center": (0.0, -12.0), "size_m": (12.0, 10.0), "square_r_m": 10.0}

# 지형: 평지(아랫마을 0 m) + 강변 둔치(-0.4 m) + 북쪽 언덕 1개
HILL = {"center": (0.0, 46.0), "radius_m": 34.0, "height_m": 2.5,   # 교회 꼭대기 혹
        "terrace_y": (22.0, 48.0), "terrace_m": 3.5}                    # 강 건너 북쪽으로 완만히 오르는 비탈
RIVER = {
    "centerline": [(-62, 17), (-40, 13), (-15, 15), (5, 17), (25, 20), (45, 18), (62, 14)],
    "width_m": 7.0, "bed_m": -1.6, "bank_m": -0.4,
}
FORD = (-4.0, 15.6)        # 징검다리 여울 (잔해 R2 가 막음)

# 부지 12곳: 이름, 겹, 블록 수(3장 곡선), 칸 크기, 중심, 정면, 해금 공구
PLOTS = [
    # --- 겹 1 아랫마을 (높이 0) ---
    dict(n=1,  ring=1, name="마구간",        blocks=1168,  cells=(42, 38),   c=(-17, -30), facing=90,  tool=None),
    dict(n=2,  ring=1, name="장작 헛간·목공소", blocks=1952,  cells=(54, 46),   c=(18, -31),  facing=270, tool="lever"),
    dict(n=3,  ring=1, name="빵집",          blocks=2440,  cells=(58, 52),   c=(-24, -9),  facing=90,  tool="cart"),
    dict(n=4,  ring=1, name="잡화점",        blocks=3892,  cells=(72, 62),   c=(24, -6),   facing=270, tool="mallet"),
    # --- 겹 2 강변 (남쪽 둑) ---
    dict(n=5,  ring=2, name="물레방앗간",     blocks=3404,  cells=(64, 56),   c=(-44, 1),   facing=90,  tool=None),
    dict(n=6,  ring=2, name="지붕 덮인 다리",  blocks=4868,  cells=(34, 74),   c=(16, 19),   facing=180, tool="scaffold"),
    dict(n=7,  ring=2, name="여관",          blocks=5840,  cells=(88, 76),   c=(42, 3),    facing=270, tool="conveyor"),
    dict(n=8,  ring=2, name="빨래터·배 창고",  blocks=4380,  cells=(80, 44),   c=(-17, 4),   facing=180, tool=None),
    # --- 겹 3 언덕 (강 건너 북쪽) ---
    dict(n=9,  ring=3, name="학교",          blocks=7784,  cells=(100, 88),  c=(-31, 35),  facing=180, tool="workbench"),
    dict(n=10, ring=3, name="온실·화원",      blocks=8760,  cells=(112, 96),  c=(33, 35),   facing=180, tool="mold"),
    dict(n=11, ring=3, name="풍차",          blocks=3892,  cells=(60, 60),   c=(-50, 28),  facing=90,  tool=None),
    dict(n=12, ring=3, name="돌 교회·종탑",    blocks=14603, cells=(110, 150), c=(0, 41),    facing=180, tool=None),
]

# 겹 1 경계(y≈+1)는 돌담·산울타리로 막고 R1 자리만 비운다. 겹 3 은 강이 막고
# 여울(R2)과 무너진 다리(부지 6, 완성 전엔 건널 수 없음)만 건넌다.
WALL1 = {  # 겹 1 경계 돌담 (gap = R1 자리)
    "pts": [(-60, -8), (-36, -8), (-33, -2), (-8, -2), (-4.5, 0.5), (0.5, 0.5), (2, 1.8),
            (32, 1.8), (32, -9), (60, -9)],
    "gap": ((-4.5, 0.5), (0.5, 0.5)),
    "height_m": 1.2,
}
# 길막 잔해: 다음 겹으로 가는 유일한 길목. 앞 겹 전부 완성 후 풀림(제안)
RUBBLE = [
    dict(id="rubble_r1", at=(-2, 0.5),     blocks=180, opens_ring=2, unlock_after=[1, 2, 3, 4]),
    dict(id="rubble_r2", at=FORD,       blocks=260, opens_ring=3, unlock_after=[5, 6, 7, 8]),
]

# 길: 흙길 폭 3.6 m (본길), 2.0 m (부지 진입로). 꼭짓점은 구불구불하게 잡은 폴리라인.
ROADS = {
    "main": dict(width_m=3.6, pts=[SPAWN, (2, -46), (-1, -36), (0, -24), (0, -12), (-1, -2), (-4, 8),
                                    FORD, (-6, 24), (-2, 30), (0, 33)]),
    "bridge": dict(width_m=2.4, pts=[(8, 3), (14, 6), (16, 12), (16, 26), (12, 30), (0, 33)]),
    "square_w": dict(width_m=2.4, pts=[(-8, -13), (-17, -9)]),
    "square_e": dict(width_m=2.4, pts=[(8, -12), (17, -6)]),
    "east_bank": dict(width_m=2.4, pts=[(-3, 6), (8, 3), (26, 4), (34, 3)]),
    "west_bank": dict(width_m=2.4, pts=[(-4, 8), (-12, 2), (-24, 0), (-34, 4)]),
    "hill_w": dict(width_m=2.4, pts=[(-6, 24), (-16, 27), (-22, 32), (-42, 25)]),
    "hill_e": dict(width_m=2.4, pts=[(0, 33), (14, 31), (24, 33)]),
}


def plot_size_m(p: dict) -> tuple[float, float]:
    w, d = p["cells"]
    return (w * GRID_X_M, d * GRID_X_M)


def plot_rect(p: dict) -> tuple[float, float, float, float]:
    """축 정렬 사각형 (x0, y0, x1, y1). 정면이 동/서이면 w,d 를 돌린다."""
    w, d = plot_size_m(p)
    if p["facing"] in (90, 270):
        w, d = d, w
    cx, cy = p["c"]
    return (cx - w / 2, cy - d / 2, cx + w / 2, cy + d / 2)


def sign_pos(p: dict) -> tuple[float, float]:
    """부지 정면 가장자리 바깥 1 m 의 표지판 위치."""
    x0, y0, x1, y1 = plot_rect(p)
    cx, cy = p["c"]
    a = math.radians(p["facing"])
    dx, dy = math.sin(a), math.cos(a)
    hx, hy = (x1 - x0) / 2, (y1 - y0) / 2
    t = min(hx / abs(dx) if abs(dx) > 1e-6 else 1e9, hy / abs(dy) if abs(dy) > 1e-6 else 1e9)
    return (cx + dx * (t + 1.0), cy + dy * (t + 1.0))


def ground_z(x: float, y: float) -> float:
    hx, hy = HILL["center"]
    r = math.hypot(x - hx, y - hy) / HILL["radius_m"]
    bump = HILL["height_m"] * (0.5 + 0.5 * math.cos(math.pi * min(r, 1.0)))
    y0, y1 = HILL["terrace_y"]
    t = min(max((y - y0) / (y1 - y0), 0.0), 1.0)
    return HILL["terrace_m"] * t * t * (3 - 2 * t) + bump


def river_y(x: float) -> float:
    pts = RIVER["centerline"]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]


def nearest_road_point(x: float, y: float) -> tuple[float, float]:
    """부지 진입로 시작점: 본길·갈림길 위 가장 가까운 점."""
    best, bp = 1e9, (x, y)
    for r in ROADS.values():
        for (ax_, ay), (bx, by) in zip(r["pts"], r["pts"][1:]):
            vx, vy = bx - ax_, by - ay
            t = max(0.0, min(1.0, ((x - ax_) * vx + (y - ay) * vy) / (vx * vx + vy * vy)))
            px, py = ax_ + vx * t, ay + vy * t
            dd = math.hypot(px - x, py - y)
            if dd < best:
                best, bp = dd, (px, py)
    return bp


def checks() -> list[str]:
    """겹침·맵 밖·거리 검사. 문제 문자열 목록 (빈 목록 = 통과)."""
    errs = []
    rects = {p["n"]: plot_rect(p) for p in PLOTS}
    for p in PLOTS:
        x0, y0, x1, y1 = rects[p["n"]]
        if min(x0, y0) < -MAP_HALF_M or max(x1, y1) > MAP_HALF_M:
            errs.append(f"부지 {p['n']} 맵 밖")
        sx, sy = sign_pos(p)
        dist = math.hypot(sx - WORKSHOP["center"][0], sy - WORKSHOP["center"][1])
        if dist > MAX_WALK_M:
            errs.append(f"부지 {p['n']} 표지판 거리 {dist:.1f} m > {MAX_WALK_M}")
        if p["n"] != 6:   # 6 = 강을 건너는 다리 부지
            half = RIVER["width_m"] / 2 + 1.0
            for k in range(41):
                x = x0 + (x1 - x0) * k / 40
                ry = river_y(x)
                if y0 - half < ry < y1 + half:
                    errs.append(f"부지 {p['n']} 강과 1 m 안쪽")
                    break
    ns = sorted(rects)
    for i, a in enumerate(ns):
        for b in ns[i + 1:]:
            A, B = rects[a], rects[b]
            gap = max(B[0] - A[2], A[0] - B[2], B[1] - A[3], A[1] - B[3])
            if gap < 2.0:
                errs.append(f"부지 {a}·{b} 간격 {gap:.1f} m < 2")
    return errs


if __name__ == "__main__":
    total = sum(p["blocks"] for p in PLOTS)
    print(f"부지 합계 {total} 블록")
    for p in PLOTS:
        w, d = plot_size_m(p)
        sx, sy = sign_pos(p)
        dist = math.hypot(sx - WORKSHOP["center"][0], sy - WORKSHOP["center"][1])
        print(f"{p['n']:>2} 겹{p['ring']} {p['name']:<10} {p['blocks']:>6} 블록 "
              f"{p['cells'][0]}x{p['cells'][1]}칸 = {w:.1f}x{d:.1f} m  "
              f"지면 {ground_z(*p['c']):.1f} m  작업장→표지판 {dist:.1f} m")
    print("검사:", checks() or "통과")
