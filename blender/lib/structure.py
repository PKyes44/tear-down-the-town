"""구조 판정: 지지, 안정성, 위험 블록, 붕괴 집합, 해체 순서. 순수 Python.

판정 모델 (엔진 E2 와 반드시 같은 로직을 쓴다)
------------------------------------------------
1. 접촉: 블록 A(layer L) 의 아랫면 접촉 칸과 블록 B(layer L-1) 의 윗면 접촉 칸이
   한 칸이라도 겹치면 A-B 는 연결된다. 장난감 블록처럼 위아래로 맞물리므로
   연결은 양방향이다 (아래 블록이 위 블록에 "매달릴" 수 있다).
2. 접지: layer 0 블록은 바닥과 연결된다. 임시 지지대가 받치는 블록도 바닥과 연결된다.
3. 안정: 모든 블록이 연결 그래프에서 바닥까지 경로를 가진다.
4. 위험 블록(risky): 빼면 다른 블록이 바닥과 끊기는 블록
   = 바닥 노드를 포함한 그래프의 단절점(articulation point). O(V+E) 한 번에 구한다.
5. 뽑기 가능(pullable) = 위험 블록이 아니다 (2026-12-17 규칙 B, 사용자 결정).
   위에 블록이 얹혀 있어도, 엇갈려 물린 옆 블록이 버텨서 아무것도 무너지지 않으면 뽑힌다.
   위험 블록은 무너질 블록을 지지대로 받치면 위험이 풀려 뽑을 수 있다.
   (이전 규칙: 윗칸이 비어야 뽑기 → is_top_free 로 남겨 둠. 정보 표시용)
   제한: 회전력(torque)은 계산하지 않는다. 캔틸레버 길이는 레벨 디자인 규칙으로 제한한다.

지지대 표기: (x, y, layer) = 칸 (x, y) 바닥에서 세워 layer 에 있는 블록을 받친다.
"""
from __future__ import annotations

from collections import deque

try:
    from .grid import Grid
except ImportError:  # 스크립트로 직접 실행할 때
    from grid import Grid

GROUND = -1


def build_graph(g: Grid, supports: set[tuple[int, int, int]] = frozenset()) -> dict[int, set[int]]:
    """블록 id -> 연결된 블록 id 집합. GROUND(-1) 노드 포함.

    의사코드:
      for b in blocks:
        for (x,y) in b.bottom_contact:
          if b.layer == 0 or (x,y,b.layer) in supports: link(b, GROUND)
          o = occ[x, y, b.layer-1]
          if o and (x,y) in o.top_contact: link(b, o)
    """
    adj: dict[int, set[int]] = {GROUND: set()}
    for bid in g.blocks:
        adj[bid] = set()
    for b in g.blocks.values():
        L = b.layer
        for x, y in b.bottom_contact():
            if L == 0 or (x, y, L) in supports:
                adj[b.id].add(GROUND); adj[GROUND].add(b.id)
            if L > 0:
                o = g.occ.get((x, y, L - 1))
                if o is not None and (x, y) in g.blocks[o].top_contact():
                    adj[b.id].add(o); adj[o].add(b.id)
    return adj


def compute_supported_by(g: Grid) -> dict[int, list[int]]:
    """바로 아래층 접촉 블록 목록 (old.json 의 supported_by 필드)."""
    out: dict[int, list[int]] = {}
    for b in g.blocks.values():
        s = set()
        if b.layer > 0:
            for x, y in b.bottom_contact():
                o = g.occ.get((x, y, b.layer - 1))
                if o is not None and (x, y) in g.blocks[o].top_contact():
                    s.add(o)
        out[b.id] = sorted(s)
    return out


def _reach_from_ground(adj: dict[int, set[int]], removed: set[int] = frozenset()) -> set[int]:
    seen = {GROUND}
    q = deque([GROUND])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in seen and v not in removed:
                seen.add(v); q.append(v)
    seen.discard(GROUND)
    return seen


def unstable_blocks(g: Grid, supports=frozenset()) -> list[int]:
    """바닥까지 경로가 없는 블록 (떠 있는 블록)."""
    reach = _reach_from_ground(build_graph(g, supports))
    return sorted(set(g.blocks) - reach)


def is_stable(g: Grid, supports=frozenset()) -> bool:
    return not unstable_blocks(g, supports)


def _articulation_points(adj: dict[int, set[int]]) -> set[int]:
    """반복형 Tarjan. 바닥 노드에서 출발 (모든 블록이 바닥과 연결돼 있다는 전제)."""
    disc: dict[int, int] = {}
    low: dict[int, int] = {}
    parent: dict[int, int | None] = {GROUND: None}
    aps: set[int] = set()
    t = 0
    root_children = 0
    disc[GROUND] = low[GROUND] = t
    stack = [(GROUND, iter(adj[GROUND]))]
    while stack:
        u, it = stack[-1]
        advanced = False
        for v in it:
            if v not in disc:
                t += 1
                disc[v] = low[v] = t
                parent[v] = u
                if u == GROUND:
                    root_children += 1
                stack.append((v, iter(adj[v])))
                advanced = True
                break
            elif v != parent[u]:
                low[u] = min(low[u], disc[v])
        if not advanced:
            stack.pop()
            p = parent[u]
            if p is not None:
                low[p] = min(low[p], low[u])
                if p != GROUND and low[u] >= disc[p]:
                    aps.add(p)
    return aps


