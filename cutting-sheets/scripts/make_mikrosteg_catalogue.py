# -*- coding: utf-8 -*-
"""
make_mikrosteg_catalogue.py -- Catalogue of the new specimen geometries (key, 14/12/2026) with the Mikrostegs of
the workshop sample `Muster_Anschnitt.dxf`, and a PDF of every geometry with its 5 mm safety zone.

New geometries (folders of the key):
    barcoded_specimens/  X_<type>_barcoded.dxf (one block per specimen, notch code), N_MINA, N_MIPU, W_FULL
    Fir_Tree_Specimens/  <type>_Fir_Tree.DXF (same outlines, no code)
Every specimen has 2 half-circle recesses R 1.5 mm in its outline. The workshop sample (an X_NT20_65 cut on the
waterjet) shows what the recesses must become:
    - the half circle is open over 1.2 mm at its deepest point: that is the Mikrosteg (the specimen stays held there);
    - a straight lead-in ("Anschnitt") of 3.5 mm goes from one end of the opening, parallel to the recess axis, out of
      the specimen (2.1 mm beyond its edge): the waterjet starts there.
Side of the lead-in, as on the sample, in the frame of the recess (centre at the origin, +y into the specimen):
x = +0.6 mm on the recess of the end without code, x = -0.6 mm on the recess of the side of the coded head; mirrored
for a mirrored specimen. Specimens without a side recess (N_MINA, N_MIPU, W_FULL): x = +0.6 mm on both.

Laser strip W_FULL: the top-left corner (rolling direction up) gets an 8 mm chamfer instead of 5 mm (user, 14/12/2026),
to find the position and the side of the strip after the cut.

Safety zone (user, 14/12/2026): 5 mm around the outline of the specimen and around the lead-in lines. Between two
specimens of a plan the gap stays 5 mm as before: the zones of two neighbours may overlap.

Test samples (user, 14/12/2026): 10 x UT40, orientation 0 deg, no notch code; blocks T_UT40_01 to T_UT40_10 with a mark
on the coded end (1 to 5 triangles; a square first adds 5; 10 = two squares).
Waterjet calibration part (workshop file Testteil_ETH_Probe.dxf, 2 per template): block WJ_CAL, as drawn.

Run (from the repository root):
    py cutting-sheets/scripts/make_mikrosteg_catalogue.py --key D:/Josselin --sample <Muster_Anschnitt.dxf> \
        --cal <Testteil_ETH_Probe.dxf>
Outputs in cutting-sheets/catalogue/CTLG_261214/: geometries.dxf, geometries_safety_zones.pdf, validation.csv,
README.md (written by hand).
"""
import argparse
import csv
import math
import os

import ezdxf
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt                                  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages             # noqa: E402
from matplotlib.patches import Polygon as MplPolygon             # noqa: E402
import numpy as np                                               # noqa: E402
from ezdxf import path as dpath                                  # noqa: E402
from shapely import affinity                                     # noqa: E402
from shapely.geometry import LineString, MultiLineString, Polygon, box  # noqa: E402
from shapely.ops import polygonize, unary_union                  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'catalogue', 'CTLG_261214')

R_RECESS = 1.5                 # mm, radius of the recesses in the new geometries
GAP = 1.2                      # mm, opening of the recess = Mikrosteg (sample)
HALF = math.degrees(math.asin(GAP / 2 / R_RECESS))   # 23.578 deg, half angle of the opening
LEAD = 3.5                     # mm, length of the lead-in line (sample)
MARGIN = 5.0                   # mm, safety zone around the specimen and the lead-ins
CHAMFER_W = 8.0                # mm, top-left chamfer of the laser strip (the 3 others stay 5 mm)

FIR = ['CH05', 'NT06', 'NT20', 'UT40', 'UT100', 'UT15', 'SHHD', 'SHLD', 'SHMD']
OTHER = ['N_MINA', 'N_MIPU', 'W_FULL']
NAVY, ORANGE, GREY, LIGHT = '#1F497D', '#C8743C', '#787A81', '#DCE6F2'


# ------------------------------------------------------------------ geometry helpers
def flat_lines(ents, tol=0.005):
    out = []
    for e in ents:
        if e.dxftype() not in ('LINE', 'ARC', 'CIRCLE', 'LWPOLYLINE', 'POLYLINE', 'SPLINE', 'ELLIPSE'):
            continue
        pts = [(round(v.x, 3), round(v.y, 3)) for v in dpath.make_path(e).flattening(tol)]
        if len(pts) >= 2:
            out.append(LineString(pts))
    return out


