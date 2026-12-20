"""부지 5 "물레방앗간" 생성기 v2 (2026-12-20 영국 시골 거리 지침, design/BUILDING_BRIEF.md).

  python -I blender/plots/plot_5.py                  -> export/plots/plot_5/{old,new_A,parts}.json + plot.json 공급 필드
  python -I blender/plots/plot_5.py --preview <dir>  -> 쓰지 않고 시안 JSON 만 (draft_old / draft_new_A)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
폐허(old) = 재건 A 와 똑같은 블록 집합(종류·색·개수)을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17).
색은 v6 색표(recolor.py 부지 5: 붉은 벽돌 + 돌 회색, 묵은 기와)를 new_A 에 바로 쓴다. 폐허도 같은 색 + 낡음 셰이더.

부지 로컬 격자 64x56 칸. 정면(문) = -y = 길 쪽 (월드 동쪽). +x = 월드 북쪽 = 강 쪽 -> 물레바퀴·방수로.
  본채 48x50칸, 벽 한 겹(속 빔), 3층 24단(5.5 m): 돌 기단 + 붉은 벽돌 + 회색 돌림띠·모서리돌, 크림 창틀·아치.
  가파른 맞배지붕(경사 블록 1칸/단 = 50도), 처마 1칸 돌출, 박공이 길을 본다. 남쪽 벽에 벽돌 굴뚝 2개.
  물레바퀴: 북쪽 벽 옆, 바퀴 면 = y-z, 굴대 = x. 상사식. 나무 수로가 뒤(+y)에서 돌 교각 위로 온다.
  돌 방수로: 바퀴 밑에서 북쪽 부지 끝(강 쪽)까지. 물은 블록이 아니다 (엔진 물 표면).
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

PLOT = 5
TARGET = 3404                    # CLAUDE.md 3장 곡선의 부지 5 값
FW, FD = 64, 56                  # 부지 격자 (plot.json footprint)
X0, Y0, W, D = 2, 1, 48, 50      # 본채 바깥 치수 (지붕 처마 포함 50x52 = 부지의 73%)
X1, Y1 = X0 + W - 1, Y0 + D - 1
WALL = 23                        # 벽 꼭대기 단 (0..23 = 24단, 5.5 m)
BANDS = (9, 16)                  # 회색 돌림띠 (층 경계)
STOREY_WIN = [(3, 6), (11, 14), (18, 21)]   # 층별 창 단 범위 (아치는 바로 위 단)
DOOR_W, DOOR_TOP = 4, 8          # 문 폭, 문 꼭대기 단 (아치 = DOOR_TOP+1)
CHIMNEYS = [(X0 + W // 2 - 7, Y0 + 1), (X0 + W // 2 + 5, Y1 - 2)]   # 박공 안쪽 굴뚝 (x, y) 2x2
CHIM_TOP = WALL + 25 + 3          # 용마루(WALL+25) 위로 3단
# 물레바퀴 (부지 칸 단위)
WX0 = X1 + 3                     # 바퀴 바깥 판 x (안쪽 판 = WX0+3)
WYC = Y0 + D / 2 + 0.0           # 바퀴 중심 y (칸 경계 실수)
HUB_L = 11                       # 굴대 단 (바퀴 바닥 = 1단)
R_OUT, R_IN = 13.0, 10.8         # 테 바깥·안 반지름 (칸) = 지름 약 5 m
CELL_PER_LAYER = 0.228 / 0.19    # 1단 = 1.2칸
AGING_SEED = 55

BRICK, STONE, FRAME, ROOF, WOOD, DOOR = 'barn_red', 'gray', 'cream', 'tile_dark', 'brown', 'timber'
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
def sides():
    """벽 네 면: (이름, 칸 목록, 방향). 모서리는 층마다 앞뒤/옆이 번갈아 가진다 (엇갈림)."""
    return {
        'f': [(x, Y0) for x in range(X0, X1 + 1)],
        'b': [(x, Y1) for x in range(X0, X1 + 1)],
        'l': [(X0, y) for y in range(Y0, Y1 + 1)],
        'r': [(X1, y) for y in range(Y0, Y1 + 1)],
    }


def openings():
    """창·문 칸 (벽 위 (x,y) -> 해당 단 범위). 창 폭 2칸, 문 폭 4칸."""
    wins = []   # (cells, L0, L1)
    dx = X0 + W // 2 - DOOR_W // 2
    door = [(x, Y0) for x in range(dx, dx + DOOR_W)]
    fx = [x for x in range(X0 + 4, X1 - 4, 7) if not (dx - 3 <= x <= dx + DOOR_W + 1)]
    sy = list(range(Y0 + 4, Y1 - 4, 7))
    for (l0, l1) in STOREY_WIN:
        for x in fx:
            if l0 < 10 or True:
                wins.append(([(x, Y0), (x + 1, Y0)], l0, l1))
        if l0 > 3:  # 위층은 문 위에도 창
            wins.append(([(dx + 1, Y0), (dx + 2, Y0)], l0, l1))
        for x in fx:
            wins.append(([(x, Y1), (x + 1, Y1)], l0, l1))
        for y in sy:
            wins.append(([(X0, y), (X0, y + 1)], l0, l1))
            if not (abs(y - WYC) < 4 and l0 < 10):  # 굴대 자리는 비움
                wins.append(([(X1, y), (X1, y + 1)], l0, l1))
    return door, wins


def house(s):
    sd = sides()
    door, wins = openings()
    hole = {}
    for cells, l0, l1 in wins:
        for L in range(l0, l1 + 1):
            for c in cells:
                hole[(c[0], c[1], L)] = 'win'
    for L in range(2, DOOR_TOP + 1):
        for c in door:
            hole[(c[0], c[1], L)] = 'door'
    corner = {(X0, Y0), (X1, Y0), (X0, Y1), (X1, Y1)}
    for L in range(0, WALL + 1):
        # 1) 모서리돌 (회색, 벽돌 층에서만): 모서리에서 2~3칸, 층마다 방향을 바꿔 엇갈림
        if L >= 2:
            for (cx, cy) in corner:
                ax = 'x' if L % 2 else 'y'
                n = 3 if (L // 2) % 2 else 2
                if ax == 'x':
                    xs = range(cx, cx + n) if cx == X0 else range(cx - n + 1, cx + 1)
                    s.run(list(xs), [cy], L, STONE, along='x', lens=(n,))
                else:
                    ys = range(cy, cy + n) if cy == Y0 else range(cy - n + 1, cy + 1)
                    s.run([cx], list(ys), L, STONE, along='y', lens=(n,))
        # 2) 창 아래 턱 (크림, 창 폭 + 양옆 1칸), 창 위 아치 (크림 1x4)
        for cells, l0, l1 in wins:
            xs = sorted({c[0] for c in cells}); ys = sorted({c[1] for c in cells})
            if L == l0 - 1:
                if len(xs) == 2:
                    s.run(list(range(xs[0] - 1, xs[-1] + 2)), [ys[0]], L, FRAME, along='x', lens=(4,))
                else:
                    s.run([xs[0]], list(range(ys[0] - 1, ys[-1] + 2)), L, FRAME, along='y', lens=(4,))
            if L == l1 + 1:
                if len(xs) == 2 and s.can('arch', xs[0] - 1, ys[0], L, 90):
                    s.put('arch', xs[0] - 1, ys[0], L, 90, FRAME)
                elif len(ys) == 2 and s.can('arch', xs[0], ys[0] - 1, L, 0):
                    s.put('arch', xs[0], ys[0] - 1, L, 0, FRAME)
        # 3) 문: 짙은 나무 문짝, 위에 회색 큰 아치
        if 2 <= L <= DOOR_TOP:
            xs = [c[0] for c in door]
            s.run(xs, [Y0], L, DOOR, along='x', lens=(4,))
        if L == DOOR_TOP + 1:
            xs = [c[0] for c in door]
            if s.can('arch6', xs[0] - 1, Y0, L, 90):
                s.put('arch6', xs[0] - 1, Y0, L, 90, STONE)
        # 4) 나머지 벽 (기단·돌림띠 = 회색, 그 외 = 벽돌). 면마다 DP 로 받침 닿는 블록만
        col = STONE if L < 2 or L in BANDS or L == WALL else BRICK
        lens = (6, 4, 3, 2, 1) if col == STONE else (4, 3, 2, 6, 1)
        own = ('f', 'b') if L % 2 else ('l', 'r')
        for k in ('f', 'b', 'l', 'r'):
            cells = [c for c in sd[k] if (c[0], c[1], L) not in hole and (k in own or c not in corner)]
            _runs(s, cells, L, col, along='x' if k in 'fb' else 'y', lens=lens)
    # 굴뚝 2개: 앞·뒤 박공 바로 안쪽, 바닥부터 용마루 위까지 (2x2 벽돌, 꼭대기 회색 갓)
    for cx, cy in CHIMNEYS:
        for L in range(0, CHIM_TOP + 1):
            c = STONE if L < 2 or L >= CHIM_TOP - 1 else BRICK
            if s.can('2x2', cx, cy, L, 0):
                s.put('2x2', cx, cy, L, 0, c)
    # 지붕: 용마루 y 방향, 1칸/단 경사, 처마 앞뒤·양옆 1칸
    L = WALL + 1; k = 0
    while True:
        xl = X0 - 1 + k; xr = X1 + 1 - k
        if xr - xl < 3:
            break
        for y in range(Y0 - 1, Y1 + 2, 2):
            for xx, rt in ((xl, 270), (xr - 1, 90)):
                if s.can('slope', xx, y, L, rt):
                    s.put('slope', xx, y, L, rt, ROOF)
                else:  # 굴뚝에 걸린 자리: 남는 칸을 평블록으로
                    for yy in (y, y + 1):
                        for x2 in (xx, xx + 1):
                            if s.can('1x1', x2, yy, L, 0):
                                s.put('1x1', x2, yy, L, 0, ROOF)
        gab = [(x, Y0) for x in range(xl + 2, xr - 1)], [(x, Y1) for x in range(xl + 2, xr - 1)]
        for row in gab:
            # 박공: 벽돌 + 가운데 다락 문(앞) / 둥근 창 자리(뒤)는 크림 틀
            mid = X0 + W // 2
            loft = [c for c in row if abs(c[0] + 0.5 - mid) <= 2] if WALL + 3 <= L <= WALL + 7 else []
            if L in (WALL + 2, WALL + 8):
                _runs(s, [c for c in row if abs(c[0] + 0.5 - mid) <= 3], L, FRAME, 'x', (6, 4, 2))
            cells = [c for c in row if c not in loft]
            if WALL + 3 <= L <= WALL + 7:
                _runs(s, [c for c in cells if abs(c[0] + 0.5 - mid) <= 3], L, FRAME, 'x', (1,))
            _runs(s, cells, L, BRICK, 'x', (4, 3, 2, 6, 1))
        L += 1; k += 1
    _runs(s, [(x, y) for x in range(xl, xr + 1) for y in range(Y0 - 1, Y1 + 2)][:0], L, ROOF, 'y')
    for x in range(xl, xr + 1):
        s.run([x], list(range(Y0 - 1, Y1 + 2)), L, ROOF, along='y', lens=(6, 4, 3, 2, 1))
    return X0 + W // 2 - DOOR_W // 2


def _runs(s, cells, L, c, along='x', lens=(6, 4, 3, 2, 1)):
    """칸 목록을 직선 연속 구간으로 나눠 DP 채우기."""
    cells = sorted(cells, key=lambda p: (p[1], p[0]) if along == 'x' else (p[0], p[1]))
    cur = []
    def flush():
        if cur:
            if along == 'x':
                s.run([p[0] for p in cur], [cur[0][1]], L, c, along='x', lens=lens)
            else:
                s.run([cur[0][0]], [p[1] for p in cur], L, c, along='y', lens=lens)
    for p in cells:
        if cur and not (abs(p[0] - cur[-1][0]) + abs(p[1] - cur[-1][1]) == 1):
            flush(); cur = []
        cur.append(p)
    flush()


def wheel_cells():
    """바퀴 판(1칸 두께) 칸: 테 + 바퀴살 8개 + 통. (y, L) 집합."""
    cz = (HUB_L + 0.5) * CELL_PER_LAYER
    out = set()
    for L in range(0, 30):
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
                s.put('1x4', xa, y, L, 90, FRAME)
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
                s.put('1x6', X1 + 1, yc, L, 90, DOOR)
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
    # 길가 화단: 1층 창 밑 (초록 1x2 + 꽃)
    for x in range(X0 + 1, X1, 1):
        if s.occ(x, Y0, 3) is False and not s.occ(x, Y0, 3):
            pass
    _, wins = openings()
    for cells, l0, _ in wins:
        ys = {c[1] for c in cells}
        if l0 == 3 and ys == {Y0}:
            xs = sorted(c[0] for c in cells)
            for x in (xs[0] - 1, xs[0] + 1):
                if s.can('1x2', x, Y0 - 1, 0, 90):
                    s.put('1x2', x, Y0 - 1, 0, 90, 'green')
            for x in range(xs[0] - 1, xs[0] + 3):
                if s.can('1x1', x, Y0 - 1, 1, 0) and r.random() < 0.75:
                    s.put('1x1', x, Y0 - 1, 1, 0, 'yellow' if r.random() < 0.5 else 'pink')
    # 뒤뜰: 장작더미 + 텃밭 띠
    for L in range(3):
        for x in range(X0 + 2, X0 + 14):
            if s.can('1x4', x, Y1 + 2, L, 0):
                s.put('1x4', x, Y1 + 2, L, 0, WOOD)
    # 남쪽 좁은 돌길
    s.fill({(x, y) for x in (0, 1) for y in range(0, FD)}, 0, STONE,
           [('1x3', 0), ('1x2', 0), ('2x2', 0), ('1x1', 0)], mix=True, seed=10)


def grass_zones(s):
    """풀·꽃 칸 후보 (총 블록 수 맞추기용 1x1): 뒤뜰, 방수로 둑 바깥."""
    return [(x, y) for x in range(0, FW) for y in range(0, FD)
            if not s.occ(x, y, 0) and (y > Y1 + 1 or x > X1 + 1) and not (X0 <= x <= X1 and Y0 <= y <= Y1)]


def build(fill_to=TARGET):
    random.seed(0)
    s = B()
    dx = house(s)
    wheel(s)
    yard(s, dx)
    r = random.Random(12)
    free = grass_zones(s)
    r.shuffle(free)
    n_struct = len(s.steps)
    while len(s.steps) < fill_to and free:
        x, y = free.pop()
        c = 'green' if r.random() < 0.8 else 'yellow'
        s.put('1x1', x, y, 0, 0, c)
    return s, n_struct, None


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
    # 3) 본채: 정면 오른쪽(북동) 모서리가 비스듬히 무너지고, 지붕 앞 오른쪽이 통째로 내려앉고,
    #    앞 박공 꼭대기가 부러지고, 벽 곳곳에 구멍. 위에서부터 빼고 받침 잃은 블록은 같이 떨어진다.
    removed = []
    def take(pred):
        for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if b.id in g.blocks and pred(b):
                removed.append(g.remove(b.id))
        removed.extend(drop_hanging(g))
    hmid = X0 + W / 2
    def cxy(b):
        cs = b.cells(); return (sum(c[0] for c in cs) / len(cs) + 0.5, sum(c[1] for c in cs) / len(cs) + 0.5)
    inside_box = lambda b: all(X0 - 2 <= x <= X1 + 1 and Y0 - 1 <= y <= Y1 + 1 for x, y in b.cells())
    # 모서리 붕괴: 모서리에서 멀수록 높은 곳만 깎인다 (계단 대신 들쭉날쭉)
    take(lambda b: inside_box(b) and b.layer > 5 + 0.75 * ((X1 + 1 - cxy(b)[0]) + (cxy(b)[1] - Y0)) + 3 * rnd.random())
    # 지붕 앞 오른쪽 내려앉음 + 뒤 왼쪽 작은 구멍
    take(lambda b: b.layer > WALL and inside_box(b) and cxy(b)[0] > hmid - 3 and cxy(b)[1] < Y0 + 24 + 4 * rnd.random())
    take(lambda b: b.layer > WALL + 3 and inside_box(b) and (cxy(b)[0] - (hmid - 10)) ** 2 + (cxy(b)[1] - (Y1 - 14)) ** 2 < 30)
    # 앞 박공 꼭대기 부러짐
    take(lambda b: b.layer > WALL + 13 + 3 * rnd.random() and inside_box(b) and cxy(b)[1] < Y0 + 3)
    # 앞 굴뚝 윗부분 무너짐
    take(lambda b: b.type == '2x2' and (b.pos[0], b.pos[1]) == CHIMNEYS[0] and b.layer > WALL + 12)
    # 흩어진 구멍 (위층일수록 많이)
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if b.id in g.blocks and inside_box(b) and 1 < b.layer <= WALL and rnd.random() < 0.05 * (0.5 + b.layer / 30):
            removed.append(g.remove(b.id))
    removed.extend(drop_hanging(g))
    p = aging.AgingParams(seed=AGING_SEED)
    # 4) 떨어진 블록: 바퀴·수로 조각은 방수로와 수로 밑, 나머지는 집 둘레 마당
    race = {(x, y) for x in range(X1 + 1, FW) for y in range(int(WYC) - 8, int(WYC) + 8)}
    under = {(x, y) for x in range(X1 + 1, FW) for y in range(mid - 6, mid + 8)}
    near = {(x, y) for x in range(0, FW) for y in range(0, FD)
            if not (X0 <= x <= X1 and Y0 <= y <= Y1)
            and min(abs(x - X0), abs(x - X1), abs(y - Y0), abs(y - Y1)) <= 7}
    interior = {(x, y) for x in range(X0 + 1, X1) for y in range(Y0 + 1, Y1)}
    fail = place_in(g, wheel_pieces, race, rnd, 3)
    fail += place_in(g, flume_pieces, under | race, rnd, 3)
    ids = {b.id for b in g.blocks.values()}
    rest = [orig[i] for i in orig if i not in ids and orig[i] not in fail]
    rnd.shuffle(rest)
    k = len(rest) // 3  # 1/3 은 집 둘레, 2/3 은 무너진 지붕·벽과 함께 집 안 바닥에
    fail = place_in(g, fail + rest[:k], near, rnd, 4)
    fail = place_in(g, fail + rest[k:], interior, rnd, 6)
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
        save_json(out / "new_A.json", {"steps": [{"i": b.id, "type": b.type, "color": b.color,
                                                      "pos": list(b.pos), "rot": b.rot} for b in s.steps]})
        save_json(out / "old.json", {"blocks": old.to_list()})
