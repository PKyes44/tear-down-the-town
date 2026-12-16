extends CanvasLayer
## 십자선 + 개발용 디버그 표시 (F3 / 패드 Back). 게임 안 텍스트 최소화 원칙상 디버그는 기본 꺼짐.

var _label: Label
var _cross: Control
var _aim_text := "-"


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


func _draw_cross() -> void:
	var c := _cross.size * 0.5
	_cross.draw_circle(c, 3.5, Color(0, 0, 0, 0.45))
	_cross.draw_circle(c, 2.2, Color(1, 1, 1, 0.9))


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
