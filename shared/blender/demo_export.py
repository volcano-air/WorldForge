"""WorldForge 通用高保真离线交互 HTML 导出核心（供 demos/ 下各展品 build.py 复用）。

设计要点：
  1. 输出严格 1:1 映射 `output/models/<馆>/<作品>/` -> `output/demos/<馆>/<作品>/`：
     - 独立单文件离线 HTML：`<stem>.html`（默认上限 15.0 MB，零外链、断网双击即开）
     - 配套导出模型：`glb/<stem>.glb`
  2. 忠实原 `.blend`：直采原场景灯光与环境生成 HDRI + `Shadow Catcher` 地面接触影，
     保留原渲染 UV（如 `Decoration UV`）与 `Object`/`Generated` 坐标，写入标准 glTF
     `occlusionTexture` (`aoMap`)，并在 Three.js 端精确对齐 Blender 5.3 `config.ocio`
     的 `AgX - Medium High Contrast`（AgX Log 绕 0.606 中灰做 contrast=1.2）及原生曝光。
  3. 界面统一极简：左上角原语言作品名 + 可选版本小标；底部一行操作提示（含 `Ctrl+左键`
     与右键平移）+ 毛玻璃胶囊 `允许穿入 | 复位 | 隐藏界面`（按 `H` / `Esc` 或右下角恢复）。
  4. 大面数展品（礼器、彩塑、建筑）自动按比例轻度减面以兼顾 60 FPS 与 15 MB 离线体积。
"""
from __future__ import annotations

import base64
import json
import math
import re
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

PROJECT = Path(__file__).resolve().parents[2]
THREE_CACHE = PROJECT / "output" / "_cache" / "threejs-0.170.0"
BACKDROP_KEYWORDS = ("背景", "backdrop", "无缝背景", "piazza · studio", "studio floor", "cyclorama", "衬底", "展台")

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


def _setup_cycles(scene, samples=32, denoise=False, raw=True, margin=8):
    scene.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "OPTIX"
    prefs.refresh_devices()
    use_optix = any(d.type == "OPTIX" for d in prefs.devices)
    for d in prefs.devices:
        d.use = (d.type == "OPTIX") if use_optix else (d.type == "CPU")
    scene.cycles.device = "GPU" if use_optix else "CPU"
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
    if max(obj.dimensions) > max_dim_cutoff:
        return True
    return False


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
    out_img.save()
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
    return bool((tr and (tr.is_linked or tr.default_value > 0.1)) or (al and (al.is_linked or al.default_value < 0.95)))


def _is_sheen_mat(mat):
    if not mat or not mat.use_nodes:
        return False
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if not bsdf:
        return False
    sw = bsdf.inputs.get("Sheen Weight")
    return bool(sw and (sw.is_linked or sw.default_value > 0.05))


def _sample_sheen_params(objs):
    weights, roughs, tints = [], [], []
    seen = set()
    for o in objs:
        for slot in o.material_slots:
            m = slot.material
            if not m or m.name in seen or not m.use_nodes:
                continue
            seen.add(m.name)
            w = _sample_material_socket(m, "Sheen Weight", 0.0)
            if isinstance(w, tuple):
                w = w[0]
            if w <= 0.01:
                continue
            r = _sample_material_socket(m, "Sheen Roughness", 0.5)
            if isinstance(r, tuple):
                r = r[0]
            t = _sample_material_socket(m, "Sheen Tint", (0.5, 0.5, 0.5))
            if isinstance(t, (int, float)):
                t = (float(t), float(t), float(t))
            weights.append(float(np.clip(w, 0.0, 1.0)))
            roughs.append(float(np.clip(r, 0.05, 1.0)))
            tints.append(tuple(float(np.clip(c, 0.0, 1.0)) for c in t[:3]))
    if not weights:
        return 0.0, 0.5, None
    mean_w = sum(weights) / len(weights)
    mean_r = sum(roughs) / len(roughs)
    mean_t = tuple(sum(c[i] for c in tints) / len(tints) for i in range(3))
    return mean_w, mean_r, mean_t


def _is_position_specific_mat(mat):
    """True if a material uses explicit UVs, image textures, or spatial wave/axis motifs."""
    if not mat or not mat.use_nodes:
        return False
    nt = mat.node_tree
    if any(n.type in ("TEX_IMAGE", "TEX_GRADIENT", "SEPXYZ", "TEX_WAVE", "TEX_MAGIC", "TEX_BRICK", "TEX_CHECKER") for n in nt.nodes):
        return True
    return any(l.from_node.type == "TEX_COORD" and l.from_socket.name in ("UV", "Generated") for l in nt.links)


def _sample_coat_params(objs):
    weights, roughs = [], []
    seen = set()
    for o in objs:
        for slot in o.material_slots:
            m = slot.material
            if not m or m.name in seen or not m.use_nodes:
                continue
            seen.add(m.name)
            w = _sample_material_socket(m, "Coat Weight", 0.0)
            if isinstance(w, tuple):
                w = w[0]
            if w <= 0.01:
                continue
            r = _sample_material_socket(m, "Coat Roughness", 0.03)
            if isinstance(r, tuple):
                r = r[0]
            weights.append(float(np.clip(w, 0.0, 1.0)))
            roughs.append(float(np.clip(r, 0.0, 1.0)))
    if not weights:
        return 0.0, 0.03
    return sum(weights) / len(weights), sum(roughs) / len(roughs)


def _apply_principled_extras(src_mat, dst_bsdf):
    """Preserve Coat, Sheen, and Transmission properties from source Principled BSDF."""
    cw = _sample_material_socket(src_mat, "Coat Weight", 0.0)
    if isinstance(cw, tuple):
        cw = cw[0]
    if cw > 0.01 and "Coat Weight" in dst_bsdf.inputs:
        dst_bsdf.inputs["Coat Weight"].default_value = float(np.clip(cw, 0.0, 1.0))
        cr = _sample_material_socket(src_mat, "Coat Roughness", 0.03)
        if isinstance(cr, tuple):
            cr = cr[0]
        if "Coat Roughness" in dst_bsdf.inputs:
            dst_bsdf.inputs["Coat Roughness"].default_value = float(np.clip(cr, 0.0, 1.0))
    sw = _sample_material_socket(src_mat, "Sheen Weight", 0.0)
    if isinstance(sw, tuple):
        sw = sw[0]
    if sw > 0.01 and "Sheen Weight" in dst_bsdf.inputs:
        dst_bsdf.inputs["Sheen Weight"].default_value = float(np.clip(sw, 0.0, 1.0))
        sr = _sample_material_socket(src_mat, "Sheen Roughness", 0.5)
        if isinstance(sr, tuple):
            sr = sr[0]
        if "Sheen Roughness" in dst_bsdf.inputs:
            dst_bsdf.inputs["Sheen Roughness"].default_value = float(np.clip(sr, 0.05, 1.0))
        st = _sample_material_socket(src_mat, "Sheen Tint", (0.5, 0.5, 0.5))
        if isinstance(st, (int, float)):
            st = (float(st), float(st), float(st))
        if "Sheen Tint" in dst_bsdf.inputs:
            dst_bsdf.inputs["Sheen Tint"].default_value = (*tuple(float(np.clip(c, 0.0, 1.0)) for c in st[:3]), 1.0)


