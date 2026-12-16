"""격자 점유 맵과 블록 정의. 순수 Python (Blender 없이 실행 가능).

좌표: 정수 격자 (x, y, layer). 가로 1칸 = 0.19 m, 1단 = 0.228 m (CLAUDE.md 6장).
블록의 pos 는 rot 적용 후 차지하는 칸들의 최소 모서리 (x, y) 와 layer.
모든 블록의 높이는 1단.

엔진 이식 메모 (GDScript/C#):
  - Grid = Dictionary[Vector3i, int]  (칸 -> 블록 id)
  - place/remove 는 블록이 차지하는 칸 목록을 돌며 O(칸 수)
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

GRID_X_M = 0.19
GRID_LAYER_M = 0.228

# 종류 -> (w, d): rot 0 에서 x 방향 칸 수, y 방향 칸 수
SHAPES: dict[str, tuple[int, int]] = {
    # 기본 블록
    "1x1": (1, 1),
    "1x2": (1, 2),
    "1x3": (1, 3),
    "1x4": (1, 4),
    "1x6": (1, 6),
    "2x2": (2, 2),
    "2x3": (2, 3),
    "2x4": (2, 4),
    "2x6": (2, 6),
    # 특수 블록
    "slope": (2, 2),      # 경사 2x2: 낮은 쪽이 -y(로컬). 아랫면 전체 접촉, 윗면은 높은 쪽 1줄(로컬 y=d-1)만
    "slope12": (1, 2),    # 작은 경사 1x2: 규칙은 slope 와 같음
    "slope_inv": (2, 2),  # 역경사 2x2 (처마 밑): 윗면 전체 접촉, 아랫면은 높은 쪽 1줄만
    "arch": (1, 4),       # 아치 1x4: 아랫면은 양 끝 칸만 접촉, 윗면 전체 접촉
    "arch6": (1, 6),      # 큰 아치 1x6: 아랫면은 양 끝 칸만
    "column": (1, 1),     # 둥근 기둥
}
SLOPES = ("slope", "slope12")
ARCHES = ("arch", "arch6")
ROTATIONS = (0, 90, 180, 270)
CONDITIONS = ("ok", "dirty", "cracked", "broken")


class CollisionError(ValueError):
    pass


@dataclass
class Block:
    id: int
    type: str
    color: str
    pos: tuple[int, int, int]
    rot: int = 0
    condition: str = "ok"
    glued: bool = False
    supported_by: list[int] = field(default_factory=list)

    @property
    def layer(self) -> int:
        return self.pos[2]

    def size(self) -> tuple[int, int]:
        w, d = SHAPES[self.type]
        return (d, w) if self.rot in (90, 270) else (w, d)

    def _local_to_world(self, lx: int, ly: int) -> tuple[int, int]:
        """rot 0 기준 로컬 칸 (lx, ly) -> 월드 칸. 회전 후에도 pos 가 최소 모서리."""
        w, d = SHAPES[self.type]
        x0, y0, _ = self.pos
        if self.rot == 0:
            return x0 + lx, y0 + ly
        if self.rot == 90:
            return x0 + (d - 1 - ly), y0 + lx
        if self.rot == 180:
            return x0 + (w - 1 - lx), y0 + (d - 1 - ly)
        return x0 + ly, y0 + (w - 1 - lx)  # 270

    def cells(self) -> list[tuple[int, int]]:
        w, d = SHAPES[self.type]
        return [self._local_to_world(lx, ly) for lx in range(w) for ly in range(d)]

    def bottom_contact(self) -> set[tuple[int, int]]:
        w, d = SHAPES[self.type]
        if self.type in ARCHES:
            return {self._local_to_world(lx, ly) for lx in range(w) for ly in (0, d - 1)}
        if self.type == "slope_inv":
            return {self._local_to_world(lx, d - 1) for lx in range(w)}
        return set(self.cells())

    def top_contact(self) -> set[tuple[int, int]]:
        w, d = SHAPES[self.type]
        if self.type in SLOPES:
            return {self._local_to_world(lx, d - 1) for lx in range(w)}
        return set(self.cells())

    def to_dict(self) -> dict:
        return {"id": self.id, "type": self.type, "color": self.color,
                "pos": list(self.pos), "rot": self.rot, "condition": self.condition,
                "glued": self.glued, "supported_by": list(self.supported_by)}

    @staticmethod
    def from_dict(d: dict) -> "Block":
        return Block(id=int(d["id"]), type=d["type"], color=d["color"],
                     pos=tuple(int(v) for v in d["pos"]), rot=int(d.get("rot", 0)),
                     condition=d.get("condition", "ok"), glued=bool(d.get("glued", False)),
                     supported_by=[int(i) for i in d.get("supported_by", [])])


class Grid:
    """칸 (x, y, layer) -> 블록 id 점유 맵."""

    def __init__(self) -> None:
        self.blocks: dict[int, Block] = {}
        self.occ: dict[tuple[int, int, int], int] = {}

    def place(self, b: Block) -> None:
        if b.id in self.blocks:
            raise CollisionError(f"id {b.id} 중복")
        if b.type not in SHAPES:
            raise ValueError(f"블록 {b.id}: 알 수 없는 종류 {b.type}")
        if b.rot not in ROTATIONS:
            raise ValueError(f"블록 {b.id}: 회전 {b.rot} 은 90도 단위가 아님")
        if b.layer < 0:
            raise ValueError(f"블록 {b.id}: layer {b.layer} < 0")
        keys = [(x, y, b.layer) for x, y in b.cells()]
        for k in keys:
            if k in self.occ:
                raise CollisionError(f"블록 {b.id} 이(가) 블록 {self.occ[k]} 와 칸 {k} 에서 겹침")
        for k in keys:
            self.occ[k] = b.id
        self.blocks[b.id] = b

    def remove(self, bid: int) -> Block:
        b = self.blocks.pop(bid)
        for x, y in b.cells():
            del self.occ[(x, y, b.layer)]
        return b

    def at(self, x: int, y: int, layer: int) -> int | None:
        return self.occ.get((x, y, layer))

    def copy(self) -> "Grid":
        g = Grid()
        g.blocks = dict(self.blocks)
        g.occ = dict(self.occ)
        return g

    def bounds(self) -> tuple[int, int, int, int, int]:
        """(min_x, min_y, max_x, max_y, max_layer), 칸 단위 포함 범위."""
        xs = [k[0] for k in self.occ]; ys = [k[1] for k in self.occ]; ls = [k[2] for k in self.occ]
        return min(xs), min(ys), max(xs), max(ys), max(ls)

    # --- JSON ---
    def to_list(self) -> list[dict]:
        return [self.blocks[i].to_dict() for i in sorted(self.blocks)]

    @staticmethod
    def from_list(items: list[dict]) -> "Grid":
        g = Grid()
        for d in items:
            g.place(Block.from_dict(d))
        return g


def load_json(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str | Path, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")
