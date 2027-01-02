"""Explicit Blender subprocess boundary. No shell, arbitrary expression or script argument."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from snapshot_validation import validate_snapshot
from contracts import Blocked, MAX_SCENE, differences, digest, finite_json, finding, read_json, regular, report

LIMITS = ["Selected scene and view layer, single frame, viewport depsgraph; render-time geometry can differ.",
          "AABB overlap is a broad-phase candidate, not contact or penetration. Geometry Nodes component bounds do not cover all generated geometry; no whole-set AABB is claimed.",
          "Mesh fingerprints cover coordinates, topology and face material indices; modern Curves include offsets and supported POINT/CURVE attribute values. No complete scene equivalence is claimed.",
          "Node-cost reports direct output-connected volume candidates and parent-scoped viewport instance counts only; nominal dimensions are not occupancy, bytes, render time or visual equivalence.",
          "Visual likeness, material appearance, export behavior and animation are not verified."]
HELPER = Path(__file__).with_name("blender_worker.py").resolve()


def call(args, config):
    exe = shutil.which(args.blender)
    if not exe: raise Blocked("Blender executable unavailable")
    if not (1<=args.threads<=16 and 1<=args.timeout<=600):
        raise Blocked("threads must be 1..16 and subprocess timeout 1..600 seconds")
    with tempfile.TemporaryDirectory(prefix="unslop-check-") as d:
        directory=Path(d)
        output = directory/"result.json"; request=directory/"request.json"
        request.write_text(finite_json(dict(config,result=str(output))),encoding="utf-8")
        # Native Blender needs a small OS/runtime context, not the host's account tokens.
        keep={"PATH","HOME","USERPROFILE","SYSTEMROOT","WINDIR","SYSTEMDRIVE","COMSPEC",
              "PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA","APPDATA","LOCALAPPDATA",
              "TMPDIR","TEMP","TMP","LANG","LANGUAGE","TZ","OCIO","LD_LIBRARY_PATH",
              "DYLD_LIBRARY_PATH","DISPLAY","WAYLAND_DISPLAY","XDG_RUNTIME_DIR"}
        env={k:v for k,v in os.environ.items() if k.upper() in keep or k.startswith("LC_")}
        env.update({"BLENDER_USER_CONFIG":str(directory/"config"),"BLENDER_USER_SCRIPTS":str(directory/"scripts"),
                    "BLENDER_USER_EXTENSIONS":str(directory/"extensions"),"PYTHONNOUSERSITE":"1"})
        cmd=[str(Path(exe).resolve()),"--background","--factory-startup","--disable-autoexec","-noaudio","--threads",str(args.threads),
             "--python-exit-code","29","--python",str(HELPER),"--",str(request)]
        r=subprocess.run(cmd,timeout=args.timeout,env=env,cwd=d,stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
        if r.returncode or not output.is_file(): raise Blocked(f"background worker unavailable or failed (exit {r.returncode})")
        r=read_json(output)
        if not r.get("ok"): raise Blocked(str(r.get("error","Blender rejected operation")))
        return r["data"]


def snapshot(args, path, names=(), frame=None):
    if frame is not None and not (-1048574<=frame<=1048574): raise Blocked("frame out of Blender range")
    path=regular(path,MAX_SCENE,".blend")
    sha=digest(path)
    data=call(args,{"op":"inspect","source":str(path),"frame":frame,"objects":list(names),"scene":getattr(args,"scene",None),"view_layer":getattr(args,"view_layer",None),"node_cost":getattr(args,"node_cost",False)})
    if sha!=digest(path): raise Blocked("scene bytes changed while inspecting")
    return dict(data,source_sha256=sha)


def inspect(args):
    d=snapshot(args,args.file,args.object,args.frame)
    findings=[]
    for name,obj in d["objects"].items():
        if obj.get("bounds_scope"):
            witness = {"world_bounds":"NOT_VERIFIED", "bounds_scope":obj["bounds_scope"]}
            if obj["type"] == "MESH":
                witness["mesh_vertices"] = obj["evaluated"]["vertices"]
            findings.append(finding("BU-18","OBSERVED",name,witness,"Inspect geometry-set components; measured component geometry does not establish complete output bounds."))
        if obj["type"]!="MESH": continue
        mesh=obj["evaluated"]
        if len(obj["owners"])>1: findings.append(finding("BU-14","OBSERVED",name,{"data":obj["data"],"owners":obj["owners"]},"Determine whether the edit is local or shared before touching mesh data."))
        if obj["original"]["geometry_sha256"]!=mesh["geometry_sha256"]: findings.append(finding("BU-12","OBSERVED",name,{"original":obj["original"]["vertices"],"evaluated":mesh["vertices"]},"Inspect the modifier stack against the intended delivery geometry."))
        if mesh["boundary_edges"] or mesh["overused_edges"] or mesh["loose_edges"]:
            findings.append(finding("BU-01","OBSERVED",name,{k:mesh[k] for k in ("boundary_edges","overused_edges","loose_edges")},"Establish whether this object is required to be a closed solid."))
        if mesh["same_winding_pairs"]:
            findings.append(finding("BU-02","SUSPECTED",name,{"same_winding_pairs":mesh["same_winding_pairs"]},"Inspect intentional seams, culling and the hard-light pass."))
    return report("snapshot","PARTIAL" if incomplete_geometry(d) else "REVIEW" if findings else "PASS","blender.background",Path(args.file).name,d,findings,LIMITS)


def make_plan(d,target):
    item=d["objects"].get(target,{})
    if item.get("type")!="MESH" or len(item.get("owners",[]))<2 or item["library_linked"]:
        raise Blocked("target must be a local object with mesh data shared by other objects")
    return {"kind":"remediation_plan","action":"make_mesh_single_user","source_sha256":d["source_sha256"],
            "scene":d["scene"],"frame":d["frame"],"target":target,"old_data":item["data"],
            "owners":item["owners"],"write_set":[[target,"data"]],
            "preserve":["all inventoried objects, transforms, geometry, materials, scene settings and other bindings"],
            "allowed":["target binds a new local mesh ID","mesh-owner lists reflect the split"],
            "unknown":["unmeasured Blender properties","appearance outside the tested view layer and frame"],
            "accept":["reopen candidate; verify exact owner partition, unchanged geometry and no other snapshot differences"],
            "rollback":"Keep the source; discard the candidate. Never replace the original."}


def plan(args):
    return make_plan(snapshot(args,args.file,[args.object]),args.object)


def incomplete_geometry(d):
    if "view_layer" not in d or "subframe" not in d:
        return True  # legacy report has no complete evaluated-time witness
    for item in d["objects"].values():
        if "instance_type" not in item or item.get("bounds_scope") or any(m["type"] == "NODES" and m["viewport"]
                                            for m in item["modifiers"]):
            return True  # including legacy reports of a Geometry Nodes carrier
        if item["type"] == "CURVES" and any(k not in item or item[k]["unmeasured"]
                                           for k in ("curves_original", "curves_evaluated")):
            return True
        cost = item.get("node_cost")
        if cost and (cost["viewport_instance_types"] is None or any(
                group["status"] != "OBSERVED" or group["nested_groups_unexpanded"]
                or any(grid["nominal_cells"] is None for grid in group["volume_cube_candidates"])
                for group in cost["direct_groups"].values())):
            return True
    return False


def compare(a,b):
    if any(r.get("kind")!="snapshot" or r.get("status") not in ("PASS","REVIEW","PARTIAL") for r in (a,b)):
        raise Blocked("compare requires two completed or partial snapshot reports")
    x,y=a["data"],b["data"]
    for d in (x,y):
        validate_snapshot(d)
    for k in ("scene","frame","blender"):
        if k not in x or k not in y or x[k]!=y[k]: raise Blocked("incomparable snapshots: "+k)
    if any(x.get(k) != y.get(k) for k in ("view_layer","depsgraph_mode","subframe","node_cost_scope")):
        raise Blocked("incomparable evaluation contexts; recapture both snapshots with the same view layer, subframe and probe options")
    if set(x["objects"])!=set(y["objects"]): raise Blocked("different object sets; declare creation/deletion as a separate review")
    changes=differences({k:v for k,v in x.items() if k!="source_sha256"},{k:v for k,v in y.items() if k!="source_sha256"})
    return report("delta","REVIEW" if changes else "PARTIAL" if incomplete_geometry(x) or incomplete_geometry(y) or any(r["status"]=="PARTIAL" for r in (a,b)) else "PASS","snapshot.compare",x["scene"],
                  {"before_sha256":x["source_sha256"],"after_sha256":y["source_sha256"],"changes":changes},limits=LIMITS)


def isolate(args):
    if not args.approve: raise Blocked("--approve is required to create a new .blend")
    p=read_json(args.plan)
    if not isinstance(p,dict) or not isinstance(p.get("target"),str): raise Blocked("invalid remediation plan")
    src=regular(args.file,MAX_SCENE,".blend")
    out=Path(args.output).expanduser().absolute()
    if out.parent.resolve()!=src.parent or out.suffix.lower()!=".blend" or out.is_symlink() or out.exists():
        raise Blocked("output must be an unused .blend filename in the same directory as the source")
    before=snapshot(args,src)
    if incomplete_geometry(before):
        raise Blocked("instance, geometry-set or other unmeasured output requires a separately reviewed ownership plan")
    if p!=make_plan(before,p["target"]): raise Blocked("plan is stale or outside the approved operation")
    fd,tmp=tempfile.mkstemp(prefix=".unslop-candidate-",suffix=".blend",dir=src.parent); os.close(fd)
    staging=Path(tmp)
    try:
        op=call(args,{"op":"isolate","source":str(src),"target":p["target"],"out":str(staging)})
        after=snapshot(args,staging)
        x,y=before["objects"],after["objects"]; target=p["target"]
        if before["source_sha256"]!=digest(src): raise Blocked("original changed during transaction")
        if set(x)!=set(y) or op["new_data"]==op["old_data"] or op["owners"]!=p["owners"]:
            raise Blocked("ownership transaction mismatch")
        expected={**before,"objects":{k:dict(v) for k,v in x.items()},"source_sha256":after["source_sha256"]}
        for name in op["owners"]:
            expected["objects"][name]["owners"]=[target] if name==target else [n for n in op["owners"] if n!=target]
        expected["objects"][target]["data"]=op["new_data"]
        if differences(expected,after): raise Blocked("unexpected semantic delta; candidate not delivered")
        delta=compare({"kind":"snapshot","status":"PASS","data":before},{"kind":"snapshot","status":"PASS","data":after})
        # Atomic, exclusive publication: races and existing outputs must never be overwritten.
        os.link(staging,out)
        return report("regression_verdict","PASS","blender.reopen",out.name,
                      {"operation":"make_mesh_single_user","original_sha256":before["source_sha256"],
                       "candidate_sha256":after["source_sha256"],"changes":delta["data"]["changes"],
                       "technical":"PASS","visual":"NOT_VERIFIED","source_unchanged":True},limits=LIMITS)
    finally:
        staging.unlink(missing_ok=True)
