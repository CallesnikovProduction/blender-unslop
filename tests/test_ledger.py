"""Independent case integrity tests; not a judge of the photographed subject."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from test_product import cli


class CaseLedger(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        for name,data in [("before",b"control: fail"),("after",b"control: pass")]:
            (self.root/(name+".txt")).write_bytes(data)
        self.case={"class_id":"BU-10","case_id":"synthetic-bind","intent":"Preserve the rest pose",
                  "target":"Cuff","cause":"Declared simulated binding fault","rollback":"Discard copy",
                  "allowed_paths":[["Cuff","binding"]],"protected_paths":[["Hand","mesh"]],
                  "visual_required":True,"changes":[{"path":["Cuff","binding"],"before":"A","after":"B"}],
                  "evidence":[{"id":n,"file":n+".txt","sha256":hashlib.sha256((self.root/(n+".txt")).read_bytes()).hexdigest()}
                              for n in ("before","after")],
                  "checks":[{"role":r,"result":"FAIL" if r=="before" else "PASS","note":"Declared synthetic observation",
                             "evidence":["before" if r=="before" else "after"]} for r in ("before","cause","after","guard","visual")]}

    def review(self,allowed):
        p=self.root/"case.json";p.write_text(json.dumps(self.case))
        return cli("verify-case",p,allowed=allowed)[1]

    def test_complete_ledger_is_not_artistic_verification(self):
        r=self.review((0,))
        self.assertEqual(r["data"]["verdict"],"EVIDENCE_COMPLETE")
        self.assertIn("artistic",json.dumps(r["limits"]).lower())

    def test_missing_view_is_hold(self):
        self.case["checks"].pop()
        r=self.review((0,));self.assertEqual(r["data"]["verdict"],"HOLD")
        self.assertIn("visual",r["data"]["unmet"])

    def test_protected_child_is_regression(self):
        self.case["changes"].append({"path":["Hand","mesh","verts"],"before":6,"after":5})
        r=self.review((1,));self.assertEqual(r["data"]["verdict"],"REGRESSION_DETECTED")

    def test_stale_evidence_fails(self):
        (self.root/"after.txt").write_text("outdated")
        self.assertEqual(self.review((1,))["status"],"FAIL")

    def test_wrong_class_or_path_blocks(self):
        old=copy.deepcopy(self.case)
        self.case["class_id"]="BU-99";self.review((2,))
        self.case=old; self.case["evidence"][0]["file"]="../beyond.txt";self.review((2,))

    def test_renaming_baseline_not_after_evidence(self):
        self.case["evidence"][1].update(self.case["evidence"][0],id="after")
        r=self.review((0,));self.assertEqual(r["data"]["verdict"],"HOLD")
        self.assertIn("distinct_after_evidence",r["data"]["unmet"])

    def test_observed_visual_tie_is_neither_regression_nor_acceptance(self):
        v=self.case["checks"][-1]; v["result"]="NO_GAIN"
        r=self.review((0,))
        self.assertEqual((r["status"],r["data"]["verdict"]),("PARTIAL","HOLD"))
        self.assertIn("visual_benefit",r["data"]["unmet"])
        self.case["checks"][-2]["result"]="FAIL"
        self.assertEqual(self.review((1,))["data"]["verdict"],"REGRESSION_DETECTED")

    def test_no_gain_requires_visual_evidence(self):
        v=self.case["checks"][-1]; v["result"]="NO_GAIN"; v["evidence"]=[]
        self.assertEqual(self.review((2,))["status"],"BLOCKED")
        v["evidence"]=["after"]; v["role"]="guard"
        self.assertEqual(self.review((2,))["status"],"BLOCKED")

    def test_contradictory_changes_and_write_contract_are_blocked(self):
        base=copy.deepcopy(self.case)
        self.case["changes"].append({"path":["Cuff","binding"],"before":"A","after":"C"})
        self.review((2,))
        self.case=copy.deepcopy(base)
        self.case["allowed_paths"].append(["Hand","mesh","vertices"])
        self.review((2,))

    def test_each_candidate_check_needs_candidate_evidence(self):
        base=copy.deepcopy(self.case)
        for role in ("after","visual","guard"):
            self.case=copy.deepcopy(base)
            check=next(ch for ch in self.case["checks"] if ch["role"]==role)
            # Keep the original after check to exercise the pooled-digest loophole.
            self.case["checks"].append({**check,"evidence":["before"]})
            r=self.review((0,))
            self.assertEqual(r["data"]["verdict"],"HOLD")
            self.assertIn("candidate_"+role+"_evidence",r["data"]["unmet"])
        self.case=copy.deepcopy(base)
        visual=self.case["checks"][-1]
        visual["evidence"]=["before","after"]
        self.assertEqual(self.review((0,))["data"]["verdict"],"EVIDENCE_COMPLETE")

    def test_empty_and_nonfinite_evidence_cannot_complete_a_case(self):
        p=self.root/"before.txt";p.write_bytes(b"")
        self.case["evidence"][0]["sha256"]=hashlib.sha256(b"").hexdigest()
        self.review((2,))
        p.write_bytes(b"control: fail")
        self.case["evidence"][0]["sha256"]=hashlib.sha256(p.read_bytes()).hexdigest()
        self.case["changes"][0]["after"]=float("inf")
        case=self.root/"overflow.json"
        case.write_text(json.dumps(self.case).replace("Infinity","1e999"))
        cli("verify-case",case,allowed=(2,))

    def test_presence_and_boolean_changes(self):
        c=self.case["changes"][0]
        c.update(before=None,after=None,before_present=False,after_present=True)
        self.assertEqual(self.review((0,))["data"]["verdict"],"EVIDENCE_COMPLETE")
        c.pop("before_present");c.pop("after_present")
        c.update(before=False,after=0)
        self.assertEqual(self.review((0,))["data"]["verdict"],"EVIDENCE_COMPLETE")
