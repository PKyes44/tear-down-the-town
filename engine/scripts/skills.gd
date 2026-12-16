extends Node
## 스킬 상태 (autoload "Skills"). 스킬 트리(코르크보드)는 v0.2 에서 만든다.
## MVP 에서는 여기 값을 켜 둔 채로 시험한다.

## 편의 갈래: 공중에서 한 번 더 점프 (2026-12-17 사용자 결정, 지지대 삭제와 함께)
var double_jump := true
## 공중 점프 횟수 (스킬 단계로 늘릴 여지)
var air_jumps := 1
