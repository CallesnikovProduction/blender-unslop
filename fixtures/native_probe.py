"""Independent QA oracle: imported by a clean Blender process; no file writes."""
import json
import bpy


def main():
    scene = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    records = {}
    for name in ("Editable", "Protected", "Evaluated", "IntendedSheet", "Solo"):
        obj = scene.objects[name]
        original = obj.data
        evaluated = obj.evaluated_get(deps)
        transient = evaluated.to_mesh()
        try:
            records[name] = {
                "original": len(original.vertices),
                "evaluated": len(transient.vertices),
                "vertices": [list(v.co) for v in original.vertices],
                "position": list(obj.location),
                "mesh": original.name,
                "users": original.users,
            }
        finally:
            evaluated.to_mesh_clear()
    mesh=scene.objects["Editable"].data
    peer=scene.objects["Protected"].data
    before_peer=float(peer.vertices[0].co.x)
    mesh.vertices[0].co.x += 0.5
    records["Editable"]["induced_peer_dx"]=float(peer.vertices[0].co.x)-before_peer
    # In-memory counterfactual only. Exit without saving.
    print("QA_RECORD:" + json.dumps(records, sort_keys=True))


if __name__ == "__main__":
    main()
