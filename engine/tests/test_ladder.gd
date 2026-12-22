extends SceneTree
## 사다리 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_ladder.gd
## 1. 벽을 보고 놓으면 벽 앞에 기대 선다, 다시 누르면 회수
## 2. 벽에 기대면 벽 꼭대기까지 늘어난다. 오르다 손을 떼면 매달리고, 맨 위에서 W 를 계속 누르면 벽 위로 올라탄다.
##    점프로 내린다
## 3. 부지 1 지붕 블록(층 19 이상)은 모두, 어딘가 바닥에 세운(또는 벽에 기댄) 사다리 맨 위에서 손(3 m)이 닿는다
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
	main.town_path = "res://data/town_mvp.json"  # 고정 좌표 테스트 = 소형 맵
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

	# 1. 긴 벽 앞 (+x 쪽, 처마 높이) 에 서서 벽을 본다. 창이 없는 칸을 찾는다
	var placed := ""
	for dz in [0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4]:
		p.velocity = Vector3.ZERO
		p.global_position = Vector3(hi.x + 1.2, 0.02, mid.z + dz)
		for i in 4:
			await physics_frame
		face(p, Vector3(hi.x - 0.1, 1.0, mid.z + dz))
		placed = d.toggle_ladder()
		if placed == "wall":
			break
		if placed != "no_target":
			d.toggle_ladder()
	var bk := -lad.global_basis.z
	var front_free := not f.point_in_structure(lad.global_position + bk * 0.05 + Vector3.UP * 1.0)
	var wall_behind := f.point_in_structure(lad.global_position + bk * (Ladder.WALL_GAP + 0.05) + Vector3.UP * 0.6)
	check(placed == "wall" and lad.placed and front_free and wall_behind and lad.global_position.y < 0.5,
		"벽에 기대 세움: %s, 사다리 자리 비어 있음 %s, 0.2 m 뒤 벽 %s, 바닥 높이 %.2f" % [placed, front_free, wall_behind, lad.global_position.y])
	check(lad.wall_present(), "기댄 벽 인식")

	# 2. 오르기
	var expect_h := clampf(lad.wall_top - lad.global_position.y + Ladder.RAIL_ABOVE, Ladder.HEIGHT, Ladder.MAX_HEIGHT)
	check(absf(lad.height - expect_h) < 0.01 and lad.wall_top > 2.4,
		"벽 꼭대기까지 늘어남: 벽 꼭대기 %.2f m, 사다리 %.2f m, 맨 위 발 %.2f m" % [lad.wall_top, lad.height, lad.top_stand])
	p.global_position = lad.climb_point() + Vector3(0, 0.02, 0)
	for i in 6:
		await physics_frame
	check(p.ladder == lad, "사다리 앞 영역에 들어가면 붙는다")
	Input.action_press("move_forward")
	for i in 60:
		await physics_frame
	Input.action_release("move_forward")
	var y_mid := p.global_position.y
	for i in 30:
		await physics_frame
	check(y_mid > 1.0 and absf(p.global_position.y - y_mid) < 0.02 and p.ladder == lad, "오르다 손을 떼면 매달림: 발 %.2f m" % p.global_position.y)
	Input.action_press("move_forward")
	var g := 0
	while p.ladder != null and g < 600:
		await physics_frame
		g += 1
	for i in 60:
		await physics_frame
	Input.action_release("move_forward")
	for i in 30:
		await physics_frame
	var on_top := p.global_position.y >= lad.wall_top - 0.3 and p.is_on_floor()
	check(on_top, "맨 위에서 W 계속: 벽 위로 올라탐, 발 %.2f m (벽 꼭대기 %.2f m), 바닥 위 %s" % [p.global_position.y, lad.wall_top, p.is_on_floor()])

	# 점프로 내리기: 다시 사다리 중간에 붙어서 점프
	p.global_position = lad.climb_point() + Vector3(0, 1.2, 0)
	for i in 6:
		await physics_frame
	Input.action_press("jump")
	await physics_frame
	Input.action_release("jump")
	for i in 120:
		await physics_frame
	check(p.global_position.y < 1.0 and p.ladder == null and p.is_on_floor(), "점프로 뛰어내림: 발 높이 %.2f (바닥 또는 바닥 블록 위)" % p.global_position.y)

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
	# 눈 높이 후보: 홀로 세운 사다리 (발 2.1 m) + 벽에 기댄 사다리 (발 = 벽 꼭대기 - 0.1, 최대 6 m 사다리)
	# 2026-12-22 새 마구간(벽 17단 3.9 m, 지붕 꼭대기 31단 7 m)은 홀로 세운 사다리만으로는 안 닿아 기댄 사다리를 센다
	var eyes: Array[Vector3] = []
	for sp in spots:
		eyes.append(sp + Vector3(0, Ladder.TOP_STAND + 1.3, 0))
		for dir in [Vector3(0.4, 0, 0), Vector3(-0.4, 0, 0), Vector3(0, 0, 0.4), Vector3(0, 0, -0.4)]:
			var q: Vector3 = sp + dir
			if f.point_in_structure(Vector3(q.x, 0.1, q.z)) and not f.point_in_structure(Vector3(sp.x, 0.1, sp.z)):
				var top := 0.0
				var y := 0.1
				while y < Ladder.MAX_HEIGHT and f.point_in_structure(Vector3(q.x, y, q.z)):
					top = y
					y += Bricks.GL
				top = minf(top + Bricks.GL * 0.5, Ladder.MAX_HEIGHT - Ladder.RAIL_ABOVE)
				if top > Ladder.TOP_STAND + 0.1:
					eyes.append(Vector3(sp.x, top - 0.1 + 1.3, sp.z))
	var unreachable := 0
	var worst := 0.0
	for id in roof:
		var c := f.block_global_aabb(id).get_center()
		var best := INF
		for e in eyes:
			best = minf(best, c.distance_to(e))
		worst = maxf(worst, best)
		if best > 3.0:
			unreachable += 1
	check(unreachable == 0, "지붕 %d블록 모두 사다리(홀로·기댄) 위에서 닿음 (가장 먼 블록 %.2f m, 손 3 m)" % [roof.size(), worst])

	# 4. 기댄 벽을 모두 빼면 눕는다 (사다리 뒤 칸의 블록을 구조 판정 없이 강제로 뺌)
	placed = ""
	for dx in [0.0, 0.8, -0.8, 1.6, -1.6, 2.4, -2.4]:
		p.global_position = Vector3(mid.x + dx, 0.02, hi.z + 1.2)
		for i in 3:
			await physics_frame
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
		while y < lad.height:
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
