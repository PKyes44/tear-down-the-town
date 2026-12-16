extends Node
## 해체 규칙 (CLAUDE.md 2장, MVP 4b).
## - 조준 상태: 뽑기 가능(흰) / 위에 얹힘(노랑) / 위험(빨강, 무너질 블록이 빨강으로 흔들림)
## - 뽑기: interact. 누르고 있으면 뽑기 가능한 블록을 PULL_REPEAT 초마다 연속으로 뽑는다
## - 잠김 피드백: 흔들림 + 소리 + 먼저 뜯을 블록(노랑) 또는 지지대 자리(노랑 기둥) 표시
## - 임시 지지대: support 키. 받치는 블록이 있으면 회수(안전할 때만), 없으면 설치
## - 되돌리기: undo 키, 최근 UNDO_MAX 개 행동

signal changed  ## 뽑은 개수·지지대 수가 바뀜 (HUD)

const UNDO_MAX := 10
const PULL_REPEAT := 0.12
const HINT_TIME := 1.6
const C_FREE := Color(1.0, 0.97, 0.85)
const C_BLOCKED := Color(1.0, 0.80, 0.20)
const C_RISKY := Color(1.0, 0.30, 0.25)
const O_RED := Color(1.0, 0.08, 0.04, 0.75)
const O_YELLOW := Color(1.0, 0.82, 0.15, 0.55)
const JACK_COLOR := Color(0.95, 0.62, 0.15)

var player: CharacterBody3D
var highlight: Node
var overlay: Node
var sfx: Node

var carried: Array = []          ## 뽑은 블록 (4c 바구니 전까지 개수로만 표시)
var supports_placed := 0         ## 지금까지 세운 지지대 수 (별 ① 기준과 비교)
var max_supports := 0            ## 별 ① 기준 n (plot.json)
var undo_stack: Array = []

var aim_field: BrickField = null
var aim_id := -1
var aim_state := ""              ## "free" | "blocked" | "risky" | ""
var _jacks := {}                 ## [field, cell] 키 문자열 -> Node3D
var _last_pull := -10.0
var _hint_until := 0.0
var _time := 0.0


func setup(p: CharacterBody3D, hl: Node, ov: Node, fx: Node, n_supports: int) -> void:
	player = p
	highlight = hl
	overlay = ov
	sfx = fx
	max_supports = n_supports
	player.aim_changed.connect(_on_aim)


func _on_aim(f: BrickField, id: int) -> void:
	aim_field = f
	aim_id = id
	refresh_aim()


func state_of(f: BrickField, id: int) -> String:
	var s := f.structure
	if not s.is_pullable(id):
		return "blocked"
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
	highlight.set_color({"free": C_FREE, "blocked": C_BLOCKED, "risky": C_RISKY}[aim_state])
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
		_clear_ghost()
	if Input.is_action_pressed("interact") and aim_state == "free" and _time - _last_pull >= PULL_REPEAT \
			and not Input.is_action_just_pressed("interact"):
		try_pull(aim_field, aim_id)


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and DisplayServer.get_name() != "headless":
		return
	if event.is_action_pressed("interact") and aim_field != null and aim_id >= 0:
		try_pull(aim_field, aim_id)
	elif event.is_action_pressed("support") and aim_field != null and aim_id >= 0:
		toggle_support(aim_field, aim_id, player.aim_point if "aim_point" in player else Vector3.ZERO)
	elif event.is_action_pressed("undo"):
		undo()


# ── 뽑기 ─────────────────────────────────────────────

func try_pull(f: BrickField, id: int) -> String:
	## 결과: "pulled" | "blocked" | "risky". 잠기면 피드백만 준다.
	var s := f.structure
	var st := state_of(f, id)
	if st == "blocked":
		_feedback_locked(f, id, s.blocks_above(id), {}, "thud")
		return st
	if st == "risky":
		var hint := s.hint_for_risky(id)
		_feedback_locked(f, id, hint.get("blocks", []), hint, "lock")
		return st
	var b := s.remove_block(id)
	var gone := s.drop_orphan_supports()
	for cell in gone:
		_remove_jack(f, cell)
	f.hide_block(id)
	carried.append(b)
	_push_undo({"op": "pull", "field": f, "block": b, "supports": gone})
	_last_pull = _time
	sfx.play("pop")
	_fly_to_hand(f, id, b)
	changed.emit()
	player.update_aim()
	refresh_aim()
	return "pulled"


