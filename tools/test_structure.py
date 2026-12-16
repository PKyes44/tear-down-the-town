"""structure.py 테스트 구조 4개 (PROMPTS.md B2).  python -I tools/test_structure.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender" / "lib"))

from grid import Block, Grid  # noqa: E402
import structure as st  # noqa: E402

_next = [0]


def B(t, pos, rot=0, color="brown"):
    _next[0] += 1
    return Block(_next[0] - 1, t, color, tuple(pos), rot)


def make(blocks) -> Grid:
    _next[0] = 0
    g = Grid()
    for b in blocks:
        g.place(b)
    return g


def tower() -> Grid:
    """1) 정상 탑: 2x4 를 엇갈려 5단."""
    _next[0] = 0
    bl = []
    for L in range(5):
        bl.append(B("2x4", (0, 0, L)) if L % 2 == 0 else B("2x4", (0, 0, L), rot=90))
    # rot=90 인 2x4 는 x 4칸, y 2칸 -> 위아래가 2x2 만큼 겹침
    return make(bl)


def floating() -> Grid:
    """2) 떠 있는 블록: 바닥 블록 하나 + 공중 2단에 블록 하나."""
    _next[0] = 0
    return make([B("2x2", (0, 0, 0)), B("2x2", (5, 5, 2))])


def lintel() -> Grid:
    """3) 아치(인방): 기둥 2개 위 1x4 인방, 인방 아래 가운데에 매달린 1x2.
    매달린 블록은 위가 막혀 못 뽑고, 인방을 빼면 매달린 블록이 무너진다 -> 지지대 1개 필요."""
    _next[0] = 0
    return make([
        B("1x1", (0, 0, 0)), B("1x1", (0, 0, 1)),      # 기둥 A
        B("1x1", (0, 3, 0)), B("1x1", (0, 3, 1)),      # 기둥 B
        B("1x4", (0, 0, 2)),                           # 인방
        B("1x2", (0, 1, 1), color="cream"),            # 매달린 블록
    ])


def cantilever() -> Grid:
    """4) 캔틸레버: 기둥 위 2x4 가 x 방향으로 2칸 튀어나오고, 끝에 블록이 얹혀 있다.
    끝 블록을 먼저 빼야 보가 뽑기 가능해진다 (뜯는 순서가 중요). 지지대 0개."""
    _next[0] = 0
    return make([
        B("2x2", (0, 0, 0)), B("2x2", (0, 0, 1)),      # 기둥
        B("2x4", (0, 0, 2), rot=90),                   # 보: x 0..3, y 0..1
        B("2x2", (2, 0, 3), color="cream"),            # 튀어나온 끝에 얹힌 블록
    ])


def show(name, g, expect_stable, expect_ok0, expect_sup):
    unstable = st.unstable_blocks(g)
    print(f"\n[{name}] 블록 {len(g.blocks)}개")
    print(f"  안정: {not unstable}  떠 있는 블록: {unstable}")
    assert (not unstable) == expect_stable, name
    if unstable:
        return
    risky = st.risky_blocks(g)
    print(f"  supported_by: {st.compute_supported_by(g)}")
    print(f"  위험 블록: {sorted(risky)}  " +
          "  ".join(f"{r}->무너짐 {sorted(st.collapse_set(g, r))}" for r in sorted(risky)))
    print(f"  뽑기 가능: {sorted(b for b in g.blocks if st.is_pullable(g, b))}")
    r0 = st.safe_order(g, 0)
    r = r0 if r0["ok"] else st.safe_order(g, None)
    print(f"  지지대 없이 해체: {r0['ok']}  필요 지지대: {r['supports_used']}  순서: {r['order']}")
    assert r0["ok"] == expect_ok0, name
    assert r["ok"] and r["supports_used"] == expect_sup, name


def test_rotation():
    b = Block(0, "2x4", "red", (0, 0, 0), 90)
    assert b.size() == (4, 2) and sorted(b.cells()) == [(x, y) for x in range(4) for y in range(2)]
    a = Block(1, "arch", "red", (0, 0, 1), 90)
    assert a.bottom_contact() == {(0, 0), (3, 0)}, a.bottom_contact()
    s = Block(2, "slope", "red", (0, 0, 0), 180)
    assert s.top_contact() == {(0, 0), (1, 0)}, s.top_contact()


if __name__ == "__main__":
    test_rotation()
    show("1) 정상 탑", tower(), True, True, 0)
    show("2) 떠 있는 블록", floating(), False, None, None)
    # 규칙 B(2026-12-17): 매달린 블록 5 를 먼저 빼면 되므로 지지대 없이 해체 가능.
    # 연결 그래프에는 항상 단절점이 아닌 블록이 있으므로, 규칙 B 에서는 지지대 없이 끝까지 해체할 수 있다.
    show("3) 아치(인방) + 매달린 블록", lintel(), True, True, 0)
    show("4) 캔틸레버", cantilever(), True, True, 0)
    print("\n전부 통과")