def outline_polygon(ents):
    """Outer outline (holes ignored) of the specimen drawn by ents: largest polygon of the lines, gaps of the
    Mikrostegs closed (the lines are thickened by 0.02 mm, the outline is the largest inner ring)."""
    g = unary_union([l.buffer(0.02) for l in flat_lines(ents)])
    polys = list(getattr(g, 'geoms', [g]))
    rings = [Polygon(r) for p in polys for r in p.interiors]
    big = max(rings, key=lambda p: p.area)
    return Polygon(big.exterior).buffer(0.02, join_style=2)


def holes(ents, outer):
    g = unary_union([l.buffer(0.02) for l in flat_lines(ents)])
    polys = list(getattr(g, 'geoms', [g]))
    rings = [Polygon(r) for p in polys for r in p.interiors]
    return [r for r in rings if r.area < 0.5 * outer.area and r.area > 1.0]


def recess_arcs(block):
    return [e for e in block if e.dxftype() == 'ARC' and abs(e.dxf.radius - R_RECESS) < 1e-3
            and abs(((e.dxf.end_angle - e.dxf.start_angle) % 360) - 180) < 0.5]


def frame(poly):
    """Long axis of the minimum bounding rectangle: centre, unit axis, unit normal, length, width."""
    r = poly.minimum_rotated_rectangle
    c = np.array(r.exterior.coords)[:4]
    e = [c[(i + 1) % 4] - c[i] for i in range(4)]
    i = int(np.argmax([np.hypot(*v) for v in e]))
    ax = e[i] / np.hypot(*e[i])
    nrm = np.array([-ax[1], ax[0]])
    ctr = np.array([r.centroid.x, r.centroid.y])
    return ctr, ax, nrm, np.hypot(*e[i]), np.hypot(*e[(i + 1) % 4])


def sides_for(block, poly):
    """For each recess arc: +1 = lead-in at angle mid + HALF (x = -0.6 in the recess frame), -1 = at mid - HALF
    (x = +0.6)."""
    arcs = recess_arcs(block)
    ctr, ax, nrm, L, Wd = frame(poly)
    info = []
    for a in arcs:
        c = np.array([a.dxf.center.x, a.dxf.center.y]) - ctr
        info.append((a, c @ ax, c @ nrm))
    side = [t for t in info if abs(t[2]) > 0.3 * Wd]          # recess on a long side
    end = [t for t in info if abs(t[2]) <= 0.3 * Wd]           # recess on an end
    if len(side) == 1 and len(end) == 1:
        a_dir = ax * np.sign(side[0][1])                          # towards the coded head (side recess head)
        n_dir = nrm * np.sign(side[0][2])                         # towards the side of the side recess
        chir = np.sign(a_dir[0] * n_dir[1] - a_dir[1] * n_dir[0])  # sample: -1
        flip = 1 if chir < 0 else -1
        return {id(side[0][0]): +1 * flip, id(end[0][0]): -1 * flip}
    return {id(t[0]): -1 for t in info}


def add_mikrostegs(block, poly):
    """Open every recess over GAP at its deepest point and add the lead-in line (same layer and colour).
    Returns the lead-in segments [(p, q)]."""
    sides = sides_for(block, poly)
    leads = []
    for a in recess_arcs(block):
        s = sides[id(a)]
        a0, a1 = a.dxf.start_angle, a.dxf.start_angle + 180.0
        mid = a0 + 90.0                                           # direction into the specimen
        c = np.array([a.dxf.center.x, a.dxf.center.y])
        attribs = {'layer': a.dxf.layer, 'color': a.dxf.get('color', 256)}
        block.add_arc(tuple(c), R_RECESS, a0, mid - HALF, dxfattribs=attribs)
        block.add_arc(tuple(c), R_RECESS, mid + HALF, a1, dxfattribs=attribs)
        ang = math.radians(mid + s * HALF)
        p = c + R_RECESS * np.array([math.cos(ang), math.sin(ang)])
        q = p - LEAD * np.array([math.cos(math.radians(mid)), math.sin(math.radians(mid))])
        block.add_line(tuple(p), tuple(q), dxfattribs=attribs)
        block.delete_entity(a)
        leads.append((p, q))
    return leads


