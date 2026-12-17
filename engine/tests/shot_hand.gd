extends SceneTree
## 오른손에 든 블록 확대 스크린샷 (xvfb + vulkan). 인자: 출력 폴더, 들 블록 수(기본 4)

var main: Node3D


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	var out := args[0] if args.size() > 0 else "/tmp"
	root.size = Vector2i(1280, 800)
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	main.player.set_physics_process(false)
	await process_frame
	var p: CharacterBody3D = main.player
	p.global_position = Vector3(6.0, 0.0, 9.0)
	p.rotation.y = deg_to_rad(200)
	p.cam.rotation.x = deg_to_rad(-12)
	var d: Node = main.dismantle
	var f: BrickField = main.fields["plot_1"]
	var want := ["2x4", "1x6", "2x2", "1x3"]
	for t in want:
		for id in f.blocks:
			if f.blocks[id]["type"] == t:
				d.carried.append(f.blocks[id])
				break
	d.changed.emit()
	for i in 10:
		await process_frame
	await RenderingServer.frame_post_draw
	var img := root.get_texture().get_image()
	img.save_png(out.path_join("hand_full.png"))
	img.get_region(Rect2i(780, 420, 500, 380)).save_png(out.path_join("hand_crop.png"))
	print("saved hand")
	quit()
