"""Validate the readback contract before comparing external snapshots."""
import math
import re
from contracts import Blocked


def validate_snapshot(d):
    def require(cond):
        if not cond: raise Blocked("malformed or incomplete snapshot")
    def text(x): return type(x) is str and bool(x)
    def num(x): return type(x) in (int,float) and math.isfinite(x)
    def integers(x,n): return type(x) is list and len(x)==n and all(type(i) is int for i in x)
    def seq(x): return type(x) is list and all(text(i) for i in x)
    def sha(x): return text(x) and re.fullmatch("[0-9a-f]{64}",x)
    def vec(x,n): return type(x) is list and len(x)==n and all(num(i) for i in x)
    req=("scene","frame","blender","source_sha256","camera","scene_range","world","view_transform","unit_scale","unit_system","resolution","engine","objects","aabb_candidates")
    require(type(d) is dict and all(k in d for k in req))
    require(sha(d['source_sha256']) and all(text(d[k]) for k in ('blender','scene','engine','view_transform','unit_system')))
    require(type(d['frame']) is int and integers(d['scene_range'],2) and integers(d['resolution'],3))
    require(all(d[k] is None or text(d[k]) for k in ('world','camera')) and num(d['unit_scale']))
    if "view_layer" in d or "depsgraph_mode" in d:
        require(text(d.get("view_layer")) and d.get("depsgraph_mode") == "VIEWPORT")
    if "subframe" in d:
        require(num(d["subframe"]) and 0 <= d["subframe"] < 1)
    require(d.get("node_cost_scope","direct-volume-v1") == "direct-volume-v1")
    objs=d['objects'];require(type(objs) is dict and 0<len(objs)<=128)
    require(type(d['aabb_candidates']) is list and all(seq(p) and len(p)==2 and all(n in objs for n in p) for p in d['aabb_candidates']))
    for name,o in objs.items():
        require(text(name) and type(o) is dict and all(k in o for k in ('data','type','parent','matrix_world','world_bounds','hide_render','collections','modifiers','materials')))
        require(text(o['type']) and vec(o['matrix_world'],16) and type(o['hide_render']) is bool and seq(o['collections']))
        require(all(o[k] is None or text(o[k]) for k in ('data','parent')))
        bounds=o['world_bounds'];require(bounds is None or (type(bounds) is list and len(bounds)==2 and all(vec(v,3) for v in bounds)))
        require(type(o['materials']) is list and all(x is None or text(x) for x in o['materials']))
        require(type(o['modifiers']) is list and all(type(m) is dict and text(m.get("name")) and text(m.get("type")) and all(type(m.get(k)) is bool for k in ('viewport','render')) for m in o['modifiers']))
        if "instance_type" in o:
            require(o["instance_type"] in ("NONE","VERTS","FACES","COLLECTION"))
        if "bounds_scope" in o:
            scope = o["bounds_scope"]
            require(bounds is None and (
                scope in ("UNKNOWN_NON_MESH_COMPONENTS","UNKNOWN_GEOMETRY_SET_COMPONENTS")
                and any(m["type"]=="NODES" and m["viewport"] for m in o["modifiers"])
                or scope=="UNKNOWN_INSTANCE_COMPONENTS" and o.get("instance_type") in ("VERTS","FACES","COLLECTION")))
        if o.get("instance_type","NONE")!="NONE":
            require("bounds_scope" in o)
        if "node_cost" in o:
            cost=o["node_cost"]
            require("node_cost_scope" in d and type(cost) is dict and type(cost.get("direct_groups")) is dict)
            types=cost.get("viewport_instance_types")
            require("viewport_instance_types" in cost and (types is None or (type(types) is dict and all(text(k) and type(v) is int and v>=0 for k,v in types.items()))))
            for group in cost["direct_groups"].values():
                require(type(group) is dict and group.get("status") in ("OBSERVED","NOT_VERIFIED"))
                if group["status"]=="NOT_VERIFIED":
                    require(text(group.get("reason"))); continue
                require(type(group.get("nested_groups_unexpanded")) is bool and type(group.get("volume_cube_candidates")) is list)
                for candidate in group["volume_cube_candidates"]:
                    require(type(candidate) is dict and text(candidate.get("node")))
                    dims=candidate.get("socket_dimensions")
                    require(type(dims) is list and len(dims)==3 and all(v is None or type(v) is int for v in dims))
                    require("nominal_cells" in candidate and candidate["nominal_cells"]==(math.prod(dims) if all(v is not None and v>0 for v in dims) else None))
        if o['type']=='CURVES' and ("view_layer" in d or "curves_original" in o or "curves_evaluated" in o):
            require(seq(o.get("owners")) and name in o["owners"])
            for key in ("curves_original","curves_evaluated"):
                c = o.get(key); require(type(c) is dict and sha(c.get("offsets_sha256")))
                require(all(type(c.get(f)) is int and c[f]>=0 for f in ("points","curves")))
                attrs = c.get("attributes"); unknown = c.get("unmeasured")
                require(type(attrs) is dict and seq(unknown) and set(unknown)<=set(attrs))
                for attr,a in attrs.items():
                    require(text(attr) and type(a) is dict and text(a.get("domain")) and text(a.get("type")))
                    require(type(a.get("count")) is int and a["count"]>=0)
                    require((attr in unknown and "sha256" not in a) or (attr not in unknown and sha(a.get("sha256"))))
        if o['type']!='MESH': continue
        require(text(o['data']) and (bounds is not None or "bounds_scope" in o or o.get("evaluated",{}).get("vertices")==0) and seq(o.get('owners')) and name in o['owners'] and type(o.get('library_linked')) is bool)
        for k in ('original','evaluated'):
            m=o.get(k); require(type(m) is dict and sha(m.get('geometry_sha256')))
            require(all(type(m.get(v)) is int and m[v]>=0 for v in ('vertices','edges','faces','boundary_edges','loose_edges','overused_edges','same_winding_pairs')))
            if "nominal_triangles" in m:
                require(type(m["nominal_triangles"]) is int and m["nominal_triangles"]>=0)
            require(seq(m.get('uv_names')) and type(m.get('attributes')) is list and all(seq(a) and len(a)==3 for a in m['attributes']))

    require(all(objs[n]["world_bounds"] is not None and not objs[n].get("bounds_scope") for pair in d["aabb_candidates"] for n in pair))
