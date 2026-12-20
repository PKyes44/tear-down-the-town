"""부지 10 "온실·화원" 생성기 (CLAUDE.md 5장 데이터 산출물).

  python -I blender/plots/plot_10.py [출력폴더]   -> old.json, new_A.json, plot.json (supply 갱신)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
폐허(old) = 재건 A 와 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17 결정).

2026-12-20 다시 설계 (design/BUILDING_BRIEF.md, 영국 시골 마을 거리):
  빅토리아풍 큰 온실. 흰 회반죽 벽(한 겹) 2층 높이 + 큰 유리창, 길 쪽으로 박공 두 개를 세운
  가파른 유리 지붕 두 동(M자), 가운데 골짜기 밑 앞문, 보일러 굴뚝 2개. 색은 recolor.py v6 부지 10 (흰 칠 틀 + 유리).
  부지 112x96칸 중 건물 102x84칸 (약 80%). 정면 = -y (길, 남쪽), 앞 벽이 부지 가장자리에 붙는다.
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

# 건물 벽 사각형 (칸, 포함). 박공이 앞(길)·뒤, 옆 처마는 x=BX0-1, BX1+1 (1칸 돌출)
BX0, BY0, BX1, BY1 = 5, 1, 106, 83
WTOP = 23            # 벽 맨 위 단 (24단 = 5.5 m, 2층)
RBASE = WTOP + 1     # 처마 단
PLINTH = 2           # 돌 굽도리 0..2
FLOOR_BAND = 12      # 1층·2층 사이 띠
SPINE_X = 55         # 왼 동·오른 동 사이 기둥 줄 (x 55..56)
DOOR = (52, 59)      # 앞문 x 범위 (8칸)
DOOR_TOP = 13
# 지붕 동: (x0, y0, x1, y1, 용마루 방향). 높이 = RBASE + 처마선까지 거리
ROOFS = [
    (BX0 - 1, BY0, SPINE_X, BY1, 'y'),       # 왼 동 (박공이 길 쪽)
    (SPINE_X + 1, BY0, BX1 + 1, BY1, 'y'),   # 오른 동
]
RIB = 8              # 흰 서까래 간격
CHIMNEYS = [(29, 76), (81, 76)]   # 2x4 굴뚝 (x, y) 최소 모서리, 용마루 뒤쪽

BIG = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0)]
LINE = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
PANE = [('1x2', 0), ('1x2', 90), ('1x1', 0)]
TILE = [('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
UPHILL = {(0, 1): 0, (0, -1): 180, (1, 0): 270, (-1, 0): 90}   # 오르막 방향 -> 경사 블록 rot


class P:
    """블록 놓기 도우미. 놓을 때마다 겹침·부지 안·아래 받침을 확인한다."""

    def __init__(s):
        s.g = Grid()
        s.steps = []
        s.tag = {}

    def can(s, t, x, y, L, rot):
        b = Block(-1, t, 'white', (x, y, L), rot)
        for cx, cy in b.cells():
            if not (0 <= cx < FW and 0 <= cy < FD) or (cx, cy, L) in s.g.occ:
                return None
        if L > 0 and not any((cx, cy, L - 1) in s.g.occ and (cx, cy) in s.g.blocks[s.g.occ[(cx, cy, L - 1)]].top_contact()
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

    def fill(s, cells, L, c, opts, tag, stagger=False):
        """cells 를 큰 블록부터 채운다 (칸 안에 들어가고 받침이 있을 때만).
        stagger: 홀수 단은 줄 첫 블록을 3칸으로 해서 이음매를 엇갈린다 (벽돌 쌓기)."""
        cells = set(cells)
        size = lambda t: int(t[0]) * int(t[2])
        opts = sorted(opts, key=lambda q: -size(q[0]))
        for (x, y) in sorted(cells):
            if (x, y, L) in s.g.occ:
                continue
            o = opts
            if stagger and L % 2 and (x - 1, y) not in cells and (x, y - 1) not in cells:
                o = [q for q in opts if q[0] in ('1x3', '2x3')] + opts
            for t, rot in o:
                b = s.can(t, x, y, L, rot)
                if b and all(cc in cells for cc in b.cells()):
                    s.put(t, x, y, L, rot, c, tag)
                    break


def rect(x0, y0, x1, y1):
    return {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)}


def outline(x0, y0, x1, y1):
    return {(x, y) for (x, y) in rect(x0, y0, x1, y1) if x in (x0, x1) or y in (y0, y1)}


# ---------------------------------------------------------------- 지붕 높이
def roof_at(x, y):
    """(높이 단, 오르막 방향 또는 None(용마루), 지붕 동 번호) 또는 None. 여러 동이 겹치면 높은 쪽."""
    best = None
    for i, (x0, y0, x1, y1, ax) in enumerate(ROOFS):
        if not (x0 <= x <= x1 and y0 <= y <= y1):
            continue
        d0, d1 = (y - y0, y1 - y) if ax == 'x' else (x - x0, x1 - x)
        h = RBASE + min(d0, d1)
        if abs(d0 - d1) <= 1:
            up = None   # 용마루 줄
        elif ax == 'x':
            up = (0, 1) if d0 < d1 else (0, -1)
        else:
            up = (1, 0) if d0 < d1 else (-1, 0)
        if best is None or h > best[0]:
            best = (h, up, i)
    return best


def is_rib(x, y, i):
    v = x - BX0 if ROOFS[i][4] == 'x' else y - BY0
    return v % RIB in (0, 1)


# ---------------------------------------------------------------- 재건 A
def wall_sides():
    w = outline(BX0, BY0, BX1, BY1)
    return {'wall_front': {c for c in w if c[1] == BY0}, 'wall_back': {c for c in w if c[1] == BY1 and c[0] not in (BX0, BX1)},
            'wall_left': {c for c in w if c[0] == BX0 and c[1] != BY0}, 'wall_right': {c for c in w if c[0] == BX1 and c[1] != BY0}}


def walls(s):
    wall = outline(BX0, BY0, BX1, BY1)
    corners = {(x, y) for (x, y) in wall if (x in (BX0, BX0 + 1, BX1 - 1, BX1) and y in (BY0, BY1))
               or (y in (BY0, BY0 + 1, BY1 - 1, BY1) and x in (BX0, BX1))}
    # 창: 앞·뒤 벽은 x 로, 옆 벽은 y 로 10칸마다 4칸 (모서리·문 주변 피함)
    win = set()
    for (x, y) in wall:
        u, n = (x - BX0, BX1 - BX0) if y in (BY0, BY1) else (y - BY0, BY1 - BY0)
        if u % 10 in (4, 5, 6, 7) and 4 <= u <= n - 4:
            win.add((x, y))
    win -= corners
    win -= {(x, BY0) for x in range(DOOR[0] - 2, DOOR[1] + 3)}
    win -= {(x, y) for (x, y) in win if 38 <= x <= 73 and y == BY0 and False}
    door = {(x, BY0) for x in range(DOOR[0], DOOR[1] + 1)}
    win_layers = set(range(4, FLOOR_BAND - 1)) | set(range(FLOOR_BAND + 2, WTOP - 2))
    sides = wall_sides()
    for L in range(0, WTOP + 1):
        if L <= PLINTH:
            s.fill(wall - (door if L >= 1 else set()), L, 'gray', LINE, 'wall_plinth', stagger=True)
            continue
        if L <= DOOR_TOP:
            s.fill(door, L, 'glass', PANE, 'door')
            s.fill({(DOOR[0] - 1, BY0), (DOOR[1] + 1, BY0)}, L, 'white', [('1x1', 0)], 'door')
        if L == DOOR_TOP + 1:
            s.fill({(x, BY0) for x in range(DOOR[0] - 2, DOOR[1] + 3)}, L, 'cream', LINE, 'door')
        if L in win_layers:
            s.fill(win, L, 'glass', [('1x4', 0), ('1x4', 90)] + PANE, 'windows')
        if L in (FLOOR_BAND, WTOP):
            s.fill(wall, L, 'cream', LINE, 'wall_band', stagger=True)
        s.fill(corners, L, 'cream', [('1x2', 0), ('1x2', 90), ('1x1', 0)], 'wall_quoin')
        for tag, cells in sides.items():
            s.fill(cells, L, 'white', LINE, tag, stagger=True)


def spine(s):
    """왼 동·오른 동 사이: 흰 2x2 기둥 6칸마다 + 맨 위 2x6 들보 (골짜기 지붕을 받친다)."""
    for y in range(BY0 + 1, BY1 - 1, 6):
        for L in range(0, WTOP):
            s.put('2x2', SPINE_X, y, L, 0, 'white', 'spine')
    s.fill(rect(SPINE_X, BY0 + 1, SPINE_X + 1, BY1 - 1), WTOP, 'white',
           [('2x6', 0), ('2x4', 0), ('2x3', 0), ('2x2', 0)], 'spine')


def chimneys(s):
    for i, (cx, cy) in enumerate(CHIMNEYS):
        top = max(roof_at(cx + dx, cy + dy)[0] for dx in (0, 1) for dy in range(4)) + 4
        for L in range(0, top + 1):
            s.put('2x4', cx, cy, L, 0, 'gray' if L < top - 1 else 'cream', f'chimney_{i}')
        s.put('2x2', cx, cy + 1, top + 1, 0, 'gray', f'chimney_{i}')   # 굴뚝 갓


def gables(s):
    """벽 위 박공: 벽 칸마다 (지붕 높이 - 2) 단까지 (지붕 경사가 그 위에 얹힌다)."""
    wall = outline(BX0, BY0, BX1, BY1)
    for L in range(RBASE, 80):
        cells = {(x, y) for (x, y) in wall if roof_at(x, y) and L <= roof_at(x, y)[0] - 2}
        if not cells:
            break
        # 앞·뒤 박공마다 끝이 뾰족한 큰 유리창 (빅토리아 온실 박공)
        k = L - RBASE
        win = {(x, y) for (x, y) in cells if y in (BY0, BY1) and 1 <= k <= 16
               and any(abs(x - xc) <= (5 if k <= 11 else 5 - (k - 11)) for xc in (29.5, 81.5))}
        s.fill(win, L, 'glass', [('1x4', 90), ('1x2', 90), ('1x1', 0)], 'gable')
        s.fill(cells, L, 'white', LINE, 'gable', stagger=True)


def roof(s):
    cells = {(x, y) for x in range(FW) for y in range(FD) if roof_at(x, y)}
    H = {c: roof_at(*c) for c in cells}
    top = max(h for h, _, _ in H.values())
    for L in range(RBASE, top + 1):
        for (x, y) in sorted(c for c in cells if H[c][0] == L):
            if (x, y, L) in s.g.occ:
                continue
            h, up, i = H[(x, y)]
            tag = f'roof_{i}'
            c = 'white' if is_rib(x, y, i) else 'glass'
            if up is None:
                s.put('1x1', x, y, L, 0, 'white', tag)
                continue
            ux, uy = up
            rot = UPHILL[up]
            # 옆 칸(오르막과 직각)이 같은 높이·방향·색이면 2x2 경사, 아니면 1x2 작은 경사
            tx, ty = (1, 0) if ux == 0 else (0, 1)
            side = (x + tx, y + ty)
            done = False
            if side in H and H[side][:2] == (h, up) and is_rib(*side, H[side][2]) == is_rib(x, y, i):
                done = s.put('slope', min(x, x + ux), min(y, y + uy), L, rot, c, tag)
            if not done:
                done = s.put('slope12', min(x, x + ux), min(y, y + uy), L, rot, c, tag)
            if not done:
                s.put('1x1', x, y, L, 0, c, tag)


def interior(s):
    """온실 안: 회색 통로 + 갈색 흙 화단 (식물은 plants 가 블록 수 맞춤에 쓴다)."""
    inner = rect(BX0 + 1, BY0 + 1, BX1 - 1, BY1 - 1)
    aisle = {(x, y) for (x, y) in inner if DOOR[0] <= x <= DOOR[1] or 40 <= y <= 45}
    s.fill(aisle, 0, 'gray', BIG, 'floor')
    beds = {(x, y) for (x, y) in inner - aisle if x % 12 not in (0, 1, 2) and y % 10 not in (0, 1, 2)}
    s.fill(beds, 0, 'brown', BIG + PANE, 'beds')
    return beds


def plants(s, beds, n):
    """화단 위 식물로 블록 n 개를 정확히 쓴다: 초록 줄기 기둥 1~4단 + 잎·꽃 1x1."""
    rr = random.Random(42)
    spots = sorted((x, y) for (x, y) in beds if x % 3 == 0 and y % 3 == 0)
    rr.shuffle(spots)
    used = 0
    for (x, y) in spots:
        left = n - used
        if left <= 0:
            break
        if not s.can('column', x, y, 1, 0):
            continue
        h = min(rr.choice([1, 2, 2, 3, 4]), left)
        k = sum(1 for L in range(1, 1 + h) if s.put('column', x, y, L, 0, 'green', 'plants'))
        if k < left and s.put('1x1', x, y, 1 + k, 0, rr.choice(['green', 'green', 'red', 'yellow', 'white']), 'plants'):
            k += 1
        used += k
    return used


def garden(s):
    """뒤 처마 밑 좁은 뜰과 옆 띠: 회색 판석 길 + 낮은 생울타리 + 흰 울타리."""
    s.fill(rect(BX0, BY1 + 2, BX1, BY1 + 3), 0, 'gray', TILE, 'garden')
    for L in (0, 1):
        s.fill(rect(BX0, BY1 + 6, BX1, BY1 + 7), L, 'green', BIG + PANE, 'garden')
    for x in range(1, FW - 6, 6):
        s.put('column', x, FD - 2, 0, 0, 'white', 'garden')
        s.put('column', x, FD - 2, 1, 0, 'white', 'garden')
        s.put('1x6', x, FD - 2, 2, 90, 'white', 'garden')


def window_boxes(s):
    """길 쪽 앞 벽 밑 화분 띠: 갈색 화분 + 빨강·노랑·흰 꽃 (영국 마을 거리 느낌)."""
    rr = random.Random(7)
    for x in range(BX0, BX1 + 1):
        if DOOR[0] - 1 <= x <= DOOR[1] + 1:
            continue
        s.put('1x1', x, 0, 0, 0, 'brown', 'flower_boxes')
    for x in range(BX0, BX1 + 1):
        if (x, 0, 0) in s.g.occ and rr.random() < 0.8:
            s.put('1x1', x, 0, 1, 0, rr.choice(['red', 'red', 'yellow', 'white', 'green']), 'flower_boxes')


def build_a(n_plants):
    s = P()
    walls(s)
    spine(s)
    chimneys(s)
    gables(s)
    roof(s)
    beds = interior(s)
    garden(s)
    window_boxes(s)
    base = len(s.steps)
    used = plants(s, beds, n_plants)
    return s, base, used


def build_new_a():
    _, base, _ = build_a(0)
    need = TARGET - base
    if need < 0:
        raise SystemExit(f"기본 구조만 {base}개로 목표 {TARGET} 초과")
    s, base, used = build_a(need)
    if len(s.steps) != TARGET:
        raise SystemExit(f"블록 수 {len(s.steps)} != {TARGET} (기본 {base}, 식물 {used}/{need})")
    return s


def ordered_steps(s):
    key = lambda b: (b.layer, min(b.pos[0], b.pos[1], FW - 1 - b.pos[0], FD - 1 - b.pos[1]), b.pos[0], b.pos[1])
    order = sorted(s.steps, key=key)
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], [s.tag[b.id] for b in order]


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

    def rib_key(b):
        i = int(tag[b.id][-1])
        return (i, (b.pos[0] if ROOFS[i][4] == 'x' else b.pos[1]) // RIB, b.pos[0] < SPINE_X + 1)

    # 유리 지붕: 흰 서까래 몇 줄만 들쭉날쭉 남고, 유리는 왼쪽 처마 쪽에 조금만
    rib_h = {}
    for b in s.steps:
        if tag[b.id].startswith('roof_') and b.color == 'white':
            rib_h.setdefault(rib_key(b), RBASE + (rnd.choice([0, 2, 5, 9, 13, 19, 30]) if rnd.random() < 0.6 else -1))

    def roof_keep(b):
        if b.color == 'white':
            return b.layer <= rib_h[rib_key(b)]
        return b.pos[0] < 30 and b.layer < RBASE + 14 - b.pos[1] * 0.12 and rnd.random() < 0.85
    rm(lambda b: tag[b.id].startswith('roof_') and not roof_keep(b))
    # 오른쪽 굴뚝은 부러지고, 박공은 듬성듬성
    rm(lambda b: tag[b.id] == 'chimney_1' and b.layer > RBASE + 3)
    rm(lambda b: tag[b.id] == 'gable' and (b.pos[0] > 70 and b.pos[1] < 5 and b.layer > RBASE + 6 or rnd.random() < 0.15))
    # 벽: 앞 오른쪽 모서리가 크게 무너지고, 벽 위쪽은 들쭉날쭉, 유리는 거의 다 깨짐
    rm(lambda b: tag[b.id].startswith(('wall', 'gable', 'door')) and b.layer > 2
       and math.hypot(b.pos[0] - BX1, b.pos[1] - BY0) < 30 - b.layer * 0.7)
    edge = {k: WTOP - rnd.choice([0, 0, 1, 3, 5, 8, 11]) for k in range(0, 200, 4)}
    rm(lambda b: tag[b.id].startswith('wall') and b.layer > edge[(b.pos[0] if b.pos[1] in (BY0, BY1) else 100 + b.pos[1]) // 4 * 4])
    rm(lambda b: tag[b.id] in ('windows', 'door') and b.color == 'glass' and (b.layer > 6 or rnd.random() < 0.6))
    rm(lambda b: tag[b.id].startswith('wall') and b.layer > 3 and rnd.random() < 0.05)
    # 가운데 기둥 줄: 몇 개만 끝까지 남음
    post_h = {}
    rm(lambda b: tag[b.id] == 'spine' and b.layer > post_h.setdefault(b.pos[1] // 6, rnd.choice([3, 6, 9, 14, WTOP, WTOP])))
    # 안: 식물 대부분 쓰러짐, 뜰·생울타리 듬성듬성
    rm(lambda b: tag[b.id] == 'plants' and rnd.random() < 0.6)
    rm(lambda b: tag[b.id] == 'garden' and b.layer >= 1 and rnd.random() < 0.45)
    _settle(g, removed)
    # 빠진 블록은 원래 자리 아래로 떨어져 무더기가 된다 (사라지지 않음)
    rnd2 = random.Random(seed + 1)
    failed = []
    for b in sorted(removed, key=lambda b: (b.layer, b.id)):
        done = False
        sig = 1.0 + b.layer * 0.08
        for L in range(0, 14):
            for _ in range(30):
                x = int(round(b.pos[0] + rnd2.gauss(0, sig)))
                y = int(round(b.pos[1] + rnd2.gauss(0, sig)))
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
        left = aging.place_fallen(g, failed, (BX0, BY0, BX1, BY1), (FW, FD), rnd2, max_layer=8)
        if left:
            raise SystemExit(f"떨어진 블록 {len(left)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    aging.assign_conditions(g, aging.AgingParams(seed=seed))
    h = Grid()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, len(removed)


def main(out_dir=None):
    out = Path(out_dir) if out_dir else ROOT / "export" / "plots" / "plot_10"
    out.mkdir(parents=True, exist_ok=True)
    s = build_new_a()
    steps, tags = ordered_steps(s)
    ok, bad = st.build_order_stable(steps)
    assert ok, f"재건 순서 지지 실패: step {bad} {steps[bad]}"
    old, nfall = ruin(s)
    key = lambda b: f"{b.type}:{b.color}"
    supply = Counter(map(key, old.blocks.values()))
    demand = Counter(map(key, steps))
    assert supply == demand, "폐허와 재건 A 의 블록 구성이 다르다"
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": 10, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": 10, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    src = ROOT / "export" / "plots" / "plot_10" / "plot.json"
    plot = json.loads(src.read_text(encoding="utf-8")) if src.exists() else {"plot": 10}
    plot.update({"footprint": [FW, FD], "supply": dict(sorted(supply.items())), "variants": ["A"],
                 "self_sufficient_A": True})
    save_json(out / "plot.json", plot)
    cols = Counter(b.color for b in steps)
    top = max(b.layer for b in steps)
    cover = (BX1 - BX0 + 3) * (BY1 - BY0 + 1) / (FW * FD)
    print(f"new_A {len(steps)}  old {len(old.blocks)}  (폐허에서 떨어진 블록 {nfall})  "
          f"최고 단 {top} = {(top + 1) * 0.228:.1f} m  건물 덮음 {cover:.0%}")
    print("색: " + ", ".join(f"{c} {n} ({n / len(steps):.0%})" for c, n in cols.most_common()))
    print("부위: " + ", ".join(f"{k} {n}" for k, n in sorted(Counter(tags).items())))
    print("종류: " + ", ".join(f"{k} {n}" for k, n in Counter(b.type for b in steps).most_common()))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
