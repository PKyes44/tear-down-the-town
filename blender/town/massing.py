"""폐허 건물 덩어리(실루엣) 생성기 — 마을 배치 프리뷰용. bpy 없이 import 된다.

진짜 블록 데이터(old.json)는 부지마다 따로 만든다 (CLAUDE.md 9장). 여기서는
1×4 블록을 엇갈려 쌓은 벽·계단식 지붕으로 '블록 마을'처럼 보이게만 한다.
결과 = 상자 목록: (cx, cy, cz, sx, sy, sz, rx, ry, rz, (r,g,b)) 월드 미터, 회전 라디안.
"""
from __future__ import annotations

import math
import random

GX = 0.19     # 칸
GZ = 0.228    # 단
SEAM = 0.006  # 블록 사이 틈

# 폐허 톤 (sRGB 0..1, 이미 바랜 색). town.py 에서 채도를 한 번 더 낮춘다.
C = {
    "wood": (0.55, 0.47, 0.40), "wood_dark": (0.38, 0.33, 0.29), "wood_gray": (0.56, 0.55, 0.52),
    "red": (0.62, 0.36, 0.31), "white": (0.80, 0.78, 0.72), "cream": (0.78, 0.73, 0.60),
    "stone": (0.58, 0.58, 0.56), "stone_dark": (0.43, 0.43, 0.42),
    "slate": (0.36, 0.37, 0.39), "roof_brown": (0.42, 0.33, 0.27), "rust": (0.55, 0.33, 0.22),
    "moss": (0.36, 0.43, 0.22), "green": (0.42, 0.52, 0.36), "blue": (0.44, 0.52, 0.60),
    "yellow": (0.72, 0.64, 0.38), "dirt": (0.36, 0.30, 0.24),
}


def jitter(rgb, rnd, k=0.07):
    f = 1 + rnd.uniform(-k, k)
    return tuple(min(1.0, c * f) for c in rgb)


