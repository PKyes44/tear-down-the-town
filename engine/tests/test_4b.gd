extends SceneTree
## 4b 해체 규칙 통합 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_4b.gd

var fails := 0


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	await physics_frame
	var d: Node = main.dismantle
	var f: BrickField = main.fields["plot_1"]
	var s := f.structure

	# 1. 뽑기 가능한 블록 뽑기 + 되돌리기
	var free_id := -1
	for id in s.blocks:
		if d.state_of(f, id) == "free" and s.layer(id) > 3:
			free_id = id
			break
	var t0 := Time.get_ticks_usec()
	var r: String = d.try_pull(f, free_id)
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	check(r == "pulled" and f.is_hidden(free_id) and not s.blocks.has(free_id) and d.carried.size() == 1,
		"뽑기: #%d → %s, 숨김=%s, 들고 있는 수 %d (%.1f ms)" % [free_id, r, f.is_hidden(free_id), d.carried.size(), ms])
	d.undo()
	check(not f.is_hidden(free_id) and s.blocks.has(free_id) and d.carried.is_empty(), "되돌리기: #%d 복원" % free_id)

	# 2. 규칙 B: 위에 블록이 얹혀 있어도 무너지는 게 없으면 뽑힌다
	var under_id := -1
	for id in s.blocks:
		if not s.is_top_free(id) and not s.is_risky(id):
			under_id = id
			break
	var above_before := s.blocks_above(under_id)
	r = d.try_pull(f, under_id)
	check(r == "pulled" and s.is_stable(), "위에 %s 가 얹힌 #%d → %s, 구조 안정 %s" % [str(above_before), under_id, r, s.is_stable()])
	d.undo()

	# 3. 위험 블록 → 잠김, 지지대 자리 힌트 → 지지대 세우면 뽑힘
	var risky_id := -1
	for id in s.blocks:
		if s.is_risky(id):
			var h0 := s.hint_for_risky(id)
			if h0.has("support"):
				# 지지대 1개로 풀리는 경우만 (붕괴 덩어리가 하나로 이어진 경우)
				s.add_support(h0["support"])
				var ok1 := not s.is_risky(id)
				s.remove_support(h0["support"])
				if ok1:
					risky_id = id
					break
	check(risky_id >= 0, "지지대로 풀 수 있는 위험 블록 존재 (#%d)" % risky_id)
	var fall := s.collapse_set(risky_id)
	d.refresh_aim()
	d.aim_field = f
	d.aim_id = risky_id
	d.refresh_aim()
	var pred: Array = main.overlay.ids_in("predict")
	pred.sort()
	fall.sort()
	check(pred == fall, "붕괴 예측: 조준 시 빨강 흔들림 %d개 = 붕괴 집합 %d개" % [pred.size(), fall.size()])
	r = d.try_pull(f, risky_id)
	var h := s.hint_for_risky(risky_id)
	check(r == "risky" and s.blocks.has(risky_id) and (h.has("support") or h.has("blocks")), "위험: #%d → %s, 힌트 %s" % [risky_id, r, str(h)])
	if h.has("support"):
		d.place_support(f, h["support"])
		check(not s.is_risky(risky_id), "지지대 설치 후 #%d 위험 해제 (지지대 %d개)" % [risky_id, d.jack_count()])
		r = d.try_pull(f, risky_id)
		check(r == "pulled" and s.is_stable(), "지지대로 받친 뒤 뽑기 → %s, 구조 안정 %s" % [r, s.is_stable()])
		# 받친 블록이 남아 있으니 지지대 회수는 잠겨야 한다
		var cell: Vector3i = h["support"]
		var rr: String = d.remove_support(f, cell)
		check(rr == "locked" and s.supports.has(cell), "매달린 블록을 받친 지지대 회수 → %s (잠김)" % rr)
		d.undo()
		d.undo()
		check(s.blocks.has(risky_id) and s.supports.is_empty() and d.jack_count() == 0, "되돌리기 2번: 뽑기·지지대 모두 원래대로")

	# 4. 되돌리기는 최근 10개까지
	var pulled: Array[int] = []
	for i in 12:
		var cand := -1
		for id in s.blocks:
			if d.state_of(f, id) == "free":
				cand = id
				break
		d.try_pull(f, cand)
		pulled.append(cand)
	var n_undo := 0
	while d.undo():
		n_undo += 1
	check(n_undo == 10 and d.carried.size() == 2, "되돌리기 한도: %d번 되돌림, 남은 뽑은 블록 %d개" % [n_undo, d.carried.size()])

	# 5. 끝까지 해체 (탐욕 순서를 게임 동작으로 재생): 지지대 max_supports 개 이하
	var steps := 0
	var guard := 5000
	while not s.blocks.is_empty() and guard > 0:
		guard -= 1
		var cand := -1
		var top := -1
		for id in s.blocks:
			if d.state_of(f, id) == "free" and s.layer(id) > top:
				top = s.layer(id)
				cand = id
		if cand >= 0:
			d.try_pull(f, cand)
			steps += 1
			continue
		var placed := false
		for id in s.blocks:
			if s.is_risky(id):
				var hh := s.hint_for_risky(id)
				if hh.has("support"):
					d.place_support(f, hh["support"])
					placed = true
					break
		if not placed:
			break
	check(s.blocks.is_empty() and d.supports_placed == 0,
		"게임 동작으로 끝까지 해체: 남은 %d개, 뽑기 %d번, 지지대 %d개 (규칙 B 에서는 0개로 가능)" % [s.blocks.size(), steps, d.supports_placed])

	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
