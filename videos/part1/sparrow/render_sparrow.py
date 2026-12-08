"""Part 1 – Sparrow animation from a REAL Sparrow run (no text, no counters).

Sparrow (KU Leuven, MIT) packs the specimens in a strip and shortens it step by step: at each step specimens
overlap (red), then Sparrow moves them until all overlaps are gone (overlap minimisation, guided local search),
then shortens again; a compression phase ends the run. A patched exporter (sparrow/src/util/svg_exporter.rs: also
save the "improving" infeasible states) writes every intermediate solution as SVG; this script reads them and
renders a smooth 1920x1080 / 25 fps video with the true specimen outlines.

Run:  sparrow -i eth_sheet.json -e 60 -c 30 -s 7   (writes output/sols_eth_sheet/*.svg)
      python3 render_sparrow.py                     -> ../out/sparrow_v2.mp4
"""
import glob
import json
import math
import os
import re
import shutil
import subprocess
import sys

import cairo
import numpy as np
from scipy.optimize import linear_sum_assignment
from shapely import affinity
from shapely.geometry import Polygon
from shapely.strtree import STRtree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'lib'))
import eth_style as es  # noqa: E402

NAME = sys.argv[1] if len(sys.argv) > 1 else 'eth_sheet'
SOLS = os.path.join(HERE, 'output', 'sols_' + NAME)
OUT = os.path.join(HERE, '..', 'out')
META = json.load(open(os.path.join(HERE, NAME + '_meta.json')))       # written by make_instance.py
STRIP_H = 318.0
S = 2.75                                   # px per mm
CY = es.H / 2


def hexrgb(h, a=1.0):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)) + (a,)


def parse_path(d):
    nums = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?(?:e-?\d+)?', d)]
    return Polygon(list(zip(nums[0::2], nums[1::2])))


def load_snapshots():
    files = sorted(glob.glob(os.path.join(SOLS, '*.svg')), key=lambda f: int(os.path.basename(f).split('_')[0]))
    defs, snaps = {}, []
    for f in files:
        txt = open(f).read()
        if not defs:
            for m in re.finditer(r'<g id="item_0_(\d+)">\s*<path d="([^"]+)"', txt):
                defs[int(m.group(1))] = parse_path(m.group(2))
        width = float(re.search(r'L([\d.]+),0 L', txt).group(1))
        uses = [(int(a), float(x), float(y), float(r)) for a, x, y, r in
                re.findall(r'<use href="#item_0_(\d+)" transform="translate\(([-\d.e]+) ([-\d.e]+)\), rotate\(([-\d.e]+)\)"', txt)]
        snaps.append((width, uses, os.path.basename(f).split('_')[-1][:-4]))
    return defs, snaps


def item_shapes(defs):
    """Drawn outline of each item id, in the frame of Sparrow's item shape (offset from the buffered input)."""
    sh = es.load_sheet()
    out = {}
    for i, m in enumerate(META):
        p = affinity.rotate(es.canonical([x for x in sh if x['alias'] == m['type']][0]), m['pre_rot'], origin=(0, 0))
        b = p.buffer(1.5, join_style=2).simplify(0.2)
        d = defs[i]
        dx, dy = d.centroid.x - b.centroid.x, d.centroid.y - b.centroid.y
        out[i] = affinity.translate(p, dx, dy)
    return out


def match(prev, cur):
    """Reorder cur so that each item follows the same specimen as in prev (per item id, nearest positions)."""
    res = []
    for iid in sorted(set(u[0] for u in cur)):
        a = [u for u in prev if u[0] == iid]
        b = [u for u in cur if u[0] == iid]
        C = np.array([[math.hypot(p[1] - q[1], p[2] - q[2]) for q in b] for p in a])
        r, c = linear_sum_assignment(C)
        res += [b[j] for j in c]
    return res


def posed(shape, x, y, r):
    return affinity.translate(affinity.rotate(shape, r, origin=(0, 0)), x, y)


