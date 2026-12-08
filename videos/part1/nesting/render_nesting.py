"""Nesting animation (Part 1): a blank sheet filled specimen by specimen, plain sheet and sheet with obstacles.

Run: python3 render_nesting.py [plain|obstacles]   ->  videos/part1/out/nesting_<variant>.mp4 (1920x1080, 25 fps)
"""
import math
import random
import os
import shutil
import subprocess
import sys

import cairo
from shapely.geometry import Point, Polygon, box

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'lib'))
sys.path.insert(0, HERE)
import eth_style as es  # noqa: E402
import placer as pl     # noqa: E402

OUT = os.path.join(HERE, '..', 'out')
SW, SH = 420.0, 330.0                     # sheet (mm)
S = 2.55                                   # px per mm
OX, OY = 90, 100                          # sheet top-left on screen (px)
TYPES = ['UT40', 'NT20', 'NT06', 'CHD48', 'SHMD', 'MNAK_RECT_HOLE']


def hexrgb(h, a=1.0):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


BLUE, RED, GREY = es.ETH['blue'], es.ETH['red'], es.ETH['grey']


def obstacles():
    blob = Polygon([(190 + 40 * math.cos(t) * (1 + 0.18 * math.sin(3 * t)), 190 + 30 * math.sin(t) *
                     (1 + 0.15 * math.cos(2 * t))) for t in [k * math.pi / 30 for k in range(60)]])
    return [('Clamping zone', box(0, SH - 32, 120, SH)), ('Clamping zone', box(SW - 120, SH - 32, SW, SH)),
            ('Defect', blob), ('Already cut', box(285, 0, SW, 105)), ('Hole', Point(80, 120).buffer(22))]


def solve(variant):
    sh = es.load_sheet()
    lib = {t: es.canonical([x for x in sh if x['alias'] == t][0]) for t in TYPES}
    obs = obstacles() if variant == 'obstacles' else []
    base = ['UT40', 'NT20', 'NT06', 'CHD48', 'SHMD', 'UT40', 'SHMD']
    best = None
    for seed in range(12):                              # a few orders, keep the fullest sheet
        rng = random.Random(seed)
        mix = base * 10
        rng.shuffle(mix)
        order = ['MNAK_RECT_HOLE'] * 2 + mix + ['SHMD', 'NT06', 'CHD48'] * 6
        P = pl.RasterPlacer(SW, SH, obstacles=[g for _, g in obs], seed=seed)
        res = []
        for k in order:                                 # horizontal first (like the real layouts), then any angle
            r = P.place(lib[k], rots=(0, 180) if k == 'MNAK_RECT_HOLE' else (90, 270)) or P.place(lib[k])
            if r:
                res.append((k, r))
        area = sum(lib[k].area for k, _ in res)
        if best is None or area > best[0]:
            best = (area, res)
    res = best[1]
    return lib, res, obs


# ---------------------------------------------------------------- drawing
def to_screen(x, y):
    return OX + x * S, OY + (SH - y) * S


def path_poly(ctx, poly):
    for ring in [poly.exterior] + list(poly.interiors):
        pts = [to_screen(x, y) for x, y in ring.coords]
        ctx.move_to(*pts[0])
        for p in pts[1:]:
            ctx.line_to(*p)
        ctx.close_path()


def fill_poly(ctx, poly, rgba, stroke=None, lw=1.5, dash=None):
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    path_poly(ctx, poly)
    ctx.set_source_rgba(*rgba)
    if stroke:
        ctx.fill_preserve()
        ctx.set_source_rgba(*stroke)
        ctx.set_line_width(lw)
        ctx.set_dash(dash or [])
        ctx.stroke()
        ctx.set_dash([])
    else:
        ctx.fill()


def text(ctx, s, x, y, size, bold=False, rgb=(0, 0, 0)):
    ctx.select_font_face('Liberation Sans', cairo.FONT_SLANT_NORMAL,
                         cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL)
    ctx.set_font_size(size)
    ctx.set_source_rgb(*rgb)
    ctx.move_to(x, y)
    ctx.show_text(s)
    return ctx.text_extents(s)


