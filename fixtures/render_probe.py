"""Independent, single-frame CPU witness under a standardized *test* camera/light."""
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def main():
    args=sys.argv[sys.argv.index("--")+1:]
    if len(args)!=1: raise ValueError("Expected a fresh test output .png")
    output=Path(args[0]).resolve()
    if output.exists() or output.suffix!=".png" or not output.parent.is_dir():
        raise ValueError("Refusing to replace output")
    scene=bpy.context.scene
    camera_data=bpy.data.cameras.new("WitnessCamera")
    camera=bpy.data.objects.new("WitnessCamera",camera_data)
    scene.collection.objects.link(camera)
    camera.location=(3,-16,10)
    camera.rotation_euler=(Vector((3,0,0))-camera.location).to_track_quat("-Z","Y").to_euler()
    camera.data.type="ORTHO"; camera.data.ortho_scale=12;scene.camera=camera
    key=bpy.data.lights.new("WitnessKey","AREA")
    light=bpy.data.objects.new("WitnessKey",key);scene.collection.objects.link(light)
    light.location=(2,-5,8);light.rotation_euler=(Vector((2,0,0))-light.location).to_track_quat("-Z","Y").to_euler()
    key.energy=700;key.shape="DISK";key.size=5
    scene.render.engine="CYCLES";scene.cycles.device="CPU"
    scene.cycles.samples=4;scene.cycles.seed=19;scene.cycles.use_denoising=False
    scene.render.resolution_x=96;scene.render.resolution_y=64;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG";scene.render.image_settings.color_mode="RGB"
    scene.render.filepath=str(output)
    bpy.ops.render.render(write_still=True)
    # Do not save the scene. Camera, light and render settings belong to this witness only.


if __name__=="__main__":
    main()
