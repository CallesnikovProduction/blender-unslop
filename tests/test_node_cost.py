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
