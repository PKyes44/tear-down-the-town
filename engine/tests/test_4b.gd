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
	var vis_field: Array = f.visual_data(free_id)
	var t0 := Time.get_ticks_usec()
	var r: String = d.try_pull(f, free_id)
	var ms := (Time.get_ticks_usec() - t0) / 1000.0
	check(r == "pulled" and f.is_hidden(free_id) and not s.blocks.has(free_id) and d.carried.size() == 1,
		"뽑기: #%d → %s, 숨김=%s, 들고 있는 수 %d (%.1f ms)" % [free_id, r, f.is_hidden(free_id), d.carried.size(), ms])
	check(d.carried.size() == 1 and BrickVisual.vis_of(d.carried[0]) == vis_field,
		"색 일치: 건물에 있을 때 셰이더 입력 = 손에 든 블록 셰이더 입력")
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

	# 3. 위험 블록 → 조준 시 붕괴 예측(빨강), 누르면 잠김 + 먼저 뺄 블록(노랑) 힌트
	var risky_id := -1
	for id in s.blocks:
		# 되돌리기 한도(10) 안에서 원상복구까지 확인하려고 붕괴 덩어리가 작은 것을 고른다
		if s.is_risky(id) and not s.hint_for_risky(id).is_empty() and s.collapse_set(id).size() <= 6:
			risky_id = id
			break
	check(risky_id >= 0, "힌트가 있는 위험 블록 존재 (#%d)" % risky_id)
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
	var shown: Array = main.overlay.ids_in("hint")
	shown.sort()
	h.sort()
	check(r == "risky" and s.blocks.has(risky_id) and shown == h, "위험: #%d → %s, 하늘색 힌트 %d개 = 먼저 뺄 블록 %d개" % [risky_id, r, shown.size(), h.size()])
	# 힌트 블록을 위에서부터 빼 가면 결국 위험이 풀린다
	var n_hint_pulls := 0
	var guard0 := 200
	while s.is_risky(risky_id) and guard0 > 0:
		guard0 -= 1
		var hh := s.hint_for_risky(risky_id)
		if hh.is_empty():
			break
		var best: int = hh[0]
		for id in hh:
			if s.layer(id) > s.layer(best):
				best = id
		if d.try_pull(f, best) == "pulled":
			n_hint_pulls += 1
	check(not s.is_risky(risky_id) and d.try_pull(f, risky_id) == "pulled" and s.is_stable(),
		"힌트 블록 %d개를 뺀 뒤 #%d 뽑힘, 구조 안정" % [n_hint_pulls, risky_id])
	while d.undo():
		pass
	check(s.blocks.has(risky_id) and s.is_risky(risky_id), "되돌리기로 원래대로")

	# 4. 되돌리기는 최근 10개까지 (들기 한도와 따로 보려고 잠시 한도를 올린다)
	var cm0: int = d.carry_max
	d.carry_max = 20
	var pulled: Array[int] = []
	for i in 12:
		var cand := -1
		for id in s.blocks:
			if d.can_pull(d.state_of(f, id)):
				cand = id
				break
		d.try_pull(f, cand)
		pulled.append(cand)
	var n_undo := 0
	while d.undo():
		n_undo += 1
	d.carry_max = cm0
	check(n_undo == 10 and d.carried.size() == 2, "되돌리기 한도: %d번 되돌림, 남은 뽑은 블록 %d개" % [n_undo, d.carried.size()])

	# 4b. 들기 한도: 가득 차면 "full", 내려놓으면 다시 뽑힌다. 손 더미는 최대 8개까지 보인다
	var res_full := ""
	var g2 := 100
	while g2 > 0:
		g2 -= 1
		var cand2 := -1
		for id in s.blocks:
			if d.can_pull(d.state_of(f, id)):
				cand2 = id
				break
		res_full = d.try_pull(f, cand2)
		if res_full == "full":
			break
	check(res_full == "full" and d.carried.size() == d.carry_max and d.held.shown_count() == mini(d.carry_max, 4),
		"들기 한도: %d개에서 %s, 손에 보이는 블록 %d개" % [d.carried.size(), res_full, d.held.shown_count()])
	var dn: int = d.deposit(true)
	check(dn == d.carry_max and d.carried.is_empty() and d.held.shown_count() == 0 and not d.undo(),
		"내려놓기: %d개 창고로, 손 비움, 되돌리기 없음" % dn)

	# 4c. 던지기: 맨 위 블록이 날아가 떨어진 블록이 되고, 다시 줍거나 되돌릴 수 있다
	var pile: DebrisPile = main.debris
	for k in 2:
		for id in s.blocks:
			if d.can_pull(d.state_of(f, id)):
				d.try_pull(f, id)
				break
	var n_before: int = d.carried.size()
	var top_b: Dictionary = d.carried.back()
	var top_vis: Array = BrickVisual.vis_of(top_b).duplicate()
	var tr: String = d.throw_block()
	var g3 := 0
	while d.is_throwing() and g3 < 400:
		await physics_frame
		g3 += 1
	var landed := -1
	for item in pile.items:
		if pile.items[item]["block"] == top_b:
			landed = item
	var ly := pile.item_global_aabb(landed).position.y if landed >= 0 else -1.0
	check(tr == "thrown" and d.carried.size() == n_before - 1 and landed >= 0,
		"던지기: %s, 손 %d → %d, 떨어진 블록 #%d (바닥 높이 %.2f m, %d 프레임)" % [tr, n_before, d.carried.size(), landed, ly, g3])
	check(landed >= 0 and top_b.has("_vis") and BrickVisual.vis_of(pile.items[landed]["block"]) == top_vis,
		"색 일치: 손에 들었던 셰이더 입력 = 떨어진 블록 셰이더 입력")
	d.undo()
	check(d.carried.size() == n_before and not pile.items.has(landed), "던지기 되돌리기: 손 %d" % d.carried.size())

	# 5. 끝까지 해체 (탐욕 순서를 게임 동작으로 재생, 지지대 없음)
	var steps := 0
	var guard := 5000
	while not s.blocks.is_empty() and guard > 0:
		guard -= 1
		var cand := -1
		var top := -1
		for id in s.blocks:
			if d.can_pull(d.state_of(f, id)) and s.layer(id) > top:
				top = s.layer(id)
				cand = id
		if cand < 0:
			break
		if d.try_pull(f, cand) == "full":
			d.deposit(true)
			continue
		steps += 1
	check(s.blocks.is_empty() and d.deposited + d.carried.size() == f.blocks.size(),
		"게임 동작으로 끝까지 해체: 남은 %d개, 뽑기 %d번, 창고 %d + 손 %d = %d" % [s.blocks.size(), steps, d.deposited, d.carried.size(), f.blocks.size()])

	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
