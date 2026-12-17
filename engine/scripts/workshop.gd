class_name Workshop
extends Node3D
## 4c 작업장 (2026-12-17 사용자 결정: 직접 날라야 함, 세척·접착은 길게 누르기, 1회 1개 + 스킬로 증가)
## - 입고함: 든 블록을 넣는다 (G/Y, 또는 입고함을 보고 클릭). 상태별로 나뉜다: ok → 선반, dirty → 세척 대기, cracked/broken → 접착 대기
## - 세척대·접착대: 보고 길게 누르면 한 번에 wash_batch / glue_batch 개 처리 → 선반. 계속 누르고 있으면 이어서 처리
## - 선반: 공용 창고. 종류×색별 수량 (견본 블록 + 숫자)
## - 현장 수거함 (스킬): B 로 부지 앞에 놓고, 넣은 블록은 다 차거나 시간이 되면 입고함으로 (손 운반 왕복 줄이기)
## - 코르크보드: 클릭하면 스킬창. 스킬 초기화는 작업장 안에서만 (CLAUDE.md 3장)
## 형태: blender/props/workshop.py 가 만든 대장간풍 모델 (없으면 상자 플레이스홀더). 판정 상자는 코드에서 따로 (CLAUDE.md 8장)

signal changed
signal board_pressed   ## 코르크보드 클릭 → 스킬창

const SIZE := Vector2(6.0, 5.0)    ## 바닥 (x, z) m
const REACH := 3.0
const C_WOOD := Color(0.55, 0.40, 0.27)
const C_WOOD_DARK := Color(0.38, 0.27, 0.18)
const MODEL := "res://assets/props/workshop.glb"        ## 대장간풍 모델 (blender/props/workshop.py)
const MODEL_COL := "res://data/props/workshop_col.json" ## 모델 장식 콜리전 상자 + 불빛 위치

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
var _placeholders: Array[Node3D] = []  ## 모델이 있으면 숨기는 상자 플레이스홀더 (판정 상자는 그대로)
## 현장 수거함 (운반 2단계 스킬 c_field_bin, 2026-12-17 사용자 OK). 부지 앞에 놓고 넣으면 작업장 입고함으로 보낸다
var bin: Node3D = null
var bin_items: Array = []
var bin_timer := 0.0       ## 첫 블록을 넣은 뒤 지난 시간
var bin_sent := 0          ## 수거함으로 보낸 총 수
var _bin_label: Label3D
var _bin_rid: RID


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
	_load_model()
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
	Skills.changed.connect(_on_skills_changed)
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


# ── 현장 수거함 ──────────────────────────────────────

func bin_level() -> int:
	return int(Skills.stat("field_bin"))


func bin_cap() -> int:
	return int((bal.get("field_bin_cap", [24, 48]) as Array)[clampi(bin_level() - 1, 0, 1)])


func bin_interval() -> float:
	return float((bal.get("field_bin_interval", [30.0, 15.0]) as Array)[clampi(bin_level() - 1, 0, 1)])


func place_bin() -> String:
	## B: 플레이어 앞 1.3 m 땅에 수거함을 놓는다 (이미 있으면 옮김). 안에 든 블록은 그대로
	if bin_level() <= 0:
		return "locked"
	var fwd := -player.global_basis.z
	fwd.y = 0.0
	fwd = fwd.normalized() if fwd.length() > 0.01 else Vector3.FORWARD
	var pos := player.global_position + fwd * 1.3
	if bin == null:
		_make_bin()
	var q := PhysicsRayQueryParameters3D.create(pos + Vector3.UP * 3.0, pos + Vector3.DOWN * 3.0, BrickField.LAYER_GROUND)
	q.exclude = [_bin_rid]
	var hit := get_world_3d().direct_space_state.intersect_ray(q)
	pos.y = (hit["position"] as Vector3).y if not hit.is_empty() else 0.0
	bin.global_position = pos
	bin.rotation.y = atan2(fwd.x, fwd.z)
	_refresh_bin()
	return "placed"


func can_bin() -> bool:
	return bin != null and player != null and (aim == "bin" or player.global_position.distance_to(bin.global_position) <= 1.6)


func bin_receive(blocks: Array) -> int:
	bin_items.append_array(blocks)
	if bin_items.size() >= bin_cap():
		send_bin()
	_refresh_bin()
	return blocks.size()


func send_bin() -> int:
	## 수거함 → 작업장 입고함 (상태별 분류는 입고함과 같음)
	var n := bin_items.size()
	if n == 0:
		return 0
	var items := bin_items.duplicate()
	bin_items.clear()
	bin_timer = 0.0
	bin_sent += n
	receive(items)
	if sfx != null:
		sfx.play("place")
	_refresh_bin()
	return n


func _on_skills_changed() -> void:
	if bin != null and bin_level() <= 0:  # 스킬 초기화: 안에 든 블록은 보내고 수거함은 걷는다 (블록은 사라지지 않는다)
		send_bin()
		by_body.erase(_bin_rid)
		bin.queue_free()
		bin = null
	_refresh()


