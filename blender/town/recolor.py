"""완성 마을 건물별 색 구성 — 건물마다 퍼스널 컬러 하나 (2026-12-20 사용자).

원칙 (마을이 따로 놀지 않게):
- 바탕은 모든 건물이 공유: 목재 갈색(brown), 돌 회색(gray), 회반죽(cream), 트림 흰색(white), 정원 초록(green 1x1).
- 지붕은 세 계열만: 슬레이트(blue), 테라코타(red), 나무 널(brown). 퍼스널 컬러 지붕은 교회(navy) 하나.
- 퍼스널 컬러는 palette.ACCENT_COLORS (같은 탁도의 흙빛 톤). 건물마다 벽 한 면적 또는 문·덧창·틀에 쓴다.
재건 블록의 종류·개수는 폐허와 같고 색만 바뀐다. 키는 "색" 또는 "색:종류" (종류 지정이 우선).
bpy 없이 import 된다. 부지 스레드는 new_A.json 을 만들 때 이 표를 그대로 적용하면 된다.
"""

SCHEMES = {
    # v6 (2026-12-20 사용자: 영국 시골 마을 레퍼런스에 맞게, 일관된 색). 지붕은 거의 다 기와,
    # 벽은 크림·흰 회반죽·분홍·버터·붉은 벽돌·목골조 중에서. 견본 design/personal_colors.png.
    1:  dict(accent="barn_red", sub="cream", roof_c="red", note="붉은 벽돌 + 크림 창틀, 기와",
             roof={"brown": "red"}, wall={"red": "barn_red", "white": "cream"}),
    2:  dict(accent="cream", sub="timber", roof_c="tile_dark", note="크림 회반죽 목골조, 묵은 기와",
             roof={"red": "tile_dark"}, wall={"brown": "cream", "brown:column": "timber", "brown:1x1": "timber",
                                              "yellow": "timber", "white": "cream"}),
    3:  dict(accent="butter", sub="timber", roof_c="thatch", note="버터색 회반죽 + 검은 나무, 초가 지붕",
             roof={"red": "thatch", "white": "thatch"}, wall={"white": "butter", "gray": "cream", "brown": "timber"}),
    # 2026-12-22: 부지 4 new_A 가 최종 색(흰 회반죽 + bottle + 기와)을 직접 담음 (사용자 OK) → 바꾸지 않음.
    4:  dict(accent="white", sub="bottle", roof_c="red", note="흰 회반죽 + 진초록 가게 앞, 기와 (데이터 색 그대로)",
             roof={}, wall={}),
    5:  dict(accent="barn_red", sub="gray", roof_c="tile_dark", note="붉은 벽돌 + 돌 회색, 묵은 기와",
             roof={"red": "tile_dark"}, wall={"brown": "barn_red", "white": "gray", "yellow": "gray"}),
    6:  dict(accent="gray", sub="cream", roof_c="gray", note="돌다리 (자리표시)", roof={}, wall={}),
    7:  dict(accent="white", sub="timber", roof_c="red", note="흰 회반죽 + 검은 목골조, 기와",
             roof={}, wall={"brown": "timber", "gray": "cream", "green:1x2": "timber", "yellow": "cream"}),
    8:  dict(accent="pink", sub="cream", roof_c="red", note="분홍 회반죽 + 크림, 기와",
             roof={"brown": "red"}, wall={"brown": "pink", "yellow": "cream"}),
    9:  dict(accent="barn_red", sub="cream", roof_c="tile_dark", note="붉은 벽돌 학교 + 크림 돌림띠, 묵은 기와",
             roof={"red": "tile_dark"}, wall={"yellow": "barn_red", "white": "cream"}),
    10: dict(accent="white", sub="glass", roof_c="glass", note="흰 칠 철틀 + 유리",
             roof={"white": "white", "red": "white"}, wall={"green:column": "white", "yellow": "cream"}),
    11: dict(accent="white", sub="timber", roof_c="timber", note="흰 회반죽 탑 + 검은 나무 갓",
             roof={"red": "timber"}, wall={"gray": "white", "white": "cream", "red": "timber", "brown": "timber"}),
    # 2026-12-22: 부지 12 new_A 가 최종 색(쌍탑 사암 = pink·butter 섞음, 크림 트림, 슬레이트)을 직접 담음 → 바꾸지 않음.
    12: dict(accent="pink", sub="butter", roof_c="blue", note="사암 쌍탑 교회 + 슬레이트 지붕 (데이터 색 그대로)", roof={}, wall={}),
}


def recolor(plot: int, block_type: str, color: str) -> str:
    s = SCHEMES.get(plot)
    if not s:
        return color
    m = s["roof"] if block_type.startswith("slope") else s["wall"]
    return m.get(f"{color}:{block_type}", m.get(color, color))
