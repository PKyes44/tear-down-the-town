extends Node3D
## 4d 표지판 + 재건 + 완성 (부지 하나). CLAUDE.md 1장 부지 상태: ① 폐허 → ② 해체 중 → ③ 빈 터 → ④ 설계 선택 → ⑤ 재건 중 → ⑥ 완성
## - 표지판: 부지 앞. 설계안 미니어처(블록 축소 모형) + 창고 재고 비교 (충분 초록 / 부족 빨강 + 부족 수).
##   빈 터(폐허 블록·떨어진 블록 0개)가 되면 표지판을 눌러 설계안 A 를 고른다.
## - 재건: 받침이 있는 칸(아래 단에 놓인 블록이 받치는 칸, 또는 바닥)만 반투명 고스트로 보인다.
##   고스트를 보고 누르면(누르고 있으면 연속) 공용 창고에서 그 종류·색 1개를 꺼내 놓는다.
##   창고는 원격으로 쓴다 (프로토타입: 선반에서 다시 나르지 않음).
## - 완성: 마지막 블록을 놓으면 +2 SP, 완성 부지 수 +1, 알림 + 소리. (4e 보상 연출은 다음 단계)

signal state_changed(state: String)
signal completed(plot_key: String)

const SIGN_OFFSET := 2.6            ## 부지 앞 가장자리에서 표지판까지 (m). 문을 가리지 않게 가운데에서 왼쪽으로 비킴
const C_GHOST := Color(0.75, 0.9, 1.0, 0.28)
const C_GHOST_AIM := Color(1.0, 1.0, 1.0, 0.75)
const C_GHOST_NONE := Color(0.9, 0.35, 0.3, 0.25)

var plot_key := "plot_1"
var state := "ruin"                 ## "ruin" | "empty" | "build" | "done"
var old_field: BrickField
var debris: DebrisPile
var workshop: Node
var player: CharacterBody3D
var sfx: Node
var steps: Array = []               ## new_A steps (블록 dict 로 바꾼 것: id = i)
var demand := {}                    ## "type:color" -> 개수
var new_field: BrickField
var support: BrickStructure         ## 완성 형태의 위아래 이웃 (받침 판정용)
var placed := {}                    ## step id -> true
var frontier := {}                  ## 받침 있는데 아직 안 놓은 step id -> true
var aim_ghost := -1
var place_repeat := 0.25
var _last_place := -10.0
var _time := 0.0
var _ghost_mm := {}                 ## type -> MultiMeshInstance3D
var _ghost_slot := {}               ## id -> [type, index]
var _sign_body: RID
var _sign_label: Label3D
var _sign_root: Node3D
var _hud: Label
static var sign_bodies := {}        ## 표지판 몸 RID -> 이 노드
static var all: Array = []          ## 모든 부지 (HUD 는 플레이어에게 가장 가까운 부지 하나만)
var plot_name := "부지"


func setup(key: String, field: BrickField, new_path: String, pile: DebrisPile, ws: Node, p: CharacterBody3D, fx: Node) -> void:
	plot_key = key
	old_field = field
	debris = pile
	workshop = ws
	player = p
	sfx = fx
	var d: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(new_path))
	for st in d["steps"]:
		var b := {"id": int(st["i"]), "type": st["type"], "color": st["color"], "pos": st["pos"], "rot": int(st["rot"]), "condition": "ok"}
		steps.append(b)
		var k := "%s:%s" % [b["type"], b["color"]]
		demand[k] = int(demand.get(k, 0)) + 1
	_build_sign()
	_build_hud()
	Skills.changed.connect(_apply_skills)
	_apply_skills()
	_refresh_sign()


func _apply_skills() -> void:
	place_repeat = Skills.stat("place_repeat", 0.25)


# ── 상태 ─────────────────────────────────────────────

