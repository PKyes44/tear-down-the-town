extends Node3D
## 1인칭 화면 오른쪽 아래: 장갑 낀 오른손이 든 블록을 손바닥 위에 쌓아 들고 있다 (카메라 자식).
## 2026-12-17 사용자 결정: 오른손으로 든 것처럼, 최대 4개.
## 장갑 손은 임시 형태 (박스·캡슐). 정식 장갑 손은 CLAUDE.md 8장대로 Python 생성.

const SHOW_MAX := 4
const SCALE := 0.17
const GLOVE := Color(0.78, 0.62, 0.40)
const CUFF := Color(0.45, 0.36, 0.26)

var _blocks := Node3D.new()
var _mats := {}


func _ready() -> void:
	position = Vector3(0.23, -0.25, -0.46)
	rotation = Vector3(deg_to_rad(12), deg_to_rad(-18), deg_to_rad(6))
	var gm := _flat(GLOVE)
	var cm := _flat(CUFF)
	# 손바닥
	_part(_box(Vector3(0.085, 0.024, 0.10)), gm, Vector3(0.0, -0.012, 0.0), Vector3.ZERO, "Palm")
	# 바깥쪽 네 손가락: 블록 옆면을 감싸 올라간다
	for i in 4:
		_part(_capsule(0.011, 0.062), gm, Vector3(0.048, 0.012, -0.036 + i * 0.024), Vector3(0, 0, deg_to_rad(8)), "Finger%d" % i)
	# 엄지: 안쪽 옆면
	_part(_capsule(0.012, 0.05), gm, Vector3(-0.047, 0.008, 0.025), Vector3(deg_to_rad(-10), 0, deg_to_rad(-12)), "Thumb")
	# 손목 커프
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.042
	cyl.bottom_radius = 0.046
	cyl.height = 0.09
	_part(cyl, cm, Vector3(0.0, -0.01, 0.09), Vector3(deg_to_rad(90), 0, 0), "Cuff")
	add_child(_blocks)
	_blocks.scale = Vector3.ONE * SCALE
	set_blocks([])


func _flat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 1.0
	return m


func _box(size: Vector3) -> BoxMesh:
	var b := BoxMesh.new()
	b.size = size
	return b


func _capsule(r: float, h: float) -> CapsuleMesh:
	var c := CapsuleMesh.new()
	c.radius = r
	c.height = h
	return c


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
		# 긴 변이 앞뒤로 가게 손바닥 위에 쌓는다. 층마다 살짝 어긋나게
		var bs := Basis(Vector3.UP, deg_to_rad(4.0 if k % 2 == 1 else -3.0))
		mi.transform = Transform3D(bs, Vector3(0.0, k * Bricks.GL, 0.0) - bs * Vector3(c.x, 0.0, c.z))
		_blocks.add_child(mi)


func top_global() -> Transform3D:
	## 다음 블록이 놓일 자리 (뽑은 블록이 날아오는 목표)
	var n := mini(_blocks.get_child_count(), SHOW_MAX - 1)
	return _blocks.global_transform * Transform3D(Basis(), Vector3(0.0, n * Bricks.GL, 0.0))


func shown_count() -> int:
	return _blocks.get_child_count()
