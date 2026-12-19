"""부지 5 "물레방앗간" 생성기 (CLAUDE.md 5장 데이터: old / new_A / parts, plot.json 공급 필드).

  python -I blender/plots/plot_5.py            -> export/plots/plot_5/{old,new_A,parts}.json + plot.json 갱신
  python -I blender/plots/plot_5.py --dry      -> 쓰지 않고 블록 수·색 배분만 출력

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
폐허(old) = 재건 A 와 똑같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17).

부지 로컬 격자 64x56 칸. 정면(문) = -y (월드 동쪽). +x = 월드 북쪽 = 강 쪽 -> 물레바퀴·방수로가 이쪽.
  본채: 돌 1층(회색) + 목조 2층(갈색, 흰 모서리·창틀) + 빨간 박공지붕 (용마루 = y 방향, 박공이 정면)
  물레바퀴: 본채 북쪽 벽 옆, 바퀴 면 = y-z, 굴대 = x. 위로 물이 떨어지는 상사식(overshot).
  나무 수로: 바퀴 꼭대기에서 뒤(+y)로, 돌 교각 + 큰 아치 위.
  돌 방수로: 바퀴 밑에서 북쪽 부지 끝(강 쪽)까지. 물은 블록이 아니다 (엔진 물 표면).
  남쪽(-x) 곳간: 외쪽 지붕 창고.  앞마당: 자갈길, 꽃밭, 곡식 자루, 맷돌, 울타리.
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
import parts as parts_lib  # noqa: E402

PLOT = 5
TARGET = 3404                    # CLAUDE.md 3장 곡선의 부지 5 값
FW, FD = 64, 56                  # 부지 격자 (plot.json footprint)
X0, Y0, W, D = 11, 12, 34, 30    # 본채 바깥 치수 (D 짝수: 지붕 경사가 2칸씩)
X1, Y1 = X0 + W - 1, Y0 + D - 1
STONE = 7                        # 돌 1층 단수 (1..7)
WALL = 16                        # 처마 단 (목조 2층 8..14)
DOOR_W = 6
# 물레바퀴 (부지 칸 단위)
WX0 = X1 + 3                     # 바퀴 바깥 판 x (안쪽 판 = WX0+3)
WYC = Y0 + D / 2 + 1.0           # 바퀴 중심 y (칸 경계 실수)
HUB_L = 9                        # 굴대 단
R_OUT, R_IN = 10.4, 8.2           # 테 바깥·안 반지름 (칸)
CELL_PER_LAYER = 0.228 / 0.19    # 1단 = 1.2칸
AGING_SEED = 55

# 목조 벽: 세로 판자 느낌이 나게 1칸 폭 판 위주
BOPT = [('1x3', 0), ('1x3', 90), ('1x4', 0), ('1x4', 90), ('1x2', 0), ('1x2', 90), ('2x3', 0), ('2x3', 90), ('1x1', 0)]
WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
# 돌벽: 작은 돌 위주로 쌓아 석축처럼 보이게
SOPT = [('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x3', 0), ('1x3', 90), ('2x4', 0), ('2x4', 90),
        ('1x2', 0), ('1x2', 90), ('1x1', 0)]


class B:
    def __init__(s):
        s.g = Grid(); s.steps = []

    def put(s, t, x, y, L, rot, c):
        b = Block(len(s.steps), t, c, (x, y, L), rot); s.g.place(b); s.steps.append(b); return b

    def occ(s, x, y, L):
        return (x, y, L) in s.g.occ

    def can(s, t, x, y, L, rot, need_support=True):
        b = Block(-1, t, 'gray', (x, y, L), rot)
        if any(not (0 <= cx < FW and 0 <= cy < FD) or s.occ(cx, cy, L) for cx, cy in b.cells()):
            return False
        return not need_support or s.supported(b)

    def supported(s, b):
        if b.layer == 0:
            return True
        for x, y in b.bottom_contact():
            o = s.g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in s.g.blocks[o].top_contact():
                return True
        return False

    def fill(s, cells, L, c, opts, mix=False, seed=0):
        """plot_1 과 같은 채우기: 칸 순서대로 맞는 블록 중 하나 (mix = 큰 블록을 섞어 줄눈이 엇갈리게).
        받침 없는 블록은 놓지 않는다 (아래로만 내려가는 받침 경로, structure.py 3)."""
        rr = random.Random(L * 7919 + len(s.steps) + seed)
        for (x, y) in sorted(cells):
            if s.occ(x, y, L):
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big); o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells and not s.occ(cc[0], cc[1], L) for cc in b.cells()) and s.supported(b):
                    s.put(t, x, y, L, rot, c); break

    def run(s, xs, ys, L, c, along='y', lens=(6, 4, 3, 2, 1)):
        """1칸 두께 줄(x 하나, y 구간)을 받침이 닿는 블록으로 나눠 채운다 (DP, 블록 수 최소)."""
        cells = [(x, y) for x in xs for y in ys] if along == 'y' else [(x, y) for y in ys for x in xs]
        line = [p for p in cells if not s.occ(p[0], p[1], L)]
        n = len(line)
        sup = [L == 0 or (p[0], p[1], L - 1) in s.g.occ and (p[0], p[1]) in
               s.g.blocks[s.g.occ[(p[0], p[1], L - 1)]].top_contact() for p in line]
        best = [None] * (n + 1); best[n] = (0, None)
        for i in range(n - 1, -1, -1):
            for k in lens:
                if i + k > n:
                    continue
                seg = line[i:i + k]
                if any(abs(seg[j][0] - seg[j - 1][0]) + abs(seg[j][1] - seg[j - 1][1]) != 1 for j in range(1, k)):
                    continue
                if not any(sup[i:i + k]) or best[i + k] is None:
                    continue
                cost = best[i + k][0] + 1
                if best[i] is None or cost < best[i][0]:
                    best[i] = (cost, k)
            skip = (best[i + 1][0] + 100, 0) if best[i + 1] else None  # 받침 없는 칸은 비워 둔다 (비싸게)
            if best[i] is None or (skip and skip[0] < best[i][0]):
                best[i] = skip
        i = 0
        while i < n and best[i] is not None:
            k = best[i][1]
            if k == 0:
                i += 1; continue
            (x, y) = line[i]
            t = f"1x{k}"
            rot = 0 if along == 'y' else 90
            if along == 'x':
                x = min(p[0] for p in line[i:i + k])
            s.put(t, x, y, L, rot, c)
            i += k


# ----------------------------------------------------------------------------------------------
def house(s):
    ring = {(x, y) for x in range(X0, X1 + 1) for y in range(Y0, Y1 + 1)
            if x < X0 + 2 or x > X1 - 2 or y < Y0 + 2 or y > Y1 - 2}
    corners = {(x, y) for (x, y) in ring if (x < X0 + 2 or x > X1 - 2) and (y < Y0 + 2 or y > Y1 - 2)}
    dx = X0 + W // 2 - DOOR_W // 2
    front = lambda xs: {(x, y) for x in xs for y in (Y0, Y0 + 1)}
    # 돌 1층 창 (옆벽 작은 창 2개씩, 정면 문 양옆 1개씩)
    s_wins = [{(x, y) for x in (X0, X0 + 1) for y in range(Y0 + 6, Y0 + 9)},
              {(x, y) for x in (X0, X0 + 1) for y in range(Y1 - 8, Y1 - 5)},
              front(range(X0 + 4, X0 + 7)), front(range(X1 - 6, X1 - 3))]
    # 목조 2층 창 (정면 2, 옆 2씩, 뒤 2)
    t_wins = [front(range(X0 + 4, X0 + 8)), front(range(X1 - 7, X1 - 3)),
              {(x, y) for x in (X0, X0 + 1) for y in range(Y0 + 5, Y0 + 9)},
              {(x, y) for x in (X0, X0 + 1) for y in range(Y1 - 8, Y1 - 4)},
              {(x, y) for x in (X1 - 1, X1) for y in range(Y0 + 5, Y0 + 9)},
              {(x, y) for x in (X1 - 1, X1) for y in range(Y1 - 8, Y1 - 4)}]
    s.fill(ring, 0, 'gray', SOPT, mix=True)
    for L in range(1, WALL + 1):
        cells = set(ring)
        if L <= 5:  # 문: 4단 직사각 + 5단 아치 어깨
            cells -= front(range(dx, dx + DOOR_W)) if L <= 4 else front(range(dx + 1, dx + DOOR_W - 1))
        if 2 <= L <= 4:
            for w in s_wins:
                cells -= w
        if 10 <= L <= 12:
            for w in t_wins:
                cells -= w
        if L <= STONE:
            s.fill(corners & cells, L, 'gray', [('2x2', 0)])
            if L == 6:  # 문 위 돌 아치: 흰 큰 아치 대신 회색 1x6 아치를 두 겹
                for y in (Y0, Y0 + 1):
                    if s.can('arch6', dx, y, L, 90):
                        s.put('arch6', dx, y, L, 90, 'gray')
            if L == 5:  # 창 위 인방
                s.fill({c for w in s_wins for c in w} & cells, L, 'gray', [('1x4', 90), ('1x4', 0), ('1x3', 90), ('1x3', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
            s.fill(cells, L, 'gray', SOPT, mix=True)
        else:
            s.fill(corners & cells, L, 'white', [('2x2', 0)])
            if L == STONE + 1:  # 2층 바닥 띠 (흰 보)
                s.fill(cells, L, 'white', [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
                continue
            if L in (9, 13):  # 창 아래 틀·위 인방 (흰)
                frame = set()
                for w in t_wins:
                    xs = [x for x, _ in w]; ys = [y for _, y in w]
                    frame |= {(x, y) for (x, y) in ring if min(xs) - 1 <= x <= max(xs) + 1 and min(ys) - 1 <= y <= max(ys) + 1}
                s.fill(frame & cells, L, 'white', [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
            if 10 <= L <= 12:  # 창 옆 세로 틀 (흰 기둥)
                fr = set()
                for w in t_wins:
                    xs = [x for x, _ in w]; ys = [y for _, y in w]
                    if len(set(ys)) == 2:
                        fr |= {(x, y) for x in (min(xs) - 1, max(xs) + 1) for y in ys}
                    else:
                        fr |= {(x, y) for x in xs for y in (min(ys) - 1, max(ys) + 1)}
                s.fill(fr & cells, L, 'white', [('1x2', 0), ('1x2', 90), ('1x1', 0)])
            s.fill(cells, L, 'brown', BOPT, mix=True)
    # 지붕: 용마루 y 방향, x 로 1칸/단 경사 (plot_1 과 같은 방식)
    L = WALL + 1; k = 0
    while True:
        xl = X0 - 1 + k; xr = X1 - k  # 처마가 벽 밖으로 1칸 나온다
        if xr - xl < 3:
            break
        rq = random.Random(L)
        for y in range(Y0 - 1, Y1 + 2, 2):  # 앞뒤로도 1칸씩 나온 처마
            for xx, rt in ((xl, 270), (xr - 1, 90)):
                if rq.random() < 0.35:
                    for yy in (y, y + 1):
                        if s.can('slope12', xx + (1 if rt == 270 else 0) - (0 if rt == 270 else 0), yy, L, rt):
                            pass
                if s.can('slope', xx, y, L, rt):
                    s.put('slope', xx, y, L, rt, 'red')
        gab = {(x, y) for x in range(xl + 2, xr - 1) for y in (Y0, Y0 + 1, Y1 - 1, Y1)}
        loft = {(x, y) for x in range(X0 + W // 2 - 2, X0 + W // 2 + 2) for y in (Y0, Y0 + 1)}
        if WALL + 3 <= L <= WALL + 5:
            gab -= loft
        if WALL + 2 <= L <= WALL + 6:  # 다락 문 흰 틀
            s.fill({(x, y) for x in (X0 + W // 2 - 3, X0 + W // 2 + 2) for y in (Y0, Y0 + 1)} & gab, L, 'white', [('1x2', 0)])
        if L in (WALL + 2, WALL + 6):
            s.fill(gab & {(x, y) for x in range(X0 + W // 2 - 3, X0 + W // 2 + 3) for y in (Y0, Y0 + 1)}, L, 'white', [('2x6', 90), ('2x4', 90), ('1x2', 0)])
        s.fill(gab, L, 'brown', BOPT, mix=True)
        L += 1; k += 1
    s.fill({(x, y) for x in range(xl, xr + 1) for y in range(Y0 - 1, Y1 + 2)}, L, 'brown', [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)])
    return dx


def lean_to(s):
    """남쪽(-x) 외쪽 지붕 곳간: 돌벽 6단, 지붕은 본채 벽 쪽이 높다."""
    ax0, ax1, ay0, ay1 = 1, X0 - 1, Y0 + 4, Y1 - 4
    walls = {(x, y) for x in range(ax0, ax1 + 1) for y in range(ay0, ay1 + 1)
             if x < ax0 + 2 or y < ay0 + 2 or y > ay1 - 1}
    door = {(x, y) for x in range(ax0 + 3, ax1 - 1 + 1) for y in (ay0, ay0 + 1)}
    for L in range(0, 7):
        cells = walls - (door if 1 <= L <= 4 else set())
        s.fill(cells, L, 'gray', SOPT, mix=True, seed=3)
    for k in range(0, ax1 - ax0):
        L = 7 + k
        xl = ax0 - 1 + k
        if xl + 1 > ax1:
            break
        for y in range(ay0 - 1, ay1 + 2, 2):
            if s.can('slope', xl, y, L, 270):
                s.put('slope', xl, y, L, 270, 'red')
        s.fill({(x, y) for x in range(xl + 2, ax1 + 1) for y in (ay0, ay0 + 1, ay1 - 1, ay1)}, L, 'gray', SOPT, mix=True, seed=4)


def wheel_cells():
    """바퀴 판(1칸 두께) 칸: 테 + 바퀴살 8개 + 통. (y, L) 집합."""
    cz = (HUB_L + 0.5) * CELL_PER_LAYER
    out = set()
    for L in range(0, 20):
        z = (L + 0.5) * CELL_PER_LAYER - cz
        for y in range(FD):
            dy = y + 0.5 - WYC
            r = math.hypot(dy, z)
            if R_IN <= r <= R_OUT:
                out.add((y, L)); continue
            if r < 1.6:
                out.add((y, L)); continue
            if r < R_IN + 0.5:
                a = math.atan2(z, dy)
                for k in range(8):
                    sa = k * math.pi / 4
                    d = abs(-math.sin(sa) * dy + math.cos(sa) * z)  # 바퀴살 직선까지 거리
                    if d < 0.85 and (math.cos(sa) * dy + math.sin(sa) * z) > 0:
                        out.add((y, L)); break
    return out


def wheel(s):
    """물레바퀴 + 돌 방수로 + 나무 수로."""
    xa, xb = WX0, WX0 + 3
    # 돌 방수로 바닥 (바퀴 밑 ~ 북쪽 부지 끝) + 옆 둑
    race = {(x, y) for x in range(X1 + 1, FW) for y in range(int(WYC) - 6, int(WYC) + 6)}
    s.fill(race, 0, 'gray', SOPT, mix=True, seed=7)
    bank = {(x, y) for x in range(X1 + 1, FW) for y in (int(WYC) - 7, int(WYC) - 8, int(WYC) + 6, int(WYC) + 7)}
    bank |= {(x, y) for x in (FW - 1, FW - 2) for y in []}
    for L in (0, 1):
        s.fill(bank, L, 'gray', SOPT, mix=True, seed=8)
    wc = wheel_cells()
    lmax = max(L for _, L in wc)
    # 물받이 판 (흰 1x4, x 로 두 판을 잇는다): 테 가운데 반지름, 16개
    cz = (HUB_L + 0.5) * CELL_PER_LAYER
    paddles = set()
    for k in range(16):
        a = k * 2 * math.pi / 16 + 0.1
        y = int(math.floor(WYC + (R_IN + R_OUT) / 2 * math.cos(a)))
        L = int(round((cz + (R_IN + R_OUT) / 2 * math.sin(a)) / CELL_PER_LAYER - 0.5))
        paddles.add((y, L))
    for L in range(1, lmax + 1):
        for (y, LL) in sorted(paddles):
            if LL == L and (y, L) in wc and s.can('1x4', xa, y, L, 90):
                s.put('1x4', xa, y, L, 90, 'white')
        ys = sorted(y for (y, LL) in wc if LL == L)
        # 판 두 장 (y 연속 구간마다 DP)
        for x in (xa, xb):
            runs, cur = [], []
            for y in ys:
                if cur and y != cur[-1] + 1:
                    runs.append(cur); cur = []
                cur.append(y)
            if cur:
                runs.append(cur)
            for r in runs:
                s.run([x], r, L, 'brown')
        if L == HUB_L:  # 굴대: 벽에서 바퀴까지 (회색 쇠/돌 대신 흰색 1x6)
            yc = int(math.floor(WYC))
            if s.can('1x6', X1 + 1, yc, L, 90):
                s.put('1x6', X1 + 1, yc, L, 90, 'white')
    # 나무 수로: 바퀴 꼭대기 바로 위 단, 뒤(+y)로 부지 끝까지. 돌 교각 + 큰 아치
    LF = lmax + 1
    yb = int(WYC) + int(R_OUT) + 2
    piers = list(range(yb, FD - 1, 6))
    for py in piers:
        for L in range(0, LF - 1):
            s.fill({(x, y) for x in range(xa, xb + 1) for y in (py, py + 1)}, L, 'gray',
                   [('2x4', 90), ('2x2', 0), ('1x4', 90), ('1x2', 0), ('1x1', 0)], seed=py)
    for a, b in zip(piers, piers[1:]):
        for x in range(xa, xb + 1):
            if b - a == 6 and s.can('arch6', x, a + 1, LF - 1, 0):
                s.put('arch6', x, a + 1, LF - 1, 0, 'gray')
            else:
                s.run([x], range(a + 2, b), LF - 1, 'gray')
    ys0 = int(math.floor(WYC)) - 1
    for x in range(xa, xb + 1):
        s.run([x], range(ys0, FD), LF, 'brown')
    for x in (xa, xb):
        s.run([x], range(ys0, FD), LF + 1, 'brown')
    return LF


def yard(s, dx):
    r = random.Random(5)
    # 정문 자갈길 (부지 앞 끝 ~ 문)
    s.fill({(x, y) for x in range(dx - 1, dx + DOOR_W + 1) for y in range(0, Y0)}, 0, 'gray',
           [('2x3', 0), ('2x2', 0), ('1x3', 90), ('1x2', 0), ('1x1', 0)], mix=True, seed=9)
    # 곳간 앞 길
    s.fill({(x, y) for x in range(4, 9) for y in range(2, Y0 + 4)}, 0, 'gray',
           [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)], mix=True, seed=10)
    # 울타리: 정면 부지 끝, 흰 기둥 2단 + 갈색 가로대
    for x in list(range(1, dx - 3, 6)) + list(range(dx + DOOR_W + 3, X1 + 1, 6)):
        if all(s.can('column', x, 1, L, 0, need_support=(L > 0)) for L in (0,)):
            s.put('column', x, 1, 0, 0, 'white'); s.put('column', x, 1, 1, 0, 'white')
            if x + 5 < dx - 1 or x > dx + DOOR_W:
                if s.can('1x6', x, 1, 2, 90):
                    s.put('1x6', x, 1, 2, 90, 'brown')
                else:
                    s.put('1x1', x, 1, 2, 0, 'brown')
            else:
                s.put('1x1', x, 1, 2, 0, 'brown')
    # 꽃밭: 정면 벽 앞 (문 양옆), 초록 덤불 2x2 + 노랑·빨강 꽃
    beds = [(X0 + 1, dx - 2), (dx + DOOR_W + 2, X1)]
    for a, b in beds:
        for x in range(a, b, 2):
            if s.can('2x2', x, Y0 - 3, 0, 0):
                s.put('2x2', x, Y0 - 3, 0, 0, 'green')
        for x in range(a, b):
            if r.random() < 0.55:
                c = 'yellow' if r.random() < 0.6 else 'red'
                if s.can('1x1', x, Y0 - 3 + r.randint(0, 1), 1, 0):
                    s.put('1x1', x, Y0 - 3 + r.randint(0, 1) * 0, 1, 0, c) if s.can('1x1', x, Y0 - 3, 1, 0) else None
    # 곡식 자루 (흰·노랑 2x3) 무더기: 곳간 문 앞, 정문 오른쪽
    for (x, y, L, c) in [(2, Y0 - 1, 0, 'white'), (2, Y0 - 4, 0, 'yellow'), (2, Y0 - 2, 1, 'white'),
                         (dx + DOOR_W + 2, Y0 - 6, 0, 'yellow'), (dx + DOOR_W + 5, Y0 - 6, 0, 'white'),
                         (dx + DOOR_W + 3, Y0 - 6, 1, 'yellow')]:
        if s.can('2x3', x, y, L, 90):
            s.put('2x3', x, y, L, 90, c)
    # 맷돌 (둥근 돌판 두 장): 정문 왼쪽 앞마당
    mx, my = dx - 9, 3
    disc = {(x, y) for x in range(mx, mx + 6) for y in range(my, my + 6)
            if (x - mx - 2.5) ** 2 + (y - my - 2.5) ** 2 <= 3.2 ** 2}
    s.fill(disc, 0, 'gray', [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)])
    s.fill({c for c in disc if (c[0] - mx - 2.5) ** 2 + (c[1] - my - 2.5) ** 2 <= 2.2 ** 2}, 1, 'gray',
           [('2x2', 0), ('1x2', 0), ('1x1', 0)])
    # 장작더미 (갈색 1x4 눕힌 단): 뒷벽 옆
    for L in range(3):
        for x in range(X0 + 2, X0 + 12, 1):
            if s.can('1x4', x, Y1 + 2, L, 0):
                s.put('1x4', x, Y1 + 2, L, 0, 'brown')


def stone_wall(s):
    """부지 가장자리 낮은 돌담 (뒤·남쪽 3단, 정면은 울타리). 방수로·수로 교각 자리는 비운다."""
    cells = {(x, y) for x in (0,) for y in range(3, FD)} | {(x, y) for x in range(0, X1 + 2) for y in (FD - 1,)}
    cells = {c for c in cells if not s.occ(c[0], c[1], 0)}
    for L in range(3):
        s.fill(cells, L, 'gray', [('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x4', 0), ('1x4', 90), ('1x1', 0)], mix=True, seed=20 + L)


def grass_zones(s):
    """풀·꽃 칸 후보 (총 블록 수 맞추기용 1x1)."""
    zones = [(x, y) for x in range(0, FW) for y in range(0, FD)
             if not s.occ(x, y, 0) and (y < Y0 - 1 or x < X0 - 1 or y > Y1 + 4 or x > FW - 4)]
    return zones


def build(fill_to=TARGET):
    random.seed(0)
    s = B()
    dx = house(s)
    lean_to(s)
    LF = wheel(s)
    yard(s, dx)
    stone_wall(s)
    r = random.Random(12)
    free = grass_zones(s)
    r.shuffle(free)
    n_struct = len(s.steps)
    while len(s.steps) < fill_to and free:
        x, y = free.pop()
        c = 'green' if r.random() < 0.8 else 'yellow'
        s.put('1x1', x, y, 0, 0, c)
    return s, n_struct, LF


def report(steps):
    c = Counter(b.color for b in steps)
    t = Counter(b.type for b in steps)
    top = max(b.layer for b in steps)
    print(f"블록 {len(steps)}  최고 단 {top} ({(top + 1) * 0.228:.1f} m)")
    print("색:", dict(c.most_common()))
    print("종류:", dict(t.most_common()))


# ----------------------------------------------------------------------------------------------
def _rests(g, b):
    if b.layer == 0:
        return True
    for x, y in b.bottom_contact():
        o = g.occ.get((x, y, b.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_hanging(g):
    """받침을 잃은 블록을 뺀다 (실제라면 떨어졌을 것). 빠진 블록 목록."""
    out = []
    while True:
        hang = [i for i, b in g.blocks.items() if not _rests(g, b)]
        if not hang:
            return out
        for i in hang:
            out.append(g.remove(i))


def place_in(g, blocks, region, rnd, max_layer=3):
    """블록들을 region 칸 위에 떨어진 채로 놓는다 (같은 id·종류·색). 못 놓은 것 목록."""
    region = sorted(region)
    failed = []
    for b in blocks:
        done = False
        for L in range(0, max_layer + 1):
            for _ in range(150):
                mx, my = rnd.choice(region)
                nb = Block(b.id, b.type, b.color, (mx, my, L), rnd.choice((0, 90, 180, 270)))
                cells = nb.cells()
                if not all(0 <= x < FW and 0 <= y < FD for x, y in cells):
                    continue
                if any((x, y, L) in g.occ for x, y in cells) or not _rests(g, nb):
                    continue
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def ruin(new_steps):
    """폐허 = 재건 A 블록 집합을 무너뜨린 것. 블록은 사라지지 않고 자리만 바뀐다."""
    g = Grid()
    for b in new_steps:
        g.place(Block(b.id, b.type, b.color, b.pos, b.rot))
    orig = {b.id: b for b in new_steps}
    rnd = random.Random(AGING_SEED)
    xa, xb = WX0, WX0 + 3
    cz = (HUB_L + 0.5) * CELL_PER_LAYER
    wheel_pieces, flume_pieces = [], []

    # 1) 물레바퀴: 앞쪽 위 1/3 (테·살·물받이) 부서짐
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if not all(xa <= x <= xb for x, _ in b.cells()) or b.layer == 0:
            continue
        ys = [y for _, y in b.cells()]
        dy = sum(ys) / len(ys) + 0.5 - WYC
        dz = (b.layer + 0.5) * CELL_PER_LAYER - cz
        a = math.degrees(math.atan2(dz, dy)) % 360
        if 95 <= a <= 235 and math.hypot(dy, dz) > 2.5:
            wheel_pieces.append(g.remove(b.id))
    # 2) 수로: 가운데 교각 하나 무너짐 -> 그 위 아치·수로 판이 떨어진다
    yb = int(WYC) + int(R_OUT) + 2
    piers = list(range(yb, FD - 1, 6))
    mid = piers[len(piers) // 2]
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if all(xa <= x <= xb and mid <= y <= mid + 1 for x, y in b.cells()) and b.layer >= 2:
            flume_pieces.append(g.remove(b.id))
    flume_pieces += drop_hanging(g)
    # 3) 본채: 무너진 북동(정면 오른쪽) 모서리, 지붕 구멍, 흩어진 빈 자리
    p = aging.AgingParams(seed=AGING_SEED, fallen_ratio=0.0)
    p.collapse_corners = 1
    p.collapse_depth = 14
    p.roof_holes = 3
    p.roof_hole_r = 4.0
    p.holes = 0.05
    removed = aging.ruin(g, p, (X0, Y0, X1, Y1), (FW, FD))
    removed += drop_hanging(g)
    # 4) 떨어진 블록: 바퀴·수로 조각은 방수로와 수로 밑, 나머지는 집 둘레 마당
    race = {(x, y) for x in range(X1 + 1, FW) for y in range(int(WYC) - 8, int(WYC) + 8)}
    under = {(x, y) for x in range(X1 + 1, FW) for y in range(mid - 6, mid + 8)}
    near = {(x, y) for x in range(0, FW) for y in range(0, FD)
            if not (X0 <= x <= X1 and Y0 <= y <= Y1)
            and min(abs(x - X0), abs(x - X1), abs(y - Y0), abs(y - Y1)) <= 7}
    fail = place_in(g, wheel_pieces, race, rnd, 3)
    fail += place_in(g, flume_pieces, under | race, rnd, 3)
    ids = {b.id for b in g.blocks.values()}
    rest = [orig[i] for i in orig if i not in ids and orig[i] not in fail]
    fail = place_in(g, fail + rest, near, rnd, 4)
    if fail:
        fail = aging.place_fallen(g, fail, (X0, Y0, X1, Y1), (FW, FD), rnd, max_layer=6)
    if fail:
        raise SystemExit(f"떨어진 블록 {len(fail)}개를 놓을 자리가 없다")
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
    return h, len(wheel_pieces), len(flume_pieces), len(removed)


if __name__ == "__main__":
    s, n_struct, LF = build()
    print(f"구조물 {n_struct} + 풀·꽃 {len(s.steps) - n_struct}")
    report(s.steps)
    print("불안정:", len(st.unstable_blocks(s.g)))
    if "--preview" in sys.argv:  # 스펙 시안용 JSON (export 아님)
        out = Path(sys.argv[sys.argv.index("--preview") + 1])
        old, nw, nf, nh = ruin(s.steps)
        print(f"폐허: 바퀴 조각 {nw}, 수로 조각 {nf}, 본채 빠짐 {nh}")
        save_json(out / "draft_new_A.json", {"steps": [{"i": b.id, "type": b.type, "color": b.color,
                                                      "pos": list(b.pos), "rot": b.rot} for b in s.steps]})
        save_json(out / "draft_old.json", {"blocks": old.to_list()})
