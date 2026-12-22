extends CharacterBody3D
## 1인칭 이동과 조준. 조준한 블록은 (field, id) 로 알린다.

signal aim_changed(field: BrickField, block_id: int)
signal debris_aim_changed(pile: DebrisPile, item_id: int)
signal mounted(ladder: Ladder)

@export var walk_speed := 4.0        ## m/s
@export var jump_speed := 3.2
@export var mouse_sensitivity := 0.0025  ## rad / px
@export var stick_sensitivity := 2.8     ## rad / s
@export var reach := 3.0             ## 손 닿는 거리 (m)
@export var step_height := 0.25      ## 자동으로 올라서는 높이 (m). 블록 1단 = 0.228 m, 2단은 못 오른다

@onready var cam: Camera3D = $Camera3D

var aim_field: BrickField = null
const CAM_LAG_MAX := 0.12  ## 계단 오를 때 카메라가 몸보다 늦게 따라오는 최대 거리 (m)
var _cam_y := 0.0  ## 카메라 기본 높이. 올라설 때 카메라만 부드럽게 따라 올라간다
var aim_id := -1
var aim_pile: DebrisPile = null
var aim_item := -1
var aim_point := Vector3.ZERO  ## 조준 레이가 닿은 점
var aim_rid := RID()           ## 조준 레이가 닿은 몸 (작업장 작업대 구분용)
var ladder: Ladder = null        ## 오르는 중인 사다리 (영역 안에 있을 때)
var _ladder_cooldown := 0.0      ## 점프로 내린 직후 다시 붙지 않게
@export var climb_speed := 1.6   ## m/s
var _air_jumps_left := 0  ## 이번 체공에서 남은 공중 점프 (더블점프 스킬)
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")


func _ready() -> void:
	floor_snap_length = step_height + 0.05
	collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_STRUCTURE | BrickField.LAYER_DEBRIS
	collision_layer = BrickField.LAYER_PLAYER  # 떨어지거나 던진 블록이 플레이어에 걸리지 않게
	_cam_y = cam.position.y
	Skills.changed.connect(_apply_skills)
	_apply_skills()
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _apply_skills() -> void:
	walk_speed = Skills.stat("walk_speed")
	climb_speed = Skills.stat("climb_speed")


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_look(Vector2(event.relative) * mouse_sensitivity)
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton and event.pressed and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


var look_locked := false  ## 작업대 손동작 중에는 시점 고정 (마우스 이동 = 손동작)


func _look(delta: Vector2) -> void:
	if look_locked:
		return
	rotate_y(-delta.x)
	cam.rotation.x = clampf(cam.rotation.x - delta.y, deg_to_rad(-88), deg_to_rad(88))


func _physics_process(dt: float) -> void:
	var stick := Input.get_vector("look_left", "look_right", "look_up", "look_down")
	if stick != Vector2.ZERO:
		_look(stick * stick_sensitivity * dt)

	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	_ladder_cooldown = maxf(0.0, _ladder_cooldown - dt)
	if _mounting:
		update_aim()
		return
	# 사다리 맨 위보다 높은 곳(지붕 위 등)에서 사다리 영역에 들어가도 붙지 않는다 (사다리 높이로 끌어내리면 블록을 뚫음)
	if ladder != null and _ladder_cooldown <= 0.0 and not ladder.lying \
			and global_position.y <= ladder.top_y() + 0.1 and _climb(input, dt):
		return
	var dir := transform.basis * Vector3(input.x, 0.0, input.y)
	velocity.x = dir.x * walk_speed
	velocity.z = dir.z * walk_speed
	if is_on_floor():
		_air_jumps_left = Skills.air_jumps if Skills.double_jump else 0
	else:
		velocity.y -= _gravity * dt
	if Input.is_action_just_pressed("jump"):
		try_jump()
	# 계단 오르기 후 카메라가 천천히 따라오되, 연속으로 오를 때 몸 아래로 처지지 않게 처짐 한도를 둔다
	cam.position.y = move_toward(cam.position.y, _cam_y, maxf(1.6, (_cam_y - cam.position.y) * 10.0) * dt)
	if is_on_floor():
		_try_step(dt)
	move_and_slide()
	update_aim()


func enter_ladder(l: Ladder) -> void:
	ladder = l


func exit_ladder(l: Ladder) -> void:
	if ladder == l:
		ladder = null


func _climb(input: Vector2, dt: float) -> bool:
	## 사다리 오르기. 앞(W) = 위, 뒤(S) = 아래. 바닥에서 S 는 그냥 뒤로 걷기. 점프로 뛰어내림.
	## 반환: 이번 프레임을 사다리 이동으로 처리했으면 true
	var up := -input.y
	if is_on_floor() and up <= 0.0 and global_position.y < ladder.global_position.y + 0.2:
		return false
	if Input.is_action_just_pressed("jump"):
		_ladder_cooldown = 0.6
		velocity = ladder.global_basis.z * 2.0 + Vector3.UP * 1.0
		ladder = null
		return false
	if up > 0.0 and ladder.against_wall and global_position.y >= ladder.top_y() - 0.02 and try_mount():
		return true
	climb_step(up, dt)
	return true


var _mounting := false


