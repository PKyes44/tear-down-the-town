extends SceneTree
## 통제 붕괴 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_collapse.gd
## 1. 붕괴 모드 켜면 손 닿는 거리 6 m, 조준만 해도 미리보기 (덩어리 = 빨강 흔들림, 물리 상한 이하)
## 2. 손상 수 = CLAUDE.md 2장 공식
## 3. 길게 누르면 무너지고, 멈춘 뒤 모두 바닥 더미로 (남은 건물과 겹치지 않음, 높이 낮음), 구조 안정
## 4. 떨어진 블록 줍기 + 되돌리기, 붕괴 되돌리기
## 5. 층 18 붕괴를 반복하면 부지 1 지붕(층 19 이상)이 모두 내려온다

var fails := 0
var main: Node3D


func _initialize() -> void:
	_run.call_deferred()


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func _collapse_and_wait(d: Node, f: BrickField, id: int) -> bool:
	d.aim_field = f
	d.aim_id = id
	d.aim_pile = null
	d.aim_item = -1
	d.refresh_aim()
	if not d.preview.get("ok", false):
		return false
	d._test_hold = true
	var g := 0
	while not d.is_falling() and g < 300:
		await physics_frame
		g += 1
	d._test_hold = false
	g = 0
	while d.is_falling() and g < 600:
		await physics_frame
		g += 1
	return not d.is_falling()


func _best_roof_target(d: Node, f: BrickField) -> int:
	var s := f.structure
	var best := -1
	var best_n := 0
	for id in s.blocks:
		if s.layer(id) != 18:
			continue
		var n := 0
		for b in d.collapse_chunk(f, id):
			if s.layer(b) >= 19:
				n += 1
		if n > best_n:
			best_n = n
			best = id
	if best < 0:  # 층 18 이 없으면 지붕 블록 아무거나
		for id in s.blocks:
			if s.layer(id) >= 19:
				return id
	return best


func _embedded(f: BrickField, pile: DebrisPile, item: int) -> bool:
	## 떨어진 블록이 남은 건물 안에 박혔는가: 블록 상자를 2 cm 줄인 꼭짓점·중심이 건물 칸 안에 있는지
	var e: Dictionary = pile.items[item]
	var box := BrickMeshes.get_mesh(e["block"]["type"]).get_aabb().grow(-0.02)
	var xf: Transform3D = e["xf"]
	if f.point_in_structure(xf * box.get_center()):
		return true
	for i in 8:
		if f.point_in_structure(xf * box.get_endpoint(i)):
			return true
	return false


func _roof_left(s: BrickStructure) -> int:
	var n := 0
	for id in s.blocks:
		if s.layer(id) >= 19:
			n += 1
	return n


