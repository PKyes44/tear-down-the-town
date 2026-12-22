extends Node
## 해체 규칙 (CLAUDE.md 2장, MVP 4b).
## - 조준 상태 (2026-12-17 사용자 결정):
##   흰 = 그냥 뽑힘 (위에 블록이 얹혀 있어도 떨어지지 않으면 흰, 규칙 B)
##   빨강 = 빼면 추락: 무너질 블록이 빨강으로 흔들린다. 잠김
## - 뽑기: interact. 누르고 있으면 뽑기 가능한 블록을 PULL_REPEAT 초마다 연속으로 뽑는다
## - 잠김 피드백: 흔들림 + 소리 + 먼저 뺄 블록(하늘색) 표시
## - 들기 한도: carry_max 개. 가득 차면 뽑기가 막힌다 (손 흔들림 + 소리)
## - 내려놓기: 작업장 입고함 앞에서 deposit 키(또는 입고함 클릭)로 든 블록을 넣는다 (직접 운반)
## - 되돌리기: undo 키, 최근 UNDO_MAX 개 뽑기
## - 통제 붕괴 (2026-12-17 MVP, 해체 갈래 스킬로 해금: Skills.collapse): collapse_mode 키로 모드를 켜면 조준만 해도 덩어리(빨강 흔들림)와
##   예상 손상이 보인다. interact 를 t_collapse_hold 초 누르면 무너져 물리로 떨어지고 (벽에 걸리면
##   바깥으로 밀어 바닥까지), 멈추면 DebrisPile 로 넘어간다. 덩어리 = 조준한 층부터 위, 가로 반경 collapse_radius_m 안 + 그래서 뜨는 블록
## - 떨어진 블록은 아무거나 바로 줍는다
## - 사다리 (기본 공구, 2026-12-17): ladder 키로 조준한 벽에 기대거나 바닥에 세우고, 다시 누르면 회수
## - 던지기 (2026-12-17): throw 키로 든 블록 맨 위 1개를 조준 방향으로 던진다. 떨어진 블록으로 남아 다시 주울 수 있다. 손상 없음
## (지지대는 2026-12-17 게임에서 삭제)

signal changed  ## 뽑은 개수가 바뀜 (HUD)
signal full     ## 손이 가득 차서 못 뽑음 (HUD 깜빡임)
signal collapse_changed
signal part_completed(field: BrickField, part_index: int, sp: int)  ## 부위 하나를 다 뜯음 → SP
signal warn(kind: String)   ## "risky": 붕괴 위험이라 못 뺌 (화면 아래 경고)  ## 붕괴 모드·미리보기·누르는 진행도가 바뀜 (HUD)

const UNDO_MAX := 10
const CARRY_MAX := 4  ## 한 번에 들 수 있는 블록 수 (2026-12-17 사용자 결정 4개, balance.json carry_max, 스킬로 늘릴 여지)
const BALANCE := "res://data/balance.json"
const REACH_NORMAL := 3.0  ## 기본값. 실제 값은 reach_normal (스킬 "긴 팔")
const HIGH_M := 0.6  ## 이보다 높이 멈춘 떨어진 블록은 바깥으로 밀어 떨어뜨린다
const PULL_REPEAT := 0.12  ## 기본값. 실제 값은 pull_repeat (스킬 "빠른 손")
var pull_repeat := PULL_REPEAT
var reach_normal := REACH_NORMAL
var throw_speed := 6.0
const HINT_TIME := 1.6
const C_FREE := Color(1.0, 0.97, 0.85)
const C_RISKY := Color(1.0, 0.30, 0.25)
const O_RED := Color(1.0, 0.08, 0.04, 0.75)
const O_HINT := Color(0.35, 0.85, 1.0, 0.55)  ## 먼저 뺄 블록 (노랑·빨강과 겹치지 않게 하늘색)

var player: CharacterBody3D
var highlight: Node
var overlay: Node
var sfx: Node

var carried: Array = []          ## 손에 든 블록 (화면 아래 held_stack 이 보여줌)
var carry_max := CARRY_MAX
var deposited := 0               ## 작업장 입고함에 넣은 블록 수
var workshop: Workshop = null     ## main 이 연결. 없으면 (테스트) 어디서나 내려놓기
var held: Node3D                 ## held_stack.gd
var debris: DebrisPile
var ladder: Ladder
var bal := {}

