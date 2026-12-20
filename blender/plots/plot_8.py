"""부지 8 "빨래터·배 창고" 생성기 v2 (2026-12-20 BUILDING_BRIEF: 크게, 2층, 가파른 기와 지붕, 길 쪽에 붙임).

  python -I blender/plots/plot_8.py [출력 폴더]     (기본 export/plots/plot_8)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
재건 A 를 먼저 짓고, 폐허(old) = 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17).
색은 v6 견본(design/personal_colors.png): 분홍 회반죽 + 크림 트림 + 기와(red). 폐허도 같은 색에 낡음만 입힌다.
벽은 한 겹, 속은 비움 (브리프). 빠진 블록은 무너진 자리 근처 바닥에 떨어져 있다.

로컬 격자: facing 180 → 로컬 축 = 월드 축. y=0 쪽이 정면(남, 길), y=43 쪽이 강(북).
  본채 (빨래터, 서)   x 1..47   1층 y 2..36 (앞 아치 아케이드), 2층 y 1..36 (1칸 내민 2층), 용마루 x 방향, 굴뚝 2
  배 창고 (동)        x 48..76  y 1..38, 박공이 길을 봄, 앞뒤 계단형 아치 큰 문, 안에 작은 배
  뒤뜰 y 37..43 (건조대·장작), 강 쪽 선착 경사로, 동쪽 산울타리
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

WALL_C, TRIM_C, ROOF_C, WOOD_C, STONE_C = "pink", "cream", "red", "brown", "gray"

# 본채
MX0, MX1, MYG, MYU, MYB = 1, 47, 2, 1, 36
M_JETTY = 11                     # 내민 2층 받침 단 (갈색 보)
M_TOP = 21                       # 2층 벽 꼭대기
PIERS = [MX0 + 6 * i for i in range(6)]   # 1층 아케이드 기둥 x (2칸), 아치는 7단
UP_WIN = [4, 10, 16, 22, 28, 34, 40]      # 2층 앞 창 x (2칸)
BACK_WIN = [10, 22, 34]
SIDE_WIN = [10, 26]
GROUND_WIN = [34, 43]
DOOR = 38
CHIMNEYS = [(2, 18), (34, 18)]            # 굴뚝 2x2 (x, y)
TROUGH = (8, 8, 27, 15)
# 배 창고
BX0, BX1, BY0, BY1 = 48, 76, 1, 38
B_TOP = 19
BDX, BDW = 55, 14                # 큰 문 x 55..68
B_WIN = [6, 14, 22, 30]          # 동쪽 창 y
BOAT = (59, 8, 23)               # 배 x0, y0, y1

WOPT_X = [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)]   # x 방향 한 겹 벽
WOPT_Y = [('1x6', 0), ('1x4', 0), ('1x3', 0), ('1x2', 0), ('1x1', 0)]       # y 방향 한 겹 벽
COBBLE = [('2x2', 0), ('2x3', 0), ('2x3', 90), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]


class B:
    def __init__(s, p12):
        s.g = Grid(); s.steps = []; s.part = {}; s.p12 = p12; s.rq = random.Random(80)

    def fits(s, b):
        if any(not (0 <= x < FW and 0 <= y < FD) or (x, y, b.layer) in s.g.occ for x, y in b.cells()):
            return False
        if b.layer == 0:
            return True
        L = b.layer
        return any((x, y, L - 1) in s.g.occ and (x, y) in s.g.blocks[s.g.occ[(x, y, L - 1)]].top_contact()
                   for x, y in b.bottom_contact())

    def put(s, t, x, y, L, rot, c, part):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        if not s.fits(b):
            raise SystemExit(f"놓을 수 없음: {t} {c} {(x, y, L)} rot {rot} ({part})")
        s.g.place(b); s.steps.append(b); s.part[b.id] = part
        return b

    def tryput(s, t, x, y, L, rot, c, part):
        if s.fits(Block(-1, t, c, (x, y, L), rot)):
            return s.put(t, x, y, L, rot, c, part)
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
                    s.put(t, x, y, L, rot, c, part)
                    break

    def slope(s, x, y, L, rot, c, part):
        """지붕 2x2 한 칸: 굴뚝과 겹치면 빈 칸만 1x1 로 메우고, 아니면 p12 확률로 작은 경사 2개."""
        cells = [(x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)]
        if any((cx, cy, L) in s.g.occ for cx, cy in cells):
            for cx, cy in cells:
                s.tryput('1x1', cx, cy, L, 0, c, part)
            return
        if s.rq.random() < s.p12:
            pair = [(x, y), (x + 1, y)] if rot in (0, 180) else [(x, y), (x, y + 1)]
            if all(s.fits(Block(-1, 'slope12', c, (px, py, L), rot)) for px, py in pair):
                for px, py in pair:
                    s.put('slope12', px, py, L, rot, c, part)
                return
        s.put('slope', x, y, L, rot, c, part)


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def walls(s, faces, L, color):
    """한 겹 벽: faces = [(cells, 'x'|'y', part)]."""
    for cells, axis, p in faces:
        s.fill(cells, L, color, WOPT_X if axis == 'x' else WOPT_Y, p)


def quoin(s, cx, cy, L, dx, dy, part):
    """모서리 크림 돌림 (단마다 방향을 바꿔 엇물림). dx, dy = 안쪽 방향."""
    if L % 2 == 0:
        s.tryput('1x2', cx if dx > 0 else cx - 1, cy, L, 90, TRIM_C, part)
    else:
        s.tryput('1x2', cx, cy if dy > 0 else cy - 1, L, 0, TRIM_C, part)


def window(s, axis, fixed, a, L0, L1, part, box_y=None):
    """한 겹 벽 창 (2칸 x (L1-L0+1)단): 크림 틀·창턱(L0-1)·인방(L1+1). 창턱 단에서 부른다.
    box_y 가 있으면 창턱 대신 갈색 꽃상자 2x4 (y = box_y..box_y+1)."""
    if axis == 'x':
        if box_y is not None:
            s.put('2x4', a - 1, box_y, L0 - 1, 90, WOOD_C, part)
        else:
            s.put('1x4', a - 1, fixed, L0 - 1, 90, TRIM_C, part)
    else:
        s.put('1x4', fixed, a - 1, L0 - 1, 0, TRIM_C, part)
    for L in range(L0, L1 + 1):
        for v in (a - 1, a + 2):
            x, y = (v, fixed) if axis == 'x' else (fixed, v)
            s.put('1x1', x, y, L, 0, TRIM_C, part)
    if axis == 'x':
        s.put('1x4', a - 1, fixed, L1 + 1, 90, TRIM_C, part)
    else:
        s.put('1x4', fixed, a - 1, L1 + 1, 0, TRIM_C, part)


# ------------------------------------------------------------------ 본채 (빨래터)
def main_house(s):
    open_front = set()
    for i in range(5):
        open_front |= set(range(PIERS[i] + 2, PIERS[i] + 6))
    for L in range(0, M_TOP + 1):
        up = L > M_JETTY
        yf = MYU if up else MYG
        front = {(x, yf) for x in range(MX0, MX1 + 1)}
        side_l = {(MX0, y) for y in range(yf, MYB + 1)}
        side_r = {(MX1, y) for y in range(yf, MYB + 1)}
        back = {(x, MYB) for x in range(MX0, MX1 + 1)}
        if L % 2:   # 모서리 엇물림
            front -= {(MX0, yf), (MX1, yf)}; back -= {(MX0, MYB), (MX1, MYB)}
        else:
            side_l -= {(MX0, yf), (MX0, MYB)}; side_r -= {(MX1, yf), (MX1, MYB)}
        c = gray_or(L, WALL_C)
        if L == M_JETTY:  # 내민 2층 보: y 1..2 를 덮는 갈색 띠
            s.fill(rect(MX0, MYU, MX1, MYG), L, WOOD_C, [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0), ('1x2', 0)], 'm_jetty')
            front = set()
            c = WOOD_C
        if not up and L < M_JETTY:
            # 1층 앞: 아치 아케이드 (빨래터) + 동쪽 문·창
            if L <= 6:
                front -= {(x, MYG) for x in open_front}
            if L == 7:
                for i in range(5):
                    s.put('arch6', PIERS[i] + 1, MYG, L, 90, TRIM_C, 'm_front')
            if L <= 5:
                front -= {(DOOR, MYG), (DOOR + 1, MYG)}
                for x in (DOOR - 1, DOOR + 2):
                    s.put('1x1', x, MYG, L, 0, TRIM_C, 'm_front')
            if L == 6:
                s.put('1x4', DOOR - 1, MYG, L, 90, TRIM_C, 'm_front')
            if L == 1:
                for a in GROUND_WIN:
                    window(s, 'x', MYG, a, 2, 5, 'm_front')
            if 2 <= L <= 5:
                front -= {(x, MYG) for a in GROUND_WIN for x in (a, a + 1)}
            # 뒤 1층: 뒤뜰 문
            if L <= 5:
                back -= {(22, MYB), (23, MYB)}
                for x in (21, 24):
                    s.put('1x1', x, MYB, L, 0, TRIM_C, 'm_back')
            if L == 6:
                s.put('1x4', 21, MYB, L, 90, TRIM_C, 'm_back')
        if L == 13:  # 2층 창 (앞은 꽃상자)
            for a in UP_WIN:
                window(s, 'x', MYU, a, 14, 17, 'm_front', box_y=0)
            for a in BACK_WIN:
                window(s, 'x', MYB, a, 14, 17, 'm_back')
            for a in SIDE_WIN:
                window(s, 'y', MX0, a, 14, 17, 'm_side_l')
        if 14 <= L <= 17:
            front -= {(x, MYU) for a in UP_WIN for x in (a, a + 1)}
            back -= {(x, MYB) for a in BACK_WIN for x in (a, a + 1)}
            side_l -= {(MX0, y) for a in SIDE_WIN for y in (a, a + 1)}
        if L >= 2 and L != M_JETTY:  # 모서리 크림 돌림 (서쪽 앞 1층은 아케이드 기둥)
            corners = [(MX0, yf, 1, 1), (MX1, yf, -1, 1), (MX0, MYB, 1, -1), (MX1, MYB, -1, -1)]
            for cx, cy, dx, dy in (corners if up else corners[1:]):
                quoin(s, cx, cy, L, dx, dy, 'm_corner')
        walls(s, [(front, 'x', 'm_front'), (back, 'x', 'm_back'), (side_l, 'y', 'm_side_l'), (side_r, 'y', 'm_side_r')],
              L, TRIM_C if L == M_TOP else c)
    # 굴뚝 (돌, 바닥부터 용마루 위 3단까지) — 지붕보다 먼저 세운다
    for cx, cy in CHIMNEYS:
        for L in range(0, 44):
            s.put('2x2', cx, cy, L, 0, STONE_C if L < 43 else TRIM_C, 'm_chimney')
        s.put('column', cx, cy, 44, 0, ROOF_C, 'm_chimney'); s.put('column', cx, cy, 45, 0, ROOF_C, 'm_chimney')
        s.put('column', cx + 1, cy + 1, 44, 0, ROOF_C, 'm_chimney')
    # 지붕: 용마루 x 방향, 앞뒤 처마 y=0, y=37, 서쪽 박공 처마 x=0 (동쪽은 배 창고에 붙음)
    k = 0
    while True:
        L = M_TOP + 1 + k
        yf, yb = k, MYB - k
        if yb - yf < 2:
            break
        for x in range(0, MX1 + 1, 2):
            s.slope(x, yf, L, 0, ROOF_C, 'm_roof_f')
            s.slope(x, yb, L, 180, ROOF_C, 'm_roof_b')
        gab = range(yf + 2, yb)
        s.fill({(MX0, y) for y in gab}, L, WALL_C if k else TRIM_C, WOPT_Y, 'm_gable_w')
        s.fill({(MX1, y) for y in gab}, L, WALL_C if k else TRIM_C, WOPT_Y, 'm_gable_e')
        k += 1
    L = M_TOP + 1 + k
    s.fill(rect(0, k, MX1, k + 1), L, 'tile_dark', [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0), ('1x1', 0)], 'm_ridge', mix=False)
    # 빨래통 (돌 2단 + 크림 갓돌)
    tx0, ty0, tx1, ty1 = TROUGH
    ring = {(x, y) for (x, y) in rect(tx0, ty0, tx1, ty1) if x < tx0 + 2 or x > tx1 - 2 or y < ty0 + 2 or y > ty1 - 2}
    for L in (0, 1, 2):
        s.fill(ring, L, TRIM_C if L == 2 else STONE_C, [('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)], 'm_trough')


def gray_or(L, c):
    return STONE_C if L <= 1 else c


# ------------------------------------------------------------------ 배 창고
def boat_house(s):
    for L in range(0, B_TOP + 1):
        front = {(x, BY0) for x in range(BX0, BX1 + 1)}
        back = {(x, BY1) for x in range(BX0, BX1 + 1)}
        side_l = {(BX0, y) for y in range(BY0, BY1 + 1)}
        side_r = {(BX1, y) for y in range(BY0, BY1 + 1)}
        if L % 2:
            front -= {(BX0, BY0), (BX1, BY0)}; back -= {(BX0, BY1), (BX1, BY1)}
        else:
            side_l -= {(BX0, BY0), (BX0, BY1)}; side_r -= {(BX1, BY0), (BX1, BY1)}
        for yd, part, cut in ((BY0, 'b_front', front), (BY1, 'b_back', back)):
            if L <= 9:   # 큰 문 폭 14, 10~14단 한 칸씩 좁아지는 크림 까치발, 15단 큰 아치
                op = range(BDX, BDX + BDW)
                for x in (BDX - 1, BDX + BDW):
                    s.put('1x1', x, yd, L, 0, TRIM_C, part)
            elif L <= 14:
                k = L - 9
                op = range(BDX + k, BDX + BDW - k)
                s.put('1x2', BDX + k - 2, yd, L, 90, TRIM_C, part)
                s.put('1x2', BDX + BDW - k, yd, L, 90, TRIM_C, part)
            else:
                op = range(0)
                if L == 15:
                    s.put('arch6', BDX + 4, yd, L, 90, TRIM_C, part)
            cut -= {(x, yd) for x in op}
        for w in B_WIN:   # 동쪽 창: 7단 창턱, 8~11단 열림, 12단 작은 아치
            if 8 <= L <= 11:
                side_r -= {(BX1, w), (BX1, w + 1)}
            elif L == 7:
                s.put('1x4', BX1, w - 1, L, 0, TRIM_C, 'b_side_r')
            elif L == 12:
                s.put('arch', BX1, w - 1, L, 0, TRIM_C, 'b_side_r')
        if L >= 2:
            for cx, cy, dx, dy in ((BX1, BY0, -1, 1), (BX1, BY1, -1, -1)):
                quoin(s, cx, cy, L, dx, dy, 'b_corner')
        c = STONE_C if L <= 1 else (TRIM_C if L == B_TOP else WOOD_C)
        walls(s, [(front, 'x', 'b_front'), (back, 'x', 'b_back'), (side_l, 'y', 'b_side_l'), (side_r, 'y', 'b_side_r')], L, c)
    # 지붕: 용마루 y 방향 (박공이 길을 봄), 앞뒤 처마 y=0, y=39, 동쪽 처마 x=77
    k = 0
    while True:
        L = B_TOP + 1 + k
        xl, xr = BX0 + k, BX1 - k
        if xr - xl < 2:
            break
        for y in range(BY0 - 1, BY1 + 2, 2):
            s.slope(xl, y, L, 270, ROOF_C, 'b_roof_l')
            s.slope(xr, y, L, 90, ROOF_C, 'b_roof_r')
        gx = range(xl + 2, xr)
        s.fill({(x, BY0) for x in gx}, L, TRIM_C if k == 0 else WOOD_C, WOPT_X, 'b_gable_f')
        s.fill({(x, BY1) for x in gx}, L, TRIM_C if k == 0 else WOOD_C, WOPT_X, 'b_gable_b')
        k += 1
    L = B_TOP + 1 + k
    xl = BX0 + k - 1
    s.fill(rect(xl + 1, BY0 - 1, xl + 2, BY1 + 1), L, 'tile_dark', [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 90), ('1x1', 0)], 'b_ridge', mix=False)
    # 작은 배 (안쪽 받침대 위): 크림 선체 + 빨강 띠 + 노랑 좌석
    bx, by0, by1 = BOAT
    for y in (by0 + 2, by0 + 8, by1 - 2):
        s.put('2x6', bx, y, 0, 90, WOOD_C, 'b_boat')
    s.fill(rect(bx + 2, by0 + 1, bx + 3, by1 - 1), 1, TRIM_C, [('2x6', 0), ('2x4', 0), ('2x2', 0)], 'b_boat', mix=False)
    s.fill(rect(bx + 1, by0, bx + 4, by1), 2, TRIM_C, [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0)], 'b_boat', mix=False)
    s.fill(rect(bx, by0, bx + 1, by1) | rect(bx + 4, by0, bx + 5, by1), 3, 'red', [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0)], 'b_boat', mix=False)
    s.fill(rect(bx + 2, by0, bx + 3, by0 + 1) | rect(bx + 2, by1 - 1, bx + 3, by1), 3, TRIM_C, [('2x2', 0)], 'b_boat')
    for y in (by0 + 5, by0 + 10):
        s.put('1x2', bx + 2, y, 3, 90, 'yellow', 'b_boat')
    s.fill(rect(bx, by0, bx, by1) | rect(bx + 5, by0, bx + 5, by1), 4, TRIM_C, [('1x6', 0), ('1x4', 0), ('1x2', 0)], 'b_boat', mix=False)
    s.fill(rect(bx + 1, by0, bx + 4, by0) | rect(bx + 1, by1, bx + 4, by1), 4, TRIM_C, [('1x4', 90), ('1x2', 90)], 'b_boat', mix=False)


# ------------------------------------------------------------------ 마당
def yard(s):
    r = random.Random(8)
    flowers = ['yellow', 'yellow', 'cream', 'red', 'pink']
    for a in UP_WIN:   # 2층 꽃상자 위 꽃
        for x in range(a - 1, a + 3):
            if r.random() < 0.85:
                s.tryput('1x1', x, 0, 14, 0, r.choice(flowers), 'y_flowers')
    for px in PIERS:   # 길 쪽: 아케이드 기둥 앞 화분
        s.put('2x2', px, 0, 0, 0, 'green', 'y_planter')
        for x, y in ((px, 0), (px + 1, 0), (px, 1), (px + 1, 1)):
            if r.random() < 0.8:
                s.tryput('1x1', x, y, 1, 0, r.choice(flowers), 'y_flowers')
    s.fill(rect(0, 0, MX1, 1) - {(0, 1)}, 0, STONE_C, COBBLE, 'y_path')
    s.fill(rect(BX0, 0, BX1 + 1, 0), 0, STONE_C, [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)], 'y_path')
    # 강 쪽 선착 경사로 (갈색 판자)
    s.fill(rect(BDX, BY1 + 1, BDX + BDW - 1, FD - 1), 0, WOOD_C, [('1x4', 90), ('1x6', 90), ('1x2', 90), ('1x1', 0)], 'y_slip', mix=False)
    # 동쪽 산울타리 (초록 2단) + 위 꽃
    hed = rect(78, 1, 79, 38)
    for L in (0, 1):
        s.fill(hed, L, 'green', [('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], 'y_hedge')
    for (x, y) in sorted(hed):
        if r.random() < 0.25:
            s.tryput('1x1', x, y, 2, 0, r.choice(['yellow', 'cream', 'pink']), 'y_flowers')
    # 뒤뜰: 빨래 건조대 2개 + 바구니 + 장작 + 디딤돌
    for x0 in (6, 16):
        for x in (x0, x0 + 5):
            for L in range(0, 7):
                s.put('column', x, 40, L, 0, TRIM_C, 'y_rack')
        s.put('1x6', x0, 40, 7, 90, WOOD_C, 'y_rack')
    for x in (26, 29):
        s.put('2x2', x, 39, 0, 0, WOOD_C, 'y_rack'); s.put('2x2', x, 39, 1, 0, WOOD_C, 'y_rack')
        s.put('1x1', x, 39, 2, 0, TRIM_C, 'y_rack')
    for i, x in enumerate(range(34, 46, 3)):
        s.put('2x3', x, 40, 0, 0, WOOD_C, 'y_wood')
        if i % 2 == 0:
            s.put('2x3', x, 40, 1, 0, WOOD_C, 'y_wood')
    s.fill(rect(21, 37, 24, 43), 0, STONE_C, COBBLE, 'y_path')


def grass_fill(s, target, seed=9):
    """풀(1x1 초록)로 총 블록 수를 정확히 맞춘다 (건물 밖 맨땅)."""
    r = random.Random(seed)
    inside = rect(MX0 + 1, MYG + 1, MX1 - 1, MYB - 1) | rect(BX0 + 1, BY0 + 1, BX1 - 1, BY1 - 1)
    free = [c for c in sorted(rect(0, 0, FW - 1, FD - 1) - inside) if (c[0], c[1], 0) not in s.g.occ]
    r.shuffle(free)
    while len(s.steps) < target and free:
        x, y = free.pop()
        s.put('1x1', x, y, 0, 0, 'green', 'y_grass')
    return len(s.steps) == target


def build_new_a():
    n0 = None
    for p12 in [i / 20 for i in range(16, -1, -1)]:   # 작은 경사 비율을 줄여 가며 목표 개수에 맞춘다
        s = B(p12)
        main_house(s); boat_house(s); yard(s)
        n0 = len(s.steps)
        if n0 <= TARGET - 60 and grass_fill(s, TARGET):
            print(f"작은 경사 비율 {p12:.2f}, 풀 전 {n0}")
            return s
    raise SystemExit(f"블록 {TARGET} 에 맞출 수 없음 (최소 {n0})")


def order_steps(s):
    """쌓는 순서: 아래층부터, 같은 층은 바깥(부지 가장자리)에서 안쪽으로."""
    def edge(b):
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        return min(min(xs), min(ys), FW - 1 - max(xs), FD - 1 - max(ys))
    order = sorted(s.steps, key=lambda b: (b.layer, edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], [s.part[b.id] for b in order]


# ------------------------------------------------------------------ 폐허
def cascade(g, bid):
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
    top_down = lambda: sorted(list(g.blocks.values()), key=lambda b: -b.layer)
    # 1) 꽃·배 윗부분·건조대 장대가 넘어져 흩어짐
    for b in top_down():
        p = part[b.id]
        if p == 'y_flowers' or (p == 'b_boat' and b.layer >= 3) or (p == 'y_rack' and b.layer >= 3):
            removed += cascade(g, b.id)
    # 2) 본채 지붕 앞 경사면 가운데가 꺼짐 + 서쪽 박공 꼭대기·굴뚝 윗부분 무너짐
    for box, lmin in (((12, 0, 36, 18), M_TOP + 1), ((0, 0, 5, 37), 30)):
        for b in top_down():
            if b.layer >= lmin and within(b, box):
                removed += try_remove(g, b.id)
    # 3) 본채 2층 앞벽 가운데가 허물어짐 (꽃상자째)
    for b in top_down():
        if within(b, (14, 0, 32, 2)) and b.layer >= 12:
            d = min(abs(c[0] - 23) for c in b.cells())
            if b.layer >= 13 + d * 0.9 + rnd.uniform(-1, 1):
                removed += try_remove(g, b.id)
    # 4) 배 창고: 길 쪽 동쪽 모서리가 비스듬히 무너지고 지붕에 구멍
    for b in top_down():
        if not within(b, (BX0, 0, FW - 1, BY1 + 1)):
            continue
        d = min(max(abs(x - BX1), abs(y - BY0) * 1.2) for x, y in b.cells())
        if b.layer >= 3 + d * 0.8 + rnd.uniform(-1, 1):
            removed += try_remove(g, b.id)
    for hx, hy, rr in ((57, 24, 4.6),):
        for b in top_down():
            if b.layer <= B_TOP or not within(b, (BX0, 0, FW - 1, BY1 + 1)):
                continue
            bx = sum(c[0] for c in b.cells()) / len(b.cells()); by = sum(c[1] for c in b.cells()) / len(b.cells())
            if (bx - hx) ** 2 + (by - hy) ** 2 < (rr + rnd.uniform(-0.8, 0.8)) ** 2:
                removed += try_remove(g, b.id)
    # 5) 흩어진 빠진 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    for b in top_down():
        if b.layer == 0 or part[b.id].startswith('y_'):
            continue
        if rnd.random() < 0.04 * (0.6 + 0.8 * b.layer / top):
            removed += try_remove(g, b.id)
    # 6) 빠진 블록은 무너진 자리 근처 바닥에 떨어진 채 남는다
    orig = {b.id: b for b in s.steps}
    failed = place_fallen_near(g, [orig[b.id] for b in removed], rnd)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    aging.assign_conditions(g, aging.AgingParams(seed=seed))
    h = Grid()
    idmap = {}
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
        idmap[n] = blk.id
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, {n: part[o] for n, o in idmap.items()}, len(removed)


def place_fallen_near(g, blocks, rnd, max_layer=4):
    failed = []
    for b in sorted(blocks, key=lambda b: -b.layer):
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        ox, oy = sum(xs) / len(xs), sum(ys) / len(ys)
        done = False
        for tries in range(400):
            sig = 2.5 + tries / 40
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
    old, old_parts, nrem = build_old(s)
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
    base = json.loads((ROOT / "export" / "plots" / f"plot_{PLOT}" / "plot.json").read_text(encoding="utf-8"))
    base.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    (out / "plot.json").write_text(json.dumps(base, ensure_ascii=False, indent=1), encoding="utf-8")
    cols = Counter(b.color for b in steps)
    types = Counter(b.type for b in steps)
    print(f"new_A {len(steps)}  old {len(old.blocks)}  높이 {max(b.layer for b in steps) + 1}단, 폐허에서 빠진 블록 {nrem}")
    print("색: " + ", ".join(f"{c} {n} ({n / len(steps):.0%})" for c, n in cols.most_common()))
    print("종류: " + ", ".join(f"{t} {n}" for t, n in types.most_common()))
    grp = Counter(p.split('_')[0] for p in step_parts)
    print("덩어리: " + ", ".join(f"{k} {n}" for k, n in grp.items()))
    bld = rect(MX0, MYU, MX1, MYB) | rect(BX0, BY0, BX1, BY1)
    print(f"건물 덮는 비율 {len(bld) / (FW * FD):.0%}")
    return s, steps, old, old_parts


if __name__ == "__main__":
    main()
