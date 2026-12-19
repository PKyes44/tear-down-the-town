"""부지 3 "빵집 (돌 화덕 굴뚝)" 생성기 (CLAUDE.md 5장 산출물 중 데이터).

  python -I blender/plots/plot_3.py            -> export/plots/plot_3/{old,new_A,plot,parts}.json
  python -I blender/plots/plot_3.py --count    -> 저장 없이 구성만 출력 (스펙 확인용)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
부지 1 과 같은 방식: 재건 A 를 먼저 만들고, 폐허 = 같은 블록 집합을 aging.py 로 무너뜨린 것
(철거한 블록 그대로 재건, 2026-12-17 결정). 빠진 블록은 마당에 떨어져 있다. 잔해 없음 (2026-12-18).

부지 로컬 격자: 정면(문·표지판) = -y. 58 x 52 칸 (plot.json 뼈대, town.json 배치).
건물: 박공지붕 용마루가 x 방향 (정면에 처마가 보이는 가게 모양), 왼쪽(-x) 박공벽에 돌 화덕 + 굴뚝.
"""
import random
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "blender" / "lib"))
sys.path.insert(0, str(ROOT / "blender" / "plots"))
from grid import Block, Grid, load_json, save_json  # noqa: E402
import aging  # noqa: E402
import structure as st  # noqa: E402
import parts as parts_lib  # noqa: E402
from plot_1 import B, WOPT, drop_hanging  # noqa: E402  (칸 채우기·매달린 블록 정리는 부지 1 과 같은 코드)

PLOT = 3
TARGET = 2440                   # CLAUDE.md 3장 곡선의 부지 3 값
FW, FD = 58, 52                 # 부지 격자 (칸) = 11.0 x 9.9 m
X0, X1 = 13, 44                 # 건물 바깥 x (32칸 = 6.1 m)
Y0, Y1 = 14, 37                 # 건물 바깥 y (24칸 = 4.6 m). 앞마당 14칸, 뒷마당 14칸
WALL = 12                       # 벽 단수 (2.7 m). 0~1 돌 기초, 2~12 흰 회벽 + 갈색 목골
BASE = 1                        # 돌 기초 맨 윗단
RAIL = 7                        # 가운데 가로 목재 띠
# 정면 개구부 (x 범위, 단 범위)
DOOR = (26, 31, 1, 9)           # 문 6칸, 1~9단 (위 3단 아치 계단)
SHOP_WINS = [(17, 20, 3, 8), (37, 40, 3, 8)]   # 진열창 4칸 x 6단
AWN_L = 10                      # 차양 받침 단 (차양 경사는 11단)
SIDE_WINS_R = [(18, 21), (29, 32)]   # 오른벽 창 y 범위 (4칸), 단 4~7
SIDE_WINS_L = [(18, 21)]             # 왼벽 창 (화덕 앞쪽)
BACK_WINS = [(17, 20), (37, 40)]     # 뒷벽 창 x 범위, 단 4~7
BACK_DOOR = (28, 31, 1, 8)
WIN_L0, WIN_L1 = 4, 7
# 화덕·굴뚝 (왼쪽 박공벽 바깥)
OVEN = (6, 12, 24, 33)          # x0, x1, y0, y1 (7 x 10칸), 0~5단 돔 모양
CHIM = (8, 11, 26, 29)          # 굴뚝 4x4 (속 빈 고리), 지붕 위로
CHIM_ABOVE = 3                  # 굴뚝이 용마루보다 높은 단 수
AGING_SEED = 23


