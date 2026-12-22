"""마을 전체 씬 (B3 초안): 지형·강·흙길·돌담·작업장·폐허 건물 실루엣·잔해·나무·배경 산.

  blender -b --python blender/town/town.py -- [out_dir] [cams] [samples]
    out_dir 기본 renders/town, cams = first,aerial,workshop,top (쉼표), samples 기본 24
숫자는 layout.py, 건물 모양은 massing.py. 부지 1은 실제 old.json 을 그린다.
블록 건물 데이터(old.json)는 부지마다 따로 만든다 — 여기 건물은 배치 확인용 덩어리다.
"""
import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Euler, Matrix, Vector, noise

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "blender" / "lib"))
import importlib  # noqa: E402
import os as _os  # noqa: E402
L = importlib.import_module(_os.environ.get("TDT_LAYOUT", "layout"))  # layout_5 = 5곳 마을 초안 (2026-12-22)
import massing as M  # noqa: E402
import vegetation as V  # noqa: E402
import recolor as R  # noqa: E402
import numpy as np  # noqa: E402
from brick_batch import BrickBatch  # noqa: E402
from look import brick_material  # noqa: E402

import os  # noqa: E402
FULL_DIR = os.environ.get("TDT_FULL")          # 부지별 실제 블록 데이터 폴더 (plot_<n>/{old,new_A}.json)
STATE = os.environ.get("TDT_STATE", "before")  # before = 폐허(old), after = 재건(new_A)
DATA_PLOTS = {p["n"] for p in L.PLOTS if FULL_DIR and (Path(FULL_DIR) / f"plot_{p['n']}" / "old.json").exists()}
RUIN_DESAT = 0.22 if STATE != "after" else 0.05   # 미완성 구역 채도 낮춤 (CLAUDE.md 12장), 완성 마을은 거의 그대로
AFTER = STATE == "after"
SKY = (0.62, 0.68, 0.74)   # 흐린 오후 하늘 (sRGB)
rnd = random.Random(7)


# ---------------------------------------------------------------- 색
def lin(rgb):
    return tuple(max(0.0, c) ** 2.2 for c in rgb)


def desat(rgb, k=RUIN_DESAT):
    g = sum(rgb) / 3
    return tuple(c * (1 - k) + g * k for c in rgb)


def mix(a, b, t):
    return tuple(x * (1 - t) + y * t for x, y in zip(a, b))


# ---------------------------------------------------------------- 메쉬 누적
class Acc:
    def __init__(self):
        self.v, self.f, self.col = [], [], []
        self.vcol = None  # 꼭짓점 색 (지형용, 부드럽게)

    def add(self, verts, faces, rgb):
        o = len(self.v)
        self.v.extend(verts)
        c = lin(rgb) + (1.0,)
        for fc in faces:
            self.f.append(tuple(i + o for i in fc))
            self.col.append(c)

    def box(self, cx, cy, cz, sx, sy, sz, rx, ry, rz, rgb):
        m = Euler((rx, ry, rz)).to_matrix()
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        corners = [(-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
                   (-hx, -hy, hz), (hx, -hy, hz), (hx, hy, hz), (-hx, hy, hz)]
        vs = [tuple(m @ Vector(c) + Vector((cx, cy, cz))) for c in corners]
        self.add(vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], rgb)

    def build(self, name, mat, coll):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        if self.vcol is not None:
            attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            attr.data.foreach_set("color", [x for c in self.vcol for x in c])
        else:
            attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
            flat = []
            for poly, c in zip(me.polygons, self.col):
                flat.extend(c * poly.loop_total)
            attr.data.foreach_set("color", flat)
        for an, vals in getattr(self, "vattrs", {}).items():
            at = me.attributes.new(an, "FLOAT", "POINT")
            at.data.foreach_set("value", vals)
        me.materials.append(mat)
        me.update()
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob


def vc_material(name, rough=0.9):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Specular IOR Level"].default_value = 0.08
    at = nt.nodes.new("ShaderNodeVertexColor")
    at.layer_name = "Col"
    nt.links.new(at.outputs["Color"], bsdf.inputs["Base Color"])
    return m


# ---------------------------------------------------------------- 지형
def seg_dist(px, py, a, b):
    vx, vy = b[0] - a[0], b[1] - a[1]
    t = max(0.0, min(1.0, ((px - a[0]) * vx + (py - a[1]) * vy) / (vx * vx + vy * vy + 1e-9)))
    return math.hypot(px - a[0] - vx * t, py - a[1] - vy * t)


def poly_dist(px, py, pts):
    return min(seg_dist(px, py, a, b) for a, b in zip(pts, pts[1:]))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


PADS = []
for p in L.PLOTS:
    if p["n"] == 6:
        continue
    PADS.append((L.plot_rect(p), L.ground_z(*p["c"])))
SPURS = [(L.sign_pos(p), L.nearest_road_point(*L.sign_pos(p))) for p in L.PLOTS if p["n"] != 6]


PLOT_RECTS = [L.plot_rect(p) for p in L.PLOTS]


def village_dist(x, y):
    """마을(부지·광장)에서 떨어진 거리 (m). 숲은 이 값이 커지는 곳부터 빽빽해진다 (레퍼런스: 숲 속 마을)."""
    d = math.hypot(x - L.WORKSHOP["center"][0], y - L.WORKSHOP["center"][1]) - L.WORKSHOP["square_r_m"]
    for x0, y0, x1, y1 in PLOT_RECTS:
        d = min(d, math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)))
    return d


def lane_dist(x, y):
    """완성 마을 포장 골목(LANES)까지 거리 (가장자리 기준)."""
    d = 1e9
    for k in L.LANES:
        r = L.ROADS[k]
        d = min(d, poly_dist(x, y, r["pts"]) - r["width_m"] / 2)
    return d


def road_dist(x, y):
    d = 1e9
    for r in L.ROADS.values():
        d = min(d, poly_dist(x, y, r["pts"]) - r["width_m"] / 2)
    for a, b in SPURS:
        d = min(d, seg_dist(x, y, a, b) - 1.0)
    return d


