extends Node3D
## MVP 맵: 환경(따뜻한 오후 햇빛 + 하늘색 앰비언트), 지면, 블록 필드(부지 폐허·잔해), 플레이어, HUD.
## 배치는 data/town_5.json (5곳 마을). 데이터 원본은 export/ (tools/sync_engine.py 로 복사).

## 맵: 5곳 마을 (tools/export_town_engine.py, 평지). 예전 소형 맵은 data/town_mvp.json
const TOWN := "res://data/town_5.json"
var town_path := TOWN  ## 테스트가 add_child 전에 바꿀 수 있다 (소형 맵 town_mvp 고정 좌표 테스트)

var fields := {}   ## id -> BrickField
@onready var player: CharacterBody3D = $Player
var highlight: MeshInstance3D
var hud: CanvasLayer
var overlay: Node3D
var sfx: Node
var dismantle: Node
var debris: DebrisPile
var skill_tree: CanvasLayer
var part_hud: CanvasLayer
var workshop: Workshop
var rebuilds := {}  ## 부지 id -> 표지판·재건 (scripts/rebuild.gd)


func _ready() -> void:
	var town: Dictionary = _load_json(town_path)
	_build_environment()
	if town.has("terrain"):
		_build_terrain(_load_json(town["terrain"]))
	else:
		_build_ground(town["ground_size_m"])
	for f in town["fields"]:
		var field := BrickField.new()
		field.name = f["id"]
		var o: Array = f["origin_m"]
		field.position = Vector3(o[0], o[1], o[2])
		field.rotation.y = deg_to_rad(float(f.get("rot_y_deg", 0.0)))
		add_child(field)
		var data: Dictionary = _load_json(f["data"])
		field.build(f["id"], data["blocks"], f.get("aged", false))
		field.load_parts((f["data"] as String).get_base_dir().path_join("parts.json"))
		fields[f["id"]] = field
	var s: Array = town["player_spawn_m"]
	player.position = Vector3(s[0], s[1], s[2])

	highlight = preload("res://scripts/aim_highlight.gd").new()
	highlight.name = "AimHighlight"
	add_child(highlight)
	hud = preload("res://scripts/hud.gd").new()
	hud.name = "HUD"
	add_child(hud)
	player.aim_changed.connect(hud.set_aim)

	overlay = preload("res://scripts/brick_overlay.gd").new()
	overlay.name = "Overlay"
	add_child(overlay)
	sfx = preload("res://scripts/sfx.gd").new()
	sfx.name = "Sfx"
	add_child(sfx)
	debris = DebrisPile.new()
	debris.name = "Debris"
	add_child(debris)
	dismantle = preload("res://scripts/dismantle.gd").new()
	dismantle.name = "Dismantle"
	add_child(dismantle)
	dismantle.setup(player, highlight, overlay, sfx, debris)
	dismantle.changed.connect(_on_dismantle_changed)
	dismantle.full.connect(hud.flash_full)
	dismantle.collapse_changed.connect(func(): hud.set_collapse(dismantle.collapse_mode, dismantle.preview, dismantle.hold))
	_on_dismantle_changed()
	workshop = Workshop.new()
	workshop.name = "Workshop"
	var wp: Array = town.get("workshop_m", [6.5, 0, 11])
	workshop.position = Vector3(wp[0], wp[1], wp[2])
	add_child(workshop)
	workshop.setup(player, dismantle.bal, sfx)
	dismantle.workshop = workshop
	part_hud = preload("res://scripts/part_hud.gd").new()
	part_hud.name = "PartHud"
	add_child(part_hud)
	part_hud.setup(player, dismantle)
	# 스킬창 (Tab). 열려 있는 동안 게임은 멈춘다 → 소리만 계속 나게
	sfx.process_mode = Node.PROCESS_MODE_ALWAYS
	skill_tree = preload("res://scripts/skill_tree.gd").new()
	skill_tree.name = "SkillTree"
	skill_tree.sfx = sfx
	add_child(skill_tree)
	workshop.board_pressed.connect(func(): skill_tree.set_open(true))
	# 4d 표지판 + 재건 (부지마다)
	for f in town["fields"]:
		var rb := preload("res://scripts/rebuild.gd").new()
		rb.name = "Rebuild_" + String(f["id"])
		add_child(rb)
		var np := (f["data"] as String).get_base_dir().path_join("new_A.json")
		rb.plot_name = f.get("name", "부지")
		rb.setup(f["id"], fields[f["id"]], np, debris, workshop, player, sfx)
		workshop.changed.connect(rb.refresh_ghost_colors)
		rebuilds[f["id"]] = rb
	skill_tree.opened_changed.connect(func(o): part_hud.visible = not o; part_hud.guide.visible = not o)


