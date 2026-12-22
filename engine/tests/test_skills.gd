extends SceneTree
## 스킬 트리 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_skills.gd
## SP 로 사기, 비용, 선행 조건, 준비 중 노드, 효과 적용, 무료 초기화, Tab 열기/닫기(일시정지)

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
	var tree: CanvasLayer = main.skill_tree
	check(sk.sp == 0, "시작 SP 0 (SP 는 철거 부위를 다 뜯어서 받음)")
	sk.add_sp(42)  # 시험용 (F6 과 같음)
	var sp0: int = sk.sp

	# 1. 시작 상태
	check(sk.levels.is_empty() and sp0 >= 42 and d.carry_max == 4 and not sk.collapse and not sk.double_jump,
		"시작: 배운 스킬 없음, SP %d (살 수 있는 노드 전부 = 42), 들기 %d" % [sp0, d.carry_max])
	var buyable := 0
	var pending := 0
	for n in sk.nodes:
		if n.has("pending"):
			pending += 1
		else:
			buyable += sk.max_level(n["id"]) * sk.cost(n["id"])
	check(sk.nodes.size() == 24 and pending == 8 and buyable == 42,
		"트리: 노드 %d개 (5갈래 × 3단 + 최종 3), 준비 중 %d개, 살 수 있는 비용 합 %d SP" % [sk.nodes.size(), pending, buyable])

	# 2. 사기 + 효과
	check(sk.can_buy("c_armful") == "prereq", "한 아름(3단): 큰 손을 안 찍으면 잠김 (%s)" % sk.can_buy("c_armful"))
	check(sk.buy("c_big_hands") and sk.sp == sp0 - 1 and d.carry_max == 5 and sk.level("c_big_hands") == 1,
		"큰 손 1레벨: SP -1, 들기 4 → %d" % d.carry_max)
	sk.buy("c_big_hands")
	check(d.carry_max == 6 and sk.can_buy("c_big_hands") == "max", "큰 손 2레벨: 들기 %d, 최대 레벨" % d.carry_max)
	check(sk.can_buy("c_armful") == "prereq", "한 아름(3단): 2단(현장 수거함)을 먼저 (%s)" % sk.can_buy("c_armful"))
	check(sk.buy("c_field_bin") and sk.can_buy("c_armful") == "ok", "현장 수거함(2단) 배우면 한 아름 열림")
	check(sk.can_buy("c_auto_sort") == "pending" and not sk.buy("c_auto_sort"), "자동 분류(3단, 내용 미정): 준비 중이라 못 삼")
	check(sk.can_buy("d_collapse") == "prereq", "통제 붕괴(2단): 해체 1단을 먼저 (%s)" % sk.can_buy("d_collapse"))
	sk.buy("d_long_arm")
	check(d.reach_normal == 3.5 and p.reach == 3.5, "긴 팔: 손 닿는 거리 3.0 → %.1f m" % p.reach)
	check(sk.buy("d_collapse") and sk.collapse, "통제 붕괴 배움 (2 SP)")
	sk.buy("d_big_collapse")
	check(is_equal_approx(sk.stat("collapse_radius", 1.5), 2.0), "큰 붕괴: 반경 1.5 → %.1f m" % sk.stat("collapse_radius", 1.5))
	sk.buy("d_fast_hands")
	check(is_equal_approx(d.pull_repeat, 0.10), "빠른 손: 연속 뽑기 간격 0.12 → %.2f 초" % d.pull_repeat)
	sk.buy("u_fast_walk")
	sk.buy("u_fast_ladder")
	sk.buy("u_double_jump")
	sk.buy("u_triple_jump")
	check(is_equal_approx(p.walk_speed, 4.3) and p.climb_speed == 2.6 and sk.double_jump and sk.air_jumps == 2,
		"편의: 걸음 %.1f m/s, 사다리 %.1f m/s, 더블점프 %s, 공중 점프 %d번" % [p.walk_speed, p.climb_speed, sk.double_jump, sk.air_jumps])
	sk.buy("c_far_throw")
	check(d.throw_speed == 10.0, "멀리 던지기: 6 → %.0f m/s" % d.throw_speed)

	# 3. SP 부족
	var spent: int = sk.spent()
	check(sk.sp == sp0 - spent and spent > 0, "남은 SP = 시작 %d − 쓴 %d = %d" % [sp0, spent, sk.sp])
	sk.sp = 0
	check(sk.can_buy("c_armful") == "sp" and not sk.buy("c_armful"), "SP 0 이면 못 삼")
	sk.sp = sp0 - spent

	# 4. 초기화: 무료, 전부 돌려받고 효과도 원래대로
	d.set_collapse_mode(true)
	sk.reset()
	check(sk.sp == sp0 and sk.levels.is_empty() and d.carry_max == 4 and p.reach == 3.0 and p.walk_speed == 4.0 \
		and not sk.collapse and not d.collapse_mode and d.pull_repeat == 0.12,
		"초기화: SP %d 전부 돌려받음, 들기 %d, 손 %.1f m, 걸음 %.1f, 붕괴 모드 꺼짐" % [sk.sp, d.carry_max, p.reach, p.walk_speed])

	# 5. 들고 있을 때 초기화로 한도가 줄어도 든 블록은 그대로 (더 못 들 뿐)
	sk.buy("c_big_hands")
	sk.buy("c_big_hands")
	var f: BrickField = main.fields["plot_1"]
	var got := 0
	for id in f.structure.blocks.keys():
		if got >= 6:
			break
		if d.state_of(f, id) == "free" and d.try_pull(f, id) == "pulled":
			got += 1
	sk.reset()
	var free_id := -1
	for id in f.structure.blocks.keys():
		if d.state_of(f, id) == "free":
			free_id = id
			break
	check(d.carried.size() == 6 and d.is_full() and d.try_pull(f, free_id) == "full",
		"들고 있는 6개는 그대로, 한도 %d 라 더 못 듦 (든 %d)" % [d.carry_max, d.carried.size()])

	# 6. 스킬창 열기 / 닫기: 게임 멈춤
	p.global_position = main.workshop.global_position + Vector3(0, 0.1, 0.5)  # 초기화는 작업장 안에서만
	await physics_frame
	await process_frame
	var ev := InputEventAction.new()
	ev.action = "skill_tree"
	ev.pressed = true
	Input.parse_input_event(ev)
	await process_frame
	await process_frame
	check(tree.is_open and paused and tree.root.visible, "Tab: 스킬창 열림, 게임 멈춤")
	var card: Button = tree.cards["u_fast_walk"]
	card.pressed.emit()
	check(sk.level("u_fast_walk") == 1, "카드 누르기 = 1레벨 사기")
	tree.reset_btn.pressed.emit()
	check(sk.level("u_fast_walk") == 0 and sk.sp == sp0, "초기화 버튼")
	var ev2 := InputEventAction.new()
	ev2.action = "skill_tree"
	ev2.pressed = true
	Input.parse_input_event(ev2)
	await process_frame
	await process_frame
	check(not tree.is_open and not paused, "Tab 다시: 닫힘, 게임 재개")

	# 7. F6: 시험용 SP +5
	sk.add_sp(5)
	check(sk.sp == sp0 + 5 and sk.earned == sp0 + 5, "시험용 SP +5 → %d" % sk.sp)

	print("OK: 실패 0" if fails == 0 else "NG: 실패 %d" % fails)
	quit(1 if fails else 0)
