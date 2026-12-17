"""작업장 (대장간풍 목조 작업장) 생성 스크립트.

실행: blender -b --python blender/props/workshop.py -- [출력폴더=export/props]
산출물:
  export/props/workshop.glb        시각 메쉬 (재질별 오브젝트 1개씩, Y-up)
  export/props/workshop_col.json   Godot 콜리전 상자 목록 (작업장 로컬 좌표, Godot 축)

좌표는 전부 Godot 축으로 적는다 (x 오른쪽, y 위, z 앞 = 트인 쪽). 작업장 바닥 6 x 5 m, 원점 = 바닥 중앙.
작업대 판정 상자(engine/scripts/workshop.gd)와 위치·크기를 맞춘다:
  intake (-2.1,-1.7) 0.9x0.6x0.7 / wash (-0.5,-1.9) 1.1x0.85x0.6 / glue (1.1,-1.9) 1.1x0.85x0.6
  shelf (2.75,0.2) 0.4x2.0x2.8 / board (-2.85,0.7) 0.12x1.7x1.4
형태는 코드로 만든다 (CLAUDE.md 8장). 실존 브랜드·각인 없음.
"""
import bpy
import bmesh
import json
import math
import random
import sys
from pathlib import Path
from mathutils import Matrix, Vector

ROOT = Path(__file__).resolve().parents[2]
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = Path(argv[0]) if argv else ROOT / "export/props"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random(1217)

# Godot (x, y, z) -> Blender (x, -z, y)
G2B = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))

# 재질: (색, roughness, metallic, emission 세기)
MATS = {
    "wood":       ((0.50, 0.34, 0.20), 0.85, 0.0, 0.0),
    "wood_light": ((0.60, 0.44, 0.28), 0.85, 0.0, 0.0),
    "wood_dark":  ((0.27, 0.17, 0.10), 0.85, 0.0, 0.0),
    "shingle":    ((0.40, 0.27, 0.18), 0.9, 0.0, 0.0),
    "shingle_dk": ((0.31, 0.21, 0.14), 0.9, 0.0, 0.0),
    "stone":      ((0.53, 0.51, 0.48), 0.95, 0.0, 0.0),
    "stone_dark": ((0.37, 0.35, 0.33), 0.95, 0.0, 0.0),
    "soot":       ((0.10, 0.09, 0.09), 0.9, 0.0, 0.0),
    "iron":       ((0.30, 0.30, 0.32), 0.5, 0.8, 0.0),
    "copper":     ((0.70, 0.42, 0.24), 0.4, 0.8, 0.0),
    "leather":    ((0.38, 0.21, 0.11), 0.7, 0.0, 0.0),
    "cork":       ((0.71, 0.53, 0.34), 0.95, 0.0, 0.0),
    "paper":      ((0.93, 0.89, 0.80), 0.9, 0.0, 0.0),
    "pin":        ((0.75, 0.18, 0.14), 0.5, 0.0, 0.0),
    "water":      ((0.22, 0.42, 0.52), 0.08, 0.0, 0.0),
    "ember":      ((1.00, 0.42, 0.10), 0.8, 0.0, 4.0),
    "lamp":       ((1.00, 0.80, 0.50), 0.3, 0.0, 3.0),
}
BMS: dict[str, bmesh.types.BMesh] = {}
COLS: list[dict] = []


def srgb_to_lin(v: float) -> float:
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def bm_for(mat: str) -> bmesh.types.BMesh:
    if mat not in BMS:
        BMS[mat] = bmesh.new()
    return BMS[mat]


def rot(axis: str, ang: float) -> Matrix:
    return Matrix.Rotation(ang, 4, axis.upper())


def _local_uv(bm, verts, M_noscale: Matrix, size):
    """부품 로컬 좌표(m)를 UV 에 굽는다 → 엔진 셰이더가 나뭇결·망치 자국을 부품 방향대로 그림.
    UV0 = (긴 축 좌표, 부품 seed), UV1 = (나머지 두 축 좌표). 크기 순으로 축 정렬."""
    uv0 = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    uv1 = bm.loops.layers.uv.get("UV2") or bm.loops.layers.uv.new("UV2")
    order = sorted(range(3), key=lambda i: -size[i])
    seed = rng.random()
    inv = M_noscale.inverted()
    vs = set(verts)
    faces = {f for v in verts for f in v.link_faces if all(x in vs for x in f.verts)}
    for f in faces:
        for lo in f.loops:
            lc = inv @ lo.vert.co
            lo[uv0].uv = (lc[order[0]], seed)
            lo[uv1].uv = (lc[order[1]], lc[order[2]])