def terrain(x, y):
    """(z, rgb sRGB)."""
    z = L.ground_z(x, y) + 0.12 * noise.noise(Vector((x * 0.15, y * 0.15, 0.3)))
    # 맵 밖: 숲 바닥이 살짝 오른다
    edge = max(abs(x), abs(y)) - L.MAP_HALF_M
    if edge > 0:
        z += smooth(edge / 25) * (2.5 + 2 * noise.noise(Vector((x * 0.05, y * 0.05, 1.0))))
    # 부지 패드
    for (x0, y0, x1, y1), pz in PADS:
        dx = max(x0 - x, 0, x - x1)
        dy = max(y0 - y, 0, y - y1)
        d = math.hypot(dx, dy)
        blend = 3.5 + 2.0 * abs(pz - L.ground_z(x, y))  # 비탈 부지는 둑을 완만하게
        if d < blend:
            t = smooth(d / blend)
            z = pz * (1 - t) + z * t
    # 강
    rd = poly_dist(x, y, L.RIVER["centerline"])
    if any(p["n"] == 6 for p in L.PLOTS):  # 다리 양끝 둑을 다리 바닥 높이로 (물길은 그대로)
        p6 = next(p for p in L.PLOTS if p["n"] == 6)
        x0, y0, x1, y1 = L.plot_rect(p6)
        dd = math.hypot(max(x0 - 1 - x, 0, x - x1 - 1), max(y0 - 1 - y, 0, y - y1 - 1))
        k = (1 - smooth(dd / 3.0)) * smooth((rd - L.RIVER["width_m"] / 2 - 0.2) / 0.8)
        if k > 0:
            bz = L.ground_z(*p6["c"]) - 0.02
            z_after_river = None
            BRIDGE_BANK = (k, bz)
        else:
            BRIDGE_BANK = None
    else:
        BRIDGE_BANK = None
    hw = L.RIVER["width_m"] / 2
    if rd < hw + 4:
        bank = min(z, L.RIVER["bank_m"]) if rd > hw else L.RIVER["bank_m"]
        if rd < hw:
            z = L.RIVER["bed_m"] + (L.RIVER["bank_m"] - L.RIVER["bed_m"]) * smooth(rd / hw) ** 2
        else:
            z = bank * (1 - smooth((rd - hw) / 4)) + z * smooth((rd - hw) / 4)
    if BRIDGE_BANK:
        k_, bz_ = BRIDGE_BANK
        z = z * (1 - k_) + bz_ * k_
    # 색
    n1 = noise.noise(Vector((x * 0.08, y * 0.08, 2.0)))
    n2 = noise.noise(Vector((x * 0.4, y * 0.4, 5.0)))
    if AFTER:  # 완성 마을: 레퍼런스처럼 싱그러운 풀밭
        grass = mix((0.38, 0.52, 0.22), (0.47, 0.56, 0.27), 0.5 + 0.5 * n1)
        grass = mix(grass, (0.30, 0.44, 0.19), max(0.0, n2) * 0.6)
    else:
        grass = mix((0.42, 0.44, 0.27), (0.52, 0.47, 0.32), 0.5 + 0.5 * n1)  # 마른 풀 / 시든 풀
        grass = mix(grass, (0.36, 0.40, 0.24), max(0.0, n2) * 0.6)
    col = grass
    rdist = road_dist(x, y)
    if rdist < 0.6:
        if AFTER:  # 다진 자갈 흙길 (밝은 베이지 회색), 마을 안 골목은 포장 (영국 마을 레퍼런스)
            mud = mix((0.62, 0.54, 0.42), (0.54, 0.47, 0.37), 0.5 + 0.5 * n2)
            if lane_dist(x, y) < 0.05 and village_dist(x, y) < 6:
                mud = mix((0.55, 0.52, 0.47), (0.49, 0.47, 0.43), 0.5 + 0.5 * n2)
            col = mix(mud, grass, smooth((rdist + 0.6) / 1.0))
        else:
            mud = mix((0.42, 0.35, 0.27), (0.34, 0.29, 0.23), 0.5 + 0.5 * n2)
            col = mix(mud, grass, smooth((rdist + 0.6) / 1.2) * 0.85 + 0.15 * (n2 > 0.3))
    if AFTER:  # 광장 포장
        sqd = math.hypot(x - L.WORKSHOP["center"][0], y - L.WORKSHOP["center"][1]) - L.WORKSHOP["square_r_m"]
        if sqd < 0.5:
            pave = mix((0.64, 0.60, 0.54), (0.56, 0.53, 0.49), 0.5 + 0.5 * n2)
            col = mix(pave, col, smooth((sqd + 0.5) / 1.0))
    for (x0, y0, x1, y1), pz in PADS:
        if x0 - 0.5 < x < x1 + 0.5 and y0 - 0.5 < y < y1 + 0.5:
            col = mix((0.40, 0.35, 0.28), grass, 0.35 + 0.3 * max(0, n2)) if not AFTER else mix(grass, (0.52, 0.47, 0.36), 0.25)
    if rd < hw + 1.5:
        col = mix((0.33, 0.30, 0.25), col, smooth((rd - hw) / 1.5))
    if edge > 0:
        col = mix(col, (0.30, 0.30, 0.20), smooth(edge / 6))
    # 풀밭 아래 흙은 어둡고 푸르스름하게 (풀 사이 틈이 맨땅처럼 안 보이게)
    t_dense = veg_density(x, y)[0]
    col = mix(col, (0.27, 0.30, 0.16) if not AFTER else (0.22, 0.33, 0.14), 0.7 * t_dense)
    if veg_density(x, y)[5] > 0.3:  # 숲 바닥
        col = mix(col, (0.24, 0.24, 0.17), 0.6)
    return z, col


VEG_ATTRS = ("g_tall", "g_short", "fern", "flower", "bush", "forest")


