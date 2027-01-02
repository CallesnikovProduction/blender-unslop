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

            # New bounded witnesses must differentiate settings that v1 omitted.
            r=cli("record-frame",*args,"--producer-state",d/"area-base.json",allowed=(0,))[1]
            p.write_text(json.dumps(r))
            for name in ("area-change","volume-change","adaptive-change"):
                cli(*check,"--producer-state",d/(name+".json"),allowed=(1,))
            import copy
            for section,field in (("camera","lens"),("settings","samples"),("lights",None),("shape_controls",None)):
                invalid=copy.deepcopy(states[1])
                if field:
                    invalid[section].pop(field)
                else:
                    key=next(iter(invalid[section]))
                    invalid[section][key].pop("color" if section=="lights" else "muted")
                bad=d/"bad-state.json";bad.write_text(json.dumps(invalid))
                cli("record-frame",*args,"--producer-state",bad,allowed=(2,))
            legacy=states[1]
            legacy["format"]="blender-unslop.producer-state/1"
            for light in legacy["lights"].values(): light.pop("shape_controls")
            for field in ("use_adaptive_sampling","adaptive_min_samples","adaptive_threshold",
                          "volume_step_rate","volume_max_steps","volume_bounces"):
                legacy["settings"].pop(field)
            old=d/"legacy-state.json";old.write_text(json.dumps(legacy))
            r=cli("record-frame",*args,"--producer-state",old,allowed=(0,))[1]
            p.write_text(json.dumps(r))
            cli(*check,"--producer-state",old,allowed=(0,))
            cli(*check,"--producer-state",d/"state1.json",allowed=(1,))
