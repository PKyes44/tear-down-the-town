extends MeshInstance3D
## 조준한 블록의 외곽선 (칸 상자 12모서리).

const GROW := 0.006

var _im := ImmediateMesh.new()


func _ready() -> void:
	mesh = _im
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(1.0, 0.97, 0.85)
	m.vertex_color_use_as_albedo = false
	material_override = m
	cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	visible = false


func show_block(field: BrickField, id: int) -> void:
	_im.clear_surfaces()
	if field == null or id < 0:
		visible = false
		return
	var box := field.block_global_aabb(id).grow(GROW)
	var c: Array[Vector3] = []
	for i in 8:
		c.append(box.get_endpoint(i))
	_im.surface_begin(Mesh.PRIMITIVE_LINES)
	for e in [[0, 1], [2, 3], [4, 5], [6, 7], [0, 2], [1, 3], [4, 6], [5, 7], [0, 4], [1, 5], [2, 6], [3, 7]]:
		_im.surface_add_vertex(c[e[0]])
		_im.surface_add_vertex(c[e[1]])
	_im.surface_end()
	visible = true
