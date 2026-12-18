"""마을 평면 스케치 (B3 스펙 확인용). blender/town/layout.py 만 읽는다.

python tools/town_sketch.py [out.png]
"""
import math
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Circle, Polygon, Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender" / "town"))
import layout as L  # noqa: E402

for f in font_manager.findSystemFonts():
    if "NotoSansCJK" in f or "NanumGothic" in f:
        font_manager.fontManager.addfont(f)
        plt.rcParams["font.family"] = font_manager.FontProperties(fname=f).get_name()
        break

RING_COL = {1: "#C9A36B", 2: "#7FA3B8", 3: "#8FAE6B"}


def main(out: str) -> None:
    fig, ax = plt.subplots(figsize=(7.68, 7.68), dpi=100)
    H = L.MAP_HALF_M
    # 지형 높이 음영
    import numpy as np
    xs = np.linspace(-H, H, 121)
    Z = np.array([[L.ground_z(x, y) for x in xs] for y in xs])
    ax.contourf(xs, xs, Z, levels=12, cmap="YlGn", alpha=0.55)
    ax.contour(xs, xs, Z, levels=[1, 2, 3, 4, 5, 6], colors="#6b7d4f", linewidths=0.4)
    # 강
    pts = L.RIVER["centerline"]
    hw = L.RIVER["width_m"] / 2
    up = [(x, y + hw) for x, y in pts]
    dn = [(x, y - hw) for x, y in reversed(pts)]
    ax.add_patch(Polygon(up + dn, color="#6FA3D0", zorder=2))
    # 길
    for name, r in L.ROADS.items():
        xs_, ys_ = zip(*r["pts"])
        ax.plot(xs_, ys_, color="#B08B5E", lw=r["width_m"] * 1.6, solid_capstyle="round", zorder=3)
    ax.add_patch(Circle(L.WORKSHOP["center"], L.WORKSHOP["square_r_m"], color="#C8AE88", zorder=3))
    # 작업장
    cx, cy = L.WORKSHOP["center"]
    w, d = L.WORKSHOP["size_m"]
    ax.add_patch(Rectangle((cx - w / 2, cy - d / 2), w, d, color="#5a4636", zorder=5))
    ax.text(cx, cy, "작업장", color="white", ha="center", va="center", fontsize=8, zorder=6)
    # 60 m 원
    ax.add_patch(Circle((cx, cy), L.MAX_WALK_M, fill=False, ls="--", ec="#aa3333", lw=0.8, zorder=4))
    # 부지
    for p in L.PLOTS:
        x0, y0, x1, y1 = L.plot_rect(p)
        ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=RING_COL[p["ring"]], ec="#333", lw=0.8, zorder=5))
        ax.text((x0 + x1) / 2, (y0 + y1) / 2, f"{p['n']}\n{p['name']}\n{p['blocks']:,}",
                ha="center", va="center", fontsize=6.2, zorder=6)
        sx, sy = L.sign_pos(p)
        if p["n"] != 6:
            nx, ny = L.nearest_road_point(sx, sy)
            ax.plot([sx, nx], [sy, ny], color="#B08B5E", lw=2.0 * 1.6, solid_capstyle="round", zorder=3)
        ax.plot([sx], [sy], marker="s", ms=3.5, color="#222", zorder=7)
    # 잔해
    for r in L.RUBBLE:
        ax.plot([r["at"][0]], [r["at"][1]], marker="X", ms=11, color="#7a2a2a", zorder=7)
        ax.text(r["at"][0] + 2.5, r["at"][1] - 2.5, f"{r['id']} → 겹{r['opens_ring']}", fontsize=6.5, color="#7a2a2a", zorder=7)
    ax.plot([L.SPAWN[0]], [L.SPAWN[1]], marker="^", ms=9, color="#222", zorder=7)
    ax.text(L.SPAWN[0] + 2, L.SPAWN[1], "시작", fontsize=7, zorder=7)
    ax.set_xlim(-H, H)
    ax.set_ylim(-H, H)
    ax.set_aspect("equal")
    ax.set_xticks(range(-60, 61, 20))
    ax.set_yticks(range(-60, 61, 20))
    ax.grid(alpha=0.2)
    ax.set_title("마을 평면 스케치 (120×120 m, 북쪽 위) — ■표지판  X길막 잔해  점선 = 작업장 60 m", fontsize=8)
    fig.tight_layout()
    fig.savefig(out)
    print("saved", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "renders/town/plan_sketch.png")