func _feedback_locked(f: BrickField, id: int, first: Array, hint: Dictionary, sound: String) -> void:
	sfx.play(sound)
	overlay.set_layer("shake", [{"field": f, "id": id, "color": Color(1, 1, 1, 0.25), "shake": 1.0}])
	var e: Array = []
	for b in first:
		e.append({"field": f, "id": b, "color": O_YELLOW, "shake": 0.0})
	overlay.set_layer("hint", e)
	_clear_ghost()
	if hint.has("support"):
		_show_ghost(f, hint["support"])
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


# ── 지지대 ───────────────────────────────────────────

func toggle_support(f: BrickField, id: int, near := Vector3.ZERO) -> String:
	## 받치는 지지대가 있으면 회수, 없으면 설치. 결과: "placed" | "removed" | "locked" | "none"
	var s := f.structure
	var under := s.supports_under(id)
	if not under.is_empty():
		return remove_support(f, under[0])
	var prefer := f.world_to_cell2(near) if near != Vector3.ZERO else Vector2i(-99999, -99999)
	var cell = s.support_cell_for(id, prefer)
	if cell == null:
		sfx.play("thud")
		return "none"
	return place_support(f, cell)


func place_support(f: BrickField, cell: Vector3i) -> String:
	f.structure.add_support(cell)
	_add_jack(f, cell)
	supports_placed += 1
	_push_undo({"op": "support_add", "field": f, "cell": cell})
	sfx.play("place")
	changed.emit()
	refresh_aim()
	return "placed"


func remove_support(f: BrickField, cell: Vector3i, record := true) -> String:
	var s := f.structure
	s.remove_support(cell)
	if not s.is_stable():
		# 빼면 무너진다 → 잠금, 무너질 블록 빨강 표시
		var falling := s.unstable_blocks()
		s.add_support(cell)
		sfx.play("lock")
		var e: Array = []
		for b in falling:
			e.append({"field": f, "id": b, "color": O_RED, "shake": 1.0})
		overlay.set_layer("hint", e)
		_hint_until = _time + HINT_TIME
		return "locked"
	_remove_jack(f, cell)
	if record:
		_push_undo({"op": "support_remove", "field": f, "cell": cell})
	sfx.play("place")
	changed.emit()
	refresh_aim()
	return "removed"


func _jack_key(f: BrickField, cell: Vector3i) -> String:
	return "%s|%d,%d,%d" % [f.field_id, cell.x, cell.y, cell.z]


func _make_post(f: BrickField, cell: Vector3i, color: Color) -> Node3D:
	## 칸 아래 땅(또는 아래 블록 윗면)에서 블록 아랫면까지 세운 기둥 + 받침판.
	var base_l := f.structure.support_base_layer(cell)
	var h := (cell.z - base_l) * Bricks.GL
	var root := Node3D.new()
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = 0.7
	if color.a < 1.0:
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	var post := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.03
	cyl.bottom_radius = 0.035
	cyl.height = maxf(h - 0.03, 0.02)
	post.mesh = cyl
	post.material_override = m
	post.position.y = (h - 0.03) * 0.5
	root.add_child(post)
	for y in [0.0, h - 0.03]:
		var plate := MeshInstance3D.new()
		var bx := BoxMesh.new()
		bx.size = Vector3(0.15, 0.03, 0.15)
		plate.mesh = bx
		plate.material_override = m
		plate.position.y = y + 0.015
		root.add_child(plate)
	get_parent().add_child(root)
	root.global_position = f.cell_bottom_center(Vector3i(cell.x, cell.y, base_l))
	return root


func _add_jack(f: BrickField, cell: Vector3i) -> void:
	_jacks[_jack_key(f, cell)] = _make_post(f, cell, JACK_COLOR)


func _remove_jack(f: BrickField, cell: Vector3i) -> void:
	var k := _jack_key(f, cell)
	if _jacks.has(k):
		_jacks[k].queue_free()
		_jacks.erase(k)


func jack_count() -> int:
	return _jacks.size()


var _ghost: Node3D = null


func _show_ghost(f: BrickField, cell: Vector3i) -> void:
	_ghost = _make_post(f, cell, Color(1.0, 0.85, 0.2, 0.55))


func _clear_ghost() -> void:
	if _ghost != null:
		_ghost.queue_free()
		_ghost = null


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
			for cell in e["supports"]:
				f.structure.add_support(cell)
				_add_jack(f, cell)
			f.show_block(int(b["id"]))
			carried.erase(b)
		"support_add":
			f.structure.remove_support(e["cell"])
			_remove_jack(f, e["cell"])
			supports_placed -= 1
		"support_remove":
			f.structure.add_support(e["cell"])
			_add_jack(f, e["cell"])
	sfx.play("undo")
	changed.emit()
	player.update_aim()
	refresh_aim()
	return true
