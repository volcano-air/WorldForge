"""Blender 展品的材质预览、摄影环境与工程保存。"""

import bpy
from mathutils import Vector


def configure_preview(scene, camera, center, *, distance, strength, rotation):
    """Combine the fixed three-point lights with view-relative studio reflections."""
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
            shading.use_scene_lights = True
            shading.use_scene_world = False
            # The studio HDRI follows the view and fills the fixed lights' shadows.
            if "studio.exr" in environments:
                shading.studio_light = "studio.exr"
                shading.studiolight_rotate_z = rotation
                shading.studiolight_intensity = strength
            else:
                shading.studiolight_intensity = 1.5
            if hasattr(shading, "use_studiolight_view_rotation"):
                shading.use_studiolight_view_rotation = False
            shading.studiolight_background_alpha = 0.0


def studio_lighting(scene, camera, center, *, power):
    """Place a fixed, soft three-point setup around the initial camera view."""
    rotation = camera.rotation_euler.to_quaternion()
    distance = 1.5 * camera.data.ortho_scale

    def panel(name, offset, width, height, ratio, color):
        data = bpy.data.lights.new(name, "AREA")
        data.shape = "RECTANGLE"
        data.size, data.size_y = width * distance, height * distance
        # Keep the same apparent size and illumination across exhibit scales.
        data.energy = power * ratio * distance**2
        data.color = color
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        direction = Vector(offset)
        light.location = Vector(center) + rotation @ (direction * distance)
        light.rotation_euler = (rotation @ direction.to_track_quat('Z', 'Y')).to_euler()

    panel("侧窗主光", (-.72, .36, .72), 1.55, 1.70, 1.0, (.96, .98, 1))
    panel("墙面反光", (.72, -.06, .84), 2.05, 1.85, .50, (1, .96, .90))
    panel("背侧轮廓光", (.62, .60, -.80), .90, 1.35, .30, (1, .99, .97))
    studio_world(scene, strength=1.85)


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