def box(mat, c, s, r: Matrix | None = None):
    Mn = G2B @ Matrix.Translation(Vector(c)) @ (r or Matrix.Identity(4))
    M = Mn @ Matrix.Diagonal((s[0], s[1], s[2], 1.0))
    bm = bm_for(mat)
    res = bmesh.ops.create_cube(bm, size=1.0, matrix=M)
    _local_uv(bm, res["verts"], Mn, s)


def cyl(mat, c, r1, h, r2=None, seg=10, r: Matrix | None = None):
    """세로(Godot y) 원기둥/원뿔. c = 가운데. r 로 더 돌릴 수 있음."""
    Mn = G2B @ Matrix.Translation(Vector(c)) @ (r or Matrix.Identity(4)) @ rot("x", -math.pi / 2)
    bm = bm_for(mat)
    res = bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r1,
                                radius2=r1 if r2 is None else r2, depth=h, matrix=Mn)
    d = 2 * max(r1, r2 or r1)
    _local_uv(bm, res["verts"], Mn, (d, d * 0.99, h))


def col(name, c, s):
    COLS.append({"name": name, "center": [round(v, 3) for v in c], "size": [round(v, 3) for v in s]})


def wood_tint():
    return rng.choice(["wood", "wood", "wood_light", "wood_dark"])


# ── 바닥: 널판 + 둘레 돌 기초 ─────────────────────────
def floor():
    z = -2.5
    while z < 2.5 - 1e-6:
        w = min(0.2, 2.5 - z)
        box(rng.choice(["wood", "wood_light", "wood"]), (0, 0.025 + rng.uniform(-0.003, 0.003), z + w / 2),
            (6.0, 0.05, w - 0.012))
        z += w
    # 돌 기초 (뒤·오른쪽)
    for side in ("back", "right"):
        t = -3.0 if side == "back" else -2.5
        end = 3.0 if side == "back" else 2.5
        while t < end - 0.05:
            L = min(rng.uniform(0.3, 0.55), end - t)
            mat = rng.choice(["stone", "stone_dark", "stone"])
            if side == "back":
                box(mat, (t + L / 2, 0.06, -2.62), (L - 0.02, 0.12, 0.26))
            else:
                box(mat, (3.12, 0.06, t + L / 2), (0.26, 0.12, L - 0.02))
            t += L


# ── 골조: 기둥, 도리, 보, 가새 ────────────────────────
POSTS = [(x, z) for x in (-2.9, 0.0, 2.9) for z in (-2.4, 2.4)]


def frame():
    for x, z in POSTS:
        box("stone_dark", (x, 0.08, z), (0.32, 0.16, 0.32))
        box("wood_dark", (x, 0.16 + 1.33, z), (0.18, 2.66, 0.18))
        col("post", (x, 1.4, z), (0.2, 2.8, 0.2))
    for z in (-2.4, 2.4):  # 도리 (x 방향)
        box("wood_dark", (0, 2.89, z), (6.4, 0.2, 0.2))
    for x in (-2.9, 0.0, 2.9):  # 보 (z 방향)
        box("wood_dark", (x, 2.82, 0), (0.16, 0.18, 5.0))
    # 가새 (기둥 ↔ 도리, 45도)
    for x, z in POSTS:
        for dx in (-1, 1):
            if abs(x + dx * 0.4) > 3.0:
                continue
            box("wood", (x + dx * 0.3, 2.5, z), (0.1, 0.62, 0.1), rot("z", dx * math.pi / 4))
    # 처마 받침 짧은 보 (앞)
    box("wood_dark", (0, 2.6, 2.4), (6.0, 0.06, 0.06))


# ── 지붕: 서까래, 개판, 너와, 용마루, 박공 널 ─────────
RIDGE_Y, EAVE_Z = 4.1, 2.85
SLOPE = math.atan2(1.2, 2.4)


def roof_point(s, u, off=0.0):
    """s=+1 앞/-1 뒤, u = 처마에서 위로 슬로프 거리"""
    ca, sa = math.cos(SLOPE), math.sin(SLOPE)
    eave_y = RIDGE_Y - EAVE_Z * math.tan(SLOPE)
    z = s * (EAVE_Z - u * ca)
    y = eave_y + u * sa
    n = Vector((0, ca, s * sa))
    return Vector((0, y, z)) + n * off


