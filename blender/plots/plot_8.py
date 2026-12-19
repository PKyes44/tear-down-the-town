"""부지 8 "빨래터·배 창고" 생성기 (CLAUDE.md 5장 데이터: old / new_A / plot / parts).

  python -I blender/plots/plot_8.py [출력 폴더]     (기본 export/plots/plot_8)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
재건 A 를 먼저 짓고, 폐허(old) = 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17).
빠진 블록은 사라지지 않고 무너진 자리 근처 바닥에 떨어져 있다.

로컬 격자: facing 180 → 로컬 축 = 월드 축. y=0 쪽이 정면(남, 마을), y=43 쪽이 강(북).
  빨래터 (서)  x 2..33,  y 9..34   돌기둥 + 흰 아치 아케이드, 갈색 지붕(용마루 x 방향), 돌 빨래통
  배 창고 (동) x 46..75, y 8..39   갈색 벽 + 흰 트림, 빨강 지붕(용마루 y 방향), 앞뒤 계단형 아치 큰 문
  사이 마당   x 34..45            작은 배(받침대 위), 빨래 건조대, 바구니
"""
import json
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
from grid import Block, Grid, save_json  # noqa: E402
import aging  # noqa: E402
import structure as st  # noqa: E402

PLOT = 8
TARGET = 4380
FW, FD = 80, 44

# 배 창고
BX0, BY0, BX1, BY1 = 46, 8, 75, 39
BWALL = 12
BDX = BX0 + 9                     # 큰 문 왼쪽 칸 (폭 12)
BDW = 12
BWIN = [BY0 + 6, BY0 + 14, BY0 + 22]  # 옆 창 y 시작 (창 4칸)
# 빨래터
WX0, WY0, WX1, WY1 = 2, 9, 33, 34
WWALL = 11                        # 기둥 1~8단, 앞 아치 9단, 옆 아치 10단, 띠 10~11단
WPIER = 8
# 배
BOAT_X, BOAT_Y0, BOAT_Y1, BOAT_Z = BDX + 3, BY0 + 5, BY0 + 20, 1   # 배 창고 안, 큰 문으로 보이게

WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
COBBLE = [('2x2', 0), ('2x3', 0), ('2x3', 90), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
FLAT = [('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x3', 0), ('1x3', 90),
        ('1x2', 0), ('1x2', 90), ('1x1', 0)]


class B:
    def __init__(s, seed=1):
        s.g = Grid(); s.steps = []; s.part = {}; s.rnd = random.Random(seed)

    def fits(s, b):
        if any(not (0 <= x < FW and 0 <= y < FD) or (x, y, b.layer) in s.g.occ for x, y in b.cells()):
            return False
        if b.layer == 0:
            return True
        L = b.layer
        return any((x, y, L - 1) in s.g.occ and (x, y) in s.g.blocks[s.g.occ[(x, y, L - 1)]].top_contact()
                   for x, y in b.bottom_contact())

    def put(s, t, x, y, L, rot, c, part, check=True):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        if check and not s.fits(b):
            raise SystemExit(f"놓을 수 없음: {t} {c} {(x, y, L)} rot {rot} ({part})")
        s.g.place(b); s.steps.append(b); s.part[b.id] = part
        return b

    def tryput(s, t, x, y, L, rot, c, part):
        b = Block(-1, t, c, (x, y, L), rot)
        if s.fits(b):
            return s.put(t, x, y, L, rot, c, part, check=False)
        return None

    def fill(s, cells, L, c, opts, part, mix=True):
        rr = random.Random(L * 7919 + len(s.steps))
        cells = set(cells)
        for (x, y) in sorted(cells, key=lambda p: (p[1], p[0]) if L % 2 else (p[0], p[1])):
            if (x, y, L) in s.g.occ:
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big)
                o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells for cc in b.cells()) and s.fits(b):
                    s.put(t, x, y, L, rot, c, part, check=False)
                    break


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def ring2(x0, y0, x1, y1):
    return {(x, y) for (x, y) in rect(x0, y0, x1, y1) if x < x0 + 2 or x > x1 - 2 or y < y0 + 2 or y > y1 - 2}