func _make_bin() -> void:
	bin = Node3D.new()
	bin.name = "FieldBin"
	get_parent().add_child(bin)
	var size := Vector3(0.8, 0.55, 0.6)
	var body := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	body.mesh = bm
	body.position.y = size.y * 0.5
	body.material_override = _mat(C_WOOD)
	bin.add_child(body)
	for sx in [-1.0, 1.0]:  # 테두리 (짙은 나무)
		var rim := MeshInstance3D.new()
		var rm := BoxMesh.new()
		rm.size = Vector3(0.06, 0.08, size.z + 0.04)
		rim.mesh = rm
		rim.position = Vector3(sx * (size.x * 0.5 - 0.03), size.y + 0.02, 0)
		rim.material_override = _mat(C_WOOD_DARK)
		bin.add_child(rim)
	var inner := MeshInstance3D.new()
	var im := BoxMesh.new()
	im.size = Vector3(size.x - 0.12, 0.02, size.z - 0.12)
	inner.mesh = im
	inner.position.y = size.y + 0.005
	inner.material_override = _mat(Color(0.2, 0.15, 0.1))
	bin.add_child(inner)
	var sb := StaticBody3D.new()
	sb.collision_layer = BrickField.LAYER_GROUND
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = size
	cs.shape = bs
	cs.position.y = size.y * 0.5
	sb.add_child(cs)
	bin.add_child(sb)
	_bin_rid = sb.get_rid()
	by_body[_bin_rid] = "bin"
	_bin_label = Label3D.new()
	_bin_label.font = UiFont.korean()
	_bin_label.font_size = 44
	_bin_label.pixel_size = 0.004
	_bin_label.outline_size = 10
	_bin_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_bin_label.no_depth_test = true
	_bin_label.position.y = 0.95
	bin.add_child(_bin_label)


func _refresh_bin() -> void:
	if bin == null:
		return
	var t := "%d / %d" % [bin_items.size(), bin_cap()]
	if not bin_items.is_empty():
		t += "   %d초" % ceili(bin_interval() - bin_timer)
	_bin_label.text = t
	changed.emit()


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
	if bin != null and not bin_items.is_empty():
		var before := ceili(bin_interval() - bin_timer)
		bin_timer += dt
		if bin_timer >= bin_interval():
			send_bin()
		elif ceili(bin_interval() - bin_timer) != before:
			_refresh_bin()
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


func _load_model() -> void:
	## 대장간풍 작업장 모델. 작업대 판정 상자는 그대로 두고, 상자 플레이스홀더만 숨긴다
	if not ResourceLoader.exists(MODEL):
		return
	var scene: PackedScene = load(MODEL)
	var m := scene.instantiate()
	m.name = "Model"
	add_child(m)
	for n in _placeholders:
		n.visible = false
	_apply_prop_shader(m)
	var meta: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(MODEL_COL))
	for b in meta.get("boxes", []):
		var c: Array = b["center"]
		var sz: Array = b["size"]
		_body("floor", Vector3(c[0], c[1], c[2]), Vector3(sz[0], sz[1], sz[2]))  # "floor" = 조준 이름 없음
	var lights: Dictionary = meta.get("lights", {})
	if lights.has("forge"):
		var f: Array = lights["forge"]
		_light(Vector3(f[0], f[1], f[2]), Color(1.0, 0.55, 0.25), 1.1, 3.5)
	for l in lights.get("lanterns", []):
		_light(Vector3(l[0], l[1], l[2]), Color(1.0, 0.82, 0.55), 0.9, 4.0)


const PROP_SHADER := preload("res://shaders/prop.gdshader")
## 모델 재질 이름 → prop.gdshader kind (0 나무, 1 쇠, 2 돌, 3 너와, 4 구리, 5 가죽, 6 코르크, 7 물, 8 숯불). 없는 이름은 원래 재질 유지
const PROP_KIND := {"wood": 0, "wood_light": 0, "wood_dark": 0, "shingle": 3, "shingle_dk": 3,
	"stone": 2, "stone_dark": 2, "soot": 2, "iron": 1, "copper": 4, "leather": 5, "cork": 6, "water": 7, "ember": 8}


func _apply_prop_shader(root: Node) -> void:
	## 단색 재질 → 절차적 질감 (나뭇결·망치 자국·녹·돌 알갱이). 메쉬 UV 의 부품 로컬 좌표를 씀
	for mi in root.find_children("*", "MeshInstance3D", true, false):
		var key := String(mi.name).trim_prefix("WS_")
		if not PROP_KIND.has(key):
			continue
		var src := (mi as MeshInstance3D).mesh.surface_get_material(0) as BaseMaterial3D
		var sm := ShaderMaterial.new()
		sm.shader = PROP_SHADER
		sm.set_shader_parameter("kind", PROP_KIND[key])
		sm.set_shader_parameter("albedo", src.albedo_color if src else Color(0.5, 0.5, 0.5))
		(mi as MeshInstance3D).material_override = sm


func _light(pos: Vector3, c: Color, energy: float, rng: float) -> void:
	var o := OmniLight3D.new()
	o.position = pos
	o.light_color = c
	o.light_energy = energy
	o.omni_range = rng
	o.shadow_enabled = false
	add_child(o)


func _floor() -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = Vector3(SIZE.x, 0.05, SIZE.y)
	mi.mesh = bm
	mi.position.y = 0.025
	mi.material_override = _mat(Color(0.62, 0.52, 0.40))
	add_child(mi)
	_placeholders.append(mi)
	_body("floor", Vector3(0, 0.025, 0), bm.size)


func _station(name: String, pos: Vector3, size: Vector3, body_col: Color, top_col: Color) -> void:
	var root := Node3D.new()
	root.name = name.capitalize()
	root.position = pos
	add_child(root)
	_placeholders.append(root)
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
	if bin != null:
		by_body.erase(_bin_rid)


static func _mat(c: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = c
	m.roughness = 0.9
	return m
