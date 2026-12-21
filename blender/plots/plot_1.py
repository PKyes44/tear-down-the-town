"""부지 1 "마구간" 생성기 v2 (2026-12-20 영국 시골 마을 지침, design/BUILDING_BRIEF.md).

  python -I blender/plots/plot_1.py   -> export/plots/plot_1/{old,new_A,parts}.json + plot.json 의 supply·variants 갱신

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
고정: 부지 42x38칸, 정면 = 로컬 -y (plot.json facing 90 = 동쪽 길), 1,168블록 (부지 곡선).
지침: 건물이 부지 약 70%, 정면을 길 쪽 가장자리에 붙임, 2층(마구간 + 건초 다락), 가파른 맞배지붕(50°) + 처마 1칸,
      굴뚝 1개, 앞 지붕의 건초 다락 박공(도머) + 용마루 환기탑, 벽 한 겹.
색 = blender/town/recolor.py v6 부지 1: 붉은 벽돌(barn_red) + 크림 창틀·돌림띠, 기와(red), 돌 기단(gray).
폐허(old) 블록 집합 = 재건 A 블록 집합 (철거한 블록 그대로 재건). 폐허: 지붕 왼쪽이 안으로 내려앉고,
      왼 앞 모서리 2층과 환기탑·굴뚝 윗부분이 무너짐. 떨어진 블록은 집 안과 뒷마당에 쌓임.
로컬 격자: x 0..41, y 0..37. 배치 변환은 blender/town/export_plots.local_origin.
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

PLOT = 1
TARGET = 1168
FW, FD = 42, 38

# 색 (recolor.py v6 부지 1)
BRICK, TRIM, ROOF_C, STONE_C, TIMBER = "barn_red", "cream", "red", "gray", "timber"
LEAF_C, FLOWER_C, HAY_C = "green", "white", "yellow"

# 본채 (벽 한 겹). 정면 y = YG (길 쪽), 뒷벽 y = Y1
X0, X1 = 3, 38            # 36칸 (6.8 m)
YG, Y1 = 2, 27            # 26칸 (4.9 m)
G_TOP = 8                 # 1층 벽 꼭대기 단 (0 = 돌 기단)
BAND = 9                  # 크림 돌림띠
U_TOP = 16                # 2층(건초 다락) 벽 꼭대기 -> 벽 17단 (3.9 m)
ROOF0 = U_TOP + 1
MIR = X0 + X1             # 좌우 대칭: 폭 w 인 것의 시작 a <-> MIR - a - (w - 1)

# 1층: 창 4칸 | 마구간 문 4칸 | 큰 마차 문 8칸 | 마구간 문 | 창
WIN_G = [5, MIR - 5 - 3]
SDOOR = [11, MIR - 11 - 3]
CDOOR = (17, 24)
WIN_U = [6, 11, MIR - 11 - 3, MIR - 6 - 3]     # 2층 앞 창
WIN_B = [8, MIR - 8 - 3]                         # 뒷벽 창 (1·2층)
WIN_S = [12]                                     # 옆벽 창 (y 시작)

# 건초 다락 박공 (앞 지붕 가운데, 마차 문 위)
DX0, DX1 = 17, 24         # 볼(옆벽) x. 지붕은 1칸씩 처마 (16..25)
DE = ROOF0 + 4            # 박공 볼(옆벽) 꼭대기 단
HAY = (19, 22, 11)        # 2층 건초 문 x 범위와 시작 단 (인방 = U_TOP)
CHIM = (X1 - 1, 12)       # 굴뚝 2x4 (x, y): 오른 박공 안쪽
CHIM_TOP = 35
# 전/후 카메라 (부지 로컬 미터): 정면 왼쪽 3/4, 무너진 왼 앞 모서리가 보이게. main() 이 월드로 바꿔 plot.json 에 쓴다
CAM_POS, CAM_TGT = (-3.2, -6.8, 3.6), (3.9, 2.6, 3.0)
CUPOLA = (19, None)       # 용마루 환기탑 x 시작 (4칸), y 는 용마루에서 정함


class Builder:
    def __init__(self, seed=1):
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

    def put(self, t, x, y, L, rot, c):
        b = Block(len(self.steps), t, c, (x, y, L), rot)
        if not self.free(b) or not self.supported(b):
            return False
        self.g.place(b)
        self.steps.append(b)
        return True

    def run(self, cells, L, c, along, stagger=True):
        """한 줄 벽을 1xN 으로 채운다. 홀수 단은 반 칸 엇갈림."""
        cells = [p for p in cells if (p[0], p[1], L) not in self.g.occ]
        cs = set(cells)
        rot = 90 if along == "x" else 0
        first = True
        i = 0
        while i < len(cells):
            x, y = cells[i]
            lens = (3, 2, 1) if (first and stagger and L % 2) else (6, 4, 3, 2, 1)
            placed = 0
            for n in lens:
                seg = [(x + k, y) if along == "x" else (x, y + k) for k in range(n)]
                if not all(p in cs for p in seg):
                    continue
                if self.put(f"1x{n}", x, y, L, rot, c):
                    placed = n
                    break
            if placed:
                i += placed
                first = False
            else:
                i += 1
                first = True


def window_layers(sill):
    """창 하나: sill 창턱, sill+1..sill+3 구멍(4칸), sill+4 구멍 2칸 + 받침, sill+5 아치."""
    return sill, range(sill + 1, sill + 4), sill + 4, sill + 5


def openings(L, wins, sill, along, fixed):
    s, holes, corb, top = window_layers(sill)
    out = set()
    for a in wins:
        if L in holes:
            ks = range(4)
        elif L == corb:
            ks = range(1, 3)
        else:
            continue
        out |= {(a + k, fixed) if along == "x" else (fixed, a + k) for k in ks}
    return out


def window_trim(b, L, wins, sill, along, fixed):
    """창턱(1x6)·받침(1x2)·아치(1x4) — 크림."""
    s, holes, corb, top = window_layers(sill)
    for a in wins:
        if along == "x":
            if L == s: b.put("1x6", a - 1, fixed, L, 90, TRIM)
            if L == corb: b.put("1x2", a - 1, fixed, L, 90, TRIM); b.put("1x2", a + 3, fixed, L, 90, TRIM)
            if L == top: b.put("arch", a, fixed, L, 90, TRIM)
        else:
            if L == s: b.put("1x6", fixed, a - 1, L, 0, TRIM)
            if L == corb: b.put("1x2", fixed, a - 1, L, 0, TRIM); b.put("1x2", fixed, a + 3, L, 0, TRIM)
            if L == top: b.put("arch", fixed, a, L, 0, TRIM)


def door_holes(L):
    out = set()
    if 1 <= L <= 6:   # 마구간 문 4칸
        for a in SDOOR:
            out |= {(a + k, YG) for k in range(4)}
    a, e = CDOOR
    if 1 <= L <= 5:
        out |= {(x, YG) for x in range(a, e + 1)}
    elif 6 <= L <= 7:   # 계단형 아치
        k = L - 5
        out |= {(x, YG) for x in range(a + k, e - k + 1)}
    return out


def build_house(b: Builder):
    cx, cy = CHIM
    for L in range(0, CHIM_TOP + 1):
        b.put("2x4", cx, cy, L, 0, STONE_C)
    b.put("2x2", cx, cy + 1, CHIM_TOP + 1, 0, TIMBER)
    for L in range(0, U_TOP + 1):
        front = [(x, YG) for x in range(X0, X1 + 1)]
        back = [(x, Y1) for x in range(X0, X1 + 1)]
        left = [(X0, y) for y in range(YG + 1, Y1)]
        right = [(X1, y) for y in range(YG + 1, Y1)]
        if L == 0:
            b.run(front + back, L, STONE_C, "x", stagger=False)
            b.run(left, L, STONE_C, "y", stagger=False); b.run(right, L, STONE_C, "y", stagger=False)
            continue
        if L == BAND:
            for cells, ax in ((front, "x"), (back, "x"), (left, "y"), (right, "y")):
                b.run(cells, L, TRIM, ax, stagger=False)
            continue
        # 모서리 크림 돌 (퀸): 짝수 단 2칸, 홀수 단 1칸
        for qx, sx in ((X0, 1), (X1, -1)):
            b.put("1x2" if L % 2 == 0 else "1x1", min(qx, qx + sx), YG, L, 90, TRIM)
        holes = set()
        if L < BAND:
            holes |= door_holes(L)
            holes |= openings(L, WIN_G, 1, "x", YG) | openings(L, WIN_B, 1, "x", Y1)
            holes |= openings(L, WIN_S, 1, "y", X0)
            window_trim(b, L, WIN_G, 1, "x", YG); window_trim(b, L, WIN_B, 1, "x", Y1)
            window_trim(b, L, WIN_S, 1, "y", X0)
            if L == 7:   # 마구간 문 인방
                for a in SDOOR:
                    b.put("1x6", a - 1, YG, L, 90, TRIM)
            if L in (6, 7):   # 마차 문 아치 받침
                k = L - 5
                b.put("1x2", CDOOR[0] + k - 1, YG, L, 90, TRIM)
                b.put("1x2", CDOOR[1] - k, YG, L, 90, TRIM)
            if L == G_TOP:
                b.put("arch6", CDOOR[0] + 1, YG, L, 90, TRIM)
        else:
            s0 = BAND + 1
            holes |= openings(L, WIN_U, s0, "x", YG) | openings(L, WIN_B, s0, "x", Y1)
            if HAY[2] <= L < U_TOP:
                holes |= {(x, YG) for x in range(HAY[0], HAY[1] + 1)}
            if L == U_TOP:
                b.put("1x6", HAY[0] - 1, YG, L, 90, TRIM)
            holes |= openings(L, WIN_S, s0, "y", X0) | openings(L, WIN_S, s0, "y", X1)
            window_trim(b, L, WIN_U, s0, "x", YG); window_trim(b, L, WIN_B, s0, "x", Y1)
            window_trim(b, L, WIN_S, s0, "y", X0); window_trim(b, L, WIN_S, s0, "y", X1)
        c = BRICK if L != 1 else STONE_C   # 돌 기단 2단
        for cells, ax in ((front, "x"), (back, "x"), (left, "y"), (right, "y")):
            b.run([p for p in cells if p not in holes], L, c, ax)
        if 1 <= L <= 3:   # 마구간 반문 (아래 절반만 닫힌 문, 검은 나무)
            for a in SDOOR:
                b.put("1x4", a, YG, L, 90, TIMBER)


def yf_of(L):
    """앞 지붕 L 단의 경사 블록 앞줄 y."""
    return YG - 1 + (L - ROOF0)


def dormer_span(L):
    """L 단에서 박공이 차지하는 x 범위 (그 안에서는 본 지붕 대신 박공·숨은 받침이 들어간다)."""
    if ROOF0 <= L <= DE:
        return DX0, DX1
    k = L - DE - 1
    lo, hi = DX0 + k, DX1 - k
    return (lo, hi) if hi - lo >= 1 else None


def build_dormer(b: Builder):
    """앞 지붕 가운데 건초 다락 박공 (정면 벽돌, 길 쪽 벽과 한 면).
    박공 아래에는 본 지붕 대신 숨은 계단 받침(1x2)이 들어가 박공 뒤 본 지붕을 받친다."""
    b.put("2x4", DX0, YG, ROOF0, 90, TRIM); b.put("2x4", DX0 + 4, YG, ROOF0, 90, TRIM)   # 창 아래 띠 (2칸 두께)
    win = {(x, YG) for x in range(DX0 + 2, DX1 - 1)}
    L = ROOF0 + 1
    while dormer_span(L):
        lo, hi = dormer_span(L)
        yf = yf_of(L)
        if L <= DE:
            if L == DE:
                b.put("1x6", DX0 + 1, YG, L, 90, TRIM)          # 창 인방
            b.run([(x, YG) for x in range(DX0, DX1 + 1) if (x, YG) not in win], L, BRICK, "x")
            for xx in (DX0, DX1):
                b.run([(xx, y) for y in range(YG + 1, yf + 3)], L, BRICK, "y")
        else:
            y = YG - 1
            while y <= yf:
                if y + 1 <= yf:
                    b.put("slope", lo, y, L, 270, ROOF_C)
                    if hi - lo >= 3: b.put("slope", hi - 1, y, L, 90, ROOF_C)
                    y += 2
                else:
                    b.put("slope12", lo, y, L, 270, ROOF_C)
                    if hi - lo >= 3: b.put("slope12", hi - 1, y, L, 90, ROOF_C)
                    y += 1
            b.run([(x, YG) for x in range(lo + 2, hi - 1)], L, BRICK, "x")
        for x in range(lo, hi + 1):          # 숨은 계단 받침
            if not b.put("1x2", x, yf + 1, L, 0, BRICK):
                b.put("1x1", x, yf + 2, L, 0, BRICK)
        L += 1
    # 도르래 보 (검은 나무): 박공 꼭대기 아래에서 앞으로 나옴
    b.put("1x4", (DX0 + DX1) // 2, YG - 3, DE + 3, 0, TIMBER)


def build_roof(b: Builder):
    k = 0
    top = None
    while True:
        L = ROOF0 + k
        yf, yb = yf_of(L), Y1 - k
        if yb - yf < 2:
            break
        sp = dormer_span(L)
        for x in range(X0 - 1, X1 + 1, 2):
            free = [xx for xx in (x, x + 1) if not (sp and sp[0] <= xx <= sp[1])]
            if len(free) == 2:
                b.put("slope", x, yf, L, 0, ROOF_C)
            elif len(free) == 1:
                b.put("slope12", free[0], yf, L, 0, ROOF_C)
            b.put("slope", x, yb, L, 180, ROOF_C)
        for gx in (X0, X1):
            b.run([(gx, y) for y in range(yf + 2, yb)], L, BRICK, "y")
        top = (L, yf, yb)
        k += 1
    L, yf, yb = top
    # 환기탑 받침 (2x4 두 장, 용마루를 타고 앉음) -> 기둥 3단 + 루버 -> 덮개 -> 작은 맞배 -> 꼭대기
    rx, ry = 19, yf
    b.put("2x4", rx, ry, L + 1, 0, TRIM); b.put("2x4", rx + 2, ry, L + 1, 0, TRIM)
    # 용마루 덮개 (기와 1x6, 앞뒤 2줄)
    for yy in (yf + 1, yf + 2):
        b.run([(x, yy) for x in range(X0 - 1, X1 + 1)], L + 1, ROOF_C, "x", stagger=False)
    R0 = L + 2
    for L2 in range(R0, R0 + 3):
        for (px, py) in ((rx, ry), (rx + 3, ry), (rx, ry + 3), (rx + 3, ry + 3)):
            b.put("column", px, py, L2, 0, TRIM)
        if L2 == R0 + 1:
            for px in (rx + 1, rx + 2):
                b.put("1x1", px, ry, L2, 0, TIMBER); b.put("1x1", px, ry + 3, L2, 0, TIMBER)
            for py in (ry + 1, ry + 2):
                b.put("1x1", rx, py, L2, 0, TIMBER); b.put("1x1", rx + 3, py, L2, 0, TIMBER)
    T = R0 + 3
    b.put("2x4", rx, ry, T, 0, TRIM); b.put("2x4", rx + 2, ry, T, 0, TRIM)
    b.put("slope", rx, ry, T + 1, 0, ROOF_C); b.put("slope", rx + 2, ry, T + 1, 0, ROOF_C)
    b.put("slope", rx, ry + 2, T + 1, 180, ROOF_C); b.put("slope", rx + 2, ry + 2, T + 1, 180, ROOF_C)
    b.put("column", rx + 1, ry + 1, T + 2, 0, TIMBER)


def build_yard(b: Builder):
    # 1층 창 아래 화분 (길 쪽)
    for a in WIN_G:
        b.put("1x4", a, YG - 1, 0, 90, TIMBER)
        b.put("1x4", a, YG - 1, 1, 90, LEAF_C)
        b.put("1x1", a, YG - 1, 2, 0, FLOWER_C); b.put("1x1", a + 2, YG - 1, 2, 0, FLOWER_C)
    # 뒷마당: 건초 더미, 물통(돌)
    for (x, y, L) in [(6, Y1 + 3, 0), (9, Y1 + 3, 0), (7, Y1 + 3, 1), (6, Y1 + 6, 0)]:
        b.put("2x3", x, y, L, 90, HAY_C)
    for L in (0, 1):
        b.put("2x6", 28, Y1 + 4, L, 90, STONE_C)
    # (뒤 울타리는 블록 수가 모자라 뺌. 남는 수는 fit_target 의 풀로 맞춘다)


def fit_target(b: Builder):
    """남는 수를 뒷마당·옆 풀(초록 1x1) 로 맞춘다. 넘치면 멈추고 보고."""
    r = random.Random(7)
    free = [(x, y) for y in range(Y1 + 2, FD - 1) for x in range(FW) if (x, y, 0) not in b.g.occ]
    free += [(x, y) for x in (0, 1, FW - 2, FW - 1) for y in range(YG, Y1) if (x, y, 0) not in b.g.occ]
    r.shuffle(free)
    while len(b.steps) < TARGET and free:
        x, y = free.pop()
        b.put("1x1", x, y, 0, 0, LEAF_C)
    if len(b.steps) != TARGET:
        raise SystemExit(f"블록 수가 목표와 다르다: {len(b.steps)} vs {TARGET}")


def build_new_a(check_only=False):
    b = Builder()
    build_house(b)
    n_wall = len(b.steps)
    build_dormer(b)
    n_dorm = len(b.steps)
    build_roof(b)
    n_roof = len(b.steps)
    build_yard(b)
    base = len(b.steps)
    print(f"벽 {n_wall}, 박공 {n_dorm - n_wall}, 지붕·환기탑 {n_roof - n_dorm}, 마당 {base - n_roof}, 합 {base}")
    if check_only:
        return b
    fit_target(b)
    print(f"풀 {len(b.steps) - base}")
    order = sorted(b.steps, key=lambda bl: (bl.layer, -_edge(bl), bl.pos[0], bl.pos[1]))
    return [Block(i, bl.type, bl.color, bl.pos, bl.rot) for i, bl in enumerate(order)]


def _edge(bl):
    x, y = bl.pos[0], bl.pos[1]
    return -min(abs(x - X0), abs(x - X1), abs(y - YG), abs(y - Y1))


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


def in_house(x, y):
    return X0 <= x <= X1 and YG <= y <= Y1


def inside(x, y):
    return X0 < x < X1 and YG < y < Y1


def build_old(new_steps):
    g = Grid()
    for s in new_steps:
        g.place(Block(s.id, s.type, s.color, s.pos, s.rot))
    orig = {blk.id: blk for blk in new_steps}
    rnd = random.Random(11)
    removed = []

    def take(pred):
        for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if blk.id in g.blocks and pred(blk):
                removed.append(g.remove(blk.id))

    # 1) 환기탑 전부, 굴뚝 윗부분
    take(lambda blk: blk.layer >= ROOF0 + 12 and CUPOLA[0] - 1 <= blk.pos[0] <= CUPOLA[0] + 4 and blk.color != ROOF_C
         or (blk.layer >= ROOF0 + 12 and blk.type == "slope" and CUPOLA[0] <= blk.pos[0] <= CUPOLA[0] + 3
             and blk.pos[1] > YG + 8 and blk.pos[1] < Y1 - 8))
    take(lambda blk: blk.pos[0] >= CHIM[0] and CHIM[1] <= blk.pos[1] <= CHIM[1] + 3 and blk.layer >= CHIM_TOP - 10)
    drop_unstable(g, removed)
    # 2) 왼 앞 모서리: 2층부터 계단형으로 무너짐 (카메라 쪽)
    ridge = ROOF0 + (Y1 - YG) // 2
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id not in g.blocks or not in_house(*blk.pos[:2]):
            continue
        dist = min(abs(c[0] - X0) + abs(c[1] - YG) for c in blk.cells())
        cut = 21 - dist / 1.5 + rnd.uniform(-1.2, 1.2)
        if blk.layer >= ridge + 2 - cut:
            r = aging._try_remove(g, blk.id)
            if r: removed.append(r)
    # 3) 지붕 구멍
    for hx, hy, rad in ((30, 8, 3.6), (12, Y1 - 6, 4.2), (26, Y1 - 4, 2.6)):
        for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if blk.id not in g.blocks or blk.layer < ROOF0 or not in_house(*blk.pos[:2]):
                continue
            cs = blk.cells()
            bx = sum(c[0] for c in cs) / len(cs); by = sum(c[1] for c in cs) / len(cs)
            if (bx - hx) ** 2 + (by - hy) ** 2 < (rad + rnd.uniform(-0.8, 0.8)) ** 2:
                r = aging._try_remove(g, blk.id)
                if r: removed.append(r)
    # 4) 흩어진 빠진 자리 (위층일수록 많이), 화분·울타리 일부
    top = max(b.layer for b in g.blocks.values())
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id not in g.blocks or blk.layer == 0:
            continue
        if rnd.random() < 0.05 * (0.6 + 0.8 * blk.layer / top):
            r = aging._try_remove(g, blk.id)
            if r: removed.append(r)
    take(lambda blk: blk.color == FLOWER_C or (blk.color == TIMBER and blk.pos[1] == FD - 1 and blk.layer == 2
                                               and blk.pos[0] > 20))
    drop_unstable(g, removed)
    ids = {b.id for b in removed}
    fallen = [orig[i] for i in sorted(ids) if i not in g.blocks]
    rnd.shuffle(fallen)
    outside = lambda x, y: not in_house(x, y) and y < FD - 1
    rest = heap(g, fallen, X0 + 7, YG + 7, 4.5, 4.0, rnd, inside, max_layer=8)
    rest = heap(g, rest, 20, Y1 + 6, 10.0, 2.5, rnd, outside, max_layer=4)
    rest = heap(g, rest, 1, 14, 1.0, 8.0, rnd, outside, max_layer=4)
    if rest:
        raise SystemExit(f"떨어진 블록 {len(rest)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, new_steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    aging.assign_conditions(g, aging.AgingParams(seed=29, dirty=0.45, cracked=0.16))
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
    ("dormer", "건초 다락 박공"), ("cupola", "환기탑"), ("chimney", "굴뚝"),
    ("upper_f", "2층 앞벽"), ("upper_b", "2층 뒷벽"), ("upper_s", "2층 옆벽"), ("band", "돌림띠"),
    ("wall_f", "1층 앞벽"), ("wall_b", "1층 뒷벽"), ("wall_s", "1층 옆벽"), ("base", "돌 기단"),
    ("debris", "무너진 더미"), ("yard", "마당"),
]


def classify(b):
    cs = b.cells()
    cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
    L = b.layer
    hx, hy = CHIM
    if hx <= cx <= hx + 1 and hy <= cy <= hy + 3 and (L <= CHIM_TOP + 1) and (b.color in (STONE_C, TIMBER)) \
            and b.type in ("2x4", "2x2"):
        return "chimney"
    ridge_top = ROOF0 + (Y1 - YG) // 2
    if not in_house(cx, cy) and not (X0 - 1 <= cx <= X1 + 1 and YG - 1 <= cy <= Y1 + 1 and L >= ROOF0):
        return "yard"
    if inside(cx, cy) and L < ROOF0:
        return "debris"
    if L >= ridge_top + 1 and CUPOLA[0] <= cx <= CUPOLA[0] + 3 and b.type != "1x6":
        return "cupola"
    if L >= ROOF0:
        sp = dormer_span(L)
        if sp and sp[0] <= cx <= sp[1] and cy <= yf_of(L) + 2:
            return "dormer"
        if b.type == "slope" or b.color == ROOF_C:
            return "roof_f" if cy < (YG + Y1) / 2 else "roof_b"
        return "gable_l" if cx < (X0 + X1) / 2 else "gable_r"
    if L == BAND:
        return "band"
    if L <= 1:
        return "base"
    up = L > BAND
    if cy <= YG:
        return "upper_f" if up else "wall_f"
    if cy >= Y1:
        return "upper_b" if up else "wall_b"
    return "upper_s" if up else "wall_s"


def split_parts(blocks):
    groups = {k: [] for k, _ in PARTS}
    for b in blocks:
        groups[classify(b)].append(b.id)
    names = dict(PARTS)
    return [{"id": k, "name": names[k], "sp": 1, "blocks": sorted(v)} for k, v in groups.items() if v]


def world_cam(plot):
    """CAM_POS/CAM_TGT (부지 로컬) -> plot.json cam_before_after (월드, render_compare.to_local 의 역변환)."""
    import math
    from grid import GRID_X_M as GX
    th = math.radians(180 - plot["facing"])
    c, s_ = math.cos(th), math.sin(th)
    cx, cy = plot["center_m"]
    z0 = plot.get("base_z_m", 0.0)

    def w(p):
        lx, ly = p[0] - FW * GX / 2, p[1] - FD * GX / 2
        return (cx + c * lx - s_ * ly, cy + s_ * lx + c * ly, p[2] + z0)
    pos, tgt = w(CAM_POS), w(CAM_TGT)
    dx, dy, dz = (tgt[i] - pos[i] for i in range(3))
    rot = [round(math.degrees(math.atan2(math.hypot(dx, dy), -dz)), 2), 0.0, round(math.degrees(math.atan2(dy, dx)) - 90, 2)]
    return {"pos": [round(v, 2) for v in pos], "rot": rot, "target": [round(v, 2) for v in tgt], "fov": 50}


def main():
    if "--count" in sys.argv:
        build_new_a(check_only=True)
        return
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
    plot.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True,
                 "cam_before_after": world_cam(plot)})
    save_json(pj, plot)
    plist = split_parts(old.blocks.values())
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    cover = len({(x, y) for x in range(X0 - 1, X1 + 2) for y in range(YG - 1, Y1 + 2)})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)}  new_A {len(steps)}  떨어진 블록 {nfallen}")
    print(f"지붕이 덮는 칸 {cover}/{FW * FD} = {cover / (FW * FD):.0%}")
    print("색:", dict(Counter(b.color for b in steps)))
    print("종류:", dict(Counter(b.type for b in steps)))
    print("최고 단:", max(b.layer for b in steps), "/ old", max(b.layer for b in old.blocks.values()))


if __name__ == "__main__":
    main()
