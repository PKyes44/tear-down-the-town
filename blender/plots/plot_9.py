"""부지 9 "벽돌 학교" 생성기 (CLAUDE.md 5장 데이터 산출물). 2026-12-20 재설계: design/BUILDING_BRIEF.md
(부지 70% 이상 덮기, 2~3층, 가파른 맞배지붕, 굴뚝, 길 쪽에 붙임, 한 겹 벽) + 색 v6 (blender/town/recolor.py 9번).

  python -I blender/plots/plot_9.py            -> export/plots/plot_9/{old,new_A,parts}.json + plot.json supply 갱신
  python -I blender/plots/plot_9.py --dry      -> 숫자만 출력, /tmp/p9_{new,old}.json (프리뷰용)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
재건 A = 붉은 벽돌 2층 학교: 길 쪽 본관(크림 회반죽 내민 2층 + 창 화분) + 뒤로 뻗은 양쪽 날개 + 가운데 강당,
지붕은 묵은 기와, 용마루 가운데 작은 종탑, 굴뚝 2개, 뒷마당(날개 사이) 운동장.
폐허(old) = 같은 블록을 무너뜨리고 빠진 블록을 무너진 자리 근처에 쌓아 둔 것 (철거한 블록 그대로 재건).
로컬 좌표: 정면(문) = -y. 마을 배치(facing 180)는 plot.json 이 맡는다.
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
FW, FD = 100, 88                 # 부지 격자 = 19.0 x 16.7 m

# 색 (v6: 붉은 벽돌 + 크림 돌림띠 + 묵은 기와. 바탕 공유색 = 돌 회색, 나무 갈색, 정원 초록)
BRICK, TRIM, ROOF, STONE, WOOD, LEAF, BELL = "barn_red", "cream", "tile_dark", "gray", "brown", "green", "yellow"

# 본관 (길 쪽): 1층 벽은 y=MY0, 2층은 1칸 내민 y=MY0-1 (크림 회반죽)
MX0, MX1 = 5, 94
MY0, MY1 = 4, 39
JETTY = 12                       # 내민 2층 받침 띠 (갈색 보)
WALL = 23                        # 처마 크림 띠 = 벽 꼭대기 단 (24단, 5.5 m)
G1 = (4, 9)                     # 1층 창 단
G2 = (15, 20)                    # 2층 창 단
DOOR = (47, 52)
DOOR_TOP = 9
FRONT_WX = [9, 17, 25, 33, 41]
FRONT_WX = FRONT_WX + [MX0 + MX1 + 1 - 4 - x for x in FRONT_WX]
FRONT_WX2 = FRONT_WX + [48]                       # 2층은 문 위에도 창
MAIN_SIDE_WY = [10, 20, 30]
# 뒤 날개 2개 (본관 뒤벽에 붙음) + 가운데 강당 (1층)
WINGS = [(5, 32), (67, 94)]
WY0, WY1 = MY1 + 1, 82
WING_SIDE_WY = [46, 56, 66, 74]
HALL = (38, 61, MY1 + 1, 63)
HWALL = 13
RIDGE_L = WALL + 1 + next(k for k in range(99) if (MY1 - k) - (MY0 - 2 + k) < 2)  # 본관 용마루 덮개 단
CHIMNEYS = [(12, 26), (86, 26)]                   # 2x3 굴뚝 (x, y) — 땅에서 올라와 뒤 경사로 나옴

FILL1 = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
BIG_FIRST = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0),
             ('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
PAVE = [('2x3', 0), ('2x3', 90), ('2x2', 0), ('2x4', 0), ('2x4', 90), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
TRIM1 = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]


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


def line_x(x0, x1, y):
    return {(x, y) for x in range(x0, x1 + 1)}


def line_y(x, y0, y1):
    return {(x, y) for y in range(y0, y1 + 1)}


def box(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def disc(cx, cy, r):
    return {(x, y) for x in range(int(cx - r) - 1, int(cx + r) + 2) for y in range(int(cy - r) - 1, int(cy + r) + 2)
            if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r}


def door_cols(L):
    """아치 계단형 문 (6칸): 위 3단은 양쪽에서 1칸씩 좁아진다."""
    if L < 2 or L > DOOR_TOP:
        return set()
    step = {DOOR_TOP - 2: 1, DOOR_TOP - 1: 2, DOOR_TOP: 3}.get(L, 0)
    return set(range(DOOR[0] + step, DOOR[1] - step + 1))


def main_back_pos(L):
    """본관 뒤 경사(rot 180)가 L단에서 놓이는 y (y..y+1 차지)."""
    return MY1 - (L - WALL - 1)


def slope_row_x(s, x0, x1, y, L, rot, rnd):
    """x0..x1 (짝수 칸) 에 y 줄 경사 한 줄. 막히면 작은 경사 2개, 그것도 막히면 건너뜀."""
    for x in range(x0, x1 + 1, 2):
        if rnd.random() >= 0.0 and s.can('slope', x, y, L, rot):
            s.put('slope', x, y, L, rot, ROOF); continue
        for xx in (x, x + 1):
            if s.can('slope12', xx, y, L, rot):
                s.put('slope12', xx, y, L, rot, ROOF)


def slope_col_y(s, x, y_lo, y_hi, L, rot, lead_first):
    """x 열 (x..x+1) 에 y_lo..y_hi 경사 (rot 270/90). 남는 1칸은 lead_first 면 y_lo, 아니면 y_hi 에 작은 경사."""
    n = y_hi - y_lo + 1
    ys = list(range(y_lo + (1 if (n % 2 and lead_first) else 0), y_hi, 2))
    for y in ys:
        if s.can('slope', x, y, L, rot):
            s.put('slope', x, y, L, rot, ROOF)
    if n % 2:
        y = y_lo if lead_first else y_hi
        if s.can('slope12', x, y, L, rot):
            s.put('slope12', x, y, L, rot, ROOF)


def walls_layer(s, L, cells, color, opts=FILL1):
    s.fill(cells, L, color, opts, mix=True)


def window_cut(cells, L):
    """창 구멍을 뺀다."""
    out = set(cells)
    for lo, hi, xs in ((G1[0], G1[1], FRONT_WX), (G2[0], G2[1], FRONT_WX2)):
        if lo <= L <= hi:
            y = MY0 if L <= JETTY else MY0 - 1
            for wx in xs:
                out -= line_x(wx, wx + 3, y)
            for wy in MAIN_SIDE_WY:
                out -= {(MX0, y_) for y_ in range(wy, wy + 4)} | {(MX1, y_) for y_ in range(wy, wy + 4)}
            for (a0, a1) in WINGS:
                for wy in WING_SIDE_WY:
                    out -= {(a0, y_) for y_ in range(wy, wy + 4)} | {(a1, y_) for y_ in range(wy, wy + 4)}
                for wx in (a0 + 5, a1 - 8):
                    out -= line_x(wx, wx + 3, WY1)
    return out


def school():
    s = B()
    rnd = random.Random(9)
    # ---- 평면 (한 겹 벽) ----
    main_lo = line_x(MX0, MX1, MY0) | line_y(MX0, MY0, MY1) | line_y(MX1, MY0, MY1) | line_x(MX0, MX1, MY1)
    main_hi = line_x(MX0, MX1, MY0 - 1) | line_y(MX0, MY0 - 1, MY1) | line_y(MX1, MY0 - 1, MY1) | line_x(MX0, MX1, MY1)
    wings = set()
    for (a0, a1) in WINGS:
        wings |= line_y(a0, WY0, WY1) | line_y(a1, WY0, WY1) | line_x(a0, a1, WY1)
    hx0, hx1, hy0, hy1 = HALL
    hall = line_y(hx0, hy0, hy1) | line_y(hx1, hy0, hy1) | line_x(hx0, hx1, hy1)
    hall_open = lambda L: set(range(46, 54)) if 2 <= L <= 8 else set()   # 강당 뒤 문 (운동장)
    quoins = [(MX0, MY0), (MX1, MY0), (MX0, MY1), (MX1, MY1)] + [(a, WY1) for w in WINGS for a in w]
    chim = set()
    for cx, cy in CHIMNEYS:
        chim |= box(cx, cy, cx + 1, cy + 2)

    for L in range(0, WALL + 1):
        cells = (main_lo if L <= JETTY else main_hi) | wings
        if L <= HWALL:
            cells |= hall
        cells = window_cut(cells, L)
        cells -= {(x, MY0) for x in door_cols(L)}
        if L <= HWALL:
            cells -= {(x, hy1) for x in hall_open(L)}
            if 3 <= L <= 8:
                cells -= line_x(41, 44, hy1) | line_x(55, 58, hy1)
        # 굴뚝 (땅에서 올라옴, 벽돌)
        s.fill(chim, L, BRICK, [('2x3', 0), ('1x3', 0), ('1x1', 0)])
        if L <= 1:
            s.fill(cells, L, STONE, PAVE + FILL1, mix=True)
            continue
        if L == JETTY:  # 내민 2층 받침: 앞은 갈색 보 (2칸 깊이), 나머지는 크림 띠
            s.fill(line_x(MX0, MX1, MY0 - 1) | line_x(MX0, MX1, MY0), L, WOOD, [('1x2', 0)])
            s.fill(cells, L, TRIM, TRIM1)
            continue
        if L == WALL or (L == HWALL and False):
            s.fill(cells, L, TRIM, TRIM1)
            continue
        if L == HWALL:
            s.fill(hall & cells, L, TRIM, TRIM1)
        # 창 위 아치 / 창턱 (1층 크림 아치, 2층 앞은 갈색 화분 창턱)
        if L == G1[1] + 1:
            for wx in FRONT_WX:
                if s.can('arch6', wx - 1, MY0, L, 90): s.put('arch6', wx - 1, MY0, L, 90, TRIM)
        if L == G1[0] - 1:
            for wx in FRONT_WX:
                s.fill(line_x(wx - 1, wx + 4, MY0) & cells, L, TRIM, [('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)])
        if L == G2[0] - 1:  # 2층 앞 창 화분 (2칸 깊이 갈색 상자, 벽에 얹혀 앞으로 내밈)
            for wx in FRONT_WX2:
                if s.can('2x6', wx - 1, MY0 - 2, L, 90):
                    s.put('2x6', wx - 1, MY0 - 2, L, 90, WOOD)
        if L == G2[1] + 1:
            for wx in FRONT_WX2:
                s.fill(line_x(wx - 1, wx + 4, MY0 - 1) & cells, L, WOOD, [('1x6', 90), ('1x4', 90), ('1x2', 90)])
        for (a0, a1) in WINGS:
            for wy in WING_SIDE_WY:
                for x in (a0, a1):
                    if L in (G1[1] + 1, G2[1] + 1) and s.can('arch6', x, wy - 1, L, 0): s.put('arch6', x, wy - 1, L, 0, TRIM)
                    if L in (G1[0] - 1, G2[0] - 1): s.fill(line_y(x, wy - 1, wy + 4) & cells, L, TRIM, [('1x6', 0), ('1x4', 0), ('1x2', 0)])
            for wx in (a0 + 5, a1 - 8):
                if L in (G1[1] + 1, G2[1] + 1) and s.can('arch6', wx - 1, WY1, L, 90): s.put('arch6', wx - 1, WY1, L, 90, TRIM)
                if L in (G1[0] - 1, G2[0] - 1): s.fill(line_x(wx - 1, wx + 4, WY1) & cells, L, TRIM, [('1x6', 90), ('1x4', 90), ('1x2', 90)])
        for wy in MAIN_SIDE_WY:
            for x in (MX0, MX1):
                if L in (G1[1] + 1, G2[1] + 1) and s.can('arch6', x, wy - 1, L, 0): s.put('arch6', x, wy - 1, L, 0, TRIM)
                if L in (G1[0] - 1, G2[0] - 1): s.fill(line_y(x, wy - 1, wy + 4) & cells, L, TRIM, [('1x6', 0), ('1x4', 0), ('1x2', 0)])
        # 문틀 (크림)
        dc = door_cols(L)
        if dc:
            s.fill({(min(dc) - 1, MY0), (max(dc) + 1, MY0)} & cells, L, TRIM, [('1x1', 0)])
        elif L == DOOR_TOP + 1:
            s.fill(line_x(DOOR[0] - 1, DOOR[1] + 1, MY0) & cells, L, TRIM, [('1x4', 90), ('1x2', 90), ('1x1', 0)])
        # 모서리 돌 (크림, 단마다 방향 엇갈림) — 벽돌 부분만
        if L < JETTY or L < WALL:
            for (qx, qy) in quoins:
                if L > JETTY and qy == MY0:
                    continue
                dx = 1 if qx < FW / 2 else -1
                dy = 1 if qy < FD / 2 else -1
                cs = [(qx + dx * i, qy) for i in range(3)] if L % 2 else [(qx, qy + dy * i) for i in range(3)]
                s.fill(set(cs) & cells, L, TRIM, [('1x3', 90 if L % 2 else 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
        if L > JETTY:  # 2층 앞면: 크림 회반죽 + 창 사이 갈색 기둥 (목골조)
            front = line_x(MX0, MX1, MY0 - 1) & cells
            posts = {(wx - 2, MY0 - 1) for wx in FRONT_WX2} | {(wx + 5, MY0 - 1) for wx in FRONT_WX2} | {(MX0, MY0 - 1), (MX1, MY0 - 1)}
            s.fill(posts & front, L, WOOD, [('1x1', 0)])
            s.fill(front, L, TRIM, FILL1, mix=True)
        walls_layer(s, L, cells, BRICK)
    # 강당 위 (HWALL 위 단): 본관 벽만 계속 — 위 루프에서 처리됨

    # ---- 본관 지붕: 용마루 x 방향, 가파른 경사 (1단에 1칸), 처마 1칸 돌출 ----
    L = WALL + 1; k = 0
    while True:
        yf, yb = MY0 - 2 + k, MY1 - k
        if yb - yf < 2:
            break
        s.fill(chim, L, BRICK, [('2x3', 0), ('1x3', 0), ('1x1', 0)])
        slope_row_x(s, MX0 - 1, MX1 + 1, yf, L, 0, rnd)
        slope_row_x(s, MX0 - 1, MX1 + 1, yb, L, 180, rnd)
        gab = {(x, y) for x in (MX0, MX1) for y in range(yf + 2, yb)}
        ym = (MY0 + MY1) // 2
        if WALL + 5 <= L <= WALL + 7:   # 박공 둥근 창
            gab -= {(x, y) for x in (MX0, MX1) for y in range(ym - 1, ym + 1)}
        if L in (WALL + 4, WALL + 8):
            s.fill(gab & {(x, y) for x in (MX0, MX1) for y in range(ym - 2, ym + 2)}, L, TRIM, [('1x4', 0), ('1x2', 0)])
        if WALL + 5 <= L <= WALL + 7:
            s.fill(gab & {(x, y) for x in (MX0, MX1) for y in (ym - 2, ym + 1)}, L, TRIM, [('1x1', 0)])
        s.fill(gab, L, BRICK, FILL1, mix=True)
        L += 1; k += 1
    RIDGE = L
    assert RIDGE == RIDGE_L
    s.fill(box(MX0 - 1, yf, MX1 + 1, yb + 1), L, ROOF, [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)])
    # 굴뚝 위쪽 + 갓 + 굴뚝 단지
    for LL in range(RIDGE, RIDGE + 5):
        s.fill(chim, LL, BRICK, [('2x3', 0), ('1x3', 0), ('1x1', 0)])
    for cx, cy in CHIMNEYS:
        s.fill(box(cx, cy, cx + 1, cy + 2), RIDGE + 5, TRIM, [('2x3', 0)])
        s.put('column', cx, cy, RIDGE + 6, 0, ROOF); s.put('column', cx + 1, cy + 2, RIDGE + 6, 0, ROOF)

    # ---- 날개·강당 지붕: 용마루 y 방향, 본관 뒤 경사와 골(valley)로 만난다 ----
    def wing_roof(a0, a1, top_wall, y_back, first_L, start_fn):
        L = first_L; k = 0
        while True:
            xl, xr = a0 - 1 + k, a1 - k
            if xr - xl < 2:
                break
            y0 = start_fn(L)
            for x, rot in ((xl, 270), (xr, 90)):
                slope_col_y(s, x, y0, y_back + 1, L, rot, lead_first=(L == first_L))
            gab = {(x, y_back) for x in range(xl + 2, xr)}
            s.fill(gab, L, BRICK, FILL1, mix=True)
            L += 1; k += 1
        s.fill(box(xl, start_fn(L), xr + 1, y_back + 1), L, ROOF, [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)])
        return L

    valley = lambda L: (MY1 + 1) if L <= WALL else main_back_pos(L) + 2
    for (a0, a1) in WINGS:
        wing_roof(a0, a1, WALL, WY1, WALL + 1, valley)
    wing_roof(hx0, hx1, HWALL, hy1, HWALL + 1, valley)

    # ---- 용마루 종탑 (크림 기둥 4개 + 노란 종 + 묵은 기와 작은 맞배) ----
    yr0 = yf - 1
    bx0, bx1, by0, by1 = 46, 53, yr0, yr0 + 4
    s.fill(box(bx0, by0, bx1, by1), RIDGE + 1, TRIM, BIG_FIRST)
    piers = box(bx0, by0, bx0 + 1, by0 + 1) | box(bx1 - 1, by0, bx1, by0 + 1) | box(bx0, by1 - 1, bx0 + 1, by1) | box(bx1 - 1, by1 - 1, bx1, by1)
    for LL in range(RIDGE + 2, RIDGE + 7):
        s.fill(piers, LL, TRIM, [('2x2', 0)])
    s.fill(box(49, by0 + 1, 50, by0 + 2), RIDGE + 2, BELL, [('2x2', 0)])
    s.fill(box(49, by0 + 1, 50, by0 + 2), RIDGE + 3, BELL, [('2x2', 0)])
    s.put('column', 49, by0 + 1, RIDGE + 4, 0, BELL)
    s.fill(box(bx0, by0, bx1, by1), RIDGE + 7, TRIM, BIG_FIRST)
    L = RIDGE + 8; k = 0
    while True:
        xl, xr = bx0 - 1 + k, bx1 - k
        if xr - xl < 2:
            break
        for x, rot in ((xl, 270), (xr, 90)):
            slope_col_y(s, x, by0 - 1, by1 + 1, L, rot, lead_first=False)
        s.fill({(x, y) for x in range(xl + 2, xr) for y in (by0, by1)}, L, TRIM, [('1x2', 90), ('1x1', 0)])
        L += 1; k += 1
    s.fill(box(xl, by0 - 1, xr + 1, by1 + 1), L, ROOF, [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)])
    s.ridge = RIDGE
    return s


def tree(s, tx, ty, h=6):
    for LL in range(0, h):
        s.put('2x2', tx, ty, LL, 0, WOOD)
    for i, (dL, rad) in enumerate(((0, 3.0), (1, 4.4), (2, 4.8), (3, 4.4), (4, 3.4), (5, 2.0))):
        LL = h + dL
        cells = disc(tx + 1, ty + 1, rad)
        rr = random.Random(LL * 31 + tx * 7 + ty)
        auto = {c for c in cells if rr.random() < 0.22}
        s.fill({c for c in auto if (c[0] + c[1] + LL) % 2 == 0}, LL, "yellow", [('1x2', 0), ('1x1', 0)])
        s.fill({c for c in auto if (c[0] + c[1] + LL) % 2 == 1}, LL, "caramel" if False else "red", [('1x1', 0)])
        s.fill(cells, LL, LEAF, [('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x2', 0), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])


def yard(s, target):
    r = random.Random(9)
    hx0, hx1, hy0, hy1 = HALL
    # 앞: 문 앞 돌계단, 1층 창 아래 좁은 꽃 화단 (내민 2층 그늘)
    s.fill(box(DOOR[0] - 1, 0, DOOR[1] + 1, MY0 - 1), 0, STONE, PAVE, mix=True)
    s.fill(box(DOOR[0], MY0 - 2, DOOR[1], MY0 - 1), 1, STONE, [('2x3', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)])
    for wx in FRONT_WX:
        bed = line_x(wx - 1, wx + 4, MY0 - 1)
        s.fill(bed, 0, LEAF, [('1x6', 90), ('1x4', 90), ('1x2', 90)])
        for i, x in enumerate(range(wx - 1, wx + 5)):
            if i % 2 == 0:
                s.put('1x1', x, MY0 - 1, 1, 0, ("red", "yellow", "cream")[(x // 2) % 3])
    # 2층 창 화분의 꽃
    for wx in FRONT_WX2:
        for i, x in enumerate(range(wx - 1, wx + 5)):
            c = LEAF if i in (0, 5) else ("red", "yellow", "cream", "red")[i - 1]
            if s.can('1x1', x, MY0 - 2, G2[0], 0):
                s.put('1x1', x, MY0 - 2, G2[0], 0, c)
    # 뒷마당 운동장 (날개 사이, 강당 뒤): 돌 포장 + 사방치기 + 벤치 + 나무 + 생울타리
    court = box(WINGS[0][1] + 2, hy1 + 2, WINGS[1][0] - 2, WY1 - 2)
    hop = {}
    hx, hy = 45, hy1 + 4
    for i, (dx, dy) in enumerate([(0, 0), (0, 2), (-1, 4), (1, 4), (0, 6), (-1, 8), (1, 8), (0, 10)]):
        for cx in range(hx + dx * 2, hx + dx * 2 + 2):
            for cy in range(hy + dy, hy + dy + 2):
                hop[(cx, cy)] = "cream" if i % 2 else "yellow"
    for c in ("cream", "yellow"):
        s.fill({p for p, cc in hop.items() if cc == c}, 0, c, [('2x2', 0), ('1x2', 0), ('1x1', 0)])
    s.fill(box(40, hy1 + 1, 60, WY1 - 6), 0, STONE, [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90)] + PAVE, mix=False)
    tree(s, 35, WY1 - 9)
    tree(s, 62, WY1 - 9)
    for (bx, by) in ((41, FD - 4), (53, FD - 4)):
        s.put('1x1', bx, by, 0, 0, STONE); s.put('1x1', bx + 5, by, 0, 0, STONE)
        s.put('1x6', bx, by, 1, 90, WOOD)
    hedge = line_x(WINGS[0][1] + 1, WINGS[1][0] - 1, FD - 1)
    for LL in range(0, 2):
        s.fill(hedge, LL, LEAF, [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)])
    # 풀 (초록 1x1): 개수로 총 블록 수를 정확히 맞춘다. 운동장 둘레·옆 마당
    lawn = sorted(c for c in box(WINGS[0][1] + 1, hy1 + 1, WINGS[1][0] - 1, FD - 2) | box(WINGS[0][1] + 1, WY0, hx0 - 1, hy1)
                  | box(hx1 + 1, WY0, WINGS[1][0] - 1, hy1) | box(0, 0, MX0 - 2, FD - 1) | box(MX1 + 2, 0, FW - 1, FD - 1))
    free = [c for c in lawn if not s.occ(c[0], c[1], 0)]
    r.shuffle(free)
    k = 0
    while len(s.steps) < target and k < len(free):
        x, y = free[k]; k += 1
        if s.can('1x1', x, y, 0, 0):
            s.put('1x1', x, y, 0, 0, LEAF)
    if len(s.steps) != target:
        raise SystemExit(f"풀로 맞추기 실패: {len(s.steps)} (목표 {target})")
    return s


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


def _inbox(x, y, bx):
    return bx[0] <= x <= bx[2] and bx[1] <= y <= bx[3]


def _center(b):
    c = b.cells()
    return sum(p[0] for p in c) / len(c) + 0.5, sum(p[1] for p in c) / len(c) + 0.5


INTERIORS = [(MX0 + 1, MY0 + 1, MX1 - 1, MY1 - 1)] + [(a0 + 1, WY0, a1 - 1, WY1 - 1) for a0, a1 in WINGS] + \
    [(HALL[0] + 1, HALL[2], HALL[1] - 1, HALL[3] - 1)]
OUTLINE = [(MX0, MY0 - 1, MX1, MY1)] + [(a0, WY0, a1, WY1) for a0, a1 in WINGS] + [(HALL[0], HALL[2], HALL[1], HALL[3])]


def is_inside(x, y):
    return any(_inbox(x, y, b) for b in INTERIORS)


def in_building(x, y):
    return any(_inbox(x, y, b) for b in OUTLINE)


def ruin_plan(g, ridge):
    """무너뜨릴 블록 id 집합 (받침을 잃은 블록은 뒤에서 함께 떨어진다)."""
    rnd = random.Random(AGING_SEED)
    cut = set()
    top = max(b.layer for b in g.blocks.values())
    for b in g.blocks.values():
        cx, cy = _center(b)
        L = b.layer
        n = rnd.uniform(-1.2, 1.2)
        if not in_building(int(cx), int(cy)) and L > 1 and not (b.type == '2x2' and b.color == WOOD):
            pass
        # 1) 종탑: 통째로 무너짐
        if L > ridge and 44 <= cx <= 56:
            cut.add(b.id)
        # 2) 본관 오른쪽 앞 모서리: 계단형으로 2층까지 무너짐 (정면 카메라에서 보이게)
        right_chim = CHIMNEYS[1][0] <= cx <= CHIMNEYS[1][0] + 2 and CHIMNEYS[1][1] <= cy <= CHIMNEYS[1][1] + 3
        if in_building(int(cx), int(cy)) and cy < MY1 + 6 and not right_chim:
            dist = math.hypot((MX1 + 1 - cx) * 0.8, (cy - MY0) * 1.1)
            if L >= 4 + dist * 0.8 + n:
                cut.add(b.id)
        # 3) 왼쪽 굴뚝 윗부분 + 왼쪽 박공 꼭대기
        if cx < 16 and L >= ridge - 9 + abs(cy - (MY0 + MY1) / 2) * 0.3 + n and cy < MY1 + 2:
            cut.add(b.id)
        # 4) 오른쪽 날개 지붕 뒤쪽 내려앉음
        if L > WALL and cx > WINGS[1][0] and cy > WY0 + 18 and rnd.random() < 0.85:
            cut.add(b.id)
    # 5) 지붕 구멍 (본관 앞 경사 2곳, 뒤 1곳, 왼 날개 1곳, 강당 1곳)
    holes = ((24, MY0 + 13, 4.6), (62, MY0 + 14, 3.8), (36, MY1 - 12, 4.0), (18, WY0 + 22, 4.6), (50, HALL[2] + 12, 4.0))
    for hx, hy, hr in holes:
        for b in g.blocks.values():
            cx, cy = _center(b)
            if b.type in ('slope', 'slope12') or (b.color == ROOF and b.layer > HWALL):
                if (cx - hx) ** 2 + (cy - hy) ** 2 < (hr + rnd.uniform(-0.8, 0.8)) ** 2:
                    cut.add(b.id)
    # 6) 벽·지붕 곳곳 빠진 자리 (위층일수록 많이), 2층 앞 회반죽 벽은 더 많이
    for b in g.blocks.values():
        cx, cy = _center(b)
        chim = any(c[0] <= cx <= c[0] + 2 and c[1] <= cy <= c[1] + 3 for c in CHIMNEYS)
        if b.layer > 1 and in_building(int(cx), int(cy)) and not chim:
            p = 0.035 * (0.5 + b.layer / top)
            if cy < MY0 and b.layer > JETTY:
                p *= 1.6
            if WALL - 2 <= b.layer <= WALL or (b.type in ('slope', 'slope12') and b.layer < WALL + 6):
                p = 0   # 처마 줄이 빠지면 그 위 경사 한 줄 전체가 무너지므로 남긴다
            if rnd.random() < p:
                cut.add(b.id)
    # 7) 창 화분·벤치 판 떨어짐, 생울타리 군데군데
    for b in g.blocks.values():
        if G2[0] - 1 <= b.layer <= G2[0] and b.pos[1] <= MY0 - 2 and b.type in ('2x6', '1x1') and rnd.random() < 0.6:
            cut.add(b.id)
        if b.type == '1x6' and b.layer == 1 and b.color == WOOD:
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
    """떨어진 블록을 무너진 자리 가까이에 더미로 쌓는다. 지붕 구멍으로 떨어진 건 실내 바닥, 벽·모서리는 벽 바깥."""
    door_path = lambda x, y: DOOR[0] - 1 <= x <= DOOR[1] + 1 and y < MY0
    failed = []
    for b in sorted(fallen, key=lambda b: (b.type != 'column', -b.layer)):
        cx, cy = _center(b)
        inside = is_inside(int(cx), int(cy)) and (b.layer > WALL or b.color == ROOF)
        if inside:
            avoid = lambda x, y: not is_inside(x, y)
        else:
            avoid = lambda x, y: in_building(x, y) or door_path(x, y)
            if in_building(int(cx), int(cy)):  # 가장 가까운 바깥 쪽으로
                best = None
                for ang in range(0, 360, 15):
                    dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
                    for d in range(1, 60):
                        x, y = int(cx + dx * d), int(cy + dy * d)
                        if not (0 <= x < FW and 0 <= y < FD):
                            break
                        if not in_building(x, y):
                            if best is None or d < best[0]:
                                best = (d, x + dx * rnd.uniform(0, 3), y + dy * rnd.uniform(0, 3))
                            break
                if best:
                    cx, cy = best[1], best[2]
        done = False
        for rad in range(0, 30):
            for _ in range(8 + rad * 4):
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
    fallen = _drop(g, ruin_plan(g, RIDGE_L))
    for _ in range(3):  # 혼자 남은 가는 지붕 줄 (서까래처럼 삐죽한 것) 정리
        thin = [b.id for b in g.blocks.values() if b.layer > WALL and b.type in ('slope', 'slope12')
                and sum((x + dx, y + dy, b.layer) in g.occ for x, y in b.cells() for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                        if (x + dx, y + dy) not in b.cells()) < 2]
        if not thin:
            break
        fallen += _drop(g, thin)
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


PARTS = [("belfry", "종탑·굴뚝"), ("roof_f", "본관 앞 지붕"), ("roof_b", "본관 뒤 지붕"), ("roof_wl", "왼 날개 지붕"),
         ("roof_wr", "오른 날개 지붕"), ("roof_h", "강당 지붕"), ("gables", "박공"),
         ("upper_f", "2층 앞면"), ("wall_f", "1층 앞벽"), ("wall_l", "왼벽"), ("wall_r", "오른벽"), ("wall_b", "뒤쪽 벽"),
         ("hall", "강당 벽"), ("base", "기단"), ("yard_f", "앞 화단"), ("yard", "운동장·마당"), ("debris", "실내 잔해")]


def part_of(b):
    cx, cy = _center(b)
    x, y, L = int(cx), int(cy), b.layer
    if b.color in (BRICK, TRIM, ROOF, BELL) and L > RIDGE_L - 3 and (44 <= cx <= 56 or any(c[0] <= cx <= c[0] + 2 for c in CHIMNEYS)):
        if not (b.type in ('slope', 'slope12')) or L > RIDGE_L:
            return "belfry"
    if not in_building(x, y):
        return "yard_f" if y < MY0 else "yard"
    if is_inside(x, y) and not (b.type in ('slope', 'slope12') or L > WALL or (L > HWALL and _inbox(x, y, (HALL[0], HALL[2], HALL[1], HALL[3])))):
        return "debris" if L <= 6 and b.color not in (BRICK, TRIM) or L == 0 else "debris"
    if b.type in ('slope', 'slope12') or (b.color == ROOF and L > HWALL):
        if _inbox(x, y, (HALL[0] - 1, HALL[2], HALL[1] + 1, HALL[3] + 1)) and y > main_back_pos(max(L, WALL + 1)) + 1:
            return "roof_h"
        if y >= WY0 and y > main_back_pos(max(L, WALL + 1)) + 1:
            return "roof_wl" if x < FW / 2 else "roof_wr"
        return "roof_f" if y < (MY0 + MY1) / 2 else "roof_b"
    if L > WALL or (L > HWALL and _inbox(x, y, (HALL[0], HALL[2] + 1, HALL[1], HALL[3]))):
        return "gables"
    if L <= 1:
        return "base"
    if _inbox(x, y, (HALL[0], HALL[2], HALL[1], HALL[3])) and L <= HWALL:
        return "hall"
    if y < MY0 and L > JETTY - 1:
        return "upper_f"
    if y <= MY0:
        return "wall_f"
    if x <= MX0 or (x <= WINGS[0][1] and y >= WY0 and x < FW / 2 and x <= WINGS[0][0] + 1):
        return "wall_l"
    if x >= MX1:
        return "wall_r"
    return "wall_b"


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
