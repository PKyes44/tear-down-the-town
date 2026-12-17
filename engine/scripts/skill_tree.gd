extends CanvasLayer
## 스킬창 (Tab / 패드 Start). 작업장 코르크보드 느낌의 판 위에 아이콘 카드.
## - 열면 게임이 멈추고 마우스가 풀린다. 카드를 누르면(왼클릭 / A) SP 로 한 레벨 산다.
## - 초기화 버튼: 무료, 쓴 SP 전부 돌려받음. (CLAUDE.md 3장은 "작업장에서" — 작업장(4c) 전까지는 어디서나)
## - 글자는 최소: 카드에는 아이콘·레벨 점·비용만. 이름·효과 수치는 마우스를 올리거나(패드 포커스) 카드 옆 설명 상자에.
## - 1280×800 기준으로 그린 판을 화면 크기에 맞춰 비율 유지로 키우고 줄인다 (어떤 해상도·화면비든 전부 보임).
## 데이터 = Skills (autoload) + data/skills.json

signal opened_changed(open: bool)

const DESIGN := Vector2(1280, 748)   ## 판을 그리는 기준 크기 (화면에 맞춰 scale)
const BOARD := Rect2(60, 36, 1160, 676)
const COL_X0 := 170.0
const COL_W := 206.0
const ROW_Y := {1: 158.0, 2: 290.0, 3: 422.0, 4: 560.0}
const CARD := Vector2(84, 92)

const C_CORK := Color(0.60, 0.45, 0.30)
const C_CORK_DARK := Color(0.47, 0.34, 0.22)
const C_PAPER := Color(0.96, 0.92, 0.82)
const C_INK := Color(0.22, 0.17, 0.13)
const C_OWNED := Color(0.98, 0.78, 0.30)
const C_OK := Color(0.45, 0.80, 0.42)
const C_DIM := Color(0.55, 0.50, 0.44)
const C_RED := Color(0.86, 0.32, 0.25)

var sfx: Node = null
var is_open := false
var root: Control
var board: Control
var cards := {}          ## node id -> SkillCard
var reset_btn: Button
var _detail_id := ""
var _font: Font
var _dim: ColorRect
var _tip: Control        ## 설명 상자 (카드 위에 그림)


func _ready() -> void:
	layer = 20
	process_mode = Node.PROCESS_MODE_ALWAYS
	_font = UiFont.korean()
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	var th := Theme.new()
	th.default_font = _font
	root.theme = th
	root.visible = false
	add_child(root)
	_dim = ColorRect.new()
	_dim.color = Color(0, 0, 0, 0.6)
	_dim.set_anchors_preset(Control.PRESET_FULL_RECT)
	_dim.mouse_filter = Control.MOUSE_FILTER_STOP
	root.add_child(_dim)
	board = Control.new()
	board.size = DESIGN
	board.mouse_filter = Control.MOUSE_FILTER_STOP
	board.draw.connect(_draw_board)
	root.add_child(board)
	for n in Skills.nodes:
		var c := SkillCard.new()
		c.node_id = n["id"]
		c.tree = self
		c.size = CARD
		c.position = card_pos(n)
		c.pressed.connect(_on_card_pressed.bind(n["id"]))
		c.mouse_entered.connect(_show_detail.bind(n["id"]))
		c.mouse_exited.connect(_hide_detail.bind(n["id"]))
		c.focus_entered.connect(_show_detail.bind(n["id"]))
		board.add_child(c)
		cards[n["id"]] = c
	reset_btn = Button.new()
	reset_btn.text = "  초기화"
	reset_btn.icon = _reset_icon()
	reset_btn.position = Vector2(BOARD.end.x - 170, BOARD.position.y + 16)
	reset_btn.size = Vector2(140, 44)
	reset_btn.add_theme_font_size_override("font_size", 18)
	reset_btn.pressed.connect(_on_reset)
	reset_btn.mouse_entered.connect(_show_detail.bind("_reset"))
	reset_btn.focus_entered.connect(_show_detail.bind("_reset"))
	reset_btn.mouse_exited.connect(_hide_detail.bind("_reset"))
	board.add_child(reset_btn)
	_tip = Control.new()
	_tip.size = DESIGN
	_tip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_tip.draw.connect(_draw_tip)
	board.add_child(_tip)
	Skills.changed.connect(_refresh)
	get_viewport().size_changed.connect(_fit)
	_fit()


