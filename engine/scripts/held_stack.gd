extends Node3D
## 1인칭 화면 아래에 장갑 낀 두 손과 들고 있는 블록 더미를 보여준다 (카메라 자식).
## 블록은 최근 것부터 SHOW_MAX 개까지 층마다 방향을 엇갈려 쌓는다. 나머지 개수는 HUD 숫자로.

const SHOW_MAX := 5
const SCALE := 0.17
const GLOVE := Color(0.78, 0.62, 0.40)

var _blocks := Node3D.new()
var _mats := {}


func _ready() -> void:
	position = Vector3(0.0, -0.32, -0.50)
	rotation.x = deg_to_rad(8)
	add_child(_blocks)
	_blocks.scale = Vector3.ONE * SCALE
	var gm := StandardMaterial3D.new()
	gm.albedo_color = GLOVE
	gm.roughness = 1.05
	for side in [-1.0, 1.0]:
		var hand := MeshInstance3D.new()
		var cm := CapsuleMesh.new()
		cm.radius = 0.045
		cm.height = 0.20
		hand.mesh = cm
		hand.material_override = gm
		hand.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		hand.position = Vector3(side * 0.075, 0.015, 0.0)
		hand.rotation = Vector3(deg_to_rad(70), 0.0, side * deg_to_rad(-35))
		hand.name = "Glove" + ("L" if side < 0 else "R")
		add_child(hand)
	set_blocks([])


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
		# 긴 변이 화면 가로로 가게 눕힌다. 층마다 조금씩 어긋나게 해서 손으로 쌓아 든 느낌
		var bs := Basis(Vector3.UP, deg_to_rad(90.0 + (4.0 if k % 2 == 1 else -3.0)))
		mi.transform = Transform3D(bs, Vector3(0.0, k * Bricks.GL, 0.0) - bs * Vector3(c.x, 0.0, c.z))
		_blocks.add_child(mi)
	visible = not carried.is_empty()


func top_global() -> Transform3D:
	## 다음 블록이 놓일 자리 (뽑은 블록이 날아오는 목표)
	var n := mini(_blocks.get_child_count(), SHOW_MAX - 1)
	return _blocks.global_transform * Transform3D(Basis(), Vector3(0.0, n * Bricks.GL, 0.0))


func shown_count() -> int:
	return _blocks.get_child_count()
