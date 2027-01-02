import json
from pathlib import Path
import tempfile
import unittest
from test_product import BLENDER, CLI, ROOT, cli, native, sha


@unittest.skipUnless(BLENDER, "Blender executable unavailable")
class ProducerState(unittest.TestCase):
    def test_same_source_same_frame_different_in_memory_pose(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp)
            native(ROOT/"fixtures/pose_witness.py", d, CLI.parent)
            states = [json.loads((d/f"state{n}.json").read_text()) for n in (0,1)]
            self.assertEqual(states[0]["settings"],states[1]["settings"])
            self.assertEqual(states[0]["camera"],states[1]["camera"])
            self.assertEqual([s["shape_controls"]["Cube"]["values"]["Raise"] for s in states],[0,1])
            self.assertEqual({s["source_sha256"] for s in states},{sha(d/"pose.blend")})
            args = (d/"pose1.png","--scene",d/"pose.blend","--frame",1)
            _, r = cli("record-frame", *args, "--producer-state", d/"state1.json", allowed=(0,))
            p=d/"expected.json"; p.write_text(json.dumps(r))
            check = ("check-frame", *args, "--manifest", p)
            cli(*check, "--producer-state", d/"state1.json", allowed=(0,))
            _, mismatch = cli(*check, "--producer-state", d/"state0.json", allowed=(1,))
            self.assertEqual(mismatch["findings"][0]["evidence"][0]["observation"], ["producer_state_sha256"])
            cli(*check, allowed=(2,))
