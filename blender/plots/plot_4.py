"""부지 4 "2층 돌집" 생성기 (2026-12-22 사용자: 잡화점을 빼고 레퍼런스 사진 속 집으로 교체).

  python -I blender/plots/plot_4.py           -> export/plots/plot_4/{old,new_A,plot,parts}.json
  python -I blender/plots/plot_4.py --dry     -> 숫자만 출력 (export 안 함)
  python -I blender/plots/plot_4.py --photo <폴더>  -> 시안: 창 유리 + 짙은 지붕(slate_dark). <폴더>/plot_4 에만 쓴다.
      CLAUDE.md 6장(유리는 부지 10부터, 색 목록)과 달라서 사용자 결정 전에는 export/ 에 쓰지 않는다.

순수 Python (bpy 불필요). 시드 고정. 로컬 좌표: 정면(길) = -y.
이전 잡화점 생성기·데이터는 브랜치 claude/plot-4-general-store 에 보관.

형태 (사진 기준): 오른쪽 = 길 쪽으로 나온 가파른 박공 날개 (굵은 나무 박공널, 아치 창 + 꽃 상자, 1층 내민 창),
왼쪽 = 옆으로 누운 슬레이트 지붕 본채 (처마를 뚫고 올라온 창, 나무 포치), 왼쪽 끝 = 높은 돌 굴뚝, 벽을 타는 담쟁이,
앞마당 = 돌계단 + 판석 길 + 둥근 화단. 사진에 없는 뒷면은 같은 양식 (박공 + 아치 창, 지붕창).
폐허(old) = 재건 A 와 같은 블록 집합(종류·색·개수)을 무너뜨린 것 (자급).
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

PLOT = 4
TARGET = 3892
FW, FD = 72, 62
GX0, GX1, GY0, GY1 = 36, 69, 16, 55     # 박공 날개 34 x 40칸 (용마루 y 방향)
LX0, LX1, LY0, LY1 = 10, 35, 22, 45     # 본채 26 x 24칸 (용마루 x 방향)
WALL = 20                               # 벽 끝 단 (L0..L20 = 4.8 m). 지붕은 L21 부터 50도
CH = (4, 30, 9, 36)                     # 굴뚝 x0, y0, x1, y1
CH_TOP = 41
PY = 17                                 # 포치 기둥 줄 y
BAY = (44, 61, 13)                      # 내민 창 x0, x1, 앞면 y
MID = 52                                # 박공 가운데 왼쪽 칸 (대칭축 = 52|53)
DORM = (17, 27)                         # 처마를 뚫는 창 벽 x 범위
AGING_SEED = 44

PHOTO = "--photo" in sys.argv            # 시안 스위치 (기본 꺼짐)
SLATE, TRIM, DARK = "slate_dark" if PHOTO else "blue", "brown", "timber"
STONES = [("cream", 42), ("gray", 24), ("thatch", 16), ("butter", 13), ("pink", 5)]   # 꿀빛 막돌: 블록마다 섞음
LEAF = [("green", 70), ("bottle", 30)]
PAVE = [("gray", 65), ("cream", 35)]
FLOWERS = ["white", "pink", "white", "red", "butter", "pink"]

WALL_OPTS = [("1x4", 90), ("1x3", 90), ("1x2", 90), ("1x4", 0), ("1x3", 0), ("1x2", 0), ("1x1", 0)]
LONG_OPTS = [("1x6", 90), ("1x6", 0), ("1x4", 90), ("1x4", 0), ("1x3", 90), ("1x3", 0), ("1x2", 90), ("1x2", 0), ("1x1", 0)]
BIG_OPTS = [("1x6", 90), ("1x6", 0)] + WALL_OPTS
FLAT_OPTS = [("2x6", 0), ("2x6", 90), ("2x4", 0), ("2x4", 90), ("2x3", 0), ("2x3", 90), ("2x2", 0),
             ("1x4", 0), ("1x4", 90), ("1x3", 0), ("1x3", 90), ("1x2", 0), ("1x2", 90), ("1x1", 0)]


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


class Builder:
    def __init__(self):
        self.g = Grid()
        self.steps = []
        self.part = {}          # 블록 id -> 철거 부위 id
        self.cur = "yard"
        self.rnd = random.Random(4)

    def color(self, c):
        if isinstance(c, str):
            return c
        return self.rnd.choices([k for k, _ in c], [w for _, w in c])[0]

    def occ(self, x, y, layer):
        return (x, y, layer) in self.g.occ

    def put(self, t, x, y, layer, rot, c):
        b = Block(len(self.steps), t, self.color(c), (x, y, layer), rot)
        for cx, cy in b.cells():
            if self.occ(cx, cy, layer) or not (0 <= cx < FW and 0 <= cy < FD):
                return False
        self.g.place(b)
        self.steps.append(b)
        self.part[b.id] = self.cur
        return True

    def supported(self, b):
        if b.layer == 0:
            return True
        for x, y in b.bottom_contact():
            o = self.g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in self.g.blocks[o].top_contact():
                return True
        return False

    def fill(self, cells, layer, c, opts=WALL_OPTS, mix=False):
        """cells 의 빈칸을 opts 로 채운다. 받침 없는 블록은 놓지 않는다. 못 채운 칸은 돌려준다."""
        left = {(x, y) for x, y in cells if not self.occ(x, y, layer)}
        order = sorted(left, key=lambda q: (q[1], q[0]) if layer % 2 else (-q[1], -q[0]))
        for x, y in order:
            if (x, y) not in left:
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != "1x1"]
                self.rnd.shuffle(big)
                o = big + [q for q in o if q[0] == "1x1"]
            done = False
            for t, rot in o:
                w, d = Block(-1, t, "gray", (0, 0, 0), rot).size()
                # (x, y) 가 블록의 어느 끝이든 될 수 있게 두 방향으로 시도
                for ax, ay in {(x, y), (x - w + 1, y - d + 1)}:
                    b = Block(-1, t, "gray", (ax, ay, layer), rot)
                    cs = b.cells()
                    if all(q in left for q in cs) and self.supported(b):
                        if self.put(t, ax, ay, layer, rot, c):
                            left -= set(cs)
                            done = True
                            break
                if done:
                    break
        return left


def lintel(s, x0, x1, y, layer, c):
    """x 방향 한 줄 보 (긴 블록부터)."""
    s.fill({(x, y) for x in range(x0, x1 + 1)}, layer, c, [("1x6", 90), ("1x4", 90), ("1x3", 90), ("1x2", 90), ("1x1", 0)])


def arch_window(s, y, back):
    """박공의 아치 창 (8칸, 단 19..28): 나무 틀, 가운데 문설주, 위는 역경사로 둥글게."""
    a = MID - 3                                     # 49..56
    iy = y - 1 if back else y                       # 역경사(2칸 깊이)가 벽 안쪽으로 들어가게
    for L in range(19, 27):
        if L == 24:
            for x in (a, a + 4):
                s.put("1x4", x, y, L, 90, DARK)
            continue
        for x in (a, a + 7):
            s.put("1x1", x, y, L, 0, DARK)
        s.put("1x2", a + 3, y, L, 90, DARK)
    for L, k in ((27, 0), (28, 1)):
        s.put("slope_inv", a + k, iy, L, 90, DARK)
        s.put("slope_inv", a + 6 - k, iy, L, 270, DARK)
        s.put("1x2", a + 3, y, L, 90, DARK)
    s.put("1x6", a + 1, y, 29, 90, "cream")
    # 꽃 상자: 벽에 물린 3칸 깊이 받침 위에 꽃
    by = y if back else y - 2
    for x in range(a - 1, a + 9, 2):
        s.put("2x3", x, by, 17, 0, TRIM)
    fy = (y + 1, y + 2) if back else (y - 2, y - 1)
    for x in range(a - 1, a + 9):
        for yy in fy:
            s.put("1x1", x, yy, 18, 0, s.rnd.choice(["green", "green", "white", "pink", "white"]))
    open_ = {(x, L) for x in range(a, a + 8) for L in range(19, 27)}
    open_ |= {(x, 27) for x in range(a, a + 8)} | {(x, 28) for x in range(a + 1, a + 7)}
    return open_


def window(s, axis, fixed, a, lo, hi, n=5):
    """벽 창: n칸 (가운데 문설주), 단 lo..hi, 위 나무 인방. 비울 칸 {(x, y, L)} 을 돌려준다."""
    P = (lambda t: (t, fixed)) if axis == "x" else (lambda t: (fixed, t))
    rot = 90 if axis == "x" else 0
    for L in range(lo, hi + 1):
        s.put("1x1", *P(a + n // 2), L, 0, DARK)
    s.put("1x6", *P(a - (6 - n) // 2 if n < 6 else a), hi + 1, rot, TRIM)
    return {(*P(t), L) for t in range(a, a + n) for L in range(lo, hi + 1)}


def bay_window(s):
    x0, x1, yf = BAY
    s.cur = "bay"
    posts = [x0, x0 + 3, x0 + 6, x0 + 11, x0 + 14, x1]
    sides = [(x0, y) for y in range(yf + 1, GY0)] + [(x1, y) for y in range(yf + 1, GY0)]
    front = {(x, yf) for x in range(x0, x1 + 1)}
    for L in (0, 1):
        s.fill(front | set(sides), L, STONES, WALL_OPTS, mix=True)
    for L in range(2, 12):
        if L == 8:                                    # 가로 창살 (기둥 사이에 걸치므로 기둥보다 먼저)
            lintel(s, x0 + 1, x1 - 1, yf, L, DARK)
        for x in posts:
            s.put("1x1", x, yf, L, 0, TRIM if x in (x0, x1) else DARK)
        for x in (x0, x1):
            s.put("1x1", x, GY0 - 1, L, 0, TRIM)
    # 12단: 창 머리, 13단: 벽까지 물린 판, 14단: 1칸 내민 처마 판
    lintel(s, x0, x1, yf, 12, TRIM)
    for x in (x0, x1):
        s.put("1x2", x, yf + 1, 12, 0, TRIM)
    for x in range(x0, x1 + 1, 2):
        s.put("2x4", x, yf, 13, 0, TRIM)
    for x in range(x0 - 1, x1 + 2, 2):
        s.put("2x4", x, yf - 1, 14, 0, DARK if x % 4 else TRIM)


def porch(s):
    s.cur = "porch"
    # 마루 (2단 테두리 + 판자)
    for L in (0, 1):
        s.fill({(x, 16) for x in range(LX0, LX1 + 1)} | {(LX0, y) for y in range(17, 22)}, L, STONES, BIG_OPTS, mix=True)
        s.fill({(x, 21) for x in range(LX0 + 1, LX1 + 1)}, L, STONES, [("1x6", 90), ("1x4", 90), ("1x3", 90), ("1x2", 90), ("1x1", 0)])
    for x in range(LX0, LX1 + 1, 2):
        s.put("2x6", x, 16, 2, 0, TRIM)
    posts = [LX0, 18, 27, LX1]
    for L in range(3, 11):
        for x in posts:
            s.put("1x1", x, PY, L, 0, TRIM)
    # 둥근 버팀대: 끝 기둥은 역경사 두 단, 가운데 기둥은 까치발
    s.put("slope_inv", LX0, PY, 10 + 1, 90, TRIM)
    s.put("slope_inv", LX1 - 1, PY, 11, 270, TRIM)
    for x in (18, 27):
        s.put("1x3", x - 1, PY, 11, 90, TRIM)
    for x, t in ((LX0, "1x6"), (LX0 + 6, "1x6"), (LX0 + 12, "1x6"), (LX0 + 18, "1x4"), (LX0 + 22, "1x4")):
        s.put(t, x, PY, 12, 90, TRIM)
    # 지붕 (완만): 판자 13단 (벽에 물림) + 슬레이트 3줄
    for x in range(LX0, LX1 + 1, 2):
        s.put("2x6", x, PY, 13, 0, TRIM)
    for x in range(LX0, LX1 + 1, 2):
        s.put("2x4", x, 18, 14, 0, SLATE)
        s.put("2x2", x, 20, 15, 0, SLATE)
        for k in range(3):
            s.put("slope", x, 16 + 2 * k, 14 + k, 0, SLATE)
    # 돌계단
    for x in range(18, 28, 2):
        s.put("2x4", x, 12, 0, 0, PAVE)
        s.put("2x2", x, 14, 1, 0, PAVE)


def door_group(s):
    """포치 안 현관: 유리문 + 양옆 창 (x 17..28, 단 3..11)."""
    for L in range(3, 12):
        for x, c in ((17, TRIM), (20, TRIM), (25, TRIM), (28, TRIM)):
            s.put("1x1", x, LY0, L, 0, c)
        if L in (3, 7, 11):
            s.put("1x4", 21, LY0, L, 90, DARK)
        else:
            s.put("1x1", 21, LY0, L, 0, DARK)
            s.put("1x1", 24, LY0, L, 0, DARK)
    lintel(s, 17, 28, LY0, 12, DARK)
    return {(x, LY0, L) for x in range(17, 29) for L in range(3, 12)}


def chimney(s):
    s.cur = "chimney"
    x0, y0, x1, y1 = CH
    for L in range(0, CH_TOP + 1):
        # 아래는 넓은 어깨, 위는 좁은 몸통
        yy0, yy1 = (y0 - 2, y1 + 2) if L <= 9 else ((y0 - 1, y1 + 1) if L == 10 else (y0, y1))
        out = rect(x0, yy0, x1, yy1)
        ring = {(x, y) for x, y in out if x in (x0, x1) or y in (yy0, yy1)}
        if L in (10, 11):                            # 어깨 턱을 받치는 속 채움
            ring = out
            s.fill(ring, L, STONES, FLAT_OPTS)
            continue
        if L == CH_TOP - 1:
            s.fill(ring | rect(x0 + 1, yy0 + 1, x1 - 1, yy1 - 1), L, "gray", FLAT_OPTS)
            continue
        if L == CH_TOP:
            s.fill(rect(x0 + 1, y0 + 1, x1 - 1, y1 - 1), L, DARK, FLAT_OPTS)
            continue
        s.fill(ring, L, STONES, LONG_OPTS, mix=L % (4 if PHOTO else 2) == 0)


def dormer(s, back):
    """처마를 뚫고 올라온 창 (단 17..23) + 나무 처마 판."""
    x0, x1 = DORM
    y = LY1 if back else LY0
    d = -1 if back else 1
    s.cur = "dormer_b" if back else "dormer_f"
    opening = set()
    for L in range(17, 24):
        for x in (x0 + 2, x0 + 5, x0 + 8):
            s.put("1x1", x, y, L, 0, TRIM if x != x0 + 5 else DARK)
        opening |= {(x, y, L) for x in range(x0 + 2, x0 + 9)}
    return opening


def dormer_top(s, back):
    """지붕창 윗부분 (벽이 다 선 뒤): 옆 볼, 인방, 나무 처마 판, 슬레이트."""
    x0, x1 = DORM
    y = LY1 if back else LY0
    d = -1 if back else 1
    s.cur = "dormer_b" if back else "dormer_f"
    for k in range(4):                                # 옆 볼
        for x in (x0, x1):
            ys = [y + d * j for j in range(0, k + 1)]
            s.fill({(x, q) for q in ys}, WALL + 1 + k, STONES, [("1x4", 0), ("1x3", 0), ("1x2", 0), ("1x1", 0)])
        if WALL + 1 + k < 24:
            s.fill({(x, y) for x in (x0 + 1, x1 - 1)}, WALL + 1 + k, STONES)
    lintel(s, x0 + 1, x1 - 1, y, 24, DARK)
    yy = y - 4 if back else y - 1                     # 처마 판 6칸 깊이 (앞으로 1칸 내밈)
    for x in range(x0 - 1, x1 + 1, 2):
        s.put("2x6", x, yy, 25, 0, DARK)
    for x in range(x0 - 1, x1 + 1, 2):
        s.put("slope", x, y if back else y - 1, 26, 180 if back else 0, SLATE)
        s.put("2x3", x, y - 3 if back else y + 1, 26, 0, SLATE)


def glaze(s, void):
    """창과 문의 빈칸에 유리 블록. 내민 창은 앞면과 옆면에 넣고 그 뒤 벽 구멍은 비워 둔다."""
    x0, x1, yf = BAY
    cells = {q for q in void if not (q[1] == GY0 and q[2] <= 12)}
    cells |= {(x, yf, L) for x in range(x0 + 1, x1) for L in range(2, 12)}
    cells |= {(x, yf + 1, L) for x in (x0, x1) for L in range(2, 12)}
    for L in sorted({q[2] for q in cells}):
        layer = {(x, y) for x, y, k in cells if k == L}
        for part, sel in (("bay", lambda x, y: y in (yf, yf + 1)), ("gable_f", lambda x, y: y == GY0), ("wall_f", lambda x, y: y == LY0),
                          ("wall_r", lambda x, y: x == GX1), ("wall_l", lambda x, y: x in (LX0, GX0)), ("wall_b", lambda x, y: True)):
            s.cur = part
            s.fill({q for q in layer if sel(*q)}, L, "glass", [("1x4", 90), ("1x2", 90), ("1x2", 0), ("1x1", 0)])


def house(target=None):
    s = Builder()
    void = set()                                      # 비울 칸 (창·문)
    chimney(s)
    bay_window(s)
    void |= {(x, GY0, L) for x in range(BAY[0] + 1, BAY[1]) for L in range(2, 13)}
    porch(s)
    s.cur = "wall_f"
    void |= door_group(s)
    void |= window(s, "x", LY0, 11, 6, 10)
    void |= window(s, "x", LY0, 30, 6, 10)
    void |= dormer(s, False)
    void |= dormer(s, True)
    s.cur = "gable_f"
    void |= {(x, GY0, L) for x, L in arch_window(s, GY0, False)}
    s.cur = "gable_b"
    void |= {(x, GY1, L) for x, L in arch_window(s, GY1, True)}

    # --- 뒤·옆 창과 뒷문 ---
    s.cur = "wall_b"
    for a in (13, 26):
        void |= window(s, "x", LY1, a, 5, 10)
    for L in range(2, 12):                            # 뒤 박공 1층 유리문 (사진 앞면 내민 창과 같은 나눔)
        if L == 8:
            lintel(s, 45, 60, GY1, L, DARK)
        for x in (44, 47, 50, 55, 58, 61):
            s.put("1x1", x, GY1, L, 0, TRIM if x in (44, 61) else DARK)
    lintel(s, 44, 61, GY1, 12, TRIM)
    void |= {(x, GY1, L) for x in range(44, 62) for L in range(2, 12)}
    s.cur = "wall_r"
    # 시안은 유리에 쓸 블록을 내려고 옆 창 수를 줄인다 (총 3,892 유지)
    for a in (22, 33, 44):
        if not PHOTO or a != 33:
            void |= window(s, "y", GX1, a, 5, 10)
        if not PHOTO or a == 33:
            void |= window(s, "y", GX1, a, 14, 18)
    if not PHOTO:
        void |= window(s, "y", GX0, 49, 5, 10)
    s.cur = "wall_l"
    if not PHOTO:
        void |= window(s, "y", LX0, 24, 5, 10)
    void |= window(s, "y", LX0, 39, 5, 10)
    void |= window(s, "y", LX0, 24, 14, 18)
    void |= window(s, "y", LX0, 39, 14, 18)
    # 벽등 (박공 오른쪽)
    s.cur = "gable_f"
    s.put("1x2", 65, GY0 - 1, 8, 0, DARK)
    s.put("1x1", 65, GY0 - 1, 9, 0, "yellow")
    s.put("1x2", 65, GY0 - 1, 10, 0, DARK)
    # 박공널을 받치는 처마 도리: 벽 끝 단에서 앞뒤로 2칸 나온다
    for x in (GX0, GX1 - 1):
        s.put("2x4", x, GY0 - 2, WALL, 0, TRIM)
        s.put("2x4", x, GY1 - 1, WALL, 0, TRIM)

    # --- 벽 ---
    gf = {(x, GY0) for x in range(GX0, GX1 + 1)}
    gb = {(x, GY1) for x in range(GX0, GX1 + 1)}
    gr = {(GX1, y) for y in range(GY0, GY1 + 1)}
    gl = {(GX0, y) for y in range(GY0, GY1 + 1)}
    lf = {(x, LY0) for x in range(LX0, LX1 + 1)}
    lb = {(x, LY1) for x in range(LX0, LX1 + 1)}
    ll = {(LX0, y) for y in range(LY0, LY1 + 1)}
    inner = {(GX0, y) for y in range(LY0 + 1, LY1)}   # 두 날개 사이 속벽 (지붕 받침)
    for L in range(0, WALL + 1):
        for name, cells in (("wall_f", gf | lf), ("wall_b", gb | lb), ("wall_r", gr), ("wall_l", ll), ("inside", inner), ("wall_l", gl)):
            s.cur = name
            cells = {q for q in cells if (*q, L) not in void}
            if name == "inside":
                if 1 <= L <= 9:
                    cells -= {(GX0, y) for y in range(31, 36)}
                elif L == 10:
                    s.put("1x6", GX0, 30, L, 0, DARK)
                s.fill(cells, L, STONES, BIG_OPTS)
                continue
            if L == WALL:                             # 처마 밑 나무 보
                eave = {q for q in cells if q in lf | lb | gr or (q in gf | gb and (q[0] <= GX0 + 5 or q[0] >= GX1 - 5))}
                s.fill(eave, L, TRIM, BIG_OPTS)
            s.fill(cells, L, STONES, WALL_OPTS if name == "wall_f" and not PHOTO else LONG_OPTS, mix=(L % 4 == 0 if PHOTO else name == "wall_f" or L % 3 == 0) and not (PHOTO and name in ("wall_b", "wall_r")))

    dormer_top(s, False)
    dormer_top(s, True)
    if PHOTO:
        glaze(s, void)

    # --- 박공 날개 지붕 (용마루 y 방향). 앞뒤 2칸 내밈, 끝 줄은 나무 박공널 ---
    k = 0
    while GX0 - 1 + k + 1 < GX1 - k:
        L = WALL + 1 + k
        xl, xr = GX0 - 1 + k, GX1 - k
        for y in range(GY0 - 2, GY1 + 2, 2):
            edge = y in (GY0 - 2, GY1 + 1)
            c = TRIM if edge else SLATE
            s.cur = "roof_gl"
            s.put("slope", xl, y, L, 270, c)
            s.cur = "roof_gr"
            s.put("slope", xr, y, L, 90, c)
        if xr - xl > 5:                               # 박공널 아래 두께 (한 단씩 물고 올라간다)
            for y, nm in ((GY0 - 2, "gable_f"), (GY1 + 1, "gable_b")):
                s.cur = nm
                s.put("2x2", xl + 2, y, L, 0, TRIM)
                s.put("2x2", xr - 2, y, L, 0, TRIM)
        for y, nm in ((GY0, "gable_f"), (GY1, "gable_b")):
            s.cur = nm
            cells = {(x, y) for x in range(xl + 2, xr) if (x, y, L) not in void}
            if L >= 31:                               # 꼭대기 나무 기둥
                s.put("1x2", MID, y, L, 90, TRIM)
            s.fill(cells, L, STONES, LONG_OPTS if PHOTO and nm == "gable_b" else WALL_OPTS, mix=not (PHOTO and nm == "gable_b"))
        k += 1
    top_g = WALL + 1 + k
    s.cur = "roof_gr"
    s.fill(rect(xl + 1, GY0 - 2, xr, GY1 + 2), top_g, SLATE, [("2x6", 0), ("2x4", 0), ("2x2", 0), ("1x2", 90)])

    # --- 본채 지붕 (용마루 x 방향). 오른쪽은 박공 날개 지붕에 파고든다 ---
    k = 0
    while LY0 - 1 + k + 1 < LY1 - k:
        L = WALL + 1 + k
        yf, yb = LY0 - 1 + k, LY1 - k
        for y, rot, nm in ((yf, 0, "roof_lf"), (yb, 180, "roof_lb")):
            s.cur = nm
            xe = GX0 - 2 + k
            runs = [(LX0 - 1, DORM[0] - 2), (DORM[1] + 1, xe)] if L <= 25 else [(LX0 - 1, xe)]
            for xa, xb in runs:                       # 양 끝부터 2칸 경사, 남는 1칸은 왼쪽 끝 다음 자리
                if xa == LX0 - 1:
                    s.put("slope", xa, y, L, rot, TRIM)
                    xa += 2
                if (xb - xa + 1) % 2:
                    s.put("slope12", xa, y, L, rot, SLATE)
                    xa += 1
                for x in range(xa, xb, 2):
                    s.put("slope", x, y, L, rot, SLATE)
        s.cur = "gable_l"
        s.fill({(LX0, y) for y in range(yf + 2, yb)}, L, STONES, LONG_OPTS if PHOTO else WALL_OPTS, mix=not PHOTO)
        k += 1
    top_l = WALL + 1 + k
    s.cur = "roof_lf"
    s.fill(rect(LX0 - 1, yf + 1, GX0 - 2 + k, yb), top_l, SLATE, [("2x6", 90), ("2x4", 90), ("2x2", 0), ("1x2", 0)])

    garden(s)
    if target:
        finish_count(s, target)
    return s, top_g


def garden(s):
    """담쟁이, 판석 길, 둥근 화단, 풀숲."""
    s.cur = "ivy"
    r = random.Random(11)
    IV = [("1x4", 90), ("1x3", 90), ("1x2", 90)] + [("1x1", 0)] if PHOTO else [("1x3", 90), ("1x2", 90), ("1x2", 90), ("1x1", 0)]

    def ivy_h(x):                                     # 앞 박공 벽 담쟁이 높이 (사진: 창 왼쪽이 가장 높고 오른쪽은 낮다)
        if x <= 48:
            return 27 - abs(x - 45) * 1.1
        if x <= 56:
            return 16.4
        return 22.5 - abs(x - 60) * 0.9
    jit = {x: r.uniform(-1.6, 1.2) for x in range(FW)}
    for L in range(0, 28):
        cells = set()
        for x in range(GX0, GX1):
            if L > ivy_h(x) + jit[x]:
                continue
            low = 41 + 1.5 * math.sin(L * 0.9)        # 땅에서 올라오는 줄기는 내민 창 왼쪽까지만
            if L <= 14 and x > low:
                continue
            if 49 <= x <= 56 and L >= 17:
                continue
            if r.random() < 0.13:
                continue
            cells.add((x, GY0 - 1))
        s.fill(cells, L, LEAF, IV, mix=True)
    # 포치 지붕 오른쪽 위로 넘어간 덩굴 (본채 벽)
    for L in range(15, 20):
        s.fill({(x, LY0 - 1) for x in range(28 + (L - 15) // 2, LX1 + 1) if r.random() < 0.85}, L, LEAF, IV, mix=True)
    # 뒤 박공 오른쪽(사진 앞면과 대칭) 담쟁이
    for L in range(0, 25):
        s.fill({(x, GY1 + 1) for x in range(63, GX1 + 1) if L <= 24 - abs(x - 67) * 2.6 + jit[x] and r.random() > 0.12}, L, LEAF, IV, mix=True)
    # 굴뚝·왼벽 아래 덩굴
    for L in range(0, 13):
        s.fill({(LX0 - 1, y) for y in range(LY0, 28) if L <= 12 - abs(y - 25) * 2.2 + r.uniform(-1, 1)}, L, LEAF,
               [("1x3", 0), ("1x2", 0), ("1x1", 0)], mix=True)

    s.cur = "path"
    bx, by, brx, bry = 40.0, 6.0, 7.0, 4.2            # 둥근 화단
    ell = lambda x, y, g=0.0: ((x + 0.5 - bx) / (brx + g)) ** 2 + ((y + 0.5 - by) / (bry + g)) ** 2
    path = set()
    for x in range(FW):
        for y in range(0, 12):
            cx = 22.5 + 3.0 * math.sin((12 - y) / 12 * 1.4)
            if abs(x + 0.5 - cx) < 4.6 + (12 - y) * 0.25:
                path.add((x, y))
            if 1.12 < ell(x, y) and ell(x, y, 3.2) < 1:
                path.add((x, y))
    path = {q for q in path if ell(*q) > 1.12}
    # 판석: 크기가 다른 돌 사이에 줄눈 (블록을 놓고 오른쪽·뒤쪽 한 칸을 비움)
    left = {q for q in path if q[1] < 12}
    spots = sorted(path)
    r.shuffle(spots)                                  # 줄 맞추지 않고 흩어 놓는다
    for x, y in spots:
        if (x, y) not in left:
            continue
        opts = [("2x4", 90), ("2x3", 90), ("2x3", 0), ("2x4", 0), ("2x2", 0)]
        r.shuffle(opts)
        for t, rot in opts:
            cs = Block(-1, t, "gray", (x, y, 0), rot).cells()
            if all(q in left for q in cs) and s.put(t, x, y, 0, rot, PAVE):
                left -= set(cs)
                if r.random() < 0.5:                  # 줄눈
                    left -= {(max(q[0] for q in cs) + 1, q[1]) for q in cs}
                break

    s.cur = "garden"
    GO = [("2x4", 90), ("2x3", 0), ("2x2", 0), ("2x3", 90), ("2x4", 0)]
    disc = {(x, y) for x in range(FW) for y in range(0, 13) if ell(x, y) <= 1.0}
    s.fill(disc, 0, "bottle", FLAT_OPTS)
    s.fill({q for q in disc if ell(*q) <= 0.8}, 1, LEAF, GO, mix=True)
    # 풀숲: 집 아래와 앞마당 양쪽 (낮은 덤불 1~3단)
    beds = rect(0, 0, 14, 13) | rect(50, 0, 71, 10) | rect(62, 11, 71, 14) | rect(37, 12, 42, 14) | rect(29, 12, 36, 14)
    beds |= rect(0, 14, 3, 40) | rect(4, 14, 8, 26) | rect(70, 15, 71, 50) | rect(12, 47, 34, 49)
    lump = lambda x, y: (math.sin(x * 0.55 + 1.3) + math.sin(y * 0.7 + x * 0.21) + 2) / 4
    beds = {q for q in beds if q not in path and lump(*q) > 0.24}
    s.fill(beds, 0, LEAF, FLAT_OPTS)
    s.fill({q for q in beds if lump(*q) > 0.5}, 1, LEAF, GO, mix=True)
    s.fill({q for q in beds if lump(*q) > 0.76}, 2, LEAF, GO, mix=True)
    # 포치 화분
    s.cur = "porch"
    for x in (12, 15, 30, 33):
        s.put("2x2", x, 18, 3, 0, "red" if x in (15, 30) else "cream")
        s.put("2x2", x, 18, 4, 0, "green")
        s.put("1x1", x, 18, 5, 0, "white")
        s.put("1x1", x + 1, 19, 5, 0, "green")
    s.beds = beds | disc


def finish_count(s, target):
    """꽃(1x1) 개수로 총 블록 수를 맞춘다."""
    n = target - len(s.steps)
    if n < 0:
        raise SystemExit(f"블록이 {-n}개 많다")
    s.cur = "garden"
    r = random.Random(8)
    tops = []
    for x, y in sorted(s.beds):
        L = 0
        while s.occ(x, y, L):
            L += 1
        if 0 < L < 5:
            tops.append((x, y, L))
    r.shuffle(tops)
    # 가까이 모여 피게: 덩어리 중심에 가까운 자리부터
    seeds = [(r.uniform(0, 14), r.uniform(0, 13)) for _ in range(7)] + [(r.uniform(50, 71), r.uniform(0, 12)) for _ in range(7)] + [(40, 6)] * 1
    tops.sort(key=lambda q: min(math.hypot(q[0] - a, q[1] - b) for a, b in seeds) + r.uniform(0, 2.5))
    for x, y, L in tops:
        if len(s.steps) >= target:
            break
        i = min(range(len(seeds)), key=lambda j: math.hypot(x - seeds[j][0], y - seeds[j][1]))
        s.put("1x1", x, y, L, 0, FLOWERS[i % len(FLOWERS)] if r.random() < 0.7 else "green")
    if len(s.steps) != target:
        raise SystemExit(f"꽃 자리가 모자라다: {len(s.steps)}/{target}")


# ---------------------------------------------------------------- 폐허
def remove_where(g, pred):
    """조건에 맞는 블록을 위에서부터 뺀다. 빼면 무너지는 블록은 남긴다."""
    n = 0
    for blk in sorted(g.blocks.values(), key=lambda b: (-b.layer, b.id)):
        if pred(blk) and aging._try_remove(g, blk.id):
            n += 1
    return n


def place_piles(g, blocks, orig, rnd, max_layer=8):
    """떨어진 블록을 원래 자리 아래 바닥(실내 포함)에 무더기로 쌓는다."""
    failed = []
    for b in sorted(blocks, key=lambda b: orig[b.id].layer):
        cs = orig[b.id].cells()
        ox = sum(c[0] for c in cs) / len(cs)
        oy = sum(c[1] for c in cs) / len(cs)
        spread, done = 1.5, False
        for _ in range(600):
            px, py = int(round(ox + rnd.gauss(0, spread))), int(round(oy + rnd.gauss(0, spread)))
            spread = min(spread * 1.01, 10)
            rot = rnd.choice((0, 90, 180, 270))
            for L in range(max_layer + 1):
                nb = Block(b.id, b.type, b.color, (px, py, L), rot)
                cells = nb.cells()
                if not all(0 <= x < FW and 0 <= y < FD for x, y in cells):
                    break
                if any((x, y, L) in g.occ for x, y in cells):
                    continue
                if L > 0 and not any((x, y, L - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, L - 1)]].top_contact()
                                     for x, y in nb.bottom_contact()):
                    break
                g.place(nb)
                done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def build_old():
    s, top = house(TARGET)
    g = s.g
    orig = {b.id: b for b in s.steps}
    rnd = random.Random(AGING_SEED)
    cx = lambda b: sum(c[0] for c in b.cells()) / len(b.cells())
    cy = lambda b: sum(c[1] for c in b.cells()) / len(b.cells())
    # 1) 굴뚝 위쪽이 부러짐 (들쭉날쭉)
    remove_where(g, lambda b: cx(b) < LX0 - 0.5 and b.layer >= 29 + (cy(b) - CH[1]) * 0.7 + rnd.uniform(-1, 1))
    # 2) 박공 오른쪽 앞 모서리가 계단식으로 무너짐
    remove_where(g, lambda b: b.layer >= 7 + (abs(cx(b) - GX1) + abs(cy(b) - GY0)) * 0.72 + rnd.uniform(-1.2, 1.2) and cx(b) > MID - 6)
    # 3) 박공 용마루 가운데가 내려앉음
    remove_where(g, lambda b: 28 <= cy(b) <= 46 and cx(b) > GX0 and b.layer >= top - 8 + abs(cy(b) - 37) * 0.8 + rnd.uniform(-1.3, 1.3))
    # 4) 본채 지붕 왼쪽 앞에 큰 구멍, 포치 지붕 왼쪽 붕괴
    remove_where(g, lambda b: b.layer > WALL and math.hypot(cx(b) - 14, (cy(b) - 28) * 1.1) < 6.5 + rnd.uniform(-1, 1))
    remove_where(g, lambda b: 10 <= b.layer <= 17 and cy(b) < LY0 - 0.5 and LX0 - 1 <= cx(b) < 20 + rnd.uniform(-2, 2))
    # 5) 꽃·화분·꽃 상자는 대부분 쓰러짐
    remove_where(g, lambda b: s.part[b.id] in ("garden",) and b.type == "1x1" and rnd.random() < 0.6)
    remove_where(g, lambda b: b.layer == 18 and b.type == "1x1" and rnd.random() < 0.7)
    # 6) 흩어진 빈자리·지붕 구멍
    p = aging.AgingParams(seed=AGING_SEED, fallen_ratio=0.0, collapse_corners=0, roof_holes=3, roof_hole_r=3.6, holes=0.04)
    aging.ruin(g, p, (LX0, GY0, GX1, GY1), (FW, FD))
    missing = [orig[i] for i in orig if i not in g.blocks]
    failed = place_piles(g, missing, orig, rnd)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    aging.assign_conditions(g, p)
    fallen = {b.id for b in missing}
    h, part = Grid(), {}
    for n, b in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, b.type, b.color, b.pos, b.rot, b.condition, b.glued))
        part[n] = "fallen" if b.id in fallen else s.part[b.id]
    sb = st.compute_supported_by(h)
    for b in h.blocks.values():
        b.supported_by = sb[b.id]
    return h, part, len(missing)


def camera(pj):
    """전/후 카메라: 사진과 같은 왼쪽 앞 3/4. 부지 로컬(m) -> 월드 (render_compare.to_local 의 역)."""
    pos, tgt = (-2.5, -7.5, 2.8), (6.6, 5.0, 3.7)   # 작업장 모서리에 안 가리는 자리
    a = math.radians(pj["facing"] - 180)
    w, d = FW * 0.19, FD * 0.19

    def world(p):
        x, y = p[0] - w / 2, p[1] - d / 2
        return [round(pj["center_m"][0] + x * math.cos(a) + y * math.sin(a), 2),
                round(pj["center_m"][1] - x * math.sin(a) + y * math.cos(a), 2), round(p[2] + pj["base_z_m"], 2)]
    p, t = world(pos), world(tgt)
    dx, dy, dz = (t[i] - p[i] for i in range(3))
    rot = [round(90 + math.degrees(math.atan2(dz, math.hypot(dx, dy))), 2), 0.0, round(math.degrees(math.atan2(-dx, dy)), 2)]
    return {"pos": p, "rot": rot, "target": t, "fov": 50}


PARTS = [("roof_gl", "박공 지붕 왼쪽"), ("roof_gr", "박공 지붕 오른쪽"), ("roof_lf", "본채 지붕 앞"), ("roof_lb", "본채 지붕 뒤"),
         ("dormer_f", "앞 지붕창"), ("dormer_b", "뒤 지붕창"), ("chimney", "굴뚝"),
         ("gable_f", "앞 박공"), ("gable_b", "뒤 박공"), ("gable_l", "왼쪽 박공"),
         ("bay", "내민 창"), ("porch", "포치"), ("ivy", "담쟁이"),
         ("wall_f", "앞벽"), ("wall_b", "뒷벽"), ("wall_l", "왼벽"), ("wall_r", "오른벽"), ("inside", "속벽"),
         ("garden", "정원"), ("path", "판석 길"), ("fallen", "떨어진 블록")]


def main():
    dry = "--dry" in sys.argv
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    src = out / "plot.json"
    if PHOTO:
        out = Path(sys.argv[sys.argv.index("--photo") + 1]).resolve() / f"plot_{PLOT}"
    s, top = house(None if dry else TARGET)
    order = sorted(s.steps, key=lambda b: (b.layer, min(abs(b.pos[0] - GX0), abs(b.pos[0] - GX1), abs(b.pos[1] - GY0), abs(b.pos[1] - GY1)),
                                           b.pos[0], b.pos[1]))
    steps = [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]
    bad = st.unstable_blocks(s.g)
    print(f"new_A {len(steps)} (목표 {TARGET})  꼭대기 단 {top} ({(top + 1) * 0.228:.1f} m)  떠 있는 블록 {len(bad)}")
    print("부위:", dict(Counter(s.part.values())))
    print("색:", dict(Counter(b.color for b in steps).most_common()))
    print("종류:", dict(Counter(b.type for b in steps).most_common()))
    for i in bad[:12]:
        print("  떠 있음:", s.part[i], s.g.blocks[i].type, s.g.blocks[i].pos)
    if dry:
        return
    ok, i = st.build_order_stable(steps)
    assert not bad and ok, f"재건 순서 지지 실패 {i}"
    old, part, moved = build_old()
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    assert supply == demand, "자급 실패"
    print(f"old {len(old.blocks)}  떨어진 블록 {moved}")
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps), "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = json.loads(src.read_text(encoding="utf-8"))
    pj.update({"name": "2층 돌집", "supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True,
               "target_blocks": TARGET, "cam_before_after": camera(pj)})
    save_json(out / "plot.json", pj)
    save_json(out / "parts.json", {"plot": PLOT, "parts": [
        {"id": k, "name": nm, "sp": 1, "blocks": sorted(i for i, q in part.items() if q == k)}
        for k, nm in PARTS if k in part.values()]})


if __name__ == "__main__":
    main()
