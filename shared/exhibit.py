"""Common display settings for WorldForge's procedural Blender exhibits."""

import bpy


def configure_preview(scene, camera, center, *, distance, strength, rotation):
    """Set up an orbitable material preview, independent of the photography rig."""
    eevee = getattr(scene, "eevee", None)
    if hasattr(eevee, "taa_samples"):
        eevee.taa_samples = 64
    environments = {
        light.name for light in bpy.context.preferences.studio_lights if light.type == "WORLD"
    }
    bpy.ops.object.select_all(action="DESELECT")
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type != "VIEW_3D":
                continue
            space = area.spaces.active
            space.overlay.show_overlays = False
            view = space.region_3d
            view.view_location = center
            view.view_rotation = camera.rotation_euler.to_quaternion()
            view.view_distance = distance
            view.view_perspective = "ORTHO"
            shading = space.shading
            shading.type = "MATERIAL"
            shading.use_scene_lights = False
            shading.use_scene_world = False
            # The studio softboxes occupy only a small part of the sphere.
            # Aim them at each exhibit's broad faces in view space.
            if "studio.exr" in environments:
                shading.studio_light = "studio.exr"
                shading.studiolight_rotate_z = rotation
                shading.studiolight_intensity = strength
            else:
                shading.studiolight_intensity = 1.5
            if hasattr(shading, "use_studiolight_view_rotation"):
                shading.use_studiolight_view_rotation = False
            shading.studiolight_background_alpha = 0.0


def studio_world(scene, *, strength):
    """Keep reflected light independent of the camera's neutral background."""
    if scene.world is None:
        scene.world = bpy.data.worlds.new("展厅环境")
    if bpy.app.version < (5, 0, 0) or scene.world.node_tree is None:
        scene.world.use_nodes = True
    tree = scene.world.node_tree
    nodes, link = tree.nodes, tree.links.new
    nodes.clear()
    env = nodes.new("ShaderNodeBackground")
    env.inputs["Color"].default_value = (0.16, 0.175, 0.20, 1)
    env.inputs["Strength"].default_value = strength
    bg = nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (0.29, 0.285, 0.275, 1)
    path = nodes.new("ShaderNodeLightPath")
    mix = nodes.new("ShaderNodeMixShader")
    output = nodes.new("ShaderNodeOutputWorld")
    path.location, env.location, bg.location = (-540, 420), (-240, 180), (-240, 0)
    mix.location, output.location = (20, 200), (240, 200)
    link(path.outputs["Is Camera Ray"], mix.inputs[0])
    link(env.outputs[0], mix.inputs[1])
    link(bg.outputs[0], mix.inputs[2])
    link(mix.outputs[0], output.inputs["Surface"])


def save_exhibit(scene, path, *, build_only):
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = 0.18
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.filepath = f"//{path.name}.png"
    assert not any(
        n.type == "TEX_IMAGE" for m in bpy.data.materials if m.node_tree for n in m.node_tree.nodes
    ), "Unexpected image texture"
    # The launcher starts a separate factory session for each generated file.
    bpy.context.preferences.filepaths.save_version = 0
    filename = str(path.with_suffix(".blend"))
    bpy.ops.wm.save_as_mainfile(filepath=filename)
    if not build_only:
        try:
            bpy.ops.render.render(write_still=True)
        except RuntimeError as err:
            if "denoise" not in str(err).lower():
                raise
            scene.cycles.use_denoising = False
            bpy.ops.wm.save_as_mainfile(filepath=filename)
            bpy.ops.render.render(write_still=True)
    print("Saved", filename)