func ruin_left() -> int:
	## 빈 터까지 남은 블록: 건물에 남은 것 + 땅에 떨어진 것
	return old_field.structure.blocks.size() + (debris.items.size() if debris != null else 0)


func missing() -> Dictionary:
	## 설계안 A 에 아직 필요한데 창고에 없는 것 ("type:color" -> 부족 수). 이미 놓은 건 뺀다
	var need := demand.duplicate()
	for id in placed:
		var b: Dictionary = steps[id]
		need["%s:%s" % [b["type"], b["color"]]] -= 1
	var out := {}
	for k in need:
		var short := int(need[k]) - int(workshop.inventory.get(k, 0))
		if short > 0:
			out[k] = short
	return out


func choose(variant := "A") -> bool:
	## ④ 설계 선택 → ⑤ 재건 시작. 빈 터일 때만
	if state != "empty" or variant != "A":
		return false
	_start_build()
	return true


func _start_build() -> void:
	state = "build"
	new_field = BrickField.new()
	new_field.name = plot_key + "_new"
	new_field.pullable = false
	get_parent().add_child(new_field)
	new_field.global_transform = old_field.global_transform
	new_field.build(plot_key + "_new", steps, false)
	for b in steps:
		new_field.hide_block(int(b["id"]))
	support = BrickStructure.new(steps)
	_build_ghosts()
	for b in steps:
		if support.layer(int(b["id"])) == 0:
			frontier[int(b["id"])] = true
	_update_ghosts(frontier.keys())
	state_changed.emit(state)
	_refresh_sign()


func supported(id: int) -> bool:
	var l := support.layer(id)
	if l == 0:
		return true
	for n in support.neighbors(id):
		if n >= 0 and placed.has(n) and support.layer(n) < l:
			return true
	return false


func place(id: int) -> String:
	## 결과: "placed" | "no_stock" | "blocked" | "unsupported"
	if state != "build" or placed.has(id) or not frontier.has(id):
		return "unsupported"
	var b: Dictionary = steps[id]
	var k := "%s:%s" % [b["type"], b["color"]]
	if int(workshop.inventory.get(k, 0)) <= 0:
		return "no_stock"
	if player != null and new_field.block_global_aabb(id).grow(-0.01).intersects(_player_box()):
		return "blocked"
	workshop.inventory[k] = int(workshop.inventory[k]) - 1
	if int(workshop.inventory[k]) == 0:
		workshop.inventory.erase(k)
	workshop.call_deferred("_refresh")
	placed[id] = true
	frontier.erase(id)
	new_field.show_block(id)
	var changed_ids: Array = [id]
	for n in support.neighbors(id):
		if n >= 0 and not placed.has(n) and not frontier.has(n) and support.layer(n) > support.layer(id) and supported(n):
			frontier[n] = true
			changed_ids.append(n)
	_update_ghosts(changed_ids)
	if placed.size() == steps.size():
		_complete()
	return "placed"


func _complete() -> void:
	state = "done"
	for t in _ghost_mm:
		(_ghost_mm[t] as Node).queue_free()
	_ghost_mm.clear()
	Skills.plots_done += 1
	Skills.add_sp(2)  # 부지 완성 2 SP (CLAUDE.md 3장)
	if sfx != null:
		sfx.play("done")
	state_changed.emit(state)
	completed.emit(plot_key)
	_refresh_sign()


func _player_box() -> AABB:
	var p := player.global_position
	return AABB(p + Vector3(-0.3, 0.0, -0.3), Vector3(0.6, 1.45, 0.6))


# ── 매 프레임 ─────────────────────────────────────────

