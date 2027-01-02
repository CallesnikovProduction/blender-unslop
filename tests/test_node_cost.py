import json
from pathlib import Path
import tempfile
import unittest
from test_product import BLENDER, ROOT, cli, native, sha


@unittest.skipUnless(BLENDER, "Blender executable unavailable")
class VolumeCost(unittest.TestCase):
    def test_geometry_set_is_not_its_empty_mesh(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            native(ROOT/"fixtures/volume_factory.py", root)
            src=root/"field.blend"; before=sha(src)
            _, report = cli("--threads",1,"inspect",src,"--node-cost","--frame",1,
                            "--object","Left","--object","Right","--object","Empty",allowed=(0,))
            data=report["data"]
            self.assertEqual(sha(src),before)
            self.assertEqual(data["aabb_candidates"],[])
            for name,dims,n in (("Left",[8,9,10],720),("Right",[None,9,10],None)):
                row=data["objects"][name]
                self.assertEqual(row["evaluated"]["vertices"],0)
                self.assertEqual(row["bounds_scope"],"UNKNOWN_NON_MESH_COMPONENTS")
                self.assertIsNone(row["world_bounds"])
                cost=row["node_cost"];self.assertEqual(cost["viewport_instance_types"],{"VOLUME":1})
                candidates=cost["direct_groups"]["Field"]["volume_cube_candidates"]
                self.assertEqual(len(candidates),1)
                self.assertEqual((candidates[0]["socket_dimensions"],candidates[0]["nominal_cells"]),(dims,n))
            self.assertNotIn("node_cost",data["objects"]["Empty"])
            self.assertNotEqual(data["objects"]["Empty"].get("bounds_scope"),"UNKNOWN_NON_MESH_COMPONENTS")
            actual=root/"observed.json";actual.write_text(json.dumps(report))
            _, comparison = cli("compare",actual,actual,allowed=(0,))
            self.assertEqual((report["status"],comparison["status"]),("PARTIAL","PARTIAL"))
            self.assertEqual(comparison["data"]["changes"],[])
            self.assertEqual(data["objects"]["Left"]["original"]["nominal_triangles"],1)
            self.assertEqual(data["objects"]["Left"]["evaluated"]["nominal_triangles"],0)

    def test_mixed_geometry_unchanged_mesh_does_not_prove_unchanged_volume(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            native(ROOT/"fixtures/mixed_geometry_factory.py", root)
            files = [root/f"mixed-{n}.blend" for n in (0,1)]
            saved = [sha(p) for p in files]
            extents = [json.loads((root/f"actual-{n}.json").read_text()) for n in (0,1)]
            self.assertLess(extents[0][1], extents[1][0])
            for opts in ((), ("--node-cost",)):
                reports=[]; paths=[]
                for i,p in enumerate(files):
                    _, report=cli("--threads",1,"inspect",p,*opts,"--frame",1,
                                 "--object","Composite","--object","Solid A","--object","Solid B",allowed=(0,))
                    reports.append(report)
                    paths.append(root/f"snapshot-{len(opts)}-{i}.json")
                    paths[-1].write_text(json.dumps(report))
                    row=report["data"]["objects"]["Composite"]
                    self.assertEqual(row["evaluated"]["vertices"],3)
                    self.assertIsNone(row["world_bounds"])
                    self.assertEqual(row["bounds_scope"],
                                     "UNKNOWN_NON_MESH_COMPONENTS" if opts else "UNKNOWN_GEOMETRY_SET_COMPONENTS")
                    self.assertEqual(report["data"]["aabb_candidates"],[["Solid A","Solid B"]])
                    self.assertEqual(report["status"],"PARTIAL")
                    if opts:
                        self.assertEqual(row["node_cost"]["viewport_instance_types"],{"VOLUME":1})
                    witness = next(f for f in report["findings"] if f["class_id"]=="BU-18")
                    self.assertEqual(witness["evidence"][0]["observation"]["mesh_vertices"],3)
                _, delta=cli("compare",*paths,allowed=(0,))
                self.assertEqual(delta["status"],"PARTIAL")
                self.assertEqual(delta["data"]["changes"],[])
                # Old reports lacking the new scope marker cannot certify the full set either.
                legacy=reports[0]
                carrier=legacy["data"]["objects"]["Composite"]
                del carrier["bounds_scope"]
                carrier["world_bounds"]=[[0,0,0],[2,2,0]]
                path=root/"legacy.json";path.write_text(json.dumps(legacy))
                _, prior=cli("compare",path,path,allowed=(0,))
                self.assertEqual(prior["status"],"PARTIAL")
            self.assertEqual(saved,[sha(p) for p in files])
