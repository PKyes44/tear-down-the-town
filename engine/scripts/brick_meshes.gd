class_name BrickMeshes
## bricks.glb 에서 종류별 메쉬(LOD0)를 꺼낸다. 블록 종류마다 메쉬 1개 (CLAUDE.md 6장).

const GLB := "res://assets/bricks/bricks.glb"
static var _meshes := {}


static func get_mesh(type: String) -> Mesh:
	if _meshes.is_empty():
		var scene: PackedScene = load(GLB)
		var root := scene.instantiate()
		for n in root.find_children("brick_*", "MeshInstance3D", true, false):
			_meshes[String(n.name)] = (n as MeshInstance3D).mesh
		root.free()
	return _meshes.get("brick_" + type)
