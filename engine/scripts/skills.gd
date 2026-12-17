extends Node
## 스킬 상태 (autoload "Skills"). 스킬 트리(코르크보드)는 v0.2 에서 만든다.
## 스킬 트리가 생기기 전까지는 F4(시험용)로 켜고 끈다.

## 편의 갈래: 공중에서 한 번 더 점프 (2026-12-17 사용자 결정, 지지대 삭제와 함께)
var double_jump := false
## 공중 점프 횟수 (스킬 단계로 늘릴 여지)
var air_jumps := 1
## 해체 갈래: 통제 붕괴 (2026-12-17 사용자 결정, 스킬로 해금). 기본 잠김, 시험용 F5
var collapse := false


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("debug_double_jump"):
		double_jump = not double_jump
		print("double_jump = ", double_jump)
	elif event.is_action_pressed("debug_collapse_skill"):
		collapse = not collapse
		print("collapse = ", collapse)
