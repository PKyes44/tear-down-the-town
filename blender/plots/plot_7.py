"""부지 7 "여관" 생성기 v2 (CLAUDE.md 5장 산출물 중 데이터: old / new_A / plot / parts).

  python -I blender/plots/plot_7.py          -> export/plots/plot_7/{old,new_A,plot,parts}.json
  python -I blender/plots/plot_7.py --count  -> 건물만 블록 수

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
plot.json 은 마을 배치 필드(export_plots.py 가 쓴 것)를 그대로 두고 supply·variants 만 채운다.

v2 (2026-12-20, design/BUILDING_BRIEF.md + recolor.py v6 여관 = 흰 회반죽 + 검은 목골조 + 기와):
  부지를 70% 이상 덮는 2층 목골조 여관 + 가파른 기와 맞배지붕, 정면은 길 쪽(-y) 가장자리에 붙임
  (표지판 자리 정면 5칸 = 0.95 m 만 비움). 벽은 한 겹 (속은 비움).
  실루엣: 1칸 내민 2층(jetty), 양쪽 박공 바깥 붉은 벽돌 굴뚝 2개, 박공 창.
  폐허도 같은 색 블록으로 만든다 (철거한 블록 그대로 재건, 종류·색·개수 같음).
부지 로컬 좌표: x = 정면 가로, y = 깊이, 정면(길)은 -y 쪽.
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
W, D = 76, 60                    # 1층 바깥 치수 (한 겹 벽)
X0, Y0 = (FW - W) // 2, 6        # 길 쪽(-y) 여백: 표지판 자리 5칸 + 내밈 1칸
X1, Y1 = X0 + W - 1, Y0 + D - 1
GF = 11                          # 1층 단수 (L0 돌 띠 + L1~10 벽)
BAND = GF                        # 내민 띠 (L11)
UF0, UF1 = GF + 1, GF + 10       # 2층 목골조 (L12~21)
RL = UF1 + 1                     # 지붕 시작 단 (L22)
CHIM = 4
AGING_SEED = 7

PLASTER, TIMBER, ROOF, BRICK, TRIM, PLINTH = "white", "timber", "red", "barn_red", "cream", "gray"
FLOWERS = ["red", "pink", "butter", "red", "pink"]
LINE = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]


def grow(box, k):
    return (box[0] - k, box[1] - k, box[2] + k, box[3] + k)


GBOX = (X0, Y0, X1, Y1)
UBOX = grow(GBOX, 1)
UX0, UY0, UX1, UY1 = UBOX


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

    def fill(s, cells, L, c, opts, mix=False, need_below=False):
        """칸 집합을 블록으로 채운다. mix=엇쌓기용 무작위 길이. need_below=아래 칸이 하나라도 차 있어야 놓음."""
        cells = set(cells)
        rr = random.Random(L * 7919 + len(s.steps))
        for (x, y) in sorted(cells):
            if s.occ(x, y, L):
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big)
                big.sort(key=lambda q: -int(q[0][2]) + rr.random() * 2.5)
                o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                cs = b.cells()
                if all(cc in cells and not s.occ(cc[0], cc[1], L) for cc in cs) and \
                        (not need_below or L == 0 or any(s.occ(cx, cy, L - 1) for cx, cy in cs)):
                    s.put(t, x, y, L, rot, c); break


def side_cells(box, side):
    """상자의 한 면을 (u, t) -> 칸 으로 펴는 함수와 길이. t=0 벽 줄, t=-1 바깥 1칸."""
    ax0, ay0, ax1, ay1 = box
    if side == 'f':
        return (lambda u, t: (ax0 + u, ay0 + t)), ax1 - ax0 + 1
    if side == 'b':
        return (lambda u, t: (ax1 - u, ay1 - t)), ax1 - ax0 + 1
    if side == 'l':
        return (lambda u, t: (ax0 + t, ay1 - u)), ay1 - ay0 + 1
    return (lambda u, t: (ax1 - t, ay0 + u)), ay1 - ay0 + 1


def ring(box, th=1):
    ax0, ay0, ax1, ay1 = box
    return {(x, y) for x in range(ax0, ax1 + 1) for y in range(ay0, ay1 + 1)
            if x < ax0 + th or x > ax1 - th or y < ay0 + th or y > ay1 - th}


WIN_W = 5                        # 창 폭 (가운데 갈색 창살 1칸 + 양쪽 유리 자리 2칸씩)


def window_us(n, door=None, pitch=11, margin=5):
    us = []
    u = margin
    while u + WIN_W + margin <= n:
        if door is None or u + WIN_W + 2 <= door[0] or u >= door[1] + 2:
            us.append(u)
        u += pitch
    off = (n - (us[-1] + WIN_W) - us[0]) // 2 if us else 0   # 가운데 정렬
    return [x + off for x in us]


DOOR_W = 8
DOOR_U = W // 2 - DOOR_W // 2
DOOR_TOP = 8                     # 문 열린 단 L1~8, 위 L9 상인방
GW0, GW1 = 3, 7                  # 1층 창 단
UW0, UW1 = UF0 + 3, UF0 + 7      # 2층 창 단 (L15~19)


def plan_side(n, wins, f0, f1, wl0, wl1, braces=True):
    """면 하나의 목골조 계획: {(u, L): kind}. kind = post/brace/open/mull/sill/lintel."""
    plan = {}
    posts = {0, n - 1}
    for u in wins:
        posts |= {u - 1, u + WIN_W}
    ps = sorted(posts)
    for a, b in zip(ps, ps[1:]):
        if b - a > 12:
            posts.add((a + b) // 2)
    for L in range(f0, f1 + 1):
        for u in posts:
            plan[(u, L)] = 'post'
    ps = sorted(posts)
    if braces:
        for a, b in zip(ps, ps[1:]):
            if b - a < 4 or any(a < u < b for u in wins):
                continue
            lean = 1 if (a + b) / 2 < n / 2 else -1
            gap = b - a - 1
            h = f1 - f0 - 1
            for kk in range(h):
                off = int(round(kk * (gap - 1) / max(1, h - 1)))
                plan[(a + 1 + off if lean > 0 else b - 1 - off, f0 + 1 + kk)] = 'brace'
    for u in wins:
        for L in range(wl0, wl1 + 1):
            for i in range(WIN_W):
                plan[(u + i, L)] = 'mull' if i == WIN_W // 2 else 'open'
        for i in range(-1, WIN_W + 1):
            plan[(u + i, wl0 - 1)] = 'sill'
            plan[(u + i, wl1 + 1)] = 'lintel'
    return plan


def inn():
    s = B()
    yc = Y0 + D // 2 - 2
    ridge_top = RL + (UY1 - UY0) // 2 + 1
    chim_top = ridge_top + 5
    # 굴뚝 (양쪽 박공 바깥, 붉은 벽돌, 크림 띠, 위에 연통 2개): 처마가 비켜 가게 먼저 놓는다
    for cx in (UX0 - 1 - CHIM, UX1 + 2):
        cells = {(x, y) for x in range(cx, cx + CHIM) for y in range(yc, yc + CHIM)}
        for L in range(0, chim_top + 1):
            rot = 0 if L % 2 else 90
            if L == chim_top:
                s.put('column', cx + 1, yc + 1, L, 0, BRICK); s.put('column', cx + 2, yc + 2, L, 0, BRICK)
                continue
            s.fill(cells, L, TRIM if L == chim_top - 2 else BRICK, [('2x4', rot), ('2x4', 90 - rot), ('2x2', 0)])

    # ---------- 1층 ----------
    gplan = {}
    for sd in ('f', 'b', 'l', 'r'):
        f, n = side_cells(GBOX, sd)
        door = (DOOR_U, DOOR_U + DOOR_W) if sd == 'f' else None
        p = plan_side(n, window_us(n, door), 1, GF - 1, GW0, GW1, braces=False)
        if sd == 'f':
            for L in range(1, GF):
                for u in range(DOOR_U - 1, DOOR_U + DOOR_W + 1):
                    p.pop((u, L), None)
                p[(DOOR_U - 1, L)] = p[(DOOR_U + DOOR_W, L)] = 'post'
            for L in range(1, DOOR_TOP + 1):
                for u in range(DOOR_U, DOOR_U + DOOR_W):
                    p[(u, L)] = 'door'
            for u in range(DOOR_U - 1, DOOR_U + DOOR_W + 1):
                p[(u, DOOR_TOP + 1)] = 'lintel'
        for (u, L), k in p.items():
            gplan[(f(u, 0), L)] = k
    _walls(s, ring(GBOX), gplan, 0, GF - 1, base=PLINTH)
    # ---------- 내민 띠 L11: 1층 벽 + 바깥 1칸 (내민 칸은 반드시 벽 위까지 걸친 블록) ----------
    band = ring(GBOX) | ring(UBOX)
    for (x, y) in sorted(ring(UBOX)):
        if s.occ(x, y, BAND):
            continue
        done = False
        for t, rot in (('2x6', 90), ('2x6', 0), ('2x4', 90), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x2', 90)):
            for dx in range(0, -6, -1):
                for dy in range(0, -6, -1):
                    b = Block(-1, t, '', (x + dx, y + dy, BAND), rot)
                    cs = b.cells()
                    if (x, y) in cs and s.fits(t, x + dx, y + dy, BAND, rot, band) and \
                            any(c in ring(GBOX) for c in cs):
                        s.put(t, x + dx, y + dy, BAND, rot, TIMBER); done = True; break
                if done: break
            if done: break
        if not done:
            raise SystemExit(f"내민 띠 칸 {(x, y)} 을 채울 수 없음")
    s.fill(band, BAND, TIMBER, LINE)

    # ---------- 2층 목골조 ----------
    uplan = {}
    boxes = {}
    for sd in ('f', 'b', 'l', 'r'):
        f, n = side_cells(UBOX, sd)
        wins = window_us(n)
        p = plan_side(n, wins, UF0, UF1, UW0, UW1)
        for (u, L), k in p.items():
            uplan[(f(u, 0), L)] = k
        for u in wins:   # 꽃상자: 창턱 단에 바깥 1칸 + 벽 1칸에 걸친 갈색 블록, 위에 꽃
            boxes[(sd, u)] = ({f(u + i, t) for i in range(WIN_W) for t in (-1, 0)}, [f(u + i, -1) for i in range(WIN_W)])
    _walls(s, ring(UBOX), uplan, UF0, UF1, rails=(UF0, UF1), boxes=boxes)

    # ---------- 지붕 (용마루 = x 방향, 처마 1칸) ----------
    rx0, rx1 = UX0 - 1, UX1 + 1
    ymid = (UY0 + UY1) // 2
    k = 0
    while True:
        L = RL + k
        fy, by = UY0 - 1 + k, UY1 - k
        if fy + 1 >= by:
            break
        for x in range(rx0, rx1 + 1, 2):
            for yy, rot in ((fy, 0), (by, 180)):
                if s.fits('slope', x, yy, L, rot):
                    s.put('slope', x, yy, L, rot, ROOF)
                else:
                    for xx in (x, x + 1):
                        if s.fits('slope12', xx, yy, L, rot):
                            s.put('slope12', xx, yy, L, rot, ROOF)
        # 박공 (한 겹): 흰 회벽 + 검은 왕기둥·가새·보 + 작은 창
        gcells = {y for y in range(fy + 2, by)}
        for gx in (UX0, UX1):
            cells = {(gx, y) for y in gcells}
            if not cells:
                continue
            if k in (0, 9):
                s.fill(cells, L, TIMBER, LINE)
                continue
            plan = {(gx, ymid): 'post', (gx, ymid + 1): 'post'}
            if 3 <= k <= 6:
                for y in list(range(ymid - 7, ymid - 3)) + list(range(ymid + 5, ymid + 9)):
                    plan[(gx, y)] = 'open'
                for y in (ymid - 8, ymid - 3, ymid + 4, ymid + 9):
                    plan[(gx, y)] = 'post'
            if k in (2, 7):
                for y in list(range(ymid - 9, ymid - 1)) + list(range(ymid + 3, ymid + 11)):
                    plan[(gx, y)] = 'sill'
            if k >= 10:
                for sgn in (-1, 1):
                    plan[(gx, ymid + (1 if sgn > 0 else 0) + sgn * (k - 9) * 2)] = 'brace'
            cells -= {c for c, v in plan.items() if v == 'open'}
            s.fill({c for c, v in plan.items() if v != 'open'} & cells, L, TIMBER, LINE, need_below=True)
            s.fill(cells, L, PLASTER, LINE, mix=True, need_below=True)
        k += 1
    L = RL + k
    s.fill({(x, y) for x in range(rx0, rx1 + 1) for y in (fy, fy + 1)}, L, ROOF, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)])
    return s


def _walls(s, cells_ring, plan, f0, f1, base=None, rails=(), boxes=None):
    """한 겹 벽: plan[(칸, L)] 에 따라 목골조(검정)·창·문·회벽(흰)을 쌓는다."""
    fr = random.Random(77 + f0)
    for L in range(f0, f1 + 1):
        cells = set(cells_ring)
        here = {c: k for (c, LL), k in plan.items() if LL == L}
        cells -= {c for c, k in here.items() if k == 'open'}
        if base and L == f0:
            s.fill(cells, L, base, LINE, mix=True)
            continue
        if L in rails:
            s.fill(cells - {c for c, k in here.items() if k == 'mull'}, L, TIMBER, LINE)
            continue
        if boxes:
            for (sd, u), (bc, fl) in boxes.items():
                if L == UW0 - 1:
                    s.fill(bc, L, TIMBER, [('2x6', 0), ('2x6', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90)])
                if L == UW0:
                    for c in fl:
                        if not s.occ(c[0], c[1], L) and s.occ(c[0], c[1], L - 1):
                            s.put('1x1', c[0], c[1], L, 0, fr.choice(FLOWERS))
        s.fill({c for c, k in here.items() if k in ('sill', 'lintel')} & cells, L, TIMBER, LINE, need_below=True)
        s.fill({c for c, k in here.items() if k in ('post', 'brace', 'mull', 'door')} & cells, L, TIMBER,
               [('1x1', 0)] if any(k == 'brace' for k in here.values()) else LINE, need_below=True)
        s.fill(cells, L, PLASTER, LINE, mix=True, need_below=True)


def yard(s, target):
    """길 쪽 표지판 자리 + 문 앞 디딤돌·등불·간판·화단, 뒤뜰 산울타리로 총 블록 수를 맞춘다."""
    r = random.Random(3)
    door_x0 = X0 + DOOR_U
    s.fill({(x, y) for x in range(door_x0, door_x0 + DOOR_W) for y in range(0, Y0)}, 0, PLINTH,
           [('2x3', 0), ('2x2', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], mix=True)
    for lx in (door_x0 - 2, door_x0 + DOOR_W + 1):  # 등불 기둥 (검은 기둥 6단 + 크림 불 + 검은 갓)
        for L in range(0, 6):
            s.put('column', lx, 1, L, 0, TIMBER)
        s.put('1x1', lx, 1, 6, 0, TRIM)
        if s.fits('2x2', lx, 0, 7, 0):
            s.put('2x2', lx, 0, 7, 0, TIMBER)
    for u in window_us(W, (DOOR_U, DOOR_U + DOOR_W)):   # 1층 창 아래 화단 (벽에 붙여)
        bed = {(X0 + u + i, y) for i in range(WIN_W) for y in (Y0 - 2, Y0 - 1)}
        if any(s.occ(x, y, 0) for x, y in bed):
            continue
        s.fill(bed, 0, TIMBER, [('2x6', 90), ('2x3', 90), ('2x2', 0), ('1x2', 0), ('1x1', 0)])
        for (x, y) in sorted(bed):
            if s.occ(x, y, 0) and not s.occ(x, y, 1):
                s.put('1x1', x, y, 1, 0, r.choice(FLOWERS))
    # 뒤뜰: 벤치 2개 + 산울타리 (초록 2x2 엇쌓기). 총 블록 수를 정확히 맞춘다
    for tx in (X0 + 12, X1 - 20):
        by = UY1 + 4
        s.put('column', tx + 1, by, 0, 0, TIMBER); s.put('column', tx + 6, by, 0, 0, TIMBER)
        s.fill({(x, by) for x in range(tx, tx + 8)}, 1, TIMBER, [('1x4', 90)])
    run = [(x, FD - 2) for x in range(0, FW - 1, 2)] + [(0, y) for y in range(FD - 4, UY1 + 1, -2)] \
        + [(FW - 2, y) for y in range(FD - 4, UY1 + 1, -2)]
    for L in range(0, 5):
        for (x, y) in run:
            if len(s.steps) >= target:
                break
            ox, oy = (x, y + (L % 2)) if x in (0, FW - 2) else (x + (L % 2), y)
            if L >= 3 and r.random() < 0.5:
                continue
            for t in ('2x2', '1x2', '1x1'):
                done = False
                for rot in (0, 90):
                    nb = Block(-1, t, '', (ox, oy, L), rot)
                    if s.fits(t, ox, oy, L, rot) and all(0 <= c[0] < FW and 0 <= c[1] < FD for c in nb.cells()) and \
                            (L == 0 or any(s.occ(c[0], c[1], L - 1) for c in nb.cells())):
                        s.put(t, ox, oy, L, rot, 'green'); done = True; break
                if done:
                    break
    if len(s.steps) != target:
        raise SystemExit(f"블록 {len(s.steps)} != 목표 {target}")
    return s


def build():
    return yard(inn(), TARGET)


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
    회벽 곳곳 빠짐, 굴뚝 부러짐, 꽃·차양 떨어짐. 빠진 블록은 모두 무더기(둔덕)로 실내·뒤뜰·옆에 떨어져 있다."""
    s = build()
    g = s.g
    orig = {b.id: b for b in s.steps}
    rnd = random.Random(AGING_SEED)
    in_house = lambda b: UX0 <= b.pos[0] <= UX1 and UY0 <= b.pos[1] <= UY1 or b.layer >= RL
    chim = lambda b: (b.pos[0] < UX0 - 1 or b.pos[0] > UX1 + 1) and b.color in (BRICK, TRIM)
    gone = set()
    for b in s.steps:
        if not in_house(b) and not chim(b) and not (b.layer == 0 and b.color == PLINTH):
            gone.add(b.id)                                   # 마당 소품·산울타리·차양·화단은 쓰러져 흩어짐
        elif b.type == '1x1' and b.color in FLOWERS:
            gone.add(b.id)
    for b in s.steps:   # 굴뚝 부러짐: 왼쪽 36단, 오른쪽 16단까지만
        if chim(b) and b.layer >= (36 if b.pos[0] < X0 else 16) + rnd.randint(0, 1):
            gone.add(b.id)
    for b in s.steps:   # 정면 오른쪽 모서리 붕괴 (계단형)
        if not in_house(b) or b.id in gone:
            continue
        dist = min(((c[0] - UX1) ** 2 * 0.6 + (c[1] - UY0) ** 2) ** 0.5 for c in b.cells())
        if b.layer >= 6 + dist * 0.55 + rnd.uniform(-1.5, 1.5):
            gone.add(b.id)
    xr = UX0 + (UX1 - UX0) * 0.64   # 지붕 오른쪽 1/3 꺼짐 + 구멍 3곳
    holes = [(UX0 + 16, UY0 + 10, 7.0), (UX0 + 36, UY0 + 18, 5.5), (UX0 + 26, UY1 - 9, 6.5)]
    for b in s.steps:
        if b.layer < RL or b.id in gone or chim(b):
            continue
        cs = b.cells()
        cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
        if cx > xr + rnd.uniform(-3, 3) and b.layer >= RL + 1 + rnd.randint(0, 2):
            gone.add(b.id)
        elif any((cx - hx) ** 2 + (cy - hy) ** 2 < (r + rnd.uniform(-1, 1)) ** 2 for hx, hy, r in holes):
            gone.add(b.id)
    for b in s.steps:   # 흩어진 빠진 자리: 회벽 많이, 1층 조금
        if b.id in gone or not in_house(b) or b.layer == 0:
            continue
        p = 0.10 if b.color == PLASTER and b.layer >= BAND else 0.04 if b.color == PLASTER else 0.03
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
    aging.assign_conditions(g, aging.AgingParams(seed=AGING_SEED))
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h


