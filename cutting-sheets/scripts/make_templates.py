# -*- coding: utf-8 -*-
"""
make_templates.py -- Specimen templates WITHOUT notch code, from the lab catalogue(s).

Run (from the repository root; once per new catalogue):
    py cutting-sheets/scripts/make_templates.py cutting-sheets/catalogue/specimen_templates_261029_barcoded.dxf \
        cutting-sheets/catalogue/specimen_templates_extra_MNAK_RECT.dxf CTLG_261102
One or more catalogue .dxf files, then the name of the template set.

A catalogue has one block per specimen, named <family>_<nn> (e.g. CTLG_UTUT_21: angle 2 x 15 = 30 deg, index 1).
The type of a specimen is the NAME OF ITS FAMILY (read from the file); the model of each family is its block _00.

For each specimen type:
    1. block _00 is the model; its code is read (notchcode.read_piece);
    2. template = its lines WITHOUT the 19 lines of the code and the Q3 line after the code (its length depends on
       the code: the code is 12 or 13 mm long); the code position and the end point of that line are kept;
    3. template frame: centre of the minimum bounding rectangle at the origin, code towards +Y;
       direction of the coded end = angle of the specimen + ANGLE_OFFSET of the type, from the rolling direction (+Y).

Validation: EVERY specimen of the catalogue is rebuilt from the template and the code read on it (angle, index), then
compared with the original: code lines (max deviation) and full outline; the code read must also be the block
number (CTLG_UTUT_21 -> angle 2 x 15 = 30 deg, index 1).

Outputs in cutting-sheets/catalogue/<name>/: templates.dxf (one block T__<type> per type), templates.csv,
validation.csv, templates.png, README.md.
"""
import collections
import csv
import math
import os
import re
import sys

import ezdxf
from ezdxf import path as dpath
from ezdxf.math import Matrix44
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt          # noqa: E402
from shapely import affinity             # noqa: E402
from shapely.geometry import LineString, Polygon   # noqa: E402
from shapely.ops import polygonize, unary_union          # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import notchcode as nc                   # noqa: E402
import sheetlib as sl                    # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, '..', 'catalogue'))
LAYERS = {3: 'Q3_NORMAL', 4: 'Q4_MEDIUM', 5: 'Q5_HIGH'}
ACI_RGB = {3: '#16a34a', 4: '#06b6d4', 5: '#2546d6', 7: '#444444'}
# lab catalogue: family (block name without _nn) -> names accepted in the order file. The FIRST one is the lab name
# (user, 10/11/2026: UT40 / UT19 = length of the gauge zone, CHD48 = hole of 4.8 mm, LASER = speckle contrast strip),
# used in the orders, the notice, the registry and the block names of the plan; the others (older names) are still
# accepted in an order file.
CATALOGUE_ALIASES = {
    'CTLG_UTUT': ['UT40', 'UTUT', 'UT'], 'CTLG_NT20': ['NT20'], 'CTLG_NT06': ['NT06', 'NT6.67'],
    'CTLG_CHCH': ['CHD48', 'CHCH', 'CH'],
    'CTST_UTST': ['UT19', 'UTST'], 'CTST_SHLD': ['SHLD'], 'CTST_SHMD': ['SHMD'], 'CTST_SHHD': ['SHHD'],
    'MNAK_FULL': ['MNAK_ROUND_FULL', 'MNAK_FULL', 'DISC0'], 'MNAK_HOLE': ['MNAK_ROUND_HOLE', 'MNAK_HOLE', 'DISC2'],
    'TENS_FULL': ['LASER', 'TENS_FULL', 'STRIP'],
    'MNAK_RECT_HOLE': ['MNAK_RECT_HOLE', 'MNAK_RECT'],    # complementary catalogue (build_mnak_rect.py)
    'MNAK_RECT_FULL': ['MNAK_RECT_FULL'],
    # new geometries of 14/12/2026 (key: barcoded_specimens; build_catalogue_261214.py), names of the key files;
    # the old names stay accepted in an order file
    'X_UT40': ['UT40', 'UTUT', 'UT'], 'X_NT20': ['NT20'], 'X_NT06': ['NT06', 'NT6.67'],
    'X_CH05': ['CH05', 'CHD48', 'CHCH', 'CH'], 'X_UT100': ['UT100'],
    'X_UT15': ['UT19', 'UT15', 'UTST'], 'X_SHLD': ['SHLD'], 'X_SHMD': ['SHMD'], 'X_SHHD': ['SHHD'],
    'N_MINA': ['N_MINA', 'MNAK_RECT_HOLE', 'MNAK_RECT'], 'N_MIPU': ['N_MIPU', 'MNAK_RECT_FULL'],
    'W_FULL': ['W_FULL', 'LASER', 'TENS_FULL', 'STRIP'], 'WJ_CAL': ['WJ_CAL']}