def rect(x0, x1, y0, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def ring_cells():
    return {c for c in rect(X0, X1, Y0, Y1)
            if c[0] < X0 + 2 or c[0] > X1 - 2 or c[1] < Y0 + 2 or c[1] > Y1 - 2}


def chimney_layer(s, L, color="gray"):
    """4x4 속 빈 굴뚝 한 단. 단마다 방향을 바꿔 엇물린다."""
    x0, x1, y0, y1 = CHIM
    if L % 2 == 0:
        for y in (y0, y1):
            s.put("1x4", x0, y, L, 90, color)
        for x in (x0, x1):
            s.put("1x2", x, y0 + 1, L, 0, color)
    else:
        for x in (x0, x1):
            s.put("1x4", x, y0, L, 0, color)
        for y in (y0, y1):
            s.put("1x2", x0 + 1, y, L, 90, color)


def bakery(roof="red", wall="white", timber="brown", stone="gray"):
    rnd = random.Random(PLOT)
    s = B()
    ring = ring_cells()
    corners = {c for c in ring if (c[0] < X0 + 2 or c[0] > X1 - 2) and (c[1] < Y0 + 2 or c[1] > Y1 - 2)}
    front = lambda x0, x1: rect(x0, x1, Y0, Y0 + 1)
    back = lambda x0, x1: rect(x0, x1, Y1 - 1, Y1)
    left = lambda y0, y1: rect(X0, X0 + 1, y0, y1)
    right = lambda y0, y1: rect(X1 - 1, X1, y0, y1)

    # --- 0단: 실내 나무 바닥 + 돌 기초 고리 ---
    s.fill(rect(X0 + 2, X1 - 2, Y0 + 2, Y1 - 2), 0, timber,
           [("2x6", 0), ("2x6", 90), ("2x4", 0), ("2x4", 90), ("2x2", 0), ("1x2", 0), ("1x1", 0)], mix=True)
    dx0, dx1, _, dtop = DOOR
    stone_opts = [("2x3", 0), ("2x3", 90), ("2x2", 0), ("2x4", 0), ("2x4", 90), ("1x2", 0), ("1x2", 90), ("1x1", 0)]
    s.fill(ring, 0, stone, stone_opts, mix=True)

    # --- 화덕 (돌 돔) + 굴뚝 받침 ---
    ox0, ox1, oy0, oy1 = OVEN
    for L in range(0, 6):
        k = max(0, L - 3)  # 3단부터 한 칸씩 안으로 (돔)
        cells = rect(ox0 + k, ox1, oy0 + k, oy1 - k) - rect(*CHIM[:2], *CHIM[2:])
        if L in (1, 2):  # 화덕 아궁이 (앞쪽 -y 면 가운데 구멍)
            cells -= rect(ox0 + 2, ox0 + 4, oy0, oy0 + 1)
        if L == 3:
            s.fill(rect(ox0 + 1, ox0 + 5, oy0, oy0 + 1) & cells, L, timber, [("2x6", 90), ("2x4", 90), ("1x2", 90)])
        s.fill(cells, L, stone, stone_opts, mix=True)
        chimney_layer(s, L)

    # --- 벽 ---
    for L in range(1, WALL + 1):
        cells = set(ring)
        # 문: 위 3단은 아치처럼 한 칸씩 좁아진다
        step = {dtop - 2: 1, dtop - 1: 2, dtop: 3}.get(L, 0)
        if L <= dtop:
            cells -= front(dx0 + step, dx1 - step)
        bx0, bx1, _, btop = BACK_DOOR
        if L <= btop:
            cells -= back(bx0, bx1)
        if L == btop + 1:  # 뒷문 인방: 양쪽 벽에 걸친 2x6
            s.put("2x6", bx0 - 1, Y1 - 1, L, 90, timber)
        for (a, b, l0, l1) in SHOP_WINS:
            if l0 <= L <= l1:
                cells -= front(a, b)
        if WIN_L0 <= L <= WIN_L1:
            for a, b in SIDE_WINS_R:
                cells -= right(a, b)
            for a, b in SIDE_WINS_L:
                cells -= left(a, b)
            for a, b in BACK_WINS:
                cells -= back(a, b)
        col = stone if L <= BASE else wall
        if L == AWN_L:  # 차양 받침: 벽 위에 얹혀 2칸 앞으로 내민 2x4
            for (a, b, _, _) in SHOP_WINS:
                for x in range(a - 1, b + 1, 2):
                    s.put("2x4", x, Y0 - 2, AWN_L, 0, wall)
        # 문 위 아치 계단: 새로 막히는 칸은 아래 칸과 물린 1x2 (가로) 로 받친다
        if step:
            for y in (Y0, Y0 + 1):
                s.put("1x2", dx0 + step - 2, y, L, 90, timber)
                s.put("1x2", dx1 - step + 1, y, L, 90, timber)
        # 모서리 기둥 (목골)
        if L > BASE:
            s.fill(corners & cells, L, timber, [("2x2", 0)])
        # 개구부 테두리 (목골 틀) + 덧문(초록)
        frame = set()
        for (a, b, l0, l1) in SHOP_WINS + [(dx0, dx1, 1, dtop)]:
            if l0 - 1 <= L <= l1 + 1:
                frame |= front(a - 1, a - 1) | front(b + 1, b + 1)
            if L == l1 + 1 or L == l0 - 1:
                frame |= front(a - 1, b + 1)
        shutters = set()
        if WIN_L0 <= L <= WIN_L1:
            for a, b in SIDE_WINS_R:
                shutters |= right(a - 1, a - 1) | right(b + 1, b + 1)
            for a, b in SIDE_WINS_L:
                shutters |= left(a - 1, a - 1) | left(b + 1, b + 1)
            for a, b in BACK_WINS:
                shutters |= back(a - 1, a - 1) | back(b + 1, b + 1)
        if L in (WIN_L0 - 1, WIN_L1 + 1):
            for a, b in SIDE_WINS_R:
                frame |= right(a - 1, b + 1)
            for a, b in SIDE_WINS_L:
                frame |= left(a - 1, b + 1)
            for a, b in BACK_WINS:
                frame |= back(a - 1, b + 1)
        if L > BASE:
            s.fill(shutters & cells, L, "green", [("1x1", 0)])
            s.fill(frame & cells, L, timber, [("2x4", 90), ("2x4", 0), ("2x2", 0), ("1x4", 90), ("1x4", 0),
                                               ("1x3", 90), ("1x3", 0), ("1x2", 90), ("1x2", 0), ("1x1", 0)])
            # 가운데 가로 띠, 맨 윗단 도리
            if L in (RAIL, WALL):
                s.fill(cells, L, timber, [("2x6", 90), ("2x6", 0), ("2x4", 90), ("2x4", 0), ("2x2", 0),
                                          ("1x2", 0), ("1x2", 90), ("1x1", 0)], mix=True)
        s.fill(cells, L, col, WOPT if L > BASE else stone_opts, mix=True)
        if L >= 6:
            chimney_layer(s, L)

    # --- 정면 차양 (빨강·흰 줄무늬): 받침 2x4 가 벽에서 2칸 내민다 ---
    for (a, b, _, _) in SHOP_WINS:
        for i, x in enumerate(range(a - 1, b + 1, 2)):
            s.put("slope", x, Y0 - 2, AWN_L + 1, 0, roof if i % 2 == 0 else wall)

    # --- 지붕: 용마루 x 방향, 처마 1칸 내밈 ---
    L = WALL + 1
    k = 0
    rq = random.Random(77)
    while True:
        yf, yb = Y0 - 1 + k, Y1 + 1 - k   # 앞 경사 아랫칸, 뒤 경사 아랫칸
        if yb - yf < 3:
            break
        for x in range(X0 - 1, X1 + 1, 2):
            for y, rt in ((yf, 0), (yb - 1, 180)):
                if rq.random() < 0.35 and X0 <= x < X1:  # 처마 끝 내민 칸은 2x2 경사 (작은 경사는 받침이 없음)
                    s.put("slope12", x, y, L, rt, roof); s.put("slope12", x + 1, y, L, rt, roof)
                else:
                    s.put("slope", x, y, L, rt, roof)
        gab = set()
        for x in (X0, X0 + 1, X1 - 1, X1):
            gab |= {(x, y) for y in range(yf + 2, yb - 1)}
        if k in (2, 3):  # 박공 다락 창 (오른쪽만; 왼쪽은 굴뚝)
            gab -= rect(X1 - 1, X1, Y0 + 10, Y0 + 13)
        if k == 4:
            s.fill(gab & rect(X1 - 1, X1, Y0 + 9, Y0 + 14), L, timber, [("2x6", 0), ("2x4", 0), ("1x2", 0)])
        if k == 1:
            s.fill(gab & rect(X1 - 1, X1, Y0 + 9, Y0 + 14), L, timber, [("2x6", 0), ("2x4", 0), ("1x2", 0)])
        s.fill(gab, L, wall, WOPT, mix=True)
        L += 1
        k += 1
    s.fill(rect(X0 - 1, X1 + 1, yf, yb - 1), L, timber,
           [("2x6", 90), ("2x4", 90), ("2x2", 0), ("1x2", 0)])
    ridge_top = L
    for LL in range(WALL + 1, ridge_top + CHIM_ABOVE + 1):
        chimney_layer(s, LL)

    # --- 앞마당: 돌 포장, 화분, 벤치, 길 ---
    pave = rect(X0 + 1, X1 - 1, 3, Y0 - 1) - rect(14, 15, Y0 - 3, Y0 - 1) - rect(42, 43, Y0 - 3, Y0 - 1)
    pave |= rect(dx0, dx1, 0, 2)
    boxes = []
    for (a, b, _, _) in SHOP_WINS:  # 진열창 아래 화단 상자: 갈색 2단 + 꽃
        boxes.append(rect(a, b, Y0 - 2, Y0 - 1))
    for bx in boxes:
        pave -= bx
    s.fill(pave, 0, stone, [("2x4", 0), ("2x4", 90), ("2x3", 0), ("2x3", 90), ("2x2", 0), ("1x3", 0), ("1x2", 0), ("1x1", 0)], mix=True)
    for bx in boxes:
        xs = sorted({x for x, _ in bx})
        s.fill(bx, 0, timber, [("2x6", 90), ("2x4", 90), ("2x2", 0)])
        s.fill(bx, 1, timber, [("2x4", 90), ("2x2", 0), ("2x6", 90)])
        for x in xs:
            for y in (Y0 - 2, Y0 - 1):
                c = ["red", "yellow", "green"][(x + y) % 3] if (x + y) % 2 == 0 else "green"
                s.put("1x1", x, y, 2, 0, c)
    # 벤치 (문 왼쪽 앞)
    for x in (X0 + 2, X0 + 6):
        s.put("1x1", x, 4, 1, 0, timber); s.put("1x1", x, 5, 1, 0, timber)
    s.put("2x6", X0 + 2, 4, 2, 90, timber)
    # 노란 밀가루 자루 (문 오른쪽 앞)
    for (x, y, LL) in [(X1 - 7, 4, 1), (X1 - 4, 4, 1), (X1 - 6, 4, 2)]:
        s.put("2x3", x, y, LL, 90, "yellow")

    # --- 화덕 옆 장작더미 (뒤왼쪽): 1x6 통나무 3단 더미 ---
    for x in (1, 7):
        for y in range(38, 44):
            s.put("1x6", x, y, 0, 90, timber)
    for y in range(39, 43):
        s.put("1x6", 4, y, 1, 90, timber)
    for y in (40, 41):
        s.put("1x6", 4, y, 2, 90, timber)

    # --- 뒤 밀가루 창고 (판자벽 별채, 용마루 y 방향) ---
    shed(s, roof, timber, stone, wall)
    # --- 뒷마당 텃밭 (오른쪽 뒤): 흙 이랑 + 초록 ---
    gx0, gx1 = AX1 + 4, FW - 4
    for y in range(41, 49, 3):
        s.fill(rect(gx0, gx1, y, y + 1), 0, "brown", [("2x6", 90), ("2x4", 90), ("2x2", 0)])
        for x in range(gx0, gx1, 2):
            s.put("1x2", x, y, 1, 0, "green")
    for x in range(AX1 + 2, FW - 2, 6):
        s.put("column", x, 50, 0, 0, wall); s.put("column", x, 50, 1, 0, wall)
        if x + 6 <= FW - 2:
            s.put("1x6", x, 50, 2, 90, timber)
    # --- 오른쪽 꽃밭: 초록 바탕 + 꽃 ---
    flowers = rect(X1 + 3, FW - 3, Y0 + 2, Y1 - 2)
    fr = random.Random(9)
    for (x, y) in sorted(flowers):
        if fr.random() < 0.30 and not s.occ(x, y, 0):
            s.put("1x1", x, y, 0, 0, "green")
            if fr.random() < 0.45:
                s.put("1x1", x, y, 1, 0, fr.choice(["red", "yellow", "white"]))
    return s


AX0, AX1, AY0, AY1 = 18, 35, 40, 49   # 별채 바깥 (18 x 10칸), 본채 뒷벽과 2칸 통로
AWALL = 7


def shed(s, roof, timber, stone, trim):
    ring = {c for c in rect(AX0, AX1, AY0, AY1)
            if c[0] < AX0 + 2 or c[0] > AX1 - 2 or c[1] < AY0 + 2 or c[1] > AY1 - 2}
    s.fill(ring, 0, stone, [("2x3", 0), ("2x3", 90), ("2x2", 0), ("2x4", 0), ("2x4", 90), ("1x2", 0), ("1x1", 0)], mix=True)
    door = rect(AX1 - 1, AX1, AY0 + 3, AY0 + 6)      # 오른쪽(+x) 면 문 4칸, 1~5단
    for L in range(1, AWALL + 1):
        cells = set(ring)
        if L <= 5:
            cells -= door
        if L == 6:
            s.fill(cells & rect(AX1 - 1, AX1, AY0 + 2, AY0 + 7), L, trim, [("2x6", 0)])
        s.fill(cells, L, timber, WOPT, mix=True)
    L, k = AWALL + 1, 0
    while True:
        xl, xr = AX0 - 1 + k, AX1 + 1 - k
        if xr - xl < 3:
            break
        for y in range(AY0 - 1, AY1 + 1, 2):
            for x, rt in ((xl, 270), (xr - 1, 90)):
                s.put("slope", x, y, L, rt, roof)
        gab = set()
        for y in (AY0, AY0 + 1, AY1 - 1, AY1):
            gab |= {(x, y) for x in range(xl + 2, xr - 1)}
        s.fill(gab, L, timber, WOPT, mix=True)
        L += 1
        k += 1
    s.fill(rect(xl, xr, AY0 - 1, AY1 + 1), L, timber, [("2x6", 0), ("2x4", 0), ("2x2", 0), ("1x2", 0)])


MEADOW = rect(47, 56, 2, 38) | rect(1, 11, 2, 21)   # 풀·꽃으로 총 블록 수를 맞추는 빈 마당


def fit_target(s, target):
    """풀(초록 1x1)과 그 위 꽃으로 총 블록 수를 정확히 target 에 맞춘다."""
    r = random.Random(31)
    free = [c for c in sorted(MEADOW) if not s.occ(c[0], c[1], 0) and not s.occ(c[0], c[1], 1)]
    r.shuffle(free)
    while len(s.steps) < target:
        if not free:
            raise SystemExit("풀 자리가 모자란다")
        x, y = free.pop()
        s.put("1x1", x, y, 0, 0, "green")
        if len(s.steps) < target and r.random() < 0.35:
            s.put("1x1", x, y, 1, 0, r.choice(["yellow", "yellow", "red", "white"]))
    if len(s.steps) > target:
        raise SystemExit(f"기본 구성이 목표보다 많다: {len(s.steps)} > {target}")


def build_new_a():
    s = bakery()
    fit_target(s, TARGET)
    order = sorted(s.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]


def _edge(b):
    """바깥일수록 큰 값: 같은 층은 바깥에서 안쪽으로 쌓는다 (CLAUDE.md 5장)."""
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - X0), abs(x - X1), abs(y - Y0), abs(y - Y1))


