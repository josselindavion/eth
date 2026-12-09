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
         'SHMD': ('SH', 'Shear, slots by wire EDM')}


def shapes():
    """Real outlines from the cutting DXF; the shear specimen with its wire-EDM slots (sh_slots.py)."""
    import pickle
    sh = es.load_sheet()
    d = {t: es.canonical([x for x in sh if x['alias'] == t][0]) for t in TYPES}
    p = os.path.join(HERE, '..', 'work', 'sh_slots.pkl')
    if os.path.exists(p):
        d['SHMD'] = pickle.load(open(p, 'rb'))
    return d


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
def decode_head(poly):
    """Read the notch code of a real specimen outline (code on top): returns the element list
    [(kind, x0, x1)] from left to right, the top and bottom y of the notches, and the two digits."""
    from shapely.geometry import Point
    pts = np.array(poly.exterior.coords)
    top = pts[:, 1].max()
    bot = top - nc.DEPTH
    near = pts[(np.abs(pts[:, 1] - top) < 0.05) | (np.abs(pts[:, 1] - bot) < 0.05)]
    xs = np.unique(np.round(near[:, 0], 1))
    # vertical edges of the code: x where both the top and the bottom level exist
    xv = [x for x in xs if np.any(np.isclose(near[:, 0], x, atol=0.02) & np.isclose(near[:, 1], top, atol=0.05))
          and np.any(np.isclose(near[:, 0], x, atol=0.02) & np.isclose(near[:, 1], bot, atol=0.05))]
    els = []
    for x0, x1 in zip(xv, xv[1:]):
        inside = poly.contains(Point((x0 + x1) / 2, top - 0.2))
        els.append(('P' if inside else 'E', x0, x1))
    while els and els[0][0] == 'P':                  # the code starts and ends with a notch
        els.pop(0)
    while els and els[-1][0] == 'P':
        els.pop()
    w = lambda kind: tuple(round(e[2] - e[1]) for e in els if e[0] == kind)  # noqa: E731
    en, ln = w('E'), w('P') + (1,)
    if sum(1 for v in ln if v >= 2) < 2:              # implicit 5th land is wide when only one land is wide
        ln = ln[:4] + (2,)
    digit = lambda ws: sum(nc.WEIGHTS[i] for i, v in enumerate(ws) if v >= 2) % 11  # noqa: E731
    return els, top, bot, digit(en), digit(ln), en, ln


