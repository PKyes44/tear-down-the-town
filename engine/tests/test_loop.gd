extends SceneTree
## 부지 1 한 바퀴 (헤드리스):  godot --headless --path engine --script res://tests/test_loop.gd
## 폐허 → 전부 해체 (무너뜨리지 않는 순서) → 입고 → 물통·압착기 → 빈 터 → 표지판 A → 고스트 재건 → 완성 (+2 SP)
## 사람 손동작·대기 시간은 건너뛰고 (process), 규칙·데이터가 끝까지 막히지 않는지 본다. 묶음 수로 시간 추정도 출력.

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
	var sk: Node = root.get_node("Skills")
	var d: Node = main.dismantle
	var p: CharacterBody3D = main.player
	var ws: Node = main.workshop
	# 부지 고르기: TDT_PLOT=plot_2 godot --headless --script res://tests/test_loop.gd (기본 plot_1)
	var key := OS.get_environment("TDT_PLOT") if OS.get_environment("TDT_PLOT") != "" else "plot_1"
	print("부지 ", key)
	var f: BrickField = main.fields[key]
	var rb: Node = main.rebuilds[key]
	var total: int = rb.steps.size()
	check(rb.state == "ruin" and total == f.structure.blocks.size(), "시작: 폐허 %d블록, 설계안 A %d블록 (같은 구성)" % [f.structure.blocks.size(), total])
	check(not rb.choose("A"), "폐허일 때 표지판: 재건 못 고름 (빈 터가 먼저)")

	# 1. 무너뜨리지 않고 끝까지 해체 (높은 층·위험하지 않은 블록부터)
	var order: Dictionary = f.structure.duplicate_structure().safe_order()
	check(order["ok"], "해체 순서 존재 (%d단계)" % (order["order"] as Array).size())
	var got: Array = []
	for id in order["order"]:
		if f.structure.is_risky(id):
			check(false, "순서대로 뽑는데 위험 블록 %d" % id)
			break
		var b: Dictionary = f.structure.remove_block(id)
		f.hide_block(id)
		got.append(b)
	var sp_parts := 0
	for i in d.check_parts(f):
		sp_parts += int(f.parts[i].get("sp", 1))
	check(f.structure.blocks.is_empty() and got.size() == total, "전부 뜯음: %d개, 철거 부위 SP +%d" % [got.size(), sp_parts])
	await process_frame
	await process_frame
	check(rb.state == "empty", "빈 터 (③): 표지판이 재건 가능으로")
	var miss0: Dictionary = rb.missing()
	check(not miss0.is_empty(), "아직 창고 비어 있음: 표지판 빨강 (부족 %d종)" % miss0.size())

	# 2. 입고 → 물통·압착기 (묶음 수 셈)
	ws.receive(got)
	var n_wash: int = ws.wash_queue.size()
	var n_glue: int = ws.glue_queue.size()
	var tubs := 0
	var presses := 0
	while not ws.wash_queue.is_empty() or not ws.tub.is_empty():
		ws.process("wash")
		tubs += 1
	while not ws.glue_queue.is_empty():
		ws.process("glue")
		presses += 1
	check(ws.stock_total() == total, "창고 %d개 = 설계안 A (세척 %d개 → 물통 %d번, 접착 %d개 → 압착기 %d번)" % [ws.stock_total(), n_wash, tubs, n_glue, presses])
	check(rb.missing().is_empty(), "표지판 초록: 부족 0")

	# 3. 표지판 A → 재건
	check(rb.choose("A") and rb.state == "build", "표지판 A 선택 → 재건 시작 (⑤)")
	var f0: int = rb.frontier.size()
	var all_layer0 := true
	for id in rb.frontier:
		if rb.support.layer(id) != 0:
			all_layer0 = false
	check(f0 > 0 and all_layer0, "처음 고스트 = 바닥 단만 %d개" % f0)
	# 받침 없는 칸은 못 놓음
	var high := -1
	for b in rb.steps:
		if rb.support.layer(int(b["id"])) > 3:
			high = int(b["id"])
			break
	check(rb.place(high) == "unsupported", "받침 없는 높은 칸: 못 놓음")
	# 플레이어를 부지 밖으로 (놓을 칸과 겹치지 않게)
	p.global_position = Vector3(0, 0.05, 15)
	var sp0: int = sk.sp
	var guard := 0
	var max_frontier := f0
	while not rb.frontier.is_empty() and guard < total * 2:
		var id: int = rb.frontier.keys()[0]
		var r: String = rb.place(id)
		if r != "placed":
			check(false, "놓기 실패 %d: %s" % [id, r])
			break
		max_frontier = maxi(max_frontier, rb.frontier.size())
		guard += 1
	check(rb.placed.size() == total and rb.state == "done", "재건 %d/%d → 완성 (⑥)" % [rb.placed.size(), total])
	check(sk.sp == sp0 + 2 and sk.plots_done == 1, "완성 보상: +2 SP (%d → %d), 완성 부지 %d" % [sp0, sk.sp, sk.plots_done])
	check(ws.stock_total() == 0, "창고 다 씀: %d" % ws.stock_total())
	# 재건한 건물은 뽑기 대상 아님
	check(not rb.new_field.pullable, "재건 건물: 뽑기 조준 안 됨")

	# 4. 시간 추정 (스킬 없음, 사람 조작 기준 초안)
	var bal: Dictionary = d.bal
	var carry := 4
	var trips := ceili(float(total) / carry)
	# 작업장 입고함 ↔ 부지 표지판 수평 거리 (맵 실측), 걸음 4 m/s, 넣기·줍기 1.5 s
	var dist := Vector2(ws.global_position.x - rb._sign_root.global_position.x, ws.global_position.z - rb._sign_root.global_position.z).length()
	var walk := 2.0 * dist / 4.0 + 1.5
	print("작업장 ↔ 표지판 %.1f m" % dist)
	var t_pull := total * 0.6              # 조준·뽑기 블록당
	var t_carry := trips * walk
	var t_rest := tubs * (2.0 + 1.5) + presses * (2.5 + 1.5)  # 손동작 + 누르기 (대기는 운반과 겹침)
	var t_build := total * (float(bal.get("place_aim", 0.45)))
	print("시간 추정 (분): 뽑기 %.1f, 운반 %d왕복 %.1f, 손질 %.1f, 재건 %.1f, 합계 %.1f" % [t_pull / 60, trips, t_carry / 60, t_rest / 60, t_build / 60, (t_pull + t_carry + t_rest + t_build) / 60])
	print("고스트 최대 %d개 동시" % max_frontier)

	print("OK: 실패 0" if fails == 0 else "NG: 실패 %d" % fails)
	quit(1 if fails else 0)
