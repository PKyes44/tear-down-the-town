"""마을 안 식생 (2026-12-18 사용자: "마을 안 나무·잡초가 빈약하고 싼티 난다").

방향 (레퍼런스는 질감 방향만 참고):
- 무릎 높이 마른 풀밭이 빈터를 빽빽하게 덮고 길만 드러난다. 풀은 가는 잎 다발, 끝으로 갈수록 바랜 볏짚색.
- 낮은 풀·높은 풀·이삭·고사리·덤불·들꽃이 섞인다.
- 나무는 층층 가지 + 잎덩어리(작은 잎 수백 장)로 된 활엽수, 처진 가지가 층층이 겹친 가문비나무, 마른 나무.
- 모두 지오메트리 노드 인스턴스로 흩뿌린다 (메모리·렌더 부담 작음). 색은 꼭짓점 색 Col + 인스턴스마다 흔들기.
"""
import math
import random

import bpy
from mathutils import Matrix, Vector


# ---------------------------------------------------------------- 메쉬 누적 (꼭짓점 색)
class VAcc:
    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def poly(self, pts, cols, faces):
        o = len(self.v)
        self.v.extend(pts)
        self.c.extend(cols)
        self.f.extend(tuple(i + o for i in f) for f in faces)

    def mesh(self, name, mat):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        a = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        a.data.foreach_set("color", [x for c in self.c for x in (lin(c) + (1.0,))])
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(mat)
        me.update()
        return me


def lin(c):
    return tuple(max(0.0, x) ** 2.2 for x in c)


def mix(a, b, t):
    return tuple(x * (1 - t) + y * t for x, y in zip(a, b))


# 바랜 폐허 톤 (sRGB)
G_BASE = (0.22, 0.29, 0.13)
G_MID = (0.45, 0.49, 0.24)
G_TIP = (0.80, 0.73, 0.50)      # 볏짚색
G_SHORT = (0.38, 0.47, 0.22)


def blade(acc, r, base, height, width, lean_dir, lean, cols, segs=4):
    """끝이 뾰족한 풀잎 한 장 (휘어짐). cols = (뿌리, 중간, 끝)."""
    side = Vector((-lean_dir.y, lean_dir.x, 0)) * (width / 2)
    pts, cs = [], []
    for k in range(segs + 1):
        t = k / segs
        c = base + Vector((0, 0, height * t)) + lean_dir * (lean * height * t * t)
        w = 1 - t ** 1.4
        pts += [tuple(c - side * w), tuple(c + side * w)]
        col = mix(cols[0], cols[1], min(1, t * 2)) if t < 0.5 else mix(cols[1], cols[2], (t - 0.5) * 2)
        cs += [col, col]
    faces = [(2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2) for k in range(segs)]
    acc.poly(pts, cs, faces)


def grass_clump(seed, tall=True):
    r = random.Random(seed)
    acc = VAcc()
    n = r.randint(26, 36) if tall else r.randint(16, 24)
    for _ in range(n):
        a = r.uniform(0, math.tau)
        d = Vector((math.cos(a), math.sin(a), 0))
        base = d * r.uniform(0, 0.14)
        h = r.uniform(0.45, 0.95) if tall else r.uniform(0.14, 0.34)
        tip = mix(G_TIP, G_MID, r.uniform(0, 0.5)) if tall else mix(G_SHORT, G_TIP, r.uniform(0, 0.35))
        blade(acc, r, base, h, r.uniform(0.012, 0.022), d, r.uniform(0.15, 0.55),
              (G_BASE, G_MID if tall else G_SHORT, tip))
    if tall:  # 이삭 몇 대
        for _ in range(r.randint(1, 4)):
            a = r.uniform(0, math.tau)
            d = Vector((math.cos(a), math.sin(a), 0))
            h = r.uniform(0.7, 1.05)
            blade(acc, r, d * 0.03, h, 0.008, d, 0.12, (G_BASE, G_MID, G_TIP), 3)
            top = d * 0.03 + Vector((0, 0, h)) + d * 0.12 * h
            for k in range(6):  # 낟알
                z = -0.03 * k
                p = top + Vector((r.uniform(-0.01, 0.01), r.uniform(-0.01, 0.01), z))
                s = 0.016
                acc.poly([tuple(p + Vector((-s, 0, 0))), tuple(p + Vector((s, 0, 0))), tuple(p + Vector((0, 0, 3 * s)))],
                         [(0.78, 0.68, 0.45)] * 3, [(0, 1, 2)])
                acc.poly([tuple(p + Vector((0, -s, 0))), tuple(p + Vector((0, s, 0))), tuple(p + Vector((0, 0, 3 * s)))],
                         [(0.82, 0.72, 0.48)] * 3, [(0, 1, 2)])
    return acc


