class_name SkillIcons
## 스킬창 아이콘 (코드로 그리는 단순 선 그림). center 기준, s = 반 크기(px).


static func draw_icon(ci: CanvasItem, key: String, c: Vector2, s: float, col: Color) -> void:
	var w := maxf(1.5, s * 0.14)
	match key:
		"coin":
			ci.draw_circle(c, s, col)
			ci.draw_arc(c, s * 0.68, 0, TAU, 24, col.darkened(0.3), w, true)
			_star(ci, c, s * 0.42, col.darkened(0.3))
		"star":
			_star(ci, c, s, col)
		"lock":
			ci.draw_rect(Rect2(c + Vector2(-s, -s * 0.1), Vector2(s * 2, s * 1.2)), col)
			ci.draw_arc(c + Vector2(0, -s * 0.1), s * 0.62, PI, TAU, 12, col, w * 1.2, true)
		"reset":
			ci.draw_arc(c, s * 0.8, -PI * 0.2, PI * 1.45, 24, col, w * 1.3, true)
			var tip := c + Vector2(cos(-PI * 0.2), sin(-PI * 0.2)) * s * 0.8
			ci.draw_colored_polygon(PackedVector2Array([tip + Vector2(-s * 0.5, -s * 0.1), tip + Vector2(s * 0.25, -s * 0.55), tip + Vector2(s * 0.3, s * 0.35)]), col)
		"hammer":
			ci.draw_line(c + Vector2(-s * 0.6, s * 0.9), c + Vector2(s * 0.3, -s * 0.2), col, w * 1.6, true)
			ci.draw_colored_polygon(_rot_rect(c + Vector2(s * 0.35, -s * 0.45), Vector2(s * 1.2, s * 0.5), -PI / 4), col)
		"glue":
			ci.draw_rect(Rect2(c + Vector2(-s * 0.45, -s * 0.3), Vector2(s * 0.9, s * 1.2)), col)
			ci.draw_colored_polygon(PackedVector2Array([c + Vector2(-s * 0.25, -s * 0.3), c + Vector2(s * 0.25, -s * 0.3), c + Vector2(0, -s)]), col)
		"glue_many":
			draw_icon(ci, "glue", c + Vector2(-s * 0.45, 0), s * 0.75, col)
			draw_icon(ci, "glue", c + Vector2(s * 0.45, s * 0.1), s * 0.75, col)
		"wash":
			for i in 3:
				var dc := c + Vector2((i - 1) * s * 0.65, -s * 0.2 + (i % 2) * s * 0.4)
				ci.draw_circle(dc, s * 0.28, col)
				ci.draw_colored_polygon(PackedVector2Array([dc + Vector2(-s * 0.27, -s * 0.05), dc + Vector2(s * 0.27, -s * 0.05), dc + Vector2(0, -s * 0.55)]), col)
		"grinder":
			ci.draw_arc(c, s * 0.75, 0, TAU, 24, col, w * 1.2, true)
			for i in 8:
				var a := TAU * i / 8.0
				ci.draw_line(c + Vector2(cos(a), sin(a)) * s * 0.75, c + Vector2(cos(a), sin(a)) * s, col, w * 1.6)
			ci.draw_circle(c, s * 0.2, col)
		"box":
			_block(ci, c + Vector2(0, s * 0.1), Vector2(s * 1.7, s * 1.2), col, w)
		"house":
			ci.draw_colored_polygon(PackedVector2Array([c + Vector2(-s, -s * 0.05), c + Vector2(0, -s), c + Vector2(s, -s * 0.05)]), col)
			ci.draw_rect(Rect2(c + Vector2(-s * 0.7, -s * 0.05), Vector2(s * 1.4, s)), col)
		"boot":
			ci.draw_colored_polygon(PackedVector2Array([c + Vector2(-s * 0.5, -s), c + Vector2(s * 0.05, -s), c + Vector2(s * 0.05, s * 0.2),
				c + Vector2(s, s * 0.4), c + Vector2(s, s * 0.85), c + Vector2(-s * 0.5, s * 0.85)]), col)
		"hand_fast":
			_block(ci, c + Vector2(s * 0.35, 0), Vector2(s * 1.0, s * 0.9), col, w)
			for i in 3:
				var y := (i - 1) * s * 0.4
				ci.draw_line(c + Vector2(-s, y), c + Vector2(-s * 0.35, y), col, w, true)
		"reach":
			ci.draw_line(c + Vector2(-s, s * 0.5), c + Vector2(s * 0.6, s * 0.5), col, w * 1.3, true)
			_arrow_head(ci, c + Vector2(s, s * 0.5), Vector2.RIGHT, s * 0.45, col)
			_block(ci, c + Vector2(s * 0.5, -s * 0.4), Vector2(s * 0.9, s * 0.7), col, w)
		"collapse", "collapse_big":
			var k := 2 if key == "collapse_big" else 1
			for j in k:
				var ox := (j - (k - 1) * 0.5) * s * 0.8
				ci.draw_line(c + Vector2(ox, -s), c + Vector2(ox, s * 0.1), col, w * 1.4, true)
				_arrow_head(ci, c + Vector2(ox, s * 0.45), Vector2.DOWN, s * 0.4, col)
			ci.draw_line(c + Vector2(-s, s * 0.85), c + Vector2(s, s * 0.85), col, w * 1.4)
		"carry", "carry_big":
			var rows := 3 if key == "carry_big" else 2
			for j in rows:
				_block(ci, c + Vector2((j % 2) * s * 0.15, s * 0.6 - j * s * 0.55), Vector2(s * 1.4, s * 0.48), col, w)
		"throw":
			ci.draw_arc(c + Vector2(0, s * 0.6), s * 0.9, PI * 1.05, PI * 1.85, 16, col, w * 1.2, true)
			_arrow_head(ci, c + Vector2(s * 0.75, s * 0.05), Vector2(0.6, 0.8).normalized(), s * 0.4, col)
			_block(ci, c + Vector2(-s * 0.7, s * 0.6), Vector2(s * 0.6, s * 0.45), col, w)
		"field_bin":  # 수거함 + 위로 보내는 화살표
			ci.draw_rect(Rect2(c + Vector2(-s * 0.75, s * 0.05), Vector2(s * 1.5, s * 0.75)), col, false, w)
			ci.draw_line(c + Vector2(-s * 0.75, s * 0.42), c + Vector2(s * 0.75, s * 0.42), col, w * 0.7)
			ci.draw_line(c + Vector2(0, -s * 0.15), c + Vector2(0, -s * 0.9), col, w * 1.2)
			_arrow_head(ci, c + Vector2(0, -s * 0.95), Vector2.UP, s * 0.35, col)
		"sort":
			for i in 3:
				var x := (i - 1) * s * 0.72
				ci.draw_rect(Rect2(c + Vector2(x - s * 0.3, -s * 0.1), Vector2(s * 0.6, s * 0.9)), col, false, w)
				ci.draw_rect(Rect2(c + Vector2(x - s * 0.18, -s * 0.6 + i * s * 0.12), Vector2(s * 0.36, s * 0.3)), col)
		"place", "place_chain":
			_block(ci, c + Vector2(0, s * 0.6), Vector2(s * 1.6, s * 0.5), col, w)
			ci.draw_line(c + Vector2(0, -s), c + Vector2(0, -s * 0.05), col, w * 1.3)
			_arrow_head(ci, c + Vector2(0, s * 0.2), Vector2.DOWN, s * 0.35, col)
			if key == "place_chain":
				ci.draw_line(c + Vector2(-s * 0.6, -s), c + Vector2(-s * 0.6, -s * 0.3), col, w)
				ci.draw_line(c + Vector2(s * 0.6, -s), c + Vector2(s * 0.6, -s * 0.3), col, w)
		"ghost":
			var dash := Rect2(c + Vector2(-s * 0.9, -s * 0.6), Vector2(s * 1.8, s * 1.2))
			for i in 6:
				var t0 := i / 6.0
				ci.draw_line(dash.position + Vector2(dash.size.x * t0, 0), dash.position + Vector2(dash.size.x * (t0 + 0.09), 0), col, w)
				ci.draw_line(dash.position + Vector2(dash.size.x * t0, dash.size.y), dash.position + Vector2(dash.size.x * (t0 + 0.09), dash.size.y), col, w)
			ci.draw_line(dash.position, dash.position + Vector2(0, dash.size.y), col, w)
			ci.draw_line(dash.end - Vector2(0, dash.size.y), dash.end, col, w)
		"layer":
			for j in 3:
				_block(ci, c + Vector2(0, s * 0.65 - j * s * 0.5), Vector2(s * 1.8, s * 0.4), col if j < 2 else Color(col, col.a * 0.45), w)
		"ladder":
			ci.draw_line(c + Vector2(-s * 0.5, -s), c + Vector2(-s * 0.5, s), col, w * 1.3)
			ci.draw_line(c + Vector2(s * 0.5, -s), c + Vector2(s * 0.5, s), col, w * 1.3)
			for i in 4:
				var y := -s * 0.75 + i * s * 0.5
				ci.draw_line(c + Vector2(-s * 0.5, y), c + Vector2(s * 0.5, y), col, w)
		"jump2", "jump3":
			var k := 2 if key == "jump2" else 3
			for j in k:
				var y := s * 0.75 - j * s * 0.62
				ci.draw_polyline(PackedVector2Array([c + Vector2(-s * 0.55, y + s * 0.3), c + Vector2(0, y - s * 0.1), c + Vector2(s * 0.55, y + s * 0.3)]), col, w * 1.4, true)
		_:
			ci.draw_circle(c, s * 0.5, col)