def veg_density(x, y):
    """식생 밀도 0..1 (지형 꼭짓점 속성 → 지오메트리 노드 흩뿌리기)."""
    rd = road_dist(x, y)
    rv = poly_dist(x, y, L.RIVER["centerline"]) - L.RIVER["width_m"] / 2
    wx, wy = L.WORKSHOP["center"]
    sq = math.hypot(x - wx, y - wy) - L.WORKSHOP["square_r_m"]
    open_ = smooth((rd - 0.15) / 1.6) * smooth((sq + 0.5) / 2.5) * smooth((rv - 0.2) / 0.8)
    def nz(sx, k):
        return noise.noise(Vector((x * sx, y * sx, k)))
    edge = max(abs(x), abs(y)) - L.MAP_HALF_M
    tall = open_ * min(1.0, max(0.0, 0.55 + 0.7 * nz(0.11, 3.0)))
    if 0 < rv < 2.0:
        tall = max(tall, 0.9)  # 강둑 갈대
    if edge > 4:
        tall *= 0.3
    short = min(1.0, 0.3 + 0.7 * open_) * smooth((rv + 0.3) / 0.6) * smooth((sq + 2.5) / 2.0)
    if rd < 0:
        short = (0.12 if not AFTER else 0.03) * smooth((rd + 1.6) / 1.2) * smooth((sq + 2.5) / 2.0)
    fern = smooth((rd - 0.5) / 1.5) * smooth((nz(0.2, 7.0) - 0.1) / 0.3) * smooth((rv - 0.5) / 1.0)
    flower = open_ * smooth((nz(0.14, 11.0) - 0.2) / 0.2)
    bush = open_ * smooth((nz(0.08, 13.0) - 0.25) / 0.2)
    vd = village_dist(x, y)
    forest = max(smooth((edge - 1.0) / 5.0), smooth((vd - 9.0) / 6.0)) * smooth((rd - 2.0) / 2.0) * smooth((rv - 1.5) / 2.0)
    if abs(x - L.SPAWN[0]) < 6 and L.SPAWN[1] - 4 < y < L.SPAWN[1] + 6:
        forest = 0.0   # 시작 지점 빈터
    if STATE == "after":  # 마을 안은 짧게 깎은 풀밭 (높은 풀은 마을 가장자리·강둑에만)
        k_in = 1 - smooth((vd - 3.0) / 5.0)
        tall *= 1 - 0.85 * k_in
        short = max(short, 0.6 * k_in * open_)
    if STATE == "after":  # 재건된 부지 마당은 풀을 깎고 꽃을 둔다
        for p in L.PLOTS:
            if p["n"] not in DATA_PLOTS:
                continue
            x0, y0, x1, y1 = L.plot_rect(p)
            dd = math.hypot(max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1))
            k = 1 - smooth(dd / 2.5)
            tall *= 1 - k
            flower = max(flower, 0.6 * k * (0.5 + 0.5 * nz(0.5, 17.0)))
            short = max(short * (1 - k), 0.5 * k)
    tall *= 1 - forest
    flower *= 1 - forest
    fern = max(fern, 0.8 * forest)
    bush = max(bush, 0.4 * forest)
    return (tall, short, fern, flower, bush, forest)


def build_terrain(coll, mat):
    acc = Acc()
    N, H = 170, 85.0
    step = 2 * H / N
    zs, cs = {}, {}
    for j in range(N + 1):
        for i in range(N + 1):
            x, y = -H + i * step, -H + j * step
            zs[i, j], cs[i, j] = terrain(x, y)
    idx = {}
    acc.vcol = []
    acc.vattrs = {k: [] for k in VEG_ATTRS}
    for j in range(N + 1):
        for i in range(N + 1):
            idx[i, j] = len(acc.v)
            acc.v.append((-H + i * step, -H + j * step, zs[i, j]))
            acc.vcol.append(lin(desat(cs[i, j], 0.15)) + (1.0,))
            for k, val in zip(VEG_ATTRS, veg_density(-H + i * step, -H + j * step)):
                acc.vattrs[k].append(val)
    for j in range(N):
        for i in range(N):
            acc.f.append((idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]))
            c = mix(mix(cs[i, j], cs[i + 1, j], 0.5), mix(cs[i, j + 1], cs[i + 1, j + 1], 0.5), 0.5)
            acc.col.append(lin(desat(c, 0.15)) + (1.0,))
    ob = acc.build("terrain", mat, coll)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    global TERRAIN
    TERRAIN = ob
    # 바깥 산 (극좌표 고리)
    acc = Acc()
    acc.vcol = []
    acc.vattrs = {"forest": []}
    R = [85 * 1.12 ** k for k in range(30)]  # 85 .. ~2400
    A = 180
    for k, r in enumerate(R):
        for a in range(A):
            t = a / A * math.tau
            x, y = r * math.cos(t), r * math.sin(t)
            n = 0.5 + 0.5 * noise.noise(Vector((math.cos(t) * 2.2, math.sin(t) * 2.2, r * 0.004)))
            n2 = 0.5 + 0.5 * noise.noise(Vector((math.cos(t) * 5.0, math.sin(t) * 5.0, 3.0 + r * 0.002)))
            z = 4 + smooth((r - 90) / 170) * (30 + 55 * n) + smooth((r - 380) / 500) * (140 + 260 * n2 * n)
            if r == R[0]:
                z = terrain(max(-H, min(H, x)), max(-H, min(H, y)))[0]
            forest = mix((0.48, 0.38, 0.24), (0.30, 0.33, 0.20), smooth((n - 0.35) / 0.25))  # 단풍/침엽
            rock = (0.50, 0.50, 0.50)
            col = mix(forest, rock, smooth((z - 120) / 80))
            col = mix(col, (0.92, 0.93, 0.95), smooth((z - 230) / 50))  # 설산
            col = mix(col, SKY, smooth((r - 150) / 1400) * 0.75)       # 공기 원근
            acc.v.append((x, y, z))
            acc.vcol.append(lin(desat(col, 0.2)) + (1.0,))
            fz = smooth((115 - z) / 30) * smooth((420 - r) / 120)
            fz *= smooth((0.5 + 0.5 * noise.noise(Vector((x * 0.01, y * 0.01, 4.0))) - 0.25) / 0.2)
            acc.vattrs["forest"].append(0.0 if k == 0 else fz)
    for k in range(len(R) - 1):
        for a in range(A):
            i0, i1 = k * A + a, k * A + (a + 1) % A
            j0, j1 = i0 + A, i1 + A
            acc.f.append((i0, i1, j1, j0))
    ob = acc.build("mountains", mat, coll)
    for poly in ob.data.polygons:
        poly.use_smooth = True
    global MOUNTAINS
    MOUNTAINS = ob