var aim_pile: DebrisPile = null
var aim_item := -1

var collapse_mode := false
var preview := {}                ## {"ids", "n", "cracked", "broken", "extra_s", "ok"}
var hold := 0.0                  ## 붕괴 길게 누르기 진행 (0..1)
var _thrown: Array = []          ## 날아가는 중: [{"rb", "block", "mesh_local", "t"}]
var _falling := {}               ## 떨어지는 중: {"bodies": [[RigidBody3D, block, mesh_local]], "t": 초, "undo": {...}}
var undo_stack: Array = []

var aim_field: BrickField = null
var aim_id := -1
var aim_state := ""              ## "free" | "risky" | "collapse" | "debris" | ""
var _last_pull := -10.0
var _hint_until := 0.0
var _time := 0.0


func setup(p: CharacterBody3D, hl: Node, ov: Node, fx: Node, pile: DebrisPile) -> void:
	bal = JSON.parse_string(FileAccess.get_file_as_string(BALANCE))
	carry_max = int(bal.get("carry_max", CARRY_MAX))
	Skills.changed.connect(apply_skills)
	apply_skills.call_deferred()
	debris = pile
	player = p
	highlight = hl
	overlay = ov
	sfx = fx
	player.aim_changed.connect(_on_aim)
	player.debris_aim_changed.connect(_on_debris_aim)
	ladder = Ladder.new()
	ladder.name = "Ladder"
	get_parent().add_child.call_deferred(ladder)
	held = preload("res://scripts/held_stack.gd").new()
	held.name = "HeldStack"
	player.cam.add_child(held)
	changed.connect(func(): held.set_blocks(carried))


func _on_aim(f: BrickField, id: int) -> void:
	if f != null and not f.pullable:
		f = null
		id = -1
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
	return "free"


func can_pull(state: String) -> bool:
	return state == "free"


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
	highlight.set_color(C_RISKY if aim_state == "risky" else C_FREE)
	highlight.show_block(aim_field, aim_id)
	# 빨강: 빼면 추락할 블록이 흔들린다 (노랑 주의 표시는 2026-12-17 삭제)
	var e: Array = []
	if aim_state == "risky":
		for b in aim_field.structure.collapse_set(aim_id):
			e.append({"field": aim_field, "id": b, "color": O_RED, "shake": 0.0, "pulse": 0.0})  # 색만 (2026-12-17 흔들림 삭제)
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
	if Input.is_action_pressed("interact") and can_pull(aim_state) and not is_full() and _time - _last_pull >= pull_repeat \
			and not Input.is_action_just_pressed("interact"):
		try_pull(aim_field, aim_id)
	elif Input.is_action_pressed("interact") and aim_state == "debris" and not is_full() and _time - _last_pull >= pull_repeat \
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
	_update_thrown(dt)
	if not _falling.is_empty():
		_falling["t"] += dt
		_update_falling()


func _unhandled_input(event: InputEvent) -> void:
	if Input.mouse_mode != Input.MOUSE_MODE_CAPTURED and DisplayServer.get_name() != "headless":
		return
	if event.is_action_pressed("collapse_mode"):
		if Skills.collapse or collapse_mode:
			set_collapse_mode(not collapse_mode)
		else:
			sfx.play("lock")  # 스킬을 아직 안 배움
	elif event.is_action_pressed("interact") and workshop != null and workshop.aim in ["intake", "bin"]:
		deposit()
	elif event.is_action_pressed("interact") and aim_state == "debris":
		pick_debris(aim_pile, aim_item)
	elif event.is_action_pressed("interact") and aim_state != "collapse" and aim_field != null and aim_id >= 0:
		try_pull(aim_field, aim_id)
	elif event.is_action_pressed("undo"):
		undo()
	elif event.is_action_pressed("throw"):
		throw_block()
	elif event.is_action_pressed("ladder"):
		toggle_ladder()
	elif event.is_action_pressed("deposit"):
		deposit()
	elif event.is_action_pressed("field_bin") and workshop != null:
		sfx.play("place" if workshop.place_bin() == "placed" else "lock")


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
		_hint_until = _time + 0.5
		full.emit()
		return "full"
	var b := s.remove_block(id)
	b["_vis"] = f.visual_data(id)  # 든 블록도 건물에 있을 때와 같은 색·무늬
	f.hide_block(id)
	carried.append(b)
	_push_undo({"op": "pull", "field": f, "block": b})
	_last_pull = _time
	sfx.play("pop")
	_fly_to_hand(f, id, b)
	check_parts(f)
	changed.emit()
	player.update_aim()
	refresh_aim()
	return "pulled"


