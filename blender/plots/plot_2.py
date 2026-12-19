"""부지 2 "장작 헛간·목공소" 생성기 (CLAUDE.md 5장 산출물 중 데이터).

  python -I blender/plots/plot_2.py   -> export/plots/plot_2/{old,new_A,parts}.json + plot.json 의 supply·variants 갱신

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
2026-12-18 사용자 OK 스펙: 부지 54x46칸, 정면 서쪽(로컬 -y), 1,952블록.
  본채 40x28칸 23단(0~22), 오른쪽(+x)에 앞이 트인 장작 창고.
  색: 갈색 판자 벽, 녹슨 빨강 지붕, 회색 돌(기단·굴뚝·길), 흰 트림, 노랑 장작 (+초록 풀·화분).
폐허(old) 블록 집합 = 재건 A 블록 집합 (철거한 블록 그대로 재건, 2026-12-17 결정).
폐허: 장작 창고가 반쯤 주저앉고, 본채 지붕에 구멍, 장작이 마당으로 쏟아짐. 길막 잔해 없음.
로컬 격자: x 0..53 (+x = 남쪽 월드), y 0..45 (-y = 정면 = 서쪽 월드). 배치 변환은 export_plots.local_origin.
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

PLOT = 2
TARGET = 1952
FW, FD = 54, 46
# 본채
X0, X1 = 2, 41            # 40칸
Y0, Y1 = 12, 39           # 28칸
WALL = 9                  # 벽 꼭대기 단 (0 = 돌 기단). 지붕 10~22 → 23단
ROOF0 = WALL + 1
# 장작 창고 (앞이 트인 외쪽지붕)
SX0, SX1 = 42, 49
SY0, SY1 = 16, 33
SWALL = 6
# 굴뚝 (왼쪽 박공 바깥)
CX, CY = 0, 24
CTOP = 24

PLANK = [("1x6", 0), ("1x6", 90), ("1x4", 0), ("1x4", 90), ("1x3", 0), ("1x3", 90), ("1x2", 0), ("1x2", 90), ("1x1", 0)]
STONE = [("2x4", 0), ("2x4", 90), ("2x3", 0), ("2x3", 90), ("2x2", 0), ("1x2", 0), ("1x2", 90), ("1x1", 0)]
TRIM = [("2x2", 0), ("1x2", 0), ("1x2", 90), ("1x1", 0)]


class Builder:
    def __init__(self, seed=2):
        self.g = Grid()
        self.steps = []
        self.rnd = random.Random(seed)

    def free(self, b):
        return all((x, y, b.layer) not in self.g.occ and 0 <= x < FW and 0 <= y < FD for x, y in b.cells())

    def supported(self, b):
        if b.layer == 0:
            return True
        for x, y in b.bottom_contact():
            o = self.g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in self.g.blocks[o].top_contact():
                return True
        return False

    def put(self, t, x, y, L, rot, c, need_support=True):
        b = Block(len(self.steps), t, c, (x, y, L), rot)
        if not self.free(b) or (need_support and not self.supported(b)):
            return False
        self.g.place(b)
        self.steps.append(b)
        return True

    def fill(self, cells, L, c, opts, shuffle=True):
        """cells 를 opts 블록으로 채운다. 받침이 있는 블록만 놓는다 (못 채운 칸은 빈칸)."""
        cells = set(cells)
        for (x, y) in sorted(cells, key=lambda p: (p[1], p[0]) if L % 2 else (p[0], p[1])):
            if (x, y, L) in self.g.occ:
                continue
            o = list(opts)
            if shuffle:
                big = [q for q in o if q[0] != "1x1"]
                self.rnd.shuffle(big)
                big.sort(key=lambda q: -int(q[0][2]) * int(q[0][0]))  # 큰 블록 먼저, 같은 크기끼리 섞임
                o = big + [q for q in o if q[0] == "1x1"]
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells for cc in b.cells()) and self.free(b) and self.supported(b):
                    self.put(t, x, y, L, rot, c)
                    break


def ring(x0, y0, x1, y1, t=2):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
            if x < x0 + t or x > x1 - t or y < y0 + t or y > y1 - t}



def window(b, L, axis, a0, fixed, w=4, sill=2, top=7, colr="white"):
    """창문 하나의 L 단 처리. axis='x' 면 벽이 x 방향으로 뻗음(fixed = 벽의 두 y). 반환: (뚫을 칸, 트림 칸).
    단 sill = 창턱 트림, sill+1..top-2 = 구멍(폭 w), top-1 = 구멍 폭 w-2 + 양쪽 받침, top = 아치(w칸)."""
    def cell(i, f):
        return (a0 + i, f) if axis == "x" else (f, a0 + i)
    hole, trim = set(), set()
    if L == sill:
        trim = {cell(i, f) for i in range(-1, w + 1) for f in fixed}
    elif sill < L <= top - 2:
        hole = {cell(i, f) for i in range(w) for f in fixed}
    elif L == top - 1:
        hole = {cell(i, f) for i in range(1, w - 1) for f in fixed}
    return hole, trim


def arch_at(b, axis, a0, fixed, L, w, c="white"):
    kind = "arch" if w == 4 else "arch6"
    for f in fixed:
        if axis == "x":
            b.put(kind, a0, f, L, 90, c)
        else:
            b.put(kind, f, a0, L, 0, c)


FRONT = (Y0, Y0 + 1)
BACK = (Y1 - 1, Y1)
LEFT = (X0, X0 + 1)
WIN_F = [5, 11, 29, 35]
WIN_B = [8, 30]
WIN_L = [18]
DOOR_X0, DOOR_W = 17, 10   # 앞 큰 문 x 17..26


def door_open(L):
    """문 구멍 칸 (앞벽). 1~5단 폭 10, 위로 1칸씩 좁아짐, 9단 큰 아치."""
    if 1 <= L <= 5:
        a, b = DOOR_X0, DOOR_X0 + DOOR_W - 1
    elif 6 <= L <= 8:
        k = L - 5
        a, b = DOOR_X0 + k, DOOR_X0 + DOOR_W - 1 - k
    else:
        return set(), set()
    hole = {(x, y) for x in range(a, b + 1) for y in FRONT}
    trim = {(x, y) for x in (DOOR_X0 - 1, DOOR_X0 + DOOR_W) for y in FRONT}   # 문틀 기둥만 흰색
    return hole, trim


def build_workshop(b: Builder):
    main_ring = ring(X0, Y0, X1, Y1)
    corners = {(x, y) for (x, y) in main_ring if (x <= X0 + 1 or x >= X1 - 1) and (y <= Y0 + 1 or y >= Y1 - 1)}
    # 0단: 돌 기단 + 창고 바닥 + 굴뚝 받침
    b.fill(main_ring, 0, "gray", STONE)
    for L in range(1, WALL + 1):
        cells = set(main_ring)
        trims = set()
        h, t = door_open(L)
        cells -= h; trims |= t
        for wx in WIN_F:
            h, t = window(b, L, "x", wx, FRONT); cells -= h; trims |= t
        for wx in WIN_B:
            h, t = window(b, L, "x", wx, BACK); cells -= h; trims |= t
        for wy in WIN_L:
            h, t = window(b, L, "y", wy, LEFT); cells -= h; trims |= t
        trims &= cells
        if L == WALL:  # 큰 문 아치
            arch_at(b, "x", DOOR_X0 + 2, FRONT, L, 6)
        if L == 7:     # 창 아치
            for wx in WIN_F:
                arch_at(b, "x", wx, FRONT, L, 4)
            for wx in WIN_B:
                arch_at(b, "x", wx, BACK, L, 4)
            for wy in WIN_L:
                arch_at(b, "y", wy, LEFT, L, 4)
        b.fill(corners & cells, L, "white", [("2x2", 0)])
        if 6 <= L <= 8:  # 문 위 계단형 받침 (흰색): 아래 구멍 위로 1칸 내민다
            k = L - 5
            for y in FRONT:
                b.put("1x4", DOOR_X0 + k - 4, y, L, 90, "white")
                b.put("1x4", DOOR_X0 + DOOR_W - k, y, L, 90, "white")
        b.fill(trims, L, "white", TRIM)
        if L == 1:  # 돌 기단 2단
            b.fill(cells, L, "gray", STONE)
        else:
            # 판자 벽: 앞뒤 벽은 x 방향, 옆 벽은 y 방향으로 눕힌 1xN
            for side in (FRONT, BACK):
                b.fill({c for c in cells if c[1] in side}, L, "brown", [(t, 90) for t in ("1x6", "1x4", "1x3", "1x2")] + [("1x1", 0)])
            b.fill(cells, L, "brown", [(t, 0) for t in ("1x6", "1x4", "1x3", "1x2")] + [("1x1", 0)])
    # 지붕: 용마루 x 방향, 앞(-y) 경사 rot 0, 뒤(+y) 경사 rot 180. 양 끝은 박공벽
    L, k = ROOF0, 0
    while True:
        yf, yb = Y0 + k, Y1 - 1 - k
        if yb - yf < 2:
            break
        rq = random.Random(L * 31)
        for x in range(X0, X1 + 1, 2):
            for yy, rt in ((yf, 0), (yb, 180)):
                if rq.random() < 0.35:
                    b.put("slope12", x, yy, L, rt, "red"); b.put("slope12", x + 1, yy, L, rt, "red")
                else:
                    b.put("slope", x, yy, L, rt, "red")
        gab = {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(yf + 2, yb)}
        # 박공 꼭대기 근처 흰 환기창 테두리
        b.fill({c for c in gab if abs(c[1] - (Y0 + Y1) / 2) < 2.5 and L in (ROOF0 + 6, ROOF0 + 7)}, L, "white", TRIM)
        b.fill(gab, L, "brown", [("1x6", 0), ("1x4", 0), ("1x3", 0), ("1x2", 0), ("1x1", 0)])
        L += 1; k += 1
    # 굴뚝 (회색 돌, 왼쪽 박공 바깥)
    for L in range(0, CTOP + 1):
        if L % 2 == 0:
            b.put("2x4", CX, CY, L, 0, "gray")
        else:
            b.put("2x2", CX, CY, L, 0, "gray"); b.put("2x2", CX, CY + 2, L, 0, "gray")
    b.put("2x2", CX, CY + 1, CTOP + 1, 0, "white")  # 굴뚝 갓


def build_shed(b: Builder):
    floor = {(x, y) for x in range(SX0, SX1 + 1) for y in range(SY0, SY1 + 1)}
    b.fill(floor, 0, "gray", STONE)
    rwall = {(x, y) for x in (SX1 - 1, SX1) for y in range(SY0, SY1 + 1)}
    bwall = {(x, y) for x in range(SX0, SX1 - 1) for y in (SY1 - 1, SY1)}
    for L in range(1, SWALL + 1):
        b.fill({(x, y) for x in (SX1 - 1, SX1) for y in (SY0, SY0 + 1)}, L, "white", [("2x2", 0)])
        b.fill(rwall, L, "brown", [(t, 0) for t in ("1x6", "1x4", "1x3", "1x2")] + [("1x1", 0)])
        b.fill(bwall, L, "brown", [(t, 90) for t in ("1x6", "1x4", "1x3", "1x2")] + [("1x1", 0)])
    # 앞 기둥 (흰 둥근 기둥) – 지붕 경사를 받친다
    post_x = 45
    post_top = SWALL + (SX1 - 1 - post_x)   # 기둥 바로 위 단에 경사가 온다
    for L in range(1, post_top + 1):
        b.put("column", post_x, SY0, L, 0, "white")
    # 장작: 노랑 1x6 를 앞뒤 방향으로 (나무 끝이 정면을 봄)
    for L in range(1, 6):
        for x in range(SX0, SX1 - 1):
            if x == post_x:
                continue
            for y0 in (SY0 + 3, SY0 + 9):
                if L == 5 and (x + y0) % 3 == 0:
                    continue
                b.put("1x6", x, y0, L, 0, "yellow")
    # 외쪽지붕: 오른벽(낮음)에서 본채 쪽(높음)으로
    for x0 in range(SX1 - 1, SX0 - 1, -1):
        L = SWALL + 1 + (SX1 - 1 - x0)
        for y in range(SY0, SY1 + 1, 2):
            b.put("slope", x0, y, L, 90, "red")
        # 뒤쪽 삼각 판자 (지붕 아래)
        b.fill({(x, y) for x in range(SX0, x0) for y in (SY1 - 1, SY1)}, L, "brown", [("1x6", 90), ("1x4", 90), ("1x3", 90), ("1x2", 90), ("1x1", 0)])


def build_interior(b: Builder):
    """작업장 바닥 (갈색 판자) + 작업대 2개."""
    inner = {(x, y) for x in range(X0 + 2, X1 - 1) for y in range(Y0 + 2, Y1 - 1)}
    b.fill(inner, 0, "brown", [("1x6", 90), ("1x4", 90), ("1x3", 90), ("1x2", 90), ("1x1", 0)], shuffle=False)
    for bx in (8, 29):
        by = Y1 - 6
        for (lx, ly) in ((bx, by), (bx + 5, by), (bx, by + 1), (bx + 5, by + 1)):
            for L in (1, 2, 3):
                b.put("column", lx, ly, L, 0, "brown")
        b.put("2x6", bx, by, 4, 90, "brown")
        b.put("1x3", bx + 1, by, 5, 90, "gray")   # 작업대 위 공구


def build_yard(b: Builder):
    r = random.Random(7)
    # 문 앞 돌길 (정면 = y 0)
    path = {(x, y) for x in range(DOOR_X0 + 1, DOOR_X0 + DOOR_W - 1) for y in range(0, Y0)}
    b.fill(path, 0, "gray", [("2x3", 0), ("2x2", 0), ("1x3", 90), ("1x2", 0), ("1x1", 0)])
    # 창 아래 화분 (갈색 상자 + 초록)
    for wx in WIN_F:
        b.put("1x4", wx, Y0 - 1, 0, 90, "brown")
        b.put("1x4", wx, Y0 - 1, 1, 90, "green")
    # 창고 앞 장작 더미 (마당 오른쪽 앞) + 모탕(나무 그루터기)
    for L, xs in ((0, range(44, 52, 2)), (1, range(45, 51, 2)), (2, range(46, 50, 2))):
        for x in xs:
            b.put("2x4", x, 9, L, 0, "yellow")
    b.put("column", 40, 7, 0, 0, "brown"); b.put("column", 40, 7, 1, 0, "brown")
    # 뒤뜰 목재 더미 (갈색 판재)
    for L in range(0, 4):
        for x in range(6, 18, 6):
            b.put("1x6", x, 41 + (L % 2), L, 90, "brown")
            b.put("1x6", x, 43 + (L % 2) * 0, L, 90, "brown")
    # 울타리 (앞마당 양옆, 흰 기둥 + 갈색 가로대)
    for x in (0, 53):
        for y in range(0, 10, 4):
            b.put("column", x, y, 0, 0, "white"); b.put("column", x, y, 1, 0, "white")
            if y + 4 < 11:
                b.put("1x4", x, y, 2, 0, "brown")
    # 앞마당 왼쪽 텃밭·꽃밭: 갈색 테두리 + 초록 줄 + 노랑·흰 꽃
    gx0, gy0, gx1, gy1 = 3, 3, 14, 9
    b.fill(ring(gx0, gy0, gx1, gy1, 1), 0, "brown", [("1x6", 90), ("1x6", 0), ("1x4", 90), ("1x4", 0), ("1x3", 0), ("1x2", 0), ("1x1", 0)], shuffle=False)
    for y in range(gy0 + 1, gy1, 2):
        for x in range(gx0 + 1, gx1):
            b.put("1x1", x, y, 0, 0, "green")
            if (x + y) % 3 == 0:
                b.put("1x1", x, y, 1, 0, "yellow" if (x // 3) % 2 else "white")
    # 앞 산울타리 (초록 2단, 길 자리 비움) + 위에 꽃
    hedge = {(x, y) for x in list(range(2, DOOR_X0)) + list(range(DOOR_X0 + DOOR_W, 52)) for y in (0, 1)}
    hedge -= {(x, y) for x in range(40, 52) for y in (0, 1) if x >= 40 and x < 44}  # 창고 앞 쪽 출입구
    for L in (0, 1):
        b.fill(hedge, L, "green", [("1x6", 90), ("1x4", 90), ("1x3", 90), ("1x2", 90), ("1x2", 0), ("1x1", 0)])
    for x in range(3, 52, 3):
        if (x, 0, 1) in b.g.occ:
            b.put("1x1", x, 0, 2, 0, "white" if x % 2 else "yellow")
    # 풀밭: 남는 수를 초록 1x1 로 맞춘다
    grass = sorted({(x, y) for x in range(FW) for y in range(FD)
                    if not (X0 - 1 <= x <= X1 + 1 and Y0 - 1 <= y <= Y1 + 1) and not (SX0 <= x <= SX1 + 1 and SY0 - 1 <= y <= SY1 + 1)
                    and (x, y) not in path and (x, y, 0) not in b.g.occ})
    return grass, r


def fit_target(b: Builder, grass, r):
    free = [c for c in grass if (c[0], c[1], 0) not in b.g.occ and c[1] >= 1]
    # 화단처럼 덩어리지게: 정면 가장자리 위주
    free.sort(key=lambda c: (c[1] < Y0, r.random()))   # 뒤뜰·옆 먼저 (앞마당은 정원이 담당)
    while len(b.steps) < TARGET and free:
        x, y = free.pop(0)
        b.put("1x1", x, y, 0, 0, "green" if r.random() < 0.8 else "yellow")
    if len(b.steps) > TARGET:
        raise SystemExit(f"블록이 목표보다 많다: {len(b.steps)} > {TARGET}")


def build_new_a():
    b = Builder()
    build_workshop(b)
    build_shed(b)
    build_interior(b)
    grass, r = build_yard(b)
    base = len(b.steps)
    fit_target(b, grass, r)
    print(f"건물·소품 {base}, 풀 {len(b.steps) - base}")
    order = sorted(b.steps, key=lambda bl: (bl.layer, -_edge(bl), bl.pos[0], bl.pos[1]))
    return [Block(i, bl.type, bl.color, bl.pos, bl.rot) for i, bl in enumerate(order)]


def _edge(bl):
    x, y = bl.pos[0], bl.pos[1]
    return -min(abs(x - X0), abs(x - SX1), abs(y - Y0), abs(y - Y1))


# ---------------- 폐허 ----------------

def _rests(g, blk):
    if blk.layer == 0:
        return True
    for x, y in blk.bottom_contact():
        o = g.occ.get((x, y, blk.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_unstable(g, removed):
    while True:
        bad = set(i for i, blk in g.blocks.items() if not _rests(g, blk)) | set(st.unstable_blocks(g))
        if not bad:
            return
        for i in bad:
            removed.append(g.remove(i))


def heap(g, blocks, cx, cy, sx, sy, rnd, region, max_layer=6, tries=200):
    """blocks 를 (cx, cy) 둘레 가우스 둔덕으로 쌓는다. region(x, y) 이 True 인 칸에만. 못 놓은 것 반환."""
    failed = []
    for blk in blocks:
        done = False
        for L in range(0, max_layer + 1):
            for _ in range(tries):
                k = 1.0 - L / (max_layer + 2)
                px = int(round(cx + rnd.gauss(0, sx) * k)); py = int(round(cy + rnd.gauss(0, sy) * k))
                nb = Block(blk.id, blk.type, blk.color, (px, py, L), rnd.choice((0, 90, 180, 270)))
                cells = nb.cells()
                if not all(0 <= x < FW and 0 <= y < FD and region(x, y) and (x, y, L) not in g.occ for x, y in cells):
                    continue
                if L > 0 and not any((x, y, L - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, L - 1)]].top_contact()
                                     for x, y in nb.bottom_contact()):
                    continue
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            failed.append(blk)
    return failed


def in_main(x, y):
    return X0 <= x <= X1 and Y0 <= y <= Y1


def in_shed(x, y):
    return SX0 <= x <= SX1 and SY0 <= y <= SY1


def build_old(new_steps):
    g = Grid()
    for s in new_steps:
        g.place(Block(s.id, s.type, s.color, s.pos, s.rot))
    orig = {blk.id: blk for blk in new_steps}
    rnd = random.Random(23)
    removed = []

    def take(pred):
        for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if blk.id in g.blocks and pred(blk):
                removed.append(g.remove(blk.id))

    # 1) 장작 창고 반쯤 주저앉음: 오른벽 앞쪽 절반이 꺾이고, 지붕 앞쪽 절반이 내려앉음
    def shed_break(blk):
        x, y, L = blk.pos
        if not in_shed(x, y):
            return False
        if x >= SX1 - 1 and y < SY0 + 8 and L >= 2 + (y - SY0) // 2:
            return True
        if blk.type == "column" and L >= 2:
            return True
        return blk.type == "slope" and blk.color == "red" and y < SY0 + 8
    take(shed_break)
    drop_unstable(g, removed)
    # 2) 본채 앞 오른쪽 모서리 무너짐 (창고 쪽, 카메라에 보임) - 계단형
    top = ROOF0 + (Y1 - Y0) // 2 - 1
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id not in g.blocks or not in_main(*blk.pos[:2]):
            continue
        dist = min(abs(c[0] - X1) + abs(c[1] - Y0) for c in blk.cells())
        cut = 15 - dist / 2.0 + rnd.uniform(-1, 1)
        if blk.layer >= top - cut:
            r = aging._try_remove(g, blk.id)
            if r: removed.append(r)
    # 3) 지붕 구멍 2개 (앞 경사, 뒤 경사)
    for hx, hy, rad in ((14, Y0 + 5, 4.6), (28, Y1 - 6, 3.6), (6, Y0 + 3, 2.6), (24, Y0 + 10, 2.4)):
        for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if blk.id not in g.blocks or blk.layer < ROOF0 or not in_main(*blk.pos[:2]):
                continue
            cs = blk.cells()
            bx = sum(c[0] for c in cs) / len(cs); by = sum(c[1] for c in cs) / len(cs)
            if (bx - hx) ** 2 + (by - hy) ** 2 < (rad + rnd.uniform(-0.7, 0.7)) ** 2:
                r = aging._try_remove(g, blk.id)
                if r: removed.append(r)
    # 4) 흩어진 빠진 자리 + 굴뚝 꼭대기 몇 개
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id not in g.blocks or blk.layer == 0:
            continue
        p = 0.05 * (0.6 + 0.8 * blk.layer / top)
        if blk.pos[0] <= 1 and blk.layer > CTOP - 4:
            p = 0.7
        if rnd.random() < p:
            r = aging._try_remove(g, blk.id)
            if r: removed.append(r)
    drop_unstable(g, removed)
    # 5) 창고 안 장작 일부도 쏟아짐
    logs = [blk for blk in g.blocks.values() if blk.color == "yellow" and in_shed(*blk.pos[:2])]
    logs.sort(key=lambda b: (-b.layer, b.pos[1]))
    for blk in logs[:int(len(logs) * 0.55)]:
        if blk.id in g.blocks and not st.collapse_set(g, blk.id) - {blk.id}:
            removed.append(g.remove(blk.id))
    drop_unstable(g, removed)
    # 남은 장작 더미(마당)도 무너뜨림
    for blk in [b for b in g.blocks.values() if b.color == "yellow" and b.pos[1] < Y0 and b.layer > 0]:
        if blk.id in g.blocks:
            removed.append(g.remove(blk.id))
    drop_unstable(g, removed)
    # 떨어진 블록 배치: 창고 잔해(지붕·장작) = 창고 앞과 오른쪽, 본채 잔해 = 무너진 모서리 앞
    ids = {b.id for b in removed}
    fallen = [orig[i] for i in sorted(ids) if i not in g.blocks]
    logs_f = [b for b in fallen if b.color == "yellow"]
    shed_f = [b for b in fallen if in_shed(*b.pos[:2]) and b.color != "yellow"]
    main_f = [b for b in fallen if b not in shed_f and b not in logs_f]
    rnd.shuffle(shed_f); rnd.shuffle(main_f); rnd.shuffle(logs_f)
    yard = lambda x, y: not in_main(x, y) and not (SX0 <= x <= SX1 and SY0 + 8 <= y <= SY1)
    # 창고 앞쪽 지붕은 제자리(창고 앞 절반)에 주저앉고, 장작은 창고 앞 마당으로 쏟아진다
    rest = heap(g, shed_f, 45, 18, 2.0, 2.0, rnd, yard, max_layer=8)
    rest = heap(g, logs_f + rest, 47, 11, 2.6, 2.2, rnd, yard, max_layer=7)
    rest = heap(g, main_f + rest, 37, 8, 3.2, 2.4, rnd, yard, max_layer=8)
    rest = heap(g, rest, 30, 6, 8.0, 3.0, rnd, yard, max_layer=5)
    if rest:
        raise SystemExit(f"떨어진 블록 {len(rest)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, new_steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    p = aging.AgingParams(seed=29, dirty=0.45, cracked=0.16)
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, len(fallen)


# ---------------- 부위 (SP) ----------------
PARTS = [
    ("roof_f", "지붕 앞"), ("roof_b", "지붕 뒤"), ("gable_l", "왼 박공"), ("gable_r", "오른 박공"),
    ("chimney", "굴뚝"), ("wall_f", "앞벽"), ("wall_b", "뒷벽"), ("wall_l", "왼벽"), ("wall_r", "오른벽"),
    ("base", "돌 기단"), ("inside", "작업장 바닥"), ("shed_roof", "창고 지붕"), ("shed", "장작 창고"), ("firewood", "장작"), ("yard", "마당"),
]


def classify(b):
    cs = b.cells()
    cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
    L = b.layer
    if b.color == "yellow" and b.type != "1x1":
        return "firewood"
    if cx < X0:
        return "chimney" if CY - 1 <= cy <= CY + 4 else "yard"
    if in_shed(cx, cy) or (SX0 <= cx <= SX1 + 0.5 and SY0 <= cy <= SY1 + 0.5):
        return "shed_roof" if b.type == "slope" and L > SWALL else "shed"
    if not (X0 <= cx <= X1 + 0.5 and Y0 <= cy <= Y1 + 0.5):
        return "yard"
    if L > WALL:
        if b.type in ("slope", "slope12"):
            return "roof_f" if cy < (Y0 + Y1 + 1) / 2 else "roof_b"
        return "gable_l" if cx < (X0 + X1 + 1) / 2 else "gable_r"
    if X0 + 2 <= cx <= X1 - 1 and Y0 + 2 <= cy <= Y1 - 1:
        return "inside"
    if L <= 1:
        return "base"
    if cy <= Y0 + 1.5:
        return "wall_f"
    if cy >= Y1 - 1.5:
        return "wall_b"
    if cx <= X0 + 1.5:
        return "wall_l"
    if cx >= X1 - 1.5:
        return "wall_r"
    return "yard"


def split_parts(blocks):
    groups = {k: [] for k, _ in PARTS}
    for b in blocks:
        groups[classify(b)].append(b.id)
    names = dict(PARTS)
    return [{"id": k, "name": names[k], "sp": 1, "blocks": sorted(v)} for k, v in groups.items() if v]


def main():
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    steps = build_new_a()
    old, nfallen = build_old(steps)
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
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
    print(f"old {len(old.blocks)}  new_A {len(steps)}  떨어진 블록 {nfallen}")
    print("색:", dict(Counter(b.color for b in steps)))
    print("종류:", dict(Counter(b.type for b in steps)))
    print("최고 단:", max(b.layer for b in steps), "/ old", max(b.layer for b in old.blocks.values()))


if __name__ == "__main__":
    main()
