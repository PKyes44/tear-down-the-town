class_name Ladder
extends Node3D
## 기본 공구: 사다리 (2026-12-17 사용자 결정). 처음부터 1개.
## - 놓기/회수: ladder 키. 조준한 벽면에 기대 세우거나 (벽 앞 0.15 m), 바닥에 홀로 세운다
## - 벽에 기대면 그 벽 꼭대기까지 늘어난다 (최대 MAX_HEIGHT). 맨 위에서 W 를 계속 누르면 벽·지붕 위로 올라탄다
##   (2026-12-17 사용자 요청). 바닥에 홀로 세우면 HEIGHT
## - 오르기: 사다리 앞 영역에 들어가면 플레이어가 W/S 로 오르내린다 (player.gd)
## - 기댄 벽이 모두 사라지면 바닥에 눕는다 (넘어지는 연출 없음)
## 임시 형태 (박스). 정식 메쉬는 CLAUDE.md 8장대로 Python 소품 세션에서.

const HEIGHT := 2.4         ## 홀로 세울 때
const MAX_HEIGHT := 6.0     ## 벽에 기댈 때 늘어나는 한도
const RAIL_ABOVE := 0.9     ## 벽 꼭대기 위로 나오는 손잡이
const WIDTH := 0.5
const RUNG_STEP := 0.3
const TOP_STAND := 2.1      ## 맨 위 가로대 = 발 높이 (눈 3.4 m)
const WALL_GAP := 0.15
const CLIMB_DEPTH := 0.45   ## 오르는 동안 플레이어 중심 = 사다리 면에서 바깥으로 이만큼
const WOOD := Color(0.55, 0.38, 0.22)

var height := HEIGHT
var top_stand := TOP_STAND
var wall_top := 0.0               ## 기댄 벽 꼭대기 높이 (전역 y)
var placed := false
var lying := false
var against_wall := false
var field: BrickField = null      ## 기댄 건물
var _area: Area3D
var _visual := Node3D.new()
var _check_t := 0.0


func _ready() -> void:
	add_child(_visual)
	_area = Area3D.new()
	_area.collision_layer = 0
	_area.collision_mask = BrickField.LAYER_PLAYER
	var cs := CollisionShape3D.new()
	cs.shape = BoxShape3D.new()
	cs.name = "Shape"
	_area.add_child(cs)
	add_child(_area)
	_area.body_entered.connect(func(b): if b.has_method("enter_ladder") and not lying: b.enter_ladder(self))
	_area.body_exited.connect(func(b): if b.has_method("exit_ladder"): b.exit_ladder(self))
	_rebuild(HEIGHT)
	visible = false
	_area.monitoring = false


func _rebuild(h: float) -> void:
	height = h
	for c in _visual.get_children():
		c.free()
	var m := StandardMaterial3D.new()
	m.albedo_color = WOOD
	m.roughness = 1.0
	for side in [-1.0, 1.0]:
		_box(Vector3(0.05, h, 0.05), Vector3(side * (WIDTH * 0.5 - 0.025), h * 0.5, 0.0), m)
	var y := RUNG_STEP
	while y < h - 0.05:
		_box(Vector3(WIDTH - 0.05, 0.04, 0.04), Vector3(0.0, y, 0.0), m)
		y += RUNG_STEP
	var cs: CollisionShape3D = _area.get_node("Shape")
	(cs.shape as BoxShape3D).size = Vector3(WIDTH + 0.2, h + 0.6, 0.9)
	cs.position = Vector3(0.0, h * 0.5 + 0.2, 0.45)


func _box(size: Vector3, pos: Vector3, m: Material) -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = m
	mi.position = pos
	_visual.add_child(mi)


func place(base: Vector3, facing_out: Vector3, wall: BrickField) -> void:
	## base: 바닥 점, facing_out: 사다리 앞면이 보는 방향 (벽에서 바깥 / 플레이어 쪽)
	facing_out.y = 0.0
	facing_out = facing_out.normalized()
	global_transform = Transform3D(Basis.looking_at(-facing_out, Vector3.UP), base)
	_visual.transform = Transform3D()
	placed = true
	lying = false
	field = wall
	against_wall = wall != null
	if against_wall:
		wall_top = _scan_wall_top()
		var h := clampf(wall_top - base.y + RAIL_ABOVE, HEIGHT, MAX_HEIGHT)
		_rebuild(h)
		top_stand = clampf(wall_top - base.y - 0.1, 0.3, h - RAIL_ABOVE)
	else:
		_rebuild(HEIGHT)
		top_stand = TOP_STAND
	visible = true
	_area.monitoring = true


func pick_up() -> void:
	placed = false
	lying = false
	field = null
	visible = false
	_area.monitoring = false


func top_y() -> float:
	return global_position.y + top_stand


func _scan_wall_top() -> float:
	## 사다리 뒤 벽 칸 중 가장 높은 칸의 윗면 (창·아치 틈은 건너뛴다)
	var back := -global_basis.z
	var top := global_position.y
	var y := 0.1
	while y < MAX_HEIGHT:
		var pt := global_position + back * (WALL_GAP + 0.1) + Vector3.UP * y
		if field.point_in_structure(pt):
			var l := field.global_transform.affine_inverse() * pt
			top = field.global_transform.origin.y + (floor(l.y / Bricks.GL) + 1.0) * Bricks.GL
		y += Bricks.GL * 0.5
	return top


func climb_point() -> Vector3:
	return global_position + global_basis.z * CLIMB_DEPTH


func lie_down() -> void:
	## 기댄 벽이 사라짐: 바닥에 눕힌다 (사다리 뒤쪽으로)
	lying = true
	against_wall = false
	_area.monitoring = false
	_visual.transform = Transform3D(Basis(Vector3.RIGHT, deg_to_rad(-90)), Vector3(0, 0.03, 0))


func _physics_process(dt: float) -> void:
	if not placed or lying or not against_wall or field == null:
		return
	_check_t += dt
	if _check_t < 0.25:
		return
	_check_t = 0.0
	if not wall_present():
		lie_down()


func wall_present() -> bool:
	## 사다리 뒤 (벽 쪽) 0.25 m 에 건물 칸이 하나라도 남아 있는가 (아래에서 위까지)
	var back := -global_basis.z
	var y := 0.1
	while y < height:
		if field.point_in_structure(global_position + back * (WALL_GAP + 0.1) + Vector3.UP * y):
			return true
		y += Bricks.GL * 0.5
	return false
