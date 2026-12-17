extends Node3D
## 하이라이트 겹그림: 종류별 MultiMesh 를 필요할 때만 채운다 (보통 수십 개 이하).
## set_layer(name, entries) 로 층(name)마다 따로 관리하고 합쳐서 그린다.
##   entry = {"field": BrickField, "id": int, "color": Color, "shake": float, "pulse": float (기본 1)}

const SHADER := preload("res://shaders/overlay.gdshader")

var _layers := {}     ## name -> Array[entry]
var _mmi := {}        ## type -> MultiMeshInstance3D
var _mat: ShaderMaterial
var _dirty := false


func _ready() -> void:
	_mat = ShaderMaterial.new()
	_mat.shader = SHADER


func set_layer(name: String, entries: Array) -> void:
	if entries.is_empty():
		_layers.erase(name)
	else:
		_layers[name] = entries
	_dirty = true


func clear_layer(name: String) -> void:
	if _layers.has(name):
		_layers.erase(name)
		_dirty = true


func count() -> int:
	var n := 0
	for k in _layers:
		n += _layers[k].size()
	return n


func ids_in(name: String) -> Array[int]:
	var out: Array[int] = []
	for e in _layers.get(name, []):
		out.append(e["id"])
	return out


func _process(_dt: float) -> void:
	if _dirty:
		_rebuild()


func _rebuild() -> void:
	_dirty = false
	var by_type := {}
	for k in _layers:
		for e in _layers[k]:
			var f: BrickField = e["field"]
			if not f.blocks.has(e["id"]):
				continue
			by_type.get_or_add(f.blocks[e["id"]]["type"], []).append(e)
	for t in _mmi:
		if not by_type.has(t):
			(_mmi[t] as MultiMeshInstance3D).multimesh.instance_count = 0
	for t in by_type:
		var arr: Array = by_type[t]
		var mmi: MultiMeshInstance3D = _mmi.get(t)
		if mmi == null:
			mmi = MultiMeshInstance3D.new()
			var mm := MultiMesh.new()
			mm.transform_format = MultiMesh.TRANSFORM_3D
			mm.use_colors = true
			mm.use_custom_data = true
			mm.mesh = BrickMeshes.get_mesh(t)
			mmi.multimesh = mm
			mmi.material_override = _mat
			mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			add_child(mmi)
			_mmi[t] = mmi
		var mm2 := mmi.multimesh
		mm2.instance_count = arr.size()
		for i in arr.size():
			var e: Dictionary = arr[i]
			var f: BrickField = e["field"]
			mm2.set_instance_transform(i, f.global_transform * f.instance_transform_of(e["id"]))
			mm2.set_instance_color(i, e["color"])
			mm2.set_instance_custom_data(i, Color(e.get("shake", 0.0), e.get("pulse", 1.0), 0, 0))