def chamfer_top_left(block):
    """W_FULL: top-left corner chamfer 5 -> 8 mm (rolling direction = +Y)."""
    lines = [e for e in block if e.dxftype() == 'LINE']
    xs = [v for e in lines for v in (e.dxf.start.x, e.dxf.end.x)]
    ys = [v for e in lines for v in (e.dxf.start.y, e.dxf.end.y)]
    x0, y1 = min(xs), max(ys)
    for e in lines:
        (sx, sy), (ex, ey) = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
        pts = [(sx, sy), (ex, ey)]
        on_left = all(abs(x - x0) < 1e-6 for x, _ in pts)
        on_top = all(abs(y - y1) < 1e-6 for _, y in pts)
        diag = abs(abs(sx - ex) - abs(sy - ey)) < 1e-6 and min(sx, ex) < x0 + 6 and max(sy, ey) > y1 - 6
        if diag:
            e.dxf.start, e.dxf.end = (x0, y1 - CHAMFER_W), (x0 + CHAMFER_W, y1)
        elif on_left:
            top = 0 if sy > ey else 1
            p = list(pts)
            p[top] = (x0, y1 - CHAMFER_W)
            e.dxf.start, e.dxf.end = p
        elif on_top and min(sx, ex) < x0 + 6:
            left = 0 if sx < ex else 1
            p = list(pts)
            p[left] = (x0 + CHAMFER_W, y1)
            e.dxf.start, e.dxf.end = p


def coded_end(poly, block):
    """Frame of the coded end of a fir-tree specimen: point at the middle of the end, unit x along the end, unit y
    along the axis towards the end (specimen at y < 0). The coded head is the one with the side recess."""
    ctr, ax_, nrm, L, Wd = frame(poly)
    arcs = [e for e in block if e.dxftype() == 'ARC' and abs(e.dxf.radius - R_RECESS) < 1e-3]
    side = max(arcs, key=lambda a: abs((np.array([a.dxf.center.x, a.dxf.center.y]) - ctr) @ nrm))
    s = np.sign((np.array([side.dxf.center.x, side.dxf.center.y]) - ctr) @ ax_)
    return ctr + ax_ * s * L / 2, nrm, ax_ * s


def mark_profile(k):
    """Local profile of the mark of test sample k (1 to 10) along the coded end, from x = -7 (start of the notch
    code zone): 1 to 5 triangles 1.6 x 2 mm, pitch 2.0; a square 1.8 x 2 mm first (pitch 2.4) adds 5; 10 = two
    squares (user, 14/12/2026)."""
    pts = [(-7.0, 0.0)]
    x = -7.0
    for _ in range(2 if k == 10 else 1 if k > 5 else 0):
        pts += [(x, -2.0), (x + 1.8, -2.0), (x + 1.8, 0.0)]
        x += 2.4
        pts.append((x, 0.0))
    for _ in range(0 if k == 10 else (k - 1) % 5 + 1):
        pts += [(x + 0.8, -2.0), (x + 1.6, 0.0)]
        x += 2.0
        pts.append((x, 0.0))
    return pts


def add_test_mark(block, k):
    """Test sample k: the straight line of the coded end is cut into the mark profile (LINE entities, same layer and
    colour)."""
    poly = outline_polygon(list(block))
    o, ux, uy = coded_end(poly, block)
    to_w = lambda p: o + p[0] * ux + p[1] * uy                     # noqa: E731
    for e in [e for e in block if e.dxftype() == 'LINE']:
        P = [np.array([e.dxf.start.x, e.dxf.start.y]), np.array([e.dxf.end.x, e.dxf.end.y])]
        loc = [((p - o) @ ux, (p - o) @ uy) for p in P]
        if all(abs(y) < 0.01 for _, y in loc):
            xa, xb = sorted(x for x, _ in loc)
            assert xa < -6.99 and xb > 5.0, 'end line of the coded head not as expected'
            prof = mark_profile(k)
            prof = prof[:-1] + [(xb, 0.0)] if abs(prof[-1][1]) < 1e-9 else prof + [(xb, 0.0)]
            prof[0] = (xa, 0.0)
            attribs = {'layer': e.dxf.layer, 'color': e.dxf.get('color', 256)}
            for p, q in zip(prof[:-1], prof[1:]):
                if math.dist(p, q) > 1e-6:
                    block.add_line(tuple(to_w(p)), tuple(to_w(q)), dxfattribs=attribs)
            block.delete_entity(e)
            return
    raise ValueError('no end line on the coded head')


