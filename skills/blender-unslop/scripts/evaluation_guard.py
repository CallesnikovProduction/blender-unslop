"""Bounded check for observed driver failure, not a dependency or expression audit."""

def evaluated_objects(dep):
    """Return source identities only after checking the evaluated graph's direct data."""
    import bpy
    if bpy.app.autoexec_fail:
        raise ValueError("auto-execution was disabled and Blender reports a blocked evaluation; do not trust fallback values")
    identities, checked = set(), set()
    driver_count = 0
    for i,evaluated in enumerate(dep.objects):
        if i >= 16384:
            raise ValueError("evaluated graph object inventory exceeds budget")
        obj = evaluated.original
        identities.add(obj.as_pointer())
        # Upstream parents and constraint objects can fail without the selected object's own driver.
        for datablock in (obj, obj.data, getattr(obj.data,"shape_keys",None)):
            if datablock is None or datablock.as_pointer() in checked:
                continue
            checked.add(datablock.as_pointer())
            anim = getattr(datablock,"animation_data",None)
            if anim is None:
                continue
            driver_count += len(anim.drivers)
            if driver_count > 65536:
                raise ValueError("evaluated driver inventory exceeds budget")
            if any(fc.driver is None or not fc.driver.is_valid for fc in anim.drivers):
                raise ValueError("evaluated graph contains an invalid driver on "+datablock.name+"; dependent values may be fallbacks")
    return identities
