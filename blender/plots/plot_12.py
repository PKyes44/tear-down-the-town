"""부지 12 "돌 교회·종탑" 생성기 (피날레 랜드마크). v2 (2026-12-20): 건물 지침 BUILDING_BRIEF.md + 색 v6.

  python -I blender/plots/plot_12.py            -> export/plots/plot_12/{old,new_A}.json + plot.json supply 갱신
  python -I blender/plots/plot_12.py --preview  -> 데이터만 /tmp/plot12_preview/ 에 (스펙 시안용)

순수 Python. 시드 고정. plot_1.py 와 같은 방식: 재건 A 를 먼저 짓고, 폐허(old) = 같은 블록 집합을 무너뜨린 것
(블록은 사라지지 않고 떨어져 있다) → 철거한 블록 그대로 재건 (CLAUDE.md 1장).

v3 (2026-12-22, 사용자 레퍼런스: 로마네스크 쌍탑 교회 사진 2장): 길 쪽(남, y=0) 큰 박공 정면 + 3단 둥근 창,
가운데 몸체 양옆에 정사각 쌍탑 + 가파른 사각뿔 슬레이트 지붕, 뒤쪽 측랑(외쪽 지붕), 뒤 성단, 앞 모서리 작은 부속 예배당 2채.
처마 밑 작은 아치 띠(롬바르드 띠), 둥근 아치 쌍창. 벽은 한 겹, 부지 110x150칸 중 건물 바닥 70% 이상.
색: 벽 사암 (분홍·버터 회반죽 색 섞음, 레퍼런스의 붉은·황토 사암), 아치·띠 크림, 지붕 슬레이트(blue), 문 검은 나무(timber).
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

STONE = (("pink", "butter"), (6, 4))     # 사암: 블록마다 분홍/버터 중 하나 (fill 이 고른다)
TRIM, ROOF, WOOD, LEAF, FLOWER = "cream", "blue", "timber", "green", "white"

# 가운데 몸체 (정면 박공 → 뒤로 이어지는 본당)
MX0, MX1, MY0, MY1, M_TOP = 30, 79, 0, 119, 26
# 쌍탑 (몸체 양옆)
TW, T_TOP = 20, 50
TL, TR, TY0 = 10, 80, 34                 # 왼쪽 탑 x0, 오른쪽 탑 x0, 두 탑 y0
# 측랑 (탑 뒤, 외쪽 지붕)
SXL, SXR, SY0, SY1, S_TOP = 12, 97, 54, 135, 7
# 성단
CX0, CX1, CY0, CY1, C_TOP = 37, 72, MY1 + 1, FD - 1, 18
# 앞 모서리 부속 예배당 (사각뿔 지붕)
AXS, AY0, AS, A_TOP = (12, 80), 8, 18, 14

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
            col = c if isinstance(c, str) else rr.choices(c[0], c[1])[0]
            for t, rot in o:
                b = Block(len(s.steps), t, col, (x, y, L), rot)
                if all(cc in cells for cc in b.cells()) and s.ok(b):
                    s.g.place(b); s.steps.append(b); s.tag[b.id] = tag
                    break


def line_x(x0, x1, y):
    return {(x, y) for x in range(x0, x1 + 1)}


def line_y(x, y0, y1):
    return {(x, y) for y in range(y0, y1 + 1)}


def walls(s, segs, L0, top, tag, wins=(), quoins=(), band=(), door=None, arcade=()):
    """한 겹 벽. wins = [(axis, a, b0, w, l0, l1)] axis 'x' = x 방향 벽(y=b0, x=a..a+w-1), 'y' = y 방향 벽(x=b0, y=a..).
    창: 아래 크림 창턱, 옆 크림 틀, 위 크림 아치 (w=2 → arch 1x4, w=4 → arch6).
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
                    s.put('1x1', x, y, L, 0, TRIM, tag + "_win")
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
        if L in arcade:   # 롬바르드 띠: 작은 아치(1x4)를 벽 따라 줄지어 놓는다
            _arcade(s, cells, L, tag + "_arcade")
        if L % 2 == 0:
            for (x, y) in quoins:
                if (x, y) in cells:
                    s.put('1x1', x, y, L, 0, TRIM, tag + "_wall")
        s.fill(cells, L, TRIM if (L in band or L == top) else STONE, tag=tag + "_wall")