def fern(seed):
    r = random.Random(seed)
    acc = VAcc()
    for _ in range(r.randint(6, 9)):
        a = r.uniform(0, math.tau)
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        L = r.uniform(0.45, 0.75)
        rise = r.uniform(0.6, 1.0)
        prev = None
        for k in range(10):
            t = k / 9
            c = d * (L * t) + Vector((0, 0, L * rise * (t - t * t * 1.15)))
            if prev is not None:
                leaf = 0.11 * (1 - t) + 0.02
                col = mix((0.20, 0.33, 0.12), (0.52, 0.55, 0.25), t)
                for sgn in (-1, 1):
                    tip = c + side * sgn * leaf - d * 0.02 + Vector((0, 0, -0.02))
                    acc.poly([tuple(prev), tuple(c), tuple(tip)], [col, col, mix(col, (0.6, 0.6, 0.3), 0.3)], [(0, 1, 2)])
            prev = c
    return acc


def flower_patch(seed):
    r = random.Random(seed)
    acc = VAcc()
    petal = r.choice([(0.86, 0.84, 0.78), (0.88, 0.76, 0.35), (0.66, 0.56, 0.72), (0.80, 0.52, 0.45)])
    for _ in range(r.randint(4, 8)):
        a = r.uniform(0, math.tau)
        d = Vector((math.cos(a), math.sin(a), 0))
        h = r.uniform(0.25, 0.55)
        blade(acc, r, d * r.uniform(0, 0.12), h, 0.008, d, 0.1, (G_BASE, G_SHORT, G_SHORT), 3)
        top = d * 0.1 * h + Vector((0, 0, h))
        s = r.uniform(0.025, 0.04)
        ring = [tuple(top + Vector((math.cos(k / 5 * math.tau) * s, math.sin(k / 5 * math.tau) * s, 0.005))) for k in range(5)]
        acc.poly(ring + [tuple(top + Vector((0, 0, 0.012)))], [petal] * 5 + [(0.85, 0.7, 0.2)],
                 [(k, (k + 1) % 5, 5) for k in range(5)])
    g = grass_clump(seed + 1, tall=False)
    acc.poly(g.v, g.c, g.f)
    return acc


def leaf_cluster(acc, r, center, radii, n, col_in, col_out, leaf=0.16):
    """잎덩어리: 타원체 껍질 근처에 작은 마름모 잎 n 장. 바깥쪽이 밝다."""
    for _ in range(n):
        u = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        depth = r.uniform(0.55, 1.0) ** 0.5
        p = Vector(center) + Vector((u.x * radii[0], u.y * radii[1], u.z * radii[2])) * depth
        nrm = (u + Vector((r.uniform(-.5, .5), r.uniform(-.5, .5), r.uniform(0, .6)))).normalized()
        t1 = nrm.orthogonal().normalized()
        t1.rotate(Matrix.Rotation(r.uniform(0, math.tau), 3, nrm))
        t2 = nrm.cross(t1)
        s = leaf * r.uniform(0.7, 1.3)
        lit = mix(col_in, col_out, depth * 0.6 + 0.4 * max(0, u.z))
        lit = tuple(c * r.uniform(0.9, 1.08) for c in lit)
        pts = [p - t1 * s, p - t2 * s * 0.45, p + t1 * s, p + t2 * s * 0.45]
        acc.poly([tuple(q) for q in pts], [lit] * 4, [(0, 1, 2, 3)])


def limb(acc, a, b, r0, r1, col, sides=7):
    a, b = Vector(a), Vector(b)
    d = (b - a).normalized()
    t1 = d.orthogonal().normalized()
    t2 = d.cross(t1)
    pts, cs = [], []
    for end, rad in ((a, r0), (b, r1)):
        for k in range(sides):
            ang = k / sides * math.tau
            pts.append(tuple(end + (t1 * math.cos(ang) + t2 * math.sin(ang)) * rad))
            cs.append(col)
    faces = [(k, (k + 1) % sides, sides + (k + 1) % sides, sides + k) for k in range(sides)]
    acc.poly(pts, cs, faces)


BARK = (0.33, 0.28, 0.23)


