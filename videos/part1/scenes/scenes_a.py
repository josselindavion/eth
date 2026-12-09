"""Part 1 – vector scenes: title, specimen geometries, notch code, end card."""
import math
import os
import sys

import cairo
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'cutting-sheets', 'scripts'))
from engine import (BLUE, FPS, GREY, H, RED, W, Frame, clamp, corner_tag, ease, ease_io, ease_out, es, label,  # noqa
                    logo, ramp, rgb, text)
import notchcode as nc  # noqa: E402

ASSETS = os.path.join(HERE, '..', 'assets')
LOGO = cv2.imread(os.path.join(ASSETS, 'eth_logo.png'))
TYPES = ['UT40', 'NT20', 'NT06', 'CHD48', 'SHMD']
NAMES = {'UT40': ('UT40', 'Uniaxial tension'), 'NT20': ('NT20', 'Notched, R 20 mm'),
         'NT06': ('NT06', 'Notched, R 6.67 mm'), 'CHD48': ('CHD48', 'Central hole, Ø 4.8 mm'),
         'SHMD': ('SH', 'Shear')}


def shapes():
    sh = es.load_sheet()
    return {t: es.canonical([x for x in sh if x['alias'] == t][0]) for t in TYPES}


def poly_path(ctx, poly, sx, ox, oy):
    """Path of a shapely polygon at scale sx (px/mm), centre (ox, oy), y up."""
    n = 0.0
    for ring in [poly.exterior] + list(poly.interiors):
        pts = [(ox + sx * x, oy - sx * y) for x, y in ring.coords]
        ctx.move_to(*pts[0])
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            ctx.line_to(x1, y1)
            n += math.hypot(x1 - x0, y1 - y0)
        ctx.close_path()
    return n


def draw_specimen(ctx, poly, sx, ox, oy, stroke_t=1.0, fill_a=1.0, lw=3.0, fill=es.BLUE_LIGHT, col=BLUE):
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    if fill_a > 0:
        poly_path(ctx, poly, sx, ox, oy)
        ctx.set_source_rgba(*rgb(fill, fill_a))
        ctx.fill()
    if stroke_t > 0:
        L = poly_path(ctx, poly, sx, ox, oy)
        ctx.set_source_rgba(*rgb(col))
        ctx.set_line_width(lw)
        if stroke_t < 1:
            ctx.set_dash([L * stroke_t, L])
        ctx.stroke()
        ctx.set_dash([])


# ------------------------------------------------------------------ S0 title
def title(dur=3.4):
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        logo(f, LOGO, 60, 30, 130)
        a1, a2, a3 = ease_out(ramp(t, 0.2, 0.9)), ease_out(ramp(t, 0.45, 1.2)), ease_out(ramp(t, 0.75, 1.5))
        label(c, 'PART 1', 96 - 30 * (1 - a1), 390, 28, alpha=a1)
        text(c, 'Specimen manufacturing', 96 - 30 * (1 - a2), 545, 100, True, alpha=a2)
        text(c, 'From the geometry to a clean cut edge', 96 - 30 * (1 - a3), 615, 38, color=es.MUTED, alpha=a3)
        c.set_source_rgba(*rgb(BLUE, a3))
        c.rectangle(96, 665, 140 * a3, 9)
        c.fill()
        text(c, 'Mohr Lab · ETH Zurich', 96, H - 64, 22, color=es.MUTED, alpha=a3)
        yield f


# ------------------------------------------------------------------ S1 geometries
GEO_S = 5.4                                        # px per mm


def geo_layout():
    xs = np.linspace(260, W - 260, len(TYPES))
    return {t: (x, 600) for t, x in zip(TYPES, xs)}


def geometries(dur=8.0):
    shp = shapes()
    lay = geo_layout()
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        a0 = ease_out(ramp(t, 0.0, 0.5))
        corner_tag(c, 'SPECIMEN GEOMETRIES', a0)
        text(c, 'Five geometries, one grip: the “Christmas-tree” head', 96, 190, 44, True, alpha=ease_out(ramp(t, 0.3, 1.0)))
        for k, ty in enumerate(TYPES):
            t0 = 0.6 + 0.35 * k
            st = ease_io(ramp(t, t0, t0 + 1.6))
            fa = ease(ramp(t, t0 + 1.2, t0 + 2.0))
            x, y = lay[ty]
            draw_specimen(c, shp[ty], GEO_S, x, y, st, fa)
            ta = ease_out(ramp(t, t0 + 1.4, t0 + 2.1))
            name, desc = NAMES[ty]
            yb = y + 0.5 * 106 * GEO_S + 70
            text(c, name, x, yb + 10 * (1 - ta), 34, True, alpha=ta, anchor='c')
            text(c, desc, x, yb + 44 + 10 * (1 - ta), 23, color=es.MUTED, alpha=ta, anchor='c')
        yield f


