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
