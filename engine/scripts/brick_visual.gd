class_name BrickVisual
## 블록 1개를 건물과 같은 셰이더·색·무늬로 그리는 노드 (든 블록, 날아가는 블록, 떨어지는 블록).
## MultiMesh 인스턴스 1개짜리라 셰이더 입력(인스턴스 색·custom)이 건물과 똑같다.


static func vis_of(b: Dictionary) -> Array:
	## 블록 dict 의 "_vis" (뽑을 때 BrickField.visual_data 로 붙임). 없으면 상태로 만든다
	if b.has("_vis"):
		return b["_vis"]
	var col := Bricks.palette_color(b["color"])
	col.a = Bricks.seed_of("loose", int(b.get("id", 0)))
	var cond: String = b.get("condition", "ok")
	var dirt: float = {"dirty": 1.0, "broken": 1.0, "cracked": 0.7}.get(cond, 0.45)
	return [col, Color(dirt, 1.0 if cond in ["cracked", "broken"] else 0.0, 0.0, 0.0)]


static func make(b: Dictionary, shadows := true) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.use_custom_data = true
	mm.mesh = BrickMeshes.get_mesh(b["type"])
	mm.instance_count = 1
	var v := vis_of(b)
	mm.set_instance_transform(0, Transform3D())
	mm.set_instance_color(0, v[0])
	mm.set_instance_custom_data(0, v[1])
	var mmi := MultiMeshInstance3D.new()
	mmi.multimesh = mm
	mmi.material_override = BrickField.shared_material()
	if not shadows:
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return mmi


static func set_crack(b: Dictionary, on: bool) -> void:
	## 금 간 상태를 셰이더 입력에 반영 (통제 붕괴 손상)
	var v := vis_of(b).duplicate()
	var c: Color = v[1]
	c.g = 1.0 if on else 0.0
	c.r = maxf(c.r, 0.7) if on else c.r
	v[1] = c
	b["_vis"] = v
