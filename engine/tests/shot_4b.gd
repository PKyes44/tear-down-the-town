extends SceneTree
## 4b 스크린샷:  godot --path engine --script res://tests/shot_4b.gd -- <out_dir>

var main: Node3D
var out := "user://shots"


func _initialize() -> void:
	_run.call_deferred()


func look_at_block(f: BrickField, id: int, dist := 2.4, lift := false) -> void:
	## lift: 높은 블록은 비계 위에 선 것처럼 눈높이를 블록 근처로 올린다 (스크린샷용)
	var p: CharacterBody3D = main.player
	var c := f.block_global_aabb(id).get_center()
	var away := Vector3(c.x, 0, c.z) - Vector3(f.global_position.x + 4.0, 0, f.global_position.z - 3.6)
	away = away.normalized() if away.length() > 0.1 else Vector3(0, 0, 1)
	var eye := Vector3(c.x, 0, c.z) + away * dist
	p.global_position = Vector3(eye.x, maxf(0.0, c.y - 1.3 + 0.5) if lift else 0.0, eye.z)
	var v := c - (p.global_position + Vector3(0, 1.3, 0))
	p.rotation.y = atan2(-v.x, -v.z)
	p.cam.rotation.x = atan2(v.y, Vector2(v.x, v.z).length())
	p.update_aim()


func snap(name: String) -> void:
	for i in 8:
		await process_frame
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
	var f: BrickField = main.fields["plot_1"]
	var s := f.structure
	var risky_id := -1
	for id in s.blocks:
		if s.is_risky(id) and s.layer(id) >= 3 and s.layer(id) <= 14 and not s.hint_for_risky(id).is_empty():
			risky_id = id
			break
	print("risky ", risky_id)
	look_at_block(f, risky_id, 1.6, true)
	await snap("4b_1_risky_predict")
	d.try_pull(f, risky_id)
	await snap("4b_2_risky_hint")
	# 규칙 B: 위가 막혀 있어도 무너지지 않으면 중간에서 뽑힌다
	var mid := -1
	for id in s.blocks:
		if not s.is_top_free(id) and not s.is_risky(id) and s.layer(id) == 4:
			mid = id
			break
	look_at_block(f, mid, 1.8)
	await snap("4b_3_caution_yellow")
	d.try_pull(f, mid)
	await snap("4b_4_pull_from_middle")
	# 손에 든 블록 더미 (8개 이상 들면 최근 8개만 보임, HUD 는 n/20)
	var n := 0
	for id in s.blocks.keys():
		if n >= 11:
			break
		if d.can_pull(d.state_of(f, id)) and s.layer(id) >= 2:
			d.try_pull(f, id)
			n += 1
	look_at_block(f, mid, 1.8)
	await snap("4b_5_held_blocks")
	quit()
