"""Procedural textures for the room: naive Caribbean-style paintings for the gallery
wall and a tileable cane weave with see-through holes. Pure numpy; writes PNGs.

    python3 mello-render/make_textures.py
"""
import struct
import zlib
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent / "textures"
OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(7)


def png(path, img):
    img = np.clip(img * 255 + 0.5, 0, 255).astype(np.uint8)
    h, w, c = img.shape
    raw = b"".join(b"\0" + img[y].tobytes() for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ct = {3: 2, 4: 6}[c]
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ct, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    Path(path).write_bytes(data)


def hexc(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.img = np.ones((h, w, 3)) * hexc(bg)
        self.Y, self.X = np.mgrid[0:h, 0:w].astype(float)

    def blend(self, mask, color, a=1.0):
        m = (mask * a)[..., None]
        self.img = self.img * (1 - m) + hexc(color) * m if isinstance(color, str) else self.img * (1 - m) + color * m

    def disc(self, cx, cy, r, color, a=1.0, soft=1.5):
        d = np.hypot(self.X - cx, self.Y - cy)
        self.blend(np.clip((r - d) / soft, 0, 1), color, a)

    def ellipse(self, cx, cy, rx, ry, color, a=1.0):
        d = np.hypot((self.X - cx) / rx, (self.Y - cy) / ry)
        self.blend(np.clip((1 - d) * min(rx, ry) / 1.5, 0, 1), color, a)

    def rect(self, x0, y0, x1, y1, color, a=1.0):
        m = ((self.X >= x0) & (self.X < x1) & (self.Y >= y0) & (self.Y < y1)).astype(float)
        self.blend(m, color, a)

    def poly(self, pts, color, a=1.0):
        pts = np.asarray(pts, float)
        inside = np.zeros((self.h, self.w), bool)
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            cond = ((y0 > self.Y) != (y1 > self.Y))
            with np.errstate(divide="ignore", invalid="ignore"):
                xs = (x1 - x0) * (self.Y - y0) / (y1 - y0 + 1e-9) + x0
            inside ^= cond & (self.X < xs)
        self.blend(inside.astype(float), color, a)

    def stroke(self, pts, r, color, a=1.0):
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            n = max(2, int(np.hypot(x1 - x0, y1 - y0) / max(1, r * 0.5)))
            for t in np.linspace(0, 1, n):
                self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, color, a, soft=1.0)

    def finish(self, grain=0.035):
        # brush/canvas texture: low-frequency colour drift plus canvas weave
        g = rng.normal(0, 1, (self.h // 24 + 3, self.w // 24 + 3))
        ys, xs = np.arange(self.h) / 24, np.arange(self.w) / 24
        y0, x0 = ys.astype(int), xs.astype(int)
        fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)   # smooth bilinear upsample
        lo = (g[y0][:, x0] * (1 - fy) * (1 - fx) + g[y0 + 1][:, x0] * fy * (1 - fx)
              + g[y0][:, x0 + 1] * (1 - fy) * fx + g[y0 + 1][:, x0 + 1] * fy * fx)
        weave = (np.sin(self.X * 1.7) * np.sin(self.Y * 1.7)) * 0.5
        self.img = self.img * (1 + grain * lo[..., None] + 0.02 * weave[..., None])
        self.img += rng.normal(0, 0.012, self.img.shape)
        return np.clip(self.img, 0, 1)


def jitter(c, amt=0.08):
    return np.clip(hexc(c) * (1 + rng.uniform(-amt, amt, 3)), 0, 1)


def village():
    c = Canvas(900, 680, "#2c4a2a")
    foliage = ["#e86f8a", "#f2a541", "#f6d55c", "#7cc36a", "#3e8e4f", "#c0504d", "#f29e9e", "#9fd38b",
               "#ef7d3c", "#5aa469", "#d65db1", "#ffd1a6"]
    for _ in range(1400):  # dense blossoming hillside
        x, y = rng.uniform(0, 900), rng.uniform(0, 560)
        c.disc(x, y, rng.uniform(7, 15), jitter(rng.choice(foliage)), 0.95)
    for row, (y, n) in enumerate([(250, 2), (380, 3), (500, 3)]):
        for k in range(n):
            x = 160 + k * (600 / max(1, n - 1)) + rng.uniform(-30, 30) if n > 1 else 450
            w, h = 130, 90
            c.rect(x - w / 2, y - h / 2, x + w / 2, y + h / 2, jitter("#e9e1cf", 0.04))
            c.poly([(x - w / 2 - 12, y - h / 2), (x, y - h / 2 - 60), (x + w / 2 + 12, y - h / 2)], "#1d1b1a")
            for wx in (-35, 0, 35):
                c.rect(x + wx - 9, y - 18, x + wx + 9, y + 6, "#22201e")
            c.rect(x - 12, y + 10, x + 12, y + h / 2, "#3a2a20")
    c.rect(0, 600, 900, 680, "#151515")
    for _ in range(120):
        c.disc(rng.uniform(0, 900), rng.uniform(560, 610), rng.uniform(8, 14), jitter("#3e8e4f"), 0.9)
    return c.finish()


def landscape():
    c = Canvas(900, 680, "#a9cfe0")
    c.img *= np.linspace(0.92, 1.08, 680)[:, None, None]
    for _ in range(14):
        c.ellipse(rng.uniform(0, 900), rng.uniform(30, 200), rng.uniform(50, 120), rng.uniform(15, 35), "#f4f1ea", 0.7)
    c.poly([(0, 360), (250, 300), (600, 330), (900, 290), (900, 680), (0, 680)], "#6f9c4c")
    c.poly([(0, 470), (400, 430), (900, 460), (900, 680), (0, 680)], "#4f7d3a")
    c.stroke([(470, 520), (480, 400), (470, 300), (500, 240)], 14, "#4a3424")
    c.stroke([(480, 330), (380, 260)], 7, "#4a3424")
    c.stroke([(485, 300), (600, 240)], 7, "#4a3424")
    for _ in range(260):
        a, r = rng.uniform(0, 2 * np.pi), rng.uniform(0, 1) ** 0.5
        c.disc(490 + np.cos(a) * r * 230, 200 + np.sin(a) * r * 95, rng.uniform(10, 20),
               jitter(rng.choice(["#2f6b3a", "#3f8a46", "#5aa04e", "#86b85a"])), 0.9)
    for _ in range(40):
        x = rng.uniform(150, 800)
        c.ellipse(x, rng.uniform(520, 640), rng.uniform(30, 70), rng.uniform(18, 35),
                  jitter(rng.choice(["#9a958c", "#b7b2a8", "#7c776f"])), 0.95)
    return c.finish()


def sketch():
    c = Canvas(560, 700, "#efe7d6")
    base = np.array([280, 340])
    for _ in range(170):
        p = base + rng.normal(0, [70, 120])
        pts = [p]
        ang = rng.uniform(0, 2 * np.pi)
        for _ in range(rng.integers(3, 9)):
            ang += rng.normal(0, 0.5)
            p = p + np.array([np.cos(ang), np.sin(ang)]) * rng.uniform(8, 25)
            pts.append(p)
        c.stroke(pts, rng.uniform(0.8, 2.2), rng.choice(["#2b2420", "#5a4636", "#3a3330"]), rng.uniform(0.3, 0.8))
    for _ in range(18):
        c.ellipse(*(base + rng.normal(0, [60, 100])), rng.uniform(15, 50), rng.uniform(15, 60), "#8a6a4a", 0.12)
    return c.finish(0.02)


def cubist():
    c = Canvas(600, 760, "#f1e6d0")
    seeds = rng.uniform(0, 1, (26, 2)) * [600, 760]
    d = np.stack([np.hypot(c.X - sx, c.Y - sy) for sx, sy in seeds])
    idx = d.argmin(0)
    s = np.sort(d, 0)
    pal = ["#e63946", "#f4a261", "#2a9d8f", "#264653", "#e9c46a", "#8338ec", "#3a86ff", "#ff006e", "#fb5607",
           "#8ac926"]
    cols = np.array([hexc(rng.choice(pal)) for _ in seeds])
    c.img = cols[idx]
    edge = np.clip((s[1] - s[0]) / 4, 0, 1)
    c.img *= (0.15 + 0.85 * edge)[..., None]
    return c.finish()


def seascape():
    c = Canvas(900, 600, "#9fd0e6")
    c.rect(0, 260, 900, 420, "#2f86a6")
    for _ in range(60):
        y = rng.uniform(270, 410)
        c.stroke([(rng.uniform(0, 860), y), (rng.uniform(0, 900), y + rng.uniform(-3, 3))], 2, "#d8eef5", 0.5)
    c.poly([(0, 420), (900, 400), (900, 600), (0, 600)], "#e8cf9a")
    for x in (200, 430, 660):
        c.poly([(x - 60, 380), (x + 60, 380), (x + 40, 400), (x - 40, 400)], jitter("#c0392b"))
        c.poly([(x, 290), (x, 375), (x + 50, 375)], "#fbf7ee")
    for _ in range(3):
        x = rng.uniform(60, 840)
        c.stroke([(x, 600), (x + 15, 460), (x + 5, 330)], 7, "#6b4a2d")
        for a in np.linspace(0, 2 * np.pi, 7)[:-1]:
            c.stroke([(x + 5, 330), (x + 5 + np.cos(a) * 90, 330 + np.sin(a) * 40 + 25)], 6, "#2e7d32")
    return c.finish()


def cane(n=512):
    """Tileable French cane: horizontal, vertical and two diagonal strands; alpha = holes."""
    Y, X = np.mgrid[0:n, 0:n].astype(float) / n
    k = 4  # repeats per tile
    def band(v, width):
        f = (v * k) % 1.0
        return np.clip((width - np.abs(f - 0.5)) * 60, 0, 1)
    h = band(Y, 0.11)
    v = band(X, 0.11)
    d1 = band((X + Y) / 2 + 0.25, 0.08)
    d2 = band((X - Y) / 2 + 0.25, 0.08)
    strand = np.clip(h + v + d1 + d2, 0, 1)
    tone = 0.85 + 0.15 * np.sin(X * k * np.pi * 8) * h + 0.1 * np.sin(Y * k * np.pi * 8) * v
    col = hexc("#d9bd85") * tone[..., None]
    col = col * (0.8 + 0.2 * np.maximum.reduce([h, v, d1, d2]))[..., None]
    return np.dstack([np.clip(col, 0, 1), strand])


for name, fn in [("village", village), ("landscape", landscape), ("sketch", sketch), ("cubist", cubist),
                 ("seascape", seascape), ("cane", cane)]:
    png(OUT / f"{name}.png", fn())
    print("wrote", name)
