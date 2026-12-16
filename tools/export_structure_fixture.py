"""Godot 구조 판정(engine/scripts/structure.gd)이 Python structure.py 와 같은지 비교할 기준값을 만든다.

  python -I tools/export_structure_fixture.py [plot_n]   -> engine/tests/fixtures/plot_n_structure.json

Python 탐욕 해체 순서(safe_order)를 앞에서부터 k 개 뺀 상태 몇 곳(지지대 없이 안정한 상태만)에서
위험 블록, 뽑기 가능 블록, 위험 블록(최대 40개)의 붕괴 집합, 위가 막힌 블록의 "위 칸 블록"을 기록한다.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender" / "lib"))
from grid import Block, Grid  # noqa: E402
import structure as st  # noqa: E402


def above(g: Grid, bid: int) -> list[int]:
    b = g.blocks[bid]
    return sorted({g.occ[(x, y, b.layer + 1)] for x, y in b.cells() if (x, y, b.layer + 1) in g.occ})


def snapshot(g: Grid, k: int, removed: list[int]) -> dict:
    risky = st.risky_blocks(g)
    pull = [b for b in g.blocks if st.is_pullable(g, b, risky=risky)]
    return {
        "k": k,
        "removed": removed,
        "risky": sorted(risky),
        "pullable": sorted(pull),
        "collapse": {str(b): sorted(st.collapse_set(g, b)) for b in sorted(risky)[:40]},
        "above": {str(b): above(g, b) for b in list(g.blocks)[:200] if not st.is_top_free(g, b)},
    }


def main(plot: str) -> None:
    data = json.loads((ROOT / "export/plots" / plot / "old.json").read_text(encoding="utf-8"))
    pj = json.loads((ROOT / "export/plots" / plot / "plot.json").read_text(encoding="utf-8"))
    g = Grid()
    for d in data["blocks"]:
        g.place(Block.from_dict(d))
    res = st.safe_order(g, pj.get("max_supports"))
    order = res["order"]
    snaps = []
    for k in (0, len(order) // 8, len(order) // 4, len(order) // 2, 3 * len(order) // 4):
        h = g.copy()
        for b in order[:k]:
            h.remove(b)
        if st.is_stable(h):
            snaps.append(snapshot(h, k, order[:k]))
    out = {"plot": plot, "max_supports": pj.get("max_supports"), "python_safe_order_ok": res["ok"],
           "python_supports_used": res["supports_used"], "snapshots": snaps}
    p = ROOT / "engine/tests/fixtures" / f"{plot}_structure.json"
    p.write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print(f"{p.relative_to(ROOT)}: snapshots k={[s['k'] for s in snaps]}, "
          f"risky0={len(snaps[0]['risky'])}, risky&pullable0={len(snaps[0]['collapse'])}, supports={res['supports_used']}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "plot_1")
