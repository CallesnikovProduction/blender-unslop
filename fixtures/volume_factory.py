"""Two non-mesh outputs with disjoint local density windows and a true empty mesh."""
from pathlib import Path
import sys
import bpy

out = Path(sys.argv[-1])
scene = bpy.context.scene
for name, offset in [("Left",-10),("Right",10),("Empty",0)]:
    mesh = bpy.data.meshes.new(name)
    ob = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(ob)
    if name == "Empty":
        continue
    mesh.from_pydata([(0,0,0),(1,0,0),(0,1,0)],[],[(0,1,2)])
    tree = bpy.data.node_groups.new(name,"GeometryNodeTree")
    tree.interface.new_socket(name="Geometry",in_out="OUTPUT",socket_type="NodeSocketGeometry")
    output = tree.nodes.new("NodeGroupOutput")
    grid = tree.nodes.new("GeometryNodeVolumeCube")
    grid.inputs["Min"].default_value=(offset-1,-1,-1)
    grid.inputs["Max"].default_value=(offset+1,1,1)
    for axis,value in zip("XYZ",(8,9,10)):
        grid.inputs["Resolution "+axis].default_value = value
    if name == "Right":
        value = tree.nodes.new("ShaderNodeValue")
        value.outputs[0].default_value = 8
        tree.links.new(value.outputs[0], grid.inputs["Resolution X"])
    tree.links.new(grid.outputs[0],output.inputs[0])
    tree.nodes.new("GeometryNodeVolumeCube")  # disconnected; not an evaluation witness
    mod = ob.modifiers.new("Field","NODES")
    mod.node_group = tree
bpy.ops.wm.save_as_mainfile(filepath=str(out/"field.blend"))
