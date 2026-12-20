"""부지 3 "빵집" 생성기 v2 — 영국 시골 거리풍 2층 목골조 빵집 (2026-12-20 BUILDING_BRIEF).

  python -I blender/plots/plot_3.py            -> export/plots/plot_3/{old,new_A,plot,parts}.json
  python -I blender/plots/plot_3.py --count    -> 저장 없이 구성만 출력

순수 Python (bpy 불필요). 시드 고정이라 다시 돌리면 같은 결과.
재건 A 를 먼저 만들고, 폐허 = 같은 블록 집합을 무너뜨린 것 (철거한 블록 그대로 재건, 2026-12-17).
빠진 블록은 원래 자리 가까운 바닥(건물 안 포함)에 무더기로 떨어져 있다.

지침 (design/BUILDING_BRIEF.md, 색 v6 = blender/town/recolor.py 부지 3):
- 건물이 부지 격자의 70% 이상, 정면(-y, 길 쪽)은 부지 가장자리에 붙인다. 벽은 한 겹, 속은 비움.
- 2층 (벽 20단 = 4.6 m), 가파른 맞배 초가지붕 (경사 블록 1칸/1단 = 50°), 처마 1칸 돌출.
- 실루엣: 앞으로 1칸 내민 2층(jetty) + 굴뚝 2개 (왼쪽 박공 화덕 굴뚝, 오른쪽 박공 작은 굴뚝).
- 색: 버터 회반죽 벽(butter) + 검은 목골조(timber) + 초가 지붕(thatch), 돌 기초(gray).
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
from plot_1 import drop_hanging  # noqa: E402

PLOT = 3
TARGET = 2440                   # CLAUDE.md 3장 곡선의 부지 3 값
FW, FD = 58, 52                 # 부지 격자 (칸) = 11.0 x 9.9 m
X0, X1 = 3, 54                  # 건물 바깥 x (52칸 = 9.9 m)
Y0, Y1 = 3, 42                  # 1층 앞벽 y, 뒷벽 y. 2층 앞벽은 Y0-1 (내민 2층)
YJ = Y0 - 1                     # 2층 앞벽
PLINTH = 1                      # 0~1단 돌 기초
FLOOR2 = 11                     # 2층 바닥 띠 (앞으로 1칸 내민 받침)
TOP = 19                        # 도리 (벽 맨 윗단). 벽 20단 = 4.6 m
WALL_C, TIMBER, STONE, ROOF = "butter", "timber", "gray", "thatch"

# 개구부: (가로 범위 a, b, 단 l0, l1). 앞/뒤 = x 범위, 옆 = y 범위
FRONT_G = [(8, 17, 4, 8), (40, 49, 4, 8)]       # 1층 진열창 10칸
DOOR = (27, 30, 2, 8)                           # 가게 문 4칸
VERT_FRAMED = FRONT_G + [DOOR]                  # 옆 기둥 틀은 진열창·문만 (나머지 창은 인방·창턱만)
FRONT_U = [(8, 11, 13, 17), (19, 22, 13, 17), (35, 38, 13, 17), (46, 49, 13, 17)]
SIDE_G = [(10, 13, 4, 8), (30, 33, 4, 8)]
SIDE_U = [(10, 13, 13, 17), (30, 33, 13, 17)]
BACK_G = [(10, 13, 4, 8), (44, 47, 4, 8)]
BACK_DOOR = (28, 31, 2, 8)
BACK_U = [(14, 17, 13, 17), (40, 43, 13, 17)]
GABLE_WIN = (19, 24)            # 오른쪽 박공 다락 창 y 범위, 지붕 4~6단째
POST_EVERY = 13                 # 2층 목골 기둥 간격 (블록 수 예산 때문에 넓게)
CHIM_L = (0, 3, 20, 23)         # 왼쪽 화덕 굴뚝 4x4 (박공벽 x=3 과 한 몸)
CHIM_R = (55, 56, 27, 30)       # 오른쪽 작은 굴뚝 2x4 (박공벽에 붙은 바깥 굴뚝, 다락 창 뒤)
AGING_SEED = 23


class Build:
    def __init__(s):
        s.g = Grid()
        s.steps = []

    def occ(s, x, y, L):
        return (x, y, L) in s.g.occ

    def put(s, t, x, y, L, rot, c):
        b = Block(len(s.steps), t, c, (x, y, L), rot)
        s.g.place(b)
        s.steps.append(b)
        return b

    def can(s, t, x, y, L, rot):
        b = Block(-1, t, "gray", (x, y, L), rot)
        return all(0 <= cx < FW and 0 <= cy < FD and not s.occ(cx, cy, L) for cx, cy in b.cells())


PIECES = {6: "1x6", 4: "1x4", 3: "1x3", 2: "1x2", 1: "1x1"}


def split_run(n, first):
    """길이 n 줄을 블록 길이 목록으로. first = 첫 조각 (엇쌓기용)."""
    out = []
    if first and n > first:
        out.append(first)
        n -= first
    while n > 0:
        for k in (6, 4, 3, 2, 1):
            if k <= n and n - k != 5:
                out.append(k)
                n -= k
                break
    return out


def lay_line(s, cells, L, axis, color_of, stagger):
    """한 줄 벽 칸들(정렬됨)을 같은 색끼리 이어진 구간으로 나눠 1xN 블록으로 깐다.
    axis 'x' = x 방향 줄 (rot 90), 'y' = y 방향 줄 (rot 0). 회반죽 구간만 단마다 이음매를 엇갈린다."""
    runs = []
    for c in cells:
        if s.occ(c[0], c[1], L):
            runs.append(None)
            continue
        col = color_of(c)
        last = runs[-1] if runs else None
        if last and last[0] == col and ((axis == "x" and last[1][-1][0] + 1 == c[0] and last[1][-1][1] == c[1]) or
                                        (axis == "y" and last[1][-1][1] + 1 == c[1] and last[1][-1][0] == c[0])):
            last[1].append(c)
        else:
            runs.append((col, [c]))
    for r in runs:
        if not r:
            continue
        col, cs = r
        first = 3 if (stagger and col == WALL_C and L % 2) else 0
        i = 0
        for k in split_run(len(cs), first):
            x, y = cs[i]
            s.put(PIECES[k], x, y, L, 90 if axis == "x" else 0, col)
            i += k


def opening(ops, u, L):
    return any(a <= u <= b and l0 <= L <= l1 for a, b, l0, l1 in ops)


def framed(ops, u, L):
    """개구부 틀 (목골): 옆 기둥, 인방(위), 창턱(아래)."""
    for a, b, l0, l1 in ops:
        if l0 <= L <= l1 and u in (a - 1, b + 1) and (a, b, l0, l1) in VERT_FRAMED:
            return True
        if L in (l1 + 1, l0 - 1) and a - 1 <= u <= b + 1 and l0 - 1 > PLINTH:
            return True
        if L == l1 + 1 and a - 1 <= u <= b + 1:
            return True
    return False


def wall_color(u, L, ops, ulo, uhi, posts=True):
    if L <= PLINTH:
        return STONE
    if L in (FLOOR2, TOP) or u in (ulo, uhi) or framed(ops, u, L):
        return TIMBER
    if posts and L > FLOOR2 and (u - ulo) % POST_EVERY == 0:
        return TIMBER
    return WALL_C


def chimney_l(s, L):
    x0, x1, y0, y1 = CHIM_L
    if L % 2 == 0:
        s.put("2x4", x0, y0, L, 0, STONE); s.put("2x4", x0 + 2, y0, L, 0, STONE)
    else:
        s.put("2x4", x0, y0, L, 90, STONE); s.put("2x4", x0, y0 + 2, L, 90, STONE)


def roof_layers():
    yf0, yb0 = YJ - 1, Y1 + 1
    n = 0
    while (yb0 - n) - (yf0 + n) >= 3:
        n += 1
    return yf0, yb0, n


def bakery():
    s = Build()
    yf0, yb0, n_roof = roof_layers()
    ridge_L = TOP + 1 + n_roof           # 용마루 덮개 단
    # --- 굴뚝 먼저 (벽·지붕은 굴뚝 칸을 비켜 간다) ---
    for L in range(0, ridge_L + 4):
        chimney_l(s, L)
    for L in range(0, ridge_L + 2):
        s.put("2x4", CHIM_R[0], CHIM_R[2], L, 0, STONE)

    # --- 벽 ---
    for L in range(0, TOP + 1):
        yfront = Y0 if L < FLOOR2 else YJ
        upper = L >= FLOOR2
        if L == FLOOR2:
            # 2층 바닥 띠 앞쪽: 2x6(가로)이 1층 앞벽(y=Y0) 위에 얹혀 y=YJ 로 1칸 내민다
            x = X0
            while x <= X1:
                k = X1 - x + 1
                for t, w in (("2x6", 6), ("2x4", 4), ("2x3", 3), ("2x2", 2)):
                    if w <= k and k - w != 1:
                        s.put(t, x, YJ, L, 90 if w > 2 else 0, TIMBER)
                        x += w
                        break
                else:
                    s.put("2x2", x - 1, YJ, L, 0, TIMBER) if False else s.put("1x2", x, YJ, L, 0, TIMBER)
                    x += 1
        fops = FRONT_U if upper else FRONT_G + [DOOR]
        bops = BACK_U if upper else BACK_G + [BACK_DOOR]
        sops = SIDE_U if upper else SIDE_G
        # 모서리는 단마다 앞뒤벽 / 옆벽이 번갈아 차지 (엇물림)
        xs_own = L % 2 == 0
        fx = range(X0, X1 + 1) if xs_own else range(X0 + 1, X1)
        sy = range(yfront + 1, Y1) if xs_own else range(yfront, Y1 + 1)
        for (y, ops) in ((yfront, fops), (Y1, bops)):
            cells = [(x, y) for x in fx if not opening(ops, x, L)]
            lay_line(s, cells, L, "x", lambda c, ops=ops: wall_color(c[0], L, ops, X0, X1), True)
        for x in (X0, X1):
            cells = [(x, y) for y in sy if not opening(sops, y, L)]
            lay_line(s, cells, L, "y", lambda c: wall_color(c[1], L, sops, yfront, Y1, posts=False), True)

    # --- 지붕: 초가 경사, 용마루 x 방향, 처마 1칸 ---
    L = TOP + 1
    for k in range(n_roof):
        yf, yb = yf0 + k, yb0 - k
        for x in range(X0 - 1, X1 + 1, 2):
            for y, rt in ((yf, 0), (yb - 1, 180)):
                if s.can("slope", x, y, L, rt):
                    s.put("slope", x, y, L, rt, ROOF)
                else:   # 굴뚝에 걸리면 반쪽(작은 경사)만
                    for xx in (x, x + 1):
                        if s.can("slope12", xx, y, L, rt):
                            s.put("slope12", xx, y, L, rt, ROOF)
        # 박공 (양 옆벽 위 삼각형), 오른쪽 박공에 다락 창
        for x in (X0, X1):
            cells = [(x, y) for y in range(yf + 2, yb - 1)]
            win = x == X1 and 3 <= k <= 5
            if win:
                cells = [c for c in cells if not GABLE_WIN[0] <= c[1] <= GABLE_WIN[1]]

            def fr(c, x=x, k=k):
                if x == X1 and k in (2, 6) and GABLE_WIN[0] - 1 <= c[1] <= GABLE_WIN[1] + 1:
                    return TIMBER
                if x == X1 and 3 <= k <= 5 and c[1] in (GABLE_WIN[0] - 1, GABLE_WIN[1] + 1):
                    return TIMBER
                return WALL_C
            lay_line(s, cells, L, "y", fr, True)
        L += 1
    assert L == ridge_L, (L, ridge_L)
    yf = yf0 + n_roof
    for y in (yf, yf + 1):   # 용마루 덮개: 아래 경사가 받치는 칸만 (굴뚝 옆은 비움)
        lay_line(s, [(x, y) for x in range(X0 - 1, X1 + 2) if s.occ(x, y, L - 1)], L, "x", lambda c: "brown", y > yf)

    # --- 앞: 진열창 아래 화단 상자 (내민 2층 아래) + 문 앞 디딤돌 ---
    for a, b, _, _ in FRONT_G:
        for y in (Y0 - 2, Y0 - 1):
            lay_line(s, [(x, y) for x in range(a, b + 1)], 0, "x", lambda c: TIMBER, False)
            for x in range(a, b + 1):
                s.put("1x1", x, y, 1, 0, "green" if (x + y) % 3 else ("red" if x % 2 else "yellow"))
    lay_line(s, [(x, Y0 - 1) for x in range(DOOR[0], DOOR[1] + 1)], 0, "x", lambda c: STONE, False)

    # --- 뒷마당: 장작더미, 텃밭, 낮은 울타리 ---
    for y in range(44, 48):
        s.put("1x6", 4, y, 0, 90, "brown"); s.put("1x6", 10, y, 0, 90, "brown")
    for y in range(45, 47):
        s.put("1x6", 7, y, 1, 90, "brown")
    for y in (45, 48):
        lay_line(s, [(x, y) for x in range(20, 50)], 0, "x", lambda c: "brown", False)
        lay_line(s, [(x, y + 1) for x in range(20, 50)], 0, "x", lambda c: "brown", True)
        for x in range(20, 50, 2):
            s.put("1x2", x, y, 1, 0, "green")
    for x in range(16, 56, 6):
        s.put("column", x, 51, 0, 0, TIMBER); s.put("column", x, 51, 1, 0, TIMBER)
        if x + 6 <= 55:
            s.put("1x6", x, 51, 2, 90, "brown")
    return s


GARDEN = [(x, y) for x in range(0, FW) for y in range(43, 51)] + \
         [(x, y) for x in (0, 1, 2, 55, 56, 57) for y in range(0, 43)]


def fit_target(s, target):
    """풀(초록 1x1)과 그 위 꽃으로 총 블록 수를 정확히 target 에 맞춘다 (뒷마당·옆 좁은 띠)."""
    r = random.Random(31)
    free = [c for c in GARDEN if not s.occ(c[0], c[1], 0) and not s.occ(c[0], c[1], 1)]
    r.shuffle(free)
    while len(s.steps) < target:
        if not free:
            raise SystemExit("풀 자리가 모자란다")
        x, y = free.pop()
        s.put("1x1", x, y, 0, 0, "green")
        if len(s.steps) < target and r.random() < 0.4:
            s.put("1x1", x, y, 1, 0, r.choice(["yellow", "red", "cream", "butter"]))
    if len(s.steps) > target:
        raise SystemExit(f"기본 구성이 목표보다 많다: {len(s.steps)} > {target}")


def build_new_a(fit=True):
    s = bakery()
    if fit:
        fit_target(s, TARGET)
    order = sorted(s.steps, key=lambda b: (b.layer, -_edge(b), b.pos[0], b.pos[1]))
    return [Block(i, b.type, b.color, b.pos, b.rot) for i, b in enumerate(order)]


def _edge(b):
    """바깥일수록 큰 값: 같은 층은 바깥에서 안쪽으로 쌓는다 (CLAUDE.md 5장)."""
    x, y = b.pos[0], b.pos[1]
    return -min(abs(x - X0), abs(x - X1), abs(y - YJ), abs(y - Y1))


def _center(b):
    c = b.cells()
    return sum(p[0] for p in c) / len(c) + 0.5, sum(p[1] for p in c) / len(c) + 0.5


def ruin_bakery(g, rnd):
    """폐허: 앞 오른쪽 모서리 붕괴(내민 2층 포함), 초가지붕 큰 구멍, 왼쪽 굴뚝 부러짐, 흩어진 빈 자리."""
    removed = []
    noise = {}

    def nz(key, a):
        return noise.setdefault(key, rnd.uniform(-a, a))

    def sweep(pred):
        for b in sorted(list(g.blocks.values()), key=lambda b: -b.layer):
            if b.id in g.blocks and pred(b):
                r = aging._try_remove(g, b.id)
                if r:
                    removed.append(r)

    # 1) 앞 오른쪽 모서리: 모서리에서 3단까지 무너지고 멀어질수록 높아지는 계단
    def corner(b):
        x, y = _center(b)
        d = abs(x - (X1 + 1)) * 0.9 + abs(y - YJ) * 0.8
        return b.layer >= 3 + d / 1.3 + nz(b.id, 1.5)
    sweep(corner)
    # 2) 지붕 내려앉음: 구멍에서 용마루까지 띠로 (경사는 아래 경사가 받치므로 구멍 위쪽도 같이 무너진다)
    ry = (YJ - 1 + Y1 + 2) / 2
    holes = [(16, 30, 5.0), (36, 12, 4.0), (40, 36, 3.5)]

    def caved(b):
        if b.layer <= TOP:
            return False
        x, y = _center(b)
        for hx, hy, r in holes:
            w = r * (0.6 + 0.4 * abs(y - ry) / max(1, abs(hy - ry))) + nz(-b.id - 1, 0.9)
            if abs(x - hx) < w and min(hy, ry) - r * 0.5 <= y <= max(hy, ry) + r * 0.5:
                return True
        return False
    sweep(caved)
    # 3) 왼쪽 굴뚝: 지붕 중간 높이에서 부러짐
    x0, x1, y0, y1 = CHIM_L
    sweep(lambda b: b.pos[0] <= x1 and y0 <= b.pos[1] <= y1 and b.layer >= 30)
    # 4) 흩어진 빈 자리 (위층일수록 많이)
    top = max(b.layer for b in g.blocks.values())
    sweep(lambda b: b.layer > 0 and rnd.random() < 0.04 * (0.5 + b.layer / top))
    # 5) 울타리 가로대, 화단 꽃 절반
    sweep(lambda b: (b.type == "1x6" and b.pos[1] == 51) or (b.layer == 1 and b.pos[1] < Y0 and rnd.random() < 0.5))
    return removed


def place_near(g, blocks, rnd, standing, max_layer=6):
    """빠진 블록을 원래 자리 가까운 바닥에 무더기로 떨어뜨린다 (건물 안 빈 바닥 포함, 같은 id·종류·색).
    위쪽 블록일수록 멀리 튄다. 서 있는 건물 블록 위에는 얹지 않는다. 놓지 못한 블록 목록을 돌려준다."""
    failed = []
    for b in sorted(blocks, key=lambda b: b.layer):
        cx, cy = _center(b)
        spread = 1.5 + b.layer * 0.18
        done = False
        for tries in range(600):
            sp = spread * (1 + tries / 60)
            px, py = int(cx + rnd.gauss(0, sp)), int(cy + rnd.gauss(0, sp))
            rot = rnd.choice((0, 90, 180, 270))
            cells = Block(b.id, b.type, b.color, (px, py, 0), rot).cells()
            if not all(0 <= x < FW and 0 <= y < FD for x, y in cells):
                continue
            for L in range(0, max_layer + 1):
                if any((x, y, L) in g.occ for x, y in cells):
                    continue
                nb = Block(b.id, b.type, b.color, (px, py, L), rot)
                if L > 0:
                    under = [g.occ.get((x, y, L - 1)) for x, y in nb.bottom_contact()]
                    if any(u in standing for u in under if u is not None):
                        break
                    if not any(u is not None and (x, y) in g.blocks[u].top_contact()
                               for u, (x, y) in zip(under, nb.bottom_contact())):
                        break
                g.place(nb)
                done = True
                break
            if done:
                break
        if not done:
            failed.append(b)
    return failed


def build_old(new_steps):
    g = Grid()
    for b in new_steps:
        g.place(Block(b.id, b.type, b.color, b.pos, b.rot))
    orig = {b.id: b for b in new_steps}
    rnd = random.Random(AGING_SEED)
    ruin_bakery(g, rnd)
    drop_hanging(g)
    standing = set(g.blocks)
    missing = [orig[i] for i in orig if i not in g.blocks]
    failed = place_near(g, missing, rnd, standing)
    if failed:
        raise SystemExit(f"떨어진 블록 {len(failed)}개를 놓을 자리가 없다")
    assert not st.unstable_blocks(g)
    key = lambda bl: f"{bl.type}:{bl.color}"
    if Counter(map(key, g.blocks.values())) != Counter(map(key, new_steps)):
        raise SystemExit("폐허와 재건 A 의 블록 구성이 다르다")
    aging.assign_conditions(g, aging.AgingParams(seed=AGING_SEED))
    h = Grid()
    stand_new = set()
    for n, blk in enumerate(sorted(g.blocks.values(), key=lambda b: (b.layer, b.pos[0], b.pos[1]))):
        h.place(Block(n, blk.type, blk.color, blk.pos, blk.rot, blk.condition, blk.glued))
        if blk.id in standing:
            stand_new.add(n)
    sb = st.compute_supported_by(h)
    for blk in h.blocks.values():
        blk.supported_by = sb[blk.id]
    return h, len(missing), stand_new


# 철거 부위 (SP): 이 건물은 용마루가 x 방향이라 지붕 = 앞/뒤, 박공 = 왼/오른
PART_NAMES = [("roof_f", "지붕 앞"), ("roof_b", "지붕 뒤"), ("gable_l", "왼 박공"), ("gable_r", "오른 박공"),
              ("chimney", "굴뚝"), ("wall_f2", "2층 앞벽"), ("wall_f", "1층 앞벽"), ("wall_b", "뒷벽"),
              ("wall_l", "왼벽"), ("wall_r", "오른벽"), ("base", "돌 기초"), ("yard", "마당")]


def part_of(b, standing):
    x, y = _center(b)
    L = b.layer
    if b.id not in standing:
        return "yard"
    if (b.pos[0] <= CHIM_L[1] and CHIM_L[2] <= b.pos[1] <= CHIM_L[3] and b.type == "2x4") or \
            (b.pos[0] >= CHIM_R[0] and b.type == "2x4"):
        return "chimney"
    if b.type.startswith("slope") or L > TOP + roof_layers()[2]:
        return "roof_f" if y < (YJ + Y1 + 1) / 2 else "roof_b"
    if L > TOP:
        return "gable_l" if x < (X0 + X1) / 2 else "gable_r"
    if not (X0 <= x <= X1 + 1 and YJ <= y <= Y1 + 1):
        return "yard"
    if L <= PLINTH:
        return "base"
    if x < X0 + 1:
        return "wall_l"
    if x > X1:
        return "wall_r"
    if y > Y1:
        return "wall_b"
    return "wall_f2" if L >= FLOOR2 else "wall_f"


def split_parts(old, standing_ids):
    groups = {k: [] for k, _ in PART_NAMES}
    for b in old.blocks.values():
        groups[part_of(b, standing_ids)].append(b.id)
    return [{"id": k, "name": n, "sp": 1, "blocks": sorted(groups[k])} for k, n in PART_NAMES if groups[k]]


def summary(steps):
    col = Counter(b.color for b in steps)
    typ = Counter(b.type for b in steps)
    area = (X1 - X0 + 1) * (Y1 - YJ + 1)
    print(f"블록 {len(steps)}  최고 {max(b.layer for b in steps)}단  건물 덮음 {area}/{FW * FD} = {area / FW / FD:.0%}")
    print("색", dict(col.most_common()))
    print("종류", dict(typ.most_common()))


def main(argv):
    steps = build_new_a(fit="--raw" not in argv)
    summary(steps)
    ok, i = st.build_order_stable(steps)
    assert ok, f"재건 step {i} 받침 없음: {steps[i]}"
    if "--count" in argv or "--raw" in argv:
        return
    out = ROOT / "export" / "plots" / f"plot_{PLOT}"
    old, n_fallen, standing = build_old(steps)
    assert st.safe_order(old)["ok"], "끝까지 해체하는 순서가 없음"
    supply = Counter(f"{b.type}:{b.color}" for b in old.blocks.values())
    demand = Counter(f"{b.type}:{b.color}" for b in steps)
    save_json(out / "old.json", {"plot": PLOT, "blocks": old.to_list()})
    save_json(out / "new_A.json", {
        "plot": PLOT, "variant": "A", "footprint": [FW, FD], "brick_count": len(steps),
        "demand": dict(sorted(demand.items())),
        "steps": [{"i": b.id, "type": b.type, "color": b.color, "pos": list(b.pos), "rot": b.rot} for b in steps]})
    plot = load_json(out / "plot.json")   # 배치 뼈대(export_plots.py)는 그대로, 블록 관련 키만 채운다
    plot.update({"supply": dict(sorted(supply.items())), "variants": ["A"], "self_sufficient_A": True})
    save_json(out / "plot.json", plot)
    plist = split_parts(old, standing)
    assert sum(len(p["blocks"]) for p in plist) == len(old.blocks)
    save_json(out / "parts.json", {"plot": PLOT, "parts": plist})
    print("부위: " + ", ".join(f"{p['name']} {len(p['blocks'])}" for p in plist))
    print(f"old {len(old.blocks)} (떨어진 블록 {n_fallen})  new_A {len(steps)}  supply==demand {supply == demand}")


if __name__ == "__main__":
    main(sys.argv[1:])