def roof():
    L = EAVE_Z / math.cos(SLOPE)
    for s in (1, -1):
        r = rot("x", s * SLOPE)
        mid = roof_point(s, L / 2)
        # 개판
        box("wood_dark", (0, mid.y, mid.z), (6.7, 0.025, L), r)
        # 서까래 (안에서 보임)
        x = -3.3
        while x <= 3.31:
            m2 = roof_point(s, L / 2, -0.07)
            box("wood", (x, m2.y, m2.z), (0.07, 0.12, L), r)
            x += 0.6
        # 너와: 줄마다 반 칸 엇갈림, 약간 들뜸
        row, u = 0, 0.0
        while u < L - 0.05:
            x = -3.35 + (0.19 if row % 2 else 0.0)
            while x < 3.35:
                w = rng.uniform(0.3, 0.42)
                w = min(w, 3.35 - x)
                if w > 0.08:
                    lift = 0.03 + 0.012 * (row % 2)
                    p = roof_point(s, u + 0.16, lift)
                    tilt = rot("x", s * (SLOPE - 0.06))
                    if not (s == -1 and 2.05 < x + w / 2 < 2.65 and 1.5 < u < 2.4):  # 굴뚝 자리 비움
                        box(rng.choice(["shingle", "shingle", "shingle_dk"]), (x + w / 2, p.y, p.z), (w - 0.02, 0.025, 0.32), tilt)
                x += w
            u += 0.24
            row += 1
    # 용마루 (판 두 장)
    for s in (1, -1):
        p = roof_point(s, L - 0.1, 0.07)
        box("wood_dark", (0, p.y, p.z), (6.8, 0.04, 0.26), rot("x", s * SLOPE))
    # 박공 끝 널 (세로 판, 삼각형)
    for gx in (-3.0, 3.0):
        z = -2.4
        while z < 2.4 - 1e-6:
            top = RIDGE_Y - abs(z + 0.1) * math.tan(SLOPE) - 0.06
            h = top - 2.99
            if h > 0.05:
                box(rng.choice(["wood", "wood_light"]), (gx, 2.99 + h / 2, z + 0.1), (0.03, h, 0.19))
            z += 0.2
        # 박공 테두리 (바람막이 판)
        for s in (1, -1):
            p = roof_point(s, (EAVE_Z / math.cos(SLOPE)) / 2, 0.02)
            box("wood_dark", (gx * 1.1, p.y, p.z), (0.05, 0.16, EAVE_Z / math.cos(SLOPE)), rot("x", s * SLOPE))


# ── 벽: 뒤 (돌 하부 + 가로 널, 창), 오른쪽 (돌 하부 + 세로 널) ─
def walls():
    # 뒤 돌 하부 0 ~ 0.9
    for i in range(3):
        y0 = 0.12 + i * 0.26
        x = -3.0 + (0.2 if i % 2 else 0.0)
        while x < 3.0 - 0.05:
            L = min(rng.uniform(0.35, 0.6), 3.0 - x)
            box(rng.choice(["stone", "stone_dark", "stone"]), (x + L / 2, y0 + 0.13, -2.52), (L - 0.025, 0.24, 0.22))
            x += L
    if True:
        x = -3.0
        box("stone_dark", (0, 0.92, -2.5), (6.0, 0.05, 0.26))  # 갓돌
    # 위 가로 널 0.95 ~ 2.8 (창: x -2.45 ~ -1.75, y 1.55 ~ 2.2)
    y = 0.95
    while y < 2.79:
        h = 0.19
        for x0, x1 in ((-2.9, 2.9),):
            if 1.5 < y + h / 2 < 2.25:
                segs = ((-2.9, -2.5), (-1.7, 2.9))
            else:
                segs = ((x0, x1),)
            for a, b in segs:
                box(rng.choice(["wood", "wood_light", "wood"]), ((a + b) / 2, y + h / 2, -2.47), (b - a, h - 0.015, 0.035))
        y += h
    # 창틀 + 십자 살
    box("wood_dark", (-2.1, 1.52, -2.45), (0.86, 0.06, 0.08))
    box("wood_dark", (-2.1, 2.26, -2.45), (0.86, 0.06, 0.08))
    box("wood_dark", (-2.52, 1.89, -2.45), (0.06, 0.8, 0.08))
    box("wood_dark", (-1.68, 1.89, -2.45), (0.06, 0.8, 0.08))
    box("wood_dark", (-2.1, 1.89, -2.45), (0.04, 0.72, 0.05))
    box("wood_dark", (-2.1, 1.89, -2.45), (0.8, 0.04, 0.05))
    col("wall_back", (0, 1.4, -2.52), (6.0, 2.8, 0.24))
    # 오른쪽 벽 (x = 3.0): 돌 하부 0 ~ 0.5, 세로 널
    for i in range(2):
        z = -2.4 + (0.2 if i % 2 else 0.0)
        while z < 2.4 - 0.05:
            L = min(rng.uniform(0.35, 0.6), 2.4 - z)
            box(rng.choice(["stone", "stone_dark"]), (3.02, 0.12 + i * 0.22 + 0.11, z + L / 2), (0.22, 0.2, L - 0.025))
            z += L
    z = -2.3
    while z < 2.3:
        box(rng.choice(["wood", "wood_light", "wood", "wood_dark"]), (3.0, 1.66, z + 0.1), (0.035, 2.3, 0.185))
        z += 0.2
    box("wood_dark", (2.98, 1.0, 0), (0.05, 0.08, 4.8))  # 띠장
    box("wood_dark", (2.98, 2.3, 0), (0.05, 0.08, 4.8))
    col("wall_right", (3.02, 1.4, 0), (0.24, 2.8, 4.8))