def _simplify_glass_materials(objs):
    seen = {}
    for o in objs:
        for slot in o.material_slots:
            m = slot.material
            if not m:
                continue
            if m.name in seen:
                slot.material = seen[m.name]
                continue
            col = _sample_material_socket(m, "Base Color", (0.75, 0.85, 0.90))
            if isinstance(col, (int, float)):
                col = (float(col), float(col), float(col))
            rgh = _sample_material_socket(m, "Roughness", 0.08)
            if isinstance(rgh, tuple):
                rgh = rgh[0]
            tr = _sample_material_socket(m, "Transmission Weight", 0.85)
            if isinstance(tr, tuple):
                tr = tr[0]
            ior = _sample_material_socket(m, "IOR", 1.5)
            if isinstance(ior, tuple):
                ior = ior[0]
            al = _sample_material_socket(m, "Alpha", 1.0)
            if isinstance(al, tuple):
                al = al[0]
            nm = bpy.data.materials.new(f"wf_glass_{m.name}")
            nm.use_nodes = True
            bsdf = next(n for n in nm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Base Color"].default_value = (*col[:3], 1.0)
            bsdf.inputs["Roughness"].default_value = float(np.clip(rgh, 0.02, 0.65))
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = float(np.clip(tr, 0.0, 1.0))
            if "IOR" in bsdf.inputs:
                bsdf.inputs["IOR"].default_value = float(np.clip(ior, 1.0, 2.5))
            if al < 0.99:
                bsdf.inputs["Alpha"].default_value = float(np.clip(al, 0.05, 1.0))
            _apply_principled_extras(m, bsdf)
            seen[m.name] = nm
            slot.material = nm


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
        except Exception:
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
    """Evaluate a representative average value for fast per-material architectural export."""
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


def _simplify_materials_for_architecture(objs):
    """Preserve every distinct architectural material with clean BSDF values (crisp edges, tiny size)."""
    seen = {}
    for o in objs:
        for slot in o.material_slots:
            m = slot.material
            if not m:
                continue
            if m.name in seen:
                slot.material = seen[m.name]
                continue
            col = _sample_material_socket(m, "Base Color", (0.65, 0.62, 0.56))
            if isinstance(col, float):
                col = (col, col, col)
            met = _sample_material_socket(m, "Metallic", 0.0)
            if isinstance(met, tuple):
                met = met[0]
            rgh = _sample_material_socket(m, "Roughness", 0.55)
            if isinstance(rgh, tuple):
                rgh = rgh[0]
            nm = bpy.data.materials.new(f"wf_{m.name}")
            nm.use_nodes = True
            bsdf = next(n for n in nm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            bsdf.inputs["Base Color"].default_value = (*col[:3], 1.0)
            bsdf.inputs["Metallic"].default_value = float(np.clip(met, 0.0, 1.0))
            bsdf.inputs["Roughness"].default_value = float(np.clip(rgh, 0.06, 0.96))
            seen[m.name] = nm
            slot.material = nm


def _decimate_to_budget(objs, target_verts, min_verts_to_touch=1200, min_ratio=0.05, protect_keywords=()):
    """Proportionally decimate only heavy unique mesh datablocks to keep total verts <= target_verts."""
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
        bpy.ops.object.modifier_apply(modifier=mod.name)
        processed_data[orig_data] = o.data
    after = sum(len(o.data.vertices) for o in objs)
    print(f"  DECIMATE DONE: {after:,} verts ({len(processed_data)} unique datablocks)", flush=True)
    return after


def _capture_studio_hdr(blend_path, hdr_path, max_dim_cutoff, undo_root_name=None, probe_z=0.0):
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    s = bpy.context.scene
    root_empty = bpy.data.objects.get(undo_root_name) if undo_root_name else None
    inv_root = root_empty.matrix_world.inverted() if root_empty else Matrix.Identity(4)

    for o in s.objects:
        if o.type in ("MESH", "CURVE"):
            o.hide_render = True
        elif o.type == "LIGHT":
            o.visible_camera = True
            if root_empty:
                o.matrix_world = inv_root @ o.matrix_world

    # Ensure environment background shader (not neutral camera backdrop) feeds the HDRI
    if s.world and s.world.use_nodes:
        nt = s.world.node_tree
        out_w = next((n for n in nt.nodes if n.type == "OUTPUT_WORLD"), None)
        bgs = [n for n in nt.nodes if n.type == "BACKGROUND"]
        if out_w and len(bgs) >= 2:
            # Prefer the non-camera-ray lighting shader connected to MixShader input[1]
            surf_src = out_w.inputs["Surface"].links[0].from_node if out_w.inputs["Surface"].is_linked else None
            env_bg = None
            if surf_src and surf_src.type == "MIX_SHADER" and surf_src.inputs[1].is_linked:
                cand = surf_src.inputs[1].links[0].from_node
                if cand.type == "BACKGROUND":
                    env_bg = cand
            if env_bg is None:
                env_bg = max(bgs, key=lambda n: (n.inputs["Strength"].default_value, sum(n.inputs["Color"].default_value[:3])))
            nt.links.new(env_bg.outputs["Background"], out_w.inputs["Surface"])

    _setup_cycles(s, samples=24, denoise=False, raw=True)
    cam_d = bpy.data.cameras.new("EnvCam")
    cam_d.type = "PANO"
    cam_d.panorama_type = "EQUIRECTANGULAR"
    cam_o = bpy.data.objects.new("EnvCam", cam_d)
    s.collection.objects.link(cam_o)
    cam_o.location = (0.0, 0.0, probe_z)
    cam_o.rotation_euler = (math.pi / 2, 0, -math.pi / 2)
    s.camera = cam_o
    s.render.resolution_x = 1024
    s.render.resolution_y = 512
    s.render.image_settings.file_format = "HDR"
    s.render.filepath = str(hdr_path)
    bpy.ops.render.render(write_still=True)
    # Clamp extreme lamp-proximity firefly spikes (e.g. Pantheon 20,480 spike) without crushing normal studio HDRIs!
    im_h = bpy.data.images.load(str(hdr_path))
    px_h = np.array(im_h.pixels[:], dtype=np.float32).reshape((-1, 4))
    if float(px_h[:, :3].max()) > 25.0:
        px_h[:, :3] = np.clip(px_h[:, :3], 0.0, 4.5)
        if float(px_h[:, :3].mean()) > 1.0:
            px_h[:, :3] *= 0.45
        im_h.pixels.foreach_set(px_h.ravel())
        im_h.filepath_raw = str(hdr_path)
        im_h.file_format = "HDR"
        im_h.save()
    bpy.data.images.remove(im_h)


def _add_planar_bake_uv_preserving_orig(obj, orig_uv_name="Decoration UV"):
    mesh = obj.data
    dec_uv = mesh.uv_layers[orig_uv_name]
    dec_uv.active_render = True
    if "BakeUV" in mesh.uv_layers:
        mesh.uv_layers.remove(mesh.uv_layers["BakeUV"])
    bake_uv = mesh.uv_layers.new(name="BakeUV")
    bake_uv.active = True
    dec_uv.active_render = True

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
        uv_links = [
            (l.from_node, l.to_socket)
            for l in list(nt.links)
            if l.from_node.type == "TEX_COORD" and l.from_socket.name == "UV"
        ]
        if not uv_links:
            continue
        uv_node = nt.nodes.new("ShaderNodeUVMap")
        uv_node.uv_map = uv_name
        for src, dst in uv_links:
            old_link = next((l for l in nt.links if l.from_node == src and l.to_socket == dst), None)
            if old_link:
                nt.links.remove(old_link)
            nt.links.new(uv_node.outputs["UV"], dst)
        cleanup.append((nt, uv_node))
    return cleanup


def _bake_socket_raw(obj, mats, socket_name, res_w, res_h, samples=4, margin=8, fallback=(0.5, 0.5, 0.5)):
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
            if n.type in ("AMBIENT_OCCLUSION", "BEVEL") and getattr(n, "samples", 1) > 2:
                ao_saved.append((n, n.samples))
                n.samples = 2
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out_node = next((n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if not bsdf or not out_node:
            continue
        orig = out_node.inputs["Surface"].links[0].from_socket if out_node.inputs["Surface"].is_linked else None
        emit = nt.nodes.new("ShaderNodeEmission")
        sock = bsdf.inputs.get(socket_name)
        if sock and sock.is_linked:
            nt.links.new(sock.links[0].from_socket, emit.inputs["Color"])
        elif sock:
            v = sock.default_value
            if isinstance(v, (float, int)):
                emit.inputs["Color"].default_value = (float(v), float(v), float(v), 1.0)
            else:
                emit.inputs["Color"].default_value = (float(v[0]), float(v[1]), float(v[2]), 1.0)
        else:
            emit.inputs["Color"].default_value = (*fallback, 1.0)
        nt.links.new(emit.outputs["Emission"], out_node.inputs["Surface"])
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = img
        for n in nt.nodes:
            n.select = False
        tex.select = True
        nt.nodes.active = tex
        saved.append((nt, out_node, orig, emit, tex))

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="EMIT", margin=margin, use_clear=True)
    px = np.array(img.pixels[:], dtype=np.float32).reshape((res_h, res_w, 4))
    for nt, out_node, orig, emit, tex in saved:
        if orig:
            nt.links.new(orig, out_node.inputs["Surface"])
        nt.nodes.remove(emit)
        nt.nodes.remove(tex)
    for n, old_s in ao_saved:
        n.samples = old_s
    bpy.data.images.remove(img)
    return px


def _bake_normal_and_ao(obj, mats, res_w, res_h, margin=8, ao_samples=20, bake_ao=True):
    bpy.context.scene.cycles.samples = 4 if bake_ao else 1
    img_n = bpy.data.images.new("_wf_nrm", width=res_w, height=res_h, alpha=False, float_buffer=True)
    img_n.colorspace_settings.name = "Non-Color"
    tns = []
    ao_saved = []
    for mat in mats:
        if not mat or not mat.use_nodes:
            continue
        nt = mat.node_tree
        for n in nt.nodes:
            if n.type in ("AMBIENT_OCCLUSION", "BEVEL") and getattr(n, "samples", 1) > 2:
                ao_saved.append((n, n.samples))
                n.samples = 2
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
    bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=margin, use_clear=True)
    px_n = np.array(img_n.pixels[:], dtype=np.float32).reshape((res_h, res_w, 4))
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
    bpy.ops.object.bake(type="AO", margin=margin, use_clear=True)
    px_ao = np.array(img_ao.pixels[:], dtype=np.float32).reshape((res_h, res_w, 4))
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


def _bake_atlas_group(objs, work_dir, tag, res_w, res_h, margin=8, ao_samples=20, island_margin=0.006, sheen=0.0, sheen_rough=0.5, sheen_tint=None, coat=0.0, coat_rough=0.03):
    if len(objs) > 1:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        bpy.context.view_layer.objects.active = objs[0]
        bpy.ops.object.join()
    obj = objs[0]
    mats = list({slot.material for slot in obj.material_slots if slot.material})
    if len(obj.data.polygons) > 15000 and island_margin > 0.002:
        island_margin = 0.0018
        margin = min(margin, 4)
    # Preserve existing primary UV if procedural nodes explicitly read UV
    uses_uv = any(
        l.from_node.type == "TEX_COORD" and l.from_socket.name == "UV"
        for m in mats if m and m.use_nodes for l in m.node_tree.links
    )
    orig_uv_name = obj.data.uv_layers[0].name if (uses_uv and obj.data.uv_layers) else None
    if orig_uv_name:
        obj.data.uv_layers[orig_uv_name].active_render = True
        if "BakeUV" in obj.data.uv_layers:
            obj.data.uv_layers.remove(obj.data.uv_layers["BakeUV"])
        obj.data.uv_layers.new(name="BakeUV").active = True
        obj.data.uv_layers[orig_uv_name].active_render = True
    else:
        while len(obj.data.uv_layers) > 0:
            obj.data.uv_layers.remove(obj.data.uv_layers[0])
        obj.data.uv_layers.new(name="UVMap")

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(80.0), island_margin=island_margin, scale_to_bounds=True)
    bpy.ops.object.mode_set(mode="OBJECT")

    cleanup = _pin_uv_nodes(mats, orig_uv_name) if orig_uv_name else []
    print(f"  BAKE [{tag} {res_w}x{res_h}] mats={len(mats)} island_margin={island_margin} preserve_uv={orig_uv_name}", flush=True)
    px_col = _bake_socket_raw(obj, mats, "Base Color", res_w, res_h, samples=4, margin=margin)
    px_rgh = _bake_socket_raw(obj, mats, "Roughness", res_w, res_h, samples=4, margin=margin, fallback=(0.45, 0.45, 0.45))
    px_met = _bake_socket_raw(obj, mats, "Metallic", res_w, res_h, samples=4, margin=margin, fallback=(0.0, 0.0, 0.0))
    px_nrm, px_ao = _bake_normal_and_ao(obj, mats, res_w, res_h, margin=margin, ao_samples=ao_samples)
    for nt, nd in cleanup:
        nt.nodes.remove(nd)

    ao_r = np.clip(px_ao[:, :, 0:1], 0.25, 1.0)
    orm = np.ones((res_h, res_w, 4), dtype=np.float32)
    orm[:, :, 0] = ao_r[:, :, 0]
    orm[:, :, 1] = np.clip(px_rgh[:, :, 0], 0.04, 0.98)
    orm[:, :, 2] = np.clip(px_met[:, :, 0], 0.0, 1.0)
    c_p, o_p, n_p = work_dir / f"{tag}_col.jpg", work_dir / f"{tag}_orm.png", work_dir / f"{tag}_nrm.png"
    _save_image_np(px_col, res_w, res_h, c_p, is_srgb=True, fmt="JPEG")
    _save_image_np(orm, res_w, res_h, o_p, is_srgb=False, fmt="PNG")
    _save_image_np(px_nrm, res_w, res_h, n_p, is_srgb=False, fmt="PNG")

    if orig_uv_name:
        obj.data.uv_layers.remove(obj.data.uv_layers[orig_uv_name])
        obj.data.uv_layers["BakeUV"].name = "UVMap"
        obj.data.uv_layers["UVMap"].active = True
        obj.data.uv_layers["UVMap"].active_render = True
    mat = _make_baked_pbr_mat(f"{tag}_baked", c_p, o_p, n_p, sheen=sheen, sheen_rough=sheen_rough, sheen_tint=sheen_tint, coat=coat, coat_rough=coat_rough)
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def _assign_box_uv(objs, uv_scale=1.0):
    """Continuous world-axis triplanar box UV (zero island splitting bloat!)."""
    for o in objs:
        mesh = o.data
        if mesh.uv_layers:
            while len(mesh.uv_layers) > 0:
                mesh.uv_layers.remove(mesh.uv_layers[0])
        uv_data = mesh.uv_layers.new(name="UVMap").data
        mw = o.matrix_world
        rot3 = mw.to_3x3()
        for poly in mesh.polygons:
            wn = rot3 @ poly.normal
            ax, ay, az = abs(wn.x), abs(wn.y), abs(wn.z)
            for li in poly.loop_indices:
                p = mw @ mesh.vertices[mesh.loops[li].vertex_index].co
                if az >= ax and az >= ay:
                    uv_data[li].uv = (float(p.x * uv_scale), float(p.y * uv_scale))
                elif ax >= ay:
                    uv_data[li].uv = (float(p.y * uv_scale), float(p.z * uv_scale))
                else:
                    uv_data[li].uv = (float(p.x * uv_scale), float(p.z * uv_scale))


def _make_tile_seamless(arr):
    """Two-pass separable variance-preserving half-shift blend (100% seamless in X & Y)."""
    def _blend_axis(rgb, axis):
        n = rgb.shape[axis]
        shifted = np.roll(rgb, n // 2, axis=axis)
        t = np.linspace(0.0, 1.0, n, endpoint=False, dtype=np.float32)
        w = 0.5 - 0.5 * np.cos(2.0 * np.pi * t)
        shape = [1, 1, 1]
        shape[axis] = n
        m = w.reshape(shape)
        mean = rgb.mean(axis=(0, 1), keepdims=True)
        denom = np.sqrt(np.maximum(1e-4, m * m + (1.0 - m) * (1.0 - m)))
        return mean + ((rgb - mean) * m + (shifted - mean) * (1.0 - m)) / denom

    rgb = _blend_axis(arr[:, :, :3].astype(np.float32), axis=1)
    rgb = _blend_axis(rgb, axis=0)
    out = arr.copy()
    out[:, :, :3] = np.clip(rgb, 0.0, 1.0)
    return out


def _bake_material_tiles(objs, work_dir, tile_res=256, uv_scale=1.0, sample_span=2.0):
    """Bake real procedural PBR tile (BaseColor/Roughness/Metallic/Normal) for every unique material!
    Keeps continuous box UVs (zero seam duplication) and real mottling/grain/brick/bump from `.blend`.
    """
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
    swatch.location = (0.0, 0.0, -9999.0)

    # Collect unique materials in deterministic order
    uniq = {}
    for o in objs:
        for slot in o.material_slots:
            if slot.material and slot.material.name not in uniq:
                uniq[slot.material.name] = slot.material

    print(f"  TILE BAKE: {len(uniq)} unique materials @ {tile_res}x{tile_res}", flush=True)
    rebuilt = {}
    # Isolate swatch + bake 2-triangle procedural tiles on CPU (0.06s/pass vs OptiX multi-minute shader recompiles!)
    scene = bpy.context.scene
    prev_device = scene.cycles.device
    prev_hidden = {o: o.hide_render for o in scene.objects}
    for o in scene.objects:
        if o != swatch:
            o.hide_render = True
    scene.cycles.device = "CPU"
    try:
        for idx, (mname, orig_mat) in enumerate(uniq.items()):
            if not orig_mat.use_nodes:
                rebuilt[mname] = orig_mat
                continue
            if _is_transmissive_mat(orig_mat):
                dummy_mesh = bpy.data.meshes.new("_wf_g_tmp")
                dummy_obj = bpy.data.objects.new("_wf_g_tmp", dummy_mesh)
                dummy_mesh.materials.append(orig_mat)
                _simplify_glass_materials([dummy_obj])
                rebuilt[mname] = dummy_mesh.materials[0]
                bpy.data.objects.remove(dummy_obj, do_unlink=True)
                bpy.data.meshes.remove(dummy_mesh)
                continue
            swatch.data.materials.clear()
            swatch.data.materials.append(orig_mat)

            px_col = _bake_socket_raw(swatch, [orig_mat], "Base Color", tile_res, tile_res, samples=1, margin=0)
            px_rgh = _bake_socket_raw(swatch, [orig_mat], "Roughness", tile_res, tile_res, samples=1, margin=0, fallback=(0.5, 0.5, 0.5))
            px_met = _bake_socket_raw(swatch, [orig_mat], "Metallic", tile_res, tile_res, samples=1, margin=0, fallback=(0.0, 0.0, 0.0))
            px_nrm, _ = _bake_normal_and_ao(swatch, [orig_mat], tile_res, tile_res, margin=0, ao_samples=1, bake_ao=False)

            has_grid = any(n.type in ("TEX_BRICK", "TEX_CHECKER", "TEX_WAVE") for n in orig_mat.node_tree.nodes)
            if not has_grid:
                px_col = _make_tile_seamless(px_col)
                px_rgh = _make_tile_seamless(px_rgh)
                px_met = _make_tile_seamless(px_met)
                px_nrm = _make_tile_seamless(px_nrm)

            # Skip normal map if completely flat to keep tile count & GLB super lean
            flat_nrm = float(np.abs(px_nrm[:, :, :2] - 0.5).max()) < 0.008

            c_p = tile_dir / f"m{idx:03d}_col.jpg"
            _save_image_np(px_col, tile_res, tile_res, c_p, is_srgb=True, fmt="JPEG")

            nm = bpy.data.materials.new(f"wf_{mname}")
            nm.use_nodes = True
            nt = nm.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

            tc = nt.nodes.new("ShaderNodeTexImage")
            tc.image = bpy.data.images.load(str(c_p))
            tc.image.colorspace_settings.name = "sRGB"
            nt.links.new(tc.outputs["Color"], bsdf.inputs["Base Color"])

            mean_rgh = float(np.clip(px_rgh[:, :, 0].mean(), 0.06, 0.96))
            mean_met = float(np.clip(px_met[:, :, 0].mean(), 0.0, 1.0))
            rgh_var = float(px_rgh[:, :, 0].std())
            if rgh_var > 0.008:
                orm = np.ones((tile_res, tile_res, 4), dtype=np.float32)
                orm[:, :, 0] = 1.0
                orm[:, :, 1] = np.clip(px_rgh[:, :, 0], 0.06, 0.96)
                orm[:, :, 2] = np.clip(px_met[:, :, 0], 0.0, 1.0)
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

            if not flat_nrm:
                n_p = tile_dir / f"m{idx:03d}_nrm.png"
                _save_image_np(px_nrm, tile_res, tile_res, n_p, is_srgb=False, fmt="PNG")
                tn = nt.nodes.new("ShaderNodeTexImage")
                tn.image = bpy.data.images.load(str(n_p))
                tn.image.colorspace_settings.name = "Non-Color"
                nmap = nt.nodes.new("ShaderNodeNormalMap")
                nmap.inputs["Strength"].default_value = 0.85
                nt.links.new(tn.outputs["Color"], nmap.inputs["Color"])
                nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

            _apply_principled_extras(orig_mat, bsdf)
            rebuilt[mname] = nm
    finally:
        scene.cycles.device = prev_device
        for o, was_hidden in prev_hidden.items():
            if o.name in bpy.data.objects:
                o.hide_render = was_hidden

    bpy.data.objects.remove(swatch, do_unlink=True)
    bpy.data.meshes.remove(bm_plane_mesh)

    for o in objs:
        for slot in o.material_slots:
            if slot.material and slot.material.name in rebuilt:
                slot.material = rebuilt[slot.material.name]


def _build_offline_importmap(include_draco=False):
    missing = [f for f in REQUIRED_THREE_FILES if not (THREE_CACHE / f).is_file()]
    if include_draco:
        missing += [f for f in REQUIRED_DRACO_FILES if not (THREE_CACHE / f).is_file()]
    if missing:
        raise FileNotFoundError(
            f"缺少本地 Three.js r170 缓存：{THREE_CACHE}（缺失：{missing}）。请先将 Three.js r170 模块放入该目录。"
        )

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
    max_distance: float,
    safe_min_dist: float,
    bg_inner: str,
    bg_mid: str,
    bg_outer: str,
    use_draco: bool = False,
    arch_lighting: bool = False,
):
    importmap_json = _build_offline_importmap(include_draco=use_draco)
    b64_hdr = base64.b64encode(hdr_path.read_bytes()).decode("ascii")
    b64_glb = base64.b64encode(glb_path.read_bytes()).decode("ascii")
    b64_shadow = base64.b64encode(shadow_path.read_bytes()).decode("ascii")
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
    agx_contrast = "1.24" if arch_lighting else "1.2"
    tone_exp_js = "1.02" if arch_lighting else f"Math.pow(2, {exposure_ev:.4f})"
    shadow_cfg_js = (
        "renderer.shadowMap.enabled = true;\n    renderer.shadowMap.type = THREE.PCFSoftShadowMap;"
        if arch_lighting else ""
    )
    arch_lights_js = (
        """const sun = new THREE.DirectionalLight(0xfff1d8, 1.55);
    sun.position.set(-4.2, 9.5, 5.2);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    const sd0 = 3.2;
    sun.shadow.camera.left = -sd0; sun.shadow.camera.right = sd0;
    sun.shadow.camera.top = sd0; sun.shadow.camera.bottom = -sd0;
    sun.shadow.camera.near = 1.0; sun.shadow.camera.far = 24.0;
    sun.shadow.bias = -0.0008;
    sun.shadow.normalBias = 0.015;
    sun.shadow.radius = 3;
    scene.add(sun);
    scene.add(new THREE.HemisphereLight(0xd2e1f5, 0x5c4630, 0.16));"""
        if arch_lighting else "const sun = null;"
    )
    mesh_shadow_js = (
        "obj.castShadow = true;\n        obj.receiveShadow = true;\n        m.shadowSide = THREE.DoubleSide;\n        if ('aoMapIntensity' in m) m.aoMapIntensity = 1.0;\n        m.envMapIntensity = 0.82;"
        if arch_lighting else "if ('aoMapIntensity' in m) m.aoMapIntensity = 0.85;\n        m.envMapIntensity = 1.0;"
    )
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
  .loading.hidden { opacity: 0; pointer-events: none; }
</style>
<script type="importmap">
__IMPORTMAP__
</script>
</head>
<body>
  <div class="placard ui-el">
    <h1>__TITLE__</h1>
    __SUB_HTML__
  </div>
  <div class="controls-wrap ui-el">
    <div class="hint" id="hint">左键旋转 · Ctrl+左键 / 右键平移 · 滚轮缩放 · 双击复位 · H 显隐</div>
    <div class="dock" role="toolbar" aria-label="展品控制">
      <button class="btn" id="btnInterior" title="放开近距限制并启用光标缩放，可自由平移穿入查看内部">允许穿入</button>
      <div class="sep"></div>
      <button class="btn" id="btnBg" title="切换背景预设 (暖灰 / 纯白 / 浅灰 / 深灰 / 玄黑)"><span class="bg-dot" id="bgDot" style="background:#dcd7cd"></span><span id="bgLabel">暖灰</span></button>
      <div class="sep"></div>
      <button class="btn" id="btnReset" title="重置视角 (双击画布)">复位</button>
      <div class="sep"></div>
      <button class="btn" id="btnHideUI" title="隐藏全部文字与按钮 (按 H 或点右下角恢复)">隐藏界面</button>
    </div>
  </div>
  <button class="restore-btn" id="btnShowUI" title="显示界面 (H)" aria-label="显示界面">
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
      <path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"></path>
      <circle cx="12" cy="12" r="3"></circle>
    </svg>
  </button>
  <div class="loading" id="loading"></div>
  <script>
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

    // Exact Blender 5.3 `AgX - Medium High Contrast` Look (config.ocio: log contrast 1.2 @ 0.606)
    THREE.ShaderChunk.tonemapping_pars_fragment = THREE.ShaderChunk.tonemapping_pars_fragment.replace(
      'color = ( color - AgxMinEv ) / ( AgxMaxEv - AgxMinEv );\n\tcolor = clamp( color, 0.0, 1.0 );',
      `color = ( color - AgxMinEv ) / ( AgxMaxEv - AgxMinEv );
       color = clamp( color, 0.0, 1.0 );
       color = clamp( 0.606 + ( color - 0.606 ) * __AGX_CONTRAST__, 0.0, 1.0 );`
    );

    const loadingEl = document.getElementById('loading');
    const hintEl = document.getElementById('hint');
    const btnInterior = document.getElementById('btnInterior');
    const btnReset = document.getElementById('btnReset');
    const btnHideUI = document.getElementById('btnHideUI');
    const btnShowUI = document.getElementById('btnShowUI');
    if (window.matchMedia && window.matchMedia('(pointer: coarse)').matches) {
      hintEl.textContent = '单指旋转 · 双指平移缩放 · 双击复位';
    }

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
    renderer.toneMapping = THREE.AgXToneMapping;
    renderer.toneMappingExposure = __TONE_EXP_JS__;
    document.body.prepend(renderer.domElement);

    const scene = new THREE.Scene();
    const HOME_POS = new THREE.Vector3(__HOME_POS__);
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
    let safeBox = null;
    let dynamicMinDist = SAFE_MIN_DIST;

    function enforceExteriorBoundary() {
      if (allowInterior || !safeBox) return;
      const p = camera.position;
      if (safeBox.containsPoint(p)) {
        // Push camera cleanly onto the nearest outer face of the safe bounding box
        const dxMin = Math.abs(p.x - safeBox.min.x), dxMax = Math.abs(safeBox.max.x - p.x);
        const dyMin = Math.abs(p.y - safeBox.min.y), dyMax = Math.abs(safeBox.max.y - p.y);
        const dzMin = Math.abs(p.z - safeBox.min.z), dzMax = Math.abs(safeBox.max.z - p.z);
        const m = Math.min(dxMin, dxMax, dyMin, dyMax, dzMin, dzMax);
        if (m === dzMax) p.z = safeBox.max.z;
        else if (m === dzMin) p.z = safeBox.min.z;
        else if (m === dyMax) p.y = safeBox.max.y;
        else if (m === dxMax) p.x = safeBox.max.x;
        else if (m === dxMin) p.x = safeBox.min.x;
        else p.y = safeBox.min.y;
      }
    }

    function setInteriorMode(on) {
      allowInterior = on;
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
      controls.update();
    }

    function resetView() {
      camera.position.copy(HOME_POS);
      controls.target.copy(HOME_TGT);
      controls.update();
    }

    function setUIHidden(hidden) {
      document.body.classList.toggle('ui-hidden', hidden);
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
    btnReset.addEventListener('click', resetView);
    btnHideUI.addEventListener('click', () => setUIHidden(true));
    btnShowUI.addEventListener('click', () => setUIHidden(false));
    window.addEventListener('keydown', e => {
      if (e.key === 'h' || e.key === 'H') setUIHidden(!document.body.classList.contains('ui-hidden'));
      else if (e.key === 'Escape' && document.body.classList.contains('ui-hidden')) setUIHidden(false);
    });
    renderer.domElement.addEventListener('dblclick', resetView);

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
            float a = clamp(s.a * fade * uOpacity, 0.0, 1.0);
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
    });

    __DRACO_SETUP_JS__
    gltfLoader.parse(b64ToAB(window.WF_ASSETS.glb), '', gltf => {
      gltf.scene.traverse(obj => {
        if (!obj.isMesh || !obj.material) return;
        const m = obj.material;
        m.side = THREE.DoubleSide;
        if (m.map) m.map.anisotropy = maxAniso;
        if (m.roughnessMap) m.roughnessMap.anisotropy = maxAniso;
        if (m.metalnessMap) m.metalnessMap.anisotropy = maxAniso;
        if (m.normalMap) m.normalMap.anisotropy = maxAniso;
        __MESH_SHADOW_JS__
      });
      scene.add(gltf.scene);
      const rawBox = new THREE.Box3().setFromObject(gltf.scene);
      const sz = rawBox.getSize(new THREE.Vector3());
      if (sun) {
        const sd = Math.max(3.2, Math.max(sz.x, sz.z) * 0.65);
        sun.shadow.camera.left = -sd; sun.shadow.camera.right = sd;
        sun.shadow.camera.top = sd; sun.shadow.camera.bottom = -sd;
        sun.shadow.camera.updateProjectionMatrix();
      }
      const margin = Math.max(0.18, Math.min(sz.x, sz.y, sz.z) * 0.14);
      safeBox = rawBox.clone().expandByScalar(margin);
      dynamicMinDist = Math.max(SAFE_MIN_DIST, Math.min(sz.x, sz.y, sz.z) * 0.65);
      if (!allowInterior) {
        controls.minDistance = dynamicMinDist;
        enforceExteriorBoundary();
      }
      loadingEl.classList.add('hidden');
    });

    window.addEventListener('resize', () => {
      camera.aspect = window.innerWidth / window.innerHeight;
      camera.updateProjectionMatrix();
      renderer.setSize(window.innerWidth, window.innerHeight);
    });

    (function animate() {
      requestAnimationFrame(animate);
      controls.update();
      enforceExteriorBoundary();
      renderer.render(scene, camera);
    })();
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
            .replace("__HDR_B64__", b64_hdr)
            .replace("__GLB_B64__", b64_glb)
            .replace("__SHADOW_B64__", b64_shadow)
            .replace("__EXP_EV__", f"{exposure_ev:.4f}")
            .replace("__AGX_CONTRAST__", agx_contrast)
            .replace("__TONE_EXP_JS__", tone_exp_js)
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
    out_html.write_text(html, encoding="utf-8")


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
    if not blend_path.is_file():
        raise FileNotFoundError(f"找不到源工程：{blend_path}")

    out_dir = PROJECT / "output" / "demos" / rel
    glb_dir = out_dir / "glb"
    glb_dir.mkdir(parents=True, exist_ok=True)
    work_dir = PROJECT / "output" / "_cache" / "demo_bake" / rel / stem
    work_dir.mkdir(parents=True, exist_ok=True)

    hdr_path = work_dir / "studio.hdr"
    shadow_path = work_dir / "shadow.png"
    glb_path = glb_dir / f"{stem}.glb"
    html_path = out_dir / f"{stem}.html"
    verify_png = work_dir / "verify.png"

    print(f"\n=== DEMO EXPORT [{mode}] {rel}/{stem} ===", flush=True)

    # Defaults per exhibit category
    if target_verts is None:
        target_verts = {"weapon": 300_000, "sculpture": 185_000, "vessel": 190_000, "architecture": 195_000}.get(mode, 200_000)
    if atlas_res is None:
        atlas_res = {"weapon": 2048, "sculpture": 2048, "vessel": 2048, "architecture": 2048}.get(mode, 2048)
    if bake_strategy == "auto":
        bake_strategy = "per_mat_fast" if mode == "architecture" else ("weapon_hybrid" if mode == "weapon" else "atlas")

    # 1. Capture original lighting HDRI directly from source .blend
    undo_root = None
    if mode == "weapon":
        bpy.ops.wm.open_mainfile(filepath=str(blend_path))
        undo_root = next((nm for nm in ("Exhibit orientation", "展品坐标") if bpy.data.objects.get(nm)), None)
    _capture_studio_hdr(blend_path, hdr_path, max_dim_cutoff, undo_root_name=undo_root, probe_z=4.0 if mode == "architecture" else 0.0)

    # 2. Re-open clean .blend & prepare geometry
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    s = bpy.context.scene
    exposure_ev = float(s.view_settings.exposure)
    _setup_cycles(s, samples=4, denoise=False, raw=True)

    root_empty = bpy.data.objects.get(undo_root) if undo_root else None
    root_mw = root_empty.matrix_world.copy() if root_empty else Matrix.Identity(4)
    orig_lights = []
    for o in list(s.objects):
        if o.type == "LIGHT":
            lmw = (root_mw.inverted() @ o.matrix_world).copy() if root_empty else o.matrix_world.copy()
            orig_lights.append((o.name, o.data.type, o.data.energy, tuple(o.data.color), getattr(o.data, "size", 1.0), getattr(o.data, "size_y", 1.0), lmw))
            bpy.data.objects.remove(o, do_unlink=True)
        elif o.type == "CAMERA":
            bpy.data.objects.remove(o, do_unlink=True)
        elif _is_backdrop(o, max_dim_cutoff=max_dim_cutoff):
            bpy.data.objects.remove(o, do_unlink=True)

    curves = [o for o in s.objects if o.type == "CURVE" and not o.hide_render]
    if curves:
        bpy.ops.object.select_all(action="DESELECT")
        for o in curves:
            o.select_set(True)
        bpy.context.view_layer.objects.active = curves[0]
        bpy.ops.object.convert(target="MESH")

    meshes = [o for o in s.objects if o.type == "MESH" and not o.hide_render]
    if not meshes:
        raise RuntimeError(f"{stem}.blend 中没有可导出的可见网格")

    # 3. Materials & baking strategy
    all_out = []
    if bake_strategy == "per_mat_tiles":
        if target_verts and sum(len(o.data.vertices) for o in meshes) > target_verts:
            # Apply existing modifiers cleanly in stack order before selective decimation
            for o in meshes:
                if o.modifiers:
                    if o.data.users > 1:
                        o.data = o.data.copy()
                    bpy.ops.object.select_all(action="DESELECT")
                    o.select_set(True)
                    bpy.context.view_layer.objects.active = o
                    bpy.ops.object.convert(target="MESH")
            _decimate_to_budget(
                meshes, target_verts, min_verts_to_touch=30000, min_ratio=0.18,
                protect_keywords=("tamburo", "rotonda", "pared", "muro", "wall", "arc", "筒墙", "colonna", "abside", "avancorpo"),
            )
        _bake_material_tiles(meshes, work_dir, tile_res=tile_res, uv_scale=tile_uv_scale, sample_span=tile_sample_span)
        all_out = meshes
    elif bake_strategy == "per_mat_fast":
        # Convert modified objects first (preserving single-user instances cleanly) so modifiers apply in stack order
        for o in meshes:
            if o.modifiers:
                if o.data.users > 1:
                    o.data = o.data.copy()
                bpy.ops.object.select_all(action="DESELECT")
                o.select_set(True)
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.convert(target="MESH")
        if mode == "architecture":
            _decimate_to_budget(
                meshes, target_verts, min_verts_to_touch=12000, min_ratio=0.06,
                protect_keywords=("tamburo", "rotonda", "pared", "muro", "wall", "arc", "筒墙", "colonna", "abside", "avancorpo"),
            )
        else:
            _decimate_to_budget(meshes, target_verts, min_verts_to_touch=2000, min_ratio=0.08)
        _simplify_materials_for_architecture(meshes)
        all_out = meshes
    elif mode == "weapon" and any(o.data.uv_layers and "Decoration UV" in o.data.uv_layers for o in meshes):
        # Goujian-class specialized blade + bronze + jewels + silk + gilt grouping
        blade_objs, insc_objs, jewel_objs, silk_objs, bronze_objs = [], [], [], [], []
        for o in meshes:
            mn = " ".join(m.name.lower() for m in o.data.materials if m)
            nm = o.name.lower()
            if "diamond" in mn or "Decoration UV" in o.data.uv_layers:
                blade_objs.append(o)
            elif "inscription" in nm or "gilt bird-worm" in mn:
                insc_objs.append(o)
            elif "turquoise" in mn or "blue glass" in mn or "vacant" in mn:
                jewel_objs.append(o)
            elif "silk" in mn:
                silk_objs.append(o)
            else:
                bronze_objs.append(o)
        if blade_objs:
            blade = blade_objs[0]
            _add_planar_bake_uv_preserving_orig(blade, "Decoration UV")
            b_mats = list({slot.material for slot in blade.material_slots if slot.material})
            cl = _pin_uv_nodes(b_mats, "Decoration UV")
            px_col = _bake_socket_raw(blade, b_mats, "Base Color", 4096, 2048, samples=4, margin=6)
            px_rgh = _bake_socket_raw(blade, b_mats, "Roughness", 4096, 2048, samples=4, margin=6, fallback=(0.30, 0.30, 0.30))
            px_met = _bake_socket_raw(blade, b_mats, "Metallic", 4096, 2048, samples=4, margin=6, fallback=(0.85, 0.85, 0.85))
            px_nrm, px_ao = _bake_normal_and_ao(blade, b_mats, 4096, 2048, margin=6, ao_samples=20)
            for nt, nd in cl:
                nt.nodes.remove(nd)
            ao_r = np.clip(px_ao[:, :, 0:1], 0.25, 1.0)
            orm = np.ones((2048, 4096, 4), dtype=np.float32)
            orm[:, :, 0] = ao_r[:, :, 0]
            orm[:, :, 1] = np.clip(px_rgh[:, :, 0], 0.04, 0.98)
            orm[:, :, 2] = np.clip(px_met[:, :, 0], 0.0, 1.0)
            bc, bo, bn = work_dir / "blade_col.jpg", work_dir / "blade_orm.png", work_dir / "blade_nrm.png"
            _save_image_np(px_col, 4096, 2048, bc, is_srgb=True, fmt="JPEG")
            _save_image_np(orm, 4096, 2048, bo, is_srgb=False, fmt="PNG")
            _save_image_np(px_nrm, 4096, 2048, bn, is_srgb=False, fmt="PNG")
            blade.data.uv_layers.remove(blade.data.uv_layers["Decoration UV"])
            blade.data.uv_layers["BakeUV"].name = "UVMap"
            blade.data.uv_layers["UVMap"].active = True
            blade.data.uv_layers["UVMap"].active_render = True
            b_mat = _make_baked_pbr_mat("blade_baked", bc, bo, bn)
            blade.data.materials.clear()
            blade.data.materials.append(b_mat)
            all_out.append(blade)
        if bronze_objs:
            all_out.append(_bake_atlas_group(bronze_objs, work_dir, "bronze", 3072, 3072, margin=12, ao_samples=20))
        if jewel_objs:
            all_out.append(_bake_atlas_group(jewel_objs, work_dir, "jewels", 1024, 1024, margin=10, ao_samples=16))
        if silk_objs:
            all_out.append(_bake_atlas_group(silk_objs, work_dir, "silk", 1024, 1024, margin=10, ao_samples=16, sheen=0.11, sheen_rough=0.55, sheen_tint=(0.058, 0.019, 0.011)))
        for o in insc_objs:
            for slot in o.material_slots:
                if slot.material:
                    slot.material.name = "Gilt_BirdWorm"
            all_out.append(o)
    elif mode == "weapon" and bake_strategy == "weapon_hybrid":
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
            sw, sr, st = _sample_sheen_params(uv_objs)
            cw, cr = _sample_coat_params(uv_objs)
            all_out.append(_bake_atlas_group(uv_objs, work_dir, "uv_atlas", atlas_res, atlas_res, margin=6, ao_samples=18, island_margin=0.002, sheen=sw, sheen_rough=sr, sheen_tint=st, coat=cw, coat_rough=cr))
        if glass_objs:
            _simplify_glass_materials(glass_objs)
            all_out.extend(glass_objs)
    else:
        # Generic high-fidelity atlas bake (sculptures / vessels using atlas mode)
        cw, cr = _sample_coat_params(meshes)
        _decimate_to_budget(meshes, target_verts, min_verts_to_touch=1800)
        all_out.append(_bake_atlas_group(meshes, work_dir, "atlas", atlas_res, atlas_res, margin=6, ao_samples=18, island_margin=0.002, coat=cw, coat_rough=cr))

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
    for q in (95, 92, 88, 82, 74):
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
            export_image_quality=q,
            export_yup=True,
        )
        if use_draco:
            export_kwargs.update(
                export_draco_mesh_compression_enable=True,
                export_draco_mesh_compression_level=7,
                export_draco_position_quantization=14,
                export_draco_normal_quantization=10,
                export_draco_texcoord_quantization=12,
            )
        bpy.ops.export_scene.gltf(**export_kwargs)
        glb_mb = glb_path.stat().st_size / 1024 / 1024
        draco_extra = 0.25 if use_draco else 0.0
        est_mb = (glb_mb + 0.88 + draco_extra + 0.25 + 0.20) * 1.334
        print(f"  GLB q={q}: {glb_mb:.2f} MB (est HTML ~{est_mb:.2f} MB)", flush=True)
        if est_mb <= max_html_mb - 0.15:
            break
    else:
        print(f"  [超上限提示] 已降至最低画质 q=74，预估 HTML 仍达 ~{est_mb:.2f} MB（目标 <= {max_html_mb:.1f} MB）", flush=True)

    # 6. Bake real Cycles Shadow Catcher using original lights
    _setup_cycles(s, samples=40, denoise=True, raw=False)
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = exposure_ev

    for name, ltype, energy, col, sx, sy, lmw in orig_lights:
        if ltype == "AREA":
            ld = bpy.data.lights.new(name, "AREA")
            ld.shape = "RECTANGLE"
            ld.size = max(0.05, sx * scale)
            ld.size_y = max(0.05, sy * scale)
            ld.energy = energy * (scale ** 2)
        else:
            ld = bpy.data.lights.new(name, ltype)
            ld.energy = energy * (scale ** 2 if ltype in ("POINT", "SPOT") else 1.0)
        ld.color = col
        lo = bpy.data.objects.new(name, ld)
        s.collection.objects.link(lo)
        lo.matrix_world = Matrix.Translation(mat_xform @ lmw.to_translation()) @ lmw.to_3x3().normalized().to_4x4()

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
    s.render.resolution_x = 1024 if mode == "weapon" else 768
    if mode == "weapon":
        s.render.resolution_y = max(256, min(1024, int(round(1024 * shadow_h / shadow_w / 16.0)) * 16))
    else:
        s.render.resolution_y = 768
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGBA"
    s.render.filepath = str(shadow_path)
    bpy.ops.render.render(write_still=True)

    # 7. Quick Cycles hero verification shot of the exported GLB (Blender Z-up mapped from Three.js Y-up)
    hp = home_pos or default_home_pos
    ht = home_tgt or default_home_tgt
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    _setup_cycles(s, samples=32, denoise=True, raw=False)
    bpy.ops.import_scene.gltf(filepath=str(glb_path))
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Medium High Contrast"
    s.view_settings.exposure = exposure_ev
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
    cam_d = bpy.data.cameras.new("VerCam")
    cam_d.angle_y = math.radians(34.0)
    cam_d.sensor_fit = "VERTICAL"
    cam_o = bpy.data.objects.new("VerCam", cam_d)
    s.collection.objects.link(cam_o)
    cam_o.location = (hp[0], -hp[2], hp[1])
    cam_o.rotation_euler = (Vector((ht[0], -ht[2], ht[1])) - cam_o.location).to_track_quat("-Z", "Y").to_euler()
    s.camera = cam_o
    s.render.resolution_x = 1280
    s.render.resolution_y = 720
    s.render.filepath = str(verify_png)
    bpy.ops.render.render(write_still=True)

    # 8. Write standalone offline HTML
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
        exposure_ev=exposure_ev,
        max_distance=max_dist,
        safe_min_dist=safe_min,
        bg_inner="#e0dbd1" if mode == "architecture" else "#ece8e0",
        bg_mid="#cfc9be" if mode == "architecture" else "#dcd7cd",
        bg_outer="#b6afa3" if mode == "architecture" else "#c6c0b5",
        use_draco=use_draco,
        arch_lighting=(mode == "architecture"),
    )
    mb = html_path.stat().st_size / 1024 / 1024
    print(f"  SAVED: {html_path} ({mb:.2f} MB) | GLB: {glb_path.name} ({glb_path.stat().st_size/1024/1024:.2f} MB) | VERIFY: {verify_png}", flush=True)
    return html_path, glb_path, verify_png