# ---------------------------------------------------------------- 나무·풀·담
_ICO = None


def ico():
    global _ICO
    if _ICO is None:
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        _ICO = ([tuple(v.co) for v in bm.verts], [tuple(v.index for v in f.verts) for f in bm.faces])
        bm.free()
    return _ICO


def free_spot(x, y, margin=2.0):
    if road_dist(x, y) < margin:
        return False
    if poly_dist(x, y, L.RIVER["centerline"]) < L.RIVER["width_m"] / 2 + 1.0:
        return False
    for p in L.PLOTS:
        x0, y0, x1, y1 = L.plot_rect(p)
        if x0 - margin < x < x1 + margin and y0 - margin < y < y1 + margin:
            return False
    wx, wy = L.WORKSHOP["center"]
    if math.hypot(x - wx, y - wy) < L.WORKSHOP["square_r_m"] + 3:
        return False
    if abs(x) < 12 and y < -42:     # 시작 지점 시야 확보
        return False
    return True


AUTUMN = [(0.40, 0.45, 0.25), (0.55, 0.47, 0.22), (0.62, 0.40, 0.20), (0.50, 0.30, 0.18), (0.34, 0.40, 0.22)]


def tree(acc, x, y, z, s, dead=False):
    trunk = (0.30, 0.25, 0.20)
    h = 3.2 * s
    acc.box(x, y, z + h / 2, 0.35 * s, 0.35 * s, h, 0, 0, rnd.uniform(0, 3), trunk)
    if dead:
        for _ in range(6):
            a = rnd.uniform(0, math.tau)
            up = rnd.uniform(0.7, 1.2)  # 위로 뻗은 가지
            L_ = rnd.uniform(1.0, 1.8) * s
            acc.box(x + math.cos(a) * math.cos(up) * L_ / 2, y + math.sin(a) * math.cos(up) * L_ / 2,
                    z + h * rnd.uniform(0.55, 0.95) + math.sin(up) * L_ / 2,
                    L_, 0.09 * s, 0.09 * s, 0, -up, a, trunk)
        return
    vs, fs = ico()
    for _ in range(rnd.randint(1, 3)):
        r = s * rnd.uniform(1.3, 2.0)
        ox, oy, oz = rnd.uniform(-0.8, 0.8) * s, rnd.uniform(-0.8, 0.8) * s, h + rnd.uniform(0.2, 1.4) * s
        c = desat(rnd.choice(AUTUMN), 0.25)
        acc.add([(x + ox + vx * r, y + oy + vy * r, z + oz + vz * r * 0.85) for vx, vy, vz in vs], fs, c)


def conifer(acc, x, y, z, s):
    acc.box(x, y, z + 0.8 * s, 0.3 * s, 0.3 * s, 1.6 * s, 0, 0, 0, (0.28, 0.23, 0.19))
    for k in range(3):
        r = (1.6 - k * 0.45) * s
        zz = z + (1.4 + k * 1.3) * s
        n = 6
        ring = [(x + r * math.cos(a / n * math.tau), y + r * math.sin(a / n * math.tau), zz) for a in range(n)]
        acc.add(ring + [(x, y, zz + 2.0 * s)], [(i, (i + 1) % n, n) for i in range(n)] + [tuple(range(n))[::-1]],
                desat((0.24, 0.32, 0.22), 0.2))


def build_vegetation(coll, mat):
    build_town_plants(coll)



class _BoxToBatch:
    """Acc.box 와 같은 호출로 베벨 상자를 BrickBatch 에 넣는다."""
    def __init__(self):
        self.bb = BrickBatch()

    def box(self, cx, cy, cz, sx, sy, sz, rx, ry, rz, rgb):
        self.bb.add(0, 0, M4((cx, cy, cz), (rx, ry, rz)), lin(rgb), rnd.random(),
                    size_m=(round(sx, 2), round(sy, 2), round(sz, 2)))

    def build(self, name, mat, coll):
        return self.bb.build(name, brick_material(name + "_mat", ruin=1.0), coll)


def build_town_plants(coll):
    """마을 안 풀밭·덤불·꽃·고사리 (지오메트리 노드) + 나무 (변형 템플릿 링크 복제)."""
    vm = V.veg_material()
    def tcol(name, accs):
        return V.template_collection(name, [a.mesh(f"{name}_{i}", vm) for i, a in enumerate(accs)])
    tall = tcol("t_grass_tall", [V.grass_clump(100 + i, True) for i in range(6)])
    short = tcol("t_grass_short", [V.grass_clump(200 + i, False) for i in range(5)])
    ferns = tcol("t_fern", [V.fern(300 + i) for i in range(3)])
    flowers = tcol("t_flower", [V.flower_patch(400 + i) for i in range(6)])
    bushes = tcol("t_bush", [V.bush(500 + i) for i in range(4)])
    V.scatter("veg_grass_tall", TERRAIN, "g_tall", 5.5, tall, (0.75, 1.25), 1, coll)
    V.scatter("veg_grass_short", TERRAIN, "g_short", 9.0, short, (0.7, 1.3), 2, coll)
    V.scatter("veg_fern", TERRAIN, "fern", 0.5, ferns, (0.7, 1.3), 3, coll)
    V.scatter("veg_flower", TERRAIN, "flower", 1.0, flowers, (0.8, 1.2), 4, coll)
    V.scatter("veg_bush", TERRAIN, "bush", 0.1, bushes, (0.7, 1.4), 5, coll)
    # 레퍼런스 1: 마을을 둘러싼 빽빽하고 키 큰 가문비 숲 (초가을이라 단풍 몇 그루)
    sp = [V.spruce(900 + i) for i in range(6)]
    # 영국 마을 레퍼런스: 마을 가까운 숲 가장자리는 둥근 활엽수가 섞인다
    forest_t = tcol("t_forest", sp + sp + [V.broadleaf(950 + i, autumn=1.0) for i in range(2)] +
                    [V.broadleaf(970 + i, autumn=0.1) for i in range(6)])
    V.scatter("veg_forest_edge", TERRAIN, "forest", 0.11, forest_t, (1.0, 1.6), 6, coll)
    V.scatter("veg_forest_hills", MOUNTAINS, "forest", 0.012, forest_t, (1.1, 1.8), 7, coll)
    kinds = {"spruce": [V.spruce(600 + i).mesh(f"spruce_{i}", vm) for i in range(4)],
             "broad": [V.broadleaf(700 + i).mesh(f"broad_{i}", vm) for i in range(4)],
             "dead": [V.dead_tree(800 + i).mesh(f"dead_{i}", vm) for i in range(4)]}
    placed = 0
    tries = 0
    while placed < (34 if AFTER else 22) and tries < 6000:
        tries += 1
        x, y = rnd.uniform(-50, 50), rnd.uniform(-40, 60)
        if not free_spot(x, y, 3.0) or village_dist(x, y) > 8:
            continue
        k = rnd.choices(["spruce", "broad", "dead"], [0.1, 0.9, 0.0] if AFTER else [0.42, 0.36, 0.22])[0]
        ob = bpy.data.objects.new(f"tree_{k}_{placed}", rnd.choice(kinds[k]))
        ob.location = (x, y, terrain(x, y)[0])
        ob.rotation_euler = (0, 0, rnd.uniform(0, math.tau))
        ob.scale = (rnd.uniform(0.85, 1.2),) * 3
        coll.objects.link(ob)
        placed += 1


