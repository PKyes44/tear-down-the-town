"""블록 팔레트 상수. 색 이름만 확정, HEX 값은 B1(STYLE.md)에서 확정한다.

Blender 없이도 import 된다 (bpy 의존 없음).
"""

# 블록용 8색. 데이터(JSON)에는 이 이름만 쓴다.
BRICK_COLORS = {
    # 2026-12-20 완성 마을 레퍼런스(숲 속 목조 마을, 중세 목골조 마을)에 맞춰 톤 조정:
    # 짙은 목재 갈색, 따뜻한 돌 회색, 바랜 테라코타 지붕, 회반죽 흰색. 이름(데이터)은 그대로.
    "brown": "#7A5238",   # 목재·목골조 기둥 (이전 #9A6B4F)
    "gray": "#8C877E",    # 따뜻한 돌 회색 (이전 #8E9196)
    "red": "#B0603F",     # 바랜 테라코타 지붕 (이전 #C4574A)
    "cream": "#DCCDAA",   # 크림 (이전 #EADFC4)
    "green": "#6F8A55",   # 이끼·덧창 초록 (이전 #7FA36B)
    "blue": "#61809B",    # (이전 #6F93B8)
    "yellow": "#CDA852",  # 황토 (이전 #E3C15A)
    "white": "#EAE3D2",   # 회반죽 (이전 #F4F2EC)
}

COLOR_NAMES = frozenset(BRICK_COLORS)
