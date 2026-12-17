extends SceneTree
## 스킬창 스크린샷 (xvfb + vulkan): 몇 개 배운 상태로 Tab 열기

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
	for id in ["d_fast_hands", "d_long_arm", "d_collapse", "c_big_hands", "c_big_hands", "u_fast_walk", "u_double_jump"]:
		sk.buy(id)
	main.skill_tree.set_open(true)
	main.skill_tree._show_detail("c_big_hands")
	for i in 10:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join("skills.png"))
	print("saved skills")
	quit()
