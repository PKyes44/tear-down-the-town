extends SceneTree
## 4c 작업장 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_workshop.gd
## 직접 운반(입고함 근처에서만 넣기), 상태별 분류, 물통 담가두기 + 문지르기/긁기, 압착기 나사 조이기 + 굳히기, 스킬, 선반 수량, 초기화 위치 제한

var fails := 0


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func _initialize() -> void:
	_run.call_deferred()


func face(p: CharacterBody3D, target: Vector3) -> void:
	var v: Vector3 = target - p.cam.global_position
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())


func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	main.town_path = "res://data/town_mvp.json"  # 고정 좌표 테스트 = 소형 맵
	root.add_child(main)
	await physics_frame
	await physics_frame
	var sk: Node = root.get_node("Skills")
	var d: Node = main.dismantle
	var p: CharacterBody3D = main.player
	var ws: Node = main.workshop
	var f: BrickField = main.fields["plot_1"]

	# 1. 블록 4개 뜯기 (상태 섞이게)
	var got: Array = []
	var want := {"ok": 1, "dirty": 2, "cracked": 1}
	for id in f.structure.blocks.keys():
		var c: String = f.blocks[id].get("condition", "ok")
		if want.get(c, 0) > 0 and d.state_of(f, id) == "free" and d.try_pull(f, id) == "pulled":
			want[c] -= 1
			got.append(c)
		if got.size() == 4:
			break
	check(d.carried.size() == 4, "뜯기: 손 4개 %s" % str(got))

	# 2. 부지에서는 못 넣음 (직접 날라야 함)
	p.global_position = f.global_position + Vector3(4, 0.05, 1)
	await physics_frame
	check(d.deposit() == 0 and d.carried.size() == 4, "부지 옆에서 G: 못 넣음 (입고함까지 가야 함)")
	var dist := p.global_position.distance_to(ws.to_global(Vector3(-2.1, 0, -1.7)))

	# 3. 입고함 앞으로 가서 조준 + 클릭
	p.global_position = ws.to_global(Vector3(-2.1, 0.06, -0.6))
	for i in 3:
		await physics_frame
	face(p, ws.to_global(Vector3(-2.1, 0.5, -1.7)))
	p.update_aim()
	await process_frame
	await process_frame
	check(ws.aim == "intake" and ws.can_deposit(), "입고함 조준 (부지에서 입고함까지 %.1f m)" % dist)
	var n: int = d.deposit()
	check(n == 4 and d.carried.is_empty() and ws.wash_queue.size() == 2 and ws.glue_queue.size() == 1 and ws.stock_total() == 1,
		"입고함에 4개: 멀쩡 → 선반 %d, 세척 대기 %d, 접착 대기 %d" % [ws.stock_total(), ws.wash_queue.size(), ws.glue_queue.size()])

	# 4. 세척 = 물통에 담가두기 (기본 8개, 20초) → 다 불면 문지르기/긁기 손동작으로 꺼냄
	check(ws.wash_batch() == 8 and ws.glue_batch() == 4 and is_equal_approx(ws.hold_time("wash"), 20.0) and is_equal_approx(ws.hold_time("glue"), 30.0),
		"기본: 물통 8개·20초, 압착기 4개·30초")
	check(ws.click_station("wash") == "load" and ws.tub.size() == 2 and ws.wash_queue.is_empty() and is_equal_approx(ws.tub_t, 20.0),
		"물통 누르기: 세척 대기 2개를 담금 (20초)")
	check(ws.click_station("wash") == "wait" and not ws.tub_ready(), "불리는 중에 누르기: 기다림")
	ws.tub_t = 0.05
	for i in 6:
		await process_frame
	check(ws.tub_ready(), "시간이 지나면 다 불음 (해체하러 가 있어도 흐름)")
	check(ws.click_station("wash") == "gesture" and ws.gesture in ["scrub", "scrape"], "다 불은 물통 누르기: 손동작 시작 (%s)" % ws.gesture)
	ws._test_hold = "wash"
	await process_frame
	check(p.look_locked, "손동작 중 시점 고정")
	var gk: String = ws.gesture
	if gk == "scrub":
		for i in 24:
			ws.feed_motion(Vector2(110.0 if i % 2 == 0 else -110.0, 0))
	else:
		for i in 3:
			ws.feed_motion(Vector2(0, 150))
			ws.feed_motion(Vector2(0, 150))
			ws.feed_motion(Vector2(0, -30))
	ws._test_hold = ""
	await process_frame
	check(ws.gesture == "" and ws.tub.is_empty() and ws.stock_total() == 3 and not p.look_locked,
		"%s 끝: 물통 2개 → 선반 %d, 시점 다시 풀림" % [gk, ws.stock_total()])
	ws._start_gesture("scrub")
	for i in 10:
		ws.feed_motion(Vector2(400.0, 0))  # 한 방향으로만 밀면 문지르기가 아님
	check(ws.hold < 0.3, "한 방향으로만 밀기: 문지르기 진행 %.2f (방향을 바꿔야 함)" % ws.hold)
	ws.gesture = ""
	ws.hold = 0.0

	# 5. 스킬: 일괄 세척 2레벨 → 물통 32개
	sk.add_sp(10)
	sk.buy("r_batch_wash")
	sk.buy("r_batch_wash")
	var dq: Array = []
	for i in 40:
		dq.append({"type": "1x2", "color": "red", "condition": "dirty"})
	ws.wash_queue = dq
	var done: int = ws.process("wash")
	check(ws.wash_batch() == 24 and done == 24 and ws.tub.size() == 16, "일괄 세척 2레벨: 한 번에 %d개, 남은 16개는 바로 다음 묶음으로 담김" % done)
	ws.tub.clear()
	ws.wash_queue.clear()
	sk.buy("r_batch_glue")
	sk.buy("r_fast_bench")
	check(ws.glue_batch() == 8 and is_equal_approx(ws.hold_time("glue"), 25.5) and is_equal_approx(ws.effective_t_glue(), 27.5 / 8.0),
		"일괄 접착 8개 + 손질 숙련 0.85배: 굳는 시간 %.1f s, 블록당 %.3f s (붕괴 손상 공식 입력)" % [ws.hold_time("glue"), ws.effective_t_glue()])

	# 6. 접착 = 압착기: 나사 조이기(원 2바퀴) → 굳히기 → 꺼냄 (glued)
	check(ws.click_station("glue") == "gesture" and ws.press_state == "load" and ws.gesture == "screw", "압착기 누르기: 금 간 블록 올리고 나사 조이기")
	for i in 50:
		var a := i * 0.3
		ws.feed_motion(Vector2(cos(a), sin(a)) * 60.0)
	check(ws.press_state == "pressing" and is_equal_approx(ws.press_t, 25.5), "원 2바퀴: 굳히기 시작 (%.1f s)" % ws.press_t)
	ws.press_t = 0.01
	for i in 4:
		await process_frame
	check(ws.press_state == "ready" and ws.click_station("glue") == "collect" and ws.press.is_empty(), "다 굳은 뒤 누르기: 꺼냄")
	var g: int = ws.stock_total()
	check(g == 28, "접착: 선반 %d" % g)
	check(ws.inventory.get("1x2:red", 0) >= 24, "선반 수량: 1x2:red %d" % ws.inventory.get("1x2:red", 0))

	# 7. 초기화는 작업장 안에서만
	await process_frame
	check(sk.reset_allowed, "작업장 안: 초기화 가능")
	p.global_position = f.global_position + Vector3(4, 0.05, 1)
	await process_frame
	check(not sk.reset_allowed, "작업장 밖: 초기화 막힘")
	var spent: int = sk.spent()
	main.skill_tree._on_reset()
	check(sk.spent() == spent and spent > 0, "밖에서 초기화 버튼: 아무 일 없음")

	# 8. 통제 붕괴 손상 공식이 작업장 실제 접착 시간을 씀
	var dmg: Dictionary = d.collapse_damage(40)
	check(dmg["cracked"] > 0, "붕괴 손상 (40개): 금 %d (t_접착 %.3f s)" % [dmg["cracked"], ws.effective_t_glue()])

	# 9. 현장 수거함 (운반 2단계 스킬, 2026-12-17 사용자 OK)
	sk.reset()
	check(ws.place_bin() == "locked" and ws.bin == null, "스킬 없음: 수거함 못 놓음")
	sk.add_sp(10)
	sk.buy("c_big_hands")
	var bought: bool = sk.buy("c_field_bin")
	check(bought and ws.bin_level() == 1 and ws.bin_cap() == 24 and is_equal_approx(ws.bin_interval(), 30.0), "현장 수거함 Lv1: 24개 · 30초")
	p.global_position = f.global_position + Vector3(4, 0.05, 6)
	await physics_frame
	check(ws.place_bin() == "placed" and ws.bin != null and p.global_position.distance_to(ws.bin.global_position) < 1.6,
		"B: 플레이어 앞에 수거함 (거리 %.2f m)" % p.global_position.distance_to(ws.bin.global_position))
	var took := 0
	for id in f.structure.blocks.keys():
		if took == 4:
			break
		if d.state_of(f, id) == "free" and d.try_pull(f, id) == "pulled":
			took += 1
	p.global_position = f.global_position + Vector3(4, 0.05, 6)
	await physics_frame
	var rec0: int = ws.received
	var nb: int = d.deposit()
	check(nb == 4 and ws.bin_items.size() == 4 and ws.received == rec0, "수거함에 넣기: 4개 담김, 아직 작업장으로 안 감")
	ws.bin_timer = 29.95
	for i in 10:
		await process_frame
	check(ws.bin_items.is_empty() and ws.received == rec0 + 4 and ws.bin_sent == 4, "30초 지나면 작업장 입고함으로 (받은 수 %d)" % (ws.received - rec0))
	var fake: Array = []
	for i in 24:
		fake.append({"type": "1x1", "color": "white", "condition": "dirty"})
	ws.bin_receive(fake)
	check(ws.bin_items.is_empty() and ws.bin_sent == 28, "24개 다 차면 바로 보냄")
	sk.buy("c_field_bin")
	check(ws.bin_cap() == 48 and is_equal_approx(ws.bin_interval(), 15.0), "Lv2: 48개 · 15초")
	ws.bin_receive([{"type": "1x1", "color": "white", "condition": "ok"}, {"type": "1x1", "color": "white", "condition": "ok"}])
	var rec1: int = ws.received
	sk.reset()
	check(ws.bin == null and ws.received == rec1 + 2, "스킬 초기화: 수거함 걷고 안의 2개는 작업장으로 (블록은 사라지지 않음)")

	print("OK: 실패 0" if fails == 0 else "NG: 실패 %d" % fails)
	quit(1 if fails else 0)