func try_mount() -> bool:
	## 사다리 맨 위에서 앞(벽 쪽)으로 올라탄다.
	## 벽 너머 0.3~0.9 m 지점마다 몸(원기둥)을 위에서 내려 실제로 설 높이를 찾고,
	## 지금 자리에서 "위로 → 앞으로" 가는 길과 도착 자리가 모두 비어 있을 때만 옮긴다 (블록 통과 금지).
	if _mounting:
		return true
	var back := -ladder.global_basis.z
	var top := ladder.top_y()
	for d: float in [0.3, 0.45, 0.6, 0.75, 0.9]:
		var p := ladder.global_position + back * (Ladder.WALL_GAP + d)
		var high := Transform3D(global_basis, Vector3(p.x, top + 1.8, p.z))
		if not _fits(high):
			continue
		var col := KinematicCollision3D.new()
		if not test_move(high, Vector3.DOWN * 2.6, col):
			continue  # 받칠 면 없음
		var target := high.origin + col.get_travel() + Vector3.UP * 0.01
		if target.y < top - 0.3 or not _fits(Transform3D(global_basis, target)):
			continue
		var lift := Vector3.UP * (target.y - global_position.y + 0.04)
		if lift.y < 0.0:
			lift = Vector3.ZERO
		var mid := global_transform.translated(lift)
		if (lift != Vector3.ZERO and test_move(global_transform, lift)):
			continue  # 머리 위가 막힘
		var across := Vector3(target.x - mid.origin.x, 0.0, target.z - mid.origin.z)
		if test_move(mid, across):
			continue  # 가는 길에 블록
		_mounting = true
		var l := ladder
		ladder = null
		_ladder_cooldown = 0.8
		var tw := create_tween()
		tw.tween_property(self, "global_position", mid.origin, 0.2)
		tw.tween_property(self, "global_position", mid.origin + across, 0.25)
		tw.tween_callback(_end_mount)
		mounted.emit(l)
		return true
	return false


func _fits(xf: Transform3D) -> bool:
	## 이 자리에 몸이 블록과 겹치지 않고 들어가는가
	var shape_node := $Collision as CollisionShape3D
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = shape_node.shape
	q.transform = xf * shape_node.transform
	q.collision_mask = collision_mask
	q.margin = 0.0
	q.exclude = [get_rid()]
	return get_world_3d().direct_space_state.intersect_shape(q, 1).is_empty()


func _end_mount() -> void:
	_mounting = false
	velocity = Vector3.ZERO


func climb_step(up: float, dt: float) -> void:
	## 사다리 앞 중심으로 끌어당기며 위아래로 움직인다 (테스트에서도 직접 호출)
	var target := ladder.climb_point()
	var pull := Vector3(target.x - global_position.x, 0.0, target.z - global_position.z) * 8.0
	velocity = pull
	velocity.y = up * climb_speed
	if global_position.y >= ladder.top_y() and velocity.y > 0.0:
		velocity.y = 0.0
	move_and_slide()
	update_aim()


func try_jump() -> bool:
	## 바닥이면 점프, 공중이면 더블점프 스킬이 있을 때 남은 횟수만큼 한 번 더.
	if is_on_floor():
		velocity.y = jump_speed
		_air_jumps_left = Skills.air_jumps if Skills.double_jump else 0
		return true
	if Skills.double_jump and _air_jumps_left > 0:
		velocity.y = jump_speed
		_air_jumps_left -= 1
		return true
	return false


func _try_step(dt: float) -> void:
	## 앞이 막혔고 step_height 위로 올리면 지나갈 수 있으면, 그 높이로 올려 세운다 (블록 1단 자동 오르기).
	## 몸 충돌은 원기둥: 바닥이 평평해야 모서리에 걸치지 않고 블록 윗면에 바로 선다.
	var h := Vector3(velocity.x, 0.0, velocity.z) * dt
	if h.length() < 0.0001:
		return
	var xf := global_transform
	if not test_move(xf, h):
		return  # 막히지 않음
	var up := Vector3(0.0, step_height, 0.0)
	if test_move(xf, up):
		return  # 머리 위가 막힘
	var xf_up := xf.translated(up)
	if test_move(xf_up, h):
		return  # 올라가도 막힘 (2단 이상)
	var xf_fwd := xf_up.translated(h)
	var col := KinematicCollision3D.new()
	if test_move(xf_fwd, -up, col):
		var before := global_position.y
		global_position = xf_fwd.origin + col.get_travel()
		cam.position.y = maxf(cam.position.y - (global_position.y - before), _cam_y - CAM_LAG_MAX)


func update_aim() -> void:
	var from := cam.global_position
	var to := from - cam.global_basis.z * reach
	var q := PhysicsRayQueryParameters3D.create(from, to)
	q.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	var f: BrickField = null
	var id := -1
	aim_rid = hit["rid"] if hit else RID()
	if hit:
		aim_point = hit["position"]
	var pile: DebrisPile = null
	var item := -1
	if hit and BrickField.by_body.has(hit["rid"]):
		f = BrickField.by_body[hit["rid"]]
		id = f.block_at_shape(hit["shape"])
	elif hit and DebrisPile.by_body.has(hit["rid"]):
		pile = DebrisPile.by_body[hit["rid"]]
		item = pile.item_at_shape(hit["shape"])
	if pile != aim_pile or item != aim_item:
		aim_pile = pile
		aim_item = item
		debris_aim_changed.emit(pile, item)
	if f != aim_field or id != aim_id:
		aim_field = f
		aim_id = id
		aim_changed.emit(f, id)
