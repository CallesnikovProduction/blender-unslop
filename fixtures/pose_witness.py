"""Emit two genuine in-process witnesses for different poses of one saved source."""
import hashlib
import json
from pathlib import Path
import sys
import bpy

out, scripts = map(Path, sys.argv[-2:])
sys.path.insert(0, str(scripts))
from producer_state import capture_state

scene = bpy.context.scene
obj = bpy.data.objects["Cube"]
obj.shape_key_add(name="Basis")
key = obj.shape_key_add(name="Raise")
key.data[0].co.z += 0.4
scene.render.engine = "CYCLES"
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.render.resolution_x = scene.render.resolution_y = 32
scene.render.resolution_percentage = 100
scene.render.filepath = str(out/"pose.png")
source = out/"pose.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(source))
sha = hashlib.sha256(source.read_bytes()).hexdigest()
for n in (0,1):
    key.value = n
    witness = capture_state(source_sha256=sha,controls=["Cube"])
    (out/f"state{n}.json").write_text(json.dumps(witness), encoding="utf-8")
    bpy.ops.render.render(write_still=True)
    (out/"pose.png").replace(out/f"pose{n}.png")
lamp=bpy.data.lights.new("Area witness",type="AREA")
bpy.data.objects["Light"].data=lamp
lamp.shape="DISK";lamp.size=2
def witness(name):
    (out/(name+".json")).write_text(json.dumps(capture_state(source_sha256=sha,controls=["Cube"])))
witness("area-base")
lamp.size=.5;witness("area-change");lamp.size=2
scene.cycles.volume_step_rate*=2;witness("volume-change")
scene.cycles.volume_step_rate/=2
scene.cycles.adaptive_threshold*=.5;witness("adaptive-change")
