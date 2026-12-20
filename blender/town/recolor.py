"""완성 마을 건물별 색 구성 — 건물마다 퍼스널 컬러 하나 (2026-12-20 사용자).

원칙 (마을이 따로 놀지 않게):
- 바탕은 모든 건물이 공유: 목재 갈색(brown), 돌 회색(gray), 회반죽(cream), 트림 흰색(white), 정원 초록(green 1x1).
- 지붕은 세 계열만: 슬레이트(blue), 테라코타(red), 나무 널(brown). 퍼스널 컬러 지붕은 교회(navy) 하나.
- 퍼스널 컬러는 palette.ACCENT_COLORS (같은 탁도의 흙빛 톤). 건물마다 벽 한 면적 또는 문·덧창·틀에 쓴다.
재건 블록의 종류·개수는 폐허와 같고 색만 바뀐다. 키는 "색" 또는 "색:종류" (종류 지정이 우선).
bpy 없이 import 된다. 부지 스레드는 new_A.json 을 만들 때 이 표를 그대로 적용하면 된다.
"""

SCHEMES = {
    # v5 (영국 마을 레퍼런스, 사용자 선택): 테라코타 지붕 늘림 (물레방앗간·여관), 여관 분홍 회반죽.
    # 2026-12-20 견본표 v3 (design/personal_colors.png): v2 + 목공소 캐러멜, 다리 갈색, 학교 테라코타 지붕,
    # 흰색은 크림으로 통합, 청록·자두·겨자 채도 13% 낮춤.
    # 따뜻한 색 건물 = 테라코타·나무 지붕, 차가운 색 건물 = 슬레이트 지붕.
    1:  dict(accent="barn_red", sub="cream", note="헛간 빨강 + 크림, 짙은 나무 지붕",
             roof={}, wall={"red": "barn_red", "white": "cream", "gray": "brown"}),
    2:  dict(accent="caramel", sub="brown", note="캐러멜 + 짙은 갈색, 짙은 나무 지붕 (사용자 OK)",
             roof={"red": "brown"}, wall={"brown": "caramel", "yellow": "brown", "white": "brown"}),
    3:  dict(accent="apricot", sub="cream", note="살구색 + 크림, 테라코타 지붕",
             roof={}, wall={"white": "apricot", "gray": "cream"}),
    4:  dict(accent="teal", sub="cream", note="청록 + 크림, 슬레이트 지붕",
             roof={"red": "blue", "green": "teal", "white": "cream"},
             wall={"brown": "cream", "white": "teal", "green": "teal", "yellow": "cream"}),
    5:  dict(accent="moss", sub="gray", note="이끼 초록 + 돌 회색, 테라코타 지붕 (v5)",
             roof={}, wall={"brown": "moss", "white": "gray", "yellow": "gray"}),
    6:  dict(accent="brown", sub="cream", note="짙은 나무 갈색 판자 + 크림 트림, 짙은 나무 지붕 (빨강은 마구간 하나만)",
             roof={"red": "brown"}, wall={}),
    7:  dict(accent="pink", sub="brown", note="분홍 회반죽 + 짙은 갈색 목골조, 테라코타 지붕 (v5)",
             roof={}, wall={"white": "pink", "gray": "cream", "green:1x2": "brown", "yellow": "cream"}),
    8:  dict(accent="lake", sub="white", note="물빛 청회 + 흰색, 슬레이트 지붕",
             roof={"red": "blue", "brown": "blue"}, wall={"brown": "lake", "yellow": "white"}),
    9:  dict(accent="mustard", sub="cream", note="겨자색 + 크림, 테라코타 지붕 (따뜻한 색)",
             roof={}, wall={"yellow": "mustard"}),
    10: dict(accent="bottle", sub="glass", note="병색 초록 틀 + 세이지 유리",
             roof={"white": "bottle", "red": "bottle"}, wall={"green:column": "bottle", "white": "cream", "yellow": "bottle"}),
    11: dict(accent="rose", sub="white", note="장밋빛 + 흰 회반죽, 짙은 나무 갓",
             roof={"red": "brown"}, wall={"gray": "rose", "red": "white"}),
    12: dict(accent="navy", sub="gray", note="돌 회색 벽 + 남색 지붕·문", roof={"red": "navy"}, wall={"red": "navy"}),
}


def recolor(plot: int, block_type: str, color: str) -> str:
    s = SCHEMES.get(plot)
    if not s:
        return color
    m = s["roof"] if block_type.startswith("slope") else s["wall"]
    out = m.get(f"{color}:{block_type}", m.get(color, color))
    return "cream" if out == "white" else out   # 흰색·크림 통합 (v3)