BLOCK_RE = re.compile(r'^(.*?)_(\d+)$')
# offset between the angle of the specimen (written in the code) and the direction of its coded end, in degrees:
# MNAK_RECT: same hole orientation as the disc MNAK_HOLE with the same angle (decided on 02/11/2026); on the
# rectangle the holes lie along the code direction, on the disc perpendicular to it -> coded end at angle - 90 deg
ANGLE_OFFSET = {'MNAK_RECT_HOLE': -90.0, 'MNAK_RECT_FULL': -90.0,
                'N_MINA': -90.0, 'N_MIPU': -90.0}     # new rectangular Nakajima (14/12/2026): same holes as MNAK_RECT
# types placed at their angle only, never turned by 180 deg: the laser strip W_FULL keeps its 8 mm chamfer top left
# with the rolling direction up (user, 14/12/2026)
FIXED = {'W_FULL'}
# test samples (user, 14/12/2026): UT40 at 0 deg without notch code, mark 1 to 10 cut in place of the code
TEST_BASE, TEST_PREFIX, N_TESTS = 'X_UT40', 'TEST_UT40_', 10
# dummies (user, 16/12/2026; replace the test samples): UT40 at 0 deg with a real notch code (orientation 0, index 0:
# index 0 is used by no real specimen); the rate is told by the top-left corner of the coded head, as on the shear
# specimens (user, 16/12/2026, 11:57; the foot notches of 10:28 are dropped): the 3 x 3 mm chamfer of UT40 becomes
#   DUMMY_10 (slow)  like SHLD: square step on the lower half, chamfer on the upper half
#   DUMMY_11 (int)   the same square step in the middle of the chamfer (user, 16/12/2026, 12:02)
#   DUMMY_12 (fast)  like SHHD: chamfer on the lower half, square step on the upper half
# Index of the dummy = 10, 11, 12 (= rate); code on the specimen: orientation 0, index 0.
DUMMIES = {10: 'SHLD', 11: 'step in the middle', 12: 'SHHD'}
CORNER = 3.0                               # mm, chamfer of the top-left corner (UT40 and shear specimens)


# ============================================================
# TEMPLATE
# ============================================================
class Template:
    """Template of a type: entities (template frame), code position, end of the line after the code."""

    def __init__(self, kind, alias, ents, code_origin=None, tail_end_x=None, tail_color=3,
                 L=0.0, W=0.0, holes=0, depth=nc.DEPTH, source='', aliases=None, angles=None, angle_offset=0.0,
                 fixed=False):
        self.kind, self.alias, self.ents = kind, alias, ents         # ents: list of (ezdxf entity, colour)
        self.aliases = aliases or [alias]                            # names accepted in the order file
        self.angles = angles or []                                   # angles present in the catalogue (info)
        self.angle_offset = angle_offset                             # direction of the coded end = angle + offset
        self.fixed = fixed                                           # True: never turned by 180 deg on the sheet
        self.code_origin, self.tail_end_x, self.tail_color = code_origin, tail_end_x, tail_color
        self.L, self.W, self.holes, self.depth, self.source = L, W, holes, depth, source

    @property
    def has_code(self):
        return self.code_origin is not None

    def code_prims(self, a_digit, index):
        """Lines to add to the template for a code: list of ((x0, y0), (x1, y1), colour)."""
        ox, oy = self.code_origin
        lines, length = nc.code_lines(a_digit, index, self.depth)
        prims = [((ox + a[0], oy + a[1]), (ox + b[0], oy + b[1]), 5) for a, b in lines]
        prims.append(((ox + length, oy), (self.tail_end_x, oy), self.tail_color))
        return prims

    def closing_prim(self):
        """Straight line closing the template instead of the code (outer outline for the placement)."""
        ox, oy = self.code_origin
        return ((ox, oy), (self.tail_end_x, oy), self.tail_color)