def lerp_angle(a, b, t):
    """Turns of 90 deg are animated; a 180 deg flip (same footprint) is done at mid-move, without sweeping."""
    d = (b - a + 180) % 360 - 180
    if abs(abs(d) - 180) < 1:
        return a if t < 0.5 else b
    return a + d * t


def ease(t):
    return t * t * (3 - 2 * t)


def main():
    defs, snaps = load_snapshots()
    shapes = item_shapes(defs)
    # follow each specimen through the snapshots
    seq = [sorted(snaps[0][1])]
    for w, uses, kind in snaps[1:]:
        seq.append(match(seq[-1], uses))
    widths = [s[0] for s in snaps]
    # timeline: build-up (pieces drop in), then one segment per snapshot with variable duration
    keys = []                                             # (frames, index): about 30 s in total
    prev = 0
    for k in range(1, len(snaps)):
        if k < 40:
            keys.append((3, k, prev))
        elif k < 250:
            keys.append((1, k, prev))
        elif k % 2 == 0 or k == len(snaps) - 1:
            keys.append((1, k, prev))
        else:
            continue
        prev = k
    tmp = os.path.join(HERE, '_frames_' + NAME)
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    n = [0]
    W0, Wf = widths[0], widths[-1]

    def frame(poses, width, alpha=None):
        surf = cairo.ImageSurface(cairo.FORMAT_RGB24, es.W, es.H)
        ctx = cairo.Context(surf)
        ctx.set_source_rgb(1, 1, 1)
        ctx.paint()
        ox = es.W / 2 - W0 * S / 2                       # left edge fixed: the strip shrinks inside the
        oy = CY - STRIP_H * S / 2                         # greyed frame of the first (classic) layout
        tx = lambda x, y: (ox + x * S, oy + (STRIP_H - y) * S)   # noqa: E731
        # greyed frame: size of the sheet with the first, classic placement
        ctx.set_source_rgba(*hexrgb('#F7F7F7'))
        ctx.rectangle(ox, oy, W0 * S, STRIP_H * S)
        ctx.fill()
        ctx.save()
        ctx.rectangle(ox + width * S, oy, (W0 - width) * S, STRIP_H * S)
        ctx.clip()
        ctx.set_source_rgba(*hexrgb('#BDBDBD'))
        ctx.set_line_width(1.2)
        for k in range(int(ox - STRIP_H * S), int(ox + W0 * S) + 20, 16):
            ctx.move_to(k, oy + STRIP_H * S)
            ctx.line_to(k + STRIP_H * S, oy)
        ctx.stroke()
        ctx.restore()
        ctx.set_source_rgba(*hexrgb('#9E9E9E'))
        ctx.set_line_width(2)
        ctx.set_dash([10, 7])
        ctx.rectangle(ox, oy, W0 * S, STRIP_H * S)
        ctx.stroke()
        ctx.set_dash([])
        ctx.set_source_rgba(*hexrgb('#EFEFEF'))
        ctx.rectangle(ox, oy, width * S, STRIP_H * S)
        ctx.fill()
        polys = [posed(shapes[i], x, y, r) for i, x, y, r in poses]
        # collisions: specimens that overlap another one are drawn red, the overlap itself darker
        tree = STRtree(polys)
        hit, inters = set(), []
        for k, p in enumerate(polys):
            for j in tree.query(p):
                if j <= k:
                    continue
                inter = p.intersection(polys[j])
                if not inter.is_empty and inter.area > 0.3:
                    hit.update((k, j))
                    inters += [g for g in getattr(inter, 'geoms', [inter]) if g.geom_type == 'Polygon']

        def draw(poly, rgba):
            for ring in [poly.exterior] + list(poly.interiors):
                pts = [tx(*c) for c in ring.coords]
                ctx.move_to(*pts[0])
                for q in pts[1:]:
                    ctx.line_to(*q)
                ctx.close_path()
            ctx.set_source_rgba(*rgba)
            ctx.fill()

        ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        for k, p in enumerate(polys):
            a = 1.0 if alpha is None else alpha[k]
            if a > 0:
                draw(p, hexrgb(es.ETH['red'] if k in hit else es.ETH['blue'], a))
        for g in inters:
            draw(g, hexrgb('#6E1F1A'))
        # strip border on top
        ctx.set_source_rgb(0, 0, 0)
        ctx.set_line_width(2.5)
        ctx.rectangle(ox, oy, width * S, STRIP_H * S)
        ctx.stroke()
        surf.write_to_png(os.path.join(tmp, '%05d.png' % n[0]))
        n[0] += 1

    # 1) empty strip, then the specimens appear one by one (first, constructed solution)
    first = seq[0]
    for _ in range(15):
        frame(first, W0, [0] * len(first))
    order = sorted(range(len(first)), key=lambda k: first[k][1])
    for f in range(len(first) * 2 + 10):
        al = [0.0] * len(first)
        for rank, k in enumerate(order):
            al[k] = min(1.0, max(0.0, (f - rank * 2) / 6))
        frame(first, W0, al)
    for _ in range(12):
        frame(first, W0)
    # 2) Sparrow's search, as ~24 steps: the strip end moves in, the specimens beyond it are pushed inside
    #    (red overlaps), then they move through Sparrow's real intermediate states until no overlap is left
    feas = [k for k in range(len(snaps)) if snaps[k][2] in ('f', 'cmpr', 'final')]
    targets = np.linspace(widths[0], widths[-1], 13)[1:]
    steps, last = [], 0
    for wt in targets:
        k = next((k for k in feas if k > last and widths[k] <= wt + 1e-6), None)
        if k is not None:
            steps.append((last, k))
            last = k
    if last != len(snaps) - 1:
        steps.append((last, len(snaps) - 1))

    rng = np.random.default_rng(4)

    def pushed(poses, w_old, w_new):
        """Sparrow's shrink move (Separator::change_strip_width): every item whose centroid lies right of a random
        split position is shifted left by the width change; overlaps appear along the split."""
        split = rng.uniform(0.3, 0.7) * w_old
        out = []
        for i, x, y, r in poses:
            c = posed(shapes[i], x, y, r).centroid.x
            out.append((i, x - (w_old - w_new) if c > split else x, y, r))
        return out

    def move(a, b, wa, wb, nf):
        for f in range(1, nf + 1):
            t = ease(f / nf)
            poses = [(pa[0], pa[1] + (pb[1] - pa[1]) * t, pa[2] + (pb[2] - pa[2]) * t, lerp_angle(pa[3], pb[3], t))
                     for pa, pb in zip(a, b)]
            frame(poses, wa + (wb - wa) * t)

    for si, (k0, k1) in enumerate(steps):
        slow = si < 3
        w0, w1 = widths[k0], widths[k1]
        start = seq[k0]
        push = pushed(start, w0, w1)
        move(start, push, w0, w1, 14 if slow else 9)                 # the strip end moves in
        for _ in range(12 if slow else 6):                             # overlaps visible
            frame(push, w1)
        way = [push] + [seq[k] for k in range(k0 + 1, k1 + 1)]       # real separation states
        if len(way) > 7:
            idx = np.linspace(0, len(way) - 1, 7).round().astype(int)
            way = [way[i] for i in idx]
        nf = max(3, (36 if slow else 22) // (len(way) - 1))
        for a, b in zip(way, way[1:]):
            move(a, b, w1, w1, nf)
        for _ in range(10 if slow else 5):
            frame(seq[k1], w1)
    # 3) hold on the final layout
    for _ in range(75):
        frame(seq[-1], Wf)
    os.makedirs(OUT, exist_ok=True)
    mp4 = os.path.join(OUT, 'sparrow_%s.mp4' % NAME)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(es.FPS), '-i', os.path.join(tmp, '%05d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '16', '-preset', 'slow', mp4], check=True)
    for k in (100, 400, n[0] - 1):
        shutil.copy(os.path.join(tmp, '%05d.png' % min(k, n[0] - 1)), os.path.join(OUT, 'sparrow_%s_%05d.png' % (NAME, k)))
    shutil.rmtree(tmp)
    print(mp4, n[0], 'frames', round(n[0] / es.FPS, 1), 's', 'width', W0, '->', Wf)


if __name__ == '__main__':
    main()