def label(ctx, s, x, y, size=26):
    ctx.select_font_face('Liberation Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
    ctx.set_font_size(size)
    e = ctx.text_extents(s)
    ctx.set_source_rgba(*hexrgb(BLUE))
    ctx.rectangle(x, y, e.x_advance + 36, size + 22)
    ctx.fill()
    text(ctx, s, x + 18, y + size + 5, size, True, (1, 1, 1))


def hatch(ctx, poly):
    ctx.save()
    path_poly(ctx, poly)
    ctx.clip()
    ctx.set_source_rgba(*hexrgb('#E6E6E6'))
    ctx.paint()
    ctx.set_source_rgba(*hexrgb(GREY, 0.8))
    ctx.set_line_width(1.6)
    x0, y0, x1, y1 = poly.bounds
    a, b = to_screen(x0, y1), to_screen(x1, y0)
    for k in range(int(a[0] - (b[1] - a[1])) - 20, int(b[0]) + 20, 14):
        ctx.move_to(k, b[1])
        ctx.line_to(k + (b[1] - a[1]), a[1])
    ctx.stroke()
    ctx.restore()
    fill_poly(ctx, poly, (0, 0, 0, 0), hexrgb(GREY), 2)


class Frame:
    def __init__(self, variant, lib, obs, n_total):
        self.variant, self.lib, self.obs, self.n_total = variant, lib, obs, n_total
        self.placed, self.tested, self.area = [], 0, 0.0

    def draw(self, path, ghosts=(), moving=None, flash=None):
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, es.W, es.H)
        ctx = cairo.Context(surf)
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        # sheet
        ctx.set_source_rgba(*hexrgb('#F2F2F2'))
        ctx.rectangle(OX, OY, SW * S, SH * S)
        ctx.fill()
        ctx.set_source_rgba(*hexrgb('#000000'))
        ctx.set_line_width(2)
        ctx.rectangle(OX, OY, SW * S, SH * S)
        ctx.stroke()
        for name, g in self.obs:
            hatch(ctx, g)
        for poly in self.placed:
            fill_poly(ctx, poly, hexrgb(BLUE))
        for poly, ok in ghosts:
            if ok:
                fill_poly(ctx, poly, hexrgb(BLUE, 0.10), hexrgb(BLUE, 0.9), 1.6, [6, 4])
            else:
                fill_poly(ctx, poly, hexrgb(RED, 0.12), hexrgb(RED, 0.95), 1.6)
        if moving is not None:
            fill_poly(ctx, moving, hexrgb(BLUE, 0.75), hexrgb(BLUE), 2)
        if flash is not None:
            fill_poly(ctx, flash[0], hexrgb('#FFFFFF', 0.55 * flash[1]))
        for name, g in self.obs:                            # obstacle names on top
            c = g.centroid
            x, y = to_screen(c.x, c.y)
            ctx.select_font_face('Liberation Sans', cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            ctx.set_font_size(19)
            e = ctx.text_extents(name)
            ctx.set_source_rgba(1, 1, 1, 0.9)
            ctx.rectangle(x - e.width / 2 - 8, y - 15, e.width + 16, 28)
            ctx.fill()
            text(ctx, name, x - e.width / 2, y + 6, 19, True, hexrgb(GREY)[:3])
        # right panel
        px = OX + SW * S + 80
        label(ctx, 'AUTOMATIC NESTING', px, 118)
        text(ctx, 'Filling a sheet', px, 250, 54, True)
        text(ctx, 'Plain sheet' if self.variant == 'plain' else 'Sheet with obstacles', px, 300, 32,
             False, hexrgb(es.MUTED)[:3])
        stats = [('Specimens placed', '%d' % len(self.placed)),
                 ('Positions tested', '{:,}'.format(self.tested).replace(',', "'")),
                 ('Material used', '%d %%' % round(100 * self.area / (SW * SH)))]
        for i, (k, v) in enumerate(stats):
            y = 430 + i * 150
            text(ctx, v, px, y, 72, True, hexrgb(BLUE)[:3])
            text(ctx, k, px, y + 40, 26, False, (0, 0, 0))
        # legend
        ly = 900
        fill_poly_screen(ctx, px, ly, hexrgb(RED, 0.12), hexrgb(RED))
        text(ctx, 'collision: rejected', px + 46, ly + 20, 22)
        fill_poly_screen(ctx, px + 300, ly, hexrgb(BLUE, 0.10), hexrgb(BLUE), [6, 4])
        text(ctx, 'free position', px + 346, ly + 20, 22)
        text(ctx, 'Illustration of the nesting principle · real layouts: Sparrow + PackingSolver', OX,
             es.H - 40, 20, False, hexrgb(es.MUTED)[:3])
        surf.write_to_png(path)


def fill_poly_screen(ctx, x, y, rgba, stroke, dash=None):
    ctx.rectangle(x, y, 32, 26)
    ctx.set_source_rgba(*rgba)
    ctx.fill_preserve()
    ctx.set_source_rgba(*stroke)
    ctx.set_line_width(1.8)
    ctx.set_dash(dash or [])
    ctx.stroke()
    ctx.set_dash([])


def ease(t):
    return 1 - (1 - t) ** 3


def along(path, t):
    """Point at fraction t of the polyline path."""
    if len(path) == 1:
        return path[0]
    d = [0.0]
    for (a, b), (c, e) in zip(path, path[1:]):
        d.append(d[-1] + math.hypot(c - a, e - b))
    L = d[-1] * t
    for i in range(1, len(d)):
        if d[i] >= L:
            f = 0 if d[i] == d[i - 1] else (L - d[i - 1]) / (d[i] - d[i - 1])
            return (path[i - 1][0] + f * (path[i][0] - path[i - 1][0]),
                    path[i - 1][1] + f * (path[i][1] - path[i - 1][1]))
    return path[-1]


def main(variant):
    lib, res, obs = solve(variant)
    tmp = os.path.join(HERE, '_frames_' + variant)
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    F = Frame(variant, lib, obs, len(res))
    n = [0]

    def emit(**kw):
        F.draw(os.path.join(tmp, '%05d.png' % n[0]), **kw)
        n[0] += 1

    for _ in range(25):                                   # 1 s of empty sheet
        emit()
    for i, (k, r) in enumerate(res):
        poly = lib[k]
        tries = r['tries']
        ghost = lambda t: (pl.posed(poly, t[0], t[1], t[2]), t[3])  # noqa: E731
        if i < 4:                                          # slow: one try at a time
            shown = tries[max(0, r['kbest'] - 9):r['kbest'] + 1]
            step = r['evaluated'] // len(shown)
            for t in shown:
                F.tested += step
                for _ in range(3):
                    emit(ghosts=[ghost(t)])
            F.tested += r['evaluated'] - step * len(shown)
            nslide, nflash = 16, 5
        elif i < 12:                                       # medium: batches of 4
            shown = tries[-12:]
            nb = len(range(0, len(shown), 4))
            for b in range(0, len(shown), 4):
                F.tested += r['evaluated'] // nb
                for _ in range(2):
                    emit(ghosts=[ghost(t) for t in shown[b:b + 4]])
            nslide, nflash = 6, 2
        else:                                              # fast: all tries flash at once
            F.tested += r['evaluated']
            emit(ghosts=[ghost(t) for t in tries[-16:]])
            nslide, nflash = 2, 0
        rot = r['rot']
        for f in range(1, nslide + 1):
            x, y = along(r['path'], ease(f / nslide))
            emit(moving=pl.posed(poly, rot, x, y))
        final = pl.posed(poly, rot, r['x'], r['y'])
        F.placed.append(final)
        F.area += poly.area
        for f in range(nflash):
            emit(flash=(final, 1 - f / max(1, nflash)))
    for _ in range(75):                                   # 3 s hold on the full sheet
        emit()
    os.makedirs(OUT, exist_ok=True)
    mp4 = os.path.join(OUT, 'nesting_%s.mp4' % variant)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(es.FPS), '-i', os.path.join(tmp, '%05d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '17', '-preset', 'slow', mp4], check=True)
    shutil.copy(os.path.join(tmp, '%05d.png' % (n[0] - 1)), os.path.join(OUT, 'nesting_%s_last.png' % variant))
    shutil.copy(os.path.join(tmp, '%05d.png' % 60), os.path.join(OUT, 'nesting_%s_early.png' % variant))
    shutil.rmtree(tmp)
    print(mp4, n[0], 'frames', len(res), 'specimens', round(100 * F.area / (SW * SH)), '%')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'plain')
