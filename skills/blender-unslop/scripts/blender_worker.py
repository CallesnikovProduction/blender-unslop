"""Trusted helper. Run only via the launcher, in a fresh background Blender."""
import hashlib
import itertools
import json
import math
import struct
import sys
from pathlib import Path
import bpy
from mathutils import Vector

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from curve_probe import fingerprint as curve_fingerprint
from node_cost import measure_nodes


def geometry(mesh, cache, budget):
    key = mesh.as_pointer()
    if key in cache:
        return cache[key]
    size = len(mesh.vertices) + len(mesh.edges) + len(mesh.loops)
    if size > 750000 or budget[0] < size:
        raise ValueError("geometry budget exceeded; narrow the object selection")
    budget[0] -= size
    h = hashlib.sha256()
    for v in mesh.vertices:
        coords = tuple(v.co)
        if not all(math.isfinite(c) for c in coords): raise ValueError("non-finite vertex")
        h.update(struct.pack("<3f", *coords))
    for edge in mesh.edges: h.update(struct.pack("<2I", *edge.vertices))
    count = [0] * len(mesh.edges)
    orient = [0] * len(mesh.edges)
    nominal_triangles = 0
    for poly in mesh.polygons:
        nominal_triangles += max(0, poly.loop_total - 2)
        h.update(struct.pack("<II?", poly.loop_total,poly.material_index,poly.use_smooth))
        loop_ids = poly.loop_indices
        for i, lid in enumerate(loop_ids):
            lp = mesh.loops[lid]
            a = lp.vertex_index
            b = mesh.loops[loop_ids[(i+1)%len(loop_ids)]].vertex_index
            count[lp.edge_index] += 1
            orient[lp.edge_index] += 1 if a < b else -1
            h.update(struct.pack("<II", a,lp.edge_index))
    result = {"vertices": len(mesh.vertices), "edges":len(mesh.edges), "faces":len(mesh.polygons),
              "nominal_triangles":nominal_triangles,
              "boundary_edges":count.count(1),"loose_edges":count.count(0),
              "overused_edges":sum(x>2 for x in count),
              "same_winding_pairs":sum(n==2 and abs(s)==2 for n,s in zip(count,orient)),
              "geometry_sha256":h.hexdigest(),
              "uv_names":[uv.name for uv in mesh.uv_layers],
              "attributes":[[a.name,a.domain,a.data_type] for a in mesh.attributes]}
    cache[key] = result
    return result


def flat(matrix):
    return [float(c) for row in matrix for c in row]


def bounds(obj):
    corners = [obj.matrix_world @ Vector(c) for c in obj.bound_box]
    return [[float(f(c[i] for c in corners)) for i in range(3)] for f in (min,max)]