# ------------------------------------------------------------------ build
def build(key, sample, cal=None):
    src = {}
    for t in FIR:
        src[t] = ('fir', os.path.join(key, 'Fir_Tree_Specimens', t + '_Fir_Tree.DXF'))
    for t in FIR + ['N_MINA', 'N_MIPU']:
        src['X_' + t if t in FIR else t] = ('bar', os.path.join(key, 'barcoded_specimens',
                                                                  ('X_%s' % t if t in FIR else t) + '_barcoded.dxf'))
    src['W_FULL'] = ('bar', os.path.join(key, 'barcoded_specimens', 'W_FULL.dxf'))

    out = ezdxf.new('R2010', setup=True)
    out.units = 4
    msp = out.modelspace()
    for name, col in (('Normal_Quality', 3), ('Medium_Quality', 4), ('High_Quality', 5)):
        if name not in out.layers:
            out.layers.add(name, color=col)
    shapes = {}                    # name of the block -> (polygon, holes, lead-ins)
    row_y = 0.0
    for name, (kind, path) in src.items():
        doc = ezdxf.readfile(path)
        if kind == 'fir':
            groups = [('FT_' + name, list(doc.modelspace()))]
        else:
            groups = [(b.name, list(b)) for b in doc.blocks if not b.name.startswith('*')]
            groups.sort()
        x = 0.0
        row_h = 0.0
        for bname, ents in groups:
            blk = out.blocks.new(bname)
            for e in ents:
                blk.add_entity(e.copy())
            if bname == 'W_FULL':
                chamfer_top_left(blk)
            poly = outline_polygon(list(blk))
            hl = holes(list(blk), poly)
            leads = add_mikrostegs(blk, poly)
            shapes[bname] = (poly, hl, leads)
            b = poly.bounds
            msp.add_blockref(bname, (x - b[0] + 10, row_y - b[1]))
            x += b[2] - b[0] + 20
            row_h = max(row_h, b[3] - b[1])
        row_y -= row_h + 30
    # test samples (user, 14/12/2026): 10 x UT40, 0 deg, no notch code, mark 1 to 10 on the coded end
    extra = [[('T_UT40_%02d' % k, list(ezdxf.readfile(src['UT40'][1]).modelspace()), k) for k in range(1, 11)]]
    # waterjet calibration part of the workshop (Testteil_ETH_Probe.dxf), as drawn, on layer 0 like the specimens
    if cal:
        extra.append([('WJ_CAL', list(ezdxf.readfile(cal).modelspace()), 0)])
    for row in extra:
        x = 0.0
        row_h = 0.0
        for bname, ents, k in row:
            blk = out.blocks.new(bname)
            for e in ents:
                c = e.copy()
                if bname == 'WJ_CAL':
                    c.dxf.layer, c.dxf.color = '0', 7
                blk.add_entity(c)
            if k:
                add_test_mark(blk, k)
            poly = outline_polygon(list(blk))
            hl = holes(list(blk), poly)
            leads = add_mikrostegs(blk, poly)
            shapes[bname] = (poly, hl, leads)
            b = poly.bounds
            msp.add_blockref(bname, (x - b[0] + 10, row_y - b[1]))
            x += b[2] - b[0] + 20
            row_h = max(row_h, b[3] - b[1])
        row_y -= row_h + 30
    os.makedirs(OUT, exist_ok=True)
    out.saveas(os.path.join(OUT, 'geometries.dxf'))
    return out, shapes


def recess_local(ents):
    """Mikrostegs of a drawing in the frame of each recess (origin = centre, +y = into the specimen): the two arc
    pieces (start, end angles) and the lead-in end points. Recess kind: 'end' (on the axis) or 'side'."""
    arcs = [e for e in ents if e.dxftype() == 'ARC' and abs(e.dxf.radius - R_RECESS) < 1e-3]
    leads = [e for e in ents if e.dxftype() == 'LINE'
             and abs(math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) - LEAD) < 0.01]
    by_c = {}
    for a in arcs:
        by_c.setdefault((round(a.dxf.center.x, 3), round(a.dxf.center.y, 3)), []).append(a)
    res = []
    for c, pieces in by_c.items():
        c = np.array(c)
        # into the specimen = direction of the middle of the opening = bisector of the gap between the two pieces
        ends = sorted([(p.dxf.start_angle % 360, p.dxf.end_angle % 360) for p in pieces])
        (s1, e1), (s2, e2) = ends
        gaps = [((e1, s2)), ((e2, s1))]
        g = min(gaps, key=lambda t: (t[1] - t[0]) % 360)
        mid = (g[0] + ((g[1] - g[0]) % 360) / 2) % 360
        th = math.radians(90 - mid)
        R = np.array([[math.cos(th), -math.sin(th)], [math.sin(th), math.cos(th)]])
        lead = min(leads, key=lambda l: min(math.dist((l.dxf.start.x, l.dxf.start.y), c),
                                            math.dist((l.dxf.end.x, l.dxf.end.y), c)))
        pts = sorted([R @ (np.array([lead.dxf.start.x, lead.dxf.start.y]) - c),
                      R @ (np.array([lead.dxf.end.x, lead.dxf.end.y]) - c)], key=lambda p: -p[1])
        res.append({'centre': c, 'opening_deg': (g[1] - g[0]) % 360, 'lead': np.array(pts)})
    return res


