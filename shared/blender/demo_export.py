"""WorldForge 通用高保真离线交互 HTML 导出核心（供 demos/ 下各展品 build.py 复用）。

设计要点：
  1. 输出严格 1:1 映射 `output/models/<馆>/<作品>/` -> `output/demos/<馆>/<作品>/`：
     - 独立单文件离线 HTML：`<stem>.html`（默认上限 15.0 MB，零外链、断网双击即开）
     - 配套导出模型：`glb/<stem>.glb`
  2. 忠实原 `.blend`：直采原场景灯光与环境生成 HDRI + `Shadow Catcher` 地面接触影，
     保留原渲染 UV（如 `Decoration UV`）与 `Object`/`Generated` 坐标，写入标准 glTF
     `occlusionTexture` (`aoMap`)。从源场景的显示变换和 Look 采样三维 LUT，单独应用曝光。
  3. 界面统一极简：左上角原语言作品名 + 可选版本小标；底部一行操作提示（含 `Ctrl+左键`
     与右键平移）+ 毛玻璃胶囊 `允许穿入 | 复位 | 隐藏界面`（按 `H` / `Esc` 或右下角恢复）。
  4. 大面数展品（礼器、彩塑、建筑）自动按比例轻度减面以兼顾 60 FPS 与 15 MB 离线体积。
"""
from __future__ import annotations

import base64
import json
import math
import struct
import time
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

PROJECT = Path(__file__).resolve().parents[2]
THREE_CACHE = PROJECT / "output" / "_cache" / "threejs-0.170.0"
BACKDROP_KEYWORDS = ("背景", "backdrop", "无缝背景", "piazza · studio", "studio floor", "cyclorama", "衬底", "展台", "摄影地坪")

REQUIRED_THREE_FILES = (
    "three.module.min.js",
    "OrbitControls.js",
    "GLTFLoader.js",
    "RGBELoader.js",
    "BufferGeometryUtils.js",
)
REQUIRED_DRACO_FILES = (
    "DRACOLoader.js",
    "draco_wasm_wrapper.js",
    "draco_decoder.wasm",
)


def _require_finished(result, operation):
    # Blender can report cancellation without raising, leaving old cache files in place.
    if "FINISHED" not in result:
        raise RuntimeError(f"{operation} 未完成：{result}")


def _init_cycles():
    # Factory reset can replace preferences. Enumerate once per scene.
    prefs = bpy.context.preferences.addons["cycles"].preferences
    try:
        prefs.compute_device_type = "OPTIX"
        prefs.refresh_devices()
    except (TypeError, RuntimeError):
        return "CPU"
    if not any(d.type == "OPTIX" for d in prefs.devices):
        prefs.compute_device_type = "NONE"
        return "CPU"
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    return "GPU"


def _setup_cycles(scene, samples=32, denoise=False, raw=True, margin=8):
    scene.render.engine = "CYCLES"
    scene.render.resolution_percentage = 100
    scene.cycles.samples = samples
    scene.cycles.use_denoising = denoise
    if raw:
        scene.view_settings.view_transform = "Raw"
        scene.view_settings.look = "None"
        scene.view_settings.exposure = 0.0
    scene.render.bake.margin = margin
    scene.render.bake.use_clear = True


def _is_backdrop(obj, max_dim_cutoff=80.0):
    if obj.type not in ("MESH", "CURVE"):
        return False
    nm = obj.name.lower()
    if any(k in nm for k in BACKDROP_KEYWORDS):
        return True
    for slot in getattr(obj, "material_slots", []):
        if slot.material and any(k in slot.material.name.lower() for k in BACKDROP_KEYWORDS):
            return True
    # Each exhibit sets this cutoff in its original scene units.
    return max(obj.dimensions) > max_dim_cutoff


def _save_image_np(rgba_linear, res_w, res_h, out_path, is_srgb=True, fmt="PNG"):
    out_img = bpy.data.images.new("_wf_tmp_save", width=res_w, height=res_h, alpha=False, float_buffer=False)
    out_img.colorspace_settings.name = "Non-Color"
    arr = np.ones((res_h, res_w, 4), dtype=np.float32)
    rgb = np.clip(rgba_linear[:, :, :3], 0.0, 1.0)
    if is_srgb:
        rgb = np.where(rgb <= 0.0031308, rgb * 12.92, 1.055 * (rgb ** (1.0 / 2.4)) - 0.055)
    arr[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    out_img.pixels.foreach_set(arr.ravel())
    out_img.filepath_raw = str(out_path)
    out_img.file_format = fmt
    out_img.save(quality=98)
    bpy.data.images.remove(out_img)


def _get_or_create_gltf_ao_group():
    name = "glTF Material Output"
    ng = bpy.data.node_groups.get(name)
    if ng is None:
        ng = bpy.data.node_groups.new(name, "ShaderNodeTree")
        ng.interface.new_socket(name="Occlusion", in_out="INPUT", socket_type="NodeSocketFloat")
    return ng


def _is_transmissive_mat(mat):
    if not mat or not mat.use_nodes:
        return False
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return False
    tr = bsdf.inputs.get("Transmission Weight")
    al = bsdf.inputs.get("Alpha")
    return bool((tr and (tr.is_linked or tr.default_value > 0.0)) or (al and (al.is_linked or al.default_value < 0.95)))


def _is_position_specific_mat(mat):
    """True if a material uses explicit UVs, image textures, or spatial wave/axis motifs."""
    if not mat or not mat.use_nodes:
        return False
    nt = mat.node_tree
    if any(n.type in ("UVMAP", "TANGENT", "TEX_IMAGE", "TEX_GRADIENT", "SEPXYZ",
                      "TEX_WAVE", "TEX_MAGIC", "TEX_BRICK", "TEX_CHECKER") for n in nt.nodes):
        return True
    for n in nt.nodes:
        if n.type == "MAPPING":
            scale = n.inputs.get("Scale")
        elif n.type == "VECT_MATH" and n.operation in {"MULTIPLY", "DIVIDE"}:
            scale = n.inputs[1]
        else:
            continue
        if scale and not scale.is_linked and np.ptp(np.abs(scale.default_value)) > 1e-4:
            return True
    return any(l.from_node.type == "TEX_COORD" and l.from_socket.name in ("UV", "Generated") for l in nt.links)


def _principled_extras(src):
    """Scalar finishes shared by all baking paths, including opaque dielectrics."""
    values = {}
    for name, default in (("IOR", 1.5), ("Specular IOR Level", 0.5),
                          ("Transmission Weight", 0.0), ("Alpha", 1.0),
                          ("Coat Weight", 0.0), ("Sheen Weight", 0.0)):
        value = float(np.mean(_sample_material_socket(src, name, default)))
        if value != default:
            values[name] = value
    for finish, default in (("Coat", 0.03), ("Sheen", 0.5)):
        if f"{finish} Weight" in values:
            name = f"{finish} Roughness"
            values[name] = float(np.mean(_sample_material_socket(src, name, default)))
    if "Sheen Weight" in values:
        tint = _sample_material_socket(src, "Sheen Tint", (0.5, 0.5, 0.5))
        if isinstance(tint, (int, float)):
            tint = (tint,) * 3
        values["Sheen Tint"] = (*tint[:3], 1.0)
    return values


def _apply_principled_extras(mat, values, cull):
    mat.use_backface_culling = cull
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for name, value in values.items():
        if name in bsdf.inputs:
            bsdf.inputs[name].default_value = value


def _eval_node_value(node, nt, fallback, depth=0):
    """Recursively evaluate representative RGB/scalar from linked Blender shader nodes."""
    if node is None or depth > 6:
        return fallback
    if node.type == "VALTORGB":
        cols = [tuple(e.color[:3]) for e in node.color_ramp.elements]
        if cols:
            return tuple(sum(c[i] for c in cols) / len(cols) for i in range(3))
    if node.type == "MAP_RANGE":
        try:
            return 0.5 * (float(node.inputs["To Min"].default_value) + float(node.inputs["To Max"].default_value))
        except (KeyError, TypeError, ValueError):
            return fallback
    if node.type in ("MIX_RGB", "MIX"):
        vals = []
        for inp in node.inputs:
            if inp.name not in ("Color1", "Color2", "A", "B"):
                continue
            if inp.is_linked:
                v = _eval_node_value(inp.links[0].from_node, nt, None, depth + 1)
                if isinstance(v, tuple) and len(v) >= 3:
                    vals.append(v[:3])
            elif hasattr(inp, "default_value"):
                dv = inp.default_value
                if not isinstance(dv, (int, float)) and len(dv) >= 3:
                    vals.append(tuple(float(c) for c in dv[:3]))
        if vals:
            return tuple(sum(c[i] for c in vals) / len(vals) for i in range(3))
    if node.type == "HUE_SAT":
        cin = node.inputs.get("Color")
        if cin and cin.is_linked:
            return _eval_node_value(cin.links[0].from_node, nt, fallback, depth + 1)
    # Generic fallback: walk first linked color input
    for inp in node.inputs:
        if inp.is_linked and inp.type in ("RGBA", "VALUE"):
            v = _eval_node_value(inp.links[0].from_node, nt, None, depth + 1)
            if v is not None:
                return v
    return fallback


def _sample_material_socket(mat, socket_name, fallback):
    """Approximate linked controls that glTF stores as scalar or color factors."""
    if not mat or not mat.use_nodes:
        return fallback
    nt = mat.node_tree
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return fallback
    sock = bsdf.inputs.get(socket_name)
    if not sock:
        return fallback
    if not sock.is_linked:
        v = sock.default_value
        return float(v) if isinstance(v, (int, float)) else tuple(float(c) for c in v[:3])
    return _eval_node_value(sock.links[0].from_node, nt, fallback)


def _constant_material(src):
    """Retain optical properties when a material does not need a baked texture."""
    mat = bpy.data.materials.new(f"wf_{src.name}")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    color = _sample_material_socket(src, "Base Color", (0.65, 0.62, 0.56))
    if isinstance(color, (int, float)):
        color = (color,) * 3
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
    for name, default in (("Metallic", 0.0), ("Roughness", 0.55)):
        value = _sample_material_socket(src, name, default)
        bsdf.inputs[name].default_value = float(np.clip(np.mean(value), 0.0, 1.0))
    _apply_principled_extras(mat, _principled_extras(src), src.use_backface_culling)
    return mat


def _simplify_materials(objs):
    # Snapshot originals first. A shared mesh may already have been rebound
    # through another instance by the time we visit its material slots.
    materials = {slot.material for obj in objs for slot in obj.material_slots if slot.material}
    replacements = {m: _constant_material(m) for m in materials}
    for obj in objs:
        for slot in obj.material_slots:
            if slot.material in replacements:
                slot.material = replacements[slot.material]


def _decimate_to_budget(objs, target_verts, min_verts_to_touch=1200, min_ratio=0.05, protect_keywords=()):
    """Reduce large unique meshes toward a soft budget, keeping protected details."""
    total = sum(len(o.data.vertices) for o in objs)
    if total <= target_verts:
        return total

    def is_protected(o):
        return any(k in o.name.lower() for k in protect_keywords)

    fixed = sum(len(o.data.vertices) for o in objs if len(o.data.vertices) < min_verts_to_touch or is_protected(o))
    heavy = [o for o in objs if len(o.data.vertices) >= min_verts_to_touch and not is_protected(o)]
    heavy_sum = max(1, sum(len(o.data.vertices) for o in heavy))
    avail = max(int(target_verts * 0.25), target_verts - fixed)
    ratio = min(0.95, max(min_ratio, avail / heavy_sum))
    print(f"  DECIMATE: {total:,} -> target ~{target_verts:,} (heavy={len(heavy)}, ratio={ratio:.3f})", flush=True)
    processed_data = {}
    for o in heavy:
        orig_data = o.data
        if orig_data in processed_data:
            o.data = processed_data[orig_data]
            continue
        if orig_data.users > 1:
            o.data = orig_data.copy()
        bpy.ops.object.select_all(action="DESELECT")
        o.select_set(True)
        bpy.context.view_layer.objects.active = o
        # Per-object floor keeps sculptural arches & medium roofs crisp while shrinking ultra-dense tiles/capitals
        vlen = len(o.data.vertices)
        obj_ratio = min(0.95, max(min_ratio, ratio * (0.65 if vlen > 60_000 else 1.25 if vlen < 15_000 else 1.0)))
        mod = o.modifiers.new("_wf_dec", "DECIMATE")
        mod.ratio = obj_ratio
        _require_finished(bpy.ops.object.modifier_apply(modifier=mod.name), "应用减面")
        processed_data[orig_data] = o.data
    after = sum(len(o.data.vertices) for o in objs)
    print(f"  DECIMATE DONE: {after:,} verts ({len(processed_data)} unique datablocks)", flush=True)
    return after


def _pixels(img):
    # Avoid creating millions of Python floats for every atlas channel.
    w, h = img.size
    data = np.empty((h, w, 4), dtype=np.float32)
    img.pixels.foreach_get(data.ravel())
    return data


def _view_lut(scene, work_dir, size=33):
    """Sample Blender's actual display transform (including its Look) in log RGB."""
    values = np.exp2(np.linspace(0, 20, size, dtype=np.float32)) - 1
    values /= 256
    data = np.ones((size, size, size, 4), dtype=np.float32)
    data[..., 0] = values
    data[..., 1] = values[:, None]
    data[..., 2] = values[:, None, None]
    tile = bpy.data.images.new("_wf_view", width=size * size, height=size, float_buffer=True)
    tile.pixels.foreach_set(data.ravel())
    # The renderer applies EV separately to the input, just like Blender.
    rs = scene.render
    ev, dither = scene.view_settings.exposure, rs.dither_intensity
    settings = rs.image_settings
    settings.file_format = "PNG"
    settings.color_mode = "RGB"
    settings.color_depth = "8"
    path = work_dir / "view_lut.png"
    try:
        scene.view_settings.exposure = 0.0
        rs.dither_intensity = 0.0
        tile.save_render(str(path), scene=scene)
        return base64.b64encode(path.read_bytes()).decode("ascii")
    finally:
        scene.view_settings.exposure = ev
        rs.dither_intensity = dither
        bpy.data.images.remove(tile)


def _capture_studio_hdr(s, hdr_path, frame, probe_z=0.0, exclude_sun=False):
    """Probe without destroying or reopening the source scene."""
    hidden = {o: o.hide_render for o in s.objects if o.type in ("MESH", "CURVE", "FONT", "SURFACE")
              or (exclude_sun and o.type == "LIGHT" and o.data.type == "SUN")}
    lights = {o: o.visible_camera for o in s.objects if o.type == "LIGHT"}
    surface = original = None
    if s.world and s.world.use_nodes:
        nt = s.world.node_tree
        output = nt.get_output_node("CYCLES")
        if output:
            surface = output.inputs["Surface"]
            if surface.is_linked:
                mix = surface.links[0].from_node
                if mix.type == "MIX_SHADER" and mix.inputs[0].is_linked and mix.inputs[1].is_linked:
                    factor = mix.inputs[0].links[0].from_socket
                    if factor.node.type == "LIGHT_PATH" and factor.name == "Is Camera Ray":
                        original = surface.links[0].from_socket
                        nt.links.new(mix.inputs[1].links[0].from_socket, surface)
    previous_camera, transparent = s.camera, s.render.film_transparent
    cam = bpy.data.cameras.new("EnvCam")
    probe = bpy.data.objects.new("EnvCam", cam)
    s.collection.objects.link(probe)
    try:
        for obj in hidden:
            obj.hide_render = True
        for obj in lights:
            obj.visible_camera = True
        _setup_cycles(s, samples=24)
        cam.type = "PANO"
        cam.panorama_type = "EQUIRECTANGULAR"
        probe.location = frame @ Vector((0, 0, probe_z))
        probe.rotation_euler = (frame.to_quaternion() @ Matrix.Rotation(-math.pi/2, 3, "Z").to_quaternion()
                                @ Matrix.Rotation(math.pi/2, 3, "X").to_quaternion()).to_euler()
        s.camera = probe
        s.render.resolution_x, s.render.resolution_y = 1024, 512
        s.render.film_transparent = False
        s.render.image_settings.file_format = "HDR"
        s.render.filepath = str(hdr_path)
        # RGBE is linear HDR. A bright softbox is not a reason to clip all emitters.
        _require_finished(bpy.ops.render.render(write_still=True), "渲染")
    finally:
        s.camera, s.render.film_transparent = previous_camera, transparent
        bpy.data.objects.remove(probe, do_unlink=True)
        bpy.data.cameras.remove(cam)
        for obj, flag in hidden.items():
            obj.hide_render = flag
        for obj, flag in lights.items():
            obj.visible_camera = flag
        if original is not None:
            nt.links.new(original, surface)


def _add_planar_bake_uv_preserving_orig(obj, orig_uv_name="Decoration UV"):
    mesh = obj.data
    if "BakeUV" in mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers["BakeUV"])
    bake_uv = mesh.uv_layers.new(name="BakeUV")
    bake_uv.active = True
    mesh.uv_layers[orig_uv_name].active_render = True

    coords = np.array([v.co[:] for v in mesh.vertices], dtype=np.float64)
    xs, ys = coords[:, 0], coords[:, 1]
    x_min, x_max = xs.min(), xs.max()
    x_span = max(1e-5, x_max - x_min)
    y_abs_max = max(1e-5, float(np.abs(ys).max()))
    uv_data = bake_uv.data
    pad_u = 0.015
    for poly in mesh.polygons:
        is_rim = (poly.material_index == 2)
        is_top = poly.normal.z >= 0.0
        for li in poly.loop_indices:
            vi = mesh.loops[li].vertex_index
            u = pad_u + (1.0 - 2.0 * pad_u) * ((xs[vi] - x_min) / x_span)
            yn = 0.5 + 0.5 * (ys[vi] / y_abs_max)
            v = (0.492 + 0.016 * yn) if is_rim else ((0.54 + 0.43 * yn) if is_top else (0.03 + 0.43 * yn))
            uv_data[li].uv = (float(u), float(v))