func _on_dismantle_changed() -> void:
	hud.set_counts(dismantle.carried.size(), dismantle.carry_max)


static func _load_json(path: String) -> Variant:
	var txt := FileAccess.get_file_as_string(path)
	assert(txt != "", "missing " + path)
	return JSON.parse_string(txt)


func _build_environment() -> void:
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.38, 0.56, 0.86)
	sky_mat.sky_horizon_color = Color(0.72, 0.80, 0.90)
	sky_mat.ground_horizon_color = Color(0.62, 0.66, 0.60)
	sky_mat.ground_bottom_color = Color(0.42, 0.40, 0.32)
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var env := Environment.new()
	env.background_mode = Environment.BG_SKY
	env.sky = sky
	env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	env.ambient_light_energy = 0.8
	# 하늘빛만 받으면 아랫면(아치 안쪽, 창 윗면)이 진한 파랑이 된다 → 땅에서 튀는 따뜻한 빛을 섞는다
	env.ambient_light_sky_contribution = 0.55
	env.ambient_light_color = Color(0.78, 0.74, 0.66)
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.ssao_enabled = true
	env.ssao_radius = 0.6
	env.ssao_intensity = 1.1
	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	we.environment = env
	add_child(we)

	var sun := DirectionalLight3D.new()
	sun.name = "Sun"
	sun.light_color = Color(1.0, 0.88, 0.72)
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 40.0
	sun.rotation = Vector3(deg_to_rad(-38), deg_to_rad(-35), 0)
	add_child(sun)


func _build_terrain(t: Dictionary) -> void:
	## 1 m 격자 높이 (tools/export_town_engine.py): 메쉬 + HeightMapShape3D, 물, 징검돌, 강 가운데 보이지 않는 벽
	var n := int(t["size"])
	var half := float(t["half_m"])
	var h: Array = t["height"]
	var road: Array = t["road"]
	var forest: Array = t.get("forest", [])
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for j in n:
		for i in n:
			var k := j * n + i
			st.set_color(Color(1.0 - float(road[k]), 1.0 - (float(forest[k]) if not forest.is_empty() else 0.0), 1))
			st.set_uv(Vector2(i, j))
			st.add_vertex(Vector3(-half + i, float(h[k]), -half + j))
	for j in n - 1:
		for i in n - 1:
			var a := j * n + i
			st.add_index(a)
			st.add_index(a + 1)
			st.add_index(a + n)
			st.add_index(a + 1)
			st.add_index(a + n + 1)
			st.add_index(a + n)
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.name = "Ground"
	mi.mesh = st.commit()
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/ground.gdshader")
	mi.material_override = m
	add_child(mi)
	var body := StaticBody3D.new()
	body.name = "GroundBody"
	var cs := CollisionShape3D.new()
	var hm := HeightMapShape3D.new()
	hm.map_width = n
	hm.map_depth = n
	var data := PackedFloat32Array()
	data.resize(n * n)
	for k in n * n:
		data[k] = float(h[k])
	hm.map_data = data
	cs.shape = hm
	body.add_child(cs)
	add_child(body)
	# 물 (강바닥보다 위, 둑보다 아래)
	var water := MeshInstance3D.new()
	water.name = "Water"
	var pm := PlaneMesh.new()
	pm.size = Vector2(2 * half, 2 * half)
	water.mesh = pm
	water.position.y = float(t["water_y"])
	var wm := StandardMaterial3D.new()
	wm.albedo_color = Color(0.22, 0.34, 0.36, 0.82)
	wm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	wm.roughness = 0.15
	wm.metallic_specular = 0.6
	water.material_override = wm
	water.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(water)
	# 징검돌
	var stone_mat := StandardMaterial3D.new()
	stone_mat.albedo_color = Color(0.50, 0.50, 0.47)
	stone_mat.roughness = 0.95
	var stones := StaticBody3D.new()
	stones.name = "FordStones"
	add_child(stones)
	var bed := -2.0
	for s in t["stones"]:
		var top := float(s["top"])
		var size := Vector3(float(s["size"][0]), top - bed, float(s["size"][1]))
		var pos := Vector3(float(s["c"][0]), (top + bed) * 0.5, float(s["c"][1]))
		var bm := BoxMesh.new()
		bm.size = size
		var smi := MeshInstance3D.new()
		smi.mesh = bm
		smi.material_override = stone_mat
		smi.position = pos
		smi.rotation.y = randf_range(-0.15, 0.15)
		stones.add_child(smi)
		var scs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = size
		scs.shape = bs
		scs.position = pos
		stones.add_child(scs)
	if t.has("trees"):
		_build_outskirts(t)
	# 강 가운데 벽: 여울 징검돌로만 건넌다
	var walls := StaticBody3D.new()
	walls.name = "RiverWalls"
	add_child(walls)
	for w in t["river_walls"]:
		var a := Vector3(float(w[0][0]), 0, float(w[0][1]))
		var b := Vector3(float(w[1][0]), 0, float(w[1][1]))
		var wcs := CollisionShape3D.new()
		var ws := BoxShape3D.new()
		ws.size = Vector3(a.distance_to(b) + 1.0, 6.0, 3.0)
		wcs.shape = ws
		wcs.position = (a + b) * 0.5 + Vector3(0, 0.5, 0)
		wcs.rotation.y = atan2(-(b.z - a.z), b.x - a.x)
		walls.add_child(wcs)