def slope_row(s, along, fixed, lo, hi, L, rot, color, part, rq, p12=0.4):
    """경사 한 줄: along='y' 면 x=fixed 에서 y lo..hi 를 2칸씩, along='x' 면 y=fixed 에서 x 방향."""
    for v in range(lo, hi + 1, 2):
        x, y = (fixed, v) if along == 'y' else (v, fixed)
        if lo < v < hi - 1 and rq.random() < p12:  # 처마 끝(내민 칸)은 통 경사
            if along == 'y':
                s.put('slope12', x, y, L, rot, color, part); s.put('slope12', x, y + 1, L, rot, color, part)
            else:
                s.put('slope12', x, y, L, rot, color, part); s.put('slope12', x + 1, y, L, rot, color, part)
        else:
            s.put('slope', x, y, L, rot, color, part)


# ------------------------------------------------------------------ 배 창고
def boat_shed(s):
    X0, Y0, X1, Y1 = BX0, BY0, BX1, BY1
    ring = ring2(X0, Y0, X1, Y1)
    corners = {(x, y) for (x, y) in ring if (x < X0 + 2 or x > X1 - 2) and (y < Y0 + 2 or y > Y1 - 2)}
    s.fill(ring, 0, 'gray', FLAT, 'bs_base')
    s.fill(rect(X0 + 2, Y0 + 2, X1 - 2, Y1 - 2), 0, 'brown', [('2x6', 90), ('2x4', 90), ('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)], 'bs_inside', mix=False)
    doors = [(Y0, Y0 + 1, 'bs_wall_f'), (Y1 - 1, Y1, 'bs_wall_b')]
    for L in range(1, BWALL + 1):
        cells = set(ring)
        # 큰 문: 1~7단 폭 12, 8~11단 한 칸씩 좁아짐(흰 까치발), 12단 큰 아치
        for ya, yb, part in doors:
            if L <= 7:
                op = set(range(BDX, BDX + BDW))
            elif L <= 11:
                k = L - 7
                op = set(range(BDX + k, BDX + BDW - k))
            else:
                op = set()
            cells -= {(x, y) for x in op for y in (ya, yb)}
            if L <= 7:  # 문설주
                s.put('1x2', BDX - 1, ya, L, 0, 'white', part); s.put('1x2', BDX + BDW, ya, L, 0, 'white', part)
            elif L <= 11:
                k = L - 7
                s.put('2x2', BDX + k - 2, ya, L, 0, 'white', part)
                s.put('2x2', BDX + BDW - k, ya, L, 0, 'white', part)
            else:
                for y in (ya, yb):
                    s.put('arch6', BDX + 3, y, L, 90, 'white', part)
        # 옆 창: 4~7단 열림, 3단 흰 창턱, 8단 흰 큰 아치
        for wy in BWIN:
            for xx in (X0, X0 + 1, X1 - 1, X1):
                part = 'bs_wall_l' if xx < X0 + 2 else 'bs_wall_r'
                if 4 <= L <= 7:
                    cells -= {(xx, y) for y in range(wy, wy + 4)}
                elif L == 8:
                    s.put('arch6', xx, wy - 1, L, 0, 'white', part)
                elif L == 3:
                    s.put('1x6', xx, wy - 1, L, 0, 'white', part)
        for (x, y) in sorted(corners):
            if (x, y) in cells and (x - X0) % 2 == 0 and (y - Y0) % 2 == 0 and (x, y, L) not in s.g.occ:
                s.put('2x2', x, y, L, 0, 'white', 'bs_corner')
        col = 'white' if L == BWALL else ('gray' if L == 1 else 'brown')
        for part, sub in (('bs_wall_f', {c for c in cells if c[1] < Y0 + 2}), ('bs_wall_b', {c for c in cells if c[1] > Y1 - 2}),
                          ('bs_wall_l', {c for c in cells if c[0] < X0 + 2}), ('bs_wall_r', {c for c in cells if c[0] > X1 - 2})):
            s.fill(sub, L, col, WOPT, part)
    # 지붕: 용마루 y 방향, 처마 1칸 내밈
    rq = random.Random(80)
    k = 0
    while True:
        L = BWALL + 1 + k
        xl, xr = X0 - 1 + k, X1 - k
        if xr - xl < 2:
            break
        slope_row(s, 'y', xl, Y0 - 1, Y1, L, 270, 'red', 'bs_roof_l', rq, 0.8)
        slope_row(s, 'y', xr, Y0 - 1, Y1, L, 90, 'red', 'bs_roof_r', rq, 0.8)
        gab = {(x, y) for x in range(xl + 2, xr) for y in (Y0, Y0 + 1, Y1 - 1, Y1)}
        gcol = 'white' if k == 0 else 'brown'
        s.fill({c for c in gab if c[1] < Y0 + 2}, L, gcol, WOPT, 'bs_gable_f')
        s.fill({c for c in gab if c[1] > Y1 - 2}, L, gcol, WOPT, 'bs_gable_b')
        k += 1
    L = BWALL + 1 + k
    xl = X0 - 1 + k - 1
    s.fill({(x, y) for x in (xl + 1, xl + 2) for y in range(Y0 - 1, Y1 + 2)}, L, 'white', [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 90)], 'bs_ridge', mix=False)


# ------------------------------------------------------------------ 빨래터
def wash_house(s):
    X0, Y0, X1, Y1 = WX0, WY0, WX1, WY1
    s.fill(rect(X0, Y0, X1, Y1), 0, 'gray', FLAT, 'wh_floor')
    fpiers = [X0 + 6 * i for i in range(6)]          # 앞 기둥 x (2칸)
    spiers = [Y0 + 6 * i for i in range(4)]          # 옆 기둥 y (2칸), 뒤벽 = Y1-1..Y1
    pier_cells = set()
    for px in fpiers:
        pier_cells |= rect(px, Y0, px + 1, Y0 + 1)
    for py in spiers:
        pier_cells |= rect(X0, py, X0 + 1, py + 1) | rect(X1 - 1, py, X1, py + 1)
    back = rect(X0, Y1 - 1, X1, Y1)
    for L in range(1, WWALL + 1):
        if L == 9:   # 앞 아치 (흰)
            for i in range(5):
                for y in (Y0, Y0 + 1):
                    s.put('arch6', fpiers[i] + 1, y, L, 90, 'white', 'wh_front')
        if L == 10:  # 옆 아치 (흰)
            for i in range(4):
                for x in (X0, X0 + 1, X1 - 1, X1):
                    s.put('arch6', x, spiers[i] + 1, L, 0, 'white', 'wh_side_l' if x < X0 + 2 else 'wh_side_r')
        if L <= WPIER:
            cells = set(pier_cells)
        elif L == 9:
            cells = {c for c in pier_cells if c[0] in (X0, X1) or c[1] > Y0 + 1}  # 옆 기둥은 9단까지
        else:
            cells = set(ring2(X0, Y0, X1, Y1))
        cells -= back
        for part, sub in (('wh_front', {c for c in cells if c[1] < Y0 + 2}),
                          ('wh_side_l', {c for c in cells if c[0] < X0 + 2 and c[1] >= Y0 + 2}),
                          ('wh_side_r', {c for c in cells if c[0] > X1 - 2 and c[1] >= Y0 + 2})):
            col = 'white' if L == WWALL else ('gray' if L <= 9 else 'brown')
            opts = [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)] if L <= 9 else WOPT
            s.fill(sub, L, col, opts, part)
        col = 'white' if L == WWALL else ('gray' if L <= 3 else 'brown')
        s.fill(back, L, col, WOPT, 'wh_back')
    # 지붕: 용마루 x 방향 (처마가 정면), 갈색
    rq = random.Random(81)
    k = 0
    while True:
        L = WWALL + 1 + k
        yl, yr = Y0 - 1 + k, Y1 - k
        if yr - yl < 2:
            break
        slope_row(s, 'x', yl, X0 - 1, X1, L, 0, 'brown', 'wh_roof_f', rq)
        slope_row(s, 'x', yr, X0 - 1, X1, L, 180, 'brown', 'wh_roof_b', rq)
        gab = {(x, y) for y in range(yl + 2, yr) for x in (X0, X0 + 1, X1 - 1, X1)}
        gcol = 'white' if k == 0 else 'brown'
        s.fill({c for c in gab if c[0] < X0 + 2}, L, gcol, WOPT, 'wh_gable_l')
        s.fill({c for c in gab if c[0] > X1 - 2}, L, gcol, WOPT, 'wh_gable_r')
        k += 1
    L = WWALL + 1 + k
    yl = Y0 - 1 + k - 1
    s.fill({(x, y) for y in (yl + 1, yl + 2) for x in range(X0 - 1, X1 + 2)}, L, 'white', [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)], 'wh_ridge', mix=False)
    # 돌 빨래통 20x9 (테두리 2칸, 1~2단 회색 + 3단 흰 갓돌)
    tx0, ty0, tx1, ty1 = X0 + 6, Y0 + 7, X0 + 25, Y0 + 15
    for L in (1, 2, 3):
        s.fill(ring2(tx0, ty0, tx1, ty1), L, 'white' if L == 3 else 'gray', WOPT, 'wh_trough')
    # 빨래 바구니 2개 (갈색 2단 + 흰 빨래)
    for (x, y) in ((X0 + 3, Y0 + 18), (X0 + 28, Y0 + 18)):
        s.put('2x2', x, y, 1, 0, 'brown', 'wh_deco'); s.put('2x2', x, y, 2, 0, 'brown', 'wh_deco')
        s.put('1x1', x, y, 3, 0, 'white', 'wh_deco'); s.put('1x1', x + 1, y + 1, 3, 0, 'white', 'wh_deco')


