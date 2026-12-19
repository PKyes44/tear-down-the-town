"""부지 12 "돌 교회·종탑" 생성기 (피날레 랜드마크, 3겹 언덕).

  python -I blender/plots/plot_12.py            -> export/plots/plot_12/{old,new_A,parts}.json + plot.json supply 갱신
  python -I blender/plots/plot_12.py --preview  -> 데이터만 /tmp/plot12_preview/ 에 (스펙 시안용, 검증 생략)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
plot_1.py 와 같은 방식: 재건 A 를 먼저 짓고, 폐허(old) = 같은 블록 집합을 무너뜨린 것 (블록은 사라지지 않고
마당·본당 안에 떨어져 있다). 그래서 철거한 블록 그대로 재건할 수 있다 (CLAUDE.md 1장, 2026-12-17).

부지 로컬 격자: x 0..109 (서→동), y 0..149 (정면=남쪽 y=0 → 북쪽). 정면 방향 180 (plot.json facing).
배치 (y 순서): 앞마당 0~21 | 종탑 22~43 | 본당 44~127 | 성단 128~147.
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

# 종탑
TX0, TY0, TS = 44, 22, 22
TX1, TY1 = TX0 + TS - 1, TY0 + TS - 1
T_TOP = 60                       # 종탑 몸통 마지막 단 (흰 처마 띠)
BELL0 = 49                       # 종루 시작 단 (흰 벽)
# 본당
NX0, NY0, NW_, ND = 28, 44, 54, 84
NX1, NY1 = NX0 + NW_ - 1, NY0 + ND - 1
N_TOP = 26                       # 본당 벽 마지막 단 (흰 처마 띠)
N_WIN_Y = [NY0 + 8 + 16 * i for i in range(5)]
# 성단
AX0, AX1, AY0, AY1 = 38, 71, NY1 + 1, NY1 + 20
A_TOP = 18

STONE, TRIM, ROOF, WOOD, LEAF, GOLD = "gray", "white", "red", "brown", "green", "yellow"

WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]


class B:
    """plot_1.B 와 같은 쌓기 도우미 + 받침 검사 (아래 받침 없는 블록은 놓지 않는다)."""

    def __init__(s):
        s.g = Grid(); s.steps = []; s.tag = {}

    def put(s, t, x, y, L, rot, c, tag="", check=True):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        if check and not s.ok(b):
            return False
        s.g.place(b); s.steps.append(b); s.tag[b.id] = tag
        return True

    def free(s, b):
        return all((x, y, b.layer) not in s.g.occ for x, y in b.cells())

    def supported(s, b):
        if b.layer == 0:
            return True
        for x, y in b.bottom_contact():
            o = s.g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in s.g.blocks[o].top_contact():
                return True
        return False

    def ok(s, b):
        return s.free(b) and s.supported(b)

    def fill(s, cells, L, c, opts, mix=True, tag=""):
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
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells for cc in b.cells()) and s.ok(b):
                    s.put(t, x, y, L, rot, c, tag, check=False)
                    break


def ring(x0, y0, x1, y1, t=2):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
            if x < x0 + t or x > x1 - t or y < y0 + t or y > y1 - t}


def corners(x0, y0, x1, y1):
    return [(x0, y0), (x1 - 1, y0), (x0, y1 - 1), (x1 - 1, y1 - 1)]


def gable_roof(s, x0, x1, y0, y1, L0, gables, tag, gcolor=STONE):
    """plot_1 마구간 지붕과 같은 맞배지붕: 용마루는 y 방향, 한 단에 1칸씩 좁아진다.
    gables: 박공벽을 둘 끝 ('f' = y0 쪽, 'b' = y1 쪽)."""
    L = L0; k = 0
    while True:
        xl, xr = x0 + k, x1 - 1 - k
        if xr - xl < 2:
            break
        rq = random.Random(L * 31 + x0)
        for y in range(y0, y1 + 1, 2):
            for xx, rt in ((xl, 270), (xr, 90)):
                if rq.random() < 0.35:
                    s.put('slope12', xx, y, L, rt, ROOF, tag + "_roof"); s.put('slope12', xx, y + 1, L, rt, ROOF, tag + "_roof")
                else:
                    s.put('slope', xx, y, L, rt, ROOF, tag + "_roof")
        gab = set()
        if 'f' in gables:
            gab |= {(x, y) for x in range(xl + 2, xr) for y in (y0, y0 + 1)}
        if 'b' in gables:
            gab |= {(x, y) for x in range(xl + 2, xr) for y in (y1 - 1, y1)}
        s.fill(gab, L, gcolor, WOPT, tag=tag + "_gable")
        L += 1; k += 1
    s.fill({(x, y) for x in range(xl, xr + 2) for y in range(y0, y1 + 1)}, L, TRIM,
           [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 0)], mix=False, tag=tag + "_roof")
    return L


def build_tower(s):
    x0, y0, x1, y1 = TX0, TY0, TX1, TY1
    rg = ring(x0, y0, x1, y1)
    cx = x0 + TS // 2  # 54 (중심 칸 = 54,55)
    door_x = (cx - 4, cx + 3)                  # 문 8칸 (51..58)
    for L in range(0, T_TOP + 1):
        cells = set(rg)
        col = TRIM if L >= BELL0 else STONE
        # 문: 1~9단 8칸, 7·8단에 한 칸씩 좁히고 10단에 큰 아치
        if 1 <= L <= 9:
            st_ = {7: 1, 8: 2, 9: 2}.get(L, 0)
            op = {(x, y) for x in range(door_x[0] + st_, door_x[1] - st_ + 1) for y in (y0, y0 + 1)}
            cells -= op
            if L <= 8:  # 문짝 (갈색, 안쪽 줄 y0+1)
                s.fill({(x, y0 + 1) for x in range(door_x[0] + st_, door_x[1] - st_ + 1)}, L, WOOD,
                       [('1x4', 90), ('1x2', 90), ('1x1', 0)], mix=False, tag="tower_door")
        if L == 10:
            for y in (y0, y0 + 1):
                s.put('arch6', door_x[0] + 1, y, L, 90, TRIM, "tower_door")
        # 좁은 창: 앞·옆면 20~25, 32~37단 (2칸), 위에 아치 1x4
        for (w0, w1) in ((20, 25), (32, 37)):
            slots = [((cx - 1, y0), 'f'), ((x0, cx - 1), 'l'), ((x1 - 1, cx - 1), 'r')]
            for (sx, sy), side in slots:
                if side == 'f':
                    win = {(x, y) for x in (sx, sx + 1) for y in (y0, y0 + 1)}
                else:
                    win = {(x, y) for x in (sx, sx + 1) for y in (sy, sy + 1)}
                if w0 <= L <= w1:
                    cells -= win
                if L == w1 + 1:
                    if side == 'f':
                        for y in (y0, y0 + 1): s.put('arch', sx - 1, y, L, 90, TRIM, "tower_win")
                    else:
                        for x in (sx, sx + 1): s.put('arch', x, sy - 1, L, 0, TRIM, "tower_win")
        # 시계 (앞면 42~47단): 흰 판 + 노랑 가운데
        if 42 <= L <= 47:
            face = {(x, y) for x in range(cx - 4, cx + 4) for y in (y0, y0 + 1)}
            mid = {(x, y) for x in range(cx - 2, cx + 2) for y in (y0, y0 + 1)} if 43 <= L <= 46 else set()
            s.fill(mid & cells, L, GOLD, [('2x2', 0), ('1x2', 90)], mix=False, tag="tower_clock")
            s.fill((face - mid) & cells, L, TRIM, [('2x2', 0), ('1x2', 90), ('1x1', 0)], mix=False, tag="tower_clock")
        # 종루: 51~57단 각 면에 4칸 개구부 2개, 58단 큰 아치
        if 51 <= L <= 58:
            for off in (5, 13):
                fr = {(x0 + off + i, y) for i in range(4) for y in (y0, y0 + 1, y1 - 1, y1)}
                sd = {(x, y0 + off + i) for i in range(4) for x in (x0, x0 + 1, x1 - 1, x1)}
                if L <= 57:
                    cells -= fr | sd
                else:
                    for y in (y0, y0 + 1, y1 - 1, y1): s.put('arch6', x0 + off - 1, y, L, 90, TRIM, "tower_belfry")
                    for x in (x0, x0 + 1, x1 - 1, x1): s.put('arch6', x, y0 + off - 1, L, 0, TRIM, "tower_belfry")
        # 모서리 돌 (흰, 짝수 단)
        if L % 2 == 0 and L < BELL0:
            for (qx, qy) in corners(x0, y0, x1 + 1, y1 + 1):
                if all(((qx + i, qy + j) in cells) for i in (0, 1) for j in (0, 1)):
                    s.put('2x2', qx, qy, L, 0, TRIM, "tower_wall")
        if L == T_TOP or L == BELL0:
            s.fill(cells, L, TRIM, WOPT, tag="tower_wall")
        else:
            s.fill(cells, L, col, WOPT, tag="tower_wall")
        # 종 기둥 (안쪽 가운데, 갈색 2x2) → 50단까지
        if L <= 50:
            s.put('2x2', cx - 1, y0 + TS // 2 - 1, L, 0, WOOD, "tower_bell")
    # 종 (노랑): 기둥 꼭대기에 십자 모양
    by = y0 + TS // 2 - 1
    s.put('2x6', cx - 1, by - 2, 51, 0, GOLD, "tower_bell")
    s.put('2x6', cx - 3, by, 52, 90, GOLD, "tower_bell")
    s.put('2x4', cx - 1, by - 1, 53, 0, GOLD, "tower_bell")
    s.put('2x2', cx - 1, by, 54, 0, GOLD, "tower_bell")
    s.put('2x2', cx - 1, by, 55, 0, WOOD, "tower_bell")
    # 첨탑: 사면 경사, 한 단에 1칸씩
    L = T_TOP + 1; k = 0
    while True:
        a0, b0, a1, b1 = x0 + k, y0 + k, x1 - k, y1 - k
        wdt = a1 - a0 + 1
        if wdt < 4:
            break
        for (qx, qy) in corners(a0, b0, a1 + 1, b1 + 1):
            s.put('2x2', qx, qy, L, 0, ROOF, "spire")
        for y in range(b0 + 2, b1 - 1, 2):
            s.put('slope', a0, y, L, 270, ROOF, "spire"); s.put('slope', a1 - 1, y, L, 90, ROOF, "spire")
        for x in range(a0 + 2, a1 - 1, 2):
            s.put('slope', x, b0, L, 0, ROOF, "spire"); s.put('slope', x, b1 - 1, L, 180, ROOF, "spire")
        L += 1; k += 1
    s.put('2x2', cx - 1, y0 + TS // 2 - 1, L, 0, ROOF, "spire")
    for i in range(3):
        s.put('column', cx - 1, y0 + TS // 2 - 1, L + 1 + i, 0, TRIM, "spire")
    s.put('1x1', cx - 1, y0 + TS // 2 - 1, L + 4, 0, GOLD, "spire")


def build_walls(s, x0, y0, x1, y1, top, wins, tag, open_front=False, win_layers=(6, 15)):
    """돌벽 링 + 흰 모서리·창틀·처마 띠. wins = [(side, start)] side: l/r(옆벽, y 방향 4칸), b(뒷벽, x 방향 4칸)."""
    rg = ring(x0, y0, x1, y1)
    if open_front:
        rg = {(x, y) for (x, y) in rg if not (y < y0 + 2 and x0 + 2 <= x <= x1 - 2)}
    w0, w1 = win_layers
    for L in range(0, top + 1):
        cells = set(rg)
        jamb = set()
        for side, a in wins:
            if side in 'lr':
                xs = (x0, x0 + 1) if side == 'l' else (x1 - 1, x1)
                op = {(x, y) for x in xs for y in range(a, a + 4)}
                jb = {(x, y) for x in xs for y in (a - 1, a + 4)}
                if L == w0 - 1:
                    for x in xs[:1]:
                        s.put('2x6', x, a - 1, L, 0, TRIM, tag + "_win")
                if w0 <= L <= w1:
                    cells -= op; jamb |= jb
                if L == w1 + 1:
                    for x in xs: s.put('arch6', x, a - 1, L, 0, TRIM, tag + "_win")
            else:
                ys = (y1 - 1, y1)
                op = {(x, y) for x in range(a, a + 4) for y in ys}
                jb = {(x, y) for x in (a - 1, a + 4) for y in ys}
                if L == w0 - 1:
                    s.put('2x6', a - 1, ys[0], L, 90, TRIM, tag + "_win")
                if w0 <= L <= w1:
                    cells -= op; jamb |= jb
                if L == w1 + 1:
                    for y in ys: s.put('arch6', a - 1, y, L, 90, TRIM, tag + "_win")
        s.fill(jamb & cells, L, TRIM, [('1x2', 90), ('1x2', 0), ('1x1', 0)], mix=False, tag=tag + "_win")
        if L % 2 == 0:
            for (qx, qy) in corners(x0, y0, x1 + 1, y1 + 1):
                if all(((qx + i, qy + j) in cells) for i in (0, 1) for j in (0, 1)):
                    s.put('2x2', qx, qy, L, 0, TRIM, tag + "_wall")
        s.fill(cells, L, TRIM if L == top else STONE, WOPT, tag=tag + "_wall")


def checker_floor(s, x0, y0, x1, y1, tag, aisle=None):
    """바닥 0단: 흰·회색 2x2 체크무늬 (aisle = 빨강 깔개 x 범위)."""
    for x in range(x0, x1, 2):
        for y in range(y0, y1, 2):
            if aisle and aisle[0] <= x <= aisle[1]:
                c = ROOF
            else:
                c = TRIM if ((x - x0) // 2 + (y - y0) // 2) % 2 else STONE
            s.put('2x2', x, y, 0, 0, c, tag)


def build_inside(s):
    checker_floor(s, NX0 + 2, NY0 + 2, NX1 - 1, NY1 - 1, "floor", aisle=(53, 55))
    checker_floor(s, AX0 + 2, AY0, AX1 - 1, AY1 - 1, "floor")
    checker_floor(s, TX0 + 2, TY0 + 2, TX1 - 1, TY1 - 1, "floor")
    # 긴 의자: 2열 x 8줄. 1단 앉는 판 2칸, 2단 등받이 1칸(앞쪽 -y)
    for i in range(8):
        r = NY0 + 12 + 7 * i
        for xa in (NX0 + 6, NX0 + 30):
            s.fill({(x, y) for x in range(xa, xa + 18) for y in (r, r + 1)}, 1, WOOD,
                   [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0)], mix=False, tag="pews")
            s.fill({(x, r) for x in range(xa, xa + 18)}, 2, WOOD, [('1x6', 90), ('1x4', 90), ('1x2', 90)], mix=False, tag="pews")
    # 제단 (흰 3단) + 노랑 촛대
    alt = {(x, y) for x in range(48, 62) for y in range(NY1 - 9, NY1 - 5)}
    for L in range(1, 4):
        s.fill(alt, L, TRIM, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)], mix=False, tag="altar")
    for x in (49, 60):
        s.put('column', x, NY1 - 8, 4, 0, GOLD, "altar"); s.put('1x1', x, NY1 - 8, 5, 0, GOLD, "altar")


def build_yard(s):
    # 돌 포장길 (정문 → 종탑 문)
    s.fill({(x, y) for x in range(49, 61) for y in range(0, TY0)}, 0, STONE,
           [('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x3', 90), ('1x2', 0), ('1x1', 0)], tag="yard_path")
    # 낮은 돌담 (1칸 두께, 2단 + 흰 갓돌) — 앞과 양옆, 정문 자리 비움
    wall = {(x, 1) for x in range(2, 108) if not 47 <= x <= 62}
    wall |= {(x, y) for x in (2, 107) for y in range(1, FD - 1)}
    for L in range(2):
        s.fill(wall, L, STONE, [('1x6', 90), ('1x6', 0), ('1x4', 90), ('1x4', 0), ('1x3', 90), ('1x3', 0), ('1x2', 90), ('1x2', 0), ('1x1', 0)], tag="yard_wall")
    s.fill(wall, 2, TRIM, [('1x6', 90), ('1x6', 0), ('1x4', 90), ('1x4', 0), ('1x2', 90), ('1x2', 0), ('1x1', 0)], tag="yard_wall")
    for x in (47, 62):  # 정문 기둥
        for L in range(5):
            s.put('column', x, 1, L, 0, TRIM, "yard_wall")
        s.put('1x1', x, 1, 5, 0, GOLD, "yard_wall")
    # 산울타리 (초록 2칸 x 3단) + 꽃밭 (길 양옆)
    for hx in (44, 64):
        hedge = {(x, y) for x in (hx, hx + 1) for y in range(4, 20)}
        for L in range(3):
            s.fill(hedge, L, LEAF, [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 90), ('1x1', 0)], tag="yard_garden")
    rf = random.Random(4)
    flowers = [(x, y) for x in (46, 47, 48, 61, 62, 63) for y in range(4, 20)]
    for x0 in (NX0 - 4, NX1 + 2):  # 본당 옆 화단
        flowers += [(x, y) for x in (x0, x0 + 1) for y in range(NY0 + 2, NY1 - 1)]
    for (x, y) in flowers:
        c = rf.choices([LEAF, GOLD, TRIM, ROOF], [5, 3, 1, 1])[0]
        if rf.random() < 0.8:
            s.put('1x1', x, y, 0, 0, c, "yard_garden")
    # 본당 옆 둥근 덤불 (초록 2x2 두 단 + 노랑 꽃) — 창 사이마다
    for x0 in (NX0 - 7, NX1 + 5):
        for wy in N_WIN_Y:
            y = wy + 9
            if y + 2 > NY1:
                continue
            s.fill({(x, yy) for x in (x0, x0 + 1, x0 + 2) for yy in (y, y + 1, y + 2)}, 0, LEAF,
                   [('2x3', 0), ('1x3', 0), ('2x2', 0), ('1x1', 0)], mix=False, tag="yard_garden")
            s.put('2x2', x0, y, 1, 0, LEAF, "yard_garden"); s.put('1x1', x0 + 1, y + 1, 2, 0, GOLD, "yard_garden")


def grass_cells():
    """풀 1x1 로 총 블록 수를 맞출 자리 (마당 빈 땅)."""
    out = []
    for x in range(4, FW - 3):
        for y in range(3, FD - 1):
            inb = (NX0 - 8 <= x <= NX1 + 8 and NY0 - 1 <= y <= NY1 + 1) or (TX0 - 1 <= x <= TX1 + 1 and y >= TY0 - 1) \
                  or (AX0 - 2 <= x <= AX1 + 2 and y >= AY0) or (42 <= x <= 67 and y <= 21)
            if not inb:
                out.append((x, y))
    return out


def build_new_a():
    s = B()
    build_tower(s)
    build_walls(s, NX0, NY0, NX1, NY1, N_TOP, [('l', a) for a in N_WIN_Y] + [('r', a) for a in N_WIN_Y], "nave")
    gable_roof(s, NX0, NX1, NY0, NY1, N_TOP + 1, "fb", "nave")
    build_walls(s, AX0, AY0, AX1, AY1, A_TOP,
                [('l', AY0 + 4), ('l', AY0 + 12), ('r', AY0 + 4), ('r', AY0 + 12), ('b', (AX0 + AX1) // 2 - 1)],
                "apse", open_front=True, win_layers=(5, 10))
    gable_roof(s, AX0, AX1, AY0, AY1, A_TOP + 1, "b", "apse")
    build_inside(s)
    build_yard(s)
    r = random.Random(12)
    free = [c for c in grass_cells() if (c[0], c[1], 0) not in s.g.occ]
    r.shuffle(free)
    while len(s.steps) < TARGET and free:
        x, y = free.pop()
        s.put('1x1', x, y, 0, 0, LEAF, "yard_grass")
    if len(s.steps) > TARGET:
        raise SystemExit(f"블록 {len(s.steps)} > 목표 {TARGET}: 마당 장식을 줄여야 함")
    assert not st.unstable_blocks(s.g), "재건 A 가 불안정"
    return s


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
    noise = lambda *v: aging._h(*v)
    gone = set()

    def rm(bid):
        if bid in g.blocks:
            g.remove(bid); gone.add(bid)

    for b in list(g.blocks.values()):
        x, y, L = b.pos
        t = tag[b.id]
        # 1) 종탑 위 1/3 부러짐: 서쪽이 높고 동쪽이 낮은 들쭉날쭉한 단면
        if t.startswith(("tower", "spire")) and L > 0:
            cut = 52 - (x - TX0) * 0.5 + noise(x // 2, y // 2) * 5
            if L > cut:
                rm(b.id); continue
        # 2) 본당 지붕 가운데가 내려앉음 + 뒤쪽 동편 구멍
        if t.startswith("nave_roof") or t.startswith("nave_gable"):
            e1 = ((x - 55) / 34) ** 2 + ((y - 84) / (15 + 4 * noise(x // 3))) ** 2
            e2 = ((x - 70) / 9) ** 2 + ((y - 113) / 7) ** 2
            if e1 < 1 or e2 < 1 or (t.endswith("gable") and y > 100 and L > 40 + 6 * noise(x // 2)):
                rm(b.id); continue
        # 3) 동쪽 옆벽 무너진 홈
        if t.startswith("nave") and x >= NX1 - 1 and 72 <= y <= 98:
            if L > 7 + abs(y - 85) * 0.9 + noise(y, L) * 2:
                rm(b.id); continue
        # 4) 성단 북동 모서리
        if t.startswith("apse"):
            d = abs(x - AX1) + abs(y - AY1)
            if L > 6 + d * 0.55 + noise(x // 2, y // 2) * 3:
                rm(b.id); continue
        # 5) 마당: 산울타리·꽃·의자·포장길 일부가 흩어짐, 돌담 갓돌 빠짐
        if t in ("yard_garden", "pews") and rnd.random() < 0.55:
            rm(b.id); continue
        if t == "yard_path" and rnd.random() < 0.25:
            rm(b.id); continue
        if t == "yard_wall" and L >= 1 and rnd.random() < 0.35:
            rm(b.id); continue
    # 6) 흩어진 빠진 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        if b.layer > 2 and not tag[b.id].startswith("yard") and rnd.random() < 0.02 * (0.5 + b.layer / top):
            rm(b.id)
    # 매달린 블록 정리 (아래 받침 기준)
    while True:
        bad = set(st.unstable_blocks(g))
        if not bad:
            break
        for i in bad:
            rm(i)
    # 7) 떨어뜨리기: 원래 자리 근처로 (높은 데서 떨어진 블록은 더 멀리). 종탑은 동쪽으로 쓰러진다.
    h = heightmap(g)
    order = sorted(gone, key=lambda i: orig[i].layer)
    failed = []
    for i in order:
        b = orig[i]
        cx = sum(c[0] for c in b.cells()) / len(b.cells())
        cy = sum(c[1] for c in b.cells()) / len(b.cells())
        L = b.layer
        t = tag[i]
        if t == "yard_grass":   # 풀은 아무 데나 다시 자란 잡초
            sx, sy, spread, maxL = rnd.uniform(4, FW - 5), rnd.uniform(3, FD - 2), 0, 1
        elif t.startswith(("tower", "spire")):
            sx, sy, spread, maxL = cx + 6 + L * 0.35, cy - 4, 3 + L * 0.12, 9
        elif t.startswith("yard"):
            sx, sy, spread, maxL = cx, cy, 4, 2
        else:
            sx, sy, spread, maxL = cx, cy, 2.5 + L * 0.15, 7
        done = False
        for tries in range(400):
            k = 1 + tries / 80
            x = int(round(rnd.gauss(sx, spread * k)))
            y = int(round(rnd.gauss(sy, spread * k)))
            if drop_block(g, h, b, x, y, rnd.choice((0, 90, 180, 270)), maxL + int(tries / 100)):
                done = True
                break
        if not done:
            failed.append(b)
    if failed:
        fb = aging.place_fallen(g, failed, (NX0 - 8, TY0, NX1 + 8, AY1), (FW, FD), rnd, max_layer=6)
        if fb:
            raise SystemExit(f"떨어진 블록 {len(fb)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g), "폐허가 불안정"
    key = lambda bl: f"{bl.type}:{bl.color}"
    assert Counter(map(key, g.blocks.values())) == Counter(map(key, a.steps)), "폐허와 재건 A 구성이 다르다"
    p = aging.AgingParams(seed=12, dirty=0.40, cracked=0.13)
    aging.assign_conditions(g, p)
    out = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        out.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(out)
    for blk in out.blocks.values():
        blk.supported_by = sb[blk.id]
    return out, len(gone)


def _edge(b):
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - 0), abs(x - FW), abs(y - 0), abs(y - FD))


def main():
    preview = "--preview" in sys.argv
    a = build_new_a()
    steps_sorted = sorted(a.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    steps = [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(steps_sorted)]
    ok, bad = st.build_order_stable(steps)
    assert ok, f"재건 순서 {bad} 단계에서 지지 실패"
    old, n_fallen = build_old(a)
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    assert supply == demand
    out = Path("/tmp/plot12_preview") if preview else ROOT / "export" / "plots" / "plot_12"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    by_tag = Counter(a.tag[b.id].split("_")[0] if not a.tag[b.id].startswith("yard") else "yard" for b in a.steps)
    by_col = Counter(b.color for b in steps)
    print(f"new_A {len(steps)}  old {len(old.blocks)}  떨어진/옮겨진 블록 {n_fallen}")
    print("부분별:", dict(by_tag))
    print("색:", {c: f"{n} ({n / len(steps):.0%})" for c, n in by_col.most_common()})
    print("최고 단:", max(b.layer for b in steps), "→", round((max(b.layer for b in steps) + 1) * 0.228, 1), "m")
    if not preview:
        pj = ROOT / "export" / "plots" / "plot_12" / "plot.json"
        meta = json.loads(pj.read_text(encoding="utf-8"))
        meta.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
        save_json(pj, meta)


if __name__ == "__main__":
    main()