def _arcade(s, cells, L, tag):
    xs = {}
    for (x, y) in cells:
        xs.setdefault(('y', y), []).append(x); xs.setdefault(('x', x), []).append(y)
    for (ax, k), vals in xs.items():
        vals = sorted(vals)
        run = [vals[0]]
        for v in vals[1:] + [None]:
            if v is not None and v == run[-1] + 1:
                run.append(v); continue
            if len(run) >= 8:
                for i in range(run[0] + 2, run[-1] - 4, 4):
                    if ax == 'y':
                        s.put('arch', i, k, L, 90, TRIM, tag)
                    else:
                        s.put('arch', k, i, L, 0, TRIM, tag)
            run = [v] if v is not None else []


def hip_roof(s, x0, y0, x1, y1, L0, tag, per=1, ov=1, finial=False):
    """사각뿔(모임) 지붕: 사면 경사, 처마 ov 칸. per=2 면 2단에 1칸 (탑 지붕처럼 가파름)."""
    L = L0; k = -ov
    while True:
        a0, b0, a1, b1 = x0 + k, y0 + k, x1 - k, y1 - k
        if a1 - a0 + 1 < 4 or b1 - b0 + 1 < 4:
            break
        if per == 2 and k > -ov:
            s.fill(line_x(a0, a1, b0) | line_x(a0, a1, b1) | line_y(a0, b0, b1) | line_y(a1, b0, b1), L, ROOF, tag=tag)
            L += 1
        for (qx, qy) in ((a0, b0), (a1 - 1, b0), (a0, b1 - 1), (a1 - 1, b1 - 1)):
            s.put('2x2', qx, qy, L, 0, ROOF, tag)
        for y in range(b0 + 2, b1 - 1, 2):
            s.put('slope', a0, y, L, 270, ROOF, tag); s.put('slope', a1 - 1, y, L, 90, ROOF, tag)
        for x in range(a0 + 2, a1 - 1, 2):
            s.put('slope', x, b0, L, 0, ROOF, tag); s.put('slope', x, b1 - 1, L, 180, ROOF, tag)
        L += 1; k += 1
    s.fill({(x, y) for x in range(a0, a1 + 1) for y in range(b0, b1 + 1)}, L, ROOF, [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)], mix=False, tag=tag)
    if finial:
        for i in range(1, 4):
            s.put('column', a0 + 1, b0 + 1, L + i, 0, WOOD, tag)
        s.put('1x1', a0 + 1, b0 + 1, L + 4, 0, "yellow", tag)
    return L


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
                if rq.random() < 0.04 or not s.put('slope', xx, y, L, rt, ROOF, tag + "_roof"):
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
            if rq.random() < 0.04 or not s.put('slope', xs, y, L, rot, ROOF, tag + "_roof"):
                s.put('slope12', xs, y, L, rot, ROOF, tag + "_roof"); s.put('slope12', xs, y + 1, L, rot, ROOF, tag + "_roof")
        a, b = (xs + 2, xi) if step > 0 else (xi, xs - 1)
        if a <= b:
            s.fill(line_x(a, b, y0) | line_x(a, b, y1), L, STONE, tag=tag + "_gable")
        k += 1
    return L0 + k


def ring_cells(x0, y0, x1, y1):
    return line_x(x0, x1, y0) | line_x(x0, x1, y1) | line_y(x0, y0, y1) | line_y(x1, y0, y1)