def build_walls_fences(coll, mat):
    acc = _BoxToBatch()
    # 겹 1 경계 돌담 (곳곳이 무너짐), R1 자리는 비움
    pts = L.WALL1["pts"]
    gap = L.WALL1["gap"]
    for a, b in zip(pts, pts[1:]):
        if gap and (a, b) == tuple(gap):
            continue
        seg = math.hypot(b[0] - a[0], b[1] - a[1])
        ang = math.atan2(b[1] - a[1], b[0] - a[0])
        n = max(1, int(seg / 0.6))
        for i in range(n):
            t = (i + 0.5) / n
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            if not free_spot(x, y, 0.3) and road_dist(x, y) < 0.3:
                continue
            z, _ = terrain(x, y)
            hmax = 5 if noise.noise(Vector((x * 0.1, y * 0.1, 9.0))) > -0.3 else 2
            if AFTER:
                hmax = 5
            for k in range(hmax - (rnd.random() < 0.3 and not AFTER)):
                acc.box(x, y, z + 0.12 + k * 0.24, 0.6 * rnd.uniform(0.85, 1.05), 0.5, 0.23,
                        0, 0, ang + rnd.uniform(-0.08, 0.08),
                        desat(mix((0.58, 0.56, 0.52), (0.36, 0.42, 0.24), (rnd.random() < (0.08 if AFTER else 0.25)) * 0.6), 0.2))
    # 부지 둘레 부서진 울타리 (정면 제외)
    for p in L.PLOTS:
        if p["n"] in (6,):
            continue
        x0, y0, x1, y1 = L.plot_rect(p)
        m = 0.8
        ring = [(x0 - m, y0 - m), (x1 + m, y0 - m), (x1 + m, y1 + m), (x0 - m, y1 + m), (x0 - m, y0 - m)]
        sx, sy = L.sign_pos(p)
        for a, b in zip(ring, ring[1:]):
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            n = int(seg / 1.6)
            for i in range(n):
                t = i / max(1, n)
                x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                if math.hypot(x - sx, y - sy) < 3.0 or road_dist(x, y) < 0.3 or (rnd.random() < 0.3 and not AFTER):
                    continue
                if any(X0 - 1.0 < x < X1 + 1.0 and Y0 - 1.0 < y < Y1 + 1.0 for X0, Y0, X1, Y1 in PLOT_RECTS if (X0, Y0, X1, Y1) != (x0, y0, x1, y1)):
                    continue  # 이웃 부지와 붙은 쪽은 울타리 생략
                z, _ = terrain(x, y)
                tilt = rnd.uniform(-0.35, 0.35) if rnd.random() < 0.4 else rnd.uniform(-0.05, 0.05)
                wood = desat((0.45, 0.40, 0.34), 0.3)
                if AFTER:
                    tilt, wood = 0.0, (0.42, 0.30, 0.20)
                acc.box(x, y, z + 0.5, 0.12, 0.12, 1.0, tilt, 0, ang, wood)
                if rnd.random() < 0.55 or AFTER:
                    acc.box(x + math.cos(ang) * 0.8, y + math.sin(ang) * 0.8, z + 0.75 - (rnd.random() < 0.3) * 0.4,
                            1.6, 0.06, 0.1, rnd.uniform(-0.2, 0.2), 0, ang, wood)
    acc.build("walls_fences", mat, coll)


# ---------------------------------------------------------------- 건물·잔해
def M4(loc, rot):
    m = Euler(rot).to_matrix().to_4x4()
    m.translation = Vector(loc)
    return np.array(m, dtype=np.float32)


def add_box(bb, bx):
    """massing 상자 → 실제 둥근 블록 (칸 크기 정보가 있으면) 또는 베벨 상자."""
    cx, cy, cz, sx, sy, sz, rx, ry, rz, rgb = bx[:10]
    meta = bx[10] if len(bx) > 10 else None
    col = lin(desat(rgb))
    if meta and abs(meta[2] - 1.0) < 1e-6:
        bb.add(meta[0], meta[1], M4((cx, cy, cz), (rx, ry, rz)), col, rnd.random())
    else:
        bb.add(0, 0, M4((cx, cy, cz), (rx, ry, rz)), col, rnd.random(), size_m=(sx, sy, sz))


