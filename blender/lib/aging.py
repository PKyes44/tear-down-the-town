"""낡은 건물 만들기: 폐허화 + 블록 상태 배정. 순수 Python, 시드 고정이라 다시 돌려도 같은 결과.

폐허화는 '블록 빼기'와 '떨어진 블록 쌓기'만 쓴다 (기울기 없음, CLAUDE.md 6장 격자 규칙 유지).
빼기는 매번 구조 안정성을 확인하고, 불안정해지면 되돌린다.

이끼(moss)는 old.json 에 저장하지 않는다. 엔진과 렌더러가 moss_amount() 로 같은 값을 계산한다
(셰이더 인스턴스 파라미터, CLAUDE.md 6장).
"""
from __future__ import annotations

import random
from dataclasses import dataclass

try:
    from .grid import Block, Grid
    from . import structure as st
except ImportError:
    from grid import Block, Grid
    import structure as st


@dataclass
class AgingParams:
    seed: int = 1
    dirty: float = 0.40
    cracked: float = 0.15
    broken: float = 0.0          # MVP 에서는 0 (분쇄기 없음)
    holes: float = 0.07          # 벽·지붕에 흩어진 빠진 자리 비율
    roof_holes: int = 3          # 지붕에 뚫린 큰 구멍 수
    roof_hole_r: float = 3.4     # 구멍 반지름 (칸)
    collapse_corners: int = 1    # 무너져 내린 모서리 수
    collapse_depth: int = 11      # 모서리에서 깎이는 최대 단 수
    fallen_ratio: float = 0.6    # 빠진 블록 중 바닥에 떨어진 채 남는 비율 (나머지는 사라진 것으로 침)


def _h(*v) -> float:
    """결정적 해시 -> 0..1"""
    x = 0
    for a in v:
        x = (x * 1_000_003 + int(a) * 2_654_435_761 + 97) & 0xFFFFFFFF
    x ^= x >> 13; x = (x * 1_274_126_177) & 0xFFFFFFFF; x ^= x >> 16
    return x / 0xFFFFFFFF


def moss_amount(b: Block, max_layer: int) -> float:
    """0..1. 낮은 층과 북쪽(+y) 면에 많이, 블록마다 얼룩."""
    low = max(0.0, 1.0 - b.layer / max(1, max_layer * 0.5))
    n = _h(b.pos[0] // 3, b.pos[1] // 3, b.layer // 2)  # 덩어리진 얼룩
    return max(0.0, min(0.85, low * (0.5 + n) - 0.15))


def _try_remove(g: Grid, bid: int) -> Block | None:
    if bid not in g.blocks:
        return None
    b = g.remove(bid)
    if st.unstable_blocks(g):
        g.place(b)
        return None
    return b


def ruin(g: Grid, p: AgingParams, wall_box: tuple[int, int, int, int], fp: tuple[int, int]) -> list[Block]:
    """g 를 폐허로 만든다. 빠진 블록 목록을 돌려준다 (떨어진 블록 배치에 사용)."""
    rnd = random.Random(p.seed)
    removed: list[Block] = []
    top = max(b.layer for b in g.blocks.values())
    x0, y0, x1, y1 = wall_box

    # 1) 무너진 모서리: 모서리에서 멀어질수록 덜 깎인다 (계단형)
    corners = [(x1, y0), (x0, y1), (x0, y0), (x1, y1)]  # 정면 오른쪽부터 (전/후 카메라에서 잘 보이게)
    for cx, cy in corners[:p.collapse_corners]:
        for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
            dist = min(abs(c[0] - cx) + abs(c[1] - cy) for c in b.cells())
            cut = p.collapse_depth - dist / 2.2 + rnd.uniform(-1, 1)
            if b.layer >= top - cut:
                r = _try_remove(g, b.id)
                if r: removed.append(r)

    # 2) 지붕 구멍
    roof_from = top - 5
    for _ in range(p.roof_holes):
        hx = rnd.uniform(x0 + 4, x1 - 4); hy = rnd.uniform(y0 + 3, y1 - 3)
        for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
            if b.layer < roof_from:
                continue
            bx = sum(c[0] for c in b.cells()) / len(b.cells())
            by = sum(c[1] for c in b.cells()) / len(b.cells())
            if (bx - hx) ** 2 + (by - hy) ** 2 < (p.roof_hole_r + rnd.uniform(-0.8, 0.8)) ** 2:
                r = _try_remove(g, b.id)
                if r: removed.append(r)

    # 3) 흩어진 빠진 자리 (위층일수록 많이)
    for b in sorted(g.blocks.values(), key=lambda b: -b.layer):
        if b.layer == 0:
            continue
        w = 0.6 + 0.8 * b.layer / top
        if rnd.random() < p.holes * w:
            r = _try_remove(g, b.id)
            if r: removed.append(r)

    # 4) 떨어진 블록: 벽 바깥 여백에 1~2단 무더기로
    fallen = []
    keep = removed[:]
    rnd.shuffle(keep)
    keep = keep[:int(len(keep) * p.fallen_ratio)]
    margin = [(x, y) for x in range(fp[0]) for y in range(fp[1])
              if not (x0 <= x <= x1 and y0 <= y <= y1)]
    inside = lambda x, y: x0 <= x <= x1 and y0 <= y <= y1
    for b in keep:
        done = False
        for _ in range(60):
            mx, my = rnd.choice(margin)
            rot = rnd.choice((0, 90, 180, 270))
            for L in (0, 1):
                nb = Block(b.id, b.type, b.color, (mx, my, L), rot)
                cells = nb.cells()
                if not all(0 <= x < fp[0] and 0 <= y < fp[1] and not inside(x, y) for x, y in cells):
                    break
                if any((x, y, L) in g.occ for x, y in cells):
                    continue  # 이 칸이 차 있으면 한 단 위에 얹어 본다
                if L == 1 and not any((x, y, 0) in g.occ for x, y in nb.bottom_contact()):
                    break
                g.place(nb)
                if L == 1 and st.unstable_blocks(g):
                    g.remove(nb.id)
                    break
                fallen.append(nb)
                done = True
                break
            if done:
                break
    return removed


def assign_conditions(g: Grid, p: AgingParams) -> None:
    """상태 배정: 떨어진 블록·지붕은 더 많이 상하고, 아래층은 더럽다."""
    rnd = random.Random(p.seed + 7)
    top = max(b.layer for b in g.blocks.values())
    for b in g.blocks.values():
        r = rnd.random()
        k = 1.0 + 0.5 * (b.layer / top)
        if r < p.broken:
            b.condition = "broken"
        elif r < p.broken + p.cracked * k:
            b.condition = "cracked"
        elif r < p.broken + p.cracked * k + p.dirty:
            b.condition = "dirty"
        else:
            b.condition = "ok"
        b.glued = b.condition == "ok" and rnd.random() < 0.05
