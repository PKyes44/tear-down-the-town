extends Node
## 입력 매핑 (autoload "Inputs"). 키보드·마우스 + 게임패드 기본 매핑 (MVP 2장).
## project.godot 에 직렬화하는 대신 코드로 등록한다 (읽고 고치기 쉽게).

const DEADZONE := 0.2


func _enter_tree() -> void:
	_key("move_forward", KEY_W); _axis("move_forward", JOY_AXIS_LEFT_Y, -1.0)
	_key("move_back", KEY_S); _axis("move_back", JOY_AXIS_LEFT_Y, 1.0)
	_key("move_left", KEY_A); _axis("move_left", JOY_AXIS_LEFT_X, -1.0)
	_key("move_right", KEY_D); _axis("move_right", JOY_AXIS_LEFT_X, 1.0)
	_axis("look_left", JOY_AXIS_RIGHT_X, -1.0)
	_axis("look_right", JOY_AXIS_RIGHT_X, 1.0)
	_axis("look_up", JOY_AXIS_RIGHT_Y, -1.0)
	_axis("look_down", JOY_AXIS_RIGHT_Y, 1.0)
	_key("jump", KEY_SPACE); _button("jump", JOY_BUTTON_A)
	_mouse("interact", MOUSE_BUTTON_LEFT); _axis("interact", JOY_AXIS_TRIGGER_RIGHT, 1.0)
	_key("ladder", KEY_Q); _button("ladder", JOY_BUTTON_X)
	_mouse("throw", MOUSE_BUTTON_RIGHT); _axis("throw", JOY_AXIS_TRIGGER_LEFT, 1.0)
	_key("skill_tree", KEY_TAB); _button("skill_tree", JOY_BUTTON_START)
	_key("debug_add_sp", KEY_F6)
	_key("collapse_mode", KEY_C); _button("collapse_mode", JOY_BUTTON_RIGHT_SHOULDER)
	_key("deposit", KEY_G); _button("deposit", JOY_BUTTON_Y)  # 입고함·현장 수거함에 넣기
	_key("field_bin", KEY_B); _button("field_bin", JOY_BUTTON_DPAD_DOWN)  # 현장 수거함 놓기 (스킬)
	_key("toggle_debug", KEY_F3); _button("toggle_debug", JOY_BUTTON_BACK)
	_key("undo", KEY_Z, true); _button("undo", JOY_BUTTON_LEFT_SHOULDER)


func _ensure(action: String) -> void:
	if not InputMap.has_action(action):
		InputMap.add_action(action, DEADZONE)


func _key(action: String, key: Key, ctrl := false) -> void:
	_ensure(action)
	var e := InputEventKey.new()
	e.physical_keycode = key
	e.ctrl_pressed = ctrl
	InputMap.action_add_event(action, e)


func _mouse(action: String, button: MouseButton) -> void:
	_ensure(action)
	var e := InputEventMouseButton.new()
	e.button_index = button
	InputMap.action_add_event(action, e)


func _button(action: String, button: JoyButton) -> void:
	_ensure(action)
	var e := InputEventJoypadButton.new()
	e.button_index = button
	InputMap.action_add_event(action, e)


func _axis(action: String, axis: JoyAxis, dir: float) -> void:
	_ensure(action)
	var e := InputEventJoypadMotion.new()
	e.axis = axis
	e.axis_value = dir
	InputMap.action_add_event(action, e)