def validate(out, sample):
    """Mikrostegs of the rebuilt X_NT20_65 against those of the workshop sample, recess by recess in the frame of
    the recess (the sample was drawn on the outline of before 14/12, 0.2 mm longer, so the positions of the recesses
    on the specimen differ by up to 0.16 mm; the Mikrosteg itself must be the same). Recesses paired by kind (end,
    side)."""
    s = recess_local(list(ezdxf.readfile(sample).modelspace()))
    b = recess_local(list(out.blocks.get('X_NT20_65')))
    dev = 0.0
    lines = []
    # the end recess is the one whose lead-in is parallel to the line joining the two recesses
    for rs, ents in ((s, list(ezdxf.readfile(sample).modelspace())), (b, list(out.blocks.get('X_NT20_65')))):
        leads = [e for e in ents if e.dxftype() == 'LINE'
                 and abs(math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) - LEAD) < 0.01]
        for k, r in enumerate(rs):
            o = rs[1 - k]['centre'] - r['centre']
            l = min(leads, key=lambda l: math.dist((l.dxf.start.x, l.dxf.start.y), r['centre']))
            v = np.array([l.dxf.end.x - l.dxf.start.x, l.dxf.end.y - l.dxf.start.y])
            r['kind'] = 'end' if abs(v @ o) / (np.linalg.norm(v) * np.linalg.norm(o)) > 0.7 else 'side'
    for kd in ('end', 'side'):
        rs = next(r for r in s if r['kind'] == kd)
        rb = next(r for r in b if r['kind'] == kd)
        d = max(np.abs(rs['lead'] - rb['lead']).max(), abs(rs['opening_deg'] - rb['opening_deg']) * math.pi / 180 * R_RECESS)
        dev = max(dev, d)
        lines.append('%s recess: lead-in sample %s, rebuilt %s, opening %.2f / %.2f deg'
                     % (kd, np.round(rs['lead'], 3).tolist(), np.round(rb['lead'], 3).tolist(),
                        rs['opening_deg'], rb['opening_deg']))
    cs = math.dist(*[r['centre'] for r in s])
    cb = math.dist(*[r['centre'] for r in b])
    return dev, lines, (cs, cb)


# ------------------------------------------------------------------ PDF
def zone(poly, leads):
    geo = unary_union([poly] + [LineString([tuple(p), tuple(q)]) for p, q in leads])
    return geo.buffer(MARGIN, resolution=32)


def draw_shape(ax, poly, hl, leads, z, lw=1.0):
    ax.add_patch(MplPolygon(np.array(z.exterior.coords), closed=True, fc=LIGHT, ec=GREY, lw=0.6, ls='--'))
    ax.add_patch(MplPolygon(np.array(poly.exterior.coords), closed=True, fc='white', ec=NAVY, lw=lw))
    for h in hl:
        ax.add_patch(MplPolygon(np.array(h.exterior.coords), closed=True, fc=LIGHT, ec=NAVY, lw=lw))
    for p, q in leads:
        ax.plot([p[0], q[0]], [p[1], q[1]], color=ORANGE, lw=lw * 1.6, solid_capstyle='butt')


def draw_block_lines(ax, block, color=NAVY, lw=0.8):
    for e in block:
        if e.dxftype() in ('LINE', 'ARC', 'CIRCLE', 'LWPOLYLINE'):
            pts = np.array([(v.x, v.y) for v in dpath.make_path(e).flattening(0.005)])
            col = ORANGE if (e.dxftype() == 'LINE' and abs(math.dist((e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)) - LEAD) < 0.01) \
                else color
            ax.plot(pts[:, 0], pts[:, 1], color=col, lw=lw * (1.6 if col == ORANGE else 1))