def _pin_uv_nodes(mats, uv_name):
    cleanup = []
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        uv_links = [(l.from_socket, l.to_socket) for l in nt.links
                    if l.from_node.type == "TEX_COORD" and l.from_socket.name == "UV"]
        implicit = [n.inputs["Vector"] for n in nt.nodes
                    if n.type == "TEX_IMAGE" and not n.inputs["Vector"].is_linked]
        if not (uv_links or implicit):
            continue
        uv_node = nt.nodes.new("ShaderNodeUVMap")
        uv_node.uv_map = uv_name
        for dst in [d for _, d in uv_links] + implicit:
            nt.links.new(uv_node.outputs["UV"], dst)
        cleanup.append((nt, uv_node, uv_links))
    return cleanup


def _restore_uv_nodes(cleanup):
    for nt, node, links in cleanup:
        nt.nodes.remove(node)
        for src, dst in links:
            nt.links.new(src, dst)


def _bake_surface_map(obj, mats, res_w, res_h, samples=1, margin=8, *, packed=False):
    """Bake linear color or both scalar PBR channels in one non-color emission pass."""
    if len(mats) == 1 and mats[0].use_nodes:
        bsdf = next((n for n in mats[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf:
            names = ("Roughness", "Metallic") if packed else ("Base Color",)
            sockets = [bsdf.inputs[name] for name in names]
            if all(not sock.is_linked for sock in sockets):
                rgba = (1, *(s.default_value for s in sockets), 1) if packed else (*sockets[0].default_value[:3], 1)
                return np.broadcast_to(np.asarray(rgba, dtype=np.float32), (res_h, res_w, 4))
    bpy.context.scene.cycles.samples = samples
    img = bpy.data.images.new("_wf_bk", width=res_w, height=res_h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = "Non-Color"
    saved = []
    ao_saved = []
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for n in nt.nodes:
            if n.type in ("AMBIENT_OCCLUSION", "BEVEL") and getattr(n, "samples", 1) > 1:
                ao_saved.append((n, n.samples))
                n.samples = 1
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not bsdf or not out_node:
            continue
        orig = out_node.inputs["Surface"].links[0].from_socket if out_node.inputs["Surface"].is_linked else None
        emit = nt.nodes.new("ShaderNodeEmission")
        combine = None
        if packed:
            combine = nt.nodes.new("ShaderNodeCombineColor")
            combine.inputs[0].default_value = 1.0
            for idx, name in enumerate(("Roughness", "Metallic"), start=1):
                sock = bsdf.inputs[name]
                if sock.is_linked:
                    nt.links.new(sock.links[0].from_socket, combine.inputs[idx])
                else:
                    combine.inputs[idx].default_value = sock.default_value
            nt.links.new(combine.outputs[0], emit.inputs["Color"])
        else:
            sock = bsdf.inputs["Base Color"]
            if sock.is_linked:
                nt.links.new(sock.links[0].from_socket, emit.inputs["Color"])
            else:
                emit.inputs["Color"].default_value = sock.default_value
        nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        for n in nt.nodes:
            n.select = False
        tex.select = True
        nt.nodes.active = tex
        saved.append((nt, out_node, orig, emit, tex, combine))

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    _require_finished(bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True), "颜色或材质烘焙")
    px = _pixels(img)
    for nt, out_node, orig, emit, tex, combine in saved:
        if combine:
            nt.nodes.remove(combine)
        if orig:
            nt.links.new(orig, out_node.inputs["Surface"])
        nt.nodes.remove(emit)
        nt.nodes.remove(tex)
    for n, old_s in ao_saved:
        n.samples = old_s
    bpy.data.images.remove(img)
    return px


def _bake_normal_and_ao(obj, mats, res_w, res_h, margin=8, ao_samples=10, bake_ao=True):
    bpy.context.scene.cycles.samples = 1
    img_n = bpy.data.images.new("_wf_nrm", width=res_w, height=res_h, alpha=False, float_buffer=True)
    img_n.colorspace_settings.name = "Non-Color"
    tns = []
    ao_saved = []
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for n in nt.nodes:
            if n.type in ("AMBIENT_OCCLUSION", "BEVEL") and getattr(n, "samples", 1) > 1:
                ao_saved.append((n, n.samples))
                n.samples = 1
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img_n
        for n in nt.nodes:
            n.select = False
        tex.select = True
        nt.nodes.active = tex
        tns.append((nt, tex))
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    _require_finished(bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=margin, use_clear=True), "法线烘焙")
    px_n = _pixels(img_n)
    for nt, tex in tns:
        nt.nodes.remove(tex)
    for n, old_s in ao_saved:
        n.samples = old_s
    bpy.data.images.remove(img_n)

    if not bake_ao:
        return px_n, None

    bpy.context.scene.cycles.samples = ao_samples
    img_ao = bpy.data.images.new("_wf_ao", width=res_w, height=res_h, alpha=False, float_buffer=True)
    img_ao.colorspace_settings.name = "Non-Color"
    tns = []
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img_ao
        for n in nt.nodes:
            n.select = False
        tex.select = True
        nt.nodes.active = tex
        tns.append((nt, tex))
    _require_finished(bpy.ops.object.bake(type="AO", margin=margin, use_clear=True), "AO 烘焙")
    px_ao = _pixels(img_ao)
    for nt, tex in tns:
        nt.nodes.remove(tex)
    bpy.data.images.remove(img_ao)
    return px_n, px_ao


def _make_baked_pbr_mat(name, col_path, orm_path, nrm_path, sheen=0.0, sheen_rough=0.5, sheen_tint=None, coat=0.0, coat_rough=0.03):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = bpy.data.images.load(str(col_path))
    tc.image.colorspace_settings.name = "sRGB"
    nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])

    t_orm = nt.nodes.new("ShaderNodeTexImage")
    t_orm.image = bpy.data.images.load(str(orm_path))
    t_orm.image.colorspace_settings.name = "Non-Color"
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(t_orm.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
    nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])

    gltf_out = nt.nodes.new("ShaderNodeGroup")
    gltf_out.node_tree = _get_or_create_gltf_ao_group()
    nt.links.new(sep.outputs["Red"], gltf_out.inputs["Occlusion"])

    t_nrm = nt.nodes.new("ShaderNodeTexImage")
    t_nrm.image = bpy.data.images.load(str(nrm_path))
    t_nrm.image.colorspace_settings.name = "Non-Color"
    nmap = nt.nodes.new("ShaderNodeNormalMap")
    nmap.inputs["Strength"].default_value = 1.0
    nt.links.new(t_nrm.outputs["Color"], nmap.inputs["Color"])
    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if sheen > 0.0:
        bsdf.inputs["Sheen Weight"].default_value = sheen
        bsdf.inputs["Sheen Roughness"].default_value = sheen_rough
        if sheen_tint is not None and "Sheen Tint" in bsdf.inputs:
            bsdf.inputs["Sheen Tint"].default_value = (*sheen_tint, 1.0)
    if coat > 0.0 and "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = coat
        if "Coat Roughness" in bsdf.inputs:
            bsdf.inputs["Coat Roughness"].default_value = coat_rough
    return mat


def _save_webp(source, path, quality):
    """Keep the original image available for a lower-quality retry."""
    im = source.copy()
    try:
        # A file-backed image may still be lazy. Load before switching the path.
        if not all(im.size):
            raise ValueError(f"Cannot read texture: {im.filepath_raw}")
        im.filepath_raw, im.file_format = str(path), "WEBP"
        im.save(quality=quality)
    finally:
        bpy.data.images.remove(im)


def _share_atlas_webp(materials):
    # Blender can embed ready-made WebP files directly. Otherwise it encodes
    # the entire atlas for every finish before deduplicating identical images.
    images = {}
    for material in materials:
        for node in material.node_tree.nodes:
            if node.type != "TEX_IMAGE" or not node.image:
                continue
            source = node.image
            if source not in images:
                path = Path(source.filepath_raw).with_suffix(".webp")
                _save_webp(source, path, 95)
                image = bpy.data.images.load(str(path))
                image.colorspace_settings.name = source.colorspace_settings.name
                images[source] = image
            node.image = images[source]


def _bake_atlas_group(objs, work_dir, tag, res_w, res_h, margin=8, ao_samples=20, island_margin=0.006, sheen=0.0, sheen_rough=0.5, sheen_tint=None, coat=0.0, coat_rough=0.03):
    if objs[0].data.users > 1:
        objs[0].data = objs[0].data.copy()
    if len(objs) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        _require_finished(bpy.ops.object.join(), "合并网格")
    obj = objs[0]
    mats = list({slot.material for slot in obj.material_slots if slot.material})
    if len(obj.data.polygons) > 15000 and island_margin > 0.002:
        island_margin = 0.0018
        margin = min(margin, 4)
    # Preserve both explicit UVMap inputs and the original implicit image coordinates.
    layers = obj.data.uv_layers
    original = next((layer for layer in layers if layer.active_render), layers.active)
    orig_uv_name = original.name if original else None
    bake = layers.new(name="BakeUV", do_init=False)
    bake.active = True
    if orig_uv_name:
        layers[orig_uv_name].active_render = True
    bake_name = bake.name

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    _require_finished(bpy.ops.uv.smart_project(angle_limit=math.radians(80.0), island_margin=island_margin, scale_to_bounds=True), "UV 展开")
    bpy.ops.object.mode_set(mode="OBJECT")

    cleanup = _pin_uv_nodes(mats, orig_uv_name) if orig_uv_name else []
    print(f"  BAKE [{tag} {res_w}x{res_h}] mats={len(mats)} island_margin={island_margin} preserve_uv={orig_uv_name}", flush=True)
    px_col = _bake_surface_map(obj, mats, res_w, res_h, margin=margin)
    px_rm = _bake_surface_map(obj, mats, res_w, res_h, margin=margin, packed=True)
    px_nrm, px_ao = _bake_normal_and_ao(obj, mats, res_w, res_h, margin=margin, ao_samples=ao_samples)
    _restore_uv_nodes(cleanup)

    ao_r = np.clip(px_ao[:, :, 0:1], 0.25, 1.0)
    orm = np.ones((res_h, res_w, 4), dtype=np.float32)
    orm[:, :, 0] = ao_r[:, :, 0]
    orm[:, :, 1] = np.clip(px_rm[:, :, 1], 0.04, 0.98)
    orm[:, :, 2] = np.clip(px_rm[:, :, 2], 0.0, 1.0)
    c_p, o_p, n_p = work_dir / f"{tag}_col.jpg", work_dir / f"{tag}_orm.png", work_dir / f"{tag}_nrm.png"
    _save_image_np(px_col, res_w, res_h, c_p, is_srgb=True, fmt="JPEG")
    _save_image_np(orm, res_w, res_h, o_p, is_srgb=False, fmt="PNG")
    _save_image_np(px_nrm, res_w, res_h, n_p, is_srgb=False, fmt="PNG")

    for name in list(layers.keys()):
        if name != bake_name:
            layers.remove(layers[name])
    layers[bake_name].name = "UVMap"
    layers["UVMap"].active = layers["UVMap"].active_render = True
    # Separate only the optical finishes. All variants share this atlas.
    base = _make_baked_pbr_mat(f"{tag}_baked", c_p, o_p, n_p, sheen=sheen, sheen_rough=sheen_rough,
                               sheen_tint=sheen_tint, coat=coat, coat_rough=coat_rough)
    # Texture inputs (including normal and AO) are already baked per face.
    # Share a draw call only for identical remaining glTF factors and sidedness.
    variants = {}
    finishes = []
    remap = []
    for slot in obj.material_slots:
        src = slot.material
        values = _principled_extras(src)
        cull = bool(src and src.use_backface_culling)
        key = (cull, tuple(values.items()))
        if key not in variants:
            mat = base
            if values or cull:
                mat = base.copy()
                _apply_principled_extras(mat, values, cull)
            variants[key] = len(finishes)
            finishes.append(mat)
        remap.append(variants[key])
    if finishes:
        mesh = obj.data
        indices = np.empty(len(mesh.polygons), np.int32)
        mesh.polygons.foreach_get("material_index", indices)
        mesh.materials.clear()
        for mat in finishes:
            mesh.materials.append(mat)
        mesh.polygons.foreach_set("material_index", np.asarray(remap, np.int32)[indices])
        if len(finishes) > 1:
            _share_atlas_webp(finishes)
    return obj