def piece_transform(p, code):
    """Matrix bringing the piece into the template frame: centre at the origin, code (or axis) towards +Y."""
    ang = code['direction_deg'] if code else sl.pose_angle(p)
    cx, cy = p.center
    return Matrix44.chain(Matrix44.translate(-cx, -cy, 0), Matrix44.z_rotate(math.radians(-ang))), ang, (cx, cy)


def apply(m, pt):
    v = m.transform((pt[0], pt[1], 0))
    return (v.x, v.y)


def build_template(p, alias, kind):
    code = nc.read_piece(p)
    m, ang, c = piece_transform(p, code)
    code_ids = set(id(s) for s in p.code['segs']) if code else set()
    tail, origin, tail_end = None, None, None
    if code:
        o, t, n = code['frame']
        end = nc.to_global((code['length_mm'], 0.0), o, t, n)
        for s in p.segs:
            if id(s) in code_ids or s.kind != 'LINE':
                continue
            a, b = s.ends()
            if math.dist(a, end) < 0.02 or math.dist(b, end) < 0.02:
                far = b if math.dist(a, end) < 0.02 else a
                if abs(nc.to_local(far, o, t, n)[1]) < 0.02:
                    tail = s
                    tail_end = apply(m, far)
        if tail is None:
            raise SystemExit('%s: line after the code not found' % p.kind)
        origin = apply(m, o)
    ents = []
    for s in p.segs:
        if id(s) in code_ids or s is tail:
            continue
        e = s.entity.copy()
        e.transform(m)
        ents.append((e, s.color))
    T = Template(kind, alias, ents, origin, tail_end[0] if tail else None, tail.color if tail else 3,
                 L=p.L, W=p.W, holes=len(p.poly.interiors), depth=code['depth_mm'] if code else nc.DEPTH)
    if code:
        T.code_origin = (round(origin[0], 4), round(origin[1], 4))
        T.tail_end_x = round(T.tail_end_x, 4)
    return T


def test_mark_profile(k, x0):
    """Profile of the mark of test sample k (1 to 10) along the coded end, from x0 (start of the notch code), in the
    template frame (end at y = 0 here, specimen at y < 0): 1 to 5 triangular notches 1.6 mm wide, 2 mm deep, pitch
    2.0 mm = test 1 to 5; a square notch 1.8 x 2 mm first (pitch 2.4 mm) adds 5 = test 6 to 9; two squares = test 10
    (user, 14/12/2026). Returns the points from x0 to the end of the last notch."""
    pts = [(x0, 0.0)]
    x = x0
    for _ in range(2 if k == 10 else 1 if k > 5 else 0):
        pts += [(x, -2.0), (x + 1.8, -2.0), (x + 1.8, 0.0)]
        x += 2.4
        pts.append((x, 0.0))
    for _ in range(0 if k == 10 else (k - 1) % 5 + 1):
        pts += [(x + 0.8, -2.0), (x + 1.6, 0.0)]
        x += 2.0
        pts.append((x, 0.0))
    return pts[:-1]                      # ends at the end of the last notch