# ── 외곽: 숲, 마을 나무, 바깥 산, 맵 울타리 ─────────────────────────

static func _append_prim(st: SurfaceTool, prim: PrimitiveMesh, xf: Transform3D, col: Color) -> void:
	var arr := prim.get_mesh_arrays()
	var v: PackedVector3Array = arr[Mesh.ARRAY_VERTEX]
	var nrm: PackedVector3Array = arr[Mesh.ARRAY_NORMAL]
	var idx: PackedInt32Array = arr[Mesh.ARRAY_INDEX]
	var nb := xf.basis.inverse().transposed()
	for i in idx:
		st.set_color(col)
		st.set_normal((nb * nrm[i]).normalized())
		st.add_vertex(xf * v[i])


static func _tree_mesh(kind: int, far: bool) -> ArrayMesh:
	## 0 가문비 / 1 활엽 / 2 단풍 / 3 마른 나무. far = 산비탈용 (원뿔 하나)
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var bark := Color(0.26, 0.20, 0.15)
	var trunk := CylinderMesh.new()
	trunk.radial_segments = 5
	trunk.rings = 0
	if kind == 0:
		var green := Color(0.15, 0.22, 0.15)
		if far:
			var c := CylinderMesh.new()
			c.top_radius = 0.0
			c.bottom_radius = 1.7
			c.height = 8.0
			c.radial_segments = 5
			c.rings = 0
			_append_prim(st, c, Transform3D(Basis(), Vector3(0, 4.4, 0)), green)
		else:
			trunk.top_radius = 0.12
			trunk.bottom_radius = 0.2
			trunk.height = 2.0
			_append_prim(st, trunk, Transform3D(Basis(), Vector3(0, 1.0, 0)), bark)
			for i in 4:
				var c := CylinderMesh.new()
				c.top_radius = 0.0
				c.bottom_radius = 1.9 - i * 0.38
				c.height = 3.2 - i * 0.35
				c.radial_segments = 7
				c.rings = 0
				var shade := 1.0 + i * 0.08
				_append_prim(st, c, Transform3D(Basis(), Vector3(0, 2.2 + i * 1.7, 0)),
					Color(green.r * shade, green.g * shade, green.b * shade))
	elif kind == 1 or kind == 2:
		var leaf := Color(0.30, 0.36, 0.17) if kind == 1 else Color(0.62, 0.38, 0.14)
		trunk.top_radius = 0.14
		trunk.bottom_radius = 0.24
		trunk.height = 3.0
		_append_prim(st, trunk, Transform3D(Basis(), Vector3(0, 1.5, 0)), bark)
		var blobs := [Vector4(0, 4.2, 0, 2.0), Vector4(1.1, 3.6, 0.4, 1.4), Vector4(-0.9, 3.8, -0.6, 1.5), Vector4(0.2, 5.3, -0.2, 1.3)]
		if far:
			blobs = [Vector4(0, 4.0, 0, 2.2)]
		for b: Vector4 in blobs:
			var sp := SphereMesh.new()
			sp.radius = b.w
			sp.height = b.w * 1.7
			sp.radial_segments = 8
			sp.rings = 4
			var k: float = 0.9 + 0.1 * b.y / 5.0
			_append_prim(st, sp, Transform3D(Basis(), Vector3(b.x, b.y, b.z)), Color(leaf.r * k, leaf.g * k, leaf.b * k))
	else:
		var dead := Color(0.36, 0.32, 0.27)
		trunk.top_radius = 0.06
		trunk.bottom_radius = 0.2
		trunk.height = 4.5
		_append_prim(st, trunk, Transform3D(Basis(), Vector3(0, 2.25, 0)), dead)
		for i in 4:
			var br := CylinderMesh.new()
			br.top_radius = 0.02
			br.bottom_radius = 0.07
			br.height = 1.6
			br.radial_segments = 4
			br.rings = 0
			var b := Basis(Vector3.UP, i * 1.7) * Basis(Vector3.RIGHT, 0.9)
			_append_prim(st, br, Transform3D(b, Vector3(0, 2.0 + i * 0.6, 0) + b * Vector3(0, 0.8, 0)), dead)
	return st.commit()