def _assign_box_uv(objs, uv_scale=1.0):
    """Project in world space, or in scaled local space for linked instances."""
    instances = {}
    shared = {o.data for o in objs if o.data.users > 1}
    for o in objs:
        mesh = o.data
        if not mesh.polygons:
            continue
        mw = o.matrix_world
        if mesh in shared:
            # Sharing UVs in *world* space would make the last object's transform
            # win. Preserve instancing for equal scales and isolate non-tile users.
            scale = tuple(round(x, 6) for x in mw.to_scale())
            key = (mesh, scale)
            if key in instances:
                o.data = instances[key]
                continue
            mw = Matrix.Diagonal((*scale, 1))
            o.data = mesh = instances[key] = mesh.copy()
        while mesh.uv_layers:
            mesh.uv_layers.remove(mesh.uv_layers[0])
        layer = mesh.uv_layers.new(name="UVMap", do_init=False)
        # Vectorize the hot per-loop path. Nonuniform scales require inverse-transpose normals.
        xyz = np.empty((len(mesh.vertices), 3), np.float32)
        normals = np.empty((len(mesh.polygons), 3), np.float32)
        counts = np.empty(len(mesh.polygons), np.int32)
        indices = np.empty(len(mesh.loops), np.int32)
        mesh.vertices.foreach_get("co", xyz.ravel())
        mesh.polygons.foreach_get("normal", normals.ravel())
        mesh.polygons.foreach_get("loop_total", counts)
        mesh.loops.foreach_get("vertex_index", indices)
        transform = np.asarray(mw, dtype=np.float32)
        xyz = (xyz @ transform[:3, :3].T + transform[:3, 3]) * uv_scale
        normals = normals @ np.asarray(mw.to_3x3().inverted_safe(), dtype=np.float32)
        axis = np.repeat(np.abs(normals).argmax(axis=1), counts)
        uv = np.empty((len(indices), 2), np.float32)
        uv[:, 0] = xyz[indices, np.where(axis == 0, 1, 0)]
        uv[:, 1] = xyz[indices, np.where(axis == 2, 1, 2)]
        layer.data.foreach_set("uv", uv.ravel())


def _make_tile_seamless(arr, *, normal=False):
    """Blend shifted tiles across both edges, then restore unit tangent normals."""
    def _blend_axis(rgb, axis):
        n = rgb.shape[axis]
        shifted = np.roll(rgb, n // 2, axis=axis)
        t = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
        w = 0.5 - 0.5 * np.cos(2.0 * np.pi * t)
        shape = [1, 1, 1]
        shape[axis] = n
        m = w.reshape(shape)
        if normal:
            # Variance compensation can flip a steep normal below the tangent plane.
            return rgb * m + shifted * (1.0 - m)
        mean = rgb.mean(axis=(0, 1), keepdims=True)
        denom = np.sqrt(np.maximum(1e-4, m * m + (1.0 - m) * (1.0 - m)))
        return mean + ((rgb - mean) * m + (shifted - mean) * (1.0 - m)) / denom

    rgb = _blend_axis(arr[:, :, :3].astype(np.float32), axis=1)
    rgb = _blend_axis(rgb, axis=0)
    out = arr.copy()
    if normal:
        vec = rgb * 2.0 - 1.0
        length = np.linalg.norm(vec, axis=2, keepdims=True)
        vec = np.where(length > 1e-6, vec / np.maximum(length, 1e-6), np.array([0, 0, 1], np.float32))
        rgb = vec * 0.5 + 0.5
    out[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    return out


def _swatch_material(src, uv_scale):
    """Unroll masonry onto the sample plane. Object Z is constant there."""
    if not any(n.type == "TEX_BRICK" for n in src.node_tree.nodes):
        return src
    mat = src.copy()
    nt = mat.node_tree
    for brick in list(nt.nodes):
        if brick.type != "TEX_BRICK":
            continue
        sizes = [brick.inputs[k] for k in ("Scale", "Brick Width", "Row Height")]
        if any(s.is_linked or s.default_value <= 0 for s in sizes):
            continue
        scale, width, height = (s.default_value for s in sizes)
        # Both ends must meet on a full course, including staggered bonds.
        rows = brick.offset_frequency if brick.offset else 1
        periods = (width / scale, height * rows / scale)
        span = [p * max(1, round(1 / (uv_scale * p))) for p in periods]
        uv = nt.nodes.new("ShaderNodeTexCoord")
        mapping = nt.nodes.new("ShaderNodeVectorMath")
        mapping.operation = "MULTIPLY"
        mapping.inputs[1].default_value = (*span, 1.0)
        nt.links.new(uv.outputs["UV"], mapping.inputs[0])
        nt.links.new(mapping.outputs[0], brick.inputs["Vector"])
    return mat


def _bake_material_tiles(objs, work_dir, tile_res=256, uv_scale=1.0, sample_span=2.0):
    """Reuse a procedural PBR tile for each distinct material on box-projected meshes."""
    _assign_box_uv(objs, uv_scale=uv_scale)
    tile_dir = work_dir / "tiles"
    tile_dir.mkdir(parents=True, exist_ok=True)

    # Create a tiny hidden flat swatch plane facing +Z with UVs [0,1]x[0,1]
    bm_plane_mesh = bpy.data.meshes.new("_wf_swatch_m")
    bm_plane_mesh.from_pydata(
        [(-sample_span * 0.5, -sample_span * 0.5, 0.0), (sample_span * 0.5, -sample_span * 0.5, 0.0),
         (sample_span * 0.5, sample_span * 0.5, 0.0), (-sample_span * 0.5, sample_span * 0.5, 0.0)],
        [], [(0, 1, 2, 3)],
    )
    uv_l = bm_plane_mesh.uv_layers.new(name="UVMap").data
    for li, uv in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
        uv_l[li].uv = uv
    swatch = bpy.data.objects.new("_wf_swatch", bm_plane_mesh)
    bpy.context.scene.collection.objects.link(swatch)

    # Keep order, but never merge distinct Blender datablocks by display name.
    uniq = dict.fromkeys(slot.material for o in objs for slot in o.material_slots if slot.material)
    print(f"  TILE BAKE: {len(uniq)} unique materials @ {tile_res}x{tile_res}", flush=True)
    rebuilt = {}
    # Isolate the two-triangle swatch and avoid GPU setup for each tiny bake.
    scene = bpy.context.scene
    prev_device = scene.cycles.device
    prev_hidden = {o: o.hide_render for o in scene.objects}
    for o in scene.objects:
        if o != swatch:
            o.hide_render = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prev_backend = prefs.compute_device_type
    prefs.compute_device_type = "NONE"
    scene.cycles.device = "CPU"
    try:
        for idx, orig_mat in enumerate(uniq):
            if not orig_mat.use_nodes:
                rebuilt[orig_mat] = orig_mat
                continue
            if _is_transmissive_mat(orig_mat):
                rebuilt[orig_mat] = _constant_material(orig_mat)
                continue
            swatch.data.materials.clear()
            sample = _swatch_material(orig_mat, uv_scale)
            swatch.data.materials.append(sample)

            bs = next((n for n in orig_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            es = bs.inputs.get("Emission Strength") if bs else None
            no_emit = (es is None) or (not es.is_linked and float(es.default_value) == 0.0)
            simple_bsdf = bool(bs and no_emit and all(n.type not in ("MIX_SHADER", "ADD_SHADER", "EMISSION") for n in orig_mat.node_tree.nodes))
            has_unlinked_col = bool(simple_bsdf and not bs.inputs["Base Color"].is_linked)
            if has_unlinked_col:
                c0 = tuple(bs.inputs["Base Color"].default_value)[:3]
                px_col = np.array([[(*c0, 1.0)]], dtype=np.float32)
                px_col.setflags(write=False)
            else:
                px_col = _bake_surface_map(swatch, [sample], tile_res, tile_res, samples=1, margin=0)

            has_unlinked_rm = bool(simple_bsdf and not bs.inputs["Roughness"].is_linked and not bs.inputs["Metallic"].is_linked)
            if has_unlinked_rm:
                r0 = float(bs.inputs["Roughness"].default_value)
                m0 = float(bs.inputs["Metallic"].default_value)
                px_rm = np.array([[[1.0, r0, m0, 1.0]]], dtype=np.float32)
                px_rm.setflags(write=False)
            else:
                px_rm = _bake_surface_map(swatch, [sample], tile_res, tile_res, samples=1, margin=0, packed=True)
            px_nrm = None
            if bs and bs.inputs["Normal"].is_linked:
                px_nrm, _ = _bake_normal_and_ao(swatch, [sample], tile_res, tile_res, margin=0, ao_samples=1, bake_ao=False)

            if sample != orig_mat:
                bpy.data.materials.remove(sample, do_unlink=True)
            has_grid = any(n.type in ("TEX_BRICK", "TEX_CHECKER", "TEX_WAVE") for n in orig_mat.node_tree.nodes)
            if not has_grid:
                if px_col.flags.writeable:
                    px_col = _make_tile_seamless(px_col)
                if px_rm.flags.writeable:
                    px_rm = _make_tile_seamless(px_rm)
                if px_nrm is not None:
                    px_nrm = _make_tile_seamless(px_nrm, normal=True)

            nm = bpy.data.materials.new(f"wf_{orig_mat.name}")
            nm.use_nodes = True
            nt = nm.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

            if px_col.flags.writeable:
                c_p = tile_dir / f"m{idx:03d}_col.png"
                _save_image_np(px_col, tile_res, tile_res, c_p, is_srgb=True)
                tc = nt.nodes.new("ShaderNodeTexImage")
                tc.image = bpy.data.images.load(str(c_p))
                tc.image.colorspace_settings.name = "sRGB"
                nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])
            else:
                bsdf.inputs["Base Color"].default_value = tuple(px_col[0, 0])
            mean_rgh = float(np.clip(px_rm[:, :, 1].mean(), 0.06, 0.96))
            mean_met = float(np.clip(px_rm[:, :, 2].mean(), 0.0, 1.0))
            rgh_var = float(px_rm[:, :, 1].std())
            if rgh_var > 0.008 or float(px_rm[:, :, 2].std()) > 0.008:
                orm = np.ones((tile_res, tile_res, 4), dtype=np.float32)
                orm[:, :, 0] = 1.0
                orm[:, :, 1] = np.clip(px_rm[:, :, 1], 0.06, 0.96)
                orm[:, :, 2] = np.clip(px_rm[:, :, 2], 0.0, 1.0)
                o_p = tile_dir / f"m{idx:03d}_orm.png"
                _save_image_np(orm, tile_res, tile_res, o_p, is_srgb=False, fmt="PNG")
                to = nt.nodes.new("ShaderNodeTexImage")
                to.image = bpy.data.images.load(str(o_p))
                to.image.colorspace_settings.name = "Non-Color"
                sep = nt.nodes.new("ShaderNodeSeparateColor")
                nt.links.new(to.outputs["Color"], sep.inputs["Color"])
                nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
                nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
            else:
                bsdf.inputs["Roughness"].default_value = mean_rgh
                bsdf.inputs["Metallic"].default_value = mean_met

            if px_nrm is not None and float(np.abs(px_nrm[:, :, :2] - 0.5).max()) >= 0.008:
                n_p = tile_dir / f"m{idx:03d}_nrm.png"
                _save_image_np(px_nrm, tile_res, tile_res, n_p, is_srgb=False, fmt="PNG")
                tn = nt.nodes.new("ShaderNodeTexImage")
                tn.image = bpy.data.images.load(str(n_p))
                tn.image.colorspace_settings.name = "Non-Color"
                nmap = nt.nodes.new("ShaderNodeNormalMap")
                nmap.inputs["Strength"].default_value = 1.0
                nt.links.new(tn.outputs["Color"], nmap.inputs["Color"])
                nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

            _apply_principled_extras(nm, _principled_extras(orig_mat), orig_mat.use_backface_culling)
            rebuilt[orig_mat] = nm
    finally:
        prefs.compute_device_type = prev_backend
        scene.cycles.device = prev_device
        for o, was_hidden in prev_hidden.items():
            if o.name in bpy.data.objects:
                o.hide_render = was_hidden

    bpy.data.objects.remove(swatch, do_unlink=True)
    bpy.data.meshes.remove(bm_plane_mesh)

    for o in objs:
        for slot in o.material_slots:
            if slot.material in rebuilt:
                slot.material = rebuilt[slot.material]


def _bake_vertex_ao(objs, ao_distance, ao_samples=8, render_samples=1, attr_name="_wf_ao"):
    """Bake real Cycles raytraced ambient occlusion into corner COLOR_0 via one merged CPU proxy.
    One BVH + one bake call avoids per-object Cycles/OptiX recompilation (hundreds of times faster).
    Shared mesh datablocks bake once from a representative instance while all instances occlude.
    """
    scene = bpy.context.scene
    trans_objs = {
        o for o in objs
        if any(s.material and _is_transmissive_mat(s.material) for s in o.material_slots)
    }
    solid_objs = [o for o in objs if o not in trans_objs]
    if not solid_objs:
        return False

    seen_data = set()
    bake_targets = []
    for o in solid_objs:
        if o.data in seen_data or not o.data.polygons:
            continue
        seen_data.add(o.data)
        bake_targets.append(o)

    prefs = bpy.context.preferences.addons["cycles"].preferences
    saved_backend = prefs.compute_device_type
    saved_device = scene.cycles.device
    saved_samples = scene.cycles.samples
    saved_denoise = scene.cycles.use_denoising
    saved_margin = scene.render.bake.margin
    saved_hide = {o: o.hide_render for o in trans_objs}
    for o in bake_targets:
        saved_hide[o] = o.hide_render

    ao_mat = bpy.data.materials.new("_wf_ao_bake_mat")
    ao_mat.use_nodes = True
    nt = ao_mat.node_tree
    nt.nodes.clear()
    n_ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    n_ao.samples = ao_samples
    n_ao.inside = False
    n_ao.only_local = False
    n_ao.inputs["Distance"].default_value = float(ao_distance)
    n_em = nt.nodes.new("ShaderNodeEmission")
    n_out = nt.nodes.new("ShaderNodeOutputMaterial")
    nt.links.new(n_ao.outputs["AO"], n_em.inputs["Color"])
    nt.links.new(n_em.outputs["Emission"], n_out.inputs["Surface"])

    copies = []
    copy_names = []
    joined = None
    t0 = time.monotonic()
    total_verts = sum(len(o.data.vertices) for o in bake_targets)
    print(f"  VERTEX AO BAKE: targets={len(bake_targets)}/{len(solid_objs)} verts={total_verts:,} dist={ao_distance:.2f} ao_spp={ao_samples}", flush=True)
    try:
        for o in trans_objs:
            o.hide_render = True
        for idx, o in enumerate(bake_targets):
            cp = o.copy()
            cp.data = o.data.copy()
            cp.parent = None
            cp.matrix_world = o.matrix_world.copy()
            # Keep exact mapping back to (object index, original vertex index) regardless of join order
            d = cp.data
            n_v = len(d.vertices)
            for a_nm in list(d.color_attributes.keys()):
                d.color_attributes.remove(d.color_attributes[a_nm])
            for a_nm in ("_wf_oid", "_wf_lid"):
                old_i = d.attributes.get(a_nm)
                if old_i is not None:
                    d.attributes.remove(old_i)
            oid_a = d.attributes.new("_wf_oid", "INT", "POINT")
            lid_a = d.attributes.new("_wf_lid", "INT", "POINT")
            oid_a.data.foreach_set("value", np.full(n_v, idx, dtype=np.int32))
            lid_a.data.foreach_set("value", np.arange(n_v, dtype=np.int32))
            attr = d.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="POINT")
            d.color_attributes.active_color = attr
            d.color_attributes.render_color_index = list(d.color_attributes).index(attr)
            d.materials.clear()
            d.materials.append(ao_mat)
            d.polygons.foreach_set("material_index", np.zeros(len(d.polygons), dtype=np.int32))
            cp.hide_render = False
            scene.collection.objects.link(cp)
            copies.append(cp)
            copy_names.append(cp.name)
            o.hide_render = True

        bpy.ops.object.select_all(action="DESELECT")
        for cp in copies:
            cp.select_set(True)
        bpy.context.view_layer.objects.active = copies[0]
        if len(copies) > 1:
            _require_finished(bpy.ops.object.join(), "合并 AO 烘焙代理")
        joined = bpy.context.view_layer.objects.active

        prefs.compute_device_type = "NONE"
        scene.cycles.device = "CPU"
        scene.cycles.samples = render_samples
        scene.cycles.use_denoising = False
        scene.render.bake.margin = 0
        _require_finished(
            bpy.ops.object.bake(type="EMIT", target="VERTEX_COLORS", use_clear=True),
            "顶点 AO 烘焙",
        )

        jd = joined.data
        n_all = len(jd.vertices)
        oids = np.empty(n_all, dtype=np.int32)
        lids = np.empty(n_all, dtype=np.int32)
        cols = np.empty(n_all * 4, dtype=np.float32)
        jd.attributes["_wf_oid"].data.foreach_get("value", oids)
        jd.attributes["_wf_lid"].data.foreach_get("value", lids)
        jd.color_attributes[attr_name].data.foreach_get("color", cols)
        cols = cols.reshape(n_all, 4)

        order = np.argsort(oids, kind="stable")
        oids_s, lids_s, cols_s = oids[order], lids[order], cols[order]
        splits = np.searchsorted(oids_s, np.arange(len(bake_targets) + 1))
        for idx, o in enumerate(bake_targets):
            d = o.data
            old = d.color_attributes.get(attr_name)
            if old is not None:
                d.color_attributes.remove(old)
            attr = d.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="POINT")
            d.color_attributes.active_color = attr
            d.color_attributes.render_color_index = list(d.color_attributes).index(attr)
            out_arr = np.ones((len(d.vertices), 4), dtype=np.float32)
            s0, s1 = splits[idx], splits[idx + 1]
            if s1 > s0:
                ao_vals = np.clip(np.nan_to_num(cols_s[s0:s1, 0], nan=1.0, posinf=1.0, neginf=0.0), 0.0, 1.0)
                li = lids_s[s0:s1]
                out_arr[li, 0] = ao_vals
                out_arr[li, 1] = ao_vals
                out_arr[li, 2] = ao_vals
            attr.data.foreach_set("color", out_arr.ravel())

        for o in trans_objs:
            d = o.data
            if d in seen_data:
                continue
            seen_data.add(d)
            if d.color_attributes.get(attr_name) is None:
                attr = d.color_attributes.new(name=attr_name, type="FLOAT_COLOR", domain="POINT")
                attr.data.foreach_set("color", np.ones(len(attr.data) * 4, dtype=np.float32))

        v = np.clip(cols[:, 0], 0.0, 1.0)
        print(f"  VERTEX AO DONE in {time.monotonic() - t0:.2f}s (p10={np.percentile(v, 10):.3f} med={np.median(v):.3f} p75={np.percentile(v, 75):.3f} p95={np.percentile(v, 95):.3f})", flush=True)
        return True
    finally:
        if joined is not None:
            try:
                jname = joined.name
            except ReferenceError:
                jname = None
            if jname and jname in bpy.data.objects:
                jmesh = joined.data
                bpy.data.objects.remove(joined, do_unlink=True)
                if jmesh and jmesh.users == 0:
                    bpy.data.meshes.remove(jmesh)
        for cname in copy_names:
            ob = bpy.data.objects.get(cname)
            if ob is not None:
                cmesh = ob.data
                bpy.data.objects.remove(ob, do_unlink=True)
                if cmesh and cmesh.users == 0:
                    bpy.data.meshes.remove(cmesh)
        for o, was_hidden in saved_hide.items():
            if o.name in bpy.data.objects:
                o.hide_render = was_hidden
        prefs.compute_device_type = saved_backend
        scene.cycles.device = saved_device
        scene.cycles.samples = saved_samples
        scene.cycles.use_denoising = saved_denoise
        scene.render.bake.margin = saved_margin
        bpy.data.materials.remove(ao_mat, do_unlink=True)


