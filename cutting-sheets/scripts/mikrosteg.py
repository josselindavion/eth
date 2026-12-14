# -*- coding: utf-8 -*-
"""
mikrosteg.py -- Internal micro-joints (Mikrosteg): half-circle recesses in the outline of the specimens.

Principle (user's sketch, 03/11/2026): at each Mikrosteg the outline makes a small half-circle recess into the
specimen; the wire is stopped at the bottom of the recess (set by the workshop, from the notice), so that the rest of the
joint stays inside the recess after breaking, never beyond the specimen edge. The DXF only gets the recesses (part of
the closed contour, really cut); the Mikrosteg positions are shown on the notice.

Positions: 2 per specimen, validated type by type by the user (journal 2026-11-03, section 4), at opposite places, in
the clamping zones, as far as possible from the test zone. Coordinates in the template frame (centre at the origin,
coded end towards +Y); each point is projected onto the nearest outline element.
"""
import math

from shapely.geometry import LineString, Point

R = 1.5     # radius of the recess (mm), 3 mm wide (user, 09/11/2026; was R 1.0 on 03/11)

_LONG = [(0.0, -52.94), (10.0, 49.6)]       # 106 mm specimens: bottom end face centre; top grip, right side
_SHORT = [(0.0, -40.39), (10.0, 37.0)]      # 81 mm specimens: same places
_C30 = (30.0 * math.cos(math.radians(30)), 30.0 * math.sin(math.radians(30)))
POSITIONS = {
    'CTLG_UTUT': _LONG, 'CTLG_NT20': _LONG, 'CTLG_NT06': _LONG, 'CTLG_CHCH': _LONG,
    'CTST_UTST': _SHORT, 'CTST_SHLD': _SHORT, 'CTST_SHMD': _SHORT, 'CTST_SHHD': _SHORT,
    'MNAK_HOLE': [_C30, (-_C30[0], -_C30[1])], 'MNAK_FULL': [_C30, (-_C30[0], -_C30[1])],   # rim at 30 and 210 deg
    'MNAK_RECT_HOLE': [(-14.0, -40.0), (14.0, 40.0)], 'MNAK_RECT_FULL': [(-14.0, -40.0), (14.0, 40.0)],
    'TENS_FULL': [(0.0, -70.0), (0.0, 70.0)],
}


# ------------------------------------------------------------
# primitives: ('L', (x0, y0), (x1, y1), colour) | ('A', (cx, cy), r, a0_deg, a1_deg, colour) (counter-clockwise)
#             | ('C', (cx, cy), r, colour)
# ------------------------------------------------------------
def from_entity(e, c):
    t = e.dxftype()
    if t == 'LINE':
        return ('L', (e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y), c)
    if t == 'ARC':
        return ('A', (e.dxf.center.x, e.dxf.center.y), e.dxf.radius, e.dxf.start_angle % 360.0, e.dxf.end_angle % 360.0,
                c)
    if t == 'CIRCLE':
        return ('C', (e.dxf.center.x, e.dxf.center.y), e.dxf.radius, c)
    raise ValueError('unsupported entity in a template: %s' % t)


def _span(a0, a1):
    return (a1 - a0) % 360.0 or 360.0