func _fit() -> void:
	## 판 전체가 화면 안에 들어오도록 비율 유지 배율 + 가운데 정렬
	var vs := get_viewport().get_visible_rect().size
	var k := minf(vs.x / DESIGN.x, vs.y / DESIGN.y)
	board.scale = Vector2(k, k)
	board.position = ((vs - DESIGN * k) * 0.5).floor()


func card_pos(n: Dictionary) -> Vector2:
	var tier := int(n["tier"])
	var y: float = ROW_Y[tier]
	if n["branch"] == "final":
		var finals := Skills.nodes.filter(func(m): return m["branch"] == "final")
		var i := finals.find(n)
		var cx := COL_X0 + COL_W * 2.5
		return Vector2(cx + (i - 1) * 150.0 - CARD.x * 0.5, y)
	var col := branch_index(n["branch"])
	var same := Skills.nodes.filter(func(m): return m["branch"] == n["branch"] and int(m["tier"]) == tier)
	var i := same.find(n)
	var cx := COL_X0 + COL_W * (col + 0.5)
	var off := 0.0 if same.size() == 1 else (i - (same.size() - 1) * 0.5) * 96.0
	return Vector2(cx + off - CARD.x * 0.5, y)


func branch_index(b: String) -> int:
	var br: Array = Skills.data["branches"]
	for i in br.size():
		if br[i]["id"] == b:
			return i
	return -1


# ── 열기 / 닫기 ─────────────────────────────────────

func _input(event: InputEvent) -> void:
	# Tab 은 GUI 포커스 이동에도 쓰이므로 GUI 보다 먼저 받는다
	if event.is_action_pressed("skill_tree"):
		set_open(not is_open)
		get_viewport().set_input_as_handled()
	elif is_open and event.is_action_pressed("ui_cancel"):
		set_open(false)
		get_viewport().set_input_as_handled()


func set_open(on: bool) -> void:
	is_open = on
	root.visible = on
	get_tree().paused = on
	if DisplayServer.get_name() != "headless":
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE if on else Input.MOUSE_MODE_CAPTURED
	if on:
		_fit()
		_refresh()
		var first := _first_focus()
		if first != null:
			first.grab_focus()
	opened_changed.emit(on)


func _first_focus() -> Control:
	for n in Skills.nodes:
		if Skills.can_buy(n["id"]) == "ok":
			return cards[n["id"]]
	return cards[Skills.nodes[0]["id"]]


# ── 사기 / 초기화 ────────────────────────────────────

func _on_card_pressed(id: String) -> void:
	if Skills.buy(id):
		_play("place")
	else:
		_play("lock")
		cards[id].shake()
	_show_detail(id)


func _on_reset() -> void:
	if not Skills.reset_allowed:
		_play("lock")
		_show_detail("_reset")
		return
	Skills.reset()
	_play("undo")
	_show_detail("_reset")


func _play(s: String) -> void:
	if sfx != null:
		sfx.play(s)


func _refresh() -> void:
	reset_btn.disabled = not Skills.reset_allowed
	for id in cards:
		cards[id].queue_redraw()
	board.queue_redraw()
	_tip.queue_redraw()


func _show_detail(id: String) -> void:
	_detail_id = id
	_tip.queue_redraw()


func _hide_detail(id: String) -> void:
	# 마우스가 떠나면 설명을 닫는다. 패드 포커스가 남아 있으면 그 카드 설명으로
	if _detail_id != id:
		return
	var f := board.get_viewport().gui_get_focus_owner()
	_detail_id = ""
	for k in cards:
		if cards[k] == f and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			_detail_id = k
	_tip.queue_redraw()


# ── 그리기 ──────────────────────────────────────────