# ── 화덕 + 후드 + 굴뚝 + 풀무 ─────────────────────────
def forge():
    cx, cz, w, d = 2.33, -1.98, 0.98, 0.78
    for i in range(3):
        y0 = i * 0.25
        x = cx - w / 2 + (0.12 if i % 2 else 0.0)
        while x < cx + w / 2 - 0.05:
            L = min(rng.uniform(0.22, 0.36), cx + w / 2 - x)
            box(rng.choice(["stone", "stone_dark"]), (x + L / 2, y0 + 0.125, cz + d / 2 - 0.05), (L - 0.02, 0.23, 0.12))
            x += L
    box("stone_dark", (cx, 0.36, cz), (w - 0.04, 0.72, d - 0.12))  # 몸통 속
    box("stone_dark", (cx, 0.78, cz), (w + 0.04, 0.08, d + 0.04))  # 윗판
    box("soot", (cx, 0.825, cz + 0.02), (0.56, 0.02, 0.42))
    box("ember", (cx, 0.84, cz + 0.02), (0.4, 0.02, 0.28))
    for _ in range(14):  # 숯 덩어리
        box("soot", (cx + rng.uniform(-0.22, 0.22), 0.86, cz + 0.02 + rng.uniform(-0.16, 0.16)),
            (rng.uniform(0.04, 0.08), 0.04, rng.uniform(0.04, 0.08)), rot("y", rng.uniform(0, 3)))
    # 후드 받침 쇠기둥 + 후드(사각뿔) + 굴뚝
    for dx in (-0.42, 0.42):
        box("iron", (cx + dx, 1.12, cz + 0.32), (0.04, 0.6, 0.04))
    box("iron", (cx, 1.43, cz + 0.32), (0.9, 0.04, 0.04))
    cyl("iron", (cx, 1.95, cz - 0.02), 0.66, 1.0, r2=0.3, seg=4, r=rot("y", math.pi / 4))  # 쇠판 후드
    box("stone", (cx, 3.9, cz - 0.05), (0.46, 3.0, 0.46))
    box("stone_dark", (cx, 5.45, cz - 0.05), (0.56, 0.1, 0.56))
    for i in range(9):  # 굴뚝 돌 줄눈 느낌
        box("stone_dark", (cx, 2.6 + i * 0.32, cz - 0.05), (0.48, 0.04, 0.48))
    col("forge", (cx, 0.42, cz), (w + 0.04, 0.84, d + 0.04))
    col("forge_hood", (cx, 1.95, cz), (1.0, 1.0, 0.8))
    # 풀무 (왼쪽 옆, 윗판 위)
    bx, bz = cx - 0.36, cz - 0.18
    box("wood_dark", (bx, 0.86, bz), (0.36, 0.02, 0.26), rot("x", 0.05))
    box("leather", (bx, 0.92, bz), (0.3, 0.1, 0.22))
    box("wood_dark", (bx, 0.98, bz), (0.36, 0.02, 0.26), rot("x", -0.12))
    box("copper", (bx + 0.22, 0.9, bz + 0.05), (0.14, 0.03, 0.03))


