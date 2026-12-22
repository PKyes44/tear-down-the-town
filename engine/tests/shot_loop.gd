extends SceneTree
## 한 바퀴 스크린샷: 폐허+표지판, 빈 터 표지판, 재건 중 고스트, 완성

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
	root.size = Vector2i(1280, 800)
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	var p: CharacterBody3D = main.player
	var ws: Node = main.workshop
	var f: BrickField = main.fields["plot_1"]
	var rb: Node = main.rebuilds["plot_1"]
	p.set_physics_process(false)
	var sign: Vector3 = rb._sign_root.global_position
	var c: Vector3 = f.global_transform * f.structure_center()
	p.global_position = sign + f.global_basis * Vector3(-3.0, 0.05, 4.0)
	face(p, c + Vector3(0, 1.0, 0))
	await snap(out, "loop_1_ruin_sign")
	var order: Dictionary = f.structure.duplicate_structure().safe_order()
	var got: Array = []
	for id in order["order"]:
		got.append(f.structure.remove_block(id))
		f.hide_block(id)
	await process_frame
	await process_frame
	p.global_position = sign + f.global_basis * Vector3(0.4, 0.05, 1.8)
	face(p, sign + Vector3(0, 1.2, 0))
	await snap(out, "loop_2_empty_sign_red")
	ws.receive(got)
	while not ws.wash_queue.is_empty() or not ws.tub.is_empty():
		ws.process("wash")
	while not ws.glue_queue.is_empty():
		ws.process("glue")
	await process_frame
	await snap(out, "loop_3_empty_sign_green")
	rb.choose("A")
	var n := 0
	while not rb.frontier.is_empty() and n < 560:
		rb.place(rb.frontier.keys()[0])
		n += 1
	rb.refresh_ghost_colors()
	p.global_position = sign + f.global_basis * Vector3(-2.5, 0.05, 2.2)
	face(p, c + Vector3(0, 0.6, 0))
	await snap(out, "loop_4_build_ghosts")
	while not rb.frontier.is_empty():
		rb.place(rb.frontier.keys()[0])
	p.global_position = sign + f.global_basis * Vector3(-5.0, 0.05, 6.5)
	face(p, c + Vector3(0, 1.4, 0))
	await snap(out, "loop_5_done")
	quit()
