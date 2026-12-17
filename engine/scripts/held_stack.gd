extends Node3D
## 1인칭 화면 오른쪽 아래: 장갑 낀 오른손이 든 블록을 손바닥 위에 쌓아 들고 있다 (카메라 자식).
## 2026-12-17 사용자 결정: 오른손으로 든 것처럼, 최대 4개.
## 장갑 손은 임시 형태 (타원체 조합). 정식 장갑 손은 CLAUDE.md 8장대로 Python 생성.

const SHOW_MAX := 4
const SCALE := 0.14
const GLOVE := Color(0.78, 0.62, 0.40)
const CUFF := Color(0.45, 0.36, 0.26)

var _blocks := Node3D.new()
var _mats := {}


func _ready() -> void:
	position = Vector3(0.22, -0.24, -0.44)
	rotation = Vector3(deg_to_rad(14), deg_to_rad(-12), deg_to_rad(4))
	var gm := _flat(GLOVE)
	var cm := _flat(CUFF)
	# 벙어리장갑 형태: 손바닥(받침) + 네 손가락 덩어리(바깥쪽 옆면을 감싸 올라감) + 엄지 + 손목 커프.
	# 모두 타원체라 이음매가 둥글게 붙는다.
	_blob(gm, Vector3(0.105, 0.032, 0.115), Vector3(0.0, -0.018, 0.005), Vector3.ZERO, "Palm")
	_blob(gm, Vector3(0.038, 0.085, 0.105), Vector3(0.056, 0.016, 0.0), Vector3(0, 0, deg_to_rad(-12)), "Fingers")
	_blob(gm, Vector3(0.032, 0.03, 0.07), Vector3(-0.05, -0.004, 0.035), Vector3(0, deg_to_rad(28), deg_to_rad(10)), "Thumb")
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.046
	cyl.bottom_radius = 0.05
	cyl.height = 0.09
	_part(cyl, cm, Vector3(0.008, -0.02, 0.1), Vector3(deg_to_rad(90), 0, 0), "Cuff")
	add_child(_blocks)
	_blocks.scale = Vector3.ONE * SCALE
	set_blocks([])


func _blob(mat: Material, size: Vector3, pos: Vector3, rot: Vector3, n: String) -> void:
	var sm := SphereMesh.new()
	sm.radius = 0.5
	sm.height = 1.0
	sm.radial_segments = 24
	sm.rings = 12
	_part(sm, mat, pos, rot, n)
	(get_node(n) as Node3D).scale = size


func _flat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 1.0
	return m


func _part(mesh: Mesh, mat: Material, pos: Vector3, rot: Vector3, n: String) -> void:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.material_override = mat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	mi.position = pos
	mi.rotation = rot
	mi.name = n
	add_child(mi)


func _mat(color: String) -> StandardMaterial3D:
	if not _mats.has(color):
		var m := StandardMaterial3D.new()
		m.albedo_color = Bricks.palette_color(color).lerp(Color(0.5, 0.48, 0.45), 0.2)
		m.roughness = 1.0
		_mats[color] = m
	return _mats[color]


func set_blocks(carried: Array) -> void:
	for c in _blocks.get_children():
		c.free()
	var start := maxi(0, carried.size() - SHOW_MAX)
	for i in range(start, carried.size()):
		var b: Dictionary = carried[i]
		var mi := MeshInstance3D.new()
		mi.mesh = BrickMeshes.get_mesh(b["type"])
		mi.material_override = _mat(b["color"])
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var k := i - start
		var c: Vector3 = mi.mesh.get_aabb().get_center() if mi.mesh else Vector3.ZERO
		# 긴 변이 화면 가로로 가게 손바닥 위에 눕혀 쌓는다. 층마다 살짝 어긋나게
		var bs := Basis(Vector3.UP, deg_to_rad(90.0 + (4.0 if k % 2 == 1 else -3.0)))
		mi.transform = Transform3D(bs, Vector3(0.0, k * Bricks.GL, 0.0) - bs * Vector3(c.x, 0.0, c.z))
		_blocks.add_child(mi)
	visible = not carried.is_empty()  # 빈손이면 손을 숨긴다


func top_global() -> Transform3D:
	## 다음 블록이 놓일 자리 (뽑은 블록이 날아오는 목표)
	var n := mini(_blocks.get_child_count(), SHOW_MAX - 1)
	return _blocks.global_transform * Transform3D(Basis(), Vector3(0.0, n * Bricks.GL, 0.0))


func shown_count() -> int:
	return _blocks.get_child_count()
