extends SceneTree
## 사다리 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_ladder.gd
## 1. 벽을 보고 놓으면 벽 앞에 기대 선다, 다시 누르면 회수
## 2. W 로 오르면 맨 위 가로대 (발 2.1 m) 에서 멈춘다, 점프로 내린다
## 3. 부지 1 지붕 블록(층 19 이상)은 모두, 어딘가 바닥에 세운 사다리 맨 위에서 손(3 m)이 닿는다
## 4. 기댄 벽 블록을 모두 빼면 사다리가 바닥에 눕는다

var fails := 0
var main: Node3D


func _initialize() -> void:
	_run.call_deferred()


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func face(p: CharacterBody3D, target: Vector3) -> void:
	var v := target - (p.global_position + Vector3(0, 1.3, 0))
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())


func _run() -> void:
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	await physics_frame
	var p: CharacterBody3D = main.player
	var d: Node = main.dismantle
	var f: BrickField = main.fields["plot_1"]
	var s := f.structure
	var lad: Ladder = d.ladder

	# 건물 범위 (전역)
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for id in s.blocks:
		var b := f.block_global_aabb(id)
		lo = lo.min(b.position)
		hi = hi.max(b.end)
	var mid := (lo + hi) * 0.5

	# 1. 긴 벽 앞 (+z 쪽) 에 서서 벽을 본다. 창이 없는 칸을 찾는다
	var placed := ""
	for dx in [0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4]:
		p.velocity = Vector3.ZERO
		p.global_position = Vector3(mid.x + dx, 0.02, hi.z + 1.2)
		for i in 4:
			await physics_frame
		face(p, Vector3(mid.x + dx, 1.0, hi.z - 0.1))
		placed = d.toggle_ladder()
		if placed == "wall":
			break
		if placed != "no_target":
			d.toggle_ladder()
	var bk := -lad.global_basis.z
	var front_free := not f.point_in_structure(lad.global_position + bk * 0.05 + Vector3.UP * 1.0)
	var wall_behind := f.point_in_structure(lad.global_position + bk * (Ladder.WALL_GAP + 0.05) + Vector3.UP * 1.0)
	check(placed == "wall" and lad.placed and front_free and wall_behind and lad.global_position.y < 0.3,
		"벽에 기대 세움: %s, 사다리 자리 비어 있음 %s, 0.2 m 뒤 벽 %s, 바닥 높이 %.2f" % [placed, front_free, wall_behind, lad.global_position.y])
	check(lad.wall_present(), "기댄 벽 인식")

	# 2. 오르기
	p.global_position = lad.climb_point() + Vector3(0, 0.02, 0)
	for i in 6:
		await physics_frame
	check(p.ladder == lad, "사다리 앞 영역에 들어가면 붙는다")
	Input.action_press("move_forward")
	for i in 150:
		await physics_frame
	Input.action_release("move_forward")
	for i in 20:
		await physics_frame
	var feet := p.global_position.y - lad.global_position.y
	check(absf(feet - Ladder.TOP_STAND) < 0.05, "W 로 오르기: 발 높이 %.2f m (맨 위 %.1f m), 손을 떼도 매달림" % [feet, Ladder.TOP_STAND])
	Input.action_press("jump")
	await physics_frame
	Input.action_release("jump")
	for i in 120:
		await physics_frame
	check(p.global_position.y < 0.3 and p.ladder == null, "점프로 뛰어내림: 발 높이 %.2f (바닥 또는 블록 1단 위)" % p.global_position.y)

	# 회수 후 다시 놓기
	check(d.toggle_ladder() == "picked" and not lad.placed, "다시 누르면 회수")

	# 3. 지붕 손 닿기: 건물 안·밖 바닥 0.4 m 간격 후보에 사다리를 세웠을 때 눈 = 바닥 + 2.1 + 1.3
	var roof: Array[int] = []
	for id in s.blocks:
		if s.layer(id) >= 19:
			roof.append(id)
	var spots: Array[Vector3] = []
	var x := lo.x - 0.6
	while x <= hi.x + 0.6:
		var z := lo.z - 0.6
		while z <= hi.z + 0.6:
			# 서 있을 바닥: 그 자리 바닥 칸 위 (층 0 블록이 있으면 그 위)
			var floor_y := 0.0
			if f.point_in_structure(Vector3(x, 0.1, z)):
				floor_y = Bricks.GL
				if f.point_in_structure(Vector3(x, Bricks.GL + 0.1, z)):
					z += 0.4
					continue  # 벽 속
			spots.append(Vector3(x, floor_y, z))
			z += 0.4
		x += 0.4
	var unreachable := 0
	var worst := 0.0
	for id in roof:
		var c := f.block_global_aabb(id).get_center()
		var best := INF
		for sp in spots:
			best = minf(best, c.distance_to(sp + Vector3(0, Ladder.TOP_STAND + 1.3, 0)))
		worst = maxf(worst, best)
		if best > 3.0:
			unreachable += 1
	check(unreachable == 0, "지붕 %d블록 모두 사다리 위에서 닿음 (가장 먼 블록 %.2f m, 손 3 m)" % [roof.size(), worst])

	# 4. 기댄 벽을 모두 빼면 눕는다 (사다리 뒤 칸의 블록을 구조 판정 없이 강제로 뺌)
	p.global_position = Vector3(mid.x, 0.02, hi.z + 1.2)
	for i in 4:
		await physics_frame
	placed = ""
	for dx in [0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4]:
		p.global_position = Vector3(mid.x + dx, 0.02, hi.z + 1.2)
		face(p, Vector3(mid.x + dx, 1.0, hi.z - 0.1))
		placed = d.toggle_ladder()
		if placed == "wall":
			break
		if placed != "no_target":
			d.toggle_ladder()
	var back := -lad.global_basis.z
	var removed := 0
	var guard := 400
	while lad.wall_present() and guard > 0:
		guard -= 1
		var y := 0.1
		while y < Ladder.HEIGHT:
			var pt := lad.global_position + back * (Ladder.WALL_GAP + 0.1) + Vector3.UP * y
			var l := f.global_transform.affine_inverse() * pt
			var cell := Vector3i(int(floor(l.x / Bricks.GX)), int(floor(-l.z / Bricks.GX)), int(floor(l.y / Bricks.GL)))
			if s.occ.has(cell):
				var id: int = s.occ[cell]
				s.remove_block(id)
				f.hide_block(id)
				removed += 1
			y += Bricks.GL * 0.5
	for i in 30:
		await physics_frame
	check(lad.lying, "기댄 벽 블록 %d개를 빼자 사다리가 바닥에 누움" % removed)

	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
