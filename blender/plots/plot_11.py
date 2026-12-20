"""부지 11 "풍차" 생성기 v2 (2026-12-20 지침 design/BUILDING_BRIEF.md: 크게, 길에 붙여, 2~3층, 가파른 지붕, 굴뚝, v6 색).

  python -I blender/plots/plot_11.py --count            블록 수·부위·안정 확인
  python -I blender/plots/plot_11.py --preview <dir>    시안 JSON (old.json, new_A.json)
  python -I blender/plots/plot_11.py --export           export/plots/plot_11/{old,new_A,parts}.json + plot.json(supply, 카메라)

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
로컬 격자 60x60칸 = 11.4 m. 정면 = -y (y=0 쪽 = 길, 월드 동쪽, facing 90). +x = 북쪽.

재건 A (v6 색, recolor.py 11번: 흰 회반죽 탑 + 검은 나무 갓):
  - 풍차 탑: 정면 오른쪽, 길에 붙은 흰 회반죽 팔각 탑 + 검은 나무 원뿔 갓 + 흰 천·검은 살 날개 X자 (길 쪽을 본다)
  - 방앗간 집: 정면 왼쪽 3층, 흰 회반죽 + 검은 목골조, 가파른 기와 맞배지붕(용마루 길과 나란히), 붉은 벽돌 굴뚝 2개
  - 곡식 창고: 뒤쪽 전체 폭 2층, 붉은 벽돌 + 묵은 기와 맞배지붕, 굴뚝
  - 오른쪽 좁은 마당: 자루, 꽃
벽은 한 겹 (속 비움, 지침). 폐허 = 같은 블록 집합을 무너뜨린 것 (색도 같음, 낡음은 셰이더).
"""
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

PLOT = 11
TARGET = 3892
FW, FD = 60, 60

# 색 (palette v6)
PLASTER, TIMBER, TILE, TILE_D, BRICK, STONE_C, GREEN, SACK = 'white', 'timber', 'red', 'tile_dark', 'barn_red', 'gray', 'green', 'yellow'

# 탑: 정면 오른쪽, 정면(y=3)이 길 쪽
CX, CY = 41, 16            # 팔각 중심 (칸 경계). 탑 앞면 y=5, 날개 면 y=1 과 4칸 띄움
TOP = 29                   # 탑 벽 마지막 단 (0..29 = 30단, 6.8 m)
R_IN = 9                   # 탑 안쪽 반폭 (고정). 바깥 반폭 11 → 10 (16단부터), 두께 2 → 1


def tower_r(L):
    return 11 if L <= 15 else 10


def octa(x, y, r):
    dx = abs(x + 0.5 - CX); dy = abs(y + 0.5 - CY)
    k = round(r * 0.42)
    return dx <= r and dy <= r and dx + dy <= r + k


def ring_cells(r, t):
    return {(x, y) for x in range(CX - r, CX + r) for y in range(CY - r, CY + r)
            if octa(x, y, r) and not octa(x, y, r - t)}


def disk_cells(r):
    return {(x, y) for x in range(CX - r, CX + r) for y in range(CY - r, CY + r) if octa(x, y, r)}


# 날개 (길 쪽 면 y=YS)
HUB = TOP + 2
YS = 1
ARM = HUB - 4              # 아래 팔 끝 = 4단 (돌 받침 0..3단)
RUN = 6
SLOPE = 0.58               # 단마다 바깥으로 0.58칸 (약 64도)

# 방앗간 집 (정면 왼쪽): x 1..27, y 3..24, 벽 20단 (3층), 용마루 x 방향
H0 = (1, 3, 27, 22, 20)
# 곡식 창고 (뒤): x 1..58, y 36..57, 벽 10단 (2층, 다락), 용마루 x 방향
G0 = (1, 36, 58, 22, 10)

