extends MeshInstance3D
## 조준한 블록의 외곽선 (칸 상자 12모서리).

const GROW := 0.006

var _im := ImmediateMesh.new()
var _mat: StandardMaterial3D


func _ready() -> void:
	mesh = _im
	_mat = StandardMaterial3D.new()
	_mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat.albedo_color = Color(1.0, 0.97, 0.85)
	material_override = _mat
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visible = false


func show_block(field: BrickField, id: int) -> void:
	if field == null or id < 0:
		_im.clear_surfaces()
		visible = false
		return
	show_box(field.block_global_aabb(id))


func show_box(aabb: AABB) -> void:
	_im.clear_surfaces()
	var box := aabb.grow(GROW)
	var c: Array[Vector3] = []
	for i in 8:
		c.append(box.get_endpoint(i))
	_im.surface_begin(Mesh.PRIMITIVE_LINES)
	for e in [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]]:
		_im.surface_add_vertex(c[e[0]])
		_im.surface_add_vertex(c[e[1]])
	_im.surface_end()
	visible = true


func set_color(c: Color) -> void:
	_mat.albedo_color = c