# ── 모루 + 그루터기 + 망치 ────────────────────────────
def anvil():
    ax, az = 2.2, 1.95  # 앞 오른쪽 구석 (선반 견본을 가리지 않게)
    cyl("wood_dark", (ax, 0.27, az), 0.22, 0.5, seg=10)
    cyl("wood_light", (ax, 0.525, az), 0.2, 0.01, seg=10)
    box("iron", (ax, 0.57, az), (0.32, 0.08, 0.22))
    box("iron", (ax, 0.67, az), (0.18, 0.12, 0.13))
    box("iron", (ax + 0.03, 0.78, az), (0.4, 0.1, 0.16))
    cyl("iron", (ax - 0.26, 0.79, az), 0.06, 0.18, r2=0.005, seg=8, r=rot("z", math.pi / 2))
    box("wood", (ax + 0.05, 0.85, az + 0.04), (0.3, 0.025, 0.025), rot("y", 0.4))  # 망치
    box("iron", (ax - 0.08, 0.86, az - 0.02), (0.05, 0.05, 0.11), rot("y", 0.4))
    col("anvil", (ax, 0.42, az), (0.46, 0.84, 0.46))


# ── 세척대 = 담금 물통 + 손 펌프 + 솔 + 양동이 ─────────
def wash():
    cx, cz, w, d = -0.5, -1.9, 1.1, 0.6
    for dx in (-0.4, 0.4):
        box("stone_dark", (cx + dx, 0.12, cz), (0.22, 0.24, d - 0.04))
    box("wood_dark", (cx, 0.27, cz), (w, 0.05, d))
    for s in (-1, 1):
        box(wood_tint(), (cx, 0.56, cz + s * (d / 2 - 0.025)), (w, 0.56, 0.05))
        box(wood_tint(), (cx + s * (w / 2 - 0.025), 0.56, cz), (0.05, 0.56, d - 0.1))
    for dx in (-0.3, 0.3):  # 쇠띠
        box("iron", (cx + dx, 0.56, cz), (0.04, 0.58, d + 0.012))
    box("wood_dark", (cx, 0.85, cz + d / 2 - 0.02), (w + 0.04, 0.03, 0.07))
    box("water", (cx, 0.77, cz), (w - 0.1, 0.02, d - 0.1))
    # 펌프 (뒤)
    px, pz = cx + 0.25, cz - 0.42
    box("iron", (px, 0.6, pz), (0.11, 1.2, 0.11))
    box("iron", (px, 1.2, pz), (0.15, 0.06, 0.15))
    box("iron", (px, 1.02, pz + 0.16), (0.06, 0.06, 0.26))
    box("iron", (px, 0.98, pz + 0.28), (0.07, 0.1, 0.07))
    box("iron", (px - 0.02, 1.3, pz - 0.1), (0.035, 0.035, 0.42), rot("x", -0.5))
    box("wood", (px - 0.02, 1.4, pz - 0.28), (0.05, 0.05, 0.14), rot("x", -0.5))
    col("pump", (px, 0.65, pz), (0.2, 1.3, 0.2))
    # 솔 (가장자리에 걸침)
    box("wood_light", (cx - 0.3, 0.9, cz + 0.27), (0.24, 0.04, 0.07), rot("y", 0.3))
    box("wood_dark", (cx - 0.3, 0.87, cz + 0.27), (0.22, 0.03, 0.06), rot("y", 0.3))
    # 양동이
    bx, bz = -1.33, -2.15
    cyl(wood_tint(), (bx, 0.15, bz), 0.13, 0.3, r2=0.15, seg=12)
    cyl("water", (bx, 0.28, bz), 0.135, 0.01, seg=12)
    for y in (0.07, 0.24):
        cyl("iron", (bx, y, bz), 0.145 + y * 0.06, 0.025, seg=12)


