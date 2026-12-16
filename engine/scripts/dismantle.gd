extends Node
## 해체 규칙 (CLAUDE.md 2장, MVP 4b).
## - 조준 상태 (2026-12-17 사용자 결정):
##   흰 = 그냥 뽑힘
##   노랑 = 주의: 위에 얹힌 블록이 있지만 빼도 떨어지지 않는다 (얹힌 블록도 노랑). 뽑힌다 (규칙 B)
##   빨강 = 빼면 추락: 무너질 블록이 빨강으로 흔들린다. 잠김
## - 뽑기: interact. 누르고 있으면 뽑기 가능한 블록을 PULL_REPEAT 초마다 연속으로 뽑는다
## - 잠김 피드백: 흔들림 + 소리 + 먼저 뺄 블록(하늘색) 표시
## - 들기 한도: carry_max 개. 가득 차면 뽑기가 막힌다 (손 흔들림 + 소리)
## - 내려놓기(임시): deposit 키로 든 블록을 창고로 보낸다. 4c 에서 바구니·창고 동선으로 바꾼다
## - 되돌리기: undo 키, 최근 UNDO_MAX 개 뽑기
## (지지대는 2026-12-17 게임에서 삭제)

signal changed  ## 뽑은 개수가 바뀜 (HUD)
signal full     ## 손이 가득 차서 못 뽑음 (HUD 깜빡임)

const UNDO_MAX := 10
const CARRY_MAX := 20  ## 한 번에 들 수 있는 블록 수 (MVP 4c 바구니 20개와 같음, 스킬로 늘릴 여지)
const PULL_REPEAT := 0.12
const HINT_TIME := 1.6
const C_FREE := Color(1.0, 0.97, 0.85)
const C_CAUTION := Color(1.0, 0.82, 0.15)
const C_RISKY := Color(1.0, 0.30, 0.25)
const O_RED := Color(1.0, 0.08, 0.04, 0.75)
const O_YELLOW := Color(1.0, 0.82, 0.15, 0.55)
const O_HINT := Color(0.35, 0.85, 1.0, 0.55)  ## 먼저 뺄 블록 (노랑·빨강과 겹치지 않게 하늘색)

var player: CharacterBody3D
var highlight: Node
var overlay: Node
var sfx: Node

var carried: Array = []          ## 손에 든 블록 (화면 아래 held_stack 이 보여줌)
var carry_max := CARRY_MAX
var deposited := 0               ## 임시 창고로 보낸 블록 수 (4c 전까지)
var held: Node3D                 ## held_stack.gd
var undo_stack: Array = []

var aim_field: BrickField = null
var aim_id := -1
var aim_state := ""              ## "free" | "caution" | "risky" | ""
var _last_pull := -10.0
var _hint_until := 0.0
var _time := 0.0


func setup(p: CharacterBody3D, hl: Node, ov: Node, fx: Node) -> void:
	player = p
	highlight = hl
	overlay = ov
	sfx = fx
	player.aim_changed.connect(_on_aim)
	held = preload("res://scripts/held_stack.gd").new()
	held.name = "HeldStack"
	player.cam.add_child(held)
	changed.connect(func(): held.set_blocks(carried))


func _on_aim(f: BrickField, id: int) -> void:
	aim_field = f
	aim_id = id
	refresh_aim()


func state_of(f: BrickField, id: int) -> String:
	var s := f.structure
	if s.is_risky(id):
		return "risky"
	if not s.blocks_above(id).is_empty():
		return "caution"
	return "free"


func can_pull(state: String) -> bool:
	return state == "free" or state == "caution"


func refresh_aim() -> void:
	if aim_field == null or aim_id < 0 or not aim_field.structure.blocks.has(aim_id):
		aim_state = ""
		highlight.show_block(null, -1)
		overlay.clear_layer("predict")
		return
	aim_state = state_of(aim_field, aim_id)
	highlight.set_color({"risky": C_RISKY, "caution": C_CAUTION}.get(aim_state, C_FREE))
	highlight.show_block(aim_field, aim_id)
	# 빨강: 빼면 추락할 블록이 흔들린다. 노랑: 위에 얹혔지만 떨어지지 않는 블록
	var e: Array = []
	if aim_state == "risky":
		for b in aim_field.structure.collapse_set(aim_id):
			e.append({"field": aim_field, "id": b, "color": O_RED, "shake": 1.0})
	elif aim_state == "caution":
		for b in aim_field.structure.blocks_above(aim_id):
			e.append({"field": aim_field, "id": b, "color": O_YELLOW, "shake": 0.0})
	if e.is_empty():
		overlay.clear_layer("predict")
	else:
		overlay.set_layer("predict", e)


func _process(dt: float) -> void:
	_time += dt
	if _hint_until > 0.0 and _time > _hint_until:
		_hint_until = 0.0
		overlay.clear_layer("hint")
		overlay.clear_layer("shake")
	if Input.is_action_pressed("interact") and can_pull(aim_state) and not is_full() and _time - _last_pull >= PULL_REPEAT \
			and not Input.is_action_just_pressed("interact"):
		try_pull(aim_field, aim_id)


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and DisplayServer.get_name() != "headless":
		return
	if event.is_action_pressed("interact") and aim_field != null and aim_id >= 0:
		try_pull(aim_field, aim_id)
	elif event.is_action_pressed("undo"):
		undo()
	elif event.is_action_pressed("deposit"):
		deposit()


# ── 뽑기 ─────────────────────────────────────────────

func try_pull(f: BrickField, id: int) -> String:
	## 결과: "pulled" | "risky" | "full". 잠기거나 손이 차면 피드백만 준다.
	var s := f.structure
	var st := state_of(f, id)
	if st == "risky":
		_feedback_locked(f, id, s.hint_for_risky(id), "lock")
		return st
	if is_full():
		sfx.play("lock")
		overlay.set_layer("shake", [{"field": f, "id": id, "color": Color(1, 1, 1, 0.25), "shake": 1.0}])
		_hint_until = _time + 0.5
		full.emit()
		return "full"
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
		e.append({"field": f, "id": b, "color": O_HINT, "shake": 0.0})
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
	var target: Transform3D = held.top_global()
	var tw := mi.create_tween()
	tw.tween_property(mi, "global_transform", target, 0.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_callback(mi.queue_free)


func is_full() -> bool:
	return carried.size() >= carry_max


func deposit() -> int:
	## 임시: 든 블록을 창고로 보낸다 (4c 에서 작업장 창고에 가서 내려놓는 동작으로 바뀐다).
	## 내려놓은 블록은 되돌리기로 다시 꺼내지 않는다.
	var n := carried.size()
	if n == 0:
		return 0
	deposited += n
	carried.clear()
	undo_stack.clear()
	sfx.play("place")
	changed.emit()
	return n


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