def inspect_scene(names, frame, scene_name=None, layer_name=None, node_cost=False):
    if len(bpy.data.objects)>16384: raise ValueError("object inventory exceeds inspection budget")
    window = bpy.context.window
    if scene_name is not None:
        if scene_name not in bpy.data.scenes:
            raise ValueError("unknown scene")
        window.scene = bpy.data.scenes[scene_name]
    scene = bpy.context.scene
    if layer_name is not None:
        if layer_name not in scene.view_layers:
            raise ValueError("unknown view layer in selected scene")
        window.view_layer = scene.view_layers[layer_name]
    layer = bpy.context.view_layer
    if frame is not None: scene.frame_set(frame, subframe=0.0)
    by_name = {}
    for obj in layer.objects:
        by_name.setdefault(obj.name, []).append(obj)
    if not names: names = sorted(by_name)
    if not names or len(names)>128: raise ValueError("select 1 through 128 scene objects")
    if len(names)!=len(set(names)): raise ValueError("duplicate object selection")
    for name in names:
        if name not in by_name: raise ValueError("selected object is absent from the selected view layer")
        if len(by_name[name]) != 1: raise ValueError("ambiguous object name in selected view layer: "+name)
    selected = {n:by_name[n][0] for n in names}
    layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    if dep.scene != scene or dep.view_layer != layer:
        raise ValueError("evaluated context does not match requested scene and view layer")
    if bpy.app.autoexec_fail:
        raise ValueError("auto-execution was disabled and Blender reports a blocked evaluation; do not trust fallback values")
    evaluated_ids = {ob.original.as_pointer() for ob in dep.objects}
    for name,obj in selected.items():
        if obj.as_pointer() not in evaluated_ids or not obj.evaluated_get(dep).is_evaluated:
            raise ValueError("selected object is not evaluated in this view layer: "+name)
        for datablock in (obj, obj.data, getattr(obj.data,"shape_keys",None)):
            anim = getattr(datablock,"animation_data",None)
            if anim and any(not fc.driver.is_valid for fc in anim.drivers):
                raise ValueError("selected data has an invalid driver: "+name)
    cost = measure_nodes(dep, selected.values()) if node_cost else {}
    owners = {}
    for o in bpy.data.objects:
        if o.type in {"MESH","CURVES"}: owners.setdefault(o.data.as_pointer(),[]).append(o.name)
    objects = {}; cache = {}; budget = [3000000]
    curve_cache = {}; curve_budget = [32_000_000]
    for name in sorted(names):
        obj = selected[name]
        obj_eval = obj.evaluated_get(dep)
        has_nodes = any(m.type == "NODES" and m.show_viewport for m in obj.modifiers)
        generates_instances = obj.instance_type != "NONE"
        data = {"type":obj.type,"instance_type":obj.instance_type,"parent":obj.parent.name if obj.parent else None,
                "data":obj.data.name if obj.data else None,"matrix_world":flat(obj_eval.matrix_world),
                "world_bounds":bounds(obj_eval) if not (has_nodes or generates_instances) and obj.type in {"MESH","CURVE","FONT","SURFACE","META","CURVES"} else None,
                "hide_render":obj.hide_render, "collections":sorted(c.name for c in obj.users_collection),
                "modifiers":[{"name":m.name,"type":m.type,"viewport":m.show_viewport,"render":m.show_render} for m in obj.modifiers],
                "materials":[s.material.name if s.material else None for s in obj.material_slots]}
        if obj.type == "MESH":
            data["owners"] = sorted(owners[obj.data.as_pointer()])
            data["library_linked"] = bool(obj.library or obj.data.library or obj.override_library or obj.data.override_library)
            data["original"] = geometry(obj.data,cache,budget)
            data["evaluated"] = geometry(obj_eval.data,cache,budget)
        if name in cost:
            data["node_cost"] = cost[name]
        if has_nodes:
            # Blender's mesh component is not the complete evaluated geometry set,
            # even with nonzero vertices; generated instances may lie far outside it.
            # An optional instance inventory does not establish their full bounds.
            types = cost.get(name, {}).get("viewport_instance_types") or {}
            nonmesh = ((obj.type == "MESH" and not data["evaluated"]["vertices"])
                       or any(t != "MESH" for t in types))
            data["world_bounds"] = None
            data["bounds_scope"] = ("UNKNOWN_NON_MESH_COMPONENTS" if nonmesh
                                    else "UNKNOWN_GEOMETRY_SET_COMPONENTS")
        if generates_instances and not has_nodes:
            data["bounds_scope"] = "UNKNOWN_INSTANCE_COMPONENTS"
        if obj.type == "CURVES":
            data["owners"] = sorted(owners[obj.data.as_pointer()])
            data["curves_original"] = curve_fingerprint(obj.data,curve_cache,curve_budget)
            data["curves_evaluated"] = curve_fingerprint(obj_eval.data,curve_cache,curve_budget)
        objects[name] = data
    pairs = []
    for (a,x),(b,y) in itertools.combinations(objects.items(),2):
        p,q=x["world_bounds"],y["world_bounds"]
        if p and q and all(p[0][i]<=q[1][i] and q[0][i]<=p[1][i] for i in range(3)):
            if len(pairs)>=2048: raise ValueError("too many broad-phase pairs; narrow the scope")
            pairs.append([a,b])
    r=scene.render
    return {**({"node_cost_scope":"direct-volume-v1"} if node_cost else {}),
            "blender":bpy.app.version_string,"scene":scene.name,"view_layer":layer.name,"depsgraph_mode":dep.mode,"frame":scene.frame_current,"subframe":scene.frame_subframe,
            "engine":r.engine,"resolution":[r.resolution_x,r.resolution_y,r.resolution_percentage],
            "camera":scene.camera.name if scene.camera else None,"scene_range":[scene.frame_start,scene.frame_end],
            "world":scene.world.name if scene.world else None,"view_transform":scene.view_settings.view_transform,
            "unit_system":scene.unit_settings.system,"unit_scale":scene.unit_settings.scale_length,
            "objects":objects,"aabb_candidates":pairs}


def run(args):
    if args["op"]=="hello":
        return {"blender":bpy.app.version_string,"background":bpy.app.background,"embedded_bpy":True}
    bpy.ops.wm.open_mainfile(filepath=args["source"],load_ui=False,use_scripts=False)
    if args["op"]=="inspect":
        return inspect_scene(args["objects"],args["frame"],args.get("scene"),args.get("view_layer"),args.get("node_cost",False))
    if args["op"]!="isolate": raise ValueError("unknown worker operation")
    name=args["target"]
    obj=bpy.context.scene.objects.get(name)
    if not obj or obj.type!="MESH" or obj.data.users<2: raise ValueError("expected shared mesh")
    if obj.library or obj.data.library or obj.override_library or obj.data.override_library:
        raise ValueError("linked or overridden IDs are outside the write contract")
    if obj.data.shape_keys or obj.data.animation_data:
        raise ValueError("animated mesh data requires a separate ownership plan")
    if len(bpy.data.scenes)!=1 or any(o.library or o.override_library for o in bpy.data.objects):
        raise ValueError("copy operation supports a single local scene without library overrides")
    if len(bpy.data.objects)!=len(bpy.context.scene.objects):
        raise ValueError("unlinked or out-of-scene objects require a wider preservation contract")
    if len(bpy.context.view_layer.objects) != len(bpy.context.scene.objects):
        raise ValueError("excluded objects require a wider preservation contract")
    before=inspect_scene([],None)
    other=before["objects"][name]["owners"]
    if len(other)<2 or obj.data.users!=len(other): raise ValueError("unexpected mesh users; no write")
    if len(bpy.data.libraries): raise ValueError("linked libraries require a separate contract")
    old=obj.data
    obj.data=old.copy()
    new_name=obj.data.name
    # Save beside the source. Relative links keep the same base; no resource is packed or deleted.
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=args["out"],check_existing=True,relative_remap=False,copy=True)
    return {"old_data":old.name,"new_data":new_name,"owners":other}


if __name__ == "__main__":
    cfg=Path(sys.argv[sys.argv.index("--")+1])
    args=json.loads(cfg.read_text())
    try:
        payload={"ok":True,"data":run(args)}
    except Exception as exc:
        payload={"ok":False,"error":str(exc)}
    Path(args["result"]).write_text(json.dumps(payload, allow_nan=False),encoding="utf-8")
