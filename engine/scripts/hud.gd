extends CanvasLayer
## 십자선 + 개발용 디버그 표시 (F3 / 패드 Back). 게임 안 텍스트 최소화 원칙상 디버그는 기본 꺼짐.

var _label: Label
var _cross: Control
var _aim_text := "-"
var _counts: Control
var _carried := 0
var _jacks := 0
var _jacks_used := 0
var _jacks_n := 0


func _ready() -> void:
	_cross = Control.new()
	_cross.set_anchors_preset(Control.PRESET_FULL_RECT)
	_cross.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_cross.draw.connect(_draw_cross)
	add_child(_cross)
	_label = Label.new()
	_label.position = Vector2(12, 10)
	_label.add_theme_color_override("font_outline_color", Color.BLACK)
	_label.add_theme_constant_override("outline_size", 4)
	_label.visible = false
	add_child(_label)
	# 왼쪽 아래: 뽑은 블록 수, 지지대 (세운 수 / 별 기준 n). 글자 대신 아이콘 + 숫자
	_counts = Control.new()
	_counts.set_anchors_preset(Control.PRESET_FULL_RECT)
	_counts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_counts.draw.connect(_draw_counts)
	add_child(_counts)


func _draw_cross() -> void:
	var c := _cross.size * 0.5
	_cross.draw_circle(c, 3.5, Color(0, 0, 0, 0.45))
	_cross.draw_circle(c, 2.2, Color(1, 1, 1, 0.9))


func set_counts(carried: int, jacks_now: int, jacks_used: int, jacks_n: int) -> void:
	_carried = carried
	_jacks = jacks_now
	_jacks_used = jacks_used
	_jacks_n = jacks_n
	_counts.queue_redraw()


func _draw_counts() -> void:
	var font := ThemeDB.fallback_font
	var base := Vector2(28, _counts.size.y - 36)
	var shadow := Color(0, 0, 0, 0.5)
	# 블록 아이콘
	_counts.draw_rect(Rect2(base + Vector2(1, -15), Vector2(30, 18)), shadow)
	_counts.draw_rect(Rect2(base + Vector2(0, -16), Vector2(30, 18)), Color(0.85, 0.42, 0.33))
	_counts.draw_string_outline(font, base + Vector2(40, 0), str(_carried), HORIZONTAL_ALIGNMENT_LEFT, -1, 24, 6, shadow)
	_counts.draw_string(font, base + Vector2(40, 0), str(_carried), HORIZONTAL_ALIGNMENT_LEFT, -1, 24, Color.WHITE)
	# 지지대 아이콘 (T 모양)
	var j := base + Vector2(130, 0)
	var jc := Color(0.95, 0.62, 0.15) if _jacks_used <= _jacks_n else Color(1.0, 0.35, 0.25)
	_counts.draw_rect(Rect2(j + Vector2(0, -18), Vector2(22, 5)), jc)
	_counts.draw_rect(Rect2(j + Vector2(8, -13), Vector2(6, 15)), jc)
	var t := "%d  (%d/%d)" % [_jacks, _jacks_used, _jacks_n]
	_counts.draw_string_outline(font, j + Vector2(32, 0), t, HORIZONTAL_ALIGNMENT_LEFT, -1, 24, 6, shadow)
	_counts.draw_string(font, j + Vector2(32, 0), t, HORIZONTAL_ALIGNMENT_LEFT, -1, 24, jc)


func set_aim(field: BrickField, id: int) -> void:
	if field == null or id < 0:
		_aim_text = "-"
	else:
		var b: Dictionary = field.blocks[id]
		_aim_text = "%s #%d  %s %s  %s  pos %s rot %d" % [field.field_id, id, b["type"], b["color"], b.get("condition", "ok"), str(b["pos"]), int(b["rot"])]


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_debug"):
		_label.visible = not _label.visible


func _process(_dt: float) -> void:
	if _label.visible:
		_label.text = "FPS %d   draw calls %d\naim: %s" % [
			Engine.get_frames_per_second(),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			_aim_text]
