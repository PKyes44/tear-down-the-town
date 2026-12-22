extends SceneTree
## 5곳 마을 맵 스크린샷: 시작 지점, 높은 곳 전경, 부지마다 표지판 앞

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
	p.set_physics_process(false)
	var ws: Node3D = main.workshop
	p.global_position = Vector3(0, 0.05, 30)
	face(p, ws.global_position + Vector3(0, 2, 0))
	await snap(out, "town_1_road")
	p.global_position = Vector3(6, 22, 34)
	face(p, Vector3(-2, 0, 0))
	await snap(out, "town_2_aerial")
	for key in main.fields:
		var f: BrickField = main.fields[key]
		var rb: Node = main.rebuilds[key]
		var sign: Vector3 = rb._sign_root.global_position
		var c: Vector3 = f.global_transform * f.structure_center()
		p.global_position = sign + f.global_basis * Vector3(-4.0, 0.05, 6.0)
		face(p, c + Vector3(0, 1.5, 0))
		await snap(out, "town_" + String(key))
	quit(0)
