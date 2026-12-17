extends SceneTree
## 철거 부위 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_parts.gd
## 부위 나눔, 부위 정보(남은 수·위험·구성), 부위를 다 뜯으면 SP 1번, 경고 신호, 스킬창 화면 맞춤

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
	var f: BrickField = main.fields["plot_1"]
	var s := f.structure

	# 1. 부위: 모든 블록이 정확히 한 부위에
	var seen := {}
	var dup := 0
	for i in f.parts.size():
		for id in f.parts[i]["blocks"]:
			if seen.has(int(id)):
				dup += 1
			seen[int(id)] = true
	check(f.parts.size() >= 8 and seen.size() == s.blocks.size() and dup == 0,
		"부위 %d개, 블록 %d개 전부 한 부위씩 (중복 %d)" % [f.parts.size(), seen.size(), dup])
	var names := f.parts.map(func(p): return "%s %d" % [p["name"], (p["blocks"] as Array).size()])
	print("      ", ", ".join(names))

	# 2. 부위 정보
	var pi := 0  # 지붕 왼쪽
	var inf := f.part_info(pi)
	var comp_sum := 0
	for c in inf["comp"]:
		comp_sum += int(c[1])
	check(inf["remaining"] == inf["total"] and comp_sum == inf["total"] and inf["free"] + inf["risky"] == inf["remaining"],
		"%s: 남은 %d/%d, 뺄 수 있음 %d + 위험 %d, 구성 %d종 합 %d" % [inf["name"], inf["remaining"], inf["total"], inf["free"], inf["risky"], (inf["comp"] as Array).size(), comp_sum])

	# 3. 부위 하나를 게임 동작으로 다 뜯으면 SP +1 (한 번만)
	d.carry_max = 100000
	var sp_before: int = sk.sp
	var got := []
	d.part_completed.connect(func(ff, i, sp): got.append([i, sp]))
	var guard := 0
	while not f.part_remaining(pi).is_empty() and guard < 3000:
		guard += 1
		var pulled := false
		for id in f.part_remaining(pi):
			if d.state_of(f, id) == "free":
				d.try_pull(f, id)
				pulled = true
				break
		if not pulled:
			# 부위 안이 모두 잠김 → 먼저 뺄 블록(다른 부위일 수 있음)부터
			var rid: int = f.part_remaining(pi)[0]
			for h in s.hint_for_risky(rid):
				if d.state_of(f, h) == "free":
					d.try_pull(f, h)
					break
	check(f.part_remaining(pi).is_empty() and got.size() >= 1 and got[0][0] == pi and sk.sp >= sp_before + 1 and f.parts[pi]["awarded"],
		"%s 다 뜯음: SP %d → %d, 완료 신호 %s (%d번 반복)" % [f.parts[pi]["name"], sp_before, sk.sp, str(got), guard])
	var sp_after: int = sk.sp
	d.undo()
	d.check_parts(f)
	check(sk.sp == sp_after, "되돌리기로 블록이 돌아와도 SP 는 그대로, 다시 뜯어도 또 주지 않음")
	await process_frame
	var ph: CanvasLayer = main.part_hud
	check(ph._toast_t > 0.0 and ph._toast.contains(f.parts[pi]["name"]), "완료 알림: \"%s\"" % ph._toast)

	# 4. 위험 블록을 누르면 경고 신호
	var warned := []
	d.warn.connect(func(k): warned.append(k))
	for id in s.blocks:
		if d.state_of(f, id) == "risky":
			d.try_pull(f, id)
			break
	await process_frame
	check(warned == ["risky"] and ph._warn_t > 0.0, "위험 블록 누름 → 화면 아래 경고 %s" % str(warned))

	# 5. 스킬창: 어떤 화면 크기든 판 전체가 화면 안
	var tree: CanvasLayer = main.skill_tree
	var all_ok := true
	var report := []
	for sz in [Vector2i(1280, 800), Vector2i(1920, 1080), Vector2i(1024, 768), Vector2i(2560, 1080), Vector2i(800, 1280)]:
		root.size = sz
		await process_frame
		tree._fit()
		var r := Rect2(tree.board.position, tree.DESIGN * tree.board.scale)
		var inside := Rect2(Vector2.ZERO, Vector2(sz)).grow(1).encloses(r)
		var fill := maxf(r.size.x / sz.x, r.size.y / sz.y)
		all_ok = all_ok and inside and fill > 0.99
		report.append("%dx%d→%.2f배" % [sz.x, sz.y, tree.board.scale.x])
	check(all_ok, "스킬창 화면 맞춤 (전부 화면 안, 한 방향 꽉 참): " + ", ".join(report))
	root.size = Vector2i(1280, 800)

	print("OK: 실패 0" if fails == 0 else "NG: 실패 %d" % fails)
	quit(1 if fails else 0)