def _fit_glb(path, limit):
    """Only retry texture encoding, never mesh/Draco. Input is Blender's single-buffer GLB.
    Over-budget outputs emit a soft warning and keep the smallest valid GLB rather than failing.
    """
    raw = path.read_bytes()
    magic, version, size, json_len, kind = struct.unpack_from("<4sIII4s", raw)
    if (magic, version, size, kind) != (b"glTF", 2, len(raw), b"JSON"):
        raise ValueError("GLB 文件头或长度异常")
    if limit <= 0:
        print("  [软上限提示] 离线页面资源已超出目标预算，保留原画质纹理继续导出", flush=True)
        return raw
    if size <= limit:
        return raw
    json_end = 20 + json_len
    bin_len, kind = struct.unpack_from("<I4s", raw, json_end)
    doc = json.loads(raw[20:json_end])
    if kind != b"BIN\0" or json_end + 8 + bin_len != size or len(doc["buffers"]) != 1:
        raise ValueError("仅支持单缓冲区 JSON + BIN 的 GLB 重压缩")
    declared = doc["buffers"][0]["byteLength"]
    if not 0 <= bin_len - declared <= 3:
        raise ValueError("GLB 缓冲区长度异常")
    views = doc["bufferViews"]
    sources = {Path(im.filepath_raw).stem: im for im in bpy.data.images
               if im.filepath_raw and im.file_format != "WEBP"}
    images = {im["bufferView"]: sources[im["name"]] for im in doc.get("images", [])
              if im.get("mimeType") == "image/webp" and im.get("name") in sources}
    if len(raw) - sum(views[i]["byteLength"] for i in images) >= limit:
        print("  [软上限提示] 几何或不可压缩数据已超出目标预算，保留原画质纹理继续导出", flush=True)
        return raw

    # Always encode from the source maps. Keep all other buffer views byte-identical.
    binary = memoryview(raw)[json_end + 8:]
    order = sorted(range(len(views)), key=lambda i: views[i].get("byteOffset", 0))
    end = 0
    for idx in order:
        view = views[idx]
        start = view.get("byteOffset", 0)
        if view["buffer"] != 0 or start < end or start + view["byteLength"] > declared:
            raise ValueError("GLB bufferView 重叠、越界或引用外部缓冲区")
        end = start + view["byteLength"]
    original = [v.copy() for v in views]
    tmp = path.with_suffix(".webp")
    best = raw
    for quality in (92, 88, 82, 74):
        buf = bytearray()
        cursor = 0
        for idx in order:
            view = original[idx]
            start = view.get("byteOffset", 0)
            # Preserve gaps and trailing bytes too. Shift later offsets by multiples of four.
            buf.extend(binary[cursor:start])
            cursor = start + view["byteLength"]
            data = binary[start:cursor]
            if idx in images:
                try:
                    _save_webp(images[idx], tmp, quality)
                    if tmp.stat().st_size < len(data):
                        data = tmp.read_bytes()
                        if (data[:4] != b"RIFF" or data[8:12] != b"WEBP"
                                or int.from_bytes(data[4:8], "little") + 8 != len(data)):
                            raise ValueError("WebP 文件头或长度异常")
                finally:
                    tmp.unlink(missing_ok=True)
            views[idx].update(byteOffset=len(buf), byteLength=len(data))
            buf.extend(data)
            buf.extend(bytes((cursor - len(buf)) % 4))
        buf.extend(binary[cursor:])
        doc["buffers"][0]["byteLength"] = declared + len(buf) - bin_len
        meta = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode()
        meta += b" " * (-len(meta) % 4)
        size = 28 + len(meta) + len(buf)
        print(f"  WebP q={quality}: {size / 2**20:.2f} MiB", flush=True)
        encoded = b"".join((struct.pack("<4sIII4s", b"glTF", 2, size, len(meta), b"JSON"),
                            meta, struct.pack("<I4s", len(buf), b"BIN\0"), buf))
        if size < len(best):
            best = encoded
        if size <= limit:
            path.write_bytes(encoded)
            return encoded
    if len(best) < len(raw):
        path.write_bytes(best)
    print(f"  [软上限提示] 已压至最小 {len(best) / 2**20:.2f} MiB，仍高于目标预算（继续输出成品）", flush=True)
    return best


def _check_offline_files(include_draco):
    files = REQUIRED_THREE_FILES + (REQUIRED_DRACO_FILES if include_draco else ())
    missing = [f for f in files if not (THREE_CACHE / f).is_file() or not (THREE_CACHE / f).stat().st_size]
    if missing:
        raise FileNotFoundError(
            f"缺少本地 Three.js r170 缓存：{THREE_CACHE}（缺失：{missing}）。请先将 Three.js r170 模块放入该目录。"
        )


def _build_offline_importmap(include_draco=False):
    def js_data_uri(text):
        return "data:text/javascript;base64," + base64.b64encode(text.encode("utf-8")).decode("ascii")

    three_js = (THREE_CACHE / "three.module.min.js").read_text(encoding="utf-8")
    buf_js = (THREE_CACHE / "BufferGeometryUtils.js").read_text(encoding="utf-8")
    orbit_js = (THREE_CACHE / "OrbitControls.js").read_text(encoding="utf-8")
    rgbe_js = (THREE_CACHE / "RGBELoader.js").read_text(encoding="utf-8")
    gltf_js = (THREE_CACHE / "GLTFLoader.js").read_text(encoding="utf-8")
    gltf_js = gltf_js.replace("'../utils/BufferGeometryUtils.js'", "'three/addons/utils/BufferGeometryUtils.js'")
    gltf_js = gltf_js.replace('"../utils/BufferGeometryUtils.js"', '"three/addons/utils/BufferGeometryUtils.js"')
    imports = {
        "three": js_data_uri(three_js),
        "three/addons/controls/OrbitControls.js": js_data_uri(orbit_js),
        "three/addons/loaders/GLTFLoader.js": js_data_uri(gltf_js),
        "three/addons/loaders/RGBELoader.js": js_data_uri(rgbe_js),
        "three/addons/utils/BufferGeometryUtils.js": js_data_uri(buf_js),
    }
    if include_draco:
        draco_js = (THREE_CACHE / "DRACOLoader.js").read_text(encoding="utf-8")
        imports["three/addons/loaders/DRACOLoader.js"] = js_data_uri(draco_js)
    return json.dumps({"imports": imports}, separators=(",", ":"))


def _write_html(
    out_html: Path,
    *,
    title: str,
    subtitle: str,
    hdr_path: Path,
    glb_path: Path,
    shadow_path: Path,
    shadow_w: float,
    shadow_h: float,
    shadow_y: float,
    shadow_opacity: float,
    home_pos: tuple[float, float, float],
    home_tgt: tuple[float, float, float],
    exposure_ev: float,
    view_lut: str,
    sun: dict | None,
    max_distance: float,
    safe_min_dist: float,
    bg_inner: str,
    bg_mid: str,
    bg_outer: str,
    use_draco: bool = False,
    max_html_mb: float = 15.0,
):
    importmap_json = _build_offline_importmap(include_draco=use_draco)
    b64_hdr = base64.b64encode(hdr_path.read_bytes()).decode("ascii")
    # Only opacity is sampled. Do not embed the shaded RGB of the receiver.
    shadow_img = bpy.data.images.load(str(shadow_path))
    try:
        alpha = _pixels(shadow_img)[..., 3:4]
        mask_path = shadow_path.with_name("shadow_mask.png")
        _save_image_np(np.broadcast_to(alpha, (*alpha.shape[:2], 3)), *shadow_img.size, mask_path, is_srgb=False)
        b64_shadow = base64.b64encode(mask_path.read_bytes()).decode("ascii")
    finally:
        bpy.data.images.remove(shadow_img)
    if use_draco:
        draco_wrapper_b64 = base64.b64encode((THREE_CACHE / "draco_wasm_wrapper.js").read_bytes()).decode("ascii")
        draco_wasm_b64 = base64.b64encode((THREE_CACHE / "draco_decoder.wasm").read_bytes()).decode("ascii")
        draco_asset_js = f'dracoWrapper: "{draco_wrapper_b64}",\n      dracoWasm: "{draco_wasm_b64}",'
        draco_import_js = "import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';"
        draco_setup_js = """const dracoLoader = new DRACOLoader();
    dracoLoader._loadLibrary = (url) => {
      if (url === 'draco_wasm_wrapper.js') return Promise.resolve(atob(window.WF_ASSETS.dracoWrapper));
      if (url === 'draco_decoder.wasm') return Promise.resolve(b64ToAB(window.WF_ASSETS.dracoWasm));
      return Promise.reject(new Error('Unknown draco asset: ' + url));
    };
    const gltfLoader = new GLTFLoader();
    gltfLoader.setDRACOLoader(dracoLoader);"""
    else:
        draco_asset_js = ""
        draco_import_js = ""
        draco_setup_js = "const gltfLoader = new GLTFLoader();"
    shadow_cfg_js = (
        "renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;"
        if sun else ""
    )
    arch_lights_js = (
        f"""const sunlight = {json.dumps(sun)};
    const sun = new THREE.DirectionalLight(new THREE.Color(...sunlight.color), sunlight.energy);
    sun.position.set(...sunlight.direction).normalize();
    sun.castShadow = true;
    const mapSize = Math.min(4096, renderer.capabilities.maxTextureSize);
    sun.shadow.mapSize.set(mapSize, mapSize);
    sun.shadow.bias = -0.00020;
    scene.add(sun, sun.target);"""
        if sun else "const sun = null;"
    )
    mesh_shadow_js = "obj.castShadow = obj.receiveShadow = true; m.shadowSide = THREE.DoubleSide;" if sun else ""
    page_title = f"{title}-{subtitle}" if subtitle else title
    sub_html = f"<span>{subtitle}</span>" if subtitle else ""

    html = r'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no" />