func _draw_board() -> void:
	var b := board
	# 코르크판 + 나무 테두리 + 점무늬
	b.draw_rect(BOARD.grow(10), Color(0.36, 0.24, 0.14))
	b.draw_rect(BOARD, C_CORK)
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 900:
		var p: Vector2 = BOARD.position + Vector2(rng.randf() * BOARD.size.x, rng.randf() * BOARD.size.y)
		b.draw_circle(p, rng.randf_range(0.8, 2.2), Color(C_CORK_DARK, 0.5))
	# 머리: SP
	var sp_c := BOARD.position + Vector2(48, 40)
	SkillIcons.draw_icon(b, "coin", sp_c, 26.0, C_OWNED)
	b.draw_string(_font, sp_c + Vector2(34, 13), str(Skills.sp), HORIZONTAL_ALIGNMENT_LEFT, -1, 36, C_PAPER)
	b.draw_string(_font, sp_c + Vector2(34 + 24 * str(Skills.sp).length() + 12, 11), "SP", HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color(C_PAPER, 0.75))
	# 갈래 머리
	var br: Array = Skills.data["branches"]
	for i in br.size():
		var cx := COL_X0 + COL_W * (i + 0.5)
		var hy := 116.0
		b.draw_rect(Rect2(cx - 90, hy - 20, 180, 34), Color(C_CORK_DARK, 0.65))
		SkillIcons.draw_icon(b, br[i]["icon"], Vector2(cx - 62, hy - 3), 14.0, C_PAPER)
		b.draw_string(_font, Vector2(cx - 44, hy + 4), br[i]["name"], HORIZONTAL_ALIGNMENT_LEFT, 130, 18, C_PAPER)
	# 단계 표시 (왼쪽): 단계 숫자 + 개방 조건 (부지 n 완성)
	for tier in [1, 2, 3, 4]:
		var y: float = ROW_Y[tier] + CARD.y * 0.5
		var lx := BOARD.position.x + 40
		var label: String = ["", "I", "II", "III", "★"][tier]
		b.draw_string(_font, Vector2(lx - 14, y + 2), label, HORIZONTAL_ALIGNMENT_CENTER, 28, 24, C_PAPER)
		var g := Skills.gate_plots(tier)
		if g > 0:
			var locked := Skills.plots_done < g
			var col := Color(C_PAPER, 0.85) if locked else Color(C_OK, 0.9)
			SkillIcons.draw_icon(b, "house", Vector2(lx - 6, y + 26), 8.0, col)
			b.draw_string(_font, Vector2(lx + 6, y + 32), str(g), HORIZONTAL_ALIGNMENT_LEFT, -1, 15, col)
	# 연결선: 아래 단계 → 다음 단계
	for n in Skills.nodes:
		var tier := int(n["tier"])
		if tier < 2 or n["branch"] == "final":
			continue
		var to: Vector2 = card_pos(n) + Vector2(CARD.x * 0.5, 0)
		for m in Skills.nodes:
			if m["branch"] == n["branch"] and int(m["tier"]) == tier - 1:
				var from: Vector2 = card_pos(m) + Vector2(CARD.x * 0.5, CARD.y)
				var lit := Skills.level(m["id"]) > 0
				b.draw_line(from, to, Color(C_OWNED, 0.9) if lit else Color(C_PAPER, 0.35), 3.0 if lit else 2.0, true)


