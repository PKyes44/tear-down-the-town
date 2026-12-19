"""부지 4 "잡화점 (앞 포치)" 생성기 (CLAUDE.md 5장 데이터 3종 + 부위).

  python -I blender/plots/plot_4.py           -> export/plots/plot_4/{old,new_A,plot,parts}.json
  python -I blender/plots/plot_4.py --dry     -> 숫자만 출력 (export 안 함)

순수 Python (bpy 불필요). 시드 고정. 로컬 좌표: 정면 = -y (배치 방향 facing 은 plot.json, 엔진이 돌린다).
폐허(old) = 재건 A 와 같은 블록 집합을 aging 으로 무너뜨린 것 (자급, 2026-12-17 결정). 길막 잔해 없음.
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
import parts as parts_lib  # noqa: E402

PLOT = 4
TARGET = 3892
FW, FD = 72, 62                  # 부지 격자 (칸) = 13.7 x 11.8 m
W, D = 50, 30                    # 본채 바깥 치수 (칸) = 9.5 x 5.7 m. D 짝수 (지붕 2칸씩)
X0 = (FW - W) // 2
PORCH = 8                        # 포치 깊이 (칸)
Y0 = 6 + 2 + PORCH               # 앞: 길 6칸 + 디딤돌 2칸 + 포치
X1, Y1 = X0 + W - 1, Y0 + D - 1
PY0 = Y0 - PORCH                 # 포치 앞 끝 y
BASE = 3                         # 돌 기초 단 (L0..L2)
F1_TOP = 11                      # 1층 벽 끝 단
BAND = 12                        # 2층 바닥 띠 (흰)
WALL = 23                        # 벽 끝 단 (L0..L23 = 24단 = 5.5 m)
DX = X0 + W // 2 - 4             # 문 x 시작 (8칸)
DTOP = 10                        # 문 열린 꼭대기 단
AGING_SEED = 41

WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
GOPT = [('2x3', 0), ('2x3', 90), ('2x2', 0), ('2x4', 0), ('2x4', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]


class B:
    def __init__(s):
        s.g = Grid(); s.steps = []

    def put(s, t, x, y, L, rot, c):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        if any((cx, cy, L) in s.g.occ for cx, cy in b.cells()):
            return False
        s.g.place(b); s.steps.append(b); return True

    def occ(s, x, y, L):
        return (x, y, L) in s.g.occ

    def fill(s, cells, L, c, opts, mix=False):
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


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def store(target=None):
    s = B()
    ring = {(x, y) for (x, y) in rect(X0, Y0, X1, Y1) if x < X0 + 2 or x > X1 - 2 or y < Y0 + 2 or y > Y1 - 2}
    corners = {(x, y) for (x, y) in ring if (x < X0 + 2 or x > X1 - 2) and (y < Y0 + 2 or y > Y1 - 2)}
    front = lambda xs: {(x, y) for x in xs for y in (Y0, Y0 + 1)}
    back = lambda xs: {(x, y) for x in xs for y in (Y1 - 1, Y1)}
    side = lambda ys: {(x, y) for y in ys for x in (X0, X0 + 1, X1 - 1, X1)}
    # 1층 쇼윈도: 문 양쪽에 4칸+기둥2+4칸, 단 4..9, 상인방 = 큰 아치(단 10)
    shop = []
    for a in (X0 + 5, DX + 8 + 4):
        shop += [a, a + 6]
    shop_open = front([x for a in shop for x in range(a, a + 4)])
    shop_mull = front([a + 4 for a in shop[::2]] + [a + 5 for a in shop[::2]])
    # 2층 창 3개 (4칸, 단 15..20) + 초록 덧문 2칸씩
    up = [X0 + 7, X0 + W // 2 - 2, X1 - 10]
    up_open = front([x for a in up for x in range(a, a + 4)])
    up_shut = front([x for a in up for x in (a - 2, a - 1, a + 4, a + 5)])
    # 옆·뒤 창 (4칸)
    sw_ys = [Y0 + 5, Y1 - 8]
    side_open = side([y for a in sw_ys for y in range(a, a + 4)])
    bw = [X0 + 8, X1 - 14]
    back_open = back([x for a in bw for x in range(a, a + 4)])
    chim = {(x, y) for x in (X1 - 9, X1 - 8) for y in (Y1 + 1, Y1 + 2)}  # 뒷벽 바깥에 붙은 돌 굴뚝

    # --- 바닥 ---
    s.fill(chim, 0, 'gray', [('2x2', 0)])
    s.fill(ring - front(range(DX, DX + 8)), 0, 'gray', GOPT, mix=True)
    s.fill(rect(X0 + 2, Y0 + 2, X1 - 2, Y1 - 2) | front(range(DX, DX + 8)), 0, 'brown',
           [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)])
    # --- 벽 ---
    for L in range(1, WALL + 1):
        cells = set(ring)
        # 문: 단 1..DTOP, 위 3단 계단식 아치
        step = {DTOP - 2: 1, DTOP - 1: 2, DTOP: 3}.get(L, 0)
        if L <= DTOP:
            cells -= front(range(DX + step, DX + 8 - step))
        if 4 <= L <= 9:
            cells -= shop_open
        if 15 <= L <= 20:
            cells -= up_open
        if 4 <= L <= 9 or 15 <= L <= 20:
            cells -= side_open | back_open
        s.fill(chim, L, 'gray', [('2x2', 0)])
        cells -= chim
        s.fill(corners & cells, L, 'white', [('2x2', 0)])
        if L == 10:  # 쇼윈도·옆창 상인방 (흰 큰 아치)
            for a in shop:
                for y in (Y0, Y0 + 1):
                    s.put('arch6', a - 1, y, L, 90, 'white')
        if L == 21:
            for a in up:
                for y in (Y0, Y0 + 1):
                    s.put('arch6', a - 1, y, L, 90, 'white')
        if L in (10, 21):
            for a in sw_ys:
                for x in (X0, X0 + 1, X1 - 1, X1):
                    s.put('arch6', x, a - 1, L, 0, 'white')
            for a in bw:
                for y in (Y1 - 1, Y1):
                    s.put('arch6', a - 1, y, L, 90, 'white')
        if L in (3, 14):  # 창턱 (흰)
            sill = set()
            for a in shop + up:
                sill |= front(range(a - 1, a + 5))
            for a in sw_ys:
                sill |= side(range(a - 1, a + 5))
            for a in bw:
                sill |= back(range(a - 1, a + 5))
            s.fill(sill & cells, L, 'white', [('2x6', 90), ('2x6', 0), ('2x4', 90), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x2', 90)])
        if 4 <= L <= 9:
            s.fill(shop_mull & cells, L, 'white', [('2x2', 0)])
        if 15 <= L <= 20:
            s.fill(up_shut & cells, L, 'green', [('2x2', 0), ('1x2', 0), ('1x2', 90)])
        if L <= DTOP:  # 문틀 (초록)
            xs = [x for x in range(DX + step, DX + 8 - step)]
            s.fill(front([min(xs) - 2, min(xs) - 1, max(xs) + 1, max(xs) + 2]) & cells, L, 'green', [('2x2', 0)])
        elif L == DTOP + 1:
            s.fill(front(range(DX, DX + 8)) & cells, L, 'green', [('2x4', 90), ('2x2', 0), ('1x2', 0)])
        col = 'gray' if L < BASE else ('white' if L == BAND else 'brown')
        s.fill(cells, L, col, WOPT, mix=True)

    # --- 지붕: 용마루 x 방향, 앞(-y) 경사 rot 0, 뒤 경사 rot 180, 양 옆 박공 ---
    L = WALL + 1; k = 0
    while True:
        yf = Y0 + k; yb = Y1 - 1 - k
        if yb - yf < 2:
            break
        rq = random.Random(L)
        for x in range(X0, X1 + 1, 2):
            for yy, rt in ((yf, 0), (yb, 180)):
                if rq.random() < 0.35:  # 작은 경사 2개로 섞어 쌓기
                    s.put('slope12', x, yy, L, rt, 'red'); s.put('slope12', x + 1, yy, L, rt, 'red')
                else:
                    s.put('slope', x, yy, L, rt, 'red')
        gab = {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(yf + 2, yb)}
        s.fill(chim, L, 'gray', [('2x2', 0)])
        # 박공 가운데 둥근 창 자리: 흰 테
        if L in (WALL + 3, WALL + 6):
            s.fill({(x, y) for (x, y) in gab if Y0 + D // 2 - 3 <= y <= Y0 + D // 2 + 2}, L, 'white', [('1x6', 0), ('2x6', 0), ('1x2', 0)])
        if WALL + 4 <= L <= WALL + 5:
            gab -= {(x, y) for (x, y) in gab if Y0 + D // 2 - 2 <= y <= Y0 + D // 2 + 1}
            s.fill({(x, y) for (x, y) in gab if y in (Y0 + D // 2 - 3, Y0 + D // 2 + 2)}, L, 'white', [('1x1', 0)])
        s.fill(gab, L, 'brown', WOPT, mix=True)
        L += 1; k += 1
    s.fill(rect(X0, yf, X1, yb + 1), L, 'white', [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 90)])
    ridge = L
    for LL in range(ridge, ridge + 3):  # 굴뚝 (지붕 위로)
        s.fill(chim, LL, 'gray', [('2x2', 0)])

    # --- 실내: 계산대 + 뒷벽 선반 (창으로 보임) ---
    cy0 = Y0 + 12
    for LL in range(1, 5):
        s.fill(rect(X0 + 12, cy0, X1 - 12, cy0 + 1), LL, 'white' if LL == 4 else 'brown', WOPT, mix=True)
    for LL in range(1, 7):
        sh = rect(X0 + 6, Y1 - 3, X1 - 6, Y1 - 2)
        if LL in (3, 6):
            s.fill(sh, LL, 'white', WOPT, mix=True)
        else:
            gr = random.Random(LL)
            for (x, y) in sorted(sh):
                if (x + y + LL) % 3 == 0 and not s.occ(x, y, LL) and s.occ(x, y, LL - 1):
                    s.put('1x1', x, y, LL, 0, gr.choice(['red', 'yellow', 'green', 'white', 'red']))
            s.fill(sh, LL, 'brown', WOPT, mix=True)

    # --- 포치 ---
    s.fill(rect(X0, PY0, X1, Y0 - 1), 0, 'brown', [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)])
    posts = list(range(X0, X1 + 1, 6))
    if posts[-1] != X1:
        posts.append(X1)
    for px in posts:
        for LL in range(1, 12):
            s.put('column', px, PY0, LL, 0, 'white')
    # 난간: 흰 살 + 갈색 손잡이 (문 앞 8칸은 계단으로 비움)
    rail_x = [x for x in range(X0 + 1, X1) if x not in posts and not (DX - 1 <= x <= DX + 8)]
    s.fill({(x, PY0) for x in rail_x}, 1, 'brown', [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)])
    for x in rail_x:
        s.put('column', x, PY0, 2, 0, 'white')
    s.fill({(x, PY0) for x in rail_x}, 3, 'brown', [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)])
    # 보 (단 12): 기둥마다 하나씩 걸침
    for i, px in enumerate(posts[:-1]):
        n = posts[i + 1] - px
        t = {6: '1x6', 4: '1x4', 3: '1x3', 2: '1x2', 1: '1x1'}.get(n)
        if t:
            s.put(t, px, PY0, 12, 90, 'white')
    s.put('1x1', posts[-1], PY0, 12, 0, 'white')
    # 차양 (초록·흰 줄무늬): 단 13 앞 4칸, 단 14 뒤 6칸 겹침, 단 13~14 앞 경사
    stripe = lambda x: 'green' if ((x - X0) // 2) % 2 == 0 else 'white'
    for x in range(X0, X1 + 1, 2):
        c = stripe(x)
        s.put('2x4', x, PY0, 13, 0, c)
        s.put('slope', x, PY0, 14, 0, c)
        s.put('2x6', x, PY0 + 2, 14, 0, c)
        s.put('slope', x, PY0 + 2, 15, 0, c)
        s.put('2x4', x, PY0 + 4, 15, 0, c)
    # 간판판 (노랑, 흰 테): 차양 위 단 16..18, 2층 벽 앞
    sx0 = X0 + W // 2 - 7
    for LL in (16, 17, 18):
        s.fill({(x, Y0 - 1) for x in range(sx0, sx0 + 14)}, LL, 'yellow' if LL == 17 else 'white', [('1x6', 90), ('1x4', 90), ('1x2', 90)])
    # 디딤돌 + 길
    s.fill(rect(DX - 1, PY0 - 2, DX + 8, PY0 - 1), 0, 'gray', [('2x6', 90), ('2x4', 90), ('2x2', 0)])
    s.fill(rect(DX, 0, DX + 7, PY0 - 3), 0, 'gray', GOPT, mix=True)

    # --- 진열 상자: 포치 위 (갈색 상자 + 과일·채소 1x1) ---
    goods = ['red', 'yellow', 'green', 'red', 'yellow', 'green']
    gi = 0
    for cx in list(range(X0 + 3, DX - 3, 4)) + list(range(DX + 11, X1 - 3, 4)):
        for cy in (Y0 - 4,):
            if s.put('2x3', cx, cy, 1, 90, 'brown'):
                c = goods[gi % len(goods)]; gi += 1
                for (ax, ay) in [(cx, cy), (cx + 1, cy), (cx + 2, cy), (cx, cy + 1), (cx + 1, cy + 1), (cx + 2, cy + 1)]:
                    s.put('1x1', ax, ay, 2, 0, c)
    # 통 (둥근 기둥 2단, 갈색) 포치 양 끝
    for (bx, by) in [(X0 + 1, Y0 - 2), (X0 + 2, Y0 - 2), (X1 - 1, Y0 - 2), (X1 - 2, Y0 - 2)]:
        s.put('column', bx, by, 1, 0, 'brown'); s.put('column', bx, by, 2, 0, 'brown')

    # --- 화단: 포치 앞 양쪽 (초록 잎 + 꽃) ---
    r = random.Random(4)
    beds = rect(X0, PY0 - 3, DX - 3, PY0 - 1) | rect(DX + 10, PY0 - 3, X1, PY0 - 1)
    s.fill(beds, 0, 'brown', [('2x6', 90), ('2x4', 90), ('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)])
    for (x, y) in sorted(beds):
        if (x + y) % 2 == 0:
            s.put('1x1', x, y, 1, 0, 'green')
            if r.random() < 0.45:
                s.put('1x1', x, y, 2, 0, r.choice(['red', 'yellow', 'white']))
    # 장작더미: 오른쪽 벽 옆
    for LL in range(0, 4):
        s.fill(rect(X1 + 2, Y0 + 4, X1 + 5, Y0 + 15), LL, 'brown', [('1x4', 0), ('1x2', 0)])
    # 뒤뜰 텃밭 이랑 (초록) + 길가 풀: 총 블록 수를 이걸로 맞춘다
    garden = [(x, y) for x in range(X0 + 2, X1 - 1) for y in range(Y1 + 4, FD - 3) if (y - Y1) % 3 != 0]
    grass = [(x, y) for x in list(range(2, X0 - 2)) + list(range(X1 + 7, FW - 2)) for y in range(4, FD - 4)]
    if target:
        pool = garden + [c for c in grass if r.random() < 0.5]
        for (x, y) in pool:
            if len(s.steps) >= target:
                break
            s.put('1x1', x, y, 0, 0, 'green')
        while len(s.steps) > target:
            gb = [b for b in s.steps if b.type == '1x1' and b.color == 'green' and b.layer == 0]
            if not gb:
                raise SystemExit('target too small')
            v = gb[-1]; s.g.remove(v.id); s.steps.remove(v)
    return s, ridge


def edge(b):
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - X0), abs(x - X1), abs(y - Y0), abs(y - Y1))


def build_new_a():
    a, ridge = store(target=TARGET)
    order = sorted(a.steps, key=lambda b: (b.layer, -edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], ridge


def drop_hanging(g):
    def rests(blk):
        if blk.layer == 0:
            return True
        for x, y in blk.bottom_contact():
            o = g.occ.get((x, y, blk.layer - 1))
            if o is not None and (x, y) in g.blocks[o].top_contact():
                return True
        return False
    while True:
        hang = [i for i, blk in g.blocks.items() if not rests(blk)]
        if not hang:
            return
        for i in hang:
            g.remove(i)
        for i in st.unstable_blocks(g):
            g.remove(i)


def remove_where(g, pred):
    out = []
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id in g.blocks and pred(blk):
            r = aging._try_remove(g, blk.id)
            if r:
                out.append(r)
    return out


def place_piles(g, blocks, orig, rnd, max_layer=7):
    """떨어진 블록을 원래 자리 가까운 벽 바깥에 무더기로 쌓는다 (무너진 곳 아래에 더미가 생기게).
    놓지 못한 블록 목록을 돌려준다."""
    inside = lambda x, y: X0 <= x <= X1 and Y0 <= y <= Y1
    failed = []
    for b in sorted(blocks, key=lambda b: orig[b.id].layer):
        ox = sum(c[0] for c in orig[b.id].cells()) / len(orig[b.id].cells())
        oy = sum(c[1] for c in orig[b.id].cells()) / len(orig[b.id].cells())
        # 가장 가까운 벽 바깥 방향으로 밀어낸다
        if inside(round(ox), round(oy)):
            dl, dr, df, db = ox - X0, X1 - ox, oy - Y0, Y1 - oy
            m = min(dl, dr, df * 0.6, db)  # 앞(포치 쪽)으로 더 잘 떨어진다
            if m == dl: ox = X0 - 2
            elif m == dr: ox = X1 + 2
            elif m == db: oy = Y1 + 2
            else: oy = Y0 - 2
        done = False
        spread = 1.5
        for _ in range(400):
            px = int(round(ox + rnd.gauss(0, spread))); py = int(round(oy + rnd.gauss(0, spread)))
            spread = min(spread * 1.01, 9)
            rot = rnd.choice((0, 90, 180, 270))
            for L in range(0, max_layer + 1):
                nb = Block(b.id, b.type, b.color, (px, py, L), rot)
                cells = nb.cells()
                if not all(0 <= x < FW and 0 <= y < FD and not inside(x, y) for x, y in cells):
                    break
                if any((x, y, L) in g.occ for x, y in cells):
                    continue
                if L > 0 and not any((x, y, L - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, L - 1)]].top_contact()
                                     for x, y in nb.bottom_contact()):
                    break
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def build_old(new_steps):
    s, ridge = store(target=TARGET)
    g = s.g
    orig = {blk.id: blk for blk in s.steps}
    rnd = random.Random(AGING_SEED)
    # 1) 포치 차양 붕괴: 오른쪽 2/3 차양·보 전부, 기둥 절반
    cut_x = X0 + W // 3
    remove_where(g, lambda b: b.pos[1] < Y0 and b.layer >= 12 and b.pos[0] >= cut_x)
    remove_where(g, lambda b: b.type == 'column' and b.pos[1] == PY0 and b.pos[0] >= cut_x and b.layer >= 1
                 and (b.pos[0] // 6) % 2 == 0)
    remove_where(g, lambda b: b.pos[1] < Y0 and b.layer >= 13 and rnd.random() < 0.5)
    # 2) 굴뚝 윗부분
    remove_where(g, lambda b: b.color == 'gray' and b.layer >= WALL - 2)
    # 3) 용마루 한쪽(왼쪽) 내려앉음: 왼쪽 1/3 지붕 꼭대기 6단
    remove_where(g, lambda b: b.layer >= ridge - 6 and b.pos[0] < X0 + W * 0.4)
    # 4) 오른쪽 앞 모서리 계단식 붕괴: 모서리에서 단 8 까지, 멀어질수록 덜 깎임
    def corner_cut(b):
        dist = min(abs(c[0] - X1) + abs(c[1] - Y0) for c in b.cells())
        return dist < 30 and b.pos[1] >= Y0 - 1 and b.layer >= 8 + dist * 0.75 + rnd.uniform(-1, 1)
    remove_where(g, corner_cut)
    # 5) aging: 지붕 구멍 + 흩어진 빈 자리 (모서리 붕괴는 위에서 했음)
    p = aging.AgingParams(seed=AGING_SEED, fallen_ratio=1.0)
    p.collapse_corners = 0
    p.roof_holes = 2
    p.roof_hole_r = 4.2
    p.holes = 0.035
    box = (X0, Y0, X1, Y1)
    p.fallen_ratio = 0.0  # 떨어진 블록은 place_piles 가 원래 자리 가까이 놓는다
    aging.ruin(g, p, box, (FW, FD))
    drop_hanging(g)
    missing = [orig[i] for i in orig if i not in g.blocks]
    failed = place_piles(g, missing, orig, rnd)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, new_steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, len(missing)


def main():
    dry = "--dry" in sys.argv
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    steps, ridge = build_new_a()
    ok, bad = st.build_order_stable(steps)
    assert ok, f"재건 순서 지지 실패 step {bad}: {steps[bad]}"
    old, n_moved = build_old(steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    assert supply == demand, "자급 실패"
    cols = Counter(b.color for b in steps)
    print(f"new_A {len(steps)}  old {len(old.blocks)}  떨어진/옮긴 블록 {n_moved}  용마루 단 {ridge} ({(ridge + 1) * 0.228:.2f} m)")
    print("색: " + ", ".join(f"{c} {n} ({n / len(steps) * 100:.0f}%)" for c, n in cols.most_common()))
    print("종류: " + ", ".join(f"{t} {n}" for t, n in Counter(b.type for b in steps).most_common()))
    if dry:
        return
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = json.loads((out / "plot.json").read_text(encoding="utf-8"))
    pj.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    save_json(out / "plot.json", pj)
    plist = parts_lib.split(old.blocks.values(), (X0, Y0, X1, Y1), WALL, (X1 + 2, X1 + 3, X1 + 4, X1 + 5))
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))


if __name__ == "__main__":
    main()
