extends SceneTree
## 사다리 스크린샷 (xvfb + vulkan): 벽에 기댄 사다리 / 맨 위에서 지붕 조준

var main: Node3D


func _initialize() -> void:
	_run.call_deferred()


func face(p: CharacterBody3D, target: Vector3) -> void:
	var v: Vector3 = target - p.cam.global_position
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())


func snap(out: String, name: String) -> void:
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join(name + ".png"))
	print("saved ", name)


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "/tmp"
	DirAccess.make_dir_recursive_absolute(out)
	root.size = Vector2i(1280, 800)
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
	# 처마 쪽 긴 벽 (+x) 에 기댄다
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
	p.set_physics_process(false)
	p.global_position = lad.climb_point() + lad.global_basis.z * 3.0 + lad.global_basis.x * 1.2
	face(p, lad.global_position + Vector3.UP * 2.0)
	await snap(out, "ladder_1_placed")
	p.set_physics_process(true)
	p.global_position = lad.climb_point()
	for i in 4:
		await physics_frame
	Input.action_press("move_forward")
	var g := 0
	while p.global_position.y < lad.top_y() - 0.05 and g < 400:
		await physics_frame
		g += 1
	Input.action_release("move_forward")
	p.set_physics_process(false)
	face(p, p.cam.global_position - lad.global_basis.z * 3.0 + Vector3.UP * 0.3)
	await snap(out, "ladder_2_top")
	p.set_physics_process(true)
	Input.action_press("move_forward")
	g = 0
	while p.ladder != null and g < 200:
		await physics_frame
		g += 1
	for i in 25:
		await physics_frame
	Input.action_release("move_forward")
	for i in 20:
		await physics_frame
	p.set_physics_process(false)
	face(p, p.cam.global_position - lad.global_basis.z * 3.0 + Vector3.DOWN * 0.6)
	print("mounted feet y=", p.global_position.y, " wall_top=", lad.wall_top)
	await snap(out, "ladder_3_mounted")
	quit()
