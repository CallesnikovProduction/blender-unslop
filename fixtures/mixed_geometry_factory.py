"""Three mesh components, one additional procedural volume, two revisions."""
import json
from pathlib import Path
import sys
import bpy
from mathutils import Vector

out = Path(sys.argv[-1])
scene = bpy.context.scene

def triangle(name):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(0,0,0),(2,0,0),(0,2,0)], [], [(0,1,2)])
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    return obj

carrier = triangle("Composite")
triangle("Solid A")
triangle("Solid B")
tree = bpy.data.node_groups.new("Composite field", "GeometryNodeTree")
for direction in ("INPUT","OUTPUT"):
    tree.interface.new_socket(name="Geometry", in_out=direction, socket_type="NodeSocketGeometry")
source = tree.nodes.new("NodeGroupInput")
target = tree.nodes.new("NodeGroupOutput")
union = tree.nodes.new("GeometryNodeJoinGeometry")
volume = tree.nodes.new("GeometryNodeVolumeCube")
for axis in "XYZ":
    volume.inputs["Resolution "+axis].default_value = 8
volume.inputs["Density"].default_value=0.5
tree.links.new(source.outputs[0],union.inputs[0])
tree.links.new(volume.outputs[0],union.inputs[0])
tree.links.new(union.outputs[0],target.inputs[0])
carrier.modifiers.new("Combined field","NODES").node_group = tree

for revision,x in enumerate((20,40)):
    volume.inputs["Min"].default_value = (x-1,-1,-1)
    volume.inputs["Max"].default_value = (x+1,1,1)
    bpy.context.view_layer.update()
    dep = bpy.context.evaluated_depsgraph_get()
    # Copy evaluated volume bounds while iterating; RNA instances are ephemeral.
    extents = []
    for inst in dep.object_instances:
        if inst.is_instance and inst.parent and inst.parent.original == carrier and inst.object.type=="VOLUME":
            xs=[(inst.matrix_world @ Vector(c)).x for c in inst.object.bound_box]
            extents.append([min(xs), max(xs)])
    assert len(extents)==1
    (out/f"actual-{revision}.json").write_text(json.dumps(extents[0]))
    bpy.ops.wm.save_as_mainfile(filepath=str(out/f"mixed-{revision}.blend"))
