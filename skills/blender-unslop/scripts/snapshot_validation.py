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
    objs=d['objects'];require(type(objs) is dict and 0<len(objs)<=128)
    require(type(d['aabb_candidates']) is list and all(seq(p) and len(p)==2 and all(n in objs for n in p) for p in d['aabb_candidates']))
    for name,o in objs.items():
        require(text(name) and type(o) is dict and all(k in o for k in ('data','type','parent','matrix_world','world_bounds','hide_render','collections','modifiers','materials')))
        require(text(o['type']) and vec(o['matrix_world'],16) and type(o['hide_render']) is bool and seq(o['collections']))
        require(all(o[k] is None or text(o[k]) for k in ('data','parent')))
        bounds=o['world_bounds'];require(bounds is None or (type(bounds) is list and len(bounds)==2 and all(vec(v,3) for v in bounds)))
        require(type(o['materials']) is list and all(x is None or text(x) for x in o['materials']))
        require(type(o['modifiers']) is list and all(type(m) is dict and text(m.get("name")) and text(m.get("type")) and all(type(m.get(k)) is bool for k in ('viewport','render')) for m in o['modifiers']))
        if o['type']!='MESH': continue
        require(text(o['data']) and bounds is not None and seq(o.get('owners')) and name in o['owners'] and type(o.get('library_linked')) is bool)
        for k in ('original','evaluated'):
            m=o.get(k); require(type(m) is dict and sha(m.get('geometry_sha256')))
            require(all(type(m.get(v)) is int and m[v]>=0 for v in ('vertices','edges','faces','boundary_edges','loose_edges','overused_edges','same_winding_pairs')))
            require(seq(m.get('uv_names')) and type(m.get('attributes')) is list and all(seq(a) and len(a)==3 for a in m['attributes']))
