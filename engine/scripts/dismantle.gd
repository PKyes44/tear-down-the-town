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
## - 통제 붕괴 (2026-12-17 MVP): collapse_mode 키로 모드를 켜면 조준만 해도 덩어리(빨강 흔들림)와
##   예상 손상·추가 시간이 보인다. interact 를 t_collapse_hold 초 누르면 무너져 물리로 바닥에 떨어지고,
##   멈추면 DebrisPile 로 넘어간다. 덩어리 = 조준한 층부터 위, 가로 반경 collapse_radius_m 안 + 그래서 뜨는 블록
## - 떨어진 블록은 아무거나 바로 줍는다
## (지지대는 2026-12-17 게임에서 삭제)

signal changed  ## 뽑은 개수가 바뀜 (HUD)
signal full     ## 손이 가득 차서 못 뽑음 (HUD 깜빡임)
signal collapse_changed  ## 붕괴 모드·미리보기·누르는 진행도가 바뀜 (HUD)

const UNDO_MAX := 10
const CARRY_MAX := 4  ## 한 번에 들 수 있는 블록 수 (2026-12-17 사용자 결정 4개, balance.json carry_max, 스킬로 늘릴 여지)
const BALANCE := "res://data/balance.json"
const REACH_NORMAL := 3.0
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
var debris: DebrisPile
var bal := {}

var aim_pile: DebrisPile = null
var aim_item := -1

var collapse_mode := false
var preview := {}                ## {"ids", "n", "cracked", "broken", "extra_s", "ok"}
var hold := 0.0                  ## 붕괴 길게 누르기 진행 (0..1)
var _falling := {}               ## 떨어지는 중: {"bodies": [[RigidBody3D, block, mesh_local]], "t": 초, "undo": {...}}
var undo_stack: Array = []

var aim_field: BrickField = null
var aim_id := -1
var aim_state := ""              ## "free" | "caution" | "risky" | ""
var _last_pull := -10.0
var _hint_until := 0.0
var _time := 0.0


func setup(p: CharacterBody3D, hl: Node, ov: Node, fx: Node, pile: DebrisPile) -> void:
	bal = JSON.parse_string(FileAccess.get_file_as_string(BALANCE))
	carry_max = int(bal.get("carry_max", CARRY_MAX))
	debris = pile
	player = p
	highlight = hl
	overlay = ov
	sfx = fx
	player.aim_changed.connect(_on_aim)
	player.debris_aim_changed.connect(_on_debris_aim)
	held = preload("res://scripts/held_stack.gd").new()
	held.name = "HeldStack"
	player.cam.add_child(held)
	changed.connect(func(): held.set_blocks(carried))


func _on_aim(f: BrickField, id: int) -> void:
	aim_field = f
	aim_id = id
	refresh_aim()


func _on_debris_aim(pile: DebrisPile, item: int) -> void:
	aim_pile = pile
	aim_item = item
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
	hold = 0.0
	if aim_pile != null and aim_item >= 0 and aim_pile.items.has(aim_item):
		aim_state = "debris"
		highlight.set_color(C_FREE)
		highlight.show_box(aim_pile.item_global_aabb(aim_item))
		overlay.clear_layer("predict")
		_set_preview({})
		return
	if aim_field == null or aim_id < 0 or not aim_field.structure.blocks.has(aim_id):
		aim_state = ""
		highlight.show_block(null, -1)
		overlay.clear_layer("predict")
		_set_preview({})
		return
	if collapse_mode:
		aim_state = "collapse"
		_refresh_collapse_preview()
		return
	_set_preview({})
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
	elif Input.is_action_pressed("interact") and aim_state == "debris" and not is_full() and _time - _last_pull >= PULL_REPEAT \
			and not Input.is_action_just_pressed("interact"):
		pick_debris(aim_pile, aim_item)
	# 통제 붕괴: 길게 누르기
	if aim_state == "collapse" and preview.get("ok", false) and _falling.is_empty() \
			and (Input.is_action_pressed("interact") or _test_hold):
		hold = minf(1.0, hold + dt / float(bal["t_collapse_hold"]))
		collapse_changed.emit()
		if hold >= 1.0:
			hold = 0.0
			execute_collapse(aim_field, preview["ids"])
	elif hold > 0.0:
		hold = 0.0
		collapse_changed.emit()
	if not _falling.is_empty():
		_falling["t"] += dt
		if _falling["t"] >= float(bal["collapse_settle_s"]):
			_settle()


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and DisplayServer.get_name() != "headless":
		return
	if event.is_action_pressed("collapse_mode"):
		set_collapse_mode(not collapse_mode)
	elif event.is_action_pressed("interact") and aim_state == "debris":
		pick_debris(aim_pile, aim_item)
	elif event.is_action_pressed("interact") and aim_state != "collapse" and aim_field != null and aim_id >= 0:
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