func _process(dt: float) -> void:
	_time += dt
	if state == "ruin" and ruin_left() == 0:
		state = "empty"
		if sfx != null:
			sfx.play("done")
		state_changed.emit(state)
		_refresh_sign()
	if state == "build":
		if _ghost_dirty and fmod(_time, 0.3) < get_process_delta_time():
			_ghost_dirty = false
			_update_ghosts(frontier.keys())
		_update_aim()
		var want: bool = Input.is_action_pressed("interact") and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED
		if want and aim_ghost >= 0 and _time - _last_place >= place_repeat:
			var r := place(aim_ghost)
			_last_place = _time
			if sfx != null:
				sfx.play("place" if r == "placed" else "lock")
			if r == "placed":
				_update_aim()
	_refresh_hud()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("interact") and player != null and sign_bodies.get(player.aim_rid) == self:
		if choose("A"):
			if sfx != null:
				sfx.play("pop")
		elif sfx != null:
			sfx.play("lock")


func _update_aim() -> void:
	## 조준 광선에 가장 먼저 걸리는 고스트 (손 닿는 거리 + 0.5 m 안)
	var prev := aim_ghost
	aim_ghost = -1
	if player == null:
		return
	var from: Vector3 = player.cam.global_position
	var dir: Vector3 = -player.cam.global_basis.z
	var best: float = player.reach + 0.5
	for id in frontier:
		var box := new_field.block_global_aabb(id)
		var t := _ray_box(from, dir, box)
		if t >= 0.0 and t < best:
			best = t
			aim_ghost = id
	if aim_ghost != prev:
		var ids: Array = []
		if prev >= 0:
			ids.append(prev)
		if aim_ghost >= 0:
			ids.append(aim_ghost)
		_update_ghosts(ids)


static func _ray_box(o: Vector3, d: Vector3, b: AABB) -> float:
	var tmin := -INF
	var tmax := INF
	for a in 3:
		if absf(d[a]) < 1e-8:
			if o[a] < b.position[a] or o[a] > b.end[a]:
				return -1.0
		else:
			var t1 := (b.position[a] - o[a]) / d[a]
			var t2 := (b.end[a] - o[a]) / d[a]
			tmin = maxf(tmin, minf(t1, t2))
			tmax = minf(tmax, maxf(t1, t2))
	if tmax < maxf(tmin, 0.0):
		return -1.0
	return maxf(tmin, 0.0)


# ── 고스트 ────────────────────────────────────────────

func _build_ghosts() -> void:
	var mat := StandardMaterial3D.new()
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.vertex_color_use_as_albedo = true
	mat.cull_mode = BaseMaterial3D.CULL_BACK
	var by_type := {}
	for b in steps:
		by_type.get_or_add(b["type"], []).append(b)
	for type in by_type:
		var arr: Array = by_type[type]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.mesh = BrickMeshes.get_mesh(type)
		mm.instance_count = arr.size()
		for i in arr.size():
			var b: Dictionary = arr[i]
			_ghost_slot[int(b["id"])] = [type, i]
			mm.set_instance_transform(i, Transform3D(Basis().scaled(Vector3.ZERO), Vector3.ZERO))
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "ghost_" + type
		mmi.multimesh = mm
		mmi.material_override = mat
		mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		new_field.add_child(mmi)
		_ghost_mm[type] = mmi


func _update_ghosts(ids: Array) -> void:
	for id in ids:
		if not _ghost_slot.has(id):
			continue
		var sl: Array = _ghost_slot[id]
		var mm := (_ghost_mm[sl[0]] as MultiMeshInstance3D).multimesh
		if frontier.has(id) and not placed.has(id):
			var b: Dictionary = steps[id]
			var xf := new_field.instance_transform_of(id)
			# 살짝 키워 놓인 블록과 겹쳐 깜빡이지 않게
			mm.set_instance_transform(sl[1], Transform3D(xf.basis.scaled(Vector3.ONE * 1.01), xf.origin))
			var c := Bricks.palette_color(b["color"]).linear_to_srgb()
			var has := int(workshop.inventory.get("%s:%s" % [b["type"], b["color"]], 0)) > 0
			var col := Color(c.r, c.g, c.b, C_GHOST.a) if has else C_GHOST_NONE
			if id == aim_ghost:
				col = Color(c.r, c.g, c.b, C_GHOST_AIM.a) if has else Color(C_GHOST_NONE, 0.6)
			mm.set_instance_color(sl[1], col)
		else:
			mm.set_instance_transform(sl[1], Transform3D(Basis().scaled(Vector3.ZERO), Vector3.ZERO))


