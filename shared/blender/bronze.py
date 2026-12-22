"""礼器的青铜合金、锈蚀和微表面材质。"""

import bpy


def bronze_material(origin, restored, *, scale):
    m = bpy.data.materials.new("未老化青铜 · 视觉推想" if restored else "出土青铜 · 细腻锈蚀")
    if bpy.app.version < (5, 0, 0):
        m.use_nodes = True
    nt = m.node_tree
    if nt is None:
        m.use_nodes = True
        nt = m.node_tree
    n, l = nt.nodes, nt.links
    n.clear()
    p = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    l.new(p.outputs[0], out.inputs["Surface"])
    tc = n.new("ShaderNodeTexCoord")
    tc.object = origin

    def noise(frequency, detail, rough=0.65):
        o = n.new("ShaderNodeTexNoise")
        o.inputs["Scale"].default_value = frequency * scale
        o.inputs["Detail"].default_value = detail
        o.inputs["Roughness"].default_value = rough
        l.new(tc.outputs["Object"], o.inputs["Vector"])
        return o.outputs["Fac"]

    def ramp(source, stops):
        o = n.new("ShaderNodeValToRGB")
        r = o.color_ramp
        for item, (at, c) in enumerate(stops):
            e = (
                r.elements[0]
                if item == 0
                else r.elements[-1]
                if item == len(stops) - 1
                else r.elements.new(at)
            )
            e.position = at
            e.color = (*c, 1)
        l.new(source, o.inputs[0])
        return o.outputs[0]

    # Coherent bronze alloy, oxidised patches, casting relief and micro-porosity.
    # All lengths are in metres; no image textures, UV seams or photographic grain.
    big = noise(11, 3.6, 0.64)
    mid = noise(55, 4.3, 0.70)
    grain = noise(185, 3.2, 0.68)
    micro = noise(680, 2.2, 0.62)

    def mix(a, b, f):
        o = n.new("ShaderNodeMixRGB")
        o.inputs[0].default_value = f
        l.new(a, o.inputs[1])
        l.new(b, o.inputs[2])
        return o.outputs[0]

    patina = mix(mix(big, mid, 0.45), grain, 0.16)
    vor = n.new("ShaderNodeTexVoronoi")
    vor.distance = "EUCLIDEAN"
    vor.inputs["Scale"].default_value = 290 * scale
    l.new(tc.outputs["Object"], vor.inputs["Vector"])

    def scalar(source, lo, hi, a, b):
        o = n.new("ShaderNodeMapRange")
        o.clamp = True
        o.inputs["From Min"].default_value = lo
        o.inputs["From Max"].default_value = hi
        o.inputs["To Min"].default_value = a
        o.inputs["To Max"].default_value = b
        l.new(source, o.inputs["Value"])
        return o.outputs["Result"]

    pores = scalar(vor.outputs["Distance"], 0.07, 0.29, 0, 1)
    if restored:
        # Subtle golden-brown alloy, not a mirror-polished gold or plastic surface.
        color = ramp(
            patina,
            [
                (0.20, (0.20, 0.116, 0.053)),
                (0.38, (0.285, 0.176, 0.085)),
                (0.55, (0.355, 0.234, 0.118)),
                (0.73, (0.405, 0.299, 0.164)),
                (0.88, (0.46, 0.339, 0.195)),
            ],
        )
        color = mix(
            color, ramp(grain, [(0.15, (0.20, 0.126, 0.063)), (0.85, (0.40, 0.292, 0.155))]), 0.12
        )
        metallic = scalar(patina, 0.2, 0.8, 0.91, 0.98)
        roughness = scalar(mix(mid, grain, 0.60), 0.13, 0.87, 0.32, 0.44)
        m.diffuse_color = (0.33, 0.23, 0.12, 1)
    else:
        # Ancient surface: subdued earthy cuprite / brown oxide with discontinuous
        # green patina. Corrosion is clustered rather than broad painted blotches.
        # Vary oxide colours with the same field as the local roughness.
        color = ramp(
            patina,
            [
                (0.20, (0.054, 0.034, 0.022)),
                (0.34, (0.127, 0.065, 0.034)),
                (0.42, (0.158, 0.102, 0.057)),
                (0.48, (0.110, 0.092, 0.063)),
                (0.53, (0.060, 0.093, 0.072)),
                (0.59, (0.045, 0.115, 0.090)),
                (0.66, (0.087, 0.168, 0.128)),
                (0.78, (0.168, 0.208, 0.150)),
            ],
        )
        pore_color = ramp(pores, [(0, (0.018, 0.013, 0.009)), (1, (0.15, 0.13, 0.085))])
        color = mix(color, pore_color, 0.09)
        metallic = scalar(patina, 0.27, 0.73, 0.67, 0.34)
        roughness = scalar(mix(patina, grain, 0.25), 0.32, 0.69, 0.40, 0.67)
        m.diffuse_color = (0.12, 0.102, 0.064, 1)
    l.new(color, p.inputs["Base Color"])
    l.new(metallic, p.inputs["Metallic"])
    l.new(roughness, p.inputs["Roughness"])

    def bump_chain(src, strength, distance, previous=None):
        b = n.new("ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = distance / scale
        l.new(src, b.inputs["Height"])
        if previous is not None:
            l.new(previous, b.inputs["Normal"])
        return b.outputs["Normal"]

    normal = bump_chain(mid, 0.13 if restored else 0.32, 0.0009 if restored else 0.0020)
    normal = bump_chain(grain, 0.14 if restored else 0.26, 0.00045 if restored else 0.00085, normal)
    normal = bump_chain(pores, 0.09 if restored else 0.20, 0.00025 if restored else 0.00070, normal)
    normal = bump_chain(micro, 0.10 if restored else 0.17, 0.00012 if restored else 0.00020, normal)
    l.new(normal, p.inputs["Normal"])
    return m