def plot1_blocks(bb, p):
    sys.path.insert(0, str(ROOT / "blender"))
    from grid import GRID_LAYER_M, GRID_X_M, Block  # noqa
    import view_plot  # noqa
    from aging import moss_amount  # noqa
    data = json.loads((ROOT / "export/plots/plot_1/old.json").read_text(encoding="utf-8"))
    blocks = [Block.from_dict(d) for d in data["blocks"]]
    top = max(b.layer for b in blocks)
    pl = M.Plot(p["c"], p["cells"], p["facing"], L.ground_z(*p["c"]), 1)
    for b in blocks:
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        moss = round(moss_amount(b, top) * 4) / 4
        lc = view_plot.aged_rgba(b.color, b.condition, moss, 0.0)
        rgb = tuple(c ** (1 / 2.2) for c in lc[:3])
        cx, cy, cz = pl.world((min(xs) + max(xs) + 1) / 2, (min(ys) + max(ys) + 1) / 2, b.layer + 0.5)
        key = "broken" if False else b.type
        bb.add_kind(key, M4((cx, cy, cz - 0.001), (0, 0, pl.th + math.radians(b.rot))), lin(desat(rgb)), rnd.random())
    return len(blocks)


def plot_data_blocks(bb_ruin, bb_new, p):
    """TDT_FULL 의 실제 블록 데이터로 부지를 채운다. 데이터가 없으면 None."""
    if not FULL_DIR:
        return None
    d = Path(FULL_DIR) / f"plot_{p['n']}"
    if not (d / "old.json").exists():
        return None
    sys.path.insert(0, str(ROOT / "blender"))
    from grid import Block  # noqa
    import view_plot  # noqa
    from aging import moss_amount  # noqa
    pl = M.Plot(p["c"], p["cells"], p["facing"], L.ground_z(*p["c"]), p["n"])
    if STATE == "after":
        data = json.loads((d / "new_A.json").read_text(encoding="utf-8"))
        blocks = [Block(s_["i"], s_["type"], s_["color"], tuple(s_["pos"]), s_.get("rot", 0)) for s_ in data["steps"]]
    else:
        data = json.loads((d / "old.json").read_text(encoding="utf-8"))
        blocks = [Block.from_dict(x) for x in data["blocks"]]
    top = max(b.layer for b in blocks)
    # 블록 아닌 기초 (부지 6 돌 교대·교각 등): plot.json foundations, 로컬 칸 포함 범위
    pj = d / "plot.json"
    if pj.exists():
        for fd in json.loads(pj.read_text(encoding="utf-8")).get("foundations", {}).values():
            if not isinstance(fd, dict):
                continue
            x0, y0, x1, y1 = fd["cells"]
            z0, z1 = fd["z_m"]
            cx, cy, _ = pl.world((x0 + x1 + 1) / 2, (y0 + y1 + 1) / 2, 0)
            bb_ruin.add(0, 0, M4((cx, cy, pl.z0 + (z0 + z1) / 2), (0, 0, pl.th)),
                        lin(desat((0.55, 0.55, 0.52))), rnd.random(),
                        size_m=(round((x1 - x0 + 1) * M.GX, 2), round((y1 - y0 + 1) * M.GX, 2), round(z1 - z0, 2)))
    for b in blocks:
        xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
        if STATE == "after":
            h = view_plot.BRICK_COLORS[R.recolor(p["n"], b.type, b.color)].lstrip("#")
            col = lin(tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)))
            bb = bb_new
        else:
            moss = round(moss_amount(b, top) * 4) / 4
            lc = view_plot.aged_rgba(b.color, b.condition, moss, 0.0)
            col = lin(desat(tuple(c ** (1 / 2.2) for c in lc[:3])))
            bb = bb_ruin
        cx, cy, cz = pl.world((min(xs) + max(xs) + 1) / 2, (min(ys) + max(ys) + 1) / 2, b.layer + 0.5)
        bb.add_kind(b.type, M4((cx, cy, cz - 0.001), (0, 0, pl.th + math.radians(b.rot))), col, rnd.random())
    return len(blocks)


def stone_bridge(bb, fx, fy, half=None, width=3.0, broken=False):
    """돌 아치 다리 (레퍼런스 2). 부지 6 = 돌다리 (2026-12-20 사용자: 다리는 돌다리 하나만).
    broken=True 는 폐허: 가운데가 무너지고 난간이 군데군데 빠진 채 돌이 강바닥에 떨어져 있다."""
    half = half or L.RIVER["width_m"] / 2 + 2.0
    za, zb = terrain(fx, fy - half)[0], terrain(fx, fy + half)[0]
    n = 24
    stone = [(0.60, 0.58, 0.54), (0.54, 0.52, 0.49), (0.66, 0.63, 0.58)]
    for i in range(n):
        t = (i + 0.5) / n
        y = fy - half + 2 * half * t
        z = za + (zb - za) * t + 0.55 * math.sin(math.pi * t)
        seg = 2 * half / n + 0.02
        gap = broken and abs(t - 0.5) < 0.16
        if broken:
            stone = [desat(c_) for c_ in [(0.52, 0.51, 0.47), (0.46, 0.47, 0.42), (0.44, 0.48, 0.36)]]
        if gap:  # 무너진 가운데: 강바닥에 떨어진 돌
            for _ in range(3):
                bb.add(0, 0, M4((fx + rnd.uniform(-width / 2, width / 2), y + rnd.uniform(-0.5, 0.5), L.RIVER["bed_m"] + 0.3),
                                (rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), rnd.uniform(0, 3))),
                       lin(rnd.choice(stone)), rnd.random(), size_m=(0.6, 0.45, 0.3))
            continue
        bb.add(0, 0, M4((fx, y, z + 0.12), (0, 0, 0)), lin(rnd.choice(stone)), rnd.random(), size_m=(width, round(seg, 3), 0.24))
        for sx in (-(width / 2 - 0.1), width / 2 - 0.1):  # 난간 벽
            if broken and rnd.random() < 0.45:
                continue
            bb.add(0, 0, M4((fx + sx, y, z + 0.55), (0, 0, 0)), lin(rnd.choice(stone)), rnd.random(), size_m=(0.25, round(seg, 3), 0.6))
        # 아치 아래 채움 (양 끝은 둑까지, 가운데는 아치 틈)
        under = abs(t - 0.5) * 2
        if under > 0.55:
            bot = L.RIVER["bed_m"]
            bb.add(0, 0, M4((fx, y, (z + bot) / 2), (0, 0, 0)), lin(rnd.choice(stone)), rnd.random(),
                   size_m=(width - 0.1, round(seg, 3), round(max(0.2, z - bot), 2)))
        else:
            arch_top = z - 0.05 - 0.9 * (1 - (under / 0.55) ** 2) ** 0.5 * 0 - 0.15
            bb.add(0, 0, M4((fx, y, arch_top - 0.12), (0, 0, 0)), lin(rnd.choice(stone)), rnd.random(), size_m=(width - 0.1, round(seg, 3), 0.3))


