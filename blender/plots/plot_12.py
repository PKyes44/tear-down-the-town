"""부지 12 "돌 교회·종탑" 생성기 (피날레 랜드마크). v2 (2026-12-20): 건물 지침 BUILDING_BRIEF.md + 색 v6.

  python -I blender/plots/plot_12.py            -> export/plots/plot_12/{old,new_A}.json + plot.json supply 갱신
  python -I blender/plots/plot_12.py --preview  -> 데이터만 /tmp/plot12_preview/ 에 (스펙 시안용)

순수 Python. 시드 고정. plot_1.py 와 같은 방식: 재건 A 를 먼저 짓고, 폐허(old) = 같은 블록 집합을 무너뜨린 것
(블록은 사라지지 않고 떨어져 있다) → 철거한 블록 그대로 재건 (CLAUDE.md 1장).

영국 시골 교회형: 정면(남, y=0) 종탑 + 슬레이트 첨탑, 본당 + 양옆 측랑(외쪽 지붕), 뒤 성단, 북서 제의실(굴뚝).
벽은 한 겹. 부지 110x150칸 중 건물 바닥 70% 이상.
색 (recolor.py v6 부지 12): 벽 돌 회색, 문·창틀·의자 검은 목골조(timber), 지붕 슬레이트(blue), 모서리·돌림띠 크림.
"""
from __future__ import annotations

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

PLOT = 12
TARGET = 14603
FW, FD = 110, 150

STONE, TRIM, ROOF, WOOD, LEAF, FLOWER = "gray", "cream", "blue", "timber", "green", "white"

# 종탑 (정면 가운데, 부지 앞 가장자리에 붙음)
TX0, TY0, TS = 42, 0, 26
TX1, TY1 = TX0 + TS - 1, TY0 + TS - 1
T_TOP = 58
# 본당
NX0, NX1, NY0, NY1, N_TOP = 28, 81, 26, 125, 30
# 측랑 (외쪽 지붕)
AW = 20
LX0, RX1 = NX0 - AW, NX1 + AW          # 8, 101
SY0, SY1, S_TOP = NY0 + 2, NY1, 9
# 성단
CX0, CX1, CY0, CY1, C_TOP = 31, 78, NY1 + 1, FD - 1, 20
# 제의실 (굴뚝)
VX0, VX1, VY0, VY1, V_TOP = 8, 27, 128, 147, 20

W1 = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]


class B:
    """쌓기 도우미. put/fill 은 아래 받침이 있는 블록만 놓는다 (위에 매달린 블록 금지)."""

    def __init__(s):
        s.g = Grid(); s.steps = []; s.tag = {}

    def ok(s, b):
        if not all(0 <= x < FW and 0 <= y < FD for x, y in b.cells()):
            return False
        if any((x, y, b.layer) in s.g.occ for x, y in b.cells()):
            return False
        if b.layer == 0:
            return True
        for x, y in b.bottom_contact():
            o = s.g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in s.g.blocks[o].top_contact():
                return True
        return False

    def put(s, t, x, y, L, rot, c, tag=""):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        if not s.ok(b):
            return False
        s.g.place(b); s.steps.append(b); s.tag[b.id] = tag
        return True

    def fill(s, cells, L, c, opts=W1, mix=True, tag=""):
        cells = set(cells)
        rr = random.Random(L * 7919 + len(s.steps))
        for (x, y) in sorted(cells):
            if (x, y, L) in s.g.occ:
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big); o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(len(s.steps), t, c, (x, y, L), rot)
                if all(cc in cells for cc in b.cells()) and s.ok(b):
                    s.g.place(b); s.steps.append(b); s.tag[b.id] = tag
                    break


def line_x(x0, x1, y):
    return {(x, y) for x in range(x0, x1 + 1)}


def line_y(x, y0, y1):
    return {(x, y) for y in range(y0, y1 + 1)}


