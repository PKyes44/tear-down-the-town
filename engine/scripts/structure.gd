class_name BrickStructure
extends RefCounted
## 구조 판정. blender/lib/structure.py 를 그대로 옮겼다 (같은 규칙, tests/test_4b.gd 가 Python 결과와 비교).
##
## 1. 접촉: 블록 A(층 L)의 아랫면 접촉 칸과 블록 B(층 L-1)의 윗면 접촉 칸이 겹치면 A-B 연결 (양방향).
## 2. 접지: 층 0 블록, 그리고 임시 지지대가 받치는 블록은 바닥(GROUND)과 연결.
## 3. 위험 블록 = 바닥 노드를 포함한 연결 그래프의 단절점. 빼면 다른 블록이 바닥과 끊긴다.
## 4. 뽑기 가능 = 위험 블록이 아니다 (2026-12-17 규칙 B). 위에 얹혀 있어도 아무것도 무너지지 않으면 뽑힌다.
##    이전 규칙(윗칸이 비어야 뽑기)은 is_top_free 로 남겨 둔다 (정보용).
## 지지대 칸 (x, y, layer) = 칸 (x, y) 아래에서 세워 layer 에 있는 블록을 받친다.

const GROUND := -1
const SLOPES := ["slope", "slope12"]
const ARCHES := ["arch", "arch6"]

var blocks := {}        ## id -> Dictionary {type, color, pos:Vector3i, rot, ...원본 키}
var occ := {}           ## Vector3i(x, y, layer) -> id
var supports := {}      ## Vector3i 칸 -> true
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


func _relink_ground(id: int) -> void:
	## 지지대가 바뀐 블록의 바닥 연결만 다시 계산.
	if not blocks.has(id):
		return
	var grounded := neighbors(id).has(GROUND)
	if grounded:
		_link(id, GROUND)
	else:
		_adj[id].erase(GROUND)
		_adj[GROUND].erase(id)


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


func add_support(cell: Vector3i) -> void:
	supports[cell] = true
	if occ.has(cell):
		_relink_ground(occ[cell])
	_dirty = true


func remove_support(cell: Vector3i) -> void:
	supports.erase(cell)
	if occ.has(cell):
		_relink_ground(occ[cell])
	_dirty = true


func supports_under(id: int) -> Array[Vector3i]:
	## 이 블록을 받치는 지지대 칸들.
	var out: Array[Vector3i] = []
	var L := layer(id)
	for c in _bottom[id]:
		var k := Vector3i(c.x, c.y, L)
		if supports.has(k):
			out.append(k)
	return out


func drop_orphan_supports() -> Array[Vector3i]:
	## 받치던 블록이 빠진 지지대 칸 (Python safe_order 와 같이 자동 회수). 지우고 목록을 돌려준다.
	var gone: Array[Vector3i] = []
	for k in supports.keys():
		if not occ.has(k):
			gone.append(k)
	for k in gone:
		supports.erase(k)
	if not gone.is_empty():
		_dirty = true
	return gone


func neighbors(id: int) -> Array[int]:
	## id 와 연결된 블록 (GROUND 포함).
	var out := {}
	var L := layer(id)
	for c in _bottom[id]:
		if L == 0 or supports.has(Vector3i(c.x, c.y, L)):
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


func _reach_from_ground(adj: Dictionary, removed: int = -999) -> Dictionary:
	var seen := {GROUND: true}
	var q: Array[int] = [GROUND]
	var head := 0
	while head < q.size():
		var u := q[head]
		head += 1
		for v in adj[u]:
			if not seen.has(v) and v != removed:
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
		_risky_cache = _articulation_points(_adjacency())
		_dirty = false
	return _risky_cache


func is_risky(id: int) -> bool:
	return risky().has(id)


func _articulation_points(adj: Dictionary) -> Dictionary:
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


func support_cell_for(id: int, prefer := Vector2i(-99999, -99999)) -> Variant:
	## 이 블록 아래 지지대를 세울 칸: 아랫면 접촉 칸 중 바로 아래가 비고 지지대가 없는 칸.
	## prefer 에 가장 가까운 칸을 고른다. 없으면 null.
	var L := layer(id)
	if L == 0:
		return null
	var cand: Array[Vector2i] = []
	for c in _bottom[id]:
		if not occ.has(Vector3i(c.x, c.y, L - 1)) and not supports.has(Vector3i(c.x, c.y, L)):
			cand.append(c)
	if cand.is_empty():
		return null
	cand.sort_custom(func(a, b): return a.distance_squared_to(prefer) < b.distance_squared_to(prefer) if prefer.x > -99999 else (a.x < b.x or (a.x == b.x and a.y < b.y)))
	return Vector3i(cand[0].x, cand[0].y, L)


func support_base_layer(cell: Vector3i) -> int:
	## 지지대가 서는 높이: 칸 (x, y) 에서 cell.z 아래로 처음 막힌 층의 바로 위 (없으면 0 = 땅).
	for L in range(cell.z - 1, -1, -1):
		if occ.has(Vector3i(cell.x, cell.y, L)):
			return L + 1
	return 0


func hint_for_risky(id: int) -> Dictionary:
	## 위험 블록을 눌렀을 때 보여줄 "먼저 할 일" 두 가지 (있는 것만):
	##   blocks  = 무너질 블록 중 지금 뺄 수 있는 블록 (먼저 빼면 하중이 줄어든다)
	##   support = 무너질 덩어리의 가장 낮은 블록 아래 지지대 자리 (세우면 이 블록을 바로 뺄 수 있다)
	var fall := collapse_set(id)
	var out := {}
	var first: Array[int] = []
	for f in fall:
		if not is_risky(f):
			first.append(f)
	if not first.is_empty():
		out["blocks"] = first
	fall.sort_custom(func(a, b): return layer(a) < layer(b))
	for f in fall:
		var cell = support_cell_for(f)
		if cell != null:
			out["support"] = cell
			out["for"] = f
			break
	return out


func safe_order(max_supports: int) -> Dictionary:
	## structure.safe_order 의 탐욕 절차 (검증용). 이 구조를 바꾸므로 복사본에서 부른다.
	var order: Array[int] = []
	var used := 0
	while not blocks.is_empty():
		var r := risky()
		var cand: Array[int] = []
		for b in blocks:
			if not r.has(b):
				cand.append(b)
		if not cand.is_empty():
			var top := -1
			for b in cand:
				top = maxi(top, layer(b))
			var b0 := -1
			for b in cand:
				if layer(b) == top:
					b0 = b
					break
			remove_block(b0)
			order.append(b0)
			drop_orphan_supports()
			continue
		if used >= max_supports:
			return {"ok": false, "order": order, "supports_used": used, "left": blocks.size()}
		var placed := false
		var pulls: Array[int] = []
		for b in blocks:
			pulls.append(b)
		pulls.sort_custom(func(a, b): return layer(a) > layer(b))
		for rb in pulls:
			var fall := collapse_set(rb)
			fall.sort_custom(func(a, b): return layer(a) < layer(b))
			for f in fall:
				var cell = support_cell_for(f)
				if cell != null:
					add_support(cell)
					used += 1
					placed = true
					break
			if placed:
				break
		if not placed:
			return {"ok": false, "order": order, "supports_used": used, "left": blocks.size()}
	return {"ok": true, "order": order, "supports_used": used, "left": 0}


func duplicate_structure() -> BrickStructure:
	var s := BrickStructure.new()
	for id in blocks:
		s.add_block(blocks[id])
	for k in supports:
		s.supports[k] = true
	return s
