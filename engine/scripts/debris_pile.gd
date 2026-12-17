class_name DebrisPile
extends Node3D
## 통제 붕괴로 바닥에 떨어진 블록 더미. 격자 밖 자유 배치라 BrickField 와 따로 둔다.
## 그리기: 종류별 MultiMesh (블록 셰이더 공유). 충돌: 정적 바디 1개 + 블록마다 회전 박스 1개.
## 떨어진 블록은 구조 판정이 없다: 아무거나 바로 주울 수 있다.

static var by_body := {}

var items := {}            ## item id -> {"block": Dictionary, "xf": Transform3D (전역)}
var _next := 0
var _mmi := {}             ## type -> MultiMeshInstance3D
var _body := RID()
var _shapes := {}          ## half extents -> shape RID
var _shape_item: Array[int] = []


func _ready() -> void:
	_body = PhysicsServer3D.body_create()
	PhysicsServer3D.body_set_mode(_body, PhysicsServer3D.BODY_MODE_STATIC)
	PhysicsServer3D.body_set_collision_layer(_body, BrickField.LAYER_DEBRIS)
	PhysicsServer3D.body_set_space(_body, get_world_3d().space)
	by_body[_body] = self


func add(b: Dictionary, xf: Transform3D) -> int:
	var id := _next
	_next += 1
	items[id] = {"block": b, "xf": xf}
	_rebuild()
	return id


func add_many(list: Array) -> Array[int]:
	## list: [[block, xf], ...]
	var ids: Array[int] = []
	for e in list:
		items[_next] = {"block": e[0], "xf": e[1]}
		ids.append(_next)
		_next += 1
	_rebuild()
	return ids


func put_back(id: int, b: Dictionary, xf: Transform3D) -> void:
	items[id] = {"block": b, "xf": xf}
	_rebuild()


func remove(id: int) -> Dictionary:
	var e: Dictionary = items[id]
	items.erase(id)
	_rebuild()
	return e


func item_at_shape(shape_index: int) -> int:
	return _shape_item[shape_index] if shape_index >= 0 and shape_index < _shape_item.size() else -1


func item_global_aabb(id: int) -> AABB:
	var e: Dictionary = items[id]
	var mesh := BrickMeshes.get_mesh(e["block"]["type"])
	return (e["xf"] as Transform3D) * mesh.get_aabb()


func _rebuild() -> void:
	var by_type := {}
	for id in items:
		by_type.get_or_add(items[id]["block"]["type"], []).append(id)
	for t in _mmi.keys():
		if not by_type.has(t):
			(_mmi[t] as Node).queue_free()
			_mmi.erase(t)
	for t in by_type:
		var ids: Array = by_type[t]
		if not _mmi.has(t):
			var mmi := MultiMeshInstance3D.new()
			mmi.name = "debris_" + t
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.use_colors = true
			mm.use_custom_data = true
			mm.mesh = BrickMeshes.get_mesh(t)
			mmi.multimesh = mm
			mmi.material_override = BrickField.shared_material()
			add_child(mmi)
			_mmi[t] = mmi
		var mm: MultiMesh = (_mmi[t] as MultiMeshInstance3D).multimesh
		mm.instance_count = ids.size()
		var inv := global_transform.affine_inverse()
		for i in ids.size():
			var e: Dictionary = items[ids[i]]
			var b: Dictionary = e["block"]
			mm.set_instance_transform(i, inv * (e["xf"] as Transform3D))
			mm.set_instance_color(i, Bricks.palette_color(b["color"]))
			var cond: String = b.get("condition", "ok")
			var dirt: float = {"dirty": 1.0, "broken": 1.0, "cracked": 0.7}.get(cond, 0.45)
			mm.set_instance_custom_data(i, Color(dirt, 1.0 if cond in ["cracked", "broken"] else 0.0, 0.0, Bricks.RUIN_DESAT))
	# 충돌
	PhysicsServer3D.body_clear_shapes(_body)
	_shape_item.clear()
	for id in items:
		var e: Dictionary = items[id]
		var box := BrickMeshes.get_mesh(e["block"]["type"]).get_aabb()
		var half := box.size * 0.5
		var shape: RID = _shapes.get(half, RID())
		if not shape.is_valid():
			shape = PhysicsServer3D.box_shape_create()
			PhysicsServer3D.shape_set_data(shape, half)
			_shapes[half] = shape
		PhysicsServer3D.body_add_shape(_body, shape, (e["xf"] as Transform3D) * Transform3D(Basis(), box.get_center()))
		_shape_item.append(id)


func _exit_tree() -> void:
	by_body.erase(_body)
	if _body.is_valid():
		PhysicsServer3D.free_rid(_body)
	for s in _shapes.values():
		PhysicsServer3D.free_rid(s)
