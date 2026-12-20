"""부지 2 "장작 헛간·목공소" 생성기 v2 (2026-12-20 영국 시골 마을 지침, design/BUILDING_BRIEF.md).

  python -I blender/plots/plot_2.py   -> export/plots/plot_2/{old,new_A,parts}.json + plot.json 의 supply·variants 갱신

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
고정: 부지 54x46칸, 정면 = 로컬 -y (plot.json facing 270 = 서쪽 길), 1,952블록 (부지 곡선).
지침: 건물이 부지 70% 이상, 정면을 길 쪽 가장자리에 붙임, 2층(벽 20단), 가파른 맞배지붕(50°) + 처마 1칸,
      굴뚝 2개, 내민 2층(제티), 벽 한 겹. 색 = blender/town/recolor.py v6 부지 2 (크림 회반죽 목골조, 묵은 기와).
폐허(old) 블록 집합 = 재건 A 블록 집합 (철거한 블록 그대로 재건). 폐허: 지붕 앞 오른쪽이 안으로 내려앉고,
      2층 앞 모서리·오른 굴뚝 무너짐, 장작 창고 반쯤 주저앉고 장작이 쏟아짐.
로컬 격자: x 0..53, y 0..45. 배치 변환은 blender/town/export_plots.local_origin.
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

# 색 (recolor.py v6 부지 2: 크림 회반죽 목골조 + 검은 나무, 묵은 기와. 공용 바탕 = 회색 돌, 목재 갈색, 초록)
WALL_C, TIMBER, ROOF_C, STONE_C, LOG_C = "cream", "timber", "tile_dark", "gray", "brown"
FLOWER_C, LEAF_C = "white", "green"

# 본채 (벽 한 겹)
X0, X1 = 2, 47            # 46칸
YG, YU, Y1 = 2, 1, 38     # 1층 앞벽 y, 2층 앞벽 y (1칸 내민 제티), 뒷벽 y
G_TOP = 9                 # 1층 벽 꼭대기 단 (0 = 돌 기단)
BAND = 10                 # 제티 띠
U_TOP = 19                # 2층 벽 꼭대기 단  -> 벽 20단 (4.6 m)
ROOF0 = U_TOP + 1
CHIM = [(X0, 18), (X1 - 1, 18)]   # 굴뚝 2x4 (x, y), 박공 한가운데
CHIM_TOP = 41
# 장작 창고 (오른쪽, 앞이 트인 외쪽지붕)
SX0, SX1, SY0, SY1 = X1 + 1, 53, 8, 29
SWALL = 6

DOOR_X0, DOOR_W = (X0 + X1) // 2 - 4, 10       # 1층 큰 문
mid = (X0 + X1)
WIN_GF = [7, 14, mid - 14 - 3, mid - 7 - 3]      # 1층 앞 창 (대칭)
WIN_UF = [7, 15, mid // 2 - 1, mid - 15 - 3, mid - 7 - 3]
WIN_B = [9, mid - 9 - 3]
WIN_UB = [9, mid // 2 - 1, mid - 9 - 3]
WIN_L = [12, 25]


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

    def put(self, t, x, y, L, rot, c):
        b = Block(len(self.steps), t, c, (x, y, L), rot)
        if not self.free(b) or not self.supported(b):
            return False
        self.g.place(b)
        self.steps.append(b)
        return True

    def run(self, cells, L, c, along, stagger=True):
        """한 줄 벽 (cells 는 along 축으로 정렬된 칸들) 을 판자 1xN 으로 채운다. 홀수 단은 반 칸 엇갈림."""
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
            first = False
            if placed:
                i += placed
                first = False
            else:
                i += 1
                first = True   # 구멍 뒤에서 다시 시작


def ok_cells(b, cells, L):
    return [p for p in cells if (p[0], p[1], L) not in b.g.occ]


def window_layers(sill):
    """창 하나: sill 창턱, sill+1..sill+3 구멍(4칸), sill+4 구멍 2칸 + 받침, sill+5 아치."""
    return sill, range(sill + 1, sill + 4), sill + 4, sill + 5


def openings(L, wins, sill, along, fixed):
    """L 단에서 뚫을 칸 (창 목록)."""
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
    """창턱(1x6)·받침(1x2)·아치(1x4) — 짙은 갈색 목재."""
    s, holes, corb, top = window_layers(sill)
    for a in wins:
        if along == "x":
            if L == s: b.put("1x6", a - 1, fixed, L, 90, TIMBER)
            if L == corb: b.put("1x2", a - 1, fixed, L, 90, TIMBER); b.put("1x2", a + 3, fixed, L, 90, TIMBER)
            if L == top: b.put("arch", a, fixed, L, 90, TIMBER)
        else:
            if L == s: b.put("1x6", fixed, a - 1, L, 0, TIMBER)
            if L == corb: b.put("1x2", fixed, a - 1, L, 0, TIMBER); b.put("1x2", fixed, a + 3, L, 0, TIMBER)
            if L == top: b.put("arch", fixed, a, L, 0, TIMBER)


def door_holes(L):
    if 1 <= L <= 5:
        a, e = DOOR_X0, DOOR_X0 + DOOR_W - 1
    elif 6 <= L <= 8:
        k = L - 5
        a, e = DOOR_X0 + k, DOOR_X0 + DOOR_W - 1 - k
    else:
        return set()
    return {(x, YG) for x in range(a, e + 1)}


def build_house(b: Builder):
    # 굴뚝 먼저 (바닥부터 꼭대기까지, 회색 돌, 꼭대기 갓)
    for cx, cy in CHIM:
        for L in range(0, CHIM_TOP + 1):
            b.put("2x4", cx, cy, L, 0, STONE_C)
        b.put("2x2", cx, cy + 1, CHIM_TOP + 1, 0, TIMBER)
    for L in range(0, U_TOP + 1):
        upper = L > BAND
        yf = YU if upper else YG
        front = [(x, yf) for x in range(X0, X1 + 1)]
        back = [(x, Y1) for x in range(X0, X1 + 1)]
        left = [(X0, y) for y in range(yf + 1, Y1)]
        right = [(X1, y) for y in range(yf + 1, Y1)]
        if L == BAND:   # 제티 띠: 앞은 2칸 폭으로 1칸 내밀고, 나머지는 한 겹 띠
            band = [(x, y) for x in range(X0, X1 + 1) for y in (YU, YG)]
            for x in range(X0, X1 + 1, 6):
                for t in ("2x6", "2x4", "2x3", "2x2"):
                    if b.put(t, x, YU, L, 90, TIMBER):
                        break
            b.run([(x, YG) for x in range(X0, X1 + 1)], L, TIMBER, "x", stagger=False)
            b.run(back, L, TIMBER, "x", stagger=False)
            b.run([(X0, y) for y in range(YG + 1, Y1)], L, TIMBER, "y", stagger=False)
            b.run([(X1, y) for y in range(YG + 1, Y1)], L, TIMBER, "y", stagger=False)
            continue
        if L == 0:
            b.run(front + back, L, STONE_C, "x", stagger=False)
            b.run(left, L, STONE_C, "y", stagger=False); b.run(right, L, STONE_C, "y", stagger=False)
            continue
        # 모서리 기둥 (짙은 갈색)
        for p in (front[0], front[-1]):   # 길 쪽 모서리만 (뒤는 블록 수 아낌)
            b.put("1x1", p[0], p[1], L, 0, TIMBER)
        holes = set()
        if not upper:
            holes |= door_holes(L)
            holes |= openings(L, WIN_GF, 2, "x", YG) | openings(L, WIN_B, 2, "x", Y1)
            holes |= openings(L, WIN_L, 2, "y", X0)
            window_trim(b, L, WIN_GF, 2, "x", YG); window_trim(b, L, WIN_B, 2, "x", Y1)
            window_trim(b, L, WIN_L, 2, "y", X0)
            if 6 <= L <= 8:   # 큰 문 위 계단형 받침
                k = L - 5
                b.put("1x4", DOOR_X0 + k - 4, YG, L, 90, TIMBER)
                b.put("1x4", DOOR_X0 + DOOR_W - k, YG, L, 90, TIMBER)
            if L == G_TOP:
                b.put("arch6", DOOR_X0 + 2, YG, L, 90, TIMBER)
        else:
            holes |= openings(L, WIN_UF, BAND + 2, "x", YU) | openings(L, WIN_UB, BAND + 2, "x", Y1)
            holes |= openings(L, WIN_L, BAND + 2, "y", X0) | openings(L, WIN_L, BAND + 2, "y", X1)
            window_trim(b, L, WIN_UF, BAND + 2, "x", YU); window_trim(b, L, WIN_UB, BAND + 2, "x", Y1)
            window_trim(b, L, WIN_L, BAND + 2, "y", X0); window_trim(b, L, WIN_L, BAND + 2, "y", X1)
        c = WALL_C if L != 1 else STONE_C   # 돌 기단 2단
        for cells, ax in ((front, "x"), (back, "x"), (left, "y"), (right, "y")):
            b.run([p for p in cells if p not in holes], L, c, ax)
    # 지붕: 용마루 x 방향, 처마 앞뒤·옆 1칸. 앞 경사 rot 0, 뒤 경사 rot 180
    k = 0
    while True:
        L = ROOF0 + k
        yf, yb = YU - 1 + k, Y1 - k
        if yb - yf < 2:
            break
        for x in range(X0 - 1, X1 + 1, 2):
            b.put("slope", x, yf, L, 0, ROOF_C)
            b.put("slope", x, yb, L, 180, ROOF_C)
        # 박공벽 (캐러멜 판자 + 짙은 갈색 띠 2줄)
        gc = TIMBER if L in (ROOF0 + 4, ROOF0 + 10) else WALL_C
        for gx in (X0, X1):
            b.run([(gx, y) for y in range(yf + 2, yb)], L, gc, "y")
        k += 1


def build_shed(b: Builder):
    outer = [(SX1, y) for y in range(SY0, SY1 + 1)]
    backw = [(x, SY1) for x in range(SX0, SX1)]
    for L in range(0, SWALL + 1):
        c = STONE_C if L == 0 else TIMBER
        b.run(outer, L, c, "y"); b.run(backw, L, c, "x")
    post = (SX0 + 1, SY0)
    for L in range(0, SWALL + 2):
        b.put("column", post[0], post[1], L, 0, TIMBER)
    # 장작 (캐러멜 1x6, 나무 끝이 정면)
    for L in range(0, 4):
        for x in range(SX0, SX1):
            for y0 in (SY0 + 2, SY0 + 9):
                if (x, y0) == post or (L == 3 and (x + y0) % 2):
                    continue
                b.put("1x6", x, y0, L, 0, LOG_C)
    # 외쪽지붕: 바깥벽(낮음) -> 본채 쪽(높음)
    for x0 in range(SX1 - 1, SX0 - 1, -1):
        L = SWALL + 1 + (SX1 - 1 - x0)
        for y in range(SY0, SY1 + 1, 2):
            b.put("slope", x0, y, L, 90, ROOF_C)


def build_yard(b: Builder):
    # 1층 창 아래 화분 (길 쪽): 갈색 상자 + 초록 + 크림 꽃
    for a in WIN_GF:
        b.put("1x4", a, YG - 1, 0, 90, TIMBER)
        b.put("1x4", a, YG - 1, 1, 90, LEAF_C)
        b.put("1x1", a, YG - 1, 2, 0, FLOWER_C); b.put("1x1", a + 2, YG - 1, 2, 0, FLOWER_C)
    # 뒤뜰: 목재 더미
    for L in range(0, 3):
        b.put("1x6", 4, Y1 + 2 + (L % 2), L, 90, TIMBER); b.put("1x6", 4, Y1 + 4, L, 90, TIMBER)
    # (텃밭은 블록 수가 모자라 뺌. 남는 수는 fit_target 의 풀로 맞춘다)


def fit_target(b: Builder):
    """남는 수를 뒤뜰 풀(초록 1x1) 로 맞춘다. 넘치면 멈추고 보고."""
    r = random.Random(7)
    free = [(x, y) for y in range(Y1 + 1, FD) for x in range(FW) if (x, y, 0) not in b.g.occ]
    free += [(x, y) for x in (0, 1) for y in range(0, Y1) if (x, y, 0) not in b.g.occ]
    r.shuffle(free)
    while len(b.steps) < TARGET and free:
        x, y = free.pop()
        b.put("1x1", x, y, 0, 0, LEAF_C)
    if len(b.steps) != TARGET:
        raise SystemExit(f"블록 수가 목표와 다르다: {len(b.steps)} vs {TARGET}")


def build_new_a():
    b = Builder()
    build_house(b)
    build_shed(b)
    build_yard(b)
    base = len(b.steps)
    fit_target(b)
    print(f"건물·소품 {base}, 풀 {len(b.steps) - base}")
    order = sorted(b.steps, key=lambda bl: (bl.layer, -_edge(bl), bl.pos[0], bl.pos[1]))
    return [Block(i, bl.type, bl.color, bl.pos, bl.rot) for i, bl in enumerate(order)]


def _edge(bl):
    x, y = bl.pos[0], bl.pos[1]
    return -min(abs(x - X0), abs(x - SX1), abs(y - YU), abs(y - Y1))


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


def in_house(x, y):
    return X0 <= x <= X1 and YU <= y <= Y1


def inside(x, y):
    return X0 < x < X1 and YG < y < Y1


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

    # 1) 장작 창고 반쯤 주저앉음: 바깥벽 앞쪽이 꺾이고 지붕 앞 절반이 내려앉음
    def shed_break(blk):
        x, y, L = blk.pos
        if not in_shed(x, y):
            return False
        if x == SX1 and y < SY0 + 10 and L >= 1 + (y - SY0) // 2:
            return True
        if blk.type == "column":
            return L >= 2
        return blk.type == "slope" and y < SY0 + 10
    take(shed_break)
    # 2) 오른 굴뚝 윗부분
    take(lambda blk: blk.pos[0] >= CHIM[1][0] and CHIM[1][1] <= blk.pos[1] <= CHIM[1][1] + 3 and blk.layer >= CHIM_TOP - 9)
    drop_unstable(g, removed)
    # 3) 앞 오른쪽 모서리 (창고 쪽, 카메라에 보임): 2층부터 계단형으로 무너짐
    ridge = ROOF0 + (Y1 - YU) // 2
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id not in g.blocks or not in_house(*blk.pos[:2]):
            continue
        dist = min(abs(c[0] - X1) + abs(c[1] - YU) for c in blk.cells())
        cut = 26 - dist / 1.6 + rnd.uniform(-1.2, 1.2)
        if blk.layer >= ridge - cut:
            r = aging._try_remove(g, blk.id)
            if r: removed.append(r)
    # 4) 지붕 구멍
    for hx, hy, rad in ((13, 9, 5.0), (26, Y1 - 9, 4.0), (6, Y1 - 5, 2.6), (22, 15, 3.0)):
        for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if blk.id not in g.blocks or blk.layer < ROOF0 or not in_house(*blk.pos[:2]):
                continue
            cs = blk.cells()
            bx = sum(c[0] for c in cs) / len(cs); by = sum(c[1] for c in cs) / len(cs)
            if (bx - hx) ** 2 + (by - hy) ** 2 < (rad + rnd.uniform(-0.8, 0.8)) ** 2:
                r = aging._try_remove(g, blk.id)
                if r: removed.append(r)
    # 5) 흩어진 빠진 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    for blk in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if blk.id not in g.blocks or blk.layer == 0:
            continue
        if rnd.random() < 0.05 * (0.6 + 0.8 * blk.layer / top):
            r = aging._try_remove(g, blk.id)
            if r: removed.append(r)
    drop_unstable(g, removed)
    # 6) 창고 장작 절반 이상 쏟아짐
    logs = [blk for blk in g.blocks.values() if blk.color == LOG_C and blk.type == "1x6" and in_shed(*blk.pos[:2])]
    logs.sort(key=lambda b: (-b.layer, b.pos[1]))
    for blk in logs[:int(len(logs) * 0.6)]:
        if blk.id in g.blocks and not st.collapse_set(g, blk.id) - {blk.id}:
            removed.append(g.remove(blk.id))
    drop_unstable(g, removed)
    # 떨어진 블록: 장작 = 창고 앞, 창고 잔해 = 창고 앞 절반, 본채 잔해 = 집 안 (무너진 모서리 아래) + 뒤뜰
    ids = {b.id for b in removed}
    fallen = [orig[i] for i in sorted(ids) if i not in g.blocks]
    logs_f = [b for b in fallen if b.color == LOG_C and b.type == "1x6" and in_shed(*b.pos[:2])]
    shed_f = [b for b in fallen if in_shed(*b.pos[:2]) and b not in logs_f]
    main_f = [b for b in fallen if b not in logs_f and b not in shed_f]
    for lst in (logs_f, shed_f, main_f):
        rnd.shuffle(lst)
    outside = lambda x, y: not in_house(x, y) and not (in_shed(x, y) and y >= SY0 + 10)
    shed_zone = lambda x, y: outside(x, y) and x >= X1 - 2
    rest = heap(g, logs_f, SX0 + 2, SY0 - 2, 1.6, 2.4, rnd, shed_zone, max_layer=6)
    rest = heap(g, shed_f + rest, SX0 + 2, SY0 + 3, 1.4, 2.6, rnd, shed_zone, max_layer=8)
    rest = heap(g, main_f + rest, X1 - 9, YG + 8, 5.0, 4.5, rnd, inside, max_layer=9)
    rest = heap(g, rest, 26, Y1 + 4, 12.0, 2.0, rnd, outside, max_layer=4)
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
    ("chimney_l", "왼 굴뚝"), ("chimney_r", "오른 굴뚝"),
    ("upper_f", "2층 앞벽"), ("upper_b", "2층 뒷벽"), ("upper_s", "2층 옆벽"), ("band", "제티 띠"),
    ("wall_f", "1층 앞벽"), ("wall_b", "1층 뒷벽"), ("wall_s", "1층 옆벽"), ("base", "돌 기단"),
    ("debris", "무너진 더미"), ("shed_roof", "창고 지붕"), ("shed", "장작 창고"), ("firewood", "장작"), ("yard", "마당"),
]


def classify(b):
    cs = b.cells()
    cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
    L = b.layer
    for n, (hx, hy) in enumerate(CHIM):
        if hx <= cx <= hx + 1 and hy <= cy <= hy + 3:
            return ("chimney_l", "chimney_r")[n]
    if b.color == LOG_C and b.type == "1x6":
        return "firewood"
    if SX0 <= cx <= SX1 and SY0 <= cy <= SY1:
        return "shed_roof" if b.type == "slope" else "shed"
    if not in_house(cx, cy) and not (X0 - 1 <= cx <= X1 + 1 and YU - 1 <= cy <= Y1 + 1 and L >= ROOF0):
        return "yard"
    if inside(cx, cy) and L < ROOF0:
        return "debris"
    if L >= ROOF0:
        if b.type == "slope":
            return "roof_f" if cy < (YU + Y1) / 2 else "roof_b"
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
    cover = len({(x, y) for b in steps for x, y in b.cells()
                 if in_house(x, y) or in_shed(x, y) or (X0 - 1 <= x <= X1 + 1 and YU - 1 <= y <= Y1 + 1)})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)}  new_A {len(steps)}  떨어진 블록 {nfallen}")
    print(f"건물 덮는 칸 {cover}/{FW * FD} = {cover / (FW * FD):.0%}")
    print("색:", dict(Counter(b.color for b in steps)))
    print("종류:", dict(Counter(b.type for b in steps)))
    print("최고 단:", max(b.layer for b in steps), "/ old", max(b.layer for b in old.blocks.values()))


if __name__ == "__main__":
    main()
