"""부지 7 "여관" 생성기 (CLAUDE.md 5장 산출물 중 데이터: old / new_A / plot / parts).

  python -I blender/plots/plot_7.py          -> export/plots/plot_7/{old,new_A,plot,parts}.json

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
plot.json 은 마을 배치 필드(export_plots.py 가 쓴 것)를 그대로 두고 supply·variants 만 채운다.

건물 (2026-12-18 스펙, 부지 로컬 좌표: x = 정면 가로, y = 깊이, 정면은 -y 쪽):
  본채 60x42칸 돌 1층 12단(L0~11) + 1칸 내민 띠(L12) + 목골조 2층 10단(L13~22) + 가로 용마루 박공지붕(L23~).
  양쪽 박공 바깥에 돌 굴뚝 2개. 앞마당: 자갈길, 바깥 탁자·벤치, 세움 간판(잔 그림), 등불 기둥, 화단, 낮은 울타리.
폐허(old) = 재건 A 와 똑같은 블록 집합을 aging.py 로 무너뜨린 것. 빠진 블록은 모두 마당에 떨어져 있다 (자급).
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

PLOT = 7
TARGET = 5840
FW, FD = 88, 76                  # 부지 격자 (칸) = 16.7 x 14.4 m
W, D = 60, 42                    # 1층 돌벽 바깥 치수
X0, Y0 = (FW - W) // 2, 14       # 앞(-y)에 마당 14칸
X1, Y1 = X0 + W - 1, Y0 + D - 1
GF = 12                          # 1층 돌벽 단수 (L0~11)
BAND = GF                        # 내민 띠 단 (L12)
UF0, UF1 = GF + 1, GF + 10       # 2층 목골조 (L13~22)
RL = UF1 + 1                     # 지붕 시작 단 (L23)
UX0, UY0, UX1, UY1 = X0 - 1, Y0 - 1, X1 + 1, Y1 + 1   # 2층 바깥 상자 (1칸 내밈)
CHIM = 4                         # 굴뚝 단면 (칸)
AGING_SEED = 7

STONE, PLASTER, TIMBER, ROOF = "gray", "white", "brown", "red"
WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
TOPT = [('2x2', 0), ('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90),
        ('1x2', 0), ('1x2', 90), ('1x1', 0)]
ONE = [('1x1', 0)]


class B:
    def __init__(s):
        s.g = Grid(); s.steps = []

    def put(s, t, x, y, L, rot, c):
        b = Block(len(s.steps), t, c, (x, y, L), rot); s.g.place(b); s.steps.append(b)

    def occ(s, x, y, L):
        return (x, y, L) in s.g.occ

    def fits(s, t, x, y, L, rot, cells=None):
        b = Block(-1, t, '', (x, y, L), rot)
        return all((cells is None or c in cells) and not s.occ(c[0], c[1], L) for c in b.cells())

    def fill(s, cells, L, c, opts, mix=False):
        cells = set(cells)
        rr = random.Random(L * 7919 + len(s.steps))
        for (x, y) in sorted(cells):
            if s.occ(x, y, L):
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big); o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells and not s.occ(cc[0], cc[1], L) for cc in b.cells()):
                    s.put(t, x, y, L, rot, c); break


def side_cells(box, side):
    """상자의 한 면을 (u, t) -> 칸 으로 펴는 함수와 길이. t=-1 바깥 1칸, 0 바깥 줄, 1 안쪽 줄."""
    ax0, ay0, ax1, ay1 = box
    if side == 'f':
        return (lambda u, t: (ax0 + u, ay0 + t)), ax1 - ax0 + 1
    if side == 'b':
        return (lambda u, t: (ax1 - u, ay1 - t)), ax1 - ax0 + 1
    if side == 'l':
        return (lambda u, t: (ax0 + t, ay1 - u)), ay1 - ay0 + 1
    return (lambda u, t: (ax1 - t, ay0 + u)), ay1 - ay0 + 1


def ring(box):
    ax0, ay0, ax1, ay1 = box
    return {(x, y) for x in range(ax0, ax1 + 1) for y in range(ay0, ay1 + 1)
            if x < ax0 + 2 or x > ax1 - 2 or y < ay0 + 2 or y > ay1 - 2}


def corners(box):
    ax0, ay0, ax1, ay1 = box
    return {(x, y) for (x, y) in ring(box) if (x < ax0 + 2 or x > ax1 - 2) and (y < ay0 + 2 or y > ay1 - 2)}


# --- 1층 창·문 (u 는 각 면의 왼쪽 끝에서 잰 칸) ---
GWIN = {'f': [6, 15, 41, 50], 'l': [D // 2 - 2], 'r': [D // 2 - 2]}
GW0, GW1 = 3, 7                  # 1층 창 단
DOOR_U, DOOR_W, DOOR_TOP = W // 2 - 4, 8, 9
# --- 2층 창 (내민 상자 기준 u) ---
UWIN = {'f': [7, 16, 42, 51], 'b': [7, 16, 42, 51]}
UW0, UW1 = UF0 + 3, UF0 + 6      # 2층 창 단 (L16~19)


def inn():
    s = B()
    gbox = (X0, Y0, X1, Y1)
    ubox = (UX0, UY0, UX1, UY1)
    yc = Y0 + D // 2 - 2             # 굴뚝 y 시작 (용마루 줄)
    ridge_top = RL + (UY1 - UY0) // 2 + 1
    chim_top = ridge_top + 4
    # 굴뚝 (양쪽 박공 바깥, 땅에서 용마루 위까지): 먼저 놓아 지붕 처마가 비켜 가게 한다
    for cx in (X0 - 2 - CHIM, X1 + 3):
        cells = {(x, y) for x in range(cx, cx + CHIM) for y in range(yc, yc + CHIM)}
        for L in range(0, chim_top + 1):
            rot = 0 if L % 2 else 90
            if L == chim_top:  # 굴뚝 머리: 안쪽을 비운 테두리
                s.fill(cells - {(cx + 1, yc + 1), (cx + 2, yc + 1), (cx + 1, yc + 2), (cx + 2, yc + 2)},
                       L, STONE, [('1x3', 0), ('1x3', 90), ('1x1', 0)])
                continue
            s.fill(cells, L, STONE, [('2x4', rot), ('2x4', 90 - rot), ('2x2', 0)])

    # ---------- 1층 돌벽 L0~11 ----------
    gr, gc = ring(gbox), corners(gbox)
    door = lambda u, t: (X0 + u, Y0 + t)
    for L in range(0, GF):
        cells = set(gr)
        trim = set()
        # 문: L1~9, 위 2단은 계단 아치
        step = {DOOR_TOP - 1: 1, DOOR_TOP: 2}.get(L, 0)
        if 1 <= L <= DOOR_TOP:
            dopen = {door(u, t) for u in range(DOOR_U + step, DOOR_U + DOOR_W - step) for t in (0, 1)}
            cells -= dopen
            if L <= DOOR_TOP - 2:
                trim |= {door(u, 0) for u in (DOOR_U - 1, DOOR_U + DOOR_W)}
            else:
                trim |= {door(u, 0) for u in range(DOOR_U - 1 + step - 1, DOOR_U + step)} | \
                        {door(u, 0) for u in range(DOOR_U + DOOR_W - step, DOOR_U + DOOR_W + step)}
        if L == DOOR_TOP + 1:
            trim |= {door(u, 0) for u in range(DOOR_U + 1, DOOR_U + DOOR_W - 1)}
        # 창: 바깥 줄을 비우고 안쪽 줄에 노란 불빛 판
        panes = set()
        for sd, us in GWIN.items():
            f, n = side_cells(gbox, sd)
            for u in us:
                if GW0 <= L <= GW1:
                    cells -= {f(u + i, 0) for i in range(4)}
                    panes |= {f(u + i, 1) for i in range(4)}
                if L == GW0 - 1:
                    trim |= {f(u + i, t) for i in range(-1, 5) for t in (0,)}
        cells -= panes
        if L == 0:
            s.fill(cells, L, STONE, [('2x3', 0), ('2x3', 90), ('2x2', 0), ('2x4', 0), ('2x4', 90),
                                     ('1x2', 0), ('1x2', 90), ('1x1', 0)], mix=True)
            continue
        s.fill(gc & cells, L, STONE, [('2x2', 0)])
        s.fill(panes, L, 'yellow', [('1x4', 0), ('1x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
        s.fill(trim & cells, L, TIMBER, TOPT)
        if L == GW1 + 1:  # 창 위 큰 아치 (바깥 줄)
            for sd, us in GWIN.items():
                f, n = side_cells(gbox, sd)
                for u in us:
                    a, b = f(u - 1, 0), f(u + 4, 0)
                    x, y = min(a[0], b[0]), min(a[1], b[1])
                    rot = 90 if sd in ('f', 'b') else 0
                    if s.fits('arch6', x, y, L, rot, cells):
                        s.put('arch6', x, y, L, rot, TIMBER)
        s.fill(cells, L, STONE, WOPT, mix=True)
    # 문짝 (안쪽 줄, 갈색) — 문 열린 칸의 안쪽 줄
    for L in range(1, DOOR_TOP + 1):
        step = {DOOR_TOP - 1: 1, DOOR_TOP: 2}.get(L, 0)
        s.fill({door(u, 1) for u in range(DOOR_U + step, DOOR_U + DOOR_W - step)}, L, TIMBER,
               [('1x4', 90), ('1x2', 90), ('1x1', 0)])
    s.fill({door(u, -1) for u in range(DOOR_U, DOOR_U + DOOR_W)} | {door(u, 0) for u in range(DOOR_U, DOOR_U + DOOR_W)},
           0, STONE, [('2x4', 90), ('2x2', 0)])  # 문턱 (L0 은 이미 차 있음 → 바깥 1칸만)

    # ---------- 내민 띠 L12 (바깥 1칸 + 벽 2줄, 갈색 들보) ----------
    band = ring((UX0, UY0, UX1, UY1)) | ring((X0, Y0, X1, Y1))
    band = {c for c in band if not (X0 + 2 <= c[0] <= X1 - 2 and Y0 + 2 <= c[1] <= Y1 - 2)}
    over = {c for c in band if c[0] in (UX0, UX1) or c[1] in (UY0, UY1)}
    for (x, y) in sorted(over):  # 내민 칸은 반드시 1층 돌벽 위 칸까지 걸친 블록으로
        if s.occ(x, y, BAND):
            continue
        done = False
        for t, rot in (('2x4', 90), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x2', 90)):
            for dx in range(0, -4, -1):
                for dy in range(0, -4, -1):
                    b = Block(-1, t, '', (x + dx, y + dy, BAND), rot)
                    cs = b.cells()
                    if (x, y) in cs and s.fits(t, x + dx, y + dy, BAND, rot, band) and \
                            any(X0 <= cx <= X1 and Y0 <= cy <= Y1 for cx, cy in cs):
                        s.put(t, x + dx, y + dy, BAND, rot, TIMBER); done = True; break
                if done: break
            if done: break
        if not done:
            raise SystemExit(f"내민 띠 칸 {(x, y)} 을 채울 수 없음")
    s.fill(band, BAND, TIMBER, [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)])

    # ---------- 2층 목골조 L13~22 ----------
    ur, uc = ring(ubox), corners(ubox)
    plan = {}  # 칸 -> 'post' | 'brace' | 'shut' | 'pane' | 'open' | 'box' | 'lintel' (층별)
    for sd in ('f', 'b', 'l', 'r'):
        f, n = side_cells(ubox, sd)
        wins = UWIN.get(sd, [])
        posts = {2, n - 3}
        for u in wins:
            posts |= {u - 2, u + 5}
        if sd in ('f', 'b'):
            posts |= {n // 2 - 1}
        else:
            posts |= {n // 2 - 1, n // 4, 3 * n // 4 - 1}
        for L in range(UF0, UF1 + 1):
            for u in posts:
                for t in (0, 1):
                    plan[(f(u, t), L)] = 'post'
        # 사선 가새: 창 없는 칸막이(기둥 사이)에 하나씩, 가운데를 향해 기울게
        ps = sorted(posts)
        for a, b in zip(ps, ps[1:]):
            if b - a < 4 or any(a < u < b for u in wins):
                continue
            mid = (a + b) / 2
            lean = 1 if mid < n / 2 else -1
            span = b - a - 1
            for k in range(UF1 - UF0 - 1):
                L = UF0 + 1 + k
                off = int(round(k * span / (UF1 - UF0 - 1)))
                u = a + 1 + off if lean > 0 else b - 1 - off
                for t in (0, 1):
                    plan[(f(u, t), L)] = 'brace'
        for u in wins:
            for L in range(UW0, UW1 + 1):
                for i in range(4):
                    plan[(f(u + i, 0), L)] = 'open'
                    plan[(f(u + i, 1), L)] = 'pane'
                plan[(f(u - 1, -1), L)] = plan[(f(u + 4, -1), L)] = 'shut'
            for i in range(4):
                plan[(f(u + i, -1), UW0 - 1)] = 'box'
                plan[(f(u + i, 0), UW0 - 1)] = 'box'
                plan[(f(u + i, -1), UW0)] = 'flower'
            for i in range(-1, 5):
                plan[(f(u + i, 0), UW1 + 1)] = 'lintel'
    fr = random.Random(77)
    for L in range(UF0, UF1 + 1):
        cells = set(ur)
        here = {c: k for (c, LL), k in plan.items() if LL == L}
        opened = {c for c, k in here.items() if k == 'open'}
        cells -= opened
        # 덧창 (초록 1x2, 바깥으로 1칸 나옴)
        for c, k in sorted(here.items()):
            if k == 'shut':
                x, y = c
                for t, rot in (('1x2', 0), ('1x2', 90)):
                    b = Block(-1, t, '', (x, y, L), rot)
                    if any(cc in cells and cc not in opened for cc in b.cells()) and \
                            all(not s.occ(cx, cy, L) and (cc in cells or cc == c) for cc in b.cells() for cx, cy in [cc]):
                        s.put(t, x, y, L, rot, 'green'); break
                    b2 = Block(-1, t, '', (x - (1 if rot == 90 else 0), y - (1 if rot == 0 else 0), L), rot)
                    if all(not s.occ(cx, cy, L) and ((cx, cy) in cells or (cx, cy) == c) for cx, cy in b2.cells()) \
                            and c in b2.cells():
                        s.put(t, b2.pos[0], b2.pos[1], L, rot, 'green'); break
            if k == 'box':
                pass
        boxc = {c for c, k in here.items() if k == 'box'}
        s.fill(boxc, L, TIMBER, [('2x4', 0), ('2x4', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
        for c, k in sorted(here.items()):
            if k == 'flower' and not s.occ(c[0], c[1], L):
                s.put('1x1', c[0], c[1], L, 0, fr.choice(['red', 'yellow', 'red', 'green']))
        s.fill(uc & cells, L, TIMBER, [('2x2', 0)])
        if L in (UF0, UF1):  # 문지방 들보·도리
            s.fill(cells, L, TIMBER, [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('2x2', 0),
                                      ('1x2', 0), ('1x2', 90), ('1x1', 0)])
            continue
        s.fill({c for c, k in here.items() if k == 'pane'} & cells, L, 'yellow',
               [('1x4', 0), ('1x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
        s.fill({c for c, k in here.items() if k == 'lintel'} & cells, L, TIMBER, [('1x6', 0), ('1x6', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
        s.fill({c for c, k in here.items() if k in ('post', 'brace')} & cells, L, TIMBER,
               [('1x2', 0), ('1x2', 90), ('1x1', 0)])
        s.fill(cells, L, PLASTER, WOPT, mix=True)

    # ---------- 지붕 (용마루 = x 방향, 처마 1칸 내밈) ----------
    rx0, rx1 = UX0 - 1, UX1 + 1
    k = 0
    rq = random.Random(23)
    while True:
        L = RL + k
        fy, by = UY0 - 1 + k, UY1 - k      # 앞 경사 줄(fy, fy+1), 뒤 경사 줄(by, by+1)
        if fy + 1 >= by:
            break
        for x in range(rx0, rx1 + 1, 2):
            for yy, rot in ((fy, 0), (by, 180)):
                if rq.random() < 0.3 and s.fits('slope12', x, yy, L, rot) and s.fits('slope12', x + 1, yy, L, rot):
                    s.put('slope12', x, yy, L, rot, ROOF); s.put('slope12', x + 1, yy, L, rot, ROOF)
                elif s.fits('slope', x, yy, L, rot):
                    s.put('slope', x, yy, L, rot, ROOF)
                else:
                    for xx in (x, x + 1):
                        if s.fits('slope12', xx, yy, L, rot):
                            s.put('slope12', xx, yy, L, rot, ROOF)
        # 박공 (양 끝 2줄): 흰 회벽 + 가운데 갈색 왕기둥 + 작은 창
        gy0, gy1 = fy + 2, by - 1
        ymid = (UY0 + UY1) // 2
        for gx in (UX0, UX1 - 1):
            cells = {(x, y) for x in (gx, gx + 1) for y in range(gy0, gy1 + 1)}
            if not cells:
                continue
            if k == 0:
                s.fill(cells, L, TIMBER, [('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x2', 0), ('1x1', 0)])
                continue
            post = {(x, y) for x in (gx, gx + 1) for y in (ymid, ymid + 1)}
            win = set()
            if 5 <= k <= 7:
                outer = gx if gx == UX0 else gx + 1
                win = {(outer, y) for y in range(ymid - 3, ymid - 1)} | {(outer, y) for y in range(ymid + 2, ymid + 4)}
                s.fill({(gx + 1 if gx == UX0 else gx, y) for y in list(range(ymid - 3, ymid - 1)) + list(range(ymid + 2, ymid + 4))},
                       L, 'yellow', [('1x2', 90), ('1x1', 0)])
            if k in (4, 8):
                s.fill({(x, y) for x in (gx, gx + 1) for y in range(ymid - 4, ymid + 5)} & cells, L, TIMBER,
                       [('2x4', 90), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
            s.fill(post & cells, L, TIMBER, [('2x2', 0), ('1x2', 0)])
            s.fill(cells - win, L, PLASTER, WOPT, mix=True)
        k += 1
    # 용마루 덮개: 앞뒤 경사 꼭대기 줄을 잇는다
    L = RL + k
    s.fill({(x, y) for x in range(rx0, rx1 + 1) for y in (fy, fy + 1)}, L, ROOF, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)])
    return s


def yard(s, target):
    """앞마당 소품 + 풀로 총 블록 수를 맞춘다."""
    r = random.Random(3)
    door_x0 = X0 + DOOR_U
    # 자갈길: 문 앞에서 부지 앞 끝까지 (L0)
    path = {(x, y) for x in range(door_x0 - 1, door_x0 + DOOR_W + 1) for y in range(0, Y0 - 1)}
    s.fill(path, 0, STONE, [('2x3', 0), ('2x2', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], mix=True)
    # 바깥 탁자 2개 (기둥 다리 2단 + 2x4 상판) + 벤치 2개씩
    for tx in (X0 + 4, X1 - 12):
        ty = 4
        for (lx, ly) in ((tx + 1, ty), (tx + 1, ty + 3), (tx + 6, ty), (tx + 6, ty + 3)):
            for L in (0, 1):
                s.put('column', lx, ly, L, 0, TIMBER)
        s.fill({(x, y) for x in range(tx, tx + 8) for y in range(ty, ty + 4)}, 2, TIMBER, [('2x4', 90)])
        for by in (ty - 3, ty + 6):
            s.put('column', tx + 1, by, 0, 0, TIMBER); s.put('column', tx + 6, by, 0, 0, TIMBER)
            s.fill({(x, by) for x in range(tx, tx + 8)}, 1, TIMBER, [('1x6', 90), ('1x2', 90), ('1x1', 0)])
        s.put('1x1', tx + 3, ty + 1, 3, 0, 'yellow')   # 잔
        s.put('1x1', tx + 4, ty + 2, 3, 0, 'white')
    # 세움 간판: 기둥 2개 + 판 6x3 (노랑 바탕 + 흰 잔 그림), 길 왼쪽. 판은 아래 띠 위에 얹힌다
    sx, sy = door_x0 - 9, 6
    for L in (0, 1):
        s.put('column', sx, sy, L, 0, TIMBER); s.put('column', sx + 7, sy, L, 0, TIMBER)
    for L in (2, 6):
        s.put('1x4', sx, sy, L, 90, TIMBER); s.put('1x4', sx + 4, sy, L, 90, TIMBER)
    mug = {(2, 1), (3, 1), (2, 2), (3, 2), (2, 3), (3, 3), (4, 2)}  # (u, 단-2)
    for Lr in range(1, 4):
        s.put('column', sx, sy, 2 + Lr, 0, TIMBER); s.put('column', sx + 7, sy, 2 + Lr, 0, TIMBER)
        for u in range(1, 7):
            s.put('1x1', sx + u, sy, 2 + Lr, 0, 'white' if (u, Lr) in mug else 'yellow')
    # 등불 기둥 2개 (회색 기둥 6단 + 노란 불 + 갈색 갓)
    for lx in (door_x0 - 3, door_x0 + DOOR_W + 2):
        for L in range(0, 6):
            s.put('column', lx, 2, L, 0, STONE)
        s.put('1x1', lx, 2, 6, 0, 'yellow')
        s.fill({(lx - 1 + i, 2 + j) for i in (0, 1) for j in (0, 1)} | {(lx, 2)}, 7, TIMBER, [('2x2', 0)])
        if not s.occ(lx, 2, 7):
            s.put('1x1', lx, 2, 7, 0, TIMBER)
    # 화단: 1층 벽 앞 (문 양옆), 갈색 테 L0 + 꽃 L1
    for bx0, bx1 in ((X0 + 2, door_x0 - 2), (door_x0 + DOOR_W + 2, X1 - 1)):
        bed = {(x, y) for x in range(bx0, bx1) for y in (Y0 - 3, Y0 - 2)}
        bed -= {c for c in bed if s.occ(c[0], c[1], 0)}
        s.fill(bed, 0, TIMBER, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0), ('1x1', 0)])
        for (x, y) in sorted(bed):
            if not s.occ(x, y, 1) and s.occ(x, y, 0):
                s.put('1x1', x, y, 1, 0, r.choice(['red', 'yellow', 'green', 'red', 'green']))
    # 낮은 울타리: 앞마당 양옆 (기둥 2단 + 갈색 가로대)
    for fx in (2, FW - 3):
        for y in range(1, Y0 + 6, 6):
            for L in (0, 1):
                s.put('column', fx, y, L, 0, TIMBER)
            s.fill({(fx, yy) for yy in range(y, y + 6)}, 2, TIMBER, [('1x6', 0), ('1x3', 0), ('1x2', 0), ('1x1', 0)])
    # 산울타리 (초록 2x2, 3단 엇쌓기): 뒤·양옆 부지 가장자리. 총 블록 수를 정확히 맞추는 데 쓴다
    run = [(x, FD - 3) for x in range(3, FW - 4, 2)] + [(3, y) for y in range(FD - 5, Y0 + 7, -2)] \
        + [(FW - 5, y) for y in range(FD - 5, Y0 + 7, -2)]
    for L in range(0, 5):
        for (x, y) in run:
            if len(s.steps) >= target:
                break
            ox, oy = (x, y + (L % 2)) if x in (3, FW - 5) else (x + (L % 2), y)
            if L >= 3 and r.random() < 0.6:
                continue
            for t in ('2x2', '1x2', '1x1'):
                for rot in (0, 90):
                    nb = Block(-1, t, '', (ox, oy, L), rot)
                    if s.fits(t, ox, oy, L, rot) and all(0 <= c[0] < FW and 0 <= c[1] < FD for c in nb.cells()) and \
                            (L == 0 or any(s.occ(c[0], c[1], L - 1) for c in nb.cells())):
                        s.put(t, ox, oy, L, rot, 'green'); break
                else:
                    continue
                break
    if len(s.steps) < target:
        raise SystemExit(f"블록 {len(s.steps)} < 목표 {target}: 산울타리 자리 부족")
    if len(s.steps) > target:
        raise SystemExit(f"블록 {len(s.steps)} > 목표 {target}: 건물을 줄여야 함")
    return s


def build():
    s = yard(inn(), TARGET)
    return s


def _edge(b):
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - UX0), abs(x - UX1), abs(y - UY0), abs(y - UY1))


def build_new_a():
    s = build()
    order = sorted(s.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]


def _rests(g, blk):
    if blk.layer == 0:
        return True
    for x, y in blk.bottom_contact():
        o = g.occ.get((x, y, blk.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_hanging(g):
    while True:
        hang = [i for i, blk in g.blocks.items() if not _rests(g, blk)]
        hang += st.unstable_blocks(g)
        if not hang:
            return
        for i in set(hang):
            if i in g.blocks:
                g.remove(i)


def build_old(new_steps):
    """여관 폐허: 정면 오른쪽 모서리가 1층 중간까지 무너지고, 지붕 오른쪽 1/3 꺼짐 + 구멍 3곳,
    회벽·창 곳곳 빠짐, 굴뚝 부러짐. 빠진 블록은 모두 무더기(둔덕)로 마당·실내에 떨어져 있다."""
    s = build()
    g = s.g
    orig = {b.id: b for b in s.steps}
    rnd = random.Random(AGING_SEED)
    in_house = lambda b: UX0 - 1 <= b.pos[0] <= UX1 + 1 and UY0 - 1 <= b.pos[1] <= UY1 + 1
    chim = lambda b: b.color == STONE and (b.pos[0] < UX0 - 1 or b.pos[0] > UX1 + 1) and Y0 + D // 2 - 2 <= b.pos[1] <= Y0 + D // 2 + 1
    gone = set()
    for b in s.steps:
        if not in_house(b) and not chim(b) and not (b.layer == 0 and b.color == STONE):
            gone.add(b.id)                                   # 마당 소품은 쓰러져 흩어짐
        elif b.color == 'yellow' or (b.color in ('red', 'green') and b.type == '1x1' and b.layer > 1):
            gone.add(b.id)                                   # 창 불빛 판·꽃 = 깨지고 떨어짐
        elif b.color == 'green' and rnd.random() < 0.6:
            gone.add(b.id)                                   # 덧창 대부분
    # 굴뚝 부러짐: 왼쪽 30단, 오른쪽 15단까지만 남음
    for b in s.steps:
        if chim(b) and b.layer >= (30 if b.pos[0] < X0 else 15) + rnd.randint(0, 1):
            gone.add(b.id)
    # 정면 오른쪽 모서리 붕괴 (계단형)
    for b in s.steps:
        if not in_house(b) or b.id in gone:
            continue
        cs = b.cells()
        dist = min(((c[0] - UX1) ** 2 * 0.8 + (c[1] - UY0) ** 2) ** 0.5 for c in cs)
        if b.layer >= 7 + dist * 0.55 + rnd.uniform(-1.5, 1.5):
            gone.add(b.id)
    # 지붕 오른쪽 1/3 꺼짐 + 구멍 3곳
    xr = UX0 + (UX1 - UX0) * 0.64
    holes = [(UX0 + 14, UY0 + 9, 6.0), (UX0 + 30, UY0 + 14, 4.5), (UX0 + 22, UY1 - 8, 5.0)]
    for b in s.steps:
        if b.layer < RL or b.id in gone or chim(b):
            continue
        cs = b.cells()
        cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
        if cx > xr + rnd.uniform(-3, 3) and b.layer >= RL + 1 + rnd.randint(0, 2):
            gone.add(b.id)
        elif any((cx - hx) ** 2 + (cy - hy) ** 2 < (r + rnd.uniform(-1, 1)) ** 2 for hx, hy, r in holes):
            gone.add(b.id)
    # 흩어진 빠진 자리: 2층·박공 회벽 많이, 1층 돌 조금
    for b in s.steps:
        if b.id in gone or not in_house(b) or b.layer == 0:
            continue
        p = 0.10 if b.color == PLASTER else 0.06 if b.layer >= BAND else 0.025
        if rnd.random() < p:
            gone.add(b.id)
    for i in sorted(gone, key=lambda i: -orig[i].layer):
        g.remove(i)
    drop_hanging(g)
    missing = [orig[i] for i in orig if i not in g.blocks]
    rnd.shuffle(missing)
    place_piles(g, missing, rnd)
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, new_steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    p = aging.AgingParams(seed=AGING_SEED)
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h


# 무더기 중심 (칸), 가중치, 퍼짐: 무너진 모서리 앞·옆이 가장 크고, 실내(지붕 꺼진 곳 아래), 앞마당, 왼쪽, 뒤
PILES = [((UX1 - 4, UY0 - 7), 4.0, 7.0), ((UX1 + 6, UY0 + 10), 2.5, 5.5), ((UX0 + 44, Y0 + 14), 3.0, 7.0),
         ((UX0 + 16, Y0 + 12), 1.5, 5.0), ((X0 + 12, 5), 1.5, 6.0), ((X0 - 8, Y1 - 4), 1.2, 4.5),
         ((X0 + 30, Y1 + 8), 1.2, 6.0)]


def place_piles(g, blocks, rnd):
    """떨어진 블록을 둔덕 모양 무더기로 놓는다 (아래층부터 채우고, 위층일수록 가운데로 모임). 모두 접지."""
    wsum = sum(w for _, w, _ in PILES)
    inner = lambda x, y: X0 + 2 <= x <= X1 - 2 and Y0 + 2 <= y <= Y1 - 2
    wall = lambda x, y: (UX0 - 1 <= x <= UX1 + 1 and UY0 - 1 <= y <= UY1 + 1) and not inner(x, y)
    for blk in blocks:
        r = rnd.random() * wsum
        for (pc, w, sig) in PILES:
            r -= w
            if r <= 0:
                break
        done = False
        for L in range(0, 12):
            shrink = max(0.15, 1.0 - L / 10)
            for _ in range(60):
                px = int(round(pc[0] + rnd.gauss(0, sig) * shrink))
                py = int(round(pc[1] + rnd.gauss(0, sig * 0.8) * shrink))
                nb = Block(blk.id, blk.type, blk.color, (px, py, L), rnd.choice((0, 90, 180, 270)))
                cells = nb.cells()
                if any(not (0 <= x < FW and 0 <= y < FD) or wall(x, y) or (x, y, L) in g.occ for x, y in cells):
                    continue
                if L > 0 and not any((x, y, L - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, L - 1)]].top_contact()
                                     for x, y in nb.bottom_contact()):
                    continue
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            raise SystemExit(f"떨어진 블록 {blk.id} 자리 없음")


def split_parts(blocks):
    """철거 부위 (가로 용마루 여관용: 지붕 앞/뒤, 박공 좌/우, 1층 벽 4면, 2층 벽 4면, 굴뚝, 실내, 마당)."""
    order = [("roof_f", "지붕 앞"), ("roof_b", "지붕 뒤"), ("gable_l", "왼 박공"), ("gable_r", "오른 박공"),
             ("chimney", "굴뚝"),
             ("up_f", "2층 앞벽"), ("up_b", "2층 뒷벽"), ("up_l", "2층 왼벽"), ("up_r", "2층 오른벽"),
             ("wall_f", "1층 앞벽"), ("wall_b", "1층 뒷벽"), ("wall_l", "1층 왼벽"), ("wall_r", "1층 오른벽"),
             ("inside", "실내"), ("yard", "마당")]
    groups = {k: [] for k, _ in order}
    ym = (UY0 + UY1 + 1) / 2
    for b in blocks:
        cells = b.cells()
        cx = sum(c[0] for c in cells) / len(cells) + 0.5
        cy = sum(c[1] for c in cells) / len(cells) + 0.5
        L = b.pos[2]
        if (cx < UX0 - 1 or cx > UX1 + 2) and UY0 <= cy <= UY1 + 1 and b.color == STONE and L > 0 \
                and Y0 + D // 2 - 2 <= cy <= Y0 + D // 2 + 3:
            k = "chimney"
        elif not (UX0 - 1 <= cx <= UX1 + 2 and UY0 - 1 <= cy <= UY1 + 2):
            k = "yard"
        elif L >= RL:
            if b.type in ("slope", "slope12") or L == max(RL, L) and b.color == ROOF:
                k = "roof_f" if cy < ym else "roof_b"
            else:
                k = "gable_l" if cx < (UX0 + UX1 + 1) / 2 else "gable_r"
        else:
            pre = "up" if L >= BAND else "wall"
            bx0, by0, bx1, by1 = (UX0, UY0, UX1, UY1) if L >= BAND else (X0, Y0, X1, Y1)
            if cx <= bx0 + 2:
                k = pre + "_l"
            elif cx >= bx1 - 1:
                k = pre + "_r"
            elif cy <= by0 + 2:
                k = pre + "_f"
            elif cy >= by1 - 1:
                k = pre + "_b"
            else:
                k = "inside" if (X0 <= cx <= X1 + 1 and Y0 <= cy <= Y1 + 1 and L > 0) else "yard"
        groups[k].append(b.id)
    names = dict(order)
    return [{"id": k, "name": names[k], "sp": 1, "blocks": sorted(v)} for k, v in groups.items() if v]


def main():
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    steps = build_new_a()
    old = build_old(steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    assert supply == demand, "자급 실패"
    r = st.safe_order(old)
    assert r["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = out / "plot.json"
    plot = json.loads(pj.read_text(encoding="utf-8"))
    plot.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    save_json(pj, plot)
    plist = split_parts(old.blocks.values())
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)}  new_A {len(steps)}  높이 {max(b.layer for b in steps) + 1}단")
    print("색:", dict(Counter(b.color for b in steps).most_common()))
    print("종류:", dict(Counter(b.type for b in steps).most_common()))


if __name__ == "__main__":
    if "--count" in sys.argv:
        s = inn()
        print(len(s.steps), dict(Counter(b.color for b in s.steps)), max(b.layer for b in s.steps))
    else:
        main()