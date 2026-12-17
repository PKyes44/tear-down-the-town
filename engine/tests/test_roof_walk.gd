extends SceneTree
## 지붕 위 이동 검증 (헤드리스): 사다리로 올라타기 → 지붕 위를 무작위로 걸을 때 몸·카메라가 블록과 겹치지 않는가
##   godot --headless --path engine --script res://tests/test_roof_walk.gd
var main: Node3D
func _initialize() -> void:
	_run.call_deferred()
func face(p: CharacterBody3D, target: Vector3) -> void:
	var v: Vector3 = target - p.cam.global_position
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())
func overlap(p: CharacterBody3D) -> int:
	var sh := CylinderShape3D.new()
	sh.radius = 0.27
	sh.height = 1.35
	var q := PhysicsShapeQueryParameters3D.new()
	q.shape = sh
	q.transform = Transform3D(Basis(), p.global_position + Vector3.UP * 0.75)
	q.collision_mask = BrickField.LAYER_STRUCTURE | BrickField.LAYER_DEBRIS
	return p.get_world_3d().direct_space_state.intersect_shape(q, 8).size()
func _run() -> void:
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	var p: CharacterBody3D = main.player
	var d: Node = main.dismantle
	var f: BrickField = main.fields["plot_1"]
	var lo := Vector3(INF, INF, INF)
	var hi := -lo
	for id in f.structure.blocks:
		var b := f.block_global_aabb(id)
		lo = lo.min(b.position)
		hi = hi.max(b.end)
	var mid := (lo + hi) * 0.5
	for dz in [0.0, 0.8, -0.8, 1.6, -1.6]:
		p.global_position = Vector3(hi.x + 1.2, 0.02, mid.z + dz)
		for i in 3:
			await physics_frame
		face(p, Vector3(hi.x - 0.1, 1.0, mid.z + dz))
		var r: String = d.toggle_ladder()
		if r == "wall":
			break
		if r != "no_target":
			d.toggle_ladder()
	var lad: Ladder = d.ladder
	p.global_position = lad.climb_point()
	for i in 4:
		await physics_frame
	var bad := 0
	var first := ""
	Input.action_press("move_forward")
	for i in 140:
		await physics_frame
		var o := overlap(p)
		var c := f.point_in_structure(p.cam.global_position)
		if o > 0 or c:
			bad += 1
			if first == "":
				first = "mount frame %d pos %s overlap %d cam_in %s ladder %s mounting %s" % [i, p.global_position, o, c, p.ladder != null, p._mounting]
	Input.action_release("move_forward")
	print(("PASS" if bad == 0 else "FAIL") + "  사다리로 올라타고 지붕 위로 걸어감: 겹친 프레임 %d %s" % [bad, first])
	var mount_bad := bad
	var total := 0
	var worst := ""
	# wander on roof
	seed(11)
	var dirs := ["move_left", "move_right", "move_back", "move_forward"]
	for k in 120:
		if p.global_position.y < 2.0:  # 지붕에서 떨어졌으면 용마루 위에 다시 세운다
			p.global_position = Vector3(0.0, 5.3, 0.0)
			for j in 30:
				await physics_frame
		p.rotation.y = randf() * TAU
		var a: String = dirs[k % 4]
		Input.action_press(a)
		bad = 0
		first = ""
		for i in 35:
			await physics_frame
			var o := overlap(p)
			var c := f.point_in_structure(p.cam.global_position)
			if o > 0 or c:
				bad += 1
				if first == "":
					first = "frame %d pos %s overlap %d cam_in %s floor %s" % [i, p.global_position, o, c, p.is_on_floor()]
		Input.action_release(a)
		total += bad
		if bad > 0 and worst == "":
			worst = "%d번째 %s: %s" % [k, a, first]
	print(("PASS" if total == 0 else "FAIL") + "  지붕 위 무작위 이동 120번: 몸/카메라가 블록과 겹친 프레임 %d %s" % [total, worst])
	print("OK: 실패 0" if total == 0 and mount_bad == 0 else "NG")
	quit()
