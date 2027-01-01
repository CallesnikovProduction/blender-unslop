"""Trusted procedural QA fixture; run only in a disposable Blender process."""
import argparse
from pathlib import Path
import sys

import bpy


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    root = args.directory.resolve(strict=True)
    if not root.is_dir() or any(root.iterdir()):
        raise ValueError("Fixture output must be a fresh, empty directory")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_cube_add(size=2)
    target = bpy.context.object
    target.name = "Editable"
    target.data.name = "SharedGeometry"
    sibling = target.copy()
    sibling.name = "Protected"
    scene.collection.objects.link(sibling)
    sibling.location.x = 6
    # Two units overlap in Z, four units of air separate AABBs in X.
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 7, 0))
    evaluated = bpy.context.object
    evaluated.name = "Evaluated"
    modifier = evaluated.modifiers.new("Three non-merging copies", 'ARRAY')
    modifier.count = 3
    modifier.relative_offset_displace = (2, 0, 0)
    # Open geometry is intentional; its existence alone does not prove damage.
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 20, 0))
    bpy.context.object.name = "IntendedSheet"
    # Valid solitary mesh with the same approximate appearance as Editable.
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, -6, 0))
    bpy.context.object.name = "Solo"
    bpy.ops.mesh.primitive_cube_add(size=2, location=(2, 0, 0))
    bpy.context.object.name = "BoxTouch"
    # Adjacent triangles intentionally traverse their shared edge in the same order.
    winding = bpy.data.meshes.new("OpposedFaces")
    winding.from_pydata([(0,0,0),(1,0,0),(0,1,0),(1,-1,0)], [], [(0,1,2),(0,1,3)])
    winding.update()
    patch = bpy.data.objects.new("WindingPatch",winding)
    scene.collection.objects.link(patch)
    patch.location.y = 30
    scene.frame_set(1)
    scene.render.resolution_x = 32
    scene.render.resolution_y = 24
    scene.render.resolution_percentage = 100
    bpy.ops.wm.save_as_mainfile(filepath=str(root / "baseline.blend"))


if __name__ == "__main__":
    main()
