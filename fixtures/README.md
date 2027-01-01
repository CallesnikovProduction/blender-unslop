# Synthetic fixtures

The generator writes a new scene only into an empty directory. `Editable` and `Protected` share mesh data; both overlap along Z but their boxes have a four-unit gap along X. `Evaluated` has eight source vertices and twenty-four evaluated vertices. `IntendedSheet` is a legitimate open surface. `Solo` carries no shared mesh.

The separate observation script reopens the source and candidate in fresh Blender processes and reads geometry, pose and owners through the native API. No original artist files, textures or renders are needed. The remaining PNG, script and stale-plan fixtures are small and generated in temporary directories by the tests. See the [test guide](../tests/README.md).

A deliberately opposed triangle pair and a box touching its neighbor provide positive controls for a winding suspicion and a three-axis AABB candidate. The native oracle also displaces one target vertex in memory (never saved): the protected owner's X displacement is 0.5 before isolation and 0 after. `render_probe.py` adds a temporary witness camera and light, renders a 96 × 64 CPU Cycles frame and exits without saving either scene.