# ── 접착대 = 작업대 + 바이스 + 접착제 단지 + 죔쇠 ─────
def bench():
    cx, cz, w, d = 1.1, -1.9, 1.1, 0.6
    box("wood_dark", (cx, 0.815, cz), (w, 0.07, d))
    box("wood", (cx, 0.77, cz + d / 2 - 0.03), (w - 0.04, 0.05, 0.05))
    for dx in (-0.47, 0.47):
        for dz in (-0.23, 0.23):
            box("wood_dark", (cx + dx, 0.39, cz + dz), (0.08, 0.78, 0.08))
    box("wood", (cx, 0.16, cz), (w - 0.1, 0.03, d - 0.1))
    for dx in (-0.47, 0.47):
        box("wood", (cx + dx, 0.16, cz), (0.06, 0.06, d - 0.1))
    # 아래 선반 위 판자 몇 장
    for i in range(3):
        box(wood_tint(), (cx - 0.2 + i * 0.05, 0.19 + i * 0.025, cz), (0.6, 0.025, 0.12), rot("y", 0.08 * i))
    # 바이스 (앞 오른쪽)
    vx, vz = cx + 0.38, cz + d / 2 + 0.02
    box("iron", (vx, 0.9, vz - 0.06), (0.16, 0.1, 0.12))
    box("iron", (vx, 0.92, vz + 0.04), (0.16, 0.12, 0.04))
    box("iron", (vx, 0.91, vz + 0.1), (0.02, 0.02, 0.16))
    box("iron", (vx, 0.91, vz + 0.17), (0.16, 0.02, 0.02))
    # 접착제 단지 2개 + 붓
    for i, (gx, gz) in enumerate(((cx - 0.38, cz - 0.12), (cx - 0.22, cz - 0.18))):
        cyl("paper" if i == 0 else "copper", (gx, 0.9, gz), 0.055, 0.1, seg=10)
        cyl("soot", (gx, 0.955, gz), 0.045, 0.01, seg=10)
    box("wood_light", (cx - 0.38, 0.99, cz - 0.11), (0.012, 0.16, 0.012), rot("z", 0.25))
    # 죔쇠 (C자) 2개
    for i in range(2):
        gx = cx - 0.02 + i * 0.16
        box("iron", (gx, 0.9, cz + 0.05), (0.02, 0.1, 0.02))
        box("iron", (gx, 0.955, cz + 0.0), (0.02, 0.02, 0.1))
        box("iron", (gx, 0.855, cz + 0.0), (0.02, 0.02, 0.1))
        box("wood", (gx, 0.97, cz - 0.04), (0.03, 0.04, 0.03))
    # 기름 등잔
    cyl("copper", (cx + 0.1, 0.88, cz - 0.2), 0.05, 0.06, r2=0.035, seg=8)
    cyl("lamp", (cx + 0.1, 0.93, cz - 0.2), 0.012, 0.04, seg=6)


# ── 입고함 = 살 상자 + 아이콘 표지판 ──────────────────
def intake():
    cx, cz, w, d, h = -2.1, -1.7, 0.9, 0.7, 0.6
    for dx in (-1, 1):
        for dz in (-1, 1):
            box("wood_dark", (cx + dx * (w / 2 - 0.03), h / 2, cz + dz * (d / 2 - 0.03)), (0.06, h, 0.06))
    box("wood_dark", (cx, 0.03, cz), (w, 0.04, d))
    for i in range(3):
        y = 0.12 + i * 0.18
        for s in (-1, 1):
            box(wood_tint(), (cx, y, cz + s * (d / 2 - 0.01)), (w - 0.06, 0.12, 0.025))
            box(wood_tint(), (cx + s * (w / 2 - 0.01), y, cz), (0.025, 0.12, d - 0.06))
    box("wood_light", (cx, h - 0.02, cz + d / 2 + 0.01), (w, 0.04, 0.04))
    # 표지판: 아래 화살표 (글자 없음)
    sx, sz = cx, -2.3
    box("wood_dark", (sx + 0.3, 0.75, sz), (0.06, 1.5, 0.06))
    box("wood_light", (sx, 1.3, sz + 0.04), (0.5, 0.36, 0.03))
    box("wood_dark", (sx, 1.3, sz + 0.03), (0.54, 0.4, 0.02))
    box("paper", (sx, 1.36, sz + 0.06), (0.06, 0.16, 0.01))
    box("paper", (sx - 0.045, 1.25, sz + 0.06), (0.14, 0.04, 0.01), rot("z", -math.pi / 4))
    box("paper", (sx + 0.045, 1.25, sz + 0.06), (0.14, 0.04, 0.01), rot("z", math.pi / 4))