def broadleaf(seed, autumn=0.3):
    r = random.Random(seed)
    acc = VAcc()
    h = r.uniform(6.5, 9.5)
    lean = Vector((r.uniform(-.4, .4), r.uniform(-.4, .4), 0))
    p0 = Vector((0, 0, -0.2))
    pts = [p0]
    for k in range(1, 5):
        t = k / 4
        pts.append(Vector((0, 0, h * 0.62 * t)) + lean * t * t + Vector((r.uniform(-.15, .15), r.uniform(-.15, .15), 0)))
    for k in range(4):
        limb(acc, pts[k], pts[k + 1], 0.28 * (1 - k * 0.2), 0.28 * (1 - (k + 1) * 0.2), BARK)
    fall = r.choice([(0.70, 0.48, 0.18), (0.66, 0.36, 0.16), (0.72, 0.60, 0.24), (0.55, 0.30, 0.18)])
    green = mix((0.30, 0.40, 0.18), fall, autumn * r.uniform(0.6, 1.0) if autumn > 0.5 else autumn * r.random())
    dark = tuple(c * 0.55 for c in green)
    bright = mix(green, (0.75, 0.72, 0.42), 0.3)
    tips = []
    for _ in range(r.randint(4, 6)):
        k = r.randint(2, 4)
        a = r.uniform(0, math.tau)
        out = Vector((math.cos(a), math.sin(a), r.uniform(0.5, 1.1))).normalized()
        L = r.uniform(1.4, 2.6)
        e = pts[k] + out * L
        limb(acc, pts[k], e, 0.1, 0.04, BARK)
        tips.append(e)
    tips.append(pts[-1] + Vector((0, 0, 0.6)))
    for e in tips:
        rad = r.uniform(1.1, 1.8)
        leaf_cluster(acc, r, e, (rad, rad, rad * 0.75), 750, dark, bright, 0.2)
    return acc


def spruce(seed):
    r = random.Random(seed)
    acc = VAcc()
    h = r.uniform(9.0, 14.0)
    limb(acc, (0, 0, -0.2), (0, 0, h), 0.22, 0.03, BARK, 6)
    needle_dark = (0.13, 0.20, 0.12)
    needle = (0.24, 0.33, 0.18)
    z = 1.0
    while z < h - 0.3:
        t = (z - 1.0) / (h - 1.0)
        L = (1 - t) * 2.6 + 0.35
        n = 9 if t < 0.8 else 6
        off = r.uniform(0, math.tau)
        for k in range(n):
            a = off + k / n * math.tau + r.uniform(-.2, .2)
            d = Vector((math.cos(a), math.sin(a), 0))
            side = Vector((-d.y, d.x, 0))
            prev = Vector((0, 0, z))
            for s in range(1, 6):
                u = s / 5
                c = Vector((0, 0, z)) + d * (L * u) + Vector((0, 0, -0.35 * L * u * u + 0.1 * u))
                wdt = 0.6 * L * (1 - u * 0.7) * 0.5
                col = mix(needle_dark, needle, u)
                for sg in (-1, 1):
                    tip = c + side * sg * wdt + Vector((0, 0, -0.12))
                    acc.poly([tuple(prev), tuple(c), tuple(tip)], [mix(needle_dark, col, .5), col, col], [(0, 1, 2)])
                prev = c
        z += r.uniform(0.24, 0.34)
    # 꼭대기 순
    acc.poly([(0.05, 0, h - 0.4), (-0.05, 0, h - 0.4), (0, 0, h + 0.4)], [needle] * 3, [(0, 1, 2)])
    return acc


def dead_tree(seed):
    r = random.Random(seed)
    acc = VAcc()
    col = (0.40, 0.36, 0.32)

    def grow(a, d, L, rad, depth):
        b = a + d * L
        limb(acc, a, b, rad, rad * 0.6, col, 6 if depth < 2 else 4)
        if depth >= 3:
            return
        for _ in range(r.randint(2, 3)):
            nd = (d + Vector((r.uniform(-.8, .8), r.uniform(-.8, .8), r.uniform(-.1, .5)))).normalized()
            grow(b, nd, L * r.uniform(0.5, 0.7), rad * 0.55, depth + 1)

    grow(Vector((0, 0, -0.2)), Vector((r.uniform(-.1, .1), r.uniform(-.1, .1), 1)).normalized(), r.uniform(2.5, 3.5), 0.22, 0)
    return acc


def bush(seed):
    r = random.Random(seed)
    acc = VAcc()
    green = mix((0.28, 0.38, 0.17), (0.50, 0.46, 0.22), r.random() * 0.6)
    for _ in range(r.randint(2, 4)):
        c = (r.uniform(-.4, .4), r.uniform(-.4, .4), r.uniform(0.3, 0.6))
        rad = r.uniform(0.45, 0.8)
        leaf_cluster(acc, r, c, (rad, rad, rad * 0.8), 260, tuple(x * 0.5 for x in green), mix(green, G_TIP, 0.2), 0.11)
    return acc


