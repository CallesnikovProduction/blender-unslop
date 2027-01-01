# Shape and geometry

Keep the fixture, source revision, evaluated frame and object names beside each finding. Work only on a copy after the brief establishes which property is wrong.

### BU-01 · Required shell
For printable solids or watertight volumes, inspect the **evaluated** boundary, overused and loose edge counts. Select the reported region with non-manifold selection in Edit Mode on a disposable evaluated mesh; take a section through the seam to distinguish a missing face from intentionally separate shells. Zero boundary edges does not exclude coincident internal surfaces or self-intersection. Stitch only corresponding loops at a scale-appropriate tolerance, or correct the Boolean operand upstream. Recount, repeat the section and check thickness, outer silhouette and holes. A garment panel is a valid open negative control; without a solid requirement, keep the finding observational.

### BU-02 · Winding and shading
A light stripe can come from winding, split normals or the shader. Inspect adjacent same-direction edge pairs and the transform determinant; use face orientation, then a grazing-light pass with a neutral material. If geometry is continuous but the highlight jumps at an unintended sharp mark, correct only that mark or the affected corner normals. If winding is reversed, reorient the local connected patch. Repeat under two light directions and the target normal map; preserve deliberate hard edges and mirrored UV seams. A uniform smooth-shading override is not proof of repair.

### BU-03 · Silhouette and spatial landmarks
For a reference-driven shape, match camera height, focal length, head/object pose, lens perspective and framing. Mark a few *visible* landmarks and contours in front, profile and three-quarter views; normalize offsets by a documented image dimension. A difference in only one projection is a hypothesis. Test the suspected mass by changing a broad editable cage on a copy; protect near-side features while checking a held-out angle under ordinary light. Accept only if the error shrinks in the relevant views without breaking the held-out silhouette. Do not turn single-image distances into real dimensions, move the camera to disguise shape, publish personal references or assign a resemblance percentage.

### BU-04 · Coordinate space
Record parent chain, units, evaluated frame and world matrices for the moving object and its landmark. Transform the same point local→world→camera and back once; negative scale or a parent inverse is not itself a bug. Compare a parented control with a rotated, nonuniformly scaled case; one-axis extent overlap is never intersection evidence. Correct the duplicate or missing transform at the conversion boundary rather than globally applying transforms. Verify two poses and exported scale; preserve constraint offsets and all unaffected children.

### BU-05 · UV and attribute transport
On a seam or stretched patch, identify the active render UV set, attribute name/domain, shader socket and texture owner. Check the same location on original geometry, evaluated output and export; matching names alone cannot establish matching corner values. Use a numbered checker at the intended texel scale, then the production image. Restore the lost mapping at the first modifier/export stage that dropped or interpolated it incorrectly. Repeat on seam, neighboring island and mirrored/out-of-range tile; deliberate UDIMs and overlapping symmetry are not defects. Keep unaffected UVs and normal-map tangents intact.
