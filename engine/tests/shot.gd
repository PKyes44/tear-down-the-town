extends SceneTree
## 실제 렌더 스크린샷 (확인용). 창이 있는 환경에서 실행:
##   godot --path engine --script res://tests/shot.gd -- <out_dir>
## 시점 3개: 스폰 지점, 폐허 3/4, 조준 클로즈업.

const VIEWS := [
	{"name": "spawn", "pos": Vector3(0, 0.05, 11), "yaw": 0.0, "pitch": -4.0},
	{"name": "ruin_34", "pos": Vector3(6.5, 0.05, 7.5), "yaw": 40.0, "pitch": -8.0},
	{"name": "aim_close", "pos": Vector3(2.6, 0.05, 5.0), "yaw": 10.0, "pitch": -8.0},
]


func _initialize() -> void:
	_run.call_deferred()


func _run() -> void:
	var out := "user://shots"
	var args := OS.get_cmdline_user_args()
	if args.size() > 0:
		out = args[0]
	DirAccess.make_dir_recursive_absolute(out)
	root.size = Vector2i(1280, 800)
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	root.add_child(main)
	var player: CharacterBody3D = main.player
	player.set_physics_process(false)
	for v in VIEWS:
		player.global_position = v["pos"]
		player.rotation.y = deg_to_rad(v["yaw"])
		player.cam.rotation.x = deg_to_rad(v["pitch"])
		player.update_aim()
		for i in 12:
			await process_frame
		var img := root.get_texture().get_image()
		img.save_png(out.path_join(v["name"] + ".png"))
		print("saved ", v["name"], " aim=", player.aim_id)
	quit()