def _center(b):
    c = b.cells()
    return sum(p[0] for p in c) / len(c) + 0.5, sum(p[1] for p in c) / len(c) + 0.5


def ruin_bakery(g, rnd):
    """빵집 폐허: 앞 오른쪽 모서리 붕괴, 지붕 큰 구멍, 굴뚝 윗부분 무너짐, 별채 지붕 구멍, 흩어진 빈 자리.
    빼기는 위에서 아래로, 매번 구조 안정 확인 (aging._try_remove)."""
    removed = []

    def sweep(pred):
        for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if b.id in g.blocks and pred(b):
                r = aging._try_remove(g, b.id)
                if r:
                    removed.append(r)

    # 1) 앞 오른쪽 모서리: 모서리에서 2단까지 무너지고 멀어질수록 높아지는 계단 (차양·진열창 포함)
    noise = {}

    def corner(b):
        x, y = _center(b)
        if x < X0 + 6 or y > Y1 - 2:
            return False
        d = abs(x - (X1 + 1)) + abs(y - Y0) * 0.9
        h = noise.setdefault(b.id, rnd.uniform(-1.2, 1.2))
        return b.layer >= 2 + d / 1.45 + h
    sweep(corner)
    # 2) 지붕 큰 구멍 3곳 (뒤쪽 경사·가운데)
    holes = [(X0 + 9, Y0 + 15, 4.2), (X0 + 19, Y0 + 7, 3.4), (X0 + 4, Y0 + 5, 2.6)]
    sweep(lambda b: b.layer > WALL and X0 - 1 <= _center(b)[0] <= X1 + 2 and any(
        (_center(b)[0] - hx) ** 2 + (_center(b)[1] - hy) ** 2 < (r + noise.setdefault(-b.id - 1, rnd.uniform(-0.8, 0.8))) ** 2
        for hx, hy, r in holes))
    # 3) 굴뚝: 지붕 높이쯤에서 부러짐 (위쪽 단일수록 많이 무너짐)
    cx0, cx1, cy0, cy1 = CHIM
    sweep(lambda b: cx0 <= b.pos[0] <= cx1 and cy0 <= b.pos[1] <= cy1 and b.layer >= 16 + (b.pos[0] - cx0) * 1.5)
    # 4) 별채: 지붕 가운데 구멍 + 오른쪽 위 모서리
    sweep(lambda b: b.layer > AWALL and (_center(b)[0] - (AX0 + 8)) ** 2 + (_center(b)[1] - (AY0 + 6)) ** 2 < 3.3 ** 2)
    # 5) 흩어진 빈 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    sweep(lambda b: b.layer > 0 and rnd.random() < 0.035 * (0.6 + 0.8 * b.layer / top))
    # 6) 울타리 기울어 쓰러짐: 가로대 절반
    sweep(lambda b: b.type == "1x6" and b.pos[1] == 50 and rnd.random() < 0.6)
    return removed


