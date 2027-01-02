"""Check an expert case ledger without treating the author's interpretation as machine truth."""
from pathlib import Path
import re
from contracts import Blocked, MAX_SCENE, digest, read_json, regular, report


def verify_case(file):
    file=regular(file,2<<20,".json")
    c=read_json(file)
    def need(x,msg):
        if not x: raise Blocked("case: "+msg)
    def pathlist(v): return isinstance(v,list) and all(isinstance(p,list) and p and all(type(k) is str and k for k in p) for p in v)
    need(isinstance(c,dict),"expected an object")
    need(isinstance(c.get("class_id"),str) and re.fullmatch(r"BU-(0[1-9]|1[0-9]|20)",c["class_id"]),"invalid defect class")
    for k in ("case_id","intent","target","cause","rollback"):
        need(type(c.get(k)) is str and bool(c[k].strip()),"missing "+k)
    for k in ("allowed_paths","protected_paths"):
        need(pathlist(c.get(k)) and len(c[k])>0,"missing "+k)
    need(type(c.get("visual_required")) is bool,"visual_required must be explicit")
    need(set(c)==set("case_id class_id intent target cause rollback allowed_paths protected_paths visual_required changes evidence checks".split()),"unknown or missing case field")
    need(type(c.get("changes")) is list and len(c["changes"])<=256,"changes must be a bounded actual-delta list")
    need(isinstance(c.get("evidence"),list) and len(c["evidence"])<=64,"invalid evidence list")
    need(isinstance(c.get("checks"),list) and len(c["checks"])<=128,"invalid checks")
    files={}; total=0
    for e in c["evidence"]:
        need(type(e) is dict and set(e)=={"id","file","sha256"},"invalid evidence fields")
        key=e["id"]; loc=Path(e["file"])
        need(type(key) is str and key and key not in files,"duplicate or missing evidence id")
        need(not loc.is_absolute() and bool(loc.parts) and ".." not in loc.parts,"evidence must be relative to the case directory")
        resolved=(file.parent/loc).resolve()
        need(resolved.is_relative_to(file.parent),"evidence outside case directory")
        q=regular(file.parent/loc,MAX_SCENE)
        total+=q.stat().st_size; need(total<=MAX_SCENE,"evidence exceeds combined 512 MiB budget")
        need(re.fullmatch("[0-9a-f]{64}",e["sha256"]),"invalid evidence digest")
        if digest(q)!=e["sha256"]:
            return report("case_verdict","FAIL","case.ledger",c["case_id"],{"verdict":"HOLD","stale_evidence":key},limits=["Recollect the declared evidence."])
        files[key]=q
    roles={"before","cause","after","guard","visual"}
    seen={k:[] for k in roles}
    for check in c["checks"]:
        need(type(check) is dict and set(check)=={"role","result","note","evidence"},"invalid check fields")
        need(check["role"] in roles and check["result"] in ("PASS","FAIL","NOT_VERIFIED","NO_GAIN"),"invalid check role or result")
        need(check["result"]!="NO_GAIN" or check["role"]=="visual","NO_GAIN is a visual observation only")
        need(type(check["note"]) is str and check["note"].strip(),"missing observation")
        ids=check["evidence"];need(isinstance(ids,list) and all(i in files for i in ids),"unknown evidence ID")
        need(check["result"]=="NOT_VERIFIED" or ids,"verified checks require evidence")
        seen[check["role"]].append(check)
    unexpected=[]
    for change in c["changes"]:
        need(type(change) is dict and set(change)=={"path","before","after"},"invalid change fields")
        keys=change["path"]
        need(pathlist([keys]) and "before" in change and "after" in change and change["before"]!=change["after"],"invalid measured change")
        if keys not in c["allowed_paths"] or any(keys[:len(p)]==p or p[:len(keys)]==keys for p in c["protected_paths"]):
            unexpected.append(keys)
    regression=bool(unexpected or any(ch["result"]=="FAIL" for ch in seen["guard"]+seen["visual"]))
    required={"before":"FAIL","cause":"PASS","after":"PASS","guard":"PASS"}
    if c["visual_required"]: required["visual"]="PASS"
    missing=[r for r,expected in required.items() if not seen[r] or any(ch["result"]!=expected for ch in seen[r])]
    imagesets={r:{c_id for obj in seen[r] for c_id in obj['evidence']} for r in ("before","after")}
    # Different IDs for the same bytes do not count as separate observations.
    by_id={e['id']:e['sha256'] for e in c['evidence']}
    before_d={by_id[i] for i in imagesets['before']}; after_d={by_id[i] for i in imagesets['after']}
    if not before_d or not (after_d-before_d):missing.append("distinct_after_evidence")
    if not c["changes"]: missing.append("measured_delta")
    if any(ch["result"]=="NO_GAIN" for ch in seen["visual"]): missing.append("visual_benefit")
    state="REGRESSION_DETECTED" if regression else "HOLD" if missing else "EVIDENCE_COMPLETE"
    status="FAIL" if regression else "PARTIAL" if missing else "PASS"
    return report("case_verdict",status,"case.ledger",c["case_id"],
                  {"verdict":state,"unmet":missing,"unexpected_paths":unexpected,"evidence_count":len(files)},
                  limits=["Checks evidence bytes, declared results and exact allowed paths, not authorship, completeness of the observed scene delta or the truth of an artistic judgment. Independent review still decides acceptance."])
