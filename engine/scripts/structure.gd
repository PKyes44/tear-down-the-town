class_name BrickStructure
extends RefCounted
## 구조 판정. blender/lib/structure.py 를 그대로 옮겼다 (같은 규칙, tests/test_4b.gd 가 Python 결과와 비교).
##
## 1. 접촉: 블록 A(층 L)의 아랫면 접촉 칸과 블록 B(층 L-1)의 윗면 접촉 칸이 겹치면 A 는 B 위에 얹힘.
## 2. 접지: 층 0 블록은 바닥(GROUND)이 받침. (지지대는 2026-12-17 게임에서 삭제)
## 3. 안정 = 아래로만 내려가는 받침 경로로 바닥에 닿음 (2026-12-17 변경: 위에 매달린 블록은 버티지 못함).
##    위험 블록 = 받침 DAG 의 지배자(dominator). 빼면 위쪽 블록이 받침을 잃는다. 무너지는 블록은 늘 위층.
## 4. 뽑기 가능 = 위험 블록이 아니다 (2026-12-17 규칙 B). 위에 얹혀 있어도 아무것도 무너지지 않으면 뽑힌다.
##    이전 규칙(윗칸이 비어야 뽑기)은 is_top_free 로 남겨 둔다 (정보용).
##    위험 블록은 무너질 블록 중 위험하지 않은 것부터 빼면 풀린다 (그런 블록은 항상 있다).

const GROUND := -1
const SLOPES := ["slope", "slope12"]
const ARCHES := ["arch", "arch6"]

var blocks := {}        ## id -> Dictionary {type, color, pos:Vector3i, rot, ...원본 키}
var occ := {}           ## Vector3i(x, y, layer) -> id
var _cells := {}        ## id -> Array[Vector2i]
var _bottom := {}       ## id -> Dictionary(Vector2i -> true)
var _top := {}          ## id -> Dictionary(Vector2i -> true)
var _risky_cache := {}
var _adj := {GROUND: {}}   ## 연결 그래프 (증분 갱신): id -> Dictionary(이웃 id -> true)
var _dirty := true


func _init(list: Array = []) -> void:
	for b in list:
		add_block(b)


static func pos_of(b: Dictionary) -> Vector3i:
	var p = b["pos"]
	if p is Vector3i:
		return p
	return Vector3i(int(p[0]), int(p[1]), int(p[2]))


func add_block(b: Dictionary) -> void:
	var id := int(b["id"])
	var pos := pos_of(b)
	var type: String = b["type"]
	var rot := int(b["rot"])
	var s: Vector2i = Bricks.SHAPES[type]
	var cells := Bricks.cells(type, pos, rot)
	var bottom := {}
	var top := {}
	for lx in s.x:
		for ly in s.y:
			var c := Bricks.local_to_world_cell(type, pos, rot, lx, ly)
			var in_bottom := true
			if type in ARCHES:
				in_bottom = ly == 0 or ly == s.y - 1
			elif type == "slope_inv":
				in_bottom = ly == s.y - 1
			if in_bottom:
				bottom[c] = true
			if type not in SLOPES or ly == s.y - 1:
				top[c] = true
	for c in cells:
		var k := Vector3i(c.x, c.y, pos.z)
		assert(not occ.has(k), "칸 겹침 %s" % k)
		occ[k] = id
	blocks[id] = b
	_cells[id] = cells
	_bottom[id] = bottom
	_top[id] = top
	_adj[id] = {}
	for n in neighbors(id):
		_link(id, n)
	_dirty = true


func _link(a: int, b: int) -> void:
	_adj[a][b] = true
	_adj[b][a] = true


func remove_block(id: int) -> Dictionary:
	var b: Dictionary = blocks[id]
	var L := pos_of(b).z
	for c in _cells[id]:
		occ.erase(Vector3i(c.x, c.y, L))
	for n in _adj[id]:
		_adj[n].erase(id)
	_adj.erase(id)
	blocks.erase(id)
	_cells.erase(id)
	_bottom.erase(id)
	_top.erase(id)
	_dirty = true
	return b


func layer(id: int) -> int:
	return pos_of(blocks[id]).z


func neighbors(id: int) -> Array[int]:
	## id 와 연결된 블록 (GROUND 포함).
	var out := {}
	var L := layer(id)
	for c in _bottom[id]:
		if L == 0:
			out[GROUND] = true
		if L > 0:
			var o = occ.get(Vector3i(c.x, c.y, L - 1))
			if o != null and _top[o].has(c):
				out[o] = true
	for c in _top[id]:
		var o = occ.get(Vector3i(c.x, c.y, L + 1))
		if o != null and _bottom[o].has(c):
			out[o] = true
	var arr: Array[int] = []
	for k in out:
		arr.append(k)
	return arr


func _adjacency() -> Dictionary:
	return _adj


func _lyr(id: int) -> int:
	return -1 if id == GROUND else pos_of(blocks[id]).z


func _reach_from_ground(adj: Dictionary, removed: int = -999) -> Dictionary:
	## 바닥에서 위로만 (받침 경로)
	var seen := {GROUND: true}
	var q: Array[int] = [GROUND]
	var head := 0
	while head < q.size():
		var u := q[head]
		head += 1
		var lu := _lyr(u)
		for v in adj[u]:
			if not seen.has(v) and v != removed and _lyr(v) == lu + 1:
				seen[v] = true
				q.append(v)
	seen.erase(GROUND)
	return seen


func unstable_blocks() -> Array[int]:
	var reach := _reach_from_ground(_adjacency())
	var out: Array[int] = []
	for id in blocks:
		if not reach.has(id):
			out.append(id)
	return out