var _ghost_dirty := false


func refresh_ghost_colors() -> void:
	## 창고 재고가 바뀌면 (선반에 새로 들어오면) 고스트 색을 다시 (프레임마다 몰리지 않게 _process 에서)
	_ghost_dirty = true


# ── 표지판 ────────────────────────────────────────────

func _build_sign() -> void:
	## 부지 앞(격자 -y 쪽 = 필드 로컬 +Z) 가운데. 나무 기둥 2 + 판 + 위에 설계안 A 미니어처
	var w := 0.0
	for b in steps:
		w = maxf(w, float(b["pos"][0]) + 6.0)
	var local := Vector3(w * Bricks.GX * 0.22, 0, SIGN_OFFSET)
	_sign_root = Node3D.new()
	_sign_root.name = "Sign_" + plot_key
	add_child(_sign_root)
	_sign_root.global_transform = Transform3D(old_field.global_basis, old_field.global_transform * local)
	var wood := StandardMaterial3D.new()
	wood.albedo_color = Color(0.42, 0.29, 0.18)
	wood.roughness = 0.9
	for sx in [-0.45, 0.45]:
		_box(_sign_root, Vector3(sx, 0.6, 0), Vector3(0.08, 1.2, 0.08), wood)
	var board := StandardMaterial3D.new()
	board.albedo_color = Color(0.62, 0.48, 0.32)
	board.roughness = 0.9
	_box(_sign_root, Vector3(0, 0.85, 0.02), Vector3(1.05, 0.5, 0.05), board)
	_box(_sign_root, Vector3(0, 1.22, 0), Vector3(1.0, 0.04, 0.5), wood)  # 모형 받침
	# 설계안 A 미니어처 (충돌 없음)
	var mini := Node3D.new()
	mini.name = "Miniature_A"
	_sign_root.add_child(mini)
	var sc := 0.85 / maxf(w * Bricks.GX, 0.1)
	mini.scale = Vector3.ONE * sc
	mini.position = Vector3(-w * Bricks.GX * 0.5 * sc, 1.24, 0.2)
	var by_type := {}
	for b in steps:
		by_type.get_or_add(b["type"], []).append(b)
	for type in by_type:
		var arr: Array = by_type[type]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.use_colors = true
		mm.use_custom_data = true
		mm.mesh = BrickMeshes.get_mesh(type)
		mm.instance_count = arr.size()
		for i in arr.size():
			var b: Dictionary = arr[i]
			mm.set_instance_transform(i, Bricks.instance_transform(type, Vector3i(int(b["pos"][0]), int(b["pos"][1]), int(b["pos"][2])), int(b["rot"])))
			var col := Bricks.palette_color(b["color"])
			col.a = Bricks.seed_of(plot_key + "_mini", int(b["id"]))
			mm.set_instance_color(i, col)
			mm.set_instance_custom_data(i, Color(0, 0, 0, 0))
		var mmi := MultiMeshInstance3D.new()
		mmi.multimesh = mm
		mmi.material_override = BrickField.shared_material()
		mini.add_child(mmi)
	_sign_label = Label3D.new()
	_sign_label.font = UiFont.korean()
	_sign_label.font_size = 30
	_sign_label.pixel_size = 0.004
	_sign_label.outline_size = 8
	_sign_label.position = Vector3(0, 0.85, 0.06)
	_sign_root.add_child(_sign_label)
	# 표지판 클릭 판정
	var sb := StaticBody3D.new()
	sb.collision_layer = BrickField.LAYER_GROUND
	var cs := CollisionShape3D.new()
	var bs := BoxShape3D.new()
	bs.size = Vector3(1.05, 0.9, 0.5)
	cs.shape = bs
	cs.position = Vector3(0, 1.05, 0.05)
	sb.add_child(cs)
	_sign_root.add_child(sb)
	_sign_body = sb.get_rid()
	sign_bodies[_sign_body] = self


