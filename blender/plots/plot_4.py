"""부지 4 "잡화점" 생성기 — 영국 시골 마을 거리 상점 (2026-12-20 재설계: 부지를 꽉 채우고 길 쪽에 붙인 2층 + 다락).

  python -I blender/plots/plot_4.py           -> export/plots/plot_4/{old,new_A,plot,parts}.json
  python -I blender/plots/plot_4.py --dry     -> 숫자만 출력 (export 안 함)

순수 Python (bpy 불필요). 시드 고정. 로컬 좌표: 정면(길) = -y (배치 방향 facing 은 plot.json, 엔진이 돌린다).
색: recolor.py v6 4번 (진초록 가게 앞 + 기와) + 벽은 흰 회반죽 (2026-12-22 사용자 "화사하게"). 꽃밭.
폐허(old) = 재건 A 와 같은 블록 집합(종류·색·개수)을 무너뜨린 것 (자급). 색도 같고 폐허는 바랜 셰이더로만 다르다.
벽은 1칸 두께 회반죽 벽 (엇쌓기). 길막 잔해 없음.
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
W, D = 64, 48                    # 본채 바깥 치수 (칸) = 12.2 x 9.1 m, 2층 내밈 포함 64x49 = 부지의 70%. D 짝수
X0 = (FW - W) // 2
Y0 = 3                           # 1층 앞벽. 길가 보도 3칸 (길 쪽에 붙임). 2층은 1칸 앞으로 내밈 (Y0-1)
X1, Y1 = X0 + W - 1, Y0 + D - 1
WALL = 21                        # 벽 끝 단 (L0..L21 = 22단 = 5.0 m), 2층
PLINTH = 2                       # 돌 기초 L0..L1
FASCIA = (9, 10)                 # 가게 간판 띠 (진초록)
CORNICE = 11                     # 1층 위 돌림띠 (회색 한 줄)
DOOR = X0 + W // 2 - 2           # 가게 문 x (4칸)
AGING_SEED = 41
WALLC, ACC, ROOF, RIDGE, STONE, WOOD = 'white', 'bottle', 'red', 'tile_dark', 'gray', 'brown'  # recolor v6 부지 4
JETTY = 12                       # 내민 2층 받침 단 (2칸 깊이 보, 진초록)

OPT1 = [('1x6', 90), ('1x4', 90), ('1x3', 90), ('1x2', 90), ('1x6', 0), ('1x4', 0), ('1x3', 0), ('1x2', 0), ('1x1', 0)]
WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
CHOPT = [('2x4', 0), ('1x4', 0)]  # 굴뚝: 단마다 2x4 + 1x4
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

    def fill(s, cells, L, c, opts, mix=False, need_support=False):
        """cells 를 opts 블록으로 채운다. 1칸 벽은 윗단이 아랫단 이음매를 덮도록 단마다 시작을 엇갈린다.
        need_support: 아래 칸 받침이 하나도 없는 블록은 놓지 않는다."""
        rr = random.Random(L * 7919 + len(s.steps))
        for (x, y) in sorted(cells, key=lambda c: (c[1], c[0]) if L % 2 else (c[0], c[1])):
            if s.occ(x, y, L):
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big); o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                cs = b.cells()
                if not all(cc in cells and not s.occ(cc[0], cc[1], L) for cc in cs):
                    continue
                if need_support and L > 0 and not any(s.occ(cx, cy, L - 1) for cx, cy in cs):
                    continue
                s.put(t, x, y, L, rot, c); break


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def store(target=None):
    s = B()
    YU = Y0 - 1  # 2층 앞벽 (내민 2층)
    ring = {(x, y) for (x, y) in rect(X0, Y0, X1, Y1) if x in (X0, X1) or y in (Y0, Y1)}
    ring_u = {(x, y) for (x, y) in rect(X0, YU, X1, Y1) if x in (X0, X1) or y in (YU, Y1)}
    F = lambda xs: {(x, Y0) for x in xs}
    U = lambda xs: {(x, YU) for x in xs}
    Bk = lambda xs: {(x, Y1) for x in xs}
    S = lambda ys: {(x, y) for y in ys for x in (X0, X1)}
    # 가게 정면 (청록): 문 양쪽 진열창 [4, 2, 4] 두 묶음
    shop = [DOOR - 16, DOOR + 10]
    panes = [x for a in shop for x in list(range(a, a + 4)) + list(range(a + 6, a + 10))]
    front_zone = set(range(shop[0] - 3, shop[1] + 13))
    # 2층 창 5개 (4칸, 단 16..21), 청록 틀
    up = [X0 + 5, X0 + 17, DOOR, X1 - 20, X1 - 8]
    up_open = U([x for a in up for x in range(a, a + 4)])
    frame = U([x for a in up for x in (a - 1, a + 4)])
    # 옆·뒤 창
    s_ys = [Y0 + 6, Y1 - 9]
    side_open = S([y for a in s_ys for y in range(a, a + 4)])
    side_frame = S([y for a in s_ys for y in (a - 1, a + 4)])
    b_xs = [X0 + 8, X0 + 24, X1 - 11]
    back_open = Bk([x for a in b_xs for x in range(a, a + 4)])
    back_frame = Bk([x for a in b_xs for x in (a - 1, a + 4)])
    bdoor = Bk(range(X1 - 22, X1 - 18))
    cy = Y0 + D // 2 - 2
    chims = [rect(X0 - 3, cy, X0 - 1, cy + 3), rect(X1 + 1, cy, X1 + 3, cy + 3)]   # 양 박공 바깥 돌 굴뚝

    # --- L0: 돌 기초 (실내는 비움, 블록 수 안에서 크기를 키움) ---
    for ch in chims:
        s.fill(ch, 0, STONE, CHOPT)
    s.fill(ring, 0, STONE, OPT1)
    # --- 벽 L1..WALL ---
    for L in range(1, WALL + 1):
        cells = set(ring) if L < JETTY else set(ring_u)
        if L == JETTY:  # 내민 2층 받침 보: 2칸 깊이 (1층 앞벽 위 + 1칸 앞)
            s.fill(F(range(X0, X1 + 1)) | U(range(X0, X1 + 1)), L, ACC, [('2x6', 90), ('2x4', 90), ('2x3', 90), ('2x2', 0)])
            cells -= F(range(X0, X1 + 1))
        if 1 <= L <= 8:
            cells -= F(range(DOOR, DOOR + 4))            # 문
            cells -= bdoor
        if 3 <= L <= 8:
            cells -= F(panes)
        if 14 <= L <= 19:
            cells -= up_open
        if 3 <= L <= 8 or 14 <= L <= 19:
            cells -= side_open | back_open
        for ch in chims:
            s.fill(ch, L, STONE, CHOPT)
        # 상인방: 진열창 = 1x6 두 개 (기둥 2칸에 걸침), 창 = 1x6
        if L == 9:
            for a in shop:
                s.put('1x6', a - 1, Y0, L, 90, ACC); s.put('1x6', a + 5, Y0, L, 90, ACC)
            s.put('1x6', DOOR - 1, Y0, L, 90, ACC)
            for a in b_xs:
                s.put('1x6', a - 1, Y1, L, 90, WALLC)
            s.put('1x6', X1 - 23, Y1, L, 90, ACC)
            for a in s_ys:
                for x in (X0, X1):
                    s.put('1x6', x, a - 1, L, 0, WALLC)
        if L == 20:
            for a in up:
                s.put('1x6', a - 1, YU, L, 90, ACC)
            for a in b_xs:
                s.put('1x6', a - 1, Y1, L, 90, WALLC)
            for a in s_ys:
                for x in (X0, X1):
                    s.put('1x6', x, a - 1, L, 0, WALLC)
        if L < PLINTH:
            s.fill(cells, L, STONE, OPT1, mix=True); continue
        # 가게 정면: 단 2..11 청록 (창턱·기둥·간판 띠)
        if L <= FASCIA[1]:
            s.fill(F(front_zone) & cells, L, ACC, OPT1, mix=True)
        if L in (2, 13):  # 창턱
            sill = U([x for a in up for x in range(a - 1, a + 5)]) if L == 13 else set()
            s.fill(sill & cells, L, ACC, [('1x6', 90), ('1x4', 90), ('1x2', 90)])
        if 14 <= L <= 19:
            s.fill(frame & cells, L, ACC, [('1x1', 0)])
        if 3 <= L <= 8 or 14 <= L <= 19:
            s.fill((side_frame | back_frame) & cells, L, ACC, [('1x1', 0)])
        if 1 <= L <= 8:
            s.fill(Bk([X1 - 23, X1 - 18]) & cells, L, ACC, [('1x1', 0)])
        if L == CORNICE:
            s.fill(F(range(X0, X1 + 1)) & cells, L, STONE, OPT1)   # 1층 위 돌림띠 (회색 한 줄)
        # 모서리 돌 (회색 퀸 스톤: 단마다 길이를 바꿔 엇물림)
        q = {(X0, Y0 if L < JETTY else YU), (X1, Y0 if L < JETTY else YU), (X0, Y1), (X1, Y1)}
        s.fill(q & cells, L, STONE, [('1x1', 0)])
        s.fill(cells, L, WALLC, OPT1, mix=True)

    # --- 지붕: 슬레이트, 용마루 x 방향, 앞뒤 처마 1칸, 박공 1칸 내밈 ---
    L = WALL + 1; k = -1
    while True:
        yf = YU + k; yb = Y1 - 1 - k
        if yb - yf < 2:
            break
        rq = random.Random(L)
        for x in range(X0 - 1, X1 + 1, 2):
            for yy, rt in ((yf, 0), (yb, 180)):
                s.put('slope', x, yy, L, rt, ROOF if rq.random() > 0.12 else RIDGE)  # 기와 사이 묵은 기와 섞기
        for ch in chims:
            s.fill({(x, y) for (x, y) in ch if x not in (X0 - 1, X1 + 1)}, L, STONE, CHOPT)
        gab = {(x, y) for x in (X0, X1) for y in range(yf + 2, yb)}
        mid = (YU + Y1 + 1) // 2
        if WALL + 4 <= L <= WALL + 7:   # 다락 박공 창
            gab -= {(x, y) for (x, y) in gab if mid - 2 <= y <= mid + 1}
            s.fill({(x, y) for (x, y) in gab if y in (mid - 3, mid + 2)}, L, ACC, [('1x1', 0)])
        if L == WALL + 8:
            for x in (X0, X1):
                s.put('1x6', x, mid - 3, L, 0, ACC)
        s.fill(gab, L, WALLC, OPT1, mix=True)
        L += 1; k += 1
    s.fill(rect(X0 - 1, yf, X1 + 1, yb + 1), L, RIDGE, [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 90)])  # 용마루 (묵은 기와)
    ridge = L
    for LL in range(ridge, ridge + 4):
        for ch in chims:
            s.fill({(x, y) for (x, y) in ch if x not in (X0 - 1, X1 + 1)}, LL, STONE, CHOPT)
    for ch in chims:  # 굴뚝 갓 + 연통 (갈색 둥근 기둥 = 토기 연통)
        xs = sorted({x for x, _ in ch if x not in (X0 - 1, X1 + 1)})
        s.put('column', xs[0], cy + 1, ridge + 4, 0, 'red'); s.put('column', xs[-1], cy + 2, ridge + 4, 0, 'red')

    # --- 길가: 내민 진열창, 벤치, 화분, 문 앞 디딤돌 ---
    s.fill(rect(DOOR - 1, Y0 - 2, DOOR + 4, Y0 - 1), 0, STONE, [('2x6', 90), ('2x2', 0), ('1x2', 90)])
    # 내민 진열창 (bay window) 2개: 가게 창 앞으로 2칸, 진초록 틀, 작은 기와 지붕, 창 안에 물건
    goods = ['red', 'yellow', 'green', 'red', 'cream', 'yellow', 'green', 'red', 'yellow', 'green']
    for bi, a in enumerate(shop):
        bf = {(x, Y0 - 2) for x in range(a - 1, a + 11)}
        ends = {(a - 1, Y0 - 1), (a + 10, Y0 - 1)}
        inner = {(x, Y0 - 1) for x in range(a, a + 10)}
        for L in range(0, 11):
            if L <= 2:
                s.fill(bf | ends | inner, L, ACC, [('1x6', 90), ('1x4', 90), ('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
                continue
            cells = bf | ends
            if 3 <= L <= 8:
                cells -= {(x, Y0 - 2) for x in list(range(a, a + 4)) + list(range(a + 6, a + 10))}
            if L == 9:
                s.put('1x6', a - 1, Y0 - 2, L, 90, ACC); s.put('1x6', a + 5, Y0 - 2, L, 90, ACC)
            s.fill(cells, L, ACC, [('1x2', 0), ('1x6', 90), ('1x4', 90), ('1x2', 90), ('1x1', 0)])
        r3 = random.Random(bi)
        for x in range(a, a + 10):
            s.put('1x1', x, Y0 - 1, 3, 0, r3.choice(goods))
        for x in range(a - 1, a + 10, 2):
            s.put('slope', x, Y0 - 2, 11, 0, ROOF)
    for bx in (X0 + 1, X1 - 6):   # 벤치
        for px in (bx, bx + 5):
            s.put('1x1', px, Y0 - 2, 0, 0, WOOD)
        s.put('1x6', bx, Y0 - 2, 1, 90, WOOD)
    for px in (DOOR - 3, DOOR + 6):  # 문 옆 화분 (청록 통 + 잎 + 꽃)
        s.put('2x2', px, Y0 - 2, 0, 0, ACC); s.put('2x2', px, Y0 - 2, 1, 0, 'green')
        s.put('1x1', px, Y0 - 2, 2, 0, 'red'); s.put('1x1', px + 1, Y0 - 1, 2, 0, 'yellow')

    # --- 꽃밭 (2026-12-22 사용자 "화사했으면"): 진초록 화단 틀 + 꽃(잎 섞음). 헛간 대신 ---
    FLOWERS = ['red', 'pink', 'yellow', 'white', 'butter', 'barn_red', 'pink', 'white']
    r = random.Random(4)
    beds = []
    for a in shop:                                     # 내민 진열창 앞 (길 쪽)
        beds += [(x, 0) for x in range(a - 1, a + 11)]
    beds += [(x, y) for x in (1, 2) for y in range(Y0, cy - 1)]            # 왼쪽 벽 옆 (굴뚝 앞)
    beds += [(x, y) for x in (FW - 3, FW - 2) for y in range(Y0, cy - 1)]  # 오른쪽 벽 옆
    beds += [(x, y) for x in range(X0 + 2, X1 - 1) for y in (Y1 + 2, Y1 + 3)]  # 뒷벽 아래
    beds = [c for c in beds if not s.occ(c[0], c[1], 0)]
    bedset = set(beds)
    s.fill(bedset, 0, ACC, [('1x6', 90), ('1x6', 0), ('1x4', 90), ('1x4', 0), ('1x2', 90), ('1x2', 0), ('1x1', 0)])
    tops = [c for c in beds if s.occ(c[0], c[1], 0)]
    r.shuffle(tops)
    if target:
        for (x, y) in tops:                            # 꽃 개수로 총 블록 수를 맞춘다
            if len(s.steps) >= target:
                break
            s.put('1x1', x, y, 1, 0, r.choice(FLOWERS) if r.random() < 0.72 else 'green')
        while len(s.steps) > target:
            gb = [b for b in s.steps if b.type == '1x1' and b.layer == 1 and (b.pos[0], b.pos[1]) in bedset]
            if not gb:
                raise SystemExit(f'target too small: {len(s.steps)}')
            v = gb[-1]; s.g.remove(v.id); s.steps.remove(v)
        if len(s.steps) < target:
            raise SystemExit(f'target too big: {len(s.steps)}')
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
    """떨어진 블록을 원래 자리 바로 아래 빈 바닥(실내 포함)에 무더기로 쌓는다 (무너진 곳 아래에 더미가 생기게).
    놓지 못한 블록 목록을 돌려준다."""
    inside = lambda x, y: X0 <= x <= X1 and Y0 <= y <= Y1
    failed = []
    for b in sorted(blocks, key=lambda b: orig[b.id].layer):
        ox = sum(c[0] for c in orig[b.id].cells()) / len(orig[b.id].cells())
        oy = sum(c[1] for c in orig[b.id].cells()) / len(orig[b.id].cells())
        # 바로 아래로 떨어진다: 지붕·위층 블록은 빈 실내 바닥에, 벽 블록은 벽 앞뒤에 쌓인다
        done = False
        spread = 1.5
        for _ in range(400):
            px = int(round(ox + rnd.gauss(0, spread))); py = int(round(oy + rnd.gauss(0, spread)))
            spread = min(spread * 1.01, 9)
            rot = rnd.choice((0, 90, 180, 270))
            for L in range(0, max_layer + 1):
                nb = Block(b.id, b.type, b.color, (px, py, L), rot)
                cells = nb.cells()
                if not all(0 <= x < FW and 0 <= y < FD for x, y in cells):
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
    # 1) 오른쪽 굴뚝 윗부분 붕괴, 왼쪽 굴뚝은 꼭대기만
    remove_where(g, lambda b: b.pos[0] > X1 and b.pos[1] <= Y1 and b.layer >= WALL - 6)
    remove_where(g, lambda b: b.pos[0] < X0 - 1 and b.layer >= ridge + 1)
    # 2) 용마루 왼쪽이 내려앉음: 왼쪽 용마루 부근이 들쭉날쭉 꺼짐
    remove_where(g, lambda b: X0 - 1 <= b.pos[0] < X0 + W * 0.45 and b.pos[1] >= Y0 - 2 and
                 b.layer >= ridge - 3 - 5 * (1 - abs(b.pos[0] - (X0 + W * 0.22)) / (W * 0.23)) + rnd.uniform(-1.5, 1.5))
    # 3) 오른쪽 앞 모서리 계단식 붕괴 (2층 내밈 + 1층 위쪽까지): 모서리에서 단 5 까지, 멀어질수록 덜 깎임
    def corner_cut(b):
        dist = min(abs(c[0] - X1) + abs(c[1] - Y0) for c in b.cells())
        return dist < 56 and b.pos[0] <= X1 + 1 and b.layer >= 5 + dist * 0.55 + rnd.uniform(-1, 1)
    remove_where(g, corner_cut)
    # 4) 화단의 꽃·잎은 반쯤 쓰러져 흩어짐
    remove_where(g, lambda b: b.layer == 1 and b.type == '1x1' and (b.pos[0] < X0 or b.pos[0] > X1 or b.pos[1] < 1 or b.pos[1] > Y1) and rnd.random() < 0.6)
    # 5) aging: 지붕 구멍 + 흩어진 빈 자리 (모서리 붕괴는 위에서 했음)
    p = aging.AgingParams(seed=AGING_SEED, fallen_ratio=1.0)
    p.collapse_corners = 0
    p.roof_holes = 3
    p.roof_hole_r = 4.6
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
    plist = parts_lib.split(old.blocks.values(), (X0, Y0 - 1, X1, Y1), WALL, ())
    # 용마루가 x 방향이라 박공은 양 옆 (parts.py 는 y 방향 용마루 기준): 지붕 위 박공벽 블록을 옮긴다
    gl = {"id": "gable_l", "name": "왼쪽 박공", "sp": 1, "blocks": []}
    gr = {"id": "gable_r", "name": "오른쪽 박공", "sp": 1, "blocks": []}
    for pt in plist:
        if pt["id"] in ("roof_l", "roof_r", "gable_f", "gable_b"):
            keep = []
            for i in pt["blocks"]:
                b = old.blocks[i]
                xs = [c[0] for c in b.cells()]
                if b.layer > WALL and not b.type.startswith("slope") and (max(xs) <= X0 or min(xs) >= X1) and Y0 - 1 <= b.pos[1] <= Y1:
                    (gl if max(xs) <= X0 else gr)["blocks"].append(i)
                else:
                    keep.append(i)
            pt["blocks"] = keep
    ch = {"id": "chimney", "name": "굴뚝", "sp": 1, "blocks": []}   # 박공 바깥 굴뚝 (서 있는 것만)
    cy0 = (Y0 + D // 2 - 2)
    for pt in plist:
        if pt["id"] in ("fence", "yard"):
            keep = []
            for i in pt["blocks"]:
                b = old.blocks[i]
                xs = [c[0] for c in b.cells()]
                standing = b.layer > 0 and cy0 <= b.pos[1] <= cy0 + 3 and (max(xs) < X0 or min(xs) > X1) and b.type in ("2x4", "1x4", "column")
                (ch["blocks"] if standing or (b.layer == 0 and b.color == STONE and b.type in ("2x4", "1x4") and cy0 <= b.pos[1] <= cy0 + 3 and (max(xs) < X0 or min(xs) > X1)) else keep).append(i)
            pt["blocks"] = keep
    plist = [pt for pt in plist if pt["blocks"]]
    plist[2:2] = [g for g in (gl, gr, ch) if g["blocks"]]
    for pt in plist:
        pt["blocks"].sort()
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))


if __name__ == "__main__":
    main()
