class_name Workshop
extends Node3D
## 4c 작업장 (2026-12-17 사용자 결정: 직접 날라야 함, 세척·접착은 길게 누르기, 1회 1개 + 스킬로 증가)
## - 입고함: 든 블록을 넣는다 (G/Y, 또는 입고함을 보고 클릭). 상태별로 나뉜다: ok → 선반, dirty → 세척 대기, cracked/broken → 접착 대기
## - 세척대·접착대: 보고 길게 누르면 한 번에 wash_batch / glue_batch 개 처리 → 선반. 계속 누르고 있으면 이어서 처리
## - 선반: 공용 창고. 종류×색별 수량 (견본 블록 + 숫자)
## - 코르크보드: 클릭하면 스킬창. 스킬 초기화는 작업장 안에서만 (CLAUDE.md 3장)
## 형태는 코드로 만든 단순 박스 플레이스홀더 (CLAUDE.md 8장)

signal changed
signal board_pressed   ## 코르크보드 클릭 → 스킬창

const SIZE := Vector2(6.0, 5.0)    ## 바닥 (x, z) m
const REACH := 3.0
const C_WOOD := Color(0.55, 0.40, 0.27)
const C_WOOD_DARK := Color(0.38, 0.27, 0.18)

static var by_body := {}   ## 몸 RID -> 이름 ("intake" | "wash" | "glue" | "shelf" | "board")

var player: CharacterBody3D
var sfx: Node
var bal: Dictionary
var inventory := {}        ## "type:color" -> 개수 (공용 창고)
var wash_queue: Array = [] ## 세척 대기 블록 dict
var glue_queue: Array = [] ## 접착 대기 블록 dict
var received := 0          ## 입고함에 넣은 총 수
var hold := 0.0            ## 길게 누르기 진행 0..1
var aim := ""              ## 지금 보고 있는 작업대
var _test_hold := ""       ## 테스트: 이 작업대를 누르고 있는 것으로 친다
var _labels := {}
var _shelf_root: Node3D
var _bodies: Array[RID] = []


func setup(p: CharacterBody3D, balance: Dictionary, fx: Node) -> void:
	player = p
	sfx = fx
	bal = balance
	_floor()
	_station("intake", Vector3(-2.1, 0, -1.7), Vector3(0.9, 0.6, 0.7), Color(0.45, 0.42, 0.38), Color(0.2, 0.18, 0.16))
	_station("wash", Vector3(-0.5, 0, -1.9), Vector3(1.1, 0.85, 0.6), C_WOOD, Color(0.35, 0.62, 0.85))
	_station("glue", Vector3(1.1, 0, -1.9), Vector3(1.1, 0.85, 0.6), C_WOOD, Color(0.95, 0.80, 0.30))
	_station("shelf", Vector3(2.75, 0, 0.2), Vector3(0.4, 2.0, 2.8), C_WOOD_DARK, C_WOOD)
	_station("board", Vector3(-2.85, 0, 0.7), Vector3(0.12, 1.7, 1.4), C_WOOD_DARK, Color(0.66, 0.50, 0.33))
	_shelf_root = Node3D.new()
	_shelf_root.name = "ShelfItems"
	add_child(_shelf_root)
	for k in ["intake", "wash", "glue"]:
		var l := Label3D.new()
		l.font = UiFont.korean()
		l.font_size = 48
		l.pixel_size = 0.004
		l.outline_size = 10
		l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		l.no_depth_test = true
		add_child(l)
		_labels[k] = l
	_labels["intake"].position = Vector3(-2.1, 1.05, -1.7)
	_labels["wash"].position = Vector3(-0.5, 1.3, -1.9)
	_labels["glue"].position = Vector3(1.1, 1.3, -1.9)
	Skills.changed.connect(_refresh)
	_refresh()


# ── 규칙 ─────────────────────────────────────────────

func wash_batch() -> int:
	return int(Skills.stat("wash_batch"))


func glue_batch() -> int:
	return int(Skills.stat("glue_batch"))


func hold_time(station: String) -> float:
	var base := float(bal.get("t_wash_hold", 0.5)) if station == "wash" else float(bal.get("t_glue_hold", 1.0))
	return base * Skills.stat("restore_time_mult")


func effective_t_glue() -> float:
	## 통제 붕괴 손상 공식(CLAUDE.md 2장)의 t_접착 = 블록 1개당 실제 접착 시간 (스킬 상태 기준)
	return hold_time("glue") / float(glue_batch())


func player_inside() -> bool:
	if player == null:
		return false
	var l := to_local(player.global_position)
	return absf(l.x) <= SIZE.x * 0.5 + 1.0 and absf(l.z) <= SIZE.y * 0.5 + 1.0


func can_deposit() -> bool:
	## 입고함을 보고 있거나 입고함 1.6 m 안
	if aim == "intake":
		return true
	return player != null and player.global_position.distance_to(to_global(Vector3(-2.1, 0, -1.7))) <= 1.6


func receive(blocks: Array) -> int:
	## 입고함: 상태별로 나눈다. 넣은 수를 돌려준다
	for b in blocks:
		var cond: String = b.get("condition", "ok")
		if cond == "dirty":
			wash_queue.append(b)
		elif cond in ["cracked", "broken"]:
			glue_queue.append(b)
		else:
			_store(b)
	received += blocks.size()
	_refresh()
	return blocks.size()


func process(station: String) -> int:
	## 길게 누르기 한 번이 끝났을 때: 대기열에서 batch 개를 처리해 선반으로
	var q: Array = wash_queue if station == "wash" else glue_queue
	var n := mini(q.size(), wash_batch() if station == "wash" else glue_batch())
	for i in n:
		var b: Dictionary = q.pop_front()
		b["condition"] = "ok"
		if station == "glue":
			b["glued"] = true
		b.erase("_vis")  # 깨끗해진 블록은 선반에서 새 견본 색으로
		_store(b)
	_refresh()
	return n


