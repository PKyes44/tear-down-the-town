"""부지 6 "지붕 덮인 다리" 생성기 (CLAUDE.md 5장 데이터 산출물).

  python -I blender/plots/plot_6.py            -> export/plots/plot_6/{old,new_A,parts}.json + plot.json 갱신
  python -I blender/plots/plot_6.py --dry      -> 숫자만 출력 (파일 안 씀)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
부지 로컬 격자 34 x 74 칸, 정면(-y) = 남쪽 = 아랫마을 쪽. 로컬 축 = 월드 축 (facing 180).
강이 부지를 동서로 비스듬히 가로지른다. 다리 바닥(layer 0)은 데이터상 "바닥"이고,
물 위에서는 블록이 아닌 돌 교각·교대(foundations, plot.json)가 받친다 (해체 대상 아님).

재건 A = 갈색 판자벽 + 흰 창틀·문틀 + 빨간 지붕 + 회색 돌 띠, 북쪽 끝 돌 문루(문 탑).
폐허 = 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17 결정).
"""
from __future__ import annotations

import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
sys.path.insert(0, str(ROOT / "blender" / "town"))
from grid import Block, Grid, GRID_X_M, save_json  # noqa: E402
import aging  # noqa: E402
import structure as st  # noqa: E402
import layout as TL  # noqa: E402

PLOT = 6
TARGET = 4868
FW, FD = 34, 74

# --- 치수 (칸 / 단) ---------------------------------------------------------
DX0, DX1 = 4, 29            # 다리 바닥 x (26칸 = 4.9 m). 벽 바깥 2칸은 화분 턱
BX0, BX1 = 6, 27            # 다리 벽 바깥 x (22칸 = 4.2 m, 안쪽 통로 18칸 = 3.4 m)
BY0, BY1 = 4, 58            # 덮인 다리 몸통 y (55칸 = 10.5 m)
WALL = 15                   # 다리 벽 꼭대기 단 (바닥 2단 위로 14단 = 3.2 m)
WIN0, WIN1 = 9, 11          # 창 띠 단 범위
PORTAL = (BX0 + 3, BX1 - 3)  # 남쪽 입구 x 범위 (16칸 = 3.0 m)
PORTAL_TOP = 11             # 입구 꼭대기 단 (바닥 위 10단 = 2.3 m)
TX0, TX1 = 4, 29            # 북쪽 돌 문루 x (26칸)
TY0, TY1 = 59, 72           # 문루 y (14칸)
TWALL = 31                  # 문루 벽 꼭대기 단 (7.1 m)

C_WALL, C_TRIM, C_ROOF, C_STONE, C_DECK = "brown", "white", "red", "gray", "brown"

WOPT = [('1x6', 90), ('1x4', 90), ('1x3', 90), ('2x4', 0), ('2x3', 0), ('1x6', 0), ('1x4', 0),
        ('1x3', 0), ('1x2', 0), ('1x2', 90), ('2x2', 0), ('1x1', 0)]
SOPT = [('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x3', 0), ('1x3', 90),
        ('1x2', 0), ('1x2', 90), ('1x1', 0)]


# --- 지형: 강 (town.py terrain 과 같은 중심선) -----------------------------
ORIGIN = (12.77, 11.97)     # plot.json grid_origin (m)
RIVER_HW = TL.RIVER["width_m"] / 2


def _seg(px, py, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * vx + (py - a[1]) * vy) / (vx * vx + vy * vy + 1e-9)))
    return math.hypot(px - a[0] - vx * t, py - a[1] - vy * t)


def river_dist(lx, ly) -> float:
    """로컬 칸 중심 -> 강 중심선까지 거리 (m)."""
    px, py = ORIGIN[0] + (lx + 0.5) * GRID_X_M, ORIGIN[1] + (ly + 0.5) * GRID_X_M
    pts = TL.RIVER["centerline"]
    return min(_seg(px, py, a, b) for a, b in zip(pts, pts[1:]))


def is_land(lx, ly) -> bool:
    """물가 돌 축대 바깥 (블록을 땅에 놓아도 되는 칸)."""
    return river_dist(lx, ly) > RIVER_HW + 0.6


