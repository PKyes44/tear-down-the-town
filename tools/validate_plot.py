"""부지 데이터 검증 (CLAUDE.md 10장 validate_plot).

사용:  python -I tools/validate_plot.py export/plots/plot_1
       python -I tools/validate_plot.py export/plots/plot_1 --json   (결과를 JSON 으로)
종료 코드: 실패 항목이 있으면 1.

좌표는 부지 로컬 격자: 0 <= x < footprint[0], 0 <= y < footprint[1].
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "blender" / "lib"))

from grid import CONDITIONS, Block, CollisionError, Grid, load_json  # noqa: E402
from palette import COLOR_NAMES  # noqa: E402
import structure as st  # noqa: E402


class Report:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str]] = []
        self.metrics: dict = {}

    def check(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append((name, "PASS" if ok else "FAIL", detail))
        return ok

    def info(self, name: str, detail: str) -> None:
        self.rows.append((name, "INFO", detail))

    @property
    def failed(self) -> int:
        return sum(1 for r in self.rows if r[1] == "FAIL")

    def print(self) -> None:
        w = max(len(r[0]) for r in self.rows)
        for name, res, detail in self.rows:
            print(f"{res:4}  {name:<{w}}  {detail}")
        print(f"\n실패 {self.failed}개")


def _fmt(ids, n=8) -> str:
    ids = sorted(ids)
    return ", ".join(map(str, ids[:n])) + (f" 외 {len(ids) - n}개" if len(ids) > n else "")


def check_blocks_basic(rep: Report, tag: str, blocks: list[Block], fp: tuple[int, int]) -> None:
    bad_color = [b.id for b in blocks if b.color not in COLOR_NAMES]
    rep.check(f"{tag}: 팔레트 밖 색 0개", not bad_color, _fmt(bad_color))
    bad_cond = [b.id for b in blocks if b.condition not in CONDITIONS]
    rep.check(f"{tag}: 상태값 유효", not bad_cond, _fmt(bad_cond))
    out = [b.id for b in blocks
           if any(not (0 <= x < fp[0] and 0 <= y < fp[1]) for x, y in b.cells())]
    rep.check(f"{tag}: 부지 격자 {fp[0]}x{fp[1]} 안에 있음", not out, _fmt(out))


def build_grid(rep: Report, tag: str, blocks: list[Block]) -> Grid | None:
    g = Grid()
    errors = []
    for b in blocks:
        try:
            g.place(b)
        except (CollisionError, ValueError, KeyError) as e:
            errors.append(str(e))
    rep.check(f"{tag}: 격자 겹침·형식 오류 0개", not errors, "; ".join(errors[:3]))
    return g if not errors else None


def validate_old(rep: Report, old: dict, fp, max_supports) -> None:
    blocks = [Block.from_dict(d) for d in old["blocks"]]
    rep.metrics["old_blocks"] = len(blocks)
    rep.info("old: 블록 수", str(len(blocks)))
    check_blocks_basic(rep, "old", blocks, fp)
    g = build_grid(rep, "old", blocks)
    if g is None:
        return
    floating = st.unstable_blocks(g)
    rep.check("old: 떠 있는 블록 0개 (초기 구조 안정)", not floating, _fmt(floating))
    if floating:
        return
    calc = st.compute_supported_by(g)
    mism = [b.id for b in blocks if sorted(b.supported_by) != calc[b.id]]
    rep.check("old: supported_by 필드가 계산값과 일치", not mism, _fmt(mism))

    risky = st.risky_blocks(g)
    ratio = len(risky) / len(blocks)
    rep.metrics["risky_ratio"] = round(ratio, 4)
    rep.info("old: 위험 블록 비율", f"{len(risky)}/{len(blocks)} = {ratio:.1%}")

    r0 = st.safe_order(g, 0)
    rep.metrics["order_without_supports"] = r0["ok"]
    rep.info("old: 지지대 없이 해체 가능", "예" if r0["ok"] else f"아니오 (막힌 블록 {len(r0['stuck_at'])}개)")
    r = r0 if r0["ok"] else st.safe_order(g, None)
    rep.metrics["supports_needed"] = r["supports_used"]
    rep.metrics["star1_n"] = r["supports_used"]
    limit = "무제한" if max_supports is None else f"{max_supports}개"
    ok = r["ok"] and (max_supports is None or r["supports_used"] <= max_supports)
    rep.check(f"old: 해체 순서 존재 (지지대 {limit} 이하)", ok,
              f"필요 지지대 {r['supports_used']}개 (동시 최대 {r['supports_peak']}개, 탐욕법 상한)")
    rep.info("old: 별 ① 기준 n", f"지지대 {r['supports_used']}개 이하")


def validate_new(rep: Report, path: Path, plot: dict) -> None:
    v = load_json(path)
    tag = f"new_{v.get('variant', '?')}"
    fp = tuple(plot["footprint"])
    rep.check(f"{tag}: footprint = plot.json footprint", tuple(v["footprint"]) == fp,
              f"{v['footprint']} vs {list(fp)}")
    steps = v["steps"]
    blocks = [Block(id=s["i"], type=s["type"], color=s["color"], pos=tuple(s["pos"]),
                    rot=s.get("rot", 0)) for s in steps]
    rep.check(f"{tag}: brick_count = steps 수", v["brick_count"] == len(steps),
              f"{v['brick_count']} vs {len(steps)}")
    rep.check(f"{tag}: steps 의 i 가 0부터 연속", [s["i"] for s in steps] == list(range(len(steps))))
    demand = Counter(f"{b.type}:{b.color}" for b in blocks)
    rep.check(f"{tag}: demand = steps 집계", dict(demand) == {k: n for k, n in v["demand"].items() if n},
              "" if dict(demand) == v["demand"] else f"집계 {dict(demand)}")
    check_blocks_basic(rep, tag, blocks, fp)
    g = build_grid(rep, tag, blocks)
    if g is None:
        return
    ok, i = st.build_order_stable(blocks)
    rep.check(f"{tag}: steps 순서대로 쌓을 때 매 단계 지지 성립", ok,
              "" if ok else f"step {i} 에서 실패: {steps[i]}")
    rep.metrics[f"{tag}_blocks"] = len(blocks)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("plot_dir")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    d = Path(a.plot_dir)
    rep = Report()
    plot = load_json(d / "plot.json")
    fp = tuple(plot["footprint"])
    validate_old(rep, load_json(d / "old.json"), fp, plot.get("max_supports"))
    for p in sorted(d.glob("new_*.json")):
        validate_new(rep, p, plot)
    # 자급 규칙 (2026-12-17): 철거한 블록 = 설계안 A 블록, 종류·색까지 같음
    pa = d / "new_A.json"
    if plot.get("self_sufficient_A", True) and pa.exists():
        old_c = Counter(f"{b['type']}:{b['color']}" for b in load_json(d / "old.json")["blocks"])
        dem = Counter({k: n for k, n in load_json(pa)["demand"].items() if n})
        diff = (old_c - dem) + (dem - old_c)
        rep.check("old 블록 구성 = new_A 수요 (자급)", not diff, "" if not diff else f"차이 {dict(diff)}")
        rep.check("plot.json supply = old 집계", Counter(plot.get("supply", {})) == old_c)
    if a.json:
        print(json.dumps({"rows": rep.rows, "metrics": rep.metrics, "failed": rep.failed},
                         ensure_ascii=False, indent=1))
    else:
        rep.print()
    return 1 if rep.failed else 0


if __name__ == "__main__":
    sys.exit(main())
