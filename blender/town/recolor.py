"""완성 마을 건물별 색 구성 — 건물마다 퍼스널 컬러 하나 (2026-12-20 사용자).

원칙 (마을이 따로 놀지 않게):
- 바탕은 모든 건물이 공유: 목재 갈색(brown), 돌 회색(gray), 회반죽(cream), 트림 흰색(white), 정원 초록(green 1x1).
- 지붕은 세 계열만: 슬레이트(blue), 테라코타(red), 나무 널(brown). 퍼스널 컬러 지붕은 교회(navy) 하나.
- 퍼스널 컬러는 palette.ACCENT_COLORS (같은 탁도의 흙빛 톤). 건물마다 벽 한 면적 또는 문·덧창·틀에 쓴다.
재건 블록의 종류·개수는 폐허와 같고 색만 바뀐다. 키는 "색" 또는 "색:종류" (종류 지정이 우선).
bpy 없이 import 된다. 부지 스레드는 new_A.json 을 만들 때 이 표를 그대로 적용하면 된다.
"""

SCHEMES = {
    1:  dict(accent="barn_red", note="헛간 빨강 벽 + 흰 트림, 슬레이트 지붕",
             roof={"brown": "blue"}, wall={"red": "barn_red", "gray": "brown"}),
    2:  dict(accent="amber", note="통나무 벽 + 호박색 문·창틀, 테라코타 지붕",
             roof={}, wall={"yellow": "amber", "white": "amber", "gray": "gray"}),
    3:  dict(accent="apricot", note="살구색 회반죽 + 갈색 목골조, 슬레이트 지붕",
             roof={"red": "blue"}, wall={"white": "apricot", "gray": "cream"}),
    4:  dict(accent="teal", note="크림 회반죽 + 청록 틀·차양, 슬레이트 지붕",
             roof={"red": "blue", "green": "teal", "white": "cream"},
             wall={"brown": "cream", "white": "teal", "green": "teal", "yellow": "cream"}),
    5:  dict(accent="moss", note="돌·나무 + 이끼색 문·바퀴 테, 나무 널 지붕",
             roof={"red": "brown"}, wall={"white": "moss", "yellow": "moss"}),
    6:  dict(accent="oxblood", note="검붉은 판자 다리 + 흰 트림, 슬레이트 지붕",
             roof={"red": "blue"}, wall={"brown": "oxblood"}),
    7:  dict(accent="plum", note="크림 목골조 + 자두색 덧창, 테라코타 지붕",
             roof={}, wall={"gray": "cream", "green:1x2": "plum", "green:1x3": "plum", "yellow": "plum"}),
    8:  dict(accent="lake", note="나무 판자 빨래터 + 물빛 틀·문, 테라코타·나무 지붕",
             roof={"brown": "brown"}, wall={"white": "lake", "yellow": "lake"}),
    9:  dict(accent="mustard", note="겨자색 벽 + 흰 트림, 슬레이트 지붕",
             roof={"red": "blue"}, wall={"yellow": "mustard"}),
    10: dict(accent="bottle", note="세이지 유리 + 병색 철틀, 테라코타 지붕",
             roof={"white": "bottle"}, wall={"green:column": "bottle", "white": "cream", "yellow": "bottle"}),
    11: dict(accent="rose", note="흰 회반죽 탑 + 장밋빛 문·창, 나무 널 갓",
             roof={"red": "brown"}, wall={"gray": "white", "white": "rose", "red": "rose"}),
    12: dict(accent="navy", note="돌 교회 + 남색 지붕·문", roof={"red": "navy"}, wall={"red": "navy"}),
}


def recolor(plot: int, block_type: str, color: str) -> str:
    s = SCHEMES.get(plot)
    if not s:
        return color
    m = s["roof"] if block_type.startswith("slope") else s["wall"]
    return m.get(f"{color}:{block_type}", m.get(color, color))