# ── 떨어진 블록 줍기 ─────────────────────────────────

func pick_debris(pile: DebrisPile, item: int) -> String:
	if pile == null or not pile.items.has(item):
		return "none"
	if is_full():
		sfx.play("lock")
		full.emit()
		return "full"
	var e := pile.remove(item)
	var b: Dictionary = e["block"]
	carried.append(b)
	_push_undo({"op": "pick", "pile": pile, "item": item, "block": b, "xf": e["xf"]})
	_last_pull = _time
	sfx.play("pop")
	changed.emit()
	player.update_aim()
	refresh_aim()
	return "picked"


# ── 통제 붕괴 ─────────────────────────────────────────

var _test_hold := false  ## 테스트에서 길게 누르기를 흉내 낸다


func set_collapse_mode(on: bool) -> void:
	collapse_mode = on
	player.reach = float(bal["collapse_reach_m"]) if on else REACH_NORMAL
	sfx.play("place" if on else "undo")
	player.update_aim()
	refresh_aim()
	collapse_changed.emit()


func collapse_chunk(f: BrickField, id: int) -> Array[int]:
	## 조준한 층부터 위로, 가로 반경 안의 블록 + 그것들을 빼면 뜨는 블록.
	## 물리 상한(collapse_max_bodies)을 넘으면 반경을 줄인다. 그래도 넘으면 빈 배열.
	var s := f.structure
	var L := s.layer(id)
	var c0 := f.block_global_aabb(id).get_center()
	var max_n := int(bal["collapse_max_bodies"])
	var dist := {}
	for b in s.blocks:
		if s.layer(b) >= L:
			var c := f.block_global_aabb(b).get_center()
			dist[b] = Vector2(c.x - c0.x, c.z - c0.z).length()
	var r := float(bal["collapse_radius_m"])
	while r >= 0.0:
		var core: Array[int] = []
		for b in dist:
			if dist[b] <= r or b == id:
				core.append(b)
		var all: Array[int] = core.duplicate()
		all.append_array(s.collapse_set_multi(core))
		if all.size() <= max_n:
			return all
		r -= 0.15
	return []


func collapse_damage(n: int) -> Dictionary:
	## CLAUDE.md 2장 공식. 스킬이 생기면 t_* 값이 스킬 상태로 바뀐다.
	var t_normal := n * float(bal["t_dismantle"])
	var t_free := float(bal["t_collapse_hold"]) + n * float(bal["t_pickup_debris"])
	var need := maxf(0.0, float(bal["collapse_ratio"]) * t_normal - t_free)
	var broken := mini(n, int(floor(need * 0.25 / float(bal["t_broken_restore"]))))
	var cracked := mini(n - broken, int(floor(need * 0.75 / float(bal["t_glue"]))))
	return {"n": n, "cracked": cracked, "broken": broken,
		"extra_s": (float(bal["collapse_ratio"]) - 1.0) * t_normal}


func _refresh_collapse_preview() -> void:
	if not _falling.is_empty():  # 떨어지는 동안은 다음 덩어리를 보여주지 않는다
		highlight.show_block(null, -1)
		overlay.clear_layer("predict")
		_set_preview({"ids": [], "ok": false})
		return
	var ids := collapse_chunk(aim_field, aim_id)
	var e: Array = []
	for b in ids:
		e.append({"field": aim_field, "id": b, "color": O_RED, "shake": 1.0})
	highlight.set_color(C_RISKY)
	highlight.show_block(aim_field, aim_id)
	if e.is_empty():
		overlay.clear_layer("predict")
		_set_preview({"ids": [], "ok": false})
		return
	overlay.set_layer("predict", e)
	var d := collapse_damage(ids.size())
	d["ids"] = ids
	d["ok"] = true
	_set_preview(d)


func _set_preview(p: Dictionary) -> void:
	preview = p
	collapse_changed.emit()


func execute_collapse(f: BrickField, ids: Array) -> bool:
	if ids.is_empty() or not _falling.is_empty():
		return false
	var s := f.structure
	var dmg := collapse_damage(ids.size())
	# 손상은 높이 있던 블록부터 (더 멀리 떨어짐). MVP 에는 분쇄기가 없어 파손도 금 감으로 처리한다
	var order: Array = ids.duplicate()
	order.sort_custom(func(a, b): return s.layer(a) > s.layer(b))
	var n_damage: int = dmg["cracked"] + dmg["broken"]
	var c0 := Vector3.ZERO
	for id in ids:
		c0 += f.block_global_aabb(id).get_center()
	c0 /= ids.size()
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(ids)
	var originals: Array = []
	var bodies: Array = []
	var k := 0
	for id in order:
		var xf := f.global_transform * f.instance_transform_of(id)
		var box := f.block_global_aabb(id)
		var b0 := s.remove_block(id)
		originals.append(b0)
		f.hide_block(id)
		var b: Dictionary = b0.duplicate(true)
		b["from_collapse"] = true
		if k < n_damage and b.get("condition", "ok") in ["ok", "dirty"]:
			b["condition"] = "cracked"
		k += 1
		bodies.append(_spawn_falling(b, xf, box, c0, rng))
	_falling = {"bodies": bodies, "t": 0.0, "field": f, "originals": originals}
	sfx.play("thud")
	overlay.clear_layer("predict")
	player.update_aim()
	refresh_aim()
	return true


