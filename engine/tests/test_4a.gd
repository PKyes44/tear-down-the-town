extends SceneTree
## 4a 검증 (헤드리스):  godot --headless --path engine --script res://tests/test_4a.gd
## 1. 필드별 블록 수와 종류별 인스턴스 수 = JSON
## 2. 모든 블록: 메쉬 AABB × 인스턴스 변환의 중심 = 칸 상자 중심 (≤ 2 mm), 칸 상자 안에 들어감
## 3. 맨 위 블록을 위에서 레이캐스트하면 그 블록 id 가 잡힌다 (콜리전 ↔ id 매핑)
## 4. 플레이어가 그 블록을 조준하면 aim_changed 가 그 id 를 낸다
## 5. 블록 1단(0.228 m) 높이는 걸어서 자동으로 올라선다, 2단(0.456 m)은 막힌다
## 6. 더블점프 스킬: 기본 꺼짐. 켜면 공중 점프 1번으로 더 높이 오르고, 끄면 공중 점프가 안 된다

var fails := 0


func _initialize() -> void:
	_run.call_deferred()


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	main.town_path = "res://data/town_mvp.json"  # 고정 좌표 테스트 = 소형 맵
	root.add_child(main)
	await physics_frame
	await physics_frame

	var town: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/town_mvp.json"))
	for f in town["fields"]:
		var field: BrickField = main.fields[f["id"]]
		var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(f["data"]))
		var blocks: Array = data["blocks"]
		check(field.instance_count() == blocks.size(), "%s 인스턴스 %d = JSON %d" % [f["id"], field.instance_count(), blocks.size()])
		var counts := {}
		for b in blocks:
			counts[b["type"]] = counts.get(b["type"], 0) + 1
		var type_ok := true
		for t in counts:
			if field.type_count(t) != counts[t]:
				type_ok = false
				print("   %s: %d != %d" % [t, field.type_count(t), counts[t]])
		check(type_ok, "%s 종류별 수 일치 (%d종)" % [f["id"], counts.size()])

		var worst := 0.0
		var worst_id := -1
		for b in blocks:
			var id := int(b["id"])
			var mesh := BrickMeshes.get_mesh(b["type"])
			var got: AABB = field.instance_transform_of(id) * mesh.get_aabb()
			var want: AABB = field.block_aabb(id)
			# 중심이 같고 (회전·오프셋 규칙), 메쉬가 칸 상자 안에 들어가야 한다 (둥근 기둥은 안쪽으로 작다)
			var dc := got.get_center() - want.get_center()
			var err := maxf(maxf(absf(dc.x), absf(dc.y)), absf(dc.z))
			if not want.grow(0.002).encloses(got):
				err = maxf(err, 1.0)
			if err > worst:
				worst = err
				worst_id = id
		check(worst <= 0.002, "%s 메쉬 중심 = 칸 중심, 칸 안에 들어감 (최대 오차 %.4f m, id %d)" % [f["id"], worst, worst_id])

	# 3. 맨 위 블록 레이캐스트
	var plot: BrickField = main.fields["plot_1"]
	var top_id := -1
	var top_layer := -1
	for id in plot.blocks:
		var L := int(plot.blocks[id]["pos"][2])
		if L > top_layer:
			top_layer = L
			top_id = id
	var box := plot.block_global_aabb(top_id)
	var c := box.get_center()
	var space := main.get_world_3d().direct_space_state
	var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(c + Vector3(0, 2, 0), c))
	var got_id: int = plot.block_at_shape(hit["shape"]) if hit else -1
	check(got_id == top_id, "맨 위 블록 레이캐스트: %d (기대 %d)" % [got_id, top_id])

	# 4. 플레이어 조준
	var player: CharacterBody3D = main.player
	var seen := [-1]
	player.aim_changed.connect(func(_f, id): seen[0] = id)
	player.set_physics_process(false)  # 중력·충돌로 밀리지 않게 고정
	player.rotation.y = 0.0
	player.cam.rotation.x = deg_to_rad(-88.0)
	player.global_position = Vector3(c.x, c.y + 0.5 - 1.3, c.z)  # 눈이 블록 위 0.5 m
	player.update_aim()
	check(seen[0] == top_id or player.aim_id == top_id, "조준 → aim_changed id %d (기대 %d)" % [player.aim_id, top_id])

	# 5. 자동 오르기
	player.set_physics_process(true)
	for case in [[1, true], [2, false]]:
		var layers: int = case[0]
		var body := StaticBody3D.new()
		var cs := CollisionShape3D.new()
		var bx := BoxShape3D.new()
		bx.size = Vector3(2.0, Bricks.GL * layers, 3.0)
		cs.shape = bx
		body.add_child(cs)
		body.position = Vector3(11.0, Bricks.GL * layers * 0.5, 9.0)
		main.add_child(body)
		player.velocity = Vector3.ZERO
		player.rotation.y = 0.0
		player.global_position = Vector3(11.0, 0.02, 11.2)
		for i in 5:
			await physics_frame
		Input.action_press("move_forward")
		for i in 40:
			await physics_frame
		Input.action_release("move_forward")
		for i in 10:
			await physics_frame
		var y := player.global_position.y
		var climbed := y > Bricks.GL * layers - 0.03
		check(climbed == case[1], "%d단 높이 오르기: y=%.3f, 올라감=%s (기대 %s)" % [layers, y, climbed, case[1]])
		body.free()
		await physics_frame

	# 6. 더블점프
	var peaks := {}
	var skills: Node = root.get_node("Skills")  # autoload (--script 로 실행한 스크립트에서는 전역 이름을 못 씀)
	check(not skills.double_jump, "더블점프는 스킬창에서 배우기 전에는 꺼짐")
	for mode in ["single", "double", "double_off"]:
		skills.double_jump = mode != "double_off"
		player.velocity = Vector3.ZERO
		player.global_position = Vector3(11.0, 0.02, 11.2)
		for i in 10:
			await physics_frame
		var y0 := player.global_position.y
		var top := y0
		var jumped: bool = player.try_jump()
		var second := false
		for i in 150:
			await physics_frame
			top = maxf(top, player.global_position.y)
			if mode != "single" and not second and player.velocity.y <= 0.0 and i > 2:
				second = true
				peaks[mode + "_air"] = player.try_jump()
		peaks[mode] = top - y0
		check(jumped, "%s: 바닥 점프 성공" % mode)
	skills.double_jump = false
	check(peaks["double_air"] and peaks["double"] > peaks["single"] * 1.8,
		"더블점프 켬: 공중 점프 %s, 최고 %.2f m (한 번 %.2f m)" % [peaks["double_air"], peaks["double"], peaks["single"]])
	check(not peaks["double_off_air"] and absf(peaks["double_off"] - peaks["single"]) < 0.03,
		"더블점프 끔: 공중 점프 %s, 최고 %.2f m" % [peaks["double_off_air"], peaks["double_off"]])

	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
