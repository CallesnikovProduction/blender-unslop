import json
from pathlib import Path
import tempfile
import unittest
from test_product import BLENDER, ROOT, cli, native, sha

@unittest.skipUnless(BLENDER,"Blender executable unavailable")
class EvaluationContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory();cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name);native(ROOT/"fixtures/evaluation_factory.py",cls.root)

    def snapshot(self,name,obj,*args,allowed=(0,)):
        path=self.root/(name+".blend");before=sha(path)
        _,r=cli("--threads",1,"inspect",path,"--object",obj,*args,allowed=allowed)
        self.assertEqual(before,sha(path))
        dest=self.root/(name+"-"+obj+".json");dest.write_text(json.dumps(r))
        return dest,r

    def test_mismatched_subframes_and_legacy_scope(self):
        pa,a=self.snapshot("a","Moving");pb,b=self.snapshot("b","Moving")
        self.assertEqual([a["data"]["subframe"],b["data"]["subframe"]],[.25,.75])
        cli("compare",pa,pb,allowed=(2,))
        pa,a=self.snapshot("a","Moving","--frame",1)
        pb,b=self.snapshot("b","Moving","--frame",1)
        self.assertEqual(a["data"]["subframe"],0)
        self.assertEqual(cli("compare",pa,pb,allowed=(0,))[1]["status"],"PASS")
        del a["data"]["subframe"];pa.write_text(json.dumps(a))
        self.assertEqual(cli("compare",pa,pa,allowed=(0,))[1]["status"],"PARTIAL")
        cli("compare",pa,pb,allowed=(2,))

    def test_instance_carriers_and_status(self):
        for obj,kind in (("Assembly","COLLECTION"),("Emitter","VERTS")):
            pa,a=self.snapshot("a",obj,"--frame",1)
            pb,b=self.snapshot("b",obj,"--frame",1)
            row=a["data"]["objects"][obj]
            self.assertEqual(row["instance_type"],kind)
            self.assertEqual(row["bounds_scope"],"UNKNOWN_INSTANCE_COMPONENTS")
            self.assertIsNone(row["world_bounds"])
            self.assertEqual(cli("compare",pa,pb,allowed=(0,))[1]["status"],"PARTIAL")
        pa,a=self.snapshot("a","Moving","--frame",1)
        for status in ("BLOCKED","FAIL","PARTIAL"):
            a["status"]=status;pa.write_text(json.dumps(a))
            r=cli("compare",pa,pa,allowed=(0,) if status=="PARTIAL" else (2,))[1]
            self.assertEqual(r["status"],"PARTIAL" if status=="PARTIAL" else "BLOCKED")

    def test_unevaluated_ambiguous_and_blocked_driver(self):
        for file,obj in (("hidden","Moving"),("ambiguous","Cargo"),("blocked","Actuator")):
            _,r=self.snapshot(file,obj,"--frame",1,allowed=(2,))
            self.assertEqual(r["status"],"BLOCKED")
        _,r=self.snapshot("safe","Actuator","--frame",1)
        self.assertAlmostEqual(r["data"]["objects"]["Actuator"]["matrix_world"][3],3.0)

    def test_isolation_refuses_unmeasured_instanced_scene(self):
        src=self.root/"a.blend"
        plan=cli("--threads",1,"plan-isolate",src,"--object","Moving",allowed=(0,))[1]
        path=self.root/"plan.json";path.write_text(json.dumps(plan))
        output=self.root/"not-delivered.blend"
        before=sha(src)
        _,refusal=cli("--threads",1,"isolate-mesh",src,"--plan",path,"--output",output,"--approve",allowed=(2,))
        self.assertIn("unmeasured output",refusal["data"]["reason"])
        self.assertFalse(output.exists())
        self.assertEqual(sha(src),before)

    def test_failed_upstream_driver_never_trusts_child_fallback(self):
        _,good=self.snapshot("upstream-good","Mounted","--frame",1)
        self.assertAlmostEqual(good["data"]["objects"]["Mounted"]["matrix_world"][11],4.0)
        _,bad=self.snapshot("upstream-broken","Mounted","--frame",2,allowed=(2,))
        self.assertIn("invalid driver",bad["data"]["reason"])

    def test_observed_empty_mesh_has_no_phantom_aabb(self):
        src=self.root/"a.blend"
        _,r=cli("--threads",1,"inspect",src,"--frame",1,
                "--object","Moving","--object","EmptyMesh",allowed=(0,))
        self.assertIsNone(r["data"]["objects"]["EmptyMesh"]["world_bounds"])
        self.assertEqual(r["data"]["objects"]["EmptyMesh"]["evaluated"]["vertices"],0)
        self.assertEqual(r["data"]["aabb_candidates"],[])
