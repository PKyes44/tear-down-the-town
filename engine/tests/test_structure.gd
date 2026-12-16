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
	var s2 := BrickStructure.new(old["blocks"])
	var t1 := Time.get_ticks_msec()
	var res := s2.safe_order(int(fx["max_supports"]))
	check(res["ok"] and res["order"].size() == old["blocks"].size(),
		"지지대 %d개 이하로 끝까지 해체: ok=%s, 지지대 %d개 (Python %d개), %d ms" % [fx["max_supports"], res["ok"], res["supports_used"], fx["python_supports_used"], Time.get_ticks_msec() - t1])
	print("\n%s: 실패 %d" % ["OK" if fails == 0 else "NG", fails])
	quit(1 if fails else 0)