func _feedback_locked(f: BrickField, id: int, first: Array, sound: String) -> void:
	sfx.play(sound)
	warn.emit("risky")  # 흔들림 대신 화면 아래 경고 (2026-12-17)
	var e: Array = []
	for b in first:
		e.append({"field": f, "id": b, "color": O_HINT, "shake": 0.0, "pulse": 0.0})
	overlay.set_layer("hint", e)
	_hint_until = _time + HINT_TIME


func _fly_to_hand(f: BrickField, id: int, b: Dictionary) -> void:
	if DisplayServer.get_name() == "headless":
		return
	var mi := BrickVisual.make(b, false)
	get_parent().add_child(mi)
	mi.global_transform = f.global_transform * f.instance_transform_of(id)
	var target: Transform3D = held.top_global()
	var tw := mi.create_tween()
	tw.tween_property(mi, "global_transform", target, 0.15).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
	tw.tween_callback(mi.queue_free)


func is_full() -> bool:
	return carried.size() >= carry_max


func deposit(force := false) -> int:
	## 든 블록을 작업장 입고함에 넣는다 (직접 날라야 함, 2026-12-17 사용자 결정).
	## 입고함 근처가 아니면 못 넣는다 (force = 테스트). 넣은 블록은 되돌리기로 다시 꺼내지 않는다.
	var n := carried.size()
	if n == 0:
		return 0
	if workshop != null:
		if force or workshop.can_deposit():
			workshop.receive(carried)
		elif workshop.can_bin():  # 현장 수거함 (스킬)
			workshop.bin_receive(carried)
		else:
			sfx.play("lock")
			warn.emit("far")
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


# ── 사다리 ─────────────────────────────────────────

func toggle_ladder() -> String:
	if ladder.placed:
		player.exit_ladder(ladder)
		ladder.pick_up()
		sfx.play("undo")
		return "picked"
	var cam: Camera3D = player.cam
	var from := cam.global_position
	var q := PhysicsRayQueryParameters3D.create(from, from - cam.global_basis.z * reach_normal)
	q.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_STRUCTURE | BrickField.LAYER_DEBRIS
	var space := player.get_world_3d().direct_space_state
	var hit := space.intersect_ray(q)
	if hit.is_empty():
		sfx.play("lock")
		return "no_target"
	var n: Vector3 = hit["normal"]
	var p: Vector3 = hit["position"]
	var wall: BrickField = BrickField.by_body.get(hit["rid"])
	var base: Vector3
	var out: Vector3
	if absf(n.y) < 0.5 and wall != null:
		out = Vector3(n.x, 0.0, n.z).normalized()
		var foot := p + out * Ladder.WALL_GAP
		var down := PhysicsRayQueryParameters3D.create(foot + Vector3.UP * 0.05, foot - Vector3.UP * 10.0)
		down.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_STRUCTURE
		var g := space.intersect_ray(down)
		base = g["position"] if not g.is_empty() else Vector3(foot.x, 0.0, foot.z)
	elif n.y >= 0.5:
		base = p
		out = -cam.global_basis.z
		wall = null
	else:
		sfx.play("lock")
		return "no_target"
	ladder.place(base, out, wall)
	sfx.play("place")
	return "wall" if wall != null else "floor"


# ── 던지기 ─────────────────────────────────────────

const THROW_SPEED := 6.0
const THROW_SETTLE_MAX := 3.0