# 무더기 중심 (칸), 가중치, 퍼짐: 실내(무너진 쪽·지붕 구멍 아래)가 가장 크고, 뒤뜰, 무너진 모서리 옆
PILES = [((X1 - 14, Y0 + 12), 4.0, 8.0), ((X0 + 34, Y0 + 26), 3.0, 9.0), ((X0 + 16, Y0 + 14), 1.5, 6.0),
         ((X1 - 10, UY1 + 7), 2.0, 6.0), ((X0 + 22, UY1 + 7), 1.5, 6.0), ((UX1 + 3, UY0 + 12), 0.8, 2.0),
         ((X1 - 8, 2), 0.6, 2.5)]


def place_piles(g, blocks, rnd):
    """떨어진 블록을 둔덕 모양 무더기로 놓는다 (아래층부터 채우고, 위층일수록 가운데로 모임). 모두 접지."""
    wsum = sum(w for _, w, _ in PILES)
    wall = lambda x, y: (UX0 - 1 <= x <= UX1 + 1 and UY0 - 1 <= y <= UY1 + 1) and \
        not (X0 + 1 <= x <= X1 - 1 and Y0 + 1 <= y <= Y1 - 1)
    for blk in blocks:
        r = rnd.random() * wsum
        first = 0
        for i, (pc, w, sig) in enumerate(PILES):
            r -= w
            if r <= 0:
                first = i
                break
        done = False
        for pc, w, sig in PILES[first:] + PILES[:first]:   # 고른 무더기에 자리가 없으면 다음 무더기
            for L in range(0, 16):
                shrink = max(0.15, 1.0 - L / 12)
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
            if done:
                break
        if not done:
            raise SystemExit(f"떨어진 블록 {blk.id} 자리 없음")


