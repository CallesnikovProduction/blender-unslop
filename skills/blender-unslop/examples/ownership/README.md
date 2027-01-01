# A change small enough to prove

A factory scene held two cube objects, `Source` and `Neighbor`, four Blender units apart. Both referenced the same mesh. Only `Source` had an Array modifier with count three. The editor wanted the source cube to become independently editable without changing either visible mesh.

The two JSON witnesses are reduced observations from a real background run: initial fixture and reopened candidate. The case contains the recorded semantic delta. Run `python3 scripts/unslop.py verify-case examples/ownership/case.json` from the installed skill. Change a witness in a **copy** and verify again: the recorded binding no longer passes.

This is a binding/geometry acceptance exercise, not a visual acceptance test. To reproduce the operation with fresh IDs and digests, create the two linked objects as above, save your fixture and follow the plan/copy/reopen procedure in [the CLI guide](../../references/commands.md).