def test_template(T, k):
    """Test sample k: template T (UT40) + the mark k in place of the notch code + the line to the end of the code
    zone; a template without code (it is placed like the laser strip, at angle 0)."""
    from ezdxf.entities import Line
    ox, oy = T.code_origin
    prof = [(ox + x - T.code_origin[0], oy + y) for x, y in test_mark_profile(k, T.code_origin[0])]
    prof.append((T.tail_end_x, oy))
    ents = [(e, c) for e, c in T.ents]
    for (a, b) in zip(prof[:-1], prof[1:]):
        if math.dist(a, b) > 1e-9:
            c = T.tail_color if (b == prof[-1]) else 5
            ents.append((Line.new(dxfattribs={'start': (a[0], a[1], 0), 'end': (b[0], b[1], 0), 'color': c}), c))
    name = 'T_UT40_%02d' % k
    return Template(TEST_PREFIX + '%02d' % k, name, ents, None, None, 3, L=T.L, W=T.W, holes=0,
                    source='template %s + mark of test %d (no notch code)' % (T.kind, k),
                    aliases=[name, 'TEST%d' % k], angles=[0.0])


def corner_profile(k, x0, y0):
    """Top-left corner of dummy k from (x0, y0) (bottom of the chamfer, on the left edge) to (x0 + 3, y0 + 3)
    (top edge), as on the shear specimen DUMMIES[k]."""
    h = CORNER / 2
    if k == 10:
        return [(x0, y0), (x0 + h, y0), (x0 + h, y0 + h), (x0 + CORNER, y0 + CORNER)]
    if k == 12:
        return [(x0, y0), (x0 + h, y0 + h), (x0 + CORNER, y0 + h), (x0 + CORNER, y0 + CORNER)]
    q = CORNER / 4                       # k == 11: the same square step in the middle of the chamfer (user, 12:02)
    return [(x0, y0), (x0 + q, y0 + q), (x0 + 3 * q, y0 + q), (x0 + 3 * q, y0 + 3 * q), (x0 + CORNER, y0 + CORNER)]


def dummy_template(T, k):
    """Dummy k (10, 11, 12): template T (UT40) with its notch code; the chamfer of the top-left corner of the coded
    head (line + its 2 fillets R 0.5) replaced by the corner of the shear specimen DUMMIES[k] (sharp corners)."""
    from ezdxf.entities import Line
    P = template_polygon(T, closed=True)
    top = P.bounds[3]
    ch = [e for e, col in T.ents if e.dxftype() == 'LINE' and min(e.dxf.start.x, e.dxf.end.x) < 0
          and max(e.dxf.start.y, e.dxf.end.y) > top - CORNER - 0.5 and abs(abs(e.dxf.end.x - e.dxf.start.x)
                                                                         - abs(e.dxf.end.y - e.dxf.start.y)) < 1e-3
          and abs(e.dxf.end.x - e.dxf.start.x) > 1.0]
    assert len(ch) == 1, '%s: %d chamfer(s) at the top left' % (T.kind, len(ch))
    x0 = round(min(ch[0].dxf.start.x, ch[0].dxf.end.x) - 0.5 * (1 - math.sqrt(0.5)), 3)   # sharp corner (fillets)
    x0 = round(x0 * 2) / 2                                                                 # -10.0 on UT40
    y0 = top - CORNER
    corner = [(x0, y0), (x0 + CORNER, top)]
    near = lambda p, q: math.dist(p, q) < 0.6                                             # noqa: E731
    ents, removed = [], 0
    for e, col in T.ents:
        if e.dxftype() == 'LINE':
            a, b = (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)
            if any(near(a, c) for c in corner) and any(near(b, c) for c in corner) and math.dist(a, b) > 2:
                removed += 1
                continue                                                                  # the chamfer
        if e.dxftype() == 'ARC' and abs(e.dxf.radius - 0.5) < 1e-6 and \
                any(near((e.dxf.center.x, e.dxf.center.y), c) for c in corner):
            removed += 1
            continue                                                                      # its fillets
        ents.append((e, col))
    assert removed == 3, '%s: chamfer of the top-left corner not found (%d)' % (T.kind, removed)
    prof = corner_profile(k, x0, y0)
    for a, b in zip(prof[:-1], prof[1:]):
        ents.append((Line.new(dxfattribs={'start': (a[0], a[1], 0), 'end': (b[0], b[1], 0), 'color': 3}), 3))
    name = 'DUMMY_%d' % k
    return Template('%s_D%d' % (T.kind, k), name, ents, T.code_origin, T.tail_end_x, T.tail_color, L=T.L, W=T.W,
                    holes=0, depth=T.depth, source='template %s, top-left corner as %s (dummy %d)'
                    % (T.kind, DUMMIES[k], k), aliases=[name, 'D%d' % k], angles=[0.0])