def notch_code(dur=13.0):
    shp = shapes()
    lay = geo_layout()
    ut = shp['UT40']
    els, ytop, ybot, index, adig, en, ln = decode_head(ut)
    big = 6.3
    k = 46.0                                         # px per mm in the magnified head
    PX0, PX1, PY0, PY1 = 860, 1840, 300, 880          # magnified panel (screen)
    cx_mm = 0.5 * (ut.bounds[0] + ut.bounds[2])
    hx = lambda x: (PX0 + PX1) / 2 + k * (x - cx_mm)  # noqa: E731
    hy = lambda y: PY0 + 150 + k * (ytop - y)          # noqa: E731
    rates = {1: 'slow', 2: 'slow', 3: 'slow', 4: 'medium', 5: 'medium', 6: 'medium', 7: 'high', 8: 'high', 9: 'high'}
    rep = {0: '1st', 1: '2nd', 2: '3rd'}
    for i in range(int(dur * FPS)):
        t = i / FPS
        f = Frame()
        c = f.ctx
        corner_tag(c, 'NOTCH CODE')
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
        # call-out box on the head and the magnified real outline
        ca = ease(ramp(t, 1.5, 2.2))
        if ca > 0:
            bx0, bx1 = ox + sx * (ut.bounds[0] - 1), ox + sx * (ut.bounds[2] + 1)
            by0, by1 = oy - sx * (ytop + 1.5), oy - sx * (ytop - 10.5)
            c.set_source_rgba(*rgb(BLUE, ca))
            c.set_line_width(2.5)
            c.rectangle(bx0, by0, bx1 - bx0, by1 - by0)
            c.stroke()
            c.set_line_width(1.5)
            c.move_to(bx1, by0)
            c.line_to(PX0, PY0)
            c.move_to(bx1, by1)
            c.line_to(PX0, PY1)
            c.stroke()
        sa = ease(ramp(t, 1.9, 2.6))
        if sa > 0:
            c.save()
            c.rectangle(PX0, PY0, PX1 - PX0, PY1 - PY0)
            c.clip()
            c.set_source_rgba(*rgb('#F2F2F2', sa))
            c.paint()
            # wide elements highlighted under the outline: notches (index) red, lands (angle) blue
            s1, s2 = ramp(t, 3.0, 6.2), ramp(t, 7.0, 10.2)
            ne = nl = 0
            for kind, a0, a1 in els:
                if kind == 'E':
                    ne += 1
                    al = ease(clamp((s1 - 0.12 * (ne - 1)) / 0.3)) * sa
                    col, wide = RED, en[ne - 1] >= 2
                else:
                    nl += 1
                    al = ease(clamp((s2 - 0.12 * (nl - 1)) / 0.3)) * sa
                    col, wide = BLUE, ln[nl - 1] >= 2
                if wide and al > 0 and kind == 'P':
                    c.set_source_rgba(*rgb(col, al))
                    c.rectangle(hx(a0), hy(ytop), hx(a1) - hx(a0), hy(ybot) - hy(ytop))
                    c.fill()
            # real outline, magnified
            c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
            for ring in [ut.exterior] + list(ut.interiors):
                q = [(hx(x), hy(y)) for x, y in ring.coords]
                c.move_to(*q[0])
                for p in q[1:]:
                    c.line_to(*p)
                c.close_path()
            c.set_source_rgba(*rgb(es.BLUE_LIGHT, sa))
            c.fill_preserve()
            c.set_source_rgba(*rgb(BLUE, sa))
            c.set_line_width(3)
            c.stroke()
            # notches: the wide ones filled red (inside the cut)
            ne = 0
            for kind, a0, a1 in els:
                if kind == 'E':
                    ne += 1
                    al = ease(clamp((s1 - 0.12 * (ne - 1)) / 0.3)) * sa
                    if en[ne - 1] >= 2 and al > 0:
                        c.set_source_rgba(*rgb(RED, al))
                        c.rectangle(hx(a0) + 2, hy(ytop) - 2, hx(a1) - hx(a0) - 4, hy(ybot) - hy(ytop))
                        c.fill()
            # lands: wide ones re-filled blue on top of the outline fill
            nl = 0
            for kind, a0, a1 in els:
                if kind == 'P':
                    nl += 1
                    al = ease(clamp((s2 - 0.12 * (nl - 1)) / 0.3)) * sa
                    if ln[nl - 1] >= 2 and al > 0:
                        c.set_source_rgba(*rgb(BLUE, al))
                        c.rectangle(hx(a0) + 2, hy(ytop) + 2, hx(a1) - hx(a0) - 4, hy(ybot) - hy(ytop) - 2)
                        c.fill()
            c.restore()
            # labels
            ne = nl = 0
            for kind, a0, a1 in els:
                xm = (hx(a0) + hx(a1)) / 2
                if kind == 'E':
                    ne += 1
                    al = ease(clamp((s1 - 0.12 * (ne - 1)) / 0.3))
                    wide = en[ne - 1] >= 2
                    if al > 0:
                        text(c, 'E%d' % ne, xm, hy(ytop) - 22, 26, True, RED if wide else '#000000', al, 'c')
                        text(c, str(nc.WEIGHTS[ne - 1]), xm, hy(ytop) - 62, 24, False, es.MUTED, al, 'c')
                else:
                    nl += 1
                    al = ease(clamp((s2 - 0.12 * (nl - 1)) / 0.3))
                    wide = ln[nl - 1] >= 2
                    if al > 0:
                        text(c, 'P%d' % nl, xm, hy(ybot) + 42, 26, True, BLUE if wide else '#000000', al, 'c')
                        text(c, str(nc.WEIGHTS[nl - 1]), xm, hy(ybot) + 80, 24, False, es.MUTED, al, 'c')
            al = ease(clamp((s2 - 0.48) / 0.3))
            if al > 0:
                xm = hx(els[-1][2]) + 0.75 * k
                text(c, 'P5', xm, hy(ybot) + 42, 26, True, BLUE if ln[4] >= 2 else '#000000', al, 'c')
                text(c, '0', xm, hy(ybot) + 80, 24, False, es.MUTED, al, 'c')
        ra = ease_out(ramp(t, 2.4, 3.0))
        text(c, 'Two digits cut in the edge of the head: narrow 1 mm, wide 2 mm', 96, 190, 40, True, alpha=ra)
        text(c, 'Each digit: 2 wide elements out of 5, weights 1 · 2 · 4 · 7 · 0', 96, 240, 30,
             color=es.MUTED, alpha=ra)
        wi = [nc.WEIGHTS[j] for j, v in enumerate(en) if v >= 2]
        wa = [nc.WEIGHTS[j] for j, v in enumerate(ln) if v >= 2]
        yb = PY1 + 50
        r1 = ease_out(ramp(t, 5.4, 6.2))
        if r1 > 0:
            label(c, 'Notches → index', PX0, yb - 10, 24, alpha=r1, fill=RED)
            text(c, '%d + %d = %d  →  %s rate, %s specimen' % (wi[0], wi[1], index, rates[index],
                                                              rep[(index - 1) % 3]), PX0 + 275, yb + 26, 27, True,
                 alpha=r1)
        r2 = ease_out(ramp(t, 9.4, 10.2))
        if r2 > 0:
            label(c, 'Lands → angle', PX0, yb + 60, 24, alpha=r2)
            text(c, '%d + %d = %d  →  %d × 15° = %d° to rolling' % (wa[0], wa[1], adig, adig, adig * 15),
                 PX0 + 275, yb + 96, 27, True, alpha=r2)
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
