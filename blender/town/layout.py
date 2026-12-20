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

SPAWN = (0.0, -46.0)
# 2026-12-20 사용자 레퍼런스(빽빽한 숲 속 마을, 광장 둘레 다닥다닥) → 부지를 광장 둘레로 모음.
WORKSHOP = {"center": (0.0, -6.0), "size_m": (12.0, 10.0), "square_r_m": 9.0}

# 지형: 평지(아랫마을 0 m) + 강변 둔치(-0.4 m) + 강 건너 북쪽 언덕 (교회가 가장 높다)
HILL = {"center": (-15.0, 40.0), "radius_m": 26.0, "height_m": 2.0,   # 교회 꼭대기 혹
        "terrace_y": (18.0, 40.0), "terrace_m": 3.0}                    # 강 건너 북쪽으로 완만히 오르는 비탈
RIVER = {
    "centerline": [(-62, 12), (-40, 14.5), (-20, 15), (0, 14.5), (15, 14), (30, 12), (45, 9), (62, 6)],
    "width_m": 7.0, "bed_m": -1.6, "bank_m": -0.4,
}
FORD = (0.5, 14.5)         # 징검다리 여울 (다리는 부지 6 돌다리 하나)

# 부지 12곳: 이름, 겹, 블록 수(3장 곡선), 칸 크기, 중심, 정면, 해금 공구
# 정면(facing)은 부지 스레드와 같게 유지한다 (부지 데이터의 로컬 방향).
PLOTS = [
    # --- 겹 1 아랫마을: 광장 둘레 (높이 0) ---
    dict(n=1,  ring=1, name="마구간",        blocks=1168,  cells=(42, 38),   c=(-7.6, -21.0),  facing=90,  tool=None),
    dict(n=2,  ring=1, name="장작 헛간·목공소", blocks=1952,  cells=(54, 46),   c=(8.35, -21.0),  facing=270, tool="lever"),
    dict(n=3,  ring=1, name="빵집",          blocks=2440,  cells=(58, 52),   c=(-14.95, -7.0), facing=90,  tool="cart"),
    dict(n=4,  ring=1, name="잡화점",        blocks=3892,  cells=(72, 62),   c=(15.9, -7.15),  facing=270, tool="mallet"),
    # --- 겹 2 강변 (남쪽 둑 + 다리) ---
    dict(n=5,  ring=2, name="물레방앗간",     blocks=3404,  cells=(64, 56),   c=(-27.2, 2.6),   facing=90,  tool=None),
    dict(n=6,  ring=2, name="돌다리",  blocks=4868,  cells=(34, 74),   c=(6.25, 14.05),  facing=180, tool="scaffold"),
    dict(n=7,  ring=2, name="여관",          blocks=5840,  cells=(88, 76),   c=(31.0, -5.65),  facing=270, tool="conveyor"),
    dict(n=8,  ring=2, name="빨래터·배 창고",  blocks=4380,  cells=(80, 44),   c=(-9.4, 5.2),    facing=180, tool=None),
    # --- 겹 3 언덕 (강 건너 북쪽) ---
    dict(n=9,  ring=3, name="학교",          blocks=7784,  cells=(100, 88),  c=(6.5, 32.4),    facing=180, tool="workbench"),
    dict(n=10, ring=3, name="온실·화원",      blocks=8760,  cells=(112, 96),  c=(28.65, 31.1),  facing=180, tool="mold"),
    dict(n=11, ring=3, name="풍차",          blocks=3892,  cells=(60, 60),   c=(-34.4, 27.7),  facing=90,  tool=None),
    dict(n=12, ring=3, name="돌 교회·종탑",    blocks=14603, cells=(110, 150), c=(-15.6, 38.3),  facing=180, tool=None),
]

# 장식 돌담: 교회 마당 서·북쪽 둘레 (레퍼런스: 교회 뒤 돌담). gap 없음.
WALL1 = {
    "pts": [(-27.5, 22.5), (-27.5, 54.0), (-3.5, 54.0)],
    "gap": None,
    "height_m": 1.2,
}
RUBBLE = []   # 길막 잔해 없음 (2026-12-18 사용자 결정). 세 겹 모두 처음부터 열림.

# 길: 흙길 폭 3.6 m (본길), 2.4 m (골목). LANES = 완성 마을에서 돌 연석 달린 포장 골목이 되는 길. 꼭짓점은 구불구불하게 잡은 폴리라인.
ROADS = {
    "main": dict(width_m=3.6, pts=[SPAWN, (2.4, -40), (1.6, -34), (-0.6, -29), (-0.4, -24), (0.4, -19), (0, -12)]),  # 굽은 골목 (영국 마을 레퍼런스)
    "north": dict(width_m=3.0, pts=[(0, -1), (0.6, 4), (0.5, 9.5), FORD, (0.4, 19.5), (0, 21.0)]),
    "hill_row": dict(width_m=2.4, pts=[(-27.4, 21.8), (-15, 21.6), (0, 21.0), (12, 21.2), (28, 20.6), (40, 19.5)]),
    "windmill": dict(width_m=2.0, pts=[(-27.4, 21.8), (-27.4, 30)]),
    "bridge": dict(width_m=2.4, pts=[(0.6, 4), (6.25, 5.6)]),
    "west": dict(width_m=2.4, pts=[(-6, -0.4), (-19.5, -0.6), (-19.5, 9.0)]),
    "east": dict(width_m=2.4, pts=[(6, -0.2), (22.8, 0.6), (22.8, -14.5), (17, -16.5)]),
    "ring_s": dict(width_m=2.4, pts=[(-9, -13.5), (-3, -14.5), (3, -14.5), (9, -13.5)]),
    "outer_e": dict(width_m=2.4, pts=[(1.2, -34), (16, -31), (22.8, -20), (22.8, -14.5)]),
}
LANES = ("main", "north", "ring_s", "east", "west", "hill_row", "bridge")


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
        if p["n"] != 6:
            sx, sy = sign_pos(p)
            nx, ny = nearest_road_point(sx, sy)
            on_square = math.hypot(sx - WORKSHOP["center"][0], sy - WORKSHOP["center"][1]) < WORKSHOP["square_r_m"] + 1.5
            if math.hypot(nx - sx, ny - sy) > 3.5 and not on_square:
                errs.append(f"부지 {p['n']} 표지판이 길에서 {math.hypot(nx - sx, ny - sy):.1f} m")
            for q in PLOTS:
                X0, Y0, X1, Y1 = rects[q["n"]]
                if X0 < sx < X1 and Y0 < sy < Y1:
                    errs.append(f"부지 {p['n']} 표지판이 부지 {q['n']} 안")
    for name, r in ROADS.items():
        for (ax_, ay), (bx, by) in zip(r["pts"], r["pts"][1:]):
            for k in range(21):
                x, y = ax_ + (bx - ax_) * k / 20, ay + (by - ay) * k / 20
                for q in PLOTS:
                    X0, Y0, X1, Y1 = rects[q["n"]]
                    if q["n"] != 6 and X0 + 0.3 < x < X1 - 0.3 and Y0 + 0.3 < y < Y1 - 0.3:
                        errs.append(f"길 {name} ({x:.1f},{y:.1f}) 이 부지 {q['n']} 안")
                        break
    ns = sorted(rects)
    for i, a in enumerate(ns):
        for b in ns[i + 1:]:
            A, B = rects[a], rects[b]
            gap = max(B[0] - A[2], A[0] - B[2], B[1] - A[3], A[1] - B[3])
            if gap < 1.5:
                errs.append(f"부지 {a}·{b} 간격 {gap:.1f} m < 1.5")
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