func throw_block() -> String:
	if carried.is_empty():
		return "empty"
	if _thrown.size() + (_falling.get("bodies", []) as Array).size() >= int(bal["collapse_max_bodies"]):
		return "busy"
	var b: Dictionary = carried.pop_back()
	var cam: Camera3D = player.cam
	var fwd := -cam.global_basis.z
	var mesh := BrickMeshes.get_mesh(b["type"])
	var size := mesh.get_aabb().size
	# 블록 실제 크기로 눈앞 (손 쪽 오른쪽 아래)에서 출발. 긴 변이 진행 방향을 향한다
	var basis := Basis(Vector3.UP, player.rotation.y)
	var start := cam.global_position + fwd * (0.35 + size.z * 0.5) + cam.global_basis.x * 0.15 - Vector3.UP * 0.15
	var xf := Transform3D(basis, start) * Transform3D(Basis(), -mesh.get_aabb().get_center())
	var wsize := (basis * size).abs()
	var box := AABB(start - wsize * 0.5, wsize)
	var rng := RandomNumberGenerator.new()
	rng.randomize()
	var e := _spawn_falling(b, xf, box, start, rng)
	var rb: RigidBody3D = e[0]
	rb.linear_velocity = fwd * throw_speed + Vector3.UP * 1.5
	rb.angular_velocity = Vector3(rng.randf_range(-3, 3), rng.randf_range(-1, 1), rng.randf_range(-3, 3))
	_thrown.append({"rb": rb, "block": b, "mesh_local": e[2], "t": 0.0})
	changed.emit()  # 던질 때·떨어질 때 소리 없음 (2026-12-17 사용자 결정)
	return "thrown"


func _update_thrown(dt: float) -> void:
	var done: Array = []
	for e in _thrown:
		e["t"] += dt
		var rb: RigidBody3D = e["rb"]
		if (e["t"] > 0.6 and rb.linear_velocity.length() < 0.05 and rb.angular_velocity.length() < 0.1) or e["t"] >= THROW_SETTLE_MAX:
			done.append(e)
	for e in done:
		_thrown.erase(e)
		var rb: RigidBody3D = e["rb"]
		var xf: Transform3D = rb.global_transform * (e["mesh_local"] as Transform3D)
		rb.queue_free()
		var item := debris.add(e["block"], xf)
		_push_undo({"op": "throw", "item": item, "block": e["block"]})
	if not done.is_empty():
		player.update_aim()
		refresh_aim()


func is_throwing() -> bool:
	return not _thrown.is_empty()


# ── 통제 붕괴 ─────────────────────────────────────────

var _test_hold := false  ## 테스트에서 길게 누르기를 흉내 낸다


func apply_skills() -> void:
	## 스킬 트리 값 적용 (Skills.changed). 기본값은 balance.json / 상수
	carry_max = int(Skills.stat("carry_max", float(bal.get("carry_max", CARRY_MAX))))
	pull_repeat = Skills.stat("pull_repeat", PULL_REPEAT)
	reach_normal = Skills.stat("reach", REACH_NORMAL)
	throw_speed = Skills.stat("throw_speed", THROW_SPEED)
	if collapse_mode and not Skills.collapse:
		set_collapse_mode(false)  # 초기화로 스킬을 잃음
	elif not collapse_mode:
		player.reach = reach_normal
	changed.emit()


func set_collapse_mode(on: bool) -> void:
	collapse_mode = on
	player.reach = float(bal["collapse_reach_m"]) if on else reach_normal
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
	var r := Skills.stat("collapse_radius", float(bal["collapse_radius_m"]))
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
	var t_glue: float = workshop.effective_t_glue() if workshop != null else float(bal["t_glue"])
	var cracked := mini(n - broken, int(floor(need * 0.75 / t_glue)))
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
	for b in ids:  # 붕괴 모드: 깜빡임·흔들림 없는 고정 빨강 (2026-12-17 사용자 결정)
		e.append({"field": aim_field, "id": b, "color": O_RED, "shake": 0.0, "pulse": 0.0})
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
		b["_vis"] = f.visual_data(id)
		if k < n_damage and b.get("condition", "ok") in ["ok", "dirty"]:
			b["condition"] = "cracked"
			BrickVisual.set_crack(b, true)
		k += 1
		bodies.append(_spawn_falling(b, xf, box, c0, rng))
	_falling = {"bodies": bodies, "t": 0.0, "field": f, "originals": originals, "items": [],
		"center": f.global_transform * f.structure_center()}
	sfx.play("thud")
	overlay.clear_layer("predict")
	check_parts(f)
	player.update_aim()
	refresh_aim()
	return true


