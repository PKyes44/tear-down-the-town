# engine/ — Godot 4.8 프로젝트

## 실행 (Windows)
1. Godot 4.8 stable **Standard** 실행 → Import → 이 폴더의 `project.godot` 선택
2. 처음 열면 에셋 가져오기(import)가 자동으로 돈다
3. F5 (메인 씬 `scenes/main.tscn`)

## 조작 (4a)
| 동작 | 키보드·마우스 | 게임패드 |
|---|---|---|
| 이동 | WASD | 왼쪽 스틱 |
| 시점 | 마우스 | 오른쪽 스틱 |
| 점프 | Space | A |
| 블록 1단 오르기 | 그냥 걸어가면 자동 | |
| 디버그 표시 (FPS, 조준 블록) | F3 | Back |
| 마우스 풀기 / 다시 잡기 | Esc / 클릭 | |

## 데이터
원본은 `export/`. 바뀌면 `python -I tools/sync_engine.py` 로 `engine/assets`, `engine/data` 에 복사한다.
맵 배치는 `data/town_mvp.json`.

## 검증
```
godot --headless --path engine --import
godot --headless --path engine --script res://tests/test_4a.gd     # 블록 수, 회전·위치, 콜리전↔id, 조준
godot --path engine --script res://tests/shot.gd -- <폴더>          # 스크린샷 3장
```

## 구조
- `scripts/bricks.gd` 블록 규격·격자 변환 (grid.py 와 같은 규칙)
- `scripts/brick_field.gd` 종류별 MultiMesh + 블록당 박스 콜리전 1개 (PhysicsServer)
- `shaders/brick.gdshader` 거친 제재목 나무 + 더러움·금·이끼·채도 (인스턴스 값)
- `scripts/player.gd` 1인칭 이동, 손 닿는 거리 3 m 조준
