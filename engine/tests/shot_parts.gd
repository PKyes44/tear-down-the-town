extends SceneTree
## 부위 가이드라인·우상단 정보·붕괴 위험 경고 + 스킬창(1920x1080, 설명 상자) 스크린샷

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
	var d: Node = main.dismantle
	var f: BrickField = main.fields["plot_1"]
	# 앞벽(입구 쪽)의 위험 블록을 2.4 m 앞에서 조준
	var target := -1
	var pi_front := -1
	for i in f.parts.size():
		if f.parts[i]["id"] == "wall_f":
			pi_front = i
	var risky := f.structure.risky()
	for id in f.parts[pi_front]["blocks"]:
		if risky.has(int(id)) and f.structure.layer(int(id)) in [4, 5, 6]:
			target = int(id)
			break
	if target < 0:  # 없으면 낮은 층 아무 벽의 위험 블록
		for id in risky:
			var L := f.structure.layer(int(id))
			if L >= 2 and L <= 8 and f.parts[int(f.part_of[int(id)])]["id"].begins_with("wall"):
				target = int(id)
				break
	print("target ", target, " part ", f.parts[int(f.part_of[target])]["name"])
	var c := f.block_global_aabb(target).get_center()
	p.set_physics_process(false)
	p.global_position = Vector3(c.x + 0.6, 0.02, c.z + 2.4)
	face(p, c)
	p.update_aim()
	d.refresh_aim()
	d.try_pull(f, target)  # 강한 경고 + 하늘색 힌트
	await snap(out, "parts_guide_warning")
	# 스킬창 1920x1080 + 설명 상자
	d.carry_max = 100000
	root.size = Vector2i(1920, 1080)
	var sk: Node = root.get_node("Skills")
	sk.add_sp(12)
	for id in ["d_fast_hands", "d_long_arm", "c_big_hands", "u_double_jump", "u_fast_walk"]:
		sk.buy(id)
	main.skill_tree.set_open(true)
	main.skill_tree._show_detail("c_big_hands")
	await snap(out, "skills_1920_tooltip")
	quit()
