"""부지 9 "산골 학교" 생성기 (CLAUDE.md 5장 데이터 산출물).

  python -I blender/plots/plot_9.py            -> export/plots/plot_9/{old,new_A,parts}.json + plot.json supply 갱신
  python -I blender/plots/plot_9.py --dry      -> 숫자만 출력 (스펙 확인용, 파일 안 씀)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
폐허(old)와 재건 A(new_A)는 같은 블록 집합이다 (철거한 블록 그대로 재건, 2026-12-17 결정):
  재건 A = 2층 학교 + 앞 종루 + 운동장 마당.  폐허 = 같은 학교를 무너뜨리고 빠진 블록을 마당에 쌓아 둔 것.
로컬 좌표: 정면(문·종루) = -y. 마을 배치(facing 180)는 plot.json 이 맡는다.
"""
import json
import math
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
from grid import Block, Grid, save_json  # noqa: E402
import aging  # noqa: E402
import structure as st  # noqa: E402

PLOT = 9
TARGET = 7784                    # CLAUDE.md 3장 곡선의 부지 9 값
FW, FD = 100, 88                 # 부지 격자 (plot.json 뼈대) = 19.0 x 16.7 m

# 본관 (교실동): 2층, 용마루는 x 방향, 박공은 좌우
W, D = 80, 38
X0, Y0 = (FW - W) // 2, 30
X1, Y1 = X0 + W - 1, Y0 + D - 1
BASE = 2                         # 0~2단 회색 돌 기단
BELT = 13                        # 1층/2층 사이 흰 띠
WALL = 24                        # 처마 흰 띠 (벽 꼭대기 단) = 5.5 m
S1 = (5, 10)                     # 1층 창 단 범위
S2 = (16, 21)                    # 2층 창 단 범위