func is_stable() -> bool:
	return unstable_blocks().is_empty()


func risky() -> Dictionary:
	## 위험 블록 집합 (id -> true). 바뀐 게 없으면 캐시.
	if _dirty:
		_risky_cache = _dominator_risky()
		_dirty = false
	return _risky_cache


func is_risky(id: int) -> bool:
	return risky().has(id)


func _dominator_risky() -> Dictionary:
	## 받침 DAG 의 직접 지배자를 층 순서로 구한다. 다른 블록의 직접 지배자 = 위험 블록.
	var ids := blocks.keys()
	ids.sort_custom(func(a, b): return pos_of(blocks[a]).z < pos_of(blocks[b]).z)
	var idom := {GROUND: GROUND}
	var depth := {GROUND: 0}
	var out := {}
	for v in ids:
		var lv := pos_of(blocks[v]).z
		var d := -999
		for u in _adj[v]:
			if not idom.has(u) or _lyr(u) != lv - 1:
				continue
			d = u if d == -999 else _lca(d, u, idom, depth)
		if d == -999:
			continue  # 받침 없음
		idom[v] = d
		depth[v] = int(depth[d]) + 1
		if d != GROUND:
			out[d] = true
	return out


static func _lca(a: int, b: int, idom: Dictionary, depth: Dictionary) -> int:
	while a != b:
		while int(depth[a]) > int(depth[b]):
			a = idom[a]
		while int(depth[b]) > int(depth[a]):
			b = idom[b]
		if a != b:
			a = idom[a]
			b = idom[b]
	return a


func _articulation_points(adj: Dictionary) -> Dictionary:
	## (예전 양방향 모델, 쓰지 않음)
	## 반복형 Tarjan, 바닥 노드에서 출발 (structure.py 와 같은 절차).
	var disc := {GROUND: 0}
	var low := {GROUND: 0}
	var parent := {GROUND: null}
	var aps := {}
	var t := 0
	var stack: Array = [[GROUND, 0, adj[GROUND].keys()]]
	while not stack.is_empty():
		var top: Array = stack[-1]
		var u: int = top[0]
		var nb: Array = top[2]
		var advanced := false
		while top[1] < nb.size():
			var v: int = nb[top[1]]
			top[1] += 1
			if not disc.has(v):
				t += 1
				disc[v] = t
				low[v] = t
				parent[v] = u
				stack.append([v, 0, adj[v].keys()])
				advanced = true
				break
			elif parent[u] == null or v != parent[u]:
				low[u] = mini(low[u], disc[v])
		if not advanced:
			stack.pop_back()
			var p = parent[u]
			if p != null:
				low[p] = mini(low[p], low[u])
				if p != GROUND and low[u] >= disc[p]:
					aps[p] = true
	return aps


func collapse_set(id: int) -> Array[int]:
	## id 를 빼면 무너지는 블록 (id 자신 제외).
	var reach := _reach_from_ground(_adjacency(), id)
	var out: Array[int] = []
	for b in blocks:
		if b != id and not reach.has(b):
			out.append(b)
	return out


func collapse_set_multi(ids: Array) -> Array[int]:
	## ids 를 한꺼번에 빼면 무너지는 블록 (ids 제외). 통제 붕괴 덩어리 계산용.
	var removed := {}
	for i in ids:
		removed[i] = true
	var seen := {GROUND: true}
	var q: Array[int] = [GROUND]
	var head := 0
	while head < q.size():
		var u := q[head]
		head += 1
		var lu := _lyr(u)
		for v in _adj[u]:
			if not seen.has(v) and not removed.has(v) and _lyr(v) == lu + 1:
				seen[v] = true
				q.append(v)
	var out: Array[int] = []
	for b in blocks:
		if not seen.has(b) and not removed.has(b):
			out.append(b)
	return out


func is_pullable(id: int) -> bool:
	return not is_risky(id)


func is_top_free(id: int) -> bool:
	var L := layer(id)
	for c in _cells[id]:
		if occ.has(Vector3i(c.x, c.y, L + 1)):
			return false
	return true


func blocks_above(id: int) -> Array[int]:
	## 윗칸을 막고 있는 블록들 (먼저 뜯어야 할 블록).
	var L := layer(id)
	var out := {}
	for c in _cells[id]:
		var o = occ.get(Vector3i(c.x, c.y, L + 1))
		if o != null:
			out[o] = true
	var arr: Array[int] = []
	for k in out:
		arr.append(k)
	arr.sort()
	return arr


func hint_for_risky(id: int) -> Array[int]:
	## 위험 블록을 눌렀을 때 "먼저 뺄 블록": 무너질 블록 중 지금 뺄 수 있는 블록.
	var out: Array[int] = []
	for f in collapse_set(id):
		if not is_risky(f):
			out.append(f)
	return out


func safe_order() -> Dictionary:
	## structure.safe_order 의 탐욕 절차 (검증용): 위험하지 않은 블록 중 가장 높은 층부터. 이 구조를 바꾼다.
	var order: Array[int] = []
	while not blocks.is_empty():
		var r := risky()
		var b0 := -1
		var top := -1
		for b in blocks:
			if not r.has(b) and layer(b) > top:
				top = layer(b)
				b0 = b
		if b0 < 0:
			return {"ok": false, "order": order, "left": blocks.size()}
		remove_block(b0)
		order.append(b0)
	return {"ok": true, "order": order, "left": 0}


func duplicate_structure() -> BrickStructure:
	var s := BrickStructure.new()
	for id in blocks:
		s.add_block(blocks[id])
	return s