def build_tower(s, x0, tag):
    y0 = TY0
    x1, y1 = x0 + TW - 1, y0 + TW - 1
    out = x0 if x0 < MX0 else x1                  # 바깥쪽 옆면
    wins = []
    wins += [('x', x0 + 9, y0, 2, 26, 31), ('y', y0 + 9, out, 2, 26, 31)]           # 아래 외창
    for i in (3, 7, 11, 15):                                                    # 1단 종루: 사면 쌍창
        if i in (7, 11):
            wins += [('x', x0 + i, y0, 2, 36, 40), ('x', x0 + i, y1, 2, 36, 40), ('y', y0 + i, out, 2, 36, 40)]
    for i in (3, 7, 11, 15):                                                    # 2단 종루: 사면 네 창
        wins += [('x', x0 + i, y0, 2, 44, 49), ('x', x0 + i, y1, 2, 44, 49), ('y', y0 + i, out, 2, 44, 49)]
    walls(s, ring_cells(x0, y0, x1, y1), 0, T_TOP, tag, wins=wins, band=(24, 34, 42), arcade=(T_TOP - 1,),
          quoins={(x0, y0), (x1, y0), (x0, y1), (x1, y1)})
    hip_roof(s, x0, y0, x1, y1, T_TOP + 1, tag + "_roof", per=2, finial=True)


def build_church(s):
    # 가운데 몸체: 정면 박공 (3단 둥근 창 + 문) + 옆벽 높은 창
    seg = ring_cells(MX0, MY0, MX1, MY1)
    m = (MX0 + MX1) // 2          # 54 (가운데 칸 54, 55)
    wins = []
    for dx in (-10, 8):                                  # 정면 1단: 문 양옆 큰 창
        wins.append(('x', m + dx, MY0, 4, 3, 11))
    for dx in (-14, -2, 10):                             # 정면 2단: 세 창
        wins.append(('x', m + dx, MY0, 4, 15, 23))
    for y in range(64, MY1 - 6, 12):                     # 옆벽 고창 (측랑 지붕 위)
        wins += [('y', y, MX0, 2, 20, 23), ('y', y, MX1, 2, 20, 23)]
    for y in (8, 20):                                    # 옆벽 앞쪽 (부속 예배당 위)
        wins += [('y', y, MX0, 4, 15, 23)]
    walls(s, seg, 0, M_TOP, "main", wins=wins, door=('x', m - 3, MY0, 8, 11), band=(13,), arcade=(M_TOP - 1, 12),
          quoins={(MX0, MY0), (MX1, MY0), (MX0, MY1), (MX1, MY1)})
    gable_roof(s, MX0, MX1, MY0, MY1, M_TOP + 1, "fb", "main")
    # 쌍탑
    build_tower(s, TL, "towerL")
    build_tower(s, TR, "towerR")
    # 측랑 2개 (탑 뒤)
    for side in ('l', 'r'):
        xo = SXL if side == 'l' else SXR
        xi = MX0 - 1 if side == 'l' else MX1 + 1
        a, b = sorted((xo, xi))
        seg = line_y(xo, SY0, SY1) | line_x(a, b, SY0) | line_x(a, b, SY1)
        wins = [('y', SY0 + 6 + 12 * i, xo, 2, 2, 5) for i in range(7) if SY0 + 8 + 12 * i <= SY1 - 2]
        walls(s, seg, 0, S_TOP, "aisle_" + side, wins=wins, arcade=(S_TOP - 1,), quoins={(xo, SY0), (xo, SY1)})
        lean_to(s, xo, xi, SY0, SY1, S_TOP + 1, "aisle_" + side)
    # 성단 (뒤)
    seg = line_y(CX0, CY0, CY1) | line_y(CX1, CY0, CY1) | line_x(CX0, CX1, CY1)
    c = (CX0 + CX1) // 2
    wins = [('x', c - 8, CY1, 4, 4, 12), ('x', c - 1, CY1, 2, 3, 14), ('x', c + 6, CY1, 4, 4, 12),
            ('y', CY0 + 8, CX0, 4, 4, 12), ('y', CY0 + 18, CX0, 4, 4, 12), ('y', CY0 + 8, CX1, 4, 4, 12), ('y', CY0 + 18, CX1, 4, 4, 12)]
    walls(s, seg, 0, C_TOP, "chancel", wins=wins, arcade=(C_TOP - 1,), quoins={(CX0, CY1), (CX1, CY1)})
    gable_roof(s, CX0, CX1, CY0, CY1, C_TOP + 1, "b", "chancel")
    # 앞 모서리 부속 예배당 2채 (사각뿔 지붕)
    for i, ax in enumerate(AXS):
        x1, y1 = ax + AS - 1, AY0 + AS - 1
        out = ax if ax < MX0 else x1
        tg = "annex" + "LR"[i]
        walls(s, ring_cells(ax, AY0, x1, y1), 0, A_TOP, tg,
              wins=[('x', ax + 7, AY0, 4, 3, 9), ('y', AY0 + 7, out, 4, 3, 9)], arcade=(A_TOP - 1,),
              quoins={(ax, AY0), (x1, AY0), (ax, y1), (x1, y1)})
        hip_roof(s, ax, AY0, x1, y1, A_TOP + 1, tg + "_roof")