func _spawn_falling(b: Dictionary, xf: Transform3D, box: AABB, c0: Vector3, rng: RandomNumberGenerator) -> Array:
	var rb := RigidBody3D.new()
	rb.mass = 0.3
	rb.collision_layer = BrickField.LAYER_FALLING
	rb.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_FALLING
	var cs := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	var local_size := (xf.basis.inverse() * box.size).abs()
	shape.size = local_size - Vector3.ONE * 0.004
	cs.shape = shape
	rb.add_child(cs)
	var mi := MeshInstance3D.new()
	mi.mesh = BrickMeshes.get_mesh(b["type"])
	var m := StandardMaterial3D.new()
	# 폐허 색에 가깝게 (바랜 색). 1~2초만 보이므로 단순 재질
	m.albedo_color = Bricks.palette_color(b["color"]).lerp(Color(0.45, 0.43, 0.38), 0.4) * 0.8
	m.roughness = 1.0
	mi.material_override = m
	rb.add_child(mi)
	get_parent().add_child(rb)
	rb.global_transform = Transform3D(xf.basis, box.get_center())
	var mesh_local := rb.global_transform.affine_inverse() * xf
	mi.transform = mesh_local
	var out := box.get_center() - c0
	out.y = 0.0
	rb.linear_velocity = out.normalized() * rng.randf_range(0.3, 1.0) + Vector3(rng.randf_range(-0.3, 0.3), 0.0, rng.randf_range(-0.3, 0.3))
	rb.angular_velocity = Vector3(rng.randf_range(-2, 2), rng.randf_range(-2, 2), rng.randf_range(-2, 2))
	return [rb, b, mesh_local]


func _settle() -> void:
	## 떨어진 블록을 멈추고 DebrisPile 인스턴스로 되돌린다 (CLAUDE.md 11장).
	## 건물을 뚫고 떨어졌으므로, 남은 벽 안에 박힌 블록은 건물 중심에서 바깥쪽으로 밀어 빈 바닥에 놓는다.
	var f: BrickField = _falling["field"]
	var list: Array = []
	for e in _falling["bodies"]:
		var rb: RigidBody3D = e[0]
		var xf: Transform3D = rb.global_transform * (e[2] as Transform3D)
		if xf.origin.y < -0.05:  # 바닥 밑으로 빠지면 바닥 위로 올린다
			xf.origin.y = 0.0
		xf = _push_out_of_structure(f, e[1], xf)
		list.append([e[1], xf])
		rb.queue_free()
	var item_ids := debris.add_many(list)
	_push_undo({"op": "collapse", "field": _falling["field"], "blocks": _falling["originals"], "items": item_ids})
	_falling = {}
	sfx.play("place")
	player.update_aim()
	refresh_aim()


func _push_out_of_structure(f: BrickField, b: Dictionary, xf: Transform3D) -> Transform3D:
	var mesh := BrickMeshes.get_mesh(b["type"])
	var center := f.global_transform * f.structure_center()
	var dir := (xf * mesh.get_aabb()).get_center() - center
	dir.y = 0.0
	dir = dir.normalized() if dir.length() > 0.01 else Vector3.RIGHT
	var step := 0
	while step < 80 and f.overlaps_structure(xf * mesh.get_aabb()):
		xf.origin += dir * 0.1
		step += 1
	return xf


func is_falling() -> bool:
	return not _falling.is_empty()


# ── 되돌리기 ─────────────────────────────────────────

func _push_undo(e: Dictionary) -> void:
	undo_stack.append(e)
	while undo_stack.size() > UNDO_MAX:
		undo_stack.pop_front()


func undo() -> bool:
	if undo_stack.is_empty() or not _falling.is_empty():
		return false
	var e: Dictionary = undo_stack.pop_back()
	var f: BrickField = e.get("field")
	match e["op"]:
		"pick":
			var pile: DebrisPile = e["pile"]
			pile.put_back(e["item"], e["block"], e["xf"])
			carried.erase(e["block"])
		"collapse":
			for item in e["items"]:
				if debris.items.has(item):
					debris.remove(item)
			for b in e["blocks"]:
				f.structure.add_block(b)
				f.show_block(int(b["id"]))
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