def walls(s, segs, L0, top, tag, wins=(), quoins=(), band=(), door=None):
    """한 겹 벽. wins = [(axis, a, b0, w, l0, l1)] axis 'x' = x 방향 벽(y=b0, x=a..a+w-1), 'y' = y 방향 벽(x=b0, y=a..).
    창: 아래 크림 창턱, 옆 검은 나무 틀, 위 크림 아치 (w=2 → arch 1x4, w=4 → arch6).
    quoins = 크림 모서리 칸 (짝수 단). band = 크림 돌림띠 단. door = (axis, a, b0, w, top) 검은 나무 문."""
    for L in range(L0, top + 1):
        cells = set(segs)
        for ax, a, b0, w, l0, l1 in wins:
            op = {(a + i, b0) for i in range(w)} if ax == 'x' else {(b0, a + i) for i in range(w)}
            jb = {(a - 1, b0), (a + w, b0)} if ax == 'x' else {(b0, a - 1), (b0, a + w)}
            sx, sy = (a - 1, b0) if ax == 'x' else (b0, a - 1)
            r = 90 if ax == 'x' else 0
            if L == l0 - 1:
                s.put('1x6' if w == 4 else '1x4', sx, sy, L, r, TRIM, tag + "_win")
            if l0 <= L <= l1:
                cells -= op
                for (x, y) in jb & cells:
                    s.put('1x1', x, y, L, 0, WOOD, tag + "_win")
            if L == l1 + 1:
                s.put('arch6' if w == 4 else 'arch', sx, sy, L, r, TRIM, tag + "_win")
        if door:
            ax, a, b0, w, dtop = door
            op = {(a + i, b0) for i in range(w)} if ax == 'x' else {(b0, a + i) for i in range(w)}
            fr = {(a - 1, b0), (a + w, b0)} if ax == 'x' else {(b0, a - 1), (b0, a + w)}
            if L <= dtop:
                s.fill(op, L, WOOD, [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)] if ax == 'x'
                       else [('1x4', 0), ('1x3', 0), ('1x2', 0), ('1x1', 0)], mix=False, tag=tag + "_door")
                for (x, y) in fr:
                    s.put('1x1', x, y, L, 0, TRIM, tag + "_door")
            elif L == dtop + 1:
                span = {(a - 1 + i, b0) for i in range(w + 2)} if ax == 'x' else {(b0, a - 1 + i) for i in range(w + 2)}
                s.fill(span, L, TRIM, [('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)] if ax == 'x'
                       else [('1x6', 0), ('1x4', 0), ('1x2', 0), ('1x1', 0)], mix=False, tag=tag + "_door")
        if L % 2 == 0:
            for (x, y) in quoins:
                if (x, y) in cells:
                    s.put('1x1', x, y, L, 0, TRIM, tag + "_wall")
        s.fill(cells, L, TRIM if (L in band or L == top) else STONE, tag=tag + "_wall")


def gable_roof(s, x0, x1, y0, y1, L0, gables, tag, ov=1):
    """맞배지붕: 용마루 y 방향, 한 단에 1칸씩 (약 50°), 처마 ov 칸 돌출. 박공벽은 한 겹."""
    L = L0; k = 0
    while True:
        xl, xr = x0 - ov + k, x1 + ov - 1 - k
        if xr - xl < 2:
            break
        rq = random.Random(L * 31 + x0)
        for y in range(y0, y1 + 1, 2):
            for xx, rt in ((xl, 270), (xr, 90)):
                if rq.random() < 0.08 or not s.put('slope', xx, y, L, rt, ROOF, tag + "_roof"):
                    s.put('slope12', xx, y, L, rt, ROOF, tag + "_roof"); s.put('slope12', xx, y + 1, L, rt, ROOF, tag + "_roof")
        gab = set()
        if 'f' in gables:
            gab |= line_x(max(xl + 2, x0), min(xr - 1, x1), y0)
        if 'b' in gables:
            gab |= line_x(max(xl + 2, x0), min(xr - 1, x1), y1)
        s.fill(gab, L, STONE, tag=tag + "_gable")
        L += 1; k += 1
    s.fill({(x, y) for x in range(xl, xr + 2) for y in range(y0, y1 + 1)}, L, STONE,
           [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], mix=False, tag=tag + "_roof")
    return L


def lean_to(s, xo, xi, y0, y1, L0, tag):
    """측랑 외쪽 지붕: 바깥 벽 xo 에서 본당 쪽 xi 로 한 단에 1칸씩 올라간다 (처마 1칸). 끝벽(y0, y1) 삼각형."""
    step = 1 if xi > xo else -1
    rot = 270 if step > 0 else 90
    k = 0
    while True:
        xs = xo - 1 + k if step > 0 else xo - k        # 경사 블록 2칸의 최소 x
        if (step > 0 and xs + 1 > xi) or (step < 0 and xs < xi):
            break
        L = L0 + k
        rq = random.Random(L * 17 + xo)
        for y in range(y0, y1 + 1, 2):
            if rq.random() < 0.08 or not s.put('slope', xs, y, L, rot, ROOF, tag + "_roof"):
                s.put('slope12', xs, y, L, rot, ROOF, tag + "_roof"); s.put('slope12', xs, y + 1, L, rot, ROOF, tag + "_roof")
        a, b = (xs + 2, xi) if step > 0 else (xi, xs - 1)
        if a <= b:
            s.fill(line_x(a, b, y0) | line_x(a, b, y1), L, STONE, tag=tag + "_gable")
        k += 1
    return L0 + k


def build_tower(s):
    x0, y0, x1, y1 = TX0, TY0, TX1, TY1
    rg = line_x(x0, x1, y0) | line_x(x0, x1, y1) | line_y(x0, y0, y1) | line_y(x1, y0, y1)
    cx = x0 + TS // 2
    q = {(x0, y0), (x1, y0), (x0, y1), (x1, y1), (x0 + 1, y0), (x1 - 1, y0), (x0, y0 + 1), (x1, y0 + 1)}
    wins = []
    for (l0, l1) in ((23, 30), (37, 42)):           # 좁은 창 (2칸) 앞·옆
        wins += [('x', cx - 1, y0, 2, l0, l1), ('y', y0 + 12, x0, 2, l0, l1), ('y', y0 + 12, x1, 2, l0, l1)]
    for i in (6, 16):                                  # 종루 큰 창 (4칸, 사면 2개씩)
        wins += [('x', x0 + i, y0, 4, 47, 55), ('x', x0 + i, y1, 4, 47, 55),
                 ('y', y0 + i, x0, 4, 47, 55), ('y', y0 + i, x1, 4, 47, 55)]
    walls(s, rg, 0, T_TOP, "tower", wins=wins, quoins=q, band=(20, 35, 45), door=('x', cx - 3, y0, 6, 12))
    # 슬레이트 첨탑: 벽 위에서 바로 시작, 2단에 1칸씩 (약 67°, 가파름)
    L = T_TOP + 1; k = 0
    while True:
        a0, b0, a1, b1 = x0 + k, y0 + k, x1 - k, y1 - k
        if a1 - a0 + 1 < 4:
            break
        if k > 0:
            s.fill(line_x(a0, a1, b0) | line_x(a0, a1, b1) | line_y(a0, b0, b1) | line_y(a1, b0, b1), L, ROOF,
                   [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], tag="spire")
            L += 1
        for (qx, qy) in ((a0, b0), (a1 - 1, b0), (a0, b1 - 1), (a1 - 1, b1 - 1)):
            s.put('2x2', qx, qy, L, 0, ROOF, "spire")
        for y in range(b0 + 2, b1 - 1, 2):
            s.put('slope', a0, y, L, 270, ROOF, "spire"); s.put('slope', a1 - 1, y, L, 90, ROOF, "spire")
        for x in range(a0 + 2, a1 - 1, 2):
            s.put('slope', x, b0, L, 0, ROOF, "spire"); s.put('slope', x, b1 - 1, L, 180, ROOF, "spire")
        L += 1; k += 1
    s.fill({(x, y) for x in range(a0, a1 + 1) for y in range(b0, b1 + 1)}, L, ROOF, [('2x2', 0), ('1x2', 0), ('1x1', 0)], mix=False, tag="spire")
    for i in range(1, 4):
        s.put('column', a0 + 1, b0 + 1, L + i, 0, TRIM, "spire")
    s.put('1x1', a0 + 1, b0 + 1, L + 4, 0, "yellow", "spire")


def build_church(s):
    build_tower(s)
    # 본당: 측랑 지붕 위로 고창 (쌍창)
    seg = line_x(NX0, NX1, NY0) | line_x(NX0, NX1, NY1) | line_y(NX0, NY0, NY1) | line_y(NX1, NY0, NY1)
    wins = []
    for x in (NX0 + 4, NX1 - 7):      # 앞벽 양옆 (종탑 밖으로 보이는 곳)
        wins.append(('x', x, NY0, 4, 14, 24))
    walls(s, seg, 0, N_TOP, "nave", wins=wins, quoins={(NX0, NY0), (NX1, NY0), (NX0, NY1), (NX1, NY1)})
    gable_roof(s, NX0, NX1, NY0, NY1, N_TOP + 1, "fb", "nave")
    # 측랑 2개 (외쪽 지붕)
    for side in ('l', 'r'):
        xo = LX0 if side == 'l' else RX1
        xi = NX0 - 1 if side == 'l' else NX1 + 1
        a, b = sorted((xo, xi))
        seg = line_y(xo, SY0, SY1) | line_x(a, b, SY0) | line_x(a, b, SY1)
        wins = [('y', SY0 + 8 + 16 * i, xo, 4, 2, 7) for i in range(6) if SY0 + 12 + 16 * i <= SY1 - 2]
        wins.append(('x', a + 4 if side == 'l' else b - 7, SY0, 4, 2, 7))
        door = ('x', (a + b) // 2 + 2, SY0, 4, 7) if side == 'r' else None   # 남쪽 옆문
        walls(s, seg, 0, S_TOP, "aisle_" + side, wins=wins, door=door, quoins={(xo, SY0), (xo, SY1)})
        lean_to(s, xo, xi, SY0, SY1, S_TOP + 1, "aisle_" + side)
    # 성단: 뒷벽 세 창 (가운데 높게)
    seg = line_y(CX0, CY0, CY1) | line_y(CX1, CY0, CY1) | line_x(CX0, CX1, CY1)
    m = (CX0 + CX1) // 2
    wins = [('x', m - 8, CY1, 4, 5, 13), ('x', m - 2, CY1, 4, 4, 15), ('x', m + 4, CY1, 4, 5, 13),
            ('y', CY0 + 5, CX0, 4, 5, 12), ('y', CY0 + 14, CX0, 4, 5, 12), ('y', CY0 + 5, CX1, 4, 5, 12), ('y', CY0 + 14, CX1, 4, 5, 12)]
    walls(s, seg, 0, C_TOP, "chancel", wins=wins, quoins={(CX0, CY1), (CX1, CY1)})
    gable_roof(s, CX0, CX1, CY0, CY1, C_TOP + 1, "b", "chancel")
    # 제의실 + 바깥 굴뚝
    seg = line_x(VX0, VX1, VY0) | line_x(VX0, VX1, VY1) | line_y(VX0, VY0, VY1) | line_y(VX1, VY0, VY1)
    walls(s, seg, 0, V_TOP, "vestry", wins=[('y', VY0 + 4, VX0, 2, 5, 11), ('y', VY0 + 13, VX0, 2, 5, 11), ('x', VX0 + 8, VY1, 4, 5, 11)],
          door=('y', VY0 + 8, VX1, 3, 9), quoins={(VX0, VY0), (VX1, VY0), (VX0, VY1), (VX1, VY1)})
    top = gable_roof(s, VX0, VX1, VY0, VY1, V_TOP + 1, "fb", "vestry")
    for L in range(0, top + 4):
        s.fill({(x, y) for x in (VX0 - 3, VX0 - 2) for y in (VY0 + 9, VY0 + 10)}, L,
               TRIM if L >= top + 2 else STONE, [('2x2', 0), ('1x2', 0), ('1x1', 0)], mix=False, tag="vestry_chimney")


def build_inside(s):
    """본당 바닥 0단 (돌 2x2, 가운데 통로 크림) + 검은 나무 의자 + 제단."""
    s.fill({(x, y) for x in range(53, 57) for y in range(NY0 + 1, NY1 - 10)}, 0, TRIM, [('2x6', 0), ('2x4', 0), ('2x2', 0)], mix=False, tag="floor")
    for i in range(9):
        r = NY0 + 12 + 8 * i
        for xa in (NX0 + 5, NX0 + 31):
            s.fill({(x, y) for x in range(xa, xa + 18) for y in (r, r + 1)}, 0, WOOD,
                   [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0)], mix=False, tag="pews")
            s.fill({(x, r) for x in range(xa, xa + 18)}, 1, WOOD, [('1x6', 90), ('1x4', 90), ('1x2', 90)], mix=False, tag="pews")
    alt = {(x, y) for x in range(48, 62) for y in range(NY1 - 9, NY1 - 5)}
    for L in range(0, 3):
        s.fill(alt, L, TRIM, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)], mix=False, tag="altar")