def build_inside(s):
    """본당 가운데 통로 (크림) + 검은 나무 의자 + 제단."""
    s.fill({(x, y) for x in range(53, 57) for y in range(MY0 + 16, MY1 - 10)}, 0, TRIM, [('2x6', 0), ('2x4', 0), ('2x2', 0)], mix=False, tag="floor")
    for i in range(8):
        r = MY0 + 30 + 9 * i
        for xa in (MX0 + 4, MX0 + 28):
            s.fill({(x, y) for x in range(xa, xa + 18) for y in (r, r + 1)}, 0, WOOD,
                   [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0)], mix=False, tag="pews")
            s.fill({(x, r) for x in range(xa, xa + 18)}, 1, WOOD, [('1x6', 90), ('1x4', 90), ('1x2', 90)], mix=False, tag="pews")
    alt = {(x, y) for x in range(48, 62) for y in range(MY1 - 9, MY1 - 5)}
    for L in range(0, 3):
        s.fill(alt, L, TRIM, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)], mix=False, tag="altar")


BOXES = [(MX0, MY0, MX1, MY1), (TL, TY0, TL + TW - 1, TY0 + TW - 1), (TR, TY0, TR + TW - 1, TY0 + TW - 1),
         (SXL, SY0, MX0, SY1), (MX1, SY0, SXR, SY1), (CX0, CY0, CX1, CY1)] + \
        [(ax, AY0, ax + AS - 1, AY0 + AS - 1) for ax in AXS]


def outside(x, y):
    """건물 바깥 땅인가 (처마 1칸 포함)."""
    return not any(a - 1 <= x <= c + 1 and b - 1 <= y <= d + 1 for (a, b, c, d) in BOXES)


def build_yard(s):
    """좁은 마당: 정면 양옆 꽃밭, 나머지 풀 1x1 (블록 수 맞춤)."""
    rf = random.Random(4)
    for x in range(FW):
        for y in range(FD):
            if outside(x, y) and (x, y, 0) not in s.g.occ and y < 30 and rf.random() < 0.25:
                s.put('1x1', x, y, 0, 0, rf.choice([LEAF, FLOWER, "yellow", LEAF, LEAF]), "yard_garden")


def build_new_a():
    s = B()
    build_church(s)
    s.n_building = len(s.steps)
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
    for (a, b, c, d) in BOXES:
        cells |= {(x, y) for x in range(a, c + 1) for y in range(b, d + 1)}
    return len(cells) / (FW * FD)