func _run() -> void:
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	main.player.set_physics_process(false)
	await physics_frame
	var d: Node = main.dismantle
	root.get_node("Skills").collapse = true  # 스킬 해금 상태로 시험
	var f: BrickField = main.fields["plot_1"]
	var s := f.structure
	var pile: DebrisPile = main.debris

	# 1
	d.set_collapse_mode(true)
	check(d.collapse_mode and is_equal_approx(main.player.reach, 6.0), "붕괴 모드: 손 닿는 거리 %.1f m" % main.player.reach)
	var target := _best_roof_target(d, f)
	d.aim_field = f
	d.aim_id = target
	d.refresh_aim()
	var ids: Array = d.preview.get("ids", [])
	var pred: Array = main.overlay.ids_in("predict")
	pred.sort()
	var ids_sorted := ids.duplicate()
	ids_sorted.sort()
	check(d.aim_state == "collapse" and d.preview["ok"] and str(pred) == str(ids_sorted) and ids.size() <= 80,
		"조준만 해도 미리보기: #%d(층 %d) 덩어리 %d개 = 빨강 %d개 (상한 80)" % [target, s.layer(target), ids.size(), pred.size()])
	check(main.player.reach == 6.0 and not s.blocks.is_empty(), "누르기 전에는 아무것도 안 바뀜 (블록 %d개)" % s.blocks.size())

	# 2
	var bal: Dictionary = d.bal
	var n := ids.size()
	var need := maxf(0.0, 1.2 * n * bal["t_dismantle"] - (bal["t_collapse_hold"] + n * bal["t_pickup_debris"]))
	var eb := mini(n, int(floor(need * 0.25 / bal["t_broken_restore"])))
	var ec := mini(n - eb, int(floor(need * 0.75 / bal["t_glue"])))
	check(d.preview["cracked"] == ec and d.preview["broken"] == eb,
		"손상 공식: %d개 → 금 %d, 파손 %d, 추가 %.1f초" % [n, d.preview["cracked"], d.preview["broken"], d.preview["extra_s"]])

	# 3
	var before := s.blocks.size()
	var top_y := 0.0
	for id in ids:
		top_y = maxf(top_y, f.block_global_aabb(id).end.y)
	var ok := await _collapse_and_wait(d, f, target)
	var max_y := 0.0
	var inside := 0
	for item in pile.items:
		var box := pile.item_global_aabb(item)
		max_y = maxf(max_y, box.position.y)
		if _embedded(f, pile, item):
			inside += 1
	check(ok and s.blocks.size() == before - n and pile.items.size() == n and s.is_stable(),
		"붕괴 실행: 구조 %d → %d, 더미 %d개, 구조 안정 %s" % [before, s.blocks.size(), pile.items.size(), s.is_stable()])
	check(max_y < 0.6 and inside == 0, "바닥까지 떨어짐: 더미 바닥 최고 %.2f m (원래 꼭대기 %.2f m), 건물과 겹침 %d개" % [max_y, top_y, inside])
	var cracked := 0
	for item in pile.items:
		if pile.items[item]["block"].get("condition") == "cracked":
			cracked += 1
	check(cracked >= d.collapse_damage(n)["cracked"], "금 간 블록 %d개 (원래 금 간 것 포함, 공식 금 %d + 파손 %d 는 MVP 에서 모두 금 감)" % [cracked, d.collapse_damage(n)["cracked"], d.collapse_damage(n)["broken"]])

	# 4
	var item0: int = pile.items.keys()[0]
	d.aim_pile = pile
	d.aim_item = item0
	d.aim_field = null
	d.aim_id = -1
	d.refresh_aim()
	var r: String = d.pick_debris(pile, item0)
	check(r == "picked" and d.carried.size() == 1 and pile.items.size() == n - 1, "떨어진 블록 줍기: %s, 손 %d" % [r, d.carried.size()])
	d.undo()
	check(pile.items.size() == n and d.carried.is_empty(), "줍기 되돌리기")
	d.undo()
	check(s.blocks.size() == before and pile.items.is_empty() and s.is_stable(), "붕괴 되돌리기: 구조 %d개, 더미 %d개" % [s.blocks.size(), pile.items.size()])

	# 5
	var rounds := 0
	var t0 := Time.get_ticks_msec()
	while _roof_left(s) > 0 and rounds < 12:
		var t := _best_roof_target(d, f)
		if not await _collapse_and_wait(d, f, t):
			break
		rounds += 1
	var inside2 := 0
	var high := 0
	for item in pile.items:
		var box := pile.item_global_aabb(item)
		if _embedded(f, pile, item):
			inside2 += 1
		if box.position.y > 0.6:
			high += 1
	check(_roof_left(s) == 0 and s.is_stable() and inside2 == 0 and high == 0,
		"지붕 내리기: %d번 붕괴, 남은 지붕 %d, 더미 %d개 (건물과 겹침 %d, 0.6 m 위 %d), %d ms" % [rounds, _roof_left(s), pile.items.size(), inside2, high, Time.get_ticks_msec() - t0])

	d.set_collapse_mode(false)
	check(is_equal_approx(main.player.reach, 3.0), "붕괴 모드 끔: 손 닿는 거리 3 m")
	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
