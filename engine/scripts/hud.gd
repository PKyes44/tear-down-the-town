extends CanvasLayer
## 십자선 + 개발용 디버그 표시 (F3 / 패드 Back). 게임 안 텍스트 최소화 원칙상 디버그는 기본 꺼짐.

var _label: Label
var _cross: Control
var _aim_text := "-"
var _counts: Control
var _carried := 0
var _carry_max := 0
var _flash := 0.0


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
	# 왼쪽 아래: 뽑은 블록 수. 글자 대신 아이콘 + 숫자
	_counts = Control.new()
	_counts.set_anchors_preset(Control.PRESET_FULL_RECT)
	_counts.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_counts.draw.connect(_draw_counts)
	add_child(_counts)


func _draw_cross() -> void:
	var c := _cross.size * 0.5
	_cross.draw_circle(c, 3.5, Color(0, 0, 0, 0.45))
	_cross.draw_circle(c, 2.2, Color(1, 1, 1, 0.9))


func set_counts(carried: int, carry_max: int) -> void:
	_carried = carried
	_carry_max = carry_max
	_counts.queue_redraw()


func flash_full() -> void:
	_flash = 0.6
	_counts.queue_redraw()



func _draw_counts() -> void:
	var font := ThemeDB.fallback_font
	var base := Vector2(28, _counts.size.y - 36)
	var shadow := Color(0, 0, 0, 0.5)
	# 블록 아이콘
	_counts.draw_rect(Rect2(base + Vector2(1, -15), Vector2(30, 18)), shadow)
	_counts.draw_rect(Rect2(base + Vector2(0, -16), Vector2(30, 18)), Color(0.85, 0.42, 0.33))
	# 든 수 / 한도. 가득 차면 빨강, 못 뽑을 때 깜빡임
	var txt := "%d/%d" % [_carried, _carry_max]
	var col := Color.WHITE
	if _carry_max > 0 and _carried >= _carry_max:
		col = Color(1.0, 0.45, 0.38)
	if _flash > 0.0 and int(_flash * 10.0) % 2 == 0:
		col = Color(1.0, 0.15, 0.1)
	_counts.draw_string_outline(font, base + Vector2(40, 0), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 24, 6, shadow)
	_counts.draw_string(font, base + Vector2(40, 0), txt, HORIZONTAL_ALIGNMENT_LEFT, -1, 24, col)


func set_aim(field: BrickField, id: int) -> void:
	if field == null or id < 0:
		_aim_text = "-"
	else:
		var b: Dictionary = field.blocks[id]
		_aim_text = "%s #%d  %s %s  %s  pos %s rot %d" % [field.field_id, id, b["type"], b["color"], b.get("condition", "ok"), str(b["pos"]), int(b["rot"])]


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("toggle_debug"):
		_label.visible = not _label.visible


func _process(dt: float) -> void:
	if _flash > 0.0:
		_flash = maxf(0.0, _flash - dt)
		_counts.queue_redraw()
	if _label.visible:
		_label.text = "FPS %d   draw calls %d\naim: %s" % [
			Engine.get_frames_per_second(),
			RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
			_aim_text]