def build_ruins(coll, mat):
    bb = BrickBatch()
    bb_new = BrickBatch()
    report = []
    for p in L.PLOTS:
        if p["n"] == 6 and not os.environ.get("TDT_PLOT6_DATA"):
            # 부지 6 = 돌다리 (2026-12-20 사용자 결정). 부지 6 블록 데이터가 돌다리로 다시 나올 때까지 자리표시.
            x0, y0, x1, y1 = L.plot_rect(p)
            stone_bridge(bb_new if AFTER else bb, p["c"][0], p["c"][1], half=(y1 - y0) / 2 - 0.5, width=4.0, broken=not AFTER)
            report.append((6, "stone bridge placeholder", "after" if AFTER else "ruin"))
            continue
        n_data = plot_data_blocks(bb, bb_new, p)
        if n_data is not None:
            report.append((p["n"], n_data, "data"))
            continue
        if p["n"] == 1:
            n = plot1_blocks(bb, p)
            report.append((1, n, 0))
            continue
        base = L.ground_z(*p["c"]) if p["n"] != 6 else 0.05
        pl = M.build(p, base)
        for bx in pl.boxes:
            add_box(bb, bx)
        report.append((p["n"], len(pl.boxes), pl.removed))
    # 길막 잔해 R1, R2
    # 여울 징검돌
    fx, fy = L.FORD
    if getattr(L, "DECOR_BRIDGE", False) and AFTER:   # 부지 6이 없는 배치: 여울 자리에 장식 돌다리
        stone_bridge(bb_new, fx, fy)
    for k in range(-5, 6):   # 여울 징검돌: 부지 6 돌다리를 다시 놓기 전에도 강을 건넌다
        bb.add(0, 0, M4((fx + rnd.uniform(-0.3, 0.3), fy + k * 0.8, -0.85), (0, 0, rnd.uniform(0, 1))),
               lin(desat((0.5, 0.5, 0.48))), rnd.random(), size_m=(0.7, 0.6, 0.35))
    for r in L.RUBBLE:
        x, y = r["at"]
        z = terrain(x, y)[0] if r["id"] == "rubble_r1" else -0.7
        pl = M.Plot((x, y), (20, 20), 0, z, hash(r["id"]) % 1000)
        if r["id"] == "rubble_r2":  # 여울 징검돌
            for k in range(-4, 5):
                bb.add(0, 0, M4((x + rnd.uniform(-0.3, 0.3), y + k * 0.9, -0.85), (0, 0, rnd.uniform(0, 1))),
                       lin(desat((0.5, 0.5, 0.48))), rnd.random(), size_m=(0.7, 0.6, 0.35))
        for _ in range(r["blocks"]):
            a, d = rnd.uniform(0, math.tau), 3.2 * math.sqrt(rnd.random())
            h = (1 - d / 3.2) * 1.6 * rnd.random() ** 0.5
            pl.loose(10 + math.cos(a) * d / M.GX, 10 + math.sin(a) * d / M.GX, h,
                     rnd.choice([M.C["stone"], M.C["stone_dark"], M.C["wood_dark"], M.C["rust"]]))
        for bx in pl.boxes:
            add_box(bb, bx)
    print("블록 수", bb.count(), "+ 재건", bb_new.count())
    bb.build("ruins", brick_material("brick_ruin", ruin=1.0), coll)
    if bb_new.count():
        bb_new.build("rebuilt", brick_material("brick_new", ruin=0.0), coll)
    return report


def build_lanes(coll, mat):
    """완성 마을: 포장 골목 양쪽 돌 연석 + 가로등 (영국 마을 레퍼런스)."""
    if not AFTER:
        return
    acc = _BoxToBatch()
    lamp_d = 0.0
    side = 1
    for k in L.LANES:
        r = L.ROADS[k]
        hw = r["width_m"] / 2
        for a, b in zip(r["pts"], r["pts"][1:]):
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            ang = math.atan2(b[1] - a[1], b[0] - a[0])
            nx, ny = -math.sin(ang), math.cos(ang)
            n = max(1, int(seg / 0.5))
            for i in range(n):
                t = (i + 0.5) / n
                cx, cy = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                if village_dist(cx, cy) > 5 or poly_dist(cx, cy, L.RIVER["centerline"]) < L.RIVER["width_m"] / 2 + 1.0:
                    continue
                for sg in (-1, 1):
                    x, y = cx + nx * (hw + 0.12) * sg, cy + ny * (hw + 0.12) * sg
                    if lane_dist(x, y) < -0.05 or math.hypot(x - L.WORKSHOP["center"][0], y - L.WORKSHOP["center"][1]) < L.WORKSHOP["square_r_m"]:
                        continue   # 다른 길과 만나는 곳·광장은 비움
                    z = terrain(x, y)[0]
                    acc.box(x, y, z + 0.06, 0.52, 0.22, 0.16, 0, 0, ang, (0.66, 0.64, 0.60))
                lamp_d += seg / n
                if lamp_d > 11.0:
                    lamp_d = 0.0
                    side = -side
                    x, y = cx + nx * (hw + 0.5) * side, cy + ny * (hw + 0.5) * side
                    if lane_dist(x, y) < 0 or not (village_dist(x, y) > 0.4):
                        continue
                    z = terrain(x, y)[0]
                    iron = (0.16, 0.16, 0.17)
                    acc.box(x, y, z + 1.45, 0.1, 0.1, 2.9, 0, 0, 0, iron)
                    acc.box(x, y, z + 3.0, 0.32, 0.32, 0.38, 0, 0, 0, (0.95, 0.80, 0.45))
                    acc.box(x, y, z + 3.24, 0.42, 0.42, 0.08, 0, 0, 0, iron)
    acc.build("lanes_curbs_lamps", mat, coll)