# ------------------------------------------------------------------ S2 notch code
def notch_code(dur=13.0, a_digit=3, index=5):
    shp = shapes()
    lay = geo_layout()
    els = nc.elements(a_digit, index)
    k = 46.0                                         # px per mm for the schematic edge
    L = sum(w for _, w in els) + 3.0                 # 9 elements + implicit land
    X0 = 990                                         # left of the schematic
    Y0 = 500                                         # top edge of the head (screen)
    depth = nc.DEPTH * k
    ut = shp['UT40']
    big = 6.3
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        corner_tag(c, 'NOTCH CODE')
        # UT40 moves from its line-up place to the left, larger; the others fade out
        m = ease_io(ramp(t, 0.2, 1.6))
        fo = 1 - ease(ramp(t, 0.0, 0.6))
        for ty in TYPES[1:]:
            if fo > 0:
                x, y = lay[ty]
                draw_specimen(c, shp[ty], GEO_S, x, y, 1.0, fo)
        x0, y0 = lay['UT40']
        sx = GEO_S + (big - GEO_S) * m
        ox, oy = x0 + (330 - x0) * m, y0 + (660 - y0) * m
        draw_specimen(c, ut, sx, ox, oy)
        # call-out from the head to the schematic
        ca = ease(ramp(t, 1.5, 2.2))
        if ca > 0:
            hx, hy = ox, oy - sx * ut.bounds[3] + 18
            c.set_source_rgba(*rgb(BLUE, ca))
            c.set_line_width(2.5)
            c.rectangle(hx - 95, hy - 30, 190, 80)
            c.stroke()
            c.move_to(hx + 95, hy - 30)
            c.line_to(X0 - 40, Y0 - 140)
            c.move_to(hx + 95, hy + 50)
            c.line_to(X0 - 40, Y0 + depth + 260)
            c.set_line_width(1.5)
            c.stroke()
        # schematic edge, drawn with the real code rule (notchcode.py), index 5, angle digit 3
        sa = ease(ramp(t, 1.9, 2.6))
        if sa > 0:
            c.set_source_rgba(*rgb('#F2F2F2', sa))
            c.rectangle(X0 - 40, Y0 - 140, L * k + 80, depth + 400)
            c.fill()
            # metal body with notches
            c.set_source_rgba(*rgb(es.BLUE_LIGHT, sa))
            x = X0
            c.move_to(X0 - 20, Y0 + depth + 150)
            c.line_to(X0 - 20, Y0)
            for kind, w in els:
                if kind == 'E':
                    c.line_to(x, Y0)
                    c.line_to(x, Y0 + depth)
                    c.line_to(x + w * k, Y0 + depth)
                    c.line_to(x + w * k, Y0)
                x += w * k
            c.line_to(X0 + L * k + 20, Y0)
            c.line_to(X0 + L * k + 20, Y0 + depth + 150)
            c.close_path()
            c.fill_preserve()
            c.set_source_rgba(*rgb(BLUE, sa))
            c.set_line_width(3)
            c.stroke()
        # step 1: notches -> index (red), step 2: lands -> angle (blue)
        s1, s2 = ramp(t, 3.0, 6.2), ramp(t, 7.0, 10.2)
        x = X0
        ne = nl = 0
        for kind, w in els:
            wide = w > 1.5
            if kind == 'E':
                ne += 1
                a = ease(clamp((s1 - 0.12 * (ne - 1)) / 0.3))
                if a > 0:
                    if wide:
                        c.set_source_rgba(*rgb(RED, a))
                        c.rectangle(x + 2, Y0 + 2, w * k - 4, depth - 4)
                        c.fill()
                    text(c, 'E%d' % ne, x + w * k / 2, Y0 - 22, 26, True, RED if wide else '#000000', a, 'c')
                    text(c, str(nc.WEIGHTS[ne - 1]), x + w * k / 2, Y0 - 62, 24, False, es.MUTED, a, 'c')
            else:
                nl += 1
                a = ease(clamp((s2 - 0.12 * (nl - 1)) / 0.3))
                if a > 0:
                    if wide:
                        c.set_source_rgba(*rgb(BLUE, a))
                        c.rectangle(x + 2, Y0 + 2, w * k - 4, depth - 4)
                        c.fill()
                    text(c, 'P%d' % nl, x + w * k / 2, Y0 + depth + 40, 26, True, BLUE if wide else '#000000', a, 'c')
                    text(c, str(nc.WEIGHTS[nl - 1]), x + w * k / 2, Y0 + depth + 78, 24, False, es.MUTED, a, 'c')
            x += w * k
        a = ease(clamp((s2 - 0.48) / 0.3))
        if a > 0:                                    # implicit 5th land: the head edge
            text(c, 'P5', x + 1.5 * k, Y0 + depth + 40, 26, True, '#000000', a, 'c')
            text(c, '0', x + 1.5 * k, Y0 + depth + 78, 24, False, es.MUTED, a, 'c')
        # rule and results
        ra = ease_out(ramp(t, 2.4, 3.0))
        text(c, 'Two digits in the edge of the head: narrow 1 mm, wide 2 mm', 96, 190, 40, True, alpha=ra)
        text(c, 'Each digit: 2 wide elements out of 5, weights 1 · 2 · 4 · 7 · 0', 96, 240, 30,
             color=es.MUTED, alpha=ra)
        r1 = ease_out(ramp(t, 5.4, 6.2))
        yb = Y0 + depth + 190
        if r1 > 0:
            label(c, 'Notches → index', X0 - 40, yb - 10, 24, alpha=r1, fill=RED)
            text(c, '1 + 4 = 5  →  medium rate, 2nd specimen', X0 + 235, yb + 26, 27, True, alpha=r1)
        r2 = ease_out(ramp(t, 9.4, 10.2))
        if r2 > 0:
            label(c, 'Lands → angle', X0 - 40, yb + 60, 24, alpha=r2)
            text(c, '1 + 2 = 3  →  3 × 15° = 45° to rolling', X0 + 235, yb + 96, 27, True, alpha=r2)
        yield f


# ------------------------------------------------------------------ end card
def end_card(dur=3.5):
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        a = ease_out(ramp(t, 0.1, 0.9))
        h = 150
        wlog = int(LOGO.shape[1] * h / LOGO.shape[0])
        logo(f, LOGO, (W - wlog) // 2, 380, h, a)
        text(f.ctx, 'Mohr Lab · ETH Zurich', W / 2, 640, 34, alpha=ease_out(ramp(t, 0.5, 1.3)), anchor='c',
             color=es.MUTED)
        yield f