static func _block(ci: CanvasItem, c: Vector2, sz: Vector2, col: Color, w: float) -> void:
	ci.draw_rect(Rect2(c - sz * 0.5, sz), col)
	ci.draw_line(c + Vector2(-sz.x * 0.5, -sz.y * 0.5), c + Vector2(sz.x * 0.5, -sz.y * 0.5), col.lightened(0.35), w * 0.8)


static func _arrow_head(ci: CanvasItem, tip: Vector2, dir: Vector2, s: float, col: Color) -> void:
	var n := Vector2(-dir.y, dir.x)
	ci.draw_colored_polygon(PackedVector2Array([tip, tip - dir * s + n * s * 0.7, tip - dir * s - n * s * 0.7]), col)


static func _star(ci: CanvasItem, c: Vector2, s: float, col: Color) -> void:
	var pts := PackedVector2Array()
	for i in 10:
		var a := -PI / 2 + TAU * i / 10.0
		var r := s if i % 2 == 0 else s * 0.45
		pts.append(c + Vector2(cos(a), sin(a)) * r)
	ci.draw_colored_polygon(pts, col)


static func _rot_rect(c: Vector2, sz: Vector2, a: float) -> PackedVector2Array:
	var pts := PackedVector2Array()
	for v in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
		pts.append(c + (v * sz * 0.5).rotated(a))
	return pts
