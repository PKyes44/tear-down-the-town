class_name BrickField
extends Node3D
## 블록 묶음 하나(부지 폐허, 잔해 더미 등)를 그린다.
## - 블록 종류마다 MultiMeshInstance3D 1개 (블록마다 노드를 만들지 않는다. CLAUDE.md 11장)
## - 인스턴스 색 = 팔레트 색, 인스턴스 커스텀 = (더러움, 금, 이끼, 채도 낮춤) → brick.gdshader
## - 콜리전 = PhysicsServer 정적 바디 1개에 블록마다 박스 1개. 셰이프 번호 → 블록 id

const BRICK_SHADER := preload("res://shaders/brick.gdshader")

## 바디 RID → BrickField (조준 레이캐스트 결과를 필드로 되돌릴 때 쓴다)
static var by_body := {}
## 충돌 레이어: 1 = 바닥, 2 = 건물(구조), 3 = 떨어지는 중인 블록, 4 = 플레이어, 5 = 떨어진 블록 더미.
## 무너지는 블록은 건물과 부딪히며 떨어지고, 벽 위에 걸리면 바깥으로 밀려 바닥까지 간다.
const LAYER_GROUND := 1
const LAYER_STRUCTURE := 2
const LAYER_FALLING := 4
const LAYER_PLAYER := 8
const LAYER_DEBRIS := 16

var field_id := ""
var pullable := true      ## false = 재건한 건물 (조준·뽑기 대상 아님)
var blocks := {}          ## id -> Dictionary (old.json 항목 그대로)
var _mmi := {}            ## type -> MultiMeshInstance3D
var _slot := {}           ## id -> [type, instance index]
var _xf := {}             ## id -> 인스턴스 변환 (필드 로컬). RenderingServer 에서 되읽지 않으려고 따로 둔다
var _body := RID()
var _shape_block: Array[int] = []   ## 셰이프 번호 -> 블록 id
var _box_shapes := {}     ## half extents -> shape RID
var _shape_of := {}       ## 블록 id -> 셰이프 번호
var _hidden := {}         ## 뽑혀서 숨긴 블록 id -> true
var _vis := {}            ## id -> [instance color (a = seed), custom (더러움, 금, 이끼, 진흙)]
var structure: BrickStructure   ## 구조 판정 (뽑기·위험·지지대)
## 철거 부위 (data/plots/plot_<n>/parts.json). [{id, name, sp, blocks: [ids], awarded}]
var parts: Array = []
var part_of := {}         ## 블록 id -> parts 번호
static var material: ShaderMaterial


static func shared_material() -> ShaderMaterial:
	if material == null:
		material = ShaderMaterial.new()
		material.shader = BRICK_SHADER
		material.set_shader_parameter("dirt_color", Bricks.DIRT_SRGB)
		material.set_shader_parameter("moss_color", Bricks.MOSS_SRGB)
		material.set_shader_parameter("ruin_desat", Bricks.RUIN_DESAT)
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
			var col := Bricks.palette_color(b["color"])
			col.a = Bricks.seed_of(id, int(b["id"]))
			var cus := _aging(b, pos, max_layer, aged)
			mm.set_instance_color(i, col)
			mm.set_instance_custom_data(i, cus)
			_vis[int(b["id"])] = [col, cus]
			_slot[int(b["id"])] = [type, i]
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "mm_" + type
		mmi.multimesh = mm
		mmi.material_override = shared_material()
		add_child(mmi)
		_mmi[type] = mmi
	_build_collision(list)
	structure = BrickStructure.new(list)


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
	var bottom_y := pos.z * Bricks.GL  # 부지 바닥 기준 (언덕 위 부지도 같은 진흙)
	return Color(dirt, crack, Bricks.moss_amount(pos, max_layer), Bricks.mud_of(bottom_y))


func _build_collision(list: Array) -> void:
	_body = PhysicsServer3D.body_create()
	PhysicsServer3D.body_set_mode(_body, PhysicsServer3D.BODY_MODE_STATIC)
	PhysicsServer3D.body_set_collision_layer(_body, LAYER_STRUCTURE)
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
		_shape_of[int(b["id"])] = _shape_block.size()
		_shape_block.append(int(b["id"]))
	by_body[_body] = self


func load_parts(path: String) -> void:
	if not FileAccess.file_exists(path):
		return
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	parts = d["parts"]
	for i in parts.size():
		parts[i]["awarded"] = false
		for id in parts[i]["blocks"]:
			part_of[int(id)] = i


func part_remaining(pi: int) -> Array[int]:
	## 부위에서 아직 건물에 남은 블록 id
	var out: Array[int] = []
	for id in parts[pi]["blocks"]:
		if structure.blocks.has(int(id)):
			out.append(int(id))
	return out


