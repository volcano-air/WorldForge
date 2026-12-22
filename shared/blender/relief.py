"""礼器的浮雕截面、曲线路径和网格生成。"""

from math import cos, hypot, pi, sin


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
