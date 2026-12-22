# engine/ — Godot 4.8 프로젝트

## 실행 (Windows)
1. Godot 4.8 stable **Standard** 실행 → Import → 이 폴더의 `project.godot` 선택
2. 처음 열면 에셋 가져오기(import)가 자동으로 돈다
3. F5 (메인 씬 `scenes/main.tscn`)

## 한 바퀴 플레이 (2026-12-22)
맵은 5곳 마을 배치(언덕·강, 강은 여울 징검돌로 건넘). 시작 위치에서 북쪽 길을 따라 가면 왼쪽 마구간(1,168블록), 오른쪽 목공소(1,952), 길 끝에 작업장, 그 너머 북서쪽에 풍차(3,892)가 있다. 부지마다 길 쪽에 표지판(설계안 A 축소 모형). 오른쪽에 2층 돌집, 강 건너 언덕에 교회. 왼쪽 위 글자는 가장 가까운 부지의 진행.
1. **해체**: 블록을 보고 왼클릭(누르고 있으면 연속). 빨강 = 빼면 무너지는 블록이라 잠김 → 하늘색 블록부터. 높은 곳은 Q 사다리. 부위 하나를 다 뜯으면 +1 SP.
2. **운반**: 손에 4개까지. 작업장 입고함 앞에서 G. 상태별로 자동 분류된다 (멀쩡 → 선반, 더러움 → 물통, 금 → 압착기).
3. **세척 (물통)**: 물통을 클릭하면 8개를 20초 불린다. 다 불면 다시 클릭하고 **누른 채 좌우로 문지르기**(이끼면 **아래로 긁기 ×3**).
4. **접착 (압착기)**: 작업대를 클릭하고 **누른 채 원 그리기 ×2**(나사 조이기) → 30초 굳힘 → 다시 클릭해서 꺼냄.
   물통·압착기는 해체하러 가 있는 동안에도 시간이 흐른다.
5. **빈 터**: 폐허 블록과 떨어진 블록을 모두 치우면 표지판이 "누르면 재건"이 된다. 창고가 모자라면 빨강, 다 차면 초록.
6. **재건**: 표지판을 클릭 → 바닥 단부터 반투명 고스트가 보인다. 고스트를 보고 왼클릭(누르고 있으면 연속). 받침이 있는 칸만 보이고, 창고(공용, 원격)에서 1개씩 꺼낸다. 빨간 고스트 = 그 블록이 아직 손질 중.
7. **완성**: 마지막 블록을 놓으면 +2 SP. (보상 연출 4e 는 다음 단계)

스킬창(Tab)은 프로토타입이라 단계 개방(완성 부지 2/3/5곳)을 건너뛴다. 해체로 받은 SP 로 현장 수거함(운반 2단계)을 사면 부지 앞에 수거함을 놓을 수 있다 (B).

## 조작
| 동작 | 키보드·마우스 | 게임패드 |
|---|---|---|
| 이동 | WASD | 왼쪽 스틱 |
| 시점 | 마우스 | 오른쪽 스틱 |
| 점프 (공중에서 한 번 더 = 더블점프 스킬) | Space | A |
| 스킬창 열기/닫기 (게임 멈춤. 카드 클릭 = 1레벨 배우기, 오른쪽 위 초기화 = 무료로 SP 전부 돌려받기) | Tab | Start |
| 시험용 SP +5 | F6 | - |
| 든 블록 입고함에 넣기 (작업장 입고함 또는 현장 수거함을 보거나 1.6 m 안. 클릭도 됨) | G | Y |
| 현장 수거함 놓기·옮기기 (운반 2단계 스킬) | B | 십자키 아래 |
| 물통·압착기: 클릭 = 담그기/올리기/꺼내기, 누른 채 마우스 = 손동작 (문지르기·긁기·원 그리기, 그동안 시점 고정) | 왼클릭 + 마우스 | RT + 오른쪽 스틱 |
| 표지판 클릭 = 설계안 A 선택 (빈 터일 때) / 고스트 보고 클릭 = 재건 블록 놓기 (누르고 있으면 연속) | 왼클릭 | RT |
| 작업장 코르크판 클릭 = 스킬창 (초기화는 작업장 안에서만) | 클릭 | A |
| 통제 붕괴 모드 켜기/끄기 (스킬창에서 배운 뒤. 켜면 조준만 해도 미리보기, 길게 눌러 무너뜨림) | C | RB |
| 든 블록 던지기 (맨 위 1개) | 우클릭 | LT |
| 사다리 놓기/회수 (조준한 벽에 기대거나 바닥에 세움). 사다리 앞에서 W/S 로 오르내림, 벽에 기대면 벽 꼭대기까지 늘어나고 맨 위에서 W 를 계속 누르면 벽·지붕 위로 올라탐, 점프로 내림 | Q | X |
| 블록 1단 오르기 | 그냥 걸어가면 자동 | |
| 블록 뽑기 (누르고 있으면 연속) | 왼쪽 클릭 | RT |
| 되돌리기 (최근 10개) | Ctrl+Z | LB |
| 디버그 표시 (FPS, 조준 블록) | F3 | Back |
| 마우스 풀기 / 다시 잡기 | Esc / 클릭 | |