# ------------------------------------------------------------------ 마당
def yard(s):
    r = random.Random(8)
    # 앞 자갈길 + 문 앞 길
    s.fill(rect(1, 1, 78, 4), 0, 'gray', COBBLE, 'yard_path')
    s.fill(rect(BDX, 5, BDX + BDW - 1, BY0 - 1), 0, 'gray', COBBLE, 'yard_path')
    s.fill(rect(WX1 + 1, 5, BX0 - 1, 8), 0, 'gray', COBBLE, 'yard_path')
    # 빨래터 앞 꽃밭 (기둥 앞) + 아치 앞 디딤돌
    for i in range(6):
        px = WX0 + 6 * i
        bed = rect(max(1, px - 1), 6, min(WX1 + 1, px + 2), 7)
        s.fill(bed, 0, 'green', [('2x2', 0), ('1x2', 90), ('1x2', 0), ('1x1', 0)], 'yard_flowers')
        for (x, y) in sorted(bed):
            if r.random() < 0.75:
                s.tryput('1x1', x, y, 1, 0, r.choice(['yellow', 'yellow', 'yellow', 'white', 'red']), 'yard_flowers')
    s.fill(rect(WX0, 5, WX1, 8), 0, 'gray', COBBLE, 'yard_path')
    # 배 창고 앞 양옆 꽃밭
    for x0 in (BX0, BDX + BDW + 1):
        bed = rect(x0, 6, x0 + 6, 7)
        s.fill(bed, 0, 'green', [('2x2', 0), ('1x2', 90), ('1x1', 0)], 'yard_flowers')
        for (x, y) in sorted(bed):
            if r.random() < 0.7:
                s.tryput('1x1', x, y, 1, 0, r.choice(['yellow', 'yellow', 'red', 'white']), 'yard_flowers')
    # 강 쪽 선착 경사로 (갈색 판자)
    s.fill(rect(BDX, BY1 + 1, BDX + BDW - 1, FD - 1), 0, 'brown', [('1x4', 90), ('1x6', 90), ('1x2', 90), ('1x1', 0)], 'yard_slip', mix=False)
    # 강가 뒷길 (자갈)
    s.fill(rect(1, WY1 + 6, BDX - 1, FD - 1), 0, 'gray', COBBLE, 'yard_path')
    # 동·서 산울타리 (초록 2단)
    for xs in ((BX1 + 2, BX1 + 3), (0, 1)):
        hed = rect(xs[0], 9 if xs[0] == 0 else 8, xs[1], 38)
        for L in (0, 1):
            s.fill(hed, L, 'green', [('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], 'yard_hedge')
        for (x, y) in sorted(hed):
            if r.random() < 0.3:
                s.tryput('1x1', x, y, 2, 0, r.choice(['yellow', 'yellow', 'white']), 'yard_flowers')
    # 작은 배 (배 창고 안 받침대 위, y 방향, 흰 선체 + 빨강 띠 + 노랑 좌석)
    bx = BOAT_X
    for y in (BOAT_Y0 + 2, BOAT_Y0 + 8, BOAT_Y1 - 2):
        s.put('2x6', bx, y, BOAT_Z, 90, 'brown', 'yard_boat')
    s.fill(rect(bx + 2, BOAT_Y0 + 1, bx + 3, BOAT_Y1 - 1), BOAT_Z + 1, 'white', [('2x6', 0), ('2x4', 0), ('2x2', 0)], 'yard_boat', mix=False)
    s.fill(rect(bx + 1, BOAT_Y0, bx + 4, BOAT_Y1), BOAT_Z + 2, 'white', [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0)], 'yard_boat', mix=False)
    s.fill(rect(bx, BOAT_Y0, bx + 1, BOAT_Y1) | rect(bx + 4, BOAT_Y0, bx + 5, BOAT_Y1), BOAT_Z + 3, 'red',
           [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0)], 'yard_boat', mix=False)
    s.fill(rect(bx + 2, BOAT_Y0, bx + 3, BOAT_Y0 + 1) | rect(bx + 2, BOAT_Y1 - 1, bx + 3, BOAT_Y1), BOAT_Z + 3, 'white', [('2x2', 0)], 'yard_boat')
    for y in (BOAT_Y0 + 5, BOAT_Y0 + 10):
        s.put('1x2', bx + 2, y, BOAT_Z + 3, 90, 'yellow', 'yard_boat')
    s.fill(rect(bx, BOAT_Y0, bx, BOAT_Y1) | rect(bx + 5, BOAT_Y0, bx + 5, BOAT_Y1), BOAT_Z + 4, 'white', [('1x6', 0), ('1x4', 0), ('1x2', 0)], 'yard_boat', mix=False)
    s.fill(rect(bx + 1, BOAT_Y0, bx + 4, BOAT_Y0) | rect(bx + 1, BOAT_Y1, bx + 4, BOAT_Y1), BOAT_Z + 4, 'white', [('1x4', 90), ('1x2', 90)], 'yard_boat', mix=False)
    # 빨래 건조대 2개 (흰 둥근 기둥 7단 + 갈색 장대) + 바구니
    for y in (14, 20):
        for x in (36, 41):
            for L in range(0, 7):
                s.put('column', x, y, L, 0, 'white', 'yard_rack')
        s.put('1x6', 36, y, 7, 90, 'brown', 'yard_rack')
    s.put('2x2', 38, 16, 0, 0, 'brown', 'yard_rack'); s.put('2x2', 38, 16, 1, 0, 'brown', 'yard_rack')
    s.put('1x1', 38, 16, 2, 0, 'white', 'yard_rack')
    # 장작·통 (빨래터 뒤)
    for i, x in enumerate(range(6, 18, 3)):
        s.put('2x3', x, WY1 + 2, 0, 0, 'brown', 'yard_wood')
        if i % 2 == 0:
            s.put('2x3', x, WY1 + 2, 1, 0, 'brown', 'yard_wood')


def grass_fill(s, target, seed=9):
    """풀(1x1 초록)로 총 블록 수를 정확히 맞춘다. 남는 칸 = 건물·길 밖 맨땅."""
    r = random.Random(seed)
    blocked = rect(BX0, BY0, BX1, BY1) | rect(WX0, WY0, WX1, WY1)
    free = [c for c in sorted(rect(0, 0, FW - 1, FD - 1) - blocked) if (c[0], c[1], 0) not in s.g.occ]
    r.shuffle(free)
    while len(s.steps) < target and free:
        x, y = free.pop()
        s.put('1x1', x, y, 0, 0, 'green', 'yard_grass')
    if len(s.steps) > target:
        raise SystemExit(f"블록이 목표보다 많다: {len(s.steps)} > {target}")


def build_new_a():
    s = B()
    boat_shed(s)
    wash_house(s)
    yard(s)
    grass_fill(s, TARGET)
    return s


def order_steps(s):
    """쌓는 순서: 아래층부터, 같은 층은 바깥(부지 가장자리)에서 안쪽으로."""
    def edge(b):
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        return min(min(xs), min(ys), FW - 1 - max(xs), FD - 1 - max(ys))
    order = sorted(s.steps, key=lambda b: (b.layer, edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], [s.part[b.id] for b in order]


# ------------------------------------------------------------------ 폐허
def cascade(g, bid):
    """bid 를 빼고, 받침을 잃은 블록을 모두 뺀다 (무너짐). 뺀 블록 목록."""
    if bid not in g.blocks:
        return []
    out = [g.remove(bid)]
    while True:
        bad = st.unstable_blocks(g)
        if not bad:
            return out
        out += [g.remove(i) for i in bad]


def try_remove(g, bid):
    if bid not in g.blocks:
        return []
    b = g.remove(bid)
    if st.unstable_blocks(g):
        g.place(b)
        return []
    return [b]


def build_old(s, seed=8):
    rnd = random.Random(seed)
    g = s.g.copy()
    part = dict(s.part)
    removed = []
    within = lambda b, box: all(box[0] <= x <= box[2] and box[1] <= y <= box[3] for x, y in b.cells())
    # 1) 마당 장식은 넘어지고 흩어진다: 꽃, 배 윗부분, 건조대 장대·기둥 윗부분, 바구니 내용물
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        p = part[b.id]
        if (p == 'yard_flowers' and b.layer == 1) or (p == 'yard_boat' and b.layer >= 3) or \
           (p == 'yard_rack' and b.layer >= 3) or (p == 'wh_deco' and b.layer >= 2):
            removed += cascade(g, b.id)
    # 2) 배 창고: 정면 오른쪽 모서리가 비스듬히 무너져 내림 (모서리에서 4단까지)
    cx, cy = BX1, BY0
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if not within(b, (BX0 - 1, BY0 - 1, BX1 + 1, BY1 + 1)):
            continue
        d = min(max(abs(x - cx), abs(y - cy) * 1.3) for x, y in b.cells())
        if b.layer >= 4 + d * 0.9 + rnd.uniform(-1, 1):
            removed += try_remove(g, b.id)
    # 3) 배 창고 지붕 구멍 2곳 (가운데가 꺼짐)
    for hx, hy, rr in ((BX0 + 12, BY0 + 17, 5.0), (BX0 + 18, BY0 + 26, 3.6)):
        for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if b.layer <= BWALL - 2 or not within(b, (BX0 - 1, BY0 - 1, BX1 + 1, BY1 + 1)):
                continue
            bx = sum(c[0] for c in b.cells()) / len(b.cells()); by = sum(c[1] for c in b.cells()) / len(b.cells())
            if (bx - hx) ** 2 + (by - hy) ** 2 < (rr + rnd.uniform(-0.8, 0.8)) ** 2:
                removed += try_remove(g, b.id)
    # 4) 빨래터: 앞 아치 2개가 깨지고 (위가 같이 무너짐) 지붕 서쪽 끝과 앞 경사면 가운데가 내려앉음
    arch_ids = [b.id for b in g.blocks.values() if b.type == 'arch6' and part[b.id] == 'wh_front'
                and b.pos[0] in (WX0 + 7, WX0 + 19)]
    for i in arch_ids:
        removed += cascade(g, i)
    for box in ((WX0 - 1, WY0 - 1, WX0 + 7, WY1 + 1), (WX0 + 8, WY0 - 1, WX1 - 4, WY0 + 12)):  # 서쪽 끝 + 앞 경사면 가운데
        for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if b.id in g.blocks and b.layer > WWALL and within(b, box):
                removed += try_remove(g, b.id)
    # 뒤 왼쪽 모서리도 조금
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if within(b, (WX0, WY1 - 8, WX0 + 8, WY1)):
            d = min(max(abs(x - WX0), abs(y - WY1)) for x, y in b.cells())
            if b.layer >= 5 + d * 1.2 + rnd.uniform(-1, 1):
                removed += try_remove(g, b.id)
    # 5) 흩어진 빠진 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if b.layer == 0 or part[b.id].startswith('yard'):
            continue
        if rnd.random() < 0.05 * (0.6 + 0.8 * b.layer / top):
            removed += try_remove(g, b.id)
    # 6) 빠진 블록은 무너진 자리 근처 바닥에 떨어진 채 남는다 (사라지지 않음)
    orig = {b.id: b for b in s.steps}
    failed = place_fallen_near(g, [orig[b.id] for b in removed], rnd)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    p = aging.AgingParams(seed=seed)
    aging.assign_conditions(g, p)
    h = Grid()
    idmap = {}
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
        idmap[n] = blk.id
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, {n: part[o] for n, o in idmap.items()}


def place_fallen_near(g, blocks, rnd, max_layer=4):
    """원래 자리 근처(가우스 반경 4칸) 바닥에 떨어뜨린다. 쌓이면 최대 max_layer 단."""
    failed = []
    for b in sorted(blocks, key=lambda b: -b.layer):
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        ox, oy = sum(xs) / len(xs), sum(ys) / len(ys)
        done = False
        for tries in range(400):
            sig = 3 + tries / 40
            mx = int(round(ox + rnd.gauss(0, sig))); my = int(round(oy + rnd.gauss(0, sig)))
            for L in range(0, max_layer + 1):
                nb = Block(b.id, b.type, b.color, (mx, my, L), rnd.choice((0, 90, 180, 270)))
                cells = nb.cells()
                if any(not (0 <= x < FW and 0 <= y < FD) or (x, y, L) in g.occ for x, y in cells):
                    continue
                if L > 0 and not any((x, y, L - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, L - 1)]].top_contact()
                                     for x, y in nb.bottom_contact()):
                    continue
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "export" / "plots" / f"plot_{PLOT}"
    s = build_new_a()
    assert not st.unstable_blocks(s.g), "재건 A 가 불안정"
    steps, step_parts = order_steps(s)
    old, old_parts = build_old(s)
    key = lambda b: f"{b.type}:{b.color}"
    supply = Counter(map(key, old.blocks.values()))
    demand = Counter(map(key, steps))
    assert supply == demand, "폐허와 재건 A 의 블록 구성이 다르다"
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = out / "plot.json"
    base = json.loads((ROOT / "export" / "plots" / f"plot_{PLOT}" / "plot.json").read_text(encoding="utf-8"))
    base.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    pj.write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
    cols = Counter(b.color for b in steps)
    types = Counter(b.type for b in steps)
    print(f"new_A {len(steps)}  old {len(old.blocks)}  높이 {max(b.layer for b in steps) + 1}단")
    print("색: " + ", ".join(f"{c} {n} ({n / len(steps):.0%})" for c, n in cols.most_common()))
    print("종류: " + ", ".join(f"{t} {n}" for t, n in types.most_common()))
    grp = Counter(p.split('_')[0] for p in step_parts)
    print("덩어리: " + ", ".join(f"{k} {n}" for k, n in grp.items()))
    print(f"폐허에서 떨어진 블록 {sum(1 for b in old.blocks.values() if b.layer <= 4)} (4단 이하 전체)")
    return s, steps, old, old_parts


if __name__ == "__main__":
    main()