func check_parts(f: BrickField) -> Array[int]:
	## 다 뜯은 부위마다 한 번만 SP 지급 (되돌리기로 블록이 돌아와도 다시 주거나 빼앗지 않는다)
	var done: Array[int] = []
	for i in f.parts.size():
		if f.parts[i]["awarded"]:
			continue
		if f.part_remaining(i).is_empty():
			f.parts[i]["awarded"] = true
			var sp := int(f.parts[i].get("sp", 1))
			Skills.add_sp(sp)
			done.append(i)
			part_completed.emit(f, i, sp)
	return done


func _spawn_falling(b: Dictionary, xf: Transform3D, box: AABB, c0: Vector3, rng: RandomNumberGenerator) -> Array:
	var rb := RigidBody3D.new()
	rb.mass = 0.3
	rb.collision_layer = BrickField.LAYER_FALLING
	rb.can_sleep = false
	rb.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_STRUCTURE | BrickField.LAYER_FALLING | BrickField.LAYER_DEBRIS
	var cs := CollisionShape3D.new()
	var shape := BoxShape3D.new()
	var local_size := (xf.basis.inverse() * box.size).abs()
	shape.size = local_size - Vector3.ONE * 0.004
	cs.shape = shape
	rb.add_child(cs)
	var mi := BrickVisual.make(b)  # 건물·더미와 같은 색·무늬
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


func _update_falling() -> void:
	## 블록마다 따로 멈춘다: 바닥 가까이(HIGH_M 아래) 내려와 느려졌고 벽에 박히지 않았으면 더미로.
	## 벽 위에 걸린 블록은 바깥으로 밀고, 벽에 박힌 블록은 건물 충돌을 잠시 끄고 바깥으로 밀어낸다.
	## 순간이동 없이 모두 물리로 움직인다. 공중에서 얼리지 않는다. 10초는 안전장치.
	var t: float = _falling["t"]
	if t < float(bal["collapse_settle_s"]):
		return
	var f: BrickField = _falling["field"]
	var center: Vector3 = _falling["center"]
	var keep: Array = []
	var done: Array = []
	for e in _falling["bodies"]:
		var rb: RigidBody3D = e[0]
		var xf: Transform3D = rb.global_transform * (e[2] as Transform3D)
		var mesh := BrickMeshes.get_mesh(e[1]["type"])
		var embedded := f.oriented_box_in_structure(xf, mesh.get_aabb())
		var slow := rb.linear_velocity.length() < 0.3
		if (slow and not embedded and rb.global_position.y < HIGH_M) or t >= 10.0:
			done.append([e[1], xf])
			rb.queue_free()
			continue
		keep.append(e)
		var out := rb.global_position - center
		out.y = 0.0
		out = out.normalized() if out.length() > 0.01 else Vector3.RIGHT
		var k: int = rb.get_meta("nudges", 0)
		if embedded:
			# 물리 관통으로 벽·바닥 칸에 살짝 박힘: 건물 충돌을 끄고 위로 띄워 빼낸다. 빠지면 다시 내려앉는다
			rb.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_FALLING
			rb.linear_velocity = Vector3.UP * 0.9 + out * 0.3
			continue
		if k <= 40:
			rb.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_STRUCTURE | BrickField.LAYER_FALLING | BrickField.LAYER_DEBRIS
		if not slow or rb.global_position.y < HIGH_M:
			continue
		# 벽 위에 걸림: 바깥으로 민다. 방향을 조금씩 돌리고 점점 세게. 오래 끼어 있으면 건물 충돌을 끄고 떨어뜨린다
		rb.set_meta("nudges", k + 1)
		if k > 40:
			rb.collision_mask = BrickField.LAYER_GROUND | BrickField.LAYER_FALLING
			continue
		out = out.rotated(Vector3.UP, deg_to_rad(35.0 * ((k % 3) - 1)))
		rb.apply_central_impulse((out * (0.8 + 0.3 * mini(k, 5)) + Vector3.UP * 0.3) * rb.mass)
	if not done.is_empty():
		_falling["items"].append_array(debris.add_many(done))
	_falling["bodies"] = keep
	if keep.is_empty():
		_push_undo({"op": "collapse", "field": f, "blocks": _falling["originals"], "items": _falling["items"]})
		_falling = {}
		sfx.play("place")
		player.update_aim()
		refresh_aim()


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
		"throw":
			if debris.items.has(e["item"]):
				debris.remove(e["item"])
				carried.append(e["block"])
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