def page(pdf, out, bname, title, note, shapes):
    poly, hl, leads = shapes[bname]
    z = zone(poly, leads)
    blk = out.blocks.get(bname)
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(0.05, 0.94, title, fontsize=20, color=NAVY, weight='bold')
    fig.text(0.05, 0.905, note, fontsize=11, color=GREY)
    ax = fig.add_axes([0.04, 0.08, 0.44, 0.8])
    ax.add_patch(MplPolygon(np.array(z.exterior.coords), closed=True, fc=LIGHT, ec=GREY, lw=0.6, ls='--'))
    ax.add_patch(MplPolygon(np.array(poly.exterior.coords), closed=True, fc='white', ec='none'))
    draw_block_lines(ax, blk)
    for (p, q) in leads:
        ax.add_patch(plt.Circle(tuple(p), 6.5, fill=False, ec=ORANGE, lw=1.2))
    b = z.bounds
    ax.set_xlim(b[0] - 4, b[2] + 4)
    ax.set_ylim(b[1] - 4, b[3] + 4)
    ax.set_aspect('equal')
    ax.axis('off')
    sb = poly.bounds
    ax.annotate('', xy=(b[0] - 2, b[1]), xytext=(b[0] - 2, b[3]), arrowprops=dict(arrowstyle='<->', color=GREY, lw=0.8))
    ax.text(b[0] - 3, (b[1] + b[3]) / 2, '%.1f' % (b[3] - b[1]), rotation=90, ha='right', va='center', fontsize=9,
            color=GREY)
    ax.annotate('', xy=(b[0], b[1] - 2), xytext=(b[2], b[1] - 2), arrowprops=dict(arrowstyle='<->', color=GREY, lw=0.8))
    ax.text((b[0] + b[2]) / 2, b[1] - 3, '%.1f' % (b[2] - b[0]), ha='center', va='top', fontsize=9, color=GREY)
    # zooms on the Mikrostegs
    for k, (p, q) in enumerate(leads[:2]):
        zx = fig.add_axes([0.53 + 0.23 * k, 0.45, 0.21, 0.38])
        zx.add_patch(MplPolygon(np.array(z.exterior.coords), closed=True, fc=LIGHT, ec=GREY, lw=0.8, ls='--'))
        zx.add_patch(MplPolygon(np.array(poly.exterior.coords), closed=True, fc='white', ec='none'))
        draw_block_lines(zx, blk, lw=1.4)
        c = (np.array(p) + np.array(q)) / 2
        zx.set_xlim(c[0] - 9, c[0] + 9)
        zx.set_ylim(c[1] - 9, c[1] + 9)
        zx.set_aspect('equal')
        zx.set_xticks([])
        zx.set_yticks([])
        for s in zx.spines.values():
            s.set_color(ORANGE)
        zx.set_title('Mikrosteg %d' % (k + 1), fontsize=11, color=ORANGE)
    rows = [('Specimen (outline)', '%.2f x %.2f mm' % (sb[2] - sb[0], sb[3] - sb[1])),
            ('With safety zone', '%.2f x %.2f mm' % (b[2] - b[0], b[3] - b[1])),
            ('Specimen area', '%.0f mm2' % poly.area),
            ('Safety zone area (with specimen)', '%.0f mm2' % z.area),
            ('Mikrostegs', '%d: opening %.1f mm, lead-in %.1f mm' % (len(leads), GAP, LEAD) if leads else 'none')]
    for i, (k, v) in enumerate(rows):
        fig.text(0.54, 0.36 - 0.04 * i, k, fontsize=11, color=GREY)
        fig.text(0.78, 0.36 - 0.04 * i, v, fontsize=11, color='black')
    fig.text(0.54, 0.12, 'Navy: cutting lines.  Orange: lead-ins (Anschnitt).  Light blue, dashed: safety zone,\n'
             '%.0f mm around the specimen and around the lead-ins.' % MARGIN, fontsize=9.5, color=GREY)
    pdf.savefig(fig)
    plt.close(fig)


