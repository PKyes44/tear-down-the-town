"""블록 데이터 미리보기 PNG (Blender 없이, matplotlib). 기획 확인용이며 최종 렌더는 Blender.

사용 (코드):  from preview import render; render(grid, "out.png", title="...", highlight={id: "risky"})
사용 (CLI):   python -I tools/preview.py export/plots/plot_1/old.json out.png
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import colors as mcolors  # noqa: E402
from mpl_toolkits.mplot3d.art3d import Poly3DCollection  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "blender" / "lib"))
from grid import GRID_LAYER_M, GRID_X_M, Block, Grid, load_json  # noqa: E402
from palette import BRICK_COLORS  # noqa: E402

HL = {"risky": "#E0312B", "hanging": "#FF9F1C", "support": "#2A9D8F"}
SHADE = {"ok": 1.0, "dirty": 0.72, "cracked": 0.85, "broken": 0.6}


def _box(x0, y0, z0, x1, y1, z1):
    p = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (0, 3, 7, 4)]
    return [[p[i] for i in face] for face in f]


def _faces(b: Block):
    xs = [c[0] for c in b.cells()]; ys = [c[1] for c in b.cells()]
    gap = 0.012
    return _box(min(xs) * GRID_X_M + gap, min(ys) * GRID_X_M + gap, b.layer * GRID_LAYER_M,
                (max(xs) + 1) * GRID_X_M - gap, (max(ys) + 1) * GRID_X_M - gap,
                (b.layer + 1) * GRID_LAYER_M - gap)


def draw(ax, g: Grid, highlight: dict | None = None, supports=(), elev=24, azim=-58, title=""):
    highlight = highlight or {}
    polys, fcs = [], []
    for b in g.blocks.values():
        if b.id in highlight:
            c = mcolors.to_rgb(HL[highlight[b.id]])
        else:
            c = tuple(v * SHADE.get(b.condition, 1.0) for v in mcolors.to_rgb(BRICK_COLORS[b.color]))
        for k, face in enumerate(_faces(b)):
            polys.append(face)
            light = (1.0, 1.0, 0.82, 0.82, 0.68, 0.68)[k]
            fcs.append(tuple(min(1, v * light) for v in c))
    for (x, y, L) in supports:
        polys += _box(x * GRID_X_M + 0.09, y * GRID_X_M + 0.09, 0,
                      (x + 1) * GRID_X_M - 0.09, (y + 1) * GRID_X_M - 0.09, L * GRID_LAYER_M)
        fcs += [mcolors.to_rgb(HL["support"])] * 6
    pc = Poly3DCollection(polys, facecolors=fcs, edgecolors=(0, 0, 0, 0.25), linewidths=0.3)
    ax.add_collection3d(pc)
    x0, y0, x1, y1, L1 = g.bounds()
    sx = (x1 + 1) * GRID_X_M; sy = (y1 + 1) * GRID_X_M; sz = (L1 + 1) * GRID_LAYER_M
    m = max(sx, sy, sz)
    ax.set_xlim(x0 * GRID_X_M, x0 * GRID_X_M + m); ax.set_ylim(y0 * GRID_X_M, y0 * GRID_X_M + m)
    ax.set_zlim(0, m)
    ax.set_box_aspect((1, 1, 1))
    ax.view_init(elev=elev, azim=azim)
    ax.set_axis_off()
    if title:
        ax.set_title(title, fontsize=11)


def render(g: Grid, out: str, title="", highlight=None, supports=(), size=7.68, views=((24, -58),)):
    fig = plt.figure(figsize=(size * len(views), size), dpi=100)
    for i, (e, a) in enumerate(views):
        ax = fig.add_subplot(1, len(views), i + 1, projection="3d")
        draw(ax, g, highlight, supports, e, a, title if i == 0 else "")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


if __name__ == "__main__":
    data = load_json(sys.argv[1])
    render(Grid.from_list(data["blocks"]), sys.argv[2], title=Path(sys.argv[1]).name)
