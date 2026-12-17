extends SceneTree
## 현장 수거함 스크린샷: 부지 앞에 놓인 수거함 (담긴 수 / 남은 초)

func face(p: CharacterBody3D, target: Vector3) -> void:
	var v: Vector3 = target - p.cam.global_position
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "/tmp"
	DirAccess.make_dir_recursive_absolute(out)
	root.size = Vector2i(1280, 800)
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	await physics_frame
	var sk: Node = root.get_node("Skills")
	var p: CharacterBody3D = main.player
	var ws: Node = main.workshop
	var f: BrickField = main.fields["plot_1"]
	sk.add_sp(5)
	sk.buy("c_big_hands")
	sk.buy("c_field_bin")
	p.set_physics_process(false)
	p.global_position = f.global_position + Vector3(4, 0.05, 7.5)
	face(p, p.global_position + Vector3(0.6, 0, -1))
	ws.place_bin()
	var list: Array = []
	for id in f.structure.blocks.keys().slice(0, 9):
		list.append(f.blocks[id].duplicate())
	ws.bin_receive(list)
	ws.bin_timer = 12.2
	p.global_position += Vector3(-1.2, 0, 1.6)
	face(p, ws.bin.global_position + Vector3(0, 0.3, 0))
	p.update_aim()
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join("field_bin.png"))
	print("saved field_bin")
	quit()