def outside(x, y):
    """건물 바깥 땅인가 (마당 장식·풀 자리)."""
    return not ((TX0 <= x <= TX1 and TY0 <= y <= TY1) or (NX0 <= x <= NX1 and NY0 <= y <= NY1)
                or (LX0 - 1 <= x <= NX0 and SY0 <= y <= SY1) or (NX1 <= x <= RX1 + 1 and SY0 <= y <= SY1)
                or (CX0 <= x <= CX1 and CY0 <= y <= CY1) or (VX0 - 3 <= x <= VX1 and VY0 <= y <= VY1))


def build_yard(s):
    """좁은 마당: 정면 양옆 산울타리 + 꽃, 옆·뒤 풀밭 (블록 수 맞춤용 풀 1x1)."""
    for x0 in (2, 104):
        for L in range(3):
            s.fill({(x, y) for x in range(x0, x0 + 4) for y in range(2, 24)}, L, LEAF,
                   [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], tag="yard_garden")
    rf = random.Random(4)
    for x in range(FW):
        for y in range(FD):
            if outside(x, y) and (x, y, 0) not in s.g.occ and (y < 26 and (34 <= x <= 40 or 69 <= x <= 75)) and rf.random() < 0.5:
                s.put('1x1', x, y, 0, 0, rf.choice([LEAF, FLOWER, "yellow", LEAF]), "yard_garden")


