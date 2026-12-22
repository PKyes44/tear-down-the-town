extends SceneTree
## 5곳 마을 지형: 강은 여울 징검돌로만 건넌다, 부지는 지면 위, 언덕 위 교회까지 걸어서 간다

var fails := 0


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func _initialize() -> void:
	_run.call_deferred()


func walk(p: CharacterBody3D, from: Vector3, yaw: float, secs: float) -> Vector3:
	## from 에서 yaw 방향으로 secs 초 앞으로 걷는다 (move_forward 누름)
	# 지면 위에 세운다 (위에서 광선)
	var q := PhysicsRayQueryParameters3D.create(from + Vector3(0, 30, 0), from - Vector3(0, 30, 0))
	q.collision_mask = 1
	var hit := p.get_world_3d().direct_space_state.intersect_ray(q)
	p.global_position = (hit["position"] as Vector3) + Vector3(0, 0.05, 0) if not hit.is_empty() else from
	p.velocity = Vector3.ZERO
	p.rotation.y = yaw
	for i in 6:
		await physics_frame
	Input.action_press("move_forward")
	var t := 0.0
	while t < secs:
		await physics_frame
		t += 1.0 / Engine.physics_ticks_per_second
	Input.action_release("move_forward")
	return p.global_position


func _run() -> void:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	await physics_frame
	var p: CharacterBody3D = main.player
	var space := main.get_world_3d().direct_space_state
	# 1. 부지 바닥 = 지면 (부지 가운데 바닥 아래로 광선)
	for key in main.fields:
		var f: BrickField = main.fields[key]
		var c: Vector3 = f.global_transform * Vector3(0.6, 0.0, -0.6)
		var q := PhysicsRayQueryParameters3D.create(c + Vector3(0, 0.15, 0), c - Vector3(0, 3, 0))
		q.collision_mask = 1
		var hit := space.intersect_ray(q)
		var gy: float = hit["position"].y if not hit.is_empty() else -99.0
		check(absf(gy - f.global_position.y) < 0.35, "%s 바닥 %.2f m, 지면 %.2f m" % [key, f.global_position.y, gy])
	# 2. 여울 아닌 곳: 강 가운데 벽에 막힌다 (북쪽 = -z 로 6초)
	var end := await walk(p, Vector3(14.0, 0.3, -6.0), 0.0, 6.0)
	check(end.z > -13.5, "여울 밖에서 북쪽으로 걸으면 강에서 막힘 (z %.1f)" % end.z)
	# 3. 여울 징검돌로 건넌다
	end = await walk(p, Vector3(0.5, 0.3, -6.0), 0.0, 6.0)
	check(end.z < -19.0 and end.y > -0.6, "징검돌로 건넘 (z %.1f, y %.2f)" % [end.z, end.y])
	# 4. 강 건너 풍차 길 (언덕 오르막)로 걸어 풍차 정면까지
	var wm: BrickField = main.fields["plot_11"]
	end = await walk(p, Vector3(-6.4, 0.3, -21.0), 0.0, 2.0)
	check(end.z < -27.0 and absf(end.y - wm.global_position.y) < 0.4, "풍차 길 오름 (z %.1f, y %.2f, 풍차 바닥 %.2f)" % [end.z, end.y, wm.global_position.y])
	print("OK: 실패 0" if fails == 0 else "NG: 실패 %d" % fails)
	quit(1 if fails else 0)
