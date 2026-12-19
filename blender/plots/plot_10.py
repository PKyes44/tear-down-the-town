"""부지 10 "온실·화원" 생성기 (CLAUDE.md 5장 데이터 산출물).

  python -I blender/plots/plot_10.py          -> export/plots/plot_10/{old,new_A,parts}.json + plot.json 갱신

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
폐허(old) = 재건 A 와 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17 결정).
유리 = 팔레트 색 "glass" (블록 15종은 그대로).

부지 로컬 격자 112x96칸, 정면 = -y (남쪽).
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

TARGET = 8760
FW, FD = 112, 96

# 온실 72x44칸 (13.7 x 8.4 m)
GX0, GY0 = 24, 46
GX1, GY1 = GX0 + 71, GY0 + 43
BASE = 4             # 돌 기단 단수 (0..3)
WTOP = 15            # 벽 맨 위 단 (흰 띠)
BAND = 9             # 가운데 흰 가로 띠
POST = 8             # 흰 기둥 간격 (칸)
DOOR = (56, 63)      # 온실 문 x 범위 (8칸)
DOOR_TOP = 11

# 헛간 18x24칸 (3.4 x 4.6 m), 박공이 남쪽
SX0, SY0 = 4, 58
SX1, SY1 = SX0 + 17, SY0 + 23
SWALL = 9
SDOOR = (10, 15)

# 울타리 선
FX0, FX1, FY0, FY1 = 1, 109, 1, 94
GATE = (50, 68)      # 이 x 범위엔 울타리 없음 (퍼걸러 문)
PATH_X = (56, 63)
CROSS_Y = (24, 27)

BIG = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0)]
SMALL = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
WOPT = BIG + SMALL
PANE = [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]          # 유리창: 작은 판
TILE = [('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]  # 바닥 돌·흙


class P:
    """블록 놓기 도우미. 놓을 때마다 겹침·부지 안·아래 받침을 확인한다."""

    def __init__(s):
        s.g = Grid()
        s.steps = []
        s.tag = {}   # 블록 id -> 부위 이름

    def can(s, t, x, y, L, rot, need_support=True):
        b = Block(-1, t, 'white', (x, y, L), rot)
        for cx, cy in b.cells():
            if not (0 <= cx < FW and 0 <= cy < FD) or (cx, cy, L) in s.g.occ:
                return None
        if L > 0 and need_support:
            if not any((cx, cy, L - 1) in s.g.occ and (cx, cy) in s.g.blocks[s.g.occ[(cx, cy, L - 1)]].top_contact()
                       for cx, cy in b.bottom_contact()):
                return None
        return b

    def put(s, t, x, y, L, rot, c, tag):
        if s.can(t, x, y, L, rot) is None:
            return False
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        s.g.place(b)
        s.steps.append(b)
        s.tag[b.id] = tag
        return True

    def fill(s, cells, L, c, opts, tag, seed=0):
        """cells 를 opts 블록으로 채운다 (큰 블록 먼저, 칸 안에 들어가고 받침이 있을 때만)."""
        rr = random.Random(L * 7919 + seed + len(s.steps))
        cells = set(cells)
        for (x, y) in sorted(cells):
            if (x, y, L) in s.g.occ:
                continue
            o = list(opts)
            big = [q for q in o if q[0] != '1x1']
            rr.shuffle(big)
            big.sort(key=lambda q: -int(q[0][0]) * int(q[0][2]) if q[0][0].isdigit() else 0)
            o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = s.can(t, x, y, L, rot)
                if b and all(cc in cells for cc in b.cells()):
                    s.put(t, x, y, L, rot, c, tag)
                    break


def ring(x0, y0, x1, y1, th=2):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)
            if x < x0 + th or x > x1 - th or y < y0 + th or y > y1 - th}


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


# ---------------------------------------------------------------- 재건 A
def greenhouse(s):
    wall = ring(GX0, GY0, GX1, GY1)
    door = {(x, y) for x in range(DOOR[0], DOOR[1] + 1) for y in (GY0, GY0 + 1)}
    posts = set()
    pxs = list(range(GX0, GX1 - 1, POST)) + [GX1 - 1]
    pys = list(range(GY0, GY1 - 1, POST)) + [GY1 - 1]
    for x in pxs:
        for y in (GY0, GY1 - 1):
            posts.add((x, y))
    for y in pys:
        for x in (GX0, GX1 - 1):
            posts.add((x, y))
    # 문 양옆 기둥
    posts.add((DOOR[0] - 2, GY0)); posts.add((DOOR[1] + 1, GY0))
    post_cells = {(x + dx, y + dy) for (x, y) in posts for dx in (0, 1) for dy in (0, 1)}
    # 바닥: 통로(회) + 재배대 흙(갈)
    inner = rect(GX0 + 2, GY0 + 2, GX1 - 2, GY1 - 2)
    aisle = {(x, y) for (x, y) in inner if DOOR[0] <= x <= DOOR[1] or GY0 + 18 <= y <= GY0 + 21}
    beds = {(x, y) for (x, y) in inner - aisle
            if GX0 + 4 <= x <= GX1 - 4 and GY0 + 4 <= y <= GY1 - 4 and not (DOOR[0] - 2 <= x <= DOOR[1] + 2)
            and not (GY0 + 16 <= y <= GY0 + 23)}
    floor = inner - beds
    for L in range(0, WTOP + 1):
        cells = wall - (door if L <= DOOR_TOP else set())
        if L < BASE:
            s.fill(cells, L, 'gray', WOPT, 'gh_base')
            if L == 0:
                s.fill(door, 0, 'gray', TILE, 'gh_base')
                s.fill(floor, 0, 'gray', TILE, 'gh_floor')
                s.fill(beds, 0, 'brown', TILE, 'gh_beds')
            if L == 1:
                s.fill(beds, 1, 'brown', TILE, 'gh_beds')
            continue
        # 문틀
        if L <= DOOR_TOP:
            s.fill({(DOOR[0] - 1, y) for y in (GY0, GY0 + 1)} | {(DOOR[1] + 1, y) for y in (GY0, GY0 + 1)} & cells,
                   L, 'white', [('1x2', 0)], 'gh_front')
        if L == DOOR_TOP + 1:  # 문 위 인방: 양쪽 기둥에 한쪽씩 걸친 2x6 두 장 (기둥보다 먼저)
            s.put('2x6', DOOR[0] - 2, GY0, L, 90, 'white', 'gh_front')
            s.put('2x6', DOOR[1] - 3, GY0, L, 90, 'white', 'gh_front')
        s.fill(post_cells & cells, L, 'white', [('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)], 'gh_posts')
        if L in (BAND, WTOP) or L == DOOR_TOP + 1:
            col = 'white'
            band = cells if L != DOOR_TOP + 1 else {(x, y) for x in range(DOOR[0] - 2, DOOR[1] + 3) for y in (GY0, GY0 + 1)}
            s.fill(band, L, col, WOPT, 'gh_band')
        s.fill(cells, L, 'glass', PANE, 'gh_glass')
    # 재배대 위 식물: 초록 기둥 + 꽃
    rr = random.Random(10)
    for (x, y) in sorted(beds):
        if (x - GX0) % 2 == 1 and (y - GY0) % 2 == 1:
            s.put('column', x, y, 2, 0, 'green', 'gh_plants')
            if rr.random() < 0.55:
                s.put('1x1', x, y, 3, 0, rr.choice(['red', 'yellow', 'green', 'white']), 'gh_plants')
    # 지붕: 용마루가 x 방향, 경사는 y 로 1칸/단
    L = WTOP + 1; k = 0
    xs = list(range(GX0, GX1, 2))
    rib = lambda x: (x - GX0) % POST == 0 or x == GX1 - 1
    while True:
        yf = GY0 + k; yb = GY1 - 1 - k
        if yb - yf < 2:
            break
        for x in xs:
            if rib(x):
                s.put('slope', x, yf, L, 0, 'white', 'gh_roof_front')
                s.put('slope', x, yb, L, 180, 'white', 'gh_roof_back')
            else:  # 유리 지붕은 작은 경사 1x2 두 장씩 (창살 결)
                for dx in (0, 1):
                    s.put('slope12', x + dx, yf, L, 0, 'glass', 'gh_roof_front')
                    s.put('slope12', x + dx, yb, L, 180, 'glass', 'gh_roof_back')
        gab = {(x, y) for x in (GX0, GX0 + 1, GX1 - 1, GX1) for y in range(yf + 2, yb)}
        s.fill(gab, L, 'glass', PANE, 'gh_gable')
        last = (yf, yb)
        L += 1; k += 1
    s.fill({(x, y) for x in range(GX0, GX1 + 1) for y in range(last[0] + 1, last[1] + 1)}, L, 'white',
           [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0)], 'gh_roof_front')


def shed(s):
    wall = ring(SX0, SY0, SX1, SY1)
    corners = {(x, y) for (x, y) in wall if (x < SX0 + 2 or x > SX1 - 2) and (y < SY0 + 2 or y > SY1 - 2)}
    door = {(x, y) for x in range(SDOOR[0], SDOOR[1] + 1) for y in (SY0, SY0 + 1)}
    win = {(x, y) for x in (SX0, SX0 + 1, SX1 - 1, SX1) for y in range(SY0 + 9, SY0 + 15)}
    floor = rect(SX0 + 2, SY0 + 2, SX1 - 2, SY1 - 2)
    for L in range(0, SWALL + 1):
        cells = set(wall)
        if L <= 6:
            cells -= door
        if 3 <= L <= 6:
            cells -= win
        s.fill(corners, L, 'white', [('2x2', 0)], 'shed_walls')
        if L == 0:
            s.fill(door, 0, 'gray', WOPT, 'shed_walls')
            s.fill(floor, 0, 'gray', WOPT, 'shed_walls')
        if L == 7:
            s.fill({(x, y) for x in range(SDOOR[0] - 1, SDOOR[1] + 2) for y in (SY0, SY0 + 1)}, L, 'white', WOPT, 'shed_walls')
            s.fill({(x, y) for x in (SX0, SX0 + 1, SX1 - 1, SX1) for y in range(SY0 + 8, SY0 + 16)}, L, 'white', WOPT, 'shed_walls')
        if L == 2:
            s.fill({(x, y) for x in (SX0, SX0 + 1, SX1 - 1, SX1) for y in range(SY0 + 8, SY0 + 16)}, L, 'white', WOPT, 'shed_walls')
        if L <= 6:
            s.fill({(SDOOR[0] - 1, y) for y in (SY0, SY0 + 1)} | {(SDOOR[1] + 1, y) for y in (SY0, SY0 + 1)}, L, 'white', [('1x2', 0)], 'shed_walls')
        s.fill(cells, L, 'brown', WOPT, 'shed_walls')
    L = SWALL + 1; k = 0
    while True:
        xl = SX0 + k; xr = SX1 - 1 - k
        if xr - xl < 2:
            break
        for y in range(SY0, SY1 + 1, 2):
            s.put('slope', xl, y, L, 270, 'red', 'shed_roof')
            s.put('slope', xr, y, L, 90, 'red', 'shed_roof')
        gab = {(x, y) for x in range(xl + 2, xr) for y in (SY0, SY0 + 1, SY1 - 1, SY1)}
        s.fill(gab, L, 'brown', WOPT, 'shed_roof')
        last = (xl, xr)
        L += 1; k += 1
    s.fill({(x, y) for x in range(last[0] + 1, last[1] + 1) for y in range(SY0, SY1 + 1)}, L, 'white',
           [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 90)], 'shed_roof')


def fence(s):
    def side(points, axis):
        for i, (x, y) in enumerate(points):
            if GATE[0] <= x <= GATE[1] and y == FY0:
                continue
            s.put('column', x, y, 0, 0, 'white', 'fence')
            s.put('column', x, y, 1, 0, 'white', 'fence')
            if i + 1 < len(points):
                gap = (points[i + 1][0] - x) if axis == 'x' else (points[i + 1][1] - y)
                for t in ('1x6', '1x4', '1x3', '1x2'):
                    if int(t[2]) > gap:
                        continue
                    rot = 90 if axis == 'x' else 0
                    if s.put(t, x, y, 2, rot, 'white', 'fence'):
                        break
            else:
                s.put('1x1', x, y, 2, 0, 'white', 'fence')
    side([(x, FY0) for x in range(FX0, FX1 + 1, 6)], 'x')
    side([(x, FY1) for x in range(FX0, FX1 + 1, 6)], 'x')  # 모서리 기둥은 x 줄이 먼저 놓는다
    ys = list(range(FY0, FY1, 6)) + [FY1]
    side([(FX0, y) for y in ys], 'y')
    side([(FX1, y) for y in ys], 'y')


def pergola(s):
    for px in (52, 66):
        for L in range(0, 10):
            s.put('2x2', px, 0, L, 0, 'white', 'pergola')
    for x in (52, 58, 62):  # 들보: 양 끝 기둥에 걸치고 가운데는 위 단에서 잇는다
        pass
    s.put('2x6', 52, 0, 10, 90, 'white', 'pergola')
    s.put('2x6', 62, 0, 10, 90, 'white', 'pergola')
    s.put('2x6', 56, 0, 11, 90, 'white', 'pergola')
    s.put('2x2', 62, 0, 11, 0, 'white', 'pergola')
    rr = random.Random(3)
    for x in range(52, 68):
        for y in (0, 1):
            if rr.random() < 0.7:
                s.put('1x1', x, y, 12, 0, rr.choice(['green', 'green', 'red', 'yellow']), 'pergola')


def paths(s):
    s.fill(rect(PATH_X[0], 2, PATH_X[1], GY0 - 1), 0, 'gray', TILE, 'paths')
    s.fill(rect(4, CROSS_Y[0], 106, CROSS_Y[1]), 0, 'gray', TILE, 'paths')
    s.fill(rect(SDOOR[0], CROSS_Y[1] + 1, SDOOR[1], SY0 - 1), 0, 'gray', TILE, 'paths')
    s.fill(rect(52, 0, 67, 1), 0, 'gray', TILE, 'paths')


BEDS = {  # 이름: (x0, y0, x1, y1, 꽃 줄 색 순서)
    'bed_front_left': (6, 5, 52, 21, ['red', 'yellow', 'white']),
    'bed_front_right': (67, 5, 105, 21, ['yellow', 'red', 'white']),
    'bed_mid_left': (18, 30, 52, 44, ['white', 'red', 'yellow']),
    'bed_mid_right': (67, 30, 105, 44, ['red', 'white', 'yellow']),
}


def flower_spots():
    out = []
    for name, (x0, y0, x1, y1, cols) in BEDS.items():
        for y in range(y0 + 1, y1, 2):
            row = (y - y0 - 1) // 4
            for x in range(x0 + 1 + (y // 2) % 2, x1, 2):
                out.append((name, x, y, cols[row % len(cols)]))
    return out


def beds(s):
    for name, (x0, y0, x1, y1, _) in BEDS.items():
        s.fill(ring(x0, y0, x1, y1, 1), 0, 'gray', [('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], name)
        s.fill(rect(x0, y0, x1, y1), 0, 'brown', TILE, name)
        s.fill(ring(x0, y0, x1, y1, 1), 1, 'gray', [('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], name, seed=5)


def flowers(s, n):
    """꽃밭에 블록 n 개를 정확히 쓴다: 꽃 = 초록 줄기 기둥 + 꽃 1x1, 노랑(해바라기)은 줄기 2단.
    블록 수 맞춤에 쓴다. 쓴 블록 수를 돌려준다."""
    spots = flower_spots()
    rr = random.Random(42)
    rr.shuffle(spots)
    used = 0
    for name, x, y, c in spots:
        left = n - used
        if left <= 0:
            break
        if not s.can('column', x, y, 1, 0) or (x, y, 2) in s.g.occ or (x, y, 3) in s.g.occ:
            continue
        k = min(3 if c == 'yellow' else 2, left)
        if k == 1:
            s.put('1x1', x, y, 1, 0, 'green', name)  # 새싹
        else:
            s.put('column', x, y, 1, 0, 'green', name)
            if k == 3:
                s.put('column', x, y, 2, 0, 'green', name)
            s.put('1x1', x, y, k, 0, c, name)
        used += k
    return used


def hedges(s):
    cells = rect(GX0, GY0 - 3, DOOR[0] - 3, GY0 - 2) | rect(DOOR[1] + 3, GY0 - 3, GX1, GY0 - 2)
    side = rect(3, 48, 4, 56) | rect(3, 84, 4, 89) | rect(106, 48, 107, 89)
    for L in range(0, 3):
        s.fill(cells | side, L, 'green', BIG + [('1x2', 0), ('1x2', 90), ('1x1', 0)], 'hedges')


TREES = [(101, 52), (101, 68), (101, 84), (11, 48), (5, 36)]


def trees(s):
    prof = [1, 2, 3, 4, 4, 4, 3, 2, 1]
    for i, (cx, cy) in enumerate(TREES):
        tag = 'trees'
        for L in range(0, 8):
            s.put('2x2', cx, cy, L, 0, 'brown', tag)
        for j, r in enumerate(prof):
            L = 8 + j
            cells = {(x, y) for x in range(cx - r, cx + r + 2) for y in range(cy - r, cy + r + 2)
                     if (x - cx - 0.5) ** 2 + (y - cy - 0.5) ** 2 <= (r + 0.6) ** 2}
            s.fill(cells, L, 'green', BIG + [('1x2', 0), ('1x2', 90), ('1x1', 0)], tag, seed=i)
        rr = random.Random(i + 77)
        for b in [b for b in s.steps if s.tag[b.id] == tag and b.color == 'green' and b.type == '1x1']:
            pass
        # 열매: 캐노피 윗면에 빨간 1x1
        for _ in range(10):
            x = cx + rr.randint(-3, 4); y = cy + rr.randint(-3, 4)
            for L in range(17, 9, -1):
                if (x, y, L - 1) in s.g.occ and s.put('1x1', x, y, L, 0, 'red', tag):
                    break


def pots(s):
    for y in (6, 14, 30, 38):
        for x in (53, 65):
            s.put('2x2', x, y, 0, 0, 'red', 'pots')
            s.put('2x2', x, y, 1, 0, 'red', 'pots')
            s.put('2x2', x, y, 2, 0, 'green', 'pots')
            s.put('1x1', x, y, 3, 0, 'yellow', 'pots')
    # 헛간 앞 화분 더미 (빨간 화분 2단 + 초록 잎)
    for i, (x, y) in enumerate([(4, 54), (7, 55), (17, 55), (19, 53), (20, 56)]):
        s.put('2x2', x, y, 0, 0, 'red', 'pots')
        if i % 2 == 0:
            s.put('2x2', x, y, 1, 0, 'red', 'pots')
        s.put('2x2', x, y, 1 + (i % 2 == 0), 0, 'green', 'pots')
    # 앞 울타리 안쪽 낮은 생울타리
    for L in (0, 1):
        s.fill(rect(3, 2, 48, 3) | rect(71, 2, 107, 3), L, 'green', BIG + [('1x2', 0), ('1x2', 90), ('1x1', 0)], 'hedges')
    # 벤치 2개 (갈색 판 + 흰 다리)
    for bx in (40, 72):
        for dx in (0, 5):
            s.put('1x2', bx + dx, 22, 0, 0, 'white', 'pots')
        s.put('2x6', bx, 22, 1, 90, 'brown', 'pots')


def build_a(n_flowers):
    s = P()
    greenhouse(s)
    shed(s)
    paths(s)
    beds(s)
    hedges(s)
    trees(s)
    fence(s)
    pergola(s)
    pots(s)
    base = len(s.steps)
    used = flowers(s, n_flowers)
    return s, base, used


def build_new_a():
    s, base, _ = build_a(0)
    need = TARGET - base
    s, base, used = build_a(need)
    if len(s.steps) != TARGET:
        raise SystemExit(f"블록 수 {len(s.steps)} != {TARGET} (기본 {base}, 꽃밭 {used}/{need})")
    return s


def _outward(b):
    x, y = b.pos[0], b.pos[1]
    return min(x, y, FW - 1 - x, FD - 1 - y)


def ordered_steps(s):
    order = sorted(s.steps, key=lambda b: (b.layer, _outward(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], \
        [s.tag[b.id] for b in order]


# ---------------------------------------------------------------- 폐허
def _rests(g, b):
    if b.layer == 0:
        return True
    return any((x, y, b.layer - 1) in g.occ and (x, y) in g.blocks[g.occ[(x, y, b.layer - 1)]].top_contact()
               for x, y in b.bottom_contact())


def _settle(g, removed):
    """매달린 블록·바닥과 끊긴 블록을 반복해서 뺀다 (실제라면 떨어졌을 것)."""
    while True:
        bad = [i for i, b in g.blocks.items() if not _rests(g, b)]
        bad += [i for i in st.unstable_blocks(g) if i not in bad]
        if not bad:
            return
        for i in bad:
            removed.append(g.remove(i))


def ruin(s, seed=10):
    rnd = random.Random(seed)
    g = Grid()
    for b in s.steps:
        g.place(Block(b.id, b.type, b.color, b.pos, b.rot))
    tag = s.tag
    removed = []

    def rm(pred):
        for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if b.id in g.blocks and pred(b):
                removed.append(g.remove(b.id))

    # 온실 지붕: 왼쪽 끝 아래쪽만 유리가 조금 남고 나머지는 내려앉음. 흰 서까래는 몇 줄만 들쭉날쭉
    rib_keep = {}
    for b in s.steps:
        if tag[b.id] in ('gh_roof_front', 'gh_roof_back') and b.color == 'white' and b.type == 'slope':
            key = (b.pos[0], tag[b.id])
            if key not in rib_keep:
                rib_keep[key] = WTOP + (rnd.choice([0, 0, 2, 4, 7, 11, 16, 21]) if rnd.random() < 0.7 else 0)

    def roof_keep(b):
        if b.type == 'slope' and b.color == 'white':
            return b.layer <= rib_keep.get((b.pos[0], tag[b.id]), 0)
        if tag[b.id] == 'gh_gable':
            return b.pos[0] < GX0 + 2 and b.layer <= WTOP + 9 - (b.pos[1] % 5 == 0) * 3
        lim = WTOP + 9 - (b.pos[0] - GX0) * 0.45 + rnd.uniform(-1.5, 1.5)
        return b.layer <= lim and rnd.random() < 0.8
    rm(lambda b: tag[b.id] in ('gh_roof_front', 'gh_roof_back', 'gh_gable') and not roof_keep(b))
    # 온실 벽: 기둥마다 남은 높이가 다르고, 유리는 아래쪽이 듬성듬성 남음
    post_h = {}
    for b in s.steps:
        if tag[b.id] == 'gh_posts':
            post_h.setdefault((b.pos[0] // 2, b.pos[1] // 2), rnd.choice([5, 7, 9, 11, 13, 15, 15, 15]))
    rm(lambda b: tag[b.id] == 'gh_posts' and b.layer > post_h[(b.pos[0] // 2, b.pos[1] // 2)])
    rm(lambda b: tag[b.id] == 'gh_glass' and (b.layer > 12 - (b.pos[0] - GX0) * 0.08 or rnd.random() < 0.3))
    rm(lambda b: tag[b.id] in ('gh_band', 'gh_front') and rnd.random() < 0.45)
    # 기단: 앞 오른쪽 모서리가 무너짐 + 군데군데 빠짐
    rm(lambda b: tag[b.id] == 'gh_base' and b.layer >= 1 and
       (math.hypot(b.pos[0] - GX1, b.pos[1] - GY0) < 9 - b.layer * 1.5 or rnd.random() < 0.08))
    rm(lambda b: tag[b.id] in ('gh_glass', 'gh_posts', 'gh_band') and math.hypot(b.pos[0] - GX1, b.pos[1] - GY0) < 14)
    # 온실 안 식물: 절반 쓰러짐
    rm(lambda b: tag[b.id] == 'gh_plants' and rnd.random() < 0.5)
    # 헛간: 지붕 가운데 꺼짐 + 앞 오른쪽 모서리 무너짐
    hx, hy = (SX0 + SX1) / 2, SY0 + 13
    rm(lambda b: tag[b.id] == 'shed_roof' and (math.hypot(b.pos[0] - hx, b.pos[1] - hy) < 6 or rnd.random() < 0.1))
    rm(lambda b: tag[b.id] == 'shed_walls' and b.layer > 2 and
       math.hypot(b.pos[0] - SX1, b.pos[1] - SY0) < 8 - (b.layer - 3) * 0.3)
    rm(lambda b: tag[b.id] == 'shed_walls' and b.layer > 0 and rnd.random() < 0.05)
    # 화원: 꽃 절반 쓰러짐, 울타리·퍼걸러 무너짐, 생울타리·나무 듬성듬성
    rm(lambda b: tag[b.id].startswith('bed_') and b.layer >= 2 and rnd.random() < 0.5)
    rm(lambda b: tag[b.id] == 'fence' and (b.layer == 2 and rnd.random() < 0.6 or rnd.random() < 0.2))
    rm(lambda b: tag[b.id] == 'pergola' and (b.layer >= 10 or (b.pos[0] > 60 and b.layer > 3)))
    rm(lambda b: tag[b.id] == 'hedges' and b.layer >= 1 and rnd.random() < 0.4)
    rm(lambda b: tag[b.id] == 'trees' and b.color != 'brown' and rnd.random() < 0.5)
    rm(lambda b: tag[b.id] == 'pots' and b.layer >= 1 and rnd.random() < 0.5)
    _settle(g, removed)
    # 빠진 블록은 원래 자리 근처에 떨어진 채로 (사라지지 않음)
    rnd2 = random.Random(seed + 1)
    failed = []
    for b in sorted(removed, key=lambda b: (b.layer, b.id)):
        done = False
        sig = 1.0 + b.layer * 0.1
        for L in range(0, 12):
            for _ in range(40):
                x = int(round(b.pos[0] + rnd2.gauss(0, sig)))
                y = int(round(b.pos[1] + rnd2.gauss(0, sig) - (1.5 if b.layer > 4 else 0)))
                nb = Block(b.id, b.type, b.color, (x, y, L), rnd2.choice((0, 90, 180, 270)))
                if any(not (0 <= cx < FW and 0 <= cy < FD) or (cx, cy, L) in g.occ for cx, cy in nb.cells()):
                    continue
                if not _rests(g, nb):
                    continue
                g.place(nb)
                done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    if failed:
        left = aging.place_fallen(g, failed, (GX0, GY0, GX1, GY1), (FW, FD), rnd2, max_layer=6)
        if left:
            raise SystemExit(f"떨어진 블록 {len(left)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    p = aging.AgingParams(seed=seed)
    aging.assign_conditions(g, p)
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, len(removed)


def main(out_dir=None):
    out = Path(out_dir) if out_dir else ROOT / "export" / "plots" / "plot_10"
    s = build_new_a()
    steps, tags = ordered_steps(s)
    ok, bad = st.build_order_stable(steps)
    assert ok, f"재건 순서 지지 실패: step {bad}"
    old, nfall = ruin(s)
    key = lambda b: f"{b.type}:{b.color}"
    supply = Counter(map(key, old.blocks.values()))
    demand = Counter(map(key, steps))
    assert supply == demand, "폐허와 재건 A 의 블록 구성이 다르다"
    so = st.safe_order(old)
    assert so["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": 10, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": 10, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = out / "plot.json"
    plot = json.loads(pj.read_text(encoding="utf-8")) if pj.exists() else {"plot": 10}
    plot.update({"footprint": [FW, FD], "supply": dict(sorted(supply.items())), "variants": ["A"],
                 "self_sufficient_A": True})
    save_json(pj, plot)
    cols = Counter(b.color for b in steps)
    parts = Counter(tags)
    top = max(b.layer for b in steps)
    print(f"new_A {len(steps)}  old {len(old.blocks)}  (폐허에서 떨어진 블록 {nfall})  최고 단 {top} = {(top + 1) * 0.228:.2f} m")
    print("색: " + ", ".join(f"{c} {n} ({n / len(steps):.0%})" for c, n in cols.most_common()))
    print("부위: " + ", ".join(f"{k} {n}" for k, n in sorted(parts.items())))
    print("종류: " + ", ".join(f"{k} {n}" for k, n in Counter(b.type for b in steps).most_common()))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