def build_new_a():
    s = B()
    build_church(s)
    s.n_building = len(s.steps)
    build_inside(s)
    build_yard(s)
    r = random.Random(12)
    free = [(x, y) for x in range(FW) for y in range(FD) if outside(x, y) and (x, y, 0) not in s.g.occ]
    r.shuffle(free)
    while len(s.steps) < TARGET and free:
        x, y = free.pop()
        s.put('1x1', x, y, 0, 0, LEAF, "yard_grass")
    return s


def coverage():
    cells = set()
    for (a, b, c, d) in ((TX0, TY0, TX1, TY1), (NX0, NY0, NX1, NY1), (LX0, SY0, NX0, SY1), (NX1, SY0, RX1, SY1),
                         (CX0, CY0, CX1, CY1), (VX0, VY0, VX1, VY1)):
        cells |= {(x, y) for x in range(a, c + 1) for y in range(b, d + 1)}
    return len(cells) / (FW * FD)


def heightmap(g):
    h = {}
    for (x, y, L) in g.occ:
        if L + 1 > h.get((x, y), 0):
            h[(x, y)] = L + 1
    return h


def drop_block(g, h, b, x, y, rot, maxL):
    """중력으로 (x, y) 에 떨어뜨린다: 가장 높은 받침 위에 놓이고 아래가 받쳐야 한다."""
    nb = Block(b.id, b.type, b.color, (x, y, 0), rot)
    cells = nb.cells()
    if not all(0 <= cx < FW and 0 <= cy < FD for cx, cy in cells):
        return False
    L = max(h.get(c, 0) for c in cells)
    if L > maxL:
        return False
    nb = Block(b.id, b.type, b.color, (x, y, L), rot)
    if any((cx, cy, L) in g.occ for cx, cy in cells):
        return False
    if L > 0 and not any((cx, cy, L - 1) in g.occ and (cx, cy) in g.blocks[g.occ[(cx, cy, L - 1)]].top_contact()
                         for cx, cy in nb.bottom_contact()):
        return False
    g.place(nb)
    for c in cells:
        h[c] = L + 1
    return True


