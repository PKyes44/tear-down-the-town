extends SceneTree
## 작업장 스크린샷: 입고함·세척대·접착대 (대기 수), 선반 수량, 세척 길게 누르기 진행

func face(p: CharacterBody3D, target: Vector3) -> void:
	var v: Vector3 = target - p.cam.global_position
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())


func _initialize() -> void:
	_run.call_deferred()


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
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	var p: CharacterBody3D = main.player
	var ws: Node = main.workshop
	var f: BrickField = main.fields["plot_1"]
	# 부지 블록 60개를 입고함에 넣은 상태
	var list: Array = []
	for id in f.structure.blocks.keys().slice(0, 60):
		list.append(f.blocks[id].duplicate())
	ws.receive(list)
	p.set_physics_process(false)
	p.global_position = ws.to_global(Vector3(-1.2, 0.06, 1.6))
	face(p, ws.to_global(Vector3(0.6, 0.7, -1.6)))
	p.update_aim()
	await snap(out, "workshop_overview")
	# 세척대 앞에서 길게 누르는 중 + 선반 쪽
	p.global_position = ws.to_global(Vector3(-0.5, 0.06, -0.8))
	face(p, ws.to_global(Vector3(-0.5, 0.8, -1.9)))
	p.update_aim()
	ws._test_hold = "wash"
	for i in 20:
		await process_frame
	await snap(out, "workshop_wash_hold")
	ws._test_hold = ""
	p.global_position = ws.to_global(Vector3(1.0, 0.06, 0.2))
	face(p, ws.to_global(Vector3(2.55, 0.9, 0.2)))
	p.update_aim()
	await snap(out, "workshop_shelf")
	# 재질 근접: 세척대·접착대, 화덕, 모루
	p.global_position = ws.to_global(Vector3(0.3, 0.06, -0.55))
	face(p, ws.to_global(Vector3(0.3, 0.75, -1.95)))
	await snap(out, "workshop_close_benches")
	p.global_position = ws.to_global(Vector3(1.4, 0.06, -0.4))
	face(p, ws.to_global(Vector3(2.3, 0.9, -1.95)))
	await snap(out, "workshop_close_forge")
	p.global_position = ws.to_global(Vector3(1.3, 0.06, 1.0))
	face(p, ws.to_global(Vector3(2.2, 0.6, 1.95)))
	await snap(out, "workshop_close_anvil")
	# 바깥 3/4 (스폰 쪽에서)
	p.global_position = ws.to_global(Vector3(-6.5, 0.06, 5.5))
	face(p, ws.to_global(Vector3(0, 1.6, 0)))
	await snap(out, "workshop_outside_34")
	p.global_position = ws.to_global(Vector3(0.0, 0.06, 8.0))
	face(p, ws.to_global(Vector3(0, 1.7, 0)))
	await snap(out, "workshop_front")
	quit()
