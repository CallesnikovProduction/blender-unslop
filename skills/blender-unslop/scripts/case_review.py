"""Check an expert case ledger without treating the author's interpretation as machine truth."""
from pathlib import Path
import re
from contracts import Blocked, MAX_SCENE, digest, json_equal, read_json, regular, report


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
    def overlap(a,b): return a[:len(b)]==b or b[:len(a)]==a
    need(not any(overlap(a,b) for a in c["allowed_paths"] for b in c["protected_paths"]),
         "allowed paths contradict protected paths; revise the write contract")
    need(type(c.get("visual_required")) is bool,"visual_required must be explicit")
    need(set(c)==set("case_id class_id intent target cause rollback allowed_paths protected_paths visual_required changes evidence checks".split()),"unknown or missing case field")
    need(type(c.get("changes")) is list and len(c["changes"])<=256,"changes must be a bounded actual-delta list")
    need(isinstance(c.get("evidence"),list) and len(c["evidence"])<=64,"invalid evidence list")
    need(isinstance(c.get("checks"),list) and len(c["checks"])<=128,"invalid checks")
    files={}; nonempty=set(); total=0
    for e in c["evidence"]:
        need(type(e) is dict and set(e)=={"id","file","sha256"},"invalid evidence fields")
        key=e["id"]; loc=Path(e["file"])
        need(type(key) is str and key and key not in files,"duplicate or missing evidence id")
        need(not loc.is_absolute() and bool(loc.parts) and ".." not in loc.parts,"evidence must be relative to the case directory")
        resolved=(file.parent/loc).resolve()
        need(resolved.is_relative_to(file.parent),"evidence outside case directory")
        q=regular(file.parent/loc,MAX_SCENE)
        size=q.stat().st_size
        total+=size; need(total<=MAX_SCENE,"evidence exceeds combined 512 MiB budget")
        if size: nonempty.add(key)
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
        need(check["result"]=="NOT_VERIFIED" or any(i in nonempty for i in ids),"verified checks require nonempty evidence")
        seen[check["role"]].append(check)
    unexpected=[]; observed=[]
    for change in c["changes"]:
        basic={"path","before","after"}
        present={"before_present","after_present"}
        need(type(change) is dict and set(change) in (basic,basic|present),"invalid change fields")
        keys=change["path"]
        need(pathlist([keys]),"invalid measured path")
        need(not any(overlap(keys,p) for p in observed),"duplicate or overlapping measured paths")
        observed.append(keys)
        if present <= change.keys():
            a,b=change["before_present"],change["after_present"]
            need(type(a) is bool and type(b) is bool and a != b
                 and (a or change["before"] is None) and (b or change["after"] is None),
                 "invalid measured presence change")
        else:
            need(not json_equal(change["before"],change["after"]),"invalid measured change")
        if keys not in c["allowed_paths"] or any(overlap(keys,p) for p in c["protected_paths"]):
            unexpected.append(keys)

    # A candidate judgment must cite nonempty evidence beyond baseline bytes.
    # A single paired artifact can support several roles; its content still needs review.
    by_id={e['id']:e['sha256'] for e in c['evidence'] if e['id'] in nonempty}
    def digests(check): return {by_id[i] for i in check["evidence"] if i in by_id}
    before_d=set().union(*(digests(ch) for ch in seen["before"]))
    after_d=set().union(*(digests(ch) for ch in seen["after"]))
    def observes_candidate(check): return bool(digests(check)-before_d)
    candidate_roles=seen["guard"]+seen["visual"]
    regression=bool(unexpected or any(ch["result"]=="FAIL" and observes_candidate(ch) for ch in candidate_roles))
    required={"before":"FAIL","cause":"PASS","after":"PASS","guard":"PASS"}
    if c["visual_required"]: required["visual"]="PASS"
    missing=[r for r,expected in required.items() if not seen[r] or any(ch["result"]!=expected for ch in seen[r])]
    if not before_d or not (after_d-before_d):missing.append("distinct_after_evidence")
    for role in ("after","guard","visual"):
        if any(ch["result"]!="NOT_VERIFIED" and not observes_candidate(ch) for ch in seen[role]):
            missing.append("candidate_"+role+"_evidence")
    if not c["changes"]: missing.append("measured_delta")
    if any(ch["result"]=="NO_GAIN" for ch in seen["visual"]): missing.append("visual_benefit")
    state="REGRESSION_DETECTED" if regression else "HOLD" if missing else "EVIDENCE_COMPLETE"
    status="FAIL" if regression else "PARTIAL" if missing else "PASS"
    return report("case_verdict",status,"case.ledger",c["case_id"],
                  {"verdict":state,"unmet":missing,"unexpected_paths":unexpected,"evidence_count":len(files)},
                  limits=["Checks evidence bytes, declared results and exact allowed paths, not authorship, completeness of the observed scene delta or the truth of an artistic judgment. Independent review still decides acceptance."])