func _draw_tip() -> void:
	## 카드 옆 설명 상자: 이름, 설명 + 지금 → 다음 수치, 비용, 레벨, 상태
	if _detail_id == "":
		return
	var b := _tip
	var anchor: Rect2
	var title := ""
	var line := ""
	var right := ""
	var msg := ""
	var col := C_INK
	var icon := ""
	if _detail_id == "_reset":
		anchor = Rect2(reset_btn.position, reset_btn.size)
		icon = "reset"
		title = "초기화 (무료)"
		line = "찍은 스킬을 모두 지우고 쓴 SP %d 을(를) 돌려받습니다" % Skills.spent()
		if not Skills.reset_allowed:
			msg = "작업장 안에서만 초기화할 수 있음"
			col = C_RED
	else:
		var id: String = _detail_id
		var n: Dictionary = Skills.by_id[id]
		anchor = Rect2(card_pos(n), CARD)
		icon = n["icon"]
		title = n["name"]
		var lv := Skills.level(id)
		var mx := Skills.max_level(id)
		line = n["desc"]
		if n.has("labels"):  # 단계별 설명 (예: 현장 수거함 "24개 · 30초")
			var lb: Array = n["labels"]
			var now_l: String = "없음" if lv == 0 else String(lb[lv - 1])
			line += ("\n지금 %s  →  다음 %s" % [now_l, lb[lv]]) if lv < mx else ("\n지금 %s (최대)" % now_l)
		elif n.has("stat") and n.has("unit"):
			var unit: String = n["unit"]
			var now := _fmt(Skills.node_value(id, lv)) + unit
			line += ("\n지금 %s  →  다음 %s" % [now, _fmt(Skills.node_value(id, lv + 1)) + unit]) if lv < mx else ("\n지금 %s (최대)" % now)
		right = "Lv %d / %d" % [lv, mx]
		var st := Skills.can_buy(id)
		msg = {"ok": "누르면 배움 (SP %d)" % Skills.cost(id), "max": "최대 레벨", "sp": "SP 부족 (필요 %d)" % Skills.cost(id),
				"prereq": "아래 단계를 먼저 배워야 함", "gate": "부지 %d 완성 후 열림" % Skills.gate_plots(int(n["tier"])),
				"pending": "준비 중 (%s 에서 추가)" % str(n.get("pending", ""))}[st]
		col = C_OK.darkened(0.3) if st == "ok" else (C_INK if st == "max" else C_RED)
	var lines := line.split("\n")
	var w := 330.0
	var h := 64.0 + lines.size() * 22.0 + (24.0 if msg != "" else 0.0)
	# 카드 오른쪽, 넘치면 왼쪽. 위아래도 판 안으로
	var pos := Vector2(anchor.end.x + 12, anchor.position.y)
	if pos.x + w > BOARD.end.x:
		pos.x = anchor.position.x - w - 12
	pos.y = clampf(pos.y, BOARD.position.y + 8, BOARD.end.y - h - 8)
	var r := Rect2(pos, Vector2(w, h))
	b.draw_rect(Rect2(r.position + Vector2(4, 5), r.size), Color(0, 0, 0, 0.35))
	b.draw_rect(r, Color(C_PAPER, 0.98))
	b.draw_rect(r, Color(C_INK, 0.5), false, 1.5)
	var x := r.position.x + 16
	var y := r.position.y + 30
	SkillIcons.draw_icon(b, icon, Vector2(x + 12, y - 7), 13.0, C_INK)
	b.draw_string(_font, Vector2(x + 36, y), title, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, C_INK)
	if right != "":
		b.draw_string(_font, Vector2(r.end.x - 90, y), right, HORIZONTAL_ALIGNMENT_LEFT, -1, 15, Color(C_INK, 0.7))
	for i in lines.size():
		b.draw_string(_font, Vector2(x, y + 28 + i * 22), lines[i], HORIZONTAL_ALIGNMENT_LEFT, w - 32, 16, Color(C_INK, 0.85))
	if msg != "":
		b.draw_string(_font, Vector2(x, y + 28 + lines.size() * 22 + 6), msg, HORIZONTAL_ALIGNMENT_LEFT, w - 32, 16, col)


static func _fmt(v: float) -> String:
	return str(int(v)) if is_equal_approx(v, roundf(v)) else ("%.2f" % v).rstrip("0")


func _reset_icon() -> Texture2D:
	var img := Image.create(24, 24, false, Image.FORMAT_RGBA8)
	img.fill(Color(0, 0, 0, 0))
	for i in 40:
		var a := -PI * 0.15 + TAU * 0.8 * i / 39.0
		for w in [-1, 0, 1]:
			var p: Vector2 = Vector2(12, 12) + Vector2(cos(a), sin(a)) * (8 + w * 0.6)
			img.set_pixel(clampi(int(p.x), 0, 23), clampi(int(p.y), 0, 23), Color.WHITE)
	for k in 5:
		img.set_pixel(19 - k, 5 + k / 2, Color.WHITE)
		img.set_pixel(19, 5 + k, Color.WHITE)
	return ImageTexture.create_from_image(img)


