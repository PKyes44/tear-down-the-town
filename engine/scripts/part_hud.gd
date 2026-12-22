extends CanvasLayer
## 철거 부위 표시 (2026-12-17 사용자 요청)
## - 건물 블록을 조준하면 그 블록이 속한 부위를 건물 위에 가이드라인(남은 블록을 감싸는 상자)으로 표시
## - 우상단: 부위 이름, 남은 수, 안정 상태(위험·뺄 수 있음, 결정 B), 블록 구성 (종류·색별 개수)
## - 화면 중앙 아래: 붕괴 위험이라 못 뺀다는 경고 (조준 중 약하게, 눌렀을 때 강하게)
## - 부위를 다 뜯으면 화면 위 가운데 알림 + SP

const PANEL_W := 320.0
const C_BG := Color(0.10, 0.08, 0.06, 0.72)
const C_TEXT := Color(0.97, 0.94, 0.86)
const C_SUB := Color(0.97, 0.94, 0.86, 0.7)
const C_RED := Color(1.0, 0.36, 0.30)
const C_GOLD := Color(0.98, 0.78, 0.30)
const C_GUIDE := Color(1.0, 0.93, 0.55, 0.85)

var player: CharacterBody3D
var dismantle: Node
var guide: MeshInstance3D
var _canvas: Control
var _font: Font
var _field: BrickField = null
var _part := -1
var _info := {}
var _dirty := true
var _warn_t := 0.0          ## 눌렀을 때 강한 경고 남은 시간
var _toast := ""
var _toast_t := 0.0


func setup(p: CharacterBody3D, d: Node) -> void:
	player = p
	dismantle = d
	_font = UiFont.korean()
	_canvas = Control.new()
	_canvas.set_anchors_preset(Control.PRESET_FULL_RECT)
	_canvas.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_canvas.draw.connect(_draw)
	add_child(_canvas)
	guide = MeshInstance3D.new()
	guide.name = "PartGuide"
	guide.mesh = ImmediateMesh.new()
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.no_depth_test = true
	m.vertex_color_use_as_albedo = true
	m.render_priority = 10
	guide.material_override = m
	guide.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	p.get_parent().add_child.call_deferred(guide)
	d.changed.connect(func(): _dirty = true)
	d.warn.connect(_on_warn)
	d.part_completed.connect(_on_part_completed)


var _warn_kind := "risky"


func _on_warn(kind: String) -> void:
	_warn_kind = kind
	_warn_t = 1.8


func _on_part_completed(f: BrickField, pi: int, sp: int) -> void:
	_toast = "%s 철거 완료" % f.parts[pi]["name"]
	_toast_sp = sp
	_toast_t = 2.8
	_dirty = true


var _toast_sp := 0


func current_part() -> Array:
	## [field, part index] 또는 [null, -1]
	var f: BrickField = player.aim_field
	var id: int = player.aim_id
	if f == null or id < 0 or f.parts.is_empty() or not f.part_of.has(id) or not f.structure.blocks.has(id):
		return [null, -1]
	return [f, int(f.part_of[id])]


func _process(dt: float) -> void:
	var cp := current_part()
	if cp[0] != _field or cp[1] != _part:
		_field = cp[0]
		_part = cp[1]
		_dirty = true
	if _dirty:
		_dirty = false
		_info = _field.part_info(_part) if _field != null else {}
		_draw_guide()
	_warn_t = maxf(0.0, _warn_t - dt)
	_toast_t = maxf(0.0, _toast_t - dt)
	_canvas.queue_redraw()


func _draw_guide() -> void:
	var im := guide.mesh as ImmediateMesh
	im.clear_surfaces()
	if _field == null or _info.get("remaining", 0) == 0:
		return
	var box := _field.part_global_aabb(_part).grow(0.03)
	var p := box.position
	var s := box.size
	var c := [p, p + Vector3(s.x, 0, 0), p + Vector3(s.x, 0, s.z), p + Vector3(0, 0, s.z)]
	var top := c.map(func(v): return v + Vector3(0, s.y, 0))
	im.surface_begin(Mesh.PRIMITIVE_LINES)
	im.surface_set_color(C_GUIDE)
	for i in 4:
		for pair in [[c[i], c[(i + 1) % 4]], [top[i], top[(i + 1) % 4]], [c[i], top[i]]]:
			im.surface_add_vertex(pair[0])
			im.surface_add_vertex(pair[1])
	im.surface_end()


