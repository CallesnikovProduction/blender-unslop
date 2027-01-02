"""Bounded indicators of volume work, not a timing or allocation model."""
from collections import Counter, defaultdict
from math import prod


def direct_volume_nodes(group):
    """Top-level candidates connected upstream of an active output, not path execution."""
    if len(group.nodes) > 4096 or len(group.links) > 16384:
        return {"status":"NOT_VERIFIED", "reason":"graph traversal budget exceeded"}
    outputs = [n for n in group.nodes if n.type == "GROUP_OUTPUT" and n.is_active_output]
    if not outputs:
        return {"status":"NOT_VERIFIED", "reason":"no active group output"}
    incoming = defaultdict(list)
    for link in group.links:
        if link.is_valid and not link.is_muted:
            incoming[link.to_node.name].append(link.from_node.name)
    seen, stack, grids, nested = set(), [n.name for n in outputs], [], False
    while stack:
        name = stack.pop()
        if name in seen:
            continue
        seen.add(name)
        node = group.nodes[name]
        stack.extend(incoming[name])
        nested |= node.type == "GROUP"
        if node.bl_idname != "GeometryNodeVolumeCube" or node.mute:
            continue
        dims = []
        for axis in "XYZ":
            socket = node.inputs.get("Resolution " + axis)
            dims.append(int(socket.default_value) if socket and not socket.is_linked else None)
        grids.append({"node":name, "socket_dimensions":dims,
                      "nominal_cells":prod(dims) if all(n is not None and n>0 for n in dims) else None})
    return {"status":"OBSERVED", "nested_groups_unexpanded":nested,
            "volume_cube_candidates":sorted(grids,key=lambda r:r["node"])}


def measure_nodes(dep, selected):
    """Walk the depsgraph once; count actual instances scoped by original parent."""
    result, groups = {}, {}
    for ob in selected:
        mods = [m for m in ob.modifiers if m.type=="NODES" and m.node_group and m.show_viewport]
        if not mods:
            continue
        row = {"viewport_instance_types":{}, "direct_groups":{}}
        for mod in mods:
            gid = mod.node_group.as_pointer()
            if gid not in groups:
                groups[gid] = direct_volume_nodes(mod.node_group)
            row["direct_groups"][mod.name] = groups[gid]
        result[ob.name] = row
    if not result:
        return result
    counts = defaultdict(Counter)
    for i, inst in enumerate(dep.object_instances):
        if i >= 65536:
            for row in result.values():
                row["viewport_instance_types"] = None
            break
        if inst.is_instance and inst.parent and inst.parent.original.name in result:
            counts[inst.parent.original.name][inst.object.type] += 1
    else:
        for name,row in result.items():
            row["viewport_instance_types"] = dict(sorted(counts[name].items()))
    return result