# ── 카드 ─────────────────────────────────────────────

class SkillCard extends Button:
	var node_id := ""
	var tree: Node = null
	var _shake := 0.0

	func _init() -> void:
		flat = true
		focus_mode = Control.FOCUS_ALL
		process_mode = Node.PROCESS_MODE_ALWAYS

	func shake() -> void:
		_shake = 0.3

	func _process(dt: float) -> void:
		if _shake > 0.0:
			_shake = maxf(0.0, _shake - dt)
			queue_redraw()

	func _draw() -> void:
		var st := Skills.can_buy(node_id)
		var lv := Skills.level(node_id)
		var mx := Skills.max_level(node_id)
		var n: Dictionary = Skills.by_id[node_id]
		var off := Vector2(sin(_shake * 60.0) * 4.0 * _shake / 0.3, 0)
		var r := Rect2(off, size)
		var pending := st == "pending"
		var paper := Color(0.96, 0.92, 0.82) if not pending else Color(0.72, 0.68, 0.62)
		# 그림자 + 종이 + 압정
		draw_rect(Rect2(r.position + Vector2(3, 4), r.size), Color(0, 0, 0, 0.3))
		draw_rect(r, paper)
		if lv > 0:
			draw_rect(Rect2(r.position, Vector2(r.size.x, 6)), Color(0.98, 0.78, 0.30))
		var pin := Color(0.86, 0.32, 0.25) if lv > 0 else Color(0.55, 0.5, 0.44)
		draw_circle(r.position + Vector2(r.size.x * 0.5, 2), 5.0, pin)
		# 테두리: 살 수 있으면 초록, 포커스면 굵게
		var border := Color(0.22, 0.17, 0.13, 0.35)
		var bw := 1.5
		if st == "ok":
			border = Color(0.30, 0.66, 0.30)
			bw = 3.0
		elif lv >= mx:
			border = Color(0.85, 0.62, 0.15)
			bw = 3.0
		if has_focus() or is_hovered():
			border = border.lightened(0.15) if st == "ok" else Color(0.22, 0.17, 0.13)
			bw += 1.5
		draw_rect(r, border, false, bw)
		# 아이콘
		var ink := Color(0.22, 0.17, 0.13) if (lv > 0 or st == "ok") else Color(0.22, 0.17, 0.13, 0.45)
		SkillIcons.draw_icon(self, n["icon"], r.position + Vector2(r.size.x * 0.5, 38), 20.0, ink)
		# 레벨 점
		var pw := 12.0
		var px := r.position.x + r.size.x * 0.5 - (mx - 1) * pw * 0.5
		for i in mx:
			var c := Vector2(px + i * pw, r.position.y + 70)
			if i < lv:
				draw_circle(c, 4.5, Color(0.98, 0.70, 0.18))
			draw_arc(c, 4.5, 0, TAU, 16, Color(0.22, 0.17, 0.13, 0.7), 1.2, true)
		# 비용 (오른쪽 아래) 또는 준비 중 자물쇠
		var font: Font = get_theme_default_font()
		if pending:
			SkillIcons.draw_icon(self, "lock", r.position + Vector2(r.size.x - 14, r.size.y - 13), 7.0, Color(0.22, 0.17, 0.13, 0.7))
		elif lv < mx:
			var cc := r.position + Vector2(r.size.x - 15, r.size.y - 12)
			draw_circle(cc, 9.0, Color(0.98, 0.78, 0.30) if st == "ok" else Color(0.75, 0.70, 0.62))
			draw_string(font, cc + Vector2(-5, 5), str(Skills.cost(node_id)), HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(0.22, 0.17, 0.13))
		if st in ["prereq", "gate"] and lv == 0:
			SkillIcons.draw_icon(self, "lock", r.position + Vector2(13, r.size.y - 13), 7.0, Color(0.22, 0.17, 0.13, 0.6))
