"""Procedural bronze and surface ornament shared by the ding and gong."""

from math import cos, hypot, pi, sin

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


class Relief:
    """Sweep low ribbons on a parametric surface, batching each family of motifs."""

    section = (
        (-1, -0.30),
        (-1, 0.02),
        (-0.83, 0.54),
        (-0.49, 0.95),
        (0.49, 0.95),
        (0.83, 0.54),
        (1, 0.02),
        (1, -0.30),
    )

    def __init__(self, make_mesh, restored, name):
        self.make_mesh = make_mesh
        self.variation = 0.018 if restored else 0.055
        self.name = name
        self.v, self.f = [], []

    def path(self, mapper, pts, width=0.003, lift=0.002):
        clean = []
        for p in pts:
            if not clean or hypot(p[0] - clean[-1][0], p[1] - clean[-1][1]) > 1e-7:
                clean.append(p)
        if len(clean) < 2:
            return
        # A loop shares the first ring. Two overlapping end caps leave a notch
        # in the eyes, borders and other closed motifs.
        loop = hypot(clean[0][0] - clean[-1][0], clean[0][1] - clean[-1][1]) < 1e-7
        if loop:
            clean.pop()
        count, n, base = len(clean), len(self.section), len(self.v)
        for i, (u, v) in enumerate(clean):
            a = clean[i - 1] if i or loop else clean[0]
            b = clean[(i + 1) % count] if loop or i + 1 < count else clean[-1]
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = max(1e-8, hypot(dx, dy))
            lx, ly = -dy / length, dx / length
            taper = 0.84 if not loop and i in (0, count - 1) else 1.0
            irregular = 1 + self.variation * sin(u * 813 + v * 471) * sin(v * 309 - u * 517)
            for lateral, h in self.section:
                w = width * lateral * taper
                self.v.append(mapper(u + lx * w, v + ly * w, h * lift * taper * irregular))
            if i or loop:
                prev = base + ((i - 1) % count) * n
                curr = base + i * n
                for j in range(n):
                    k = (j + 1) % n
                    self.f.append((prev + j, prev + k, curr + k, curr + j))
        if not loop:
            self.f.append(tuple(reversed(range(base, base + n))))
            self.f.append(tuple(range(len(self.v) - n, len(self.v))))

    def finish(self):
        if self.f:
            return self.make_mesh(self.name, self.v, self.f)


def bez(a, b, c, d, n=16):
    return [
        (
            (1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * b[0] + 3 * (1 - t) * t * t * c[0] + t**3 * d[0],
            (1 - t) ** 3 * a[1] + 3 * (1 - t) ** 2 * t * b[1] + 3 * (1 - t) * t * t * c[1] + t**3 * d[1],
        )
        for t in [k / (n - 1) for k in range(n)]
    ]


def soft_path(points, steps=4):
    # Rounded piecewise lines: take a small arc around each internal corner.
    result = [points[0]]
    for i in range(1, len(points) - 1):
        a, b, c = points[i - 1 : i + 2]
        d = 0.18
        p = (b[0] + d * (a[0] - b[0]), b[1] + d * (a[1] - b[1]))
        q = (b[0] + d * (c[0] - b[0]), b[1] + d * (c[1] - b[1]))
        result.append(p)
        for j in range(1, steps + 1):
            t = j / steps
            result.append(
                (
                    (1 - t) ** 2 * p[0] + 2 * (1 - t) * t * b[0] + t * t * q[0],
                    (1 - t) ** 2 * p[1] + 2 * (1 - t) * t * b[1] + t * t * q[1],
                )
            )
    result.append(points[-1])
    return result


def oval(x, y, rx, ry, n=40):
    return [(x + rx * cos(2 * pi * k / n), y + ry * sin(2 * pi * k / n)) for k in range(n + 1)]
