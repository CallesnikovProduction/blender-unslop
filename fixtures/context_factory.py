"""Two scenes, two layers, two fibres; only native data, no external assets."""
from pathlib import Path
import sys
import bpy

out = Path(sys.argv[-1])
archive = bpy.context.scene
scene = bpy.data.scenes.new("Shot")
layer = scene.view_layers[0]
layer.name = "Hero"
scene.view_layers.new("Alternate")
masked = bpy.data.collections.new("Masked collection")
scene.collection.children.link(masked)
masked.objects.link(bpy.data.objects.new("Masked", None))
layer.layer_collection.children[masked.name].exclude = True
hair = bpy.data.hair_curves.new("Fibre data")
hair.add_curves([3, 2])
pos = hair.attributes["position"]
pos.data.foreach_set("vector", [0,0,0, 0,0,1, 0,0,2, 0,0,0, 0,1,1])
hair.attributes.new("radius", "FLOAT", "POINT")
hair.attributes.new("family", "INT", "CURVE")
for ty in ("BOOLEAN","INT32_2D","FLOAT2","FLOAT_COLOR","BYTE_COLOR","QUATERNION"):
    hair.attributes.new("test_"+ty,ty,"POINT")
for name in ("Fibre", "Peer"):
    ob = bpy.data.objects.new(name, hair)
    scene.collection.objects.link(ob)
# Save the historical context rather than the inspected scene.
assert bpy.context.scene == archive
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"a.blend"))
hair.attributes["position"].data[1].vector = (0.2, 0, 1)
hair.attributes["radius"].data[1].value = 0.03
hair.attributes["family"].data[1].value = 2
bpy.ops.wm.save_as_mainfile(filepath=str(out/"b.blend"))