# 종루: 본관 앞에 붙은 14x14 탑
TX0, TY0 = FW // 2 - 7, Y0 - 14
TX1, TY1 = TX0 + 13, Y0 - 1
DOOR = (FW // 2 - 3, FW // 2 + 2)              # 문 x 범위 (6칸)
_L = [X0 + 4 + 9 * i for i in range(10) if X0 + 4 + 9 * i + 4 <= TX0 - 3]
FRONT_WX = _L + [X0 + X1 + 1 - 4 - x for x in _L]      # 앞벽 창 x 시작 (4칸 폭, 좌우 대칭), 종루 자리 비움
BACK_WX = [X0 + 4 + 9 * i for i in range(10) if X0 + 4 + 9 * i + 4 <= X1 - 3]  # 뒷벽 창
SIDE_WY = [Y0 + 9, Y1 - 12]                            # 옆벽 창 y 시작
RIDGE = WALL + 1 + (D - 2) // 2                         # 본관 용마루 덮개 단
DOOR_TOP = 9                                   # 문 열림 꼭대기 단 (아치 계단 포함)
SHAFT_TOP = RIDGE                                 # 탑 몸통 꼭대기
BELL_FLOOR = SHAFT_TOP + 1
BELFRY = (SHAFT_TOP + 2, SHAFT_TOP + 7)                              # 종 칸 (기둥 4개 사이 열림)
CAP = SHAFT_TOP + 8
CLOCK = (WALL + 6, WALL + 11)                               # 탑 앞면 시계 단 범위

WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
BIG_FIRST = sorted(WOPT, key=lambda o: -(lambda w, d: w * d)(*{'2x6': (2, 6), '2x4': (2, 4), '2x3': (2, 3), '1x6': (1, 6),
                                                               '1x4': (1, 4), '1x3': (1, 3), '1x2': (1, 2), '1x1': (1, 1)}[o[0]]))
PAVE = [('2x3', 0), ('2x3', 90), ('2x2', 0), ('2x4', 0), ('2x4', 90), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
TRIM = [('2x2', 0), ('2x4', 0), ('2x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]

WALL_C, TRIM_C, ROOF_C, STONE_C, WOOD_C, LEAF_C = "yellow", "white", "red", "gray", "brown", "green"


class B:
    def __init__(s):
        s.g = Grid(); s.steps = []

    def occ(s, x, y, L):
        return (x, y, L) in s.g.occ

    def rests(s, b):
        if b.layer == 0:
            return True
        for x, y in b.bottom_contact():
            o = s.g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in s.g.blocks[o].top_contact():
                return True
        return False

    def can(s, t, x, y, L, rot, cells=None, support=True):
        b = Block(-1, t, "x", (x, y, L), rot)
        for c in b.cells():
            if not (0 <= c[0] < FW and 0 <= c[1] < FD) or s.occ(c[0], c[1], L):
                return None
            if cells is not None and c not in cells:
                return None
        if support and not s.rests(b):
            return None
        return b

    def put(s, t, x, y, L, rot, c, support=True):
        if not s.can(t, x, y, L, rot, support=support):
            raise RuntimeError(f"put 실패 {t} {(x, y, L)} rot{rot}")
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        s.g.place(b); s.steps.append(b)
        return b

    def fill(s, cells, L, c, opts, mix=False, seed=0):
        """cells 를 opts 블록으로 채운다. 받침이 없는 자리는 비운다 (늘 안정)."""
        cells = set(cells)
        rr = random.Random(L * 7919 + len(s.steps) + seed)
        for (x, y) in sorted(cells, key=lambda p: (p[1], p[0])):
            if s.occ(x, y, L):
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big); o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                if s.can(t, x, y, L, rot, cells):
                    s.put(t, x, y, L, rot, c); break


def ring(x0, y0, x1, y1, th=2):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
            if x < x0 + th or x > x1 - th or y < y0 + th or y > y1 - th}


def box(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def disc(cx, cy, r):
    return {(x, y) for x in range(int(cx - r) - 1, int(cx + r) + 2) for y in range(int(cy - r) - 1, int(cy + r) + 2)
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r}


def door_open(L, x0, x1):
    """아치 계단형 문: 위 3단은 양쪽에서 1칸씩 좁아진다."""
    if L > DOOR_TOP:
        return set()
    step = {DOOR_TOP - 2: 1, DOOR_TOP - 1: 2, DOOR_TOP: 3}.get(L, 0) if L >= 1 else 99
    if step >= 3 and x1 - x0 + 1 <= 6:
        return set()
    return {x for x in range(x0 + step, x1 - step + 1)}


def window_cells(L, rng_):
    return rng_[0] <= L <= rng_[1]


def school():
    s = B()
    body = ring(X0, Y0, X1, Y1)
    corners = {(x, y) for (x, y) in body if (x < X0 + 2 or x > X1 - 2) and (y < Y0 + 2 or y > Y1 - 2)}
    tower = ring(TX0, TY0, TX1, TY1)
    tcorners = {(x, y) for (x, y) in tower if (x < TX0 + 2 or x > TX1 - 2) and (y < TY0 + 2 or y > TY1 - 2)}

    # 1층 교실 바닥 (갈색 마루): 문으로 들여다보인다
    s.fill(box(X0 + 2, Y0 + 2, X1 - 2, Y1 - 2), 0, WOOD_C, [('2x6', 90), ('2x4', 90), ('2x3', 90), ('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)])
    s.fill(box(TX0 + 2, TY0 + 2, TX1 - 2, TY1 - 2), 0, STONE_C, PAVE, mix=True)

    for L in range(0, WALL + 1):
        cells = set(body) | set(tower)
        # 창 구멍
        for wset, rng_ in ((S1, S1), (S2, S2)):
            if window_cells(L, rng_):
                for wx in FRONT_WX:
                    cells -= {(x, y) for x in range(wx, wx + 4) for y in (Y0, Y0 + 1)}
                for wx in BACK_WX:
                    cells -= {(x, y) for x in range(wx, wx + 4) for y in (Y1 - 1, Y1)}
                for wy in SIDE_WY:
                    cells -= {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(wy, wy + 4)}
        if S2[0] + 1 <= L <= S2[1] - 1:  # 탑 2층 작은 창
            cells -= {(x, y) for x in range(FW // 2 - 1, FW // 2 + 1) for y in (TY0, TY0 + 1)}
        # 문 (탑 앞면 + 탑과 본관 사이 벽 + 본관 앞벽)
        dx = door_open(L, *DOOR)
        cells -= {(x, y) for x in dx for y in (TY0, TY0 + 1)}
        cells -= {(x, y) for x in dx for y in (TY1 - 1, TY1, Y0, Y0 + 1)}

        if L <= BASE:
            s.fill(cells, L, STONE_C, PAVE, mix=True)
            continue
        if L in (BELT, WALL):
            s.fill(cells, L, TRIM_C, [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90)] + TRIM, mix=False)
            continue
        # 흰 모서리 기둥
        s.fill((corners | tcorners) & cells, L, TRIM_C, [('2x2', 0)])
        # 창 아치 (흰색): 창 바로 위 단
        if L in (S1[1] + 1, S2[1] + 1):
            for wx in FRONT_WX:
                for y in (Y0, Y0 + 1):
                    if s.can('arch6', wx - 1, y, L, 90): s.put('arch6', wx - 1, y, L, 90, TRIM_C)
            for wx in BACK_WX:
                for y in (Y1 - 1, Y1):
                    if s.can('arch6', wx - 1, y, L, 90): s.put('arch6', wx - 1, y, L, 90, TRIM_C)
            for wy in SIDE_WY:
                for x in (X0, X0 + 1, X1 - 1, X1):
                    if s.can('arch6', x, wy - 1, L, 0): s.put('arch6', x, wy - 1, L, 0, TRIM_C)
        if L == S2[1]:  # 탑 2층 창 위 작은 아치
            for y in (TY0, TY0 + 1):
                if s.can('arch', FW // 2 - 2, y, L, 90): s.put('arch', FW // 2 - 2, y, L, 90, TRIM_C)
        # 창턱 (흰색): 창 바로 아래 단, 창보다 1칸씩 넓게
        if L in (S1[0] - 1, S2[0] - 1):
            sill = set()
            for wx in FRONT_WX:
                sill |= {(x, y) for x in range(wx - 1, wx + 5) for y in (Y0, Y0 + 1)}
            for wx in BACK_WX:
                sill |= {(x, y) for x in range(wx - 1, wx + 5) for y in (Y1 - 1, Y1)}
            for wy in SIDE_WY:
                sill |= {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(wy - 1, wy + 5)}
            s.fill(sill & cells, L, TRIM_C, [('2x6', 90), ('2x6', 0), ('1x6', 90), ('1x6', 0)] + TRIM)
        # 문틀 (흰색): 문 양옆 1칸 + 아치 위
        dfr = set()
        if dx:
            dfr = {(x, y) for x in (min(dx) - 1, max(dx) + 1) for y in (TY0, TY0 + 1)}
        elif L == DOOR_TOP + 1:
            dfr = {(x, y) for x in range(DOOR[0] - 1, DOOR[1] + 2) for y in (TY0, TY0 + 1)}
        s.fill(dfr & cells, L, TRIM_C, TRIM)
        s.fill(cells, L, WALL_C, WOPT, mix=True)

    # 본관 지붕: 용마루 x 방향, 앞(-y)/뒤(+y) 경사가 단마다 1칸씩 안으로
    L = WALL + 1; k = 0
    while True:
        yl, yr = Y0 + k, Y1 - 1 - k
        if yr - yl < 2:
            break
        rq = random.Random(L)
        for x in range(X0, X1 + 1, 2):
            for yy, rt in ((yl, 0), (yr, 180)):
                if rq.random() < 0.35:
                    s.put('slope12', x, yy, L, rt, ROOF_C); s.put('slope12', x + 1, yy, L, rt, ROOF_C)
                else:
                    s.put('slope', x, yy, L, rt, ROOF_C)
        gab = {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(yl + 2, yr)}
        # 박공 둥근 창 (흰 테두리 + 구멍)
        mid = (Y0 + Y1) // 2
        if WALL + 4 <= L <= WALL + 6:
            gab -= {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(mid - 1, mid + 1)}
        if L in (WALL + 3, WALL + 7):
            s.fill(gab & {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(mid - 2, mid + 2)}, L, TRIM_C, [('2x4', 0), ('2x2', 0), ('1x2', 0)])
        if WALL + 4 <= L <= WALL + 6:
            s.fill(gab & {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in (mid - 2, mid + 1)}, L, TRIM_C, [('2x2', 90), ('1x2', 90), ('1x1', 0)])
        s.fill(gab, L, WALL_C, WOPT, mix=True)
        L += 1; k += 1
    ridge = {(x, y) for x in range(X0, X1 + 1) for y in range(yl, yr + 2)}
    s.fill(ridge, L, TRIM_C, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 90)])
    ridge_top = L

    # 굴뚝 (뒤쪽 경사 위, 회색 돌): 경사 꼭대기 줄에 얹힌다
    cx = X1 - 12
    for LL in range(WALL + 6, ridge_top + 4):
        for x in (cx, cx + 1):
            for y in (Y1 - 7, Y1 - 6):
                if s.can('1x1', x, y, LL, 0):
                    s.put('1x1', x, y, LL, 0, STONE_C)

    # 종루 몸통 (처마 위): 흰 벽 + 앞면 시계
    clock_face = set()
    for L in range(CLOCK[0], CLOCK[1] + 1):
        r = (L - CLOCK[0]) - 2.5
        half = 3 if abs(r) < 2 else 2
        clock_face |= {(x, L) for x in range(FW // 2 - half, FW // 2 + half)}
    hands = {(FW // 2 - 1, L) for L in range(CLOCK[0] + 2, CLOCK[1])} | {(FW // 2, CLOCK[0] + 2)}
    for L in range(WALL + 1, SHAFT_TOP + 1):
        cells = set(tower)
        s.fill(tcorners & cells, L, TRIM_C if L % 2 else WALL_C, [('2x2', 0)])
        if L in (WALL + 8, WALL + 9, WALL + 10) and False:
            pass
        face = {(x, TY0) for (x, LL) in clock_face if LL == L}
        hand = {(x, TY0) for (x, LL) in hands if LL == L}
        for (x, y) in sorted(hand):
            if s.can('1x1', x, y, L, 0): s.put('1x1', x, y, L, 0, WOOD_C)
        s.fill(face, L, "yellow", [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)])
        # 안쪽 내물림 (종 바닥을 받친다)
        if L >= SHAFT_TOP - 3:
            k = L - (SHAFT_TOP - 3) + 1
            cells |= ring(TX0 + 2, TY0 + 2, TX1 - 2, TY1 - 2, th=k) if k < 5 else box(TX0 + 2, TY0 + 2, TX1 - 2, TY1 - 2)
        s.fill(cells, L, TRIM_C, WOPT, mix=True)
    s.fill(box(TX0, TY0, TX1, TY1), BELL_FLOOR, WOOD_C, BIG_FIRST)
    # 종 칸: 모서리 기둥 4개 (4x4), 사이가 열림
    piers = {(x, y) for x in list(range(TX0, TX0 + 4)) + list(range(TX1 - 3, TX1 + 1))
             for y in list(range(TY0, TY0 + 4)) + list(range(TY1 - 3, TY1 + 1))}
    for L in range(BELFRY[0], BELFRY[1] + 1):
        s.fill(piers, L, TRIM_C, [('2x2', 0), ('2x4', 0), ('2x4', 90)])
    # 종 (노랑, 바닥에 얹힘)
    bx, by = FW // 2 - 2, (TY0 + TY1) // 2 - 1
    s.fill(box(bx, by, bx + 3, by + 3), BELFRY[0], "yellow", [('2x4', 0)])
    s.fill(box(bx, by, bx + 3, by + 3), BELFRY[0] + 1, "yellow", [('2x4', 90)])
    s.fill(box(bx + 1, by + 1, bx + 2, by + 2), BELFRY[0] + 2, "yellow", [('2x2', 0)])
    s.fill(box(bx + 1, by + 1, bx + 2, by + 2), BELFRY[0] + 3, "yellow", [('2x2', 0)])
    s.fill(box(bx + 1, by + 1, bx + 2, by + 1), BELFRY[0] + 4, WOOD_C, [('1x2', 90)])
    # 머리 띠: 기둥에서 내밀어 열린 곳을 덮는다 (큰 블록 먼저)
    s.fill(ring(TX0, TY0, TX1, TY1), CAP, TRIM_C, BIG_FIRST)
    # 사각뿔 지붕 (빨강)
    L = CAP + 1; k = 0
    while True:
        a0, a1 = TX0 + k, TX1 - 1 - k
        b0, b1 = TY0 + k, TY1 - 1 - k
        if a1 - a0 < 2:
            break
        for x in range(a0, a1 + 1, 2):
            s.put('slope', x, b0, L, 0, ROOF_C)
            s.put('slope', x, b1, L, 180, ROOF_C)
        for y in range(b0 + 2, b1, 2):
            s.put('slope', a0, y, L, 270, ROOF_C)
            s.put('slope', a1, y, L, 90, ROOF_C)
        L += 1; k += 1
    s.fill(box(a0, b0, a1 + 1, b1 + 1), L, ROOF_C, [('2x2', 0), ('1x2', 0), ('1x1', 0)])
    s.put('column', FW // 2 - 1, (TY0 + TY1) // 2, L + 1, 0, "yellow")
    s.put('column', FW // 2 - 1, (TY0 + TY1) // 2, L + 2, 0, "yellow")
    return s


def yard(s, target):
    r = random.Random(9)
    # 문 앞 돌계단 + 광장 + 길
    s.fill(box(DOOR[0] - 1, TY0 - 3, DOOR[1] + 1, TY0 - 1), 0, STONE_C, PAVE, mix=True)
    s.fill(box(DOOR[0], TY0 - 2, DOOR[1], TY0 - 1), 1, STONE_C, [('2x3', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)])
    plaza = box(30, 4, 69, TY0 - 4)
    hop = {}
    hx, hy = 34, 6
    for i, (dx, dy) in enumerate([(0, 0), (0, 2), (-1, 4), (1, 4), (0, 6), (-1, 8), (1, 8), (0, 10)]):
        for cx in range(hx + dx * 2, hx + dx * 2 + 2):
            for cy in range(hy + dy, hy + dy + 2):
                hop[(cx, cy)] = "white" if i % 2 else "yellow"
    for c in ("white", "yellow"):
        s.fill({p for p, cc in hop.items() if cc == c}, 0, c, [('2x2', 0), ('1x2', 0), ('1x1', 0)])
    s.fill(plaza, 0, STONE_C, PAVE, mix=True)
    s.fill(box(DOOR[0] - 1, 0, DOOR[1] + 1, 3), 0, STONE_C, PAVE, mix=True)
    # 앞 화단 (본관 앞벽 따라): 초록 띠 + 꽃
    beds = box(X0 + 1, Y0 - 3, TX0 - 2, Y0 - 2) | box(TX1 + 2, Y0 - 3, X1 - 1, Y0 - 2)
    s.fill(beds, 0, LEAF_C, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)])
    for i, x in enumerate(sorted({x for x, _ in beds})):
        if x % 2 == 0:
            y = Y0 - 3 + (x // 2) % 2
            s.put('1x1', x, y, 1, 0, ("red", "yellow", "white")[(x // 2) % 3])
    # 울타리: 흰 기둥 2단 + 갈색 가로대 (앞은 문 자리 비움)
    posts = []
    for x in range(4, FW - 4, 6):
        if DOOR[0] - 3 <= x <= DOOR[1] + 3:
            continue
        posts.append((x, 2, 'x'))
    for (x, y, ax) in posts:
        if not s.can('column', x, y, 0, 0):
            continue
        s.put('column', x, y, 0, 0, TRIM_C); s.put('column', x, y, 1, 0, TRIM_C)
        rot = 90 if ax == 'x' else 0
        if s.can('1x6', x, y, 2, rot):
            s.put('1x6', x, y, 2, rot, WOOD_C)
        else:
            s.put('1x1', x, y, 2, 0, WOOD_C)
    # 옆·뒤 낮은 돌담 (회색, 2칸 두께 3단, 위 1단은 이끼 낀 듯 초록 섞음 없이 회색)
    wall = box(2, 4, 3, FD - 3) | box(FW - 4, 4, FW - 3, FD - 3) | box(2, FD - 4, FW - 3, FD - 3)
    for LL in range(0, 3):
        s.fill(wall, LL, STONE_C, PAVE, mix=True, seed=LL)
    # 장작더미 (교실 난로용, 왼쪽 옆마당): 갈색 통나무를 엇갈려 쌓음
    for (wx, wy) in ((X0 - 6, Y0 + 4), (X0 - 6, Y0 + 18)):
        for LL in range(0, 6):
            rot = 0 if LL % 2 == 0 else 90
            for i in range(0, 4, 2) if rot == 0 else range(0, 6, 2):
                if rot == 0 and s.can('2x6', wx + i, wy, LL, 0): s.put('2x6', wx + i, wy, LL, 0, WOOD_C)
                if rot == 90 and s.can('2x4', wx, wy + i, LL, 90): s.put('2x4', wx, wy + i, LL, 90, WOOD_C)
    # 나무 3그루 (갈색 줄기 + 초가을 잎: 초록에 노랑·빨강 섞임)
    for (tx, ty) in ((16, 12), (83, 12), (12, 74)):
        for LL in range(0, 7):
            s.put('2x2', tx, ty, LL, 0, WOOD_C)
        for LL, rad in ((7, 3.2), (8, 4.6), (9, 5.0), (10, 4.6), (11, 3.6), (12, 2.2)):
            cells = disc(tx + 1, ty + 1, rad)
            rr = random.Random(LL * 31 + tx)
            auto = {c for c in cells if rr.random() < 0.18}
            for c, col in (("yellow", None), ("red", None)):
                pass
            s.fill({c for c in auto if (c[0] + c[1] + LL) % 3 == 0}, LL, "yellow", [('1x2', 0), ('1x1', 0)])
            s.fill({c for c in auto if (c[0] + c[1] + LL) % 3 == 1}, LL, "red", [('1x1', 0)])
            s.fill(cells, LL, LEAF_C, [('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x2', 0), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
    # 벤치 (광장 양옆): 회색 다리 + 갈색 판
    for (bx, by) in ((24, 8), (72, 8)):
        for y in (by, by + 5):
            s.put('2x2' if False else '1x1', bx, y, 0, 0, STONE_C)
            s.put('1x1', bx + 1, y, 0, 0, STONE_C)
        s.put('2x6', bx, by, 1, 0, WOOD_C)
    # 뒷마당 텃밭: 갈색 흙 두둑 + 초록 싹
    for i, x in enumerate(range(58, 82, 3)):
        for y0 in (Y1 + 4, Y1 + 11):
            s.put('2x6', x, y0, 0, 0, WOOD_C)
            for y in range(y0, y0 + 6, 2):
                s.put('1x1', x + (y // 2) % 2, y, 1, 0, LEAF_C if (x + y) % 4 else "yellow")
    # 마당 풀 (초록 1x1): 개수로 총 블록 수를 정확히 맞춘다
    lawn = [(x, y) for x in range(6, FW - 6) for y in range(5, FD - 5)
            if not (X0 - 2 <= x <= X1 + 2 and Y0 - 4 <= y <= Y1 + 2)
            and not (TX0 - 2 <= x <= TX1 + 2 and TY0 - 4 <= y <= Y0)
            and not (28 <= x <= 71 and y <= TY0 - 2)
            and not (DOOR[0] - 2 <= x <= DOOR[1] + 2)]
    free = [c for c in lawn if not s.occ(c[0], c[1], 0)]
    r.shuffle(free)
    base_n = len(s.steps)
    k = 0
    while len(s.steps) < target and k < len(free):
        x, y = free[k]; k += 1
        if r.random() < 0.55 or len(s.steps) >= target - 0:
            s.put('1x1', x, y, 0, 0, LEAF_C)
    if len(s.steps) != target:
        raise SystemExit(f"풀로 맞추기 실패: {len(s.steps)} (풀 전 {base_n}, 목표 {target})")
    return s


if False:
    s = school()
    n0 = len(s.steps)
    print("school", n0)
    print(Counter(b.color for b in s.steps))
    print("max layer", max(b.layer for b in s.steps))
    yard(s, 0)


def build_new_a():
    s = yard(school(), TARGET)
    assert not st.unstable_blocks(s.g), "재건 A 에 떠 있는 블록"
    order = sorted(s.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]


def _edge(b):
    """바깥일수록 큰 값: 같은 층은 바깥에서 안쪽으로 쌓는다 (CLAUDE.md 5장). 부지 중심 기준."""
    x, y = b.pos[0], b.pos[1]
    return max(abs(x + 0.5 - FW / 2) / FW, abs(y + 0.5 - FD / 2) / FD)


AGING_SEED = 9
BODY = (X0, Y0, X1, Y1)
TOWER = (TX0, TY0, TX1, TY1)


def _inbox(x, y, bx):
    return bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]


def _center(b):
    c = b.cells()
    return sum(p[0] for p in c) / len(c) + 0.5, sum(p[1] for p in c) / len(c) + 0.5


def ruin_plan(g):
    """무너뜨릴 블록 id 집합 (받침을 잃은 블록은 뒤에서 함께 떨어진다)."""
    rnd = random.Random(AGING_SEED)
    cut = set()
    for b in g.blocks.values():
        cx, cy = _center(b)
        L = b.layer
        n = rnd.uniform(-1.2, 1.2)
        in_body = _inbox(cx, cy, (X0, Y0, X1 + 1, Y1 + 1))
        in_tower = _inbox(cx, cy, (TX0, TY0, TX1 + 1, TY1 + 1))
        # 1) 종루 윗부분: 종 칸과 지붕이 무너짐 (왼쪽 기둥이 조금 더 남음)
        if in_tower and L >= SHAFT_TOP - 4 + (TX1 + 1 - cx) * 0.45 + n:
            cut.add(b.id)
        # 2) 본관 오른쪽 앞 모서리: 2층까지 계단형으로 무너짐
        if in_body:
            dist = math.hypot((X1 + 1 - cx) * 0.9, (cy - Y0) * 1.3)
            if L >= 5 + dist * 0.62 + n:
                cut.add(b.id)
        # 3) 왼쪽 박공 윗부분
        if in_body and cx <= X0 + 3 and L >= RIDGE - 9 + abs(cy - (Y0 + Y1) / 2) * 0.25 + n:
            cut.add(b.id)
        # 4) 오른쪽 지붕 내려앉음 (뒤쪽 경사 오른쪽 절반)
        if in_body and L > WALL and cx > X0 + W * 0.62 and cy > (Y0 + Y1) / 2 and rnd.random() < 0.8:
            cut.add(b.id)
    # 5) 지붕 구멍 3곳
    for hx, hy, hr in ((X0 + 16, Y0 + 9, 5.0), (X0 + 36, Y1 - 10, 4.2), (X0 + 26, Y0 + 15, 3.4)):
        for b in g.blocks.values():
            cx, cy = _center(b)
            if b.layer > WALL and (cx - hx) ** 2 + (cy - hy) ** 2 < (hr + rnd.uniform(-0.8, 0.8)) ** 2:
                cut.add(b.id)
    # 6) 벽·지붕 곳곳 빠진 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    for b in g.blocks.values():
        cx, cy = _center(b)
        if b.layer > BASE and (_inbox(cx, cy, (X0, Y0, X1 + 1, Y1 + 1)) or _inbox(cx, cy, (TX0, TY0, TX1 + 1, TY1 + 1))):
            if rnd.random() < 0.04 * (0.5 + b.layer / top):
                cut.add(b.id)
    # 7) 울타리 절반 쓰러짐, 벤치 판 떨어짐, 돌담 윗단 군데군데
    for b in g.blocks.values():
        if b.layer == 2 and b.color == WOOD_C and b.pos[1] == 2 and rnd.random() < 0.55:
            cut.add(b.id)
        if b.type == 'column' and b.layer == 1 and b.pos[1] == 2 and rnd.random() < 0.35:
            cut.add(b.id)
        if b.type == '2x6' and b.layer == 1 and b.color == WOOD_C and b.pos[1] < TY0:
            cut.add(b.id)
        if b.color == STONE_C and b.layer == 2 and not _inbox(b.pos[0], b.pos[1], (5, 5, FW - 6, FD - 6)) and rnd.random() < 0.3:
            cut.add(b.id)
    return cut


def _drop(g, ids):
    """ids 와, 그 때문에 받침을 잃은 블록을 모두 뺀다. 뺀 블록 목록."""
    out = []
    for i in sorted(ids, key=lambda i: -g.blocks[i].layer):
        if i in g.blocks:
            out.append(g.remove(i))
    while True:
        un = st.unstable_blocks(g)
        if not un:
            return out
        for i in un:
            out.append(g.remove(i))


def _fits(g, nb, avoid=None):
    for x, y in nb.cells():
        if not (0 <= x < FW and 0 <= y < FD) or (x, y, nb.layer) in g.occ:
            return False
        if avoid and avoid(x, y):
            return False
    if nb.layer == 0:
        return True
    return any((x, y, nb.layer - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, nb.layer - 1)]].top_contact()
               for x, y in nb.bottom_contact())


def place_debris(g, fallen, rnd):
    """떨어진 블록을 무너진 자리 가까이에 더미로 쌓는다. 실내(지붕 구멍)는 교실 바닥 위, 나머지는 벽 바깥."""
    walls = lambda x, y: (_inbox(x, y, BODY) and not _inbox(x, y, (X0 + 2, Y0 + 2, X1 - 2, Y1 - 2))) or \
        (_inbox(x, y, TOWER) and not _inbox(x, y, (TX0 + 2, TY0 + 2, TX1 - 2, TY1 - 2)))
    door_path = lambda x, y: DOOR[0] - 1 <= x <= DOOR[1] + 1 and y < Y0 + 6
    failed = []
    for b in sorted(fallen, key=lambda b: (b.type != 'column', -b.layer)):
        cx, cy = _center(b)
        inside = _inbox(cx, cy, (X0 + 2, Y0 + 2, X1 - 1, Y1 - 1))
        if not inside:  # 바깥으로 밀어낸다: 가장 가까운 벽 바깥 2~9칸
            if _inbox(cx, cy, (TX0, TY0, TX1 + 1, TY1 + 1)):
                cy = TY0 - rnd.uniform(4, 12); cx += rnd.uniform(-6, 6)
            elif _inbox(cx, cy, (X0, Y0, X1 + 1, Y1 + 1)) or b.layer > 3:
                d = {"l": cx - X0, "r": X1 + 1 - cx, "f": cy - Y0, "b": Y1 + 1 - cy}
                side = min(d, key=d.get)
                k = rnd.uniform(2, 9)
                if side == "l": cx = X0 - k
                elif side == "r": cx = X1 + 1 + k
                elif side == "f": cy = Y0 - k
                else: cy = Y1 + 1 + k
                cx += rnd.uniform(-3, 3); cy += rnd.uniform(-3, 3)
        avoid = (lambda x, y: walls(x, y) or door_path(x, y)) if not inside else (lambda x, y: not _inbox(x, y, (X0 + 2, Y0 + 2, X1 - 2, Y1 - 2)))
        done = False
        for rad in range(0, 14):
            for _ in range(10 + rad * 6):
                px = int(cx + rnd.uniform(-rad, rad)); py = int(cy + rnd.uniform(-rad, rad))
                for L in range(0, 7):
                    nb = Block(b.id, b.type, b.color, (px, py, L), rnd.choice((0, 90, 180, 270)))
                    if any((x, y, L) in g.occ for x, y in nb.cells()):
                        continue
                    if _fits(g, nb, avoid):
                        g.place(nb); done = True
                    break
                if done:
                    break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def build_old(steps):
    g = Grid()
    for b in steps:
        g.place(Block(b.id, b.type, b.color, b.pos, b.rot))
    rnd = random.Random(AGING_SEED + 1)
    fallen = _drop(g, ruin_plan(g))
    failed = place_debris(g, fallen, rnd)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    p = aging.AgingParams(seed=AGING_SEED)
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    print(f"무너진 블록 {len(fallen)}개 ({len(fallen) / len(steps):.0%})")
    return h


if __name__ == "__main__" and "--dry" in sys.argv:
    steps = build_new_a()
    print("new_A", len(steps), "max layer", max(b.layer for b in steps))
    print("색", Counter(b.color for b in steps).most_common())
    print("종류", Counter(b.type for b in steps).most_common())
    print("1x1 green", sum(1 for b in steps if b.type == '1x1' and b.color == 'green'))
    ok, bad = st.build_order_stable(steps)
    print("build order stable", ok, bad)
    g = Grid()
    for b in steps: g.place(b)
    old = build_old(steps)
    json.dump({"steps": [b.to_dict() | {"i": b.id} for b in steps]}, open("/tmp/p9_new.json", "w"))
    json.dump({"blocks": old.to_list()}, open("/tmp/p9_old.json", "w"))


PARTS = [("tower_top", "종루 윗부분"), ("roof_f", "앞 지붕"), ("roof_b", "뒤 지붕"), ("gable_l", "왼 박공"), ("gable_r", "오른 박공"),
         ("tower", "종루 아래"), ("wall_f", "앞벽"), ("wall_b", "뒷벽"), ("wall_l", "왼벽"), ("wall_r", "오른벽"),
         ("inside", "실내"), ("base", "기단"), ("fence", "울타리·돌담"), ("yard", "마당")]


def part_of(b):
    cx, cy = _center(b)
    L = b.layer
    if _inbox(cx, cy, (TX0, TY0, TX1 + 1, TY1 + 1)):
        return "tower_top" if L > WALL else "tower"
    if not _inbox(cx, cy, (X0, Y0, X1 + 1, Y1 + 1)):
        fence = cx < 5 or cx > FW - 5 or cy < 4 or cy > FD - 5
        return "fence" if fence else "yard"
    ym = (Y0 + Y1 + 1) / 2
    if L > WALL:
        if b.type in ("slope", "slope12") or L == RIDGE or not (cx <= X0 + 2 or cx >= X1 - 1):
            return "roof_f" if cy < ym else "roof_b"
        return "gable_l" if cx < FW / 2 else "gable_r"
    if L <= BASE:
        ring_ = cx <= X0 + 2 or cx >= X1 - 1 or cy <= Y0 + 2 or cy >= Y1 - 1
        return "base" if ring_ else "inside"
    if cx <= X0 + 2: return "wall_l"
    if cx >= X1 - 1: return "wall_r"
    if cy <= Y0 + 2: return "wall_f"
    if cy >= Y1 - 1: return "wall_b"
    return "inside"


def main():
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    steps = build_new_a()
    old = build_old(steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    assert supply == demand, "자급 실패"
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = json.loads((out / "plot.json").read_text(encoding="utf-8"))
    pj.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    save_json(out / "plot.json", pj)
    groups = {k: [] for k, _ in PARTS}
    for b in old.blocks.values():
        groups[part_of(b)].append(b.id)
    plist = [{"id": k, "name": n, "sp": 1, "blocks": sorted(groups[k])} for k, n in PARTS if groups[k]]
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)}  new_A {len(steps)}")


if __name__ == "__main__" and "--dry" not in sys.argv:
    main()
