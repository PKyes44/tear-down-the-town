extends Node
## 스킬 상태 (autoload "Skills"). 스킬 트리(코르크보드)는 v0.2 에서 만든다.
## 프로토타입 동안은 스킬로 들어갈 기능을 막지 않고 모두 켜 둔다 (2026-12-17 사용자 요청).
## 스킬 트리가 생기면 PROTOTYPE_ALL_UNLOCKED 를 false 로 바꿔 잠근다. F4·F5 로 꺼서 스킬 없는 상태를 시험할 수 있다.
const PROTOTYPE_ALL_UNLOCKED := true

## 편의 갈래: 공중에서 한 번 더 점프 (2026-12-17 사용자 결정, 지지대 삭제와 함께)
var double_jump := PROTOTYPE_ALL_UNLOCKED
## 공중 점프 횟수 (스킬 단계로 늘릴 여지)
var air_jumps := 1
## 해체 갈래: 통제 붕괴 (2026-12-17 사용자 결정, 스킬로 해금). 프로토타입에서는 켜짐, F5 로 끄고 켬
var collapse := PROTOTYPE_ALL_UNLOCKED


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("debug_double_jump"):
		double_jump = not double_jump
		print("double_jump = ", double_jump)
	elif event.is_action_pressed("debug_collapse_skill"):
		collapse = not collapse
		print("collapse = ", collapse)