<title>__PAGE_TITLE__</title>
<style>
  :root {
    --ink: rgba(31, 29, 25, 0.88);
    --muted: rgba(31, 29, 25, 0.50);
    --accent: #7a5219;
    --accent-bg: rgba(164, 118, 42, 0.16);
    --accent-ring: rgba(122, 82, 25, 0.36);
    --glass: rgba(252, 250, 246, 0.72);
    --line: rgba(31, 29, 25, 0.12);
    --shadow: 0 6px 22px rgba(36, 31, 24, 0.10);
  }
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
  html, body {
    margin: 0; padding: 0; width: 100%; height: 100%; overflow: hidden;
    background: radial-gradient(ellipse at 50% 44%, __BG_INNER__ 0%, __BG_MID__ 56%, __BG_OUTER__ 100%);
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", sans-serif;
    user-select: none; touch-action: none;
  }
  canvas { display: block; width: 100%; height: 100%; cursor: grab; }
  canvas:active { cursor: grabbing; }
  .ui-el { transition: opacity 0.25s ease; }
  body.ui-hidden .ui-el { opacity: 0 !important; pointer-events: none !important; }
  .placard {
    position: fixed; top: 24px; left: 28px; pointer-events: none; z-index: 10;
    display: flex; flex-direction: column; gap: 3px;
  }
  .placard h1 {
    margin: 0; font-size: 21px; font-weight: 600; letter-spacing: 0.09em;
    font-family: "STZhongsong", "Songti SC", "Noto Serif SC", "Palatino Linotype", Georgia, serif;
    color: var(--ink);
    text-shadow: 0 1px 10px rgba(255, 255, 255, 0.55);
  }
  .placard span { font-size: 11px; letter-spacing: 0.10em; color: var(--muted); text-shadow: 0 1px 8px rgba(255, 255, 255, 0.45); }
  .controls-wrap {
    position: fixed; left: 50%; bottom: 20px; transform: translateX(-50%); z-index: 20;
    display: flex; flex-direction: column; align-items: center; gap: 8px;
  }
  .hint {
    font-size: 11px; letter-spacing: 0.06em; color: var(--muted);
    white-space: nowrap; pointer-events: none;
    text-shadow: 0 1px 6px rgba(255, 255, 255, 0.72), 0 0 2px rgba(255, 255, 255, 0.65);
  }
  .dock {
    display: flex; align-items: center; gap: 2px; padding: 4px 5px;
    background: var(--glass);
    backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
    border: 1px solid var(--line); border-radius: 999px;
    box-shadow: var(--shadow);
  }
  .btn {
    border: 0; background: transparent; color: rgba(31, 29, 25, 0.72);
    font-size: 12.5px; letter-spacing: 0.05em; font-family: inherit;
    padding: 6px 14px; border-radius: 999px; cursor: pointer;
    transition: all 0.16s ease; white-space: nowrap;
  }
  .btn:hover { color: var(--ink); background: rgba(31, 29, 25, 0.06); }
  .btn.active {
    color: var(--accent); background: var(--accent-bg);
    box-shadow: inset 0 0 0 1px var(--accent-ring); font-weight: 600;
  }
  .sep { width: 1px; height: 15px; background: var(--line); margin: 0 3px; }
  .restore-btn {
    position: fixed; right: 20px; bottom: 20px; z-index: 25;
    width: 34px; height: 34px; border-radius: 999px;
    border: 1px solid var(--line); background: var(--glass);
    backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
    color: var(--ink); cursor: pointer;
    display: grid; place-items: center;
    opacity: 0; pointer-events: none;
    transition: opacity 0.25s ease;
    box-shadow: var(--shadow);
  }
  body.ui-hidden .restore-btn { opacity: 0.28; pointer-events: auto; }
  body.ui-hidden .restore-btn:hover { opacity: 0.92; }
  body.theme-dark {
    --ink: rgba(244, 240, 232, 0.92);
    --muted: rgba(244, 240, 232, 0.60);
    --accent: #f0cf88;
    --accent-bg: rgba(240, 207, 136, 0.20);
    --accent-ring: rgba(240, 207, 136, 0.44);
    --glass: rgba(24, 27, 32, 0.72);
    --line: rgba(255, 248, 234, 0.16);
    --shadow: 0 8px 26px rgba(0, 0, 0, 0.32);
  }
  body.theme-dark .btn { color: rgba(244, 240, 232, 0.74); }
  body.theme-dark .btn:hover { color: var(--ink); background: rgba(255, 255, 255, 0.08); }
  body.theme-dark .placard h1,
  body.theme-dark .placard span { text-shadow: 0 1px 10px rgba(0, 0, 0, 0.60); }
  .bg-dot {
    display: inline-block; width: 10px; height: 10px; border-radius: 999px;
    margin-right: 6px; vertical-align: -1px;
    border: 1px solid rgba(128, 128, 128, 0.45);
  }
  .loading {
    position: fixed; inset: 0; z-index: 50;
    background: radial-gradient(ellipse at 50% 44%, __BG_INNER__ 0%, __BG_MID__ 100%);
    transition: opacity 0.3s ease;
  }
  body.theme-dark .btn.active { color: var(--accent); }
  body.theme-dark .hint { color: #e1ded6; text-shadow: 0 1px 5px #070808; }
  body.ui-hidden .restore-btn:focus-visible { opacity: 1; }
  .loading { display: grid; place-items: center; }
  @media (pointer: coarse), (max-width: 520px) {
    .btn { min-height: 44px; padding: 6px clamp(5px, 2.2vw, 12px); font-size: 13px; }
    .controls-wrap { bottom: max(10px, env(safe-area-inset-bottom)); }
    .placard { top: 14px; left: 16px; }
    .restore-btn { width: 44px; height: 44px; }
    .sep { margin: 0; }
    .hint { letter-spacing: normal; max-width: 94vw; white-space: normal; text-align: center; }
  }
  @media (pointer: coarse) {
    .fly-only { display: none; }
  }
  .reticle {
    position: fixed; left: 50%; top: 50%; width: 4px; height: 4px;
    border-radius: 50%; transform: translate(-50%, -50%);
    pointer-events: none; z-index: 15; opacity: 0;
    transition: opacity 0.18s ease;
    background: rgba(31, 29, 25, 0.58);
    box-shadow: 0 0 0 1px rgba(255, 255, 255, 0.72);
  }
  body.theme-dark .reticle {
    background: rgba(255, 248, 234, 0.78);
    box-shadow: 0 0 0 1px rgba(0, 0, 0, 0.60);
  }
  body.pointer-locked .reticle { opacity: 1; }
  body.pointer-locked canvas { cursor: none; }
  .loading.hidden { opacity: 0; pointer-events: none; }
</style>
<script type="importmap">
__IMPORTMAP__
</script>
</head>
<body>
  <div class="reticle" aria-hidden="true"></div>
  <div class="placard ui-el">
    <h1>__TITLE__</h1>
    __SUB_HTML__
  </div>
  <div class="controls-wrap ui-el">
    <div class="hint" id="hint">左键旋转 · Ctrl+左键 / 右键平移 · 滚轮缩放 · 双击复位 · F 漫游 · H 显隐</div>
    <div class="dock" role="toolbar" aria-label="展品控制">
      <button class="btn" id="btnInterior" title="放开近距限制并启用光标缩放，可自由平移穿入查看内部">允许穿入</button>
      <div class="sep fly-only"></div>
      <button class="btn fly-only" id="btnFly" aria-pressed="false" title="第一人称飞行视角 (按 F 切换)：点击锁鼠标转头 · WASD/方向键移动 · 空格/E/Q/C 升降 · Shift 冲刺 · 滚轮调速（进建筑自动降速）">漫游</button>
      <div class="sep"></div>
      <button class="btn" id="btnBg" title="切换背景预设 (暖灰 / 纯白 / 浅灰 / 深灰 / 玄黑)"><span class="bg-dot" id="bgDot" style="background:#dcd7cd"></span><span id="bgLabel">暖灰</span></button>
      <div class="sep"></div>
      <button class="btn" id="btnReset" title="重置视角 (双击画布)">复位</button>
      <div class="sep"></div>
      <button class="btn" id="btnHideUI" title="隐藏全部文字与按钮 (按 H 或点右下角恢复)">隐藏界面</button>
    </div>
  </div>
  <button class="restore-btn" id="btnShowUI" inert title="显示界面 (H)" aria-label="显示界面">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"></path>
      <circle cx="12" cy="12" r="3"></circle>
    </svg>
  </button>
  <div class="loading" id="loading"></div>
  <script>
    function reportLoadFailure() {
      const el = document.getElementById('loading');
      if (!el.textContent) el.textContent = '加载失败，请检查离线文件和浏览器 WebGL 2 支持。';
    }
    window.addEventListener('error', reportLoadFailure);
    window.addEventListener('unhandledrejection', reportLoadFailure);
    window.WF_ASSETS = {
      __DRACO_ASSET_JS__
      hdr: "__HDR_B64__",
      glb: "__GLB_B64__",
      shadow: "data:image/png;base64,__SHADOW_B64__"
    };
  </script>
  <script type="module">
    import * as THREE from 'three';
    import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
    import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
    import { RGBELoader } from 'three/addons/loaders/RGBELoader.js';
    __DRACO_IMPORT_JS__

    // Interpolate the source Look in display space, then return linear RGB
    // for Three's output color-space chunk.
    const toneChunk = THREE.ShaderChunk.tonemapping_pars_fragment;
    const hook = 'vec3 CustomToneMapping( vec3 color ) { return color; }';
    if (!toneChunk.includes(hook)) throw new Error('Three r170 tone mapping chunk mismatch');
    THREE.ShaderChunk.tonemapping_pars_fragment = toneChunk.replace(hook, `
      uniform highp sampler3D wfLUT;
      vec3 CustomToneMapping(vec3 color) {
        vec3 logRGB = log2(1.0 + max(color, vec3(0.0)) * toneMappingExposure * 256.0) / 20.0;
        vec3 rgb = texture(wfLUT, (clamp(logRGB, 0.0, 1.0)*32.0+0.5)/33.0).rgb;
        return mix(rgb / 12.92, pow((rgb + 0.055) / 1.055, vec3(2.4)), step(0.04045, rgb));
      }`);
    const loadingEl = document.getElementById('loading');
    const hintEl = document.getElementById('hint');
    const btnInterior = document.getElementById('btnInterior');
    const btnFly = document.getElementById('btnFly');
    const btnReset = document.getElementById('btnReset');
    const btnHideUI = document.getElementById('btnHideUI');
    const btnShowUI = document.getElementById('btnShowUI');
    const IS_COARSE = Boolean(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
    const ORBIT_HINT = IS_COARSE
      ? '单指旋转 · 双指平移缩放 · 双击复位'
      : '左键旋转 · Ctrl+左键 / 右键平移 · 滚轮缩放 · 双击复位 · F 漫游 · H 显隐';
    hintEl.textContent = ORBIT_HINT;

    const b64ToAB = b64 => {
      const bin = atob(b64);
      const u8 = new Uint8Array(bin.length);
      for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
      return u8.buffer;
    };

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'high-performance' });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
    renderer.setSize(window.innerWidth, window.innerHeight);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    __SHADOW_CFG_JS__
    // Blender stores the first blue slice at the bottom of the PNG.
    const lutImage = new Image();
    lutImage.src = 'data:image/png;base64,__LUT__';
    await lutImage.decode();
    const canvas = document.createElement('canvas');
    canvas.width = lutImage.width;
    canvas.height = lutImage.height;
    const ctx = canvas.getContext('2d');
    ctx.scale(1, -1);
    ctx.drawImage(lutImage, 0, -canvas.height);
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data;
    const lut = new THREE.Data3DTexture(new Uint8Array(pixels.buffer), 33, 33, 33);
    lut.format = THREE.RGBAFormat;
    lut.internalFormat = 'RGBA8';
    lut.minFilter = lut.magFilter = THREE.LinearFilter;
    lut.needsUpdate = true;
    renderer.toneMapping = THREE.CustomToneMapping;
    renderer.toneMappingExposure = __TONE_EXP_JS__;
    document.body.prepend(renderer.domElement);

    const scene = new THREE.Scene();
    const START = new THREE.Vector3(__HOME_POS__);
    const HOME_POS = START.clone();
    const HOME_TGT = new THREE.Vector3(__HOME_TGT__);
    const SAFE_MIN_DIST = __SAFE_MIN_DIST__;
    const camera = new THREE.PerspectiveCamera(34, window.innerWidth / window.innerHeight, 0.05, 80);
    camera.position.copy(HOME_POS);

    const controls = new OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;
    controls.dampingFactor = 0.068;
    controls.rotateSpeed = 0.85;
    controls.zoomSpeed = 0.90;
    controls.screenSpacePanning = true;
    controls.minDistance = SAFE_MIN_DIST;
    controls.maxDistance = __MAX_DIST__;
    controls.target.copy(HOME_TGT);
    controls.update();

    let allowInterior = false;
    let flyMode = false;
    let isPointerLocked = false;
    let flyYaw = 0;
    let flyPitch = 0;
    let flyDragging = false;
    let flyLastX = 0;
    let flyLastY = 0;
    let flyDownX = 0;
    let flyDownY = 0;
    let flyBaseSpeed = 1.0;
    let flySpeedScale = 1.0;
    let flyDiag = 1.0;
    let flyRaf = 0;
    let flyLastTime = 0;
    const FLY_SENS = 0.0018;
    const flyKeys = new Set();
    const flyVel = new THREE.Vector3();
    const flyFwd = new THREE.Vector3();
    const flyRight = new THREE.Vector3();
    const flyMove = new THREE.Vector3();
    const flyEuler = new THREE.Euler(0, 0, 0, 'YXZ');
    let safeBox = null;
    let dynamicMinDist = SAFE_MIN_DIST;

    const boundaryRay = new THREE.Ray();
    const exitPoint = new THREE.Vector3();
    function enforceExteriorBoundary() {
      if (allowInterior || !safeBox || !safeBox.containsPoint(camera.position)) return;
      // Travel out along the view axis. Nearest-face projection jumps sideways
      // when the pivot itself is inside e.g. a building.
      boundaryRay.origin.copy(camera.position);
      boundaryRay.direction.subVectors(camera.position, controls.target);
      if (boundaryRay.direction.lengthSq() < 1e-12) camera.getWorldDirection(boundaryRay.direction).negate();
      boundaryRay.direction.normalize();
      if (boundaryRay.intersectBox(safeBox, exitPoint)) {
        camera.position.copy(exitPoint).addScaledVector(boundaryRay.direction, 0.001);
        camera.lookAt(controls.target);
      }
    }
    function fitHome(box) {
      const d = START.clone().sub(HOME_TGT);
      let distance = d.length();
      d.normalize();
      const right = new THREE.Vector3().crossVectors(camera.up, d).normalize();
      const up = new THREE.Vector3().crossVectors(d, right);
      const f = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
      for (const x of [box.min.x, box.max.x]) for (const y of [box.min.y, box.max.y])
        for (const z of [box.min.z, box.max.z]) {
          const v = new THREE.Vector3(x,y,z).sub(HOME_TGT);
          distance = Math.max(distance, v.dot(d) + Math.max(
            Math.abs(v.dot(right)) / (0.92 * f * camera.aspect),
            Math.abs(v.dot(up)) / (0.74 * f)));
        }
      HOME_POS.copy(HOME_TGT).addScaledVector(d, distance);
      controls.maxDistance = Math.max(__MAX_DIST__, distance * 1.6);
      camera.far = Math.max(80, controls.maxDistance + 2 * box.getSize(new THREE.Vector3()).length());
      camera.updateProjectionMatrix();
    }
    function setInteriorMode(on) {
      if (!on && flyMode) setFlyMode(false);
      allowInterior = on;
      btnInterior.setAttribute('aria-pressed', String(on));
      btnInterior.classList.toggle('active', on);
      if (on) {
        camera.near = 0.005;
        controls.minDistance = 0.01;
        controls.zoomToCursor = true;
      } else {
        camera.near = 0.05;
        controls.minDistance = dynamicMinDist;
        controls.zoomToCursor = false;
        const dist = camera.position.distanceTo(controls.target);
        if (dist < dynamicMinDist) {
          const dir = camera.position.clone().sub(controls.target);
          if (dir.lengthSq() < 1e-6) dir.set(0, 0, 1);
          camera.position.copy(controls.target).add(dir.normalize().multiplyScalar(dynamicMinDist));
        }
        enforceExteriorBoundary();
      }
      camera.updateProjectionMatrix();
      if (!flyMode) controls.update();
      enforceExteriorBoundary();
      invalidate();
    }

    function updateFlyHint() {
      if (!flyMode) { hintEl.textContent = ORBIT_HINT; return; }
      const spd = flySpeedScale.toFixed(1) + '×';
      hintEl.textContent = isPointerLocked
        ? `第一人称视角 · WASD 移动 · 空格/Q 升降 · Shift 加速 · 滚轮调速 (${spd}) · Esc 解锁`
        : `WASD/方向键 移动 · E/Q 升降 · Shift 加速 · 点击锁鼠标 / 拖转 · 滚轮调速 (${spd}) · F 退出`;
    }
    function lockFlyPointer() {
      if (!flyMode || IS_COARSE || !renderer.domElement.requestPointerLock) return;
      try {
        const res = renderer.domElement.requestPointerLock();
        if (res && typeof res.catch === 'function') res.catch(() => {});
      } catch (_) {}
    }
    function unlockFlyPointer() {
      try {
        if (document.pointerLockElement === renderer.domElement && document.exitPointerLock) {
          document.exitPointerLock();
        }
      } catch (_) {}
    }
    function setFlyMode(on) {
      if (on === flyMode) return;
      flyMode = on;
      if (btnFly) {
        btnFly.setAttribute('aria-pressed', String(on));
        btnFly.classList.toggle('active', on);
      }
      flyKeys.clear();
      flyVel.set(0, 0, 0);
      flyDragging = false;
      if (flyRaf) { cancelAnimationFrame(flyRaf); flyRaf = 0; }
      if (on) {
        if (!allowInterior) setInteriorMode(true);
        controls.enabled = false;
        camera.getWorldDirection(flyFwd);
        flyEuler.setFromQuaternion(camera.quaternion, 'YXZ');
        flyPitch = THREE.MathUtils.clamp(flyEuler.x, -1.55, 1.55);
        flyYaw = flyEuler.y;
        camera.rotation.order = 'YXZ';
        camera.rotation.set(flyPitch, flyYaw, 0);
      } else {
        unlockFlyPointer();
        camera.getWorldDirection(flyFwd).normalize();
        const anchorDist = Math.max(0.25, Math.min(flyBaseSpeed * 4.5, bounds ? flyDiag * 0.45 : 8.0));
        controls.target.copy(camera.position).addScaledVector(flyFwd, anchorDist);
        controls.enabled = true;
        controls.enableDamping = false;
        controls.update();
        controls.enableDamping = true;
      }
      updateFlyHint();
      invalidate();
    }

    const FLY_CODES = new Set([
      'KeyW', 'KeyA', 'KeyS', 'KeyD',
      'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight',
      'KeyQ', 'KeyE', 'Space', 'KeyC',
    ]);
    function startFlyLoop() {
      if (flyRaf || !flyMode) return;
      flyLastTime = performance.now();
      const step = now => {
        flyRaf = 0;
        if (!flyMode) return;
        const dt = Math.min(0.05, Math.max(0.001, (now - flyLastTime) / 1000));
        flyLastTime = now;
        let f = 0, r = 0, u = 0;
        if (flyKeys.has('KeyW') || flyKeys.has('ArrowUp')) f += 1;
        if (flyKeys.has('KeyS') || flyKeys.has('ArrowDown')) f -= 1;
        if (flyKeys.has('KeyD') || flyKeys.has('ArrowRight')) r += 1;
        if (flyKeys.has('KeyA') || flyKeys.has('ArrowLeft')) r -= 1;
        if (flyKeys.has('KeyE') || flyKeys.has('Space')) u += 1;
        if (flyKeys.has('KeyQ') || flyKeys.has('KeyC')) u -= 1;
        flyMove.set(0, 0, 0);
        if (f !== 0 || r !== 0) {
          camera.getWorldDirection(flyFwd).normalize();
          flyRight.crossVectors(flyFwd, THREE.Object3D.DEFAULT_UP);
          if (flyRight.lengthSq() < 1e-6) flyRight.set(1, 0, 0);
          else flyRight.normalize();
          flyMove.addScaledVector(flyFwd, f).addScaledVector(flyRight, r);
        }
        if (u !== 0) flyMove.y += u;
        if (flyMove.lengthSq() > 1e-6) flyMove.normalize();
        const boost = (flyKeys.has('ShiftLeft') || flyKeys.has('ShiftRight')) ? 3.0 : 1.0;
        const indoor = bounds && flyDiag > 5 && bounds.containsPoint(camera.position);
        const indoorFactor = indoor ? 0.38 : 1.0;
        const targetVel = flyMove.multiplyScalar(flyBaseSpeed * flySpeedScale * indoorFactor * boost);
        const alpha = 1.0 - Math.exp(-dt * 12.0);
        flyVel.lerp(targetVel, alpha);
        if (flyVel.lengthSq() > 1e-10) {
          camera.position.addScaledVector(flyVel, dt);
          renderer.render(scene, camera);
        }
        if (flyKeys.size > 0 || flyVel.lengthSq() > 1e-6) {
          flyRaf = requestAnimationFrame(step);
        } else {
          flyVel.set(0, 0, 0);
        }
      };
      flyRaf = requestAnimationFrame(step);
    }

    function resetView() {
      flySpeedScale = 1.0;
      if (flyMode) setFlyMode(false);
      controls.enableDamping = false;
      controls.update();
      controls.enableDamping = true;
      camera.position.copy(HOME_POS);
      controls.target.copy(HOME_TGT);
      controls.update();
      invalidate();
    }

    function setUIHidden(hidden) {
      document.body.classList.toggle('ui-hidden', hidden);
      document.querySelector('.controls-wrap').inert = hidden;
      btnShowUI.inert = !hidden;
    }

    const BG_PRESETS = [
      { name: '暖灰', css: 'radial-gradient(ellipse at 50% 44%, #ece8e0 0%, #dcd7cd 56%, #c6c0b5 100%)', dot: '#dcd7cd', dark: false },
      { name: '纯白', css: 'radial-gradient(ellipse at 50% 44%, #ffffff 0%, #f5f5f3 58%, #eaeae6 100%)', dot: '#ffffff', dark: false },
      { name: '浅灰', css: 'radial-gradient(ellipse at 50% 44%, #e1e5ea 0%, #c8ced6 56%, #aeb6c0 100%)', dot: '#c8ced6', dark: false },
      { name: '深灰', css: 'radial-gradient(ellipse at 50% 44%, #2c3037 0%, #1c1f25 58%, #111317 100%)', dot: '#23262c', dark: true },
      { name: '玄黑', css: 'radial-gradient(ellipse at 50% 44%, #17181b 0%, #0b0c0e 58%, #040405 100%)', dot: '#0b0c0e', dark: true },
    ];
    let bgIdx = 0;
    const btnBg = document.getElementById('btnBg');
    const bgDot = document.getElementById('bgDot');
    const bgLabel = document.getElementById('bgLabel');
    function applyBg(i) {
      bgIdx = ((i % BG_PRESETS.length) + BG_PRESETS.length) % BG_PRESETS.length;
      const p = BG_PRESETS[bgIdx];
      document.documentElement.style.background = p.css;
      document.body.style.background = p.css;
      document.body.classList.toggle('theme-dark', p.dark);
      bgDot.style.background = p.dot;
      bgLabel.textContent = p.name;
    }
    btnBg.addEventListener('click', () => applyBg(bgIdx + 1));
    btnInterior.addEventListener('click', () => setInteriorMode(!allowInterior));
    if (btnFly) btnFly.addEventListener('click', () => {
      const next = !flyMode;
      setFlyMode(next);
      btnFly.blur();
      if (next) lockFlyPointer();
    });
    document.addEventListener('pointerlockchange', () => {
      isPointerLocked = (document.pointerLockElement === renderer.domElement);
      document.body.classList.toggle('pointer-locked', isPointerLocked);
      flyDragging = false;
      updateFlyHint();
    });
    btnReset.addEventListener('click', resetView);
    btnHideUI.addEventListener('click', () => setUIHidden(true));
    btnShowUI.addEventListener('click', () => setUIHidden(false));
    window.addEventListener('keydown', e => {
      if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
      if (e.key === 'h' || e.key === 'H') { setUIHidden(!document.body.classList.contains('ui-hidden')); return; }
      if (e.key === 'Escape') {
        if (document.body.classList.contains('ui-hidden')) setUIHidden(false);
        else if (flyMode) setFlyMode(false);
        return;
      }
      if (!e.ctrlKey && !e.metaKey && !e.altKey) {
        if (e.code === 'KeyF') { e.preventDefault(); setFlyMode(!flyMode); return; }
        if (e.code === 'ShiftLeft' || e.code === 'ShiftRight') {
          if (flyMode) flyKeys.add(e.code);
          return;
        }
        const isSpaceOrC = e.code === 'Space' || e.code === 'KeyC';
        if (FLY_CODES.has(e.code) && (!isSpaceOrC || flyMode)) {
          e.preventDefault();
          if (!flyMode) setFlyMode(true);
          flyKeys.add(e.code);
          startFlyLoop();
        }
      }
    });
    window.addEventListener('keyup', e => {
      flyKeys.delete(e.code);
    });
    window.addEventListener('blur', () => {
      flyKeys.clear();
      flyDragging = false;
    });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) { flyKeys.clear(); flyDragging = false; }
    });
    renderer.domElement.addEventListener('pointerdown', e => {
      if (flyMode && !isPointerLocked && e.isPrimary && e.pointerType !== 'touch' && e.button === 0) {
        flyDragging = true;
        flyDownX = flyLastX = e.clientX;
        flyDownY = flyLastY = e.clientY;
        try { renderer.domElement.setPointerCapture(e.pointerId); } catch (_) {}
      }
    });
    renderer.domElement.addEventListener('pointermove', e => {
      if (!flyMode) return;
      let dx = 0, dy = 0;
      if (isPointerLocked) {
        dx = e.movementX || 0;
        dy = e.movementY || 0;
        if (Math.abs(dx) > 250 || Math.abs(dy) > 250) return;
      } else if (flyDragging) {
        dx = e.clientX - flyLastX;
        dy = e.clientY - flyLastY;
        flyLastX = e.clientX;
        flyLastY = e.clientY;
      } else {
        return;
      }
      flyYaw -= dx * FLY_SENS;
      flyPitch = THREE.MathUtils.clamp(flyPitch - dy * FLY_SENS, -1.55, 1.55);
      camera.rotation.set(flyPitch, flyYaw, 0, 'YXZ');
      invalidate();
    });
    const endFlyDrag = e => {
      if (!flyDragging) return;
      flyDragging = false;
      const moved = Math.hypot(e.clientX - flyDownX, e.clientY - flyDownY);
      try { renderer.domElement.releasePointerCapture(e.pointerId); } catch (_) {}
      if (flyMode && !isPointerLocked && e.type === 'pointerup' && moved < 6) {
        lockFlyPointer();
      }
    };
    renderer.domElement.addEventListener('pointerup', endFlyDrag);
    renderer.domElement.addEventListener('pointercancel', endFlyDrag);
    renderer.domElement.addEventListener('wheel', e => {
      if (!flyMode) return;
      e.preventDefault();
      e.stopPropagation();
      flySpeedScale = THREE.MathUtils.clamp(flySpeedScale * (e.deltaY < 0 ? 1.12 : 1 / 1.12), 0.15, 4.0);
      updateFlyHint();
    }, { passive: false, capture: true });
    renderer.domElement.addEventListener('dblclick', resetView);
    let tap, lastTap;
    const near = (a,b) => Math.hypot(a.clientX-b.clientX, a.clientY-b.clientY) < 22;
    renderer.domElement.addEventListener('pointerdown', e => {
      tap = e.isPrimary && e.pointerType === 'touch' ? e : null;
      if (!tap) lastTap = null;
    });
    renderer.domElement.addEventListener('pointerup', e => {
      if (!tap || !near(tap,e) || e.timeStamp - tap.timeStamp > 300) return;
      if (lastTap && e.timeStamp - lastTap.timeStamp < 340 && near(lastTap,e)) {
        resetView(); lastTap = null;
      } else lastTap = e;
      tap = null;
    });

    // Schedule only during motion, resizing and loading.
    let pending = false, bounds;
    function invalidate() {
      if (pending) return;
      pending = true;
      requestAnimationFrame(() => {
        pending = false;
        if (!flyMode) {
          controls.update();
          enforceExteriorBoundary();
        }
        renderer.render(scene, camera);
      });
    }
    controls.addEventListener('change', invalidate);

    const rgbeLoader = new RGBELoader().setDataType(THREE.HalfFloatType);
    const hdrData = rgbeLoader.parse(b64ToAB(window.WF_ASSETS.hdr));
    const hdrTex = new THREE.DataTexture(hdrData.data, hdrData.width, hdrData.height, THREE.RGBAFormat, THREE.HalfFloatType);
    hdrTex.mapping = THREE.EquirectangularReflectionMapping;
    hdrTex.flipY = true;
    hdrTex.magFilter = THREE.LinearFilter;
    hdrTex.minFilter = THREE.LinearFilter;
    hdrTex.generateMipmaps = false;
    hdrTex.needsUpdate = true;
    const pmrem = new THREE.PMREMGenerator(renderer);
    pmrem.compileEquirectangularShader();
    scene.environment = pmrem.fromEquirectangular(hdrTex).texture;
    __ARCH_LIGHTS_JS__
    hdrTex.dispose();
    pmrem.dispose();

    const maxAniso = renderer.capabilities.getMaxAnisotropy();

    new THREE.TextureLoader().load(window.WF_ASSETS.shadow, shadowTex => {
      shadowTex.anisotropy = maxAniso;
      const shdMat = new THREE.ShaderMaterial({
        uniforms: {
          uMap: { value: shadowTex },
          uOpacity: { value: __SHD_OPACITY__ },
        },
        vertexShader: `varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
        fragmentShader: `
          uniform sampler2D uMap;
          uniform float uOpacity;
          varying vec2 vUv;
          void main() {
            vec4 s = texture2D(uMap, vUv);
            // Smooth zero-edge vignette eliminates any rectangular shadow-plane border!
            vec2 d = abs(vUv - 0.5) * 2.0;
            float fade = (1.0 - smoothstep(0.45, 0.96, d.x)) * (1.0 - smoothstep(0.45, 0.96, d.y));
            float a = clamp(s.r * fade * uOpacity, 0.0, 1.0);
            if (a < 0.002) discard;
            gl_FragColor = vec4(0.0, 0.0, 0.0, a);
          }
        `,
        transparent: true,
        depthWrite: false,
        toneMapped: false,
      });
      const floor = new THREE.Mesh(
        new THREE.PlaneGeometry(__SHD_W__, __SHD_H__),
        shdMat
      );
      floor.rotation.x = -Math.PI / 2;
      floor.position.set(0, __SHD_Y__, 0);
      scene.add(floor);
      invalidate();
    });

    __DRACO_SETUP_JS__
    gltfLoader.parse(b64ToAB(window.WF_ASSETS.glb), '', gltf => {
      gltf.scene.traverse(obj => {
        if (!obj.isMesh || !obj.material) return;
        const m = obj.material;
        const hasVao = Boolean(obj.geometry && obj.geometry.attributes && obj.geometry.attributes.color);
        // Keep the authored sidedness. Closed volumes need a single entry face.
        if (m.transmission > 0 && m.thickness > 0) m.side = THREE.FrontSide;
        if (hasVao) {
          m.vertexColors = true;
          m.customProgramCacheKey = () => 'wf_lut_vao';
          m.onBeforeCompile = shader => {
            shader.uniforms.wfLUT = { value: lut };
            shader.fragmentShader = shader.fragmentShader
              .replace('#include <color_fragment>', '')
              .replace('#include <aomap_fragment>', `
                #include <aomap_fragment>
                #ifdef USE_COLOR
                  float wfVao = clamp( vColor.r, 0.0, 1.0 );
                  float wfOcc = mix( 0.20, 1.0, pow( wfVao, 0.85 ) );
                  reflectedLight.indirectDiffuse *= wfOcc;
                  #if defined( USE_CLEARCOAT )
                    clearcoatSpecularIndirect *= wfOcc;
                  #endif
                  #if defined( USE_SHEEN )
                    sheenSpecularIndirect *= wfOcc;
                  #endif
                  #if defined( USE_ENVMAP ) && defined( STANDARD )
                    float wfDotNV = saturate( dot( geometryNormal, geometryViewDir ) );
                    reflectedLight.indirectSpecular *= computeSpecularOcclusion( wfDotNV, wfOcc, material.roughness );
                  #endif
                #endif
              `);
          };
        } else {
          m.customProgramCacheKey = () => 'wf_lut';
          m.onBeforeCompile = shader => { shader.uniforms.wfLUT = { value: lut }; };
        }
        if (m.map) m.map.anisotropy = maxAniso;
        if (m.roughnessMap) m.roughnessMap.anisotropy = maxAniso;
        if (m.metalnessMap) m.metalnessMap.anisotropy = maxAniso;
        if (m.normalMap) m.normalMap.anisotropy = maxAniso;
        __MESH_SHADOW_JS__
      });
      scene.add(gltf.scene);
      const rawBox = new THREE.Box3().setFromObject(gltf.scene);
      bounds = rawBox;
      fitHome(rawBox);
      resetView();
      const sz = rawBox.getSize(new THREE.Vector3());
      flyDiag = sz.length();
      flyBaseSpeed = Math.max(0.18, Math.min(flyDiag * 0.08, 6.0));
      if (sun) {
        const { center, radius } = rawBox.getBoundingSphere(new THREE.Sphere());
        const sd = radius * 1.04;
        sun.target.position.copy(center);
        sun.position.multiplyScalar(3 * sd).add(center);
        Object.assign(sun.shadow.camera, { left:-sd, right:sd, top:sd, bottom:-sd, near:sd, far:5*sd });
        sun.shadow.normalBias = 1.6 * sd / sun.shadow.mapSize.x;
        renderer.shadowMap.autoUpdate = false;
        renderer.shadowMap.needsUpdate = true;
        sun.shadow.camera.updateProjectionMatrix();
      }
      const margin = Math.max(0.18, Math.min(sz.x, sz.y, sz.z) * 0.14);
      safeBox = rawBox.clone().expandByScalar(margin);
      dynamicMinDist = Math.max(SAFE_MIN_DIST, Math.min(sz.x, sz.y, sz.z) * 0.65);
      if (!allowInterior) {
        controls.minDistance = dynamicMinDist;
        enforceExteriorBoundary();
      }
      window.removeEventListener('error', reportLoadFailure);
      window.removeEventListener('unhandledrejection', reportLoadFailure);
      loadingEl.classList.add('hidden');
      window.WF_ASSETS = null;
      __RELEASE_DRACO__
      invalidate();
    }, err => {
      console.error(err);
      loadingEl.textContent = '模型载入失败，请检查离线文件是否完整。';
    });

    window.addEventListener('resize', () => {
      const atHome = camera.position.distanceTo(HOME_POS) < 0.01 && controls.target.distanceTo(HOME_TGT) < 0.01;
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
      if (bounds) {
        fitHome(bounds);
        if (atHome) resetView();
      }
      invalidate();
    });
  </script>
</body>
</html>
'''
    html = (html
            .replace("__PAGE_TITLE__", page_title)
            .replace("__TITLE__", title)
            .replace("__SUB_HTML__", sub_html)
            .replace("__BG_INNER__", bg_inner)
            .replace("__BG_MID__", bg_mid)
            .replace("__BG_OUTER__", bg_outer)
            .replace("__IMPORTMAP__", importmap_json)
            .replace("__DRACO_ASSET_JS__", draco_asset_js)
            .replace("__DRACO_IMPORT_JS__", draco_import_js)
            .replace("__DRACO_SETUP_JS__", draco_setup_js)
            .replace("__RELEASE_DRACO__", "dracoLoader.dispose();" if use_draco else "")
            .replace("__HDR_B64__", b64_hdr)
            .replace("__SHADOW_B64__", b64_shadow)
            .replace("__LUT__", view_lut)
            .replace("__TONE_EXP_JS__", f"{2.0 ** exposure_ev:.9g}")
            .replace("__SHADOW_CFG_JS__", shadow_cfg_js)
            .replace("__ARCH_LIGHTS_JS__", arch_lights_js)
            .replace("__MESH_SHADOW_JS__", mesh_shadow_js)
            .replace("__HOME_POS__", ", ".join(f"{v:.3f}" for v in home_pos))
            .replace("__HOME_TGT__", ", ".join(f"{v:.3f}" for v in home_tgt))
            .replace("__SAFE_MIN_DIST__", f"{safe_min_dist:.3f}")
            .replace("__MAX_DIST__", f"{max_distance:.3f}")
            .replace("__SHD_W__", f"{shadow_w:.3f}")
            .replace("__SHD_H__", f"{shadow_h:.3f}")
            .replace("__SHD_Y__", f"{shadow_y:.4f}")
            .replace("__SHD_OPACITY__", f"{shadow_opacity:.3f}"))
    prefix, suffix = html.encode().split(b"__GLB_B64__")
    available = int(max_html_mb * 2**20) - len(prefix) - len(suffix)
    glb = _fit_glb(glb_path, available // 4 * 3)
    with out_html.open("wb") as f:
        f.write(prefix)
        f.write(base64.b64encode(glb))
        f.write(suffix)


def _publish_pair(glb, html, out_dir):
    """Roll back the GLB if installing the companion page fails (e.g. file in use)."""
    model, page = out_dir / "glb" / glb.name, out_dir / html.name
    backup = glb.with_suffix(".previous.glb")
    if model.is_file():
        model.replace(backup)
    try:
        glb.replace(model)
        html.replace(page)
    except (OSError, KeyboardInterrupt):
        if backup.is_file():
            backup.replace(model)
        elif model.is_file():
            model.replace(glb)
        raise
    backup.unlink(missing_ok=True)
    return model, page


def export_exhibit_html(
    demo_dir: Path,
    *,
    stem: str,
    title: str,
    subtitle: str = "",
    mode: str = "weapon",
    target_verts: int | None = None,
    atlas_res: int | None = None,
    max_html_mb: float = 15.0,
    max_dim_cutoff: float = 80.0,
    home_pos: tuple[float, float, float] | None = None,
    home_tgt: tuple[float, float, float] | None = None,
    bake_strategy: str = "auto",
    use_draco: bool = True,
    tile_res: int = 256,
    tile_uv_scale: float = 0.5,
    tile_sample_span: float = 2.0,
):
    """Export one `.blend` from `output/models/<rel>` into `output/demos/<rel>/{<stem>.html, glb/<stem>.glb}`."""
    rel = demo_dir.resolve().relative_to(PROJECT / "demos")
    blend_path = PROJECT / "output" / "models" / rel / f"{stem}.blend"
    if not blend_path.is_file() or not blend_path.stat().st_size:
        raise FileNotFoundError(f"源工程缺失或为空：{blend_path}")
    _check_offline_files(use_draco)

    out_dir = PROJECT / "output" / "demos" / rel
    (out_dir / "glb").mkdir(parents=True, exist_ok=True)
    work_dir = PROJECT / "output" / "_cache" / "demo_bake" / rel / stem
    work_dir.mkdir(parents=True, exist_ok=True)

    hdr_path = work_dir / "studio.hdr"
    shadow_path = work_dir / "shadow.png"
    glb_path = work_dir / f"{stem}.glb"
    html_path = work_dir / f"{stem}.html"
    verify_png = work_dir / "verify.png"

    print(f"\n=== DEMO EXPORT [{mode}] {rel}/{stem} ===", flush=True)

    # Defaults per exhibit category
    if target_verts is None:
        target_verts = {"weapon": 300_000, "sculpture": 185_000, "vessel": 190_000, "architecture": 195_000}.get(mode, 200_000)
    if atlas_res is None:
        atlas_res = 2048
    if bake_strategy == "auto":
        bake_strategy = "per_mat_fast" if mode == "architecture" else ("weapon_hybrid" if mode == "weapon" else "atlas")

    started = time.monotonic()
    _require_finished(bpy.ops.wm.open_mainfile(filepath=str(blend_path)), "打开源工程")
    s = bpy.context.scene
    s.cycles.device = _init_cycles()
    view, look, ev, gamma = (s.view_settings.view_transform, s.view_settings.look,
                             float(s.view_settings.exposure), float(s.view_settings.gamma))
    view_lut = _view_lut(s, work_dir)
    root_empty = None
    if mode == "weapon":
        root_empty = next((s.objects.get(n) for n in ("Exhibit orientation", "展品坐标")
                           if s.objects.get(n) and s.objects[n].type == "EMPTY"), None)
    root_mw = root_empty.matrix_world.copy() if root_empty else Matrix.Identity(4)
    # Some scabbards are displayed in XZ. Lay them on the same XY plane
    # as the other weapons, rotating the probe and lighting along with them.
    if mode == "weapon" and s.camera:
        eye = root_mw.inverted_safe() @ s.camera.matrix_world.translation
        if abs(eye.y) > abs(eye.z) * 1.4:
            root_mw = root_mw @ Matrix.Rotation(math.copysign(math.pi / 2, -eye.y), 4, "X")
    arch = mode == "architecture"
    _capture_studio_hdr(s, hdr_path, root_mw, probe_z=4.0 if arch else 0.0, exclude_sun=arch)
    _setup_cycles(s, samples=4)
    orig_lights = []
    sun = None
    for o in list(s.objects):
        if o.type == "LIGHT" and not o.hide_render:
            lmw = root_mw.inverted_safe() @ o.matrix_world
            orig_lights.append((o, lmw))
            if arch and o.data.type == "SUN":
                x, y, z = lmw.to_quaternion() @ Vector((0, 0, 1))
                sun = dict(direction=(x, z, -y), color=tuple(o.data.color),
                           energy=o.data.energy, angle=o.data.angle)
            o.hide_render = True
        elif o.type == "CAMERA" or _is_backdrop(o, max_dim_cutoff):
            bpy.data.objects.remove(o, do_unlink=True)

    curves = [o for o in s.objects if o.type in ("CURVE", "FONT", "SURFACE") and not o.hide_render]
    if curves:
        bpy.ops.object.select_all(action="DESELECT")
        for o in curves:
            o.select_set(True)
        bpy.context.view_layer.objects.active = curves[0]
        _require_finished(bpy.ops.object.convert(target="MESH"), "转换网格")

    meshes = [o for o in s.objects if o.type == "MESH" and not o.hide_render]
    if not meshes:
        raise RuntimeError(f"{stem}.blend 中没有可导出的可见网格")

    # Apply stacks before UV generation and joins (join discards non-active modifiers).
    modified = [o for o in meshes if o.modifiers]
    if modified:
        bpy.ops.object.select_all(action="DESELECT")
        for o in modified:
            if o.data.users > 1:
                o.data = o.data.copy()
            o.select_set(True)
        bpy.context.view_layer.objects.active = modified[0]
        _require_finished(bpy.ops.object.convert(target="MESH"), "转换网格")
        meshes = [o for o in s.objects if o.type == "MESH" and not o.hide_render]

    # 3. Materials & baking strategy
    all_out = []
    has_vertex_ao = False
    if bake_strategy == "per_mat_tiles":
        if target_verts and sum(len(o.data.vertices) for o in meshes) > target_verts:
            _decimate_to_budget(
                meshes, target_verts, min_verts_to_touch=30000, min_ratio=0.18,
                protect_keywords=("tamburo", "rotonda", "pared", "muro", "wall", "arc", "筒墙", "colonna", "abside", "avancorpo"),
            )
        _bake_material_tiles(meshes, work_dir, tile_res=tile_res, uv_scale=tile_uv_scale, sample_span=tile_sample_span)
        pts_ao = np.array([np.array(o.matrix_world @ Vector(c)) for o in meshes for c in o.bound_box])
        span_ao = float((pts_ao.max(axis=0) - pts_ao.min(axis=0)).max())
        ao_dist = span_ao * (0.14 if mode == "architecture" else 0.28)
        has_vertex_ao = _bake_vertex_ao(meshes, ao_distance=ao_dist, ao_samples=8, render_samples=1)
        all_out = meshes
    elif bake_strategy == "per_mat_fast":
        if mode == "architecture":
            _decimate_to_budget(
                meshes, target_verts, min_verts_to_touch=12000, min_ratio=0.06,
                protect_keywords=("tamburo", "rotonda", "pared", "muro", "wall", "arc", "筒墙", "colonna", "abside", "avancorpo"),
            )
        else:
            _decimate_to_budget(meshes, target_verts, min_verts_to_touch=2000, min_ratio=0.08)
        _simplify_materials(meshes)
        all_out = meshes
    elif mode == "weapon" and any(o.data.uv_layers and "Decoration UV" in o.data.uv_layers for o in meshes):
        # Goujian-class specialized blade + bronze + jewels + silk + gilt grouping
        blade_objs, insc_objs, jewel_objs, silk_objs, bronze_objs = [], [], [], [], []
        for o in meshes:
            mn = " ".join(m.name.lower() for m in o.data.materials if m)
            nm = o.name.lower()
            if "Decoration UV" in o.data.uv_layers:
                blade_objs.append(o)
            elif "inscription" in nm or "gilt bird-worm" in mn:
                insc_objs.append(o)
            elif "turquoise" in mn or "blue glass" in mn or "vacant" in mn:
                jewel_objs.append(o)
            elif "silk" in mn:
                silk_objs.append(o)
            else:
                bronze_objs.append(o)
        for index, blade in enumerate(blade_objs):
            if blade.data.users > 1:
                blade.data = blade.data.copy()
            label = f"blade_{index}" if index else "blade"
            _add_planar_bake_uv_preserving_orig(blade, "Decoration UV")
            b_mats = list({slot.material for slot in blade.material_slots if slot.material})
            cl = _pin_uv_nodes(b_mats, "Decoration UV")
            px_col = _bake_surface_map(blade, b_mats, 4096, 2048, margin=6)
            px_rm = _bake_surface_map(blade, b_mats, 4096, 2048, margin=6, packed=True)
            px_nrm, px_ao = _bake_normal_and_ao(blade, b_mats, 4096, 2048, margin=6, ao_samples=10)
            _restore_uv_nodes(cl)
            ao_r = np.clip(px_ao[:, :, 0:1], 0.25, 1.0)
            orm = np.ones((2048, 4096, 4), dtype=np.float32)
            orm[:, :, 0] = ao_r[:, :, 0]
            orm[:, :, 1] = np.clip(px_rm[:, :, 1], 0.04, 0.98)
            orm[:, :, 2] = np.clip(px_rm[:, :, 2], 0.0, 1.0)
            bc, bo, bn = work_dir / f"{label}_col.jpg", work_dir / f"{label}_orm.png", work_dir / f"{label}_nrm.png"
            _save_image_np(px_col, 4096, 2048, bc, is_srgb=True, fmt="JPEG")
            _save_image_np(orm, 4096, 2048, bo, is_srgb=False, fmt="PNG")
            _save_image_np(px_nrm, 4096, 2048, bn, is_srgb=False, fmt="PNG")
            for name in list(blade.data.uv_layers.keys()):
                if name != "BakeUV":
                    blade.data.uv_layers.remove(blade.data.uv_layers[name])
            blade.data.uv_layers["BakeUV"].name = "UVMap"
            blade.data.uv_layers["UVMap"].active = True
            blade.data.uv_layers["UVMap"].active_render = True
            b_mat = _make_baked_pbr_mat("blade_baked", bc, bo, bn)
            blade.data.materials.clear()
            blade.data.materials.append(b_mat)
            all_out.append(blade)
        if bronze_objs:
            all_out.append(_bake_atlas_group(bronze_objs, work_dir, "bronze", 3072, 3072, margin=12, ao_samples=10))
        if jewel_objs:
            all_out.append(_bake_atlas_group(jewel_objs, work_dir, "jewels", 1024, 1024, margin=10, ao_samples=8))
        if silk_objs:
            all_out.append(_bake_atlas_group(silk_objs, work_dir, "silk", 1024, 1024, margin=10, ao_samples=8, sheen=0.11, sheen_rough=0.55, sheen_tint=(0.058, 0.019, 0.011)))
        for o in insc_objs:
            for slot in o.material_slots:
                if slot.material:
                    slot.material.name = "Gilt_BirdWorm"
            all_out.append(o)
    elif mode == "weapon" and bake_strategy == "weapon_hybrid":  # instance tiles + motif atlases
        # Universal lossless-grade weapon pipeline:
        #   - Pure procedural materials (blades, lacquer, ray-skin, gilt, jade, bronze): continuous box-UV 512px PBR tiles!
        #     Zero Smart-UV pearl starvation -> blades & scabbards jump 10x-25x in effective resolution and bake ~10x faster.
        #   - Transmissive jewels/crystal: preserved as real glTF Transmission + Coat PBR.
        #   - Spatial UV/Wave/Image motifs (e.g. 吴王夫差矛 spearhead, 乾隆孔纯腰刀 scabbard/tassel): dedicated atlas bake.
        pts_w = np.array([np.array(o.matrix_world @ Vector(c)) for o in meshes for c in o.bound_box])
        s_max = float((pts_w.max(axis=0) - pts_w.min(axis=0)).max())
        w_span = max(0.08, min(0.80, s_max * 0.18))
        w_uv_scale = 1.0 / w_span
        glass_objs, uv_objs, tile_objs = [], [], []
        for o in meshes:
            mats_o = [s.material for s in o.material_slots if s.material]
            if mats_o and all(_is_transmissive_mat(m) for m in mats_o):
                glass_objs.append(o)
            elif any(_is_position_specific_mat(m) for m in mats_o):
                uv_objs.append(o)
            else:
                tile_objs.append(o)
        print(f"  WEAPON HYBRID: tile_objs={len(tile_objs)} uv_objs={len(uv_objs)} glass_objs={len(glass_objs)} tile_span={w_span:.3f}m", flush=True)
        if tile_objs:
            if sum(len(o.data.vertices) for o in tile_objs) > max(target_verts, 600_000):
                _decimate_to_budget(tile_objs, max(target_verts, 600_000), min_verts_to_touch=12000, min_ratio=0.18)
            _bake_material_tiles(tile_objs, work_dir, tile_res=512, uv_scale=w_uv_scale, sample_span=w_span)
            all_out.extend(tile_objs)
        if uv_objs:
            all_out.append(_bake_atlas_group(uv_objs, work_dir, "uv_atlas", atlas_res, atlas_res,
                                             margin=6, ao_samples=10, island_margin=0.002))
        if glass_objs:
            _simplify_materials(glass_objs)
            all_out.extend(glass_objs)
    else:
        # Generic high-fidelity atlas bake (sculptures / vessels using atlas mode)
        _decimate_to_budget(meshes, target_verts, min_verts_to_touch=1800)
        all_out.append(_bake_atlas_group(meshes, work_dir, "atlas", atlas_res, atlas_res, margin=6, ao_samples=10, island_margin=0.002))

    # 4. Canonical alignment & scale normalization
    saved_mw = {o: o.matrix_world.copy() for o in all_out}
    for o in all_out:
        o.parent = None
        o.matrix_world = saved_mw[o]
    if root_empty:
        bpy.data.objects.remove(root_empty, do_unlink=True)
    if root_mw != Matrix.Identity(4):
        inv_root = root_mw.inverted()
        for o in all_out:
            o.matrix_world = inv_root @ o.matrix_world

    bpy.context.view_layer.update()
    all_pts = np.array([np.array(o.matrix_world @ Vector(c)) for o in all_out for c in o.bound_box])
    p_min, p_max = all_pts.min(axis=0), all_pts.max(axis=0)
    span = p_max - p_min
    center = 0.5 * (p_min + p_max)

    if mode == "weapon":
        scale = 5.0 / max(1e-5, float(max(span[0], span[1])))
        trans = Matrix.Translation(-Vector(center))
        mat_xform = Matrix.Scale(scale, 4) @ trans
        width_x_s = float(span[0] * scale)
        width_y_s = float(span[1] * scale)
        shadow_z = float((mat_xform @ Vector((0, 0, p_min[2]))).z) - 0.14
        shadow_w = max(6.4, width_x_s * 1.45)
        shadow_h = max(3.2, width_y_s * 1.55)
        cam_k = max(1.0, width_y_s / 1.8)
        default_home_pos = (0.28 * cam_k, 4.75 * cam_k, 2.15 * cam_k)
        default_home_tgt = (0.0, -0.02, 0.0)
        safe_min = 0.45
        max_dist = 12.0 * cam_k
    else:
        max_s = max(1e-5, float(span.max()))
        target_s = 3.8 if mode == "architecture" else 3.2
        scale = target_s / max_s
        # Stand upright centered horizontally with base seated at Z = 0 (WebGL Y = 0)
        trans = Matrix.Translation(Vector((-center[0], -center[1], -p_min[2])))
        mat_xform = Matrix.Scale(scale, 4) @ trans
        height_s = float(span[2] * scale)
        width_s = float(max(span[0], span[1]) * scale)
        shadow_z = -0.006
        shadow_w = max(5.2, width_s * 1.9)
        shadow_h = shadow_w
        if mode == "architecture":
            default_home_pos = (-3.6, height_s * 0.92 + 1.25, 5.8)
            default_home_tgt = (0.0, height_s * 0.36, 0.0)
            safe_min = 0.35
            max_dist = 16.0
        elif mode == "sculpture":
            default_home_pos = (0.22, height_s * 0.56, 6.2)
            default_home_tgt = (0.0, height_s * 0.49, 0.0)
            safe_min = 0.35
            max_dist = 14.0
        else:  # vessel
            default_home_pos = (3.4, height_s * 0.90 + 1.0, 6.4)
            default_home_tgt = (0.0, height_s * 0.48, 0.0)
            safe_min = 0.35
            max_dist = 12.0

    for o in all_out:
        o.matrix_world = mat_xform @ o.matrix_world

    # 5. Export GLB into `glb/` subfolder with auto WebP quality budget
    bpy.ops.object.select_all(action="DESELECT")
    for o in all_out:
        o.select_set(True)
    export_kwargs = dict(
        filepath=str(glb_path),
        use_selection=True,
        export_format="GLB",
        export_apply=True,
        export_texcoords=True,
        export_normals=True,
        export_materials="EXPORT",
        export_image_format="WEBP",
        export_image_quality=95,
        export_yup=True,
    )
    if has_vertex_ao:
        export_kwargs.update(
            export_vertex_color="NAME",
            export_vertex_color_name="_wf_ao",
            export_all_vertex_colors=False,
            export_draco_color_quantization=10,
        )
    else:
        export_kwargs.update(export_vertex_color="NONE", export_all_vertex_colors=False)
    if use_draco:
        export_kwargs.update(
            export_draco_mesh_compression_enable=True,
            export_draco_mesh_compression_level=7,
            export_draco_position_quantization=14,
            export_draco_normal_quantization=10,
            export_draco_texcoord_quantization=12,
        )
    _require_finished(bpy.ops.export_scene.gltf(**export_kwargs), "GLB 导出")
    print(f"  GLB q=95: {glb_path.stat().st_size/2**20:.2f} MiB", flush=True)

    # 6. Bake real Cycles Shadow Catcher using original lights
    _setup_cycles(s, samples=40, denoise=True, raw=False)
    s.view_settings.view_transform, s.view_settings.look = view, look
    s.view_settings.exposure, s.view_settings.gamma = ev, gamma

    for lo, lmw in orig_lights:
        lo.parent = None
        lo.hide_render = False
        ld = lo.data = lo.data.copy()
        if ld.type in ("POINT", "SPOT", "AREA"):
            ld.energy *= scale ** 2
        if ld.type == "AREA":
            ld.size *= scale
            if ld.shape in ("RECTANGLE", "ELLIPSE"):
                ld.size_y *= scale
        elif ld.type in ("POINT", "SPOT"):
            ld.shadow_soft_size *= scale
        lo.matrix_world = Matrix.Translation(mat_xform @ lmw.to_translation()) @ lmw.to_3x3().normalized().to_4x4()

    # Match the orthographic camera's horizontal fit to the actual pixel aspect.
    pixels_x = 1024 if mode == "weapon" else 768
    pixels_y = math.ceil(pixels_x * (shadow_h / shadow_w))
    shadow_h = shadow_w * pixels_y / pixels_x
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, shadow_z))
    floor = bpy.context.active_object
    floor.scale = (shadow_w, shadow_h, 1.0)
    floor.is_shadow_catcher = True
    for o in all_out:
        o.visible_camera = False

    cam_d = bpy.data.cameras.new("ShdCam")
    cam_d.type = "ORTHO"
    cam_d.sensor_fit = "HORIZONTAL"
    cam_d.ortho_scale = shadow_w
    cam_o = bpy.data.objects.new("ShdCam", cam_d)
    s.collection.objects.link(cam_o)
    cam_o.location = (0.0, 0.0, 8.0)
    s.camera = cam_o
    s.render.film_transparent = True
    s.render.resolution_x, s.render.resolution_y = pixels_x, pixels_y
    s.render.pixel_aspect_x = s.render.pixel_aspect_y = 1.0
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.filepath = str(shadow_path)
    _require_finished(bpy.ops.render.render(write_still=True), "渲染")

    # 7. Quick Cycles hero verification shot of the exported GLB (Blender Z-up mapped from Three.js Y-up)
    hp = home_pos or default_home_pos
    ht = home_tgt or default_home_tgt
    # Finalize the budget before importing the exact bytes used offline.
    _write_html(
        html_path,
        title=title,
        subtitle=subtitle,
        hdr_path=hdr_path,
        glb_path=glb_path,
        shadow_path=shadow_path,
        shadow_w=shadow_w,
        shadow_h=shadow_h,
        shadow_y=shadow_z,
        shadow_opacity=0.52 if mode != "architecture" else 0.42,
        home_pos=hp,
        home_tgt=ht,
        exposure_ev=ev,
        view_lut=view_lut,
        sun=sun,
        max_distance=max_dist,
        safe_min_dist=safe_min,
        bg_inner="#e0dbd1" if mode == "architecture" else "#ece8e0",
        bg_mid="#cfc9be" if mode == "architecture" else "#dcd7cd",
        bg_outer="#b6afa3" if mode == "architecture" else "#c6c0b5",
        use_draco=use_draco,
        max_html_mb=max_html_mb,
    )
    _require_finished(bpy.ops.wm.read_factory_settings(use_empty=True), "复核场景初始化")
    s = bpy.context.scene
    s.cycles.device = _init_cycles()
    _setup_cycles(s, samples=32, denoise=True, raw=False)
    _require_finished(bpy.ops.import_scene.gltf(filepath=str(glb_path)), "GLB 复开")
    s.view_settings.view_transform, s.view_settings.look = view, look
    s.view_settings.exposure, s.view_settings.gamma = ev, gamma
    w = bpy.data.worlds.new("VerWorld")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(str(hdr_path))
    bg_e = nt.nodes.new("ShaderNodeBackground")
    bg_c = nt.nodes.new("ShaderNodeBackground")
    bg_c.inputs["Color"].default_value = (0.72, 0.69, 0.64, 1.0)
    lp = nt.nodes.new("ShaderNodeLightPath")
    mx = nt.nodes.new("ShaderNodeMixShader")
    ow = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(env.outputs["Color"], bg_e.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs["Fac"])
    nt.links.new(bg_e.outputs["Background"], mx.inputs[1])
    nt.links.new(bg_c.outputs["Background"], mx.inputs[2])
    nt.links.new(mx.outputs["Shader"], ow.inputs["Surface"])

    # Convert Three.js (x, y, z) -> Blender Z-up (x, -z, y)
    if sun:
        ld = bpy.data.lights.new("Verification Sun", "SUN")
        ld.energy, ld.color, ld.angle = sun["energy"], sun["color"], sun["angle"]
        light = bpy.data.objects.new(ld.name, ld)
        s.collection.objects.link(light)
        x, y, z = sun["direction"]
        light.rotation_euler = Vector((x, -z, y)).to_track_quat("Z", "Y").to_euler()
    cam_d = bpy.data.cameras.new("VerCam")
    cam_d.sensor_fit = "VERTICAL"
    cam_d.angle_y = math.radians(34.0)
    cam_o = bpy.data.objects.new("VerCam", cam_d)
    s.collection.objects.link(cam_o)
    cam_o.location = (hp[0], -hp[2], hp[1])
    cam_o.rotation_euler = (Vector((ht[0], -ht[2], ht[1])) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    s.camera = cam_o
    s.render.resolution_x = 1280
    s.render.resolution_y = 720
    s.render.filepath = str(verify_png)
    _require_finished(bpy.ops.render.render(write_still=True), "渲染")

    glb_path, html_path = _publish_pair(glb_path, html_path, out_dir)
    mb = html_path.stat().st_size / 1024 / 1024
    print(f"  SAVED: {html_path} ({mb:.2f} MB) | GLB: {glb_path.name} ({glb_path.stat().st_size/1024/1024:.2f} MB) | VERIFY: {verify_png}", flush=True)
    print(f"  EXPORT TIME: {time.monotonic() - started:.2f}s", flush=True)
    return html_path, glb_path, verify_png