class Plot:
    """부지 로컬 칸 좌표 → 월드. 로컬 정면 = −y. facing 0=북 90=동."""

    def __init__(self, center_m, cells, facing, base_z, seed):
        self.cx, self.cy = center_m
        self.W, self.D = cells
        self.th = math.radians(180 - facing)
        self.z0 = base_z
        self.rnd = random.Random(seed)
        self.boxes = []
        self.removed = 0  # 빠진 블록 수 (폐허 정도 확인용)

    def world(self, lx, ly, lz):
        """로컬 칸 좌표(부지 중심 기준 아님, 최소 모서리 0,0) → 월드 미터."""
        x = (lx - self.W / 2) * GX
        y = (ly - self.D / 2) * GX
        c, s = math.cos(self.th), math.sin(self.th)
        return (self.cx + c * x - s * y, self.cy + s * x + c * y, self.z0 + lz * GZ)

    # --- 기본 블록 ---------------------------------------------------------
    def brick(self, x, y, layer, w, d, rgb, h=1.0, tilt=(0.0, 0.0), dz=0.0):
        """로컬 칸 (x,y) 최소 모서리, 크기 w×d 칸, 층 layer. 6칸 넘는 판은 4칸 블록으로 쪼갠다."""
        if w > 6 and d <= 6:
            for i in range(0, w, 4):
                self.brick(x + i, y, layer, min(4, w - i), d, rgb, h, tilt, dz)
            return
        if d > 6:
            for j in range(0, d, 4):
                self.brick(x, y + j, layer, w, min(4, d - j), rgb, h, tilt, dz)
            return
        if w > 2 and d > 2:  # 2칸 넘는 정사각 판도 2칸 줄로
            for j in range(0, d, 2):
                self.brick(x, y + j, layer, w, min(2, d - j), rgb, h, tilt, dz)
            return
        wx, wy, wz = self.world(x + w / 2, y + d / 2, layer + h / 2)
        self.boxes.append((wx, wy, wz + dz, w * GX - SEAM, d * GX - SEAM, h * GZ - SEAM,
                           tilt[0], tilt[1], self.th, jitter(rgb, self.rnd), (w, d, h)))

    def loose(self, x, y, z_m, rgb):
        """흩어진 블록: 임의 회전, 땅 위."""
        r = self.rnd
        w, d = r.choice([(4, 1), (2, 1), (2, 2), (4, 2), (3, 1), (6, 1)])
        wx, wy, _ = self.world(x, y, 0)
        self.boxes.append((wx, wy, self.z0 + z_m + GZ / 2, w * GX, d * GX, GZ,
                           r.uniform(-0.5, 0.5), r.uniform(-0.5, 0.5), r.uniform(0, math.tau),
                           jitter(rgb, r, 0.12), (w, d, 1.0)))

    # --- 폐허 프로필 ---------------------------------------------------------
    def ruin_profile(self, length, height, cuts=2, depth=0.6):
        """칸 i 마다 남은 높이(단). 무너진 홈 cuts 개 + 윗단 들쭉날쭉."""
        r = self.rnd
        prof = [height] * length
        for _ in range(cuts):
            c = r.uniform(0, length)
            rad = r.uniform(length * 0.12, length * 0.35)
            dep = height * r.uniform(depth * 0.5, depth)
            for i in range(length):
                t = max(0.0, 1 - abs(i - c) / rad)
                prof[i] = min(prof[i], int(height - dep * (t ** 0.7)))
        return [max(1, p - (r.random() < 0.25)) for p in prof]

    def wall(self, x0, y0, length, axis, height, rgb, openings=(), prof=None, hole_p=0.05,
             start_layer=0, trim=None):
        """1×4 블록 엇갈려 쌓기. openings = [(i0, i1, l0, l1)] 칸·단 범위(빈 곳)."""
        r = self.rnd
        prof = prof or [height] * length
        for k in range(start_layer, start_layer + height):
            off = 2 if k % 2 else 0
            i = -off
            while i < length:
                a, b = max(i, 0), min(i + 4, length)
                i += 4
                if b <= a:
                    continue
                if any(o[0] < b and a < o[1] and o[2] <= k < o[3] for o in openings):
                    continue
                if k - start_layer >= min(prof[a:b]):
                    self.removed += 1
                    continue
                if r.random() < hole_p:
                    self.removed += 1
                    continue
                col = trim if (trim and (k == start_layer or (b - a) < 3)) else rgb
                if r.random() < 0.03:
                    col = C["moss"] if k < 3 else C["wood_dark"]
                if axis == "x":
                    self.brick(x0 + a, y0, k, b - a, 1, col)
                else:
                    self.brick(x0, y0 + a, k, 1, b - a, col)

    def box_walls(self, W, D, H, rgb, x0=0, y0=0, door=True, windows=2, cuts=(1, 2, 1, 2),
                  trim=None, start_layer=0, hole_p=0.05):
        win_h = (max(2, H // 3), max(4, H // 3 + 5))
        def ops(L, n, front):
            o = []
            if front and door:
                o.append((L // 2 - 4, L // 2 + 4, 0, min(H, 12)))
            for j in range(n):
                c = int(L * (j + 1) / (n + 1))
                if front and door and abs(c - L // 2) < 8:
                    continue
                o.append((c - 2, c + 2, win_h[0], win_h[1]))
            return o
        self.wall(x0, y0, W, "x", H, rgb, ops(W, windows, True),
                  self.ruin_profile(W, H, cuts[0]), hole_p, start_layer, trim)
        self.wall(x0, y0 + D - 1, W, "x", H, rgb, ops(W, windows, False),
                  self.ruin_profile(W, H, cuts[1]), hole_p, start_layer, trim)
        self.wall(x0, y0 + 1, D - 2, "y", H, rgb, ops(D - 2, max(1, windows - 1), False),
                  self.ruin_profile(D - 2, H, cuts[2]), hole_p, start_layer, trim)
        self.wall(x0 + W - 1, y0 + 1, D - 2, "y", H, rgb, ops(D - 2, max(1, windows - 1), False),
                  self.ruin_profile(D - 2, H, cuts[3]), hole_p, start_layer, trim)

    def gable_roof(self, W, D, layer0, rgb, x0=0, y0=0, holes=2, sag=True, gable_rgb=None,
                   step=2, ridge_x=True):
        """박공지붕. ridge_x=True 면 용마루가 로컬 x 방향. 계단식 2칸 판. 구멍·내려앉음."""
        r = self.rnd
        span, run = (D, W) if ridge_x else (W, D)
        hole_list = [(r.uniform(0.15, 0.85) * run, r.uniform(0.1, 0.6) * span / 2, r.uniform(3, 7))
                     for _ in range(holes)]
        k = 0
        while True:
            a = -1 + step * k
            b = span + 1 - step * k - step
            if a > b:
                break
            for side, pos in ((0, a), (1, b)):
                i = -1 + (2 if k % 2 else 0)
                while i < run + 1:
                    seg = min(4, run + 1 - i)
                    u = i + seg / 2
                    v = step * k  # 처마에서 용마루까지 거리
                    hit = any((u - hu) ** 2 + (v - hv) ** 2 < hr ** 2 and (side == 0 or hi % 2 == 0)
                              for hi, (hu, hv, hr) in enumerate(hole_list))
                    if hit or r.random() < 0.04:
                        self.removed += 1
                    else:
                        col = C["moss"] if r.random() < 0.18 + 0.1 * (k < 2) else rgb
                        dz = 0.0
                        if sag and side == 1 and abs(u - run * 0.6) < run * 0.2:
                            dz = -0.12 * (1 - abs(u - run * 0.6) / (run * 0.2)) * (k + 1)
                        if ridge_x:
                            self.brick(x0 + i, y0 + pos, layer0 + k, seg, step, col, dz=dz)
                        else:
                            self.brick(x0 + pos, y0 + i, layer0 + k, step, seg, col, dz=dz)
                    i += 4
            # 박공 벽 (삼각형)
            g0, g1 = a + step, b
            if g1 > g0 and gable_rgb:
                L = g1 - g0
                prof = [L] * L
                if ridge_x:
                    self.wall(x0, y0 + g0, L, "y", 1, gable_rgb, start_layer=layer0 + k, hole_p=0.1)
                    self.wall(x0 + run - 1, y0 + g0, L, "y", 1, gable_rgb, start_layer=layer0 + k, hole_p=0.1)
                else:
                    self.wall(x0 + g0, y0, L, "x", 1, gable_rgb, start_layer=layer0 + k, hole_p=0.1)
                    self.wall(x0 + g0, y0 + run - 1, L, "x", 1, gable_rgb, start_layer=layer0 + k, hole_p=0.1)
            k += 1
        return layer0 + k

    def floor(self, W, D, rgb, x0=0, y0=0, layer=0, keep=0.7):
        r = self.rnd
        for x in range(x0, x0 + W, 4):
            for y in range(y0, y0 + D, 2):
                if r.random() < keep:
                    self.brick(x, y, layer, min(4, x0 + W - x), min(2, y0 + D - y), rgb)

    def tower(self, x0, y0, s, H, rgb, layer0=0, spire_rgb=None, spire_h=0, broken=True):
        self.box_walls(s, s, H, rgb, x0, y0, door=False, windows=1, cuts=(0, 0, 0, 0), start_layer=layer0,
                       hole_p=0.03)
        top = layer0 + H
        if spire_h:
            r = self.rnd
            lean = (r.uniform(0.05, 0.12), r.uniform(-0.1, 0.1)) if broken else (0, 0)
            cut = int(spire_h * (0.55 if broken else 1.0))
            for k in range(cut):
                inset = int(k * (s / 2 - 1) / spire_h)
                w = s - 2 * inset
                if w < 2:
                    break
                for (xx, yy, ww, dd) in ((x0 + inset, y0 + inset, w, 1), (x0 + inset, y0 + s - 1 - inset, w, 1),
                                         (x0 + inset, y0 + inset + 1, 1, w - 2), (x0 + s - 1 - inset, y0 + inset + 1, 1, w - 2)):
                    if dd > 0 and ww > 0 and r.random() > 0.08:
                        self.brick(xx, yy, top + k, ww, dd, spire_rgb, tilt=lean, dz=k * 0.0)
        return top

    def debris(self, x, y, n, rgb_list, radius=6):
        r = self.rnd
        for _ in range(n):
            a = r.uniform(0, math.tau)
            d = radius * math.sqrt(r.random())
            h = max(0.0, (1 - d / radius)) * 0.5 * r.random()
            self.loose(x + math.cos(a) * d, y + math.sin(a) * d, h, r.choice(rgb_list))

    def weeds_inside(self):
        """건물 안 바닥에 자란 잡초 위치 (town.py 가 풀 포기로 그림)."""
        r = self.rnd
        return [self.world(r.uniform(2, self.W - 2), r.uniform(2, self.D - 2), 0)[:2] for _ in range(8)]


# --- 부지별 폐허 콘셉트 --------------------------------------------------------

def build(p, base_z):
    n = p["n"]
    pl = Plot(p["c"], p["cells"], p["facing"], base_z, seed=100 + n)
    W, D = pl.W, pl.D
    f = globals().get(f"ruin_{n}")
    f(pl, W, D)
    return pl


def house(pl, W, D, H, wall_rgb, roof_rgb, inset=4, trim=None, chimney=True, deb=None, holes=2,
          gable=None):
    bw, bd = W - 2 * inset, D - 2 * inset
    pl.floor(bw, bd, C["wood_dark"], inset, inset, keep=0.5)
    pl.box_walls(bw, bd, H, wall_rgb, inset, inset, trim=trim)
    top = pl.gable_roof(bw, bd, H, roof_rgb, inset, inset, holes=holes, gable_rgb=gable or wall_rgb)
    if chimney:
        pl.wall(inset + bw - 6, inset + bd // 2, 3, "x", top + 2 - pl.rnd.randint(0, 6), C["stone"], hole_p=0.0)
        pl.wall(inset + bw - 6, inset + bd // 2 + 1, 3, "x", top - pl.rnd.randint(2, 8), C["stone"], hole_p=0.0)
    pl.debris(W * 0.3, -1, 40, deb or [wall_rgb, roof_rgb], 5)
    pl.debris(W * 0.8, D * 0.5, 25, deb or [wall_rgb, roof_rgb], 4)
    return top


def ruin_1(pl, W, D):  # 실제 old.json 으로 대체 (town.py)
    pass


def ruin_2(pl, W, D):  # 장작 헛간·목공소: 한쪽이 트인 헛간 + 옆 작업 창고
    house(pl, W, D - 8, 16, C["wood_gray"], C["rust"], inset=3, chimney=False)
    for k in range(3):  # 무너진 장작더미
        pl.debris(W * 0.15 + k * 6, D - 4, 18, [C["wood"], C["wood_dark"]], 3)


def ruin_3(pl, W, D):  # 빵집: 돌 1층 + 나무 다락, 굵은 화덕 굴뚝
    pl.box_walls(W - 8, D - 8, 10, C["stone"], 4, 4, trim=C["stone_dark"])
    pl.box_walls(W - 8, D - 8, 8, C["cream"], 4, 4, start_layer=10, cuts=(2, 1, 2, 1), hole_p=0.08)
    top = pl.gable_roof(W - 8, D - 8, 18, C["red"], 4, 4, holes=3, gable_rgb=C["cream"])
    for dx in range(4):
        pl.wall(W - 12, 6 + dx, 6, "x", top + 4 - 2 * dx, C["stone_dark"], hole_p=0.02)
    pl.debris(W * 0.5, -1, 50, [C["stone"], C["red"], C["cream"]], 6)


def ruin_4(pl, W, D):  # 잡화점: 앞 포치(지붕 무너짐) + 2층 판자집
    house(pl, W, D - 10, 24, C["wood"], C["slate"], inset=4, trim=C["white"], holes=3)
    for i in range(6, W - 6, 10):  # 포치 기둥, 몇 개 쓰러짐
        if pl.rnd.random() < 0.6:
            pl.wall(i, 1, 1, "x", 11, C["white"])
        else:
            pl.loose(i, -1.5, 0.0, C["white"])
    for i in range(4, W - 4, 4):
        if pl.rnd.random() < 0.5:
            pl.brick(i, 0, 11, 4, 4, C["slate"], tilt=(0.25, 0))


def ruin_5(pl, W, D):  # 물레방앗간: 돌 방아간 + 강 쪽 부서진 물레바퀴
    house(pl, W - 10, D, 18, C["stone"], C["roof_brown"], inset=3, gable=C["wood_gray"])
    r = pl.rnd
    cx, cz, rad = W - 6, 10, 9
    for a in range(0, 360, 15):
        if 200 < a < 300 or r.random() < 0.15:
            continue
        t = math.radians(a)
        wx, wy, wz = pl.world(cx, D / 2 + rad * math.cos(t), 0)
        pl.boxes.append((wx, wy, pl.z0 + cz * GZ + rad * GX * math.sin(t), 0.3, 0.9, 0.25,
                         t, 0, pl.th, jitter(C["wood_dark"], r)))
    pl.debris(W - 4, D / 2, 20, [C["wood_dark"]], 4)


def ruin_6(pl, W, D):  # 지붕 덮인 다리: 가운데가 꺼져 강에 빠짐 (로컬 y = 다리 길이)
    r = pl.rnd
    gap0, gap1 = int(D * 0.42), int(D * 0.62)
    for y in range(0, D, 2):
        if gap0 <= y < gap1:
            continue
        pl.brick(0, y, 0, W, 2, C["wood_dark"])
    for x0 in (1, W - 2):
        pl.wall(x0, 0, gap0, "y", 12, C["red"], prof=pl.ruin_profile(gap0, 12, 1), hole_p=0.1)
        pl.wall(x0, gap1, D - gap1, "y", 12, C["red"], prof=pl.ruin_profile(D - gap1, 12, 1), hole_p=0.1)
    pl.gable_roof(W, gap0, 12, C["slate"], 0, 0, holes=1, ridge_x=False)
    pl.gable_roof(W, D - gap1, 12, C["slate"], 0, gap1, holes=1, ridge_x=False)
    for _ in range(40):  # 강에 빠진 조각
        pl.loose(r.uniform(0, W), r.uniform(gap0, gap1), -1.3, r.choice([C["red"], C["wood_dark"], C["slate"]]))


def ruin_7(pl, W, D):  # 여관: 돌 1층 + 목골조 2층, 지붕 크게 꺼짐
    pl.floor(W - 8, D - 8, C["wood_dark"], 4, 4)
    pl.box_walls(W - 8, D - 8, 12, C["stone"], 4, 4, windows=4)
    pl.box_walls(W - 8, D - 8, 12, C["cream"], 4, 4, start_layer=12, windows=4, cuts=(2, 2, 1, 2),
                 trim=C["wood_dark"], hole_p=0.07)
    pl.gable_roof(W - 8, D - 8, 24, C["roof_brown"], 4, 4, holes=4, gable_rgb=C["cream"])
    pl.debris(W * 0.4, -1, 70, [C["cream"], C["roof_brown"], C["stone"]], 7)


def ruin_8(pl, W, D):  # 빨래터(돌 지붕 쉼터) + 배 창고
    house(pl, W // 2, D, 14, C["wood_gray"], C["rust"], inset=2, chimney=False)
    for i in range(W // 2 + 4, W - 2, 6):  # 빨래터 기둥과 무너진 지붕
        pl.wall(i, 4, 1, "x", 9 if pl.rnd.random() < 0.7 else 4, C["stone"])
        pl.wall(i, D - 6, 1, "x", 9 if pl.rnd.random() < 0.5 else 3, C["stone"])
    pl.wall(W // 2 + 4, D // 2 - 4, W // 2 - 6, "x", 3, C["stone_dark"])
    pl.debris(W * 0.75, D / 2, 40, [C["rust"], C["stone"]], 6)


def ruin_9(pl, W, D):  # 학교: 길쭉한 2층 + 앞 종루(종 떨어짐)
    house(pl, W, D - 16, 26, C["red"], C["slate"], inset=4, trim=C["white"], holes=4, chimney=True)
    pl.tower(W // 2 - 5, 0, 10, 34, C["white"], spire_rgb=C["slate"], spire_h=16)


def ruin_10(pl, W, D):  # 온실·화원: 낮은 돌담 + 뼈대만 남은 유리 온실
    r = pl.rnd
    pl.box_walls(W - 8, D - 8, 4, C["stone"], 4, 4, door=True, windows=0, cuts=(1, 1, 1, 1))
    for x in range(4, W - 4, 8):
        for y in (4, D - 5):
            if r.random() < 0.75:
                h = 18 if r.random() < 0.7 else r.randint(6, 12)
                pl.wall(x, y, 1, "x", h, C["white"], start_layer=4, hole_p=0.0)
    for x in range(4, W - 4, 8):  # 지붕 서까래 일부만
        if r.random() < 0.45:
            pl.brick(x, 4, 22, 1, D - 8, C["white"], tilt=(r.uniform(-0.15, 0.15), 0))
    pl.wall(W // 2 - 10, D // 2, 20, "x", 2, C["dirt"])
    pl.debris(W / 2, D / 2, 60, [C["white"], C["stone"]], 10)


def ruin_11(pl, W, D):  # 풍차: 돌 탑 + 날개 1장만 남고 1장은 땅에
    s = 30
    x0, y0 = (W - s) // 2, (D - s) // 2
    top = pl.tower(x0, y0, s, 44, C["stone"], spire_rgb=C["roof_brown"], spire_h=10, broken=False)
    r = pl.rnd
    hub = pl.world(W / 2, y0 - 2, top - 4)
    for a, keep in ((20, True), (110, False), (200, True), (290, False)):
        if not keep:
            continue
        t = math.radians(a)
        L = 7.0
        for off, w in ((0.0, 0.16), (0.55, 1.1)):  # 날개 살 + 날개 판(구멍 숭숭)
            pl.boxes.append((hub[0] + math.cos(t) * (L / 2 + off) * math.cos(pl.th),
                             hub[1] + math.cos(t) * (L / 2 + off) * math.sin(pl.th),
                             hub[2] + math.sin(t) * (L / 2 + off), L * (1 - off * 0.4), 0.1, w,
                             0, -t, pl.th, jitter(C["wood_gray"] if off == 0 else C["wood"], r)))
    pl.loose(W * 0.2, -4, 0, C["wood_gray"])
    wx, wy, _ = pl.world(W * 0.25, -6, 0)
    pl.boxes.append((wx, wy, pl.z0 + 0.2, 5.5, 0.7, 0.12, 0.1, 0.05, pl.th + 0.6, C["wood_gray"]))


def ruin_12(pl, W, D):  # 돌 교회: 긴 본당 + 정면 종탑(첨탑 부러짐) + 뒤 반원 제단
    pl.floor(W - 30, D - 34, C["stone_dark"], 15, 22, keep=0.6)
    pl.box_walls(W - 30, D - 34, 30, C["stone"], 15, 22, windows=4, cuts=(1, 2, 2, 2), hole_p=0.04)
    pl.gable_roof(W - 30, D - 34, 30, C["slate"], 15, 22, holes=5, gable_rgb=C["stone"], ridge_x=False)
    pl.tower(W // 2 - 11, 2, 22, 60, C["stone"], spire_rgb=C["slate"], spire_h=40)
    pl.box_walls(W - 50, 14, 22, C["stone_dark"], 25, D - 14, door=False, windows=1)
    pl.debris(W * 0.3, 4, 90, [C["stone"], C["slate"]], 9)
    pl.debris(W * 0.75, D * 0.5, 60, [C["slate"], C["stone"]], 8)