func _build_outskirts(t: Dictionary) -> void:
	var mat := StandardMaterial3D.new()
	mat.vertex_color_use_as_albedo = true
	mat.vertex_color_is_srgb = true   # 나무 색은 sRGB 로 적었다
	mat.roughness = 0.95
	var groups := {}   # [kind, far] -> Array of Transform3D
	var bound := float(t.get("bound_m", 61.0))
	var trunks := StaticBody3D.new()
	trunks.name = "TreeTrunks"
	add_child(trunks)
	var trunk_shape := CylinderShape3D.new()
	trunk_shape.radius = 0.35
	trunk_shape.height = 4.0
	for tr in t["trees"]:
		var pos := Vector3(float(tr[0]), float(tr[1]), float(tr[2]))
		var sc := float(tr[4])
		var xf := Transform3D(Basis(Vector3.UP, float(tr[5])).scaled(Vector3.ONE * sc), pos)
		var key := Vector2i(int(tr[3]), 0)
		if not groups.has(key):
			groups[key] = []
		groups[key].append(xf)
		if absf(pos.x) < bound + 2.0 and absf(pos.z) < bound + 2.0:
			var cs := CollisionShape3D.new()
			cs.shape = trunk_shape
			cs.position = pos + Vector3(0, 2.0, 0)
			trunks.add_child(cs)
	var m: Dictionary = t["mountains"]
	for tr in m["trees"]:
		var xf := Transform3D(Basis(Vector3.UP, float(tr[5])).scaled(Vector3.ONE * float(tr[4])), Vector3(float(tr[0]), float(tr[1]), float(tr[2])))
		var key := Vector2i(int(tr[3]), 1)
		if not groups.has(key):
			groups[key] = []
		groups[key].append(xf)
	for key in groups:
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = _tree_mesh(key.x, key.y == 1)
		var list: Array = groups[key]
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, list[i])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "Trees_%d_%d" % [key.x, key.y]
		mmi.multimesh = mm
		mmi.material_override = mat
		if key.y == 1:
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		add_child(mmi)
	# 바깥 산 고리
	var R: Array = m["R"]
	var A := int(m["A"])
	var mz: Array = m["z"]
	var mc: Array = m["col"]
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	for k in R.size():
		for a in A:
			var ang := float(a) / A * TAU
			var i := k * A + a
			st.set_color(Color(float(mc[i * 3]), float(mc[i * 3 + 1]), float(mc[i * 3 + 2])).srgb_to_linear())
			st.add_vertex(Vector3(float(R[k]) * cos(ang), float(mz[i]), -float(R[k]) * sin(ang)))
	for k in R.size() - 1:
		for a in A:
			var i0 := k * A + a
			var i1 := k * A + (a + 1) % A
			st.add_index(i0)
			st.add_index(i0 + A)
			st.add_index(i1)
			st.add_index(i1)
			st.add_index(i0 + A)
			st.add_index(i1 + A)
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.name = "Mountains"
	mi.mesh = st.commit()
	var mmat := StandardMaterial3D.new()
	mmat.vertex_color_use_as_albedo = true
	mmat.roughness = 1.0
	mi.material_override = mmat
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	# 맵 울타리 (보이지 않음): 숲 속으로 걸어 나가지 않게
	var fence := StaticBody3D.new()
	fence.name = "MapBound"
	add_child(fence)
	for side in [Vector3(bound, 0, 0), Vector3(-bound, 0, 0), Vector3(0, 0, bound), Vector3(0, 0, -bound)]:
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(1.0, 30.0, 2 * bound + 2.0) if side.x != 0.0 else Vector3(2 * bound + 2.0, 30.0, 1.0)
		cs.shape = bs
		cs.position = side + Vector3(0, 5.0, 0)
		fence.add_child(cs)


func _build_ground(size: Array) -> void:
	var w := float(size[0])
	var d := float(size[1])
	var mi := MeshInstance3D.new()
	mi.name = "Ground"
	var pm := PlaneMesh.new()
	pm.size = Vector2(w, d)
	pm.subdivide_width = 0
	mi.mesh = pm
	var m := ShaderMaterial.new()
	m.shader = preload("res://shaders/ground.gdshader")
	mi.material_override = m
	add_child(mi)
	var body := StaticBody3D.new()
	body.name = "GroundBody"
	var cs := CollisionShape3D.new()
	var box := BoxShape3D.new()
	box.size = Vector3(w, 1.0, d)
	cs.shape = box
	cs.position = Vector3(0, -0.5, 0)
	body.add_child(cs)
	add_child(body)
