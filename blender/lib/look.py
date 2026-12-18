"""블록 재질 룩 (Cycles 프리뷰용). 2026-12-18 사용자: "블록 개별 질감이 고급지지 못하다".

방향 (레퍼런스는 질감 방향만 참고):
- 부드러운 매트 칠 (거칠기 0.55~0.65, 은은한 sheen) — 반사 번들거림 없음
- 블록마다 명도·색조·채도가 살짝 다름 (rand 면 속성)
- 표면: 큰 얼룩 + 아주 옅은 붓결 (콘트라스트 ±3% 이하, 나이테 무늬 없음)
- 모서리: 둥근 베벨 + 닳은 모서리가 살짝 밝아짐 (Bevel 노멀 vs 면 노멀 차이)
- 틈: AO 로 블록 사이가 은은히 어두워짐
- ruin > 0: 채도↓, 때(아래쪽 어둡게), 윗면 이끼 얼룩
색은 메쉬 속성 Col(linear)·rand 를 읽는다 (brick_batch.py).
"""
import bpy


def _n(nt, t, **kw):
    n = nt.nodes.new(t)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def brick_material(name="brick_premium", ruin=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    L = nt.links
    bsdf = nt.nodes["Principled BSDF"]
    col = _n(nt, "ShaderNodeAttribute", attribute_name="Col")
    rnd = _n(nt, "ShaderNodeAttribute", attribute_name="rand")
    geo = _n(nt, "ShaderNodeNewGeometry")

    # 블록마다 색 흔들기
    hsv = _n(nt, "ShaderNodeHueSaturation")
    L.new(col.outputs["Color"], hsv.inputs["Color"])
    h = _n(nt, "ShaderNodeMapRange"); h.inputs["To Min"].default_value = 0.485; h.inputs["To Max"].default_value = 0.515
    s = _n(nt, "ShaderNodeMapRange"); s.inputs["To Min"].default_value = 0.92 - 0.3 * ruin; s.inputs["To Max"].default_value = 1.06 - 0.3 * ruin
    v = _n(nt, "ShaderNodeMapRange"); v.inputs["To Min"].default_value = 0.93; v.inputs["To Max"].default_value = 1.05
    for mr, out in ((h, "Hue"), (s, "Saturation"), (v, "Value")):
        L.new(rnd.outputs["Fac"], mr.inputs["Value"])
        L.new(mr.outputs[0], hsv.inputs[out])
    c = hsv.outputs["Color"]

    # 표면 얼룩 + 붓결
    big = _n(nt, "ShaderNodeTexNoise"); big.inputs["Scale"].default_value = 5.0; big.inputs["Detail"].default_value = 3.0
    fine = _n(nt, "ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 60.0; fine.inputs["Detail"].default_value = 2.0
    fine.inputs["Roughness"].default_value = 0.4
    off = _n(nt, "ShaderNodeVectorMath", operation="MULTIPLY_ADD")
    off.inputs[1].default_value = (11.0, 7.0, 5.0)
    L.new(geo.outputs["Position"], off.inputs[0])
    off.inputs[1].default_value = (1.0, 1.0, 1.0)
    rv = _n(nt, "ShaderNodeCombineXYZ")
    L.new(rnd.outputs["Fac"], rv.inputs["X"]); L.new(rnd.outputs["Fac"], rv.inputs["Y"]); L.new(rnd.outputs["Fac"], rv.inputs["Z"])
    rs = _n(nt, "ShaderNodeVectorMath", operation="SCALE"); rs.inputs["Scale"].default_value = 17.0
    L.new(rv.outputs[0], rs.inputs[0]); L.new(rs.outputs[0], off.inputs[2])
    L.new(off.outputs[0], big.inputs["Vector"])
    st = _n(nt, "ShaderNodeVectorMath", operation="MULTIPLY"); st.inputs[1].default_value = (0.25, 0.25, 3.0)
    L.new(off.outputs[0], st.inputs[0]); L.new(st.outputs[0], fine.inputs["Vector"])
    mb = _n(nt, "ShaderNodeMapRange"); mb.inputs["To Min"].default_value = 0.95 - 0.08 * ruin; mb.inputs["To Max"].default_value = 1.04
    L.new(big.outputs["Fac"], mb.inputs["Value"])
    mf = _n(nt, "ShaderNodeMapRange"); mf.inputs["To Min"].default_value = 0.94; mf.inputs["To Max"].default_value = 1.04
    L.new(fine.outputs["Fac"], mf.inputs["Value"])
    k = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L.new(mb.outputs[0], k.inputs[0]); L.new(mf.outputs[0], k.inputs[1])
    cm = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L.new(c, cm.inputs[0]); L.new(k.outputs[0], cm.inputs["Scale"])
    c = cm.outputs[0]

    # 닳은 모서리: 둥근 노멀과 면 노멀 차이
    bev = _n(nt, "ShaderNodeBevel"); bev.samples = 6; bev.inputs["Radius"].default_value = 0.016
    dot = _n(nt, "ShaderNodeVectorMath", operation="DOT_PRODUCT")
    L.new(bev.outputs["Normal"], dot.inputs[0]); L.new(geo.outputs["True Normal"], dot.inputs[1])
    edge = _n(nt, "ShaderNodeMapRange"); edge.inputs["From Min"].default_value = 0.999; edge.inputs["From Max"].default_value = 0.96
    L.new(dot.outputs["Value"], edge.inputs["Value"])
    patch = _n(nt, "ShaderNodeTexNoise"); patch.inputs["Scale"].default_value = 18.0
    L.new(off.outputs[0], patch.inputs["Vector"])
    pm = _n(nt, "ShaderNodeMapRange"); pm.inputs["From Min"].default_value = 0.35; pm.inputs["From Max"].default_value = 0.55
    L.new(patch.outputs["Fac"], pm.inputs["Value"])
    wear = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
    L.new(edge.outputs[0], wear.inputs[0]); L.new(pm.outputs[0], wear.inputs[1])
    wmax = _n(nt, "ShaderNodeMath", operation="MULTIPLY"); wmax.inputs[1].default_value = 0.4 + 0.35 * ruin
    L.new(wear.outputs[0], wmax.inputs[0])
    light = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="SCREEN")
    light.inputs["B"].default_value = (0.75, 0.70, 0.62, 1)
    L.new(wmax.outputs[0], light.inputs["Factor"]); L.new(c, light.inputs["A"])
    c = light.outputs["Result"]

    if ruin > 0:
        # 아래쪽 때: 블록 높이 안에서가 아니라 월드 높이 0~1.2 m 아래가 더 더럽다
        sep = _n(nt, "ShaderNodeSeparateXYZ"); L.new(geo.outputs["Position"], sep.inputs[0])
        g = _n(nt, "ShaderNodeMapRange"); g.inputs["From Min"].default_value = 1.2; g.inputs["From Max"].default_value = 0.0
        g.inputs["To Max"].default_value = 0.55 * ruin
        L.new(sep.outputs["Z"], g.inputs["Value"])
        dirt = _n(nt, "ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        dirt.inputs["B"].default_value = (0.45, 0.40, 0.33, 1)
        L.new(g.outputs[0], dirt.inputs["Factor"]); L.new(c, dirt.inputs["A"])
        c = dirt.outputs["Result"]
        # 윗면 이끼 얼룩
        nz = _n(nt, "ShaderNodeSeparateXYZ"); L.new(geo.outputs["Normal"], nz.inputs[0])
        up = _n(nt, "ShaderNodeMapRange"); up.inputs["From Min"].default_value = 0.35; up.inputs["From Max"].default_value = 0.95
        L.new(nz.outputs["Z"], up.inputs["Value"])
        mn = _n(nt, "ShaderNodeTexNoise"); mn.inputs["Scale"].default_value = 3.0; mn.inputs["Detail"].default_value = 5.0
        L.new(off.outputs[0], mn.inputs["Vector"])
        mm = _n(nt, "ShaderNodeMapRange"); mm.inputs["From Min"].default_value = 0.48; mm.inputs["From Max"].default_value = 0.62
        L.new(mn.outputs["Fac"], mm.inputs["Value"])
        moss = _n(nt, "ShaderNodeMath", operation="MULTIPLY")
        L.new(up.outputs[0], moss.inputs[0]); L.new(mm.outputs[0], moss.inputs[1])
        mk = _n(nt, "ShaderNodeMath", operation="MULTIPLY"); mk.inputs[1].default_value = 0.85 * ruin
        L.new(moss.outputs[0], mk.inputs[0])
        mx = _n(nt, "ShaderNodeMix", data_type="RGBA")
        mx.inputs["B"].default_value = (0.10, 0.16, 0.04, 1)
        L.new(mk.outputs[0], mx.inputs["Factor"]); L.new(c, mx.inputs["A"])
        c = mx.outputs["Result"]

    # 틈 AO
    ao = _n(nt, "ShaderNodeAmbientOcclusion", samples=8); ao.inputs["Distance"].default_value = 0.06
    am = _n(nt, "ShaderNodeMapRange"); am.inputs["To Min"].default_value = 0.72; am.inputs["To Max"].default_value = 1.0
    L.new(ao.outputs["AO"], am.inputs["Value"])
    aom = _n(nt, "ShaderNodeVectorMath", operation="SCALE")
    L.new(c, aom.inputs[0]); L.new(am.outputs[0], aom.inputs["Scale"])
    L.new(aom.outputs[0], bsdf.inputs["Base Color"])

    # 거칠기·노멀
    rr = _n(nt, "ShaderNodeMapRange"); rr.inputs["To Min"].default_value = 0.55; rr.inputs["To Max"].default_value = 0.68 + 0.1 * ruin
    L.new(big.outputs["Fac"], rr.inputs["Value"]); L.new(rr.outputs[0], bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.28
    if "Sheen Weight" in bsdf.inputs:
        bsdf.inputs["Sheen Weight"].default_value = 0.18
        bsdf.inputs["Sheen Roughness"].default_value = 0.5
    if "Subsurface Weight" in bsdf.inputs:
        bsdf.inputs["Subsurface Weight"].default_value = 0.04
        bsdf.inputs["Subsurface Radius"].default_value = (0.02, 0.012, 0.008)
        bsdf.inputs["Subsurface Scale"].default_value = 0.03
    bump = _n(nt, "ShaderNodeBump"); bump.inputs["Strength"].default_value = 0.15; bump.inputs["Distance"].default_value = 0.001
    L.new(fine.outputs["Fac"], bump.inputs["Height"])
    L.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return m
