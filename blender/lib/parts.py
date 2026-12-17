"""건물을 철거 단위 "부위"로 나눈다 (2026-12-17 사용자 결정: 부위 하나를 다 뜯을 때마다 SP).

순수 Python. 입력은 grid.Block 목록 + 건물 상자(격자 칸) + 벽 단수.
부위는 블록이 차지한 칸의 무게중심으로 정한다. 블록마다 정확히 한 부위에 속한다.
출력 = export/plots/plot_<n>/parts.json (old.json 형식은 그대로 두고 따로 낸다):
  {"plot": n, "parts": [{"id", "name", "sp", "blocks": [ids]}]}
"""
from collections import OrderedDict

# 표시 순서 = 위에서 아래로, 보통 뜯는 순서
ORDER = [
    ("roof_l", "지붕 왼쪽"), ("roof_r", "지붕 오른쪽"),
    ("gable_f", "앞 박공"), ("gable_b", "뒤 박공"),
    ("wall_f", "앞벽"), ("wall_b", "뒷벽"), ("wall_l", "왼벽"), ("wall_r", "오른벽"),
    ("inside", "실내"), ("base", "바닥 띠"),
    ("fence", "울타리"), ("yard", "마당"),
]
NAMES = dict(ORDER)


def classify(b, box, wall, fence_x) -> str:
    x0, y0, x1, y1 = box
    cells = b.cells()
    cx = sum(c[0] for c in cells) / len(cells) + 0.5
    cy = sum(c[1] for c in cells) / len(cells) + 0.5
    L = b.pos[2]
    inside = x0 <= cx <= x1 + 1 and y0 <= cy <= y1 + 1
    if not inside:
        if b.type == "column" or any(c[0] in fence_x for c in cells):
            return "fence"
        return "yard"
    xc = (x0 + x1 + 1) / 2
    if L > wall:
        if b.type in ("slope", "slope12"):
            return "roof_l" if cx < xc else "roof_r"
        if cy <= y0 + 2 or cy >= y1 - 1:
            return "gable_f" if cy < (y0 + y1 + 1) / 2 else "gable_b"
        return "roof_l" if cx < xc else "roof_r"  # 용마루 덮개
    if L == 0:
        on_ring = cx <= x0 + 2 or cx >= x1 - 1 or cy <= y0 + 2 or cy >= y1 - 1
        return "base" if on_ring else "inside"
    if cx <= x0 + 2:
        return "wall_l"
    if cx >= x1 - 1:
        return "wall_r"
    if cy <= y0 + 2:
        return "wall_f"
    if cy >= y1 - 1:
        return "wall_b"
    return "inside"


def split(blocks, box, wall, fence_x, sp_per_part=1) -> list[dict]:
    groups = OrderedDict((k, []) for k, _ in ORDER)
    for b in blocks:
        groups[classify(b, box, wall, fence_x)].append(b.id)
    return [{"id": k, "name": NAMES[k], "sp": sp_per_part, "blocks": sorted(ids)}
            for k, ids in groups.items() if ids]
