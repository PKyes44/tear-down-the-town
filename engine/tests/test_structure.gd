extends SceneTree
## structure.gd 와 Python structure.py 비교 (헤드리스):
##   godot --headless --path engine --script res://tests/test_structure.gd
## 기준값: python -I tools/export_structure_fixture.py plot_1

var fails := 0


func check(ok: bool, msg: String) -> void:
	print(("PASS  " if ok else "FAIL  ") + msg)
	if not ok:
		fails += 1


func _idset(a: Array) -> Dictionary:
	var d := {}
	for v in a:
		d[int(v)] = true
	return d


func _same(a: Dictionary, b: Dictionary) -> bool:
	if a.size() != b.size():
		return false
	for k in a:
		if not b.has(k):
			return false
	return true


func _initialize() -> void:
	var fx: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://tests/fixtures/plot_1_structure.json"))
	var old: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/plots/plot_1/old.json"))
	for snap in fx["snapshots"]:
		var s := BrickStructure.new(old["blocks"])
		for id in snap["removed"]:
			s.remove_block(int(id))
		var t0 := Time.get_ticks_usec()
		var risky := s.risky()
		var dt := (Time.get_ticks_usec() - t0) / 1000.0
		check(_same(risky, _idset(snap["risky"])), "k=%d 위험 블록 %d개 = Python %d개 (%.2f ms)" % [snap["k"], risky.size(), snap["risky"].size(), dt])
		var pull := {}
		for id in s.blocks:
			if s.is_pullable(id):
				pull[id] = true
		check(_same(pull, _idset(snap["pullable"])), "k=%d 뽑기 가능 %d개 = Python %d개" % [snap["k"], pull.size(), snap["pullable"].size()])
		var col_ok := true
		for key in snap["collapse"]:
			if not _same(_idset(s.collapse_set(int(key))), _idset(snap["collapse"][key])):
				col_ok = false
		check(col_ok, "k=%d 붕괴 집합 %d건 일치" % [snap["k"], snap["collapse"].size()])
		var ab_ok := true
		for key in snap["above"]:
			if not _same(_idset(s.blocks_above(int(key))), _idset(snap["above"][key])):
				ab_ok = false
		check(ab_ok, "k=%d 위 칸 블록 %d건 일치" % [snap["k"], snap["above"].size()])
	# 받침 기준 (2026-12-17): 무작위로 뜯는 도중에도 "먼저 뺄 블록"(하늘색)은 늘 위험 블록보다 위층
	var s3 := BrickStructure.new(old["blocks"])
	var rng := RandomNumberGenerator.new()
	rng.seed = 3
	var below := 0
	var checked := 0
	for step in 300:
		var r := s3.risky()
		var rk := r.keys()
		for j in mini(4, rk.size()):
			var x: int = rk[rng.randi() % rk.size()]
			for h in s3.hint_for_risky(x):
				checked += 1
				if s3.layer(h) <= s3.layer(x):
					below += 1
		var free: Array = s3.blocks.keys().filter(func(i): return not r.has(i))
		s3.remove_block(free[rng.randi() % free.size()])
	check(below == 0 and checked > 0, "무작위 해체 300번 중 하늘색 힌트 %d개 모두 위층 (아래·같은 층 %d)" % [checked, below])
	var s2 := BrickStructure.new(old["blocks"])
	var t1 := Time.get_ticks_msec()
	var res := s2.safe_order()
	check(res["ok"] and res["order"].size() == old["blocks"].size() and res["ok"] == fx["python_safe_order_ok"],
		"무너뜨리지 않고 끝까지 해체: ok=%s (Python %s), %d ms" % [res["ok"], fx["python_safe_order_ok"], Time.get_ticks_msec() - t1])
	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