def split_parts(blocks):
    """철거 부위: 지붕 앞/뒤, 박공 좌/우, 굴뚝, 2층 벽 4면, 내민 띠, 1층 벽 4면, 실내, 마당."""
    order = [("roof_f", "지붕 앞"), ("roof_b", "지붕 뒤"), ("gable_l", "왼 박공"), ("gable_r", "오른 박공"),
             ("chimney", "굴뚝")]
    for fl, nm in ((2, "2층"), (1, "1층")):
        order += [(f"f{fl}_{s}", f"{nm} {n}") for s, n in (("f", "앞벽"), ("b", "뒷벽"), ("l", "왼벽"), ("r", "오른벽"))]
        if fl == 2:
            order.append(("band", "내민 띠"))
    order += [("inside", "실내"), ("yard", "마당")]
    groups = {k: [] for k, _ in order}
    ym = (UY0 + UY1 + 1) / 2
    for b in blocks:
        cells = b.cells()
        cx = sum(c[0] for c in cells) / len(cells)
        cy = sum(c[1] for c in cells) / len(cells)
        L = b.pos[2]
        if (cx < UX0 - 1 or cx > UX1 + 1) and b.color in (BRICK, TRIM) and L > 0 and \
                Y0 + D // 2 - 3 <= cy <= Y0 + D // 2 + 2:
            k = "chimney"
        elif not (UX0 - 1 <= cx <= UX1 + 1 and UY0 - 1 <= cy <= UY1 + 1):
            k = "yard"
        elif L >= RL:
            if b.color == ROOF:
                k = "roof_f" if cy < ym else "roof_b"
            else:
                k = "gable_l" if cx < (UX0 + UX1) / 2 else "gable_r"
        elif L == BAND:
            k = "band"
        else:
            fl = 2 if L > BAND else 1
            bx0, by0, bx1, by1 = UBOX if fl == 2 else GBOX
            if cx <= bx0 + 0.5:
                k = f"f{fl}_l"
            elif cx >= bx1 - 0.5:
                k = f"f{fl}_r"
            elif cy <= by0 + 0.5:
                k = f"f{fl}_f"
            elif cy >= by1 - 0.5:
                k = f"f{fl}_b"
            else:
                k = "inside" if (X0 < cx < X1 and Y0 < cy < Y1) else "yard"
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
    cover = len({(x, y) for b in steps if b.layer >= BAND for x, y in b.cells()}) / (FW * FD)
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)}  new_A {len(steps)}  높이 {max(b.layer for b in steps) + 1}단  덮는 비율 {cover:.0%}")
    print("색:", dict(Counter(b.color for b in steps).most_common()))
    print("종류:", dict(Counter(b.type for b in steps).most_common()))


if __name__ == "__main__":
    if "--count" in sys.argv:
        s = inn()
        print(len(s.steps), dict(Counter(b.color for b in s.steps)), max(b.layer for b in s.steps))
    else:
        main()