WALL1 = [('1x6', 0), ('1x6', 90), ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
STONE = [('2x6', 0), ('2x6', 90), ('2x3', 0), ('2x3', 90), ('2x4', 0), ('2x4', 90), ('2x2', 0), ('1x4', 0), ('1x4', 90),
         ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
FLAT = [('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('2x2', 0), ('1x3', 0), ('1x3', 90),
        ('1x2', 0), ('1x2', 90), ('1x1', 0)]

AGING_SEED = 11


class B:
    def __init__(s):
        s.g = Grid(); s.steps = []; s.tag = {}

    def put(s, t, x, y, L, rot, c, tag):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        s.g.place(b); s.steps.append(b); s.tag[b.id] = tag
        return b

    def free(s, t, x, y, L, rot):
        b = Block(-1, t, 'gray', (x, y, L), rot)
        return all(0 <= cx < FW and 0 <= cy < FD and (cx, cy, L) not in s.g.occ for cx, cy in b.cells())

    def supported(s, t, x, y, L, rot):
        if L == 0:
            return True
        b = Block(-1, t, 'gray', (x, y, L), rot)
        for cx, cy in b.bottom_contact():
            o = s.g.occ.get((cx, cy, L - 1))
            if o is not None and (cx, cy) in s.g.blocks[o].top_contact():
                return True
        return False

    def ok(s, t, x, y, L, rot):
        return s.free(t, x, y, L, rot) and s.supported(t, x, y, L, rot)

    def fill(s, cells, L, c, opts, tag, mix=True, seed=0):
        """cells 를 블록으로 채운다. 받침이 없는 자리는 건너뛴다 (떠 있는 블록 금지)."""
        rr = random.Random(L * 7919 + seed + len(s.steps))
        for (x, y) in sorted(cells):
            if (x, y, L) in s.g.occ:
                continue
            o = list(opts)
            if mix:  # 긴 블록 먼저 (엇갈림은 단마다 6칸/4칸 순서를 바꿔서)
                big = [q for q in o if q[0] != '1x1']
                if L % 2:
                    big.sort(key=lambda q: (q[0] not in ('1x4', '2x4'), rr.random()))
                else:
                    big.sort(key=lambda q: (q[0] not in ('1x6', '2x6'), rr.random()))
                o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells and (cc[0], cc[1], L) not in s.g.occ for cc in b.cells()) \
                        and s.supported(t, x, y, L, rot):
                    s.put(t, x, y, L, rot, c, tag); break


# ---------------------------------------------------------------- 맞배지붕 건물 (벽 한 겹)
def gable_house(s, box, wall_c, frame_c, roof_c, name, doors, wins, posts_every=6, bands=(), base_c=STONE_C):
    """box = (x0, y0, w, d, 벽 단수). 용마루 x 방향 (경사면이 앞(-y)·뒤(+y)), 처마 1칸 돌출.
    doors = [(면, 위치, 폭, 높이)], wins = [(면, 위치, 시작 단)] 창 2칸 폭 3단. 면 f/b/l/r.
    목골조: 모서리·posts_every 칸마다 기둥, bands 단에 가로 띠 (frame_c)."""
    x0, y0, w, d, H = box
    x1, y1 = x0 + w - 1, y0 + d - 1

    def face(x, y):
        if y == y0: return 'f'
        if y == y1: return 'b'
        if x == x0: return 'l'
        return 'r'
    ring = {(x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) if x in (x0, x1) or y in (y0, y1)}
    pos_of = lambda f, x, y: x - x0 if f in 'fb' else y - y0
    posts = {(x, y) for (x, y) in ring if pos_of(face(x, y), x, y) % posts_every == 0 or (x in (x0, x1) and y in (y0, y1))}
    s.fill(ring, 0, base_c, WALL1, f'{name}_base')
    for L in range(1, H + 1):
        cells = set(ring)
        hole = set()
        for f, p, dw, dh in doors:
            if L <= dh:
                hole |= {c for c in ring if face(*c) == f and p <= pos_of(f, *c) < p + dw}
        for f, p, wl in wins:
            if wl <= L < wl + 3:
                hole |= {c for c in ring if face(*c) == f and p <= pos_of(f, *c) < p + 2}
        cells -= hole
        for f, p, dw, dh in doors:
            if L == dh + 1:
                _lintel(s, box, f, p - 1, dw + 2, L, frame_c, f'{name}_{f}', arch=(dw == 4))
        for f, p, wl in wins:
            if L == wl + 3:
                _lintel(s, box, f, p - 1, 4, L, frame_c, f'{name}_{f}')
            if L == wl - 1:
                for c in sorted(ring):
                    if face(*c) == f and p <= pos_of(f, *c) < p + 2 and (c[0], c[1], L) not in s.g.occ:
                        s.put('1x1', c[0], c[1], L, 0, frame_c, f'{name}_{f}')
        col = frame_c if L in bands else wall_c
        if col == wall_c:
            s.fill(posts & cells, L, frame_c, [('1x1', 0)], f'{name}_post', mix=False)
        for f in 'fblr':
            s.fill({c for c in cells if face(*c) == f}, L, col, WALL1, f'{name}_{f}', seed=ord(f))
    # 지붕: 경사 2x2, 한 단마다 한 칸씩 안으로 (약 50도), 처마 1칸 + 박공 끝 1칸 돌출
    L = H + 1; k = 0
    while True:
        yf = y0 - 1 + k; yb = y1 - k
        if yb - yf < 3:
            break
        for x in range(x0 - 1, x1 + 2, 2):
            for yy, rt, tg in ((yf, 0, f'{name}_roof_f'), (yb - 1, 180, f'{name}_roof_b')):
                if s.ok('slope', x, yy, L, rt):
                    s.put('slope', x, yy, L, rt, roof_c, tg)
                elif s.ok('slope12', x, yy, L, rt):
                    s.put('slope12', x, yy, L, rt, roof_c, tg)
        gab = {(x, y) for x in (x0, x1) for y in range(yf + 2, yb - 1)}
        s.fill(gab, L, wall_c, WALL1, f'{name}_gable')
        L += 1; k += 1
    s.fill({(x, y) for x in range(x0 - 1, x1 + 2) for y in range(yf, yb + 1)}, L, roof_c,
           [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 0), ('1x2', 90), ('1x1', 0)], f'{name}_roof_f')
    return L  # 용마루 단


def _lintel(s, box, f, p, n, L, c, tag, arch=False):
    x0, y0, w, d, H = box
    x1, y1 = x0 + w - 1, y0 + d - 1
    while n > 0:
        opts = [('arch6', 6)] if (arch and n == 6) else [('1x6', 6), ('1x4', 4), ('1x3', 3), ('1x2', 2), ('1x1', 1)]
        t, ln = next(q for q in opts if q[1] <= n)
        if f in 'fb':
            x, y, rot = x0 + p, (y0 if f == 'f' else y1), 90
        else:
            x, y, rot = (x0 if f == 'l' else x1), y0 + p, 0
        if ln == 1:
            rot = 0
        if s.ok(t, x, y, L, rot):
            s.put(t, x, y, L, rot, c, tag)
        p += ln; n -= ln


def chimney(s, x, y, top, tag):
    """붉은 벽돌 굴뚝 2x2, 바닥부터 top 단까지 + 돌 갓."""
    for L in range(0, top + 1):
        if s.ok('2x2', x, y, L, 0):
            s.put('2x2', x, y, L, 0, BRICK, tag)
    s.put('2x2', x, y, top + 1, 0, STONE_C, tag)
    s.put('1x2', x, y, top + 2, 0, BRICK, tag)


# ---------------------------------------------------------------- 풍차
WINDOWS = [('f', 14), ('f', 23), ('l', 6), ('r', 6), ('r', 16), ('l', 17), ('b', 10), ('r', 25)]


def win_cells(face, r):
    t = r - R_IN
    if face == 'f': return {(x, y) for x in (CX - 1, CX) for y in range(CY - r, CY - r + t)}
    if face == 'b': return {(x, y) for x in (CX - 1, CX) for y in range(CY + r - t, CY + r)}
    if face == 'l': return {(x, y) for y in (CY - 1, CY) for x in range(CX - r, CX - r + t)}
    return {(x, y) for y in (CY - 1, CY) for x in range(CX + r - t, CX + r)}


def lintel_t(s, face, L, r, c, tag):
    t = r - R_IN
    for k in range(t):
        if face in ('f', 'b'):
            y = (CY - r if face == 'f' else CY + r - t) + k
            s.put('1x4', CX - 2, y, L, 90, c, tag)
        else:
            x = (CX - r if face == 'l' else CX + r - t) + k
            s.put('1x4', x, CY - 2, L, 0, c, tag)


def tower(s):
    s.fill(disk_cells(11) - disk_cells(R_IN), 0, STONE_C, STONE, 'tower_lo')
    door_x = range(CX - 2, CX + 2)
    fr = CY - 11
    for L in range(1, TOP + 1):
        r = tower_r(L)
        cells = ring_cells(r, r - R_IN)
        hole = set()
        if L <= 8:
            hole |= {(x, y) for x in door_x for y in range(fr, fr + 4)}
        for f, wl in WINDOWS:
            if wl <= L < wl + 3:
                hole |= win_cells(f, r)
        cells -= hole
        part = 'tower_hi' if L > 15 else 'tower_lo'
        if L <= 8:
            for x in (CX - 3, CX + 2):
                for y in range(fr, fr + 4):
                    if (x, y) in cells and (x, y, L) not in s.g.occ:
                        s.put('1x1', x, y, L, 0, TIMBER, part)
        if L == 9:
            s.put('arch6', CX - 3, fr, L, 90, TIMBER, part)
            for k in range(1, tower_r(L) - R_IN):
                s.put('1x6', CX - 3, fr + k, L, 90, TIMBER, part)
        for f, wl in WINDOWS:
            if L == wl - 1:
                for (x, y) in sorted(win_cells(f, r)):
                    if (x, y) in cells and (x, y, L) not in s.g.occ:
                        s.put('1x1', x, y, L, 0, TIMBER, part)
            if L == wl + 3:
                lintel_t(s, f, L, r, TIMBER, part)
        color = STONE_C if L <= 2 else PLASTER
        s.fill(cells, L, color, STONE, part)


def cap(s):
    """검은 나무 원뿔 갓: 팔각 고리가 한 단마다 한 칸씩 좁아진다. 평평한 4면은 경사 블록."""
    L0 = TOP + 1
    s.fill(ring_cells(10, 3), L0, TIMBER, STONE, 'cap')
    top_l = L0
    for j in range(1, 10):
        L = L0 + j
        r = 10 - j
        if r <= 2:
            s.fill(disk_cells(max(r, 1) + 1), L, TIMBER, FLAT, 'cap')
            top_l = L
            break
        k = round(r * 0.42)
        flat = r - k
        for x in range(CX - flat, CX + flat - 1, 2):
            for y, rot in ((CY - r, 0), (CY + r - 2, 180)):
                if s.ok('slope', x, y, L, rot):
                    s.put('slope', x, y, L, rot, TIMBER, 'cap')
        for y in range(CY - flat, CY + flat - 1, 2):
            for x, rot in ((CX - r, 270), (CX + r - 2, 90)):
                if s.ok('slope', x, y, L, rot):
                    s.put('slope', x, y, L, rot, TIMBER, 'cap')
        s.fill(ring_cells(r, 2), L, TIMBER, FLAT, 'cap')
        top_l = L
    s.put('column', CX - 1, CY - 1, top_l + 1, 0, PLASTER, 'cap')


def sails(s):
    """X자 날개 4장 (길 쪽 면). 위 팔은 축에서 위로, 아래 팔은 땅의 돌 받침에서 축까지 계단처럼 서로 얹힌다.
    흰 천 + 4단마다 검은 살, 천 뒤에 검은 날개대(1x2)가 축까지 이어진다."""
    s.put('2x4', CX - 1, YS + 2, HUB, 0, TIMBER, 'sails')      # 축: y 3..6, 갓 처마(y=6) 위
    plan = {}
    for v in (-1, 1):
        for sg in (-1, 1):
            for i in range(0, ARM + 1):
                L = HUB + v * i
                c = CX + sg * round(SLOPE * i) - (1 if sg < 0 else 0)
                for x in range(c - RUN // 2, c + RUN // 2):
                    plan.setdefault(L, set()).add(x)
                if i >= 1 and s.free('1x2', c - 1, YS + 1, L, 90):
                    s.put('1x2', c - 1, YS + 1, L, 90, TIMBER, 'sails')
    for x in (CX - 3, CX + 1):
        if s.free('1x2', x, YS + 1, HUB, 90):
            s.put('1x2', x, YS + 1, HUB, 90, TIMBER, 'sails')
    lo = HUB - ARM
    for sg in (-1, 1):
        c = CX + sg * round(SLOPE * ARM) - (1 if sg < 0 else 0)
        for L in range(0, lo):
            s.put('2x2', c - 1, YS, L, 0, STONE_C, 'sails')
    for L in sorted(plan):
        i = abs(L - HUB)
        col = TIMBER if (i % 3 == 0 or i <= 2) else 'cream'   # 천은 크림 (흰 탑과 구분)
        xs = sorted(plan[L])
        segs = []
        for x in xs:
            if segs and segs[-1][1] == x - 1:
                segs[-1][1] = x
            else:
                segs.append([x, x])
        for x0, x1 in segs:
            n = x1 - x0 + 1
            x = x0
            while n > 0:
                w = 6 if (n >= 6 and n != 7) else (4 if n == 7 else n)
                if w == 5:
                    s.put('1x3', x, YS, L, 90, col, 'sails'); s.put('1x2', x + 3, YS, L, 90, col, 'sails')
                else:
                    t = {6: '1x6', 4: '1x4', 3: '1x3', 2: '1x2', 1: '1x1'}[w]
                    s.put(t, x, YS, L, 90 if w > 1 else 0, col, 'sails')
                x += w; n -= w


# ---------------------------------------------------------------- 마당
def yard(s):
    s.fill({(x, y) for x in range(9, 13) for y in (0, 1, 2)}, 0, STONE_C, [('2x3', 0), ('2x2', 0), ('1x3', 90), ('1x2', 0), ('1x1', 0)], 'yard')
    s.fill({(x, y) for x in range(CX - 3, CX + 3) for y in (3, 4)}, 0, STONE_C, [('1x3', 90), ('1x2', 90), ('1x1', 0)], 'yard')
    # 집 앞 창 아래 꽃 화분 (나무 상자 + 기와색·노랑 꽃)
    for x0 in (3, 15, 21):
        s.fill({(x, 2) for x in range(x0, x0 + 4)}, 0, TIMBER, [('1x4', 90), ('1x2', 90), ('1x1', 0)], 'yard', mix=False)
        for x in range(x0, x0 + 4):
            if s.ok('1x1', x, 2, 1, 0):
                s.put('1x1', x, 2, 1, 0, TILE if x % 2 else SACK, 'yard')
    # 오른쪽 마당 (x 53..58, y 4..27): 자루, 꽃밭
    for (x, y, L, c) in [(53, 6, 0, PLASTER), (55, 6, 0, SACK), (54, 7, 1, PLASTER)]:
        if s.ok('2x3', x, y, L, 0):
            s.put('2x3', x, y, L, 0, c, 'yard')
    for y in range(18, 27, 3):
        s.fill({(x, y) for x in range(53, 59)}, 0, TIMBER, [('1x6', 90)], 'yard', mix=False)
        for x in range(53, 59):
            if s.ok('1x1', x, y, 1, 0):
                s.put('1x1', x, y, 1, 0, GREEN if (x + y) % 3 else TILE, 'yard')


HOUSE_WINS = [('f', 3, 3), ('f', 15, 3), ('f', 21, 3), ('f', 3, 11), ('f', 9, 11), ('f', 15, 11), ('f', 21, 11),
              ('f', 3, 16), ('f', 9, 16), ('f', 15, 16), ('f', 21, 16),
              ('l', 4, 4), ('l', 12, 4), ('l', 4, 12), ('l', 12, 12), ('l', 18, 12), ('l', 9, 18),
              ('b', 5, 6), ('b', 17, 6), ('b', 11, 14)]
GRANARY_WINS = [('f', 50, 4), ('b', 5, 4), ('b', 15, 4), ('b', 25, 4), ('b', 35, 4), ('b', 45, 4),
                ('b', 10, 6), ('b', 20, 6), ('b', 30, 6), ('b', 40, 6), ('f', 6, 4), ('f', 12, 4), ('f', 24, 4),
                ('l', 6, 4), ('l', 14, 4)]


def build_a(fill_to_target=True):
    s = B()
    tower(s)
    cap(s)
    sails(s)
    hx0, hy0, hw, hd, hh = H0
    gx0, gy0, gw, gd, gh = G0
    # 굴뚝을 지붕보다 먼저 세운다 (지붕 경사 블록이 굴뚝 자리를 비켜 간다). 용마루 = 벽 + 깊이/2 단
    chimney(s, hx0 + 4, hy0 + hd // 2 - 1, hh + hd // 2 + 3, 'chimney')
    chimney(s, hx0 + hw - 6, hy0 + hd // 2 - 1, hh + hd // 2 + 3, 'chimney')
    chimney(s, gx0 + gw - 10, gy0 + gd // 2 - 1, gh + gd // 2 + 2, 'chimney')
    ridge_h = gable_house(s, H0, PLASTER, TIMBER, TILE, 'house',
                          doors=[('f', 9, 4, 8), ('r', 15, 4, 8)], wins=HOUSE_WINS,
                          posts_every=13, bands=(9, 15, hh))
    gr = gable_house(s, G0, BRICK, TIMBER, TILE_D, 'granary',
                     doors=[('f', 32, 6, 9), ('r', 12, 6, 9)], wins=GRANARY_WINS,
                     posts_every=999, bands=(8, gh), base_c=STONE_C)
    yard(s)
    if fill_to_target:
        r = random.Random(3)
        grass = [(x, y) for x in range(FW) for y in range(FD) if (x, y, 0) not in s.g.occ and
                 ((x >= 51 and y <= 27) or y == 0) and not octa(x, y, 12) and y != YS]
        grass.sort(); r.shuffle(grass)
        while len(s.steps) < TARGET and grass:
            x, y = grass.pop(); s.put('1x1', x, y, 0, 0, GREEN, 'yard')
        if len(s.steps) != TARGET:
            raise SystemExit(f"블록 수 {len(s.steps)} != 목표 {TARGET}")
    return s


def steps_order(s):
    """쌓는 순서: 아래층부터, 같은 층은 바깥에서 안쪽으로 (부지 중심에서 먼 것부터)."""
    def key(b):
        cs = b.cells()
        cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
        return (b.layer, -round(math.hypot(cx - FW / 2, cy - FD / 2), 1), b.pos[0], b.pos[1])
    order = sorted(s.steps, key=key)
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], [s.tag[b.id] for b in order]


# ---------------------------------------------------------------- 폐허
def _rests(g, blk):
    if blk.layer == 0:
        return True
    for x, y in blk.bottom_contact():
        o = g.occ.get((x, y, blk.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_hanging(g):
    out = []
    while True:
        bad = [i for i, b in g.blocks.items() if not _rests(g, b)]
        bad += [i for i in st.unstable_blocks(g) if i not in bad]
        if not bad:
            return out
        for i in bad:
            if i in g.blocks:
                out.append(g.remove(i))


# 떨어진 블록 둔덕: (x, y, 퍼짐, 비율). 지붕이 내려앉은 집 안·창고 안, 탑 앞, 오른쪽 마당
PILES = [(16, 14, 5.0, 0.3), (18, 44, 7.0, 0.35), (55, 14, 3.0, 0.1), (41, 14, 3.5, 0.25)]


def pile(g, blocks, rnd):
    failed = []
    for b in blocks:
        u = rnd.random(); acc = 0
        for px, py, sp, w in PILES:
            acc += w
            if u <= acc:
                break
        done = False
        for L in range(0, 10):
            r = sp * (1.0 - L / 11)
            for _ in range(60):
                x = int(round(px + rnd.gauss(0, r))); y = int(round(py + rnd.gauss(0, r)))
                nb = Block(b.id, b.type, b.color, (x, y, L), rnd.choice((0, 90, 180, 270)))
                if any(not (0 <= cx < FW and 0 <= cy < FD) or (cx, cy, L) in g.occ for cx, cy in nb.cells()):
                    continue
                if not _rests(g, nb):
                    continue
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def build_old(a):
    """폐허 = 재건 A 와 똑같은 블록 집합을 무너뜨린 것. 빠진 블록은 무너진 자리 아래에 쌓여 있다."""
    g = a.g.copy()
    tag = a.tag
    rnd = random.Random(AGING_SEED)
    removed = []

    def rm(i):
        if i in g.blocks:
            r = aging._try_remove(g, i)
            if r:
                removed.append(r)

    def cen(b):
        cs = b.cells(); return sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs)

    by_top = lambda: sorted(list(g.blocks.values()), key=lambda b: -b.layer)
    # 1) 날개: 왼쪽 아래 팔만 부러진 채 서 있다
    keep = {i for i, b in g.blocks.items() if tag[i] == 'sails' and cen(b)[0] < CX - 1 and b.layer <= HUB - 8}
    for b in by_top():
        if tag[b.id] == 'sails' and b.id not in keep and b.type != '2x2':
            rm(b.id)
    # 2) 갓: 통째로 떨어졌다
    for b in by_top():
        if tag[b.id] == 'cap':
            rm(b.id)
    # 3) 탑 꼭대기: 앞-왼쪽이 깊게 무너짐
    a0 = math.radians(-115)
    for b in by_top():
        if b.id not in g.blocks or not tag[b.id].startswith('tower') or b.layer == 0:
            continue
        x, y = cen(b)
        ang = math.atan2(y + 0.5 - CY, x + 0.5 - CX)
        depth = 2 + 14 * max(0.0, math.cos(ang - a0)) ** 1.5 + rnd.uniform(-1.2, 1.2)
        if b.layer > TOP + 1 - depth:
            rm(b.id)
    # 4) 집: 지붕 가운데가 내려앉고 3층 앞벽 오른쪽이 무너짐. 오른쪽 굴뚝 부러짐
    hx0, hy0, hw, hd, hh = H0
    for b in by_top():
        if b.id not in g.blocks:
            continue
        t = tag[b.id]; x, y = cen(b)
        if t.startswith('house_roof') and abs(x - (hx0 + hw * 0.55)) < 8 + rnd.uniform(-2, 2):
            rm(b.id)
        elif t.startswith('house') and y < hy0 + 2 and b.layer > hh - 9 + abs(x - (hx0 + hw - 3)) / 1.5 + rnd.uniform(-1, 1):
            rm(b.id)
        elif t == 'chimney' and hx0 + hw / 2 < x < hx0 + hw and b.layer > hh - 2:
            rm(b.id)
    # 5) 창고: 지붕 왼쪽 절반 무너짐, 왼쪽 벽 위쪽
    gx0, gy0, gw, gd, gh = G0
    for b in by_top():
        if b.id not in g.blocks:
            continue
        t = tag[b.id]; x, y = cen(b)
        if t.startswith('granary_roof') and (x < gx0 + gw * 0.55 + rnd.uniform(-3, 3) or rnd.random() < 0.12):
            rm(b.id)
        elif t.startswith('granary') and x < 30 and b.layer > gh - 6 + x / 8 + rnd.uniform(-1, 1):
            rm(b.id)
    # 6) 흩어진 빠진 자리, 화분 꽃
    for b in by_top():
        if b.id not in g.blocks:
            continue
        t = tag[b.id]
        p = 0.05 if t.split('_')[0] in ('tower', 'house', 'granary') and b.layer > 0 else 0
        if t == 'yard' and b.layer == 1:
            p = 0.8
        if rnd.random() < p:
            rm(b.id)
    removed += drop_hanging(g)
    gone = {b.id for b in removed}
    rest = [a.g.blocks[i] for i in sorted(gone)]
    failed = pile(g, rest, rnd)
    if failed:
        failed = aging.place_fallen(g, failed, (-1, -1, -2, -2), (FW, FD), rnd, max_layer=8)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, a.steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    p = aging.AgingParams(seed=AGING_SEED, dirty=0.45, cracked=0.16, broken=0.0)
    aging.assign_conditions(g, p)
    h = Grid(); otag = {}
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
        otag[n] = tag[blk.id] if blk.id not in gone else 'fallen'
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, otag, len(gone)


def write_preview(out_dir):
    a = build_a()
    steps, _ = steps_order(a)
    old, _, n_gone = build_old(a)
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    save_json(Path(out_dir) / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(Path(out_dir) / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    print(f"old {len(old.blocks)} (떨어진 블록 {n_gone})  new_A {len(steps)}  위험 {len(st.risky_blocks(old))}")


PART_NAMES = [
    ("sails", "날개"), ("cap", "풍차 갓"), ("tower_hi_f", "탑 위 앞"), ("tower_hi_b", "탑 위 뒤"),
    ("tower_lo_f", "탑 아래 앞"), ("tower_lo_b", "탑 아래 뒤"),
    ("house_roof_f", "집 지붕 앞"), ("house_roof_b", "집 지붕 뒤"), ("house_f", "집 앞벽"), ("house_b", "집 뒷벽"),
    ("house_l", "집 왼벽"), ("house_r", "집 오른벽"), ("house_base", "집 바닥 띠"),
    ("granary_roof_f", "창고 지붕 앞"), ("granary_roof_b", "창고 지붕 뒤"), ("granary_f", "창고 앞벽"),
    ("granary_b", "창고 뒷벽"), ("granary_l", "창고 왼벽"), ("granary_r", "창고 오른벽"), ("granary_base", "창고 바닥 띠"),
    ("chimney", "굴뚝"), ("yard", "마당"),
    ("fallen_house", "집 안 더미"), ("fallen_granary", "창고 안 더미"), ("fallen_tower", "탑 앞 더미"),
]


def part_of(tag, b):
    """생성 태그 + 위치 → 부위 id (CLAUDE.md 3장 철거 부위)."""
    cs = b.cells()
    x = sum(c[0] for c in cs) / len(cs); y = sum(c[1] for c in cs) / len(cs)
    head = tag.split('_')[0]
    if head == 'tower':
        return f"{'tower_hi' if b.layer > 15 else 'tower_lo'}_{'f' if y < CY else 'b'}"
    if head in ('house', 'granary'):
        if '_roof' in tag:
            return tag
        if tag.endswith('_base'):
            return f'{head}_base'
        x0, y0, w, d, _ = H0 if head == 'house' else G0
        x1, y1 = x0 + w - 1, y0 + d - 1
        if x <= x0 + 0.5: return f'{head}_l'
        if x >= x1 - 0.5: return f'{head}_r'
        return f'{head}_f' if y < (y0 + y1) / 2 else f'{head}_b'
    if tag == 'fallen':
        if y >= 33:
            return 'fallen_granary'
        return 'fallen_house' if x < 28 else 'fallen_tower'
    return tag if tag in ('sails', 'cap', 'chimney') else 'yard'


def cam_world():
    """전/후 카메라 (월드 미터): 남동쪽 길 모퉁이(hill_row × windmill 길)에서 부지를 본다.
    plot.json 기본값(교회 부지 안에 걸림)을 대신한다."""
    pos = (-19.0, 10.5, 1.302 + 8.0); tgt = (-34.4, 27.7, 1.302 + 6.0)
    dx, dy, dz = (tgt[i] - pos[i] for i in range(3))
    rot = (round(math.degrees(math.atan2(math.hypot(dx, dy), -dz)), 2), 0.0,
           round(math.degrees(math.atan2(dy, dx)) - 90, 2))
    return {"pos": [round(v, 2) for v in pos], "rot": list(rot), "target": [round(v, 2) for v in tgt], "fov": 50}


def export():
    import json
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    a = build_a()
    steps, _ = steps_order(a)
    old, otag, n_gone = build_old(a)
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    assert supply == demand, "자급 실패"
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    pj = out / "plot.json"
    plot = json.loads(pj.read_text(encoding="utf-8"))
    plot.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True,
                 "cam_before_after": cam_world()})
    pj.write_text(json.dumps(plot, ensure_ascii=False, indent=1), encoding="utf-8")
    groups = {k: [] for k, _ in PART_NAMES}
    for blk in old.blocks.values():
        groups[part_of(otag[blk.id], blk)].append(blk.id)
    plist = [{"id": k, "name": n, "sp": 1, "blocks": sorted(groups[k])} for k, n in PART_NAMES if groups[k]]
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{q['name']} {len(q['blocks'])}" for q in plist))
    print(f"old {len(old.blocks)} (떨어진 블록 {n_gone})  new_A {len(steps)}  위험 {len(st.risky_blocks(old))}")


if __name__ == "__main__" and "--export" in sys.argv:
    export()

if __name__ == "__main__" and "--count" in sys.argv:
    s = build_a(fill_to_target="--raw" not in sys.argv)
    c = Counter(t.split('_')[0] for t in s.tag.values())
    print(len(s.steps), dict(sorted(c.items())))
    print(Counter(b.color for b in s.steps))
    u = st.unstable_blocks(s.g)
    print("unstable", len(u), Counter(s.tag[i] for i in u))
    for i in u[:12]:
        b = s.g.blocks[i]; print(" ", s.tag[i], b.type, b.pos, b.rot, b.color)

if __name__ == "__main__" and "--preview" in sys.argv:
    write_preview(sys.argv[sys.argv.index("--preview") + 1])
