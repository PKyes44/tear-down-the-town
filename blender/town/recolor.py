"""완성 마을 건물별 색 구성 (2026-12-20 사용자: "건물마다 굳이 색상을 통일하지 않아도 돼").

재건(설계안 A) 블록의 종류·개수는 폐허와 같고, 색만 건물마다 다르게 바꾼다.
지붕 = 경사 블록(slope*), 나머지 = 벽·트림·마당. 맵에 없는 색은 그대로.
레퍼런스: 짙은 슬레이트 지붕과 테라코타 지붕이 섞이고, 벽은 목골조(흰+갈)·통나무(갈)·돌(회)·회반죽(크림·황토).
bpy 없이 import 된다. 부지 스레드는 new_A.json 을 만들 때 이 표를 그대로 적용하면 된다.
"""

SCHEMES = {
    1:  dict(note="빨간 마구간 + 슬레이트 지붕", roof={"brown": "blue"}, wall={}),
    2:  dict(note="통나무 목공소 + 슬레이트 지붕", roof={"red": "blue"}, wall={"white": "cream"}),
    3:  dict(note="목골조 빵집 + 테라코타 지붕", roof={}, wall={}),
    4:  dict(note="크림 회반죽 잡화점 + 슬레이트 지붕", roof={"red": "blue"}, wall={"brown": "cream", "white": "brown"}),
    5:  dict(note="돌·나무 물레방앗간 + 나무 지붕", roof={"red": "brown"}, wall={"brown": "red"}),
    6:  dict(note="나무 다리 + 슬레이트 지붕", roof={"red": "blue"}, wall={}),
    7:  dict(note="목골조 여관 + 테라코타 지붕", roof={}, wall={"gray": "cream"}),
    8:  dict(note="빨래터 + 나무 지붕", roof={"red": "brown"}, wall={"brown": "gray", "gray": "white"}),
    9:  dict(note="황토 학교 + 슬레이트 지붕", roof={"red": "blue"}, wall={}),
    10: dict(note="온실 (유리)", roof={}, wall={}),
    11: dict(note="흰 회반죽 풍차 + 나무 갓", roof={"red": "brown"}, wall={"gray": "white", "white": "gray"}),
    12: dict(note="돌 교회 + 슬레이트 지붕", roof={"red": "blue"}, wall={}),
}


def recolor(plot: int, block_type: str, color: str) -> str:
    s = SCHEMES.get(plot)
    if not s:
        return color
    m = s["roof"] if block_type.startswith("slope") else s["wall"]
    return m.get(color, color)