def build_signs(coll, mat):
    acc = _BoxToBatch()
    for p in L.PLOTS:
        x, y = L.sign_pos(p)
        z = terrain(x, y)[0]
        a = math.radians(90 - p["facing"])
        lean = rnd.uniform(-0.2, 0.2)
        acc.box(x, y, z + 0.6, 0.1, 0.1, 1.2, lean, 0, a, desat((0.4, 0.35, 0.3)))
        acc.box(x, y, z + 1.25, 0.9, 0.06, 0.6, lean, 0, a + math.pi / 2, desat((0.55, 0.5, 0.42)))
    acc.build("signs", mat, coll)


def import_workshop(coll):
    path = ROOT / "export/props/workshop.glb"
    if not path.exists():
        return
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    root = bpy.data.objects.new("workshop", None)
    coll.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
        for c in o.users_collection:
            c.objects.unlink(o)
        coll.objects.link(o)
    wx, wy = L.WORKSHOP["center"]
    root.location = (wx, wy, 0)


# ---------------------------------------------------------------- 빛·카메라·렌더
def setup_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    grad = nt.nodes.new("ShaderNodeTexGradient")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].position = 0.5
    ramp.color_ramp.elements[0].color = lin(SKY if STATE != "after" else (0.58, 0.72, 0.88)) + (1,)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = lin((0.50, 0.58, 0.68)) + (1,)
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 1.1
    sc.world = w
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.4 if STATE != "after" else 4.2
    sun.data.color = (1.0, 0.88, 0.72)
    sun.data.angle = math.radians(6)
    sun.rotation_euler = (math.radians(52), 0, math.radians(-35))  # 남서쪽 오후 해
    sc.collection.objects.link(sun)


def look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


CAMS = {
    "first": dict(pos=(0.8, -44, 1.6), target=(-1, 10, 5), lens=24),    # 시작 지점 1인칭 = 첫인상
    "aerial": dict(pos=(-42, -62, 40), target=(0, 10, 0), lens=30),     # 남서쪽 부감 3/4
    "ref": dict(pos=(14, -58, 66), target=(-1, 8, 0), lens=28),         # 레퍼런스 2 구도 (남쪽 높은 부감)
    "workshop": dict(pos=(0.8, 0.5, 1.6), target=(-4, 30, 5), lens=24), # 광장 북쪽 끝 1인칭 → 강·교회
    "street": dict(pos=(4.0, -13.0, 1.6), target=(16, -5, 2.6), lens=24),  # 잡화점 앞 1인칭
    "square": dict(pos=(-3.0, -16.5, 1.6), target=(-14, -4, 2.4), lens=24),  # 광장 남서쪽 → 빵집
    "bridge": dict(pos=(1.4, 3.2, 2.4), target=(6.25, 15, 0.6), lens=24),    # 부지 6 돌다리
    "greenhouse": dict(pos=(17, 12.5, 4.5), target=(29, 30, 2.5), lens=26),  # 온실 정면
    "top": dict(pos=(0, 12, 200), target=(0, 12, 0), lens=0),            # 정사영 평면
}


CAMS.update(getattr(L, "CAMS", {}))   # 배치별 카메라 덮어쓰기 (layout_5)


def render(out_dir, names, samples):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 4
    sc.render.resolution_x, sc.render.resolution_y = 768, 480
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.render.film_transparent = False
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for n in names:
        c = CAMS[n]
        cd = bpy.data.cameras.new(n)
        cam = bpy.data.objects.new(f"cam_{n}", cd)
        sc.collection.objects.link(cam)
        cam.location = c["pos"]
        cd.clip_end = 5000
        if c["lens"] == 0:
            cd.type = "ORTHO"
            cd.ortho_scale = 100
            cam.rotation_euler = (0, 0, 0)
            sc.render.resolution_y = 768
        else:
            cd.lens = c["lens"]
            look(cam, c["target"])
            sc.render.resolution_y = 480
        sc.camera = cam
        sc.render.filepath = str(out / f"town_{n}.png")
        bpy.ops.render.render(write_still=True)
        print("rendered", sc.render.filepath)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    out_dir = argv[0] if argv else str(ROOT / "renders/town")
    cams = (argv[1] if len(argv) > 1 else "first,aerial,workshop,top").split(",")
    samples = int(argv[2]) if len(argv) > 2 else 24
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    coll = bpy.data.collections.new("town")
    bpy.context.scene.collection.children.link(coll)
    mat = vc_material("town_vc")
    build_terrain(coll, mat)
    water = bpy.data.meshes.new("water")
    water.from_pydata([(-90, -90, -0.9), (90, -90, -0.9), (90, 90, -0.9), (-90, 90, -0.9)], [], [(0, 1, 2, 3)])
    wm = bpy.data.materials.new("water")
    wm.use_nodes = True
    b = wm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin((0.26, 0.33, 0.33)) + (1,)
    b.inputs["Roughness"].default_value = 0.12
    water.materials.append(wm)
    coll.objects.link(bpy.data.objects.new("water", water))
    report = build_ruins(coll, mat)
    build_walls_fences(coll, mat)
    build_signs(coll, mat)
    build_lanes(coll, mat)
    build_vegetation(coll, mat)
    import_workshop(coll)
    setup_world()
    print("== 씬 오브젝트 ==")
    for o in coll.all_objects:
        if o.type == "MESH":
            print(f"  {o.name}: {len(o.data.polygons)} faces")
    print("== 폐허 실루엣 (부지, 남은 블록 상자, 빠진 블록) ==")
    for r in report:
        print("  ", r)
    if "--save" in sys.argv:
        bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "renders/town/town_draft.blend"))
    if cams != ["none"]:
        render(out_dir, cams, samples)


main()
