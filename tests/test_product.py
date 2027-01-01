"""Black-box CLI regression tests. Inputs and the independent oracle are synthetic."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/blender-unslop/scripts/unslop.py"
BLENDER = shutil.which("blender")
FACTORY = ROOT / "fixtures/scene_factory.py"
PROBE = ROOT / "fixtures/native_probe.py"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cli(*args, allowed=(0, 1, 2)):
    p = subprocess.run([sys.executable, str(CLI), *(str(a) for a in args)],
                       text=True, capture_output=True, timeout=100, check=False)
    if p.returncode not in allowed or "Traceback (" in p.stderr:
        raise AssertionError(f"{args[0]}: code {p.returncode}; stderr: {p.stderr[:500]}")
    try:
        report = json.loads(p.stdout)
    except ValueError as exc:
        raise AssertionError(f"{args[0]}: expected JSON; {p.stderr[:300]}") from exc
    return p.returncode, report


def native(script, *args, scene=None):
    cmd = [BLENDER, "--background", "--factory-startup", "--disable-autoexec",
           "--threads", "1", "--python-exit-code", "1"]
    if scene is not None:
        cmd.append(str(scene))
    return subprocess.run([*cmd, "--python", str(script), "--", *(str(a) for a in args)],
                          text=True, capture_output=True, timeout=90, check=True).stdout


def observe(scene):
    line = next(line for line in native(PROBE, scene=scene).splitlines() if line.startswith("QA_RECORD:"))
    return json.loads(line[len("QA_RECORD:"):])


def png(width=4, height=3):
    def chunk(name, data):
        return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
    scanlines = (b"\x00" + b"\x10\x20\x30"*width) * height
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b""))


@contextmanager
def file_with(name, data):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / name
        p.write_text(data, encoding="utf8")
        yield p


class StaticReview(unittest.TestCase):
    def test_simple_positive(self):
        with file_with("plain.py", "x = 1\n") as p:
            _, r = cli("review-python", p, allowed=(0,))
            self.assertEqual(r["findings"], [])
            self.assertIn("NOT_VERIFIED", json.dumps(r))

    def test_syntax_error(self):
        with file_with("broken.py", "def unfinished(\n") as p:
            _, r = cli("review-python", p, allowed=(1,))
            self.assertEqual(r["status"], "FAIL")

    def test_source_is_not_executed(self):
        with file_with("untrusted.py", "raise AssertionError('must never execute')\nimport bpy as b\nb.ops.object.delete()\n") as p:
            _, r = cli("review-python", p)
            self.assertIn("BU-17", {f["class_id"] for f in r["findings"]})

    @unittest.skipUnless(os.name=="posix","POSIX-only process environment witness")
    def test_native_worker_does_not_inherit_unrelated_variable(self):
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/"env-witness"
            exe.write_text("#!"+sys.executable+"\nimport json,os,sys\nfrom pathlib import Path\n"
                           "req=json.loads(Path(sys.argv[-1]).read_text())\n"
                           "Path(req['result']).write_text(json.dumps({'ok':True,'data':{'has_unrelated_env':'UNSLOP_QA_SENTINEL' in os.environ}}))\n")
            exe.chmod(0o700)
            # Deliberately harmless marker; only a boolean enters the test record.
            r=subprocess.run([sys.executable,str(CLI),"--blender",str(exe),"capabilities"],
                             capture_output=True,text=True,check=True,timeout=10,
                             env={**os.environ,"UNSLOP_QA_SENTINEL":"synthetic"})
            self.assertFalse(json.loads(r.stdout)["data"]["has_unrelated_env"])

    def test_non_python_refused(self):
        with file_with("input.txt", "x=1") as p:
            cli("review-python", p, allowed=(2,))

    def test_missing_blender_keeps_static_review(self):
        with file_with("ok.py", "x = 3") as p:
            cli("--blender", "no-such-blender--qa", "review-python", p, allowed=(0,))

    def test_empty_mesh_and_invalid_digest_not_a_passing_delta(self):
        malformed = {"kind":"snapshot","data":{"objects":{"Foo":{}},"source_sha256":"abc","scene":None,"blender":None,"frame":None}}
        with file_with("incomplete.json", json.dumps(malformed)) as p:
            cli("compare",p,p,allowed=(2,))

    def test_bad_snapshot_schema(self):
        with file_with("snap.json", '{"kind": "snapshot", "data":{"objects":null}}') as p:
            cli("compare", p, p, allowed=(2,))


@unittest.skipUnless(BLENDER, "Blender executable unavailable")
class NativeRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.work.cleanup)
        cls.root = Path(cls.work.name)
        native(FACTORY, cls.root)
        cls.src = cls.root / "baseline.blend"
        cls.original_hash = sha(cls.src)
        cls.before = observe(cls.src)
        cls.baseline = cli("--threads", "1", "inspect", cls.src)[1]
        cls.plan = cli("--threads", "1", "plan-isolate", cls.src, "--object", "Editable", allowed=(0,))[1]
        cls.planpath = cls.root / "plan.json"
        cls.planpath.write_text(json.dumps(cls.plan))
        cls.image = cls.root / "frame.png"
        cls.image.write_bytes(png())
        cls.binding = {"scene_sha256":sha(cls.src), "image_sha256":sha(cls.image), "width":4, "height":3, "frame":1}

    def tearDown(self):
        self.assertEqual(sha(self.src), self.original_hash)

    def test_adjacent_face_winding_is_suspected_not_a_shading_verdict(self):
        rows = [f for f in self.baseline["findings"] if f["class_id"]=="BU-02"]
        self.assertTrue(any("WindingPatch" in json.dumps(f) and f["status"]=="SUSPECTED" for f in rows))
        self.assertTrue(all("Solo" not in json.dumps(f) for f in rows))

    def test_evaluated_not_stored(self):
        entry = self.baseline["data"]["objects"]["Evaluated"]
        self.assertEqual(entry["original"]["vertices"], self.before["Evaluated"]["original"])
        self.assertEqual(entry["evaluated"]["vertices"], self.before["Evaluated"]["evaluated"])
        self.assertEqual((entry["original"]["vertices"], entry["evaluated"]["vertices"]), (8,24))

    def test_one_axis_overlap_is_not_a_pair(self):
        d = self.baseline["data"]
        a, b = [d["objects"][n]["world_bounds"] for n in ("Editable", "Protected")]
        self.assertEqual(a[1][2] - b[0][2], 2)
        self.assertEqual(b[0][0] - a[1][0], 4)
        self.assertNotIn(["Editable", "Protected"], d["aabb_candidates"])

    def test_touching_boxes_are_broad_phase_only(self):
        self.assertIn(["BoxTouch","Editable"],self.baseline["data"]["aabb_candidates"])
        self.assertFalse(any("penetration" in json.dumps(f).lower() for f in self.baseline["findings"]))

    def test_shared_owners_even_in_selected_scope(self):
        _, r = cli("--threads","1","inspect",self.src,"--object","Editable")
        self.assertEqual(r["data"]["objects"]["Editable"]["owners"],["Editable","Protected"])

    def test_intentional_open_sheet_is_not_labelled_a_defect(self):
        fs = [f for f in self.baseline["findings"] if f["class_id"] == "BU-01"]
        self.assertTrue(any("IntendedSheet" in json.dumps(f) for f in fs))
        self.assertNotIn("CONFIRMED", json.dumps(fs))

    def test_missing_object_refused(self):
        cli("--threads","1","inspect",self.src,"--object","Missing",allowed=(2,))

    def test_plan_refuses_solo(self):
        cli("--threads","1","plan-isolate",self.src,"--object","Solo",allowed=(2,))

    def test_stale_plan_has_no_output(self):
        p = self.root/"stale.json"; out = self.root/"stale.blend"
        p.write_text(json.dumps({**self.plan,"source_sha256":"0"*64}))
        cli("--threads","1","isolate-mesh",self.src,"--plan",p,"--output",out,"--approve",allowed=(2,))
        self.assertFalse(out.exists())

    def test_no_approval_no_output(self):
        out = self.root/"no-approval.blend"
        cli("isolate-mesh",self.src,"--plan",self.planpath,"--output",out,allowed=(2,))
        self.assertFalse(out.exists())

    def test_existing_or_symlink_target_is_never_overwritten(self):
        out = self.root/"reserved.blend"; out.write_bytes(b"reserved")
        link = self.root/"output-link.blend"; link.symlink_to(out)
        for name in (self.src, out, link):
            with self.subTest(name=name.name):
                cli("isolate-mesh",self.src,"--plan",self.planpath,"--output",name,"--approve",allowed=(2,))
                self.assertEqual(out.read_bytes(), b"reserved")

    def test_outside_source_directory_refused(self):
        with tempfile.TemporaryDirectory() as new:
            dest=Path(new)/"out.blend"
            cli("isolate-mesh",self.src,"--plan",self.planpath,"--output",dest,"--approve",allowed=(2,))
            self.assertFalse(dest.exists())

    def test_isolation_original_invariant_and_rerun(self):
        out = self.root/"isolated.blend"
        cmd = ("--threads","1","isolate-mesh",self.src,"--plan",self.planpath,"--output",out,"--approve")
        _, r = cli(*cmd,allowed=(0,))
        self.assertTrue(r["data"]["source_unchanged"]); self.assertEqual(r["data"]["visual"],"NOT_VERIFIED")
        new = observe(out)
        self.assertEqual(new["Editable"]["users"], 1)
        self.assertEqual(new["Protected"]["users"], 1)
        self.assertNotEqual(new["Editable"]["mesh"], new["Protected"]["mesh"])
        for n, old in self.before.items():
            for key in ("original", "evaluated", "vertices", "position"):
                self.assertEqual(new[n][key], old[key], (n,key))
        original_out = sha(out)
        cli(*cmd,allowed=(2,))
        self.assertEqual(sha(out), original_out)
        cli("--threads","1","plan-isolate",out,"--object","Editable",allowed=(2,))

    @unittest.skipUnless(sys.platform != "win32","POSIX-only minimal worker fixture")
    def test_timed_out_worker_preserves_source_and_leaves_no_output(self):
        # This is a controlled test substitute for an unresponsive native executable.
        stub=self.root/"delayed-probe"
        stub.write_text("#!"+sys.executable+"\nimport time\ntime.sleep(5)\n")
        stub.chmod(0o700)
        out=self.root/"timeout.blend"
        _,r=cli("--blender",stub,"--timeout",1,"isolate-mesh",self.src,"--plan",self.planpath,
              "--output",out,"--approve",allowed=(2,))
        self.assertEqual(r["status"],"BLOCKED")
        self.assertFalse(out.exists())

    def test_malformed_json_is_blocked_cleanly(self):
        p=self.root/"invalid-plan.json";p.write_text("{")
        dest=self.root/"bad-plan.blend"
        cli("isolate-mesh",self.src,"--plan",p,"--output",dest,"--approve",allowed=(2,))
        self.assertFalse(dest.exists())

    def test_matching_scene_and_wrong_frame(self):
        m = self.root/"frame-binding.json"; m.write_text(json.dumps(self.binding))
        cmd=("check-frame",self.image,"--scene",self.src,"--manifest",m,"--frame")
        cli(*cmd,1,allowed=(0,)); cli(*cmd,2,allowed=(1,))

    def test_record_then_check_corruption(self):
        _,r=cli("record-frame",self.image,"--scene",self.src,"--frame",1,allowed=(0,))
        self.assertEqual(r["data"],self.binding)
        m=self.root/"recorded.json";m.write_text(json.dumps(r))
        bad=self.root/"cut.png";bad.write_bytes(self.image.read_bytes()[:-4])
        cli("check-frame",bad,"--manifest",m,"--scene",self.src,"--frame",1,allowed=(1,))

    def test_wrong_scene_revision_even_for_valid_png(self):
        m=self.root/"other-job.json"; m.write_text(json.dumps({**self.binding,"scene_sha256":"a"*64}))
        cli("check-frame",self.image,"--scene",self.src,"--manifest",m,"--frame",1,allowed=(1,))

    def test_source_preserved_under_independent_render_and_edit(self):
        out=self.root/"render-candidate.blend"
        cli("--threads","1","isolate-mesh",self.src,"--plan",self.planpath,"--output",out,"--approve",allowed=(0,))
        self.assertEqual(self.before["Editable"]["induced_peer_dx"],0.5)
        self.assertEqual(observe(out)["Editable"]["induced_peer_dx"],0.0)
        results=[]
        for scene, label in [(self.src,"before"),(out,"after")]:
            img=self.root/("witness-"+label+".png")
            native(ROOT/"fixtures/render_probe.py",img,scene=scene)
            self.assertTrue(img.is_file())
            # Ignore ancillary chunks (encoded metadata can include the clock). Identical IDAT implies identical pixels.
            raw=img.read_bytes();i=8;payload=b""
            while i<len(raw):
                n,tag=struct.unpack(">I4s",raw[i:i+8])
                if tag==b"IDAT":payload+=raw[i+8:i+8+n]
                i+=n+12
            scanlines=zlib.decompress(payload)
            self.assertGreater(len(set(scanlines)),20,"reject blank/constant witness frame")
            results.append(scanlines)
        self.assertEqual(*results)

    def test_limit_or_missing_blender_does_not_claim_success(self):
        for opts in [("--threads","0"), ("--timeout","0"), ("--blender","missing-blender--qa")]:
            with self.subTest(opt=opts): cli(*opts,"inspect",self.src,allowed=(2,))
        cli("inspect",self.src,"--frame",9999999,allowed=(2,))
