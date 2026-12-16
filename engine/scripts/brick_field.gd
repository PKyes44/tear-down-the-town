class_name BrickField
extends Node3D
## 블록 묶음 하나(부지 폐허, 잔해 더미 등)를 그린다.
## - 블록 종류마다 MultiMeshInstance3D 1개 (블록마다 노드를 만들지 않는다. CLAUDE.md 11장)
## - 인스턴스 색 = 팔레트 색, 인스턴스 커스텀 = (더러움, 금, 이끼, 채도 낮춤) → brick.gdshader
## - 콜리전 = PhysicsServer 정적 바디 1개에 블록마다 박스 1개. 셰이프 번호 → 블록 id

const BRICK_SHADER := preload("res://shaders/brick.gdshader")

## 바디 RID → BrickField (조준 레이캐스트 결과를 필드로 되돌릴 때 쓴다)
static var by_body := {}

var field_id := ""
var blocks := {}          ## id -> Dictionary (old.json 항목 그대로)
var _mmi := {}            ## type -> MultiMeshInstance3D
var _slot := {}           ## id -> [type, instance index]
var _xf := {}             ## id -> 인스턴스 변환 (필드 로컬). RenderingServer 에서 되읽지 않으려고 따로 둔다
var _body := RID()
var _shape_block: Array[int] = []   ## 셰이프 번호 -> 블록 id
var _box_shapes := {}     ## half extents -> shape RID
static var material: ShaderMaterial


static func shared_material() -> ShaderMaterial:
	if material == null:
		material = ShaderMaterial.new()
		material.shader = BRICK_SHADER
		material.set_shader_parameter("dirt_color", Bricks.DIRT_SRGB)
		material.set_shader_parameter("moss_color", Bricks.MOSS_SRGB)
	return material


func build(id: String, list: Array, aged: bool) -> void:
	## 트리에 들어간 뒤 호출한다 (물리 공간이 필요).
	field_id = id
	var by_type := {}
	var max_layer := 0
	for b in list:
		var bid := int(b["id"])
		blocks[bid] = b
		by_type.get_or_add(b["type"], []).append(b)
		max_layer = maxi(max_layer, int(b["pos"][2]))
	for type in by_type:
		var arr: Array = by_type[type]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = true
		mm.mesh = BrickMeshes.get_mesh(type)
		mm.instance_count = arr.size()
		for i in arr.size():
			var b: Dictionary = arr[i]
			var pos := _pos(b)
			var xf := Bricks.instance_transform(type, pos, int(b["rot"]))
			mm.set_instance_transform(i, xf)
			_xf[int(b["id"])] = xf
			mm.set_instance_color(i, Bricks.palette_color(b["color"]))
			mm.set_instance_custom_data(i, _aging(b, pos, max_layer, aged))
			_slot[int(b["id"])] = [type, i]
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "mm_" + type
		mmi.multimesh = mm
		mmi.material_override = shared_material()
		add_child(mmi)
		_mmi[type] = mmi
	_build_collision(list)


func _pos(b: Dictionary) -> Vector3i:
	var p: Array = b["pos"]
	return Vector3i(int(p[0]), int(p[1]), int(p[2]))


func _aging(b: Dictionary, pos: Vector3i, max_layer: int, aged: bool) -> Color:
	if not aged:
		return Color(0, 0, 0, 0)
	var cond: String = b.get("condition", "ok")
	# 더러움 정도: 폐허는 ok 블록도 바탕 때가 있다 (dirty 1.0 / cracked 0.7 / ok 0.45)
	var dirt: float = {"dirty": 1.0, "broken": 1.0, "cracked": 0.7}.get(cond, 0.45)
	var crack := 1.0 if cond in ["cracked", "broken"] else 0.0
	return Color(dirt, crack, Bricks.moss_amount(pos, max_layer), Bricks.RUIN_DESAT)


func _build_collision(list: Array) -> void:
	_body = PhysicsServer3D.body_create()
	PhysicsServer3D.body_set_mode(_body, PhysicsServer3D.BODY_MODE_STATIC)
	PhysicsServer3D.body_set_space(_body, get_world_3d().space)
	PhysicsServer3D.body_set_state(_body, PhysicsServer3D.BODY_STATE_TRANSFORM, global_transform)
	for b in list:
		var box := block_aabb(int(b["id"]))
		var half := box.size * 0.5
		var shape: RID = _box_shapes.get(half, RID())
		if not shape.is_valid():
			shape = PhysicsServer3D.box_shape_create()
			PhysicsServer3D.shape_set_data(shape, half)
			_box_shapes[half] = shape
		PhysicsServer3D.body_add_shape(_body, shape, Transform3D(Basis(), box.get_center()))
		_shape_block.append(int(b["id"]))
	by_body[_body] = self


func block_aabb(id: int) -> AABB:
	## 필드 로컬 좌표의 칸 상자.
	var b: Dictionary = blocks[id]
	return Bricks.cell_aabb(b["type"], _pos(b), int(b["rot"]))


func block_global_aabb(id: int) -> AABB:
	return global_transform * block_aabb(id)


func block_at_shape(shape_index: int) -> int:
	return _shape_block[shape_index] if shape_index >= 0 and shape_index < _shape_block.size() else -1


func instance_count() -> int:
	var n := 0
	for t in _mmi:
		n += (_mmi[t] as MultiMeshInstance3D).multimesh.instance_count
	return n


func type_count(type: String) -> int:
	return (_mmi[type] as MultiMeshInstance3D).multimesh.instance_count if _mmi.has(type) else 0


func instance_transform_of(id: int) -> Transform3D:
	return _xf[id]


func _exit_tree() -> void:
	if _body.is_valid():
		by_body.erase(_body)
		PhysicsServer3D.free_rid(_body)
		_body = RID()
	for k in _box_shapes:
		PhysicsServer3D.free_rid(_box_shapes[k])
	_box_shapes.clear()