# 철거 부위 (SP 단위, CLAUDE.md 3장). 태그 → 부위. 떨어진 블록은 "잔해" 한 부위.
PARTS = [
    ("towerR_roof", "오른쪽 탑 지붕"), ("towerL_roof", "왼쪽 탑 지붕"), ("towerR", "오른쪽 탑"), ("towerL", "왼쪽 탑"),
    ("main_roof", "몸체 지붕"), ("main_front", "정면 박공"), ("main_wall", "몸체 벽"),
    ("aisle_l", "왼쪽 측랑"), ("aisle_r", "오른쪽 측랑"), ("chancel", "성단"),
    ("annexL", "왼쪽 예배당"), ("annexR", "오른쪽 예배당"), ("debris", "떨어진 블록"), ("yard", "마당"),
]


def part_of(t):
    for key in ("towerR_roof", "towerL_roof", "towerR", "towerL", "aisle_l", "aisle_r", "chancel", "annexL", "annexR"):
        if t.startswith(key):
            return key
    if t.startswith(("main_roof",)):
        return "main_roof"
    if t.startswith("main"):
        return "main_wall"
    return "yard"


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
        if t.startswith("towerR") and L > 0:            # 1) 오른쪽 탑: 지붕 무너지고 위가 부러짐 (바깥쪽이 더 깊게)
            if L > 56 - (x - TR) * 0.6 + noise(x // 2, y // 2) * 5:
                rm(b.id); continue
        if t.startswith("towerL_roof") and noise(x // 3, y // 3) < 0.4:   # 왼쪽 탑 지붕 구멍
            rm(b.id); continue
        if t.startswith(("main_roof", "main_gable")):       # 2) 몸체 지붕 가운데 붕괴
            e1 = ((x - 55) / 30) ** 2 + ((y - 70) / (18 + 4 * noise(x // 3))) ** 2
            e2 = ((x - 66) / 7) ** 2 + ((y - 106) / 6) ** 2
            if e1 < 1 or e2 < 1:
                rm(b.id); continue
        if t.startswith("main") and y == MY0 and L > 24 + abs(x - 40) * 0.5 + noise(x, L) * 3:   # 정면 박공 왼쪽 위 무너짐
            rm(b.id); continue
        if t.startswith("aisle_r") and 70 <= y <= 120:       # 3) 동쪽 측랑 무너짐
            if L > 3 + abs(y - 95) * 0.35 + noise(x, y // 3) * 2:
                rm(b.id); continue
        if t.startswith("chancel"):                          # 4) 성단 북동 모서리
            if L > 4 + (abs(x - CX1) + abs(y - CY1)) * 0.5 + noise(x // 2, y // 2) * 3:
                rm(b.id); continue
        if t.startswith("annexR"):                           # 5) 오른쪽 예배당 지붕 없어지고 벽 반쯤
            if L > 6 + noise(x // 2, y // 2) * 8:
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
        if t.startswith("towerR"):                    # 오른쪽 탑은 동쪽 바깥으로 쏟아짐
            sx, sy, spread, maxL = cx + 6, cy - 6, 3 + L * 0.08, 8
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
    out.part = {}
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        out.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
        out.part[n] = "debris" if blk.id in gone else part_of(tag[blk.id])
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
    groups = {k: [] for k, _ in PARTS}
    for bid, k in old.part.items():
        if k == "main_wall" and old.blocks[bid].pos[1] == MY0:
            k = "main_front"
        groups[k].append(bid)
    parts = [{"id": k, "name": nm, "sp": 1, "blocks": sorted(groups[k])} for k, nm in PARTS if groups[k]]
    save_json(out / "parts.json", {"plot": PLOT, "parts": parts})
    print("부위:", ", ".join(f"{p['name']} {len(p['blocks'])}" for p in parts))
    if not preview:
        pj = out / "plot.json"
        meta = json.loads(pj.read_text(encoding="utf-8"))
        meta.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
        save_json(pj, meta)


if __name__ == "__main__":
    main()