# --- 블록 쌓기 도우미 -------------------------------------------------------
class B:
    def __init__(s):
        s.g = Grid(); s.steps = []

    def put(s, t, x, y, L, rot, c):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        s.g.place(b); s.steps.append(b)
        return b

    def free(s, t, x, y, L, rot):
        b = Block(-1, t, "white", (x, y, L), rot)
        return all((cx, cy, L) not in s.g.occ for cx, cy in b.cells())

    def fill(s, cells, L, c, opts, seed=0):
        """cells 를 큰 블록부터 채운다. 칸마다 후보를 섞어 엇쌓기 무늬를 만든다."""
        rr = random.Random(L * 7919 + seed * 31 + len(s.steps))
        cells = set(cells)
        for (x, y) in sorted(cells, key=lambda q: (q[1], q[0]) if L % 2 else (q[0], q[1])):
            if (x, y, L) in s.g.occ:
                continue
            o = list(opts)
            head = [q for q in o if q[0] != '1x1']
            rr.shuffle(head)
            for t, rot in head + [q for q in o if q[0] == '1x1']:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells and (cc[0], cc[1], L) not in s.g.occ for cc in b.cells()):
                    s.put(t, x, y, L, rot, c)
                    break


def ring_cells(x0, y0, x1, y1, t=2):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
            if x < x0 + t or x > x1 - t or y < y0 + t or y > y1 - t}


def gable_roof_y(s, x0, x1, y0, y1, L0, roof, gable_c, trim, cap_c, gable_ends=(True, True), mix=0.55, seed=0):
    """용마루가 y 방향인 박공지붕. 바깥에서 한 단에 1칸씩 안으로 (경사 2x2 / 작은 경사 1x2 섞기)."""
    L, k = L0, 0
    rq = random.Random(seed)
    while True:
        xl, xr = x0 + k, x1 - 1 - k
        if xr - xl < 2:
            break
        for y in range(y0, y1 + 1, 2):
            for xx, rt in ((xl, 270), (xr, 90)):
                if y + 1 > y1:
                    continue
                if rq.random() < mix:
                    s.put('slope12', xx, y, L, rt, roof); s.put('slope12', xx, y + 1, L, rt, roof)
                else:
                    s.put('slope', xx, y, L, rt, roof)
        ends = []
        if gable_ends[0]:
            ends += [y0, y0 + 1]
        if gable_ends[1]:
            ends += [y1 - 1, y1]
        gab = {(x, y) for x in range(xl + 2, xr) for y in ends}
        if gab:
            mid = (x0 + x1 + 1) / 2
            vent = {(x, y) for (x, y) in gab if abs(x + 0.5 - mid) <= 1.5}
            if 2 <= k <= 3:
                s.fill(gab - vent, L, gable_c, WOPT, seed)  # 박공 환기창 (구멍)
            elif k == 4:   # 환기창 위: 양옆 박공에 걸친 흰 1x6
                vx = min(x for x, _ in vent) - 1
                for y in ends:
                    if s.free('1x6', vx, y, L, 90):
                        s.put('1x6', vx, y, L, 90, trim)
                s.fill(gab, L, gable_c, WOPT, seed)
            else:
                s.fill(gab, L, gable_c, WOPT, seed)
        L += 1; k += 1
    s.fill({(x, y) for x in range(xl, xr + 2) for y in range(y0, y1 + 1)}, L, cap_c,
           [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], seed)
    return L


def gable_roof_x(s, x0, x1, y0, y1, L0, roof, gable_c, cap_c, seed=0):
    """용마루가 x 방향인 박공지붕 (문루). 경사는 y 로 1칸씩."""
    L, k = L0, 0
    rq = random.Random(seed)
    while True:
        yl, yr = y0 + k, y1 - 1 - k
        if yr - yl < 2:
            break
        for x in range(x0, x1 + 1, 2):
            for yy, rt in ((yl, 0), (yr, 180)):
                if x + 1 > x1:
                    continue
                if rq.random() < 0.6:
                    s.put('slope12', x, yy, L, rt, roof); s.put('slope12', x + 1, yy, L, rt, roof)
                else:
                    s.put('slope', x, yy, L, rt, roof)
        gab = {(x, y) for y in range(yl + 2, yr) for x in (x0, x0 + 1, x1 - 1, x1)}
        s.fill(gab, L, gable_c, SOPT, seed)
        L += 1; k += 1
    s.fill({(x, y) for x in range(x0, x1 + 1) for y in range(yl, yr + 2)}, L, cap_c,
           [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)], seed)
    return L