def flatten(e):
    return [(round(v.x, 4), round(v.y, 4)) for v in dpath.make_path(e).flattening(0.01)]


def polygon_from_lines(lines):
    """Polygon (with holes) formed by polylines; end points merged within sheetlib.JOIN_TOL."""
    verts = []

    def snap(q):
        for r in verts:
            if abs(r[0] - q[0]) <= sl.JOIN_TOL and abs(r[1] - q[1]) <= sl.JOIN_TOL:
                return r
        verts.append(q)
        return q
    ls = []
    for pts in lines:
        pts = list(pts)
        pts[0], pts[-1] = snap(pts[0]), snap(pts[-1])
        ls.append(LineString(pts))
    polys = sorted(polygonize(unary_union(ls)), key=lambda q: -q.area)
    if not polys:
        raise ValueError('open contour')
    outer = polys[0]
    shell = Polygon(outer.exterior)
    holes = [h for h in polys[1:] if shell.contains(h.representative_point()) and h.area < 0.5 * outer.area]
    holes = [h for h in holes if not any(h2 is not h and h2.area > h.area and h2.contains(h.representative_point())
                                         for h2 in holes)]
    return Polygon(outer.exterior, [h.exterior for h in holes])


def template_polygon(T, a_digit=None, index=None, closed=False):
    """Outline of the specimen: template + code (a_digit, index), or template closed by a straight line."""
    lines = [flatten(e) for e, _ in T.ents]
    if T.has_code:
        prims = [T.closing_prim()] if closed or a_digit is None else T.code_prims(a_digit, index)
        lines += [[a, b] for a, b, _ in prims]
    return polygon_from_lines(lines)


# ============================================================
# WRITING / READING
# ============================================================
FIELDS = ['type', 'alias', 'aliases', 'catalogue_angles', 'angle_offset', 'fixed', 'block', 'has_code', 'code_x0', 'code_y0', 'code_depth', 'tail_end_x', 'tail_color',
          'L_mm', 'W_mm', 'holes', 'source_piece']