def build_old(a: B):
    g = a.g.copy()
    tag = a.tag
    orig = {b.id: b for b in a.steps}
    rnd = random.Random(1212)
    noise = aging._h
    gone = set()

    def rm(bid):
        if bid in g.blocks:
            g.remove(bid); gone.add(bid)

    for b in list(g.blocks.values()):
        x, y, L = b.pos
        t = tag[b.id]
        if t.startswith(("tower", "spire")) and L > 0:      # 1) 첨탑 무너짐, 종탑 동쪽이 더 깊게 부러짐
            if L > 64 - (x - TX0) * 0.55 + noise(x // 2, y // 2) * 5:
                rm(b.id); continue
        if t.startswith(("nave_roof", "nave_gable")):       # 2) 본당 지붕 가운데 붕괴
            e1 = ((x - 55) / 34) ** 2 + ((y - 76) / (16 + 4 * noise(x // 3))) ** 2
            e2 = ((x - 66) / 8) ** 2 + ((y - 110) / 6) ** 2
            if e1 < 1 or e2 < 1:
                rm(b.id); continue
        if t.startswith("aisle_r") and 56 <= y <= 100:       # 3) 동쪽 측랑 지붕·벽 무너짐
            if L > 3 + abs(y - 78) * 0.45 + noise(x, y // 3) * 2:
                rm(b.id); continue
        if t.startswith("chancel"):                          # 4) 성단 북동 모서리
            if L > 4 + (abs(x - CX1) + abs(y - CY1)) * 0.5 + noise(x // 2, y // 2) * 3:
                rm(b.id); continue
        if t == "vestry_chimney" and L > 8:                  # 5) 굴뚝 쓰러짐 + 제의실 지붕 구멍
            rm(b.id); continue
        if t.startswith("vestry_roof") and noise(x // 3, y // 3) < 0.45:
            rm(b.id); continue
        if t in ("yard_garden", "pews") and rnd.random() < 0.55:
            rm(b.id); continue
    top = max(b.layer for b in g.blocks.values())
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        if b.layer > 2 and not tag[b.id].startswith("yard") and rnd.random() < 0.02 * (0.5 + b.layer / top):
            rm(b.id)
    while True:                                           # 매달린 블록 정리 (아래 받침 기준)
        bad = set(st.unstable_blocks(g))
        if not bad:
            break
        for i in bad:
            rm(i)
    h = heightmap(g)
    failed = []
    for i in sorted(gone, key=lambda i: orig[i].layer):
        b = orig[i]
        cx = sum(c[0] for c in b.cells()) / len(b.cells())
        cy = sum(c[1] for c in b.cells()) / len(b.cells())
        L = b.layer
        t = tag[i]
        if t.startswith(("tower", "spire")):          # 종탑은 동쪽 앞마당으로 쏟아짐
            sx, sy, spread, maxL = cx + 12 + L * 0.15, cy + 4, 3 + L * 0.1, 8
        elif t.startswith("yard"):
            sx, sy, spread, maxL = cx, cy, 4, 2
        else:
            sx, sy, spread, maxL = cx, cy, 2.5 + L * 0.12, 7
        for tries in range(600):
            k = 1 + tries / 80
            if drop_block(g, h, b, int(round(rnd.gauss(sx, spread * k))), int(round(rnd.gauss(sy, spread * k))),
                          rnd.choice((0, 90, 180, 270)), maxL + tries // 100):
                break
        else:
            failed.append(b)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g), "폐허가 불안정"
    key = lambda bl: f"{bl.type}:{bl.color}"
    assert Counter(map(key, g.blocks.values())) == Counter(map(key, a.steps)), "폐허와 재건 A 구성이 다르다"
    aging.assign_conditions(g, aging.AgingParams(seed=12, dirty=0.40, cracked=0.13))
    out = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        out.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(out)
    for blk in out.blocks.values():
        blk.supported_by = sb[blk.id]
    return out, len(gone)


def _edge(b):
    x, y = b.pos[0], b.pos[1]
    return -min(x, FW - x, y, FD - y)


def main():
    preview = "--preview" in sys.argv
    a = build_new_a()
    print(f"건물 블록 {a.n_building}, 전체 {len(a.steps)}, 바닥 덮음 {coverage():.0%}")
    if len(a.steps) != TARGET:
        raise SystemExit(f"블록 {len(a.steps)} ≠ 목표 {TARGET}")
    assert not st.unstable_blocks(a.g), "재건 A 가 불안정"
    steps_sorted = sorted(a.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    steps = [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(steps_sorted)]
    ok, bad = st.build_order_stable(steps)
    assert ok, f"재건 순서 {bad} 단계에서 지지 실패"
    old, n_fallen = build_old(a)
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    out = Path("/tmp/plot12_preview") if preview else ROOT / "export" / "plots" / "plot_12"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    print(f"new_A {len(steps)}  old {len(old.blocks)}  떨어진 블록 {n_fallen}")
    print("부분별:", dict(Counter(a.tag[b.id].split("_")[0] for b in a.steps)))
    print("색:", {c: f"{n} ({n / len(steps):.0%})" for c, n in Counter(b.color for b in steps).most_common()})
    mx = max(b.layer for b in steps)
    print("최고 단:", mx, "→", round((mx + 1) * 0.228, 1), "m")
    if not preview:
        pj = out / "plot.json"
        meta = json.loads(pj.read_text(encoding="utf-8"))
        meta.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
        save_json(pj, meta)


if __name__ == "__main__":
    main()
