class_name Bricks
## 블록 규격 상수와 격자 → 월드 변환. 원본: blender/lib/grid.py, aging.py (CLAUDE.md 6장).
##
## 좌표: 데이터 (x, y, layer) → Godot (X, Y, Z) = (x * GX, layer * GL, -y * GX).
## Blender(Z-up)의 +y 가 glTF/Godot 의 -Z 가 되기 때문이다. 메쉬 원점 = rot 0 기준 최소 모서리.

const GX := 0.19   # 가로 1칸 (m)
const GL := 0.228  # 1단 높이 (m)

## 종류 → (w, d) 칸 수 (rot 0 기준). grid.py SHAPES 와 같아야 한다.
const SHAPES := {
	"1x1": Vector2i(1, 1), "1x2": Vector2i(1, 2), "1x3": Vector2i(1, 3), "1x4": Vector2i(1, 4),
	"1x6": Vector2i(1, 6), "2x2": Vector2i(2, 2), "2x3": Vector2i(2, 3), "2x4": Vector2i(2, 4),
	"2x6": Vector2i(2, 6),
	"slope": Vector2i(2, 2), "slope12": Vector2i(1, 2), "slope_inv": Vector2i(2, 2),
	"arch": Vector2i(1, 4), "arch6": Vector2i(1, 6), "column": Vector2i(1, 1),
}

## view_plot.py 와 같은 낡음 값.
const DIRT_SRGB := Color(0.36, 0.31, 0.25)
const MOSS_SRGB := Color(0.30, 0.42, 0.18)
const RUIN_DESAT := 0.45  ## 인게임 폐허 채도 낮춤 (2026-12-17 "더 폐허·오물" 요청으로 0.35→0.45)

const MUD_HEIGHT := 0.9  ## 이 높이(m) 아래 블록에 진흙이 튄다 (원래 자리 기준)

static var _palette := {}


static func seed_of(field_key: String, id: int) -> float:
	## 블록 고유 seed (0..1): 셰이더 무늬·명도. 들거나 옮겨도 같은 값이라 모양이 그대로다
	return float(abs(hash(field_key + ":" + str(id))) % 4096) / 4096.0


static func mud_of(bottom_y: float) -> float:
	return 1.0 - smoothstep(0.0, MUD_HEIGHT, bottom_y)


static func palette_color(name: String) -> Color:
	## 팔레트 이름 → linear 색. 원본 HEX 는 data/palette.json (palette.py 에서 생성).
	if _palette.is_empty():
		var txt := FileAccess.get_file_as_string("res://data/palette.json")
		var d: Dictionary = JSON.parse_string(txt)
		for k in d:
			_palette[k] = Color.html(d[k]).srgb_to_linear()
	return _palette.get(name, Color.MAGENTA)


static func local_to_world_cell(type: String, pos: Vector3i, rot: int, lx: int, ly: int) -> Vector2i:
	## grid.Block._local_to_world 와 같다. 회전 후에도 pos 가 최소 모서리.
	var s: Vector2i = SHAPES[type]
	match rot:
		0: return Vector2i(pos.x + lx, pos.y + ly)
		90: return Vector2i(pos.x + (s.y - 1 - ly), pos.y + lx)
		180: return Vector2i(pos.x + (s.x - 1 - lx), pos.y + (s.y - 1 - ly))
		_: return Vector2i(pos.x + ly, pos.y + (s.x - 1 - lx))


static func cells(type: String, pos: Vector3i, rot: int) -> Array[Vector2i]:
	var s: Vector2i = SHAPES[type]
	var out: Array[Vector2i] = []
	for lx in s.x:
		for ly in s.y:
			out.append(local_to_world_cell(type, pos, rot, lx, ly))
	return out


static func footprint_rot(type: String, rot: int) -> Vector2i:
	var s: Vector2i = SHAPES[type]
	return s if rot % 180 == 0 else Vector2i(s.y, s.x)


static func instance_transform(type: String, pos: Vector3i, rot: int) -> Transform3D:
	## view_plot.place_real 과 같은 오프셋: 회전 후 메쉬가 pos 칸부터 차도록 민다.
	var s: Vector2i = SHAPES[type]
	var off: Vector2i
	match rot:
		0: off = Vector2i(0, 0)
		90: off = Vector2i(s.y, 0)
		180: off = Vector2i(s.x, s.y)
		_: off = Vector2i(0, s.x)
	var basis := Basis(Vector3.UP, deg_to_rad(rot))
	var origin := Vector3((pos.x + off.x) * GX, pos.z * GL, -(pos.y + off.y) * GX)
	return Transform3D(basis, origin)


static func cell_aabb(type: String, pos: Vector3i, rot: int) -> AABB:
	## 블록이 차지하는 칸 상자 (필드 로컬 좌표, m). 콜리전·하이라이트용.
	var f := footprint_rot(type, rot)
	var mn := Vector3(pos.x * GX, pos.z * GL, -(pos.y + f.y) * GX)
	return AABB(mn, Vector3(f.x * GX, GL, f.y * GX))


static func _h(v: Array) -> float:
	## aging._h 결정적 해시 (0..1). 32비트 연산을 그대로 옮겼다.
	var x := 0
	for a in v:
		x = (x * 1000003 + int(a) * 2654435761 + 97) & 0xFFFFFFFF
	x ^= x >> 13
	x = (x * 1274126177) & 0xFFFFFFFF
	x ^= x >> 16
	return float(x) / float(0xFFFFFFFF)


static func moss_amount(pos: Vector3i, max_layer: int) -> float:
	## aging.moss_amount: 낮은 층에 많이, 덩어리진 얼룩.
	var low := maxf(0.0, 1.0 - pos.z / maxf(1.0, max_layer * 0.5))
	var n := _h([pos.x / 3, pos.y / 3, pos.z / 2])
	return clampf(low * (0.5 + n) - 0.15, 0.0, 0.85)