# ── 선반 (6칸 x 5단, 견본 자리 비움) ──────────────────
def shelf():
    x0, x1 = 2.55, 2.95
    zs = [-1.18 + 0.46 * k for k in range(7)]
    for z in (zs[0], zs[-1]):
        box("wood_dark", ((x0 + x1) / 2, 1.06, z), (x1 - x0, 2.12, 0.05))
    for r in range(6):
        y = 0.205 + r * 0.38
        box("wood", ((x0 + x1) / 2, y, (zs[0] + zs[-1]) / 2), (x1 - x0, 0.03, zs[-1] - zs[0]))
        box("wood_dark", (x0 + 0.01, y - 0.03, (zs[0] + zs[-1]) / 2), (0.03, 0.05, zs[-1] - zs[0]))
    for z in zs[1:-1]:
        for r in range(5):
            box("wood", ((x0 + x1) / 2, 0.22 + r * 0.38 + 0.17, z), (x1 - x0 - 0.02, 0.34, 0.02))
    box("wood_dark", (x1 - 0.01, 1.06, (zs[0] + zs[-1]) / 2), (0.02, 2.12, zs[-1] - zs[0]))
    box("wood_dark", ((x0 + x1) / 2, 0.08, (zs[0] + zs[-1]) / 2), (x1 - x0, 0.16, zs[-1] - zs[0]))


