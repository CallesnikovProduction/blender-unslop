"""Native end-to-end readback; the historical active scene is deliberately wrong."""
import json
from pathlib import Path
import tempfile
import unittest
from test_product import BLENDER, ROOT, cli, native, sha


@unittest.skipUnless(BLENDER, "Blender executable unavailable")
class SceneContext(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root = Path(t.name)
        native(ROOT/"fixtures/context_factory.py", cls.root)
        cls.files = [cls.root/(n+".blend") for n in ("a", "b")]
        cls.hashes = [sha(p) for p in cls.files]
        cls.scope = ("--scene", "Shot", "--view-layer", "Hero", "--object", "Fibre", "--frame", 12)
        cls.snaps = []
        for p in cls.files:
            _, r = cli("--threads", 1, "inspect", p, *cls.scope, allowed=(0,))
            dst = p.with_suffix(".json"); dst.write_text(json.dumps(r))
            cls.snaps.append(dst)

    def test_originals_intact_and_target_bound(self):
        self.assertEqual(self.hashes, [sha(p) for p in self.files])
        d = json.loads(self.snaps[0].read_text())["data"]
        self.assertEqual((d["scene"], d["view_layer"], d["depsgraph_mode"], d["frame"]),
                         ("Shot", "Hero", "VIEWPORT", 12))
        item = d["objects"]["Fibre"]
        self.assertEqual(item["owners"], ["Fibre", "Peer"])
        self.assertEqual(item["curves_evaluated"]["points"], 5)
        self.assertEqual(item["curves_evaluated"]["curves"], 2)
        self.assertEqual(item["curves_evaluated"]["unmeasured"], [])
        self.assertIsNotNone(item["world_bounds"])

    def test_equal_counts_different_curve_values(self):
        _, r = cli("compare", *self.snaps, allowed=(0,))
        changed = {tuple(c["path"]) for c in r["data"]["changes"]}
        for version in ("curves_original","curves_evaluated"):
            for attr in ("position","radius","family"):
                self.assertIn(("objects","Fibre",version,"attributes",attr,"sha256"),changed)

    def test_wrong_scope_blocks(self):
        src = self.files[0]
        cli("inspect", src, "--object", "Fibre", allowed=(2,))
        cli("inspect", src, "--scene", "Shot", "--view-layer", "Hero", "--object", "Masked", allowed=(2,))
        _, visible = cli("inspect", src, "--scene", "Shot", "--view-layer", "Alternate", "--object", "Masked", allowed=(0,))
        self.assertIn("Masked", visible["data"]["objects"])
        cli("inspect", src, "--scene", "absent", allowed=(2,))
        cli("inspect", src, "--scene", "Shot", "--view-layer", "absent", allowed=(2,))
        _, r = cli("inspect", src, "--scene", "Shot", "--view-layer", "Alternate",
                   "--frame", 12, "--object", "Fibre", allowed=(0,))
        other = self.root/"alternate.json"; other.write_text(json.dumps(r))
        cli("compare", self.snaps[0], other, allowed=(2,))
