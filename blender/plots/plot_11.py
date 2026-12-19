"""부지 11 "풍차" 생성기 (CLAUDE.md 5장 데이터 3종 + 부위).

  python -I blender/plots/plot_11.py      -> export/plots/plot_11/{old,new_A,parts}.json + plot.json 갱신

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
로컬 격자: 정면 = -y (y=0 쪽, 월드 동쪽을 본다, facing 90). 60x60칸 = 11.4 m.

재건 A: 팔각 돌 탑(벽 3겹, 10단마다 한 칸씩 좁아지고 흰 띠) + 빨강 원뿔 모자 + 갈색 살·흰 천 날개 X자
        + 왼쪽 뒤 방앗간 창고(흰 벽, 갈색 기둥·띠, 빨강 지붕) + 마당(돌길, 맷돌, 자루, 꽃밭, 텃밭, 장작, 울타리).
폐허: 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17 결정).
       모자 붕괴, 탑 꼭대기 한쪽이 깊게 무너짐, 날개 1장만 기대 서 있고 1장은 마당에 누움, 창고 지붕 구멍·모서리 붕괴.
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

PLOT = 11
TARGET = 3892
FW, FD = 60, 60

# 탑
CX, CY = 31, 36            # 팔각 중심 (칸 경계). 셀 x 는 CX-r .. CX+r-1
TOP = 28                   # 탑 벽 마지막 단 (0..TOP = 29단, 6.6 m)
R_IN = 8                   # 탑 안쪽 반폭 (고정). 벽 두께 = r - R_IN: 4 → 3 → 2


def tower_r(L):             # 10단마다 한 칸씩 좁아진다: 12 → 11 → 10
    return 12 - min(L, TOP) // 10


def octa(x, y, r):
    """팔각형 안에 있나. r = 반폭(칸), 모서리 깎기 k."""
    dx = abs(x + 0.5 - CX); dy = abs(y + 0.5 - CY)
    k = round(r * 0.42)
    return dx <= r and dy <= r and dx + dy <= r + k


def ring_cells(r, t):
    return {(x, y) for x in range(CX - r, CX + r) for y in range(CY - r, CY + r)
            if octa(x, y, r) and not octa(x, y, r - t)}


def disk_cells(r):
    return {(x, y) for x in range(CX - r, CX + r) for y in range(CY - r, CY + r) if octa(x, y, r)}


# 날개
HUB = TOP + 2              # 축 높이 (30단 = 6.8 m)
YS = CY - 14               # 날개 면 y (탑 맨 앞 y=24 보다 앞)
ARM = 27                   # 팔 길이 (단)
RUN = 6                    # 한 단의 가로 칸 수 (1x6 한 개)
SLOPE = 0.8                # 단마다 바깥으로 0.8칸 (약 56도)

# 창고 (방앗간 창고)
AX0, AY0, AW, AD = 1, 30, 16, 24
AX1, AY1 = AX0 + AW - 1, AY0 + AD - 1
AWALL = 9

STONE = [('2x3', 0), ('2x3', 90), ('2x4', 0), ('2x4', 90), ('2x2', 0), ('1x4', 0), ('1x4', 90),
         ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
WOPT = [('2x6', 0), ('2x6', 90), ('2x4', 0), ('2x4', 90), ('2x3', 0), ('2x3', 90), ('1x6', 0), ('1x6', 90),
        ('1x4', 0), ('1x4', 90), ('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)]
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

    def fill(s, cells, L, c, opts, tag, mix=True, seed=0):
        """cells 를 블록으로 채운다. 받침이 없는 자리는 건너뛴다 (떠 있는 블록 금지)."""
        rr = random.Random(L * 7919 + seed + len(s.steps))
        for (x, y) in sorted(cells):
            if (x, y, L) in s.g.occ:
                continue
            o = list(opts)
            if mix:
                big = [q for q in o if q[0] != '1x1']
                rr.shuffle(big); o = big + [q for q in o if q[0] == '1x1']
            for t, rot in o:
                b = Block(-1, t, c, (x, y, L), rot)
                if all(cc in cells and (cc[0], cc[1], L) not in s.g.occ for cc in b.cells()) \
                        and s.supported(t, x, y, L, rot):
                    s.put(t, x, y, L, rot, c, tag); break


def face_of(x, y):
    """탑 블록이 어느 면인가 (앞/뒤/왼/오른). 부위 나누기용."""
    a = math.degrees(math.atan2(y + 0.5 - CY, x + 0.5 - CX))
    if -135 <= a < -45:
        return 'f'
    if -45 <= a < 45:
        return 'r'
    if 45 <= a < 135:
        return 'b'
    return 'l'


def windows():
    """(면, 시작 단) 목록. 창은 2칸 폭 3단 높이, 4면에만."""
    return [('f', 13), ('f', 22), ('l', 5), ('l', 15), ('r', 5), ('r', 15), ('b', 9), ('b', 21), ('l', 23), ('r', 23)]


def win_cells(face, L, r):
    """면 face 의 벽 전체 두께의 창 구멍 칸 (2칸 폭)."""
    THICK = r - R_IN
    if face == 'f':
        return {(x, y) for x in (CX - 1, CX) for y in range(CY - r, CY - r + THICK)}
    if face == 'b':
        return {(x, y) for x in (CX - 1, CX) for y in range(CY + r - THICK, CY + r)}
    if face == 'l':
        return {(x, y) for y in (CY - 1, CY) for x in range(CX - r, CX - r + THICK)}
    return {(x, y) for y in (CY - 1, CY) for x in range(CX + r - THICK, CX + r)}


def lintel(s, face, L, r, c, tag):
    """창 위 인방: 4칸 길이 (구멍 2칸 + 양쪽 1칸) x 벽 두께."""
    t = r - R_IN
    for k in range(t):
        if face in ('f', 'b'):
            y = (CY - r if face == 'f' else CY + r - t) + k
            s.put('1x4', CX - 2, y, L, 90, c, tag)
        else:
            x = (CX - r if face == 'l' else CX + r - t) + k
            s.put('1x4', x, CY - 2, L, 0, c, tag)


def tower(s):
    trim, stone = 'white', 'gray'
    # 바닥: 테두리 돌 + 안쪽 갈색 마루
    s.fill(disk_cells(12) - disk_cells(R_IN), 0, stone, STONE, 'tower_lo_f')
    s.fill(disk_cells(R_IN), 0, 'brown', FLAT, 'tower_floor')
    door_x = range(CX - 2, CX + 2)           # 문 구멍 4칸
    wins = windows()
    for L in range(1, TOP + 1):
        r = tower_r(L)
        cells = ring_cells(r, r - R_IN)
        hole = set()
        if L <= 7:
            hole |= {(x, y) for x in door_x for y in range(CY - 12, CY - 8)}
        for face, wl in wins:
            if wl <= L < wl + 3:
                hole |= win_cells(face, L, r)
        cells -= hole
        tag = lambda x, y: f"tower_{'hi' if L >= 15 else 'lo'}_{face_of(x, y)}"
        # 문틀·인방 (흰)
        if L <= 7:
            for x in (CX - 3, CX + 2):
                for y in range(CY - 12, CY - 8):
                    if (x, y) in cells and (x, y, L) not in s.g.occ:
                        s.put('1x1', x, y, L, 0, trim, 'tower_lo_f')
        if L == 8:
            s.put('arch6', CX - 3, CY - 12, L, 90, trim, 'tower_lo_f')
            s.put('2x6', CX - 3, CY - 11, L, 90, trim, 'tower_lo_f')
            s.put('1x6', CX - 3, CY - 9, L, 90, trim, 'tower_lo_f')
        for face, wl in wins:
            if L == wl - 1:   # 창턱
                for (x, y) in sorted(win_cells(face, L, r)):
                    if (x, y) in cells and (x, y, L) not in s.g.occ:
                        s.put('1x1', x, y, L, 0, trim, tag(x, y))
            if L == wl + 3:
                lintel(s, face, L, r, trim, tag(x=CX, y=CY) if False else f"tower_{'hi' if L >= 15 else 'lo'}_{face}")
        # 10단마다 좁아지는 자리에 흰 띠
        color = trim if L in (10, 20, TOP) else stone
        by_tag = {}
        for (x, y) in cells:
            by_tag.setdefault(tag(x, y), set()).add((x, y))
        for tg, cs in sorted(by_tag.items()):
            s.fill(cs, L, color, STONE, tg, seed=hash(tg) % 97)
        # 남은 칸 (면 경계에 걸친 블록 때문에 남은 자리)
        s.fill(cells, L, color, STONE, tag(CX, CY - 12))


def cap(s):
    """원뿔 모자: 팔각 고리가 한 단마다 한 칸씩 좁아진다. 평평한 4면은 경사 블록."""
    L0 = TOP + 1
    # 처마: r=11 (탑 위 r=10 에서 한 칸 내민다), 흰
    s.fill(ring_cells(11, 3), L0, 'white', STONE, 'cap')
    for j in range(1, 10):
        L = L0 + j
        r = 11 - j
        if r <= 2:
            s.fill(disk_cells(max(r, 1) + 1), L, 'red', FLAT, 'cap')
            top_l = L
            break
        ring = ring_cells(r, 2)
        # 평평한 면 경사: 앞(rot 0), 뒤(180), 왼(270), 오른(90)
        k = round(r * 0.42)
        flat = r - k
        for x in range(CX - flat, CX + flat - 1, 2):
            for y, rot in ((CY - r, 0), (CY + r - 2, 180)):
                if s.free('slope', x, y, L, rot) and s.supported('slope', x, y, L, rot):
                    s.put('slope', x, y, L, rot, 'red', 'cap')
        for y in range(CY - flat, CY + flat - 1, 2):
            for x, rot in ((CX - r, 270), (CX + r - 2, 90)):
                if s.free('slope', x, y, L, rot) and s.supported('slope', x, y, L, rot):
                    s.put('slope', x, y, L, rot, 'red', 'cap')
        s.fill(ring, L, 'red', FLAT, 'cap')
        top_l = L
    # 꼭대기 흰 장식
    s.put('column', CX - 1, CY - 1, top_l + 1, 0, 'white', 'cap')
    s.put('column', CX - 1, CY - 1, top_l + 2, 0, 'white', 'cap')


def sails(s):
    """X자 날개 4장. 위 팔은 축에서 위로, 아래 팔은 땅의 돌 받침에서 축까지 계단처럼 서로 얹힌다."""
    # 축 (모자 앞 처마 위에 얹힌다)
    for y in range(YS, CY - 9):
        pass
    s.put('2x3', CX - 1, YS + 1, HUB, 0, 'brown', 'sails')     # y YS+1..YS+3, 처마(y=25) 위에 얹힌다
    # 날개 칸 계획: 단마다 팔 4장의 칸 합집합. 천 단은 흰, 4단마다 살(갈색), 축 근처는 갈색
    plan = {}
    for v in (-1, 1):
        for sg in (-1, 1):
            for i in range(0, ARM + 1):
                L = HUB + v * i
                c = CX + sg * round(SLOPE * i) - (1 if sg < 0 else 0)
                for x in range(c - RUN // 2, c + RUN // 2):
                    plan.setdefault(L, set()).add(x)
                # 날개 살(축에서 끝까지 이어진 갈색 줄): 천 뒤 y=YS+1
                if i >= 1:
                    s.put('1x2', c - 1 + (0 if sg > 0 else 0), YS + 1, L, 90, 'brown', 'sails') \
                        if s.free('1x2', c - 1, YS + 1, L, 90) else None
    for x in (CX - 3, CX + 1):   # 축 양옆 살 (위 팔 살이 얹힌다)
        s.put('1x2', x, YS + 1, HUB, 90, 'brown', 'sails')
    lo = HUB - ARM
    # 아래 팔 끝 받침 돌 (0 .. lo-1 단)
    for sg in (-1, 1):
        c = CX + sg * round(SLOPE * ARM) - (1 if sg < 0 else 0)
        for L in range(0, lo):
            s.put('2x2', c - 1, YS, L, 0, 'gray', 'sails')
    # 단별 연속 구간을 1x6 위주로
    for L in sorted(plan):
        i = abs(L - HUB)
        col = 'brown' if (i % 4 == 0 or i <= 2) else 'white'
        xs = sorted(plan[L])
        segs = []
        for x in xs:
            if segs and segs[-1][1] == x - 1:
                segs[-1][1] = x
            else:
                segs.append([x, x])
        for x0, x1 in segs:
            n = x1 - x0 + 1
            parts = []
            while n > 0:
                w = 6 if n >= 6 or n in (6,) else n
                if n in (7,):
                    w = 4
                parts.append(w); n -= w
            x = x0
            for w in parts:
                t = {6: '1x6', 5: '1x3', 4: '1x4', 3: '1x3', 2: '1x2', 1: '1x1'}[w]
                if w == 5:
                    s.put('1x3', x, YS, L, 90, col, 'sails'); s.put('1x2', x + 3, YS, L, 90, col, 'sails')
                else:
                    s.put(t, x, YS, L, 90 if w > 1 else 0, col, 'sails')
                x += w


def annex(s):
    """방앗간 창고: 흰 회벽 + 갈색 모서리 기둥·띠, 빨강 박공지붕(용마루 y 방향)."""
    X0, Y0, X1, Y1 = AX0, AY0, AX1, AY1
    ring = {(x, y) for x in range(X0, X1 + 1) for y in range(Y0, Y1 + 1)
            if x < X0 + 2 or x > X1 - 2 or y < Y0 + 2 or y > Y1 - 2}
    corners = {(x, y) for (x, y) in ring if (x < X0 + 2 or x > X1 - 2) and (y < Y0 + 2 or y > Y1 - 2)}
    dx = X0 + AW // 2 - 3
    s.fill(ring, 0, 'gray', STONE, 'annex_base')
    s.fill({(x, y) for x in range(X0 + 2, X1 - 1) for y in range(Y0 + 2, Y1 - 1)}, 0, 'brown', FLAT, 'annex_in')
    posts = {(x, y) for (x, y) in ring if (y < Y0 + 2 or y > Y1 - 2) and (x - X0) % 7 == 0} | \
            {(x, y) for (x, y) in ring if (x < X0 + 2 or x > X1 - 2) and (y - Y0) % 8 == 0}
    for L in range(1, AWALL + 1):
        cells = set(ring)
        if L <= 6:
            cells -= {(x, y) for x in range(dx + 1, dx + 5) for y in (Y0, Y0 + 1)}
        if 3 <= L <= 5:   # 옆 창
            for wy in (Y0 + 5, Y0 + 14):
                cells -= {(x, y) for x in (X0, X0 + 1, X1 - 1, X1) for y in range(wy, wy + 3)}
        if L == 7:
            s.put('2x6', dx, Y0, L, 90, 'brown', 'annex_f')   # 문 인방 (구멍 6칸 위, 양쪽 받침 필요 → 아래에서 확인)
        if L == 6:
            for wy in (Y0 + 5, Y0 + 14):
                for x in (X0, X1 - 1):
                    s.put('2x4', x, wy - 1 if False else wy - 1 + 0, L, 0, 'brown', 'annex_l' if x == X0 else 'annex_r') \
                        if s.free('2x4', x, wy - 1, L, 0) and s.supported('2x4', x, wy - 1, L, 0) else None
        tg = lambda x, y: 'annex_f' if y < Y0 + 2 else 'annex_b' if y > Y1 - 2 else 'annex_l' if x < X0 + 2 else 'annex_r'
        s.fill(corners & cells, L, 'brown', [('2x2', 0)], 'annex_f', mix=False)
        s.fill(posts & cells, L, 'brown', [('1x2', 0), ('1x2', 90), ('1x1', 0)], 'annex_f', mix=False)
        band = L in (1, AWALL)
        col = 'brown' if band else 'white'
        for t in ('annex_f', 'annex_b', 'annex_l', 'annex_r'):
            s.fill({c for c in cells if tg(*c) == t}, L, col, WOPT, t)
        s.fill(cells, L, col, WOPT, 'annex_f')
    # 지붕
    L = AWALL + 1; k = 0
    while True:
        xl = X0 - 1 + k; xr = X1 - k
        if xr - xl < 2:
            break
        for y in range(Y0 - 1, Y1 + 1, 2):
            for xx, rt, tg in ((xl, 270, 'annex_roof_l'), (xr, 90, 'annex_roof_r')):
                if s.free('slope', xx, y, L, rt) and s.supported('slope', xx, y, L, rt):
                    s.put('slope', xx, y, L, rt, 'red', tg)
        gab = {(x, y) for x in range(xl + 2, xr) for y in (Y0, Y0 + 1, Y1 - 1, Y1)}
        s.fill(gab, L, 'white', WOPT, 'annex_f')
        L += 1; k += 1
    s.fill({(x, y) for x in range(xl, xr + 2) for y in range(Y0 - 1, Y1 + 1)}, L, 'red', [('2x6', 0), ('2x4', 0), ('2x2', 0), ('1x2', 0), ('1x1', 0)], 'annex_roof_l')


def yard(s):
    g = 'gray'
    # 돌길: 정면 가장자리 → 탑 문, 갈래 → 창고 문
    path = {(x, y) for x in range(CX - 3, CX + 3) for y in range(0, CY - 12)}
    path |= {(x, y) for x in range(AX0 + AW // 2 - 3, CX - 3) for y in range(AY0 - 6, AY0 - 2)}
    path |= {(x, y) for x in range(AX0 + AW // 2 - 3, AX0 + AW // 2 + 3) for y in range(AY0 - 2, AY0)}
    path -= {(x, YS) for x in range(FW)}  # 날개 면 자리는 비운다 (아래 팔 받침과 겹침 방지)
    s.fill(path, 0, g, [('2x3', 0), ('2x2', 0), ('1x3', 90), ('1x2', 0), ('1x1', 0)], 'yard')
    s.fill({(x, YS) for x in range(CX - 3, CX + 3)}, 0, g, [('1x3', 90), ('1x2', 90), ('1x1', 0)], 'yard')
    # 맷돌 (누운 돌 원판 2단 + 가운데 갈색 축)
    mx, my = 14, 12
    disc = {(x, y) for x in range(mx - 3, mx + 3) for y in range(my - 3, my + 3)
            if (x + 0.5 - mx) ** 2 + (y + 0.5 - my) ** 2 <= 9.5}
    s.put('column', mx - 1, my - 1, 0, 0, 'brown', 'yard')
    s.fill(disc, 0, g, [('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], 'yard', mix=False)
    s.fill(disc, 1, g, [('1x3', 0), ('1x3', 90), ('1x2', 0), ('1x2', 90), ('1x1', 0)], 'yard', mix=False)
    s.put('column', mx - 1, my - 1, 2, 0, 'brown', 'yard')
    # 밀가루 자루 (흰) + 곡식 자루 (노랑): 창고 문 옆
    for (x, y, L, c) in [(AX0 + 1, AY0 - 5, 0, 'white'), (AX0 + 3, AY0 - 5, 0, 'yellow'), (AX0 + 1, AY0 - 8, 0, 'yellow'),
                         (AX0 + 2, AY0 - 5, 1, 'white'), (AX0 + AW - 3, AY0 - 4, 0, 'white'), (AX0 + AW - 3, AY0 - 7, 0, 'yellow')]:
        if s.free('2x3', x, y, L, 0) and s.supported('2x3', x, y, L, 0):
            s.put('2x3', x, y, L, 0, c, 'yard')
    # 꽃밭: 탑 앞 양옆 (초록 받침 + 빨강·노랑 꽃)
    beds = [(CX - 10, CY - 16, 6, 3), (CX + 4, CY - 16, 6, 3)]
    for bx, by, bw, bd in beds:
        cells = {(x, y) for x in range(bx, bx + bw) for y in range(by, by + bd)} - {(x, YS) for x in range(FW)}
        s.fill(cells, 0, 'brown', [('1x6', 90), ('1x3', 90), ('1x2', 90), ('1x1', 0)], 'yard', mix=False)
        for (x, y) in sorted(cells):
            if (x + y) % 2 == 0:
                s.put('1x1', x, y, 1, 0, 'red' if (x // 2) % 2 else 'yellow', 'yard')
            elif (x, y, 1) not in s.g.occ:
                s.put('1x1', x, y, 1, 0, 'green', 'yard')
    # 텃밭: 오른쪽 (갈색 이랑 + 초록 잎 + 노랑 호박)
    for row in range(5):
        y = 28 + row * 5
        s.fill({(x, y) for x in range(47, 58)} | {(x, y + 1) for x in range(47, 58)}, 0, 'brown', [('2x6', 90), ('2x4', 90), ('2x2', 0), ('1x2', 90), ('1x1', 0)], 'garden', mix=False)
        for x in range(47, 58, 2):
            s.put('1x1', x, y + (x // 2) % 2, 1, 0, 'yellow' if (x + row) % 5 == 0 else 'green', 'garden')
    # 장작 더미: 탑 오른쪽 뒤
    for L in range(4):
        for i in range(3 - L // 2):
            x = 47 + i * 2 + (L % 2)
            if s.free('1x6', x, 54, L, 0) and s.supported('1x6', x, 54, L, 0):
                s.put('1x6', x, 53, L, 0, 'brown', 'yard') if False else s.put('1x6', x, 53, L, 0, 'brown', 'yard')
    # 울타리: 정면 가장자리(길 자리 비움) + 오른쪽 가장자리, 흰 기둥 2단 + 갈색 가로대
    def post(x, y):
        for L in (0, 1):
            s.put('column', x, y, L, 0, 'white', 'fence')
    for x in list(range(1, CX - 4, 6)) + list(range(CX + 4, FW - 6, 6)):
        if x + 6 > CX - 3 and x < CX + 3:
            continue
        post(x, 1); s.put('1x6', x, 1, 2, 90, 'brown', 'fence')
    for y in range(7, FD - 6, 6):
        post(FW - 1, y); s.put('1x6', FW - 1, y, 2, 0, 'brown', 'fence')


def build_a():
    s = B()
    tower(s)
    cap(s)
    sails(s)
    annex(s)
    yard(s)
    # 풀 (1x1 초록) 개수로 총 블록 수를 정확히 맞춘다
    r = random.Random(3)
    grass = [(x, y) for x in range(FW) for y in range(FD) if (x, y, 0) not in s.g.occ
             and not (AX0 - 1 <= x <= AX1 + 1 and AY0 - 1 <= y <= AY1 + 1) and not octa(x, y, 13) and y != YS]
    grass.sort()
    r.shuffle(grass)
    while len(s.steps) < TARGET and grass:
        x, y = grass.pop(); s.put('1x1', x, y, 0, 0, 'green', 'yard')
    if len(s.steps) > TARGET:
        raise SystemExit(f"블록이 목표보다 많다: {len(s.steps)} > {TARGET}")
    return s


def steps_order(s):
    """쌓는 순서: 아래층부터, 같은 층은 바깥에서 안쪽으로 (부지 중심에서 먼 것부터)."""
    def key(b):
        cs = b.cells()
        cx = sum(c[0] for c in cs) / len(cs); cy = sum(c[1] for c in cs) / len(cs)
        return (b.layer, -round(math.hypot(cx - FW / 2, cy - FD / 2), 1), b.pos[0], b.pos[1])
    order = sorted(s.steps, key=key)
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)], [s.tag[b.id] for b in order]


def _rests(g, blk):
    if blk.layer == 0:
        return True
    for x, y in blk.bottom_contact():
        o = g.occ.get((x, y, blk.layer - 1))
        if o is not None and (x, y) in g.blocks[o].top_contact():
            return True
    return False


def drop_hanging(g):
    """받침이 없는(매달린) 블록은 실제라면 떨어졌을 것이므로 뺀다 (plot_1 과 같은 규칙)."""
    out = []
    while True:
        bad = [i for i, b in g.blocks.items() if not _rests(g, b)]
        bad += [i for i in st.unstable_blocks(g) if i not in bad]
        if not bad:
            return out
        for i in bad:
            if i in g.blocks:
                out.append(g.remove(i))


PILES = [(20, 17, 5.0, 0.45), (5, 24, 3.5, 0.2), (44, 24, 4.0, 0.2), (26, 50, 3.0, 0.15)]  # (x, y, 퍼짐, 비율)


def pile(g, blocks, rnd):
    """떨어진 블록을 무너진 쪽 아래에 둔덕처럼 쌓는다 (위층일수록 가운데로). 놓지 못한 블록을 돌려준다."""
    tower = disk_cells(13)
    annex = {(x, y) for x in range(AX0, AX1 + 1) for y in range(AY0, AY1 + 1)}
    failed = []
    for b in blocks:
        u = rnd.random(); acc = 0
        for px, py, sp, w in PILES:
            acc += w
            if u <= acc:
                break
        done = False
        for L in range(0, 9):
            r = sp * (1.0 - L / 10)
            for _ in range(60):
                x = int(round(px + rnd.gauss(0, r))); y = int(round(py + rnd.gauss(0, r)))
                nb = Block(b.id, b.type, b.color, (x, y, L), rnd.choice((0, 90, 180, 270)))
                cs = nb.cells()
                if any(not (0 <= cx < FW and 0 <= cy < FD) or (cx, cy) in tower or (cx, cy) in annex
                       or (cx, cy, L) in g.occ for cx, cy in cs):
                    continue
                if not _rests(g, nb):
                    continue
                g.place(nb); done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    if failed:  # 남은 것은 마당 아무 데나
        failed = aging.place_fallen(g, failed, (AX0, CY - 13, CX + 13, AY1), (FW, FD), rnd, max_layer=6)
    return failed


def build_old(a):
    """폐허 = 재건 A 와 똑같은 블록 집합을 무너뜨린 것. 빠진 블록은 마당에 떨어져 있다."""
    g = a.g.copy()
    tag = a.tag
    rnd = random.Random(AGING_SEED)
    removed = []

    def take(ids):
        for i in sorted(ids, key=lambda i: -g.blocks[i].layer if i in g.blocks else 0):
            if i in g.blocks:
                r = aging._try_remove(g, i)
                if r:
                    removed.append(r)

    def cen(b):
        cs = b.cells(); return sum(c[0] for c in cs) / len(cs), sum(c[1] for c in cs) / len(cs)

    # 1) 날개: 왼쪽 아래 팔만 (부러진 채) 기대 서 있다. 오른쪽 위 팔은 마당에 누워 있다.
    keep = {i for i, b in g.blocks.items() if tag[i] == 'sails' and cen(b)[0] < CX - 1 and b.layer <= HUB - 7}
    lying = sorted((i for i, b in g.blocks.items() if tag[i] == 'sails' and b.pos[1] == YS and b.layer > HUB + 2
                    and cen(b)[0] > CX + 1), key=lambda i: g.blocks[i].layer)
    take([i for i, b in g.blocks.items() if tag[i] == 'sails' and i not in keep and b.type != '2x2'])
    # 2) 모자: 처마 위로 무너져 내렸다. 처마도 앞·왼쪽이 깨졌다.
    take([i for i, b in g.blocks.items() if tag[i] == 'cap' and (b.layer > TOP + 1 or cen(b)[1] < CY + 2 or cen(b)[0] < CX)])
    # 3) 탑 꼭대기: 앞-왼쪽(카메라 쪽)이 깊게 (최대 15단) 무너지고 반대쪽은 거의 남는다
    a0 = math.radians(-120)
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if b.id not in g.blocks or not tag[b.id].startswith('tower') or b.layer == 0:
            continue
        x, y = cen(b)
        ang = math.atan2(y + 0.5 - CY, x + 0.5 - CX)
        depth = 1 + 15 * max(0.0, math.cos(ang - a0)) ** 1.6 + rnd.uniform(-1.2, 1.2)
        if b.layer > TOP + 1 - depth:
            r = aging._try_remove(g, b.id)
            if r:
                removed.append(r)
    # 4) 창고: 앞-왼쪽 모서리 무너짐 + 지붕 구멍 2곳
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if b.id not in g.blocks or not tag[b.id].startswith('annex') or b.layer == 0:
            continue
        x, y = cen(b)
        d = math.hypot(x - AX0, y - AY0)
        holes = [(AX0 + 5, AY0 + 9, 3.6), (AX1 - 4, AY0 + 17, 3.0)]
        if b.layer > AWALL + 8 - (12 - d / 1.6) + rnd.uniform(-1, 1) or \
                (b.layer > AWALL and any((x - hx) ** 2 + (y - hy) ** 2 < hr ** 2 for hx, hy, hr in holes)):
            r = aging._try_remove(g, b.id)
            if r:
                removed.append(r)
    # 5) 흩어진 빠진 자리, 꽃밭 꽃, 울타리 가로대 일부
    for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
        if b.id not in g.blocks:
            continue
        t = tag[b.id]
        p = 0.045 if (t.startswith('tower') or t.startswith('annex')) and b.layer > 0 else 0
        if t == 'yard' and b.layer == 1 and b.color in ('red', 'yellow'):
            p = 0.85
        if t == 'fence' and b.layer == 2:
            p = 0.5
        if t == 'garden' and b.layer == 1:
            p = 0.6
        if rnd.random() < p:
            r = aging._try_remove(g, b.id)
            if r:
                removed.append(r)
    removed += drop_hanging(g)
    gone = {b.id for b in removed}
    # 6) 마당에 누운 날개: 오른쪽 위 팔의 천 줄을 땅 위에 비스듬히 (x 34.., y 3..)
    left = []
    k = 0
    for i in lying:
        b = a.g.blocks[i]
        if i not in gone or b.type != '1x6':
            continue
        nb = Block(i, b.type, b.color, (34 + k, 3 + round(0.45 * k), 0), 0)
        if all(0 <= x < FW and 0 <= y < FD and (x, y, 0) not in g.occ for x, y in nb.cells()):
            g.place(nb); k += 1
    placed = set(g.blocks)
    rest = [a.g.blocks[i] for i in sorted(gone) if i not in placed]
    failed = pile(g, rest, rnd)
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
        otag[n] = tag[blk.id] if blk.id not in gone else 'yard_fallen'
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, otag, len(gone)


def write_preview(out_dir):
    """스펙 시안용: 실제 export 와 같은 형식의 JSON 을 out_dir 에 쓴다."""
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


if __name__ == "__main__" and "--count" in sys.argv:
    s = build_a()
    c = Counter(s.tag.values())
    print(len(s.steps), dict(sorted(c.items())))
    print(Counter(b.color for b in s.steps))
    print("unstable", len(st.unstable_blocks(s.g)))
    sys.exit()

if __name__ == "__main__" and "--preview" in sys.argv:
    write_preview(sys.argv[sys.argv.index("--preview") + 1])
