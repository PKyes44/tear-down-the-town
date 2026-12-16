extends CharacterBody3D
## 1인칭 이동과 조준. 조준한 블록은 (field, id) 로 알린다.

signal aim_changed(field: BrickField, block_id: int)

@export var walk_speed := 4.0        ## m/s
@export var jump_speed := 3.2
@export var mouse_sensitivity := 0.0025  ## rad / px
@export var stick_sensitivity := 2.8     ## rad / s
@export var reach := 3.0             ## 손 닿는 거리 (m)

@onready var cam: Camera3D = $Camera3D

var aim_field: BrickField = null
var aim_id := -1
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")


func _ready() -> void:
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_look(Vector2(event.relative) * mouse_sensitivity)
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event is InputEventMouseButton and event.pressed and Input.mouse_mode != Input.MOUSE_MODE_CAPTURED:
		Input.mouse_mode = Input.MOUSE_MODE_CAPTURED


func _look(delta: Vector2) -> void:
	rotate_y(-delta.x)
	cam.rotation.x = clampf(cam.rotation.x - delta.y, deg_to_rad(-88), deg_to_rad(88))


func _physics_process(dt: float) -> void:
	var stick := Input.get_vector("look_left", "look_right", "look_up", "look_down")
	if stick != Vector2.ZERO:
		_look(stick * stick_sensitivity * dt)

	var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
	var dir := transform.basis * Vector3(input.x, 0.0, input.y)
	velocity.x = dir.x * walk_speed
	velocity.z = dir.z * walk_speed
	if is_on_floor():
		if Input.is_action_just_pressed("jump"):
			velocity.y = jump_speed
	else:
		velocity.y -= _gravity * dt
	move_and_slide()
	update_aim()


func update_aim() -> void:
	var from := cam.global_position
	var to := from - cam.global_basis.z * reach
	var q := PhysicsRayQueryParameters3D.create(from, to)
	q.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	var f: BrickField = null
	var id := -1
	if hit and BrickField.by_body.has(hit["rid"]):
		f = BrickField.by_body[hit["rid"]]
		id = f.block_at_shape(hit["shape"])
	if f != aim_field or id != aim_id:
		aim_field = f
		aim_id = id
		aim_changed.emit(f, id)