# ---------------------------------------------------------------- 재질
def veg_material(name="veg"):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links
    out = nt.nodes["Material Output"]
    bsdf = nt.nodes["Principled BSDF"]
    at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "Col"
    oi = nt.nodes.new("ShaderNodeObjectInfo")
    hsv = nt.nodes.new("ShaderNodeHueSaturation")
    L.new(at.outputs["Color"], hsv.inputs["Color"])
    hr = nt.nodes.new("ShaderNodeMapRange"); hr.inputs["To Min"].default_value = 0.47; hr.inputs["To Max"].default_value = 0.53
    vr = nt.nodes.new("ShaderNodeMapRange"); vr.inputs["To Min"].default_value = 0.82; vr.inputs["To Max"].default_value = 1.12
    L.new(oi.outputs["Random"], hr.inputs["Value"]); L.new(hr.outputs[0], hsv.inputs["Hue"])
    L.new(oi.outputs["Random"], vr.inputs["Value"]); L.new(vr.outputs[0], hsv.inputs["Value"])
    L.new(hsv.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.75
    bsdf.inputs["Specular IOR Level"].default_value = 0.2
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    L.new(hsv.outputs["Color"], tr.inputs["Color"])
    mx = nt.nodes.new("ShaderNodeMixShader"); mx.inputs["Fac"].default_value = 0.3
    L.new(bsdf.outputs[0], mx.inputs[1]); L.new(tr.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"])
    return m


# ---------------------------------------------------------------- 흩뿌리기 (지오메트리 노드)
def template_collection(name, meshes):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    for i, me in enumerate(meshes):
        ob = bpy.data.objects.new(f"{name}_{i}", me)
        col.objects.link(ob)
    col.hide_render = True
    col.hide_viewport = True
    return col


def scatter(name, terrain_ob, attr, density, templates, scale=(0.8, 1.2), seed=0, coll=None):
    ng = bpy.data.node_groups.new(name, "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N = ng.nodes
    Lk = ng.links
    gout = N.new("NodeGroupOutput")
    oi = N.new("GeometryNodeObjectInfo")
    oi.transform_space = "RELATIVE"
    oi.inputs["Object"].default_value = terrain_ob
    na = N.new("GeometryNodeInputNamedAttribute"); na.data_type = "FLOAT"; na.inputs["Name"].default_value = attr
    mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = density
    Lk.new(na.outputs["Attribute"], mul.inputs[0])
    dist = N.new("GeometryNodeDistributePointsOnFaces"); dist.distribute_method = "RANDOM"
    dist.inputs["Seed"].default_value = seed
    Lk.new(oi.outputs["Geometry"], dist.inputs["Mesh"])
    Lk.new(mul.outputs[0], dist.inputs["Density"])
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = templates
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    iop = N.new("GeometryNodeInstanceOnPoints")
    Lk.new(dist.outputs["Points"], iop.inputs["Points"])
    Lk.new(ci.outputs[0], iop.inputs["Instance"])
    iop.inputs["Pick Instance"].default_value = True
    ri = N.new("FunctionNodeRandomValue"); ri.data_type = "INT"
    ri.inputs["Min"].default_value = 0
    ri.inputs["Max"].default_value = len(templates.objects) - 1
    ri.inputs["Seed"].default_value = seed + 11
    Lk.new(ri.outputs["Value"], iop.inputs["Instance Index"])
    rr = N.new("FunctionNodeRandomValue"); rr.data_type = "FLOAT_VECTOR"
    rr.inputs["Min"].default_value = (-0.08, -0.08, 0)
    rr.inputs["Max"].default_value = (0.08, 0.08, math.tau)
    rr.inputs["Seed"].default_value = seed + 22
    Lk.new(rr.outputs["Value"], iop.inputs["Rotation"])
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
    rs.inputs["Min"].default_value = scale[0]
    rs.inputs["Max"].default_value = scale[1]
    rs.inputs["Seed"].default_value = seed + 33
    Lk.new(rs.outputs["Value"], iop.inputs["Scale"])
    Lk.new(iop.outputs["Instances"], gout.inputs[0])
    me = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name, me)
    (coll or bpy.context.scene.collection).objects.link(ob)
    mod = ob.modifiers.new(name, "NODES")
    mod.node_group = ng
    return ob