def risky_blocks(g: Grid, supports=frozenset()) -> set[int]:
    """빼면 다른 블록이 무너지는 블록 (엔진의 붕괴 예측선과 같은 로직).

    의사코드: 바닥 노드를 포함한 연결 그래프의 단절점. 바닥 노드 자신은 제외.
    """
    return _articulation_points(build_graph(g, supports))


def collapse_set(g: Grid, removed_id: int, supports=frozenset()) -> set[int]:
    """removed_id 를 빼면 무너지는 블록 집합 (removed_id 자신 제외)."""
    adj = build_graph(g, supports)
    reach = _reach_from_ground(adj, {removed_id})
    return set(g.blocks) - reach - {removed_id}


def is_top_free(g: Grid, bid: int) -> bool:
    """윗면 위 칸(layer+1)이 모두 비어 있다 (이전 뽑기 규칙. 지금은 정보용)."""
    b = g.blocks[bid]
    return all((x, y, b.layer + 1) not in g.occ for x, y in b.cells())


def is_pullable(g: Grid, bid: int, supports=frozenset(), risky: set[int] | None = None) -> bool:
    """빼도 무너지는 블록이 없으면 뽑을 수 있다 (= 위험 블록이 아님). risky 를 넘기면 다시 계산하지 않는다."""
    if risky is None:
        risky = risky_blocks(g, supports)
    return bid not in risky


def _support_cell_for(g: Grid, bid: int, supports) -> tuple[int, int, int] | None:
    """블록 아래에 지지대를 세울 수 있는 칸: 아랫면 접촉 칸 중 바로 아래가 비어 있는 칸."""
    b = g.blocks[bid]
    if b.layer == 0:
        return None
    for x, y in sorted(b.bottom_contact()):
        if (x, y, b.layer - 1) not in g.occ and (x, y, b.layer) not in supports:
            return (x, y, b.layer)
    return None


def safe_order(g: Grid, supports_allowed: int | None = 0) -> dict:
    """무너뜨리지 않고 끝까지 해체하는 순서를 찾는다 (탐욕법).

    매 단계: 위험하지 않은 블록 중 가장 높은 층부터 뺀다 (플레이어가 손 닿는 위쪽부터 정리하는 흐름).
    막히면(남은 블록이 전부 위험) 지지대를 세운다:
      위험 블록 r 의 붕괴 집합에서 가장 낮은 블록 아래에 지지대 1개.
    지지대 개수는 탐욕법 결과라 최소의 상한이다 (정확한 최소는 아님).
    지지대는 받치던 블록이 빠지면 함께 회수된다.

    반환: {"ok", "order", "supports_used", "supports_peak", "stuck_at"}
    """
    g = g.copy()
    supports: set[tuple[int, int, int]] = set()
    order: list[int] = []
    used = peak = 0
    while g.blocks:
        risky = risky_blocks(g, supports)
        cand = [b for b in g.blocks if b not in risky]
        if cand:
            top = max(g.blocks[b].layer for b in cand)
            batch = [b for b in cand if g.blocks[b].layer == top]
            # 같은 층 후보를 한 번에 빼 본다. 안정이 깨지면 1개만 뺀다.
            trial = g.copy()
            for b in batch:
                trial.remove(b)
            trial_sup = {s for s in supports if trial.occ.get(s) is not None}
            if len(batch) > 1 and not is_stable(trial, trial_sup):
                batch = batch[:1]
            for b in batch:
                g.remove(b)
                order.append(b)
            supports = {s for s in supports if g.occ.get(s) is not None}
            continue
        # 막힘
        if supports_allowed is not None and used >= supports_allowed:
            return {"ok": False, "order": order, "supports_used": used,
                    "supports_peak": peak, "stuck_at": sorted(g.blocks)}
        placed = False
        for r in sorted(g.blocks, key=lambda b: -g.blocks[b].layer):
            fall = collapse_set(g, r, supports)
            for f in sorted(fall, key=lambda b: g.blocks[b].layer):
                cell = _support_cell_for(g, f, supports)
                if cell:
                    supports.add(cell); used += 1; peak = max(peak, len(supports))
                    placed = True
                    break
            if placed:
                break
        if not placed:
            return {"ok": False, "order": order, "supports_used": used,
                    "supports_peak": peak, "stuck_at": sorted(g.blocks)}
    return {"ok": True, "order": order, "supports_used": used,
            "supports_peak": peak, "stuck_at": []}


def safe_order_exists(g: Grid, supports_allowed: int | None = 0) -> tuple[bool, int]:
    """(지지대 supports_allowed 개 이하로 해체 가능한가, 사용한 지지대 수)."""
    r = safe_order(g, supports_allowed)
    return r["ok"], r["supports_used"]


def build_order_stable(steps_blocks: list) -> tuple[bool, int | None]:
    """재건 steps 를 순서대로 놓을 때 매 단계 안정한가. (성공 여부, 처음 실패한 step i).

    놓인 블록은 모두 접지돼 있으므로(귀납), 새 블록은 layer 0 이거나
    이미 놓인 블록과 위/아래로 접촉하기만 하면 접지된다. O(블록 수 x 칸 수).
    """
    g = Grid()
    for i, b in enumerate(steps_blocks):
        g.place(b)
        if b.layer == 0:
            continue
        ok = False
        for x, y in b.bottom_contact():
            o = g.occ.get((x, y, b.layer - 1))
            if o is not None and (x, y) in g.blocks[o].top_contact():
                ok = True; break
        if not ok:
            for x, y in b.top_contact():
                o = g.occ.get((x, y, b.layer + 1))
                if o is not None and (x, y) in g.blocks[o].bottom_contact():
                    ok = True; break
        if not ok:
            return False, i
    return True, None