## 데이터
원본은 `export/`. 바뀌면 `python -I tools/sync_engine.py` 로 `engine/assets`, `engine/data` 에 복사한다.
맵 배치는 `data/town_5.json` (`python -I tools/export_town_engine.py` 가 `blender/town/layout_5.py` 에서 생성). 고정 좌표 테스트용 소형 맵은 `data/town_mvp.json`.

## 검증
```
godot --headless --path engine --import
godot --headless --path engine --script res://tests/test_4a.gd        # 블록 수, 회전·위치, 콜리전↔id, 조준, 오르기
godot --headless --path engine --script res://tests/test_structure.gd # 구조 판정 = Python structure.py
godot --headless --path engine --script res://tests/test_4b.gd        # 뽑기·잠김·힌트·되돌리기·끝까지 해체
godot --headless --path engine --script res://tests/test_roof_walk.gd # 사다리로 올라탄 뒤 지붕 위 이동 중 몸·카메라가 블록과 겹치지 않음
godot --headless --path engine --script res://tests/test_parts.gd     # 철거 부위: 나눔·정보·다 뜯으면 SP·경고·스킬창 화면 맞춤
godot --headless --path engine --script res://tests/test_skills.gd    # 스킬 트리: SP 사기·선행 조건·준비 중·효과 적용·초기화·Tab
godot --headless --path engine --script res://tests/test_ladder.gd    # 사다리 놓기·늘어남·오르기·올라타기·지붕 손 닿기·벽 없어지면 눕기
godot --headless --path engine --script res://tests/test_collapse.gd  # 통제 붕괴·떨어진 블록 줍기·지붕 내리기
godot --headless --path engine --script res://tests/test_loop.gd      # 부지 1 한 바퀴: 전부 해체 → 손질 → 빈 터 → 표지판 A → 재건 → 완성 +2 SP, 시간 추정
godot --headless --path engine --script res://tests/test_workshop.gd  # 입고함 거리·분류, 길게 눌러 세척·접착, 묶음 스킬, 선반 수량, 초기화 위치 제한, 현장 수거함
godot --path engine --script res://tests/shot.gd -- <폴더>          # 스크린샷 3장
```

## 구조
- `scripts/bricks.gd` 블록 규격·격자 변환 (grid.py 와 같은 규칙)
- `scripts/brick_field.gd` 종류별 MultiMesh + 블록당 박스 콜리전 1개 (PhysicsServer)
- `shaders/brick.gdshader` 거친 제재목 나무 + 더러움·금·이끼·채도 (인스턴스 값)
- `scripts/player.gd` 1인칭 이동, 손 닿는 거리 3 m 조준
- `scripts/structure.gd` 구조 판정 (structure.py 이식). 기준값: `python -I tools/export_structure_fixture.py`
- `scripts/dismantle.gd` 해체 규칙: 조준 상태 흰/노랑/빨강, 붕괴 예측, 먼저 뺄 블록 힌트, 되돌리기
- `scripts/skills.gd` 스킬 상태 autoload (SP, 레벨, 효과 stat). 데이터 `data/skills.json`
- `scripts/skill_tree.gd` + `skill_icons.gd` 스킬창 (Tab, 코르크판 + 아이콘 카드, 화면 비율 맞춤, 마우스 올리면 설명)
- `scripts/part_hud.gd` 철거 부위 가이드라인·우상단 부위 정보·붕괴 위험 경고·부위 완료 알림 (부위 = data/plots/plot_<n>/parts.json)
- `scripts/ladder.gd` 기본 공구 사다리 (임시 박스 형태)
- `scripts/debris_pile.gd` 통제 붕괴로 바닥에 떨어진 블록 더미 (MultiMesh + 회전 박스 충돌)
- `scripts/held_stack.gd` 화면 오른쪽 아래 오른손 + 든 블록 (한도 4)
- `scripts/brick_overlay.gd` + `shaders/overlay.gdshader` 하이라이트 겹그림 (흔들림)
- `scripts/sfx.gd` 코드로 합성한 임시 효과음