def build_old(new_steps):
    """폐허 = 재건 A 와 똑같은 블록 집합을 무너뜨린 것. 빠진 블록은 마당에 떨어져 있다."""
    g = Grid()
    for b in new_steps:
        g.place(Block(b.id, b.type, b.color, b.pos, b.rot))
    orig = {b.id: b for b in new_steps}
    rnd = random.Random(AGING_SEED)
    ruin_bakery(g, rnd)
    drop_hanging(g)
    missing = [orig[i] for i in orig if i not in g.blocks]
    box = (X0, Y0, X1, Y1)
    failed = aging.place_fallen(g, missing, box, (FW, FD), rnd, max_layer=5)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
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


def summary(steps):
    col = Counter(b.color for b in steps)
    typ = Counter(b.type for b in steps)
    print(f"블록 {len(steps)}  최고 {max(b.layer for b in steps)}단")
    print("색", dict(col.most_common()))
    print("종류", dict(typ.most_common()))


def main(argv):
    steps = build_new_a()
    summary(steps)
    if "--count" in argv:
        return
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    old = build_old(steps)
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    # plot.json: 배치 뼈대(export_plots.py)는 그대로 두고 블록 관련 키만 채운다
    plot = load_json(out / "plot.json")
    plot.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    save_json(out / "plot.json", plot)
    # 철거 부위: 본채 기준. 별채·화덕·굴뚝은 마당/울타리 분류를 피하려고 따로 이름 붙인다
    plist = parts_lib.split(old.blocks.values(), (X0, Y0, X1, Y1), WALL, (50,))
    extra = {"oven": ("화덕·굴뚝", lambda b: b.pos[0] < X0 and OVEN[2] - 1 <= b.pos[1] <= OVEN[3] and b.layer > 0 or
                      (CHIM[0] <= b.pos[0] <= CHIM[1] and CHIM[2] <= b.pos[1] <= CHIM[3])),
             "shed": ("별채", lambda b: AX0 <= _center(b)[0] <= AX1 + 1 and AY0 <= _center(b)[1] <= AY1 + 1)}
    blk = old.blocks
    for key, (name, pred) in extra.items():
        ids = sorted(i for p in plist if p["id"] in ("yard", "fence") for i in p["blocks"] if pred(blk[i]))
        if ids:
            for p in plist:
                p["blocks"] = [i for i in p["blocks"] if i not in set(ids)]
            plist.append({"id": key, "name": name, "sp": 1, "blocks": ids})
    plist = [p for p in plist if p["blocks"]]
    assert sum(len(p["blocks"]) for p in plist) == len(blk)
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)}  new_A {len(steps)}  supply==demand {supply == demand}")


if __name__ == "__main__":
    main(sys.argv[1:])