def mikrosteg_page(pdf, out, shapes):
    """Detail of the two Mikrostegs of UT40 with their dimensions, each drawn in the frame of its recess (centre at
    the origin, specimen above)."""
    blk = out.blocks.get('FT_UT40')
    poly, hl, leads = shapes['FT_UT40']
    z = zone(poly, leads)
    loc = recess_local(list(blk))
    lines = flat_lines(list(blk))
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(0.05, 0.94, 'Mikrosteg and lead-in (from the workshop sample Muster_Anschnitt)', fontsize=20, color=NAVY,
             weight='bold')
    fig.text(0.05, 0.895, 'Every recess R 1.5 mm of the new geometries is opened over 1.2 mm at its deepest point (the '
             'specimen stays held there by this bridge) and gets a straight\nlead-in of 3.5 mm, parallel to the recess '
             'axis, 2.1 mm out of the specimen. Safety zone: 5 mm around the specimen and around the lead-in.',
             fontsize=11, color=GREY)
    for k, r in enumerate(sorted(loc, key=lambda r: r['lead'][0][0])):
        c = r['centre']
        lead_w = r['lead']
        # world -> local: find the rotation from the lead-in direction (local -y)
        lw = [l for l in lines if abs(l.length - LEAD) < 0.01 and min(np.linalg.norm(np.array(l.coords[0]) - c),
                                                                       np.linalg.norm(np.array(l.coords[-1]) - c)) < 2]
        p0, p1 = np.array(lw[0].coords[0]), np.array(lw[0].coords[-1])
        if np.linalg.norm(p0 - c) > np.linalg.norm(p1 - c):
            p0, p1 = p1, p0
        v = (p1 - p0) / np.linalg.norm(p1 - p0)                   # outwards = local -y
        th = math.atan2(-1, 0) - math.atan2(v[1], v[0])
        tf = lambda g: affinity.translate(affinity.rotate(g, th, origin=tuple(c), use_radians=True), -c[0], -c[1])  # noqa: E731
        zx = fig.add_axes([0.06 + 0.47 * k, 0.07, 0.42, 0.74])
        zl = tf(z)
        zx.add_patch(MplPolygon(np.array(zl.exterior.coords), closed=True, fc=LIGHT, ec=GREY, lw=1.0, ls='--'))
        zx.add_patch(MplPolygon(np.array(tf(poly).exterior.coords), closed=True, fc='white', ec='none'))
        for l in lines:
            g = tf(l)
            if g.distance(Polygon([(-8, -9), (8, -9), (8, 6), (-8, 6)])) > 0:
                continue
            is_lead = abs(l.length - LEAD) < 0.01
            zx.plot(*np.array(g.coords).T, color=ORANGE if is_lead else NAVY, lw=2.4 if is_lead else 1.8)
        x = lead_w[0][0]
        sgn = 1 if x > 0 else -1
        # dimensions
        zx.annotate('', xy=(-0.6, 2.4), xytext=(0.6, 2.4), arrowprops=dict(arrowstyle='<->', color='black', lw=0.8))
        zx.plot([-0.6, -0.6], [1.375, 2.6], color='black', lw=0.5)
        zx.plot([0.6, 0.6], [1.375, 2.6], color='black', lw=0.5)
        zx.text(0, 2.7, '1.2 (Mikrosteg)', ha='center', va='bottom', fontsize=11)
        xd = x + sgn * 1.6
        zx.annotate('', xy=(xd, 1.375), xytext=(xd, -2.125), arrowprops=dict(arrowstyle='<->', color='black', lw=0.8))
        zx.text(xd + sgn * 0.25, -0.4, '3.5', ha='left' if sgn > 0 else 'right', va='center', fontsize=11)
        xe = x - sgn * 1.2
        zx.annotate('', xy=(xe, 0), xytext=(xe, -2.125), arrowprops=dict(arrowstyle='<->', color=GREY, lw=0.8))
        zx.text(xe - sgn * 0.25, -1.06, '2.1', ha='right' if sgn > 0 else 'left', va='center', fontsize=10, color=GREY)
        zx.annotate('', xy=(x, -2.125), xytext=(x, -7.125), arrowprops=dict(arrowstyle='<->', color=GREY, lw=0.8))
        zx.text(x + 0.25 * sgn, -4.6, '5', ha='left' if sgn > 0 else 'right', va='center', fontsize=11, color=GREY)
        zx.text(0, 0.9, 'R 1.5', ha='center', va='center', fontsize=10, color=NAVY)
        zx.text(-7.5, 4.8, 'specimen', fontsize=11, color=NAVY)
        zx.text(-7.5, -8.4, 'safety zone (light blue)', fontsize=10, color=GREY)
        zx.set_xlim(-8, 8)
        zx.set_ylim(-9, 6)
        zx.set_aspect('equal')
        zx.set_xticks([])
        zx.set_yticks([])
        ax_ = frame(poly)[1]
        zx.set_title('Recess on the end without code' if abs(v @ ax_) > 0.7 else 'Recess on the side of the coded head',
                     fontsize=12, color=NAVY)
    pdf.savefig(fig)
    plt.close(fig)


