"""Synthetic temporal, hidden-object, instancer, driver and ambiguous-name evidence."""
import sys
from pathlib import Path
import bpy

out=Path(sys.argv[-1])
scene=bpy.context.scene
def save(name):
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+".blend")))
def triangle(name, collection):
    mesh=bpy.data.meshes.new(name)
    mesh.from_pydata([(0,0,0),(1,0,0),(0,1,0)],[],[(0,1,2)])
    obj=bpy.data.objects.new(name,mesh)
    collection.objects.link(obj)
    return obj

empty_mesh=bpy.data.meshes.new("EmptyMesh")
scene.collection.objects.link(bpy.data.objects.new("EmptyMesh",empty_mesh))
moving=triangle("Moving",scene.collection)
moving.location.x=0; moving.keyframe_insert(data_path="location",frame=1)
moving.location.x=4; moving.keyframe_insert(data_path="location",frame=2)
peer=bpy.data.objects.new("Peer", moving.data); scene.collection.objects.link(peer)
assets=bpy.data.collections.new("Asset library")
member=triangle("Member",assets)
assembly=bpy.data.objects.new("Assembly",None);scene.collection.objects.link(assembly)
assembly.instance_type="COLLECTION";assembly.instance_collection=assets
emitter=triangle("Emitter",scene.collection);emitter.instance_type="VERTS"
child=triangle("Child",scene.collection);child.parent=emitter
scene.frame_set(1,subframe=.25);save("a")
member.location.x=10;child.scale=(.5,)*3
scene.frame_set(1,subframe=.75);save("b")
moving.hide_viewport=True;save("hidden")
moving.hide_viewport=False
actuator=triangle("Actuator",scene.collection)
fc=actuator.driver_add("location",0)
fc.driver.expression="frame+2"
save("safe")
parent=bpy.data.objects.new("Anchor",None)
scene.collection.objects.link(parent)
parent["height"]=4.0
driver=parent.driver_add("location",2).driver
var=driver.variables.new();var.name="height";var.type="SINGLE_PROP"
var.targets[0].id=parent;var.targets[0].data_path='["height"]'
driver.expression="height"
mounted=triangle("Mounted",scene.collection);mounted.parent=parent
scene.frame_set(1);save("upstream-good")
del parent["height"];scene.frame_set(2);save("upstream-broken")
parent["height"]=4.0;scene.frame_set(3)
fc.driver.expression="bpy.data.scenes['Scene'].frame_current+2"
save("blocked")
# Names can legally coincide across two linked libraries, but not in an unqualified selector.
for n in ("LibA","LibB"):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    triangle("Cargo",bpy.context.scene.collection)
    save(n)
bpy.ops.wm.read_factory_settings(use_empty=True)
for n in ("LibA","LibB"):
    with bpy.data.libraries.load(str(out/(n+".blend")),link=True) as (_,loaded):
        loaded.objects=["Cargo"]
    bpy.context.scene.collection.objects.link(loaded.objects[0])
save("ambiguous")