def points(p, step=0.05):
    """Polyline of a primitive (for polygons and distances)."""
    if p[0] == 'L':
        return [p[1], p[2]]
    if p[0] == 'C':
        (cx, cy), r = p[1], p[2]
        n = max(16, int(2 * math.pi * r / step))
        return [(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]
    (cx, cy), r, a0, a1 = p[1], p[2], p[3], p[4]
    sp = _span(a0, a1)
    n = max(2, int(math.radians(sp) * r / step))
    return [(cx + r * math.cos(math.radians(a0 + sp * k / n)), cy + r * math.sin(math.radians(a0 + sp * k / n)))
            for k in range(n + 1)]


def polygon(prims):
    """Specimen polygon (outline with its holes) from closed chains of primitives."""
    from make_templates import polygon_from_lines
    return polygon_from_lines([points(p) for p in prims])


def _recess_arc(P, A, B, inward, colour):
    """Arc of radius R centred at P, from A to B, passing through P + R * inward."""
    aa = math.degrees(math.atan2(A[1] - P[1], A[0] - P[0])) % 360.0
    ab = math.degrees(math.atan2(B[1] - P[1], B[0] - P[0])) % 360.0
    am = math.degrees(math.atan2(inward[1], inward[0])) % 360.0
    if (am - aa) % 360.0 <= _span(aa, ab):                  # counter-clockwise from A to B goes through the inside
        return ('A', P, R, aa, ab, colour)
    return ('A', P, R, ab, aa, colour)


def add_recesses(prims, kind):
    """Primitives of one specimen (template + code) with the recesses of its type. The outline element nearest to each
    position is cut by a circle of radius R around the projected point, and the half-circle inside the specimen is
    added. Raises ValueError if a position is not on the outline or too close to its end."""
    pos = POSITIONS.get(kind, [])
    if not pos:
        return list(prims)
    prims = list(prims)
    body = polygon(prims)
    for x, y in pos:
        q = Point(x, y)
        k = min(range(len(prims)), key=lambda i: LineString(points(prims[i])).distance(q))
        p = prims[k]
        if LineString(points(p)).distance(q) > 0.5:
            raise ValueError('%s: Mikrosteg at (%g, %g) is not on the outline' % (kind, x, y))
        if p[0] == 'L':
            (x0, y0), (x1, y1) = p[1], p[2]
            L = math.hypot(x1 - x0, y1 - y0)
            ux, uy = (x1 - x0) / L, (y1 - y0) / L
            t = (x - x0) * ux + (y - y0) * uy                       # projection on the line
            if t - R < 0.2 or t + R > L - 0.2:
                raise ValueError('%s: Mikrosteg at (%g, %g) too close to the end of its edge' % (kind, x, y))
            P = (x0 + t * ux, y0 + t * uy)
            A, B = (P[0] - R * ux, P[1] - R * uy), (P[0] + R * ux, P[1] + R * uy)
            n = (-uy, ux)
            if not body.contains(Point(P[0] + 0.5 * R * n[0], P[1] + 0.5 * R * n[1])):
                n = (uy, -ux)
            new = [('L', (x0, y0), A, p[3]), _recess_arc(P, A, B, n, p[3]), ('L', B, (x1, y1), p[3])]
        elif p[0] == 'A':
            (cx, cy), r, a0, a1, c = p[1], p[2], p[3], p[4], p[5]
            th = math.degrees(math.atan2(y - cy, x - cx)) % 360.0
            if (th - a0) % 360.0 > _span(a0, a1):
                raise ValueError('%s: Mikrosteg at (%g, %g) is not on its arc' % (kind, x, y))
            P = (cx + r * math.cos(math.radians(th)), cy + r * math.sin(math.radians(th)))
            d = math.degrees(2 * math.asin(R / (2 * r)))             # half-angle of the cut
            if (th - a0) % 360.0 - d < 0.5 or _span(a0, a1) - (th - a0) % 360.0 - d < 0.5:
                raise ValueError('%s: Mikrosteg at (%g, %g) too close to the end of its arc' % (kind, x, y))
            A = (cx + r * math.cos(math.radians(th - d)), cy + r * math.sin(math.radians(th - d)))
            B = (cx + r * math.cos(math.radians(th + d)), cy + r * math.sin(math.radians(th + d)))
            radial = ((P[0] - cx) / r, (P[1] - cy) / r)
            n = (-radial[0], -radial[1])
            if not body.contains(Point(P[0] + 0.5 * R * n[0], P[1] + 0.5 * R * n[1])):
                n = radial
            new = [('A', (cx, cy), r, a0, (th - d) % 360.0, c), _recess_arc(P, A, B, n, c),
                   ('A', (cx, cy), r, (th + d) % 360.0, a1, c)]
        else:
            raise ValueError('%s: Mikrosteg on a full circle is not supported' % kind)
        prims[k:k + 1] = new
    return prims


# ------------------------------------------------------------
# new geometries (14/12/2026): the recesses R 1.5 are drawn in the outline; the Mikrosteg is made as on the workshop
# sample Muster_Anschnitt.dxf (make_mikrosteg_catalogue.py, checked to 0.0003 mm): the half circle is opened over
# GAP at its deepest point and a straight lead-in of LEAD mm starts at one end of the opening, parallel to the axis
# of the recess, out of the specimen (2.1 mm beyond its edge).
# ------------------------------------------------------------
GAP = 1.2                                              # mm, opening = Mikrosteg
HALF = math.degrees(math.asin(GAP / 2 / R))            # 23.578 deg, half angle of the opening
LEAD = 3.5                                             # mm, lead-in


def recess_indices(prims):
    """Indices of the recesses drawn in an outline: half circles (arcs of 180 deg) of radius R."""
    return [i for i, p in enumerate(prims) if p[0] == 'A' and abs(p[2] - R) < 1e-3
            and abs(_span(p[3], p[4]) - 180.0) < 0.5]


def drawn_recesses(T):
    """True for the new geometries (recesses in the template), False for the old ones (recesses added here)."""
    return bool(recess_indices([from_entity(e, c) for e, c in T.ents]))


def _closed_prims(T):
    prims = [from_entity(e, c) for e, c in T.ents]
    if T.has_code:
        prims.append(('L',) + tuple(T.closing_prim()))
    return prims


def lead_sides(prims):
    """Side of the lead-in of each recess (index -> +1: at angle mid + HALF, -1: at mid - HALF), rule of the workshop
    sample: in the frame of the recess (centre at the origin, +y into the specimen), x = +0.6 mm on the recess of the
    end without code, x = -0.6 mm on the recess on the side of the coded head (mirrored for a mirrored specimen);
    specimens without a side recess (N_MINA, N_MIPU, W_FULL): x = +0.6 mm on both."""
    import numpy as np
    idx = recess_indices(prims)
    poly = polygon(prims)
    r = poly.minimum_rotated_rectangle
    c = np.array(r.exterior.coords)[:4]
    e = [c[(i + 1) % 4] - c[i] for i in range(4)]
    i = int(np.argmax([np.hypot(*v) for v in e]))
    ax = e[i] / np.hypot(*e[i])
    nrm = np.array([-ax[1], ax[0]])
    ctr = np.array([r.centroid.x, r.centroid.y])
    Wd = np.hypot(*e[(i + 1) % 4])
    info = [(k, (np.array(prims[k][1]) - ctr) @ ax, (np.array(prims[k][1]) - ctr) @ nrm) for k in idx]
    side = [t for t in info if abs(t[2]) > 0.3 * Wd]
    end = [t for t in info if abs(t[2]) <= 0.3 * Wd]
    if len(side) == 1 and len(end) == 1:
        a_dir = ax * np.sign(side[0][1])
        n_dir = nrm * np.sign(side[0][2])
        flip = 1 if a_dir[0] * n_dir[1] - a_dir[1] * n_dir[0] < 0 else -1
        return {side[0][0]: flip, end[0][0]: -flip}
    return {k: -1 for k in idx}


def open_mikrostegs(prims, sides):
    """Recesses -> Mikrostegs: each half circle becomes two arcs (opening GAP at its deepest point) + the lead-in
    line (same colour). Returns (primitives, lead-ins [((x0, y0), (x1, y1))])."""
    out, leads = [], []
    for k, p in enumerate(prims):
        if k not in sides:
            out.append(p)
            continue
        (cx, cy), a0, col = p[1], p[3], p[5]
        mid = a0 + 90.0                                    # deepest point of the recess, into the specimen
        out.append(('A', (cx, cy), R, a0 % 360.0, (mid - HALF) % 360.0, col))
        out.append(('A', (cx, cy), R, (mid + HALF) % 360.0, (a0 + 180.0) % 360.0, col))
        ang = math.radians(mid + sides[k] * HALF)
        P = (cx + R * math.cos(ang), cy + R * math.sin(ang))
        Q = (P[0] - LEAD * math.cos(math.radians(mid)), P[1] - LEAD * math.sin(math.radians(mid)))
        out.append(('L', P, Q, col))
        leads.append((P, Q))
    return out, leads


def lead_ins(T):
    """Lead-in lines of a template (template frame); [] for the old geometries."""
    if not drawn_recesses(T):
        return []
    prims = _closed_prims(T)
    return open_mikrostegs(prims, lead_sides(prims))[1]


def specimen_prims(T, a_digit=None, index=None, mikrostegs=False):
    """All primitives of a specimen: template, code (if any) and the recesses. Old geometries: the recesses are added
    here (POSITIONS). New geometries (recesses drawn): closed half circles, or with mikrostegs=True opened into the
    Mikrostegs with their lead-ins (final DXF only: the outline is then no longer closed)."""
    prims = [from_entity(e, c) for e, c in T.ents]
    if T.has_code:
        prims += [('L', a, b, c) for a, b, c in T.code_prims(a_digit, index)]
    if not drawn_recesses(T):
        return add_recesses(prims, T.kind)
    if not mikrostegs:
        return prims
    return open_mikrostegs(prims, lead_sides(_closed_prims(T) if T.has_code else prims))[0]


def placement_polygon(T):
    """Shape given to the placement: closed outline (no code) + the lead-ins (so that the gap and the margins also hold
    in front of each lead-in: 5 mm safety zone, user 14/12/2026); for a type that may not be turned by 180 deg
    (T.fixed), the union with its turned shape, so that it can be put back to its angle after the placement."""
    from shapely import affinity
    from shapely.ops import unary_union
    from make_templates import template_polygon
    P = template_polygon(T, closed=True)
    leads = lead_ins(T)
    if leads:
        P = unary_union([P] + [LineString([a, b]).buffer(0.05, cap_style=2) for a, b in leads])
        P = P.buffer(0)
    if getattr(T, 'fixed', False):
        P = unary_union([P, affinity.rotate(P, 180.0, origin=(0, 0))])
    return P


def specimen_polygon(T, a_digit=None, index=None):
    return polygon(specimen_prims(T, a_digit, index))


def mark_points(T):
    """Position of each Mikrosteg = bottom of its recess (template frame), for the notice."""
    if drawn_recesses(T):
        prims = [from_entity(e, c) for e, c in T.ents]
        return [(prims[k][1][0] + R * math.cos(math.radians(prims[k][3] + 90.0)),
                 prims[k][1][1] + R * math.sin(math.radians(prims[k][3] + 90.0))) for k in recess_indices(prims)]
    out = []
    base = polygon([from_entity(e, c) for e, c in T.ents] +
                   ([('L', a, b, c) for a, b, c in [T.closing_prim()]] if T.has_code else []))
    ring = base.exterior
    for x, y in POSITIONS.get(T.kind, []):
        d = ring.project(Point(x, y))
        q, q0, q1 = ring.interpolate(d), ring.interpolate(d - 0.2), ring.interpolate(d + 0.2)
        tx, ty = q1.x - q0.x, q1.y - q0.y
        L = math.hypot(tx, ty)
        n = (-ty / L, tx / L)
        if not base.contains(Point(q.x + 0.5 * R * n[0], q.y + 0.5 * R * n[1])):
            n = (-n[0], -n[1])
        out.append((q.x + R * n[0], q.y + R * n[1]))
    return out


def add_to_block(blk, prims, layers):
    """Writes primitives into an ezdxf block (layer and colour from the quality colour)."""
    for p in prims:
        c = p[-1]
        att = {'layer': layers.get(c, '0'), 'color': c}
        if p[0] == 'L':
            blk.add_line(p[1], p[2], dxfattribs=att)
        elif p[0] == 'A':
            blk.add_arc(p[1], p[2], p[3], p[4], dxfattribs=att)
        else:
            blk.add_circle(p[1], p[2], dxfattribs=att)
