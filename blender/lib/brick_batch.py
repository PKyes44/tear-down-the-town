"""블록 수만 개를 실제 brick_lib 메쉬로 한 오브젝트에 합쳐 그리기 (프리뷰·룩데브용, numpy).

BrickBatch.add(sx_cells, sy_cells, matrix4x4, rgb, rand) — 칸 크기가 기본 9종에 맞으면 실제
베벨 메쉬, 아니면 베벨 상자. 꼭짓점 노멀(면적 가중)을 그대로 옮겨 둥근 모서리 음영을 유지한다.
면 속성: Col(색, linear), rand(블록마다 0..1) → look.py 재질이 읽는다.
"""
from __future__ import annotations

import bmesh
import bpy
import numpy as np

import brick_lib
from grid import GRID_LAYER_M, GRID_X_M

KIND_BY_SIZE = {(1, 1): "1x1", (1, 2): "1x2", (1, 3): "1x3", (1, 4): "1x4", (1, 6): "1x6",
                (2, 2): "2x2", (2, 3): "2x3", (2, 4): "2x4", (2, 6): "2x6"}
_TMPL = {}


def _template(key):
    """key = 종류 이름 또는 ('box', sx, sy, sz). 반환: (verts Nx3 중심 원점, faces 목록, loop normals Lx3)."""
    if key in _TMPL:
        return _TMPL[key]
    if isinstance(key, str):
        me = brick_lib.make_mesh(f"tmpl_{key}", brick_lib.build_bmesh(key))
    else:
        _, sx, sy, sz = key
        bm = bmesh.new()
        brick_lib._box(bm, -sx / 2, -sy / 2, -sz / 2, sx / 2, sy / 2, sz / 2)
        brick_lib._bevel(bm, min(brick_lib.BEVEL, sx * 0.25, sy * 0.25, sz * 0.25), 2)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = brick_lib.make_mesh(f"tmpl_box", bm)
    v = np.array([vv.co[:] for vv in me.vertices], dtype=np.float32)
    if isinstance(key, str):
        v -= (v.min(0) + v.max(0)) / 2          # 원점 = 블록 중심
    faces = [tuple(p.vertices) for p in me.polygons]
    ln = np.array([n.vector[:] for n in me.corner_normals], dtype=np.float32)
    _TMPL[key] = (v, faces, ln)
    bpy.data.meshes.remove(me)
    return _TMPL[key]


class BrickBatch:
    def __init__(self):
        self.items = {}   # key -> list of (mat 4x4, rgb linear, rand, rot90)

    def add(self, w, d, mat4, rgb_lin, rand, h_layers=1.0, size_m=None):
        """w, d = 칸 (x, y 방향). mat4 = 블록 중심의 월드 변환 (numpy 4x4)."""
        key, rot = None, False
        if abs(h_layers - 1.0) < 1e-6 and size_m is None:
            if (w, d) in KIND_BY_SIZE:
                key = KIND_BY_SIZE[(w, d)]
            elif (d, w) in KIND_BY_SIZE:
                key, rot = KIND_BY_SIZE[(d, w)], True
        if key is None:
            sx, sy, sz = size_m or (w * GRID_X_M - 0.002, d * GRID_X_M - 0.002, h_layers * GRID_LAYER_M - 0.002)
            key = ("box", round(sx, 3), round(sy, 3), round(sz, 3))
        self.items.setdefault(key, []).append((mat4, rgb_lin, rand, rot))

    def add_kind(self, kind, mat4, rgb_lin, rand):
        """종류 이름 그대로 (경사·아치·기둥 포함). mat4 = 차지한 칸 상자 중심 + 회전."""
        self.items.setdefault(kind, []).append((mat4, rgb_lin, rand, False))

    def count(self):
        return sum(len(v) for v in self.items.values())

    def build(self, name, material, coll):
        V, LN, LV, LS, FC, FR = [], [], [], [], [], []
        voff = loff = 0
        R90 = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], dtype=np.float32)
        for key, lst in self.items.items():
            tv, tf, tln = _template(key)
            flen = np.array([len(f) for f in tf])
            fidx = np.concatenate([np.array(f) for f in tf])
            n = len(lst)
            M = np.stack([m for m, _, _, _ in lst]).astype(np.float32)       # n x 4 x 4
            rot = np.array([r for *_, r in lst])
            base = np.where(rot[:, None, None], R90[None], np.eye(3, dtype=np.float32)[None])
            Rm = M[:, :3, :3] @ base                                          # n x 3 x 3
            verts = np.einsum("nij,vj->nvi", Rm, tv) + M[:, None, :3, 3]
            V.append(verts.reshape(-1, 3))
            # 노멀: 회전만 (균일 스케일 가정)
            nrm = np.einsum("nij,lj->nli", Rm, tln)
            LN.append(nrm.reshape(-1, 3))
            nv = len(tv)
            LV.append((fidx[None, :] + (np.arange(n)[:, None] * nv + voff)).reshape(-1))
            starts = np.concatenate([[0], np.cumsum(flen)[:-1]])
            LS.append((starts[None, :] + (np.arange(n)[:, None] * len(fidx) + loff)).reshape(-1))
            cols = np.array([c for _, c, _, _ in lst], dtype=np.float32)
            FC.append(np.repeat(cols, len(tf), axis=0))
            FR.append(np.repeat(np.array([r for _, _, r, _ in lst], dtype=np.float32), len(tf)))
            voff += n * nv
            loff += n * len(fidx)
        V = np.concatenate(V); LV = np.concatenate(LV); LS = np.concatenate(LS)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(V))
        me.vertices.foreach_set("co", V.ravel())
        me.loops.add(len(LV))
        me.loops.foreach_set("vertex_index", LV.astype(np.int32))
        me.polygons.add(len(LS))
        me.polygons.foreach_set("loop_start", LS.astype(np.int32))
        me.update(calc_edges=True)
        me.polygons.foreach_set("use_smooth", np.ones(len(LS), dtype=bool))
        ln = np.concatenate(LN)
        try:
            me.normals_split_custom_set(ln)
        except Exception:
            me.normals_split_custom_set(ln.tolist())
        fc = np.concatenate(FC)
        ca = me.color_attributes.new("Col", "FLOAT_COLOR", "FACE")
        ca.data.foreach_set("color", np.hstack([fc, np.ones((len(fc), 1), np.float32)]).ravel())
        ra = me.attributes.new("rand", "FLOAT", "FACE")
        ra.data.foreach_set("value", np.concatenate(FR))
        me.materials.append(material)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        return ob
