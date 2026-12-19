"""블록 팔레트 상수. 색 이름만 확정, HEX 값은 B1(STYLE.md)에서 확정한다.

Blender 없이도 import 된다 (bpy 의존 없음).
"""

# 블록용 8색. 데이터(JSON)에는 이 이름만 쓴다.
BRICK_COLORS = {
    "brown": "#9A6B4F",   # 나무 갈색 [초안]
    "gray": "#8E9196",    # 돌 회색 [초안]
    "red": "#C4574A",     # 지붕 빨강 [초안]
    "cream": "#EADFC4",   # 크림 [초안]
    "green": "#7FA36B",   # [초안]
    "blue": "#6F93B8",    # [초안]
    "yellow": "#E3C15A",  # [초안]
    "white": "#F4F2EC",   # [초안]
    "glass": "#BFE0E6",   # 유리 (부지 10부터, 반투명 재질. 도색 대상 아님) [초안]
}

COLOR_NAMES = frozenset(BRICK_COLORS)