func part_info(pi: int) -> Dictionary:
	## 우상단 정보용: 남은 수, 전체, 위험(잠김) 수, 지금 뺄 수 있는 수, 종류·색 구성 (많은 순)
	var rem := part_remaining(pi)
	var risky := structure.risky()
	var n_risky := 0
	var comp := {}
	for id in rem:
		if risky.has(id):
			n_risky += 1
		var b: Dictionary = structure.blocks[id]
		var k := "%s:%s" % [b["type"], b["color"]]
		comp[k] = int(comp.get(k, 0)) + 1
	var keys := comp.keys()
	keys.sort_custom(func(a, b): return comp[a] > comp[b] or (comp[a] == comp[b] and a < b))
	var list: Array = []
	for k in keys:
		list.append([k, comp[k]])
	return {"name": parts[pi]["name"], "remaining": rem.size(), "total": (parts[pi]["blocks"] as Array).size(),
		"risky": n_risky, "free": rem.size() - n_risky, "comp": list, "sp": int(parts[pi].get("sp", 1)),
		"awarded": parts[pi]["awarded"]}


func part_global_aabb(pi: int) -> AABB:
	## 부위에서 남은 블록들을 감싸는 상자 (가이드라인)
	var box := AABB()
	var first := true
	for id in part_remaining(pi):
		var a := block_global_aabb(id)
		box = a if first else box.merge(a)
		first = false
	return box


func hide_block(id: int) -> void:
	## 뽑힌 블록: 인스턴스를 0 크기로, 콜리전을 끈다 (슬롯은 유지해 되돌리기가 쉽다).
	_set_visible(id, false)


func show_block(id: int) -> void:
	_set_visible(id, true)


func is_hidden(id: int) -> bool:
	return _hidden.has(id)


func _set_visible(id: int, on: bool) -> void:
	var sl: Array = _slot[id]
	var mm := (_mmi[sl[0]] as MultiMeshInstance3D).multimesh
	mm.set_instance_transform(sl[1], _xf[id] if on else Transform3D(Basis().scaled(Vector3.ZERO), _xf[id].origin))
	PhysicsServer3D.body_set_shape_disabled(_body, _shape_of[id], not on)
	if on:
		_hidden.erase(id)
	else:
		_hidden[id] = true


func cell_bottom_center(cell: Vector3i) -> Vector3:
	## 칸 (x, y, layer) 바닥 가운데의 월드 좌표.
	return global_transform * Vector3((cell.x + 0.5) * Bricks.GX, cell.z * Bricks.GL, -(cell.y + 0.5) * Bricks.GX)


func world_to_cell2(p: Vector3) -> Vector2i:
	var l := global_transform.affine_inverse() * p
	return Vector2i(floori(l.x / Bricks.GX), floori(-l.z / Bricks.GX))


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


func visual_data(id: int) -> Array:
	## 블록이 건물에 있을 때의 [색, custom]. 들거나 떨어뜨린 블록도 이 값으로 그려 모양을 같게 한다
	return (_vis[id] as Array).duplicate()


func structure_center() -> Vector3:
	## 남은 구조의 칸 중심 평균 (필드 로컬)
	var c := Vector3.ZERO
	var n := 0
	for id in structure.blocks:
		c += block_aabb(id).get_center()
		n += 1
	return c / maxi(n, 1)


func overlaps_structure(global_box: AABB) -> bool:
	## 전역 AABB 가 남은 구조 블록 칸과 겹치는가 (조금 줄여서 맞닿음은 제외)
	var box := global_box.grow(-0.01)
	var inv := global_transform.affine_inverse()
	var lb := inv * box
	var x0 := int(floor(lb.position.x / Bricks.GX))
	var x1 := int(floor(lb.end.x / Bricks.GX))
	var y0 := int(floor(-lb.end.z / Bricks.GX))
	var y1 := int(floor(-lb.position.z / Bricks.GX))
	var l0 := maxi(0, int(floor(lb.position.y / Bricks.GL)))
	var l1 := int(floor(lb.end.y / Bricks.GL))
	for L in range(l0, l1 + 1):
		for x in range(x0, x1 + 1):
			for y in range(y0, y1 + 1):
				if structure.occ.has(Vector3i(x, y, L)):
					return true
	return false


func point_in_structure(global_point: Vector3) -> bool:
	var l := global_transform.affine_inverse() * global_point
	var c := Vector3i(int(floor(l.x / Bricks.GX)), int(floor(-l.z / Bricks.GX)), int(floor(l.y / Bricks.GL)))
	return c.z >= 0 and structure.occ.has(c)


func oriented_box_in_structure(xf: Transform3D, local_box: AABB) -> bool:
	## 회전된 블록 상자(2 cm 줄임)의 중심·꼭짓점 중 하나라도 남은 건물 칸 안에 있는가
	var box := local_box.grow(-0.02)
	if point_in_structure(xf * box.get_center()):
		return true
	for i in 8:
		if point_in_structure(xf * box.get_endpoint(i)):
			return true
	return false


func _exit_tree() -> void:
	if _body.is_valid():
		by_body.erase(_body)
		PhysicsServer3D.free_rid(_body)
		_body = RID()
	for k in _box_shapes:
		PhysicsServer3D.free_rid(_box_shapes[k])
	_box_shapes.clear()
