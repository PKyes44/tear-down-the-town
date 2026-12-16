extends Node
## 해체 규칙 (CLAUDE.md 2장, MVP 4b).
## - 조준 상태: 뽑기 가능(흰) / 위험(빨강, 무너질 블록이 빨강으로 흔들림). 규칙 B (2026-12-17):
##   위에 얹혀 있어도 아무것도 무너지지 않으면 뽑힌다
## - 뽑기: interact. 누르고 있으면 뽑기 가능한 블록을 PULL_REPEAT 초마다 연속으로 뽑는다
## - 잠김 피드백: 흔들림 + 소리 + 먼저 뺄 블록(노랑) 표시
## - 되돌리기: undo 키, 최근 UNDO_MAX 개 뽑기
## (지지대는 2026-12-17 게임에서 삭제)

signal changed  ## 뽑은 개수가 바뀜 (HUD)

const UNDO_MAX := 10
const PULL_REPEAT := 0.12
const HINT_TIME := 1.6
const C_FREE := Color(1.0, 0.97, 0.85)
const C_RISKY := Color(1.0, 0.30, 0.25)
const O_RED := Color(1.0, 0.08, 0.04, 0.75)
const O_YELLOW := Color(1.0, 0.82, 0.15, 0.55)

var player: CharacterBody3D
var highlight: Node
var overlay: Node
var sfx: Node

var carried: Array = []          ## 뽑은 블록 (4c 바구니 전까지 개수로만 표시)
var undo_stack: Array = []

var aim_field: BrickField = null
var aim_id := -1
var aim_state := ""              ## "free" | "risky" | ""
var _last_pull := -10.0
var _hint_until := 0.0
var _time := 0.0


func setup(p: CharacterBody3D, hl: Node, ov: Node, fx: Node) -> void:
	player = p
	highlight = hl
	overlay = ov
	sfx = fx
	player.aim_changed.connect(_on_aim)


func _on_aim(f: BrickField, id: int) -> void:
	aim_field = f
	aim_id = id
	refresh_aim()


func state_of(f: BrickField, id: int) -> String:
	var s := f.structure
	if s.is_risky(id):
		return "risky"
	return "free"


func refresh_aim() -> void:
	if aim_field == null or aim_id < 0 or not aim_field.structure.blocks.has(aim_id):
		aim_state = ""
		highlight.show_block(null, -1)
		overlay.clear_layer("predict")
		return
	aim_state = state_of(aim_field, aim_id)
	highlight.set_color(C_RISKY if aim_state == "risky" else C_FREE)
	highlight.show_block(aim_field, aim_id)
	# 붕괴 예측: 위험 블록을 조준하면 무너질 블록들이 빨강으로 흔들린다
	if aim_state == "risky":
		var e: Array = []
		for b in aim_field.structure.collapse_set(aim_id):
			e.append({"field": aim_field, "id": b, "color": O_RED, "shake": 1.0})
		overlay.set_layer("predict", e)
	else:
		overlay.clear_layer("predict")


func _process(dt: float) -> void:
	_time += dt
	if _hint_until > 0.0 and _time > _hint_until:
		_hint_until = 0.0
		overlay.clear_layer("hint")
		overlay.clear_layer("shake")
	if Input.is_action_pressed("interact") and aim_state == "free" and _time - _last_pull >= PULL_REPEAT \
			and not Input.is_action_just_pressed("interact"):
		try_pull(aim_field, aim_id)


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and DisplayServer.get_name() != "headless":
		return
	if event.is_action_pressed("interact") and aim_field != null and aim_id >= 0:
		try_pull(aim_field, aim_id)
	elif event.is_action_pressed("undo"):
		undo()


# ── 뽑기 ─────────────────────────────────────────────

func try_pull(f: BrickField, id: int) -> String:
	## 결과: "pulled" | "risky". 잠기면 피드백만 준다.
	var s := f.structure
	var st := state_of(f, id)
	if st == "risky":
		_feedback_locked(f, id, s.hint_for_risky(id), "lock")
		return st
	var b := s.remove_block(id)
	f.hide_block(id)
	carried.append(b)
	_push_undo({"op": "pull", "field": f, "block": b})
	_last_pull = _time
	sfx.play("pop")
	_fly_to_hand(f, id, b)
	changed.emit()
	player.update_aim()
	refresh_aim()
	return "pulled"


func _feedback_locked(f: BrickField, id: int, first: Array, sound: String) -> void:
	sfx.play(sound)
	overlay.set_layer("shake", [{"field": f, "id": id, "color": Color(1, 1, 1, 0.25), "shake": 1.0}])
	var e: Array = []
	for b in first:
		e.append({"field": f, "id": b, "color": O_YELLOW, "shake": 0.0})
	overlay.set_layer("hint", e)
	_hint_until = _time + HINT_TIME


func _fly_to_hand(f: BrickField, id: int, b: Dictionary) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var mi := MeshInstance3D.new()
	mi.mesh = BrickMeshes.get_mesh(b["type"])
	var m := StandardMaterial3D.new()
	m.albedo_color = Bricks.palette_color(b["color"])
	m.roughness = 0.9
	mi.material_override = m
	get_parent().add_child(mi)
	mi.global_transform = f.global_transform * f.instance_transform_of(id)
	var cam: Camera3D = player.cam
	var target := cam.global_transform * Transform3D(Basis().scaled(Vector3.ONE * 0.35), Vector3(0.18, -0.22, -0.45))
	var tw := mi.create_tween()
	tw.tween_property(mi, "global_transform", target, 0.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_callback(mi.queue_free)


# ── 되돌리기 ─────────────────────────────────────────

func _push_undo(e: Dictionary) -> void:
	undo_stack.append(e)
	while undo_stack.size() > UNDO_MAX:
		undo_stack.pop_front()


func undo() -> bool:
	if undo_stack.is_empty():
		return false
	var e: Dictionary = undo_stack.pop_back()
	var f: BrickField = e["field"]
	match e["op"]:
		"pull":
			var b: Dictionary = e["block"]
			f.structure.add_block(b)
			f.show_block(int(b["id"]))
			carried.erase(b)
	sfx.play("undo")
	changed.emit()
	player.update_aim()
	refresh_aim()
	return true
