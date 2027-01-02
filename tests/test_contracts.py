"""Optional JSON Schema cross-check of actual outputs; no service dependencies."""
import ast
import json
from pathlib import Path
import unittest

from test_product import ROOT, cli

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None


class PublicContracts(unittest.TestCase):
    def test_python_parses_without_loading_it(self):
        files=[*sorted((ROOT/"skills").rglob("*.py")),*sorted((ROOT/"fixtures").glob("*.py")),
               *sorted((ROOT/"tests").glob("*.py"))]
        for path in files:
            with self.subTest(path=str(path.relative_to(ROOT))): ast.parse(path.read_bytes(),filename=path.name)

    @unittest.skipUnless(Draft202012Validator,"optional jsonschema unavailable")
    def test_schema_meta_and_example(self):
        home=ROOT/"skills/blender-unslop"
        for p in (home/"schemas").glob("*.json"):
            Draft202012Validator.check_schema(json.loads(p.read_text()))
        c=json.loads((home/"schemas/case.json").read_text())
        sample=json.loads((home/"examples/ownership/case.json").read_text())
        Draft202012Validator(c).validate(sample)
        report=cli("verify-case",home/"examples/ownership/case.json",allowed=(0,))[1]
        self.assertEqual(report["data"]["verdict"],"EVIDENCE_COMPLETE")
        validator=Draft202012Validator(json.loads((home/"schemas/contracts.json").read_text()))
        validator.validate(report)
        self.assertFalse(validator.is_valid({**report,"data":{}}))
        self.assertFalse(validator.is_valid({**report,"data":{**report["data"],"verdict":"REGRESSION_DETECTED"}}))
        for impossible in ({"unmet":["visual"]},{"unexpected_paths":[["obj","position"]]},
                           {"evidence_count":"2"},{"evidence_count":0},{"stale_evidence":"before"}):
            self.assertFalse(validator.is_valid({**report,"data":{**report["data"],**impossible}}))
        stale={**report,"status":"FAIL","data":{"verdict":"HOLD","stale_evidence":"before"}}
        validator.validate(stale)
        partial={**report,"status":"PARTIAL","data":{**report["data"],"verdict":"HOLD","unmet":["visual"]}}
        validator.validate(partial)

    @unittest.skipUnless(Draft202012Validator,"optional jsonschema unavailable")
    def test_availability_and_source_output_validate(self):
        home=ROOT/"skills/blender-unslop"; validate=Draft202012Validator(json.loads((home/"schemas/contracts.json").read_text())).validate
        validate(cli("--blender","does-not-exist-qa","capabilities",allowed=(0,))[1])
        validate(cli("review-python",home/"scripts/unslop.py",allowed=(0,))[1])