func _store(b: Dictionary) -> void:
	var k := "%s:%s" % [b["type"], b["color"]]
	inventory[k] = int(inventory.get(k, 0)) + 1


func stock_total() -> int:
	var s := 0
	for k in inventory:
		s += int(inventory[k])
	return s


# ── 매 프레임: 조준한 작업대, 길게 누르기 ─────────────

func _process(dt: float) -> void:
	if player == null:
		return
	Skills.reset_allowed = player_inside()
	var rid: RID = player.aim_rid
	aim = by_body.get(rid, "")
	var holding := _test_hold if _test_hold != "" else (aim if Input.is_action_pressed("interact") else "")
	if holding in ["wash", "glue"] and not (wash_queue if holding == "wash" else glue_queue).is_empty():
		hold += dt / hold_time(holding)
		if hold >= 1.0:
			hold = 0.0
			process(holding)
			sfx.play("pop")
		changed.emit()
	elif hold > 0.0:
		hold = 0.0
		changed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("interact") and aim == "board":
		board_pressed.emit()


# ── 표시 ─────────────────────────────────────────────

func _refresh() -> void:
	if _labels.is_empty():
		return
	_labels["intake"].text = "넣기"
	_labels["wash"].text = "세척 %d  (×%d)" % [wash_queue.size(), wash_batch()]
	_labels["glue"].text = "접착 %d  (×%d)" % [glue_queue.size(), glue_batch()]
	_labels["wash"].modulate = Color(0.75, 0.9, 1.0) if not wash_queue.is_empty() else Color(1, 1, 1, 0.5)
	_labels["glue"].modulate = Color(1.0, 0.92, 0.6) if not glue_queue.is_empty() else Color(1, 1, 1, 0.5)
	_rebuild_shelf()
	changed.emit()


func _rebuild_shelf() -> void:
	## 선반 앞면 (−x 쪽): 6칸 × 5단 견본 블록 + 수량
	for c in _shelf_root.get_children():
		c.queue_free()
	var keys := inventory.keys()
	keys.sort()
	for i in mini(keys.size(), 30):
		var k: String = keys[i]
		var parts := k.split(":")
		var col := i % 6
		var row := i / 6
		var p := Vector3(2.52, 0.22 + row * 0.38, 0.2 - 1.15 + col * 0.46)
		var b := {"type": parts[0], "color": parts[1], "condition": "ok", "id": i}
		var mi := BrickVisual.make(b, false)
		var aabb := BrickMeshes.get_mesh(parts[0]).get_aabb()
		var sc := minf(0.7, 0.36 / maxf(aabb.size.x, aabb.size.z))  # 칸(0.46 m) 안에 들어가게
		mi.scale = Vector3.ONE * sc
		mi.position = p - Vector3(aabb.get_center().x, 0, aabb.get_center().z) * sc + Vector3(-0.05, 0, 0)
		_shelf_root.add_child(mi)
		var l := Label3D.new()
		l.font = UiFont.korean()
		l.text = str(inventory[k])
		l.font_size = 40
		l.pixel_size = 0.0035
		l.outline_size = 8
		l.position = p + Vector3(-0.2, 0.2, 0)
		l.rotation.y = -PI / 2
		_shelf_root.add_child(l)


func _floor() -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(SIZE.x, 0.05, SIZE.y)
	mi.mesh = bm
	mi.position.y = 0.025
	mi.material_override = _mat(Color(0.62, 0.52, 0.40))
	add_child(mi)
	_body("floor", Vector3(0, 0.025, 0), bm.size)


func _station(name: String, pos: Vector3, size: Vector3, body_col: Color, top_col: Color) -> void:
	var root := Node3D.new()
	root.name = name.capitalize()
	root.position = pos
	add_child(root)
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position.y = size.y * 0.5
	mi.material_override = _mat(body_col)
	root.add_child(mi)
	# 윗면 / 앞면 판 (작업대 구분 색)
	var top := MeshInstance3D.new()
	var tm := BoxMesh.new()
	if name in ["shelf", "board"]:
		tm.size = Vector3(0.02, size.y * 0.8, size.z * 0.9)
		top.position = Vector3(-size.x * 0.5 - 0.011, size.y * 0.5, 0)
	else:
		tm.size = Vector3(size.x * 0.8, 0.03, size.z * 0.8)
		top.position = Vector3(0, size.y + 0.015, 0)
	top.mesh = tm
	top.material_override = _mat(top_col)
	root.add_child(top)
	if name == "board":  # 코르크보드 위 카드 몇 장
		for i in 6:
			var card := MeshInstance3D.new()
			var cm := BoxMesh.new()
			cm.size = Vector3(0.01, 0.2, 0.16)
			card.mesh = cm
			card.position = Vector3(-size.x * 0.5 - 0.03, size.y * 0.35 + (i / 3) * 0.32, -0.36 + (i % 3) * 0.36)
			card.material_override = _mat(Color(0.96, 0.92, 0.82))
			root.add_child(card)
	_body(name, pos + Vector3(0, size.y * 0.5, 0), size)


func _body(name: String, center: Vector3, size: Vector3) -> void:
	var sb := StaticBody3D.new()
	sb.collision_layer = BrickField.LAYER_GROUND
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	sb.add_child(cs)
	sb.position = center
	add_child(sb)
	if name != "floor":
		by_body[sb.get_rid()] = name
		_bodies.append(sb.get_rid())


func _exit_tree() -> void:
	for r in _bodies:
		by_body.erase(r)


static func _mat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.9
	return m