def write_templates(out, temps):
    doc = ezdxf.new('R2000', setup=True)
    doc.header['$INSUNITS'] = 4
    for c, ln in LAYERS.items():
        doc.layers.add(ln, color=c)
    rows = []
    for T in temps:
        blk = doc.blocks.new('T__' + T.kind)
        for e, c in T.ents:
            x = e.copy()
            x.dxf.layer, x.dxf.color = LAYERS.get(c, '0'), c
            blk.add_foreign_entity(x, copy=False)
        rows.append({'type': T.kind, 'alias': T.alias, 'aliases': ';'.join(T.aliases),
                     'catalogue_angles': ';'.join('%g' % a for a in T.angles), 'angle_offset': '%g' % T.angle_offset,
                     'fixed': int(T.fixed),
                     'block': 'T__' + T.kind, 'has_code': int(T.has_code),
                     'code_x0': T.code_origin[0] if T.has_code else '', 'code_y0': T.code_origin[1] if T.has_code else '',
                     'code_depth': T.depth if T.has_code else '', 'tail_end_x': T.tail_end_x if T.has_code else '',
                     'tail_color': T.tail_color if T.has_code else '',
                     'L_mm': round(T.L, 2), 'W_mm': round(T.W, 2), 'holes': T.holes, 'source_piece': T.source})
    x = 0.0
    msp = doc.modelspace()
    for T in temps:
        msp.add_blockref('T__' + T.kind, (x + T.W, 0))
        x += 2 * T.W + 20
    doc.saveas(os.path.join(out, 'templates.dxf'))
    with open(os.path.join(out, 'templates.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def load_templates(tdir):
    """Templates of a folder catalogue/<name>/: dict type -> Template (and alias -> same object)."""
    doc = ezdxf.readfile(os.path.join(tdir, 'templates.dxf'))
    out = {}
    with open(os.path.join(tdir, 'templates.csv')) as f:
        for r in csv.DictReader(f):
            ents = [(e, abs(e.dxf.color)) for e in doc.blocks.get(r['block'])]
            has = r['has_code'] == '1'
            T = Template(r['type'], r['alias'], ents,
                         (float(r['code_x0']), float(r['code_y0'])) if has else None,
                         float(r['tail_end_x']) if has else None, int(r['tail_color']) if has else 3,
                         float(r['L_mm']), float(r['W_mm']), int(r['holes']),
                         float(r['code_depth']) if has else nc.DEPTH, r['source_piece'],
                         aliases=(r.get('aliases') or r['alias']).split(';'),
                         angles=[float(a) for a in (r.get('catalogue_angles') or '').split(';') if a],
                         angle_offset=float(r.get('angle_offset') or 0.0), fixed=r.get('fixed') == '1')
            out[T.kind] = T
            out[T.kind.upper()] = T
            for a in T.aliases:
                out[a.upper()] = T
    return out


# ============================================================
# VALIDATION
# ============================================================
def validate(T, p):
    """Rebuilds the piece p from the template T and the code read on it; compares with the original."""
    code = nc.read_piece(p)
    m, ang, c = piece_transform(p, code)
    orig = affinity.rotate(affinity.translate(p.poly, -c[0], -c[1]), -ang, origin=(0, 0))
    res = {'angle_deg': '', 'index': '', 'code_max_dev_mm': '', 'outline_diff_mm2': '', 'outline_max_dev_mm': ''}
    if code:
        res['angle_deg'], res['index'] = code['angle_deg'], code['index']
        gen = [LineString([a, b]) for a, b, col in T.code_prims(code['angle_digit'], code['index']) if col == 5]
        mine = [LineString([apply(m, s.pts[0]), apply(m, s.pts[-1])]) for s in p.code['segs']]
        dev = max(min(g.hausdorff_distance(q) for q in mine) for g in gen)
        dev = max(dev, max(min(q.hausdorff_distance(g) for g in gen) for q in mine))
        res['code_max_dev_mm'] = round(dev, 4)
        res['n_code_lines'] = '%d / %d' % (len(gen), len(mine))
        poly = template_polygon(T, code['angle_digit'], code['index'])
    else:
        poly = template_polygon(T)
    res['outline_diff_mm2'] = round(poly.symmetric_difference(orig).area, 4)
    rings = lambda g: [g.exterior] + list(g.interiors)                     # noqa: E731
    if len(poly.interiors) != len(orig.interiors):
        res['outline_max_dev_mm'] = 'holes %d vs %d' % (len(poly.interiors), len(orig.interiors))
    else:
        res['outline_max_dev_mm'] = round(max(min(a.hausdorff_distance(b) for b in rings(orig)) for a in rings(poly)), 4)
    res['direction_deg'] = round(ang, 2)
    return res


def fig_templates(temps, path):
    n = len(temps)
    fig, axs = plt.subplots(1, n, figsize=(2.2 * n, 4.6))
    import mikrosteg as ms
    for ax, T in zip(axs, temps):
        for p in ms.specimen_prims(T, 0, 1):               # template + code + Mikrosteg recesses
            xs, ys = zip(*ms.points(p))
            ax.plot(xs, ys, color=ACI_RGB.get(p[-1], 'k'), lw=0.7)
        if T.has_code:
            ax.plot(*T.code_origin, 'o', ms=3, color='#d97706')
        for x, y in ms.mark_points(T):                      # Mikrostegs
            ax.plot(x, y, 'o', ms=7, mfc='none', mec='#dc2626', mew=1.2)
        ax.set_aspect('equal')
        ax.axis('off')
        ax.set_title('%s\n(%s)' % (T.alias, T.kind), fontsize=6.5)
    fig.suptitle('Templates in their own frame (code up = +Y), shown with code "angle 0°, index 1". '
                 'Orange dot: code origin; red circles: Mikrostegs (half-circle recesses, mikrosteg.py).', fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    libs, name = sys.argv[1:-1], sys.argv[-1]      # one or more catalogue .dxf files, then the template set name
    out = os.path.join(ROOT, name)
    os.makedirs(out, exist_ok=True)
    if not all(x.lower().endswith('.dxf') for x in libs):
        sys.exit('Give the catalogue .dxf file(s), then the name of the template set.')
    by, origin = collections.defaultdict(list), {}
    for lib in libs:
        for p in sl.pieces(sl.Drawing(lib)):   # type = block family name, number = expected code
            src = collections.Counter(s.source for s in p.segs).most_common(1)[0][0]
            m = BLOCK_RE.match(src)
            p.block, p.block_num = src, (int(m.group(2)) if m else None)
            fam = m.group(1) if m else src
            if fam in origin and origin[fam] != lib:
                sys.exit('family %s present in two catalogues' % fam)
            origin[fam] = lib
            by[fam].append(p)
    lib = ' + '.join(os.path.basename(x) for x in libs)
    temps = []
    for kind in sorted(by):
        group = sorted(by[kind], key=lambda q: (q.block_num is None, q.block_num))
        model = group[0]                       # block _00 (angle 0, index 0)
        al = CATALOGUE_ALIASES.get(kind) or [kind.split('_', 1)[1] if '_' in kind else kind]
        T = build_template(model, al[0], kind)
        T.aliases = al
        T.angle_offset = ANGLE_OFFSET.get(kind, 0.0)
        T.source = 'block %s of %s' % (model.block, os.path.basename(origin[kind]))
        codes = [nc.read_piece(q) for q in group if q.code]
        T.angles = sorted(set(c['angle_deg'] for c in codes))
        T.fixed = kind in FIXED
        temps.append((T, group))
    tests = []
    for T, _ in temps:
        if T.kind == TEST_BASE:
            tests = [test_template(T, k) for k in range(1, N_TESTS + 1)] + [dummy_template(T, k) for k in DUMMIES]
    write_templates(out, [T for T, _ in temps] + tests)
    # read back from disk: the validation is done on the templates as written
    loaded = load_templates(out)
    rows = []
    for T0, group in temps:
        T = loaded[T0.kind]
        for q in group:
            r = validate(T, q)
            if q.block_num is not None and r['angle_deg'] != '':
                r['code_is_block_number'] = 'yes' if (int(r['angle_deg'] // 15), r['index']) == divmod(q.block_num, 10) else 'NO'
            rows.append(dict(type=T.kind, block=q.block, x_mm=round(q.center[0], 2), y_mm=round(q.center[1], 2), **r))
    keys = ['type', 'block', 'x_mm', 'y_mm', 'direction_deg', 'angle_deg', 'index', 'code_is_block_number',
            'n_code_lines', 'code_max_dev_mm', 'outline_diff_mm2', 'outline_max_dev_mm']
    with open(os.path.join(out, 'validation.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    for t in tests:                          # test samples: closed outline, area = UT40 - marks
        k = int(t.kind[-2:])
        if '_D' in t.kind:                   # dummies: closed outline, code as UT40, corner as the shear
            P = template_polygon(loaded[t.kind], closed=True)
            print('  %-14s %-14s closed outline, top-left corner as %s, area UT40 %+.2f mm2'
                  % (t.kind, t.alias, DUMMIES[k], P.area - template_polygon(loaded[TEST_BASE], closed=True).area))
            continue
        base = template_polygon(loaded[TEST_BASE], closed=True)
        P = template_polygon(loaded[t.kind])
        cut = (2 if k == 10 else 1 if k > 5 else 0) * 3.6 + (0 if k == 10 else (k - 1) % 5 + 1) * 1.6
        assert abs(base.area - P.area - cut) < 0.01, (t.kind, base.area - P.area, cut)
        print('  %-14s %-14s mark %2d: closed outline, %.2f mm2 cut out of UT40 (expected %.2f)'
              % (t.kind, t.alias, k, base.area - P.area, cut))
    fig_templates([loaded[T.kind] for T, _ in temps] + [loaded[t.kind] for t in tests[-3:]],
                  os.path.join(out, 'templates.png'))
    write_readme(out, lib, name, [loaded[T.kind] for T, _ in temps], rows)
    for T, _ in temps:
        rr = [r for r in rows if r['type'] == T.kind]
        dev = max((r['code_max_dev_mm'] or 0) for r in rr)
        dif = max(r['outline_diff_mm2'] for r in rr)
        odev = max(r['outline_max_dev_mm'] for r in rr)
        nb = sum(1 for r in rr if r.get('code_is_block_number') == 'yes')
        print('  %-14s %-14s %3d pieces  code: max dev. %.4f mm%s   outline: max dev. %.4f mm, max diff. %.4f mm2'
              % (T.kind, T.alias, len(rr), dev, '  (= block number: %d/%d)' % (nb, len(rr)),
                 odev, dif))
    print('Templates: %s' % out)


def write_readme(out, lib, name, temps, rows):
    catalogue = True
    L = ['# Specimen templates `%s`' % name, '',
         '*Generated by `cutting-sheets/scripts/make_templates.py` from %s `%s`.*'
         % ('the lab catalogue' if catalogue else 'the library', os.path.basename(lib.rstrip('/\\'))), '',
         'One template per specimen type, **without notch code**. The code (angle + index) is added by '
         '`make_plan.py` for each specimen ordered.%s' % (
             ' Types are the block families of the catalogue (block name without its number); the model of each '
             'type is its block `_00`.' if catalogue else ''), '',
         '| Type | Names in the order file | Size (mm) | Holes | Angles in the source | Code origin (mm) |',
         '|---|---|---|---|---|---|']
    for T in temps:
        L.append('| %s | %s | %.1f × %.1f | %d | %s | %s |' % (
            T.kind, ', '.join('`%s`' % a for a in T.aliases), T.L, T.W, T.holes,
            ', '.join('%g°' % a for a in T.angles) or '–',
            '(%.3f, %.3f)' % T.code_origin if T.has_code else 'no code'))
    L += ['', 'Template frame: centre of the minimum bounding rectangle at the origin, code towards +Y. The angle of a '
          'specimen is the direction of its code end, measured from the rolling direction (+Y), counter-clockwise, '
          'minus the angle offset of the type (MNAK_RECT: −90°). For discs with two holes, the holes are '
          'perpendicular to the code direction (angle 90° = holes along the rolling direction); MNAK_RECT has the same '
          'hole orientation as the disc of the same angle.', '',
          'Every specimen also gets 2 internal Mikrostegs: half-circle recesses of radius 1.5 mm in its outline, added by '
          '`mikrosteg.py` when the specimens are built (red circles in the figure); the templates themselves stay '
          'without recesses.', '', '![Templates](templates.png)', '',
          '## Validation', '',
          'Every specimen of the source was rebuilt from its template and the code read on it, then compared with the '
          'original.%s' % (' For the catalogue, the code read must also be the block number (block `_21` = angle '
                           '2 × 15° = 30°, index 1).' if catalogue else ''), '',
          '| Type | Specimens | Indices | Code = block number | Code lines: max deviation (mm) | '
          'Outline: max deviation (mm) |', '|---|---|---|---|---|---|']
    for T in temps:
        rr = [r for r in rows if r['type'] == T.kind]
        idx = sorted(set(r['index'] for r in rr if r['index'] != ''))
        nb = sum(1 for r in rr if r.get('code_is_block_number') == 'yes')
        L.append('| %s | %d | %s | %s | %s | %.4f |' % (
            T.kind, len(rr), '%d–%d' % (idx[0], idx[-1]) if idx else '–',
            ('%d / %d' % (nb, len(rr))) if catalogue and T.has_code else '–',
            '%.4f' % max(r['code_max_dev_mm'] for r in rr) if T.has_code else '–',
            max(r['outline_max_dev_mm'] for r in rr)))
    L += ['', 'Details per specimen: `validation.csv`.']
    with open(os.path.join(out, 'README.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(L) + '\n')


if __name__ == '__main__':
    main()