func _box(parent: Node3D, pos: Vector3, size: Vector3, mat: Material) -> void:
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.position = pos
	mi.material_override = mat
	parent.add_child(mi)


func _refresh_sign() -> void:
	if _sign_label == null:
		return
	var total := steps.size()
	var miss := missing()
	var short := 0
	for k in miss:
		short += int(miss[k])
	match state:
		"ruin":
			_sign_label.text = "철거 %d개 남음" % ruin_left()
			_sign_label.modulate = Color(0.95, 0.9, 0.8)
		"empty":
			_sign_label.text = ("A  %d/%d  누르면 재건" % [total - short, total]) if short > 0 else ("A  %d/%d  누르면 재건" % [total, total])
			_sign_label.modulate = Color(0.55, 0.95, 0.5) if short == 0 else Color(1.0, 0.55, 0.45)
		"build":
			_sign_label.text = "A  재건 %d/%d" % [placed.size(), total]
			_sign_label.modulate = Color(0.55, 0.95, 0.5) if short == 0 else Color(1.0, 0.55, 0.45)
		"done":
			_sign_label.text = "A  완성"
			_sign_label.modulate = Color(1.0, 0.85, 0.4)


# ── 화면 (우상단 짧은 정보) ───────────────────────────

func _build_hud() -> void:
	var cl := CanvasLayer.new()
	cl.layer = 5
	add_child(cl)
	_hud = Label.new()
	_hud.add_theme_font_override("font", UiFont.korean())
	_hud.add_theme_font_size_override("font_size", 18)
	_hud.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.8))
	_hud.add_theme_constant_override("outline_size", 6)
	_hud.anchor_left = 0.0
	_hud.position = Vector2(24, 24)
	cl.add_child(_hud)


var _hud_t := 0.0


func _refresh_hud() -> void:
	_hud_t -= get_process_delta_time()
	if _hud_t > 0.0:
		return
	_hud_t = 0.2
	_refresh_sign()
	_hud.visible = _is_nearest()
	match state:
		"ruin":
			_hud.text = "%s 철거  %d / %d" % [plot_name, steps.size() - ruin_left(), steps.size()]
		"empty":
			_hud.text = "%s 빈 터: 표지판을 눌러 설계안 A 선택" % plot_name
		"build":
			var t := "%s 재건  %d / %d" % [plot_name, placed.size(), steps.size()]
			if aim_ghost >= 0:
				var b: Dictionary = steps[aim_ghost]
				var k := "%s:%s" % [b["type"], b["color"]]
				t += "\n다음: %s %s  (창고 %d)" % [b["type"], b["color"], int(workshop.inventory.get(k, 0))]
			var miss := missing()
			if not miss.is_empty():
				var short := 0
				for k in miss:
					short += int(miss[k])
				t += "\n부족 %d개 → 작업장에서 손질 중인 블록" % short
			_hud.text = t
		"done":
			_hud.text = "%s 완성  +2 SP" % plot_name


func _is_nearest() -> bool:
	if player == null or _sign_root == null:
		return true
	var best: Node = null
	var bd := INF
	for r in all:
		if not is_instance_valid(r) or r._sign_root == null:
			continue
		var dd: float = r._sign_root.global_position.distance_squared_to(player.global_position)
		if dd < bd:
			bd = dd
			best = r
	return best == self


func _enter_tree() -> void:
	all.append(self)


func _exit_tree() -> void:
	all.erase(self)
	sign_bodies.erase(_sign_body)