func _draw() -> void:
	var vs := _canvas.size
	var k := clampf(vs.y / 800.0, 0.75, 2.0)  # 해상도 비례
	if not _info.is_empty():
		_draw_panel(vs, k)
	# 경고: 조준만 해도 약하게, 눌렀을 때 1.8 초 강하게
	var aiming_risky: bool = dismantle.aim_state == "risky"
	if _warn_t > 0.0 or aiming_risky:
		var strong := _warn_t > 0.0
		var txt := "붕괴 위험: 이 블록을 빼면 위가 무너집니다. 하늘색 블록부터 빼세요" if strong else "붕괴 위험: 지금은 뺄 수 없는 블록"
		if strong and _warn_kind == "far":
			txt = "작업장 입고함이나 현장 수거함 앞에서 넣을 수 있습니다" if Skills.stat("field_bin") > 0 else "작업장 입고함 앞에서 넣을 수 있습니다"
		var fs := int(20 * k)
		var w := _font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x + 70 * k
		var r := Rect2(Vector2((vs.x - w) * 0.5, vs.y - 120 * k), Vector2(w, 44 * k))
		var a := 1.0 if strong else 0.75
		_canvas.draw_rect(r, Color(0.35, 0.06, 0.04, 0.78 * a))
		_canvas.draw_rect(r, Color(C_RED, a), false, 2.0 * k)
		var ic := r.position + Vector2(26 * k, r.size.y * 0.5)
		_canvas.draw_colored_polygon(PackedVector2Array([ic + Vector2(0, -12) * k, ic + Vector2(12, 10) * k, ic + Vector2(-12, 10) * k]), C_RED)
		_canvas.draw_string(_font, ic + Vector2(-2, 7) * k, "!", HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), Color.WHITE)
		_canvas.draw_string(_font, r.position + Vector2(50 * k, r.size.y * 0.5 + 7 * k), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(C_TEXT, a))
	# 작업장 손동작 진행 (십자선 둘레) + 하는 법 한 줄
	var ws: Workshop = dismantle.workshop
	if ws != null and (ws.hold > 0.0 or ws.gesture != ""):
		var c := vs * 0.5
		var col := Color(0.55, 0.8, 1.0) if ws.gesture != "screw" else C_GOLD
		_canvas.draw_arc(c, 18 * k, 0, TAU, 40, Color(col, 0.3), 3.0 * k, true)
		_canvas.draw_arc(c, 18 * k, -PI / 2, -PI / 2 + TAU * ws.hold, 40, col, 4.0 * k, true)
		var how: String = {"scrub": "누른 채 좌우로 문지르기", "scrape": "누른 채 아래로 긁기 ×3", "screw": "누른 채 원 그리기 ×2"}.get(ws.gesture, "")
		if how != "":
			var fs2 := int(18 * k)
			var w2 := _font.get_string_size(how, HORIZONTAL_ALIGNMENT_LEFT, -1, fs2).x
			_canvas.draw_string_outline(_font, c + Vector2(-w2 * 0.5, 52 * k), how, HORIZONTAL_ALIGNMENT_LEFT, -1, fs2, int(6 * k), Color(0, 0, 0, 0.7))
			_canvas.draw_string(_font, c + Vector2(-w2 * 0.5, 52 * k), how, HORIZONTAL_ALIGNMENT_LEFT, -1, fs2, Color(col, 1.0))
	# 부위 완료 알림
	if _toast_t > 0.0:
		var a := clampf(_toast_t / 0.5, 0.0, 1.0)
		var fs := int(26 * k)
		var txt := _toast
		var w := _font.get_string_size(txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x + 150 * k
		var r := Rect2(Vector2((vs.x - w) * 0.5, 70 * k), Vector2(w, 56 * k))
		_canvas.draw_rect(r, Color(C_BG, 0.85 * a))
		_canvas.draw_rect(r, Color(C_GOLD, a), false, 2.0 * k)
		_canvas.draw_string(_font, r.position + Vector2(22 * k, 37 * k), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, fs, Color(C_TEXT, a))
		var cc := Vector2(r.end.x - 86 * k, r.position.y + r.size.y * 0.5)
		SkillIcons.draw_icon(_canvas, "coin", cc, 13 * k, Color(C_GOLD, a))
		_canvas.draw_string(_font, cc + Vector2(18, 9) * k, "+%d SP" % _toast_sp, HORIZONTAL_ALIGNMENT_LEFT, -1, int(22 * k), Color(C_GOLD, a))


func _draw_panel(vs: Vector2, k: float) -> void:
	var inf := _info
	var comp: Array = inf["comp"]
	var rows := mini(comp.size(), 6)
	var w := PANEL_W * k
	var h := (128 + rows * 26 + (22 if comp.size() > rows else 0)) * k
	var r := Rect2(Vector2(vs.x - w - 20 * k, 20 * k), Vector2(w, h))
	_canvas.draw_rect(r, C_BG)
	_canvas.draw_rect(r, Color(C_GUIDE, 0.6), false, 1.5 * k)
	var x := r.position.x + 16 * k
	var y := r.position.y + 30 * k
	_canvas.draw_string(_font, Vector2(x, y), inf["name"], HORIZONTAL_ALIGNMENT_LEFT, -1, int(21 * k), C_TEXT)
	# SP 보상 (받았으면 체크)
	var cc := Vector2(r.end.x - 58 * k, y - 7 * k)
	if inf["awarded"]:
		_canvas.draw_string(_font, cc + Vector2(-8, 6) * k, "완료", HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_GOLD)
	else:
		SkillIcons.draw_icon(_canvas, "coin", cc, 10 * k, C_GOLD)
		_canvas.draw_string(_font, cc + Vector2(14, 6) * k, "+%d" % inf["sp"], HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_GOLD)
	# 진행 막대: 뜯은 양
	y += 16 * k
	var bar := Rect2(Vector2(x, y), Vector2(w - 32 * k, 10 * k))
	var done := 1.0 - float(inf["remaining"]) / maxf(1.0, float(inf["total"]))
	_canvas.draw_rect(bar, Color(1, 1, 1, 0.15))
	_canvas.draw_rect(Rect2(bar.position, Vector2(bar.size.x * done, bar.size.y)), C_GOLD)
	y += 32 * k
	_canvas.draw_string(_font, Vector2(x, y), "남은 블록 %d / %d" % [inf["remaining"], inf["total"]], HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_SUB)
	# 안정 상태 (부위 단위)
	y += 26 * k
	_canvas.draw_circle(Vector2(x + 6 * k, y - 5 * k), 6 * k, Color.WHITE)
	_canvas.draw_string(_font, Vector2(x + 18 * k, y), "뺄 수 있음 %d" % inf["free"], HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_TEXT)
	_canvas.draw_circle(Vector2(x + 150 * k, y - 5 * k), 6 * k, C_RED)
	_canvas.draw_string(_font, Vector2(x + 162 * k, y), "위험(잠김) %d" % inf["risky"], HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_TEXT)
	# 구성: 색 견본 + 종류 + 개수
	y += 12 * k
	for i in rows:
		y += 26 * k
		var kc: String = comp[i][0]
		var parts := kc.split(":")
		var sw := Rect2(Vector2(x, y - 15 * k), Vector2(26 * k, 16 * k))
		_canvas.draw_rect(sw, Bricks.palette_color(parts[1]))
		_canvas.draw_rect(sw, Color(0, 0, 0, 0.5), false, 1.0)
		_canvas.draw_string(_font, Vector2(x + 38 * k, y), _type_label(parts[0]), HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_TEXT)
		_canvas.draw_string(_font, Vector2(r.end.x - 70 * k, y), "× %d" % comp[i][1], HORIZONTAL_ALIGNMENT_LEFT, -1, int(16 * k), C_TEXT)
	if comp.size() > rows:
		y += 22 * k
		_canvas.draw_string(_font, Vector2(x, y), "그 밖에 %d종" % (comp.size() - rows), HORIZONTAL_ALIGNMENT_LEFT, -1, int(14 * k), C_SUB)


static func _type_label(t: String) -> String:
	return {"slope": "경사 2×2", "slope12": "작은 경사 1×2", "slope_inv": "역경사 2×2", "arch": "아치 1×4",
		"arch6": "큰 아치 1×6", "column": "둥근 기둥"}.get(t, t.replace("x", "×"))