def test_mark_page(pdf, out, shapes):
    """Mark of the test samples (no notch code): triangular notches on the coded end, 1 to 5; a square notch first adds 5
    (6 to 9); two square notches = 10."""
    blk = out.blocks.get('FT_UT40')
    poly = shapes['FT_UT40'][0]
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(0.05, 0.94, 'Mark of the test samples (no notch code)', fontsize=20, color=NAVY, weight='bold')
    fig.text(0.05, 0.86, 'On the coded end, instead of the notch code: 1 to 5 triangular notches (1.6 mm wide, 2 mm deep) '
             '= test 1 to 5;\na square notch first (1.8 x 2 mm) adds 5 = test 6 to 9; two square notches = test 10.\n'
             'Other shape than the notch code (rectangular notches 1 mm wide, 3 mm deep): a test sample cannot be taken '
             'for a coded specimen; read by eye.', fontsize=11, color=GREY)
    o, ux, uy = coded_end(poly, blk)
    to_local = lambda P: affinity.affine_transform(P, [ux[0], ux[1], uy[0], uy[1], -(o @ ux), -(o @ uy)])  # noqa: E731
    for k in range(1, 11):
        shape = to_local(shapes['T_UT40_%02d' % k][0])          # outline read from the DXF block T_UT40_k
        axk = fig.add_axes([0.04 + 0.19 * ((k - 1) % 5), 0.46 - 0.38 * ((k - 1) // 5), 0.17, 0.34])
        for g in getattr(shape, 'geoms', [shape]):
            axk.add_patch(MplPolygon(np.array(g.exterior.coords), closed=True, fc='white', ec=NAVY, lw=1.2))
        axk.set_xlim(-17, 17)
        axk.set_ylim(-30, 4)
        axk.set_aspect('equal')
        axk.axis('off')
        axk.set_title('Test %d  (T_UT40_%02d)' % (k, k), fontsize=13, color=NAVY)
    fig.text(0.05, 0.03, 'Blocks T_UT40_01 to T_UT40_10 of geometries.dxf: UT40, orientation 0 deg, same Mikrostegs and safety zone as '
             'UT40; the marks stay within the zone of the notch code, away from the Mikrostegs.', fontsize=10, color=GREY)
    pdf.savefig(fig)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--key', default='D:/Josselin')
    ap.add_argument('--sample', required=True)
    ap.add_argument('--cal', help='waterjet calibration part of the workshop (Testteil_ETH_Probe.dxf)')
    a = ap.parse_args()
    plt.rcParams['font.family'] = 'Carlito'
    out, shapes = build(a.key, a.sample, a.cal)
    dev, vlines, cd = validate(out, a.sample)
    print('validation X_NT20_65 vs sample, in the frame of each recess: max deviation %.4f mm' % dev)
    for l in vlines:
        print('   ' + l)
    print('   distance between the 2 recesses: sample %.3f mm, new geometry %.3f mm' % cd)
    with open(os.path.join(OUT, 'validation.csv'), 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['block', 'outline_L_mm', 'outline_W_mm', 'mikrostegs', 'zone_L_mm', 'zone_W_mm'])
        for bname, (poly, hl, leads) in sorted(shapes.items()):
            z = zone(poly, leads)
            _, _, _, L, Wd = frame(poly)
            _, _, _, Lz, Wz = frame(z)
            w.writerow([bname, '%.2f' % L, '%.2f' % Wd, len(leads), '%.2f' % Lz, '%.2f' % Wz])
        w.writerow(['sample check X_NT20_65', 'max deviation in the recess frame %.4f mm' % dev])
    titles = {'CH05': 'CH05', 'NT06': 'NT06', 'NT20': 'NT20', 'UT40': 'UT40', 'UT100': 'UT100', 'UT15': 'UT15',
              'SHHD': 'SHHD', 'SHLD': 'SHLD', 'SHMD': 'SHMD'}
    with PdfPages(os.path.join(OUT, 'geometries_safety_zones.pdf')) as pdf:
        mikrosteg_page(pdf, out, shapes)
        for t in FIR:
            page(pdf, out, 'X_%s_00' % t, titles[t], 'Block X_%s_00 (notch code: angle 0, index 0); new geometry of '
                 '14/12/2026' % t, shapes)
        page(pdf, out, 'N_MINA_00', 'N_MINA', 'Block N_MINA_00 (notch code: angle 0, index 0); rectangular '
             'Nakajima with 2 holes', shapes)
        page(pdf, out, 'N_MIPU_00', 'N_MIPU', 'Block N_MIPU_00 (notch code: angle 0, index 0); rectangular '
             'Nakajima without holes', shapes)
        page(pdf, out, 'W_FULL', 'W_FULL (laser engraving strip)', 'No code; top-left corner chamfer 8 mm (the 3 '
             'others 5 mm): position and side of the strip after the cut; rolling direction up', shapes)
        test_mark_page(pdf, out, shapes)
        if 'WJ_CAL' in shapes:
            page(pdf, out, 'WJ_CAL', 'WJ_CAL (waterjet calibration part)', 'Workshop file Testteil_ETH_Probe.dxf, '
                 'as drawn (slots 1 and 2 mm, hole 4.8 mm); '
                 'no recess, so no Mikrosteg; 2 per template', shapes)
    print('written', OUT)


if __name__ == '__main__':
    main()
