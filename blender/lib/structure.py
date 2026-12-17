"""구조 판정: 지지, 안정성, 위험 블록, 붕괴 집합, 해체 순서. 순수 Python.

판정 모델 (엔진 E2 와 반드시 같은 로직을 쓴다)
------------------------------------------------
1. 접촉: 블록 A(layer L) 의 아랫면 접촉 칸과 블록 B(layer L-1) 의 윗면 접촉 칸이
   한 칸이라도 겹치면 A 는 B 위에 "얹혀" 있다 (B 가 A 를 받친다).
2. 접지: layer 0 블록은 바닥이 받친다.
3. 안정 (2026-12-17 변경, 아래 받침 기준): 모든 블록이 "아래로만 내려가는" 받침 경로로 바닥에 닿는다.
   위 블록에 매달린 블록은 버티지 못한다 (이전: 양방향 연결이라 매달림 허용 → 위험 블록의
   "먼저 뺄 블록" 힌트가 아래쪽에 뜨는 문제를 사용자가 짚음).
4. 위험 블록(risky): 빼면 다른 블록이 받침을 잃는 블록 = 받침 그래프(바닥 → 위)의 지배자(dominator).
   층 순서로 직접 지배자를 한 번에 구한다 (DAG).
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


def build_graph(g: Grid) -> dict[int, set[int]]:
    """블록 id -> 연결된 블록 id 집합. GROUND(-1) 노드 포함.

    의사코드:
      for b in blocks:
        for (x,y) in b.bottom_contact:
          if b.layer == 0: link(b, GROUND)
          o = occ[x, y, b.layer-1]
          if o and (x,y) in o.top_contact: link(b, o)
    """
    adj: dict[int, set[int]] = {GROUND: set()}
    for bid in g.blocks:
        adj[bid] = set()
    for b in g.blocks.values():
        L = b.layer
        for x, y in b.bottom_contact():
            if L == 0:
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


def _layers(g: Grid) -> dict[int, int]:
    d = {bid: b.layer for bid, b in g.blocks.items()}
    d[GROUND] = -1
    return d


def _reach_from_ground(adj: dict[int, set[int]], removed: set[int] = frozenset(),
                       layer: dict[int, int] | None = None) -> set[int]:
    """바닥에서 위로만 올라가며 닿는 블록 (받침 경로). layer 없으면 양방향 (예전 모델, 쓰지 않음)."""
    seen = {GROUND}
    q = deque([GROUND])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v in seen or v in removed:
                continue
            if layer is not None and layer[v] != layer[u] + 1:
                continue  # 아래로 내려가는 연결(매달림)은 받침이 아니다
            seen.add(v); q.append(v)
    seen.discard(GROUND)
    return seen


def unstable_blocks(g: Grid) -> list[int]:
    """받침 경로로 바닥에 닿지 않는 블록 (떠 있거나 매달린 블록)."""
    reach = _reach_from_ground(build_graph(g), layer=_layers(g))
    return sorted(set(g.blocks) - reach)


def is_stable(g: Grid) -> bool:
    return not unstable_blocks(g)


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


def dominators(adj: dict[int, set[int]], layer: dict[int, int]) -> dict[int, int]:
    """받침 DAG 의 직접 지배자. 층 순서로 처리: idom(v) = 받치는 블록들의 idom 트리 공통 조상."""
    idom = {GROUND: GROUND}
    depth = {GROUND: 0}

    def lca(a: int, b: int) -> int:
        while a != b:
            while depth[a] > depth[b]:
                a = idom[a]
            while depth[b] > depth[a]:
                b = idom[b]
            if a != b:
                a = idom[a]; b = idom[b]
        return a

    for v in sorted((n for n in adj if n != GROUND), key=lambda n: layer[n]):
        preds = [u for u in adj[v] if u in idom and layer[u] == layer[v] - 1]
        if not preds:
            continue  # 받침 없음 (불안정)
        d = preds[0]
        for u in preds[1:]:
            d = lca(d, u)
        idom[v] = d
        depth[v] = depth[d] + 1
    return idom


def risky_blocks(g: Grid) -> set[int]:
    """빼면 다른 블록이 무너지는 블록 (엔진의 붕괴 예측선과 같은 로직).

    의사코드: 받침 DAG 에서 다른 블록의 직접 지배자인 블록. 바닥 노드 자신은 제외.
    """
    idom = dominators(build_graph(g), _layers(g))
    return {d for v, d in idom.items() if v != GROUND and d != GROUND}


def collapse_set(g: Grid, removed_id: int) -> set[int]:
    """removed_id 를 빼면 무너지는 블록 집합 (removed_id 자신 제외). 늘 removed_id 보다 위층."""
    adj = build_graph(g)
    reach = _reach_from_ground(adj, {removed_id}, _layers(g))
    return set(g.blocks) - reach - {removed_id}


def is_top_free(g: Grid, bid: int) -> bool:
    """윗면 위 칸(layer+1)이 모두 비어 있다 (이전 뽑기 규칙. 지금은 정보용)."""
    b = g.blocks[bid]
    return all((x, y, b.layer + 1) not in g.occ for x, y in b.cells())


def is_pullable(g: Grid, bid: int, risky: set[int] | None = None) -> bool:
    """빼도 무너지는 블록이 없으면 뽑을 수 있다 (= 위험 블록이 아님). risky 를 넘기면 다시 계산하지 않는다."""
    if risky is None:
        risky = risky_blocks(g)
    return bid not in risky


def safe_order(g: Grid) -> dict:
    """무너뜨리지 않고 끝까지 해체하는 순서를 찾는다 (탐욕법, 지지대 없음 — 2026-12-17 삭제).

    매 단계: 위험하지 않은 블록 중 가장 높은 층부터 뺀다 (플레이어가 손 닿는 위쪽부터 정리하는 흐름).
    바닥과 연결된 그래프에는 단절점이 아닌 블록이 항상 있으므로 막히지 않는 것이 정상이다.

    반환: {"ok", "order", "stuck_at"}
    """
    g = g.copy()
    order: list[int] = []
    while g.blocks:
        risky = risky_blocks(g)
        cand = [b for b in g.blocks if b not in risky]
        if not cand:
            return {"ok": False, "order": order, "stuck_at": sorted(g.blocks)}
        top = max(g.blocks[b].layer for b in cand)
        batch = [b for b in cand if g.blocks[b].layer == top]
        # 같은 층 후보를 한 번에 빼 본다. 안정이 깨지면 1개만 뺀다.
        trial = g.copy()
        for b in batch:
            trial.remove(b)
        if len(batch) > 1 and not is_stable(trial):
            batch = batch[:1]
        for b in batch:
            g.remove(b)
            order.append(b)
    return {"ok": True, "order": order, "stuck_at": []}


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
