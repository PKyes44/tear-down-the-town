extends SceneTree
## 통제 붕괴 스크린샷 (xvfb + vulkan):
##   xvfb-run -a -s "-screen 0 1280x800x24" godot --rendering-driver vulkan --path engine --script res://tests/shot_collapse.gd -- out_dir

var main: Node3D
var out := "res://../renders/engine"


func _initialize() -> void:
	_run.call_deferred()


func look_from(p_pos: Vector3, target: Vector3) -> void:
	var p: CharacterBody3D = main.player
	p.global_position = p_pos
	var v := target - (p_pos + Vector3(0, 1.3, 0))
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())


func snap(name: String) -> void:
	for i in 8:
		await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join(name + ".png"))
	print("saved ", name)


func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	DirAccess.make_dir_recursive_absolute(out)
	root.size = Vector2i(1280, 800)
	main = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	main.player.set_physics_process(false)
	await process_frame
	var d: Node = main.dismantle
	root.get_node("Skills").collapse = true  # 스킬 해금 상태로 시험
	var f: BrickField = main.fields["plot_1"]
	var s := f.structure
	# 지붕을 가장 많이 내리는 층 18 블록
	var best := -1
	var best_n := 0
	for id in s.blocks:
		if s.layer(id) == 18:
			var n := 0
			for b in d.collapse_chunk(f, id):
				if s.layer(b) >= 19:
					n += 1
			if n > best_n:
				best_n = n
				best = id
	var c := f.block_global_aabb(best).get_center()
	var fc: Vector3 = f.global_transform * f.structure_center()
	var away := Vector3(c.x - fc.x, 0, c.z - fc.z).normalized()
	var pos := Vector3(c.x, 0, c.z) + away * 4.5 + Vector3(away.z, 0, -away.x) * 1.5
	d.set_collapse_mode(true)
	look_from(pos, c)
	d.aim_field = f
	d.aim_id = best
	d.refresh_aim()
	await snap("collapse_1_preview")
	d._test_hold = true
	var t := 0.0
	while not d.is_falling():
		await process_frame
	d._test_hold = false
	look_from(pos + away * 3.0, c + Vector3(0, -0.8, 0))
	for i in 6:
		await physics_frame
	await snap("collapse_2_falling")
	while d.is_falling():
		await physics_frame
	look_from(pos + away * 2.0, Vector3(c.x, 0.6, c.z))
	main.player.update_aim()
	d.set_collapse_mode(false)
	await snap("collapse_3_debris")
	quit()