# ── 코르크판 (스킬) ──────────────────────────────────
def board():
    bx, bz = -2.85, 0.7
    for dz in (-0.66, 0.66):
        box("wood_dark", (bx, 0.85, bz + dz), (0.08, 1.7, 0.08))
    box("cork", (bx - 0.02, 1.12, bz), (0.04, 0.9, 1.24))
    for y in (0.65, 1.59):
        box("wood_dark", (bx - 0.03, y, bz), (0.06, 0.05, 1.3))
    for dz in (-0.63, 0.63):
        box("wood_dark", (bx - 0.03, 1.12, bz + dz), (0.06, 0.95, 0.05))
    for s in (-1, 1):  # 작은 지붕
        box("shingle_dk", (bx - 0.02 + s * 0.09, 1.78, bz), (0.22, 0.03, 1.5), rot("z", -s * 0.5))
    for i in range(6):
        cz = bz - 0.38 + (i % 3) * 0.38 + rng.uniform(-0.03, 0.03)
        cy = 0.95 + (i // 3) * 0.36
        box("paper", (bx - 0.045, cy, cz), (0.01, 0.22, 0.18), rot("x", rng.uniform(-0.08, 0.08)))
        box("pin", (bx - 0.055, cy + 0.08, cz), (0.02, 0.025, 0.025))


# ── 공구 걸이 (뒤 벽) ────────────────────────────────
def tool_wall():
    z = -2.42
    box("wood_dark", (0.3, 1.62, z), (2.6, 0.07, 0.04))
    x = -0.95
    for kind in ("tongs", "hammer", "saw", "tongs", "mallet", "shoe", "hammer", "file"):
        if kind == "hammer":
            box("wood", (x, 1.42, z + 0.03), (0.03, 0.34, 0.03))
            box("iron", (x, 1.26, z + 0.03), (0.13, 0.05, 0.05))
        elif kind == "mallet":
            box("wood", (x, 1.42, z + 0.03), (0.03, 0.34, 0.03))
            cyl("wood_light", (x, 1.25, z + 0.04), 0.045, 0.14, seg=8, r=rot("z", math.pi / 2))
        elif kind == "tongs":
            for a in (-0.07, 0.07):
                box("iron", (x + a * 0.6, 1.36, z + 0.03), (0.02, 0.48, 0.015), rot("z", a))
        elif kind == "saw":
            box("iron", (x, 1.38, z + 0.02), (0.1, 0.38, 0.005))
            box("wood", (x, 1.58, z + 0.03), (0.12, 0.06, 0.03))
        elif kind == "shoe":  # 말굽
            box("iron", (x - 0.05, 1.42, z + 0.02), (0.02, 0.12, 0.02))
            box("iron", (x + 0.05, 1.42, z + 0.02), (0.02, 0.12, 0.02))
            box("iron", (x, 1.48, z + 0.02), (0.12, 0.02, 0.02))
        else:  # file
            box("iron", (x, 1.4, z + 0.03), (0.025, 0.3, 0.008))
            box("wood", (x, 1.57, z + 0.03), (0.03, 0.08, 0.03))
        box("iron", (x, 1.6, z + 0.03), (0.015, 0.04, 0.05))  # 고리
        x += 0.32


# ── 랜턴 2개 (보에 매달림) ───────────────────────────
LANTERNS = [(0.0, -0.9), (0.0, 1.3)]


def lanterns():
    for lx, lz in LANTERNS:
        box("iron", (lx, 2.6, lz), (0.015, 0.4, 0.015))
        cyl("iron", (lx, 2.36, lz), 0.11, 0.08, r2=0.03, seg=4, r=rot("y", math.pi / 4))
        box("lamp", (lx, 2.2, lz), (0.11, 0.18, 0.11))
        for dx in (-1, 1):
            for dz in (-1, 1):
                box("iron", (lx + dx * 0.06, 2.2, lz + dz * 0.06), (0.015, 0.2, 0.015))
        box("iron", (lx, 2.1, lz), (0.15, 0.02, 0.15))


# ── 바깥: 장작더미, 물통, 걸린 간판(모루 아이콘) ───────
def outside():
    for stack in range(2):
        z0 = -1.8 + stack * 0.9
        for row, n in enumerate((4, 3, 2)):
            for i in range(n):
                z = z0 + (i - (n - 1) / 2) * 0.19
                cyl(rng.choice(["wood", "wood_light"]), (3.42, 0.1 + row * 0.165, z), 0.09, 0.5, seg=8,
                    r=rot("z", math.pi / 2) @ rot("y", rng.uniform(0, 1)))
    col("woodpile", (3.42, 0.25, -1.35), (0.52, 0.5, 1.7))
    bx, bz = 3.45, 1.75
    cyl(wood_tint(), (bx, 0.36, bz), 0.25, 0.72, seg=12)
    for y in (0.12, 0.6):
        cyl("iron", (bx, y, bz), 0.255, 0.04, seg=12)
    cyl("water", (bx, 0.7, bz), 0.23, 0.01, seg=12)
    col("barrel", (bx, 0.36, bz), (0.52, 0.72, 0.52))
    # 간판: 앞 왼쪽 기둥에서 앞으로 뻗은 쇠 팔, 모루 모양 (글자 없음)
    box("iron", (-2.9, 2.5, 2.75), (0.03, 0.03, 0.7))
    for dz in (2.62, 2.9):
        box("iron", (-2.9, 2.38, dz), (0.01, 0.24, 0.01))
    box("wood_dark", (-2.9, 2.06, 2.76), (0.04, 0.42, 0.5))
    for s in (-1, 1):
        sx = -2.9 + s * 0.025
        box("iron", (sx, 2.14, 2.78), (0.01, 0.06, 0.3))
        box("iron", (sx, 2.06, 2.8), (0.01, 0.1, 0.08))
        box("iron", (sx, 1.98, 2.8), (0.01, 0.05, 0.2))


def build():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    floor(); frame(); roof(); walls(); forge(); anvil(); wash(); bench(); intake(); shelf(); board()
    tool_wall(); lanterns(); outside()
    tris = 0
    for name, bm in BMS.items():
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new("WS_" + name)
        bm.to_mesh(me)
        bm.free()
        mat = bpy.data.materials.new("ws_" + name)
        c, rough, metal, emis = MATS[name]
        mat.use_nodes = True
        p = mat.node_tree.nodes["Principled BSDF"]
        c = tuple(srgb_to_lin(v) for v in c)  # 위 표의 색은 sRGB 값
        p.inputs["Base Color"].default_value = (*c, 1.0)
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        if emis > 0:
            p.inputs["Emission Color"].default_value = (*c, 1.0)
            p.inputs["Emission Strength"].default_value = emis
        me.materials.append(mat)
        ob = bpy.data.objects.new("WS_" + name, me)
        bpy.context.scene.collection.objects.link(ob)
        me.calc_loop_triangles()
        tris += len(me.loop_triangles)
    bpy.ops.export_scene.gltf(filepath=str(OUT / "workshop.glb"), export_format="GLB", export_yup=True,
                              export_apply=True, export_materials="EXPORT")
    meta = {"_note": "작업장 콜리전 상자 (Godot 축, 작업장 로컬). blender/props/workshop.py 가 생성.",
            "lights": {"forge": [2.33, 1.45, -1.6], "lanterns": [[x, 2.2, z] for x, z in LANTERNS]},
            "tris": tris, "boxes": COLS}
    (OUT / "workshop_col.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print("objects:", sorted(o.name for o in bpy.data.objects))
    print("triangles:", tris)


build()
