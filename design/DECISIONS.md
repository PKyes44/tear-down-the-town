# 고정값 결정 기록

| 항목 | 값 | 날짜 | 상태 |
|---|---|---|---|
| 엔진 | Godot 4.8 (Forward+) | 2026-12-17 | 확정 |
| 3D 툴 | Blender 5.2 LTS (Windows PC) | 2026-12-17 | 확정 |
| 저장소 | GitHub 비공개, Git LFS | 2026-12-17 | GitHub 연결 대기 |
| 테마 | 소규모 산골 마을 | 2026-12-17 | 확정 |
| 가제목 | Tear Down the Town | 2026-12-17 | 확정(가제) |
| 격자 | 가로 0.19 m, 1단 0.228 m (블록 수 약 2.3배, 0.25/0.3 m에서 축소) | 2026-12-17 | 확정 |
| MVP 범위 | 부지 1곳 한 바퀴 (계획 2단계에서 문서화) | 2026-12-17 | 확정 |

## 2026-12-17 블록 재질 = 칠한 나무
- 사용자: 반광택은 "싼티", 빛반사가 많다 → 4안 비교(renders/plot_1/material_compare.png) 후 "칠한 나무" 선택.
- 값: roughness 0.8, specular 0.08, coat 0, subsurface 0, 블록별 명도 0.9~1.06, 나무 결(2차 강화, 사용자 "나무 질감 더") = 블록 긴 축 기준 나이테(Wave RINGS, scale 2.5, 왜곡 3) + 가는 노이즈, 블록마다 결 위치 랜덤. 명도 0.62~1.0, 결 따라 거칠기 ±0.07, 범프 0.4. 색상(hue)은 팔레트 그대로. renders/plot_1/material_wood.png.
- Godot: StandardMaterial이 아닌 블록 셰이더 1개에 같은 값 + 결 노이즈 텍스처 1장. 낡음 마스크(더러움·금·이끼)와 같은 셰이더에서 처리.
- 2026-12-17 최종: 나무 표면 = "거친 제재목"(renders/plot_1/wood_surface_compare.png 4번). 나이테 비중 0.2, 곧은 섬유결 0.8(촘촘함 45, 길이 1.5), 나이테 scale 1.2·왜곡 2, 명도 0.58~1.0, 범프 1.0, roughness 0.9, specular 0.08. 위 나이테 강화안은 폐기.

## 2026-12-17 4a Godot 프로토타입 (블록 표시 + 1인칭)
- 엔진: Godot 유지 (사용자가 유니티·언리얼과 비교 후 결정).
- 블록 종류마다 MultiMesh 1개, 셰이더 1개. 콜리전은 PhysicsServer 정적 바디 1개에 블록당 박스 1개 (셰이프 번호 → 블록 id).
- 좌표: 데이터 (x, y, layer) → Godot (x·0.19, layer·0.228, −y·0.19). 회전 오프셋은 view_plot.place_real 과 같음. tests/test_4a.gd 로 1,228블록 전부 검증.
- 1인칭: 눈높이 1.6 m, 4 m/s, 손 닿는 거리 3 m, FOV 75.
- MVP 맵 배치는 engine/data/town_mvp.json (부지 중앙, 잔해는 문 앞 길에).