# --- 재건 A ----------------------------------------------------------------
def bridge():
    s = B()
    # 0) 바닥: 판자 (가로로 놓인 1x6), 가운데 두 줄 수레바퀴 자리는 회색
    deck = {(x, y) for x in range(DX0, DX1 + 1) for y in range(BY0, BY1 + 1)}
    s.fill(deck, 0, C_STONE, [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)], 1)
    tracks = {(x, y) for (x, y) in deck if x in (BX0 + 5, BX0 + 6, BX1 - 6, BX1 - 5)}
    s.fill(tracks, 1, C_STONE, [('1x6', 0), ('1x4', 0), ('1x3', 0), ('1x2', 0), ('1x1', 0)], 1)
    for y in range(BY0, BY1 + 1):
        row = sorted(x for (x, yy) in deck if yy == y and (x, y, 1) not in s.g.occ)
        s.fill({(x, y) for x in row}, 1, C_DECK, [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)], y)
    # 남쪽 진입 돌길 + 문루 바닥 돌
    s.fill({(x, y) for x in range(PORTAL[0] - 2, PORTAL[1] + 3) for y in range(0, BY0)}, 0, C_STONE, SOPT, 2)
    s.fill({(x, y) for x in range(TX0, TX1 + 1) for y in range(TY0, TY1 + 1)}, 0, C_STONE, SOPT, 3)
    s.fill({(x, y) for x in range(TX0 + 2, TX1 - 1) for y in range(TY0 + 2, TY1 - 1)} |
           {(x, y) for x in range(PORTAL[0], PORTAL[1] + 1) for y in range(TY0, TY1 + 1)}, 1, C_STONE, SOPT, 13)
    # 남쪽 입구 디딤돌 (진입 돌길 0단 -> 다리 바닥 1단)
    s.fill({(x, y) for x in range(PORTAL[0], PORTAL[1] + 1) for y in (BY0 - 1,)}, 1, C_STONE,
           [('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)], 14)
    s.fill({(x, y) for x in range(PORTAL[0], PORTAL[1] + 1) for y in range(TY1 + 1, FD)}, 0, C_STONE, SOPT, 4)

    # 1) 다리 벽 (양옆 2겹) + 남쪽 입구 벽
    sides = {(x, y) for x in (BX0, BX0 + 1, BX1 - 1, BX1) for y in range(BY0, BY1 + 1)}
    front = {(x, y) for x in range(BX0, BX1 + 1) for y in (BY0, BY0 + 1)}
    corners = {(x, y) for (x, y) in sides if y in (BY0, BY0 + 1)}
    win_y = []
    y = BY0 + 5
    while y + 4 <= BY1 - 3:
        win_y.append(y); y += 6
    wins = {(x, yy) for x in (BX0, BX0 + 1, BX1 - 1, BX1) for y0 in win_y for yy in range(y0, y0 + 4)}
    posts = {(x, yy) for x in (BX0, BX0 + 1, BX1 - 1, BX1) for y0 in win_y for yy in (y0 - 2, y0 - 1)}
    for L in range(2, WALL + 1):
        cells = sides | front
        # 입구: 위 3단은 계단형으로 좁아진다 (아치 느낌)
        if L <= PORTAL_TOP:
            step = {PORTAL_TOP - 2: 1, PORTAL_TOP - 1: 2, PORTAL_TOP: 3}.get(L, 0)
            opening = {(x, y) for x in range(PORTAL[0] + step, PORTAL[1] + 1 - step) for y in (BY0, BY0 + 1)}
            cells = cells - opening
            if opening:
                xs = [x for x, _ in opening]
                fx = (min(xs) - 2, min(xs) - 1, max(xs) + 1, max(xs) + 2) if step else (min(xs) - 1, max(xs) + 1)
                frame = {(x, y) for x in fx for y in (BY0, BY0 + 1)}
                if step:   # 계단 아치: 2x2 가 아래 문틀에 한 칸 걸치고 한 칸 내민다
                    for x0 in (min(xs) - 2, max(xs) + 1):
                        if s.free('2x2', x0, BY0, L, 0):
                            s.put('2x2', x0, BY0, L, 0, C_TRIM)
                s.fill(frame & cells, L, C_TRIM, [('2x2', 0), ('1x2', 0), ('1x1', 0)], L)
        elif L == PORTAL_TOP + 1:
            for x0 in (PORTAL[0] + 2, PORTAL[1] - 7):   # 인방 2x6 두 장이 양쪽 문틀에 걸친다
                s.put('2x6', x0, BY0, L, 90, C_TRIM)
        if WIN0 <= L <= WIN1:
            cells = cells - wins
            s.fill(posts & cells, L, C_TRIM, [('2x2', 0)], L)
        if L == WIN1 + 1:   # 인방: 창 위는 기둥에 걸친 2x6 (기둥 2칸 + 창 4칸)
            for y0 in win_y:
                for x0 in (BX0, BX1 - 1):
                    if s.free('2x6', x0, y0 - 2, L, 0):
                        s.put('2x6', x0, y0 - 2, L, 0, C_TRIM)
        if L in (WIN0 - 1, WIN1 + 1):   # 창턱·인방 흰 띠
            s.fill({c for c in sides if BY0 + 3 <= c[1] <= BY1 - 1} & cells, L, C_TRIM,
                   [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], L)
        s.fill(corners & cells, L, C_TRIM if L % 2 else C_WALL, [('2x2', 0)], L)
        if L <= 3:  # 돌 띠
            s.fill(cells, L, C_STONE, SOPT, L)
        else:
            s.fill(cells, L, C_WALL, WOPT, L)
    # 2) 문루: 돌 벽 2겹, 통로 아치, 위층 작은 창, 흰 모서리돌
    tring = ring_cells(TX0, TY0, TX1, TY1)
    tcorner = {(x, y) for (x, y) in tring if (x < TX0 + 2 or x > TX1 - 2) and (y < TY0 + 2 or y > TY1 - 2)}
    pass_x = (PORTAL[0], PORTAL[1])
    for L in range(1, TWALL + 1):
        cells = set(tring)
        if L <= PORTAL_TOP:
            step = {PORTAL_TOP - 2: 1, PORTAL_TOP - 1: 2, PORTAL_TOP: 3}.get(L, 0)
            opening = {(x, y) for x in range(pass_x[0] + step, pass_x[1] + 1 - step) for y in range(TY0, TY1 + 1)}
            cells -= opening
            xs = [x for x, _ in opening]
            if xs:
                fx = (min(xs) - 2, min(xs) - 1, max(xs) + 1, max(xs) + 2) if step else (min(xs) - 1, max(xs) + 1)
                frame = {(x, y) for x in fx for y in (TY0, TY0 + 1, TY1 - 1, TY1)}
                if step:
                    for x0 in (min(xs) - 2, max(xs) + 1):
                        for y0 in (TY0, TY1 - 1):
                            if s.free('2x2', x0, y0, L, 0):
                                s.put('2x2', x0, y0, L, 0, C_TRIM)
                s.fill(frame & cells, L, C_TRIM, [('2x2', 0), ('1x2', 0), ('1x1', 0)], L)
        if 18 <= L <= 21:   # 위층 창: 남·북 2개씩, 동·서 1개씩
            for wx in (TX0 + 6, TX1 - 8):
                cells -= {(x, y) for x in range(wx, wx + 3) for y in (TY0, TY0 + 1, TY1 - 1, TY1)}
            for wy in (TY0 + 6,):
                cells -= {(x, y) for x in (TX0, TX0 + 1, TX1 - 1, TX1) for y in range(wy, wy + 3)}
        if L == 22:   # 창 인방: 양옆 벽에 걸친 2x6
            for wx in (TX0 + 6, TX1 - 8):
                for y0 in (TY0, TY1 - 1):
                    s.put('2x6', wx - 1, y0, L, 90, C_TRIM)
            for x0 in (TX0, TX1 - 1):
                s.put('2x6', x0, TY0 + 5, L, 0, C_TRIM)
        if L in (17, 22):   # 창턱·인방 흰 띠
            s.fill({c for c in tring if c not in tcorner} & cells, L, C_TRIM, SOPT, L)
        if L == PORTAL_TOP + 1:
            for x0 in (pass_x[0] + 2, pass_x[1] - 7):
                for y0 in (TY0, TY1 - 1):
                    s.put('2x6', x0, y0, L, 90, C_TRIM)
        s.fill(tcorner & cells, L, C_TRIM if (L // 2) % 2 else C_STONE, [('2x2', 0)], L)
        s.fill(cells, L, C_STONE, SOPT, L)
    # 문루 안 2층 바닥 (통로 위, 벽 위에 걸친 판자): 다리 지붕과 탑 지붕 사이 볼륨
    floorL = PORTAL_TOP + 2
    # 3) 지붕: 다리 (y), 문루 (x)
    gable_roof_y(s, BX0, BX1, BY0, BY1, WALL + 1, C_ROOF, C_WALL, C_TRIM, C_TRIM, gable_ends=(True, False), mix=0.8, seed=5)
    gable_roof_x(s, TX0, TX1, TY0, TY1, TWALL + 1, C_ROOF, C_STONE, C_TRIM, seed=6)
    # 4) 화분 턱: 창 아래 갈색 화분 + 초록 잎 + 노란 꽃
    rq = random.Random(9)
    for y0 in win_y:
        for x in (DX0, DX1 - 1):
            s.put('2x4', x, y0, 2, 0, C_WALL)
            s.put('2x4', x, y0, 3, 0, 'green') if rq.random() < 0.5 else (
                s.put('1x2', x, y0, 3, 0, 'green'), s.put('1x2', x + 1, y0, 3, 0, 'green'),
                s.put('1x2', x, y0 + 2, 3, 0, 'green'), s.put('1x2', x + 1, y0 + 2, 3, 0, 'green'))
            for _ in range(3):
                fx, fy = x + rq.randrange(2), y0 + rq.randrange(4)
                if s.free('1x1', fx, fy, 4, 0):
                    s.put('1x1', fx, fy, 4, 0, 'yellow')
    # 5) 안쪽 격자 트러스 (벽 안쪽 한 줄, 1x2 를 단마다 1칸씩 밀어 대각 격자 무늬)
    for x in (BX0 + 2, BX1 - 2):
        for L in range(2, WALL + 1):
            for y in range(BY0 + 2, BY1 - 1):
                if (y - L) % 4 == 0 and y + 1 <= BY1 and s.free('1x2', x, y, L, 0) and (
                        L == 2 or (x, y, L - 1) in s.g.occ or (x, y + 1, L - 1) in s.g.occ):
                    s.put('1x2', x, y, L, 0, C_WALL)
    # 6) 양쪽 진입부 꽃밭: 낮은 돌 테두리 + 덤불(초록) + 꽃(노랑)
    rg = random.Random(21)
    beds = [(0, 0, PORTAL[0] - 4, 3), (PORTAL[1] + 5, 0, FW - 1, 3)]
    for (x0, y0, x1, y1) in beds:
        cells = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if is_land(x, y)}
        edge = {(x, y) for (x, y) in cells if x in (x0, x1) or y in (y0, y1)}
        s.fill(edge, 0, C_STONE, [('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], x0)
        s.fill(cells - edge, 0, 'green', [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)], x0 + 1)
        inner = sorted(cells - edge)
        for (x, y) in inner:
            if rg.random() < 0.55 and s.free('1x1', x, y, 1, 0):
                s.put('1x1', x, y, 1, 0, 'green' if rg.random() < 0.6 else 'yellow')
    # 물가 둑 덤불 띠 (다리 양옆 땅)
    bank = [(x, y) for x in list(range(0, DX0)) + list(range(DX1 + 1, FW)) for y in range(BY0, FD)
            if is_land(x, y) and not (TX0 <= x <= TX1 and TY0 <= y <= TY1)]
    for (x, y) in bank:
        if rg.random() < 0.12 and s.free('1x1', x, y, 0, 0):
            bs = set(bank)
            if s.free('2x2', x, y, 0, 0) and {(x + 1, y), (x, y + 1), (x + 1, y + 1)} <= bs:
                s.put('2x2', x, y, 0, 0, 'green')
            else:
                s.put('1x1', x, y, 0, 0, 'green')
    # 7) 입구 앞 등불 기둥 2개 (흰 둥근 기둥 + 노란 등)
    for x in (PORTAL[0] - 3, PORTAL[1] + 3):
        for L in range(0, 6):
            if s.free('column', x, 1, L, 0):
                s.put('column', x, 1, L, 0, C_TRIM)
        s.put('1x1', x, 1, 6, 0, 'yellow')
    return s, win_y


def place_grass(s, target, seed=3):
    """총 블록 수를 TARGET 에 정확히 맞춘다: 땅 위 풀 다발(초록 1x1)로 더하거나 뺀다."""
    r = random.Random(seed)
    free = [(x, y) for x in range(FW) for y in range(FD)
            if is_land(x, y) and (x, y, 0) not in s.g.occ]
    while len(s.steps) < target and free:
        x, y = free.pop(r.randrange(len(free)))
        s.put('1x1', x, y, 0, 0, 'green')
    # 땅이 모자라면 덤불(초록 2x2) 위에 노란 꽃
    tops = [(x, y) for b in s.steps if b.type == '2x2' and b.color == 'green' and b.layer == 0 for (x, y) in b.cells()
            if (x, y, 1) not in s.g.occ]
    while len(s.steps) < target and tops:
        x, y = tops.pop(r.randrange(len(tops)))
        if (x, y, 1) not in s.g.occ:
            s.put('1x1', x, y, 1, 0, 'yellow')
    if len(s.steps) != target:
        raise SystemExit(f"블록 수 {len(s.steps)} != {target}")


# --- 돌 기초 (블록 아님, 해체 대상 아님): 교대 2 + 교각 2 -------------------
def water_span(x):
    """로컬 x 열에서 물(축대 안쪽)인 y 범위 (min, max)."""
    ys = [y for y in range(FD) if not is_land(x, y)]
    return min(ys), max(ys)


def foundations():
    """부지 로컬 칸 상자 [x0, y0, x1, y1] (포함) + z 범위 (m, 부지 바닥 기준 아래로). 교각 사이가 무너진 가운데 칸."""
    spans = [water_span(x) for x in range(DX0, DX1 + 1)]
    s_lo, s_hi = min(a for a, _ in spans), max(a for a, _ in spans)
    n_lo, n_hi = min(b for _, b in spans), max(b for _, b in spans)
    inner0, inner1 = s_hi + 1, n_lo - 1           # 모든 열에서 물인 구간
    third = (inner1 - inner0) / 3
    p1 = int(round(inner0 + third)) - 1
    p2 = int(round(inner0 + 2 * third)) - 2
    box = lambda y0, y1, kind: {"kind": kind, "cells": [DX0 - 1, y0, DX1 + 1, y1], "z_m": [-1.7, 0.0]}
    return {
        "abutment_s": box(s_lo - 2, s_hi + 1, "abutment"),
        "pier_1": box(p1, p1 + 3, "pier"),
        "pier_2": box(p2, p2 + 3, "pier"),
        "abutment_n": box(n_lo - 1, n_hi + 2, "abutment"),
    }


def _on_found(fd, x, y, kinds=("pier", "abutment")):
    for f in fd.values():
        x0, y0, x1, y1 = f["cells"]
        if f["kind"] in kinds and x0 <= x <= x1 and y0 <= y <= y1:
            return True
    return False


# --- 폐허 ------------------------------------------------------------------
def _rests(g, blk):
    if blk.layer == 0:
        return True
    for x, y in blk.bottom_contact():
        o = g.occ.get((x, y, blk.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_unsupported(g, out):
    while True:
        bad = [i for i, b in g.blocks.items() if not _rests(g, b)]
        if not bad:
            bad = st.unstable_blocks(g)
        if not bad:
            return
        for i in bad:
            out.append(g.remove(i))


def centroid(b):
    c = b.cells()
    return sum(q[0] for q in c) / len(c) + 0.5, sum(q[1] for q in c) / len(c) + 0.5


AGING_SEED = 61


def build_old(new_blocks, fd):
    g = Grid()
    for b in new_blocks:
        g.place(Block(b.id, b.type, b.color, b.pos, b.rot))
    orig = {b.id: b for b in new_blocks}
    rnd = random.Random(AGING_SEED)
    removed = []
    p1, p2 = fd["pier_1"]["cells"], fd["pier_2"]["cells"]
    g0, g1 = p1[1] + 2, p2[3] - 2           # 교각 가운데부터 가운데까지 (y)
    gc = (g0 + g1 + 1) / 2
    # 1) 가운데 칸 붕괴: 위로 갈수록 넓게 (V 자로 꺼짐). 서쪽 화분 턱 2칸(바닥)만 외나무다리로 남는다
    jag = {x: rnd.uniform(-1.5, 1.5) for x in range(FW)}
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        cx, cy = centroid(b)
        if b.layer <= 1 and cx < DX0 + 2.01:
            continue
        hw = (g1 - g0 + 1) / 2 - 1.5 + 0.55 * b.layer + jag[int(cx)] + rnd.uniform(-0.7, 0.7)
        if b.layer <= 1:
            hw = (g1 - g0 + 1) / 2 - 0.5 + jag[int(cx)] * 0.6
        if abs(cy - gc) < hw:
            removed.append(g.remove(b.id))
    # 2) 남은 반쪽 끝이 무너짐: 남쪽 반은 동쪽 벽 윗부분, 북쪽 반은 서쪽 지붕이 더 깊게 깎임
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        if b.id not in g.blocks:
            continue
        cx, cy = centroid(b)
        d_s = (g0 - cy) if cy < gc else 99
        d_n = (cy - g1) if cy >= gc else 99
        if b.layer >= 6 and cx > (BX0 + BX1) / 2 and 0 < d_s < 9 - (b.layer - 6) * -0.6 + rnd.uniform(-2, 2):
            removed.append(g.remove(b.id))
        elif b.layer >= WALL - 2 and cx < (BX0 + BX1) / 2 and 0 < d_n < 10 + rnd.uniform(-2, 2):
            removed.append(g.remove(b.id))
    # 3) 지붕 구멍: 남쪽 다리 1, 문루 1 / 남쪽 박공 윗부분 무너짐
    holes = [((BX0 + BX1) / 2 - 4, BY0 + 10, 3.4, WALL + 1), ((TX0 + TX1) / 2 + 5, (TY0 + TY1) / 2, 3.2, TWALL + 1)]
    for hx, hy, r, lmin in holes:
        for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
            if b.layer < lmin or b.id not in g.blocks:
                continue
            cx, cy = centroid(b)
            if (cx - hx) ** 2 + (cy - hy) ** 2 < (r + rnd.uniform(-0.8, 0.8)) ** 2:
                removed.append(g.remove(b.id))
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        cx, cy = centroid(b)
        if b.layer >= WALL + 3 and cy < BY0 + 2.5 and cx > (BX0 + BX1) / 2 - 1 and rnd.random() < 0.85:
            removed.append(g.remove(b.id))
    # 4) 문루 동북 모서리 무너짐 (계단형)
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        if b.id not in g.blocks:
            continue
        cx, cy = centroid(b)
        if not (TY0 <= cy <= TY1 + 1):
            continue
        dist = abs(cx - (TX1 + 1)) + abs(cy - (TY1 + 1))
        if b.layer >= TWALL + 6 - 10 + dist / 2.0 + rnd.uniform(-1, 1):
            removed.append(g.remove(b.id))
    drop_unsupported(g, removed)
    # 5) 흩어진 빠진 자리, 화분·등불 넘어짐
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        if b.id not in g.blocks or b.layer <= 1:
            continue
        w = 0.5 + 1.0 * b.layer / (TWALL + 6)
        p = 0.05 * w
        if b.color in ("yellow",) or (b.color == "green" and b.layer >= 3):
            p = 0.7
        if b.type == "column":
            p = 0.5
        if rnd.random() < p and b.id in g.blocks:
            r = g.remove(b.id)
            if st.unstable_blocks(g):
                g.place(r)
            else:
                removed.append(r)
    drop_unsupported(g, removed)
    # 6) 떨어진 블록: 무너진 칸 가장자리(다리 바닥 끝)와 교각 위, 양쪽 물가에 무더기로
    failed = place_fallen(g, removed, fd, (g0, g1), rnd)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, orig.values())):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    p = aging.AgingParams(seed=AGING_SEED)
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, len(removed), (g0, g1)


def place_fallen(g, blocks, fd, gap, rnd, max_layer=6):
    """같은 id·종류·색으로 바닥/더미 위에 놓는다. 물 위(기초 없는 곳)에는 0단에 놓지 않는다."""
    g0, g1 = gap
    gc = (g0 + g1) / 2
    cand = []
    for x in range(FW):
        for y in range(FD):
            ground_ok = is_land(x, y) or _on_found(fd, x, y, ("pier",))
            # 무게: 무너진 칸에 가까울수록 많이 (교각 위·다리 끝), 그다음 물가
            d = abs(y - gc)
            if not ground_ok and not (DX0 <= x <= DX1):
                w = 0.0                                  # 물 위 (데크 밖)
            elif _on_found(fd, x, y, ("pier",)):
                w = 2.5
            elif not (DX0 <= x <= DX1):
                w = 1.6                                  # 물가 땅
            else:
                w = 1.2 / (1 + max(0, d - 8) / 8)        # 남은 다리 바닥 위
            if g0 <= y <= g1 and not _on_found(fd, x, y, ("pier",)):
                w = 0.0                                  # 무너진 칸 (물) 은 비운다
            cand.append((x, y, ground_ok, w))
    cand = [c for c in cand if c[3] > 0]
    weights = [c[3] for c in cand]
    failed = []
    big = sorted(blocks, key=lambda b: -len(b.cells()))
    for b in big:
        done = False
        for _ in range(900):
            x, y, ground_ok, _w = rnd.choices(cand, weights)[0]
            rot = rnd.choice((0, 90, 180, 270))
            nb = Block(b.id, b.type, b.color, (x, y, 0), rot)
            cells = nb.cells()
            if not all(0 <= cx < FW and 0 <= cy < FD for cx, cy in cells):
                continue
            # 가장 낮은 빈 단 찾기
            L = 0
            while L <= max_layer and any((cx, cy, L) in g.occ for cx, cy in cells):
                L += 1
            if L > max_layer:
                continue
            nb = Block(b.id, b.type, b.color, (x, y, L), rot)
            if L == 0:
                if not all(is_land(cx, cy) or _on_found(fd, cx, cy, ("pier",)) for cx, cy in cells):
                    continue
            elif not _rests(g, nb):
                continue
            # 더미는 낮게: 위층일수록 거절
            if L > 0 and rnd.random() < L / (max_layer + 2):
                continue
            g.place(nb)
            done = True
            break
        if not done:
            failed.append(b)
    return failed


def parts_of(old, fd):
    """철거 부위 (부위 하나 다 뜯으면 1 SP). 블록 중심 칸 기준."""
    names = [("roof_bridge_w", "다리 지붕 서쪽"), ("roof_bridge_e", "다리 지붕 동쪽"), ("gable_s", "남쪽 박공"),
             ("wall_w", "서쪽 벽"), ("wall_e", "동쪽 벽"), ("portal_s", "남쪽 입구"), ("truss", "안쪽 격자 트러스"),
             ("deck", "다리 바닥"), ("tower_roof", "문루 지붕"), ("tower_upper", "문루 위층"),
             ("tower_lower", "문루 아래층"), ("yard", "마당·잔해")]
    groups = {k: [] for k, _ in names}
    xm = (BX0 + BX1 + 1) / 2
    for b in old.blocks.values():
        cx, cy = centroid(b)
        L = b.layer
        in_bridge = BX0 <= cx <= BX1 + 1 and BY0 <= cy <= BY1 + 1
        in_tower = TX0 <= cx <= TX1 + 1 and TY0 <= cy <= TY1 + 1
        on_deck = DX0 <= cx <= DX1 + 1 and BY0 <= cy <= BY1 + 1
        if in_tower:
            k = "tower_roof" if L > TWALL else "tower_upper" if L >= 14 else "tower_lower"
        elif in_bridge and L > WALL:
            k = "gable_s" if cy <= BY0 + 2 and b.type not in ("slope", "slope12") else (
                "roof_bridge_w" if cx < xm else "roof_bridge_e")
        elif in_bridge and L >= 2 and cy <= BY0 + 2:
            k = "portal_s"
        elif in_bridge and L >= 2 and cx <= BX0 + 2:
            k = "wall_w"
        elif in_bridge and L >= 2 and cx >= BX1 - 1:
            k = "wall_e"
        elif in_bridge and L >= 2 and (abs(cx - (BX0 + 2.5)) < 1 or abs(cx - (BX1 - 1.5)) < 1) and b.type == "1x2" and b.color == C_WALL:
            k = "truss"
        elif on_deck and L <= 1:
            k = "deck"
        else:
            k = "yard"
        groups[k].append(b.id)
    return [{"id": k, "name": n, "sp": 1, "blocks": sorted(groups[k])} for k, n in names if groups[k]]


def main():
    dry = "--dry" in sys.argv
    s, win_y = bridge()
    place_grass(s, TARGET)
    order = sorted(s.steps, key=lambda b: (b.layer, -_edge(b), b.pos[1], b.pos[0]))
    steps = [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]
    fd = foundations()
    old, n_removed, gap = build_old(steps, fd)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    cnt = Counter(b.color for b in steps)
    print(f"재건 A {len(steps)}  폐허 {len(old.blocks)}  (빠진 뒤 떨어진 블록 {n_removed}, 무너진 칸 y {gap})")
    print("색:", dict(cnt.most_common()))
    print("종류:", dict(Counter(b.type for b in steps).most_common()))
    print("높이: 다리 용마루", max(b.layer for b in steps if b.pos[1] < TY0) + 1, "단, 문루", max(b.layer for b in steps) + 1, "단")
    print("폐허 최고 단", max(b.layer for b in old.blocks.values()) + 1)
    print("기초:", {k: v["cells"] for k, v in fd.items()})
    if dry:
        return
    if "--preview" in sys.argv:   # 스펙 시안: export 를 건드리지 않고 임시 폴더에만 쓴다
        tmp = Path(sys.argv[sys.argv.index("--preview") + 1])
        save_json(tmp / "old.json", {"plot": PLOT, "blocks": old.to_list()})
        save_json(tmp / "new_A.json", {"plot": PLOT, "steps": [{"i": b.id, "type": b.type, "color": b.color,
                                                                  "pos": list(b.pos), "rot": b.rot} for b in steps]})
        save_json(tmp / "foundations.json", fd)
        return
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = out / "plot.json"
    plot = json.loads(pj.read_text(encoding="utf-8"))
    plot.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True,
                 "foundations": {"_note": "블록 아님. 물 위 다리 바닥(0단)을 받치는 돌 교대·교각 (부지 로컬 칸, 포함 범위). "
                                          "z_m = 부지 바닥(base_z_m) 기준 아래위 (m). 해체 대상 아님.", **fd}})
    pj.write_text(json.dumps(plot, ensure_ascii=False, indent=1), encoding="utf-8")
    plist = parts_of(old, fd)
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))


def _edge(b):
    """바깥일수록 큰 값: 같은 층은 바깥에서 안쪽으로 쌓는다 (CLAUDE.md 5장)."""
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - DX0), abs(x - DX1), abs(y - 0), abs(y - (FD - 1)))


if __name__ == "__main__":
    main()
