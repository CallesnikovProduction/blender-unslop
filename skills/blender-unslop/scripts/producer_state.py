"""Capture declared controls in the trusted Blender process, *after* overrides.

This module neither opens a scene nor renders. No handler is registered on import.
"""
def capture_state(*, source_sha256, controls=()):
    """Call just before rendering the active scene/layer. Controls are object names."""
    import bpy
    from evaluation_guard import evaluated_objects
    ctx = bpy.context
    scene, layer = ctx.scene, ctx.view_layer
    layer.update()
    dep = ctx.evaluated_depsgraph_get()
    if dep.scene != scene or dep.view_layer != layer:
        raise ValueError("scene/layer do not own this evaluated graph")
    evaluated_objects(dep)
    if not scene.camera:
        raise ValueError("capture needs an active camera")
    if len(controls) > 128 or len(set(controls)) != len(controls):
        raise ValueError("select at most 128 distinct control objects")

    def matrix(obj):
        return [float(x) for row in obj.matrix_world for x in row]

    cam = scene.camera.evaluated_get(dep)
    if not cam.is_evaluated:
        raise ValueError("active camera was not evaluated")
    camera = {"name": cam.name, "matrix_world": matrix(cam), "type": cam.data.type,
              "lens": cam.data.lens, "shift": [cam.data.shift_x, cam.data.shift_y],
              "clip": [cam.data.clip_start, cam.data.clip_end], "ortho_scale": cam.data.ortho_scale,
              "sensor": [cam.data.sensor_fit, cam.data.sensor_width, cam.data.sensor_height]}
    lights = {}
    for ob in layer.objects:
        if ob.type != "LIGHT":
            continue
        if len(lights) >= 128:
            raise ValueError("light inventory exceeds witness budget")
        light = ob.evaluated_get(dep)
        if ob.name in lights or not light.is_evaluated:
            raise ValueError("ambiguous or unevaluated light: "+ob.name)
        lamp = light.data
        shape_fields = {"AREA": ("shape","size","size_y"), "POINT": ("shadow_soft_size",),
                        "SPOT": ("shadow_soft_size","spot_size","spot_blend"), "SUN": ("angle",)}
        if lamp.type not in shape_fields:
            raise ValueError("unsupported light type: "+lamp.type)
        lights[ob.name] = {"type": lamp.type, "matrix_world": matrix(light),
                           "color": list(lamp.color), "energy": lamp.energy,
                           "hide_render": light.hide_render,
                           "shape_controls": {k:getattr(lamp,k) for k in shape_fields[lamp.type]}}
    morphs = {}
    for name in controls:
        matches = [ob for ob in layer.objects if ob.name==name]
        if len(matches) != 1:
            raise ValueError("ambiguous or absent control object")
        obj = matches[0]
        if not obj.evaluated_get(dep).is_evaluated or not getattr(obj.data, "shape_keys", None):
            raise ValueError("requested control object is absent or has no shape keys")
        keys = obj.data.shape_keys.evaluated_get(dep)
        if len(keys.key_blocks) > 1024:
            raise ValueError("shape key control budget exceeded")
        morphs[name] = {"values": {k.name: k.value for k in keys.key_blocks},
                        "muted": sorted(k.name for k in keys.key_blocks if k.mute),
                        "relative": keys.use_relative, "evaluation_time": keys.eval_time}
    r, v = scene.render, scene.view_settings
    settings = {"engine": r.engine, "resolution": [r.resolution_x,r.resolution_y,r.resolution_percentage],
                "border": [r.use_border, r.use_crop_to_border, r.border_min_x, r.border_max_x,
                           r.border_min_y, r.border_max_y],
                "pixel_aspect": [r.pixel_aspect_x,r.pixel_aspect_y],
                "exposure": v.exposure, "gamma": v.gamma, "view_transform": v.view_transform,
                "look": v.look, "film_transparent": r.film_transparent}
    if r.engine == "CYCLES":
        settings.update(samples=scene.cycles.samples, seed=scene.cycles.seed,
                        device=scene.cycles.device, denoise=scene.cycles.use_denoising,
                        use_adaptive_sampling=scene.cycles.use_adaptive_sampling,
                        adaptive_min_samples=scene.cycles.adaptive_min_samples,
                        adaptive_threshold=scene.cycles.adaptive_threshold,
                        volume_step_rate=scene.cycles.volume_step_rate,
                        volume_max_steps=scene.cycles.volume_max_steps,
                        volume_bounces=scene.cycles.volume_bounces)
    if bpy.app.autoexec_fail:
        raise ValueError("producer reports blocked evaluation")
    return {"format": "blender-unslop.producer-state/2", "source_sha256": source_sha256,
            "blender": bpy.app.version_string, "build": bpy.app.build_hash.decode(errors="replace") or "unknown",
            "scene": scene.name, "view_layer": layer.name, "frame": scene.frame_current,
            "subframe": scene.frame_subframe, "camera": camera, "lights": lights,
            "settings": settings, "shape_controls": morphs}
